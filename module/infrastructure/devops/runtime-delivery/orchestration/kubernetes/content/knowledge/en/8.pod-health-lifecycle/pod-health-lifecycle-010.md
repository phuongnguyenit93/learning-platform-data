# Phân biệt container restart với việc Pod bị xóa hoặc được controller thay thế

## 1. Vì sao cần phân biệt hai loại thay đổi?

Trong Kubernetes, kỹ sư vận hành thường thấy thông báo như `RESTARTS=3`, `CrashLoopBackOff` hoặc một Pod cũ biến mất và Pod có tên khác xuất hiện. Các hiện tượng này trông giống nhau ở góc nhìn ứng dụng — tiến trình phải khởi động lại — nhưng **cơ chế và cách chẩn đoán rất khác nhau**:

- **Container restart:** kubelet khởi động một *container instance mới bên trong cùng Pod object*. Danh tính Pod (`metadata.uid`) giữ nguyên, trong khi ID container thay đổi; bộ đếm `restartCount` thường tăng.
- **Pod bị xóa và tạo thay thế:** object Pod cũ bước vào quá trình kết thúc và bị xóa; controller như ReplicaSet tạo một **Pod object mới có UID mới** để tiếp tục đáp ứng số lượng replica mong muốn. Bộ đếm restart của Pod mới không tiếp tục từ Pod cũ.
- **Rollout của Deployment:** một cập nhật `spec.template` có thể khiến Deployment controller tạo ReplicaSet/Pod mới. Đây là **thay thế Pod theo cấu hình mong muốn**, ngay cả khi lệnh được dùng mang tên `kubectl rollout restart`.

Phân biệt đúng giúp trả lời hai câu hỏi khác nhau: “**Tại sao tiến trình trong Pod này phải chạy lại?**” và “**Tại sao Pod này bị chấm dứt, rồi một Pod khác xuất hiện?**”

Bài thuộc chương **Sức khỏe và vòng đời** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Kiến thức này hỗ trợ thực hành triển khai, cập nhật, giám sát và khắc phục sự cố Pod/Deployment/Service trên cluster theo trạng thái mong muốn; đồng thời liên hệ với scheduling, networking, lưu trữ, RBAC và autoscaling.

Sau bài học, bạn có thể:

1. Dùng Pod UID, tên Pod, container ID, `restartCount`, Pod phase, conditions và owner reference để nhận diện chính xác hiện tượng.
2. Giải thích tác động của `restartPolicy`, lỗi tiến trình, liveness/startup probe và OOM tới container restart.
3. Giải thích ReplicaSet thay thế Pod sau khi xóa, node eviction hoặc Pod failure; phân biệt với rolling update và `rollout restart`.
4. Đọc sự kiện, trạng thái trước đó, log hiện tại/log trước và giới hạn lưu trữ bằng `kubectl`.
5. Tự tái hiện **restart cùng Pod UID** và **thay thế bằng Pod UID mới** trên cluster lab an toàn.
6. Thiết kế cách giám sát phù hợp, tránh gộp container restart, Pod churn và rollout thành một chỉ số “số lần ứng dụng khởi động lại”.

> **Giới hạn thực hành:** Lab cố tình gây lỗi probe và xóa một Pod do Deployment quản lý. Chỉ chạy trong namespace thử nghiệm và context đã được xác nhận. Không dùng các lệnh gây lỗi này trên workload production.

## 2. Mô hình ba lớp: Deployment, Pod và container instance

Một ứng dụng sử dụng Deployment thường đi qua ba cấp điều khiển:

```mermaid
flowchart TB
    D["Deployment: replicas=1, Pod template"] --> R["ReplicaSet: bảo đảm 1 Pod phù hợp"]
    R --> P1["Pod P1, UID=uid-p1"]
    P1 --> C1["Container instance C1"]
    P1 --> C2["Container instance C2 sau restart"]
    R -. "Pod P1 bị xóa; ReplicaSet tạo thay thế" .-> P2["Pod P2, UID=uid-p2"]
    P2 --> C3["Container instance C3"]
```

Các mối quan hệ cần nhớ:

| Cấp | Trường/định danh quan trọng | Ai quản lý? | Khi nào thay đổi? |
| --- | --- | --- | --- |
| **Deployment** | `metadata.uid`, `metadata.generation`, `spec.replicas`, `spec.template` | Deployment controller | Khi cấu hình mong muốn thay đổi, scaling, rollout |
| **ReplicaSet** | `metadata.uid`, `spec.replicas`, `ownerReferences` | Deployment/ReplicaSet controller | Được tạo hoặc điều chỉnh để duy trì số Pod của phiên bản template |
| **Pod** | `metadata.name`, `metadata.uid`, `metadata.creationTimestamp`, `metadata.deletionTimestamp` | API server, controller và kubelet theo vai trò | Khi object Pod được tạo, bị xóa, bị đánh dấu kết thúc |
| **Container instance** | `status.containerStatuses[].containerID`, `restartCount`, `state`, `lastState` | Kubelet/container runtime của node | Khi container bắt đầu, thoát hoặc được kubelet tạo lại |
| **Ứng dụng bên trong container** | PID, exit code, health endpoint, logs | Tiến trình ứng dụng | Khi khởi động, crash, deadlock, hoàn tất hoặc nhận tín hiệu kết thúc |

Một Pod có thể chứa nhiều container. Mỗi container có `restartCount` riêng trong `status.containerStatuses[]`; init container và native sidecar có trạng thái riêng ở `status.initContainerStatuses[]`. Không tính tổng các bộ đếm như một giá trị “số lần Pod restart” do Kubernetes cung cấp sẵn.

### 2.1. UID mới là khóa nhận dạng Pod đáng tin cậy

Pod có hai thông tin dễ bị nhầm:

- `metadata.name` là tên hiển thị trong namespace. Deployment/ReplicaSet thường tạo Pod có phần hậu tố ngẫu nhiên; StatefulSet thường tái sử dụng tên ổn định như `db-0` sau khi thay Pod.
- `metadata.uid` là định danh duy nhất của **một lần tạo object**. Khi Pod bị xóa và được tạo lại, UID mới được cấp dù tên có thể giống trước.

Vì vậy, một dashboard gom dữ liệu theo **chỉ tên Pod** có thể bỏ sót thay thế của StatefulSet. Khi điều tra vòng đời, nên lưu **cluster + namespace + Pod UID + container name/container ID + timestamp**.

### 2.2. Minh họa cùng một ứng dụng qua ba thời điểm

Các ID dưới đây là **nhãn minh họa**, không phải giá trị lấy từ cluster thật.

| Thời điểm | Pod name | Pod UID | Container ID | Restart count |
| --- | --- | --- | --- | ---: |
| T0: ứng dụng chạy lần đầu | `web-abc` | `pod-uid-1` | `container-101` | 0 |
| T1: tiến trình crash, kubelet restart | `web-abc` | `pod-uid-1` | `container-102` | 1 |
| T2: Pod cũ bị xóa, ReplicaSet tạo thay thế | `web-def` | `pod-uid-2` | `container-201` | 0 |

T0 → T1 là **container restart trong cùng Pod**. T1 → T2 là **Pod replacement**. Tên Pod đổi không phải điều kiện bắt buộc của replacement; **UID đổi** mới là tín hiệu quyết định.

## 3. Pod phase, trạng thái container và cột STATUS không giống nhau

Một Pod có `status.phase` thuộc tập giá trị như `Pending`, `Running`, `Succeeded`, `Failed` hoặc `Unknown`. Nhưng cột `STATUS` do `kubectl get pods` hiển thị có thể là thông tin diễn giải từ trạng thái container, lý do chờ hoặc lý do kết thúc, nên không nhất thiết bằng `status.phase`.

| Giá trị quan sát | Tầng thông tin | Cách đọc |
| --- | --- | --- |
| `status.phase: Running` | Pod phase | Pod đã được gán node; ít nhất một container đã chạy/đang khởi động hoặc khởi động lại tùy trạng thái |
| `state.waiting.reason: CrashLoopBackOff` | Container state/reason | Kubelet đang trì hoãn lần thử tiếp theo vì container lỗi liên tiếp; **không phải Pod phase** |
| `state.waiting.reason: ImagePullBackOff` | Container state/reason | Kubelet chưa tải được image; container có thể **chưa từng khởi động**, không đồng nghĩa restart count đã tăng |
| `state.terminated.reason: Error` | Container state/reason | Một lần chạy container đã kết thúc lỗi |
| `lastState.terminated.reason: OOMKilled` | Container previous state | Container instance trước bị hệ thống kết thúc do OOM |
| `metadata.deletionTimestamp` có giá trị | Metadata Pod | Pod đã nhận yêu cầu xóa; `kubectl` thường hiển thị `Terminating` |
| `status.reason: Evicted` và phase Failed | Pod status | Kubelet đã đánh dấu Pod bị evict, thường do áp lực tài nguyên node |
| `Ready=False` | Pod condition | Pod không đáp ứng tiêu chí sẵn sàng; có thể do readiness probe mà **không có restart** |

**Ba câu hỏi kiểm tra nên tách ra:**

1. **Pod object còn tồn tại và UID hiện tại là gì?** Xem `metadata` và `ownerReferences`.
2. **Container hiện tại đang ở trạng thái gì?** Xem `status.containerStatuses[].state` và `lastState`.
3. **Pod có sẵn sàng nhận traffic không?** Xem `status.conditions`, readiness của từng container, Service/EndpointSlice và health check.

Không suy luận rằng Pod bị “restart” chỉ vì một dòng `STATUS` ngắn trong bảng thay đổi.

## 4. Khi nào kubelet restart container trong cùng Pod?

Kubelet trên node giám sát container và phối hợp với container runtime. Khi một container kết thúc, kubelet quyết định có tạo container instance khác **trong cùng Pod** dựa vào chính sách khởi động lại và ngữ nghĩa loại container.

### 4.1. Chính sách `spec.restartPolicy`

| Giá trị | Hành vi cơ bản | Workload điển hình |
| --- | --- | --- |
| `Always` | Thử khởi động lại app container khi container kết thúc, bất kể exit code | Deployment, StatefulSet, DaemonSet; đây cũng là mặc định của Pod |
| `OnFailure` | Khởi động lại app container khi thoát lỗi (exit code khác 0) | Một số Job/Pod tác vụ |
| `Never` | Không khởi động lại app container đã kết thúc trong chính Pod | Job/task cần giữ kết quả từng lần chạy |

Một Deployment yêu cầu Pod template có `restartPolicy: Always`. Ngược lại, Job thường có `OnFailure` hoặc `Never` và Job controller có thể tạo Pod mới khi cần retry theo cấu hình; không được áp chính sách của Deployment cho Job.

**Ngoại lệ cần hiểu:** Native sidecar được khai báo trong `initContainers[]` với `restartPolicy: Always` riêng có cơ chế vòng đời khác app container thông thường. Bảng trên tập trung vào container ứng dụng.

### 4.2. Các nguyên nhân restart container thường gặp

