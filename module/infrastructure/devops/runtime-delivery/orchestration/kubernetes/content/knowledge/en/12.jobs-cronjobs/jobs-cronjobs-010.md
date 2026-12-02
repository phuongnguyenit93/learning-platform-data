# Theo dõi lịch sử Job và ngăn tác vụ định kỳ gây tác động ngoài ý muốn

Một tác vụ đồng bộ đơn hàng được thiết lập chạy hằng đêm bằng Kubernetes CronJob. Sáng hôm sau, hệ thống phát hiện có hai email xác nhận gửi cho cùng một khách hàng, trong khi bảng `kubectl get cronjobs` vẫn hiển thị `LAST SCHEDULE` bình thường. Một trường hợp khác: tác vụ dọn dữ liệu chậm hơn dự kiến; phiên chạy mới xuất hiện khi phiên cũ chưa xong và cả hai cùng xóa các bản ghi chung. Nếu chỉ biết khai báo `schedule`, rất khó giải thích và ngăn những sự cố này.

Trong chương **Job và CronJob**, bài học tập trung vào hai năng lực vận hành:

1. **Theo dõi lịch sử thực thi:** lần lịch nào đã kích hoạt Job, Job nào thành công/thất bại, Pod nào thực hiện, log/Events nào còn, dữ liệu nào phải lưu ngoài cluster.
2. **Kiểm soát tác động ngoài ý muốn:** tránh chạy chồng chéo, chạy trễ quá mức, khởi chạy bù không mong đợi, lặp tác động khi Pod retry hoặc CronJob tạo trùng Job.

Kiến thức này liên kết với nguyên tắc trạng thái mong muốn của Kubernetes: CronJob controller tạo Job theo lịch; Job controller theo dõi Pod cho tới khi đạt tiêu chí hoàn thành hoặc thất bại; kubelet chạy container. **Kubernetes quản lý nỗ lực thực thi, không tự bảo đảm giao dịch nghiệp vụ chỉ được áp dụng một lần.**

Sau bài học, bạn có thể:

- Lần theo quan hệ **CronJob → Job → Pod**, đọc condition, status và dấu thời gian để dựng lịch sử chạy.
- Dùng `kubectl get/describe/logs/events`, labels, ownerReferences và định dạng JSONPath/custom-columns để điều tra từng lần thực thi.
- Phân biệt `successfulJobsHistoryLimit`, `failedJobsHistoryLimit` và `ttlSecondsAfterFinished`, cũng như giới hạn lưu giữ log và Events.
- Cấu hình `concurrencyPolicy` (Allow/Forbid/Replace), `startingDeadlineSeconds`, `suspend` và `timeZone` theo yêu cầu nghiệp vụ.
- Giải thích **missed schedule**, việc chạy bù sau khi mở lại lịch và tại sao CronJob không bảo đảm exactly-once.
- Thiết kế idempotency key, locking, transaction và bảo vệ nghiệp vụ để hạn chế tác động của retry hoặc thực thi trùng.
- Thực hành tạo CronJob an toàn trong namespace riêng, truy vết lịch sử, kiểm chứng trạng thái và dọn dữ liệu lab.

## 1. Ba lớp điều khiển và câu hỏi cần quan sát

~~~mermaid
flowchart TD
    S["CronJob: lịch, concurrency, deadline"] --> CJ["CronJob controller"]
    CJ -->|"Đến lịch phù hợp"| J1["Job: một lần thực thi"]
    CJ -->|"Lịch khác"| J2["Job: lần thực thi khác"]
    J1 --> JC["Job controller"]
    J2 --> JC
    JC --> P["Pod(s): container chạy công việc"]
    P --> K["Kubelet và container runtime"]
    K --> RES["Exit code / logs / Events"]
    RES --> STATUS["Job status + conditions"]
    STATUS --> OBS["Quan sát / cảnh báo / lịch sử ngoài cluster"]
~~~

| Đối tượng | Trách nhiệm | Tín hiệu theo dõi chính |
| --- | --- | --- |
| **CronJob** | Quyết định khi nào tạo Job theo lịch và chính sách | `spec.schedule`, `timeZone`, `suspend`, `concurrencyPolicy`, `status.lastScheduleTime`, `status.lastSuccessfulTime`, `status.active` |
| **Job** | Đảm bảo công việc chạy đủ số lần hoàn thành theo cấu hình; xử lý retry/backoff | `status.active`, `succeeded`, `failed`, `startTime`, `completionTime`, condition `Complete`/`Failed` |
| **Pod** | Chạy một lần thực thi container cụ thể | `status.phase`, `containerStatuses[].state/lastState`, `restartCount`, log container, Events |
| **Ứng dụng và hệ thống dữ liệu** | Thực hiện tác động nghiệp vụ thực tế | Idempotency key, transaction ID, record đã xử lý, audit log, kết quả ghi dữ liệu |

Một CronJob có thể đang hoạt động bình thường **trong khi các Job gần đây thất bại**. Một Job có condition `Complete` chỉ cho biết controller nhận đủ tín hiệu hoàn thành từ Pod, **không chứng minh hệ thống bên ngoài đã nhận dữ liệu đúng một lần**. Cần quan sát cả Kubernetes lẫn kết quả nghiệp vụ.

### 1.1. Ownership giúp xác định lịch sử đúng nguồn

Job do CronJob tạo thường có `metadata.ownerReferences` trỏ tới CronJob. Pod do Job quản lý có owner reference trỏ tới Job. Các tên Job thường bắt đầu bằng tên CronJob và có hậu tố do controller tạo, nhưng **không được coi tiền tố tên là bằng chứng sở hữu**.

~~~text
CronJob/report-export
├── Job/report-export-<suffix-A>  → Pod(s), logs, Complete
├── Job/report-export-<suffix-B>  → Pod(s), logs, Failed
└── Job/report-export-<suffix-C>  → Pod(s), logs, đang Active
~~~

UID của CronJob, Job và Pod giúp phân biệt các đối tượng được xóa rồi tạo lại trùng tên. Job được tạo thủ công từ template tương tự **không nên được tự động gộp vào lịch sử chạy đúng giờ** chỉ vì tên hoặc labels giống nhau; xác định nguồn tạo thực tế bằng metadata, owner references và audit trail.

## 2. Job hoàn thành và thất bại theo cơ chế nào?

Một Job thông thường dùng `batch/v1`, khai báo Pod template và số lần cần hoàn thành. Nó không tương đương Deployment: Deployment duy trì workload lâu dài, còn Job thường kết thúc sau khi đạt tiêu chí công việc.

