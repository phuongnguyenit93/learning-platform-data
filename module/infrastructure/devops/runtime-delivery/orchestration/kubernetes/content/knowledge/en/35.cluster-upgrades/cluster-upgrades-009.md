# Kiểm chứng mạng, lưu trữ, autoscaling và ứng dụng sau nâng cấp

Một cluster Kubernetes có thể báo nâng cấp **thành công** trong console của nhà cung cấp, tất cả Node hiện `Ready` và các Deployment hệ thống vẫn `Available`, nhưng ứng dụng vẫn lỗi: Pod mới không lấy được IP, DNS phân giải chập chờn, PVC bị kẹt `ContainerCreating`, HPA không lấy được metric hoặc API xử lý request sai do kết nối bị ngắt khi Pod thay thế. **Hoàn tất nâng cấp hạ tầng không tương đương hoàn tất kiểm chứng dịch vụ.**

Bài học trong chương **Nâng cấp cụm** tập trung vào một quy trình kiểm chứng theo lớp sau khi thay đổi control plane, Node, kubelet, CNI, CSI, add-on hoặc phiên bản Kubernetes. Người học sẽ thiết kế baseline, xác minh **networking, storage, autoscaling và ứng dụng**, phân biệt lỗi mới phát sinh với lỗi đã tồn tại, chọn tiêu chí chấp nhận và phản ứng khi một tiêu chí thất bại. Mục đích cuối cùng là khẳng định trạng thái mong muốn của Pod, Deployment, Service và các controller đang được biến thành **trạng thái hoạt động thật**, trong giới hạn SLO và với cách xử lý sự cố an toàn.

> **Giới hạn vận hành:** các ví dụ dùng namespace `app`, Deployment `orders-api`, Service `orders-api`, PVC `data-orders-0` và tên Node giả định. Các lệnh quan sát chủ yếu là chỉ đọc; lệnh tạo Pod, áp manifest hay phát tải được giới thiệu như thao tác **lab/được phê duyệt**, không phải việc nên chạy ngay trên production. Không sửa/xóa PV, PVC, Node, DaemonSet hay webhook chỉ để làm bài kiểm thử đạt.

## 1. “Nâng cấp xong” phải được định nghĩa bằng tiêu chí phục hồi năng lực

### 1.1. Bốn lớp cần kiểm chứng

```mermaid
flowchart TD
    U["Thay đổi: control plane, Node, kubelet, add-on"] --> A["Lớp 1: API, controller, Node, add-on cơ bản"]
    A --> B["Lớp 2: Mạng: CNI, DNS, Service, policy, north-south traffic"]
    A --> C["Lớp 3: Lưu trữ: PVC/PV, CSI provision/attach/mount, dữ liệu"]
    A --> D["Lớp 4: Autoscaling: Metrics API, HPA, node provisioning"]
    B --> E["Ứng dụng: startup, readiness, latency, dữ liệu, giao dịch"]
    C --> E
    D --> E
    E --> G{"SLO, smoke test và cửa sổ quan sát đạt?"}
    G -->|Có| H["Chấp nhận nâng cấp và chốt bằng chứng"]
    G -->|Không| I["Khoanh vùng, dừng rollout tiếp, khôi phục an toàn"]
```

Khi một lớp trước có vấn đề, phép kiểm chứng ở lớp sau có thể thất bại **theo dây chuyền**. Ví dụ DNS lỗi làm ứng dụng không tìm được database; lỗi này không nhất thiết là bug ứng dụng. Ngược lại, chỉ thấy CoreDNS Pod `Running` không đủ kết luận DNS phân giải từ workload là tốt.

| Lớp | Câu hỏi quan trọng | Tiêu chí nên chứng minh |
| --- | --- | --- |
| **Nền tảng** | API server, Node/kubelet và add-on tương thích và khỏe? | Node Ready ổn định, API truy vấn được, không có lỗi reconcile/scheduling hàng loạt |
| **Mạng** | Pod mới có mạng? DNS, Service, NetworkPolicy và ingress hoạt động? | DNS resolve đúng; client đi qua Service thực sự nhận response; mạng giữa các Node/zone và đường ngoài hoạt động |
| **Storage** | Có thể provision, attach và mount đúng PVC; dữ liệu còn nhất quán? | PVC cần thiết Bound, Pod không còn FailedAttach/FailedMount, ứng dụng kiểm tra đọc/ghi an toàn |
| **Autoscaling** | HPA và thành phần tăng Node có nhận tín hiệu/cấp capacity? | Metrics hiện diện; HPA tính recommendation đúng; node provisioner phản ứng khi cần theo thiết kế |
| **Ứng dụng** | Request, stream, job và stateful service có đúng SLO? | Ready/available replicas, error/latency, kiểm chứng nghiệp vụ và dữ liệu đạt ngưỡng |
| **Khả năng phục hồi** | Có đường xử lý nếu phát hiện lỗi muộn? | Kế hoạch dừng tiếp, rollback/roll-forward và người sở hữu từng lớp rõ ràng |

### 1.2. Nâng cấp có thể thay nhiều thành phần nhưng không đồng thời

Trong thực tế thường có các đợt:

1. Control plane/API server được nâng cấp (đôi khi do nhà cung cấp managed Kubernetes thực hiện).
2. Add-on được cập nhật theo compatibility matrix và quy trình nền tảng: CNI, DNS, CSI, kube-proxy hoặc giải pháp thay thế, Metrics Server, admission controller...
3. Node pool được thay dần; kubelet, container runtime, CNI/CSI node plugin và OS kernel có thể khác nhau tạm thời.
4. Workload bị drain và được tạo lại trên Node mới; traffic và volume thay đổi vị trí.
5. Cluster autoscaler/node provisioner có thể thay đổi hành vi lựa chọn Node theo yêu cầu Pod.

Vì vậy, kiểm chứng phải diễn ra **sau từng giai đoạn đủ ý nghĩa**, không chờ đến cuối tất cả các batch mới quan sát. Trong lúc Node cũ/mới cùng tồn tại, kiểm tra cả hai nhóm; một lỗi chỉ xảy ra trên Node mới sẽ bị che nếu tất cả traffic còn đi qua Pod cũ.

## 2. Thiết lập baseline và tiêu chí go/no-go

### 2.1. Baseline trước nâng cấp là dữ liệu đối chiếu, không chỉ ảnh chụp “xanh”

Trước khi thay đổi (hoặc lấy bản ghi trước thay đổi nếu nâng cấp đã diễn ra), lưu:

- Phiên bản Kubernetes control plane, kubelet, runtime, OS image, Node pool, add-on và driver.
- Tổng Node, phân bố theo zone, Node Ready, trạng thái pressure/taint và Node mới/cũ.
- Tỷ lệ Pod Ready, Deployment available/desired, StatefulSet ready, số Pod Pending/CrashLoopBackOff.
- Events nổi bật đang tồn tại; những sự cố chưa xử lý phải được ghi để tránh quy nhầm cho nâng cấp.
- DNS success/latency, tỷ lệ lỗi gọi Service, lỗi ingress, connection reset.
- PVC Pending, attach/mount error, backend storage latency, snapshot/restore health.
- HPA desired/current replicas, Metrics API/adapter health, CPU/memory và custom metric.
- Error rate, p95/p99 latency, throughput, queue lag, database replication/quorum và SLO của dịch vụ quan trọng.

Không “so sánh bằng mắt” số Pod đỏ nếu mức tải đã thay đổi. Nên lưu **thời gian, môi trường, mẫu traffic, Node/zone, phiên bản** và định nghĩa phép đo. Một phép thử GET thành công trên một Pod không bảo đảm lưu lượng thật từ tất cả client không lỗi.

### 2.2. Khởi đầu bằng lệnh chỉ đọc

```bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get nodes --show-labels
kubectl get pods -A -o wide
kubectl get deployments,statefulsets,daemonsets -A
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Nếu được cấp quyền, có thể đối chiếu tình trạng các dịch vụ hệ thống:

```bash
kubectl -n kube-system get deployments,daemonsets,statefulsets
kubectl -n kube-system get pods -o wide
kubectl get apiservices
kubectl get csidrivers
kubectl get storageclasses
```

Không giả định mọi add-on đều nằm trong `kube-system`; nhiều cluster dùng namespace riêng hoặc cơ chế managed add-on. Lệnh cấp cluster như `get nodes`, `get apiservices` và `get csidrivers` có thể bị RBAC từ chối; cần ghi rõ giới hạn, không kết luận tài nguyên không tồn tại.

### 2.3. Xây dựng gate theo mức rủi ro

| Cổng kiểm chứng | Khi thất bại cần làm gì? | Vì sao |
| --- | --- | --- |
| **G0: Control plane/Node** | Dừng nâng batch Node/add-on kế tiếp | Cần platform ổn định trước khi dồn thêm Pod lên Node mới |
| **G1: Mạng** | Dừng dịch chuyển traffic, điều tra CNI/DNS/Service | Lỗi mạng có thể làm hàng loạt workload không truy cập dependency |
| **G2: Storage** | Dừng di chuyển StatefulSet/Pod có PVC, bảo vệ writer/dữ liệu | Xóa Pod hoặc detach sai có thể gây hỏng dữ liệu |
| **G3: Autoscaling** | Giữ capacity an toàn, kiểm tra metric và node provisioning | Autoscaling mất tác dụng có thể gây quá tải khi rollout |
| **G4: Ứng dụng/SLO** | Dừng hoàn tất change, rollback/roll-forward theo runbook | Nền tảng có thể khỏe nhưng nghiệp vụ vẫn lỗi |
| **G5: Theo dõi sau thay đổi** | Mở incident nếu lỗi trễ vượt ngưỡng; không tuyên bố thành công sớm | Lỗi memory leak, connection pool, HPA và CSI có thể xuất hiện sau một thời gian |

**Go/no-go** cần dựa trên ngưỡng có sẵn của dịch vụ (SLO/error budget/capacity), không đặt một con số tùy tiện kiểu “dưới 1% lỗi là tốt” cho mọi ứng dụng. Đặt người chịu trách nhiệm ký xác nhận các gate, mốc thời gian và bằng chứng lưu giữ.

## 3. Kiểm chứng nền tảng: API, Node, phiên bản và add-on

### 3.1. Control plane thực sự sẵn sàng?

```bash
kubectl version
kubectl cluster-info
kubectl get --raw='/readyz'
kubectl get apiservices
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Endpoint `/readyz` trả kết quả sức khỏe tổng hợp của API server khi quyền truy cập cho phép; một lần trả `ok` không chứng minh scheduler/controller manager, etcd HA và mọi add-on đều bình thường. Với managed cluster, sử dụng thêm trạng thái control plane và điều kiện nâng cấp qua API nhà cung cấp nếu được hỗ trợ. Với self-managed, đội platform đối chiếu health kube-apiserver, scheduler, controller manager, etcd quorum, thành viên và log tương ứng.

Cần tách **lỗi kết nối từ máy chạy kubectl** với **API thực sự lỗi**: kiểm tra kubeconfig context, DNS/route, credential expiration, RBAC và thông báo lỗi. Một tài khoản bị `Forbidden` không chứng minh API server chết.

### 3.2. Node mới cần chạy workload thật, không chỉ Ready

```bash
kubectl get nodes -o wide
kubectl describe node <new-node>
kubectl get node <new-node> -o yaml
kubectl get pods -A --field-selector spec.nodeName=<new-node> -o wide
```

Thay `<new-node>` bằng Node cụ thể. Đối chiếu `status.nodeInfo.kubeletVersion`, `containerRuntimeVersion`, `osImage`, `kernelVersion`, `spec.providerID`, taints/labels và `status.conditions`. Trong thời gian cluster chạy kubelet hỗn hợp phiên bản, phải áp dụng **version-skew policy hiện hành** của Kubernetes và compatibility matrix của provider; không tự cho rằng phiên bản kubelet nào cũng hợp lệ vì Node có `Ready=True`.

| Tín hiệu Node | Điều có thể xảy ra |
| --- | --- |
| `Ready=False` hoặc `Ready=Unknown` | Kubelet/runtime/network/heartbeat không khỏe; máy vẫn có thể còn chạy |
| `NetworkUnavailable=True` khi được driver sử dụng | CNI hoặc route Node có thể chưa hoạt động |
| `MemoryPressure=True`, `DiskPressure=True` | Pod có thể bị evict hoặc không được scheduling |
| `SchedulingDisabled` | Node bị cordon; không có Pod thông thường mới |
| Node Ready nhưng Pod `FailedCreatePodSandBox` | Thường cần điều tra CNI/IPAM/runtime và Node |
| Node Ready nhưng Pod `FailedMount` | Điều tra CSI/kubelet/storage ở Node |
| Node mới có ít Pod hơn kỳ vọng | Có thể vì taint, affinity, topology, capacity hoặc chưa có workload chọn Node |

Kubelet và add-on node-level cần tương thích với image/kernel mới. Một bản CNI hoạt động trên Node cũ không chắc phù hợp eBPF/kernel hoặc cấu hình mạng của Node mới; một CSI Node plugin có thể chưa chạy được vì taint/toleration hoặc quyền host.

### 3.3. Kiểm tra API registration và controller mở rộng

Sau khi nâng add-on/operator, lệnh `kubectl get crd` vẫn chạy được không chứng minh conversion webhook/CRD migration bình thường:

```bash
kubectl get customresourcedefinitions
kubectl get apiservices
kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations
kubectl -n kube-system get pods -o wide
```

Nếu có CRD ảnh hưởng ứng dụng, thử đọc **một custom resource không nhạy cảm có thật** và xem controller đã reconcile `observedGeneration`, conditions sau nâng cấp chưa. Một APIService `Available=False` có thể ảnh hưởng Metrics API; admission webhook lỗi TLS/`caBundle` có thể làm `kubectl apply` bị chặn dù workload cũ còn chạy.

Không sửa `failurePolicy` hoặc xóa webhook chỉ để qua kiểm thử nếu chưa đánh giá chính sách bảo mật và có phê duyệt; các thao tác đó có thể mở cửa cho resource vi phạm policy.

## 4. Kiểm chứng mạng sau nâng cấp: từ Pod IP đến đường ngoài cluster

Mạng nên được thử qua **nhiều đường đi độc lập**: Pod mới và cũ, cùng Node và khác Node, cùng zone và khác zone, Pod → Service, Pod → DNS, external client → Ingress/Gateway, và đường egress được phép. Nếu chỉ thử kết nối trực tiếp tới Pod IP, bạn chưa kiểm chứng kube-proxy/eBPF Service routing và load balancing.

### 4.1. Ghi trạng thái CNI và Pod network

```bash
kubectl -n kube-system get daemonsets
kubectl -n kube-system get pods -o wide
kubectl get nodes -o wide
kubectl -n app get pods -o wide
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Thay namespace nếu CNI nằm nơi khác. Quan sát DaemonSet desired/current/ready của CNI, Node có pod CIDR/IP allocation phù hợp không, Pod mới có IP không, Event có `FailedCreatePodSandBox`, lỗi IPAM, timeout gRPC CNI, thiếu route/MTU hay NetworkPolicy deny. CNI có thể dùng overlay, native routing, eBPF hoặc cơ chế cloud; không áp dụng một nguyên nhân MTU/routing cho mọi plugin.

Nếu lỗi **chỉ trên Node mới**, đối chiếu Node OS/kernel, agent image/daemonset placement, taints/tolerations, IP capacity và cấu hình network. Nếu lỗi **trên mọi Node**, xem thay đổi Service dataplane, CoreDNS, NetworkPolicy hoặc cloud networking sau nâng.

### 4.2. Kiểm tra DNS nội bộ và DNS ngoài

```bash
kubectl -n kube-system get services
kubectl -n kube-system get endpointslices
kubectl -n app get service orders-api -o yaml
kubectl -n app get endpointslices -l kubernetes.io/service-name=orders-api -o yaml
```

Với một **Pod debug hiện hữu đã được phép truy cập** và có công cụ DNS, thực hiện kiểm tra ví dụ:

```bash
# Tên "netcheck" chỉ là Pod lab có sẵn công cụ nslookup.
kubectl -n app exec netcheck -- nslookup kubernetes.default.svc.cluster.local
kubectl -n app exec netcheck -- nslookup orders-api.app.svc.cluster.local
kubectl -n app exec netcheck -- nslookup example.com
```

Các lệnh giả định cluster domain là `cluster.local`, điều này **không đúng ở tất cả cụm**. Dùng domain thực từ cấu hình DNS và Pod `/etc/resolv.conf`. `netcheck` là Pod minh họa, không mặc định tồn tại; không tạo Pod debug ở production khi không có quyền.

Phân loại kết quả:

- **Service name nội bộ không resolve:** kiểm tra `/etc/resolv.conf` trong Pod, DNS Service/EndpointSlice, CoreDNS config/log, network Pod→DNS, NetworkPolicy.
- **Nội bộ resolve, domain ngoài lỗi:** xem upstream resolver, egress, DNS forwarding, firewall/NetworkPolicy.
- **Resolve thành IP đúng nhưng kết nối timeout:** không phải lỗi DNS đơn thuần; xem Service routing, endpoint Ready, policy, application port hoặc Pod firewall.
- **Chỉ Pod mới lỗi:** xem Pod DNS policy, node-local DNS, CNI của Node mới hoặc runtime.
- **Kết quả thay đổi theo Node/zone:** kiểm tra DaemonSet, node-local cache, topology/routing và đường liên zone.

Đừng chỉ dùng một lệnh `nslookup` rồi kết luận ổn định; nên thử nhiều lần trong khoảng thời gian đại diện, đo success rate/latency và quan sát theo Node.

### 4.3. Service và EndpointSlice: có route đúng tới Pod Ready?

```bash
kubectl -n app get service orders-api -o yaml
kubectl -n app get endpointslices \
  -l kubernetes.io/service-name=orders-api -o yaml
