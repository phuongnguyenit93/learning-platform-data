# Giới hạn thời gian chạy và chính sách xử lý lỗi của Pod

Một batch Job nhập dữ liệu đang chạy trên Kubernetes. Tác vụ có thể thành công sau vài phút, nhưng cũng có thể treo vì database không trả lời, thất bại vì đầu vào sai, bị evict do node gặp sự cố hoặc bị chạy lặp do retry. Một CronJob tạo Job đó theo lịch, nên còn có rủi ro nhiều lần chạy chồng lấn khi lần trước chưa kết thúc. Nếu không giới hạn thời gian và không phân loại lỗi, hệ thống có thể tiêu thụ tài nguyên kéo dài, làm quá tải dependency hoặc lặp lại giao dịch ngoài ý muốn.

Trong Kubernetes, **restartPolicy** ở Pod, **backoffLimit**, **activeDeadlineSeconds** và **podFailurePolicy** ở Job, cùng **startingDeadlineSeconds** và **concurrencyPolicy** ở CronJob giải quyết các vấn đề khác nhau. Bài này giải thích cách phối hợp chúng để một tác vụ có thể retry khi cần, dừng khi không thể phục hồi và vẫn an toàn đối với dữ liệu.

Bài học thuộc chương **Job và CronJob** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Kiến thức nối cơ chế điều phối Pod với scheduling, resource requests/limits, networking, RBAC, lưu trữ, autoscaling và việc vận hành workload theo **trạng thái mong muốn** (*desired state*).

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt trạng thái **container**, **Pod**, **Job** và **CronJob** khi công việc thành công, thất bại hoặc bị gián đoạn.
- Chọn **restartPolicy: Never** hoặc **OnFailure** và giải thích khi nào retry bằng container mới trong cùng Pod, khi nào retry bằng Pod mới.
- Thiết lập **backoffLimit** để ngăn vòng lặp lỗi kéo dài; đọc reason **BackoffLimitExceeded**.
- Phân biệt deadline của **toàn Job** với deadline của **mỗi Pod**, đồng thời biết deadline của CronJob chỉ giới hạn thời điểm bắt đầu.
- Dùng **podFailurePolicy** để phân loại lỗi theo exit code và Pod conditions, trong phạm vi tính năng cluster hỗ trợ.
- Hiểu **Indexed Job**, **backoffLimitPerIndex**, **maxFailedIndexes** và action **FailIndex** khi xử lý các phần việc độc lập.
- Chọn **Allow**, **Forbid**, **Replace** cho lịch CronJob và phòng tránh công việc chồng lấn.
- Dùng kubectl, Events, Job conditions, Pod status và logs để kiểm chứng cơ chế retry/deadline trong lab không tác động production.
- Thiết kế batch **idempotent**, có graceful shutdown, giới hạn tài nguyên và retention phù hợp.

## 2. Ba cấp đối soát: CronJob, Job và Pod

~~~mermaid
flowchart TD
    C["CronJob: schedule, startingDeadlineSeconds, concurrencyPolicy"]
    C -->|"Lịch đến và được phép"| J["Job: completions, parallelism, backoffLimit, activeDeadlineSeconds"]
    J --> P1["Pod lần thử A: restartPolicy"]
    J -->|"Nếu còn được retry"| P2["Pod lần thử B"]
    P1 --> A["Container A: Running -> Terminated"]
    P2 --> B["Container B: Running -> Terminated"]
    P1 --> F["Kết quả Pod / podFailurePolicy"]
    P2 --> F
    F --> J
~~~

- **CronJob controller** theo dõi lịch và tạo Job từ **jobTemplate**.
- **Job controller** theo dõi số lượng phần việc hoàn thành, thất bại và những giới hạn áp dụng để tạo thêm Pod hay dừng.
- **Kubelet** trên node khởi chạy container và xử lý restart theo Pod **restartPolicy**.
- **Ứng dụng trong container** quyết định mã thoát, checkpoint, timeout nội bộ, tính nhất quán dữ liệu và cách xử lý SIGTERM.

Đừng nhầm “Kubernetes retry” với “Kubernetes bảo đảm đúng một lần thực hiện giao dịch”. Một batch có thể được chạy lại, và hoạt động bên ngoài cluster cần có cơ chế chống trùng.

| Cấp | Cấu hình tiêu biểu | Quyết định |
| --- | --- | --- |
| CronJob | schedule, timeZone, startingDeadlineSeconds, concurrencyPolicy | Có tạo Job cho lịch này không? |
| Job | completions, parallelism, backoffLimit, activeDeadlineSeconds | Tạo thêm Pod hay kết thúc Job? |
| Pod template | restartPolicy, activeDeadlineSeconds, container resources | Pod/containers được phép hoạt động ra sao? |
| podFailurePolicy | rules, onExitCodes, onPodConditions | Pod Failed này có tính là lỗi cần retry không? |
| Process | exit code, transaction, backoff nội bộ | Công việc có hoàn thành đúng nghĩa nghiệp vụ không? |

## 3. Trạng thái Pod không đồng nghĩa trạng thái Job

**Pod phase** gồm những giá trị như Pending, Running, Succeeded, Failed và Unknown. **Job status** có các counter như active, succeeded, failed và các conditions.

| Trạng thái/quan sát | Ý nghĩa | Không nên suy ra |
| --- | --- | --- |
| Pod **Pending** | Pod đang chờ đủ điều kiện tạo/chạy container | Ứng dụng đã thực thi logic nghiệp vụ |
| Pod **Running** | Pod đã gán node và container đang chạy hoặc có thể restart | Job chắc chắn khỏe hoặc sắp Complete |
| Pod **Succeeded** | Các container của Pod đã kết thúc thành công theo quy tắc | Toàn Job có đủ số completions |
| Pod **Failed** | Lần thử Pod đã thất bại | Toàn Job lập tức Failed |
| Job **Complete=True** | Điều kiện hoàn thành Job đã được đáp ứng | Side effects chỉ diễn ra đúng một lần |
| Job **Failed=True** | Job được kết luận thất bại | Mọi Pod đã thực sự chạy ứng dụng rồi mới thất bại |

