# Kiểm kê phiên bản Kubernetes, node, runtime và add-on trước nâng cấp

## 1. Vì sao phải kiểm kê trước khi nâng cấp cluster?

Kubernetes không phải một chương trình đơn lẻ có thể thay phiên bản bằng một lệnh. Một cluster gồm các thành phần control plane, kubelet trên từng node, container runtime, lớp mạng CNI, DNS, storage CSI và nhiều controller/add-on có vòng đời độc lập. Khi nâng cấp, một thành phần có thể đã hỗ trợ phiên bản mới trong khi thành phần khác chưa tương thích. Bước kiểm kê tạo **ảnh chụp hiện trạng có bằng chứng** để xác định đường nâng cấp an toàn.

Bài học thuộc module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, trong phạm vi vận hành Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling. Ở chủ đề **Nâng cấp cụm**, ta tập trung vào việc thu thập và đối chiếu phiên bản trước khi thay đổi trạng thái cluster; việc thực thi nâng cấp, cập nhật workload và khôi phục sự cố là các công đoạn riêng sau khi có kế hoạch.

Sau bài học, bạn cần có khả năng:

- Phân biệt phiên bản **API server**, **kubectl**, **kubeadm**, **kubelet**, **kube-proxy** và **container runtime**.
- Kiểm kê tất cả node, kể cả node control plane, worker, node pool đặc biệt và node tạm không Ready.
- Xác định phiên bản, cách cài đặt và người chịu trách nhiệm của các add-on, bao gồm thành phần do nhà cung cấp dịch vụ quản lý.
- Đối chiếu **chính sách version skew**, API bị ngừng hỗ trợ và ma trận tương thích của nhà cung cấp với **phiên bản đích cụ thể**.
- Tạo danh mục bằng chứng và danh sách vấn đề phải giải quyết trước khi bật đèn xanh cho nâng cấp.

### Sơ đồ các lớp phải kiểm kê

```mermaid
flowchart TD
    CP[Control plane<br/>kube-apiserver, scheduler, controller-manager, etcd]
    N[Node<br/>kubelet, kube-proxy, OS/kernel]
    R[Container runtime<br/>containerd, CRI-O...]
    A[Add-on<br/>CNI, CoreDNS, CSI, ingress, metrics, autoscaling]
    W[Workload<br/>API versions, CRD, webhook, PDB, storage]
    CP --> N
    N --> R
    CP --> A
    A --> W
    N --> W
```

**Đầu ra bắt buộc:** một bản kiểm kê có thời điểm, cluster/context, phiên bản nguồn và đích, bằng chứng từ lệnh hoặc giao diện quản trị, mức tương thích, người phụ trách và các chặn nâng cấp còn tồn tại. Nếu chưa chọn phiên bản đích, chỉ có thể hoàn thành **baseline hiện trạng**, chưa thể kết luận tương thích.

## 2. Xác định phạm vi kiểm kê và nguồn sự thật

Trước khi chạy lệnh, ghi rõ cluster thuộc loại nào: tự quản lý bằng `kubeadm`, bản phân phối riêng như K3s/RKE2/OpenShift, hay dịch vụ managed như EKS/GKE/AKS. Phương pháp nâng cấp và nơi xem phiên bản thành phần sẽ khác nhau.

| Đối tượng | Phiên bản cần ghi | Nguồn kiểm chứng ưu tiên | Lưu ý |
| --- | --- | --- | --- |
| Kubernetes control plane | API server hiện tại, phiên bản đích | Kubernetes API và quản trị cluster/provider | Nhiều control-plane node có thể đang khác patch trong giai đoạn rolling upgrade |
| Công cụ quản trị | `kubectl` client | Máy vận hành | **Không** đồng nhất phiên bản client với cluster |
| Công cụ nâng cấp | `kubeadm` hoặc công cụ của nhà cung cấp | Máy control plane, công cụ quản trị hoặc tài liệu provider | Không phải cluster nào cũng dùng `kubeadm` |
| Node | `kubelet`, `kube-proxy`, vai trò, pool | Kubernetes Node API, DaemonSet, host | Kiểm kê từng node; các pool có thể khác nhau |
| Runtime/OS | `containerd`/CRI-O, OS, kernel, kiến trúc | `Node.status.nodeInfo`, host inventory | Version runtime hiển thị qua CRI, không phải version Kubernetes |
| Add-on | Phiên bản ứng dụng, image digest/tag, chart/operator | Helm/GitOps manifest, workload image, provider inventory | Chart version có thể khác app version; image tag có thể không phản ánh bản dựng thực tế |
| API mở rộng | CRD versions, APIService, webhook | Kubernetes API, manifest/GitOps | Có thể chặn nâng cấp dù node và control plane tương thích |

