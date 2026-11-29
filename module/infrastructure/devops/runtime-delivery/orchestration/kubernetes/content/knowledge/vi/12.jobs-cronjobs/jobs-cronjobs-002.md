# Completions, parallelism và các tác vụ theo chỉ số trong Kubernetes Job

## 1. Bài toán: một công việc có nhiều phần độc lập

Một hệ thống cần xử lý 24 tệp dữ liệu trước khi xuất báo cáo. Chạy tuần tự trong một Pod đơn giản nhưng chậm; tạo 24 Pod cùng lúc có thể làm cạn CPU, bộ nhớ hoặc số kết nối tới cơ sở dữ liệu. Nếu một Pod bị lỗi ở tệp thứ 17, hệ thống cần biết nên chạy lại phần nào, và không được ghi trùng kết quả đã hoàn tất.

Kubernetes cung cấp **Job** để quản lý một công việc có điểm kết thúc: chạy các Pod cho tới khi đạt tiêu chí thành công hoặc thất bại. Ba cấu hình quan trọng:

- `spec.completions` — cần bao nhiêu **lần hoàn thành thành công**, hoặc với Indexed Job, có bao nhiêu **chỉ số công việc** cần hoàn tất.
- `spec.parallelism` — bộ điều khiển Job cố gắng duy trì tối đa bao nhiêu Pod hoạt động đồng thời, trong giới hạn điều kiện thực tế.
- `spec.completionMode` — các lần hoàn thành có thể thay thế cho nhau (`NonIndexed`) hay mỗi chỉ số `0..N-1` là một phần công việc riêng (`Indexed`).

**CronJob** bổ sung lớp **lịch chạy**: theo thời điểm quy định, CronJob tạo các Job. CronJob không trực tiếp xử lý dữ liệu và không thay thế cách xác định completions/parallelism của từng Job.

Bài thuộc chương **Job và CronJob** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Kiến thức này liên hệ việc vận hành Pod, scheduling, networking, lưu trữ, RBAC, giới hạn tài nguyên, giám sát và trạng thái mong muốn của workload.

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa số lần thành công cần đạt và giới hạn đồng thời.
2. So sánh Job `NonIndexed`, `Indexed` và mô hình hàng đợi công việc.
3. Dùng `JOB_COMPLETION_INDEX` để phân chia dữ liệu thành các shard xác định.
4. Thiết kế xử lý **idempotent** trước retry, Pod replacement và khả năng chạy trùng chỉ số.
5. Theo dõi `active`, `succeeded`, `failed`, `completedIndexes`, Job conditions và các sự kiện.
6. Cấu hình retry/backoff, hạn thời gian, TTL và giới hạn tài nguyên cho batch an toàn.
7. Thực hành Job thường, Indexed Job và Job được tạo từ CronJob trong cluster lab.

> **Phạm vi:** Các lệnh tạo, sửa và xóa Job chỉ áp dụng cho namespace thử nghiệm trên cluster đã xác minh context. Không chạy lại các batch tạo side effect trên dữ liệu production nếu chưa có cơ chế idempotency và quyền vận hành phù hợp.

## 2. Job controller và ý nghĩa của trạng thái mong muốn

Khác với Deployment phục vụ ứng dụng dài hạn, Job hướng đến **hoàn tất công việc**. Job controller quan sát Job và các Pod mà nó sở hữu, tạo thêm Pod khi cần để đạt số lần hoàn thành, và ghi kết quả vào Job status.

```mermaid
flowchart TB
    User["Người dùng / CronJob"] --> API["Job spec: completions, parallelism, completionMode"]
    API --> C["Job controller reconcile"]
    C --> P1["Pod thực thi #1"]
    C --> P2["Pod thực thi #2"]
    C --> P3["Pod tiếp theo khi có slot"]
    P1 --> S["Pod Succeeded/Failed"]
    P2 --> S
    P3 --> S
    S --> C
    C --> Result["Job status: active, succeeded, failed, indexes, conditions"]
    Result --> Done{"Đã đạt tiêu chí?"}
    Done -->|Chưa| C
    Done -->|Rồi| Stop["Complete hoặc Failed"]
```

Khi một Pod thất bại, Job có thể tạo Pod khác hoặc kubelet có thể khởi động lại container tùy `restartPolicy`, cấu hình retry và loại công việc. **Số Pod từng được tạo** không nhất thiết bằng `completions`.

### 2.1. Phân biệt các trường trên Job

| Trường | Nội dung | Điều không nên suy diễn |
| --- | --- | --- |
| `spec.completions` | Số lần thành công cần đạt, hoặc số index của Indexed Job | Không phải số Pod chạy đồng thời |
| `spec.parallelism` | Mức đồng thời mong muốn của controller | Không đảm bảo luôn có đúng bấy nhiêu Pod `Running/Ready` |
| `spec.completionMode` | `NonIndexed` (mặc định) hay `Indexed` | Không biến một script thành an toàn khi chạy lại |
| `status.active` | Số Pod còn được coi là active theo trạng thái controller | Không tương đương số tiến trình đang xử lý dữ liệu hữu ích |
| `status.succeeded` | Số Pod thành công được ghi nhận | Không phải tổng số record đã commit ở hệ thống ngoài |
| `status.failed` | Số Pod thất bại được ghi nhận | Không phải số shard thất bại duy nhất |
| `status.completedIndexes` | Tập chỉ số đã hoàn thành đối với Indexed Job | Không phải danh sách tên Pod |
| `status.failedIndexes` | Tập chỉ số thất bại cuối cùng khi bật retry theo index và được hỗ trợ | Không đồng nghĩa mọi Pod đang Failed đều là index thất bại vĩnh viễn |
| `status.conditions` | Tín hiệu hoàn thành/thất bại hoặc điều kiện trung gian | Phải đọc type, status, reason và message thực tế |

Những trường `status` được controller cập nhật **bất đồng bộ**. Khi một Pod vừa chuyển `Succeeded`, giá trị `status.succeeded` trên Job có thể cập nhật trễ một khoảng ngắn.

### 2.2. Completions và parallelism qua ví dụ

Giả sử có **6 đơn vị công việc**, mỗi đơn vị chạy khoảng 20 giây, không lỗi và không bị giới hạn tài nguyên:

