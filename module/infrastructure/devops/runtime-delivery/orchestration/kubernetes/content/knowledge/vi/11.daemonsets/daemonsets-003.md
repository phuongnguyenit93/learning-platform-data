# Ứng dụng thu thập log, giám sát hoặc hỗ trợ mạng và lưu trữ

Trong Kubernetes, nhiều ứng dụng cần chạy **một nhóm Pod để phục vụ người dùng**, nhưng cũng có những thành phần phải chạy **trên từng node phù hợp**: thu thập log container tại node, xuất metric hệ điều hành, thiết lập dataplane mạng hoặc hỗ trợ kubelet gắn volume. Những tác vụ theo node này là tình huống điển hình để sử dụng **DaemonSet**.

DaemonSet bảo đảm rằng trên mỗi **node đủ điều kiện** sẽ có Pod do nó quản lý theo Pod template đã khai báo. Khi node mới gia nhập cluster và đáp ứng điều kiện, controller tự tạo thêm Pod tương ứng; khi node bị loại bỏ, Pod liên quan không còn cần duy trì trên node ấy. Điều đó khác Deployment: Deployment hướng tới **một số lượng replica tổng** chứ không có mục tiêu mặc định “mỗi node một replica”.

Trong chương **DaemonSet** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, bài học liên hệ điều phối Pod với networking, lưu trữ, scheduling, RBAC, giám sát và khắc phục sự cố cluster. Mục tiêu không chỉ là biết lệnh tạo DaemonSet mà còn hiểu **vì sao chọn DaemonSet, cần cấp quyền gì và phải vận hành thế nào để không làm mất an toàn node**.

Sau bài học, bạn có thể:

- Giải thích cơ chế DaemonSet chạy Pod trên các node đủ điều kiện và phân biệt với Deployment, StatefulSet, Job.
- Nhận diện mô hình **log collector/agent**, **node monitoring exporter**, **CNI/network node agent** và **CSI storage node plugin**.
- Hiểu ý nghĩa `nodeSelector`, node affinity, taints/tolerations, tài nguyên CPU/RAM, quyền truy cập host và cấu hình cập nhật.
- Triển khai một DaemonSet minh họa **không cần hostPath, privileged hay quyền cluster-admin** để quan sát mỗi node có một Pod.
- Kiểm tra `DESIRED`, `CURRENT`, `READY`, `AVAILABLE`, Events, logs, rollout và nguyên nhân Pod không được chạy trên node mong đợi.
- Đánh giá khi nào thành phần hạ tầng cần DaemonSet, khi nào nên dùng mô hình tập trung hoặc workload controller khác.

## 1. Vì sao DaemonSet phù hợp với thành phần chạy theo node?

Giả sử cluster có bốn worker node, mỗi node tạo ra log của các container đang chạy. Nếu triển khai **một log collector duy nhất** dưới dạng Deployment, collector đó nằm trên một node bất kỳ; muốn đọc file log của ba node còn lại phải có cơ chế truy cập từ xa hoặc chia sẻ filesystem phức tạp. Ngược lại, log agent dạng DaemonSet chạy gần nơi log được tạo ra, đọc log cục bộ và gửi tới backend tập trung.

```mermaid
flowchart TB
    DS["DaemonSet: node-agent"] --> C["DaemonSet controller"]
    C --> N1["Node worker-a"]
    C --> N2["Node worker-b"]
    C --> N3["Node worker-c"]
    N1 --> P1["Pod agent-a"]
    N2 --> P2["Pod agent-b"]
    N3 --> P3["Pod agent-c"]
    P1 --> BACKEND["Backend log/metrics tập trung"]
    P2 --> BACKEND
    P3 --> BACKEND
```

Trong sơ đồ, controller tạo các Pod qua Kubernetes API, không trực tiếp chạy chúng trên node. Scheduler và kubelet xử lý những bước còn lại. **Không có cam kết mọi node trong cluster đều được chọn**: chỉ những node thỏa điều kiện selection, taint/toleration, khả năng scheduling và policy.

### 1.1. Chọn controller phù hợp

| Nhu cầu | Controller thường phù hợp | Lý do |
| --- | --- | --- |
| Ứng dụng API có 3–10 replica, chạy trên những node phù hợp | `Deployment` | Số replica là mục tiêu chính; scheduler được chọn node |
| Mỗi node Linux có một tác vụ đọc log host | `DaemonSet` | Số Pod biến thiên theo số node đủ điều kiện |
| Mỗi node cần agent quan sát tài nguyên node | `DaemonSet` | Cần phủ các node và lấy dữ liệu cục bộ |
| Mỗi node phải có plugin CNI/CSI tương thích | DaemonSet do nhà cung cấp/add-on quản lý, thường dùng | Khởi tạo chức năng node và phối hợp với kubelet/network runtime |
| Hệ quản trị log/metrics tập trung nhận dữ liệu từ nhiều agent | `Deployment` hoặc `StatefulSet` tùy kiến trúc | Backend không nhất thiết một Pod trên mỗi node |
| Tác vụ chạy một lần để khởi tạo/migrate dữ liệu | `Job` | Cần hoàn tất chứ không cần tồn tại liên tục trên từng node |
| Cơ sở dữ liệu cần identity và storage ổn định | `StatefulSet` | Không lấy node count làm số bản sao cơ sở dữ liệu |

Một DaemonSet có `spec.template` và Pod container giống các workload khác nhưng **không dùng `spec.replicas` để yêu cầu số Pod cố định**. Số lượng mục tiêu phụ thuộc tập node đủ điều kiện tại thời điểm controller reconcile.

### 1.2. DaemonSet “mỗi node” không có nghĩa tuyệt đối một Pod luôn Running

Tại một thời điểm, có thể có:

- Node mới vừa đăng ký nhưng Pod DaemonSet chưa được schedule hoặc chưa pull xong image.
- Node không phù hợp `nodeSelector`/affinity, có taint không được toleration hoặc thiếu tài nguyên.
- Pod đang bị thay thế trong rolling update, tạm thời có chênh lệch giữa số desired và ready.
- Node bị mất kết nối hoặc quá tải khiến kubelet không tạo được container.
- Pod “misscheduled” đang ở node không còn được DaemonSet xem là đủ điều kiện sau khi label/taint thay đổi.

Vì vậy, hãy quan sát các trường trạng thái thay vì nói “DaemonSet chắc chắn luôn có chính xác một Pod đang chạy trên mọi node”.

## 2. Cách DaemonSet xác định node và tạo Pod

Một DaemonSet bao gồm:

```text
DaemonSet
├── metadata.name / metadata.namespace
├── spec.selector                  ← Pod do DaemonSet quản lý
├── spec.template.metadata.labels  ← phải khớp selector
├── spec.template.spec             ← container, volume, service account,
│                                    nodeSelector, affinity, tolerations...
└── spec.updateStrategy            ← cách thay Pod khi template đổi
```

Kubernetes DaemonSet controller quan sát node và xác định node nào **nên có Pod**. Với cách hoạt động hiện đại, controller tạo Pod được ràng buộc đến node mục tiêu qua node affinity thích hợp, sau đó scheduler xét tính khả thi và gán Pod. Kubelet trên node chạy container.

### 2.1. Chọn node bằng label

Ví dụ chỉ chạy trên node Linux:

```yaml
spec:
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
```

`nodeSelector` là điều kiện **AND** đối với các key được liệt kê. Nếu node thiếu label hoặc có giá trị khác, nó không đáp ứng điều kiện. Cần kiểm tra label thật:

```bash
kubectl get nodes -L kubernetes.io/os
kubectl get nodes --show-labels
```

Trên cluster có Linux/Windows hoặc node pool khác nhau, việc chọn OS/pool giúp tránh chạy agent không tương thích. Với node pool do quản trị viên đặt nhãn:

```yaml
nodeSelector:
  kubernetes.io/os: linux
  workload.example.com/node-agent: "enabled"
```

Đây là **nhãn minh họa**: DaemonSet sẽ không chạy trên node nào nếu nhãn `workload.example.com/node-agent` chưa được tạo đúng trong cluster. Không tự gắn nhãn node hệ thống khi chưa có quyền và quy trình thay đổi.

### 2.2. Node affinity cho điều kiện linh hoạt

Nếu cần chọn nhiều nhóm node, dùng `nodeAffinity`:

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/os
              operator: In
              values: ["linux"]
```

Đây là **mảnh Pod spec**, không phải một manifest độc lập. `requiredDuringSchedulingIgnoredDuringExecution` là ràng buộc khi scheduling; nếu label node thay đổi sau khi Pod đã chạy, Pod không nhất thiết bị kubelet đuổi ngay chỉ vì không còn khớp điều kiện scheduling cũ. DaemonSet controller có thể điều chỉnh Pod để phản ánh tập node mong muốn.

Không nên gán thêm `spec.nodeName` thủ công cho các Pod DaemonSet trong template. Để controller và scheduler thực hiện ràng buộc node đúng cơ chế; tự điều khiển nodeName có thể làm mất ý nghĩa per-node của DaemonSet.

### 2.3. Taints và tolerations

Node có thể mang **taint** yêu cầu Pod phải có **toleration** tương ứng mới được schedule. Điều này thường gặp ở control-plane node, node chuyên dụng và các node có điều kiện sức khỏe đặc biệt.

Ví dụ một toleration **minh họa** để chấp nhận taint `dedicated=observability:NoSchedule`:

```yaml
tolerations:
  - key: dedicated
    operator: Equal
    value: observability
    effect: NoSchedule
```

Toleration **cho phép** Pod vượt qua một rào cản taint nhưng **không ép** scheduler chọn đúng node ấy. Muốn chỉ chạy trên node chuyên dụng, thường cần thêm nodeSelector/affinity phù hợp.

Kubernetes tự bổ sung **một số toleration đặc biệt** cho Pod do DaemonSet quản lý nhằm phù hợp với tình trạng node, ví dụ các điều kiện not-ready/unreachable hoặc áp lực tài nguyên theo quy tắc DaemonSet. Nhưng không nên suy ra DaemonSet tự toleration **mọi** taint tổ chức đặt ra. Với taint control-plane hoặc taint nghiệp vụ, hãy kiểm tra manifest thực tế và policy của cluster.

**Cảnh báo:** cấu hình toleration quá rộng, ví dụ `operator: Exists` cho mọi taint, có thể khiến Pod xâm nhập node nhạy cảm hoặc gây tải lên control-plane. Chỉ cấp toleration khi agent thật sự cần và được quản trị viên phê duyệt.

### 2.4. Requests/limits vẫn quan trọng

Giả sử log agent dùng `requests.cpu: 100m` và `requests.memory: 100Mi`. Cluster có 100 node đủ điều kiện sẽ cần ngân sách tổng khoảng **10 vCPU requests và 10.000 MiB memory requests**, chưa kể overhead. Đây là **phép nhân logic từ thông số minh họa**, không phải mức sử dụng thực tế.

Một yêu cầu nhỏ trên một Pod có thể thành chi phí lớn khi nhân theo số node. Khi DaemonSet được cập nhật, surge hoặc restart cũng có thể tạo đỉnh tải. Kiểm tra QoS, quota, priority, scheduler và số lượng node trước khi triển khai agent diện rộng.

## 3. Ứng dụng 1: thu thập log container và log node

### 3.1. Vì sao log collector thường chạy dưới dạng DaemonSet?

Trong nhiều cấu hình Kubernetes Linux, kubelet và container runtime ghi log stdout/stderr container thành các file ở node. Các đường dẫn thường gặp:

- `/var/log/pods/...`: nơi lưu log theo Pod/container trong nhiều bản phân phối.
- `/var/log/containers/...`: các đường dẫn/symlink thuận tiện để tìm log container theo namespace, Pod và container.
- Journal hoặc log hệ thống khác có thể cần cách đọc riêng, tùy OS/runtime/phân phối.

Một log agent có thể cần đọc những nguồn này **cục bộ trên từng node**, giải mã định dạng CRI, gắn metadata Kubernetes, lọc dữ liệu nhạy cảm rồi gửi tới backend lưu trữ/phân tích.

```mermaid
flowchart LR
    subgraph NODE["Mỗi node đủ điều kiện"]
      APP["Pod ứng dụng stdout/stderr"] --> CRI["Container runtime + kubelet"]
      CRI --> FILE["File log container / log node"]
      FILE --> AGENT["Log collector Pod (DaemonSet)"]
    end
    AGENT --> QUEUE["Buffer / retry / backpressure"]
    QUEUE --> STORE["Backend logs tập trung"]
    STORE --> OBS["Search, alert, audit, troubleshooting"]
