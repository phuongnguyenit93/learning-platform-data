# Đánh giá tác vụ theo lô cùng lịch chạy, thời hạn và khả năng chạy lại

Tác vụ theo lô (batch job) thường xử lý khối lượng dữ liệu lớn theo lịch hoặc theo một điều kiện kích hoạt: chốt sổ cuối ngày, tổng hợp báo cáo, đồng bộ dữ liệu, tính hóa đơn, gửi thông báo, đối soát giao dịch hoặc dọn dữ liệu hết hạn. Một job có thể hoàn tất về mặt kỹ thuật nhưng vẫn gây sự cố vận hành nếu chạy trễ, bỏ sót dữ liệu, xử lý trùng, tạo kết quả một phần hoặc không thể chạy lại an toàn sau khi thất bại.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, đánh giá batch workload cần xem cả lịch chạy, thời hạn nghiệp vụ, dependency, năng lực xử lý, tính đúng đắn của dữ liệu và khả năng phục hồi. Nhóm phải chứng minh job bắt đầu đúng lúc, hoàn thành trong cửa sổ cho phép, xử lý đúng phạm vi dữ liệu, có thể retry/replay/backfill theo quy tắc rõ ràng và không tạo side effect trùng. Operational Readiness Review (ORR) cần kiểm tra bằng chứng từ lần chạy đại diện, failure exercise, đối soát kết quả và runbook vận hành.

Một batch job không chỉ là một lệnh được scheduler gọi. Nó là một workflow có đầu vào, trạng thái, checkpoint, dependency, deadline, output và người chịu trách nhiệm. Đánh giá readiness phải bao phủ toàn bộ vòng đời đó, kể cả khi lịch chạy bị trễ, dữ liệu đến muộn, một bước thất bại hoặc nhiều lần chạy chồng lấn.

## 1. Phân biệt batch, scheduled job và workflow

Các thuật ngữ thường được dùng gần nhau nhưng có phạm vi khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Batch | Xử lý một tập dữ liệu hoặc công việc theo nhóm | Tính phí cho toàn bộ giao dịch trong ngày |
| Scheduled job | Công việc được kích hoạt theo thời gian hoặc lịch | Chạy lúc 02:00 mỗi ngày |
| Event-triggered job | Công việc bắt đầu khi một điều kiện/sự kiện xảy ra | Chạy khi file đối soát được tải lên |
| Workflow/DAG | Chuỗi bước có quan hệ phụ thuộc và điều kiện hoàn tất | Extract → validate → transform → load → reconcile |
| Backfill | Chạy bù cho khoảng thời gian hoặc partition trước đó | Tính lại dữ liệu của ngày bị thiếu |
| Replay | Phát lại một tập event/message đã có | Xử lý lại event sau khi consumer được sửa |

Một workflow có thể vừa được schedule vừa được kích hoạt bởi event. Một batch có thể gồm nhiều job và nhiều partition. Khi đánh giá, cần xác định đơn vị vận hành: job run, workflow run, partition, batch window hay business cycle.

### Các thành phần của một batch workflow

- Trigger: lịch, event, API hoặc thao tác thủ công.
- Scheduler/orchestrator: quyết định thời điểm và thứ tự chạy.
- Input: file, database snapshot, event, partition hoặc API.
- Processing: compute, transform, validate và business rule.
- Dependency: database, object storage, broker, vendor và identity.
- State/checkpoint: ghi nhận tiến độ và kết quả từng bước.
- Output: record, report, file, event hoặc side effect.
- Validation/reconciliation: xác minh kết quả.
- Notification: báo hoàn tất, trễ hoặc thất bại.
- Recovery: retry, resume, replay, backfill hoặc rollback.

## 2. Xác định mục đích nghiệp vụ và thời hạn

Lịch chạy không phải là deadline. Job được schedule lúc 01:00 có thể có deadline hoàn tất lúc 05:00; một job chạy lúc 04:30 có thể phải hoàn tất trước khi hệ thống downstream mở cửa lúc 06:00.

Với mỗi batch, ghi:

- Business outcome cần đạt.
- Data period hoặc tập input được xử lý.
- Scheduled start hoặc trigger condition.
- Earliest start và latest start nếu có.
- Deadline hoàn tất.
- Consumer/downstream cần output vào lúc nào.
- Thời gian cho validation và sign-off.
- Consequence khi trễ hoặc thiếu dữ liệu.
- Workaround được phép.
- Business owner và technical owner.

### Phân biệt các mốc thời gian

| Mốc | Ý nghĩa |
|---|---|
| Scheduled time | Thời điểm dự kiến scheduler kích hoạt |
| Actual start | Thời điểm job thực sự bắt đầu xử lý |
| Input-ready time | Thời điểm dữ liệu đầu vào đủ điều kiện |
| Processing end | Thời điểm xử lý kỹ thuật kết thúc |
| Validation end | Thời điểm kiểm tra kết quả hoàn tất |
| Business completion | Thời điểm output được downstream/business chấp nhận |
| Deadline | Thời điểm cuối cùng phải đạt business outcome |

Nếu chỉ đo job process duration mà không đo thời gian input chờ hoặc validation, nhóm có thể báo job chạy nhanh trong khi business output vẫn trễ.

### Phân loại deadline

