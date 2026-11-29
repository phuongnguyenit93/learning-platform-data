# Job cho tác vụ chạy đến hoàn tất và điều kiện xác định thành công

## Mục tiêu bài học

Không phải ứng dụng Kubernetes nào cũng cần chạy mãi. Một tác vụ nhập dữ liệu, dựng báo cáo, kiểm thử tự động hoặc xử lý một lô bản ghi có điểm kết thúc rõ ràng: **khởi chạy, xử lý, xác nhận kết quả rồi thoát**. Nếu dùng Deployment, tiến trình thoát có thể lại được khởi động bởi cơ chế duy trì dịch vụ. **Job** giải quyết nhu cầu khác: Kubernetes tạo và theo dõi các Pod thực hiện công việc cho tới khi đạt điều kiện hoàn tất, hoặc xác định Job thất bại.

Bài thuộc chương **Job và CronJob** của module điều phối Kubernetes, kết nối Pod, container lifecycle, scheduling, networking, lưu trữ, RBAC, autoscaling và vận hành theo trạng thái mong muốn.

Sau bài, bạn có thể:

- Phân biệt Job với Pod độc lập, Deployment và CronJob.
- Tách biệt **container exit code**, **Pod phase Succeeded/Failed** và **Job condition Complete/Failed**.
- Thiết kế `completions`, `parallelism`, `completionMode` để xác định số lần hoàn tất và mức song song.
- Hiểu `restartPolicy: Never`/`OnFailure`, `backoffLimit`, `activeDeadlineSeconds` và nguyên nhân retry.
- Đọc `status.active`, `succeeded`, `failed`, `conditions` và log những Pod thuộc Job.
- Phân biệt Job thường và **Indexed Job**, hiểu một số policy nâng cao và giới hạn kỹ thuật.
- Thiết kế tác vụ an toàn trước khả năng thực thi lặp bằng idempotency, checkpoint và xác nhận output.
- Thực hành trên một cluster kind riêng, kiểm tra thành công/thất bại và khắc phục lỗi.

**Tiền đề:** đã biết Pod, namespace, `kubectl`, YAML, container exit code. Các lệnh thay đổi chỉ dùng trên cluster/namespace lab thuộc quyền bạn; không chạy lại tác vụ dữ liệu production để thử chức năng Job.

## 1. Job giải quyết bài toán nào?

Giả sử hệ thống thương mại điện tử cần nhập file giao dịch:

1. Đọc và kiểm tra input.
2. Xử lý các bản ghi.
3. Ghi kết quả và xác nhận commit.
4. Thoát với mã phản ánh thành công hoặc lỗi.

Chương trình không cần giữ HTTP server chạy vô hạn sau khi hoàn tất. Job khai báo trạng thái mong muốn **có bao nhiêu lần xử lý thành công**; Job controller tạo Pod để đáp ứng yêu cầu, thử lại trong giới hạn và ghi nhận khi kết thúc.

| Bài toán | Workload thường phù hợp | Vì sao? |
|---|---|---|
| API phải luôn nhận request | Deployment | Duy trì replica đang chạy và Ready |
| Một lần nhập file dữ liệu | Job | Tác vụ hữu hạn và cần theo dõi kết quả |
| Xử lý 20 partition độc lập | Indexed Job hoặc Job với work queue | Chia công việc và theo dõi completions |
| Báo cáo chạy mỗi đêm | CronJob tạo Job | Lịch chạy và lần thực thi là hai trách nhiệm |
| Công cụ thu thập log trên mọi Node | DaemonSet | Phân bố theo Node |
| Script local đơn giản | Có thể không cần Job | Không phải mọi lệnh đều cần controller |

Một Pod độc lập có `restartPolicy: Never` cũng có thể kết thúc thành công, nhưng **không có Job controller** để tạo Pod thay thế khi cần retry hoặc để quản lý tổng số completions. CronJob thì quản lý **lịch**, tạo Job mới vào các thời điểm thích hợp; Job đã `Complete` không tự chạy lại ngày mai.

## 2. Kubernetes đối soát Job theo trạng thái mong muốn

Job được API server lưu; **Job controller** tạo Pod dựa vào `spec.template`. Scheduler lựa chọn Node, kubelet và runtime chạy container. Khi Pod hoàn tất, controller đánh giá còn cần Pod mới, retry hay đặt điều kiện terminal.

```mermaid
flowchart TD
    A["Job spec<br/>completions=3, parallelism=2"] --> B["Job controller tạo Pod"]
    B --> C["Scheduler gán Node"]
    C --> D["kubelet chạy container"]
    D --> E{"Pod có kết quả?"}
    E -->|Succeeded| F["Ghi nhận completion thành công"]
    E -->|Failed| G["Xem retry, deadline và policy"]
    G --> H{"Còn được thử?"}
    H -->|Có| B
    H -->|Không| I["Job Failed"]
    F --> J{"Đủ kết quả thành công?"}
    J -->|Chưa| B
    J -->|Đủ và Pod kết thúc| K["Job Complete"]
```

Đây là sơ đồ logic. Control plane và Node hoạt động **bất đồng bộ**; Pod có thể Pending vì thiếu tài nguyên, chờ image, volume hoặc policy, và các bộ đếm có thể cập nhật sau khi Pod đã đổi trạng thái.

## 3. Ba tầng “thành công” khác nhau

| Tầng | Dấu hiệu | Nghĩa | Kết luận toàn Job hoàn tất? |
|---|---|---|---|
| Process trong container | `exitCode: 0` | Tiến trình trả mã thành công theo quy ước | **Chưa đủ** |
| Pod | `status.phase: Succeeded` | Các container ứng dụng kết thúc thành công và không được restart | **Chưa chắc** |
| Job | `status.conditions` có `Complete=True` | Controller xác nhận điều kiện hoàn tất Job | **Có theo nghĩa Kubernetes** |

Ví dụ Job cần năm lần thành công: ba Pod đã `Succeeded` nhưng còn hai lần chưa hoàn tất. Khi đó **Job chưa Complete**.

### 3.1. Exit code 0 không tự chứng minh nghiệp vụ

Một script có thể bỏ qua lỗi ghi file rồi `exit 0`; Kubernetes vẫn coi process kết thúc thành công. Ứng dụng phải kiểm tra input, transaction commit, checksum hoặc dữ liệu đầu ra và **chỉ thoát 0 khi đáp ứng điều kiện nghiệp vụ**. Ngược lại, nếu input sai, trả non-zero để controller ghi nhận thất bại.

### 3.2. Job có nhiều container

Nếu Pod Job có một container xử lý chính và một sidecar **thông thường** chạy vô hạn, Pod có thể không bao giờ `Succeeded` dù container chính đã xong. Native sidecar containers (kiểu init với `restartPolicy: Always`) trên phiên bản Kubernetes hỗ trợ có semantics riêng, nhưng không nên đánh đồng với container phụ chạy vô hạn trong `spec.containers`.

### 3.3. Điều kiện Job trong status

Ví dụ **trích status**, không phải manifest dùng để tạo:

```yaml
status:
  active: 0
  succeeded: 3
  failed: 0
  conditions:
    - type: Complete
      status: "True"
```

Khi thất bại:

```yaml
status:
  conditions:
    - type: Failed
      status: "True"
      reason: BackoffLimitExceeded
```

Trong Kubernetes hiện đại, điều kiện `Complete`/`Failed` có thể được ghi **sau khi các Pod liên quan đã kết thúc**. Các điều kiện trung gian như `SuccessCriteriaMet` và `FailureTarget` có thể xuất hiện trước. Đừng kết luận từ một con số `succeeded` trong khi còn Pod đang kết thúc.

**Cột `STATUS` của `kubectl get pods` không đồng nghĩa `status.phase`.** Các chuỗi như `Completed` hoặc `CrashLoopBackOff` là cách hiển thị tình trạng tiện lợi; khi điều tra hãy đọc `state`, `lastState`, `reason`, `exitCode` và Events.

## 4. Manifest Job tối thiểu

Ví dụ một Job in báo cáo rồi thoát:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: hello-job
  namespace: batch-lab
  labels:
    app.kubernetes.io/name: hello-job
    example.com/purpose: learning
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  template:
    metadata:
      labels:
        app.kubernetes.io/name: hello-job
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Starting"
              sleep 2
              echo "Completed successfully"
              exit 0
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
```

Giải thích:

| Trường | Ý nghĩa |
|---|---|
| `batch/v1` và `kind: Job` | Định nghĩa bộ điều khiển Job |
| `metadata.name` | Tên Job, khác tên Pod do Job tạo |
| `completions: 1` | Yêu cầu một lần thành công |
| `parallelism: 1` | Nhắm tới tối đa một Pod active |
| `backoffLimit: 2` | Giới hạn lỗi/retry theo cơ chế controller |
| `template` | Mẫu tạo Pod |
| `restartPolicy: Never` | Kết thúc container không restart ngay trong Pod; Job có thể tạo Pod thay thế |
| `automountServiceAccountToken: false` | Không mount token API vì script không cần gọi Kubernetes API |
| `requests/limits` | Hỗ trợ scheduling và giới hạn tài nguyên |

Job template thông thường cho phép `restartPolicy: Never` hoặc `OnFailure`, **không phải `Always`**. Với một script batch, process chính phải thoát khi xong; giữ vòng lặp vô hạn sẽ khiến Job khó Complete.

## 5. completions khác parallelism

**`completions`** trả lời “cần bao nhiêu lần thành công?”. **`parallelism`** trả lời “có bao nhiêu Pod được chạy song song theo mục tiêu controller?”.

| Cấu hình | Kỳ vọng |
|---|---|
| `completions: 1`, `parallelism: 1` | Một lần thành công |
| `completions: 4`, `parallelism: 1` | Bốn lần thành công tuần tự |
| `completions: 4`, `parallelism: 2` | Bốn lần thành công; khoảng hai Pod active đồng thời |
| `completions: 10`, `parallelism: 3` | Mười lần hoàn tất, song song theo giới hạn ba Pod |
| `parallelism: 0` | Tạm ngăn tạo Pod active theo mục tiêu song song |

Pod có thể đang chấm dứt, controller đối soát bất đồng bộ hoặc tạo Pod thay thế, nên có trường hợp số Pod tạm vượt mục tiêu. **Parallelism không phải distributed lock** bảo đảm giới hạn cứng mọi giao dịch bên ngoài; nếu API cần concurrency tuyệt đối, dùng semaphore/rate limiting ở ứng dụng.

Ví dụ bốn completions, song song hai:

```text
T0: Pod A Running;   Pod B Running
T1: Pod A Succeeded; Pod B Running; Pod C Running
T2: Pod B Succeeded; Pod C Running; Pod D Running
T3: Pod C Succeeded; Pod D Succeeded
Job: succeeded=4, active=0, Complete=True
```

Nếu một Pod Failed, Job vẫn thiếu kết quả thành công và có thể cần Pod khác. **Không phải tổng số Pod được tạo luôn bằng completions.**

### 5.1. Không khai báo completions

Job đơn giản không khai báo `completions` thường cần một lần thành công. Nhưng khi `parallelism > 1` và `completions` để trống, mô hình Job có semantics kiểu work queue: có thể chạy nhiều Pod, khi một Pod thành công thì không tiếp tục tạo thêm, còn các Pod đang active phải được xử lý theo quy tắc.

Đừng coi đó là cách tự chia N file. Nếu muốn N lần kết thúc thành công, khai báo `completions: N`. Nếu muốn N partition **có chỉ số riêng**, dùng Indexed Job.

### 5.2. NonIndexed không tự phân chia dữ liệu

Nếu mọi Pod chạy `process-all-records`, đặt `completions: 4` có thể làm lặp lại cùng công việc bốn lần. Cần work queue/lease hoặc cơ chế chia input để mỗi lần chạy nhận công việc thích hợp.

## 6. Indexed Job: mỗi completion có chỉ số riêng

Khi dữ liệu có năm partition đánh số 0 đến 4, một **Indexed Job** có thể gắn một completion index vào mỗi đơn vị công việc:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: shard-job
  namespace: batch-lab
spec:
  completionMode: Indexed
  completions: 5
  parallelism: 3
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "partition=$JOB_COMPLETION_INDEX"
              sleep 2
              exit 0
```

Kubernetes cung cấp biến môi trường `JOB_COMPLETION_INDEX` trong Pod của Indexed Job. Ứng dụng dùng index để đọc partition tương ứng; việc phân vùng dữ liệu **vẫn do ứng dụng thiết kế**.

Với `completions: 5`, các index `0, 1, 2, 3, 4` cần được ghi nhận thành công theo quy tắc. Thứ tự chạy/hoàn thành không bắt buộc là 0 trước 1.

### 6.1. Trạng thái index

Một status có thể chứa:

```yaml
status:
  succeeded: 4
  completedIndexes: "0,1,3-4"
```

Đây là **trích minh họa** trước khi index 2 hoàn tất. Job chưa đạt điều kiện thành công mặc định vì index 2 còn thiếu. Khi cần quan sát, bạn có thể xem `status.completedIndexes` và nhãn/annotation index mà controller gắn cho Pod, ví dụ `batch.kubernetes.io/job-completion-index` trên phiên bản hỗ trợ.

### 6.2. Index ổn định không bảo đảm exactly-once

Controller có thể tạo lại Pod cho index 2 sau lỗi. Trong những tình huống bất đồng bộ, thậm chí có thể từng có hơn một Pod cùng index đang thực hiện công việc trước khi controller hội tụ.

Nếu Pod A đã ghi 80% `partition-2.csv` rồi mất kết nối, Pod B của index 2 có thể được tạo lại. Phải dùng **idempotency key**, transaction, checkpoint và cơ chế publish output an toàn; không coi việc có một index là distributed lock chống trùng.

## 7. restartPolicy, backoffLimit và các lần thử

### 7.1. Thử lại container hay tạo Pod mới?

