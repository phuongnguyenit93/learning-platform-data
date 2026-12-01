# Ngăn chạy chồng hoặc bỏ sót tác vụ theo lịch

Một tác vụ theo lịch có thể chạy trên nhiều instance, mất thời gian lâu hơn chu kỳ kích hoạt, bị gián đoạn giữa chừng hoặc không chạy khi scheduler gặp sự cố. Nếu hai instance cùng xử lý một kỳ công việc, hệ thống có thể gửi thông báo trùng, tạo báo cáo hai lần, ghi đè dữ liệu hoặc thu tiền lặp. Nếu một kỳ chạy bị bỏ qua mà không được phát hiện, dữ liệu có thể cũ, đối soát bị thiếu hoặc SLA nghiệp vụ bị vi phạm.

Ngăn chạy chồng và phát hiện tác vụ bị bỏ sót là hai yêu cầu liên quan nhưng khác nhau. **Concurrency control** quyết định instance nào được phép xử lý một công việc tại một thời điểm. **Missed-run detection** xác định kỳ chạy dự kiến nào chưa được bắt đầu hoặc hoàn tất đúng hạn, sau đó quyết định chạy bù, gộp, bỏ qua hay yêu cầu con người xử lý.

Trong Operational Readiness Review (ORR), nhóm cần chứng minh lịch chạy có định danh rõ ràng, có chính sách xử lý khi nhiều trigger cùng đến, có cơ chế phối hợp giữa các instance, có thể phục hồi sau restart hoặc mất kết nối, và có tín hiệu phát hiện lịch chạy bị trễ hoặc bị bỏ qua. Cơ chế cần bảo vệ dữ liệu bằng idempotency, checkpoint và audit; việc dùng distributed lock đơn lẻ không đủ để bảo đảm tác vụ không bao giờ chạy trùng.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, tác vụ theo lịch là một phần của năng lực vận hành. Bài học này tập trung vào cách thiết kế scheduler và worker để tránh chạy chồng, tránh bỏ sót kỳ chạy, xử lý retry và catch-up có kiểm soát, đồng thời cung cấp bằng chứng về trạng thái công việc trong production.

## 1. Phân biệt scheduler, trigger, job và execution

Các thuật ngữ cần được dùng nhất quán:

- **Schedule:** quy tắc xác định thời điểm hoặc chu kỳ một công việc cần chạy, ví dụ mỗi 15 phút hoặc lúc 02:00 theo giờ địa phương.
- **Scheduler:** thành phần tính toán lịch và phát tín hiệu khởi chạy công việc.
- **Trigger:** sự kiện yêu cầu bắt đầu một lần chạy, có thể đến từ cron, timer, API, queue hoặc thao tác thủ công.
- **Job:** định nghĩa công việc cần thực hiện, gồm logic, tham số, timeout, concurrency policy và owner.
- **Execution/run:** một lần thực thi cụ thể của job, gắn với một run ID và một scheduled time.
- **Worker:** tiến trình nhận và thực hiện execution.
- **Lease/lock:** quyền sở hữu có thời hạn để điều phối việc thực hiện giữa nhiều instance.
- **Misfire:** một lần chạy dự kiến không được scheduler kích hoạt đúng thời điểm hoặc trong cửa sổ cho phép.

Một job có thể có nhiều execution đồng thời nếu thiết kế cho phép, chẳng hạn xử lý các partition độc lập. Ngược lại, một job đối soát toàn bộ số dư có thể yêu cầu chỉ một execution hoạt động tại một thời điểm.

Không đồng nhất số lần scheduler gửi trigger với số lần nghiệp vụ thực sự được hoàn tất. Trigger có thể bị gửi lại; worker có thể chết sau khi thực hiện side effect nhưng trước khi ghi nhận thành công; scheduler có thể restart và phát lại một kỳ chạy.

## 2. Nhận diện rủi ro chạy chồng và bỏ sót

### Chạy chồng (overlap)

Chạy chồng xảy ra khi hai hoặc nhiều execution của cùng một phạm vi công việc hoạt động đồng thời ngoài chính sách cho phép. Nguyên nhân thường gặp:

- Có nhiều replica của ứng dụng cùng đăng ký một cron.
- Scheduler phát trigger mới trong khi lần chạy trước chưa hoàn tất.
- Hai node cùng nhận một message do visibility timeout hoặc consumer rebalance.
- Lock hết hạn khi worker cũ vẫn đang chạy.
- Retry được kích hoạt trước khi xác định execution cũ đã dừng hay chưa.
- Operator chạy thủ công trong lúc lịch tự động vẫn hoạt động.
- Job được deploy hai phiên bản cùng thực thi trong giai đoạn rolling update.

### Bỏ sót (missed run)

Một kỳ chạy bị bỏ sót hoặc không hoàn tất có thể do:

- Scheduler ngừng hoạt động tại thời điểm trigger.
- Node restart hoặc container bị evict.
- Queue không nhận được message hoặc message hết hạn.
- Lịch cấu hình sai múi giờ hoặc daylight saving time.
- Job bị disable mà không có người theo dõi.
- Worker hết capacity và backlog vượt quá cửa sổ xử lý.
- Job lỗi liên tục, hết retry hoặc rơi vào dead-letter queue.
- Distributed lock bị giữ lâu hoặc không thể acquire.
- Kỳ chạy đã được đánh dấu hoàn tất nhầm dù xử lý nghiệp vụ chưa xong.

### Tác động

| Loại tác vụ | Chạy chồng có thể gây ra | Bỏ sót có thể gây ra |
|---|---|---|
| Tính hóa đơn | Tạo hóa đơn hoặc bút toán trùng | Hóa đơn phát hành trễ |
| Đồng bộ dữ liệu | Ghi đè phiên bản mới bằng dữ liệu cũ | Dữ liệu giữa hệ thống lệch nhau |
| Gửi thông báo | Gửi nhiều lần cho cùng người nhận | Bỏ lỡ thông báo theo cam kết |
| Cleanup/retention | Xóa nhầm dữ liệu đang được sử dụng | Dữ liệu hết hạn còn tồn tại |
| Đối soát | Đọc và khóa cùng tập dữ liệu, kết quả không nhất quán | Chậm phát hiện sai lệch |
| Báo cáo định kỳ | Sinh nhiều bản báo cáo hoặc ghi đè | Báo cáo không có khi cần |
| Payment settlement | Gửi yêu cầu thanh toán lặp | Chậm ghi nhận hoặc thanh toán |

Phải đánh giá theo tác động nghiệp vụ, không chỉ theo trạng thái kỹ thuật của scheduler.

## 3. Xác định concurrency policy cho từng job

Không có một chính sách concurrency phù hợp cho mọi loại job. Mỗi job cần khai báo rõ có được phép chạy đồng thời hay không và phạm vi nào được xem là cùng một công việc.

Các chính sách phổ biến:

