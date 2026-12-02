# StartingDeadlineSeconds, lịch bị lỡ và việc tạm dừng CronJob

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, chúng ta tìm hiểu cách Kubernetes điều phối workload từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; đồng thời thực hành triển khai, cập nhật, giám sát và khắc phục sự cố theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

Ở chương **Job và CronJob**, bài này giải thích cách CronJob quyết định **có tạo một Job cho lịch dự kiến hay không** khi controller xử lý trễ, cluster gặp sự cố hoặc CronJob bị tạm dừng. Ba chủ đề phải đọc cùng nhau:

- `spec.startingDeadlineSeconds`: giới hạn thời gian trễ tối đa để **bắt đầu một lần chạy theo lịch**.
- **Missed schedules** (các lần chạy bị lỡ): thời điểm lẽ ra phải được lên lịch nhưng controller chưa tạo Job tương ứng.
- `spec.suspend`: tạm ngừng việc **tạo các Job mới theo lịch** mà không tự động dừng các Job đã chạy.

Sau bài học, bạn có thể:

1. Phân biệt Job, CronJob, lịch cron, thời điểm dự kiến và thời điểm controller thực sự tạo Job.
2. Giải thích vì sao `startingDeadlineSeconds` **không phải** giới hạn thời gian thực thi của container.
3. Phân tích tác động kết hợp của `startingDeadlineSeconds`, `concurrencyPolicy` và `suspend` lên lịch bị lỡ.
4. Dự đoán rủi ro **chạy bù** sau khi tiếp tục CronJob, kể cả giới hạn số lịch bị lỡ.
5. Viết manifest, quan sát Events/Jobs/Pods, kiểm tra job thất bại và vận hành lịch định kỳ một cách an toàn.

> **Bối cảnh thực hành:** Các lệnh dùng `kubectl` trong shell kiểu Bash, một cluster lab có controller hoạt động, kubeconfig trỏ đúng cluster và quyền tạo CronJob, Job, Pod trong namespace dành riêng. Lịch trong bài dùng **UTC** để dễ phân tích; tên Job, thời gian thực và số lần controller tạo Job tùy trạng thái cụm.

## 1. CronJob, Job và Pod khác nhau ở đâu?

CronJob không trực tiếp khởi chạy container. Nó lưu **lịch và Job template**. Khi một thời điểm theo lịch đến và đáp ứng các điều kiện, **CronJob controller** tạo một đối tượng **Job**. Job controller sau đó tạo và theo dõi **Pod** cho công việc cần hoàn thành.

```mermaid
flowchart TD
    CJ["CronJob\nschedule, timeZone, startingDeadlineSeconds,\nconcurrencyPolicy, suspend"]
    T["Một thời điểm theo cron"]
    C{"CronJob controller:\nđủ điều kiện tạo Job?"}
    J["Job được tạo"]
    P["Pod thực thi task"]
    S["Job status: Complete / Failed"]
    T --> C
    CJ --> C
    C -->|"Có"| J
    C -->|"Trễ quá hạn / suspended / bị policy bỏ qua"| M["Lần chạy bị lỡ hoặc không được tạo"]
    J --> P --> S
```

Tập trung vào sự phân biệt:

| Đối tượng hoặc khái niệm | Vai trò | Không đảm bảo |
| --- | --- | --- |
| **CronJob** | Tính các thời điểm dự kiến theo lịch, quyết định có tạo Job | Không đảm bảo đúng giờ đến từng giây hoặc exactly-once |
| **Job** | Theo dõi các Pod thực thi công việc đến khi hoàn tất/thất bại | Không phải bộ hẹn giờ định kỳ |
| **Pod** | Chạy image/command của công việc | Pod `Running` không có nghĩa Job `Complete` |
| **Lần chạy theo lịch** | Một thời điểm hợp lệ theo biểu thức cron/time zone | Không đồng nghĩa một Job luôn được tạo đúng thời điểm đó |
| **Missed schedule** | Thời điểm dự kiến không tạo được Job đúng lúc | Không mặc nhiên được tạo bù hoặc phải chạy bù hết |

Một CronJob có thể đang hoạt động bình thường trong API nhưng không có Job mới vì đang `suspend`, vì `concurrencyPolicy: Forbid` với Job trước còn chạy, vì lịch chưa đến hoặc vì lần chạy đã vượt `startingDeadlineSeconds`.

### 1.1. Ví dụ cron chạy mỗi phút

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: report-demo
spec:
  schedule: "* * * * *"
  timeZone: "Etc/UTC"
  startingDeadlineSeconds: 120
  concurrencyPolicy: Forbid
  suspend: false
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 1
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: busybox:1.36
              command: ["/bin/sh", "-c"]
              args:
                - |
                  date -u
                  echo "scheduled task executed"
                  sleep 5
