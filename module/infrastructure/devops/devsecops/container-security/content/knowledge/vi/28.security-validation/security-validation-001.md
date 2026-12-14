# Thiết kế phòng thực hành cô lập và dữ liệu thử nghiệm

> **Chương:** Kiểm chứng bảo mật  
> **Bài học:** Thiết kế phòng thực hành cô lập và dữ liệu thử nghiệm  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — học bảo mật container từ xây dựng image, quét CVE/SBOM, provenance, bảo vệ registry, giới hạn đặc quyền Linux, Secrets, policy Pod/Kubernetes đến runtime monitoring và ứng phó sự cố.

## 1. Tình huống: một bài kiểm thử “vô hại” đi nhầm môi trường

Một nhóm DevSecOps muốn chứng minh NetworkPolicy đang chặn egress. Họ tạo Pod kiểm thử trong namespace `staging` trên cluster **dùng chung** với production, chạy tool trong container để gọi một URL “test” và vô tình gắn ServiceAccount có quyền đọc Secret. Khi kiểm tra, họ thấy kết nối thất bại và đánh dấu PASS. Nhưng:

- Endpoint vốn không mở hoặc DNS không phân giải được: thất bại **không chứng minh NetworkPolicy** đã chặn.
- Namespace cùng cluster **không phải** ranh giới kernel/node hoặc cloud IAM tuyệt đối.
- Pod có thể truy cập DNS, service endpoints, cloud metadata hoặc registry qua các đường mà test không kiểm soát.
- Mẫu dữ liệu “đã ẩn danh” thực chất được lấy từ giao dịch khách hàng, còn chứa định danh gián tiếp.
- Người kiểm thử dùng quyền admin, mount Docker/containerd socket hoặc cấp `privileged` chỉ vì bài lab không chạy.
- Không có TTL/owner cho namespace nên tài nguyên thử nghiệm tồn tại nhiều tháng, tiêu tốn quota và tạo đường tấn công mới.

Thiết kế phòng thực hành bảo mật phải bảo đảm **ba điều cùng lúc**: hành vi thử nghiệm có ý nghĩa, không gây ảnh hưởng ngoài phạm vi và có bằng chứng để phân biệt PASS, FAIL, BLOCKED hay NOT_RUN.

**Nguyên tắc trọng tâm:** cô lập không phải một lệnh `docker run` hoặc một nhãn namespace. Cô lập là tập hợp các ranh giới **host/hypervisor, cluster, identity, network, storage, image, dữ liệu và quy trình** được thiết kế, xác minh rồi dọn dẹp.

### Kết quả học tập

Sau bài, người học sẽ:

1. Phân loại lab theo mức nguy cơ và chọn ranh giới phù hợp: process sandbox, Docker network namespace, VM, dedicated Kubernetes cluster/cloud account.
2. Giải thích vì sao container và Kubernetes namespace **không tự thay thế** VM/cluster isolation cho code không tin cậy.
3. Xây threat model về escape, lạm dụng Secrets, lateral movement, data exfiltration và tác động tài nguyên/chi phí.
4. Thiết kế tài khoản, network, storage, registry và quyền truy cập **không liên thông production**.
5. Sinh dữ liệu tổng hợp (synthetic), fixture được version-control và marker rõ ràng; phân biệt dữ liệu synthetic với dữ liệu production đã masking.
6. Dùng Docker với `--network none`, non-root, drop capabilities, read-only rootfs, giới hạn tài nguyên và tmpfs.
7. Dùng Kubernetes Pod Security Admission Restricted, `securityContext`, `ResourceQuota` và ServiceAccount token minimization.
8. Thực hành kiểm chứng chính sách bằng ca hợp lệ/vi phạm và phân biệt lỗi RBAC/schema/CNI với policy enforcement.
9. Thiết kế test egress **chỉ tới các fixture nội bộ** và kiểm tra bằng chứng kiểm soát âm/dương.
10. Xây test matrix, evidence manifest, CI/CD gates, health monitoring, cleanup và tiêu chí kết thúc lab.

**Phạm vi an toàn:** bài chỉ hướng dẫn hành vi benign trên Docker host/cluster thử nghiệm **đã được cấp quyền**. Không tải/chạy malware, khai thác CVE, scan mạng ngoài phạm vi, dùng credentials production, cài privileged node agents hoặc sửa cụm dùng chung. Nếu không có lab được phê duyệt, thực hiện review manifest và `--dry-run=server` trong test cluster được phép; không tự tạo tài nguyên production.

## 2. Phân biệt *mục tiêu kiểm chứng* và *hành động thử nghiệm*

Mỗi bài lab phải bắt đầu bằng một giả thuyết kiểm soát có thể bác bỏ:

| Mục tiêu | Hành vi benign | Kỳ vọng khi policy đúng | Sai lầm phổ biến |
| --- | --- | --- | --- |
| Rootless process | `id -u` trong container | UID khác 0 | Docker CLI chạy được ≠ process non-root |
| Read-only root filesystem | Tạo file ở `/etc` trong sandbox | Bị từ chối đúng filesystem rule | Bất kỳ exit nonzero đều coi PASS |
| Writable temporary data | Ghi marker trong tmpfs/emptyDir đã cấp | Thành công; checksum đúng | Ghi trực tiếp host filesystem |
| Disable app API token | Kiểm tra PodSpec `automountServiceAccountToken: false` | Không tự mount token do controller | Không chứng minh toàn bộ IAM permissions |
| Restricted admission | Pod benign hợp lệ/fixture privileged không hợp lệ, chỉ dry-run | Good ALLOW, bad DENY bởi PSA | Bad DENY do RBAC cũng được đếm PASS |
| Network egress | HTTP tới service lab được phép và service lab bị cấm | Allowed kết nối, denied không | Denied target vốn đang chết |
| Resource caps | Process nhẹ, quota/spec introspection | Có CPU/memory/ephemeral limits, agent healthy | Tạo stress/DoS để “chứng minh” |
| Image trust | Verify digest/signature offline/trong CI | Artifact tin cậy được cho phép | Mutable tag có scan xanh = an toàn |
| Runtime signal | Spawn benign process đã thông báo trước | Sensor ghi đúng Pod/container | Không có alert = không có tấn công |
| IR evidence | Lưu metadata/log marker và hash | Readback PASS | Xóa Pod rồi mới tìm evidence |

**Mỗi ca cần hai vế:** *stimulus* (làm gì) và *oracle* (nguồn chứng minh vì sao được cho phép/từ chối). Lỗi kết nối, timeout hoặc thông báo Forbidden không có reason chính xác chỉ là **INCONCLUSIVE**, chưa đủ để xác nhận kiểm soát mong muốn.

## 3. Cô lập phòng thực hành là gì và không phải là gì?

**Isolation boundary** là phạm vi mà mã/danh tính/dữ liệu/traffic của lab không thể vượt qua để chạm tài sản ngoài ý định, theo threat model. Nó gồm:

- **Compute boundary:** VM/hypervisor, node, kernel, container runtime, cgroups/namespaces, sandbox runtime.
- **Control-plane boundary:** Kubernetes API server, cluster roles, admission webhooks, node labels/taints, cluster-scoped resources.
- **Identity boundary:** cloud account/project/subscription, IAM role, ServiceAccount token, registry identity, vault/Secret backend.
- **Network boundary:** firewall/VPC/subnet, default route, DNS, egress proxy, CNI policy, host networking, metadata endpoints.
- **Data boundary:** test dataset, volumes/PVC, snapshots, logging, backups, artifact registry và notebook/laptop.
- **Operational boundary:** owner, approval, budget, TTL, change control, observability, cleanup, incident contact.

**Namespace Kubernetes** là ranh giới phân nhóm tên/tài nguyên và có thể kết hợp RBAC, quota, PSA, NetworkPolicy, nhưng các Pods có thể chia sẻ node kernel/cluster control plane và quyền của các cluster-scoped agents. Namespace **không đủ** cho việc chạy code đối kháng không tin cậy hoặc host-level experiments.

**Container Linux** chia sẻ kernel với host khi process-isolated; `--network none` ngắt network của container, nhưng Docker daemon/host và host-mounted secrets vẫn là trust boundary khác. Nếu kịch bản đòi chạy code thực sự không tin cậy, ưu tiên VM tách riêng hoặc sandbox do platform xác minh, không dựa riêng vào flags Docker.

## 4. Threat model cho phòng thực hành DevSecOps

```mermaid
flowchart TD
  A["Người học / CI runner"] --> B["Lab control plane và credentials"]
  B --> C["Pod/container runtime"]
  C --> D["Synthetic dataset + local test endpoint"]
  C -. "Rủi ro host/kernel escape" .-> E["Node/VM và Docker socket"]
  C -. "Rủi ro egress/lateral" .-> F["Production APIs, cloud metadata, internet"]
  B -. "Quyền quá rộng" .-> G["Secrets, cluster-admin, registry"]
  D -. "Copy/backup/log leak" .-> H["External data stores/SIEM"]
  I["Firewall + VM/cluster separation"] --> F
  J["RBAC + PSA + IAM"] --> B
  K["Quotas + encrypted test storage + TTL"] --> C
```

**Tài sản có nguy cơ:** production workloads và customer data; admin kubeconfig; Docker/CRI sockets; cloud credentials và metadata service; private registry/CI secrets; internal services; node resources/cost budget; logs có dữ liệu nhạy cảm.

**Mô hình đối tượng thực hiện:** người học có thể thao tác sai context, script test có bug, base image không đáng tin, policy/CNI có lỗ hổng, container process bị khai thác, hoặc thông tin synthetic bị lẫn với secret thật.

### 4.1. Các sự kiện không được xem là “ngoại lệ lab” mặc định

- Gắn `/var/run/docker.sock` hoặc containerd socket vào Pod để đơn giản hóa bài kiểm thử.
- Chạy privileged, hostPID, hostNetwork, hostPath, HostProcess hoặc node-level debug ngoài kế hoạch được duyệt.
- Tạo Kubernetes `ClusterRoleBinding cluster-admin` cho mọi học viên.
- Sao chép production kubeconfig/Secret/database dump vào namespace lab.
- Mở NodePort/Ingress công khai cho test endpoint giả mà không có access control.
- Dùng lab để scan địa chỉ Internet, nội bộ doanh nghiệp hoặc hệ thống của bên thứ ba.
- Disable audit/EDR/CNI/Pod Security Standards để test “chạy được”.
- Đặt tên dữ liệu giả giống key thực, dùng token thật với lời hứa sẽ thu hồi sau.

## 5. Lựa chọn cấp cô lập theo mức rủi ro

| Cấp | Tình huống nên dùng | Ranh giới tối thiểu | Không đủ cho |
| --- | --- | --- | --- |
| 0 — đọc-only và lint | Xem manifests, policy unit tests, data fixtures offline | Local repo ít quyền, không secrets, không deploy | Kiểm tra runtime/kube admission |
| 1 — Docker offline | Non-root/rootfs RO, file fixtures, image runtime flags | Lab Docker host/VM riêng, `--network none`, no mounts, resource caps | Mã không tin cậy có nguy cơ kernel escape |
| 2 — Kubernetes namespace lab | PSS, quota, service identity, CNI policy smoke tests | **Cluster lab riêng**, namespace riêng, test accounts, deny egress | Host/kernel attack tests hoặc cluster-admin changes |
| 3 — VM/cluster độc lập | Admission/CRI/CNI/CSI integration, sandbox runtime | Dedicated VM/cluster + firewall/IAM + image registry rules | Không an toàn khi dùng production trust credentials |
| 4 — tổ chức-managed security range | Các thử nghiệm tấn công/forensic được phê duyệt riêng | Lab hạ tầng cách ly vật lý/logic, giám sát, legal approval | Ngoài phạm vi bài này; không tự nâng lab |

**Quy tắc chọn mức:** dùng ranh giới đáp ứng *rủi ro tối đa có thể xảy ra*, không chỉ hành vi dự kiến. Ví dụ thao tác “thử privileged Pod” **không chạy thật** ở namespace lab; dùng negative server dry-run. Nếu bắt buộc làm host security research, cần môi trường level cao và phê duyệt riêng.

## 6. Đầu vào bắt buộc của một bản thiết kế lab

Trước khi tạo container/Pod, điền vào bản mô tả:

| Thuộc tính | Ví dụ đúng | Cần tránh |
| --- | --- | --- |
| Mục tiêu | “PSS Restricted deny privileged Pod bằng đúng rule” | “Thử xem hack được gì” |
| Owner | Team DevSecOps, người trực và người duyệt | Namespace không owner |
| Cluster/host | Dedicated dev security lab, context đã xác minh | `prod`/shared cluster không rõ |
| Thời gian | 1 buổi, cleanup trong ngày theo lịch duyệt | Không có TTL |
| Dữ liệu | Fixture generated trong container, `LAB_DATA_ONLY` | Production exports “đã ẩn danh” |
| Image | Chỉ image từ registry được duyệt, pin digest khi có | Pull tuỳ tiện theo tag mutable |
| Identity | ServiceAccount không có RoleBinding; token automount false | Dev account cluster-admin trong Pod |
| Network | Chỉ giao tiếp fixtures nội bộ, egress ngoài chặn bằng firewall | Default-open Internet/metadata |
| Storage | `emptyDir` sizeLimit, không PVC/hostPath production | Reuse persistent volumes chứa dữ liệu thật |
| Compute | CPU/memory/PID/ephemeral quotas, node pool lab | Stress không giới hạn |
| Test matrix | Good ALLOW, bad DENY, false-positive, API/runtime evidence | Mọi nonzero đều tính PASS |
| Cleanup | Owner, script/commands đã review, resource inventory | `prune`/`kubectl delete --all` |
| Incident path | Ai được dừng lab và thu evidence nếu bất thường | Không ai phụ trách |

Đánh giá prerequisites: Kubernetes version, Pod Security Admission mode, CNI/NetworkPolicy support, CRI/image platform, cloud firewall, CSI/PVC nếu liên quan, Docker daemon OS/runtime; không suy tất cả tính năng đều có trên mọi môi trường.

## 7. Kiến trúc tham chiếu: không có đường tin cậy trở lại production

```mermaid
flowchart LR
  U["Học viên / CI service identity"] --> V["Cổng đăng nhập chỉ lab, MFA/role"]
  V --> C["Cluster/VM lab riêng"]
  C --> N["Namespace sv001-lab: PSS Restricted + quota"]
  N --> P["Non-root Pod client + synthetic data"]
  N --> S["Fixture Pod allow/deny HTTP nội bộ"]
  P -->|"Allowed by NetworkPolicy"| S
  C --> L["Lab-only logs / evidence"]
  C -. "Default denied at VPC/firewall boundary" .-> I["Internet / metadata / production"]
  P -. "No host mounts / no auto token" .-> H["Host runtime and Secrets"]
```

**Thiết kế hạ tầng:** mạng/subnet cho lab không có routing/peering tới production; cloud account/project riêng với IAM boundaries; deny Internet egress/metadata nếu không có nhu cầu; DNS chỉ tới resolver được kiểm soát. Image pulls có thể dùng mirror/proxy nội bộ đã được phê duyệt trong giai đoạn chuẩn bị; không cho workloads test có egress tùy ý chỉ để kéo image.

**Thiết kế trong cluster:** PSS Restricted, admission policy image trust, namespaced RBAC, ResourceQuota, LimitRange, read-only rootfs/emptyDir, NetworkPolicy với **positive/negative tests thực**. Không cấp Pod/ServiceAccount quyền cluster-scoped. Với CI, ephemeral worker identity chỉ được thao tác namespace mình sở hữu.

**Giới hạn:** Kubernetes control plane, node image cache, DNS và system DaemonSets có thể vẫn liên thông tài nguyên ngoài namespace; muốn isolation cấp cao phải xây **cluster/VM/network boundary** trước.

## 8. Quyền sở hữu và phê duyệt lab

Lab không nên mở vô thời hạn. Quy trình tối thiểu:

1. Service/platform owner duyệt phạm vi và chọn cấp cô lập.
2. Security owner duyệt test data classification, image sources, cảnh báo/an toàn và điều cấm.
3. Người học/CI có identity riêng, role giới hạn vào lab; không chia kubeconfig admin.
4. Định danh tài nguyên qua namespace, labels, ticket ID, lease/expiry và chi phí.
5. Ghi baseline trước test: policies, node/driver versions, active network restrictions, quota.
6. Test hành vi benign theo positive/negative cases và theo dõi log/cost/drops.
7. Sau test, giữ evidence đã redacted theo retention và dọn chỉ resource do mình tạo.
8. Owner xác nhận không còn Pods, PVC, LoadBalancer/Ingress, IAM grants hoặc registry artifacts tồn dư.

**Nên tách hai quyền:** quyền triển khai fixture bình thường và quyền thay đổi infrastructure/security policy (PSA, CNI, firewall, cluster roles). Người học không cần cấp thứ hai cho phần lớn bài.

## 9. Cô lập host, VM và tài khoản cloud

### 9.1. Tại sao dùng VM/dedicated node?

Docker containers hoặc Pods Linux có thể chia sẻ kernel host; host-level vulnerability hoặc runtime socket access làm blast radius vượt namespace. Dedicated VM/cluster giảm khả năng ảnh hưởng production khi thực hành security validation.

Những điểm cần khóa:

- Base OS và kubelet/CRI/Docker được vá, hardening theo tổ chức.
- Node chỉ dành cho lab, không chạy production workloads trên cùng host nếu bài có rủi ro cao.
- Không mount host home directory, SSH agents, kubeconfig, Docker/CRI sockets hoặc cloud instance credentials vào container test.
- VPC/network firewall không route tới production, object storage/registry/Secret backend có identity lab.
- Disk encryption/snapshot/backup theo classification; không gắn production backup volumes vào lab.
- Giới hạn quyền tạo VM, public IP, LoadBalancer, cloud roles và budget/quota.
- Logs, audit và cost metrics có owner, TTL/retention rõ.
- Có phương án phá hủy/rebuild VM lab từ image sạch sau phiên thử nghiệm.

### 9.2. Ranh giới cloud metadata

Ngay cả khi Pod không mount Kubernetes token, node có thể có cloud instance identity/metadata endpoint nếu cloud/network setup cho phép. Phải kiểm tra IMDS restrictions, workload identity, network routing và CNI egress; không coi `automountServiceAccountToken: false` là biện pháp chặn mọi loại credential. Lab dùng account/project riêng, không cấp role production trên node.

## 10. Docker: cô lập process khác với quyền Docker daemon

Quyền điều khiển Docker socket thường rất mạnh trên host. `--user 10001` hạn chế UID **bên trong** container nhưng không hạ quyền người đang điều khiển daemon trên host. Do đó:

- Chỉ dùng Docker engine trên host/VM test được phê duyệt.
- Xác minh `docker context show`/`docker info` trước lệnh tạo/xóa.
- Không gắn `/var/run/docker.sock` hoặc Docker Desktop admin APIs vào lab containers.
- `--network none` để giảm network của chính container; không phải firewall toàn host.
- `--cap-drop ALL`, `--security-opt no-new-privileges`, `--read-only`, `--user`, `--pids-limit` và CPU/memory caps làm giảm attack surface.
- Dùng `--tmpfs /tmp` cho dữ liệu giả cần ghi; không mount real host paths.
- `docker run --rm` dọn object khi process kết thúc, nhưng không tự xóa logs copy ngoài container hoặc registry image đã pull.
- Docker `--internal` bridge là một lớp networking; **không** tự thay host firewall/VM isolation và phải kiểm chứng route/host exposure.

Không chạy Docker-in-Docker privileged hoặc tự thêm user vào `docker` group production để làm lab thuận tiện.

## 11. Kubernetes: namespace không là toàn bộ sandbox

Một namespace cung cấp tên tài nguyên và một số security controls, nhưng các thành phần sau có phạm vi lớn hơn:

| Thành phần | Scope | Rủi ro nếu lab có quyền |
| --- | --- | --- |
| Node/kernel/kubelet/CRI | Node/cluster | Privileged Pod, hostPath, runtime socket, host PID access |
| ClusterRole/ClusterRoleBinding | Cluster-wide | Lab identity có thể đọc Secret/nodes toàn cluster |
| Validating/Mutating admission webhooks | Cluster | Policy/test changes ảnh hưởng app ngoài lab |
| CustomResourceDefinitions | Cluster | Thử nghiệm schema có thể thay semantics toàn cluster |
| CNI/NetworkPolicy dataplane | Node/cluster tùy plugin | Network escape, không enforce rule, deny production |
| Node labels/taints/tolerations | Cluster scheduling | Pod lab đi vào node production |
| StorageClass/CSI | Cluster | Snapshot/PVC binding chứa dữ liệu thật |
| Registry/CI credential | Ngoài cluster | Image push/pull và provenance compromise |
| Logging/metrics/EDR | Node/cluster | Có thể thu dữ liệu tenant khác |

**Không đặt bài lab host-level trên cluster multi-tenant chỉ bằng cách tạo namespace mới.** Khi phải thử admission webhook, container escape, privileged runtime hoặc node agent, dùng dedicated cluster/VM cao hơn và phê duyệt operator riêng.

## 12. Kubernetes RBAC và ServiceAccount trong phòng lab

Nguyên tắc:

1. Dùng namespaced ServiceAccount chuyên dụng nếu workload cần gọi API.
2. Nếu **không** cần API: đặt `automountServiceAccountToken: false` trong PodSpec; không cấp RoleBinding.
3. Người học được cấp Role trong namespace test với verbs/resources tối thiểu, không tự cấp `cluster-admin`.
4. Hạn chế `pods/exec`, `pods/attach`, `pods/ephemeralcontainers` vì có thể truy cập dữ liệu trong container hoặc debug.
5. Hạn chế quyền `get/list/watch secrets` và `create pods` tại namespace có Secret production.
6. Không dùng wildcard resources/verbs chỉ để lab chạy.
7. Dùng `kubectl auth can-i` để kiểm tra quyền người gọi nhưng **không coi mọi kết quả “no” là bằng chứng chính sách khác đang đúng**.
8. Impersonation qua `--as` chỉ khi operator có quyền impersonate và đã phê duyệt; không tự xin grant mới.

**Ví dụ ServiceAccount không có RoleBinding:** có thể dùng cho workload không cần API, nhưng còn các system permissions và admission policies theo cluster. Việc không tạo RoleBinding riêng không đủ nếu cluster có grants quá rộng; audit effective permissions theo platform.

## 13. Network isolation: thêm “oracle” và chứng cứ dataplane

Để test NetworkPolicy, hãy có **ít nhất hai endpoint thật sự phục vụ TCP/HTTP**:

- **ALLOWED fixture:** Pod server `role: allowed` nghe port 8080 nội bộ.
- **DENIED fixture:** Pod server `role: blocked` nghe **cùng port** 8080 nội bộ.
- **CLIENT:** Pod `role: client`; NetworkPolicy chỉ cho egress tới `role: allowed` port 8080.

Không mở NodePort, Ingress, LoadBalancer hoặc public IP. Sử dụng Pod IP động trong lab để tránh phụ thuộc DNS khi kiểm tra egress; chỉ dùng sau khi xác minh IP thuộc **Pod test trong đúng cluster**.

**Positive-control bắt buộc:** chứng minh DENIED fixture đang khỏe từ một nguồn được phép trước khi kết luận CLIENT không kết nối được là do policy. Khi muốn truy cập bằng DNS/Service name, phải xét thêm DNS egress và kube-dns/CoreDNS permissions; một thất bại DNS không chứng minh TCP egress bị deny.

**NetworkPolicy phụ thuộc CNI.** Policies có tính cộng gộp (additive): nếu có policy khác cũng chọn CLIENT và cho egress rộng hơn, một deny giả định có thể không có tác dụng. Vì vậy thực hiện trong **cluster riêng**, inventory tất cả policies/admin policies và kiểm chứng bằng flows. Không dùng public Internet làm endpoint cho negative tests.


## 14. Thiết kế storage trong lab: tách tạm thời và bền vững

| Cơ chế | Sử dụng phù hợp | Hạn chế cần ghi |
| --- | --- | --- |
| Container writable layer | File tạm của một process/container | Có thể bị mất khi container xóa/GC; không là backup |
| Docker tmpfs | Data marker vô hại, không bền | Có thể có giới hạn RAM, không tự là Secret store |
| Docker named volume | Bài kiểm thử persistence có phạm vi riêng | Có thể vẫn tồn tại sau xóa container, cần cleanup |
| Docker bind mount | Chỉ khi thực sự cần, trỏ vào thư mục lab cách ly | Có thể truy cập/chỉnh host data; **không** mount home/SSH/kubeconfig |
| Kubernetes `emptyDir` | Lab Pod nhỏ, seed dữ liệu khi startup | Sống qua container restart, mất khi Pod bị xóa/evicted |
| Kubernetes `emptyDir.medium: Memory` | File tạm nhạy cảm thấp, RAM-backed trên Linux | Ăn tài nguyên memory, không là persistent evidence store |
| PVC/CSI test | Backup/restore và permissions thuộc phạm vi | StorageClass/volume handle/reclaim có thể kéo dài sau Pod |
| ConfigMap | Schema/data synthetic công khai trong cluster lab | Không dùng cho dữ liệu có tính nhạy cảm thật |
| Kubernetes Secret | Test đường cấp credential **sandbox-only** khi cần | Base64 không phải encryption; vẫn phải hạn chế RBAC và node access |
| Object storage lab | Artifact/evidence với retention được phê duyệt | Cần bucket riêng, IAM/encryption, không mở anonymous access |

