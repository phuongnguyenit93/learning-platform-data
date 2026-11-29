# Đăng ký node, trạng thái condition và tài nguyên có thể cấp phát

## 1. Từ máy chủ đến Kubernetes Node

Trong Kubernetes, **Node** là máy vật lý hoặc máy ảo cung cấp tài nguyên để chạy Pod. Control plane lưu đối tượng Node và dùng các thông tin về **trạng thái**, **nhãn**, **taint** và **tài nguyên có thể cấp phát** để quyết định workload có thể chạy ở đâu. Trên Node, **kubelet** phối hợp với container runtime và các thành phần liên quan để thực thi trạng thái mong muốn mà control plane giao.

Một máy chủ mới được tạo không tự động trở thành Node có thể nhận Pod. Nó phải có đường kết nối, danh tính được tin cậy, kubelet hoạt động, runtime và mạng Pod sẵn sàng. Ngay cả khi đối tượng Node đã xuất hiện trong API Server, Node vẫn có thể `NotReady` hoặc không được phép schedule.

Đây là nền tảng của chương **Vận hành node**: hiểu cách Node gia nhập cluster, cách xác định Node có khỏe và schedulable hay không, và cách phân biệt **capacity**, **allocatable**, **resource requests** với **usage**. Những khái niệm này giúp triển khai, cập nhật, giám sát, xử lý sự cố Pod/Deployment và vận hành cluster an toàn theo nguyên tắc *desired state*.

**Sau bài này, bạn có thể:**

- Giải thích chuỗi đăng ký Node, TLS bootstrap, Node object, kubelet heartbeat và Node Lease.
- Đọc đúng các condition `Ready`, `MemoryPressure`, `DiskPressure`, `PIDPressure` và `NetworkUnavailable`.
- Phân biệt `Ready`, `SchedulingDisabled`, `spec.unschedulable`, taints và tolerations.
- Tính ví dụ `allocatable` và giải thích vì sao scheduler báo `Insufficient cpu` dù CPU thực dùng còn thấp.
- Dùng các lệnh `kubectl` chỉ đọc để kiểm tra Node, Pod, Events và nguyên nhân không thể schedule.
- Lựa chọn bước xử lý phù hợp khi Node không đăng ký, `NotReady`, chịu áp lực tài nguyên hoặc được cordon.

## 2. Node nằm ở đâu trong kiến trúc Kubernetes?

```mermaid
flowchart TD
    OP["Người vận hành / automation<br/>kubeadm, cloud, provisioning"] --> HOST["Máy chủ / VM"]
    HOST --> KL["kubelet"]
    HOST --> CR["Container runtime<br/>containerd / CRI tương thích"]
    KL -->|"API: đăng ký Node,<br/>cập nhật Node status và Lease"| API["Kubernetes API Server"]
    API --> ETCD["etcd / lưu trạng thái API"]
    API --> NC["Node controller<br/>giám sát heartbeat, lifecycle"]
    API --> SCH["kube-scheduler<br/>lọc và chấm điểm Node"]
    SCH -->|"Binding Pod → Node"| API
    API -->|"Pod đã được gán"| KL
    KL -->|"CRI"| CR
    CR --> POD["Container của Pod"]
```

Các vai trò cần phân biệt:

| Thành phần | Trách nhiệm liên quan Node |
| --- | --- |
| **kubelet** | Đăng ký/cập nhật Node, báo cáo tình trạng, đồng bộ Pod được gán vào Node |
| **Container runtime** | Tạo và chạy container qua CRI theo yêu cầu kubelet |
| **API Server** | Cung cấp giao diện lưu và truy vấn đối tượng Node, Pod, Lease, Event |
| **Node controller** | Theo dõi khả năng liên lạc, xử lý Node không phản hồi và các tác động theo vòng đời |
| **kube-scheduler** | Chọn Node phù hợp cho Pod chưa được gán dựa trên điều kiện và ràng buộc |
| **Cloud controller / node provisioning** | Tùy môi trường, quản lý vòng đời máy, địa chỉ, thông tin cloud provider và khởi tạo Node |

Đường kết nối kubelet → API Server là đường điều khiển quan trọng. Kubelet không cần liên hệ trực tiếp với scheduler để xin từng Pod; scheduler ghi quyết định gán Pod thông qua Kubernetes API.

Một Node có thể được tạo thủ công qua Node object, nhưng mô hình thông thường là **kubelet tự đăng ký** khi được cấu hình và xác thực hợp lệ. Cơ chế cấp máy và gia nhập cluster khác nhau giữa kubeadm, managed Kubernetes, autoscaler và nền tảng on-premises; không giả định lệnh `kubeadm join` áp dụng được ở mọi nơi.

## 3. Chuỗi đăng ký Node và điều kiện tiên quyết

### 3.1. Từ host mới đến Node `Ready`

```mermaid
flowchart TD
    A["Host mới được cấp phát"] --> B["Hệ điều hành, CRI,<br/>kubelet, mạng, thời gian"]
    B --> C["Kubelet có cấu hình kết nối<br/>API Server và danh tính"]
    C --> D["Xác thực / TLS bootstrap<br/>nếu dùng"]
    D --> E["Kubelet tạo hoặc cập nhật<br/>Node object"]
    E --> F["Node status + Lease heartbeat"]
    F --> G{"Runtime và mạng Pod<br/>đã sẵn sàng?"}
    G -->|Không| H["Node đăng ký nhưng NotReady"]
    G -->|Có| I["Ready=True"]
    I --> J{"Unschedulable/taint/<br/>resource constraints?"}
    J -->|Có| K["Chưa chắc nhận Pod mới"]
    J -->|Không| L["Có thể là ứng viên scheduling"]
```

**Các điều kiện tiên quyết phổ biến:**

1. Host có CPU/RAM, thiết bị và hệ điều hành tương thích yêu cầu của cluster; container runtime hỗ trợ **Container Runtime Interface (CRI)** và phù hợp cấu hình cgroup.
2. Kubelet có địa chỉ API Server và trust bundle/CA đúng; đường mạng từ Node đến API Server thông suốt.
3. Kubelet có danh tính được cấp quyền tương ứng. Với kubeadm, thường có bước bootstrap certificate và kubeconfig; các nền tảng khác có thể dùng cơ chế provisioning riêng.
4. Node có tên định danh nhất quán, hostname/DNS thích hợp, thời gian đồng bộ, và khi cần có nhãn/taint hợp lý.
5. Hệ thống mạng Pod (CNI), runtime và các phụ thuộc của kubelet đủ sẵn sàng để Node chuyển sang `Ready`.