| Tác nhân | Bằng chứng thường thấy | Diễn giải |
| --- | --- | --- |
| Tiến trình chính thoát lỗi | `lastState.terminated.exitCode` khác 0, logs trước | Với `Always` / `OnFailure` phù hợp, kubelet tạo instance mới |
| Tiến trình thoát 0 nhưng Pod dùng `Always` | `lastState.terminated.exitCode: 0` | Kubelet vẫn thử chạy lại app container; exit 0 không bảo đảm container sẽ dừng hẳn |
| `livenessProbe` thất bại vượt ngưỡng | Events về `Unhealthy` và `Killing`, `restartCount` tăng | Kubelet kết thúc container rồi restart theo chính sách |
| `startupProbe` thất bại vượt ngưỡng | Probe failures và container termination | Container chưa qua giai đoạn khởi động; kubelet có thể restart |
| OOM kill | `lastState.terminated.reason: OOMKilled`, memory metrics/events khi có | Container bị kết thúc do áp lực/budget bộ nhớ; kiểm tra limit, usage và node |
| Container bị tiến trình khác/nhà vận hành gửi tín hiệu kết thúc | Exit code/signal/logs tùy trường hợp | Kubelet có thể restart theo chính sách khi Pod vẫn hoạt động |
| Node/container runtime gặp sự cố | Node/kubelet events và log hệ thống | Có thể dẫn tới restart container hoặc thay Pod, cần bằng chứng thêm |

**Readiness probe là ngoại lệ quan trọng:** Khi readiness probe thất bại, kubelet đánh dấu container/Pod `NotReady` và Service thông thường không gửi lưu lượng mới tới endpoint không sẵn sàng. **Readiness thất bại tự nó không yêu cầu kubelet restart container**.

### 4.3. CrashLoopBackOff là cơ chế backoff

Nếu container liên tục kết thúc sau khi khởi chạy, kubelet tăng thời gian chờ giữa các lần restart để tránh vòng lặp quá gắt. `CrashLoopBackOff` thường là **lý do chờ hiện tại**, không phải một Pod phase hay một nguyên nhân gốc.

Có thể do command sai, thiếu file cấu hình, quyền ghi bị từ chối, OOM, probe quá nghiêm, hoặc dependency chưa sẵn sàng. Cần đọc `lastState`, events và log của container trước đó để xác định **vì sao lần chạy trước kết thúc**.

Thời gian backoff thay đổi theo phiên bản/cấu hình Kubernetes và có thể được đặt lại sau một khoảng container chạy ổn định. Không thiết kế alert chỉ dựa vào một chuỗi trạng thái ngắn mà bỏ qua tuổi Pod, restart count và mức độ lỗi thực tế.

### 4.4. Restart container giữ gì và mất gì?

Khi kubelet thay container instance nhưng vẫn dùng cùng Pod:

- **Pod UID, namespace và thường cả node đã gán không đổi.** Một Pod đã được gán node không được scheduler chuyển sang node khác như thao tác di cư trực tiếp.
- **Container ID, tiến trình/PID và writable layer của container có thể đổi.** Dữ liệu chỉ lưu trong filesystem có thể ghi của container trước không được xem là bền vững.
- **Volume thuộc Pod**, chẳng hạn `emptyDir`, tiếp tục tồn tại trong vòng đời **cùng Pod**, nên dữ liệu trong volume thường còn sau một container restart. `emptyDir` bị mất khi Pod bị xóa/evict và không còn vòng đời Pod tương ứng.
- **PVC** là đối tượng lưu trữ có vòng đời riêng: dữ liệu có thể tồn tại sau Pod replacement tùy reclaim policy, loại volume, cách mount và quyền truy cập; không kết luận từ mỗi tên PVC.
- Pod IP thường ổn định khi chỉ restart container, nhưng thay Pod có thể đổi IP. Ứng dụng nên kết nối qua Service/DNS phù hợp thay vì ghim Pod IP.

## 5. Khi nào một Pod bị xóa và có Pod khác thay thế?

Pod là đơn vị vòng đời của Kubernetes. Sau khi Pod object bị xóa, nó **không được “hồi sinh” với UID cũ**. Nếu workload được một controller quản lý, controller đối chiếu trạng thái thực tế với yêu cầu khai báo và tạo Pod mới khi thiếu replica.

### 5.1. ReplicaSet đáp ứng số lượng replica mong muốn

Ví dụ Deployment có `spec.replicas: 2`. ReplicaSet tương ứng cố duy trì hai Pod phù hợp với selector:

```mermaid
sequenceDiagram
    participant U as Người vận hành
    participant API as API server
    participant RS as ReplicaSet controller
    participant K as Kubelet
    U->>API: Xóa Pod P1
    API-->>K: Pod P1 có deletionTimestamp
    K->>K: Dừng container và kết thúc Pod P1
    RS->>API: Quan sát số Pod hợp lệ dưới 2
    RS->>API: Tạo Pod P3 từ Pod template
    API-->>U: Pod P3 có UID mới
```

Các thao tác diễn ra bất đồng bộ: ReplicaSet có thể bắt đầu tạo replacement **trước khi Pod cũ đã biến mất hoàn toàn**, tùy trạng thái Pod và cách controller đếm replica. Không giả định thời điểm chuyển giao chính xác chỉ từ sơ đồ.

Một Pod **trần** được tạo trực tiếp bằng `kubectl run` hoặc manifest `kind: Pod`, nếu không có controller chịu trách nhiệm, thường **không tự xuất hiện lại** sau khi xóa. Trước khi mong đợi Pod được thay thế, hãy kiểm tra `metadata.ownerReferences`.

### 5.2. Những tình huống dẫn tới Pod replacement

