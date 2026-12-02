# Kiểm tra Pod, rollout, scheduler và dịch vụ trong môi trường Kubernetes

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mối quan hệ giữa **Pod, container, ReplicaSet, Deployment, StatefulSet, DaemonSet, scheduler, node, Service, EndpointSlice và Ingress/Gateway** trong đường phục vụ một yêu cầu của người dùng.
- Phân biệt **trạng thái mong muốn (desired state)**, **trạng thái quan sát (observed state)**, điều kiện `Ready`, `Available`, tiến độ rollout và **khả năng phục vụ giao dịch thực tế**.
- Đọc và diễn giải các trạng thái `Pending`, `ContainerCreating`, `ImagePullBackOff`, `CrashLoopBackOff`, `OOMKilled`, `Terminating`, `NotReady` và các điều kiện Deployment mà không mặc định nguyên nhân.
- Kiểm tra rollout bị kẹt, giảm số replica sẵn sàng, thay đổi cấu hình/selector, lỗi scheduling, giới hạn tài nguyên, quota, node affinity/taint và topology spread.
- Kiểm tra chuỗi **Service → EndpointSlice → Pod → cổng ứng dụng → Ingress/Gateway/load balancer**, phân biệt lỗi Kubernetes metadata với lỗi mạng hoặc ứng dụng.
- Thực hiện các bước điều tra **chủ yếu chỉ đọc** bằng `kubectl` và dashboard, ghi nhận bằng chứng để chọn một giả thuyết có thể kiểm chứng.
- Nhận biết các thao tác có rủi ro như rollback, scale, restart, delete, drain, force-delete Pod hoặc đổi Service selector; chỉ đề xuất khi có quyền, guardrail và phương án kiểm tra dữ liệu.
- Phân cấp tác động, điều phối **Incident Command**, chuyển cấp chuyên gia, giảm thiểu và xác nhận khôi phục bằng SLI, hành trình người dùng, trạng thái dữ liệu và backlog.
- Xây dựng runbook, bài diễn tập và postmortem **không đổ lỗi**, nhằm làm cho phản ứng đối với sự cố Kubernetes ngày càng nhanh và an toàn hơn.

Bài thuộc chương **Sự cố nền tảng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Mục tiêu chung của module là xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục** đến **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Kubernetes là một hệ thống điều phối nhiều tầng; việc thấy một Pod chuyển xanh không đồng nghĩa toàn bộ dịch vụ đã khôi phục.

> **Nguyên tắc:** `Pod Running` chỉ cho biết một khía cạnh vòng đời Pod; `Deployment Available` là điều kiện của controller; `Service` có địa chỉ không bảo đảm có endpoint dùng được; `kubectl rollout status` thành công không chứng minh giao dịch khách hàng đúng. Luôn **đối chiếu trạng thái điều phối với SLI và đường request end-to-end** trước khi tuyên bố incident đã giảm thiểu hoặc khôi phục.

## 1. Bản đồ các thành phần cần kiểm tra

Một yêu cầu tới dịch vụ triển khai trong Kubernetes thường liên quan đồng thời **data plane** và **control plane**.

~~~mermaid
flowchart LR
    U["Client / synthetic test"] --> D["DNS"]
    D --> L["External LB / Ingress / Gateway"]
    L --> S["Kubernetes Service"]
    S --> E["EndpointSlice / backend discovery"]
    E --> P1["Pod trên Node A"]
    E --> P2["Pod trên Node B"]
    P1 --> DB["Database / Queue / Storage"]
    P2 --> DB
    DEP["Deployment / ReplicaSet"] -. "Khai báo và duy trì Pod" .-> P1
    DEP -. "Khai báo và duy trì Pod" .-> P2
    SCH["Scheduler"] -. "Chọn node" .-> P1
    SCH -. "Chọn node" .-> P2
    CP["API server + controllers"] -. "Quản lý trạng thái mong muốn" .-> DEP
~~~

### 1.1. Vai trò của từng thành phần

| Thành phần | Chức năng | Dấu hiệu khi gặp vấn đề |
| --- | --- | --- |
| **Pod** | Đơn vị triển khai chứa một hoặc nhiều container chia sẻ network và một số tài nguyên | `Pending`, container không chạy, readiness không đạt, restart |
| **Container/runtime** | Thực thi process ứng dụng | Crash, OOM, lỗi image, cấu hình, probe |
| **Deployment** | Quản lý rollout và replica của workload thường có thể thay thế | `Ready` thiếu, `Updated` tăng chậm, `Progressing=False` |
| **ReplicaSet** | Duy trì số Pod theo một template; Deployment thường quản lý nhiều ReplicaSet khi rollout | ReplicaSet mới không tạo đủ Pod, ReplicaSet cũ còn Pod |
| **StatefulSet** | Quản lý Pod có identity ổn định và thường gắn dữ liệu | Pod thứ tự, PVC, identity, replication và writer/quorum |
| **DaemonSet** | Duy trì Pod trên những node phù hợp | Node thiếu agent network/logging/monitoring |
| **Scheduler** | Chọn node phù hợp cho Pod chưa được gán | `FailedScheduling`, thiếu resource, taint, affinity, topology |
| **Node/kubelet** | Chạy container, báo trạng thái Pod/node | `NotReady`, runtime/CNI/CSI lỗi, node pressure |
| **Service** | Điểm truy cập/abstraction và lựa chọn backend theo cấu hình | Selector/port sai, thiếu endpoints, traffic đi sai target |
| **EndpointSlice** | Đại diện nhóm địa chỉ endpoint, cổng và điều kiện backend | Không có endpoint đủ điều kiện, endpoint stale/chưa ready |
| **Ingress/Gateway** | Chính sách/điểm vào lưu lượng và route HTTP/TLS tương ứng | DNS/LB/TLS/host/path/port/backend route sai |
| **CNI/CSI** | Tầng mạng Pod và tích hợp storage | Không tạo sandbox network, không attach/mount volume |
| **HPA/node autoscaler** | Đề xuất thêm/bớt Pod hoặc capacity node theo tín hiệu/cấu hình | Scale không tăng, quota/capacity/metrics không đủ |

### 1.2. Ba trạng thái phải nhìn riêng

1. **Desired:** cấu hình mong muốn, ví dụ Deployment cần tám replica.
2. **Observed:** controller/node đã tạo và báo gì, ví dụ chỉ có năm Pod Ready.
3. **Service outcome:** request/giao dịch từ người dùng có thành công, dữ liệu có đúng và latency có đạt SLO?

Một Deployment đủ tám Pod vẫn có thể lỗi giao dịch vì database, Service selector, TLS hoặc LB. Ngược lại, Kubernetes API server có thể tạm mất liên lạc nhưng những Pod hiện hữu **vẫn phục vụ request**; đó là một sự cố quản trị cần đánh giá rủi ro, không tự động chứng minh outage người dùng.

## 2. Phân cấp tác động và chọn phạm vi điều tra

Trước khi chạy hàng chục lệnh `kubectl`, hãy xác định **ảnh hưởng dịch vụ**.

### 2.1. Câu hỏi trong phút đầu

- Đây là cluster **production, staging hay môi trường thử nghiệm**? Namespace và service ID nào?
- Hành trình người dùng nào lỗi: truy cập, thanh toán, ghi dữ liệu hay xử lý queue?
- SLI thành công/latency và synthetic theo region/zone thay đổi thế nào?
- Đang mất hoàn toàn khả năng phục vụ hay chỉ giảm redundancy/capacity?
- Có nguy cơ **dữ liệu mất, trùng, sai hoặc chưa được commit**?
- Tác động bắt đầu gần deployment, cấu hình Ingress, node upgrade, storage change hoặc thay đổi policy nào?
- Đã có **người ACK và owner** cho incident, có cần IC theo severity policy không?
- Monitoring, Kubernetes API và kênh paging có cùng failure domain không?

Một Pod `CrashLoopBackOff` trong staging không đồng nghĩa Sev1. Một Deployment `Available=True` nhưng mọi giao dịch thanh toán bị từ chối có thể là Sev1 theo chính sách, dù các Pod vẫn xanh.

### 2.2. Bản đồ tác động

| Quan sát | Câu hỏi cần xác nhận | Hướng xử lý |
| --- | --- | --- |
| Một replica lỗi, user SLI bình thường | Có còn headroom, Pod có giữ trạng thái duy nhất không? | Triage mức phù hợp, giám sát redundancy |
| Tất cả Pod ứng dụng không Ready | Backend có endpoint khỏe không, có mất toàn bộ luồng người dùng? | Page service/platform owner; cân nhắc incident |
| Rollout kẹt nhưng replica cũ vẫn phục vụ | Có nguy cơ mất khả năng scale hoặc triển khai tiếp không? | Đóng băng thay đổi mới, phân tích rollout |
| Scheduler không đặt Pod mới | Pod hiện hữu chịu được tải bao lâu, vì sao thiếu capacity? | Platform/on-call và capacity review |
| Service không có endpoint Ready | Selector, Pod readiness, port hoặc controller nào sai? | Kiểm tra Service/EndpointSlice/Pod đồng thời |
| Ingress trả 503 nhưng nội bộ thành công | Lỗi LB/Ingress/path/TLS hay route? | Network/Gateway SME |
| StatefulSet/PVC không hoạt động | Quorum/writer, volume topology, RPO và dữ liệu ra sao? | Data/Storage SME, tránh force-delete |
| Kubernetes API lỗi nhưng traffic còn chạy | Rollout/scale/repair có bị chặn, capacity đang còn bao nhiêu? | Control-plane incident/risk assessment |

### 2.3. Ba loại escalation khác nhau

- **No-ACK escalation:** primary không xác nhận nhận cảnh báo → backup/tuyến cuối theo timer.
- **Functional escalation:** responder đã có mặt nhưng cần chuyên gia scheduler, CNI, CSI, database, gateway hoặc quyền hợp lệ.
- **Authority/management escalation:** phải quyết định chi phí tăng capacity, phạm vi ảnh hưởng, rủi ro dữ liệu hoặc chấp nhận chế độ suy giảm.

**Incident Commander (IC)** điều phối khi đủ tiêu chí; IC không mặc nhiên có quyền phê duyệt mọi thay đổi production hoặc chấp nhận mất dữ liệu.

## 3. Kiểm tra cluster, context, namespace và quyền trước khi triage

Một trong những lỗi điều tra đắt giá là **xem đúng triệu chứng ở sai cluster hoặc sai namespace**.

### 3.1. Nhận diện mục tiêu

~~~bash
# Lệnh chỉ đọc: xác định cluster/context đang hoạt động.
kubectl config current-context

# Khi có quyền: liệt kê namespace để tránh sai đích.
kubectl get namespaces

# Xem Deployment/Pod trong namespace được xác minh.
kubectl get deployments -n <namespace> -o wide
kubectl get pods -n <namespace> -o wide
~~~

Các dấu `<...>` là placeholder để điền tên thực; không copy nguyên dạng vào shell. Nếu công cụ dùng multiple kubeconfig hoặc context phụ, cần đối chiếu **tên cluster, environment và kênh incident**. Không thay context hoặc chạy lệnh có quyền sửa khi chưa chắc mục tiêu.

### 3.2. Những trường định danh cần ghi

| Trường | Tại sao cần |
| --- | --- |
| **Cluster/context** | Tránh điều tra hoặc thay đổi cluster khác |
| **Namespace** | Tài nguyên Service/Pod/Deployment thường được định danh theo namespace |
| **Workload name** | Biết controller sở hữu Pod nào |
| **Pod UID** | Phân biệt Pod cũ và Pod mới có tên tương tự |
| **Image digest/tag** | Phân biệt phiên bản thực tế và tag có thể bị thay đổi |
| **Node và zone** | Tìm pattern theo failure domain |
| **Labels/selectors** | Gắn Pod với Deployment và Service đúng |
| **Timestamp + timezone** | So sánh rollout, page, node event và SLI |
| **Incident/alert ID** | Kết nối dữ kiện vào timeline chung |