Ví dụ Job một lần:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: nightly-report-manual
  namespace: batch-history-lab
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: report
          image: docker.io/library/busybox:1.36
          command: ["sh", "-c", "date -u; echo 'Report demo completed'; exit 0"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
~~~

### 2.1. Các trường quyết định số lần cố gắng

| Trường | Ý nghĩa | Điều cần lưu ý |
| --- | --- | --- |
| `completions` | Số Pod hoàn thành thành công cần có với Job non-indexed tương ứng | Không nhất thiết là số lần tác động nghiệp vụ, vì Pod có thể retry hoặc chạy trùng |
| `parallelism` | Số Pod thường có thể chạy song song cho Job | Tăng song song có thể gây tranh chấp tài nguyên/ghi trùng |
| `backoffLimit` | Giới hạn số lần thất bại/retry mà Job controller xem xét trước khi đánh dấu thất bại | Mặc định phổ biến là 6 nếu không cấu hình; cách đếm còn tùy restart policy và tính năng |
| `activeDeadlineSeconds` | Giới hạn thời gian Job có thể chạy kể từ khi bắt đầu | Có thể khiến Job thất bại và Pod bị chấm dứt dù còn retry budget |
| `template.spec.restartPolicy` | `Never` hoặc `OnFailure` cho Pod của Job | `OnFailure` có thể restart container trong cùng Pod; `Never` thường khiến Job tạo Pod thử lại khi cần |
| `ttlSecondsAfterFinished` | Thời gian giữ Job sau khi nó đạt điều kiện hoàn thành/thất bại | Có thể xóa bằng chứng Kubernetes rất nhanh nếu đặt quá ngắn |

Không tự kết luận một Job sẽ thực thi chính xác một Pod một lần chỉ vì `completions: 1` và `parallelism: 1`. Job controller có thể tạo Pod thay thế khi Pod thất bại hoặc mất, và trong một số tình huống thậm chí có thể có hai Pod cùng xử lý tác vụ hoặc hai tiến trình xử lý cùng side effect. **Ứng dụng cần idempotent**.

### 2.2. Hiểu Job status đúng lớp

~~~yaml
# Trích xuất MINH HỌA Job.status, không phải manifest có thể apply
status:
  startTime: "2026-11-29T01:00:00Z"
  completionTime: "2026-11-29T01:00:06Z"
  active: 0
  succeeded: 1
  failed: 0
  conditions:
    - type: Complete
      status: "True"
      lastTransitionTime: "2026-11-29T01:00:06Z"
~~~

`status.startTime` và `completionTime` là dấu thời gian quan sát được về vòng đời Job, **không nhất thiết trùng thời điểm lịch định kích hoạt CronJob**. Một Job có thể được tạo muộn do controller delay hoặc cluster load. Với Job thất bại, `completionTime` có thể vắng mặt; đọc `status.conditions[?(@.type=="Failed")]`, `reason` và `message`.

Các phiên bản Kubernetes có thể báo thêm những condition trung gian như `FailureTarget` hoặc `SuccessCriteriaMet` cho các cơ chế hiện hành. Để đánh giá kết thúc, nên kiểm tra `Complete=True` hoặc `Failed=True` và các Pod đang kết thúc, không suy từ một cột `STATUS` tùy ý.

### 2.3. Job Completed vẫn có thể không thỏa kết quả nghiệp vụ

Lệnh shell có thể trả `exit 0` dù API ngoài trả trạng thái thất bại mà ứng dụng đã bỏ qua. Một container có thể gửi email xong rồi mất kết nối trước khi cập nhật kết quả, bị retry và gửi lại. Đặt chuẩn thành công rõ ràng: exit code phản ánh xử lý thực, số bản ghi phù hợp, transaction đã commit và báo cáo về hệ thống quan sát ngoài cluster.

## 3. CronJob: lịch tạo Job và giới hạn bảo đảm

CronJob dùng biểu thức lịch và `jobTemplate` để tạo Job mới. Cú pháp schedule cơ bản có **năm trường**:

~~~text
phút    giờ    ngày-trong-tháng    tháng    thứ-trong-tuần
 0       2           *               *           *
~~~

Ví dụ `0 2 * * *` nghĩa là mỗi ngày lúc 02:00 theo timezone được CronJob dùng. Một CronJob có thể chạy theo lịch biểu và tạo **gần đúng** một Job cho mỗi thời điểm lịch, nhưng do sự cố controller, clock, API và trễ xử lý, có thể có **hai Job cho một thời điểm** hoặc **không có Job**. Đây không phải trình lập lịch exactly-once.

### 3.1. Những trường trọng tâm

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: report-export
  namespace: batch-history-lab
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  suspend: false
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 1
      activeDeadlineSeconds: 300
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: reporter
              image: docker.io/library/busybox:1.36
              command: ["sh", "-c", "date -u; echo 'demo only'; exit 0"]
~~~

| Trường | Mục đích | Rủi ro nếu hiểu sai |
| --- | --- | --- |
| `schedule` | Chỉ định thời điểm lịch theo cron | Không tự bảo đảm trigger đúng giây, không chống chạy trùng |
| `timeZone` | Xác định timezone của lịch nếu phiên bản cluster hỗ trợ | Giờ mùa hè hoặc môi trường khác nhau có thể làm lịch bị hiểu sai |
| `concurrencyPolicy` | Cách xử lý khi một Job từ **cùng CronJob** còn hoạt động | Không bảo vệ tài nguyên khỏi CronJob khác, Job thủ công hoặc hệ thống ngoài |
| `startingDeadlineSeconds` | Khoảng trễ tối đa để vẫn cân nhắc bắt đầu một lịch bị lỡ | Quá ngắn có thể khiến lịch không được tạo Job; không có deadline có thể phát sinh chạy bù |
| `suspend` | Tạm dừng tạo Job mới theo lịch | Không tự dừng Job đã chạy; bỏ suspend có thể kích hoạt lịch bị lỡ |
| `successfulJobsHistoryLimit` | Số Job thành công gần đây được CronJob giữ | Không phải kho lịch sử vĩnh viễn |
| `failedJobsHistoryLimit` | Số Job thất bại gần đây được CronJob giữ | Đặt 0 có thể làm mất đối tượng Job thất bại trước khi điều tra |
| `jobTemplate` | Pod template và retry/deadline của **mỗi Job** do CronJob tạo | Thay template không tự sửa Job đang chạy |

`timeZone` là trường ổn định ở những phiên bản Kubernetes hiện đại; với cluster cũ chưa hỗ trợ, phải xem API/version skew. Nên dùng tên timezone theo cơ sở dữ liệu IANA như `Etc/UTC` hoặc `Asia/Ho_Chi_Minh` và ghi rõ múi giờ trong tài liệu vận hành. Không nhét `TZ=...` hay `CRON_TZ=...` vào `spec.schedule` để thay thế `spec.timeZone`; cú pháp đó không được Kubernetes CronJob hỗ trợ như một cách khai báo timezone.

## 4. Theo dõi lịch sử từ CronJob tới Job và Pod

Đây là chuỗi thao tác **chỉ đọc** có thể áp dụng trong namespace đã biết:

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get cronjobs
kubectl -n <NAMESPACE> describe cronjob <CRONJOB_NAME>
kubectl -n <NAMESPACE> get jobs --sort-by=.metadata.creationTimestamp
kubectl -n <NAMESPACE> get pods -o wide
~~~

### 4.1. Đọc status của CronJob

~~~bash
kubectl -n <NAMESPACE> get cronjob <CRONJOB_NAME> \
  -o custom-columns='NAME:.metadata.name,SCHEDULE:.spec.schedule,TZ:.spec.timeZone,SUSPEND:.spec.suspend,POLICY:.spec.concurrencyPolicy,LAST_SCHEDULE:.status.lastScheduleTime,LAST_SUCCESS:.status.lastSuccessfulTime,ACTIVE:.status.active[*].name'
~~~

- `lastScheduleTime`: thời điểm lịch gần nhất mà CronJob báo đã lên lịch một Job, không phải thời điểm ứng dụng hoàn tất.
- `lastSuccessfulTime`: thời điểm thành công gần nhất được controller ghi nhận, có thể không có khi chưa có Job thành công.
- `active`: danh sách tham chiếu những Job được coi đang active theo CronJob controller, không phải danh sách **toàn bộ** lịch sử.
- Cột `LAST SCHEDULE` của `kubectl get cronjob` chỉ là một tín hiệu; khi điều tra trùng lịch hoặc mất lịch cần xem chính các Job, Events và nguồn theo dõi bền vững.

### 4.2. Liệt kê lịch sử bằng labels trên Job

Nếu `jobTemplate.metadata.labels` được khai báo nhất quán:

~~~bash
kubectl -n <NAMESPACE> get jobs -l app=report-export \
  --sort-by=.metadata.creationTimestamp

kubectl -n <NAMESPACE> get jobs -l app=report-export \
  -o custom-columns='JOB:.metadata.name,START:.status.startTime,COMPLETED:.status.completionTime,ACTIVE:.status.active,SUCCEEDED:.status.succeeded,FAILED:.status.failed'
~~~

Label `app=report-export` **không tự xuất hiện trên Job** chỉ vì CronJob mang label đó. Phải đặt label trong `spec.jobTemplate.metadata.labels` hoặc có controller/admission khác bảo đảm. Đồng thời, label phù hợp **không phải bằng chứng ownership** nếu có Job thủ công trùng label.

Kiểm tra owner reference thực:

~~~bash
kubectl -n <NAMESPACE> get jobs -l app=report-export \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.metadata.uid}{"\t"}{.metadata.ownerReferences[*].kind}{"\t"}{.metadata.ownerReferences[*].name}{"\n"}{end}'
~~~

