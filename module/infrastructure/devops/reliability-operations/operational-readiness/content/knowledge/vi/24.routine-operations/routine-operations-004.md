# Kiểm tra dung lượng, dữ liệu tồn đọng và tác vụ dọn dẹp

Dịch vụ có thể hoạt động bình thường hôm nay nhưng vẫn đang tiến gần đến giới hạn tài nguyên. Một volume tăng đều, hàng đợi tích tụ, bảng dữ liệu phình to, log không có retention hoặc tác vụ dọn dẹp bị lỗi có thể làm dịch vụ chậm dần rồi ngừng nhận request. Khi vấn đề chỉ được phát hiện lúc đĩa đã đầy hoặc backlog đã quá lớn, nhóm vận hành thường không còn đủ thời gian để xử lý an toàn.

Kiểm tra dung lượng và dữ liệu tồn đọng là hoạt động đo mức sử dụng tài nguyên, tốc độ tăng trưởng, lượng công việc chưa hoàn tất và thời gian dự kiến trước khi chạm ngưỡng. Tác vụ dọn dẹp (cleanup) loại bỏ hoặc chuyển dữ liệu, file và tài nguyên đã hết vòng đời theo chính sách được phê duyệt. Hai hoạt động phải đi cùng nhau: đo lường cho biết điều gì cần xử lý; cleanup thực hiện thay đổi có kiểm soát và cung cấp bằng chứng rằng tài nguyên đã được giải phóng mà không làm mất dữ liệu còn cần thiết.

Trong vận hành production, cleanup không đơn giản là xóa file cũ hoặc xóa bản ghi quá hạn. Một đối tượng có thể là log cần giữ để điều tra, backup cần cho khôi phục, dữ liệu đang bị legal hold, file tạm vẫn đang được process sử dụng, hoặc message trong queue đang chờ consumer. Vì vậy, trước khi xóa phải biết owner, purpose, retention, trạng thái sử dụng, dependency và cách phục hồi nếu thao tác sai.

Trong Operational Readiness Review (ORR), dịch vụ cần chứng minh có inventory tài nguyên, baseline và xu hướng dung lượng, cảnh báo trước khi cạn tài nguyên, backlog có owner và giới hạn tuổi, cleanup policy được phê duyệt, tác vụ dọn dẹp có kiểm soát và có bằng chứng kiểm tra kết quả. Một cron job có tên cleanup không chứng minh quy trình an toàn hoặc có hiệu quả.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, kiểm tra dung lượng, dữ liệu tồn đọng và tác vụ dọn dẹp là năng lực vận hành thường nhật để duy trì headroom, kiểm soát tăng trưởng và ngăn lỗi tài nguyên ảnh hưởng đến availability, performance, data integrity hoặc khả năng phục hồi.

## 1. Phân biệt capacity, utilization, backlog và cleanup

Các thuật ngữ thường xuất hiện cùng nhau nhưng mô tả các vấn đề khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Capacity | Khả năng tối đa hoặc ngân sách tài nguyên có thể cung cấp | Dung lượng volume, số connection, throughput |
| Utilization | Mức tài nguyên đang được sử dụng so với capacity | Disk 72%, CPU 65%, pool 80% |
| Headroom | Phần capacity còn có thể sử dụng an toàn | Còn 28% dung lượng volume |
| Growth rate | Tốc độ utilization tăng theo thời gian | Tăng 4 GB/ngày |
| Backlog | Công việc hoặc dữ liệu đang chờ xử lý | 2 triệu message chưa consume |
| Queue age | Tuổi của công việc cũ nhất chưa hoàn tất | Message cũ nhất chờ 18 phút |
| Retention | Khoảng thời gian hoặc điều kiện phải giữ dữ liệu | Giữ audit log 365 ngày |
| Cleanup | Quy trình loại bỏ hoặc chuyển dữ liệu/tài nguyên hết vòng đời | Xóa temporary file đã hết hạn |
| Compaction | Tái tổ chức dữ liệu để giảm phần lưu trữ dư thừa | Database vacuum/compaction |
| Archiving | Chuyển dữ liệu ít truy cập sang lớp lưu trữ phù hợp | Archive log đã đóng |
| Purging | Xóa dữ liệu theo điều kiện được phê duyệt | Purge record hết retention |
| Reclamation | Thu hồi tài nguyên đã giải phóng | Trả volume quota hoặc storage block |

Capacity và utilization giúp đánh giá tài nguyên hiện tại. Backlog cho biết lượng công việc chưa được xử lý và có thể tiếp tục tăng dù CPU hoặc disk vẫn còn. Cleanup là một biện pháp quản lý vòng đời, không phải cách thay thế việc tăng capacity hoặc sửa throughput khi hệ thống không xử lý kịp tải.

## 2. Xác định phạm vi tài nguyên cần theo dõi

Bắt đầu bằng inventory các tài nguyên có thể cạn, tăng không kiểm soát hoặc giữ dữ liệu tồn đọng.

Phạm vi thường gồm:

- Filesystem, block volume, partition, mount và ephemeral storage.
- Inode, file descriptor và số lượng file.
- Database datafile, tablespace, transaction log, WAL/binlog, temp space và connection pool.
- Object storage, object version, multipart upload chưa hoàn tất và lifecycle backlog.
- Message broker, queue, stream, consumer group, retry queue và dead-letter queue.
- Log store, metrics store, trace store và audit repository.
- Cache, session store và distributed key-value store.
- Temporary directory, upload staging, export/import workspace.
- Backup repository, snapshot, replica và archive tier.
- Container image, registry layer, build artifact và package cache.
- Compute capacity, memory, CPU, connection, thread, worker và file descriptor.
- Cloud quota, API quota, IP address, load balancer, volume attachment và resource count.
- Tác vụ batch, scheduled job, workflow và job history.

Mỗi tài nguyên cần có service/asset ID, environment, region, owner, criticality, capacity limit, source metric, alert route và cleanup policy nếu có. Không coi mọi tài nguyên có tên giống nhau là cùng một phạm vi: staging, production, DR và backup repository có thể có retention và quyền xóa khác nhau.

## 3. Xác định owner và mục đích sử dụng

Không cleanup một tài nguyên chỉ vì tên của nó có vẻ cũ hoặc không có traffic gần đây. Trước tiên xác định ai sở hữu, nó phục vụ mục đích gì và hệ thống nào phụ thuộc.

Thông tin cần ghi:

- Resource ID và loại tài nguyên.
- Service, workload hoặc team sử dụng.
- Environment, account, project, cluster và region.
- Business/data owner.
- Technical owner và operational owner.
- Data classification.
- Criticality và dependency.
- Retention/expiration policy.
- Backup/restore coverage.
- Last activity và cách đo activity.
- Deletion authority và approval requirement.
- Contact khi có tranh chấp ownership.

Nếu chưa xác định được owner, đánh dấu orphaned hoặc unowned và mở quy trình xác minh. Không xóa chỉ vì resource không có owner trong inventory; nó có thể là tài nguyên cũ nhưng vẫn cần cho audit, recovery hoặc workload ít chạy.

## 4. Thiết lập baseline và nguồn đo

Baseline là mức sử dụng bình thường trong điều kiện tải đã biết. Không có baseline, nhóm khó phân biệt tăng trưởng tự nhiên với bất thường.