```

Manifest cho biết: CronJob có một thời điểm theo lịch **mỗi phút**, sử dụng UTC; nó có thể tạo Job trễ tối đa **120 giây** đối với thời điểm theo lịch tương ứng, nếu không bị các điều kiện khác ngăn cản. Vì `Forbid`, nó không cho phép một Job mới từ cùng CronJob chạy đồng thời với Job trước còn active. Các Pod hoàn thành sau khi command kết thúc; trạng thái Job còn phụ thuộc retry/backoff và các chính sách Job.

Lưu ý tên trường YAML chính xác là **`startingDeadlineSeconds`** (chữ `s` đầu viết thường). Tên bài viết dùng cách viết tiêu đề, không thay thế cho key của Kubernetes API.

## 2. Thời điểm theo lịch và thời điểm thực tế

Một biểu thức cron thông thường có năm trường:

```text
┌──────────── phút       (0–59)
│ ┌────────── giờ        (0–23)
│ │ ┌──────── ngày tháng (1–31)
│ │ │ ┌────── tháng      (1–12)
│ │ │ │ ┌──── thứ        (0–6, tùy cách biểu diễn)
│ │ │ │ │
* * * * *              # Mỗi phút
0 * * * *              # Đầu mỗi giờ
30 2 * * *             # 02:30 mỗi ngày theo múi giờ đã định
0 0 * * 1              # 00:00 thứ Hai
```

CronJob controller **kiểm tra và reconcile lịch theo chu kỳ**, không phải đồng hồ thời gian thực chính xác đến từng giây. Trong vận hành, vòng kiểm tra thường có độ phân giải cỡ **10 giây**. API server, controller-manager, scheduler, kubelet, quota, image pull và chính Pod còn mang thêm độ trễ.

Vì vậy, hãy phân biệt:

1. **Scheduled time:** ví dụ 10:01:00 UTC theo `schedule`.
2. **Job creation time:** ví dụ controller tạo Job lúc 10:01:08 UTC.
3. **Pod start time:** ví dụ Pod bắt đầu chạy lúc 10:01:17 UTC.
4. **Application completion time:** ví dụ công việc kết thúc lúc 10:01:24 UTC.

`startingDeadlineSeconds` so thời gian trễ từ **scheduled time tới thời điểm controller có cơ hội bắt đầu Job theo lịch**, **không tính** thời gian Job đã được tạo nhưng Pod chờ scheduler hoặc image.

### 2.1. Múi giờ và DST

Từ các phiên bản Kubernetes hiện đại hỗ trợ `spec.timeZone` (ổn định từ v1.27), có thể khai báo:

```yaml
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
```

Nên chọn múi giờ theo yêu cầu nghiệp vụ và ghi rõ trong runbook. `Etc/UTC` giúp tránh các ngày đổi giờ mùa hè (**DST**) làm lịch địa phương có một giờ bị bỏ qua hoặc lặp lại. Với múi giờ có DST, một biểu thức như `02:30` có thể không xảy ra hoặc xuất hiện không giống ngày bình thường.

Không gắn cú pháp `TZ=...` hay `CRON_TZ=...` trực tiếp trong trường `schedule` để thay cho `timeZone`; API CronJob hiện đại hỗ trợ trường `timeZone` riêng. Nếu không khai báo `timeZone`, cách diễn giải lịch phụ thuộc múi giờ của controller-manager; đừng mặc định đó là múi giờ laptop hoặc người vận hành.

### 2.2. Tên Job không phải timestamp hoàn hảo

CronJob controller thường tạo tên Job dựa trên tên CronJob và phần hậu tố; **không suy ra giờ chạy thực tế chỉ từ hậu tố tên**. Trên các phiên bản Kubernetes hỗ trợ (từ v1.32), Job do CronJob tạo có thể mang annotation:

```text
batch.kubernetes.io/cronjob-scheduled-timestamp
```

Annotation này biểu diễn **thời điểm Job lẽ ra được lên lịch** theo định dạng RFC3339. Dùng nó cùng Job `creationTimestamp` và log ứng dụng để đánh giá độ trễ; không giả định nó xuất hiện trên cluster phiên bản cũ hoặc trên Job tạo thủ công.

## 3. `startingDeadlineSeconds` hoạt động ra sao?

`spec.startingDeadlineSeconds` là số giây cho phép một Job được **bắt đầu muộn** so với thời điểm lịch đã định. Nếu CronJob controller bỏ lỡ một tick do downtime, quá tải hoặc nguyên nhân khác, nó có thể còn cân nhắc lần chạy ấy khi vẫn nằm trong cửa sổ thời hạn.

### 3.1. Dòng thời gian: phân biệt lần còn hạn và quá hạn

Giả sử:

```yaml
spec:
  schedule: "* * * * *"
  timeZone: "Etc/UTC"
  startingDeadlineSeconds: 90
```

Controller không xử lý được từ 10:00 tới 10:02:20 UTC:

| Lịch dự kiến | Thời điểm controller trở lại | Trễ | Kết luận về deadline |
| --- | --- | --- | --- |
| 10:00:00 | 10:02:20 | 140 giây | **Quá hạn** 90 giây |
| 10:01:00 | 10:02:20 | 80 giây | **Còn trong hạn** 90 giây |
| 10:02:00 | 10:02:20 | 20 giây | **Còn trong hạn** 90 giây |

Hai dòng “còn trong hạn” chỉ nói rằng **chưa bị loại vì quá deadline**. Việc controller có tạo Job cho thời điểm đó hay không vẫn phụ thuộc `suspend`, `concurrencyPolicy`, giới hạn missed schedules, khả năng API, kết quả reconcile và những lần chạy khác. **Không diễn giải bảng là cam kết controller sẽ tạo đủ hai Job bù.**

```mermaid
flowchart LR
    A["Scheduled time"] --> B["Controller xử lý muộn"]
    B --> C{"Độ trễ > startingDeadlineSeconds?"}
    C -->|"Có"| D["Bỏ qua lần chạy đã quá hạn"]
    C -->|"Không"| E{"CronJob có suspend?\nCó Job active bị Forbid?\nCác điều kiện khác?"}
    E -->|"Đủ điều kiện"| F["Controller có thể tạo Job"]
    E -->|"Không đủ"| G["Missed / không tạo Job kỳ này"]
```

### 3.2. Khi không cấu hình `startingDeadlineSeconds`

Nếu bỏ trường này hoặc để `null`, CronJob **không có thời hạn trễ riêng** do field đó áp đặt. Điều đó **không có nghĩa Kubernetes chắc chắn chạy bù mọi lần lịch cũ**:

- CronJob controller giới hạn việc xét quá nhiều thời điểm bị lỡ.
- `concurrencyPolicy` có thể bỏ qua một lần chạy vì Job cũ còn active.
- CronJob có thể bị suspend.
- Cụm có thể tạm lỗi API, quota hoặc controller-manager.
- Thực tế có thể tạo ít hơn/muộn hơn số lần mong đợi.

Vì thế, “không đặt deadline” không phải cách bảo đảm giao dịch batch chạy **chính xác một lần cho mọi mốc thời gian**.

### 3.3. Deadline quá ngắn có thể bỏ lỡ cả lần chạy bình thường

CronJob controller không wake-up chính xác từng giây. Cấu hình `startingDeadlineSeconds` quá ngắn, đặc biệt **dưới khoảng 10 giây**, có thể khiến Job không được tạo dù cluster hoạt động tương đối bình thường.

Ví dụ không nên dùng khi muốn độ tin cậy thông thường:

```yaml
spec:
  schedule: "* * * * *"
  startingDeadlineSeconds: 5
```

Hãy chọn deadline dựa trên:

- Khoảng thời gian giữa hai lịch.
- Độ trễ có thể chấp nhận về nghiệp vụ.
- Nguy cơ chạy bù công việc cũ sau sự cố.
- Thời gian controller/API bị gián đoạn mà tổ chức muốn chịu đựng.

Deadline **không phải** công tắc “cron chính xác đến 5 giây”.

### 3.4. Deadline bắt đầu khác deadline thực thi

Trong cùng một CronJob, có thể có hai field hoàn toàn khác:

```yaml
spec:
  startingDeadlineSeconds: 120         # CronJob: được tạo Job trễ tới đâu?
  jobTemplate:
    spec:
      activeDeadlineSeconds: 300       # Job: được chạy tối đa bao lâu?
      backoffLimit: 1                  # Job: giới hạn retry khi task thất bại
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: worker
              image: busybox:1.36
              command: ["/bin/sh", "-c", "sleep 30; echo done"]
