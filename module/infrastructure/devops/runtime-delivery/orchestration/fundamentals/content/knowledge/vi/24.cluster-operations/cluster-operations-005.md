# Nâng cấp nền tảng, runtime và thành phần bổ sung theo ma trận tương thích

## Vì sao cần ma trận tương thích trước khi nâng cấp?

Một cluster Kubernetes không phải một phần mềm đơn lẻ. Cluster gồm control plane, kubelet trên node, container runtime, network dataplane, storage driver và nhiều add-on như CoreDNS, metrics server, Ingress/Gateway controller, admission webhook, policy engine, operator và device plugin. Các thành phần này giao tiếp qua Kubernetes API, CRI, CNI, CSI, CRD, webhook và các giao thức riêng.

Vì vậy, nâng một thành phần có thể làm thay đổi yêu cầu của các thành phần khác. Một bản Kubernetes mới có thể loại bỏ API đã deprecated; một CNI mới có thể yêu cầu kernel feature hoặc phiên bản Kubernetes tối thiểu; một CSI driver có thể cần CRD snapshot tương thích; một operator có thể chỉ hỗ trợ một dải Kubernetes version; container runtime có thể cần CRI version hoặc cgroup behavior phù hợp với kubelet.

**Ma trận tương thích (compatibility matrix)** ghi lại những tổ hợp phiên bản được nhà cung cấp hoặc dự án hỗ trợ, các điều kiện nâng cấp và thứ tự phụ thuộc giữa thành phần. Ma trận giúp trả lời ba câu hỏi trước khi thay đổi:

- Phiên bản đích có được hỗ trợ với phiên bản hiện tại của mọi thành phần liên quan không?
- Có cần nâng một thành phần trước hoặc sau thành phần khác để giữ tương thích trong giai đoạn chuyển tiếp không?
- Nếu một bước thất bại, có thể rollback thành phần đó không, hay phải sửa tiến lên (forward-fix) vì trạng thái/API/data đã thay đổi?

Không nên nâng Kubernetes, runtime và add-on chỉ dựa trên việc từng phiên bản riêng lẻ đều là phiên bản mới. Điều quan trọng là tổ hợp của chúng phải được hỗ trợ trong toàn bộ đường nâng cấp, kể cả khi cluster tạm thời chạy các phiên bản pha trộn.

## Phân biệt các lớp phiên bản

Trước khi lập ma trận, cần xác định đúng thành phần và trường phiên bản của nó.

| Lớp | Thành phần thường gặp | Phiên bản cần ghi nhận |
|---|---|---|
| Control plane | kube-apiserver, kube-controller-manager, kube-scheduler, etcd | Kubernetes minor/patch; phiên bản etcd theo cách nền tảng quản lý |
| Node agent | kubelet, kube-proxy hoặc agent dataplane | Kubernetes version và phiên bản component tương ứng |
| Container runtime | containerd, CRI-O hoặc runtime được nền tảng hỗ trợ | Runtime version, CRI support, snapshotter và cấu hình cgroup |
| Operating system | Linux distribution, node image, kernel | OS release, image ID, kernel version, architecture |
| Networking | CNI plugin, IPAM, eBPF dataplane, kube-proxy replacement | Plugin version, CRD/API version, kernel requirement và Kubernetes support range |
| Storage | CSI controller/node plugin, external provisioner, snapshotter | Driver version, sidecar version, CSI compatibility và CRD version |
| Cluster add-ons | CoreDNS, metrics server, Ingress/Gateway, autoscaler | Chart/image version và Kubernetes compatibility range |
| Extensibility | CRD, operator, admission/conversion webhook, policy engine | CRD served/storage versions, controller version và webhook API support |
| Workload | Application image, service mesh, monitoring/security agent | Image digest, SDK/agent version, API usage và runtime requirements |

Một thành phần có thể gồm nhiều container hoặc sidecar có version riêng. Ví dụ CSI driver thường đi cùng external-provisioner, external-attacher, external-resizer và node registrar. Chỉ ghi version của driver chính là chưa đủ nếu sidecar có compatibility range riêng.

## Nguồn dữ liệu cho ma trận tương thích

Ma trận phải dựa trên tài liệu có thẩm quyền của đúng phiên bản và nhà cung cấp đang dùng. Các nguồn thường cần đối chiếu:

- Kubernetes release notes, version skew policy và hướng dẫn nâng cấp của phiên bản đích.
- Tài liệu nâng cấp của nhà cung cấp managed Kubernetes hoặc bản phân phối Kubernetes.
- Compatibility matrix của CNI, CSI, runtime, Ingress/Gateway, service mesh và operator.
- Release notes của CRD/controller, API deprecation guide và tài liệu chuyển đổi schema.
- OS/node image release notes, kernel requirements và danh sách runtime/driver được hỗ trợ.
- Tài liệu của cloud provider cho node pool, load balancer, volume, accelerator và quota.
- Hướng dẫn backup/restore của etcd, database, persistent storage và các hệ thống dữ liệu.