| restartPolicy | Khi container exit non-zero | Quan sát điển hình |
|---|---|---|
| `Never` | Container không restart trong Pod; Job controller có thể tạo Pod khác khi còn retry | Nhiều Pod với UID riêng; Pod lỗi giữ phase Failed |
| `OnFailure` | Kubelet có thể restart container trong cùng Pod | `restartCount` tăng, `lastState.terminated` có thông tin lần lỗi |
| `Always` | Không hợp lệ cho Pod template Job thông thường | Không phù hợp batch hữu hạn |

Với debug, `Never` thường dễ theo dõi vì mỗi lần chạy là một Pod có exit code và log riêng. Với `OnFailure`, nên đọc cả log lần container trước qua `kubectl logs --previous` khi còn dữ liệu.

### 7.2. Giới hạn backoff

`spec.backoffLimit` quy định mức giới hạn thất bại/retry theo cơ chế Job. Job thông thường có giá trị mặc định phổ biến là **6** nếu không khai báo chính sách đặc biệt.

```yaml
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
```

Khi giới hạn bị vượt theo cách controller đếm, Job có thể có điều kiện `Failed=True` và `reason: BackoffLimitExceeded`. **Không diễn giải `backoffLimit: 2` thành bảo đảm tuyệt đối chỉ có đúng ba process từng chạy**: status Pod, restart, thay thế bất đồng bộ và các policy theo index có thể ảnh hưởng số lần chạy.

### 7.3. Backoff của Job khác retry trong ứng dụng

Một Job gọi API 10.000 lần có thể gặp lỗi ở request thứ 7.000:

- **Retry tầng ứng dụng:** thử lại riêng request lỗi, với backoff/rate limit.
- **Retry Job:** có thể khởi chạy lại toàn bộ chương trình ở Pod khác.

Nếu thiếu checkpoint/idempotency, retry Pod có nguy cơ thực hiện lại 6.999 request đã thành công.

### 7.4. Pending và ImagePullBackOff không nhất thiết là lỗi code

Pod có thể chưa chạy vì scheduler không tìm được Node, quota, PVC chưa Bound, image sai, registry không truy cập được hoặc admission policy. Những lỗi đó cần xử lý ở scheduling/storage/registry, không phải chỉ tăng `backoffLimit`.

## 8. activeDeadlineSeconds và timeout

Job có thể đặt một ngân sách thời gian:

```yaml
spec:
  activeDeadlineSeconds: 600
```

Khi vượt deadline hoạt động, controller có thể kết thúc Job với `Failed=True` và lý do `DeadlineExceeded`; các Pod liên quan được yêu cầu dừng theo cơ chế vòng đời tương ứng.

| Tham số | Giới hạn |
|---|---|
| `backoffLimit` | Lần lỗi/retry theo cơ chế Job |
| `activeDeadlineSeconds` | Tổng thời gian hoạt động của **Job** |
| `terminationGracePeriodSeconds` | Khoảng ân hạn khi Pod/container cần dừng |
| Timeout giao dịch/HTTP trong ứng dụng | Thời gian của một thao tác nghiệp vụ |
| `kubectl wait --timeout=120s` | Chỉ **thời gian client chờ**, không phải deadline của Job |

Nếu deadline đến trước khi hết retry, Job vẫn có thể bị dừng. Khi Job bị suspend/resume, việc tính active deadline có semantics đặc biệt, nên không tự lấy wall-clock elapsed time làm bằng chứng duy nhất.

### 8.1. Tín hiệu kết thúc không xóa side effect

Với Linux container, kubelet/runtime có thể gửi SIGTERM để tiến trình xử lý graceful shutdown trước khi buộc dừng. Job cần lưu checkpoint hoặc hoàn tác phần việc dang dở phù hợp. Nhưng Pod chết **không đồng nghĩa một request đã gửi sang hệ thống ngoài sẽ được hủy**; API thanh toán có thể vẫn commit sau khi Pod mất kết nối.

## 9. Policy nâng cao cho lỗi và thành công

### 9.1. podFailurePolicy: phân biệt lỗi retryable và lỗi dừng ngay

Không phải lỗi nào cũng nên thử lại. Ví dụ lỗi “server tạm không truy cập được” có thể retry, còn lỗi “schema input không hợp lệ” nên dừng sớm.

Kubernetes hỗ trợ `podFailurePolicy` trong các phiên bản/API phù hợp, cho phép chọn hành động theo exit code hoặc Pod condition. Ví dụ:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: validate-input
  namespace: batch-lab
spec:
  backoffLimit: 4
  podFailurePolicy:
    rules:
      - action: FailJob
        onExitCodes:
          containerName: task
          operator: In
          values: [42]
      - action: Count
        onExitCodes:
          containerName: task
          operator: NotIn
          values: [0, 42]
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args: ["echo 'invalid input' >&2; exit 42"]
```

Ở ví dụ này, exit `42` biểu thị lỗi input không retryable theo **quy ước do tác giả định nghĩa**, vì vậy rule `FailJob` có thể đưa Job tới điều kiện Failed; các mã thất bại khác được đếm theo backoff. Chính sách cần `restartPolicy` tương thích (thông thường `Never`). Không dùng `42` như một mã lỗi Kubernetes chính thức.

**Lưu ý:** các trường nâng cao phụ thuộc khả năng API server của phiên bản cluster. Kiểm tra schema, validation và quy trình review trước khi dùng trên production.

### 9.2. backoffLimitPerIndex và maxFailedIndexes

Với Indexed Job, bạn có thể muốn index 3 được retry tối đa một lần, trong khi index 1 đã hoàn tất vẫn giữ kết quả. Trên phiên bản hỗ trợ, có các trường:

```yaml
spec:
  completionMode: Indexed
  completions: 5
  parallelism: 2
  backoffLimitPerIndex: 1
  maxFailedIndexes: 1
```

Đây là **trích cấu hình minh họa**, chưa phải manifest đầy đủ. Controller có thể ghi những index thất bại vào `status.failedIndexes`, và đánh giá điều kiện thất bại của Job theo giới hạn đã khai báo. Khi dùng retry per-index, giá trị mặc định và quan hệ với `backoffLimit` toàn Job có thể khác Job thông thường; cần đối chiếu tài liệu/schema của cluster đích.

### 9.3. successPolicy trên Indexed Job

Một số workload chỉ cần một tập index hoặc số index tối thiểu thành công, ví dụ tổng hợp dữ liệu đủ quorum. Trên Kubernetes hiện đại có hỗ trợ phù hợp, `successPolicy` cho Indexed Job cho phép diễn đạt điều kiện thành công nâng cao.

**Không dùng successPolicy để coi dữ liệu thiếu là hợp lệ** nếu bài toán thực tế đòi đủ mọi partition. Với người mới, nên hiểu quy tắc cơ bản trước: NonIndexed cần đủ completions, Indexed Job thường cần đủ các index theo cấu hình, rồi controller ghi điều kiện terminal.

## 10. Vì sao Job không đảm bảo side effect đúng một lần?

Một Job `completions: 1` chỉ đặt mục tiêu **một lần được ghi nhận hoàn tất**, không phải lời hứa rằng command sẽ không bao giờ chạy lần thứ hai.

Trên hệ thống phân tán:

- Pod A có thể đã ghi dữ liệu xong nhưng Node mất kết nối trước khi status Succeeded được ghi nhận.
- Controller có thể tạo Pod B thử lại.
- Một người có thể tạo Job mới với cùng input sau khi tưởng Job cũ thất bại.
- Ứng dụng có thể nhận retry tại tầng queue hoặc HTTP.

```text
Pod A:
  gửi yêu cầu tạo hóa đơn #123
  hệ thống ngoài đã ghi hóa đơn
  Node mất kết nối trước khi Job biết success

