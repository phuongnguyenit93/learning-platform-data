# ConcurrencyPolicy và ảnh hưởng khi các lần chạy chồng nhau

Một CronJob Kubernetes có thể khởi tạo Job theo lịch, ví dụ cứ mỗi phút chạy một tác vụ đồng bộ dữ liệu. Nhưng chuyện gì xảy ra nếu **tác vụ mất 95 giây** trong khi lịch lặp lại sau **60 giây**? Lần chạy mới có được bắt đầu dù lần trước chưa xong? Lần mới phải chờ, bị bỏ qua, hay thay thế lần cũ? Đây chính là vấn đề mà trường **`spec.concurrencyPolicy`** của CronJob giải quyết.

Việc lựa chọn chính sách không chỉ ảnh hưởng số Pod cùng chạy. Nó còn quyết định mức sử dụng CPU/RAM, áp lực lên database/API, khả năng xử lý trùng dữ liệu, thời gian hoàn tất batch, độ chính xác của lịch và cách khôi phục khi gặp sự cố. Một lựa chọn sai có thể khiến hàng loạt Job cùng ghi vào một bảng dữ liệu hoặc khiến tác vụ chưa hoàn thành liên tục bị dừng.

Bài thuộc chương **Job và CronJob** trong mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Mục tiêu là hiểu sự phối hợp giữa controller, Pod, scheduler, tài nguyên node, RBAC, lưu trữ và monitoring để triển khai, giám sát và khắc phục sự cố workload theo nguyên tắc **trạng thái mong muốn và vận hành an toàn**.

Sau bài học, bạn có thể:

- Phân biệt chính xác ba giá trị `Allow`, `Forbid`, `Replace` và giá trị mặc định.
- Dự đoán tác động khi thời lượng Job dài hơn khoảng lặp của CronJob.
- Giải thích **phạm vi giới hạn** của concurrency policy: chỉ những Job do **cùng một CronJob** tạo ra.
- Phân biệt chồng lấn **giữa các Job** với song song **bên trong một Job**, retry, deadline và lượt chạy bị lỡ.
- Triển khai lab quan sát cả ba chính sách, kiểm tra Jobs/Pods/Events/logs và xử lý hiện tượng bỏ lịch hoặc thay thế Job.
- Thiết kế tác vụ an toàn với idempotency, transaction/lock, checkpoint, retry/backoff, giới hạn tài nguyên và giám sát.

## 1. CronJob tạo Job, Job quản lý Pod

**CronJob** lưu lịch chạy dưới dạng biểu thức cron và **Job template**. Đến thời điểm controller xử lý lịch, CronJob controller có thể tạo một đối tượng **Job** mới. Sau đó Job controller quản lý Pod để thực hiện công việc đến khi đạt số lần hoàn tất yêu cầu hoặc bị đánh dấu thất bại.

```mermaid
flowchart TB
    S["CronJob: schedule + concurrencyPolicy + jobTemplate"] --> C["CronJob controller"]
    C -->|"Thời điểm lịch T1"| J1["Job cho T1"]
    C -->|"Thời điểm lịch T2, nếu policy cho phép"| J2["Job cho T2"]
    J1 --> JC1["Job controller"]
    J2 --> JC2["Job controller"]
    JC1 --> P1["Pod / container tác vụ T1"]
    JC2 --> P2["Pod / container tác vụ T2"]
    P1 --> SYS["Hệ thống ngoài: DB, queue, API, storage"]
    P2 --> SYS
```

Khi hai Job khác nhau cùng tồn tại ở trạng thái chưa hoàn thành, chúng có thể dùng tài nguyên node và tác động vào **cùng dữ liệu**. Concurrency policy kiểm soát **việc tạo hoặc thay thế Job thuộc cùng CronJob**, không can thiệp trực tiếp vào giao dịch nghiệp vụ bên trong container.

Ví dụ quy trình:

```text
12:00  CronJob tạo Job lần 1 ─────── chạy 95 giây ──> xong 12:01:35
12:01  Lịch yêu cầu tạo Job lần 2 (khi Job lần 1 vẫn đang chạy)
12:02  Lịch yêu cầu tạo Job lần 3
```

Câu hỏi tại `12:01` là: **cho phép bắt đầu lần 2, bỏ qua lần 2, hay dừng lần 1 để thay bằng lần 2?**

### 1.1. Job khác Deployment ở mục tiêu vòng đời

| Đối tượng | Mục tiêu | Khi process kết thúc thành công |
| --- | --- | --- |
| `Deployment` | Duy trì Pod phục vụ lâu dài | Controller muốn tiếp tục duy trì số replica mong muốn |
| `Job` | Hoàn thành một lượng công việc hữu hạn | Được ghi nhận hoàn tất khi đạt `completions`; không cần Pod sống mãi |
| `CronJob` | Tạo các Job theo lịch | Tiếp tục chờ lần lịch tiếp theo dù Job cũ đã hoàn thành |

Một CronJob không tự biến thành một Job duy nhất chạy lặp vô hạn. **Mỗi lần được lên lịch và thực thi hợp lệ có thể tạo đối tượng Job riêng** cùng các Pod riêng, vì vậy cần kiểm soát chồng lấn và thời gian lưu lịch sử.

## 2. Trường `concurrencyPolicy` và ba giá trị

Trường được khai báo tại **`CronJob.spec.concurrencyPolicy`**, không nằm dưới `jobTemplate.spec`, `Job.spec` hay `Pod.spec`:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: report-scheduler
spec:
  schedule: "*/5 * * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: busybox:1.36
              command: ["/bin/sh", "-c"]
              args: ["echo 'Run report'; sleep 15"]