**CrashLoopBackOff** là lý do container đang chờ khởi động lại, không phải Pod phase. Với **restartPolicy: OnFailure**, một Pod có thể có **restartCount** lớn trong khi số Pod Failed bạn nhìn thấy vẫn nhỏ.

Ví dụ kiểm tra:

~~~bash
kubectl -n batch-lab get jobs,pods
kubectl -n batch-lab describe job <ten-job>
kubectl -n batch-lab describe pod <ten-pod>
kubectl -n batch-lab get pod <ten-pod> -o yaml
~~~

Đọc **status.containerStatuses[*].state**, **lastState**, **restartCount** và **exitCode**. Exit code 0 thường biểu thị thành công; exit code khác 0 biểu thị lỗi theo hợp đồng ứng dụng. **Exit code 137** không luôn đồng nghĩa OOMKilled: cần xem **reason**, limits và Events.

## 4. restartPolicy của Pod do Job quản lý

Với Job, **spec.template.spec.restartPolicy** sử dụng **Never** hoặc **OnFailure**. Không chọn **Always** cho Pod template của Job thông thường như Deployment, vì công việc batch cần có điểm kết thúc.

### 4.1. Never: thất bại dẫn đến Pod attempt riêng

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: sample-never
  namespace: batch-lab
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c", "echo failed; exit 7"]
~~~

Khi container thoát khác 0, kubelet không restart container đó trong cùng Pod. Pod có thể chuyển **Failed**, sau đó Job controller tạo Pod khác nếu còn quyền retry. Những Pod attempt có **UID khác nhau**, giúp tách logs và mã thoát từng lần thử.

**Never là lựa chọn bắt buộc khi dùng podFailurePolicy** để phân loại Pod failures. Nó cũng thường thuận tiện cho việc kiểm toán các lần thử độc lập.

### 4.2. OnFailure: có thể restart container trong cùng Pod

~~~yaml
spec:
  template:
    spec:
      restartPolicy: OnFailure
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c", "echo failed; exit 7"]
~~~

Kubelet có thể tạo container instance mới **bên trong cùng Pod** khi container lỗi. **Pod UID không đổi** cho lần restart này, còn **containerID** và **restartCount** có thể thay đổi.

Job controller xét cả container restart trong các Pod liên quan theo quy tắc **backoffLimit**. Một Job có một Pod nhìn thấy ở phase Running vẫn có thể chạm ngưỡng retry vì container đã lỗi nhiều lần.

| Đặc tính | Never | OnFailure |
| --- | --- | --- |
| Container lỗi | Không restart bên trong Pod | Kubelet có thể restart bên trong Pod |
| Khi retry | Thường tạo Pod mới | Có thể restart container trong Pod hiện hữu |
| Pod UID | Pod mới có UID mới | Restart trong Pod giữ nguyên UID |
| Lịch sử logs | Tìm theo từng Pod attempt | Xem restartCount và previous logs |
| Dùng podFailurePolicy | **Phù hợp/bắt buộc** | Không dùng cùng podFailurePolicy |
| Chi phí khởi tạo | Pod mới có chi phí scheduler/runtime | Có thể không cần tạo Pod object mới |

Dù dùng kiểu nào, ứng dụng phải chịu được việc thực hiện lại một số bước công việc.

## 5. backoffLimit: giới hạn số lần thử lỗi

**Job.spec.backoffLimit** giới hạn số failures/retries mà Job chấp nhận theo quy tắc controller. Với Job thông thường, giá trị mặc định thường là **6**, nhưng nên khai báo rõ theo nhu cầu. Trong trường hợp có **backoffLimitPerIndex**, giá trị mặc định liên quan có thể khác.

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: retry-limited
  namespace: batch-lab
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c", "echo retryable-error; exit 7"]
~~~

Controller áp dụng **backoff tăng dần** giữa những lần thử, tránh tạo quá nhiều Pod lỗi liên tiếp. Khi chạm giới hạn theo cơ chế Job, Job có thể Failed với **BackoffLimitExceeded**.

**backoffLimit: 2 không bảo đảm chính xác ba lần side effect nghiệp vụ.** Số Pod và lần restart có thể chịu ảnh hưởng của điều kiện race, xóa Pod, trạng thái termination, policy hoặc node. Idempotency phải được triển khai ở ứng dụng và storage/API bên ngoài.

### 5.1. Tại sao không tăng backoffLimit vô hạn?

Giả sử input CSV thiếu cột bắt buộc. Retry cùng file 50 lần vẫn thất bại và có thể gửi hàng loạt request vô ích. Tốt hơn là ứng dụng trả một **exit code cố định cho lỗi không thể phục hồi**, rồi dùng podFailurePolicy **FailJob**.

Với lỗi kết nối tạm thời, có thể retry với backoff có giới hạn, kết hợp **timeout** trong ứng dụng và **activeDeadlineSeconds** ở Job để tránh chạy quá lâu.

### 5.2. Theo dõi backoff khi OnFailure

Với OnFailure, đọc:

~~~bash
kubectl -n batch-lab get pods -o wide
kubectl -n batch-lab describe pod <ten-pod>
kubectl -n batch-lab logs <ten-pod> -c worker --previous
~~~

Nếu Pod có container restart liên tục, Job có thể tính những restart đó vào ngưỡng backoff. **Đếm số Pod Failed không đủ** để kết luận Job còn bao nhiêu retry.

## 6. Hai cấp activeDeadlineSeconds

Đây là điểm dễ cấu hình nhầm nhất trong bài:

| Nơi cấu hình | Giới hạn | Hành vi khi hết hạn |
| --- | --- | --- |
| **Job.spec.activeDeadlineSeconds** | Thời gian hoạt động của **toàn bộ Job**, từ mốc startTime do Job controller quản lý | Job controller chấm dứt tiến trình Job và xử lý Pod còn hoạt động; Job có thể Failed với **DeadlineExceeded** |
| **Job.spec.template.spec.activeDeadlineSeconds** | Thời gian hoạt động của **từng Pod** | Kubelet kết thúc Pod quá hạn; Pod Failed, Job có thể retry |
| **CronJob.spec.startingDeadlineSeconds** | Khoảng trễ cho phép để **tạo/bắt đầu lần Job theo lịch** | Lịch đến muộn quá mức có thể bị bỏ qua; không giới hạn runtime Job |

Hai trường đầu tên giống nhau nhưng cấp và ý nghĩa khác nhau.

### 6.1. Deadline tổng ở cấp Job

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: report-deadline
  namespace: batch-lab
spec:
  activeDeadlineSeconds: 300
  backoffLimit: 5
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: report
          image: busybox:1.36
          command: ["/bin/sh", "-c", "sleep 900"]
~~~

Job có ngân sách hoạt động **300 giây** theo mốc controller theo dõi, dù tác vụ đang ngủ **900 giây**. Khi deadline hết trước khi hoàn thành, controller dừng tiến trình Job, chấm dứt Pod liên quan và đánh dấu thất bại.

**Deadline tổng có thể dừng Job trước khi hết backoffLimit.** Retry không được tiếp tục chỉ vì còn số lần retry nếu thời hạn tổng đã hết.

### 6.2. Deadline cho mỗi Pod attempt

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: report-pod-deadline
  namespace: batch-lab
spec:
  activeDeadlineSeconds: 120
  backoffLimit: 1
  template:
    spec:
      activeDeadlineSeconds: 15
      restartPolicy: Never
      containers:
        - name: report
          image: busybox:1.36
          command: ["/bin/sh", "-c", "sleep 90"]
~~~

Mỗi Pod attempt có thời gian hoạt động tối đa khoảng **15 giây** theo quy tắc Pod deadline. Khi Pod thất bại vì **DeadlineExceeded**, Job vẫn có thể tạo Pod khác nếu chưa vượt backoff và chưa hết deadline tổng **120 giây**.

**Pod-level activeDeadlineSeconds không phải giới hạn tổng Job.** Một Pod bị kết thúc sau thời hạn không có nghĩa Job chắc chắn dừng toàn bộ.

### 6.3. Deadline và scheduling

Thời gian scheduling, image pull, init containers, startup và chờ node có thể khiến Job hoặc Pod không hoàn thành đúng ngân sách đã đặt. Không lấy thời gian xử lý trung bình khi hệ thống lý tưởng rồi đặt deadline quá sát.

Với Job bị suspend/resume, **startTime** và cách tính deadline có quy tắc riêng, có thể được reset khi resume theo hành vi controller. Không dùng suspend như phương án gia hạn thời hạn tự phát, cần xác minh trên cluster đang vận hành.

### 6.4. terminationGracePeriodSeconds là cơ chế khác

**Pod.spec.terminationGracePeriodSeconds** điều khiển khoảng graceful shutdown khi Pod/container phải dừng theo quy tắc Kubernetes. Nó **không** thay thế Job activeDeadlineSeconds. Khi hết deadline, thời gian dừng thực tế còn liên quan quá trình chấm dứt container, volume, node và cập nhật status.

## 7. podFailurePolicy: phân loại lỗi có chủ đích

Một Job có thể thất bại vì các lý do khác nhau:

- **Exit 42:** dữ liệu đầu vào sai, không thể sửa bằng retry.
- **Exit 7:** kết nối tạm thời tới database lỗi, có thể thử lại.
- **Pod bị evict** do gián đoạn đã được node/controller ghi nhận.
- **Container bị OOMKilled:** có thể cần tăng memory hoặc sửa mã, không nên retry mãi.

**Job.spec.podFailurePolicy** cho phép áp dụng **rules** theo mã thoát hoặc Pod condition. Những cluster hỗ trợ tính năng sẽ xét rule **theo thứ tự**, rule đầu tiên khớp quyết định action; failure không khớp thường được tính theo quy tắc **Count** mặc định.

| Action | Hiệu quả | Dùng khi |
| --- | --- | --- |
| **FailJob** | Dừng Job khi failure khớp, thay vì retry tiếp | Lỗi không thể tự phục hồi |
| **Count** | Đếm failure vào backoff | Lỗi được phép retry có giới hạn |
| **Ignore** | Không tính failure này vào backoff, có thể thử lại | Gián đoạn hạ tầng có tín hiệu rõ |
| **FailIndex** | Dừng index lỗi nhưng cho phép xử lý index khác | Indexed Job có backoff per index |

**Ràng buộc bắt buộc: podFailurePolicy yêu cầu restartPolicy: Never.** Với OnFailure, container có thể restart trong cùng Pod trước khi tạo một Pod Failed phù hợp để phân loại.

### 7.1. FailJob theo exit code

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: import-data
  namespace: batch-lab
spec:
  backoffLimit: 5
  podFailurePolicy:
    rules:
      - action: FailJob
        onExitCodes:
          containerName: importer
          operator: In
          values: [42]
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: importer
          image: busybox:1.36
          command: ["/bin/sh", "-c", "echo invalid-data; exit 42"]
~~~

Khi container tên **importer** thoát 42 và Pod thất bại, Job controller có thể áp dụng FailJob mà **không chờ dùng hết backoffLimit=5**. Đối với mã thoát khác không khớp rule, Job áp dụng hành vi Count mặc định.

Một chương trình thực tế phải quy ước rõ exit codes, kiểm thử chúng và không dùng cùng mã cho nhiều lỗi có cách xử lý khác nhau.

### 7.2. Ignore theo Pod condition

Một số gián đoạn hạ tầng được phản ánh qua **DisruptionTarget** Pod condition trên cluster hỗ trợ:

~~~yaml
podFailurePolicy:
  rules:
    - action: Ignore
      onPodConditions:
        - type: DisruptionTarget
          status: "True"
    - action: FailJob
      onExitCodes:
        containerName: importer
        operator: In
        values: [42]
