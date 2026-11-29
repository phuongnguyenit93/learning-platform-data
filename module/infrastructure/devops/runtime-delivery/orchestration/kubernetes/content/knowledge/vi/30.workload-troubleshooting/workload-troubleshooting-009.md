# Job hoặc CronJob không chạy, chạy trùng hoặc không hoàn tất

Một CronJob gửi hóa đơn lúc 02:00 nhưng có hôm không tạo Job. Hôm khác hai email giống nhau được gửi dù dashboard chỉ hiển thị một lần chạy. Một Job xử lý dữ liệu có Pod đã `Running` nhiều giờ, không có kết quả, rồi bất ngờ bị Kubernetes tạo Pod thay thế. Người vận hành phải phân biệt **lịch có kích hoạt không**, **Job có được tạo không**, **Pod có chạy không**, **process có kết thúc không** và **tác dụng phụ nghiệp vụ đã xảy ra bao nhiêu lần**.

Kubernetes Job và CronJob chủ yếu điều khiển **trạng thái mong muốn của workloads dạng batch**. CronJob lên lịch tạo Job; Job quản lý Pods đến khi đạt tiêu chí hoàn tất hoặc thất bại. Chúng **không mặc nhiên bảo đảm exactly-once execution** cho việc gửi email, chuyển tiền, cập nhật database hoặc gọi API bên ngoài. Retry, controller reconciliation, Pod termination, timeout mạng và việc ứng dụng không idempotent đều có thể làm một nghiệp vụ được thực hiện nhiều lần.

Bài thuộc chương **Chẩn đoán workload**, module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Theo phạm vi module, người học cần hiểu Kubernetes từ Pod, Deployment, Service đến networking, storage, scheduling, RBAC và autoscaling; triển khai, cập nhật, quan sát và khắc phục sự cố workload theo **trạng thái mong muốn** và **vận hành an toàn**. Phần này tập trung vào **runbook điều tra Job/CronJob không chạy, chạy trùng hoặc không hoàn tất**, với những phép thử vô hại trong namespace riêng.

**Kết quả học tập:** Sau bài học, bạn có thể:

1. Truy dấu `CronJob → Job → Pod → container process → tác dụng phụ ngoài cluster`.
2. Phân biệt `spec.schedule`, `timeZone`, `suspend`, `startingDeadlineSeconds`, `concurrencyPolicy` và số lịch đã bỏ lỡ.
3. Phân biệt trạng thái Job `active`, `succeeded`, `failed`, `conditions`, `Complete`, `Failed` với trạng thái Pod `Pending`, `Running`, `Succeeded`, `Failed`.
4. Chẩn đoán Job không có Pod do admission/RBAC/quota, Pod Pending do scheduler/PVC, Pod không start do image/volume và process không exit vì code/dependency.
5. Phân tích `backoffLimit`, `restartPolicy`, `activeDeadlineSeconds`, `parallelism`, `completions`, Indexed Jobs và Pod failure policy.
6. Giải thích vì sao `concurrencyPolicy: Forbid` không phải khóa phân tán cho mọi nguồn gửi Job, còn `Replace` không bảo đảm tác vụ cũ đã dừng trước khi tác vụ mới có tác dụng.
7. Áp **idempotency key**, transactional deduplication, lease/lock, external operation IDs và checkpointing để giảm tác động của chạy trùng.
8. Sử dụng `kubectl get/describe/logs/events` và metadata owner/selector/time để khoanh vùng đúng tầng.
9. Thiết kế giám sát về missed schedules, active quá lâu, Job failure, retry storms, queue age, business success và duplicate side effects.
10. Thực hành trên cluster thử nghiệm với **CronJob mặc định suspend**, Job tạo thủ công từ template, Job thất bại có kiểm soát và cleanup an toàn.

> **Nguyên tắc cốt lõi:** **Job Complete không mặc nhiên chứng minh nghiệp vụ thành công đúng một lần**, và **CronJob tạo đúng một Job không có nghĩa process/side effect chỉ thực hiện đúng một lần**. Hãy quan sát tầng Kubernetes song song với kết quả nghiệp vụ và thiết kế retry-safe ngay từ ứng dụng.

## 1. Sơ đồ đường điều khiển: ai chịu trách nhiệm việc gì?

~~~mermaid
flowchart TD
    CLOCK["Thời điểm theo cron expression + timezone"] --> CJ["CronJob controller"]
    CJ --> EL{"Có tạo Job theo suspend, deadline, concurrency?"}
    EL -->|Không| SKIP["Không có Job mới / schedule bị bỏ lỡ"]
    EL -->|Có| JOB["Job API object"]
    JOB --> JC["Job controller: Pods / completions / retries"]
    JC --> PC{"Pod create được API chấp nhận?"}
    PC -->|Không| FC["FailedCreate: RBAC/quota/admission"]
    PC -->|Có| POD["Pod object"]
    POD --> SCH{"Scheduler đặt được node?"}
    SCH -->|Không| PEND["Pending / FailedScheduling"]
    SCH -->|Có| KUBE["Kubelet + runtime"]
    KUBE --> PROCESS["Container: script / dependency / I/O"]
    PROCESS --> EXIT{"Process kết thúc?"}
    EXIT -->|Exit 0| SUCC["Pod Succeeded → Job success criteria"]
    EXIT -->|Nonzero / killed| FAIL["Pod Failed / container restart / Job backoff"]
    EXIT -->|Không exit| HANG["Running kéo dài; deadline hoặc can thiệp"]
    PROCESS --> SIDE["Database / email / payment / queue side effects"]
~~~

**Sơ đồ là mô hình điều tra**, không phải cam kết các controllers chỉ chạy đúng một lần hoặc theo thứ tự tuần tự tuyệt đối. Kubernetes có reconciliation loops, eventual consistency, deletion/termination grace periods, policy và provider-specific behavior.

### 1.1. CronJob không chạy và Job không chạy là hai lỗi khác nhau

| Quan sát | Tầng cần kiểm trước | Dữ liệu hỗ trợ |
| --- | --- | --- |
| Đến giờ nhưng không thấy Job nào được tạo | **CronJob controller/schedule** | CronJob YAML, `suspend`, `lastScheduleTime`, Events |
| Có Job nhưng không có Pods | **Job controller + Pod admission** | Job Events, `FailedCreate`, quota, Pod template |
| Pod tồn tại nhưng `Pending` | **Scheduler/storage/constraints** | Pod Events `FailedScheduling`/`FailedMount` |
| Pod `Waiting`/`ImagePullBackOff` | **Kubelet/runtime/registry** | Pod status/container waiting reason, Events |
| Pod `Running` lâu mà không thoát | **Ứng dụng/timeout/dependency** | Logs, traces, progress, network/storage signals |
| Pod thất bại, Job tạo Pod khác | **Job retries/backoff** | `restartPolicy`, `backoffLimit`, Pod histories |
| Job Complete nhưng email gửi hai lần | **Business side-effect semantics** | Idempotency ledger, DB/audit/external API IDs |
| Job đã kết thúc nhưng không thấy history | **TTL/history cleanup/retention** | CronJob history limits, TTL, central logs |

### 1.2. Desired state và thực tế ở nhiều lớp

~~~text
CronJob:
  spec.schedule = "*/5 * * * *"
  → mỗi mốc lịch có thể dẫn đến yêu cầu tạo Job.

Job:
  spec.completions = 1
  spec.parallelism = 1
  → controller tìm cách có một lần hoàn tất hợp lệ.

Pod:
  spec.restartPolicy = Never
  → container process thực thi; nếu thất bại, Job có thể tạo Pod khác.

Business:
  "Gửi email một lần cho đơn hàng X"
  → KHÔNG được Kubernetes tự bảo đảm chỉ vì completions=1.
~~~

Một Job có thể chạy lại sau Pod failure; một Pod có thể đã tác động database trước khi bị kill hoặc chưa kịp ghi trạng thái thành công. Kubernetes không biết nghiệp vụ “đã gửi email nhưng response/ACK mất”.

## 2. Phân biệt CronJob, Job, Pod và container lifecycle

### 2.1. CronJob là template và lịch tạo Job

Ví dụ:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: report-scheduler
  namespace: reports
spec:
  schedule: "15 2 * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 300
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 1
  jobTemplate:
    spec:
      backoffLimit: 2
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: registry.example.invalid/reports:1.0
              command: ["/app/report"]
~~~

Đây là **manifest minh họa**, image `registry.example.invalid` cố ý không dùng để chạy. `timeZone` cần được cluster/Kubernetes version hỗ trợ. CronJob sẽ tạo **Job API objects** từ `jobTemplate` theo lịch; mỗi Job sau đó tạo Pods.

### 2.2. Job không có lịch; nó điều khiển số completions

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: one-time-report
  namespace: reports
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: report
          image: registry.example.invalid/reports:1.0
          command: ["/app/report"]
~~~

Với `completions=1`, `parallelism=1` và không có chính sách đặc biệt, controller cố hoàn thành một Pod thành công; nhưng **số lần process có thể được thực thi lớn hơn một** do retries, lost Pods, deletion và edge conditions.

### 2.3. Các trường trạng thái phải đọc trong ngữ cảnh

~~~bash
kubectl -n <NAMESPACE> get cronjobs
kubectl -n <NAMESPACE> get jobs
kubectl -n <NAMESPACE> get pods

kubectl -n <NAMESPACE> get cronjob <CRONJOB_NAME> -o yaml
kubectl -n <NAMESPACE> get job <JOB_NAME> -o yaml
kubectl -n <NAMESPACE> describe job <JOB_NAME>
~~~

| Đối tượng | Trường đáng chú ý | Không nên suy diễn |
| --- | --- | --- |
| CronJob | `spec.schedule`, `timeZone`, `suspend`, `concurrencyPolicy` | Có lịch không nghĩa đã tạo Job |
| CronJob status | `lastScheduleTime`, `lastSuccessfulTime` (khi hỗ trợ), `active` | Thời điểm gần đây không chứng minh nghiệp vụ đúng |
| Job spec | `parallelism`, `completions`, `backoffLimit`, `activeDeadlineSeconds` | Một completion không có nghĩa chỉ một attempt |
| Job status | `active`, `succeeded`, `failed`, `conditions` | Số failed Pods không nhất thiết bằng số nghiệp vụ thất bại |
| Pod phase | `Pending`, `Running`, `Succeeded`, `Failed` | Running không tự xác nhận progress |
| Container status | `waiting`, `running`, `terminated`, exit code, restart count | Pod phase không đủ để biết root cause |

Kubernetes API versions mới có thể có thêm các **Job conditions** như `FailureTarget` hoặc `SuccessCriteriaMet` xuất hiện trước terminal `Failed`/`Complete` theo cơ chế tracking/termination; không tự coi một condition trung gian là tài nguyên đã cleanup xong.

### 2.4. OwnerReferences giúp nối Job về CronJob

Job do CronJob tạo thường có `metadata.ownerReferences` trỏ tới CronJob; Pod của Job thường gắn ownerReference tới Job và labels/selector để Job controller tìm Pods của mình.

~~~bash
kubectl -n <NAMESPACE> get jobs -o wide
kubectl -n <NAMESPACE> get job <JOB_NAME> \
  -o jsonpath='{.metadata.ownerReferences}{"\n"}'
kubectl -n <NAMESPACE> get pods -l job-name=<JOB_NAME> -o wide
~~~

Label `job-name` thường được gặp, còn các labels có prefix `batch.kubernetes.io/job-name`/`controller-uid` được dùng ở các phiên bản hiện đại. Đừng chỉ dựa một label truyền thống nếu plugin/version thay đổi. Khi cần chính xác, đọc **selector thực tế từ Job**:

~~~bash
kubectl -n <NAMESPACE> get job <JOB_NAME> \
  -o jsonpath='{.spec.selector}{"\n"}'
~~~

Việc xóa Job có thể khiến dependent Pods được garbage collected tùy propagation policy; đừng xóa Job production khi chưa kiểm dữ liệu và log retention.

## 3. Bắt đầu runbook với dữ liệu read-only, tránh can thiệp gây trùng

### 3.1. Thu thập incident facts trước khi sửa

~~~text
Cluster/context:
Namespace:
CronJob/Job name + UID:
Time window (UTC, timezone business):
Expected scheduled instant:
Actual Job creationTimestamp:
Desired completions/parallelism:
Pods, Node, container exit codes:
Side effect đã xảy ra? Có business operation ID không?
Rollout/config changes gần đây:
Pod/Job/CronJob events, logs, metrics/trace links:
~~~

Nếu dữ liệu chứa khách hàng, token hoặc thông tin sản xuất, không copy nguyên văn vào ticket/chat ngoài quy định; chỉ gửi identifier tối thiểu và log đã redact.

### 3.2. Bộ lệnh read-only tối thiểu

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get cronjobs,jobs,pods -o wide
kubectl -n <NAMESPACE> describe cronjob <CRONJOB_NAME>
kubectl -n <NAMESPACE> describe job <JOB_NAME>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl -n <NAMESPACE> get job <JOB_NAME> -o yaml
kubectl -n <NAMESPACE> get pods -l job-name=<JOB_NAME> -o wide
~~~

Nếu Job không tồn tại, `describe job` không thể chạy; hãy tập trung CronJob/schedule/controller events trước. Đọc `metadata.creationTimestamp` và `status.startTime/completionTime` khi có để phân biệt thời điểm **Job được tạo** với thời gian **Pod bắt đầu/hoàn tất**.

### 3.3. Đọc logs của đúng container và đúng attempt

~~~bash
kubectl -n <NAMESPACE> logs job/<JOB_NAME> \
  --all-containers=true --timestamps=true --tail=200

kubectl -n <NAMESPACE> logs pod/<POD_NAME> \
  -c <CONTAINER_NAME> --timestamps=true --tail=200

kubectl -n <NAMESPACE> logs pod/<POD_NAME> \
  -c <CONTAINER_NAME> --previous --timestamps=true --tail=200
~~~

`kubectl logs job/<JOB_NAME>` là tiện ích chọn Pod thuộc Job nhưng **không bảo đảm tự lấy toàn bộ attempts/Pods**; để điều tra retry phải xem Pods theo owner/selector và log từng Pod/container. `--previous` chỉ có ích khi container trong Pod có previous terminated instance còn log, không là kho lịch sử tất cả Pods hoặc Jobs.