Với mỗi metric, ghi:
- Tên metric và ý nghĩa.
- Unit và cách quy đổi.
- Resource scope.
- Nguồn đo và độ phân giải.
- Sampling interval.
- Aggregation method: average, maximum, percentile hoặc last value.
- Khoảng thời gian baseline.
- Tải, mùa vụ và business cycle trong thời gian đo.
- Người sở hữu metric.
- Giới hạn hoặc sai số của phép đo.

Ví dụ, disk utilization có thể đo theo byte đã cấp phát hoặc dung lượng mà filesystem báo còn trống. Object storage có thể tính logical bytes, billed bytes hoặc số version. Database có thể báo kích thước file đã cấp phát lớn hơn nhiều so với dữ liệu đang dùng. Phải định nghĩa metric để so sánh đúng.

### Không trộn các loại dung lượng

- Provisioned capacity: dung lượng đã cấp.
- Used capacity: dung lượng thực tế đang dùng.
- Allocated capacity: dung lượng đã được cấp phát cho file/table/object.
- Logical size: kích thước dữ liệu theo logic.
- Physical size: dung lượng thực trên storage backend.
- Reserved capacity: phần giữ trước cho hệ thống hoặc growth.
- Recoverable capacity: phần có thể thu hồi sau compaction/cleanup.

Một database file có thể chưa giảm kích thước vật lý dù đã xóa nhiều row. Cleanup dữ liệu và trả lại dung lượng cho storage backend là hai việc khác nhau.

## 5. Theo dõi filesystem và volume

Các chỉ số cơ bản:
- Total capacity.
- Used bytes và free bytes.
- Percentage used.
- Inode used/free.
- Số file và directory.
- Read/write throughput.
- IOPS và latency.
- Queue depth.
- Mount state và read-only state.
- Volume expansion/quota limit.
- Tốc độ tăng theo ngày/tuần.
- Dung lượng lớn nhất theo giờ cao điểm.

Disk percentage có thể thấp nhưng inode đã cạn do hàng triệu file nhỏ. Ngược lại, inode còn nhiều nhưng một file log lớn làm đầy volume. Cần theo dõi cả byte và inode.

### Phân biệt dung lượng filesystem và dung lượng volume

Volume có thể đã được mở rộng ở cloud nhưng filesystem chưa được grow. Filesystem có thể còn chỗ nhưng quota của user/project đã hết. Một container có thể chạm ephemeral storage limit dù node còn dung lượng. Hãy xác định giới hạn thực tế ở từng lớp.

### Những thư mục thường tăng nhanh

- Application logs.
- Audit/security logs.
- Temporary files.
- Crash dumps và heap dumps.
- Upload/download staging.
- Backup staging.
- Container writable layers.
- Package/cache directories.
- Database temp files.
- Export/report artifacts.
- Spool directories.

Không áp dụng cùng một cleanup rule cho tất cả. Crash dump có thể cần giữ để điều tra; audit log có thể có retention bắt buộc; temp file có thể vẫn đang được process mở.

## 6. Theo dõi dung lượng database

Database có nhiều vùng lưu trữ và hành vi cấp phát khác nhau:

- Data files/tablespaces.
- Indexes.
- Transaction logs, WAL hoặc binlog.
- Temporary tablespace.
- Undo/rollback segments.
- Replication slots hoặc retained log.
- Materialized views.
- Large objects/blob.
- Backup staging và export.
- Database snapshots.
- Free space bên trong file đã cấp phát.

Metric cần theo dõi:
- Allocated bytes và used bytes.
- Free space trong tablespace.
- Table/index growth.
- Row count và data volume.
- Transaction log/WAL generation rate.
- Log retention và checkpoint progress.
- Replication lag và retained segments.
- Long-running transaction.
- Temp space usage.
- Connection/session count.
- Lock wait và query duration.
- Vacuum/compaction progress.
- Backup size và duration.

Một transaction lâu có thể giữ WAL hoặc undo segment, làm storage tăng dù ứng dụng không ghi nhiều. Một replication slot bị bỏ quên có thể giữ log vô thời hạn. Cleanup log trực tiếp khi database còn cần để replication hoặc recovery có thể gây mất khả năng phục hồi.

### Phân biệt row deletion với space reclamation

Xóa row có thể làm database đánh dấu page có thể tái sử dụng nhưng không giảm file size. Một số engine cần vacuum, optimize, compaction hoặc rebuild để reclaim space. Những thao tác này có thể tiêu tốn I/O, lock hoặc temporary capacity. Phải đánh giá tác động và chạy theo hướng dẫn của database engine, không giả định DELETE đồng nghĩa disk free tăng ngay.

## 7. Theo dõi object storage

Object storage thường tăng do dữ liệu gốc, version, replica và upload dở dang.

Theo dõi:
- Total object count.
- Logical bytes và billed bytes.
- Object version count và noncurrent versions.
- Delete markers.
- Incomplete multipart uploads.
- Lifecycle rule status.
- Replication status/lag.
- Storage class distribution.
- Retrieval/transition request.
- Object lock, retention và legal hold.
- Failed delete/transition operation.
- Prefix hoặc tenant tăng trưởng bất thường.

Versioning có thể khiến thao tác delete tạo delete marker nhưng không xóa các version cũ. Lifecycle rule có thể chuyển object sang archive nhưng vẫn tính phí. Multipart upload chưa hoàn tất có thể giữ storage mà không xuất hiện như object hoàn chỉnh.

Không xóa version hoặc multipart upload trước khi kiểm tra retention, legal hold, backup policy và quy trình upload đang hoạt động.

## 8. Theo dõi queue và message backlog

Backlog là lượng công việc đang chờ xử lý. Queue depth đơn thuần chưa đủ; tuổi của message cũ nhất và tốc độ vào/ra thường cho biết mức nguy hiểm tốt hơn.

Theo dõi:
- Queue depth.
- Oldest message age.
- Ingress rate.
- Egress/consume rate.
- Consumer lag hoặc stream offset lag.
- Retry count và retry age.
- Dead-letter queue depth.
- Poison message count.
- Unacked/in-flight messages.
- Partition skew.
- Consumer availability và concurrency.
- Processing latency.
- Message size.
- Retention/TTL và expiration count.

Nếu ingress rate cao hơn egress rate trong thời gian dài, backlog sẽ tăng. Queue depth có thể vẫn trong giới hạn nhưng oldest age đã vượt SLA. Với stream, consumer lag tính theo offset hoặc thời gian cần được định nghĩa rõ; offset gap không luôn tương đương số message còn tồn nếu partition có compaction hoặc retention.

### Tốc độ tích lũy backlog

\[
\text{Net backlog growth} = \text{Ingress rate} - \text{Processing rate}
\]

Nếu tốc độ vào là 1.200 message/phút và tốc độ xử lý là 900 message/phút, backlog tăng 300 message/phút. Với backlog 90.000 message, thời gian drain lý thuyết ở tốc độ xử lý 900/phút khi không có ingress mới là 100 phút. Trong thực tế vẫn có ingress, retry và biến động throughput, vì vậy cần dùng tốc độ ròng và kiểm tra capacity.

### Dead-letter queue không phải thùng rác

DLQ chứa message không thể xử lý theo policy hiện tại. Cần có owner, nguyên nhân, retention, cách sửa và replay có kiểm soát. Xóa DLQ để giảm depth có thể làm mất giao dịch hoặc yêu cầu của khách hàng. Không replay hàng loạt trước khi kiểm tra idempotency, thứ tự và side effect.

