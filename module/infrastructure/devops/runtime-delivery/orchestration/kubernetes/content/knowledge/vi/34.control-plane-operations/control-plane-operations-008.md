# Quản lý cấu hình, phiên bản và khả năng khôi phục của các add-on

Kubernetes cung cấp API server, scheduler, controller manager và cơ chế khai báo trạng thái mong muốn. Để một cluster thực sự chạy ứng dụng, thường cần thêm **add-on** như DNS, mạng Pod, proxy/dataplane, storage CSI, hệ thống metric, Ingress/Gateway, cấp chứng chỉ và những controller mở rộng. Một add-on cấu hình sai có thể ảnh hưởng hàng trăm workload dù bản thân API server vẫn `Ready`; một nâng cấp không tương thích có thể khiến Pod mất mạng, PVC không mount được, HPA không nhận metric hoặc thao tác tạo tài nguyên bị admission webhook chặn.

Bài học thuộc chương **Vận hành control plane** của module Kubernetes, tập trung vào câu hỏi: **Làm thế nào quản lý cấu hình, phiên bản và phục hồi add-on một cách có thể kiểm chứng, có chủ sở hữu và có đường quay lui?** Người học sẽ biết lập inventory, xác định nguồn cấu hình có thẩm quyền, đánh giá tương thích, chuẩn bị backup, thay đổi theo thứ tự phụ thuộc, theo dõi tác động và xử lý sự cố. Phạm vi bao gồm cụm tự quản lý và managed Kubernetes; thao tác thực tế phải theo quyền được cấp và cơ chế quản lý chính thức của từng nền tảng.

> **Nguyên tắc:** add-on là một phần của năng lực vận hành cluster, không phải một Deployment ứng dụng thông thường. Đừng thay đổi hoặc rollback add-on chỉ dựa vào việc Pod của nó `Running`. Cần chứng minh năng lực mà nó cung cấp vẫn hoạt động, chẳng hạn DNS resolve, Pod giao tiếp, PV attach/mount, API admission và custom controller reconcile.

## 1. Phân biệt control plane, add-on và thành phần bên ngoài cluster

### 1.1. Mô hình phụ thuộc

```mermaid
flowchart TD
    CP["Control plane cốt lõi: API server, scheduler, controller manager, etcd"] --> API["Kubernetes API: object, trạng thái mong muốn, watch"]
    API --> OP["Add-on controllers / operators"]
    API --> NET["CNI, DNS, service dataplane"]
    API --> ST["CSI, storage controllers"]
    API --> OBS["Metrics, logging, monitoring"]
    API --> EDGE["Ingress / Gateway / chứng chỉ"]
    NET --> POD["Pod và Service của ứng dụng"]
    ST --> POD
    EDGE --> POD
    OP --> POD
    OBS -.-> HPA["HPA và quan sát"]
    HPA -.-> POD
    EXT["IAM, cloud API, LB, registry, volume backend, DNS ngoài"] -.-> NET
    EXT -.-> ST
    EXT -.-> EDGE
```

Mỗi mũi tên biểu diễn một quan hệ chức năng thường gặp, không khẳng định mọi cụm dùng cùng cách triển khai. Ví dụ một CNI có thể **thay kube-proxy bằng eBPF dataplane**, một cluster dùng node-local DNS cache, và cụm managed có thể ẩn một số thành phần control plane.

| Nhóm | Ví dụ thường gặp | Nếu không khỏe, hậu quả có thể là |
| --- | --- | --- |
| **DNS nội bộ** | CoreDNS, NodeLocal DNSCache nếu có | Pod không phân giải được tên Service/hostname; ứng dụng báo timeout tới dependency |
| **Mạng và Service dataplane** | CNI plugin, kube-proxy hoặc cơ chế thay thế | Pod mới không tạo sandbox, Pod không liên lạc, Service không route đúng |
| **Storage** | CSI controller/node plugin, snapshot controller khi triển khai | PVC Pending, `FailedAttachVolume`, `FailedMount`, snapshot/restore lỗi |
| **Metrics và autoscaling** | Metrics Server, custom/external metrics adapter | `kubectl top` hoặc HPA dựa vào metric không hoạt động đúng |
| **Ingress/Gateway** | Ingress controller, Gateway controller, LB integrations | Lưu lượng từ bên ngoài không vào ứng dụng, TLS/route sai |
| **Chứng chỉ và policy** | cert-manager, admission webhook, policy engine | Certificate không được cấp/renew; tạo/sửa object bị từ chối hoặc chậm |
| **Controller mở rộng** | Operator quản lý CRD/CR, cloud controller integration | Custom resource không reconcile, external resource bị lệch trạng thái |

**Add-on và CRD có vòng đời khác nhau.** Deployment của một operator có thể được rollout nhanh, nhưng CRD/schema, custom resource (CR) và trạng thái hệ thống bên ngoài do operator quản lý có thể cần trình tự migrate riêng. Backup Helm release không phải backup mọi CR, Secret, PV hoặc cơ sở dữ liệu của add-on.

### 1.2. Thành phần nào được quyền quản lý?

Trước khi làm bất cứ thay đổi nào, phải xác định add-on thuộc:

- **Control plane/node add-on do nhà cung cấp managed service quản lý:** có thể được cài/chọn phiên bản qua API node pool/add-on của nhà cung cấp, có quy tắc nâng cấp và khả năng tùy chỉnh riêng. Không sửa resource nội bộ nếu nền tảng sẽ tự reconcile đè lên.
- **Kubeadm hoặc manifest hệ thống tự quản lý:** có thể do bootstrap automation, addon manager, script/IaC của đội platform hoặc static manifest quản lý. Đọc quy trình đã dùng để dựng cluster.
- **Helm release:** chart version, app version, values và release history là những lớp cần đối chiếu.
- **GitOps:** trạng thái mong muốn nằm trong Git/OCI artifact và được Argo CD, Flux hoặc controller khác reconcile; thao tác `kubectl edit` có thể bị đảo lại.
- **Operator:** CRD/CR là API cấu hình; controller triển khai tài nguyên con. Sửa Deployment do operator sở hữu có thể bị reconcile đè.
- **Quản lý ngoài cluster:** một phần cấu hình gắn với cloud network, firewall, IAM, external LB, storage backend hoặc DNS provider.

Một add-on có thể chịu quản lý của **nhiều lớp**, ví dụ GitOps triển khai Helm chart, Helm cài CRD, rồi operator tạo Deployment/Secret. Phải ghi rõ **ai sở hữu lớp nào** để không có hai bộ điều khiển cùng thay một field.

## 2. Lập inventory trước khi thay đổi

### 2.1. Lấy dấu vết trên cluster

Ví dụ các lệnh đọc:

```bash
kubectl config current-context
kubectl cluster-info
kubectl version
kubectl get nodes -o wide

# Các workload và thành phần hệ thống thường nằm ở kube-system,
# nhưng add-on có thể ở namespace riêng hoặc do provider quản lý.
kubectl -n kube-system get deployments,daemonsets,statefulsets
kubectl -n kube-system get pods -o wide
kubectl get namespaces
kubectl get apiservices
kubectl get customresourcedefinitions
kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Các lệnh cluster-scoped có thể bị RBAC từ chối; giới hạn quyền cần được ghi nhận, không suy đoán rằng add-on không tồn tại. Với số lượng CRD lớn, có thể cần lọc theo tên/nhóm API và lưu kết quả theo phạm vi được duyệt.

Nếu có Helm CLI và quyền đọc release:

```bash
helm list -A
helm history coredns -n kube-system
helm status coredns -n kube-system
helm get values coredns -n kube-system --all
```

`coredns` chỉ là **tên release minh họa**, không được giả định là tên thực trên mọi cluster. `helm get values --all` cho thấy các giá trị đã được tính cả mặc định của chart ở release; cần đối chiếu chart version và source IaC/GitOps, không dùng một bản xuất values làm nguồn cấu hình duy nhất.

### 2.2. Dữ liệu inventory nên lưu

| Thuộc tính | Ý nghĩa / nguồn kiểm chứng |
| --- | --- |
| Tên và chức năng | Add-on cung cấp DNS, CNI, CSI, metric, admission, routing hay operator nào |
| Nguồn cài đặt | Managed add-on API, Helm, GitOps, operator, manifest/kubeadm |
| Owner và phạm vi | Nhóm platform/security/network/storage; cluster, namespace và tài nguyên cấp cụm |
| Phiên bản | Chart version, ứng dụng/driver version, image digest, CRD/API version và Kubernetes minor version tương ứng |
| Cấu hình mong muốn | Git commit, chart version/OCI digest, values overlay, CR spec, provider add-on config |
| Nguồn Secret | Secret/ExternalSecret hoặc provider store, chủ sở hữu khóa và quyền truy cập |
| Phụ thuộc | API server, webhook, CNI, DNS, CSI, IAM, cloud API, registry, StorageClass, LB |
| Data cần bảo vệ | CR/CRD, config, keys/certificates, external resources, PV, database, leader state |
| Health và SLO | Pod readiness, APIService available, DNS success, network packet loss, mount latency, reconciliation backlog |
| Phương án phục hồi | Cách rollback, giới hạn downgrade, backup/restore, người có quyền và RTO/RPO |

Không ghi mật khẩu, token bootstrap hoặc private key thô vào bảng inventory. Với Secret, ghi **tên tham chiếu, nơi lưu, phạm vi quyền và cách phục hồi được phê duyệt**.

### 2.3. Chứng minh phiên bản thực sự đang chạy

Không tin hoàn toàn vào image tag `latest` hoặc chart version:

```bash
kubectl -n kube-system get deployment coredns -o yaml
kubectl -n kube-system get daemonset kube-proxy -o yaml
kubectl -n kube-system get pods -o wide
```

Chỉ chạy khi object đó thực sự tồn tại; nhiều cụm có tên hoặc kiến trúc khác. Từ Pod/Deployment, đối chiếu `spec.template.spec.containers[].image`, `status.containerStatuses[].imageID`, rollout history và nhãn quản lý. `imageID` thường giúp kiểm tra image digest runtime đang dùng, trong khi tag có thể được cập nhật và không cố định nội dung.

Phiên bản **chart**, **image của controller**, **image sidecar**, **CRD schema** và **phiên bản backend** không đồng nhất. Một release CSI có thể gồm nhiều image sidecar (provisioner, attacher, resizer, snapshotter); nâng duy nhất controller chính trong khi sidecar không tương thích có thể khiến chức năng đứt đoạn.

## 3. Quản lý cấu hình theo nguồn sự thật và khả năng tái tạo

### 3.1. Cấu hình desired state có phiên bản

Mỗi add-on nên có bộ cấu hình có thể tái tạo:

- Phiên bản chart hoặc manifest được **ghim** theo tag/commit hoặc digest thích hợp, bao gồm nguồn phát hành đáng tin cậy.
- Values/config đã được review, tách defaults và các giá trị của từng môi trường.
- Namespace, RBAC, service account, CRD/CR và policy cần thiết.
- Tham chiếu Secret (không commit credential rõ chữ).
- Các đối tượng/hạ tầng bên ngoài cần thiết: IAM role, LB, DNS zone, object storage, volume backend.
- Quy trình cài đặt/khôi phục theo đúng thứ tự dependency và kiểm tra sau triển khai.

Ví dụ cấu hình **minh họa** của một release DNS trong repository GitOps:

```yaml
# Đây là ví dụ cấu hình mong muốn, không phải schema áp dụng trực tiếp
# cho mọi chart CoreDNS.
addon:
  name: cluster-dns
  owner: platform
  source: helm
  chart: dns-chart
  chartVersion: "1.2.3"
  appVersionExpected: "1.11.x"
  valuesFile: environments/prod/dns-values.yaml
  approvalRequired: true
  smokeTests:
    - dns-service-resolution
    - dns-external-resolution
```

Trường `addon` do nhóm vận hành tự quy ước; không phải Kubernetes API resource. Phiên bản chỉ để minh họa cấu trúc inventory, **không phải đề xuất cài một bản CoreDNS/charts cụ thể**. Trong thực tế, chart và phiên bản phải lấy từ nguồn release được kiểm chứng của add-on hoặc nhà cung cấp.

### 3.2. Tránh drift và sửa trực tiếp ngoài ý muốn

Nếu Deployment add-on được quản lý bởi Helm/GitOps, `kubectl edit deployment ...` là thay đổi **trực tiếp trên live state**. Controller reconcile có thể ghi đè; lần nâng cấp kế tiếp có thể xóa sửa đổi mà không ai nhớ. Quy trình bình thường:

```mermaid
flowchart LR
    PR["PR cấu hình/chart version"] --> REV["Review: compatibility, security, rollback"]
    REV --> CI["Validate schema + render/diff"]
    CI --> CD["GitOps/Helm/provider apply theo change"]
    CD --> CL["Cluster thực tế"]
    CL --> MON["Health, metric và smoke test"]
    MON -.->|Drift / lỗi| PR