| `completions` | `parallelism` | Cách chạy dự kiến | Thời gian lý tưởng xấp xỉ |
| ---: | ---: | --- | ---: |
| 6 | 1 | Sáu lần thành công tuần tự | 120 giây |
| 6 | 2 | Tối đa hai Pod cùng lúc; ba đợt | 60 giây |
| 6 | 3 | Tối đa ba Pod cùng lúc; hai đợt | 40 giây |
| 6 | 6 | Tối đa sáu Pod cùng lúc; một đợt | 20 giây |
| 6 | 10 | Không có nhu cầu chạy hơn sáu index/lần thành công | Gần 20 giây |

Các thời gian trên chỉ để **minh họa lý tưởng**: chưa tính scheduling, pull image, khởi tạo container, quota, I/O, retry, preemption hoặc dữ liệu không cân bằng giữa shards.

Trong trường hợp `NonIndexed` với `completions=6`, sáu lần thành công có thể do sáu Pod khác nhau thực hiện, không bắt buộc có sáu “phần dữ liệu” tách biệt nếu ứng dụng chưa được thiết kế để phân chia công việc. Với `Indexed`, số 6 có nghĩa rõ ràng là các index `0, 1, 2, 3, 4, 5` đều phải hoàn thành.

**Công thức ước lượng capacity tối thiểu:**

```text
CPU requests đỉnh xấp xỉ = số Pod thực thi đồng thời × CPU request mỗi Pod
RAM requests đỉnh xấp xỉ = số Pod thực thi đồng thời × RAM request mỗi Pod
```

Nếu `parallelism=3` và mỗi Pod request `200m CPU`, `128Mi RAM`, riêng batch có thể yêu cầu khoảng `600m CPU` và `384Mi RAM`, chưa tính init container, sidecar, rollout công việc khác và overhead của cluster. `parallelism` lớn không tự thêm node.

## 3. Các mô hình hoàn thành Job cần phân biệt

### 3.1. Job đơn: một lần thành công

Job không khai báo `completions`/`parallelism` thường tương đương một lần thực thi thành công không song song cho mục tiêu bài học.

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: one-shot-demo
  namespace: job-index-lab
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - 'echo "one-time-report"; sleep 2; exit 0'
```

Sau khi Pod hoàn thành thành công, Job đạt điều kiện `Complete`. Kubelet không giữ Pod đó chạy mãi để phục vụ HTTP như Deployment. Job/Pod đã hoàn thành có thể vẫn còn trong API để điều tra cho tới khi bị xóa hoặc TTL cleanup hoạt động.

### 3.2. NonIndexed với số completions cố định

`NonIndexed` là chế độ mặc định. Khai báo `completions: 6` và `parallelism: 2` để yêu cầu sáu Pod **thành công**, với concurrency khoảng hai Pod.

```yaml
spec:
  completions: 6
  parallelism: 2
  completionMode: NonIndexed
```

**Giới hạn quan trọng:** Kubernetes **không tự cấp index duy nhất** trong chế độ này. Nếu chương trình của cả sáu Pod đều đọc và ghi cùng một file mà không phối hợp, dữ liệu có thể trùng hoặc bị ghi đè. NonIndexed phù hợp với tác vụ giống nhau, hoặc chương trình tự lấy một đơn vị từ hàng đợi được quản lý an toàn.

### 3.3. Indexed: mỗi Pod chịu trách nhiệm một chỉ số xác định

`completionMode: Indexed` yêu cầu `completions` là số nguyên dương, xác định các index trong khoảng **từ 0 đến `completions - 1`**.

Ví dụ `completions: 6` và `parallelism: 2`:

- Đầu vào cần có các shard `0, 1, 2, 3, 4, 5`.
- Controller duy trì tối đa khoảng hai Pod active (tùy tình trạng lỗi và vòng đời thực tế).
- Mỗi Pod được cấp index để script biết phần công việc.
- Khi index 0 hoàn thành, index đó được ghi nhận hoàn tất. Controller có thể tạo Pod cho index chưa hoàn tất.
- Job chỉ đạt điều kiện hoàn thành khi **tất cả index cần thiết** hoàn thành thành công, trừ khi có chính sách thành công/thất bại riêng được cluster hỗ trợ và chủ đích cấu hình.

```yaml
spec:
  completions: 6
  parallelism: 2
  completionMode: Indexed
```

**Indexed không bảo đảm exactly-once execution:** Trong một số tình huống như node mất liên lạc, xóa Pod hay race khi reconcile, **có thể tồn tại hơn một Pod mang cùng index** trong thời gian ngắn. Controller cố gắng chỉ ghi nhận một lần thành công cho mỗi index và kết thúc những Pod dư, nhưng một tác vụ đã ghi dữ liệu ra hệ ngoài vẫn có thể được chạy lại. Phải bảo vệ side effect ở lớp ứng dụng.

### 3.4. Mô hình work queue không có completions cố định

Một kiểu khác là các Pod **tự lấy công việc từ hàng đợi** và kết thúc khi hàng đợi đã được xử lý:

```yaml
spec:
  parallelism: 3
  # Không khai báo completions trong mô hình work queue