## 9. Theo dõi log, metrics và traces

Observability data có thể tăng rất nhanh, đặc biệt khi debug level được bật lâu hoặc cardinality của metric tăng.

Theo dõi:
- Ingestion rate theo source/service.
- Stored bytes theo ngày.
- Index/shard/partition count.
- Retention age và deletion lag.
- Hot/warm/cold tier allocation.
- Query latency và storage latency.
- High-cardinality series.
- Trace sampling rate.
- Dropped events và ingestion throttling.
- Compaction/merge backlog.
- Snapshot/backup usage.
- Audit/security log retention.

Không giảm retention tùy tiện để xử lý đầy storage. Log có thể phục vụ incident response, audit, compliance hoặc forensic. Trước khi thay đổi phải xác định yêu cầu lưu giữ và được data/security owner phê duyệt.

## 10. Theo dõi cache, session và temporary data

Cache và temporary data thường có TTL nhưng vẫn có thể tăng không kiểm soát do key không hết hạn, TTL bị bỏ quên hoặc cleanup scheduler lỗi.

Theo dõi:
- Key count và memory usage.
- Eviction rate.
- Expired key count.
- Keys without TTL.
- Largest keys/values.
- Session count và session age.
- Temp file count/size/age.
- Upload staging age.
- Orphaned temporary object.
- Cache hit/miss ratio.
- Memory fragmentation.
- Eviction pressure.

Không xóa cache hoặc session một cách rộng rãi nếu thao tác có thể làm tăng tải lên database hoặc đăng xuất người dùng. TTL cleanup cần có giới hạn tốc độ và kiểm tra ảnh hưởng.

## 11. Theo dõi compute, connection và quota

Capacity không chỉ là disk. Dịch vụ có thể hết:
- CPU quota hoặc compute credits.
- Memory và swap.
- Worker/thread pool.
- Database connection.
- File descriptor.
- Network connection/NAT port.
- IP address.
- Load balancer target.
- Cloud API request quota.
- Container ephemeral storage.
- Kubernetes object quota.
- Queue partition hoặc consumer capacity.

Một cleanup job có thể giải phóng disk nhưng đồng thời tiêu thụ CPU, I/O và connection khiến service chậm. Vì vậy phải theo dõi tài nguyên bị cleanup sử dụng và tài nguyên của service trong khi job chạy.

## 12. Đo tốc độ tăng trưởng và thời gian còn lại

Snapshot hiện tại không cho biết khi nào sẽ hết dung lượng. Cần trend theo thời gian và dự báo.

Ví dụ đơn giản:

\[
\text{Daily growth} = \frac{\text{Usage}_{t2} - \text{Usage}_{t1}}{\text{Days between } t1 \text{ and } t2}
\]

\[
\text{Estimated runway} = \frac{\text{Usable free capacity}}{\text{Expected daily net growth}}
\]

Nếu còn 600 GB usable free và tăng ròng 30 GB/ngày, runway ước tính là 20 ngày. Đây là phép dự báo tuyến tính, không tính mùa vụ, tăng đột biến, capacity reservation hoặc ngưỡng vận hành. Dùng trend nhiều cửa sổ và worst-case growth để đặt cảnh báo.

Với queue, tính runway theo oldest message age, tốc độ ròng và giới hạn TTL/SLA. Với connection pool, runway có thể là thời gian trước khi pool đạt saturation theo concurrency growth. Không áp dụng công thức byte cho mọi loại tài nguyên.

### Forecast cần thể hiện uncertainty

- Dùng dữ liệu đủ dài để bao phủ chu kỳ nghiệp vụ.
- Tách growth bình thường khỏi spike.
- Theo dõi peak và percentile, không chỉ average.
- Ghi sự kiện thay đổi capacity.
- Xem xét mùa vụ, campaign, batch và billing cycle.
- Dự báo cả kịch bản cơ sở và tăng trưởng cao.
- Đặt buffer trước khi chạm hard limit.
- Hiển thị ngày dự kiến chạm threshold cùng độ tin cậy.

## 13. Đặt threshold theo rủi ro và thời gian phản ứng

Không có một ngưỡng phần trăm phù hợp cho mọi tài nguyên. Volume chạm 80% với growth 1 GB/tháng khác volume chạm 80% với growth 100 GB/giờ.

Một mô hình alert có thể gồm:

| Mức | Ý nghĩa | Hành động |
|---|---|---|
| Info | Có thay đổi đáng chú ý nhưng còn headroom | Ghi nhận và theo dõi trend |
| Warning | Có nguy cơ chạm ngưỡng trong thời gian dự kiến | Owner điều tra và lập kế hoạch |
| High | Headroom thấp hoặc backlog age vượt mục tiêu | Ưu tiên remediation, có thể giảm tải |
| Critical | Gần hard limit hoặc service/data integrity đang bị đe dọa | Incident response và containment |
| Exhausted | Tài nguyên đã cạn hoặc job không thể tiếp tục | Khôi phục capacity theo runbook |

Ngưỡng cần xét:
- Hard limit và reserved capacity.
- Tốc độ tăng.
- Thời gian cần để mở rộng.
- Thời gian cần để cleanup an toàn.
- Blast radius nếu hết tài nguyên.
- Khả năng service degraded trước khi failure.
- Alert delivery và on-call response time.

### Ví dụ cảnh báo

Một volume có hard limit 1 TB, nhưng cần giữ 100 GB headroom cho compaction và recovery. Usable limit chỉ là 900 GB. Nếu tăng 25 GB/ngày và cần 3 ngày để mở rộng, warning phải kích hoạt đủ sớm để có thể xử lý trong 3 ngày cộng buffer. Chờ đến 95% tổng volume có thể đã quá muộn.

## 14. Xác định cleanup candidate

Một đối tượng chỉ trở thành cleanup candidate khi có đủ thông tin:
- Loại đối tượng và vị trí.
- Owner hoặc quy tắc ownership.
- Last modified/last accessed hoặc lifecycle state.
- Retention requirement.
- Legal hold/backup/dependency status.
- Current usage và impact nếu xóa.
- Lý do đề xuất cleanup.
- Cách khôi phục hoặc nguồn tái tạo.
- Phạm vi và số lượng dự kiến.
- Approval cần thiết.

Các candidate thường gặp:
- Temporary file đã hết hạn.
- Export artifact đã giao và qua retention.
- Cache key hết TTL.
- Log đã archive và hết retention.
- Snapshot dư thừa đã được xác nhận.
- Container image không còn được deploy hoặc rollback.
- Orphaned volume sau khi xác minh không còn attach/dependency.
- Multipart upload quá hạn và không còn tiến trình upload.
- Queue message hết hạn theo policy.
- Database record hết vòng đời và đã được archive/hold check.
- Build artifact và package cache có thể tái tạo.

Không suy ra unused chỉ từ last access timestamp; hệ thống có thể không cập nhật access time, object storage có thể không cung cấp metric đó, hoặc tài nguyên chỉ được dùng trong DR.

## 15. Chính sách retention và data lifecycle

Retention phải đến từ business, legal, compliance, security và data governance. Mỗi loại dữ liệu có thể có thời hạn khác nhau.