```

Nếu phải sửa khẩn cấp trực tiếp để khôi phục dịch vụ, cần ghi lại mốc thời gian, tài nguyên/field đã đổi, lý do và cập nhật **nguồn cấu hình chính thức** để tránh drift hoặc bị controller đảo ngược. Có những managed add-on **không cho phép** sửa trực tiếp hoặc chỉ cho phép chỉnh qua trường được hỗ trợ.

### 3.3. ConfigMap, Secret và cấu hình runtime

- **ConfigMap:** không phù hợp để chứa credential; thay đổi ConfigMap không đồng nghĩa mọi process đã nạp cấu hình mới. Giá trị đưa qua environment variable thường chỉ đọc khi container khởi động; volume projection có thể cập nhật bất đồng bộ, nhưng ứng dụng phải hỗ trợ reload.
- **Secret:** phải được bảo vệ bằng RBAC, mã hóa và giới hạn người có quyền; khi backup phải bảo vệ khóa và quy trình rotation.
- **Helm values/CR spec:** chart upgrade hoặc operator reconcile có thể thay nhiều object. Kiểm tra diff và field ownership.
- **Admission webhook:** certificate, `caBundle`, Service endpoint và `failurePolicy` quyết định liệu request vào API có bị chặn khi webhook không sẵn sàng.
- **Node add-on:** thay DaemonSet CNI/CSI có thể ảnh hưởng mọi Node, đặc biệt khi rollout nhiều Pod đồng thời; giới hạn tốc độ rollout và bảo đảm phiên bản hỗ trợ Node OS/kernel.

Một cấu hình được API server chấp nhận **chưa chứng minh** add-on đã nạp và vận hành với cấu hình đó. Cần đọc trạng thái rollout và thực hiện thử nghiệm theo chức năng.

## 4. Quản lý phiên bản và ma trận tương thích

### 4.1. Đừng nâng cấp chỉ vì có image mới

Trước khi đổi phiên bản add-on, kiểm tra:

| Cặp tương thích | Điều cần xác minh |
| --- | --- |
| Kubernetes API ↔ add-on | Add-on có hỗ trợ Kubernetes minor version hiện tại và mục tiêu không? |
| Chart ↔ image/controller | Chart mặc định triển khai app/sidecar/CRD nào, có thay đổi cấu trúc values không? |
| CRD schema ↔ custom resources | Có thêm/bỏ field, chuyển served/storage version, conversion webhook hay migration dữ liệu không? |
| CSI ↔ kubelet/Node/backend | CSI node plugin, external sidecar, OS/kernel, filesystem và driver cloud/backend có tương thích không? |
| CNI ↔ kernel/kube-proxy/dataplane | eBPF/kernel features, IPAM, routing, NetworkPolicy và chế độ thay kube-proxy |
| DNS ↔ Service/network | DNS Service IP, tên miền cluster, upstream resolver, cache và chính sách network |
| Metrics API ↔ HPA | `metrics.k8s.io`/adapter có sẵn, metric đúng và scaling behavior có tiếp tục hoạt động? |
| Webhook/API aggregation ↔ TLS | CA trust, certificate, DNS Service, APIService availability và timeout |
| Add-on ↔ IaC/provider | Cơ chế managed add-on có hỗ trợ override và đường nâng cấp cụ thể không? |

Kubernetes có chính sách **version skew** cho các thành phần lõi, nhưng không suy ra mọi add-on phải trùng minor version với kube-apiserver. Mỗi nhà phát hành add-on có **compatibility matrix** riêng. Một chart version cũng không nhất thiết bằng ứng dụng version.

### 4.2. Thứ tự thay đổi cần dựa trên dependency

Không có một thứ tự tuyệt đối cho tất cả cụm, nhưng các quy tắc thực tế gồm:

1. Kiểm tra add-on hiện tại hỗ trợ **control plane version mục tiêu** trước khi nâng control plane; nếu nhà cung cấp yêu cầu add-on chuẩn bị trước, làm theo ma trận đó.
2. Sau nâng control plane, cập nhật các add-on còn cần nâng **theo thứ tự được nhà cung cấp và phụ thuộc xác nhận**; giữ khả năng hoạt động cho kubelet/Node ở các phiên bản đang tồn tại trong quá trình rolling upgrade.
3. Với CNI và CSI, xem phiên bản cả controller và node plugin, thứ tự rollout, số Node có thể cập nhật đồng thời và tác động đến Pod đang chạy.
4. Với CRD/operator, phải xác minh **served versions**, **storage version**, conversion webhook và công cụ migration trước khi loại bỏ API cũ.
5. Với admission webhook hoặc APIService, bảo đảm endpoint/certificate sẵn sàng trong lúc đổi, vì có thể ảnh hưởng cả thao tác sửa resource cần thiết để khắc phục.
6. Test các hành vi quan trọng sau từng lớp thay đổi, không gộp nhiều add-on phụ thuộc nhau vào một thay đổi lớn nếu chưa có kế hoạch rollback tương ứng.

### 4.3. Trường hợp CRD và conversion webhook

Khi đổi một CRD, cần phân biệt:

- `spec.versions[].served`: phiên bản API còn được cho client sử dụng.
- `spec.versions[].storage`: phiên bản mới dùng để lưu object.
- `status.storedVersions`: danh sách phiên bản dữ liệu từng được lưu; việc bỏ phiên bản cũ có thể đòi **storage migration** được kiểm chứng.
- `spec.conversion` và webhook tương ứng: nếu webhook không khả dụng hoặc chứng chỉ sai, đọc/ghi CR có thể thất bại.

**Không xóa phiên bản CRD cũ hoặc CRD cả cụm chỉ vì chart mới không còn khai báo nó.** Xóa CRD có thể xóa custom resources tương ứng, gây mất cấu hình/trạng thái điều khiển và khó phục hồi. Helm rollback cũng **không tự động hoàn tác** migration CRD hoặc khôi phục CR đã mất.

Ví dụ lệnh đọc:

```bash
kubectl get crds
kubectl get crd <crd-name> -o yaml
kubectl get apiservices
kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations
```

`<crd-name>` phải thay bằng CRD thực tế. Sau khi xác định group/resource của CRD, mới lập danh sách custom resource theo đúng scope namespace/cluster và chính sách lưu giữ dữ liệu.

### 4.4. Tính toàn vẹn của artifact và supply chain

Đối với add-on có quyền rộng (CNI, CSI, admission, certificate controller), cần:

- Dùng nguồn chart/image được phê duyệt, kiểm tra checksum/signature/SBOM nếu quy trình yêu cầu.
- Ghim artifact version/digest để có thể triển khai lại cùng nội dung.
- Kiểm tra `securityContext`, capabilities, host mounts, RBAC và cloud identity thay đổi giữa các bản.
- Tránh cài chart từ repo tùy ý trong khi incident.
- Ghi rõ thay đổi RBAC, CRD cluster-scoped và cloud IAM vào change review.

Mức độ ưu tiên của yêu cầu bảo mật phụ thuộc chính sách tổ chức, nhưng ít nhất cần biết **version nào đang chạy, từ đâu và bằng cấu hình gì**.

## 5. Quy trình thay đổi add-on có kiểm soát

### 5.1. Trước thay đổi: phải có đường phục hồi

Một kế hoạch thay đổi cần mô tả:

1. **Phạm vi:** add-on, cluster/namespace, nhóm workload có thể bị ảnh hưởng; có canary/staging phù hợp không?
2. **Version hiện tại/mục tiêu:** chart/app/sidecar/CRD API version, nguồn phát hành và ma trận hỗ trợ.
3. **Delta cấu hình:** values, CRD/schema, RBAC, ServiceAccount, DaemonSet strategy, NetworkPolicy, Secret/certificate.
4. **Điểm khôi phục:** Git revision, release history, backup CR/Secret cần thiết, snapshot dữ liệu bền vững và cấu hình hạ tầng.
5. **Tác động & cửa sổ:** có đủ Pod/Node capacity, PDB, deadline và điều kiện ngừng tiến độ.
6. **Kiểm thử:** lệnh quan sát, smoke test chức năng, error budget và mục tiêu thời gian phát hiện.
7. **Rollback/roll-forward:** điều kiện dùng mỗi phương án; đặc biệt với CRD/data migration.
8. **Người chịu trách nhiệm:** platform, network, security, storage, on-call dịch vụ và quyền thực hiện.

Nếu một nâng cấp không hỗ trợ downgrade schema, “rollback” có thể yêu cầu **khôi phục dữ liệu từ backup hoặc roll-forward sửa lỗi**. Không hứa có thể quay về phiên bản cũ chỉ vì lệnh `helm rollback` tồn tại.

### 5.2. Render và review thay đổi trước khi triển khai

Trong môi trường dùng Helm, ví dụ **minh họa**:

```bash
# Chỉ đọc hoặc render output: thay tên release/chart/version bằng giá trị thật.
helm list -A
helm history <release-name> -n <namespace>
helm get values <release-name> -n <namespace> --all

