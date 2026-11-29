# Restart policy, backoffLimit và xử lý lần chạy thất bại

> **Chương:** Job và CronJob  
> **Bối cảnh:** Trong Kubernetes, Deployment duy trì các Pod chạy liên tục, còn **Job** hướng đến công việc có điểm kết thúc, ví dụ xuất báo cáo, xử lý một lô dữ liệu hoặc chạy tác vụ bảo trì. **CronJob** tạo các Job theo lịch. Khi một tác vụ thất bại, Kubernetes có thể khởi động lại container hoặc tạo Pod mới, nhưng không tự biết thao tác nghiệp vụ đã thực hiện đến đâu. Vì vậy, hiểu `restartPolicy`, `backoffLimit` và **tính idempotent** là điều kiện quan trọng để vận hành batch workload an toàn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả vòng đời **CronJob → Job → Pod → container**, trạng thái thành công/thất bại và ranh giới trách nhiệm của từng controller.
2. Phân biệt `restartPolicy: Never` và `restartPolicy: OnFailure`; giải thích vì sao `Always` không hợp lệ đối với Pod template của Job.
3. Hiểu `backoffLimit`, tiến trình retry có backoff, cách đếm Pod thất bại và container restart, cùng tác động lên `Job.status`.
4. Phân biệt `backoffLimit`, `activeDeadlineSeconds`, `ttlSecondsAfterFinished`, số lần chạy `completions` và mức song song `parallelism`.
5. Sử dụng `podFailurePolicy` để phân loại lỗi có thể retry, lỗi không nên retry và gián đoạn hạ tầng.
6. Kết hợp retry của Job với `CronJob.schedule`, `concurrencyPolicy`, `startingDeadlineSeconds`, lịch sử Job và `timeZone`.
7. Triển khai ví dụ Job thành công, Job thất bại với `Never`, Job thất bại với `OnFailure` và một CronJob có lịch; quan sát Logs, Events và trạng thái từng Pod.
8. Thiết kế tác vụ chịu được **at-least-once execution**, tránh gửi giao dịch/email/ghi dữ liệu trùng khi Pod bị retry hoặc CronJob tạo nhiều Job.
9. Xây runbook chẩn đoán lỗi scheduling, image, resource, exit code, OOM, deadline, policy, quota và tác vụ bị chạy lại.

---

## 1. Job là công việc cần hoàn thành, không phải dịch vụ chạy mãi

Một **Job** mô tả mục tiêu thực hiện tác vụ cho đến khi đạt điều kiện thành công hoặc được xác định thất bại theo cấu hình. Thông thường, công việc chạy rồi thoát với mã `0` khi hoàn thành.

Ví dụ:

```text
Job export-report
  └── Pod export-report-xxxxx
       └── container export
            ├── đọc dữ liệu
            ├── tạo file báo cáo
            ├── ghi kết quả bền vững
            └── exit 0
```

Job controller quan sát trạng thái các Pod do Job quản lý. Nếu kết thúc thành công theo cấu hình, Job có condition `Complete`. Nếu số lần thất bại hoặc deadline vượt ngưỡng, Job có thể có condition `Failed`.

**Khác với Deployment:** Một Deployment có Pod container thoát hoàn toàn thì kubelet/container controller cố đưa ứng dụng về trạng thái chạy liên tục. Job muốn **hoàn thành**, không muốn container chạy vô thời hạn.

### 1.1. CronJob tạo Job mới theo thời gian

```mermaid
flowchart TD
    CRON["CronJob: schedule, concurrencyPolicy, jobTemplate"] -->|"Tới lịch"| J1["Job run-A"]
    CRON -->|"Tới lịch tiếp"| J2["Job run-B"]
    J1 --> P1["Pod attempt A1"]
    J1 --> P2["Pod attempt A2 nếu cần retry"]
    J2 --> P3["Pod attempt B1"]
    P1 --> DONE1["Succeeded hoặc Failed"]
    P2 --> DONE1
    P3 --> DONE2["Succeeded hoặc Failed"]
```

**Một CronJob không phải một Pod chạy lặp lại mãi.** Mỗi lịch chạy thường tạo một đối tượng Job mới, Job đó quản lý những Pod cần thiết để hoàn thành công việc.

Cần phân biệt ba tầng:

| Tầng | Đối tượng | Khi công việc lỗi |
| --- | --- | --- |
| Lịch | `CronJob` | Quyết định lịch kế tiếp, việc có tạo Job mới và chính sách đồng thời |
| Lần chạy | `Job` | Theo dõi các Pod/attempt, retry và điều kiện `Complete`/`Failed` |
| Tiến trình | `Pod` và container | Runtime khởi chạy, ghi exit code, restart container nếu policy cho phép |

Nếu một Job thất bại, **không có nghĩa CronJob bị hỏng vĩnh viễn**. CronJob có thể tiếp tục tạo các Job trong lịch sau; lỗi của từng lần chạy cần được giám sát riêng.

### 1.2. Một tác vụ được tính thành công khi nào?

Mặc định, một Job không khai báo `completions` phức tạp thường cần **một Pod hoàn thành thành công**. Với một container chính chạy và thoát `0`, Pod có thể chuyển phase `Succeeded`; Job controller sau đó ghi trạng thái hoàn thành khi đủ điều kiện.

Nhưng:

- `exit 0` chỉ chứng minh **process kết thúc theo cách ứng dụng báo thành công**.
- Kubernetes không biết file báo cáo đã ghi đủ hay email có gửi đúng người.
- Nếu ứng dụng trả `0` dù transaction lỗi, Job vẫn có thể được xem là thành công.
- Nếu ứng dụng ghi dữ liệu thành công nhưng crash **trước khi báo exit 0**, Kubernetes có thể retry và chạy lại cùng công việc.

Do đó, **hợp đồng thành công/thất bại phải do mã ứng dụng thiết kế đúng**, không chỉ từ manifest.

---

## 2. Vòng đời Pod và exit code của batch workload

Một container có thể ở các trạng thái:

- **Waiting:** chưa chạy, đang chờ image, cấu hình, khởi động lại sau crash...
- **Running:** process đang thực thi.
- **Terminated:** process đã kết thúc, có `exitCode`, `reason`, `startedAt`, `finishedAt`.

Ví dụ mô tả trạng thái container:

```yaml
status:
  containerStatuses:
    - name: worker
      state:
        terminated:
          exitCode: 42
          reason: Error
```

Đây là trích đoạn **trạng thái API minh họa**, không phải manifest để apply. Kubelet cập nhật thông tin này theo quan sát runtime.

| Exit code/tình trạng | Cách đọc sơ bộ | Hành động phù hợp |
| --- | --- | --- |
| `0` | Process báo kết thúc bình thường | Job có thể tính lần hoàn thành thành công |
| Số khác `0` | Process báo thất bại | Đọc logs, hiểu ý nghĩa của mã lỗi ứng dụng |
| `OOMKilled` | Container bị kết thúc do vượt giới hạn bộ nhớ trong tình huống được runtime ghi nhận | Kiểm tra memory limit/peak usage, không chỉ retry |
| `Error`, `CrashLoopBackOff` | Process lỗi hoặc đang trong backoff restart | Phân biệt lỗi code, config, dependency và policy |
| `ImagePullBackOff` | Chưa thể kéo image để bắt đầu | Kiểm tra registry, image reference và credential |
| `Pending`/`FailedScheduling` | Pod chưa được schedule thành công | Kiểm tra requests, quota, affinity, taints và node |
| `Evicted`/`DisruptionTarget` | Pod bị ảnh hưởng bởi điều kiện node/disruption tùy ngữ cảnh | Đọc Events và điều kiện Pod; có thể cần phân loại khác lỗi nghiệp vụ |

**Một Pod chưa thể khởi chạy và một Pod đã chạy rồi `exit 42` là hai dạng lỗi khác nhau.** Việc tăng `backoffLimit` không chữa được image sai, PVC không mount được hoặc resource requests vượt cluster capacity.

### 2.1. `CrashLoopBackOff` không phải phase Job

`CrashLoopBackOff` là lý do container đang chờ được restart theo cơ chế backoff, thường được `kubectl get pods` hiển thị ở cột STATUS. Nó không phải phase riêng trong `Pod.status.phase`; phase có thể vẫn là `Running` khi container được kubelet quản lý và restart.

Hãy xem đồng thời:

```bash
kubectl -n job-retry-lab get pods -o wide
kubectl -n job-retry-lab describe pod TEN_POD
kubectl -n job-retry-lab get pod TEN_POD -o yaml
```

Thay `TEN_POD` bằng tên Pod thực tế; tìm `containerStatuses[].state`, `lastState`, `restartCount`, `ready` và Events.

---

## 3. `restartPolicy`: retry container hay tạo Pod khác?

Với **Pod template do Job quản lý**, các giá trị hợp lệ thông thường là:

```yaml
spec:
  template:
    spec:
      restartPolicy: Never
```

hoặc:

```yaml
spec:
  template:
    spec:
      restartPolicy: OnFailure
```

Không dùng `restartPolicy: Always` cho Job. CronJob lồng Job template, nên Pod của Job do CronJob sinh cũng cần `Never` hoặc `OnFailure`.

### 3.1. `Never`: container lỗi thì Pod kết thúc, Job có thể tạo Pod mới

Với `restartPolicy: Never`, kubelet **không restart container đã kết thúc** chỉ vì process thoát non-zero. Pod có thể đi vào phase `Failed`. Nếu Job chưa vượt ngưỡng thất bại và còn cần hoàn thành, **Job controller có thể tạo Pod mới** để retry.

Ví dụ:

```text
Job retry-never
  ├── Pod retry-never-a1 → worker exit 17 → Pod Failed
  ├── Pod retry-never-a2 → worker exit 17 → Pod Failed
  └── Pod retry-never-a3 → worker exit 0  → Pod Succeeded
```

Các Pod có **UID/name khác nhau** và có thể được schedule lên node khác. Dữ liệu nằm trong `emptyDir`/filesystem container của Pod cũ **không tự đi theo** Pod mới; dữ liệu bền vững phải được lưu ngoài Pod hoặc trong volume phù hợp.

**Lợi ích của `Never`:** Các Pod thất bại riêng thường dễ điều tra vì chúng còn trạng thái terminal và logs tương ứng (cho đến khi bị dọn). Nó cũng là yêu cầu để dùng một số cơ chế phân loại lỗi Job như `podFailurePolicy`.

### 3.2. `OnFailure`: có thể restart container trong cùng Pod

Với `restartPolicy: OnFailure`, nếu process exit non-zero, kubelet có thể **restart container trong cùng Pod** theo cơ chế retry/backoff. Số `restartCount` tăng mà tên Pod không nhất thiết đổi.

```text
Job retry-onfailure
  └── Pod retry-onfailure-p1
       └── worker
            ├── lần chạy 1 → exit 17
            ├── kubelet restart, backoff
            ├── lần chạy 2 → exit 17
            ├── kubelet restart, backoff
            └── lần chạy 3 → exit 0
```

Pod vẫn có thể được thay mới nếu node lỗi, Pod bị xóa/evict hoặc controller cần thay Pod vì lý do khác. `OnFailure` **không** bảo đảm mọi attempt luôn chạy trên một Pod.

**Lợi ích:** Với các thao tác cần retry process cục bộ, nó tránh tạo quá nhiều Pod trong một số tình huống. **Hạn chế:** Log phiên trước có thể cần `kubectl logs --previous`; debug một tiến trình restart liên tục thường khó hơn khi giữ Pod thất bại riêng.

### 3.3. Bảng so sánh

| Tiêu chí | `Never` | `OnFailure` |
| --- | --- | --- |
| Container exit non-zero | Không restart container đó chỉ vì exit code | Kubelet có thể restart trong Pod |
| Attempt tiếp theo | Job thường tạo Pod mới nếu được retry | Có thể là container restart trong cùng Pod |
| Số Pod Failed | Có thể tăng theo các attempt | Có thể ít hơn vì retry diễn ra trong Pod |
| `restartCount` | Không thường tăng do lỗi process đơn thuần | Thường tăng khi container restart |
| Log từng lần | Dễ theo tên Pod thất bại còn tồn tại | Xem log hiện tại và `--previous` nếu có |
| Dữ liệu cục bộ Pod | Pod mới không có `emptyDir` của Pod cũ | `emptyDir` thường còn khi chỉ restart container |
| Pod mới được đặt ở node khác | Có thể | Có thể nếu phải tạo Pod mới |
| `podFailurePolicy` | Hỗ trợ khi các điều kiện khác hợp lệ | Không dùng cùng `podFailurePolicy` theo hợp đồng Job |
| Phù hợp | Retry từng Pod rõ ràng, phân loại exit code | Retry process cục bộ đơn giản |

**Cảnh báo:** Dù retry cùng Pod hay Pod mới, **ứng dụng vẫn có thể thực thi nghiệp vụ hơn một lần**. Không thể dùng `OnFailure` để bảo đảm exactly-once.

### 3.4. `restartPolicy` không phải “retry bao nhiêu lần”

`restartPolicy` trả lời **container bị lỗi được khởi động lại như thế nào**. `backoffLimit` trả lời **Job được phép thất bại/retry đến đâu trước khi coi công việc thất bại**.

Hai trường phối hợp nhưng không đồng nghĩa:

```yaml
spec:
  backoffLimit: 3
  template:
    spec:
      restartPolicy: Never
```

Không đọc đoạn này thành “container chắc chắn chạy đúng 3 lần”. Cách controller đếm failure, thời điểm đánh giá và lỗi infrastructure phụ thuộc trạng thái Pod và chính sách áp dụng.

---

## 4. `backoffLimit`: giới hạn retry của Job

### 4.1. Mục đích và giá trị mặc định

Trong Job spec:

```yaml
spec:
  backoffLimit: 4
```

`backoffLimit` giới hạn số lần thất bại/retry trước khi Job được đánh dấu thất bại theo thuật toán Job controller. Nếu không chỉ định cơ chế liên quan, **giá trị mặc định thường là 6** cho Job thông thường.

Điều cần nhớ:

- Giá trị là **số nguyên không âm**.
- `backoffLimit: 0` nghĩa là không cho các lần retry bổ sung theo ngưỡng thất bại Job thông thường.
- Nó không quy định số phút; đó là trách nhiệm của backoff timing, `activeDeadlineSeconds` và thời gian chạy mỗi attempt.
- Controller có thể tính lỗi từ **Pod Failed** hoặc từ **container restart counts** trong Pod đang active với `OnFailure`.
- Cần phân biệt trường hợp có `podFailurePolicy` hoặc `backoffLimitPerIndex`: logic đếm có thể thay đổi theo quy tắc riêng.

### 4.2. Backoff không phải vòng lặp tức thời

Kubernetes không cố tạo vô hạn Pod mới ngay lập tức. Với Job retry, Job controller thực hiện **exponential backoff** trong những trường hợp liên quan, thường tăng thời gian giữa các đợt thử và có ngưỡng trên. Với `OnFailure`, kubelet cũng có cơ chế backoff cho container restart.

Timeline khái niệm:

```text
Attempt 1: lỗi
    ↓ chờ backoff
Attempt 2: lỗi
    ↓ chờ dài hơn
Attempt 3: lỗi
    ↓ chờ / xem ngưỡng
Job được đánh dấu Failed khi đạt điều kiện thất bại
```

**Không dựa vào các khoảng chờ cố định chính xác** trong runbook: giá trị thực, cách đếm và nhịp đồng bộ phụ thuộc phiên bản Kubernetes và trạng thái hệ thống. Quan sát Events/attempt thực tế.

### 4.3. Hai cách đếm lỗi thường gặp

Job controller xét những thông tin như:

1. Số Pod đã đi vào phase `Failed` đối với Job.
2. Khi `restartPolicy: OnFailure`, số lần restart container trong các Pod thuộc Job đang `Pending`/`Running`, theo quy tắc của controller.

Vì vậy, ở `Never` thường thấy **nhiều Pod Failed**; ở `OnFailure` có thể thấy **một Pod có `RESTARTS` tăng**, dù cuối cùng Job vẫn Failed theo `backoffLimit`.

Không xây công cụ giám sát chỉ đếm Pod `Failed` rồi kết luận Job `OnFailure` chưa retry.

### 4.4. Job Failed không tự sửa cấu hình

Nếu chương trình có bug và mọi attempt trả `exit 1`, retry chỉ lặp lỗi. Nếu image không tồn tại, Pod sẽ gặp image pull error. Nếu API credential sai, Job có thể liên tục thất bại với `403`.

`backoffLimit` giúp tránh lặp vô hạn, nhưng **không thay thế**:

- Validation và unit/integration tests.
- Retry nội bộ có timeout/backoff phù hợp với dependency.
- Quản lý credentials/config chính xác.
- Resource requests/limits.
- Idempotency/transaction semantics.
- Monitoring và cảnh báo Job Failed.

---

## 5. Ba thông số khác dễ bị nhầm với retry

### 5.1. `completions`: cần bao nhiêu lần hoàn thành thành công?

```yaml
spec:
  completions: 5
  parallelism: 2
```

Job này hướng đến **5 completion thành công**, tối đa khoảng **2 Pod thực thi song song** theo điều kiện controller, trừ các trường hợp lifecycle/termination hoặc cấu hình đặc biệt.

Phân biệt:

| Trường | Ý nghĩa |
| --- | --- |
| `completions` | Số lần hoàn thành thành công mục tiêu |
| `parallelism` | Mức đồng thời mong muốn tối đa của các Pod chưa hoàn thành theo logic Job |
| `backoffLimit` | Ngưỡng thất bại/retry trước khi Job không thể tiếp tục theo chính sách chung |
| `activeDeadlineSeconds` | Giới hạn thời gian hoạt động của **Job**, bao gồm thời gian retry |
| `ttlSecondsAfterFinished` | Thời gian giữ Job sau khi đã kết thúc để TTL controller dọn |
| `suspend` | Tạm dừng hoặc tiếp tục scheduling của Job theo semantics Job |

`completions: 5` không có nghĩa “chạy lại một job lỗi năm lần”. Đó là **năm đơn vị completion thành công**, có thể yêu cầu phân chia đầu vào rõ ràng để tránh xử lý trùng.

### 5.2. `activeDeadlineSeconds`: giới hạn thời gian từ lúc Job bắt đầu hoạt động

```yaml
spec:
  activeDeadlineSeconds: 120
  backoffLimit: 6
```

Job có thể chạm deadline ~120 giây **trước khi** hết retry budget. Khi deadline có hiệu lực, controller chấm dứt các Pod liên quan và Job thất bại với lý do tương ứng.

**Thứ tự ưu tiên thực dụng:** nếu deadline bị vượt, không phải cứ còn `backoffLimit` là được retry mãi. Ngược lại, đạt `backoffLimit` trước deadline cũng có thể làm Job Failed.

Ví dụ:

```text
00:00 Job bắt đầu
00:30 Attempt 1 thất bại
00:50 Attempt 2 bắt đầu
01:40 Attempt 2 còn đang chạy
02:00 activeDeadlineSeconds=120 chạm ngưỡng
      → Job thất bại vì deadline, không đợi attempt 2 hoàn thành
```

