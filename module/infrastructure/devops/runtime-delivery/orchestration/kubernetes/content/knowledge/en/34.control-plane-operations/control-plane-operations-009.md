# Đánh giá trách nhiệm vận hành còn lại khi dùng managed Kubernetes

> **Chương:** Vận hành control plane
>
> **Phạm vi:** Đánh giá mô hình phân chia trách nhiệm khi triển khai Kubernetes trên dịch vụ managed của nhà cung cấp cloud. Trọng tâm là trách nhiệm của đội platform, bảo mật và đội ứng dụng đối với API Kubernetes, cấu hình cluster, node, Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC, autoscaling, observability, nâng cấp và khôi phục sự cố theo nguyên tắc trạng thái mong muốn.

## 1. Managed Kubernetes giảm phần việc nào, giữ lại phần việc nào?

Khi tự vận hành Kubernetes, một tổ chức thường phải cài đặt, duy trì và bảo vệ nhiều thành phần của **control plane**: API server, etcd, scheduler, controller-manager, chứng chỉ, cấu hình HA, quy trình cập nhật phiên bản và khôi phục thành phần quản lý cluster.

Với **managed Kubernetes**, nhà cung cấp nhận vận hành một phần hoặc phần lớn control plane. Các ví dụ phổ biến gồm dịch vụ Kubernetes được quản lý trên các nền tảng cloud; **cam kết và phạm vi thực tế tùy nhà cung cấp, phiên bản, loại cluster và chế độ vận hành**. Việc control plane do nhà cung cấp quản lý không tự động làm cho workload, dữ liệu hoặc toàn hệ thống có khả dụng và bảo mật theo yêu cầu doanh nghiệp.

Hai tình huống minh họa:

- **API server của cluster sẵn sàng**, nhưng Deployment checkout có các Pod liên tục **OOMKilled**, hoặc Service không có EndpointSlice khỏe. Nhà cung cấp có thể hoàn thành nghĩa vụ control plane, trong khi người dùng vẫn không đặt được hàng.
- **Ứng dụng đang phục vụ trên các Pod hiện hữu**, nhưng Kubernetes API tạm không thể truy cập. Một số request ứng dụng có thể vẫn thành công qua datapath hiện hữu, song thay đổi Deployment, scheduling Pod mới, nhiều thao tác của controller và quy trình tự phục hồi có thể bị ảnh hưởng.

**Kết luận vận hành:** phải phân biệt **khả dụng của API/control plane**, **khả dụng của hạ tầng thực thi workload** và **chất lượng dịch vụ mà người dùng nhận được**. Đây là ba nhóm SLI khác nhau; không nhóm nào bảo đảm hoàn toàn hai nhóm còn lại.

### Sơ đồ trách nhiệm

~~~mermaid
flowchart TB
    P["Nhà cung cấp managed Kubernetes"] --> CP["Control plane được quản lý<br/>API server, etcd và control-plane components"]
    C["Đội platform / cluster owner"] --> CFG["Cluster configuration, phiên bản, node pools,<br/>identity, add-ons, policies, capacity"]
    S["Đội security"] --> SEC["Access review, security baselines,<br/>key management, audit và ứng phó"]
    A["Đội ứng dụng"] --> W["Images, Pods, Deployments, Services,<br/>probes, SLO, dữ liệu và runbooks"]
    CP --> K["Kubernetes API / desired state"]
    CFG --> K
    SEC --> K
    K --> DP["Data plane: node, runtime, CNI, CSI"]
    W --> DP
    DP --> U["Dịch vụ người dùng"]
~~~

Sơ đồ biểu diễn trách nhiệm **logic**, không có nghĩa nhà cung cấp không vận hành data plane trong mọi mô hình. Một số dịch vụ quản lý cả worker nodes hoặc hạn chế cách người dùng cấu hình hạ tầng. Vì vậy phải kiểm tra **sản phẩm và chế độ cluster cụ thể** trước khi chốt quyền sở hữu.

## 2. Các mô hình managed Kubernetes và vì sao không có một ma trận chung

Tên “managed Kubernetes” bao phủ nhiều mức độ quản lý:

| Mô hình | Nhà cung cấp thường vận hành | Đội dùng cluster vẫn phải xác định |
| --- | --- | --- |
| **Managed control plane + worker node do khách hàng quản lý** | Control plane, dịch vụ API và các thành phần điều khiển theo hợp đồng | Node OS, runtime, patch/lifecycle, node pool, Kubernetes add-ons, workload, network và storage |
| **Managed control plane + managed node group/pool** | Control plane và một phần quy trình provision/replace/upgrade node | Chính sách nâng cấp, capacity, node configuration được phép, workloads, quotas, disruption, bảo mật |
| **Autopilot/automatic/serverless Pod mode** | Nhiều phần node provisioning, placement hoặc runtime mà khách hàng không trực tiếp truy cập | Resource requests, cấu hình Pod, image, quyền, workload health, network/data, cost, SLO và giới hạn sản phẩm |
| **Cluster được triển khai qua nền tảng nội bộ** | Đội platform nội bộ đứng giữa nhà cung cấp và nhóm ứng dụng | Ranh giới support/platform ownership, manifest, CI/CD, alert routing, backup và quy trình escalation |

**Khác nhau giữa “managed” và “fully automatic”:** một node pool do dịch vụ managed quản lý có thể vẫn đòi hỏi đội khách hàng chọn thời điểm nâng cấp, cấu hình node image hoặc thiết lập bảo trì. Ngược lại, chế độ tự động có thể che khuất node và không cho thực thi các lệnh host-level. Không chuyển nguyên xi runbook node tự quản sang chế độ không cho truy cập node.

### Câu hỏi bắt buộc khi chọn một dịch vụ

1. Ai sở hữu, vá lỗi và giám sát **control plane**, bao gồm etcd, scheduler và API server?
2. Ai chọn **Kubernetes minor version** và phê duyệt thời điểm nâng cấp? Khi nào nhà cung cấp có thể tự nâng cấp hoặc dừng hỗ trợ?
3. Ai triển khai, nâng cấp và debug **CNI, CSI, CoreDNS, metrics-server, ingress controller, admission controllers**?
4. Ai quản lý **node OS/image, runtime, cấu hình kubelet, IP capacity và node autoscaling**?
5. Ai cấu hình **cloud IAM, Kubernetes RBAC, pod/workload identity, network policies, secrets và encryption keys**?
6. Ai sao lưu và kiểm thử khôi phục **Kubernetes object state, application data, PV/PVC và dịch vụ phụ thuộc**?
7. Nhà cung cấp cung cấp **log/metric/audit** nào, trong thời hạn bao lâu, ai có quyền đọc và ai phải bật/định tuyến?
8. Khi API lỗi, Pod Pending hoặc vùng sẵn sàng bị mất, **đội nào nhận page đầu tiên, đội nào có quyền sửa, khi nào escalation tới support provider**?

