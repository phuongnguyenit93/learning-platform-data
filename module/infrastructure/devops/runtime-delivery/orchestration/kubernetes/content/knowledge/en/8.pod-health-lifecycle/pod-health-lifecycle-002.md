# Restart policy, số lần khởi động lại và ý nghĩa CrashLoopBackOff

> **Chương:** Sức khỏe và vòng đời  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`
>
> Kubernetes điều phối workload theo **trạng thái mong muốn**: một Deployment cần duy trì các Pod phục vụ liên tục, một Job cần hoàn thành hữu hạn, còn kubelet phải quản lý các container thực tế trên node. Để vận hành an toàn, cần hiểu ba vấn đề thường xuất hiện cùng nhau nhưng không đồng nghĩa: **`restartPolicy`** quyết định khi nào kubelet thử khởi động lại container; **`restartCount`** phản ánh số lần khởi động lại đã ghi nhận của container; và **`CrashLoopBackOff`** diễn tả container đang bị trì hoãn trước lần thử tiếp theo sau những lần khởi chạy thất bại.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích ranh giới giữa **Pod**, **container**, **kubelet** và **controller** trong quá trình khởi động lại và khôi phục workload.
2. Phân biệt `restartPolicy: Always`, `OnFailure`, `Never`; chọn chính sách phù hợp với Pod phục vụ liên tục và tác vụ chạy đến hoàn tất.
3. Đọc cột `RESTARTS` và các trường `status.containerStatuses[].restartCount`, `state`, `lastState`, `reason`, `exitCode` để phân tích lỗi.
4. Giải thích tại sao `CrashLoopBackOff` **không phải Pod phase** và **không phải nguyên nhân gốc**, cũng như cơ chế exponential backoff.
5. Phân biệt lỗi thoát tiến trình, OOM, probe thất bại, image pull, cấu hình, scheduling và sự cố node.
6. Thực hành tái hiện vòng restart trên cluster lab, đọc `kubectl logs --previous`, `describe`, Events và phục hồi bằng cấu hình đúng.
7. Thiết kế readiness/liveness/startup probe, requests/limits và quy trình rollout nhằm giảm vòng lặp restart không cần thiết.

## 1. Một sơ đồ tư duy: ai chịu trách nhiệm khôi phục cái gì?

Khi một container đột ngột kết thúc, Kubernetes không có một cơ chế "restart mọi thứ" duy nhất. Hai lớp kiểm soát quan trọng hoạt động ở **phạm vi khác nhau**:

- **Kubelet** trên node quản lý tiến trình/container thuộc những Pod đã được gán cho node. Theo chính sách restart áp dụng, kubelet có thể thử **khởi động lại container trong cùng Pod**.
- **Controller** như Deployment/ReplicaSet, StatefulSet, DaemonSet hoặc Job theo dõi **Pod** và trạng thái mong muốn. Khi Pod không còn hoặc cần thay thế, controller có thể **tạo Pod mới**.

~~~text
Deployment: muốn 2 replica
       |
       v
ReplicaSet duy trì 2 Pod
       |
       +── Pod A (UID A, IP A) ── trên Node 1
       |      ├── container api chạy
       |      └── container api lỗi → kubelet thử restart trong Pod A
       |
       +── Pod B (UID B, IP B) ── trên Node 2
              └── container api chạy

Nếu Pod A bị xóa/không còn hợp lệ:
    controller có thể tạo Pod C (UID C, IP có thể khác)
    → đây là thay thế Pod, KHÔNG phải restart container trong Pod A.
~~~

### 1.1. Cùng Pod và Pod mới khác nhau ở điểm nào?

| Quan sát | Container restart trong cùng Pod | Controller tạo Pod thay thế |
| --- | --- | --- |
| Pod UID | Giữ nguyên | **Khác** |
| Pod name | Giữ nguyên | Thường đổi với Deployment; StatefulSet có thể dùng lại tên ordinal |
| Pod IP | Thường giữ nguyên trong vòng đời Pod | Có thể khác |
| Container ID | **Mới** sau lần restart | Mới |
| `restartCount` của container | Thường tăng trong cùng Pod | Pod mới có trạng thái container mới; không cộng dồn bộ đếm từ Pod cũ |
| `emptyDir` | Thường còn dữ liệu khi container chỉ restart trong Pod | **Không** đi theo Pod mới |
| PVC | Pod có thể tiếp tục mount theo cấu hình | Có thể được gắn lại tùy driver, access mode và topology |
| Ai phản ứng? | Kubelet + container runtime | Controller/scheduler/kubelet |

**Lưu ý:** Chưa có controller sở hữu thì một Pod tạo trực tiếp **không tự được tái tạo** khi bạn xóa hẳn đối tượng Pod. `restartPolicy: Always` không thay thế được Deployment.

### 1.2. Kubernetes giữ trạng thái mong muốn theo nhiều tầng

Đối với ứng dụng web có ba replica, Deployment lưu `spec.replicas: 3` và mẫu Pod. Một container trong một Pod có thể liên tục crash trong khi controller vẫn thấy **ba đối tượng Pod**. Điều đó không có nghĩa có **ba replica sẵn sàng phục vụ**.

Cần phân biệt:

- **Số Pod mong muốn**: `spec.replicas` của controller.
- **Số Pod đang có**: những đối tượng được tạo và quản lý.
- **Số Pod Ready/Available**: những replica đáp ứng điều kiện phục vụ theo Kubernetes.
- **Số lần container restart**: bộ đếm ở từng container trong từng Pod.

Một Deployment có thể có đủ số Pod nhưng `readyReplicas` thấp do container chưa chạy ổn định hoặc readiness thất bại.

## 2. `restartPolicy` hoạt động như thế nào?

Trường `spec.restartPolicy` của Pod xác định kubelet có nên **khởi động lại container sau khi nó kết thúc** hay không. Với container ứng dụng thông thường, có ba giá trị:

| Giá trị | Container thoát mã `0` (thành công) | Container thoát mã khác `0` (thất bại) | Tình huống thường dùng |
| --- | --- | --- | --- |
| **`Always`** | **Khởi động lại** | **Khởi động lại** | Web/API/worker dài hạn do Deployment, StatefulSet, DaemonSet quản lý |
| **`OnFailure`** | Không restart vì đã thành công | **Khởi động lại** | Job có thể retry bên trong cùng Pod |
| **`Never`** | Không restart | Không restart | Job theo dõi từng lần chạy qua Pod riêng, Pod xử lý một lần |

`Always` là giá trị mặc định cho các Pod thông thường khi không khai báo. Giá trị áp dụng trong Pod template của controller còn phải tuân thủ ràng buộc của controller đó.

### 2.1. `Always`: dịch vụ phải liên tục hoạt động

Ví dụ một tiến trình HTTP server dự kiến chạy hàng giờ hoặc hàng tháng. Khi tiến trình bị kết thúc bởi lỗi ứng dụng, kubelet có thể khởi động lại container theo `Always`. Tuy nhiên, nếu server vừa bắt đầu đã crash, kubelet không khởi động lại liên tục không giới hạn tốc độ: nó áp dụng **backoff**.

~~~yaml
# Trích đoạn Pod template của một Deployment phục vụ lâu dài.
spec:
  containers:
    - name: api
      image: nginx:stable-alpine
      ports:
        - containerPort: 80
  restartPolicy: Always
~~~

Đây là **trích đoạn** để giải thích vị trí trường. Trong manifest Deployment hoàn chỉnh, phần trên nằm bên trong `spec.template.spec`.

**Bẫy quan trọng:** Với `Always`, ngay cả chương trình chạy xong **exit `0`** cũng sẽ bị chạy lại. Một script có nhiệm vụ "in báo cáo rồi thoát thành công" **không nên** được triển khai như service chạy liên tục chỉ vì muốn Kubernetes quản lý nó. Với công việc hữu hạn, hãy cân nhắc **Job**.

### 2.2. `OnFailure`: retry một công việc bị lỗi

Với `OnFailure`, container kết thúc thành công sẽ không được kubelet restart vì lý do đó. Nếu nó kết thúc thất bại, kubelet có thể thử lại **trong cùng Pod**, làm tăng `restartCount`.

Đây là một lựa chọn của Pod template trong Job. Tuy nhiên:

- Retry có thể **chạy lại công việc đã tạo tác động phụ** (ví dụ đã ghi database rồi crash).
- `Job.spec.backoffLimit` và các điều kiện Job liên quan ảnh hưởng việc Job bị kết luận thất bại.
- Một Pod Job vẫn có thể hiển thị `CrashLoopBackOff` khi container `OnFailure` liên tục thất bại.

**Job retry không đồng nghĩa exactly-once.** Ứng dụng cần idempotency, checkpoint hoặc cơ chế xử lý trùng theo yêu cầu nghiệp vụ.

### 2.3. `Never`: một lần chạy trong mỗi container instance

Với `Never`, kubelet không khởi động lại container đã kết thúc trong chính Pod đó. Nếu Job có `restartPolicy: Never` và công việc thất bại, Job controller có thể tạo **Pod khác** để thử lại theo chính sách Job; lúc đó **Pod mới có UID, container ID và `restartCount` riêng**.

`Never` đặc biệt hữu ích khi cần giữ log/exit status của mỗi lần chạy dưới dạng Pod riêng. Nó không có nghĩa Kubernetes sẽ **không bao giờ retry toàn bộ Job**.

### 2.4. Ràng buộc theo controller

| Đối tượng quản lý | `restartPolicy` thường hợp lệ/được yêu cầu | Vì sao? |
| --- | --- | --- |
| **Pod độc lập** | `Always`, `OnFailure`, `Never` | Phụ thuộc mục tiêu phục vụ hay chạy một lần |
| **Deployment / ReplicaSet** | **`Always`** | Quản lý ứng dụng mong muốn duy trì hoạt động |
| **StatefulSet** | **`Always`** | Quản lý Pod dài hạn có định danh ổn định |
| **DaemonSet** | **`Always`** | Duy trì agent trên các node |
| **Job** | **`OnFailure` hoặc `Never`** | Công việc hữu hạn cần tính hoàn thành/thất bại |
| **CronJob** | Tạo **Job**; Pod template của Job dùng `OnFailure` hoặc `Never` | Lịch tạo công việc, không phải một tiến trình chạy mãi |

**Ngoại lệ cần biết:** Kubernetes có cơ chế **restartable init container (native sidecar)**, có thể khai báo `restartPolicy: Always` ở **một init container cụ thể** trong các phiên bản hỗ trợ. Một số khả năng điều khiển restart riêng theo container cũng phụ thuộc tính năng/phiên bản. Đây **không phải** lý do để cho rằng mọi container luôn có thể đặt tùy ý `restartPolicy` riêng. Bài này tập trung vào chính sách Pod dành cho container ứng dụng thông thường.

### 2.5. Những gì `restartPolicy` không giải quyết

Chính sách này **không**:

- Khôi phục bộ nhớ RAM đã mất của tiến trình.
- Tự tạo PVC, nhân bản database hoặc phục hồi dữ liệu nghiệp vụ.
- Tự tạo lại một đối tượng Pod đã bị xóa khỏi API mà không có controller.
- Bảo đảm container đã restart sẽ **Ready** hoặc phục vụ đúng kết quả.
- Tự sửa sai image, Secret, cấu hình, phép mount hay lỗi logic khiến tiến trình crash.

Kubelet có thể khởi động lại tiến trình nhiều lần, nhưng **nguyên nhân gốc vẫn còn** nếu manifest, dependency hay ứng dụng không đổi.

## 3. Đọc `restartCount`: số lần khởi động lại của container

Khi chạy:

~~~bash
kubectl -n demo get pods
~~~

Bạn có thể thấy đầu ra **minh họa**:

~~~text
NAME                            READY   STATUS             RESTARTS   AGE
orders-api-6d9c7f48fd-wxbqz    1/1     Running            0          2h
orders-api-6d9c7f48fd-lp6tg    0/1     CrashLoopBackOff   7          18m
orders-api-6d9c7f48fd-h5xk2    0/1     Pending            0          40s
~~~

Cột **`RESTARTS`** cung cấp thông tin nhanh, nhưng **chưa đủ** để phân tích chính xác nhiều container hoặc phân biệt Pod mới/Pod cũ.

### 3.1. Trường chi tiết nằm ở đâu?

Trong đối tượng Pod, thông tin container có ở:

~~~text
Pod.status
  ├── phase
  ├── conditions[]
  ├── initContainerStatuses[]   (nếu có init container)
  ├── containerStatuses[]       (các container ứng dụng)
  │     ├── name
  │     ├── containerID
  │     ├── ready
  │     ├── restartCount
  │     ├── state
  │     │     ├── waiting / running / terminated
  │     │     └── reason, message...
  │     └── lastState
  │           └── terminated: exitCode, reason, finishedAt...
  └── ephemeralContainerStatuses[] (nếu có ephemeral container)
~~~

Ví dụ **trích đoạn status minh họa**, không phải manifest cần apply:

~~~yaml
status:
  phase: Running
  containerStatuses:
    - name: api
      ready: false
      restartCount: 4
      state:
        waiting:
          reason: CrashLoopBackOff
          message: back-off restarting failed container
      lastState:
        terminated:
          exitCode: 1
          reason: Error
          finishedAt: "2026-11-29T01:00:00Z"
~~~

Đọc theo thứ tự:

1. **`name: api`**: container nào gặp lỗi?
2. **`state.waiting.reason: CrashLoopBackOff`**: tại thời điểm đọc, kubelet đang **chờ trước lần restart tiếp theo**.
3. **`lastState.terminated.exitCode: 1`**: tiến trình của lần chạy trước thoát thất bại.
4. **`restartCount: 4`**: container đã có những lần restart được kubelet ghi nhận trong Pod này.
5. **`ready: false`**: container chưa sẵn sàng; Pod có thể chưa được Service dùng làm backend bình thường.

**`lastState` phản ánh trạng thái ngay trước đó**, không phải lịch sử mọi lần restart. Nếu cần phân tích nhiều lần lỗi, xem Events, hệ thống log tập trung, metrics và dữ liệu giám sát.

### 3.2. Không cộng `restartCount` xuyên qua các Pod

Giả sử Deployment đang chạy:

~~~text
10:00  Pod A (UID A)     api restartCount = 12
10:10  Pod A bị xóa
10:11  Pod B (UID B)     api restartCount = 0
~~~

Đây **không có nghĩa lỗi đã được sửa**. Bộ đếm thuộc **trạng thái container của Pod hiện tại**. Pod mới có bộ đếm riêng, nên dashboard chỉ nhìn Pod đang tồn tại có thể bỏ lỡ một chuỗi lỗi trước đó.

Ngoài ra, dữ liệu status và bộ đếm do kubelet/runtime báo về có thể bị mất hoặc tái dựng trong một số sự cố/khởi động lại node; đừng xem `restartCount` là một bộ đếm bền vững, tăng mãi trên toàn hệ thống. Muốn đo **tần suất restart qua thời gian** cần metric có phạm vi Pod/container và giai đoạn quan sát rõ ràng.

### 3.3. Pod nhiều container cần chỉ rõ container lỗi

Giả sử Pod có `api` và `sidecar`:

~~~text
NAME                 READY   STATUS             RESTARTS
orders-api-xyz       1/2     CrashLoopBackOff   9
~~~

Chỉ nhìn dòng trên chưa đủ xác định container nào có restart. Cần:

~~~bash
kubectl -n demo describe pod orders-api-xyz
kubectl -n demo get pod orders-api-xyz -o json
kubectl -n demo logs orders-api-xyz -c api --previous
kubectl -n demo logs orders-api-xyz -c sidecar --previous
~~~

Hai lệnh `logs --previous` là **ví dụ điều tra có điều kiện**: nếu container tương ứng chưa từng kết thúc/restart hoặc log đã bị dọn, lệnh có thể báo không có bản trước. Không kết luận container khỏe chỉ vì `--previous` không trả log.

### 3.4. `restartCount` tăng không luôn là lỗi ứng dụng

Restart có thể xảy ra vì:

- Tiến trình tự thoát hoặc crash.
- **Liveness/startup probe** làm kubelet kết thúc container khi vượt ngưỡng thất bại.
- Container bị **OOMKilled** do vượt giới hạn bộ nhớ hoặc tình huống áp lực liên quan.
- Một số sự kiện hệ thống, container runtime hoặc thao tác quản trị làm container phải chạy lại.

Ngược lại, một Pod bị **evict và thay thế** có thể mang `restartCount: 0` ở Pod mới dù workload đã bị gián đoạn. Cần xem cả **lifecycle của Pod**, không chỉ bộ đếm container.

## 4. `CrashLoopBackOff` là gì?

`CrashLoopBackOff` mô tả tình huống container **liên tục thất bại sau khi được khởi chạy** và kubelet **đang áp dụng thời gian chờ tăng dần trước khi thử lại**. Tên này thể hiện hai ý:

- **CrashLoop:** tiến trình khởi chạy rồi kết thúc quá sớm hoặc thất bại lặp lại.
- **BackOff:** kubelet trì hoãn lần restart mới để tránh vòng lặp bận, tiêu thụ tài nguyên và spam log/API.

**Nó là trạng thái chờ/lý do hiển thị của container, không phải nguyên nhân gốc.** Nguyên nhân gốc có thể là exit code ứng dụng, OOM, cấu hình sai, probe lỗi hoặc dependency chưa sẵn sàng.

### 4.1. Một vòng lỗi diễn ra thế nào?

~~~mermaid
flowchart TD
    A["Kubelet khởi chạy container"] --> B{"Tiến trình còn hoạt động đúng?"}
    B -->|Có| C["Container Running; kiểm tra readiness/liveness"]
    B -->|Không, bị kết thúc| D["Ghi trạng thái terminated, exitCode, reason"]
    D --> E{"restartPolicy có yêu cầu restart?"}
    E -->|Không| F["Không restart trong Pod; Pod/Job có thể kết thúc"]
    E -->|Có| G["Áp dụng backoff nếu lỗi lặp lại"]
    G --> H["Container Waiting: CrashLoopBackOff (khi backoff đang áp dụng)"]
    H --> I["Hết thời gian chờ → thử khởi chạy lại"]
    I --> A
~~~

Trong khi chờ, `kubectl get pods` có thể hiển thị `CrashLoopBackOff`, sau đó thay đổi thành `Running` ngắn ngủi hoặc lý do khác. **Quan sát lặp lại** quan trọng hơn một ảnh chụp trạng thái duy nhất.

### 4.2. Exponential backoff

Ở các cấu hình Kubernetes/kubelet truyền thống, thời gian chờ giữa những lần restart tăng theo cấp số nhân (ví dụ khoảng **10 giây → 20 giây → 40 giây**, ...), với giới hạn thường gặp khoảng **5 phút**. Sau một khoảng chạy ổn định đủ dài (thường được mô tả khoảng **10 phút** trong cơ chế mặc định), chuỗi backoff có thể được đặt lại.

**Đừng coi những con số trên là hợp đồng cố định của mọi cluster.** Giá trị khởi đầu/giới hạn có thể khác do phiên bản Kubernetes, feature gate và cấu hình kubelet; những thay đổi hiện đại cho phép giảm hoặc điều chỉnh backoff trong một số môi trường. Nguyên tắc cần nhớ là **restart lặp càng nhanh, lần thử sau có thể càng bị trì hoãn**.

Ví dụ khái niệm:

~~~text
t=0s      Bắt đầu container → exit 1
t≈10s     Thử lại → exit 1
t≈30s     Thử lại → exit 1
t≈70s     Thử lại → exit 1
...       Khoảng chờ tăng tới ngưỡng tối đa được cấu hình
~~~

Các mốc là **minh họa**, có thể lệch do runtime, scheduling, probe, đồng bộ trạng thái và cấu hình.

### 4.3. Pod phase `Running` nhưng cột STATUS lại `CrashLoopBackOff`?

Có thể xảy ra và **không mâu thuẫn**. Cột `STATUS` trong `kubectl get pods` là giá trị **trình bày** tổng hợp từ tình trạng Pod/container; còn `status.phase` của Pod chỉ có các phase chuẩn như `Pending`, `Running`, `Succeeded`, `Failed`, `Unknown`.

Một Pod có thể đã được gán node, tạo container và đang trong vòng restart, nên phase vẫn là `Running`, dù một container đang `Waiting` với reason `CrashLoopBackOff`.

~~~bash
kubectl -n demo get pod TEN_POD -o wide
kubectl -n demo get pod TEN_POD -o yaml
kubectl -n demo describe pod TEN_POD
~~~

Đừng dùng `--field-selector=status.phase=CrashLoopBackOff` để tìm Pod lỗi: **`CrashLoopBackOff` không phải một Pod phase hợp lệ**. Dùng output Pod/container statuses hoặc công cụ giám sát.

### 4.4. Container có thể thoát mã `0` rồi vẫn bị restart liên tục

Một ví dụ dễ gây bất ngờ:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: short-script
spec:
  restartPolicy: Always
  containers:
    - name: task
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["echo done; exit 0"]
~~~

Tiến trình **thành công** nhưng không chạy liên tục. Vì `Always`, kubelet cố khởi động lại sau mỗi lần nó thoát. Khi vòng lặp đủ nhanh, container có thể xuất hiện trạng thái backoff. Điều này cho thấy **`CrashLoopBackOff` không nhất thiết là exception hay exit code khác `0`**; đôi khi đơn giản là **chọn sai loại workload/chính sách restart**.

Nếu mục tiêu là thực thi một lần, thay Pod dịch vụ bằng **Job** với `restartPolicy: Never` hoặc `OnFailure` theo nhu cầu.

## 5. Tìm nguyên nhân gốc thay vì chỉ sửa trạng thái hiển thị

Những nguyên nhân thường gặp:

| Nhóm nguyên nhân | Dấu hiệu | Hành động điều tra phù hợp |
| --- | --- | --- |
| **Ứng dụng exception/panic** | `exitCode` khác 0; log có stack trace | Đọc `logs --previous`, image/command/args, cấu hình |
| **Sai entrypoint hoặc script** | Process thoát ngay; permission denied hoặc command lỗi | Kiểm tra Dockerfile/image, lệnh thực thi, quyền file |
| **Thiếu cấu hình khi app bắt đầu** | App báo thiếu env, cấu hình không hợp lệ, lỗi parser | Kiểm tra ConfigMap/Secret references, mount, cơ chế inject |
| **Dependency chưa sẵn sàng** | Kết nối DB/broker fail rồi app tự exit | Kiểm tra DNS/Service/backend/NetworkPolicy; thêm retry/backoff ở ứng dụng |
| **OOMKilled** | `lastState.terminated.reason: OOMKilled`, thường có exit code 137 | Xem memory limit, usage/metrics, rò rỉ bộ nhớ, đỉnh tải |
| **Liveness probe quá gắt hoặc sai endpoint** | Events `Unhealthy` + `Killing`, app bị kill khi chưa startup | Kiểm tra path, port, timeout, failureThreshold; cân nhắc startup probe |
| **Startup probe thất bại kéo dài** | Container chưa qua startup, bị kill/restart | Tính thời gian warm-up tối đa và chính sách probe |
| **Ứng dụng batch chạy dưới `Always`** | Log báo hoàn thành, `exitCode: 0` nhưng tiếp tục restart | Dùng Job phù hợp thay vì Pod/Deployment dịch vụ |
| **Quyền filesystem** | `permission denied` khi đọc/ghi volume | Kiểm tra user/group, `securityContext`, volumeMounts, quyền backend |
| **Port bind xung đột** | `Address already in use` | Kiểm tra các container cùng Pod dùng chung network namespace |
| **Tài nguyên node hoặc sự cố runtime** | Events node/runtime bất thường, nhiều Pod cùng bị ảnh hưởng | `describe node`, kubelet/runtime logs theo quyền, điều kiện node |

Không phải mọi lỗi tạo Pod đều đưa tới `CrashLoopBackOff`:

- **`ImagePullBackOff`**: không kéo được image để tạo container.
- **`CreateContainerConfigError`**: cấu hình container không hợp lệ/thiếu tham chiếu cần thiết trước lúc start.
- **`FailedScheduling`**: Pod chưa được gán node.
- **`ContainerCreating`** hoặc `FailedMount`: đang chuẩn bị container/volume.
- **`Evicted`**: Pod bị loại khỏi node theo cơ chế khác với restart container trong cùng Pod.

Nếu container chưa từng chạy, có thể **không có log lần trước**. Hãy đọc Events để biết nó đang dừng ở lớp nào.

### 5.1. Hiểu exit code và `reason`

`exitCode` là số báo kết quả kết thúc tiến trình. Một số dấu hiệu thường dùng:

| Quan sát | Ý nghĩa gợi ý | Cẩn trọng |
| --- | --- | --- |
| `exitCode: 0` | Tiến trình hoàn thành thành công theo quy ước của nó | Với `Always` vẫn có thể restart; không chứng minh workload phù hợp |
| `exitCode: 1` | Lỗi chung do chương trình hoặc shell báo | Không biết lỗi cụ thể nếu thiếu logs |
| `exitCode: 2` | Có thể liên quan lỗi dùng lệnh/cú pháp ở một số chương trình | Không phải quy chuẩn chung cho mọi ứng dụng |
| `exitCode: 126/127` | Thường gặp khi shell không thể thực thi hoặc không tìm được command | Tùy entrypoint/shell/runtime |
| `exitCode: 137` | Thường liên quan SIGKILL; có thể do OOM | **Cần `reason: OOMKilled`/Events/metrics** để kết luận OOM |
| `exitCode: 143` | Thường liên quan SIGTERM | Có thể là graceful termination/rollout, không nhất thiết crash |
| `reason: OOMKilled` | Runtime/kubelet ghi nhận container bị kill do hết bộ nhớ | Xem giới hạn container và dấu hiệu áp lực tài nguyên |

**Không suy luận `exitCode: 137` luôn là OOM**. SIGKILL có thể phát sinh vì các lý do khác. Luôn kết hợp exit code, reason, Events và thời điểm Pod bị xóa/rollout.

### 5.2. Liveness, readiness và startup probe

Ba loại probe có ý nghĩa khác nhau:

| Probe | Kiểm tra điều gì? | Khi thất bại theo ngưỡng | Có trực tiếp restart container không? |
| --- | --- | --- | --- |
| **Readiness** | Container **có nên nhận traffic** không? | Container/Pod bị đánh dấu NotReady và có thể bị loại khỏi endpoints thông thường | **Không** |
| **Liveness** | Container **có cần bị restart** vì không còn tự phục hồi được? | Kubelet kết thúc container và áp dụng chính sách restart | **Có thể có** |
| **Startup** | Quá trình khởi động ban đầu **đã hoàn tất** chưa? | Kubelet có thể kết thúc container nếu thất bại vượt ngưỡng | **Có thể có** |

Khi có startup probe, các probe liveness và readiness liên quan được trì hoãn cho đến khi startup probe thành công, tránh việc ứng dụng khởi động chậm bị coi là không sống.

**Sai lầm phổ biến:** ứng dụng cần 40 giây để warm-up, nhưng liveness được kiểm tra từ giây thứ 5 và yêu cầu HTTP 200 trong 1 giây. Kubelet liên tục kill container trước khi warm-up hoàn tất, làm phát sinh vòng `CrashLoopBackOff` dù logic xử lý chính không bị lỗi.

Giải pháp có thể là **startup probe phù hợp thời gian khởi động**, cấu hình timeout/threshold hợp lý và phân biệt **dependency tạm thời lỗi** với **deadlock thật sự**. Không nên đơn giản xóa mọi liveness probe trong production mà không phân tích cơ chế tự phục hồi.

### 5.3. Sự cố dependency: retry trong ứng dụng hay restart container?

Giả sử API phụ thuộc PostgreSQL. Trong lúc database được cập nhật, kết nối thất bại:

- Nếu API **exit ngay**, kubelet có thể restart lặp dẫn đến `CrashLoopBackOff` và tăng áp lực lên database khi phục hồi.
- Nếu API **retry có giới hạn và backoff** mà vẫn sống, readiness có thể giữ `False` trong khi chờ phụ thuộc; khi database sẵn sàng, API có thể phục hồi **mà không cần restart**.

Không có công thức chung cho mọi ứng dụng. Với kết nối không thể phục hồi hoặc trạng thái hỏng nghiêm trọng, restart có thể hợp lý; với sự cố mạng tạm thời, retry ở tầng ứng dụng thường kiểm soát tốt hơn. Cần đo latency, error rate, saturation và đảm bảo retries không tạo **retry storm**.

### 5.4. OOM và requests/limits

- `resources.requests.memory` ảnh hưởng scheduling; đó **không phải** giới hạn trên của bộ nhớ.
- `resources.limits.memory` đặt ngưỡng bộ nhớ cho container theo runtime/cgroup; nếu vượt, có thể bị kill.
- `resources.limits.cpu` có thể gây throttling, làm ứng dụng/phép probe phản hồi chậm, nhưng **không mặc nhiên restart** container.
- Một Pod nhiều container có các nhu cầu khác nhau; không nên chỉ nhìn tổng Pod khi một container cụ thể bị OOM.

Giải pháp phải dựa trên biểu đồ memory/CPU, heap profile và đặc điểm workload. **Tăng memory limit** có thể tạm giải quyết nếu cấu hình quá thấp, nhưng không thay thế việc tìm **memory leak** hoặc xử lý đỉnh tải bất thường.

## 6. Quy trình đọc trạng thái bằng `kubectl`

Giả sử namespace `demo` và Pod `orders-api-abc`. Thay bằng tên và context thực tế của cluster bạn **được phép quan sát**.

### Bước 1 — Xác định đúng cluster và Pod

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl -n demo get pods -o wide
kubectl -n demo get pod orders-api-abc -o yaml
~~~

Quan sát namespace, node, Pod UID, Pod phase, danh sách containers và trạng thái từng container. Đừng đọc cột STATUS của Pod rồi suy ra chính xác nguyên nhân.

### Bước 2 — Kiểm tra điều kiện, Events và lần restart

~~~bash
kubectl -n demo describe pod orders-api-abc
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
kubectl -n demo get pod orders-api-abc -o json
~~~

Trong JSON/YAML tìm:

~~~text
spec.restartPolicy
spec.containers[].name
spec.containers[].resources
spec.containers[].livenessProbe / readinessProbe / startupProbe
status.phase
status.conditions[]
status.containerStatuses[].restartCount
status.containerStatuses[].state
status.containerStatuses[].lastState
metadata.uid
metadata.ownerReferences
~~~

**Events `BackOff`** có thể cho biết việc restart đang bị trì hoãn; **Events `Unhealthy`/`Killing`** có thể gợi ý probe dẫn đến restart; những thay đổi Pod UID gợi ý có controller tạo Pod mới.

### Bước 3 — Đọc log container của lần chạy trước

~~~bash
# Log container đang hoạt động hoặc instance gần nhất hiện có.
kubectl -n demo logs pod/orders-api-abc -c api --timestamps

# Log của container instance trước đó (nếu còn).
kubectl -n demo logs pod/orders-api-abc -c api --previous --timestamps

# Xem một phần cuối của log để giảm lượng dữ liệu.
kubectl -n demo logs pod/orders-api-abc -c api --previous --tail=100
~~~

**`--previous` là công cụ quan trọng nhất** khi container crash rất nhanh: lệnh `kubectl logs` thông thường có thể lấy log của instance mới chưa in gì, trong khi log instance cũ chứa exception thật.

Tuy nhiên `--previous` không bảo đảm trả toàn bộ lịch sử. Log có thể bị runtime dọn, container chưa từng có instance trước hoặc Pod đã bị xóa. Với production, nên có log tập trung gắn nhãn **namespace, Pod UID, container name, image version và thời gian**.

### Bước 4 — Nhận diện tiến trình bị kill hay tự exit

Đối chiếu các bằng chứng:

1. **`lastState.terminated.exitCode`** và **`reason`**.
2. Log cuối trước thời điểm `finishedAt`.
3. Events liên quan probe, OOM, image, volume và node.
4. Thay đổi image/config gần đây và lịch rollout.
5. Dữ liệu từ monitoring nếu có.

Không có log exception nhưng container có `exitCode: 137` không đủ để quy kết lỗi ứng dụng; cần xem `OOMKilled` hoặc tín hiệu quản trị.

### Bước 5 — Đối chiếu controller và readiness

~~~bash
kubectl -n demo get deployments,replicasets,pods -o wide
kubectl -n demo describe deployment orders-api
kubectl -n demo get endpointslices -l kubernetes.io/service-name=orders-api
~~~

Nếu tên Deployment hoặc Service thực tế khác, thay theo kết quả `kubectl get`. Điều cần biết là lỗi restart có khiến các replica **NotReady** và Service **không còn backend phục vụ** hay không. Một Service có ClusterIP vẫn có thể trả lỗi khi mọi endpoint đang NotReady.

### Bước 6 — Ghi nhận trước khi thay đổi

Một bản ghi điều tra tối thiểu:

~~~text
Cluster/context: lab-k8s
Namespace: demo
Pod/UID: orders-api-abc / <pod-uid>
Container: api
Image: <tag-or-digest>
restartPolicy: Always
restartCount: 7
state: Waiting (CrashLoopBackOff)
lastState: Terminated (exitCode=1, reason=Error)
Evidence: exception "invalid configuration" in previous logs
Recent change: ConfigMap revision / rollout time
Assessment: cấu hình ứng dụng lỗi khi khởi động
Next action: sửa config, kiểm thử, rollout đúng controller
~~~

Đây là **mẫu báo cáo**, không phải dữ liệu từ cluster thật. Không đưa giá trị Secret, token hoặc credentials vào ticket công khai.

## 7. Thực hành có kiểm soát: tạo CrashLoopBackOff trên cluster lab

**Chỉ chạy trên cluster lab** với namespace được phép sử dụng. Bài thực hành cố ý tạo container thoát thất bại liên tục để quan sát backoff, **không áp dụng manifest này cho môi trường production**.

### 7.1. Chuẩn bị

Giả sử namespace `demo` đã tồn tại. Xác nhận context/namespace:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace demo
~~~

Nếu chưa có `demo` và bạn được cấp quyền tạo namespace lab riêng:

~~~bash
# Chỉ tạo khi được phép và chưa tồn tại.
# kubectl create namespace demo
~~~

### 7.2. Manifest container cố ý exit `42`

Lưu manifest sau trong môi trường lab thành `crash-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: crash-demo
  namespace: demo
  labels:
    app: crash-demo
