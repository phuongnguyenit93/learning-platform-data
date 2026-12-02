# Đọc mã thoát và phân biệt kết thúc bình thường với lỗi

Trong quá trình điều phối workload, container có thể kết thúc vì ứng dụng đã hoàn thành công việc, vì tiến trình gặp lỗi, vì bị gửi tín hiệu dừng hoặc vì hệ thống buộc phải chấm dứt nó. Muốn hiểu vì sao một container dừng và Kubernetes sẽ làm gì tiếp theo, người vận hành cần đọc **mã thoát (exit code)** cùng trạng thái kết thúc, tín hiệu, chính sách khởi động lại và sự kiện liên quan.

Mã thoát là một tín hiệu quan trọng nhưng không tự giải thích toàn bộ nguyên nhân. Mã `0` thường biểu thị lệnh hoàn thành thành công; mã khác `0` thường biểu thị lỗi hoặc một kết quả đặc biệt do chương trình quy ước. Trong Kubernetes, cùng một mã thoát có thể dẫn tới hành vi khác nhau tùy workload là ứng dụng chạy liên tục hay tác vụ chạy đến khi hoàn thành. Vì vậy, cần kết hợp thông tin từ tiến trình, container và Pod trước khi kết luận.

## 1. Exit code là gì?

Khi một tiến trình kết thúc, hệ điều hành cung cấp trạng thái kết thúc cho tiến trình cha. Với cách dùng phổ biến trong shell, trạng thái này được biểu diễn bằng một số nguyên gọi là exit status hoặc exit code.

- `0`: theo quy ước thông dụng, lệnh hoàn thành thành công.
- Khác `0`: lệnh báo lỗi, không tìm thấy điều kiện mong muốn hoặc trả về một kết quả đặc biệt theo quy ước của chính chương trình.

Quy ước `0` là thành công và khác `0` là không thành công được nhiều công cụ, shell và hệ thống tự động hóa sử dụng. Tuy nhiên, ý nghĩa chi tiết của từng mã khác `0` phụ thuộc vào chương trình. Không nên mặc định rằng mã `1` luôn có cùng ý nghĩa ở mọi ứng dụng.

Ví dụ:

```bash
mkdir -p /tmp/report-output
result=$?
echo "Exit status: $result"
```

`$?` chứa exit status của lệnh vừa chạy. Nếu `mkdir` thành công, kết quả thường là `0`. Nếu lệnh thất bại, chẳng hạn do quyền truy cập hoặc filesystem chỉ đọc, shell thường nhận được mã khác `0`.

### 1.1. Đọc mã thoát trong shell script

Một script có thể kiểm tra mã thoát để quyết định bước tiếp theo:

```bash
./generate-report.sh
result=$?

if [ "$result" -eq 0 ]; then
  echo "Báo cáo đã được tạo"
else
  echo "Tạo báo cáo thất bại, exit code=$result" >&2
  exit "$result"
fi
```

Hãy lưu `$?` ngay sau lệnh cần kiểm tra. Nếu chạy thêm một lệnh trước khi đọc `$?`, giá trị này sẽ bị thay bằng exit status của lệnh mới.

Với pipeline, ví dụ `producer | consumer`, shell thường trả về exit status của lệnh cuối cùng trong pipeline. Trong Bash, có thể bật `pipefail` để pipeline trả về mã khác `0` nếu có một lệnh trong pipeline thất bại:

```bash
set -o pipefail
producer | consumer
pipeline_result=$?
```

Nếu không chú ý quy tắc này, script có thể báo thành công dù lệnh tạo dữ liệu đầu vào đã thất bại nhưng lệnh cuối vẫn kết thúc với mã `0`.

### 1.2. Mã thoát không phải lúc nào cũng có nghĩa là tiến trình bị crash