Không lấy thông tin từ một phiên bản tài liệu gần giống rồi áp dụng cho phiên bản khác. Compatibility range có thể thay đổi giữa các patch/minor release; một add-on có thể hỗ trợ Kubernetes `N` nhưng chưa hỗ trợ `N+1`, hoặc yêu cầu nâng CRD trước khi nâng controller.

Khi tài liệu không công bố tổ hợp phiên bản rõ ràng, đánh dấu là “chưa xác minh” trong ma trận và thử nghiệm trên môi trường đại diện. Không tự suy luận rằng hai phiên bản tương thích chỉ vì cả hai đều khởi động thành công.

## Cấu trúc ma trận tương thích

Một ma trận hữu ích cần lưu cả phiên bản hiện tại, phiên bản đích và trạng thái trong từng giai đoạn nâng cấp.

| Thành phần | Phiên bản hiện tại | Phiên bản đích | Điều kiện tương thích | Thứ tự/ghi chú |
|---|---|---|---|---|
| Kubernetes control plane | `1.x` | `1.y` | Upgrade path được nền tảng hỗ trợ; API đã deprecated được xử lý | Nâng theo hướng dẫn provider/kubeadm |
| kubelet | `1.x` | `1.y` | Tuân thủ version skew so với API server | Nâng node sau hoặc theo luồng provider |
| kube-proxy | `1.x` | `1.y` | Tương thích control plane; hoặc thay bằng dataplane được hỗ trợ | Theo node pool/add-on policy |
| container runtime | `vX` | `vY` | CRI, cgroup, snapshotter và OS tương thích | Thường gắn với node image |
| CNI | `vA` | `vB` | Hỗ trợ Kubernetes đích, kernel và CRD tương ứng | Theo thứ tự của CNI vendor |
| CSI | `vC` | `vD` | Hỗ trợ Kubernetes/CSI sidecars và storage backend | Xác minh volume operation và snapshot |
| CoreDNS | `vE` | `vF` | Deployment/config/plugin tương thích | Có thể do provider quản lý |
| Metrics server | `vG` | `vH` | Hỗ trợ API/resource metrics của Kubernetes đích | Kiểm tra HPA và `kubectl top` |
| Ingress/Gateway | `vI` | `vJ` | API version, CRD, webhook và controller tương thích | Có thể cần chuyển Ingress/Gateway API |
| Operator/CRD | `vK` | `vL` | Served/storage versions và conversion webhook tương thích | Thường nâng CRD theo release guide |

Các version `1.x`, `vA`... chỉ là placeholder, không phải khuyến nghị phiên bản. Ma trận thực tế nên có thêm cột `source`, `verified date`, `owner`, `risk`, `test evidence`, `rollback path` và `approval` để người khác có thể kiểm tra lại quyết định.

### Ma trận phiên bản chưa đủ: cần đồ thị phụ thuộc

Ma trận cho biết từng tổ hợp có hỗ trợ hay không. Đồ thị phụ thuộc cho biết thứ tự cần thực hiện. Ví dụ:

```mermaid
flowchart TD
    A[Kiểm tra API và CRD deprecated] --> B[Backup và preflight]
    B --> C[Nâng control plane theo upgrade path]
    C --> D[Kiểm tra CNI/CSI và admission compatibility]
    D --> E[Nâng node image: OS, kernel, runtime, kubelet]
    E --> F[Nâng node pools theo batch]
    F --> G[Nâng/hoàn tất add-ons theo vendor sequence]
    G --> H[Kiểm thử workload, network, storage và autoscaling]
    H --> I[Đóng upgrade và cập nhật inventory]
```

Đây là luồng khái quát để minh họa dependency, không phải thứ tự bắt buộc cho mọi distribution. Một số nhà cung cấp yêu cầu nâng CNI hoặc CRD trước control plane; một số managed service quản lý add-on cùng control plane; một số runtime update chỉ diễn ra khi node pool được thay. Thứ tự thực tế phải lấy từ compatibility matrix và upgrade guide của nền tảng.

## Kubernetes version skew và upgrade path

Kubernetes cho phép một số thành phần chạy lệch phiên bản trong giới hạn được công bố. Chính sách này giúp cluster nâng cấp theo từng bước mà không cần mọi node đổi version cùng một lúc. Tuy nhiên, version skew không phải giấy phép để bỏ qua upgrade order.

Những nguyên tắc cần kiểm tra trong tài liệu version skew của release đích:

- Kubelet không được mới hơn kube-apiserver; phiên bản kubelet cũ hơn chỉ được phép trong giới hạn minor version được hỗ trợ.
- kube-proxy cần tuân thủ giới hạn version skew tương ứng; nếu không dùng kube-proxy, kiểm tra dataplane thay thế.
- kubectl được hỗ trợ trong một khoảng lệch minor nhất định so với API server; pipeline và công cụ vận hành cũng cần version phù hợp.
- Các control plane component có quy tắc riêng trong cluster HA; không tự nâng từng instance theo thứ tự tùy ý.
- Các node không nên bị bỏ lại quá lâu ở phiên bản cũ vì có thể vượt khỏi cửa sổ skew được hỗ trợ.

Giới hạn số minor version được phép có thể thay đổi theo release. Trước mỗi upgrade, tra chính sách chính thức cho cả phiên bản hiện tại và đích, sau đó ghi các giai đoạn version skew được phép trong kế hoạch.

### Nâng từng minor version hay nhảy nhiều minor?

Nhiều nền tảng yêu cầu nâng tuần tự từng minor version; một số dịch vụ managed có upgrade path được hỗ trợ riêng. Không nên giả định có thể nâng thẳng từ một minor cũ lên bất kỳ minor mới nào. Kiểm tra upgrade path, các phiên bản trung gian bắt buộc, điều kiện control plane và giới hạn node version.

Nếu cần đi qua nhiều minor, mỗi chặng phải có preflight, API audit, add-on compatibility và xác minh riêng. Một cluster có thể ở trạng thái tạm thời hợp lệ sau chặng đầu nhưng không tương thích với add-on ở chặng tiếp theo nếu kế hoạch không tính trước.

## API deprecation và CRD trước khi nâng Kubernetes

Một nguyên nhân phổ biến khiến upgrade thành công về control plane nhưng workload/controller lỗi là API đã bị loại bỏ. Kubernetes thường đánh dấu API cũ là deprecated trước khi loại bỏ ở một minor release sau đó. Manifest, Helm chart, operator hoặc webhook vẫn gọi API cũ có thể bị từ chối sau nâng cấp.

Trước upgrade:

1. Liệt kê API group/version đang được cluster phục vụ.
2. Tìm manifest, Helm chart, Kustomize overlay và controller sử dụng API deprecated.
3. Kiểm tra metric/audit của API server để biết client nào còn gọi API cũ.
4. Nâng chart/operator/controller sang phiên bản hỗ trợ API mới.
5. Chuyển manifest sang `apiVersion` còn được hỗ trợ.
6. Kiểm tra webhook và CRD conversion trước khi nâng control plane.

Các lệnh kiểm tra cơ bản:

```bash
# Liệt kê API resource và phiên bản được phục vụ
kubectl api-resources -o wide

# Liệt kê APIService (API aggregation)
kubectl get apiservices

# Xem CRD và version được khai báo
kubectl get crd
kubectl get crd <crd-name> -o yaml

# Kiểm tra các controller và webhook đang chạy
kubectl get deployments,daemonsets -A
kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations
```

Các lệnh trên không tự phát hiện mọi client còn gọi API deprecated. Nên kiểm tra metric `apiserver_requested_deprecated_apis` và audit log nếu cluster bật audit. Một số công cụ phân tích manifest có thể quét file trước deploy; kết quả cần được đối chiếu với Kubernetes version đích.

### CRD và conversion webhook

Custom Resource Definition có thể khai báo nhiều version, trong đó một version được đánh dấu `storage: true` và một hoặc nhiều version được `served: true`. Khi nâng operator, controller mới có thể yêu cầu CRD schema mới hoặc conversion webhook để chuyển đổi object giữa các version.

Thứ tự sai có thể làm API server không đọc/ghi được custom resource hoặc controller mới không hiểu dữ liệu cũ. Trước khi nâng:

- Xác định CRD nào do operator/add-on quản lý.
- Đọc hướng dẫn nâng CRD và conversion webhook của operator.
- Backup custom resource cần thiết và kiểm tra khả năng restore.
- Đảm bảo webhook service, certificate và endpoint hoạt động trong suốt chuyển đổi.
- Kiểm tra `served`, `storage` và `status.storedVersions` theo hướng dẫn của dự án.
- Thực hiện storage version migration nếu cần; đổi `storage: true` không tự chuyển toàn bộ object đã lưu sang version mới.
- Chỉ xóa version cũ khỏi `served`/schema sau khi object đã được chuyển và client cũ không còn sử dụng.

Không xóa CRD để “làm sạch” upgrade nếu chưa xác định tác động. Xóa CRD có thể xóa toàn bộ custom resource thuộc CRD đó và gây mất trạng thái của operator.

## Ma trận tương thích cho container runtime và node image

Kubelet giao tiếp với container runtime qua Container Runtime Interface (CRI). Runtime còn phụ thuộc OS, kernel, cgroup, filesystem, snapshotter, registry authentication và cấu hình network/storage.

Khi lập ma trận runtime, cần ghi:

- Kubernetes/kubelet version và CRI API được yêu cầu.
- Runtime name/version và CRI plugin/socket.
- OS distribution, kernel version và cgroup mode/driver.
- Snapshotter, filesystem và registry mirror/auth configuration.
- CNI, CSI node plugin, security agent, logging agent và GPU runtime phụ thuộc runtime.
- Yêu cầu restart runtime/kubelet hoặc reboot node.
- Node image version và cách rollback/thay node.

Ví dụ các điều kiện cần xác minh:

| Điều kiện | Câu hỏi tương thích |
|---|---|
| CRI | Runtime có triển khai CRI version mà kubelet đích yêu cầu không? |
| Cgroup | Kubelet và runtime dùng cgroup driver/mode tương thích với OS không? |
| Kernel | CNI/eBPF, overlay filesystem, seccomp và workload có yêu cầu kernel feature nào không? |
| Snapshotter | Image pull, unpack và container filesystem có hoạt động với snapshotter mới không? |
| Registry | Credential provider, mirror, certificate và image format có tương thích không? |
| Device runtime | NVIDIA Container Toolkit hoặc runtime hook có hỗ trợ runtime mới không? |
| Node agent | Security/logging/monitoring agent có tương thích với kernel và runtime mới không? |

Không nâng runtime độc lập bằng cách cài package thủ công trên node production nếu nền tảng quản lý node image. Dùng node image hoặc quy trình nâng cấp được hỗ trợ để giữ runtime, kubelet và OS ở tổ hợp đã kiểm chứng.

## Ma trận tương thích cho CNI và network dataplane

CNI chịu trách nhiệm cấp IP và kết nối cho Pod; một số giải pháp còn thay thế kube-proxy bằng eBPF hoặc cung cấp NetworkPolicy, encryption, routing liên cluster và observability. Khả năng tương thích phụ thuộc Kubernetes API, kernel, iptables/nftables, eBPF feature, routing mode và cấu hình cloud.

Trước khi nâng CNI, kiểm tra:

- Kubernetes version được hỗ trợ và upgrade path từ CNI hiện tại.
- Kernel version/config và các module hoặc BPF feature cần thiết.
- IPAM mode, Pod CIDR, routing mode, MTU và giới hạn địa chỉ IP/subnet.
- Tương thích với kube-proxy hoặc chế độ kube-proxy replacement.
- CRD và operator/controller version.
- NetworkPolicy semantics, encryption, service mesh và observability integration.
- Thứ tự nâng control plane, CRD, operator và node agent theo vendor guide.
- Khả năng rollback khi một số node đã chạy agent mới và số còn lại chạy agent cũ.

Với CNI chạy DaemonSet, rollout có thể cập nhật agent trên từng node. Trong thời gian chuyển tiếp, cần biết hai version có thể cùng tồn tại không và liệu agent mới có tương thích với dataplane state do agent cũ tạo ra không. Không giả định RollingUpdate mặc định luôn an toàn cho mọi CNI.

Sau nâng cấp, kiểm tra Pod-to-Pod, Pod-to-Service, egress, DNS, NetworkPolicy, IP allocation, node-to-node routing và packet loss. Một Pod `Running` không chứng minh network dataplane hoạt động.

## Ma trận tương thích cho CSI và storage add-ons

CSI driver thường có controller plugin và node plugin, kèm sidecar như external-provisioner, external-attacher, external-resizer và snapshotter. Các sidecar có ma trận tương thích riêng với Kubernetes/CSI spec và driver.

Trước nâng cấp CSI, kiểm tra:

- Driver version và Kubernetes version được hỗ trợ.
- CSI spec version, sidecar versions và CRD snapshot nếu dùng VolumeSnapshot.
- StorageClass parameters, topology, attach limits và mount options.
- Volume expansion, snapshots, cloning, online resize và encryption support.
- Tương thích OS/kernel và node plugin.
- Quy trình upgrade khi volume đang attach và Pod đang ghi dữ liệu.
- Backup, snapshot consistency và khả năng restore.

Không nâng CSI controller và node plugin theo thứ tự tùy ý nếu tài liệu driver yêu cầu một trình tự cụ thể. Một số driver cho phép rolling update; một số yêu cầu nâng controller trước, sau đó node plugin, hoặc yêu cầu không có operation đang chạy. Cần thử volume lifecycle trên staging: provision, attach, mount, read/write, detach, snapshot, restore và resize.

Nếu CSI lỗi sau nâng cấp, Pod có thể Pending hoặc stuck ở ContainerCreating do attach/mount. Không xóa PVC/PV hoặc force detach khi chưa xác định trạng thái backend volume; thao tác đó có thể gây mất dữ liệu hoặc filesystem corruption.

## Ma trận cho CoreDNS, metrics, ingress và operator

Các add-on thường ít được chú ý nhưng có thể làm cluster mất khả năng vận hành khi không tương thích.