- Hard deadline: quá hạn gây vi phạm nghĩa vụ hoặc ảnh hưởng nghiêm trọng.
- Soft deadline: có thể trễ trong một khoảng cho phép.
- Freshness target: dữ liệu phải mới hơn một thời điểm hoặc watermark.
- Processing window: khoảng thời gian job được phép sử dụng tài nguyên.
- Completion dependency: downstream chỉ được chạy sau khi output đã được xác nhận.

Không dùng một mức severity chung cho mọi job. Job gửi báo cáo nội bộ có thể chấp nhận trễ hơn job thanh toán, settlement hoặc cập nhật quyền truy cập.

## 3. Lập inventory batch workload

Không thể đánh giá khả năng vận hành nếu không biết những job nào tồn tại, lịch nào đang chạy và chúng phụ thuộc vào nhau ra sao.

Inventory nên có:

- Job/workflow ID và tên dễ hiểu.
- Mục đích nghiệp vụ.
- Service, team và business owner.
- Trigger và schedule/timezone.
- Input source, partition và data period.
- Expected volume và growth.
- Runtime/throughput baseline.
- Deadline và freshness objective.
- Dependency/upstream/downstream.
- Resource profile và concurrency.
- Retry, checkpoint và idempotency behavior.
- Output và side effect.
- Alert, dashboard và runbook.
- Data classification và retention.
- Criticality, RTO/RPO hoặc recovery expectation nếu áp dụng.
- Lần review gần nhất và trạng thái readiness.

### Phân loại workload

- Periodic: chạy theo phút, giờ, ngày, tuần hoặc tháng.
- Windowed: chạy trong cửa sổ thời gian xác định.
- Event-triggered: chạy khi nhận event hoặc file.
- Ad hoc: chạy theo yêu cầu có kiểm soát.
- Backfill/reprocessing: chạy lại dữ liệu lịch sử.
- Continuous micro-batch: xử lý theo các lô nhỏ liên tục.

### Phát hiện job không có owner

Job có thể tồn tại trong scheduler nhưng không còn team chịu trách nhiệm sau khi dự án kết thúc. Job không owner là rủi ro vì không ai xác nhận thay đổi, xử lý alert hoặc quyết định replay. Inventory cần có accountable owner và escalation route cho mọi job production.

## 4. Thiết kế lịch chạy và timezone

Lịch chạy cần phản ánh business calendar, dependency availability, maintenance window và capacity. Cron expression đúng cú pháp chưa đủ chứng minh lịch chạy đúng nghiệp vụ.

### Các yếu tố lập lịch

- Timezone được sử dụng.
- Ngày làm việc, cuối tuần và ngày nghỉ.
- Ngày cuối tháng, quý, năm hoặc kỳ tài chính.
- Thời gian dữ liệu upstream sẵn sàng.
- Maintenance window và backup window.
- Peak traffic và resource contention.
- Downstream cutoff.
- Vendor/API availability.
- Lịch chạy job khác dùng chung resource.

### Timezone và daylight saving time

Nếu job gắn với múi giờ địa phương, daylight saving time (DST) có thể tạo giờ bị bỏ qua hoặc lặp lại. Một lịch 02:30 tại vùng có DST có thể không tồn tại trong ngày chuyển giờ hoặc có thể xuất hiện hai lần tùy timezone rule.

Quy tắc cần xác định:

- Lịch dùng UTC hay timezone nghiệp vụ.
- Cách xử lý giờ không tồn tại hoặc bị lặp.
- Scheduler có lưu timezone database/version không.
- Trigger có dùng UTC timestamp hoặc local calendar date.
- Job có thể bị chạy hai lần khi đồng hồ/leader thay đổi không.

Với settlement, billing hoặc payroll, business date phải được xác định rõ. Không suy business date chỉ từ thời điểm process bắt đầu.

### Tránh hard-code timezone

Không dựa vào timezone mặc định của host/container. Ghi timezone trong schedule/config và kiểm tra khi deploy sang region khác. Dùng timezone database có cập nhật và test các mốc chuyển giờ.

### Schedule collision

Nhiều job có thể cùng bắt đầu vào đầu giờ, tạo burst lên database, object storage hoặc vendor API. Stagger schedule, giới hạn concurrency hoặc dùng queue khi phù hợp. Đánh giá cả collision giữa batch với backup, reporting, deployment và peak user traffic.

## 5. Thiết kế dependency graph và điều kiện khởi chạy

Một batch chỉ nên bắt đầu khi các điều kiện cần thiết đã đạt. Chạy quá sớm có thể xử lý dữ liệu thiếu; chạy quá muộn có thể bỏ lỡ deadline.

### Dependency cần thể hiện

- Upstream job và input dataset.
- File arrival hoặc completion marker.
- Database snapshot/watermark.
- Schema/version compatibility.
- External API hoặc vendor data feed.
- Secret, identity và permission.
- Downstream consumer và cutoff.
- Calendar/business-day dependency.

### DAG và dependency gate

~~~mermaid
flowchart TD
    A[Input arrives] --> B[Validate manifest and completeness]
    B --> C[Extract or snapshot]
    C --> D[Transform partitions]
    D --> E[Load results]
    E --> F[Reconcile totals and records]
    F --> G{Validation passed?}
    G -->|Yes| H[Publish completion marker]
    G -->|No| I[Quarantine and alert]
    H --> J[Downstream consumer]
~~~

Completion marker chỉ được phát sau khi output và validation đạt. Nếu marker phát quá sớm, downstream có thể sử dụng dữ liệu chưa hoàn chỉnh.

### Readiness gate cho input