Một chương trình có thể kết thúc với mã khác `0` như một kết quả hợp lệ theo mục đích của nó. Ví dụ, `grep` thường trả về `1` khi không tìm thấy dòng khớp; đây có thể là kết quả mà script đang tìm kiếm chứ không phải sự cố của máy. Một số công cụ dùng mã khác nhau để biểu diễn khác biệt dữ liệu, đầu vào không hợp lệ hoặc trạng thái cần xử lý.

Vì vậy, khi chẩn đoán cần biết chương trình nào đã kết thúc, mã đó được tài liệu của chương trình định nghĩa ra sao và tiến trình kết thúc theo cách nào. Mã thoát không thay thế log hoặc thông tin ngữ cảnh.

## 2. Kết thúc bình thường và kết thúc do lỗi

### 2.1. Hoàn thành bình thường

Tiến trình hoàn thành công việc được giao và trả về `0`. Ví dụ: một Job xuất báo cáo, một tác vụ đồng bộ kết thúc, hoặc một chương trình chuyển đổi tệp đã xử lý xong dữ liệu.

Đối với tác vụ có điểm bắt đầu và kết thúc rõ ràng, kết thúc với mã `0` thường là tín hiệu thành công. Đối với server hoặc worker chạy liên tục, tiến trình kết thúc dù trả về `0` vẫn có thể là bất thường về mặt vận hành vì dịch vụ không còn tiến trình để phục vụ yêu cầu.

### 2.2. Kết thúc do lỗi

Tiến trình có thể trả về mã khác `0` khi không hoàn thành công việc. Nguyên nhân thường gặp gồm:

- Tham số hoặc cấu hình không hợp lệ.
- Không đọc được tệp, thiếu quyền hoặc thiếu biến môi trường bắt buộc.
- Không kết nối được database, API hoặc dịch vụ phụ thuộc.
- Lỗi dữ liệu đầu vào, lỗi logic hoặc ngoại lệ không được xử lý.
- Không đủ tài nguyên, chẳng hạn bộ nhớ hoặc dung lượng lưu trữ.
- Tiến trình bị hệ thống hoặc người vận hành chấm dứt.

Mã thoát có thể giúp phân loại lỗi, nhưng cần đọc stderr, log ứng dụng, event và trạng thái tài nguyên để tìm nguyên nhân gốc.

### 2.3. Kết thúc do tín hiệu

Trên hệ điều hành kiểu Unix, tiến trình có thể kết thúc sau khi nhận một signal. Hai tín hiệu thường gặp trong vòng đời container là:

- `SIGTERM` (signal 15): yêu cầu tiến trình kết thúc có trật tự. Ứng dụng có thể bắt tín hiệu, ngừng nhận công việc mới, hoàn tất hoặc hủy công việc đang chạy và đóng kết nối.
- `SIGKILL` (signal 9): buộc tiến trình kết thúc ngay; tiến trình không thể bắt hoặc xử lý tín hiệu này.

Trong nhiều shell và môi trường container, việc kết thúc do signal thường được biểu diễn bằng quy ước `128 + số hiệu signal`. Theo quy ước đó, `143` thường tương ứng với `SIGTERM` và `137` thường tương ứng với `SIGKILL`. Đây là quy ước biểu diễn phổ biến, không phải cách duy nhất để xác định nguyên nhân; cần xem thêm trường `signal`, `reason` và sự kiện của container runtime hoặc Kubernetes.

`137` không tự động chứng minh container bị OOM. Tiến trình có thể bị `SIGKILL` vì hết thời gian graceful shutdown, do người vận hành hoặc hệ thống gửi tín hiệu, hoặc do cơ chế quản lý tài nguyên. Nếu Kubernetes báo `reason: OOMKilled`, đó là bằng chứng rõ hơn cho thấy container bị kết thúc do vượt giới hạn bộ nhớ hoặc bị hệ thống OOM kill. Cũng cần nhớ rằng ứng dụng có thể tự trả về một mã số giống mã quy ước do signal; chỉ nhìn con số là chưa đủ.

## 3. Container ghi nhận kết thúc như thế nào?