Nếu câu trả lời chưa rõ, một dự án chưa hoàn thành việc đánh giá trách nhiệm vận hành dù cụm Kubernetes đã tạo thành công.

## 3. Ma trận trách nhiệm thực tế

Các ký hiệu bên dưới chỉ là cách phân công **đề xuất để bắt đầu thảo luận**:

- **NCC:** nhà cung cấp managed Kubernetes.
- **Platform:** đội vận hành hạ tầng/cluster phía khách hàng.
- **Security:** đội quản trị bảo mật và danh tính.
- **App:** đội phát triển/vận hành dịch vụ.

Không dùng bảng này thay cho **hợp đồng dịch vụ, tài liệu chính thức của sản phẩm hoặc quy trình nội bộ**. Với từng dòng, cần điền **người chịu trách nhiệm cuối cùng, người thực hiện, bằng chứng kiểm tra và đường escalations**.

| Hoạt động | Phần nhà cung cấp thường đảm nhận | Phần khách hàng phải sở hữu hoặc xác nhận |
| --- | --- | --- |
| API server/etcd control plane | Vận hành HA, patch, giám sát và khắc phục nền tảng theo cam kết | Chọn cấu hình/endpoint, giám sát từ góc nhìn người dùng, lập đường support; quản lý yêu cầu truy cập API |
| Scheduler/controller-manager | Chạy và duy trì các thành phần được quản lý | Khai báo requests, affinity, taints, topology, replica và controller của ứng dụng |
| Kubernetes version | Công bố lịch hỗ trợ, cung cấp cơ chế upgrade và xử lý thành phần do provider quản lý | Lập kế hoạch nâng cấp, kiểm tra API deprecation, add-on và application compatibility |
| Node pools và runtime | Có thể provision, thay và vá node trong managed node mode | Cấu hình capacity, maintenance windows, labels/taints, budgets, quan sát sự cố node theo mô hình |
| CNI / cloud networking | Cung cấp integration nền tảng và có thể quản lý một số addon | Thiết kế subnet/IP, routing, egress, firewall, NetworkPolicy, private access và quota |
| CSI / persistent storage | Cung cấp disk/file/object service, driver hoặc addon theo gói | StorageClass, PVC, permissions, topology, mã hóa, snapshots, backup dữ liệu và failover |
| IAM và Kubernetes RBAC | Xác thực nền tảng và dịch vụ identity cloud được cung cấp | Ánh xạ người dùng/nhóm, role bindings, least privilege, access review, thu hồi quyền |
| Secrets / keys | Có thể cung cấp KMS, encryption-at-rest và tích hợp | Phân loại secrets, policy truy cập, luân chuyển key/credential, secret distribution, dữ liệu trong app |
| Workload | Cung cấp môi trường điều phối đã công bố | Image, manifest, probes, resources, autoscaling, rollout, patch, SLO, dependency |
| Backup/DR | Có thể đảm bảo khôi phục nội bộ control plane như một phần dịch vụ | Thiết kế và thử backup/restore dữ liệu ứng dụng, Kubernetes objects, cấu hình GitOps và DR |
| Observability | Cung cấp một phần logs/metrics/API hoặc tích hợp | Bật thu thập, lưu giữ, dashboard, alert, tracing, runbook và phản ứng |
| Incident | Khắc phục lỗi của phần managed, cung cấp support | Triage, đánh giá tác động, mitigation workload, cung cấp chứng cứ và phối hợp |

Từ bảng tổng quát, hãy tạo **RACI riêng** cho cluster thật: **Responsible** (người làm), **Accountable** (người chịu trách nhiệm), **Consulted** (người tư vấn), **Informed** (người cần biết). Một hoạt động phải có **Accountable** rõ ràng; việc “nhà cung cấp hỗ trợ” không tự biến họ thành người chịu trách nhiệm cho SLO ứng dụng.

### Ví dụ RACI rút gọn cho checkout-api

| Quyết định / hành động | NCC | Platform | Security | App |
| --- | --- | --- | --- | --- |
| Chọn thời điểm nâng cấp Kubernetes trong phạm vi cho phép | Consulted | **Accountable / Responsible** | Consulted | Consulted |
| Kiểm tra CRD, webhook, API manifest trước nâng cấp | Informed | **Accountable** | Consulted | **Responsible** phần ứng dụng |
| Quyền người dùng cluster và quyền Pod gọi cloud API | Informed | Responsible cấu hình nền tảng | **Accountable** chính sách | Consulted |
| Khắc phục Pod OOMKilled do code hoặc resource sizing | Informed | Consulted về capacity | Informed | **Accountable / Responsible** |
| API server managed outage | **Responsible** phần provider | **Accountable** điều phối incident phía khách hàng | Informed | Responsible kiểm tra ảnh hưởng dịch vụ |
| Backup dữ liệu checkout database | Tùy dịch vụ DB | Consulted hạ tầng | Consulted policy | **Accountable** dữ liệu và phục hồi |

RACI trên là **mẫu minh họa**, cần điều chỉnh theo tổ chức. “Accountable điều phối incident phía khách hàng” không có nghĩa khách hàng có quyền sửa control plane của provider. Với support ticket, lưu **ID vụ việc, thời điểm escalation và tình trạng cam kết**.

## 4. Trách nhiệm về định danh, RBAC và bảo mật cluster

Managed control plane không quyết định giúp ai có quyền thay đổi Deployment, đọc Secret, tạo ClusterRoleBinding hoặc truy cập private registry. Các quyết định đó cần chính sách rõ ràng từ đội sử dụng cluster.

### Các lớp quyền khác nhau

1. **Cloud IAM:** ai có thể tạo/xóa cluster, đổi node pool, xem log, gọi API nhà cung cấp hoặc lấy thông tin endpoint.
2. **Xác thực Kubernetes API:** danh tính người dùng/service gọi API được xác minh thông qua cấu hình managed cluster.
3. **Kubernetes RBAC:** danh tính sau xác thực được phép thao tác trên API resources nào, trong namespace nào.
4. **Workload identity:** Pod/ServiceAccount lấy quyền truy cập cloud API bằng cơ chế được nền tảng hỗ trợ.
5. **Network/data access:** dù có RBAC, ứng dụng còn phải chịu NetworkPolicy, firewall, database credentials và quyền filesystem/storage.