- File có đúng naming convention và schema không?
- Có đủ partition/batch sequence không?
- Checksum hoặc manifest có khớp không?
- Watermark đã đạt cutoff chưa?
- Có record trùng hoặc khoảng dữ liệu bị thiếu không?
- Data producer đã xác nhận complete chưa?
- Có late-arriving data được phép không?

Không coi file xuất hiện là bằng chứng file đã hoàn chỉnh. Dùng atomic rename, manifest, checksum hoặc protocol xác nhận completion phù hợp.

## 6. Đo thời gian và throughput của batch

Thời gian chạy cần được đo theo các giai đoạn, không chỉ một duration tổng.

Các metric:

- Schedule-to-start delay.
- Input wait time.
- Queue wait time.
- Processing duration.
- Validation/reconciliation duration.
- End-to-end business completion time.
- Records/bytes/events processed.
- Throughput theo partition và toàn batch.
- Retry/restart duration.
- Backlog và oldest input age.
- Deadline slack hoặc lateness.

### Deadline slack

Deadline slack là thời gian còn lại trước deadline khi xét thời điểm hoàn tất dự kiến:

~~~text
deadline_slack =
    business_deadline
    - current_time
    - estimated_remaining_work
    - validation_and_handoff_buffer
~~~

Slack âm có nghĩa job không thể đạt deadline theo ước lượng hiện tại nếu không thay đổi cách xử lý hoặc phạm vi. Slack nhỏ là tín hiệu cần theo dõi và có thể cần escalation.

### Throughput không luôn tuyến tính

Thêm worker hoặc partition không nhất thiết làm job nhanh hơn. Bottleneck có thể là database lock, network, vendor quota, storage IOPS hoặc một bước tuần tự. Đo throughput theo stage và quan sát saturation.

### Phân biệt processing duration và end-to-end duration

Nếu job chờ input hai giờ rồi xử lý trong mười phút, processing duration đẹp nhưng dữ liệu vẫn trễ. Dashboard nên hiển thị cả scheduled time, input-ready time, actual start, validation end và business completion.

## 7. Ước lượng capacity và xử lý peak

Capacity planning cần xét kích thước dữ liệu, tốc độ tăng trưởng, thời gian cửa sổ và tài nguyên dùng chung.

### Các yếu tố

- Records/bytes mỗi partition.
- Input growth theo ngày/tháng.
- Processing cost theo record.
- Parallelism và partition count.
- CPU/memory/network/IOPS.
- Database connection/query/lock.
- Object storage throughput.
- Broker quota và consumer capacity.
- Vendor rate limit.
- Concurrent job và interactive workload.
- Recovery/replay workload khi thất bại.

### Kịch bản capacity

| Kịch bản | Mô tả | Mục tiêu |
|---|---|---|
| Normal | Volume thường ngày | Xác nhận baseline |
| Peak | Cuối tháng, campaign hoặc tăng trưởng | Kiểm tra deadline và headroom |
| Burst | Nhiều input đến cùng lúc | Kiểm tra admission control và queue |
| Degraded | Dependency chậm hoặc một worker mất | Kiểm tra deadline slack và fallback |
| Recovery | Backlog tích tụ cần xử lý bù | Xác định catch-up capacity |

### Capacity khi chạy bù

Sau outage, hệ thống có thể phải xử lý backlog cùng batch mới. Nếu chỉ có capacity đủ cho workload thường ngày, backlog sẽ tiếp tục tăng và tạo vòng lặp trễ. Tính catch-up rate và giới hạn tải để không làm ảnh hưởng interactive traffic.

### Không oversubscribe tài nguyên

Concurrency cao có thể làm cạn connection pool, memory hoặc vendor quota. Đặt limit theo job class, priority và shared resource. Scheduler/orchestrator cần có khả năng giới hạn tổng concurrency chứ không chỉ concurrency từng job.

## 8. Deadline miss và chính sách xử lý trễ

Deadline miss có thể do job không bắt đầu, input đến muộn, processing chậm, validation thất bại hoặc downstream không nhận output.

### Phân loại nguyên nhân

- Scheduler không trigger hoặc trigger trùng.
- Upstream data đến muộn hoặc thiếu.
- Queue/scheduler backlog.
- Capacity hoặc quota không đủ.
- Dependency outage/latency.
- Data skew hoặc partition bất thường.
- Lock contention hoặc storage bottleneck.
- Retry storm.
- Manual approval hoặc sign-off chậm.
- Validation/reconciliation không đạt.

### Chính sách khi trễ

Mỗi job cần định nghĩa:

- Khi nào phát cảnh báo sắp trễ.
- Khi nào đánh dấu deadline at risk.
- Ai quyết định tiếp tục, bỏ qua hoặc hủy.
- Có được chạy partial result không?
- Downstream có được dùng dữ liệu cũ không?
- Có cần thông báo business/customer không?
- Có thể chuyển sang degraded mode không?
- Khi nào phải mở incident?

Không tự động publish partial output chỉ để kịp giờ nếu dữ liệu chưa được xác minh. Với một số workflow, kết quả trễ nhưng đúng có thể an toàn hơn kết quả đúng giờ nhưng sai.

### Business date và late data

Nếu input đến sau cutoff, cần quy tắc late-arrival:

- Chấp nhận trong grace period.
- Đưa vào partition/period tiếp theo.
- Chạy adjustment/correction riêng.
- Reopen kỳ đã chốt theo approval.
- Từ chối và yêu cầu producer gửi lại.