spec:
  restartPolicy: Always
  containers:
    - name: failing-app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Starting demo at $(date -u)"
          echo "Intentional failure: exit 42"
          exit 42
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
~~~

**Dự đoán trước khi chạy:** process in hai dòng log rồi kết thúc `42`. Do `restartPolicy: Always`, kubelet sẽ thử restart. Sau khi lỗi lặp lại, trạng thái container có thể hiện `CrashLoopBackOff` và khoảng chờ tăng. Pod vẫn tồn tại với cùng UID trong các lần **container restart**.

### 7.3. Quan sát vòng lặp

~~~bash
kubectl apply -f crash-demo.yaml
kubectl -n demo get pod crash-demo -o wide

# Theo dõi trạng thái trong một cửa sổ terminal;
# Ctrl+C để dừng theo dõi.
kubectl -n demo get pod crash-demo -w
~~~

Ở một terminal khác:

~~~bash
# Đọc sự kiện, trạng thái container và chính sách restart.
kubectl -n demo describe pod crash-demo
kubectl -n demo get pod crash-demo -o yaml

# Xem lần chạy mới nhất và lần trước khi log còn tồn tại.
kubectl -n demo logs pod/crash-demo -c failing-app
kubectl -n demo logs pod/crash-demo -c failing-app --previous

