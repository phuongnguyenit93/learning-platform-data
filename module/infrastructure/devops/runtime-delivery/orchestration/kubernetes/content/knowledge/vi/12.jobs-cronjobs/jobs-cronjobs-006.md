# Xóa Job hoàn tất bằng TTL và quản lý dữ liệu đầu ra

Giả sử ứng dụng thương mại điện tử chạy một **Job** mỗi đêm để xuất báo cáo đơn hàng. Job chạy thành công, ghi ra vài dòng log và tạo file báo cáo. Sau nhiều tháng, hàng nghìn Job và Pod đã hoàn tất vẫn xuất hiện trong Kubernetes API; đội vận hành muốn tự động dọn chúng. Một kỹ sư thêm `ttlSecondsAfterFinished: 3600` vào manifest, nhưng hôm sau phát hiện không còn lấy được log và file báo cáo qua Pod cũ. TTL đã hoạt động đúng hay hệ thống đánh mất dữ liệu?

**TTL của Job là chính sách dọn tài nguyên Kubernetes sau khi Job kết thúc, không phải chính sách lưu giữ dữ liệu đầu ra.** Một thiết kế đúng phải phân biệt **tài nguyên thực thi** (Job, Pod), **log vận hành**, **kết quả nghiệp vụ** và **bằng chứng hoàn thành**. Những thứ này cần vòng đời khác nhau.

Bài học thuộc chương **Job và CronJob**, tiếp nối kiến thức về Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và giám sát workload. Trọng tâm là vận hành tác vụ hữu hạn theo **trạng thái mong muốn**, đồng thời dọn tài nguyên có kiểm soát mà không vô tình xóa kết quả cần lưu hoặc làm mất khả năng chẩn đoán.

Sau bài học, bạn có thể:

- Giải thích cách `spec.ttlSecondsAfterFinished` hoạt động với Job **Complete** và **Failed**.
- Xác định tài nguyên nào được dọn khi Job bị xóa và vì sao log trên Pod không phải kho lưu trữ dài hạn.
- Phân biệt TTL Job với `successfulJobsHistoryLimit` và `failedJobsHistoryLimit` của CronJob.
- Thiết kế cách lưu file, báo cáo, kết quả giao dịch và audit trail độc lập với vòng đời Pod/Job.
- Thực hành triển khai Job có TTL, lấy log trước khi xóa, quan sát Job/Pod biến mất và xử lý các trường hợp chưa bị xóa.
- Đánh giá tác động của retry, chạy lặp, lỗi giữa chừng, RBAC, PVC và chính sách bảo mật đối với dữ liệu đầu ra.

## 1. Job, Pod và đầu ra của một tác vụ là ba khái niệm khác nhau

Một **Job** diễn tả công việc hữu hạn cần chạy đến khi đủ số lần hoàn thành thành công, thường là một tác vụ batch như xuất báo cáo, đồng bộ dữ liệu hoặc migration. Job controller tạo và giám sát các Pod thực thi. Khi tác vụ kết thúc, trạng thái Job được cập nhật; Kubernetes không mặc định xóa mọi Job đã hoàn thành ngay lập tức.

Một **CronJob** lại diễn tả lịch tạo Job. Ví dụ lịch `0 2 * * *` tạo một Job vào thời điểm phù hợp mỗi ngày theo múi giờ được cấu hình. CronJob không trực tiếp chạy container; nó tạo **Job**, rồi Job tạo **Pod**.

~~~mermaid
flowchart TD
    CR["CronJob<br/>Lịch chạy"] -->|Đến lịch| J["Job<br/>Công việc hữu hạn"]
    J --> P["Pod thực thi<br/>Container chạy chương trình"]
    P --> L["stdout/stderr<br/>Log của container"]
    P --> F["File tạm trên filesystem Pod"]
    P --> E["Kết quả bền vững<br/>PVC, object storage, database..."]
    J --> T["TTL-after-finished controller"]
    T -->|Hết TTL| X["Xóa Job và dọn Pod phụ thuộc"]
    X -.->|"Không phải cơ chế lưu đầu ra"| E
~~~

Trong sơ đồ, đường từ Pod tới kho kết quả bền vững **chỉ tồn tại nếu chương trình thực sự ghi dữ liệu ra đó**. Kubernetes không tự sao chép file trong container lên object storage hoặc PVC.

### 1.1. Một tác vụ thành công có thể để lại những gì?

| Loại | Ví dụ | Nơi dữ liệu thường tồn tại | Cần bảo vệ bằng cách nào? |
| --- | --- | --- | --- |
| **Trạng thái điều khiển** | Job `Complete`, số lần thành công/thất bại, Pod ownerReferences | Kubernetes API/etcd | Theo dõi metrics, event và audit nếu cần giữ lâu |
| **Log thực thi** | Dòng stdout/stderr, stack trace, thời gian xử lý | Hệ thống log trên node và/hoặc nền tảng log tập trung | Thu thập log tập trung, retention có kiểm soát |
| **File tạm** | `/tmp/report.csv`, `emptyDir`, scratch data | Filesystem container hoặc volume tạm của Pod | Không coi là dữ liệu bền vững; xuất file trước khi Pod biến mất |
| **Kết quả nghiệp vụ** | Báo cáo CSV, dữ liệu đã đồng bộ, bản ghi import | Object storage, database, PVC khi phù hợp | Commit/validate, lưu giữ, sao lưu, phân quyền, kiểm thử restore |
| **Bằng chứng/audit** | Job ID, loại dữ liệu, phiên bản, checksum, thời điểm hoàn thành | Database quản trị hoặc hệ thống audit riêng | Metadata có cấu trúc, truy vết, chống sửa đổi theo nhu cầu |

Một Job `Complete` **chỉ chứng minh các điều kiện hoàn thành mà controller nhận thấy đã được đáp ứng**. Nếu script xử lý dữ liệu lỗi nhưng vẫn thoát với exit code `0`, Kubernetes có thể coi Job thành công dù báo cáo rỗng hoặc upload thiếu. Ngược lại, chương trình có thể upload thành công rồi crash trước khi ghi nhận hoàn tất, khiến lần retry tạo kết quả trùng lặp.

## 2. Vòng đời Job: Active, Complete, Failed

Một Job có thể có Pod đang chạy, đã hoàn thành hoặc thất bại. Controller dùng trạng thái Pod, các điều kiện Job và thông số như `completions`, `parallelism`, `backoffLimit`, `activeDeadlineSeconds` để quản lý tiến độ.

Ví dụ với một Job thông thường:

~~~text
Job được tạo
    |
    v
Job Active → Pod Pending/Running
    |
    +-- Container thoát 0 ------------------> thành công
    |                                         |
    |                                         v
    |                                    Job Complete
    |
    +-- Container thoát lỗi → retry nếu còn được phép
                                              |
                                              v
                                         Job Failed

Job có điều kiện kết thúc (Complete hoặc Failed)
    |
    +-- Không có TTL: thường còn trong API tới khi bị xóa bằng cách khác
    |
    +-- Có TTL: bắt đầu tính thời gian tới lúc đủ điều kiện dọn
~~~

### 2.1. Không nhầm Job Failed với Pod Failed

Một Pod chạy tác vụ có thể thất bại trong khi Job **vẫn đang thử lại**. Lúc đó Job chưa nhất thiết có điều kiện cuối cùng `Failed`. `ttlSecondsAfterFinished` **không đếm từ lần Pod đầu tiên thất bại**; nó liên quan đến thời điểm Job đạt trạng thái kết thúc.

Một số trường cần biết:

| Trường | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| `spec.completions` | Job | Số lần hoàn thành thành công mong muốn trong mô hình Job tương ứng |
| `spec.parallelism` | Job | Số Pod tối đa Job cố gắng chạy song song trong điều kiện thông thường |
| `spec.backoffLimit` | Job | Giới hạn thử lại trước khi Job bị coi là thất bại theo quy tắc controller |
| `spec.activeDeadlineSeconds` | Job | Giới hạn thời gian Job được hoạt động; khác với thời gian lưu giữ sau khi kết thúc |
| `spec.ttlSecondsAfterFinished` | Job | Số giây lưu Job **sau khi có điều kiện kết thúc** trước khi đủ điều kiện dọn |
| `status.conditions` | Job status | Các điều kiện như `Complete`, `Failed` cùng thời điểm/thông điệp |