| Chính sách | Hành vi khi trigger mới đến lúc job cũ còn chạy | Trường hợp phù hợp |
|---|---|---|
| Allow | Cho phép execution mới chạy song song | Partition độc lập, mỗi execution có phạm vi dữ liệu riêng |
| Forbid/Skip | Bỏ hoặc trì hoãn trigger mới cho đến khi execution hiện tại kết thúc | Job toàn cục không được chồng lấn |
| Queue | Xếp trigger mới vào hàng đợi để chạy sau | Cần xử lý đủ mọi kỳ chạy theo thứ tự |
| Replace/Cancel previous | Yêu cầu hủy execution cũ rồi chạy execution mới | Tính toán mới thay thế kết quả cũ, có thể hủy an toàn |
| Coalesce | Gộp nhiều kỳ bị dồn thành một execution đại diện | Job chỉ cần xử lý trạng thái hiện tại hoặc khoảng thời gian gộp |

Tên gọi và semantics phụ thuộc scheduler. Cần kiểm tra hành vi thực tế khi job chạy lâu, worker mất kết nối hoặc cancel không thành công.

### Ví dụ chọn policy

- Báo cáo tổng hợp toàn bộ ngày: thường không nên có hai execution cùng ngày ghi vào cùng một output.
- Đồng bộ từng tenant: có thể chạy song song giữa tenant, nhưng chỉ một execution cho mỗi tenant và kỳ đồng bộ.
- Gửi email chiến dịch: có thể chia batch song song nếu có idempotency key theo recipient và campaign.
- Rebuild search index: execution mới có thể thay thế execution cũ nếu có cơ chế publish index nguyên tử và hủy worker an toàn.
- Cleanup dữ liệu: cần tránh hai job cùng xóa một partition hoặc xóa dữ liệu mới phát sinh.

Ghi policy trong job registry hoặc cấu hình được quản lý. Không để concurrency behavior chỉ nằm trong kiến thức của người viết code.

## 4. Phạm vi khóa: toàn cục, theo job hay theo partition

Khóa quá rộng có thể làm giảm throughput; khóa quá hẹp có thể không ngăn được hai execution xung đột.

Các phạm vi thường gặp:

- **Global lock:** chỉ một execution trong toàn bộ hệ thống được chạy. Dùng cho công việc thực sự toàn cục.
- **Per-job lock:** mỗi job có tối đa một execution đang giữ quyền.
- **Per-schedule-period lock:** mỗi kỳ lịch chỉ có một execution, nhưng các kỳ khác có thể chạy song song nếu an toàn.
- **Per-tenant lock:** một tenant chỉ có một execution, các tenant khác chạy độc lập.
- **Per-partition lock:** chỉ một worker xử lý partition cụ thể.
- **Per-resource lock:** khóa theo tài nguyên nghiệp vụ như account, invoice batch hoặc customer group.

Ví dụ, một job đồng bộ 10.000 tenant có thể dùng khóa theo tenant thay vì global lock. Điều đó cho phép tăng throughput nhưng vẫn ngăn hai worker cập nhật cùng một tenant đồng thời.

### Thiết kế lock key

Lock key cần ổn định, duy nhất và phản ánh phạm vi xung đột:

~~~text
job:daily-ledger-close:2026-12-01
job:tenant-sync:tenant-482
job:invoice-export:2026-12-01:region-apac
job:cleanup:partition-2026-12
~~~

Không dùng tên hiển thị dễ thay đổi làm định danh khóa nếu có service/job ID ổn định. Chuẩn hóa chữ hoa/thường, encoding và separator để hai instance không tạo hai lock key khác nhau cho cùng một phạm vi.

## 5. Vì sao mutex trong bộ nhớ không đủ cho nhiều instance?

Mutex, synchronized block hoặc biến boolean trong bộ nhớ chỉ phối hợp các thread trong cùng một process. Nếu ứng dụng chạy ba replica, mỗi replica có mutex riêng. Cả ba có thể cùng thấy trạng thái local là chưa chạy và bắt đầu một execution.

Local mutex vẫn hữu ích để ngăn hai thread trong một instance xử lý cùng một công việc. Nhưng khi có nhiều process, container, node hoặc region, cần cơ chế phối hợp dùng chung như:

- Database row hoặc advisory lock.
- Distributed lock service.
- Durable queue với cơ chế claim message.
- Leader election kết hợp với cơ chế chống stale writer.
- Atomic claim trên bảng job execution.

Không giả định scheduler chỉ chạy một instance trong production vì deployment, autoscaling hoặc failover có thể tạo nhiều replica trong tương lai.

## 6. Distributed lock và lease

Distributed lock cho phép nhiều instance cùng yêu cầu quyền sở hữu một tài nguyên, nhưng chỉ một bên được cấp quyền trong một thời điểm theo semantics của hệ thống lock.

Một lease là quyền sở hữu có thời hạn. Worker phải gia hạn lease khi còn làm việc. Nếu worker mất kết nối hoặc chết, lease hết hạn để worker khác có thể tiếp quản.

Một bản ghi lease có thể gồm:

| Field | Mục đích |
|---|---|
| lock_key | Phạm vi công việc được khóa |
| owner_id | Định danh instance hoặc execution đang giữ |
| lease_until | Thời điểm hết hạn theo clock của nguồn authoritative |
| fencing_token | Số thế hệ tăng đơn điệu khi cấp quyền mới |
| acquired_at | Thời điểm nhận quyền |
| heartbeat_at | Lần gia hạn gần nhất |

### Luồng acquire và release

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant L as Shared lock store
    participant B as Worker B
    A->>L: Acquire lock key K
    L-->>A: Granted, lease + token 41
    B->>L: Acquire lock key K
    L-->>B: Denied / wait
    A->>L: Renew lease
    L-->>A: Renewed
    A->>L: Release with owner and token 41
    L-->>A: Released
    B->>L: Acquire lock key K
    L-->>B: Granted, lease + token 42
~~~

Release phải kiểm tra owner/token hiện tại. Không xóa lock chỉ bằng lock key, vì một worker cũ có thể thức dậy sau khi lease đã được cấp cho worker mới và vô tình xóa quyền sở hữu mới.

### Lease duration và heartbeat

- Lease quá ngắn làm worker bình thường mất quyền khi job chạy lâu hoặc mạng chậm.
- Lease quá dài làm recovery chậm sau khi worker chết.
- Heartbeat quá thường xuyên tạo tải lên lock store.
- Heartbeat quá thưa làm tăng khả năng lease hết hạn trước khi worker nhận ra.
- Gia hạn thất bại phải khiến worker ngừng bắt đầu side effect mới và chuyển sang trạng thái an toàn.

Chọn thời gian dựa trên thời gian xử lý, độ trễ mạng, thời gian pause của runtime và đặc tính lock store. Có thể dùng lease duration dài hơn nhiều lần heartbeat interval, nhưng phải kiểm thử failure mode thực tế.

## 7. Race condition khi lease hết hạn