### 3.4. Không làm ngay những việc có thể nhân đôi tác dụng phụ

Tránh:

- Chạy `kubectl create job ... --from=cronjob/...` để “thử” trên production khi Job có thể gửi email/thu tiền.
- Xóa Pod đang xử lý rồi để Job tự retry nếu chưa biết side effect đã commit.
- Chuyển `concurrencyPolicy` sang `Allow` khi đang có job trễ/chưa hoàn tất.
- Tăng `parallelism`/`backoffLimit` mù quáng.
- Đổi lịch CronJob nhiều lần để “kích hoạt nhanh” mà không tính missed schedules.
- Chạy một bản script thủ công ngoài Kubernetes với cùng operation ID.

**Trước khi retry thủ công, xác minh tính idempotent và tình trạng nghiệp vụ**, không chỉ xem Kubernetes Job có status Failed hay không.

## 4. Khi CronJob không tạo Job: lần lượt kiểm lịch, timezone và trạng thái

### 4.1. Cron expression là lịch theo phút, không phải interval giây

Ví dụ lịch theo năm trường:

~~~text
*     *     *     *     *
│     │     │     │     └── Ngày trong tuần
│     │     │     └──────── Tháng
│     │     └────────────── Ngày trong tháng
│     └──────────────────── Giờ
└────────────────────────── Phút

"*/5 * * * *"   → mỗi 5 phút
"0 * * * *"     → đầu mỗi giờ
"30 2 * * *"    → 02:30 mỗi ngày theo timeZone đã chọn
"0 0 * * 1"     → 00:00 vào thứ Hai theo timezone
~~~

Kubernetes CronJob dùng cú pháp cron chuẩn theo tài liệu và có hỗ trợ một số macro như `@daily`; **không dùng trường giây thứ sáu** hoặc giả định mọi extension từ Linux crontab/systemd timers được hỗ trợ. Kiểm dấu ngoặc kép cho `spec.schedule` trong YAML để tránh parser hiểu sai ký tự đặc biệt.

### 4.2. timeZone tường minh và hiện tượng DST

~~~yaml
spec:
  schedule: "30 2 * * *"
  timeZone: "Etc/UTC"
~~~

`spec.timeZone` dùng tên timezone IANA trên các phiên bản Kubernetes hỗ trợ; `Etc/UTC` làm lịch dễ kiểm soát hơn theo UTC. Nếu không khai báo `timeZone`, lịch có thể dựa theo timezone cục bộ của controller-manager theo behavior/version/config, **không mặc định đồng nghĩa timezone của developer hoặc cluster user**.

**Không đặt `TZ=...` hay `CRON_TZ=...` bên trong chuỗi `schedule`**: Kubernetes có thể từ chối kiểu khai báo này; hãy dùng `spec.timeZone` khi được hỗ trợ. Với vùng giờ có Daylight Saving Time (DST), “02:30 hằng ngày” có thể gặp mốc không tồn tại hoặc lặp trong chuyển giờ. Cần đánh giá schedule thực bằng UTC instants, timezone database và yêu cầu nghiệp vụ; nếu bắt buộc đúng một lần mỗi ngày nghiệp vụ, cần **business-day idempotency key** chứ không chỉ cron string.

### 4.3. `suspend: true` tạm ngăn tạo Jobs mới

~~~yaml
spec:
  suspend: true
~~~

Với CronJob bị suspend:

- Controller không tạo **Jobs mới** theo những lịch được suspend.
- Jobs **đã được tạo** trước đó vẫn có thể chạy; `suspend` của CronJob **không phải lệnh terminate các Jobs hiện hữu**.
- Các scheduled instants trong thời gian suspend có thể được tính là **missed schedules**.
- Khi đổi lại `suspend: false`, nếu không cấu hình `startingDeadlineSeconds` thích hợp, controller có thể lập lịch **những mốc bị lỡ** khá nhanh, tùy số lịch, time window và controller semantics.

**Không unsuspend CronJob production chỉ để “xem nó có chạy không”** khi tác vụ có side effect. Kiểm missed schedule window, số lượng Jobs active và idempotency trước khi mở lại.

### 4.4. startingDeadlineSeconds là cửa sổ được phép bắt đầu muộn

~~~yaml
spec:
  schedule: "*/5 * * * *"
  startingDeadlineSeconds: 120
~~~

Ý nghĩa khái quát: controller xét một lịch đã bị bỏ lỡ trong **cửa sổ tối đa 120 giây** sau thời điểm dự kiến, trước khi quyết định quá hạn và không tạo Job cho mốc đó. Đây là **độ trễ cho phép khi tạo Job**, **không phải timeout chạy Pod hoặc Job**.

Ví dụ:

~~~text
Scheduled instant:       10:00:00
Controller trở lại:      10:01:10  (trễ 70 giây)
startingDeadlineSeconds: 120
→ Mốc 10:00 có thể vẫn đủ điều kiện xem xét tạo Job.

Controller trở lại:      10:03:30  (trễ 210 giây)
startingDeadlineSeconds: 120
→ Mốc 10:00 thường đã quá hạn.
~~~

Đây là phép tính minh họa, còn việc controller xử lý nhiều missed schedules hoặc chính sách concurrency có thể ảnh hưởng kết quả thực. Controller kiểm tra lịch theo chu kỳ thay vì đúng từng giây; **đặt startingDeadlineSeconds dưới khoảng 10 giây có thể khiến CronJob không được schedule như mong đợi** trong cách triển khai controller phổ biến. Dùng một ngưỡng có ý nghĩa với SLO/latency và test trên version thực.

### 4.5. Quá nhiều missed schedules

CronJob controller có giới hạn xử lý khi phát hiện **quá nhiều lịch bị lỡ** (thường được tài liệu mô tả là hơn 100 missed schedules). Với CronJob chạy mỗi phút bị suspend/controller unavailable nhiều giờ, lịch bị lỡ có thể lớn; controller có thể **không tạo Job ngay** và ghi warning về quá nhiều missed starts.

Khi đặt `startingDeadlineSeconds`, cách tính missed window có thể được giới hạn từ thời điểm hiện tại trừ deadline thay vì tính từ lần được schedule gần nhất; đó là một công cụ kiểm soát backlog lịch, **không xóa yêu cầu nghiệp vụ cần replay data**. Trước khi sửa, kiểm controller logs/events, schedule, lastScheduleTime và deadline.

### 4.6. Thời gian controller-manager gián đoạn không có nghĩa lịch được bảo toàn 100%

Kubernetes CronJob là **best-effort scheduler**, không cam kết một Job chính xác cho mọi lần lịch chạy. Control plane outage, clock/timezone, API errors, leader failover hoặc reconcile delays có thể làm lịch bị bỏ lỡ hoặc trong một số điều kiện tạo Jobs gần nhau/không đúng mong đợi.

Nếu nghiệp vụ yêu cầu “báo cáo mỗi ngày không được sót ngày”, thiết kế **reconciliation trên business periods**: mỗi lần task chạy xử lý các periods chưa hoàn tất trong durable ledger, thay vì giả định controller đã tạo Job cho mọi phút/giờ.

### 4.7. Dấu vết thời gian để đối chiếu

~~~bash
kubectl -n <NAMESPACE> get cronjob <CRONJOB_NAME> \
  -o jsonpath='{.spec.schedule}{"\n"}{.spec.timeZone}{"\n"}'

kubectl -n <NAMESPACE> get cronjob <CRONJOB_NAME> \
  -o jsonpath='{.spec.suspend}{"\n"}{.spec.startingDeadlineSeconds}{"\n"}'

kubectl -n <NAMESPACE> get cronjob <CRONJOB_NAME> \
  -o jsonpath='{.status.lastScheduleTime}{"\n"}{.status.lastSuccessfulTime}{"\n"}'

kubectl -n <NAMESPACE> get jobs \
  --sort-by=.metadata.creationTimestamp
~~~

`lastScheduleTime` không phải bằng chứng ứng dụng đã thành công, và `lastSuccessfulTime` nếu có chỉ phản ánh Job success status chứ không biết external side effects. Một số cluster versions tạo annotation `batch.kubernetes.io/cronjob-scheduled-timestamp` trên Jobs do CronJob tạo để ghi scheduled instant, hữu ích khi phân biệt lịch dự kiến với createTimestamp; **không mặc định annotation này có ở mọi version/historical Job**.

## 5. concurrencyPolicy: ngăn chồng lịch cùng CronJob nhưng không tạo exactly-once

### 5.1. Ba giá trị

| Policy | Hành vi khái quát khi đến lịch mà Job cũ còn active | Trade-off |
| --- | --- | --- |
| `Allow` (mặc định) | Cho phép tạo Job mới chạy đồng thời | Throughput cao nhưng side effects/locks có thể tranh chấp |
| `Forbid` | Bỏ qua cơ hội bắt đầu Job mới khi Job trước còn active theo controller | Giảm overlap nhưng **missed run**, không tự replay nghiệp vụ |
| `Replace` | Yêu cầu thay thế Job đang active bằng Job cho lịch mới | Có thể cắt công việc dở, side effects đã commit và termination grace tạo rủi ro |

### 5.2. Forbid chỉ xét Jobs thuộc cùng CronJob

`concurrencyPolicy: Forbid` không ngăn:

- Một người dùng tự `kubectl create job --from=cronjob/...`.
- Một CronJob khác có cùng script/target database.
- Một lần gọi API hoặc retry bên ngoài Kubernetes.
- Nhiều Pod attempts của **một Job** nếu retry/controller phải tái tạo Pods.
- Một business operation được thực hiện lại do Job restart/timeout trước ACK.

Do đó Forbid là **điều phối lịch nội bộ của một CronJob**, không phải global distributed lock hay idempotency guarantee.

### 5.3. Replace có thể làm việc cũ bị ngắt giữa chừng

Nếu Job cũ đang cập nhật nhiều bản ghi hoặc gửi notifications mà lịch mới xuất hiện, `Replace` có thể làm controller xóa Job cũ và tạo Job mới. Việc terminate Pods có thể mất thời gian theo `terminationGracePeriodSeconds`; các tiến trình cũ có thể đã thực hiện một phần tác vụ. Nếu code không đảm bảo checkpoint/idempotency, workflow dễ chạy chồng hoặc để trạng thái dở.

**Không chọn Replace chỉ vì muốn “không quá một Job active”** nếu tác vụ có giao dịch không thể hủy. Cân nhắc Forbid + xử lý backlog hoặc phân phối tasks qua durable queue có concurrency/lease rõ.

### 5.4. Forbid có thể bỏ lỡ lịch nếu Job bị treo

~~~text
CronJob: mỗi 5 phút, concurrencyPolicy=Forbid
Job 10:00: Pod Running nhưng script chờ database mãi.
10:05: controller thấy Job cũ còn active → không tạo Job mới.
10:10: tiếp tục bị skip.
10:15: tiếp tục bị skip.
~~~

Khi đó root cause **không phải cron expression** mà là Job trước không hoàn tất. Giải pháp có thể là app timeout, `activeDeadlineSeconds`, circuit breaker và instrumentation; **không** vội đổi sang Allow vì tạo thêm nhiều Jobs kẹt cùng dependency.

### 5.5. Bảng quyết định policy

| Loại tác vụ | Lựa chọn thường phù hợp để bắt đầu review | Điều kiện bổ sung |
| --- | --- | --- |
| Polling idempotent, chạy nhanh, mỗi mốc có giá trị riêng | `Allow` nếu xử lý overlap an toàn | ResourceQuota/parallelism, dedup |
| Đồng bộ dữ liệu dài, không nên có hai run cùng lúc | `Forbid` | Deadline, backlog reconciliation, alert skipped runs |
| Cache refresh có thể bỏ bản cũ, thực sự hủy an toàn | Có thể cân nhắc `Replace` | Cancellation-safe, no partial side effects, audit |
| Gửi email, thanh toán, tạo hóa đơn | Policy theo throughput/SLO, **không dựa vào policy để ngăn duplicate** | Idempotency key, durable ledger, external provider idempotency |

Đây không phải lựa chọn cố định cho mọi workload. Test toàn bộ side effects, external retry behavior và termination trước khi phê duyệt policy.

## 6. Job tồn tại nhưng không tạo Pod: xác định controller hay admission

CronJob có thể đã tạo được Job, nhưng Job controller chưa tạo Pod hoặc API server từ chối. **Đừng debug scheduler nếu Pod chưa tồn tại**.

### 6.1. Kiểm số lượng và trạng thái Job

~~~bash
kubectl -n <NAMESPACE> describe job <JOB_NAME>
kubectl -n <NAMESPACE> get job <JOB_NAME> -o yaml
kubectl -n <NAMESPACE> get pods \
  -l batch.kubernetes.io/job-name=<JOB_NAME> -o wide
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Tìm:

- `spec.suspend` có bật không?
- `spec.parallelism` có bằng 0 không?
- `spec.completions` và `status.succeeded` đã đạt chưa?
- `status.conditions` có `Complete`/`Failed`/`FailureTarget` không?
- `backoffLimit` hoặc active deadline đã khiến Job ngừng tạo attempts chưa?
- Pod create request có bị lỗi `FailedCreate` do quota, RBAC, Pod Security Admission, policy webhook hay service account không?
- Job selector/ownerReferences có bị ai tự sửa sai không?

### 6.2. Job `suspend: true` khác CronJob suspend

~~~yaml
# Job spec fragment.
spec:
  suspend: true
~~~

Job được suspend **không tiếp tục tạo Pods mới** và controller có thể terminate active Pods của Job theo semantics hỗ trợ. Khi resume, Pod attempts có thể được tạo lại; job-wide `activeDeadlineSeconds` và `status.startTime` có semantics đặc biệt khi suspend/resume tùy version, nên cần kiểm tài liệu/version trước khi dựa vào timer để bảo vệ workload.

**Phân biệt:**

- `CronJob.spec.suspend=true`: ngăn **lịch tạo Job mới**, không tự hủy Jobs đã sinh.
- `Job.spec.suspend=true`: điều khiển **việc Job tạo/quản lý Pods**, ảnh hưởng active executions.