**Đăng ký thành công không đồng nghĩa `Ready=True`.** API Server có thể đã lưu Node trong khi CNI chưa khởi tạo, runtime chưa đáp ứng hoặc kubelet đang báo lỗi.

### 3.2. Xác thực kubelet và TLS bootstrap

Trong một cụm kubeadm, kubelet mới thường dùng credential bootstrap giới hạn để yêu cầu chứng chỉ client qua **CertificateSigningRequest (CSR)**. Theo chính sách cluster, CSR hợp lệ được phê duyệt và ký; kubelet sau đó dùng chứng chỉ để giao tiếp với API Server. Kubelet có thể tiếp tục xoay vòng chứng chỉ client nếu được cấu hình và cấp quyền.

Ví dụ hình thức lệnh tham gia cluster được cung cấp bởi control plane:

```bash
# Minh họa cú pháp; chỉ chạy trên host được cấp phép
# với endpoint, token và CA hash do quản trị cluster cung cấp.
sudo kubeadm join <control-plane-host>:6443 \
  --token <bootstrap-token> \
  --discovery-token-ca-cert-hash sha256:<ca-public-key-hash>
```

Các chỗ giữ chỗ trong lệnh không phải giá trị sử dụng trực tiếp. Bootstrap token là credential có giới hạn quyền/thời hạn và phải được quản lý như secret. Hash của CA giúp quá trình discovery xác thực đúng trust anchor; không được bỏ kiểm tra CA hoặc phê duyệt CSR không rõ nguồn để "cho Node lên nhanh".

**Lưu ý bảo mật:** Kubernetes có cơ chế **Node authorizer** và **NodeRestriction admission plugin** để giới hạn quyền của danh tính kubelet đối với những đối tượng và trường cho phép. Quyền cụ thể còn tùy cấu hình của cluster. Tên Node gắn với danh tính kubelet cần nhất quán; tạo trùng tên với Node khác có thể gây nhầm lẫn quyền truy cập và vòng đời đối tượng.

### 3.3. Những dấu mốc cần phân biệt

| Mốc | Bằng chứng tiêu biểu | Không suy ra được |
| --- | --- | --- |
| Host đã cấp phát | Máy/VM tồn tại trong provider | Kubelet đã xác thực Kubernetes |
| Kubelet đã kết nối | Kubelet log, CSR, API access | Node đã có mạng Pod hoạt động |
| Node object đã tạo | `kubectl get nodes` có tên Node | Node hiện đang Ready |
| Node có Lease heartbeat | Lease đang được renew | Tất cả ứng dụng/volume đều khỏe |
| `Ready=True` | Node condition báo sẵn sàng | Chắc chắn mọi Pod mới đều schedule được |
| Pod được gán Node | Pod `spec.nodeName` | Container đã khởi động và phục vụ request |

Đừng dùng một tín hiệu để thay thế toàn bộ chuỗi. Đặc biệt, máy ảo "đang chạy" từ dashboard cloud không chứng minh Node đã đăng ký với API Server.

## 4. Kiểm tra Node object sau đăng ký

### 4.1. Lệnh quan sát cơ bản

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get node worker-1 -o yaml
kubectl describe node worker-1
```

Trong đầu ra cần tìm:

- **`metadata.name`, `metadata.uid`, `creationTimestamp`:** danh tính và vòng đời đối tượng Node.
- **`metadata.labels`:** kiến trúc, hệ điều hành, zone, node pool và nhãn do hệ thống/đơn vị vận hành gán.
- **`spec.taints`, `spec.unschedulable`, `spec.providerID`:** ràng buộc scheduling, trạng thái cordon và định danh cloud provider nếu có.
- **`status.addresses`, `status.nodeInfo`:** địa chỉ Node, kubelet version, OS/image, container runtime version.
- **`status.conditions`:** health/pressure được kubelet và controller báo cáo.
- **`status.capacity`, `status.allocatable`:** tổng tài nguyên được công bố và phần có thể cấp phát cho Pod.

`kubectl get nodes -o wide` là góc nhìn tổng quan. `kubectl describe node` cung cấp thêm Conditions, Taints, Allocated resources, danh sách Pod đang chạy và Events khi có.

Ví dụ đầu ra minh họa:

```text
NAME       STATUS   ROLES    AGE   VERSION    INTERNAL-IP
worker-1   Ready    <none>   4d    v1.xx.y    10.10.4.21
worker-2   NotReady <none>   2h    v1.xx.y    10.10.4.22
worker-3   Ready    <none>   18d   v1.xx.y    10.10.4.23
```

`v1.xx.y` chỉ là ký hiệu phiên bản minh họa. Tùy phiên bản `kubectl`, trường `STATUS` cũng có thể hiển thị thêm `SchedulingDisabled` khi Node bị cordon.

### 4.2. Đọc Node Lease và heartbeat

Kubelet thường cập nhật **Lease** trong namespace `kube-node-lease` để gửi heartbeat nhẹ hơn so với cập nhật toàn bộ Node status:

```bash
kubectl -n kube-node-lease get leases
kubectl -n kube-node-lease get lease worker-1 -o yaml
```

Lease thường có tên tương ứng Node và các trường như `spec.holderIdentity`, `spec.renewTime`. Các khoảng heartbeat/timeout thực tế phụ thuộc cấu hình kubelet và node controller, không nên suy khoảng thời gian cố định từ một hệ thống khác.

| Tín hiệu | Ý nghĩa |
| --- | --- |
| `Lease.spec.renewTime` mới | Kubelet hoặc actor tương ứng vẫn có khả năng làm mới heartbeat ở thời điểm đó |
| Lease cũ lâu | Có thể mất đường mạng tới API Server, kubelet dừng/hung hoặc API bị quá tải |
| Node `Ready=False` | Kubelet/controller đã báo Node không đủ điều kiện Ready |
| Node `Ready=Unknown` | Control plane không xác định trạng thái hiện tại, thường vì mất heartbeat |

Lease và Condition phải được đối chiếu; một Lease đang renew không tự đảm bảo kubelet đã đồng bộ Pod thành công. Nếu đồng hồ giữa máy bị lệch, việc đọc timestamp cũng có thể gây nhầm lẫn.

### 4.3. Node object và máy chủ có thể có vòng đời khác nhau

Một máy được thay thế nhưng sử dụng lại tên `worker-1` có thể tạo ra Node object/UID mới hoặc khiến quá trình đăng ký đụng trạng thái cũ. Khi phân tích sự cố lịch sử, lưu **Node name, Node UID, provider ID, thời gian tạo và Pod UID**, thay vì chỉ đọc tên hiện tại.

Trong cluster do nhà cung cấp quản lý, Node có thể bị tự động thay thế do nâng cấp, autoscaling hoặc chính sách node pool. Người vận hành nên xem log và lịch sử provisioning/upgrade của nền tảng tương ứng, đồng thời tránh tự tạo Node object hoặc đổi kubelet identity ngoài quy trình được hỗ trợ.

## 5. Hiểu các Node condition

Condition là tập trạng thái được phản ánh trong `status.conditions` của Node. Mỗi condition thường có `type`, `status` (`True`, `False` hoặc `Unknown`), `reason`, `message`, `lastHeartbeatTime` và `lastTransitionTime`.

### 5.1. Bảng diễn giải condition

| Condition | `True` thường có nghĩa | Trạng thái bình thường cần kỳ vọng |
| --- | --- | --- |
| **`Ready`** | Node có thể tiếp nhận và vận hành Pod theo đánh giá của kubelet | `True` |
| **`MemoryPressure`** | Node đang chịu áp lực bộ nhớ theo tín hiệu kubelet | `False` |
| **`DiskPressure`** | Node đang chịu áp lực dung lượng/inode của filesystem được kubelet giám sát | `False` |
| **`PIDPressure`** | Node chịu áp lực số lượng process ID | `False` |
| **`NetworkUnavailable`** | Mạng Node chưa được cấu hình hoặc báo không khả dụng | `False` nếu condition được hệ thống cung cấp |

Không phải mọi cluster đều có `NetworkUnavailable` hoặc mọi condition đều xuất hiện theo cùng cách; component/cloud/CNI có thể quyết định việc báo condition đó.

**Điểm dễ nhầm:** `Ready=True` là tốt, trong khi `MemoryPressure=True` hoặc `DiskPressure=True` là cảnh báo. Không thể dùng quy tắc "mọi condition phải True" để kiểm tra sức khỏe Node.

### 5.2. Đọc condition và timestamp

```bash
kubectl get node worker-1 -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.lastTransitionTime}{"\n"}{end}'