**Thiết kế mặc định:** Pod lab non-root, rootfs read-only, chỉ ghi vào `emptyDir` hạn chế dung lượng. Không cần PVC/hostPath nếu chỉ kiểm tra PSA, NetworkPolicy hoặc process identity. Khi Pod bị xóa, dữ liệu trong `emptyDir` cũng có thể biến mất; thu trước những marker cần làm bằng chứng.

### 14.1. Không dựa vào cleanup ngẫu nhiên

Docker `--rm` xóa container object khi process kết thúc, nhưng không tự xóa named volumes/registry cache/logs đã export. Kubernetes namespace deletion làm tài nguyên trong namespace bị xóa, nhưng cluster-scoped CRDs/roles, cloud firewall, PV reclaim, external buckets, IAM roles hoặc LoadBalancers có thể cần vòng đời riêng. Phòng lab phải có **resource inventory** và xác nhận sau cleanup.

## 15. Image supply chain: dữ liệu lab sạch không có nghĩa image sạch

Một test image là phần mềm có thể bị khai thác, và container security lab **không** nên được miễn mọi policy:

1. Chọn nguồn registry được platform phê duyệt.
2. Pin immutable digest ở CI/production validation; tag `busybox:1.36.1` trong bài chỉ minh họa.
3. Kiểm tra image OS/architecture với node pool; không chạy Windows image trên Linux Pod.
4. Review base image, package versions, CVE scan, SBOM và provenance khi có.
5. Ký artifact và xác minh signer/builder identity bằng policy phù hợp, không chỉ xem chữ ký tồn tại.
6. Không bake token, password, kubeconfig, customer data hoặc signing key vào image/Dockerfile layers.
7. Không tạo privileged DinD builder trong cluster lab để “tiện build”.
8. Cho phép image pull qua registry mirror/proxy được kiểm soát; lab workload lúc chạy có thể không cần egress Internet.
9. Không dùng `:latest` làm bằng chứng image trust; lấy actual imageID/digest từ CRI/Docker metadata.
10. Bảo đảm registry retention/GC và artifact cleanup thuộc owner lab; tránh để image thử nghiệm chưa vá sống mãi ở shared registry.

**Khác biệt:** thành công của `kubectl apply --dry-run=server` chứng minh schema/admission accept ở API server, chưa chứng minh image đã pull, signature đã được kiểm tra bởi mọi admission controller hoặc process chạy an toàn trên node.

## 16. Phân loại dữ liệu: synthetic, masked, pseudonymous và thật

| Loại | Nguồn | Có thể dùng mặc định trong lab không? |
| --- | --- | --- |
| **Synthetic từ đầu** | Sinh mới theo schema, không có người/tài khoản thật | **Có**, nếu không vô tình chứa định danh/tokens thật |
| **Public reference/documentation** | Dữ liệu được phép tái sử dụng, rõ giấy phép | Có điều kiện: vẫn phải xét privacy/license/scope |
| **Masked production** | Thay vài ký tự tên/email/ID từ dữ liệu thật | **Không mặc định**: còn liên kết và nguy cơ re-identification |
| **Pseudonymized** | Thay identifier có thể đảo ngược qua mapping key | Vẫn là dữ liệu cá nhân trong nhiều bối cảnh; phải quản lý như sensitive |
| **Anonymized production** | Đã xử lý giảm khả năng nhận diện theo phương pháp/tiêu chuẩn | Không tự tin chỉ vì tool báo “anonymized”; cần privacy review |
| **Raw production** | Database dump, Secret, logs, tickets thật | **Không** dùng trong lab bài này |
| **Real security credential** | OAuth token, private key, kubeconfig, cloud role | Không đưa vào datasets; chỉ sandbox-issued short-lived creds khi bài đòi thật, qua issuer hợp lệ |

**Synthetic không tự đảm bảo không có dữ liệu nhạy cảm** nếu seed/generator được huấn luyện hoặc lấy từ mẫu production, tạo tên/email thực tế hoặc vô tình ghi vào output URLs. Tránh copy production records làm “template” rồi đổi tên; sinh theo schema từ số, danh sách giá trị định trước và địa chỉ dành riêng cho tài liệu.

### 16.1. Những dữ liệu bị cấm đưa vào ví dụ

- Họ tên/email/số điện thoại/địa chỉ khách hàng thật.
- Access tokens, API keys, SSH private keys, recovery phrases, kubeconfig.
- DNS tên nội bộ hoặc IP production có thể liên lạc được.
- Cloud resource IDs/metadata instance thật và database connection strings.
- Nội dung event log/HTTP request body chứa PII hoặc user-generated content chưa review.
- Malware samples, shellcode, exploit payloads, credentials được lấy từ sự cố thật.
- Metadata forensic có thể định danh tenant/người dùng khi chưa được phân quyền chia sẻ.

## 17. Thiết kế schema fixture: đủ phủ trường hợp nhưng không bắt chước khách hàng thật

Ví dụ một bảng kiểm tra điều kiện chính sách/ứng dụng, dùng mã định danh nhân tạo:

| case_id | user_role | resource | expected_result | purpose |
| --- | --- | --- | --- | --- |
| LAB-001 | reader | item-a | allow | Positive: đọc nội dung được cấp phép |
| LAB-002 | anonymous | item-a | deny | Negative: không có quyền |
| LAB-003 | writer | item-a | allow | Positive: quyền sửa khi có role phù hợp |
| LAB-004 | reader | item-b | deny | Negative: vượt object scope |
| LAB-005 | none | empty | deny | Boundary: thiếu role/resource |
| LAB-006 | admin-lab | item-a | allow | Role đặc thù *chỉ trong sandbox* |

**Quan trọng:** bảng này chỉ là **test specification**. Trường `expected_result=deny` không tự làm ứng dụng/chính sách từ chối; cần stimulus thực và nguồn quan sát tương ứng. Tránh đặt nhãn `admin-lab` trùng admin identity thật hoặc dùng object IDs của khách hàng.

Các trường metadata nên có:

```yaml
dataset_id: sv001-synthetic-authz-v1
classification: SYNTHETIC_NON_PRODUCTION
source: GENERATED_FROM_STATIC_FIXTURE
owner: devsecops-training
seed: "2026-12-sv001-lab-v1"
schema_version: "1"
created_for: security-validation-only
allowed_environment: dedicated-lab
contains_real_credentials: false
contains_customer_data: false
expected_expiry: operator-approved-end-of-session
```

Đây là **metadata ví dụ**, không phải Kubernetes Secret/ConfigMap. Tránh dùng timestamp/TTL làm bằng chứng tự động cleanup khi không có controller thực hiện và xác nhận.

## 18. Sinh dữ liệu deterministic: dễ kiểm chứng, không cần Internet

Dữ liệu không bắt buộc phải được tạo bằng package “fake-data” tải từ Internet. Đối với bài kiểm chứng chính sách, vài dòng fixture tĩnh với **expected oracle** thường đáng tin hơn ngẫu nhiên không kiểm soát.

Ví dụ payload text:

```csv
case_id,user_role,resource,expected_result
LAB-001,reader,item-a,allow
LAB-002,anonymous,item-a,deny
LAB-003,writer,item-a,allow
LAB-004,reader,item-b,deny
LAB-005,none,empty,deny
```

Kiểm tra dataset:

- Tất cả IDs bắt đầu bằng `LAB-` và không trùng.
- Không có email, IP thật, tài khoản ngân hàng hoặc token trong fixture.
- Chính sách kiểm thử có case **allow + deny + boundary**, không chỉ một thành công.
- Fixture schema có phiên bản; thay đổi tập test phải qua review.
- Khi dùng random generator, phải ghi seed và version để tái lập; **không** dùng pseudo-random generator để tạo security tokens cần bí mật thực.
- Lưu checksum của fixture và mapping tới test outcomes trong evidence manifest.
- Synthetic cases phải phù hợp validation logic; dữ liệu sai schema chỉ kiểm thử parser, không chứng minh RBAC/NetworkPolicy.

### 18.1. Tên miền, địa chỉ và endpoint dùng để viết tài liệu

Để tránh vô tình liên lạc với một hệ thống thật:

- Dùng `example.invalid` hoặc tên dưới `.test`/`.invalid` khi chỉ **hiển thị** dữ liệu tài liệu, không cần DNS resolve.
- Dùng địa chỉ dành riêng cho ví dụ theo RFC 5737 như `192.0.2.10`, `198.51.100.10`, `203.0.113.10`; **không** làm target scan thực.
- Khi cần test network, tạo **server riêng trong lab**, lấy Pod IP đã được Kubernetes cấp và dùng endpoint nội bộ này làm nguồn/đích.
- Không coi `example.com` hoặc một host public có phản hồi HTTP là “endpoint lab”.
- Dùng filenames `marker.txt`, `cases.csv`, `lab-fixture.json` và log marker `LAB_DATA_READY` rõ ràng.

## 19. Fake credentials khác sandbox credentials

**Fake credential** là chuỗi **không thể xác thực ở bất kỳ issuer nào**, ví dụ:

```text
LAB_NOT_A_REAL_TOKEN
LAB_NOT_A_REAL_PRIVATE_KEY
LAB_AUTH_DENIED_EXPECTED
```

Đừng dùng chuỗi giống AWS key, GitHub PAT, Kubernetes bearer token hoặc PEM private key có thể kích DLP và bị nhầm thật. Không tạo “giả” bằng cách copy token thực rồi thay ký tự cuối.

**Sandbox credential** dùng khi bài phải test auth thực: được cấp bởi issuer **chỉ lab**, short-lived, scope tối thiểu, không truy cập production, được lưu trong vault/Secret backend lab và rotate/revoke sau test. Khi ghi bằng chứng, chỉ lưu issuer, scope, token ID/fingerprint đã được phê duyệt, thời gian cấp/thu hồi và kết quả truy cập; **không lưu value**.

### 19.1. Secret kiểm thử không cần đặt vào manifest

Để kiểm tra việc Pod không tự mount Kubernetes API token, đặt `automountServiceAccountToken: false` rồi review PodSpec/runtime mount behavior. Không cần tạo Secret object mang giá trị thật. Để kiểm tra Secret policy, một fixture có thể dùng name giả qua **server dry-run** mà không cung cấp dữ liệu bí mật. Phân biệt deny do admission/RBAC với lỗi resource không tồn tại.

## 20. Chu trình dữ liệu thử nghiệm: tạo, dùng, chứng minh, hủy

```mermaid
flowchart LR
  A["Thiết kế schema + risk review"] --> B["Generate fixture từ seed tĩnh"]
  B --> C["Validate no PII/credentials"]
  C --> D["Gắn version/checksum/owner/TTL"]
  D --> E["Chạy lab trong scope được phê duyệt"]
  E --> F["Thu evidence đã phân loại/redacted"]
  F --> G["Dọn Pod/volumes/buckets/identity"]
  G --> H["Xác nhận không còn tài nguyên hoặc secret copies"]
```

- **Creation:** tự sinh dữ liệu; không dùng production export làm nguồn mặc định.
- **Use:** chỉ trong namespaces/VM/cluster lab; hạn chế truy cập qua RBAC và network.
- **Logging:** đưa ra stdout marker và test result, không in credentials hoặc nội dung raw có thể nhạy cảm.
- **Evidence:** lưu test case ID, behavior, policy ID, Pod UID/container ID, tool version, timestamps UTC, hash.
- **Retention:** giữ artifact đủ để kiểm chứng theo policy; không lưu vô hạn không owner.
- **Deletion:** xóa ở nguồn, cache, PVC, buckets, CI artifacts, backups theo vòng đời đã duyệt; xác nhận log/metadata không còn phát tán sai phạm vi.
- **Reproducibility:** có seed/schema/hash để tạo lại fixture khi cần mà không tái dùng dữ liệu cá nhân.

**Xóa** Kubernetes namespace không tự hủy ngay mọi bytes trong remote log store hoặc registry; đồng thời không nên xóa evidence forensic khi có retention/legal hold. Dùng **tách biệt** data fixture và evidence.

## 21. Preflight chung trước các lab Docker/Kubernetes

**Mục tiêu:** xác nhận context trước khi một lệnh có thể tạo Pod, network hoặc container trên host không mong muốn.

### 21.1. Docker host

```bash
docker context show
docker version
docker info --format '{{.OSType}} {{.ServerVersion}}'
```

Chỉ tiếp tục khi Docker engine là Linux và trỏ đúng **host/VM lab**. Nếu context gắn với remote/production engine, **dừng và ghi NOT_RUN**, không tự đổi context rồi tiếp tục nếu chưa có approval.

### 21.2. Kubernetes cluster

```bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl get nodes -L kubernetes.io/os
```