| Add-on | Phụ thuộc cần ghi vào ma trận | Kiểm thử sau nâng cấp |
|---|---|---|
| CoreDNS | Kubernetes service discovery, Corefile plugins, upstream DNS và provider config | Resolve Service FQDN, external name, latency và cache |
| Metrics Server | Metrics API, kubelet authentication/TLS và API aggregation | `kubectl top`, HPA resource metrics và APIService condition |
| Ingress/Gateway | Kubernetes API, Ingress/Gateway API version, CRD, webhook, load balancer | Route, TLS, health check, traffic shift và status condition |
| cert-manager | CRD, webhook, controller và API version | Certificate issuance/renewal, webhook conversion và CA bundle |
| Autoscaler | Node group/provider API, scheduler behavior và Kubernetes version | Scale up/down, node provisioning, taint/label và drain |
| Service mesh | CRD, admission webhook, sidecar/ambient proxy, CNI và dataplane | Injection, mTLS, traffic policy, telemetry và upgrade mixed-version |
| Policy engine | Admission API, CRD, CEL/webhook và policy schema | Allow/deny cases, webhook latency và failure policy |
| Monitoring agent | Kernel/runtime, kubelet metrics, CRI log path và API | Metrics/logs/traces coverage và resource overhead |
| Device plugin | Kernel driver, runtime integration, extended resource API | Node allocatable, scheduling, device health và workload access |

Với operator, cần kiểm tra cả phiên bản controller và CRD. Một controller mới có thể không tương thích với custom resource được tạo bởi schema cũ; nâng controller trước khi nâng CRD hoặc ngược lại đều có thể sai tùy sản phẩm.

## Lập kế hoạch nâng cấp theo từng giai đoạn

Một kế hoạch nâng cấp nên thể hiện các tổ hợp phiên bản theo từng giai đoạn, không chỉ trạng thái đầu và cuối.

### Giai đoạn 1: inventory và preflight

1. Thu thập version của control plane, node, runtime, OS, CNI, CSI và add-on.
2. Xác định cluster provider, upgrade path được hỗ trợ và phiên bản trung gian bắt buộc.
3. Lập danh sách API deprecated/removed và CRD conversion.
4. Đối chiếu compatibility matrix cho cả trạng thái hiện tại, trạng thái trung gian và đích.
5. Xác định thành phần do provider quản lý và thành phần do đội platform quản lý.
6. Kiểm tra backup, capacity, PDB, maintenance window và workload stateful.

### Giai đoạn 2: thử nghiệm trên môi trường đại diện

- Dùng node image và add-on version giống production.
- Nâng theo cùng thứ tự dự kiến và giữ lại bằng chứng cho từng bước.
- Kiểm tra manifest, Helm chart, operator, webhook và custom resource.
- Thử tạo Pod, gọi Service, attach volume, chạy HPA, drain node và restore dữ liệu mẫu.
- Kiểm tra mixed-version period: node cũ/mới, agent cũ/mới và controller cũ/mới có tương thích đồng thời không?
- Đo thời gian nâng cấp, thời gian Pod reschedule và ảnh hưởng đến SLI.

### Giai đoạn 3: nâng control plane

Với self-managed cluster, nâng theo hướng dẫn của distribution (ví dụ kubeadm) và kiểm tra etcd/control plane health sau mỗi bước. Với managed cluster, dùng upgrade workflow của provider và tuân thủ các điều kiện trước/sau upgrade. Không tự thay đổi control plane component mà provider đang quản lý.

Sau mỗi chặng, kiểm tra API server, scheduler, controller manager, API discovery, admission webhook, CRD và các controller cốt lõi trước khi tiếp tục.

### Giai đoạn 4: nâng node pools và runtime

Nâng node theo từng pool hoặc batch. Có thể dùng rolling node upgrade, surge hoặc blue-green node pool tùy nền tảng. Đảm bảo node mới có OS/kernel/runtime/kubelet nằm trong ma trận tương thích và add-on cần thiết đã sẵn sàng.

Không drain node kế tiếp khi Pod từ node trước chưa reschedule/Ready hoặc PDB đang ở trạng thái không cho phép. Với workload stateful, thực hiện failover/decommission theo hướng dẫn của database trước khi eviction.

### Giai đoạn 5: hoàn tất add-ons và workload

Nâng CNI/CSI/CoreDNS/metrics/ingress/operator theo dependency graph và tài liệu vendor. Sau đó nâng chart/image của workload để bỏ API deprecated và tận dụng API mới. Kiểm tra HPA, DNS, network, storage, ingress, admission và telemetry.

### Giai đoạn 6: đóng upgrade

- Xác minh version thực tế của mọi node và add-on.
- Xác minh API deprecated không còn được gọi trong phạm vi đã kiểm tra.
- Kiểm tra SLI, Pod Ready, restart, scheduling, network và storage.
- Cập nhật inventory/compatibility matrix với phiên bản và ngày xác minh mới.
- Lưu release notes, evidence, ngoại lệ và kế hoạch cho lần nâng tiếp theo.