Đây là trục thời gian minh họa. Thời gian thật phụ thuộc controller và trạng thái Pod. Với CronJob, `startingDeadlineSeconds` thuộc **CronJob schedule**, không phải deadline thực thi của từng Job.

### 5.3. `ttlSecondsAfterFinished`: dọn sau khi hoàn thành/thất bại

```yaml
spec:
  ttlSecondsAfterFinished: 3600
```

Sau khi Job đạt trạng thái terminal (`Complete` hoặc `Failed`), TTL controller có thể xóa Job và các đối tượng phụ thuộc theo cơ chế garbage collection.

**Không dùng TTL như cách xóa logs khỏi hệ thống tập trung**, cũng không hiểu nó là deadline của tác vụ. TTL bắt đầu có ý nghĩa sau khi Job kết thúc; không dùng để dừng Job đang chạy quá lâu.

Khi học hoặc điều tra failure, nên giữ Job/Pod đủ lâu để đọc `describe` và logs. Nếu TTL quá ngắn, bằng chứng cục bộ có thể bị dọn trước khi nhóm vận hành xem.

### 5.4. Tổng hợp ba câu hỏi về thời gian

| Câu hỏi | Trường cần dùng |
| --- | --- |
| “Cho phép thử lại đến mức nào?” | `backoffLimit`, `podFailurePolicy`, đôi khi `backoffLimitPerIndex` |
| “Một lần chạy Job không được vượt quá bao lâu?” | `activeDeadlineSeconds` của Job |
| “Giữ lại bản ghi Job bao lâu sau khi đã kết thúc?” | `ttlSecondsAfterFinished` hoặc chính sách lịch sử CronJob |

---

## 6. Thực hành A: một Job kết thúc thành công

> Thực hành sử dụng namespace riêng `job-retry-lab`, BusyBox và những lệnh chỉ in log. Không tạo hoặc thay đổi dữ liệu nghiệp vụ. Chỉ chạy trên cluster thử nghiệm đã được cấp quyền. Kiểm tra context trước khi tạo/xóa tài nguyên.

### 6.1. Chuẩn bị namespace

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info

kubectl auth can-i create namespaces
kubectl auth can-i create jobs.batch -n job-retry-lab
kubectl auth can-i get pods -n job-retry-lab

kubectl create namespace job-retry-lab
```

Nếu namespace đã tồn tại và thuộc người khác, không xóa hoặc ghi đè. Hãy chọn namespace thử nghiệm khác được cấp quyền và thay nhất quán trong các lệnh.

### 6.2. Tạo file `job-once-ok.yaml`

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: once-ok
  namespace: job-retry-lab
  labels:
    app: job-retry-training
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  template:
    metadata:
      labels:
        purpose: once-ok
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              echo "starting task"
              sleep 3
              echo "task completed"
              exit 0
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
```

Chú ý `restartPolicy` nằm trong `spec.template.spec`, không nằm ngang hàng với Job `spec.backoffLimit`.

### 6.3. Áp dụng và kiểm tra

```bash
kubectl apply --dry-run=client -f job-once-ok.yaml
kubectl apply -f job-once-ok.yaml

kubectl -n job-retry-lab get jobs
kubectl -n job-retry-lab get pods \
  -l batch.kubernetes.io/job-name=once-ok

kubectl -n job-retry-lab wait \
  --for=condition=complete job/once-ok --timeout=120s

kubectl -n job-retry-lab logs job/once-ok -c worker
kubectl -n job-retry-lab describe job once-ok
```

Với cluster đủ tài nguyên và image tải được, Job thường đạt `Complete`, `succeeded: 1` và logs có dòng `task completed`.

Nếu `wait` timeout, hãy đọc Pod Events và Job status thay vì lặp `apply` để “chạy lại” một Job hoàn thành. **`kubectl apply` không phải thao tác reset trạng thái và rerun một Job đã Complete.**

### 6.4. Vì sao Pod Succeeded vẫn có thể tồn tại?

Kubernetes thường giữ Pod đã kết thúc của Job để người vận hành quan sát kết quả cho đến khi có chính sách cleanup hoặc xóa Job. Pod `Succeeded` **không tiêu thụ CPU chạy ứng dụng**, nhưng object vẫn có thể tồn tại trong API và log còn phụ thuộc lưu trữ node.

Nếu cần lưu kết quả lâu dài, đẩy logs/artifacts vào hệ thống chuyên dụng, không dựa vào tuổi thọ Pod terminal.

---

## 7. Thực hành B: `Never` tạo các Pod thất bại riêng

### 7.1. Tạo file `job-fail-never.yaml`

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: fail-never
  namespace: job-retry-lab
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              echo "simulated permanent failure"
              exit 17
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
```

Container cố tình trả mã 17 để mô phỏng lỗi **không thể hồi phục trong lab**. Đây không phải image bị hỏng; lệnh shell chủ động báo thất bại.

### 7.2. Quan sát retry

```bash
kubectl apply -f job-fail-never.yaml
kubectl -n job-retry-lab get jobs -w
```

Trong terminal khác:

```bash
kubectl -n job-retry-lab get pods \
  -l batch.kubernetes.io/job-name=fail-never -o wide

kubectl -n job-retry-lab describe job fail-never
kubectl -n job-retry-lab get events --sort-by=.lastTimestamp
```

Bạn thường quan sát được:

- Mỗi attempt thất bại kết thúc thành một **Pod Failed**.
- Job controller có thể tạo Pod khác theo ngưỡng retry.
- Sau khi đạt tiêu chí thất bại, Job có condition `Failed` (thường reason liên quan `BackoffLimitExceeded`).
- Khoảng chờ giữa attempts tăng theo cơ chế backoff.
- Không có Pod nào `Succeeded` vì mã luôn `exit 17`.

Không giả định số Pod quan sát được tại một khoảnh khắc sẽ luôn là `backoffLimit + 1`: cách Job controller đếm retry, việc Pod đang terminate và timing có thể làm ảnh chụp trạng thái khác nhau.

### 7.3. Đọc log từng attempt

Lấy danh sách Pod cụ thể:

```bash
kubectl -n job-retry-lab get pods \
  -l batch.kubernetes.io/job-name=fail-never
```

Sau đó:

```bash
kubectl -n job-retry-lab logs TEN_POD_FAIL_NEVER -c worker
kubectl -n job-retry-lab describe pod TEN_POD_FAIL_NEVER
```

Lệnh `kubectl logs job/fail-never` có thể chỉ chọn một Pod theo cách client hỗ trợ; **không phải tổng hợp log của mọi attempt**. Khi điều tra batch, cần gom logs theo `Job UID`, `Pod UID`, attempt và correlation ID.

### 7.4. Nếu đổi manifest để `exit 0` thì sao?

Sau khi Job đã `Failed`, thay command trong `spec.template` rồi `kubectl apply -f` thường không phải cách rerun hợp lệ: phần lớn Pod template của Job là **immutable**, và Job terminal không được tự reset như một workflow mới.

Cách vận hành đúng là **tạo một Job mới** với tên/identity mới hoặc tạo từ CronJob template theo quy trình; đối với production phải bảo đảm công việc cũ không để lại side effect chưa được ghi nhận. Không xóa Job lỗi và lập tức chạy lại nếu nghiệp vụ không idempotent.

---

## 8. Thực hành C: `OnFailure` và container restart count

### 8.1. Tạo file `job-fail-onfailure.yaml`

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: fail-onfailure
  namespace: job-retry-lab
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: OnFailure
      containers:
        - name: worker
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              echo "worker starts; failing on purpose"
              exit 17
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
```

### 8.2. Quan sát

```bash
kubectl apply -f job-fail-onfailure.yaml
kubectl -n job-retry-lab get pods \
  -l batch.kubernetes.io/job-name=fail-onfailure -w
```

Trong terminal khác:

```bash
kubectl -n job-retry-lab describe job fail-onfailure
kubectl -n job-retry-lab get pods \
  -l batch.kubernetes.io/job-name=fail-onfailure -o wide
```

Điểm so sánh với `Never`:

- Có thể thấy **một Pod** với cột `RESTARTS` tăng.
- Trạng thái container có thể luân phiên `Terminated`, `Waiting` với lý do backoff, rồi `Running`.
- Job vẫn có thể bị kết luận Failed khi lỗi đã vượt chính sách `backoffLimit`.
- Nếu Pod bị xóa/evict hoặc lỗi node, Job có thể cần tạo Pod mới dù đã chọn `OnFailure`.

Đừng coi “chỉ một Pod” là “chỉ thực thi một lần”.

### 8.3. Lấy log lần chạy trước

Sau khi Pod restart, lấy tên thật:

```bash
kubectl -n job-retry-lab get pods \
  -l batch.kubernetes.io/job-name=fail-onfailure
```

Thử:

```bash
kubectl -n job-retry-lab logs TEN_POD_FAIL_ONFAILURE \
  -c worker --previous --timestamps
```

`--previous` chỉ trả dữ liệu khi runtime còn log của instance container trước. Một số tình huống không còn log cục bộ; cần logging tập trung nếu vận hành batch production.

### 8.4. So sánh số liệu thật

| Kiểm tra | `fail-never` | `fail-onfailure` |
| --- | --- | --- |
| Pod name giữa các lần retry | Thường thay đổi | Có thể giữ nguyên |
| Pod Failed count | Thường tăng | Không nhất thiết tăng sau mỗi container crash |
| Container restartCount | Thường không tăng do mỗi attempt là Pod mới | Có thể tăng trong Pod hiện tại |
| Job condition cuối cùng | Failed khi ngưỡng đạt | Failed khi ngưỡng đạt |
| Cần idempotency | Có | Có |
| Lệnh điều tra quan trọng | `get pods -l ...`, logs từng Pod | `describe pod`, `--previous`, restartCount |