```

Đây là manifest **minh họa chạy mỗi năm phút**; ở cluster hỗ trợ `spec.timeZone`, lịch được diễn giải theo múi giờ `Etc/UTC`. Khi thiếu `timeZone`, lịch sử dụng múi giờ của CronJob controller. Hãy xác định múi giờ rõ ràng để tránh sự cố đổi DST/múi giờ giữa môi trường.

| Chính sách | Hành động khi lịch mới đến nhưng Job của **cùng CronJob** vẫn đang chạy | Đánh đổi |
| --- | --- | --- |
| **`Allow`** | Vẫn cho phép tạo Job mới | Giữ nhịp lịch nhưng có thể chạy chồng, tiêu thụ thêm tài nguyên và gây tranh chấp |
| **`Forbid`** | Không tạo Job cho lượt lịch đó khi còn Job trước đang active | Tránh chồng lấn do cùng CronJob nhưng **bỏ lỡ** một số lượt; không có hàng đợi FIFO mặc định |
| **`Replace`** | Yêu cầu xóa Job đang active thuộc CronJob và tạo Job cho lượt mới | Ưu tiên lần mới; tác vụ trước có thể bị cắt dở, gây rủi ro dữ liệu |

**Mặc định** là `Allow` nếu không khai báo trường này. Giá trị phân biệt chữ hoa/chữ thường: dùng `Allow`, `Forbid` hoặc `Replace` đúng như schema.

### 2.1. Đơn vị được kiểm soát là Job, không phải request hoặc process

Chính sách không nói “mỗi lúc chỉ có tối đa một container trong cả cluster”. Nó xem xét **các Job do chính CronJob đó quản lý**. Mỗi Job còn có thể tạo nhiều Pod, retry hoặc thực hiện công việc phức tạp theo `parallelism`/`completions`.

Một Job chưa kết thúc có thể là **active** dù Pod đang Pending, bị retry hoặc chưa xử lý request nào. “Active Job” vì thế không đồng nghĩa “đang có một container chạy hữu ích”.

## 3. Minh họa trên trục thời gian: công việc 95 giây, lịch mỗi phút

Giả sử:

- CronJob được định lịch mỗi phút: `* * * * *`.
- Mỗi Job bình thường cần khoảng **95 giây** để hoàn thành.
- Không có lỗi image pull, scheduling, retry hay thay đổi thời gian đột biến.
- Các mốc dưới đây là **mô phỏng lý tưởng**, không phải giờ controller được bảo đảm thực thi chính xác.

### 3.1. `Allow`: các lần chạy chồng nhau

```text
Phút       00        01        02        03
Lịch       |         |         |         |
Job A      [================]             (95 giây)
Job B                [================]
Job C                          [================]

Ở phút 01: Job A chưa xong, Job B vẫn được tạo.
```

Với `Allow`, số Job đang hoạt động có thể tăng khi tác vụ lâu hơn chu kỳ. Trường hợp tác vụ mất 10 phút và lịch mỗi phút, có thể hình thành nhiều Job chồng lấn, tùy thời gian chạy và điều kiện cluster.

**Thích hợp khi:** các lần chạy thực sự độc lập (ví dụ xử lý những phần dữ liệu không trùng, hoặc mỗi lần dùng một partition/time window riêng), hạ tầng đủ capacity và công việc được thiết kế an toàn khi chạy đồng thời.

**Nguy cơ:** nếu mọi lần đều chạy “đọc toàn bộ đơn hàng chưa xử lý rồi gửi email”, hai Job có thể chọn cùng đơn hàng và gửi trùng. Kubernetes không tự giải quyết race condition đó.

### 3.2. `Forbid`: bỏ lịch mới khi lần trước còn active

```text
Phút       00        01        02        03
Lịch       |         |         |         |
Job A      [================]             (xong sau phút 01)
Lượt 01              X  BỎ QUA
Job B                          [================]
Lượt 03                                    X (nếu Job B chưa xong)
```

Ở `12:01`, Job của `12:00` chưa hoàn thành nên CronJob **không tạo Job mới ngay lúc đó**. Khi tới lượt `12:02`, nếu đã hết Job active, controller có thể tạo Job mới theo lịch.

**Không được diễn giải `Forbid` là một hàng đợi tuần tự tự động xử lý đủ mọi lượt.** Một số lượt lịch có thể bị mất. Cơ chế xử lý missed schedule còn phụ thuộc `startingDeadlineSeconds`, trạng thái controller và thời điểm controller có cơ hội reconcile; không dựa vào `Forbid` để bảo đảm xử lý 100% lịch.

**Thích hợp khi:** công việc không nên chạy đồng thời với chính nó, chấp nhận bỏ những chu kỳ trùng lấn và chỉ cần xử lý một bản tổng hợp mới nhất trong lần chạy tiếp theo.

**Nguy cơ:** công việc mất quá lâu hoặc treo có thể làm **nhiều lượt liên tiếp bị bỏ qua**. Cần timeout/deadline, cảnh báo và cơ chế phục hồi.

### 3.3. `Replace`: thay Job cũ bằng lượt mới

```text
Phút       00        01        02        03
Lịch       |         |         |         |
Job A      [========X]                     (bị yêu cầu dừng ở phút 01)
Job B                [========X]           (bị yêu cầu dừng ở phút 02)
Job C                          [========X]
```

Khi lịch mới đến, controller yêu cầu **xóa những Job đang active thuộc CronJob đó** và tạo Job mới. Với ví dụ Job cần 95 giây nhưng mỗi phút lại bị thay, **không lần nào có đủ thời gian hoàn tất** nếu điều kiện không thay đổi.

**Quan trọng:** xóa Job/Pod là hoạt động bất đồng bộ; container có thể cần thời gian `terminationGracePeriodSeconds` để thoát, controller/dataplane có độ trễ. `Replace` **không phải distributed lock bảo đảm tuyệt đối không có hai process cùng tồn tại dù chỉ trong thoáng chốc**. Không được dùng nó thay cho cơ chế khóa/transaction khi yêu cầu loại trừ đồng thời nghiêm ngặt.

**Thích hợp khi:** công việc có thể hủy, không để lại tác dụng phụ không thể phục hồi và người vận hành chỉ cần kết quả phản ánh trạng thái **gần nhất**; ví dụ tính toán cache có thể bỏ giữa chừng và làm lại.

**Nguy cơ:** công việc đang ghi file, gửi thanh toán hoặc migration DB bị cắt dở có thể gây dữ liệu không nhất quán. Tác vụ dài hơn chu kỳ sẽ khó hoàn tất nếu luôn bị thay.

## 4. Phạm vi của concurrency policy: những gì nó KHÔNG ngăn

Đây là giới hạn dễ bị bỏ qua nhất khi vận hành CronJob:

| Tình huống | `concurrencyPolicy: Forbid` của CronJob A có ngăn được không? | Giải thích |
| --- | --- | --- |
| Hai lượt lịch được CronJob A tạo, lượt cũ chưa hoàn thành | **Có, tại cơ chế lập lịch của A** | Đây là phạm vi trực tiếp của policy |
| CronJob B chạy cùng lệnh, cùng DB với CronJob A | **Không** | Hai CronJob có vòng điều khiển độc lập |
| Người dùng tạo một Job thủ công từ template của CronJob | **Không nên giả định được ngăn** | Job chạy thủ công thường không thuộc vòng kiểm soát lịch/concurrency của CronJob đó |
| Một Job của A có `parallelism: 3` tạo nhiều Pod | **Không** | Đây là mức song song bên **trong một Job** |
| Job đã chạy nhưng container tự mở nhiều thread | **Không** | Kubernetes không quản lý số thread nghiệp vụ bên trong process |
| Một replica ở cluster khác cũng chạy cùng lịch | **Không** | Concurrency policy chỉ nằm trong cluster/CronJob hiện tại |
| Hai hệ thống bên ngoài cùng ghi dữ liệu mà Job đang dùng | **Không** | Cần transaction, lock hoặc giao thức phối hợp ở tầng dữ liệu |

Nếu yêu cầu nghiệp vụ là **chỉ một tác vụ toàn hệ thống được quyền cập nhật bảng X**, `Forbid` chỉ là lớp phòng thủ ở lịch, **không đủ làm cơ chế mutual exclusion tuyệt đối**. Cần cân nhắc:

- Transaction/unique constraint/idempotency key tại database.
- Distributed lease/lock có cơ chế hết hạn và nhận diện chủ sở hữu, nếu thực sự cần.
- Hàng đợi công việc có một consumer group hoặc phân vùng để hạn chế tranh chấp.
- Thiết kế theo batch window, checkpoint và xác nhận completion có thể khôi phục.

### 4.1. `parallelism` và `completions` của Job là cơ chế khác

```yaml
jobTemplate:
  spec:
    parallelism: 3
    completions: 6
    template:
      spec:
        restartPolicy: Never
        containers:
          - name: worker
            image: registry.example.com/team/batch-worker:1.0.0