kubectl describe node worker-1
```

`lastTransitionTime` cho biết lần gần nhất condition đổi trạng thái; nó không phải lúc gần nhất kubelet gửi heartbeat. `lastHeartbeatTime` mô tả thời điểm báo condition, nhưng ở nhiều môi trường heartbeat tần suất cao đi qua Lease; vì vậy không nên kết luận Node mất kết nối chỉ vì `lastHeartbeatTime` trông cũ khi Lease đang được renew.

### 5.3. `Ready=False` và `Ready=Unknown` khác nhau

Ví dụ:

- **`Ready=False`:** kubelet vẫn có thể liên hệ API Server và báo container runtime hoặc network plugin chưa sẵn sàng.
- **`Ready=Unknown`:** node controller không nhận đủ tín hiệu cập nhật để xác định trạng thái, có thể do kubelet ngừng, Node mất mạng, API connection lỗi hoặc host không còn hoạt động.

Giải pháp khác nhau. Với `False`, ưu tiên reason/message trong Node condition, kubelet log, CRI/CNI. Với `Unknown`, phải kiểm tra đường liên lạc, Lease, trạng thái host và control plane trước khi chẩn đoán sâu vào container.

```text
Ví dụ minh họa:
Ready=False   reason=KubeletNotReady
               message=container runtime network not ready ...

Ready=Unknown reason=NodeStatusUnknown
               message=Kubelet stopped posting node status ...
```

Thông điệp cụ thể thay đổi theo phiên bản và tình huống; không dùng string matching duy nhất để định nghĩa lỗi.

### 5.4. Áp lực tài nguyên ở cấp Node

Khi kubelet nhận thấy áp lực tài nguyên, nó có thể báo các condition tương ứng và thực hiện cơ chế eviction nhằm giải phóng tài nguyên:

- **`MemoryPressure`:** khả dụng bộ nhớ thấp; kubelet có thể thu hồi tài nguyên hoặc evict Pod theo policy.
- **`DiskPressure`:** filesystem chứa image, container writable layer, logs hoặc ephemeral data thiếu block/inode; không mặc định là PVC đã đầy.
- **`PIDPressure`:** lượng PID đang dùng tiến gần giới hạn, khiến việc tạo process/container có thể thất bại.

Condition mô tả áp lực Node, không luôn chỉ ra Pod gây ra áp lực. Cần đối chiếu usage, resource requests/limits, Event và workload thực tế.

## 6. `Ready`, `SchedulingDisabled`, taint và toleration

Khi chạy:

```bash
kubectl get nodes
```

Bạn có thể thấy Node `Ready,SchedulingDisabled`. Đây **không phải** một condition `Ready` mới. `SchedulingDisabled` thể hiện Node được đặt `spec.unschedulable: true`, thường do lệnh `kubectl cordon` hoặc quy trình bảo trì.

| Trường hợp | Node `Ready` | Có được scheduler chọn cho Pod mới? |
| --- | --- | --- |
| Healthy, không cordon, đủ tài nguyên/ràng buộc | `True` | Có thể |
| Đã cordon | Có thể vẫn `True` | Pod thông thường không được schedule mới lên Node |
| `NotReady` | `False`/`Unknown` | Pod thông thường không được schedule lên |
| Có taint `NoSchedule` mà Pod không toleration | Có thể `True` | Không |
| `Ready=True` nhưng thiếu CPU/RAM allocatable | `True` | Không với Pod yêu cầu quá tài nguyên còn lại |

### 6.1. Taint và toleration

Node có thể mang taint:

```text
node.kubernetes.io/not-ready:NoSchedule
node.kubernetes.io/unreachable:NoSchedule
node.kubernetes.io/memory-pressure:NoSchedule
node.kubernetes.io/disk-pressure:NoSchedule
node.kubernetes.io/pid-pressure:NoSchedule
```

Đây là những **ví dụ về taint theo condition**. Control plane có thể thêm hoặc gỡ taint tùy trạng thái, và `NoExecute` có thể được dùng để xử lý Pod đang chạy khi Node `NotReady` hoặc unreachable. Cụ thể taint hiện hữu cần kiểm tra trực tiếp:

```bash
kubectl get node worker-1 -o jsonpath='{.spec.taints}{"\n"}'
kubectl describe node worker-1
```

Taint quy định tác dụng của Node đối với Pod; **toleration** cho phép Pod chịu một taint tương ứng nhưng **không đảm bảo được schedule** nếu còn thiếu tài nguyên, sai affinity, PVC không phù hợp hoặc Pod không thỏa điều kiện khác.

Với `not-ready` và `unreachable` có effect `NoExecute`, Kubernetes thường tự thêm toleration thời hạn **300 giây** vào Pod không khai báo toleration tương ứng. Đây là hành vi mặc định có thể được điều chỉnh bằng cấu hình admission/Pod; Pod có toleration vô hạn hoặc các cơ chế điều khiển đặc biệt có thể được xử lý khác.

### 6.2. Cordon và drain phục vụ bảo trì

Đọc và thay đổi phải được phân biệt:

```bash
# Chỉ đọc:
kubectl get node worker-1 -o jsonpath='{.spec.unschedulable}{"\n"}'
kubectl describe node worker-1