Nhầm hai loại suspend có thể khiến vận hành “pause CronJob” nhưng tác vụ dài vẫn tiếp tục sửa dữ liệu, hoặc “resume Job” tạo lại execution có side effect.

### 6.3. `parallelism: 0` làm Job tạm không tạo Pods

`spec.parallelism` biểu thị số Pods hoạt động đồng thời mong muốn (theo controller semantics); giá trị 0 có thể khiến Job không tạo Pods dù không bị suspend. Đây là cấu hình hợp lệ ở một số trường hợp điều tiết concurrency.

~~~text
Job:
  completions: 10
  parallelism: 0
  status.succeeded: 0

Quan sát:
  Không có Pod mới.
Điều tra:
  Kiểm spec.parallelism và owner thay vì lỗi scheduler.
~~~

### 6.4. FailedCreate do ResourceQuota và LimitRange

Ví dụ warning:

~~~text
Warning  FailedCreate  job-controller
Error creating: pods "batch-..." is forbidden:
exceeded quota: team-budget, requested: requests.cpu=200m,
used: requests.cpu=900m, limited: requests.cpu=1
~~~

Đây là **admission từ chối Pod create**. Job API object đã tồn tại, nhưng Pod chưa được lưu, vì thế không có `FailedScheduling` của Pod bị từ chối đó.

Các nguồn denial khác:

| API admission lỗi | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `exceeded quota: pods` | Namespace đạt quota số Pod active | Tính concurrent Jobs/Pods, headroom |
| `must specify requests.cpu` | Quota yêu cầu resource field, thiếu defaulting | Requests/limits rõ ràng, LimitRange |
| `violates PodSecurity restricted` | Pod template chứa privileged/hostPath hoặc securityContext chưa phù hợp | Sửa Pod template, không bypass PSA |
| `serviceaccount ... not found` | Pod reference sai SA hoặc SA bị xóa | SA tồn tại/namespace, ownership |
| Admission webhook denied | Image/identity/runtime/storage policy | Kiểm message và owner policy |
| `Forbidden: cannot create pods` | Identity controller/authorization bị hạn chế hoặc misconfiguration | Platform review, không cấp cluster-admin bừa bãi |

Nếu request bị chặn bởi admission, `kubectl apply job ...` có thể vẫn trả success vì Job object đã được chấp nhận. Phải đọc **Job Events**.

### 6.5. Job đã đạt backoff/deadline sẽ không tạo attempt mới

Nếu Job có condition `Failed` vì hết backoffLimit hoặc quá deadline, việc Pod cũ bị xóa **không tự làm Job Failed quay lại Running**. Cần quyết định nghiệp vụ nên retry bằng Job mới hay không, giữ idempotency key và xử lý dữ liệu trước. Không tự xóa condition hoặc sửa status subresource để “hồi sinh” Job trên production.

### 6.6. Selector và ownerReferences không nên sửa tùy tiện

Job controller dùng selectors để xác định Pods thuộc Job. Sửa labels/selectors/ownerReferences bằng tay có thể khiến controller nhận nhầm Pod, mất Pods hoặc tạo thêm attempts. Kubernetes có cơ chế tạo selector controller UID riêng và validation; `manualSelector` là trường hợp đặc biệt chỉ dùng khi có hiểu biết rõ lifecycle/adoption.

**Không dùng `kubectl label pod --overwrite` để ép một Pod không thuộc Job trở thành Job Pod**; có thể phá tiến trình, telemetry và side effects.

## 7. Pod đã tạo nhưng không chạy: scheduling, image, volume và policy

### 7.1. Pod Pending chưa đồng nghĩa controller đã thất bại

~~~bash
kubectl -n <NAMESPACE> get pods -l batch.kubernetes.io/job-name=<JOB_NAME> -o wide
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get pod <POD_NAME> -o yaml
~~~

Một Pod `Pending` có thể đang chờ scheduler, kubelet pull image hoặc mount volume. Chọn hướng debug từ **Events** và `containerStatuses[*].state.waiting.reason`.

| Triệu chứng Pod | Tầng | Nguyên nhân/hướng kiểm |
| --- | --- | --- |
| `FailedScheduling: Insufficient cpu/memory` | Scheduler | Requests vượt node allocatable; affinity/taints/topology |
| `untolerated taint` | Scheduler | Node taints và Pod tolerations; không cấp wildcard bừa bãi |
| `unbound immediate PersistentVolumeClaims` | Scheduler/storage | PVC status, StorageClass, CSI provisioning |
| `FailedMount` | Kubelet/CSI/Secret/ConfigMap | Volumes, permissions, missing references |
| `ImagePullBackOff` | Kubelet/runtime/registry | Image name/tag/digest, pull secret, policy, registry availability |
| `CreateContainerConfigError` | Kubelet/container spec | Secret/ConfigMap/env references, config |
| `CreateContainerError` | Runtime | Entrypoint, OS/arch, sandbox/runtime settings |
| `CrashLoopBackOff` | Container retry/backoff | Entry process exit nonzero; logs/previous attempts |
| `OOMKilled` | Runtime memory enforcement | Memory usage/limit, process behavior |
| `Evicted` | Kubelet/node pressure | Disk/memory/inodes/ephemeral capacity |

**Đừng tăng Job backoffLimit để xử lý Pod Pending do không còn node**: thay đổi đó không làm scheduler có thêm CPU hay PVC.

### 7.2. Requests và quota không thay node capacity

Job Pod có thể được API chấp nhận vì namespace còn ResourceQuota nhưng vẫn `Pending` vì không node nào đủ CPU/memory requests, architecture, topology hoặc volumes. Ngược lại, node nhàn rỗi không giúp nếu API đã từ chối Pod do quota.

~~~text
Job API created ✓
Pod API created ✓
Pod scheduled ✗
Root cause → scheduler/node/storage; KHÔNG phải CronJob schedule.
~~~

### 7.3. Không có app logs nếu container chưa start

Nếu Pod đang `ImagePullBackOff`, image chưa chạy nên `kubectl logs` có thể không có application output. Hãy đọc `describe pod`, Pod Events và kubelet/runtime diagnostics qua platform nếu cần. Đừng kết luận “script treo” khi container còn chưa được start.

### 7.4. Một Job có nhiều Pods cần xem cả failed và succeeded attempts

~~~bash
kubectl -n <NAMESPACE> get pods \
  -l batch.kubernetes.io/job-name=<JOB_NAME> \
  --sort-by=.metadata.creationTimestamp -o wide

kubectl -n <NAMESPACE> describe pod <FAILED_POD_NAME>
kubectl -n <NAMESPACE> logs pod/<FAILED_POD_NAME> \
  -c <CONTAINER_NAME> --timestamps=true --tail=200
~~~

Một Pod cũ `Failed` và Pod mới `Running` có thể là retry bình thường của Job. Xóa failed Pods quá sớm sẽ mất bằng chứng exit codes, node placement và logs. Dùng central logging nếu cần lưu sau cleanup.

## 8. Job không hoàn tất: process, exit code, timeout và external dependencies

### 8.1. Pod Running không đồng nghĩa task đang có tiến độ

Một process có thể chạy mãi vì:

- Chờ database query/transaction lock.
- Chờ HTTP request không đặt timeout hoặc không xử lý cancellation.
- Vòng lặp vô hạn hoặc polling không có upper bound.
- Chờ consumer/queue message không đến.
- Deadlock giữa goroutines/threads/processes.
- Chờ file/PVC/remote object store, DNS/network và retries không giới hạn.
- Process chính chạy server/`sleep` chứ không bao giờ exit, dù nghiệp vụ xử lý đã xong.
- Một sidecar không thoát đúng lifecycle, làm Pod completion semantics thay đổi.

Kubernetes không biết “báo cáo đã viết xong” nếu entrypoint process còn chạy. **Job thường cần process kết thúc bằng exit code 0 khi công việc hoàn tất**, không dùng server sống vĩnh viễn làm container chính cho task batch.

### 8.2. Exit code 0 vs nonzero

| Quan sát | Ý nghĩa thường gặp | Cần xác minh thêm |
| --- | --- | --- |
| Container `terminated.exitCode=0` | Process báo thành công | Business commit/ACK thật chưa? |
| Exit code khác 0 | Process báo lỗi | Logs, error classification, retryable? |
| `reason=OOMKilled` | Process bị kill do memory enforcement | Memory limits, usage, input size |
| `reason=Error` | Termination nonzero | Entrypoint, dependencies, application logs |
| `reason=Completed` | Container kết thúc thành công | Pod/Job success criteria đã đạt? |
| Pod `Succeeded` nhưng Job chưa Complete | Các completions/indices khác chưa đủ hoặc sidecar/controller status | Job status/completionMode/parallelism |
| Pod `Running` rất lâu | Có thể hung, chậm thật hoặc expected long job | Progress/heartbeat, deadline, SLO |

**Exit 0 có thể sai về mặt nghiệp vụ** nếu script bắt lỗi rồi vẫn `exit 0` hoặc chỉ gửi công việc vào queue nhưng chưa xử lý xong. Và exit nonzero không chứng minh external side effect chưa diễn ra.

### 8.3. Deadline Job khác deadline lịch CronJob

~~~yaml
spec:
  activeDeadlineSeconds: 600
~~~

Khi đặt trên **Job**, `activeDeadlineSeconds` giới hạn thời gian hoạt động của Job theo controller semantics; khi quá deadline, Job có thể bị mark failed và active Pods được terminate. Nó **khác** `CronJob.spec.startingDeadlineSeconds` (độ trễ tạo Job so với thời điểm lịch).

~~~text
CronJob startingDeadlineSeconds=120:
  "Cho phép tạo Job muộn tối đa khoảng 120s so với lịch."

Job activeDeadlineSeconds=600:
  "Job không được tiếp tục chạy vô hạn sau khi bắt đầu vượt khoảng 600s."
~~~

Job active deadline có độ trễ thực thi/termination tùy controller/node/Pod grace; đây không phải SLA hard wall-clock đến từng mili giây. **Deadline cũng không đảm bảo rollback những external side effects đã commit**.

### 8.4. Timeout phải nằm ở cả ứng dụng và dependency

Một Job gọi HTTP endpoint trong 10 phút không nên chỉ chờ Job deadline 15 phút mới bị terminate. Thiết kế app:

~~~text
Connect timeout:           5s
Per-request timeout:       30s
Retry count:               bounded
Exponential backoff:       bounded + jitter
Overall business timeout:  8m
Job activeDeadlineSeconds:  10m
~~~

Các con số chỉ là ví dụ; phải được tính theo p95/p99 dependency latencies và SLO thực. Nếu Job bị kill bởi active deadline giữa chừng, app cần xử lý SIGTERM, release lease, checkpoint nếu phù hợp và để nghiệp vụ có thể được retry idempotently.

### 8.5. Bắt tín hiệu shutdown và termination grace

Kubelet có thể gửi termination signal khi Pod bị xóa, Job deadline hết hoặc node drain. Ứng dụng nên xử lý shutdown:

1. Ngừng nhận công việc mới.
2. Dừng/hoàn tất side effect đang commit theo policy.
3. Lưu checkpoint hoặc tình trạng tiến độ có tính durable.
4. Giải phóng lease/lock theo cơ chế có expiry.
5. Exit với status phản ánh kết quả.

`terminationGracePeriodSeconds` là thời gian grace cho termination trong PodSpec theo Kubernetes semantics; không là cam kết process sẽ được giữ sống trên node hỏng. Tránh đặt grace dài vô hạn chỉ để che việc app không hỗ trợ cancellation.

### 8.6. Sidecar ảnh hưởng sự hoàn tất

Với sidecar triển khai như **regular container** chạy `sleep infinity`, Pod có thể không đạt phase `Succeeded` dù main app kết thúc, tùy cách entrypoint và controllers quản lý. Kubernetes hiện hỗ trợ **native sidecars** qua restartable init containers trong các phiên bản phù hợp, với lifecycle Job-aware tốt hơn; cần xác minh platform/version và injection policy của service mesh.

**Không chỉ xem container app chính đã exit 0** rồi kết luận Pod/Job Complete; hãy đọc `containerStatuses` của tất cả containers/initContainers và Job conditions.

## 9. Retry và backoff: vì sao script thực thi nhiều lần?

### 9.1. `restartPolicy: Never` và `OnFailure` khác nhau

Job Pod template phải dùng `restartPolicy: Never` hoặc `OnFailure` (không dùng `Always` như Deployment).

| Pod restartPolicy | Khi container exit nonzero | Điều cần xem |
| --- | --- | --- |
| `Never` | Container không được restart trong cùng Pod vì failure; Job controller có thể tạo **Pod khác** nếu retry budget còn | Nhiều Pods với UIDs khác, mỗi Pod có logs/exit code |
| `OnFailure` | Kubelet có thể restart failed container **trong cùng Pod**; retries cũng bị Job backoff accounting theo semantics | Một Pod với `restartCount` tăng và `--previous` cho terminated instance |

Vì thế `kubectl get pods` chỉ hiển thị **một Pod** không chứng minh ứng dụng chỉ chạy một lần: với `OnFailure`, một container có thể đã restart nhiều lần trong cùng Pod.

### 9.2. backoffLimit đếm thất bại, không đếm số email đã gửi

~~~yaml
spec:
  backoffLimit: 3
  template:
    spec:
      restartPolicy: Never
~~~

`backoffLimit` điều khiển giới hạn retry của Job theo failed Pods/container restarts tùy restartPolicy và Job features, thường mặc định là **6** cho Job thông thường nếu không khai báo (có các ngoại lệ feature-specific như per-index limits). Khi đạt giới hạn, Job có thể chuyển `Failed`.

Kubernetes sử dụng chiến lược **exponential backoff** cho những lần retry; không dựa vào khoảng chính xác giữa từng Pod attempt như một business scheduler. Controller có thể có độ trễ reconciliation và Jobs/pods có thể bị ảnh hưởng bởi capacity/quota/admission.

**Một retry có thể lặp side effects** nếu lần trước đã gọi API thanh toán thành công nhưng process crash trước khi ghi kết quả. Hạn mức retry phải được kết hợp với idempotency, không chỉ điều chỉnh cho đến khi Job “xanh”.

