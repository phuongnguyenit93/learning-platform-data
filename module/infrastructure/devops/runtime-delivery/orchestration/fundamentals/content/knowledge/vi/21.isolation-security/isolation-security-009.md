# Quản lý bản vá cho nút, runtime và nền tảng điều phối

## Vì sao cần quản lý bản vá theo nhiều lớp?

Một cluster Kubernetes được tạo thành từ nhiều lớp phần mềm: hệ điều hành của node, kernel, container runtime, kubelet, kube-proxy hoặc dataplane tương đương, control plane, datastore của cluster và các add-on như CNI, CSI, CoreDNS, Ingress/Gateway controller, device plugin và công cụ quan sát. Mỗi lớp có chu kỳ phát hành, nguồn cung cấp bản vá, cách triển khai và rủi ro tương thích khác nhau.

Việc cập nhật image của ứng dụng không vá kernel của node. Cập nhật container runtime không tự nâng phiên bản kubelet. Nâng Kubernetes control plane cũng không bảo đảm CNI, CSI hoặc Ingress controller đang dùng tương thích với phiên bản mới. Vì vậy, quản lý bản vá cần có inventory, đánh giá rủi ro, thứ tự nâng cấp, kế hoạch bảo trì và xác minh sau thay đổi.

Trong môi trường điều phối container, bản vá có thể xử lý lỗ hổng bảo mật, lỗi ổn định, lỗi dữ liệu hoặc lỗi tương thích. Một node có thể cần reboot để nạp kernel mới; một kubelet có thể cần restart; một control plane managed có thể được nhà cung cấp nâng cấp theo lịch; một add-on có thể cần nâng riêng. Các thay đổi này có thể làm Pod bị gián đoạn hoặc thay đổi hành vi scheduling/network/storage.

Mục tiêu của quy trình là giảm thời gian node hoặc dịch vụ chạy phiên bản dễ bị tổn thương, đồng thời duy trì khả năng phục vụ và tính toàn vẹn dữ liệu trong suốt quá trình cập nhật.

## Phân biệt patch, minor upgrade và thay đổi cấu hình

Các loại thay đổi thường gặp:

| Loại thay đổi | Phạm vi | Ví dụ | Điều cần kiểm soát |
|---|---|---|---|
| OS/package patch | Hệ điều hành node và thư viện hệ thống | Vá OpenSSL, glibc, systemd hoặc package kernel | Reboot, tương thích driver, image node và thời gian bảo trì |
| Kernel update | Kernel đang chạy trên node | Sửa lỗi kernel hoặc module mạng | Reboot hoặc live patch được hỗ trợ; kiểm tra module và workload phụ thuộc kernel |
| Container runtime update | containerd, CRI-O hoặc runtime được nền tảng hỗ trợ | Vá lỗi runtime/CRI | CRI compatibility, cấu hình runtime, snapshotter, registry và thời gian restart |
| Kubernetes patch release | Phiên bản patch của control plane/kubelet | Sửa lỗi bảo mật hoặc lỗi trong cùng minor release | Release notes, thứ tự control plane/node và add-on tương thích |
| Kubernetes minor upgrade | Nâng minor version | Chuyển cluster sang minor tiếp theo | Version skew, API deprecated/removed, admission và add-on |
| Add-on update | CNI, CSI, CoreDNS, ingress, metrics hoặc device plugin | Nâng CNI daemon hoặc CSI controller | Compatibility matrix, rollout strategy và ảnh hưởng traffic/storage |
| Application image patch | Image của ứng dụng và thư viện bên trong | Rebuild image với base image đã vá | SBOM, digest, regression test và rollout workload |
| Configuration change | Tham số bảo mật/vận hành | Bật policy, thay cipher hoặc cấu hình kubelet | Drift, restart requirement và khả năng rollback cấu hình |

Patch thường sửa lỗi trong một nhánh phiên bản; minor upgrade có thể thay đổi API, behavior hoặc yêu cầu tương thích. Không nên áp dụng cùng một quy trình cho mọi loại thay đổi. Trước khi thực hiện, xác định chính xác thành phần, phiên bản hiện tại, phiên bản đích và hướng dẫn của nhà cung cấp.

## Lập inventory cho cluster

Không thể vá thứ mà đội vận hành không biết đang tồn tại. Inventory nên ghi nhận:

- Cluster, môi trường, vùng/zone, loại control plane (managed hay tự quản lý) và chủ sở hữu.
- Phiên bản Kubernetes của API server, controller manager, scheduler, kubelet và kube-proxy nếu dùng.
- Hệ điều hành, kernel, kiến trúc CPU, node image, container runtime và phiên bản runtime.
- Node pool, instance type, accelerator, local storage, taint, label và autoscaling configuration.
- CNI, CSI driver, CoreDNS, Ingress/Gateway controller, metrics server, admission controller, policy engine và device plugin.
- Workload stateful, PDB, topology spread, anti-affinity, local PV, hostPath và workload có yêu cầu đặc biệt.
- Nguồn image, registry, digest, SBOM và kết quả quét lỗ hổng của ứng dụng.
- Ngày vá gần nhất, ngày hết hỗ trợ, lịch bảo trì, ngoại lệ và thời hạn xử lý.