helm template <release-name> <chart-ref> \
  --namespace <namespace> \
  --version <target-chart-version> \
  -f <reviewed-values.yaml>
```

`helm template` render manifest trên máy client; kết quả này **chưa bảo đảm** API admission, CRD hoặc backend sẽ chấp nhận khi triển khai. Phải kết hợp schema validation, diff (nếu có công cụ), kiểm tra RBAC/cluster-scoped resources, dry-run được hỗ trợ và thử nghiệm trong môi trường phù hợp.

Đừng chạy `helm upgrade` trên release do GitOps/provider quản lý nếu nguồn điều khiển thực sự thuộc nơi khác. Với managed add-on, dùng CLI/API/console được hỗ trợ của nhà cung cấp và theo dõi trạng thái qua cả provider lẫn Kubernetes.

### 5.3. Triển khai theo bước nhỏ và kiểm tra chức năng

Một quy trình điển hình:

```mermaid
flowchart TD
    A["Inventory + compatibility + owner"] --> B["Backup/restore point xác minh được"]
    B --> C["Review config và render/diff"]
    C --> D["Test trên staging hoặc canary được hỗ trợ"]
    D --> E{"Đạt test và phê duyệt?"}
    E -->|Không| F["Điều chỉnh kế hoạch; giữ phiên bản hiện tại"]
    E -->|Có| G["Apply bằng nguồn quản lý chính thức"]
    G --> H["Theo dõi rollout + API + chức năng"]
    H --> I{"SLO/health đạt?"}
    I -->|Có| J["Ghi version/config thực tế và hoàn tất change"]
    I -->|Không| K["Dừng thay đổi; rollback hoặc roll-forward theo ma trận"]
    K --> L["Kiểm tra lại dữ liệu, CRD, workload và dependency"]
```

Nếu add-on có DaemonSet (CNI, CSI), chú ý `updateStrategy`, `maxUnavailable`, PodDisruptionBudget nếu liên quan và tác động đến Node. Với DNS, có thể có nhiều replica và PodDisruptionBudget, nhưng phải kiểm tra placement trên nhiều Node. Với admission webhook, lỗi có thể ảnh hưởng request API ngay cả khi Deployment trông khỏe.

**Không dùng một tín hiệu `kubectl rollout status` làm tiêu chí hoàn thành duy nhất**. Rollout Deployment hoàn tất không xác nhận DNS resolve, HPA metric, volume attach/mount hoặc custom controller reconciliation.

## 6. Backup và phục hồi: phải xác định rõ “khôi phục cái gì”

### 6.1. Bốn lớp dữ liệu cần bảo vệ

| Lớp | Chứa gì? | Phương án phục hồi |
| --- | --- | --- |
| **Nguồn cấu hình** | GitOps manifests, Helm chart/values, provider add-on settings, CR spec, IAM/IaC | Pin revision/artifact và apply lại bằng nguồn có thẩm quyền |
| **Trạng thái Kubernetes API** | Deployment, CRD/CR, ConfigMap, Secret, Role/Binding, webhook configuration, APIService, release metadata | Backup/snapshot được hỗ trợ; xuất và khôi phục theo thứ tự/owner phù hợp |
| **Dữ liệu và khóa bền vững** | PVC/PV, snapshot, database, TLS private keys, CA, external secret store | Backup độc lập có mã hóa, quản lý khóa, restore test, ràng buộc filesystem/driver |
| **Trạng thái ngoài cluster** | Cloud IAM, LB, DNS, network/security group, volume backend, registry, cloud add-on config | IaC/provider backup và quy trình khôi phục của nền tảng |

**Backup etcd không thay thế mọi lớp trên.** Snapshot etcd có thể bảo vệ phần lớn trạng thái Kubernetes API ở cụm tự quản lý khi được tạo đúng phương pháp và bảo vệ khóa; nó không tự chứa volume backend, database của ứng dụng, artifact registry hoặc tài nguyên cloud nằm ngoài API.

Trên cluster managed, người vận hành thường **không có quyền truy cập etcd hoặc snapshot trực tiếp**, và phải dùng giải pháp backup Kubernetes được hỗ trợ, GitOps/IaC, cơ chế snapshot dữ liệu và cam kết phục hồi của nhà cung cấp. Không tự dùng quy trình restore etcd của kubeadm trên control plane do provider quản lý.

### 6.2. Khôi phục add-on khác với cài lại chart

Ví dụ cài lại operator nhưng quên CRD/CR:

- Operator Deployment có thể `Available=True`.
- Nhưng custom resource khai báo workload bị mất, controller không có đối tượng để reconcile.
- Hoặc CR vẫn còn nhưng schema/storage version cũ không tương thích với controller mới.
- Hoặc Secret chứa khóa CA bị thay, khiến webhook hoặc certificate chain không còn tin cậy.
- Hoặc PV/backend không có dữ liệu cần thiết mặc dù PVC `Bound`.

Vì vậy, **recovery point** phải gồm các object và khóa phù hợp cùng **phiên bản có thể đọc được chúng**. Cần biết controller nào có thể tái tạo resource con từ CR/desired state và resource nào là dữ liệu không thể tái tạo.

### 6.3. Thực hành backup an toàn

Khi thiết kế backup, ghi rõ:

- **RPO** (Recovery Point Objective): tối đa bao nhiêu dữ liệu/cấu hình được phép mất.
- **RTO** (Recovery Time Objective): thời gian tối đa cần phục hồi năng lực add-on.
- Phạm vi cluster, namespace, resource loại nào, label/owner và CRD/CR liên quan.
- Lịch và vị trí backup, retention, mã hóa, quyền đọc, khả năng khôi phục nếu cluster nguồn chết.
- Sự nhất quán giữa snapshot volume và database; backup ứng dụng có thể cần quiesce/transaction-aware snapshot.
- Khóa mã hóa và certificate phải có phương án phục hồi độc lập, không lưu cùng nơi với bản backup không được bảo vệ.
- Kiểm chứng backup **restore được** trên môi trường cô lập. File backup tồn tại chưa phải bằng chứng khôi phục thành công.

Một inventory cho cơ chế backup có thể như sau:

```yaml
# Ví dụ metadata vận hành, không phải Kubernetes resource
recoveryPlan:
  addon: certificate-controller
  owners:
    - platform
    - security
  restoreInputs:
    - git-revision
    - helm-chart-and-values
    - crd-and-custom-resource-backup
    - encrypted-secret-and-ca-key-backup
  externalDependencies:
    - dns-provider-credentials
    - outbound-access-to-issuer
  verification:
    - api-webhook-available
    - existing-certificates-readable
    - test-certificate-renewal
  rpo: defined-by-service-owner
  rto: defined-by-service-owner