# Xem Events theo thời gian.
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
~~~

**Kết quả kỳ vọng** sau khi có ít nhất một lần restart:

~~~text
RESTARTS tăng: 0 → 1 → 2 → ...
lastState.terminated.exitCode: 42
state.waiting.reason: CrashLoopBackOff (trong giai đoạn backoff)
Events có thể gồm BackOff
~~~

Không phải mọi thời điểm `get pod` đều thấy `CrashLoopBackOff`: khi container vừa được thử lại, trạng thái có thể thoáng chuyển sang `Running` hoặc `Terminated`. Nếu `--previous` chưa có log, có thể chưa có lần khởi chạy trước hoặc log đã được dọn; dùng `describe` và thử quan sát tiếp.

### 7.4. So sánh khi không restart

Trong một **bản Pod thử nghiệm riêng**, nếu thay:

~~~yaml
spec:
  restartPolicy: Never
~~~

và giữ command `exit 42`, kubelet sẽ **không** restart container trong Pod đó. Pod có thể kết thúc ở phase `Failed`; bạn có thể lấy trạng thái và log để biết đây là một lần thực thi hữu hạn.

**Không được đổi `restartPolicy` của Pod đang chạy rồi trông chờ patch có hiệu lực.** Nhiều trường của Pod spec không thể thay đổi trực tiếp sau khi tạo. Để so sánh, hãy dùng **Pod lab mới với tên khác** hoặc xóa/tạo lại Pod lab sau khi đã hiểu tác động; không thử trên Pod được controller/nhóm khác quản lý.