Ví dụ lệnh quan sát ban đầu:

```bash
# Phiên bản client và server
kubectl version

# Phiên bản node, OS image và kernel
kubectl get nodes -o wide
kubectl describe node <node-name>

# Các Pod hệ thống và add-on trong namespace thường dùng
kubectl get pods -n kube-system -o wide

# DaemonSet và Deployment hệ thống
kubectl get daemonsets,deployments -n kube-system

# Node labels, taints và capacity
kubectl get nodes --show-labels
kubectl describe node <node-name>
```

Các lệnh này cung cấp một phần inventory. Phiên bản container runtime và kernel có thể xem trong thông tin node hoặc qua công cụ quản lý node/OS. Không nên coi `kubectl version` là inventory đầy đủ của mọi thành phần cluster.

## Đánh giá lỗ hổng và ưu tiên bản vá

Không phải mọi CVE có cùng mức độ khẩn cấp. Cần kết hợp mức nghiêm trọng của lỗ hổng với khả năng khai thác trong môi trường thực tế.

Các yếu tố nên xem xét:

1. **Severity và CVSS:** mức độ tác động kỹ thuật được công bố.
2. **Exploitability:** đã có exploit công khai hoặc bằng chứng bị khai thác ngoài thực tế chưa?
3. **Exposure:** thành phần có thể truy cập từ Internet, mạng tenant, Pod không tin cậy hay chỉ từ node quản trị?
4. **Privilege:** khai thác cần quyền local, quyền root, quyền tạo Pod, quyền truy cập API hay không xác thực?
5. **Blast radius:** ảnh hưởng một container, một node, toàn cluster, control plane hay nhiều tenant?
6. **Data sensitivity:** thành phần có thể truy cập Secret, dữ liệu persistent, credential hoặc metadata service không?
7. **Mitigation:** có thể tạm giảm exposure bằng NetworkPolicy, firewall, admission policy hoặc tắt tính năng bị ảnh hưởng không?
8. **Patch availability:** nhà cung cấp đã phát hành bản vá, bản cập nhật node image hoặc hướng dẫn giảm thiểu chưa?

Một CVE có CVSS cao nhưng chỉ ảnh hưởng tính năng không được bật có thể có thứ tự xử lý khác một lỗ hổng có exploit đang được dùng để tấn công node Internet-facing. Ngược lại, không nên trì hoãn bản vá chỉ vì chưa có exploit công khai nếu thành phần có quyền cao và phạm vi ảnh hưởng lớn.

Tổ chức nên xác định SLA vá theo mức rủi ro và nghĩa vụ tuân thủ. Ví dụ, chính sách nội bộ có thể yêu cầu xử lý lỗ hổng đang bị khai thác trong thời gian ngắn hơn lỗ hổng ít khả năng khai thác. Các mốc cụ thể phải do tổ chức quy định; không có một thời hạn duy nhất phù hợp với mọi cluster.

### Phân biệt bản vá node và bản vá application image

Một node đã được vá kernel không có nghĩa thư viện OpenSSL trong image ứng dụng đã được cập nhật. Container image mang theo nhiều package user-space riêng. Tương tự, rebuild image ứng dụng không cập nhật kernel host.

Quy trình vá đầy đủ thường có hai luồng:

- **Host/platform patching:** cập nhật OS, kernel, runtime, kubelet, control plane và add-on.
- **Workload image patching:** rebuild image từ base image mới, quét SBOM/CVE, ký image nếu quy trình yêu cầu và rollout Pod.

Nếu image chạy lâu mà không được rebuild, package dễ tổn thương vẫn tồn tại dù node host đã vá. Nếu host chưa vá, container image mới cũng không xử lý được lỗ hổng kernel/runtime.

## Xác định trách nhiệm với managed và self-managed Kubernetes

Trong managed Kubernetes, nhà cung cấp thường quản lý một phần control plane, nhưng khách hàng vẫn phải hiểu trách nhiệm với node pool, workload image, add-on và cấu hình bảo mật. Phạm vi cụ thể tùy dịch vụ và gói sử dụng.

| Thành phần | Managed Kubernetes | Self-managed Kubernetes |
|---|---|---|
| API server/control plane | Nhà cung cấp thường vận hành và vá theo chính sách dịch vụ; khách hàng chọn version/lịch nếu dịch vụ hỗ trợ | Đội platform chịu trách nhiệm cài đặt, vá, HA, backup và kiểm tra |
| etcd/datastore | Thường do nhà cung cấp quản lý; cần hiểu chính sách backup/restore và trách nhiệm dữ liệu | Đội platform quản lý topology, snapshot, encryption, restore và nâng cấp |
| Worker node OS/kernel | Có thể do khách hàng chọn node image và triển khai update; một số dịch vụ có node auto-upgrade | Đội platform xây node image, patch package, reboot và thay node |
| Kubelet/runtime | Theo node image hoặc cơ chế upgrade của nhà cung cấp | Đội platform quản lý version, CRI và thứ tự nâng cấp |
| CNI/CSI/CoreDNS | Có thể do nhà cung cấp quản lý một phần hoặc khách hàng cài add-on | Đội platform quản lý compatibility, patch và rollout |
| Application image | Đội phát triển/platform chịu trách nhiệm | Đội phát triển/platform chịu trách nhiệm |
| Policy và cấu hình workload | Khách hàng chịu trách nhiệm phần lớn | Đội platform và ứng dụng cùng chịu trách nhiệm |

