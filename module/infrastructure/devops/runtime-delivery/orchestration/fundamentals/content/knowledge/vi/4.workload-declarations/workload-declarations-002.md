# Chọn mô hình cho dịch vụ dài hạn, tác vụ hữu hạn và tác vụ theo lịch

Khi triển khai ứng dụng lên cluster Kubernetes, trước tiên cần xác định **workload phải tồn tại liên tục, chạy đến khi hoàn thành hay được kích hoạt theo lịch**. Câu trả lời quyết định loại tài nguyên nên khai báo và cách hệ thống quản lý vòng đời Pod.

Một API web thường cần chạy liên tục và có thể có nhiều bản sao để nhận lưu lượng. Một tác vụ nhập dữ liệu có thể chạy một lần rồi kết thúc. Một tác vụ tổng hợp báo cáo có thể chạy mỗi đêm. Ba trường hợp này có vòng đời khác nhau, vì vậy Kubernetes cung cấp các mô hình workload khác nhau: Deployment, StatefulSet, DaemonSet, Job và CronJob.

Chọn đúng mô hình giúp cluster hiểu khi nào cần duy trì Pod, khi nào cần tạo Pod thay thế, khi nào một công việc được xem là hoàn tất và cách xử lý những lần chạy bị lỗi hoặc chồng lấn. Bài học này tập trung vào cách lựa chọn và khai báo các mô hình đó trong phạm vi điều phối container.

## 1. Bắt đầu từ vòng đời của chương trình

Trước khi chọn loại tài nguyên, hãy trả lời ba câu hỏi:

1. Chương trình cần luôn sẵn sàng nhận request hoặc cung cấp một chức năng nền hay không?
2. Chương trình có mục tiêu hoàn thành một lượng công việc xác định rồi dừng hay không?
3. Chương trình cần được kích hoạt lặp lại theo thời điểm hoặc chu kỳ hay không?

| Nhu cầu | Đặc điểm vòng đời | Mô hình thường dùng |
| --- | --- | --- |
| Dịch vụ dài hạn, có thể nhân bản | Chạy liên tục; thay Pod khi Pod lỗi; cập nhật phiên bản theo rollout | Deployment |
| Dịch vụ dài hạn có danh tính và lưu trữ ổn định theo từng bản sao | Chạy liên tục; mỗi Pod có định danh ổn định và có thể gắn volume riêng | StatefulSet |
| Tiến trình cần chạy trên mỗi node phù hợp | Tạo một Pod trên từng node thỏa điều kiện | DaemonSet |
| Tác vụ hữu hạn chạy một lần hoặc theo đợt | Tạo Pod để hoàn thành công việc; kết thúc khi đạt mục tiêu | Job |
| Tác vụ hữu hạn được kích hoạt theo lịch | Bộ lập lịch tạo Job theo biểu thức lịch | CronJob |

Điểm quan trọng là phân biệt **vòng đời của workload** với **đường truy cập mạng**. Kubernetes `Service` là tài nguyên mạng cung cấp địa chỉ truy cập ổn định và định tuyến đến các endpoint phù hợp. Nó không phải loại workload dùng để giữ một tiến trình chạy liên tục. Một Deployment có thể được truy cập qua Service; một Job thường không cần Service trừ khi tác vụ cần giao tiếp qua mạng theo một thiết kế cụ thể.

## 2. Cách Kubernetes quản lý một khai báo workload

Kubernetes sử dụng mô hình khai báo. Người vận hành mô tả trạng thái mong muốn trong đối tượng API; controller quan sát trạng thái thực tế và thực hiện hành động để giảm chênh lệch.

Phần lớn workload controller có một Pod template. Template mô tả Pod mà controller cần tạo, gồm container image, command, biến môi trường, volume, cổng, requests/limits, probe và các thiết lập bảo mật. Khi cần thay thế Pod hoặc tạo thêm bản sao, controller dựa trên template này.

Một khai báo thường có các thành phần:

- `apiVersion` và `kind` xác định nhóm API và loại tài nguyên.
- `metadata` đặt tên, namespace và labels cho đối tượng.
- `spec` mô tả trạng thái mong muốn, chính sách và Pod template.
- `status` do các thành phần trong cluster cập nhật để phản ánh trạng thái quan sát được.

Ví dụ, Deployment có `spec.replicas: 3` yêu cầu duy trì ba Pod replica. Controller quản lý ReplicaSet để tạo và duy trì số Pod tương ứng. Nếu một Pod bị xóa, controller có thể tạo Pod thay thế. Pod mới là một thực thể mới; không nên dựa vào filesystem tạm của Pod cũ để giữ dữ liệu.

Labels và selectors liên kết controller với Pod. `spec.selector.matchLabels` phải khớp với labels trong `spec.template.metadata.labels`. Selector cần được thiết kế nhất quán vì controller dùng nó để xác định Pod thuộc workload. Tránh để hai controller độc lập cùng quản lý một tập Pod bằng selector chồng lấn ngoài chủ đích.

```mermaid
flowchart TD
    D[Workload declaration] --> C[Controller]
    C -->|So sánh desired và observed state| R{Đã đạt mục tiêu?}
    R -->|Chưa| A[Tạo, thay thế hoặc điều chỉnh Pod]
    A --> P[Pod chạy theo template]
    P --> C
    R -->|Rồi| W[Tiếp tục quan sát]
    W --> C
```

Controller khác nhau có mục tiêu khác nhau. Deployment duy trì số replica của dịch vụ; Job theo dõi số lần hoàn thành; CronJob tạo Job theo lịch. Vì vậy, không nên dùng cùng một loại tài nguyên cho mọi chương trình chỉ vì chúng đều chạy container.

## 3. Dịch vụ dài hạn: Deployment, StatefulSet và DaemonSet

### 3.1. Deployment cho dịch vụ stateless

Deployment phù hợp với ứng dụng chạy liên tục mà các bản sao có thể thay thế lẫn nhau, chẳng hạn API, frontend, web server hoặc worker nhận thông điệp liên tục. Deployment quản lý ReplicaSet, còn ReplicaSet duy trì số Pod theo yêu cầu.

Các trường thường quan tâm:

- `replicas`: số Pod mong muốn.
- `selector`: xác định Pod thuộc Deployment.
- `template`: cấu hình Pod sẽ được tạo.
- `strategy`: cách thay thế Pod khi cập nhật; chiến lược phổ biến là `RollingUpdate`.
- `minReadySeconds`, `progressDeadlineSeconds`: hỗ trợ theo dõi tiến độ rollout và thời gian sẵn sàng.

Ví dụ Deployment cho một API stateless:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: example/catalog-api:1.4.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: "1"
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
```

Trong ví dụ, selector khớp với label của Pod template. `maxSurge: 1` cho phép tạo thêm tối đa một Pod vượt số replica mong muốn trong rollout; `maxUnavailable: 0` yêu cầu giữ số Pod khả dụng theo điều kiện rollout. Những giá trị này cần được cân nhắc cùng tài nguyên cluster và cách ứng dụng khởi động.

Deployment phù hợp khi các replica không cần định danh cố định và trạng thái cần chia sẻ được lưu ở hệ thống bên ngoài như database, cache hoặc object storage. Nếu mỗi Pod giữ dữ liệu riêng trong filesystem tạm, việc thay Pod hoặc scale có thể làm dữ liệu không đồng nhất hoặc mất dữ liệu.

### 3.2. StatefulSet cho workload cần danh tính ổn định

StatefulSet phù hợp với workload mà mỗi bản sao cần danh tính mạng hoặc lưu trữ ổn định, ví dụ một số hệ thống database, hệ thống lưu trữ phân tán hoặc thành phần cần thứ tự khởi động. Pod thường có tên theo ordinal như `db-0`, `db-1`, `db-2`; tên và danh tính ổn định qua việc Pod được tạo lại.

StatefulSet thường được kết hợp với headless Service để cung cấp DNS ổn định cho từng Pod và `volumeClaimTemplates` để tạo PVC riêng cho mỗi Pod. Ví dụ rút gọn:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
  namespace: finance
spec:
  serviceName: ledger-peer
  replicas: 3
  selector:
    matchLabels:
      app: ledger
  template:
    metadata:
      labels:
        app: ledger
    spec:
      containers:
        - name: ledger
          image: example/ledger:2.1.0
          volumeMounts:
            - name: data
              mountPath: /var/lib/ledger
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: [ReadWriteOnce]
        resources:
          requests:
            storage: 20Gi
        storageClassName: fast-block
```