Container runtime theo dõi tiến trình chính của container. Khi tiến trình chính kết thúc, container chuyển sang trạng thái đã kết thúc. Kubernetes nhận trạng thái này và cập nhật thông tin container trong Pod.

Một mục `containerStatuses` có thể chứa:

- `state`: trạng thái hiện tại của container, ví dụ `running`, `waiting` hoặc `terminated`.
- `lastState`: trạng thái trước đó, thường hữu ích khi container đã được khởi động lại.
- `restartCount`: số lần container đã được khởi động lại trong Pod.
- `ready`: container có được xem là sẵn sàng theo điều kiện hiện tại hay không.

Khi container kết thúc, đối tượng `terminated` có thể ghi nhận các trường:

| Trường | Ý nghĩa |
| --- | --- |
| `exitCode` | Mã thoát của tiến trình trong container |
| `reason` | Lý do kết thúc do runtime/Kubernetes ghi nhận, ví dụ `Completed`, `Error` hoặc `OOMKilled` |
| `signal` | Số hiệu signal nếu kết thúc được ghi nhận theo signal |
| `message` | Thông tin bổ sung về kết thúc nếu có |
| `startedAt` | Thời điểm container bắt đầu |
| `finishedAt` | Thời điểm container kết thúc |

Ví dụ rút gọn về trạng thái của một container đã kết thúc:

```yaml
state:
  terminated:
    exitCode: 1
    reason: Error
    message: "Unable to connect to database"
    startedAt: "2026-12-02T02:00:00Z"
    finishedAt: "2026-12-02T02:00:08Z"
lastState: {}
restartCount: 0
ready: false
```

Đây là ví dụ minh họa các trường thường gặp, không phải manifest để tạo Pod. `state` mô tả trạng thái hiện tại; sau khi container được khởi động lại, thông tin lần kết thúc trước có thể xuất hiện trong `lastState.terminated` trong khi `state` hiện tại là `running` hoặc `waiting`.

## 4. Exit code, trạng thái Pod và chính sách restart

### 4.1. Phân biệt container state với Pod phase

Container có trạng thái riêng; Pod có phase tóm tắt vòng đời của Pod. Các phase phổ biến gồm `Pending`, `Running`, `Succeeded`, `Failed` và `Unknown`.

- `Running` nghĩa là Pod đã được gán node và các container đã được tạo; ít nhất một container đang chạy hoặc đang trong quá trình khởi động/khởi động lại. Nó không bảo đảm ứng dụng đã sẵn sàng nhận lưu lượng.
- `Succeeded` nghĩa là tất cả container trong Pod đã kết thúc thành công và sẽ không được khởi động lại.
- `Failed` nghĩa là tất cả container đã kết thúc và ít nhất một container kết thúc thất bại.
- `Pending` bao gồm giai đoạn chờ lập lịch hoặc chờ thiết lập môi trường và image.
- `Unknown` thể hiện Kubernetes không xác định được trạng thái Pod, thường liên quan đến giao tiếp với node.

Không nên suy ra kết quả nghiệp vụ chỉ từ Pod phase. Ví dụ, một Job có thể `Succeeded` vì tiến trình trả về `0`, nhưng điều đó không chứng minh báo cáo đã được gửi đến đúng người nhận nếu ứng dụng ghi mã thoát thành công quá sớm hoặc không kiểm tra kết quả cuối.

### 4.2. Restart policy quyết định hành vi sau khi container kết thúc

`restartPolicy` được khai báo ở cấp Pod và ảnh hưởng đến cách kubelet xử lý container kết thúc:

| Chính sách | Hành vi |
| --- | --- |
| `Always` | Khởi động lại container khi nó kết thúc, kể cả exit code là `0` |
| `OnFailure` | Khởi động lại container khi nó kết thúc với mã khác `0` |
| `Never` | Không khởi động lại container trong Pod đó |

Giá trị mặc định của Pod là `Always`. Deployment và các workload phục vụ ứng dụng chạy liên tục thường dùng chính sách này. Với Job, `restartPolicy` của Pod template phải là `OnFailure` hoặc `Never`.

