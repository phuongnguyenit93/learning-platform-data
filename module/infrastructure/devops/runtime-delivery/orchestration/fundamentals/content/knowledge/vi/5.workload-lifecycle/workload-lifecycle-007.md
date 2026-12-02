# Thiết lập chính sách khởi động lại theo loại workload

Khi một container kết thúc, Kubernetes cần biết có nên khởi chạy lại container đó trong cùng Pod hay không. Quyết định này được biểu đạt bằng `restartPolicy` trong Pod spec. Giá trị phù hợp phụ thuộc vào vòng đời của workload: ứng dụng phục vụ liên tục cần được duy trì, còn tác vụ hữu hạn cần kết thúc khi hoàn thành và được Job controller quản lý số lần thử lại.

Với `Deployment`, `StatefulSet` và `DaemonSet`, chính sách khởi động lại của Pod template phải là `Always`. Với `Job` và `CronJob`, Pod template chỉ được dùng `OnFailure` hoặc `Never`. Hiểu đúng giới hạn này giúp tránh manifest không hợp lệ, vòng lặp khởi động lại ngoài ý muốn và nhầm lẫn giữa việc khởi động lại container với việc tạo Pod thay thế.

## 1. restartPolicy điều khiển điều gì?

`restartPolicy` là chính sách ở cấp Pod, được kubelet áp dụng khi một container trong Pod kết thúc. Nó quyết định kubelet có khởi động lại container trong Pod hiện tại hay không.

| Giá trị | Hành vi khi container kết thúc | Tình huống thường dùng |
| --- | --- | --- |
| `Always` | Khởi động lại container sau mỗi lần kết thúc, kể cả khi exit code là `0` | Ứng dụng chạy liên tục như API, web, database hoặc agent |
| `OnFailure` | Chỉ khởi động lại container khi kết thúc với lỗi (exit code khác `0`) | Tác vụ có thể thử lại trong cùng Pod; thường dùng với Job |
| `Never` | Không khởi động lại container trong Pod hiện tại | Tác vụ hữu hạn cần để Pod kết thúc rõ ràng để Job controller xử lý lần thử tiếp theo |

Nếu không khai báo trong một Pod độc lập, giá trị mặc định của Kubernetes là `Always`. Với workload do controller quản lý, hãy khai báo giá trị được loại tài nguyên đó hỗ trợ.

Chính sách áp dụng cho các container thuộc Pod. Nếu Pod có nhiều container, kubelet xử lý container kết thúc theo chính sách; container khác đang chạy không nhất thiết bị khởi động lại cùng lúc. `restartPolicy` không phải chính sách khởi động lại toàn bộ node hay toàn bộ ứng dụng.

## 2. Phân biệt khởi động lại container và thay thế Pod

Đây là hai hành động khác nhau:

- **Khởi động lại container:** kubelet trên node tiếp tục quản lý cùng Pod và yêu cầu container runtime tạo lại container. Pod giữ nguyên UID; container mới có thể có container ID khác và restart count tăng.
- **Thay thế Pod:** Pod cũ bị xóa hoặc được xác định không còn khả dụng; workload controller tạo Pod mới để đạt trạng thái mong muốn. Pod mới có UID mới và cần được scheduler đặt lên node phù hợp.

```mermaid
flowchart TD
    A[Container kết thúc] --> B{restartPolicy của Pod}
    B -->|Always| C[Kubelet khởi động lại container]
    B -->|OnFailure| D{Exit code khác 0?}
    D -->|Có| C
    D -->|Không| E[Container hoàn tất]
    B -->|Never| E
    C --> F[Container mới trong cùng Pod]
    E --> G[Pod có thể Succeeded hoặc Failed]
    G --> H{Có workload controller quản lý?}
    H -->|Job| I[Job controller đánh giá lần thử tiếp theo]
    H -->|Deployment / StatefulSet / DaemonSet| J[Controller duy trì Pod theo trạng thái mong muốn]
```

Sơ đồ thể hiện nguyên tắc tổng quát. Controller có quy tắc riêng: các workload chạy liên tục yêu cầu `Always`; Job đánh giá kết quả và giới hạn retry theo cấu hình Job.