Không nên mặc định “managed” nghĩa là mọi thành phần đều tự vá. Cần kiểm tra trách nhiệm trong tài liệu dịch vụ, lịch nâng cấp, kênh thông báo và quyền kiểm soát phiên bản.

## Thứ tự nâng cấp và tương thích phiên bản

Kubernetes có chính sách version skew giữa các thành phần. Kubelet, kube-proxy, kubectl và các control plane component không thể được nâng tùy ý theo thứ tự bất kỳ. Chính sách cụ thể thay đổi theo phiên bản và loại cluster; trước mỗi lần nâng cấp phải đối chiếu ma trận version skew chính thức cho phiên bản đích.

Một nguyên tắc vận hành phổ biến là nâng control plane theo hướng dẫn của nền tảng trước, sau đó nâng node/kubelet theo từng nhóm. Với cluster tự quản lý bằng kubeadm, quy trình nâng cấp có các bước riêng cho control plane và worker; phải theo đúng hướng dẫn của phiên bản đang dùng. Với managed cluster, nhà cung cấp có thể tự điều phối control plane và yêu cầu khách hàng nâng node pool sau đó.

Các điểm cần xác minh:

- Kubelet không được mới hơn API server theo chính sách version skew.
- Các control plane instance trong cluster HA phải ở trạng thái version được hỗ trợ trong giai đoạn nâng cấp.
- kube-proxy hoặc dataplane tương đương phải tương thích với API server và CNI.
- CNI, CSI, CoreDNS, ingress, metrics server, admission webhook và operator phải hỗ trợ Kubernetes version đích.
- API beta/deprecated có thể bị loại bỏ trong minor upgrade; manifest và controller cần được cập nhật trước.
- Runtime phải đáp ứng CRI và yêu cầu của phiên bản kubelet/nền tảng.

Không nên chọn phiên bản đích chỉ vì đó là bản mới nhất. Hãy chọn phiên bản còn hỗ trợ, được nhà cung cấp cluster hỗ trợ và tương thích với add-on cùng workload.

## Chuẩn bị trước khi vá control plane

Control plane là lớp điều khiển toàn cluster. Lỗi trong quá trình nâng cấp có thể ảnh hưởng scheduling, reconciliation, API access và khả năng quản trị. Với self-managed cluster, cần chuẩn bị kỹ hơn:

- Xác minh HA, trạng thái API server, scheduler, controller manager và etcd.
- Xác minh etcd cluster khỏe, đủ quorum và không có alarm về dung lượng/latency.
- Tạo snapshot etcd theo hướng dẫn của phiên bản và xác minh có thể truy cập bản backup.
- Kiểm tra certificate expiry, encryption-at-rest configuration và quyền truy cập backup.
- Đọc release notes, known issues, API deprecation và upgrade path được hỗ trợ.
- Xác minh add-on và admission webhook tương thích với API version đích.
- Chuẩn bị console/SSH/break-glass access và kế hoạch phục hồi control plane.
- Đặt maintenance window, thông báo các nhóm ứng dụng và tạm dừng thay đổi không liên quan.

Snapshot etcd không phải bản sao lưu application database hoặc persistent volume. Cần backup riêng cho dữ liệu nghiệp vụ và storage. Việc restore etcd có thể làm cluster quay về trạng thái control plane cũ; phải hiểu tác động đến resource đã thay đổi sau thời điểm snapshot.

Với managed control plane, nhà cung cấp thường chịu trách nhiệm backup và HA nội bộ, nhưng khách hàng vẫn cần hiểu chính sách khôi phục, export cấu hình cluster, backup dữ liệu ứng dụng và kiểm tra add-on/workload.

## Vá node theo chiến lược drain và replace

Node thường chứa nhiều Pod và có thể đang giữ kết nối, local cache hoặc volume. Không nên reboot đồng loạt mọi node trong một cluster đang phục vụ traffic. Cách phổ biến là chia node thành batch hoặc node pool, di chuyển workload có kiểm soát, vá hoặc thay node rồi xác minh.

Quy trình cơ bản:

1. Chọn một node hoặc một nhóm nhỏ thuộc node pool có đủ capacity dự phòng.
2. Kiểm tra Pod, PDB, local storage, topology, volume và workload đặc biệt trên node.
3. Cordon node để ngăn Pod mới được scheduler đặt lên đó.
4. Drain bằng Eviction API để Pod controller-managed được thay thế ở node khác; thao tác tôn trọng PDB nếu dùng cơ chế eviction thông thường.
5. Vá OS/kernel/runtime/kubelet theo node image hoặc quy trình package được hỗ trợ.
6. Reboot nếu cần để nạp kernel/runtime mới, hoặc tạo node mới từ image đã vá rồi loại node cũ.
7. Xác minh node `Ready`, version và add-on; kiểm tra workload đã Ready và traffic ổn định.
8. Uncordon node nếu giữ lại node đó; nếu dùng immutable node replacement, xóa node cũ theo quy trình của nền tảng.
9. Chỉ tiếp tục batch tiếp theo khi các chỉ số và PDB đã trở lại trạng thái an toàn.