Chính sách nên xác định:
- Data class và purpose.
- Retention start event.
- Retention duration.
- Legal/regulatory/contractual requirement.
- Legal hold và investigation hold.
- Archive tier.
- Deletion method.
- Backup retention và backup expiry.
- Data residency hoặc tenant boundary.
- Approval authority.
- Evidence cần lưu sau khi xóa.
- Quy trình xử lý exception.

Retention có thể bắt đầu từ thời điểm record được tạo, giao dịch hoàn tất, hợp đồng kết thúc hoặc tài khoản đóng. Không tính từ thời điểm file được copy sang archive nếu policy yêu cầu tính từ business event.

### Phân biệt archive với delete

Archive chuyển dữ liệu sang nơi lưu giữ phù hợp, thường giảm chi phí hoặc tải hệ thống chính nhưng dữ liệu vẫn tồn tại. Delete/purge loại bỏ dữ liệu theo điều kiện. Chuyển archive không tự động thỏa mãn nghĩa vụ xóa dữ liệu; ngược lại, xóa bản primary không đảm bảo bản backup và replica đã hết vòng đời.

## 16. Kiểm tra legal hold và preservation requirement

Trước khi purge cần kiểm tra:
- Legal hold.
- Litigation/investigation hold.
- Security incident evidence preservation.
- Audit requirement.
- Contractual retention.
- Financial/transaction record retention.
- Regulatory retention.
- Backup/DR requirement.
- Data subject request hoặc deletion restriction theo policy.

Nếu có hold, candidate phải bị loại khỏi cleanup scope hoặc chuyển qua quy trình exception có thẩm quyền. Cleanup job không được bỏ qua hold vì TTL đã hết. Hold cần có source of truth, owner và trạng thái cập nhật; không dựa vào một cột boolean không được đồng bộ.

## 17. Thiết kế cleanup policy

Một cleanup policy có thể gồm:

| Trường | Mục đích |
|---|---|
| Policy ID/version | Định danh và lịch sử |
| Resource/data type | Loại đối tượng được áp dụng |
| Scope selector | Environment, account, prefix, table hoặc tenant |
| Eligibility rule | Điều kiện đủ để cleanup |
| Retention rule | Thời gian/điều kiện phải giữ |
| Exclusion/hold rule | Điều kiện loại trừ |
| Action | Archive, expire, compact, purge hoặc detach |
| Schedule/window | Khi nào được chạy |
| Rate/concurrency limit | Giới hạn tải |
| Approval | Ai phê duyệt |
| Dry-run requirement | Có cần preview trước không |
| Owner | Người chịu trách nhiệm |
| Verification | Cách xác minh kết quả |
| Failure handling | Retry, stop, quarantine, alert |
| Evidence | Record và log phải lưu |
| Rollback/recovery | Cách phục hồi nếu sai |

Policy phải cụ thể đến mức có thể giải thích tại sao một object đủ điều kiện và object khác bị loại trừ. Tránh rule mơ hồ như "xóa file cũ" hoặc "dọn dữ liệu không dùng".

## 18. Phân biệt cleanup, compaction, archive và purge

| Hành động | Tác dụng | Rủi ro cần xem xét |
|---|---|---|
| Cleanup temp | Xóa dữ liệu tạm đã hết hạn | Có thể process vẫn đang sử dụng |
| TTL expiration | Hệ thống tự loại key/record hết hạn | TTL có thể sai hoặc đồng hồ lệch |
| Compaction | Gom/tái tổ chức dữ liệu | I/O, lock, temporary space và latency |
| Archive | Chuyển sang storage tier khác | Retrieval time, encryption và retention |
| Purge | Xóa vĩnh viễn theo policy | Không thể khôi phục hoặc vi phạm hold |
| Detach | Gỡ liên kết tài nguyên | Có thể còn dependency hoặc snapshot |
| Reclaim | Trả capacity cho pool/backend | Có thể cần thao tác engine-specific |
| Queue drain | Xử lý hết công việc đang chờ | Có thể tạo tải hoặc side effect |
| Queue discard | Loại message theo policy | Có thể mất nghiệp vụ chưa hoàn tất |

Đừng gọi queue discard là cleanup thông thường. Đây là quyết định loại bỏ công việc và cần owner nghiệp vụ, retention và bằng chứng riêng.

## 19. Quy trình cleanup an toàn theo từng giai đoạn

Một workflow chuẩn có thể gồm:

1. **Discover:** tìm candidate từ inventory và telemetry.
2. **Classify:** xác định data/resource type, owner và criticality.
3. **Check eligibility:** áp dụng retention, legal hold, dependency và usage rule.
4. **Estimate impact:** số lượng, dung lượng, workload và side effect.
5. **Preview:** tạo danh sách candidate và kết quả dự kiến.
6. **Review/approve:** owner và approver xem xét theo policy.
7. **Prepare:** backup/archive hoặc recovery point nếu cần.
8. **Execute:** chạy theo scope, rate và concurrency limit.
9. **Verify:** xác minh đúng đối tượng, dung lượng, service health và data integrity.
10. **Record:** lưu kết quả, lỗi, số lượng và evidence.
11. **Observe:** theo dõi sau cleanup để phát hiện side effect.
12. **Close:** đóng ticket và cập nhật inventory/policy nếu cần.

Với cleanup tự động có rủi ro thấp, một số bước có thể được policy ủy quyền. Nhưng eligibility, exclusions, logging, rate limit và verification vẫn phải được thực hiện.

## 20. Dry-run và preview

Dry-run phải cho biết thao tác sẽ ảnh hưởng đến những gì mà không thay đổi dữ liệu. Một preview hữu ích nên có:
- Scope được chọn.
- Candidate count.
- Candidate IDs hoặc manifest reference.
- Total bytes/rows/messages.
- Age distribution.
- Excluded count và lý do.
- Legal hold count.
- Owner mapping.
- Estimated reclaimed capacity.
- Action type.
- Policy version.
- Timestamp và người tạo preview.

Review candidate sample và tổng hợp trước khi approve. Với dataset lớn, có thể lưu manifest có checksum hoặc immutable reference thay vì đưa toàn bộ danh sách vào ticket.

Dry-run không thay thế kiểm tra race condition. Một object có thể được dùng lại sau preview nhưng trước khi execute. Job phải revalidate eligibility ngay trước khi thay đổi.

## 21. Giới hạn scope và dùng allowlist

Cleanup job cần scope rõ và mặc định an toàn:
- Chỉ chạy trên environment được cho phép.
- Chỉ chọn resource có tag/owner/policy hợp lệ.
- Chỉ tác động prefix/table/partition đã định nghĩa.
- Loại trừ system namespace và critical dataset.
- Loại trừ resource đang attach hoặc active.
- Loại trừ legal hold và backup chưa hết retention.
- Chặn wildcard quá rộng.
- Yêu cầu explicit approval cho purge hoặc cross-tenant action.

Allowlist mô tả đối tượng được phép tác động; denylist mô tả đối tượng tuyệt đối không được chạm. Với thao tác nguy hiểm, nên kết hợp cả hai và xác minh scope ở runtime. Không để biến môi trường hoặc tham số rỗng khiến job mặc định xóa toàn bộ.

## 22. Idempotency, locking và chống chạy trùng

Cleanup job có thể bị retry, schedule overlap hoặc chạy đồng thời ở nhiều worker. Cần bảo đảm:
- Cùng một cleanup request không xóa lặp gây side effect.
- Mỗi batch có operation ID.
- Có idempotency key hoặc trạng thái completion.
- Có lock theo scope hoặc partition.
- Lease/lock có timeout và cơ chế recovery.
- Worker không xử lý cùng candidate đồng thời.
- Retry có backoff và giới hạn.
- Job có thể resume từ checkpoint.
- Partial failure được ghi nhận rõ.