```

Với mẫu work queue được thiết kế đúng, khi có một Pod kết thúc thành công, controller không cần tiếp tục tạo thêm Pod mới; Job được coi hoàn tất khi các Pod active còn lại cũng kết thúc. Vì thế **ứng dụng phải bảo đảm thành công của Pod đó mang đúng ý nghĩa “hàng đợi đã được xử lý xong”** và các worker khác có thể kết thúc an toàn.

Không nhầm work queue với Indexed: work queue quyết định phần việc khi lấy dữ liệu từ queue; Indexed dùng tập index cố định mà controller gán.

## 4. Indexed Job: lấy index và thiết kế dữ liệu theo shard

### 4.1. Index xuất hiện ở đâu?

Với Indexed Job, Kubernetes cung cấp giá trị index cho container qua biến môi trường `JOB_COMPLETION_INDEX`. Pod có annotation `batch.kubernetes.io/job-completion-index`; các bản Kubernetes hiện đại còn có thể công bố index như Pod label cùng tên. Khi cần tính tương thích, dùng biến môi trường chuẩn trong worker và xác nhận metadata của Pod thực tế.

Ví dụ trong container:

```sh
set -eu
echo "My completion index: $JOB_COMPLETION_INDEX"
```

Khi Job có `completions: 6`, index hợp lệ là `0` đến `5`. Script phải xác thực dữ liệu đầu vào và không tin rằng index là ID giao dịch duy nhất toàn hệ thống. Hai **lần tạo Job khác nhau** có thể đều có Pod với `JOB_COMPLETION_INDEX=0`.

### 4.2. Partitioning tĩnh bằng phép chia lấy dư

Cho 24 record có ID từ 0 tới 23 và sáu shard. Mỗi index `i` xử lý các record thỏa:

\[
\operatorname{recordId} \bmod 6 = i
\]

| Index | Các record được phân công |
| ---: | --- |
| 0 | 0, 6, 12, 18 |
| 1 | 1, 7, 13, 19 |
| 2 | 2, 8, 14, 20 |
| 3 | 3, 9, 15, 21 |
| 4 | 4, 10, 16, 22 |
| 5 | 5, 11, 17, 23 |

Trong mô hình đơn giản, các tập này **không chồng lấn** và bao phủ toàn bộ 24 record. Điều đó bảo đảm **partition mapping**, chứ chưa bảo đảm một record chỉ được ghi đúng một lần nếu Pod của cùng index chạy lại.

Ưu điểm: đơn giản, xác định, không cần queue. Hạn chế: mỗi shard có thể có lượng việc khác nhau; tăng số shard từ 6 lên 8 giữa một lần batch sẽ **đổi cách gán record**. Vì vậy hãy chốt shard count và phiên bản dữ liệu cho một lần Job, đừng tự thay `completions` giữa lúc đang xử lý mà không có thiết kế hỗ trợ.

### 4.3. Những cách phân chia công việc khác

| Kiểu phân chia | Phù hợp khi | Điểm cần chú ý |
| --- | --- | --- |
| Modulo của ID | ID phân bố đều, có thể tính deterministic | Dễ lệch khi ID/data không đồng đều |
| Dải ID | Dữ liệu có thứ tự và dễ chia khoảng | Shard cuối hoặc dải dữ liệu nóng có thể nặng hơn |
| Danh sách shard lưu trong object storage | Có một manifest index → input files | Phải version manifest; kiểm soát quyền đọc/ghi |
| Hash partition | Khóa phân bố tương đối đều | Phải dùng thuật toán hash ổn định, tránh thay giữa các lần retry |
| Work queue có lease/ack | Đơn vị công việc không biết trước hoặc lệch tải mạnh | Cần queue, retry, visibility timeout và idempotency ở consumer |

Một Indexed Job phù hợp nhất khi ta biết trước **tập index cần hoàn thành** và có mapping rõ ràng từ index sang công việc. Nếu số task thay đổi liên tục theo thời gian, work queue có thể phù hợp hơn.

## 5. Tại sao phải idempotent dù dùng Indexed Job?

Kubernetes Job có tính chất vận hành **at-least-once-like** trong nhiều kịch bản thực tế: kubelet/controller có thể thử chạy lại sau lỗi, mất kết nối hoặc hết thời gian chờ. Indexed giúp nhận diện shard, **không tạo giao dịch exactly-once** với database hoặc object storage.

Giả sử index 2:

1. Xử lý các record `2, 8, 14, 20`.
2. Ghi kết quả vào database thành công.
3. Pod mất kết nối với API server trước khi trạng thái `Succeeded` được ghi nhận.
4. Một Pod thay thế có thể chạy **lại index 2**.
5. Nếu thao tác `INSERT` không có điều kiện, các record có thể bị ghi trùng.

Các biện pháp nên kết hợp:

- **Idempotency key:** chẳng hạn `run-id + index + record-id`. Chọn `run-id` gắn với dữ liệu đầu vào và một lần batch nghiệp vụ, không chỉ dựa vào index của Pod.
- **Upsert/unique constraint:** ghi vào bảng có unique key và dùng giao dịch phù hợp để lần chạy lại không nhân đôi kết quả.
- **Atomic publish:** ghi kết quả tạm vào đường dẫn riêng theo attempt; chỉ công bố kết quả cuối qua bước commit/rename/manifest có điều kiện và bảo đảm storage hỗ trợ thao tác atomic cần thiết.
- **Checkpoint:** lưu tiến độ bền vững khi shard lớn; lần chạy lại có thể tiếp tục từ record chưa commit.
- **Lease/fencing token:** nếu có khả năng hai attempt của cùng index đồng thời ghi, dùng cơ chế loại trừ hoặc fencing thích hợp ở hệ thống đích.
- **Dữ liệu đầu vào bất biến:** gắn run-id với snapshot/version; tránh lần retry cùng index đọc một tập dữ liệu đã bị đổi.

**Tránh lạm dụng “skip nếu file output đã có”.** Tệp có thể chỉ được ghi một nửa trước khi tiến trình crash. Chỉ coi shard hoàn thành khi có dấu **commit đã xác minh** (ví dụ manifest hoàn tất hoặc giao dịch database), không chỉ vì tìm thấy file.

## 6. Retry, thất bại theo index và các giới hạn vận hành

### 6.1. `restartPolicy` và `backoffLimit`

Pod template của Job thường dùng:

- `restartPolicy: Never` — container lỗi không tự chạy lại trong cùng Pod; Job controller có thể tạo Pod khác nếu còn đủ điều kiện retry.
- `restartPolicy: OnFailure` — kubelet có thể khởi động lại container lỗi trong Pod, và Job controller theo dõi backoff của Job.

Job template **không dùng** `restartPolicy: Always` cho app container như Deployment. Với Indexed Job cần theo dõi rõ từng lần thử, `Never` thường dễ chẩn đoán hơn.

`spec.backoffLimit` giới hạn số lần thử thất bại trước khi Job được xem thất bại theo logic controller. Đừng đọc nó như “mỗi index được phép retry bấy nhiêu lần”: mặc định nó là logic giới hạn retry **ở cấp Job**, nên lỗi tập trung ở một shard có thể tác động cả Job.

```yaml
spec:
  completions: 6
  parallelism: 2
  completionMode: Indexed
  backoffLimit: 3
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c", "echo index=$JOB_COMPLETION_INDEX"]
```

Đoạn này minh họa cấu hình retry; khi dùng thực tế phải bảo đảm container có logic công việc, input và resource constraints phù hợp.

### 6.2. `backoffLimitPerIndex`: kiểm soát lỗi theo shard

Những phiên bản Kubernetes hỗ trợ **backoff limit per index** cho phép giới hạn retry của từng index độc lập. Khi cấu hình thành công, Job có thể tiếp tục xử lý các index khác dù một index lỗi.

```yaml
spec:
  completions: 6
  parallelism: 2
  completionMode: Indexed
  backoffLimitPerIndex: 1
  maxFailedIndexes: 1
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c", "echo shard=$JOB_COMPLETION_INDEX"]
```

Đây là **minh họa cú pháp**, không phải một lab gây lỗi; hãy kiểm tra phiên bản và tính năng API của cluster trước khi áp dụng. `backoffLimitPerIndex` yêu cầu `restartPolicy: Never`. `maxFailedIndexes` đặt ngưỡng index thất bại mà sau đó controller có thể kết thúc các Pod còn hoạt động và kết luận Job thất bại thay vì tiếp tục xử lý các index khác.

Các điểm cần phân biệt:

| Tình huống | Ý nghĩa |
| --- | --- |
| Một Pod cho index 3 thất bại lần đầu | Có thể tạo attempt khác cho index 3 nếu còn retry |
| Index 3 đã dùng hết retry | Index 3 có thể được ghi nhận trong `failedIndexes` |
| Các index 0, 1, 2 đã hoàn tất | Tiến độ thành công đó vẫn có thể được ghi nhận trong `completedIndexes` |
| Một hay nhiều index thất bại vĩnh viễn | Job không đạt kết quả “mọi index thành công” trong cấu hình mặc định |
| `maxFailedIndexes` bị vượt ngưỡng | Controller có thể dừng sớm những Pod còn lại để tiết kiệm tài nguyên |

Không dùng `backoffLimitPerIndex` nếu môi trường chưa hỗ trợ hoặc bạn chưa xác định được cách xử lý các shard thất bại. Với pipeline dữ liệu, cần có **manifest các index hoàn tất/thất bại và thủ tục chạy lại**.

### 6.3. `podFailurePolicy`, timeout và retry có chủ đích

Một số failure không nên retry như nhau:

- Lỗi mạng tạm thời có thể hợp lý để retry với backoff.
- Input không hợp lệ thường nên báo lỗi sớm và dừng shard.
- OOM có thể cần tăng memory limit hoặc sửa thuật toán trước khi thử lại.
- Lỗi thiếu quyền RBAC/IAM không được sửa bằng retry liên tục.

Tùy phiên bản API, `podFailurePolicy` có thể cho phép hành động theo exit code/Pod condition, bao gồm bỏ qua một số failure, thất bại toàn Job hoặc thất bại index khi cơ chế per-index được hỗ trợ. Cần đọc schema và tính tương thích trước khi bật, nhất là quy tắc ưu tiên giữa các policy.

Giới hạn thời gian:

| Trường | Mục đích | Điểm cần nhớ |
| --- | --- | --- |
| `activeDeadlineSeconds` | Giới hạn thời gian hoạt động ở cấp Job | Có thể kết thúc Job dù còn retry; không phải timeout riêng cho từng shard |
| `backoffLimit` | Giới hạn retry thất bại ở cấp Job | Không bảo đảm đủ retry cho mọi index |
| `backoffLimitPerIndex` | Giới hạn retry theo index | Phụ thuộc API và yêu cầu cấu hình phù hợp |
| `ttlSecondsAfterFinished` | Yêu cầu TTL controller dọn Job đã hoàn thành/thất bại | Xóa Job có thể kéo theo dọn Pod do Job sở hữu; không phải lưu trữ logs lâu dài |

Nếu xử lý dữ liệu quan trọng, thiết kế **nơi lưu output/log/audit ngoài vòng đời Pod**, bởi Job bị dọn dẹp sẽ không giữ mãi thông tin để điều tra.

### 6.4. Không giả định số Pod chính xác bằng completions

Ngoài các Pod đã thành công, bạn có thể thấy Pod thất bại, bị evict, đang chấm dứt hoặc được tạo lại do controller reconciliation. Tại một thời điểm có thể còn các Pod `Terminating` trong khi Pod thay thế bắt đầu. Vì vậy số Pod nhìn thấy trong bảng **có thể vượt `parallelism` trong giai đoạn chuyển tiếp** và tổng số Pod được tạo qua đời Job có thể vượt `completions`.

Đó không đồng nghĩa Job controller không tôn trọng cấu hình. Để đánh giá, đọc các trường `active`, `succeeded`, `failed`, Pod status, Events và các policy điều khiển mà cluster hỗ trợ.

## 7. Lab A: NonIndexed Job với nhiều lần hoàn thành

Thí nghiệm đầu tiên chứng minh `completions` khác `parallelism` ngay cả khi không có index.

**Tiền điều kiện:** Có `kubectl` truy cập cluster thực hành với quyền tạo namespace/Job, container image `busybox:1.36` có thể tải, đủ capacity cho vài Pod nhỏ. Ví dụ dùng context `kind-lab-k8s`; hãy thay bằng **context lab thực tế** và xác minh API endpoint. Không làm thí nghiệm này trên cluster production.

### 7.1. Xác nhận context và tạo namespace

```bash
kubectl config current-context
kubectl config get-contexts
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s create namespace job-index-lab
```

Nếu namespace `job-index-lab` đã tồn tại, dừng ở bước tạo và xác minh chủ sở hữu/tài nguyên trước khi sử dụng. Không xóa dữ liệu trong namespace dùng chung chỉ vì trùng tên lab.

### 7.2. Tạo NonIndexed Job

Lưu nội dung sau vào `nonindexed-demo.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: nonindexed-demo
  namespace: job-index-lab
  labels:
    app.kubernetes.io/name: batch-demo