### 3.3. Quyền và bảo mật khi đọc

Lệnh `describe`, `logs` và `get -o yaml` có thể làm lộ hostname, image, environment, annotations hoặc dữ liệu nhạy cảm tùy cấu hình. Không dán nội dung secret, bearer token, password, session ID hoặc PII vào chat/ticket không được phép.

Không sử dụng `kubectl exec` vào container production như một phép thử mặc định. Nếu cần điểm đo bên trong Pod, áp dụng quyền và runbook được phê duyệt; không biến việc “debug” thành truy cập tùy ý vào dữ liệu khách hàng.

## 4. Hiểu vòng đời Pod trước khi đọc lỗi

### 4.1. Pod phase khác cột STATUS của `kubectl get pods`

**Pod phase** là giá trị tổng quan như `Pending`, `Running`, `Succeeded`, `Failed` hoặc `Unknown`. Cột **STATUS** mà `kubectl get pods` hiển thị thường có thể phản ánh trạng thái container hoặc lý do đang chờ, ví dụ `CrashLoopBackOff` hoặc `ImagePullBackOff`; các nhãn này **không nhất thiết là Pod phase**.

| Quan sát | Có thể nói chắc | Không thể kết luận ngay |
| --- | --- | --- |
| **Pending** | Pod chưa ở trạng thái sẵn sàng chạy đầy đủ theo vòng đời | Scheduler là thành phần duy nhất gây lỗi |
| **Running** | Pod đã được gán node và các container đã được tạo, một số đang chạy hoặc khởi động lại | Ứng dụng đang phục vụ đúng nghiệp vụ |
| **Succeeded** | Tất cả container đã kết thúc thành công, không restart | Với Deployment lâu dài, đây là trạng thái cần giữ |
| **Failed** | Pod kết thúc thất bại theo trạng thái vòng đời | Root cause đã biết |
| **Unknown** | Control plane không lấy được trạng thái Pod đáng tin | Node chắc chắn đã ngừng chạy |
| **CrashLoopBackOff** | Một container crash và runtime đang tăng thời gian chờ restart | Bug code là nguyên nhân duy nhất |
| **ImagePullBackOff** | Không tải được image sau nhiều lần thử | Pod đang chạy có bug |
| **ContainerCreating** | Container/sandbox đang trong quá trình chuẩn bị | Chỉ là việc kéo image chậm |
| **Terminating** | Tài nguyên đang trong quá trình xóa/chờ kết thúc | Việc xóa đã an toàn hoặc Pod thật đã ngừng |

### 4.2. Pod conditions cần đọc cùng

Pod có thể báo các điều kiện:

- **PodScheduled:** scheduler đã tìm được node hay chưa.
- **Initialized:** khâu init của Pod đáp ứng điều kiện tương ứng hay chưa.
- **ContainersReady:** các container liên quan có đạt readiness không.
- **Ready:** Pod có được coi sẵn sàng phục vụ theo các điều kiện của Kubernetes không.
- **DisruptionTarget** hoặc các condition khác tùy phiên bản/feature.

Một Pod `Running` với `Ready=False` thường **không nên nhận traffic qua Service theo cách thông thường**; tuy nhiên cần kiểm tra EndpointSlice, các tùy chọn như `publishNotReadyAddresses` và loại route thực tế. Readiness là tín hiệu được cấu hình, không phải phép thử toàn bộ giao dịch khách hàng.

### 4.3. Owner references và controller

Đừng sửa một Pod do Deployment quản lý mà không hiểu **ReplicaSet sẽ tái tạo nó**. Muốn biết ai điều khiển:

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl get replicasets -n <namespace> -o wide
kubectl describe deployment <deployment-name> -n <namespace>
~~~

`Controlled By` trong `describe pod` giúp xác định ReplicaSet, StatefulSet, DaemonSet hoặc Job. Một Pod được tạo thủ công không có cùng cơ chế tự phục hồi như Pod do controller quản lý.

## 5. Cookbook Pod: quan sát trước khi thay đổi

### 5.1. Các lệnh kiểm tra cơ bản

~~~bash
# Tổng quan readiness, restart, tuổi và vị trí.
kubectl get pods -n <namespace> -o wide

# Xem labels và phân biệt cohort theo phiên bản/track.
kubectl get pods -n <namespace> --show-labels

# Pod được gắn tới một node cụ thể.
kubectl get pods -n <namespace> \
  --field-selector spec.nodeName=<node-name> -o wide

# Điều kiện, owner, container state, volumes và events.
kubectl describe pod <pod-name> -n <namespace>

# Đọc status/metadata có cấu trúc khi thực sự cần.
kubectl get pod <pod-name> -n <namespace> -o yaml
~~~

Chỉ sử dụng `-o yaml` trong kênh phù hợp: cấu hình Pod có thể lộ thông tin triển khai. **Không đọc trực tiếp giá trị Secret** để triage thông thường. Nếu cần chứng minh config đã gắn đúng, so sánh ref/key/version theo quyền mà không công khai nội dung.

### 5.2. Logs hiện tại và container đã crash

~~~bash
# Logs gần đây của một container ứng dụng.
kubectl logs <pod-name> -n <namespace> \
  -c <container-name> --since=15m --timestamps

# Logs của lần chạy container trước, nếu runtime còn giữ.
kubectl logs <pod-name> -n <namespace> \
  -c <container-name> --previous --timestamps

# Xem events theo thời điểm trong namespace.
kubectl get events -n <namespace> \
  --sort-by=.metadata.creationTimestamp
~~~

Không có logs **không đồng nghĩa không có lỗi**: container có thể chết trước khi ghi, logs hết thời hạn lưu, logging pipeline lỗi hoặc request chưa từng tới ứng dụng. `--previous` chỉ có dữ liệu khi lần chạy trước còn được runtime lưu lại; không bảo đảm luôn có lịch sử.

### 5.3. Đọc restart count đúng

`RESTARTS=12` cho thấy container có số lần restart đã được Kubernetes quan sát; không đủ kết luận **12 sự cố độc lập**. Kiểm tra:

- Container nào restart, exit code và termination reason.
- Dấu thời gian restart, thời điểm rollout và thay đổi node.
- `OOMKilled`, probe failure, config/secret hoặc dependency startup.
- Có phải init container hay sidecar gặp lỗi?
- SLI người dùng bị tác động trong các lần restart thế nào?

### 5.4. Kiểm tra probe

| Loại probe | Mục đích chính | Rủi ro khi cấu hình sai |
| --- | --- | --- |
| **Startup** | Cho ứng dụng thời gian khởi động phù hợp trước khi liveness/readiness xử lý | Startup chậm bị restart sớm nếu thiếu thời gian |
| **Readiness** | Cho biết container có nên nhận traffic theo tiêu chí thiết kế | Tất cả endpoints bị rút khi dependency chung dao động |
| **Liveness** | Quyết định có cần restart container được coi là không khỏe | Restart storm, mất cache hoặc tác động startup |
| **Probe khác theo workload** | Có thể là kiểm tra sidecar/service mesh hoặc logic riêng | Không đại diện trực tiếp giao dịch nghiệp vụ |

**Không dùng liveness làm detector của mọi lỗi downstream**. Nếu DB tạm chậm khiến mọi liveness fail, Kubernetes có thể restart đồng loạt ứng dụng đang chờ hồi phục. Hãy đối chiếu thiết kế probe với khả năng tự phục hồi, readiness và tác động thực tế.

## 6. Các trạng thái Pod thường gặp: giả thuyết và phép kiểm tra

| Dấu hiệu | Giả thuyết ưu tiên | Bằng chứng nên xem | Điều tránh làm vội |
| --- | --- | --- | --- |
| **Pending / FailedScheduling** | CPU/memory request không đủ; taint; affinity; topology; PV | Pod events, scheduler messages, node allocatable | Tăng replicas hoặc restart Pod vô hạn |
| **Pending / PVC unbound** | StorageClass, binding mode, topology hoặc quota storage | PVC/PV, events, CSI/provider | Force bind hoặc xóa claim có dữ liệu |
| **ContainerCreating lâu** | CNI sandbox, image pull, CSI mount, secret | `describe pod`, node events, CSI/CNI logs theo quyền | Kết luận bug app trước khi container chạy |
| **ImagePullBackOff** | Image/tag không tồn tại, registry auth, DNS/network, rate limit | Events, image reference, registry health | Dùng credential cá nhân không được duyệt |
| **CrashLoopBackOff** | Startup config, app crash, OOM, dependency, probe | `logs --previous`, termination reason, config diff | Restart cả Deployment để “thử” |
| **OOMKilled** | Memory limit, leak, batch size, spike tải, sidecar | Container lastState, usage/limit, heap/metrics | Chỉ tăng limit mà không xét node capacity |
| **Running, Ready=False** | Readiness probe, dependency, port, ứng dụng chưa phục vụ | Conditions, probe errors, logs, health | Coi phase Running là đủ |
| **Ready=True nhưng 5xx** | Route, app logic, DB/data, LB, TLS, kiểm tra probe thiếu | Synthetic, traces, SLI, Service endpoints | Đóng incident theo Pod Ready |
| **Terminating lâu** | Finalizer, graceful shutdown, volume detach, node partition | Deletion timestamp, owner, finalizers/events | Force-delete stateful Pod chưa fencing |
| **Pod Unknown / Node NotReady** | Kubelet, host, network partition hoặc API connectivity | Node conditions, cloud, LB, app/data metrics | Khẳng định máy đã tắt |
| **Succeeded / Completed** | Job/batch đã kết thúc đúng quy trình | Owner Job/CronJob, exit code, business result | Coi Completed luôn là lỗi |
| **Evicted** | Áp lực tài nguyên node và chính sách eviction | Events, node pressure, requests/limits | Chỉ tăng replicas mà bỏ qua pressure |

### 6.1. Phép kiểm tra phân biệt đối với CrashLoopBackOff

Nếu app container crash:

1. Xác định container name, image, last termination code/reason.
2. Đọc `--previous` logs nếu có; đừng chỉ đọc logs của container vừa restart.
3. So sánh Pod cùng image ở node/zone khác.
4. Kiểm tra ConfigMap/Secret references, command/args, env và thay đổi gần đây.
5. Xem probe có chủ động restart container không.
6. Xem dependency kết nối, disk, memory và CPU pressure.
7. Chỉ kết luận lỗi logic khi dữ liệu loại trừ các nguyên nhân khác đủ mạnh.

### 6.2. Chứng minh lỗi scheduling không phải lỗi runtime

Một Pod chưa được gán node với event `FailedScheduling` và thông báo thiếu CPU **chưa có app process nào để restart**. Phải kiểm tra resource requests, node allocatable và điều kiện placement trước khi đổi image.

Ngược lại, Pod đã có node và đang `ImagePullBackOff` không nhất thiết do scheduler không chạy; scheduler có thể đã hoàn thành công việc, còn lỗi xảy ra ở đường image/runtime.

### 6.3. Pod Terminating lâu đặc biệt nguy hiểm cho dữ liệu

Nếu Pod stateful ở node mất liên lạc, Kubernetes có thể hiển thị Pod đang kết thúc trong khi process cũ **vẫn chạy**. Force-delete một tài nguyên API không phải bằng chứng máy cũ đã ngừng ghi. Hãy dùng runbook **fencing, quorum, access lease hoặc xác nhận host state** phù hợp trước khi tạo writer thay thế hoặc di chuyển volume.