```

| Field | Thuộc cấp nào? | Câu hỏi | Hệ quả nếu vượt |
| --- | --- | --- | --- |
| `CronJob.spec.startingDeadlineSeconds` | CronJob | Lần chạy theo lịch có quá muộn để **khởi tạo Job**? | Controller có thể bỏ qua lần chạy đó |
| `CronJob.spec.jobTemplate.spec.activeDeadlineSeconds` | Job template | Một Job đã bắt đầu có chạy lâu quá giới hạn? | Job controller chấm dứt Pod và đánh dấu Job thất bại theo quy tắc |
| `backoffLimit` | Job template | Có thể retry bao nhiêu lần khi thất bại? | Job có thể `Failed` sau khi đạt giới hạn |
| `terminationGracePeriodSeconds` | Pod template | Container có bao nhiêu thời gian shutdown có kiểm soát? | Tiến trình có thể bị buộc dừng khi hết grace |

Đừng tăng `startingDeadlineSeconds` để chữa một Pod đang `Pending` do thiếu CPU hoặc ImagePullBackOff. Khi **Job đã tồn tại**, hãy điều tra Job/Pod, scheduling, CNI, CSI và runtime.

## 4. Lịch bị lỡ (missed schedules): những tình huống chính

Một lần chạy bị lỡ là một thời điểm đáng lẽ có Job theo lịch nhưng CronJob controller không tạo Job vào thời điểm mong muốn. Các nguyên nhân tiêu biểu:

1. **CronJob bị suspend:** lịch tiếp tục tồn tại nhưng không tạo Job mới.
2. **`concurrencyPolicy: Forbid`:** lần chạy mới không được khởi tạo vì lần chạy trước của **cùng CronJob** chưa hoàn tất.
3. **Controller-manager hoặc API server không sẵn sàng:** controller có thể tính lại các lịch bị lỡ khi hồi phục.
4. **Deadline đã qua:** lần chạy cũ không còn đủ điều kiện được bắt đầu.
5. **Sai lệch thời gian và múi giờ:** lịch bị hiểu khác mong đợi hoặc gặp DST.
6. **Thay đổi lịch/đối tượng:** người vận hành sửa `schedule`, `timeZone`, `suspend` hoặc thay CronJob trong khi hệ thống có Job đang chạy.

Không nhầm missed schedule với một **Job đã được tạo nhưng thất bại**. Nếu Job đã xuất hiện và Pod exit khác 0, đó là vấn đề thực thi/retry của **Job**, không phải một lần CronJob không thể lên lịch.

### 4.1. Giới hạn khi có quá nhiều lịch bị lỡ

CronJob controller có cơ chế bảo vệ: nếu tính toán thấy **hơn 100 thời điểm theo lịch bị lỡ** trong khoảng mà nó xét, controller không tiến hành tạo Job cho lần reconcile đó và ghi nhận thông tin chẩn đoán. Ví dụ schedule mỗi phút mà controller không xử lý trong hơn hai giờ có thể tạo tình huống như vậy nếu **không có `startingDeadlineSeconds`**.

Đây không phải một quota người dùng có thể tùy ý tăng trong CronJob spec; cũng không phải lời hứa “Kubernetes sẽ chạy tối đa 100 Job bù”. Đó là một **ngưỡng bảo vệ khi đánh giá missed schedules**.

Khi có `startingDeadlineSeconds`, cửa sổ tính missed schedules được giới hạn theo deadline thay vì luôn xét toàn bộ khoảng từ lần chạy trước. Ví dụ deadline 200 giây với lịch mỗi phút thường chỉ cần xét các mốc thuộc cửa sổ gần đây, thay vì tất cả lịch đã lỡ trong nhiều giờ.

Vì thế việc chọn deadline là **quyết định vận hành**: deadline ngắn giảm backlog nhưng có thể bỏ lỡ tác vụ; deadline rất dài hoặc không có deadline có thể tạo hành vi catch-up ngoài dự kiến hoặc vướng giới hạn missed schedules.

### 4.2. Thời gian vừa hồi phục không có nghĩa Job ngay lập tức chạy

Một CronJob có thể bắt đầu Job sau khi controller phục hồi, nhưng Job tiếp tục phụ thuộc:

- ResourceQuota và admission.
- Scheduler chọn node theo requests, affinity, taints và topology.
- Kubelet tải image, cấu hình mạng/volume.
- `backoffLimit`, `parallelism`, `completions` và các lỗi ứng dụng.

Do đó phải quan sát **cả CronJob, Job và Pod**, không chỉ cột `LAST SCHEDULE` trên `kubectl get cronjobs`.

## 5. `concurrencyPolicy` ảnh hưởng đến lịch bị lỡ

`spec.concurrencyPolicy` lựa chọn cách CronJob xử lý khi tới lịch mới mà một Job trước đó **từ cùng CronJob** chưa hoàn tất.

| Giá trị | Hành vi | Rủi ro/điều cần cân nhắc |
| --- | --- | --- |
| `Allow` (mặc định) | Cho phép các Job cùng CronJob chạy chồng lấn | Task có thể ghi trùng dữ liệu, tranh lock hoặc tăng tải |
| `Forbid` | Không tạo Job mới khi Job trước còn active; thời điểm đó được tính là lịch bị lỡ | Công việc kéo dài có thể khiến nhiều lịch liên tiếp bị bỏ qua |
| `Replace` | Khi đến lịch mới, controller thay Job trước còn chạy bằng Job mới | Job trước có thể bị chấm dứt giữa chừng; cần checkpoint/idempotency |

Ví dụ thời gian chạy task 90 giây, schedule mỗi phút:

```text
10:00:00  Job A được tạo, đang chạy
10:01:00  Lịch B tới nhưng Job A còn active
10:01:30  Job A hoàn tất
10:02:00  Lịch C tới
```

- Với `Allow`, Job B có thể được tạo khi A còn chạy.
- Với `Forbid`, lịch B được tính là missed. Nếu còn trong `startingDeadlineSeconds` và các điều kiện phù hợp, controller có thể cân nhắc lại; **không giả định luôn chạy bù B**.
- Với `Replace`, Job A đang chạy có thể bị kết thúc để tạo Job B. Nếu task A đang xử lý giao dịch dài, đây có thể là lựa chọn nguy hiểm.

**Phạm vi của policy là từng CronJob.** Nó **không** tạo mutex toàn cluster giữa hai CronJob khác nhau, không tự khóa database, và không tự giới hạn những Job do người dùng chạy thủ công từ cùng một template. Nếu hai job không được phép cùng cập nhật một hệ thống, cần cơ chế khóa/định danh nghiệp vụ ở tầng ứng dụng hoặc hệ thống dữ liệu.

### 5.1. Forbid không tương đương exactly-once

`Forbid` ngăn một kiểu chạy chồng lấn do cùng CronJob tạo ra, nhưng không biến lịch định kỳ thành hàng đợi giao dịch đúng-một-lần. CronJob scheduling có thể tạo **hai Job hoặc không Job** trong một số hoàn cảnh của cơ chế controller bất đồng bộ.

Ứng dụng vẫn cần:

- Công việc **idempotent** khi chạy lại cùng một khoảng thời gian.
- Khóa phân tán hoặc unique key nếu nhiều tiến trình có thể xử lý cùng dữ liệu.
- Checkpoint và retry theo từng đơn vị công việc.
- Tránh dùng “Job tên khác” như bằng chứng chắc chắn hai tác vụ không trùng nghiệp vụ.

## 6. `suspend`: tạm dừng CronJob đúng nghĩa là gì?

`spec.suspend` là boolean:

```yaml
spec:
  suspend: true