Đây là ví dụ về cấu trúc khai báo; một StatefulSet thực tế cần thêm cấu hình ứng dụng, probes, tài nguyên, bảo mật và headless Service `ledger-peer`. StatefulSet giúp duy trì danh tính và liên kết volume theo Pod, nhưng không tự động thiết kế replication, quorum, failover, backup hay tính nhất quán của database. Các yêu cầu này cần được giải quyết bằng chính ứng dụng, operator hoặc hệ thống dữ liệu phù hợp.

Chọn StatefulSet khi danh tính ổn định của từng replica có ý nghĩa đối với ứng dụng. Không nên chọn nó chỉ vì ứng dụng ghi dữ liệu; một Deployment stateless kết nối tới database bên ngoài thường đơn giản và phù hợp hơn.

### 3.3. DaemonSet cho tiến trình theo từng node

DaemonSet đảm bảo một Pod chạy trên mỗi node phù hợp với điều kiện lựa chọn. Khi có node mới đáp ứng selector và toleration, controller có thể tạo Pod tương ứng; khi node bị loại khỏi cluster, Pod gắn với node đó cũng được xử lý theo vòng đời node.

DaemonSet thường dùng cho thành phần hạ tầng cần hiện diện trên từng node hoặc một nhóm node:

- Agent thu thập log hoặc metrics.
- Network plugin hoặc thành phần hỗ trợ mạng ở cấp node.
- Agent bảo mật, giám sát hoặc quản lý thiết bị.
- Tiến trình hỗ trợ lưu trữ ở cấp node.

DaemonSet không phải lựa chọn mặc định cho API hoặc worker thông thường. Số Pod của nó phụ thuộc vào số node đủ điều kiện, vì vậy scale DaemonSet khác với tăng `replicas` của Deployment. Khi dùng node selector, affinity hoặc tolerations, cần xác định chính xác nhóm node mà agent phải chạy.

## 4. Tác vụ hữu hạn: Job

Job tạo và quản lý Pod để hoàn thành một công việc hữu hạn. Khi số lần hoàn thành đạt mục tiêu, Job được đánh dấu hoàn tất. Nếu Pod thất bại, Job có thể tạo Pod khác và thử lại theo chính sách được khai báo.

Job phù hợp với:

- Nhập một tập dữ liệu hoặc xử lý một batch.
- Chạy migration có giới hạn và được kiểm soát.
- Tạo báo cáo một lần theo yêu cầu.
- Xử lý một tập công việc có điểm kết thúc rõ ràng.

### 4.1. Các trường điều khiển Job

| Trường | Ý nghĩa |
| --- | --- |
| `completions` | Số lần hoàn thành thành công cần đạt; mặc định thường là một |
| `parallelism` | Số Pod có thể chạy đồng thời; mặc định thường là một |
| `backoffLimit` | Số lần thất bại được phép trước khi Job bị xem là thất bại theo chính sách retry |
| `activeDeadlineSeconds` | Giới hạn thời gian hoạt động tối đa của Job |
| `ttlSecondsAfterFinished` | Thời gian chờ sau khi Job hoàn tất hoặc thất bại trước khi controller dọn đối tượng Job |
| `completionMode` | Cách phân phối phần việc; chế độ Indexed có thể gán chỉ số cho từng completion |