spec:
  completions: 4
  parallelism: 2
  completionMode: NonIndexed
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "non-indexed attempt started at $(date -u)"
              sleep 5
              echo "completed one interchangeable task"
          resources:
            requests:
              cpu: "20m"
              memory: "16Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

Không có `JOB_COMPLETION_INDEX` trong chương trình này; mỗi Pod chỉ thực hiện tác vụ giả lập giống nhau.

Kiểm tra rồi áp dụng trong cluster lab:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f nonindexed-demo.yaml
kubectl --context=kind-lab-k8s apply -f nonindexed-demo.yaml
kubectl --context=kind-lab-k8s -n job-index-lab get job nonindexed-demo
kubectl --context=kind-lab-k8s -n job-index-lab \
  get pods -l batch.kubernetes.io/job-name=nonindexed-demo -o wide
kubectl --context=kind-lab-k8s -n job-index-lab \
  wait --for=condition=complete job/nonindexed-demo --timeout=180s
```

Kỳ vọng Job đạt `Complete` sau **bốn lần Pod thành công**; thường có tối đa hai Pod active cùng lúc. Nếu không tải được image hoặc container lỗi, kết quả có thể khác và cần chẩn đoán trước khi kết luận.

### 7.3. Quan sát status và hiểu giới hạn

```bash
kubectl --context=kind-lab-k8s -n job-index-lab get job nonindexed-demo -o yaml
kubectl --context=kind-lab-k8s -n job-index-lab \
  get pods -l batch.kubernetes.io/job-name=nonindexed-demo
