# Phân chia trách nhiệm giữa cấp phát hạ tầng và điều phối ứng dụng

## Vì sao cần phân chia trách nhiệm?

Một ứng dụng chạy trên Kubernetes phụ thuộc vào nhiều lớp: mạng cloud, subnet, firewall, cluster control plane, node pool, container network interface (CNI), storage driver, DNS, ingress, identity, registry và cuối cùng là các workload như Deployment, Service, Job hay CronJob. Những lớp này thường được tạo và vận hành bởi các công cụ, controller và nhóm phụ trách khác nhau.

Nếu không phân chia rõ trách nhiệm, một tài nguyên có thể bị nhiều hệ thống cùng quản lý. Ví dụ, Terraform tạo một Deployment nhưng GitOps controller cũng áp dụng manifest cho chính Deployment đó; hoặc nhóm ứng dụng tự sửa node pool trong khi platform team quản lý node pool bằng Infrastructure as Code (IaC). Kết quả có thể là cấu hình liên tục bị ghi đè, drift khó giải thích, thao tác xóa ngoài ý muốn hoặc sự cố khó xác định owner.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, cần hiểu ranh giới giữa cấp phát hạ tầng và điều phối ứng dụng để triển khai workload theo quy trình có thể lặp lại. Hạ tầng cung cấp môi trường và năng lực chạy; Kubernetes điều phối trạng thái mong muốn của ứng dụng trong môi trường đó. Hai lớp cần trao đổi qua một hợp đồng bàn giao rõ ràng về endpoint, identity, network, storage, policy và trạng thái sẵn sàng.

## 1. Ba lớp trách nhiệm thường gặp

Có thể chia quy trình thành ba lớp phối hợp:

1. **Cấp phát hạ tầng:** tạo tài nguyên cloud hoặc datacenter cần thiết để có cluster và các dependency nền tảng.
2. **Vận hành nền tảng cluster:** cài đặt, cấu hình và duy trì các thành phần dùng chung trong Kubernetes.
3. **Điều phối ứng dụng:** khai báo và duy trì workload, network policy, cấu hình, quyền truy cập và hành vi phục vụ của từng ứng dụng.

~~~mermaid
flowchart TB
    I[Infrastructure provisioning<br/>VPC, network, cluster, node pools, IAM, disks]
    P[Cluster platform<br/>CNI, CSI, DNS, ingress, metrics, policy, GitOps]
    A[Application orchestration<br/>Namespace, Deployment, Service, Job, HPA]
    U[Users and dependent systems]
    I -->|Cluster and infrastructure contract| P
    P -->|Platform services and workload contract| A
    A --> U
~~~

Đây là cách phân chia trách nhiệm phổ biến, không phải mô hình tổ chức bắt buộc. Một tổ chức nhỏ có thể giao nhiều lớp cho cùng một nhóm; điều quan trọng là ownership, quyền thay đổi và giao diện bàn giao vẫn rõ ràng.

## 2. Cấp phát hạ tầng chịu trách nhiệm về điều gì?

Infrastructure provisioning tạo và quản lý tài nguyên bên dưới Kubernetes. Tùy môi trường, phạm vi có thể gồm:

- VPC/VNet, subnet, route table, NAT gateway, firewall rule và load balancer nền tảng.
- Kubernetes control plane hoặc cụm máy chủ control plane tự quản lý.
- Node pool, instance group, machine set, autoscaling group và loại máy.
- IAM role, cloud identity, OIDC provider, KMS key và quyền cho node/control plane.
- Registry, object storage, disk, file share và các dịch vụ cloud được workload sử dụng.
- DNS zone, certificate integration, private endpoint và kết nối tới hệ thống bên ngoài.
- Quota, budget, tagging và policy ở cấp tài khoản hoặc subscription.

IaC như Terraform hoặc OpenTofu mô tả tài nguyên hạ tầng bằng cấu hình có thể review, áp dụng và theo dõi state. Một pipeline cấp phát thường có các bước plan, review, apply và kiểm tra output. IaC giúp tái tạo môi trường và phát hiện khác biệt giữa cấu hình khai báo với tài nguyên thực tế.

### Hạ tầng cung cấp năng lực, không quyết định logic nghiệp vụ của ứng dụng

Node pool có thể quy định loại máy, số node tối thiểu/tối đa, kiến trúc CPU hoặc vùng sẵn sàng. Hạ tầng không nên quyết định API cần ba replica hay worker cần xử lý bao nhiêu message mỗi phút. Những yêu cầu này thuộc cấu hình workload và autoscaling của Kubernetes, dù chúng có thể ảnh hưởng gián tiếp tới nhu cầu node capacity.

Ví dụ:

| Nhu cầu | Lớp thường chịu trách nhiệm |
|---|---|
| Tạo subnet riêng cho cluster | Infrastructure |
| Tạo managed Kubernetes cluster | Infrastructure |
| Tạo node pool có GPU | Infrastructure/platform |
| Cài CNI và cấu hình Pod networking | Platform |
| Tạo StorageClass dùng CSI driver | Platform |
| Tạo namespace cho ứng dụng | Platform hoặc application team theo mô hình quản trị |
| Khai báo Deployment ba replica | Application orchestration |
| Cấu hình HPA theo CPU hoặc queue depth | Application orchestration |
| Khai báo Service và NetworkPolicy của ứng dụng | Application orchestration |

