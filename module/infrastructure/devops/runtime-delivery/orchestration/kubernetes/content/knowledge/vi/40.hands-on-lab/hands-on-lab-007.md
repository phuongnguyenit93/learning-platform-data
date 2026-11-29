# Chạy Job cùng CronJob và kiểm tra retry hoặc tác vụ chồng nhau

## 1. Bối cảnh và kết quả cần đạt

Trong Kubernetes, **Deployment** duy trì những tiến trình phục vụ lâu dài, còn **Job** dành cho công việc cần hoàn thành một số lần nhất định rồi kết thúc. **CronJob** giúp tạo các Job theo lịch, chẳng hạn tổng hợp báo cáo mỗi giờ, xuất dữ liệu mỗi đêm hoặc dọn bản ghi hết hạn. Thực tế, hai rủi ro thường xuất hiện khi chuyển tác vụ định kỳ từ máy chủ truyền thống sang cluster:

- Tác vụ thất bại giữa chừng, Kubernetes thử lại, nhưng tác vụ đã ghi một phần dữ liệu nên lần thử tiếp theo tạo **bản ghi trùng**.
- Một lần chạy chưa xong thì lịch tiếp theo đã đến, khiến hai Job cùng sửa một bảng dữ liệu hoặc cùng tải một file lên object storage, dẫn tới **chồng nhau**.

Bài thực hành **“Chạy Job cùng CronJob và kiểm tra retry hoặc tác vụ chồng nhau”** nằm trong chương **Thực hành tổng hợp** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Module cung cấp kiến thức về Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling; đồng thời yêu cầu người học biết triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn. Tại đây, ta áp dụng các nguyên tắc ấy cho **batch workload**.

Sau khi hoàn thành, bạn cần chứng minh được:

1. Job hoàn thành khi đạt `completions`; `parallelism` quyết định số Pod chạy đồng thời theo mục tiêu controller.
2. Job thất bại sẽ retry theo `backoffLimit`, `restartPolicy` và những giới hạn khác; hiểu sự khác biệt giữa **restart container** và **tạo Pod mới**.
3. CronJob tạo Job dựa trên lịch `schedule` và phạm vi cấu hình; Job có vòng đời riêng sau khi được tạo.
4. Ba giá trị `concurrencyPolicy` — `Allow`, `Forbid`, `Replace` — có hành vi khác nhau khi lịch tiếp theo đến mà Job trước còn chạy.
5. Có thể kiểm tra bằng chứng từ `kubectl get`, `describe`, `logs`, Events, trạng thái `status` của Job/CronJob và nhãn liên kết.
6. Biết thiết kế tác vụ **idempotent**, có checkpoint hoặc khóa nghiệp vụ khi retry/chồng nhau, cũng như kiểm tra cách dọn tài nguyên thử nghiệm.

> **Phạm vi an toàn:** Các manifest bên dưới dành cho namespace lab riêng và sử dụng container `busybox` để mô phỏng tác vụ. Không dùng job xóa dữ liệu, gửi email thật hay ghi database production trong bài thực hành. Những phiên bản Kubernetes, image, quyền RBAC và chính sách admission cụ thể cần được xác nhận trên cluster mà bạn sử dụng.

## 2. Khái niệm cốt lõi trước khi chạy lệnh

### 2.1. Job khác Deployment ở đâu?

| Tiêu chí | Deployment | Job | CronJob |
| --- | --- | --- | --- |
| Mục tiêu | Duy trì replica chạy lâu dài | Đạt đủ số lần xử lý thành công | Tạo Job theo thời điểm đã định |
| Kết thúc bình thường của process | Thường làm container được khởi động lại theo chính sách workload | Exit code `0` là thành công | Phụ thuộc Job con được tạo |
| Retry | Container restart/recreate để giữ desired replicas | Job controller điều phối retry của Pod/container thất bại | Kế thừa hành vi retry từ `jobTemplate` |
| Cấu hình quan trọng | `replicas`, rollout strategy, readiness | `completions`, `parallelism`, `backoffLimit`, `activeDeadlineSeconds` | `schedule`, `concurrencyPolicy`, `startingDeadlineSeconds`, `suspend` |
| Quan sát chính | Available replicas, rollout, endpoints | `succeeded`, `failed`, `active`, condition Complete/Failed | `lastScheduleTime`, `status.active`, danh sách Job con |

**Job** không bảo đảm mỗi đơn vị nghiệp vụ được thực hiện đúng một lần. Kubernetes có thể tạo lại Pod sau lỗi node, container thoát thất bại hoặc controller mất trạng thái quan sát; với một số tình huống, nhiều Pod có thể chạy gần nhau trong khoảng chuyển trạng thái. **Ứng dụng phải chịu được việc xử lý lại**.

### 2.2. Các trường Job phải đọc được

| Trường | Ý nghĩa | Ví dụ sử dụng |
| --- | --- | --- |
| `spec.completions` | Số lần Pod cần hoàn thành thành công đối với Job thông thường | `4` |
| `spec.parallelism` | Số Pod mục tiêu có thể hoạt động đồng thời | `2` |
| `spec.template.spec.restartPolicy` | Chỉ `Never` hoặc `OnFailure` cho Pod của Job | `Never` để mỗi lần lỗi tạo Pod khác |
| `spec.backoffLimit` | Ngân sách retry theo cách Job controller tính lần thất bại | `2` |
| `spec.activeDeadlineSeconds` | Giới hạn thời gian hoạt động của Job; khi vượt sẽ thất bại dù còn retry budget | `300` |
| `spec.ttlSecondsAfterFinished` | Thời gian giữ Job sau khi đã Complete/Failed trước khi TTL controller dọn | `3600` |
| `spec.completionMode` | `NonIndexed` hoặc `Indexed` tùy cách nhận diện công việc | `NonIndexed` cho thử nghiệm đơn giản |

Với `parallelism: 2` và `completions: 4`, một Job thông thường có thể chạy hai Pod cùng lúc rồi tạo thêm Pod đến khi đủ bốn lần hoàn thành. **Không mặc định số Pod tạo ra luôn đúng bằng `completions`**, vì retry và lỗi vận hành có thể tăng số Pod.

### 2.3. Sơ đồ quan hệ CronJob – Job – Pod

~~~mermaid
flowchart TD
    CJ["CronJob: lịch và concurrencyPolicy"]
    J1["Job lần lịch 1"]
    J2["Job lần lịch 2"]
    P11["Pod attempt 1"]
    P12["Pod retry / attempt kế tiếp"]
    P21["Pod lần lịch 2"]
    CJ -->|"Lịch kích hoạt"| J1
    CJ -->|"Lịch tiếp theo, tùy policy"| J2
    J1 --> P11
    J1 --> P12
    J2 --> P21