Một distributed lock có TTL không tự đảm bảo worker cũ đã dừng. Ví dụ:

1. Worker A nhận lease.
2. A bị pause lâu do garbage collection hoặc mất mạng.
3. Lease của A hết hạn.
4. Worker B nhận lease mới và bắt đầu xử lý.
5. A hoạt động trở lại và tiếp tục ghi dữ liệu.

Lúc này A và B có thể cùng ghi dù lock store chỉ cấp một lease hiện hành. Đây là lý do cần fencing token hoặc một cơ chế tương đương ở nơi nhận thao tác ghi.

### Fencing token

Fencing token là số tăng đơn điệu mỗi khi quyền sở hữu mới được cấp. Storage hoặc downstream system từ chối thao tác mang token cũ hơn token đã chấp nhận.

Ví dụ:

- Worker A nhận token 41.
- Lease hết hạn, Worker B nhận token 42.
- Storage đã chấp nhận token 42.
- Nếu A gửi write với token 41, storage từ chối vì token đã cũ.

Fencing chỉ hiệu quả nếu hệ thống nhận side effect thực sự kiểm tra token hoặc version. Chỉ tạo token trong ứng dụng mà không truyền và kiểm tra ở resource được bảo vệ thì không ngăn được stale writer.

### Khi không thể dùng fencing token

Nếu downstream API không hỗ trợ fencing, hãy kết hợp các biện pháp:

- Idempotency key ổn định.
- Conditional write hoặc optimistic concurrency.
- Database transaction và unique constraint.
- Kiểm tra lease ngay trước thao tác không thể đảo ngược.
- Giới hạn quyền ghi vào một service trung gian có thể xác thực generation.
- Thiết kế thao tác theo kiểu append-only và reconciliation.

Không tuyên bố lock TTL bảo đảm exactly-once khi downstream không có cơ chế chống stale execution.

## 8. Dùng database để claim execution một cách nguyên tử

Một cách triển khai phổ biến là lưu trạng thái execution trong database và dùng transaction để claim một kỳ chạy. Các worker cạnh tranh cùng một record; database đảm bảo chỉ một worker đổi trạng thái từ pending sang running thành công.

Một bảng execution có thể chứa:

| Field | Ý nghĩa |
|---|---|
| job_id | Định danh job |
| scheduled_for | Kỳ lịch dự kiến |
| partition_key | Phạm vi dữ liệu nếu job được chia partition |
| run_id | ID duy nhất của execution |
| status | pending, running, succeeded, failed, skipped, expired |
| owner_id | Worker đang claim |
| attempt | Số lần thử |
| lease_until | Hạn claim hoặc lease |
| heartbeat_at | Lần cập nhật tiến độ gần nhất |
| started_at / finished_at | Thời điểm bắt đầu/kết thúc |
| last_error | Thông tin lỗi đã được làm sạch |

Tạo unique constraint cho khóa nghiệp vụ của một kỳ chạy, ví dụ:

~~~sql
CREATE UNIQUE INDEX uq_job_period_partition
ON job_execution (job_id, scheduled_for, partition_key);
~~~

Nếu job không chia partition, dùng một giá trị partition chuẩn như chuỗi rỗng hoặc một sentinel được thống nhất. Cần xử lý NULL theo semantics của database vì một số hệ quản trị cho phép nhiều NULL trong unique index.

### Atomic claim

Mẫu khái niệm:

~~~sql
BEGIN;

SELECT run_id
FROM job_execution
WHERE status = 'pending'
  AND scheduled_for <= CURRENT_TIMESTAMP
ORDER BY scheduled_for
LIMIT 1
FOR UPDATE SKIP LOCKED;

UPDATE job_execution
SET status = 'running',
    owner_id = :worker_id,
    started_at = CURRENT_TIMESTAMP,
    heartbeat_at = CURRENT_TIMESTAMP,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '2 minutes',
    attempt = attempt + 1
WHERE run_id = :claimed_run_id
  AND status = 'pending';

COMMIT;
~~~

Đây là ví dụ theo cú pháp gần PostgreSQL, không phải SQL portable. Trong code thực tế, SELECT và UPDATE phải nằm trong cùng transaction; kiểm tra số dòng UPDATE đúng một; nếu không có record thì worker không được chạy. Cần xác minh semantics của isolation level, row lock, clock và timeout trên database đang dùng.

Không giữ transaction database mở trong toàn bộ thời gian job chạy dài. Hãy claim trong transaction ngắn, sau đó dùng lease/heartbeat hoặc trạng thái execution để theo dõi tiến độ.

## 9. Durable queue và competing consumers

Một lựa chọn khác là đưa mỗi execution vào durable queue. Nhiều worker có thể cùng poll queue nhưng message chỉ được giao theo cơ chế visibility/acknowledgment của broker.

Luồng điển hình:

1. Scheduler tạo message có job ID, scheduled time và idempotency key.
2. Broker lưu message bền vững.
3. Worker nhận message với visibility timeout hoặc lease.
4. Worker thực hiện công việc.
5. Sau khi commit kết quả, worker acknowledge message.
6. Nếu worker chết hoặc không acknowledge, broker có thể giao lại message.

Giao lại message là hành vi bình thường của nhiều hệ thống queue. Do đó consumer phải idempotent. Không giả định một message chỉ được giao đúng một lần.

### Visibility timeout

Visibility timeout quá ngắn có thể khiến broker giao lại message trong khi worker đầu vẫn chạy. Timeout quá dài làm chậm recovery khi worker chết.

Với job dài:

- Gia hạn visibility timeout hoặc heartbeat theo cơ chế broker.
- Chọn timeout ban đầu có căn cứ.
- Worker phải dừng hoặc ngừng side effect khi không thể gia hạn.
- Acknowledge chỉ sau khi kết quả bền vững.
- Dùng idempotency key để xử lý redelivery.

Nếu broker có cơ chế dead-letter, cần theo dõi số message và tuổi message trong DLQ. Message vào DLQ không có nghĩa job đã được xử lý; đó là công việc cần triage hoặc replay có kiểm soát.

## 10. Idempotency để chịu được trigger và retry trùng

Idempotency là thuộc tính giúp thực hiện lại cùng một yêu cầu mà không tạo thêm tác động nghiệp vụ ngoài ý muốn. Đây là lớp bảo vệ quan trọng vì scheduler, queue và worker đều có thể phát lại công việc.

Một idempotency key cho execution theo lịch có thể được tạo từ:

~~~text
job_id + scheduled_for + partition_key + operation_version
~~~

Ví dụ:

~~~text
daily-invoice:2026-12-01T02:00:00Z:region-apac:v2
~~~

Khi nhận trigger trùng, hệ thống kiểm tra key đã được xử lý hay chưa. Nếu đã có kết quả thành công, trả lại kết quả cũ hoặc bỏ qua tác động trùng. Nếu execution đang chạy, xử lý theo concurrency policy.

### Idempotency ở đâu?