### Cordon và drain khác nhau thế nào?

- `kubectl cordon` đánh dấu node `Unschedulable`, ngăn scheduler đặt Pod mới lên node. Các Pod hiện tại vẫn tiếp tục chạy.
- `kubectl drain` đánh dấu node không nhận Pod mới và yêu cầu eviction các Pod phù hợp. Workload controller có thể tạo Pod thay thế ở node khác nếu có capacity.
- `kubectl uncordon` cho phép scheduler xem node là ứng viên trở lại.

Ví dụ thao tác trong maintenance window:

```bash
# Kiểm tra node và Pod trước bảo trì
kubectl get nodes -o wide
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>

# Kiểm tra PDB trong các namespace liên quan
kubectl get pdb -A

# Ngăn scheduler đặt Pod mới lên node
kubectl cordon <node-name>

# Evict Pod theo chính sách PDB
kubectl drain <node-name> --ignore-daemonsets

# Sau khi vá/reboot và xác minh node Ready
kubectl get node <node-name>
kubectl uncordon <node-name>
```

`--ignore-daemonsets` bỏ qua Pod do DaemonSet quản lý vì DaemonSet controller chịu trách nhiệm chạy Pod tương ứng trên node. Drain không tự xóa DaemonSet Pod theo cách thông thường.

Trước khi drain, kiểm tra Pod dùng `emptyDir`, local PV, hostPath hoặc không có controller quản lý. Một số Pod không thể được thay thế tự động. Tùy chọn `--delete-emptydir-data` cho phép xóa dữ liệu `emptyDir` khi drain; chỉ dùng khi đã xác nhận dữ liệu đó có thể mất. Không dùng `--force` hoặc `--disable-eviction` như cách mặc định để vượt qua Pod không được quản lý hoặc PDB, vì có thể làm gián đoạn vượt kế hoạch.

### PodDisruptionBudget không bảo đảm mọi node đều có thể drain

PDB giới hạn voluntary disruption qua Eviction API. Nếu `disruptionsAllowed` bằng 0, drain có thể chờ vì không được phép evict thêm Pod. Đây thường là tín hiệu bảo vệ tính sẵn sàng, không phải lỗi cần vượt qua bằng force.

Trước maintenance, kiểm tra:

- PDB `minAvailable` hoặc `maxUnavailable` có phù hợp với replica và topology không?
- Pod thay thế có thể được scheduler đặt lên node còn lại không?
- Node còn đủ CPU/memory/GPU và volume topology không?
- Có workload stateful cần decommission hoặc failover trước không?
- DaemonSet, local storage hoặc Pod standalone có cần xử lý riêng không?

PDB không bảo vệ trước node crash hoặc mất điện đột ngột. Nó cũng không hiểu quorum của database; ứng dụng stateful cần cơ chế membership/decommission riêng.

## Ưu tiên immutable node image và node replacement

Thay vì sửa package thủ công trên node đang chạy, nhiều nền tảng sử dụng node image đã được build và kiểm tra trước. Khi có bản vá, tạo image mới chứa OS/kernel/runtime/kubelet tương thích, kiểm tra trong staging, sau đó tăng node pool mới và giảm node pool cũ theo batch.

Lợi ích:

- Node mới có cấu hình lặp lại được và ít drift.
- Có thể kiểm tra image, package version và hardening trước khi đưa vào production.
- Rollback node pool dễ xác định hơn so với sửa chữa thủ công nhiều package.
- Dễ chứng minh node đang chạy image version nào.
- Có thể kết hợp surge capacity để workload được reschedule mà không giảm quá nhiều replica.

Node replacement không tự giải quyết mọi vấn đề. Local data có thể mất khi node bị thay; volume có topology zone; Pod có affinity/taint; GPU driver và device plugin cần thời gian sẵn sàng. Cần xác minh storage và workload stateful trước khi xóa node cũ.

## Vá container runtime và kubelet

Container runtime chịu trách nhiệm tạo, chạy và quản lý container thông qua CRI. Kubelet giao tiếp với runtime để thực hiện desired state của Pod. Nâng runtime hoặc kubelet có thể làm gián đoạn container, ảnh hưởng image pull, storage snapshotter, logging, cgroup, network namespace và lifecycle hook.

Trước khi cập nhật:

- Xác minh runtime/version được Kubernetes release và nhà cung cấp node hỗ trợ.
- Kiểm tra CRI socket, cấu hình registry mirror, certificate, sandbox image và snapshotter.
- Kiểm tra cgroup driver và cấu hình cgroup v1/v2 theo yêu cầu nền tảng.
- Kiểm tra plugin/agent phụ thuộc runtime, ví dụ security agent, logging hoặc GPU runtime.
- Drain node nếu quy trình nâng cấp yêu cầu restart kubelet/runtime hoặc reboot.
- Xác minh kubelet và runtime trở lại healthy, Pod sandbox được tạo, image pull và volume mount hoạt động.

