# CrashLoopBackOff, lỗi command và ứng dụng thoát ngay sau khi chạy

Trong Kubernetes, một Deployment có thể tạo Pod thành công nhưng container bên trong liên tục chạy rồi thoát. `kubectl get pods` thường hiển thị `CrashLoopBackOff`, số lần `RESTARTS` tăng và lưu lượng không đến được ứng dụng. Có trường hợp log chứa exception rõ ràng; cũng có trường hợp container thoát với mã `0`, không hề có lỗi ứng dụng, nhưng vẫn bị khởi động lại.

Bài học thuộc chương **Chẩn đoán workload**: đi từ tín hiệu của Pod đến nguyên nhân gốc, đặc biệt là **lỗi command/args**, **process kết thúc quá sớm**, **ứng dụng tự crash**, **probe khiến kubelet khởi động lại**, và các tình huống dễ nhầm như thiếu tài nguyên hoặc sai image. Đây là kỹ năng nền tảng khi triển khai và khắc phục sự cố workload theo nguyên tắc **trạng thái mong muốn** và **vận hành an toàn** trên Kubernetes.

## 1. Hiểu đúng vòng đời container và CrashLoopBackOff

Kubernetes không chạy một Deployment như một process duy nhất. Deployment quản lý ReplicaSet, ReplicaSet quản lý Pod; kubelet trên Node chịu trách nhiệm chạy và giám sát các container của Pod. Nếu container kết thúc mà chính sách khởi động lại yêu cầu chạy tiếp, kubelet thử chạy lại; khi lặp liên tục, kubelet tăng thời gian chờ giữa các lần thử để tránh khởi động quá dày.

```mermaid
flowchart TD
    D["Deployment: trạng thái mong muốn"] --> R["ReplicaSet"]
    R --> P["Pod đã được scheduling"]
    P --> S["Kubelet tạo và khởi động container"]
    S --> X{"Process còn chạy?"}
    X -->|Có| H["Đánh giá startup/liveness/readiness"]
    H -->|Liveness/startup thất bại đủ ngưỡng| K["Kubelet kết thúc container"]
    H -->|Đạt yêu cầu| OK["Pod có thể Ready, phục vụ traffic"]
    X -->|Thoát với exit code| T["Container terminated"]
    K --> T
    T --> RP{"restartPolicy và kết quả có yêu cầu restart?"}
    RP -->|Có| B["Chờ backoff rồi chạy lại"]
    B --> S
    RP -->|Không| E["Giữ trạng thái terminated"]
```

**`CrashLoopBackOff` là lý do chờ khởi động lại container, không phải giá trị `phase` của Pod.** Pod vẫn có thể có `status.phase=Running` trong lúc một container đang chờ restart. Dòng `STATUS` của `kubectl get pods` là cách trình bày tình trạng dễ đọc, không thay thế các trường `status.containerStatuses[*]`.

Những trường cần đối chiếu:

| Trường / dấu hiệu | Ý nghĩa chẩn đoán |
| --- | --- |
| `state.waiting.reason=CrashLoopBackOff` | Container đang ở pha chờ vì những lần chạy trước liên tục kết thúc; chưa cho biết nguyên nhân kết thúc |
| `lastState.terminated.reason` | Lý do lần kết thúc trước, ví dụ `Error`, `Completed`, `OOMKilled` |
| `lastState.terminated.exitCode` | Mã thoát của process; `0` có thể là kết thúc bình thường nhưng không phù hợp với Deployment |
| `lastState.terminated.startedAt` / `finishedAt` | Xác định thời gian sống của lần chạy trước; vài giây thường gợi ý lỗi startup hoặc command |
| `restartCount` | Tổng số lần container đã restart kể từ khi Pod tồn tại theo thông tin kubelet, có thể được hiệu chỉnh trong một số tình huống |
| `state.waiting.message`, Event | Thông điệp lỗi khởi tạo hoặc đợi chạy lại; hữu ích khi container chưa tạo được process |
| `status.conditions`, `Ready` | Cho biết Pod có sẵn sàng nhận traffic hay không; readiness chưa đạt tự nó không gây restart |

**Phân biệt lỗi xảy ra ở các giai đoạn:**