Với cluster production, nên tạo mã đợt kiểm kê (ví dụ `prod-apac-2026-11-29-preupgrade`), ghi **UTC hoặc timezone đầy đủ**, tên môi trường, chủ sở hữu cluster, bản Kubernetes định nâng lên và tài liệu chính sách tương thích dùng để đối chiếu. Không xuất kubeconfig có token, secret, private key hoặc thông tin xác thực vào hồ sơ kiểm kê.

## 3. Thu thập bằng chứng về control plane

Các ví dụ dưới đây giả định có `kubectl` đã cấu hình quyền đọc phù hợp; lệnh chạy từ máy quản trị. Luôn kiểm tra context trước vì có thể đang trỏ sang production hoặc cluster khác.

```bash
# Nhận diện đúng cluster và thời điểm lấy bằng chứng.
date -u +'%Y-%m-%dT%H:%M:%SZ'
kubectl config current-context
kubectl cluster-info

# Phân biệt phiên bản kubectl phía client với API server.
kubectl version --client
kubectl version
kubectl get --raw /version

# Chỉ thu thập tình trạng API server; không ghi thay đổi.
kubectl get --raw='/readyz?verbose'
```

Đọc kết quả:

1. **Client Version** thuộc về máy chạy lệnh. Nó có thể khác phiên bản server.
2. **Server Version** hoặc kết quả `/version` mô tả API server mà endpoint trả về. Với control plane nhiều replica, kết quả qua load balancer **không chứng minh** tất cả replica cùng phiên bản.
3. `/readyz` cho biết tình trạng sẵn sàng của API server được truy cập tại thời điểm kiểm tra. Nó không thay thế việc đánh giá toàn bộ control plane hay etcd.

Với cluster tự quản lý, đối chiếu thêm từng control-plane host hoặc mirror pod của static pod:

```bash
# Xem pod điều khiển và vị trí chạy; tên/label có thể khác theo bản phân phối.
kubectl -n kube-system get pods -o wide

# Chỉ trên host control plane dùng kubeadm:
kubeadm version
kubeadm upgrade plan
```

`kubeadm upgrade plan` hữu ích để tham khảo đường nâng cấp và một số kiểm tra tiền điều kiện, nhưng **không thay thế** ma trận tương thích của CNI, CSI và các operator. Không chạy các lệnh nâng cấp thực sự trong giai đoạn kiểm kê. Với managed Kubernetes, lấy phiên bản control plane, release channel/extended support, lịch hỗ trợ và các add-on do provider quản lý từ CLI/API hoặc console tương ứng; có thể không truy cập trực tiếp các tiến trình control plane hoặc etcd.

### Những câu hỏi cần giải quyết

- Cluster có bao nhiêu control-plane replica, vùng lỗi và endpoint API?
- Cấu hình/phiên bản control plane có đồng nhất hay đang dở một lần nâng cấp trước?
- Cluster đang theo release channel, lịch bảo trì và chính sách hỗ trợ nào?
- Phiên bản đích còn được hỗ trợ và đường nâng cấp từ bản nguồn có được nhà cung cấp cho phép không?
- Với cluster tự quản lý: phiên bản etcd, phương án snapshot/khôi phục và việc tương thích etcd với Kubernetes đích đã được xác nhận chưa?

## 4. Kiểm kê toàn bộ node, kubelet và runtime