## Nâng cấp node bằng rolling, surge hoặc blue-green

Các nền tảng có thể hỗ trợ một hoặc nhiều chiến lược:

| Chiến lược | Cách hoạt động | Ưu điểm | Rủi ro/điều kiện |
|---|---|---|---|
| In-place rolling | Cordon/drain, cập nhật node, reboot rồi uncordon; lặp theo batch | Ít cần capacity tạm thời | Node có thể không phục hồi; rollback package khó; phụ thuộc local state |
| Surge | Tạo thêm node mới trước khi xóa node cũ | Có capacity thay thế và giảm thời gian thiếu node | Cần quota/IP/compute tạm thời và budget phù hợp |
| Blue-green node pool | Tạo pool mới với image/runtime đích, chuyển workload rồi loại pool cũ | Dễ kiểm tra pool mới và giữ pool cũ trong thời gian canary | Tốn capacity kép; cần xử lý affinity, taint, volume topology và autoscaler |

Với node image bất biến, surge hoặc blue-green thường dễ tái lập hơn sửa package trực tiếp. Tuy nhiên, volume gắn với zone, local PV, GPU, SR-IOV và Pod anti-affinity có thể làm việc chuyển workload phức tạp. Phải thử trên loại node pool tương ứng.

Ví dụ kiểm tra trước khi drain một node:

```bash
# Xác nhận cluster và node
kubectl config current-context
kubectl get nodes -o wide

# Xem Pod đang chạy trên node và các PDB
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
kubectl get pdb -A

# Cordon và drain trong maintenance window
kubectl cordon <node-name>
kubectl drain <node-name> --ignore-daemonsets

# Sau khi node image/runtime/kubelet mới đã được xác minh
kubectl get node <node-name> -o wide
kubectl uncordon <node-name>
```

Các lệnh minh họa quy trình drain thủ công. Với managed node pool, ưu tiên cơ chế upgrade của provider vì nó có thể quản lý cordon, drain, surge, replacement và health check. Không dùng `--force` hoặc bỏ qua eviction để vượt PDB trong quy trình chuẩn.

## Capacity và điều kiện bảo trì

Upgrade có thể tạm thời tăng số node hoặc Pod. Cần tính trước:

- Quota CPU, memory, GPU và số instance ở từng zone.
- IP capacity của subnet/CNI khi tạo node mới.
- Pod requests, topology spread, anti-affinity và taint/toleration.
- PDB, số replica tối thiểu và thời gian khởi động lại ứng dụng.
- PVC/PV topology, attach limit và thời gian detach/attach.
- Image pull, model warm-up, cache và thời gian readiness.
- Node autoscaler có hỗ trợ pool/version đích không.

PDB giới hạn voluntary eviction qua Eviction API nhưng không bảo vệ trước node crash. Nó cũng không bảo đảm node mới có đủ capacity. Nếu PDB cho phép 0 disruption, drain có thể chờ; cần xác định đó là giới hạn đúng theo yêu cầu availability hay cấu hình không phù hợp.

Không nâng nhiều node cùng lúc chỉ dựa trên số node tổng. Hãy kiểm tra từng failure domain và loại workload để không mất quorum, zone redundancy hoặc khả năng mount volume.

## Xác minh sau mỗi bước nâng cấp

Sau mỗi thành phần, chạy kiểm tra tương ứng trước khi chuyển sang bước tiếp theo.