- **Không tạo/chạy được process:** lỗi executable không tồn tại, permission, entrypoint, runtime; thường thấy `CreateContainerError`, `RunContainerError` hoặc Event phù hợp. Không phải trường hợp nào cũng hiện `CrashLoopBackOff`.
- **Process chạy rồi thoát:** container có `lastState.terminated`, có thể có log lần chạy trước; lặp lại với `restartPolicy=Always` dễ dẫn tới `CrashLoopBackOff`.
- **Kubelet chủ động restart sau probe:** process có thể vẫn khỏe ở góc nhìn khác nhưng `livenessProbe` hoặc `startupProbe` thất bại đủ ngưỡng, kubelet kết thúc và khởi động lại container.
- **Image không kéo được:** `ErrImagePull` / `ImagePullBackOff` là lỗi trước khi chạy container; phải đi theo hướng kiểm tra registry, image và `imagePullSecrets`.

## 2. Chẩn đoán theo thứ tự: trạng thái → lần chạy trước → cấu hình → nguyên nhân

Giả sử namespace là `app`, Deployment là `api` và container ứng dụng cũng tên `api`. Thay các giá trị này bằng tên thực tế. Những lệnh sau chỉ đọc trạng thái và log.

### Bước 1: Xác định đúng Pod và container

```bash
kubectl config current-context
kubectl -n app get deployment api -o wide
kubectl -n app get pods -l app=api -o wide
kubectl -n app describe deployment api
```

Không chọn Pod chỉ vì nó có tên tương tự; một lần rollout có thể tạo nhiều ReplicaSet và Pod. Xem label, owner và thời điểm tạo để chọn **đúng Pod đang bị lỗi**. Trong các ví dụ tiếp theo, `api-7cb4d6f9cd-r6vsk` đại diện cho tên Pod thực.

```bash
kubectl -n app get pod api-7cb4d6f9cd-r6vsk -o wide
kubectl -n app describe pod api-7cb4d6f9cd-r6vsk
kubectl -n app get pod api-7cb4d6f9cd-r6vsk -o yaml
```

Trong `describe`, tìm các mục `Containers`, `State`, `Last State`, `Exit Code`, `Restart Count`, `Liveness`, `Startup`, `Readiness` và `Events`. Với Pod nhiều container (sidecar, proxy, application), xem **container nào restart** trước khi truy log.

Có thể lấy gọn trạng thái tất cả container bằng JSONPath:

```bash
kubectl -n app get pod api-7cb4d6f9cd-r6vsk \
  -o jsonpath='{range .status.containerStatuses[*]}container={.name} ready={.ready} restarts={.restartCount} waiting={.state.waiting.reason} currentTerminated={.state.terminated.reason} lastReason={.lastState.terminated.reason} lastExit={.lastState.terminated.exitCode} lastStarted={.lastState.terminated.startedAt} lastFinished={.lastState.terminated.finishedAt}{"\n"}{end}'
```

Trên PowerShell hoặc môi trường khác, cú pháp dấu nháy của lệnh nhiều dòng có thể cần điều chỉnh; `kubectl describe pod` và `kubectl get pod -o yaml` luôn là cách đối chiếu dễ đọc. Bản thân một lần chụp trạng thái có thể bắt trúng pha chờ hoặc pha đang chạy; nên quan sát thêm theo thời gian.

### Bước 2: Đọc log đúng phiên container