Quy tắc phải được business owner phê duyệt vì ảnh hưởng báo cáo, hóa đơn, settlement hoặc nghĩa vụ pháp lý.

## 9. Thiết kế retry, resume và khả năng chạy lại

Khả năng chạy lại an toàn là yêu cầu quan trọng của batch readiness. Một job có thể thất bại sau khi đã xử lý một phần dữ liệu hoặc tạo side effect. Retry toàn bộ mà không hiểu trạng thái có thể tạo duplicate hoặc làm hỏng kết quả.

### Phân biệt các cơ chế

| Cơ chế | Ý nghĩa | Khi phù hợp |
|---|---|---|
| Retry | Thử lại cùng một operation sau lỗi tạm thời | Timeout, transient network error, throttling |
| Resume | Tiếp tục từ checkpoint đã lưu | Workflow dài, partition đã hoàn thành |
| Replay | Phát lại event/message hoặc input đã lưu | Consumer bug được sửa, cần xử lý lại event |
| Backfill | Chạy bù khoảng thời gian/partition bị thiếu | Missed schedule hoặc late data |
| Rerun | Chạy lại toàn job hoặc batch | Khi output có thể tái tạo an toàn |
| Rollback/compensation | Đảo hoặc bù side effect đã xảy ra | Workflow có giao dịch ngoài hệ thống |

Không dùng từ “rerun” chung cho mọi trường hợp. Runbook phải chỉ rõ operation nào được thực hiện và dữ liệu nào bị tác động.

### Idempotency

Một operation idempotent có thể được thực hiện lặp lại mà không làm thay đổi kết quả cuối ngoài lần thực hiện đầu tiên theo contract. Batch cần idempotency ở cấp phù hợp:

- Job run.
- Business date/period.
- Input file hoặc batch ID.
- Partition.
- Record/business key.
- External operation ID.

Ví dụ, khóa idempotency có thể kết hợp job name, business date, tenant và partition. Không dùng timestamp mỗi lần retry làm khóa mới nếu điều đó cho phép side effect trùng.

### Checkpoint

Checkpoint cần ghi:

- Input offset/partition/watermark.
- Record range đã xử lý.
- Output commit/version.
- Step status và attempt.
- Job run ID và idempotency key.
- Schema/code version.
- Thời điểm checkpoint và integrity marker.

Checkpoint phải được ghi theo thứ tự nhất quán với output. Nếu checkpoint được commit trước output, job có thể bỏ sót dữ liệu; nếu output được commit trước checkpoint, retry có thể xử lý trùng. Dùng transaction, atomic commit hoặc deduplication phù hợp.

### Retry policy

Xác định:

- Lỗi nào retry được và lỗi nào permanent.
- Max attempts.
- Exponential backoff và jitter.
- Retry budget theo thời gian.
- Retry-after khi provider yêu cầu.
- Dead-letter/quarantine cho poison input.
- Escalation khi hết retry.
- Cách tránh retry storm.

Không retry vô hạn. Retry có thể làm dependency đang lỗi quá tải hơn.

## 10. Kiểm soát duplicate và side effect

Batch thường tạo side effect như charge payment, gửi email, cấp quyền, phát event hoặc tạo file cho downstream. Đây là vùng cần đặc biệt chú ý khi chạy lại.

### Các biện pháp

- Business key và unique constraint.
- Idempotency key ổn định qua retry.
- Outbox/inbox pattern khi phù hợp.
- Deduplication store có retention đủ dài.
- External operation reference.
- Atomic output publish.
- Transactional state transition.
- Reconciliation sau rerun/replay.

### Exactly-once cần được diễn giải cẩn thận

Hệ thống phân tán thường không thể đảm bảo “exactly once” end-to-end chỉ bằng một cờ cấu hình. Có thể đạt effectively-once behavior cho một business operation bằng idempotency, deduplication, transactional boundary và reconciliation. Cần mô tả guarantee thực tế ở từng ranh giới.

### Side effect không thể đảo ngược

Nếu job gửi tiền, phát hóa đơn hoặc gửi thông báo, không giả định có thể rollback bằng cách xóa record. Cần compensation hoặc correction workflow được business owner phê duyệt. Trước khi rerun, xác định side effect nào đã hoàn tất và operation nào còn pending/unknown.

## 11. Xử lý partial failure và dữ liệu không hợp lệ

Một batch có thể hoàn thành một phần: một số partition thành công, một số thất bại; một file có record hợp lệ và record lỗi; một downstream nhận output nhưng downstream khác chưa nhận.

### Chính sách partial success

- All-or-nothing: chỉ publish khi toàn batch đạt.
- Partition-level success: partition đạt được publish riêng theo contract.
- Record-level quarantine: record lỗi được cách ly, phần còn lại tiếp tục.
- Staged output: ghi vào vùng tạm rồi promote khi validation đạt.
- Compensating action: sửa hoặc đảo side effect theo quy trình.

Chọn policy theo semantics nghiệp vụ. Không dùng partial success mặc định nếu downstream coi batch là một đơn vị nguyên tử.

### Quarantine và poison record

Record không hợp lệ cần có:

- Error category và reason.
- Source file/batch/partition.
- Record key hoặc vị trí.
- Schema/code version.
- Timestamp và attempt.
- Data classification và access control.
- Owner và remediation path.

Không đưa dữ liệu nhạy cảm nguyên văn vào log hoặc DLQ nếu không cần. Dùng reference hoặc redaction.

### Data reconciliation