Không nên cập nhật containerd hoặc CRI-O bằng cách cài package tùy ý nếu node image hoặc dịch vụ Kubernetes yêu cầu một phiên bản cụ thể. Dùng cơ chế nâng cấp được nhà cung cấp hỗ trợ và ghi lại phiên bản runtime thực tế.

## Vá CNI, CSI và add-on cluster

Add-on có thể ảnh hưởng toàn cluster dù chỉ chạy trong một namespace hệ thống. CNI điều khiển kết nối Pod và có thể triển khai agent trên mọi node; CSI quản lý attach/mount volume; CoreDNS cung cấp DNS; Ingress/Gateway controller xử lý traffic vào; device plugin quảng bá tài nguyên chuyên dụng.

| Thành phần | Phạm vi ảnh hưởng | Kiểm tra trước/sau cập nhật |
|---|---|---|
| CNI | Pod networking, IPAM, routing, NetworkPolicy | Pod-to-Pod, Pod-to-Service, egress, policy enforcement và node agent |
| CSI driver | Attach/detach, mount, snapshot và resize volume | PVC/PV, attach latency, mount, I/O và restore test |
| CoreDNS | DNS discovery cho Service và tên ngoài cluster | DNS query, latency, cache, forwarding và lỗi NXDOMAIN/SERVFAIL |
| kube-proxy/dataplane | Service virtual IP và load balancing | ClusterIP, NodePort nếu dùng, endpoint update và connection behavior |
| Ingress/Gateway | Traffic vào cluster | Route, TLS, certificate, health check và load balancer target |
| Metrics server | Resource metrics cho HPA và kubectl top | Metrics API, HPA conditions và số liệu CPU/memory |
| Admission/policy engine | Cho phép hoặc từ chối resource | Webhook availability, latency, fail-open/fail-closed policy và audit |
| Device plugin | GPU/FPGA/accelerator resource discovery | Node allocatable, Pod scheduling, device health và runtime integration |

Đọc compatibility matrix và release notes của add-on trước khi cập nhật Kubernetes minor version. Một CNI mới có thể yêu cầu kernel feature hoặc CRD mới; CSI driver có thể thay đổi behavior của volume; admission webhook không sẵn sàng có thể chặn request tạo Pod hoặc làm API request timeout.

Với add-on chạy bằng DaemonSet, rollout thường diễn ra theo node. Cần xem `maxUnavailable`, readiness và khả năng hoạt động đồng thời giữa phiên bản cũ/mới. Không nâng tất cả add-on cùng lúc nếu chưa xác định dependency và thứ tự yêu cầu.

## Cập nhật workload image để xử lý CVE

Khi scanner phát hiện lỗ hổng trong base image hoặc thư viện ứng dụng, quy trình xử lý nên bao gồm:

1. Xác định image và package bị ảnh hưởng qua SBOM/scanner.
2. Xác minh package nằm trong runtime image hay chỉ ở build stage.
3. Chọn base image hoặc dependency đã vá từ nguồn tin cậy.
4. Rebuild image từ source và lockfile đã kiểm soát.
5. Chạy unit/integration/security tests và kiểm tra tương thích runtime.
6. Quét lại image, ghi SBOM và ký artifact nếu quy trình yêu cầu.
7. Đẩy image mới với tag bất biến hoặc digest.
8. Rollout canary/staging rồi production theo chiến lược cập nhật.
9. Xác minh Pod thực sự chạy image digest mới và scanner không còn phát hiện lỗ hổng liên quan.

Không nên sửa package bên trong container đang chạy. Thay đổi đó mất khi Pod được tạo lại và không tạo ra artifact có thể tái lập. Hãy rebuild image và triển khai phiên bản mới.

## Triển khai bản vá theo từng vòng (rings)

Áp dụng bản vá theo batch giúp phát hiện vấn đề sớm trước khi ảnh hưởng toàn bộ cluster. Một chiến lược tham khảo:

1. **Lab/dev:** kiểm tra image/node patch và add-on trên môi trường không phục vụ production.
2. **Staging:** chạy workload đại diện, kiểm tra CNI/CSI, rollout, drain, reboot và recovery.
3. **Canary node pool:** cập nhật một node hoặc một nhóm nhỏ trong production có blast radius thấp.
4. **Batch production:** tăng dần số node được cập nhật sau khi batch trước ổn định.
5. **Completion:** xác minh toàn bộ node, workload, SLI, version và inventory.

Canary nên đại diện cho các loại node và workload quan trọng. Nếu cluster có GPU pool, storage-optimized pool và general-purpose pool, kiểm tra riêng từng loại vì driver, device plugin, local storage và scheduling constraint khác nhau.

### Surge và capacity dự phòng

Khi dùng node replacement, cần capacity để chạy node mới trong lúc node cũ vẫn tồn tại. Nếu cluster không đủ quota hoặc vùng cloud hết capacity, node pool mới có thể không tạo được. Nếu drain node cũ trước khi có capacity thay thế, Pod có thể Pending và availability giảm.

Trước khi bắt đầu, tính đến:

- CPU/memory/GPU requests của Pod và allocatable còn lại.
- PDB và số replica tối thiểu cần duy trì.
- Pod anti-affinity và topology spread có thể hạn chế placement.
- PVC/PV zone affinity và thời gian detach/attach.
- Quota cloud, giới hạn IP của CNI và địa chỉ subnet.
- Thời gian boot node, pull image và warm-up ứng dụng.

Không chỉ dựa vào tổng CPU/memory của cluster; scheduler cần một node cụ thể thỏa mọi request, taint, affinity và volume constraint.

## Kế hoạch bảo trì node mẫu

Một node pool có sáu worker chạy API stateless và một số worker xử lý nền. Mục tiêu là cập nhật OS/kernel và container runtime theo từng node, giữ tối thiểu năm replica API khả dụng và không làm mất message.

| Giai đoạn | Hành động | Điều kiện tiếp tục |
|---|---|---|
| Preflight | Kiểm tra version, PDB, replica, capacity, queue lag và backup cần thiết | Không có incident; node khác đủ capacity |
| Canary | Cordon/drain một node, vá hoặc thay node | Node mới Ready; API endpoint và queue worker hoạt động |
| Observe | Theo dõi SLI, restart, CNI/CSI, runtime và lỗi ứng dụng | Metrics ổn định trong khoảng quan sát đã định |
| Batch 2 | Cập nhật thêm một node | PDB cho phép; Pod đã reschedule và Ready |
| Remaining nodes | Tiếp tục từng node hoặc batch nhỏ | Mỗi batch đạt điều kiện giống canary |
| Verify | Kiểm tra version, node health, workload và inventory | Không còn node dễ tổn thương trong phạm vi bản vá |

Nếu workload có trạng thái, cần xác minh checkpoint/ack và dữ liệu trước khi eviction. Với database, thực hiện failover hoặc decommission thành viên theo tài liệu database trước khi drain node; PDB không thay thế quy trình đó.

## Xác minh sau bản vá

Một thao tác cài package hoặc cập nhật node image thành công chưa chứng minh cluster hoạt động đúng. Sau mỗi batch cần kiểm tra:

- Node `Ready`, version kubelet, OS image và kernel đang chạy đúng bản mong muốn.
- Container runtime healthy và Pod sandbox được tạo bình thường.
- CNI cấp IP, routing và NetworkPolicy hoạt động.
- CSI attach/mount, đọc/ghi volume và snapshot hoạt động.
- CoreDNS phân giải Service và external name.
- Service endpoint và Ingress/Gateway route hoạt động.
- HPA, metrics server, scheduler và admission webhook không báo lỗi.
- Workload có đủ replica Ready/Available, không có restart bất thường hoặc Pod Pending kéo dài.
- SLI, error rate, latency, queue lag, database replication lag và storage latency nằm trong ngưỡng.
- Scanner/inventory xác nhận phiên bản đã vá và không còn package bị ảnh hưởng trong phạm vi mục tiêu.

Một số bản vá kernel chỉ có hiệu lực sau reboot. Cần kiểm tra kernel đang chạy (`uname -r` trên node hoặc thông tin tương đương), không chỉ kiểm tra package đã cài. Với live kernel patching, xác minh công cụ và kernel support matrix cho biết lỗ hổng cụ thể đã được vá; không mặc định mọi kernel update đều có thể áp dụng mà không reboot.

## Rollback và phương án phục hồi

Rollback node/platform patch không giống rollback application Deployment. Với immutable node image, có thể giữ node pool cũ và chuyển traffic/workload về image đã biết ổn định nếu nền tảng cho phép. Với in-place package update, quay về phiên bản package cũ có thể không được hỗ trợ hoặc không an toàn; đôi khi phương án tốt hơn là rebuild node từ image chuẩn trước đó.

Trước khi vá, xác định:

- Có thể giữ node pool cũ trong giai đoạn canary không?
- Node image cũ còn được hỗ trợ và không chứa lỗ hổng nghiêm trọng cần xử lý ngay không?
- Cấu hình runtime/kubelet có được version control và có thể tái tạo không?
- Có backup dữ liệu và snapshot etcd cần thiết không?
- Có cách restore hoặc thay node mà không mất local data không?
- Nếu control plane đã nâng version, có được phép downgrade không? Nhiều đường nâng cấp Kubernetes không hỗ trợ downgrade; cần kiểm tra chính sách chính thức.
- Add-on có thể quay về phiên bản cũ tương thích với control plane hiện tại không?

Không nên giả định có thể downgrade control plane hoặc etcd snapshot một cách đơn giản sau khi đã thay đổi schema/state. Nếu downgrade không được hỗ trợ, cần phương án forward-fix hoặc restore theo hướng dẫn của nền tảng.

## Điều tra khi node hoặc workload không phục hồi sau patch

Nếu node không trở lại `Ready`, cần xác định lớp bị lỗi trước khi tiếp tục cập nhật các node khác.

```bash
# Node condition và thông tin tổng quan
kubectl get nodes -o wide
kubectl describe node <node-name>

# Pod trên node và Pod Pending sau drain
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
kubectl get pods -A --field-selector status.phase=Pending

# Sự kiện cluster gần đây
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Trạng thái DaemonSet hệ thống
kubectl get daemonsets -n kube-system
kubectl get pods -n kube-system -o wide

# PDB và khả năng disruption
kubectl get pdb -A
```