Đặc biệt, `activeDeadlineSeconds: 300` và `ttlSecondsAfterFinished: 3600` có **đồng hồ khác nhau**. Trường thứ nhất giới hạn thời gian làm việc; trường thứ hai mới quy định thời điểm Job đã kết thúc đủ điều kiện dọn.

### 2.2. Hoàn thành không đồng nghĩa dữ liệu đã an toàn

Điều kiện `Complete` thường xuất hiện sau khi controller xác định số Pod thành công cần thiết đã đạt yêu cầu. Kubernetes không kiểm tra:

- Báo cáo có đủ dòng và đúng checksum không.
- File đã được tải tới kho lưu trữ ngoài cluster chưa.
- Giao dịch business đã commit và có thể truy vấn lại chưa.
- Dữ liệu được mã hóa, có backup hay tuân thủ thời hạn retention chưa.
- Bên nhận đã đọc/ký xác nhận báo cáo chưa.

Những kiểm tra này phải nằm trong logic ứng dụng, quy trình xuất bản kết quả và giám sát. **Không dựa vào số `Succeeded=1` của Job làm bằng chứng duy nhất cho thành công nghiệp vụ.**

## 3. TTL-after-finished hoạt động thế nào?

Kubernetes có **TTL-after-finished controller**, theo dõi các Job đã kết thúc và có trường `spec.ttlSecondsAfterFinished`. Trường này là số giây **không âm**, được tính từ thời điểm Job có trạng thái hoàn tất `Complete` hoặc `Failed`.

Ví dụ:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: report-once
spec:
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: report
          image: busybox:1.36
          command: ["/bin/sh", "-c", "echo report-finished"]
~~~

Với manifest này, sau khi Job đạt trạng thái kết thúc, **khoảng một giờ sau** nó đủ điều kiện bị controller xóa. Việc xóa **không bắt buộc diễn ra đúng đến từng giây** vì controller phải reconcile, API còn chịu tải và có thể có finalizer hoặc sự cố mạng/control plane.

### 3.1. Dòng thời gian một Job thành công

Giả sử `ttlSecondsAfterFinished: 600`:

~~~text
10:00  Job được tạo
10:01  Pod bắt đầu chạy
10:04  Container hoàn tất và Job chuyển Complete
10:04  Bắt đầu đếm TTL 600 giây
10:14  Job đủ điều kiện xóa
10:14+ Controller xử lý xóa Job và garbage collection Pod phụ thuộc
~~~

Nếu lúc 10:10 bạn hỏi “vì sao Pod Completed vẫn còn?”, câu trả lời là **TTL chưa hết**. Nếu tới 10:14:01 Job vẫn còn, không nên lập tức coi controller lỗi: việc dọn có thể có độ trễ.

**TTL áp dụng cho cả Job `Complete` và `Failed`.** Đây là chi tiết quan trọng: Job thất bại cũng có thể bị dọn nhanh, khiến log và bằng chứng điều tra biến mất nếu không được thu thập trước.

### 3.2. Những trường hợp cấu hình thường gặp

| Cấu hình | Hành vi |
| --- | --- |
| Không có `ttlSecondsAfterFinished` | TTL controller không tự xóa Job theo chính sách này; Job vẫn có thể bị xóa bởi CronJob history, người dùng hoặc controller khác |
| `ttlSecondsAfterFinished: 0` | Job đủ điều kiện xóa **ngay sau khi kết thúc**; rất khó kiểm tra log bằng tay |
| `ttlSecondsAfterFinished: 600` | Job đủ điều kiện dọn sau 10 phút kể từ khi hoàn tất/thất bại |
| `ttlSecondsAfterFinished: 86400` | Job đủ điều kiện dọn sau 24 giờ |
| TTL được thêm vào Job **đã kết thúc** | Thời hạn được đánh giá từ thời điểm Job đã kết thúc; nếu đã quá hạn, Job có thể bị dọn rất sớm |
| TTL được điều chỉnh khi Job đã kết thúc | Có thể thay đổi thời điểm đủ điều kiện xóa, nhưng không thể cứu Job mà controller đã bắt đầu xóa |

**Không nhầm TTL với hạn dùng một Pod đang chạy.** Một Job có `ttlSecondsAfterFinished: 30` nhưng chạy 2 giờ thì TTL **không buộc Job dừng sau 30 giây**; Job chỉ bắt đầu tính thời gian sau khi kết thúc.

### 3.3. Tại sao phải cẩn thận khi thêm TTL vào Job cũ?

Nếu một Job đã `Complete` từ hôm qua và bạn mới cập nhật `ttlSecondsAfterFinished: 300`, tổng thời gian từ lúc hoàn tất đã vượt 300 giây. Job có thể **đủ điều kiện bị dọn ngay** sau cập nhật, thay vì được giữ thêm năm phút.

Khi áp chính sách đồng loạt, cần:

1. Kiểm kê các Job hoàn tất/thất bại còn cần phục vụ audit hoặc điều tra.
2. Thu thập log và kết quả trước.
3. Xác định retention phù hợp và chủ sở hữu dữ liệu.
4. Áp TTL có kiểm soát, quan sát garbage collection.
5. Không dựa vào thay đổi TTL như một cách “khóa lưu trữ” sau khi đã phát lệnh xóa.

## 4. TTL thực sự xóa những gì?

Khi TTL controller quyết định dọn một Job, nó thực hiện xóa đối tượng **Job**. Các **Pod phụ thuộc** được tạo bởi Job thông thường có ownerReference trỏ tới Job, nên cơ chế Kubernetes garbage collection sẽ dọn chúng theo quá trình xóa phù hợp.

~~~mermaid
flowchart TD
    A["Job Complete / Failed"] --> B["Hết ttlSecondsAfterFinished"]
    B --> C["TTL controller yêu cầu xóa Job"]
    C --> D["Garbage collector dọn Pod phụ thuộc"]
    D --> E["Không còn lấy Pod logs qua API như trước"]
    C -.->|"Không tự xóa theo quan hệ mặc định"| F["Object storage / Database / PVC độc lập"]
    C -.->|"Không tự lưu"| G["Log tập trung / Báo cáo / Audit"]
~~~

### 4.1. Phạm vi dọn mặc định

| Thành phần | Khi xóa Job bằng TTL | Cần lưu ý |
| --- | --- | --- |
| Job object | Bị xóa khi controller xử lý, theo quy trình xóa API | Condition/status trong API không còn để truy vấn thông thường |
| Pod do Job sở hữu | Thông thường được garbage collector xóa theo ownerReferences | Có độ trễ và có thể bị finalizer/quy tắc xóa ảnh hưởng |
| Log của Pod trong Kubernetes | Không còn truy cập đáng tin cậy qua `kubectl logs` khi Pod bị xóa | Hệ thống log riêng có retention độc lập nếu đã thu thập |
| File trong writable layer của container | Không phải nơi lưu bền vững sau khi container/Pod bị dọn | Không dùng cho báo cáo cần giữ |
| `emptyDir` | Dữ liệu gắn với vòng đời Pod và bị mất khi Pod bị loại | Container restart cùng Pod khác với Pod bị xóa |
| PVC độc lập | **Không bị TTL Job tự xóa chỉ vì từng được Pod mount** | Có thể bị xóa bởi thao tác/policy khác; kiểm tra ownership và reclaim policy |
| Object storage / database ngoài Pod | Không bị TTL Job tự động xóa | Retention, lifecycle, backup và quyền do hệ thống riêng quản lý |
| ConfigMap/Secret độc lập | Không mặc định bị dọn theo Job chỉ vì Job đã đọc chúng | Các tài nguyên có ownerReference thực tế có thể bị garbage collection theo chủ sở hữu |