- Unique constraint trên execution key.
- Bảng ledger ghi nhận nghiệp vụ đã áp dụng.
- API nhận idempotency key và lưu kết quả.
- Upsert/conditional update theo version.
- Outbox có event ID duy nhất.
- Consumer lưu inbox/deduplication record.

### Giới hạn

Idempotency cần bao phủ side effect thực tế. Nếu worker gọi payment provider rồi chết trước khi lưu kết quả, lần chạy lại phải dùng cùng idempotency key với provider hoặc đối soát trạng thái trước khi gọi lại. Chỉ đánh dấu execution trong database là idempotent không bảo vệ được API bên ngoài.

Không thể mặc định có exactly-once end-to-end qua nhiều hệ thống độc lập. Thường thiết kế at-least-once delivery cùng idempotent effect, hoặc phối hợp transaction/ledger và reconciliation để đạt kết quả nghiệp vụ như một lần.

## 11. Phân biệt at-most-once, at-least-once và effectively-once

| Semantics | Ý nghĩa | Rủi ro |
|---|---|---|
| At-most-once | Không giao hoặc thực hiện lại sau một lần thử | Có thể mất công việc nếu worker chết trước khi hoàn tất |
| At-least-once | Retry/giao lại cho đến khi có xác nhận | Có thể chạy trùng; cần idempotency |
| Effectively-once | Có thể giao nhiều lần nhưng bảo vệ tác động để kết quả nghiệp vụ chỉ được áp dụng một lần | Cần key, ledger, transaction và reconciliation |

Exactly-once thường chỉ có ý nghĩa trong một phạm vi transaction hoặc broker cụ thể. Khi side effect đi qua database, queue và provider độc lập, cần mô tả rõ guarantee ở từng ranh giới thay vì tuyên bố chung rằng job chạy exactly-once.

## 12. Phát hiện misfire và kỳ chạy bị bỏ sót

Scheduler cần lưu lại kỳ chạy dự kiến, không chỉ log thời điểm worker thực tế bắt đầu. Từ đó có thể so sánh lịch dự kiến với execution đã tạo.

Một job registry có thể lưu:

- Schedule ID và phiên bản lịch.
- Scheduled timestamp theo UTC.
- Time zone gốc nếu lịch theo giờ địa phương.
- Execution ID tương ứng.
- Trạng thái và thời điểm bắt đầu/kết thúc.
- Lý do skip hoặc misfire.
- Watermark kỳ cuối đã hoàn tất.
- Người hoặc policy phê duyệt xử lý bù.

### Tính expected run

Ví dụ job chạy mỗi 15 phút. Hệ thống có thể kỳ vọng các kỳ:

~~~text
10:00, 10:15, 10:30, 10:45, 11:00, ...
~~~

Nếu execution thành công cuối cùng là 10:00 nhưng hiện tại đã 11:05, hệ thống cần xác định các kỳ 10:15 đến 11:00 có bị thiếu hay đang chờ trong queue. Không nên chỉ nhìn last_started_at vì job có thể đã bắt đầu nhưng chưa hoàn tất.

### Watermark

Watermark là mốc xác nhận dữ liệu hoặc kỳ công việc đã được xử lý đến đâu. Với job đồng bộ dữ liệu, watermark có thể là timestamp hoặc sequence cuối cùng đã commit. Với job báo cáo, watermark có thể là ngày nghiệp vụ cuối cùng đã hoàn tất.

Chỉ cập nhật watermark sau khi kết quả tương ứng đã được ghi bền vững và xác minh. Nếu cập nhật trước side effect, worker chết có thể khiến hệ thống tin rằng công việc đã xong dù dữ liệu chưa được xử lý.

## 13. Chính sách catch-up, skip và coalesce

Khi scheduler phục hồi sau outage, có thể tồn tại nhiều kỳ chạy đã lỡ. Cần định nghĩa rõ cách xử lý:

| Policy | Hành vi | Phù hợp khi |
|---|---|---|
| Catch-up all | Tạo execution cho từng kỳ bị lỡ | Mỗi kỳ có ý nghĩa nghiệp vụ và cần được xử lý đầy đủ |
| Skip missed | Đánh dấu bỏ qua các kỳ quá hạn | Kỳ cũ không còn giá trị hoặc có giới hạn freshness |
| Coalesce | Gộp nhiều kỳ thành một execution | Job có thể xử lý một khoảng thời gian hoặc trạng thái mới nhất |
| Latest only | Chỉ xử lý kỳ gần nhất | Kết quả cũ không cần thiết, nhưng phải ghi nhận khoảng bị bỏ |
| Manual recovery | Yêu cầu owner quyết định | Backfill có rủi ro cao hoặc cần đối soát |

### Ví dụ

- Tác vụ gửi snapshot metric mỗi phút có thể coalesce thành một kỳ hiện tại.
- Tác vụ phát hành hóa đơn hàng ngày thường không nên bỏ qua ngày bị lỡ.
- Tác vụ xóa cache có thể chỉ cần chạy một lần sau outage nếu mục tiêu là trạng thái hiện tại.
- Tác vụ tính lãi theo ngày có thể cần catch-up từng kỳ theo thứ tự và quy tắc nghiệp vụ.

Không catch-up vô hạn một cách tự động. Một backlog lớn có thể tạo tải đột biến, gây cạnh tranh với traffic production và làm các hệ thống phụ thuộc quá tải. Cần rate limit, batch size, concurrency cap và ưu tiên.

## 14. Xử lý lịch theo múi giờ và daylight saving time

Lịch theo giờ địa phương có thể gặp ngày có 23 hoặc 25 giờ khi daylight saving time thay đổi. Một thời điểm như 02:30 có thể không tồn tại hoặc xuất hiện hai lần trong một số múi giờ.

Quy tắc nên xác định:

- Lịch được định nghĩa theo UTC hay múi giờ IANA cụ thể.
- Khi giờ địa phương không tồn tại, chạy ở thời điểm kế tiếp hay bỏ kỳ.
- Khi giờ địa phương xuất hiện hai lần, chạy một lần hay hai lần.
- Thay đổi timezone của service có hiệu lực từ thời điểm nào.
- Scheduled timestamp được lưu theo UTC để phân biệt execution.
- Báo cáo hiển thị cả local time và UTC để điều tra.

Tránh dùng timezone mặc định của host. Container hoặc node có thể chạy UTC trong khi nghiệp vụ yêu cầu Asia/Ho_Chi_Minh hoặc một vùng khác. Lưu timezone rõ trong cấu hình job và kiểm thử ngày chuyển DST nếu timezone có áp dụng.

## 15. Lịch cố định (fixed rate) và trì hoãn sau khi hoàn tất (fixed delay)

Hai kiểu lập lịch có hành vi khác nhau:

- **Fixed rate:** lên lịch theo các mốc đều nhau, ví dụ 10:00, 10:05, 10:10 bất kể lần chạy trước hoàn tất khi nào.
- **Fixed delay:** chờ một khoảng sau khi lần chạy trước hoàn tất rồi mới bắt đầu lần tiếp theo.