Khi Job do CronJob tạo, owner thường là `CronJob` với UID cụ thể. Nếu CronJob bị xóa rồi tạo lại cùng tên, UID mới khác UID cũ; không gộp mọi Job trùng tên cron vào một ownership liên tục mà không kiểm tra.

### 4.3. Liên kết Job với Pod

~~~bash
kubectl -n <NAMESPACE> describe job <JOB_NAME>
kubectl -n <NAMESPACE> get pods -l batch.kubernetes.io/job-name=<JOB_NAME> -o wide
kubectl -n <NAMESPACE> logs job/<JOB_NAME>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Với Job có nhiều Pod hoặc nhiều lần retry, `kubectl logs job/<JOB_NAME>` có thể không bao quát **mọi Pod và mọi container**. Cần liệt kê Pod thuộc Job rồi lấy log từng Pod:

~~~bash
kubectl -n <NAMESPACE> logs pod/<POD_NAME> -c <CONTAINER_NAME>
kubectl -n <NAMESPACE> logs pod/<POD_NAME> -c <CONTAINER_NAME> --previous
~~~

`--previous` dùng cho container instance trước đó trong cùng Pod nếu còn log, không phải công cụ lấy log của Pod đã bị xóa. Với Pod bị cleanup hoặc node mất, log có thể biến mất nếu không được chuyển tới hệ thống log tập trung.

### 4.4. Scheduled time, start time, completion time khác nhau

~~~text
02:00:00  Lịch mong muốn (scheduled time)
02:00:12  CronJob controller tạo Job sau khi kiểm tra
02:00:20  Job Pod được scheduler gán node / runtime chuẩn bị
02:00:26  Container bắt đầu xử lý
02:00:49  Container exit 0; Job controller ghi Complete
~~~

Ba kiểu thời gian quan trọng:

1. **Scheduled time:** mốc lịch mà CronJob dự định chạy, cần để tính kỳ nghiệp vụ và phát hiện lần bị lỡ.
2. **Job creation/start:** thời điểm đối tượng Job được tạo và controller bắt đầu nỗ lực thực thi.
3. **Completion/failure:** thời điểm Job đạt trạng thái terminal theo controller.

Từ Kubernetes v1.32, Job do CronJob tạo có thể được gắn annotation `batch.kubernetes.io/cronjob-scheduled-timestamp` mang thời gian lịch dự kiến theo RFC3339. Khi cluster hỗ trợ, nó giúp phân biệt lịch dự kiến với thời điểm Job được tạo:

~~~bash
kubectl -n <NAMESPACE> get job <JOB_NAME> \
  -o jsonpath='{.metadata.annotations.batch\.kubernetes\.io/cronjob-scheduled-timestamp}{"\n"}'
~~~

Annotation có thể vắng mặt trên Job thủ công hoặc cluster phiên bản cũ. **Không coi annotation đó là bằng chứng exactly-once** và không dùng một mình để quyết định đã thanh toán/gửi email hay chưa. Với nghiệp vụ quan trọng, ghi nhận scheduled key vào kho audit/ledger riêng.

### 4.5. Cần lưu bên ngoài cluster những gì?

Một bản ghi lịch sử có ích trong hệ thống observability/DB có thể gồm:

| Trường theo dõi | Ý nghĩa |
| --- | --- |
| `task_name` / `schedule_id` | Tên logic của tác vụ và định danh lịch |
| `scheduled_at_utc` | Kỳ nghiệp vụ dự định chạy, chuẩn hóa UTC |
| `cronjob_uid` / `job_uid` / `pod_uid` | Liên kết với những đối tượng Kubernetes cụ thể |
| `started_at` / `finished_at` | Đo độ trễ, thời gian xử lý |
| `attempt` | Phân biệt retry và thực thi từ đầu |
| `outcome` | `success`, `failed`, `skipped`, `duplicate_prevented` hoặc `timed_out` |
| `idempotency_key` | Khóa để không áp dụng một tác động nghiệp vụ nhiều lần |
| `input_window` / `output_version` | Dữ liệu/phiên bản kết quả được xử lý |
| `error_code` / `trace_id` | Điều tra lỗi ở ứng dụng/DB/third-party |

Log/events của Kubernetes hữu ích khi debug, nhưng **không phải hệ thống audit tài chính hoặc lịch sử nghiệp vụ có độ bền lâu dài**. Với tác vụ quan trọng phải có hệ thống lưu và retention tách biệt.

## 5. Chính sách lưu lịch sử: giới hạn Job và TTL

CronJob có hai giới hạn giữ lịch sử:

~~~yaml
spec:
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 1
~~~

Đây là những giá trị mặc định phổ biến khi người dùng không khai báo: giữ **ba Job thành công** và **một Job thất bại** gần đây. Có thể chỉnh số nguyên không âm theo nhu cầu điều tra. Đặt `0` nghĩa là không giữ các Job đã hoàn thành thuộc loại tương ứng qua cơ chế history retention; không đồng nghĩa dữ liệu kết quả ở hệ thống ngoài sẽ được dọn.

### 5.1. History limit không giống TTL

`successfulJobsHistoryLimit`/`failedJobsHistoryLimit` là chính sách **CronJob controller dọn các Job cũ theo số lượng**. Một cơ chế khác là **TTL-after-finished** của Job:

~~~yaml
spec:
  jobTemplate:
    spec:
      ttlSecondsAfterFinished: 86400
~~~

Nghĩa là Job được cân nhắc xóa khoảng **24 giờ sau khi đạt Complete hoặc Failed**, theo hoạt động của TTL controller. Khi Job bị xóa có cascade, những Pod phụ thuộc cũng có thể bị GC dọn. Thời điểm dọn không nên được coi là đồng hồ chính xác từng giây.

| Cơ chế | Đơn vị giữ | Áp dụng | Hệ quả |
| --- | --- | --- | --- |
| `successfulJobsHistoryLimit` | Số Job thành công | Job thuộc một CronJob cụ thể | Job thành công cũ hơn có thể bị xóa theo giới hạn |
| `failedJobsHistoryLimit` | Số Job thất bại | Job thuộc một CronJob cụ thể | Có thể xóa bằng chứng lỗi trước khi điều tra nếu giới hạn quá thấp |
| `ttlSecondsAfterFinished` | Thời gian tính từ khi Job kết thúc | Từng Job có TTL | Job có thể bị xóa dù chưa vượt history limit |
| Logs/Events retention | Theo hệ log/cluster | Pod, node, namespace và backend log | Có thể hết hạn độc lập với Job object |
| External audit/history | Theo hệ thống nghiệp vụ | Tác vụ, kỳ xử lý, giao dịch | Cho phép truy vết kể cả khi Pod/Job đã bị dọn |

**Giới hạn giữ không được cộng dồn thành bảo đảm giữ tối thiểu.** Nếu cả TTL và history limit cùng áp dụng, cơ chế nào đủ điều kiện dọn trước có thể xóa Job. Để điều tra sự cố, hãy đảm bảo logs và audit đã được chuyển ra hệ thống bền vững **trước khi** job cleanup.

### 5.2. Cân bằng chi phí và khả năng điều tra

Giữ quá nhiều Job/Pod lâu dài làm tăng số object và chi phí control plane; dọn quá nhanh lại mất dấu vết thất bại. Một phương án vận hành hợp lý là giữ vài Job/Pod gần nhất trong Kubernetes, đồng thời lưu lâu hơn **kết quả nghiệp vụ, log có cấu trúc, metrics và trace** theo yêu cầu của tổ chức.