```

Một số triển khai agent phổ biến có thể sử dụng **Fluent Bit**, **Vector**, **OpenTelemetry Collector** (trong chế độ phù hợp) hoặc thành phần của nhà cung cấp quan sát. Việc lựa chọn phụ thuộc hệ thống đích, giao thức, chuẩn log, cách quản lý buffer và khả năng xử lý mất mạng.

**Không phải mọi nguồn log đều nằm dưới `/var/log/containers`.** Ứng dụng có thể tự ghi file vào volume khác, Windows node có đường dẫn/định dạng khác, và một số thành phần hệ thống ghi journald hoặc nguồn riêng. Cần xác nhận node OS/runtime và phương án thu thập thực tế.

### 3.2. Cách cấp quyền đọc log ở host

Một collector đọc file host thường cần mount thư mục node theo cơ chế `hostPath`. Ví dụ **chỉ minh họa một phần Pod spec**, không phải DaemonSet sẵn sàng triển khai:

```yaml
spec:
  containers:
    - name: log-agent
      image: registry.example.com/observability/log-agent:1.0.0
      volumeMounts:
        - name: host-logs
          mountPath: /host/var/log
          readOnly: true
  volumes:
    - name: host-logs
      hostPath:
        path: /var/log
        type: Directory
```

Image trên là **placeholder**. Agent thực tế phải được cấu hình để đọc đúng path đã mount, theo symlink, giải mã log, lưu vị trí đọc (offset) và xuất log tới đích. `readOnly: true` giảm rủi ro ghi nhầm vào thư mục log host nhưng **không xóa bỏ rủi ro đọc dữ liệu nhạy cảm** hoặc lộ thông tin từ node.

Phạm vi an toàn cần cân nhắc:

- `hostPath` làm lộ một phần filesystem node; nhiều cluster áp dụng Pod Security Admission hoặc policy chặn loại mount này.
- Container user cần **được phép đọc** file host; không mặc định bắt buộc `privileged: true`. Hãy dùng mức quyền thấp nhất thực sự cần.
- Nếu agent làm giàu metadata bằng cách gọi Kubernetes API, nó thường cần ServiceAccount và RBAC `get/list/watch` đối với những resource thực sự sử dụng. Cấp quyền đọc Pod toàn cluster có thể nhạy cảm; cần đánh giá và giới hạn.
- Log có thể chứa token, email, IP người dùng hoặc dữ liệu nghiệp vụ. Thiết kế masking, retention, access control, mã hóa TLS và audit cho pipeline.
- Log rotation, file bị cắt và sự cố backend cần cách lưu offset/buffer để tránh mất log hoặc gửi trùng.

### 3.3. Những chỉ số vận hành log agent

| Chỉ số | Ý nghĩa |
| --- | --- |
| Số node có agent Ready / số node đủ điều kiện | Có vùng nào chưa thu thập log? |
| Input records/bytes mỗi giây | Lượng log đến agent |
| Output success/retry/drop | Backend nhận dữ liệu ổn định hay có mất dữ liệu? |
| Buffer size, backlog, queue lag | Có nghẽn do downstream hoặc disk chậm? |
| CPU/memory agent, restartCount | Agent có bị OOMKilled hay lặp lại restart? |
| Độ trễ từ khi log sinh ra đến khi tìm thấy ở backend | Chất lượng pipeline quan sát |
| Tỷ lệ log thiếu metadata/parse lỗi | Có thay đổi định dạng CRI/app sau nâng cấp? |

Một Pod log agent Ready chỉ chứng minh probe của agent thành công theo cấu hình; **không bảo đảm 100% log đã tới backend**. Phải quan sát cả lưu lượng đầu vào, đầu ra và quá trình retry.

## 4. Ứng dụng 2: giám sát node và tài nguyên hệ thống

### 4.1. Node exporter hoặc node monitoring agent

Các thông số như CPU, RAM, filesystem, disk I/O, network interface hoặc kernel pressure gắn chặt với **node**. Vì vậy, một agent/exporter trên mỗi node là mô hình hợp lý.

Ví dụ, **Prometheus Node Exporter** thường được cài dưới dạng DaemonSet trong nhiều hệ thống. Agent có thể cần đọc `/proc`, `/sys` hoặc filesystem node thông qua mount và quyền thích hợp, sau đó xuất metric qua HTTP để Prometheus scrape. Một exporter riêng cho GPU hoặc thiết bị cũng có thể chạy theo node/pool tương ứng.

```text
Node A: exporter ─┐
Node B: exporter ─┼──> Prometheus/metrics backend ──> Dashboard + alert
Node C: exporter ─┘
```

DaemonSet giải quyết phần **có exporter trên các node cần quan sát**; việc scrape, lưu metric, biểu đồ và alert thường do hệ thống giám sát khác đảm nhiệm. Nếu exporter không thể truy cập các interface node mà nó cần, Pod vẫn có thể Running nhưng metric không đầy đủ.

### 4.2. Phân biệt các thành phần quan sát

| Thành phần | Mô hình triển khai phổ biến | Dữ liệu chính |
| --- | --- | --- |
| Node exporter/host metric agent | DaemonSet | CPU/RAM/disk/network của từng node |
| Log collector theo node | DaemonSet | Log file trên node, stdout/stderr Pod |
| OpenTelemetry Collector | DaemonSet, Deployment hoặc kết hợp | Telemetry từ node, Pod, app tùy receiver/pipeline |
| `kube-state-metrics` | Thường Deployment | Trạng thái tài nguyên Kubernetes từ API server |
| Prometheus server/remote write gateway | Thường StatefulSet/Deployment tùy nền tảng | Thu thập, lưu, truy vấn hoặc chuyển tiếp metric |
| Metrics Server | Thường Deployment | Resource metric phục vụ `kubectl top`/các API liên quan |

Đừng nhầm **node metrics** với **trạng thái object API**. Muốn biết tỷ lệ Pod Pending trên toàn cluster, một hệ thống đọc Kubernetes API như kube-state-metrics có thể phù hợp; không nhất thiết cần một Pod đọc cùng dữ liệu API trên từng node.

### 4.3. Quy hoạch scrape và network

Một node exporter có thể lắng nghe trên cổng riêng. Nếu dùng `hostNetwork: true`, Pod chia sẻ network namespace của node và có nguy cơ xung đột cổng với tiến trình host; nếu không cần, hãy cân nhắc Pod network thông thường cùng phương án Service discovery.

Việc mở cổng metric cần kiểm soát **ai có thể truy cập**. Metric có thể để lộ tên host, filesystem, interface, phiên bản kernel hoặc topology. Dùng network policy, TLS/auth hoặc hạn chế đường scrape theo khả năng exporter và nền tảng thực tế.

## 5. Ứng dụng 3: hỗ trợ mạng trên từng node

### 5.1. CNI node agent và dataplane

Container Network Interface (CNI) là chuẩn/khuôn khổ tích hợp để runtime phối hợp thiết lập mạng cho Pod. Một số giải pháp mạng Kubernetes triển khai **node agent dạng DaemonSet** nhằm:

- Thiết lập hoặc duy trì thành phần dataplane/route/overlay trên mỗi node.
- Phối hợp cấu hình interface, địa chỉ IP, policy, eBPF/iptables hoặc đường dẫn gói tin tùy sản phẩm.
- Báo metric/trạng thái và xử lý cấu hình mạng mà các Pod trên node sử dụng.

Nhiều CNI cần quyền host hoặc mount đặc biệt và phải hoạt động sớm để Pod networking vận hành. Cách cài đặt thực tế **phụ thuộc từng CNI**: không phải mọi CNI đều có cùng DaemonSet, mount, capability hoặc phương án nâng cấp.

### 5.2. Các thành phần khác dễ bị nhầm

- `kube-proxy` **thường** được triển khai dưới dạng DaemonSet trên một số cluster; nhưng một số dataplane thay thế cơ chế kube-proxy và không cần Pod này. Đừng kết luận cluster lỗi chỉ vì không thấy `kube-proxy`.
- `CoreDNS` thường chạy dưới dạng Deployment/ReplicaSet để cung cấp DNS cluster, **không mặc định** mỗi node một replica.
- Ingress/Gateway data plane có thể chạy Deployment, DaemonSet hoặc dạng do nhà cung cấp quản lý tùy mục đích; cần phân biệt **nút nhận traffic** và **node network plugin**.
- NetworkPolicy là **resource khai báo chính sách**, việc thực thi phụ thuộc CNI/dataplane, không phải cứ tạo NetworkPolicy là lập tức có một DaemonSet mới.

**Cảnh báo vận hành:** Không xóa, scale, thay image hoặc sửa toleration của DaemonSet CNI/kube-proxy trên cluster production để “thử bài”. Sai sót có thể khiến Pod mới không nhận mạng hoặc làm mất kết nối trên nhiều node, gây khó cho cả công cụ phục hồi.

## 6. Ứng dụng 4: hỗ trợ lưu trữ trên từng node

### 6.1. CSI node plugin và CSI controller

Container Storage Interface (CSI) là cơ chế tích hợp storage driver với Kubernetes. Nhiều CSI driver tách:

1. **Node plugin**: chạy trên mỗi node cần sử dụng volume, thường dưới dạng **DaemonSet**; phối hợp với kubelet để chuẩn bị/mount/unmount volume trên node.
2. **Controller plugin**: chạy tập trung, thường dưới dạng **Deployment** với sidecar thích hợp; xử lý những thao tác như provision, attach/detach hoặc snapshot tùy khả năng driver.

```mermaid
flowchart LR
    PVC["PVC trong namespace"] --> PV["PV cấp cluster"]
    PV --> CSI["CSI controller components"]
    CSI --> STORAGE["Storage backend"]
    POD["Pod ứng dụng"] --> K["Kubelet trên node"]
    K --> NODE["CSI node plugin (DaemonSet Pod trên node)"]
    NODE --> STORAGE