Ví dụ, khi một container API thoát với mã `1` trong Pod của Deployment, kubelet khởi động lại container đó trong cùng Pod. Khi người vận hành xóa Pod API, ReplicaSet tạo Pod thay thế với UID mới. Thay đổi `restartPolicy` không biến lần khởi động lại container thành thao tác rollout.

## 3. Chính sách theo loại workload

| Loại workload | restartPolicy hợp lệ trong Pod template | Vì sao |
| --- | --- | --- |
| Pod độc lập | `Always`, `OnFailure`, `Never` | Người tạo Pod tự chọn hành vi sau khi container kết thúc |
| `Deployment` | `Always` | Deployment duy trì ứng dụng chạy liên tục thông qua ReplicaSet |
| `StatefulSet` | `Always` | StatefulSet duy trì các Pod có định danh ổn định; ứng dụng phải được giữ hoạt động để thành viên có thể phục vụ hoặc tham gia cụm |
| `DaemonSet` | `Always` | Agent hoặc tiến trình theo node cần tiếp tục chạy trên node mục tiêu |
| `Job` | `OnFailure` hoặc `Never` | Job quản lý công việc hữu hạn và số lần thử lại |
| `CronJob` | `OnFailure` hoặc `Never` trong Job template | Mỗi lịch chạy tạo một Job; chính sách được áp dụng cho Pod của Job đó |

Kubernetes API kiểm tra các ràng buộc này. Đặt `restartPolicy: OnFailure` trong template của Deployment, StatefulSet hoặc DaemonSet sẽ làm manifest không hợp lệ. Với Job và CronJob, `Always` không được chấp nhận vì container có thể chạy lại mãi trong Pod và không báo hoàn tất cho Job.

## 4. Workload chạy liên tục: Deployment, StatefulSet và DaemonSet

Các workload này đại diện cho tiến trình cần được duy trì. Khi container kết thúc, kubelet khởi động lại nó trong cùng Pod theo `Always`, bất kể exit code.

### Deployment

Deployment thường chạy API, web frontend hoặc worker stateless. Nếu tiến trình thoát vì lỗi, kubelet khởi động lại container. ReplicaSet vẫn quản lý số Pod; nó không tạo Pod mới chỉ vì container đã thoát và đang được kubelet khởi động lại.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web-api
  template:
    metadata:
      labels:
        app: web-api
    spec:
      restartPolicy: Always
      containers:
        - name: api
          image: example.com/team/web-api:1.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
```

`restartPolicy: Always` là giá trị bắt buộc đối với Pod template của Deployment và cũng là mặc định. Khi container lỗi liên tục, restart count tăng và kubelet áp dụng khoảng chờ tăng dần. Nếu lỗi nằm trong mã ứng dụng hoặc cấu hình, việc khởi động lại lặp lại không tự sửa được nguyên nhân.

### StatefulSet

StatefulSet dùng cho thành viên cần danh tính và lưu trữ ổn định. `Always` giữ tiến trình của từng Pod được khởi chạy lại khi container kết thúc. Tuy nhiên, việc container được khởi động lại không đồng nghĩa dữ liệu đã nhất quán hoặc thành viên có thể gia nhập cụm thành công. Ứng dụng cần tự xử lý recovery, replay log, replication và bầu leader theo thiết kế dữ liệu.

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: database
spec:
  serviceName: database-headless
  replicas: 3
  selector:
    matchLabels:
      app: database
  template:
    metadata:
      labels:
        app: database
    spec:
      restartPolicy: Always
      containers:
        - name: database
          image: example.com/team/database:1.0
          volumeMounts:
            - name: data
              mountPath: /var/lib/database
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 20Gi
```

Manifest chỉ minh họa quan hệ giữa StatefulSet, restart policy và PVC. Cấu hình thật cần có Service, probe, resource requests/limits, bảo mật và cấu hình database phù hợp. Nếu container liên tục lỗi khi khôi phục dữ liệu, cần xem log và trạng thái replication thay vì chỉ tăng số lần restart.

### DaemonSet