```bash
# Log của phiên container hiện tại, nếu container đang chạy.
kubectl -n app logs api-7cb4d6f9cd-r6vsk -c api --timestamps --tail=200

# Log của phiên container đã kết thúc ngay trước phiên hiện tại.
kubectl -n app logs api-7cb4d6f9cd-r6vsk -c api --previous --timestamps --tail=200

# Event và thông tin kubelet.
kubectl -n app describe pod api-7cb4d6f9cd-r6vsk
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

`--previous` đặc biệt quan trọng: khi container vừa khởi động lại, log hiện tại có thể trống trong khi stack trace nằm ở phiên trước. Tuy nhiên, kubelet thường chỉ cung cấp **log của phiên trước gần nhất** theo cơ chế lưu log của Node; nó không phải kho log vô hạn. Nếu trước đó chưa có phiên container để đọc hoặc log đã bị xoay/xóa, lệnh có thể báo lỗi: đây là giới hạn dữ liệu, không chứng minh ứng dụng không có log.

Nếu có nhiều container trong Pod, `-c api` giúp tránh đọc nhầm sidecar. Với container chưa từng bắt đầu (ví dụ executable không tồn tại trước khi process chạy), log ứng dụng có thể trống; chuyển sang Event và `state.waiting.message`.

### Bước 3: Đọc command, args, image và probe đang chạy

```bash
kubectl -n app get pod api-7cb4d6f9cd-r6vsk -o yaml
kubectl -n app get deployment api -o yaml
```

Tìm ở `spec.containers[]` của Pod và `spec.template.spec.containers[]` của Deployment:

- `image` và image tag/digest thực tế;
- `command`, `args`, `workingDir`;
- `env`, `envFrom`, `volumeMounts`, volume, ConfigMap/Secret được tham chiếu;
- `resources.requests` / `resources.limits`;
- `startupProbe`, `livenessProbe`, `readinessProbe`;
- `restartPolicy`.

Pod hiện tại có thể thuộc ReplicaSet **cũ**; so thông tin Pod/ReplicaSet với template của Deployment khi điều tra rollout. Đọc thêm `kubectl -n app rollout status deployment/api --timeout=60s` để xem rollout có đạt yêu cầu hay không; lệnh này chỉ theo dõi trạng thái.

### Bước 4: Kết luận có chứng cứ

Một kết luận dùng được trong incident nên có dạng: *“Pod X / container Y restart N lần; lần trước kết thúc exit code Z, reason R lúc T; log/Event chỉ ra lỗi M; spec đang truyền command/args hoặc probe P; giả thuyết gốc là Q.”* Khi bằng chứng chưa đủ, ghi rõ điều nào là triệu chứng và điều nào chỉ là giả thuyết.

## 3. Lỗi command và args: nguyên nhân thường bị bỏ qua

Kubernetes định nghĩa `command` là phần thay thế **ENTRYPOINT** của image; `args` thay thế **CMD** của image. Các phần tử là chuỗi tham số được truyền khi khởi tạo process. Kubernetes **không tự tạo shell** để phân tích các lệnh này.

| Dockerfile / Kubernetes | Vai trò | Lưu ý |
| --- | --- | --- |
| `ENTRYPOINT` trong image | Executable mặc định | Bị override khi khai báo `command` trong Pod |
| `CMD` trong image | Default argument hoặc default command tùy cấu hình image | Bị override bởi `args` trong Pod |
| `command: ["/app/server"]` | Chọn executable | Phải tồn tại trong filesystem của image và chạy được |
| `args: ["--port", "8080"]` | Tham số cho executable | Mỗi phần tử là một đối số; không tự tách bởi dấu cách |
| `command: ["/bin/sh", "-c"]` | Chủ động sử dụng shell | Chỉ hoạt động khi image có `/bin/sh` |

### 3.1. Nhầm cả chuỗi command thành tên executable

**Sai:**

```yaml
spec:
  containers:
    - name: api
      image: registry.example.com/team/api:1.4.2
      command: ["/app/server --port 8080"]
```

Kubelet/runtime cố tìm executable có tên tương ứng **toàn bộ chuỗi** `/app/server --port 8080`, thay vì chạy `/app/server` với hai tham số.

**Đúng:**

```yaml
spec:
  containers:
    - name: api
      image: registry.example.com/team/api:1.4.2
      command: ["/app/server"]
      args: ["--port", "8080"]
```

Ngoài ra có thể giữ ENTRYPOINT đúng của image, chỉ khai báo `args` nếu muốn thay tham số. Cần kiểm tra cấu hình image đã build (ENTRYPOINT/CMD) và manifest đang triển khai, tránh override một entrypoint có nhiệm vụ khởi tạo bắt buộc.

### 3.2. Tưởng Kubernetes sẽ hiểu cú pháp shell

**Sai nếu kỳ vọng tự chạy cả pipeline:**

```yaml
command: ["echo", "ready && /app/server"]
```

Với cấu hình này, `echo` chỉ nhận một chuỗi đối số, in ra rồi thoát; `/app/server` không được chạy. Nếu Pod thuộc Deployment, container có thể bị restart dù exit code bằng `0`.

**Đúng khi thực sự cần shell và image có shell:**

```yaml
command: ["/bin/sh", "-c"]
args:
  - |
    echo "Starting API"
    exec /app/server --port 8080