Nếu job xóa object và bị timeout trước khi ghi kết quả, lần chạy sau phải xác minh object còn tồn tại hay đã xóa trước khi tiếp tục. Không giả định timeout nghĩa là action chưa xảy ra.

## 23. Kiểm soát thời gian và tốc độ cleanup

Cleanup có thể tạo burst I/O, API request, database lock hoặc queue traffic. Hạn chế:
- Batch size.
- Concurrency.
- Delete rate.
- Query duration.
- IOPS và bandwidth.
- Connection pool usage.
- Retry rate.
- Runtime budget.
- Per-tenant quota.
- Maintenance window.

Bắt đầu với batch nhỏ, quan sát latency và error rate rồi tăng dần trong giới hạn được phê duyệt. Có thể pause khi service vượt SLO, backlog tăng bất thường hoặc replication lag vượt ngưỡng.

Không chạy nhiều cleanup job nặng đồng thời trên cùng database/storage pool nếu chúng cạnh tranh tài nguyên. Lập lịch theo dependency và business cycle.

## 24. Xử lý dữ liệu trước khi xóa

Trước purge có thể cần:
- Archive bản ghi.
- Export theo định dạng có thể kiểm tra.
- Snapshot hoặc backup đã xác minh.
- Checksum và manifest.
- Xác minh restore path.
- Giữ metadata và audit reference.
- Xác minh downstream đã xử lý.
- Đảm bảo không có transaction đang mở.
- Xác minh event đã được publish/consume.
- Xác minh retention và hold.

Backup không tự động làm cho mọi thao tác xóa an toàn. Nếu backup chưa được test restore, thiếu key hoặc nằm cùng failure domain, khả năng phục hồi có thể không đủ.

## 25. Cleanup database an toàn

Các bước nên có:
1. Xác định table/partition và data owner.
2. Kiểm tra retention, foreign key, cascade và dependency.
3. Xác định batch key hoặc time partition.
4. Ước tính row count và lock impact.
5. Chạy read-only count/preview.
6. Kiểm tra backup/PITR và archive nếu cần.
7. Xóa theo batch có giới hạn.
8. Theo dõi transaction log, replication lag và lock.
9. Xác minh row count, integrity và downstream.
10. Thực hiện vacuum/compaction/reclaim theo hướng dẫn engine.
11. Đo lại storage và performance.
12. Lưu audit record.

Tránh một lệnh DELETE khổng lồ có thể tạo transaction log lớn, lock lâu, replication lag hoặc rollback kéo dài. Partition drop có thể hiệu quả hơn nhưng cần kiểm tra boundary và retention. Không chạy VACUUM FULL/rebuild hoặc thao tác tương tự trong giờ cao điểm nếu chưa đánh giá lock, disk headroom và downtime.

## 26. Cleanup object storage an toàn

Quy trình:
- Xác định bucket/container, prefix và tenant.
- Kiểm tra versioning, object lock, legal hold và lifecycle.
- Xác minh multipart upload chưa hoàn tất đã quá hạn.
- Preview số object và bytes theo version.
- Lưu manifest candidate.
- Revalidate object state và retention trước mỗi batch.
- Xóa/transition theo policy.
- Kiểm tra delete marker và noncurrent versions.
- Kiểm tra replication và lifecycle completion.
- Đo lại billed bytes sau khi provider cập nhật usage.
- Lưu report và lỗi.

Object storage usage có thể cập nhật trễ. Không kết luận cleanup thất bại chỉ vì dashboard chưa giảm ngay; kiểm tra API/provider semantics và thời gian cập nhật. Cũng không kết luận thành công chỉ vì request delete trả 2xx nếu version cũ vẫn còn.

## 27. Cleanup queue và backlog an toàn

Trước khi discard hoặc expire message:
- Xác định message type và business owner.
- Kiểm tra message đã hết TTL hay chưa.
- Kiểm tra consumer có đang xử lý.
- Kiểm tra retry policy và DLQ.
- Xác minh idempotency và side effect.
- Xác định có thể replay hoặc reconcile không.
- Ước tính lượng công việc bị bỏ.
- Xin approval cho loại bỏ dữ liệu nghiệp vụ.
- Lưu message count, partition/offset và reason.
- Xác minh backlog sau thao tác.

Thông thường cần giải quyết nguyên nhân consumer chậm hoặc poison message trước khi tăng tốc độ discard. Nếu backlog gồm giao dịch đã được xác nhận, xóa queue có thể tạo data inconsistency.

### Drain backlog có kiểm soát

Nếu mục tiêu là giảm backlog, tăng consumer concurrency có thể gây quá tải database hoặc downstream. Tăng dần theo capacity, quan sát processing rate, latency, retry và dependency. Có thể ưu tiên message theo business priority nếu ordering contract cho phép.

## 28. Cleanup log và observability data

Log retention cần phối hợp giữa:
- Application owner.
- Security operations.
- Audit/compliance.
- Incident response.
- Data governance.
- Platform/observability team.

Trước khi xóa:
- Xác định log class và retention start.
- Kiểm tra legal/investigation hold.
- Xác minh log đã được archive nếu policy yêu cầu.
- Kiểm tra index snapshot hoặc cold storage.
- Xác minh backup/restore.
- Đảm bảo không làm mất correlation hoặc audit trail đang cần.
- Kiểm tra ingestion/deletion lag.
- Ghi retention policy version.

Không giảm log retention để che giấu dung lượng tăng do debug mode hoặc cardinality. Sửa nguyên nhân phát sinh, sampling hoặc routing theo policy; vẫn giữ log bắt buộc.

## 29. Cleanup container, image và build artifact

Các candidate có thể gồm image tag cũ, dangling layer, build cache, artifact hết hạn và container stopped. Nhưng cần kiểm tra:
- Có đang được deploy ở cluster nào không?
- Có cần rollback không?
- Có được dùng trong DR hoặc incident investigation không?
- Có dependency từ release pipeline?
- Image có được ký và giữ làm evidence?
- Retention của release artifact là bao lâu?
- Có thể rebuild từ source và dependency đã pin không?
- Registry replication đã hoàn tất chưa?

Không xóa image chỉ vì tag không còn phổ biến. Tag có thể mutable; nên dùng digest và deployment inventory để xác định chính xác.

## 30. Cleanup backup, snapshot và replica

Đây là nhóm có rủi ro cao vì ảnh hưởng trực tiếp khả năng khôi phục.

Trước khi xóa:
- Xác định backup chain và dependency incremental.
- Xác minh full backup còn lại.
- Kiểm tra retention lock và legal hold.
- Xác định bản nào cần cho PITR.
- Kiểm tra replica có đang phục vụ DR hoặc reporting.
- Xác minh replacement backup đã hoàn tất và restore test đạt.
- Kiểm tra key, catalog và metadata.
- Có approval của backup/data owner.
- Lưu evidence của quyết định và deletion.

Không xóa một incremental backup khi full chain phụ thuộc vào nó. Không xóa snapshot chỉ vì snapshot mới hơn tồn tại nếu chưa kiểm tra consistency, retention và recovery point.

## 31. Temporary files và orphaned resources