~~~

`CronJob` là bộ điều phối theo lịch; **Job** mới là controller quản lý việc tạo Pod và retry. Do đó `concurrencyPolicy: Forbid` không thay thế `backoffLimit`, và `backoffLimit` không ngăn một CronJob tạo Job mới ở lịch sau.

## 3. Chuẩn bị môi trường và ranh giới lab

Bạn cần một cluster Kubernetes mà tài khoản được cấp quyền **tạo, xem, xóa** Job và CronJob trong một namespace thử nghiệm; có `kubectl` tương thích, và node có thể tải image `busybox:1.36` hoặc image tương đương đã được cluster cho phép.

Trong toàn bộ ví dụ, namespace là `batch-lab`. Hãy dùng namespace mới do bạn quản lý; nếu tên này đã có dữ liệu của nhóm khác, đổi thành tên riêng trong **mọi manifest và lệnh**.

~~~bash
# Kiểm tra cluster và quyền trước khi tạo tài nguyên.
kubectl config current-context
kubectl cluster-info
kubectl version --client
kubectl auth can-i create jobs.batch -n batch-lab
kubectl auth can-i create cronjobs.batch -n batch-lab

# Chỉ tạo namespace khi bạn đã xác minh nó chưa tồn tại
# và được phép tạo namespace trên cluster thử nghiệm.
kubectl create namespace batch-lab

# Kiểm tra namespace rồi kiểm tra quyền thực tế.
kubectl get namespace batch-lab
kubectl auth can-i create jobs.batch -n batch-lab
kubectl auth can-i create cronjobs.batch -n batch-lab
kubectl -n batch-lab get jobs,cronjobs,pods
~~~

Hai lệnh `auth can-i` trước lúc tạo namespace có thể trả `no` vì namespace chưa tồn tại hoặc người dùng chưa được cấp quyền; dùng kết quả **sau** khi namespace đã sẵn sàng mới kết luận. Nếu namespace đã có, **không chạy lại lệnh tạo**; hãy xác minh nó thực sự là namespace lab của mình. Nếu không có quyền tạo namespace, nhờ người quản trị chuẩn bị một namespace lab và cấp Role/RoleBinding giới hạn.

Một số cluster có admission policy, quota, yêu cầu image registry hoặc chính sách `runAsNonRoot`; điều chỉnh Pod theo quy định của môi trường mà không nâng quyền truy cập production chỉ để chạy bài tập.

### Quy tắc quản lý bài thực hành

- Tạo file YAML ở máy làm việc với các tên được hướng dẫn; **không lưu token/Secret** trong file bài tập.
- Mỗi lần tạo Job cần một tên mới hoặc phải xóa Job cũ sau khi xác nhận đó là tài nguyên lab: cập nhật `spec.template` trên Job đã tạo thường bị chặn do trường này bất biến.
- Ghi giờ UTC, context, tên Job/CronJob, trạng thái và lệnh quan sát vào biên bản.
- Không xóa toàn bộ namespace nếu trong đó có tài nguyên ngoài bài tập.

## 4. Lab A — Chạy một Job có nhiều lần hoàn thành

Tạo file `job-success.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: job-success
  namespace: batch-lab
  labels:
    training.example.com/lesson: batch-lab-007
spec:
  completions: 4
  parallelism: 2
  backoffLimit: 2
  template:
    metadata:
      labels:
        training.example.com/lesson: batch-lab-007
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Bắt đầu xử lý trên $(hostname) lúc $(date -u)"
              sleep 8
              echo "Hoàn thành trên $(hostname)"
~~~

Các Pod trong ví dụ mô phỏng cùng một đơn vị công việc; khi xử lý dữ liệu thật, phải phân chia input theo partition/index để bốn lần hoàn thành không vô tình làm cùng một việc. Trường `parallelism` là mục tiêu song song của Job controller, không phải cam kết luôn có đúng hai Pod Running ở mọi thời điểm.

Triển khai và quan sát:

~~~bash
kubectl apply -f job-success.yaml

# Theo dõi Job và danh sách Pod tương ứng.
kubectl -n batch-lab get job job-success -w

# Mở terminal khác:
kubectl -n batch-lab get pods \
  -l batch.kubernetes.io/job-name=job-success -o wide

# Chờ condition Complete; kết quả thành công mới là PASS.
kubectl -n batch-lab wait \
  --for=condition=complete job/job-success --timeout=180s

kubectl -n batch-lab describe job job-success
kubectl -n batch-lab logs job/job-success
~~~

`kubectl logs job/job-success` có thể chỉ hiển thị log của một Pod được chọn. Nếu cần chứng cứ về **cả bốn lần chạy**, liệt kê Pod bằng selector `batch.kubernetes.io/job-name=job-success` rồi đọc log từng Pod hoặc dùng hệ thống logging tập trung; không suy từ một log rằng cả bốn attempt đều được quan sát.

Kết quả kỳ vọng:

- `Job.status.succeeded` đạt `4`; Job có condition `Complete=True`.
- Trong quá trình chạy, có thể thấy tối đa khoảng hai Pod active theo mục tiêu `parallelism`, nhưng trạng thái chuyển rất nhanh.
- Mỗi Pod thành công kết thúc với exit code `0`.
- Bản Job không tự chạy lần thứ năm chỉ vì Pod đã kết thúc thành công.

Nếu Job bị `Pending` do quota/scheduling, `ImagePullBackOff` do image hoặc `Forbidden` do policy, cần sửa điều kiện môi trường thay vì tăng `backoffLimit`.

## 5. Lab B — Phân biệt retry bằng Pod mới và restart cùng Pod

Trong Job có hai kiểu retry thực tế thường được so sánh:

| `restartPolicy` | Khi container thất bại | Điều sẽ thấy |
| --- | --- | --- |
| `Never` | Container kết thúc, Pod được đánh dấu Failed; Job có thể tạo **Pod mới** cho lần retry | Nhiều Pod cùng label `batch.kubernetes.io/job-name`, thường có các Pod Failed |
| `OnFailure` | Kubelet có thể restart container **trong cùng Pod**; Job controller vẫn theo dõi retry/backoff | Một Pod với `RESTARTS` tăng; có thể xem log instance trước bằng `--previous` |

`OnFailure` không bảo đảm mọi lỗi sẽ mãi chỉ diễn ra trong một Pod: nếu Pod bị mất/evict, Job controller vẫn có thể cần tạo Pod thay thế. Phải đọc **Job status** và **Pod/container status** cùng nhau.

### 5.1. Bài thử thất bại liên tục, `restartPolicy: Never`

Tạo `job-fail-never.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: job-fail-never
  namespace: batch-lab
  labels:
    training.example.com/lesson: batch-lab-007
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  activeDeadlineSeconds: 300
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Mô phỏng lỗi tại $(date -u)"
              exit 23