# Các lệnh dưới đây THAY ĐỔI cluster, chỉ dùng trong quy trình bảo trì:
kubectl cordon worker-1
kubectl drain worker-1 --ignore-daemonsets
kubectl uncordon worker-1
```

- **`cordon`:** đánh dấu Node unschedulable đối với Pod thông thường; không xóa Pod đang chạy.
- **`drain`:** cố gắng evict các Pod được hỗ trợ để bảo trì; phụ thuộc PodDisruptionBudget, controller owner, volume, DaemonSet và chính sách admission. Drain có thể bị chặn hoặc ảnh hưởng availability.
- **`uncordon`:** cho phép scheduler xem xét Node trở lại; vẫn cần `Ready=True`, đủ tài nguyên và không có taint/ràng buộc chặn scheduling.

**Cảnh báo thao tác:** `drain` có thể ảnh hưởng dịch vụ, dữ liệu tạm và Pod đơn lẻ. Không tự thêm `--force`, `--disable-eviction` hoặc `--delete-emptydir-data` khi chưa đánh giá PDB, tính sẵn sàng và mất dữ liệu. Với Node do autoscaler/provider quản lý, thực hiện theo runbook của nền tảng.

## 7. Capacity, allocatable, request, limit và usage

### 7.1. Định nghĩa

| Thuật ngữ | Cấp quan sát | Ý nghĩa |
| --- | --- | --- |
| **Capacity** | Node `status.capacity` | Tổng tài nguyên Node được kubelet công bố |
| **Allocatable** | Node `status.allocatable` | Phần tài nguyên được phép cấp phát cho Pod sau các khoản dự trữ và chính sách Node |
| **Request** | Pod/container spec | Lượng tài nguyên dùng cho scheduling và đảm bảo tương đối |
| **Limit** | Container spec | Giới hạn thực thi được cấu hình cho tài nguyên liên quan |
| **Usage** | Metric thực tế | CPU, memory, ephemeral storage... đang sử dụng tại một thời điểm |
| **Free capacity theo scheduler** | Suy từ allocatable và Pod requests đã được tính | Phần yêu cầu còn có thể gán, không bằng idle CPU trong `kubectl top` |

`status.allocatable` thường nhỏ hơn `status.capacity` vì một phần CPU, bộ nhớ hoặc ephemeral storage được dự trữ cho hệ điều hành, kubelet/runtime và các ngưỡng eviction. Với tài nguyên `pods`, allocatable phản ánh số Pod tối đa được kubelet công bố; không có nghĩa mọi Pod đều có kích thước tài nguyên bằng nhau.

Với CPU, **`1 CPU` = một core/vCPU Kubernetes**, `1000m` bằng 1 CPU. Memory và ephemeral-storage thường ghi theo đơn vị byte/`Ki`, `Mi`, `Gi`. Các lượng tài nguyên khác có thể gồm `hugepages-2Mi`, GPU hay extended resources do thiết bị plugin xuất bản.

### 7.2. Ví dụ tính allocatable

Giả sử Node công bố:

| Tài nguyên | Capacity | Dự trữ minh họa | Allocatable |
| --- | ---: | ---: | ---: |
| CPU | 8 CPU = 8000m | 300m kube + 200m system | **7500m** |
| Memory | 32 GiB | 1 GiB kube + 1 GiB system + 1 GiB dành cho eviction | **29 GiB** |
| Pods | 110 | Giới hạn Pod do kubelet công bố | **110** |

Ở đây số liệu hoàn toàn minh họa; cách kubelet tính dự trữ, eviction threshold và giới hạn Pod phụ thuộc cấu hình thực tế. Không lấy các con số này làm mặc định cho mọi Kubernetes distribution.

Về mặt khái niệm:

```text
Node Allocatable ≈ Node Capacity
                 - kubeReserved
                 - systemReserved
                 - phần tài nguyên dự phòng theo eviction threshold