Job controller:
  chưa có bằng chứng hoàn tất
  có thể cho chạy lại

Pod B:
  gửi lại tạo hóa đơn #123
  nếu không idempotent -> tạo hóa đơn trùng
```

Vì vậy phải coi **at-least-once execution** và duplicate side effects là nguy cơ cần phòng vệ ngay cả khi Job yêu cầu một completion.

### 10.1. Idempotency key

Thiết kế định danh nghiệp vụ ổn định, ví dụ:

```text
business_task_id = report-2026-11-29
job_run_id       = report-2026-11-29-v1
completion_index = 3
idempotency_key  = report-2026-11-29-v1:3
```

Đây là ví dụ chuỗi. Khóa theo **run + đơn vị công việc**, không dùng Pod name làm khóa nghiệp vụ vì Pod mới có tên/UID khác trong retry.

### 10.2. Thiết kế idempotent theo loại thao tác

| Thao tác | Rủi ro nếu retry | Bảo vệ |
|---|---|---|
| Insert không có unique key | Bản ghi trùng | Unique constraint + upsert/transaction |
| Gửi email | Nhiều email giống nhau | Bảng trạng thái gửi + idempotency key |
| Tạo giao dịch thanh toán | Thanh toán hai lần | Idempotency key do API thanh toán hỗ trợ |
| Xử lý CSV | Output trùng/ghi nửa chừng | Checkpoint, ghi tạm và publish atomically |
| Đưa message vào queue | Message trùng | Deduplication và xử lý consumer idempotent |
| Xóa dữ liệu | Có thể xóa sai phiên bản/phạm vi | Điều kiện xóa chặt chẽ, audit, backup |

Không có một flag `kubectl` nào tự đảm bảo exactly-once với database hoặc API bên ngoài. Giới hạn retry của Job chỉ giảm một số trường hợp lặp, không giải quyết rủi ro mất kết nối sau commit.

### 10.3. Checkpoint và xác nhận output

Một cách thiết kế an toàn cho tác vụ dài:

1. Chia dữ liệu thành các đơn vị có thể retry.
2. Trước khi xử lý, kiểm tra đơn vị đó đã commit chưa.
3. Ghi vào vùng tạm/transaction với khóa ổn định.
4. Xác nhận commit và kiểm tra tính đúng đắn.
5. Ghi checkpoint rồi trả exit 0 cho đơn vị hoàn tất.
6. Khi retry, tiếp tục từ checkpoint thay vì thực hiện lại tác động đã commit.

Điều kiện thành công nghiệp vụ phải nằm trong chương trình và hệ lưu trữ, không chỉ trong `Job.status.conditions`.

## 11. Vòng đời sau hoàn tất: TTL, cleanup và suspend

### 11.1. Job Complete thường vẫn được giữ lại

Job đã `Complete` thường tiếp tục tồn tại cùng các Pod terminal để kỹ sư đọc status/log. Điều này hữu ích cho debug nhưng nếu hàng nghìn Job được tạo theo lịch, số object có thể tăng mạnh.

### 11.2. ttlSecondsAfterFinished

```yaml
spec:
  ttlSecondsAfterFinished: 3600
```

Khi cluster có TTL-after-finished controller phù hợp, Job đủ điều kiện được dọn sau **3.600 giây kể từ khi kết thúc**. Pod do Job sở hữu thường bị dọn theo cơ chế garbage collection.

**TTL không xóa database records, output trong object storage, PVC độc lập hoặc tin nhắn đã gửi.** TTL quá ngắn có thể làm mất cơ hội đọc log/status; đối với Job quan trọng cần thu thập log, metric và audit trước khi dọn.

TTL bằng `0` có thể khiến Job được dọn rất sớm ngay sau terminal. Không dùng mặc định cho bài lab hoặc quy trình cần tra cứu sự cố.

### 11.3. Suspend

Job có thể được tạm dừng với:

```yaml
spec:
  suspend: true
```

Suspend **không phải** Complete hay Failed. Khi Job bị suspend, các Pod hoạt động có thể bị chấm dứt và resume có thể làm controller tiếp tục tạo Pod theo quy tắc. Với công việc có side effects, cần tính đến checkpoint và retry; không coi suspend là nút “tạm ngừng process mà vẫn giữ nguyên mọi trạng thái”.

### 11.4. Xóa Job và tạo lại

Job đã Complete không tự chạy lại khi bạn apply manifest cùng tên mà không đổi spec. Pod template có nhiều trường bất biến, nên cập nhật image/command của một Job đã tạo có thể bị từ chối.

Nếu muốn chạy lại, cần **Job mới có run ID/tên thích hợp** và quy trình kiểm tra input/output trước đó. Xóa Job thường kéo theo xử lý xóa các Pod phụ thuộc, nhưng không tự xóa dữ liệu ngoài Kubernetes.

## 12. Quan sát bằng kubectl đúng tầng

### 12.1. Xem Job và điều kiện terminal

```bash
# Luôn bổ sung --context đúng đích trong môi trường nhiều cluster
kubectl -n batch-lab get jobs
kubectl -n batch-lab describe job hello-job
kubectl -n batch-lab get job hello-job -o yaml
```

Khi đọc, đối chiếu `spec.completions`, `parallelism`, `backoffLimit`, `activeDeadlineSeconds` và status:

| Trường | Cách hiểu |
|---|---|
| `status.active` | Số Pod đang active được controller ghi nhận |
| `status.succeeded` | Số Pod hoàn thành thành công |
| `status.failed` | Số Pod đã thất bại được ghi nhận |
| `status.startTime` | Mốc Job bắt đầu theo status |
| `status.completionTime` | Thời điểm completion khi Job thành công |
| `status.conditions` | Các condition như `Complete`/`Failed` |
| `status.completedIndexes` | Tập index hoàn tất cho Indexed Job |
| `status.failedIndexes` | Index không thể hoàn tất theo chính sách per-index |

### 12.2. Tìm mọi Pod thuộc Job

Job controller thường gắn label `batch.kubernetes.io/job-name` lên Pod:

```bash
kubectl -n batch-lab get pods \
  -l batch.kubernetes.io/job-name=hello-job -o wide

kubectl -n batch-lab get pods \
  -l batch.kubernetes.io/job-name=hello-job --show-labels