kubectl -n app get pods -l app=orders-api -o wide
```

Đối chiếu `spec.selector` của Service với label Pod, `ports[].port`/`targetPort`, Pod readiness, EndpointSlice `addresses` và `conditions.ready`. Khi Pod bị rollout thay, EndpointSlice có thể hiển thị endpoint `terminating=true`/`serving`; đây là bước chuyển tiếp, không phải bằng chứng tự thân về lỗi.

Trên Pod debug hợp lệ, thử một HTTP endpoint **được thiết kế cho smoke test**, ví dụ:

```bash
kubectl -n app exec netcheck -- \
  curl -fsS --max-time 5 http://orders-api.app.svc.cluster.local/health/ready
```

Nếu ứng dụng thật dùng HTTPS, gRPC, port khác, authentication hoặc NetworkPolicy deny, đổi phép thử cho đúng **hợp đồng và bảo mật**. Không ép endpoint public hoặc tắt auth chỉ để chạy `curl`. Nên thử từ một Pod có cùng policy/service account/node topology với client thật; Pod debug đặc quyền có thể đi được trong khi app bị chặn.

Một request HTTP thành công chỉ chứng minh một nhánh routing trong khoảnh khắc đó; phải có metric tỷ lệ lỗi và latency trên workload đại diện để xác nhận ổn định.

### 4.4. NetworkPolicy và phân vùng traffic

Sau nâng CNI hoặc dataplane, cần thử **cả lưu lượng được phép lẫn lưu lượng bị cấm**. Mạng “thông hết” có thể là lỗi bảo mật nếu policy không được enforce.

```bash
kubectl -n app get networkpolicies
kubectl -n app describe networkpolicy <policy-name>
kubectl -n app get pods --show-labels
```

Các test cần dựa vào danh sách policy dự kiến: Pod frontend được phép gọi API, API gọi DB ở port đúng, namespace bị cách ly không được đi vào workload nhạy cảm. Chỉ thực hiện test deny trong sandbox/đường thử được phép và không tự tạo kết nối vào hệ thống không có quyền. CNI phải thực sự hỗ trợ và enforce NetworkPolicy; Kubernetes API chấp nhận object policy không đủ chứng minh dataplane thi hành.

Một thay đổi NetworkPolicy hoặc eBPF dataplane có thể đồng thời tác động đến DNS, readiness probe, metric scraping và admission webhook. Khi khoanh vùng, ghi đầy đủ source/destination namespace, pod label, IP/port/protocol, Node, timestamp và rule liên quan.

### 4.5. Ingress/Gateway, TLS và đường đi từ bên ngoài

Kiểm tra thêm đường north-south:

```bash
kubectl -n app get ingresses
kubectl -n app get httproutes.gateway.networking.k8s.io
kubectl -n app get service orders-api
kubectl -n app get endpointslices -l kubernetes.io/service-name=orders-api
```

Lệnh `get httproutes.gateway.networking.k8s.io` chỉ thành công nếu Gateway API CRD được cài. Cluster có thể dùng Ingress, Gateway, service mesh hoặc LoadBalancer Service; không giả định tất cả đều có.

Phép thử cần xác minh DNS ngoài, TLS certificate/SNI, HTTP status, routing theo Host/Path, session, rate limit và kết nối keep-alive. Từ client được ủy quyền (ngoài cluster hoặc môi trường kiểm thử), chạy request tới URL thật và ghi latency/error. `Ingress controller Pod Ready` không chứng minh cấu hình LoadBalancer, DNS hoặc certificate đã đúng.

## 5. Kiểm chứng lưu trữ: PVC, CSI và tính nguyên vẹn dữ liệu

### 5.1. Ba giai đoạn khác nhau

Một PVC có thể chờ binding, đã Bound nhưng Pod không attach được, hoặc attach thành công nhưng kubelet không mount được. Sau nâng control plane/Node/CSI, cần phân tách:

```mermaid
flowchart TD
    A["Pod tham chiếu PVC"] --> B{"PVC Bound?"}
    B -->|Không| C["Kiểm tra StorageClass, bindingMode, provisioner, quota, topology"]
    B -->|Có| D{"Pod Scheduled?"}
    D -->|Không| E["Kiểm tra PV nodeAffinity, zone, resource/taint/selector"]
    D -->|Có| F{"Driver cần controller attach?"}
    F -->|Có| G["VolumeAttachment, CSI controller, cloud/backend"]
    F -->|Không| H["Kubelet và CSI node publish/mount"]
    G --> H
    H --> I{"Mount và app I/O thành công?"}
    I -->|Không| J["Filesystem, mount options, credential, ACL, fsGroup, backend"]
    I -->|Có| K["Xác minh tính đúng đắn dữ liệu và ứng dụng"]
```

PVC `Bound` **không bảo đảm** volume đã attach/mount hoặc ứng dụng có quyền truy cập. Một số CSI driver không dùng VolumeAttachment do `attachRequired=false`; thiếu object VolumeAttachment không phải lỗi với driver đó.

### 5.2. Lệnh quan sát storage

```bash
kubectl -n app get pvc -o wide
kubectl -n app describe pvc data-orders-0
kubectl -n app get pvc data-orders-0 -o yaml
kubectl get persistentvolumes
kubectl get storageclasses
kubectl get csidrivers
kubectl get csinodes
kubectl get volumeattachments.storage.k8s.io
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Từ PVC đã Bound, đọc `spec.volumeName` rồi kiểm tra **đúng PV**:

```bash
kubectl -n app get pvc data-orders-0 -o jsonpath='{.spec.volumeName}{"\n"}'
kubectl describe pv <pv-name>
kubectl get pv <pv-name> -o yaml
```

Nếu một lệnh bị `Forbidden` vì tài nguyên cluster-scoped, báo giới hạn RBAC và chuyển dữ liệu PVC UID, Pod UID, StorageClass, Node và Event cho nhóm storage. Không dùng quyền admin rộng mặc định chỉ để xem thêm.

### 5.3. Kiểm tra provisioning và binding mode

Hai chế độ `StorageClass.volumeBindingMode` phổ biến:

| Chế độ | Ý nghĩa và cách kiểm chứng |
| --- | --- |
| `Immediate` | Provision/bind PVC ngay khi tạo; PVC Pending lâu cần xem provisioner/selector/capacity/quota/backend |
| `WaitForFirstConsumer` | Trì hoãn binding/provision cho đến khi có Pod tiêu thụ và scheduler xét topology; PVC Pending **có thể bình thường khi chưa có consumer** |

Nếu test tạo PVC nhưng không tạo Pod với `WaitForFirstConsumer`, đừng kết luận upgrade làm hỏng CSI chỉ vì PVC chưa chuyển Bound. Nếu Pod được ép `spec.nodeName` trực tiếp, có thể bỏ qua quy trình scheduler hỗ trợ delayed binding; dùng scheduling constraint phù hợp trong bài thử.

Sau nâng cấp, kiểm tra StorageClass default, provisioner name, parameters và CSI sidecar/controller compatibility. Một số backend yêu cầu IAM/cloud permission; log `ProvisioningFailed` với `PermissionDenied` thường cần xử lý ở driver/backend chứ không phải restart ứng dụng.