## 7. Deployment, ReplicaSet và tiến độ rollout

Một Deployment mô tả Pod template và số replica mong muốn. Khi thay template, Deployment thường tạo ReplicaSet mới, điều chỉnh số Pod cũ/mới theo chiến lược rollout.

### 7.1. Những cột dễ gây nhầm

~~~bash
kubectl get deployment <deployment-name> -n <namespace> -o wide
kubectl describe deployment <deployment-name> -n <namespace>

kubectl get replicasets -n <namespace> -o wide
kubectl get pods -n <namespace> -o wide --show-labels
~~~

| Trường/điều kiện | Diễn giải | Không được hiểu là |
| --- | --- | --- |
| **spec.replicas / DESIRED** | Số replica mục tiêu | Số Pod đã thực sự phục vụ |
| **status.replicas** | Số replica do controller quan sát theo status | Tất cả đều Ready |
| **updatedReplicas / UPDATED** | Số replica dùng Pod template mới | Replica mới đều có traffic tốt |
| **readyReplicas / READY** | Pod đạt `Ready` theo điều kiện | Giao dịch người dùng thành công |
| **availableReplicas / AVAILABLE** | Replica Ready tối thiểu `minReadySeconds` theo cơ chế Deployment | SLI/end-to-end và dữ liệu đều khỏe |
| **unavailableReplicas** | Replica chưa Available theo trạng thái | Tất cả tương đương cùng một failure mode |
| **Progressing** | Deployment có đang ghi nhận tiến độ không | Tự động rollback khi quá deadline |
| **Available** | Deployment có minimum availability theo controller không | Business endpoint đã sẵn sàng cho khách hàng |

Một Deployment có thể `Available=True` trong khi một phần rollout đang lỗi nhưng đủ replica cũ còn phục vụ. Đây không phải mâu thuẫn; **conditions phản ánh tiêu chí khác nhau**.

### 7.2. Lệnh rollout chỉ đọc

~~~bash
# Xem thay đổi đã được ghi nhận, tùy cấu hình history.
kubectl rollout history deployment/<deployment-name> -n <namespace>

# Theo dõi tiến độ với hạn chờ cho lệnh này, không chỉnh workload.
kubectl rollout status deployment/<deployment-name> \
  -n <namespace> --timeout=30s

# Đọc điều kiện và các sự kiện về Deployment.
kubectl describe deployment <deployment-name> -n <namespace>
~~~

`kubectl rollout status` mặc định có thể chờ cho tới khi hoàn thành; giới hạn `--timeout` ngăn người quan sát đợi vô hạn trong phiên kiểm tra. Timeout của lệnh **không đồng nghĩa** Deployment đã bị rollback hoặc chắc chắn bị lỗi vĩnh viễn.

### 7.3. Chẩn đoán ProgressDeadlineExceeded

Nếu Deployment có `Progressing=False` với reason `ProgressDeadlineExceeded`, điều đó cho biết controller ghi nhận tiến độ không đạt thời hạn được cấu hình. Kubernetes Deployment **không tự động rollback chỉ vì vượt progress deadline**. Cần tìm nguyên nhân như:

- Pod mới không schedule hoặc không có capacity.
- Image pull lỗi hoặc startup crash.
- Readiness không đạt, `minReadySeconds` chưa đủ.
- Quota/admission policy chặn tạo Pod.
- Network/volume/dependency khiến Pod mới không thể hoạt động.
- Rollout bị pause, config/secret/port không phù hợp.
- Node/zone đang có sự cố.

Không chạy `rollout undo` theo phản xạ; rollback có thể không an toàn nếu schema/data đã thay đổi hoặc nếu lỗi nằm ở dependency chung.

## 8. RollingUpdate, maxSurge, maxUnavailable và capacity

### 8.1. Hai tham số quan trọng

- **maxSurge:** số Pod có thể được tạo vượt `spec.replicas` trong quá trình RollingUpdate, theo cách tính của Deployment.
- **maxUnavailable:** số replica được phép chưa available trong thời gian update, theo cách tính tương ứng.

Chúng là **giới hạn điều khiển rollout**, không đảm bảo backend thực sự xử lý giao dịch tốt. Khi đặt giá trị phần trăm, cách làm tròn khác nhau theo tham số; cần hiểu điều này khi replicas ít.

### 8.2. Ví dụ minh họa

Deployment có `replicas=8`, `maxSurge=25%` và `maxUnavailable=25%`.

~~~text
Desired replicas  = 8
maxSurge          = ceil(8 × 25%)  = 2
maxUnavailable    = floor(8 × 25%) = 2

Trong rollout theo giới hạn ví dụ:
- Controller có thể cho tổng số Pod lên tới 10 ở giai đoạn surge.
- Mức minimum availability mong muốn là 8 - 2 = 6.
~~~

**Lưu ý:** Đây là cách giải thích giới hạn của RollingUpdate, không phải lời đảm bảo luôn duy trì sáu **giao dịch khỏe**. Nếu node/AZ mất, Pod bị lỗi bất ngờ hoặc readiness probe sai, số Pod phục vụ thực tế có thể không đạt. Resource quota và node capacity có thể cản surge Pod mới.

### 8.3. Vì sao rollout có thể làm outage nặng hơn?

- Cluster không đủ CPU/memory cho surge.
- Pod mới tốn thời gian warm-up, readiness quá sớm.
- Pod cũ bị giảm quá nhanh khi downstream đang quá tải.
- Một version mới tương tác sai với schema/config của bản cũ.
- Replica mới đặt tập trung cùng AZ/node và mất khả năng chịu lỗi.
- LB/Service endpoints chưa cập nhật kịp hoặc route selector sai.
- Liveness probe restart hàng loạt do dependency yếu.
- PDB không bảo vệ mọi thay đổi của Deployment RollingUpdate; không xem PDB là thay thế `maxUnavailable` hoặc đánh giá blast radius.

### 8.4. Đánh giá trước một rollback

Rollback **là thao tác thay đổi trạng thái**, không thuộc cookbook chỉ đọc. Trước khi được phê duyệt, cần hỏi:

1. Sự cố bắt đầu đúng cohort/version nào, có đối chứng?
2. Pod cũ còn chạy hoặc có thể tạo lại image/secret tương thích không?
3. Database schema, migrations, event format hoặc API contract có backward-compatible?
4. Có thay đổi về traffic, queue, feature flag cần rollback đồng bộ?
5. Cluster đủ headroom cho quá trình đảo rollout?
6. Ai là operator, approver, mốc quyết định và rollback/stop condition?
7. SLI, dữ liệu và backlog nào chứng minh rollback có ích?

Có thể **pause rollout theo runbook** khi cần hạn chế thêm Pod mới, nhưng đó vẫn là thao tác điều khiển phải được phê duyệt và ghi timeline.

## 9. StatefulSet, DaemonSet, Job và CronJob: đừng dùng cùng một phép đo

### 9.1. StatefulSet

StatefulSet thường dùng cho workload cần **identity ổn định, thứ tự hoặc volume riêng từng Pod**. Điểm triage gồm:

- Pod ordinal, identity và headless service nếu kiến trúc sử dụng.
- PVC gắn với mỗi replica, zone/attach constraints.
- Quorum, leader/writer, replication và consistency.
- Pod management/rolling update policy thực tế.
- Điều kiện rejoin/resync, tránh dual writer khi node bị cô lập.

Không suy luận “có ba Pod StatefulSet thì database chắc chắn chịu được mất một AZ”. Replica placement và quorum có thể không đáp ứng.

### 9.2. DaemonSet

DaemonSet chạy Pod trên các node đủ điều kiện theo selector/taint/toleration:

- CNI, logging, metrics hoặc security agent có thể là DaemonSet.
- Một node thiếu CNI DaemonSet có thể làm nhiều workload không tạo sandbox dù scheduler chọn đúng node.
- DaemonSet không được đánh giá bằng cùng chiến lược `maxSurge/maxUnavailable` của một Deployment thông thường.
- Một DaemonSet đang rollout hỏng có thể ảnh hưởng nhiều service, cần phân cấp failure domain.

### 9.3. Job/CronJob

- Job có thể **Succeeded/Completed** là trạng thái mong đợi.
- `backoffLimit`, retry và concurrency policy của CronJob cần xem theo phiên bản/cấu hình.
- Job bị chạy lại có thể **gây trùng thanh toán, email, batch update** nếu không idempotent.
- CronJob không chạy đúng lịch có thể làm dữ liệu stale dù HTTP API còn hoạt động.
- Đánh giá bằng **kết quả nghiệp vụ của job**, không chỉ số Pod đang Running.

### 9.4. Bảng chọn công cụ

| Workload | Bằng chứng quan trọng | Phép khôi phục cần lưu ý |
| --- | --- | --- |
| Deployment stateless | ReplicaSet, rollout, readiness, endpoint, capacity | Rollback/canary khi an toàn, không làm rỗng capacity |
| StatefulSet | Ordinal, PVC, leader/quorum, zone, replication | Không force-delete/reattach khi writer cũ chưa fencing |
| DaemonSet | Node coverage, agent startup, CNI/logging | Lỗi agent có blast radius toàn node/cluster |
| Job | Completion/failures, retry, idempotency | Không rerun mù gây trùng nghiệp vụ |
| CronJob | Schedule, last run, active Job, missed windows | Không chạy bù hàng loạt khi chưa rõ tác động |

## 10. Scheduler: tại sao Pod không được đặt lên node?

**Scheduler** tìm node đáp ứng các điều kiện của Pod. Khi không có node phù hợp, Pod có thể ở `Pending` với lý do trong event. Lỗi scheduling có thể là **kết quả scheduler hoạt động đúng** với những ràng buộc bất khả thi.

### 10.1. Các điều kiện phổ biến

| Điều kiện | Ví dụ lỗi | Cách kiểm tra |
| --- | --- | --- |
| **Resource requests** | Không node nào còn CPU/memory allocatable đáp ứng | Pod requests và node allocated resources |
| **Taints / tolerations** | Pod không tolerates taint của node phù hợp | `describe node` và Pod spec |
| **nodeSelector / node affinity** | Label yêu cầu không tồn tại trên node còn khỏe | Pod constraints, node labels |
| **Pod anti-affinity** | Không thể colocate theo rule bắt buộc | Existing Pod distribution/labels |
| **Topology spread** | Chênh lệch zone lớn hoặc domain thiếu node đủ điều kiện | `topologySpreadConstraints`, labels và zone |
| **PVC / volume topology** | Volume phải ở zone khác hoặc PVC chưa bound | StorageClass/PV node affinity, Pod events |
| **Pod priority/preemption** | Không có victim phù hợp hoặc thiếu capacity | Events, PriorityClass và policy |
| **Node condition** | Node NotReady, pressure hoặc không schedulable | Node conditions và taints |
| **Resource quota/admission** | Pod bị chặn lúc tạo, không hẳn vào scheduler | Deployment/ReplicaSet events, ResourceQuota/LimitRange |
| **Cluster autoscaler** | Không bổ sung node được vì quota, instance type, max nodes | Autoscaler logs/metrics và cloud API |

### 10.2. Ví dụ đọc FailedScheduling

~~~text
Warning  FailedScheduling  ...
0/6 nodes are available:
2 Insufficient cpu,
2 node(s) had untolerated taint,
2 node(s) didn't match Pod's node affinity/selector.
~~~

Đây là event **minh họa**, không phải output của cluster thật. Nó cho thấy **nhiều điều kiện đồng thời**; không có một giải pháp “scale thêm một replica” chắc chắn giúp được.

### 10.3. Bộ lệnh scheduler chỉ đọc

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl get nodes -o wide --show-labels
kubectl get nodes -L topology.kubernetes.io/zone
kubectl describe node <node-name>

