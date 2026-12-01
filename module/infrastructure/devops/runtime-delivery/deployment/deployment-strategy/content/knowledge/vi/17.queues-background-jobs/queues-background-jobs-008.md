# Tránh hai phiên bản đồng thời chạy cùng lịch cron hoặc tác vụ độc quyền

> **Chương:** Hàng đợi và tác vụ nền  
> **Mô-đun:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Phạm vi:** ngăn scheduler, cron và worker thuộc hai phiên bản ứng dụng cùng phát hoặc thực thi một tác vụ độc quyền trong lúc deploy; phối hợp scheduler ownership, Kubernetes CronJob/Lease, distributed lock, fencing token, idempotency, deduplication, drain và cutover lịch trên Kubernetes hoặc cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt việc phát lịch (scheduling) với việc thực thi tác vụ (execution).
2. Giải thích vì sao Rolling Update, Blue-Green và autoscaling có thể làm hai phiên bản cùng chạy một cron hoặc singleton task.
3. Thiết kế một scheduler owner có thẩm quyền và chuyển quyền an toàn giữa phiên bản cũ/mới.
4. Dùng Kubernetes CronJob, Lease hoặc distributed lock phù hợp với phạm vi độc quyền.
5. Kết hợp lock với fencing token để ngăn worker cũ tiếp tục ghi sau khi mất quyền.
6. Dùng idempotency key, unique constraint và deduplication để chống tạo/chạy trùng một lịch công việc.
7. Drain job đang chạy, xử lý missed schedule, retry và resume khi rollout.
8. Kiểm chứng không có hai phiên bản cùng thực hiện tác vụ độc quyền và có runbook phục hồi rõ ràng.

## 2. Vì sao deploy có thể làm cron chạy hai lần?

Một cron job thường được khai báo cùng ứng dụng với API hoặc worker. Khi triển khai phiên bản mới, nền tảng có thể đồng thời giữ Pod cũ và Pod mới để bảo đảm availability. Nếu cả hai phiên bản đều khởi động scheduler nội bộ, mỗi phiên bản có thể phát cùng một lịch.

Ví dụ, hệ thống có hai replica của service và mỗi replica tự chạy cron lúc 02:00:

- Pod A chạy phiên bản v1 và phát tác vụ tổng kết ngày.
- Pod B chạy phiên bản v1 cũng phát tác vụ tổng kết ngày.
- Trong Rolling Update, Pod C phiên bản v2 được tạo trước khi Pod A/B dừng.
- Pod C cũng khởi động scheduler và phát cùng tác vụ.
- Ba tiến trình có thể cùng xử lý một kỳ tổng kết.

Ngay cả khi scheduler chỉ chạy một lần trong mỗi process, toàn hệ thống vẫn có thể chạy nhiều lần vì có nhiều process. Khi Blue-Green, cả môi trường Blue và Green thường cùng tồn tại trong giai đoạn kiểm tra; nếu cả hai đều bật scheduler, chúng có thể phát cùng lịch. Khi autoscaling, replica mới cũng có thể tự khởi tạo scheduler.

```text
                 Deployment / Rollout
                         |
             +-----------+-----------+
             |                       |
          Version v1              Version v2
          old Pods                new Pods
             |                       |
        Scheduler v1            Scheduler v2
             |                       |
             +------ 02:00 ----------+
                         |
                Same scheduled task
                         |
             +-----------+-----------+
             |                       |
          Worker v1               Worker v2
             |                       |
             +---- same business data+
                         |
                 Duplicate side effect
```

Các hậu quả có thể gồm:

- Gửi email/SMS hoặc webhook hai lần.
- Tính phí, hoàn tiền hoặc thanh toán trùng.
- Tạo báo cáo, hóa đơn hoặc kỳ đối soát trùng.
- Cùng cập nhật một trạng thái, xóa dữ liệu hoặc chạy migration.
- Hai tác vụ cùng giữ tồn kho, giải phóng reservation hoặc đóng kỳ.
- Ghi đè kết quả của nhau hoặc tạo trạng thái dữ liệu không xác định.

**Điểm cần phân biệt:** có hai loại trùng lặp riêng biệt:

1. **Duplicate scheduling:** hai scheduler cùng tạo hai bản ghi/message cho một thời điểm lịch.
2. **Duplicate execution:** hai worker cùng thực thi một job hoặc một side effect, dù chỉ có một message được tạo.

Chỉ ngăn scheduler trùng chưa đủ nếu queue giao lại message. Chỉ dùng worker lock cũng chưa đủ nếu hai scheduler tạo nhiều job khác nhau với ID khác nhau. Thiết kế an toàn cần kiểm soát cả hai lớp.

## 3. Phân biệt scheduler, worker và singleton task

| Thành phần | Trách nhiệm | Rủi ro khi deploy |
|---|---|---|
| Scheduler | Tính thời điểm đến hạn và tạo job/message | Hai version cùng phát lịch |
| Queue/broker | Lưu và phân phối job | Message có thể được giao lại |
| Worker | Nhận job và thực thi logic | Hai consumer có thể xử lý trùng |
| Singleton task | Tác vụ cần một chủ sở hữu tại một thời điểm | Hai process cùng chạy trên tài nguyên dùng chung |
| Leader/election | Chọn một scheduler/worker leader | Leader cũ có thể chưa dừng hẳn khi mất lease |
| Lock/lease | Điều phối quyền thực thi | Lock hết hạn hoặc mất kết nối trong lúc job vẫn chạy |

### 3.1. Scheduler ownership