### 5.4. Attach và mount trên Node mới

Nếu Pod trên Node mới có `FailedAttachVolume` hoặc `Multi-Attach`:

- Xác định PVC/PV/volume ID, Node mới, Node cũ và Pod cũ có đang `Terminating` hoặc `Unknown`.
- Kiểm tra VolumeAttachment nếu driver dùng cơ chế attach, đặc biệt `spec.nodeName`, `status.attached`, `status.attachError`.
- Đối chiếu giới hạn số volume attach/Node, backend attach state, zone và CSI controller logs theo mốc Event.
- Với StatefulSet, **không** force detach, xóa VolumeAttachment hoặc force delete Pod cũ khi chưa xác minh writer cũ đã dừng/fenced.

Nếu `FailedMount`:

- Kiểm tra CSI node DaemonSet chạy trên **đúng Node**, driver đã đăng ký qua CSINode và kubelet có thể gọi node plugin.
- Đọc Event cụ thể (filesystem type, mount options, Secret, network filesystem, permission, device path).
- Phân biệt `volumeMode: Filesystem` với `Block`; không dùng `volumeMounts` như `volumeDevices`.
- Trường hợp Pod Running nhưng app `Permission denied`, xem `runAsUser`, `fsGroup`, ACL, `readOnly` và backend policy; đó có thể là lỗi **sau mount**.

Không chạy `mkfs`, xóa PVC, đổi `reclaimPolicy` hay `chmod 777` trong quy trình kiểm chứng. Những thao tác này có thể che lỗi hoặc xóa dữ liệu.

### 5.5. Phép thử đọc/ghi và bảo toàn dữ liệu

Đối với workload stateful hiện hữu, tốt nhất kiểm chứng qua **API ứng dụng và chỉ số dữ liệu**: một bản ghi canary định danh, query có khóa, replication lag, checksum hoặc consistency check theo runbook. Không tự ghi vào thư mục volume của database đang chạy.

Trong sandbox có thể tạo PVC và Pod riêng, viết một file sentinel, khởi động lại **Pod thử nghiệm** theo quy trình được phép, sau đó xác minh dữ liệu còn nguyên khi volume được gắn lại. Phép thử phải dùng StorageClass có khả năng đáp ứng và không nhắm vào PVC production. Khi có nhiều zone, chọn đúng topology Node/PV và kiểm tra quy trình detach/reattach được driver hỗ trợ.

**Một PVC Bound và Pod Ready vẫn chưa chứng minh integrity.** Các dịch vụ như database/queue cần xác nhận quorum, replication, WAL/recovery state, độ trễ và tính nhất quán sau khi Node cũ bị drain.

### 5.6. Backup và snapshot có còn hoạt động?

Nếu cluster dùng VolumeSnapshot CRD/controller và driver hỗ trợ snapshot, cần xác minh `VolumeSnapshotClass`, snapshot controller và khả năng tạo/phục hồi snapshot thử nghiệm **không ảnh hưởng dữ liệu thật**. Một snapshot object `ReadyToUse` không thay thế kiểm chứng restore định kỳ và tính nhất quán ở tầng ứng dụng.

Sau nâng CSI, quan sát thêm trạng thái backup job, volume resize và cleanup; các thao tác này có thể thất bại dù read/write bình thường. Không thay đổi retention/reclaim policy hoặc xóa backup chỉ để làm xanh dashboard.

## 6. Kiểm chứng autoscaling: từ metrics đến Pod và Node mới

### 6.1. Phân biệt HPA, VPA và node autoscaling

| Cơ chế | Đối tượng điều khiển | Tín hiệu và tác động cần kiểm tra |
| --- | --- | --- |
| **Horizontal Pod Autoscaler (HPA)** | Desired replicas của workload hỗ trợ scale subresource | CPU/memory hoặc custom/external metric, policy scale up/down, điều kiện HPA |
| **Vertical Pod Autoscaler (VPA)**, nếu cài | Đề xuất/áp dụng requests cho container theo chế độ cấu hình | Recommender/Updater/Admission, tác động restart và scheduling |
| **Cluster Autoscaler / Karpenter / node provisioner tương đương** | Node capacity, nhóm máy hoặc NodePool | Pod unschedulable, provisioning, quota, taint/zone/instance type và chi phí |
| **Cron/queue-driven scaler như KEDA**, nếu cài | Số replica dựa trên trigger của bên ngoài | Adapter/custom metric/trigger credentials, polling, giới hạn scale-to-zero |

HPA không tự tạo Node. Node autoscaler không sửa logic yêu cầu HPA của ứng dụng. Khi nâng cấp cụm, một Pod tăng replica có thể Pending vì thiếu capacity dù HPA tính toán hoàn toàn đúng.

### 6.2. Kiểm tra Metrics API

```bash
kubectl top nodes
kubectl top pods -A
kubectl get apiservice v1beta1.metrics.k8s.io -o yaml
kubectl -n kube-system get deployments
```

`kubectl top` phụ thuộc Metrics Server hoặc thành phần triển khai Metrics API tương ứng. APIService `v1beta1.metrics.k8s.io` là định danh thường gặp nhưng cần kiểm tra cluster thực. Nếu `top` thất bại, phân loại:

- APIService không `Available`: có thể do Service/EndpointSlice, TLS, discovery hoặc API aggregation.
- Metrics Server không scrape được kubelet Node mới: có thể do địa chỉ Node, certificate trust, firewall, authentication hoặc phiên bản tương thích.
- Một số Pod thiếu metric do mới khởi động/chưa đủ mẫu: không đồng nghĩa metrics pipeline hỏng toàn cụm.
- Custom/external metrics adapter lỗi dù `kubectl top` vẫn chạy: HPA dùng metric ngoài CPU/memory có thể bị ảnh hưởng riêng.

Không khắc phục tạm bằng tắt kiểm chứng TLS toàn hệ thống hoặc cấp quyền rộng cho Metrics Server mà chưa đánh giá bảo mật.

### 6.3. HPA có tính toán và điều khiển đúng không?

```bash
kubectl -n app get hpa
kubectl -n app describe hpa orders-api
kubectl -n app get hpa orders-api -o yaml
kubectl -n app get deployment orders-api -o wide
kubectl -n app get pods -l app=orders-api -o wide
```

Đọc `spec.minReplicas`/`maxReplicas`, `spec.metrics`, `status.currentMetrics`, `status.desiredReplicas`, `status.currentReplicas` và conditions như `AbleToScale`, `ScalingActive`, `ScalingLimited`. Kết luận “HPA lỗi” phải dựa vào message cụ thể; ví dụ `ScalingLimited=True` có thể chỉ phản ánh HPA đã chạm giới hạn cấu hình, không phải metrics pipeline chết.

Với CPU utilization, HPA dùng CPU usage tương quan với **requests.cpu**. Khi rollout làm thay resource requests hoặc thiếu requests, kết quả autoscaling có thể khác dù sử dụng CPU tuyệt đối không đổi. HPA cũng có quy tắc xử lý missing metrics, startup và stabilization; số replica có thể không thay ngay sau một mẫu tải.

**Không dùng một lần `kubectl get hpa` để chứng minh HPA hoạt động**. Quan sát qua nhiều chu kỳ metric, desired/current, Deployment actual và giới hạn min/max.

### 6.4. Thử scale có kiểm soát trong lab

Một phép thử HPA đúng cần tạo tải **có giới hạn** lên endpoint sandbox được phép, duy trì đủ lâu cho metric và vòng reconciliation, rồi đo:

1. Metric thực sự tăng (CPU/memory/custom metric được cấu hình).
2. HPA nhận metric và tính desired replicas theo đúng policy.
3. Deployment tạo replica mới.
4. Scheduler đặt Pod; nếu thiếu Node, node autoscaler cấp capacity theo chính sách.
5. Pod mới Ready và nhận traffic; error rate và p95/p99 vẫn trong ngưỡng.
6. Khi hết tải, scale down theo stabilization/window mà không gây mất request hoặc dữ liệu.

Không stress production để “thử HPA”; một phép test tạo traffic có thể vi phạm SLO hoặc gây retry storm. Nếu không được phép phát tải, dùng dữ liệu metric/scale history và test ở staging có topology tương đương.

### 6.5. Khi HPA tăng replica nhưng Node không tăng