Một số cloud provider tích hợp nhiều bước trong một dịch vụ managed cluster. Dù nhà cung cấp tự động thực hiện một phần, vẫn cần biết tài nguyên nào thuộc cloud provider, phần nào do platform team và phần nào do ứng dụng sở hữu.

## 3. Nền tảng cluster chịu trách nhiệm về điều gì?

Sau khi cluster được tạo, các thành phần nền tảng giúp Kubernetes có thể vận hành workload:

- **CNI:** cấp địa chỉ mạng Pod và thực thi kết nối giữa Pod, node hoặc network ngoài theo implementation.
- **CoreDNS hoặc DNS tương đương:** phân giải tên Service và tên miền theo cấu hình cluster.
- **CSI driver:** tích hợp storage backend với PersistentVolume và PersistentVolumeClaim.
- **Ingress controller/Gateway:** tiếp nhận và định tuyến traffic từ bên ngoài vào Service.
- **Metrics pipeline:** thu thập resource metrics và telemetry dùng chung.
- **Admission và policy:** kiểm soát object trước khi lưu vào API server.
- **GitOps controller:** đồng bộ manifest từ nguồn cấu hình đã được phê duyệt.
- **Certificate và identity integration:** cung cấp cách cấp, xoay vòng và xác minh danh tính/chứng chỉ.

Những thành phần này thường có phạm vi dùng chung, quyền cluster-scoped hoặc ảnh hưởng nhiều namespace. Vì vậy, platform team thường quản lý phiên bản, cấu hình, capacity, upgrade và khả năng tương thích của chúng.

Ứng dụng tiêu thụ các dịch vụ nền tảng qua interface như StorageClass, IngressClass, GatewayClass, ServiceAccount, namespace label, admission policy hoặc endpoint của telemetry collector. Ứng dụng không cần tự cài một CNI hay CSI driver riêng cho mỗi Deployment.

## 4. Điều phối ứng dụng chịu trách nhiệm về điều gì?

Lớp ứng dụng khai báo trạng thái mong muốn của workload bằng Kubernetes API:

- Deployment, StatefulSet, DaemonSet, Job và CronJob.
- Pod template, container image, command, environment và resource requests/limits.
- Replica count, rollout strategy, probes và termination grace period.
- Service, Ingress/Gateway route và cấu hình discovery.
- ConfigMap, Secret reference và volume claim.
- HPA, PDB, affinity, topology spread, toleration và priority.
- NetworkPolicy và ServiceAccount/RBAC trong phạm vi được cấp.

Controller của Kubernetes liên tục so sánh trạng thái thực tế với trạng thái mong muốn. Nếu Deployment yêu cầu ba replica nhưng chỉ có hai Pod Ready, Deployment/ReplicaSet controller tạo hoặc thay thế Pod để tiến gần tới mục tiêu. Đây là reconciliation loop của lớp orchestration.

Nhóm ứng dụng cần định nghĩa workload hoạt động ra sao: image nào được chạy, cấu hình nào được tham chiếu, cần bao nhiêu replica, điều kiện Ready là gì, traffic đi qua đâu và khi shutdown thì xử lý request đang chạy như thế nào.

## 5. Ma trận ownership và quyền thay đổi

Một ma trận ownership giúp tránh hai hệ thống cùng quản lý một tài nguyên:

| Tài nguyên | Owner thường gặp | Interface cho lớp kế tiếp |
|---|---|---|
| VPC, subnet, route, firewall nền | Infrastructure team | Network ID, CIDR, route và security contract |
| Kubernetes cluster và node pool | Infrastructure/platform | Cluster endpoint, version, node capacity |
| IAM/OIDC/KMS cho cluster | Infrastructure/security | Role, issuer, trust policy và identity contract |
| CNI, CSI, DNS, ingress controller | Platform team | Network, StorageClass, DNS và ingress class |
| Namespace, quota, baseline policy | Platform team hoặc delegated owner | Namespace và quota được cấp |
| Deployment, Service, Job, HPA | Application team/GitOps | Workload status và service endpoint |
| ConfigMap/Secret reference | Application owner; secret value có thể do security/secret platform | Version hoặc secret reference |
| Database managed service | Database/platform team | Endpoint, identity, schema contract |
| Database schema và migration | Application/data owner | Migration version và compatibility contract |

Ma trận phải đi cùng quyền thực tế. Nếu application team được phép sửa namespace label dùng trong policy, họ có thể vô tình hoặc cố ý làm thay đổi ranh giới mạng. Nếu pipeline ứng dụng có quyền cluster-admin, lỗi trong manifest có thể ảnh hưởng toàn cluster. Hãy cấp quyền tối thiểu theo namespace và resource cần thiết.

### Một tài nguyên chỉ nên có một nguồn quản lý chính