Ví dụ, một web server chạy trong Deployment thường cần sống lâu. Nếu tiến trình server kết thúc với mã `0`, Kubernetes vẫn khởi động lại container theo `Always`, vì mục tiêu của workload là duy trì dịch vụ. Trong khi đó, một chương trình tạo báo cáo chạy trong Job có thể kết thúc với mã `0`; Job ghi nhận hoàn thành và không cần chạy lại cùng tác vụ.

### 4.3. Restart container khác với tạo Pod mới

Khi container trong Pod bị kết thúc, kubelet có thể khởi động lại container ngay trong Pod đó theo `restartPolicy`. Pod vẫn có cùng danh tính và UID. Nếu Pod bị xóa hoặc controller thay thế Pod, Pod mới có UID mới và có thể được lập lịch trên node khác.

Với Job, nếu dùng `restartPolicy: OnFailure`, kubelet có thể khởi động lại container bên trong Pod. Nếu dùng `Never`, Job controller có thể tạo Pod mới cho lần thử tiếp theo. Điều này ảnh hưởng đến cách đọc log, `restartCount`, số Pod và cách dữ liệu tạm trong Pod được giữ hoặc mất.

## 5. Workload chạy liên tục và tác vụ chạy đến khi hoàn thành

### 5.1. Deployment: tiến trình kết thúc thường là dấu hiệu cần điều tra

Deployment phù hợp với ứng dụng chạy liên tục như API, web server hoặc worker chờ thông điệp. Pod của Deployment thường dùng `restartPolicy: Always`. Nếu tiến trình chính kết thúc, kubelet khởi động lại container. Nếu lỗi lặp đi lặp lại, thời gian chờ giữa các lần restart tăng dần và trạng thái có thể hiển thị `CrashLoopBackOff`.

`CrashLoopBackOff` là trạng thái chờ với cơ chế backoff sau nhiều lần khởi động thất bại; nó không phải exit code và cũng không phải Pod phase. Để hiểu nguyên nhân, cần đọc `lastState.terminated`, log của lần chạy trước, cấu hình và event.

### 5.2. Job: mã thoát xác định kết quả của tác vụ

Job quản lý một hoặc nhiều Pod để thực hiện công việc đến khi đạt số lần hoàn thành mong muốn. Exit code `0` thường cho biết một lần thực thi thành công; mã khác `0` báo lần thực thi thất bại và Job controller có thể thử lại theo cấu hình.

Ví dụ Job đơn giản:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: generate-report
spec:
  backoffLimit: 3
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: report
          image: example/report-tool:1.0
          command: ["/app/generate-report"]