```bash
kubectl -n app get pods -o wide
kubectl -n app get events --sort-by=.metadata.creationTimestamp
kubectl get nodes -o wide
kubectl -n app describe pod <pending-pod>
```

Event `FailedScheduling` cho biết vì sao Pod Pending: `Insufficient cpu`, memory, taint, affinity, PV node affinity hoặc topology. Node provisioner có thể không tạo được máy vì quota cloud, image incompatibility, NodePool restriction, subnet IP exhausted, giới hạn instance type hoặc yêu cầu Pod không thỏa bất kỳ mẫu Node nào.

Tìm log/trạng thái controller theo triển khai thực tế (Cluster Autoscaler, Karpenter, managed node auto-provisioning...). Không mặc định có một Deployment tên `cluster-autoscaler` ở mọi cluster. Nếu Node mới đã tạo nhưng `NotReady`/CNI lỗi, HPA và node provisioning có thể đều hoạt động theo kế hoạch nhưng dịch vụ vẫn thiếu capacity.

## 7. Kiểm chứng ứng dụng: startup, rollout, traffic và dữ liệu nghiệp vụ

### 7.1. Rollout status không thay thế kiểm chứng giao dịch

```bash
kubectl -n app get deployment orders-api -o wide
kubectl -n app rollout status deployment/orders-api --timeout=120s
kubectl -n app get pods -l app=orders-api -o wide
kubectl -n app describe deployment orders-api
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Kiểm tra Deployment `spec.replicas`, `status.readyReplicas`, `availableReplicas`, `updatedReplicas` và conditions. Đối chiếu Pod đã chuyển sang Node mới chưa, có restart hay `CrashLoopBackOff`, có readiness probe thất bại, kéo image chậm hoặc thiếu resource.

**Pod Running khác Pod Ready.** Một Pod có thể start process thành công nhưng chưa connect được DB hoặc chưa phục vụ request. `ReadinessProbe` điều khiển việc Pod có nhận traffic từ Service hay không; `LivenessProbe` thất bại có thể restart container; `StartupProbe` dành cho thời gian khởi động dài. Nâng kubelet/CNI có thể thay timing startup hoặc network; phải đo thay vì tắt probe để tránh báo lỗi.

### 7.2. Kiểm tra đồng thời từ trong và ngoài cluster

Các phép thử ứng dụng nên bao phủ:

| Luồng | Phép thử | Tín hiệu cần quan sát |
| --- | --- | --- |
| Trong Pod → dependency | App gọi DB, cache, queue, DNS và service nội bộ | Connection error, timeout, auth/TLS, latency |
| Client Pod → Service | `GET /health/ready` hoặc API smoke được phép | Response đúng, endpoint selection, DNS, policy |
| Ngoài cluster → Ingress/Gateway | Đường HTTPS thật, Host/path/TLS | HTTP 2xx/expected status, certificate, 5xx, timeouts |
| Ghi nghiệp vụ | Tạo/test transaction bằng key định danh trong sandbox | Một side effect, không duplicate, dữ liệu đọc lại đúng |
| Stateful app | Quorum, leader, replication, PVC, recovery | Không split-brain, lag/consistency đạt chuẩn |
| Job/worker/queue | Publish message test rồi kiểm tra xử lý | Ack đúng, không mất/trùng, backlog giảm |
| Long-lived sessions | HTTP keep-alive, gRPC stream, WebSocket reconnect | Resume/offset đúng, không mất event |
| Batch/cron | Một tác vụ thử có thể rollback/cleanup | Số lần thực thi và kết quả phù hợp |

Với môi trường production, không tạo thanh toán/đơn hàng thật để kiểm chứng. Dùng synthetic transaction được ứng dụng thiết kế riêng, tài khoản sandbox hoặc kiểm tra chỉ đọc có thể phát hiện lỗi mà không gây tác dụng phụ. Cần thống nhất quyền và cách dọn dữ liệu test từ trước.

### 7.3. Graceful shutdown và Pod replacement

Nâng Node pool thường thực hiện cordon/drain và tạo Pod thay thế. Trong lúc terminate:

- API server ghi `deletionTimestamp`; EndpointSlice có thể đánh dấu Pod cũ `terminating=true` và `ready=false`.
- Kubelet chạy `preStop` (nếu có), gửi signal dừng (thường SIGTERM), chờ `terminationGracePeriodSeconds` rồi có thể force kill.
- Ứng dụng cần ngừng nhận request mới, drain request/connection hiện tại và flush/commit theo thời hạn.
- Client phải xử lý connection reset/timeout và retry **có giới hạn, có idempotency**; Service DNS không tái tạo socket TCP cũ.

Nếu Node chết đột ngột, có thể **không có SIGTERM**; chỉ dựa vào graceful shutdown không đủ bảo vệ nghiệp vụ. Với database/stateful Pod, phải xác nhận writer cũ đã thực sự dừng hoặc được fencing trước khi kích hoạt writer mới.

Trong post-upgrade verification, đối chiếu mốc thời gian rollout/drain với error rate, disconnect, request latency, retry và xử lý lặp. Đừng xem vài lỗi 503 trong lúc Pod thay thế là tự động chấp nhận được: phải so với SLO và mức tác động đã phê duyệt.

### 7.4. Kiểm thử trên Node mới và nhiều failure domain

Khi nâng từng nhóm Node, workload có thể tiếp tục trên Node cũ. Cần xác minh **đúng mẫu thử**:

- Pod đang ở Node cũ hay Node mới, version/kubelet/OS của Node?
- Pod ở zone nào, có qua mạng cross-zone hoặc backend zonal volume không?
- Client dùng Service, Gateway, mesh hay kết nối Pod IP trực tiếp?
- Lưu lượng có thực sự đến Pod mới theo phân bố dự kiến?
- Các label/taint/topologySpreadConstraints có khiến Pod không vào Node mới?
- Container image có hỗ trợ kiến trúc CPU Node mới, ví dụ amd64/arm64 nếu có thay đổi?

Không coi một deployment `Available` là bằng chứng đã chạy thành công trên Node mới nếu scheduler chưa đưa replica nào tới đó.

### 7.5. Tác động bảo mật và RBAC

Sau nâng, kiểm tra ServiceAccount token mounting, admission policy, RBAC, Pod Security Admission, network policy và TLS trust của workload quan trọng. Một ứng dụng có thể báo lỗi 403 do API permissions hoặc webhook sau nâng, khác với `connection refused` do network. Không cấp `cluster-admin` hoặc tắt policy chỉ để làm smoke test xanh.

## 8. Observability và khoảng quan sát sau nâng

### 8.1. Đối chiếu Kubernetes Events với metrics và trace

```bash
kubectl -n app get events --sort-by=.metadata.creationTimestamp
kubectl -n app describe pod <pod-name>
kubectl -n app logs <pod-name> -c <container-name> --timestamps --tail=200
kubectl -n app logs <pod-name> -c <container-name> --previous --timestamps --tail=200
```

`--previous` chỉ hữu ích khi có lần container trước được lưu; không có log trước không chứng minh chưa từng có lỗi. Event có TTL/aggregation, có thể mất dấu vết sau một thời gian; nên kết hợp logging tập trung và metrics. Với Node mới, theo dõi kubelet, runtime, CNI, CSI node plugin và add-on controller theo cùng mốc thời gian.

Nếu hệ thống metric hỗ trợ PromQL, một vài chỉ báo **mang tính minh họa**:

```promql
# Tỷ lệ lỗi 5xx của một service, phụ thuộc metric/label thực tế
sum(rate(http_requests_total{service="orders-api",status=~"5.."}[5m]))
/
clamp_min(sum(rate(http_requests_total{service="orders-api"}[5m])), 1)

# Số container restart tăng trong 15 phút
sum(increase(kube_pod_container_status_restarts_total{namespace="app"}[15m]))