```

Mảnh YAML trên dùng image giả định và chưa có executable thực. Ý nghĩa:

- `parallelism: 3`: Job có thể duy trì tối đa khoảng ba Pod active thực thi công việc của **chính Job đó** theo controller, phụ thuộc scheduling/tài nguyên.
- `completions: 6`: Job cần đủ sáu lần hoàn tất thành công theo ngữ nghĩa Job.
- `concurrencyPolicy` của **CronJob** quyết định có tạo **Job tiếp theo** trong khi Job này chưa kết thúc, không thay thế chính sách song song nội bộ.

**Ví dụ hệ quả:** CronJob `Allow` chạy mỗi phút, mỗi Job có `parallelism: 3` và ba lần lịch đều còn active → nhiều Pod có thể chạy đồng thời trên cluster. Ngược lại, `Forbid` không ngăn ba Pod cùng lúc **trong một Job** nếu Job template cho phép.

## 5. Tương tác với lịch, deadline, retry và trạng thái tạm dừng

`concurrencyPolicy` chỉ là một phần trong quyết định tạo/khởi chạy công việc.

### 5.1. `schedule`, `timeZone` và độ chính xác thời điểm

CronJob dùng biểu thức cron có **độ phân giải phút**, chẳng hạn:

```yaml
schedule: "*/5 * * * *"
timeZone: "Etc/UTC"
```

Lịch trên có nghĩa là mỗi năm phút theo UTC. `timeZone` được hỗ trợ trên các phiên bản Kubernetes phù hợp; nếu API server từ chối, cần kiểm tra phiên bản/schema cluster và xử lý theo chính sách môi trường, không tự giả định mọi cluster đều giống nhau.

CronJob controller reconcile theo chu kỳ, chịu ảnh hưởng API server, control plane và khả năng scheduling. Vì vậy **Job không bảo đảm bắt đầu chính xác ở giây 00**. Một lịch chạy cũng có thể bị bỏ lỡ hoặc trong những trường hợp hiếm được tạo hơn một Job. **Thiết kế tác vụ có tính idempotent** và ghi rõ cửa sổ dữ liệu cần xử lý là yêu cầu quan trọng.

### 5.2. `startingDeadlineSeconds`: giới hạn việc bắt đầu muộn

Khi controller bị gián đoạn hoặc một lượt lịch không thể được thực thi đúng lúc, `startingDeadlineSeconds` quy định **cửa sổ thời gian còn được phép bắt đầu Job muộn** tính từ thời điểm lịch.

```yaml
spec:
  schedule: "*/5 * * * *"
  startingDeadlineSeconds: 120
```

Trong ví dụ, một lượt lịch đã trễ quá 120 giây không còn đủ điều kiện được bắt đầu theo deadline đó. Giá trị quá nhỏ so với chu kỳ kiểm tra của controller có thể khiến lượt lịch bị bỏ qua ngay cả khi cluster không gặp lỗi nghiêm trọng; đặc biệt các giá trị dưới khoảng 10 giây thường không phù hợp với cơ chế kiểm tra của controller.

Với `Forbid`, những lượt không tạo được Job vì lần cũ còn active có thể được tính là **missed schedule** và được đánh giá theo `startingDeadlineSeconds`. Đừng suy đoán controller sẽ xếp hàng tất cả lượt missed theo thứ tự rồi chạy bù; hành vi còn phụ thuộc deadline và cách reconcile.

### 5.3. `suspend` không phải `Forbid`

```yaml
spec:
  suspend: true
```

- `suspend: true` làm CronJob **tạm ngừng tạo Job mới từ các lượt lịch tương lai**, nhưng **không tự chấm dứt những Job đã tạo và đang chạy**.
- `Forbid` không tạm ngừng toàn bộ lịch; nó chỉ bỏ lượt khi có Job trước còn active.
- Khi đổi `suspend` từ `true` về `false`, những lịch bị lỡ có thể được xem xét tạo bù theo cơ chế controller/deadline; cần đặc biệt thận trọng khi không đặt `startingDeadlineSeconds`, tránh bất ngờ tạo nhiều công việc.

Do đó, nếu vận hành cần đóng lịch trước bảo trì, có thể dùng `suspend`, đồng thời kiểm tra Job hiện hữu; không dùng `Forbid` thay cho quy trình pause rõ ràng.

### 5.4. Retry/`backoffLimit` không phải một lần lịch mới

Một **Job** có thể tạo Pod khác để thử lại khi tác vụ lỗi. `backoffLimit` giới hạn số lần retry theo ngữ nghĩa Job; `restartPolicy` tại Pod template có thể là `Never` hoặc `OnFailure` (không dùng `Always` cho Job Pod).

```yaml
jobTemplate:
  spec:
    backoffLimit: 2
    activeDeadlineSeconds: 300
    template:
      spec:
        restartPolicy: Never