~~~

Thực thi:

~~~bash
kubectl apply -f job-fail-never.yaml
kubectl -n batch-lab get job job-fail-never -w

# Terminal khác, quan sát Pod được tạo qua các lần retry:
kubectl -n batch-lab get pods \
  -l batch.kubernetes.io/job-name=job-fail-never -w
~~~

Chờ controller xử lý hết budget rồi kiểm tra:

~~~bash
kubectl -n batch-lab describe job job-fail-never
kubectl -n batch-lab get job job-fail-never -o yaml
kubectl -n batch-lab get pods \
  -l batch.kubernetes.io/job-name=job-fail-never
~~~

**Kết quả được dự kiến là `Failed`**, không phải `Complete`. Với `backoffLimit: 2`, một Job thông thường sẽ dùng lần chạy đầu và tối đa hai lần retry trước khi dừng, nếu không có chính sách lỗi/giới hạn khác can thiệp. Bộ điều khiển thường chờ tăng dần giữa những lần retry; số Pod và thời điểm nhìn thấy có thể khác khi có race hoặc lỗi node. `activeDeadlineSeconds` cũng có thể kết thúc Job trước khi hết retry budget nếu Job hoạt động quá lâu.

Lệnh `kubectl wait --for=condition=complete` sẽ không thể PASS với Job cố tình thất bại. Cần chụp condition `Failed=True`, `status.failed`, lý do như `BackoffLimitExceeded` và exit code 23 để chứng minh cơ chế retry đã hoạt động.

### 5.2. Bài thử thất bại một lần rồi thành công, `restartPolicy: OnFailure`

Tạo `job-retry-onfailure.yaml`. Container ghi marker vào `emptyDir` lần chạy đầu và thoát mã 1; kubelet restart container trong cùng Pod, marker còn nên lần sau thành công.

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: job-retry-onfailure
  namespace: batch-lab
  labels:
    training.example.com/lesson: batch-lab-007
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 3
  template:
    spec:
      restartPolicy: OnFailure
      volumes:
        - name: attempt-state
          emptyDir: {}
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              if [ ! -f /attempt/failed-once ]; then
                echo "Lần đầu cố ý trả exit 1"
                touch /attempt/failed-once
                exit 1
              fi
              echo "Lần thử lại thành công"
              exit 0
          volumeMounts:
            - name: attempt-state
              mountPath: /attempt
~~~

Thực thi:

~~~bash
kubectl apply -f job-retry-onfailure.yaml

kubectl -n batch-lab wait \
  --for=condition=complete job/job-retry-onfailure --timeout=180s

kubectl -n batch-lab get job job-retry-onfailure
kubectl -n batch-lab get pods \
  -l batch.kubernetes.io/job-name=job-retry-onfailure
~~~

Xác định tên Pod rồi xem hai lần container:

~~~bash
kubectl -n batch-lab describe pod POD_NAME
kubectl -n batch-lab logs POD_NAME
kubectl -n batch-lab logs POD_NAME --previous
~~~

Thay `POD_NAME` bằng tên thực tế. Mong đợi Job hoàn thành với `succeeded: 1`; Pod có `RESTARTS` ít nhất một lần, log `--previous` có dòng “Lần đầu cố ý trả exit 1”, log hiện hành có “Lần thử lại thành công”.

**Giới hạn của bài tập:** `emptyDir` được giữ qua lần restart **container trong cùng Pod**, nhưng biến mất khi Pod bị xóa hoặc thay thế. Marker này chỉ dùng để minh họa `OnFailure`; nó **không** bảo đảm idempotency nghiệp vụ xuyên Pod, xuyên node hay xuyên cluster. Muốn xử lý an toàn cần transaction, checkpoint có độ bền, unique key hoặc cơ chế nhận diện công việc ở hệ thống dữ liệu thật.

## 6. Quan sát đúng trạng thái Job và lịch sử retry

Khi xem `kubectl get jobs`, các trường `COMPLETIONS` hoặc `DURATION` chỉ cho biết một phần diễn biến. Để giải thích kết quả, kết hợp ít nhất bốn nguồn:

~~~bash
kubectl -n batch-lab get jobs -o wide

kubectl -n batch-lab get job job-fail-never \
  -o jsonpath='{.status.active}{" active; "}{.status.succeeded}{" succeeded; "}{.status.failed}{" failed\n"}'

kubectl -n batch-lab describe job job-fail-never

kubectl -n batch-lab get pods \
  -l batch.kubernetes.io/job-name=job-fail-never -o wide

kubectl -n batch-lab get events --sort-by=.lastTimestamp
~~~

Một số field `status` có thể chưa được thiết lập, nên `jsonpath` đôi khi hiển thị trống chứ không phải số 0. Job controller có thể không ghi condition terminal cho đến khi các Pod liên quan đã kết thúc. Khi cần kết luận, đợi trạng thái ổn định rồi kiểm tra cả Job condition và Pod terminal states.

| Dấu hiệu | Cần phân tích |
| --- | --- |
| `status.active` tăng | Pod nào thực sự Running hay Pending? Có đủ tài nguyên? |
| `status.failed` tăng | Exit code, Pod bị evict, node lỗi hay admission/volume lỗi? |
| Job `Failed` với `BackoffLimitExceeded` | App thất bại quá nhiều; tăng retry chỉ đúng nếu lỗi có thể phục hồi và tác vụ idempotent |
| Job `Failed` với `DeadlineExceeded` | `activeDeadlineSeconds` đã hết; các lần retry còn lại không được phép tiếp tục |
| Pod `CrashLoopBackOff` với `OnFailure` | Container bị restart lặp; đọc log `--previous` và `restartCount` |
| Job `Complete` nhưng dữ liệu sai/trùng | Kubernetes xác nhận process thành công, không xác nhận tính đúng đắn nghiệp vụ |
| Pod đã xóa sau khi hoàn tất | TTL controller hoặc cleanup policy đã xóa Job/Pod; cần logging ngoài cluster nếu muốn hậu kiểm |

### `backoffLimit` không phải số lần gọi lại nghiệp vụ

`backoffLimit` giới hạn cơ chế retry mà Kubernetes quản lý, chứ không biết một command đã gọi API, ghi database hoặc upload file bao nhiêu lần. Với lệnh có retry nội bộ (HTTP client retry, Spring Retry, queue redelivery), số lần side effect có thể lớn hơn số lần Pod/Job retry. Cần ghi rõ cả hai tầng retry và giới hạn tổng thời gian.