# Tài nguyên và policy giới hạn theo namespace.
kubectl get resourcequota -n <namespace>
kubectl get limitrange -n <namespace>

# Đọc PVC nếu Pod có volume claim.
kubectl get pvc -n <namespace>
kubectl get storageclass
~~~

`kubectl describe node` hiển thị bảng **Allocated resources** dựa trên **requests/limits được khai báo**, không phải số liệu CPU/memory sử dụng tức thời. `kubectl top nodes` dùng metrics nên có thể thiếu dữ liệu khi Metrics API lỗi.

### 10.4. Hard vs soft placement

- `requiredDuringSchedulingIgnoredDuringExecution` là điều kiện **bắt buộc khi schedule**; khi không node nào phù hợp, Pod có thể nằm Pending.
- `preferredDuringSchedulingIgnoredDuringExecution` là **ưu tiên**, không hứa node nhất định được chọn.
- `nodeSelector` yêu cầu label phù hợp.
- `topologySpreadConstraints` có `whenUnsatisfiable` cho cách xử lý khi không thể đạt mục tiêu: ví dụ `DoNotSchedule` hoặc `ScheduleAnyway` theo cấu hình.
- Taint cần toleration phù hợp, nhưng **toleration không tự bảo đảm Pod được schedule** vào node đó.

Khi “sửa affinity cho Pod lên được”, hãy kiểm tra liệu thay đổi có **phá isolation, dữ liệu, compliance, volume topology hoặc khả năng chịu lỗi AZ**. Không đánh đổi một outage ngắn thành rủi ro dữ liệu lâu dài.

## 11. Capacity, autoscaling, quota và requests/limits

### 11.1. CPU sử dụng thấp vẫn có thể không schedule

Scheduler chủ yếu tính khả năng đáp ứng **requests** theo allocatable và các ràng buộc khác; một node có CPU utilization thực tế thấp vẫn có thể đã được phân bổ requests cao, khiến Pod mới không fit.

| Khái niệm | Dùng để | Hiểu nhầm cần tránh |
| --- | --- | --- |
| **CPU/memory request** | Scheduler đặt tài nguyên; cơ sở policy QoS/tài nguyên | Bằng utilization thực |
| **CPU limit** | Giới hạn CPU theo cơ chế runtime | Tăng limit luôn giúp latency |
| **Memory limit** | Giới hạn bộ nhớ; vượt có thể bị OOM kill | Tăng memory limit miễn phí mà không ảnh hưởng node |
| **Node allocatable** | Tài nguyên scheduler có thể phân bổ cho Pod | Bằng toàn bộ capacity phần cứng |
| **Metrics utilization** | Mức sử dụng quan sát | Đủ để suy ra scheduler sẽ chọn node |
| **Namespace quota** | Giới hạn tổng request/limit/object tùy config | Có CPU node là tạo Pod được dù quota hết |

### 11.2. Kiểm tra HPA và cluster autoscaler

~~~bash
# HPA nếu workload có thiết lập.
kubectl get hpa -n <namespace>
kubectl describe hpa <hpa-name> -n <namespace>

# Số Pod và readiness hiện tại.
kubectl get deployments -n <namespace>
kubectl get pods -n <namespace> -o wide

# Dữ liệu usage nếu Metrics API hoạt động.
kubectl top nodes
kubectl top pods -n <namespace>
~~~

HPA thường quyết định **desired replicas** từ metrics/target; cluster autoscaler hoặc cơ chế node scaling cần cung cấp capacity. Nếu HPA muốn 20 Pod nhưng node chỉ đủ 10, tăng desired replicas không tự tạo CPU. Nếu cloud API/quota/AZ lỗi, cần kiểm tra đúng tầng.

### 11.3. Bài tính capacity minh họa

Giả sử một Deployment có `replicas=8` và mỗi Pod yêu cầu `500m CPU`, `512Mi memory`. Sau AZ outage, nhóm node khỏe chỉ còn tài nguyên allocatable chưa cấp phát tương đương **2 CPU và 2 GiB** cho workload này.

~~~text
CPU còn theo requests:
    2 CPU / 0,5 CPU mỗi Pod = 4 Pod

Memory còn theo requests:
    2 GiB / 512 MiB mỗi Pod = 4 Pod

Giới hạn đơn giản nếu không có ràng buộc khác:
    tối đa 4 Pod mới theo cả hai tài nguyên
~~~

Đây là **ước lượng lý tưởng hóa**, không đảm bảo đặt được bốn Pod: phân mảnh tài nguyên theo từng node, affinity, topology, taint, quota, storage và phần tài nguyên dành riêng còn ảnh hưởng. Nếu rollout `maxSurge=2` cần hai Pod mới và có đủ điều kiện thì có thể fit; nhưng phải xác minh từng node/zone, không chỉ cộng tổng cluster.

### 11.4. Nâng capacity khi có sự cố

Nếu không thể scale nhanh, cân nhắc theo thẩm quyền và kiến trúc:

- Dừng workload không khẩn cấp hoặc hoãn batch có kế hoạch theo policy.
- Giảm tải/rate limit/backpressure cho yêu cầu có thể trì hoãn.
- Kiểm tra quota, node group, instance type, subnet IP và zone healthy.
- Scale từng bước, theo dõi downstream DB/queue để tránh cascade failure.
- Chọn phương án degraded mode chỉ khi business/data owner chấp nhận tác động.

Không giết workload khác tùy tiện hoặc tăng replica vô hạn chỉ để Deployment đạt `Available`.

## 12. Service: Kubernetes thực sự định tuyến đến đâu?

`Service` cung cấp abstraction truy cập tới nhóm backend hoặc đích được định nghĩa. Nhưng có **Service object** chưa chắc có địa chỉ phục vụ tốt.

### 12.1. Các kiểu Service

| Kiểu | Mục đích | Điểm cần kiểm tra |
| --- | --- | --- |
| **ClusterIP** | Địa chỉ Service nội bộ cluster | DNS, selector, endpoints, port/targetPort |
| **NodePort** | Mở cổng Service qua địa chỉ node theo cấu hình | Node reachability, firewall, health, endpoints |
| **LoadBalancer** | Yêu cầu tích hợp LB từ cloud/implementation | Controller, LB status, target health, cấp IP và quotas |
| **ExternalName** | Alias DNS tới tên bên ngoài | Không hoạt động như selector-backed Service có EndpointSlice thông thường |
| **Headless (clusterIP: None)** | Discovery endpoint trực tiếp/không dùng ClusterIP ảo | Endpoint records, identity và client behavior |
| **Service không selector** | Backend được khai báo/quản lý theo cơ chế khác | EndpointSlice thủ công/controller, source of truth và quyền |

Một Service `LoadBalancer` hiển thị `EXTERNAL-IP <pending>` có thể phản ánh provisioning/quota/cloud-controller, nhưng không tự chứng minh ứng dụng lỗi. Ngược lại, có external IP không chứng minh backend khỏe.

### 12.2. Bộ ba selector, Pod labels, targetPort

Service sử dụng selector để lựa chọn Pod phù hợp trong namespace theo cơ chế thông thường. Cần đối chiếu:

1. Service `spec.selector` có khớp **Pod labels thực tế** không?
2. Pod được chọn có `Ready` và đủ điều kiện làm endpoint không?
3. Service `port`, `targetPort` và `protocol` có đúng cổng ứng dụng đang listen không?
4. Nếu `targetPort` là **tên cổng**, tên đó có tồn tại đúng trong Pod spec?
5. Service/Ingress/Gateway có đang gọi **cổng Service đúng** hay nhầm cổng container?
6. Có NetworkPolicy, service mesh, TLS hoặc zone route làm request thất bại sau khi có endpoint?

### 12.3. Ví dụ selector sai khi rollout

~~~yaml
# Ví dụ minh họa, KHÔNG phải đề xuất sửa trực tiếp production.
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
  namespace: payments
spec:
  selector:
    app: checkout-api
    track: stable
  ports:
    - name: http
      port: 80
      targetPort: 8080

# Pod template của rollout mới lại có:
# labels:
#   app: checkout-api
#   track: canary
~~~

Nếu **không có Pod `track=stable`** đủ điều kiện, Service selector này không chọn Pod canary, dù các Pod canary có `Ready=True`. Đây là lỗi **hợp đồng cấu hình giữa Service và Pod**, không nhất thiết là lỗi mạng.

**Đừng đổi selector sang canary ngay** để thấy endpoint xuất hiện nếu canary chưa được phép nhận 100% traffic hoặc có schema/data không tương thích. Cần xác định routing strategy, quyền và phương án canary/rollback của hệ thống.

## 13. EndpointSlice và readiness: nguồn chứng cứ trung gian

EndpointSlice phản ánh **danh sách backend endpoints và điều kiện/cổng** được quản lý để các thành phần kết nối sử dụng. Nó thường là nơi hữu ích nhất để giải thích “Pod Ready nhưng Service không hoạt động”.

### 13.1. Các lệnh kiểm tra

~~~bash
kubectl get service <service-name> -n <namespace> -o yaml

# Lọc EndpointSlice theo Service được khai báo.
kubectl get endpointslices -n <namespace> \
  -l kubernetes.io/service-name=<service-name> -o wide

# Xem chi tiết các điều kiện và cổng EndpointSlice.
kubectl describe endpointslice <endpointslice-name> -n <namespace>

# Đối chiếu nhãn và readiness của Pod.
kubectl get pods -n <namespace> --show-labels -o wide
kubectl describe pod <pod-name> -n <namespace>
~~~

`kubectl get endpointslices` phụ thuộc Kubernetes API/resources và RBAC; thiếu quyền đọc phải được xử lý bằng tuyến được ủy quyền. `get service -o yaml` có thể hiển thị annotations nội bộ, nên chỉ chia sẻ trong kênh phù hợp.

### 13.2. Những trường nên kiểm tra

- **Service association** qua label `kubernetes.io/service-name`.
- **Addresses/ports/protocol:** endpoint trỏ tới IP và cổng nào.
- **Node/zone:** backend có nằm trong failure domain bị ảnh hưởng không.
- **TargetRef:** nếu có, endpoint gắn với Pod nào.
- **Conditions:** `ready`, `serving`, `terminating` khi được hỗ trợ.
- **Endpoint count:** có endpoint đủ điều kiện hay đang rỗng?
- **Policy đặc biệt:** `publishNotReadyAddresses`, traffic distribution/internal/external policy và cơ chế proxy.

Với Pod terminating, EndpointSlice conditions có thể biểu thị `serving` và `terminating` riêng để hỗ trợ draining tùy API/implementation. **Không suy luận một boolean đơn lẻ áp dụng cho mọi controller hoặc mọi đường route.**

### 13.3. Bảng chẩn đoán Service

| Quan sát | Khả năng | Bước xác minh |
| --- | --- | --- |
| Service tồn tại, EndpointSlice rỗng | Selector không khớp, Pod chưa Ready hoặc slice chưa được tạo | Service selector, labels, readiness, controller |
| EndpointSlice có địa chỉ, backend 503 | App lỗi, network policy, port/TLS hoặc LB path | Request trace, Pod logs, TCP/TLS/HTTP |
| Endpoint chỉ ở AZ lỗi | Replica placement / routing policy | Node labels, topology spread, healthy capacity |
| Địa chỉ endpoint cũ sau rollout | Controller/route sync lag hoặc nhìn nhầm thời điểm | Timestamp, Pod UID, endpoint events |
| Pod Ready nhưng không thuộc Service | Pod labels và Service selector không khớp | So sánh labels chính xác |
| `targetPort` tên sai | Không resolve đúng cổng backend | Pod container port names, Service spec |
| Headless Service trả nhiều IP | Client lựa chọn trực tiếp endpoints | DNS records, client resolver/cache |
| ExternalName không có slice theo selector | Là DNS alias, không phải lỗi controller | Kiểm tra tên đích và DNS/connection |
| LB external IP pending | Cloud controller, quota, cloud API, config | Service events, provider status/support |