```

Đây là sơ đồ quản trị ví dụ; RPO/RTO thực tế phải là giá trị đo được và được chủ sở hữu dịch vụ chấp nhận, không chỉ một chuỗi mô tả.

### 6.4. Khi restore etcd hoặc backup Kubernetes

Với cụm tự quản lý, etcd snapshot/restore là thao tác **control plane cấp cao**. Phải có runbook tương ứng phiên bản, hiểu topology nhiều thành viên, chứng chỉ, endpoint, dữ liệu cluster và kế hoạch cô lập/khởi động lại. Không chạy lệnh restore vào cluster đang hoạt động chỉ để sửa một add-on thông thường.

Với công cụ backup Kubernetes như Velero hoặc giải pháp tương đương, cần đánh giá:

- Công cụ có hỗ trợ loại resource, CRD, cluster-scoped object, volume snapshot/file backup cần thiết không?
- CRD và controller phải được restore theo thứ tự nào để tránh validation/conversion webhook lỗi?
- Những resource do provider quản lý có được phép restore thủ công không?
- Secret, ServiceAccount token, cloud identities và LB có cần cấp lại trên cluster đích không?
- Những object có định danh/UID/`resourceVersion`/`status` đặc thù có nên phục hồi y nguyên hay để controller tái tạo?
- StorageClass/CSI driver và volume snapshot có tương thích vùng/cluster đích không?

Một bản sao YAML `kubectl get -o yaml` để đọc **không mặc nhiên** là manifest có thể `apply` trở lại: metadata do server quản lý, status và tham chiếu hạ tầng có thể cần được loại bỏ hoặc chuyển đổi theo công cụ backup/restore. Không mặc định áp lại toàn bộ object nội bộ control plane khi đã khôi phục cluster mới.

## 7. Thiết kế rollback và roll-forward có thực chất

### 7.1. Cái gì rollback được, cái gì không?

| Thay đổi | Khả năng quay về | Giới hạn |
| --- | --- | --- |
| Image/ConfigMap của Deployment được quản lý bằng manifest | Thường có thể khôi phục Git revision và rollout lại | Phải bảo đảm image cũ đọc được dữ liệu/config mới |
| Helm chart/release | Có thể có lịch sử Helm để `helm rollback` | CRD migration, side effects, dữ liệu ngoài cluster và cloud config không tự đảo ngược |
| CSI/CNI phiên bản mới | Chỉ khi nhà cung cấp cho phép downgrade | Runtime/kernel/driver state trên Node và dữ liệu attach có thể không tương thích |
| CRD schema/storage version | Có thể cần migration/restore riêng | Hạ API version có thể làm mất dữ liệu hoặc khiến CR không đọc được |
| CA/certificate và Secret | Cần backup hoặc rotation plan | Đổi khóa gốc có thể phá trust của webhook/client |
| Resource ngoài cluster (LB, volume, IAM) | Theo IaC/provider recovery procedure | Một số xóa/di chuyển dữ liệu không thể hoàn nguyên trực tiếp |

**Helm rollback chỉ là một bước** trong chiến lược phục hồi. Nó không thay thế database backup, snapshot PV, trạng thái CR hoặc xử lý khóa. Nếu chart dùng CRD đặt trong thư mục `crds/`, hành vi lifecycle của CRD cũng khác các template thông thường; cần đọc chính xác cách chart quản lý chúng.

### 7.2. Hình dạng một rollback Helm (chỉ để nhận biết)

```bash
# Quan sát release history:
helm history <release-name> -n <namespace>

# Thao tác thay đổi, chỉ dùng khi plan cho phép downgrade
# và đã đối chiếu migration CRD/dữ liệu:
helm rollback <release-name> <known-good-revision> \
  -n <namespace> \
  --wait \
  --timeout 10m
```

Không thực hiện rollback nếu release đang chịu quản lý bởi GitOps mà chưa cập nhật desired state tương ứng: controller có thể đẩy lại version lỗi. Với managed add-on, dùng cơ chế rollback/rollback version được nhà cung cấp hỗ trợ; có thể không có đường downgrade.

### 7.3. Khi không thể downgrade

Chọn **roll-forward fix** khi schema/dữ liệu đã migrate theo hướng không hỗ trợ quay lại, hoặc provider chỉ hỗ trợ tiến lên. Trong khi sửa:

1. Giảm phạm vi tác động nếu có cách cô lập an toàn (chẳng hạn tạm dừng rollout các Node còn lại).
2. Khôi phục chức năng quan trọng bằng phiên bản đã sửa tương thích với trạng thái dữ liệu hiện có.
3. Giữ backup và audit trail của các thay đổi CRD/Secret/IAM.
4. Kiểm tra những tài nguyên được tạo trong khoảng add-on lỗi có cần reconcile hay không.
5. Xác nhận metric chức năng, không chỉ Deployment mới `Ready`.

Đôi khi giải pháp an toàn là **phục hồi cả môi trường từ backup có tính nhất quán** hoặc dựng cluster mới theo runbook DR. Quyết định phải có người sở hữu dữ liệu/control plane tham gia.

## 8. Quan sát và chẩn đoán add-on khi có sự cố

### 8.1. Quy trình đọc cơ bản

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl -n kube-system get deployments,daemonsets,statefulsets
kubectl -n kube-system get pods -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Khi biết đúng tên và namespace add-on:
kubectl -n kube-system describe deployment coredns
kubectl -n kube-system rollout status deployment/coredns --timeout=90s
kubectl -n kube-system logs deployment/coredns --all-containers --tail=200 --timestamps
```