# Pod Ready: metric từ kube-state-metrics nếu được cài
sum(kube_pod_status_ready{namespace="app",condition="true"})
```

**Metric name và labels không phải chuẩn chung của mọi cluster**. Ví dụ trên giả định các exporter cung cấp những metric đó; phải đối chiếu thực tế. Công thức lỗi có `clamp_min(...,1)` chỉ giúp tránh chia 0 trong ví dụ; nếu RPS thấp hơn 1, cách này không phải tỷ lệ chính xác. Với hệ thống lưu lượng thấp, dùng phép đếm request/tỷ lệ theo cửa sổ và quy tắc tránh dữ liệu không đủ mẫu được đội SRE quy định.

### 8.2. Chọn cửa sổ quan sát theo failure mode

Một số lỗi xuất hiện ngay (Pod sandbox, DNS, mount), một số sau nhiều chu kỳ (HPA scale down, certificate reload, volume detach sau drain), một số chỉ khi cron chạy hoặc throughput tăng.

| Failure mode | Quan sát ngắn | Quan sát dài hơn |
| --- | --- | --- |
| CNI/Service/DNS | Pod mới lấy IP, DNS resolve, request thành công | Error rate theo Node/zone, connection reuse, policy enforcement |
| CSI/PVC | Provision, attach, mount, I/O cơ bản | Detach/reattach, snapshot, backup, resize, repeated mount |
| HPA/Node autoscaler | Metric/APIService hiện diện, HPA conditions | Tăng/giảm replica theo tải thật, node provisioning, stabilization |
| Deployment/API | Ready replicas, route, health endpoint | p95/p99, memory, retry, request drain, error budget |
| Stateful/queue | Quorum, reconnect, I/O cơ bản | Replication lag, backlog, checkpoint, duplicate, dữ liệu nhất quán |

Không công bố “kết thúc” chỉ dựa trên màu xanh của dashboard tại một thời điểm. Cần theo dõi đủ các lần reconcile/chu kỳ autoscaling/backup hoặc đợt lưu lượng phù hợp với rủi ro đã xác định. Nếu không thể quan sát ngay một tác vụ diễn ra theo lịch, ghi rõ **kiểm chứng chưa hoàn tất** và có người theo dõi tiếp theo đúng quy trình thay đổi.

## 9. Quy trình kiểm chứng có thể dùng làm runbook

```mermaid
flowchart TD
    A["Hoàn tất một phase nâng cấp"] --> B["Xác nhận scope và baseline"]
    B --> C{"API, Node, add-on khỏe?"}
    C -->|Không| X["Dừng batch tiếp; chẩn đoán nền tảng"]
    C -->|Có| D{"DNS/CNI/Service/Policy/Ingress đạt?"}
    D -->|Không| Y["Khoanh vùng mạng, theo Node/zone"]
    D -->|Có| E{"PVC/CSI, attach/mount và dữ liệu đạt?"}
    E -->|Không| Z["Dừng di chuyển stateful; bảo vệ writer"]
    E -->|Có| F{"Metrics/HPA/Node scaling đạt?"}
    F -->|Không| G["Giữ capacity, sửa metric/provisioner"]
    F -->|Có| H{"Smoke test ứng dụng và SLO đạt?"}
    H -->|Không| I["Chẩn đoán ứng dụng, rollback/roll-forward"]
    H -->|Có| J["Theo dõi cửa sổ sau thay đổi"]
    J --> K{"Tồn tại lỗi mới hoặc ngưỡng SLO vi phạm?"}
    K -->|Có| I
    K -->|Không| L["Chốt change với bằng chứng"]
```

### 9.1. Phase 0: xác nhận phạm vi nâng cấp

Trước khi chạy test, ghi rõ: control plane có đổi version không? Node pool nào vừa thay? CNI/CSI/CoreDNS/Metrics Server/chart version nào đổi? Có API/CRD bị bỏ hoặc thay đổi deprecation? Một cluster có nhiều NodePool hoặc availability zone không được đánh giá như một nhóm đồng nhất.

### 9.2. Phase 1: API, Node và addon readiness

Chạy các lệnh ở mục 3, đối chiếu số Node và version với kế hoạch. Nếu Node cũ vẫn chiếm phần lớn Pod, ghi rằng chưa kiểm chứng đủ Node mới; không cho phép đợt thay Node tiếp khi CNI/CSI của node pool mới chưa sẵn sàng.

### 9.3. Phase 2: kiểm chứng network và storage

Chọn service canary đã được duyệt, thử DNS/Service/Ingress và policy; chọn volume thử nghiệm hoặc API của ứng dụng stateful để xác minh read/write. Phân loại lỗi theo Event như `FailedCreatePodSandBox`, `FailedScheduling`, `ProvisioningFailed`, `FailedAttachVolume`, `FailedMount` để chuyển đúng đội quản lý.

### 9.4. Phase 3: metrics, HPA và node provisioning

Xác nhận `kubectl top`/APIService/HPA condition; nếu thực hành trên lab, tăng tải có giới hạn rồi theo dõi HPA recommendation và Pod mới scheduling. Nếu Node không đủ capacity hoặc autoscaler đang lỗi, đánh giá rủi ro trước khi tiếp tục rollout làm giảm replica.

### 9.5. Phase 4: ứng dụng và SLO

Chạy synthetic transaction được phê duyệt, gọi Service từ các Node/namespace đại diện, kiểm tra ingress TLS, queue/DB status và retry. Đánh giá sai khác so với baseline bằng cùng loại traffic, tránh lấy `kubectl rollout status` làm bằng chứng duy nhất.

### 9.6. Phase 5: chốt sau khoảng quan sát

Kiểm tra alerts, lặp lại phép thử chịu tải/Pod replacement hoặc chu kỳ backup theo kế hoạch. Đính kèm bằng chứng phiên bản, timestamp, kết quả, phân tích bất thường và người duyệt. Với điểm chưa thể kiểm chứng (ví dụ snapshot restore cuối tuần), để trạng thái pending có owner rõ, không báo hoàn tất tuyệt đối.

## 10. Những tình huống điển hình sau nâng cấp

### Tình huống A: Pod mới trên Node đã nâng cấp không resolve DNS

**Dữ kiện:** Deployment vẫn có Pod Ready trên Node cũ; Pod mới báo timeout tới DNS. CoreDNS Deployment vẫn đủ replicas.

**Giả thuyết:** CNI/NodeLocal DNSCache hoặc policy/node networking trên Node mới khiến Pod không tới DNS, hoặc cấu hình DNS của Pod mới thay đổi. Không thể kết luận CoreDNS khỏe tuyệt đối chỉ vì Deployment Ready.

**Bằng chứng cần lấy:** Pod IP/Node, `/etc/resolv.conf`, DNS Service/EndpointSlice, đường Pod→DNS, CNI logs trên Node mới, NetworkPolicy, time series DNS success theo Node. Thử `nslookup` cả từ Pod ở Node cũ lẫn Node mới trong môi trường được phép.

**Hành động:** dừng thay thêm Node; sửa vấn đề CNI/DNS ở Node mới hoặc cấu hình được quản lý; kiểm tra lại DNS nội bộ và ngoài, request tới Service, không đổi CoreDNS tùy tiện nếu lỗi chỉ ở Node mới.

### Tình huống B: Service hoạt động nội bộ nhưng Ingress trả 502

**Dữ kiện:** Pod có thể gọi `orders-api` qua ClusterIP; client ngoài cluster nhận 502 sau upgrade Ingress controller.

**Giả thuyết:** Ingress/backend endpoint chưa đồng bộ, Service targetPort sai, TLS/mTLS upstream, ingress-nginx/Gateway config hoặc health check của LB lỗi. Không phải lỗi core Pod networking đơn thuần.

**Bằng chứng:** request từ client ngoài, Ingress/Gateway rules, Service/EndpointSlice, ingress controller logs, LB backend health, TLS handshake và status theo Host/path.

**Hành động:** khoanh vùng thay đổi Ingress/cấu hình LB, khôi phục phiên bản phù hợp qua nguồn quản lý, xác minh end-to-end với hostname/certificate thực. Tránh chỉ kiểm tra `kubectl port-forward` vì nó bỏ qua nhiều lớp đường mạng.

### Tình huống C: PVC Bound nhưng Pod StatefulSet FailedMount trên Node mới

**Dữ kiện:** Pod mới scheduled lên Node B, PVC Bound với PV đúng; Event `FailedMount`, CSI node plugin trên Node B thiếu đăng ký hoặc mount options không tương thích OS.

**Giả thuyết:** lỗi CSI node/kubelet/driver compatibility, không phải provisioning. VolumeAttachment (nếu có) có thể đã `attached=true`.

**Bằng chứng:** Pod Event, CSINode, DaemonSet node plugin, kubelet logs, driver/OS version, PV/StorageClass/mountOptions, backend volume state.

**Hành động:** dừng di chuyển workload stateful, xử lý CSI/node incompatibility, bảo vệ writer và dữ liệu; không format volume hay xóa PVC. Xác minh read/write qua ứng dụng sau khi mount trở lại.

### Tình huống D: HPA không scale dù CPU cao

**Dữ kiện:** Pod CPU tăng, HPA desired replicas không tăng; `kubectl top` trên Node cũ có dữ liệu nhưng metric Node mới thiếu, hoặc APIService unavailable.

**Giả thuyết:** Metrics Server chưa scrape được kubelet Node mới, API aggregation/TLS lỗi, hoặc HPA thiếu CPU requests/custom metrics.

**Bằng chứng:** HPA conditions/currentMetrics, Metrics APIService, Metrics Server logs, CPU requests, Node addresses, container metrics, metric adapter nếu dùng. Kiểm tra min/max và stabilization trước khi quy kết.

**Hành động:** khôi phục metrics pipeline, giữ capacity phù hợp trong lúc khắc phục và thử HPA có giới hạn ở staging; không ép load production để xem số replica có tăng không.

### Tình huống E: Cluster xanh nhưng ứng dụng tăng lỗi sau Pod replacement

**Dữ kiện:** Node Ready, DNS và PVC ổn; Deployment đạt desired/available replicas nhưng p99 tăng và lỗi 503 xuất hiện trong cửa sổ drain.

**Giả thuyết:** Pod mới nhận traffic khi cache/connection pool chưa warm; Pod cũ dừng trước khi request hoàn tất, readiness/startup cấu hình không hợp lý, client retry tạo thêm tải.

**Bằng chứng:** timeline EndpointSlice `terminating/serving`, logs SIGTERM/preStop, `terminationGracePeriodSeconds`, readiness, request inflight, 5xx, retries, traffic phân bố theo version/Node.

**Hành động:** cải thiện graceful shutdown, startup/readiness, retry có deadline/jitter/idempotency, rollout capacity; áp dụng cấu hình qua quy trình change. Không tắt probe hoặc chấp nhận 503 một cách tự động.

### Tình huống F: Node autoscaler tạo máy nhưng Pod vẫn Pending

**Dữ kiện:** HPA tăng desired replicas, Node pool tăng VM, Node mới `NotReady` hoặc `Ready` nhưng CNI chưa cấp IP, Pod vẫn `Pending`.

**Giả thuyết:** compute provision thành công nhưng quá trình join/CNI/scheduling chưa đủ; cũng có thể do taint, affinity hoặc PV topology.

**Bằng chứng:** node pool instance inventory, Node conditions, bootstrap, DaemonSet CNI, Pod `FailedScheduling`/`FailedCreatePodSandBox`, requests và limits, taints/labels, PV nodeAffinity.

**Hành động:** sửa bootstrap/node networking/scheduling, đánh giá headroom, dừng những batch khiến availability giảm thêm. Không chỉnh HPA minReplicas để che tình trạng Node không chạy Pod được.

### Tình huống G: Storage dùng được nhưng snapshot job thất bại

**Dữ kiện:** Pod đọc/ghi bình thường, PVC Bound và CSI mount ổn; VolumeSnapshot/backup controller sau nâng báo lỗi.

**Giả thuyết:** snapshot controller/sidecar/CRD version không tương thích, quyền backend thiếu hoặc VolumeSnapshotClass sai.

**Bằng chứng:** VolumeSnapshot status/condition, CSI external-snapshotter/controller logs, backend API, StorageClass/VolumeSnapshotClass, error từ backup job.

**Hành động:** không tuyên bố storage validation hoàn tất chỉ dựa trên mount; sửa snapshot pipeline, chạy restore thử trong sandbox, xác nhận RPO/RTO vẫn đạt.

## 11. Bài thực hành có kiểm soát trong sandbox

### 11.1. Chuẩn bị

Đề xuất dựng cluster lab hoặc namespace `upgrade-lab` đã được phép, có ít nhất hai Node đại diện nếu muốn kiểm tra cross-node; thêm StorageClass thử nghiệm và HPA đã được triển khai tương ứng. Một Pod debug cần image có `nslookup`, `curl` và quyền truy cập phù hợp; không giả định cluster có Internet để pull image tùy ý.

Mục tiêu lab không nhất thiết phải nâng phiên bản control plane thật. Có thể dùng một node pool được cập nhật theo cơ chế nền tảng hoặc một Deployment canary chạy trên Node mới để diễn tập **post-upgrade validation**.

### 11.2. Baseline chỉ đọc

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl -n upgrade-lab get pods,deployments,services,pvc,hpa -o wide
kubectl -n upgrade-lab get events --sort-by=.metadata.creationTimestamp
kubectl top nodes
kubectl -n upgrade-lab get endpointslices
```