Job Pod thường dùng `restartPolicy: Never` hoặc `OnFailure`; không dùng `Always` cho Pod template của Job. Với `Never`, khi container thất bại, Job controller có thể tạo Pod mới theo chính sách retry. Với `OnFailure`, kubelet có thể khởi động lại container trong cùng Pod. Cách chọn ảnh hưởng đến log, số lần thực thi và cách quan sát lỗi.

Ví dụ Job xử lý một batch:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: import-catalog
  namespace: shop
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 3
  activeDeadlineSeconds: 1800
  ttlSecondsAfterFinished: 86400
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: importer
          image: example/catalog-importer:1.0.0
          args: ["--source", "s3://imports/catalog.csv"]
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

Job trên yêu cầu một lần hoàn thành thành công, cho phép tối đa ba lần thất bại theo backoff, giới hạn thời gian hoạt động và giữ đối tượng Job một ngày sau khi kết thúc để thuận tiện kiểm tra. TTL chỉ dọn đối tượng Job và Pod liên quan theo chính sách; nó không phải cơ chế xóa dữ liệu nghiệp vụ do tác vụ đã ghi vào database hoặc object storage.

### 4.2. Hoàn thành, retry và tính idempotent

Job có thể thử lại sau lỗi. Trong hệ thống phân tán, việc một tiến trình bị ngắt hoặc mất kết nối không luôn cho biết thao tác đã được thực hiện đến đâu. Một tác vụ có thể đã ghi dữ liệu thành công rồi bị lỗi trước khi báo kết quả; lần retry có thể thực hiện lại thao tác.

Vì vậy, tác vụ nên được thiết kế idempotent khi có thể: chạy lại cùng đầu vào không tạo tác dụng phụ trùng lặp. Có thể dùng khóa duy nhất, transaction, bảng theo dõi tiến độ, idempotency key hoặc xử lý theo từng partition có thể tiếp tục. Với tác vụ không thể idempotent, cần có cơ chế kiểm soát và phục hồi rõ ràng.

Khi dùng `completions` lớn hơn một hoặc `parallelism` lớn hơn một, hãy xác định cách chia dữ liệu để các Pod không xử lý trùng phần việc ngoài ý muốn. Nếu mỗi worker xử lý một phần riêng, cần có cơ chế phân phối và xác nhận phần việc. Tăng parallelism cũng làm tăng tải lên database, API bên ngoài và hệ thống lưu trữ.

## 5. Tác vụ theo lịch: CronJob

CronJob tạo Job theo một biểu thức lịch. CronJob phù hợp với công việc cần chạy lặp lại như tổng hợp báo cáo, đồng bộ dữ liệu, dọn dữ liệu hết hạn hoặc tạo bản xuất định kỳ.

Luồng quan hệ là:

```mermaid
flowchart TD
    S[Schedule trong CronJob] --> CJ[CronJob controller]
    CJ -->|Đến thời điểm chạy| J[Job mới]
    J --> P[Pod thực thi tác vụ]
    P -->|Thành công hoặc thất bại| J
    J --> H[Lưu trạng thái và lịch sử Job]
```

CronJob không chạy trực tiếp container. Nó tạo Job; Job mới tạo và theo dõi Pod. Vì vậy, nhiều thiết lập về retry, deadline, completions và parallelism nằm trong `jobTemplate.spec`.

### 5.1. Biểu thức lịch và múi giờ

Trường `schedule` dùng cú pháp cron gồm năm thành phần: phút, giờ, ngày trong tháng, tháng và ngày trong tuần. Ví dụ:

| Biểu thức | Ý nghĩa |
| --- | --- |
| `*/5 * * * *` | Mỗi 5 phút |
| `0 * * * *` | Đầu mỗi giờ |
| `30 2 * * *` | 02:30 mỗi ngày |
| `0 4 * * 1` | 04:00 mỗi thứ Hai |
| `0 0 1 * *` | 00:00 ngày đầu mỗi tháng |