Một Kubernetes object không nên đồng thời được Terraform, Helm release và GitOps controller liên tục reconcile nếu không có thiết kế ownership rõ ràng. Có thể dùng Terraform để cài đặt GitOps controller hoặc tạo cluster bootstrap resources, rồi giao workload namespace cho GitOps. Sau khi bàn giao, tránh để Terraform tiếp tục quản lý cùng Deployment mà GitOps đang reconcile.

Tương tự, không để hai GitOps controller cùng theo dõi một đường dẫn manifest chứa cùng object nếu không có cơ chế phân quyền ownership rõ ràng. Các công cụ có thể cùng tồn tại trong một cluster, nhưng phạm vi resource phải tách biệt.

## 6. Hợp đồng bàn giao giữa hạ tầng và ứng dụng

Sau khi cấp phát hạ tầng, pipeline cần xuất ra các thông tin mà platform và application workflow sử dụng. Đây là contract giữa các lớp.

Ví dụ thông tin bàn giao:

| Thông tin | Dùng để làm gì | Yêu cầu |
|---|---|---|
| Cluster name/context và API endpoint | Kết nối đúng cluster | Phân biệt môi trường và hạn chế quyền |
| CA/certificate trust | Xác minh API server | Phân phối an toàn và quản lý rotation |
| Kubernetes version | Chọn API và chart tương thích | Theo dõi vòng đời hỗ trợ |
| OIDC issuer/workload identity | Liên kết ServiceAccount với cloud identity | Trust policy giới hạn namespace và subject |
| Node pool labels/taints/capacity | Scheduling workload | Có contract về loại node và khả năng cung cấp |
| StorageClass | Yêu cầu volume | Mô tả performance, topology, reclaim và expansion |
| IngressClass/GatewayClass | Công bố dịch vụ | Quy định DNS, certificate và routing owner |
| DNS zone/domain | Tạo endpoint cho ứng dụng | Quy tắc tên và quyền cập nhật |
| Registry endpoint/pull permission | Lấy image | Quyền pull tối thiểu và kiểm soát image |
| Metrics/log/trace endpoint | Xuất telemetry | Protocol, port, auth và retention |

Không truyền kubeconfig có quyền rộng, private key, cloud secret hoặc token dài hạn như output thông thường. Pipeline nên dùng workload identity hoặc credential ngắn hạn và phân phối secret qua kênh được kiểm soát.

### Ví dụ output hạ tầng không chứa bí mật

~~~yaml
platformContract:
  environment: staging
  cluster:
    name: orchestration-staging
    apiEndpoint: https://api.staging.example.internal
    kubernetesVersion: "1.31"
    oidcIssuer: https://issuer.example.internal/cluster/staging
  networking:
    podCidr: 10.80.0.0/16
    serviceCidr: 10.96.0.0/16
    ingressClass: public-nginx
  storage:
    defaultStorageClass: fast-rwo
  telemetry:
    otlpGrpcEndpoint: otel-collector.observability.svc:4317
~~~

Đây là contract minh họa. Giá trị thật phụ thuộc cluster và provider. Contract có thể được lưu trong artifact pipeline, parameter store hoặc repository cấu hình được kiểm soát. Không ghi credential vào file này.

## 7. Quy trình cấp phát cluster và bootstrap platform

Một workflow thường được chia thành các giai đoạn có điều kiện hoàn thành rõ ràng:

1. **Provision network:** tạo VPC/VNet, subnet, route, firewall và private connectivity.
2. **Provision identity:** tạo role, policy, OIDC trust và quyền cần thiết cho control plane/node.
3. **Provision cluster:** tạo control plane, node pool, API endpoint và cluster identity.
4. **Wait for cluster API:** xác minh API server truy cập được và bootstrap identity hoạt động.
5. **Install/verify CNI:** cài hoặc xác minh network plugin theo quy trình của cluster; chờ node và Pod networking đạt trạng thái cần thiết.
6. **Install/verify storage:** cài hoặc xác minh CSI driver, StorageClass và khả năng provision/mount volume.
7. **Install shared services:** DNS, ingress/gateway, metrics, certificate và policy controller.
8. **Bootstrap delivery:** cài GitOps controller hoặc kết nối pipeline triển khai.
9. **Create tenant boundary:** tạo namespace, quota, baseline RBAC và NetworkPolicy.
10. **Deploy and verify application:** áp dụng workload manifest, theo dõi readiness, Service endpoint, health, dependency và telemetry.

~~~mermaid
flowchart TD
    N[Network and identity] --> C[Create cluster and node pools]
    C --> R[Verify API and bootstrap identity]
    R --> F[Install or verify CNI]
    F --> N[Verify nodes and Pod networking]
    N --> S[Install or verify CSI and shared services]
    S --> G[Bootstrap GitOps or delivery pipeline]
    G --> T[Create namespaces and tenant policies]
    T --> A[Deploy application workloads]
    A --> V[Verify health, routes and telemetry]
~~~