kubectl --context=kind-lab-k8s -n job-index-lab \
  logs -l batch.kubernetes.io/job-name=nonindexed-demo --prefix=true --tail=-1
```

Pod sẽ có tên khác nhau, nhưng **không được cấp index deterministic** như Indexed Job. Đừng suy ra “Pod thứ ba xử lý chunk 3” từ thứ tự tên Pod, thứ tự logs hoặc thời điểm tạo.

## 8. Lab B: Indexed Job xử lý 24 record theo sáu shard

Đây là phần thực hành chính. Chúng ta tạo **6 index**, mỗi index tính và in các record có `recordId % 6 == index`. Workload không ghi ra database/object storage, nên việc chạy lại **không gây side effect**. Khi áp dụng ý tưởng cho dữ liệu thật, phải thêm idempotency như mục 5.

### 8.1. Manifest Indexed Job

Lưu vào `indexed-demo.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: indexed-demo
  namespace: job-index-lab
  labels:
    app.kubernetes.io/name: batch-demo
spec:
  completions: 6
  parallelism: 2
  completionMode: Indexed
  backoffLimit: 3
  template:
    metadata:
      labels:
        app.kubernetes.io/component: shard-worker
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              set -eu
              index="$JOB_COMPLETION_INDEX"
              echo "starting index=$index"
              case "$index" in
                0|1|2|3|4|5) ;;
                *) echo "index invalid: $index" >&2; exit 2 ;;
              esac
              record=0
              total=6
              while [ "$record" -lt 24 ]; do
                if [ $((record % total)) -eq "$index" ]; then
                  echo "index=$index record=$record"
                fi
                record=$((record + 1))
              done
              sleep 12
              echo "finished index=$index"
          resources:
            requests:
              cpu: "25m"
              memory: "16Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

**Tại sao lệnh này là Indexed Job thật?**

- `completionMode: Indexed` khiến controller cấp chỉ số 0–5 cho các Pod.
- `parallelism: 2` đặt mức đồng thời mong muốn; khi một index hoàn tất, controller có thể tạo Pod cho index còn lại.
- Script dùng `JOB_COMPLETION_INDEX` **thực sự để chọn record**, không chỉ in ra thông tin.
- `restartPolicy: Never` giữ mỗi lần chạy thử trong Pod riêng, dễ tìm log và phân tích retry.
- `sleep 12` chỉ để dễ quan sát trong lab; nó **không** phải cách điều phối dữ liệu thực tế.

### 8.2. Áp dụng và quan sát tiến độ

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f indexed-demo.yaml
kubectl --context=kind-lab-k8s apply -f indexed-demo.yaml
kubectl --context=kind-lab-k8s -n job-index-lab get job indexed-demo -o wide
kubectl --context=kind-lab-k8s -n job-index-lab \
  get pods -l batch.kubernetes.io/job-name=indexed-demo \
  -L batch.kubernetes.io/job-completion-index
```

Trên phiên bản hỗ trợ label index, cột thêm bởi `-L` cho biết Pod đang xử lý index nào. Nếu cột không xuất hiện hoặc rỗng, kiểm tra `metadata.annotations` của Pod và giá trị `JOB_COMPLETION_INDEX` trong logs; tránh tự thêm label hệ thống.

Theo dõi:

```bash
kubectl --context=kind-lab-k8s -n job-index-lab \
  get pods -l batch.kubernetes.io/job-name=indexed-demo --watch
```

Dừng watch bằng Ctrl+C sau khi đủ dữ liệu. Từ terminal khác hoặc sau khi quan sát, đợi Job:

```bash
kubectl --context=kind-lab-k8s -n job-index-lab \
  wait --for=condition=complete job/indexed-demo --timeout=180s
kubectl --context=kind-lab-k8s -n job-index-lab get job indexed-demo -o yaml
kubectl --context=kind-lab-k8s -n job-index-lab \
  get pods -l batch.kubernetes.io/job-name=indexed-demo -o wide
```

Lưu ý `kubectl get pods --watch` thường tiếp tục theo dõi cho đến khi người dùng dừng; đừng chạy nó như bước bắt buộc trước `kubectl wait` trong **cùng một phiên terminal không thể nhập thêm lệnh**.

### 8.3. Đọc kết quả của mọi shard

```bash
kubectl --context=kind-lab-k8s -n job-index-lab \
  logs -l batch.kubernetes.io/job-name=indexed-demo \
  --prefix=true --tail=-1 --max-log-requests=10
```

`--prefix` giúp nhận diện Pod/container của từng dòng log; `--max-log-requests` cho phép lấy logs từ nhiều Pod. Thứ tự các dòng giữa các Pod **không được bảo đảm** là thứ tự index hoặc thời gian hoàn thành, vì các luồng chạy song song.

Kỳ vọng nhìn thấy sáu nhóm index, mỗi nhóm có bốn record đúng từ bảng ở mục 4.2. Kiểm tra trạng thái Job:

```bash
kubectl --context=kind-lab-k8s -n job-index-lab \
  get job indexed-demo \
  -o jsonpath='{.spec.completions}{"\n"}{.spec.parallelism}{"\n"}{.status.succeeded}{"\n"}{.status.completedIndexes}{"\n"}'
```

Trong điều kiện không lỗi, `succeeded` thường đạt 6 và `completedIndexes` biểu diễn tập `0..5` dưới dạng chuỗi rút gọn, ví dụ `0-5`. Cách mã hóa tập index là chi tiết status; không viết parser giả định phải có sáu phần tử tách bằng dấu phẩy.

Nếu muốn xem mỗi Pod riêng, liệt kê tên Pod bằng `get pods` rồi dùng `kubectl logs pod/POD_NAME -c worker`. Không dùng `kubectl logs job/indexed-demo` rồi nghĩ đó là log **toàn bộ** sáu Pod; lệnh theo Job có thể chọn một Pod phù hợp.

### 8.4. Thay parallelism khi Job đang chạy

Thời lượng `sleep 12` giúp có một khoảng quan sát. Nếu Job **chưa Complete** và có đủ capacity, bạn có thể thử thay **parallelism** từ 2 lên 3:

```bash
kubectl --context=kind-lab-k8s -n job-index-lab \
  patch job indexed-demo --type=merge -p '{"spec":{"parallelism":3}}'
kubectl --context=kind-lab-k8s -n job-index-lab \
  get job indexed-demo -o yaml