Scheduler ownership là quy tắc xác định process hoặc workload nào có quyền phát lịch. Trong một thời điểm, chỉ một owner được phép tạo job cho một phạm vi lịch đã xác định.

Owner có thể là:

- Một Kubernetes CronJob controller tạo Job theo schedule.
- Một scheduler Deployment có leader election.
- Một cloud scheduler gọi endpoint hoặc publish message.
- Một workflow orchestration service.
- Một process được bầu leader bằng Lease/lock.

### 3.2. Worker ownership

Worker ownership xác định ai có quyền thực thi một job cụ thể hoặc một nhóm tài nguyên. Có thể có nhiều worker cùng chạy nếu job được partition độc lập; nhưng với singleton task hoặc tác vụ độc quyền, phải có cơ chế claim/lock.

### 3.3. Xác định phạm vi độc quyền

Trước khi tạo lock, cần trả lời tác vụ độc quyền ở phạm vi nào:

- **Global:** chỉ một lần trên toàn hệ thống, ví dụ đóng kỳ kế toán.
- **Per tenant:** mỗi tenant có thể chạy độc lập, nhưng một tenant không được chạy hai lần cùng lúc.
- **Per account/resource:** một tài khoản hoặc một đơn hàng có một tác vụ tại một thời điểm.
- **Per partition/shard:** mỗi partition có một owner, nhiều partition có thể chạy song song.
- **Per scheduled occurrence:** một lịch cụ thể chỉ có một job logic, ví dụ report ngày 2026-11-30.

Lock key phải phản ánh đúng phạm vi này. Dùng một global lock cho mọi tenant làm giảm throughput; dùng lock quá hẹp có thể cho phép hai tác vụ xung đột trên cùng dữ liệu.

## 4. Quy tắc kiến trúc: một nơi phát lịch, nhiều worker có kiểm soát

Một mô hình dễ vận hành là tách scheduler khỏi API và worker:

```text
                 Single scheduler owner
                         |
                  schedule occurrence
                         |
                 Unique job record
                         |
                      Queue
                  /      |      \
              Worker A Worker B Worker C
                  \      |      /
             Claim job / resource lock
                         |
                  Execute idempotently
                         |
                 Persist result/status
```

Scheduler có thể chạy nhiều replica để tăng khả năng sẵn sàng, nhưng phải có leader election hoặc cơ chế claim lịch nguyên tử để chỉ một replica phát một occurrence. Worker có thể chạy nhiều replica để xử lý throughput, nhưng phải claim job bằng trạng thái/lease và idempotency.

Đối với tác vụ đơn giản, một Kubernetes CronJob riêng có thể là scheduler. Với workflow phức tạp, một scheduler service hoặc cloud scheduler có thể tạo message vào queue. Dù chọn công cụ nào, cần có một nguồn quyết định có thẩm quyền về occurrence và trạng thái thực thi.

## 5. Kubernetes CronJob: hiểu đúng giới hạn của concurrencyPolicy

Kubernetes CronJob cung cấp chính sách điều khiển việc Job do **cùng một CronJob resource** tạo ra có được chạy chồng lấn hay không:

- `Allow`: cho phép các Job được tạo bởi CronJob đó chạy đồng thời.
- `Forbid`: không tạo Job mới nếu Job trước đó do CronJob đó tạo vẫn đang chạy.
- `Replace`: thay Job đang chạy bằng Job mới theo hành vi của controller.

Với tác vụ độc quyền, `Forbid` thường là lựa chọn cần xem xét. Tuy nhiên, có một giới hạn rất quan trọng:

> `concurrencyPolicy: Forbid` chỉ điều phối các Job thuộc cùng một CronJob object. Hai CronJob resource khác tên, chẳng hạn `report-v1` và `report-v2`, không tự khóa lẫn nhau.

Do đó, nếu Blue và Green mỗi môi trường có một CronJob riêng, hoặc phiên bản cũ/mới tạo CronJob với tên khác nhau, cả hai vẫn có thể chạy cùng lịch dù đều dùng Forbid.

### 5.1. Ví dụ CronJob với Forbid

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-settlement
  namespace: finance
spec:
  schedule: "0 2 * * *"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 300
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 1800
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: settlement
              image: registry.example.com/settlement@sha256:REPLACE_WITH_DIGEST
              args: ["run", "--task=daily-settlement"]
```

Manifest minh họa. Cần điều chỉnh timezone, deadline, resource request/limit, service account, secret, network policy và observability cho môi trường thật. `startingDeadlineSeconds` xác định khoảng trễ tối đa để controller tạo Job bị lỡ; nếu vượt deadline, lần chạy đó có thể bị bỏ qua.

### 5.2. Không tạo hai CronJob độc lập trong lúc chuyển version

Mô hình rủi ro:

```yaml
# CronJob cũ
metadata:
  name: daily-settlement-v1
spec:
  concurrencyPolicy: Forbid
---
# CronJob mới
metadata:
  name: daily-settlement-v2
spec:
  concurrencyPolicy: Forbid