### 9.3. Không phải mọi lỗi đều nên retry

Phân loại:

| Loại lỗi | Ví dụ | Hành động phù hợp |
| --- | --- | --- |
| Transient infrastructure | 503 từ dependency, node/preemption tạm thời | Retry có giới hạn + backoff/jitter, idempotency |
| Rate limit | HTTP 429 hoặc quota API bên ngoài | Tuân `Retry-After` nếu có, rate limit và budget |
| Permanent input | JSON/schema sai, thiếu business permission | Fail fast, đưa vào DLQ/manual review |
| Invalid image/config | ImagePullBackOff, missing Secret, entrypoint sai | Sửa deployment/config; retry nghiệp vụ không giải quyết |
| Data already processed | Business operation ID đã completed | Return success/no-op theo ledger |
| Partial external commit | DB đã commit nhưng acknowledgement mất | Reconcile external state theo idempotency key |
| Resource exhaustion | OOMKilled, no disk, node pressure | Điều chỉnh capacity/limits/input bounds; tránh retry storm |

Trong hệ thống có kết quả kinh doanh nhạy cảm, **mã hóa lỗi theo loại** để controller/application không tự retry vô hạn với cùng input bất hợp lệ.

### 9.4. podFailurePolicy

Với các Kubernetes versions hỗ trợ, `Job.spec.podFailurePolicy` có thể quy định cách xử lý Pod failures theo conditions hoặc container exit codes; ví dụ:

- `Ignore` cho một số lỗi hạ tầng được nhận diện theo policy.
- `Count` tính failure vào backoff.
- `FailJob` kết thúc Job sớm với lỗi không nên retry.
- `FailIndex` khi hỗ trợ Indexed Jobs/per-index behavior.

Việc dùng `podFailurePolicy` yêu cầu Pod template phù hợp (đặc biệt `restartPolicy: Never` theo API rules), và hành vi version-specific cần kiểm tài liệu. Nó giúp tránh retry cho lỗi vĩnh viễn nhưng **không tự biến external writes thành idempotent**.

### 9.5. Không đọc Pod status từ một snapshot duy nhất

Job controller có thể tạo Pod replacement khi nhận thấy một Pod failed/deleting, và API status/Events có độ trễ. Trong một số edge conditions, **nhiều Pods của cùng một Job có thể tồn tại hoặc code cùng chạy tạm thời** dù `parallelism=1`. Job docs cảnh báo một task có thể được bắt đầu nhiều lần, kể cả một số trường hợp với `parallelism=1, completions=1`.

Điều này xuất phát từ bản chất reconciliation và node failure/termination uncertainty. Kubernetes cố đảm bảo Job đạt kết quả mong muốn, **không cung cấp distributed exactly-once transaction protocol** cho external systems.

### 9.6. Theo dõi số attempts thực tế

~~~bash
kubectl -n <NAMESPACE> get job <JOB_NAME> \
  -o jsonpath='{.status.active}{" "}{.status.succeeded}{" "}{.status.failed}{"\n"}'

kubectl -n <NAMESPACE> get pods \
  -l batch.kubernetes.io/job-name=<JOB_NAME> \
  --sort-by=.metadata.creationTimestamp -o wide

kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{.status.containerStatuses[*].restartCount}{"\n"}'
~~~

Không tính số lần chạy nghiệp vụ bằng `failed + succeeded` nếu `OnFailure` restart trong cùng Pod hoặc Pod objects đã được cleanup. Dùng application attempt IDs/ledger và logs tập trung để điều tra lịch sử đầy đủ.

## 10. Parallelism, completions và Indexed Job: nhiều Pod không hẳn là lỗi

### 10.1. Phân biệt parallelism và completions

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: batch-shards
  namespace: batch
spec:
  completions: 12
  parallelism: 3
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: registry.example.invalid/worker:1.0
          command: ["/app/process-shard"]
~~~

Đây là mẫu giải thích, không áp do image placeholder. Job cố đạt **12 completions thành công**, với tối đa khoảng **3 Pods active đồng thời** theo Job controller policy, nhưng transient overlap/retries có thể làm số process starts thực tế khác. Nếu app không có cách chia/chọn work item, 12 Pods có thể **cùng làm một việc 12 lần**.

### 10.2. NonIndexed Job cần work queue an toàn

Với NonIndexed Job, Pod không tự nhận một business shard ID duy nhất chỉ vì `completions=12`. Một mô hình phổ biến:

~~~text
Queue: task A, B, C, D, ...
Worker Pod:
  claim một task bằng transaction/lease
  xử lý idempotent
  commit result và mark completed
  release/retry theo lease timeout
~~~

Không cho cả ba worker đọc hàng đầu queue mà **không atomic claim**. Dùng database transaction, queue message visibility/lease, distributed lock và idempotency keys phù hợp; phải thiết kế crash recovery.

### 10.3. Indexed Jobs

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: indexed-shards
  namespace: batch
spec:
  completionMode: Indexed
  completions: 4
  parallelism: 2
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: shard
          image: registry.example.invalid/worker:1.0
          command: ["/app/process-index"]
~~~

Với Indexed Job, Pods có **completion index** do controller cung cấp, thường thông qua annotation/hostname và biến môi trường `JOB_COMPLETION_INDEX` theo implementation/version, cho phép app map index → work partition. `status.completedIndexes` (và `failedIndexes` khi features hỗ trợ) giúp biết shards nào đã hoàn tất.

**Index không đảm bảo code của index đó chỉ được khởi động một lần.** Pod cho index 2 có thể retry, hoặc tạm có overlapping attempts. External writes phải dùng key như `(job_run_id, completion_index, business_item_id)` để dedup.

### 10.4. backoffLimitPerIndex và maxFailedIndexes

Những versions hỗ trợ Indexed Jobs có thể cấp giới hạn retry **riêng cho mỗi index** bằng `backoffLimitPerIndex` và giới hạn số indices thất bại trước khi đánh dấu Job thất bại theo `maxFailedIndexes`. Điều này hữu ích khi một vài shards có input không hợp lệ và không muốn chúng làm hỏng mọi work partitions.

Không áp các fields này trên cluster không hỗ trợ; kiểm API discovery/version, feature maturity và status semantics. Không dùng per-index retry để thay kiểm business input và durable ledger.

### 10.5. Job Complete và business commit

Job controller thường dựa trên **Pod success/exit** và completion criteria; nó không kiểm database row count hoặc email receipts. Ví dụ một worker xử lý 100 records nhưng bỏ qua 30 lỗi rồi exit 0, Job vẫn có thể Complete dù SLA nghiệp vụ không đạt.

Thiết kế ứng dụng cần:

- Rõ hợp đồng thành công: “100/100 records xử lý và được xác nhận” hay “đã enqueue thành công”.
- Exit nonzero/đưa lỗi ra metrics khi không đạt hợp đồng.
- Business progress/ledger để biết số đã commit.
- Reconciliation cho partial failures, dead-letter và retry policy.
- Alert dựa trên business success, không chỉ Job Complete.

## 11. Chạy trùng: tối thiểu ba dạng cần phân biệt

### 11.1. Trùng lịch CronJob

Hai Job objects gần nhau có thể xuất hiện do lịch thực sự khác nhau (ví dụ 10:00 và 10:05), controller catch-up, mốc DST hoặc thao tác thủ công. Khi thấy hai Jobs:

1. Kiểm `metadata.creationTimestamp`, ownerReferences và generated names.
2. Kiểm scheduled timestamp annotation nếu version có.
3. Kiểm `spec.schedule`/`timeZone`, `lastScheduleTime`, `startingDeadlineSeconds`.
4. Kiểm có người/công cụ tạo Job thủ công hoặc một CronJob khác cùng business target không.
5. Kiểm Job objects được tạo qua GitOps/Helm hooks hoặc workflow automation khác.

Hai Job khác nhau **không nhất thiết là duplicate** nếu chúng đại diện hai business periods khác nhau. Ngược lại, một Job duy nhất có thể chứa nhiều attempts.

### 11.2. Trùng Pod attempt trong cùng một Job

Ví dụ:

~~~text
Job run_id: R
  Pod A: gọi API gửi email → API trả 200 → Pod bị mất node trước khi exit 0.
  Job controller: không ghi nhận success của Pod A.
  Pod B: retry cùng work item → gửi email lần nữa.
~~~

`backoffLimit: 0` giảm số retries do failures, nhưng **không phải cam kết exactly-once side effects trong mọi tình huống reconciliation/termination**. Một khi external operation đã commit, Kubernetes không có transaction chung với API đó.

### 11.3. Trùng side effects trong cùng một process

Một Pod duy nhất cũng có thể gọi lại external API sau timeout:

~~~text
Client gọi POST /send-email, server thực hiện xong.
ACK bị timeout trước khi client nhận.
Client retry POST.
Hai email được gửi nếu API không hỗ trợ idempotency.
~~~

Ở đây Kubernetes CronJob/Job **không hề tạo thêm Pod**. Đếm Jobs/Pods không phát hiện được. Cần application-level idempotency key và operation status reconciliation.

### 11.4. Bảng khác biệt

| Loại trùng | Dấu hiệu | Giải pháp gốc |
| --- | --- | --- |
| Hai CronJob Jobs cho cùng period | Hai Job objects/owner/timestamps | Lịch/catch-up/operations ownership, period dedup |
| Hai Pods chạy cùng Job item | Nhiều Pod attempts / process starts | Job idempotency + task claim/lease |
| Một Pod gọi external API hai lần | Một Pod, nhiều HTTP requests | API idempotency key + retry semantics |
| Hai CronJobs khác nhau cùng nghiệp vụ | Khác owner CronJob, cùng external target | Platform single scheduler ownership hoặc distributed coordination |
| Người vận hành chạy lại thủ công | Job name/manual creator khác nhưng same business key | Runbook approval, idempotency ledger, audit |

## 12. Thiết kế idempotency và locking để chống tác dụng phụ trùng

### 12.1. Định nghĩa khóa nghiệp vụ trước khi chạy

Khóa nên biểu diễn **đơn vị công việc nghiệp vụ**:

~~~text
invoice_key = (customer_id, billing_month)
daily_report_key = (report_name, business_date, tenant_id)
email_key = (notification_type, event_id, recipient_id)
shard_key = (run_id, completion_index, record_id)
~~~

`job.metadata.uid` chỉ định danh một Kubernetes Job object; nếu retry cùng nghiệp vụ bằng Job mới, UID khác sẽ **không dedup được**. `pod.uid` còn thay đổi qua attempts. Dùng **business operation ID** ổn định qua retries/schedules trùng, có namespace/tenant scope phù hợp.

### 12.2. Atomic claim và unique constraint

Ví dụ khái niệm SQL:

~~~sql
CREATE TABLE job_operations (
    operation_key VARCHAR(200) PRIMARY KEY,
    status VARCHAR(30) NOT NULL,
    lease_owner VARCHAR(200),
    lease_expires_at TIMESTAMP,
    completed_at TIMESTAMP
);
~~~

Trước khi thực hiện, worker thực hiện **atomic insert/compare-and-set** hoặc transaction claim phù hợp DB để đảm bảo một owner active cho một key; nếu key đã `completed`, worker trở thành no-op hoặc đọc kết quả đã có. SQL schema trên chỉ là minh họa, **chưa đủ** cho production locking/lease/transaction semantics: cần transaction isolation, lease renewal, error handling và owner fencing.

### 12.3. Distributed lease không phải bằng chứng external side effect chỉ một lần

Nếu worker A giữ lease và bị pause/network partition, lease có thể hết hạn; worker B nhận lease rồi xử lý. Khi A hồi phục, nếu A vẫn có thể ghi ra database/email, hai worker có thể cùng tác động. Giải pháp cần **fencing token hoặc version check ở resource đích** khi có thể, cùng idempotency ở external operation.

~~~text
Lease generation 17 → worker A
Lease generation 18 → worker B
Downstream write:
  chỉ chấp nhận generation mới nhất hoặc operation_key chưa completed
~~~

Lease chỉ giúp **phân quyền làm việc trong một khoảng thời gian**, không tự rollback side effects đã commit. Không dựa vào một file lock trong Pod ephemeral filesystem để phối hợp qua nhiều Pods/nodes.

### 12.4. Transactional outbox và external service API keys

Với DB và message broker, mô hình transactional outbox có thể ghi business change cùng outbox event trong một DB transaction, rồi relay gửi message. Consumer vẫn nên idempotent vì broker/relay có thể deliver lại. Với payment/email provider hỗ trợ **idempotency key**, truyền cùng key ổn định trên mọi retries, đọc lại operation status khi timeout thay vì gửi request mới với key khác.

Nếu provider **không hỗ trợ idempotency**, cần hợp đồng reconciliation/compensation và đánh giá rủi ro; Kubernetes không thể biến API bên ngoài thành exactly-once.

### 12.5. Checkpointing và tiến độ thật

Job xử lý 10.000 items không nên chỉ ghi `started` và `finished`. Ghi progress theo business units, checkpoint đã commit và timestamps/latency:

~~~json
{"event":"batch_started","run_id":"demo-r1","period":"2026-11-29","attempt":1}
{"event":"batch_progress","run_id":"demo-r1","processed":250,"failed":0}
{"event":"batch_completed","run_id":"demo-r1","processed":1000,"failed":0}
~~~

Đây là data giả không có PII. Checkpoint cần phản ánh **commit thật**, không chỉ vòng lặp đã đọc item; nếu process crash sau khi ghi checkpoint nhưng trước external commit, resume có thể bỏ sót data. Thiết kế commit order, outbox/inbox/dedup ledger theo failure mode.

## 13. Lịch sử, TTL và “không còn Job để debug”

### 13.1. successfulJobsHistoryLimit/failedJobsHistoryLimit

~~~yaml
spec:
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 1
~~~

CronJob có thể giữ lại một số Job objects đã hoàn tất hoặc thất bại để quan sát. Các giới hạn này thuộc **CronJob history** và thường mặc định 3 successful/1 failed nếu không chỉnh; giá trị 0 có thể cho cleanup gần như ngay sau khi controller nhận terminal status (không phải bảo đảm từng mili giây).