```

Dùng `exec` để shell nhường vị trí PID 1 cho process ứng dụng; ứng dụng sẽ nhận tín hiệu dừng trực tiếp, giúp graceful shutdown đúng hơn. Với image tối giản hoặc distroless, **có thể không có `/bin/sh`**; khi đó dùng executable trực tiếp hoặc sửa image/build pipeline để có entrypoint hợp lệ.

### 3.3. Executable không tìm thấy hoặc không chạy được

Dấu hiệu trên `kubectl describe pod` hoặc Event:

```text
Error: failed to start container ...
exec: "/app/server": stat /app/server: no such file or directory
```

hoặc:

```text
exec: "/app/server": permission denied
```

Nguyên nhân có thể là đường dẫn sai, copy artifact sai stage trong multi-stage build, chưa gắn bit thực thi, mount đè lên đường dẫn binary, hoặc executable yêu cầu interpreter/library không tồn tại. Một số trường hợp báo `exec format error` khi binary không đúng kiến trúc, định dạng hoặc shebang.

Để khoanh vùng, xác minh **bằng chứng không cần sửa cụm**: image digest, Dockerfile/build artifact đã phát hành, `command`, `args`, `workingDir`, volume mount và kiến trúc Node. Các image không có shell hoặc container chết quá nhanh có thể không `kubectl exec` được; trong môi trường có quyền, `kubectl debug` bằng ephemeral container hoặc chạy Pod chẩn đoán là tùy chọn cần tuân thủ chính sách vận hành. Không xem việc không `exec` được là bằng chứng API server bị lỗi.

### 3.4. Relative path và working directory

Với `command: ["./server"]`, đường dẫn tương đối phụ thuộc working directory của container. Nếu image đổi `WORKDIR` hoặc Pod cấu hình `workingDir` khác, lỗi có thể chỉ xuất hiện sau rollout. Khi có thể, dùng đường dẫn tuyệt đối của executable để giảm phụ thuộc. Nếu startup script dùng `#!/bin/bash` nhưng image không có Bash, lỗi có thể biểu hiện là `no such file or directory` dù chính file script tồn tại.

## 4. Ứng dụng thoát ngay sau khi chạy: exit code 0 vẫn gây restart

Một Deployment phục vụ HTTP, gRPC hoặc worker chạy liên tục cần một process chính còn sống. Nếu process thực hiện một tác vụ hữu hạn rồi trả về `0`, container kết thúc **thành công** ở góc độ hệ điều hành; nhưng với `restartPolicy: Always` của Pod do Deployment quản lý, kubelet sẽ khởi động lại.

Ví dụ entrypoint chạy migration rồi kết thúc:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 1
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/api:1.4.2
          command: ["/app/migrate"]
```

Nếu `/app/migrate` trả về `0` sau vài giây, container có thể có:

```text
Last State:  Terminated
  Reason:    Completed
  Exit Code: 0
Restart Count: 7
State: Waiting
  Reason: CrashLoopBackOff
```

Đây là **vấn đề chọn workload/controller hoặc entrypoint**, không phải lỗi ứng dụng crash. Hai hướng xử lý:

1. Nếu mục tiêu là phục vụ request dài hạn, chạy **server foreground** làm process chính; không kết thúc container sau script chuẩn bị. Các bước khởi tạo có thể được thiết kế thành init container hoặc cơ chế phù hợp nhưng phải xét phụ thuộc, thứ tự, tính idempotent và thời gian khởi động.
2. Nếu mục tiêu là tác vụ chạy một lần, dùng **Job** thay cho Deployment. Với Job, `restartPolicy` thường là `Never` hoặc `OnFailure`; trạng thái thành công được Job controller ghi nhận. Nếu muốn chạy theo lịch, dùng CronJob tạo Job.

Ví dụ Job cho tác vụ kết thúc có chủ đích:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: schema-migration
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: migrate
          image: registry.example.com/team/api:1.4.2
          command: ["/app/migrate"]
```

Đây là **mẫu giải thích kiến trúc**, không phải lệnh yêu cầu áp dụng lên cụm hiện tại. Migration cần cơ chế khóa, tránh chạy đồng thời và đảm bảo chạy lại an toàn khi retry. Không tự biến một Deployment sản xuất thành Job khi chưa đánh giá ảnh hưởng và thứ tự triển khai.

Một số nguyên nhân thoát nhanh khác:

- Shell script có dòng `exit 0` hoặc sau khi khởi tạo đã kết thúc, không giữ process ứng dụng foreground.
- Script chạy `/app/server &` ở background rồi shell chính kết thúc; container bị coi là đã thoát.
- Ứng dụng xác định cấu hình thiếu rồi thoát có chủ đích với `exit 1` hoặc mã khác.
- Ứng dụng hoàn thành xử lý hàng đợi rồi tự thoát nhưng lại được cấu hình là Deployment thay vì Job.
- Entrypoint bắt sai signal hoặc nhận signal từ probe/lifecycle khiến ứng dụng kết thúc.

**Không nên dùng `sleep infinity` như cách “sửa” workload dài hạn:** nó chỉ giữ container sống mà không đảm bảo ứng dụng phục vụ được traffic; readiness, metrics và SLO vẫn không đạt.