~~~

Đây là đoạn ở **Job.spec**, không phải manifest Job đầy đủ. Mục tiêu là không tiêu tốn backoff budget khi một Pod Failed vì loại disruption đã được xác định, nhưng vẫn dừng với lỗi dữ liệu fatal.

**Không tạo quy tắc Ignore mọi Pod Failed.** Nếu chương trình luôn lỗi mà failure bị bỏ qua, Job có thể liên tục tạo attempt mới và không tới ngưỡng backoff. Nên có deadline tổng hoặc cơ chế giới hạn bên ngoài phù hợp.

### 7.3. Rule order, termination và Job conditions

Rule **đầu tiên** khớp thắng, vì thế nên đặt rule cụ thể cho disruption và lỗi fatal trước những quy tắc bao quát.

podFailurePolicy thường được đánh giá khi Pod đã vào trạng thái **Failed** phù hợp. Một Pod đang Terminating có **deletionTimestamp** nhưng chưa kết thúc hoàn toàn có thể chưa được policy xử lý. Trên các phiên bản mới, Job có thể có điều kiện **FailureTarget** trước **Failed**, vì controller cần kết thúc các Pod còn lại.

Không kết luận policy không hoạt động chỉ vì bạn đọc Job quá sớm. So thời điểm Pod Failed, container exitCode, Events và Job conditions.

## 8. Indexed Job: giới hạn lỗi theo từng phần việc

Với batch xử lý nhiều shard độc lập, dùng **completionMode: Indexed** để mỗi Pod biết index công việc của nó. Các tính năng **backoffLimitPerIndex**, **maxFailedIndexes** và action **FailIndex** cần cluster hỗ trợ tương ứng.

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: indexed-export
  namespace: batch-lab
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
        - name: exporter
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "processing index=$JOB_COMPLETION_INDEX"
              exit 0
~~~

Ý nghĩa:

- **completions: 4:** bốn chỉ số công việc, thường là 0, 1, 2, 3.
- **parallelism: 2:** mục tiêu tối đa hai Pod xử lý đồng thời.
- **backoffLimitPerIndex: 1:** giới hạn retry lỗi cho từng index.
- **maxFailedIndexes: 1:** giới hạn số index có thể thất bại trước khi controller đi đến quyết định dừng phù hợp.
- **JOB_COMPLETION_INDEX:** biến môi trường giúp container biết phần việc của mình khi Indexed Job được hỗ trợ.

Khi dùng podFailurePolicy cùng Indexed Job và per-index backoff, action **FailIndex** có thể kết thúc một index hỏng mà không lập tức kết thúc các index còn lại. Đọc **completedIndexes/failedIndexes** và Job conditions nếu được API cung cấp.

**Một vài index thành công không chứng minh toàn Job thành công.** Ngoài Kubernetes status, còn phải xác minh tính nhất quán của kết quả batch và các side effects theo index.

## 9. CronJob: kiểm soát lúc bắt đầu chứ không phải thời gian chạy

CronJob có các quyết định ở cấp lịch; ví dụ:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: periodic-report
  namespace: batch-lab
spec:
  schedule: "*/10 * * * *"
  timeZone: "Etc/UTC"
  startingDeadlineSeconds: 120
  concurrencyPolicy: Forbid
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 1
      activeDeadlineSeconds: 300
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: busybox:1.36
              command: ["/bin/sh", "-c", "echo scheduled-report; sleep 15"]
~~~

Ba ý nghĩa khác nhau:

1. **schedule**: thời điểm danh nghĩa một lần Job được lập lịch.
2. **startingDeadlineSeconds**: lịch bị trễ bao lâu vẫn còn cơ hội tạo Job; quá hạn có thể bị bỏ.
3. **jobTemplate.spec.activeDeadlineSeconds**: thời gian hoạt động tối đa **của Job đã được tạo**, không phải độ trễ CronJob.

Ví dụ: lịch đáng lẽ chạy lúc 10:00, controller tạo Job lúc 10:01. Với startingDeadlineSeconds **120**, lần chạy vẫn có thể được tạo hợp lệ. Sau đó nó có thể chạy đến deadline riêng của Job **300 giây** kể từ startTime của Job. Không dùng startingDeadlineSeconds để giới hạn runtime.

### 9.1. Chọn concurrencyPolicy

| Giá trị | Khi Job của cùng CronJob vẫn đang chạy | Hệ quả |
| --- | --- | --- |
| **Allow** | Tạo Job theo lịch, có thể chạy đồng thời | Nhanh nhưng phải chịu được overlap |
| **Forbid** | Bỏ qua lịch mới nếu lần trước chưa xong | Tránh overlap nhưng có thể bỏ lịch |
| **Replace** | Thay Job đang chạy bằng Job mới | Có thể mất công việc đang làm và side effects chưa hoàn tất |

**concurrencyPolicy chỉ giới hạn các Jobs từ chính CronJob đó**; không chặn một Job được tạo thủ công hoặc Job của CronJob khác chạy cùng logic. **Forbid không phải queue** bảo đảm mọi lần chạy bị bỏ đều được thực hiện về sau. **Replace không rollback DB, file hay API call** đã xảy ra.

### 9.2. Timezone, lịch bị trễ và missed schedules

Nên khai báo **timeZone** bằng tên IANA hợp lệ như **Etc/UTC**, nếu cluster hỗ trợ. Không lồng **TZ/CRON_TZ** vào biểu thức schedule khi API không chấp nhận. Lịch CronJob không phải bộ hẹn giờ có độ chính xác tuyệt đối: controller hoạt động theo chu kỳ và việc tạo Job có thể bị trễ hoặc bỏ trong những tình huống cụ thể.

Đặt **startingDeadlineSeconds quá ngắn** so với chu kỳ kiểm tra của controller có thể khiến lịch không được tạo. Nếu **startingDeadlineSeconds** không đặt, CronJob có thể xử lý missed schedules theo những giới hạn riêng; vì vậy khi khởi động lại controller sau thời gian dài, phải xem rủi ro tạo bù các Job.