```

Khi đặt `true`, CronJob controller **không tạo Job mới cho các lịch phát sinh** trong thời gian suspend. Các lần lịch bị bỏ qua vì suspend **được tính là missed schedules**.

Điểm quan trọng:

- **Không dừng** những Job đã được tạo và đang chạy từ trước.
- **Không xóa** các Pod hiện có hoặc lịch sử Job.
- **Không thay đổi** Job template, thời gian chạy tối đa hoặc data đã ghi.
- **Không khóa** các thành phần khác như Job controller, kubelet hay ứng dụng trên Pod.
- **Không tự chặn** ai đó có quyền tạo một Job **thủ công** từ template CronJob.

### 6.1. Lệnh suspend và resume

```bash
# Tạm dừng tạo Job mới theo lịch
kubectl patch cronjob report-demo -n cronjob-lab \
  --type=merge -p '{"spec":{"suspend":true}}'

# Xác nhận trạng thái
kubectl get cronjob report-demo -n cronjob-lab \
  -o jsonpath='{.spec.suspend}{"\n"}'

# Tiếp tục tính lịch/tạo Job khi đủ điều kiện
kubectl patch cronjob report-demo -n cronjob-lab \
  --type=merge -p '{"spec":{"suspend":false}}'
```

Hãy chỉ resume sau khi đánh giá **số lịch đã bỏ lỡ**, ảnh hưởng của backlog, deadline và trạng thái các Job còn active.

### 6.2. Điều gì xảy ra khi bỏ suspend?

Hành vi tiếp tục **không đơn giản** là “bắt đầu từ lịch tiếp theo”:

1. Controller đọc trạng thái CronJob, lịch và các lần có thể đã bị lỡ.
2. Nếu **không có `startingDeadlineSeconds`**, các lịch bỏ lỡ trong thời gian suspend có thể nằm trong phạm vi được xét để **chạy bù ngay** sau khi bật lại, tùy logic controller và giới hạn số lần bị lỡ.
3. Nếu **có deadline**, các lần đã cũ hơn cửa sổ này sẽ không còn đủ điều kiện; một số lần gần đây **vẫn có thể** được xét để tạo Job.
4. `concurrencyPolicy` ảnh hưởng việc các Job có được chạy đồng thời hay một lần có bị bỏ qua.
5. Giới hạn **hơn 100 lịch bị lỡ** có thể ngăn việc tạo Job trong một vòng reconcile nếu phạm vi đếm quá rộng.

Vì vậy, **suspend không phải công tắc “quên mọi lịch cũ”**. Nếu một công việc gửi email, trừ tiền hoặc tạo hóa đơn định kỳ bị tạm dừng hai ngày, đơn giản bật `suspend: false` có thể không phù hợp với nghiệp vụ.

### 6.3. Ví dụ timeline suspend và resume

Giả sử lịch mỗi phút, `startingDeadlineSeconds: 120`:

```text
10:00  Job cuối cùng được tạo
10:01  CronJob bị suspend
10:02  Lịch bị lỡ
10:03  Lịch bị lỡ
10:04  Lịch bị lỡ
10:04:40  CronJob resume
```

Ở 10:04:40, lịch 10:02 đã trễ 160 giây (**quá hạn 120**); 10:03 trễ 100 giây, 10:04 trễ 40 giây (**còn trong cửa sổ**). Nhưng **không chắc** hai Job bù sẽ được tạo. Kết quả thực tế còn tùy cách controller chọn mốc hợp lệ, `concurrencyPolicy`, Job active, giới hạn missed schedules và điều kiện hệ thống.

### 6.4. Muốn không chạy bù thì làm gì?

Đối với workload nhạy cảm, **đừng chỉ đặt `suspend: true` rồi mặc định mọi lịch cũ biến mất**. Quy trình tốt hơn:

1. Xác định liệu lịch cũ còn giá trị nghiệp vụ không: cần **backfill**, cần bỏ qua hay cần phê duyệt từng kỳ?
2. Ghi nhận `lastScheduleTime` và số Job đã được tạo trước khi suspend.
3. Đặt deadline có ý nghĩa nghiệp vụ trước khi resume; hiểu rằng nó chỉ giới hạn cửa sổ lịch cũ chứ không bảo đảm số Job bù bằng 0.
4. Nếu yêu cầu **tuyệt đối không tái tạo backlog** và không muốn phụ thuộc vào lịch sử của CronJob cũ, cân nhắc quy trình triển khai một **CronJob mới với tên và mốc khởi tạo mới** sau khi đã suspend/xử lý CronJob cũ, hoặc thay lịch theo quy trình đã được thử nghiệm. Phải kiểm tra không có hai CronJob cùng kích hoạt một nghiệp vụ.
5. Nếu muốn backfill các kỳ bị lỡ, dùng job backfill có idempotency key, giới hạn concurrency, kiểm soát quota và xác nhận dữ liệu từng kỳ thay vì kỳ vọng controller tự tạo chính xác toàn bộ lịch cũ.

Không có một cấu hình YAML duy nhất thay thế được quyết định nghiệp vụ “lịch nào cần chạy lại và chạy mấy lần”.

## 7. Lịch sử Job và các trường trạng thái cần kiểm tra

### 7.1. Kiểm tra CronJob

```bash
kubectl get cronjobs -n cronjob-lab
kubectl get cronjob report-demo -n cronjob-lab -o wide
kubectl describe cronjob report-demo -n cronjob-lab
kubectl get cronjob report-demo -n cronjob-lab -o yaml
```

Những trường quan trọng:

| Trường | Ý nghĩa |
| --- | --- |
| `spec.schedule` | Biểu thức lịch |
| `spec.timeZone` | Múi giờ dùng khi tính lịch nếu được hỗ trợ/cấu hình |
| `spec.suspend` | Có đang tạm dừng tạo Job mới không |
| `spec.startingDeadlineSeconds` | Cửa sổ cho phép bắt đầu muộn |
| `spec.concurrencyPolicy` | Cách xử lý khi Job cùng CronJob đang active |
| `status.lastScheduleTime` | Thời điểm lịch gần nhất được controller ghi nhận là đã schedule Job; không phải giờ kết thúc Job |
| `status.lastSuccessfulTime` | Thời điểm hoàn thành thành công gần nhất được ghi nhận |
| `status.active` | Tham chiếu đến những Job hiện đang active mà controller biết |

`status` được cập nhật **bất đồng bộ**. Không dùng một snapshot trạng thái như bằng chứng mọi Job đã/chưa được tạo trong một sự cố dài; kết hợp Events, Job objects, audit/metrics và lịch sử hệ thống.

### 7.2. Kiểm tra Job và Pod

```bash
kubectl get jobs -n cronjob-lab -o wide
kubectl get pods -n cronjob-lab -o wide
kubectl get events -n cronjob-lab \
  --sort-by=.metadata.creationTimestamp

