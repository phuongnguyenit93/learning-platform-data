# Thiết kế tác vụ có thể chạy lặp khi có retry hoặc thực thi trùng trong Kubernetes

## Mục tiêu học tập

Kubernetes **Job** giúp chạy một tác vụ hữu hạn đến khi đạt tiêu chí hoàn thành; **CronJob** tạo Job theo lịch. Cả hai cung cấp cơ chế điều phối và retry, nhưng **không bảo đảm một nghiệp vụ chỉ được thực thi đúng một lần**. Pod có thể bị thay thế, container có thể restart, Job có thể bị tạo lại và CronJob có thể bỏ lỡ hoặc tạo hơn một Job cho cùng mốc lịch. Nếu chương trình gửi email, ghi báo cáo hoặc chuyển tiền không chống trùng, một lần retry có thể trở thành lỗi dữ liệu.

Bài thuộc chương **Job và CronJob** của lộ trình Kubernetes, nối kiến thức Pod, Deployment, scheduling, storage và RBAC với triển khai, giám sát và khắc phục sự cố workload theo nguyên tắc **trạng thái mong muốn và vận hành an toàn**.

Sau bài này, bạn có thể:

1. Giải thích vì sao Job/CronJob phải được thiết kế theo giả định **có thể chạy lại hoặc chạy trùng**, không mặc định “exactly once”.
2. Phân biệt lần chạy Pod, Job, mốc lịch CronJob và **business operation**; chọn khóa idempotency ổn định.
3. Dùng unique constraint, transaction, upsert hoặc claim/lease có fencing để giới hạn tác dụng phụ trùng.
4. Hiểu giới hạn của `backoffLimit`, `restartPolicy`, `parallelism`, `completions`, `activeDeadlineSeconds` và `concurrencyPolicy`.
5. Xử lý hiệu ứng ngoài database bằng idempotency key của API, transactional outbox/inbox và đối soát trạng thái.
6. Thử nghiệm retry và hai Job trùng business key trên cluster lab, kiểm tra logs, conditions và thiết kế an toàn khi đưa vào production.

## 1. Vì sao Kubernetes có thể chạy lại một tác vụ?

Giả sử mỗi ngày có Job tạo báo cáo doanh thu: đọc dữ liệu, tính tổng, ghi báo cáo và gửi email. Hãy xem các sự cố:

| Tình huống | Kubernetes nhìn thấy | Điều có thể đã xảy ra trong nghiệp vụ |
|---|---|---|
| Container thoát với exit code khác `0` | Attempt thất bại; Job có thể retry | Báo cáo đã ghi nhưng gửi email chưa xong. |
| Node chết sau khi database commit | Không quan sát được Pod hoàn tất | Pod thay thế có thể chạy lại bước ghi. |
| Job bị chậm và người vận hành tạo Job khác | Hai Job khác tên đang chạy | Cùng một kỳ dữ liệu được xử lý hai lần. |
| Controller thay Pod khi Pod cũ vẫn đang kết thúc | Có thể xảy ra giai đoạn chồng lấn | Hai tiến trình có thể cùng ghi vào tài nguyên ngoài. |
| CronJob controller trễ hoặc gặp lỗi | Lần lịch có thể bị bỏ hoặc trùng | Kỳ báo cáo bị thiếu hoặc được xử lý lặp. |
| Timeout HTTP sau khi bên nhận đã xử lý | Program thấy lỗi kết nối | Một giao dịch bên ngoài đã được commit dù client chưa nhận phản hồi. |

**`Job.status.succeeded: 1` không chứng minh logic chỉ khởi động một lần.** Và `Job.status.failed` cũng không chứng minh chưa có tác dụng phụ nào. Kubernetes điều phối **lần thử**, không hiểu tác động lên hệ thống nghiệp vụ.

### 1.1. Tư duy at-least-once, nhưng không xem đó là cam kết lịch luôn được chạy

Để phục hồi từ lỗi tạm thời, hệ thống cho phép retry: một business operation có thể được thực hiện nhiều attempt. Đây là nền tảng của cách thiết kế **chịu at-least-once execution**.

Điều đó **không** có nghĩa CronJob cam kết mọi lịch chắc chắn chạy: mốc lịch có thể bị bỏ, Job có thể không schedule được hoặc hết deadline. Hãy chuẩn bị cho cả **0, 1 hoặc nhiều attempt**, trong đó cùng một operation nếu có nhiều attempt sẽ không tạo ra hiệu ứng ngoài ý muốn.

~~~mermaid
flowchart TD
    O["Business operation<br/>report:2026-11-28"]
    A["Job / Pod attempt A"]
    B["Job / Pod attempt B"]
    D[("Kho idempotency dùng chung<br/>unique business key")]
    Q{"Operation đã commit?"}
    W["Ghi hiệu ứng một lần<br/>trong transaction"]
    S["Không ghi trùng<br/>trả kết quả cũ"]
    O --> A --> D
    O --> B --> D
    D --> Q
    Q -->|"Chưa"| W
    Q -->|"Rồi"| S
~~~

Nhánh “chưa” phải được bảo vệ bằng **kiểm tra và ghi nguyên tử**. Hai worker cùng thực hiện `SELECT` rồi `INSERT` độc lập có thể đều nhìn thấy “chưa có”, vì thế sơ đồ chỉ đúng khi kho dữ liệu có cơ chế concurrency thực sự.

## 2. Idempotency là gì và định danh tác vụ như thế nào?

Một phép xử lý `f` được gọi là **idempotent** nếu lặp lại nó với cùng ý định không làm thay đổi kết quả cuối cùng so với một lần:

\[
f(f(x)) = f(x)
\]