### 7.5. Phục hồi: thay workload lỗi bằng tiến trình chạy bền

Với Pod demo đã được tạo trực tiếp, bạn có thể chủ động **xóa đúng Pod lab**, rồi áp dụng lại manifest đã sửa. Trước khi xóa, ghi lại UID và restartCount cũ để thấy dữ liệu không tự truyền sang Pod mới:

~~~bash
kubectl -n demo get pod crash-demo -o yaml
kubectl -n demo delete pod crash-demo
~~~

Sau đó, trong file `crash-demo.yaml` ở môi trường lab, thay phần command/args của `failing-app` thành:

~~~yaml
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Application is healthy"
          exec sleep 3600
~~~

Giữ nguyên các trường còn lại và tạo lại:

~~~bash
kubectl apply -f crash-demo.yaml
kubectl -n demo get pod crash-demo -o wide
kubectl -n demo describe pod crash-demo
kubectl -n demo logs pod/crash-demo -c failing-app
~~~

Pod mới có **UID mới**, `restartCount` bắt đầu lại trong Pod đó. Khi `sleep` hoạt động, container không còn thoát ngay và không còn vòng crash. Điều này minh họa việc **sửa nguyên nhân** chứ không phải "xóa trạng thái CrashLoopBackOff".

### 7.6. Dọn lab