```

Không phải mọi tài nguyên đều có các khoản trừ giống nhau; hãy đọc giá trị `status.allocatable` mà kubelet công bố thay vì tự suy từ kích thước máy ảo.

### 7.3. Ví dụ scheduler từ chối Pod dù CPU đang rảnh

Node có **7500m CPU allocatable**. Các Pod đã gán trên Node có tổng CPU requests là **7200m**. Pod mới khai báo `requests.cpu: 500m`.

```text
Tổng requests nếu gán thêm = 7200m + 500m = 7700m
CPU allocatable         = 7500m
Chênh lệch              = 200m
=> Node này không đáp ứng CPU request của Pod mới.
```

Kể cả khi `kubectl top node` chỉ thấy Node thực dùng **1800m**, scheduler thông thường vẫn không coi đây là 5700m "slot" để bỏ qua các requests đã cấp. Scheduling dựa trên **requests được tính** và allocatable, cùng các điều kiện Node/Pod khác.

Đối với memory, nếu Node có 29 GiB allocatable và tổng memory request đã chiếm 28 GiB, Pod mới request 2 GiB sẽ không được đặt lên Node đó, dù memory usage hiện tại thấp hơn nhiều.

Trong tính toán thực tế cần chú ý **Pod overhead**, cách gộp requests của init container và app container, và các trường hợp đặc biệt như Pod-level resources nếu phiên bản/feature hỗ trợ. Đối với init container thông thường, scheduler không đơn giản cộng tất cả init-container requests với mọi app-container requests theo cùng một cách; dùng kết quả scheduling thực và spec để đánh giá chính xác.

### 7.4. Limit không phải điều kiện chính để đặt Pod

Ví dụ Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: cpu-demo
  namespace: lab
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: "250m"
          memory: "128Mi"
        limits:
          cpu: "1"
          memory: "512Mi"
```

Scheduler thường sử dụng **request CPU 250m và memory 128Mi** cho quyết định xếp chỗ, không cộng toàn bộ limit `1 CPU/512Mi` như mức cấp phát bắt buộc. CPU limit có thể dẫn đến throttling nếu tiến trình cố dùng vượt quota; memory limit có thể dẫn đến OOM kill nếu vượt mức được áp dụng.

Với container không khai báo request nhưng có limit, Kubernetes có thể sử dụng limit làm request mặc định theo quy tắc của tài nguyên và admission; LimitRange cũng có thể chèn defaults. Vì vậy hãy kiểm tra **Pod spec đã được API Server chấp nhận**, không chỉ manifest Git ban đầu.

Requests/limits giúp đặt và giới hạn workload, nhưng không tự bảo đảm throughput/latency. Một Pod đã schedule được vẫn có thể lỗi do mạng, volume, image, quyền truy cập hoặc phụ thuộc ứng dụng.

### 7.5. CPU/memory không phải toàn bộ điều kiện scheduling

Node còn nhiều CPU/RAM vẫn có thể không đáp ứng Pod vì:

- `nodeSelector`, node/pod affinity, topology spread constraints hoặc zone không phù hợp.
- Taint không được Pod toleration.
- PVC chưa `Bound`, volume node affinity hoặc ràng buộc attach/multi-attach.
- Giới hạn số Pod (`pods allocatable`), số IP Pod từ CNI hoặc tài nguyên mở rộng (GPU, hugepages).
- Namespace ResourceQuota, admission policy hay điều kiện điều phối khác ngăn Pod được tạo/được chấp nhận.
- Node ở trạng thái unschedulable hoặc condition không phù hợp.

**ResourceQuota** thường được kiểm tra ở admission khi tạo/cập nhật Pod; thông báo lỗi có thể xuất hiện trước khi scheduler có cơ hội xét Node. Đừng quy mọi Pod `Pending` thành lỗi Node allocatable.

## 8. Đọc capacity và allocatable bằng kubectl

### 8.1. Lấy số liệu từ Node API

```bash
kubectl get node worker-1 -o jsonpath='{.status.capacity.cpu}{"\n"}{.status.allocatable.cpu}{"\n"}'

kubectl get node worker-1 -o jsonpath='{.status.capacity.memory}{"\n"}{.status.allocatable.memory}{"\n"}'

kubectl get node worker-1 -o jsonpath='{.status.capacity.pods}{"\n"}{.status.allocatable.pods}{"\n"}'

kubectl get nodes -o custom-columns=NAME:.metadata.name,CPU_CAP:.status.capacity.cpu,CPU_ALLOC:.status.allocatable.cpu,MEM_CAP:.status.capacity.memory,MEM_ALLOC:.status.allocatable.memory,PODS:.status.allocatable.pods
```

CPU có thể hiển thị là `8` hoặc `7500m`, memory có thể là `Ki` hoặc đơn vị được API trả về. Đừng đọc chuỗi `Ki` như `Mi` hoặc tự chia không thống nhất.

### 8.2. Đọc resource requests đã cấp trên Node

```bash
kubectl describe node worker-1
```

Phần `Allocated resources` thường cho thấy tổng requests và limits của các Pod đang được tính trên Node, ví dụ:

```text
Allocated resources:
  (Total limits may be over 100 percent, i.e., overcommitted.)
  Resource           Requests       Limits
  --------           --------       ------
  cpu                7200m (96%)    11000m (146%)
  memory             27Gi (93%)     36Gi (124%)
```

Phần trăm ở đây thường tương quan với **allocatable**, không phải usage. Tổng limit vượt 100% không tự chứng minh Node đang quá tải; đó là mức overcommit được khai báo. Khi Pod mới bị `Pending` vì tài nguyên, cần đối chiếu phần này với request của Pod đang chờ và các Node ứng viên.

**DaemonSet Pods** cũng dùng CPU/RAM, tính vào requests đã đặt trên Node. Khi thiết kế capacity cho workload ứng dụng, phải tính cả kube-system agents, CNI, log collector và monitoring DaemonSet.

### 8.3. So sánh với usage thực tế

```bash
kubectl top nodes
kubectl top node worker-1
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-1
```

`kubectl top` cần Resource Metrics API (thường được Metrics Server cung cấp) và hiển thị **CPU/memory usage gần hiện tại**, không thay cho `status.allocatable`. Khi Metrics API chưa sẵn sàng, `kubectl top` lỗi nhưng không tự chứng minh Node thiếu tài nguyên.

Hai nhóm câu hỏi khác nhau:

- **"Tại sao Pod không schedule?"** → Node allocatable, tổng requests, Conditions, Taints, Pod Events và scheduling constraints.
- **"Node có đang chịu tải cao?"** → Usage theo thời gian, pressure conditions, metric về memory/disk/PID và workload.

Một Node có nhiều request đã cấp nhưng usage thấp có thể đang được đặt trước tài nguyên hợp lệ cho các workload cần burst. Muốn right-size request, phải quan sát tải theo thời gian và yêu cầu SLO của ứng dụng, không chỉ một lần chạy `top`.

## 9. Kubelet reservations và tác động tới allocatable