## 7. Lab C — Tạo CronJob có khả năng chồng lịch

Đến đây ta biết Job retry **bên trong một lần chạy**. Tiếp theo cần tạo CronJob có tác vụ kéo dài hơn chu kỳ lịch để quan sát **nhiều Job theo lịch**.

Giả sử lịch mỗi phút, mỗi Job ngủ 100 giây. Tại phút tiếp theo, Job trước có thể còn active. Đây là điều kiện thuận lợi để thấy khác biệt giữa ba chính sách concurrency.

Tạo `cron-overlap-allow.yaml`:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: cron-overlap-allow
  namespace: batch-lab
  labels:
    training.example.com/lesson: batch-lab-007
spec:
  schedule: "* * * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Allow
  startingDeadlineSeconds: 180
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 3
  jobTemplate:
    spec:
      backoffLimit: 0
      activeDeadlineSeconds: 180
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: task
              image: busybox:1.36
              command: ["/bin/sh", "-c"]
              args:
                - |
                  echo "START $(date -u +'%Y-%m-%dT%H:%M:%SZ')"
                  sleep 100
                  echo "END $(date -u +'%Y-%m-%dT%H:%M:%SZ')"
~~~

Giải thích nhanh:

- `schedule: "* * * * *"` yêu cầu tạo Job theo lịch **mỗi phút**; CronJob controller không phải bộ đếm thời gian chính xác từng giây.
- `timeZone: "Etc/UTC"` làm rõ timezone của lịch. Trường này được hỗ trợ trên các bản Kubernetes hiện đại; nếu cluster cũ không hỗ trợ, phải đối chiếu tài liệu đúng phiên bản và chính sách của cluster.
- `concurrencyPolicy: Allow` cho phép nhiều Job từ **cùng CronJob** cùng tồn tại khi các lần lịch chồng nhau.
- `startingDeadlineSeconds: 180` giới hạn việc chấp nhận một lịch đã bị bỏ lỡ quá lâu; nó **không** giới hạn thời gian chạy của Job. Giới hạn chạy nằm trong `jobTemplate.spec.activeDeadlineSeconds`.
- `backoffLimit: 0` để tác vụ thất bại không tự retry trong bài thử overlap, giúp quan sát tách biệt.
- `successfulJobsHistoryLimit` và `failedJobsHistoryLimit` giới hạn **lịch sử Job** đã hoàn tất/thất bại, không mặc nhiên giới hạn các Job đang active.
- `sleep 100` lớn hơn chu kỳ một phút, tạo khả năng chồng lịch khi cluster chạy đúng lịch.

### 7.1. Chạy chính sách Allow

~~~bash
kubectl apply -f cron-overlap-allow.yaml

kubectl -n batch-lab get cronjob cron-overlap-allow
kubectl -n batch-lab describe cronjob cron-overlap-allow

# Theo dõi trong vài chu kỳ lịch; thoát watch bằng Ctrl+C.
kubectl -n batch-lab get jobs -w
~~~

Ở terminal khác:

~~~bash
kubectl -n batch-lab get cronjob cron-overlap-allow -o yaml
kubectl -n batch-lab get jobs -o wide
kubectl -n batch-lab get pods -o wide
kubectl -n batch-lab get events --sort-by=.lastTimestamp
~~~

Để xác định các Job thuộc đúng CronJob, kiểm tra `metadata.ownerReferences` của Job thay vì suy theo tiền tố tên. Ví dụ:

~~~bash
kubectl -n batch-lab get job JOB_NAME \
  -o jsonpath='{.metadata.ownerReferences[*].name}{"\n"}'

kubectl -n batch-lab logs job/JOB_NAME
~~~

Thay `JOB_NAME` bằng tên Job phát sinh thực tế. Khi tác vụ dài 100 giây và lịch mỗi phút hoạt động, thường sẽ có **ít nhất hai Job của cùng CronJob cùng active** trong một khoảng thời gian. Để chứng minh, chụp hai Job đang active tại **cùng một thời điểm**, cùng ownerReference trỏ về `cron-overlap-allow`; tránh kết luận chỉ từ việc có nhiều Job đã Complete trong danh sách.

> **Không để chạy vô hạn:** CronJob mỗi phút có thể liên tục tạo Job mới. Sau khi đủ bằng chứng, dừng lịch bằng `kubectl -n batch-lab patch cronjob cron-overlap-allow --type=merge -p '{"spec":{"suspend":true}}'` trong shell xử lý JSON quoting đúng cách, hoặc sửa `spec.suspend: true` bằng `kubectl edit cronjob cron-overlap-allow`. Việc suspend **không tự hủy các Job đang chạy**; cần quan sát chúng đến khi kết thúc hoặc dọn chính xác tài nguyên lab.

## 8. Lab D — So sánh Forbid và Replace

Để so sánh công bằng, dùng **một CronJob cho mỗi lượt thử**, giữ nguyên lịch và thời gian tác vụ, thay đúng `metadata.name` và `spec.concurrencyPolicy`. Không cần chạy cả ba CronJob đồng thời; làm vậy dễ nhầm Job nào thuộc policy nào.

| Lượt thử | Tên CronJob | `concurrencyPolicy` | Hành vi mong đợi khi lần trước còn active |
| --- | --- | --- | --- |
| C | `cron-overlap-allow` | `Allow` | Có thể tạo Job mới dù Job trước chưa hoàn thành |
| D1 | `cron-overlap-forbid` | `Forbid` | Bỏ qua lần lịch mới nếu Job từ chính CronJob đó còn active; lịch bị bỏ lỡ có thể được tính vào missed schedules |
| D2 | `cron-overlap-replace` | `Replace` | Yêu cầu thay Job active trước bằng Job mới theo lịch; Job cũ bị yêu cầu xóa và Pod có thể cần thời gian kết thúc |

### 8.1. Thử Forbid

Sao chép nội dung `cron-overlap-allow.yaml` thành `cron-overlap-forbid.yaml`, chỉ đổi:

~~~yaml
metadata:
  name: cron-overlap-forbid
spec:
  schedule: "* * * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
~~~

Đây là **trích đoạn**, không phải manifest đầy đủ; các phần `jobTemplate`, lịch sử và deadline giữ như Lab C. Sau khi đã dừng/dọn CronJob Allow của bài thực hành và quan sát không còn Job active từ lượt trước:

~~~bash
kubectl apply -f cron-overlap-forbid.yaml
kubectl -n batch-lab get cronjob cron-overlap-forbid
kubectl -n batch-lab describe cronjob cron-overlap-forbid

# Theo dõi qua ít nhất 2–3 thời điểm lịch.
kubectl -n batch-lab get jobs -w
~~~