```

Lệnh có thể làm tăng số Pod active gần thời điểm đó, nhưng không đảm bảo thấy đúng ba Pod nếu Job đã gần hoàn tất hoặc cluster thiếu tài nguyên. Đây là thao tác ghi trong **lab**, không dùng trên hệ thống đang chạy batch dữ liệu thật mà không có kế hoạch capacity.

Không tự sửa `completionMode` của Job đang chạy; đây là cách xác định ngữ nghĩa công việc, không phải nút chuyển đổi an toàn giữa NonIndexed và Indexed.

### 8.5. Kiểm tra coverage và các kết quả thiếu

Đánh dấu hoàn thành ở cấp nghiệp vụ nên bao gồm:

1. Tập index mong đợi: `{0,1,2,3,4,5}` cho `completions=6`.
2. Mỗi index có kết quả **đã commit** cho tập record của nó.
3. Không có record bị xử lý/ghi trùng ngoài thiết kế idempotent.
4. Không còn index đang chờ retry hoặc bị thất bại cuối cùng.
5. Tổng record hợp lệ là 24 và nội dung dữ liệu khớp kiểm tra checksum/giới hạn nghiệp vụ.

Kubernetes chỉ biết Pod đã `Succeeded` theo exit code và trạng thái controller. Nếu script ghi sai dữ liệu rồi vẫn `exit 0`, Job **có thể báo Complete**. Luôn xác thực kết quả thực tế bên ngoài Kubernetes.

## 9. CronJob: lập lịch Indexed Job mà không nhầm với parallelism

Một **CronJob** lưu lịch và `jobTemplate`; tới thời điểm phù hợp, CronJob controller tạo một **Job mới**. Mỗi lần chạy là một Job riêng với tập index riêng.

```mermaid
flowchart LR
    CR["CronJob: schedule, concurrencyPolicy, jobTemplate"] -->|"Đến lịch"| J1["Job lần chạy A"]
    CR -->|"Đến lịch sau"| J2["Job lần chạy B"]
    J1 --> I1["Index 0..N-1 của A"]
    J2 --> I2["Index 0..N-1 của B"]
    I1 --> O["Kết quả được phân biệt bởi run-id"]
    I2 --> O
```

**Hai tầng song song hoàn toàn khác nhau:**

- `CronJob.spec.concurrencyPolicy` điều khiển **các Job cùng CronJob có được chạy chồng lịch** hay không.
- `CronJob.spec.jobTemplate.spec.parallelism` điều khiển **số Pod hoạt động đồng thời trong từng Job**.

`concurrencyPolicy: Forbid` **không** tự đặt `parallelism: 1`; một Job vẫn có thể tạo nhiều Pod song song. Nó chỉ ngăn CronJob tạo phiên Job lịch tiếp theo trong khi Job cũ của **chính CronJob đó** vẫn đang hoạt động.

### 9.1. Các lựa chọn concurrencyPolicy

| Chính sách | Hành vi đối với các Job do cùng CronJob tạo | Lưu ý |
| --- | --- | --- |
| `Allow` (mặc định) | Có thể có nhiều Job chồng thời gian | Hai lần lịch có thể cùng xử lý một vùng dữ liệu nếu run-id không tách |
| `Forbid` | Bỏ qua lịch tới khi Job trước còn đang hoạt động | Không phải “xếp hàng chạy bù” vô điều kiện; cần biết missed schedules/deadline |
| `Replace` | Thay Job đang chạy bằng Job mới khi đến lịch | Có thể chấm dứt batch chưa xong; bắt buộc có checkpoint/idempotency |

Các chính sách này chỉ áp dụng trong phạm vi Job do **một CronJob** quản lý, không ngăn Job thủ công hoặc CronJob khác chạy trên cùng dữ liệu. Đó là lý do idempotency key và coordination tại hệ dữ liệu vẫn cần thiết.

### 9.2. Ví dụ CronJob tạo Indexed Job

Để tránh tạo batch tự động ngoài ý muốn trong lúc học, cấu hình mặc định **suspended**. Lưu `indexed-cronjob-demo.yaml`:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: indexed-schedule
  namespace: job-index-lab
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
      completions: 3
      parallelism: 2
      completionMode: Indexed
      backoffLimit: 2
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: worker
              image: busybox:1.36
              command: ["/bin/sh", "-c"]
              args:
                - |
                  set -eu
                  echo "scheduled batch: index=$JOB_COMPLETION_INDEX"
                  sleep 2
                  echo "index=$JOB_COMPLETION_INDEX done"
              resources:
                requests:
                  cpu: "20m"
                  memory: "16Mi"
                limits:
                  cpu: "100m"
                  memory: "64Mi"
```

`timeZone` yêu cầu Kubernetes hỗ trợ trường này; trên cluster cũ không hỗ trợ, hãy kiểm tra version và tài liệu API trước khi dùng. `suspend: true` khiến CronJob không tự tạo Job theo lịch. Nó **không** có nghĩa một Job đã tồn tại sẽ bị dừng.

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f indexed-cronjob-demo.yaml
kubectl --context=kind-lab-k8s apply -f indexed-cronjob-demo.yaml
kubectl --context=kind-lab-k8s -n job-index-lab get cronjob indexed-schedule
```

Thực hành an toàn hơn việc chờ lịch thật: **tạo một Job thủ công từ jobTemplate** dù CronJob đang suspend:

```bash
kubectl --context=kind-lab-k8s -n job-index-lab \
  create job manual-from-schedule --from=cronjob/indexed-schedule
kubectl --context=kind-lab-k8s -n job-index-lab \
  wait --for=condition=complete job/manual-from-schedule --timeout=180s
kubectl --context=kind-lab-k8s -n job-index-lab \
  get cronjob,jobs,pods
```

Job `manual-from-schedule` có `completions=3` và `parallelism=2` như template. Nó **không phải một lần lịch tự động** và không nằm dưới quy tắc `concurrencyPolicy` của CronJob theo cách Job do CronJob controller tạo. Không chạy lại lệnh `create job` với cùng tên khi Job vẫn tồn tại.

### 9.3. Lịch chạy không bảo đảm exactly-once

CronJob controller có thể tạo trễ hoặc bỏ lỡ một thời điểm chạy, và trong một số tình huống có thể tạo nhiều Job cho một thời điểm lịch. Do đó tác vụ phải **idempotent** và phân biệt run-id/lịch xử lý.

Đối với báo cáo theo ngày, đừng chỉ dùng “ngày hiện tại lúc Pod khởi động” làm khóa dữ liệu nếu Job có thể chạy bù sau midnight. Hãy truyền **khoảng dữ liệu hoặc thời điểm lịch đã xác nhận** vào Job và log/commit theo khóa đó. Kiểm tra hành vi missed schedule, `startingDeadlineSeconds`, `suspend` và múi giờ cho từng phiên bản cluster.

Một cách thiết kế:

```text
batch-key = business-date / window-id cố định
shard-key = batch-key + completion-index
record-key = batch-key + record-id