Đừng bật `ttlSecondsAfterFinished: 0` trên tác vụ đang được điều tra và kỳ vọng Pod/log vẫn còn: TTL 0 có thể khiến Job đủ điều kiện dọn gần như ngay sau khi hoàn tất.

## 6. Ngăn chạy chồng chéo: concurrencyPolicy

CronJob có ba chính sách:

~~~yaml
spec:
  concurrencyPolicy: Forbid
~~~

| Chính sách | Nếu Job từ cùng CronJob còn chạy lúc đến lịch mới | Ưu điểm | Nguy cơ |
| --- | --- | --- | --- |
| **Allow** (mặc định) | Có thể tạo Job khác chạy song song | Không trì hoãn lịch chỉ vì Job trước chưa xong | Hai lần chạy có thể cùng tác động vào DB, file, API, mail… |
| **Forbid** | Không tạo Job mới trong lúc Job trước còn active; thời điểm đó có thể được tính là lịch bị lỡ | Tránh nhiều Job thuộc **cùng CronJob** hoạt động chồng chéo theo controller | **Bỏ lỡ** một số kỳ; không tự bảo đảm chạy bù và không chống Job trùng do sự cố/ngoài controller |
| **Replace** | Controller thay Job đang active bằng Job mới theo lịch | Ưu tiên mốc lịch mới, giảm công việc cũ chạy lâu | Có thể chấm dứt tác vụ giữa giao dịch; cleanup bất đồng bộ và side effect cũ chưa chắc đã dừng ngay |

### 6.1. ConcurrencyPolicy chỉ có phạm vi một CronJob

Nếu `cronjob-a` và `cronjob-b` cùng sửa bảng `invoices`, `Forbid` ở cả hai **không khóa chúng với nhau**. Một Job tạo bằng lệnh thủ công hoặc một dịch vụ ngoài Kubernetes vẫn có thể tác động cùng dữ liệu. `concurrencyPolicy` là công cụ **điều tiết việc tạo Job từ CronJob controller**, không thay transaction, distributed lock hoặc idempotency ở ứng dụng.

### 6.2. Cẩn trọng với Replace trên tác vụ không thể ngắt

Ví dụ:

~~~text
01:00  Job A bắt đầu chuyển file/ghi DB
01:05  Lịch tiếp theo tới → Replace yêu cầu xóa Job A, tạo Job B
01:05+ Job A có thể đang graceful shutdown hoặc request ngoài vẫn xử lý
       Job B có thể bắt đầu xử lý dữ liệu trùng
~~~

**Replace không phải giao dịch nguyên tử chuyển quyền sở hữu nghiệp vụ.** Nếu tác vụ gửi tiền, chốt đơn, xóa dữ liệu hoặc triển khai schema, chỉ dùng khi ứng dụng có cơ chế interruption-safe, transaction rollback, idempotency, checkpoint/recovery hoặc fencing phù hợp.

### 6.3. Forbid không có nghĩa lần nào cũng được xử lý

Giả sử lịch cứ năm phút một lần, nhưng Job mất tám phút:

~~~text
10:00 Job #1 chạy
10:05 Lịch #2 đến → Forbid không tạo Job vì #1 còn active
10:08 Job #1 kết thúc
10:10 Lịch #3 đến → có thể tạo Job mới
~~~

Khoảng `10:05` có thể là một **missed schedule**. Nếu nghiệp vụ yêu cầu xử lý đủ mọi cửa sổ dữ liệu, phải thiết kế **backfill** dựa trên checkpoint/ledger riêng. Đừng giả định Forbid “xếp hàng chờ” mọi lần chạy bị bỏ qua.

## 7. Missed schedules, startingDeadlineSeconds và suspend

### 7.1. Khi controller không kịp tạo Job

CronJob controller chạy theo chu kỳ reconcile, thường ở độ phân giải xấp xỉ **10 giây** theo tài liệu Kubernetes. Nếu `startingDeadlineSeconds` quá nhỏ (đặc biệt nhỏ hơn khoảng 10 giây), Job có thể không được lịch tạo như kỳ vọng. Với deadline 600 giây, controller chỉ cân nhắc bắt đầu những kỳ còn nằm trong **cửa sổ trễ cho phép** theo logic controller.

~~~yaml
spec:
  schedule: "*/5 * * * *"
  startingDeadlineSeconds: 600
~~~

Ví dụ nếu controller bị gián đoạn vài phút và khôi phục, nó có thể tạo Job cho lịch gần nhất đủ điều kiện theo deadline, nhưng **không bảo đảm phát một Job cho mọi phút lịch đã bỏ lỡ**. CronJob có cơ chế bảo vệ khi phát hiện quá nhiều missed schedules (hơn khoảng 100 lần theo semantics thường được mô tả); điều này có thể khiến Job không được tạo và controller ghi cảnh báo.

**Phạm vi đếm missed schedules** phụ thuộc `startingDeadlineSeconds` và lần lịch gần nhất; khi deadline được đặt, cửa sổ kiểm tra được giới hạn bởi khoảng thời gian đó. Đừng coi đây là công cụ durable queue.

### 7.2. Suspend không dừng Job đang chạy

~~~bash
kubectl -n <NAMESPACE> patch cronjob <CRONJOB_NAME> \
  --type=merge -p '{"spec":{"suspend":true}}'
~~~

`suspend: true` khiến CronJob ngừng tạo **Job mới** theo lịch. Những Job đã bắt đầu trước đó vẫn chạy theo JobSpec riêng. Nếu mục tiêu là ngăn tác vụ đang chạy vì nghi ngờ phá dữ liệu, cần xử lý Job cụ thể và **an toàn nghiệp vụ**, không chỉ suspend CronJob.

### 7.3. Bỏ suspend có thể khiến việc chạy bù xảy ra

~~~bash
kubectl -n <NAMESPACE> patch cronjob <CRONJOB_NAME> \
  --type=merge -p '{"spec":{"suspend":false}}'
~~~

Khi bỏ suspend mà không có `startingDeadlineSeconds`, những lịch bị bỏ lỡ có thể được controller cân nhắc và kích hoạt **ngay**. Đây là rủi ro với task gửi email, xuất hóa đơn, dọn dữ liệu hoặc tác vụ đã được thực hiện thủ công trong thời gian tạm dừng.

Quy trình an toàn trước khi bật lại:

1. Kiểm tra `spec.schedule`, `timeZone`, `concurrencyPolicy`, `startingDeadlineSeconds`.
2. Liệt kê Job đang active, Job đã chạy gần đây và lịch bị thiếu.
3. Đối chiếu **ledger nghiệp vụ** để biết cửa sổ nào thực sự chưa xử lý.
4. Quyết định có cho phép catch-up hay phải sửa schedule/deadline hoặc backfill bằng Job kiểm soát riêng.
5. Chỉ bỏ suspend sau khi có biện pháp idempotency và giám sát.

**Không dùng thay đổi suspend để tự động “chạy lại mọi lịch”** mà chưa kiểm soát side effect. Nếu task cần xử lý đầy đủ dữ liệu theo từng kỳ, mô hình checkpoint + backfill rõ ràng phù hợp hơn.

### 7.4. Timezone và thay đổi giờ mùa hè

`timeZone` giúp định nghĩa lịch độc lập với timezone cấu hình của controller. Tuy nhiên, các múi giờ có daylight saving time có thể tạo những giờ địa phương **không tồn tại** hoặc **xuất hiện hai lần** khi chuyển mùa. Tác vụ tài chính hoặc dữ liệu cần lịch ổn định thường nên dùng UTC và chuyển timezone khi báo cáo. Nếu yêu cầu chạy theo giờ địa phương, phải định nghĩa rõ nghiệp vụ xử lý thế nào khi ngày dài/ngắn bất thường.

Không tính idempotency key chỉ từ **thời điểm thực sự bắt đầu container** nếu nghiệp vụ dựa trên **kỳ lịch**. Một lần chạy trễ mười phút vẫn phải xử lý đúng kỳ đã lên lịch, không phải kỳ mới theo đồng hồ hiện tại.