### 9.3. suspend không dừng Job đang chạy

~~~yaml
spec:
  suspend: true
~~~

**suspend=true** ngăn CronJob tạo những Job theo lịch mới, nhưng những Job đã tạo tiếp tục tồn tại và hoạt động theo chính sách của chính chúng. Khi bỏ suspend, missed schedules có thể được xét lại tùy startingDeadlineSeconds và chính sách controller; không mở lại hàng loạt CronJob production mà chưa đánh giá tải.

## 10. Job Completed/Failed và cleanup

Job controller ghi nhận số Pod **active**, **succeeded**, **failed** và những conditions. Tùy phiên bản, các điều kiện cuối có thể chỉ được đánh dấu khi các Pod liên quan đã thực sự kết thúc.

| Trường/condition | Ý nghĩa |
| --- | --- |
| **status.active** | Số Pod còn được tính là đang hoạt động |
| **status.succeeded** | Số lần Pod thành công được controller ghi nhận |
| **status.failed** | Số lần Pod thất bại được controller ghi nhận |
| **Complete=True** | Job đã hoàn thành theo yêu cầu |
| **Failed=True** | Job đã kết luận thất bại |
| **FailureTarget=True** | Controller đã xác định cần kết thúc Job với lỗi và đang xử lý Pod liên quan, khi có |
| **BackoffLimitExceeded** | Đã vượt giới hạn retry/failure |
| **DeadlineExceeded** | Đã hết deadline ở cấp tương ứng; cần đọc Pod hay Job status |
| **PodFailurePolicy** | Policy đã nhận diện lỗi được quy tắc xử lý, xem message cụ thể |

### 10.1. TTLSecondsAfterFinished

~~~yaml
spec:
  ttlSecondsAfterFinished: 3600
~~~

TTL này chỉ bắt đầu tính khi Job đã **Complete hoặc Failed** và được TTL-after-finished controller xử lý; nó nhằm **dọn Job sau khi kết thúc**, không dừng Job đang treo. Khi Job bị xóa, Pods thuộc Job thường được dọn theo garbage collection.

Nếu logs/artifacts cần giữ lâu để audit, xuất chúng ra hệ thống bền vững trước khi Job bị dọn.

### 10.2. CronJob history limits

~~~yaml
successfulJobsHistoryLimit: 2
failedJobsHistoryLimit: 2
~~~

Các trường này giới hạn số Job đã hoàn thành thuộc CronJob được giữ lại, không phải giới hạn số Pod retry, thời hạn chạy, hay chính sách đảm bảo dữ liệu. **History limits và TTL có thể cùng dọn tài nguyên**; cần thiết kế retention phù hợp.

## 11. Idempotency và retry: trách nhiệm ở ứng dụng

Kubernetes Job quản lý số Pod và kết quả, nhưng không cung cấp mặc định **exactly-once execution** cho mọi side effect bên ngoài. Tác vụ có thể retry do exit code lỗi, bị evict hoặc được tạo lại trong quá trình controller đối soát.

Một lần gửi email, ghi hóa đơn hoặc upload file có thể đã thành công nhưng ứng dụng chưa kịp ghi “đã hoàn thành” trước khi Pod chết. Attempt tiếp theo không được phát lại tác vụ một cách mù quáng.

Các kỹ thuật thường dùng:

- **Idempotency key**: định danh ổn định cho một công việc hoặc một index.
- **Unique constraint/transaction**: chỉ ghi một bản ghi nghiệp vụ.
- **Checkpoint** và resume: tiếp tục từ bước đã commit bền vững.
- **Timeout** cho truy vấn database và HTTP API; không đợi mãi.
- **Retry có backoff/jitter** ở đúng tầng khi gặp lỗi thoáng qua.
- **Graceful SIGTERM**: hoàn tất hoặc rollback thao tác đang dở trong giới hạn termination.
- **Giới hạn song song** để không làm quá tải dependency.

Một Job thất bại vì timeout vẫn có thể đã ghi một phần dữ liệu. Điều cần bảo vệ là **tính đúng nghiệp vụ**, không chỉ mục tiêu Job chuyển Complete.

## 12. Lab 1: Job bị dừng bởi deadline tổng

Chỉ chạy trên cluster thử nghiệm. Cần kubectl, quyền tạo namespace/Job và khả năng kéo image **busybox:1.36**. Tác vụ chỉ chạy **sleep**, không đụng database hoặc tài nguyên bên ngoài.

### Bước 1 — Xác minh context và namespace

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace batch-lab
kubectl auth can-i create jobs -n batch-lab
kubectl auth can-i get pods -n batch-lab
~~~

Nếu namespace đã tồn tại, xác minh nó được dành riêng cho lab này. Nếu không có quyền tạo namespace, dùng namespace lab được cấp và sửa nhất quán **metadata.namespace** cùng các lệnh **-n**.

### Bước 2 — Lưu job-total-deadline.yaml

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: job-total-deadline
  namespace: batch-lab
spec:
  activeDeadlineSeconds: 25
  backoffLimit: 4
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "starting a long task"
              sleep 120
              echo "this should not complete within deadline"
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
~~~

~~~bash
kubectl apply --dry-run=server -f job-total-deadline.yaml
kubectl apply -f job-total-deadline.yaml
kubectl -n batch-lab get job job-total-deadline -w
~~~

Bấm **Ctrl+C** để dừng lệnh watch sau khi quan sát; dừng watch không ảnh hưởng Job.

Kỳ vọng Job thất bại khi vượt **25 giây** theo mốc startTime của controller, dù container định sleep 120 giây. Xác minh:

~~~bash
kubectl -n batch-lab describe job job-total-deadline
kubectl -n batch-lab get job job-total-deadline -o yaml
kubectl -n batch-lab get pods -l 'batch.kubernetes.io/job-name=job-total-deadline' -o wide
kubectl -n batch-lab get events --sort-by=.metadata.creationTimestamp
~~~