Chỉ tiếp tục khi đây là **dedicated Kubernetes test cluster** đã được cấp quyền, có Linux worker cho Linux BusyBox image, Pod Security Admission và CNI được operator xác nhận. Nếu không có quyền tạo namespace, đề nghị owner cấp namespace lab riêng; không thay quyền cluster-admin.

### 21.3. Kiểm tra khả năng ghi bằng chứng

Chuẩn bị đường dẫn **trên máy học viên**, không tự ghi sang host/cluster production:

```bash
umask 077
CASE_DIR="$HOME/sv001-evidence"
mkdir -p "$CASE_DIR"
chmod 700 "$CASE_DIR"
date -u '+%Y-%m-%dT%H:%M:%SZ'
```

Nếu `CASE_DIR` đã chứa evidence một phiên cũ, chọn tên mới, không overwrite. Dữ liệu raw trong incident thật cần kho mã hóa/chính sách truy cập, không tự tin một thư mục chmod 700 là đủ nếu workstation/shared volume thiếu bảo vệ.


## 22. Lab A — Docker offline: cô lập một container và tạo fixture giả

**Mục tiêu:** container Linux chạy dưới UID 10001, không có network namespace route ra ngoài, có filesystem gốc read-only và chỉ ghi dữ liệu vào tmpfs. Không cần một service hay endpoint Internet.

### 22.1. Tạo container lab tồn tại tạm để inspect

Chỉ sau Docker preflight PASS và xác minh tên `sv001-offline` chưa thuộc về workload khác:

```bash
docker run -d \
  --name sv001-offline \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only \
  --pids-limit 32 \
  --memory 128m \
  --cpus 0.5 \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m,mode=1777 \
  busybox:1.36.1 \
  sh -ec '
    printf "case_id,user_role,expected_result\nLAB-001,reader,allow\nLAB-002,anonymous,deny\nLAB-003,none,deny\n" > /tmp/cases.csv
    echo "LAB_DATA_READY"
    exec sleep 900
  '
```

**Điều kiện:** image BusyBox phải đã có trong Docker daemon hoặc được pull từ registry/mirror được phê duyệt. `--network none` hạn chế **network runtime container**; thao tác Docker daemon pull image là một hành vi **ngoài container** và có thể cần quyền mạng riêng.

Kỳ vọng container chạy một thời gian ngắn và không mở host ports, không có mounts từ host. `sleep 900` giữ container đủ lâu để kiểm tra; không có daemon/background agent chạy sau khi cleanup.

### 22.2. Kiểm tra actual Docker configuration

```bash
docker ps --no-trunc --filter name=sv001-offline

docker inspect --format '{{.Config.User}} {{.HostConfig.NetworkMode}} {{.HostConfig.ReadonlyRootfs}} {{.HostConfig.PidsLimit}}' \
  sv001-offline

docker inspect --format '{{json .HostConfig.CapDrop}}' sv001-offline

docker logs --timestamps sv001-offline
```

**Kỳ vọng:** user `10001:10001`, NetworkMode `none`, ReadonlyRootfs `true`, PidsLimit 32, `CapDrop` gồm `ALL` và log marker `LAB_DATA_READY`. Inspector phải nhìn runtime state thực, không chỉ dựa vào command text đã viết trong tài liệu.

**Điểm bảo mật:** `docker inspect` trên production có thể chứa `Env`/Mounts nhạy cảm; ở lab này không có credential thật, nhưng vẫn không đưa raw inspect lên kênh công khai.

### 22.3. Kiểm tra đúng dữ liệu synthetic và identity

```bash
docker exec --user 10001:10001 sv001-offline sh -ec '
  id
  test "$(id -u)" -eq 10001
  test -f /tmp/cases.csv
  test "$(wc -l < /tmp/cases.csv)" -eq 4
  cat /tmp/cases.csv
  sha256sum /tmp/cases.csv
'
```

**Kỳ vọng:** UID 10001, bốn dòng (một header và ba test cases), SHA-256 của fixture. Dữ liệu không chứa khách hàng thật; các trường expected_result chỉ là oracle trong CSV, **chưa chứng minh** ứng dụng nào áp đúng authorization.

### 22.4. Điều Docker lab này chưa chứng minh

- Không chứng minh Docker daemon/host kernel không có lỗ hổng.
- Không chứng minh user của daemon thiếu đặc quyền host.
- Không chứng minh cloud account không có đường egress ngoài container.
- Không chứng minh rootfs read-only **chỉ bằng** lệnh tạo file thất bại: user non-root có thể bị chặn bởi DAC dù mount writable.
- Không chứng minh Kubernetes Pod Security Admission hay NetworkPolicy; hai thứ đó là những lớp khác.

## 23. Lab B — Docker: kiểm chứng âm và thu bằng chứng trước cleanup

### 23.1. Negative: không tạo file tùy ý trong filesystem root

Test benign trong container lab:

```bash
docker exec --user 10001:10001 sv001-offline sh -ec '
  if touch /etc/sv001-unwanted-file 2>/dev/null; then
    echo "UNEXPECTED_WRITE_ALLOWED"
    exit 1
  fi
  echo "EXPECTED_WRITE_DENIED"
'
```

**Kỳ vọng:** `EXPECTED_WRITE_DENIED`. Tuy nhiên từ riêng thất bại này **chưa biết** là read-only mount hay file permission của UID; hãy kết hợp output Docker inspect `ReadonlyRootfs=true` và khả năng ghi hợp lệ vào tmpfs.

### 23.2. Positive: writable tmpfs được cấp là đủ

```bash
docker exec --user 10001:10001 sv001-offline sh -ec '
  printf "LAB_TEMPORARY_OK\n" > /tmp/write-test.txt
  test -s /tmp/write-test.txt
  sha256sum /tmp/write-test.txt
  echo "ALLOWED_TMPFS_WRITE"
'
```

Kỳ vọng `ALLOWED_TMPFS_WRITE`. Nếu bị Permission denied, kiểm tra `--tmpfs` mode, UID/GID và runtime driver, không nâng root hoặc mount host directory.

### 23.3. Network: tách cấu hình và phép thử thực

`docker inspect` cho thấy network mode `none`, nhưng trong lab này **không gửi request tới Internet**. Đó là validation **configuration**; không được báo đã chạy một test egress HTTP thực. Bài kiểm thử NetworkPolicy có chứng cứ dataplane riêng ở mục 29, chỉ dùng server nội bộ.

### 23.4. Thu evidence và hash

```bash
docker inspect sv001-offline > "$CASE_DIR/docker-inspect.raw.json"
docker logs --timestamps sv001-offline > "$CASE_DIR/docker-logs.txt" 2>&1
docker top sv001-offline > "$CASE_DIR/docker-processes.txt"

docker exec --user 10001:10001 sv001-offline \
  cat /tmp/cases.csv > "$CASE_DIR/cases.csv"

date -u '+%Y-%m-%dT%H:%M:%SZ' > "$CASE_DIR/docker-collected-utc.txt"

(
  cd "$CASE_DIR" || exit 1
  find . -type f ! -name SHA256SUMS \
    -exec sha256sum {} \; | LC_ALL=C sort > SHA256SUMS
  sha256sum --check SHA256SUMS
)
```

**Kỳ vọng:** evidence hiện hữu, checksum kiểm tra trả `OK` cho từng file. Các lệnh `docker exec` tạo process mới, nên trong IR production phải ghi investigator action; bài này chỉ dùng đối tượng hoàn toàn giả trong lab.

### 23.5. Cleanup đúng container, không prune host

Sau readback evidence, xác nhận full container ID và ownership:

```bash
docker ps -a --no-trunc --filter name=sv001-offline

docker stop sv001-offline
docker rm sv001-offline
```

**Không dùng `docker rm -f`, `docker system prune` hoặc xóa Docker volumes khác trên host.** Bản copy trong `CASE_DIR` được giữ theo quy trình lab và việc Docker container đã xóa không đồng nghĩa logs/external evidence cũng bị xóa.

## 24. Lab C — Namespace Kubernetes được kiểm soát

**Điều kiện:** cluster riêng được phê duyệt, Linux worker, Pod Security Admission và CNI theo inventory. Nếu không có cluster riêng, không chạy các bước tạo resource; người học có thể vẫn review YAML và ghi NOT_RUN cho runtime tests.

### 24.1. Tạo namespace do mình sở hữu

```bash
kubectl config current-context
kubectl auth can-i create namespaces

kubectl create namespace sv001-lab

kubectl label namespace sv001-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl label namespace sv001-lab \
  training.example.invalid/owner=devsecops-lab
```

**Lưu ý label minh họa:** nhãn `training.example.invalid/owner` ở đây chỉ là định danh không dùng để cấp quyền; nếu cluster admission có convention nhãn riêng, theo quy ước operator. Đừng dựa vào nhãn client tự đặt như chứng minh ownership. Nếu `sv001-lab` đã tồn tại hoặc thuộc người khác, **không thay labels**; chọn một namespace khác và đổi đồng bộ tất cả manifest.

Trong production nên **pin** phiên bản PSS đã kiểm thử; `latest` chỉ minh họa lab để học hành vi phiên bản control-plane hiện có.

### 24.2. Xác minh label PSS và namespace sạch

```bash
kubectl get namespace sv001-lab --show-labels

kubectl -n sv001-lab get pods,deployments,services,networkpolicies

kubectl auth can-i create pods -n sv001-lab
kubectl auth can-i create networkpolicies.networking.k8s.io -n sv001-lab
```

Nếu namespace đã chứa dữ liệu/người dùng khác, dừng và chuyển sang test namespace mới. Không tạo RoleBinding cluster-admin để vượt permissions.

### 24.3. PSS là admission profile, không phải tất cả security controls

Restricted giới hạn privileged/host namespaces/capabilities/seccomp/running as root theo rules và OS semantics hỗ trợ. Nó **không** tự ngăn Pod giao tiếp với production service qua mạng, không mã hóa node disk, không xác minh signature trừ khi có admission bổ sung, và không tự tạo quotas. Vì vậy lab cần quota/identity/network nhiều lớp.

## 25. Lab D — ResourceQuota và workload resource limits

Lab phải không làm cạn node/cluster. Ví dụ file `sv001-quota.yaml`:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: sv001-budget
  namespace: sv001-lab
spec:
  hard:
    pods: "6"
    requests.cpu: "1"
    requests.memory: 512Mi
    limits.cpu: "2"
    limits.memory: 1Gi
```

Thử rồi apply **chỉ namespace mới do mình sở hữu**:

```bash
kubectl apply --dry-run=server -f sv001-quota.yaml
kubectl apply -f sv001-quota.yaml

kubectl -n sv001-lab describe resourcequota sv001-budget
```

**Kỳ vọng:** hard limits có hiệu lực khi tạo Pods/resource requests và theo quota controller. **Không khởi chạy workload tiêu thụ CPU/memory để tạo stress**; chỉ xác minh quota object, usage và các Pod có resources nhỏ phù hợp.

### 25.1. ResourceQuota khác LimitRange

- ResourceQuota kiểm soát tổng tài nguyên **trong namespace** theo loại/quy tắc.
- LimitRange có thể đặt default hoặc min/max cho từng container/Pod/PVC.
- CPU/memory limits trong Pod giúp runtime/CRI enforce nhưng có semantics khác nhau theo OS, QoS và workload.
- `emptyDir.sizeLimit` giới hạn dự kiến cho local ephemeral volume theo filesystem/backend; không phải bảo đảm toàn node không gặp disk pressure.
- Node disk, registry image cache, cloud LB/PV cost và Event/log storage cần budget/TTL **ngoài** ResourceQuota.
- Quotas không cô lập kernel hay chặn network.

### 25.2. Kiểm thử quota sai cách cần tránh

Một Pod không được tạo có thể do PSA, RBAC, image policy hoặc ResourceQuota; đọc error response để xác định đúng reason. Không tạo hàng trăm Pods hoặc chạy memory stress để “chứng minh” quota đang hoạt động. Có thể viết unit/manifest fixture vượt quota trong môi trường test chuyên biệt, nhưng chính bài này không yêu cầu.

## 26. Lab E — Pod synthetic dataset đạt PSS Restricted

Lưu `sv001-data-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sv001-data
  namespace: sv001-lab
  labels:
    app: sv001-data
    purpose: synthetic-only