Phiên bản Kubernetes của một cluster không thể đại diện cho tất cả node: trong thực tế một nhóm node có thể còn phiên bản cũ, đã bị cordon, tạm NotReady hoặc dùng một runtime/OS khác. Vì vậy phải dùng **danh sách node thực tế**, không chỉ đếm node Ready.

```bash
kubectl get nodes -o wide
kubectl get nodes -o json

# Danh sách node control plane (áp dụng khi cluster dùng label chuẩn này).
kubectl get nodes -l node-role.kubernetes.io/control-plane

# Node đã bị đặt unschedulable/cordon vẫn cần kiểm kê.
kubectl describe node NODE_NAME  # Thay NODE_NAME bằng tên node thực tế.
```

Khi có `jq`, có thể lấy danh sách gọn để đưa vào bảng kiểm kê:

```bash
kubectl get nodes -o json | jq -r '
  .items[] |
  [
    .metadata.name,
    (.metadata.labels["kubernetes.io/arch"] // "-"),
    .status.nodeInfo.kubeletVersion,
    (.status.nodeInfo.kubeProxyVersion // "-"),
    .status.nodeInfo.containerRuntimeVersion,
    .status.nodeInfo.osImage,
    .status.nodeInfo.kernelVersion,
    ([.status.conditions[]? | select(.type == "Ready") | .status][0] // "Unknown")
  ] | @tsv'
```

Các trường nên thu thêm từ labels, annotations, labels của node pool hoặc hệ thống inventory: **vai trò**, vùng/zone, kiến trúc CPU (`amd64`, `arm64`), phương thức quản lý node, bản image/AMI, phiên bản kernel, trạng thái `Ready`, `SchedulingDisabled`, taint, tài nguyên có thể cấp phát và node nào chạy workload quan trọng. Lệnh `kubectl get nodes -o wide` nhanh nhưng không đủ chi tiết để xuất audit.

**Kubelet khác kube-proxy.** `kubeletVersion` trong Node API mô tả kubelet. `kubeProxyVersion` có thể không được báo cáo đầy đủ hoặc không áp dụng ở cluster dùng dataplane thay thế kube-proxy; khi đó phải xem phiên bản image/cấu hình của DaemonSet hoặc add-on tương ứng. Đừng mặc định một cluster có kube-proxy chỉ vì đó là kiến trúc Kubernetes phổ biến.

**Runtime không đồng nhất với Docker CLI.** Ví dụ `containerd://1.x.y` trong `containerRuntimeVersion` là runtime mà kubelet dùng thông qua CRI. Nếu cần xác minh sâu, thực hiện trên từng host với quyền vận hành được cấp:

```bash
# Chỉ chạy trên host mà bạn có quyền truy cập, nếu có cài công cụ:
kubelet --version
crictl version
crictl info
```

`crictl info` có thể chứa địa chỉ endpoint, cấu hình hoặc chi tiết nội bộ; chỉ giữ trường cần thiết trong hồ sơ chia sẻ. Với managed node pool, đối chiếu thêm phiên bản node image, runtime và giới hạn nâng cấp do provider công bố. Đừng suy rằng runtime hoặc kernel phù hợp chỉ vì kubelet báo đúng phiên bản.

### Bảng baseline node tham khảo

| Node/pool (minh họa) | Vai trò/zone | kubelet | Runtime | OS/arch | Tình trạng | Hành động |
| --- | --- | --- | --- | --- | --- | --- |
| `cp-01` | control plane / zone-a | `v1.32.6` | `containerd 1.7.x` | Linux/amd64 | Ready | Đối chiếu quy tắc skew cho control plane đích |
| `worker-a-01` | workload / zone-a | `v1.32.6` | `containerd 1.7.x` | Linux/amd64 | Ready | Xác minh node image và khả năng thay node |
| `worker-b-01` | workload / zone-b | `v1.31.9` | `containerd 1.6.x` | Linux/arm64 | NotReady | Điều tra lỗi, kiểm tra compatibility runtime/OS |