DaemonSet thường chạy agent giám sát, thu thập log hoặc thành phần hỗ trợ node. Agent cần tồn tại trong suốt thời gian node còn thuộc tập mục tiêu; vì vậy Pod template dùng `Always`.

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-agent
spec:
  selector:
    matchLabels:
      app: node-agent
  template:
    metadata:
      labels:
        app: node-agent
    spec:
      restartPolicy: Always
      nodeSelector:
        kubernetes.io/os: linux
      containers:
        - name: agent
          image: example.com/platform/node-agent:1.0
```

Nếu agent thoát thành công với mã `0`, kubelet vẫn khởi động lại container vì DaemonSet được thiết kế cho tiến trình thường trực. Nếu yêu cầu là chạy một tác vụ một lần trên mỗi node rồi kết thúc, hãy chọn Job hoặc thiết kế batch phù hợp thay vì DaemonSet.

## 5. Tác vụ hữu hạn: Job và CronJob

Job quản lý một công việc cần hoàn tất. Kết quả kết thúc của Pod là tín hiệu quan trọng để Job controller xác định công việc thành công hay thất bại và có cần tạo lần thử mới hay không.

Hai chính sách được hỗ trợ cho Pod của Job:

- **`OnFailure`:** kubelet khởi động lại container thất bại trong cùng Pod. Số lần container restart được tính vào cơ chế `backoffLimit` của Job.
- **`Never`:** kubelet không khởi động lại container trong Pod đó. Khi container kết thúc lỗi, Pod trở thành `Failed`; Job controller có thể tạo Pod mới cho lần thử tiếp theo cho đến khi đạt giới hạn.

Khi container kết thúc thành công với exit code `0`, Pod có thể trở thành `Succeeded` và Job ghi nhận tiến trình hoàn tất theo `completions`. Khi công việc thất bại, Job áp dụng `backoffLimit` và cơ chế backoff để giới hạn việc thử lại.

### Ví dụ Job với OnFailure

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: report-generator
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 4
  template:
    spec:
      restartPolicy: OnFailure
      containers:
        - name: report
          image: example.com/team/report-generator:1.0
          args: ["--date", "yesterday"]
```

Nếu chương trình lỗi tạm thời và thoát với mã khác `0`, kubelet thử chạy lại container trong cùng Pod. Job theo dõi số lần thất bại theo chính sách và dừng Job khi vượt giới hạn. Nếu chương trình kết thúc với mã `0`, Pod hoàn tất và Job có thể chuyển sang trạng thái hoàn thành.

### Ví dụ Job với Never

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: data-import
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 3
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: importer
          image: example.com/team/data-importer:1.0
          args: ["--source", "s3://example-bucket/input"]
```

Nếu container thất bại, Pod kết thúc ở trạng thái `Failed`. Job controller tạo Pod khác để thử lại nếu chưa vượt `backoffLimit`. Mỗi lần thử có Pod riêng nên dễ xem log và phân biệt các lần thực thi, nhưng số Pod được tạo có thể tăng theo số lần thất bại.

### CronJob kế thừa chính sách từ Job template

CronJob tạo Job theo lịch. `restartPolicy` nằm trong `jobTemplate.spec.template.spec`, tức là cấu hình cho Pod do mỗi Job tạo ra.

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: nightly-report
spec:
  schedule: "0 2 * * *"
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      backoffLimit: 2
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: example.com/team/report-generator:1.0
```

Trong ví dụ, mỗi lần đến 02:00, CronJob tạo một Job. Nếu Pod của Job thất bại, Job controller xử lý lần thử lại theo `backoffLimit`. `concurrencyPolicy: Forbid` ngăn CronJob tạo Job mới khi Job trước đó vẫn đang chạy. Đây là chính sách điều khiển các Job chồng lấn, không phải chính sách khởi động lại container.

### So sánh OnFailure và Never trong Job

| Khía cạnh | `OnFailure` | `Never` |
| --- | --- | --- |
| Khi container thoát lỗi | Kubelet thử khởi động lại container trong cùng Pod | Container không được khởi động lại trong Pod hiện tại |
| Pod ID/UID giữa các lần thử | Thường giữ nguyên trong lúc kubelet restart container | Pod mới có UID mới cho lần thử tiếp theo |
| Quan sát log | Dùng log hiện tại và `--previous` để xem container trước | Mỗi lần thử là Pod riêng, dễ so sánh log theo Pod |
| `backoffLimit` | Theo dõi cả số lần container restart trong Pod | Theo dõi số Pod thất bại |
| Phù hợp khi | Muốn thử lại trong cùng môi trường Pod | Muốn mỗi lần thử là một Pod độc lập và dễ phân tích |