## 5. Exit code và lỗi ứng dụng: đọc chính xác, không suy đoán

Khi đã xác minh process thực sự chạy rồi kết thúc, đọc `lastState.terminated.exitCode`, `reason`, `finishedAt` và log ứng dụng.

| Kết quả thường gặp | Ý nghĩa có thể có | Kiểm chứng tiếp |
| --- | --- | --- |
| `exitCode=0`, `reason=Completed` | Process hoàn thành bình thường nhưng không phải workload dài hạn | Kiểm tra command/args, ứng dụng có cần server loop, dùng Job hay Deployment |
| `exitCode=1` hoặc mã khác 0 | Ứng dụng báo lỗi hoặc entrypoint dừng bất thường | Xem stack trace, thiếu config/env, quyền file, DB, DNS, tham số |
| `exitCode=127` | Shell không tìm được lệnh trong nhiều môi trường | Kiểm tra lệnh trong script, PATH, tên executable; với lỗi runtime trước khi chạy, có thể không có exitCode |
| `exitCode=126` | Shell tìm thấy lệnh nhưng không thực thi được trong nhiều môi trường | Kiểm tra permission, file/định dạng, interpreter; chỉ là quy ước của shell |
| `exitCode=137` hoặc `reason=OOMKilled` | Thường liên quan SIGKILL; `OOMKilled` là bằng chứng cụ thể hơn về OOM | Xem limits, mức dùng bộ nhớ, log/node event; 137 **không tự chứng minh OOM** |
| `exitCode=143` | Thường tương ứng SIGTERM (128+15), có thể do vòng đời Pod, rollout hoặc probe | Đối chiếu Event, thời điểm Pod bị terminate và probe/lifecycle |
| `reason=Error` | Process thất bại nhưng reason chưa nói nguyên nhân gốc | Đọc log, mã thoát và Event |

Một số framework tự quy định mã thoát; không áp dụng bảng một cách máy móc. Ngoài ra `Reason: OOMKilled` thường đi cùng exit code `137`, nhưng việc chỉ nhìn `137` không phân biệt được OOM với SIGKILL vì lý do khác.

**Ví dụ log phiên trước:**

```text
2026-11-29T02:18:06Z INFO  Starting service
2026-11-29T02:18:06Z ERROR DATABASE_URL is required
2026-11-29T02:18:06Z FATAL Configuration invalid; exiting with code 1
```

Từ log này, giả thuyết ban đầu là cấu hình kết nối DB thiếu trong môi trường container. Cần xác minh `env`/`envFrom`, tên key ConfigMap/Secret tham chiếu, cách inject cấu hình và thông báo từ ứng dụng. Tránh in nguyên giá trị Secret vào ticket; kiểm tra tham chiếu và quyền truy cập trước.

Nếu ứng dụng không ghi ra stdout/stderr, log Kubernetes có thể rất ít. Kiểm tra cơ chế logging của ứng dụng, startup script và thiết kế image. Khi cần, dùng hệ thống log tập trung với Pod UID/container ID và khoảng thời gian thích hợp; không giả định log biến mất đồng nghĩa ứng dụng không chạy.

## 6. Probe khiến process bị kill: phân biệt liveness, startup và readiness

Ba loại probe có vai trò khác nhau:

| Probe | Chức năng | Có trực tiếp khiến kubelet restart khi thất bại đủ ngưỡng? |
| --- | --- | --- |
| `startupProbe` | Cho phép ứng dụng có thời gian khởi động trước khi liveness/readiness được thực thi | **Có** |
| `livenessProbe` | Phát hiện container bị treo/mất khả năng phục hồi, yêu cầu chạy lại | **Có** |
| `readinessProbe` | Xác định container có nên nhận traffic từ Service hay không | **Không**, chỉ vì readiness fail thì không restart |

Nếu ứng dụng cần 40 giây để nạp cache, nhưng liveness bắt đầu quá sớm và chỉ cho phép vài lần thất bại, kubelet có thể kết thúc container trước khi nó kịp sẵn sàng. Event trong `kubectl describe pod` thường gợi ý `Unhealthy` hoặc `Killing`, kèm thông điệp probe. Đọc `terminated`, `restartCount` và thời điểm probe cùng lúc để xác nhận.

Ví dụ minh họa một ứng dụng có endpoint `/health/live` và `/health/ready` thực sự được implement:

```yaml
startupProbe:
  httpGet:
    path: /health/live
    port: 8080
  periodSeconds: 5
  failureThreshold: 24
livenessProbe:
  httpGet:
    path: /health/live
    port: 8080
  periodSeconds: 10
  failureThreshold: 3
readinessProbe:
  httpGet:
    path: /health/ready
    port: 8080
  periodSeconds: 5
  failureThreshold: 3
```

Với startup probe ở ví dụ, 24 lần kiểm tra cách nhau 5 giây cho ứng dụng khoảng **2 phút** khởi động trước khi vượt ngưỡng (thời điểm cụ thể phụ thuộc scheduling và thời gian chạy từng probe). Sau khi `startupProbe` thành công, liveness và readiness mới thực hiện theo cơ chế thông thường. Đây chỉ là cấu hình ví dụ; cần đo thời gian khởi động, độ tin cậy của health endpoint và mục tiêu phục hồi thay vì tăng ngưỡng tùy tiện.

Điểm cần nhớ:

- Endpoint liveness nên phản ánh khả năng **tiếp tục hoạt động**, không phụ thuộc cứng vào một dịch vụ ngoài dễ lỗi tạm thời khiến cả cụm tự restart đồng loạt.
- Readiness dùng để rút Pod ra khỏi đường nhận traffic khi tạm thời chưa phục vụ được.
- Với ứng dụng cold start dài, `startupProbe` thường phù hợp hơn việc cố kéo dài `initialDelaySeconds` của mọi probe.
- Nếu container bị restart do probe, khắc phục nguyên nhân gốc (sai port/path, bind address, startup chậm, deadlock), không chỉ tắt probe để che triệu chứng.

## 7. Những trường hợp liên quan dễ nhầm với CrashLoopBackOff

### 7.1. OOMKilled và giới hạn bộ nhớ

```bash
kubectl -n app describe pod api-7cb4d6f9cd-r6vsk
kubectl -n app get pod api-7cb4d6f9cd-r6vsk -o yaml
kubectl -n app top pod api-7cb4d6f9cd-r6vsk --containers
```

`kubectl top` phụ thuộc Metrics Server hoặc hệ thống cung cấp Metrics API và chỉ cho biết mẫu đo gần hiện tại, có thể không tồn tại cho process đã chết. Không dùng một mẫu `top` sau restart để phủ nhận OOM trước đó. Kiểm tra `limits.memory`, request, xu hướng metric theo thời gian, bộ nhớ cache và profile ứng dụng trước khi tăng giới hạn. `OOMKilled` là nguyên nhân kết thúc container, còn `CrashLoopBackOff` là hậu quả khi kubelet tiếp tục cố restart.

### 7.2. ImagePullBackOff hoặc CreateContainerConfigError

Một số Pod chưa từng chạy được process. Đọc `Waiting Reason` và Event trước khi tìm exception trong `--previous`. Các lỗi hay gặp gồm image sai, registry auth, Secret/ConfigMap bắt buộc không tồn tại, hoặc tham chiếu cấu hình chưa hợp lệ.

### 7.3. Pod bị Evicted hoặc Node thay đổi

Pod `Evicted` do áp lực Node không giống một container của Pod đang lặp restart; Deployment có thể tạo Pod thay thế. Nếu một Pod mới có `RESTARTS=0` nhưng traffic vẫn mất, kiểm tra owner, rollout, Node conditions, Event về scheduling/eviction và Service endpoints thay vì chỉ chờ `CrashLoopBackOff`.

### 7.4. Init container lỗi

Pod có thể hiển thị `Init:CrashLoopBackOff` khi một **init container** bị restart. Cần đọc `status.initContainerStatuses` và log đúng init container:

```bash
kubectl -n app get pod api-7cb4d6f9cd-r6vsk -o jsonpath='{.status.initContainerStatuses}'
kubectl -n app logs api-7cb4d6f9cd-r6vsk -c init-db --previous --tail=200
```

Trong lệnh trên, `init-db` là **tên init container minh họa**, chỉ chạy nếu Pod thực tế có container đó. Khi init container chưa thành công, container ứng dụng chính có thể chưa được khởi động; không suy ra app crash.

## 8. Tình huống thực hành chẩn đoán

### Tình huống A: ứng dụng kết thúc thành công nhưng Deployment liên tục restart

**Hiện tượng:** `kubectl get pods` có `CrashLoopBackOff`; `restartCount` tăng. `Last State: Terminated` cho biết `reason=Completed, exitCode=0`, log chỉ có `Migration complete`.

**Luận giải:** image/manifest chạy lệnh migration trong container chính; process hoàn tất rồi thoát. Với Deployment, kubelet sẽ cố giữ container chạy theo `Always`, dẫn tới vòng lặp.