| Tình huống | Pod cũ có thể ra sao? | Ai tạo Pod kế tiếp? | Vì sao khác restart container? |
| --- | --- | --- | --- |
| `kubectl delete pod` trên Pod thuộc ReplicaSet | Có `deletionTimestamp` rồi bị xóa | ReplicaSet controller | Pod mới có UID mới; không cộng tiếp restart count |
| `kubectl rollout restart deployment` | Deployment cập nhật Pod template, các Pod cũ được thay theo chiến lược rollout | Deployment/ReplicaSet | Đây là **rollout Pod mới**, không phải kubelet restart container tại chỗ |
| Đổi image/config trong `spec.template` | ReplicaSet/Pod cũ được thay dần bằng template mới | Deployment/ReplicaSet | Có revision/ReplicaSet mới, Pod UID mới |
| Tăng/giảm `spec.replicas` hoặc HPA scale | Có thể tạo thêm hoặc xóa bớt Pod | Controller tương ứng | Số Pod thay đổi theo desired state, không phải vì container lỗi |
| Pod bị evict khi node chịu áp lực | Pod có thể chuyển Failed với `reason: Evicted` | Controller quản lý workload nếu còn cần replica | Pod cũ không được restart trên node khác với cùng UID |
| Node bị hỏng/mất liên lạc đủ lâu | Pod cũ có thể bị đánh dấu không còn phục vụ và được xử lý thay thế theo chính sách controller/node | Controller sau quá trình phát hiện/xử lý | Cần phân tích node conditions/taints/timestamps, không chỉ nhìn tên Pod |
| Job thất bại với `restartPolicy: Never` | Pod chạy thất bại, Job có thể tạo Pod mới nếu retry còn được phép | Job controller | Đếm retry/`backoffLimit` và trạng thái Job, không gộp với restart của container |
| StatefulSet thay Pod `db-0` | Pod mới có thể mang **cùng tên** `db-0` | StatefulSet controller | **UID vẫn khác** dù tên giữ nguyên |

**Cẩn trọng với eviction và node failure:** Pod replacement có thể mất thời gian do volume detach/attach, node taints, topology và khả năng schedule. Không mặc định hai Pod đã cùng chạy khỏe mạnh trong khoảng thay thế.

### 5.3. Lệnh có chữ “restart” không nhất thiết chỉ restart container

`kubectl rollout restart deployment/<tên>` thực hiện thay đổi trên **Pod template của Deployment**, thường qua annotation thời điểm restart. Deployment controller tạo/điều chỉnh ReplicaSet để các Pod mới xuất hiện theo chiến lược rolling update. Mỗi Pod mới có một UID mới và container instance mới.

Ngược lại, khi liveness probe khiến kubelet restart một container **trong Pod hiện có**, Deployment không cần thay `spec.template`; ReplicaSet có thể không làm gì vì số Pod vẫn đúng.

Vì vậy:

- **Container restart:** quan sát `status.containerStatuses[].restartCount` của **cùng Pod UID**.
- **Rollout restart:** quan sát generation/revision của Deployment, ReplicaSet mới, thay đổi tập Pod UID.
- **Xóa Pod để controller tái tạo:** quan sát Pod cũ xóa, Pod mới của **cùng ReplicaSet** nếu template không đổi.

## 6. Cách điều tra: đối chiếu UID, container ID và trạng thái trước đó

Đầu tiên xác nhận đang dùng đúng cluster và namespace. Các lệnh sau dùng `<NAMESPACE>` và `<POD>` như placeholder: hãy thay bằng tên thực tế trước khi chạy; đừng sao chép nguyên dấu góc vào shell.

```bash
kubectl config current-context
kubectl get pods -n <NAMESPACE> -o wide
kubectl get pod <POD> -n <NAMESPACE> -o yaml
kubectl describe pod <POD> -n <NAMESPACE>
```

### 6.1. Những trường quan trọng trong Pod YAML

| Vị trí | Ý nghĩa khi điều tra |
| --- | --- |
| `metadata.uid` | Khóa phân biệt restart tại chỗ với replacement |
| `metadata.creationTimestamp` | Pod tồn tại từ khi nào; hỗ trợ đối chiếu mốc sự cố |
| `metadata.deletionTimestamp` | Có yêu cầu xóa/termination trong tiến trình hay không |
| `metadata.ownerReferences` | Pod thuộc ReplicaSet/Job/StatefulSet hay không; tra lên controller |
| `spec.nodeName` | Node nhận Pod; đối chiếu node failure hoặc eviction |
| `spec.restartPolicy` | Kubelet có thể restart container sau exit hay không |
| `status.phase` / `status.reason` | Pod đang ở giai đoạn và kết quả vòng đời nào |
| `status.conditions` | `PodScheduled`, `Initialized`, `ContainersReady`, `Ready` và điều kiện bổ sung nếu có |
| `status.containerStatuses[].containerID` | ID instance hiện tại; đổi sau khi container được tạo lại |
| `status.containerStatuses[].restartCount` | Số lần restart được báo cáo cho container trong **Pod hiện tại** |
| `status.containerStatuses[].state` | Container hiện `running`, `waiting` hay `terminated` |
| `status.containerStatuses[].lastState` | Thông tin lần kết thúc trước, nếu còn lưu trong status |

Dùng JSONPath để trích xuất các trường chọn lọc:

```bash
kubectl -n <NAMESPACE> get pod <POD> \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.status.containerStatuses[0].containerID}{"\n"}{.status.containerStatuses[0].restartCount}{"\n"}'
```