---

## 9. `podFailurePolicy`: phân biệt lỗi retry được và lỗi phải dừng

Không phải lỗi nào cũng nên thử lại. Một tác vụ có thể thất bại do:

- **Lỗi tạm thời:** dependency trả 503, network ngắt ngắn, leader chuyển đổi.
- **Lỗi vĩnh viễn:** dữ liệu đầu vào sai format, thiếu tham số bắt buộc, schema không tương thích.
- **Gián đoạn hạ tầng:** node drain, Pod bị evict hoặc điều kiện disruption được ghi nhận.
- **Lỗi tài nguyên:** OOM, disk full, timeout dài.

Nếu dùng chung `backoffLimit`, tất cả dạng lỗi có thể bị xử lý như nhau. `podFailurePolicy` cho phép Job controller áp dụng quy tắc dựa trên **exit code** hoặc **Pod conditions**.

### 9.1. Các hành động quan trọng

| `action` | Ý nghĩa khái niệm | Tình huống |
| --- | --- | --- |
| `FailJob` | Coi lỗi khớp rule là lý do kết thúc Job sớm | Dữ liệu không hợp lệ, schema lỗi không thể retry |
| `Ignore` | Không tính lần thất bại tương ứng vào backoff theo policy | Một số gián đoạn hạ tầng được nhận diện |
| `Count` | Tính thất bại vào chính sách backoff | Lỗi ứng dụng thông thường |
| `FailIndex` | Đánh dấu index thất bại theo cơ chế Indexed Job hỗ trợ | Công việc chia shard, lỗi riêng của một index |

Tập action và quy tắc khả dụng phụ thuộc API/version/features đang hỗ trợ trên cluster. Không tự gán `FailIndex` cho Job không dùng indexed completion theo cơ chế tương ứng.

### 9.2. Ví dụ fail-fast với exit code 42

Tạo file `job-fail-fast.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: fail-fast
  namespace: job-retry-lab
spec:
  backoffLimit: 4
  podFailurePolicy:
    rules:
      - action: FailJob
        onExitCodes:
          containerName: worker
          operator: In
          values: [42]
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              echo "invalid input; this failure should not be retried"
              exit 42
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
```

Quy ước ứng dụng ở đây là:

```text
exit 0   → thành công
exit 42  → lỗi đầu vào vĩnh viễn, dừng Job
exit khác → xử lý theo các rule còn lại hoặc backoff thông thường
```

Với `podFailurePolicy`, Job dùng `restartPolicy: Never`. Controller cần quan sát Pod terminal để đánh giá lỗi và áp dụng policy. `FailJob` giúp không tiêu hao retry budget vào dữ liệu chắc chắn không thể tự sửa.

### 9.3. Kiểm tra policy trên cluster lab

```bash
kubectl apply --dry-run=server -f job-fail-fast.yaml
kubectl apply -f job-fail-fast.yaml

kubectl -n job-retry-lab get job fail-fast -o yaml
kubectl -n job-retry-lab get pods \
  -l batch.kubernetes.io/job-name=fail-fast

kubectl -n job-retry-lab describe job fail-fast
```

Nếu API server từ chối `podFailurePolicy`, kiểm tra version hỗ trợ, schema và quyền. Đừng tự sửa thành `restartPolicy: OnFailure`, vì như vậy làm mất điều kiện sử dụng policy.

### 9.4. `Ignore` và Pod disruption

Một rule minh họa cho trường hợp Pod có condition `DisruptionTarget=True`:

```yaml
podFailurePolicy:
  rules:
    - action: Ignore
      onPodConditions:
        - type: DisruptionTarget
          status: "True"
```

Đoạn này là **phần cấu hình Job**, không phải manifest đầy đủ. Nó có thể dùng trong kiến trúc muốn không tính một số disruption vào retry budget. Chỉ áp dụng nếu cluster thực sự cung cấp condition và semantics liên quan, và sau khi đánh giá dữ liệu ứng dụng an toàn khi chạy lại.

**Không suy ra:** gián đoạn hạ tầng nghĩa là attempt không làm gì. Một Pod có thể đã ghi transaction rồi bị terminate. `Ignore` tác động đến **cách Job đếm lỗi**, không hoàn tác side effects.

### 9.5. Thứ tự quy tắc và trách nhiệm ứng dụng

`podFailurePolicy.rules` được kiểm tra theo thứ tự rule thích hợp; hãy đặt những tình huống đặc biệt và có ý nghĩa rõ trước các quy tắc rộng hơn. Tránh phân loại mọi non-zero thành lỗi “vĩnh viễn” khi ứng dụng chưa cam kết exit code ổn định.

Trong thiết kế batch nghiêm túc nên tài liệu hóa:

- Mã thoát nào có thể retry và tại sao.
- Mã thoát nào phải alert ngay.
- Retry có thể gây side effect trùng hay không.
- Trạng thái nào cần DLQ/quarantine hoặc manual review.
- Đường phục hồi sau khi Job đã Failed.

---

## 10. Indexed Job và retry theo từng index

Một Job có thể chạy các phần công việc độc lập theo **index**. Với `completionMode: Indexed`, Kubernetes cung cấp completion index cho từng Pod/attempt, để ứng dụng biết đang xử lý shard nào.

Ví dụ một phần cấu hình:

```yaml
spec:
  completionMode: Indexed
  completions: 4
  parallelism: 2
  backoffLimitPerIndex: 1
  maxFailedIndexes: 1
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              echo "index=$JOB_COMPLETION_INDEX"
              # Xử lý shard tương ứng; ở đây chỉ in để minh họa
              exit 0
```

Đây là **mảnh Job spec**, không phải manifest độc lập. `JOB_COMPLETION_INDEX` là biến được cung cấp cho các Pod của Indexed Job trên cluster hỗ trợ. Nếu dùng cơ chế retry theo index, các trường version/feature tương ứng cần có sẵn; hãy xác nhận bằng server-side dry-run và API reference của cluster.

### 10.1. Vì sao `backoffLimitPerIndex` hữu ích?

Một lô có bốn shard:

```text
index 0 → thành công
index 1 → lỗi dữ liệu vĩnh viễn
index 2 → thành công
index 3 → thành công
```

Không phải lúc nào cũng muốn một shard lỗi chặn ngay tất cả shard khác. Retry per index giúp theo dõi thất bại của từng shard; `maxFailedIndexes` (nếu dùng và được hỗ trợ) giới hạn số index lỗi cho phép trước khi chấm dứt theo chính sách.

Tuy nhiên, **Job tổng thể thành công** vẫn phải xét điều kiện completions/success/failure của loại Job. Một index bị đánh dấu failed không tự biến mọi chỉ số nghiệp vụ thành thành công.

### 10.2. Cần idempotency theo index

Nếu index 2 đã ghi 90% dữ liệu rồi crash, attempt mới cho index 2 có thể lặp lại phần đã ghi. Mỗi shard nên có **khóa công việc duy nhất**, checkpoint hoặc cơ chế upsert/transaction để chạy lại không tạo bản ghi trùng.

Đừng dùng ordinal/index của Job làm bảo đảm exactly-once; nó chỉ là danh tính xử lý phần việc, **không phải giao thức giao dịch**.

---

## 11. CronJob: lịch chạy không thay thế retry của Job

CronJob định nghĩa lịch tạo **nhiều Job riêng**:

```text
CronJob hourly-report
  ├── Job hourly-report-001 (đã Complete)
  ├── Job hourly-report-002 (đã Failed)
  └── Job hourly-report-003 (đang chạy)
```

Job của mỗi lịch áp dụng `backoffLimit` và `restartPolicy` trong `jobTemplate`. CronJob quan tâm **khi nào tạo Job**, có cho phép chạy đồng thời không và có bỏ qua lịch bị lỡ không.

### 11.1. `schedule` và `timeZone`

CronJob sử dụng cú pháp cron năm trường:

```text
phút  giờ  ngày-trong-tháng  tháng  thứ-trong-tuần
```

Ví dụ:

```yaml
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
```

Nghĩa là chạy khoảng 02:00 hằng ngày theo múi giờ `Etc/UTC` (với điều kiện controller hoạt động và không có chính sách chặn lịch đó). Trường `timeZone` cần được cluster hỗ trợ; nếu không cấu hình, việc diễn giải múi giờ phụ thuộc thiết lập của controller manager.

Để tránh sai lệch do DST hoặc thay đổi múi giờ tổ chức, nên định nghĩa timezone có chủ đích và kiểm tra lịch có thực sự phù hợp yêu cầu kinh doanh.

### 11.2. `concurrencyPolicy`: cách xử lý khi lịch mới đến mà Job cũ chưa xong

| Giá trị | Hành vi | Rủi ro/cần cân nhắc |
| --- | --- | --- |
| `Allow` | Có thể chạy đồng thời nhiều Job của cùng CronJob | Hai lần chạy có thể tranh dữ liệu hoặc tác động cùng tài nguyên |
| `Forbid` | Bỏ qua việc bắt đầu lịch mới nếu Job trước của **cùng CronJob** còn active | Có thể bỏ lỡ lần chạy, không tự bù mọi lịch |
| `Replace` | Thay Job đang chạy bằng lần chạy mới theo cơ chế CronJob | Có thể gián đoạn công việc trước, cần chống side effect trùng |

**Giới hạn quan trọng:** `concurrencyPolicy` chỉ quản lý các Job của **cùng một CronJob** theo phạm vi controller; nó không bảo đảm mutual exclusion với CronJob khác, Job tạo thủ công hoặc ứng dụng bên ngoài. Không dùng `Forbid` thay database lock khi cần ngăn một giao dịch được thực thi trùng từ nhiều nguồn.