Trong nghiệp vụ, cần nói rõ **hiệu ứng nào** phải không bị lặp:

- “Đặt đơn hàng thành trạng thái `PAID`” có thể idempotent nếu chỉ một chuyển trạng thái hợp lệ được ghi nhận cho operation ID đó.
- “Cộng 100.000 đồng vào số dư” **không idempotent** nếu mỗi lần gọi đều cộng thêm.
- “Ghi báo cáo ngày D bằng upsert trên khóa (store_id, report_day)” có thể idempotent nếu cách tính và các ràng buộc đúng.
- “Gửi email cho khách hàng” không tự idempotent; retry có thể gửi hai email nếu bên nhận không hỗ trợ dedup.

### 2.1. Phân biệt năm loại danh tính

| Khái niệm | Ví dụ | Dùng để làm gì? |
|---|---|---|
| **Pod attempt** | Pod UID, container restart count | Chẩn đoán một lần chạy cụ thể. |
| **Job** | `daily-report-289710` | Theo dõi đối tượng Job Kubernetes. |
| **Schedule occurrence** | Lịch 02:00 ngày 29/11 | Biết lịch danh nghĩa tạo Job. |
| **Business operation** | Báo cáo doanh thu ngày 28/11 cho cửa hàng X | Xác định hiệu ứng duy nhất cần tạo. |
| **Idempotency key** | `report:store-X:2026-11-28` | Ngăn nhiều attempt cùng ghi một hiệu ứng. |

### 2.2. Quy tắc chọn khóa idempotency

Một khóa tốt:

1. **Không đổi khi retry:** cùng business operation thì Pod mới, Job khác hoặc backfill đều dùng cùng key.
2. **Phân biệt nghiệp vụ thật sự khác:** các cửa hàng, kỳ dữ liệu hoặc phiên bản xử lý khác nhau không va chạm.
3. **Đại diện cho kỳ kinh doanh**, không nhất thiết là ngày mà process đang chạy; một Job chạy trễ qua nửa đêm vẫn xử lý kỳ đã được định danh.
4. **Có kiểm tra payload:** cùng key nhưng yêu cầu khác nội dung phải báo conflict, không được âm thầm coi là đã làm.
5. **Lưu tại kho bền vững, chia sẻ giữa Pod/Job**, không phải local memory, file `emptyDir` hoặc biến môi trường của một tiến trình.

Ví dụ:

~~~text
invoice:order-4382:issue-v1
daily-report:store-17:2026-11-28:Asia_Ho_Chi_Minh
settlement:merchant-24:period-2026-W48
consumer:payments:event-5bb2a1
~~~

Các key chỉ minh họa. Cần chuẩn hóa định dạng, giới hạn độ dài, tránh thông tin cá nhân nhạy cảm và quy định rõ cách version operation. **Không dùng Pod UID, Job name hoặc một UUID mới mỗi lần retry làm idempotency key**: chúng biến mỗi attempt thành một operation mới nên không chống trùng.

### 2.3. Ba cấp bảo vệ khác nhau

| Cấp | Công cụ | Điều chưa được bảo đảm |
|---|---|---|
| Kubernetes orchestration | Job retry, CronJob Forbid, số replica/parallelism | Business effect vẫn có thể lặp. |
| Tính duy nhất trong một kho dữ liệu | Unique constraint, transaction, conditional update | Không tự bảo vệ side effect ở hệ thống ngoài. |
| Bảo vệ end-to-end | Idempotency key phía nhận, inbox/outbox, reconciliation | Cần chính sách khi response không chắc chắn, hết TTL hoặc payload khác. |

## 3. Chống trùng bằng database: unique constraint và transaction

### 3.1. Sai lầm “SELECT rồi INSERT”

Hai Pod có thể cùng chạy:

~~~text
Pod A: SELECT WHERE operation_key = X -> chưa có
Pod B: SELECT WHERE operation_key = X -> chưa có
Pod A: ghi hiệu ứng X               -> thành công
Pod B: ghi hiệu ứng X               -> thành công nếu không có ràng buộc
~~~

Một lần `SELECT` thường không khóa được toàn bộ khoảng giữa kiểm tra và cập nhật. Phải để **database chung** quyết định ai có quyền commit operation.

### 3.2. Ví dụ PostgreSQL