```

Hai object này có lịch và chính sách concurrency riêng. Cả hai có thể tạo Job lúc 02:00. Đặt cùng schedule và Forbid không tạo mutual exclusion giữa chúng.

Cách an toàn hơn là giữ một CronJob resource ổn định và cập nhật job template sau khi đã xử lý job đang chạy; hoặc dùng hai CronJob tạm thời nhưng có một distributed lock/unique occurrence key dùng chung để ngăn chạy trùng. Không bật hai scheduler độc lập mà không có coordination.

### 5.3. Suspend khi chuyển giao lịch

Có thể tạm dừng CronJob cũ trước khi bật owner mới:

```bash
kubectl patch cronjob daily-settlement -n finance -p "{\"spec\":{\"suspend\":true}}"
kubectl get cronjob daily-settlement -n finance
kubectl get jobs -n finance
```

Sau khi xác nhận lịch cũ đã dừng phát Job mới và xử lý xong các Job đang chạy theo chính sách, cập nhật image/config của CronJob hiện có hoặc chuyển quyền sang owner mới. Khi xác minh xong mới bỏ suspend.

Lưu ý: suspend không tự hủy Job đã được tạo. Job đang chạy có thể tiếp tục; phải kiểm tra và drain riêng. Việc bỏ suspend có thể khiến các lần lịch bị lỡ trong khoảng thời gian pause được xử lý theo deadline/controller semantics. Không giả định mọi schedule bị lỡ đều tự chạy đúng một lần.

## 6. Leader election bằng Kubernetes Lease

Nếu scheduler chạy trong một Deployment nhiều replica, có thể dùng Kubernetes Lease để bầu một leader. Chỉ leader được phép phát lịch; các replica còn lại standby.

Lease là một object điều phối có holder identity, thời gian gia hạn và thông tin cập nhật. Một thư viện leader election có thể dùng Lease API để:

1. Tìm Lease chưa có holder hoặc đã hết hạn.
2. Thử chiếm quyền bằng update có kiểm soát resourceVersion.
3. Leader gia hạn lease định kỳ.
4. Khi mất lease hoặc không gia hạn được, process ngừng hành động leader.
5. Replica khác có thể giành quyền sau khi lease hết hạn.

### 6.1. Ví dụ tạo Lease

```yaml
apiVersion: coordination.k8s.io/v1
kind: Lease
metadata:
  name: daily-settlement-scheduler
  namespace: finance
spec:
  holderIdentity: ""
  leaseDurationSeconds: 30
```

Đây là object minh họa; thư viện leader election thường quản lý các trường acquireTime, renewTime, leaseTransitions và holderIdentity. Không tự triển khai thuật toán tranh quyền chỉ bằng một lệnh GET rồi UPDATE không có optimistic concurrency.

### 6.2. Quyền RBAC tối thiểu

Scheduler service account cần quyền đọc/tạo/cập nhật Lease trong namespace phù hợp. Không cấp quyền quản trị toàn cluster nếu chỉ cần một Lease riêng:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: scheduler-lease
  namespace: finance
rules:
  - apiGroups: ["coordination.k8s.io"]
    resources: ["leases"]
    resourceNames: ["daily-settlement-scheduler"]
    verbs: ["get", "update", "patch"]
  - apiGroups: ["coordination.k8s.io"]
    resources: ["leases"]
    verbs: ["create"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: scheduler-lease
  namespace: finance
subjects:
  - kind: ServiceAccount
    name: settlement-scheduler
    namespace: finance
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: scheduler-lease
```

Tên namespace, service account và resource cần khớp cluster. Nếu Lease đã được tạo sẵn, có thể thu hẹp quyền create. Kiểm tra RBAC bằng danh tính thực của Pod trước khi triển khai.

### 6.3. Lease không tự bảo đảm process cũ đã dừng

Một process có thể bị pause dài, mất kết nối API server hoặc GC stop-the-world. Lease hết hạn và leader mới được bầu, nhưng process cũ có thể tiếp tục chạy khi nó hoạt động lại.

Vì vậy, ứng dụng phải:

- Dừng ngay việc tạo lịch khi mất leadership.
- Kiểm tra leadership trước mỗi lần phát occurrence.
- Hủy hoặc dừng tác vụ chưa commit khi mất quyền nếu có thể.
- Không giả định callback leadership-loss luôn chạy đúng thời điểm.
- Dùng fencing token ở nơi ghi dữ liệu quan trọng nếu stale leader có thể gây hại.

Lease giúp chọn leader; fencing bảo vệ tài nguyên khỏi leader cũ.

## 7. Distributed lock và fencing token cho tác vụ độc quyền

Với job cần độc quyền giữa nhiều Pod, cluster hoặc region, dùng lock được lưu ở một hệ thống chia sẻ có tính nguyên tử: database, coordination service hoặc lock service. Cần hiểu failure mode của cơ chế được chọn.

### 7.1. Lock có TTL

Một lock thường có:

- Lock key xác định phạm vi độc quyền.
- Owner ID xác định process đang giữ lock.
- Expiry/lease time để phục hồi khi owner chết.
- Cơ chế renew khi job còn chạy.
- Cơ chế release khi hoàn tất.
- Fencing token hoặc epoch để loại bỏ owner cũ.

Ví dụ lock key cho kỳ đối soát:

```text
lock_key = "daily-settlement:2026-11-30"
owner_id = "pod-uid-or-worker-instance"
```

Nếu phạm vi là mỗi tenant:

```text
lock_key = "daily-settlement:" + tenant_id + ":" + business_date
```

Không dùng hostname có thể tái sử dụng làm owner identity nếu không kèm ID duy nhất của process/run.

### 7.2. Vì sao TTL đơn thuần chưa đủ?

Giả sử worker A giữ lock 30 giây rồi bị pause 60 giây. Lock hết hạn, worker B lấy lock và bắt đầu chạy. Sau đó A hoạt động lại và tiếp tục ghi dữ liệu. Cả A và B cùng thực thi dù hệ thống lock chỉ ghi nhận B là owner.

Đây là stale owner problem. TTL tự nó không thể buộc một process cũ ngừng chạy.