Những lệnh `coredns` chỉ áp dụng nếu cluster có Deployment tên đó ở `kube-system`. Đối với DaemonSet CNI/CSI hoặc namespace khác, thay bằng object và namespace thực; để đọc log chính xác của một container, nên chỉ định Pod và `-c`. Một Deployment có nhiều replica có thể cần xem log của **từng Pod**, không thể dựa vào một kết quả tổng hợp.

Sự hiện diện của Pod add-on không xác nhận năng lực nó cung cấp. Cần kiểm tra các lớp sau:

| Lớp | Tín hiệu đáng tin |
| --- | --- |
| Kubernetes object | `metadata.generation`, `status.observedGeneration`, rollout status, desired/available replica, conditions |
| API registration | CRD `Established`, APIService `Available`, webhook Service/EndpointSlice/certificate |
| Pod và Node | `Ready`, restart count, Event, CPU/memory, liveness/startup, topology/taints |
| Thành phần phụ thuộc | Cloud API/IAM, backend storage, registry, external DNS/LB, webhook CA |
| Chức năng thực | Resolve DNS, tạo Pod sandbox, attach/mount PVC, đọc metrics, reconcile CR, cấp chứng chỉ |
| Ảnh hưởng workload | Pod Pending/ContainerCreating, 5xx, timeout, HPA không scale, queue backlog, incidents |

### 8.2. CoreDNS: DNS của Pod không phân giải

**Dấu hiệu:** ứng dụng nhận `no such host` hoặc timeout khi truy tên Service; Pod CoreDNS có thể vẫn Running.

Kiểm tra:

```bash
kubectl -n kube-system get service
kubectl -n kube-system get endpointslices
kubectl -n kube-system get deployment coredns -o wide
kubectl -n kube-system logs deployment/coredns --tail=100
```

Những lệnh này cần lọc đúng Service DNS và Pod thực tế. Trên cluster thử nghiệm, dùng một **Pod kiểm tra đã được cấp quyền** để thử phân giải tên Service và hostname ngoài cluster bằng công cụ DNS phù hợp. Kết hợp NetworkPolicy, CNI, upstream resolver, `Corefile`, cấu hình cluster domain, cache và endpoint của CoreDNS.

Nếu CoreDNS mất khả dụng, không có nghĩa API server chết; một số command dùng API IP trực tiếp vẫn chạy trong khi ứng dụng không giải được DNS. Đừng sửa Corefile hoặc xóa Pod DNS trước khi lưu bản cấu hình và xác định người sở hữu add-on.

### 8.3. CNI: Pod không tạo được sandbox hoặc mất kết nối

**Dấu hiệu:** `FailedCreatePodSandBox`, CNI plugin timeout, IPAM hết địa chỉ, network route/NetworkPolicy sai; một số Node bị ảnh hưởng nhiều hơn các Node khác.

Kiểm tra `kubectl describe pod` ở Pod lỗi, Node nó đang/định được gán, DaemonSet CNI, logs đúng container/node, kernel/network compatibility và cluster IP capacity. CNI có quyền thao tác mạng Node; **rollout hàng loạt CNI** có thể làm mất connectivity của cả cluster, kể cả khả năng dùng công cụ để rollback. Cần staging/canary, giới hạn batch và phương án truy cập hạ tầng ngoài API server khi mạng cluster lỗi.

Không đồng nhất mất kết nối Service với CNI lỗi: kube-proxy/dataplane, NetworkPolicy, DNS và Ingress cũng có thể là nguyên nhân.

### 8.4. CSI: PVC/Pod không cấp phát, attach hoặc mount được

**Dấu hiệu:** PVC `Pending` với `ProvisioningFailed`, Pod `ContainerCreating` với `FailedAttachVolume`/`FailedMount`, multi-attach khi Pod StatefulSet chuyển Node.

Đọc PVC/PV/StorageClass, Pod Event, CSI controller/node DaemonSet và VolumeAttachment **nếu driver yêu cầu attach**:

```bash
kubectl -n app get pvc
kubectl -n app describe pvc <claim-name>
kubectl -n app describe pod <pod-name>
kubectl get storageclasses
kubectl get csidrivers
kubectl get csinodes
kubectl get volumeattachments.storage.k8s.io
```

Không phải mọi CSI driver dùng VolumeAttachment. Các trường hợp lỗi có thể do quota backend, IAM, topology, driver mismatch, filesystem, `mountOptions`, node plugin hoặc writer cũ chưa dừng. **Không xóa PVC/PV/VolumeAttachment và không force detach** chỉ để sửa đèn đỏ; cần xác minh dữ liệu và fencing.

### 8.5. Metrics Server và HPA

`kubectl top` lỗi hoặc HPA báo không lấy được CPU/memory metric là tín hiệu cần xem metrics pipeline:

```bash
kubectl top nodes
kubectl top pods -n app
kubectl get apiservice v1beta1.metrics.k8s.io -o yaml
kubectl -n app describe hpa <hpa-name>
```

APIService tên trên là tên thường gặp cho Metrics API, nhưng phải xác minh thành phần và phiên bản trong cluster. Đối chiếu logs metrics server, certificate/kubelet scrape, network và trạng thái `Available` của APIService. HPA có thể giữ mức replica hoặc không tính toán được theo điều kiện lỗi metric và thuật toán cụ thể; đừng khẳng định mọi HPA lập tức scale về một mức cố định khi metrics mất.

### 8.6. Admission webhook hoặc API aggregation gây lỗi thao tác

**Dấu hiệu:** tạo/sửa Deployment, Pod hoặc CR thất bại với thông báo `failed calling webhook`, x509, timeout hoặc `no endpoints available`; có thể ảnh hưởng cả khả năng khắc phục.

```bash
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get apiservices
kubectl get endpointslices -A
```

Đọc `clientConfig`, `caBundle`, `timeoutSeconds`, `failurePolicy`, selector và Service của webhook; kiểm tra controller Pod/Service/EndpointSlice, certificate expiry và mạng. **Không đổi `failurePolicy: Ignore` hoặc xóa webhook trên production chỉ để “mở khóa” API** nếu chưa đánh giá tác động policy/security và có người chịu trách nhiệm phê duyệt. Với CRD conversion webhook, lỗi có thể làm không đọc được CR; workaround có thể rủi ro hơn lỗi ban đầu.

## 9. Các kịch bản vận hành điển hình

### Kịch bản A: nâng DNS chart xong, Pod mới không phân giải Service

**Bằng chứng:** rollout DNS hoàn tất, nhưng smoke test từ Pod trả NXDOMAIN/timeout, các ứng dụng tăng DNS errors. Manifest chart thay Corefile/upstream hoặc Service targetPort.