```

Khi cần xác minh quan hệ sở hữu chính xác, đối chiếu `metadata.ownerReferences` với UID Job, vì label có thể bị chỉnh bởi chủ thể có quyền. Một số cluster cũ còn có label `job-name` legacy.

### 12.3. Xem log

Với Job một Pod, có thể thử:

```bash
kubectl -n batch-lab logs job/hello-job
```

Với Job có nhiều Pod, **không giả định `logs job/<name>` tổng hợp đủ mọi lần thử**. Liệt kê Pod rồi đọc từng Pod:

```bash
kubectl -n batch-lab get pods \
  -l batch.kubernetes.io/job-name=hello-job -o name

# Thay pod-name bằng tên Pod thật
kubectl -n batch-lab logs pod/<pod-name> -c task --tail=100
```

Nếu container được restart theo `OnFailure`, có thể dùng `--previous` để xem log lần trước nếu còn dữ liệu. Với Job có `restartPolicy: Never`, mỗi Pod thất bại có log của lần chạy riêng. Khi Pod bị xóa/garbage collected, log cục bộ có thể không còn; workload quan trọng cần logging tập trung.

### 12.4. Đọc mã thoát của Pod

```bash
kubectl -n batch-lab get pod <pod-name> \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.restartCount}{"\t"}{.state.terminated.reason}{"\t"}{.state.terminated.exitCode}{"\n"}{end}'

kubectl -n batch-lab describe pod <pod-name>
```

Với container đã restart, `lastState.terminated` có thể chứa thông tin lần lỗi trước. Mã `137` không tự chứng minh OOM; kiểm tra thêm `reason: OOMKilled`, Node pressure và metric memory.

### 12.5. Chờ điều kiện Complete/Failed

```bash
kubectl -n batch-lab \
  wait --for=condition=complete job/hello-job --timeout=120s

# Dùng khi biết đây là Job cố tình thất bại trong lab:
kubectl -n batch-lab \
  wait --for=condition=failed job/retry-fail --timeout=180s
```

**Timeout của kubectl wait chỉ là timeout của client**; nó không tự đặt `activeDeadlineSeconds` và không làm Job Failed. Nếu wait thất bại, đọc `get/describe job` và các Pod để biết công việc còn Running, đã Failed hay có vấn đề kết nối.

## 13. Thực hành trên kind: bốn trường hợp Job

Lab này thực hiện **bốn Job độc lập**, không tạo dữ liệu ngoài cluster:

1. `basic-once`: một Pod thành công.
2. `retry-fail`: tiến trình cố tình exit non-zero để quan sát retry/backoff.
3. `count-four`: bốn completions, hai Pod song song.
4. `indexed-five`: năm partition theo completion index.

Tất cả dùng BusyBox, không cần Secret, PVC hay quyền gọi Kubernetes API từ container.

### 13.1. Điều kiện lab và xác minh đích

Cần `kubectl`, `kind`, container engine phù hợp, Node có đủ CPU/RAM và khả năng kéo image `busybox:1.36`. Chỉ tạo/xóa cluster local của chính bạn. Nếu đang có cluster lab riêng, thay toàn bộ context/namespace trong ví dụ tương ứng.

```bash
# Lệnh đọc trạng thái công cụ
kubectl version --client
kind version
kind get clusters

# Chỉ tạo khi tên này chưa được người khác dùng
kind create cluster --name job-lab

kubectl config get-contexts
kubectl --context kind-job-lab cluster-info
kubectl --context kind-job-lab get nodes -o wide
```

Trước khi tạo namespace:

```bash
kubectl --context kind-job-lab get namespace batch-lab
```

Nếu trả `NotFound` đúng như kỳ vọng, và cluster thuộc quyền bạn:

```bash
kubectl --context kind-job-lab create namespace batch-lab
```

Nếu namespace đã có tài nguyên của người khác, **dừng lại**, chọn tên namespace riêng và đổi tất cả manifest/lệnh. Không ghi đè Job đang chạy để “chạy được lab”.

### 13.2. File `basic-job.yaml`: thành công một lần

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: basic-once
  namespace: batch-lab
  labels:
    app.kubernetes.io/name: batch-training
    example.com/case: success
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 1
  activeDeadlineSeconds: 180
  template:
    metadata:
      labels:
        app.kubernetes.io/name: batch-training
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "[basic-once] started"
              sleep 2
              echo "[basic-once] completed successfully"
              exit 0
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
```

Khi cluster hoạt động bình thường và có image, Job sẽ có một Pod `Succeeded`, `status.succeeded=1` và condition `Complete=True`.

### 13.3. File `retry-job.yaml`: cố tình lỗi và retry

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: retry-fail
  namespace: batch-lab
  labels:
    app.kubernetes.io/name: batch-training
    example.com/case: retry
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 1
  activeDeadlineSeconds: 180
  template:
    metadata:
      labels:
        app.kubernetes.io/name: batch-training
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "[retry-fail] simulated invalid input" >&2
              exit 23
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
```

Mã `23` chỉ là mã lỗi do script minh họa chọn, không phải một mã lỗi Kubernetes. Với `restartPolicy: Never`, các lần thử thất bại có thể xuất hiện thành nhiều Pod `Failed`. Job thường đạt `Failed=True` do `BackoffLimitExceeded` khi hết retry; nếu cluster quá chậm và vượt thời hạn thì có thể là `DeadlineExceeded`.

### 13.4. File `count-job.yaml`: bốn lần thành công, song song hai

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: count-four
  namespace: batch-lab
  labels:
    app.kubernetes.io/name: batch-training
    example.com/case: parallel
spec:
  completions: 4
  parallelism: 2
  backoffLimit: 2
  activeDeadlineSeconds: 180
  template:
    metadata:
      labels:
        app.kubernetes.io/name: batch-training
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "[count-four] pod started"
              hostname
              sleep 4
              echo "[count-four] pod succeeded"
              exit 0
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
```

Kết quả: tổng cộng bốn lần Pod thành công; controller nhắm tới hai Pod hoạt động đồng thời. Lệnh `hostname` giúp phân biệt lần chạy, nhưng **không phải partition ID** được Kubernetes gán cho NonIndexed Job.

### 13.5. File `indexed-job.yaml`: năm partition

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: indexed-five
  namespace: batch-lab
  labels:
    app.kubernetes.io/name: batch-training
    example.com/case: indexed
spec:
  completionMode: Indexed
  completions: 5
  parallelism: 2
  backoffLimit: 2
  activeDeadlineSeconds: 180
  template:
    metadata:
      labels:
        app.kubernetes.io/name: batch-training
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "[indexed-five] index=$JOB_COMPLETION_INDEX"
              hostname
              sleep 3
              echo "[indexed-five] completed index=$JOB_COMPLETION_INDEX"
              exit 0
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
```

Các Pod có chỉ số 0–4; thứ tự chạy không nhất thiết bằng thứ tự hoàn thành. Mỗi index chỉ được dùng để **chọn một partition trong ứng dụng thật**; lab đơn giản chỉ in index.

### 13.6. Preflight: dry-run và diff

Sau khi lưu đủ bốn file YAML:

```bash
kubectl --context kind-job-lab -n batch-lab \
  apply --dry-run=server -f basic-job.yaml -o yaml

kubectl --context kind-job-lab -n batch-lab \
  apply --dry-run=server -f retry-job.yaml -o yaml