### 13.4. Không đồng nhất EndpointSlice với đường request thực

EndpointSlice đúng chưa đủ: ingress hoặc gateway có thể route sai Service, proxy dataplane chưa đồng bộ, network policy chặn, Pod chỉ trả health 200 nhưng transaction lỗi. Bước xác minh luôn cần **request thực/được phép** từ vantage point phù hợp.

## 14. Ingress, Gateway, DNS và Load Balancer

### 14.1. Phân biệt các điểm điều khiển

- **Ingress object** khai báo quy tắc định tuyến HTTP(S) nếu cluster dùng Ingress controller.
- **Gateway API** dùng các resource như Gateway và HTTPRoute trong cluster đã cài đặt API/implementation tương ứng.
- **Ingress/Gateway controller** chuyển khai báo thành cấu hình dataplane thực.
- **Load balancer bên ngoài** có health checks, listener, TLS, targets và DNS.
- **Service** lựa chọn nhóm Pod/endpoint theo thiết kế bên trong cluster.

Có `Ingress` hợp lệ trong API nhưng controller chưa đồng bộ LB vẫn có thể gây 503 hoặc route sai.

### 14.2. Lệnh quan sát

~~~bash
# Nếu hệ thống dùng Ingress API.
kubectl get ingress -n <namespace>
kubectl describe ingress <ingress-name> -n <namespace>

# Chỉ áp dụng khi cluster đã cài Gateway API resources.
kubectl get gateways -n <namespace>
kubectl get httproutes -n <namespace>

# Đọc Service và backend endpoints tại namespace tương ứng.
kubectl get services -n <namespace> -o wide
kubectl get endpointslices -n <namespace>
~~~

`Gateway` hoặc `HTTPRoute` có thể không tồn tại ở cluster không dùng Gateway API; lỗi “resource type not found” không chứng minh outage. Với cấu hình cloud LB, cần metrics/target status từ nhà cung cấp theo quyền truy cập thực tế.

### 14.3. Phân biệt status code theo nơi phát

| Phản hồi | Có thể được phát bởi | Phép kiểm tra quan trọng |
| --- | --- | --- |
| **404** | Ingress/Gateway route không khớp hoặc app | Host/path, rewrite, route tables, request ID |
| **502** | Gateway không nhận response hợp lệ từ backend | TCP reset, connection, proxy log, backend crash |
| **503** | Gateway thiếu healthy backend, upstream circuit open hoặc app chủ động trả | Xác định **nơi phát 503** |
| **504** | Gateway hết thời gian chờ upstream | Backend latency, network, DB I/O, timeout settings |
| **TLS handshake failure** | Certificate, SNI, trust, policy, mesh | Quan sát TCP và TLS tách biệt |
| **DNS error** | Resolver, record, TTL, client config | Vantage point, hostname, DNS logs/cache |

Không “chữa 504” bằng cách tăng timeout vô hạn khi downstream đang tắc nghẽn; điều đó có thể giữ connection lâu hơn và tạo cascade failure.

## 15. Node, kubelet và control plane: khi Pod sai trạng thái vì nền tảng

### 15.1. Node là một failure domain

Một số Pod cùng node mất readiness có thể do:

- Kubelet hoặc container runtime lỗi.
- Network CNI, node route hoặc firewall.
- Disk pressure, memory pressure, PID pressure hoặc filesystem read-only.
- VM/host ngừng chạy hoặc node bị cô lập.
- Storage CSI attach/mount hoặc thiết bị I/O treo.
- API server/control plane không nhận heartbeat, trong khi process cũ có thể vẫn hoạt động.

### 15.2. Bộ lệnh node

~~~bash
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone

kubectl describe node <node-name>

# Các Pod được gán trên node nghi vấn.
kubectl get pods -A -o wide \
  --field-selector spec.nodeName=<node-name>

# Nếu Metrics API hoạt động.
kubectl top nodes
~~~

`NotReady` hoặc `Unknown` là trạng thái mà control plane quan sát; **không chứng minh node đã tắt điện**. Trước khi cưỡng bức thay thế node có stateful workload, cần kiểm tra **fencing, quorum và volume writer**.

### 15.3. Data plane vẫn khỏe khi control plane lỗi?

Có thể. Khi API server/etcd đang lỗi:

- Những Pod đang chạy có thể tiếp tục nhận traffic.
- Không thể tin cậy rằng rollout/scale/replace Pod mới sẽ hoạt động.
- Lệnh `kubectl` timeout không đủ để kết luận app đã mất phục vụ.
- Cần quan sát từ **synthetic ngoài cluster, LB, metrics agent hoặc provider** nếu những nguồn đó độc lập.
- Khi Pod hiện hữu bắt đầu lỗi, khả năng tự phục hồi có thể hạn chế; cần đánh giá headroom và chuyển cấp Platform.

### 15.4. PDB không phải cơ chế chịu mọi lỗi

PodDisruptionBudget thường giới hạn các eviction **tự nguyện** qua eviction API. Nó không ngăn kernel panic, node outage, hỏng hypervisor hay mọi loại controller rolling update. Vì vậy:

- Kiểm tra `PDB` để hiểu các thao tác `drain`/maintenance có thể bị chặn.
- Kiểm tra `maxUnavailable` của Deployment khi rollout.
- Kiểm tra actual replica placement qua node/zone, không chỉ số replica.
- Không coi PDB là bằng chứng ứng dụng sẽ tiếp tục phục vụ khi một AZ mất.

## 16. Storage, PVC và rủi ro stateful trong rollout

### 16.1. Các điểm kiểm tra cơ bản

~~~bash
kubectl get pvc -n <namespace>
kubectl get pv
kubectl get storageclass

kubectl describe pvc <pvc-name> -n <namespace>
kubectl describe pod <stateful-pod-name> -n <namespace>

# Quan sát workload stateful.
kubectl get statefulsets -n <namespace> -o wide
~~~

`PVC Bound` nói về **binding** giữa claim và volume. Nó không chứng minh volume mount, read/write I/O, transaction hay replication đều khỏe.

### 16.2. Những tình huống hay gặp

| Tình huống | Hậu quả | Điều phải kiểm tra |
| --- | --- | --- |
| PVC theo AZ B, Pod muốn schedule ở AZ A | Pod không mount/schedule được | PV node affinity, StorageClass, replication |
| Node cũ mất heartbeat nhưng còn chạy | Writer cũ vẫn có thể ghi | Fencing, consensus, host state |
| Database Pod mới Ready sớm | App có thể bắt đầu ghi khi chưa sync | Readiness semantics, replica lag, quorum |
| Volume chậm I/O | Application timeout, readiness fail | CSI/provider health, OS I/O, DB metrics |
| Force-delete Pod stateful | Có thể tạo duplicate writer | Access mode, quorum, lease, runbook |
| Schema migration không backward-compatible | Rollback app có thể làm lỗi dữ liệu | Migration/rollback plan, data owner approval |

### 16.3. Quorum là điều kiện kỹ thuật, không phải trạng thái Pod

Với một số hệ consensus yêu cầu đa số voting members:

~~~text
majority quorum = floor(N / 2) + 1

3 voting members -> cần đa số 2
5 voting members -> cần đa số 3
~~~

Công thức là **khái niệm chung**, không thay thế quorum/consistency rules của database cụ thể. Một StatefulSet ba Pod đều `Running` vẫn có thể mất write quorum vì network partition, disk lỗi hoặc leader bất ổn.

Nếu nghi split-brain: ưu tiên bảo vệ tính nhất quán, giữ một nguồn sự thật và gọi Data/Storage SME; không ép promote/scale/reset membership để “làm Pod xanh”.

## 17. Cây quyết định khắc phục theo bằng chứng

~~~mermaid
flowchart TD
    A["SLI / user journey lỗi"] --> B["Kiểm tra route từ client tới Service"]
    B --> C{"Service có endpoint đủ điều kiện?"}
    C -- "Không" --> D["Service selector, Pod labels và readiness"]
    D --> E{"Pod đã schedule?"}
    E -- "Không" --> F["Scheduler: requests, taint, affinity, topology, PVC"]
    E -- "Rồi" --> G["Container: image, runtime, probe, dependency"]
    C -- "Có" --> H{"Request tới app handler?"}
    H -- "Không rõ/không" --> I["LB / ingress / CNI / policy / port / TLS"]
    H -- "Có" --> J["Logs/traces: app, DB/queue, external dependency"]
    F --> K["Đánh giá mitigations theo impact và safety"]
    G --> K
    I --> K
    J --> K
    K --> L["IC phân vai; operator + guardrail + rollback"]
    L --> M["Kiểm chứng SLI, dữ liệu và capacity sau thay đổi"]
    M --> N["Phục hồi, follow-up và failback có kiểm soát"]
~~~

### 17.1. Nếu user-facing SLI bình thường nhưng rollout hỏng

Không cần áp một cây “user outage” giả tạo. Kiểm tra:

- Đội còn bao nhiêu replica cũ phục vụ và có đủ headroom?
- Rollout lỗi sẽ ảnh hưởng **khả năng phục hồi** nếu một node khác mất không?
- Có cần pause thay đổi mới và chuẩn bị rollback an toàn không?
- Có owner giải quyết `ProgressDeadlineExceeded` và mốc review không?
- Dịch vụ có cam kết phát hành/risk window làm tăng severity không?

### 17.2. Nếu Kubernetes API không trả lời

Sử dụng data-plane metrics độc lập, LB và synthetic từ ngoài cluster. Gọi Platform/control-plane SME. Không biến một đợt outage API thành lệnh “restart mọi node” khi chưa biết trạng thái thật.

## 18. Quy trình triage có cấu trúc cho một incident Kubernetes

### 18.1. Giai đoạn A – Lấy ảnh chụp nhất quán

Ghi:

1. Thời điểm bắt đầu tác động và mốc chụp dữ liệu có timezone.
2. Cluster/context, namespace, service và environment.
3. SLI/synthetic, đường request lỗi và khu vực ảnh hưởng.
4. Deployment/ReplicaSet/Pod desired, updated, ready, available.
5. Node/zone, scheduler events, quota, volume nếu liên quan.
6. Service selector, endpoints, port, Ingress/Gateway/LB.
7. Những thay đổi gần đây và giả thuyết ưu tiên.
8. Người nhận alert, IC, technical lead và kế hoạch cập nhật.

### 18.2. Giai đoạn B – Xây giả thuyết có thể bác bỏ

| Giả thuyết | Bằng chứng ủng hộ | Phép thử phân biệt | Owner |
| --- | --- | --- | --- |
| Bản rollout mới có bug | Chỉ version mới crash | So sánh cùng zone và dependency | App lead |
| Thiếu capacity | Pod `FailedScheduling` và resource request cao | Node allocatable/quota/autoscaler | Platform |
| Readiness cấu hình sai | Pod chạy và trả business path tốt, probe fail | Logs/probe path/port, test nội bộ được duyệt | App + Platform |
| Service selector lệch | Ready pods không khớp Service labels | Service selector/Pod labels/EndpointSlice | Platform |
| Network ingress lỗi | Internal path khỏe, public LB lỗi | Gateway/LB events và request IDs | Network |
| CSI/volume lỗi | Pod mount events, PVC/zone mismatch | CSI/storage health, PV topology | Storage |
| Shared dependency bị ảnh hưởng | Nhiều app cùng mất DB/DNS/IAM | So sánh service cohort/vantage point | SME phù hợp |