**Đừng đồng nhất Cloud IAM với Kubernetes RBAC.** Có quyền xem cluster trong cloud console không đồng nghĩa có quyền đọc mọi Secret qua API. Ngược lại, role binding rộng trong Kubernetes có thể cho phép tác động nghiêm trọng ngay cả khi người đó không có quyền quản trị hạ tầng cloud.

### Nguyên tắc tối thiểu

- Không cấp mặc định **cluster-admin** cho tất cả developer hoặc pipeline.
- Dùng **role binding theo nhóm và namespace**, review định kỳ và bỏ quyền không còn cần.
- Phân tách tài khoản người dùng, controller automation và workload ServiceAccount.
- Sử dụng workload identity hoặc short-lived credentials theo khả năng platform; hạn chế khóa cloud dài hạn nhúng trong Secret.
- Bảo vệ Kubernetes Secrets bằng **RBAC, encryption at rest và kiểm soát nguồn truy cập**. Secret dạng Kubernetes không nên được coi là mã hóa đầu cuối mặc định cho ứng dụng; base64 trong YAML không phải mã hóa.
- Thiết lập **audit log** cho thao tác nhạy cảm theo nhu cầu và chính sách retention; quyền xem audit log cũng cần kiểm soát.
- Rà soát **admission policies**, Pod Security Admission hoặc hệ thống policy engine nếu có; không ngầm hiểu provider đã bật mọi chính sách.

Ví dụ kiểm tra quyền từ kubeconfig hiện tại:

~~~bash
kubectl auth can-i get deployments -n shop
kubectl auth can-i update deployments -n shop
kubectl auth can-i get secrets -n shop
kubectl auth can-i create clusterrolebindings
~~~

Các lệnh này là **truy vấn đánh giá quyền**, không tự thực hiện thao tác thay đổi resource. Kết quả chỉ áp dụng cho **danh tính/context hiện tại**, không chứng minh rằng mọi người dùng khác đều có cùng quyền.

Ví dụ ServiceAccount cho một Pod không cần gọi Kubernetes API:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-api
  namespace: shop
automountServiceAccountToken: false
~~~

Cấu hình này giảm việc tự gắn Kubernetes API token vào Pod sử dụng ServiceAccount đó nếu không có override tương ứng. Nó không thay thế NetworkPolicy, cloud IAM, registry credentials hay kiểm soát Secret. Nếu ứng dụng cần token để gọi API Kubernetes, phải cấp lại theo quyền tối thiểu và cơ chế token phù hợp thay vì sao chép token vĩnh viễn.

## 5. Network, Service và lưu trữ vẫn cần thiết kế

### 5.1. Networking

Dù control plane được quản lý, đội platform/app vẫn phải xác định:

- **Pod CIDR, Service CIDR, subnet IP capacity** và khả năng scale node/Pod theo giới hạn của mạng cloud.
- **Ingress/Gateway/LoadBalancer**: miền lỗi, health checks, TLS, WAF, public/private exposure và khả năng chịu lỗi zone.
- **Service/EndpointSlice**: selector, readiness, port, network policies và kiểm tra đường Pod → Service → Pod.
- **Egress**: SNAT/NAT gateway/proxy, DNS, route, firewall, external allowlist và chi phí liên vùng.
- **CNI add-ons**: phiên bản, chính sách cập nhật và khả năng thực thi NetworkPolicy.
- **Khôi phục sau node/zone outage**: phương án route traffic tới backend khỏe, đủ capacity và không bị phụ thuộc gateway một điểm lỗi.

Một Pod Running với Service không có endpoint Ready hoặc NetworkPolicy chặn lưu lượng vẫn có thể khiến người dùng nhận 503/timeout. Đó thường là trách nhiệm của chủ workload và platform, trừ khi chứng cứ cho thấy lỗi ở phần mạng do nhà cung cấp quản lý.

### 5.2. Storage và dữ liệu

**etcd của control plane** và **dữ liệu trong PersistentVolume/DB** là hai lớp khác nhau. Provider có thể sao lưu etcd nội bộ cho khả năng phục hồi dịch vụ managed nhưng điều đó **không mặc nhiên cung cấp chức năng khôi phục chọn lọc Deployment, ConfigMap hoặc database của khách hàng tại thời điểm mong muốn**.

Những điểm đội sử dụng phải sở hữu:

- Chọn **StorageClass** phù hợp, access mode, volume binding, encryption, snapshot capability và retention.
- Xác định **RPO** (mức mất dữ liệu chấp nhận) và **RTO** (thời gian phục hồi mục tiêu) cho mỗi hệ thống quan trọng.
- Kiểm tra replication/quorum của stateful service, ràng buộc volume theo zone và khả năng failover.
- Sao lưu **cả Kubernetes configuration lẫn application data**; manifest GitOps chỉ giúp khôi phục định nghĩa tài nguyên, không khôi phục dữ liệu nằm trong PVC hoặc DB.
- Kiểm thử phục hồi độc lập vào môi trường cách ly, xác nhận tính toàn vẹn và quyền truy cập sau restore.

Ví dụ, một StatefulSet ba replica trải ba zone sẽ không tự có HA dữ liệu nếu cả ba replica cùng đọc/ghi một volume chỉ có mặt ở một zone hoặc nếu replication của ứng dụng chưa cấu hình đúng.

### 5.3. Node pools và scheduling

Ở mô hình khách hàng vẫn quản lý node/pool, cần chịu trách nhiệm:

- Chọn loại máy, node OS/image, capacity, zone placement và hạn mức tài nguyên.
- CPU/memory/ephemeral-storage requests, taints/tolerations, topology spread và Pod anti-affinity.
- Bảo đảm capacity cho **rolling update, Pod surge, HPA scale-up và mất một node/zone**.
- Theo dõi DiskPressure, MemoryPressure, container runtime, image pull, inode và log growth.
- Lập kế hoạch node patch/drain cùng PodDisruptionBudget và khả năng thay Pod.

Ngay cả với node managed, **workload compatibility, probes, disruption tolerance và capacity mục tiêu** vẫn là trách nhiệm cần phân công phía khách hàng. Đọc mô hình cụ thể để biết ai thực thi bản vá OS, khi nào node bị recycle và có lựa chọn trì hoãn hay không.