*Các phiên bản trong bảng chỉ minh họa cách ghi dữ liệu; không phải khuyến nghị chọn phiên bản hoặc khẳng định còn trong vòng hỗ trợ tại thời điểm đọc.*

## 5. Kiểm kê add-on và controller đang chạy

Một add-on có thể cài bằng Helm, GitOps, Operator, manifest thủ công hoặc được provider quản lý. **Khai báo version trong Helm/GitOps và image chạy thực tế phải được đối chiếu**, vì trạng thái thực tế có thể lệch trạng thái mong muốn.

### Tìm workload và thông tin triển khai

```bash
# Các workload có pod template ở mọi namespace.
kubectl get deployments,daemonsets,statefulsets -A

# Hiển thị image container đang được khai báo tại workload.
kubectl get deployments,daemonsets,statefulsets -A \
  -o custom-columns='NAMESPACE:.metadata.namespace,KIND:.kind,NAME:.metadata.name,IMAGES:.spec.template.spec.containers[*].image'

# Các thành phần hệ thống thường tập trung ở kube-system, nhưng không phải tất cả.
kubectl -n kube-system get pods,deployments,daemonsets -o wide

# Nếu có Helm và đủ quyền, xem release, chart, app version.
helm list -A
```

Đừng chỉ tìm các resource trong `kube-system`: ingress controller, service mesh, cert-manager, external-dns, observability hoặc một số CSI operator thường ở namespace riêng. Nếu image chỉ có tag `latest`, thiếu digest hoặc chart không khai báo app version rõ ràng, ghi là **chưa xác minh** thay vì đoán phiên bản. Trường hợp cần truy vết chính xác bản dựng, đối chiếu image digest thực tế, release note và SBOM/manifest của nhà cung cấp.

| Nhóm | Cần kiểm kê | Điều cần đối chiếu trước nâng cấp |
| --- | --- | --- |
| **CNI/network policy** | Cilium, Calico, Flannel...; operator/agent; chế độ kube-proxy replacement | Kubernetes version matrix, kernel/eBPF, dataplane, NetworkPolicy, đường đi Pod–Service |
| **DNS và service networking** | CoreDNS, kube-proxy nếu có, NodeLocal DNSCache | Image/config, tương thích CoreDNS plugin, service discovery, kube-proxy skew |
| **Storage** | CSI controller/node plugin, sidecars, snapshot controller, provisioner | CSI sidecar matrix, API snapshot/CRD, StorageClass, volume attach/mount/expand |
| **Ingress/gateway** | Ingress controller, Gateway API controller, CRDs | API versions, cấu hình, routing/TLS, lifecycle của controller |
| **Metrics/autoscaling** | metrics-server, HPA/VPA, cluster-autoscaler/Karpenter | Metrics API, hỗ trợ Kubernetes/node provider, quyền RBAC, autoscaling policy |
| **Policy/certificate** | admission webhooks, Kyverno/Gatekeeper, cert-manager | Conversion/mutation/validation webhooks, CRD version, cert và thời gian timeout |
| **Quan sát/bảo mật/mesh** | OpenTelemetry/Prometheus agents, Falco, Istio/Linkerd... | Quyền truy cập API, API đã deprecated, admission chain, sidecar/DaemonSet compatibility |

Lệnh kiểm kê bổ sung theo nhóm:

```bash
# Storage và thành phần đăng ký CSI.
kubectl get csidrivers
kubectl get csinodes
kubectl get storageclasses
kubectl get volumesnapshotclasses.snapshot.storage.k8s.io  # Chỉ khi có Snapshot CRD

# API mở rộng, aggregation API và admission webhook.
kubectl get crds
kubectl get apiservices
kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations

# Thành phần liên quan khả năng giữ workload khi thao tác node.
kubectl get pdb -A
kubectl get hpa -A
```