```

Sơ đồ minh họa vai trò; các API và trình tự attach/mount phụ thuộc driver, loại volume và plugin sidecar. Không phải mọi CSI driver đều có controller plugin với đầy đủ chức năng giống nhau.

### 6.2. Vì sao plugin cần chạy theo node?

Kubelet trên node phải có một endpoint cục bộ hoặc cơ chế tương ứng để giao tiếp với driver khi một Pod dùng PVC được schedule tới node đó. DaemonSet giúp triển khai plugin trên những node thuộc phạm vi mà driver hỗ trợ.

Một số CSI node plugin có thể cần:

- Mount socket và thư mục kubelet (ví dụ dưới `/var/lib/kubelet`) hoặc đường dẫn cài driver trên node.
- Chạy với quyền host/capability cao để thực hiện mount filesystem hoặc thao tác thiết bị.
- Toleration/affinity cho đúng node pool, và phối hợp chặt với scheduler, topology/zone và storage backend.
- Quy trình cập nhật có thứ tự để không làm gián đoạn các Pod đang gắn volume.

Không có manifest CSI node plugin “an toàn chung” để copy/paste cho mọi driver. Hãy dùng phương pháp cài đặt chính thức của storage provider và kiểm tra release note tương thích phiên bản kubelet/driver.

### 6.3. Liên hệ với lỗi storage

Nếu Pod ứng dụng bị kẹt ở `ContainerCreating` hoặc Events có thông báo kiểu `MountVolume.SetUp failed`, một khả năng là CSI node plugin hoặc backend lưu trữ không sẵn sàng. Tuy nhiên, cũng có thể do PVC chưa bind, permission, node/zone topology, access mode hoặc lỗi backend.

Điều tra theo thứ tự:

```bash
# Các lệnh là mẫu; thay namespace và resource thật
kubectl get pvc -A
kubectl get pv
kubectl get storageclasses
kubectl get csidrivers
kubectl get csinodes