~~~sql
CREATE TABLE processed_operations (
    operation_key TEXT PRIMARY KEY,
    payload_hash TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE daily_reports (
    store_id TEXT NOT NULL,
    report_day DATE NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (store_id, report_day)
);
~~~

Thuật toán an toàn hơn:

~~~text
BEGIN TRANSACTION
  key := "daily-report:store-17:2026-11-28"
  hash := hash(canonical_input)

  INSERT processed_operations(key, hash)
      ON CONFLICT (operation_key) DO NOTHING

  IF insert không tạo dòng:
      đọc operation đã có
      IF payload_hash khác -> báo KEY_REUSED_WITH_DIFFERENT_PAYLOAD
      ELSE -> trả ALREADY_DONE, không chạy business update
  ELSE:
      tính kết quả
      UPSERT daily_reports theo (store_id, report_day)
      kiểm tra invariant; nếu sai thì ROLLBACK
      nếu đúng thì COMMIT
END TRANSACTION
~~~

Đây là **pseudocode**. Cần hiện thực bằng transaction và xử lý lỗi phù hợp database/ngôn ngữ, kiểm tra isolation/unique constraint/commit status.

**Bắt buộc** ghi marker dedup **và hiệu ứng nghiệp vụ trong cùng transaction** khi chúng cùng thuộc một DB. Nếu commit marker trước rồi việc ghi báo cáo lỗi, retry sẽ bị bỏ qua dù nghiệp vụ chưa xong. Nếu commit báo cáo trước rồi mới ghi marker, retry có thể nhân đôi hiệu ứng.

### 3.3. Cập nhật cộng dồn cần điều kiện

~~~sql
-- PostgreSQL minh họa, nhánh affected_rows phải được kiểm tra bởi code.
BEGIN;
INSERT INTO processed_operations (operation_key, payload_hash)
VALUES ('credit:order-4382', 'canonical-payload-hash')
ON CONFLICT (operation_key) DO NOTHING;

-- CHỈ KHI affected_rows của INSERT = 1 mới chạy:
UPDATE accounts
SET balance = balance + 100000
WHERE account_id = 'account-17';

-- Nếu dữ liệu/invariant không hợp lệ: ROLLBACK.
-- Nếu key đã tồn tại: đọc/so khớp hash và kết quả cũ; không UPDATE.
COMMIT;
~~~

Không chạy nguyên xi đoạn SQL trên: nhánh điều kiện nằm trong chú thích để làm rõ thiết kế. **Nếu luôn chạy UPDATE mà không kiểm tra insert**, hiệu ứng vẫn bị lặp. Trong triển khai thật, phải kiểm tra đúng một tài khoản được cập nhật, lỗi transaction và payload hash.

Một bản ghi “đã xử lý” nhưng tính sai kỳ báo cáo vẫn là lỗi. Idempotency chỉ chống lặp **theo định nghĩa operation**, không tự bảo đảm logic nghiệp vụ đúng. Khi muốn chạy lại vì sửa thuật toán, cần version operation và replay có chủ đích.

## 4. Việc dài: claim, lease, fencing và checkpoint

Một Job nhập hàng triệu bản ghi khó giữ trong một transaction. Có thể chia thành chunk, lưu trạng thái bền vững và cho worker **claim công việc bằng thao tác nguyên tử**:

~~~text
PENDING -> RUNNING(owner=A, lease_until=T, fence=7)
RUNNING -> SUCCEEDED(result)
RUNNING -> RETRYABLE_FAILED
RETRYABLE_FAILED -> RUNNING(owner=B, fence=8)
~~~

- **Lease** giúp phát hiện quyền xử lý có thể hết hạn, **không tự tắt** worker cũ. Một worker mất mạng có thể tỉnh lại sau khi B đã claim.
- **Fencing token** tăng khi ownership đổi; nơi ghi dữ liệu phải từ chối write với token cũ. Không có enforcement ở đích thì chỉ tăng counter không đủ.
- **Checkpoint** theo chunk phải có semantics rõ, tránh đánh dấu DONE trước khi hiệu ứng chunk được commit.
- **Phân vùng dữ liệu** nên có khóa như `import:batch-88:chunk-0002`; mỗi chunk dùng transaction và unique key riêng.

Với Job có `completionMode: Indexed`, completion index có thể đại diện một phần dữ liệu. Nhưng **một index vẫn có thể chạy nhiều attempt** sau retry. Dùng `batch ID + index` làm business key, không dùng mỗi index `2` vì nhiều batch đều có index đó.

## 5. Side effect bên ngoài: API idempotency và outbox/inbox

### 5.1. Timeout không chứng minh bên nhận chưa thực hiện

~~~text
Job gửi POST /charge (request_id = payment-4382)
Payment provider xử lý thành công
Kết nối bị đứt trước khi Job nhận response
Job thấy timeout và chuẩn bị retry
~~~

Nếu retry với một key mới, khách hàng có thể bị thu tiền hai lần. Cần:

1. Dùng **idempotency key ổn định** theo hợp đồng API phía nhận (nếu có).
2. Retry với **cùng key và cùng payload**.
3. Khi response không chắc chắn, tra cứu trạng thái theo key hoặc đối soát trước khi tạo hiệu ứng mới.
4. Hiểu TTL key, chính sách provider khi cùng key nhưng payload khác và lỗi giao dịch nửa chừng.
5. Không in token/secret hoặc dữ liệu thanh toán nhạy cảm trong log Job.

Nếu API ngoài không hỗ trợ idempotency, phải thiết kế reconciliation, khóa nghiệp vụ hoặc compensating action phù hợp. Không thể tự bảo đảm exactly-once chỉ bằng cách tăng timeout hoặc dùng `concurrencyPolicy: Forbid`.

### 5.2. Transactional outbox và consumer inbox

Để vừa cập nhật DB vừa phát sự kiện, không được tin rằng hai thao tác độc lập sẽ cùng thành công:

~~~text
COMMIT cập nhật đơn hàng
CRASH trước khi publish event
~~~

Hoặc:

~~~text
Publish event
CRASH trước khi COMMIT cập nhật đơn hàng
~~~

**Transactional outbox** ghi hiệu ứng business và dòng `outbox_events` trong **cùng database transaction**. Một publisher riêng gửi event. Nếu publisher crash **sau khi gửi nhưng trước khi ghi đã gửi**, event có thể được publish lại.

~~~mermaid
flowchart LR
    J["Job xử lý operation X"]
    DB[("DB transaction<br/>business + outbox event")]
    P["Publisher có thể retry"]
    B["Broker / API"]
    I[("Consumer inbox<br/>unique event ID")]
    E["Hiệu ứng đích"]
    J --> DB --> P --> B --> I --> E
    P -.->|"retry cùng event ID"| B
~~~

**Inbox/dedup phía nhận** bảo đảm event trùng không nhân đôi hiệu ứng ở đích. Outbox không loại bỏ mọi duplicate message; nó giúp không mất event giữa các lần commit, khi đi cùng cơ chế tiêu thụ an toàn.

### 5.3. Tác vụ có nhiều bước

Với các bước A → B → C, retry không được giả định mọi thứ bắt đầu ở trạng thái trống. Cần checkpoint riêng từng bước, transaction ngắn khi có thể, state machine `PENDING/IN_PROGRESS/COMPLETED`, và kế hoạch bù trừ khi tác dụng phụ ngoài DB không thể rollback nguyên tử.

**Không dùng `emptyDir` hoặc file local để đánh dấu “đã chuyển tiền” hay “đã gửi email”**: local state mất khi Pod bị thay thế và không chia sẻ với Job khác.

## 6. Các tham số Job ảnh hưởng retry và thực thi song song

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: batch-worker
  namespace: jobs-lab
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 3
  activeDeadlineSeconds: 300
  ttlSecondsAfterFinished: 900
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command:
            - sh
            - -c
            - |
              set -eu
              echo "Simulate operation report:store-17:2026-11-28"
              echo "No external side effect"
~~~

| Trường | Mục đích | Bảo đảm không duplicate? |
|---|---|---|
| `completions` | Số Pod hoàn tất thành công mong muốn | **Không**: nhiều attempt có thể cùng hướng đến một completion. |
| `parallelism` | Mức song song mục tiêu của Pod trong Job | **Không**: retry và Job độc lập vẫn xảy ra. |
| `backoffLimit` | Giới hạn thử lại khi có lỗi | **Không**: giảm attempt không đảo ngược hiệu ứng đã commit. |
| `activeDeadlineSeconds` | Thời hạn hoạt động của Job | **Không**: hiệu ứng có thể đã xảy ra trước khi hết hạn. |
| `restartPolicy: Never` | Thường tạo Pod mới nếu attempt thất bại và Job còn retry | **Không**: Pod mới có ephemeral state mới. |
| `restartPolicy: OnFailure` | Kubelet có thể restart container lỗi trong cùng Pod | **Không**: cùng container vẫn chạy lại logic. |
| `ttlSecondsAfterFinished` | Dọn Job và Pod liên quan sau khi kết thúc | **Không**: không xóa giao dịch ngoài cluster. |

Job Pod template thường cho phép `restartPolicy: Never` hoặc `OnFailure`, không dùng `Always`. Giá trị mặc định thông thường của `backoffLimit` là **6** nếu không có các cấu hình retry đặc biệt. Khi `activeDeadlineSeconds` bị vượt, Job có thể thất bại dù chưa hết `backoffLimit`.

Với `parallelism: 1`, Job hướng tới một Pod active tại một thời điểm, **không cam kết đúng một lần thực thi trong toàn lịch sử**. Pod cũ đang terminating và Pod mới được tạo có thể cùng có tác dụng bên ngoài. Thêm Job thủ công nữa vẫn có thể trùng business key.

### 6.1. Indexed Job

~~~yaml
spec:
  completionMode: Indexed
  completions: 4
  parallelism: 2
~~~

Indexed Job cung cấp completion index tương ứng phần việc và có cơ chế cung cấp `JOB_COMPLETION_INDEX` cho container khi được hỗ trợ. Nó **không bảo đảm index chỉ chạy một attempt**. Tên business operation cần chứa batch ID và index, ví dụ `import:batch-88:partition-2`, đồng thời việc ghi phần dữ liệu đó vẫn cần idempotent.

## 7. CronJob: lịch, chồng lấn và những điều không được bảo đảm

CronJob tạo **Job theo lịch**, Job controller tạo Pod. Đó là các lớp tách biệt:

~~~mermaid
flowchart LR
    C["CronJob schedule"]
    J1["Job mốc A"]
    J2["Job mốc B"]
    P1["Pod attempt A1"]
    P2["Pod attempt A2 retry"]
    P3["Pod attempt B1"]
    D[("Kho idempotency chung")]
    C --> J1
    C --> J2
    J1 --> P1
    J1 --> P2
    J2 --> P3
    P1 --> D
    P2 --> D
    P3 --> D
~~~

### 7.1. `concurrencyPolicy` không phải distributed lock

| Giá trị | Khi mốc lịch mới đến và Job trước còn active | Giới hạn |
|---|---|---|
| `Allow` (mặc định) | Có thể tạo Job mới chồng lấn | Hai kỳ hoặc hai Job có thể đồng thời ghi dữ liệu. |
| `Forbid` | Không tạo Job mới theo lịch khi Job trước thuộc **cùng CronJob** còn active | Không khóa manual Job, CronJob khác hay retry trong Job. |
| `Replace` | Thay Job active cùng CronJob bằng Job mới | Xóa/thay không chứng minh side effect cũ đã dừng, có thể chồng tác động bên ngoài. |

`Forbid` giảm chồng lấn **giữa các Job theo lịch của cùng CronJob**, không phải khóa ở database. Một Pod có thể retry, một manual Job có thể chạy song song, và CronJob khác có thể xử lý cùng operation. Đặc biệt với tác vụ stateful, `Replace` chỉ nên dùng sau khi hiểu cancellation và quy tắc fencing/idempotency.

### 7.2. Những tham số lịch quan trọng

| Trường | Ý nghĩa | Rủi ro |
|---|---|---|
| `schedule` | Biểu thức cron năm trường, ví dụ `"0 2 * * *"` | Chỉ cho biết mốc lịch, không tự xác định kỳ dữ liệu báo cáo. |
| `timeZone` | Múi giờ IANA, ví dụ `"Etc/UTC"` | Cần kiểm tra phiên bản hỗ trợ và DST của múi giờ kinh doanh. |
| `startingDeadlineSeconds` | Mốc lịch quá trễ có thể bị bỏ qua | Đặt quá thấp so với nhịp controller có thể bỏ lịch ngoài ý muốn. |
| `suspend` | Dừng tạo Job mới **theo lịch** | Không dừng Job đang active, không cấm manual Job. |
| `jobTemplate` | Mẫu Job mới | Sửa mẫu không đổi Job đã tạo. |
| `successfulJobsHistoryLimit` / `failedJobsHistoryLimit` | Giữ một số Job cũ phục vụ quan sát | Không thay backup logs hoặc kho kết quả nghiệp vụ. |

CronJob controller hoạt động theo vòng reconcile; Job có thể được tạo trễ, lịch có thể bị lỡ hoặc trong một số tình huống có hơn một Job cho cùng lần lịch. Vì thế, idempotency vẫn bắt buộc với tác vụ có side effect.

**Phân biệt thời hạn:** `startingDeadlineSeconds` quyết định một lần lịch có được bắt đầu khi trễ không; `activeDeadlineSeconds` quyết định Job có thể hoạt động bao lâu; timeout cho từng request phải do chương trình quản lý. Với lịch có `startingDeadlineSeconds` cực nhỏ so với khoảng reconcile của controller, Job có thể không được tạo như dự kiến.

### 7.3. Kỳ nghiệp vụ và múi giờ

Một CronJob báo cáo doanh thu **ngày hôm trước theo Asia/Ho_Chi_Minh** không nên luôn dùng `date -u +%Y-%m-%d` tại thời điểm container chạy để chọn kỳ:

- Job chạy trễ qua nửa đêm có thể lấy nhầm ngày.
- Backfill kỳ cũ đòi hỏi key chính xác theo **kỳ cần chạy lại**.
- Một số múi giờ khác có DST: có giờ không tồn tại hoặc xảy ra hai lần.
- Manual Job tạo từ template có thể không có metadata lịch danh nghĩa như Job do CronJob controller tạo.

Một số phiên bản Kubernetes gắn annotation `batch.kubernetes.io/cronjob-scheduled-timestamp` vào Job được tạo theo lịch; nếu dựa vào đó phải kiểm tra phiên bản và xử lý trường hợp không có annotation. Thiết kế tốt hơn cho business-critical tasks là cung cấp `business_period`/`operation_id` rõ ràng hoặc lưu các kỳ cần xử lý trong database queue; retry giữ cùng key.

## 8. Manifest CronJob thử nghiệm: lịch an toàn, không có tác dụng phụ

Ví dụ này tạo **CronJob mô phỏng**, chỉ ghi log; không gửi email, không kết nối database và không làm thay đổi dữ liệu ngoài cluster. `suspend: true` ngăn lịch tự chạy trong lab, nhưng vẫn có thể **tạo hai Job thủ công từ template** để minh họa thực thi trùng.

Lưu thành `cronjob.yaml`:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: idempotency-demo
  namespace: jobs-lab
  labels:
    app: idempotency-demo
spec:
  schedule: "*/5 * * * *"
  timeZone: "Etc/UTC"
  suspend: true
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 180
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 1
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 120
      ttlSecondsAfterFinished: 900
      template:
        metadata:
          labels:
            app: idempotency-demo
        spec:
          restartPolicy: Never
          containers:
            - name: worker
              image: busybox:1.36
              command:
                - sh
                - -c
                - |
                  set -eu
                  period="$(date -u +%Y-%m-%d)"
                  operation_key="daily-report:lab:$period"
                  echo "SIMULATION operation_key=$operation_key"
                  echo "Real worker would atomically deduplicate this key"
                  sleep 3
                  echo "simulated_attempt_finished"
              resources:
                requests:
                  cpu: 20m
                  memory: 32Mi
                limits:
                  cpu: 100m
                  memory: 64Mi
~~~

**Ý nghĩa và giới hạn:**

- Hai Job trong **cùng ngày UTC** thường in cùng `operation_key`, cho thấy tên Job/Pod khác nhau không có nghĩa nghiệp vụ khác nhau.
- `date -u` chỉ để mô phỏng; nó **không an toàn** nếu dùng làm khóa kỳ báo cáo có chạy bù, chạy trễ hoặc múi giờ khác.
- Script **không thật sự thực hiện dedup**. Trong production, thay phần `echo` bằng transaction/unique constraint hoặc API idempotency ở mục 3–5.
- `suspend: true` không ngăn người có quyền tạo Job thủ công. `concurrencyPolicy: Forbid` không điều phối hai manual Job đó.
- `timeZone` cần bản Kubernetes hỗ trợ; nếu API server cũ báo unknown field, xác minh khả năng hỗ trợ trước khi điều chỉnh manifest.
- `ttlSecondsAfterFinished` giúp dọn Job/Pod khi hoàn tất, nên log của lab có thể không còn sau TTL. Trong production cần hệ thống lưu log và business audit độc lập.

## 9. Thực hành: nhìn thấy retry và hai Job trùng business key

**Điều kiện:** cluster thử nghiệm (kind, minikube hoặc namespace lab được cấp), kubeconfig đúng, `kubectl` và quyền tạo Job/CronJob. Không chạy trên production. Chỉ thao tác ở namespace `jobs-lab` do bạn sở hữu.

### Bước 1 — Xác nhận đích và tạo namespace

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl create namespace jobs-lab
kubectl auth can-i create jobs.batch -n jobs-lab
kubectl auth can-i create cronjobs.batch -n jobs-lab
~~~

Nếu không có quyền tạo namespace, dùng namespace lab được cấp và cập nhật **toàn bộ** tên namespace trong các lệnh/file. Không tự thêm RBAC cluster-admin để chạy thử.

### Bước 2 — Tạo Job cố ý lỗi lần đầu, sau đó retry thành công

Để quan sát khác biệt giữa **container restart trong cùng Pod** và Pod bị tạo lại, dùng `restartPolicy: OnFailure` với `emptyDir` tạm. Lưu thành `retry-once.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: retry-once
  namespace: jobs-lab
spec:
  backoffLimit: 3
  activeDeadlineSeconds: 180
  ttlSecondsAfterFinished: 900
  template:
    spec:
      restartPolicy: OnFailure
      volumes:
        - name: scratch
          emptyDir: {}
      containers:
        - name: worker
          image: busybox:1.36
          command:
            - sh
            - -c
            - |
              set -eu
              if [ ! -f /work/attempted ]; then
                echo "first attempt: fail intentionally"
                echo "yes" > /work/attempted
                exit 17
              fi
              echo "next attempt: success"
          volumeMounts:
            - name: scratch
              mountPath: /work
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
~~~

Áp dụng và quan sát:

~~~bash
kubectl apply --dry-run=server -f retry-once.yaml
kubectl apply -f retry-once.yaml
kubectl -n jobs-lab get jobs,pods -o wide
kubectl -n jobs-lab wait --for=condition=complete job/retry-once --timeout=180s
kubectl -n jobs-lab describe job retry-once
~~~

Lần đầu script tạo marker trong `emptyDir` và exit `17`. Với `OnFailure`, kubelet thường restart container trong **cùng Pod**; lần sau thấy marker và thoát `0`. Lấy tên Pod thực tế:

~~~bash
kubectl -n jobs-lab get pods -l batch.kubernetes.io/job-name=retry-once
kubectl -n jobs-lab logs TEN_POD -c worker
kubectl -n jobs-lab logs TEN_POD -c worker --previous
kubectl -n jobs-lab get pod TEN_POD -o yaml
~~~

Thay `TEN_POD` bằng tên Pod từ `get pods`. Trong cluster cũ, label `batch.kubernetes.io/job-name` có thể không có; xem `--show-labels` và dùng `job-name=retry-once` khi phù hợp. `--previous` chỉ có dữ liệu nếu container đã restart và runtime còn lưu log.

**Giới hạn quan trọng:** `emptyDir` tồn tại qua lần restart **container trong cùng Pod**, nhưng bị mất khi Pod bị thay thế hoặc bị loại khỏi node. Nếu node chết, Job có thể tạo Pod mới và script lại trải qua “first attempt”. Đây là thí nghiệm về retry, **không phải idempotency dùng được cho nghiệp vụ thật**.

### Bước 3 — Tạo hai Job độc lập từ một CronJob đang suspend

Lưu manifest ở mục 8 vào `cronjob.yaml`, sau đó:

~~~bash
kubectl apply --dry-run=server -f cronjob.yaml
kubectl apply -f cronjob.yaml
kubectl -n jobs-lab get cronjob idempotency-demo -o yaml

kubectl -n jobs-lab create job manual-run-a --from=cronjob/idempotency-demo
kubectl -n jobs-lab create job manual-run-b --from=cronjob/idempotency-demo

kubectl -n jobs-lab get jobs,pods -o wide
kubectl -n jobs-lab wait --for=condition=complete job/manual-run-a --timeout=180s
kubectl -n jobs-lab wait --for=condition=complete job/manual-run-b --timeout=180s
kubectl -n jobs-lab logs job/manual-run-a
kubectl -n jobs-lab logs job/manual-run-b
~~~

Nếu chạy trong cùng một ngày UTC, hai Job in cùng `operation_key=daily-report:lab:YYYY-MM-DD`. Tên Job/Pod khác nhau, nhưng **business operation giống nhau**. `concurrencyPolicy: Forbid` của CronJob không ngăn hai Job thủ công, dù chúng lấy cùng template.

Không kết luận đã có **hiệu ứng trùng** trên database: script chỉ in log. Với Job thật, hai attempt cùng key sẽ tranh quyền trên unique constraint/transaction và chỉ một attempt được phép commit hiệu ứng đó.

### Bước 4 — Xem Job, Pod, retry và Events

~~~bash
kubectl -n jobs-lab get cronjobs,jobs,pods
kubectl -n jobs-lab describe cronjob idempotency-demo
kubectl -n jobs-lab describe job manual-run-a
kubectl -n jobs-lab get events --sort-by=.lastTimestamp
~~~

So sánh `Job.status.succeeded`, Pod restart count, Job conditions, start/completion time và **business key** trong log. Chỉ có Job Complete là chưa đủ: cần biết người nhận nghiệp vụ đã ghi bao nhiêu operation duy nhất.

### Bước 5 — Dọn dẹp

~~~bash
kubectl config current-context
kubectl -n jobs-lab get cronjobs,jobs,pods
~~~

Chỉ khi `jobs-lab` do bạn tạo riêng cho bài này và không chứa dữ liệu/workload của người khác:

~~~bash
kubectl delete namespace jobs-lab
~~~

Xóa namespace sẽ yêu cầu xóa các đối tượng namespaced bên trong. Nó **không tự hoàn nguyên** các hiệu ứng đã được Job tạo ở API ngoài hoặc database thật. Bài lab này chủ động không tạo hiệu ứng bên ngoài.

## 10. Thiết kế retry theo loại lỗi và tổng ngân sách thử lại

Không nên retry mọi lỗi như nhau:

| Loại lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| **Tạm thời** | HTTP 503, broker không sẵn sàng, timeout mạng | Retry có giới hạn với exponential backoff, jitter và idempotency key không đổi. |
| **Dữ liệu sai** | JSON invalid, thiếu trường bắt buộc | Báo permanent failure, đưa vào nơi xử lý lỗi; không retry vô hạn cùng input. |
| **Xung đột idempotency** | Cùng key nhưng payload hash khác | Báo conflict cần điều tra, không coi là duplicate hợp lệ. |
| **Cấu hình / RBAC sai** | Forbidden, Secret không tồn tại | Sửa cấu hình/quyền, retry trong Job không tự giải quyết. |
| **Thiếu tài nguyên** | OOMKilled, Pod Pending vì quota/taint | Kiểm tra requests/limits, batch size, scheduling và Events. |
| **Phản hồi không chắc chắn** | API ngoài timeout sau khi xử lý | Reconcile/tra cứu theo cùng key trước khi phát hiệu ứng mới. |
| **Đã quá deadline nghiệp vụ** | Báo cáo quá thời hạn chốt | Đánh dấu missed/expired hoặc chạy bù có kiểm soát; không giả định vẫn nên tiếp tục. |

Retry trong chương trình **và** retry của Job có thể nhân nhau. Nếu mỗi container tự retry 5 lần và Job khởi động 4 attempt, có thể lên tới khoảng 20 request tới dependency, tùy logic và điểm lỗi. Cần xác định **retry budget tổng**, timeout từng request và circuit breaker để tránh retry storm.

### 10.1. Shutdown và cancellation

Job có thể bị xóa, vượt `activeDeadlineSeconds`, bị thay thế hoặc mất node đột ngột. Worker nên:

- Xử lý `SIGTERM` phù hợp runtime; ngừng nhận việc mới và hoàn tất/hủy bước đang làm theo deadline.
- Chỉ đánh dấu DONE khi hiệu ứng tương ứng đã commit.
- Khi phải dừng giữa chừng, ghi checkpoint có thể resume an toàn thay vì coi trạng thái local là hoàn tất.
- Không đặt toàn bộ độ an toàn vào cleanup handler: node mất nguồn có thể không gửi tín hiệu shutdown.

### 10.2. Tăng parallelism đúng cách

Khi dùng nhiều Pod hoặc Job:

1. Partition dữ liệu có business key rõ ràng.
2. Claim operation nguyên tử, dùng lease/fencing nếu một công việc có thể đổi owner.
3. Bảo vệ hiệu ứng bằng DB transaction hoặc API idempotency tại đích.
4. Giới hạn tải lên database, broker và API ngoài.
5. Đo duplicate attempt và operation duy nhất đã commit.

Một mutex/file marker trên local filesystem không giải quyết concurrency giữa Pod khác node. Với storage chia sẻ, chỉ dùng file lock nếu semantics của filesystem, lỗi mạng và fencing thực sự đáp ứng hợp đồng ứng dụng.

## 11. Quan sát và khắc phục sự cố Job/CronJob

### 11.1. Lệnh và trạng thái

~~~bash
kubectl -n jobs-lab get cronjobs,jobs,pods
kubectl -n jobs-lab describe cronjob idempotency-demo
kubectl -n jobs-lab describe job retry-once
kubectl -n jobs-lab get job retry-once -o yaml
kubectl -n jobs-lab get events --sort-by=.lastTimestamp
~~~

| Dữ liệu | Cách đọc |
|---|---|
| `CronJob.status.lastScheduleTime` | Mốc controller ghi nhận đã lên lịch, không chứng minh business effect hoàn tất. |
| `CronJob.status.lastSuccessfulTime` (nếu có) | Lần Job liên quan hoàn thành theo controller, không thay đối soát nghiệp vụ. |
| `CronJob.status.active` | Các Job đang active theo CronJob. |
| `Job.status.active`, `succeeded`, `failed` | Thống kê Pod/lần hoàn thành theo controller, phải đọc cùng conditions. |
| `Job.status.conditions[type=Complete/Failed]` | Job được đánh dấu hoàn thành hay thất bại. |
| Pod `containerStatuses` và `lastState` | Exit code, OOMKilled và restart count. |
| Pod logs và Events | Lỗi chương trình, image pull, scheduling, quota hoặc volume. |

`kubectl logs job/TEN_JOB` tiện với Job có một Pod đơn giản. Với nhiều Pod/attempt, cần chọn đúng Pod qua labels/owner references và đọc từng log; không giả định log một Pod đại diện toàn Job.

### 11.2. Metric nghiệp vụ quan trọng hơn số Job Complete

- `operation_attempts_total`: tổng số attempt theo kết quả và loại lỗi.
- `operations_completed_total`: số **business key duy nhất** đã commit.
- `duplicate_attempts_total`: số lần key đã được xử lý trước đó.
- `idempotency_conflicts_total`: số lần trùng key nhưng khác payload.
- `operation_age_seconds`: thời gian từ lúc kỳ cần xử lý đến lúc commit.
- Retry count, backoff, operation `RUNNING` quá lease và số lần fencing bị từ chối.
- Số lịch missed/late, tồn đọng outbox, inbox lỗi và thời gian reconciliation.

Không đưa nội dung payload nhạy cảm hoặc key chứa dữ liệu cá nhân vào metric labels vì dễ làm lộ dữ liệu và gây cardinality rất cao.

Job `Complete` nhưng metric business operation không tăng có thể là **duplicate được bỏ qua đúng cách** hoặc **lỗi không thực hiện nghiệp vụ**. Logs/tracing nên phân biệt `DONE`, `ALREADY_DONE`, `RETRYABLE_FAILED`, `PERMANENT_FAILED`.

### 11.3. Bảng xử lý nhanh

| Dấu hiệu | Giả thuyết | Kiểm tra tiếp |
|---|---|---|
| Job Failed sau nhiều Pod | Script lỗi, backoff cạn, Pod crash | `describe job/pod`, log từng attempt, phân loại lỗi. |
| Job chạm deadline | Deadlock, dependency chậm, infinite retry | Timeout từng bước, `activeDeadlineSeconds`, checkpoint/cancellation. |
| Job Complete nhưng ghi trùng hóa đơn | Key thay theo Pod hoặc không có uniqueness | Business key, transaction boundary, payload hash, external API logs. |
| Hai Job chạy dù CronJob `Forbid` | Manual Job, CronJob khác, thay đổi nguồn tạo | Owner references, lịch CI/CD, UID và tác nhân khởi chạy. |
| CronJob không chạy đúng lịch | `suspend`, quota, deadline, timezone, controller trễ | `describe cronjob`, Events, `lastScheduleTime` và lịch controller. |
| Job mới không thấy template vừa sửa | Job đã tạo trước khi cập nhật `jobTemplate` | So sánh spec của Job hiện tại với CronJob. |
| Pod Pending hoặc OOMKilled | Resource/taint/quota, batch quá lớn | Node, Pod events, requests/limits, memory profile. |
| API ngoài timeout, không rõ đã commit chưa | Phản hồi bị mất sau khi phía nhận xử lý | Đối soát bằng idempotency key, không sinh key mới ngay. |
| Operation `RUNNING` sau node failure | Lease/owner chưa được làm mới | Kiểm tra lease, fencing token, trạng thái DB trước khi claim lại. |
| Không còn Job cũ/log | TTL/history limit đã dọn | Hệ thống log/metrics tập trung, lưu business audit riêng. |

## 12. Checklist trước khi dùng trong production

- [ ] Mỗi attempt biết chính xác **business operation ID** và kỳ dữ liệu; retry giữ nguyên key.
- [ ] Kho dedup **bền vững, chia sẻ** và áp dụng unique constraint hoặc atomic compare-and-swap.
- [ ] Cùng key khác payload được phát hiện và xử lý như **conflict**, không âm thầm coi thành công.
- [ ] Dedup marker và hiệu ứng cùng DB được **commit nguyên tử**.
- [ ] Side effect ngoài DB có API idempotency, inbox/outbox hoặc quy trình reconciliation.
- [ ] Retry phân loại lỗi, có timeout, exponential backoff/jitter và ngân sách tổng.
- [ ] `restartPolicy`, `backoffLimit`, `activeDeadlineSeconds`, `parallelism`, `completions` được cấu hình có chủ đích.
- [ ] `concurrencyPolicy`, `startingDeadlineSeconds`, `suspend`, `timeZone` được hiểu đúng; không xem `Forbid` là distributed lock.
- [ ] Có chiến lược missed schedule, backfill, chạy trễ, DST và **business period**.
- [ ] Tác vụ xử lý shutdown/checkpoint nhưng vẫn an toàn nếu không có cleanup.
- [ ] RBAC, ServiceAccount, Secret, image digest, policy mạng, resource requests/limits đáp ứng nguyên tắc quyền tối thiểu.
- [ ] Có metric/alert về unique operations, duplicate, key conflicts, retry và backlog.
- [ ] Đã thử nghiệm hai Job cùng key, retry sau commit nhưng trước response, Pod replacement và lỗi API ngoài.
- [ ] Có runbook replay có chủ đích và đối soát dữ liệu khi kết quả không chắc chắn.

## 13. Câu hỏi tự kiểm tra

1. Vì sao `Job.status.succeeded: 1` không chứng minh logic nghiệp vụ chỉ chạy đúng một lần?
2. CronJob dùng `Forbid` nhưng người vận hành tạo hai Job thủ công từ mẫu. Vì sao chúng vẫn có thể cùng xử lý một kỳ báo cáo?
3. Pod UID, Job name và business operation key khác nhau ra sao? Khóa nào phù hợp để dedup qua retry?
4. Vì sao `SELECT` kiểm tra tồn tại rồi `INSERT` ở hai statement riêng vẫn có race condition?
5. Nếu dedup marker được commit trước business update, crash ở giữa dẫn tới lỗi gì?
6. Payment API timeout nhưng phía nhận có thể đã xử lý. Bạn retry thế nào để không thu tiền hai lần?
7. Vì sao transactional outbox có thể publish cùng event nhiều lần? Consumer cần gì?
8. `restartPolicy: OnFailure` và `Never` khác nhau thế nào về retry và vòng đời `emptyDir`?
9. `activeDeadlineSeconds` có thay timeout của từng HTTP request và database transaction không?
10. Vì sao dùng ngày **thực thi** để tạo business key có thể sai với Job chạy bù?
11. Indexed Job có bảo đảm mỗi completion index chạy một attempt duy nhất không?
12. Worker A hết lease nhưng vẫn có thể ghi dữ liệu, worker B đã claim mới. Vì sao cần fencing ở nơi ghi?
13. Job Complete nhưng `operations_completed_total` không tăng: bạn cần phân biệt những nguyên nhân nào?

**Ghi nhớ:** Kubernetes giúp **lập lịch, retry và quan sát** Job/CronJob; nó **không tự bảo đảm exactly-once business effect**. Thiết kế tác vụ chịu chạy lặp bắt đầu từ khóa nghiệp vụ ổn định, kho dữ liệu có uniqueness nguyên tử, transaction hoặc outbox/inbox/API idempotency; sau đó mới chọn retry, concurrency và deadline. Hãy xác minh kết quả **ở tầng nghiệp vụ**, không chỉ dựa trên Pod hoặc Job đã Complete.