**Quan trọng:** đây là mô hình cho các tài nguyên độc lập và Pod do Job sở hữu trong cấu hình bình thường. Nếu ai đó gắn ownerReference từ một tài nguyên khác tới Job hoặc có controller/operator dọn riêng, tài nguyên đó có thể có vòng đời khác. Phải đọc metadata/ownerReferences và policy thực tế, không suy từ việc “Job đã sử dụng tài nguyên” rằng TTL chắc chắn giữ hoặc xóa nó.

### 4.2. Dọn Job không phải là dọn dữ liệu nghiệp vụ

Ví dụ Job tạo báo cáo:

~~~text
Job report-2026-11-29
  ├── Pod tính toán
  │    ├── stdout: "rows=1425"
  │    └── /tmp/report.csv
  └── Có thể xuất:
       s3://example-bucket/reports/2026-11-29/report.csv
       hoặc PVC: /reports/2026-11-29/report.csv
       hoặc Database: report_exports(id, path, checksum, status)
~~~

Các địa chỉ là **ví dụ minh họa**, không phải kho lưu trữ có thật. Nếu chương trình chỉ ghi `/tmp/report.csv` thì khi Pod bị dọn, báo cáo có nguy cơ mất. Nếu chương trình upload file và xác nhận thành công trước khi thoát `0`, TTL có thể dọn Job mà không ảnh hưởng bản báo cáo đã xuất ra ngoài.

Điều ngược lại cũng quan trọng: xóa Job **không tự xóa báo cáo cũ trên object storage**, nên phải có retention/lifecycle riêng nếu muốn tự động dọn kết quả sau một thời gian.

## 5. Viết Job có TTL đúng vị trí trong YAML

Trường TTL thuộc `Job.spec`, **không** nằm ở `Pod.spec` hoặc `Job.spec.template.spec`.

Một Job có thể chạy hoàn chỉnh với image BusyBox:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: export-demo
  labels:
    app: export-demo
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 2
  ttlSecondsAfterFinished: 900
  template:
    metadata:
      labels:
        app: export-demo
    spec:
      restartPolicy: Never
      containers:
        - name: exporter
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "export-start $(date -u)"
              sleep 3
              echo "export-success rows=42"
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
~~~

Ý nghĩa:

- `completions: 1`: cần một lần hoàn thành thành công.
- `parallelism: 1`: số Pod thực thi song song mục tiêu là một trong trường hợp thông thường, **không phải cơ chế exactly-once tuyệt đối** dưới mọi loại lỗi/phục hồi.
- `backoffLimit: 2`: giới hạn retry theo cách controller theo dõi.
- `ttlSecondsAfterFinished: 900`: Job đủ điều kiện bị dọn 15 phút sau khi kết thúc.
- `restartPolicy: Never`: Pod Job được phép dùng `Never` hoặc `OnFailure`; với `Never`, các lần retry thường tạo Pod mới dễ quan sát hơn.
- `resources`: yêu cầu và giới hạn tài nguyên giúp scheduler/quản trị tài nguyên; cần điều chỉnh theo tải thật.

Kiểm chứng trước khi apply:

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE auth can-i create jobs
kubectl -n TEN_NAMESPACE apply --dry-run=client -f export-demo.yaml
~~~

Trong các lệnh trên, `TEN_NAMESPACE` là namespace thử nghiệm thực tế và `export-demo.yaml` là tên file bạn đã lưu. Dry-run client giúp phát hiện một số lỗi định dạng, nhưng không thay thế admission và kiểm tra quyền trên API server.

### 5.1. TTL có phải công cụ ngăn Job chạy quá lâu?

Không. Để giới hạn thời gian chạy, xem `activeDeadlineSeconds`:

~~~yaml
spec:
  activeDeadlineSeconds: 1200
  ttlSecondsAfterFinished: 900
~~~

Nếu Job hoạt động quá 1200 giây, Job controller có thể kết thúc các Pod còn chạy và đánh dấu Job thất bại theo điều kiện deadline. **Sau đó** TTL 900 giây mới tính cho việc dọn Job đã kết thúc. Lỗi do deadline là tín hiệu vận hành quan trọng; cần lưu log trước khi TTL xóa chứng cứ.

## 6. CronJob: TTL và history limits là hai cơ chế khác nhau

CronJob điều khiển **thời điểm tạo Job**, trong khi Job điều khiển công việc cần hoàn thành. Có hai nhóm cấu hình dễ bị nhầm:

1. `CronJob.spec.successfulJobsHistoryLimit` và `failedJobsHistoryLimit`: giới hạn **số lượng Job cũ** theo kết quả được CronJob giữ.
2. `CronJob.spec.jobTemplate.spec.ttlSecondsAfterFinished`: áp TTL cho **mỗi Job được tạo từ template**.

Ví dụ CronJob:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: nightly-report
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      ttlSecondsAfterFinished: 86400
      backoffLimit: 2
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: reporter
              image: busybox:1.36
              command: ["/bin/sh", "-c"]
              args:
                - |
                  echo "scheduled-report $(date -u)"
                  echo "example-output-only"
~~~

Đây là ví dụ lịch chạy **02:00 UTC mỗi ngày**, không phải 02:00 giờ Việt Nam. `timeZone` được hỗ trợ trên các phiên bản Kubernetes phù hợp; nếu cluster cũ từ chối trường này, cần kiểm tra khả năng hỗ trợ và quy tắc lịch của cluster. Trong thực tế nên chọn múi giờ rõ ràng và kiểm tra tác động của daylight saving time đối với khu vực áp dụng.

### 6.1. Phân biệt trên một bảng

| Cơ chế | Đo bằng gì? | Được cấu hình tại đâu? | Ví dụ |
| --- | --- | --- | --- |
| Job TTL | Số giây từ khi Job kết thúc | `Job.spec.ttlSecondsAfterFinished` | Job Complete được 24 giờ thì đủ điều kiện xóa |
| CronJob success history | Số Job thành công cũ được giữ | `CronJob.spec.successfulJobsHistoryLimit` | Chỉ giữ lịch sử ba Job thành công gần đây theo controller |
| CronJob failure history | Số Job thất bại cũ được giữ | `CronJob.spec.failedJobsHistoryLimit` | Giữ hai Job thất bại gần đây |
| `activeDeadlineSeconds` | Giới hạn thời gian thực thi Job | `Job.spec.activeDeadlineSeconds` | Job vượt 20 phút có thể bị kết thúc |
| `concurrencyPolicy` | Quan hệ giữa các Job do cùng CronJob tạo | `CronJob.spec.concurrencyPolicy` | `Forbid` tránh bắt đầu lịch mới khi Job trước còn chạy |
| `startingDeadlineSeconds` | Giới hạn chậm trễ cho lần chạy theo lịch | `CronJob.spec.startingDeadlineSeconds` | Bỏ lịch chạy bị lỡ quá hạn cho phép |

**History limit tính theo số lượng, TTL tính theo thời gian.** Khi cấu hình cả hai, Job có thể bị xóa bởi cơ chế nào đến trước. Ví dụ, Job đã hoàn tất 30 phút nhưng có nhiều lượt CronJob mới, history controller có thể xóa nó trước TTL 24 giờ.

### 6.2. Mặc định của history limits

Trong cấu hình CronJob Kubernetes thông thường, nếu không đặt:

- `successfulJobsHistoryLimit` mặc định là **3**.
- `failedJobsHistoryLimit` mặc định là **1**.

Đặt giá trị `0` cho phép CronJob dọn các Job thuộc nhóm lịch sử tương ứng thay vì giữ bản đã hoàn tất. Đây không phải cơ chế “lưu log dài hạn”; lịch sử Jobs bị dọn đồng nghĩa khó đọc Pod/log cũ qua Kubernetes.

**CronJob history limits không phải cam kết chính xác rằng mọi thời điểm luôn có đúng N Job**: controller hoạt động bất đồng bộ, có Job đang chạy, có quyền/Finalizer và có sự kiện điều khiển khác. Nó cũng không thay thế lưu trữ kết quả nghiệp vụ.

### 6.3. Forbid không bảo đảm tác vụ chỉ chạy đúng một lần