# Thay JOB_NAME bằng Job thực tế trong output
kubectl describe job JOB_NAME -n cronjob-lab
kubectl logs -n cronjob-lab job/JOB_NAME
```

Nếu Job có nhiều Pod/retry, `kubectl logs job/JOB_NAME` có thể chỉ hiển thị log của một Pod được chọn. Để điều tra đầy đủ, liệt kê Pod theo nhãn Job (ví dụ `batch.kubernetes.io/job-name=JOB_NAME` trên cluster hỗ trợ) rồi xem từng Pod và `--previous` nếu container đã restart và còn log.

Đừng dựa vào Job `Complete` để nói rằng tác vụ không bị **thực thi lặp**: retry ở Pod/container và CronJob tạo Job khác là các tầng độc lập.

### 7.3. History limit không sửa được missed schedules

Hai trường:

```yaml
spec:
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 2
```

giới hạn **số Job đã kết thúc** được giữ để quan sát, không giới hạn số lần CronJob controller được phép tạo Job, không phải thời hạn chạy và không xóa hàng đợi missed schedules theo ý nghĩa nghiệp vụ. Có thể dùng `ttlSecondsAfterFinished` trong Job template để cleanup Job hoàn tất theo TTL controller, nhưng TTL quá ngắn sẽ khiến dữ liệu chẩn đoán trong API biến mất nhanh.

## 8. Thực hành: quan sát missed schedules khi suspend

Lab dùng một CronJob chạy mỗi phút trong namespace riêng, in thời gian UTC rồi kết thúc. Không sử dụng database, Secret hay endpoint sản xuất.

### 8.1. Điều kiện và phạm vi

Xác nhận kubeconfig context và node:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl auth can-i create cronjobs.batch -n default
```

Tạo namespace `cronjob-lab` **chỉ khi tên này chưa thuộc môi trường của người khác**:

```bash
kubectl create namespace cronjob-lab
```

Không tạo namespace nếu bạn không có quyền hoặc cluster này dùng chung và tên đã được sử dụng; chọn một namespace lab được cho phép, sau đó thay đồng nhất trong mọi lệnh.

### 8.2. Viết manifest

Tạo file `cronjob-deadline-demo.yaml`:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: deadline-demo
  namespace: cronjob-lab
  labels:
    lesson: cronjob-deadline
spec:
  schedule: "* * * * *"
  timeZone: "Etc/UTC"
  startingDeadlineSeconds: 120
  concurrencyPolicy: Forbid
  suspend: false
  successfulJobsHistoryLimit: 4
  failedJobsHistoryLimit: 3
  jobTemplate:
    metadata:
      labels:
        lesson: cronjob-deadline
    spec:
      backoffLimit: 1
      activeDeadlineSeconds: 90
      template:
        metadata:
          labels:
            lesson: cronjob-deadline
        spec:
          restartPolicy: Never
          containers:
            - name: worker
              image: busybox:1.36
              command: ["/bin/sh", "-c"]
              args:
                - |
                  echo "Job started at UTC:"
                  date -u
                  echo "Work begins"
                  sleep 5
                  echo "Work completed"
              resources:
                requests:
                  cpu: "20m"
                  memory: "24Mi"
                limits:
                  cpu: "100m"
                  memory: "64Mi"
```

**Giải thích lựa chọn:**

- `timeZone: Etc/UTC` giúp không phải quy đổi theo máy người vận hành.
- `startingDeadlineSeconds: 120` tạo cửa sổ tối đa khoảng hai phút để nhìn thấy hành vi bỏ lỡ/catch-up, nhưng kết quả chính xác không được bảo đảm.
- `Forbid` ngăn các Job từ cùng CronJob chồng lấn khi Job trước còn active.
- `activeDeadlineSeconds: 90` giới hạn thời gian thực thi **Job**, không phải lịch.
- Lệnh in UTC rồi ngủ năm giây để có output dễ quan sát; đây là tác vụ **không có side effect nghiệp vụ**.

Không ghim image bằng `latest` cho pipeline quan trọng; trong sản xuất nên chọn image đã được đánh giá và có thể ghim digest.

### 8.3. Bắt đầu chạy và quan sát baseline

```bash
kubectl apply -f cronjob-deadline-demo.yaml
kubectl get cronjob deadline-demo -n cronjob-lab
kubectl describe cronjob deadline-demo -n cronjob-lab
```

Vì lịch chạy mỗi phút, có thể chưa có Job ngay sau `apply`. Đừng kết luận CronJob hỏng khi `kubectl get jobs` chưa có dòng nào trước mốc cron kế tiếp.

Mở một terminal:

```bash
kubectl get jobs -n cronjob-lab -l lesson=cronjob-deadline -w
```

Trong terminal khác, sau khi qua một lịch dự kiến:

```bash
kubectl get cronjob deadline-demo -n cronjob-lab -o yaml
kubectl get jobs -n cronjob-lab -l lesson=cronjob-deadline
kubectl get pods -n cronjob-lab -l lesson=cronjob-deadline
```

Ngắt watch bằng **Ctrl+C** khi đã quan sát một Job được tạo. Nếu Job đã hoàn thành, xem logs:

```bash
kubectl logs -n cronjob-lab job/JOB_NAME
```

**Thay `JOB_NAME` bằng tên Job thực tế** tìm được; Kubernetes tạo hậu tố tên theo logic của controller. Không giả định Job sẽ có tên `deadline-demo-1` hoặc một hậu tố thời gian cố định.

### 8.4. Suspend và theo dõi các lịch bị lỡ

Chuyển sang suspend:

```bash
kubectl patch cronjob deadline-demo -n cronjob-lab \
  --type=merge -p '{"spec":{"suspend":true}}'