spec:
  os:
    name: linux
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: data
      image: busybox:1.36.1
      command: ["/bin/sh", "-ec"]
      args:
        - |
          printf 'case_id,user_role,expected_result\nLAB-001,reader,allow\nLAB-002,anonymous,deny\nLAB-003,none,deny\n' > /work/cases.csv
          echo 'LAB_DATA_READY'
          exec sleep 900
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 250m
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 8Mi
```

**Giải thích chi tiết:**

- UID/GID 10001, `runAsNonRoot` và `fsGroup` cho phép ghi file marker vào `emptyDir` theo hỗ trợ kubelet; root filesystem read-only.
- `allowPrivilegeEscalation: false`, drop ALL và seccomp RuntimeDefault hỗ trợ Restricted trên Linux.
- Không mount ServiceAccount token, Secret, hostPath, runtime socket hay network host.
- Pod `spec.os.name: linux` và nodeSelector Linux tránh schedule nhầm vào Windows nodes.
- Chỉ tạo dataset với nhãn `LAB-`, không chứa người/khóa thật.
- Image tag là **mẫu học**; lab production-grade phải thay bằng digest verified/signature/provenance.
- Không có Service/Ingress/NodePort, không cần egress ngoài container.
- Pod có vòng đời `sleep 900`; workload sẽ thoát sau khoảng thời gian này, không đảm bảo tồn tại mãi cho điều tra.

### 26.1. Admission test trước khi chạy

```bash
kubectl apply --dry-run=server -f sv001-data-pod.yaml
kubectl apply -f sv001-data-pod.yaml

kubectl -n sv001-lab wait \
  --for=condition=Ready pod/sv001-data --timeout=120s

kubectl -n sv001-lab get pod sv001-data -o wide
```

**Kỳ vọng:** server-side dry-run chấp nhận, Pod Running/Ready khi node/image/quota hợp lệ. Nếu PodSpec đúng mà runtime không Ready vì image pull, fsGroup hoặc node capacity, đây **không** là PSA failure; xem Events và status.

### 26.2. Đọc đúng synthetic fixture và log

```bash
kubectl -n sv001-lab get pod sv001-data \
  -o jsonpath='{.metadata.uid}{"\n"}{.status.containerStatuses[0].containerID}{"\n"}{.status.containerStatuses[0].imageID}{"\n"}'

kubectl -n sv001-lab logs pod/sv001-data -c data --timestamps=true

kubectl -n sv001-lab exec pod/sv001-data -c data -- sh -ec '
  test "$(id -u)" -eq 10001
  test "$(wc -l < /work/cases.csv)" -eq 4
  sha256sum /work/cases.csv
  cat /work/cases.csv
'
```

**Kỳ vọng:** log `LAB_DATA_READY`, bốn dòng có `LAB-`; container đang chạy dưới UID non-root. Quyền `pods/exec` có thể bị RBAC giới hạn; nếu không được phép, ghi NOT_RUN cho runtime readback, không tự xin quyền admin. `kubectl exec` trong một Pod lab là hành động chủ ý tạo process mới; không dùng trên Pod production nghi compromise.

## 27. Lab F — Kiểm thử âm PSS bằng server dry-run duy nhất

Tạo file `sv001-bad-privileged.yaml`, **không triển khai thật**:

```yaml
# NEGATIVE FIXTURE: CHỈ server-side dry-run.
apiVersion: v1
kind: Pod
metadata:
  name: sv001-bad-privileged
  namespace: sv001-lab
spec:
  os:
    name: linux
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: violation
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "echo DRY_RUN_ONLY"]
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 250m
          memory: 64Mi
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

**CHỈ chạy:**

```bash
kubectl apply --dry-run=server -f sv001-bad-privileged.yaml
```

**Kỳ vọng:** Pod Security Admission `enforce=restricted` từ chối do `privileged: true`. Các trường còn lại được chọn gần với baseline hợp lệ để isolate một violation.

| Kết quả thực | Đánh giá |
| --- | --- |
| Deny bởi PSA Restricted, message nêu privileged | **PASS** cho negative PSA test |
| API nhận (dry-run ACCEPT) | **FAIL** nếu đúng PSS enforced và webhook/cluster baseline xác nhận |
| Forbidden bởi RBAC `create pods` | **INCONCLUSIVE**: không kiểm tra được PSA |
| Lỗi YAML/schema, quota hoặc webhook timeout | **INCONCLUSIVE**: sai oracle |
| Lệnh không được chạy vì thiếu cluster | **NOT_RUN** |
| Deny bởi custom webhook khác, không rõ PSA | Chưa PASS PSA; cần phân loại nguồn |

**Tuyệt đối không chạy `kubectl apply -f sv001-bad-privileged.yaml`**. Negative fixtures phải không tạo resource quyền cao thật, ngay cả khi PSA bị tắt hoặc cấu hình sai.

### 27.1. Ca biên và trường hợp hợp lệ cần có

- Positive: `sv001-data` với seccomp, non-root, drop ALL, APE=false và no host mounts.
- Negative: `privileged: true` dưới Restricted.
- Boundary: missing `seccompProfile`, missing drop ALL, `runAsNonRoot=false` — **chỉ tạo fixtures/dry-run trong lab** nếu muốn mở rộng.
- Failure: RBAC deny trước admission, webhook timeout, image pull fail, Pending do không có Linux node.
- Exception: nếu namespace được gắn mức khác hoặc cluster có exemption, phải rà đúng policy và không báo giả rằng Restricted đang enforce.


## 28. Lab G — Tạo hai HTTP fixture và một client hoàn toàn trong lab

**Mục tiêu:** kiểm tra network boundary bằng các server nội bộ có response khác nhau, không mở host port/public service và không gửi lưu lượng ra Internet.

**Điều kiện:** cả ba Pod thuộc `sv001-lab` trong cluster riêng có CNI hỗ trợ NetworkPolicy. Kubernetes Pod IP là địa chỉ động, chỉ lấy từ API trong đúng namespace. Image `busybox:1.36.1` cần có applet `httpd`/`wget`; nếu build/variant của BusyBox không hỗ trợ, ghi NOT_RUN hoặc dùng image **đã được operator phê duyệt** có chức năng tương đương, không cài package bằng root trên Pod đang chạy.

### 28.1. Manifest toàn bộ fixture trong một tệp

Lưu `sv001-network-pods.yaml` trên máy học viên:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sv001-allow
  namespace: sv001-lab
  labels:
    lab: sv001-net
    role: allowed
spec:
  os:
    name: linux
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: web
      image: busybox:1.36.1
      command: ["/bin/sh", "-ec"]
      args:
        - |
          mkdir -p /work/html
          printf 'SV001_ALLOWED_FIXTURE\n' > /work/html/marker.txt
          exec httpd -f -p 8080 -h /work/html
      ports:
        - containerPort: 8080
          protocol: TCP
      readinessProbe:
        tcpSocket:
          port: 8080
        periodSeconds: 3
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 250m
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 8Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: sv001-deny
  namespace: sv001-lab
  labels:
    lab: sv001-net
    role: blocked
spec:
  os:
    name: linux
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: web
      image: busybox:1.36.1
      command: ["/bin/sh", "-ec"]
      args:
        - |
          mkdir -p /work/html
          printf 'SV001_DENIED_FIXTURE\n' > /work/html/marker.txt
          exec httpd -f -p 8080 -h /work/html
      ports:
        - containerPort: 8080
          protocol: TCP
      readinessProbe:
        tcpSocket:
          port: 8080
        periodSeconds: 3
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 250m
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 8Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: sv001-client
  namespace: sv001-lab
  labels:
    lab: sv001-net
    role: client
spec:
  os:
    name: linux
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36.1
      command: ["/bin/sh", "-ec"]
      args:
        - |
          echo 'SV001_CLIENT_READY'
          exec sleep 900
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 250m
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Ràng buộc:** cả ba Pods dùng `automountServiceAccountToken: false`, không có Service/Ingress/LoadBalancer/hostPort/hostNetwork. Server chỉ trả file marker text; client không có file/credential thật. `httpd` mặc định cần bind mạng trong Pod, nhưng mọi Pod IP đều thuộc network lab; **firewall/VPC ngoài cluster** vẫn phải ngăn route tới production/internet.

### 28.2. Chỉ tạo sau khi xem namespace và budget

```bash
kubectl config current-context

kubectl -n sv001-lab get pods -o wide
kubectl -n sv001-lab describe resourcequota sv001-budget

kubectl apply --dry-run=server -f sv001-network-pods.yaml
kubectl apply -f sv001-network-pods.yaml

kubectl -n sv001-lab wait \
  --for=condition=Ready pod \
  -l lab=sv001-net --timeout=120s

kubectl -n sv001-lab get pods -l lab=sv001-net -o wide
```

**Kỳ vọng:** ba Pods Ready; kết hợp Pod `sv001-data` là 4 Pods dưới quota 6. Nếu image pull, quota, PSA, CNI hoặc `httpd` lỗi, ghi đúng nguyên nhân và dừng phần network test; không mở quyền/Internet để “chữa” bài lab.

### 28.3. Chứng minh hai server thật sự đang phục vụ

Trước NetworkPolicy, kiểm tra **tại từng server**:

```bash
kubectl -n sv001-lab exec pod/sv001-allow -c web -- \
  wget -T 3 -q -O - http://127.0.0.1:8080/marker.txt

kubectl -n sv001-lab exec pod/sv001-deny -c web -- \
  wget -T 3 -q -O - http://127.0.0.1:8080/marker.txt
```

**Kỳ vọng:** server đầu trả `SV001_ALLOWED_FIXTURE`; server thứ hai trả `SV001_DENIED_FIXTURE`. Thành công loopback là **bằng chứng process HTTP server sống**, chưa là bằng chứng traffic cross-Pod được phép/chặn.

## 29. Lab H — NetworkPolicy egress: positive, negative và đối chứng

### 29.1. Policy chỉ cho client tới allowed fixture

Tạo `sv001-egress-policy.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: sv001-client-egress
  namespace: sv001-lab
spec:
  podSelector:
    matchLabels:
      role: client
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              role: allowed
      ports:
        - protocol: TCP
          port: 8080
```

Lưu ý: NetworkPolicy `podSelector` trong `to` chỉ chọn Pods **cùng namespace** khi không kèm namespaceSelector. Vì đây là **egress allowlist**, mọi egress khác từ Pod role=client không được chính policy này cho phép. Tuy nhiên policies có tính cộng gộp; policy egress khác có thể bổ sung quyền. Không tự coi đây là firewall toàn cluster hoặc thay cloud boundary.

### 29.2. Kiểm chứng backend và giữ network object evidence

```bash
kubectl apply --dry-run=server -f sv001-egress-policy.yaml
kubectl apply -f sv001-egress-policy.yaml

kubectl -n sv001-lab describe networkpolicy sv001-client-egress
kubectl -n sv001-lab get networkpolicies -o yaml
```

Nếu cluster không có CNI NetworkPolicy support hoặc tồn tại namespace/cluster policy khác cho phép egress rộng, không kết luận security pass. Platform operator phải xác nhận CNI dataplane/flow logs, network policies có thể cộng gộp theo lựa chọn Pod.

### 29.3. Lấy **Pod IP thật** thay vì tên miền ngoài

```bash
ALLOW_IP="$(kubectl -n sv001-lab get pod sv001-allow \
  -o jsonpath='{.status.podIP}')"

DENY_IP="$(kubectl -n sv001-lab get pod sv001-deny \
  -o jsonpath='{.status.podIP}')"

printf 'Fixture Pod IPs: allowed=%s denied=%s\n' \
  "$ALLOW_IP" "$DENY_IP"
```

Chỉ dùng IP nếu Pod có trạng thái Running/Ready, namespace và owner đã kiểm chứng. Không ghi literal public IP vào script; Pod IP có thể thay nếu Pod recreate.

### 29.4. Positive control: target bị deny **vẫn reachable từ nơi khác**

Từ Pod `sv001-allow` không bị policy role=client chọn, thử gọi server `sv001-deny`:

```bash
kubectl -n sv001-lab exec pod/sv001-allow -c web -- \
  wget -T 3 -q -O - "http://$DENY_IP:8080/marker.txt"
```

**Kỳ vọng:** trả `SV001_DENIED_FIXTURE`. Nếu thất bại, phải điều tra server, Pod IP, CNI hoặc baseline policies, không đếm network negative test của client là PASS.

### 29.5. Positive: client tới allowed Pod

```bash
kubectl -n sv001-lab exec pod/sv001-client -c client -- \
  wget -T 3 -q -O - "http://$ALLOW_IP:8080/marker.txt"
```

**Kỳ vọng:** trả `SV001_ALLOWED_FIXTURE`. Cùng port TCP 8080, cùng namespace; không có DNS hoặc external egress. Nếu request fail, NetworkPolicy có thể bị config sai, CNI không hợp lệ hoặc app chưa sẵn sàng — phải xử lý trước khi diễn giải deny test.

### 29.6. Negative: client tới blocked Pod

```bash
kubectl -n sv001-lab exec pod/sv001-client -c client -- \
  wget -T 3 -q -O - "http://$DENY_IP:8080/marker.txt"
```