Lựa chọn phụ thuộc vào yêu cầu vận hành. `OnFailure` có thể giảm số Pod được tạo, nhưng trạng thái filesystem tạm và tiến trình phụ trợ trong Pod có thể còn tồn tại giữa các lần container restart. `Never` tạo ranh giới Pod rõ ràng hơn nhưng có thể làm tăng số Pod và cần dọn dẹp lịch sử Job hợp lý.

## 6. Backoff và giới hạn thử lại

Nếu container lỗi liên tục, khởi động lại ngay lập tức có thể tạo vòng lặp tốn CPU, bộ nhớ, kết nối mạng và log. Kubernetes sử dụng thời gian chờ tăng dần (exponential backoff) để giảm áp lực khi thử lại.

Với container trong Pod, kubelet thường tăng thời gian chờ theo chuỗi như 10 giây, 20 giây, 40 giây và tiếp tục tăng đến mức trần mặc định khoảng 5 phút. Khi container chạy ổn định đủ lâu, bộ đếm backoff có thể được đặt lại. Chi tiết có thể phụ thuộc phiên bản và cấu hình kubelet.

Job có cơ chế backoff riêng ở controller. `backoffLimit` giới hạn số lần thất bại được phép trước khi Job bị đánh dấu thất bại; mặc định của Job là 6 nếu không khai báo. Khoảng chờ giữa các lần tạo Pod mới tăng dần và có mức trần theo cơ chế Job controller. Không nên nhầm backoff container của kubelet với backoff tạo Pod của Job controller.

Các trường liên quan:

| Trường | Tác dụng |
| --- | --- |
| `restartPolicy` | Quyết định kubelet có restart container trong Pod hiện tại hay không |
| `backoffLimit` | Giới hạn số lần thất bại của Job trước khi Job bị đánh dấu thất bại |
| `activeDeadlineSeconds` | Giới hạn tổng thời gian Job được phép chạy; khi hết hạn, Job bị đánh dấu thất bại và Pod đang chạy bị kết thúc |
| `completions` | Số lần hoàn tất thành công mà Job cần đạt |
| `parallelism` | Số Pod của Job có thể chạy đồng thời theo mục tiêu |
| `ttlSecondsAfterFinished` | Cho phép tự dọn Job đã hoàn tất sau khoảng thời gian cấu hình |
| `terminationGracePeriodSeconds` | Thời gian Pod được phép kết thúc có trật tự trước khi tiến trình bị buộc dừng |

Một Job có thể có `backoffLimit` lớn nhưng vẫn bị dừng bởi `activeDeadlineSeconds`. Giới hạn thời gian tổng thể giúp tránh tác vụ treo hoặc thử lại quá lâu.

## 7. Probe ảnh hưởng đến restart như thế nào?

Probe là tín hiệu sức khỏe của container; mỗi loại có mục đích riêng:

- **Readiness probe:** xác định container có sẵn sàng nhận lưu lượng hay không. Khi thất bại, Pod có thể bị loại khỏi endpoint phục vụ tương ứng; container vẫn chạy và probe readiness không trực tiếp khởi động lại container.
- **Liveness probe:** phát hiện container không còn hoạt động đúng. Khi thất bại liên tiếp vượt ngưỡng, kubelet kết thúc container; sau đó `restartPolicy` quyết định việc khởi động lại.
- **Startup probe:** bảo vệ ứng dụng khởi động lâu. Khi startup probe chưa thành công, liveness và readiness probe chưa được thực hiện; nếu startup probe thất bại liên tiếp vượt ngưỡng, kubelet kết thúc container và chính sách restart được áp dụng.

Ví dụ, một API mất kết nối tới database. Nếu readiness probe kiểm tra khả năng xử lý request và thất bại, API có thể bị rút khỏi endpoint trong khi tiến trình vẫn sống. Nếu liveness probe cũng kiểm tra trực tiếp database, mọi Pod có thể bị restart hàng loạt dù nguyên nhân nằm ở database. Điều đó có thể làm sự cố kéo dài hơn.