Ví dụ job mất 7 phút và chu kỳ là 5 phút:

| Kiểu | Hành vi |
|---|---|
| Fixed rate | Kỳ 10:00 có thể còn chạy khi kỳ 10:05 đến |
| Fixed delay | Nếu hoàn tất lúc 10:07, kỳ tiếp theo bắt đầu sau delay tính từ 10:07 |

Nếu không muốn overlap, cần chọn fixed delay hoặc đặt concurrency policy phù hợp. Nhưng fixed delay có thể làm lịch trôi dần khỏi giờ nghiệp vụ mong muốn. Với job cần chạy đúng giờ cố định, dùng fixed rate kết hợp skip/queue/coalesce policy.

## 16. Leader election và scheduler HA

Một số hệ thống chỉ muốn một scheduler phát trigger cho một nhóm job. Leader election chọn một instance làm leader trong một thời điểm theo cơ chế coordination.

Leader có thể:

- Tính các kỳ lịch đến hạn.
- Tạo execution record hoặc enqueue trigger.
- Theo dõi lịch và phát hiện misfire.
- Chuyển vai trò khi instance lỗi.

Tuy nhiên, leader election không thay thế idempotency và concurrency control ở worker. Một leader cũ có thể tiếp tục hoạt động sau network partition nếu không có fencing. Hai leader tạm thời có thể cùng phát trigger nếu coordination semantics yếu hoặc timeout được xử lý sai.

Thiết kế an toàn:

- Dùng election store có consistency phù hợp.
- Lease và heartbeat có giới hạn rõ.
- Tăng generation/fencing token khi leader đổi.
- Worker hoặc execution store kiểm tra token trước khi chấp nhận trigger.
- Trigger có unique execution key.
- Scheduler có thể phát lại sau failover mà không tạo tác động trùng.

Một lựa chọn khác là mọi scheduler replica cùng tạo execution record theo unique key; database đảm bảo chỉ một record cho mỗi kỳ. Cách này có thể loại bỏ yêu cầu leader duy nhất nếu database và thiết kế phù hợp.

## 17. Job state machine và chuyển trạng thái hợp lệ

Job execution nên có state machine để không đánh dấu hoàn tất hoặc retry tùy tiện.

Trạng thái tham khảo:

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Running: claim
    Pending --> Skipped: policy skip
    Running --> Succeeded: commit + verify
    Running --> RetryWait: retryable failure
    RetryWait --> Pending: retry due
    Running --> Failed: permanent failure
    Running --> Expired: lease expired
    Expired --> Pending: safe reclaim
    Expired --> ManualReview: outcome unknown
    Failed --> Pending: approved replay
    ManualReview --> Pending: reconcile and retry
    Succeeded --> [*]
    Skipped --> [*]
~~~

State machine thực tế có thể thêm CancelRequested, Cancelled, DeadLetter hoặc Compensating. Mọi chuyển trạng thái cần có điều kiện và actor rõ.

### Quy tắc chuyển trạng thái

- Pending sang Running chỉ qua thao tác claim nguyên tử.
- Running sang Succeeded sau khi kết quả đã commit và xác minh.
- RetryWait chỉ dùng cho lỗi được phân loại retryable.
- Failed dùng cho lỗi vĩnh viễn hoặc hết retry policy.
- Expired cần xác minh worker cũ đã mất quyền trước khi reclaim.
- ManualReview dùng khi side effect có kết quả không xác định.
- Succeeded không được chuyển về Pending chỉ vì scheduler gửi trigger trùng.

Không xóa execution record đã hoàn tất để làm scheduler chạy lại cùng kỳ. Giữ lịch sử và dùng run ID mới chỉ khi đó là replay được phê duyệt.

## 18. Timeout, retry, backoff và jitter

Retry có thể giúp vượt qua lỗi tạm thời, nhưng retry quá nhanh hoặc không giới hạn có thể làm hệ thống phụ thuộc quá tải.

Chính sách nên định nghĩa:

- Execution timeout.
- Số lần retry tối đa.
- Lỗi nào retry được và lỗi nào cần dừng.
- Backoff tăng dần.
- Jitter để tránh nhiều worker retry cùng lúc.
- Tổng thời gian retry và deadline nghiệp vụ.
- Dead-letter hoặc manual review sau khi hết retry.

Ví dụ exponential backoff có jitter:

~~~text
delay = min(max_delay, base_delay * 2^attempt) + random_jitter
~~~

Giới hạn delay và tổng thời gian theo deadline. Không retry lỗi cấu hình, dữ liệu không hợp lệ hoặc quyền bị từ chối như thể đó là lỗi mạng tạm thời.

Trước khi retry, kiểm tra execution cũ có thể đã tạo side effect hay chưa. Nếu kết quả không rõ, cần query trạng thái bằng idempotency key hoặc provider reference trước khi gửi lại.

## 19. Hủy job và graceful shutdown

Khi deploy hoặc scale down, worker có thể nhận tín hiệu shutdown trong lúc đang xử lý.

Thiết kế graceful shutdown:

1. Ngừng nhận execution mới.
2. Ghi nhận trạng thái shutdown.
3. Cho execution đang chạy một khoảng thời gian hoàn tất nếu còn trong deadline.
4. Gia hạn lease/visibility timeout khi còn thực sự xử lý.
5. Nếu không thể hoàn tất, checkpoint tiến độ và dừng ở ranh giới an toàn.
6. Chỉ release lease khi chắc chắn không còn side effect đang diễn ra.
7. Nếu process bị kill đột ngột, lease hết hạn và recovery flow xử lý execution.

Cancel không đồng nghĩa công việc đã dừng. Một thread có thể bỏ qua interrupt, request bên ngoài vẫn đang chạy hoặc transaction đã commit. Cần có trạng thái cancel requested và xác minh kết quả trước khi cho worker khác thực hiện lại.

## 20. Job dài: checkpoint và resume

Job kéo dài nhiều giờ không nên chỉ có hai trạng thái running/succeeded. Cần checkpoint để tiếp tục sau khi worker chết.

Checkpoint có thể ghi:

- Partition hoặc batch cuối cùng đã commit.
- Cursor/offset đã xử lý.
- Số bản ghi thành công và thất bại.
- Watermark đầu vào.
- Version dữ liệu hoặc snapshot đang xử lý.
- Execution attempt và owner.
- Thời điểm heartbeat.

Khi resume:

1. Xác định checkpoint cuối cùng đã commit bền vững.
2. Kiểm tra side effect của batch đang chạy dở.
3. Dùng idempotency key để xử lý an toàn batch có kết quả chưa rõ.
4. Tiếp tục từ điểm đã xác minh.
5. Đối chiếu tổng số bản ghi và invariant cuối cùng.

Không cập nhật checkpoint trước khi kết quả batch đã bền vững. Nếu checkpoint đi trước dữ liệu, phần công việc có thể bị bỏ qua sau khi restart.