```

Ví dụ trên là **mảnh manifest**, chưa chứa container. Nó minh họa:

- `backoffLimit: 2`: cấu hình số lần thất bại/retry có thể được Job controller quản lý trước khi đánh dấu Job thất bại, theo quy tắc triển khai và Pod failure policy nếu có.
- `activeDeadlineSeconds: 300`: đặt giới hạn khoảng thời gian Job được phép hoạt động kể từ khi bắt đầu, nhằm tránh công việc treo vô thời hạn.
- `restartPolicy: Never`: container lỗi không được kubelet restart lặp lại trong cùng Pod theo chính sách này; Job controller có thể tạo Pod thay thế theo backoff.

Một Job retry vẫn là **cùng một Job**; nó có thể tiếp tục được CronJob coi là chưa hoàn thành và ảnh hưởng `Forbid` hoặc `Replace`. Không nhầm retry của Job với lượt CronJob kế tiếp.

### 5.5. History limit và TTL chỉ là chính sách dọn dẹp

```yaml
spec:
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 1
```

Hai trường này giới hạn số Job đã hoàn thành/thất bại được giữ lại làm lịch sử. Job **đã hoàn thành** còn tồn tại dưới dạng object không đồng nghĩa Job đang active và **không tự chặn `Forbid`**.

`Job.spec.ttlSecondsAfterFinished` (khi được sử dụng trong Job template) có thể yêu cầu controller dọn Job sau khi hoàn tất. Dọn lịch sử giúp tránh object tích lũy nhưng **không giải quyết bài toán concurrency**, không xóa dấu vết tác dụng phụ tại database và có thể khiến log/Events khó truy xuất nếu chưa đẩy ra hệ thống tập trung.

## 6. Chi phí tài nguyên và tác động đến workload khác

Giả sử mỗi Pod batch yêu cầu `requests.cpu: 500m`, `requests.memory: 512Mi` và tác vụ mất 4 phút trong khi CronJob chạy mỗi phút.

| Trường hợp | Số Job active có thể hình thành khi ổn định, theo giả định lý tưởng | Ảnh hưởng |
| --- | --- | --- |
| `Allow` | Khoảng 4 lượt gần nhau (tùy thời lượng và controller) | CPU/memory requests nhân lên, DB/API có thể bị tải đồng thời |
| `Forbid` | Một Job cùng CronJob tại một thời điểm | Bỏ những chu kỳ mới khi Job cũ còn active; tăng độ trễ kết quả |
| `Replace` | Controller hướng đến thay Job cũ bằng Job mới | Các Job 4 phút có thể liên tục bị ngắt trước khi hoàn tất |

Các con số là **minh họa**, không phải cam kết scheduling. Với `Allow` còn có thể tăng áp lực từ `parallelism` của từng Job. Khi capacity không đủ:

1. Pod có thể `Pending` do thiếu CPU/RAM hoặc quota.
2. Job bị kéo dài vì Pod không được schedule, làm tăng số lượt lịch trùng.
3. Nhiều Job tạo thêm Pod Pending, tăng áp lực control plane và khó giám sát.
4. Khi node autoscaler thêm node, số Pod được schedule có thể bùng lên cùng lúc, gây spike ở database hoặc dịch vụ bên ngoài.

**`concurrencyPolicy` không thay thế quota, resource requests/limits, capacity planning hoặc giới hạn rate đối với hệ thống ngoài cluster.** Một tác vụ `Forbid` với một Pod vẫn có thể gây lỗi do truy vấn database quá nặng.

### 6.1. Tranh chấp lock, deadlock và tài nguyên chia sẻ

Đồng thời nhiều Job có thể:

- Cùng ghi một object trên object storage và ghi đè dữ liệu của nhau.
- Đụng khóa bảng trong database, tăng lock wait và transaction timeout.
- Gửi trùng email/webhook do cùng lấy một danh sách nhiệm vụ.
- Tạo nhiều yêu cầu tới API bên ngoài, vượt rate limit.
- Đụng cùng đường PVC với access mode không hỗ trợ hoặc gây dữ liệu rác.

Nếu công việc thực sự phải diễn ra duy nhất một lần, hãy kết hợp key định danh lượt chạy, transaction và đánh dấu trạng thái xử lý ở nơi bền vững. Không dùng “số Job active = 1” làm bằng chứng nghiệp vụ hoàn tất đúng một lần.

## 7. Thực hành: quan sát ba chính sách với tác vụ 95 giây

Lab dùng một CronJob chạy mỗi phút, mỗi Job in log rồi `sleep 95`. Như vậy bạn có thể thấy `Allow` tạo Job chồng nhau, `Forbid` bỏ một số lượt và `Replace` yêu cầu dừng Job cũ. Thực hành này **không kết nối database, không ghi dữ liệu và không yêu cầu quyền cao trên node**.

**Điều kiện:** bạn có cluster thử nghiệm, `kubectl` truy cập đúng context, quyền tạo namespace/CronJob/Job/Pod, đọc logs/Events và node có thể tải image `busybox:1.36`. Không thực hiện trên namespace production. Vì CronJob chạy theo phút và controller bất đồng bộ, kết quả quan sát phụ thuộc thời điểm bắt đầu và sức khỏe cluster.

### 7.1. Chuẩn bị namespace riêng

```bash
kubectl config current-context
kubectl cluster-info

kubectl create namespace cron-concurrency-lab
kubectl auth can-i create cronjobs.batch -n cron-concurrency-lab
kubectl auth can-i list jobs.batch -n cron-concurrency-lab
kubectl auth can-i get pods/log -n cron-concurrency-lab
```

Nếu namespace `cron-concurrency-lab` đã tồn tại, kiểm tra ai sở hữu; dùng một namespace riêng khác nếu cần và thay tên nhất quán trong các lệnh. Không mặc định có quyền hoặc nên xóa một namespace mà người khác cũng dùng.

### 7.2. Manifest `cron-overlap.yaml`

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: overlap-demo
  labels:
    app: cron-overlap-demo
spec:
  schedule: "* * * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Allow
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 3
  jobTemplate:
    metadata:
      labels:
        app: cron-overlap-demo
    spec:
      backoffLimit: 0
      activeDeadlineSeconds: 180
      template:
        metadata:
          labels:
            app: cron-overlap-demo
        spec:
          restartPolicy: Never
          automountServiceAccountToken: false
          containers:
            - name: worker
              image: busybox:1.36
              imagePullPolicy: IfNotPresent
              command: ["/bin/sh", "-c"]
              args:
                - |
                  echo "START pod=$POD_NAME time=$(date -u +%H:%M:%S)"
                  sleep 95
                  echo "DONE pod=$POD_NAME time=$(date -u +%H:%M:%S)"
              env:
                - name: POD_NAME
                  valueFrom:
                    fieldRef:
                      fieldPath: metadata.name
              resources:
                requests:
                  cpu: 20m
                  memory: 16Mi
                limits:
                  cpu: 100m
                  memory: 64Mi
              securityContext:
                allowPrivilegeEscalation: false
                capabilities:
                  drop: ["ALL"]
```

**Giải thích lựa chọn:**

- `schedule: "* * * * *"` tạo cơ hội chạy ở mỗi phút; `timeZone` chọn UTC.
- `concurrencyPolicy: Allow` là bước đầu để chủ động quan sát Job chồng lấn.
- `sleep 95` dài hơn khoảng cách lịch 60 giây; nếu cluster khỏe, thường có lúc hai Job chưa xong.
- `backoffLimit: 0` tránh tạo nhiều retry khi một Pod thất bại trong lab, giúp quan sát rõ từng lượt.
- `activeDeadlineSeconds: 180` giới hạn Job bị treo quá lâu, nhưng không biến `Replace` thành cơ chế đảm bảo hoàn thành.
- `automountServiceAccountToken: false` và quyền container hạn chế phù hợp vì script không cần gọi Kubernetes API.
- `jobTemplate.metadata.labels` giúp lọc **Job**, còn `jobTemplate.spec.template.metadata.labels` giúp lọc **Pod** bằng cùng label.
- `successfulJobsHistoryLimit` và `failedJobsHistoryLimit` giữ một số Job để kiểm tra, nhưng Job cũ có thể được dọn dần theo controller.