**Nhận định:** Pod `Ready` không phản ánh chức năng DNS theo mọi đường truy cập; cần xác định thay đổi thực tế so với baseline, log CoreDNS, CNI/NetworkPolicy và Service endpoints.

**Hành động:** dừng thay đổi kế tiếp, phục hồi cấu hình hoặc release tương thích qua công cụ sở hữu, xác minh DNS ở nhiều Node/namespace và kiểm tra traffic sau phục hồi. Nếu có thay đổi CRD/data, không tự xem rollback Helm là đủ.

### Kịch bản B: nâng CSI driver, Pod có PVC báo FailedMount

**Bằng chứng:** CSI controller mới chạy ổn, nhưng một số CSI node DaemonSet chưa cập nhật trên Node khác hoặc backend credential không hợp lệ; Pod `ContainerCreating` và Event báo mount timeout.

**Nhận định:** phải kiểm tra đủ controller/sidecar/node plugin/version backend, topology Node và VolumeAttachment nếu áp dụng; một Deployment controller Ready không chứng minh Node plugin hoạt động.

**Hành động:** dừng rollout trên Node còn lại, giữ volume an toàn, đối chiếu supported version matrix và log; khôi phục phiên bản hỗ trợ theo runbook, xác minh ứng dụng đọc/ghi đúng và không có double writer.

### Kịch bản C: HPA không scale sau khi nâng Metrics Server

**Bằng chứng:** Metrics Server Pod Running nhưng `kubectl top` báo lỗi, APIService `Available=False` hoặc HPA `FailedGetResourceMetric`.

**Nhận định:** metrics pipeline có thể lỗi discovery/TLS/communication với kubelet. Mất metric làm autoscaling không vận hành như dự kiến dù ứng dụng hiện vẫn phục vụ.

**Hành động:** kiểm tra APIService, Metrics Server logs, TLS/Node connectivity, khôi phục phiên bản/cấu hình và theo dõi HPA quyết định scale lại. Có thể cần phương án giữ capacity tạm thời được phê duyệt.

### Kịch bản D: webhook hết hạn certificate, API request thất bại

**Bằng chứng:** Deployment/cert controller của webhook Running, nhưng `kubectl apply` trả lỗi x509 hoặc `failed calling webhook`, Service endpoint không hợp lệ.

**Nhận định:** certificate trust và khả năng tới webhook là thành phần của chức năng API. Không phải lỗi scheduler/Pod image của ứng dụng.

**Hành động:** khôi phục/renew certificate theo cơ chế add-on, bảo đảm CA bundle đồng bộ và kiểm tra request test. Nếu fail-closed là chủ đích của policy, không tự chuyển fail-open chỉ để thao tác tiếp.

### Kịch bản E: nâng operator làm CRD conversion thất bại

**Bằng chứng:** operator mới Ready nhưng `kubectl get <custom-resource>` lỗi conversion webhook hoặc version không còn được served; CR hiện hữu vẫn chứa dữ liệu cần được migrate.

**Nhận định:** vấn đề compatibility CRD/storage version/conversion; rollback image không chắc đọc lại được CR đã chuyển đổi.

**Hành động:** dừng tự động reconcile/migration theo runbook, lấy backup phù hợp và dùng lộ trình migration được nhà phát hành hỗ trợ; xác minh CR/CRD/schema, trạng thái đối tượng và tài nguyên phụ thuộc sau khắc phục.

### Kịch bản F: sửa ConfigMap trực tiếp nhưng GitOps đưa lỗi trở lại

**Bằng chứng:** operator được sửa bằng `kubectl edit` để tạm phục hồi, vài phút sau ConfigMap/Deployment lại đổi về phiên bản trước.

**Nhận định:** tồn tại nguồn cấu hình mong muốn khác đang reconcile. Cần xác định release/ứng dụng GitOps/owner và commit chịu trách nhiệm.

**Hành động:** cập nhật cấu hình ở nguồn chính thức, review/deploy phiên bản đã kiểm tra rồi xác minh drift không trở lại. Tránh tắt controller GitOps chỉ để giữ một live edit không được kiểm soát.

## 10. Thực hành trong môi trường thử nghiệm

### 10.1. Bài lab quan sát và lập inventory

Trên cluster lab hoặc môi trường đã được cấp quyền, chọn **một add-on có mức tác động thấp và có khả năng khôi phục**. Không chọn CNI, CSI của production hay admission webhook đang kiểm soát chính sách bảo mật cho thử nghiệm đầu tiên.

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespaces
kubectl -n kube-system get deployments,daemonsets
kubectl get apiservices
kubectl get crds
helm list -A
```

Từ kết quả, viết bảng inventory cho một add-on: owner, version hiện tại, image, chart/CRD, Git revision, ServiceAccount/RBAC, dependency, smoke test và restore inputs. Lệnh `helm list` chỉ có ích khi Helm cài đặt và release được ghi nhận qua Helm.

### 10.2. Chuẩn bị thay đổi có thể phục hồi

Trong lab, dùng một release **không thiết yếu** của chính bạn, ví dụ `demo-addon` ở namespace `lab-addons`. Chuẩn bị chart/values đã biết, bản backup manifest/CR/Secret liên quan và cách đưa lại vào trạng thái trước thử nghiệm. Mọi lệnh có placeholder dưới đây cần thay bằng giá trị thật.

```bash
# Đọc, không thay đổi:
helm status demo-addon -n lab-addons
helm history demo-addon -n lab-addons
helm get values demo-addon -n lab-addons --all

# Render để review:
helm template demo-addon <chart-ref> \
  -n lab-addons \
  --version <target-chart-version> \
  -f <reviewed-values.yaml>
```

Không lưu raw Secret trong repo lab hoặc đầu ra chia sẻ công khai. Helm release history hỗ trợ xem revision, nhưng vẫn phải có backup riêng cho resource ngoài phạm vi Helm.

### 10.3. Nâng cấp thử và quan sát

Lệnh sau **thay đổi cluster**, chỉ chạy trong lab và khi đã xác minh chart, namespace, quyền cùng điều kiện rollback:

```bash
helm upgrade demo-addon <chart-ref> \
  -n lab-addons \
  --version <target-chart-version> \
  -f <reviewed-values.yaml> \
  --wait \
  --timeout 10m