Múi giờ có thể ảnh hưởng đến thời điểm kích hoạt. Nếu phiên bản Kubernetes hỗ trợ trường `spec.timeZone`, hãy khai báo múi giờ IANA phù hợp, chẳng hạn `Asia/Ho_Chi_Minh`, để tránh phụ thuộc vào múi giờ mặc định của controller manager. Trường này được hỗ trợ ở các phiên bản Kubernetes hiện đại; cần xác nhận phiên bản cluster trước khi dùng. Không đặt biến `TZ` hoặc cú pháp `CRON_TZ` trực tiếp trong `schedule` thay cho trường `timeZone`.

### 5.2. Điều khiển các lần chạy

| Trường | Tác dụng |
| --- | --- |
| `concurrencyPolicy: Allow` | Cho phép các Job từ cùng CronJob chạy đồng thời; đây là mặc định |
| `concurrencyPolicy: Forbid` | Bỏ qua lần chạy mới nếu Job trước từ CronJob đó vẫn đang chạy |
| `concurrencyPolicy: Replace` | Yêu cầu thay thế Job đang chạy bằng Job mới khi lịch đến |
| `startingDeadlineSeconds` | Giới hạn khoảng trễ được chấp nhận để bắt đầu một lần chạy bị lỡ |
| `suspend` | Tạm dừng việc tạo Job mới từ lịch; không tự động dừng Job đang chạy |
| `successfulJobsHistoryLimit` | Số Job thành công cũ được giữ lại |
| `failedJobsHistoryLimit` | Số Job thất bại cũ được giữ lại |

`Forbid` hữu ích khi không muốn hai lần tổng hợp cùng ghi vào một tập dữ liệu, nhưng có thể bỏ qua lần lịch mới nếu lần trước chạy quá lâu. `Replace` có thể dừng công việc cũ để bắt đầu công việc mới; chỉ dùng khi tác vụ có thể bị ngắt an toàn. `Allow` phù hợp khi các lần chạy độc lập và hệ thống chịu được tải đồng thời.

Ví dụ CronJob tạo báo cáo mỗi ngày:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-sales-report
  namespace: shop
spec:
  schedule: "30 2 * * *"
  timeZone: "Asia/Ho_Chi_Minh"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 900
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 3600
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: example/sales-report:1.2.0
              args: ["--period", "previous-day"]