kubectl --context kind-job-lab -n batch-lab \
  apply --dry-run=server -f count-job.yaml -o yaml

kubectl --context kind-job-lab -n batch-lab \
  apply --dry-run=server -f indexed-job.yaml -o yaml

kubectl --context kind-job-lab -n batch-lab diff -f basic-job.yaml
```

Với `kubectl diff`, exit code **1** thường nghĩa là có khác biệt, không nhất thiết là lỗi; mã lớn hơn 1 thường là lỗi. Nếu server-side dry-run báo `Forbidden`, schema sai hoặc Namespace không tồn tại, **dừng và xử lý**; không bỏ `--context` rồi chạy lại trên cluster mặc định.

### 13.7. Apply và quan sát

Chỉ khi bạn đã xác nhận cluster/namespace và manifest:

```bash
kubectl --context kind-job-lab -n batch-lab apply -f basic-job.yaml
kubectl --context kind-job-lab -n batch-lab apply -f retry-job.yaml
kubectl --context kind-job-lab -n batch-lab apply -f count-job.yaml
kubectl --context kind-job-lab -n batch-lab apply -f indexed-job.yaml

kubectl --context kind-job-lab -n batch-lab get jobs -w
```

Dừng `-w` bằng `Ctrl+C` sau khi quan sát. Ở terminal khác:

```bash
kubectl --context kind-job-lab -n batch-lab \
  get pods -l app.kubernetes.io/name=batch-training -o wide

kubectl --context kind-job-lab -n batch-lab describe job basic-once
kubectl --context kind-job-lab -n batch-lab describe job retry-fail
kubectl --context kind-job-lab -n batch-lab get job indexed-five -o yaml
```

Kết quả kỳ vọng khi môi trường hoạt động bình thường:

| Job | Completion mong muốn | Condition cuối |
|---|---:|---|
| `basic-once` | 1 | `Complete=True` |
| `retry-fail` | 1 nhưng script luôn lỗi | `Failed=True` |
| `count-four` | 4 | `Complete=True` |
| `indexed-five` | 5 index | `Complete=True` |

Nếu image pull lỗi hoặc Pod Pending quá lâu, deadline 180 giây có thể khiến Job thất bại; đó là lỗi thực tế cần chẩn đoán chứ không phải dấu hiệu cơ chế Job luôn hoạt động sai.

### 13.8. Chờ Job Complete hoặc Failed

```bash
kubectl --context kind-job-lab -n batch-lab \
  wait --for=condition=complete job/basic-once --timeout=180s

kubectl --context kind-job-lab -n batch-lab \
  wait --for=condition=complete job/count-four --timeout=180s

kubectl --context kind-job-lab -n batch-lab \
  wait --for=condition=complete job/indexed-five --timeout=180s

# Job cố ý lỗi:
kubectl --context kind-job-lab -n batch-lab \
  wait --for=condition=failed job/retry-fail --timeout=180s
```

Đọc bộ đếm:

```bash
kubectl --context kind-job-lab -n batch-lab get job count-four \
  -o jsonpath='{.status.active}{" active, "}{.status.succeeded}{" succeeded, "}{.status.failed}{" failed\n"}'

kubectl --context kind-job-lab -n batch-lab get job indexed-five \
  -o jsonpath='{.status.completedIndexes}{"\n"}'
```

Với Job `count-four` đã hoàn tất, `succeeded` thường đạt 4. Với Indexed Job, `completedIndexes` cho biết các index đã thành công. Đừng chỉ nhìn một Pod `Succeeded` rồi kết luận cả Job hoàn tất.

### 13.9. Đọc mọi lần thử thất bại

```bash
kubectl --context kind-job-lab -n batch-lab \
  get pods -l batch.kubernetes.io/job-name=retry-fail -o wide

kubectl --context kind-job-lab -n batch-lab \
  get pods -l batch.kubernetes.io/job-name=retry-fail -o name
```

Với từng tên Pod thực nhận từ kết quả, chạy:

```bash
kubectl --context kind-job-lab -n batch-lab \
  logs pod/<pod-name> -c task

kubectl --context kind-job-lab -n batch-lab \
  get pod <pod-name> \
  -o jsonpath='{.status.phase}{"\n"}{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
```

Kỳ vọng Pod lỗi có exit code `23`. Điều này chứng minh có các lần chạy thất bại do **chương trình tự thoát** chứ không phải do liveness probe hoặc Node memory pressure.

Với Job Indexed:

```bash
kubectl --context kind-job-lab -n batch-lab \
  get pods -l batch.kubernetes.io/job-name=indexed-five --show-labels

kubectl --context kind-job-lab -n batch-lab \
  get job indexed-five \
  -o jsonpath='{.status.completedIndexes}{"\n"}'
```

Hãy xem log của từng Pod và đối chiếu chỉ số in ra. Thứ tự log thu thập không cần trùng thứ tự index.

### 13.10. Dọn dẹp an toàn

Chỉ dọn khi cluster `job-lab`, namespace và cả bốn Job đều do bạn tạo riêng cho bài:

```bash
kubectl --context kind-job-lab cluster-info
kubectl --context kind-job-lab -n batch-lab \
  get jobs,pods -l app.kubernetes.io/name=batch-training

kubectl --context kind-job-lab -n batch-lab delete -f basic-job.yaml
kubectl --context kind-job-lab -n batch-lab delete -f retry-job.yaml
kubectl --context kind-job-lab -n batch-lab delete -f count-job.yaml
kubectl --context kind-job-lab -n batch-lab delete -f indexed-job.yaml

# Chỉ xóa namespace nếu không còn tài nguyên người khác
kubectl --context kind-job-lab delete namespace batch-lab

# Chỉ xóa cluster local nếu chắc chắn không còn workload/dữ liệu cần giữ
kind delete cluster --name job-lab
```

Xóa Job có thể dẫn đến xóa các Pod nó sở hữu theo garbage collection, nhưng **không tự xóa** output trong database, object storage, PVC độc lập hoặc message đã gửi. Trên production, cần đối chiếu retention/backup và quyền sở hữu trước khi xóa.

## 14. Chẩn đoán khi Job không Complete

### 14.1. Quy trình tìm nguyên nhân theo từng tầng

```mermaid
flowchart TD
    A["Job chưa Complete"] --> B["Xác minh context/namespace,<br/>spec.completions, conditions"]
    B --> C{"Có Pod do Job tạo?"}
    C -->|Không| D["Job Events, suspend,<br/>quota, admission, policy"]
    C -->|Có| E{"Pod trạng thái gì?"}
    E -->|Pending/Waiting| F["Scheduling, image, PVC,<br/>Secret, Node, network"]
    E -->|Running lâu| G["Process chưa kết thúc,<br/>I/O, timeout, sidecar"]
    E -->|Failed| H["Exit code/reason,<br/>logs và retry/backoff"]
    E -->|Succeeded| I["Đủ completions/index?<br/>Pod khác còn active?"]
    D --> J["Sửa nguyên nhân, kiểm tra lại"]
    F --> J
    G --> J
    H --> J
    I --> J