Lệnh nối dòng `\` dành cho Bash; trong PowerShell, đặt lệnh trên một dòng hoặc dùng cú pháp xuống dòng tương ứng. Nếu Pod nhiều container, `[0]` chỉ phần tử đầu của danh sách; **đọc tên container** rồi chọn phần tử đúng. Tham số JSONPath có thể hiển thị trường trống nếu container đang chưa được tạo.

### 6.2. Đọc đúng log và sự kiện

```bash
kubectl -n <NAMESPACE> logs pod/<POD> -c <CONTAINER> --tail=100
kubectl -n <NAMESPACE> logs pod/<POD> -c <CONTAINER> --previous --tail=100
kubectl -n <NAMESPACE> get events --sort-by=.metadata.creationTimestamp
kubectl -n <NAMESPACE> describe pod <POD>
```

- `logs --previous` chỉ lấy **instance container trước** trong Pod còn tồn tại khi log đó còn được node/runtime giữ. Nó **không** truy cập được log của một Pod cũ đã xóa chỉ bằng cách đưa tên Pod mới.
- `kubectl describe` ghép trạng thái, Events còn lưu và các lý do khởi động lại; hữu ích để phân biệt probe failure, OOM và image pull.
- Kubernetes Events có thời gian lưu hữu hạn; nếu ứng dụng tạo Pod rồi xóa nhanh, cần **audit logs, tập trung logs và metrics theo UID** để tái dựng lịch sử.
- Không đưa secrets/token từ output cấu hình hoặc logs vào ticket. Khi chia sẻ bằng chứng, ưu tiên Pod UID, namespace, loại lỗi, thời điểm và trường trạng thái cần thiết.

### 6.3. Tra controller và rollout

Nếu Pod có owner `ReplicaSet`, xem ReplicaSet và Deployment chủ của nó:

```bash
kubectl -n <NAMESPACE> get rs -o wide
kubectl -n <NAMESPACE> describe rs <REPLICASET>
kubectl -n <NAMESPACE> get deployments -o wide
kubectl -n <NAMESPACE> rollout history deployment/<DEPLOYMENT>
kubectl -n <NAMESPACE> describe deployment <DEPLOYMENT>
```

`<REPLICASET>` và `<DEPLOYMENT>` lấy từ ownerReferences và nguồn quản lý được xác nhận. Nếu owner là Job/StatefulSet, đọc đúng controller tương ứng; không gán mọi Pod cho Deployment.

## 7. Lab: tạo container restart trong cùng Pod

Bài lab chủ động khiến **liveness probe** thất bại trên một Pod thử nghiệm, rồi quan sát kubelet tạo container instance mới với **Pod UID giữ nguyên**.

### 7.1. Chuẩn bị cluster và namespace

Sử dụng kubeconfig của cluster lab có quyền tạo namespace và Deployment, đủ tài nguyên để pull image BusyBox. Ví dụ giả định context `kind-lab-k8s`; thay bằng **context cluster thử nghiệm thực tế**, kiểm tra endpoint và namespace trước mọi thao tác:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s create namespace pod-restart-lab
```

Nếu namespace `pod-restart-lab` đã tồn tại, xác định người sở hữu và các resource bên trong trước khi dùng lại. Không tự ghi đè một namespace đang phục vụ công việc khác.

### 7.2. Tạo Deployment có health marker chủ động điều khiển

Lưu tệp `restart-lab.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lifecycle-demo
  namespace: pod-restart-lab
  labels:
    app: lifecycle-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: lifecycle-demo
  template:
    metadata:
      labels:
        app: lifecycle-demo
    spec:
      terminationGracePeriodSeconds: 10
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              touch /tmp/healthy
              echo "worker started"
              while true; do
                echo "heartbeat"
                sleep 5
              done
          resources:
            requests:
              cpu: "20m"
              memory: "16Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -f /tmp/healthy"]
            periodSeconds: 3
            failureThreshold: 1
          livenessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -f /tmp/healthy"]
            initialDelaySeconds: 5
            periodSeconds: 5
            failureThreshold: 3
```

Tệp chỉ tạo Deployment trong namespace đã khai báo; không có Service vì mục tiêu chính là **theo dõi Pod/container**, không phải định tuyến HTTP.

Ý nghĩa thử nghiệm:

- Mỗi **container instance** khi mới khởi động đều tạo file `/tmp/healthy` trong writable filesystem của nó.
- Khi file còn tồn tại, readiness và liveness probe trả thành công.
- Khi xóa file từ trong container, readiness sẽ thất bại, rồi liveness tiếp tục thất bại. Sau ngưỡng thất bại, kubelet chấm dứt container và tạo instance mới theo `restartPolicy: Always` của Pod.
- Instance mới tạo lại `/tmp/healthy`; Pod có thể trở về Ready. Đây là cách tái hiện *container restart* mà không thay đổi Deployment spec.

Áp dụng trên cluster lab:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f restart-lab.yaml
kubectl --context=kind-lab-k8s apply -f restart-lab.yaml
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  rollout status deployment/lifecycle-demo --timeout=180s
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get deployment,replicaset,pods -l app=lifecycle-demo
```

Lệnh `--dry-run=server` chỉ kiểm tra bằng API server và admission mà không lưu object, không bảo đảm container image tải được hoặc Pod cuối cùng khỏe mạnh. Nếu namespace chưa tạo, lệnh có thể thất bại vì resource namespaced chưa có đích.

### 7.3. Ghi snapshot trước khi làm hỏng health marker

Lấy tên Pod thực tế:

```bash
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get pods -l app=lifecycle-demo -o wide
```

Trong các lệnh tiếp theo, thay `POD_NAME` bằng **tên đầy đủ** vừa thấy. Ghi vào ghi chú học tập **UID, containerID và restartCount** để so sánh:

```bash
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get pod POD_NAME \
  -o jsonpath='{.metadata.uid}{"\n"}{.status.containerStatuses[0].containerID}{"\n"}{.status.containerStatuses[0].restartCount}{"\n"}'
kubectl --context=kind-lab-k8s -n pod-restart-lab describe pod POD_NAME
```

Thường sau khi khởi động thành công, `restartCount` là 0. Nếu đã khác 0 vì lỗi image/probe trước đó, vẫn có thể thử lab nhưng cần ghi **giá trị trước thao tác** thay vì giả định ban đầu là 0.

### 7.4. Gây liveness failure có kiểm soát

Chỉ trong namespace lab, xóa file dùng để thử probe:

```bash
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  exec pod/POD_NAME -c worker -- rm -f /tmp/healthy
```

Trong terminal khác, có thể theo dõi:

```bash
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get pod POD_NAME --watch
```

Dừng chế độ watch bằng Ctrl+C sau khi đã quan sát đủ. Đợi vài chu kỳ probe theo cấu hình, rồi đọc:

```bash
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get pod POD_NAME \
  -o jsonpath='{.metadata.uid}{"\n"}{.status.containerStatuses[0].containerID}{"\n"}{.status.containerStatuses[0].restartCount}{"\n"}{.status.containerStatuses[0].lastState.terminated.reason}{"\n"}'