kubectl get cronjob deadline-demo -n cronjob-lab \
  -o jsonpath='{.spec.suspend}{"\n"}'
kubectl get jobs -n cronjob-lab -l lesson=cronjob-deadline
```

Giữ trạng thái suspend qua **vài mốc phút** để tạo missed schedules. Trong thời gian này, kiểm tra `kubectl get jobs`: các Job **đã tồn tại** vẫn tiếp tục hoàn tất hoặc còn trong danh sách theo history limit, nhưng không có Job mới được tạo do lịch định kỳ khi `suspend=true`.

Ghi lại thời gian UTC thực của lần suspend và tên các Job trước đó. Bạn không cần chỉnh đồng hồ node hoặc dừng controller-manager để tạo tình huống; **không thao tác vào control plane để giả lập outage** cho bài lab này.

### 8.5. Resume và quan sát cửa sổ deadline

Sau khi đã có các mốc lịch bị lỡ:

```bash
kubectl patch cronjob deadline-demo -n cronjob-lab \
  --type=merge -p '{"spec":{"suspend":false}}'

kubectl describe cronjob deadline-demo -n cronjob-lab
kubectl get jobs -n cronjob-lab -l lesson=cronjob-deadline -w
```

Ngắt watch sau khi đủ quan sát. So thời gian resume, `lastScheduleTime`, các Job mới và log. Có thể thấy một Job liên quan một mốc gần đây hoặc phải chờ đến lịch tiếp theo. **Không kỳ vọng cứ suspend 3 phút thì resume tạo đúng 3 Job**: deadline 120 giây và `Forbid` cùng cách controller reconcile có thể giới hạn kết quả.

Nếu cluster hỗ trợ annotation thời điểm dự kiến, xem một Job vừa tạo:

```bash
kubectl get job JOB_NAME -n cronjob-lab \
  -o jsonpath='{.metadata.annotations.batch\.kubernetes\.io/cronjob-scheduled-timestamp}{"\n"}'

kubectl get job JOB_NAME -n cronjob-lab \
  -o jsonpath='{.metadata.creationTimestamp}{"\n"}'
```

Nếu annotation không có trên cluster của bạn, đừng coi đó là lỗi CronJob. Hãy dùng `describe cronjob`, Events, Job creation timestamp và log để suy luận, nêu rõ độ không chắc chắn.

### 8.6. Quan sát vì sao Job đã tạo nhưng vẫn chưa hoàn thành

Giả sử một Job mới xuất hiện nhưng Pod chưa chạy:

```bash
kubectl get jobs -n cronjob-lab -l lesson=cronjob-deadline -o wide
kubectl get pods -n cronjob-lab -l lesson=cronjob-deadline -o wide
kubectl get events -n cronjob-lab \
  --sort-by=.metadata.creationTimestamp

kubectl describe job JOB_NAME -n cronjob-lab
kubectl describe pod POD_NAME -n cronjob-lab
```

Đối chiếu image pull, resource quota, `FailedScheduling`, PVC, network và container exit code. `startingDeadlineSeconds` **không can thiệp** vào việc Pod được tạo sau khi Job đã tồn tại.

### 8.7. Dọn lab an toàn

Trước khi cleanup, suspend để không tạo Job mới giữa các thao tác:

```bash
kubectl patch cronjob deadline-demo -n cronjob-lab \
  --type=merge -p '{"spec":{"suspend":true}}'

kubectl delete cronjob deadline-demo -n cronjob-lab
kubectl get jobs,pods -n cronjob-lab
```

Theo propagation policy và trạng thái garbage collection, các Job/Pod con có thể bị dọn cùng CronJob hoặc cần kiểm tra lại. **Không dùng `kubectl delete jobs --all` trong namespace dùng chung.**

Chỉ nếu namespace `cronjob-lab` do bạn tạo riêng và chắc chắn không chứa dữ liệu cần giữ:

```bash
kubectl delete namespace cronjob-lab
```

Xóa namespace xóa **mọi tài nguyên namespaced trong đó**; không chạy lệnh này trên namespace của team khác.

## 9. Lệnh vận hành và cách đọc tín hiệu

### 9.1. Kiểm tra liệu lịch bị lỡ hay Job bị lỗi

```bash
kubectl get cronjob NAME -n NAMESPACE -o yaml
kubectl describe cronjob NAME -n NAMESPACE
kubectl get jobs -n NAMESPACE --sort-by=.metadata.creationTimestamp
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

Nếu **không có Job mới**:

- `suspend=true`?
- `startingDeadlineSeconds` quá ngắn?
- Job trước còn active với `Forbid`?
- Cron expression và `timeZone` đúng?
- Controller-manager có xử lý lịch và API có khả dụng?
- Có dấu hiệu quá 100 missed schedules?

Nếu **đã có Job nhưng không hoàn thành**:

- `Job.status.conditions` là `Complete` hay `Failed`?
- `backoffLimit` và `activeDeadlineSeconds` đang tác động?
- Pod có `Pending`, `ImagePullBackOff`, `CrashLoopBackOff` hay thiếu quyền?
- ResourceQuota, node scheduling, mount volume, CNI hoặc Secret có lỗi?

Đây là **hai nhóm sự cố khác nhau**; thay `startingDeadlineSeconds` để sửa nhóm thứ hai thường vô ích.