### 11.3. `startingDeadlineSeconds`: giới hạn đến trễ của lịch

```yaml
spec:
  startingDeadlineSeconds: 120
```

Giới hạn khoảng thời gian sau lịch dự kiến mà CronJob controller còn cho phép bắt đầu một Job bị lỡ theo cách đánh giá lịch của nó. Nếu controller down quá lâu hoặc đang `Forbid` vì Job trước kéo dài, một số lịch có thể bị bỏ qua.

**Không nhầm:**

- `startingDeadlineSeconds` = **CronJob** được bắt đầu một lịch trễ đến mức nào.
- `activeDeadlineSeconds` = **Job** đã bắt đầu được chạy tối đa bao lâu.

Trên hệ thống dùng lịch mỗi vài giây/phút, đặt starting deadline quá ngắn (đặc biệt thấp hơn chu kỳ đồng bộ controller) có thể khiến lịch không được tạo như mong đợi. Cần kiểm tra hành vi trên version cluster đích.

### 11.4. Lịch và retry là hai trục khác nhau

Giả sử CronJob chạy mỗi 5 phút; mỗi Job có `backoffLimit: 3`.

```text
10:00 → Job A tạo, attempt 1 lỗi, Job A retry
10:05 → lịch tiếp theo
        Allow  → có thể tạo Job B cùng lúc Job A
        Forbid → có thể bỏ qua lịch 10:05 nếu Job A vẫn active
        Replace → yêu cầu thay Job A bằng Job B
10:10 → lịch mới tiếp theo, tùy trạng thái và policy
```

**`backoffLimit` không quyết định một CronJob có tạo lịch 10:05 hay không**. Ngược lại, `concurrencyPolicy: Forbid` không làm Job A ngừng retry; nó chủ yếu ảnh hưởng việc tạo Job cho lịch tiếp theo.

---

## 12. Thực hành D: CronJob định kỳ và giới hạn retry

Tạo file `cron-heartbeat.yaml`:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: heartbeat
  namespace: job-retry-lab
spec:
  schedule: "*/5 * * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 120
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 90
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: task
              image: busybox:1.36
              command: ["sh", "-c"]
              args:
                - |
                  echo "heartbeat started at $(date -u)"
                  sleep 2
                  echo "heartbeat succeeded"
                  exit 0
              resources:
                requests:
                  cpu: 25m
                  memory: 32Mi
                limits:
                  cpu: 100m
                  memory: 64Mi
```

Biểu thức `*/5 * * * *` trong `schedule` nghĩa là chạy **mỗi năm phút** theo `timeZone` đã khai báo. Khi thử nghiệm cần đủ quyền tạo CronJob/Job, image và phiên bản cluster hỗ trợ `timeZone`.

### 12.1. Triển khai

```bash
kubectl apply --dry-run=server -f cron-heartbeat.yaml
kubectl apply -f cron-heartbeat.yaml

kubectl -n job-retry-lab get cronjob heartbeat
kubectl -n job-retry-lab describe cronjob heartbeat

kubectl -n job-retry-lab get jobs --watch
```

Có thể phải chờ đến lịch tiếp theo để thấy Job mới. Lịch cron là **điều khiển theo thời gian**, không có bảo đảm Job sẽ được tạo đúng mili-giây hoặc sẽ luôn chạy chính xác một lần trong mọi điều kiện.

### 12.2. Chạy thủ công một lần từ template CronJob

Để thử ngay mà không cần đợi lịch:

```bash
kubectl -n job-retry-lab create job heartbeat-manual \
  --from=cronjob/heartbeat

kubectl -n job-retry-lab wait \
  --for=condition=complete job/heartbeat-manual --timeout=120s

kubectl -n job-retry-lab logs job/heartbeat-manual -c task
```

Lệnh `kubectl create job ... --from=cronjob/...` tạo **một Job độc lập từ jobTemplate**, không phải thao tác “kích hoạt một lần chạy lịch” trong logic concurrency của CronJob. Vì thế nó có thể chạy cùng lúc Job được CronJob tạo và **không được bảo vệ bởi `concurrencyPolicy: Forbid` như một Job do lịch đó quản lý**.

Đây là chi tiết rất quan trọng nếu jobTemplate thực hiện giao dịch hoặc ghi dữ liệu.

### 12.3. Nhìn kết quả theo từng Job

```bash
kubectl -n job-retry-lab get cronjobs
kubectl -n job-retry-lab get jobs
kubectl -n job-retry-lab get pods -o wide
kubectl -n job-retry-lab get events --sort-by=.lastTimestamp
```

Để xem log của **một lần chạy có tên rõ ràng**, lấy Job name và Pod name tương ứng, không dùng log CronJob như thể đó là một Pod.

### 12.4. Tạm dừng CronJob khi cần thay đổi an toàn

```bash
kubectl -n job-retry-lab patch cronjob heartbeat \
  --type=merge -p '{"spec":{"suspend":true}}'
```

Hoặc sửa manifest:

```yaml
spec:
  suspend: true
```

`spec.suspend: true` ngăn CronJob lên lịch các Job mới theo cơ chế controller, **không tự dừng các Job đang chạy**. Khi bật lại, các lịch bị lỡ có thể được xem xét theo `startingDeadlineSeconds` và chính sách liên quan; cần đánh giá khả năng xuất hiện một loạt Job sau unsuspend nếu không đặt giới hạn thích hợp.

### 12.5. Lịch sử và TTL

CronJob có:

```yaml
successfulJobsHistoryLimit: 2
failedJobsHistoryLimit: 2
```

Các giá trị này điều khiển **số Job đã kết thúc** được CronJob giữ lại theo chính sách lịch sử. Chúng không giới hạn số Pod đang chạy, không bảo đảm log tồn tại lâu dài và không tự xóa kết quả nghiệp vụ.

`ttlSecondsAfterFinished` trong `jobTemplate.spec` là một cơ chế dọn Job sau khi terminal khác; nếu dùng cả hai, cần thiết kế retention/observability rõ ràng để không mất bằng chứng thất bại trước khi được thu thập.

---

## 13. Tại sao phải thiết kế at-least-once và idempotency?

Job controller và CronJob controller thực hiện reconciliation trên cluster phân tán. Trong những hoàn cảnh như lỗi node, gián đoạn API hoặc process bị kết thúc sau khi ghi dữ liệu, một **công việc logic có thể bị thực thi nhiều lần**.

Với CronJob, Kubernetes cũng cảnh báo cần thiết kế tác vụ **idempotent** vì trong một số điều kiện có thể có hơn một Job được tạo hoặc không có Job nào được tạo cho một lịch cụ thể.

### 13.1. Tình huống trùng tác vụ

Giả sử Job gửi hóa đơn:

```text
Attempt 1:
  ├── đọc invoice #123
  ├── gọi API gửi hóa đơn → thành công
  └── container crash trước khi ghi lại "sent"

Job controller:
  └── retry

Attempt 2:
  ├── đọc invoice #123
  └── gọi API gửi hóa đơn → hóa đơn gửi lần hai
```

Từ góc nhìn Kubernetes, attempt 1 **thất bại** vì process không trả kết quả thành công. Nhưng từ góc nhìn nghiệp vụ, side effect đã xảy ra.

Nếu chỉ tăng/giảm `backoffLimit`, bạn **không khử được** tình huống này.

### 13.2. Các cơ chế bảo vệ

| Cơ chế | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Idempotency key | Cùng một công việc logic dùng một khóa ổn định | `invoice:123:send:v1` |
| Unique constraint | Database từ chối ghi trùng cùng danh tính | `UNIQUE(invoice_id, operation)` |
| Upsert có điều kiện | Chạy lại không tạo record trùng | `INSERT ... ON CONFLICT ...` |
| Transaction | Ghi trạng thái và dữ liệu có tính nguyên tử trong phạm vi DB | Cập nhật trạng thái chỉ sau khi commit |
| Outbox/inbox pattern | Gắn message với trạng thái giao dịch và deduplicate | Consumer ghi message ID đã xử lý |
| Lease/lock | Ngăn nhiều worker xử lý cùng mục tiêu một cách cạnh tranh | Distributed lock có TTL/fencing token |
| Checkpoint | Tiếp tục từ phần đã hoàn thành | Ghi offset hoặc processed shard |
| Compensation | Phục hồi khi side effect không thể hoàn tác bằng rollback đơn giản | Hủy thanh toán theo nghiệp vụ |
| Dead-letter queue | Cô lập công việc không thể retry tự động | Hàng lỗi để con người kiểm tra |

**Chỉ lưu “đang chạy” trong memory của container là không đủ**, vì Pod mới không có memory/`emptyDir` của Pod cũ. Khóa và trạng thái cần lưu ở nơi bền vững, có concurrency semantics phù hợp.

### 13.3. Mô hình idempotency key minh họa

```text
logical_job_id = "report:2026-11-29:region-HCM"

Attempt đầu:
  claim(logical_job_id)
  xử lý và lưu kết quả
  mark_complete(logical_job_id)
  exit 0

Attempt retry:
  đọc trạng thái logical_job_id
  nếu đã complete → không làm lại side effect → exit 0
  nếu chưa → xử lý tiếp có khóa/transaction/checkpoint