Đây là bài tập quan sát cấu hình, không phải job xử lý dữ liệu thật. `date -u` chỉ để in thời gian từ container; thời gian này và lịch CronJob đều phụ thuộc đồng hồ/hệ thống, không nên dùng một mình để suy luận sự kiện ở cấp mili giây.

### 7.3. Dry-run và áp dụng

```bash
kubectl -n cron-concurrency-lab apply --dry-run=server -f cron-overlap.yaml
kubectl -n cron-concurrency-lab apply -f cron-overlap.yaml

kubectl -n cron-concurrency-lab get cronjob overlap-demo
kubectl -n cron-concurrency-lab describe cronjob overlap-demo
```

`--dry-run=server` có thể phát hiện lỗi schema/admission nhưng **không chứng minh** scheduler sẽ tạo Job đúng thời gian hoặc ứng dụng sẽ chạy thành công. Nếu cluster dùng Kubernetes cũ không hỗ trợ `timeZone`, cần kiểm tra API version và có thể bỏ trường đó trong bản thực hành thích hợp.

### 7.4. Quan sát `Allow`

```bash
# Xem các Job được CronJob tạo, với label của jobTemplate
kubectl -n cron-concurrency-lab get jobs \
  -l app=cron-overlap-demo -o wide

# Xem Pods, node và trạng thái; cập nhật theo thời gian
kubectl -n cron-concurrency-lab get pods \
  -l app=cron-overlap-demo -o wide

# Theo dõi Job mới; nhấn Ctrl+C để dừng
kubectl -n cron-concurrency-lab get jobs \
  -l app=cron-overlap-demo --watch
```

Sau khi CronJob chạy đủ các lượt lịch, dự kiến có thời điểm một Job mới xuất hiện trong khi Job trước vẫn active. Dừng `--watch` bằng Ctrl+C, lấy tên Job thật từ `kubectl get jobs` rồi xem:

```bash
# Thay TEN_JOB bằng tên lấy từ kết quả get jobs
kubectl -n cron-concurrency-lab describe job TEN_JOB
kubectl -n cron-concurrency-lab logs job/TEN_JOB
```

Log thành công của một Job tương tự:

```text
START pod=overlap-demo-... time=12:00:01
DONE pod=overlap-demo-... time=12:01:36
```

**Đây là đầu ra minh họa**, không phải log đã chạy trên cluster của bạn. Tên Job/Pod, thời điểm và số lượt thực tế sẽ khác nhau.

### 7.5. Chuyển sang `Forbid` và quan sát lượt bị bỏ

```bash
kubectl -n cron-concurrency-lab patch cronjob overlap-demo \
  --type=merge -p '{"spec":{"concurrencyPolicy":"Forbid"}}'

kubectl -n cron-concurrency-lab get cronjob overlap-demo \
  -o jsonpath='{.spec.concurrencyPolicy}{" active="}{.status.active[*].name}{" last="}{.status.lastScheduleTime}{"\n"}'

kubectl -n cron-concurrency-lab get jobs \
  -l app=cron-overlap-demo -o wide
kubectl -n cron-concurrency-lab describe cronjob overlap-demo
```

Việc đổi policy **không hủy ngay các Job đã được tạo dưới `Allow`**. Nếu trước lúc patch có nhiều Job chưa hoàn thành, CronJob có thể tiếp tục bị `Forbid` chặn tạo thêm đến khi các Job ấy kết thúc. Quan sát qua nhiều lượt lịch để có bằng chứng rõ.

Khi một lượt lịch đến mà Job trước còn active, bạn có thể thấy **không có Job mới cho lượt đó**; Events/`lastScheduleTime` và số Job giúp đối chiếu. **Không coi việc thiếu một Job ở đúng phút cụ thể là lỗi controller** trước khi kiểm tra lịch, timezone, policy và tình trạng trước đó.

### 7.6. Chuyển sang `Replace` và quan sát Job bị ngắt

```bash
kubectl -n cron-concurrency-lab patch cronjob overlap-demo \
  --type=merge -p '{"spec":{"concurrencyPolicy":"Replace"}}'

kubectl -n cron-concurrency-lab get cronjob overlap-demo
kubectl -n cron-concurrency-lab get jobs \
  -l app=cron-overlap-demo -o wide
kubectl -n cron-concurrency-lab get pods \
  -l app=cron-overlap-demo -o wide
kubectl -n cron-concurrency-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Ở lịch mỗi phút nhưng script thường chạy 95 giây, bạn có thể thấy Job trước bị yêu cầu xóa/thay thế khi lượt mới đến. Kết quả log có thể chỉ có dòng `START` mà **không có `DONE`**, vì process bị dừng trước khi hoàn thành.

**Không diễn giải `Replace` là bảo đảm “hủy và giải phóng khóa/transaction một cách nguyên tử”**. Với Pod đang termination, side effect bên ngoài có thể vẫn chưa kết thúc ngay; với ứng dụng production, phải có shutdown, cancellation và idempotency phù hợp.

### 7.7. Trở về `Allow` hoặc tạm dừng lịch

Sau khi quan sát xong, để tránh CronJob tiếp tục tạo tác vụ trong khi đang dọn:

```bash
# Ngừng lên lịch lượt mới; không tự dừng Job đã tồn tại
kubectl -n cron-concurrency-lab patch cronjob overlap-demo \
  --type=merge -p '{"spec":{"suspend":true}}'