Với quyền truy cập node, kiểm tra log kubelet, container runtime, systemd, kernel journal, CNI/CSI agent và trạng thái filesystem. `kubectl describe node` thường cho thấy condition như `MemoryPressure`, `DiskPressure`, `PIDPressure` hoặc `NetworkUnavailable`; event có thể chỉ ra kubelet không heartbeat, runtime không phản hồi hoặc node không đủ tài nguyên.

| Dấu hiệu | Lớp có thể gặp lỗi | Kiểm tra tiếp |
|---|---|---|
| Node `NotReady` sau reboot | kubelet, runtime, network hoặc OS boot | systemd/journal, CRI socket, kubelet config và node condition |
| Pod sandbox không tạo được | container runtime hoặc CNI | runtime logs, CNI daemon, IPAM và CRI errors |
| Pod chạy nhưng không kết nối Service | CNI, kube-proxy/dataplane hoặc NetworkPolicy | Pod IP, route, endpoint, policy và node agent |
| PVC mount thất bại | CSI, topology hoặc attach limit | CSI controller/node plugin, PV events và cloud volume state |
| DNS lỗi trên nhiều Pod | CoreDNS hoặc network path | CoreDNS Pod/logs, Service endpoint và DNS query |
| Admission request timeout | webhook/policy engine | webhook endpoint, TLS cert, availability và failure policy |
| GPU Pod Pending | device plugin, driver hoặc node pool | extended resource allocatable, plugin Pod và driver logs |
| Pod không thể reschedule | capacity, PDB, affinity hoặc volume locality | scheduler events, node capacity, PDB và PV topology |

Nếu phát hiện lỗi trong canary, dừng batch tiếp theo. Giữ lại log, event, image/package version và thời điểm thay đổi; khôi phục node hoặc add-on theo runbook trước khi tiếp tục.

## Bảo vệ chuỗi cung ứng bản vá

Bản vá cần đến từ nguồn đáng tin cậy và có thể xác minh. Với node image và application image:

- Dùng repository/package source và registry được tổ chức phê duyệt.
- Xác minh chữ ký hoặc provenance khi nhà cung cấp hỗ trợ.
- Pin phiên bản hoặc digest để tránh tag mutable thay đổi ngoài dự kiến.
- Lưu SBOM và kết quả scan cho artifact được triển khai.
- Giới hạn quyền build/publish và quyền thay đổi node image.
- Không đưa secret vào image layer hoặc build log.
- Ghi nhận artifact version, node pool, cluster, rollout time và người phê duyệt.
- Theo dõi end-of-life của OS, Kubernetes minor, runtime và add-on.

Không phải mọi cảnh báo scanner đều có thể khắc phục bằng cách nâng một package riêng lẻ. Một package có thể được nhà cung cấp backport security fix mà version string không tăng như dự kiến; cần dùng advisory và package metadata của distribution để xác minh. Ngược lại, package mới hơn không bảo đảm đã xử lý đúng CVE nếu build source hoặc patch set không rõ.

## Quản lý ngoại lệ và thời hạn vá

Đôi khi chưa thể vá ngay vì nhà cung cấp chưa có bản sửa, workload chưa tương thích hoặc maintenance window chưa sẵn sàng. Ngoại lệ cần có:

- CVE/package/cluster/node pool bị ảnh hưởng.
- Lý do kỹ thuật và bằng chứng tương thích chưa đạt.
- Exposure và blast radius hiện tại.
- Biện pháp giảm thiểu tạm thời, ví dụ giới hạn network, tắt API/feature dễ tổn thương hoặc tăng giám sát.
- Người chịu trách nhiệm và người chấp thuận.
- Ngày hết hạn ngoại lệ và ngày đánh giá lại.
- Kế hoạch vá hoặc thay thế thành phần khi có bản sửa.

Ngoại lệ không nên trở thành trạng thái vĩnh viễn. Khi bản vá có sẵn hoặc điều kiện thay đổi, cần đánh giá lại và đóng ngoại lệ.

## Quy trình quản lý bản vá từ phát hiện đến hoàn tất

1. **Inventory:** xác định cluster, node, OS, kernel, runtime, Kubernetes component, add-on và application image.
2. **Detect:** nhận advisory từ nhà cung cấp, scanner, SBOM và nguồn thông báo bảo mật.
3. **Triage:** đánh giá severity, exploitability, exposure, privilege và blast radius.
4. **Plan:** chọn phiên bản đích, thứ tự nâng cấp, compatibility matrix, maintenance window, capacity và rollback/recovery.
5. **Prepare:** backup phù hợp, kiểm tra PDB, workload stateful, node pool, quota, image và runbook.
6. **Canary:** cập nhật một nhóm nhỏ và quan sát node, runtime, add-on, Pod và SLI.
7. **Roll forward in batches:** tiếp tục theo batch khi canary đạt điều kiện; dừng nếu xuất hiện lỗi vượt ngưỡng.
8. **Verify:** xác minh phiên bản thực tế, workload health, traffic, storage, network và kết quả scanner.
9. **Record:** cập nhật inventory, patch status, ngoại lệ, evidence và ngày hoàn tất.
10. **Review:** đánh giá sự cố phát sinh, cải thiện automation và cập nhật lịch vá định kỳ.