`concurrencyPolicy: Forbid` yêu cầu CronJob không tạo lịch chạy mới nếu còn Job trước thuộc CronJob đang hoạt động. Nhưng các tình huống lịch bị bỏ lỡ, controller chạy lại, kết nối lỗi, người vận hành tự tạo Job hoặc Job retry có thể khiến bài toán idempotency vẫn còn.

Một CronJob có thể tạo Job nhiều hơn hoặc ít hơn so với lịch kỳ vọng trong các điều kiện đặc biệt. Thiết kế ứng dụng phải chịu được **chạy trễ, chạy lại hoặc trùng công việc**. Với tác vụ thanh toán/ghi dữ liệu, không dùng `Forbid` như sự đảm bảo exactly-once ở cấp nghiệp vụ.

## 7. Log của Job: quan sát ngắn hạn khác lưu trữ dài hạn

Các dòng `stdout`/`stderr` của container là đầu ra vận hành tiện để xem bằng `kubectl logs` khi Pod còn tồn tại và kubelet/runtime vẫn giữ log.

Ví dụ:

~~~bash
kubectl -n TEN_NAMESPACE get jobs
kubectl -n TEN_NAMESPACE get pods -l job-name=export-demo
kubectl -n TEN_NAMESPACE logs job/export-demo
kubectl -n TEN_NAMESPACE describe job export-demo
~~~

Ở một Job chạy nhiều Pod do `parallelism`, `completions` hoặc retry, `kubectl logs job/TEN_JOB` có thể không đại diện cho log của **mọi Pod**. Phải xác định Pod cụ thể và thu thập log tương ứng:

~~~bash
kubectl -n TEN_NAMESPACE get pods --show-labels
kubectl -n TEN_NAMESPACE logs POD_NAME -c CONTAINER_NAME
~~~

Các selector/label từ Job có thể thay đổi theo phiên bản và cách controller tạo Pod; nên kiểm tra `kubectl describe job`/`get pods --show-labels` thay vì giả định mọi cluster chỉ dùng nhãn `job-name`.

### 7.1. Vì sao không dựa vào kubectl logs cho audit?

`kubectl logs` thường truy cập log container thông qua kubelet/runtime và Kubernetes API. Khả năng đọc phụ thuộc **Pod còn tồn tại**, quyền truy cập và chính sách lưu log của node/runtime. Pod bị xóa, node thay thế, log bị rotate hoặc cluster được rebuild có thể khiến dữ liệu không còn truy cập được.

Nếu yêu cầu giữ log 30 ngày/90 ngày hoặc truy vết lỗi production:

- Thu thập `stdout`/`stderr` qua agent hoặc nền tảng logging tập trung khi Pod đang chạy.
- Gắn nhãn/metadata như namespace, Job name, Pod UID, execution ID, version và thời điểm.
- Quy định retention, kiểm soát truy cập, mã hóa và cơ chế tìm kiếm.
- Dùng metric/alert về số Job Complete/Failed và thời gian thực thi để không phải “đào lại” một Job đã bị xóa.

TTL dọn đối tượng Kubernetes không tự xóa log đã gửi sang hệ thống log tập trung, nhưng log retention của hệ thống đó phải được thiết kế riêng.

### 7.2. Thu log thủ công trước khi TTL hết

Trong môi trường thử nghiệm hoặc khi được cho phép xuất log:

~~~bash
# Bash/POSIX shell: lưu log vào file trên máy gọi kubectl
kubectl -n TEN_NAMESPACE logs job/export-demo > export-demo.log
~~~

Lệnh redirect `>` ghi file **trên máy chạy terminal**, không lưu vào PVC trong cluster. File log có thể chứa dữ liệu nhạy cảm; cần kiểm tra phân quyền và không commit vào repository.

Nếu Job có nhiều Pod, cần trích log từng Pod hoặc dùng hệ thống log tập trung để không bỏ sót những Pod retry. Đối với CronJob, nên gắn execution ID/ngày dữ liệu và kết quả vào từng dòng để phân biệt các lần chạy.

## 8. Lưu dữ liệu đầu ra ở đâu sau khi Job bị dọn?

Lựa chọn phụ thuộc **dung lượng, độ bền, số người đọc, bảo mật và khả năng truy xuất**.

| Đích | Khi phù hợp | Ưu điểm | Giới hạn/rủi ro |
| --- | --- | --- | --- |
| `stdout/stderr` | Thông tin debug, đếm số bản ghi, lỗi thực thi | Dễ tích hợp logging | Không nên chứa file lớn/bí mật; cần log collector và retention |
| Writable layer / `emptyDir` | File tạm, staging dữ liệu, cache | Nhanh, không cần provision storage riêng | Dữ liệu mất khi Pod bị loại; không bảo đảm tồn tại sau TTL |
| **PVC/PV** | File cần giữ và truy cập lại trong cùng cluster hoặc hệ thống storage hỗ trợ | Tách vòng đời dữ liệu khỏi Pod nếu quản trị đúng | Access mode, attach/node topology, backup, chi phí, reclaim policy |
| **Object storage** | Báo cáo, ảnh, artifact, archive, file lớn | Thường có lifecycle/versioning, URL/key, tích hợp lưu trữ | Phải xác thực upload, quản lý quyền và tính nhất quán nghiệp vụ |
| **Database** | Kết quả có cấu trúc, trạng thái giao dịch, checkpoint, execution metadata | Query và transaction phù hợp | Phải thiết kế schema, khóa idempotency, retention và backup |
| **Message queue/stream** | Bàn giao sự kiện cho hệ thống khác | Tách người xử lý khỏi nơi nhận, retry | Ack, ordering, duplicate và TTL của broker cần xử lý riêng |

**Quy tắc chọn:** file tạm có thể đặt trong `emptyDir`; dữ liệu cần sống lâu hơn Pod phải được xuất ra một hệ thống có vòng đời độc lập. Sau đó phải kiểm chứng lưu trữ, độ toàn vẹn và khả năng đọc lại.

### 8.1. Dùng PVC: cùng namespace và có quyền phù hợp

Một Job có thể mount PVC đã tồn tại:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: write-report-to-pvc
spec:
  ttlSecondsAfterFinished: 300
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: writer
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              set -eu
              printf 'id,total\n1,100\n2,200\n' > /reports/report.csv.tmp
              mv /reports/report.csv.tmp /reports/report.csv
              echo "report saved to PVC"
          volumeMounts:
            - name: reports
              mountPath: /reports
      volumes:
        - name: reports
          persistentVolumeClaim:
            claimName: report-data
~~~

Đây là ví dụ **Job đầy đủ về cấu trúc**, nhưng đòi hỏi PVC `report-data` đã có trong **cùng namespace** và được bind/mount thành công. PVC không tự được tạo chỉ vì `claimName` xuất hiện. Với một Job khác mount cùng PVC sau khi Job đầu bị xóa, file có thể còn nếu backend/PVC vẫn tồn tại và access mode/topology hỗ trợ.

Đặc biệt:

- `ReadWriteOnce` không phải khóa file; nhiều tiến trình cùng ghi có thể va chạm nếu cùng mount hợp lệ.
- PVC `Bound` không chứng minh backend có backup hoặc chịu lỗi mất zone.
- Không giả định xóa Job có thể dọn PVC; cũng không giả định xóa PVC là vô hại. Reclaim policy `Delete` có thể kéo theo xóa volume.
- Nếu nhiều Job dùng chung đường dẫn `report.csv`, lần chạy mới có thể ghi đè dữ liệu cũ. Nên dùng tên theo execution/date hoặc cơ chế versioning và publish nguyên tử phù hợp.

### 8.2. Dùng object storage: mẫu lưu kết quả an toàn hơn

Với báo cáo dài hạn, có thể thiết kế theo các bước sau:

~~~text
Job nhận execution_id và logical_date
    |
    v
Tạo báo cáo vào file tạm
    |
    v
Validate schema, số dòng, checksum
    |
    v
Upload lên object storage bằng quyền tối thiểu
    |
    v
Xác nhận upload thành công, lưu key + checksum + metadata
    |
    v
Đánh dấu nghiệp vụ COMPLETED, thoát 0
    |
    v