kubectl -n cron-concurrency-lab get cronjob overlap-demo
kubectl -n cron-concurrency-lab get jobs -l app=cron-overlap-demo
```

Nếu muốn so sánh lại `Allow` sau khi hoàn tất bài tập, có thể đặt `concurrencyPolicy: Allow` và `suspend: false` trong một đợt thay đổi có chủ đích. Lưu ý **unsuspend** có thể dẫn tới đánh giá các lượt missed, nhất là khi không cấu hình `startingDeadlineSeconds`; nên chỉ mở lại lịch trong môi trường được kiểm soát.

### 7.8. Dọn dẹp an toàn

Trước tiên chỉ xóa đúng CronJob bài tập:

```bash
kubectl -n cron-concurrency-lab delete cronjob overlap-demo
```

Xóa CronJob theo mặc định có thể khiến các Job con/Pod do nó quản lý bị xóa theo cơ chế phụ thuộc/garbage collection, nhưng việc dọn dẹp là **bất đồng bộ**. Kiểm tra:

```bash
kubectl -n cron-concurrency-lab get jobs -l app=cron-overlap-demo
kubectl -n cron-concurrency-lab get pods -l app=cron-overlap-demo
```

Chỉ xóa namespace nếu **chính bạn tạo riêng** cho lab và đã xác nhận không có tài nguyên/dữ liệu khác:

```bash
kubectl delete namespace cron-concurrency-lab
```

Không chạy tác vụ `Replace` hoặc xóa namespace trên cluster chia sẻ nếu CronJob thực hiện công việc dữ liệu quan trọng.

## 8. Phân tích một hệ thống thật: tổng hợp báo cáo và gửi email

Giả sử tổ chức có CronJob tạo báo cáo doanh số mỗi 10 phút. Một lượt chạy có thể mất từ 2 đến 15 phút tùy lượng dữ liệu.

### 8.1. Nếu chọn `Allow`

Ưu điểm là mọi lượt được controller cho phép tạo theo lịch khi điều kiện bình thường. Nhưng có nguy cơ:

- Hai Job cùng đọc dữ liệu của cùng kỳ báo cáo và tạo hai bản kết quả giống nhau.
- Cả hai cùng gửi email cho một danh sách, khiến khách hàng nhận trùng.
- Chồng lấn tạo tải CPU/DB lớn, làm **mọi Job chạy lâu hơn** và càng dễ chồng lấn.

Nếu cần `Allow`, mỗi lượt nên xác định **processing window** riêng (ví dụ thời điểm từ–đến), ghi kết quả theo khóa duy nhất và dùng idempotency key để tránh gửi trùng.

### 8.2. Nếu chọn `Forbid`

Một lượt 15 phút có thể làm bỏ qua những lượt 10 phút nằm trong lúc nó đang active. Điều này có thể **chấp nhận** nếu báo cáo tổng hợp ở lượt sau bao phủ toàn bộ dữ liệu còn thiếu.

Nhưng nếu mỗi lượt chỉ xử lý “dữ liệu đúng một cửa sổ 10 phút” và bỏ lịch nghĩa là bỏ dữ liệu, `Forbid` đơn thuần **không đáp ứng tính đầy đủ**. Cần một backlog/checkpoint: mỗi lần Job chạy đọc các cửa sổ **chưa xử lý**, thay vì chỉ xử lý cửa sổ hiện tại rồi kết thúc.

### 8.3. Nếu chọn `Replace`

Một lượt 15 phút gần như chắc chắn bị dừng trước khi xong khi lượt 10 phút tiếp theo đến. Nếu tác vụ đang tạo file báo cáo và vừa gửi một phần email, kết quả có thể dang dở, gửi thiếu hoặc trùng khi retry.

Chỉ chọn `Replace` nếu công việc có thể hủy an toàn và không cần giữ kết quả từng lượt, ví dụ làm mới snapshot cache có thể bắt đầu lại từ đầu mà không ảnh hưởng người dùng.

### 8.4. Một thiết kế đáng tin cậy hơn

Tùy mục tiêu nghiệp vụ, có thể:

1. Dùng CronJob tạo **tín hiệu** hoặc quét các cửa sổ chưa xử lý.
2. Ghi cửa sổ cần xử lý vào database/queue với **unique key**.
3. Worker xử lý có checkpoint, retry giới hạn và xử lý idempotent.
4. Tách **thành công nghiệp vụ** khỏi “Pod exit 0”; xác thực dữ liệu đã được commit.
5. Giám sát backlog, thời gian xử lý và cửa sổ bị bỏ lỡ, không chỉ số Job chạy.

Như vậy, dù một lượt schedule bị trễ, job bị restart hoặc controller tạo trùng, hệ thống vẫn có nguồn sự thật để phục hồi.

## 9. Monitoring: đo những gì để phát hiện chồng lấn nguy hiểm?

| Tín hiệu | Vì sao quan trọng | Hành động khi bất thường |
| --- | --- | --- |
| Số Job active của một CronJob | Phát hiện số lượt chồng lấn dưới `Allow` | So thời lượng Job, kiểm tra capacity và nhu cầu giới hạn đồng thời |
| `status.lastScheduleTime` của CronJob | Biết controller gần nhất đã ghi nhận một lịch tạo Job | So với giờ hiện tại, timezone, `suspend` và Events |
| `status.lastSuccessfulTime` nếu được cung cấp | Theo dõi thời điểm gần nhất hoàn thành thành công | Cảnh báo nếu quá xa so với SLA; không chỉ dựa vào lịch |
| Số Job Failed / `backoffLimit` / `activeDeadlineSeconds` | Phát hiện lỗi hoặc tác vụ treo | Đọc Events, Pod logs, retry behavior |
| Thời gian chạy Job (p50/p95/p99) | So với khoảng cron để dự báo chồng lấn | Điều chỉnh lịch, tối ưu job hoặc thay concurrency policy |
| CPU/memory requests, throttling, OOMKilled | Biết tải chồng lấn có làm cluster suy giảm | Tính capacity và đặt limits phù hợp |
| Lỗi database, lock wait, API 429, queue lag | Đo tác động bên ngoài Pod | Rate limit, lock/idempotency và backpressure |
| Số bản ghi/cửa sổ xử lý trùng hoặc bị thiếu | Đánh giá tính đúng đắn nghiệp vụ | Checkpoint, unique constraints, reconciliation job |
| Tỷ lệ thành công của xử lý nghiệp vụ | Job `Complete` có thể chưa đủ để chứng minh business outcome | Thêm xác nhận commit và metric nghiệp vụ |

### 9.1. Những lệnh vận hành cần nhớ

```bash
# CronJob spec, status và Events
kubectl -n cron-concurrency-lab get cronjob overlap-demo -o yaml
kubectl -n cron-concurrency-lab describe cronjob overlap-demo

# Các Job của lab
kubectl -n cron-concurrency-lab get jobs -l app=cron-overlap-demo -o wide

# Pod thực thi Job và trạng thái theo node
kubectl -n cron-concurrency-lab get pods -l app=cron-overlap-demo -o wide

# Events xếp theo thời điểm
kubectl -n cron-concurrency-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Đọc Job cụ thể:

```bash
kubectl -n cron-concurrency-lab describe job TEN_JOB
kubectl -n cron-concurrency-lab logs job/TEN_JOB
```

Thay `TEN_JOB` bằng tên có thật từ kết quả `get jobs`. Nếu Job/Pod đã bị cleanup, logs có thể không còn trong cluster; production nên dùng hệ thống lưu log tập trung và metric lịch sử.

`status.lastScheduleTime` không đồng nghĩa **lượt xử lý nghiệp vụ hoàn thành**; ngay cả `Job Complete` cũng có thể chưa chắc dữ liệu ngoài hệ thống đã được commit đúng nếu ứng dụng không kiểm tra/ghi nhận rõ.