## Tình huống tổng hợp: vá kernel và container runtime cho worker pool

Một node pool gồm tám worker chạy API, background worker và một số Pod có PVC. Nhà cung cấp OS phát hành kernel patch và container runtime patch để xử lý lỗ hổng nghiêm trọng. Node cần reboot để kernel mới có hiệu lực.

Quy trình có thể triển khai như sau:

1. Xác định node pool, workload, PDB, local storage, volume topology và capacity còn lại.
2. Kiểm tra runtime version đích tương thích với kubelet/Kubernetes release đang chạy.
3. Xác minh CNI, CSI, security agent và logging agent hỗ trợ node image mới.
4. Tạo node image mới và kiểm tra ở staging, bao gồm Pod networking, volume mount, image pull và restart.
5. Tạo một node canary từ image mới; chờ node `Ready`, device/network/storage agent healthy.
6. Cordon và drain một node cũ; quan sát Pod replacement, PDB, request success và queue lag.
7. Thay node cũ bằng node đã vá; xác minh kernel đang chạy và runtime đang dùng đúng version.
8. Nếu canary ổn định, tiếp tục từng node hoặc batch nhỏ. Nếu Pod Pending do volume locality, xử lý topology trước khi drain node kế tiếp.
9. Khi toàn bộ pool đã thay, đối chiếu inventory và scanner để xác nhận CVE không còn trong phạm vi mục tiêu.
10. Ghi lại thời gian gián đoạn, lỗi phát sinh, node image digest và kết quả xác minh.

Nếu runtime mới khiến CNI không tạo được sandbox hoặc CSI mount lỗi, dừng rollout node pool. Không tiếp tục reboot các node còn lại. Giữ node pool cũ nếu còn an toàn và được hỗ trợ; nếu không, triển khai forward-fix theo compatibility guidance của nhà cung cấp.

## Những hiểu lầm thường gặp

- **Vá node là đã vá container image:** package user-space trong image cần rebuild riêng.
- **Managed cluster tự vá tất cả:** trách nhiệm node, add-on và workload tùy dịch vụ.
- **Cài kernel package nghĩa là kernel mới đang chạy:** nhiều trường hợp cần reboot hoặc xác minh live patch.
- **Drain sẽ tự di chuyển mọi Pod an toàn:** Pod standalone, local storage, PDB và volume topology có thể ngăn hoặc làm thay đổi kết quả.
- **PDB bảo vệ trước node crash:** PDB chủ yếu giới hạn voluntary eviction qua Eviction API.
- **Có thể downgrade Kubernetes bất kỳ lúc nào:** nhiều đường nâng cấp không hỗ trợ downgrade; cần kiểm tra upgrade path chính thức.
- **CNI/CSI có thể nâng độc lập mà không cần kiểm tra:** add-on phụ thuộc Kubernetes version, kernel, CRD và runtime.
- **Scanner hết cảnh báo nghĩa là cluster an toàn:** cần kiểm tra exposure, cấu hình và các lỗ hổng chưa có signature hoặc chưa được scanner nhận diện.
- **Một lần canary thành công chứng minh mọi node pool đều ổn:** node GPU, storage và network-specialized có thể có dependency riêng.

## Câu hỏi tự kiểm tra

- Patch OS, kernel, container runtime và Kubernetes minor upgrade khác nhau thế nào?
- Vì sao cần inventory cả CNI, CSI, CoreDNS và device plugin?
- Khi đánh giá CVE, ngoài CVSS cần xem xét exposure và exploitability ra sao?
- Trách nhiệm vá control plane khác gì giữa managed và self-managed Kubernetes?
- Vì sao cần kiểm tra version skew trước khi nâng kubelet và control plane?
- `cordon`, `drain` và `uncordon` có tác dụng khác nhau thế nào?
- PDB bảo vệ loại disruption nào và không bảo vệ loại nào?
- Vì sao immutable node image giúp giảm configuration drift?
- Những điều kiện nào cần xác minh trước khi reboot node có PVC/local storage?
- Vì sao patch node không thay thế việc rebuild application image?
- Nếu CNI hoặc CSI lỗi sau canary, nên làm gì trước khi cập nhật batch tiếp theo?
- Những bằng chứng nào xác nhận bản vá đã có hiệu lực sau reboot?

Quản lý bản vá cho node, runtime và nền tảng điều phối là một quy trình liên tục gồm inventory, triage, chuẩn bị, rollout theo batch và xác minh. Cordon/drain giúp bảo trì node có kiểm soát; node image bất biến giúp tái tạo cấu hình; compatibility matrix giảm rủi ro version skew; còn kiểm tra CNI, CSI, workload và SLI xác nhận cluster vẫn phục vụ đúng sau thay đổi. Khi tách rõ trách nhiệm platform và application, mỗi bản vá có thể được triển khai với phạm vi ảnh hưởng đo được và bằng chứng hoàn tất rõ ràng.