**Lưu ý:** chúng không giới hạn số **active Jobs** cùng lúc. Nếu một Job luôn Running/hung, history limits không tự kết thúc nó, ngay cả khi đặt `successfulJobsHistoryLimit: 0`.

### 13.2. ttlSecondsAfterFinished thuộc Job

~~~yaml
spec:
  ttlSecondsAfterFinished: 3600
~~~

TTL-after-finished controller có thể xóa Job sau khoảng thời gian tính từ khi Job `Complete` hoặc `Failed`, và dependent Pods có thể bị garbage collected. Trường này không thay `activeDeadlineSeconds`: một Job vẫn đang Running có thể chưa bước vào cửa sổ TTL.

Vì TTL và CronJob history đều có thể cleanup Jobs/Pods đã hoàn tất, **chỉ đọc `kubectl get jobs` ở hiện tại không đủ kết luận Job chưa từng chạy**. Cần logging/metrics/audit/task ledger có retention riêng.

### 13.3. Đừng giữ tất cả Job/Pod objects vô hạn để điều tra

Giữ mọi Jobs/Pods lâu dài có thể làm tăng số lượng API objects, gây ResourceQuota `count/jobs.batch` hoặc `pods` (theo semantics active/terminal) khác nhau, API list load và chi phí vận hành. Thay vì giữ vô thời hạn:

- Ship logs có metadata run ID/scheduled instant vào central backend.
- Xuất metrics về success/failure/duration/missed runs.
- Lưu business execution ledger độc lập với Pod lifecycle.
- Giữ Job objects một thời gian đủ để debug gần, theo retention policy.
- Cleanup Jobs/PVCs theo owner, không xóa dữ liệu nghiệp vụ quan trọng.

### 13.4. Cập nhật CronJob không thay Job đã sinh

Đổi `jobTemplate` của CronJob sẽ ảnh hưởng những Job **được tạo sau đó**, không tự sửa spec của các Job/Pod đã tồn tại. Khi điều tra một thất bại ở 02:00 sau khi team sửa CronJob lúc 03:00, phải lấy **YAML của Job và Pod cũ**, không chỉ đọc CronJob hiện tại để suy image/env/config lúc 02:00.

Job Pod template có nhiều immutable fields; muốn đổi image/command cho Job đang chạy thường cần chiến lược **Job mới hoặc recreate có kiểm soát**, không patch bừa một Job production có side effects.

### 13.5. Bằng chứng cho một lịch đã bị mất

Thu:

~~~text
CronJob UID + schedule/timeZone/suspend:
Expected scheduled instant:
Controller event hoặc lastScheduleTime:
Job ownerReferences + creationTimestamp:
Scheduled timestamp annotation (nếu version có):
Job UID, conditions, Pod UIDs:
Application run_id/business_period:
Central logs/metrics/audit retention:
~~~

Nếu CronJob history limit=0 và backend chưa ingest, bằng chứng có thể không đủ để xác định một mốc đã chạy hay chưa. **Nói rõ bất định**, không tự suy rằng thiếu Job object nghĩa là nó chưa từng thực thi.

## 14. Quan sát và cảnh báo: từ lịch dự kiến đến business success

### 14.1. Các chỉ số cần phân biệt

| Tầng | Tín hiệu | Câu hỏi |
| --- | --- | --- |
| CronJob | Last scheduled timestamp, next expected schedule (tính bởi hệ giám sát) | Có missed schedule hoặc độ trễ? |
| CronJob | Suspended/active Jobs/concurrency policy | Lịch bị pause hay Job cũ chưa xong? |
| Job | Active/succeeded/failed Pods và conditions | Đã đủ completions chưa? |
| Job | Job duration, time since start | Có tác vụ bị treo? |
| Job | Retry/backoff count, failure reasons | Lỗi transient hay permanent? |
| Pod | Pending/FailedScheduling/Waiting/ImagePullBackOff | Controller có tạo Pod được nhưng không start? |
| Pod | OOMKilled/exit code/restart count | Process failure là gì? |
| Dependency | HTTP error/timeout/429, queue age, DB locks | Tác vụ chờ tài nguyên ngoài cluster? |
| Business | Processed item count, unique operation keys, business period completeness | Đã xử lý đúng dữ liệu, đúng một lần chưa? |
| Cleanup | Number of old Jobs/Pods, TTL outcomes | Có lãng phí API objects hoặc mất logs? |

Các metrics Job/CronJob có thể được cung cấp qua kube-state-metrics, exporter, controller metrics hoặc monitoring stack của provider; **Kubernetes không mặc định cài Prometheus/Alertmanager hoặc một dashboard đầy đủ**. Tên metric cụ thể/labels thay đổi theo phần mềm và phiên bản, không lấy ví dụ này làm schema bắt buộc.

### 14.2. Một CronJob chỉ chạy hằng ngày cần cảnh báo khác Job mỗi phút

~~~text
CronJob daily at 02:00 UTC:
  Alert nếu quá 02:20 mà chưa có business run_id cho hôm đó,
  sau khi tính lịch, deadline và expected completion SLO.

CronJob mỗi 5 phút:
  Alert nếu hơn 3 schedule periods chưa ghi nhận expected result,
  kết hợp active job age, error rate và dependency health.
~~~

Đây là **ví dụ alert policy**, không phải ngưỡng mặc định Kubernetes. Khi timeZone có DST, alert nên dùng scheduled UTC instant + business period ID để tránh báo sai hoặc bỏ sót trong ngày đổi giờ.

### 14.3. Thống kê “Job success” không thay business result

Một Job `Complete` chỉ cho biết completion semantics của Kubernetes thỏa. App có thể đã skip 10% records, gửi duplicate notifications hoặc hoàn tất một phần nhưng exit 0. Cần:

- `batch_run_started_total` / `batch_run_completed_total` theo mô hình metrics nội bộ.
- `batch_records_processed_total`, `batch_records_failed_total`, `batch_duplicate_prevented_total`.
- Deadline/duration histogram với high-cardinality labels được kiểm soát.
- Unique business period marker và ledger status.
- Dashboard đối chiếu scheduled instants → Job/Pods → business completions.

Không dùng `job_uid` hoặc `pod_uid` làm label không giới hạn cho mọi time series nếu monitoring backend có cardinality cost lớn. Giữ IDs chi tiết trong logs/traces/ledger; metrics dùng dimensions ổn định như service/namespace/job template/result.

### 14.4. Dữ liệu logs/Events có vòng đời riêng

~~~bash
kubectl -n <NAMESPACE> logs pod/<POD_NAME> \
  -c <CONTAINER_NAME> --timestamps=true --tail=200
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Container logs còn trên node không bảo đảm tồn tại sau Pod/Job cleanup; Kubernetes Events có retention riêng và không là lịch sử vĩnh viễn. Với batch incident phải lưu **centralized logs, task result manifests và business ledger** theo nhu cầu điều tra/compliance.

### 14.5. Đường cảnh báo cần nhận diện “không chạy”

Alert chỉ dựa trên failure metrics **không phát hiện CronJob chưa từng tạo Job**: không Job nghĩa là không Job failure event. Cần monitor **expected schedule vs actual schedule** và business period deadline. Tương tự, Job Running mãi có thể không phát failure; phải có duration/progress heartbeat alert.

## 15. Quyền, quota và bảo mật khi chẩn đoán Job/CronJob

### 15.1. Các quyền API thông thường

Để đọc diagnosis, một identity có thể cần `get/list/watch` các resources `cronjobs.batch`, `jobs.batch`, `pods`, `events` và `get pods/log` trong namespace. **Đọc logs là quyền riêng**, có thể lộ dữ liệu/credentials; không tự cấp cho mọi user chỉ vì họ có quyền xem Job status.

~~~yaml
# ROLE chỉ minh họa cho namespace lab, chưa có RoleBinding.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: batch-troubleshooting-reader
  namespace: job-cron-troubleshoot-lab