Khi Job chưa kịp schedule/khởi động container, deadline tổng vẫn có thể hết; cần đọc Events trước khi kết luận chương trình đã chạy.

## 13. Lab 2: giới hạn từng Pod và retry có kiểm soát

Lưu **job-pod-deadline.yaml**:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: job-pod-deadline
  namespace: batch-lab
spec:
  activeDeadlineSeconds: 120
  backoffLimit: 1
  template:
    spec:
      activeDeadlineSeconds: 15
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "attempt started"
              sleep 90
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
~~~

~~~bash
kubectl apply --dry-run=server -f job-pod-deadline.yaml
kubectl apply -f job-pod-deadline.yaml
kubectl -n batch-lab get pods -l 'batch.kubernetes.io/job-name=job-pod-deadline' -w
~~~

Pod đầu tiên dự kiến hết **deadline 15 giây** và bị đánh dấu Failed. Job có thể tạo Pod retry theo **backoffLimit: 1**. Tùy điều kiện thực tế và thứ tự sự kiện, Job cuối có thể Failed vì **BackoffLimitExceeded** hoặc **DeadlineExceeded** cấp Job; phải xem reason thay vì đoán.

~~~bash
kubectl -n batch-lab get job job-pod-deadline -o yaml
kubectl -n batch-lab get pods \
  -l 'batch.kubernetes.io/job-name=job-pod-deadline' -o wide
kubectl -n batch-lab get events --sort-by=.metadata.creationTimestamp
~~~

So **Pod names, UIDs và phase** giữa các attempt. Với restartPolicy Never, retries thường dùng **Pod mới**, khác với việc tăng restartCount trong cùng Pod.

## 14. Lab 3: exit code 42 kích hoạt FailJob

Lưu **job-fatal-exit.yaml**:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: job-fatal-exit
  namespace: batch-lab
spec:
  backoffLimit: 6
  activeDeadlineSeconds: 120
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
      automountServiceAccountToken: false
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "fatal input error"
              exit 42
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
~~~

~~~bash
kubectl apply --dry-run=server -f job-fatal-exit.yaml
kubectl apply -f job-fatal-exit.yaml
kubectl -n batch-lab describe job job-fatal-exit
kubectl -n batch-lab get pods -l 'batch.kubernetes.io/job-name=job-fatal-exit' -o wide
~~~

Trên cluster hỗ trợ **podFailurePolicy**, Pod thoát **42** và rule **FailJob** giúp Job dừng mà không phải dùng hết sáu lần retry. Phải đợi Pod đạt trạng thái kết thúc thích hợp và Job controller cập nhật điều kiện; kết quả ngay sau Apply có thể chưa có Failed=True.

Nếu API server báo trường không hỗ trợ hoặc validation lỗi, không cố dùng force để vượt schema; ghi nhận phiên bản/tính năng cluster và bỏ qua phần lab này.

### 14.1. Đối chiếu ba Job

~~~bash
kubectl -n batch-lab get jobs -o wide
kubectl -n batch-lab get pods --show-labels
kubectl -n batch-lab get events --sort-by=.metadata.creationTimestamp
~~~

| Job | Điều mong đợi | Trường cần kiểm tra |
| --- | --- | --- |
| **job-total-deadline** | Deadline của Job hết | Job.status.conditions, reason DeadlineExceeded |
| **job-pod-deadline** | Pod hết deadline, Job cân nhắc retry | Pod phase/UID, backoff, conditions |
| **job-fatal-exit** | Exit 42 -> FailJob | Exit code, policy rule, Job FailureTarget/Failed |

Khi có nhiều Pod attempt, **kubectl logs job/<name>** có thể chỉ chọn một Pod. Để đọc đầy đủ, liệt kê Pod theo label **batch.kubernetes.io/job-name** rồi đọc logs từng Pod.

### 14.2. Dọn tài nguyên lab

~~~bash
kubectl -n batch-lab delete job job-total-deadline --ignore-not-found
kubectl -n batch-lab delete job job-pod-deadline --ignore-not-found
kubectl -n batch-lab delete job job-fatal-exit --ignore-not-found
~~~

Không xóa namespace nếu còn tài nguyên của người khác. Các Pod thuộc Job thường được garbage collector dọn theo propagation policy; có thể có độ trễ.

## 15. Lab CronJob an toàn với suspend

Để quan sát cấu hình CronJob mà không vô tình tạo Job định kỳ, dùng **suspend: true**. Lưu **cronjob-safe-demo.yaml**:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: cron-safe-demo
  namespace: batch-lab
spec:
  schedule: "*/5 * * * *"
  timeZone: "Etc/UTC"
  suspend: true
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 120
  successfulJobsHistoryLimit: 1
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      activeDeadlineSeconds: 60
      backoffLimit: 1
      ttlSecondsAfterFinished: 300
      template:
        spec:
          restartPolicy: Never
          automountServiceAccountToken: false
          containers:
            - name: report
              image: busybox:1.36
              command: ["/bin/sh", "-c"]
              args:
                - |
                  echo "manual run from CronJob template"
                  sleep 5
~~~

~~~bash
kubectl apply --dry-run=server -f cronjob-safe-demo.yaml
kubectl apply -f cronjob-safe-demo.yaml
kubectl -n batch-lab describe cronjob cron-safe-demo
~~~

Vì **suspend: true**, controller không tự tạo Job theo lịch mới. Có thể tạo một Job thử nghiệm **thủ công** từ template mà không bật lịch:

~~~bash
kubectl -n batch-lab create job cron-manual-preview \
  --from=cronjob/cron-safe-demo
kubectl -n batch-lab wait --for=condition=complete job/cron-manual-preview --timeout=120s
kubectl -n batch-lab logs job/cron-manual-preview
~~~