# Lấy DaemonSet có thật theo quyền truy cập của bạn
kubectl get daemonsets -A
```

Việc `csidrivers`/`csinodes` xuất hiện không chứng minh một volume cụ thể mount thành công. Cần xem Events của Pod/PVC và log các component CSI tương ứng. Không khởi động lại một DaemonSet storage trên diện rộng khi chưa hiểu tác động.

## 7. Bảo mật: DaemonSet hạ tầng có quyền rất nhạy cảm

Những Pod quản lý mạng, lưu trữ hoặc thu thập log có thể tiếp xúc với dữ liệu nhiều workload, filesystem host hoặc API Kubernetes. **DaemonSet không mặc định có quyền cao**; chính những yêu cầu của agent khiến người vận hành dễ cấp quyền quá rộng.

| Cấu hình | Khi có thể cần | Rủi ro nếu áp dụng bừa |
| --- | --- | --- |
| `hostPath` | Đọc log node, mount thiết bị/socket driver | Lộ filesystem node hoặc ảnh hưởng dữ liệu host |
| `privileged: true` | Một số CNI/CSI tác vụ thao tác kernel/device yêu cầu | Vượt ranh giới cách ly container, tăng blast radius |
| `hostNetwork: true` | Một số node agent cần giao tiếp trực tiếp network namespace host | Xung đột cổng, tăng quyền tiếp xúc network host |
| `hostPID: true` | Một số công cụ điều tra/monitoring tiến trình host | Thấy tiến trình của host và Pod khác |
| `ServiceAccount` + `ClusterRole` | Enrich metadata log hoặc điều khiển tài nguyên theo API | Quyền API có thể áp dụng toàn cluster; dễ lộ thông tin |
| `tolerations` rộng | Agent hệ thống cần chạy cả trên node đặc biệt | Bỏ qua phân vùng node, ảnh hưởng control-plane |
| `readOnlyRootFilesystem`, capability drop, seccomp | Agent không cần ghi/capability cao | Tăng an toàn, nhưng phải tương thích hành vi agent |

### 7.1. Nguyên tắc giảm quyền

1. Xác định **chính xác nguồn dữ liệu/công việc** agent cần: log files, metric host hay API Kubernetes.
2. Mount **đúng thư mục cần thiết**, ưu tiên `readOnly: true`; không mount toàn bộ `/` của host vì tiện.
3. Nếu cần ghi buffer/checkpoint, dùng volume riêng với quyền phù hợp thay vì mở quyền ghi vào log host.
4. Dùng ServiceAccount chuyên dụng, `automountServiceAccountToken: false` khi agent không cần gọi Kubernetes API; nếu cần API, cấp RBAC tối thiểu.
5. Ưu tiên non-root, bỏ capability, seccomp `RuntimeDefault` và không cho privilege escalation khi image/driver hỗ trợ. Với CSI/CNI bắt buộc cần quyền đặc biệt, tài liệu hóa lý do và áp dụng policy cho đúng namespace.
6. Giới hạn egress tới backend được phép, dùng TLS/mTLS, quản lý Secret an toàn; tránh in token vào log.
7. Kiểm tra Pod Security Admission, admission policy và phạm vi cho phép trước khi triển khai host access; không vô hiệu hóa policy cluster chỉ để chạy một agent thử nghiệm.

### 7.2. Quản trị DaemonSet hệ thống

Phần lớn component mạng và lưu trữ quan trọng nằm ở namespace hệ thống như `kube-system` hoặc namespace add-on chuyên biệt. Không nên coi đó là khu vực thực hành. Một lần rollout lỗi có thể tác động lên **mọi node**, không chỉ một ứng dụng.

Khi nâng cấp CNI/CSI, cần kiểm tra compatibility matrix, loại node, chính sách update, khả năng phục hồi, health metrics và quy trình rollback của nhà cung cấp. Triển khai theo nhóm node thử nghiệm/canary node pool nếu công cụ/hệ thống hỗ trợ, thay vì đổi đồng thời toàn cluster mà không có biện pháp giảm rủi ro.

## 8. Cập nhật DaemonSet và giữ dịch vụ ổn định

Thay `spec.template` của DaemonSet, ví dụ image, env, resource requests hoặc volume mounts, có thể tạo revision mới và khiến Pod trên các node được cập nhật.

### 8.1. `RollingUpdate` và `OnDelete`

| `spec.updateStrategy.type` | Hành vi | Điểm cần lưu ý |
| --- | --- | --- |
| `RollingUpdate` | Controller lần lượt thay Pod trên các node theo budget cập nhật | Theo dõi `maxUnavailable`, khả năng Ready và ảnh hưởng từng node |
| `OnDelete` | Không tự thay Pod cũ khi template đổi; Pod mới theo template mới xuất hiện khi Pod cũ bị xóa/thay thế | Cần quy trình thay Pod rõ ràng; có thể tồn tại phiên bản không đồng nhất một thời gian |

Ví dụ cấu hình RollingUpdate đơn giản:

```yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
```

`maxUnavailable: 1` giới hạn số DaemonSet Pod không sẵn sàng do quá trình update theo điều kiện controller, với mục tiêu chỉ một node bị gián đoạn tại mỗi bước phù hợp. Với agent hạ tầng, điều này giúp giảm nguy cơ cập nhật lỗi lan rộng. Tuy nhiên node vẫn có thể bị lỗi độc lập, Pod bị evict hoặc thiếu capacity; giới hạn **không bảo đảm mọi thời điểm chỉ có đúng một Pod trên toàn cụm gặp sự cố**.

Một số phiên bản Kubernetes hỗ trợ `maxSurge` cho DaemonSet RollingUpdate để tạo Pod mới trước khi dừng Pod cũ trong điều kiện cho phép. Nhưng khi cùng chạy hai instance trên một node, agent có thể gặp **xung đột host port, socket, device hoặc lock** và gây thu thập trùng. Không bật surge cho CNI/CSI/log collector nếu chưa chứng minh tính tương thích; tra schema của cluster và hướng dẫn vendor.

### 8.2. Kiểm soát tài nguyên và khôi phục

- Cần tính tổng requests/limits theo **số node đủ điều kiện**, kể cả khi autoscaler thêm node mới.
- Agent network/storage có thể là dependency để Pod ứng dụng khởi chạy; sự cố agent có thể phát sinh lỗi scheduling/runtime trên nhiều workload.
- DaemonSet thường duy trì Pod trên node lâu dài; liveness quá nhạy gây restart liên tục có thể dẫn tới mất log hoặc dataplane chập chờn.
- `OnDelete` không có nghĩa workload không thể restart: kubelet vẫn có thể restart container nếu process lỗi và Pod restart policy cho phép.

Lệnh theo dõi:

```bash
kubectl -n node-agent-lab rollout status daemonset/node-heartbeat --timeout=180s
kubectl -n node-agent-lab rollout history daemonset/node-heartbeat
kubectl -n node-agent-lab describe daemonset node-heartbeat
```

Các lệnh trên áp dụng sau khi tạo DaemonSet lab ở phần tiếp theo; không áp dụng nguyên văn lên DaemonSet hệ thống của production.

## 9. Thực hành DaemonSet an toàn: mỗi node một Pod ghi heartbeat

Mục tiêu bài lab là **quan sát cơ chế per-node mà không cần chạm vào file host, mạng hoặc storage**. Thay vì chạy agent thực sự, Pod sẽ in tên node và Pod vào log định kỳ. Nhờ vậy, bạn có thể kiểm tra DaemonSet controller, selection, số replica mục tiêu, rollout và cách thu thập log từ Pod.

**Điều kiện:** cluster học tập có `kubectl`, ít nhất một node Linux có thể chạy Pod, quyền tạo namespace/DaemonSet/Pod và quyền đọc logs, node có thể kéo image `busybox:1.36`. Trên cluster nhiều node, kết quả phụ thuộc label, taint, resource capacity và policy thực tế. Không yêu cầu `hostPath`, `hostNetwork` hoặc `privileged`.

### 9.1. Tạo namespace và xem node

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -L kubernetes.io/os

kubectl create namespace node-agent-lab
kubectl auth can-i create daemonsets.apps -n node-agent-lab
kubectl auth can-i list pods -n node-agent-lab
kubectl auth can-i get pods/log -n node-agent-lab
```