```

Trong ví dụ, `restartPolicy: Never` để mỗi lần thử thất bại được Job controller thể hiện bằng Pod mới. `backoffLimit` giới hạn số lần thử lại thất bại theo chính sách Job. Image và đường dẫn lệnh chỉ là giá trị minh họa; cần thay bằng ứng dụng thực tế.

Không nên dùng Job để chạy một tiến trình server cần tồn tại liên tục, cũng không nên dùng Deployment cho tác vụ batch cần ghi nhận rõ số lần hoàn thành. Chọn đúng loại workload giúp diễn giải exit code và hành vi restart chính xác hơn.

## 6. Probe không phải exit code

Kubernetes sử dụng probe để đánh giá trạng thái ứng dụng. Probe tạo ra kết quả kiểm tra và có thể dẫn đến hành động của kubelet, nhưng kết quả probe không đồng nghĩa với mã thoát của tiến trình chính.

- **Startup probe** cho phép ứng dụng có thời gian khởi động. Khi startup probe chưa thành công, liveness và readiness probe chưa được thực hiện theo cơ chế thông thường.
- **Readiness probe** quyết định container/Pod có sẵn sàng nhận lưu lượng hay không. Probe thất bại làm workload không được xem là sẵn sàng; bản thân nó không yêu cầu khởi động lại container.
- **Liveness probe** phát hiện tiến trình không còn hoạt động đúng cách. Khi vượt ngưỡng thất bại, kubelet có thể chấm dứt và khởi động lại container theo chính sách.

Nếu liveness probe thất bại, container có thể bị dừng dù tiến trình chưa tự trả về mã lỗi. Khi đó cần đọc event như `Liveness probe failed` và thời điểm kết thúc để hiểu hành động đến từ probe. Một ứng dụng có thể vẫn chạy nhưng không sẵn sàng; readiness probe giúp ngừng gửi lưu lượng đến nó mà không nhất thiết restart.

## 7. Graceful termination và tín hiệu dừng

Khi Pod bị xóa hoặc cần kết thúc, Kubernetes yêu cầu container dừng có trật tự. Kubelet thực hiện quy trình kết thúc, thường gửi tín hiệu `SIGTERM` tới tiến trình chính của container và chờ trong khoảng `terminationGracePeriodSeconds`. Nếu tiến trình chưa kết thúc khi hết thời gian, runtime có thể gửi `SIGKILL` để buộc dừng.

Ứng dụng chạy trong container nên:

1. Nhận và xử lý `SIGTERM`.
2. Ngừng nhận request hoặc công việc mới.
3. Hoàn tất hoặc hủy an toàn công việc đang xử lý.
4. Commit/rollback transaction phù hợp và đóng kết nối.
5. Ghi log kết thúc rồi thoát trong thời gian cho phép.

Ví dụ cấu hình thời gian chờ:

```yaml
spec:
  terminationGracePeriodSeconds: 30
  containers:
    - name: api
      image: example/api:1.0
```

Đoạn YAML chỉ minh họa các trường trong Pod spec. Giá trị `30` giây cần được chọn dựa trên thời gian dừng thực tế của ứng dụng. Nếu ứng dụng cần lâu hơn, cần điều chỉnh thời gian và bảo đảm quy trình triển khai, autoscaling hoặc node maintenance có tính đến thời gian này.

Tiến trình chính trong container thường chạy với PID 1 trong PID namespace của container. Một số chương trình shell hoặc wrapper không chuyển tiếp signal đúng cách tới tiến trình con. Cần dùng dạng thực thi phù hợp, chuyển tiếp signal hoặc một init process nhẹ khi cần quản lý tiến trình con. Nếu ứng dụng không nhận được `SIGTERM`, nó có thể bị `SIGKILL` khi hết grace period và thường được quan sát với mã `137`.

## 8. Cách chẩn đoán container đã kết thúc

Không kết luận chỉ từ cột `STATUS` hoặc `EXIT CODE`. Hãy thu thập bằng chứng theo trình tự:

1. Xác định workload là Deployment, StatefulSet, DaemonSet hay Job; mục tiêu của tiến trình là chạy liên tục hay hoàn thành một tác vụ.
2. Xem Pod phase, trạng thái container hiện tại, `lastState`, `restartCount`, exit code, reason và thời điểm bắt đầu/kết thúc.
3. Đọc log của container hiện tại và log của lần chạy trước.
4. Xem event để biết container tự kết thúc, bị probe chấm dứt, thiếu tài nguyên, không mount được volume hay bị node ảnh hưởng.
5. Đối chiếu cấu hình command/args, biến môi trường, Secret, quyền truy cập và các dịch vụ phụ thuộc.
6. Kiểm tra giới hạn CPU/bộ nhớ, dung lượng đĩa và trạng thái node.
7. Chọn hành động dựa trên nguyên nhân; sửa cấu hình hoặc lỗi ứng dụng trước khi tăng restart hoặc scale một cách mù quáng.

Các lệnh thường dùng:

```bash
# Trạng thái Pod và node đang chạy
kubectl get pod <pod-name> -n <namespace> -o wide

# Chi tiết trạng thái container, exit code và event
kubectl describe pod <pod-name> -n <namespace>

# Đọc log của container hiện tại
kubectl logs <pod-name> -c <container-name> -n <namespace>