Sau khi chạy:

- So sánh input/output count.
- So sánh amount/quantity/control total.
- Kiểm tra missing/duplicate key.
- Kiểm tra partition completeness.
- Xác minh checksum/file manifest.
- Kiểm tra referential integrity.
- Đối soát external provider reference.
- Kiểm tra watermark và data freshness.

Một job exit code 0 không thay thế reconciliation.

## 12. Backfill và replay có kiểm soát

Backfill có thể tạo tải lớn và ảnh hưởng dữ liệu lịch sử. Replay có thể tái kích hoạt side effect nếu consumer không idempotent. Cả hai cần được xem như change có scope, owner và approval.

### Trước khi backfill

- Xác định khoảng thời gian/partition.
- Xác minh input đầy đủ và schema compatibility.
- Xác định output overwrite, append hay versioned.
- Kiểm tra side effect và idempotency.
- Tính capacity cùng batch mới.
- Chọn throttle/concurrency.
- Xác định downstream có nhận dữ liệu lịch sử không.
- Có backup/snapshot hoặc rollback plan.
- Có business approval nếu sửa kỳ đã chốt.

### Trước khi replay

- Xác định event range/offset và consumer group.
- Xác minh consumer version đã sửa lỗi.
- Kiểm tra event retention và ordering.
- Xác định deduplication window.
- Kiểm tra side effect ngoài hệ thống.
- Chạy dry-run hoặc replay sample.
- Có rate limit và stop condition.
- Đối soát kết quả sau replay.

### Tránh catch-up storm

Nếu backlog lớn được phát lại cùng lúc với traffic mới, consumer có thể làm cạn database hoặc quota. Tính catch-up rate, throttle và ưu tiên business-critical partition. Giữ headroom cho interactive workload và các batch có deadline gần hơn.

## 13. Quản lý concurrency và overlapping runs

Hai run của cùng job có thể chồng lấn nếu run trước chưa kết thúc hoặc scheduler phát trigger trùng. Điều này có thể gây double processing, lock contention và output race.

### Chính sách overlap

- Forbid: không cho phép hai run đồng thời.
- Replace/cancel: run mới thay thế run cũ theo rule.
- Queue: run mới chờ run trước.
- Allow partitioned concurrency: chỉ chạy song song khi partition độc lập.
- Bounded concurrency: giới hạn số run/partition đồng thời.

### Lock và lease

Distributed lock hoặc lease có thể ngăn nhiều worker cùng xử lý một phạm vi. Cần xác định:

- Lock scope: job, business date, partition hay resource.
- Lease expiry và renewal.
- Fencing token để ngăn worker cũ tiếp tục ghi sau khi lease hết.
- Hành vi khi scheduler/worker restart.
- Cách phát hiện stale lock.
- Quyền giải phóng lock thủ công.

Không xóa lock chỉ vì job có vẻ bị treo trước khi xác minh worker và output state. Có thể gây hai worker cùng ghi dữ liệu.

### Job run identity

Mỗi lần chạy cần có run ID duy nhất và business key ổn định. Run ID dùng để truy vết attempt; business key giúp nhận diện cùng một kỳ xử lý qua retry/rerun.

## 14. Quan sát và cảnh báo batch

Batch cần metric riêng vì các chỉ số web request thông thường không phản ánh đầy đủ độ trễ và tính đầy đủ của dữ liệu.

### Metric theo run

- Scheduled time và actual start.
- Start delay và input wait.
- Run duration và stage duration.
- Status: success, failed, partial, cancelled, skipped.
- Attempt/retry count.
- Records/bytes processed.
- Throughput và processing rate.
- Checkpoint/partition progress.
- Validation/reconciliation status.
- Output publish time.
- Deadline slack/lateness.

### Metric theo backlog

- Pending run count.
- Queue depth và oldest item age.
- Late/missing input count.
- Unprocessed partition count.
- DLQ/quarantine size.
- Catch-up rate và estimated drain time.
- Number of overlapping runs.

### Alert nên có

- Job không bắt đầu sau grace period.
- Input không sẵn sàng trước cutoff.
- Dự báo không đạt deadline.
- Runtime vượt baseline/maximum duration.
- Retry vượt budget.
- Partial failure hoặc validation mismatch.
- Backlog/oldest age tăng nhanh.
- Job chạy trùng hoặc overlap trái policy.
- Scheduler heartbeat/leader mất.
- Completion marker không được phát.
- Downstream chưa nhận output.

### Business alert

Alert cần thể hiện business date/period, batch ID, số record, mức độ thiếu và deadline. “Job failed” không đủ để người trực biết kỳ dữ liệu nào bị ảnh hưởng.

### Tránh alert noise

Phân biệt một attempt fail nhưng tự retry thành công với business batch thất bại. Tuy nhiên, retry nhiều lần vẫn có thể báo warning nếu làm giảm deadline slack. Không suppress cảnh báo deadline chỉ vì job cuối cùng có thể hoàn tất.

## 15. Capacity, priority và fairness giữa các batch

Khi nhiều batch cùng dùng resource, cần có chính sách ưu tiên rõ ràng. Nếu không, một backfill lớn có thể làm trễ job settlement hoặc ảnh hưởng interactive service.

### Các cơ chế

- Queue theo priority/class of service.
- Concurrency limit theo job group.
- Resource quota và isolation.
- Throttle theo database/vendor.
- Schedule staggering.
- Separate worker pool cho critical job.
- Admission control khi backlog vượt ngưỡng.
- Pause/resume cho workload có thể trì hoãn.