Temporary file cần quy tắc xác định stale:
- Age vượt ngưỡng.
- Không có process/lease đang giữ.
- Không có job active tham chiếu.
- Không nằm trong upload/download window.
- Không có owner exception.
- Có thể tái tạo hoặc đã hoàn tất giao việc.

Orphaned resource cần kiểm tra:
- Attachment/association.
- Tag/owner.
- Last activity.
- Dependency map.
- Snapshot/backup reference.
- Network route/firewall/identity binding.
- Billing account và environment.
- Resource lock hoặc protection flag.

Không chỉ dựa trên tên hoặc tuổi. Tài nguyên không hoạt động thường xuyên vẫn có thể là DR reserve hoặc seasonal workload.

## 32. Kiểm tra tác vụ cleanup đã chạy hay chưa

Một scheduled job có thể báo success nhưng không dọn được gì, dọn sai scope hoặc chỉ hoàn thành một phần.

Theo dõi:
- Last scheduled run.
- Last successful run.
- Start/end timestamp.
- Duration.
- Candidate count.
- Eligible count.
- Excluded count và reason.
- Deleted/archived/compacted count.
- Bytes/rows/messages reclaimed.
- Failed count.
- Retry count.
- Partial batch count.
- Job owner và policy version.
- Dry-run/approval reference.
- Verification result.
- Next scheduled run.

Success phải có nghĩa job đã hoàn thành đúng scope và verification đạt. Exit code 0 không đủ nếu job bỏ qua candidate hoặc không xác minh tác động.

## 33. Giám sát hiệu quả sau cleanup

Sau cleanup, xác minh cả resource và service:
- Used/free capacity thay đổi như dự kiến.
- Inode hoặc object count giảm.
- Database space reclaim và transaction log ổn định.
- Queue depth và oldest age giảm.
- Replication lag không tăng bất thường.
- Application latency/error rate không xấu đi.
- CPU, I/O, connection pool còn headroom.
- Backup và monitoring vẫn hoạt động.
- Không có dữ liệu hợp lệ bị mất.
- Không có alert mới do cleanup.

Một cleanup job có thể hoàn thành nhưng capacity không giảm vì engine giữ allocated file. Khi đó cần ghi rõ logical data đã giảm nhưng physical capacity chưa được trả; đánh giá bước reclaim riêng.

## 34. Dừng job khi điều kiện an toàn không còn

Cleanup automation cần có stop condition:
- Service error rate vượt ngưỡng.
- Latency hoặc database lock tăng.
- Replication lag vượt budget.
- Backup/restore đang chạy.
- Resource health chuyển critical.
- Scope/owner/retention không xác định.
- Legal hold lookup lỗi hoặc không truy cập được.
- Dry-run manifest thay đổi bất thường.
- Delete failure vượt tỷ lệ cho phép.
- Job mất lock hoặc checkpoint không nhất quán.
- Incident đang mở liên quan đến tài nguyên.

Nếu một kiểm tra an toàn quan trọng không thể thực hiện, job nên fail closed: dừng thay đổi và báo owner. Không coi thiếu dữ liệu hold/ownership là "không có hold/owner".

## 35. Rollback và recovery sau cleanup sai

Một số thao tác purge không thể rollback trực tiếp. Vì vậy cần xác định trước:
- Có thể undelete/version restore không?
- Có snapshot hoặc backup đã kiểm tra không?
- Có thể replay từ source of truth không?
- Có thể tái tạo resource không?
- Recovery time và data gap dự kiến?
- Ai phê duyệt restore?
- Có cần ngừng consumer hoặc traffic trong lúc phục hồi?
- Cách xác minh dữ liệu sau restore?

Với cleanup có thể đảo ngược, ưu tiên quarantine/soft delete hoặc archive trước khi purge. Với thao tác không thể đảo ngược, cần approval cao hơn, dry-run, manifest và evidence đầy đủ.

## 36. Lập lịch cleanup và tránh xung đột

Lịch cleanup nên xem xét:
- Business peak/off-peak.
- Batch settlement và month-end.
- Backup, replication và maintenance window.
- Index rebuild/vacuum/compaction.
- DR exercise.
- Data ingestion và export.
- Vendor maintenance.
- Các cleanup job khác trên cùng storage/database.

Không chạy cleanup nặng cùng lúc với backup hoặc compaction nếu chúng tranh chấp I/O. Một số thao tác cần chạy liên tục với batch nhỏ; một số thao tác cần maintenance window. Lịch phải có timezone, owner và cách xử lý khi job bị bỏ lỡ.

## 37. Tự động hóa và quyền thực thi

Automation cần:
- Service identity riêng, không dùng tài khoản cá nhân.
- Least privilege theo resource scope.
- Credential lưu trong secret manager.
- Approval gate cho thao tác có rủi ro cao.
- Policy version và config review.
- Dry-run mặc định cho purge nhạy cảm.
- Scope validation ở runtime.
- Rate limit và concurrency limit.
- Lock/idempotency/checkpoint.
- Structured logs và audit trail.
- Alert khi fail hoặc không chạy.
- Stop condition và manual override.
- Retest khi policy thay đổi.

Không cấp quyền admin toàn account cho một cleanup job chỉ vì dễ cấu hình. Tách quyền list/inspect, archive, delete và approve nếu nền tảng hỗ trợ. Tài khoản thực thi không nên có quyền sửa hoặc xóa audit log của chính nó.

## 38. Bảo vệ dữ liệu và thông tin nhạy cảm

Cleanup inventory và job log có thể chứa tên tenant, object key, customer identifier hoặc đường dẫn nội bộ. Cần:
- Không log payload hoặc secret.
- Mask/pseudonymize identifier nếu đủ dùng.
- Phân quyền đọc manifest.
- Mã hóa evidence.
- Audit export/download.
- Không lưu access token trong script hoặc command history.
- Xử lý dữ liệu cá nhân theo policy.
- Lưu deletion proof ở mức tối thiểu cần thiết.
- Không tái tạo dữ liệu đã xóa trong dashboard/log ngoài ý muốn.

Proof of deletion có thể là object IDs, batch IDs, counts và provider operation references; không cần sao chép nội dung dữ liệu đã purge.

## 39. Mẫu capacity inventory record

Ví dụ YAML minh họa. Giá trị giả định, cần thay bằng dữ liệu của hệ thống thực tế.

~~~yaml
resource:
  id: prod-orders-db-data
  service_id: order-platform
  environment: production
  region: primary-region
  type: database-storage
  owner: order-platform
  criticality: high

capacity:
  provisioned_gib: 2000
  used_gib: 1420
  reserved_gib: 150
  usable_limit_gib: 1850
  daily_net_growth_gib: 22
  estimated_runway_days: 19.5
  measured_at: "2026-12-01T09:00:00Z"

signals:
  - name: storage_used_percent
    warning_threshold: 75
    critical_threshold: 88
  - name: transaction_log_retention_age
    warning_threshold_minutes: 20
    critical_threshold_minutes: 45

policy:
  cleanup_policy_id: orders-db-retention-v3
  retention_ref: data-governance-orders
  legal_hold_check_required: true
  cleanup_owner: database-operations
  last_reviewed_at: "2026-11-20T09:00:00Z"

actions:
  warning_runbook: RUNBOOK-CAPACITY-01
  critical_runbook: RUNBOOK-CAPACITY-02
  dashboard_ref: DASHBOARD-ORDERS-CAPACITY