```

Đây là **pseudo-code thiết kế**. Nếu hai attempt chạy đồng thời, thao tác `claim` phải dùng atomic compare-and-set, unique constraint, lease và fencing phù hợp; thao tác đọc rồi ghi rời rạc có race condition.

Nếu side effect ở hệ thống bên ngoài không hỗ trợ transaction với database của bạn, cần idempotency API của bên ngoài hoặc outbox/compensation; không thể đơn giản tuyên bố exactly-once từ Kubernetes.

### 13.4. Retry có thể tồn tại ở nhiều tầng

```mermaid
flowchart TD
    CR["CronJob tạo lần chạy"] --> JOB["Job controller"]
    JOB --> POD["Pod / container"]
    POD --> APP["Ứng dụng"]
    APP --> CLIENT["HTTP/DB client có retry nội bộ"]
    CLIENT --> DEP["Dependency"]
    DEP -->|"Lỗi tạm thời"| CLIENT
    APP -->|"exit non-zero"| POD
    POD -->|"Pod/container retry"| JOB
    JOB -->|"Lịch kế tiếp do CronJob"| CR
```

Nếu mỗi tầng retry 5 lần, tổng số request tới dependency có thể tăng rất mạnh khi outage. Hãy đặt **retry budget đầu-cuối**, exponential backoff với jitter, timeout, circuit breaker và idempotency phù hợp. Không để CronJob mỗi phút tạo Job mới trong khi Job cũ retry hàng giờ nếu tác vụ không chịu được concurrency.

---

## 14. Failure modes: khi nào cần retry và khi nào phải dừng?

### 14.1. Lỗi hạ tầng tạm thời

Ví dụ:

- Một Pod bị evict vì node pressure.
- Node mất kết nối rồi workload được tạo lại.
- DNS hoặc Service tạm không phục vụ.
- Backend trả 503 trong một lần failover ngắn.

Có thể retry với backoff nếu tác vụ **an toàn khi chạy lại**. Nếu lỗi do quota hoặc node thiếu capacity kéo dài, retry Job không tự tạo capacity; cần xử lý scheduler/autoscaler.

### 14.2. Lỗi ứng dụng vĩnh viễn

Ví dụ:

- Đầu vào CSV sai schema.
- Migration script không tương thích version.
- Quyền API thiếu và không thể tự cấp.
- Object không tồn tại vì tên sai.
- Logic code luôn ném exception với cùng input.

Những lỗi này nên có exit code/condition rõ, `podFailurePolicy` fail fast khi phù hợp và cảnh báo đến người chịu trách nhiệm. Tăng `backoffLimit` chỉ lặp nguyên nhân.

### 14.3. Lỗi tài nguyên

| Tình trạng | Bằng chứng | Hành động |
| --- | --- | --- |
| `OOMKilled` | `lastState.terminated.reason` | Xem peak memory, heap, limits và sizing |
| CPU throttling | Metrics node/container, thời gian chạy tăng | Điều chỉnh requests/limits, tối ưu code |
| `FailedScheduling` | Pod Events | Taints, affinity, requests, quota và capacity |
| `FailedMount` | Pod Events | PVC, CSI, topology và quyền volume |
| `ImagePullBackOff` | Pod Events | Registry/digest/secret/network |
| Disk full | App logs, node condition, volume metrics | Dung lượng, cleanup đúng chỗ, storage |
| `DeadlineExceeded` | Job condition/reason | Xem workload latency, backoff và active deadline |

Không biến `backoffLimit` thành “nút giải quyết mọi lỗi”. Mỗi tầng có cơ chế phục hồi riêng.

### 14.4. Lỗi do signal hoặc termination

Khi Pod bị terminate, process có thể nhận SIGTERM và cần thời gian hoàn tất/flush/checkpoint. Nếu không hoàn tất trước `terminationGracePeriodSeconds`, kubelet có thể buộc kết thúc. Nếu Job sau đó retry, phần công việc chưa được checkpoint có thể lặp lại.

Thiết kế tốt cần:

- Handle SIGTERM và ngừng lấy task mới.
- Ghi checkpoint hoặc trả công việc vào queue theo semantics phù hợp.
- Cho worker đủ grace period nhưng không vô hạn.
- Bảo vệ side effects bằng idempotency.
- Quan sát Pod `deletionTimestamp` và Events khi điều tra duplicate.

---

## 15. Quan sát Job đúng cấp: Job status, Pod và log

### 15.1. Các trường Job cần đọc

```bash
kubectl -n job-retry-lab get jobs
kubectl -n job-retry-lab describe job fail-never
kubectl -n job-retry-lab get job fail-never -o yaml
```

Các trường trạng thái thường gặp:

```yaml
status:
  active: 0
  succeeded: 0
  failed: 3
  startTime: "..."
  conditions:
    - type: Failed
      status: "True"
      reason: BackoffLimitExceeded
```

Đây là **mẫu minh họa**, không phải cam kết Job có `failed: 3` hay đầy đủ trường tại mọi thời điểm. Số liệu còn phụ thuộc controller, restartPolicy, podFailurePolicy, TTL và cách Pod kết thúc.

- `active`: Pod đang hoạt động theo quan sát Job.
- `succeeded`: số Pod hoàn tất thành công theo điều kiện đếm.
- `failed`: số Pod thất bại được ghi nhận.
- `conditions`: Job `Complete` hoặc `Failed` cùng reason/message có ý nghĩa.
- `startTime` là mốc Job bắt đầu; `completionTime` được ghi cho Job hoàn thành thành công khi thích hợp. Đừng dựa vào hai trường này thay một hệ thống tracing công việc nghiệp vụ.

### 15.2. Gắn Pod với đúng Job

Đối với Kubernetes hiện đại, Job thường đặt các label như:

```text
batch.kubernetes.io/job-name=<job-name>
batch.kubernetes.io/controller-uid=<job-uid>
```

Quan sát:

```bash
kubectl -n job-retry-lab get pods --show-labels
kubectl -n job-retry-lab get pods \
  -l batch.kubernetes.io/job-name=fail-never
```

Cần nhớ các label legacy và hành vi cụ thể có thể khác theo version. **Job UID** hữu ích hơn tên nếu một Job cũ bị xóa và tạo một Job mới trùng tên ở thời điểm khác.

### 15.3. Đọc tất cả attempt thay vì một Pod tùy ý

Quy trình điều tra:

1. `get jobs` tìm Job Failed.
2. `describe job` xem backoff, deadline và Events controller.
3. `get pods -l ...` tìm **tất cả Pod attempts** liên quan.
4. `describe pod` để biết Node, image, exit code, restartCount, Eviction/OOM.
5. `logs POD -c worker --timestamps`, dùng `--previous` với OnFailure.
6. So sánh correlation ID và output nghiệp vụ ngoài cluster.
7. Sau khi biết nguyên nhân, sửa source rồi tạo lần chạy mới theo runbook.

Cần tập trung log để giữ bằng chứng sau TTL/history cleanup; Kubernetes không phải hệ thống lưu log dài hạn mặc định.

### 15.4. Đừng chỉ nhìn `kubectl get cronjob`

CronJob có thể được hiển thị với `ACTIVE=0`, `LAST SCHEDULE`, `SUSPEND`, nhưng điều đó **không nói tất cả các Job lịch trước đều thành công**. Phải liệt kê Job child và điều kiện terminal, hoặc dùng metrics/alert:

```bash
kubectl -n job-retry-lab get cronjobs
kubectl -n job-retry-lab get jobs
kubectl -n job-retry-lab describe cronjob heartbeat
```

CronJob lịch mới có thể tiếp tục chạy sau một Job thất bại; giám sát ở cấp CronJob **và từng Job**.

---

## 16. Troubleshooting theo triệu chứng

| Triệu chứng | Ưu tiên kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Job `0/1`, Pod `Pending` | Scheduler/Events | Requests, quota, node selector, taints, affinity |
| `ImagePullBackOff` | Image/registry | Tag, digest, imagePullSecrets, node network |
| `CreateContainerConfigError` | Config/Secret/volume | Key, EnvFrom, Secret tồn tại, admission |
| Pod liên tục `CrashLoopBackOff` với `OnFailure` | Logs hiện tại và `--previous` | Exit code, lỗi code, config, backoff |
| Nhiều Pod `Failed` với `Never` | Các attempt Pod | So exit code, node, dữ liệu đầu vào |
| Job `Failed` với `BackoffLimitExceeded` | `spec.backoffLimit`, Pod statuses | Phân loại transient/permanent, sửa nguyên nhân |
| Job `Failed` với `DeadlineExceeded` | `activeDeadlineSeconds`, duration | Giảm runtime hoặc tăng deadline có cơ sở |
| Pod `OOMKilled` | Memory peak/limits | Tối ưu workload, sizing, heap |
| Job `Complete` nhưng báo cáo trống | Logic ứng dụng/artifact | Exit code sai ngữ nghĩa, path/output, storage |
| Job chạy lại tạo dữ liệu trùng | Idempotency/transaction | Unique key, outbox, checkpoint, dedup |
| CronJob không có lịch mới | `schedule`, timeZone, suspend, starting deadline | `describe cronjob`, controller, policies |
| Có nhiều Job đồng thời | `concurrencyPolicy`, manual Jobs, nhiều CronJobs | Xác định nguồn chạy, lock nghiệp vụ nếu cần |
| `Forbid` làm bỏ lỡ lịch | Job trước chạy lâu | Xem cadence, deadline, capacity, queue |
| CronJob bật lại tạo nhiều Job | Unsuspend, missed schedules | Dừng/suspend có kế hoạch, starting deadline |
| Job biến mất trước khi debug | TTL/history cleanup | Tăng retention hợp lý, thu log/metrics tập trung |
| `podFailurePolicy` bị API từ chối | Version/schema/restartPolicy | Kiểm tra `Never`, rule syntax, API support |
| Job `Failed` nhưng Pod vẫn `Terminating` | Thời điểm đánh giá controller và finalization | Chờ status terminal/cleanup, xem version và events |

### 16.1. Luồng chẩn đoán ngắn

```mermaid
flowchart TD
    A["Job chưa Complete?"] --> B{"Pod đã được tạo/chạy?"}
    B -->|Chưa| C["API/Quota/Scheduler/Admission/Pod Events"]
    B -->|Có| D{"Container đã bắt đầu?"}
    D -->|Chưa| E["Image, Config, Volume, Node"]
    D -->|Có| F{"Exit code 0?"}
    F -->|Có| G["Kiểm tra completions và output nghiệp vụ"]
    F -->|Không| H["Đọc logs, lastState, reason"]
    H --> I{"Lỗi transient và retry an toàn?"}
    I -->|Có| J["Retry có budget, backoff, deadline, idempotency"]
    I -->|Không| K["Fail fast/alert/sửa dữ liệu hoặc code"]
    J --> L["Kiểm tra backoffLimit và activeDeadlineSeconds"]
    K --> L