### 7.3. Fencing token

Fencing token là số epoch tăng đơn điệu mỗi lần cấp quyền mới. Tài nguyên đích chỉ chấp nhận thao tác từ token hiện hành hoặc token lớn hơn token đã thấy.

Ví dụ:

- Worker A nhận token 41.
- A bị pause, lock hết hạn.
- Worker B nhận token 42.
- Database/resource ghi nhận token 42.
- A thức dậy và gửi write với token 41.
- Resource từ chối write cũ vì token thấp hơn 42.

Token phải được kiểm tra ở chính nơi bảo vệ dữ liệu/side effect. Chỉ ghi token trong log hoặc truyền token mà downstream không xác thực thì không tạo fencing thực sự.

### 7.4. Ví dụ bảng lease trong database

Một mô hình dữ liệu khái niệm:

```sql
CREATE TABLE task_lease (
  lock_key       text PRIMARY KEY,
  owner_id       text NOT NULL,
  lease_until    timestamptz NOT NULL,
  fencing_token  bigint NOT NULL
);
```

Acquire/renew phải được thực hiện bằng transaction hoặc câu lệnh atomic có điều kiện, kiểm tra lease đã hết hạn hoặc owner hiện tại, đồng thời tăng fencing token khi cấp owner mới. Cú pháp cụ thể phụ thuộc database. Không dùng chuỗi thao tác SELECT rồi INSERT/UPDATE rời rạc mà không có khóa/constraint, vì hai worker có thể cùng nghĩ mình đã lấy lock.

Tài nguyên được bảo vệ cần lưu token cao nhất đã chấp nhận và từ chối thao tác với token cũ. Nếu database không thể enforce token trong write path, cân nhắc dùng transaction/advisory lock có phạm vi phù hợp và bảo đảm session giữ lock trong suốt thao tác.

### 7.5. PostgreSQL advisory lock

Với tác vụ ngắn và mọi worker cùng kết nối một PostgreSQL primary, advisory lock có thể điều phối độc quyền:

```sql
-- Session-level lock: giữ trên cùng database connection.
SELECT pg_try_advisory_lock(742001);

-- Chỉ thực hiện tác vụ nếu kết quả là true.
-- Sau khi hoàn tất:
SELECT pg_advisory_unlock(742001);
```

Advisory lock không tự tạo record công việc và không thay idempotency. Phải giữ đúng connection trong suốt thời gian giữ lock; nếu connection bị đóng, lock được giải phóng. Chọn key không va chạm và thống nhất mapping giữa các version. Với thao tác dài, failover database hoặc connection pool, phải hiểu hành vi lock theo database topology; không dùng một advisory lock session-level rồi trả connection về pool khi chưa unlock.

## 8. Idempotency và deduplication cho từng lần lịch

Lock ngăn chạy đồng thời trong một phạm vi, nhưng không giải quyết mọi kiểu chạy lặp. Ví dụ scheduler phát message, không nhận được ACK và phát lại; queue giao message lại sau visibility timeout; worker hoàn thành side effect nhưng crash trước khi ACK.

Vì vậy, mỗi occurrence cần một định danh ổn định.

### 8.1. Tạo occurrence key

Một khóa có thể dựa trên tên lịch, thời điểm dự kiến và phạm vi nghiệp vụ:

```text
occurrence_key =
  schedule_name + ":" + scheduled_time_utc + ":" + scope_id
```

Ví dụ:

```text
daily-settlement:2026-11-30T19:00:00Z:tenant-42
```

Nếu lịch chạy toàn cục, bỏ scope ID. Nếu một lịch chạy theo tenant, tenant ID là thành phần bắt buộc. Chuẩn hóa thời điểm theo UTC hoặc theo business timezone đã định nghĩa; không tạo key từ thời điểm worker thực sự bắt đầu vì retry có thể bắt đầu ở thời điểm khác.

### 8.2. Unique constraint cho job record

Có thể lưu job occurrence trong database với unique key:

```sql
CREATE TABLE scheduled_run (
  occurrence_key text PRIMARY KEY,
  schedule_name text NOT NULL,
  scheduled_at timestamptz NOT NULL,
  scope_id text,
  status text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
```

Scheduler cũ và mới có thể cùng thử insert một occurrence. Unique constraint bảo đảm chỉ một record được tạo. Bên nhận conflict đọc record hiện có và không tạo thêm job logic. Cách này chặn duplicate scheduling ở tầng dữ liệu.

### 8.3. Worker claim và side effect idempotent

Worker cần claim job bằng update có điều kiện hoặc lease. Sau đó mọi side effect cần idempotency key riêng hoặc transactional outbox:

- Ghi trạng thái job và kết quả trong transaction.
- Gắn occurrence key vào event.
- Consumer deduplicate theo event ID.
- Payment/provider call dùng idempotency key nếu provider hỗ trợ.
- Không ACK message trước khi trạng thái xử lý được commit.
- Nếu side effect bên ngoài và DB không cùng transaction, dùng outbox/inbox và reconciliation.

Không thể giả định hệ thống queue cung cấp exactly-once end-to-end. Thực tế thường là at-least-once; thiết kế idempotent và dedup là lớp bảo vệ cần thiết.

### 8.4. Lock và idempotency giải quyết hai vấn đề khác nhau