Nếu namespace hoặc workload không tồn tại, đừng tạo một cách tự động trên production; chuẩn bị sandbox bằng quy trình đã được phê duyệt.

### 11.3. Kiểm chứng network

Từ Pod debug có sẵn tên `netcheck` và Service canary `web-canary`:

```bash
kubectl -n upgrade-lab exec netcheck -- \
  nslookup web-canary.upgrade-lab.svc.cluster.local

kubectl -n upgrade-lab exec netcheck -- \
  curl -fsS --max-time 5 \
  http://web-canary.upgrade-lab.svc.cluster.local/health
```

Đổi cluster domain/port/endpoint theo cấu hình thật. Nếu có thể chọn hai Pod debug trên Node khác nhau, lặp cùng phép thử từ từng Node; ghi Node, Pod IP, kết quả và latency. Sau đó dùng một policy test đã được định nghĩa rõ để kiểm tra luồng được phép và luồng bị cấm (không thử scan bừa các endpoint).

### 11.4. Kiểm chứng storage

Với PVC **riêng dành cho lab**, xem binding mode và vòng đời:

```bash
kubectl -n upgrade-lab get pvc -o wide
kubectl -n upgrade-lab describe pvc <lab-pvc>
kubectl -n upgrade-lab describe pod <lab-pod-using-pvc>
kubectl get storageclass -o wide
kubectl get csidrivers
kubectl get volumeattachments.storage.k8s.io
```

Nếu cần test write/read, thực hiện trong mount path của **Pod lab được chuẩn bị cho mục đích đó** và dùng nội dung canary không nhạy cảm. Chỉ test detach/reattach khi driver, access mode và tình trạng writer cũ đã được xác minh; tuyệt đối không dùng PVC của database đang chạy.

### 11.5. Kiểm chứng autoscaling

Quan sát HPA và metric:

```bash
kubectl top pods -n upgrade-lab
kubectl -n upgrade-lab get hpa -o wide
kubectl -n upgrade-lab describe hpa <lab-hpa>
kubectl -n upgrade-lab get pods -o wide
```

Nếu môi trường cho phép load test giới hạn, đo metric tăng rồi theo dõi desired/current replicas, Pod Pending/Ready và Node provisioning qua ít nhất vài chu kỳ HPA. Chốt kết quả so với tiêu chí định trước, không áp con số tuyệt đối cho mọi cluster.

### 11.6. Kiểm chứng Pod replacement và end-to-end

Với Deployment lab, theo đúng phê duyệt có thể dùng:

```bash
# Thao tác thay đổi, CHỈ trong sandbox đã được phê duyệt:
kubectl -n upgrade-lab rollout restart deployment/web-canary

# Quan sát:
kubectl -n upgrade-lab rollout status deployment/web-canary --timeout=180s
kubectl -n upgrade-lab get pods -o wide
kubectl -n upgrade-lab get endpointslices \
  -l kubernetes.io/service-name=web-canary -o yaml
```

Trong suốt quá trình, client test có thể liên tục gọi endpoint canary và ghi lỗi/timing; nếu API có side effect, dùng idempotency key và dữ liệu sandbox. Kiểm tra Pod cũ `Terminating`, Pod mới startup/readiness, request disconnect và trạng thái sau rollout.

### 11.7. Báo cáo kết quả lab

| Hạng mục | Baseline | Sau nâng/thay Node | Kết luận |
| --- | --- | --- | --- |
| Node Ready và image/runtime | Giá trị quan sát | Giá trị quan sát | Pass / Fail / Chưa đủ dữ liệu |
| DNS và Service routing | Tỷ lệ thành công, latency | Tỷ lệ thành công, latency | Pass / Fail / Chưa đủ dữ liệu |
| NetworkPolicy | Allow/deny dự kiến | Allow/deny thực tế | Pass / Fail / Chưa đủ dữ liệu |
| PVC/CSI | Bind, attach, mount, I/O | Bind, attach, mount, I/O | Pass / Fail / Chưa đủ dữ liệu |
| HPA/metrics | Conditions, replica, metric | Conditions, replica, metric | Pass / Fail / Chưa đủ dữ liệu |
| Rollout/SLO | Ready/available, errors, p99 | Ready/available, errors, p99 | Pass / Fail / Chưa đủ dữ liệu |
| Stateful/backup nếu có | Recovery/quorum/snapshot | Recovery/quorum/snapshot | Pass / Fail / Chưa đủ dữ liệu |