Khi `kubectl get` báo `the server doesn't have a resource type` cho loại tài nguyên **tùy chọn** (chẳng hạn VolumeSnapshotClass), điều này có thể chỉ có nghĩa cluster không cài CRD đó; ghi nhận thực tế và xác định xem workload có cần tính năng tương ứng. Khi báo `Forbidden`, nguyên nhân có thể là RBAC: chuyển yêu cầu đọc tới người có thẩm quyền, không tự suy rằng resource vắng mặt.

Đối với add-on managed, tài liệu provider thường là **nguồn sự thật** về các phiên bản được hỗ trợ. Một số add-on có thể phải nâng cấp trước hoặc sau control plane theo chỉ dẫn riêng; không tự áp đặt một thứ tự duy nhất cho mọi nền tảng.

## 6. Kiểm tra API và phụ thuộc tương thích

Khó khăn thường nằm ở các API bị bỏ trong phiên bản đích. Ví dụ, một custom controller có thể vẫn dùng API đã deprecated để tạo resource dù những Pod hiện hữu hoạt động bình thường. Nâng cấp control plane có thể làm controller thất bại khi reconcile.

### Ba lớp cần kiểm tra

1. **API surface:** Liệt kê các resource/API version mà cluster hiện hỗ trợ; CRD có version `served` và `storage`, không chỉ tên resource.
2. **API usage:** Xác định manifest, Helm/GitOps, controller và client thực sự gửi request tới API sắp bị loại bỏ. `kubectl api-resources` không cung cấp danh sách đầy đủ các API đang được sử dụng.
3. **Hỗ trợ phần mềm:** Kiểm tra release note và compatibility matrix của CNI, CSI, operator, webhook, admission plugin, runtime, OS, kernel và provider so với phiên bản Kubernetes **đích**.

```bash
# Liệt kê API và resource phục vụ bởi API server hiện tại.
kubectl api-versions
kubectl api-resources

# Xem version phục vụ/lưu trữ của một CRD cụ thể.
kubectl get crd CRD_NAME -o yaml  # Thay CRD_NAME bằng tên CRD thực tế.

# Tham khảo các API aggregation và điều kiện Available.
kubectl get apiservices -o wide

# Với cluster có quyền đọc /metrics, tìm dấu vết request API cũ.
kubectl get --raw /metrics | grep '^apiserver_requested_deprecated_apis'
```

Metric `apiserver_requested_deprecated_apis` (nếu được phơi bày) là **tín hiệu phát hiện**, không phải một danh sách tuyệt đối: dữ liệu phụ thuộc khoảng thời gian quan sát, API server được hỏi, quyền truy cập metrics và việc client có phát request trong khoảng đó hay không. Đối chiếu với audit log, manifest trong GitOps, inventory CRD/operator và các công cụ quét API deprecated (nếu tổ chức sử dụng). Trên managed Kubernetes, có thể có dashboard/insight về deprecated API do provider cung cấp.

Đặc biệt chú ý **conversion webhook** của CRD và **admission webhook**: nếu webhook không sẵn sàng, sai chứng chỉ hoặc chưa hỗ trợ bản đích, việc tạo/cập nhật resource có thể bị chặn. Kiểm tra cả `storedVersions` trong `.status` và chiến lược migration dữ liệu cho CRD; xóa version khỏi schema trước khi chuyển dữ liệu có thể gây lỗi truy cập tài nguyên cũ.

### Version skew: so sánh theo cặp, không theo cảm tính

Chính sách **version skew** quy định mức chênh phiên bản được hỗ trợ giữa các thành phần. Khi đánh giá bản đích, cần xem **bảng chính thức áp dụng cho chính phiên bản đó** và hình thái cluster (một hay nhiều API server), đặc biệt với các cặp:

- `kube-apiserver` với `kubelet` trên từng node.
- Các API server với nhau và với `kube-controller-manager` / `kube-scheduler` ở control plane HA.
- `kube-apiserver` với `kube-proxy` (nếu dùng).
- `kubectl` với `kube-apiserver`, và riêng công cụ nâng cấp như `kubeadm`.