| Cơ chế | Ngăn điều gì? | Không tự giải quyết |
|---|---|---|
| Leader election | Nhiều scheduler cùng phát lịch | Stale leader và duplicate worker |
| CronJob Forbid | Job chồng lấn trong cùng CronJob | Hai CronJob resource khác nhau |
| Distributed lock | Hai owner cùng giữ quyền trong một thời điểm | Replay sau crash và stale process nếu thiếu fencing |
| Fencing token | Owner cũ ghi sau khi mất quyền | Tạo occurrence trùng nếu không có unique key |
| Unique occurrence key | Hai scheduler tạo cùng lịch | Hai job khác nhau cùng tác động một resource |
| Idempotency/dedup | Replay cùng thao tác không tạo thêm side effect | Tác vụ khác nhau nhưng xung đột cùng tài nguyên |

Thiết kế tốt kết hợp các lớp phù hợp, không kỳ vọng một lock giải quyết toàn bộ bài toán.

## 9. Cutover scheduler khi deploy phiên bản mới

Chuyển scheduler từ v1 sang v2 cần có thứ tự. Mục tiêu là không có khoảng thời gian cả hai cùng phát lịch và cũng không tạo khoảng trống khiến lịch bị mất mà không được ghi nhận.

### 9.1. Mô hình khuyến nghị: scheduler riêng và worker theo version

Nếu có thể, tách scheduler thành workload riêng:

- Scheduler Deployment/CronJob giữ lịch và tạo occurrence.
- Worker Deployment xử lý queue.
- API Deployment không tự khởi động scheduler.
- Scheduler owner có leader election/unique occurrence.
- Worker dùng lock/idempotency cho tác vụ độc quyền.

Khi deploy API v2, scheduler không cần nhân đôi theo số API Pod. Khi nâng scheduler, chỉ chuyển owner theo quy trình rõ ràng.

### 9.2. Chuyển owner có khoảng overlap được bảo vệ

Nếu cần chạy scheduler cũ và mới đồng thời để kiểm tra, cả hai chỉ được phép evaluate schedule; việc tạo occurrence phải đi qua unique constraint/idempotency key chung. Không cho hai version tự publish message không có dedup.

Một cutover có thể thực hiện:

1. Chuẩn bị v2 ở chế độ scheduler disabled hoặc dry-run.
2. Kiểm tra schedule calculation của v2 so với v1, chưa phát job thật.
3. Xác nhận job đang chạy của v1 và chính sách drain.
4. Tạm dừng scheduler v1 hoặc thu hồi leadership.
5. Xác minh v1 không còn quyền phát occurrence.
6. Cấp quyền scheduler cho v2.
7. V2 phát các occurrence tiếp theo; unique key ngăn phát trùng nếu có retry/overlap.
8. Quan sát ít nhất một chu kỳ phù hợp.
9. Chỉ sau khi ổn định mới xóa scheduler v1 và quyền cũ.

Nếu yêu cầu không có khoảng trống, có thể dùng leader handoff hoặc shared occurrence store để v2 tiếp tục từ watermark đã ghi. Cần xác định chính xác ranh giới thời gian và xử lý schedule đến hạn trong lúc chuyển giao.

### 9.3. Xử lý job đang chạy của phiên bản cũ

Không nên kill Pod v1 ngay nếu nó đang xử lý tác vụ không thể gián đoạn. Trước khi dừng:

- Ngừng nhận job mới.
- Chờ job hiện tại hoàn thành trong drain timeout.
- Nếu không thể hoàn tất, lưu checkpoint và trạng thái resume.
- Thu hồi lease sau khi xác nhận worker đã dừng hoặc fencing token đã vô hiệu hóa quyền cũ.
- Bảo đảm v2 tương thích với payload/checkpoint do v1 tạo.

Nếu v1 và v2 dùng schema job khác nhau, không để v2 đọc job cũ trước khi có adapter/version compatibility. Có thể duy trì consumer v1 cho message cũ trong thời gian drain, trong khi consumer v2 nhận message mới.

## 10. Xử lý cron khi dùng Rolling Update, Blue-Green và Canary

### 10.1. Rolling Update

Trong Rolling Update, Pod cũ và mới có thể cùng tồn tại. Nếu mỗi Pod khởi tạo scheduler:

- Có thể có nhiều scheduler cùng phát một lịch.
- Pod mới có thể bắt đầu lịch trước khi Pod cũ bị terminate.
- Readiness không đồng nghĩa scheduler ownership.
- maxSurge/maxUnavailable chỉ điều khiển số Pod, không tạo singleton scheduler.

Giải pháp:

- Tách scheduler khỏi Deployment API/worker.
- Dùng leader election/Lease hoặc shared lock.
- Chỉ leader phát lịch và kiểm tra quyền trước mỗi occurrence.
- Dùng unique occurrence key để chống duplicate.
- Worker drain khi nhận SIGTERM và không nhận job mới khi mất leadership.

Không đặt logic cron trong startup hook của mọi API replica nếu tác vụ phải chạy duy nhất.

### 10.2. Blue-Green

Blue và Green tồn tại đồng thời trong quá trình kiểm thử và cutover. Không bật scheduler ở cả hai môi trường cùng lúc nếu không có coordination chung.

Một cách an toàn:

- Blue là scheduler owner hiện tại.
- Green deploy với scheduler disabled.
- Kiểm tra Green bằng dry-run hoặc test schedule trong môi trường riêng.
- Khi cutover, pause/drain Blue, chuyển leadership/owner sang Green.
- Xác nhận Green phát occurrence kế tiếp và Blue không còn quyền.
- Chỉ sau đó mới scale down hoặc xóa Blue.

Nếu Blue và Green cùng chạy worker, worker vẫn cần shared lock/idempotency ở tầng job/resource. Chuyển traffic HTTP không chuyển quyền xử lý queue một cách tự động.