Kubernetes Job Complete → TTL dọn Job/Pod
~~~

Ví dụ tên object:

~~~text
reports/orders/date=2026-11-29/execution=run-123/report.csv
reports/orders/date=2026-11-29/execution=run-123/manifest.json
~~~

Các đường dẫn trên chỉ mang tính minh họa. Không đưa access key vào image hoặc manifest Git. Dùng Secret management, workload identity/ServiceAccount và RBAC/quyền object-storage theo nguyên tắc tối thiểu. Chỉ ghi `Complete` ở cấp nghiệp vụ sau khi output đã được kiểm tra; không xem log “upload started” là bằng chứng upload hoàn tất.

### 8.3. Cập nhật dữ liệu phải chịu được retry

Job có thể tạo lại Pod, CronJob có thể tạo Job vào lịch mới và người vận hành có thể chạy lại thủ công. Vì vậy cần thiết kế **idempotency**:

- Định nghĩa khóa tác vụ theo **business operation / logical date / input version** thay vì chỉ tên Pod.
- Ghi file tạm với execution ID, validate, rồi công bố key/record kết quả cuối theo quy tắc kiểm soát cạnh tranh.
- Dùng transaction, upsert có ràng buộc khóa duy nhất hoặc compare-and-swap ở hệ thống dữ liệu khi phù hợp.
- Lưu trạng thái `STARTED`, `COMMITTED`, `FAILED` cùng số bản ghi, checksum và nguyên nhân.
- Nếu có retry sau upload thành công nhưng trước lúc cập nhật metadata, lần chạy sau phải nhận diện bản đã tồn tại để tránh nhân đôi dữ liệu hoặc gửi thông báo hai lần.

**`completions: 1`, `parallelism: 1` và `concurrencyPolicy: Forbid` không thay thế thiết kế idempotent.** Chúng điều khiển Pod/Job ở cấp Kubernetes, không cung cấp exactly-once transaction qua database, object storage và hệ thống thông báo.

## 9. Bài lab 1: Job hoàn tất và được dọn bằng TTL

Lab này cố ý tạo output trên **stdout và file tạm**, sau đó quan sát TTL dọn Job/Pod để thấy vì sao cần thu log/kết quả trước. Chỉ thực hiện trên **cluster thử nghiệm** và namespace do bạn sở hữu.

### 9.1. Điều kiện trước khi chạy

- Có quyền tạo/xóa Namespace, Job và đọc Job/Pod/log trong namespace lab.
- Cluster có thể tải `busybox:1.36` hoặc image mirror đã được cho phép.
- Không chạy bài này trên namespace production hoặc namespace chứa batch quan trọng.
- Không chứa dữ liệu bí mật trong câu lệnh/log ví dụ.

~~~bash
kubectl config current-context
kubectl get nodes
kubectl get namespace job-ttl-lab
~~~

Lệnh cuối có thể báo `NotFound` khi namespace chưa có. Nếu đã tồn tại và không thuộc về bạn, **không dùng lại hoặc xóa**. Chọn tên lab khác theo quy trình của đội.

~~~bash
kubectl create namespace job-ttl-lab
kubectl auth can-i create jobs -n job-ttl-lab
kubectl auth can-i get pods -n job-ttl-lab
kubectl auth can-i get pods/log -n job-ttl-lab
kubectl auth can-i delete jobs -n job-ttl-lab
~~~

### 9.2. Manifest Job có TTL

Tạo file `ttl-report.yaml` trên máy có `kubectl`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: ttl-report
  labels:
    app: ttl-report
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 1
  ttlSecondsAfterFinished: 180
  template:
    metadata:
      labels:
        app: ttl-report
    spec:
      restartPolicy: Never
      containers:
        - name: reporter
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              set -eu
              echo "START $(date -u)"
              printf 'order_id,total\nA001,120\nA002,200\n' > /tmp/report.csv
              echo "ROWS=2"
              echo "REPORT_PATH=/tmp/report.csv"
              cat /tmp/report.csv
              echo "SUCCESS $(date -u)"
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
~~~

Lệnh `set -eu` khiến script dừng khi một câu lệnh thất bại hoặc dùng biến chưa được khai báo (theo shell BusyBox), giúp giảm trường hợp script lỗi nhưng vẫn thoát `0`. File `/tmp/report.csv` chỉ tồn tại trong filesystem của container; không có PVC hay object storage nào được cấu hình trong lab này.

### 9.3. Triển khai và quan sát

~~~bash
kubectl -n job-ttl-lab apply -f ttl-report.yaml
kubectl -n job-ttl-lab get jobs,pods -o wide
kubectl -n job-ttl-lab wait --for=condition=complete job/ttl-report --timeout=120s
kubectl -n job-ttl-lab get job ttl-report -o yaml
kubectl -n job-ttl-lab logs job/ttl-report
~~~

**Kỳ vọng ban đầu:** Job đạt `Complete`, `status.succeeded` thường là `1`, log chứa `ROWS=2` và dòng nội dung báo cáo. Trạng thái thực tế có thể khác nếu image pull hoặc scheduling lỗi.

Nếu Job thất bại, `kubectl wait --for=condition=complete` có thể hết timeout vì Job không Complete. Khi đó cần `kubectl describe job`, `get pods` và log Pod để kiểm tra nguyên nhân.

### 9.4. Đọc dấu thời gian và thời điểm TTL

~~~bash
kubectl -n job-ttl-lab get job ttl-report \
  -o jsonpath='{.status.conditions[?(@.type=="Complete")].lastTransitionTime}{"\n"}'
kubectl -n job-ttl-lab get job ttl-report \
  -o jsonpath='{.spec.ttlSecondsAfterFinished}{"\n"}'
kubectl -n job-ttl-lab get pods --show-labels
~~~

Ở Bash, `\` cuối dòng dùng để nối lệnh; trên PowerShell, hãy viết toàn bộ lệnh `kubectl` trên **một dòng**. Mốc `lastTransitionTime` chỉ là một dấu thời gian trạng thái giúp đối chiếu; thời điểm TTL controller thực sự xử lý có thể trễ.

### 9.5. Xuất log trước khi dọn

~~~bash
# Chạy trên Bash/PowerShell ở máy cá nhân: redirect kết quả stdout vào file địa phương
kubectl -n job-ttl-lab logs job/ttl-report > ttl-report.log
~~~

File `ttl-report.log` được tạo **trên máy gọi lệnh**, không nằm trong Pod và không tự là giải pháp log tập trung production. Việc lưu file log như vậy chỉ để chứng minh rằng **bản sao đã trích xuất** sẽ không mất ngay khi Job/Pod bị TTL dọn.

### 9.6. Theo dõi tài nguyên được dọn

~~~bash
kubectl -n job-ttl-lab get jobs,pods -w
~~~

Để tránh chờ trên terminal liên tục, bạn cũng có thể kiểm tra lại bằng `kubectl -n job-ttl-lab get job ttl-report` và `kubectl -n job-ttl-lab get pods` khi đã đủ thời gian.

**Kỳ vọng:** sau khoảng 180 giây tính từ khi Job kết thúc, TTL controller sẽ đủ điều kiện xóa Job; các Pod do Job sở hữu sẽ được garbage collector dọn theo. Có thể có độ trễ. Nhấn `Ctrl+C` để dừng `-w`.

Sau khi Job/Pod đã biến mất:

~~~bash
kubectl -n job-ttl-lab get job ttl-report
kubectl -n job-ttl-lab get pods
kubectl -n job-ttl-lab logs job/ttl-report
~~~

`get job` thường trả `NotFound`; `logs job` cũng không còn cách lấy log qua Job đã bị xóa. Đây là **kết quả mong đợi**, không phải lỗi của TTL. Trong khi đó file `ttl-report.log` mà bạn đã trích xuất từ trước vẫn ở trên máy, và một nền tảng logging tập trung (nếu có) có retention riêng.

**PASS lab:** đã quan sát Job hoàn tất, đọc log trước khi dọn, Job bị xóa theo TTL và Pod phụ thuộc biến mất. **NOT TESTED** nếu không chờ đủ thời gian; **BLOCKED** nếu cluster không cho phép tạo Job hoặc controller không hoạt động và chưa xử lý được nguyên nhân.

## 10. Bài lab 2 (tùy chọn): dữ liệu trên PVC còn sau khi Job biến mất

Bài này **không bắt buộc**, vì cần một lớp lưu trữ có thể cấp PVC; cluster không có StorageClass/PV phù hợp thì dừng ở phần giải thích. Mục tiêu là chứng minh TTL Job **không tự dọn một PVC độc lập**.

### 10.1. Tạo PVC riêng trong namespace lab

Kiểm tra trước:

~~~bash
kubectl get storageclass
kubectl auth can-i create persistentvolumeclaims -n job-ttl-lab
~~~

Tạo file `report-pvc.yaml`:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: report-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
~~~

Manifest này giả định có **StorageClass mặc định** hoặc PV phù hợp; nếu không, phải chọn `storageClassName` hợp lệ hoặc đánh dấu bài thử `BLOCKED: storage provisioning`. Không cài CSI driver mới chỉ để chạy lab.

~~~bash
kubectl -n job-ttl-lab apply -f report-pvc.yaml
kubectl -n job-ttl-lab get pvc report-data
~~~

Nếu StorageClass dùng `WaitForFirstConsumer`, PVC có thể `Pending` cho đến khi Pod sử dụng nó và scheduler chọn node. Không mặc định `Pending` ngay sau tạo là lỗi.

### 10.2. Chạy Job ghi file trên PVC

Lưu manifest `report-pvc-job.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: report-on-pvc
spec:
  ttlSecondsAfterFinished: 120
  backoffLimit: 1
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: writer
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              set -eu
              printf 'saved-outside-pod\n' > /reports/marker.txt
              sync
              cat /reports/marker.txt
          volumeMounts:
            - name: output
              mountPath: /reports
      volumes:
        - name: output
          persistentVolumeClaim:
            claimName: report-data