Lệnh này tạo **Job độc lập** từ template; concurrencyPolicy không bảo đảm khóa nó với các Job khác từ nguồn khác. Nếu tên Job đã tồn tại, chọn tên thử nghiệm khác thay vì xóa tài nguyên lạ.

~~~bash
kubectl -n batch-lab delete job cron-manual-preview --ignore-not-found
kubectl -n batch-lab delete cronjob cron-safe-demo --ignore-not-found
~~~

Đừng chuyển **suspend=false** trên production nếu chưa hiểu khả năng controller tính missed schedules và khởi chạy bù.

## 16. Chẩn đoán khi batch không hoàn thành

| Triệu chứng | Khả năng nguyên nhân | Cách tìm hiểu |
| --- | --- | --- |
| Job chạy quá lâu | Không có deadline, app treo hoặc đợi dependency | Pod logs, timeout nội bộ, Job activeDeadlineSeconds |
| Job Failed: **DeadlineExceeded** | Deadline toàn Job hết | Job startTime, spec.activeDeadlineSeconds, Events |
| Pod Failed: **DeadlineExceeded**, Job còn Active | Deadline riêng của Pod, có thể retry | Pod spec.activeDeadlineSeconds, Job backoffLimit |
| Job Failed: **BackoffLimitExceeded** | Lỗi nhiều attempt hoặc restart | Pod phases, restartCount, exit code |
| CrashLoopBackOff nhưng chỉ một Pod | restartPolicy OnFailure | lastState, previous logs, restartCount |
| podFailurePolicy bị API từ chối | restartPolicy khác Never, sai schema hoặc cluster chưa hỗ trợ | kubectl dry-run=server, lỗi validation |
| Exit 42 nhưng policy chưa FailJob | Pod chưa Failed, rule không khớp hoặc controller chưa đối soát | Container name/exitCode, Pod phase, Job conditions |
| Job retry liên tục vì Ignore | Rule quá rộng | Thu hẹp policy, thêm overall deadline |
| CronJob không tạo Job | suspend, lịch chưa đến, Forbid, missed deadline | describe CronJob, active Jobs, status |
| Nhiều Job trùng logic | Allow, lịch chồng hoặc Job được tạo thủ công | ownerReferences, schedule, idempotency |
| Replace mất công việc đang dở | CronJob thay Job đang chạy | Chọn concurrencyPolicy và checkpoint phù hợp |
| Pod Pending | Scheduling, quota, PVC, image pull | describe Pod, scheduler/runtime Events |
| OOMKilled | Limit memory hoặc workload sử dụng memory cao | reason, resource metrics, logs |
| Job Complete nhưng output trùng | Retry không idempotent | Unique key, transaction, audit nghiệp vụ |
| Job/Pod biến mất | TTL, history limit hoặc cleanup | Retention, logs tập trung |

### 16.1. Điều tra theo từng cấp

1. **CronJob:** lịch mong muốn, timeZone, suspend, startingDeadlineSeconds, concurrencyPolicy và ownerReferences của Jobs.
2. **Job:** completions, parallelism, backoffLimit, activeDeadlineSeconds, podFailurePolicy, conditions và Events.
3. **Pod:** phase, Pod activeDeadlineSeconds, node, restarts, lastState và deletionTimestamp.
4. **Ứng dụng:** exit code, timeout, logs, dependency errors, checkpoint và idempotency key.
5. **Hạ tầng:** CPU/memory, OOM, taints, node affinity, PVC/PV, CNI, registry và quota.

~~~bash
kubectl config current-context
kubectl -n batch-lab get cronjobs,jobs,pods
kubectl -n batch-lab describe job <ten-job>
kubectl -n batch-lab get job <ten-job> -o yaml
kubectl -n batch-lab get pods -l 'batch.kubernetes.io/job-name=<ten-job>' -o wide
kubectl -n batch-lab get events --sort-by=.metadata.creationTimestamp
~~~

Các chuỗi **<ten-job>** và **<ten-pod>** trong ví dụ là placeholder, cần thay bằng tên thực tế khi chạy.

## 17. Vận hành an toàn và quan sát

**RBAC:** Job chỉ nên có ServiceAccount với quyền cần thiết. Nếu không gọi Kubernetes API, cân nhắc **automountServiceAccountToken: false**. Không dùng cluster-admin cho một batch xử lý dữ liệu thông thường.

**Storage:** Pod retry có thể chạy trên node khác. Dữ liệu trong filesystem tạm của Pod cũ không tự chuyển sang Pod mới. Dùng object storage/PVC/DB theo semantics phù hợp và xác minh access modes, data consistency trước khi retry hoặc chạy song song.

**Scheduling và tài nguyên:** Job Pod có thể Pending vì request CPU/memory quá cao hoặc thiếu node phù hợp; tăng backoffLimit không sửa thiếu capacity. **parallelism** điều chỉnh concurrency, **backoffLimit** điều chỉnh retry, **activeDeadlineSeconds** điều chỉnh thời gian; không thay thế nhau.

**Autoscaling:** HPA thường quản lý replicas của workload có scale subresource, không tự điều chỉnh toàn bộ semantics retry của Job. Job dùng completions/parallelism; CronJob dùng schedule.

**Quan sát:** theo dõi duration, active/succeeded/failed counters, Pod failures, exit codes, number of restarts, missed schedules, failed indexes, CPU/memory và **kết quả nghiệp vụ**. Jobs có thể bị xóa bởi TTL/history limits nên logs dài hạn phải được chuyển ra hệ thống lưu trữ độc lập.