```

`--wait` giúp Helm chờ một số điều kiện readiness theo cơ chế của Helm; nó **không** thay smoke test chức năng hay kiểm tra API/CRD. Nếu upgrade thất bại, đừng mặc định chạy rollback trên mọi bản: trước hết xác minh có migration schema/data hoặc external side effect không.

Sau đó:

```bash
helm status demo-addon -n lab-addons
helm history demo-addon -n lab-addons
kubectl -n lab-addons get deployments,daemonsets,statefulsets,pods
kubectl -n lab-addons get events --sort-by=.metadata.creationTimestamp
```

Chạy smoke test theo chức năng của release lab và theo dõi metric/error rate. Ghi kết quả cùng version trước/sau và khác biệt cấu hình. Nếu có bài thực hành phục hồi, thao tác quay lại phải dựa trên revision được xác minh tương thích và backup của chính lab.

### 10.4. Diễn tập mất add-on và kiểm chứng restore

Trong **môi trường cô lập được phép**, có thể tạo tình huống add-on không phục vụ chức năng (ví dụ cấu hình endpoint test sai) rồi phục hồi về Git/Helm revision trước đó. Không xóa CRD/PVC của hệ thống đang có dữ liệu để giả lập thảm họa.

Một lần diễn tập đạt khi:

1. Biết chính xác config và version trước khi hỏng.
2. Phát hiện lỗi bằng **smoke test chức năng**, không chỉ Pod Ready.
3. Khôi phục theo source-of-truth và có thể xác minh resource/Secret/CR còn nhất quán.
4. Không phát sinh drift; controller không tự đẩy cấu hình lỗi trở lại.
5. RTO/RPO của bài tập được đo thực tế; bài học được đưa vào runbook.

## 11. Checklist phát hành, phục hồi và các bẫy thường gặp

### 11.1. Checklist trước khi cập nhật add-on

- **Ownership:** ai quản lý release và ai có quyền thay? Managed service, Helm, GitOps hay operator?
- **Compatibility:** Kubernetes API, kubelet/Node, CRD/API version, sidecar, kernel, CSI/CNI/backend đã được đối chiếu?
- **Nguồn cấu hình:** version/chart/image digest, values, CR specs, external IAM và Secret references được lưu, review và có lịch sử?
- **Phụ thuộc:** ảnh hưởng DNS, Pod network, Service, storage, admission và HPA nào trong quá trình thay?
- **Blast radius:** có thể kiểm thử staging/canary hay rollout giới hạn không? Có khả năng vẫn truy cập cluster khi mạng/add-on lỗi?
- **Data safety:** backup CRD/CR, Secret/key, PV/database và tài nguyên ngoài cluster có đầy đủ, mã hóa và đã thử restore?
- **Rollback:** chart/app có thể downgrade không? CRD/data migration có đường quay về nào? Khi nào phải roll-forward?
- **Khả dụng:** PDB, replica, zone placement, capacity và thời gian bảo trì có đáp ứng?
- **Kiểm chứng:** smoke test chức năng, APIService/webhook, metric, error rate và ngưỡng dừng thay đổi đã rõ?
- **Audit:** người phụ trách, change ID, thời điểm, manifest diff và version cuối được lưu?

### 11.2. Những hiểu nhầm nguy hiểm

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Add-on là Pod nên rollout Ready là thành công.” | Cần smoke test DNS, network, CSI, API, metric hay reconcile theo chức năng |
| “Chart version chính là Kubernetes version.” | Chart, ứng dụng, sidecar, CRD và Kubernetes có lịch tương thích riêng |
| “Helm rollback sẽ hoàn tác cả CRD và database.” | Helm không tự undo mọi CRD migration, external side effect và dữ liệu bền vững |
| “Backup etcd có cả PV và cloud load balancer.” | Snapshot API state không thay thế backup backend storage và tài nguyên ngoài cluster |
| “Managed cluster cho phép sửa mọi add-on bằng kubectl.” | Provider có thể hạn chế hoặc tự reconcile; phải dùng API/cơ chế được hỗ trợ |
| “Sửa ConfigMap trực tiếp là source of truth.” | GitOps/Helm/operator có thể ghi đè; thay đổi phải quay về nguồn cấu hình chính thức |
| “Metrics Server lỗi thì ứng dụng chắc chắn đã chết.” | Ứng dụng có thể đang phục vụ; autoscaling/observability mới bị ảnh hưởng |
| “Không có VolumeAttachment nghĩa là CSI hỏng.” | Một số CSI driver không cần bước controller attach |
| “Webhook fail nên chuyển failurePolicy Ignore luôn.” | Có thể làm mất chính sách admission/security, cần đánh giá và phê duyệt rõ |
| “Xóa CRD rồi cài lại để làm sạch lỗi operator.” | Xóa CRD có thể xóa toàn bộ CR/dữ liệu điều khiển tương ứng |
| “CNI lỗi có thể tự rollback bằng kubectl bất cứ lúc nào.” | Khi mất dataplane hoặc quyền API truy cập Node, cần đường phục hồi ngoài cluster |
| “Có file backup là đủ.” | Phải có khả năng restore được kiểm chứng với đúng version, khóa và dependency |

## 12. Câu hỏi tự kiểm tra

1. Phân biệt một **control-plane component cốt lõi** với **add-on**. Hãy nêu ba add-on và chức năng mà người dùng sẽ mất khi chúng lỗi.
2. Vì sao trước khi đổi phiên bản CoreDNS/CSI cần biết add-on đang được Helm, GitOps hay managed provider quản lý?
3. Một chart Helm đã nâng cấp thành công nhưng custom resources không đọc được do conversion webhook lỗi. Rollback chart liệu có đủ? Vì sao?
4. Những thành phần dữ liệu nào **không** được backup chỉ bằng một bản snapshot etcd?
5. Pod Metrics Server Running nhưng HPA không lấy được metrics. Những nguồn tín hiệu API/ứng dụng nào cần đọc?
6. Khi triển khai DaemonSet CNI, vì sao cần kiểm tra Node/kernel, giới hạn rollout và khả năng truy cập hạ tầng ngoài Kubernetes?
7. Khi webhook certificate hết hạn khiến create Pod bị từ chối, vì sao thay `failurePolicy: Ignore` có thể là hành động rủi ro?
8. Một đội sửa trực tiếp Deployment add-on rồi bị Argo CD đảo lại. Quy trình nào giải quyết gốc vấn đề?
9. Phân biệt rollback một Deployment không lưu dữ liệu với phục hồi operator có CRD/CR, Secret và tài nguyên cloud.
10. Bạn sẽ chứng minh RTO/RPO và “đã phục hồi” của một add-on DNS hoặc storage bằng phép đo nào, ngoài `kubectl get pods`?

**Kết quả cần đạt:** người học quản lý add-on như một phần của vận hành control plane: xác định đúng ownership và nguồn cấu hình, giữ inventory/version tương thích, thay đổi theo dependency và blast radius, backup đủ các lớp dữ liệu, thiết kế rollback/roll-forward thực tế, và xác nhận sức khỏe qua chức năng mà add-on cung cấp. Kubernetes liên tục reconcile trạng thái mong muốn, nhưng **khả năng phục hồi chỉ có thể tin cậy khi cấu hình, phần mềm, dữ liệu và hạ tầng ngoài cluster đều có phương án tái tạo đã được kiểm chứng**.