```

### 16.2. Tình huống: `OnFailure` bị restart liên tục

Triệu chứng:

```text
Pod job-abc  STATUS=CrashLoopBackOff  RESTARTS=5
```

Không nhất thiết có năm Pod Failed. Xem `restartCount`, `--previous` và Job condition. Nếu lỗi luôn do cùng đầu vào, tốt hơn sửa nguyên nhân và có policy fail-fast, không kéo dài vòng restart bằng cách tăng ngưỡng mù.

### 16.3. Tình huống: CronJob có `Forbid` nhưng vẫn có hai thao tác chạy trùng

Kiểm tra xem:

- Job thứ hai được tạo bởi **CronJob khác**?
- Ai đó chạy `kubectl create job --from=cronjob/...` thủ công?
- Có retry Pod của Job cũ cùng làm lại dữ liệu?
- Job đã báo Complete trước khi side effect bên ngoài thực sự kết thúc?
- Có hai hệ thống scheduler ngoài Kubernetes cũng đang thực thi cùng tác vụ?

`Forbid` không cung cấp một distributed lock cho toàn bộ hệ thống. Dữ liệu phải được bảo vệ bởi idempotency/locking tại nơi thực hiện nghiệp vụ.

---

## 17. Chiến lược vận hành theo loại công việc

### 17.1. Batch đọc-only hoặc tính toán thuần

Ví dụ tính checksum, dựng báo cáo rồi ghi artifact có tên duy nhất. Có thể chọn `restartPolicy: Never` để giữ Pod attempts rõ ràng, `backoffLimit` vừa đủ cho lỗi tạm thời và deadline theo SLA.

Nếu output chưa được ghi, retry có thể tạo artifact trùng; nên ghi vào temporary location rồi **atomic publish** khi được hỗ trợ hoặc dùng unique constraint trên danh tính báo cáo.

### 17.2. Tác vụ thay đổi dữ liệu

Ví dụ cập nhật trạng thái đơn hàng, xóa dữ liệu hết hạn, gửi thông báo:

- Mã ứng dụng phải chống lặp theo logical task ID.
- Giới hạn concurrency vì hai Job có thể chạy đồng thời.
- Có audit log cho bản ghi đã cập nhật.
- Lỗi không thể tự phục hồi phải vào trạng thái cần xử lý riêng.
- Sử dụng `podFailurePolicy` theo exit code nếu phù hợp.
- Không coi Job `Complete` là bằng chứng mọi record đã được xử lý nếu ứng dụng không xác minh.

### 17.3. Migration database

Database migration thường cần:

- Một workflow có **lock/leader election** hoặc cơ chế serializing đáng tin.
- Kiểm tra schema version và tương thích app cũ/mới.
- Backup và restore test.
- Deadline, retry, log và rollback/fail-forward plan.
- Cẩn trọng với việc CronJob tạo một bản migration mới hằng ngày hoặc hai môi trường trỏ cùng database.

Không nên đặt migration không idempotent trong init container của mọi Pod Deployment; mỗi replica có thể chạy lại migration khi Pod được tạo lại.

### 17.4. Công việc rất dài

Với batch cần hàng giờ:

- `activeDeadlineSeconds` phải phù hợp SLA và dữ liệu thực.
- Có checkpoint/resume, tránh phải xử lý từ đầu khi node lỗi.
- Theo dõi progress riêng; Pod `Running` chưa chắc có tiến độ.
- Xem `parallelism`, Indexed Job hoặc queue-based workers nếu có thể phân shard.
- Không tăng số Pod để “nhanh hơn” nếu dependency bị rate limit hoặc transactional contention.

### 17.5. CronJob với lịch gần nhau

Nếu tác vụ đôi khi chạy 20 phút nhưng lịch mỗi 5 phút, cấu hình:

- `Allow`: nhiều Job chồng nhau, dễ trùng dữ liệu.
- `Forbid`: bỏ lỡ một số lịch, cần quyết định business chấp nhận không.
- `Replace`: việc cắt ngang job cũ có thể gây dở dang/duplicate.

Giải pháp có thể là đổi cadence, tối ưu công việc, chia shard, dùng hàng đợi và worker, hoặc cơ chế lock/checkpoint. Không có một `concurrencyPolicy` tốt cho mọi tình huống.

---

## 18. Checklist release và quan sát production

### 18.1. Trước khi áp dụng Job/CronJob

| Hạng mục | Cần xác nhận |
| --- | --- |
| **Context/namespace** | Đúng cluster, không áp dụng nhầm production |
| **Scope công việc** | Một lần hay theo lịch, có phù hợp Job/CronJob? |
| **Exit code** | `0` chỉ khi nghiệp vụ hoàn thành đúng; mã lỗi phân loại rõ |
| **Restart policy** | `Never` hay `OnFailure` theo nhu cầu debug/retry |
| **Retry budget** | `backoffLimit` hợp lý, không gây retry storm |
| **Deadline** | Job `activeDeadlineSeconds`; CronJob `startingDeadlineSeconds` |
| **Idempotency** | Logical key/transaction/unique constraint/checkpoint |
| **Concurrency** | CronJob `Allow`/`Forbid`/`Replace` và lock ngoài nếu cần |
| **Resources** | CPU/memory/storage phù hợp, tránh OOM/eviction |
| **Scheduling** | Quota, taints, node/pool, volume topology |
| **Security** | ServiceAccount/RBAC, Secret, image digest, security context |
| **Monitoring** | Job Failed, missed schedule, runtime, count retry, output checks |
| **Cleanup** | TTL/history phù hợp với log retention và audit |
| **Recovery** | Chạy lại theo Job identity mới, không lặp side effect |
| **Time zone** | `schedule`, `timeZone`, DST và ngày lễ nếu nghiệp vụ phụ thuộc |

### 18.2. Alert ở đúng tín hiệu

Chỉ alert “Pod restart” có thể chưa đủ hoặc gây nhiễu. Nên theo dõi:

- Số Job `Failed` hoặc quá deadline.
- Job chưa hoàn tất quá thời gian bình thường.
- CronJob **không tạo Job** trong khoảng lịch mong đợi.
- CronJob active quá lâu hoặc lịch bị miss.
- Lỗi phân loại theo exit code.
- Retry counts, failed Pod counts, OOM và scheduling failures.
- Kết quả nghiệp vụ: số record xử lý, file xuất ra, đối soát và độ mới dữ liệu.

Các metric phụ thuộc stack quan sát, ví dụ kube-state-metrics và application metrics nếu có. Không giả định `kubectl top` hoặc Prometheus luôn được cài trong mọi cluster.

### 18.3. Cách thay đổi an toàn

Khi sửa `jobTemplate` của CronJob, thay đổi đó ảnh hưởng **các Job được tạo sau đó**, không tự thay Pod template của các Job đã tồn tại. Nếu một Job hiện tại có lỗi, bạn có thể cần suspend CronJob, xác định active Jobs, phân loại side effect rồi quyết định sửa/retry theo runbook.

Một Job đã hoàn tất/thất bại không phải Deployment có thể rollout lại image tại chỗ. Muốn chạy logic mới, hãy tạo một lần chạy mới với định danh rõ, kiểm tra idempotency và quyền truy cập kết quả cũ.

---

## 19. Dọn dẹp phòng lab

Đầu tiên tạm dừng CronJob để tránh sinh Job mới trong lúc kiểm tra:

```bash
kubectl -n job-retry-lab patch cronjob heartbeat \
  --type=merge -p '{"spec":{"suspend":true}}'
```

Kiểm tra mọi thứ trong namespace:

```bash
kubectl config current-context
kubectl -n job-retry-lab get cronjobs
kubectl -n job-retry-lab get jobs
kubectl -n job-retry-lab get pods -o wide
kubectl -n job-retry-lab get persistentvolumeclaims
```

Nếu chỉ muốn xóa những ví dụ có tên đã biết:

```bash
kubectl -n job-retry-lab delete cronjob heartbeat
kubectl -n job-retry-lab delete job \
  once-ok fail-never fail-onfailure fail-fast heartbeat-manual