~~~bash
# Chỉ xóa Pod được bài lab này tạo.
kubectl -n demo delete pod crash-demo --ignore-not-found
~~~

Đừng xóa toàn bộ namespace `demo` nếu namespace đó chứa tài nguyên của bài học hoặc người khác. Không dùng `kubectl delete all --all -A` hoặc xóa Pod production để "reset" restartCount.

## 8. Job và Deployment: hai kiểu retry khác nhau

Đây là hai tình huống dễ bị nhầm:

### 8.1. Deployment: tiến trình dài hạn bị restart, Pod có thể vẫn tồn tại

Giả sử Deployment có hai Pod, mỗi Pod chứa một API container với `restartPolicy: Always`. Nếu container của Pod A crash liên tục:

1. Kubelet trên node chứa Pod A thử restart container và áp dụng backoff.
2. `restartCount` của container trong Pod A tăng.
3. Pod A có thể ở tình trạng `NotReady`; Service tránh chọn nó làm backend bình thường.
4. Deployment vẫn có thể thấy **hai Pod đang tồn tại**, nhưng `readyReplicas` chỉ là một.
5. Rollout có thể chậm, `ProgressDeadlineExceeded` hoặc condition liên quan xuất hiện nếu không hội tụ theo cấu hình.

**Restart một container không tự khởi động một Pod hoàn toàn mới**. Nếu Pod bị xóa hoặc node gặp lỗi khiến cần thay Pod, controller sẽ quản lý quá trình thay thế riêng.