Chỉ dùng liveness để phát hiện trạng thái tiến trình không thể tự phục hồi. Dùng readiness để quyết định khả năng nhận lưu lượng. Cấu hình timeout, `periodSeconds`, `failureThreshold` và `initialDelaySeconds` phù hợp với thời gian khởi động và độ trễ thực tế.

## 8. Kết thúc có trật tự và restart

Restart container sau khi tiến trình tự thoát khác với việc Pod bị xóa. Khi Pod kết thúc, kubelet thực hiện quy trình graceful termination:

1. Kubernetes đặt thời điểm bắt đầu xóa Pod và gửi yêu cầu kết thúc tới node.
2. `preStop` hook được chạy nếu đã khai báo và còn thời gian trong grace period.
3. Kubelet gửi tín hiệu `SIGTERM` tới tiến trình trong container.
4. Ứng dụng có thời gian hoàn tất request đang xử lý, đóng kết nối và flush dữ liệu.
5. Khi hết `terminationGracePeriodSeconds`, tiến trình chưa dừng có thể bị kết thúc bằng `SIGKILL`.

Sau đó controller có thể tạo Pod thay thế nếu trạng thái mong muốn yêu cầu. `restartPolicy` không quyết định thời gian graceful termination; nó điều khiển việc kubelet restart container khi container kết thúc. `preStop`, `SIGTERM` và grace period giúp ứng dụng dừng an toàn.

Với Job, cần đảm bảo tác vụ xử lý tín hiệu dừng để tránh ghi dữ liệu dở dang. Với StatefulSet, dừng thành viên cần tuân theo quy trình của hệ thống dữ liệu để tránh mất quorum hoặc làm hỏng dữ liệu. Với DaemonSet, agent nên flush log hoặc metric đang đệm trước khi rời node.

## 9. Chẩn đoán theo loại workload

Khi container không chạy ổn định hoặc Job không hoàn tất, cần xem trạng thái Pod, container, sự kiện và cấu hình controller.

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Deployment Pod có restart count tăng liên tục | Lỗi ứng dụng, cấu hình sai, thiếu tài nguyên hoặc liveness probe quá nhạy | `kubectl describe pod`; `kubectl logs <pod> --previous`; kiểm tra probe và OOMKilled |
| StatefulSet Pod liên tục restart | Ứng dụng không phục hồi được dữ liệu, lỗi volume, cấu hình peer hoặc probe sai | Kiểm tra PVC/PV, events, log trước lần restart và trạng thái replication |
| DaemonSet thiếu agent trên một số node | Node không thỏa selector, taint/toleration hoặc tài nguyên không đủ | `kubectl get nodes --show-labels`; `kubectl describe daemonset`; xem Pod events |
| Job tạo nhiều Pod thất bại | Exit code lỗi, `backoffLimit` thấp, image hoặc phụ thuộc không sẵn sàng | `kubectl describe job`; `kubectl get pods -l job-name=<job>`; đọc logs của từng Pod |
| Job có Pod chạy mãi không hoàn tất | Process treo, không kết thúc hoặc thiếu deadline | Kiểm tra `activeDeadlineSeconds`, log, trạng thái container và điều kiện hoàn tất |
| CronJob không tạo Job theo lịch | Lịch sai, suspend, deadline hoặc Job trước đang chạy với `Forbid` | `kubectl describe cronjob`; xem `lastScheduleTime`, events và Job hiện có |
| Pod ở `CrashLoopBackOff` | Container đã thất bại nhiều lần và đang chờ trước lần restart tiếp theo | `kubectl describe pod`; `kubectl logs --previous`; kiểm tra exit code, probe và tài nguyên |

Các lệnh hữu ích:

```bash
# Xem Pod, trạng thái container và restart count
kubectl get pods -A -o wide
kubectl describe pod <pod-name>

# Xem log lần chạy trước của container
kubectl logs <pod-name> -c <container-name> --previous

# Kiểm tra Job và CronJob
kubectl get jobs,cronjobs -A
kubectl describe job <job-name>
kubectl describe cronjob <cronjob-name>

# Kiểm tra workload chạy liên tục
kubectl get deployments,statefulsets,daemonsets -A
kubectl rollout status deployment/<deployment-name>
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

`CrashLoopBackOff` là lý do container đang ở trạng thái chờ trước lần khởi động lại tiếp theo; nó không phải một giá trị của `restartPolicy` và cũng không phải Pod phase. `ImagePullBackOff` lại liên quan đến việc tải image, không phải tiến trình ứng dụng đã chạy rồi thoát.

## 10. Những nhầm lẫn thường gặp

- **`Always` nghĩa là container phải chạy thành công:** không đúng. Kubelet tiếp tục thử khởi động lại, nhưng ứng dụng có thể vẫn lỗi và rơi vào backoff.
- **`OnFailure` là chỉ thử lại một số lần cố định:** không đúng với Pod độc lập. Giới hạn retry của Job được cấu hình bằng `backoffLimit` và các trường liên quan.
- **`Never` nghĩa là Job không thử lại:** không đúng. Kubelet không restart container trong Pod đó, nhưng Job controller có thể tạo Pod mới cho lần thử khác.
- **Deployment có thể đặt `OnFailure` để giảm restart:** không hợp lệ. Deployment, StatefulSet và DaemonSet yêu cầu `Always` trong Pod template.
- **Readiness probe thất bại sẽ restart container:** không đúng. Readiness điều khiển khả năng nhận lưu lượng; liveness hoặc startup probe mới có thể khiến kubelet kết thúc container.
- **Container restart đồng nghĩa Pod được tạo lại:** không đúng. Container restart giữ nguyên Pod UID; thay Pod tạo UID mới.
- **CronJob `concurrencyPolicy` thay thế `restartPolicy`:** không đúng. Một chính sách điều khiển các Job chồng lấn, chính sách còn lại điều khiển container trong Pod của Job.
- **Tăng `backoffLimit` luôn làm Job đáng tin cậy hơn:** không đúng nếu lỗi là vĩnh viễn hoặc tác vụ không idempotent; retry có thể lặp tác dụng phụ và tiêu tốn tài nguyên.

## Tự kiểm tra

**Tình huống 1:** Một API chạy trong Deployment kết thúc với exit code `0`. Vì sao container vẫn được khởi động lại? Pod có được tạo mới không?

**Tình huống 2:** Một Job cần thử lại khi chương trình lỗi. Hãy nêu khác biệt vận hành giữa `OnFailure` và `Never`.

**Tình huống 3:** Một CronJob có `concurrencyPolicy: Forbid` và `restartPolicy: Never`. Hai cấu hình này kiểm soát hai hành vi nào?

**Tình huống 4:** Pod ở `CrashLoopBackOff`, readiness probe thất bại và liveness probe cũng thất bại. Cần xem những thông tin nào để xác định nguyên nhân gốc?

Gợi ý trả lời:

1. Deployment yêu cầu `restartPolicy: Always`, nên kubelet khởi động lại container sau mọi lần kết thúc, kể cả exit code `0`. Pod vẫn là Pod cũ; container mới có ID khác.
2. `OnFailure` khởi động lại container trong cùng Pod và số lần restart được tính vào `backoffLimit`. `Never` để Pod thất bại rồi Job controller tạo Pod mới nếu còn lượt thử.
3. `Forbid` ngăn tạo Job mới khi Job trước vẫn chạy; `Never` ngăn kubelet restart container trong cùng Pod sau khi container kết thúc.
4. Xem `kubectl describe pod`, exit code và reason, `kubectl logs --previous`, restart count, OOMKilled, image, cấu hình probe và trạng thái phụ thuộc bên ngoài. Readiness không restart container; liveness có thể là tác nhân khiến container bị kết thúc.

Khi thiết lập restart policy, hãy xác định workload cần chạy liên tục hay hoàn tất hữu hạn, rồi chọn cách retry phù hợp. `restartPolicy` quyết định hành vi của kubelet trong một Pod; controller của Deployment, StatefulSet, DaemonSet, Job và CronJob quyết định cách duy trì hoặc thử lại workload ở cấp cao hơn.