## 6. Trách nhiệm với desired state, Deployment, scheduling và autoscaling

Control plane vận hành cơ chế **reconciliation**, nhưng không xác định hộ trạng thái mong muốn tốt hay xấu. Nếu Deployment yêu cầu **replicas: 1** cho một API quan trọng, controller có thể duy trì đúng một Pod như khai báo mà dịch vụ vẫn không chịu được mất node.

### Ai sở hữu từng quyết định?

| Cơ chế Kubernetes | Điều nền tảng cung cấp | Điều đội sử dụng cần định nghĩa |
| --- | --- | --- |
| **Deployment / ReplicaSet** | Controller duy trì Pod theo spec | Số replicas, rollout strategy, image, probes, resources |
| **Service / EndpointSlice** | API và các controller liên quan | Selector, ports, readiness, routing và kiểm tra reachability |
| **Scheduler** | Lập lịch Pod trên node hợp lệ | Requests, limits, affinities, topology, taints, quota và capacity |
| **HPA** | Cơ chế scale theo metric được cung cấp | min/max replicas, target metrics, bảo đảm nguồn metric và giới hạn capacity |
| **Cluster/node autoscaler** | Cơ chế tạo/bớt node nếu tích hợp có sẵn | Node pool setup, quota, IP, scale boundaries, placement, disruption |
| **PDB** | API hạn chế eviction tự nguyện qua Eviction API | Mức minAvailable/maxUnavailable và khả năng vận hành node maintenance |
| **RBAC/Admission** | Các API kiểm soát truy cập/cấu hình | Role, policy, governance, validation và kiểm thử thay đổi |

**HPA không sửa thiết kế thiếu năng lực một zone** nếu node pool không thể scale, và PDB không ngăn sự cố vật lý làm mất node. Việc thay đổi replica count qua autoscaling phải được kiểm chứng với **SLO và capacity thực**, không chỉ với trạng thái controller.

### Ví dụ Deployment tối thiểu có chính sách khả dụng

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: shop
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: checkout-api
      containers:
        - name: checkout-api
          image: registry.example.org/shop/checkout-api:v1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "300m"
              memory: "256Mi"
            limits:
              memory: "768Mi"
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
~~~

Đây là **đoạn minh họa**, không phải cấu hình production hoàn chỉnh. Ảnh container, probes, tài nguyên và số replica phải được đo thực tế; nên pin image bằng digest. **ScheduleAnyway** chỉ ưu tiên cân bằng zone, không bảo đảm luôn có Pod ở mỗi zone. **maxUnavailable: 0** không thể ngăn mất Pod do node/zone chết, đồng thời **maxSurge: 1** cần capacity cho Pod mới khi rollout.

## 7. Lifecycle và nâng cấp Kubernetes: trách nhiệm thường bị bỏ quên

Một cluster managed không tự làm cho manifest ứng dụng, CRD hay webhook tương thích mãi với phiên bản mới. Những thay đổi ở **Kubernetes API, controller behavior, admission webhooks, CNI/CSI add-ons, node runtime** có thể ảnh hưởng workload trong lần nâng cấp.

### Quy trình nâng cấp có chủ sở hữu

~~~mermaid
flowchart LR
    A["Provider công bố phiên bản và phạm vi hỗ trợ"] --> B["Platform lập lịch và đánh giá rủi ro"]
    B --> C["App + Security rà API/CRD/webhook/add-ons"]
    C --> D["Kiểm thử trên staging tương đồng"]
    D --> E["Phê duyệt và chuẩn bị rollback/mitigation"]
    E --> F["Nâng cấp theo quy trình dịch vụ"]
    F --> G["Kiểm tra API, nodes, controllers, workloads"]
    G --> H["Xác minh SLO và đóng thay đổi"]
~~~

**Việc cần làm trước mỗi đợt nâng cấp:**

1. Xác minh **phiên bản hiện tại, phiên bản đích, thứ tự nâng cấp control plane/node** theo tài liệu provider; không giả định có thể bỏ qua nhiều minor version.
2. Kiểm tra **API đã deprecated/removed**, ví dụ manifest Helm, GitOps, operators, CRDs, custom controllers hoặc webhook dùng API cũ.
3. Xem **version compatibility** của CoreDNS, CNI/CSI, metrics-server, ingress, policy engines, service mesh và CRD.
4. Rà soát **admission webhooks**: timeout, certificate, endpoint readiness, failurePolicy; webhook lỗi có thể làm những thao tác API bị từ chối hoặc kéo dài.
5. Kiểm thử **node rotation/drain**, PDB, topology spread, rollout maxSurge, volume detach/attach và thời gian Pod khởi động.
6. Chuẩn bị backup/restore phù hợp và phương án **mitigation** nếu workload gặp lỗi; đừng mặc định control plane upgrade có thể rollback trực tiếp.
7. Theo dõi SLI của API và ứng dụng trong cửa sổ nâng cấp, ghi lại event và thời điểm thay đổi.

Một số nhà cung cấp áp dụng **tự động nâng cấp, lịch hỗ trợ bắt buộc hoặc giới hạn downgrade**. Phải tìm thông tin từ tài liệu/hợp đồng chính thức cho cluster cụ thể, đặc biệt trước thay đổi không thể đảo ngược.

### Admission webhook là phần ứng dụng có thể ảnh hưởng control plane

Giả sử một ValidatingWebhookConfiguration do nhóm platform triển khai và khai báo **failurePolicy: Fail**. Khi webhook backend không sẵn sàng, API server có thể từ chối những thao tác phù hợp rule của webhook. API server managed vẫn khỏe, nhưng việc tạo Pod/Deployment của khách hàng có thể bị chặn.

Cần xác định:

- Ai sở hữu Deployment/Service/Certificate của webhook?
- Webhook có **replicas, PDB, topology, readiness, timeouts** và monitoring phù hợp?
- Những loại request nào sẽ bị chặn nếu webhook chết?
- Ai có quyền thực hiện thủ tục **break-glass** đã phê duyệt để khôi phục thao tác tạo resource?

**Không thay failurePolicy thành Ignore hàng loạt trong sự cố** nếu chưa hiểu tác động bảo mật. Đây là quyết định rủi ro cần owner và log phê duyệt.

## 8. Observability: đo control plane và dịch vụ ở hai lớp