### 8.2. Job với `OnFailure`: lỗi có thể restart trong Pod

~~~yaml
# Ví dụ học tập, không chạy ngoài cluster lab vì tác vụ cố ý thất bại.
apiVersion: batch/v1
kind: Job
metadata:
  name: batch-fail-once-demo
  namespace: demo
spec:
  backoffLimit: 2
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: OnFailure
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args: ["echo failed; exit 7"]
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              memory: 64Mi
~~~

Ở đây, task liên tục thất bại. Kubelet có thể restart container **trong cùng Job Pod**, trong khi Job controller theo dõi số lần thất bại để quyết định có vượt giới hạn retry không. `activeDeadlineSeconds` là rào chắn thời gian cho Job trong bài lab, không bảo đảm mọi trường hợp sẽ có đúng một lượng restart cố định.

### 8.3. Job với `Never`: lỗi có thể dẫn tới Pod thử lại riêng

Nếu đổi Pod template của Job thành `restartPolicy: Never`:

~~~yaml
spec:
  template:
    spec:
      restartPolicy: Never
~~~

Container thoát lỗi sẽ **không** bị restart trong Pod cũ. Khi Job cho phép retry, Job controller có thể tạo **Pod khác** cho lần thử mới, và cả hai Pod có trạng thái/UID/`restartCount` riêng. Vì vậy tổng số Pod thất bại của Job và `restartCount` trong một Pod **là hai thước đo khác nhau**.

### 8.4. CronJob không chạy "vĩnh viễn" trong một Pod

CronJob tạo **Job** theo lịch; từng Job có vòng đời hữu hạn. Cần tách:

- **Lịch có tạo Job mới hay không?** Kiểm tra CronJob, Events, `concurrencyPolicy`, missed schedule.
- **Job có hoàn thành không?** Kiểm tra Job `Complete/Failed`, `backoffLimit`, `activeDeadlineSeconds`.
- **Pod/container của một lần thực thi gặp lỗi gì?** Kiểm tra `restartCount`, `state`, `lastState` và logs.

Một báo cáo hoàn thành rồi exit `0` là thành công của **Job**, không phải lý do để restart liên tục như web server.

## 9. Probes và vòng restart: cấu hình tránh tự gây CrashLoopBackOff

### 9.1. Ví dụ sai: liveness kiểm tra quá sớm

Giả sử API khởi động bình thường mất 45 giây, nhưng liveness đặt:

~~~yaml
livenessProbe:
  httpGet:
    path: /healthz
    port: 8080
  initialDelaySeconds: 5
  periodSeconds: 5
  failureThreshold: 3
~~~

Nếu API chưa lắng nghe hoặc chưa trả 200 trong thời gian probe, kubelet có thể kill nó trước khi warm-up xong, rồi lại thử khởi chạy. Khi lặp nhiều lần, bạn quan sát `CrashLoopBackOff` dù mã ứng dụng không nhất thiết có bug.

### 9.2. Ví dụ cải thiện: startup, readiness và liveness tách mục tiêu

~~~yaml
# Trích đoạn dành cho một container HTTP có các endpoint tương ứng.
startupProbe:
  httpGet:
    path: /startup
    port: 8080
  periodSeconds: 5
  failureThreshold: 18
readinessProbe:
  httpGet:
    path: /ready
    port: 8080
  periodSeconds: 5
  failureThreshold: 2
livenessProbe:
  httpGet:
    path: /live
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

Trong ví dụ, startup probe cho phép khoảng **90 giây** (18 lần × 5 giây, xấp xỉ theo chu kỳ) để ứng dụng sẵn sàng khởi động; readiness kiểm tra khả năng nhận traffic; liveness kiểm tra tiến trình còn phục vụ được theo tiêu chí riêng.

**Các endpoint `/startup`, `/ready`, `/live` chỉ là ví dụ**: ứng dụng phải triển khai chúng đúng cách. Không sao chép nguyên manifest nếu server thực chỉ có `/healthz`. Nếu probe không có endpoint thật, nó sẽ tự tạo vòng lỗi.

### 9.3. Thiết kế đúng "khỏe" và "sẵn sàng"

- **Readiness** có thể phụ thuộc vào điều kiện nghiệp vụ để nhận request, nhưng không nên chỉ báo Ready khi dữ liệu chưa đủ điều kiện thật.
- **Liveness** nên kiểm tra lỗi mà **restart có khả năng giúp phục hồi** (ví dụ deadlock không tự hồi phục), không biến mọi sự cố database tạm thời thành restart storm.
- **Startup** hữu ích cho ứng dụng khởi động lâu, load model, restore cache hoặc chạy bước warm-up.
- **Graceful shutdown** và `terminationGracePeriodSeconds` phù hợp giúp tránh nhầm việc Pod đang rollout bình thường với crash bất thường.