### 10.3. Canary

Canary thường chỉ chuyển một tỷ lệ traffic tới phiên bản mới, nhưng không nên áp dụng tỷ lệ phần trăm cho scheduler. Một lịch toàn cục không có nghĩa 5% scheduler chạy ở v2 và 95% ở v1; cách đó có thể tạo hai lần thực thi hoặc hai loại kết quả.

Có thể Canary phần logic tính toán bằng shadow/dry-run:

- v1 thực hiện side effect thật.
- v2 nhận input tương đương nhưng chỉ tính kết quả dự kiến.
- So sánh output và metric.
- Khi đủ điều kiện, chuyển scheduler ownership một lần sang v2.

Với job partition theo tenant, có thể chuyển một nhóm tenant sang v2, nhưng mỗi tenant cần một owner rõ ràng và lock key/occurrence key theo tenant. Không để v1 và v2 cùng xử lý một tenant trong cùng thời điểm.

## 11. Queue worker: ngăn hai version xử lý cùng job

Ngay cả khi chỉ một scheduler phát lịch, worker v1 và v2 có thể cùng subscribe một queue trong Rolling Update. Điều này có thể bình thường nếu cả hai tương thích và queue phân phối mỗi message cho một consumer; tuy nhiên, message có thể được giao lại nếu worker crash hoặc không ACK đúng hạn.

### 11.1. Contract tương thích trong giai đoạn mixed-version

Trong rollout, queue có thể chứa message do v1 tạo và v2 tạo. Cần:

- Version hóa payload/schema.
- Consumer mới đọc được payload cũ trong thời gian hỗ trợ.
- Producer mới không gửi field bắt buộc mà consumer cũ không hiểu.
- Retry/DLQ có cùng contract hoặc có adapter.
- Không đổi semantics của cùng một event type mà không version.
- Có kế hoạch drain message cũ trước khi xóa consumer v1.

### 11.2. Graceful shutdown và drain

Khi Pod worker nhận SIGTERM:

1. Đánh dấu worker không nhận job mới.
2. Dừng poll/consume hoặc pause partition.
3. Hoàn tất job hiện tại trong thời hạn grace, hoặc checkpoint trạng thái an toàn.
4. Commit offset/ACK chỉ sau khi kết quả được ghi bền vững.
5. Nhả lock/lease nếu còn quyền.
6. Thoát trước khi terminationGracePeriodSeconds hết hạn.

Nếu job lâu hơn thời gian shutdown, cần checkpoint và resume hoặc tách job thành bước nhỏ. Không ACK message trước khi side effect được commit; cũng không để visibility timeout ngắn hơn thời gian xử lý mà không có heartbeat/extension.

### 11.3. Partition ownership và consumer group

Với broker hỗ trợ partition, consumer group có thể phân chia partition giữa các worker. Rebalance trong deploy có thể chuyển partition từ v1 sang v2. Cần xử lý:

- Consumer cũ dừng nhận record và commit offset đúng.
- Worker mới bắt đầu từ offset đã commit.
- Tác vụ đang xử lý dở không bị thực thi side effect trùng.
- Job theo key được route cùng partition nếu cần ordering.
- Fencing/epoch ngăn consumer cũ tiếp tục commit sau khi mất assignment.

Consumer group không thay idempotency. Offset commit và side effect ở database không tự nằm trong một transaction nguyên tử trừ khi dùng cơ chế transactional phù hợp.

## 12. Xử lý missed schedule, timezone và DST

Khi pause scheduler để cutover, có thể bỏ lỡ một hoặc nhiều occurrence. Cần xác định policy cho từng lịch:

- **Skip:** bỏ qua occurrence đã quá hạn.
- **Catch up once:** chạy một lần để bù trạng thái hiện tại.
- **Catch up all:** chạy từng occurrence bị lỡ; chỉ phù hợp khi mỗi kỳ phải được xử lý riêng.
- **Coalesce:** gộp nhiều occurrence bị lỡ thành một lần tổng hợp.
- **Manual review:** chờ người vận hành quyết định.

Không để scheduler v2 tự động catch up tất cả lịch bị lỡ nếu v1 cũng đã tạo Job cho các thời điểm đó. Dùng occurrence key và kiểm tra trạng thái đã tồn tại trước khi tạo bù.

### 12.1. Timezone phải được định nghĩa rõ

Cron theo giờ địa phương có thể gặp giờ bị lặp hoặc không tồn tại khi chuyển DST. Hãy xác định:

- Lịch chạy theo UTC hay business timezone.
- Khi đồng hồ chuyển sang giờ mới, occurrence được skip, chạy một lần hay chạy hai lần.
- Tên timezone dùng theo IANA, ví dụ Asia/Ho_Chi_Minh.
- Thời điểm trong occurrence key là UTC instant hay business date.
- Nếu job là tổng kết ngày, ngày nghiệp vụ được xác định theo timezone nào.

Kubernetes CronJob hỗ trợ trường timezone ở các phiên bản Kubernetes phù hợp; cần xác minh phiên bản cluster và controller. Không dựa vào timezone mặc định của container hoặc node vì chúng có thể khác nhau.

### 12.2. Catch-up có thể gây burst

Sau một khoảng pause dài, nhiều lịch có thể cùng đến hạn. Trước khi resume:

- Tính số occurrence bị lỡ.
- Áp dụng skip/coalesce/catch-up policy.
- Giới hạn concurrency và rate.
- Ưu tiên job theo độ quan trọng.
- Kiểm tra capacity DB và downstream.
- Dùng idempotency để tránh chạy lại occurrence đã được tạo.