Thứ tự có ý nghĩa vì nhiều tài nguyên phụ thuộc lẫn nhau. Trên một số managed cluster, CNI được cài sẵn hoặc được bootstrap cùng node; trên cluster tự quản lý, node có thể chưa Ready cho tới khi CNI được cấu hình. Vì vậy, gate đầu tiên xác minh API và quyền bootstrap, sau đó cài/xác minh CNI rồi mới yêu cầu node và Pod networking đạt Ready. PVC cần CSI và StorageClass; custom resource cần CRD đã được cài trước; GitOps controller cần cluster API và quyền truy cập nguồn cấu hình.

## 8. Readiness gate giữa các giai đoạn

Pipeline không nên chỉ kiểm tra lệnh apply trả exit code 0. Mỗi giai đoạn cần một readiness gate xác nhận điều kiện mà giai đoạn sau phụ thuộc.

| Gate | Điều kiện kiểm tra ví dụ | Nếu chưa đạt |
|---|---|---|
| Network ready | Route, firewall và private endpoint đúng | Dừng bước tạo cluster hoặc kết nối |
| Cluster API ready | API server trả lời và xác thực thành công | Retry có giới hạn, kiểm tra control plane |
| CNI ready | Pod network hoạt động giữa các node | Không triển khai workload phụ thuộc mạng |
| Node ready | Node Ready, allocatable và taint đúng sau khi CNI được cấu hình | Kiểm tra bootstrap, IAM, CNI và capacity |
| CSI ready | Driver healthy, StorageClass và test PVC hoạt động | Dừng workload cần persistent storage |
| DNS ready | Pod phân giải được Service name và domain cần thiết | Kiểm tra CoreDNS, upstream và policy |
| Ingress ready | Controller/Gateway nhận route và cấp certificate | Chưa công bố endpoint ứng dụng |
| GitOps ready | Controller sync được source và có trạng thái healthy | Không giao ownership workload |
| Application ready | Replica available, endpoint đúng và smoke test đạt | Giữ rollout chưa hoàn tất, điều tra lỗi |

Readiness gate cần timeout và thông tin lỗi có thể hành động. Retry vô hạn có thể che giấu sự cố cấu hình; bỏ qua gate có thể khiến lỗi ở lớp nền tảng xuất hiện như lỗi ứng dụng.

## 9. Tích hợp Infrastructure as Code với GitOps

IaC và GitOps có mục tiêu gần nhau là quản lý trạng thái khai báo, nhưng thường quản lý các lớp tài nguyên khác nhau:

- IaC quản lý tài nguyên cloud/datacenter và có thể quản lý một số bootstrap resource cần thiết.
- GitOps controller theo dõi repository hoặc artifact cấu hình rồi reconcile Kubernetes resources vào cluster.
- Helm/Kustomize render hoặc đóng gói Kubernetes manifests; chúng không tự thay thế GitOps controller.
- CI pipeline build, test, scan và publish image/artifact; CD/GitOps đưa phiên bản đã được phê duyệt vào môi trường.

Một workflow phổ biến:

1. IaC pipeline tạo hoặc cập nhật cluster và xuất platform contract.
2. Bootstrap pipeline kết nối cluster và cài GitOps controller.
3. GitOps controller theo dõi repository platform để cài CNI/CSI hoặc shared services nếu các thành phần này không được cài ở giai đoạn trước.
4. Platform repository tạo namespace, quota, baseline policy và interface dùng chung.
5. Application repository khai báo Deployment, Service, ConfigMap reference, HPA và NetworkPolicy của ứng dụng.
6. GitOps controller reconcile application resources; pipeline kiểm tra sync/health và smoke test.

Không nhất thiết phải dùng GitOps cho mọi môi trường. Có thể dùng CD pipeline áp dụng manifest trực tiếp. Dù chọn cách nào, cần có một nguồn sự thật được xác định, audit trail, phân quyền và cơ chế rollback.

### Ví dụ ranh giới repository

| Repository | Nội dung | Owner |
|---|---|---|
| infrastructure-live | Network, cluster, node pool, IAM, storage backend | Infrastructure |
| cluster-platform | CNI/CSI, DNS, ingress, metrics, policy, GitOps bootstrap | Platform |
| application-catalog | Deployment, Service, HPA, PDB, app NetworkPolicy | Application team |
| application-config | Kustomize overlays hoặc Helm values theo môi trường | Application/platform theo governance |

Tên repository chỉ là ví dụ. Một tổ chức có thể gom chúng vào mono-repo, nhưng vẫn nên tách thư mục, quyền ghi và pipeline theo ownership.

## 10. Đồng bộ thay đổi theo dependency

Thay đổi hạ tầng có thể ảnh hưởng workload dù manifest ứng dụng không đổi. Ví dụ:

- Thay node pool có thể làm Pod được reschedule sang node khác.
- Thay CIDR hoặc CNI có thể ảnh hưởng Pod IP và network policy.
- Thay StorageClass hoặc CSI driver có thể ảnh hưởng volume provisioning/mount.
- Thay OIDC issuer hoặc IAM trust policy có thể làm workload identity mất quyền.
- Thay ingress controller hoặc load balancer có thể thay đổi đường traffic.
- Nâng Kubernetes version có thể làm API cũ hoặc admission behavior không còn tương thích.