Một probe trả `200` chưa bảo đảm database ghi an toàn hay kết quả nghiệp vụ đúng. Nó chỉ kiểm tra tiêu chí đã được thiết kế, vì vậy phải bổ sung metrics, traces và kiểm thử kết quả ứng dụng.

## 10. Các tình huống troubleshooting thực tế

### Tình huống A — Cột RESTARTS tăng nhanh, log hiện tại trống

**Quan sát:** `kubectl get pods` báo `CrashLoopBackOff`, `RESTARTS: 15`, nhưng `kubectl logs` gần như không có gì.

**Hướng kiểm tra:**

~~~bash
kubectl -n demo describe pod TEN_POD
kubectl -n demo logs TEN_POD -c TEN_CONTAINER --previous --tail=100
kubectl -n demo get pod TEN_POD -o yaml
~~~

**Giải thích:** container có thể chạy quá ngắn, log hiện tại thuộc instance mới còn rỗng. `--previous` có thể lấy log instance trước. Sau đó đọc `lastState` và Events để xác nhận exit code.

### Tình huống B — Exit 0 nhưng Pod vẫn CrashLoopBackOff

**Quan sát:** App in "completed successfully", `lastState.terminated.exitCode: 0`, nhưng `restartCount` tăng.

**Giải thích:** Pod `restartPolicy: Always` đang chạy **công việc hữu hạn**. Kiểm tra lệnh entrypoint và mục tiêu nghiệp vụ; chuyển sang Job nếu tác vụ cần chạy rồi kết thúc thay vì dùng Deployment chạy mãi.

### Tình huống C — `OOMKilled` sau khi tăng lưu lượng

**Quan sát:** Container có `lastState.terminated.reason: OOMKilled`, `exitCode` thường là `137`, Pod có khoảng thời gian Running rồi crash.

**Hướng kiểm tra:** container memory limit, usage theo thời gian, heap profile, lượng request đồng thời, cache, batch size và áp lực node. Đừng chỉ tăng limit vô hạn; giới hạn thiếu có thể gây ảnh hưởng lên các workload cùng node.

### Tình huống D — Probe làm API không bao giờ đạt Ready

**Quan sát:** Events có `Unhealthy`, `Killing`, mỗi lần restart đều xảy ra trước khi ứng dụng khởi động xong.

**Hướng kiểm tra:** probe path/port có tồn tại không, thời gian warm-up, `initialDelaySeconds`, `periodSeconds`, `timeoutSeconds`, `failureThreshold`. Nếu phù hợp, dùng `startupProbe`; phân biệt `readiness` với `liveness`.

### Tình huống E — Một Pod mới không restart nhưng service vẫn lỗi

**Quan sát:** `restartCount=0`, Pod ở trạng thái `Pending` hoặc `ImagePullBackOff`.

**Giải thích:** Container có thể chưa từng khởi chạy, nên không có restart. Kiểm tra `FailedScheduling`, `FailedMount`, `ErrImagePull`, Secret và node network thay vì cố tìm `CrashLoopBackOff`.

### Tình huống F — Deployment mới restartCount bằng 0 sau rollout

**Quan sát:** Các Pod cũ từng restart 20 lần, Pod mới sau rollout báo 0.

**Giải thích:** Pod mới có UID mới và lịch sử container riêng. Cần xem log/metric của Pod cũ hoặc log tập trung; **0 restart trên Pod mới không chứng minh release đã chữa mọi lỗi**. Theo dõi error rate, readiness và số restart theo thời gian sau rollout.

### Tình huống G — Job tạo nhiều Pod Failed nhưng mỗi Pod RESTARTS=0

**Quan sát:** Job dùng `restartPolicy: Never`, task exit khác 0, Job controller tạo Pod retry.

**Giải thích:** Vì kubelet **không restart container trong mỗi Pod**, bộ đếm của mỗi Pod có thể bằng 0; retry xảy ra ở **lớp Job**. Xem `kubectl describe job`, `backoffLimit`, danh sách Pod và logs từng lần thử.

## 11. Ma trận so sánh nhanh các khái niệm dễ nhầm

| Thuật ngữ | Bản chất | Câu hỏi nên hỏi |
| --- | --- | --- |
| **`restartPolicy`** | Quy tắc kubelet áp dụng sau khi container kết thúc | Thoát mã `0`/khác `0` có được restart không? |
| **`restartCount`** | Bộ đếm container restart được ghi nhận trong Pod hiện tại | Container này đã được khởi chạy lại bao nhiêu lần? |
| **`state.waiting`** | Container hiện chưa chạy và đang chờ | Đang chờ vì image, config, backoff hay lý do nào? |
| **`lastState.terminated`** | Kết quả instance container trước đó | Exit code, reason, thời điểm kết thúc là gì? |
| **`CrashLoopBackOff`** | Lý do chờ trước lần restart do vòng khởi chạy lặp | Vì sao tiến trình liên tục kết thúc? |
| **`Pod.status.phase`** | Tình trạng tổng quát của Pod trong tập phase chuẩn | Pod đang Pending/Running/Succeeded/Failed/Unknown? |
| **Pod bị thay thế** | Controller tạo Pod mới để duy trì trạng thái mong muốn | UID có đổi không? Dữ liệu tạm có mất không? |
| **Readiness probe** | Đánh giá khả năng nhận traffic | Vì sao Pod chưa thành backend Ready? |
| **Liveness/startup probe** | Có thể dẫn tới kubelet kill/restart container | Probe có đang tự gây vòng restart không? |
| **Job retry** | Controller xử lý thất bại của công việc | Retry trong cùng Pod hay tạo Pod mới? |

### 11.1. Những ngộ nhận cần sửa

**"`CrashLoopBackOff` là một Pod phase."** Không đúng. Đây là lý do hiển thị của container đang chờ restart; Pod phase có tập giá trị riêng.

**"`restartCount: 0` chứng minh chưa từng có downtime."** Không đúng. Pod có thể bị thay thế, không được schedule, không Ready hoặc bị lỗi trước khi container chạy.

**"Tăng `restartPolicy` từ Never sang Always sẽ tự sửa lỗi."** Không đúng. Chính sách điều khiển retry, không tự giải quyết lỗi ứng dụng, cấu hình, dữ liệu hay hạ tầng.

**"Mọi container có exitCode 137 đều do thiếu RAM."** Không đúng. Cần đối chiếu `reason: OOMKilled` và dấu hiệu OOM khác.

**"Liveness failure chỉ làm Pod NotReady."** Chưa đủ. Liveness vượt ngưỡng có thể khiến kubelet **kill/restart container**; readiness thất bại thông thường chỉ thay đổi điều kiện sẵn sàng.

**"Xóa Pod production là cách reset CrashLoopBackOff."** Nguy hiểm và thường không giải quyết nguyên nhân; controller có thể tạo Pod mới lại crash, đồng thời làm mất log/trạng thái phục vụ chẩn đoán.

**"Job có `restartPolicy: Never` nghĩa là thất bại không bao giờ được retry."** Không đúng. Job controller vẫn có thể tạo Pod khác, theo chính sách Job.

**"Mỗi khi `restartCount` tăng là controller tạo Pod mới."** Không đúng. Kubelet thường restart container **trong cùng Pod**; Pod mới có UID khác.

## 12. Bài tập tự kiểm tra

### Bài tập 1 — Đọc trạng thái đúng

Một Pod có:

~~~yaml
status:
  phase: Running
  containerStatuses:
    - name: api
      ready: false
      restartCount: 6
      state:
        waiting:
          reason: CrashLoopBackOff
      lastState:
        terminated:
          exitCode: 1
          reason: Error