Mỗi kết quả chỉ được commit khi shard-key và record-key chưa có
hoặc phiên bản kết quả cho phép cập nhật có điều kiện.
```

## 10. Các trường hợp lỗi và cách chẩn đoán

Bắt đầu bằng các lệnh chỉ đọc:

```bash
kubectl --context=kind-lab-k8s -n job-index-lab get jobs -o wide
kubectl --context=kind-lab-k8s -n job-index-lab get pods -o wide
kubectl --context=kind-lab-k8s -n job-index-lab describe job indexed-demo
kubectl --context=kind-lab-k8s -n job-index-lab get events \
  --sort-by=.metadata.creationTimestamp
kubectl --context=kind-lab-k8s -n job-index-lab get cronjobs
```

| Triệu chứng | Khả năng | Cách xác minh và xử lý |
| --- | --- | --- |
| Job không đạt `Complete` | Có index chưa hoàn thành, Pod lỗi, đang đợi retry | `describe job`, `status.completedIndexes`, Pod logs/Events |
| Job báo `Failed` dù vài index đã xong | Hết `backoffLimit` hoặc có index thất bại theo policy | Xem conditions, `failedIndexes` nếu có và exit code từng Pod |
| Pod `Pending` nhiều | Scheduler thiếu CPU/RAM, quota, taints hoặc volume | `describe pod`, node allocatable, ResourceQuota |
| Pod `ImagePullBackOff` | Sai image, lỗi registry/credential | Events, imagePullSecrets, registry/network |
| Pod liên tục `Error` / `CrashLoopBackOff` | Script lỗi, dependency thiếu, OOM hoặc retry theo Pod policy | `logs --previous` khi phù hợp, `lastState`, exit code |
| `completions=6` nhưng có hơn sáu Pod từng xuất hiện | Pod thất bại/thay thế hoặc chạy trùng tạm thời | Phân loại theo index, Pod UID, status và events |
| Hai Pod có cùng completion index | Controller tái tạo trong race/node failure | Kiểm tra commit/idempotency, đừng giả định exactly-once |
| Một shard chạy lâu hơn tất cả | Dữ liệu lệch, I/O hoặc nút xử lý chậm | Log theo index, thời gian thực thi, phân phối dữ liệu |
| Logs từ `job/name` chỉ có một Pod | Lệnh chọn một Pod thay vì tập tất cả | Dùng `logs -l ... --prefix --tail=-1` hoặc truy từng Pod |
| `parallelism` tăng nhưng số Pod không tăng | Job gần Complete, quota/capacity thiếu, controller trễ | Job/Pod status, Events, node resource |
| CronJob không tạo Job | `suspend: true`, lịch chưa tới, deadline, timeZone, controller lỗi | `describe cronjob`, schedule và Events |
| CronJob tạo các Job chồng nhau | `concurrencyPolicy: Allow` hoặc Job tạo ngoài CronJob | Kiểm tra ownerReferences, lịch, business run-id |
| Job bị xóa trước khi lấy log | TTL cleanup hoặc CronJob history retention | Lưu log/metrics bên ngoài; cấu hình retention phù hợp |
| Job `Complete` nhưng dữ liệu thiếu | Script exit 0 khi còn lỗi; mapping shard/commit sai | Kiểm tra dữ liệu, checksum và idempotency key, không chỉ Job status |

### 10.1. Quy trình điều tra nhanh

1. **Đúng đích?** Xác minh context, namespace, tên Job/CronJob và quyền RBAC.
2. **Job có được tạo không?** Với CronJob, đọc schedule, `suspend`, `startingDeadlineSeconds` và lịch sử.
3. **Pod có được tạo và schedule không?** Xem Events, quotas, requests/limits, node.
4. **Mỗi index đang ở đâu?** Đối chiếu `completedIndexes`, `failedIndexes` (nếu có), Pod index và logs.
5. **Vì sao chưa hoàn thành?** Xem exit code, `backoffLimit`, timeout, lỗi storage/DB/network.
6. **Đầu ra có chính xác không?** So sánh tập record, checksum/transaction count, retry trùng.
7. **Sửa ở nguồn khai báo:** Thay manifest/pipeline/logic worker, không chỉ xóa Pod hoặc chạy lại toàn bộ Job một cách mù quáng.

Khi cần chạy lại một batch có tác dụng thực sự, phải xác định **shard nào đã commit**, có thể tái xử lý shard nào và khóa idempotency nào đang áp dụng. Job mới không tự biết thành quả của Job trước nếu hệ thống không lưu lại.

## 11. Vận hành production: capacity, bảo mật và vòng đời dữ liệu

### 11.1. Chọn parallelism dựa trên bottleneck

`parallelism` nên dựa trên tải và khả năng của **hệ thống đích**, không chỉ số CPU node. Ví dụ mỗi worker mở năm kết nối DB, `parallelism=20` có thể mở khoảng 100 kết nối song song, chưa kể các ứng dụng khác. Nếu DB chỉ chịu nổi 40 kết nối cho batch, tăng parallelism có thể **làm chậm** tổng thời gian thay vì nhanh hơn.

Cần theo dõi:

- CPU/RAM requests và limits của mỗi worker.
- Scheduler Pending, node autoscaling, quota và số Pod active.
- IOPS, throughput storage, network egress và tần suất retry.
- DB connection pool, lock contention, rate limit của API bên ngoài.
- Độ lệch thời gian giữa các shard và tổng completion latency.
- Số index thất bại, số attempt/index và tỷ lệ record trùng khi chạy lại.

### 11.2. Quyền RBAC và Secret

Đội chạy Job thường cần `create/get/list/watch` đối với Job/Pod trong namespace phù hợp, không phải toàn quyền cluster-admin. Worker chỉ cần truy cập Kubernetes API nếu công việc thực sự yêu cầu. Khi cần Secret hoặc object storage credentials:

- Ưu tiên Workload Identity hoặc ServiceAccount có quyền tối thiểu; không nhúng token trực tiếp trong YAML/command/log.
- Chỉ mount hoặc cung cấp credential đúng mục đích; kiểm tra RBAC lẫn quyền của dịch vụ ngoài cluster.
- Đặt `securityContext`, resource constraints và network policy theo yêu cầu bảo mật.
- Cẩn thận với log dữ liệu nhạy cảm; các shard có thể in input hoặc kết quả chứa thông tin cá nhân.
- Chọn TTL và log retention hợp lý với quy định audit; dọn Job không đồng nghĩa xóa hết dữ liệu bên ngoài.

### 11.3. Tách kết thúc của Pod và tính đúng đắn của batch

Một Job `Complete` chỉ chứng minh controller quan sát được kết quả thành công theo cơ chế Job. Với dữ liệu quan trọng, cần một bước **reconciliation nghiệp vụ** sau Job:

```text
1. Xác nhận Job Complete và tập index mong đợi.
2. Đọc manifest kết quả đã commit cho từng index.
3. Xác minh số record, checksum và số lỗi nghiệp vụ.
4. Công bố bản kết quả hoàn chỉnh bằng thao tác atomic/transaction.
5. Ghi run-id, phiên bản input, trạng thái, thời gian và người phụ trách.
```

Nếu bước 3 thất bại, báo **batch nghiệp vụ thất bại** dù Job đã `Complete`. Ngược lại, Pod lỗi sau khi đã commit cũng không cho phép chạy lại mà không kiểm tra idempotency.

### 11.4. Dọn dẹp lab an toàn

Chỉ khi đã xác nhận `job-index-lab` thuộc riêng bài thực hành, không có Job đang phục vụ mục đích khác và không cần giữ log:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n job-index-lab \
  get jobs,cronjobs,pods
kubectl --context=kind-lab-k8s delete namespace job-index-lab
```