Kỳ vọng:

- Khi một Job do `cron-overlap-forbid` tạo **chưa kết thúc**, CronJob không tạo thêm một Job chạy song song cho lịch kế tiếp.
- Sau khi Job trước hoàn tất, CronJob có thể tạo Job ở lịch tiếp theo. Không mặc định mọi lượt lịch bị bỏ sẽ được chạy bù.
- Các lần lịch bị cản bởi `Forbid` vẫn có thể được tính là **missed schedules**; cách xử lý còn phụ thuộc `startingDeadlineSeconds`, controller và thời gian kiểm tra.

Nếu thấy nhiều Job của cùng CronJob trong `kubectl get jobs`, cần phân biệt **Job đã Complete** với **Job đang active**. `Forbid` không có nghĩa cluster chỉ giữ lại đúng một Job trong lịch sử.

### 8.2. Thử Replace

Tạo `cron-overlap-replace.yaml` bằng cách sao chép manifest Lab C, đổi tên và policy:

~~~yaml
metadata:
  name: cron-overlap-replace
spec:
  schedule: "* * * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Replace
~~~

Vẫn giữ `jobTemplate` với `sleep 100`, `activeDeadlineSeconds: 180` và `backoffLimit: 0`.

~~~bash
kubectl apply -f cron-overlap-replace.yaml

kubectl -n batch-lab get cronjob cron-overlap-replace -o yaml
kubectl -n batch-lab get jobs -w
kubectl -n batch-lab get pods -w
~~~

Khi lịch mới đến trong lúc Job cũ còn chạy, `Replace` sẽ yêu cầu thay Job cũ bằng Job mới. Vì xóa tài nguyên Kubernetes có thể diễn ra **bất đồng bộ**, Pod cũ có thể vẫn trong trạng thái `Terminating` khi Pod mới bắt đầu. Đừng dựa vào `Replace` như một **khóa phân tán tuyệt đối** để ngăn hai process cùng tạo side effect. Nếu tác vụ tạo hóa đơn, ghi database hoặc gửi tiền, cần cơ chế đồng bộ/ngăn trùng ở **hệ thống dữ liệu** bên cạnh chính sách CronJob.

### 8.3. Bảng quan sát bắt buộc

| Quan sát | Allow | Forbid | Replace |
| --- | --- | --- | --- |
| Tại lịch tiếp theo, Job trước còn active | Job mới có thể được tạo | Lịch mới không tạo thêm Job song song của cùng CronJob | Job cũ bị yêu cầu thay/xóa, Job mới được tạo |
| Trạng thái Pod cũ | Tiếp tục chạy đến khi xong/hết deadline | Tiếp tục chạy đến khi xong/hết deadline | Có thể chuyển Terminating và bị dừng |
| Tác động nghiệp vụ | Có thể chồng ghi | Giảm khả năng chạy chồng theo lịch của cùng CronJob | Có thể mất công việc giữa chừng và có thời gian giao nhau khi terminating |
| Lịch bị bỏ | Không do chính sách này ngăn, nhưng vẫn có thể miss vì controller | Có thể miss khi Job trước còn active | Có thể có tác vụ bị cắt trước khi hoàn tất |
| Có đảm bảo exactly-once? | Không | Không | Không |

**Phạm vi của concurrencyPolicy:** nó chỉ áp dụng cho **các Job do cùng một CronJob tạo**. Hai CronJob khác nhau cùng chạy một bảng dữ liệu, hoặc một Job được tạo thủ công từ cùng template, **không** được chính sách này khóa chung.

## 9. Tự chạy Job từ CronJob để debug

Khi cần kiểm tra command, image, RBAC, quota và môi trường trước khi chờ lịch, có thể tạo Job thủ công từ `jobTemplate` của CronJob:

~~~bash
kubectl -n batch-lab create job cron-debug-001 \
  --from=cronjob/cron-overlap-forbid

kubectl -n batch-lab get job cron-debug-001 -o wide
kubectl -n batch-lab get pods \
  -l batch.kubernetes.io/job-name=cron-debug-001
kubectl -n batch-lab logs job/cron-debug-001
~~~

Job tạo bằng `kubectl create job --from=cronjob/...` là một Job **thủ công**, không phải một lần lịch do CronJob controller tự tạo. Vì vậy kết quả này chỉ kiểm tra được job template/khả năng chạy tác vụ; **không** chứng minh `Forbid` hay `Replace` hoạt động với Job thủ công đó. Muốn quan sát concurrency policy phải xem các Job được scheduler của CronJob tạo ra và quan hệ owner thực tế.

Đừng dùng tên Job thủ công trùng với Job hiện có; Job template thường không chỉnh trực tiếp sau khi đã tạo. Nếu cần chạy lại, tạo tên mới hoặc dọn đúng Job lab đã xác minh.

## 10. Thế nào là một CronJob bị lỡ lịch?

Lịch CronJob không phải một hàng đợi tác vụ bảo đảm mọi tick đều chạy đúng một lần. Một lần lịch có thể bị bỏ lỡ vì:

- CronJob controller ngừng hoạt động hoặc không xử lý được lịch trong khoảng thời gian đó.
- `spec.suspend: true` tạm dừng tạo Job.
- Chính sách `Forbid` ngăn chạy lịch mới trong khi Job trước còn active.
- Cluster không đủ tài nguyên, API server lỗi hoặc quyền/policy ngăn tạo Job.
- `startingDeadlineSeconds` được đặt khiến lịch quá cũ không còn hợp lệ để bắt đầu.

**`startingDeadlineSeconds` không phải timeout cho Pod.** Ví dụ, một lịch đáng lẽ chạy lúc 10:00 nhưng controller chỉ xử lý lúc 10:05: nếu giới hạn là 180 giây, lịch đó có thể đã quá hạn. Một khi Job được tạo, giới hạn runtime là `activeDeadlineSeconds` của Job (nếu có).

Một số điều cần biết khi thiết kế production:

- CronJob controller kiểm tra lịch theo chu kỳ; đặt `startingDeadlineSeconds` quá ngắn (đặc biệt nhỏ hơn khoảng chu kỳ reconciliation của controller) có thể làm lịch bị bỏ.
- Có giới hạn số lần missed schedule được controller xem xét; nếu tích lũy quá nhiều lịch bị bỏ, CronJob có thể không tạo Job cho các lịch đó và ghi log/event.
- Khi đổi `suspend` từ `true` sang `false` mà không đặt ràng buộc deadline thích hợp, controller có thể tạo Job cho các lịch bị bỏ còn đủ điều kiện. Không giả định resume chỉ chạy đúng một lần ở thời điểm hiện tại.
- Lịch theo timezone phụ thuộc `spec.timeZone` nếu được hỗ trợ. Chú ý DST ở timezone địa phương; với batch cần mốc ổn định, `Etc/UTC` thường dễ kiểm toán hơn.
- Trong các phiên bản Kubernetes hỗ trợ, Job do CronJob tạo có annotation `batch.kubernetes.io/cronjob-scheduled-timestamp` ghi thời điểm lịch dự kiến; tính khả dụng của annotation tùy phiên bản. Phân biệt **scheduled time**, **creationTimestamp** và thời gian ứng dụng thực sự bắt đầu.

