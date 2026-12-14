# Rủi ro của static Pod, DaemonSet và thành phần đặc quyền

> **Bối cảnh:** Bài thuộc chương **Ranh giới Kubernetes** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun xây dựng tư duy bảo mật container xuyên suốt thiết kế/build image, quét lỗ hổng, SBOM, xác thực và phân phối qua registry đến Linux capabilities, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Bài này tập trung vào các workload có khả năng **tiếp cận mỗi node hoặc điều khiển tài nguyên host**: **static Pod do kubelet quản lý**, **DaemonSet chạy theo node**, và **những thành phần đặc quyền** như networking/storage/monitoring agents.

**Thông điệp chính:** Một Pod là tài nguyên “có vẻ thuộc Kubernetes” nhưng **đường tạo và thẩm quyền quản lý** có thể hoàn toàn khác nhau. Static Pod được kubelet chạy từ cấu hình cục bộ, không đi qua luồng tạo Pod thông thường tại API server. DaemonSet đi qua Kubernetes API, controller và admission, nhưng có thể phân phối một container đặc quyền tới rất nhiều node. Khi workload chạm vào host filesystem, container runtime socket, network namespace hoặc các thiết bị, ranh giới **container → node → cluster** có thể suy yếu nghiêm trọng.

> **Giới hạn an toàn:** Các ví dụ đề cập đường dẫn kubeadm `/etc/kubernetes/manifests`, hostPath và socket chỉ để nhận diện rủi ro. Không tạo/đổi file trong thư mục static Pod thực, không chỉnh kubelet config, không khởi chạy privileged DaemonSet hoặc mount runtime socket trên production để thử nghiệm. Lab sử dụng manifest giả lập, câu hỏi kiểm toán chỉ đọc và namespace/cluster sandbox có quyền rõ ràng. Cách phân phối control plane khác nhau giữa kubeadm, K3s, RKE2, OpenShift và các managed Kubernetes services.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **static Pod**, **mirror Pod**, **Pod do controller quản lý** và **DaemonSet Pod**, chỉ rõ chủ thể chịu trách nhiệm tạo, cập nhật, xóa.
2. Giải thích ranh giới **kubelet/node filesystem ↔ Kubernetes API/admission/RBAC** và vì sao không thể dựa riêng API audit để phát hiện mọi static Pod.
3. Mô tả cách DaemonSet xác định node phù hợp, cơ chế tolerations, ảnh hưởng của rollout và nguy cơ lỗi hoặc image độc hại lan trên nhiều node.
4. Nhận diện tác động của `privileged`, `hostNetwork`, `hostPID`, `hostIPC`, `hostPath`, `hostPort`, `mountPropagation`, Linux capabilities, runtime sockets và device access.
5. Phân biệt **Kubernetes RBAC/ServiceAccount** với **quyền host/root/kubelet/daemon**; hiểu vì sao hạn chế RBAC chưa đủ khi node bị chiếm.
6. Thiết kế bảo vệ các thành phần control plane, CNI, CSI, log/metrics agents, device plugins và security agents có nhu cầu host access.
7. Vận dụng **Pod Security Standards/Admission**, admission policies, RBAC, image signature/provenance, node hardening, network segmentation và exception governance đúng phạm vi.
8. Kiểm tra chỉ đọc các Pods/DaemonSets, labels/annotations, host mounts, security contexts, ServiceAccounts và policy versions.
9. Viết phép thử **được phép/bị từ chối** và phân biệt static Pod local manifest drift với DaemonSet spec/Pod drift qua API.
10. Phân tích sự cố node/DaemonSet compromise, khoanh vùng cluster-wide blast radius, phục hồi bằng trusted images và xác nhận trạng thái runtime.

## 2. Tình huống mở đầu: hai cách đưa mã chạy trên node

Giả sử cluster có ba worker nodes. Nhóm nền tảng cần một metrics collector trên mỗi node. Một người tạo DaemonSet `node-metrics`; người khác lại đặt file YAML “monitoring-helper” vào thư mục kubelet cấu hình để chạy static Pod ở một node.

~~~text
                      Kubernetes control plane
                             |
         API request -> admission -> DaemonSet controller
                             | 
             create DaemonSet Pods on eligible nodes
                     /         |          \
                 Node A      Node B      Node C