### Ưu tiên theo deadline và impact

Ưu tiên không chỉ theo thời điểm đến trước. Xét:

- Deadline còn bao lâu.
- Business criticality.
- Data freshness.
- Downstream dependency.
- Cost khi trễ.
- Resource demand.
- Có thể chạy bù sau hay không.

Không để job low-priority chiếm toàn bộ worker chỉ vì nó có lượng dữ liệu lớn. Cũng không starve job nền mãi mãi; cần fairness hoặc quota tối thiểu.

### Interactive workload protection

Batch có thể chạy ngoài giờ nhưng production traffic không nhất thiết bằng không. Giới hạn CPU/IO, database query concurrency và network bandwidth; tự động giảm batch rate khi interactive latency hoặc saturation vượt ngưỡng.

## 16. Security và data governance cho batch

Batch thường có quyền đọc/ghi lượng dữ liệu lớn. Một lỗi permission có thể ảnh hưởng nhiều tenant hoặc toàn bộ kỳ dữ liệu.

Kiểm tra:

- Service identity riêng cho từng job/workflow.
- Least privilege theo input/output và environment.
- Secret lấy từ secret manager, có rotation.
- Encryption in transit và at rest.
- Data classification và masking.
- Tenant boundary và partition authorization.
- Audit cho read/write/export.
- Access tới DLQ/quarantine.
- Retention và deletion policy.
- Artifact/code provenance và dependency scan.
- Approval cho ad hoc rerun/backfill.

### Tránh credential dùng chung

Credential dùng chung giữa nhiều job làm khó truy vết và thu hồi quyền. Ưu tiên identity riêng hoặc scope riêng. Nếu buộc dùng shared identity, phải có mapping rõ job, permission và audit.

### Bảo vệ dữ liệu trung gian

File tạm, staging table, checkpoint và quarantine có thể chứa dữ liệu nhạy cảm. Áp dụng access control, encryption, retention và cleanup giống dữ liệu chính.

## 17. Runbook cho batch failure

Runbook cần hướng dẫn xác định run nào lỗi, dữ liệu nào đã xử lý, deadline còn bao lâu và operation recovery nào an toàn.

### Thông tin đầu runbook

- Job/workflow name và owner.
- Business purpose và criticality.
- Schedule/timezone và deadline.
- Input/output location.
- Dashboard và log/trace query.
- Upstream/downstream contact.
- Dependency/vendor contact.
- Quyền thao tác và approval.
- Retry/resume/replay/backfill policy.
- Reconciliation query/report.

### Quy trình triage

1. Xác định job ID, run ID, business date và attempt.
2. Xác minh scheduler trigger và actual start.
3. Kiểm tra input readiness, manifest, checksum và watermark.
4. Xem stage/partition/checkpoint đã hoàn tất.
5. Kiểm tra dependency, quota, resource và lock.
6. Xác định output/side effect đã được commit tới đâu.
7. Tính deadline slack và business impact.
8. Chọn retry, resume, quarantine, replay hoặc backfill theo policy.
9. Đối soát kết quả và thông báo downstream.
10. Ghi incident/action nếu cần.

### Điều kiện dừng

- Không xác định được output/side effect đã commit.
- Idempotency hoặc deduplication không được chứng minh.
- Input bị thiếu hoặc checksum không khớp.
- Rerun có thể tạo giao dịch/notification trùng.
- Data corruption hoặc schema mismatch.
- Quota/resource đang gây ảnh hưởng service khác.
- Deadline hoặc business policy yêu cầu phê duyệt.

Trong các trường hợp này, dừng tự động retry và escalation tới owner phù hợp. Không chạy lại toàn batch chỉ để xóa trạng thái failed.

## 18. Ví dụ: batch settlement cuối ngày

Một dịch vụ xử lý settlement từ giao dịch trong ngày. Workflow gồm nhận file giao dịch, xác minh manifest, chuẩn hóa record, đối chiếu với payment provider, tính tổng, ghi settlement result và phát completion event cho hệ thống tài chính.

**Lịch và deadline:** Input phải đến trước cutoff theo business timezone. Workflow dự kiến bắt đầu sau khi file complete và phải hoàn tất validation trước giờ hệ thống tài chính nhận kết quả. Business date được gắn với kỳ settlement, không lấy theo thời điểm container khởi động.

**Dependency:** Job phụ thuộc object storage, payment provider API, database, secret manager và downstream finance consumer. Mỗi dependency có timeout/quota assumption và owner. Input chỉ được chấp nhận khi manifest, checksum và số partition hợp lệ.

**Processing:** File được chia partition theo business key. Mỗi partition ghi checkpoint và control total. Output được ghi vào staging area; chỉ publish completion marker sau khi toàn bộ partition và reconciliation đạt.

**Failure:** Nếu worker restart sau khi provider đã xử lý một số operation, runbook tra cứu external operation reference và idempotency key trước khi retry. Partition đã commit được resume; partition lỗi được retry có giới hạn. Record sai schema được quarantine và báo data owner.

**Backfill:** Nếu phát hiện thiếu một partition của business date đã đóng, backfill cần approval của finance owner. Nhóm xác định output version, downstream correction, capacity và cách ngăn duplicate settlement. Không overwrite kỳ đã chốt mà không có audit.