Trước thay đổi, cần xác định dependency, thứ tự và phạm vi ảnh hưởng. Một thay đổi có thể cần migration hoặc dual-run thay vì thay thế ngay lập tức.

### Thay đổi cluster version

Quy trình upgrade cluster thường cần:

1. Kiểm tra phiên bản Kubernetes đích và các API đã deprecated/removed.
2. Kiểm tra compatibility của CNI, CSI, ingress, admission, metrics và GitOps controllers.
3. Xác minh node image/runtime và add-on tương thích.
4. Nâng control plane theo quy trình của provider hoặc cluster lifecycle tool.
5. Nâng node pool theo chiến lược phù hợp, drain và thay node có kiểm soát.
6. Theo dõi Pod disruption, PDB, volume attach và request error.
7. Chạy smoke test, kiểm tra API và workload sau upgrade.

Không nâng control plane và toàn bộ add-on/node cùng lúc nếu không có kế hoạch tương thích. Tách giai đoạn giúp xác định lớp gây lỗi và giảm phạm vi rollback.

## 11. HPA và Cluster Autoscaler thuộc hai tầng khác nhau

Autoscaling minh họa rõ sự phối hợp giữa ứng dụng và hạ tầng:

- **HPA** thay đổi số replica của workload dựa trên metric.
- **Scheduler** tìm node phù hợp cho Pod mới.
- **Cluster Autoscaler hoặc node provisioning controller** có thể bổ sung node khi Pod không thể schedule do thiếu capacity và có node group phù hợp.
- **Infrastructure provider** tạo máy ảo hoặc node mới theo yêu cầu của node provisioning layer.

~~~mermaid
flowchart TD
    L[Application load or queue backlog] --> H[HPA changes desired Pod replicas]
    H --> S[Scheduler places Pods]
    S -->|Capacity available| P[Pods start and become Ready]
    S -->|No suitable capacity| N[Node autoscaler/provisioner]
    N --> I[Infrastructure creates node capacity]
    I --> S
~~~

HPA không tạo VM hay tăng node pool trực tiếp. Cluster Autoscaler không quyết định ứng dụng cần bao nhiêu replica theo request rate; nó phản ứng với Pod chưa schedule được và node group constraints. Node provisioning controller có thể dùng yêu cầu Pod để chọn loại máy, nhưng vẫn hoạt động ở lớp capacity.

Nếu HPA scale lên nhưng node pool đã đạt maximum, Pod có thể ở Pending. Nếu node mới mất nhiều thời gian bootstrap, capacity đến muộn. Khi thiết kế autoscaling, cần đặt giới hạn replica, node capacity, quota cloud, startup time và warm capacity phù hợp.

## 12. Network và storage: interface giữa nền tảng và workload

Ứng dụng nên tiêu thụ network/storage qua các interface được platform công bố:

| Interface | Platform chịu trách nhiệm | Ứng dụng khai báo |
|---|---|---|
| Service networking | CNI, Service dataplane và DNS | Service, port, selector |
| Ingress/Gateway | Controller, load balancer, certificate integration | Ingress/Gateway route và hostname |
| Persistent storage | CSI driver, StorageClass, backend policy | PVC, access mode, size và volume mount |
| Network isolation | CNI policy enforcement và baseline | NetworkPolicy cho luồng ứng dụng |
| External egress | NAT, firewall, proxy hoặc egress gateway | Dependency cần truy cập và port |

Ứng dụng không nên tự tạo firewall cloud rule hoặc sửa route table cho từng Pod nếu platform đã cung cấp interface. Ngược lại, platform không nên cần biết mọi endpoint nghiệp vụ bên trong ứng dụng; application team phải khai báo dependency và luồng cần thiết qua contract.

### Ví dụ PVC tiêu thụ StorageClass

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: catalog-data
  namespace: catalog
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-rwo
  resources:
    requests:
      storage: 20Gi
~~~

Manifest này yêu cầu một volume 20 GiB thông qua StorageClass fast-rwo. Platform team chịu trách nhiệm cung cấp StorageClass và CSI driver phù hợp; application team khai báo dung lượng và cách workload sử dụng claim. Reclaim policy, snapshot, encryption, topology và backup cần được thống nhất trong contract storage.

## 13. Identity và quyền giữa các lớp

Có ít nhất ba loại danh tính cần phân biệt:

- **Human/operator identity:** người dùng hoặc pipeline có quyền tạo cluster, thay đổi hạ tầng hoặc triển khai workload.
- **Kubernetes ServiceAccount:** danh tính của Pod khi gọi Kubernetes API hoặc tích hợp với workload identity.
- **Cloud workload identity:** danh tính mà Pod dùng để truy cập dịch vụ cloud như object storage, database hoặc secret manager.

Không nên dùng cloud administrator credential trong container ứng dụng. Hãy cấp quyền hạ tầng cho pipeline infrastructure, quyền Kubernetes theo namespace/resource cho pipeline ứng dụng và quyền cloud tối thiểu cho ServiceAccount cần truy cập dịch vụ ngoài.