~~~

Các threshold và runway trong ví dụ không phải giá trị mặc định. Cần dựa trên hard limit, growth, recovery reserve và thời gian mở rộng thực tế.

## 40. Mẫu cleanup execution record

~~~yaml
cleanup_run:
  id: CLEANUP-2026-1201-004
  policy_id: temp-artifact-retention-v2
  policy_version: "2"
  service_id: build-platform
  environment: production
  mode: approved_execution
  started_at: "2026-12-01T02:00:00Z"
  completed_at: "2026-12-01T02:08:00Z"

scope:
  resource_type: temporary-artifact
  selector_ref: cleanup-manifest-004
  candidate_count: 1800
  excluded_count: 240
  exclusion_reasons:
    - active_job
    - retention_not_elapsed
    - legal_hold

result:
  archived_count: 120
  deleted_count: 1440
  failed_count: 0
  reclaimed_bytes: 8589934592
  verification: passed

controls:
  dry_run_ref: DRYRUN-004
  approval_ref: CHANGE-2041
  executor_identity: cleanup-service-build
  rate_limit_per_second: 20
  audit_ref: AUDIT-CLEANUP-004

owner:
  service_owner: build-platform
  operator: platform-operations
  reviewer: operations-duty-manager
~~~

Record thực tế cần lưu các số liệu đo được, không hardcode success hoặc reclaimed bytes trước khi job chạy. Evidence reference phải trỏ đến hệ thống có quyền truy cập và retention phù hợp.

## 41. Runbook khi dung lượng tiến gần ngưỡng

1. Xác định resource, service, environment và owner.
2. Kiểm tra metric source, timestamp và hard/usable limit.
3. Xác định mức tăng trưởng, runway và nguyên nhân tăng.
4. Kiểm tra backlog, batch, log, temp, database và object storage.
5. Xác định có incident, leak hoặc workload bất thường không.
6. Kiểm tra backup, retention, legal hold và dependency trước cleanup.
7. Ưu tiên hành động ít rủi ro: dừng phát sinh bất thường, archive hợp lệ, mở rộng capacity hoặc cleanup candidate đã duyệt.
8. Chạy dry-run và review manifest.
9. Thực hiện theo batch, rate và maintenance window.
10. Theo dõi service health và stop condition.
11. Xác minh capacity đã được giải phóng ở lớp phù hợp.
12. Mở remediation nếu growth source chưa được xử lý.
13. Cập nhật dashboard, evidence và owner.

Nếu hard limit sắp bị chạm trước khi cleanup có thể hoàn tất, cần escalation sớm để mở rộng capacity hoặc giảm tải có kiểm soát. Không chờ job cleanup chạy xong nếu runway không đủ.

## 42. Runbook khi queue backlog tăng

1. Xác định queue/stream, consumer group và service owner.
2. Đo depth, oldest age, ingress, processing rate và retry rate.
3. Xác định partition skew, poison message và consumer error.
4. Kiểm tra downstream capacity, database và provider quota.
5. Ước tính thời gian drain với ingress hiện tại và capacity an toàn.
6. Xác định message có TTL hoặc SLA sắp vi phạm.
7. Tăng consumer có kiểm soát nếu downstream còn headroom.
8. Cô lập poison message theo policy và giữ DLQ evidence.
9. Không discard message nghiệp vụ nếu chưa có approval.
10. Theo dõi age, depth, duplicate và side effect.
11. Đối soát sau replay hoặc drain.
12. Ghi nguyên nhân và remediation.

Không tăng concurrency vô hạn. Nếu consumer tăng làm database connection hoặc downstream latency vượt ngưỡng, dừng scale-up và xử lý bottleneck.

## 43. Runbook khi cleanup job thất bại

1. Xác định job ID, policy version và batch/checkpoint.
2. Xác định job fail trước, trong hay sau thao tác thay đổi.
3. Kiểm tra action đã thực hiện một phần chưa.
4. Đọc structured log và provider operation reference.
5. Kiểm tra lock, lease và worker overlap.
6. Revalidate candidate state trước khi retry.
7. Xác định có cần pause schedule hoặc disable policy không.
8. Nếu scope/retention/hold không rõ, dừng job và escalation.
9. Resume từ checkpoint nếu idempotency đã được xác minh.
10. Xác minh kết quả cuối và service health.
11. Lưu failed count, partial result và corrective action.
12. Chỉ mở lại schedule sau khi owner xác nhận.

Không chạy lại toàn bộ job ngay khi thấy timeout. Có thể lần chạy trước đã xóa một phần dữ liệu và chỉ thất bại khi ghi report.

## 44. Runbook khi cleanup làm ảnh hưởng dịch vụ

1. Dừng hoặc pause cleanup job bằng cơ chế được phê duyệt.
2. Xác định tài nguyên/dữ liệu bị tác động và thời gian.
3. Đánh giá service impact, data integrity và dependency.
4. Thông báo incident commander và service owner.
5. Bảo toàn audit log, manifest và operation ID.
6. Xác định có thể restore/undelete/replay hay không.
7. Thực hiện recovery theo runbook phù hợp.
8. Xác minh service và dữ liệu với owner.
9. Kiểm tra cleanup schedule/policy có tiếp tục chạy không.
10. Mở incident/post-incident review và remediation.
11. Chỉ bật lại job sau khi có approval và test.

Không xóa log của cleanup job để "dọn sạch" sau khi gây lỗi. Audit evidence là cần thiết cho điều tra và khôi phục.

## 45. Theo dõi dashboard và báo cáo

Dashboard capacity/backlog/cleanup có thể gồm:
- Used, free, reserved và usable capacity.
- Growth rate và estimated runway.
- Inode, file count và volume latency.
- Database data/log/temp usage.
- Queue depth, oldest age, ingress/egress và DLQ.
- Object count, version count và incomplete upload.
- Log ingestion, retention age và storage tier.
- Cleanup job success, duration và last run.
- Candidate/excluded/deleted/archived counts.
- Bytes/rows/messages reclaimed.
- Cleanup failure và partial batch.
- Legal hold/owner unresolved count.
- Remediation backlog và overdue actions.

Mỗi chart cần hiển thị scope, unit, aggregation và time range. Có thể chia dashboard theo service và criticality. Không chỉ hiển thị percentage toàn hệ thống nếu một tenant hoặc partition riêng lẻ có thể cạn trước.

## 46. Chỉ số đánh giá chất lượng vận hành

Các chỉ số hữu ích:
- Capacity utilization và headroom.
- Daily/weekly growth.
- Estimated days to exhaustion.
- Forecast error.
- Queue oldest age và backlog growth.
- Backlog drain time.
- Cleanup success rate.
- Cleanup verification pass rate.
- Cleanup bytes/rows reclaimed.
- Failed/partial cleanup count.
- Stale resource count.
- Unowned resource count.
- Retention/hold exception count.
- Number of resources without lifecycle policy.
- Cleanup-induced incident count.
- Percentage of critical resources with tested cleanup/retention policy.

Không tối ưu metric reclaimed bytes bằng cách xóa nhiều hơn mức cần thiết. Mục tiêu là giữ tài nguyên trong giới hạn an toàn và tuân thủ lifecycle; không phải tối đa hóa số lượng dữ liệu bị xóa.

## 47. Diễn tập và kiểm tra định kỳ