**Giám sát:** Dashboard hiển thị input arrival, scheduled/actual start, records, partition progress, provider latency, retry, reconciliation variance, deadline slack và completion event. Alert phát khi input trễ, slack thấp, variance khác không hoặc downstream chưa acknowledge.

Ví dụ cho thấy batch readiness cần kết hợp schedule, business deadline, data completeness, idempotency, reconciliation và approval cho backfill. Một job kết thúc thành công về kỹ thuật chưa đủ nếu settlement total hoặc downstream acknowledgement chưa đúng.

## 19. Mẫu batch job specification

~~~yaml
batch_job:
  id: "daily-settlement"
  service: "payments-platform"
  owner: "[accountable owner]"
  business_owner: "[business owner]"
  criticality: "critical"
  trigger:
    type: "scheduled-after-input-ready"
    timezone: "[business timezone]"
    schedule: "[approved schedule]"
    input_cutoff: "[cutoff]"
  deadline:
    business_completion: "[deadline with timezone]"
    downstream_cutoff: "[downstream cutoff]"
    late_data_policy: "[approved policy]"
  input:
    source: "[source reference]"
    manifest_required: true
    checksum_required: true
    expected_partitions: "[expected scope]"
  processing:
    partition_key: "[business key]"
    max_concurrency: "[approved limit]"
    checkpoint: "enabled"
    idempotency_scope: "business-date-and-partition"
    overlap_policy: "forbid"
  output:
    staging_location: "[controlled reference]"
    publish_condition: "validation-passed"
    completion_marker: "[marker reference]"
  recovery:
    retry_policy: "[policy reference]"
    resume_supported: true
    replay_approval: "[approval policy]"
    backfill_approval: "[business owner]"
  observability:
    dashboard: "[dashboard reference]"
    runbook: "[runbook reference]"
    alert_policy: "[alert policy reference]"
~~~

## 20. Mẫu run record và checkpoint

~~~yaml
batch_run:
  job_id: "daily-settlement"
  run_id: "[unique run ID]"
  business_key: "[business date/period]"
  attempt: 1
  schedule:
    scheduled_at: "[timestamp]"
    actual_started_at: "[timestamp]"
    input_ready_at: "[timestamp]"
    deadline_at: "[timestamp]"
  execution:
    code_version: "[artifact digest]"
    schema_version: "[schema version]"
    status: "running"
    stage: "transform"
    partitions:
      completed: "[count]"
      failed: "[count]"
      pending: "[count]"
  checkpoint:
    last_committed_partition: "[partition key]"
    input_watermark: "[watermark]"
    output_version: "[staging version]"
    committed_at: "[timestamp]"
  recovery:
    retry_count: 0
    idempotency_reference: "[stable key reference]"
    side_effect_status: "[known/unknown/none]"
  validation:
    input_count: "[count]"
    output_count: "[count]"
    control_total: "[value/reference]"
    reconciliation_status: "pending"
~~~

## 21. Mẫu backfill/replay approval

~~~yaml
batch_reprocessing_request:
  request_id: "[request ID]"
  job_id: "[job ID]"
  original_run_id: "[run ID]"
  operation: "backfill"
  scope:
    business_period: "[start/end]"
    partitions: "[partition list/reference]"
    input_version: "[input manifest/version]"
  reason: "[evidence-based reason]"
  impact:
    downstream_consumers: "[consumer list]"
    side_effects: "[side effect assessment]"
    duplicate_risk: "[assessment]"
    capacity_impact: "[assessment]"
  controls:
    dry_run: true
    idempotency: "[mechanism]"
    throttle: "[approved limit]"
    stop_condition: "[condition]"
    reconciliation: "[validation plan]"
  approvals:
    technical_owner: "[approver]"
    business_owner: "[approver]"
    data_owner: "[approver if required]"
  execution:
    planned_at: "[timestamp]"
    operator: "[operator]"
    status: "pending"
~~~

Các mẫu trên là cấu trúc tham khảo. Dùng timestamp có timezone, reference có kiểm soát quyền và giá trị đo thực tế. Không đưa credential, dữ liệu khách hàng hoặc secret vào manifest/run record.

## 22. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác minh batch có thể chạy theo lịch và deadline nghiệp vụ, xử lý đúng dữ liệu, quan sát được tiến độ và phục hồi an toàn sau lỗi.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Job inventory | Job specification, owner và criticality | Có biết tất cả batch production và người chịu trách nhiệm không? |
| Schedule/timezone | Schedule definition, business calendar và DST test | Job chạy đúng business date và tránh trigger trùng không? |
| Deadline | Scheduled/actual/input-ready/completion timestamp | Có đo được thời gian hoàn tất nghiệp vụ không? |
| Dependency/DAG | Dependency graph và input-ready gate | Job có bắt đầu khi input thực sự hoàn chỉnh không? |
| Capacity | Load test, throughput, concurrency và catch-up test | Có đủ capacity trong peak và recovery không? |
| Data correctness | Manifest, checksum, control total và reconciliation | Output có đầy đủ, đúng và không trùng không? |
| Retry/resume | Retry policy, checkpoint và idempotency test | Có thể tiếp tục sau lỗi mà không tạo side effect trùng không? |
| Backfill/replay | Approval workflow, dry-run và scope control | Chạy lại dữ liệu có được kiểm soát không? |
| Overlap/concurrency | Lock/lease policy và overlapping-run test | Có ngăn hai run xử lý cùng business scope không? |
| Observability | Run dashboard, backlog, deadline slack và alert | Người trực có phát hiện job trễ hoặc thiếu dữ liệu không? |
| Security/data | Service identity, secret, access và retention | Batch có quyền tối thiểu và bảo vệ dữ liệu không? |
| Runbook | Triage, recovery, reconciliation và escalation | Người trực biết cách xử lý từng trạng thái lỗi không? |
| Downstream | Completion marker, acknowledgement và consumer contract | Downstream chỉ nhận output đã xác minh không? |
| Governance | Business owner, approval và exception | Ai quyết định partial result, late data hoặc backfill? |
| Exercise | Failure, restart, replay và deadline test | Quy trình đã được diễn tập thực tế chưa? |