Kubelet có thể được cấu hình để dự trữ tài nguyên cho tiến trình hệ thống và Kubernetes node agents:

```yaml
# Trích đoạn cấu hình KubeletConfiguration minh họa,
# không phải manifest API để kubectl apply.
kubeReserved:
  cpu: "300m"
  memory: "1Gi"
  ephemeral-storage: "1Gi"
systemReserved:
  cpu: "200m"
  memory: "1Gi"
  ephemeral-storage: "1Gi"
evictionHard:
  memory.available: "1Gi"
  nodefs.available: "10%"
  imagefs.available: "15%"
maxPods: 110
```

Trong ví dụ này:

- **`kubeReserved`** dành tài nguyên cho kubelet, container runtime và một số thành phần Kubernetes cấp node theo policy.
- **`systemReserved`** dành tài nguyên cho hệ điều hành và các daemon ngoài Kubernetes.
- **`evictionHard`** định nghĩa ngưỡng áp lực khiến kubelet thực hiện thu hồi/eviction theo cơ chế hỗ trợ.
- **`maxPods`** ảnh hưởng số Pod tối đa được quảng bá và các giới hạn vận hành liên quan.

Đây là **cấu hình khái niệm, không áp dụng nguyên xi**. Khi thay đổi các ngưỡng eviction, cần đọc đầy đủ cấu hình đang chạy vì tùy phiên bản/cách thiết lập, cung cấp một tập ngưỡng mới có thể thay thế defaults ngoài ý muốn. Ý nghĩa chi tiết của Node Allocatable và enforcement (ví dụ `enforceNodeAllocatable`) cũng phụ thuộc kubelet và cấu hình cgroup.

Kubernetes không tự biến CPU/RAM đã reserve thành tài nguyên vật lý riêng biệt. Reservation ảnh hưởng lượng scheduler có thể cấp phát; việc bảo đảm giới hạn hệ thống thực tế còn liên quan tới cgroup, cách dịch vụ chạy và enforcement. Nếu kubelet/system daemon tiêu thụ vượt dự trữ, Node vẫn có thể chịu pressure.

Thay đổi cấu hình kubelet là thao tác hạ tầng cần quy trình nâng cấp/rollout node pool; không sửa trực tiếp hàng loạt Node production khi chưa đánh giá capacity và tác động tới Pod đang chạy.

## 10. Quy trình chẩn đoán Node không đăng ký hoặc `NotReady`

### 10.1. Trường hợp A: host tồn tại nhưng `kubectl get nodes` không có Node

**Giả thuyết chính:** kubelet chưa kết nối hoặc chưa xác thực thành công.

Trình tự kiểm tra:

1. Xác nhận đúng cluster/context, thời điểm cấp phát host và tên Node dự kiến.
2. Kiểm tra host có kubelet/CRI đang chạy, cấu hình endpoint API Server, DNS, route/firewall và đồng bộ thời gian.
3. Trong cluster, xem CSR đang chờ (nếu dùng TLS bootstrap) và các Event liên quan.
4. Trên host được phép quản trị, đọc log kubelet và lỗi client certificate/connection.
5. Đối chiếu quy trình join của nền tảng (kubeadm, managed node group hoặc provisioning riêng); không đăng ký thủ công Node object để che lỗi xác thực.

Lệnh đọc từ cluster:

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get csr
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Ví dụ đọc log trên host Linux dùng systemd (cần quyền host phù hợp):

```bash
sudo systemctl status kubelet
sudo journalctl -u kubelet --since "2026-11-29 08:00:00 UTC" --no-pager
```

Với managed Kubernetes, việc đọc trực tiếp journal có thể bị hạn chế; dùng cơ chế node diagnostics của provider. Không tự phê duyệt CSR chưa rõ nguồn, bỏ kiểm tra CA hay chia sẻ bootstrap token vào log/ticket.

### 10.2. Trường hợp B: Node đã có object nhưng `Ready=False`

Thu bằng chứng:

```bash
kubectl describe node worker-2
kubectl get node worker-2 -o yaml
kubectl -n kube-node-lease get lease worker-2 -o yaml
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-2
```

Nếu Node condition báo `container runtime network not ready`, kiểm tra trạng thái CRI, CNI configuration, CNI DaemonSet và log tương ứng. Nếu condition báo lỗi kubelet khác, theo reason/message và đối chiếu kubelet journal, runtime và node filesystem.

Đừng mặc định "cứ restart kubelet" hoặc "xóa Node object" là đúng. Nếu CNI chưa thiết lập, runtime sai cgroup driver hoặc kubelet không có quyền truy cập API, Node có thể lại `NotReady` ngay sau khi restart.

### 10.3. Trường hợp C: `Ready=Unknown`, Lease cũ

Hướng điều tra thường là liên lạc:

1. Node còn chạy ở provider/host không? Có sự kiện reboot, drain, autoscaler replacement hoặc mất nguồn?
2. Node còn đường mạng tới control plane không? TLS/certificate còn hợp lệ không?
3. Kubelet đang chạy hay bị OOM/treo? Có node-level pressure?
4. API Server và control plane có đang quá tải khiến nhiều Node đồng loạt mất heartbeat không?
5. Các workload trên Node có bị ảnh hưởng và có Pod trên Node khác đang phục vụ không?

Node controller có thể gắn taint `unreachable` và xử lý Pod theo chính sách Node lifecycle/toleration. Không suy từ mỗi `Unknown` rằng container trên máy chắc chắn đã dừng; control plane có thể đơn giản là **mất khả năng quan sát Node**.

## 11. Chẩn đoán Pressure và Pod `Pending` do scheduling

### 11.1. `MemoryPressure`, `DiskPressure`, `PIDPressure`

```bash
kubectl describe node worker-2
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-2
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl top node worker-2
```

Các bước theo dấu hiệu:

| Node condition | Tín hiệu nên đối chiếu | Hướng điều tra |
| --- | --- | --- |
| `MemoryPressure=True` | Memory usage, kubelet eviction, `OOMKilled`, requests/limits | Memory leak, oversubscription, system daemons |
| `DiskPressure=True` | Node filesystem block/inode, logs, images, writable layer, `emptyDir` | Lưu trữ tạm đầy, image/log retention, node disk |
| `PIDPressure=True` | Process count, fork/thread growth, kubelet/CRI process failures | Worker tạo quá nhiều process/thread, cgroup PID quota |
| `NetworkUnavailable=True` | CNI readiness, route/interface, cloud networking | Mạng Pod chưa sẵn sàng hoặc không được khởi tạo đầy đủ |