```

Một số Job theo lịch có **tên sinh động** và có thể còn tồn tại. Không dùng glob/xóa tất cả Job trong namespace chung khi chưa xác nhận phạm vi. Xóa Job thường kéo theo xóa Pod phụ thuộc theo cơ chế garbage collection, có độ trễ và phụ thuộc deletion propagation policy.

Nếu namespace `job-retry-lab` **chỉ dành cho bài này**, không có người khác sử dụng hoặc dữ liệu cần giữ:

```bash
kubectl delete namespace job-retry-lab
```

Lệnh này xóa mọi tài nguyên namespaced trong namespace, kể cả những loại không xuất hiện trong `kubectl get all`. Không chạy trên production hoặc namespace chia sẻ. Dữ liệu ở storage ngoài cluster, object store hoặc database **không tự được hoàn tác** chỉ vì Job/Pod đã bị xóa.

---

## 20. Các nhầm lẫn phổ biến

**“`restartPolicy: Never` nghĩa là Kubernetes không retry công việc.”**  
Sai. Nó nghĩa là kubelet không restart container đã kết thúc trong **cùng Pod** chỉ vì process lỗi; Job controller vẫn có thể tạo Pod attempt mới nếu cấu hình cho phép.

**“`OnFailure` đảm bảo chỉ có một Pod trong toàn bộ vòng đời Job.”**  
Sai. Container có thể restart trong Pod, nhưng node failure, eviction hoặc các sự kiện khác vẫn có thể dẫn đến Pod mới.

**“`backoffLimit: 3` luôn có đúng ba Pod.”**  
Sai. `backoffLimit` là ngưỡng retry/failure theo logic controller, không phải số Pod cố định. `OnFailure` có thể tính container restart thay vì một Pod terminal trên mỗi lần.

**“Tăng `backoffLimit` sẽ chữa `ImagePullBackOff`.”**  
Sai. Image không tải được cần sửa reference, registry, credential hoặc node network.

**“Job `Complete` nghĩa là output nghiệp vụ chắc chắn đúng.”**  
Sai. Kubernetes dựa vào exit code và các điều kiện completion; ứng dụng phải kiểm tra transaction/artifact thực tế.

**“CronJob `Forbid` đảm bảo không bao giờ có hai lần chạy nghiệp vụ.”**  
Sai. Nó áp dụng trong phạm vi các Job do cùng CronJob quản lý; manual Job, CronJob khác và retry vẫn cần idempotency hoặc lock.

**“`startingDeadlineSeconds` là thời gian tối đa một Job được chạy.”**  
Sai. Đó là ngưỡng bắt đầu trễ của lịch CronJob; `activeDeadlineSeconds` mới giới hạn thời gian hoạt động của Job.

**“Lỗi tạm thời có thể retry mà không lo tác động phụ.”**  
Sai. Một attempt có thể đã ghi side effect trước khi thất bại. Idempotency là trách nhiệm của hệ thống nghiệp vụ.

**“Có thể sửa command của Job Failed rồi `apply` để rerun.”**  
Không theo mô hình thông thường. Pod template của Job phần lớn immutable và trạng thái terminal không tự reset; hãy tạo lần chạy mới theo quy trình.

**“Có TTL cleanup thì không cần logging tập trung.”**  
Sai. TTL dọn object Kubernetes; log cục bộ và bằng chứng lỗi có thể biến mất trước khi điều tra.

**“CronJob mỗi phút sẽ luôn chạy chính xác một lần vào từng phút.”**  
Sai. Schedule là nỗ lực best-effort của controller phân tán; có thể miss hoặc tạo hơn một Job trong tình huống nhất định. Cần idempotency và monitoring.

---

## 21. Câu hỏi tự kiểm tra

**1. Job khác Deployment thế nào về mục tiêu vòng đời?**  
Job hướng đến hoàn thành công việc hữu hạn; Deployment duy trì Pod phục vụ liên tục theo replica và template.

**2. Với Job, `restartPolicy: Always` có hợp lệ không?**  
Không. Pod template của Job dùng `Never` hoặc `OnFailure` theo schema.

**3. `Never` có đồng nghĩa không bao giờ chạy lại code không?**  
Không. Job controller có thể tạo Pod mới để retry sau khi Pod trước thất bại.

**4. `OnFailure` có giúp nhìn thấy mọi attempt dưới dạng Pod Failed riêng không?**  
Không. Kubelet có thể restart container trong cùng Pod, tăng `restartCount`.

**5. Vì sao `backoffLimit` khác `parallelism`?**  
`backoffLimit` giới hạn failure/retry; `parallelism` điều khiển số Pod đồng thời mong muốn.

**6. Job có `backoffLimit: 6` nhưng `activeDeadlineSeconds: 30`. Vì sao Job vẫn có thể Failed sau 30 giây?**  
Deadline hoạt động độc lập và có thể đến trước khi sử dụng hết retry budget.

**7. Khi Job Failed vì exit 42 là dữ liệu sai vĩnh viễn, nên dùng cơ chế gì?**  
Thiết kế exit code ổn định và cân nhắc `podFailurePolicy` với `FailJob`, dùng `restartPolicy: Never`, cùng alert/quarantine.

**8. `kubectl logs job/...` có chắc hiển thị tất cả Pod attempts không?**  
Không. Cần liệt kê Pod theo label/UID của Job và lấy logs từng attempt hoặc dùng hệ thống log tập trung.

**9. CronJob `Forbid` có ngăn một manual Job từ template chạy cùng lúc không?**  
Không đảm bảo. Manual Job không phải một lịch chạy được controller CronJob quản lý như các Job do nó tạo.

**10. `startingDeadlineSeconds` và `activeDeadlineSeconds` khác nhau thế nào?**  
Một trường giới hạn việc bắt đầu lịch trễ của CronJob, trường kia giới hạn thời gian chạy Job.

**11. Một Job gửi email thành công rồi crash trước khi `exit 0`; retry có thể gây gì?**  
Có thể gửi lại email. Cần idempotency key/transaction/outbox hoặc API dedup.

**12. Với Indexed Job, `backoffLimitPerIndex` có ích gì?**  
Cho phép đánh giá retry/thất bại theo từng completion index, thay vì chỉ logic toàn Job theo cách truyền thống.

**13. Khi CronJob bị suspend, những Job đang chạy có tự dừng không?**  
Không. Suspend ngăn lịch tạo Job mới theo controller; active Job cần được quản lý riêng.

**14. Pod `Pending` vì `Insufficient memory`; tăng backoff có hiệu quả không?**  
Không. Cần capacity/resources/quota/scheduling; retry ứng dụng không giải quyết việc Pod chưa có node.

**15. Vì sao không nên dựa hoàn toàn vào số `Job.status.failed` để đo retry của `OnFailure`?**  
Vì retry có thể diễn ra bằng container restart trong Pod đang active; cần xem `restartCount` và conditions.

**16. Khi nào việc dùng `ttlSecondsAfterFinished` có hại cho troubleshooting?**  
Khi TTL dọn Job/Pod trước khi log và trạng thái được thu thập/điều tra.

**17. Nếu CronJob tạo hai Job cho cùng khoảng thời gian, điều gì bảo vệ dữ liệu?**  
Idempotency key, unique constraint, transaction/locking hoặc dedup ở tầng nghiệp vụ; không phải CronJob scheduler.

**18. Tại sao sửa `jobTemplate` không tự nâng image của Job đã tồn tại?**  
CronJob template áp dụng cho **Job tương lai**; Job hiện tại có Pod template và vòng đời riêng.

---

## 22. Tổng kết và quy trình vận hành đề xuất

| Câu hỏi | Khái niệm/cơ chế | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| Công việc đã hoàn thành? | Job conditions `Complete`/`Failed` | `get/describe job`, kết quả nghiệp vụ |
| Container lỗi sẽ được retry ở đâu? | `restartPolicy: Never` hoặc `OnFailure` | Số Pod Failed và container `restartCount` |
| Retry đến khi nào? | `backoffLimit`, `podFailurePolicy` | Lỗi, Events, Job conditions |
| Công việc không được chạy quá lâu? | `activeDeadlineSeconds` | Thời gian Job và reason DeadlineExceeded |
| Một Job cần mấy kết quả? | `completions`, `parallelism` | Succeeded/active và output theo shard |
| Một shard được thử lại bao nhiêu? | Indexed Job, `backoffLimitPerIndex` | Index failed/completed, version support |
| Lịch tiếp theo được tạo khi nào? | CronJob `schedule`, `timeZone` | CronJob describe, Job creation timestamps |
| Lịch cũ đang chạy thì sao? | `concurrencyPolicy` | Active Jobs và chính sách |
| Lịch bị lỡ có còn chạy không? | `startingDeadlineSeconds` | Missed schedule/Events |
| Giữ bản ghi bao lâu? | Job TTL, CronJob history limits | Job/Pod còn tồn tại, log retention |
| Tránh ghi dữ liệu trùng thế nào? | Idempotency, transaction, lock, checkpoint | Audit log và logical job ID |
| Khi nào retry là sai? | Permanent error, bug, OOM, quota, image failure | Exit code, Pod status, dependency |
| Sửa lỗi và chạy lại thế nào? | Tạo lần chạy mới có kiểm soát | Định danh mới, dữ liệu đã xử lý, rollback plan |

**Nguyên tắc cốt lõi:** `restartPolicy` quyết định xử lý container bị lỗi **trong Pod**; `backoffLimit` đặt ngưỡng retry/failure **ở cấp Job**; `CronJob` quyết định **lịch tạo những Job mới**. Ba cơ chế này không tự bảo đảm exactly-once execution hay an toàn dữ liệu. Khi triển khai batch trên Kubernetes, hãy thiết kế **exit code rõ ràng → idempotency → giới hạn retry/deadline → phân loại lỗi → quan sát từng attempt → kiểm chứng kết quả nghiệp vụ → dọn dẹp an toàn**.

### Tài liệu tham khảo

- [Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) — Job, retry/backoff, completions, deadlines.
- [CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/) — Schedule, concurrency policy và missed schedules.
- [Job API Reference](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/job-v1/) — `backoffLimit`, `podFailurePolicy`, Job conditions và spec.
- [CronJob API Reference](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/cron-job-v1/) — Lịch, jobTemplate, timeZone và history limits.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Container states và restart semantics.
- [Automatic Cleanup for Finished Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/) — TTL-after-finished controller.
- [Indexed Job for Parallel Processing](https://kubernetes.io/docs/tasks/job/indexed-parallel-processing-static/) — Completion indexes và phân chia công việc.
- [Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — Logs, describe và chẩn đoán container.
- [kubectl create job](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_job/) — Tạo Job từ template CronJob.