## 8. Idempotency: lớp phòng vệ bắt buộc bên ngoài scheduler

**Idempotent** nghĩa là thực hiện lại cùng một yêu cầu không gây tác động nghiệp vụ bổ sung ngoài kết quả mong muốn. Đây là yêu cầu quan trọng vì:

- CronJob có thể tạo trùng hoặc bỏ lỡ lịch.
- Job có thể tạo Pod thử lại sau lỗi.
- Một Pod có thể restart container theo `restartPolicy`.
- Ứng dụng có thể thực hiện tác động ngoài trước khi bị kill, nhưng không kịp ghi nhận thành công.
- Người vận hành có thể tạo Job thủ công để chạy bù.
- Hai CronJob hoặc hệ thống ngoài có thể cùng gọi một API.

### 8.1. Xác định idempotency key theo nghiệp vụ

Ví dụ:

~~~text
task=invoice-daily-summary
tenant=shop-42
business_date=2026-11-28
idempotency_key=invoice-daily-summary:shop-42:2026-11-28
~~~

Khóa phải **ổn định cho cùng một tác động** dù Job chạy muộn hoặc được retry. Đừng chỉ dùng Pod UID: mỗi retry Pod có thể tạo UID mới và khiến hệ thống tưởng đó là nghiệp vụ mới. Cũng đừng chỉ dùng giờ container start vì lần chạy bù cho ngày hôm trước có thể bắt đầu hôm nay.

### 8.2. Giao dịch DB có ràng buộc unique

Nếu hiệu ứng và ledger nằm trong **cùng database có transaction**, có thể dùng unique constraint và transaction để tránh ghi trùng:

~~~sql
-- Schema minh họa: cần thiết kế theo transaction và database thực tế.
CREATE TABLE task_runs (
    task_key TEXT PRIMARY KEY,
    completed_at TIMESTAMPTZ NOT NULL
);

BEGIN;

-- Chỉ một transaction với task_key này được chấp nhận.
INSERT INTO task_runs (task_key, completed_at)
VALUES ('invoice-daily-summary:shop-42:2026-11-28', NOW())
ON CONFLICT (task_key) DO NOTHING;

-- Chỉ transaction thực sự INSERT được task_key mới được phép
-- thực hiện cập nhật nghiệp vụ liên quan trong CÙNG transaction.
-- Nếu không có row được INSERT, coi là duplicate và không ghi lại.

COMMIT;
~~~

Đây là **mẫu ý tưởng**, không phải script hoàn chỉnh: trong code thật phải kiểm tra kết quả `INSERT ... RETURNING` hoặc affected rows và thực hiện **mọi thay đổi nghiệp vụ trong cùng transaction**, rollback toàn bộ nếu lỗi. Nếu chỉ ghi ledger rồi commit, sau đó mới gọi API ngoài, crash giữa hai bước có thể làm tác vụ được đánh dấu xong nhưng chưa thực hiện hiệu ứng. Với hệ thống phân tán, nên xem **transactional outbox**, reconciliation và idempotency của dịch vụ nhận.

### 8.3. API bên ngoài cần khóa idempotency phía nhận

Với chuyển tiền, gửi email, tạo invoice hay gọi API bên thứ ba:

- Truyền **idempotency key** ổn định nếu provider hỗ trợ.
- Lưu request ID, trạng thái response và correlation ID.
- Khi timeout, **tra cứu kết quả giao dịch** trước khi thử lại thay vì tự coi là chưa thực hiện.
- Dùng outbox/inbox pattern hoặc cơ chế xử lý trùng ở hệ thống nhận.
- Thiết kế retry có backoff và giới hạn, không tạo bão request sau outage.

Không hệ thống nào có thể bảo đảm “exactly once side effect” chỉ bằng `concurrencyPolicy: Forbid`, `backoffLimit: 0` hoặc lock trong bộ nhớ của Pod.

### 8.4. Distributed lock và fencing

Nếu tài nguyên không thể xử lý đồng thời, có thể cần **distributed lock/lease** trên DB hoặc hệ thống điều phối riêng, với timeout, renewal và **fencing token** nếu thích hợp. Một lock TTL đơn giản có thể hết hạn khi Pod cũ bị pause nhưng thực tế vẫn xử lý; Pod mới giành lock rồi cả hai cùng ghi. Với hệ thống nhạy cảm, lock phải được kết hợp với cơ chế bảo vệ tại nơi ghi dữ liệu, không chỉ đặt trong code điều phối.

### 8.5. “Dry-run” phải là hành vi của ứng dụng

`kubectl --dry-run=client/server` giúp kiểm tra hoặc mô phỏng **thao tác API Kubernetes**, không biến một Job đã chạy thành dry-run của nghiệp vụ. Muốn an toàn trước khi dọn dữ liệu, gửi email hoặc cập nhật hóa đơn, **ứng dụng cần có chế độ preview/dry-run thật** không thực hiện side effect và xuất danh sách đối tượng dự kiến tác động.

## 9. Guardrails cho tác vụ định kỳ nguy hiểm

Các công việc thường có tác động ngoài ý muốn:

| Công việc | Rủi ro | Guardrail nên có |
| --- | --- | --- |
| Gửi email/notification | Gửi trùng, spam, sai nhóm nhận | Khóa idempotency theo người nhận + sự kiện, rate limit, preview |
| Thanh toán/hoàn tiền | Giao dịch lặp, sai số tiền | Idempotency key phía payment provider, reconciliation, audit |
| Dọn dữ liệu cũ | Xóa quá nhiều dữ liệu, xóa nhầm tenant | Dry-run thật, allowlist, batch size, backup, yêu cầu phê duyệt |
| Backup định kỳ | Ghi đè bản backup, nhiều bản đồng thời tranh chấp I/O | Tên backup theo scheduled key, checksum, retention, restore drill |
| ETL đồng bộ | Ghi trùng hoặc bỏ kỳ dữ liệu | Watermark/checkpoint, transaction, upsert/idempotent merge |
| Schema migration | Hai Job thay schema đồng thời, rollback nguy hiểm | Migration lock, version gate, chạy theo release và approval |
| Xoay credential | Thu hồi token đang dùng trước khi rollout xong | Kế hoạch overlap, xác nhận consumer đã cập nhật, rollback |
| Gọi API thu phí | Retry làm phát sinh chi phí lớn | Giới hạn nỗ lực, quota, circuit breaker, key chống trùng |

### 9.1. Cấu hình Job để hạn chế thời gian và retry

~~~yaml
jobTemplate:
  spec:
    backoffLimit: 1
    activeDeadlineSeconds: 300
    template:
      spec:
        restartPolicy: Never
        automountServiceAccountToken: false
        containers:
          - name: task
            image: registry.example.com/team/task@sha256:<VERIFIED_DIGEST>
            resources:
              requests:
                cpu: 50m
                memory: 64Mi
              limits:
                memory: 256Mi
~~~

Đây là **đoạn YAML minh họa**, không phải manifest đầy đủ. `activeDeadlineSeconds` giúp giới hạn thời gian Job nhưng có thể cắt ngang công việc nếu ngưỡng quá nhỏ; `backoffLimit` giảm retry không mong đợi nhưng không làm tác vụ exactly-once. `automountServiceAccountToken: false` thích hợp khi container không gọi Kubernetes API. Dùng image digest đã xác minh để không bất ngờ chạy mã khác từ cùng tag.

### 9.2. Quyền tối thiểu và tách nguồn dữ liệu

Một CronJob chạy trong cluster có thể cần credential đọc DB hoặc gọi API. Nên:

1. Chạy dưới **ServiceAccount riêng** và RBAC tối thiểu; không dùng `cluster-admin`.
2. Không mount token API nếu không dùng API; tránh privileged/hostPath trừ khi có lý do được phê duyệt.
3. Dùng Secret hoặc cơ chế workload identity đã kiểm soát; không hardcode token trong image/manifest/log.
4. Giới hạn network egress tới dependency cần thiết khi mô hình mạng hỗ trợ.
5. Dùng namespace, quota, `ResourceQuota`/`LimitRange` và requests/limits để tránh tác vụ batch làm ảnh hưởng workload phục vụ.
6. Xác minh image digest, permissions của registry và chính sách cập nhật.
7. Ghi audit nghiệp vụ ngoài cluster theo chính sách lưu giữ và bảo vệ dữ liệu.

## 10. Bài thực hành: xây lịch sử Job trong namespace riêng

Lab sử dụng BusyBox chỉ in thời gian và kết thúc thành công; không truy cập database hay gửi request bên ngoài. Cần cluster thử nghiệm, `kubectl` có quyền tạo namespace/CronJob và các node có thể pull BusyBox hoặc registry mirror phù hợp.

### 10.1. Preflight và tạo namespace

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace cron-history-lab
~~~

Những ví dụ nhiều dòng dùng cú pháp nối dòng của Bash/Unix. Với PowerShell, nhập lệnh thành một dòng hoặc đổi sang cú pháp phù hợp; JSONPath có dấu nháy kép đôi khi cần quoting riêng.

### 10.2. Tạo CronJob có labels cho Job và Pod

Lưu manifest sau thành `cron-history-lab.yaml`:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: history-demo
  namespace: cron-history-lab
  labels:
    app: history-demo
spec:
  schedule: "*/2 * * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 120
  suspend: false
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 2
  jobTemplate:
    metadata:
      labels:
        app: history-demo
        source: cronjob
    spec:
      backoffLimit: 1
      activeDeadlineSeconds: 90
      template:
        metadata:
          labels:
            app: history-demo
        spec:
          restartPolicy: Never
          automountServiceAccountToken: false
          containers:
            - name: task
              image: docker.io/library/busybox:1.36
              imagePullPolicy: IfNotPresent
              command:
                - sh
                - -c
                - |
                  echo "begin: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
                  echo "safe demo: no external writes"
                  sleep 4
                  echo "finished: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
              resources:
                requests:
                  cpu: 10m
                  memory: 16Mi
                limits:
                  memory: 64Mi
~~~

Nếu cluster cũ không hỗ trợ `spec.timeZone`, cần kiểm tra phiên bản API và điều chỉnh theo tài liệu tương ứng; không xóa trường tùy tiện trong production để “cho apply chạy”. Trong lab dùng tên namespace/labels riêng giúp không nhầm Job với workload thực tế.

~~~bash
kubectl apply -f cron-history-lab.yaml
kubectl -n cron-history-lab get cronjob history-demo -o wide
kubectl -n cron-history-lab describe cronjob history-demo
~~~

CronJob sẽ tạo Job tại những phút phù hợp lịch `*/2` theo timezone. Kết quả quan sát tùy thời điểm thực hành, tải cluster, scheduler và controller; **không kỳ vọng Job xuất hiện ngay sau `apply`**.

### 10.3. Theo dõi các Job đã được tạo

~~~bash
kubectl -n cron-history-lab get jobs -l app=history-demo \
  --sort-by=.metadata.creationTimestamp

kubectl -n cron-history-lab get jobs -l app=history-demo \
  -o custom-columns='JOB:.metadata.name,START:.status.startTime,FINISH:.status.completionTime,ACTIVE:.status.active,SUCCEEDED:.status.succeeded,FAILED:.status.failed'

kubectl -n cron-history-lab get pods -l app=history-demo -o wide
~~~

Sau khi có ít nhất một Job, chọn **tên Job thật** từ danh sách:

~~~bash
kubectl -n cron-history-lab describe job <JOB_NAME>
kubectl -n cron-history-lab logs job/<JOB_NAME>
kubectl -n cron-history-lab get pods -l batch.kubernetes.io/job-name=<JOB_NAME>
kubectl -n cron-history-lab get events --sort-by=.lastTimestamp
~~~

Kỳ vọng Job chạy tác vụ in log, thoát `0` và đạt condition `Complete=True`. Đọc Job YAML để xem `metadata.ownerReferences` trỏ tới `history-demo`, xem Pod ownerReferences trỏ tới Job và đối chiếu UID.

### 10.4. Đối chiếu lịch dự kiến với lúc thực thi

Trên cluster hỗ trợ annotation scheduled timestamp:

~~~bash
kubectl -n cron-history-lab get job <JOB_NAME> \
  -o jsonpath='{.metadata.annotations.batch\.kubernetes\.io/cronjob-scheduled-timestamp}{"\n"}{.metadata.creationTimestamp}{"\n"}{.status.startTime}{"\n"}{.status.completionTime}{"\n"}'
~~~

Ghi lại bốn thời điểm trong báo cáo lab. Nếu annotation scheduled timestamp vắng, ghi “không được cung cấp ở cluster này” thay vì suy đoán một giá trị chính xác từ tên Job. Kết quả có thể lệch vài giây do CronJob controller và scheduler.

### 10.5. Minh họa Suspend mà không xóa Job cũ

Trước khi đổi trạng thái, đọc các Job active:

~~~bash
kubectl -n cron-history-lab get cronjob history-demo \
  -o custom-columns='NAME:.metadata.name,SUSPEND:.spec.suspend,ACTIVE:.status.active[*].name'
~~~

Tạm dừng tạo Job mới:

~~~bash
kubectl -n cron-history-lab patch cronjob history-demo \
  --type=merge -p '{"spec":{"suspend":true}}'

kubectl -n cron-history-lab get cronjob history-demo
kubectl -n cron-history-lab get jobs -l app=history-demo
~~~

Những Job đã có vẫn có thể tồn tại trong lịch sử hoặc đang chạy. Khi muốn bỏ suspend trong lab:

~~~bash
kubectl -n cron-history-lab patch cronjob history-demo \
  --type=merge -p '{"spec":{"suspend":false}}'
~~~

Vì lab đặt `startingDeadlineSeconds: 120`, missed schedules quá cũ không được khởi chạy tùy ý; lịch gần thời điểm mở lại vẫn có thể được xem xét theo logic controller. Điều này **không phải bảo đảm đúng một Job sẽ lập tức xuất hiện**. Trong production, trước khi mở suspend cần kiểm tra tác động nghiệp vụ và ledger như mục 7.

### 10.6. Quan sát retention mà không vội dọn bằng chứng

Kiểm tra:

~~~bash
kubectl -n cron-history-lab get cronjob history-demo \
  -o jsonpath='{.spec.successfulJobsHistoryLimit}{"\t"}{.spec.failedJobsHistoryLimit}{"\n"}'
kubectl -n cron-history-lab get jobs -l app=history-demo \
  --sort-by=.metadata.creationTimestamp
~~~

Sau đủ nhiều lịch chạy thành công, controller có thể dọn các Job thành công cũ để chỉ giữ những Job gần đây theo giới hạn 3. Pod có thể được GC dọn theo Job. Nếu vẫn cần log, hãy thu thập/chuyển sang hệ thống log trước khi xóa.

Không đặt TTL quá ngắn chỉ để thấy một Job biến mất rồi kết luận lịch đã chạy chính xác. Bài lab tập trung **theo dõi trạng thái và dữ liệu kiểm chứng**, không thử thao tác phá hủy ngoài cluster.

### 10.7. Kịch bản thất bại độc lập (tùy chọn)

Để quan sát Job Failed mà **không thay CronJob lịch đang dùng**, tạo Job chạy lỗi trong namespace lab:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: failure-example
  namespace: cron-history-lab
  labels:
    app: failure-example
spec:
  backoffLimit: 0
  template:
    metadata:
      labels:
        app: failure-example
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: fail-on-purpose
          image: docker.io/library/busybox:1.36
          command: ["sh", "-c", "echo 'intentional failure'; exit 23"]
~~~

Lưu thành `failure-example.yaml` rồi:

~~~bash
kubectl apply -f failure-example.yaml
kubectl -n cron-history-lab get jobs,pods -l app=failure-example
kubectl -n cron-history-lab describe job failure-example
kubectl -n cron-history-lab logs job/failure-example
~~~