**Hướng xử lý:** xác định migration là tác vụ hữu hạn để đưa sang Job có kiểm soát; Deployment cần chạy server foreground. Cần kiểm tra sự phụ thuộc giữa migration và server, tránh chạy migration đồng thời ở nhiều replica.

### Tình huống B: command sai khiến container không khởi động được

**Hiện tượng:** `kubectl describe pod` có thông điệp không tìm được `/app/server --port 8080`; `logs` không có nội dung, trạng thái chờ có thể là `CreateContainerError` hoặc `RunContainerError`.

**Luận giải:** `command` gộp toàn bộ lệnh vào một phần tử, runtime tìm tên file không tồn tại. Không đủ cơ sở gọi đây là exception ứng dụng vì process chưa bắt đầu.

**Hướng xử lý:** tách executable thành `command: ["/app/server"]`, tách tham số thành `args: ["--port", "8080"]`; kiểm tra binary có tồn tại và phù hợp image đang triển khai.

### Tình huống C: startup chậm bị liveness giết

**Hiện tượng:** ứng dụng ghi log “Loading model...”, sau vài chục giây bị restart; Event báo liveness probe thất bại, đôi khi `exitCode=143` hoặc mã khác; startup không có thời gian hoàn tất.

**Luận giải:** cần kiểm tra endpoint probe, thời gian warm-up thực tế, `initialDelaySeconds`, `periodSeconds` và `failureThreshold`. Nếu liveness bắt đầu trong khi app chưa sẵn sàng, probe có thể tự tạo vòng restart.

**Hướng xử lý:** sửa endpoint và thiết kế `startupProbe` phù hợp; xác minh app thực sự khỏe khi load xong, không chỉ kéo dài timeout cho qua.

### Tình huống D: container chết vì thiếu cấu hình

**Hiện tượng:** `lastExit=1`; `kubectl logs --previous` có lỗi “DATABASE_URL is required”; `kubectl describe pod` xác nhận image đã được kéo và process đã chạy.

**Luận giải:** đây là lỗi cấu hình hoặc logic kiểm tra cấu hình ở startup, không phải scheduling. Có thể do sai key Secret, lỗi `envFrom`, thay đổi manifest hoặc image mới đòi biến môi trường khác.

**Hướng xử lý:** kiểm tra spec, tham chiếu nguồn cấu hình và version release, xác định key cần thiết, sửa trong quy trình triển khai được phê duyệt. Không in giá trị Secret ra log.

## 9. Cây quyết định và checklist thao tác

```mermaid
flowchart TD
    A["Pod không Ready hoặc liên tục restart"] --> B{"Container đã từng chạy?"}
    B -->|Chưa| C["Kiểm tra Waiting Reason và Event"]
    C --> C1["ImagePullBackOff / ConfigError / lỗi command-runtime"]
    B -->|Rồi| D["Đọc lastState.terminated + logs --previous"]
    D --> E{"Exit code / Reason?"}
    E -->|0 - Completed| F["Process hoàn thành; kiểm tra workload type và entrypoint"]
    E -->|OOMKilled| G["Kiểm tra memory limit, metrics, hành vi app"]
    E -->|Khác 0| H["Kiểm tra stack trace, env, config, volume, dependencies"]
    E -->|Probe có Event Unhealthy/Killing| I["Kiểm tra startup/liveness, path, port, thời gian khởi động"]
    F --> J["Đề xuất sửa và xác minh rollout"]
    G --> J
    H --> J
    I --> J
    C1 --> J
```

Khi có sự cố sản xuất, có thể theo thứ tự sau:

1. **Nhận diện:** ghi cluster/context, namespace, Deployment, Pod, container, image, UID và thời điểm phát hiện.
2. **Đối chiếu trạng thái:** `kubectl describe pod`; `containerStatuses`, `initContainerStatuses`, `restartCount`, `state` và `lastState`.
3. **Lấy log đúng lần chạy:** ưu tiên `--previous` khi container vừa restart, kèm timestamp; đọc Event để biết lỗi trước khi process chạy và tác động của probe.
4. **Xem manifest thực tế:** command/args, image, env references, probe, resource, volume; xác minh Pod thuộc rollout nào.
5. **Phân loại nguyên nhân:** không tạo được process, app exit code khác 0, app exit 0 nhưng sai workload, OOM, probe kill, hoặc sự cố Node/eviction.
6. **Chọn thay đổi nhỏ có căn cứ:** sửa entrypoint, image, cấu hình, startup/probe, tài nguyên hoặc loại controller; đánh giá rollback và tác động đến workload.
7. **Xác minh sau thay đổi:** rollout đạt, Pod ổn định qua nhiều chu kỳ probe, `restartCount` không tăng trên Pod mới, `Ready=True`, đủ replica khả dụng, endpoint Service và metric/traffic phục hồi.