Nếu tên namespace đã tồn tại và thuộc người khác, chọn một namespace mới mà bạn được phép sử dụng, rồi thay nhất quán trong mọi lệnh. Không thử trên namespace add-on hệ thống.

### 9.2. Lưu manifest thành `node-heartbeat.yaml`

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-heartbeat
  labels:
    app: node-heartbeat
spec:
  selector:
    matchLabels:
      app: node-heartbeat
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: node-heartbeat
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: heartbeat
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "agent=heartbeat node=$NODE_NAME pod=$POD_NAME namespace=$POD_NAMESPACE"
                sleep 60
              done
          env:
            - name: NODE_NAME
              valueFrom:
                fieldRef:
                  fieldPath: spec.nodeName
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

Giải thích:

1. `spec.selector.matchLabels` và `spec.template.metadata.labels` cùng là `app: node-heartbeat`, để DaemonSet nhận diện Pod do nó quản lý.
2. `nodeSelector` chỉ chọn node có nhãn `kubernetes.io/os=linux`; node khác OS không được nhắm tới.
3. Không đặt `replicas`; số Pod được xác định từ số node phù hợp.
4. `NODE_NAME` sử dụng **Downward API** `spec.nodeName`; `POD_NAME`/`POD_NAMESPACE` lấy metadata tại runtime.
5. Script chỉ in thông tin vô hại ra stdout và sleep; không cần gọi Kubernetes API. Vì vậy `automountServiceAccountToken: false` phù hợp.
6. Container chạy non-root, không cho privilege escalation, root filesystem read-only và bỏ Linux capabilities; đây là lựa chọn phòng thủ cho agent mẫu. Không áp dụng cứng các setting này cho CNI/CSI thực tế nếu chúng cần thao tác kernel/host.
7. Mức CPU/RAM request thấp để phục vụ lab, **không đại diện** mức tài nguyên đủ cho log collector/monitoring production.

### 9.3. Dry-run, áp dụng và chờ đồng bộ

```bash
# Kiểm tra schema/admission mà không ghi DaemonSet
kubectl -n node-agent-lab apply --dry-run=server -f node-heartbeat.yaml

# Tạo DaemonSet
kubectl -n node-agent-lab apply -f node-heartbeat.yaml

# Chờ các Pod mục tiêu sẵn sàng hoặc nhận thông báo timeout
kubectl -n node-agent-lab rollout status daemonset/node-heartbeat --timeout=180s

# Xem DaemonSet và Pod theo node
kubectl -n node-agent-lab get daemonset node-heartbeat -o wide
kubectl -n node-agent-lab get pods -l app=node-heartbeat -o wide
```

Đầu ra `kubectl get daemonset` thường có các cột như:

```text
NAME             DESIRED   CURRENT   READY   UP-TO-DATE   AVAILABLE   NODE SELECTOR
node-heartbeat   3         3         3       3            3           kubernetes.io/os=linux
```

Đây **chỉ là ví dụ giả định cluster có ba node Linux đủ điều kiện**, không phải kết quả đã thực thi. Nếu cluster chỉ có một node phù hợp, mục tiêu có thể là một Pod. Nếu control-plane node có taint không được toleration hoặc node thiếu CPU/RAM, có thể số Pod Ready thấp hơn số node Linux bạn nhìn thấy.

### 9.4. Xem log agent trên các node

```bash
# Các Pod cùng app, thêm tiền tố để phân biệt nguồn
kubectl -n node-agent-lab logs \
  -l app=node-heartbeat \
  --all-containers=true --prefix=true --tail=5

# Kiểm tra Pod đang chạy ở node nào
kubectl -n node-agent-lab get pods -l app=node-heartbeat -o wide

# Xem Events và trạng thái controller
kubectl -n node-agent-lab describe daemonset node-heartbeat
kubectl -n node-agent-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Mỗi Pod thông thường in dòng dạng:

```text
agent=heartbeat node=worker-a pod=node-heartbeat-xxxxx namespace=node-agent-lab
```

Tên node và Pod là **dữ liệu minh họa**. Với nhiều node, có thể thấy nhiều dòng có `NODE_NAME` khác nhau. **DaemonSet chỉ bảo đảm vị trí triển khai, không tự gom log**: lệnh `kubectl logs -l` là cách người học truy vấn nhiều Pod; production cần một pipeline thu thập và lưu trữ log có backpressure/retention phù hợp.

### 9.5. Thay Pod template và quan sát RollingUpdate

Thay đổi biến môi trường là một cách tạo template revision mới mà không đòi quyền host:

```bash
kubectl -n node-agent-lab set env daemonset/node-heartbeat AGENT_RELEASE=v2
kubectl -n node-agent-lab rollout status daemonset/node-heartbeat --timeout=180s