# Đọc log của lần chạy container trước sau khi restart
kubectl logs <pod-name> -c <container-name> -n <namespace> --previous

# Xem Pod YAML, đặc biệt state, lastState và restartCount
kubectl get pod <pod-name> -n <namespace> -o yaml

# Xem event gần đây trong namespace
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

Nếu Pod đã bị xóa và controller tạo Pod mới, log của Pod cũ có thể không còn qua lệnh `kubectl logs --previous` trên Pod mới. Khi cần điều tra lâu dài, nên chuyển log tới hệ thống tập trung có retention phù hợp.

## 9. Bảng gợi ý đọc một số mã và lý do kết thúc

| Dấu hiệu | Cách diễn giải ban đầu | Cần kiểm tra thêm |
| --- | --- | --- |
| `exitCode: 0`, `reason: Completed` | Tiến trình kết thúc thành công theo quy ước của nó | Job có đạt kết quả nghiệp vụ mong muốn không? Nếu là Deployment, vì sao tiến trình server lại thoát? |
| `exitCode: 1`, `reason: Error` | Tiến trình báo lỗi tổng quát hoặc điều kiện không thành công | stderr, log, cấu hình, lỗi phụ thuộc và tài liệu mã thoát của ứng dụng |
| `exitCode: 2` | Có thể là tham số sai hoặc lỗi theo quy ước của chương trình | Cú pháp command/args và tài liệu của chương trình; không giả định ý nghĩa phổ quát |
| `exitCode: 137` | Thường liên quan `SIGKILL` theo quy ước `128 + 9` | `reason` có phải `OOMKilled` không, event, memory limit, thời điểm hết grace period và thao tác dừng |
| `exitCode: 143` | Thường liên quan `SIGTERM` theo quy ước `128 + 15` | Pod có đang bị xóa/rollout không, ứng dụng có graceful shutdown không, thời gian dừng có phù hợp không |
| `reason: OOMKilled` | Container bị kết thúc do cơ chế OOM | Memory usage, memory limit, giới hạn node và xu hướng tăng bộ nhớ |
| `CrashLoopBackOff` | Container liên tục kết thúc và kubelet đang backoff trước lần restart tiếp theo | `lastState.terminated`, log `--previous`, probes, command/args và cấu hình |
| `reason: Error` nhưng exit code `0` | Có thể có hành động kết thúc hoặc ngữ cảnh khác cần xem xét | Signal, event, runtime và trạng thái Pod; không chỉ dựa vào một trường |

Bảng này là gợi ý điều tra, không phải từ điển mã thoát áp dụng cho mọi image hoặc runtime. `reason`, `signal`, log và event cung cấp ngữ cảnh để diễn giải con số.

## 10. Những lỗi chẩn đoán thường gặp

- **Cho rằng mọi mã khác `0` đều là crash.** Một số công cụ dùng mã khác `0` để biểu diễn kết quả như không tìm thấy dữ liệu. Hãy kiểm tra hợp đồng của lệnh.
- **Cho rằng `137` luôn là OOM.** `137` thường biểu diễn `SIGKILL`; cần xác minh `reason: OOMKilled`, event và mức sử dụng bộ nhớ.
- **Cho rằng `CrashLoopBackOff` là exit code.** Đây là trạng thái chờ/backoff; mã thoát của lần chạy trước nằm trong trạng thái terminated.
- **Cho rằng Pod `Running` đồng nghĩa ứng dụng khỏe.** Cần kiểm tra readiness, probe, endpoint và khả năng phục vụ request.
- **Cho rằng exit `0` luôn là đúng với mọi workload.** Với Job, đó thường là hoàn thành; với server trong Deployment, tiến trình kết thúc có thể khiến dịch vụ bị gián đoạn và bị restart.
- **Chỉ xem log hiện tại.** Sau khi container restart, nguyên nhân thường nằm trong log của lần chạy trước; dùng `--previous` khi container trước vẫn thuộc cùng Pod.
- **Không xử lý SIGTERM.** Ứng dụng có thể bị buộc dừng sau grace period, dẫn đến mất công việc chưa hoàn tất hoặc trạng thái xử lý không rõ ràng.
- **Đặt liveness probe quá nhạy.** Probe có thể liên tục khởi động lại ứng dụng đang chậm do tải hoặc phụ thuộc tạm thời, khiến sự cố nặng hơn.