Nhà cung cấp có thể cung cấp metrics, logs, audit logs hoặc health status cho control plane; phạm vi và mức chi tiết có thể khác nhau giữa các dịch vụ. Khách hàng phải xác nhận **cái gì thực sự có thể quan sát** và dữ liệu nào cần tự thu thập.

| Lớp | Tín hiệu nên quan sát | Tác động và hành động |
| --- | --- | --- |
| **API server** | Tỷ lệ lỗi request, latency, request throttling/429, endpoint reachability | Ảnh hưởng thao tác quản trị, controller và reconciliation |
| **Controller/scheduler** | Pod Pending, FailedScheduling, Deployment not progressing, reconciliation delays | Thực tế workload không đạt desired state |
| **Node/data plane** | Node Ready, pressure, runtime errors, allocatable/request, CNI/DNS/CSI | Pod không khởi động, network/storage lỗi |
| **Workload** | Ready/available replicas, restart, OOMKilled, saturation, rollout events | Backend có phục vụ được hay không |
| **Người dùng** | 5xx/gRPC error, success rate, latency, synthetic probe và nghiệp vụ | SLI/SLO thực của dịch vụ |
| **Bảo mật/kiểm soát** | Audit log truy cập API, thay đổi role/policy, thất bại admission | Thay đổi rủi ro và bằng chứng điều tra |

### Không nhầm hai loại SLA/SLO

- **SLA control plane của provider** là cam kết được định nghĩa trong hợp đồng dịch vụ. Nó có thể đo API endpoint hoặc các điều kiện riêng; phải đọc cách đo, loại trừ và vùng áp dụng.
- **SLO của checkout-api** đo khả năng hoàn tất giao dịch, 5xx, latency hoặc nghiệp vụ từ phía người dùng.

Control plane SLA đạt không chứng minh checkout-api đáp ứng SLO. Ngược lại, API server tạm gián đoạn không nhất thiết làm mọi Pod đang phục vụ bị chết ngay; nhưng nếu node mới cần được schedule, Pod cần được thay hoặc cấu hình cần cập nhật, rủi ro có thể tăng nhanh.

### Khi provider không expose metric nội bộ

Không tự suy luận rằng có thể scrape trực tiếp toàn bộ API server, etcd hoặc scheduler metrics. Trong managed Kubernetes, một số endpoint nội bộ bị khóa hoặc không được expose. Có thể dùng các tín hiệu được cấp phép:

- Metrics hoặc health check có sẵn trên dịch vụ cloud.
- Kiểm tra API từ một nguồn tin cậy ngoài cluster theo tần suất thích hợp.
- Kubernetes events và trạng thái Pod/Deployment/HPA/Pending.
- Provider status/support ticket và log được cấu hình bật.
- Synthetic check của ứng dụng để xác định tác động khách hàng.

Đánh dấu **No data** rõ ràng; đừng hiển thị No data thành 100% khỏe mạnh. Các cảnh báo phải có **on-call, severity, runbook và đường escalation** riêng cho lớp platform và ứng dụng.

### Lệnh kiểm tra chỉ đọc

~~~bash
# Xác định context và khả năng truy cập Kubernetes API
kubectl config current-context
kubectl cluster-info
kubectl get --raw /version

# Trạng thái workload và node
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get deployments -A
kubectl get events -A --sort-by=.lastTimestamp
~~~

Lệnh **kubectl get --raw /version** và một số lệnh ở scope toàn cluster có thể bị RBAC chặn; bản thân lỗi authorization không chứng minh API server down. Tránh ghi kubeconfig hoặc token vào log/ticket; chỉ lưu thông tin chẩn đoán tối thiểu và đã che dữ liệu nhạy cảm.

## 9. Backup, khôi phục và disaster recovery (DR)

Sai lầm dễ gặp: “managed control plane có backup etcd nên chúng ta không cần backup nữa”. Sao lưu nội bộ của provider có thể nhằm phục hồi **dịch vụ do provider vận hành**, không tương đương bản sao backup mà khách hàng có thể tải, chọn mốc thời gian hoặc dùng để phục hồi từng tài nguyên.

### Ba lớp cần bảo vệ

| Lớp | Ví dụ | Cơ chế phục hồi cần có |
| --- | --- | --- |
| **Cluster definition** | Terraform/IaC, policies, node pool cấu hình, cluster addons | Mã cấu hình được version hóa, quyền tạo cluster, quy trình tạo lại môi trường |
| **Kubernetes application state** | Namespace, Deployment, Service, ConfigMap, CRD/CRs, RBAC, GitOps manifests | Khôi phục từ Git/IaC/backup Kubernetes với thứ tự CRD và controller hợp lệ |
| **Persistent business data** | Database, queue data, PVC snapshots, object storage | Backup nhất quán, replication/failover, kiểm thử restore và xác nhận RPO/RTO |

Một backup lưu dưới cùng cluster/region/account có thể không giúp khi sự cố vùng rộng hoặc tài khoản bị xâm phạm. Cần đánh giá **vị trí lưu, quyền xóa, immutability, encryption keys và thủ tục khôi phục trong tình huống mất quyền truy cập cluster**.

### RPO/RTO minh họa

Giả sử dịch vụ checkout có yêu cầu:

- **RPO = 5 phút**: khôi phục dữ liệu với mức mất mát tối đa mục tiêu là 5 phút.
- **RTO = 30 phút**: khôi phục chức năng thiết yếu trong 30 phút.

Muốn đáp ứng, đội vận hành phải chứng minh được:

1. Dữ liệu được sao chép/backup đủ thường xuyên và phục hồi thành công, gồm transaction consistency.
2. Cluster hoặc vùng dự phòng có thể truy cập image, secrets, config và dependencies.
3. Tài nguyên cloud, DNS, LB, route và quota cho failover đã có kế hoạch.
4. Giữa việc phát hiện, ra quyết định và phục hồi có thời gian phù hợp RTO.
5. Bài diễn tập đo được **thời điểm bắt đầu sự cố, điểm dữ liệu phục hồi, thời điểm giao dịch hoạt động lại**.

Chỉ có manifest Deployment trong Git không chứng minh RPO; chỉ có backup DB không chứng minh RTO. **Khôi phục control plane nội bộ của provider** cũng không tự khôi phục dữ liệu nghiệp vụ.

## 10. Runbook: khi control plane managed có dấu hiệu không ổn định

### Kịch bản A — Không thể truy cập Kubernetes API

**Triệu chứng:** nhiều người quản trị hoặc automation nhận timeout/5xx khi gọi API; Pod đang chạy có thể tiếp tục phục vụ.