~~~

Áp dụng:

~~~bash
kubectl -n job-ttl-lab apply -f report-pvc-job.yaml
kubectl -n job-ttl-lab wait --for=condition=complete job/report-on-pvc --timeout=180s
kubectl -n job-ttl-lab logs job/report-on-pvc
kubectl -n job-ttl-lab get pvc report-data
~~~

Khi Job bị dọn sau TTL, **PVC `report-data` vẫn có thể còn Bound** vì nó không có quan hệ sở hữu phụ thuộc mặc định với Job. Để xác nhận file còn, một Pod **khác** cần mount PVC cùng namespace, sau khi Job cũ đã dừng và volume không còn gắn theo cách cản trở Pod mới.

Ví dụ Pod kiểm tra ngắn hạn `pvc-reader.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: pvc-reader
spec:
  restartPolicy: Never
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          cat /reports/marker.txt
          sleep 30
      volumeMounts:
        - name: output
          mountPath: /reports
          readOnly: true
  volumes:
    - name: output
      persistentVolumeClaim:
        claimName: report-data
~~~

Sau khi Job/Pod writer đã bị dọn:

~~~bash
kubectl -n job-ttl-lab apply -f pvc-reader.yaml
kubectl -n job-ttl-lab logs pod/pvc-reader
kubectl -n job-ttl-lab get pvc report-data
~~~

**Kỳ vọng:** log reader in `saved-outside-pod`. Nếu `pvc-reader` còn `Pending` hoặc `ContainerCreating`, kiểm tra Events, access mode, node affinity, CSI mount. Đừng force-delete Pod/volume chỉ để nhận kết quả lab. Do reader ngủ 30 giây, bạn có thể đọc log ngay cả khi Pod chuyển `Succeeded` sau đó, miễn Pod còn tồn tại.

**Giới hạn:** ví dụ chứng minh dữ liệu ở PVC có thể sống lâu hơn Job trong cluster đang thử. Nó **không chứng minh** đã có backup, replication storage, khả năng restore sau mất node/zone hoặc an toàn với nhiều writer.

## 11. Một Job có thể thất bại sau khi đã tạo ra kết quả

Đây là tình huống gây lỗi nghiệp vụ phổ biến:

~~~text
Job lần 1:
  1. Upload report.csv thành công
  2. Tiến trình crash trước khi cập nhật trạng thái COMPLETED
  3. Job controller nhìn thấy Pod Failed
  4. Retry tạo Pod khác

Job lần 2:
  1. Tính lại cùng báo cáo
  2. Upload hoặc phát thông báo lần nữa

Nếu không có idempotency → có thể trùng bản ghi/notification.
~~~

### 11.1. Sử dụng khóa nghiệp vụ

Một khóa ví dụ:

~~~text
task_type = "daily-orders-export"
logical_date = "2026-11-29"
input_version = "snapshot-42"
idempotency_key = "daily-orders-export/2026-11-29/snapshot-42"
~~~

Trước khi ghi kết quả cuối, ứng dụng kiểm tra xem khóa này đã `COMMITTED` chưa. Nếu đã thành công và checksum phù hợp, lần retry có thể tái sử dụng kết quả/đánh dấu thành công thay vì ghi đè hoặc phát sự kiện trùng. Nếu có hai executor chạy đồng thời, phải dùng khóa duy nhất/transaction/conditional write thật ở nơi lưu dữ liệu; **kiểm tra rồi ghi không có đồng bộ** có thể tạo race condition.

### 11.2. Không coi file đang ghi dở là báo cáo hoàn chỉnh

Mẫu an toàn hơn:

~~~text
1. Tạo tên tạm: report.csv.partial.<execution_id>
2. Ghi đầy đủ và validate số dòng, schema, checksum.
3. Upload/ghi vào kho lưu trữ bền vững.
4. Công bố một record/manifest "ready" bằng thao tác có kiểm soát.
5. Chỉ khi hoàn tất các bước trên mới thoát 0.
~~~

Nếu lưu trên filesystem hỗ trợ rename nguyên tử trong cùng volume, có thể dùng file tạm + rename để giảm nguy cơ người đọc thấy file bị ghi nửa chừng. Nếu lưu trên object storage, thường cần tận dụng metadata/manifest, conditional put, versioning hoặc khả năng transaction của hệ thống đích; **không suy rằng rename của filesystem có cùng ý nghĩa trên object storage**.

### 11.3. Quản lý output khi Job Failed

Đừng mặc định “Job Failed thì không có output”. Có thể tác vụ đã xuất một phần dữ liệu hoặc ghi các thay đổi ngoài hệ thống. Khi xử lý:

1. Xác định phần dữ liệu đã commit.
2. Dùng execution ID để tra output/transaction.
3. Quyết định rollback, resume, retry hay bù trừ theo nghiệp vụ.
4. Ghi kết quả điều tra vào audit/incident record.
5. Lưu log trước khi TTL hoặc history policy dọn bằng chứng.

Trên hệ thống thanh toán, import dữ liệu hoặc migration, việc **tái chạy Job thiếu idempotency** có thể nguy hiểm hơn lỗi ban đầu.

## 12. Chẩn đoán Job không được xóa hoặc bị xóa quá sớm

Một bài toán TTL thường có hai nhóm sự cố: Job **còn lâu hơn dự kiến** hoặc Job **biến mất trước khi người vận hành thu log**.

### 12.1. Lệnh khoanh vùng

~~~bash
kubectl -n TEN_NAMESPACE get jobs -o wide
kubectl -n TEN_NAMESPACE describe job TEN_JOB
kubectl -n TEN_NAMESPACE get job TEN_JOB -o yaml
kubectl -n TEN_NAMESPACE get pods --show-labels
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Đọc thêm khi Job còn tồn tại:

~~~bash
kubectl -n TEN_NAMESPACE get job TEN_JOB \
  -o jsonpath='{.spec.ttlSecondsAfterFinished}{"\n"}{.status.conditions}{"\n"}{.metadata.deletionTimestamp}{"\n"}{.metadata.finalizers}{"\n"}'
~~~

Đừng bỏ qua `status.conditions`. Một Job có `status.failed` lớn nhưng chưa đạt điều kiện terminal `Failed` có thể đang retry hoặc chờ controller xử lý; TTL chưa bắt đầu tính theo điều kiện hoàn tất.

### 12.2. Ma trận triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
| --- | --- | --- |
| Job vẫn còn sau nhiều giờ | Không khai báo TTL; CronJob history vẫn cho phép giữ | `spec.ttlSecondsAfterFinished` và cấu hình CronJob |
| Job chưa bị dọn dù Pod Failed | Job chưa đạt điều kiện terminal, vẫn retry | `status.conditions`, `backoffLimit`, Pod Events |
| Job Complete nhưng chưa đủ thời gian | TTL tính từ mốc kết thúc, không từ lúc tạo | Condition timestamp và TTL |
| Job quá hạn nhưng vẫn tồn tại | Controller reconciliation trễ, finalizer, lỗi API/control plane | `metadata.finalizers`, `deletionTimestamp`, Events/controller health |
| Job biến mất trước thời gian TTL dự kiến | CronJob history limits, xóa tay, automation khác hoặc TTL đã hết từ trước | CronJob spec, audit log, ownerReferences |
| Pod còn vài lúc sau Job bị xóa | Garbage collection bất đồng bộ, finalizer hoặc quy tắc propagation | Pod ownerReferences, deletionTimestamp, Events |
| `kubectl logs job/...` báo NotFound | Job/Pod đã xóa | Tìm log tập trung/đầu ra đã xuất trước đó |
| Pod vẫn Running nên TTL không chạy | TTL chỉ cho Job đã kết thúc | Job condition, tiến trình, `activeDeadlineSeconds` |
| Job mới chạy lại tạo trùng file | Retry/cron lịch lặp, idempotency thiếu | Execution ID, logical date, khóa lưu trữ |
| PVC vẫn còn sau TTL | PVC độc lập với Job | PVC/PV, retention policy, ownerReferences |
| CronJob không tạo Job mới | Suspend, concurrency policy, missed schedule, starting deadline | `describe cronjob`, lịch/múi giờ, events |

### 12.3. Tránh can thiệp finalizer tùy tiện

Nếu Job có `metadata.deletionTimestamp` nhưng vẫn còn, có thể tồn tại finalizer của controller hoặc cơ chế dọn phụ thuộc. Với các phiên bản Kubernetes hiện đại, Job tracking có thể sử dụng finalizer trên Pod trong quá trình đối soát hoàn thành.

**Không tự loại finalizer để “ép TTL chạy”** nếu chưa hiểu controller đang chờ gì. Làm như vậy có thể che lỗi tracking, gây rò rỉ tài nguyên hoặc phá quy trình hoàn tất. Thu thập trạng thái Job/Pod, Events, controller logs qua đội quản trị và xử lý gốc rễ.

### 12.4. Lỗi ở lớp nào?

~~~mermaid
flowchart TD
    A["Job không ở trạng thái mong đợi"] --> B{"Job đã terminal?<br/>Complete hoặc Failed"}
    B -->|Chưa| C["Pod/Job execution:<br/>image, scheduling, retry, deadline"]
    B -->|Rồi| D{"Có ttlSecondsAfterFinished?"}
    D -->|Không| E["Giữ tới khi cơ chế khác xóa"]
    D -->|Có| F{"TTL đã qua?"}
    F -->|Chưa| G["Tiếp tục quan sát/thu log"]
    F -->|Rồi| H["Kiểm tra TTL controller,<br/>finalizer, API và garbage collector"]
~~~

Sơ đồ này chỉ chẩn đoán **vòng đời tài nguyên Job**. Nếu kết quả báo cáo thiếu, phải đi thêm nhánh dữ liệu: Job có thực sự ghi file lên nơi bền vững chưa, checksum đúng không và có thể đọc lại sau khi Job bị dọn không?

## 13. Vận hành an toàn: quyền, chi phí và retention

### 13.1. Tách trách nhiệm xử lý dữ liệu và dọn Kubernetes

Một kiến trúc vận hành tốt có thể chia thành:

- **Job workload:** đọc input, tính toán, validate, lưu output và metadata, thoát `0` khi business commit thành công.
- **CronJob scheduler:** quyết định lịch tạo Job, concurrency, missed schedule; không giữ kết quả lâu dài.
- **TTL/history controllers:** dọn Job/Pod cũ theo policy.
- **Logging/monitoring:** thu thập log, metric, tracing và cảnh báo độc lập với Pod.
- **Storage retention:** quyết định thời gian giữ file, DB record, snapshot và phiên bản dữ liệu.

Khi phân quyền, ServiceAccount của Job chỉ nên có quyền API tối thiểu nếu cần gọi Kubernetes API; quyền ghi object storage/database phải được cấp riêng và giới hạn theo prefix/schema/operation. Không cần chạy Job bằng `cluster-admin` chỉ để tạo báo cáo.

### 13.2. Nên chọn TTL bao lâu?

Không có một giá trị tối ưu cho mọi Job. Gợi ý cân nhắc:

| Đặc điểm tác vụ | Hướng lựa chọn |
| --- | --- |
| Job thử nghiệm, log đã được thu thập tự động | TTL ngắn hợp lý để hạn chế số object, vẫn đủ cho debug nhanh |
| Job production dễ lỗi, chưa có log tập trung tốt | Ưu tiên xây logging/alert trước, không đặt TTL quá ngắn |
| Job chứa thông tin nhạy cảm trong log | Hạn chế ghi bí mật ngay từ đầu; retention và quyền phải theo chính sách |
| Job cần audit nhiều tháng | Lưu metadata/kết quả/audit **ngoài Job object** theo chuẩn lưu giữ dữ liệu |
| CronJob tần suất cao | TTL và history limit cân bằng tải API, khả năng debug và mục tiêu retention |
| Job thất bại cần forensics | Có cảnh báo và thu thập log trước khi cleanup, cân nhắc policy khác biệt theo yêu cầu |

TTL của Job áp dụng theo từng Job, không có trường YAML đơn giản để giữ Job `Failed` lâu hơn `Complete` trong cùng một Job cố định tùy kết quả. Nếu cần thời gian giữ khác nhau, có thể dùng automation/controller đáng tin cậy đặt TTL sau khi kết thúc, hoặc quy trình chọn policy riêng; phải cẩn thận khi cập nhật một Job đã quá hạn.

### 13.3. Chi phí và giới hạn tài nguyên

Giữ hàng chục nghìn Job/Pod đã xong có thể tăng số object trong API/etcd và làm các thao tác `kubectl get`, controller hoặc dashboard khó quản lý hơn. TTL và CronJob history limits giúp dọn metadata không còn cần thiết.

Nhưng xóa Job/Pod **không nhất thiết giảm chi phí object storage hoặc PVC**. Nếu mỗi Job upload 2 GiB/ngày mà không có lifecycle policy, dung lượng sẽ tiếp tục tăng. Ngược lại, nếu file cần lưu theo quy định pháp lý, không dùng lifecycle xóa sớm hơn hạn lưu giữ đã phê duyệt.

### 13.4. Kiểm tra source of truth khi thay đổi CronJob

Với Helm, GitOps hoặc CI/CD, sửa CronJob trực tiếp bằng `kubectl edit` có thể bị controller quản lý cấu hình ghi đè. Thay đổi `jobTemplate` thường áp dụng cho **Job được tạo sau đó**, không mặc định sửa mọi Job đã tồn tại.

Khi thay chính sách TTL:

1. Xác định manifest/Helm values/nguồn GitOps được quản lý.
2. Điều chỉnh Job template tại nguồn.
3. Kiểm tra các Job tạo mới có `spec.ttlSecondsAfterFinished` như kỳ vọng.
4. Đánh giá liệu có cần xử lý Job cũ hay không; nếu cần, làm theo quy trình migration retention, **không tự áp TTL khiến dữ liệu điều tra biến mất**.

## 14. Bài tập tự đánh giá

1. Một Job chạy 90 phút, có `ttlSecondsAfterFinished: 600`. Khi nào TTL bắt đầu đếm? Có buộc Job dừng sau 10 phút không?
2. Job `Failed` sau khi hết `backoffLimit`. Nó có được TTL dọn không? Có khác Job `Complete` không?
3. CronJob khai báo `successfulJobsHistoryLimit: 1` và `jobTemplate.spec.ttlSecondsAfterFinished: 86400`. Vì sao Job vừa xong 30 phút vẫn có thể bị xóa?
4. Nêu ít nhất bốn loại dữ liệu cần phân biệt khi một batch job kết thúc và chính sách retention thích hợp.
5. Vì sao `kubectl logs job/TEN_JOB` có thể không có đủ log nếu Job có retry hoặc nhiều Pod?
6. Một Job tạo file `/tmp/report.csv` rồi thoát `0`. Khi Pod bị xóa theo TTL, điều gì xảy ra với file? Bạn sẽ thay đổi thiết kế như thế nào để giữ nó 90 ngày?
7. Job upload báo cáo thành công, sau đó process crash trước khi cập nhật trạng thái thành công. Vì sao retry có thể tạo bản trùng, dù `parallelism: 1`?
8. PVC vẫn ở trạng thái `Bound` sau khi Job đã bị TTL dọn. Đây là lỗi cleanup không? Cần xem những metadata/policy nào trước khi xóa PVC?
9. Khi Job quá hạn TTL nhưng chưa bị dọn, cần phân biệt các vấn đề nào giữa terminal condition, controller, finalizer và API?
10. Vì sao xóa Job không tự xóa object storage, và vì sao đó vừa là ưu điểm vừa là trách nhiệm vận hành?
11. Bạn muốn giữ log lỗi bảy ngày nhưng chỉ giữ Job object một giờ. Cần những thành phần nào ngoài TTL?
12. Một CronJob dùng `concurrencyPolicy: Forbid`. Tại sao vẫn cần idempotency key khi cập nhật database?

### Gợi ý đối chiếu

- **Câu 1:** đếm từ khi Job terminal Complete/Failed; không hạn chế runtime. `activeDeadlineSeconds` là cơ chế khác.
- **Câu 2:** có, TTL áp cho Job terminal thành công hoặc thất bại.
- **Câu 3:** history limit đếm số Job cũ; một lịch mới hoàn tất có thể khiến bản cũ bị dọn trước TTL.
- **Câu 4:** Job/Pod status, container logs, file tạm, dữ liệu kết quả bền vững và audit metadata có vòng đời khác nhau.
- **Câu 5:** mỗi lần retry có thể tạo Pod riêng; lệnh logs qua Job không bảo đảm tổng hợp toàn bộ lần thử.
- **Câu 6:** file trong lớp ghi container không bền qua Pod bị xóa; cần xuất sang object storage, PVC phù hợp hoặc database cùng chính sách retention.
- **Câu 7:** retry sau hiệu ứng phụ đã xảy ra; cần transaction/unique key hoặc conditional write ở hệ thống đích.
- **Câu 8:** bình thường với PVC độc lập; xem ownerReferences, reclaim policy, storage backend, backup và quyền sở hữu.
- **Câu 9:** Job đã terminal chưa, TTL có khai báo/đã hết chưa, controller đang reconcile được không, có finalizer hoặc lỗi xóa không.
- **Câu 10:** output bên ngoài có vòng đời tách biệt, an toàn khi Pod dọn; nhưng cần lifecycle riêng tránh tăng chi phí hoặc xóa sai hạn.
- **Câu 11:** log collector, kho log trung tâm, retention, kiểm soát truy cập và alert/metadata theo execution ID.
- **Câu 12:** CronJob/Job có thể bị retry hoặc chạy lại thủ công; `Forbid` không bảo đảm exactly-once business transaction.

## 15. Checklist nghiệm thu cho Job/CronJob có TTL

| Hạng mục | Cách kiểm chứng | Tiêu chí |
| --- | --- | --- |
| Context và namespace | `kubectl config current-context`; dùng `-n` rõ ràng | Không thao tác nhầm cluster |
| Job terminal đúng | `get job -o yaml`, `describe job` | Complete/Failed phản ánh exit code và logic ứng dụng |
| TTL ở đúng chỗ | `spec.ttlSecondsAfterFinished` của Job | Thời gian phù hợp, không đặt nhầm dưới Pod template |
| CronJob history | `successfulJobsHistoryLimit`, `failedJobsHistoryLimit` | Đã xét xóa trước TTL nếu lịch chạy thường xuyên |
| Thời gian thực thi | `activeDeadlineSeconds` và resource limits | Không nhầm với TTL sau khi kết thúc |
| Log đã thu thập | Query hệ thống log theo Job/Pod/execution ID | Vẫn đọc được sau khi Pod bị xóa |
| File/kết quả bền vững | Đọc lại từ PVC/object storage/database | Không phụ thuộc Job/Pod còn trong API |
| Idempotency/retry | Chạy lại cùng logical key trong staging | Không nhân đôi giao dịch hoặc ghi đè sai |
| Kết quả có checksum/manifest | So số lượng, hash, schema và trạng thái commit | Không nhận file partial làm kết quả thành công |
| Tách retention nghiệp vụ | Policy object/PVC/database | Thời gian lưu đầu ra độc lập với TTL Job |
| Quyền tối thiểu | ServiceAccount, RBAC, storage credentials | Không rò Secret vào logs, quyền ghi giới hạn |
| Thu dọn đúng phạm vi | Job/Pod biến mất; PVC và output theo thiết kế | Không xóa nhầm dữ liệu hoặc tài nguyên ngoài Job |
| Xử lý lỗi rõ ràng | Alerts cho Failed/missed run, runbook | Điều tra được ngay cả khi Job object đã bị dọn |

## 16. Dọn dẹp lab

Sau khi hoàn tất, hãy xác nhận `job-ttl-lab` là namespace **do bạn tạo** và chỉ chứa tài nguyên thử nghiệm:

~~~bash
kubectl -n job-ttl-lab get jobs,pods
kubectl -n job-ttl-lab get pvc
kubectl -n job-ttl-lab get configmaps,secrets
~~~

Nếu đã thực hiện bài lab PVC, hãy kiểm tra tài nguyên và chính sách trước khi xóa:

~~~bash
kubectl -n job-ttl-lab delete pod pvc-reader --ignore-not-found
kubectl -n job-ttl-lab delete job ttl-report report-on-pvc --ignore-not-found
kubectl -n job-ttl-lab get pvc report-data
~~~

**Chỉ khi file `marker.txt` không còn cần giữ và bạn chấp nhận xóa dữ liệu thử nghiệm** mới xóa PVC:

~~~bash
# CÓ THỂ XÓA DỮ LIỆU BACKEND nếu PV dùng reclaimPolicy Delete
kubectl -n job-ttl-lab delete pvc report-data --ignore-not-found
kubectl delete namespace job-ttl-lab
~~~

Xóa namespace có thể xóa nhiều tài nguyên namespaced, kể cả tài nguyên mà `kubectl get all` không liệt kê. Nếu namespace không do bạn sở hữu, **không chạy lệnh xóa namespace**; chỉ yêu cầu chủ sở hữu hoặc quản trị viên hỗ trợ dọn phần tài nguyên được phép.

## Ghi nhớ

**`ttlSecondsAfterFinished` xóa Job đã `Complete` hoặc `Failed` sau thời gian được cấu hình và thường kéo theo dọn Pod thuộc Job; nó không lưu dữ liệu đầu ra, không bảo đảm còn log và không tự xóa PVC hoặc object storage độc lập.** Với CronJob, `successfulJobsHistoryLimit`/`failedJobsHistoryLimit` quản lý **số Job lịch sử**, có thể xóa chúng trước khi TTL hết. Vì vậy, trước khi cho controller tự dọn, ứng dụng phải **ghi kết quả bền vững, kiểm tra thành công, xử lý retry/idempotency và phát log/metadata vào hệ thống lưu giữ độc lập**. Phân biệt vòng đời Job/Pod với vòng đời báo cáo, database và audit record là nền tảng để triển khai batch workload gọn gàng nhưng vẫn quan sát, truy vết và phục hồi an toàn.