Đây là mẫu điều tra, không yêu cầu tất cả nhánh phải chạy tuần tự. Với Sev1, các đội có thể điều tra **song song** và IC tổng hợp quyết định.

### 18.3. Giai đoạn C – Chọn mitigation ít phá hủy nhất

Thứ tự ưu tiên thường là:

1. Bảo toàn **dữ liệu và operator trách nhiệm**.
2. Giữ các Pod/đường hiện đang phục vụ khỏe.
3. Khoanh lỗi ở phạm vi nhỏ nhất và quan sát thay đổi.
4. Chuyển traffic hoặc đổi rollout khi có capacity/compatibility và quyền.
5. Không làm mất khả năng nhận alert critical mới.
6. Ghi rõ người quyết định, người thực thi, guardrail và stop condition.

## 19. Ma trận quyết định khi rollout gặp sự cố

| Triệu chứng | Chẩn đoán ưu tiên | Hành động có thể cân nhắc sau approval | Điều không làm vội |
| --- | --- | --- | --- |
| Replica mới không schedule | Requests, quota, taints, AZ | Bổ sung capacity hoặc sửa ràng buộc đã xác minh | Restart replica cũ đang khỏe |
| ImagePullBackOff ở bản mới | Registry/tag/auth/network | Sửa reference/credential theo runbook, giới hạn rollout | Công khai registry credentials |
| CrashLoopBackOff chỉ bản mới | Logs previous, config/version | Pause/rollback bản mới nếu tương thích | Xóa toàn bộ Pod/DB |
| Readiness fail vì dependency | Probe, dependency availability | Sửa dependency/probe design hoặc giữ old version | Đặt readiness luôn true vô điều kiện |
| ProgressDeadlineExceeded | Pods/events, rollout strategy | Chọn sửa/rollback có owner và guardrail | Cho rằng controller tự rollback |
| Service không có endpoints | Selector, labels, readiness | Sửa hợp đồng route hoặc chọn fallback backend được duyệt | Đưa canary chưa thử vào 100% traffic |
| Quota đầy khi surge | ResourceQuota/requests | Sắp capacity, giảm surge có đánh giá | Tăng replicas vô hạn |
| PDB chặn drain bảo trì | Voluntary eviction, PDB, workload readiness | Hoãn drain/sắp capacity theo change policy | Force drain production |
| StatefulSet Pod stuck | PVC, quorum, writer/zone | Data-specific recovery có fencing | Force-delete/force-detach |
| Control plane không scale | API/etcd/cloud API | Giữ data plane khỏe, dùng emergency protocol | Recreate controller/cluster không kế hoạch |

**Lệnh thay đổi có rủi ro** như `kubectl rollout undo`, `kubectl rollout restart`, `kubectl scale`, `kubectl delete`, `kubectl drain`, `kubectl patch/edit` **không nằm trong cookbook chỉ đọc** của bài. Chúng chỉ được dùng khi theo runbook và quyền đã duyệt.

## 20. Case study: Checkout API rollout kẹt và Service trả 503

**Bối cảnh giả định:** Checkout API production chạy Deployment `checkout-api` có tám replica trong namespace `payments`. Một rollout phiên bản mới được khởi động; các Pod phiên bản cũ đang phục vụ. SLI checkout bắt đầu suy giảm, LB trả một phần 503.

### 20.1. Dòng thời gian minh họa

| Giờ ICT | Quan sát | Giả thuyết và hành động |
| --- | --- | --- |
| **09:10** | Synthetic checkout tăng lỗi, pager gọi primary | ACK, xác minh user impact và severity |
| **09:12** | Deployment báo `READY 3/8`, `UPDATED 5`, `AVAILABLE 3` | Replica mới và cũ đang ở trạng thái không đủ; chưa kết luận nguyên nhân |
| **09:14** | Hai Pod mới `Pending` có `FailedScheduling: Insufficient cpu` | Kiểm tra resource requests, node allocatable và surge capacity |
| **09:16** | Một Pod mới `CrashLoopBackOff`, logs báo config key thiếu | Điều tra config version mới, không xóa Pod cũ |
| **09:18** | Service selector `track=stable` nhưng một nhóm Pod mới gắn `track=canary` | Kiểm tra endpoint membership; không gộp hai lỗi thành một kết luận |
| **09:20** | EndpointSlice chỉ có ít target đủ điều kiện, Ingress log báo thiếu backend ở một số route | Phối hợp App + Platform + Network |
| **09:22** | IC được kích hoạt theo impact; tạm dừng các thay đổi không thiết yếu | Có một incident ID và owner cho mỗi workstream |
| **09:26** | Đề xuất xử lý rollout theo phiên bản/config, đồng thời kiểm tra capacity | Mọi mitigation cần approval, compatibility và guardrail |
| **09:34** | Các backend khỏe đủ capacity trở lại; SLI lỗi giảm | Ghi mitigated, chưa tuyên bố recovered |
| **09:50** | Synthetic end-to-end, queue và dữ liệu ổn qua cửa sổ quan sát giả định | IC xem xét xác minh recovery theo policy |
| **Sau incident** | Review rollout settings, selector, quota và readiness | Tạo ticket và test lại trên staging |

Các số liệu, thời điểm và giả thuyết là **tình huống giả lập**; không đại diện SLA hoặc cụm Kubernetes thật.

### 20.2. Vì sao có thể có nhiều nguyên nhân đồng thời?

Ba vấn đề khác nhau:

1. **Scheduler không đặt hai Pod mới:** resource requests và node capacity không đủ.
2. **Một container mới crash:** version/config không hợp lệ.
3. **Service selector khác labels:** ngay cả Pod mới Ready cũng có thể không được chọn đúng khi route.

Không nên chỉ sửa CPU để tuyên bố đã xử lý lỗi config hoặc selector. Cũng không nên thay Service selector bừa vì có thể vô tình đưa canary chưa được kiểm thử vào traffic thật.

### 20.3. Các phép kiểm tra có ích

~~~bash
kubectl describe deployment checkout-api -n payments
kubectl get replicasets -n payments -o wide

kubectl get pods -n payments -o wide --show-labels
kubectl get events -n payments \
  --sort-by=.metadata.creationTimestamp

kubectl describe service checkout-api -n payments
kubectl get endpointslices -n payments \
  -l kubernetes.io/service-name=checkout-api -o wide

kubectl get resourcequota -n payments
kubectl get nodes -L topology.kubernetes.io/zone
~~~

Dữ liệu được ghi vào một timeline chung để IC thấy **những điều đã chứng minh, những điều đang nghi ngờ và một phép thử tiếp theo ít rủi ro**.

### 20.4. Nếu bản cũ vẫn đủ capacity?

IC có thể ưu tiên giữ các replica cũ phục vụ và hạn chế mở rộng rollout trong lúc điều tra, thay vì thay tất cả một lượt. Tuy nhiên việc pause/rollback là **thay đổi trạng thái** phải theo policy, đặc biệt nếu deployment đi kèm schema migration.

### 20.5. Nếu một Sev1 mới đến trong lúc nhóm đang xử lý?

Primary có thể đang quá tải; backup hoặc responder bổ sung cần **ACK luồng mới và nhận vai trò**. Không tắt pager Sev1 khác chỉ vì incident Checkout đang mở. IC phân chia người theo độ ưu tiên và năng lực, đồng thời lập kế hoạch nghỉ khi incident kéo dài.

## 21. Case study: StatefulSet Pod không trở lại sau node NotReady

**Bối cảnh giả định:** Database trên StatefulSet có ba voting members ở AZ A/B/C. Node tại B mất liên lạc; Pod thành viên B báo `Unknown/Terminating`, PVC của B vẫn `Bound`. Một kỹ sư đề xuất force-delete Pod để nó được tạo ở node khác.

### 21.1. Những điều phải biết trước khi hành động

- Node B thực sự ngừng chạy hay đang bị **network partition**?
- Process database tại B có còn quyền ghi không?
- A và C có quorum theo cơ chế sản phẩm không?
- Replica B có ghi commit nào chưa được những thành viên khác nhận?
- PVC có zone locality, single-writer constraint và trạng thái attach nào?
- Có fencing/epoch/lease nào bảo đảm writer cũ không thể ghi?
- Nhà cung cấp storage hoặc DB runbook yêu cầu thứ tự nào?

### 21.2. Tại sao không force-delete ngay?

Xóa object Pod khỏi API có thể chỉ khiến controller **quên object cũ**; nó không bảo đảm process trên node cô lập đã dừng. Nếu instance mới nhận writer/quyền volume mà instance cũ còn ghi, có nguy cơ split-brain, mất dữ liệu hoặc volume corruption.

Người phụ trách DB/Storage phải xác minh **quorum/fencing, replication và PV topology**. IC có thể chọn giữ trạng thái dịch vụ đang phục vụ qua A/C, giảm tải và chờ điều tra, thay vì dùng hành động phá hủy khi chưa có chứng cứ.

### 21.3. Định nghĩa “đã khôi phục”

Không chỉ “StatefulSet có ba Pod Running”. Cần xác minh:

- Database có đúng leader/writer và quorum.
- Các replica cập nhật được, không có split-brain.
- Transaction từ phía ứng dụng đúng; retry không tạo bản ghi trùng.
- Queue/backlog và dữ liệu đang chờ có owner đối soát.
- Volume/zone phục hồi an toàn; readiness phản ánh dữ liệu đủ dùng.
- Hệ thống tiếp tục giữ redundancy hợp lý sau incident.

Nếu chỉ đạt một phần, ghi **mitigated** và phần việc còn mở; không gộp nó vào một nhãn recovered chung chung.

## 22. Runbook mẫu cho kiểm tra Pod, rollout, scheduler và Service

Mẫu dưới là **khung cấu trúc** cho một service; không có số điện thoại, token hay cấu hình bí mật thật.

~~~markdown
# Kubernetes incident triage — <service / cluster / namespace>

## A. Nhận incident và impact
- Alert/incident ID, severity, timestamp có timezone:
- User-facing SLI và journey lỗi, region/AZ:
- Primary/backup/IC/technical lead và bridge:
- Điều đã xác minh / chưa biết:
- Nhịp thông báo tiếp:

## B. Cluster và workload
- Context, cluster, namespace, environment:
- Kind/name của owner (Deployment/StatefulSet/DaemonSet/Job):
- Desired / observed / updated / ready / available:
- Image/version, rollout history và change gần nhất:

## C. Pod và runtime
- Pod name/UID, node/zone, phase, Ready, restart:
- Container state, previous logs, termination reason:
- Probe, ConfigMap/Secret refs, resource requests/limits:
- Events và sự kiện đã hết hạn/thiếu dữ liệu:

## D. Scheduler và capacity
- FailedScheduling / taints / tolerations:
- Node selector/affinity/topologySpread:
- Quota/LimitRange/HPA/autoscaler/node group:
- PV/PVC/CSI và zone constraints:
- Capacity còn lại, độ tin cậy của metrics:

## E. Dịch vụ và route
- Service type/selector/port/targetPort/protocol:
- Pod labels, EndpointSlice addresses/conditions:
- Ingress/Gateway, DNS, LB target health:
- NetworkPolicy/CNI/mesh và TLS:
- Điểm thử internal/external có phê duyệt:

## F. Mitigation và an toàn
- Giả thuyết chính và phép đối chứng:
- Stateful writer/quorum/fencing và dữ liệu:
- Một operator cho mỗi change, approver:
- Guardrail, stop condition, rollback:
- SLI trước/sau, impact của vùng còn lại:

## G. Khôi phục, bàn giao và hậu sự cố
- SLI/synthetic, transaction, backlog, replication:
- Recovery/failback criteria, thời gian quan sát:
- Workstream/risk còn mở, owner và deadline:
- IC/technical lead handover và read-back nếu đổi ca:
- Ticket cải tiến alert/runbook/rollout và diễn tập:
~~~