```

Không nên restart kubelet, xóa Pod hoặc tăng giới hạn tài nguyên chỉ vì nhìn thấy cột `COMPLETIONS` chưa đạt. Có thể workload đang đúng tiến độ hoặc đang đợi dependency.

### 14.2. Bảng triệu chứng

| Triệu chứng | Khả năng cần xem | Bước kiểm tra |
|---|---|---|
| Job 0/1 và không có Pod | `suspend`, quota, admission, controller không tạo được Pod | `describe job`, Events |
| Pod Pending | Node thiếu CPU/RAM, affinity/taint, PVC Pending | `describe pod`, Node/PVC |
| `ImagePullBackOff` | Image sai, registry/DNS, credential pull | Pod Events và image |
| Pod Running mãi | Code không thoát, I/O kẹt, sidecar vòng lặp | Log, command/args, process/PID 1 |
| `CrashLoopBackOff` | `OnFailure` restart container lỗi | `lastState.terminated`, `logs --previous` |
| Job Failed/BackoffLimitExceeded | Nhiều lần thử thất bại | Pod Failed, exit code, log |
| Job Failed/DeadlineExceeded | Job vượt ngân sách thời gian | activeDeadline, Events, bottleneck |
| Một Pod Succeeded nhưng Job chưa Complete | Chưa đủ số completions/index hoặc còn Pod đang kết thúc | status counters và conditions |
| Indexed Job `succeeded=4` trên 5 index | Thiếu index hoặc Job chưa terminal | `completedIndexes`, Pod theo index |
| Job Complete nhưng output sai | Script trả 0 sai hoặc ghi trùng dữ liệu | Validate output, transaction, idempotency |
| kubectl wait timeout | Client hết thời gian chờ | `get job`, `describe job` |
| Apply Job Complete lại không chạy | Tên resource/Job vẫn như cũ | Tạo Job mới với run ID có chủ đích |
| Job biến mất | TTL, CronJob history hoặc cleanup thủ công | Audit, TTL, logging |
| Hai Pod cùng ghi một shard | Retry/concurrency hoặc queue không có idempotency | Khóa và checkpoint ứng dụng |

### 14.3. Không có Pod: quota, quyền và admission

Job controller cần tạo Pod thông qua API. ResourceQuota, LimitRange, policy bảo mật hoặc admission có thể ngăn Pod được tạo. Kiểm tra bằng các lệnh chỉ đọc:

```bash
kubectl --context kind-job-lab -n batch-lab describe job basic-once
kubectl --context kind-job-lab -n batch-lab \
  get events --sort-by=.metadata.creationTimestamp
kubectl --context kind-job-lab -n batch-lab \
  get resourcequota,limitrange
```

Các lệnh yêu cầu quyền RBAC tương ứng; nếu không được phép đọc, liên hệ người quản trị chứ không tự tìm kubeconfig cluster-admin.

### 14.4. Pod chạy mãi dù script ghi “done”

Một script có thể in dòng `Done` rồi vẫn giữ vòng lặp hoặc chờ một process khác. Job yêu cầu **tiến trình chính kết thúc** theo quy tắc của Pod, không chỉ một dòng log. Nếu Pod có nhiều container, xem container nào còn Running. Nếu dùng entrypoint shell, kiểm tra lệnh cuối và tín hiệu PID 1.

### 14.5. OOMKilled và exit code 137

Nếu container status có `reason: OOMKilled`, kiểm tra memory requests/limits, metric runtime và Node pressure. Nhưng **exit code 137 riêng lẻ không chứng minh OOM**; nó còn có thể liên hệ SIGKILL bởi nguyên nhân khác.

Tăng `backoffLimit` không sửa memory leak; cần profiling, chunking, hạn chế concurrency hoặc cấu hình heap/resource phù hợp.

## 15. Vận hành Job production an toàn

Job có thể tạo side effect vĩnh viễn dù Pod chỉ tồn tại vài giây. Với ETL, migration, cleanup hay giao dịch bên ngoài, cần kế hoạch và bằng chứng hơn là chỉ thấy condition Complete.

### 15.1. Checklist trước khi chạy

1. **Xác định mục tiêu:** input, phạm vi thời gian, run ID, output, tiêu chí nghiệp vụ thành công.
2. **Xác minh đích:** kubeconfig/context, namespace, quyền RBAC, Service/Storage dependencies.
3. **Chọn đúng controller:** Job cho một lần hữu hạn, CronJob nếu cần lịch, Deployment nếu là dịch vụ lâu dài.
4. **Thiết kế retry:** `restartPolicy`, backoff/deadline, phân loại retryable và non-retryable.
5. **Bảo vệ dữ liệu:** idempotency key, checkpoint, transaction, backup, rollback/compensation.
6. **Khai báo tài nguyên:** requests/limits, ephemeral storage, Node placement nếu cần.
7. **Bảo mật:** ServiceAccount ít quyền, Secret đúng scope, network policy phù hợp.
8. **Review manifest:** image version/digest, command/args, các biến môi trường, volume và target.
9. **Preview:** dry-run/diff, đánh giá admission và các cluster-scoped resources nếu có.
10. **Đối soát:** Job conditions, Pod logs, Events, dữ liệu đầu ra, metric và audit.

### 15.2. RBAC và Secret

Một Job chỉ cần xử lý dữ liệu qua API bên ngoài **không nhất thiết** phải có token gọi Kubernetes API. Có thể dùng:

```yaml
spec:
  template:
    spec:
      automountServiceAccountToken: false
```

Nếu Job thực sự cần đọc Kubernetes API, gắn ServiceAccount và Role/RoleBinding đủ quyền tối thiểu. Đừng đưa token/password trong label, annotation hoặc file manifest plain text rồi gửi lên repo; tuân thủ chính sách Secret/secret manager và logging.

### 15.3. Scheduling, autoscaling và throughput

`parallelism: 20` không đồng nghĩa 20 Pod sẽ chạy ngay. Nếu Node thiếu capacity hoặc affinity/taint/volume không đáp ứng, nhiều Pod có thể Pending. Cluster Autoscaler nếu được cài và cấu hình có thể thêm Node, nhưng **không bảo đảm mọi Job hoàn tất trước deadline**.

HPA không phải công cụ tiêu chuẩn tự scale Job theo số lượng message trong queue. Một số add-on như KEDA có thể hỗ trợ mô hình event-driven batch, nhưng đây là cơ chế bổ sung cần cấu hình và hiểu rõ, không phải chức năng của Job controller mặc định.

### 15.4. Sau Job Complete cần ba loại bằng chứng

```text
1. Kubernetes: Job condition Complete=True
2. Nghiệp vụ: output đúng số lượng, checksum, transaction state
3. Vận hành: log, metric, cảnh báo, audit và retention
```

Nếu đủ (1) nhưng thiếu (2), batch vẫn có thể là **incident nghiệp vụ**. Nếu TTL đã xóa Job/Pod, việc thiếu object cũng không chứng minh task đã thực thi đúng; cần nguồn bằng chứng ngoài đời sống Pod.

## 16. Tình huống tổng hợp: nhập 12 partition CSV

Nhóm muốn nhập 12 file CSV đánh số 0–11 vào kho dữ liệu. Mỗi file phải được xử lý đủ một lần về **kết quả nghiệp vụ**, nhưng Pod có thể retry.

### 16.1. Thiết kế bằng Indexed Job

```yaml
spec:
  completionMode: Indexed
  completions: 12
  parallelism: 3