### 9.2. Tự tạo Job để thử template

Khi cần kiểm tra riêng template mà không đợi tới mốc cron, có thể tạo một Job thủ công:

```bash
kubectl create job template-check-001 \
  --from=cronjob/deadline-demo -n cronjob-lab

kubectl wait --for=condition=Complete job/template-check-001 \
  -n cronjob-lab --timeout=120s
kubectl logs -n cronjob-lab job/template-check-001
```

Lệnh này tạo **một Job mới theo template**, không phải bằng chứng scheduler đã kích hoạt đúng lịch cũ; nó cũng **không được ngăn chỉ vì CronJob đang suspend**. Đừng dùng nó để thử một CronJob thực hiện thanh toán hoặc gửi thông báo thật nếu không có cơ chế dry-run/isolated data. Đặt tên Job duy nhất và dọn đúng Job lab sau khi thử:

```bash
kubectl delete job template-check-001 -n cronjob-lab
```

Nếu Job thủ công thành công nhưng CronJob không tạo Job theo lịch, trọng tâm điều tra nằm ở schedule, timezone, suspend, deadline, concurrency và controller. Nếu Job thủ công cũng thất bại, kiểm tra application template/Pod trước.

### 9.3. Diễn giải Events thận trọng

Events có thể cho biết một lần tạo Job bị từ chối, không tạo đúng lịch hoặc Job/Pod lỗi. Tuy nhiên Events **không phải nhật ký audit vĩnh viễn**: chúng có thời hạn lưu, có thể bị gộp hoặc bị dọn. Đối với một CronJob có yêu cầu tuân thủ cao, nên phát metric/log bền vững cho:

- Thời điểm theo lịch và thời điểm bắt đầu thực tế.
- Mã định danh nghiệp vụ cho kỳ xử lý.
- Kết quả Job, retry và số bản ghi đã xử lý.
- Cảnh báo “không có kỳ chạy thành công đúng hạn”, không chỉ cảnh báo Pod crash.

## 10. Những ngộ nhận dễ gây sự cố

| Ngộ nhận | Thực tế | Cách xác minh |
| --- | --- | --- |
| “`startingDeadlineSeconds: 120` nghĩa là Job chạy tối đa 2 phút.” | Đây là hạn **bắt đầu trễ** theo lịch; giới hạn chạy là `activeDeadlineSeconds` trong Job. | Đọc cả CronJob và Job spec |
| “Suspend CronJob sẽ dừng Job đang chạy.” | `suspend` chỉ ngừng tạo Job mới theo lịch. | `kubectl get jobs,pods` sau khi suspend |
| “Resume sẽ luôn bắt đầu ở mốc tương lai, bỏ qua lịch cũ.” | Lịch cũ có thể được xét và có Job bù, nhất là khi không deadline. | Quan sát thời điểm Job mới, deadline và Events |
| “Không có deadline thì mọi lịch lỡ chắc chắn chạy đủ.” | Có giới hạn 100 missed schedules và không có bảo đảm exactly-once. | Controller status/Events, số Job và log ứng dụng |
| “Forbid bảo đảm một công việc toàn hệ thống chạy duy nhất.” | Chỉ hạn chế overlap giữa Job **cùng CronJob**; không khóa các CronJob khác. | Xem các CronJob và khóa nghiệp vụ |
| “Replace chỉ bỏ qua lịch cũ.” | Nó có thể **chấm dứt Job đang chạy** để tạo Job mới. | Quan sát active Jobs, termination và data effects |
| “`kubectl get cronjob` hiển thị LAST SCHEDULE mới là task đã thành công.” | Lịch đã được schedule khác với Job thành công. | Kiểm tra `status.lastSuccessfulTime` và Job conditions |
| “History limit xóa lịch chưa được chạy.” | History limit chỉ kiểm soát số Job hoàn tất/thất bại được giữ. | Đọc `successfulJobsHistoryLimit` và `failedJobsHistoryLimit` |
| “Job thủ công thành công thì CronJob chắc chạy đúng giờ.” | Job thủ công chỉ thử template, không thử lịch/controller. | Quan sát scheduled timestamp, Jobs theo lịch và Events |
| “Tăng deadline sửa Pod Pending.” | Job đã tạo vẫn có thể Pending do scheduler/CSI/CNI/quota. | `kubectl describe job/pod` và Events |

## 11. Chiến lược an toàn theo loại workload

### 11.1. Công việc gửi báo cáo có thể bỏ lịch cũ

Ví dụ dashboard tổng hợp báo cáo thời gian gần nhất và dữ liệu cũ không còn giá trị: chọn deadline vừa phải để tránh chạy nhiều kỳ cũ sau sự cố. Thiết kế ứng dụng biết rõ kỳ dữ liệu, và cảnh báo nếu kỳ báo cáo hiện tại không được xử lý.

Không nên chỉ dựa vào tên Job hay giờ Pod bắt đầu; hãy tính kỳ báo cáo theo **scheduled time**, rồi kiểm tra dữ liệu cần xử lý.

### 11.2. Công việc tài chính không được xử lý hai lần

Không một giá trị `concurrencyPolicy` hay `startingDeadlineSeconds` nào đủ để đảm bảo giao dịch chỉ được ghi một lần. Nên có:

1. Khóa hoặc unique constraint cho **kỳ thanh toán/mã tác vụ**.
2. Idempotency key tồn tại trong database hoặc hệ thống đích.
3. Job có thể retry và tiếp tục từ checkpoint.
4. Quy trình đối soát các kỳ còn thiếu.
5. Backfill riêng có phê duyệt, giới hạn rate và audit.

Nếu suspend để bảo trì, trước khi resume phải quyết định từng kỳ lịch bị lỡ được **bỏ**, **chạy lại một lần** hay **được bù bằng logic nghiệp vụ khác**.

### 11.3. ETL hoặc backup kéo dài hơn chu kỳ schedule

Với ETL hoặc backup hàng giờ có thể chạy hơn một giờ:

- `Allow` dễ tạo chồng lấn và tranh storage/lock.
- `Forbid` bỏ lỡ lịch khi Job trước chưa hoàn thành.
- `Replace` có thể hủy tác vụ ở giữa backup/đồng bộ, tạo dữ liệu không nhất quán.

Giải pháp không nhất thiết là thay concurrencyPolicy: có thể điều chỉnh schedule, cải thiện hiệu năng, chia nhỏ batch hoặc đưa công việc vào queue có coordinator riêng. Nếu một bản backup không thể bị ngắt, cần thiết kế checkpoint và đảm bảo bảo vệ dữ liệu độc lập với CronJob.