kubectl -n node-agent-lab rollout history daemonset/node-heartbeat
kubectl -n node-agent-lab get pods -l app=node-heartbeat -o wide
kubectl -n node-agent-lab describe daemonset node-heartbeat
```

DaemonSet controller sẽ triển khai template mới theo `RollingUpdate` và `maxUnavailable` nếu thay đổi được chấp nhận. Pod có thể được thay thế trên từng node; **không phải** bản thân container trong một Pod cũ tự nhận environment mới. Các agent production cần thêm quy trình drain/checkpoint, đo tác động và hướng dẫn rollback.

Nếu phiên bản mới gặp vấn đề, sau khi kiểm tra lịch sử còn giữ và có quyền phù hợp, có thể cân nhắc:

```bash
kubectl -n node-agent-lab rollout undo daemonset/node-heartbeat
kubectl -n node-agent-lab rollout status daemonset/node-heartbeat --timeout=180s
```

Lệnh undo khôi phục Pod template lịch sử khi có thể; không hoàn tác dữ liệu log đã gửi hoặc thay đổi ở backend bên ngoài cluster.

### 9.6. Dọn dẹp đúng phạm vi lab

```bash
kubectl -n node-agent-lab delete daemonset node-heartbeat
```

Chỉ xóa namespace khi **chính bạn tạo riêng** và đã xác nhận không chứa tài nguyên/dữ liệu của người khác:

```bash
kubectl delete namespace node-agent-lab
```

Nếu cluster còn Pod ở trạng thái Terminating, kiểm tra kubelet/node và finalizer trước khi nghĩ tới giải pháp cưỡng bức; đừng xóa bừa tài nguyên node.

## 10. Đọc status DaemonSet để nhận biết mức độ phủ node

Để phân tích tình trạng DaemonSet, xem:

```bash
kubectl -n node-agent-lab get daemonset node-heartbeat -o yaml
kubectl -n node-agent-lab describe daemonset node-heartbeat
kubectl -n node-agent-lab get pods -l app=node-heartbeat -o wide
```

Các trường thường quan trọng:

| Trường trong `status` | Ý nghĩa |
| --- | --- |
| `desiredNumberScheduled` | Số node nên chạy Pod DaemonSet theo điều kiện hiện tại |
| `currentNumberScheduled` | Số node đang có ít nhất một Pod DaemonSet phù hợp |
| `numberReady` | Số node có Pod DaemonSet Ready |
| `numberAvailable` | Số node có Pod DaemonSet Available theo cơ chế kiểm tra thời gian Ready/available |
| `updatedNumberScheduled` | Số node đã có Pod theo Pod template mới |
| `numberUnavailable` | Số node nên có Pod nhưng chưa có Pod Available |
| `numberMisscheduled` | Số node có Pod DaemonSet trong khi node đó hiện không thuộc tập được chọn |
| `observedGeneration` | Generation của DaemonSet đã được controller quan sát |

**Ví dụ:** `desiredNumberScheduled=6`, `currentNumberScheduled=6`, `numberReady=4` nghĩa là controller đã có Pod trên sáu node phù hợp, nhưng **chỉ bốn node Ready**. Vấn đề có thể ở image pull, kubelet, thiếu config/Secret, probe, tài nguyên node hoặc crash; xem Pods/Events theo node thay vì chỉ tăng một tham số.

`numberMisscheduled` khác với “Pod bị scheduling sai do bug” theo nghĩa đơn giản: label/taint node có thể đã đổi sau khi Pod chạy, dẫn đến node không còn được chọn. Cần điều tra vì sao kỳ vọng scheduling thay đổi trước khi xóa Pod.

## 11. Sự cố thường gặp với log, metric, mạng và lưu trữ

| Triệu chứng | Nguyên nhân khả dĩ | Bước điều tra |
| --- | --- | --- |
| DaemonSet có `DESIRED` thấp hơn số node | `nodeSelector`, affinity, OS/architecture, taints hoặc node không đủ điều kiện | So label/taint các node với Pod template và tolerations |
| `DESIRED` bằng N nhưng `READY` thấp hơn N | Pod Pending/CrashLoopBackOff/ImagePullBackOff/NotReady | `get pods -o wide`, `describe pod`, Events, logs |
| Pod không được đặt lên control-plane node | Taint control-plane hoặc nodeSelector không khớp | `kubectl describe node`, tolerations; không cấp wildcard tùy tiện |
| DaemonSet log agent Ready nhưng backend thiếu log | Không đọc đúng hostPath, rotation, permission, queue/drop/backend TLS | Input/output agent metrics, logs, đường mount và backend |
| Log trùng lặp sau restart | Offset/checkpoint không bền vững, retry at-least-once, nhiều collector đọc cùng file | Kiểm tra position state, dedup, sink retry policy |
| Agent log OOMKilled | Buffer quá lớn, backpressure, log volume tăng | `describe pod`, memory, queue và flush rate |
| Node exporter không có metric host | Thiếu mount namespace/permission hoặc port scrape lỗi | Kiểm tra exporter logs, metrics endpoint, scrape targets |
| Monitoring tập trung không thấy node mới | DaemonSet Pod chưa sẵn sàng hoặc service discovery/scrape config không cập nhật | So `desiredNumberScheduled` với scrape targets |
| Pod mới mất kết nối mạng | CNI agent lỗi, node networking hoặc API/network policy | Events của Pod, CNI DaemonSet, kubelet/node condition |
| Pod kẹt `ContainerCreating` với `MountVolume` | CSI node agent, PVC/PV, topology hoặc backend storage | Events của Pod/PVC, CSI nodes/driver, node plugin logs |
| RollingUpdate DaemonSet đứng | Pod mới không Ready hoặc không đủ resource/node constraints | `rollout status`, `describe ds`, Events, node capacity |
| DaemonSet không thay Pod sau sửa template | `updateStrategy.type: OnDelete` hoặc controller chưa hội tụ | Kiểm tra updateStrategy, revision, Events |
| Pod có quyền host quá rộng | hostPath/privileged/RBAC vượt nhu cầu | Review securityContext, mounts, ServiceAccount, admission |

### 11.1. Quy trình khoanh vùng một node không có agent

Giả sử node `worker-b` không có Pod log agent:

1. Xác nhận node hiện có, label, taints và `Ready` condition.
2. Kiểm tra DaemonSet có chọn node này không qua `nodeSelector`/affinity và tolerations.
3. Kiểm tra Pod được tạo nhưng `Pending`/`ContainerCreating` hay không.
4. Đọc Events về `FailedScheduling`, `FailedCreate`, image pull, admission hoặc quota.
5. Nếu container chạy nhưng agent không thu thập được log, kiểm tra volume mount, file permission, filter, backend, buffer.

```bash
kubectl get nodes -o wide
kubectl describe node worker-b

# Thay namespace và DaemonSet theo tài nguyên có thật
kubectl -n node-agent-lab describe daemonset node-heartbeat
kubectl -n node-agent-lab get pods -l app=node-heartbeat -o wide
kubectl -n node-agent-lab get events \
  --sort-by=.metadata.creationTimestamp