rules:
  - apiGroups: ["batch"]
    resources: ["jobs", "cronjobs"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods", "events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

Role không tự cấp quyền đến user nếu thiếu RoleBinding. Các Events API/version có thể có resource `events.events.k8s.io` trong môi trường, nên kiểm permissions và API client phù hợp nếu không thấy Events.

### 15.2. Đừng cấp quyền deploy/exec chỉ để xem log

Quyền `create jobs`/`patch cronjobs` có thể kích hoạt scripts với side effects. Quyền `pods/exec` cho phép chạy lệnh trong process container và có thể đọc credentials. Hãy tách **reader, operator, release controller, incident break-glass** theo nhiệm vụ; log access có audit và tenant permissions.

### 15.3. ResourceQuota có thể chặn tạo Pod nhưng không chặn create Job object

Namespace có quota `requests.cpu`, `pods`, `count/jobs.batch` hoặc `requests.storage`. Một Job API object có thể được chấp nhận nhưng Pod create requests bị admission từ chối. Với `count/jobs.batch`, chính việc tạo Job có thể bị từ chối trước khi Job controller chạy.

~~~text
ResourceQuota count/jobs.batch hết:
  CronJob tạo Job thất bại ngay ở Job API create.

ResourceQuota requests.cpu hoặc pods hết:
  Job object có thể đã có;
  Job controller tạo Pod → Forbidden / FailedCreate.

Node thiếu CPU sau khi Pod được tạo:
  Pod tồn tại → Pending / FailedScheduling.
~~~

**Đây là ba giai đoạn khác nhau**, tránh nhầm lỗi quota với scheduling hay cron controller.

### 15.4. NetworkPolicy và Secrets có thể làm process “treo”

Job Pod đã Running nhưng không kết nối database/queue được có thể do NetworkPolicy, DNS, Service/EndpointSlice, mTLS, cloud IAM hoặc app credentials. Kiểm app logs/metrics và network test **chỉ trong scope được phép**, không vô hiệu toàn bộ egress policy.

Khi Pod báo `CreateContainerConfigError` vì thiếu Secret/ConfigMap, vấn đề xảy ra trước khi process start. Khi app chạy nhưng nhận 403 từ cloud object store, đó có thể là **cloud IAM** chứ không phải Kubernetes RBAC.

### 15.5. Không dùng serviceAccount đặc quyền cho CronJob runtime

Một CronJob script có thể bị khai thác hoặc nhận input không tin cậy. Nếu không gọi Kubernetes API, đặt `automountServiceAccountToken: false` và dùng ServiceAccount riêng. Nếu cần API, cấp RBAC tối thiểu và token projection hợp lệ; **không dùng cluster-admin token** để truy cập database hay object store. Cloud IAM riêng và Secret management phải được review.

## 16. Lab an toàn: CronJob suspend, Job thủ công, một Job thành công và một Job thất bại

**Mục tiêu:** phân biệt việc CronJob chưa tạo Job do `suspend: true` với một Job được tạo thủ công; quan sát Job `Complete`, một Job `Failed` do exit nonzero và `backoffLimit: 0`, các Pod attempts và cleanup. Không mô phỏng thanh toán/email, không truy xuất Secrets, không tạo log flood hoặc cố ý làm đầy node, không cần quyền truy cập cluster-wide.

### 16.1. Điều kiện trước lab

- Chạy **chỉ trên cluster thử nghiệm được phê duyệt**, không dùng namespace có workloads của người khác.
- Có quyền tạo namespace, ServiceAccount, CronJob, Job và đọc logs/Events trong namespace lab.
- Image BusyBox được phép sử dụng hoặc có mirror nội bộ, node đủ CPU/memory nhỏ.
- Nếu cluster enforce PSS Restricted, Pod template đã có các fields Linux thông dụng phù hợp; có thể cần điều chỉnh theo policy tổ chức.
- Namespace `job-cron-troubleshoot-lab` chưa thuộc sở hữu của người khác. Nếu đã tồn tại, **không apply/xóa** mà chọn namespace riêng mới và thay mọi references.
- Lab không cần truy cập internet từ container, database, queue, cloud APIs hay Kubernetes API token.

Preflight:

~~~bash
kubectl config current-context
kubectl auth whoami
kubectl auth can-i create namespaces
kubectl get namespace job-cron-troubleshoot-lab
kubectl get nodes
~~~

`get namespace` trả NotFound nếu chưa tạo là bình thường. Nếu không có quyền tạo namespace, hỏi platform cấp sẵn namespace test; không dùng admin token chia sẻ hoặc sửa RBAC để vượt quyền.

### 16.2. Tạo namespace riêng và ServiceAccount ít quyền

~~~bash
kubectl create namespace job-cron-troubleshoot-lab

# Chỉ trên namespace lab do bạn tạo và policy/cluster cho phép.
kubectl label namespace job-cron-troubleshoot-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl -n job-cron-troubleshoot-lab create serviceaccount batch-runner
kubectl -n job-cron-troubleshoot-lab get serviceaccount batch-runner
~~~

Lab **không tạo RoleBinding/ClusterRoleBinding** cho `batch-runner`; Pod tắt auto-mount token vì chỉ in log vô hại. Trong cluster có các grants toàn cục, sự vắng mặt RoleBinding riêng của lab **không chứng minh ServiceAccount hoàn toàn không có effective permissions**, nhưng nó không cần sử dụng Kubernetes API.

### 16.3. CronJob an toàn, mặc định tạm dừng

Lưu `cronjob-suspended.yaml`:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: safe-scheduled-demo
  namespace: job-cron-troubleshoot-lab
spec:
  schedule: "*/5 * * * *"
  timeZone: "Etc/UTC"
  suspend: true
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 180
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      completions: 1
      parallelism: 1
      backoffLimit: 0
      activeDeadlineSeconds: 120
      ttlSecondsAfterFinished: 1800
      template:
        spec:
          restartPolicy: Never
          serviceAccountName: batch-runner
          automountServiceAccountToken: false
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            runAsGroup: 10001
            seccompProfile:
              type: RuntimeDefault
          containers:
            - name: demo
              image: docker.io/library/busybox:1.36
              imagePullPolicy: IfNotPresent
              command: ["/bin/sh", "-c"]
              args:
                - |
                  echo '{"event":"demo_started","run":"safe-manual-job"}'
                  i=1
                  while [ "$i" -le 3 ]; do
                    echo "{\"event\":\"demo_progress\",\"step\":$i}"
                    i=$((i+1))
                    sleep 2
                  done
                  echo '{"event":"demo_completed","status":"ok"}'
                  exit 0
              resources:
                requests:
                  cpu: 10m
                  memory: 16Mi
                limits:
                  cpu: 100m
                  memory: 64Mi
              securityContext:
                allowPrivilegeEscalation: false
                readOnlyRootFilesystem: true
                capabilities:
                  drop: ["ALL"]
~~~

Giải thích các giới hạn:

- `suspend: true`: CronJob không tự tạo Jobs theo lịch; **đây là trạng thái lab mặc định**.
- `schedule: "*/5 * * * *"` chỉ minh họa lịch; không cần chờ 5 phút để làm lab.
- `concurrencyPolicy: Forbid` dành cho các Jobs do chính CronJob scheduler tạo; **không phải khóa cho Job tạo thủ công**.
- `backoffLimit: 0` tránh lặp process sau một Pod failure thông thường, giảm rủi ro khi thử.
- `activeDeadlineSeconds: 120` giới hạn Job active duration theo controller semantics.
- `ttlSecondsAfterFinished: 1800` giữ Job logs/status một khoảng hữu hạn cho bài; đối với production cần retention policy riêng.
- Container chỉ in **năm JSON log events vô hại** rồi `exit 0`; không ghi network/DB/Secret/volume và không có vòng lặp vô hạn.

### 16.4. Dry-run và tạo CronJob

~~~bash
kubectl apply --dry-run=server -f cronjob-suspended.yaml
kubectl apply -f cronjob-suspended.yaml

kubectl -n job-cron-troubleshoot-lab get cronjobs
kubectl -n job-cron-troubleshoot-lab describe cronjob safe-scheduled-demo
kubectl -n job-cron-troubleshoot-lab get jobs
~~~

Kỳ vọng CronJob tồn tại và `SUSPEND=true`; **không có Job tự động mới** do CronJob này trong khi vẫn suspended. Nếu namespace có jobs khác không thuộc lab, đừng xóa chúng. Nếu có Job mới bất ngờ, kiểm creator/ownerReferences và CronJob status trước khi suy rằng suspend không hiệu quả.

### 16.5. Tạo Job thủ công từ CronJob template

~~~bash
kubectl -n job-cron-troubleshoot-lab create job manual-success \
  --from=cronjob/safe-scheduled-demo

kubectl -n job-cron-troubleshoot-lab get jobs,pods -o wide
kubectl -n job-cron-troubleshoot-lab wait \
  --for=condition=complete job/manual-success --timeout=180s
kubectl -n job-cron-troubleshoot-lab describe job manual-success
kubectl -n job-cron-troubleshoot-lab logs job/manual-success \
  --timestamps=true --tail=50
~~~

**Điểm khác biệt quan trọng:** `kubectl create job --from=cronjob/...` **lấy Job template để tạo Job độc lập bằng thao tác thủ công**. Nó có thể chạy **dù CronJob vẫn suspend**, vì `suspend` chỉ chặn **CronJob controller lập lịch Jobs mới**, không chặn operator có RBAC create Jobs. Job này không phải một kỳ lịch tự động và không nên được dùng để kiểm chính xác `concurrencyPolicy: Forbid`.

Kỳ vọng Job đạt `Complete`, Pod `Succeeded`, exit code 0, logs có `demo_started`/`demo_progress`/`demo_completed`. Nếu Job không có Pod, đọc Job Events; nếu Pod Pending, đọc scheduler/image events; nếu `wait` timeout, không tạo lại Job ngay, hãy điều tra đúng tầng.

### 16.6. Đọc Pod UID, container status và logs

~~~bash
kubectl -n job-cron-troubleshoot-lab get pods \
  -l batch.kubernetes.io/job-name=manual-success -o wide

kubectl -n job-cron-troubleshoot-lab get job manual-success \
  -o jsonpath='{.status.succeeded}{"\n"}{.status.conditions}{"\n"}'

kubectl -n job-cron-troubleshoot-lab get pods \
  -l batch.kubernetes.io/job-name=manual-success \
  -o jsonpath='{range .items[*]}{.metadata.name}{" => "}{.status.phase}{"\n"}{end}'
~~~

Nếu label selector trên version cũ không ra Pod, kiểm `Job.spec.selector` và labels thực tế thay vì sửa nhãn Pod bằng tay.

### 16.7. Job thất bại có kiểm soát để xem backoffLimit

Lưu `job-failure-demo.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: manual-failure
  namespace: job-cron-troubleshoot-lab
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 0
  activeDeadlineSeconds: 120
  ttlSecondsAfterFinished: 1800
  template:
    spec:
      restartPolicy: Never
      serviceAccountName: batch-runner
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: demo
          image: docker.io/library/busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo '{"event":"expected_demo_failure","reason":"test_exit_nonzero"}'
              exit 7
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
~~~

Chạy chỉ trên namespace lab:

~~~bash
kubectl apply --dry-run=server -f job-failure-demo.yaml
kubectl apply -f job-failure-demo.yaml
kubectl -n job-cron-troubleshoot-lab get job manual-failure -w
~~~

Sau khi Job có condition Failed, dừng watch bằng Ctrl+C và xem:

~~~bash
kubectl -n job-cron-troubleshoot-lab describe job manual-failure
kubectl -n job-cron-troubleshoot-lab get pods \
  -l batch.kubernetes.io/job-name=manual-failure -o wide
kubectl -n job-cron-troubleshoot-lab logs job/manual-failure \
  --timestamps=true --tail=50
~~~

Kỳ vọng Job `Failed` do Pod process exit 7; `backoffLimit: 0` ngăn những retries thông thường tiếp theo. Trường hợp cluster policy hoặc runtime không cho start, Job có thể fail vì lý do khác; đọc Events/status thay vì ép kết quả mẫu.

**Đây là thất bại có chủ đích nhưng không có side effect**: script không gọi external API, không truy cập network và không ghi dữ liệu. Không dùng phiên bản “thất bại chủ động” với production email/payment/database.

### 16.8. Đối chiếu với CronJob vẫn suspend

~~~bash
kubectl -n job-cron-troubleshoot-lab get cronjob safe-scheduled-demo \
  -o jsonpath='{.spec.suspend}{"\n"}{.status.lastScheduleTime}{"\n"}'
kubectl -n job-cron-troubleshoot-lab get jobs \
  --sort-by=.metadata.creationTimestamp
~~~

Hai Job `manual-success`/`manual-failure` là **Jobs thủ công trong namespace**; chúng không phải bằng chứng CronJob đã tự schedule. Để xác minh lịch tự động thực sự, platform có thể làm bài test riêng với CronJob không suspend và wait theo lịch trong **cluster cô lập**; không cần mở lịch tự động cho bài lab cơ bản.

### 16.9. Cleanup có kiểm soát

~~~bash
kubectl -n job-cron-troubleshoot-lab get cronjobs,jobs,pods,serviceaccounts
kubectl delete namespace job-cron-troubleshoot-lab
~~~

**Chỉ xóa namespace nếu bạn là owner và nó không chứa dữ liệu/tài nguyên của người khác.** Lab không tạo PVC hay external API calls. Xóa namespace có thể xóa local Pod logs, còn central backend có thể lưu lại theo retention policy. **Đừng xóa Jobs production để “reset” khi chưa biết side effects và evidence**.

## 17. Bảng troubleshooting tổng hợp theo triệu chứng

Đừng bắt đầu bằng thay `backoffLimit` hoặc `concurrencyPolicy` khi chưa xác định đúng tầng. Bảng sau là bản đồ chẩn đoán đầu tiên, không thay kết quả từ Events/logs/runtime metrics.

| Triệu chứng | Nguyên nhân có thể | Kiểm tra / bước tiếp theo |
| --- | --- | --- |
| Đến giờ nhưng không có Job | CronJob `suspend: true` | `get cronjob -o yaml`, owner change/audit |
| CronJob không tạo Job ở giờ business mong muốn | `schedule` hoặc `timeZone` sai; DST | Cron expression, UTC instants, timezone IANA |
| CronJob bỏ lỡ vài lịch trong outage | `startingDeadlineSeconds` quá ngắn, controller unavailable | Last schedule, Events, schedule window, controller health |
| Nhiều missed schedules, controller báo quá nhiều | Reconcile gap/suspend lâu | Logs/Events, `startingDeadlineSeconds`, backlog reconciliation |
| `Forbid` khiến giờ tiếp theo bị skip | Job cũ vẫn `active` | Job duration, Pod progress, deadline, dependency |
| `Replace` làm tác vụ cũ dở dang | Job trước bị terminate để thay thế | Job/Pod creation/deletion times, external commit ledger |
| CronJob Active không giảm dù Pod dường như xong | Sidecar, Job conditions, controller delay | ContainerStatuses tất cả containers, Job status |
| CronJob không tạo Job vì quota Jobs | `count/jobs.batch` đã chạm hard | CronJob Events, ResourceQuota used/hard |
| Có Job object nhưng không Pod | Job `suspend:true`, `parallelism:0` | Job spec, conditions, Events |
| Có Job object nhưng Pod `FailedCreate` | ResourceQuota/PSA/LimitRange/webhook | `describe job`, namespace policies |
| Có Job object nhưng SA not found | ServiceAccount sai/xóa | Job Pod template `serviceAccountName` |
| Pod `Pending`, `Insufficient cpu` | Node thiếu CPU allocatable theo requests | Pod Events, requests/node capacity |
| Pod `Pending`, `unbound PVC` | StorageClass/CSI/provisioning | PVC Events, volumeBindingMode/topology |
| `ImagePullBackOff` | Registry auth, image digest/tag, network/policy | Pod Events, imagePullSecrets/registry |
| `CreateContainerConfigError` | Secret/ConfigMap missing hoặc env invalid | Pod spec references, Events |
| Container `CrashLoopBackOff` | Entrypoint exit nonzero, restartPolicy OnFailure | `--previous`, restart count, exit code |
| Nhiều failed Pods dù `parallelism:1` | Job retry/eviction/reconcile | BackoffLimit, Pod UIDs/ownerReferences |
| Job đã `Failed` và không tạo Pod nữa | Backoff exhausted, deadline hoặc podFailurePolicy | Job conditions, `describe job` |
| Pod `Running` mãi | App chờ I/O/lock/queue, sleep/server main process | Logs, heartbeat, thread/trace, external dependency |
| App đã log success nhưng Job chưa Complete | Process còn sống, sidecar chưa kết thúc, completions khác | ContainerStatuses và Job conditions |
| Job `Complete` nhưng output thiếu | App exit 0 quá sớm, enqueue chưa commit | Business ledger/checkpoint/record counts |
| Job `Complete` mà side effect gấp đôi | Retry ở Pod hoặc HTTP client; duplicate schedule | Business operation keys, external API request IDs |
| Hai Job gần nhau | Lịch khác, catch-up, manual Job, hai CronJobs | Owner, creation/scheduled instants, audit |
| CronJob vẫn suspend nhưng có Job | Manual `kubectl create job --from` hoặc producer khác | Job ownerReferences/audit creator |
| Job status `Failed` do `DeadlineExceeded` | Job activeDeadlineSeconds | Runtime/timeout/dependencies, app cancellation |
| Hết backoff nhưng app lỗi input vĩnh viễn | Không phân biệt retryable vs permanent | App error classification, podFailurePolicy |
| Job có nhiều Pods đúng `parallelism` | Parallel workload hoặc Indexed | completions/parallelism/completionMode |
| Indexed Job cùng index chạy lại | Retry/replacement hoặc duplicate attempt | completedIndexes/failedIndexes, ledger index |
| Không tìm được old Job/Pod | TTL/history cleanup, Pod GC | Central logs, metrics, audit, business run ledger |
| Job bị OOMKilled khi xử lý dữ liệu lớn | Memory limit hoặc node pressure | Container state, memory metrics, input sizes |
| Job chậm do CPU throttling | CPU limit quá thấp | CPU throttling, SLO, resource requests/limits |
| API Job created nhưng script không gọi được DB | Egress NetworkPolicy, DNS, credentials, DB lock | App logs/metrics, network/service/IAM |
| CronJob chạy hai lần trong ngày DST | Timezone clock transition, period semantics | UTC scheduled instants, business date keys |
| `kubectl logs job/...` thiếu một số attempts | Chỉ chọn Pod subset, Pod cleanup | List all Pods by owner/selector, central logs |
| HPA/Deployment được dùng thay Job | Process exit 0 nhưng Deployment restart | Workload kind/`restartPolicy`, chọn Job cho batch |
| Nhiều Jobs tồn tại quá lâu | TTL/history không phù hợp hoặc Jobs active hung | Conditions, cleanup policy, alert tuổi |

### 17.1. Chẩn đoán bằng nguyên tắc “có tồn tại đối tượng không?”

~~~text
CronJob object có?
  Không → RBAC/manifest/namespace/đối tượng bị xóa.
  Có
  ├─ Job object cho kỳ lịch có?
  │   Không → CronJob scheduling/suspend/deadline/concurrency,
  │            Job object quota/admission.
  └─ Có
      ├─ Pod object có?
      │   Không → Job suspend/parallelism/backoff/FailedCreate.
      └─ Có
          ├─ Pod scheduled/start container?
          │   Không → scheduler/image/volume/SA/runtime.
          └─ Có
              ├─ Process exit?
              │   Không → script/dependency/timeouts/cancellation.
              └─ Có
                  ├─ Exit 0 + completions đủ?
                  │   Không → retry/Job condition/completions.
                  └─ Có → xác minh business commit/dedup.
~~~

Trước mỗi nhánh, xem đúng namespace/context/time window; không dùng duy nhất tên Pod cũ vì Pod UID có thể đã đổi do Job retry hoặc cleanup.

### 17.2. Các command patterns giúp giữ bằng chứng

~~~bash
# Read-only và giới hạn output.
kubectl -n <NAMESPACE> get cronjob <CRONJOB> -o yaml
kubectl -n <NAMESPACE> get job <JOB> -o yaml
kubectl -n <NAMESPACE> describe job <JOB>
kubectl -n <NAMESPACE> get pods \
  -l batch.kubernetes.io/job-name=<JOB> -o wide
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl -n <NAMESPACE> describe resourcequota
~~~

Với outage kéo dài và resource churn nhanh, API Events có thể đã hết retention. Cần central logs/audit/controller metrics hoặc dữ liệu application ledger từ hệ thống của owner. Không cố tái tạo lỗi bằng lệnh mutate trên production chỉ để có Event mới.

## 18. Sáu tình huống thực tế cần tách Kubernetes status khỏi business outcome

### 18.1. Case 1 — CronJob không chạy sau thời gian suspend dài

**Bối cảnh:** CronJob `billing-sweep` có lịch mỗi phút, bị suspend trong một buổi bảo trì dài. Khi unsuspend, người vận hành thấy không có hàng trăm Jobs được tạo để xử lý toàn bộ các mốc bị lỡ; controller có warning missed schedules.

**Giải thích:** CronJob controller không là durable business queue; missed schedule accounting có window/giới hạn xử lý, và `startingDeadlineSeconds` có thể loại những mốc quá trễ. Unsuspend không cam kết replay mọi phút đã bỏ.

**Hướng xử lý:**

1. Xác nhận period nghiệp vụ nào thực sự chưa được xử lý từ ledger, không dựa chỉ vào số Jobs.
2. Chốt deadline cho backfill/replay, quyền duyệt và nguồn dữ liệu.
3. Tạo Jobs backfill theo **business period idempotency key**, có rate limit và concurrency kiểm soát.
4. Đặt CronJob policy để sau maintenance bỏ lịch quá hạn hoặc catch-up theo yêu cầu.
5. Cảnh báo nếu backlog business periods tăng, không chỉ kiểm `lastScheduleTime`.

**Bài học:** missed schedules là vấn đề **lịch điều phối**, còn khôi phục dữ liệu là **quy trình nghiệp vụ**.

### 18.2. Case 2 — Forbid làm tất cả các đợt sau bị skip

**Bối cảnh:** `report-generation` chạy mỗi 10 phút và dùng `concurrencyPolicy: Forbid`. Một đợt chờ DB lock nhiều giờ nên các đợt sau không được tạo.

**Giải thích:** Forbid làm đúng trách nhiệm tránh overlap của CronJob, nhưng không tự phát hiện Job hung. Đổi thành Allow có thể tạo nhiều Jobs chờ cùng DB lock, làm tăng tải và side effects.

**Hướng xử lý:** đo progress heartbeat/DB lock wait, đặt client+overall timeouts, `activeDeadlineSeconds` có tính toán, cảnh báo active job age và xử lý backlog qua ledger. Khi DB được giải quyết, chỉ retry theo idempotency policy.

**Bài học:** cấu hình concurrency không thay **timeout và app liveness**.

### 18.3. Case 3 — Email gửi hai lần dù CronJob Forbid và Job completions=1

**Bối cảnh:** CronJob chạy hằng ngày, Forbid, Job `completions=1, parallelism=1`. Pod gửi email thành công nhưng node mất kết nối trước khi Pod exit 0 được ghi nhận; Job sau đó retry.

**Giải thích:** Forbid điều tiết lịch của CronJob, không ngăn **replacement Pod attempts** của Job. External provider có thể đã thực thi email.

**Giải pháp:** business notification key theo `event_id + recipient`, provider idempotency key khi hỗ trợ, durable processed ledger trước/đúng lúc send theo transaction/compensation design, kiểm response uncertainty trước retry. Không dùng Pod UID làm idempotency key vì sẽ đổi.

**Bài học:** **exactly-once side effect** cần kiến trúc ứng dụng, không đến từ Job controller.

### 18.4. Case 4 — Job được tạo nhưng Pod không xuất hiện vì quota

**Bối cảnh:** CronJob tạo Job thành công, UI thấy Job `Active=0`. ResourceQuota namespace đã đạt `pods` và `requests.cpu`. Job Events báo `FailedCreate: exceeded quota`.

**Phân tích:** CronJob lịch hoạt động, Job controller có request tạo Pod, **API server từ chối Pod**. Không phải lỗi cron expression hay scheduler. Tăng số CronJobs/retries chỉ làm thêm API requests.

**Hướng xử lý:** tính resources mỗi Pod gồm sidecar/init/overhead, số concurrent Jobs, quota used/hard, limits và scheduler capacity. Giảm workloads không cần, chỉnh requests thực hoặc nâng đúng quota qua owner/approval; quan sát Pod creation & business completion sau thay đổi.

**Bài học:** **Job API accepted** khác với **Pod API accepted**.

### 18.5. Case 5 — Job Running mãi dù script đã log “done”

**Bối cảnh:** một Job chạy code batch, app log `processing_completed` và exit 0, nhưng Job vẫn không Complete. Sidecar thường xuyên in metrics/giữ process chạy vĩnh viễn.

**Điều tra:** xem `status.containerStatuses` của mọi regular container và initContainers, Pod phase, Job `completions` và policy injected sidecars. Nếu sidecar triển khai như regular container còn sống, Pod có thể không đạt phase terminal.

**Hướng xử lý:** điều chỉnh lifecycle của sidecar theo phiên bản hỗ trợ native sidecars hoặc trusted injected sidecar policy; không kill production Pods một cách tùy tiện khi đang flush dữ liệu. Thử Job template trên staging trước.

**Bài học:** main container log “done” không phải bằng chứng **toàn Pod đã hoàn tất**.

### 18.6. Case 6 — Indexed shards chạy lại khi controller mất Pod

**Bối cảnh:** Job `completionMode: Indexed, completions=20, parallelism=5` chạy phân tích theo shard. Một Pod index 7 mất node sau khi ghi kết quả vào object store, Job tạo attempt thay. Object store có hai output objects vì key dùng Pod UID.

**Giải thích:** Indexed Jobs giúp gán index ổn định, **không bảo đảm exactly-once code execution**. Pod UID thay, output key thay; hệ thống coi hai attempts là hai outputs.

**Giải pháp:** dùng key dựa trên `business_run_id + completion_index`, conditional put/transaction/fencing hoặc atomic publish, verification checksum và cleanup output tạm; chỉ mark index complete khi external result đã commit theo protocol. Có thể dùng per-index backoff policy khi cluster hỗ trợ để kiểm retries.

**Bài học:** định danh **đơn vị công việc** cần ổn định qua các Pod replacements.

## 19. Runbook vận hành 12 bước: sửa đúng tầng và tránh tạo tác dụng phụ trùng

### Bước 1 — Xác minh context, namespace, owner và thời gian

Ghi cluster context, namespace, CronJob/Job name/UID, schedule, timezone, business period ID và thời điểm incident theo UTC. Xác minh user được phép đọc logs/events và nhiệm vụ chẩn đoán. Không lấy một tên Job có thể trùng ở namespace khác làm bằng chứng.

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get cronjobs,jobs,pods -o wide
~~~

### Bước 2 — Đóng băng quyết định tạo thêm tác vụ

Nếu incident có nguy cơ duplicate payment/email hoặc data corruption, **không trigger thêm Job** trước khi xác minh side effects. Cân nhắc quy trình kiểm soát scheduling của owner, nhưng không tự suspend/xóa production CronJob khi chưa có authorization. Có thể cần điều phối với người phụ trách nghiệp vụ vì bỏ một kỳ lịch có thể cũng gây thiệt hại.

### Bước 3 — Xác minh CronJob schedule layer

Đọc `schedule`, `timeZone`, `suspend`, `startingDeadlineSeconds`, `concurrencyPolicy`, `lastScheduleTime` và Events. Tính UTC instants cho những kỳ cần chạy. Kiểm Jobs được tạo tự động (ownerReferences/scheduled timestamp) so với Jobs thủ công.

### Bước 4 — Nối CronJob → Job → Pod bằng UIDs/ownerReferences

Phân biệt Job API object không tồn tại, Job tồn tại không có Pod và Pod đã tồn tại. Nếu Job tạo từ CronJob đã qua cleanup, dùng central logs/audit/business ledger; không giả định không có object nghĩa là không chạy.

### Bước 5 — Chọn nhánh: admission, scheduler hay runtime

~~~text
Không có Job → CronJob schedule/suspend/deadline/concurrency hoặc Job create quota.
Job có, không Pod → Job spec/controller/admission/quotas.
Pod Pending → scheduler/CSI/affinity/taints.
Container chưa start → image/Secret/config/runtime.
Pod Running → script/health/dependency/progress.
Pod Failed → exit code/retry/backoff/deadline.
Job Complete → verify external business result.
~~~

### Bước 6 — Kiểm side effects trước khi retry

Đọc operation ID ở DB/provider/message ledger, trạng thái commit, các external request IDs, thời điểm có response/timeout và output artifacts. Hỏi: “Có thể lần trước đã hoàn tất business action nhưng Kubernetes không ghi nhận success không?”. Nếu chưa xác định, **không chạy lại bằng key khác**.

### Bước 7 — Phân loại lỗi retryable hay permanent

Transient network/rate limits có thể retry có backoff; input/schema/permission sai thường cần fail fast/manual review. Node issues có thể cần relocation/replacement; OOM do footprint quá thấp cần memory analysis, không chỉ thêm retries. Khi dùng `podFailurePolicy`, đảm bảo version/requirements phù hợp và được review.

### Bước 8 — Sửa cơ chế đúng tầng

| Tầng | Cách sửa phù hợp |
| --- | --- |
| CronJob | Chuẩn hóa schedule/timeZone, suspend policy, starting deadline, missed backlog |
| CronJob overlap | Chọn concurrencyPolicy phù hợp, kết hợp business lease/idempotency |
| Job | backoff/deadline/parallelism/completionMode, Pod template và lifecycle |
| Pod admission | ResourceQuota, LimitRange, PSA/webhook/ServiceAccount |
| Scheduler | Node pool, requests, affinity/taints, PVC topology |
| Kubelet/runtime | Image, mounts, permissions, OOM/eviction |
| Application | Exit codes, timeouts, retry classification, shutdown/checkpoint |
| External operations | Stable idempotency keys, transactions/outbox/lease/fencing |

Không khởi tạo lại Job production chỉ để kiểm CronJob schedule khi chưa đánh giá tác dụng phụ.

### Bước 9 — Ước lượng capacity và chi phí khi thay retries/concurrency

Tính peak:

~~~text
Max concurrently active Jobs × parallel Pods per Job
  × effective requests/limits mỗi Pod
  + sidecars/init/overhead
  + rollout/backfill overlap nếu có
~~~

Ví dụ 5 Jobs active với `parallelism=4` có thể tạo khoảng 20 Pods đồng thời, chưa tính transient replacements. Nếu mỗi Pod request 250m CPU thì cần khoảng 5 CPU requests budget cho nhóm này, ngoài các workloads khác. Check ResourceQuota và node capacity riêng. Tăng `backoffLimit`/`parallelism` có thể tạo retry storms và external rate-limit incidents.

### Bước 10 — Kiểm nghiệm trên staging/lab an toàn

Dùng fake input, fake external provider/mock, unique business run IDs và integration tests cho các điểm crash sau commit/ACK timeout, thời gian đến hạn, suspend/resume và duplicate requests. Với hệ thống có tác vụ không hoàn tác được, không kiểm duplicate trên production bằng giao dịch thật.

### Bước 11 — Rollout và xác minh cả Kubernetes status lẫn business result

Theo dõi CronJob scheduled instants, Jobs created, Pods ready/terminated, duration, backoff, downstream errors, processed/failed item counts và số business keys completed. Khi test recovery, đảm bảo các kỳ business bị missed đã được reconcile, không chỉ thấy một Job mới Complete.

### Bước 12 — Hoàn tất incident và ngăn tái phát

Ghi root cause thuộc tầng nào; timeline UTC; số attempts; kết quả commit, duplicate/missing business operations; policy changes; quota/node side effects; alert/retention gaps; owner và hành động follow-up. Đưa cấu hình CronJob/Job vào nguồn trạng thái mong muốn (GitOps/IaC) thay vì patch tạm rồi để reconciliation trả về cấu hình cũ.

### 19.1. Mẫu biên bản incident

~~~text
Incident: daily-settlement-missed-2026-11-29
Namespace/cluster: <redacted context>
CronJob UID: <recorded>
Expected period: 2026-11-28 (business calendar)
Expected scheduled UTC instant: <recorded>
Actual Job(s): <names / UIDs / create timestamps>
Pod attempts: <names / UIDs / exit codes>
CronJob policy: schedule, timeZone, suspend, startingDeadlineSeconds, concurrency
Job policy: backoffLimit, activeDeadlineSeconds, parallelism, completions
Observed symptom: <no Job / FailedCreate / Pending / hung / duplicate>
External state: <not started / partial / committed / uncertain>
Business idempotency key: <non-secret identifier>
Root cause: <layer + evidence>
Recovery action: <approved steps>
Verification: <Job status + business ledger>
Follow-up: <owner / SLO / alert / tests>
~~~

Không đưa bearer token hoặc raw customer PII vào biên bản. Một trạng thái “uncertain” về external side effect cần được điều tra như một rủi ro riêng, không tự ép thành Failed hay Complete theo Kubernetes status.

## 20. Những chống-mẫu thiết kế khiến lỗi khó sửa hơn

| Chống-mẫu | Vì sao nguy hiểm | Thay bằng |
| --- | --- | --- |
| `concurrencyPolicy: Forbid` được coi là global exactly-once | Không bảo vệ retry/manual Job/other CronJobs | Business idempotency + locks/reconciliation |
| `backoffLimit` rất cao để “chắc chạy” | Retry storm, duplicate external operations, cost | Lỗi retryable rõ, bounded retries/backoff |
| `activeDeadlineSeconds` không có và app chờ I/O vô hạn | Job hung, Forbid chặn schedules, giữ resources | App timeout + Job deadline + progress alerts |
| `startingDeadlineSeconds` cực nhỏ | Controller có thể không kịp xử lý lịch | Time window phù hợp SLO và cadence |
| CronJob unsuspend ngay sau outage dài | Catch-up bất ngờ hoặc missed schedules không mong đợi | Kế hoạch business backfill, deadline, idempotency |
| `Replace` cho thanh toán không thể hủy | External commit dở/trùng | Forbid/queue + idempotent cancellation/reconciliation |
| Dùng Pod UID làm business idempotency key | Retry tạo UID khác | Stable operation/period/index key |
| Ghi dữ liệu ở `emptyDir` rồi coi là checkpoint bền | Pod/node mất làm mất checkpoint | Durable ledger/DB/object store với atomic commit |
| Một Job có nhiều workers cùng scan tất cả records | Mỗi worker xử lý lại toàn bộ | Queue atomic claim hoặc Indexed partitioning |
| Main container kết thúc nhưng regular sidecar ngủ mãi | Pod không terminal, Job không Complete | Native sidecar/lifecycle phù hợp |
| `kubectl delete pod` để giải quyết hung | Controller tạo lại attempt; side effect có thể lặp | Xác định dependency/commit rồi can thiệp có kiểm soát |
| Xóa tất cả Jobs đã Failed ngay | Mất exit codes/logs/Events | TTL/history + central logs/metrics |
| Chỉ alert Job failures | CronJob không tạo Job thì không có failure | Expected schedule vs actual + business deadlines |
| Tăng quota khi Pod chưa schedule | Quota không tạo node capacity | Scheduler/node constraints/capacity review |
| Tăng node khi API đã quota reject | Node mới không nới namespace quota | Sửa ResourceQuota/requests theo owner |
| Chạy CronJob từ CI và Kubernetes cùng lúc | Hai scheduler cùng tác động business period | Một nguồn sở hữu schedule hoặc coordination |
| Bật DEBUG và in payload khi Job lỗi | Có thể rò Secrets/PII, log flood | Structured sanitized logs, trace IDs, bounded verbosity |
| Manual retry không có approval/audit | Khó giải thích duplicate/loss | Runbook với business key, owner, logs, idempotency |

## 21. Câu hỏi tự kiểm tra

**1. CronJob trực tiếp tạo Pod hay tạo Job?**  
CronJob controller tạo **Job**, Job controller mới quản lý việc tạo Pods và completions.

**2. Job `completions=1` có đảm bảo script chỉ được thực thi một lần?**  
Không. Pod/container có thể retry/restart/recreate, và side effects có thể đã xảy ra trước khi attempt thất bại.

**3. CronJob `suspend: true` có hủy Job đang chạy không?**  
Không. Nó ngăn CronJob tạo các Jobs mới theo lịch; Jobs hiện hữu có lifecycle riêng.

**4. `Job.spec.suspend:true` khác `CronJob.spec.suspend:true` như thế nào?**  
Job suspension ngăn quản lý/tạo Pods mới và có thể terminate active Pods; CronJob suspension ngăn tạo Job theo lịch.

**5. `startingDeadlineSeconds` và `activeDeadlineSeconds` khác nhau ở đâu?**  
CronJob starting deadline giới hạn độ trễ **bắt đầu Job từ lịch**; Job active deadline giới hạn **thời gian Job hoạt động**.

**6. Tại sao `startingDeadlineSeconds=2` có thể gây missed schedules?**  
Controller kiểm lịch theo chu kỳ, thường khoảng 10 giây; window quá ngắn có thể không được xét kịp.

**7. Một CronJob chạy mỗi phút bị suspend nhiều giờ có chắc tạo lại mọi Job khi mở không?**  
Không. Missed schedules có window/giới hạn số lịch bị lỡ và phụ thuộc policy.

**8. Lịch `30 2 * * *` có luôn tạo đúng một mốc UTC mỗi ngày không?**  
Không nếu dùng timezone có DST; phải xem scheduled UTC instants và business period.

**9. `concurrencyPolicy: Forbid` có ngăn Job tạo thủ công từ CronJob template không?**  
Không. Nó áp cho các Jobs do **cùng CronJob scheduler** quản lý, không là global lock.

**10. `Replace` có bảo đảm Pod cũ không còn tác dụng phụ khi Job mới bắt đầu không?**  
Không. Termination/grace và external commits làm overlap hoặc partial side effects có thể xảy ra.

**11. Job object đã có nhưng không có Pod: xem gì đầu tiên?**  
Job spec `suspend/parallelism/backoff/conditions`, `describe job` và `FailedCreate` Events/quota/admission.

**12. Pod không được API chấp nhận vì quota có sinh `FailedScheduling` không?**  
Không cho lần tạo bị chặn. Scheduler chỉ xét Pod object đã tồn tại.

**13. Pod Pending với `Insufficient cpu` thì tăng ResourceQuota có bảo đảm chạy không?**  
Không. Scheduler/node capacity hoặc placement constraints mới là nút thắt.

**14. Pod `ImagePullBackOff` có phải lỗi script không thoát không?**  
Không. Container chưa start; cần kiểm image/registry/pull credentials/network.

**15. Job `parallelism=0` có thể không tạo Pod dù activeDeadlineSeconds chưa hết không?**  
Có. Parallelism 0 giới hạn số Pods active được tạo.

**16. Job Pod cho phép `restartPolicy: Always` không?**  
Không. Pod template cho Job phải dùng `Never` hoặc `OnFailure`.

**17. Với `OnFailure`, vì sao chỉ có một Pod nhưng ứng dụng đã chạy nhiều lần?**  
Kubelet có thể restart failed container trong cùng Pod; xem `restartCount` và `--previous`.

**18. Với `Never`, retry thường biểu hiện thế nào?**  
Job controller có thể tạo Pod mới sau failed Pod, mỗi Pod có UID/logs/exit code riêng.

**19. `backoffLimit: 0` có biến external operation thành exactly-once không?**  
Không. Nó hạn chế retry theo cơ chế Job, nhưng không bảo vệ controller uncertainty, HTTP retry, manual Job hoặc side effects đã commit.

**20. Tại sao nên phân loại permanent và transient errors?**  
Để tránh retry vô nghĩa với input sai hoặc permission lỗi, đồng thời retry có giới hạn với lỗi hạ tầng tạm thời.

**21. `podFailurePolicy` có thay idempotency ở ứng dụng không?**  
Không. Nó thay cách Job xử lý Pod failures, không kiểm external commits.

**22. Pod `Running` có đồng nghĩa đang xử lý dữ liệu bình thường không?**  
Không. Process có thể chờ DB lock, network, queue hoặc sleep vô hạn; cần heartbeat/progress metrics.

**23. App đã log “done”, Job vẫn Active: kiểm gì?**  
Process exit code, tất cả containers/init sidecars, Pod phase, completions và Job conditions.

**24. Job `Complete` có bảo đảm database transaction đã commit đủ không?**  
Không. Kubernetes dựa trên Pod exit/completion, business state phải được kiểm riêng.

**25. Indexed Job có chắc index 7 chỉ chạy một lần?**  
Không. Index ổn định để partition nhưng Pod attempt có thể retry hoặc tạm overlap.

**26. NonIndexed Job `completions=12, parallelism=3` có tự chia 12 items khác nhau cho Pods không?**  
Không. Work partition/queue claim thuộc ứng dụng.

**27. Vì sao Pod UID không nên là business idempotency key?**  
UID thay qua retry/replacement, trong khi một nghiệp vụ phải dùng cùng key qua attempts.

**28. Lease đã hết hạn có tự chặn old owner ghi external state không?**  
Không chắc. Cần fencing/version checks và idempotency ở resource đích.

**29. API timeout sau khi gửi email chứng minh email chưa gửi không?**  
Không. ACK có thể mất dù provider đã xử lý; phải reconcile cùng operation key.

**30. Để phát hiện CronJob không tạo Job, chỉ theo dõi Job failure metrics có đủ không?**  
Không. Cần monitor expected schedule/last run và business period deadlines.

**31. `successfulJobsHistoryLimit:0` có stop một Job đang hung không?**  
Không. History limit cleanup Jobs terminal, không phải deadline cho active Jobs.

**32. `ttlSecondsAfterFinished` có tương đương `activeDeadlineSeconds` không?**  
Không. TTL cleanup sau completion/failure; active deadline giới hạn thời gian Job hoạt động.

**33. Tại sao có thể không thấy Job từng chạy hôm qua?**  
CronJob history/Job TTL/garbage collection có thể xóa object; xem central logs/metrics/business ledger.

**34. Sửa CronJob `jobTemplate` có tự sửa Job đã tạo không?**  
Không. Job cũ thường giữ spec riêng, chỉ Jobs mới dùng template cập nhật.

**35. CronJob có Job khi `suspend:true` luôn nghĩa scheduler bị lỗi không?**  
Không. Job có thể đã tạo trước suspend hoặc do người dùng/công cụ tạo thủ công.

**36. Có thể chạy `kubectl create job --from=cronjob` để debug production payment an toàn không?**  
Không nếu chưa xác minh side effects/idempotency và approval; thao tác này tạo một execution mới.

**37. Một Job bị `OOMKilled`, tăng backoffLimit có sửa nguyên nhân không?**  
Không. Cần memory profiling/limits/input/resource policy; tăng retries có thể gây storm.

**38. Vì sao cần kiểm `ResourceQuota.count/jobs.batch` khác `pods`?**  
Quota Jobs có thể ngăn CronJob tạo Job; quota Pods/requests có thể cho Job tồn tại nhưng chặn Pod.

**39. Vì sao nên chuẩn hóa thời gian UTC?**  
Để đối chiếu schedule, creation/termination, timezone/DST, audit và business deadlines nhất quán.

**40. Điều gì xác nhận incident đã được xử lý xong?**  
Không chỉ Job Complete; phải chứng minh các business periods/items đã được commit đúng, không trùng, có alerts/controls ngăn tái diễn và evidence được giữ theo policy.

## 22. Checklist cuối bài và tài liệu tham khảo

| Kiểm tra | Kết quả mong muốn |
| --- | --- |
| Context/namespace đúng | Không xem hoặc sửa nhầm cluster |
| Expected schedule/UTC instants | Có mốc dự kiến và business period |
| `spec.timeZone` và DST | Không phụ thuộc implicit local time |
| `spec.suspend` của CronJob | Chủ động pause/resume theo owner |
| `startingDeadlineSeconds` | Window hợp lý, tránh missed/catch-up bất ngờ |
| `concurrencyPolicy` | Chọn theo overlap safety, không coi là exactly-once |
| `lastScheduleTime` và Job owner | Phân biệt auto vs manual job |
| Job `suspend`/`parallelism` | Hiểu lý do không tạo Pod |
| `backoffLimit` và `restartPolicy` | Biết attempts sẽ retry/restart kiểu gì |
| `activeDeadlineSeconds` | Không để process hung vô thời hạn |
| `completions`/`completionMode` | Business work partition đúng |
| `podFailurePolicy` (nếu dùng) | Permanent vs transient errors được phân loại |
| Pod admission | Quota, LimitRange, PSA, webhook, SA |
| Pod scheduling | Requests, nodes, affinity/taints, PVC topology |
| Runtime startup | Image, mounts, config, entrypoint |
| Process progress | Heartbeat, bounded I/O timeout, logs |
| Sidecar lifecycle | Job có thể đạt terminal Pod phase |
| External side effects | Operation keys, dedup, lease/fencing, outbox |
| API errors/timeouts | Có logic reconcile unknown commits |
| Retry thủ công | Có approval, run ID, no duplicate side effect |
| Job history/TTL | Có retention phù hợp và central logs |
| Quan sát “không chạy” | Expected schedule vs actual, không chỉ failures |
| Business success | Processed count/checkpoints/ledger |
| Cleanup an toàn | Không xóa production Job/Pod/PVC tùy tiện |
| Thử nghiệm | Namespace riêng, fake outputs, no real side effects |
| GitOps/ownership | Changes được review và theo dõi |

Tài liệu chính thức để đối chiếu với **phiên bản Kubernetes, admission, controller behavior và runtime thực tế**:

- [CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/) — schedule, timeZone, concurrencyPolicy, missed schedules, history.
- [Job](https://kubernetes.io/docs/concepts/workloads/controllers/job/) — completions, parallelism, backoff, deadline, Indexed Jobs, conditions.
- [Running Automated Tasks with a CronJob](https://kubernetes.io/docs/tasks/job/automated-tasks-with-cron-jobs/) — thực hành CronJob.
- [Fine Parallel Processing Using a Work Queue](https://kubernetes.io/docs/tasks/job/fine-parallel-processing-work-queue/) — queue/worker coordination.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod phases và container states.
- [Sidecar Containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/) — lifecycle native sidecars/Job behavior.
- [Kubernetes Events](https://kubernetes.io/docs/reference/kubernetes-api/cluster-resources/event-v1/) — events API/retention considerations.
- [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — quota Jobs/Pods/CPU/memory.
- [Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — defaulting/validation cho Pod resources.
- [Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — scheduler constraints.
- [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PVC/provisioning.
- [kubectl logs Reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/) — logs, previous attempts.
- [kubectl create job Reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_job/) — tạo Job từ CronJob template.
- [Kubernetes Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/) — container logs/retention.
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — workload security fields.
- [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — quyền Jobs/CronJobs/Pods/logs.
- [TTL-after-finished Controller](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/) — Job cleanup.

**Kết luận:** Khi Job hoặc CronJob không chạy, chạy trùng hay không hoàn tất, hãy bắt đầu từ **CronJob schedule/clock/timeZone/suspend/deadline/concurrency → Job object/controller/backoff/completions → Pod admission/scheduling/runtime → process exit/progress → business side effects**. Một Job có thể được tạo nhưng Pod bị quota từ chối; một Pod có thể Pending vì node, Running nhưng treo vì dependency hoặc Succeeded nhưng app chưa hoàn tất nghiệp vụ. **Kubernetes Job/CronJob không cung cấp exactly-once side effects**: `Forbid` chỉ hạn chế lịch của cùng CronJob, `backoffLimit` không bảo vệ trước external ACK uncertainty, Indexed Job không ngăn replay một index. Thiết kế an toàn cần **idempotency key ổn định, durable ledger/transaction/lease khi phù hợp, deadlines và retry policy có giới hạn**, kết hợp logs/Events/metrics, giám sát missed schedules và kết quả nghiệp vụ. Chỉ retry thủ công khi biết rõ trạng thái commit và có phê duyệt; kết thúc incident khi **cả Kubernetes desired state lẫn business outcome** đã được xác nhận.