## 13. Observability và bằng chứng không chạy trùng

Cần có metric để chứng minh một occurrence chỉ có một scheduler owner và một lần thực thi có hiệu lực.

### 13.1. Metric và log nên có

- schedule_name và occurrence_key.
- scheduler version, holder identity và leader epoch.
- job_id, queue message ID và payload version.
- worker version, Pod UID và lease/fencing token.
- scheduled_at, started_at, completed_at.
- attempt_count, retry_count và execution status.
- lock acquisition/renewal/release result.
- duplicate suppressed count.
- missed schedule và catch-up count.
- job duration, queue lag và DLQ count.

Không đưa PII hoặc payload nhạy cảm vào metric label. Dùng schedule name/version/status làm label có cardinality thấp; occurrence key chi tiết lưu trong log/event có kiểm soát.

### 13.2. Dashboard cần trả lời

1. Hiện ai là scheduler owner?
2. Có bao nhiêu scheduler process đang active và version nào?
3. Occurrence gần nhất có bao nhiêu job record?
4. Có job nào cùng occurrence key chạy đồng thời?
5. Worker v1 còn xử lý job mới hay chỉ drain job cũ?
6. Lock/Lease có renewal thất bại hoặc takeover không?
7. Có message bị redeliver, retry hoặc DLQ không?
8. Schedule nào bị lỡ trong quá trình deploy?
9. Có side effect trùng hoặc dedup nào bị kích hoạt?

### 13.3. Alert gợi ý

- Hai scheduler owner cùng phát một schedule scope.
- Duplicate occurrence bị chặn tăng bất thường.
- Lease renew thất bại liên tục hoặc leadership flap.
- Job chạy lâu hơn deadline.
- Lock contention tăng hoặc lock hết hạn khi job còn chạy.
- Queue lag/DLQ tăng.
- Job occurrence không được tạo trong thời gian mong đợi.
- Một schedule bị phát nhiều lần trong cùng kỳ.
- Worker cũ tiếp tục ghi sau khi epoch mới được cấp.

## 14. Runbook chuyển scheduler an toàn khi deploy

**Bối cảnh:** Service settlement v1 đang chạy một scheduler Deployment có ba replica. v2 thay đổi logic tổng kết và sẽ được deploy bằng Rolling Update. Tác vụ phải chạy đúng một lần cho mỗi business date.

### Giai đoạn 1 — Chuẩn bị

1. Xác nhận schedule name, timezone và occurrence key format.
2. Kiểm tra v1/v2 có dùng chung lock key và occurrence store không.
3. Kiểm tra job đang chạy, queue backlog và retry.
4. Deploy v2 với scheduler disabled hoặc standby mode.
5. So sánh schedule calculation v2 với v1 bằng dry-run.
6. Xác nhận worker v2 đọc được job payload cũ.

### Giai đoạn 2 — Drain và chuyển ownership

1. Yêu cầu v1 ngừng tạo occurrence mới.
2. Chờ hoặc checkpoint các job v1 đang chạy.
3. Thu hồi leadership hoặc chờ lease chuyển giao có kiểm soát.
4. Xác minh v1 không còn holder/quyền ghi.
5. Cấp leadership cho v2.
6. Kiểm tra epoch/fencing token mới.
7. Cho v2 phát occurrence kế tiếp qua unique occurrence store.

### Giai đoạn 3 — Xác minh

1. Kiểm tra chỉ một job record tồn tại cho business date.
2. Kiểm tra chỉ một worker claim job độc quyền.
3. Xác minh side effect dùng occurrence key làm idempotency key.
4. Quan sát job hoàn tất và đối soát kết quả.
5. Giữ v1 ở trạng thái standby trong thời gian rollback window nhưng không có quyền phát lịch.

### Giai đoạn 4 — Rollback nếu v2 lỗi

1. Dừng scheduler v2 và thu hồi leadership.
2. Drain hoặc checkpoint job v2 đang chạy.
3. Xác minh v2 không còn quyền ghi.
4. Chuyển leadership về v1 hoặc một phiên bản đã biết tốt.
5. Đọc trạng thái occurrence đã tạo; không phát lại occurrence đã completed.
6. Reprocess job lỗi bằng cùng occurrence key nếu semantics cho phép.
7. Đối soát side effect trước khi mở lịch tiếp theo.

Không chỉ scale v2 về 0 rồi scale v1 lên nếu chưa kiểm tra lock/lease và job đang chạy. Pod có thể bị kill giữa side effect và ACK, khiến job được giao lại.

## 15. Bài thực hành: triển khai cron độc quyền qua Rolling Update

**Bối cảnh:** Dịch vụ billing chạy ba replica. Mỗi replica hiện tự khởi chạy cron lúc 01:00 để tổng hợp usage theo tenant và tạo invoice draft. Release v2 thay đổi thuật toán tính usage. Đội muốn triển khai Rolling Update với maxSurge=1 và maxUnavailable=0.

### Nhiệm vụ