```

CronJob là cơ chế lập lịch gần đúng theo chu kỳ quan sát của controller, không phải bộ hẹn giờ thời gian thực. Trong một số tình huống như controller gián đoạn, lịch bị lỡ hoặc quá nhiều lần chạy bị bỏ lỡ, Job có thể được tạo muộn hoặc không được tạo như kỳ vọng. Tùy thời điểm và trạng thái hệ thống, cũng cần thiết kế để tác vụ chịu được việc một lần chạy được kích hoạt lặp. Do đó, không dùng CronJob như bảo đảm thực thi chính xác một lần duy nhất.

Hãy thiết kế tác vụ định kỳ theo khoảng thời gian dữ liệu cần xử lý, ví dụ “xử lý các bản ghi có `created_at` trong ngày hôm trước”, thay vì chỉ dựa vào giả định Job bắt đầu đúng một giây cố định. Lưu mốc tiến độ, dùng khóa duy nhất hoặc upsert để chạy lại an toàn. Cần phân biệt lịch kích hoạt với khoảng dữ liệu mà tác vụ xử lý.

## 6. Chọn mô hình theo tình huống thực tế

| Tình huống | Lựa chọn thường phù hợp | Lý do và điểm cần lưu ý |
| --- | --- | --- |
| API phục vụ request liên tục, các replica giống nhau | Deployment | Dễ scale và rollout; trạng thái nghiệp vụ nên lưu ở dịch vụ dữ liệu phù hợp |
| Frontend web hoặc dịch vụ stateless | Deployment | Các Pod có thể thay thế lẫn nhau và được Service phân phối lưu lượng |
| Database cần định danh Pod và volume theo từng replica | StatefulSet hoặc dịch vụ database chuyên dụng | Có danh tính ổn định; vẫn cần replication, backup và failover riêng |
| Agent cần đọc log trên từng node | DaemonSet | Tự duy trì Pod trên mỗi node phù hợp |
| Chạy migration một lần có điểm kết thúc | Job | Theo dõi thành công/thất bại, retry và deadline |
| Xử lý batch lớn chia thành nhiều phần | Job với completions/parallelism phù hợp | Cần chia việc, chống trùng và giới hạn tải hệ thống phụ thuộc |
| Tạo báo cáo lúc 02:30 mỗi ngày | CronJob | Lịch tạo Job; cần xác định múi giờ, concurrency và xử lý dữ liệu lặp |
| Dọn dữ liệu hết hạn mỗi tuần | CronJob | Tác vụ định kỳ; cần giới hạn phạm vi xóa và hỗ trợ chạy lại an toàn |
| Worker nhận message liên tục từ queue | Deployment | Tiến trình sống lâu; scale theo tải và kiểm soát xử lý message lặp |
| Một Pod debug tạm thời | Pod trực tiếp hoặc công cụ tương tác phù hợp | Không dùng Pod đơn lẻ như cơ chế duy trì dịch vụ production |

Một câu hỏi hữu ích là: “Nếu Pod bị xóa ngay sau khi chạy, hệ thống có cần tạo Pod thay thế ngay không?” Nếu có, có thể cần Deployment, StatefulSet hoặc DaemonSet. Nếu không, vì công việc đã hoàn tất, Job thường phù hợp hơn. Nếu công việc cần bắt đầu lại vào các thời điểm xác định, CronJob quản lý lịch và tạo Job.

## 7. Những cấu hình dùng chung cần xem xét

Dù chọn loại workload nào, Pod template vẫn cần được thiết kế để chạy ổn định và có thể vận hành.

### 7.1. Image và cấu hình

Chọn image có phiên bản rõ ràng, ưu tiên digest khi cần tái lập chính xác. Đưa cấu hình môi trường vào ConfigMap, dữ liệu nhạy cảm vào Secret hoặc hệ thống quản lý bí mật phù hợp. Tránh đóng gói mật khẩu production trực tiếp vào image hoặc manifest được lưu công khai.

### 7.2. Tài nguyên và scheduling

Khai báo CPU/memory requests để scheduler ước lượng tài nguyên cần thiết và limits để giới hạn mức sử dụng theo chính sách. Job chạy song song có thể tạo tải tăng đột biến; Deployment scale theo request cũng có thể làm database quá tải. Cần tính tổng tài nguyên theo số Pod dự kiến và giới hạn của node.

Node selector, node affinity, taints và tolerations có thể giới hạn nơi workload được chạy. DaemonSet thường dùng các điều kiện này để chạy trên đúng nhóm node; Job hoặc Deployment có thể dùng chúng khi cần phần cứng hoặc vùng lưu trữ cụ thể.

### 7.3. Probe và thời gian dừng

Readiness probe quyết định Pod có nên nhận lưu lượng hay không. Liveness probe giúp phát hiện tiến trình bị kẹt cần khởi động lại. Startup probe hỗ trợ ứng dụng khởi động lâu. Với Job, tiêu chí thành công của chương trình và exit code thường quan trọng hơn readiness; probe không thay thế logic báo hoàn tất.

Ứng dụng dài hạn nên xử lý tín hiệu dừng để ngừng nhận request mới, hoàn tất công việc đang xử lý và đóng kết nối. `terminationGracePeriodSeconds` đặt khoảng thời gian chờ trước khi tiến trình bị buộc dừng. Tác vụ hữu hạn cũng cần xử lý tín hiệu để không để lại dữ liệu dở dang khi bị deadline hoặc bị thay thế.

### 7.4. Quyền và danh tính

Chỉ cấp quyền cần thiết cho container và ServiceAccount. Tránh chạy với quyền root nếu không cần; cân nhắc `securityContext`, filesystem chỉ đọc, capabilities và quyền truy cập volume. Tác vụ Job/CronJob thường có quyền ghi hoặc xóa dữ liệu rộng hơn API thông thường, vì vậy cần giới hạn namespace, Secret và quyền truy cập database theo mục tiêu tác vụ.

### 7.5. Log, metrics và dấu vết thực thi

Ghi log ra standard output/error để hệ thống thu thập. Với Job, log cần chứa mã lần chạy, phạm vi dữ liệu xử lý, số lượng bản ghi thành công/thất bại và checkpoint; không ghi token hoặc dữ liệu nhạy cảm. Với CronJob, nên lưu dấu thời điểm và khoảng dữ liệu được xử lý để điều tra lần chạy bị lỡ hoặc lặp. Metrics nên giúp nhận biết thời gian chạy, tỷ lệ lỗi, số lần retry, backlog và mức tiêu thụ tài nguyên.

## 8. Các lỗi chọn mô hình thường gặp

**Dùng Job cho một API cần chạy liên tục.** Job xem công việc hoàn tất là trạng thái thành công. Nếu tiến trình API thoát với mã 0 sau khi khởi động, Job có thể kết thúc thay vì tiếp tục phục vụ request. Dùng Deployment cho tiến trình dài hạn.

**Dùng Deployment cho một batch cần hoàn tất đúng số phần việc.** Deployment sẽ cố duy trì số Pod chạy liên tục; nó không theo dõi `completions` như Job. Dùng Job để biểu diễn mục tiêu hoàn thành.

**Dùng CronJob cho một worker cần nhận message liên tục.** CronJob chỉ tạo Job theo lịch, không phải tiến trình giám sát queue liên tục. Dùng Deployment cho worker chạy dài hạn.

**Cho phép CronJob chồng lấn mà không thiết kế dữ liệu.** Hai lần chạy có thể cùng đọc và ghi một tập dữ liệu. Chọn `concurrencyPolicy` phù hợp và thiết kế idempotent, checkpoint hoặc khóa ở lớp dữ liệu khi cần.

**Giả định Job chỉ thực hiện một lần duy nhất.** Retry, gián đoạn và hành vi của hệ thống phân tán có thể dẫn đến xử lý lặp. Không dựa vào số lần tạo Pod để bảo đảm một giao dịch nghiệp vụ chỉ xảy ra một lần.

**Dùng StatefulSet với kỳ vọng tự có database HA.** StatefulSet cung cấp định danh và volume theo Pod, nhưng không thay thế thuật toán đồng bộ dữ liệu và failover của database.

**Dùng DaemonSet cho mọi ứng dụng.** DaemonSet gắn số Pod với số node phù hợp. Nó không phải lựa chọn tốt để scale API theo lưu lượng.

## 9. Quan sát và chẩn đoán workload

Khi workload không hoạt động như mong đợi, trước hết xác định loại tài nguyên và mục tiêu của nó.

```bash
# Xem workload và Pod trong namespace
kubectl get deployments,statefulsets,daemonsets,jobs,cronjobs -n <namespace>
kubectl get pods -n <namespace> -o wide