## 11. Bài thực hành

### Bài 1: Quan sát exit status trong shell

Chạy một lệnh thành công và một lệnh thất bại, sau đó đọc `$?` ngay sau từng lệnh. Thử pipeline có lệnh đầu thất bại và lệnh cuối thành công; so sánh kết quả khi bật và không bật `set -o pipefail`.

Trả lời: Vì sao cần lưu `$?` ngay sau lệnh? Exit code có thể cho biết lỗi nằm ở bước nào hay không?

### Bài 2: Quan sát Job thành công và thất bại

Tạo hai Job thử nghiệm: một Job kết thúc với `exit 0`, một Job kết thúc với `exit 1`. Dùng `kubectl get jobs,pods`, `kubectl describe pod` và `kubectl logs` để so sánh kết quả. Thử `restartPolicy: Never` và quan sát Job controller tạo Pod mới khi lần chạy thất bại, tùy `backoffLimit`.

Trả lời: Job nào được xem là hoàn thành? Job nào tiếp tục thử lại? Mã thoát xuất hiện ở trường nào?

### Bài 3: Phân biệt restart với kết thúc Job

Tạo một workload chạy liên tục có tiến trình kết thúc với mã `0`, rồi quan sát hành vi restart theo `restartPolicy: Always`. So sánh với Job có cùng tiến trình kết thúc mã `0`.

Trả lời: Vì sao cùng exit code nhưng kết quả điều phối khác nhau?

### Bài 4: Điều tra một lần restart

Chọn một Pod có container đã restart hoặc dùng môi trường lab để tạo một lần kết thúc có kiểm soát. Thu thập `restartCount`, `lastState.terminated.exitCode`, `reason`, `finishedAt`, log `--previous` và event. Viết một kết luận ngắn chỉ ra bằng chứng nào cho thấy tiến trình tự thoát, bị signal, bị OOM hoặc bị probe chấm dứt.

Không cố tình gây OOM hoặc dừng workload production để làm bài thực hành. Dùng namespace lab và tài nguyên thử nghiệm có thể xóa được.

## 12. Checklist khi đọc mã thoát

- [ ] Tôi đã xác định đúng tiến trình và container kết thúc chưa?
- [ ] Workload này là tác vụ chạy đến khi hoàn thành hay dịch vụ chạy liên tục?
- [ ] Tôi đã xem `exitCode`, `reason`, `signal`, `message` và thời điểm kết thúc chưa?
- [ ] Tôi đã xem `lastState` và `restartCount` nếu container đã restart chưa?
- [ ] Tôi đã đọc log của lần chạy trước và event liên quan chưa?
- [ ] Tôi đã phân biệt lỗi do ứng dụng, probe, OOM, signal dừng hoặc node chưa?
- [ ] `restartPolicy`, Job `backoffLimit` và mục tiêu workload có phù hợp không?
- [ ] Ứng dụng có xử lý SIGTERM và hoàn tất công việc trong grace period không?
- [ ] Tôi có bằng chứng về nguyên nhân trước khi thay đổi restart, resource limit hoặc rollout không?

Người học nắm vững chủ đề khi có thể giải thích exit code theo hợp đồng của chương trình, phân biệt tiến trình hoàn thành với tiến trình bị lỗi hoặc bị signal, đọc được trạng thái container trong Kubernetes và dự đoán hành vi restart dựa trên loại workload cùng `restartPolicy`. Đây là kỹ năng quan trọng để vận hành vòng đời workload, tự phục hồi và chẩn đoán sự cố trên cluster.