1. Phân tích vì sao ba replica v1 đã có nguy cơ phát cùng cron, và v2 có thể làm số scheduler tăng trong lúc rollout.
2. Tách scheduler khỏi API/worker hoặc thiết kế leader election.
3. Xác định lock scope: global, tenant hay tenant + business date.
4. Thiết kế occurrence key duy nhất cho mỗi tenant và kỳ billing.
5. Tạo job record có unique constraint và worker claim atomically.
6. Cấu hình Kubernetes Lease hoặc database lock; xác định lease duration, renew và fencing.
7. Bảo đảm worker v1/v2 đọc được payload trong giai đoạn mixed-version.
8. Thiết kế graceful drain khi Pod nhận SIGTERM.
9. Định nghĩa policy missed schedule và catch-up sau khi pause lịch.
10. Mô phỏng v1 mất kết nối sau khi giữ lock nhưng vẫn tiếp tục chạy; chứng minh fencing chặn stale writer.
11. Mô phỏng worker crash sau khi tạo invoice draft nhưng trước ACK; chứng minh idempotency không tạo invoice thứ hai.
12. Deploy v2 standby, chuyển scheduler ownership, kiểm tra một occurrence và rollback về v1.
13. Thu thập metric chứng minh không có hai owner hoặc hai side effect cho cùng occurrence.

### Ma trận kiểm thử

| Tình huống | Kết quả mong đợi | Bằng chứng |
|---|---|---|
| Ba Pod v1 cùng khởi động | Chỉ leader phát occurrence | Lease holder/leader metric |
| Pod v2 xuất hiện trong Rolling Update | Không phát lịch khi chưa có ownership | Scheduler mode và audit |
| v1/v2 cùng thử tạo occurrence | Chỉ một record được insert | Unique constraint |
| Lease hết hạn, worker cũ hoạt động lại | Write với fencing token cũ bị từ chối | DB/resource audit |
| Queue giao lại message | Job không tạo side effect trùng | Idempotency record |
| Worker nhận SIGTERM | Ngừng nhận job mới và drain/checkpoint | Shutdown log |
| Scheduler pause qua một kỳ | Missed occurrence theo đúng policy | Schedule ledger |
| Rollback về v1 | Không chạy lại occurrence đã completed | Job status và occurrence key |

### Câu hỏi tự kiểm tra

1. **Vì sao CronJob Forbid không ngăn hai CronJob v1/v2 chạy cùng giờ?**  
   *Forbid chỉ áp dụng giữa các Job do cùng một CronJob resource tạo ra; hai resource khác nhau không chia sẻ trạng thái concurrency.*

2. **Leader election có bảo đảm process cũ đã dừng không?**  
   *Không. Process cũ có thể bị pause và tiếp tục sau khi lease hết hạn; cần fencing tại tài nguyên được bảo vệ.*

3. **Lock có thay idempotency không?**  
   *Không. Lock điều phối quyền chạy đồng thời; idempotency xử lý replay, retry và crash sau side effect.*

4. **Tại sao phải dùng occurrence key thay cho thời điểm bắt đầu thực tế?**  
   *Retry có thể bắt đầu ở thời điểm khác; scheduled occurrence key giữ cùng định danh cho một lần lịch logic.*

5. **Có nên bật cron ở cả Blue và Green để so sánh?**  
   *Chỉ khi bản shadow không phát side effect hoặc cả hai dùng cơ chế coordination/dedup chung đã kiểm chứng. Thông thường chỉ một môi trường giữ scheduler ownership.*

6. **Khi nào được xóa scheduler v1?**  
   *Sau khi v2 đã nhận ownership, chạy ổn qua chu kỳ đại diện, các job v1 đã drain và rollback window không còn yêu cầu giữ owner cũ.*

## 16. Checklist trước khi deploy scheduler/worker

**Scheduler ownership**

- [ ] Scheduler được tách khỏi mọi API replica hoặc có leader election.
- [ ] Chỉ một owner được phép phát lịch cho mỗi scope.
- [ ] Leader mất quyền phải ngừng phát occurrence ngay.
- [ ] CronJob resource không bị nhân đôi giữa version/Blue-Green.
- [ ] Timezone, business date và missed-run policy được định nghĩa.
- [ ] Có ledger/unique key để phát hiện occurrence trùng.

**Lock và thực thi**

- [ ] Lock key phản ánh đúng phạm vi global/tenant/resource/partition.
- [ ] Lock có TTL/renewal và xử lý crash.
- [ ] Tài nguyên ghi có kiểm tra fencing token nếu stale owner có thể gây hại.
- [ ] Worker claim job atomically.
- [ ] Side effect có idempotency key hoặc deduplication.
- [ ] Queue redelivery, retry và DLQ được xử lý.
- [ ] Worker cũ/new tương thích payload trong thời gian mixed-version.

**Deploy và rollback**

- [ ] Scheduler phiên bản mới ở standby/dry-run trước cutover.
- [ ] Job đang chạy được drain hoặc checkpoint.
- [ ] Ownership được thu hồi/cấp theo thứ tự và có audit.
- [ ] Không có khoảng thời gian hai owner cùng được phép phát lịch.
- [ ] Missed schedule được catch up/skip/coalesce theo policy.
- [ ] Rollback không phát lại occurrence đã hoàn thành.
- [ ] Có metric xác nhận owner, duplicate suppression và side effect.

**Kết luận:** tránh hai phiên bản cùng chạy cron hoặc singleton task cần kiểm soát cả việc phát lịch lẫn việc thực thi job. Kubernetes CronJob với Forbid chỉ ngăn Job chồng lấn trong cùng một CronJob resource; nó không khóa hai resource v1/v2. Leader election hoặc distributed lock xác định owner, fencing token ngăn stale process tiếp tục ghi, còn unique occurrence key và idempotency bảo vệ trước retry/redelivery. Khi deploy, hãy đưa phiên bản mới vào standby, drain phiên bản cũ, chuyển ownership có kiểm chứng rồi mới bật lịch mới.