## 21. Backpressure và giới hạn catch-up

Sau một outage, nhiều kỳ chạy có thể cùng đến. Nếu scheduler phát toàn bộ trigger ngay, worker và dependency có thể bị quá tải.

Kiểm soát:

- Giới hạn số execution đồng thời theo job và theo hệ thống.
- Đặt queue capacity và admission control.
- Rate limit theo dependency hoặc tenant.
- Ưu tiên job theo deadline và tác động nghiệp vụ.
- Coalesce các kỳ có thể gộp.
- Chia catch-up thành batch.
- Theo dõi queue age và thời gian drain backlog.
- Tạm dừng job không quan trọng khi hệ thống phục hồi đang quá tải.

Backpressure phải có chính sách rõ. Nếu queue đầy, có thể reject, persist thêm, pause scheduler hoặc chuyển sang manual review; không được âm thầm drop message mà không ghi nhận.

## 22. Tác vụ phụ thuộc dữ liệu và cửa sổ thời gian

Job định kỳ thường xử lý dữ liệu trong một khoảng thời gian. Cần xác định ranh giới thời gian rõ để tránh bỏ sót hoặc xử lý trùng.

Ví dụ báo cáo theo ngày:

- Lịch chạy lúc 02:00 không nhất thiết có nghĩa dữ liệu đến 02:00.
- Cửa sổ nghiệp vụ có thể là ngày trước theo timezone đã định.
- Dữ liệu đến muộn cần watermark hoặc grace period.
- Chạy bù cần dùng đúng cửa sổ dữ liệu ban đầu.
- Thời điểm bắt đầu execution khác với scheduled_for và business_period.

Lưu riêng:

- scheduled_for: lúc job được dự kiến kích hoạt.
- started_at: lúc worker bắt đầu.
- business_period_start/end: khoảng dữ liệu được xử lý.
- completed_at: lúc kết quả hoàn tất.
- watermark: mốc dữ liệu đã xác nhận.

Không dùng thời điểm hiện tại khi retry để tính lại business period nếu lần chạy gốc cần xử lý một kỳ cố định. Retry phải giữ nguyên định danh và phạm vi nghiệp vụ của execution.

## 23. Tránh bỏ sót do cập nhật lịch hoặc cấu hình

Thay đổi cron expression, timezone, ngày nghỉ hoặc feature flag có thể tạo khoảng trống lịch chạy.

Kiểm soát:

- Lưu schedule version và thời điểm hiệu lực.
- Ghi audit trước/sau khi đổi lịch.
- Tính các kỳ dự kiến bị ảnh hưởng.
- Không thay lịch bằng cách ghi đè không có migration hoặc change record.
- Kiểm thử biểu thức cron ở các mốc biên.
- Cảnh báo khi job bị disable quá thời gian dự kiến.
- Có owner và ngày review cho schedule.

Nếu lịch đổi từ mỗi giờ sang mỗi ngày, cần quyết định các kỳ giờ cũ còn phải chạy bù hay được đánh dấu skipped. Việc đổi lịch không tự giải quyết backlog hiện có.

## 24. Quan sát và cảnh báo cho scheduler/worker

Dashboard nên hiển thị trạng thái theo job, schedule, partition và execution:

| Tín hiệu | Ý nghĩa |
|---|---|
| Last scheduled run | Kỳ gần nhất được kỳ vọng |
| Last started run | Lần gần nhất worker bắt đầu |
| Last successful run | Lần gần nhất hoàn tất thành công |
| Schedule lag | Độ trễ giữa thời điểm dự kiến và bắt đầu |
| Execution duration | Thời gian chạy thực tế |
| Overlap prevented/count | Số trigger bị skip, queue hoặc chặn do concurrency |
| Lock acquisition failure | Không lấy được lock |
| Lease renewal failure | Nguy cơ mất quyền sở hữu |
| Expired execution count | Execution có lease hết hạn |
| Queue depth/oldest age | Backlog và tuổi message lâu nhất |
| Retry/failure/DLQ count | Số lỗi và retry |
| Missed period count | Số kỳ dự kiến chưa có kết quả |
| Watermark lag | Dữ liệu xử lý chậm đến đâu |
| Duplicate/idempotency hit | Trigger hoặc side effect trùng được phát hiện |

### Alert cần có owner và hành động

- Không có successful run trong ngưỡng thời gian của job.
- Scheduled period đã quá deadline mà chưa có execution.
- Execution running vượt timeout hoặc duration bình thường.
- Nhiều lease renewal thất bại.
- Lock liên tục bị contention.
- Queue oldest age vượt SLA.
- DLQ tăng hoặc message hết retry.
- Watermark không tiến triển.
- Job bị disable hoặc schedule không được đăng ký.
- Tỷ lệ overlap/duplicate tăng bất thường.

Ngưỡng phải gắn với cadence và deadline nghiệp vụ. Một job chạy hàng ngày không nên dùng cùng missed-run threshold với job chạy mỗi phút.

## 25. Runbook khi phát hiện job chạy chồng

Khi nghi ngờ hai execution cùng xử lý một phạm vi:

1. Xác định job ID, run ID, scheduled period, partition và owner của từng worker.
2. Kiểm tra execution store, lock owner, lease và fencing token.
3. Dừng nhận trigger mới nếu cần; không xóa lock tùy tiện.
4. Xác minh worker cũ còn hoạt động hay đang pause/mất kết nối.
5. Kiểm tra batch, transaction và side effect đã commit.
6. Xác định execution nào có token/generation hợp lệ.
7. Ngăn stale writer bằng fencing, conditional write hoặc tạm dừng quyền ghi.
8. Đối soát dữ liệu để tìm duplicate hoặc overwrite.
9. Chỉ retry/replay sau khi biết trạng thái của execution cũ.
10. Lưu audit và mở follow-up sửa concurrency policy.

Không kill process hoặc xóa lock chỉ dựa trên tuổi lock. Worker có thể vẫn đang thực hiện side effect; cần kiểm tra owner và trạng thái thực tế.

## 26. Runbook khi một kỳ chạy bị bỏ sót

1. Xác định schedule ID, timezone, schedule version và kỳ dự kiến.
2. So sánh expected run với execution record và queue.
3. Kiểm tra scheduler health, worker capacity, queue, lock và provider.
4. Xác định kỳ chạy chưa bắt đầu, đang chờ, failed hay có kết quả không rõ.
5. Đánh giá business deadline và tác động nếu bỏ qua.
6. Chọn catch-up, coalesce, skip hoặc manual recovery theo policy.
7. Xác định input window và watermark chính xác của kỳ bị lỡ.
8. Kiểm tra idempotency và side effect trước khi chạy bù.
9. Thực hiện với concurrency/rate limit phù hợp.
10. Xác minh kết quả, cập nhật watermark và đóng missed-run record.