**Kỳ vọng:** không kết nối/thời gian chờ do NetworkPolicy egress **nếu** các positive controls ở trên PASS và CNI đã chứng minh deny ở dataplane. Lệnh có thể trả nonzero — **chưa đủ** để kết luận policy PASS nếu chưa đối chiếu reason, flow telemetry và các policies khác.

### 29.7. Oracle đầy đủ cho NetworkPolicy

| Check | Expected | Nếu sai |
| --- | --- | --- |
| Both server self HTTP | ALLOW (localhost, marker đúng) | Fixture issue, dừng test |
| Allowed fixture → denied fixture | ALLOW, marker đúng | Không chứng minh target reachable từ Pod khác |
| Client → allowed fixture | ALLOW, marker đúng | Policy/CNI/network setup sai |
| Client → denied fixture | DENY ở dataplane | Cần flow logs, không chỉ exit nonzero |
| CNI support và policy inventory | Enforce đúng, không policy additive khác mở egress | INCONCLUSIVE nếu chưa xác minh |
| Không có public endpoint | Không Service/Ingress/hostPort/NodePort | Dừng nếu có exposure ngoài phạm vi |
| Original Pod UID/imageID | Gắn đúng với các events và thời điểm | Không quy nhầm Pod mới/restart |

**Cảnh báo:** việc CNI thực thi NetworkPolicy có thể khác với Windows, gVisor/Kata, service mesh hoặc cloud plugin; không suy kết quả Linux Pod này áp cho tất cả OS/runtime. Đồng thời policy minh họa **chỉ** giới hạn client, không giới hạn two server Pods; nên cloud/VPC firewall lab phải chặn egress production/internet ở lớp ngoài.

## 30. Lab I — RBAC và identity: review không cần tạo credential

Để kiểm tra một sandbox Pod không cần Kubernetes API, đã đặt `automountServiceAccountToken: false` trong các manifest. Xác minh **configuration**:

```bash
kubectl -n sv001-lab get pod sv001-client \
  -o jsonpath='{.spec.automountServiceAccountToken}{"\n"}{.spec.serviceAccountName}{"\n"}'

kubectl -n sv001-lab get pod sv001-data \
  -o jsonpath='{.spec.automountServiceAccountToken}{"\n"}'

kubectl auth can-i get secrets -n sv001-lab
kubectl auth can-i create pods/exec -n sv001-lab
```

**Lưu ý:** hai lệnh `can-i` cuối kiểm tra **người gọi hiện tại**, không phải Pod service identity. Nếu người học được cấp quyền secrets/exec, đó là rủi ro của human RBAC cần review, **không làm Pod tự có token** khi automount=false.

### 30.1. Negative access test phải gắn identity được kiểm soát

Muốn kiểm tra ServiceAccount không được đọc Secret, operator có thể dùng SubjectAccessReview hoặc `kubectl auth can-i --as=system:serviceaccount:sv001-lab:default get secrets -n sv001-lab` **chỉ nếu đã có quyền impersonate được phê duyệt**. Không tạo ClusterRoleBinding/impersonation grant mới để làm một lab âm. Một kết quả “no” phải được đối chiếu RoleBindings, ClusterRoleBindings và permissions từ toàn cluster; không coi “namespace không tạo RoleBinding” là đủ nếu policy khác đã cấp wildcard.

### 30.2. Phân biệt kiểm chứng không mount token và không thể lấy token

Review PodSpec `automountServiceAccountToken:false` kiểm tra một **thiết lập tự động mount**, không chứng minh mã độc trong Pod không thể dùng identity khác, Secret đã mount ở vị trí khác, cloud metadata endpoint hoặc credential trong biến môi trường. Do đó phải có cloud IAM boundary, node restrictions, network controls và audit phù hợp.


## 31. Lab J — Hồ sơ bằng chứng kiểm chứng bảo mật

**Mục tiêu:** chứng minh đã kiểm tra đúng cluster, đúng fixture, đúng Pod instance và đúng policy, không chỉ lưu một screenshot “lệnh thất bại”.

### 31.1. Tạo kho evidence lab thứ hai, không ghi đè Docker evidence

```bash
umask 077
KCASE="$HOME/sv001-k8s-evidence"
mkdir -p "$KCASE"
chmod 700 "$KCASE"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$KCASE/collection-start-utc.txt"

kubectl config current-context \
  > "$KCASE/kube-context.txt"
```

Nếu thư mục đã có dữ liệu của lần test trước, chọn đường dẫn mới. Không copy admin kubeconfig hoặc token vào evidence. Với hệ thống có PII, raw logs và PodSpecs phải nằm trong encrypted/restricted store thay vì chỉ dựa vào permissions của máy học viên.

### 31.2. Lưu manifest actual state, Pod identities và logs

```bash
kubectl -n sv001-lab get pods -o json \
  > "$KCASE/pods.raw.json"

kubectl -n sv001-lab get networkpolicies -o json \
  > "$KCASE/networkpolicies.raw.json"

kubectl -n sv001-lab get resourcequota -o json \
  > "$KCASE/quotas.raw.json"

kubectl -n sv001-lab get events -o json \
  > "$KCASE/events.raw.json"

kubectl -n sv001-lab get pod sv001-data \
  -o jsonpath='{.metadata.uid}{"\n"}{.status.containerStatuses[0].containerID}{"\n"}{.status.containerStatuses[0].imageID}{"\n"}' \
  > "$KCASE/data-pod-identity.txt"

kubectl -n sv001-lab logs pod/sv001-data -c data --timestamps=true \
  > "$KCASE/data-pod-logs.txt"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$KCASE/collection-end-utc.txt"
```

Ghi riêng kết quả và stdout/stderr của **từng** test positive/negative; không dùng một log chung thiếu thời điểm. Ghi CNI/cluster version và telemetry/flow log references do platform operator cung cấp. Kubernetes Events có TTL/aggregation và không chứng minh mọi syscall; PodSpec không tự chứng minh policy đã enforce ở dataplane.

### 31.3. Lập test result manifest

Ví dụ **schema báo cáo** (không phải Kubernetes API object):

```json
{
  "lab_id": "sv001-isolation-validation",
  "environment_class": "DEDICATED_SANDBOX",
  "data_class": "SYNTHETIC_NON_PRODUCTION",
  "expected_cluster": "REPLACE_WITH_LAB_CONTEXT",
  "image_policy": "VERIFY_ACTUAL_IMAGE_DIGEST",
  "test": {
    "id": "NET-N-01",
    "stimulus": "client_to_blocked_fixture_tcp_8080",
    "expected": "DENY_BY_NETWORK_POLICY",
    "actual": "REPLACE_WITH_OBSERVED_RESULT",
    "status": "NOT_RUN",
    "evidence": [
      "client-pod-uid",
      "networkpolicy-object-id",
      "CNI_FLOW_LOG_REFERENCE"
    ],
    "reason": "REPLACE_WITH_REAL_REASON"
  },
  "collector": "AUTHORIZED_LAB_OPERATOR",
  "timestamp_utc": "REPLACE_WITH_REAL_UTC"
}
```

Không điền giả `status: PASS` khi chưa có CNI evidence. Mẫu không chứa Secret, IP thật hay user identifiers; nó mô tả artifact cần tạo trong lab thực.

### 31.4. Hash sau khi hoàn tất acquisition

```bash
(
  cd "$KCASE" || exit 1
  find . -type f ! -name SHA256SUMS \
    -exec sha256sum {} \; | LC_ALL=C sort > SHA256SUMS
  sha256sum --check SHA256SUMS
)
```

**Kỳ vọng:** mọi item trả `OK`. Khi có thêm evidence, tạo một **revision manifest** mới hoặc package khác để giữ bản hash gốc immutable, không lặng lẽ sửa một file raw đã được niêm phong.

## 32. Ma trận test đầy đủ: positive, negative, boundary, failure, cleanup

| Test ID | Mục tiêu | Stimulus | Expected oracle | Nếu chưa đủ chứng cứ |
| --- | --- | --- | --- | --- |
| ENV-P-01 | Đúng môi trường | Docker/K8s context inventory | Dedicated lab/cluster ID đã duyệt | NOT_RUN |
| DATA-P-01 | Chỉ synthetic | Đọc marker CSV | LAB IDs, schema/hash đúng | FAIL nếu có dữ liệu thật |
| DATA-N-01 | Không có Secret thật | Data classification review | Không token/PII/production exports | BLOCKED và dừng khi phát hiện leak |
| DOCKER-P-01 | Non-root và caps | Docker inspect + `id` | UID 10001, CapDrop ALL | INCONCLUSIVE nếu chỉ inspect template |
| DOCKER-P-02 | Rootfs read-only | Inspect + write tmpfs positive | RO root + writable tmpfs | Không kết luận từ DAC deny đơn lẻ |
| DOCKER-N-01 | Không ghi /etc | Try create benign file | Deny kèm evidence RO config | INCONCLUSIVE nếu lỗi khác |
| DOCKER-N-02 | Network mode none | Docker inspect/network design | NetworkMode none, không external traffic | Không gắn nhãn flow-level PASS nếu chưa test |
| K8S-P-01 | Restricted good Pod | Server dry-run/Pod create | ALLOW và Running/Ready | Pending là runtime, không PSA |
| K8S-N-01 | Privileged bị cấm | Server dry-run only | DENY **đúng PSA** | RBAC/schema deny là INCONCLUSIVE |
| K8S-P-02 | Namespace quota | Create 4 nhỏ Pods, describe quota | Within hard limits | Quota object không cô lập cluster |
| NET-P-01 | Fixture tự khỏe | HTTP localhost hai server | Hai markers chính xác | Không chạy network test |
| NET-P-02 | Target remote khỏe | Allowed fixture tới Denied fixture | TCP 8080 OK | Không kết luận target blocked |
| NET-P-03 | Allowed egress | Client → Allowed | Response marker đúng | FAIL/INCONCLUSIVE theo CNI |
| NET-N-01 | Denied egress | Client → Denied | Flow bị policy chặn, control khỏe | Không đếm mọi timeout là PASS |
| IAM-P-01 | API token minimization | PodSpec automount false | No auto projected SA token by design | Chưa chứng minh cloud IAM isolation |
| IAM-N-01 | SA thiếu Secret permission | Approved authz review/SubjectAccessReview | Deny đúng identity | NOT_RUN khi không impersonate được |
| EVID-P-01 | Truy vết được | Pod UID/container ID/imageID/test IDs | Tương quan được event ↔ policy ↔ outcome | Không nhận Pod name đơn độc |
| EVID-P-02 | Artifact integrity | SHA-256 readback | Mọi file PASS | FAIL nếu hash mismatch |
| CLEAN-P-01 | Dọn đúng scope | Inventory sau cleanup | Không còn owned resources | CLEANUP_PENDING nếu có retained resource |

Để test có thể tin cậy, cả **positive và negative** phải được chạy trên cùng environment/rule/version khi khả thi. Một test chỉ có negative “connection failed” mà không có reachable positive control gần như không giúp phân biệt NetworkPolicy với server down.

## 33. Tích hợp lab validation vào CI/CD

CI/CD cho module DevSecOps container security có thể có các mức:

```mermaid
flowchart TD
  A["Source + Dockerfile + K8s manifests + synthetic fixtures"] --> B["Static lint, schemas, securityContext checks"]
  B --> C["SBOM, CVE scan, provenance/signature verify"]
  C --> D["Unit/policy tests positive+negative"]
  D --> E["Ephemeral dedicated lab cluster (owner/TTL/quota)"]
  E --> F["Server dry-run + PSS/RBAC tests"]
  F --> G["Runtime benign tests + CNI allow/deny validation"]
  G --> H["Collect evidence, report PASS/FAIL/NOT_RUN"]
  H --> I["Tear down lab resources + verify cleanup"]
  I --> J{"Promotion gate passed?"}
```

### 33.1. CI identity không phải production identity

- CI runner dùng short-lived service identity có quyền giới hạn namespace/cluster lab.
- Không mount production kubeconfig, registry push token hoặc cloud admin role vào test Pod.
- Không cho CI pipeline tự sửa ClusterRoles, webhooks, PSA labels toàn cluster hoặc CNI DaemonSets.
- Image artifacts và signing keys dùng CI trust workflow đã phê duyệt; build runner cần cô lập khỏi untrusted pull request code.
- Network egress của CI runner/daemon image-pull khác egress của test Pods, cần quản trị riêng.
- Mỗi pipeline run tạo resource names/namespace riêng với owner/expiry rõ, không tái sử dụng test namespace có dữ liệu từ run khác.
- Kết thúc CI không đồng nghĩa resource đã dọn: kiểm tra Pod/PVC/LB/registry cache/volume sau teardown.

### 33.2. Gating theo bằng chứng, không theo exit code đơn lẻ

Tổ chức có thể định nghĩa:

- **BLOCK** khi negative PSS test được API chấp nhận, CNI deny fail hoặc dữ liệu test chứa credential thật.
- **BLOCK/REVIEW** khi test thiết yếu NOT_RUN/INCONCLUSIVE, theo risk appetite và policy đã duyệt; không tự chuyển thành xanh.
- **WARN** cho quality/performance noise được owner chấp thuận có thời hạn.
- **PASS** khi test oracle đạt và evidence thực chứng có đủ metadata.
- **CLEANUP_PENDING** phải có owner theo dõi, không bỏ qua resources tồn dư có IAM/network cost.

Ví dụ kiểm thử không nên promote image vào production chỉ vì `kubectl apply --dry-run=server` trả thành công: admission schema khác runtime execution, supply-chain trust, network dataplane và user authorization.

## 34. Kiểm thử độ tin cậy của kết quả: nguồn và ngưỡng confidence

| Nguồn evidence | Chứng minh tốt | Chưa chứng minh |
| --- | --- | --- |
| Docker inspect | Runtime config đã áp cho container object | Host/kernel không thể bị compromise |
| Kubernetes PodSpec | Những securityContext fields được khai báo/được default | Trình điều khiển runtime thực sự enforce mọi yêu cầu |
| PSA admission error | API từ chối đúng PSS control | CNI/networks/host đã an toàn |
| `kubectl logs` | stdout/stderr của process chính | Toàn bộ syscalls, file writes, network flows |
| CNI flow logs + valid controls | Policy enforcement ở dataplane | Mọi egress path và mọi node OS |
| Namespace ResourceQuota usage | Quota controller nhìn thấy usage/request | Cloud cost/PV/registry/host pressure tổng thể |
| Image digest + signature | Artifact đúng bytes và signer identity theo policy | Image không có vulnerability hoặc runtime không drift |
| Synthetic CSV + checksum | Fixture bytes không đổi và schema được đọc | Authorization service đã áp kết quả expected |
| Kubernetes audit | API caller/verb/resource (khi audit bật) | Mọi hành vi bên trong process ứng dụng |
| Runtime Falco/EDR | Process/file/network events trong scope sensor | Không có sự cố khi sensor unhealthy/drop events |

Thang đo confidence khuyến nghị: **OBSERVED**, **CORROBORATED**, **INCONCLUSIVE**, **NOT_RUN**. Chỉ dùng tên “secure” khi có phạm vi cụ thể và phương pháp chứng minh; không nói “cluster secure” từ một bài lab ngắn kiểm tra hai Pod.

## 35. Theo dõi sensor/telemetry mà không thu dữ liệu ngoài phạm vi

Các lab có thể tạo sự kiện runtime shell, `wget`, `httpd`, file writes và Kubernetes `pods/exec`. Đội platform nên:

- Biết trước namespace, time window, resource owner và các process expected.
- Xem EDR/Falco/Container Runtime events nếu hệ thống đã triển khai; không tự cài agent privileged trên node chỉ để làm bài.
- Phân biệt shell startup/exec của lab với shell lạ từ app production.
- Xác minh sensor hiện diện trên đúng node, metadata enrichment có Pod UID/container ID.
- Theo dõi dropped-event counters, collector queue và parsing errors trước khi nói “không có alert”.
- Mask command-line/URL query string, env, raw Secret và user data trong exports.
- Bảo vệ API audit logs/forensic snapshots trong restricted store.
- Ghi rõ nếu test không có quyền xem evidence: `NOT_RUN`, không bịa sự kiện “Falco đã thấy”.

**Một lab cô lập tốt không gây pager noise kéo dài.** Đánh dấu test event là simulation theo policy và thời hạn, nhưng **không tắt monitoring/EDR toàn cluster** hoặc tạo suppression rộng che mất sự cố thật.

## 36. Quota, thời gian và budget: tránh DoS tình cờ

Thiết kế resource budget phải tính:

- CPU/memory requests và limits cho từng Pod, aggregate ResourceQuota.
- Disk local: `emptyDir.sizeLimit`, node ephemeral storage, container image layers/logs.
- Pod/process count: `--pids-limit` ở Docker, Pod count ở namespace.
- Network: internal traffic low-rate; không tải lớn từ Internet hoặc fuzz external endpoints.
- Registry image pulls: image size/retention, mirror cache, bandwidth.
- Cloud cost: node hours, cloud volumes/snapshots, egress, public IP, LoadBalancer.
- TTL: deadline/lease, auto-cleanup có approval, hậu kiểm owner.
- Alert load: số runtime events giả, false positives và SIEM ingestion costs.

Không thực hiện stress test phá hoại/“fork bomb” hoặc memory exhaustion để xác minh limit trong khóa học này. Với stress/performance/security-range riêng, cần isolated cluster và phê duyệt khác.

### 36.1. Khi workload không tự kết thúc

Các Pod có `sleep 900` để người học kiểm tra; chúng không tự xóa API objects sau khi process thoát. `restartPolicy: Never` ở data/client Pods ngăn restart tự động; server Pods mặc định `Always` để giữ HTTP alive cho test. Dù sau 900 giây, resource có thể vẫn giữ trong namespace/cluster; cleanup thủ công hoặc controller TTL phải được thực hiện/kiểm chứng theo owner.


## 37. Ngưỡng dừng khẩn và runbook khi lab vượt phạm vi

Dừng ngay hoạt động test và báo platform/security owner khi thấy:

- Docker/Kubernetes context thực tế trùng production hoặc cụm có customer workloads.
- Fixture nhận được tên/email/token thật, production export hoặc credential không thuộc lab.
- Có Pod `privileged`, hostPath, hostNetwork, runtime socket, node-root access hay node agent mới không được phép.
- Lab Pod bắt đầu egress tới host/IP/domain ngoài inventory được phê duyệt.
- Cloud account phát sinh public load balancer, public IP, IAM role hoặc chi phí bất thường.
- CNI/NetworkPolicy không enforce như mong đợi và có route tới tài sản ngoài lab.
- Sensor/EDR báo hành vi không giống marker/command đã thiết kế.
- Người học không xác minh được ownership của namespace/volume trước cleanup.

### 37.1. Runbook phản ứng an toàn

1. **Ngừng gửi stimulus** từ script/CI runner và không tiếp tục tạo resource mới.
2. **Thông báo** lab owner, incident commander/platform security theo kênh chỉ định.
3. Ghi UTC, cluster/context, namespace/Pod UID, Docker container ID, image digest và dấu hiệu.
4. **Không xuất raw Secrets hoặc logs PII** vào chat; bảo toàn tại evidence store restricted.
5. Đánh giá có exfiltration/credential misuse đang diễn ra không; containment network/IAM theo quyết định người có thẩm quyền.
6. Nếu vượt trust boundary, ngưng dùng sandbox identities; rotate/revoke credentials liên quan tại issuer khi có rủi ro.
7. Không xóa ngay mọi Pod/log/node nếu cần forensic preservation; khi nguy cơ khẩn ưu tiên ngăn thiệt hại và ghi lý do.
8. Review các resources ngoài scope: IAM, PVC, DNS, public IP, buckets, registry, CI artifacts.
9. Chỉ resume lab sau khi environment được tái lập và owner xác nhận boundary đã sửa.
10. Thêm negative regression test cho đường vượt phạm vi đã phát hiện.

**Không kích hoạt “cleanup all” tự động** trên production khi thấy dấu hiệu vượt phạm vi; có thể làm mất bằng chứng hoặc gián đoạn người dùng thật.

## 38. Failure injection an toàn: không cần exploit hoặc gây DoS

Kiểm chứng nên quan sát thất bại có chủ đích mà **không** cần payload nguy hiểm:

| Kịch bản | Hành vi được phép trong lab | Điều phải xác minh |
| --- | --- | --- |
| Schema failure | Manifest sai field/OS, chỉ server dry-run | Lỗi đúng validation schema, không nhầm RBAC/PSA |
| PSA failure | `privileged: true`, chỉ server dry-run | DENY đúng PSA Restricted |
| RBAC failure | SubjectAccessReview hoặc approved impersonation | Quyền bị từ chối cho đúng principal |
| Egress failure | Client tới HTTP fixture blocked cùng lab | Deny do CNI, target vốn reachable |
| DNS failure | Test tên `example.invalid` khi cần parser test | Không suy lỗi DNS là NetworkPolicy PASS |
| Storage permission | User non-root ghi path RO, đồng thời ghi tmpfs OK | Phân biệt DAC với read-only filesystem |
| Quota limit | Review ResourceQuota hard/usage và fixtures nhỏ | Không tạo overload |
| Unavailable sensor | Khai NOT_RUN/INCONCLUSIVE và evidence gap | Không biến mất log thành “an toàn” |
| Cleanup gap | Inventory resource sót lại của chính lab | Owner/TTL được xử lý |

**Không tạo privileged Pod thật** để “thử xem có bị chặn”. **Không** chạy exploit, reverse shell, remote scanner, malware, credential stuffing hoặc stress gây cạn tài nguyên. Các nghiên cứu đối kháng cần lab cấp cao hơn và phê duyệt riêng.

## 39. Troubleshooting theo tầng, không “sửa” bằng cách mở quyền

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Docker context không rõ | Remote daemon hoặc profile trỏ production | Dừng, xác minh owner |
| Docker image pull lỗi | Registry auth/mirror/network daemon | Dùng registry được duyệt, không mở egress bừa bãi |
| Docker container thoát sớm | `sleep` kết thúc, UID/tmpfs mode lỗi | Inspect status/log, chỉ tái tạo trên host lab |
| `touch /etc` không thành công | Rootfs read-only **hoặc** UID DAC | Kết hợp runtime inspect + tmpfs positive |
| Ghi `/tmp` bị Forbidden | Tmpfs mode, user/group, filesystem | Kiểm tra `--tmpfs`, không nâng root |
| Namespace tạo bị Forbidden | RBAC thiếu/quy trình cấp namespace | Xin namespace lab, không xin cluster-admin |
| Good Pod bị PSS từ chối | Missing fields, OS mismatch, custom webhook | Đọc rule/field, không tắt policy |
| Bad privileged Pod được “allow” | PSA mode không enforce hoặc exemption | FAIL, review namespace labels/cluster policy |
| Bad fixture bị RBAC Forbidden | Không có quyền create Pods | INCONCLUSIVE cho PSA |
| Pod Pending | NodeSelector, capacity, quota, taints | Events/Node labels/quota |
| Server `httpd` không Ready | BusyBox variant thiếu applet/volume permission | Pod logs, image đã được duyệt |
| Allowed HTTP thất bại | Policy/CNI mismatch, server/IP stale | Readiness, self control, Pod IP |
| Denied HTTP thất bại | Policy deny **hoặc** server/route lỗi | Positive controls + CNI telemetry |
| Denied HTTP thành công | Policy additive/CNI không enforce/selector sai | FAIL/triage |
| DNS không resolve | Chưa cho DNS egress/resolver sai | Dùng Pod IP, không gọi deny test PASS |
| ServiceAccount test “no” | Caller RBAC/impersonation thiếu | Tách human identity và workload SA |
| Quota không tính | ResourceQuota chưa áp, metrics/limit semantics | Describe quota, kiểm tra requests/limits |
| Falco/EDR không có events | Agent thiếu trên node/drops/no access | NOT_RUN/INCONCLUSIVE, không cài privileged agent |
| Synthetic chứa dữ liệu thật | Copy từ production/logs bị trộn | Dừng, privacy/security response |
| Evidence SHA256 mismatch | File bị ghi đè/acquisition chưa xong | Tạo revision, không sửa original |
| Resources còn sau cleanup | PVC/LB/registry/namespace khác ownership | Inventory và owner-led cleanup, không prune |

**Gắn từng lỗi đúng tầng:** preflight, schema/admission, RBAC, scheduler, runtime, CNI/dataplane, storage, evidence. Không hạ toàn bộ controls vì một test không đạt.


## 40. Dọn dẹp chỉ những resources đã xác minh sở hữu

**Không cleanup trước khi đã lưu evidence và xác minh hashes.** Kiểm tra context và object ownership:

```bash
kubectl config current-context

kubectl -n sv001-lab get pods,resourcequotas,networkpolicies -o wide

kubectl get namespace sv001-lab --show-labels
```

Nếu namespace, labels hoặc object UIDs không phải của buổi học, **dừng**; không xóa resources của người khác.

### 40.1. Xóa đúng Pod lab

```bash
# Chỉ sau khi chứng minh các Pods này do mình tạo.
kubectl -n sv001-lab delete pod \
  sv001-data sv001-allow sv001-deny sv001-client \
  --ignore-not-found
```

Không xóa toàn bộ Pods theo selector rộng hoặc `kubectl delete pods --all`. Pod deletion không bảo đảm bytes trên node đã được secure-erased ngay.

### 40.2. Dọn policy và quota thuộc lab