1. Xác nhận phạm vi lỗi từ **nhiều client hoặc mạng** và phân biệt DNS/private endpoint/VPN/IAM với tình trạng API thực.
2. Ghi **timestamp, cluster identifier theo quy định tổ chức, endpoint loại private/public, mã lỗi, độ trễ, request ID nếu được cung cấp**; che token và thông tin nhạy cảm.
3. Kiểm tra dashboard/status của provider và cloud control plane logs/metrics nếu có quyền.
4. Đánh giá SLI ứng dụng ngay: 5xx, latency, số Pod Ready từ nguồn observability vẫn hoạt động. Không giả định app đã ngừng chỉ vì kubectl timeout.
5. Nếu chứng cứ chỉ về provider-managed API, mở support ticket đúng mức ưu tiên, kèm các quan sát đủ để nhà cung cấp điều tra.
6. Trong lúc chờ xử lý, giới hạn các thay đổi không cần thiết có thể làm tăng phụ thuộc vào API. Đội ứng dụng tập trung mitigation ở những lớp còn thao tác được theo runbook.
7. Khi API phục hồi, kiểm tra reconciliation backlog, Pending Pod, rollout, HPA, controllers và resource drift trước khi tuyên bố incident đóng.

**Không tự chạy lệnh can thiệp vào etcd hoặc static pods control plane của provider**, vì khách hàng thường không sở hữu hoặc không có đường truy cập an toàn tới các thành phần đó.

### Kịch bản B — API khỏe nhưng rollout không hoàn thành

**Triệu chứng:** cluster-info hoạt động; Deployment checkout chưa đạt Available, Pod Pending hoặc ImagePullBackOff.

1. Kiểm tra rollout, Pod events, node conditions, requests/limits và các constraints.
2. Phân loại **scheduler capacity**, registry/image pull, CNI/DNS, CSI volume, readiness, PodDisruptionBudget hoặc admission webhook.
3. Đối chiếu những addon mà đội platform tự cài với phần do provider quản lý.
4. Sửa trong **manifest, node pool hoặc addon config thuộc quyền sở hữu**. Không escalation sang provider chỉ với mô tả “Kubernetes không chạy Pod” khi chưa có bằng chứng.
5. Nếu log/runtime cho thấy lỗi node image hoặc thành phần managed, phối hợp support provider và cung cấp version, node pool, timestamp, event.
6. Theo dõi số Available, error rate và latency của checkout sau mitigation; tránh chỉ nhìn rollout status.

~~~bash
kubectl -n shop get deployment checkout-api
kubectl -n shop rollout status deployment/checkout-api
kubectl -n shop get pods -l app=checkout-api -o wide
kubectl -n shop describe deployment checkout-api
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~

### Kịch bản C — Nâng cấp control plane xong nhưng Pod mới không tạo được

**Triệu chứng:** API hoạt động, nhưng tạo mới Pod hoặc cập nhật resources bị từ chối; workload cũ vẫn còn chạy.

1. Thu một **mẫu thông báo lỗi create/update**, kiểm tra HTTP code và Kubernetes Status reason.
2. Đối chiếu với **CRD, admission webhooks, removed APIs, RBAC và policy** mới.
3. Kiểm tra webhook Service có endpoint Ready, certificate còn hiệu lực, timeout và failurePolicy.
4. Kiểm tra API/resource phiên bản ứng dụng đang dùng có được phục vụ nữa không; rà soát operators/addons.
5. Nếu một webhook khách hàng gây chặn và có sự cố nghiêm trọng, áp dụng runbook **break-glass được phê duyệt** với audit, phạm vi tối thiểu và rollback; không xóa hàng loạt admission control.
6. Kiểm chứng tạo/cập nhật một resource **an toàn trong staging hoặc namespace test**, rồi quan sát controller reconciliation và ứng dụng.

### Kịch bản D — Mất một zone

**Triệu chứng:** nhiều node NotReady, Service mất endpoint và latency tăng sau sự cố hạ tầng.

- Xác nhận pod placement theo node/zone, số replica Ready còn lại và traffic có chuyển sang zone khỏe không.
- Kiểm tra capacity còn lại, autoscaler, quotas/IP và Pod topology constraints.
- Xác minh dữ liệu, volume và dependency có thiết kế multi-zone thực; đừng nhầm với mỗi việc Pod chạy ở nhiều zone.
- Đối chiếu event provider và mở ticket nếu hạ tầng managed có vấn đề.
- Khôi phục bằng quy trình ứng dụng/platform đã phê duyệt; kiểm tra SLI xuyên suốt.
- Sau sự cố, đo lại **N−1 zone capacity**, RTO và nhu cầu cân bằng lại Pod.

## 11. Bài thực hành: lập bản đồ shared responsibility cho một cluster

Bài lab được thiết kế thiên về **kiểm tra chỉ đọc và ra quyết định**. Có thể thực hiện với cluster staging hoặc thông tin được phép truy cập. Không cần thay đổi control plane, quyền truy cập hay dịch vụ production.

### Phần A — Thu thập inventory kỹ thuật

Chỉ dùng context đã được cấp phép:

~~~bash
kubectl config current-context
kubectl version --client
kubectl get --raw /version
kubectl get nodes -o wide
kubectl get namespaces
kubectl get deployments -A
kubectl get pods -A -o wide
kubectl get storageclasses
kubectl get ingressclasses
kubectl get horizontalpodautoscalers -A
kubectl get poddisruptionbudgets -A
~~~

**Ghi nhận:** tên dịch vụ managed và mode cluster theo thông tin platform cung cấp; Kubernetes version; cách tạo node pool; số node/zone; các namespace hệ thống; add-ons và controller đang dùng; Service/Ingress/StorageClass/HPA/PDB chủ chốt.

Không suy ra từ **node name** hoặc nhãn trong Pod rằng provider chắc chắn đang quản lý addon đó. Đối chiếu với tài liệu của cluster và nguồn sở hữu nội bộ. Một số lệnh cần quyền đọc toàn cluster; nếu không được phép, ghi nhận **RBAC limitation**, không xin quyền admin chỉ để hoàn thành lab.

### Phần B — Inventory các thành phần mở rộng

~~~bash
kubectl get apiservices
kubectl get customresourcedefinitions
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get networkpolicies -A
~~~

Từ kết quả, điền:

| Thành phần | Ai cài? | Ai nâng cấp? | Ai nhận cảnh báo? | Khi lỗi sẽ ảnh hưởng gì? |
| --- | --- | --- | --- | --- |
| CNI / NetworkPolicy engine | Chưa xác minh | Chưa xác minh | Chưa xác minh | Pod networking, Service và egress |
| DNS/CoreDNS hoặc DNS addon | Chưa xác minh | Chưa xác minh | Chưa xác minh | Service discovery, API bên ngoài |
| CSI driver | Chưa xác minh | Chưa xác minh | Chưa xác minh | Volume attach, mount, PVC |
| Ingress/Gateway controller | Chưa xác minh | Chưa xác minh | Chưa xác minh | Đường request người dùng |
| Admission webhook/policy engine | Chưa xác minh | Chưa xác minh | Chưa xác minh | Có thể chặn tạo/cập nhật API objects |
| Metrics/observability | Chưa xác minh | Chưa xác minh | Chưa xác minh | Giám sát và autoscaling |

Bất kỳ ô **“Chưa xác minh”** nào là **hành động tiếp theo**, không phải kết luận phần đó do provider chịu trách nhiệm.

### Phần C — Kiểm tra ranh giới quyền

~~~bash
kubectl auth can-i list pods -A
kubectl auth can-i get secrets -n shop
kubectl auth can-i create deployments -n shop
kubectl auth can-i update validatingwebhookconfigurations
kubectl auth can-i delete nodes
~~~

Ghi rõ **context và danh tính kiểm tra**, kết quả yes/no cùng owner của quyền. Không tiến hành hành động create/delete thật. Nếu một quyền nhạy cảm trả **yes** trái với chính sách mong muốn, mở đề xuất review RBAC theo quy trình bảo mật; không sửa role binding ngay trên production chỉ để hoàn thành bài thực hành.

### Phần D — Lập RACI và luồng incident

Cho mỗi scenario sau, điền **Accountable, Responsible, điểm nhận cảnh báo, công cụ kiểm tra, SLA/SLO và phương án escalation**:

| Scenario | Người phải được xác định | Bằng chứng tối thiểu |
| --- | --- | --- |
| API endpoint timeout trên nhiều mạng | Provider support + Platform on-call | Mốc thời gian, response/error, provider metric/status |
| Pod Pending do thiếu node IP/capacity | Platform + workload owner | FailedScheduling, node allocatable, subnet/IP quota |
| Deployment mới bị admission webhook chặn | Chủ webhook/policy + Platform + App | API error, webhook health/config, upgrade timeline |
| HPA không scale như kỳ vọng | App + Platform metrics/autoscaler owner | HPA conditions, metric source, requests và quota |
| PVC không mount được | CSI/storage owner + App | PVC events, PV topology, provider storage errors |
| Dịch vụ checkout trả 503 trong lúc API vẫn khỏe | App + Platform theo dấu hiệu | HTTP SLI, EndpointSlice, Pod Ready, networking |
| Khôi phục cluster sau thảm họa | Platform + App + Security | IaC, backup, restore drill, RPO/RTO |

**Sản phẩm cuối của lab:** một bảng trách nhiệm có owner cụ thể, runbook escalation, danh sách khoảng trống cần xử lý và kế hoạch kiểm chứng khôi phục. Bài lab thành công khi người trực có thể biết **ai thực sự làm được việc cần làm** ngay lúc incident, thay vì chỉ biết dịch vụ dùng managed Kubernetes.

## 12. Mẫu đánh giá readiness khi đưa cluster managed vào production

Sử dụng bảng này như một checklist review giữa platform, ứng dụng, bảo mật và chủ sở hữu kinh doanh. Các ô thiếu bằng chứng phải có người xử lý trước khi hệ thống nhận lưu lượng quan trọng.

| Nhóm kiểm tra | Câu hỏi nghiệm thu | Bằng chứng |
| --- | --- | --- |
| **Hợp đồng dịch vụ** | Control plane SLA, support tier, vùng triển khai và maintenance policy đã hiểu đúng? | Tài liệu hợp đồng, support contact, decision record |
| **Ownership** | Mỗi addon, node pool, webhook, storage driver và platform policy có owner? | RACI, on-call rota, repo cấu hình, runbook |
| **Identity/RBAC** | Quyền admin, người dùng, CI/CD, ServiceAccount đã được review? | RoleBinding inventory, access review, audit |
| **Network/Storage** | Ingress, egress, DNS, CNI, CSI, encryption và data durability có thử? | Kết quả test, policy, diagram, backup/restore |
| **Workload** | Probe, replicas, PDB, HPA, resource sizing, rollout và rollback đã kiểm chứng? | Manifest, load test, rollout test và SLO |
| **Upgrade** | Có lịch/version matrix, deprecation scan, addon/webhook test và staging? | Upgrade plan, checklists, change approvals |
| **Backup/DR** | RPO/RTO được đo bằng restore drill, kể cả PV/DB và cluster config? | Backup report, drill log, thời gian phục hồi |
| **Monitoring** | Phân biệt control-plane outage với user-impacting incident? | Dashboard, alert routing, synthetic checks |
| **Security** | Secrets/keys, admission, network policies, audit retention có phân công? | Policy, KMS config, audit controls |
| **Incident** | Có đường từ app on-call đến platform và provider support? | Runbook, escalation contacts, diễn tập incident |
| **Capacity/cost** | Có dự phòng zone/node, IP quota, scale limits và ngân sách? | Capacity model, quota checks, cost review |

### Chỉ số chất lượng vận hành đáng theo dõi

- **Thời gian phát hiện** mất API so với thời gian phát hiện lỗi giao dịch người dùng.
- **Số incident phải chuyển đội vì không rõ owner** hoặc thiếu quyền cần thiết.
- **Tỷ lệ nâng cấp thành công** sau kiểm tra API/CRD/webhook/addon compatibility.
- **Thời gian hồi phục** của Deployment/Service sau mất node hoặc zone.
- **Tỷ lệ backup được thử restore**, không chỉ tỷ lệ job backup báo thành công.
- **Số workload không có SLO, readiness hoặc runbook** tại thời điểm chuyển production.
- **Số quyền cluster-admin và credentials dài hạn còn tồn tại** sau mỗi kỳ access review.

Các chỉ số này không thay thế SLI dịch vụ; chúng giúp phát hiện rủi ro vận hành mà managed control plane không tự giải quyết.

## 13. Case study: control plane khỏe, người dùng vẫn không checkout được