### Tiêu chí sẵn sàng tối thiểu

Trước khi batch được đưa vào production, cần chứng minh:

- Job có technical owner, business owner và criticality.
- Schedule, timezone, business date và deadline được định nghĩa.
- Input readiness và dependency gate được xác minh.
- Peak volume, throughput và recovery capacity đã được kiểm tra.
- Job có run ID, checkpoint và trạng thái từng stage/partition.
- Retry/resume/replay/backfill có policy và owner rõ.
- Idempotency, duplicate prevention và side effect được kiểm thử.
- Output chỉ publish sau khi validation/reconciliation đạt.
- Overlapping run và concurrency được kiểm soát.
- Deadline miss, late data và partial success có business policy.
- Dashboard/alert đo start delay, duration, backlog và deadline slack.
- Runbook có bước triage, stop condition và recovery.
- Ad hoc rerun/backfill có approval và audit.
- Security identity, secret và dữ liệu trung gian được bảo vệ.
- Failure exercise và handoff đã có evidence.

Nếu không chứng minh được trạng thái side effect hoặc tính idempotent, không tự động rerun một batch có tác động tài chính hoặc nghiệp vụ quan trọng. Dừng, đối soát và escalation trước khi chạy lại.

## 23. Những sai lầm thường gặp

**Coi lịch chạy là deadline.** Job bắt đầu đúng giờ vẫn có thể hoàn tất quá muộn. Đo business completion và deadline slack.

**Chỉ đo process duration.** Input wait và validation có thể kéo dài. Theo dõi toàn bộ timeline.

**Dùng timezone mặc định của host.** Có thể lệch business date hoặc chạy trùng khi DST. Khai báo timezone và test chuyển giờ.

**Cho phép overlap không kiểm soát.** Hai run có thể ghi trùng hoặc tranh lock. Đặt overlap policy và fencing phù hợp.

**Retry toàn batch sau mọi lỗi.** Có thể tạo side effect trùng. Xác định commit state và idempotency trước retry.

**Checkpoint không nhất quán với output.** Có thể bỏ sót hoặc xử lý trùng record. Đồng bộ checkpoint với commit.

**Giả định exactly-once end-to-end.** Guarantee thường chỉ có trong một boundary. Mô tả idempotency và deduplication thực tế.

**Publish partial output quá sớm.** Downstream có thể sử dụng dữ liệu thiếu. Dùng staging và completion gate.

**Backfill không tính tải.** Có thể gây catch-up storm và ảnh hưởng interactive service. Throttle và tính capacity chung.

**Không đối soát sau rerun.** Job có thể exit 0 nhưng tổng tiền hoặc số record sai. Kiểm tra control total và external reference.

**Alert chỉ báo job failed.** Người trực không biết business date, deadline hay partition bị ảnh hưởng. Thêm context vận hành.

**Không có owner cho job cũ.** Job vẫn chạy nhưng không ai xử lý. Duy trì inventory và ownership review.

## 24. Checklist kết thúc đánh giá

Trước khi ORR xác nhận batch workload đã sẵn sàng, hãy kiểm tra:

- Inventory job có owner, business purpose và criticality.
- Schedule/timezone, business date và deadline được định nghĩa.
- Input manifest, checksum, watermark và late-data policy rõ.
- Dependency DAG và completion marker được kiểm chứng.
- Peak, burst, overlap và catch-up capacity được đo.
- Runtime, throughput, queue wait và deadline slack có metric.
- Run ID, attempt, checkpoint và partition state được lưu.
- Retry/resume/replay/backfill được phân biệt và có policy.
- Idempotency và duplicate prevention được thử với side effect thực.
- Partial success, quarantine và reconciliation có quy tắc.
- Overlap policy, lock/lease và fencing được kiểm tra.
- Downstream chỉ nhận output đã validation.
- Alert có business date, deadline, owner và runbook.
- Rerun/backfill cần approval, throttle và audit.
- Security identity, secret và dữ liệu trung gian được bảo vệ.
- Runbook có stop condition và cách xác minh phục hồi.
- Failure exercise chứng minh deadline, recovery và data correctness.
- Residual risk và exception có owner/approver.

Đánh giá batch cùng lịch chạy, thời hạn và khả năng chạy lại giúp tổ chức bảo đảm dữ liệu được xử lý đúng kỳ, đúng hạn và có thể phục hồi khi lỗi xảy ra. Khi lịch gắn với business timezone, deadline được đo tới lúc downstream chấp nhận, còn retry/checkpoint/idempotency và reconciliation được kiểm chứng, nhóm có thể vận hành batch với rủi ro có kiểm soát. Một job chỉ thực sự sẵn sàng khi người trực biết nó đang xử lý dữ liệu nào, đã commit tới đâu, còn bao nhiêu thời gian và cách tiếp tục mà không tạo kết quả trùng hoặc sai.