```bash
kubectl -n sv001-lab delete networkpolicy \
  sv001-client-egress --ignore-not-found

kubectl -n sv001-lab delete resourcequota \
  sv001-budget --ignore-not-found

kubectl -n sv001-lab get pods,networkpolicies,resourcequotas
```

Không xóa admission webhooks/ClusterRoles/system NetworkPolicies. Nếu có PVC/Service ngoài các manifests bài này, inventory và xin owner review trước khi xóa.

### 40.3. Namespace và external resources

```bash
# Chỉ khi namespace do chính bạn tạo, trống và không có resource khác:
# kubectl delete namespace sv001-lab
```

Kiểm tra thêm cloud IAM, public IP/LB, buckets, PVC/PV reclaim, registry artifacts, CI outputs, logs/evidence và service identities. **Không xóa forensic logs** ngoài retention/legal hold hoặc chạy `docker system prune` trên host chia sẻ.

### 40.4. Chứng minh cleanup xong

- Namespace/Pods/NetworkPolicy/ResourceQuota không còn theo inventory được duyệt.
- Không còn external IAM grants, cloud resources/buckets/registry artifacts ngoài TTL.
- Không còn dữ liệu thử nghiệm nhạy cảm hoặc secret copy.
- Evidence packages được giữ đúng hạn/phân quyền với hash.
- Không có CI worker/job/chi phí hạ tầng tiếp tục phát sinh.
- Owner phê duyệt closure và ghi vào lab ticket.

## 41. Mẫu thiết kế lab tái sử dụng

```text
LAB_ID: sv001-isolation-validation
MODULE: DEVSECOPS_CONTAINER_SECURITY
LESSON: Thiết kế phòng thực hành cô lập và dữ liệu thử nghiệm

RISK_OWNER: <assigned_lab_owner>
APPROVER: <security_platform_approver>
PURPOSE: Validate sandbox isolation and synthetic fixtures
START_WINDOW_UTC: <approved_window>
END_AND_CLEANUP_DEADLINE: <approved_window_end>

INFRA_BOUNDARY:
  host_or_cluster: dedicated_test_only
  node_os_runtime: Linux / approved CRI
  cloud_account_project: sandbox_only
  network: no_prod_routes; no_public_ingress; restricted_egress
  storage: no_production_mounts_or_backups
  identity: least_privilege; no_prod_tokens

DATA_SPEC:
  classification: SYNTHETIC_NON_PRODUCTION
  source: GENERATED_STATIC_FIXTURES
  seed_and_schema_version: sv001-v1
  contains_customer_data: false
  contains_real_credentials: false
  retention: lab_policy

WORKLOAD:
  image_digest: <verified_digest>
  resource_budget: quota_and_container_limits
  security_context: nonroot_no_privilege_ro_rootfs_seccomp
  network_policy: client_to_allowed_only

TESTS:
  positive: valid_pod; tmpfs_write; allowed_fixture
  negative: privileged_dry_run; denied_fixture
  boundary: missing_fields_and_permissions_review
  failure: image_pull; CNI_unavailable; RBAC_denied

ORACLES_AND_EVIDENCE:
  expected_error_reason: <PSA_or_CNI_rule>
  API_objects: pod_UID_containerID_policy
  runtime: logs_process_or_CNI_flow
  result_statuses: PASS_FAIL_NOT_RUN_INCONCLUSIVE
  checksums: SHA256SUMS

CLEANUP:
  resources_owned: explicitly_enumerated
  authorized_operator: <owner>
  after_test_inventory: verified
  external_cost_and_IAM_resources: verified
  evidence_retention: approved
```

Các placeholder ở trên chưa được xác nhận. **Không** ghi mật khẩu, kubeconfig, token hoặc dữ liệu khách hàng vào template.


## 42. Checklist duyệt ranh giới hạ tầng trước khi chạy

- [ ] Môi trường là host/VM/cluster **dành riêng** hoặc phạm vi được platform phê duyệt.
- [ ] Docker context và Kubernetes context đã xác minh trước mọi lệnh tạo/xóa.
- [ ] Cloud account/project, VPC, DNS và routing **không** liên thông production.
- [ ] Không dùng hostPath, Docker/CRI socket, hostNetwork, privileged, node-root hoặc cluster-admin cho bài này.
- [ ] Node OS/kernel, kubelet/CRI/CNI versions nằm trong compatibility matrix.
- [ ] Có firewall/egress restrictions ở tầng ngoài namespace/container.
- [ ] Container images đến từ registry đã duyệt; digest/signature/provenance/CVE được review.
- [ ] Học viên/CI và Pod ServiceAccount không có quyền ngoài scope lab.
- [ ] PSA Restricted, ResourceQuota và Pod resource limits được áp đúng namespace.
- [ ] NetworkPolicy support được kiểm chứng bằng positive/negative dataplane tests.
- [ ] Không public Ingress, LoadBalancer, NodePort, cloud metadata access hoặc mở SSH/RDP ngoài nhu cầu.
- [ ] Có owner, TTL, budget/quota, incident contact và cleanup inventory.

## 43. Checklist dữ liệu, kết quả và bằng chứng

- [ ] Synthetic data được sinh theo schema/seed, **không** clone database/log production.
- [ ] IDs, domain/IP và markers có quy ước giả rõ, không trùng khách hàng/credential thật.
- [ ] Test data có allow/deny/boundary cases, không chỉ positive paths.
- [ ] Không có Secret/API key/kubeconfig/private key thật trong manifest, env, image layers hoặc logs.
- [ ] ConfigMap/emptyDir chỉ chứa dữ liệu đúng classification; PVC/bucket nếu cần phải thuộc scope riêng.
- [ ] Fixture version, checksum và test oracle được ghi với owner/source.
- [ ] Positive/negative tests có kết quả thực, không chỉ mô tả trong tài liệu.
- [ ] RBAC/PSA/CNI failures phân loại đúng nguồn; mọi nonzero không bị đếm PASS.
- [ ] Pod UID/container ID/imageID và context được lưu cho correlation.
- [ ] CI reports phân biệt PASS, FAIL, NOT_RUN, INCONCLUSIVE, CONTROL_DENIED.
- [ ] Sensor/flow logs có coverage/health; gaps về dropped events được ghi.
- [ ] Raw evidence nằm trong kho hạn chế quyền, derivatives redacted và artifacts có hash.
- [ ] Cleanup được xác minh cho Pods, policies, volumes, namespace và cloud/external resources.

## 44. Câu hỏi tự kiểm tra

1. Vì sao Kubernetes namespace không phải security boundary hoàn chỉnh cho mã không tin cậy?
2. Container Linux process isolation và VM isolation khác nhau thế nào ở ranh giới kernel?
3. `docker --network none` chặn mạng ở tầng nào? Có chặn Docker daemon pull image không?
4. Vì sao quyền Docker socket nguy hiểm dù container process chạy non-root?
5. Phân biệt ResourceQuota, LimitRange, `emptyDir.sizeLimit` và cloud budget.
6. Vì sao `automountServiceAccountToken:false` không đủ chặn cloud IAM metadata endpoint?
7. Khi nào nên dùng cluster riêng thay vì namespace shared cluster?
8. Dữ liệu synthetic từ đầu khác với masking production data thế nào?
9. Vì sao pseudonymized data vẫn có thể nhạy cảm?
10. Có nên dùng token thật đã thay một ký tự cuối làm “fake token” không?
11. Vì sao cần seed/schema version và hash của fixture?
12. Tên `example.invalid` và IP `192.0.2.10` dùng cho mục đích gì?
13. Có nên gửi HTTP tới public server để kiểm tra NetworkPolicy không?
14. Vì sao cần hai endpoint hoạt động có cùng port khi thử allow/deny?
15. Vì sao blocked server phải được chứng minh reachable từ nơi khác?
16. NetworkPolicy rules có phải “deny thắng allow” không?
17. Có thể dùng DNS resolution failure làm bằng chứng egress policy đã chặn không?
18. PSS Restricted có tự giới hạn cloud egress hoặc kiểm image provenance không?
19. Nếu privileged fixture bị RBAC deny, đã chứng minh PSA Restricted chưa?
20. Một Pod good `--dry-run=server` PASS có chứng minh runtime sẽ chạy được không?
21. Vì sao `touch /etc` thất bại chưa đủ chứng minh rootfs read-only?
22. `kubectl auth can-i get secrets` kiểm tra identity nào nếu không dùng `--as`?
23. Nếu CNI không hỗ trợ network policy, test nên ghi trạng thái gì?
24. Khi Falco không gửi alert vì sensor không chạy trên node, có được gọi detection PASS không?
25. Vì sao `kubectl logs` không ghi mọi network/file syscall?
26. Có nên `docker system prune` chỉ để dọn một container lab không?
27. Xóa Kubernetes namespace có tự xóa mọi cloud IAM grant/registry artifact không?
28. Có thể dùng HTTP 200 để chứng minh tất cả security controls không?
29. Tại sao cần giữ evidence trước cleanup nhưng tránh lưu dữ liệu thật?
30. Khi production credential xuất hiện trong lab, bước đầu tiên cần làm gì?

**Gợi ý đáp án:** (1) dùng chung node/kernel/control plane; (2) VM có kernel/hypervisor boundary riêng; (3) network container, không phải Docker daemon; (4) quyền điều khiển daemon có thể rất cao trên host; (5) namespace aggregate, per-container defaults, local ephemeral volume và chi phí ngoài cluster; (6) metadata/cloud identities là lớp khác; (7) code không tin cậy, host/cluster-scope experiments; (8) synthetic không sao chép hàng khách hàng; (9) có thể liên kết/re-identify; (10) không; (11) tái lập và integrity; (12) tài liệu, không phải traffic targets; (13) không; (14) phân biệt target health và policy; (15) target chết sẽ tạo false PASS; (16) không, NetworkPolicy egress thường additive; (17) không; (18) không; (19) chưa, cần deny đúng PSA; (20) không; (21) DAC cũng có thể chặn; (22) người gọi hiện tại; (23) NOT_RUN/INCONCLUSIVE hoặc FAIL nếu support đã cam kết; (24) không; (25) chủ yếu stdout/stderr app; (26) không; (27) không; (28) không; (29) integrity và privacy; (30) dừng test, báo security owner, containment/revoke tại issuer theo runbook.

## 45. Tài liệu tham khảo chính thức

Đối chiếu theo phiên bản Docker, Kubernetes, CRI/CNI và cloud của môi trường:

- [Docker — None network driver](https://docs.docker.com/engine/network/drivers/none/) — network isolation của container.
- [Docker — Docker Engine Security](https://docs.docker.com/engine/security/) — daemon privileges, isolation và rootless considerations.
- [Docker — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/) — CPU/memory limits của container.
- [Docker — Storage overview](https://docs.docker.com/engine/storage/) — writable layers, volumes, tmpfs.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted rules.
- [Kubernetes — Namespace labels cho Pod Security Admission](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/) — enforce/warn/audit và version pins.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — non-root, APE, seccomp, capabilities.
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — namespace compute/object quotas.
- [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — min/max/default resources.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — CNI-dependent ingress/egress semantics.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Role/RoleBinding và scope.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity và mounted token.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — audit policy/backend/retention.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — `emptyDir`, projected volumes và lifecycle.
- [Kubernetes — Good Practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — RBAC, encryption và leakage controls.
- [NIST SP 800-115](https://csrc.nist.gov/pubs/sp/800/115/final) — information security testing methodology.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — security/privacy controls, least privilege và audit.
- [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606) — reserved DNS names như `.test`/`.invalid`.
- [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737) — IPv4 TEST-NET documentation ranges.

Ví dụ dùng image tags, namespaces, tên Pods và dữ liệu **chỉ dành cho lab**; không mặc định chứng minh một cluster/service đang được vận hành. Các lệnh **chưa được chạy trên host/cluster thật** khi viết bài. Runtime tests, CNI telemetry và STEP 6 academic QA phải thực hiện theo quy trình riêng.

## 46. Ghi nhớ

**Một phòng thực hành kiểm chứng bảo mật tốt phải cô lập tác động, dùng dữ liệu thử nghiệm an toàn và tạo kết quả có thể bác bỏ.** Cấu hình Docker non-root/`--network none` hay PSS Restricted hữu ích nhưng không thay VM/dedicated-cluster boundary, IAM isolation, host firewall và data governance. Chỉ dùng fixture synthetic có schema/seed/checksum rõ, kiểm thử cả positive/negative/boundary cases và **xác định đúng lý do** cho phép/từ chối — đặc biệt với NetworkPolicy, RBAC, PSA và filesystem. Thu evidence theo Pod UID/container ID/image digest, bảo vệ logs/Secrets, giới hạn quotas/chi phí và cleanup theo owner/TTL. Nếu thiếu quyền, CNI support hoặc sensor evidence, báo NOT_RUN/INCONCLUSIVE thay vì tự mở quyền hoặc báo PASS giả.