Sử dụng `kubectl top` nếu metrics API sẵn sàng; nếu thiếu hoặc Pod không chạy, đối chiếu metric node/kubelet và provider. Không dùng `DiskPressure` để kết luận PVC nào đầy: điều kiện này liên quan filesystem do kubelet giám sát trên Node, trong khi PVC có thể dùng backend độc lập.

### 11.2. Node `Ready=True` nhưng Pod `Pending` vì `Insufficient cpu`

Giả sử Pod `invoice-worker` chưa được schedule:

```bash
kubectl -n billing get pod invoice-worker -o wide
kubectl -n billing describe pod invoice-worker
kubectl describe node worker-1
kubectl get nodes -o custom-columns=NAME:.metadata.name,CPU_ALLOC:.status.allocatable.cpu,MEM_ALLOC:.status.allocatable.memory,PODS:.status.allocatable.pods
```

Thông điệp Event ví dụ:

```text
Warning FailedScheduling
0/3 nodes are available: 2 Insufficient cpu,
1 node(s) had untolerated taint ...
```

Tình huống này có hai nguyên nhân trên các nhóm Node khác nhau: Node không đủ CPU request và Node có taint mà Pod không toleration. Không thể chỉ sửa một taint rồi mặc định Pod sẽ schedule; cần phân tích tất cả Node ứng viên.

**Cách đọc kết quả:**

1. Trong `describe pod`, tìm chính xác `FailedScheduling` reason/message, Pod requests, node selector/affinity và tolerations.
2. Trong `describe node`, xem allocatable, Allocated resources, Taints, Conditions và danh sách Pod đang chạy.
3. So sánh yêu cầu Pod với phần requests còn lại của từng Node hợp lệ.
4. Nếu cần tăng capacity, đánh giá node pool autoscaling, kích thước Node, phân phối workloads và requests đang đặt theo dữ liệu lịch sử.
5. Kiểm tra thêm volume topology, quota và Pod count khi CPU không phải blocker duy nhất.

**Tránh tăng limit hoặc xóa request tùy tiện.** Limit ảnh hưởng thực thi, còn requests giúp scheduler tránh overcommit quá mức cho workload có nhu cầu thực. Right-sizing cần dữ liệu sử dụng theo thời gian, HPA/VPA policy và yêu cầu hiệu năng.

### 11.3. Tình huống D: Node `Ready=True` nhưng `SchedulingDisabled`

Kiểm tra:

```bash
kubectl get node worker-3 -o jsonpath='{.spec.unschedulable}{"\n"}'
kubectl get node worker-3 -o jsonpath='{.spec.taints}{"\n"}'
kubectl describe node worker-3
```

Nếu Node được cordon do bảo trì, khôi phục quyền scheduling chỉ khi người vận hành xác nhận bảo trì kết thúc, Node đã Ready và đủ tài nguyên. `uncordon` là **thao tác thay đổi cluster**; không chạy chỉ vì bảng hiển thị `SchedulingDisabled` mà chưa kiểm tra kế hoạch bảo trì hoặc hoạt động của node autoscaler.

## 12. Tình huống tổng hợp: thêm Node nhưng Deployment vẫn thiếu replica

**Bối cảnh minh họa:** Deployment `checkout` trong namespace `shop-prod` khai báo 6 replica. Cluster trước đó có hai worker gần đầy CPU requests. Hệ thống cấp thêm `worker-3`, nhưng Deployment vẫn chỉ có 4 replica khả dụng.

**Các tín hiệu có thể gặp:**

| Tín hiệu | Phát hiện minh họa | Ý nghĩa |
| --- | --- | --- |
| Provider console | VM `worker-3` đã chạy | Host tồn tại, chưa đủ chứng minh Node Ready |
| `kubectl get nodes` | `worker-3 NotReady` | API đã có Node, nhưng Node chưa sẵn sàng |
| Node condition | `Ready=False`, message CNI not initialized | Phải xử lý mạng Pod trước |
| Node allocatable | `7500m CPU / 29Gi memory` | Tài nguyên dự kiến khi Node sẵn sàng |
| Event `FailedScheduling` | `Insufficient cpu` ở hai Node cũ; `NotReady` ở Node mới | Chưa có Node hợp lệ đáp ứng Pod requests |
| Deployment status | `availableReplicas=4`, `spec.replicas=6` | Desired state chưa hội tụ |

**Hướng xử lý đúng lớp:**

1. Chụp Node conditions và Lease của `worker-3`, Pod CNI, kubelet/runtime logs.
2. Xác minh nguyên nhân mạng và hoàn thiện cấu hình CNI theo runbook cluster.
3. Quan sát `Ready=True`, taints/unschedulable và `allocatable` của Node mới.
4. Xem Pod `Pending` có được scheduler gán lên Node không; kiểm tra thêm image pull, readiness, volume và resource requests.
5. Xác minh Deployment tăng lên đủ available replicas, tỷ lệ lỗi và latency ứng dụng hồi phục.

**Không bỏ qua giai đoạn kiểm chứng sau khi Node Ready.** Node đủ điều kiện scheduling chưa chứng minh Pod đã start, được Service chọn làm endpoint hoặc workload đáp ứng yêu cầu nghiệp vụ.