Job này **không phải Job do CronJob history-demo tạo ra**. Nó chỉ cho bạn xem `Failed=True`, Pod exit code, Events và log lỗi; nó **không được tính** vào `failedJobsHistoryLimit` của `history-demo`. Đây là cách minh họa lỗi Job mà không đưa tác vụ phụ có tác động ngoài vào CronJob.

### 10.8. Dọn lab an toàn

Sau khi đã ghi nhận mọi dữ liệu cần học và xác nhận namespace chỉ dành riêng cho lab:

~~~bash
kubectl delete namespace cron-history-lab
~~~

Lệnh xóa **tất cả tài nguyên namespaced**, bao gồm CronJob, Job, Pod và log gắn với Pod nếu chưa được thu thập bên ngoài. Không chạy trên namespace dùng chung hoặc production. Nếu không có quyền xóa namespace, làm theo quy trình cleanup của môi trường lab, không tự tăng quyền RBAC.

## 11. Những sai lầm vận hành thường gặp

| Dấu hiệu | Nguyên nhân thường gặp | Hướng điều tra |
| --- | --- | --- |
| CronJob báo lịch đều nhưng không thấy lịch sử Job | History limit/TTL xóa Job; xem sai namespace/context; controller chưa tạo do missed schedule | `describe cronjob`, `get jobs`, Events, external history |
| Có hai lần side effect cùng một kỳ | CronJob tạo trùng, Job retry, Job thủ công hoặc hệ thống ngoài chạy trùng | Xác minh idempotency key, Job UID, Pod UID, audit giao dịch |
| Job lâu quá nhưng lịch tiếp theo vẫn tạo | `concurrencyPolicy: Allow` (mặc định) | Đọc CronJob policy, Job active và thời lượng thực |
| Có lịch không được chạy | `Forbid`, `suspend`, trễ quá `startingDeadlineSeconds`, controller gặp lỗi/quá nhiều missed schedules | Xem status/events và lịch ngoài cluster |
| Bỏ suspend rồi có Job xuất hiện bất ngờ | Missed schedules được controller cân nhắc | Kiểm tra deadline, lịch bị lỡ và ledger trước khi unsuspend |
| CronJob ở timezone sai | Không khai báo `timeZone` hoặc hiểu sai giờ mùa hè | Xem schedule/timezone và scheduled timestamp |
| Job đạt Complete nhưng báo cáo bên ngoài sai | App exit 0 dù bước nghiệp vụ không thành công | Log ứng dụng, transaction, kết quả/trace của external API |
| Job Failed dù container đã chạy vài lần | `backoffLimit`, `activeDeadlineSeconds`, `podFailurePolicy`/runtime lỗi | `describe job`, Pod status/lastState, Events |
| Job đang chạy biến mất khi có lịch mới | `concurrencyPolicy: Replace` | Events, thời điểm terminate, transaction/side effects |
| Job tồn tại nhưng Pod/log không còn | TTL, history cleanup, Pod GC, log retention hoặc node đã mất | Log tập trung, audit, job events còn lưu |
| Không tìm được Job bằng `-l app=...` | CronJob label không tự truyền vào `jobTemplate.metadata.labels` | Kiểm tra labels trên Job và ownerReferences |
| Job dùng quá nhiều CPU/node | Parallelism cao, requests/limits/quota thiếu, chạy trùng lịch | `parallelism`, quota, metrics, resource requests |
| Tác vụ liên tục tạo lại kết quả đã dọn | Idempotency key sai hoặc ledger hết hạn trước cửa sổ retry | Thiết kế transactional ledger/retention theo nghiệp vụ |

### 11.1. Phân biệt thất bại của container với thất bại Job

Pod có thể ở `CrashLoopBackOff` hoặc `ImagePullBackOff` mà Job chưa ở trạng thái terminal `Failed`. Job controller vẫn có thể đang thử lại hoặc đợi Pod. Ngược lại, Job có thể đạt `Failed` sau deadline/backoff trong khi Pod đang `Terminating`. Cần xem cả Job conditions, Pod status và Events.

### 11.2. Đừng suy diễn từ một lần `kubectl get`

Status là ảnh chụp tại thời điểm đọc. Một Job có thể vừa từ `active=1` sang `succeeded=1`, rồi bị history cleanup. Khi điều tra lỗi, lưu timeline và UID ngay khi phát hiện, kết hợp metrics/log có thời gian; đừng chỉ chụp cột `COMPLETIONS` của Job và kết luận mọi side effect là chính xác.

## 12. Runbook khi CronJob có nguy cơ tạo tác động không mong muốn

Ví dụ một CronJob xử lý thanh toán bị báo gửi trùng:

1. **Xác nhận đúng cluster/namespace và nguồn quản lý:** xem GitOps/Helm/controller; lưu ảnh chụp cấu hình CronJob và danh sách Job đang active.
2. **Đánh giá tác động:** loại tác vụ có thể đang chạy, số giao dịch liên quan, có thể dừng an toàn không; không vội xóa Pod/Job khi transaction chưa được xác minh.
3. **Ngăn phát sinh lịch mới:** cân nhắc đặt `suspend: true` theo quyền/phê duyệt. Nhớ rằng việc này **không dừng Job đang chạy**.
4. **Kiểm tra Job/Pod cụ thể:** UID, scheduled timestamp nếu có, start/finish, retry, logs, Events, exit code và container `lastState`.
5. **Điều tra nghiệp vụ:** tra ledger/idempotency key, transaction IDs và kết quả API ngoài để phân loại `completed`, `in-flight`, `duplicate`, `unknown`.
6. **Sửa lỗi từ nguồn:** idempotency, transaction/lock, concurrency policy, deadline, timezone, retries, resource capacity hoặc mã ứng dụng.
7. **Kiểm thử ở sandbox với dry-run thật:** dữ liệu giả lập; xác nhận retry/chạy trùng không tạo thêm side effect.
8. **Quyết định backfill có kiểm soát:** chạy từng kỳ thiếu có khóa nghiệp vụ riêng và giám sát; không mặc định unsuspend để cluster xử lý mọi lịch cũ.
9. **Bật lại lịch và theo dõi:** xác nhận lần chạy tiếp theo, trạng thái Job và hệ thống đích; cập nhật postmortem/runbook.

### Các lệnh thu thập bằng chứng trước can thiệp

~~~bash
kubectl -n <NAMESPACE> get cronjob <CRONJOB_NAME> -o yaml
kubectl -n <NAMESPACE> describe cronjob <CRONJOB_NAME>
kubectl -n <NAMESPACE> get jobs --sort-by=.metadata.creationTimestamp
kubectl -n <NAMESPACE> get pods -o wide
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Không dùng lệnh hàng loạt như `kubectl delete jobs --all` trong namespace có dữ liệu quan trọng để “dọn sạch lỗi”: lệnh có thể xóa Job đang thực thi, bằng chứng thất bại và Pod log, trong khi hiệu ứng ngoài DB/API vẫn chưa được hoàn tác.

## 13. Giám sát, cảnh báo và SLO của tác vụ định kỳ

Muốn phát hiện sớm lịch bị lỡ hoặc tác vụ có tác động khác thường, nên quan sát cả hệ thống lập lịch và nghiệp vụ:

| Tín hiệu | Mục tiêu quan sát |
| --- | --- |
| **Job started per schedule** | Lịch cần chạy có xuất hiện một nỗ lực xử lý hay không |
| **Job success/failure** | Job cuối cùng Complete/Failed, thời gian hoàn thành |
| **Schedule-to-start lag** | Chênh giữa lịch dự kiến và Job/container bắt đầu |
| **Job duration** | Công việc kéo dài bất thường, nguy cơ đè lên lịch mới |
| **Retry count / failed Pods** | Phát hiện backoff hoặc lỗi ứng dụng lặp lại |
| **Active Jobs** | Kiểm tra concurrency hiện tại và Job mắc kẹt |
| **Business processed windows** | Kỳ dữ liệu nào đã thực sự xử lý thành công |
| **Duplicate-prevented count** | Tần suất idempotency guard từ chối tác động trùng |
| **Data quality / output checksum** | Kết quả đầu ra có đầy đủ và nhất quán không |
| **Registry/network/credential errors** | Phân biệt lỗi scheduling với lỗi môi trường chạy |