Với tác vụ nghiệp vụ yêu cầu không bỏ lần nào, cần mô hình hóa các mốc dữ liệu cần xử lý (ví dụ `2026-11-29T10:00Z`) trong cơ sở dữ liệu hoặc hàng đợi, cho phép chạy bù theo checkpoint, thay vì coi CronJob schedule là bằng chứng mỗi batch đã hoàn tất.

## 11. Thiết kế retry và tác vụ chồng nhau theo nguyên tắc idempotent

Kubernetes có thể **thử lại Job** và **tạo Job mới theo lịch**, nhưng không thể tự biết thao tác nào đã ghi dữ liệu trước khi container chết. Một Job chạy `INSERT` xong rồi bị timeout trước khi ghi log “Done” có thể được thử lại; kết quả là hai bản ghi nếu không có ràng buộc nghiệp vụ.

### 11.1. Idempotency key và checkpoint

Chọn một định danh ổn định cho từng công việc, ví dụ:

`(job_type, scheduled_time_utc, tenant_id, input_partition)`

Trong database, sử dụng unique key/transaction để bảo đảm công việc chỉ được **commit một lần theo định danh đó**. Mọi lần retry dùng cùng idempotency key; không tạo key mới chỉ vì Pod UID đổi. Nếu tác vụ có nhiều bước dài, lưu checkpoint bền vững để lần retry tiếp tục từ bước hợp lệ.

Pseudocode minh họa:

~~~text
run_batch(batch_key):
    if result_exists_and_complete(batch_key):
        return success

    acquire_transaction_or_lease_for(batch_key)
    try:
        if result_exists_and_complete(batch_key):
            return success

        result = compute_deterministically(batch_key)
        persist_result_and_mark_complete_atomically(batch_key, result)
        return success
    finally:
        release_transaction_or_lease(batch_key)
~~~

Đây là mô hình logic, **không phải script chạy được**. `persist_result_and_mark_complete_atomically` cần được thực hiện bằng cơ chế dữ liệu thực tế hỗ trợ; chỉ dùng một file marker trong container hoặc Redis lock thiếu fencing không bảo đảm an toàn tuyệt đối khi mất network/Pod.

### 11.2. Những điểm cần quyết định

| Tình huống | Cách thiết kế |
| --- | --- |
| Ghi kết quả trùng do Job retry | Unique constraint, idempotency key, upsert/transaction |
| Hai Job theo lịch cùng ghi dữ liệu | `Forbid` giúp giảm overlap trong cùng CronJob; thêm khóa nghiệp vụ hoặc phân vùng dữ liệu |
| Replace cắt Job cũ giữa tác vụ | Checkpoint, transaction rollback, xử lý SIGTERM và khả năng resume |
| Gọi API bên ngoài | API có idempotency key, deduplication/outbox và xử lý timeout không rõ kết quả |
| Chạy batch song song `parallelism > 1` | Mỗi Pod nhận partition/index riêng, không trùng input |
| Job cuối cùng Complete nhưng dữ liệu thiếu | Kiểm tra count/checksum/checkpoint của nghiệp vụ; Kubernetes chỉ xác nhận exit code |
| Tác vụ cần thực hiện chính xác từng mốc lịch | Lưu mốc lịch vào bảng nguồn việc; đối chiếu lịch bị bỏ, chạy bù an toàn |

### 11.3. Graceful termination và tài nguyên

Khi CronJob `Replace` hoặc người vận hành xóa Job, Pod có thể nhận tín hiệu dừng. Ứng dụng cần có handler cho SIGTERM, giới hạn `terminationGracePeriodSeconds` phù hợp, flush dữ liệu và checkpoint trước khi thoát. Không mặc định mọi tiến trình được phép hoàn tất trong thời gian vô hạn; nếu hết grace period, kubelet có thể buộc dừng.

Với Java/Spring Boot batch, cần chú ý kết nối database, transaction timeout, thread pool, HTTP client và trạng thái đồng bộ khi shutdown. Job có thể khai báo requests/limits để scheduler đặt Pod đúng capacity; CPU/memory thiếu có thể biến batch ngắn thành batch kéo dài, làm CronJob dễ chồng lịch hơn.

## 12. Hạn chế thời gian chạy và vòng đời Job

Thực hành batch cần biết khi nào Job được phép chạy, được thử lại và khi nào được dọn:

~~~yaml
spec:
  backoffLimit: 3
  activeDeadlineSeconds: 600
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: Never
      terminationGracePeriodSeconds: 30
~~~

Đây là **trích đoạn các trường của Job**, chưa phải manifest hoàn chỉnh.

- `backoffLimit` kiểm soát retry do Job controller quản lý.
- `activeDeadlineSeconds` giới hạn tổng thời gian Job được phép hoạt động; khi vượt sẽ có thể thất bại kể cả chưa hết retry budget. Field này có hiệu lực trên Job, không chỉ trên một Pod riêng lẻ.
- `ttlSecondsAfterFinished` để TTL controller dọn Job sau khi hoàn thành/thất bại và kéo theo dependent resources theo cơ chế garbage collection. Nếu muốn xem Pod/log để debug, cần chọn TTL đủ dài hoặc thu log ngoài cluster.
- `terminationGracePeriodSeconds` là thời gian Pod có thể dừng sạch khi được yêu cầu kết thúc.

**Đặt TTL không thay thế chính sách giữ log/audit.** Với production, Job/Pod có thể bị dọn nhưng kết quả nghiệp vụ, thời điểm, checksum và run ID vẫn phải được lưu ngoài vòng đời Pod.

### Nếu công việc luôn lỗi thì có nên tăng retry?

Chỉ nên tăng retry khi lỗi có khả năng phục hồi và không làm lặp tác dụng phụ; ví dụ lỗi mạng tạm thời, service upstream ngắn hạn không sẵn sàng hoặc rate limit có backoff. Nếu lỗi do schema sai, image sai, Secret hết hạn hay bug trong logic, retry nhiều lần chỉ lãng phí cluster capacity và tăng lượng request lỗi.