kubectl --context=kind-lab-k8s -n pod-restart-lab describe pod POD_NAME
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  logs pod/POD_NAME -c worker --previous --tail=30
```

Kỳ vọng sau khi kubelet hoàn tất một lần restart:

1. `metadata.uid` **không đổi** so với bước 7.3.
2. `containerID` **đổi** vì kubelet tạo một container instance khác.
3. `restartCount` **tăng** so với số đã ghi (thường từ 0 lên 1).
4. Events có thể cho thấy readiness/liveness failure và hành động `Killing`; `lastState` phản ánh container instance trước. Nội dung `reason` cụ thể có thể là `Error` hoặc giá trị khác tùy runtime/tín hiệu.
5. Sau khi restart và tạo lại marker, Pod có thể trở về `Ready=True`; sự phục hồi này không có nghĩa liveness probe trước đó chưa từng thất bại.

**Phân biệt readiness với liveness:** Việc xóa marker làm cả hai probe thất bại. Readiness có thể khiến Pod `NotReady` **trước khi** liveness đạt ngưỡng. Chỉ khi liveness thất bại đủ ngưỡng mới có hành vi kết thúc/restart của kubelet. Trong thực tế, không cấu hình liveness chỉ để “sửa” lỗi dependency thoáng qua.

## 8. Lab: xóa Pod để ReplicaSet tạo Pod mới

Sau khi hoàn thành bước 7, vẫn giữ Deployment `lifecycle-demo` có `replicas: 1`. Đây là thí nghiệm khác: **xóa chính Pod object**, để ReplicaSet khôi phục số replica mong muốn.

### 8.1. Ghi nhận Pod UID trước khi xóa

```bash
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get pods -l app=lifecycle-demo -o wide
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get pod POD_NAME -o jsonpath='{.metadata.uid}{"\n"}'
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get pod POD_NAME -o jsonpath='{.metadata.ownerReferences[0].kind}{" "}{.metadata.ownerReferences[0].name}{"\n"}'
```

Owner trực tiếp thường là ReplicaSet. ReplicaSet đó có owner là Deployment `lifecycle-demo`. Nếu Pod không có owner hoặc owner không như dự kiến, **dừng thí nghiệm xóa và xác minh workload**.

### 8.2. Xóa đúng Pod của lab

```bash
kubectl --context=kind-lab-k8s -n pod-restart-lab delete pod POD_NAME
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  rollout status deployment/lifecycle-demo --timeout=180s
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get pods -l app=lifecycle-demo -o wide
```

Sau khi controller và kubelet xử lý:

- Pod `POD_NAME` cũ có thể xuất hiện tạm thời ở trạng thái `Terminating` trước khi bị xóa.
- Một Pod thay thế thường có **tên khác và chắc chắn có UID khác**.
- Container mới thường có `restartCount: 0` nếu chưa gặp lỗi; **restartCount không được mang sang từ Pod trước**.
- Deployment vẫn khai báo một replica; **không cần thay đổi Pod template** để ReplicaSet tạo Pod mới.
- Đôi khi có một khoảng thời gian Pod chưa Ready; không suy đoán tính sẵn sàng dịch vụ chỉ từ lệnh `delete` trả thành công.

Ghi UID mới và so với UID cũ:

```bash
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get pods -l app=lifecycle-demo \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,RESTARTS:.status.containerStatuses[0].restartCount'
```

Đây là bằng chứng **Pod replacement**, dù người dùng có thể mô tả nôm na là “restart Pod”. Đối với một Pod trần không có controller, cùng lệnh xóa sẽ **không** có ReplicaSet tự tạo Pod mới.

### 8.3. Phân biệt thêm với `kubectl rollout restart`

Lệnh dưới đây chủ động thay Pod template của **Deployment lab** để khởi động rolling update:

```bash
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  rollout restart deployment/lifecycle-demo
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  rollout status deployment/lifecycle-demo --timeout=180s
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  get deployments,replicasets,pods -l app=lifecycle-demo
kubectl --context=kind-lab-k8s -n pod-restart-lab \
  rollout history deployment/lifecycle-demo
```

Kỳ vọng có một **Deployment template revision/ReplicaSet mới** và Pod với UID mới, khác với bước xóa Pod đơn thuần (ReplicaSet cũ tiếp tục tạo replacement). `rollout restart` không dùng kubelet để restart container trong **cùng** Pod UID.

Cả hai trường hợp có thể cùng khiến ứng dụng khởi động lại, nhưng thông tin cần theo dõi khác nhau: **container restart count** cho sự cố tiến trình; **Deployment revision, ReplicaSet và Pod UID** cho thay thế/rollout.

### 8.4. Dọn dẹp

Khi đã xác nhận context và namespace thuộc bài lab, không có tài nguyên người khác cần giữ:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get namespace pod-restart-lab
kubectl --context=kind-lab-k8s delete namespace pod-restart-lab
```

Xóa namespace sẽ yêu cầu xóa **toàn bộ** tài nguyên namespaced bên trong, không chỉ Deployment thử nghiệm. Nếu namespace đã được dùng cho mục đích khác, hãy xóa đúng đối tượng demo đã được xác nhận thay vì xóa namespace.

## 9. Chẩn đoán các tình huống thường gặp