```

Ứng dụng đọc `JOB_COMPLETION_INDEX` để chọn file. Mỗi file dùng idempotency key như `import-2026-11-29:<index>` cùng transaction/checkpoint phù hợp.

### 16.2. Index 7 lỗi schema

Pod index 7 đọc file rồi phát hiện cột bắt buộc không tồn tại. Nó ghi log nguyên nhân, trả mã lỗi riêng và tránh publish output một phần. Nếu dùng podFailurePolicy thích hợp, đây có thể là lỗi **không retryable**.

Không nên tăng `backoffLimit` vô hạn khi input vốn không hợp lệ. Những index khác có thể đã hoàn tất, nhưng **không coi toàn bộ 12 file thành công** khi index 7 còn lỗi.

### 16.3. Index 5 đã ghi nhưng mất kết nối

Pod index 5 commit output thành công nhưng Node biến mất trước khi controller ghi nhận. Pod retry cần:

- Kiểm tra khóa idempotency/index 5 đã commit chưa.
- Nếu output hợp lệ đã tồn tại, không ghi trùng.
- Nếu chỉ có dữ liệu tạm, rollback hoặc tiếp tục có kiểm soát.
- Chỉ exit 0 khi kết quả được xác minh.

**Job quản lý số hoàn tất; chương trình và hệ lưu trữ quyết định tính toàn vẹn của dữ liệu.**

## 17. Bài tập tự kiểm tra

### 17.1. Câu hỏi nền tảng

1. Vì sao HTTP server không kết thúc thường dùng Deployment thay vì Job?
2. Pod `restartPolicy: Never` chạy độc lập khác gì Pod do Job quản lý?
3. Một container `exitCode: 0` có đủ kết luận Job Complete không?
4. Vì sao Job `completions: 4` không mặc định chia dữ liệu thành bốn phần?
5. `completions` và `parallelism` kiểm soát hai đại lượng nào?
6. Job có thể dùng `restartPolicy: Always` như Deployment không?
7. Với `OnFailure`, vì sao cần xem `lastState.terminated` và `logs --previous`?
8. `BackoffLimitExceeded` khác `DeadlineExceeded` như thế nào?
9. `kubectl wait --timeout=120s` có làm Job Failed sau 120 giây không?
10. Indexed Job cung cấp `JOB_COMPLETION_INDEX` để làm gì?
11. Vì sao cùng index có thể chạy lại và tạo dữ liệu trùng?
12. Job Complete có tự chạy lại ngày mai không? Đối tượng nào quản lý lịch?
13. `ttlSecondsAfterFinished` có xóa dữ liệu database không?
14. Job đã Complete nhưng output sai: cần kiểm tra thêm hợp đồng nghiệp vụ nào?

### 17.2. Bài tập tính số lần hoàn tất

Cho:

```yaml
spec:
  completions: 6
  parallelism: 2
  backoffLimit: 3
```

Tại một thời điểm có `succeeded=4`, `active=2`, `failed=1`. Trả lời:

- Job đã Complete chưa?
- Còn thiếu bao nhiêu lần thành công nếu chưa có success policy đặc biệt?
- Tổng số Pod đã tạo có bắt buộc bằng 6 không?
- Nếu tăng parallelism, có chắc các Pod đang Pending được scheduling ngay không?

**Gợi ý:** cần sáu lần thành công; Pod thất bại có thể làm tổng số lần tạo cao hơn số completions.

### 17.3. Bài tập phân tích lỗi

```text
Pod A: Failed, exitCode=23
Pod B: Failed, exitCode=23
Job: Failed=True, reason=BackoffLimitExceeded
```

Trước khi tăng backoffLimit hoặc tạo Job mới, hãy kiểm tra log, input, retryability, trạng thái output đã commit, quyền, image và network. Nếu lỗi schema không thể tự phục hồi, retry thêm có giải quyết được không?

### 17.4. Bài tập idempotency

Một Job gửi email cho 1.000 người. Pod đã gửi 700 email thì Node mất kết nối; Job thử lại từ đầu. Hãy thiết kế:

- Idempotency key theo chiến dịch + recipient.
- Bảng ghi trạng thái gửi.
- Checkpoint và cách resume.
- Cách phân biệt “đã gọi API gửi” với “đã được dịch vụ gửi xác nhận”.

Nếu nhà cung cấp email không hỗ trợ idempotency, liệu có thể cam kết **exactly-once delivery** tuyệt đối không?

### 17.5. Bài tập Indexed Job

Indexed Job có `completions: 5` và `completedIndexes: "0,1,3-4"`. Index nào còn thiếu? Vì sao `succeeded=4` chưa đủ? Hai Pod cùng index 2 có thể làm trùng side effect ra sao?

### 17.6. Bài tập thực hành lab

Trong namespace lab:

1. Xem `status.succeeded` của `count-four` bằng JSONPath.
2. Liệt kê mọi Pod của `retry-fail` và đọc exit code từng Pod.
3. Dùng `kubectl wait` chờ điều kiện Complete của `basic-once`.
4. Kiểm tra `completedIndexes` của `indexed-five`.
5. Giải thích vì sao apply lại `basic-job.yaml` không chạy batch lần thứ hai.
6. Đề xuất định danh lần chạy mới an toàn, tránh ghi trùng output.
7. Giải thích vì sao phải kiểm tra context/namespace trước khi xóa Job.

## 18. Tổng kết

**Job** là controller Kubernetes cho **tác vụ hữu hạn**. Một tiến trình trả `exitCode: 0` có thể làm Pod `Succeeded`, nhưng **Job chỉ `Complete` khi đạt tiêu chí thành công ở cấp Job**. Với nhiều completions có thể có nhiều Pod; với Indexed Job cần theo dõi các index riêng theo cấu hình.

`completions` xác định **số lần thành công**, `parallelism` xác định **mức song song mục tiêu**, còn `restartPolicy`, `backoffLimit` và `activeDeadlineSeconds` quyết định hành vi khi lỗi hoặc quá thời gian. Dùng `Job.status.conditions`, Pod status, exit code, Events và log để phân biệt thực thi thành công, retry và thất bại.

Điểm quan trọng nhất: **Job không bảo đảm side effect xảy ra đúng một lần**. Mất kết nối, retry và thay thế Pod có thể khiến một thao tác bị lặp. Vì vậy, ứng dụng batch cần **idempotency, checkpoint, transaction/atomic publish và xác nhận kết quả**, cùng tài nguyên, RBAC, Secret và observability phù hợp.

Hiểu rõ ba cấp trạng thái **process – Pod – Job** giúp triển khai, quan sát và khắc phục sự cố batch workload Kubernetes có bằng chứng, có điều kiện hoàn tất rõ ràng và an toàn theo nguyên tắc trạng thái mong muốn.