Ví dụ SLO mang tính thiết kế: “mỗi kỳ xử lý 00:00 UTC phải có **một kết quả nghiệp vụ hợp lệ** trước 00:20 UTC; mọi duplicate side effect bị chặn”. Cần kiểm tra qua **ledger nghiệp vụ**, không chỉ đếm Job Complete. Khi một kỳ không hoàn thành, cảnh báo phải đi kèm scheduled key, Job UID, link log và phương án backfill.

### Lịch sử CronJob không phải nguồn sự thật duy nhất

Job/Pod/Kubernetes Events có thể bị TTL, history limit, garbage collection, node rotation hoặc retention policy xóa. Nếu nhiệm vụ cần audit trong nhiều tháng, phải lưu metadata và kết quả thực thi ra hệ thống đủ bền, tuân thủ quyền riêng tư và bảo mật.

## 14. Câu hỏi tự kiểm tra

**1. CronJob cấu hình `concurrencyPolicy: Forbid` có bảo đảm tác vụ chỉ chạy đúng một lần cho mỗi kỳ không?**  
Không. Forbid điều tiết việc tạo Job chồng chéo từ cùng CronJob, không ngăn retry Pod, duplicate Job, manual Job hoặc hệ thống ngoài. Cần idempotency.

**2. Với `Allow`, Job trước mất 20 phút nhưng lịch 5 phút/lần sẽ ra sao?**  
CronJob có thể tạo các Job mới chạy song song trong khi Job trước còn active, tùy khả năng controller và hạ tầng. Nguy cơ side effect chồng chéo cao.

**3. `Replace` có bảo đảm Job cũ đã rollback mọi giao dịch trước khi Job mới bắt đầu không?**  
Không. Xóa Job và shutdown Pod có thể bất đồng bộ; giao dịch bên ngoài cần cơ chế interruption-safe/fencing.

**4. Vì sao CronJob bị `suspend: true` mà vẫn thấy một Job đang chạy?**  
Suspend ngăn Job mới theo lịch, không dừng những Job đã khởi chạy.

**5. Bỏ suspend sau vài giờ có thể gây chuyện gì?**  
Các missed schedules có thể được controller xem xét và kích hoạt gần ngay khi resume, tùy deadline và số lịch lỡ. Phải đối chiếu ledger trước khi mở lại.

**6. `successfulJobsHistoryLimit: 0` có nghĩa CronJob chưa từng thành công không?**  
Không. Nó có thể xóa các Job Complete khỏi API; cần lịch sử và logs bên ngoài để truy vết.

**7. `ttlSecondsAfterFinished: 60` có đảm bảo Job được giữ ít nhất ba bản gần nhất không?**  
Không. TTL và history limit hoạt động độc lập; Job có thể bị dọn khi đủ điều kiện TTL.

**8. `Job.status.succeeded=1` có chứng minh email được gửi đúng một lần không?**  
Không. Job controller chỉ theo dõi thực thi Pod; side effect ngoài có thể lặp hoặc thất bại mà chương trình không báo lỗi đúng.

**9. Pod của Job bị xóa nhưng CronJob còn tồn tại. Có thể đọc log bằng `kubectl logs` không?**  
Không bảo đảm. Log có thể mất khi Pod/node bị dọn; cần hệ thống log tập trung.

**10. Vì sao không dùng Pod UID làm idempotency key?**  
Vì cùng một kỳ nghiệp vụ có thể được chạy bởi Pod khác sau retry hoặc Job trùng. Khóa phải dựa trên nghiệp vụ/kỳ xử lý ổn định.

**11. Có thể dùng `spec.schedule` kèm `CRON_TZ` để cố định múi giờ không?**  
Không theo cú pháp CronJob Kubernetes. Dùng `spec.timeZone` ở phiên bản hỗ trợ, hoặc chiến lược UTC tương ứng.

**12. Không thấy Job mới tại một lịch nhưng `CronJob.spec.suspend=false`; cần kiểm tra gì?**  
Policy Forbid, active Job, starting deadline, timezone, số missed schedules, controller Events và quyền/capacity cluster.

**13. Job manual có label giống Job từ CronJob có được tính vào history limit của CronJob không?**  
Không chỉ nhờ trùng label. Cần kiểm tra ownership và controller thực tế; đừng coi Job manual là một scheduled run.

**14. Nên làm gì trước khi xóa các Job thất bại cũ?**  
Thu thập Job/Pod status, Events, log, scheduled key và kết quả nghiệp vụ cần audit; bảo đảm hệ thống ngoài đã lưu đủ rồi mới dọn.

## 15. Bảng ghi nhớ và tài liệu tham khảo

| Mục tiêu | Trường hoặc lệnh |
| --- | --- |
| Lịch và timezone | `CronJob.spec.schedule`, `spec.timeZone` |
| Ngăn chồng chéo từ cùng CronJob | `spec.concurrencyPolicy: Forbid` |
| Giới hạn độ trễ khi khởi chạy | `spec.startingDeadlineSeconds` |
| Tạm dừng tạo Job mới | `spec.suspend: true` |
| Số Job Complete/Failed giữ lại | `successfulJobsHistoryLimit` / `failedJobsHistoryLimit` |
| Dọn Job sau khi kết thúc theo thời gian | `Job.spec.ttlSecondsAfterFinished` |
| Giới hạn retry và tổng thời gian | `Job.spec.backoffLimit` / `activeDeadlineSeconds` |
| Xem CronJob | `kubectl get/describe cronjob <NAME>` |
| Xem lịch sử Job | `kubectl get jobs --sort-by=.metadata.creationTimestamp` |
| Xem Job cụ thể | `kubectl describe job <NAME>` |
| Xem Pod của Job | `kubectl get pods -l batch.kubernetes.io/job-name=<JOB_NAME>` |
| Xem log | `kubectl logs job/<JOB_NAME>`; chọn Pod cụ thể khi cần |
| Đối chiếu owner | `metadata.ownerReferences` |
| Lịch Job dự kiến (v1.32+) | Annotation `batch.kubernetes.io/cronjob-scheduled-timestamp` |
| Ngăn side effect trùng | **Idempotency key + transaction / provider support + reconciliation** |
| Lịch sử dài hạn | Log tập trung, audit ledger, metrics và backup |

Tài liệu chính thức để tra cứu theo phiên bản cluster:

- [CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/) — lịch, concurrencyPolicy, suspend, missed schedules và history.
- [Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) — Job completion, retries, parallelism, conditions và Pod lifecycle.
- [Automatic Cleanup for Finished Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/) — `ttlSecondsAfterFinished` và TTL controller.
- [CronJob Time Zones](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/#time-zones) — `spec.timeZone` và ràng buộc cú pháp.
- [kubectl get](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_get/) — xem Job/CronJob và xuất JSONPath/custom-columns.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — container restarts, Pod phase và termination.

**Kết luận:** CronJob tạo lịch, Job điều phối các nỗ lực hoàn thành, Pod chạy container, nhưng **kết quả nghiệp vụ cần một cơ chế ghi nhận và chống trùng riêng**. Theo dõi Job phải dựa trên ownership, status, scheduled time, logs/Events và audit bền vững; giảm tác động ngoài ý muốn bằng `concurrencyPolicy`, deadline, suspend có kiểm soát, retry budget, quyền tối thiểu và **idempotency dựa trên khóa nghiệp vụ**. Vận hành an toàn nghĩa là biết **lịch nào dự kiến chạy, lịch nào thực sự thành công và side effect nào đã được áp dụng**, kể cả sau khi Kubernetes tự dọn Job và Pod.