Ví dụ ServiceAccount được gắn với workload:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-reader
  namespace: analytics
automountServiceAccountToken: false
~~~

Ví dụ này tắt việc tự động mount Kubernetes API token cho Pod dùng ServiceAccount nếu workload không cần gọi Kubernetes API. Nếu cần cloud workload identity, cách gắn annotation/label hoặc projected token phụ thuộc provider và integration; không nên sao chép một cấu hình cloud-specific vào mọi cluster.

RBAC trong Kubernetes và IAM của cloud là hai lớp quyền khác nhau. Một ServiceAccount có quyền đọc Pod qua Kubernetes RBAC không tự động có quyền đọc bucket cloud; tương tự, IAM cho phép đọc bucket không cấp quyền xem Secret trong Kubernetes.

## 14. Quản lý cấu hình và bí mật qua pipeline

Pipeline hạ tầng thường tạo identity, secret manager, KMS và endpoint dịch vụ. Pipeline ứng dụng tham chiếu cấu hình cần thiết bằng ConfigMap, Secret hoặc external secret integration.

Nguyên tắc:

- Không truyền secret qua log pipeline, command line hoặc artifact không được bảo vệ.
- Dùng secret manager và workload identity khi có thể để tránh credential tĩnh.
- Tách cấu hình không nhạy cảm khỏi secret value.
- Version hóa ConfigMap/Secret reference nếu cần rollback có thể tái tạo.
- Xác định owner của việc rotate credential và thời điểm workload reload.
- Không để cả IaC và GitOps cùng ghi đè một Secret object mà không có thiết kế ownership rõ.

Khi credential được rotate, cần kiểm tra thứ tự: tạo version mới, cấp quyền cho workload, cập nhật reference, xác minh ứng dụng dùng được rồi mới thu hồi version cũ. Với database, cần cân nhắc khả năng phiên bản ứng dụng cũ và mới cùng chạy trong rolling update.

## 15. Phân tách CI, CD và GitOps

CI và CD thường có mục tiêu khác nhau:

- **CI:** build, test, scan, tạo SBOM, ký image và publish artifact bất biến.
- **CD:** chọn artifact đã được phê duyệt, render manifest, triển khai và kiểm tra kết quả.
- **GitOps reconciliation:** liên tục so sánh trạng thái cluster với nguồn cấu hình và sửa drift theo policy.
- **Infrastructure pipeline:** thay đổi tài nguyên cloud/cluster theo IaC plan/apply và quản lý state.

Một workflow có thể dùng image digest để bảo đảm môi trường staging và production chạy cùng nội dung image. Manifest được cập nhật qua pull request hoặc release commit; GitOps controller chỉ reconcile sau khi thay đổi được merge/phê duyệt.

Không để CI build image và push một tag mutable rồi giả định mọi cluster sẽ kéo đúng cùng nội dung. Nên lưu digest, source commit, build ID và release metadata để liên kết artifact với lần triển khai.

### Ví dụ workflow tổng quát

~~~text
Source commit
    |
    v
CI: test -> build -> scan -> sign -> publish image digest
    |
    v
Update application deployment config
    |
    v
Review and approve release change
    |
    v
GitOps/CD applies Kubernetes manifests
    |
    v
Kubernetes controllers reconcile workload
    |
    v
Readiness, smoke test, metrics and rollout verification
~~~

Infrastructure changes có pipeline riêng với plan/review/apply và readiness gate. Nếu một release cần thay đổi cả infrastructure lẫn application, pipeline release phải điều phối dependency giữa hai pipeline và lưu kết quả từng bước.

## 16. Drift và cách xử lý khi các lớp bất đồng

Drift xảy ra khi trạng thái thực tế khác với cấu hình được quản lý. Drift có thể xuất hiện ở nhiều lớp:

| Lớp | Ví dụ drift | Cách phát hiện |
|---|---|---|
| Cloud infrastructure | Firewall rule bị sửa ngoài IaC | IaC plan, cloud config audit |
| Cluster | Node pool hoặc cluster setting khác desired state | Provider API, Cluster API hoặc IaC plan |
| Platform add-on | CNI/CSI version bị thay đổi thủ công | GitOps sync status, chart/version inventory |
| Application | Replica count hoặc image bị kubectl edit | GitOps diff, rollout history, admission/audit logs |
| Identity | IAM trust policy hoặc RBAC bị nới quyền | IAM review, Kubernetes audit logs |

Nếu GitOps tự sửa drift, đó là hành vi reconciliation được mong đợi khi Git là nguồn sự thật. Nếu thay đổi thủ công là emergency fix, cần cập nhật lại nguồn khai báo sau khi ổn định để tránh controller đưa hệ thống về cấu hình cũ.

Không chạy apply từ nhiều pipeline đồng thời trên cùng IaC state hoặc cùng Kubernetes object ownership. Dùng state locking, concurrency control và phân vùng resource để ngăn hai lần thay đổi cạnh tranh.

## 17. Failure domain và rollback theo đúng lớp

Khi release thất bại, phải xác định lớp gây lỗi trước khi rollback:

- Lỗi image, cấu hình hoặc application behavior: rollback application manifest/image revision.
- Lỗi platform add-on: rollback chart/version hoặc cấu hình add-on theo quy trình platform.
- Lỗi cluster/node pool: phục hồi node capacity hoặc dùng quy trình cluster lifecycle.
- Lỗi network/IAM/storage cloud: rollback hoặc sửa IaC theo state và dependency.
- Lỗi database schema/data: dùng migration strategy, backup hoặc forward-fix; rollback Deployment không tự đảo ngược dữ liệu.

Rollback một lớp có thể làm lớp khác mất tương thích. Ví dụ, rollback CNI version có thể không tương thích với Kubernetes version mới; rollback ứng dụng có thể không tương thích schema database đã migrate. Cần có compatibility matrix và thứ tự phục hồi.

### Phân biệt rollback ứng dụng và rollback hạ tầng

| Thao tác | Phạm vi | Rủi ro chính |
|---|---|---|
| Rollback Deployment revision | Pod template và ReplicaSet | Cấu hình/DB schema không tương thích |
| Revert GitOps commit | Kubernetes manifests do GitOps quản lý | Controller reconcile lại nhiều resource |
| Rollback Helm release | Release resources do Helm quản lý | CRD hoặc hook có thể không tự đảo ngược |
| Revert IaC change | Cloud resources trong state | Thay đổi có thể destructive hoặc không reversible |
| Replace node pool | Capacity và node lifecycle | Pod disruption, volume detach/attach và scheduling |

Không dùng terraform destroy như cách rollback một release ứng dụng. IaC destroy có thể xóa tài nguyên dùng chung hoặc dữ liệu persistent. Hãy review plan và dependency trước mọi thay đổi có khả năng phá hủy.

## 18. Nâng cấp và xóa môi trường theo thứ tự dependency

Khi tạo môi trường, đi từ hạ tầng lên ứng dụng. Khi ngừng môi trường, thường cần đi theo thứ tự ngược:

1. Dừng lịch tạo workload mới và traffic công khai.
2. Hoàn tất hoặc dừng có kiểm soát Job/worker và background workload.
3. Gỡ application resources do GitOps/CD quản lý.
4. Xác nhận dữ liệu cần giữ đã được backup/export; xác định PVC và database retention.
5. Gỡ platform add-ons và shared services theo dependency.
6. Xóa node pool và cluster.
7. Xóa network/storage/identity resources chỉ khi không còn consumer.

Thứ tự thực tế phụ thuộc dịch vụ managed và chính sách lưu trữ. Có những resource như snapshot, database hoặc bucket phải được giữ lại sau khi cluster bị xóa. Không để cleanup cluster tự động xóa dữ liệu nghiệp vụ mà không qua kiểm tra ownership và retention.

## 19. Quy trình phối hợp khi có thay đổi xuyên lớp

Một thay đổi xuyên lớp nên có change record gồm:

- Mục tiêu và lý do thay đổi.
- Resource thuộc lớp nào và owner nào chịu trách nhiệm.
- Dependency trước/sau và contract bị ảnh hưởng.
- Kế hoạch triển khai, readiness gate và thời gian quan sát.
- Cách rollback hoặc forward-fix cho từng lớp.
- Dữ liệu cần backup và tiêu chí xác nhận thành công.

Ví dụ thêm node pool GPU:

1. Infrastructure tạo node pool, IAM và quota phù hợp.
2. Platform cấu hình label/taint, autoscaler và kiểm tra node Ready.
3. Application team khai báo nodeSelector/affinity, toleration và resource requests cho workload GPU.
4. Scheduler đặt Pod lên node phù hợp.
5. Metrics xác nhận GPU utilization và workload throughput.
6. Nếu không schedule được, kiểm tra node labels/taints, device plugin, quota và Pod requests theo đúng lớp.

Ví dụ thêm database managed:

1. Infrastructure/database platform tạo network connectivity, endpoint, identity và backup policy.
2. Security/platform cấp workload identity và secret reference.
3. Application team cập nhật cấu hình kết nối, TLS, timeout và migration.
4. NetworkPolicy/egress gateway cho phép đúng luồng.
5. Smoke test xác minh kết nối và quyền.
6. Metrics/traces/logs xác minh query latency và lỗi.

## 20. Quan sát workflow từ đầu tới cuối

Để điều tra một release xuyên lớp, cần correlation ID hoặc release ID nhất quán giữa pipeline, IaC plan, Git commit, image digest, GitOps sync và Kubernetes workload.

Nên ghi lại:

- Infrastructure run ID và IaC commit.
- Cluster name, Kubernetes version và node pool revision.
- Platform add-on versions và GitOps commit.
- Application release ID, image digest và manifest revision.
- Deployment revision, rollout status và smoke test result.
- Metrics/log/trace trong cửa sổ triển khai.

Nếu một node mới không join cluster, kiểm tra infrastructure provisioning logs, cloud IAM, bootstrap output và kubelet/node Events. Nếu Pod Pending vì không có node phù hợp, kiểm tra scheduler Events, Pod requests, node labels/taints và autoscaler logs. Nếu Pod chạy nhưng không gọi được database, kiểm tra Service/DNS, NetworkPolicy, egress route, IAM/credential và trace của request.