## 10. Các lỗi phổ biến và cách khoanh vùng

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra/cách xử lý |
| --- | --- | --- |
| CronJob có `concurrencyPolicy: Forbid` nhưng thiếu nhiều Job | Job trước chạy quá lâu, chu kỳ ngắn hơn thời lượng | Xem Job active, runtime, schedule, Events, missed schedule |
| `Allow` tạo nhiều Job Pending cùng lúc | Thiếu node capacity, ResourceQuota, taint, image pull | Xem Pod Events, requests/limits, quota, scheduling |
| `Replace` khiến không Job nào hoàn tất | Mỗi lần cần lâu hơn khoảng cron | Tăng khoảng cron, đổi chiến lược, tối ưu task hoặc thiết kế có checkpoint |
| Hai tác vụ vẫn ghi DB đồng thời dù đặt `Forbid` | Có CronJob khác/Job thủ công/worker ngoài cluster; `Forbid` không phải global lock | Xác định tất cả nguồn ghi, dùng khóa/idempotency ở tầng dữ liệu |
| Không thấy Job mới dù không có Job active | `suspend: true`, chưa đến lịch, timeZone sai, RBAC/quota/API controller lỗi | `describe cronjob`, lịch, timeZone, Events và quyền |
| Job bị trễ quá deadline | `startingDeadlineSeconds` quá ngắn hoặc control plane bận | Đối chiếu lịch với deadline, điều chỉnh theo SLA |
| Job Failed rồi CronJob vẫn tạo lượt tiếp theo | `backoffLimit` hoặc Job deadline khiến Job thất bại | Đọc Job conditions/logs; CronJob vẫn có lịch tiếp |
| Lần lịch mới bị tạo nhưng Pod chưa chạy | Scheduling/image/volume/Secret lỗi | `describe job`, `describe pod`, Events |
| Job có nhiều Pod dù `Forbid` | `parallelism` hoặc retry của **cùng Job** | Xem Job spec, ownerReferences và số Pod |
| Vừa unsuspend có nhiều Job bất ngờ | Các lượt missed được đánh giá lại theo deadline | Xem `startingDeadlineSeconds`, lịch và Events |
| Lần chạy bị thay nhưng tác dụng phụ ngoài DB vẫn xảy ra | `Replace` không hủy transaction/request ngoài hệ thống theo kiểu atomic | Dùng cancellation và idempotency/transaction |
| Không tìm thấy log của Job cũ | History limit/TTL/garbage collection đã dọn Job/Pod | Xem hệ thống log/metric tập trung, audit release |

### 10.1. Quy trình gỡ lỗi theo thứ tự

1. **Context và namespace:** bảo đảm đang nhìn đúng CronJob.
2. **Spec:** xác nhận `schedule`, `timeZone`, `concurrencyPolicy`, `suspend`, `startingDeadlineSeconds`.
3. **CronJob status/Events:** xem active Job refs và lịch gần nhất.
4. **Job:** kiểm tra `active`, `succeeded`, `failed`, conditions, `parallelism`, `completions`, backoff/deadline.
5. **Pod:** Events, scheduling, image pull, Secrets, resources, logs và container exit code.
6. **Ứng dụng/dữ liệu:** xác định việc xử lý đã commit, có trùng hoặc thiếu dữ liệu không.
7. **Policy và capacity:** chỉ khi đã hiểu hành vi thực tế mới thay concurrency policy, deadline hoặc interval.

### 10.2. Phân biệt thiếu Job do chính sách với lỗi tạo Job

**Không thấy Job mới** có nhiều nguyên nhân:

- `Forbid` cố ý bỏ lượt vì một Job trước chưa kết thúc.
- `suspend` ngăn controller tạo lượt lịch mới.
- Lượt lịch không còn trong `startingDeadlineSeconds`.
- Controller chưa reconcile kịp hoặc hệ thống bị mất lịch.
- Admission/quota/RBAC ngăn tạo Job.

Kiểm tra Events và context rồi mới chọn phương án sửa. Nếu một lịch kinh doanh quan trọng đã bị lỡ, không tự tạo Job bù bằng `kubectl create job` khi chưa xác nhận nó có an toàn để chạy lại; tác vụ có thể đã tạo side effect dù Kubernetes không còn object.

## 11. Thiết kế tính đúng đắn: at-least-once và idempotency

Kubernetes CronJob không phải cơ chế **exactly-once end-to-end** cho dữ liệu nghiệp vụ. Trong các điều kiện lỗi, controller có thể tạo hơn một Job cho cùng thời điểm dự kiến hoặc bỏ lỡ một lượt. Ngoài ra, Pod/Job có thể retry, mất kết nối hoặc hoàn tất side effect trước khi gửi trạng thái thành công.

### 11.1. Idempotency key cho từng cửa sổ xử lý

Ví dụ đồng bộ hóa doanh số theo ngày:

```text
idempotency_key = "sales-report:2026-11-29"
```

Lý tưởng, ứng dụng:

1. Chọn một **định danh cửa sổ dữ liệu cố định**, không đơn giản dùng thời điểm container bắt đầu.
2. Trong giao dịch, kiểm tra/đánh dấu trạng thái theo unique key.
3. Nếu khóa đã được xử lý thành công, lần chạy lặp được coi là không làm thêm tác dụng phụ.
4. Nếu thất bại giữa chừng, để lại trạng thái checkpoint có thể phục hồi, không ghi “đã xử lý” quá sớm.
5. Ghi metric về số cửa sổ pending/failed/completed và phát cảnh báo.

Thiết kế này giúp giảm rủi ro từ `Allow`, `Replace`, retry và các thao tác tạo Job thủ công.

### 11.2. Phải xử lý tín hiệu dừng với `Replace`

Với tác vụ có thể bị hủy:

- Bắt tín hiệu dừng (thường SIGTERM) ở process chính và dừng nhận công việc mới.
- Commit hoặc rollback giao dịch theo cách nhất quán, ghi checkpoint nếu được phép.
- Không ack message trước khi side effect bền vững đã hoàn tất.
- Xem xét `terminationGracePeriodSeconds` phù hợp với thời gian shutdown mong đợi, nhưng nhớ rằng Pod có thể bị buộc kết thúc sau grace period.
- Kiểm thử khi dừng giữa chừng đúng lúc đang ghi, không chỉ thử job chạy hết bình thường.

**Không được tin rằng process kịp chạy handler trong mọi loại sự cố**: node có thể mất đột ngột, container bị OOMKilled hoặc người dùng xóa cưỡng bức. Vì vậy checkpoint/idempotency quan trọng ngay cả khi đã viết shutdown handler.

### 11.3. Chọn policy theo yêu cầu nghiệp vụ