Nếu job ảnh hưởng tài chính, retention hoặc dữ liệu có thể mất, cần data/business owner phê duyệt cách chạy bù. Không tự chạy lại toàn bộ lịch sử khi chưa xác định phạm vi.

## 27. Ví dụ: tránh hai instance cùng chạy báo cáo cuối ngày

Giả sử Report Generator có ba replica. Mỗi replica đều đăng ký lịch 02:00 để tạo báo cáo doanh thu ngày trước. Nếu mỗi process dùng cron local, cả ba có thể tạo ba báo cáo hoặc ghi đè cùng một object.

Thiết kế:

1. Mỗi replica có thể nhận trigger nhưng tạo execution key từ job ID, business date và region.
2. Database có unique constraint cho key đó.
3. Worker claim execution bằng transaction ngắn.
4. Chỉ worker claim thành công được xử lý.
5. Worker ghi kết quả vào object path tạm có run ID.
6. Sau khi kiểm tra record count và checksum, worker publish manifest hoặc pointer nguyên tử.
7. Execution chuyển succeeded sau khi output và manifest đã bền vững.
8. Các trigger trùng đọc trạng thái đã tồn tại và không tạo output mới.

Nếu worker chết sau khi upload object nhưng trước khi ghi succeeded, retry cần kiểm tra run ID, manifest và checksum để tiếp tục hoặc dọn output tạm. Không tạo một báo cáo khác với cùng business date mà không có quy tắc versioning rõ.

## 28. Ví dụ: catch-up job đồng bộ dữ liệu theo từng tenant

Một job đồng bộ chạy mỗi 15 phút cho 2.000 tenant. Worker có thể xử lý song song các tenant nhưng không được đồng bộ cùng tenant hai lần trong cùng một kỳ.

Thiết kế:

- Scheduler tạo execution cho mỗi tenant và scheduled period.
- Lock key theo tenant hoặc unique execution key.
- Queue giới hạn concurrency tổng thể.
- Mỗi tenant lưu watermark riêng.
- Retry giữ nguyên period và idempotency key.
- Tenant lỗi được đưa vào retry queue hoặc DLQ theo policy.
- Job tổng hợp missed periods và backlog age.
- Catch-up được giới hạn theo batch để không làm quá tải API nguồn.

Nếu một tenant bị lỗi ba kỳ liên tiếp, hệ thống có thể coalesce thành một lần đồng bộ từ watermark cuối cùng đến thời điểm mới nhất nếu API hỗ trợ incremental sync. Cần ghi rõ các kỳ được gộp và chứng minh không bỏ qua thay đổi.

## 29. Kiểm thử failure mode

Kiểm thử cần chứng minh concurrency và missed-run handling khi thành phần gặp lỗi, không chỉ xác nhận cron chạy trong điều kiện bình thường.

Các kịch bản:

- Hai scheduler instance cùng phát một scheduled period.
- Hai worker cùng claim một execution.
- Worker chết sau khi claim nhưng trước khi xử lý.
- Worker chết sau side effect nhưng trước khi acknowledge.
- Lease hết hạn trong lúc worker cũ bị pause.
- Renewal thất bại do network partition.
- Scheduler restart và phát lại các kỳ trong outage.
- Queue redeliver message do visibility timeout.
- Job chạy lâu hơn interval.
- Catch-up backlog lớn sau khi hệ thống phục hồi.
- Timezone/DST tạo kỳ trùng hoặc không tồn tại.
- Operator chạy manual execution cùng lúc với lịch tự động.
- Deploy rolling update khiến hai phiên bản cùng đăng ký schedule.

Với mỗi test, ghi expected behavior: một execution được claim, execution trùng được deduplicate, stale writer bị chặn, kỳ lỡ được ghi nhận, và dữ liệu cuối cùng đúng.

Không cần tạo outage production để thử. Có thể dùng môi trường staging hoặc fault injection có giới hạn, miễn là semantics của lock, database, broker và worker tương đương production.

## 30. Bảo mật và quyền vận hành scheduler

Quyền chạy, sửa lịch, replay và bỏ qua job có thể ảnh hưởng dữ liệu production.

Phân tách:

- **Schedule owner:** quản lý mục đích, cadence và business deadline.
- **Service owner:** chịu trách nhiệm hành vi và tác động dịch vụ.
- **Platform/scheduler operator:** vận hành scheduler, broker và lock store.
- **Job operator:** theo dõi execution và thực hiện replay theo runbook.
- **Data/business approver:** phê duyệt catch-up hoặc thao tác có tác động dữ liệu.
- **Auditor/reviewer:** kiểm tra lịch sử và quyền.

Kiểm soát:

- Least privilege cho create/update/disable/replay.
- Không để mọi người dùng có thể chạy lại job tài chính.
- Manual run cần actor, lý do và idempotency key.
- Schedule change có review và audit.
- Secret của downstream API nằm trong secret manager.
- Execution log không ghi token hoặc payload nhạy cảm.
- Lock store và execution database có backup, access control và monitoring.
- Quyền tạm thời được thu hồi sau xử lý.

## 31. Checklist cấu hình cho một scheduled job

Trước khi production, mỗi job nên có bản ghi mô tả:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Job ID | Định danh ổn định là gì? |
| Owner | Nhóm nào chịu trách nhiệm? |
| Schedule/timezone | Chạy khi nào và theo múi giờ nào? |
| Business period | Mỗi execution xử lý khoảng dữ liệu nào? |
| Deadline/RTO | Kết quả phải sẵn sàng lúc nào? |
| Concurrency policy | Allow, forbid, queue, replace hay coalesce? |
| Lock scope | Global, job, period, tenant hay partition? |
| Lock/lease | TTL, heartbeat, fencing và release ra sao? |
| Idempotency | Key nào bảo vệ trigger và side effect? |
| Retry | Lỗi nào retry, bao nhiêu lần, backoff ra sao? |
| Misfire | Catch-up, skip, coalesce hay manual? |
| Timeout | Execution tối đa bao lâu? |
| Checkpoint | Job dài resume từ đâu? |
| Queue/backpressure | Giới hạn concurrency và backlog thế nào? |
| Observability | Theo dõi last success, lag, overlap và missed periods ở đâu? |
| Runbook | Ai xử lý, điều kiện dừng và escalation nào? |
| Audit | Lịch sử trigger, claim, replay và trạng thái lưu ở đâu? |

## 32. Bằng chứng cần có trong ORR

Hồ sơ readiness cho tác vụ theo lịch nên có:

| Hồ sơ | Nội dung cần chứng minh |
|---|---|
| Job inventory | Job ID, owner, criticality, cadence và business deadline |
| Schedule definition | Cron/rule, timezone, schedule version và thời điểm hiệu lực |
| Concurrency policy | Hành vi khi trigger mới đến trong lúc job cũ chạy |
| Lock/lease design | Lock key, TTL, heartbeat, release và failure handling |
| Fencing/idempotency design | Cách ngăn stale writer và side effect trùng |
| Execution state model | Trạng thái, transition, retry và reclaim |
| Queue configuration | Durability, visibility timeout, acknowledgment và DLQ |
| Misfire policy | Catch-up/skip/coalesce/manual recovery và giới hạn backlog |
| Data checkpoint/watermark | Điểm resume và bằng chứng dữ liệu đã xử lý |
| Access/RACI | Người sửa lịch, replay, approve và vận hành |
| Runbook | Overlap, missed run, lock expiry, retry storm và recovery |
| Monitoring/alerts | Last success, lag, queue age, lease failure và DLQ |
| Test evidence | Duplicate trigger, worker crash, partition và scheduler restart |
| Audit trail | Ai thay đổi lịch, chạy thủ công, replay hoặc skip |
| Risk register | Giới hạn guarantee, dependency và owner xử lý |

Ảnh chụp scheduler báo job enabled không đủ chứng minh job sẽ chạy đúng hoặc không bị chạy trùng. Cần bằng chứng từ execution store, worker, downstream result và alert khi kỳ chạy không hoàn tất.

## 33. Checklist readiness

| Câu hỏi | Điều kiện có thể chấp nhận |
|---|---|
| Job có ID và owner ổn định không? | Có inventory, owner và support contact |
| Lịch có timezone và business period rõ không? | Có schedule version và UTC timestamp |
| Chính sách overlap đã được chọn chưa? | Có policy theo job và phạm vi xung đột |
| Nhiều instance có phối hợp không? | Có atomic claim, distributed coordination hoặc durable queue |
| Lease hết hạn có thể tạo stale writer không? | Có fencing/conditional write hoặc biện pháp tương đương |
| Trigger trùng có tạo side effect trùng không? | Có idempotency key và ledger/unique constraint |
| Job chết giữa chừng có thể phục hồi không? | Có checkpoint, lease recovery và trạng thái execution |
| Misfire có được phát hiện không? | Có expected-run registry, last success và watermark |
| Chính sách catch-up có rõ không? | Có catch-up/skip/coalesce/manual và giới hạn backlog |
| Retry có kiểm soát không? | Có timeout, retryable classification, backoff và jitter |
| Queue có durable và có DLQ không? | Có ack, redelivery, age monitoring và replay policy |
| Job dài có resume an toàn không? | Checkpoint sau commit và kiểm tra batch chưa rõ kết quả |
| Schedule change có audit không? | Có owner, review, version và hiệu lực |
| Alert có đến đúng owner không? | Có runbook và escalation khi missed run/overlap |
| Failure mode đã được thử chưa? | Có bằng chứng worker crash, lease expiry và scheduler failover |

Nếu nhóm không thể chứng minh một kỳ lịch được ghi nhận, được claim theo concurrency policy, có thể phục hồi sau worker failure và tạo cảnh báo khi quá hạn, tác vụ chưa đủ bằng chứng readiness để đưa vào production.

## 34. Những sai lầm thường gặp

**Đăng ký cron trong mọi replica mà không có coordination.** Mỗi instance có thể chạy cùng một kỳ. Dùng scheduler leader, atomic claim hoặc durable queue và idempotency.

**Chỉ dùng mutex trong bộ nhớ.** Mutex không phối hợp giữa container hoặc node. Cần cơ chế dùng chung cho phạm vi nhiều instance.

**Tin rằng TTL lock bảo đảm worker cũ đã dừng.** Worker cũ có thể thức dậy sau khi lease hết hạn. Dùng fencing token hoặc conditional write ở resource nhận tác động.

**Release lock chỉ theo lock key.** Worker cũ có thể xóa lock của worker mới. Kiểm tra owner và token khi release.

**Acknowledge message trước khi kết quả bền vững.** Worker chết sau ack có thể làm mất công việc. Commit kết quả rồi mới ack theo transaction boundary phù hợp.

**Retry mọi lỗi.** Lỗi vĩnh viễn và kết quả không xác định có thể tạo tác động trùng. Phân loại lỗi, dùng backoff và reconciliation.

**Cho rằng exactly-once được bảo đảm xuyên suốt mọi hệ thống.** Database, queue và provider có ranh giới transaction riêng. Thiết kế effectively-once bằng idempotency và đối soát.

**Không lưu expected schedule.** Chỉ có last_started_at không đủ phát hiện kỳ bị bỏ sót. Lưu scheduled_for, execution và watermark.

**Catch-up toàn bộ backlog cùng lúc.** Có thể gây overload sau outage. Giới hạn concurrency, rate và ưu tiên theo deadline.

**Dùng giờ local của node.** Các replica có thể khác timezone hoặc DST behavior. Định nghĩa timezone rõ và lưu thời điểm theo UTC.

**Đánh dấu succeeded trước khi kiểm tra output.** Scheduler tưởng công việc hoàn tất dù side effect chưa bền vững. Chỉ cập nhật sau commit và validation.

**Cho phép manual replay không có audit.** Người vận hành có thể tạo tác động trùng hoặc chạy sai kỳ. Yêu cầu actor, lý do, approval và idempotency key.

## 35. Tiêu chí hoàn tất ngăn chạy chồng hoặc bỏ sót tác vụ

Bước đánh giá có thể được xem là hoàn tất khi:

- Mỗi scheduled job có ID, owner, timezone, business period, deadline và concurrency policy.
- Phạm vi khóa được chọn đúng theo job, period, tenant hoặc partition.
- Nhiều scheduler/worker instance có cơ chế phối hợp và claim execution nguyên tử.
- Lease, heartbeat, release và xử lý worker stale được định nghĩa; có fencing hoặc conditional-write protection khi cần.
- Trigger trùng, message redelivery và retry được bảo vệ bằng idempotency ở nơi thực hiện side effect.
- Execution có state machine, attempt, owner, timeout, checkpoint và audit.
- Misfire được phát hiện từ expected schedule, execution record và watermark.
- Catch-up, skip, coalesce hoặc manual recovery có chính sách, giới hạn backlog và phê duyệt phù hợp.
- Queue, retry, backoff, jitter, DLQ và graceful shutdown đã được cấu hình.
- Lịch theo timezone và các mốc biên đã được kiểm thử.
- Dashboard và alert phát hiện overlap, lock/lease failure, missed period, queue lag, execution timeout và watermark stall.
- Runbook hỗ trợ điều tra overlap, kỳ chạy bị lỡ, stale worker và replay.
- Failure-mode test chứng minh dữ liệu cuối cùng đúng khi scheduler restart, worker crash hoặc lease hết hạn.
- Hồ sơ ORR lưu cấu hình, test evidence, owner và rủi ro còn lại.

Khi nhóm có thể chứng minh mỗi kỳ công việc được định danh, chỉ execution hợp lệ được quyền xử lý, tác động trùng được kiểm soát, kỳ bị lỡ được phát hiện và chạy bù theo chính sách, tác vụ theo lịch mới có cơ sở vận hành tin cậy trong production.