Kubelet trên Node A ----------------------------+
   ^                                            |
   | local staticPodPath                        |
   | /etc/kubernetes/manifests/*.yaml           |
   +--> đọc manifest --> chạy static Pod tại A  |
                                                |
API server có thể hiển thị mirror Pod <----------+
(nhưng mirror object không phải nguồn điều khiển thực)
~~~

**Sự khác biệt bảo mật:**

- DaemonSet thông thường được tạo qua **API server**, do đó RBAC, admission và audit của API có cơ hội kiểm tra **resource được gửi lên**.
- Static Pod được kubelet đọc từ **node-local manifest**; việc attacker có quyền ghi vào staticPodPath có thể khiến kubelet khởi chạy workload mà **không cần quyền tạo Pod qua Kubernetes API**.
- Một DaemonSet đặc quyền, nếu bị chiếm hoặc bị thay image, có thể tạo điểm chạm host trên **mọi node được chọn**, không chỉ node đang bị tấn công.
- Static Pod có thể tiếp tục chạy khi API server không truy cập được; mirror Pod trên API là **bản đại diện quan sát**, không thay thế authority của kubelet.

**Câu hỏi trọng tâm:** Ai có quyền thay **source of truth**? Những admission/policy nào thật sự được thực thi ở **đường tạo workload** đó? Những node nào sẽ chạy image và tiến trình có thể đọc/ghi gì trên host?

## 3. Bản đồ ranh giới tin cậy Kubernetes

~~~mermaid
flowchart TD
    U["User / CI / GitOps"] -->|"RBAC + API admission"| API["API server"]
    API --> DS["DaemonSet controller"]
    DS --> POD["Node-assigned Pods"]
    API --> AUDIT["API audit events"]
    HOST["Node administrator or compromised host process"] --> FILE["Kubelet staticPodPath"]
    FILE --> K["Kubelet"]
    K --> SP["Local static Pods"]
    SP -. "Mirror object, if API reachable" .-> API
    POD --> K
    K --> CRI["Container runtime / CRI"]
    CRI --> L["Host Linux kernel, network, filesystems"]
    CNI["CNI / CSI / device / node agents"] -->|"Often node privileges"| L
    POD -. "hostPath / sockets / host namespaces" .-> L
~~~

### 3.1. Các điểm kiểm soát độc lập

| Đường điều khiển | Ai nắm quyền? | Kiểm soát điển hình | Giới hạn cần hiểu |
|---|---|---|---|
| Tạo Pod/DaemonSet qua API | Kubernetes identities | RBAC, admission, API audit, quotas | Không kiểm soát trực tiếp file manifest static Pod ở host |
| Static Pod file source | Kubelet và node administrator | Host filesystem ACL, integrity monitoring, kubelet config management | API RBAC/PSA không phải nơi phê duyệt việc kubelet đọc local file |
| Triển khai runtime | Kubelet → CRI/runtime | Node hardening, runtime policy, image pulls | Host root/runtime control có thể thay đổi trạng thái ngoài API |
| Network/volume/device | CNI/CSI, host OS, kubelet | CNI/CSI policies, LSM, seccomp, capabilities | Privileged agents và host sockets có thể làm suy yếu boundary |
| Container API identity | ServiceAccount projected token | RBAC, token audience/TTL, admission | Không thay quyền truy cập host khi đã có `hostPath`/socket |
| Trust của image | Registry/CI/admission | Digest pin, signatures/provenance, scan | Image hợp lệ không chứng minh runtime flags và host mounts an toàn |

### 3.2. Node compromise có ý nghĩa gì?

Kubelet chịu trách nhiệm chạy workloads trên node. Nếu attacker có quyền quản trị host/root hoặc quyền tương đương trên node, họ có thể tìm cách thay staticPodPath, tiếp cận runtime/container resources, dữ liệu locally mounted và một số thông tin workload theo phạm vi node. Phạm vi cụ thể phụ thuộc OS, user namespaces, encryption, kubelet credentials, CNI/CSI và managed service model.

**Không đánh đồng “có quyền tạo Pod trong một namespace” với “có quyền chỉnh host”.** Nhưng một privileged Pod có RW hostPath/runtime socket hoặc host namespaces có thể tạo đường để nâng từ quyền Pod sang node compromise.

## 4. Static Pod là gì?

### 4.1. Nguồn cấu hình của static Pod

Static Pod là Pod được **kubelet trên một node trực tiếp quản lý** từ static Pod manifest được cấu hình ở node đó, thường là các file trong thư mục `staticPodPath`. Với nhiều cụm được dựng bằng **kubeadm**, control-plane components như `kube-apiserver`, `kube-controller-manager`, `kube-scheduler` và `etcd` có thể được triển khai dưới dạng static Pods.

**Tùy môi trường:** Managed Kubernetes services có thể vận hành control plane ngoài worker nodes và không cấp người dùng quyền xem static manifests. Không mặc định `/etc/kubernetes/manifests` tồn tại hoặc chứa cùng các Pod trên mọi distro.

### 4.2. Vì sao cần static Pod?

Static Pods cho phép kubelet khởi động những thành phần quan trọng **trước khi hoặc trong khi control plane chưa sẵn sàng**, nên thích hợp cho một số control-plane bootstrap components. Kubelet tiếp tục giám sát và cố gắng duy trì Pod theo local manifest mà không phụ thuộc scheduler/controller thông thường.

### 4.3. Static Pod không phải DaemonSet có YAML ở host

| Khía cạnh | Static Pod | Pod thuộc DaemonSet |
|---|---|---|
| Nguồn cấu hình có thẩm quyền | Local kubelet source (thường file) | DaemonSet object qua Kubernetes API |
| Ai quyết định node chạy? | Manifest hiện diện tại node cụ thể | Controller tính toán eligible nodes và tạo Pods |
| Ai quản lý lifecycle? | Kubelet | DaemonSet controller + kubelet |
| API admission trên source | Không đi qua API create Pod bình thường | Có qua API admission của workload/Pods |
| RBAC create/update | Không phải điều kiện để kubelet đọc local file | Điều khiển ai được create/update DaemonSet |
| API delete Pod | Xóa mirror object không xóa nguồn static Pod | Controller có thể tạo Pod thay thế nếu desired replicas |
| Các API resources như Secret/ConfigMap | Static Pod không trực tiếp tham chiếu các API objects như Pod thông thường | Có thể dùng theo RBAC và resource constraints |
| Khả năng duy trì khi API lỗi | Kubelet có thể tiếp tục theo local source | Pods đang chạy có thể tiếp tục; controller scheduling/updates phụ thuộc API |

### 4.4. Các giới hạn thiết kế

Static Pods **không được điều khiển bởi các controller thông thường** như Deployment/DaemonSet. Theo Kubernetes docs, static Pods **không thể phụ thuộc vào các API objects khác** như ServiceAccount, ConfigMap hoặc Secret theo cách Pod do API quản lý; kubelet không lấy nguồn local Pod specification rồi dùng API dependency resolver như một Pod thông thường.

Điều này không đồng nghĩa static Pod không thể đọc **file được host mount vào**: nếu local static manifest cho phép hostPath, nó có thể truy cập dữ liệu host theo quyền node/runtime. Đó chính là rủi ro cần hạn chế.

## 5. Static Pod manifest, kubelet và mirror Pod

### 5.1. Ví dụ cấu hình local chỉ để đọc

Một kubelet node có thể được cấu hình:

~~~yaml
# Mảnh cấu hình kubelet mang tính minh họa, KHÔNG thay đổi kubelet thật.
staticPodPath: /etc/kubernetes/manifests
~~~

Kubelet theo dõi đường dẫn này và xử lý các file hợp lệ thành static Pod definitions. Trong kubeadm cluster, files tên như `kube-apiserver.yaml` hoặc `etcd.yaml` thường được dùng. Tên file và cấu hình không phải cơ chế bảo mật; quyền ghi lên thư mục/file mới là một phần của ranh giới.

### 5.2. Nguy cơ khi sao lưu ngay trong thư mục manifests

Kubelet có thể xử lý nhiều file trong thư mục staticPodPath **không chỉ file đuôi `.yaml`**. Nếu copy manifest cũ thành `kube-apiserver.yaml.backup` ngay trong thư mục, kubelet có thể cố đọc cả hai và tạo hành vi không mong muốn, nhất là trùng Pod name/resource. Khi quản trị thay đổi, lưu backup **ngoài thư mục được kubelet theo dõi** theo quy trình an toàn của nền tảng.

**Không thử thêm hoặc đổi file trong thư mục này ở control plane production**: sai manifest có thể gây gián đoạn API server hoặc etcd.

### 5.3. Mirror Pod là gì?

Kubelet cố gắng tạo **mirror Pod object** trong API server để static Pod có thể được quan sát qua `kubectl`. Mirror object thường có metadata/annotations chỉ ra nguồn static. Tuy nhiên:

- Mirror Pod **không phải** nguồn tạo workload.
- Xóa mirror Pod qua API **không** làm kubelet ngừng chạy local static Pod; kubelet có thể tạo lại mirror object.
- Một static Pod có thể chạy khi mirror Pod không xuất hiện do API server chưa sẵn sàng hoặc bị chặn.
- Không sửa static Pod bằng `kubectl edit pod` và kỳ vọng local manifest bị đổi.

### 5.4. Hai đường quan sát cần ghép

~~~text
Node truth:
  kubelet config -> staticPodPath -> source files -> CRI containers

API view:
  mirror Pods (if successfully published) -> kubectl status/events
~~~

**Bài học:** Khi soát static Pod, `kubectl get pods` là **một nguồn**, không phải tất cả. Node inventory, file integrity, kubelet logs và runtime evidence cần được đối chiếu.

### 5.5. Phân biệt Pod name với mirror suffix

Trong các triển khai thường gặp, tên mirror Pod có thể gắn node name vào static Pod name (ví dụ `kube-apiserver-control-plane-a`). Đừng dùng pattern tên hoặc namespace `kube-system` làm bằng chứng chắc chắn rằng Pod là static; kiểm tra mirror annotations/source và local kubelet configuration khi có quyền.

## 6. Static Pod: ranh giới với API RBAC và admission

### 6.1. Vì sao ít quyền trên API vẫn có thể không đủ?

Giả sử một người **không có** Kubernetes RBAC `create pods` hoặc `create daemonsets`. Nếu họ có quyền ghi vào local `staticPodPath` trên node và kubelet đọc manifest đó, họ có thể khiến kubelet khởi chạy static Pod mà không cần tạo Kubernetes API object tương ứng.

Đây không phải “bypass magic” áp dụng cho người chỉ có access vào một container thường: attacker phải có **đường host filesystem write** hoặc quyền cấu hình kubelet/daemon tương đương. Tuy nhiên một privileged workload/hostPath RW/compromised SSH account có thể tạo điều kiện này.

### 6.2. Admission controls áp dụng ở đâu?

Pod Security Admission, Validating/Mutating Admission Webhooks và Gatekeeper/Kyverno (khi được triển khai qua API admission) kiểm soát **những request tới API server** trong phạm vi thiết kế. Local kubelet static Pod không được tạo bằng Pod create request tới API, nên **không thể dùng riêng PSA trên namespace để bảo đảm local static Pod bị chặn**.

Điều này **không** phủ nhận các cơ chế host/node-level của kernel/runtime. Nó nhấn mạnh cần kiểm soát **nguồn thực thi**: host file permissions/integrity, kubelet config, node privilege, trusted image và monitoring.

### 6.3. Mirror API event không phải full audit

Nếu static manifest bị thêm bởi một host process, API audit có thể chỉ thấy mirror Pod creation do kubelet hoặc không thấy source modification. Muốn trả lời “Ai đã sửa static manifest?” cần host audit/FIM/change records, không chỉ Kubernetes API audit log.

### 6.4. Quy tắc quản trị

1. Quyền sửa `staticPodPath` và kubelet config chỉ dành cho các platform identities đã được duyệt.
2. Quản trị các manifests bằng cách có owner/review/change record, lưu backup ngoài watched path.
3. Giám sát drift/hash/file creation và tương quan với CRI/runtime.
4. Bảo vệ host credentials, node SSH access, management plane và secrets.
5. Tách break-glass cho control plane changes, có rollback và cluster availability plan.

## 7. Tại sao static Pod là tài sản có rủi ro cao?

### 7.1. Control-plane blast radius

Trong kubeadm style control plane, các static Pod có thể chứa mounts vào kubeconfig/certificates, data paths của etcd và kết nối trực tiếp với host network. Một thay đổi không đúng hoặc bị tấn công có thể ảnh hưởng tính sẵn sàng/tính toàn vẹn của **toàn cluster**. Khôi phục etcd hoặc API server phức tạp hơn khôi phục một web Pod thường.

### 7.2. Node persistence

Nếu attacker có thể duy trì file static Pod trên node, kubelet có thể tiếp tục cố chạy workload theo file đó sau restart, miễn cấu hình/source còn tồn tại. Khả năng persistence không phụ thuộc việc attacker giữ Kubernetes API session.

### 7.3. Hạn chế admission visibility

Một chính sách tốt trên API không thể thay thế bảo vệ file manifests. Nếu incident response chỉ xóa mirror Pod, actor có quyền host có thể tiếp tục để kubelet tái tạo Pod. Nếu attacker có quyền sửa cả kubelet config hoặc host audit, vấn đề còn rộng hơn.

### 7.4. Khả năng lộ dữ liệu host

Static Pod chạy qua kubelet có thể dùng host networking, hostPaths hoặc privileges theo manifest và runtime controls. Nếu source không được bảo vệ, chúng có thể trở thành đường tiếp cận node certificates, runtime directories, logs, persistent storage hoặc host sockets. Không nên cho ứng dụng thường quy hoạt động như static Pod.

## 8. DaemonSet: một workload trên mỗi node phù hợp

### 8.1. Mục đích hợp lệ

DaemonSet được dùng để đảm bảo một Pod của một dịch vụ chạy trên **tất cả hoặc một tập nodes phù hợp**. Ví dụ: log collectors, CNI/network agents, CSI node components, node exporters/metrics, security/monitoring agents và device plugins. Node eligibility phụ thuộc selectors, affinity, taints/tolerations, platform policy và trạng thái scheduler/controller.

### 8.2. Nguy cơ “phát tán theo node”

~~~text
DaemonSet desired spec
         |
         +--> Node A: Pod A (host access?)
         +--> Node B: Pod B (host access?)
         +--> Node C: Pod C (host access?)
         +--> Node D: Pod D (host access?)

Compromised image / bad spec / broad SA grant
         => repeated exposure wherever DaemonSet is scheduled
~~~

Một image thay đổi trái phép hoặc quyền `privileged + hostPath` trong DaemonSet có thể tạo rủi ro tương tự trên nhiều nodes. Nếu DaemonSet chạy cả control-plane nodes thông qua tolerations, blast radius còn lớn hơn.

### 8.3. Không đồng nhất DaemonSet với static Pod

DaemonSet là một controller API resource. Trong luồng chuẩn, tạo/chỉnh DaemonSet qua Kubernetes API chịu RBAC/admission và có audit events. Controller tạo Pods và kubelet chạy Pods đó. Dù Pod có quyền host lớn, **nguồn mong muốn** vẫn là DaemonSet object, không phải file staticPodPath tại từng node.

### 8.4. Node placement không phải security isolation

`nodeSelector` và node affinity giới hạn nơi workload được schedule, nhưng Node label được dùng cho mục tiêu bảo mật phải được bảo vệ và có nguồn đáng tin. Taints/tolerations chủ yếu là cơ chế scheduling; **không tự ngăn** container bị chiếm giao tiếp network sang nodes khác hoặc sửa host nếu đã được cấp quyền.

## 9. DaemonSet tolerations, selectors và node eligibility

### 9.1. Toleration không phải quyền trên host

~~~yaml
# Mảnh Pod template của DaemonSet; chỉ minh họa scheduling intent.
spec:
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      tolerations:
        - key: dedicated
          operator: Equal
          value: observability
          effect: NoSchedule
~~~

Toleration chỉ cho phép Pod **được xét** chạy trên node có taint phù hợp; nó không chỉ định node, không mang nghĩa IAM, và không chứng minh workload an toàn.

### 9.2. DaemonSet có tolerations tự động

Kubernetes DaemonSet controller có thể tự động thêm một số tolerations liên quan tình trạng node (ví dụ not-ready/unreachable, disk/memory/pid pressure, unschedulable) để các node-level agents tiếp tục hoạt động khi node không bình thường. Các chi tiết phụ thuộc Kubernetes version và đặc tính scheduling; `hostNetwork` có thể ảnh hưởng một số tolerations như network-unavailable.

**Vì vậy không kết luận từ manifest tác giả rằng DaemonSet sẽ không chạy trên node bất thường chỉ vì không ghi toleration thủ công.** Xem effective Pod spec và trạng thái controller thực tế.

### 9.3. Control-plane nodes và special taints

Nếu DaemonSet có toleration quá rộng, chẳng hạn:

~~~yaml
# MINH HỌA RỦI RO; không dùng mặc định cho mọi DaemonSet.
tolerations:
  - operator: Exists
~~~

Nó có thể tolerate **rất nhiều taints**, kể cả trên control-plane/dedicated nodes nếu các điều kiện khác cho phép. Đừng dùng blanket toleration khi agent chỉ cần worker nodes; tạo danh sách node target và exception rõ ràng, test placement.

### 9.4. Bảo vệ label cho node isolation

Khi đặt workloads nhạy cảm theo node labels, cần bảo vệ **ai có quyền sửa labels**. Kubernetes NodeRestriction admission và Node authorizer trong cấu hình phù hợp giúp hạn chế một số labels có security meaning không được kubelet tự thay; thiết kế label keys/prefixes theo docs và bảo vệ cluster-admin privileges.

Đừng coi label tùy ý do một compromised node có thể tự gắn là chứng cứ rằng node thuộc security tier tin cậy.

## 10. Manifest DaemonSet an toàn để học và đọc hiểu

### 10.1. Ví dụ observer không cần quyền host

Manifest sau là tài liệu để review các security flags; muốn chạy trong sandbox phải thay image placeholder bằng **image được tổ chức cho phép và pin digest thực**, tạo namespace đúng và có quyền triển khai:

~~~yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: lab-node-observer
  namespace: demo
spec:
  selector:
    matchLabels:
      app: lab-node-observer
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: lab-node-observer
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      automountServiceAccountToken: false
      hostNetwork: false
      hostPID: false
      hostIPC: false
      securityContext:
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: observer
          image: registry.example.invalid/team/lab-observer@sha256:REPLACE_WITH_TRUSTED_DIGEST
          imagePullPolicy: IfNotPresent
          command: ["sh", "-c", "echo lab-started; sleep 3600"]
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            runAsGroup: 10001
            readOnlyRootFilesystem: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
~~~

Ví dụ cố ý không dùng hostPath, host namespaces, privileged hay Kubernetes API token. `IfNotPresent` không phải supply-chain integrity gate; trong production cần xác minh image signature/provenance và digest trước khi triển khai.

### 10.2. Bảng review

| Cấu hình | Lựa chọn minh họa | Tác động bảo mật |
|---|---|---|
| `nodeSelector` | Linux nodes | Giới hạn eligibility, không tạo trust boundary |
| `tolerations` | Không cho blanket toleration | Giảm mở rộng node scope, nhưng vẫn có tolerations tự động |
| `hostNetwork/hostPID/hostIPC` | `false` | Giữ các namespace riêng trong cấu hình thông thường |
| `hostPath` | Không có | Không đưa host filesystem vào container |
| `automountServiceAccountToken` | `false` | Giảm lộ API token khi workload không cần |
| `seccompProfile` | RuntimeDefault | Giới hạn syscalls theo runtime |
| `capabilities` | Drop ALL | Giảm các thao tác cần Linux capabilities |
| `readOnlyRootFilesystem` | `true` | Giảm container rootfs writable |
| `resources` | Requests/limits | Giảm nguy cơ resource pressure so với không giới hạn |

**Một DaemonSet không mặc định cần đặc quyền.** Nếu observer chỉ đọc metrics qua HTTP/TLS của service, đừng cấp quyền truy cập kernel, host process, storage hoặc runtime socket chỉ vì nó chạy trên mọi node.

## 11. DaemonSet rollout và supply-chain blast radius

### 11.1. Một template mới có thể ảnh hưởng toàn bộ node

Khi Pod template thay đổi (image digest, args, hostPath, capabilities), controller có thể thay Pods theo `updateStrategy`. Với `RollingUpdate`, cấu hình như `maxUnavailable` (và trong những version hỗ trợ, `maxSurge`) giới hạn cách thay Pods; `OnDelete` yêu cầu xóa Pod cũ theo quy trình trước khi template mới chạy.

**RollingUpdate không tự làm một image độc hại trở nên an toàn**; nó chỉ thay đổi tốc độ lan tỏa cấu hình. Nếu thiếu release gate, một DaemonSet privileged bị thay image có thể gây ảnh hưởng nhiều nodes trong một lần cập nhật.

### 11.2. CNI/CSI DaemonSet hỏng có thể làm cluster mất khả năng tự phục hồi

- CNI node component bị lỗi có thể làm Pod mới không có network hoặc existing Pod mất connectivity tùy plugin.
- CSI node plugin bị lỗi có thể ngăn gắn/unmount volumes, ảnh hưởng Stateful workloads.
- Một node agent lỗi có thể dùng nhiều CPU/memory, cạn disk hoặc gây node-not-ready.
- Rollback khó nếu networking/volume plugin cần thiết để pull/restart Pod đang bị hỏng.

Vì vậy khi thay component hệ thống, cần canary node pool, signed image digest, backup config/rollback path, access quản trị ngoài cluster và điều kiện availability trước rollout.

### 11.3. Release gate đề xuất

~~~text
Reviewed source and dependencies
   -> trusted builder + SBOM/CVE triage
   -> signed image digest + provenance
   -> DaemonSet template/host access review
   -> canary nodes with host/runtime monitoring
   -> verify node health, CNI/CSI metrics, logs and traffic
   -> gradual rollout, pause/rollback when failed
~~~

Chữ ký image không chứng minh `hostPath` và `privileged` trong manifest an toàn; cần hai loại phê duyệt độc lập.

### 11.4. Khác biệt kiến trúc CPU

Một DaemonSet có thể chạy cả `linux/amd64` và `linux/arm64`. Cần map OCI image index digest sang platform manifest digest và đối chiếu imageID thực ở từng node, tránh kết luận chỉ từ tag. Một digest thuộc index không nhất thiết trùng digest của platform-specific manifest.

## 12. Thành phần đặc quyền trong cluster: ai thật sự cần quyền gì?

### 12.1. Những nhóm thường gặp

| Nhóm thành phần | Vì sao có thể cần host access? | Điều cần kiểm tra |
|---|---|---|
| CNI node agent | Cấu hình routing, netfilter, interfaces, eBPF dataplane | Network capabilities, host mounts, node isolation |
| CSI node plugin | Quản lý node volume mounts, kubelet plugin registration | Runtime path, `mountPropagation`, host filesystems |
| Device plugin/GPU agent | Phát hiện và expose devices/hardware | Device nodes, plugin sockets và host privileges |
| Log collector | Đọc log files/node/container runtime events | Chỉ mount RO các log paths cần thiết, không lấy cả host root |
| Node metrics exporter | Đọc một phần `/proc`, `/sys`, host stats | Host PID/network visibility, metrics endpoint access |
| Security/runtime sensor | Quan sát syscall/eBPF/processes | Kernel capability/LSM, data privacy, integrity của sensor |
| Node problem detector | Đọc node logs/status, có thể tạo Events | API verbs/RBAC và host log scope |
| Control-plane static Pod | Khởi động API/scheduler/etcd trong mô hình kubeadm | Kubeconfigs, keys/certs, host networking và backups |

Không coi “system namespace”, “official vendor image” hoặc “DaemonSet mặc định” là chứng cứ đảm bảo an toàn. Node agents vẫn có thể có CVE, cấu hình quyền dư hoặc supply-chain compromise.

### 12.2. Phân biệt nhu cầu thực và đặc quyền tiện tay

- Log collector chỉ cần đọc log từ một thư mục: thử `hostPath:ro` đúng subtree hoặc log streaming interface, không cấp `hostPath:/`.
- Metrics collector có thể dùng API metrics hoặc limited `/proc` visibility mà không cần `CAP_SYS_ADMIN`.
- CNI/CSI có thể cần thao tác kernel/mounts thật sự: ghi danh sách **syscalls, capabilities, paths và socket APIs** cần, rồi review phiên bản.
- Node agent chỉ cần `get/list/watch` Nodes/Pods không nên nhận `cluster-admin`.
- Thành phần đặc quyền cần provenance, signed digest, controlled rollout và audit mạnh hơn app Pod thông thường.

## 13. Privileged container: giảm nhiều lớp bảo vệ cùng lúc

### 13.1. Không dùng mẫu sau để triển khai

~~~yaml
# ANTI-PATTERN minh họa, không phải cấu hình khuyến nghị.
securityContext:
  privileged: true
~~~

Privileged containers trên Linux thường được runtime cấp nhiều kernel capabilities và nới các biện pháp cô lập device/LSM/seccomp so với container bình thường. Rủi ro đặc biệt nghiêm trọng nếu đi cùng RW hostPath, host namespaces hoặc runtime sockets. Mức ảnh hưởng chính xác phụ thuộc kernel/runtime/user namespaces và các lớp bảo vệ khác; **không đồng nghĩa tự động toàn cluster compromise**, nhưng cần security approval ở mức cao.

### 13.2. Phân biệt những cờ hay bị đánh đồng

| Cờ | Ý nghĩa chủ yếu |
|---|---|
| `runAsUser: 0` | Process chạy UID 0 theo user namespace mapping |
| `privileged: true` | Nới quyền kernel/devices và runtime isolation ở mức cao hơn UID 0 |
| `allowPrivilegeEscalation: false` | Hạn chế một số cơ chế nâng quyền exec trong phạm vi hỗ trợ |
| `capabilities.drop: ["ALL"]` | Giảm Linux capabilities, không tự giới hạn hostPath hoặc socket APIs |
| `seccompProfile: RuntimeDefault` | Giới hạn syscalls theo profile của runtime |
| `readOnlyRootFilesystem: true` | Giảm ghi vào container rootfs, không tự làm host volumes readonly |

Nếu đã cấp `privileged: true`, đừng báo “an toàn vì đồng thời drop ALL/RuntimeDefault”: hiệu lực một số cờ có thể bị override/bỏ qua. Kiểm tra effective runtime configuration và policy.

### 13.3. Pod Security Standards

**Baseline và Restricted** cấm privileged container. Chúng hạn chế một số host namespaces, hostPath và cấu hình khác theo policy version. Với DaemonSet hệ thống cần exception, cô lập namespace/identity, gắn owner, allowlist paths/rights, tránh miễn trừ toàn cluster.

## 14. Host namespaces: network, process và IPC

~~~yaml
# Ví dụ RỦI RO để đánh giá, KHÔNG apply.
spec:
  hostNetwork: true
  hostPID: true
  hostIPC: true
~~~

| Cờ | Ranh giới được chia sẻ | Hệ quả |
|---|---|---|
| `hostNetwork` | Host network namespace, IP/ports/loopback | Tiếp cận node-local services, port collisions, firewall semantics khác |
| `hostPID` | Host process identifiers/listing theo quyền phù hợp | Process reconnaissance; có thể can thiệp processes nếu thêm quyền |
| `hostIPC` | Host IPC namespace | Tiếp cận IPC resources theo permissions |

Các cờ host namespace **không tự cấp CAP_SYS_ADMIN hoặc quyền root host**; tác động phải đánh giá cùng UID/user namespace, capabilities, seccomp/LSM và mounts. Nhưng chúng làm suy giảm vùng cô lập mặc định.

### 14.1. HostNetwork và NetworkPolicy

Kubernetes NetworkPolicy áp theo Pod/CNI network model. Với `hostNetwork`, cách CNI enforce policies có thể khác hoặc không đảm bảo như Pod network bình thường. Đừng kết luận default-deny NetworkPolicy tự chặn hostNetwork DaemonSet; cần CNI-specific host endpoint protections, host firewall và sandbox tests.

### 14.2. HostPort có thể mở bề mặt ingress trên mọi node

Một DaemonSet có `hostPort: 9100` cho metrics có thể khiến endpoint xuất hiện trên các node mà nó chạy, không chỉ ở một Service nội bộ. Nếu bind node interface/network policy cho phép, có thể tạo attack surface vượt yêu cầu. Ưu tiên cơ chế scrape nội bộ và authentication/TLS, kiểm tra IPv4/IPv6, node firewall và Service/Ingress paths.

## 15. HostPath, kubelet data và runtime sockets

### 15.1. HostPath là cầu nối trực tiếp tới node

`hostPath` mount một file/directory của node vào Pod. Những path như `/`, `/etc/kubernetes`, `/var/lib/kubelet` hoặc runtime directories có thể chứa cấu hình, credentials, data volumes và file điều khiển host nhạy cảm. Một mount `readOnly: true` có thể chặn ghi qua đường mount nhưng **không ngăn đọc/exfiltrate**.

### 15.2. Mẫu nguy hiểm phải bị policy phát hiện

~~~yaml
# TUYỆT ĐỐI KHÔNG TRIỂN KHAI.
apiVersion: v1
kind: Pod
metadata:
  name: unsafe-node-helper
  namespace: demo
spec:
  hostPID: true
  hostNetwork: true
  containers:
    - name: helper
      image: registry.example.invalid/team/helper:untrusted
      securityContext:
        privileged: true
      volumeMounts:
        - name: host-root
          mountPath: /host
  volumes:
    - name: host-root
      hostPath:
        path: /
        type: Directory
~~~

Đây là tổng hợp **privileged + host namespaces + RW host root + untrusted tag**. Một Pod như vậy có thể đặt node và workloads khác ở mức rủi ro rất cao; lab chỉ phân tích YAML, không chạy.

### 15.3. Những path/socket đáng cảnh giác

| Path hoặc endpoint | Tác động tiềm tàng |
|---|---|
| `/etc/kubernetes`, control-plane keys/kubeconfigs nếu có | Credential/trust root compromise |
| `/var/lib/kubelet` | Node-local workload storage, một số secrets/volumes/state |
| `/run/containerd/containerd.sock`, CRI-O sockets | Điều khiển container runtime qua API |
| `/var/run/docker.sock` trên node có Docker Engine | Docker daemon API authority |
| `/proc`, `/sys` | Kernel/process/host visibility và thao tác nhạy cảm nếu đủ quyền |
| `/dev` | Device access và attack surface của drivers |
| `/var/log` | Dữ liệu log, chứng cứ có thể nhạy cảm |
| CNI/CSI node plugin dirs/sockets | Network/storage agent communication and configuration |
| Root paths chứa mounted PVs | Cross-workload, cross-tenant data |

Không giả định những đường dẫn trên hiện diện trên mọi bản phân phối; phải inventory platform thực bằng quyền read-only.

### 15.4. Runtime socket `readOnly: true` không phải API read-only

UNIX domain socket là endpoint IPC. Gắn Docker/containerd socket vào container với mount `readOnly: true` **không chặn** client gửi các lệnh API làm thay đổi trạng thái daemon nếu client được phép connect. Với ứng dụng bình thường, loại bỏ socket mount; với node agents đặc biệt, review protocol/API verbs và quyền daemon, không chỉ mode `ro`.

### 15.5. Mount propagation

CSI node agents có thể cần `mountPropagation: Bidirectional` để truyền mount events từ container tới node. Chức năng này làm tăng rủi ro, thường đi kèm host access/capabilities mạnh. Không cấp cho log/metrics/app DaemonSet chỉ để “đỡ lỗi”, và không mount host root RW khi chỉ cần một thư mục được quản lý.

## 16. Linux capabilities, seccomp, LSM và node hardening

### 16.1. Bản đồ những quyền hay được cấp quá rộng

| Quyền/hệ thống | Công việc hợp lệ có thể cần | Tác động nếu cấp sai |
|---|---|---|
| `CAP_NET_ADMIN` | CNI routing, firewall, interface configuration | Thay network stack trong namespace có quyền |
| `CAP_SYS_ADMIN` | Một số mount/kernel operations | Bề mặt privileged kernel operations rất rộng |
| `CAP_NET_RAW` | Raw socket/network diagnostics | Gửi/nhận raw packets khi không cần |
| eBPF/perf-related capabilities | Runtime sensors hoặc network monitoring | Kernel tracing/data exposure, khả năng ảnh hưởng dataplane |
| Host PID | Node diagnostics | Quan sát host processes, kết hợp quyền khác có thể can thiệp |
| Read-only hostPath | Đọc logs/metrics | Lộ secrets hoặc data ngoài phạm vi |
| Read-write hostPath | CSI/host management operations | Host data tampering/persistence |
| Runtime socket | Trusted node component hiếm khi cần | Runtime control API và container/volume operations |

Những quyền này có semantics khác theo Linux kernel, user namespaces, runtime và CNI. Không khẳng định một capability luôn cho quyền host-wide khi process vẫn trong namespace bị giới hạn; phải kiểm tra **effective namespace + privilege + mounts**.

### 16.2. Quy trình cấp quyền theo nhu cầu thật

1. Ghi chính xác tác vụ kernel/host mà agent phải thực hiện.
2. Bắt đầu với non-root, drop capabilities, RuntimeDefault seccomp và không host mounts khi khả thi.
3. Bổ sung từng capability/path/host namespace đã có justification.
4. Thử trên node pool canary cùng kernel/runtime/LSM/CNI.
5. Ghi effective identity, blocked syscalls, SELinux/AppArmor denials và network/volume tests.
6. Kiểm tra nếu kết hợp quyền tạo đường nâng từ Pod lên node.
7. Giới hạn IAM/serviceaccount và Docker/CRI sockets riêng.
8. Version-control, review và kiểm tra định kỳ privileged exceptions.

**Không “sửa” Permission denied bằng `privileged: true` trước khi biết syscall/path nào bị từ chối.**

### 16.3. Node kernel vẫn được chia sẻ

Container image có chữ ký và seccomp đúng không đảm bảo kernel/driver/CRI không có vulnerability. Node hardening phải bao gồm OS patches, runtime version, secure bootstrap, giới hạn management access, verified agents, node attestations khi hỗ trợ, logging và secrets isolation.

### 16.4. Hạn chế node admin privileges

Khả năng tạo hoặc sửa một DaemonSet privileged qua API và khả năng sửa staticPodPath trên host đều có thể ảnh hưởng node. Cần quản lý **hai nguồn quyền**: Kubernetes RBAC/policy và host/cluster-management IAM/SSH/file permissions. Một nguồn được siết chặt không thể bù cho nguồn còn lại bị bỏ ngỏ.

## 17. ServiceAccount, Node identity và Kubernetes RBAC

### 17.1. Pod của DaemonSet có API identity

Một DaemonSet Pod có thể sử dụng ServiceAccount token để gọi Kubernetes API theo RBAC và token audience/expiry. Nếu không cần API, cân nhắc:

~~~yaml
# Mảnh Pod template, không phải resource hoàn chỉnh.
spec:
  serviceAccountName: node-observer
  automountServiceAccountToken: false
~~~

ServiceAccount phải tồn tại trong namespace và được bảo vệ. Tắt token tự gắn giúp giảm một đường API credential leak, **không làm hostPath/capabilities tự an toàn**.

### 17.2. Khi cần ClusterRole

Nhiều CNI/CSI/observability node agents cần `get/list/watch` Nodes, Pods hoặc resources cluster-scoped, nên có thể cần ClusterRole. Nhưng không đồng nghĩa cần `cluster-admin`. Kiểm kê từng API group/resource/verb, phân biệt read-only và write. Đặc biệt review những quyền như `secrets`, `pods/exec`, `nodes/proxy`, `create/update/patch` hoặc custom resources có khả năng điều khiển network/storage.

### 17.3. Kubelet không dùng Pod ServiceAccount làm node identity

Kubelet có authentication/authorization riêng với API server, thường dùng kubelet client identity/certificate. **Node authorizer** và **NodeRestriction** trong cluster được cấu hình đúng giúp hạn chế những API operations mà node identity có thể thực hiện (như chỉ truy cập các resources gắn với workloads chạy tại node trong phạm vi thiết kế).

**Điều quan trọng:** Kubelet/node compromise có thể cho attacker tiếp cận credentials và dữ liệu node-local; Node authorizer không biến host root thành một identity đáng tin bất biến. Không đưa kubelet identity vào application containers hoặc dùng kubelet credentials làm CI tokens.

### 17.4. RBAC qua API không kiểm soát filesystem host

Một DaemonSet có quyền hostPath RW hoặc runtime API socket có thể gây tác động rất lớn dù ServiceAccount gần như không có quyền API. Ngược lại, một Pod không có host access nhưng ServiceAccount có quyền cluster-admin có thể gây tổn hại qua Kubernetes API. Cần hạn chế **cả hai hướng**.

### 17.5. Cloud identity và metadata

Trên managed clusters, node agents có thể tiếp cận cloud IAM identities/metadata endpoints. Hạn chế workload identity hoặc node IAM role theo chức năng và kiểm tra metadata service protections. Không coi `automountServiceAccountToken: false` là cách tự chặn cloud credentials qua node metadata.

## 18. Pod Security Standards, Admission và ngoại lệ hệ thống

### 18.1. Các profile có ý nghĩa gì?

| Profile | Ý nghĩa thông thường | Tác động |
|---|---|---|
| **Privileged** | Ít giới hạn theo PSS | Chỉ dành trusted system contexts được quản trị chặt |
| **Baseline** | Chặn nhiều host/privileged cơ chế rủi ro | Không cho privileged, host namespaces, hostPath theo standards |
| **Restricted** | Mạnh hơn Baseline cho app workloads | Thêm giới hạn UID/capabilities/seccomp/privilege escalation theo version |

Pod Security Admission (PSA) hỗ trợ enforce, audit và warn theo namespace labels, với hành vi phụ thuộc policy version. Mẫu **minh họa, không áp vào namespace sản xuất**:

~~~yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~

`latest` thay đổi theo cluster version; với production, review version pinning và cách rollout policy khi nâng cấp. Đoạn YAML chỉ là mảnh metadata, không phải Namespace object đầy đủ.

### 18.2. Vì sao ngoại lệ là một phần của thiết kế?

CNI/CSI node agents thường cần đặc quyền mà PSS Baseline/Restricted không cho. Nếu cần exception:

1. Chỉ cho trusted system namespace/identity và exact agent type.
2. Hạn chế ai được create/update Pods/DaemonSets ở namespace đó.
3. Pin image digest, signer/provenance policy, registry allowlist và release approvals.
4. Giới hạn host paths, capabilities, host namespaces, node pool và priority.
5. Giữ runtime monitoring, audit và access review.
6. Xác định thời hạn cho ngoại lệ tạm thời, cách revoke và negative tests.

**Cảnh báo:** Một namespace được cho phép privileged rộng nhưng nhiều người có quyền tạo Pod là lỗ hổng chính sách. Namespace `kube-system` hoặc tên team “platform” không tự chứng minh tất cả containers trong đó đáng tin.

### 18.3. Các giới hạn của PSA

PSA không chứng minh image được ký, không kiểm tra root of trust cho registry, không đảm bảo ServiceAccount RBAC nhỏ nhất, không quan sát sự thay đổi file staticPodPath, và không tự loại bỏ Pods đã chạy khi policy được thắt chặt. Cần bổ sung image verification, policy-as-code, host integrity monitoring, CI controls và runtime review.

### 18.4. DaemonSet admission cần kiểm tra hai lớp

API admission có thể xét DaemonSet object, và Pod admission có thể xét Pods do controller tạo. Tùy policy engine, một rule nhắm Pod không nhất thiết được áp cho template của DaemonSet trước khi tạo; một rule nhắm DaemonSet lại không chắc đủ để bảo vệ Pods từ các controllers khác. **Thử đúng loại resource và effective Pods trong sandbox**, không chỉ dry-run một object rồi khẳng định mọi đường triển khai đã an toàn.

## 19. Thành phần control-plane: static Pod có giá trị đặc biệt

### 19.1. Kubeadm thường đặt những gì ở node?

~~~text
# Tên file thường gặp trong kubeadm control-plane nodes; chỉ để tham chiếu.
/etc/kubernetes/manifests/
  kube-apiserver.yaml
  kube-controller-manager.yaml
  kube-scheduler.yaml
  etcd.yaml              (nếu dùng stacked/local etcd)
~~~

Đây là ví dụ phổ biến, **không phải cam kết** cho Kubernetes distributions khác; nhiều managed services không phơi control-plane nodes. Kubelet theo dõi các manifests để duy trì những components này.

### 19.2. Đường truy cập host rất nhạy cảm

Control-plane static Pods có thể cần host networking, kubeconfigs, PKI material và etcd data paths theo topology. Nếu attacker sửa manifest hoặc image reference, họ có thể tìm cách đọc credentials, phá khả năng phục vụ API, thay kết nối tới etcd hoặc đưa code khác chạy cùng trust domain.

### 19.3. Duy trì tính sẵn sàng

Với control-plane node:

- Không tạo backup manifest ngay trong watched directory.
- Không chỉnh file để học cách kubelet phát hiện static Pod.
- Có bản sao offline được kiểm chứng, lịch sử version/change approvals và recovery procedure.
- Quản trị etcd backup/snapshot integrity và kiểm tra phục hồi.
- Đánh giá quorum/HA khi thay một control-plane member.
- Theo dõi kubelet logs, process/container imageIDs và node filesystem changes.

**Không dùng `kubectl delete pod kube-apiserver-*` để “restart cho sạch” như một kỹ thuật an toàn**; mirror Pod có thể được tạo lại, còn can thiệp sai vào control plane có thể gây outage.

### 19.4. Node compromise có thể vượt qua namespace quan sát

Một attacker ở node với đủ quyền host có thể thay source static manifests mà API audit không ghi đủ. Vì vậy log/telemetry cần được gửi ra nơi append-only hoặc có quyền truy cập tách khỏi node để giảm khả năng attacker sửa/xóa chứng cứ. Đây là một phần của threat model, không có nghĩa mọi host-level tampering đều được phát hiện nếu chỉ bật auditd/FIM mà không bảo vệ agent.

## 20. Kiểm kê static Pod và DaemonSet chỉ đọc

### 20.1. Xem DaemonSets và effective Pods qua API

Trên cluster được phép truy cập:

~~~bash
# Chỉ đọc; kết quả tùy RBAC và cluster.
kubectl get daemonsets --all-namespaces -o wide
kubectl -n kube-system get daemonsets -o yaml
kubectl -n kube-system get pods -o wide

# Chọn đúng tên từ inventory để xem spec/ownerReferences.
kubectl -n kube-system get pod <POD_NAME> -o yaml
~~~

**Không paste toàn bộ YAML chứa environment secrets/tokens vào ticket công khai.** Lệnh cuối có placeholder và chỉ dùng khi Pod thực sự tồn tại; Pod thuộc DaemonSet thường có `ownerReferences` trỏ tới DaemonSet, trong khi static/mirror Pods cần kiểm tra source annotations và kubelet.

### 20.2. Trường cần ghi trong inventory

~~~text
namespace / workload / owner
kind: static Pod | DaemonSet Pod | other
nodeName, eligible node pool, taints/tolerations
image digest: OCI index and actual imageID
hostNetwork / hostPID / hostIPC / hostPort
privileged / runAsUser / capabilities / seccomp / AppArmor / SELinux
hostPath source+target+readOnly / mountPropagation / devices / sockets
serviceAccountName / automountServiceAccountToken / RBAC bindings
admission policy / exception owner / policy version
resource limits / priority / rollout strategy
approved artifact provenance and last change
~~~

Không chỉ liệt kê container chính. Kiểm tra `initContainers`, `ephemeralContainers` nếu có, sidecars và mọi container trong Pod. Một init container đặc quyền có thể làm thay host trước khi application container non-root chạy.

### 20.3. Mirror Pod annotations và ownerReferences

Một static Pod mirror có thể được nhận diện qua annotations như `kubernetes.io/config.source`, `kubernetes.io/config.mirror` hoặc các metadata do kubelet tạo. Nhưng annotations/labels là dữ liệu cần kiểm tra nguồn, không dùng riêng tên Pod làm bằng chứng chính thức; nội dung phụ thuộc Kubernetes version/source mode và có thể không xuất hiện nếu API server không cập nhật được.

So sánh:

~~~text
DaemonSet Pod:
  API object + controller ownerReferences + controller desired state

Static Pod:
  Local kubelet configuration + manifest file + CRI running state
  (mirror Pod is only an API representation when available)
~~~

### 20.4. Host-side read-only checks khi có quyền

Trên **node sandbox**, chỉ với quyền host được cấp:

~~~bash
# Những lệnh này chỉ đọc và chỉ chạy khi đường dẫn thực sự được quản trị theo kubeadm.
sudo ls -la /etc/kubernetes/manifests
sudo stat /etc/kubernetes/manifests

# Xem actual kubelet configuration bằng quy trình platform được duyệt.
# Không sửa/kích hoạt static Pod và không dump private keys/kubeconfigs.
~~~

Không tự tìm/đọc nội dung PKI/Secret trên production nếu không thuộc nhiệm vụ. Host file hash/integrity monitoring nên do platform tool có ACL/audit và lưu evidence ngoài node.

### 20.5. Tại sao `kubectl get pod` chưa đủ?

Đối với static Pod, mirror object có thể không tồn tại khi API server down. Đối với DaemonSet, desired template có thể đã thay nhưng một số Pods trên node vẫn chạy revision cũ. Do đó cần so **API inventory + node runtime state + imageIDs + file provenance + admission/release history**.

## 21. Kiểm tra đặc quyền và quyền host không làm thay đổi cluster

### 21.1. Các kiểm tra read-only

~~~bash
# Chỉ đọc DaemonSet spec và các Pod trong namespace có quyền.
kubectl -n demo get daemonset lab-node-observer -o yaml
kubectl -n demo get pods -l app=lab-node-observer -o wide
kubectl -n demo describe daemonset lab-node-observer
~~~

Khi audit DaemonSet hệ thống, xem ít nhất:

- `spec.template.spec.hostNetwork`, `hostPID`, `hostIPC`.
- `spec.template.spec.containers[].securityContext.privileged` và `capabilities`.
- `spec.template.spec.volumes[].hostPath.path`, mount target và `readOnly`.
- `mountPropagation`, runtime sockets, device mounts.
- Node selectors, affinity, tolerations, priorities, updates.
- ServiceAccount/RBAC, projected tokens, secret references.
- Image reference và signer/provenance, `imagePullPolicy`.

### 21.2. Ví dụ policy evaluation record

~~~yaml
# Record minh họa, KHÔNG phải Kubernetes resource.
workload: node-logs
kind: DaemonSet
namespace: platform-observability
nodeScope: approved-worker-nodes
imageDigest: "sha256:<verified-digest>"
privileged: false
hostNetwork: false
hostPID: false
mounts:
  - source: /var/log/containers
    target: /host-logs
    readOnly: true
serviceAccountPermissions: ["get:pods"]
securityReview:
  decision: CONDITIONAL_ALLOW
  owner: observability-platform
  expiresAt: "<review-date>"
~~~

Record chỉ mô tả **policy intent**, không tự enforce host paths hoặc RBAC. Cần map sang admission/IaC/cluster config thực và kiểm thử hiệu lực.

### 21.3. Negative tests an toàn

Không cần tạo privileged Pod để chứng minh policy đúng. Dùng một **manifest bị cấm được đánh dấu là mẫu kiểm thử** và review admission/policy evaluator trên sandbox (có thể dùng dry-run nếu admission controller hỗ trợ). Expected result:

~~~text
App namespace:
  privileged=true           -> DENY
  hostPath=/                -> DENY
  hostNetwork=true          -> DENY unless exact approved exception
  unapproved runtime socket -> DENY

Approved system namespace:
  constrained CNI/CSI host privileges -> ALLOW only by reviewed policy
  unrelated user with create Pod      -> DENY via RBAC/admission
~~~

**Cần kiểm thử cả identity, namespace, workload kind và hiệu lực của webhook**. Một dry-run bị từ chối có thể do permission/syntax chứ không chứng minh policy thực sự chặn rủi ro; lưu reject reason và request ID.

### 21.4. Kiểm tra “trong Pod có cap nào?” là việc riêng

Kubernetes YAML là desired spec; effective Linux capabilities, namespace flags và seccomp behavior do runtime/kernel thực thi. Trong sandbox, có thể đọc container runtime status hoặc `/proc/self/status` từ một Pod thử không đặc quyền; không nâng quyền chỉ để kiểm tra production, và nhớ rootless/userns/LSM có thể thay semantics.

## 22. Drift và detection: API, kubelet và node filesystem

### 22.1. Những sự kiện cần giám sát

| Tín hiệu | Nguồn | Tại sao quan trọng? |
|---|---|---|
| New/changed DaemonSet spec | Kubernetes API audit/GitOps | Thêm image, toleration, hostPath hoặc privileges |
| DaemonSet Pod revision drift | Controller/Pod inventory | Còn node dùng image/config cũ |
| StaticPodPath file create/modify/delete | Host FIM/audit, config management | Kubelet có thể chạy Pod ngoài API admission |
| Kubelet config change | Host audit/reconciliation | Có thể đổi staticPodPath, runtime endpoints hoặc certs |
| Mirror Pod xuất hiện/biến mất | API/kubelet logs | Quan sát thay đổi, nhưng phải xác minh local source |
| Runtime container mới không có API owner tương ứng | Node/CRI runtime inventory | Có thể là static Pod, system container hoặc bất thường |
| New privileged/host namespaces | Admission/runtime inventory | Rủi ro Pod→host |
| Runtime socket/hostPath RW được mount mới | Pod specs/node inventory | Đường điều khiển host nhạy cảm |
| New cluster-wide RBAC grant | API audit/RBAC diff | Agent compromise có thể mở rộng impact |
| Node metadata/cloud IAM access bất thường | Cloud/host audit | Credential theft và lateral movement |

### 22.2. So sánh desired với effective state

~~~text
Desired DaemonSet:
  approved image digest A, privileged=false, /var/log/containers:ro

Effective Pod on Node C:
  image digest B, privileged=true, /var/lib/kubelet:rw

Result:
  SECURITY_DRIFT -> quarantine/reconcile/investigate
~~~

Đây là tình huống giả để minh họa quy tắc so sánh; nguyên nhân có thể do template đang rollout, Pod do actor khác tạo, node compromise hoặc inventory sai. Không tự kết luận attacker mà chưa đối chiếu ownerReferences, event timeline, CRI status và logs.

### 22.3. Static manifest hash catalog

Một node bootstrap/host configuration management có thể giữ danh sách hash của manifests **đã duyệt** và cảnh báo thay đổi. Đảm bảo catalog/hash có integrity và quyền quản trị **tách** khỏi compromised node; hash của file hiện tại do chính attacker gửi không đủ làm chứng cứ độc lập.

### 22.4. Phòng tránh audit blind spots

- API audit cho mọi thay đổi DaemonSets/Pods/RBAC/admission policies.
- Node-level file integrity audit cho staticPodPath/kubelet configuration.
- Runtime/CRI event logs, process/host audit và imageID inventory.
- Security logs gửi về kho hạn chế quyền ngoài node, timestamp đáng tin.
- Event correlation giữa GitOps deployment, image signing, API request và host changes.

**Không hứa rằng một hệ thống có đầy đủ khả năng phát hiện host root attacker nếu cùng attacker có quyền tắt agents.** Giảm quyền node, quản trị logs off-node và secure boot/attestation khi hỗ trợ.

## 23. Hardening static Pod và đặc quyền có kiểm soát

### 23.1. Bảo vệ staticPodPath

1. Đặt owner/ACL restrictive; app/workload users không được ghi.
2. Dùng configuration management/hardened node images và versioned manifests.
3. Không để backup/temp manifests trong watched directory.
4. Giám sát FIM/audit và kubelet config/version.
5. Chặn CI jobs/containers không tin cậy truy cập host path hoặc root runtime socket.
6. Bảo vệ management credentials, kubelet client certs và cloud node identity.
7. Có break-glass và plan rollback/quorum cho control-plane nodes.

### 23.2. Giảm đặc quyền DaemonSet hệ thống

1. Tách system agent khỏi application namespaces.
2. Pin signed images bằng digest, kiểm tra SBOM/CVE/provenance.
3. Chỉ cấp hostPath chính xác, RO khi agent chỉ đọc.
4. Chỉ dùng privileged/hostNetwork/hostPID và mount propagation nếu có yêu cầu có bằng chứng.
5. Giới hạn ServiceAccount verbs/resources, cloud IAM và secret visibility.
6. Đặt node selectors/affinity và tolerations phù hợp, tránh blanket tolerations.
7. Có Pod Security/admission restrictions và ngoại lệ nhỏ, versioned.
8. Canary rollout, pause/rollback, node health SLIs và runtime audit.

### 23.3. Nguyên tắc “two-key” cho thay đổi nguy hiểm

Đối với static control-plane manifests hoặc DaemonSet privileged có impact lớn, yêu cầu hai nhóm trách nhiệm: **review nội dung/source** và **phê duyệt thực thi/platform**. Bằng chứng có thể gồm change ticket, signed Git commit, CI policy gate, reviewer identities, test trên canary, backup và thời gian rollout.

**Không dùng approval để thay actual safeguards**: một người vẫn có thể bỏ qua GitOps nếu có quyền write host/kubelet API hoặc cluster-admin. Giảm khả năng bypass bằng IAM/host access và giám sát drift.

### 23.4. Những yếu tố phụ thuộc platform

- Managed Kubernetes: control plane có thể do cloud provider quản lý, một số agent host capabilities không hiển thị cho tenant.
- K3s/RKE2/OpenShift: control-plane components, manifests, node agents và security profiles có quy ước khác kubeadm.
- Windows nodes: Linux capabilities/seccomp/SELinux/host namespaces không áp tương tự.
- gVisor/Kata và sandboxed runtimes: threat boundary/host access có thể khác, nhưng không được coi là thay mọi RBAC/host security.

Kiểm tra tài liệu đúng distribution/version, không áp thẳng ví dụ kubeadm cho mọi cluster.

## 24. Tình huống 1: static Pod xuất hiện ngoài GitOps mà API audit không thấy yêu cầu tạo

### 24.1. Bối cảnh giả định

~~~text
09:00 Security thấy một runtime container mới trên control-plane node A.
09:05 kubectl thấy mirror Pod 'node-helper-node-a'.
09:10 Kubernetes API audit không có user create Pod tương ứng.
09:15 Node file integrity monitor phát hiện file mới dưới staticPodPath.
09:20 Phân tích thấy một actor host-level đã thay manifest.
~~~

**Giải thích:** Đường tạo static Pod là kubelet đọc local manifest. Nếu API hoạt động, mirror Pod có thể hiện trên API mà không có thao tác người dùng `create Pod` như Pod bình thường. Việc **không tìm thấy API request của user** không chứng minh không có thay đổi workload.

### 24.2. Các giả thuyết cần kiểm tra

1. Thay đổi hợp lệ từ config management/upgrade nhưng thiếu change record.
2. Backup file bị đặt trong watched directory và kubelet cố load như manifest.
3. Host account hoặc privileged Pod đã sửa source manifest trái phép.
4. Kubelet staticPodPath bị thay sang nơi khác.
5. Telemetry/API audit thiếu thời gian hoặc mirror Pod metadata bị hiểu sai.

Không kết luận attacker ngay khi thấy mirror Pod; phải đối chiếu host FIM, kubelet logs, runtime imageID, file owner/hash và change approvals.

### 24.3. Containment phù hợp

- Bảo toàn manifest/hash, host audit, kubelet/runtime logs và thời gian.
- Xác định quyền host nào bị xâm phạm, cô lập node và thu hồi credentials nếu cần.
- Không chỉnh control-plane manifest nóng khi chưa có quorum/rollback plan.
- Khôi phục approved manifest từ trust source độc lập theo quy trình platform.
- Kiểm tra toàn cluster các paths tương tự và Pod/runtime inventory.

**Không dùng duy nhất `kubectl delete pod`:** Mirror object có thể được kubelet tạo lại từ local source.

## 25. Tình huống 2: DaemonSet log collector bị nâng thành privileged

### 25.1. Bối cảnh giả định

Một DaemonSet thu log ở 50 nodes cần đọc `/var/log/containers`. Trước đây chỉ có:

~~~text
readOnly hostPath: /var/log/containers
hostPID: false
privileged: false
ServiceAccount: read-only subset
~~~

Một pull request vào Helm/chart hoặc GitOps values vô tình bật:

~~~yaml
# ANTI-PATTERN, không apply.
securityContext:
  privileged: true
volumes:
  - name: host
    hostPath:
      path: /
      type: Directory
~~~

### 25.2. Rủi ro

- Một app chỉ cần đọc log đã được mở host root và capabilities lớn.
- Nếu image collector chứa lỗ hổng hoặc credentials bị lộ, attacker có cơ hội tác động node.
- DaemonSet có thể tự rollout tới nhiều nodes và cả control-plane nếu tolerations rộng.
- Một rollback manifest sau đó không bảo đảm mọi node đã thoát khỏi exposure hoặc không có persistence.

### 25.3. Các bước giảm rủi ro

1. Chặn promotion/update khi policy nhận thấy `privileged` hoặc `hostPath:/` không được duyệt.
2. Nếu đã rollout, xác định các Pods/nodes thực sự nhận template mới, runtime imageIDs và thời điểm.
3. Cân nhắc contain affected agents và bảo vệ node availability/observability.
4. Khôi phục scoped RO mount, drop capabilities và image digest đáng tin; rollout có canary.
5. Audit node files, credentials và abnormal runtime activity trong exposure window.
6. Sửa GitOps/Helm pipeline để policy kiểm tra cả chart render output và actual Pod spec.

**Không đơn giản xóa DaemonSet monitoring toàn cluster** khi đây là security-critical sensor: phải có alternative telemetry/availability plan do incident commander phê duyệt.

## 26. Tình huống 3: DaemonSet system dùng ServiceAccount quá quyền

### 26.1. Bối cảnh

Một node exporter có host mounts khá hẹp nhưng ServiceAccount được gắn ClusterRoleBinding `cluster-admin` để “đọc đủ metrics”. Ứng dụng có một vulnerability cho phép đọc service account token.

**Nguy cơ:** Attacker không cần host escape để dùng token gọi Kubernetes API với quyền rất rộng nếu token còn hiệu lực và có đường mạng. Rủi ro qua API **độc lập** với mount/namespace privileges.

### 26.2. Giảm rủi ro

- Xác định metrics endpoint/API resources thực sự cần, giảm verbs.
- Tắt `automountServiceAccountToken` nếu app không gọi API.
- Với app cần API, sử dụng projected token với audience/TTL được quản lý theo nền tảng, ràng buộc workload identity.
- Không log token, tránh mount Kubernetes secrets không cần.
- Giám sát API audit theo ServiceAccount identity, rotate/revoke/disable theo incident response.
- Đánh giá cloud IAM/metadata endpoint song song.

### 26.3. Mẫu tư duy RBAC

~~~yaml
# Resource mẫu chỉ để tham khảo scope, phải review theo application requirements.
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: lab-node-observer-read
rules:
  - apiGroups: [""]
    resources: ["nodes"]
    verbs: ["get", "list", "watch"]
~~~

Chỉ có ClusterRole object **không tạo grant** đến Pod; cần một binding được phê duyệt nếu thật sự dùng, và tên role chỉ minh họa. Ngay cả `list/watch nodes` cũng có thể lộ metadata nhạy cảm; tránh cấp nếu observer không cần. Không áp vào production chỉ để học.

## 27. Runbook ứng phó sự cố node-level hoặc DaemonSet compromise

### 27.1. Các vai trò cần huy động

| Vai trò | Trách nhiệm |
|---|---|
| Incident commander | Quyết định severity, containment, availability, communications |
| Platform/Kubernetes admin | Node/drain/taint, admission policy, DaemonSet recovery |
| Node OS/security team | Host audit, file integrity, kubelet/staticPodPath, kernel/runtime |
| CI/Supply-chain team | Image provenance, signing, trusted rebuild, GitOps |
| CNI/CSI owner | Xác minh network/storage availability và node-agent rollout |
| IAM/Secrets team | Kubelet/ServiceAccount/cloud credentials, rotation/revocation |
| App/service owners | Exposure, data impact, customer-facing availability |

### 27.2. Thứ tự hành động tổng quát

1. **Phân loại nguồn:** Static Pod file, DaemonSet update, Pod trực tiếp, system controller hay runtime process ngoài quản lý?
2. **Xác định scope:** Node pool, labels/taints, image digests, DaemonSet revision, affected namespaces và runtime permissions.
3. **Bảo toàn chứng cứ:** API/host audit, static manifest hash, kubelet/CRI logs, admission events, registry image/signature records.
4. **Contain đường điều khiển:** Thu hồi compromised API/host/cloud credentials, tạm dừng GitOps/rollout/privileged release liên quan.
5. **Contain node:** Cordon/quarantine/isolate theo incident plan, đánh giá CNI/CSI/control-plane dependencies trước drain.
6. **Đánh giá đặc quyền:** HostPath RW, runtime sockets, host namespaces, caps, ServiceAccount grants, secret access.
7. **Đánh giá lateral movement:** Kubelet/node credentials, cloud metadata, PVs, network control plane, API changes.
8. **Khôi phục bằng nguồn tin:** Trusted node image/OS, verified static manifests hoặc DaemonSet image+template đã được phê duyệt.
9. **Triển khai có kiểm soát:** Canary/rolling changes, node health/readiness, Pod scheduling, PVC attach/network connectivity.
10. **Kiểm chứng:** Actual imageID, effective Pod spec/security contexts, host file integrity, API/RBAC changes, residual privileged components.
11. **Thu hồi ngoại lệ:** Break-glass grants/tokens/host access và review những node còn chưa xử lý.
12. **Hậu kiểm:** Root cause, security policy/rollout gaps, MTTR, alerting, revised access review.

### 27.3. Cẩn trọng với `kubectl drain`

DaemonSet Pods không được evict theo cách thông thường khi drain nodes. `kubectl drain` thường cần xử lý trường hợp DaemonSet Pods bằng option `--ignore-daemonsets` trong runbook phù hợp, nhưng **option đó không xóa DaemonSet Pods**. Static Pods/mirror Pods cũng có lifecycle đặc biệt và không được quản lý/evict như Pods thường.

Không xem lệnh drain là công cụ “xóa hết agent đáng ngờ” hoặc “khôi phục static Pod”. Trong tình huống CNI/CSI/control-plane incident, drain có thể phá khả năng phục hồi; làm theo plan được duyệt, không chạy lệnh tác động node trên production để học.

### 27.4. Break-glass với rủi ro cao

Nếu phải cấp quyền truy cập control-plane node hoặc cho phép DaemonSet privileged khẩn cấp:

- Đặt owner/approver và ticket.
- Ràng buộc danh tính, node pool/namespace, paths và TTL.
- Đảm bảo image digest/signer đã được xác minh.
- Ghi logs off-node và theo dõi actions.
- Lưu plan rollback/availability/quorum.
- Revoke sau sự cố, chạy negative tests.

Tránh `cluster-admin`/`privileged` không thời hạn để sửa một lỗi mạng/storage trong phút chốc.

### 27.5. Mẫu evidence record

~~~text
incident_id:         <internal-id>
observed_at:         <RFC3339 with timezone>
source_kind:         static-pod | daemonset | controller-pod | other
node/cluster:        <node, cluster identifier>
pod_uid/imageID:     <actual runtime values>
image_index_digest:  sha256:<if known>
platform_manifest:   sha256:<if known>
owner/approval:      <team, change ticket>
source_of_truth:     <file manifest hash or API object revision>
host_privileges:     <host namespaces, privileged, capabilities, mounts>
api_identity:        <ServiceAccount/Node identity if applicable>
admission_policy:    <version and exception>
impact:              <confirmed data/host/cluster effects>
evidence_uri:        <restricted forensic evidence store>
containment:         <actions, owner, timestamp>
runtime_verification:<node health, actual digest, policy result>
remaining_risk:      <approved exception or UNKNOWN>
~~~

Không lưu raw tokens, kubeconfigs/private cert keys, Kubernetes Secret data hoặc host filesystem sensitive contents trong báo cáo công khai.

## 28. Bài thực hành an toàn (lab A–O)

> **Phạm vi:** Mọi tên cluster, node, namespace, image, digest và incident dưới đây là giả định. Chỉ dùng sandbox được cấp quyền hoặc phân tích tabletop. Không tạo static Pod thật, không chỉnh `/etc/kubernetes/manifests`, không cấp `privileged`/`hostPath:/` trên cluster thật, không patch DaemonSet CNI/CSI và không xoá/drain node chỉ để làm lab. Những lệnh `kubectl get/describe/auth can-i` mang tính đọc/kiểm tra; phải tránh để lộ Secret contents trong logs/report.

### Lab A — Xác định nguồn quản lý Pod

Cho bốn workload:

~~~text
W1: /etc/kubernetes/manifests/kube-apiserver.yaml ở control-plane-a.
W2: DaemonSet node-metrics được tạo qua API trong namespace monitoring.
W3: Deployment orders-api có replicas=3.
W4: Pod mirror kube-apiserver-control-plane-a xuất hiện trong kube-system.
~~~

**Nhiệm vụ:**

1. Phân loại static Pod, mirror Pod, DaemonSet hoặc controller Pod.
2. Với từng workload, nêu source of truth và cơ chế rollout.
3. Các trường hợp nào chịu API admission trên nguồn create bình thường?
4. Nếu xóa mirror Pod W4, process W1 có tự ngừng không?
5. Nếu API server down, điều gì còn được kubelet duy trì?

**Đáp án:** W1 là static Pod do kubelet đọc local manifest; W4 là mirror object đại diện cho W1, không phải nguồn chạy. W2 theo DaemonSet controller, W3 theo Deployment/ReplicaSet controller qua API. Kubelet có thể duy trì W1 dù API server chưa sẵn sàng; xóa W4 không xóa source W1.

### Lab B — Đọc mirror Pod mà không đụng control plane

Nếu sandbox do người hướng dẫn quản lý có mirror Pod:

~~~bash
# Chỉ đọc, không edit/delete mirror hoặc local manifest.
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get pod <MIRROR_POD_NAME> -o yaml
~~~

**Yêu cầu:**

1. Tìm annotations cho biết file/static source khi có.
2. Ghi nodeName, Pod UID, image ref, container imageID, namespace.
3. Đối chiếu những gì API không thể cho biết chắc: actual local manifest hash, người sửa file, kubelet staticPodPath.
4. Vì sao API audit không nhất thiết có sự kiện do user `create pod`?

**Kết quả kỳ vọng:** Có bảng “API visible” và “host evidence required”. Nếu sandbox không có mirror Pod thì ghi `NOT_AVAILABLE`, không tạo static Pod mới để chứng minh.

### Lab C — Phân tích nguy cơ backup file trong staticPodPath

Operator đề xuất:

~~~text
/etc/kubernetes/manifests/kube-apiserver.yaml
/etc/kubernetes/manifests/kube-apiserver.yaml.backup
~~~

**Nhiệm vụ:** Giải thích tại sao để backup trong watched directory có thể gây lỗi, nêu nguồn kubelet cần đọc và viết quy trình quản trị backup/rollback an toàn.

**Đáp án định hướng:** Kubelet có thể xử lý các file không bắt đầu bằng dấu chấm mà không chỉ quan tâm `.yaml`, nên bản `.backup` có thể được parse như Pod manifest. Lưu backup ngoài staticPodPath, ghi hash, owner, approval và rollback control-plane quorum. Không thử tạo file thứ hai trên node đang chạy.

### Lab D — Kiểm tra DaemonSet template trên giấy

Dùng manifest `lab-node-observer` ở Mục 10.

**Nhiệm vụ:**

1. Ghi selector và Pod labels, giải thích vì sao phải match.
2. Tìm các cờ chứng minh Pod **không** yêu cầu host namespaces/hostPath.
3. Tìm RootFS RO, UID, seccomp, capability drop, API token option.
4. Nếu muốn chạy sandbox, những placeholder/preconditions nào phải thay?
5. Vì sao manifest DaemonSet không tự bảo vệ image khỏi bị đổi ở registry?

**Đáp án:** Selector match `app=lab-node-observer` với template label. Rootfs/seccomp/capabilities/ServiceAccount token được giới hạn. Trước triển khai cần image digest thật đã verify, namespace và RBAC/quotas/admission phù hợp. Image trust phải được xác thực độc lập.

### Lab E — So sánh hai cách đặt tolerations

~~~yaml
# Option 1 — chỉ tolerate taint của observability nodes.
tolerations:
  - key: dedicated
    operator: Equal
    value: observability
    effect: NoSchedule
~~~

~~~yaml
# Option 2 — tolerate mọi taint, chỉ để phân tích rủi ro.
tolerations:
  - operator: Exists
~~~

**Nhiệm vụ:** Giải thích Option 2 có thể mở node eligibility thế nào, tại sao tolerate taint không “chọn” một node, và vì sao phải tính cả tolerations DaemonSet controller tự thêm. Thiết kế negative test trên node pool không được duyệt bằng cách phân tích effective Pods và placements.

**Đáp án:** Option 1 hẹp hơn, nhưng cần selector/affinity để chọn đúng target. Option 2 mở scope rộng, có thể cho Pod chạy trên node đặc biệt nếu còn các điều kiện scheduling. Không dùng taints/tolerations làm biện pháp host isolation duy nhất.

### Lab F — Phân loại quyền một node agent

Một log collector có manifest:

~~~yaml
# Fragment giả lập để security review; không apply.
securityContext:
  privileged: true
volumeMounts:
  - name: logs
    mountPath: /host
volumes:
  - name: logs
    hostPath:
      path: /
~~~

**Nhiệm vụ:**

1. Liệt kê quyền thừa và blast radius trên một node.
2. Đề xuất mount `/var/log/containers` chỉ đọc theo nhu cầu thực (hoặc log API).
3. Nêu vì sao `privileged` không cần cho đọc file thông thường.
4. Nếu app vẫn không đọc được file do DAC/SELinux, cách debug an toàn là gì?
5. Nêu ảnh hưởng nếu manifest là DaemonSet chạy 100 nodes.

**Đáp án:** Gỡ privileged, hạn chế hostPath, dùng non-root và LSM/ACL phù hợp, cân nhắc log-agent riêng. Quyền thừa lan tới số nodes thực sự chạy DaemonSet; tuyệt đối không dùng chmod/chown toàn host root để sửa lỗi.

### Lab G — Kubernetes RBAC và quyền host là hai trục

Cho:

~~~text
Pod A: privileged=false, hostPath=none, ServiceAccount=cluster-admin.
Pod B: privileged=true, hostPath=/ (RW), ServiceAccount token disabled.
Pod C: privileged=false, hostPath=none, read-only SA, no host namespaces.
~~~

**Câu hỏi:**

1. A có rủi ro qua API gì dù không có host mounts?
2. B có thể tác động host dù không có Kubernetes API token không?
3. C đã “an toàn tuyệt đối” chưa? Còn image/CVE/network/secrets gì cần xét?
4. Hãy đề xuất risk reductions riêng cho A, B, C.

**Đáp án:** A có cluster-wide API authority; B có host privileges rất lớn độc lập API token; C giảm rủi ro nhưng vẫn cần supply-chain, runtime và networking controls. Tách RBAC và host permissions khi threat modeling.

### Lab H — Kiểm kê DaemonSets qua API, không làm thay đổi

Trên cluster được cấp quyền:

~~~bash
kubectl get daemonsets --all-namespaces -o wide
kubectl -n kube-system get daemonsets -o wide
kubectl -n kube-system get pods -o wide
~~~

**Yêu cầu:** Chọn một DaemonSet có quyền xem và ghi bảng:

~~~text
name/namespace
image ref and digest status
desired/current/ready/available Pods
nodeSelector/affinity/tolerations
hostNetwork/hostPID/hostIPC/hostPort
privileged/capabilities/seccomp
hostPaths/readOnly/runtime sockets
ServiceAccount name/RBAC owner
approval/change record (if accessible)
~~~

**Tiêu chí PASS:** Ghi từng trường **đã xác minh hoặc UNKNOWN**, không tự suy từ tên `kube-system`. Không copy Secret values, node private credentials hoặc full kubeconfigs vào báo cáo.

### Lab I — Admission negative tests không triển khai Pod nguy hiểm

Một tổ chức yêu cầu app namespace theo PSS Restricted và chặn hostPath/privileged.

**Yêu cầu:**

1. Soạn ba manifest **mẫu offline** với lần lượt `privileged=true`, `hostPath=/` và `hostNetwork=true`.
2. Dự đoán kết quả admission trong namespace `demo` có policy Restricted được enforce.
3. Dùng admission policy unit test hoặc `--dry-run=server` **trên sandbox được cấp quyền**, không tạo Pods thật; ghi reject reason.
4. Phân biệt kết quả syntax error/RBAC forbidden với Pod Security denial.
5. Giải thích vì sao negative tests qua API chưa chứng minh staticPodPath trên host được bảo vệ.

**Đáp án:** Cả ba loại cấu hình nguy hiểm phải bị policy Restricted thích hợp từ chối qua API. Tuy nhiên `--dry-run=server` và webhooks có version/sideEffects behavior riêng; test must ground rejection source. File static Pod là đường khác và cần host ACL/FIM.

### Lab J — Static Pod threat modeling: từ hostPath RW tới local manifest

Chuỗi giả định:

~~~text
Untrusted app Pod
  -> accidentally allowed hostPath RW on directory containing staticPodPath
  -> attacker could change local manifests
  -> kubelet may reconcile changed static Pod
  -> control plane/node access affected
~~~

**Nhiệm vụ:**

1. Xác định preconditions để chuỗi trên xảy ra; trường hợp nào chỉ có RO mount thì không đủ để ghi?
2. Chỉ ra tại sao Kubernetes API create Pod RBAC không phải gate trực tiếp.
3. Thiết kế host path controls và admission rule ngăn RW mount tới kubelet manifests.
4. Liệt kê evidence khi phát hiện file integrity drift.
5. Không thử chain thật: mô tả cách xác minh bằng test policy và FIM events giả lập.

**Gợi ý:** Quyền host write, kubelet watched source và runtime permissions là điểm nguy hiểm. Không phải mọi Pod thường có thể ghi staticPodPath; phải có misconfiguration/compromise thực để tạo đường đó.

### Lab K — CNI/CSI có quyền cao nhưng vẫn phải kiểm chứng

Cho hai agents:

~~~text
CNI agent: needs networking control for node interfaces.
CSI agent: needs node mount operations and kubelet registration.
~~~

**Yêu cầu:** Lập bảng cần/không cần `hostNetwork`, `hostPath`, `mountPropagation`, `CAP_NET_ADMIN`, `CAP_SYS_ADMIN`, `privileged`, ServiceAccount verbs và image trust; đánh dấu UNKNOWN nếu chưa xem driver docs.

**Đáp án định hướng:** CNI có thể cần network capabilities; CSI có thể cần mount propagation và kubelet plugin paths. Không cấp toàn bộ quyền “cho chắc”, không gán sẵn một danh sách capabilities áp cho mọi driver. Bổ sung canary rollout/rollback, node-level isolation và credential monitoring.

### Lab L — DaemonSet rollout và số node chịu ảnh hưởng

Cluster giả định có 20 worker nodes và 3 control-plane nodes. DaemonSet `node-agent` có selector cho mọi Linux nodes, toleration `operator: Exists`, image mới B chưa được xét kỹ và chiến lược RollingUpdate.

**Nhiệm vụ:**

1. Vì sao ba control-plane nodes có thể được xét tới?
2. Tính số **nodes tiềm năng**, phân biệt số eligible thực tế theo selectors/affinity/taints/resources.
3. `maxUnavailable: 1` giảm blast radius **tốc độ** nhưng có đảm bảo B an toàn không?
4. Viết canary/rollback gate và yêu cầu xác minh CNI/CSI/host health.
5. Nếu B chạy trên amd64/arm64, imageID audit phải làm gì?

**Đáp án:** 23 nodes là tập Linux giả định tối đa nếu mọi điều kiện phù hợp, không phải khẳng định số Pods đang chạy. Blanket toleration làm rộng eligibility. RollingUpdate chỉ hạn chế concurrency; supply-chain trust và canary functional/security verification mới kiểm tra nội dung.

### Lab M — Sự cố ServiceAccount của node agent

Security thấy một DaemonSet observer dùng `cluster-admin`, token bị in trong logs và có API requests bất thường từ principal ấy.

**Nhiệm vụ:**

1. Phân biệt API compromise với host/kernel compromise; có thể cùng xảy ra không?
2. Thiết kế containment token/RBAC và bảo vệ log evidence.
3. Kiểm tra các API changes nào trong exposure window?
4. Nếu agent không cần API, thiết kế lại với `automountServiceAccountToken: false`.
5. Nếu cần API, đề xuất từng verb/resource nhỏ nhất thay vì wildcard.

**Gợi ý:** Thu hồi/giảm ServiceAccount grants, kiểm tra expiry/rotation của token, audit API, cloud IAM và node runtime. Không coi đơn thuần restart DaemonSet là thu hồi mọi token bị lộ hoặc undo API changes.

### Lab N — Tabletop: giả mạo static Pod control plane

Timeline:

~~~text
08:00 Host FIM thấy file mới trong staticPodPath của Node A.
08:05 Kubelet logs ghi nhận local Pod source change.
08:10 Mirror Pod mới xuất hiện trong kube-system.
08:12 API audit không tìm thấy user create Pod.
08:20 Node runtime inventory phát hiện image digest không thuộc catalog.
08:30 SRE đề xuất xóa mirror Pod và khởi động lại mọi control-plane nodes.
~~~

**Nhiệm vụ theo vai:** Incident commander, Node OS owner, Kubernetes admin, SRE, PKI/etcd owner và CI supply-chain owner.

1. Nêu ba giả thuyết root cause.
2. Giữ file hash/manifests/logs/signature evidence thế nào mà không làm lộ certs?
3. Vì sao xóa mirror Pod không đủ containment?
4. Đánh giá quorum/etcd/API availability trước thao tác host.
5. Làm sao xác định image đã chạy, process privileges và host credentials bị truy cập?
6. Thiết kế khôi phục trusted manifests/node và quay lại desired state.
7. Đặt tiêu chí hoàn tất: no unauthorized static pods, integrity matches independent baseline, credentials rotated nếu cần, node health PASS.

**Đầu ra:** Timeline có certainty, threat paths, file drift evidence, action/approval log và recovery verification. Không thực hành sửa static manifests thật.

### Lab O — Thiết kế chính sách dành cho platform agents

Ba nhóm agent giả định:

~~~text
Team A: application metrics, no host access.
Team B: node log collector, needs a small RO host log directory.
Team C: CSI node plugin, may need host mount operations.
~~~

**Nhiệm vụ:**

1. Đặt namespace, image trust, ServiceAccount, RBAC và node pool cho từng nhóm.
2. Chỉ định Baseline/Restricted/exception thật cần, không mặc nhiên cho mọi system namespace privileged.
3. Đặt allowed hostPaths/capabilities/mountPropagation tối thiểu.
4. Thiết kế negative tests (unapproved privileged, wrong image signer, too-wide hostPath, cross-team create access).
5. Chọn release/rollout gates và điều kiện rollback.
6. Lập access review/audit và incident plan khi agent bị compromise.

**Đáp án định hướng:** Team A không cần host namespace/mounts, phù hợp restricted Pod profile; B dùng scoped RO path và non-root khi có thể; C cần exception được chủ sở hữu driver chứng minh, canary và node-level monitoring. Security control phải do runtime/API/host enforce thực, không chỉ viết YAML policy intent.

## 29. Những ngộ nhận thường gặp

| Ngộ nhận | Điều đúng cần kiểm tra |
|---|---|
| “Mọi Pod đều được tạo bởi API server.” | Static Pod do kubelet đọc local source; mirror object là bản đại diện API. |
| “Mirror Pod là Pod có thể sửa/xóa như Deployment Pod.” | Local manifest của kubelet vẫn là nguồn; xóa mirror không ngừng static Pod. |
| “Không có API audit create Pod thì không có Pod mới.” | Host staticPodPath change có thể tạo workload mà không có API request của user. |
| “Đặt file `.yaml.backup` trong staticPodPath chắc không ảnh hưởng.” | Kubelet có thể parse nhiều file trong watched directory không chỉ `.yaml`. |
| “Static Pod do scheduler chọn node.” | Nó gắn với node nơi kubelet đọc manifest. |
| “Static Pod có thể dùng ConfigMap/Secret/ServiceAccount API giống Pod thường.” | Static Pod có giới hạn, không dựa các API objects đó theo cách Pod API-managed. |
| “Tắt API server sẽ dừng mọi static Pods.” | Kubelet có thể tiếp tục duy trì local static Pods khi API không sẵn. |
| “PSA Restricted trong kube-system chắc chặn static Pod.” | Static Pod không đi qua API Pod create như workload thông thường. |
| “Host root không có RBAC create pods thì không khởi chạy được static Pod.” | Nếu host root sửa được kubelet static source, RBAC không phải gate trực tiếp. |
| “Không thấy mirror Pod nghĩa node không chạy static Pod.” | Mirror có thể chưa publish được khi API down; cần host/runtime inventory. |
| “Control plane ở mọi Kubernetes cluster đều là kubeadm static Pod.” | Managed/distros có mô hình khác; xác minh platform. |
| “DaemonSet tạo đúng một Pod trên mọi node dù node nào.” | Eligibility theo selectors, affinity, taints/tolerations, resources và controller behavior. |
| “Không khai báo tolerations nghĩa DaemonSet không có tolerations nào.” | DaemonSet controller có thể tự thêm một số tolerations. |
| “`operator: Exists` cho tất cả taints là an toàn.” | Mở rộng placement tới node special/control-plane khi điều kiện khác phù hợp. |
| “Taints/tolerations là firewall hoặc API authorization.” | Đây là cơ chế scheduling, không cô lập network hoặc host access. |
| “Node label bất kỳ là bằng chứng node thuộc security tier.” | Cần bảo vệ Node labels và kiểm tra NodeRestriction/trust policy. |
| “DaemonSet trong kube-system mặc định đáng tin.” | Namespace không chứng minh image integrity, RBAC hoặc privileges hợp lệ. |
| “DaemonSet chỉ cần update image là xong.” | Cần kiểm tra actual Pods trên từng node, CNI/CSI health và rollback. |
| “RollingUpdate maxUnavailable nhỏ làm image độc hại an toàn.” | Nó giới hạn concurrency, không verify nội dung/host permissions. |
| “OnDelete chắc an toàn hơn RollingUpdate.” | Có thể giữ old vulnerable Pods; cần quản trị rollout thực. |
| “CNI/CSI bắt buộc mọi container đều privileged.” | Quyền tối thiểu phụ thuộc driver/version, phải review từng component. |
| “Privileged và runAsUser=0 là cùng một quyền.” | Privileged mở nhiều kernel/device controls ngoài identity UID. |
| “Có cap-drop ALL dù privileged vẫn được bảo vệ đầy đủ.” | Runtime có thể nới/override các controls ở privileged mode. |
| “hostNetwork tự cấp CAP_NET_ADMIN và root.” | Host namespace và process capabilities/UID là những trục riêng. |
| “hostPID chỉ ảnh hưởng Kubernetes API permissions.” | Host PID namespace tăng process visibility dù RBAC hẹp. |
| “NetworkPolicy default-deny luôn chặn hostNetwork Pod.” | Tùy CNI/host endpoint semantics, cần kiểm thử. |
| “hostPort của DaemonSet chỉ mở trên một node.” | Có thể phơi cổng ở nhiều nodes khi agent chạy. |
| “HostPath RO bảo vệ dữ liệu host khỏi đọc trộm.” | RO chặn ghi qua mount, không cấm đọc/exfiltration. |
| “`hostPath.type: Directory` chứng minh directory an toàn.” | Type chỉ kiểm tra loại object; security scope phải được duyệt. |
| “Mount Docker/containerd socket RO chỉ cho xem trạng thái.” | Socket API vẫn có thể nhận lệnh có side effects nếu client được phép. |
| “`mountPropagation: Bidirectional` không tác động host.” | Có thể truyền mount events tới host; chỉ dùng khi có nhu cầu thật. |
| “Kubelet client cert giống ServiceAccount token của Pod.” | Node identity và workload API identity khác nhau. |
| “ServiceAccount hầu như không có quyền thì privileged hostPath cũng an toàn.” | Host control có thể nguy hiểm mà không cần API token. |
| “Không hostPath nên Pod cluster-admin không đáng ngại.” | Cluster-wide API access vẫn có thể gây tổn hại. |
| “Tắt `automountServiceAccountToken` tự chặn cloud metadata credentials.” | Cloud/node identity có đường khác, cần kiểm tra nền tảng. |
| “PSA tự kiểm tra chữ ký image và CVE.” | Cần signature/provenance/scan policy riêng. |
| “Một rule chặn Pod đủ bảo vệ mọi DaemonSet template.” | Phạm vi policy theo kind và admission stage phải được test. |
| “`kubectl drain` xóa mọi DaemonSet/static Pod.” | DaemonSet và static Pods có cơ chế đặc biệt, cần runbook riêng. |
| “Sau khi GitOps rollback DaemonSet, node chắc chắn sạch.” | Cần runtime imageID, host audit và đánh giá persistence. |
| “API audit là nguồn chứng cứ duy nhất cần thiết.” | Host FIM/kubelet/runtime logs rất quan trọng với static Pod và node compromise. |
| “Signed image chắc chắn không thể làm lộ host.” | Image trust và host privileges/mount config là hai kiểm soát độc lập. |

## 30. Checklist nghiệm thu và kiểm toán bảo mật

### 30.1. Static Pod và control-plane host

- [ ] Đã xác định Kubernetes distribution và thực tế có static Pods hay không.
- [ ] Nếu có static Pods, source `staticPodPath` và kubelet configuration được quản trị đúng node.
- [ ] Quyền sửa staticPodPath/kubelet config chỉ cấp cho authorized host/platform identities.
- [ ] Có FIM/audit cho manifest create/modify/delete và kubelet config drift.
- [ ] File backups/temp manifests không nằm trong directory kubelet theo dõi.
- [ ] Local manifests có version/hash/provenance độc lập và change approvals.
- [ ] Có cách kiểm tra kubelet/CRI trạng thái khi API/mirror Pod không sẵn sàng.
- [ ] Control-plane PKI/kubeconfigs/etcd paths không bị app workloads mount.
- [ ] Có HA/quorum/etcd backup/restore plan trước mọi đổi control-plane manifests.
- [ ] Có monitoring external-to-node cho host integrity và security logs.
- [ ] Không xem mirror Pod delete như phương pháp loại bỏ static workload.

### 30.2. DaemonSet và rollout

- [ ] Mỗi DaemonSet có owner, business purpose, node scope và expected Pods.
- [ ] Đã kiểm tra selectors, node affinity, tolerations (kể cả effective auto tolerations) và control-plane placement.
- [ ] Không cấp blanket `tolerations: [{operator: Exists}]` khi không có yêu cầu được duyệt.
- [ ] Image được pin theo digest, verify signature/provenance, SBOM/CVE triage.
- [ ] Release approval kiểm tra **cả image và Pod template security context**.
- [ ] Update strategy RollingUpdate/OnDelete có lý do, canary và rollback.
- [ ] Có health SLIs cho CNI/CSI/system agents trong rollout.
- [ ] Current/desired/ready Pods và runtime imageID được kiểm tra trên các nodes.
- [ ] Có inventory cross-architecture OCI index→platform manifests.
- [ ] Rollout không coi namespace/system chart như exemption vô hạn.

### 30.3. Privileges, namespaces và host mounts

- [ ] `privileged` chỉ tồn tại ở node agents được phê duyệt và đã có threat model.
- [ ] HostNetwork/hostPID/hostIPC/hostPort chỉ dùng khi có chức năng và review cụ thể.
- [ ] Không mount host root, kubelet state, PKI, runtime sockets nếu không cần.
- [ ] HostPath nguồn hẹp, readOnly cho người đọc, không dùng RW tùy tiện.
- [ ] Docker/containerd/CRI sockets không được expose cho unrelated workloads.
- [ ] Mount propagation, đặc biệt Bidirectional, chỉ cấp theo storage agent requirement.
- [ ] Capabilities được drop/allowlist theo workload; `CAP_SYS_ADMIN` và `CAP_NET_ADMIN` có justification.
- [ ] Non-root, seccomp RuntimeDefault, SELinux/AppArmor và readOnlyRootFilesystem được bật khi phù hợp.
- [ ] Không mặc định các cờ hardening có hiệu lực khi component đã privileged; kiểm tra effective runtime.
- [ ] Node OS/kernel/runtime patches, access control và secure bootstrap được quản lý.

### 30.4. Kubernetes API, RBAC, admission và credentials

- [ ] Workload không cần API token đặt `automountServiceAccountToken: false` khi phù hợp.
- [ ] DaemonSet ServiceAccount RBAC chỉ có resource/verbs cần, không mặc định cluster-admin.
- [ ] Quyền tạo/update DaemonSet/Pods ở privileged system namespace được hạn chế.
- [ ] ClusterRole/ClusterRoleBinding và cloud IAM của node agents được kiểm toán.
- [ ] Node authorizer/NodeRestriction policies được kiểm tra theo setup thực.
- [ ] Pod Security Baseline/Restricted được enforce đúng app namespace.
- [ ] Exceptions cho CNI/CSI/host agents có owner, namespace, node scope và periodic review.
- [ ] Admission tests áp đúng DaemonSet templates và Pod resources, không chỉ một loại.
- [ ] Có negative tests chặn privileged/hostPath/hostNetwork ngoài phạm vi và identity không hợp lệ.
- [ ] API audit bao phủ cập nhật workloads, RBAC, admission policy và ServiceAccounts.
- [ ] Cloud node metadata/workload identity paths được review để tránh credential theft.

### 30.5. Phát hiện drift, sự cố và recovery

- [ ] Có desired inventory cho staticPodPath manifests và API-managed DaemonSets.
- [ ] Có runtime inventory trên node và đối chiếu Pod UID/imageID/container privileges.
- [ ] Phân biệt mirror Pod lifecycle với local kubelet source khi điều tra.
- [ ] Cảnh báo DaemonSet unexpected image/privileged/mount/ServiceAccount changes.
- [ ] Cảnh báo staticPodPath drift và kubelet config unexpected changes.
- [ ] Logs được giữ ngoài compromised node khi cần để tránh evidence tampering.
- [ ] Incident plan có owner cho node OS, CNI, CSI, PKI, API, etcd và app.
- [ ] Biết giới hạn của cordon/drain với DaemonSet/static Pod; không chạy đại trà.
- [ ] Có quy trình thu hồi compromised API/host/cloud credentials và rotation.
- [ ] Có phương án trusted node rebuild hoặc restore static manifests/DaemonSet images.
- [ ] CNI/CSI availability, Pod scheduling, storage attachment và cluster health được verify sau recovery.
- [ ] Chỉ đóng incident khi affected nodes/runtimes đã được kiểm chứng, residual exceptions có thời hạn.
- [ ] Postmortem ghi root cause, control gaps, SLI, corrective actions và owner/deadline.

## 31. Tổng kết

**Static Pod, DaemonSet và thành phần đặc quyền là những công cụ cần thiết nhưng đặc biệt nhạy cảm tại ranh giới Kubernetes và host.**

1. **Static Pod:** Kubelet trực tiếp quản lý qua node-local source. Mirror Pod chỉ để quan sát khi API sẵn sàng; API RBAC/Pod admission không thay host file integrity và kubelet configuration protection.
2. **DaemonSet:** Là controller qua API, có thể phân phối Pod tới mọi node phù hợp. Image hoặc template đặc quyền bị compromise có thể tạo cluster-wide blast radius; placement, image trust, rollout và node health đều phải được quản lý.
3. **Privileged/host capabilities:** `privileged`, host namespaces, hostPath và runtime sockets mở ra đường tiếp cận kernel/node. Mỗi quyền cần justification, giới hạn và kiểm chứng; không cấp theo thói quen hoặc chỉ vì Pod thuộc `kube-system`.
4. **Kubernetes API và host control là hai đường quyền khác nhau:** ServiceAccount RBAC hẹp không làm hostPath RW an toàn; thiếu API create Pod permission không chặn actor đã có host write tới staticPodPath.
5. **Admission phải khớp đường triển khai:** PSS/PSA/Policy engines bảo vệ requests qua API theo phạm vi. Static source cần host audit/FIM, còn system exceptions cần quản trị được.
6. **Bảo vệ node agents:** CNI/CSI/security/log agents cần image digest đã verify, host mount hẹp, caps tối thiểu, API/IAM hẹp, canary rollout và monitoring.
7. **Kiểm chứng nhiều nguồn:** Kết hợp API inventory, effective DaemonSet Pod specs, kubelet/static manifest state, node runtime imageIDs, logs và admission/audit.
8. **Ứng phó có kiểm soát:** Không xóa mirror Pod/drain cả cluster để “xử lý nhanh”; bảo toàn chứng cứ, đánh giá CNI/CSI/etcd availability, khôi phục trusted manifests/images/node và xác nhận runtime không còn rủi ro.

Trong **DEVSECOPS_CONTAINER_SECURITY**, câu hỏi kiểm toán quan trọng nhất không chỉ là *“Pod này có chạy trong Kubernetes không?”*, mà là **“Ai thực sự có quyền tạo hoặc thay workload này, nó chạy ở những node nào, có thể tác động tới host/cluster đến mức nào và ta đã chứng minh các đường đặc quyền ngoài mục đích được chặn chưa?”**

## Tài liệu tham khảo chính thức

1. [Kubernetes — Create Static Pods](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/): kubelet staticPodPath, mirror Pod và giới hạn của static Pod.
2. [Kubernetes — DaemonSet](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/): controller, scheduling, tolerations, cập nhật DaemonSet.
3. [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/): Pod lifecycle và container grouping.
4. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted và các host privilege restrictions.
5. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): admission modes, versioning và namespace policy.
6. [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): runAsUser, capabilities, seccomp, readOnlyRootFilesystem.
7. [Kubernetes — Linux Kernel Security Constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/): Linux capabilities, LSM, seccomp và container isolation.
8. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): roles, verbs, ServiceAccount permissions.
9. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identity, projected tokens và API access.
10. [Kubernetes — Node Authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/): Node authorizer và kubelet identity.
11. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): NodeRestriction và API admission flow.
12. [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/): placement, special taints và limitations.
13. [Kubernetes — Assign Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): selectors/affinity/node labels.
14. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image digests, pull behavior và runtime verification.
15. [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): hostPath, mount propagation và volume semantics.
16. [Kubernetes — Kubelet Configuration](https://kubernetes.io/docs/reference/config-api/kubelet-config.v1beta1/): staticPodPath và cấu hình kubelet theo version.
17. [Kubernetes — kubeadm Implementation Details](https://kubernetes.io/docs/reference/setup-tools/kubeadm/implementation-details/): control-plane static Pod manifests trong kubeadm.
18. [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/): DaemonSet/static Pod caveats khi drain.
19. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container isolation, privileged workloads và host protection.
20. [SLSA](https://slsa.dev/): supply-chain provenance và builder trust khi phát hành node agents.
21. [Sigstore Documentation](https://docs.sigstore.dev/): ký và xác minh image theo digest/identity.

> **Giới hạn áp dụng:** Static Pod paths, kubelet config, control-plane architecture, admission semantics, Linux capabilities, node identities và CNI/CSI DaemonSet privileges phụ thuộc Kubernetes version/distribution/OS/managed service. Các đường dẫn, manifest YAML, image digests và tình huống trong bài là minh họa học tập; không phải cấu hình có thể áp dụng trực tiếp cho mọi cluster. Trước khi thay system DaemonSet hoặc static manifests, đối chiếu tài liệu đúng platform, chuẩn bị rollback/quorum plan và chỉ thực hiện trên môi trường được phép. **Không tạo static Pod, sửa kubelet file, deploy privileged DaemonSet hoặc drain node production để kiểm thử kiến thức của bài này.**