# Kiểm tra khai báo và sự kiện
kubectl describe deployment <name> -n <namespace>
kubectl describe job <name> -n <namespace>
kubectl describe cronjob <name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp

# Xem log Pod của tác vụ
kubectl logs job/<job-name> -n <namespace>
```

Một số hướng kiểm tra theo loại workload:

- Deployment: desired replicas, available replicas, selector, rollout status, image pull, readiness và resource pressure.
- StatefulSet: ordinal, PVC gắn với từng Pod, trạng thái volume, thứ tự tạo/xóa và điều kiện sẵn sàng của ứng dụng.
- DaemonSet: số node đủ điều kiện, node selector, taints/tolerations và số Pod hiện hành trên từng node.
- Job: completions, succeeded/failed, backoff, deadline, exit code và log của từng Pod thử chạy.
- CronJob: biểu thức schedule, time zone, lần chạy gần nhất, Job đang hoạt động, concurrency policy, suspend và lịch sử Job.

Khi Job thất bại, đừng chỉ tăng `backoffLimit`. Hãy xác định lỗi do image, cấu hình, quyền, tài nguyên, kết nối, đầu vào hay lỗi nghiệp vụ. Retry nhiều lần với cùng đầu vào sai có thể lặp lại tác động phụ hoặc làm hệ thống phụ thuộc quá tải.

## 10. Bài thực hành lựa chọn và khai báo

### Bài 1: Phân loại vòng đời

Với từng yêu cầu sau, chọn Deployment, StatefulSet, DaemonSet, Job hay CronJob và giải thích lý do:

1. API đọc danh mục sản phẩm, cần ba replica và rollout khi có image mới.
2. Agent thu thập log cần chạy trên mỗi worker node.
3. Chương trình nhập một file CSV, kết thúc khi xử lý xong.
4. Chương trình tạo báo cáo doanh thu lúc 02:30 mỗi ngày.
5. Cụm database cần tên Pod ổn định và PVC riêng cho từng replica.

### Bài 2: Chọn chính sách cho tác vụ định kỳ

Một CronJob tổng hợp dữ liệu mất khoảng 40 phút, lịch chạy mỗi giờ. Hãy xác định:

- Có cho phép hai Job chạy đồng thời không?
- Nếu lần trước chưa hoàn tất, lần mới nên được bỏ qua, chờ hay thay thế?
- Tác vụ có thể chạy lại an toàn trên cùng khoảng dữ liệu không?
- Cần lưu checkpoint nào để tiếp tục sau lỗi?
- Cần đặt `activeDeadlineSeconds`, `startingDeadlineSeconds` và lịch sử Job ra sao?

Không có một cấu hình đúng cho mọi hệ thống. Câu trả lời phụ thuộc vào yêu cầu dữ liệu, thời gian hoàn thành và khả năng chịu tải của các dịch vụ phụ thuộc.

### Bài 3: Đọc một khai báo

Với manifest Deployment ở phần 3.1, hãy xác định selector, Pod labels, số replica, cổng container, requests/limits và readiness probe. Sau đó thay image bằng phiên bản mới và giải thích điều gì có thể xảy ra trong quá trình RollingUpdate.

### Bài 4: Thiết kế retry an toàn

Một Job đọc danh sách hóa đơn và gửi thông báo cho khách hàng. Pod bị dừng sau khi gửi thông báo nhưng trước khi ghi nhận tiến độ. Hãy đề xuất cách tránh gửi trùng khi Job retry, ví dụ khóa duy nhất theo hóa đơn, trạng thái outbox hoặc idempotency key ở dịch vụ gửi thông báo.

## 11. Checklist trước khi triển khai

- [ ] Đã xác định chương trình là dịch vụ dài hạn, tác vụ hữu hạn hay tác vụ theo lịch.
- [ ] Đã chọn đúng Deployment, StatefulSet, DaemonSet, Job hoặc CronJob.
- [ ] Selector khớp với Pod template labels và không xung đột với controller khác.
- [ ] Image, cấu hình, Secret, quyền và tài nguyên được khai báo phù hợp.
- [ ] Đã xác định dữ liệu nào cần lưu bền vững và cách xử lý khi Pod được thay thế.
- [ ] Với Job, đã xác định completions, parallelism, backoff và deadline.
- [ ] Với CronJob, đã xác định lịch, múi giờ, concurrency policy và cách xử lý lần chạy bị lỡ.
- [ ] Tác vụ có thể retry được thiết kế idempotent hoặc có cơ chế chống thực hiện trùng.
- [ ] Probe, graceful shutdown, log và metrics phù hợp với vòng đời chương trình.
- [ ] Đã thử nghiệm tình huống lỗi và xác định cách kiểm tra, dọn dẹp hoặc khôi phục.

Người học nắm vững chủ đề khi có thể nhìn vào yêu cầu nghiệp vụ và xác định được chương trình cần chạy liên tục, hoàn thành một lần hay chạy lặp theo lịch; giải thích được controller nào quản lý Pod; và chỉ ra cách retry, scale, rollout hoặc xử lý lần chạy trùng mà không làm sai lệch dữ liệu. Đây là cơ sở để khai báo workload một cách có chủ đích trong cluster Kubernetes.