## 13. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách đọc đúng |
| --- | --- | --- |
| Xem VM Running là Node Ready | Bỏ qua kubelet/TLS/CNI | Kiểm tra Node object, Lease, Ready condition |
| Cho rằng Node xuất hiện trong API là đã nhận Pod được | Bỏ qua `NotReady`/taint/cordon | Đọc Conditions, `spec.unschedulable` và Taints |
| Coi mọi condition `True` là khỏe | Đọc sai pressure | `Ready=True` tốt; pressure thường cần `False` |
| Nhầm `Ready=Unknown` với "máy chắc chắn tắt" | Có thể xử lý sai khi chỉ mất mạng/API | Đối chiếu host, kubelet, Lease, control plane |
| Lấy `capacity` trừ `kubectl top` để tìm slot scheduling | Không giải thích được `Insufficient cpu` | So với `allocatable` và tổng Pod requests |
| Xem `limits` như lượng scheduler bắt buộc cấp | Đánh giá sai overcommit | Scheduler chủ yếu xét requests và ràng buộc Pod |
| Tưởng toleration sẽ ép Pod lên Node có taint | Bỏ qua thiếu tài nguyên/affinity/volume | Toleration chỉ cho phép vượt một rào cản taint |
| Xóa Pod/Node để chữa mọi `NotReady` | Có thể gây gián đoạn hoặc mất dữ liệu tạm | Xác minh kubelet/CRI/CNI/node pressure và runbook |
| Xem `DiskPressure` là PVC đã đầy | Mở rộng PVC sai chỗ | Điều tra nodefs/imagefs, logs, writable layer, `emptyDir` |
| Bỏ qua DaemonSet khi tính capacity | Pod ứng dụng bị `Pending` sau scale | DaemonSet cũng có requests đã gán lên Node |
| Bỏ qua Pod UID / Node UID trong sự cố node replacement | Nối nhầm Event/log từ đời cũ | Ghi UID, providerID và timestamp |

## 14. Bài thực hành quan sát an toàn

**Yêu cầu:** Một cluster lab/staging hoặc quyền chỉ đọc đối với cluster được phép; một số Node có trạng thái ổn định. Không cần tạo hoặc xóa Node để hoàn thành bài.

### Bước 1 — Xác định danh sách Node

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get node <node-name> -o yaml
```

Ghi Node name/UID, kubelet version, runtime, địa chỉ, labels, `providerID` nếu có.

### Bước 2 — Ghi trạng thái và Lease

```bash
kubectl get node <node-name> -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" "}{.reason}{"\n"}{end}'
kubectl -n kube-node-lease get lease <node-name> -o yaml
kubectl get node <node-name> -o jsonpath='{.spec.unschedulable}{"\n"}{.spec.taints}{"\n"}'
```

Giải thích vì sao condition `Ready`, áp lực tài nguyên, trạng thái cordon và taint thể hiện những góc nhìn khác nhau.

### Bước 3 — Phân biệt capacity, allocatable và usage

```bash
kubectl describe node <node-name>
kubectl get node <node-name> -o jsonpath='{.status.capacity}{"\n"}{.status.allocatable}{"\n"}'
kubectl top node <node-name>
```

Nếu `kubectl top` lỗi vì thiếu Metrics API, ghi rõ nguồn thiếu và vẫn hoàn thành phần so sánh capacity/allocatable. Từ `Allocated resources`, ước lượng phần request còn có thể xếp chỗ; giải thích vì sao khác CPU/RAM đang sử dụng thực tế.

### Bước 4 — Tìm bằng chứng scheduling trong một Pod

```bash
kubectl get pods -A --field-selector=status.phase=Pending -o wide
kubectl -n <namespace> describe pod <pending-pod>
```

Nếu không có Pod `Pending`, dùng bài toán giả định: Node allocatable CPU 7500m, tổng requests 7200m, Pod mới requests 500m. Kết luận Pod không thể đặt lên Node đó **vì CPU**, không cần tạo Pod lỗi thật.

### Bước 5 — Viết tóm tắt vận hành

Một báo cáo hoàn thành lab nên nêu:

1. Node nào, UID nào, thời điểm nào và trạng thái `Ready/Pressure/Lease`.
2. Có `SchedulingDisabled`, taint hoặc ràng buộc nào đáng chú ý không.
3. Capacity và allocatable của CPU, memory, pods; phần requests đã cấp.
4. Một Pod giả định với requests cụ thể có thể schedule vào Node đó không, và tại sao.
5. Nếu có sự cố, bước điều tra **chỉ đọc** tiếp theo và bằng chứng cần thu.

**Tiêu chí hoàn thành:** bạn giải thích được Node đã đăng ký khác Node sẵn sàng, phân loại được Condition/taint/cordon, và tính được khả năng cấp phát bằng allocatable/requests mà không nhầm với usage.

## 15. Checklist khi vận hành Node

| Câu hỏi | Nguồn kiểm tra |
| --- | --- |
| Host đã được kubelet đăng ký chưa? | `kubectl get nodes`, CSR, kubelet/provisioning log |
| Node có còn gửi heartbeat không? | `kube-node-lease`, Node status, đường mạng tới API |
| Node đã sẵn sàng chạy Pod chưa? | `Ready`, runtime/CNI, Conditions |
| Node có chịu áp lực không? | `MemoryPressure`, `DiskPressure`, `PIDPressure` |
| Node bị cordon hoặc taint không? | `spec.unschedulable`, `spec.taints` |
| Scheduler còn tài nguyên để đặt Pod? | `status.allocatable`, `Allocated resources`, Pod requests |
| Usage hiện tại có phù hợp kỳ vọng? | `kubectl top`, metrics lịch sử, node monitoring |
| Pod `Pending` vì Node hay vì ràng buộc khác? | Pod `describe`, Events, affinity, taints, volume |
| Node đang được provider thay thế/nâng cấp? | Node UID/providerID, autoscaler, provisioning/upgrade history |
| Sau xử lý Node, workload đã phục hồi? | Pod Ready, Deployment available, Service endpoints, SLI ứng dụng |

## 16. Ghi nhớ

**Đăng ký Node** tạo danh tính và đối tượng để kubelet tham gia quá trình điều phối; **Node condition** và **Lease** phản ánh mức độ sẵn sàng, áp lực và liên lạc; **allocatable** cho biết tài nguyên kube-scheduler có thể dùng để xem xét xếp Pod. Trong chẩn đoán, cần phân biệt từng lớp: một Node có object nhưng `NotReady`, một Node `Ready` nhưng đang cordon/taint, hoặc một Node khỏe về condition nhưng không đủ requests để nhận Pod mới.

Khi vận hành Kubernetes, hãy dùng chứng cứ từ **Node status, Lease, kubelet/CRI/CNI, Pod Events, spec/requests và metric usage** để xác định nguyên nhân. Các quyết định như bổ sung node, thay đổi reservations, cordon/drain hoặc điều chỉnh requests cần đánh giá tác động tới desired state của Deployment và khả năng phục vụ của ứng dụng, tránh chữa triệu chứng bằng thay đổi không có căn cứ.