Không dựa vào câu khái quát như “lệch vài minor là ổn” để cho phép nâng cấp. Trong lúc rolling upgrade, một số API server có thể đang ở phiên bản cũ hơn; điều này làm cửa sổ tương thích với kubelet/kube-proxy hẹp hơn. Bản patch và minor đều cần ghi rõ. Ngoài skew Kubernetes, CNI/CSI/operator có **ma trận hỗ trợ riêng**, không được suy ra tương thích từ version skew của core Kubernetes.

Nguồn tham khảo gốc để đối chiếu lúc lập kế hoạch:

- [Kubernetes Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/)
- [Upgrading a Kubernetes Cluster](https://kubernetes.io/docs/tasks/administer-cluster/cluster-upgrade/)
- [Kubeadm Upgrade](https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-upgrade/)
- [Kubernetes API Deprecation Guide](https://kubernetes.io/docs/reference/using-api/deprecation-guide/)

Chỉ chốt phương án khi phiên bản nguồn–đích và release note/provider matrix tại thời điểm thực hiện đã được kiểm chứng; bài học này không mặc định một bản Kubernetes cụ thể còn được hỗ trợ.

## 7. Ghi nhận sức khỏe nền và khả năng chịu nâng cấp

Kiểm kê phiên bản mà bỏ qua tình trạng hiện tại sẽ gây khó phân biệt lỗi cũ với lỗi do nâng cấp. Trước thay đổi, chụp baseline về node, Pod, API, mạng, DNS, storage, monitoring và khả năng evict workload.

```bash
# Tình trạng node và Pod của các namespace.
kubectl get nodes
kubectl get pods -A -o wide

# Sự kiện gần đây và các workload chưa chạy bình thường.
kubectl get events -A --sort-by=.lastTimestamp
kubectl get pods -A --field-selector=status.phase=Pending

# Kiểm tra PodDisruptionBudget và autoscaling.
kubectl get pdb -A
kubectl get hpa -A

# Nếu Metrics Server đã hoạt động và bạn có quyền.
kubectl top nodes
```

Khi rà soát, đối chiếu số replica sẵn sàng, PDB `DISRUPTIONS ALLOWED`, tài nguyên dự phòng, node affinity/anti-affinity, topology spread, local storage, PVC attach và các workload một bản sao. `kubectl drain` ở giai đoạn sau có thể bị chặn bởi PDB hoặc Pod gắn local storage; ngay từ kiểm kê phải xác định những hạn chế này, dù chưa thực hiện drain.

Với cluster tự quản lý cần xác nhận khả năng backup và **thử khôi phục** etcd theo quy trình của tổ chức; với cluster managed cần xác nhận tùy chọn backup/restore và cam kết trách nhiệm của provider. Kiểm tra thêm monitoring, alerting, log, runbook rollback/recovery và cửa sổ bảo trì; chỉ có backup file chưa chứng minh khôi phục được.

## 8. Biến số liệu thô thành ma trận tương thích

Một bản inventory hữu ích phải nối từng phát hiện với **bản đích**, bằng chứng và quyết định. Mẫu sau có thể sao chép vào ticket thay đổi hoặc tài liệu quản trị.

| Thành phần | Hiện trạng / bằng chứng | Phiên bản đích hoặc yêu cầu | Kết luận | Owner / việc tiếp theo |
| --- | --- | --- | --- | --- |
| Control plane | `kubectl get --raw /version`, provider | Bản Kubernetes mục tiêu và đường nâng cấp hợp lệ | Đạt / Chưa rõ / Chặn | Platform team đối chiếu release channel |
| Kubelet mỗi node pool | Node API + node image | Skew hợp lệ trong **từng giai đoạn** rolling upgrade | Đạt / Chưa rõ / Chặn | Node team xử lý node lệch phiên bản |
| Runtime + OS/kernel | Node API, host image | Runtime/OS/kernel được bản đích, CNI hỗ trợ | Đạt / Chưa rõ / Chặn | Infra team xác minh image |
| CNI / DNS / proxy | Image/chart, cấu hình thực tế | Matrix vendor cho API, dataplane, kernel | Đạt / Chưa rõ / Chặn | Network team lên lịch cập nhật |
| CSI / snapshot | CSI driver, sidecar, CRD | Matrix storage cho Kubernetes đích | Đạt / Chưa rõ / Chặn | Storage team kiểm thử mount/attach |
| Ingress / webhook / operator | Workload, Helm, CRD | Bản hỗ trợ API và chứng chỉ hợp lệ | Đạt / Chưa rõ / Chặn | Chủ add-on cập nhật manifest |
| Deprecated APIs | Audit/metrics, source manifest | Không còn client phụ thuộc API bị loại ở đích | Đạt / Chưa rõ / Chặn | Chủ workload sửa client/chart |
| Khả năng vận hành | Ready, PDB, backup, giám sát | Đủ năng lực bảo trì và recovery | Đạt / Chưa rõ / Chặn | SRE kiểm chứng runbook |

**Quy ước đánh giá**:

- **Đạt:** đã kiểm tra bằng nguồn đáng tin cậy, có bằng chứng và phù hợp bản đích.
- **Chưa rõ:** chưa đủ dữ liệu, không truy cập được thành phần, hoặc chưa có xác nhận hỗ trợ từ provider/vendor.
- **Chặn:** đã phát hiện không tương thích, API bị loại vẫn được dùng, thành phần hỏng, hoặc không đáp ứng điều kiện vận hành bắt buộc.

Các mục **Chưa rõ** và **Chặn** phải có owner, hạn giải quyết và tiêu chí xác nhận lại; không mặc định “chưa thấy lỗi” là “đã tương thích”.

### Ví dụ phân tích tình huống

Giả sử một cluster đang chạy Kubernetes `v1.32.x` và dự định lên `v1.33.x` (chỉ là **ví dụ học thuật**, không hàm ý bản này còn được hỗ trợ hiện nay). Có ba node pool, trong đó một pool chạy kubelet `v1.31.x`; CNI đã biết hỗ trợ bản đích nhưng CSI driver chưa có xác nhận, và một webhook sử dụng API sẽ bị bỏ ở phiên bản đích.

Kết luận kiểm kê hợp lý:

1. Ghi tất cả phiên bản patch thực tế và đối chiếu **version skew cho từng bước nâng cấp**, bao gồm trạng thái control plane trong quá trình rolling upgrade. Không suy từ việc node vẫn Ready rằng node sẽ được hỗ trợ sau nâng cấp.
2. Đánh dấu CSI **Chưa rõ**, yêu cầu nhà cung cấp hoặc tài liệu release chính thức xác nhận khả năng tương thích; chuẩn bị kiểm thử volume attach/mount ở môi trường staging.
3. Đánh dấu webhook **Chặn**, xác định manifest/controller phát API cũ, nâng cấp hoặc sửa API usage và kiểm chứng bằng thử nghiệm.
4. Chỉ đề xuất cửa sổ nâng cấp khi mọi mục bắt buộc có kết quả **Đạt** và có kế hoạch xử lý sai lệch/khôi phục được phê duyệt.

## 9. Quy trình thực hành gợi ý

Một nhóm vận hành có thể thực hiện buổi kiểm kê theo trình tự sau:

1. **Xác định đích:** ghi cluster/context, môi trường, owner, ngày giờ lấy dữ liệu, cách phân phối Kubernetes và bản đích dự định. Kiểm tra quyền đọc cần thiết; không thay đổi workload.
2. **Chụp control plane:** ghi version API server, release channel, số replica, thành phần quản lý và tình trạng sẵn sàng. Nếu tự quản lý, đối chiếu `kubeadm`, etcd và tài liệu nâng cấp.
3. **Quét từng node:** xuất danh sách node, label/pool, kubelet, kube-proxy nếu có, runtime, kernel, OS, kiến trúc, tình trạng Ready và các pool bị thiếu dữ liệu.
4. **Lập inventory add-on:** đi qua workload ở tất cả namespace, Helm/GitOps, resource CSI/CRD/webhook, bổ sung các add-on managed từ provider và xác nhận ai sở hữu chúng.
5. **Tìm rủi ro API:** kết hợp deprecation guide, metric/audit log, CRD và manifest; kiểm tra các controller, webhook và chính sách phụ thuộc API cũ.
6. **Chụp health baseline:** Node/Pod/Service/DNS/storage, PDB, capacity, cảnh báo, backup và khả năng recovery. Ghi những lỗi có sẵn.
7. **Điền ma trận:** đối chiếu bằng chứng với version skew và compatibility matrix cập nhật; đánh dấu Đạt / Chưa rõ / Chặn, phân công người xử lý và điều kiện kiểm thử lại.
8. **Review trước thay đổi:** cùng nhóm platform, network, storage và chủ workload xác nhận các điểm chặn đã được xử lý; lưu inventory làm mốc so sánh sau nâng cấp.

**Tiêu chí hoàn thành bài thực hành:** có danh sách đủ các node và node pool, danh mục add-on gồm cả thành phần managed, bảng phiên bản hiện tại/đích kèm liên kết bằng chứng, danh sách API có nguy cơ, báo cáo baseline sức khỏe và quyết định **go / no-go** có lý do. Nếu quyền truy cập hoặc tài liệu vendor không đủ, kết quả đúng là **no-go hoặc chờ xác minh**, không phải điền phiên bản ước đoán.

## 10. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `kubectl version --client` làm phiên bản cluster | Chọn sai đường nâng cấp | Lấy server version qua Kubernetes API và kiểm tra control plane thực tế |
| Chỉ xem node Ready hoặc một node mẫu | Bỏ sót node pool cũ, taint/cordon, kiến trúc khác | Kiểm kê **tất cả** Node objects và đối chiếu danh mục node provider |
| Tin rằng `containerd`/Docker đang cài là runtime mà kubelet dùng | Đánh giá sai compatibility CRI | Kiểm tra `containerRuntimeVersion` và endpoint CRI trên host khi cần |
| Tin version trong chart bằng version app đang chạy | Bỏ qua drift giữa GitOps/Helm và workload | So sánh chart, app version, image tag/digest và trạng thái rollout |
| Chỉ kiểm tra add-on trong `kube-system` | Bỏ sót ingress, cert-manager, service mesh, operator | Quét mọi namespace và inventory provider-managed add-on |
| Xem `kubectl api-resources` rồi kết luận không có deprecated API usage | Controller vẫn gọi API bị loại khi nâng cấp | Dùng audit/metrics, quét manifest và release note của client/operator |
| Bỏ qua webhook, CRD `storedVersions`, CSI sidecars | Lỗi admission, CRD conversion hoặc volume mount | Xác minh ma trận phiên bản, schema và kiểm thử staging |
| Không lưu baseline và bằng chứng | Khó phân biệt lỗi cũ/mới, khó làm rollback | Ghi timestamp, context, nguồn dữ liệu, kết quả sức khỏe và owner |

## 11. Tự kiểm tra hiểu biết

1. Vì sao API server `vX.Y.Z` và toàn bộ node Ready **chưa đủ** để kết luận nâng cấp an toàn?
2. Nếu `kubectl version --client` cao hơn server một minor, bạn cần kiểm tra thông tin nào trước khi dùng công cụ để quản trị cluster?
3. Bạn sẽ dùng nguồn nào để xác minh version của một CSI driver do provider quản lý nếu không nhìn thấy Helm release?
4. Khi metric deprecated API không trả dòng nào, vì sao vẫn phải kiểm tra manifest, CRD và audit log?
5. Một node pool dùng kernel khác và CNI dựa vào eBPF: ai cần xác nhận compatibility trước khi nâng cấp, và ghi trạng thái thế nào nếu chưa có bằng chứng?

Nhớ rằng **kiểm kê là bước ra quyết định dựa trên trạng thái thực tế và chứng cứ**. Danh sách version chỉ có giá trị khi mỗi thành phần quan trọng đều được đối chiếu với bản Kubernetes đích, cách vận hành cluster và ma trận hỗ trợ chính thức của thành phần đó.