## 21. Những lỗi tích hợp thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Terraform và GitOps cùng quản lý một Deployment | Hai controller ghi đè trạng thái | Chỉ định một owner và tách resource scope |
| Application pipeline dùng cluster-admin | Manifest lỗi có thể ảnh hưởng toàn cluster | RBAC tối thiểu theo namespace và resource |
| Deploy app trước khi CNI/CSI/DNS sẵn sàng | Pod Pending, mount lỗi hoặc không phân giải được Service | Dùng readiness gate cho platform |
| HPA tăng Pod nhưng node pool hết capacity | Pod Pending dù desired replicas tăng | Phối hợp HPA, node autoscaler và quota |
| Node pool thay đổi nhưng workload không có toleration/selector đúng | Pod không schedule lên node mới | Contract label/taint và kiểm thử scheduling |
| Rotate IAM/secret không phối hợp | Workload mất quyền hoặc kết nối dependency lỗi | Quy trình versioned rotation và overlap |
| GitOps source không pin image digest | Môi trường có thể chạy nội dung khác nhau | Publish và deploy artifact bất biến |
| Xóa cluster trước khi gỡ workload/data dependency | Mất dữ liệu hoặc không cleanup được tài nguyên | Teardown theo thứ tự dependency |
| Không lưu release metadata | Khó đối chiếu pipeline với trạng thái cluster | Gắn release ID và lưu artifact/commit/digest |
| Retry pipeline đồng thời trên cùng state | Race condition và thay đổi cạnh tranh | State lock và concurrency control |

## 22. Checklist thiết kế workflow

Trước khi đưa một quy trình tích hợp vào sử dụng, hãy xác minh:

- Mỗi cloud resource và Kubernetes resource có owner duy nhất.
- IaC state được khóa khi apply và có kế hoạch backup/recovery.
- Cluster contract công bố endpoint, version, identity và platform interfaces.
- CNI, CSI, DNS, ingress và metrics có readiness gate.
- Application pipeline có quyền tối thiểu và target đúng cluster/namespace.
- GitOps/CD có nguồn cấu hình được review và cách xử lý drift.
- Image được pin bằng digest hoặc artifact version bất biến.
- HPA và node autoscaler có giới hạn capacity rõ ràng.
- Secret/identity được cấp theo workload và có quy trình rotation.
- Rollback được xác định riêng cho app, platform và infrastructure.
- Teardown giữ lại dữ liệu cần thiết và xử lý PVC/database theo retention.
- Release ID liên kết IaC, platform, application và observability.

## 23. Tự kiểm tra mức độ hiểu

1. Infrastructure provisioning chịu trách nhiệm gì? **Cấp phát network, cluster, node capacity, IAM và các tài nguyên nền tảng cần để workload có môi trường chạy.**
2. Kubernetes orchestration chịu trách nhiệm gì? **Duy trì trạng thái mong muốn của workload như replica, rollout, Service, Job, HPA và policy trong phạm vi được giao.**
3. Platform layer có vai trò gì? **Cung cấp CNI, CSI, DNS, ingress, metrics, policy và các interface dùng chung cho ứng dụng.**
4. Vì sao không nên để Terraform và GitOps cùng quản lý một Deployment? **Hai hệ thống có thể reconcile và ghi đè trạng thái lẫn nhau; cần một nguồn quản lý chính.**
5. HPA có tạo thêm VM không? **Không. HPA điều chỉnh replica; scheduler đặt Pod và node autoscaler/provisioner có thể bổ sung node capacity.**
6. Hợp đồng bàn giao hạ tầng nên chứa gì? **Cluster endpoint/version, identity issuer, node labels/capacity, StorageClass, ingress class, DNS và telemetry interface; không chứa credential dài hạn.**
7. Vì sao cần readiness gate sau khi tạo cluster? **Để xác minh API, node, CNI, CSI, DNS và shared services hoạt động trước khi triển khai workload phụ thuộc.**
8. Rollback Deployment có đảo ngược database migration không? **Không. Database schema/data cần migration và recovery strategy riêng.**
9. Khi xóa môi trường, vì sao phải gỡ workload trước cluster? **Để dừng traffic/job, giữ dữ liệu và xóa tài nguyên theo dependency trước khi mất Kubernetes control plane.**

Phân chia trách nhiệm rõ ràng giúp mỗi lớp có thể thay đổi theo nhịp riêng mà vẫn phối hợp qua contract. Infrastructure cung cấp tài nguyên và capacity; platform cung cấp dịch vụ cluster dùng chung; application orchestration khai báo và duy trì workload. Hãy xác định owner cho từng resource, đặt readiness gate giữa các giai đoạn, dùng IaC và GitOps đúng phạm vi, đồng bộ thay đổi theo dependency và chuẩn bị rollback riêng cho từng lớp. Khi có release ID xuyên suốt, nhóm vận hành có thể lần theo thay đổi từ pipeline tới trạng thái thực tế của cluster và ứng dụng.