```bash
# Version control plane và client
kubectl version

# Version node, OS, kernel và runtime
kubectl get nodes -o wide
kubectl get nodes -o custom-columns=NAME:.metadata.name,KUBELET:.status.nodeInfo.kubeletVersion,RUNTIME:.status.nodeInfo.containerRuntimeVersion,OS:.status.nodeInfo.osImage,KERNEL:.status.nodeInfo.kernelVersion

# Pod hệ thống và add-ons
kubectl get pods -n kube-system -o wide
kubectl get deployments,daemonsets -n kube-system

# CRD, APIService và webhook
kubectl get crd
kubectl get apiservices
kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations

# Workload và PDB
kubectl get deployments,statefulsets,daemonsets -A
kubectl get pdb -A

# Sự kiện mới nhất
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Các lệnh này cung cấp bằng chứng ban đầu, nhưng không thay thế test chức năng. Cần chạy smoke test cho DNS, Service routing, NetworkPolicy, PVC, snapshot/restore, Ingress/TLS, HPA, admission và workload stateful.

## Rollback, forward-fix và giới hạn downgrade

Không phải mọi nâng cấp đều có thể rollback bằng cách hạ phiên bản. Với application Deployment, rollback image có thể đơn giản nếu schema tương thích. Với Kubernetes control plane, etcd schema, CRD storage version hoặc storage/network dataplane, downgrade có thể không được hỗ trợ và có thể làm mất khả năng đọc/ghi state.

Trước upgrade, ghi rõ phương án cho từng thành phần:

- **Node image:** giữ node pool cũ trong thời gian canary hoặc rebuild từ image đã biết ổn định nếu nền tảng hỗ trợ.
- **Container runtime:** kiểm tra runtime version cũ còn được hỗ trợ với kubelet/control plane hiện tại không; không downgrade package tùy tiện.
- **CNI/CSI:** xác minh mixed-version và downgrade path của vendor; một số CRD/state có thể đã thay đổi.
- **CRD/operator:** kiểm tra conversion/storage version và dữ liệu custom resource; rollback controller không nhất thiết rollback schema.
- **Control plane:** kiểm tra chính sách provider/distribution; nhiều upgrade path không hỗ trợ downgrade. Chuẩn bị forward-fix hoặc restore theo hướng dẫn chính thức.
- **etcd:** snapshot chỉ được dùng theo quy trình restore đã kiểm thử; restore có thể làm mất thay đổi control plane phát sinh sau snapshot.

Forward-fix thường là lựa chọn phù hợp hơn khi schema hoặc API đã thay đổi không thể đảo ngược. Ví dụ, nếu một add-on mới tạo CRD state mà controller cũ không hiểu, cần dùng phiên bản controller tương thích hoặc migration CRD theo hướng dẫn thay vì hạ control plane một cách tùy tiện.

## Chẩn đoán lỗi tương thích sau upgrade

| Triệu chứng | Nhóm nguyên nhân | Bằng chứng cần thu thập |
|---|---|---|
| API request bị từ chối sau control plane upgrade | API version đã bị loại bỏ hoặc schema validation thay đổi | API server response, audit logs, manifest và controller version |
| Operator không reconcile custom resource | CRD schema/storage version hoặc conversion webhook lỗi | CRD `served/storage/storedVersions`, webhook endpoints/logs và controller logs |
| Pod không có IP hoặc mất kết nối | CNI/agent/kernel/IPAM không tương thích | CNI DaemonSet, node logs, IPAM state, route và network test |
| Pod Pending sau node upgrade | Kubelet/runtime, taint, capacity, affinity hoặc volume topology | Scheduler events, node conditions, runtime status và PVC events |
| PVC attach/mount thất bại | CSI driver/sidecar/CRD hoặc backend storage không tương thích | CSI controller/node logs, VolumeAttachment và provider events |
| DNS lỗi trên nhiều namespace | CoreDNS config/plugin hoặc network path | CoreDNS logs, Service endpoints và DNS query test |
| HPA không có metrics | Metrics server/APIService hoặc resource metrics issue | `kubectl top`, APIService condition, HPA events |
| Ingress/Gateway route lỗi | Controller/CRD/API version hoặc webhook | Controller logs, route status, certificate và load balancer target |
| Admission chặn mọi request | Webhook không sẵn sàng hoặc failurePolicy không phù hợp | Webhook service/endpoints, TLS, timeout và API server logs |
| Runtime không tạo Pod sandbox | CRI socket/version, cgroup, snapshotter hoặc CNI | Kubelet/runtime logs, CRI status và node image config |

Khi gặp lỗi, dừng các batch tiếp theo và xác định thành phần nào không còn tương thích. Không nâng đồng thời nhiều add-on khi chưa xác định nguyên nhân vì sẽ làm mất khả năng khoanh vùng.

## Tình huống tổng hợp: nâng Kubernetes minor và CNI/CSI

Một cluster hiện tại dùng Kubernetes minor `N`, CNI phiên bản `C1`, CSI phiên bản `S1`, container runtime `R1` và node image `I1`. Mục tiêu là nâng lên Kubernetes `N+1`, CNI `C2`, CSI `S2`, runtime `R2` và node image `I2`.

Quy trình không bắt đầu bằng cách thay tất cả version cùng lúc. Đội platform lập ma trận và phát hiện:

- CNI `C2` yêu cầu kernel tối thiểu có trong node image `I2`.
- CSI `S2` yêu cầu CRD snapshot version mới và external-provisioner tương thích.
- Operator quản lý snapshot cần nâng CRD trước controller.
- Runtime `R2` được hỗ trợ với kubelet của Kubernetes `N+1`, nhưng không được hỗ trợ với kubelet quá cũ trong giai đoạn node mixed-version.
- Upgrade control plane `N` lên `N+1` được provider hỗ trợ theo một bước, nhưng node pool cần nâng sau đó.

Từ các điều kiện này, dependency graph xác định các bước cụ thể theo hướng dẫn provider: chuẩn bị CRD/operator và add-on theo yêu cầu; nâng control plane; nâng node image/runtime/kubelet theo batch; hoàn tất CNI/CSI rollout; chạy smoke test cho network và volume. Nếu vendor yêu cầu CNI mới trước control plane, thứ tự phải điều chỉnh tương ứng.

Ở mỗi bước, ghi nhận version đang chạy và version đã xác minh. Không chuyển sang batch node tiếp theo khi CNI/CSI chưa healthy hoặc Pod chưa reschedule. Nếu CNI `C2` lỗi trên canary, giữ các node còn lại ở trạng thái ổn định, thu thập log và dùng rollback/forward-fix được vendor hỗ trợ.

## Quy trình chuẩn để lập và dùng ma trận tương thích

1. **Inventory:** ghi nhận version và owner của control plane, node, runtime, OS, CNI, CSI và add-ons.
2. **Chọn target:** xác định Kubernetes/runtime/node image/add-on version đích theo support window và nhu cầu vận hành.
3. **Đọc compatibility sources:** đối chiếu release notes, version skew, provider upgrade path và ma trận từng vendor.
4. **Xác định API/CRD changes:** tìm API deprecated/removed, CRD served/storage version, conversion webhook và operator requirements.
5. **Lập dependency graph:** xác định thứ tự nâng, trạng thái mixed-version được phép và các bước không thể đảo ngược.
6. **Chuẩn bị:** backup, capacity, PDB, node pool, maintenance window, observability và rollback/forward-fix.
7. **Thử nghiệm:** chạy cùng đường nâng cấp trên staging; kiểm tra network, storage, admission, autoscaling và workload.
8. **Canary:** nâng một nhóm nhỏ hoặc một node pool đại diện; xác minh version và behavior.
9. **Mở rộng theo batch:** chỉ tiếp tục khi batch trước đạt điều kiện; dừng khi có lỗi tương thích.
10. **Đóng upgrade:** xác minh toàn bộ version, API usage, workload health, cập nhật matrix và lưu evidence.

## Những hiểu lầm thường gặp

- **Từng phiên bản đều được hỗ trợ nghĩa là tổ hợp được hỗ trợ:** compatibility phải kiểm tra theo cặp/nhóm và cả trạng thái trung gian.
- **Nâng control plane xong là cluster đã nâng cấp:** node, kubelet, runtime và add-on có thể vẫn ở phiên bản cũ.
- **Có thể nhảy qua mọi minor release:** upgrade path phụ thuộc distribution/provider và có thể yêu cầu từng chặng.
- **CRD mới chỉ cần cập nhật YAML:** stored object có thể cần conversion hoặc storage version migration.
- **CNI/CSI là add-on độc lập:** chúng phụ thuộc Kubernetes API, kernel, runtime, CRD và sidecar versions.
- **Node `Ready` chứng minh runtime/network/storage tương thích:** cần test Pod sandbox, routing, volume operation và workload thực tế.
- **PDB bảo vệ mọi upgrade:** PDB chỉ giới hạn voluntary eviction qua Eviction API và không tạo capacity.
- **Có thể downgrade nếu nâng cấp thất bại:** control plane, etcd và CRD state có thể không hỗ trợ downgrade.
- **Một lần staging thành công bảo đảm production:** production có topology, tải, quota và workload khác; cần canary và quan sát theo batch.

## Câu hỏi tự kiểm tra

- Ma trận tương thích khác inventory phiên bản ở điểm nào?
- Vì sao cần ghi cả version hiện tại, đích và trạng thái trung gian?
- Version skew policy ảnh hưởng kubelet, kube-proxy và kubectl như thế nào?
- Vì sao phải kiểm tra API deprecated trước khi nâng Kubernetes minor?
- `served`, `storage` và `status.storedVersions` của CRD có ý nghĩa gì?
- Tại sao nâng CSI cần kiểm tra sidecar và VolumeSnapshot CRD?
- Những điều kiện kernel/runtime nào có thể ảnh hưởng CNI/eBPF?
- Vì sao node image, kubelet và container runtime nên được nâng theo một tổ hợp đã kiểm chứng?
- Khi nào nên dùng rolling, surge hoặc blue-green node pool?
- Vì sao downgrade control plane không phải lúc nào cũng là phương án rollback?
- Sau khi nâng cấp, cần kiểm thử những luồng nào ngoài việc xem node `Ready`?

Nâng cấp nền tảng Kubernetes an toàn cần một ma trận tương thích được kiểm chứng và một đồ thị phụ thuộc phản ánh đúng thứ tự của từng nhà cung cấp. Khi kiểm tra cả phiên bản hiện tại, đích và giai đoạn mixed-version; xử lý API/CRD trước; phối hợp control plane, node, runtime, CNI, CSI và add-on; rồi xác minh bằng smoke test và SLI, đội platform có thể nâng cấp theo từng bước mà giữ được khả năng điều phối, network, storage và vận hành workload.