| Hiện tượng | Phân loại ban đầu | Cần thu thập | Hướng xử lý |
| --- | --- | --- | --- |
| Pod UID giữ nguyên, `restartCount` tăng | Container restart | `state`, `lastState`, `logs --previous`, Events, node health | Sửa command/probe/resource limit hoặc lỗi ứng dụng |
| Pod UID đổi nhưng Deployment spec không đổi | Pod replacement | `deletionTimestamp`, ownerRefs, ReplicaSet events, node events | Tìm xóa Pod, eviction, node failure hoặc controller reconciliation |
| Nhiều Pod UID đổi sau `rollout restart` | Rolling update | Deployment generation/revision, các ReplicaSet, thời điểm annotations | Xác minh rollout được yêu cầu, maxSurge/maxUnavailable, readiness |
| Pod bị đánh dấu `Evicted` | Pod failure/eviction | `status.reason`, kubelet/node conditions, Events | Xử lý áp lực tài nguyên, requests/limits và chính sách workload |
| `CrashLoopBackOff` lặp lại cùng Pod | Restart có backoff | Lần kết thúc trước, log trước, probe, OOM | Khắc phục nguyên nhân khiến tiến trình dừng; tránh retry tay liên tục |
| `ImagePullBackOff` | Chưa tạo được container | Pod events, image/registry, pull secret | Sửa image, quyền pull, kết nối registry; có thể chưa phát sinh restart |
| Pod `Running` nhưng `Ready=False`, không tăng restart | Lỗi readiness/điều kiện Pod | Container readiness, probe, Service EndpointSlice | Sửa điều kiện sẵn sàng; không vội xóa Pod |
| Job có nhiều Pod `Failed` khác UID | Job retry/replacement | Job `backoffLimit`, `podFailurePolicy` nếu có, Pod events | Đọc retry policy và nguyên nhân kết thúc từng lần chạy |
| StatefulSet `db-0` “quay lại” nhưng data khác | Pod replacement cùng tên | Pod UID, PVC/PV, mounts, storage events | Xác minh volume identity/persistence và quá trình attach |
| Pod đang `Terminating` quá lâu | Termination kéo dài | Finalizers, preStop, grace period, node/kubelet trạng thái | Tìm hook/finalizer/volume issue; không cưỡng xóa vô điều kiện |
| Không còn log Pod trước khi thay thế | Giới hạn log Kubernetes | Log tập trung, audit events, metrics UID-based | Bổ sung lịch sử ngoài Pod để điều tra và truy vết |

### 9.1. Chẩn đoán OOMKilled khác eviction do áp lực node

**OOMKilled của container:** Một instance của container bị kết thúc vì vấn đề bộ nhớ; với `restartPolicy: Always`, kubelet thường tạo instance mới **trong cùng Pod**. Kiểm tra `lastState.terminated.reason=OOMKilled`, limits và usage metrics nếu có.

**Eviction ở cấp Pod:** Kubelet có thể loại **toàn bộ Pod** khi node chịu áp lực tài nguyên. Pod cũ có thể kết thúc với `status.reason=Evicted`; controller sau đó tạo một Pod mới nếu trạng thái mong muốn còn yêu cầu nó. Không chỉ nhìn exit code `137` để kết luận là OOM: SIGKILL có thể đến từ nhiều hoàn cảnh. Cần phân biệt lý do trong Pod/container status cùng node events.

### 9.2. Phân tích từ thời điểm bắt đầu sự cố

Một cách điều tra có thứ tự:

1. Ghi lại **cluster, namespace, workload, thời gian** và cách nhận biết Pod.
2. Lấy **Pod UID** hiện tại; tìm UID trước từ inventory/metrics/logs nếu có.
3. Nếu UID **không đổi**, kiểm tra restart count, lastState, probe, OOM, container logs và kubelet.
4. Nếu UID **đổi**, đọc controller/ReplicaSet revision và event xóa/thay thế; kiểm tra có rollout, scaling, eviction, node drain hoặc Job retry không.
5. Đối chiếu **readiness và availability**: Service có endpoint sẵn sàng không, còn đủ replica không, Pod có được scheduled không?
6. Tìm **nguồn sự thật** để sửa: Deployment/StatefulSet/Job manifest, resource limits, probes, scheduling constraints, HPA hoặc GitOps; tránh sửa thủ công Pod được controller quản lý.
7. Xác minh thay đổi bằng rollout/health metrics; giữ lịch sử incident để phân tích lặp lại.

## 10. Liên hệ với scheduling, RBAC, storage và autoscaling

Phân biệt hai loại vòng đời còn giúp tránh nhiều kết luận sai trong vận hành:

| Khía cạnh | Container restart cùng Pod | Pod replacement |
| --- | --- | --- |
| Scheduler | Thường **không phải** chọn lại node | Pod mới phải được scheduler gán node |
| Node và IP | Thường vẫn trên node cũ; Pod IP thường giữ | Có thể node mới, IP Pod mới |
| `emptyDir` | Tiếp tục thuộc vòng đời Pod, thường giữ dữ liệu | Volume `emptyDir` mới; dữ liệu cũ mất cùng Pod |
| PVC | Mount của Pod tiếp tục tồn tại | Pod mới cần mount/attach theo CSI và access mode, có thể tốn thời gian |
| Service endpoints | Pod có thể mất Ready tạm thời rồi hồi phục | Endpoint của Pod cũ được thay bởi endpoint Pod mới theo readiness |
| Deployment controller | Có thể không thay gì vì ReplicaSet vẫn đủ Pod | Chủ động tạo/điều phối Pod để đạt số replica hoặc template mong muốn |
| HPA | Restart không tự biến thành “scale” | Scaling có thể tạo/xóa Pod UID theo desired replicas |
| RBAC | Kubelet/runtime thực thi vòng đời container theo cơ chế node | User cần quyền để trực tiếp delete Pod; controller hoạt động bằng quyền được cấp |
| Giám sát | `increase(kube_pod_container_status_restarts_total[...])` hoặc counter tương đương trong phạm vi series | Pod creation/deletion events, inventory UID, ReplicaSet/Deployment revision, availability |