Một tổ chức chuyển checkout-api từ Kubernetes tự quản sang managed Kubernetes. Đội dự án cho rằng provider chịu trách nhiệm “Kubernetes hoạt động”, nên không tạo owner cho CNI addon, admission webhook và lịch nâng cấp. Sau lần nâng cấp cluster:

1. API server vẫn nhận request, provider status không báo gián đoạn control plane.
2. Một admission webhook do đội khách hàng cài không đạt Ready do cấu hình certificate và phiên bản dependency lỗi.
3. Với **failurePolicy: Fail**, webhook chặn những thao tác tạo mới Pod trong phạm vi rule của nó.
4. Deployment rollout bị kẹt; một số Pod cũ tiếp tục chạy nhưng số endpoint Ready giảm vì lỗi khác xảy ra đồng thời.
5. Checkout HTTP 503 tăng. HPA muốn tăng replica nhưng không tạo được Pod mới.
6. Đội ứng dụng mở ticket cho provider vì nghĩ managed Kubernetes phải chịu toàn bộ lỗi tạo Pod; trong khi chủ webhook không có on-call trực.

**Điều cần rút ra từ chứng cứ:**

- Nhà cung cấp có thể đang hoàn thành trách nhiệm **API/control plane health**.
- Cấu hình webhook và quan hệ phụ thuộc của nó là **rủi ro của phần mở rộng do khách hàng vận hành**, trừ khi hợp đồng sản phẩm chỉ rõ khác.
- Incident cần owner webhook/platform và chủ ứng dụng phối hợp: khôi phục webhook, xử lý thay đổi có kiểm soát, xác minh Pod Ready, EndpointSlice và SLO checkout.
- Trước nâng cấp tiếp theo, tổ chức phải có **addon ownership inventory, admission compatibility check, staging rollout và break-glass runbook**.
- Nếu provider thực sự gây ra lỗi của phần managed, bằng chứng vẫn cần đầy đủ để escalation và xác định phạm vi trách nhiệm theo hợp đồng.

Tình huống này minh họa lý do **“API server khỏe” không phải tiêu chí cuối cùng của thành công vận hành**, và vì sao kiểm tra trách nhiệm cần đi sâu đến những extension do đội mình triển khai.

## 14. Những sai lầm thường gặp

| Nhận định sai | Vấn đề phát sinh | Cách đánh giá đúng |
| --- | --- | --- |
| Managed nghĩa là nhà cung cấp xử lý mọi incident Kubernetes | Không rõ người sửa RBAC, CNI, workload, PVC và addon | Lập RACI theo sản phẩm và mode cluster |
| SLA control plane đồng nghĩa SLO checkout | App có thể 503 khi API vẫn sẵn sàng | Theo dõi SLI API và người dùng riêng |
| Managed Kubernetes tự backup mọi dữ liệu ứng dụng | Mất PV/DB hoặc Kubernetes objects không khôi phục được | Thiết kế backup/restore có RPO/RTO riêng |
| Không cần quản trị RBAC vì đã dùng cloud IAM | Quyền quá rộng hoặc ServiceAccount bị lạm dụng | Review các lớp IAM, Kubernetes RBAC và workload identity |
| Nhà cung cấp nâng cấp nên app chắc chắn tương thích | Deprecated API/webhook/addon có thể chặn rollout | Staging, kiểm tra version matrix và upgrade plan |
| HPA đảm bảo chịu lỗi zone | Thiếu node/IP, Pod Pending hoặc dependency chết | Dự phòng capacity N−1 và thử failover |
| Một Pod Running chứng minh dịch vụ hoạt động | Pod không Ready, Service endpoint lỗi hoặc HTTP 5xx | Kiểm tra readiness, EndpointSlice và SLO |
| Không cần theo dõi API vì provider theo dõi | Khó phát hiện ảnh hưởng tới controller/pipeline của mình | Dùng provider telemetry và kiểm tra từ phía khách hàng |
| Một ticket support là đủ để kết thúc điều tra | Sự cố có thể nằm trong phần khách hàng quản lý | Triage nhiều tầng, chỉ escalates khi có chứng cứ phù hợp |
| Mọi addon đều do provider quản lý | Addon do platform cài có thể hỏng sau upgrade | Kiểm tra owner, cách cài, phiên bản và lifecycle từng addon |
| Có GitOps manifest là đủ DR | Dữ liệu, keys, DNS, capacity không tự quay lại | Thử restore đầy đủ cả config và persistent data |
| Luôn rollback Kubernetes version được | Nhiều upgrade không có đường downgrade đơn giản | Đọc giới hạn chính thức, chuẩn bị mitigation và restore |

## 15. Checklist trước khi bàn giao vận hành

Trước khi gắn nhãn một cluster managed Kubernetes là “đã sẵn sàng”, người chịu trách nhiệm phải trả lời được:

1. **Ranh giới:** phần nào provider vận hành và phần nào đội mình vận hành trong đúng chế độ dịch vụ đã chọn?
2. **Quyền:** ai tạo/sửa cluster, node pools, RBAC, admission policy và workload; có break-glass theo quy trình chưa?
3. **Vòng đời:** ai phê duyệt version upgrade, addon compatibility, maintenance, node rotation và deprecation fixes?
4. **Dịch vụ:** Pod, Deployment, Service, autoscaling, probes, topology, quota và rollout đáp ứng SLO không?
5. **Dữ liệu:** cluster state, PVC, DB, secrets/keys và cấu hình IaC có backup, bảo vệ và restore drill chưa?
6. **Quan sát:** ai nhận alert API server, node/CNI/CSI, workload và HTTP SLI; có dữ liệu đúng thời điểm không?
7. **Khắc phục:** có runbook và escalation từ app → platform → provider support, với owner cụ thể và phương án giảm tác động?
8. **Phục hồi:** đã thử kịch bản mất node/zone, webhook lỗi, API không truy cập được và sự cố egress/storage chưa?
9. **Bằng chứng:** quyết định ownership, giới hạn sản phẩm, kiểm tra cuối và kết quả diễn tập có được lưu lại để review?

**Nguyên tắc cốt lõi:** Managed Kubernetes giúp giảm gánh nặng vận hành control plane theo phạm vi dịch vụ cam kết, nhưng **không chuyển giao trách nhiệm cuối cùng về dữ liệu, cấu hình workload và trải nghiệm người dùng**. Một cluster được vận hành tốt phải có owner, quyền, metric, quy trình thay đổi và cơ chế khôi phục rõ ràng ở mọi lớp, đồng thời tiếp tục đưa workload về trạng thái mong muốn theo cách an toàn khi có gián đoạn.