### 11.4. Tạm dừng để bảo trì cluster

Khi có maintenance window:

1. Liệt kê CronJob chịu ảnh hưởng, owner, lịch, deadline và job active.
2. Suspend CronJob **trước** cửa sổ bảo trì nếu đã được phép.
3. Theo dõi Job đang chạy đến khi kết thúc hoặc thực hiện dừng có kiểm soát theo runbook **riêng**.
4. Kiểm tra control plane, storage, network và image registry đã hoạt động bình thường sau bảo trì.
5. Quyết định backlog sẽ bỏ hay chạy bù, điều chỉnh deadline/phiên bản CronJob theo chính sách.
6. Resume có kiểm soát rồi đối chiếu kết quả các Job mới, tránh tăng tải đột ngột.

## 12. Checklist trước khi sửa deadline, suspend hoặc resume

- [ ] Đã kiểm tra `kubectl config current-context` và namespace; không thao tác nhầm CronJob production.
- [ ] Hiểu lịch, múi giờ và thay đổi DST nếu sử dụng múi giờ địa phương.
- [ ] Biết Job điển hình chạy bao lâu, có idempotent và có side effect quan trọng không.
- [ ] Đã phân biệt `startingDeadlineSeconds` với `activeDeadlineSeconds` và `backoffLimit`.
- [ ] Đã kiểm tra `concurrencyPolicy`; hiểu Forbid tạo missed schedules và Replace có thể chấm dứt Job.
- [ ] Trước khi suspend, đã xem Job hiện còn active; không kỳ vọng Job cũ tự dừng.
- [ ] Trước khi resume, đã đánh giá lịch bị lỡ, cửa sổ deadline, khả năng catch-up và giới hạn hơn 100 lần lỡ.
- [ ] Có kế hoạch giới hạn tải nếu nhiều Job có thể được tạo sau sự cố.
- [ ] Có idempotency key, transaction boundary, khóa hoặc checkpoint nếu workload xử lý dữ liệu nhạy cảm.
- [ ] Đã kiểm tra resource quota, node capacity, registry, RBAC, CNI/CSI và dependency của Pod.
- [ ] Có metric/alert cho Job không chạy đúng kỳ và Job chạy thất bại; không chỉ dựa vào Events ngắn hạn.
- [ ] Thay đổi đã được đồng bộ với source of truth GitOps/Helm để tránh bị ghi đè.

## 13. Câu hỏi tự kiểm tra

1. CronJob có tự tạo Pod trực tiếp không? Mối quan hệ CronJob–Job–Pod là gì?
2. Khi một lịch dự kiến 10:00, Job được tạo 10:01:20 và `startingDeadlineSeconds=90`, xét riêng deadline thì lần này còn hợp lệ không?
3. Với một Job đã tồn tại nhưng Pod `Pending` do không đủ CPU, thay `startingDeadlineSeconds` có giải quyết sự cố không?
4. Vì sao đặt `startingDeadlineSeconds=5` có thể khiến lịch bị bỏ dù controller bình thường?
5. `concurrencyPolicy: Forbid` ảnh hưởng thế nào khi Job trước chạy lâu hơn khoảng cách hai lịch?
6. `Replace` có phù hợp với Job sao lưu không thể bị gián đoạn không? Vì sao?
7. Khi `suspend=true`, Job đã chạy trước đó có tự bị xóa/chấm dứt không?
8. Vì sao resume một CronJob không deadline sau nhiều giờ có thể gây chạy bù bất ngờ hoặc bị ngưỡng missed schedules tác động?
9. Vì sao giới hạn 100 missed schedules không phải chính sách “chạy bù 100 Jobs”?
10. `status.lastScheduleTime` và `status.lastSuccessfulTime` trả lời hai câu hỏi khác nhau thế nào?
11. Nếu muốn không bao giờ xử lý hai lần một kỳ hóa đơn, nên làm gì ngoài cấu hình CronJob?
12. Annotation `batch.kubernetes.io/cronjob-scheduled-timestamp` giúp điều tra điều gì và có bắt buộc tồn tại trên mọi phiên bản không?
13. Vì sao Job tạo thủ công từ template có thể hoàn thành trong khi CronJob bị suspend?
14. `successfulJobsHistoryLimit` có thay đổi số lịch bị lỡ hay giới hạn deadline không?

**Gợi ý trả lời:** (1) CronJob tạo Job, Job tạo/quản lý Pod; (2) có, trễ 80 giây trong hạn 90; (3) không, phải điều tra scheduling/Pod; (4) controller reconcile không chính xác từng giây; (5) lịch mới khi Job trước còn active được coi là missed; (6) thường không nếu chưa có checkpoint/khả năng hủy an toàn; (7) không; (8) backlog có thể được xét lại, hoặc gặp ngưỡng trên 100; (9) ngưỡng bảo vệ khi đếm lịch bị lỡ; (10) đã schedule so với hoàn thành thành công; (11) idempotency key, unique constraint, checkpoint/đối soát; (12) so thời điểm dự kiến với creation, không phải mọi phiên bản đều có; (13) suspend chỉ chặn lịch tự động; (14) không, chỉ là giới hạn giữ Job history.

## Tổng kết

CronJob không bảo đảm thời điểm tạo Job chính xác tuyệt đối và **không đảm bảo exactly-once**. `startingDeadlineSeconds` giới hạn **độ trễ cho phép để khởi tạo Job theo lịch**, còn `activeDeadlineSeconds` giới hạn **thời gian thực thi Job**. Khi controller bận hoặc mất kết nối, `concurrencyPolicy: Forbid` chặn một lần chạy hay `suspend=true`, các mốc lịch có thể trở thành **missed schedules**.

Việc bỏ suspend có thể khiến controller xét những lịch bị lỡ còn hợp lệ; với deadline dài hoặc không có deadline còn có nguy cơ backlog lớn và ngưỡng **hơn 100 lần bị lỡ**. Vì vậy, đừng coi `suspend/resume` là cách “xóa mọi lịch cũ” hay “chạy đủ mọi lịch cũ”. Trước mỗi thay đổi, hãy xác định kỳ nào thực sự cần xử lý, chọn deadline/concurrency theo nhu cầu, xây dựng task idempotent, theo dõi CronJob–Job–Pod bằng `kubectl` và duy trì runbook backfill/khôi phục có kiểm soát.