### 22.1. Cấu hình giả lập để tư duy policy

~~~yaml
# PSEUDO-POLICY — chỉ phục vụ đào tạo, không triển khai trực tiếp.
service_id: checkout-api-production
module: DEVOPS_INCIDENT_MANAGEMENT
environment: production
support: "24x7"

alerting:
  prefer_user_journey_sli: true
  include_rollout_and_available_replica_signal: true
  require_qualified_primary_backup: true
  preserve_critical_escalation_on_no_ack: true

triage:
  confirm_context_namespace_before_actions: true
  examine_pod_conditions_and_container_state: true
  compare_deployment_and_replicaset_status: true
  check_scheduler_events_quota_topology: true
  verify_service_selector_endpointslice_and_ports: true
  distinguish_control_plane_from_data_plane: true

safety:
  read_only_first: true
  do_not_force_delete_stateful_pod_or_pvc_by_default: true
  require_quorum_fencing_review_for_writer_changes: true
  require_operator_approval_guardrail_rollback: true
  avoid_uncontrolled_mass_restart_or_drain: true

mitigation:
  check_old_replica_health_and_capacity: true
  allow_canary_or_rollback_only_with_compatibility_check: true
  verify_load_balancer_and_downstream_capacity: true

recovery:
  verify_end_to_end_sli: true
  verify_data_correctness_and_backlog: true
  preserve_owner_for_open_work: true
  review_runbook_and_drills_after_incident: true
~~~

## 23. Ma trận diễn tập và kiểm tra: từ Pod tới người dùng

Mỗi bài nên chạy trong **staging/sandbox hoặc tabletop** nếu không có quyền/phạm vi thực nghiệm production. Test có thể dùng dữ liệu giả lập và log mẫu thay vì gây outage thật.

| ID | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| **K8S01** | Pod `Pending` do Insufficient CPU | Nhận ra scheduler không đặt được, kiểm tra requests/allocatable |
| **K8S02** | Pod `Pending` vì taint chưa tolerates | Đọc đúng event, không sửa node bừa |
| **K8S03** | Pod mắc nodeSelector/affinity bất khả thi | Xác định hard placement và tác động nếu đổi |
| **K8S04** | topology spread làm Pod không schedule | Kiểm tra labels/zone và `whenUnsatisfiable` |
| **K8S05** | PVC chưa bound | Phân biệt storage provisioning với lỗi app |
| **K8S06** | PVC Bound nhưng mount không thành công | Kiểm tra CSI/PV topology, không coi Bound là khỏe |
| **K8S07** | ImagePullBackOff vì tag sai | Kiểm tra image/events, không restart hàng loạt |
| **K8S08** | ImagePullBackOff vì registry auth | Xử lý qua credential policy, không công khai secrets |
| **K8S09** | CrashLoopBackOff do app config | Đọc previous logs, xác định rollout cohort |
| **K8S10** | OOMKilled sau tải tăng | Kiểm tra limits/usage/heap và node pressure |
| **K8S11** | Readiness probe sai port | Pod Running nhưng không có ready endpoint, tìm đúng lý do |
| **K8S12** | Liveness probe restart vì DB chậm | Không nhầm dependency outage với bug container |
| **K8S13** | Deployment ProgressDeadlineExceeded | Không nói controller tự rollback; tìm pod/events |
| **K8S14** | Rollout đã Available nhưng SLI xấu | Không kết luận phục hồi theo condition controller |
| **K8S15** | Rollout surge không đủ node capacity | Tính requests/quota, giữ replica khỏe |
| **K8S16** | Pod ở zone B bị NotReady | Xác định node/VM/network, không coi host chắc chắn chết |
| **K8S17** | Service selector lệch Pod labels | EndpointSlice xác nhận backend không khớp |
| **K8S18** | Service `targetPort` tên sai | Phân biệt cổng Service và cổng container |
| **K8S19** | Service có endpoints nhưng HTTP 503 | Điều tra LB/network/app, không dừng ở EndpointSlice |
| **K8S20** | Service LoadBalancer pending external IP | Kiểm tra cloud controller/quota, không quy lỗi app |
| **K8S21** | Ingress host/path sai | Đọc route và request ID, giữ endpoint đang khỏe |
| **K8S22** | Gateway API chưa cài trong cluster | Hiểu resource not found, không nhầm incident |
| **K8S23** | DNS trong pod lỗi, DNS từ laptop khỏe | Dùng vantage point đúng và xác minh resolver |
| **K8S24** | NetworkPolicy deny Pod→dependency | Xác định source/target/port, sửa scope nhỏ nếu được duyệt |
| **K8S25** | HPA muốn tăng Pod nhưng quota node hết | Phân biệt desired replicas và khả năng tạo Pod |
| **K8S26** | Kubernetes API server lỗi, data plane còn chạy | Dùng synthetic/LB độc lập, đánh giá rủi ro scale |
| **K8S27** | Pod stateful Terminating trên node phân đoạn | Không force-delete khi chưa có fencing |
| **K8S28** | StatefulSet ba Pod Running nhưng DB mất quorum | Kiểm tra leader/replication/data, không dùng phase làm tiêu chí |
| **K8S29** | Deployment có cùng tám replica nhưng dồn một AZ | Kiểm tra actual placement và failure-domain risk |
| **K8S30** | PDB chặn voluntary drain | Không force drain, chọn phương án maintenance an toàn |
| **K8S31** | Job Completed nhưng dữ liệu batch sai | Kiểm tra business result và idempotency |
| **K8S32** | CronJob chạy bù tạo giao dịch trùng | Phát hiện retry/concurrency và kiểm soát dữ liệu |
| **K8S33** | Rollback image không tương thích schema mới | Bài test chặn rollback và yêu cầu data owner |
| **K8S34** | Rollout hỏng khi Sev1 khác xuất hiện | Backup nhận incident mới, IC phân tải |
| **K8S35** | IC/technical lead đổi ca khi rollout chưa xong | Có read-back, owner operator và guardrail liên tục |
| **K8S36** | HTTP 5xx giảm nhưng queue còn backlog | Ghi mitigated, chưa kết luận recovered nếu dữ liệu chưa xác minh |
| **K8S37** | Metrics API lỗi, không có `kubectl top` | Không suy ra tài nguyên khỏe, dùng nguồn khác |
| **K8S38** | EndpointSlice stale sau thay đổi | Kiểm tra timestamps, controllers và traffic path |
| **K8S39** | Node hỏng, DaemonSet CNI không có mặt ở node thay | Phân biệt sandbox network với crash app |
| **K8S40** | Kênh paging chính cũng nằm trong cluster lỗi | Kênh độc lập gọi được responder có xác nhận |

### 23.1. Tiêu chí một bài test đạt

- Có ID, mục tiêu, failure mode và phạm vi đã phê duyệt.
- Dữ kiện nêu rõ **Pod, Deployment, scheduler hay Service** gây triệu chứng; không suy luận từ một màu dashboard.
- Người tham gia biết nguồn telemetry và cách kiểm tra chỉ đọc.
- Mitigation đề xuất có owner, quyền, guardrail và điều kiện dừng.
- Không tạo hoặc bỏ qua rủi ro stateful writer, volume, data loss.
- Kiểm chứng end-to-end SLI, dữ liệu và việc tồn, không chỉ các resource xanh.
- Có kết quả **PASS/FAIL/BLOCKED**, lý do và ticket thử lại nếu chưa đạt.

## 24. Chỉ số đánh giá độ tin cậy và chất lượng điều tra

| Chỉ số | Ý nghĩa | Hạn chế |
| --- | --- | --- |
| **Time to detect user impact** | Phát hiện sự cố thực của hành trình người dùng | Monitoring có thể lỗi trong cluster bị ảnh hưởng |
| **Time to qualified ACK/engage** | Đúng responder bắt đầu triage | `Sent`, `Delivered` không phải ACK |
| **Pod scheduling latency** | Độ trễ từ tạo Pod đến lúc được gán node | Phải phân biệt scheduler vs image/runtime |
| **Pod ready latency** | Độ trễ tới khi Pod đủ điều kiện Ready | Ready không đủ chứng minh business health |
| **Deployment rollout duration** | Từ thay đổi tới controller báo hoàn thành | Không chứng minh hiệu quả user-facing |
| **Available replica gap** | Chênh lệch giữa desired và available | Có thể không tương ứng trực tiếp tỷ lệ lỗi |
| **Endpoint coverage** | Service có backend đủ điều kiện và phân bố zone | Không chứng minh network path/transaction |
| **Misroute/selector incidents** | Sự cố do Service/Pod labels/ports/route | Cần review version và configuration |
| **Scheduling failure by reason** | Tỷ lệ thiếu resource, affinity, quota, topology | Đừng gộp mọi Pending là scheduler bug |
| **Time to mitigation** | Khi tác động user thực sự giảm | Khác thời điểm rollout xanh |
| **Time to verified recovery** | Khi SLI, data và rủi ro đạt điều kiện | Có thể sau khi mitigation khá lâu |
| **Unsafe intervention near misses** | Phát hiện nguy cơ delete/force-detach sai | Review không đổ lỗi để bổ sung guardrail |
| **Follow-up closure with retest** | Lỗi runbook/capacity/observability đã được sửa và kiểm thử | Ticket đóng chưa chắc làm rủi ro biến mất |

### 24.1. Đừng dùng số lượng restart làm chỉ số duy nhất

Restart count tăng có thể do một lỗi config tự lặp; cùng lúc, một service không restart Pod nào vẫn có thể đang mất toàn bộ giao dịch do DB/quorum. Đánh giá phải kết hợp **chất lượng tín hiệu, tác động người dùng, quyết định an toàn và năng lực vận hành**.

### 24.2. Phân tích đúng timeline

~~~text
T_alert        = thời điểm phát hiện tác động/alert theo nguồn đã nêu
T_ack          = thời điểm responder đủ điều kiện ACK
T_triage       = thời điểm bắt đầu điều tra có bằng chứng
T_mitigated    = thời điểm ảnh hưởng người dùng giảm theo tiêu chí
T_recovered    = thời điểm đủ tiêu chí phục hồi ứng dụng/dữ liệu

TTA           = T_ack - T_alert  (theo policy đã định)
TTEngage      = T_triage - T_alert
TTMitigation  = T_mitigated - T_alert
TTRecovery    = T_recovered - T_alert
~~~

Nếu alert không ACK, **không ghi TTA bằng 0**; phải báo no-ACK/unowned critical. Nếu không biết thời điểm bắt đầu tác động, ghi phạm vi ước lượng và nguồn, không bịa mốc chính xác.

## 25. Postmortem không đổ lỗi: tìm điều kiện thay vì tìm người để trách

### 25.1. Các câu hỏi sau incident

1. Dịch vụ suy giảm thế nào và đo bằng SLI/giao dịch nào?
2. Điều gì trong Pod, rollout, scheduler, Service hoặc dependency gây lỗi trước?
3. Những tín hiệu nào đã đánh lạc hướng: `Running`, `Available`, `PVC Bound`, LB 503?
4. Dashboard/runbook có giúp responder **phân biệt nguyên nhân** hay chỉ hiển thị triệu chứng?
5. Controller/selector/resource requests/probe có cấu hình nào tạo failure mode?
6. Vì sao rollout được phép tiếp tục khi capacity/compatibility không đủ?
7. Có thiếu người nhận alert, thiếu chuyên môn hoặc cần relief khi incident kéo dài?
8. Quyết định nào giảm tác động và điều kiện nào khiến quyết định kém hiệu quả?
9. Sự cố có làm dữ liệu sai, backlog, traffic và redundancy suy giảm hay không?
10. Những thay đổi nào có thể được **tự động kiểm tra trước deploy** để ngăn lặp lại?