**Thay đổi desired state:** khi Job/CronJob được quản lý qua GitOps/Helm/operator, sửa nguồn cấu hình thay vì patch tay rồi để controller đồng bộ ngược. Trước rollout, kiểm tra context, namespace, diff và server dry-run; áp dụng quyền tối thiểu.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “OnFailure luôn tạo Pod mới” | Kubelet có thể restart container trong cùng Pod |
| “Job dùng restartPolicy Always” | Job Pod template thông thường chọn Never hoặc OnFailure |
| “backoffLimit=2 tức chính xác ba lần nghiệp vụ” | Job retry không bảo đảm exactly-once side effect |
| “Pod activeDeadlineSeconds kết thúc toàn Job” | Chỉ giới hạn một Pod; Job có thể tạo attempt khác |
| “CronJob startingDeadlineSeconds dừng Job sau thời gian đó” | Chỉ giới hạn độ trễ bắt đầu lịch |
| “TTLSecondsAfterFinished dừng Job bị treo” | Chỉ dọn sau khi Job đã kết thúc |
| “podFailurePolicy hoạt động với OnFailure” | Cần restartPolicy Never |
| “Ignore mọi failure giúp batch luôn tiến tới” | Có thể retry vô hạn và làm tăng tải |
| “Exit 42 FailJob vẫn cần thử hết backoffLimit” | Rule FailJob có thể dừng ngay khi failure phù hợp |
| “Forbid là hàng đợi thực thi mọi lịch” | Lịch trùng có thể bị bỏ, không tự xếp hàng |
| “Replace hoàn nguyên thay đổi trong DB” | Nó chỉ thay Job đang chạy; không rollback side effects |
| “Complete nghĩa chỉ thực hiện đúng một lần” | Ứng dụng phải có idempotency |
| “137 chắc chắn OOMKilled” | Đọc terminated.reason và Events |
| “Job Failed nghĩa container đã chạy” | Deadline hoặc hạ tầng có thể ngăn Pod chạy |
| “Tăng retry giải quyết Pod Pending” | Phải kiểm tra scheduling/quota/capacity |
| “Cleanup không ảnh hưởng observability” | TTL/history limits có thể xóa logs/Pod cần điều tra |

## 19. Checklist trước khi triển khai production

1. Công việc **hoàn thành** dựa trên điều kiện nào? Exit code 0 đã đủ hay cần kiểm tra output/transaction?
2. Chọn **Never** hay **OnFailure** có phù hợp với yêu cầu truy vết từng attempt không?
3. backoffLimit bao nhiêu là hợp lý, chi phí retry có chấp nhận được không?
4. Lỗi input/config/permission nào phải **FailJob** ngay? Lỗi nào được **Count** hoặc **Ignore**?
5. Có giới hạn **Job activeDeadlineSeconds** và timeout **Pod/ứng dụng** chưa?
6. Với Indexed Job, đã kiểm tra **backoffLimitPerIndex**, failedIndexes và tính idempotent từng index chưa?
7. Với CronJob, schedule, timezone, **startingDeadlineSeconds** và **concurrencyPolicy** có đúng nhu cầu không?
8. Nếu lịch bị bỏ hoặc chạy chồng, dữ liệu có bị trùng, thiếu hay ghi đè không?
9. Task có xử lý SIGTERM và checkpoint/rollback an toàn trước khi hết deadline không?
10. Pod đã có resources requests/limits, namespace quota, permissions và storage phù hợp chưa?
11. Có cần quyền Kubernetes API thật không? Nếu không, đã hạn chế ServiceAccount token chưa?
12. TTL và history limits có đủ thời gian để điều tra và thu thập logs không?
13. Đã thử các mã thoát quan trọng, tình huống dependency timeout và job deadline trên cluster thử nghiệm chưa?
14. Có cảnh báo cho Job Failed, CronJob missed schedules và số retry tăng bất thường không?
15. Có kế hoạch rollback và cập nhật nguồn GitOps/Helm sau khi thay đổi không?

## 20. Câu hỏi tự kiểm tra

1. Vì sao retry của Job dùng **Never** thường làm Pod UID thay đổi, còn container restart với **OnFailure** có thể giữ nguyên UID?
2. Cách hiểu đúng của **backoffLimit** khi Job dùng **OnFailure** là gì?
3. **Job.spec.activeDeadlineSeconds** và **spec.template.spec.activeDeadlineSeconds** khác nhau thế nào?
4. Khi một Pod hết deadline rồi Job tạo Pod khác, đó có phải lỗi Kubernetes không?
5. Job có backoffLimit 6 nhưng FailJob khi exit code 42. Vì sao không cần chờ sáu lần lỗi?
6. **Count**, **Ignore**, **FailJob**, **FailIndex** khác nhau ở điểm nào?
7. Vì sao mọi rule **Ignore** phải có phạm vi hẹp và lớp bảo vệ deadline?
8. Indexed Job được gì khi sử dụng **backoffLimitPerIndex** thay vì chỉ dùng backoff chung?
9. Khi lịch CronJob bị trễ, **startingDeadlineSeconds** có ảnh hưởng đến runtime của Job đã được tạo không?
10. Khác biệt giữa **Allow**, **Forbid**, **Replace** là gì? Chúng có chặn Job từ CronJob khác không?
11. Vì sao **suspend=true** không dừng một Job đã được CronJob tạo?
12. TTLSecondsAfterFinished khác successfulJobsHistoryLimit/failedJobsHistoryLimit ra sao?
13. Job báo exit code 137; bạn cần xem thông tin gì trước khi kết luận nguyên nhân?
14. Một Job Complete nhưng đã gửi thông báo email hai lần. Cần thay đổi gì để đảm bảo đúng nghiệp vụ?
15. Khi Job Pending do thiếu node capacity, vì sao backoffLimit không phải nơi cần sửa đầu tiên?

**Ghi nhớ:** **restartPolicy** điều khiển container restart trong Pod; **backoffLimit** và **podFailurePolicy** điều khiển cách Job đếm hoặc dừng sau lỗi; **activeDeadlineSeconds** giới hạn thời gian ở cấp Job hoặc Pod; còn **startingDeadlineSeconds** và **concurrencyPolicy** điều khiển việc tạo Jobs theo lịch CronJob. Hãy khai báo đúng cấp, giới hạn retry và thời gian, xây dựng công việc idempotent, rồi kiểm tra Job conditions, Pod status, Events và kết quả nghiệp vụ trước khi đưa lên production.