Các lệnh quan sát sau thay đổi:

```bash
kubectl -n app rollout status deployment/api --timeout=120s
kubectl -n app get deployment api
kubectl -n app get pods -l app=api -o wide
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Không chỉ dựa vào thông báo `rollout successfully rolled out`: một số lỗi ứng dụng xuất hiện muộn hơn readiness ban đầu. Theo dõi thêm tín hiệu ứng dụng và số lần restart trong khoảng thời gian phù hợp với SLO.

## 10. Các bẫy khi khắc phục và nguyên tắc an toàn

- **“CrashLoopBackOff là lỗi Kubernetes nên xóa Pod sẽ hết.”** Xóa Pod chỉ khiến controller tạo Pod mới nếu lỗi nằm trong image/manifest; có thể làm mất log của phiên cũ và tăng tác động sự cố.
- **“Exit 0 nghĩa là Deployment ổn.”** Exit 0 chỉ nói process hoàn thành công việc; Deployment cần process lâu dài nếu mục tiêu là phục vụ traffic.
- **“Ứng dụng không có log nên là lỗi Network.”** Binary không chạy được có thể chưa hề sinh log. Cần xem Event, `state.waiting.message` và cấu hình.
- **“Readiness fail làm container restart.”** Readiness fail chỉ thay đổi điều kiện nhận traffic; startup/liveness mới có cơ chế kill và restart khi vượt ngưỡng.
- **“Exit 137 chắc chắn OOM.”** Phải tìm `OOMKilled` và dữ liệu memory/Node; 137 cũng có thể do SIGKILL khác.
- **“Thay command thành `sleep infinity` là đã sửa.”** Điều này chỉ che crash; workload có thể vẫn không phục vụ ứng dụng.
- **“Tăng mọi probe threshold là đủ.”** Cần khớp health endpoint, thời gian startup và nguyên nhân process tắt; thay đổi bừa có thể che ứng dụng không hồi phục.
- **“Mọi Pod lỗi cùng tên đều là cùng một phiên.”** Rollout tạo Pod mới có UID riêng, replica cũ có thể đang trong quá trình terminate; phải đối chiếu UID, ReplicaSet và mốc thời gian.
- **“Đọc toàn bộ Secret để debug.”** Kiểm tra tên tham chiếu, key, namespace, quyền và thông báo; không đưa dữ liệu nhạy cảm vào log hoặc tài liệu incident.

Việc sửa image, manifest, probe, tài nguyên, RBAC hoặc khởi động lại workload sản xuất cần đi qua quy trình thay đổi và rollback phù hợp. Hãy giữ lại dấu vết ban đầu trước khi thay đổi, vì Event và log container có thể bị xoay vòng hoặc mất khi Pod bị thay thế.

## 11. Tự kiểm tra kiến thức

1. Tại sao container có `lastState.terminated.exitCode=0` vẫn có thể hiện `CrashLoopBackOff` trong Deployment?
2. Khi `kubectl logs` trống nhưng `kubectl describe pod` báo `exec: ... no such file or directory`, bước nào cho phép phân biệt lỗi ứng dụng và lỗi khởi chạy process?
3. `command: ["/app/server --port 8080"]` khác `command: ["/app/server"]`, `args: ["--port", "8080"]` ở điểm nào?
4. Vì sao `readinessProbe` thất bại không phải bằng chứng kubelet đã chủ động restart container? Cần tìm tín hiệu nào để xác minh tác động của liveness?
5. Khi thấy `exitCode=137`, bạn cần thêm bằng chứng nào trước khi xác nhận nguyên nhân OOM?

**Kết quả cần đạt:** người học có thể bắt đầu từ `kubectl get/describe`, truy đúng log của phiên container trước, đọc `lastState` và Event, so lại image/command/args/probe với trạng thái mong muốn, phân biệt crash thực sự với process hoàn thành, rồi đề xuất sửa đổi có kiểm chứng. Khả năng khắc phục đáng tin cậy nằm ở việc **xác định vì sao process kết thúc và vì sao kubelet tiếp tục restart**, thay vì chỉ xử lý nhãn `CrashLoopBackOff` trên màn hình.