Để chẩn đoán đúng, đọc `exitCode`, termination reason, Events, log, metric và trạng thái dependency. Không điều chỉnh `backoffLimit` chỉ dựa vào việc Job có condition `Failed`.

## 13. Mẫu kiểm tra trạng thái CronJob và Job sau lịch

Sau khi đã chạy từng lượt thử, dùng các lệnh đọc sau để ghi chứng cứ:

~~~bash
kubectl -n batch-lab get cronjobs
kubectl -n batch-lab describe cronjob cron-overlap-forbid

kubectl -n batch-lab get jobs --sort-by=.metadata.creationTimestamp
kubectl -n batch-lab get pods --sort-by=.metadata.creationTimestamp

kubectl -n batch-lab get cronjob cron-overlap-forbid \
  -o jsonpath='{.status.lastScheduleTime}{"\n"}'

kubectl -n batch-lab get jobs -o yaml
kubectl -n batch-lab get events --sort-by=.lastTimestamp
~~~

Trong output `Job.status`, chú ý `active`/`succeeded`/`failed` và condition `Complete`/`Failed`. Trong `CronJob.status`, xem `active` (danh sách object reference), `lastScheduleTime` và `lastSuccessfulTime` nếu có. Không coi `lastScheduleTime` là bằng chứng Job thành công: đó là mốc lịch được ghi, còn thành công nằm trong Job và kết quả ứng dụng.

### Mẫu nhật ký quan sát

| Mốc (UTC) | CronJob và policy | Job con / ownerReference | Pod trạng thái | Kết luận |
| --- | --- | --- | --- | --- |
| Tick 1 | `cron-overlap-allow` / Allow | Job A | Running | Tác vụ đầu đang chạy |
| Tick 2 | `cron-overlap-allow` / Allow | Job A + Job B | Cả hai active | Có overlap |
| Tick 1 | `cron-overlap-forbid` / Forbid | Job C | Running | Đang xử lý |
| Tick 2 | `cron-overlap-forbid` / Forbid | Chỉ Job C còn active | Không tạo Job mới song song | Tick bị chặn bởi Forbid |
| Tick 1 | `cron-overlap-replace` / Replace | Job D | Running | Đang xử lý |
| Tick 2 | `cron-overlap-replace` / Replace | Job D bị yêu cầu xóa, Job E tạo mới | D có thể Terminating | Replace không tương đương khóa exactly-once |

*Bảng chỉ là kết quả mục tiêu cho bài tập; hãy điền timestamp, tên và trạng thái được quan sát thật trên cluster của bạn. Không chép mẫu thành “bằng chứng đã chạy” khi chưa thực hiện.*

## 14. Quy trình thực hành tổng hợp và tiêu chí đánh giá

Để hoàn thành bài một cách có kiểm chứng, thực hiện theo thứ tự sau:

1. **Chuẩn bị:** ghi `kubectl config current-context`, namespace riêng, quyền RBAC, image và trạng thái cluster trước khi chạy.
2. **Job thành công:** áp dụng `job-success.yaml`, quan sát tối đa hai Pod active theo mục tiêu, Job đạt bốn completions và condition Complete.
3. **Retry bằng Pod mới:** áp dụng `job-fail-never.yaml`, xem Job thất bại theo `backoffLimit: 2`, tổng hợp các Pod Failed và exit code.
4. **Retry trong cùng Pod:** áp dụng `job-retry-onfailure.yaml`, ghi `restartCount` và log lần trước; giải thích vì sao `emptyDir` chỉ là marker tạm.
5. **CronJob Allow:** tạo `cron-overlap-allow`, quan sát ít nhất hai Job của cùng CronJob đồng thời active ở một thời điểm, ghi ownerReference và thời điểm.
6. **CronJob Forbid:** dừng và dọn lượt Allow, chạy lượt Forbid, ghi thời điểm lịch đến khi Job trước còn active và không có Job mới của cùng CronJob.
7. **CronJob Replace:** dừng và dọn lượt Forbid, chạy lượt Replace, quan sát Job cũ bị kết thúc và Job mới được tạo; ghi khả năng Pod cũ còn Terminating.
8. **Giải thích rủi ro:** chỉ ra cách idempotency key/checkpoint giúp tránh bản ghi trùng khi retry, overlap hay Replace.
9. **Tổng hợp:** tạo biên bản có bằng chứng lệnh, output, thời gian, cách xác định owner, điều kiện PASS/FAIL và vấn đề chưa rõ.
10. **Dọn lab:** dừng lịch và xóa chính xác các đối tượng do bài tập tạo, kiểm tra namespace còn tài nguyên ngoài phạm vi hay không.

### Rubric đánh giá

| Tiêu chí | Bằng chứng cần có |
| --- | --- |
| Job completions/parallelism | Job Complete, `succeeded=4`, log hoặc danh sách Pod |
| Retry khi `Never` | Job Failed, exit code, Pod retries và `backoffLimit` |
| Retry khi `OnFailure` | Restart count tăng, log `--previous` và Job Complete |
| Allow | Hai Job con từ cùng CronJob active đồng thời |
| Forbid | Không có Job mới song song từ cùng CronJob khi Job cũ active |
| Replace | Job cũ bị yêu cầu xóa khi Job lịch mới xuất hiện |
| Độ tin cậy nghiệp vụ | Mô tả rõ idempotency/checkpoint, giới hạn CronJob policy |
| Vận hành an toàn | Đúng context/namespace, tên tài nguyên, không còn lịch ngoài ý muốn và dọn đúng scope |

**PASS** khi người học chứng minh đủ ba kết quả Job và ba chính sách CronJob, giải thích được retry khác chồng lịch, đồng thời trình bày cách ngăn tác dụng phụ trùng. Nếu cluster không chạy CronJob theo lịch hoặc không đủ quota, ghi **BLOCKED/CHƯA RÕ** kèm nguyên nhân thay vì suy từ YAML.

## 15. Dọn dẹp sau bài thực hành

Với CronJob mỗi phút, **ngừng lịch trước** để tránh tạo thêm Job khi đang dọn. Các lệnh dưới đây chỉ áp dụng khi bạn chắc chắn đang ở đúng namespace lab và đúng tên tài nguyên đã tạo. Xóa CronJob có thể xóa các Job con qua ownerReferences/garbage collection tùy chính sách; **không** mặc định xóa được mọi Job từng tạo thủ công.

~~~bash
kubectl config current-context
kubectl -n batch-lab get cronjobs,jobs,pods

# Dừng các CronJob do lab tạo; "not found" có thể xảy ra nếu chưa làm lượt đó.
kubectl -n batch-lab delete cronjob cron-overlap-allow
kubectl -n batch-lab delete cronjob cron-overlap-forbid
kubectl -n batch-lab delete cronjob cron-overlap-replace