### 25.2. Hành động cải tiến có thể kiểm chứng

| Phát hiện | Cải tiến | Bằng chứng |
| --- | --- | --- |
| Service selector không khớp Pod template | Thêm kiểm tra contract labels/ports trong pipeline | Test triển khai tạo EndpointSlice đúng |
| Quota chặn rollout surge | Tính capacity headroom trước rollout, cảnh báo node pool | Diễn tập thiếu capacity mà không mất replica khỏe |
| Readiness probe chỉ trả 200 nhưng checkout lỗi | Cải thiện kiểm tra readiness phù hợp và synthetic riêng | Test dependency failure và traffic routing |
| Sự kiện scheduler thiếu lưu trữ lịch sử | Bổ sung event collection/metrics có quyền | Drill FailedScheduling có đầy đủ evidence |
| Stateful force-delete thiếu guardrail | Bổ sung runbook fencing và approval path | Drill partition ngăn dual writer |
| Không có người hỗ trợ khi Sev1 xuyên ca | Bổ sung relief/backup và handover | Drill IC/technical lead read-back |
| Rollback schema không tương thích | Kiểm tra backward compatibility và migration strategy | Test rollback giả lập không phá dữ liệu |

Người trực đưa ra quyết định trong bối cảnh áp lực và thông tin không đầy đủ. Postmortem nên mô tả **bối cảnh khiến lựa chọn đó có vẻ hợp lý vào thời điểm ấy**, rồi cải tiến hệ thống để quyết định an toàn trở nên dễ thực hiện hơn.

## 26. Bài tập tổng hợp: phân biệt scheduler, Pod và Service

### 26.1. Dữ liệu bài tập

Một đội vận hành Checkout API production trong Kubernetes nhận page lúc **10:05 ICT**. Dashboard cho thấy tỷ lệ checkout thành công giảm mạnh, HTTP 503 tăng. Các dữ kiện giả định:

- Deployment `checkout-api`: `DESIRED=8`, `UPDATED=5`, `READY=3`, `AVAILABLE=3`.
- Hai Pod mới ở `Pending` với event `Insufficient cpu`.
- Một Pod mới `CrashLoopBackOff`, logs lần chạy trước báo thiếu config key `PAYMENT_GATEWAY_MODE`.
- Ba Pod cũ vẫn Ready trên hai node ở AZ A.
- Service `checkout-api` chọn labels `app=checkout-api, track=stable`.
- Pod template bản mới lại đặt `track=canary`; các Pod cũ có `track=stable`.
- EndpointSlice của Service hiện có ba endpoint đủ điều kiện.
- Ingress có route tới Service nhưng LB ghi nhận 503 do backend capacity thấp trong giờ cao điểm.
- Database xử lý query bình thường ở thời điểm kiểm tra; queue retry đang tăng.
- Đội có một primary, backup, IC và chuyên gia Platform, App, Network.

### 26.2. Câu hỏi

1. Tại sao **`UPDATED=5`** không chứng minh năm Pod mới đều phục vụ?
2. Pod `Pending` đang mắc ở đâu? Vì sao restart container không giúp?
3. `CrashLoopBackOff` có thể giải thích bằng những bằng chứng nào?
4. Ba Pod cũ Ready có đủ để kết luận checkout ổn không?
5. Service selector tác động ra sao tới Pod canary?
6. EndpointSlice có ba endpoint phản ánh gì? Còn thiếu phép đo nào?
7. Nguyên nhân 503 gần nhất do ai phát, và cần kiểm tra bằng cách nào?
8. IC nên phân công những workstream nào để tránh thay đổi xung đột?
9. Có thể cân nhắc biện pháp nào để giảm tác động **mà không làm rỗng capacity**?
10. Tại sao không được sửa Service selector sang canary ngay?
11. Khi nào rollback bản mới có thể nguy hiểm?
12. Sau khi SLI tăng trở lại, những điều kiện nào còn phải xác minh trước khi đóng incident?
13. Nếu một node AZ A ngừng hoạt động trong lúc đang xử lý, đội phải kiểm tra gì?
14. Nếu database chưa có lỗi nhưng retry queue có thể tạo giao dịch trùng, ai phải tham gia xác minh?
15. Nêu hai bài test tự động nên thêm vào pipeline để lỗi tương tự ít lặp lại.

### 26.3. Gợi ý lời giải

**1.** `updatedReplicas` nói số replica theo Pod template mới; có thể Pending, chưa Ready hoặc CrashLoop. Cần đối chiếu `readyReplicas`, events và Pod conditions.

**2.** Scheduler không tìm đủ CPU allocatable đáp ứng requests theo điều kiện hiện tại. Restart Pod chưa được đặt không tạo thêm CPU; kiểm tra requests, node allocation, quota và autoscaling.

**3.** Đọc `logs --previous`, termination reason, Pod spec/config refs và diff version; ví dụ key môi trường thiếu. Cũng cần loại trừ probe/OOM/dependency trước khi quy hết về code.

**4.** Chưa. Ba Pod Ready có thể thiếu capacity cho peak traffic và readiness không chứng minh checkout end-to-end. Dùng SLI, synthetic và LB/DB metrics.

**5.** Selector `track=stable` không chọn Pod `track=canary`. Nếu những Pod stable không còn đủ, Service có ít endpoints dù có nhiều Pod canary Running/Ready.

**6.** Có ba endpoint được controller công bố là đủ điều kiện trong phạm vi Service. Chưa chứng minh LB→Pod TCP/TLS/HTTP và checkout transaction thành công; cần kiểm tra đường request.

**7.** Cần đọc LB/Ingress logs, status code source và request ID; không mặc định 503 từ app. Dữ kiện đề bài cho thấy LB thiếu backend capacity, nhưng vẫn cần xác minh nguyên nhân sâu hơn.

**8.** Platform phụ trách scheduling/capacity; App phụ trách config/rollout; Network phụ trách LB/Service endpoint path; Data/Payment owner kiểm tra retry/transaction; IC điều phối thay đổi, communications cập nhật khi cần.

**9.** Có thể tạm giới hạn rollout/giữ stable pods, tăng capacity hợp lệ, giải quyết config của bản mới hoặc áp dụng giảm tải có kiểm soát. Mọi thao tác có approval, operator, rollback và guardrail.

**10.** Pod canary có thể chưa qua kiểm chứng, thiếu config hoặc không tương thích schema. Sửa selector mù có thể chuyển 100% traffic sang backend lỗi.

**11.** Nếu schema/data/event format mới không backward-compatible; nếu rollback làm giảm replica khỏe; nếu root cause nằm ngoài version. Cần review compatibility và phương án.

**12.** Xác minh SLI, hành trình checkout, latency, queue, giao dịch trùng/mất, capacity/redundancy và thời gian ổn định theo policy. Các việc còn mở có owner.

**13.** Node/zone placement của ba Pod stable, capacity AZ khác, scheduler constraints, EndpointSlice, LB, backup/failover. Không force-delete stateful nếu có dữ liệu/volume.

**14.** Data/Payment owner và SME storage/database phù hợp; kiểm tra idempotency key, transaction status, retry/backlog và đối soát. `HTTP 200` chưa đủ.

**15.** Test Service selector khớp Pod labels/port và test rollout thiếu capacity/probe/config trong staging; bổ sung synthetic end-to-end, kiểm tra canary/rollback nếu kiến trúc hỗ trợ.

### 26.4. Tiêu chí đạt

Bài làm đạt khi người học:

- Phân biệt các lớp **Pod, rollout, scheduler, Service, Ingress/LB và data**.
- Không đánh đồng `Updated`, `Running`, `Ready`, `Available` với giao dịch khỏe.
- Có bằng chứng từ events, logs, Pod labels, EndpointSlice và request path.
- Đưa ra mitigation không phá dữ liệu, không tạo operator xung đột.
- Giữ Incident Command, escalation và coverage cho alert mới.
- Xác minh khôi phục **đúng nghiệp vụ và dữ liệu**, không dừng ở “Pod xanh”.

## 27. Checklist nhanh trước khi kết luận Kubernetes incident đã xử lý

### Bối cảnh và tác động

- [ ] Cluster/context, namespace, service và environment chính xác.
- [ ] Có alert/incident ID, timestamp, severity và responder ACK.
- [ ] SLI, synthetic và user journey thể hiện tác động.
- [ ] Đã phân biệt control plane với data plane, hiện trạng với nguyên nhân.
- [ ] Có IC/technical lead và người ghi timeline nếu mức tác động yêu cầu.

### Pod và workload

- [ ] Xem Pod phase, cột STATUS, Ready, ContainersReady, restarts và node/zone.
- [ ] `describe pod` và events được đọc, lưu đúng timestamp.
- [ ] Logs hiện tại/`--previous` được xem khi phù hợp.
- [ ] Probe, image, config refs, memory, CPU và dependency được đối chứng.
- [ ] Deployment desired/updated/ready/available được so sánh.
- [ ] Rollout history, Progressing/Available conditions và ReplicaSet được kiểm tra.
- [ ] StatefulSet/Job/DaemonSet được đánh giá theo semantics riêng.

### Scheduler, Service và networking

- [ ] Kiểm tra FailedScheduling, requests, quota, taints, node affinity và topology.
- [ ] HPA/node scaling, vùng node khỏe và capacity/quota được đánh giá.
- [ ] Service type, selector, ports/targetPort và Pod labels khớp chính xác.
- [ ] EndpointSlice có endpoints đủ điều kiện theo kiến trúc sử dụng.
- [ ] Ingress/Gateway/LB/DNS/TLS/network policy được kiểm tra theo request path.
- [ ] Không coi EndpointSlice/Pod Ready thay cho business transaction.

### An toàn và phục hồi

- [ ] Không force-delete/force-detach stateful resource trước khi fencing/quorum.
- [ ] Mọi thay đổi trạng thái có operator, quyền, approver, guardrail và rollback.
- [ ] Không xóa/restart hàng loạt Pod hoặc node khi chưa biết blast radius.
- [ ] Capacity và downstream được kiểm tra trước scale/traffic shift.
- [ ] SLI, data correctness, backlog, latency và redundancy được xác minh.
- [ ] Có owner cho open work, failback, truyền thông và postmortem.
- [ ] Nếu incident kéo dài qua ca, IC/responder có handover và backup còn nhận alert mới.
- [ ] Diễn tập và runbook được cập nhật từ các lỗi đã phát hiện, không đổ lỗi cá nhân.

## Tổng kết

Kiểm tra Pod, rollout, scheduler và dịch vụ trong Kubernetes là **đi từ trạng thái điều phối tới đường phục vụ thực**, không chỉ nhìn một bảng `kubectl get pods`. Một Pod có thể Running nhưng không Ready; một Deployment có thể Available dù trải nghiệm khách hàng vẫn lỗi; scheduler có thể làm đúng khi từ chối một Pod không đủ tài nguyên; Service có thể tồn tại nhưng không chọn được endpoint đủ điều kiện.

Quy trình đáng tin cậy là **xác minh tác động → đọc trạng thái mong muốn và quan sát → kiểm tra Pod/container → đối chiếu rollout/ReplicaSet → phân tích scheduler/capacity → xác minh Service/EndpointSlice/Ingress → chọn giảm thiểu có guardrail → kiểm tra SLI, dữ liệu và backlog → ghi nhận postmortem không đổ lỗi**. Khi được kết hợp với Incident Command, chuyển cấp đúng chuyên môn, bàn giao ca và diễn tập, đội vận hành có thể phục hồi dịch vụ Kubernetes an toàn mà không tạo thêm sự cố vì thao tác vào sai tầng.