```

`worker-b` là **tên giả định**; đừng chạy lệnh nguyên mẫu nếu cluster của bạn có tên node khác. Việc đọc `describe node` hoặc dữ liệu across namespaces có thể cần quyền RBAC rộng hơn xem Pod trong namespace.

### 11.2. Xử lý sự cố agent hệ thống cần tránh các thao tác nguy hiểm

Với CNI/CSI, **không tự ý xóa hàng loạt Pod** hoặc sửa container security context/volumeMounts để xem có khôi phục không. Những thành phần này là dependency của nhiều workload khác; mất quyền mount hoặc network có thể khiến cluster không tạo được Pod mới để cứu hộ.

Hướng xử lý phù hợp:

- Xác định phạm vi node/zone/cluster bị ảnh hưởng, giữ bản ghi trạng thái.
- So sánh phiên bản component/manifest với release và hướng dẫn nhà cung cấp.
- Khoanh vùng tới một node/pool thử nghiệm nếu có thể.
- Kiểm tra quyền, mount, API và thông báo lỗi, có phương án rollback đã phê duyệt.
- Phối hợp quản trị hạ tầng khi cần quyền node hoặc thay đổi CNI/CSI.

## 12. Thiết kế và vận hành agent production theo nguyên tắc trạng thái mong muốn

Một DaemonSet production nên được xem như **một thành phần hạ tầng có vòng đời riêng**, không chỉ là “Pod chạy trên mọi node”.

### 12.1. Checklist thiết kế

1. **Phạm vi node:** OS, architecture, pool, taint/toleration và node topology; agent cần có ở worker, control-plane hay chỉ node chuyên dụng?
2. **Nguồn và đích:** log/path, metric interface, CNI device, CSI socket/backend; có thực sự cần quyền host không?
3. **Tài nguyên:** CPU/RAM, buffer disk, request/limit nhân với số node, khả năng node autoscaling thêm Pod.
4. **Bảo mật:** ServiceAccount/RBAC tối thiểu, hostPath đúng chỗ, quyền root/capability chỉ khi bắt buộc, TLS/Secret và network egress.
5. **Cập nhật:** RollingUpdate hoặc OnDelete, budget unavailable/surge, độ nhạy startup/liveness/readiness, có cần rollout theo node pool?
6. **Dữ liệu trong quá trình restart:** checkpoint offset log, retry/dedup, queue buffer, không làm hỏng CSI mount hoặc dataplane khi agent restart.
7. **Observability:** phân biệt “Pod Ready” với “thu thập thành công”; metric input/output/drop/lag, version trên từng node, alert khi coverage giảm.
8. **Phục hồi:** xác định lệnh/điều kiện rollback, trách nhiệm người vận hành, lưu lại config/revision/image digest và runbook node-level.
9. **Tương thích:** Kubernetes/kubelet version, OS, CNI/CSI và các addon khác; không giả định image Linux chạy trên Windows node.
10. **Chi phí:** log volume, egress, backend storage, CPU/memory tổng trên cluster, ảnh hưởng tới workload kinh doanh.

### 12.2. Những sai lầm kiến trúc cần tránh

- Triển khai **mọi exporter và backend** dưới dạng DaemonSet: chỉ thành phần cần **tính địa phương theo node** mới thực sự phù hợp.
- Sử dụng DaemonSet để chạy ứng dụng HTTP có nhu cầu autoscale theo traffic mà không cần mỗi node một bản.
- Cho log agent quyền `privileged`/`hostPath: /` mặc định mà không đánh giá nguy cơ.
- Dùng toleration wildcard làm Pod agent xuất hiện trên node dành riêng cho control-plane hoặc workload nhạy cảm.
- Sửa DaemonSet CNI/CSI trực tiếp qua `kubectl edit` trên production, bỏ qua nhà cung cấp và quản lý cấu hình.
- Nhìn `READY=N` rồi cho rằng logs/metrics/volume mount đều hoạt động chính xác.
- Thiết kế buffer ghi trong writable layer rồi mất toàn bộ offset khi container mới tạo.
- Không tính chi phí “mỗi node thêm một Pod” khi cluster autoscaler tăng số node.

## 13. Câu hỏi tự kiểm tra

1. Vì sao DaemonSet phù hợp với log agent đọc `/var/log/containers` trên node hơn một Deployment có một Pod duy nhất?
2. DaemonSet và Deployment khác nhau như thế nào về số Pod mục tiêu và cơ chế chọn node?
3. Một DaemonSet có `nodeSelector: kubernetes.io/os=linux`. Cluster có bốn node Linux và hai node Windows. Từ đây có thể kết luận chắc chắn `READY=4` chưa? Vì sao?
4. Toleration giúp DaemonSet làm gì? Nó có bắt buộc scheduler chọn node có taint tương ứng không?
5. Vì sao log collector có thể cần `hostPath`? `readOnly: true` đã đủ để loại bỏ mọi rủi ro bảo mật chưa?
6. Node exporter, kube-state-metrics và Metrics Server khác nhau thế nào về dữ liệu và mô hình triển khai?
7. Vì sao nhiều CNI agent và CSI node plugin phù hợp với DaemonSet, trong khi CSI controller thường triển khai tập trung?
8. Nếu DaemonSet agent log có mọi Pod Ready nhưng backend vẫn thiếu log, bạn cần kiểm tra các bước nào của pipeline?
9. `OnDelete` khác `RollingUpdate` thế nào khi người vận hành thay `spec.template` của DaemonSet?
10. Vì sao `maxSurge` có thể nguy hiểm đối với agent mạng/lưu trữ dùng host port hoặc socket độc quyền?
11. Một DaemonSet có `desiredNumberScheduled=6` nhưng `numberReady=4`. Có những nguyên nhân nào cần kiểm tra?
12. Khi node mới được cluster autoscaler thêm vào, yêu cầu CPU/memory của DaemonSet ảnh hưởng thế nào tới sức chứa dành cho Pod ứng dụng?
13. Trong lab, vì sao đặt `automountServiceAccountToken: false` phù hợp, nhưng log collector enrich metadata qua Kubernetes API có thể cần ServiceAccount với RBAC?

**Gợi ý trả lời:** (1) Log cục bộ từng node, DaemonSet bảo đảm agent trên node phù hợp. (2) Deployment duy trì số replica tổng; DaemonSet tính node đủ điều kiện. (3) Không, còn taints, quota, scheduling, image pull, policy và trạng thái kubelet. (4) Cho phép vượt qua taint theo quy tắc; không ép node selection. (5) Đọc log host; read-only vẫn có quyền đọc thông tin nhạy cảm. (6) Node exporter thu metric host; kube-state-metrics mô tả object API; Metrics Server phục vụ resource metric. (7) Các thao tác node-local cần chạy gần kubelet/runtime; controller plane làm công việc tập trung. (8) Files/mount/permission/parser, offset, buffer, network, TLS, sink và drop metrics. (9) RollingUpdate tự thay Pod theo budget, OnDelete chờ Pod được xóa/thay thế. (10) Hai instance cùng node dễ tranh port/socket/thiết bị. (11) Xem Pods/Events, image/permission/probe/resources. (12) Mỗi node mới lại cần phần tài nguyên dành cho agent. (13) Lab không cần gọi API; collector enrich metadata có thể cần đọc Pod/namespace qua API với quyền tối thiểu.

**Ghi nhớ:** **DaemonSet là controller dành cho workload cần hiện diện trên từng node đủ điều kiện**. Log collector, node monitoring agent, CNI node agent và CSI node plugin là những ví dụ quan trọng, nhưng backend tập trung và control-plane tương ứng thường dùng controller khác. Thiết kế DaemonSet đúng phải cân đối **phạm vi node → quyền host/RBAC → tài nguyên mỗi node → update strategy → tính toàn vẹn dữ liệu và metric → khả năng khôi phục**, thay vì chỉ đếm số Pod đang chạy.