~~~

**Câu hỏi:** Pod có "Running" và "CrashLoopBackOff" đồng thời là lỗi dữ liệu API không? Lần điều tra tiếp theo cần gì?

**Gợi ý đáp án:** Không mâu thuẫn: Pod phase là trạng thái tổng quát, còn container ở trạng thái waiting do backoff. Đọc `describe pod`, Events và `logs --previous -c api`, xác định exit code 1 liên quan lỗi nào.

### Bài tập 2 — Chọn policy cho HTTP server và batch

Một HTTP server cần chạy liên tục; một chương trình xuất file CSV một lần rồi exit 0. Nên chọn controller và chính sách restart nào?

**Gợi ý đáp án:** HTTP server thường dùng **Deployment + `Always`**. Công việc hữu hạn dùng **Job + `OnFailure` hoặc `Never`** tùy cách retry; không dùng Deployment chỉ để chạy script rồi thoát.

### Bài tập 3 — RestartCount và Pod UID

Pod A có `restartCount: 18` và UID A. Sau một lần rollout, Pod B có `restartCount: 0` và UID B. Bạn có thể kết luận lỗi cũ biến mất chưa?

**Gợi ý đáp án:** Chưa. Đây là hai Pod khác nhau; bộ đếm không cộng dồn. Cần kiểm tra log/metric release mới, error rate và readiness theo thời gian.

### Bài tập 4 — Probe khởi động chậm

Ứng dụng cần 60 giây để tải dữ liệu, nhưng liveness kiểm tra từ giây thứ 5 và kill sau ba lần fail. Container không bao giờ đạt Ready. Cách khắc phục?

**Gợi ý đáp án:** Kiểm tra Events xác nhận probe dẫn đến `Killing`; cấu hình **startupProbe** và ngưỡng phù hợp, tách readiness/liveness theo tiêu chí thật, tránh lặp kill trước khi warm-up xong.

### Bài tập 5 — Giải thích Job `Never`

Job retry ba lần bằng ba Pod Failed, mỗi Pod `restartCount: 0`. Điều gì xảy ra?

**Gợi ý đáp án:** Với `restartPolicy: Never`, container không restart trong Pod; **Job controller tạo Pod mới** cho các lần thử theo chính sách Job. Cần đọc Job status/Events và log từng Pod.

### Bài tập 6 — OOM hay SIGKILL?

Container có `exitCode: 137` nhưng `lastState.terminated.reason` là `Error`, không phải `OOMKilled`. Có được kết luận memory limit quá thấp không?

**Gợi ý đáp án:** Không. 137 thường gợi ý SIGKILL nhưng không xác định duy nhất OOM. Cần kiểm tra Events, kubelet/runtime info theo quyền, memory metrics và thời điểm container/Pod bị kết thúc.

### Bài tập 7 — Readiness fail có làm restart không?

Container trả HTTP 503 ở readiness probe suốt hai phút, nhưng liveness vẫn trả thành công; tiến trình vẫn chạy. `restartCount` có bắt buộc tăng không?

**Gợi ý đáp án:** Không. Readiness thất bại khiến container/Pod NotReady và ảnh hưởng Service endpoints, nhưng không trực tiếp kill/restart. Nếu kubelet restart, cần tìm **nguyên nhân khác**.

### Bài tập 8 — Dependency bị lỗi tạm

API thoát ngay khi PostgreSQL chưa sẵn sàng. Khi database đang phục hồi, tất cả Pod API vào CrashLoopBackOff. Bạn nên thay đổi gì?

**Gợi ý đáp án:** Kiểm tra tình trạng database/Service/mạng, thiết kế **retry có backoff và giới hạn hợp lý** trong ứng dụng hoặc quy trình khởi động, dùng readiness để ngừng nhận traffic khi chưa thể phục vụ. Không chữa bằng cách xóa Pod hàng loạt hoặc tắt mọi probe.

### Bài tập 9 — Điều tra Pod nhiều container

Pod có container `api` và `metrics-sidecar`. `kubectl get pods` hiển thị `1/2 Ready`, `RESTARTS: 5`. Làm sao biết container nào gặp lỗi?

**Gợi ý đáp án:** `kubectl describe pod TEN_POD`, xem `status.containerStatuses[]` theo `name`, `restartCount`, `state` và `lastState`; lấy log từng container bằng `-c`, dùng `--previous` nếu có instance trước.

### Bài tập 10 — Phân biệt chưa khởi chạy và crash

Pod đang `Pending`, Events có `FailedMount`; chưa có container log hay `restartCount`. Có phải `CrashLoopBackOff` không?

**Gợi ý đáp án:** Chưa. Pod chưa tạo/khởi chạy container thành công vì volume chưa được mount. Điều tra PVC/PV, CSI, quyền volume và node; đừng áp dụng checklist ứng dụng crash khi lớp chuẩn bị container còn lỗi.

## 13. Checklist khi gặp CrashLoopBackOff

Trong cluster được cấp quyền, hãy theo thứ tự:

- [ ] Xác minh context, namespace, tên Pod, **Pod UID** và container cần điều tra.
- [ ] Đọc `spec.restartPolicy` và xác định controller sở hữu Pod.
- [ ] Đọc `restartCount`, `state`, `lastState.terminated.reason` và `exitCode` theo **từng container**.
- [ ] Lấy `kubectl logs -c CONTAINER --previous` và log hiện tại nếu còn.
- [ ] Đọc `kubectl describe pod` cùng Events để tìm probe, OOM, image, volume hoặc node issue.
- [ ] Xem image/tag, command/args, env references, mount path và quyền filesystem.
- [ ] Kiểm tra readiness, liveness, startup, startup time, request/limit CPU/RAM và dependency.
- [ ] Phân biệt **container restart trong một Pod** với **Pod mới do controller tạo**.
- [ ] Đánh giá tác động tới số replica Ready, Service endpoints và kết quả nghiệp vụ.
- [ ] Sửa **nguyên nhân gốc**, kiểm thử trên lab/staging rồi rollout bằng controller thích hợp.
- [ ] Quan sát trong đủ thời gian sau sửa để xác nhận không còn vòng restart, metric lỗi ổn định và workload phục vụ đúng.
- [ ] Ghi bằng chứng mà không tiết lộ Secret/token hoặc xóa mất dữ liệu sự cố.

## 14. Kết luận

Ba khái niệm cần ghi nhớ:

| Khái niệm | Một câu giải thích |
| --- | --- |
| **`restartPolicy`** | Kubelet **có nên thử khởi động lại container** sau khi kết thúc hay không, theo loại thành công/thất bại và ràng buộc controller |
| **`restartCount`** | Số lần restart **đã ghi nhận của container trong một Pod**, không phải tổng số lần hỏng của toàn ứng dụng |
| **`CrashLoopBackOff`** | Container đang ở **vòng lỗi và chờ backoff trước lần thử tiếp theo**; đây là **triệu chứng**, không phải nguyên nhân gốc |

Khi Kubernetes cố đưa trạng thái thực tế về trạng thái mong muốn, việc thử restart là cần thiết nhưng **không thể sửa cấu hình sai, lỗi ứng dụng, OOM, probe quá gắt hoặc dependency chưa phục hồi**. Cách vận hành an toàn là tách biệt Pod và container, đọc `lastState`/exit code/Events/`logs --previous`, xác định controller và chọn phương án sửa đúng lớp. Kỹ năng này kết nối trực tiếp với Deployment rollout, Service readiness, scheduling, giới hạn tài nguyên, RBAC quan sát, autoscaling và troubleshooting workload trên cluster Kubernetes.