Không tự điền `Pass` cho các mục không có phép đo. Một phép thử chưa thực hiện phải được ghi rõ owner và kế hoạch kiểm chứng bổ sung.

## 12. Phản ứng khi kiểm chứng thất bại và quản lý rollback

### 12.1. Khoanh vùng trước khi hành động

Nếu một gate thất bại, trước hết xác định lớp lỗi và **dừng thay đổi tiếp theo có thể mở rộng ảnh hưởng**. Ghi:

```text
Cluster/context:       <cluster>
Upgrade phase:         control-plane / addon / node-pool / workload
Old version/image:     <version>
New version/image:     <version>
Affected scope:        namespace, Node pool, zones, workloads
First failed signal:   Event/metric/error + timestamp
Network result:        DNS / Service / Ingress / policy
Storage result:        PVC/PV/CSI / data safety
Autoscaling result:    APIService / HPA / node provisioner
Application result:    availability / 5xx / latency / state
Baseline comparison:   pre-upgrade value + observation interval
Hypothesis:            <supported vs unknown>
Immediate action:      stop rollout / isolate affected pool / escalate
Recovery validation:   smoke tests + SLO + data consistency
```

Định danh Node/Pod/PVC có UID giúp phân biệt tài nguyên cũ và tài nguyên được thay trong upgrade. Không ghi token, private key, nội dung Secret hoặc dữ liệu cá nhân vào báo cáo.

### 12.2. Không phải mọi thành phần đều rollback giống nhau

| Phạm vi vừa nâng | Đường phục hồi thường dùng | Hạn chế |
| --- | --- | --- |
| Deployment ứng dụng stateless | Rollback image/template/Helm/GitOps revision | Cần xem schema DB/contract/API có tương thích không |
| CNI/CSI addon | Theo ma trận nhà phát hành, node image/driver/controller compatible | Có thể làm mất networking/storage; downgrade không phải lúc nào được hỗ trợ |
| Node pool image/kubelet | Ngừng rollout, đưa Node đã kiểm chứng trở lại, thay bằng image cũ qua node pool | Cần capacity, PDB, drain, PV topology; không tự hạ kubelet ngoài version skew |
| Control plane Kubernetes | Theo quy trình provider hoặc runbook DR | Nhiều managed service không hỗ trợ downgrade; self-managed rollback có rủi ro etcd/API |
| CRD/operator | Storage version migration hoặc phục hồi CR/backup phù hợp | Helm rollback không tự đảo dữ liệu đã migrate |
| Storage backend/data | Snapshot/backup và phục hồi theo ứng dụng | Không được xóa/format/force detach khi writer chưa rõ |
| Metrics/Autoscaling | Phục hồi Metrics API/adapter/controller và giữ capacity | HPA scale có thể bị trễ; không giải quyết tải tức thời chỉ bằng cấu hình HPA |

Với cluster managed, provider có thể quản lý control plane và giới hạn khả năng downgrade; không dùng các lệnh `kubeadm` hay restore etcd từ tài liệu chung nếu không có trách nhiệm và quyền thích hợp. Với self-managed, restore etcd là thao tác có ảnh hưởng toàn trạng thái API; **không** thực hiện chỉ vì một smoke test DNS thất bại.

Rollback một addon còn cần nguồn cấu hình chính thức: nếu Helm release do GitOps quản lý, thay đổi live có thể bị GitOps reconcile lại phiên bản lỗi. Phải sửa desired state ở đúng nguồn và kiểm tra schema/data compatibility.

### 12.3. Phân biệt lỗi đã tồn tại và lỗi do nâng cấp

So sánh với baseline và kiểm chứng theo Node/zone. Nếu PVC Pending từ trước thay đổi và không có Pod consumer với `WaitForFirstConsumer`, đó có thể là trạng thái bình thường. Nếu DNS thất bại đúng lúc CNI cập nhật trên Node mới và Node cũ vẫn hoạt động, có cơ sở mạnh hơn để điều tra bản CNI/kernel mới. Nhưng chỉ có **tương quan thời gian** chưa xác nhận nguyên nhân gốc: cần Event, log, bản diff và phép thử tái hiện an toàn.

### 12.4. Chốt go/no-go có chứng cứ

Một nâng cấp chỉ nên được chấp nhận sau khi:

- Các lớp mạng, storage và autoscaling **đã được kiểm chứng bằng phép thử hợp lệ**.
- Workload quan trọng đạt SLO, readiness và tính toàn vẹn dữ liệu theo định nghĩa của owner.
- Node mới đã thực sự chạy workload, không chỉ đăng ký và Ready.
- Không tồn tại lỗi chưa phân loại có mức độ ảnh hưởng vượt ngưỡng.
- Có phương án theo dõi lỗi trễ và người nhận chuyển giao sau cửa sổ triển khai.
- Phiên bản và thay đổi cấu hình được ghi lại, không drift với GitOps/IaC/provider.

**Không nên ép trạng thái “xanh” bằng cách tắt probe, NetworkPolicy, PDB hoặc xóa PVC.** Các biện pháp đó có thể làm kiểm thử đạt nhưng che hỏng hóc hoặc gây mất dữ liệu.

## 13. Câu hỏi tự kiểm tra

1. Tại sao Node `Ready=True` và `kubectl rollout status` thành công chưa đủ kết luận nâng cấp Kubernetes thành công ở tầng ứng dụng?
2. Một Pod mới không resolve được tên Service; bạn sẽ phân biệt lỗi CoreDNS, CNI Node mới, `resolv.conf` và NetworkPolicy bằng những phép thử nào?
3. PVC đã `Bound`, nhưng Pod ở `ContainerCreating` sau khi thay Node. Tại sao cần phân biệt `FailedAttachVolume` và `FailedMount`?
4. Với StorageClass `WaitForFirstConsumer`, PVC Pending khi chưa có Pod tiêu thụ có nhất thiết là lỗi do upgrade không?
5. `kubectl top` lỗi nhưng ứng dụng vẫn phục vụ. Bạn sẽ kiểm tra Metrics API/HPA và kế hoạch giữ capacity thế nào?
6. HPA tăng desired replicas lên 10, nhưng 4 Pod mới Pending. Những nguồn dữ liệu nào giúp xác định lỗi scheduler, node provisioner hay CNI?
7. Vì sao không nên dùng mỗi `GET /health` thành công để kết luận một database StatefulSet đã phục hồi dữ liệu đúng?
8. Khi drain Node, Service vẫn có DNS ổn định nhưng client nhận `connection reset`. Đây có thể là hành vi mạng nào và ứng dụng cần thiết kế cơ chế gì để an toàn?
9. Tại sao rollback Helm operator sau khi CRD storage version đã migrate có thể không khôi phục được hành vi ban đầu?
10. Một kiểm thử `kubectl get hpa` Pass nhưng autoscaling chưa từng chạy trong cửa sổ kiểm chứng. Báo cáo nên ghi trạng thái gì và cần follow-up ra sao?
11. Nếu chỉ Pod trên Node đã nâng phiên bản kernel bị lỗi CSI mount, nên dừng hoạt động nào và tìm bằng chứng ở đâu?
12. Tại sao việc kiểm chứng cả luồng NetworkPolicy **bị cấm** quan trọng không kém luồng được phép?

**Kết quả cần đạt:** sau một lần nâng Kubernetes, người học có thể đối chiếu baseline, xác minh từng lớp **API/Node → mạng → storage → metrics/autoscaling → ứng dụng/SLO**, thực hiện smoke test có kiểm soát, nhận diện lỗi do Pod/Node/add-on/driver và biết lúc nào phải dừng, chuyển tuyến hoặc khôi phục an toàn. Trạng thái mong muốn được Kubernetes reconcile liên tục, nhưng chỉ **kiểm chứng chức năng thật và dữ liệu đúng qua nhiều failure domain** mới chứng minh được cụm đã sẵn sàng phục vụ sau nâng cấp.