| Yêu cầu nghiệp vụ | Hướng lựa chọn ban đầu | Điều kiện bổ sung |
| --- | --- | --- |
| Nhiều cửa sổ độc lập, bắt buộc chạy đủ | `Allow` có thể phù hợp | Phân vùng rõ, giới hạn capacity, idempotency và backlog |
| Chỉ cần snapshot mới nhất, có thể bỏ lịch trùng | `Forbid` có thể phù hợp | Deadline hợp lý, cảnh báo missed runs |
| Chỉ cần tính toán hiện tại, lần cũ hủy an toàn | `Replace` có thể phù hợp | Cancellation/cleanup, không để dữ liệu dang dở |
| Công việc phải có đúng một tác động nghiệp vụ | **Không policy nào đủ một mình** | Transaction, unique key, lock/lease hoặc queue protocol |
| Job thường lâu hơn rất nhiều so với chu kỳ | Cân nhắc đổi lịch/thiết kế pipeline | Tối ưu task, batching, tách queue/worker, checkpoint |

## 12. Checklist vận hành CronJob production

1. **Xác định mục tiêu của từng lượt:** chạy đủ các cửa sổ, chỉ giữ snapshot mới nhất hay chấp nhận bỏ lượt?
2. **Đo thời lượng tác vụ:** p50/p95/p99 so với cron interval; không chọn policy chỉ dựa trên tên tác vụ.
3. **Chọn concurrency policy có chủ đích:** đặt rõ `Allow`/`Forbid`/`Replace` trong manifest, không vô tình dựa vào mặc định.
4. **Xác định timezone và lịch:** cấu hình `timeZone` trên cluster hỗ trợ, kiểm thử DST/ngày lễ nếu có và dự kiến controller có thể lệch thời điểm.
5. **Đặt giới hạn hợp lý:** `startingDeadlineSeconds`, `activeDeadlineSeconds`, `backoffLimit`, requests/limits và queue rate.
6. **Bảo vệ dữ liệu:** idempotency, transaction, checkpoint, unique key; không coi concurrency policy là khóa toàn hệ thống.
7. **Định nghĩa thao tác hủy:** với `Replace` kiểm thử SIGTERM/graceful shutdown, tránh tác vụ không thể hủy như migration phá hủy.
8. **Giám sát cả nghiệp vụ:** số Job active, last success, số lịch bị bỏ, backlog, kết quả dữ liệu, latency và lỗi dependency.
9. **Đảm bảo RBAC/Secret tối thiểu:** Job Pod cần ServiceAccount/Secret trong đúng namespace; tránh cấp quyền cluster-admin cho batch.
10. **Dọn lịch sử có kiểm soát:** giữ `successfulJobsHistoryLimit`/`failedJobsHistoryLimit` hoặc TTL phù hợp, đồng thời lưu logs/metric lâu dài ở nơi khác.
11. **Kiểm tra theo tải thật:** mô phỏng Job chạy chậm, node thiếu tài nguyên, lỗi mạng, retry, unsuspend và controller gián đoạn.
12. **Có runbook khi trễ lịch:** ai được tạo Job bù, phải kiểm tra gì để tránh side effect trùng, khi nào nên dừng toàn bộ schedule?

## 13. Câu hỏi tự kiểm tra

1. `concurrencyPolicy` nằm trong `CronJob.spec` hay trong `Job.spec`? Giá trị mặc định là gì?
2. Một CronJob chạy mỗi phút, Job mất 95 giây. Hãy dự đoán khác biệt giữa `Allow`, `Forbid` và `Replace` sau vài phút.
3. Vì sao `Forbid` không bảo đảm mọi lượt lịch được chạy bù theo thứ tự?
4. `Replace` có bảo đảm không bao giờ có hai process cùng tồn tại trong bất kỳ khoảnh khắc nào không? Vì sao?
5. Có hai CronJob cùng ghi vào một database. `Forbid` ở CronJob thứ nhất có ngăn CronJob thứ hai không?
6. Một CronJob `Forbid` tạo Job có `parallelism: 3`. Trong cùng một Job có thể có ba Pod chạy đồng thời không?
7. `backoffLimit` và `parallelism` khác `concurrencyPolicy` ở cấp điều khiển nào?
8. Vì sao một Job đã hoàn tất nhưng còn nằm trong `successfulJobsHistoryLimit` không chặn `Forbid`?
9. `suspend: true` có xóa các Job đang chạy không? Có rủi ro gì khi mở lại lịch?
10. Thay đổi `startingDeadlineSeconds` tác động thế nào khi controller xử lý một lượt lịch muộn?
11. Vì sao chỉ theo dõi `Job Complete` vẫn chưa đủ xác nhận báo cáo/email đã xử lý đúng một lần?
12. Nếu `Replace` khiến không Job nào hoàn thành vì mỗi lượt mất 10 phút nhưng lịch mỗi phút, có những phương án thiết kế nào?
13. Một Job hiển thị Pod Pending. Bạn có thể kết luận chính sách `Forbid` sai không? Cần xem gì?

**Gợi ý đáp án:** (1) `CronJob.spec.concurrencyPolicy`, mặc định `Allow`. (2) `Allow` cho chồng lấn; `Forbid` bỏ lượt khi còn Job active; `Replace` yêu cầu xóa Job cũ và bắt đầu lượt mới. (3) Các lượt có thể bị tính là missed và chịu deadline/controller reconciliation, không có hàng đợi FIFO mặc định. (4) Không; deletion/termination bất đồng bộ và side effect ngoài cluster không bị khóa. (5) Không, policy chỉ áp dụng Job của cùng CronJob. (6) Có, nếu Job spec và scheduling cho phép. (7) Backoff/parallelism thuộc Job, policy thuộc CronJob. (8) Job đã hoàn thành không còn active. (9) Không; unsuspend có thể kích hoạt xử lý lượt missed tùy deadline. (10) Giới hạn thời gian được phép bắt đầu Job muộn. (11) Cần xác nhận giao dịch/idempotency và kết quả nghiệp vụ. (12) Tăng interval, đổi policy, tối ưu workload, chia nhỏ task hoặc thiết kế checkpoint. (13) Chưa; kiểm tra scheduling/quota/image/volume/Events, Job active và CronJob schedule.

**Ghi nhớ:** **`Allow` cho phép chồng lấn, `Forbid` bỏ lượt khi Job cũ còn hoạt động, `Replace` thay Job cũ bằng lượt mới.** Chúng chỉ kiểm soát **các Job của cùng CronJob**, không bảo đảm xử lý dữ liệu exactly-once. Khi vận hành, hãy đánh giá cùng lúc **thời lượng Job → khoảng lịch → retry/parallelism → capacity → tác dụng phụ dữ liệu → quan sát và phục hồi** trước khi quyết định chính sách phù hợp.