Xóa namespace yêu cầu xóa **toàn bộ tài nguyên namespaced** bên trong. Nếu namespace được dùng chung, không xóa toàn namespace; chỉ xóa những Job/CronJob demo đã được xác minh quyền sở hữu. Kết quả được ghi ra database hoặc object storage bên ngoài cluster **không tự bị xóa** khi xóa Kubernetes Job.

## 12. Bài tập và tình huống đánh giá

### Bài 1 — Dự đoán số Pod

Một Job `NonIndexed` có `completions=8`, `parallelism=3`. Nếu mỗi lần chạy 10 giây và không lỗi, hãy ước tính thời gian lý tưởng; giải thích tại sao số Pod từng được tạo có thể lớn hơn 8 trong thực tế.

### Bài 2 — Gán record cho index

Một Indexed Job có `completions=4` và 20 record `0..19`. Nếu dùng `recordId % 4` để chia, hãy liệt kê record của mỗi index. Khi `parallelism` đổi từ 2 lên 4 mà `completions` không đổi, mapping dữ liệu có thay đổi không?

### Bài 3 — Retry và đúng một lần

Index 1 ghi xong bốn bản ghi vào database rồi Pod bị mất trước khi controller ghi `Succeeded`. Job tạo Pod thử lại index 1. Hãy đề xuất idempotency key, database constraint và cơ chế commit sao cho chạy lại không tạo dữ liệu trùng.

### Bài 4 — Khi một index lỗi liên tục

Job có `completions=6`, `parallelism=3`, index 4 thất bại vì input không hợp lệ, các index khác đều thành công. So sánh tác động của `backoffLimit` ở cấp Job và `backoffLimitPerIndex`. Khi nào nên đánh dấu batch nghiệp vụ thất bại và khi nào có thể chạy bù chỉ shard 4?

### Bài 5 — Hai tầng concurrency

CronJob chạy mỗi 5 phút, mỗi Job mất 8 phút, mỗi Job có `parallelism=4`. So sánh `Allow`, `Forbid` và `Replace`; giải thích tại sao `Forbid` không có nghĩa “chỉ một Pod đang chạy” và tại sao Job chạy từ `kubectl create job --from=cronjob/...` không phải lịch tạo tự động.

### Bài 6 — Phân tích Job báo Complete nhưng kết quả không đúng

Sau lab Indexed, Job `Complete` với đủ `completedIndexes` nhưng object storage chỉ có 20/24 record. Đề xuất các nguyên nhân: script exit 0 dù ghi lỗi, dữ liệu input thay đổi, partition mapping sai, ghi không atomic hoặc kết quả bị ghi đè. Những phép kiểm tra nào nên chạy trước khi công bố kết quả?

### Bài 7 — Thiết kế production batch

Thiết kế một Indexed Job để xử lý 1.200 tệp với 24 shard. Giả sử mỗi worker request `250m CPU`, `256Mi RAM` và mở hai kết nối DB. Tính nhu cầu resources và số kết nối ở mức `parallelism=6` và `parallelism=12`. Chọn giá trị dựa trên capacity của cluster và DB, đồng thời nêu kế hoạch retry/monitoring/TTL.

## 13. Ghi nhớ trọng tâm

- **`completions` là mục tiêu hoàn thành; `parallelism` là mức đồng thời mong muốn.** Không suy số Pod Ready hay tốc độ thực từ hai số này.
- **NonIndexed** đếm các lần thành công có thể thay thế; **Indexed** yêu cầu hoàn thành các chỉ số xác định từ `0` tới `completions-1`.
- **`JOB_COMPLETION_INDEX`** giúp script chọn phần dữ liệu, nhưng **không bảo đảm chỉ một Pod/attempt từng chạy index đó**.
- **Idempotency là bắt buộc khi có side effect.** Kết hợp run-id, index, record-id, giao dịch/unique constraint và commit có thể kiểm chứng.
- **Retry được điều khiển ở nhiều cấp:** `restartPolicy` của Pod, `backoffLimit` của Job, và `backoffLimitPerIndex` khi cluster hỗ trợ.
- **CronJob lập lịch Job**; `concurrencyPolicy` áp dụng cho các Job cùng CronJob, khác với `parallelism` của Pod bên trong từng Job.
- **Job Complete không tự bảo đảm dữ liệu đúng.** Phải kiểm tra độ bao phủ index, đầu ra và điều kiện nghiệp vụ.
- **Vận hành an toàn** cần quota, resource requests, RBAC/Secret, metrics, TTL/log retention và quy trình chạy lại có kiểm soát.

### Tài liệu tham khảo

- [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/)
- [Kubernetes — Indexed Job for Parallel Processing](https://kubernetes.io/docs/tasks/job/indexed-parallel-processing-static/)
- [Kubernetes — Fine Parallel Processing Using a Work Queue](https://kubernetes.io/docs/tasks/job/fine-parallel-processing-work-queue/)
- [Kubernetes — CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/)
- [Kubernetes — Job API Reference](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/job-v1/)
- [Kubernetes — TTL Controller for Finished Resources](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/)
- [Kubernetes — Resource Requests and Limits](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