Ví dụ truy vấn Prometheus trong bảng chỉ mang tính minh họa: tên metrics và cách gắn label phụ thuộc kube-state-metrics/monitoring stack, và **series mới** có thể xuất hiện khi Pod UID đổi. Khi cộng restart qua workload, phải tính cả series cũ và mới trong khoảng thời gian cần điều tra; đừng dùng restart count của Pod hiện tại làm tổng số lần ứng dụng khởi động lại trong tuần.

### 10.1. Trạng thái mong muốn giải thích việc “tự mọc lại”

Với Deployment, cấu hình `spec.replicas: 1` là **yêu cầu duy trì một Pod phù hợp**, không phải yêu cầu giữ một Pod UID vĩnh viễn. ReplicaSet có thể tạo Pod mới khi một Pod cũ không còn được tính vào số replica mong muốn. Điều đó là reconcile đúng thiết kế.

Khi Pod bị xóa thủ công để “chữa” lỗi, controller có thể khôi phục workload nhưng **nguyên nhân gốc vẫn còn** trong image, config, resource limits, storage hoặc môi trường node. Vì vậy xóa Pod chỉ nên là thao tác được cân nhắc có phạm vi, không phải mặc định cho mọi cảnh báo restart.

### 10.2. Không quy mọi Pod churn cho Deployment rollout

Pod có thể bị thay thế dù `metadata.generation` của Deployment không đổi: ví dụ xóa Pod, eviction, node failure. Ngược lại, `spec.replicas` thay đổi có thể tăng generation nhưng không nhất thiết tạo ReplicaSet mới với Pod template mới. Theo dõi **generation/revision, owner references và tập Pod UID** cùng nhau để biết lý do.

Đối với StatefulSet, cần đặc biệt lưu UID: tên như `db-0` có thể được tạo lại trong quá trình thay Pod trong khi volume claim giữ nguyên theo thiết kế StatefulSet. Việc tên giữ nguyên **không** đồng nghĩa container đã restart tại chỗ.

## 11. Bài tập áp dụng

### Bài 1 — Phân loại theo dấu vết

Cho các quan sát giả định:

| Mốc | Pod UID | Container ID | `restartCount` | Tình huống |
| --- | --- | --- | ---: | --- |
| A | `U1` | `C1` | 0 | Ứng dụng chạy ổn |
| B | `U1` | `C2` | 1 | Liveness probe vừa thất bại |
| C | `U2` | `C3` | 0 | Pod cũ đã bị xóa, ReplicaSet tạo mới |
| D | `U3` | `C4` | 0 | Sau `rollout restart` một ReplicaSet mới xuất hiện |

Hãy giải thích từng chuyển tiếp A→B, B→C và C→D. Với mỗi bước, trường nào đủ mạnh để xác nhận container restart hoặc Pod replacement? Trường nào cần đối chiếu với controller để biết *lý do*?

### Bài 2 — Không có restartCount nhưng ứng dụng đã “restart” nhiều lần

Một dashboard chỉ đọc `kubectl get pods` thấy Pod hiện tại có `RESTARTS=0`, nhưng người dùng phản ánh kết nối bị gián đoạn ba lần trong giờ. Hãy nêu ít nhất bốn giả thuyết khác nhau và các bằng chứng cần lấy: rollout, scale, eviction, readiness, node/networking, container restart của Pod cũ hoặc sự cố bên ngoài cluster.

### Bài 3 — Job khác Deployment

Một Job với `restartPolicy: Never` thất bại ba lần, tạo ba Pod UID khác nhau. Có cần thấy `restartCount=3` trên bất kỳ Pod nào không? Vì sao? Nếu đổi Job sang `OnFailure`, hành vi container restart bên trong Pod có thể khác thế nào?

### Bài 4 — Storage và recovery

Một ứng dụng ghi file vào `/tmp` trong writable layer rồi gặp liveness restart; sau đó Deployment Pod bị xóa và thay thế. So sánh kết quả nếu file chuyển sang `emptyDir` và PVC. Nêu trường hợp cần lưu dữ liệu ra ngoài Pod và cách xác minh volume mount.

### Bài 5 — Thiết kế cảnh báo

Đề xuất hai nhóm cảnh báo riêng:

- **Container instability:** container restart tăng nhanh, `CrashLoopBackOff`, OOM hoặc probe errors.
- **Pod churn / availability:** số UID Pod mới thay đổi bất thường, nhiều eviction, rollback/rollout ngoài lịch, Deployment không đủ Ready/Available.

Hãy chỉ rõ nhãn nhận dạng cần giữ và vì sao hai nhóm không thể được thay thế bằng một ngưỡng `RESTARTS`.

## 12. Kết luận vận hành

- **Container restart** thay container instance trong **cùng Pod UID**, thường quan sát bằng thay `containerID` và tăng `restartCount`.
- **Pod replacement** tạo **Pod UID mới**, có thể do ReplicaSet reconcile, rolling update, eviction, Job retry hoặc nguyên nhân khác. Tên Pod có thể khác hoặc giống trong một số controller.
- **`CrashLoopBackOff` là trạng thái chờ/backoff**, không phải Pod phase hoặc lý do gốc. Cần xem lastState, logs trước và events.
- **Readiness failure không tự restart container.** Liveness/startup failure có thể dẫn đến restart; kiểm tra conditions và Service endpoints để đánh giá tác động traffic.
- **`kubectl rollout restart` kích hoạt rollout của Pod template**, khác với kubelet restart container tại chỗ.
- **Không chẩn đoán bằng một dấu hiệu duy nhất.** Ghi cluster, namespace, UID, container ID, thời điểm, owner/controller, node, logs và trạng thái mong muốn để xác định đúng cơ chế.

### Tài liệu tham khảo

- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Kubernetes — Workload Management / Pods](https://kubernetes.io/docs/concepts/workloads/pods/)
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — ReplicaSet](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/)
- [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/)
- [kubectl rollout restart](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/kubectl_rollout_restart/)
- [kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/)