Có thể kiểm tra:
- Disk growth và alert notification.
- Inode exhaustion simulation trong môi trường test.
- Queue backlog growth và drain.
- DLQ review/replay.
- Database retention purge trên test dataset.
- Object lifecycle và version expiration.
- Temporary file cleanup.
- Job overlap và idempotent retry.
- Provider/API throttling.
- Legal hold exclusion.
- Partial failure và checkpoint resume.
- Stop condition khi service health xấu đi.
- Restore/undelete sau cleanup reversible.
- Evidence generation và audit access.

Diễn tập phải giới hạn phạm vi và không xóa dữ liệu production ngoài kế hoạch được phê duyệt. Có thể dùng synthetic resource hoặc test tenant để xác minh policy và workflow.

## 48. Những sai lầm thường gặp

**Chỉ theo dõi disk percentage.** Inode, quota hoặc queue age có thể chạm ngưỡng trước. Theo dõi cả giới hạn theo byte, object count và backlog age.

**Đợi disk gần đầy mới mở rộng.** Provisioning hoặc migration có thể mất nhiều giờ. Dùng growth rate và runway để cảnh báo sớm.

**Xóa file chỉ dựa vào tuổi.** File cũ có thể đang được process sử dụng hoặc cần cho audit. Kiểm tra owner, lease, retention và dependency.

**Xóa DLQ để giảm queue depth.** Message có thể chứa nghiệp vụ chưa hoàn tất. Phân loại, giữ evidence và xin approval trước discard.

**Giảm retention để tiết kiệm storage.** Có thể vi phạm legal, audit hoặc incident response. Xác minh policy và owner trước khi thay đổi.

**Tin vào exit code của cleanup job.** Job có thể hoàn thành một phần hoặc không reclaim dung lượng vật lý. Xác minh candidate, result và capacity sau chạy.

**Không có dry-run hoặc manifest.** Không thể review scope trước purge. Tạo preview và lưu danh sách có version/checksum.

**Không xử lý race condition.** Resource có thể được dùng lại giữa preview và execute. Revalidate ngay trước action và dùng lock/lease.

**Chạy cleanup đồng thời với backup/compaction.** Các job tranh I/O và làm service chậm. Điều phối schedule và giới hạn concurrency.

**Xóa backup hoặc snapshot không kiểm tra chain.** Khả năng restore có thể bị phá hỏng. Xác minh dependency, retention và restore test.

**Không đo lại sau cleanup.** Không biết dung lượng có thực sự được trả hoặc service có bị ảnh hưởng. Đo resource và health sau hành động.

**Không có owner cho orphaned resource.** Nhóm dễ xóa nhầm tài nguyên phục vụ DR hoặc workload mùa vụ. Xác minh ownership và dependency trước quyết định.

## 49. Bằng chứng cần có trong ORR

| Evidence | Điều cần chứng minh |
|---|---|
| Resource inventory | Tài nguyên, service, environment, owner và criticality |
| Capacity baseline | Metric, unit, scope, sampling và baseline window |
| Growth/forecast report | Growth rate, headroom, runway và uncertainty |
| Threshold/alert policy | Warning/critical threshold, route và runbook |
| Database capacity report | Data/log/temp, growth, replication và reclaim |
| Queue/backlog report | Depth, oldest age, ingress/egress, DLQ và consumer |
| Object/log lifecycle policy | Version, retention, archive, expiration và hold |
| Cleanup policy register | Eligibility, exclusions, owner, approval và action |
| Dry-run/manifest | Candidate, excluded item và impact estimate |
| Execution record | Operation ID, policy version, actor, count và result |
| Verification report | Reclaimed capacity, service health và data integrity |
| Failure/rollback runbook | Stop condition, recovery và escalation |
| Access review | Service identity, least privilege và audit |
| Drill report | Test case, outcome, failure và remediation |
| Dashboard/metrics | Trend, backlog, cleanup status và overdue action |
| Exception register | Unowned resource, retention conflict và unresolved gap |

ORR cần xem bằng chứng đủ mới và đúng với kiến trúc hiện tại. Nếu volume, queue engine, retention hoặc cleanup policy đã thay đổi sau lần test, phải đánh giá lại tính đại diện.

## 50. Checklist readiness

| Câu hỏi | Điều kiện có thể chấp nhận |
|---|---|
| Tài nguyên có inventory và owner không? | Có resource ID, service scope và owner |
| Capacity có baseline không? | Metric/unit/source và thời gian đo rõ |
| Có theo dõi growth và runway không? | Có forecast và uncertainty |
| Có theo dõi inode/quota/ephemeral limit không? | Có metric cho hard limit phù hợp |
| Database có theo dõi data/log/temp không? | Có report và alert |
| Queue có theo dõi oldest age và throughput không? | Có depth, ingress/egress, DLQ |
| Retention có được phê duyệt không? | Có data owner và policy version |
| Legal hold được kiểm tra không? | Có source of truth và fail-closed behavior |
| Cleanup candidate có eligibility rõ không? | Có owner, scope, age và dependency |
| Có dry-run và manifest không? | Preview có thể review trước execute |
| Cleanup có idempotency và lock không? | Chạy lại an toàn và tránh overlap |
| Có rate limit và stop condition không? | Bảo vệ service health và dependency |
| Có backup/archive phù hợp không? | Có restore evidence khi cần |
| Có verify sau cleanup không? | Capacity, data integrity và service health |
| Có runbook cho disk/backlog/job failure không? | Owner, escalation và recovery steps |
| Có audit trail và least privilege không? | Actor, approval, policy version và logs |
| Có drill và retest không? | Có report và action owner |
| ORR có đủ evidence không? | Inventory, baseline, policy, result và gaps |

## 51. Tiêu chí hoàn tất kiểm tra dung lượng, backlog và cleanup

Bước đánh giá có thể được xem là hoàn tất khi:

- Tài nguyên quan trọng được inventory theo service, environment, region và owner.
- Baseline có metric, unit, nguồn đo và sampling interval rõ.
- Capacity, utilization, headroom, growth rate và runway được phân biệt.
- Filesystem, inode, database, object storage, logs, queue, cache, temp và quota được theo dõi phù hợp.
- Backlog có depth, oldest age, ingress/egress, consumer health và DLQ ownership.
- Threshold phản ánh hard limit, growth, thời gian phản ứng và recovery reserve.
- Retention policy có data owner, legal hold và approval authority.
- Cleanup policy xác định eligibility, exclusions, scope, schedule và verification.
- Dry-run/manifest được review trước thao tác có rủi ro.
- Cleanup job có least privilege, idempotency, locking, checkpoint, rate limit và stop condition.
- Backup/archive và recovery path được xác minh khi cần.
- Sau cleanup có kiểm tra capacity, service health và data integrity.
- Partial failure, retry, rollback và escalation có runbook.
- Dashboard và report thể hiện trend, backlog, cleanup outcome và overdue action.
- ORR lưu evidence, owner, policy version và remediation gap.

Khi nhóm có thể dự báo tài nguyên sẽ cạn lúc nào, xác định dữ liệu nào đang tồn đọng, chứng minh candidate đủ điều kiện cleanup, thực hiện trong giới hạn an toàn và xác minh được dung lượng cùng dịch vụ sau thao tác, hoạt động vận hành thường nhật mới có thể ngăn sự cố do tăng trưởng và dữ liệu tồn đọng một cách đáng tin cậy.