# Xóa các Job được tạo thủ công theo tên xác định.
kubectl -n batch-lab delete job job-success
kubectl -n batch-lab delete job job-fail-never
kubectl -n batch-lab delete job job-retry-onfailure
kubectl -n batch-lab delete job cron-debug-001

# Xem lại những gì còn tồn tại, chờ garbage collection hoàn tất nếu cần.
kubectl -n batch-lab get cronjobs,jobs,pods
kubectl -n batch-lab get events --sort-by=.lastTimestamp
~~~

Khi cần dọn từng lượt trước khi bắt đầu policy tiếp theo, có thể xóa đúng CronJob của lượt trước và chờ các Job/Pod thuộc owner đó kết thúc. Hãy **kiểm chứng ownerReference và label** thay vì xóa mọi Job trong namespace. Không dùng `kubectl delete jobs --all -A` hay xóa cả namespace nếu nơi đó chứa tài nguyên không thuộc bài thực hành.

Nếu được giao namespace hoàn toàn riêng và sau khi đã xác nhận không còn dữ liệu cần giữ, có thể nhờ quản trị viên dọn namespace theo quy trình của tổ chức. Bài thực hành này không yêu cầu xóa namespace.

## 16. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm chứng và xử lý |
| --- | --- | --- |
| Job không tạo Pod | Thiếu quyền, quota, admission policy, cấu hình Job sai | `describe job`, Events, RBAC; kiểm tra namespace |
| Pod `Pending` | Thiếu CPU/RAM, affinity/taint, quota | `describe pod`, scheduler Events |
| Pod `ImagePullBackOff` | Không kéo được image hoặc registry policy | Kiểm tra image, pull secret và network/registry |
| Job thất bại sớm hơn dự kiến | `activeDeadlineSeconds`, podFailurePolicy hoặc lỗi hạ tầng | Xem Job conditions và lý do terminal |
| `OnFailure` thấy nhiều container restarts | Lỗi lặp trong cùng Pod | Log `--previous`, restartCount, `backoffLimit` |
| Không thấy CronJob tạo Job | Chưa tới tick lịch, `suspend=true`, missed schedule, RBAC/controller lỗi | `describe cronjob`, `lastScheduleTime`, Events, timezone |
| `Forbid` vẫn có nhiều Job trong danh sách | Các Job đã hoàn thành được giữ lại hoặc Job đến từ CronJob khác | So condition `active` và `ownerReferences` |
| `Replace` nhưng Job cũ vẫn có Pod | Garbage collection/termination bất đồng bộ | Xem trạng thái Terminating và timeout dừng sạch |
| Lượt thử không thấy overlap | Thời gian job quá ngắn so với lịch, scheduler chậm | Giữ `sleep 100`, quan sát ít nhất hai tick; kiểm tra job thực tế |
| Job Complete nhưng báo cáo bị ghi trùng | Tác vụ thiếu idempotency, dữ liệu được ghi nhiều lần | Ghi batch key, transaction/unique constraint, checkpoint |
| `kubectl logs job/...` thiếu các attempt | Lệnh log chọn một Pod | Xem Pod theo job-name hoặc central logging |
| Không xóa được Job/Pod | Finalizer, policy, tài nguyên còn terminating | Điều tra owner/cleanup; không tự gỡ finalizer tùy tiện |

## 17. Câu hỏi tự đánh giá

1. Với `completions: 4`, `parallelism: 2`, vì sao có thể có hơn bốn Pod nếu ứng dụng lỗi?
2. `restartPolicy: Never` và `OnFailure` làm thay đổi vị trí ghi nhận retry ở Pod/container như thế nào?
3. Với `backoffLimit: 2`, vì sao Job vẫn có thể thất bại trước khi đủ số lần retry?
4. CronJob có `schedule: "* * * * *"`, Job chạy 100 giây. Điều gì xảy ra nếu `concurrencyPolicy` là Allow, Forbid hoặc Replace?
5. Vì sao `Forbid` chỉ giới hạn overlap trong cùng CronJob nhưng không bảo vệ tác vụ được tạo thủ công hoặc từ CronJob khác?
6. `Replace` có bảo đảm hai Pod không bao giờ cùng chạy trong lúc kết thúc/chuyển lịch không? Vì sao?
7. `startingDeadlineSeconds` khác `activeDeadlineSeconds` ở chỗ nào?
8. Khi Job được tạo nhưng database đã nhận lệnh ghi rồi Pod chết, làm sao tránh bản ghi trùng?
9. Vì sao `Job.status.succeeded=1` vẫn chưa chứng minh dữ liệu xuất ra là đúng và đầy đủ?
10. Cần lưu những bằng chứng nào để xác nhận CronJob đã bỏ lỡ lịch hay chỉ đang bị `Forbid` ngăn trong thời gian Job cũ active?

## 18. Tài liệu tham khảo

- [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/): mô hình Job, completions, parallelism, retry và điều kiện hoàn thành.
- [Kubernetes — CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): schedule, concurrencyPolicy, suspend, missed runs và lịch sử Job.
- [Kubernetes — TTL-after-finished](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/): thời điểm Job đã hoàn thành hoặc thất bại được dọn theo TTL.
- [Kubernetes — Job Pod Failure Policy](https://kubernetes.io/docs/concepts/workloads/controllers/job/#pod-failure-policy): lựa chọn cách xử lý mã lỗi/Pod fail khi phiên bản cluster hỗ trợ.
- [Kubernetes — kubectl create job](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_job/): tạo Job thủ công từ template CronJob để kiểm tra.
- [Kubernetes — Resource Management for Pods](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests, limits và tác động tới scheduling/capacity của batch workload.

Các cấu hình thời gian, lịch chạy và số lần retry trong bài là giá trị mô phỏng. Trên cluster thực tế, hãy kiểm tra tài liệu đúng phiên bản Kubernetes, thời gian xử lý tác vụ, yêu cầu dữ liệu, RPO/RTO, workload quotas và khả năng xử lý side effect của ứng dụng trước khi đưa vào vận hành.

**Ghi nhớ:** **Job** kiểm soát việc hoàn thành và retry của một đợt xử lý; **CronJob** điều phối thời điểm sinh Job và quản lý mức chồng lịch của **chính CronJob đó**. Độ tin cậy nghiệp vụ còn phụ thuộc idempotency, checkpoint, giới hạn thời gian, quyền truy cập và bằng chứng phục hồi. Một batch được Kubernetes báo Complete chỉ thật sự thành công khi **kết quả dữ liệu và hệ thống tiêu thụ kết quả** đều được xác nhận.

