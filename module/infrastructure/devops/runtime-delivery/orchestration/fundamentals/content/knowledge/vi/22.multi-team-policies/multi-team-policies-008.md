# Đánh giá khi nào cần tách namespace, tách cụm hoặc tách hạ tầng

Khi nhiều nhóm cùng triển khai ứng dụng trên Kubernetes, câu hỏi quan trọng không chỉ là mỗi nhóm cần bao nhiêu tài nguyên. Cần xác định nhóm nào được phép nhìn thấy hoặc thay đổi tài nguyên của nhóm khác, workload nào có thể dùng chung node, thành phần nào cùng chịu ảnh hưởng khi có sự cố và ai chịu trách nhiệm vận hành từng lớp nền tảng.

Namespace, cluster và hạ tầng là ba mức phân tách khác nhau. Namespace tổ chức và giới hạn tài nguyên bên trong một cluster. Cluster riêng tạo ranh giới độc lập hơn cho API server, control plane, scheduling và chính sách cấp cluster. Hạ tầng riêng có thể tiếp tục tách tài khoản cloud, mạng, node, storage, khóa mã hóa hoặc miền lỗi vật lý. Chọn mức quá thấp có thể để lại quyền truy cập hoặc blast radius lớn hơn mong muốn; chọn mức quá cao làm tăng chi phí và gánh nặng vận hành.

Trong module **DevOps Orchestration Fundamentals**, người học tìm hiểu cách Kubernetes điều phối workload, quản lý tài nguyên, phân quyền và cô lập trên cluster. Bài học này tập trung vào việc đánh giá khi nào cần tách namespace, tách cluster hoặc tách hạ tầng cho nhiều nhóm, dựa trên yêu cầu bảo mật, độ tin cậy, quyền quản trị, hiệu năng và chi phí.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt ranh giới namespace, cluster và hạ tầng.
- Xác định những tài nguyên và control plane được chia sẻ ở từng mô hình.
- Đánh giá mức độ tin cậy giữa các nhóm và yêu cầu multi-tenancy.
- Chọn mức phân tách dựa trên dữ liệu, quyền quản trị, compliance, SLO và failure domain.
- Sử dụng RBAC, ResourceQuota, LimitRange, Pod Security Admission và NetworkPolicy để quản lý tenant trong shared cluster.
- Nhận diện khi nào node pool riêng chưa đủ và khi nào cần cluster hoặc cloud account riêng.
- Ước lượng chi phí, rủi ro vận hành và kế hoạch chuyển đổi khi phân tách môi trường.

## 1. Ba mức phân tách và câu hỏi chúng giải quyết

### Namespace: phân vùng logic trong cùng cluster

Namespace tạo phạm vi tên cho nhiều resource namespaced như Pod, Deployment, Service, ConfigMap, Secret, Role và RoleBinding. Nhờ đó, mỗi nhóm có thể có vùng tài nguyên và quyền thao tác riêng trong cùng cluster.

Namespace phù hợp khi các nhóm có mức độ tin cậy tương đương, dùng chung phiên bản Kubernetes và chính sách nền tảng, đồng thời chấp nhận chia sẻ control plane, node pool hoặc một phần hạ tầng. Có thể áp dụng RBAC theo namespace, quota, LimitRange, Pod Security Admission và NetworkPolicy để kiểm soát hành vi của workload.

Namespace không tạo kernel riêng, không tạo API server riêng và không tự động chặn network giữa các Pod. Các tài nguyên cluster-scoped như Node, Namespace, PersistentVolume, StorageClass, ClusterRole, ClusterRoleBinding và CustomResourceDefinition vẫn thuộc phạm vi chung của cluster. Người có quyền cluster-admin hoặc quyền tạo workload với cấu hình nguy hiểm có thể vượt qua nhiều giả định về phân vùng logic.

### Cluster: phân tách control plane và miền điều phối

Cluster riêng có API server, trạng thái quản lý và control plane riêng; thông thường có scheduler, controller manager và datastore riêng theo kiến trúc cluster. Với managed Kubernetes, nhà cung cấp có thể quản lý các thành phần control plane và không cho người dùng truy cập trực tiếp datastore. Nó cho phép mỗi nhóm hoặc môi trường có thể:

- Quản lý phiên bản Kubernetes và lịch nâng cấp riêng.
- Cấu hình admission, CRD, controller và policy cấp cluster riêng.
- Có RBAC và danh tính quản trị độc lập.
- Tách blast radius của lỗi cấu hình hoặc thao tác quản trị trong cluster.
- Tổ chức node pool và capacity theo SLO riêng.

Cluster riêng không tự động đồng nghĩa hạ tầng hoàn toàn độc lập. Hai cluster có thể vẫn dùng chung cloud account/project, VPC, DNS, firewall, registry, KMS, storage backend, CI/CD, identity provider hoặc vùng cloud. Nếu các thành phần này là điểm lỗi chung hoặc có credential dùng chung, sự cố ở chúng vẫn có thể ảnh hưởng cả hai cluster.

### Hạ tầng riêng: phân tách miền tin cậy và failure domain

Tách hạ tầng có thể bao gồm một hoặc nhiều lớp:

- Cloud account, subscription hoặc project riêng.
- VPC/VNet, subnet, route table, firewall và egress riêng.
- Node/VM, node pool hoặc máy vật lý chuyên biệt.
- Storage account, storage pool, encryption key và backup riêng.
- Registry, secret manager, identity role và khóa ký riêng.
- Region, availability zone hoặc trung tâm dữ liệu riêng.
- Control plane chuyên dụng hoặc cluster chuyên biệt đặt trên hạ tầng tách biệt.

Mức độ độc lập phụ thuộc phạm vi thực tế. Ví dụ, node pool riêng trong cùng cluster tách workload khỏi một số tranh chấp CPU/memory nhưng vẫn chia sẻ API server, etcd, CNI, admission, cluster-scoped resources và quyền quản trị cluster. Một cloud account riêng tăng ranh giới IAM và quota nhưng nếu hai account cùng phụ thuộc một DNS provider hoặc pipeline credential chung thì vẫn còn điểm lỗi chung.

## 2. So sánh những gì được chia sẻ

| Thành phần | Namespace riêng trong cùng cluster | Cluster riêng | Hạ tầng riêng |
|---|---|---|---|
| API server và control plane | Chia sẻ | Tách theo cluster | Thường tách; phụ thuộc mô hình triển khai |
| etcd hoặc datastore quản lý | Chia sẻ | Tách theo cluster | Thường tách cùng cluster riêng |
| RBAC và danh tính Kubernetes | Cùng hệ thống; có thể giới hạn theo namespace | RBAC và binding riêng; có thể dùng chung IdP | Có thể tách cả IAM/cloud identity |
| Cluster-scoped resources | Chia sẻ | Tách theo cluster | Tách nếu cluster riêng |
| Node và kernel | Có thể dùng chung | Có thể dùng riêng theo node pool | Có thể dùng máy/host riêng |
| CNI và network policy engine | Chia sẻ dataplane cluster | Có thể tách | Có thể tách VPC/VNet và firewall |
| Storage backend | Có thể dùng chung | Có thể dùng chung bên ngoài cluster | Có thể tách pool/account/region |
| Registry và CI/CD | Thường chia sẻ | Có thể chia sẻ | Có thể tách quyền hoặc hệ thống |
| DNS, identity, KMS | Thường chia sẻ | Có thể chia sẻ | Có thể tách theo yêu cầu |
| Failure blast radius | Lớn trong phạm vi cluster | Nhỏ hơn ở control plane/cluster | Có thể nhỏ hơn nếu các dependency cũng độc lập |
| Chi phí vận hành | Thấp nhất | Cao hơn | Cao nhất tùy mức độc lập |

Không nên đọc bảng này như cam kết mặc định của mọi nền tảng. Cluster managed có thể dùng control plane do nhà cung cấp vận hành; node có thể dùng chung hạ tầng vật lý ảo hóa; storage có thể nằm ngoài cluster. Cần kiểm tra kiến trúc và hợp đồng dịch vụ cụ thể để biết ranh giới thật.

## 3. Shared cluster: khi nào namespace là đủ?

Shared cluster thường phù hợp khi:

- Các nhóm thuộc cùng tổ chức và có mức độ tin cậy tương đương.
- Nhóm nền tảng quản lý Kubernetes, CNI, CSI, ingress, admission và nâng cấp tập trung.
- Nhóm ứng dụng chỉ cần quyền trong namespace được giao.
- Không có yêu cầu riêng về phiên bản Kubernetes, CRD hoặc controller cấp cluster.
- Dữ liệu và workload có thể dùng chung miền kiểm soát của cluster.
- Quota, limit và scheduling có thể kiểm soát được ảnh hưởng của noisy neighbor.
- Rủi ro sự cố hoặc thao tác nhầm trong cluster được chấp nhận theo SLO.

Một namespace dành cho team nên được tạo cùng bộ guardrail cơ bản:

1. Role/RoleBinding cấp quyền theo nhiệm vụ.
2. ResourceQuota và LimitRange để quản lý tài nguyên.
3. Pod Security Admission để chặn Pod có cấu hình nguy hiểm.
4. NetworkPolicy để giới hạn ingress/egress.
5. ServiceAccount riêng và token auto-mount chỉ khi cần.
6. Label/annotation để gắn owner, cost center, môi trường và contact.
7. Logging, metrics, alert và quy trình hỗ trợ thống nhất.

### Ví dụ namespace với quota và giới hạn

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-catalog
  labels:
    owner: team-catalog
    environment: production
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-catalog-quota
  namespace: team-catalog
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    pods: "40"
    persistentvolumeclaims: "10"
    requests.storage: 200Gi
    services.loadbalancers: "2"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: team-catalog-defaults
  namespace: team-catalog
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: "1"
        memory: 1Gi
      min:
        cpu: 50m
        memory: 64Mi
      max:
        cpu: "4"
        memory: 8Gi
~~~

Ví dụ đặt một ngân sách tài nguyên và giới hạn mặc định cho namespace. Giá trị cần điều chỉnh theo workload và capacity cluster. ResourceQuota kiểm soát tổng request/limit và số resource trong phạm vi namespace; LimitRange áp dụng mặc định hoặc giới hạn cho từng container/PVC theo loại resource. Chúng không tạo CPU riêng, memory riêng hoặc bảo đảm node còn capacity khi team cần scale.

### RBAC theo namespace

Nhóm ứng dụng có thể được cấp quyền quản lý Deployment, Service, ConfigMap và Pod trong namespace của mình:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: application-deployer
  namespace: team-catalog
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
  - apiGroups: [""]
    resources: ["pods", "services", "configmaps"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: team-catalog-deployers
  namespace: team-catalog
subjects:
  - kind: Group
    name: team-catalog-developers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: application-deployer
~~~

Đây chỉ là minh họa quyền thao tác ứng dụng. Không nên cấp quyền tạo hoặc sửa Role/RoleBinding, đọc tất cả Secret, tạo Pod privileged hay dùng ServiceAccount có quyền cao nếu nhóm không cần các hành động đó. Cần lưu ý rằng người có quyền tạo Pod trong namespace có thể khai báo Pod mount một Secret mà họ biết tên, dù họ không có quyền get Secret qua API. Vì vậy, chỉ bỏ quyền get secrets là chưa đủ để bảo vệ dữ liệu bí mật khỏi người được phép tạo workload. Hãy giới hạn quyền tạo Pod bằng admission policy, kiểm soát loại Secret được mount, tách namespace theo mức độ nhạy cảm và chỉ đưa Secret vào Pod/container cần dùng. Cũng cần ngăn người tạo Pod chọn ServiceAccount có quyền cao hơn nhu cầu của workload.

## 4. Khi nào namespace không còn đủ?

Namespace không đủ khi yêu cầu bảo mật hoặc vận hành phụ thuộc vào tài nguyên được chia sẻ ở cấp cluster. Một số dấu hiệu:

- Nhóm cần quyền cluster-admin, cài CRD, admission webhook, CNI/CSI hoặc controller riêng.
- Nhóm cần phiên bản Kubernetes, lịch nâng cấp hoặc cấu hình API khác biệt.
- Có workload không tin cậy, mã do khách hàng cung cấp hoặc tenant đối kháng.
- Một nhóm có thể ảnh hưởng control plane, cluster-scoped resource hoặc network policy của nhóm khác.
- Yêu cầu compliance cần ranh giới quản trị, audit hoặc khóa mã hóa độc lập.
- Lỗi admission, CNI, CSI, DNS hoặc controller chung có thể làm nhiều nhóm ngừng hoạt động.
- Noisy neighbor không thể giải quyết bằng quota, requests/limits, priority và node pool.
- Các nhóm có SLO, cửa sổ bảo trì hoặc quy trình thay đổi không tương thích.

Trước khi tạo cluster mới, xác định chính xác phần chia sẻ đang gây rủi ro. Nếu vấn đề chỉ là tranh chấp CPU/memory, node pool riêng có thể đủ. Nếu vấn đề là quyền cài CRD hoặc policy cấp cluster, cluster riêng có thể phù hợp hơn. Nếu vấn đề là account, network hoặc key dùng chung, cần tách thêm hạ tầng tương ứng.

## 5. Node pool riêng: một bước trung gian, không phải cluster riêng

Node pool riêng có thể hữu ích khi các nhóm cần tách tài nguyên compute, chọn loại máy khác nhau, dùng GPU hoặc bảo đảm workload quan trọng không bị tranh chấp với workload batch.

Các công cụ thường dùng:

- Node labels và node affinity để chọn nhóm node.
- Taints/tolerations để hạn chế Pod không phù hợp chạy trên node chuyên dụng.
- Resource requests/limits và quota để quản lý capacity.
- PriorityClass và PodDisruptionBudget để điều khiển một số hành vi scheduling/disruption.
- Autoscaler riêng cho node group nếu nền tảng hỗ trợ.

Node pool riêng vẫn chia sẻ control plane, API server, cluster-scoped resources, admission, CNI và quyền quản trị cluster. Nếu người dùng có quyền tạo Pod tùy ý và thêm toleration, họ có thể đặt workload lên node pool nhạy cảm trừ khi admission/RBAC giới hạn. Taint/toleration là cơ chế scheduling, không phải ranh giới bảo mật độc lập.

Node pool riêng phù hợp để giảm noisy neighbor hoặc tách loại workload trong cùng miền tin cậy. Với workload không tin cậy hoặc yêu cầu tách quyền quản trị, nên xem xét cluster riêng hoặc sandbox runtime.

## 6. Khi nào nên tách cluster?

Cluster riêng thường phù hợp khi cần một hoặc nhiều điều sau:

### Tách quyền quản trị

Một nhóm cần quyền quản trị cấp cluster, cài CRD, thay đổi admission, quản lý controller hoặc thử nghiệm phiên bản Kubernetes. Cấp các quyền đó trong shared cluster có thể ảnh hưởng các nhóm khác; cluster riêng tạo phạm vi quản trị độc lập hơn.

### Tách vòng đời và thay đổi nền tảng

Các nhóm có lịch nâng cấp, phiên bản Kubernetes, CNI/CSI, ingress controller hoặc extension khác nhau. Cluster riêng cho phép kiểm thử và triển khai thay đổi theo nhịp riêng, nhưng làm tăng số cluster cần vá và giám sát.

### Giảm blast radius

Một thao tác xóa resource cluster-scoped, lỗi controller, admission webhook hoặc sự cố control plane trong một cluster có thể ảnh hưởng toàn bộ workload thuộc cluster đó. Cluster riêng giới hạn một phần phạm vi ảnh hưởng, miễn là các dependency bên ngoài không còn điểm lỗi chung.

### Tách yêu cầu bảo mật hoặc compliance

Một workload xử lý dữ liệu nhạy cảm có thể cần quyền quản trị, audit, secret và policy riêng. Cluster riêng giúp tách API và control plane, nhưng yêu cầu compliance có thể còn đòi hỏi account, network, KMS, storage, backup và nhân sự vận hành riêng.

### Tách môi trường

Production, staging, development hoặc sandbox có thể cần cluster riêng nếu người dùng, quyền, độ tin cậy và rủi ro thay đổi khác nhau. Không nên mặc định mỗi môi trường phải có cluster riêng; hãy so sánh rủi ro của shared cluster với chi phí và khả năng vận hành nhiều cluster.

## 7. Khi nào cần tách hạ tầng bên dưới cluster?

Cluster riêng vẫn có thể chia sẻ các dịch vụ cloud hoặc mạng. Cần tách hạ tầng khi rủi ro xuất phát từ những dependency đó:

| Dấu hiệu hoặc yêu cầu | Mức tách cần xem xét |
|---|---|
| Chỉ cần tách quyền API và policy cấp cluster | Cluster riêng |
| Cần compute riêng, loại máy hoặc capacity bảo đảm | Node pool riêng; nếu yêu cầu tin cậy cao hơn, cluster riêng trên node chuyên biệt |
| Cần network segmentation mạnh, route/firewall riêng | VPC/VNet hoặc subnet và firewall riêng; có thể kèm cluster riêng |
| Cần quota, billing và IAM độc lập | Cloud account/project/subscription riêng |
| Cần key mã hóa, Secret Manager hoặc registry tách quyền | KMS/key, secret manager và registry riêng hoặc policy boundary độc lập |
| Cần storage backend hoặc backup không chia sẻ | Storage account/pool, encryption key và backup domain riêng |
| Cần chịu lỗi zone/region độc lập | Phân bố qua zone/region và tách dependency tương ứng |
| Cần giảm phụ thuộc vào nhà cung cấp hoặc control plane chung | Kiến trúc multi-region/multi-provider hoặc hạ tầng độc lập, nếu chi phí và vận hành cho phép |

Tách hạ tầng không đồng nghĩa mọi thứ phải đặt trên máy vật lý riêng. Có thể dùng account, VPC, key và storage riêng trong cùng cloud region; mức độc lập cần được xác định theo threat model và failure domain mục tiêu.

## 8. Đánh giá theo mức độ tin cậy giữa các nhóm

Một cách chọn mô hình là phân loại tenant theo mức độ tin cậy:

| Mô hình | Đặc điểm | Mức phân tách thường cân nhắc |
|---|---|---|
| Nhóm nội bộ cùng nền tảng | Cùng chính sách, tin cậy lẫn nhau, không cần cluster-level admin | Namespace trong shared cluster |
| Nhóm nội bộ có nhu cầu khác nhau | Cần node type, quota, lịch nâng cấp hoặc extension riêng | Namespace + node pool riêng hoặc cluster riêng |
| Nhóm có quyền quản trị độc lập | Mỗi nhóm cần CRD, admission hoặc cluster admin riêng | Cluster riêng |
| Tenant bên ngoài hoặc mã không tin cậy | Có khả năng đối kháng, chạy code do tenant cung cấp | Cluster và/hoặc runtime sandbox, hạ tầng tách biệt theo threat model |
| Workload dữ liệu nhạy cảm/compliance cao | Cần kiểm soát IAM, network, key, audit và backup độc lập | Cluster riêng cùng account/network/key/storage riêng khi yêu cầu |

Không nên chỉ dựa vào tên team hoặc phòng ban. Hai nhóm nội bộ có thể có quyền và mức tin cậy rất khác nhau; một nhóm đối tác có thể cần quyền triển khai nhưng không cần quyền truy cập API. Hãy phân loại theo quyền thực tế, loại dữ liệu, hành vi workload và hậu quả nếu bị xâm nhập.

## 9. Đánh giá blast radius và failure domain

Khi có sự cố, cần xác định thành phần nào có thể ảnh hưởng bao nhiêu nhóm:

| Sự cố | Shared namespace/cluster | Cluster riêng | Hạ tầng riêng |
|---|---|---|---|
| Xóa nhầm Deployment trong namespace | Ảnh hưởng chủ yếu namespace đó | Ảnh hưởng cluster của nhóm | Ảnh hưởng theo phạm vi hạ tầng/workload |
| Xóa nhầm CRD hoặc cluster-scoped policy | Có thể ảnh hưởng nhiều nhóm | Giới hạn trong cluster | Giới hạn hơn nếu control plane và quản trị độc lập |
| API server/etcd lỗi | Nhiều namespace trong cluster | Một cluster | Tùy mức tách control plane và dịch vụ nền |
| CNI hoặc policy engine lỗi | Có thể ảnh hưởng network toàn cluster | Giới hạn trong cluster | Tùy mạng và dataplane có độc lập không |
| Cloud account bị khóa hoặc quota cạn | Có thể ảnh hưởng nhiều cluster trong account | Có thể ảnh hưởng nếu cùng account | Giảm ảnh hưởng nếu account/quota tách thật |
| VPC/region outage | Mọi workload phụ thuộc VPC/region | Nhiều cluster vẫn có thể cùng bị ảnh hưởng | Chỉ giảm nếu có network/region độc lập |
| Registry hoặc CI credential bị lộ | Nhiều workload có thể bị phát hành image độc hại | Cluster khác vẫn rủi ro nếu dùng chung credential | Giảm nếu registry, identity và signing key được tách |

Đây là mô hình suy luận; cần lập dependency graph cho hệ thống thật. Cluster riêng giảm một số lỗi control plane nhưng không loại bỏ lỗi từ DNS, IAM, registry, KMS, CI/CD hoặc cloud provider dùng chung.

## 10. Ma trận quyết định

Chấm từng yêu cầu theo mức độ: thấp, trung bình hoặc cao. Khi một yêu cầu bảo mật hoặc độc lập vận hành ở mức cao, không nên mặc định namespace là đủ.

| Tiêu chí | Namespace | Cluster riêng | Hạ tầng riêng |
|---|---|---|---|
| Cần quyền quản trị Kubernetes cấp cluster riêng | Không phù hợp | Phù hợp | Có thể cần nếu IAM/host cũng phải tách |
| Cần policy/CRD/version riêng | Hạn chế | Phù hợp | Tùy mức độc lập cần thiết |
| Chỉ cần giới hạn quota và quyền theo team | Phù hợp | Có thể quá mức | Thường không cần |
| Cần tách API/control plane blast radius | Không | Phù hợp | Phù hợp nếu hạ tầng quản lý cũng phải độc lập |
| Cần compute riêng | Có thể dùng node pool riêng | Có thể dùng node chuyên biệt | Có thể dùng VM/host/account riêng |
| Cần network và route riêng | NetworkPolicy có giới hạn | Có thể tách CNI/cluster nhưng vẫn chia sẻ VPC | Phù hợp khi cần VPC/VNet/firewall riêng |
| Cần IAM, quota và billing độc lập | Không đầy đủ | Chỉ một phần | Phù hợp với account/project riêng |
| Cần dữ liệu/key/storage độc lập | Không đầy đủ | Có thể dùng dependency riêng | Phù hợp với storage/KMS riêng |
| Cần giảm chi phí vận hành | Tốt nhất | Trung bình | Tốn kém nhất |

Ma trận là công cụ định hướng, không phải phép tính tự động. Một tiêu chí quan trọng có thể quyết định mức phân tách ngay cả khi các tiêu chí khác ở mức thấp.

### Cây quyết định tham khảo

~~~mermaid
flowchart TD
    A[Bat dau: danh gia tenant/team] --> B{Team co cung muc tin cay va chinh sach?}
    B -->|Co| C{Chi can quyen va quota rieng?}
    C -->|Co| N[Namespace + RBAC + quota + policy]
    C -->|Khong| D{Can node/capacity rieng?}
    D -->|Co| P[Node pool rieng + admission placement]
    D -->|Khong| N
    B -->|Khong| E{Can admin, CRD, version hoac control plane rieng?}
    E -->|Co| K[Cluster rieng]
    E -->|Khong| F{Can tach IAM, network, key, storage hoac failure domain?}
    F -->|Co| I[Cluster + ha tang rieng theo threat model]
    F -->|Khong| P
    K --> G{Dependency ben ngoai co can doc lap?}
    G -->|Co| I
    G -->|Khong| H[Cluster rieng, dependency dung chung co kiem soat]
~~~

## 11. Chi phí và độ phức tạp khi tăng số cluster

Tách cluster làm tăng mức độc lập nhưng cũng làm tăng số lượng thành phần cần quản trị:

- Nâng cấp Kubernetes, node OS, CNI, CSI và ingress ở nhiều cluster.
- Quản lý kubeconfig, identity, RBAC và quyền break-glass.
- Duy trì policy, admission, CRD và controller đồng nhất.
- Quản lý GitOps/CI/CD, registry credential và promotion giữa môi trường.
- Theo dõi metrics/logs/traces và chuẩn hóa dashboard/alert.
- Quản lý quota cloud, capacity, node autoscaling và chi phí idle.
- Sao lưu, restore, disaster recovery và diễn tập cho từng cluster.
- Đảm bảo certificate, DNS, KMS, secret rotation và service discovery.

Nhiều cluster mà thiếu nền tảng quản trị tập trung có thể tạo ra policy drift: mỗi cluster có phiên bản, admission rule hoặc cấu hình bảo mật khác nhau. Cần một nền tảng cluster lifecycle, GitOps, policy-as-code, inventory và observability để giảm chi phí phối hợp.

Shared cluster cũng có chi phí: thiết kế tenant boundary, xử lý xung đột quota, kiểm soát cluster-scoped resource, điều tra noisy neighbor và phối hợp cửa sổ bảo trì. So sánh tổng chi phí sở hữu (TCO), không chỉ so sánh giá node.

## 12. Thiết kế guardrail cho shared cluster

Nếu chọn shared cluster, nên có một hợp đồng nền tảng cho mọi namespace:

1. **Ownership:** mỗi namespace có owner, nhóm hỗ trợ, môi trường và cost center.
2. **Identity:** nhóm được cấp quyền qua Group và RoleBinding; workload dùng ServiceAccount riêng.
3. **Pod security:** áp dụng Pod Security Admission theo mức phù hợp; ngoại lệ phải có chủ sở hữu và thời hạn.
4. **Network:** default-deny khi phù hợp, mở luồng theo ứng dụng và kiểm tra CNI enforcement.
5. **Quota:** giới hạn requests, limits, Pod count, PVC và LoadBalancer.
6. **Scheduling:** kiểm soát priority, node selection, taints/tolerations và resource requests.
7. **Secrets:** giới hạn đọc, bật encryption at rest và quy trình rotation.
8. **Policy:** dùng admission/policy-as-code để chặn cấu hình nguy hiểm.
9. **Observability:** gắn nhãn tenant vào metric/log/trace và thiết lập quota cảnh báo.
10. **Lifecycle:** quy định tạo, chuyển owner, archive và xóa namespace.

### Tránh cấp quyền cluster-wide cho nhóm ứng dụng

Nhóm ứng dụng thường không cần quyền sửa Node, Namespace, StorageClass, CRD, ClusterRole hoặc admission policy. Những quyền này nên thuộc nhóm nền tảng. Nếu nhóm cần một controller riêng, cân nhắc cài đặt và quản trị controller qua quy trình platform team hoặc tách cluster.

### Bảo vệ namespace khỏi bị thay đổi ngoài ý muốn

Không chỉ giới hạn quyền trong namespace. Cần kiểm soát ai có thể:

- Xóa namespace hoặc thay đổi label Pod Security.
- Tạo RoleBinding trỏ tới Role có quyền cao.
- Chọn ServiceAccount khác để chạy Pod.
- Tạo Pod privileged, hostPath hoặc hostNetwork.
- Sử dụng node selector/toleration để đặt Pod lên node nhạy cảm.
- Tạo Service loại LoadBalancer hoặc mở egress ngoài dự kiến.

RBAC kiểm soát thao tác API; admission policy kiểm tra nội dung resource; NetworkPolicy giới hạn giao tiếp; node policy bảo vệ hạ tầng. Không một lớp nào thay thế hoàn toàn các lớp còn lại.

## 13. Quy trình chuyển từ shared cluster sang mô hình tách biệt

Việc tách workload đang chạy cần kế hoạch để tránh downtime, mất dữ liệu hoặc gián đoạn service discovery.

### Bước 1: Lập inventory và dependency graph

Thu thập Deployment, StatefulSet, DaemonSet, Job/CronJob, Service, Ingress/Gateway, PVC/PV, Secret, ConfigMap, RBAC, CRD và custom controller. Xác định dependency đến database, broker, DNS, registry, identity, KMS và API bên ngoài.

### Bước 2: Xác định ranh giới mục tiêu

Quyết định chỉ cần namespace, node pool, cluster riêng hay account/network/storage riêng. Ghi rõ control plane, node, network, storage, key, identity và registry nào vẫn được chia sẻ.

### Bước 3: Chuẩn hóa manifest và policy

Loại bỏ quyền không cần, đặt ServiceAccount, securityContext, quota, NetworkPolicy và image policy. Dùng GitOps hoặc manifest versioned để tái tạo môi trường đích.

### Bước 4: Chuẩn bị dữ liệu và storage

Chọn phương án snapshot, replication, backup/restore hoặc đồng bộ dữ liệu. Kiểm tra volume topology, encryption key, access mode và khả năng attach ở cluster/hạ tầng đích.

### Bước 5: Chuẩn bị network và identity

Thiết lập route, firewall, DNS, ingress, egress, service-to-service authentication và quyền truy cập registry/secret manager. Kiểm thử từ nguồn đến đích trước khi chuyển traffic.

### Bước 6: Chạy song song và xác minh

Triển khai workload ở môi trường đích, kiểm tra readiness, synthetic transaction, data consistency, capacity và telemetry. Nếu có thể, chạy shadow traffic hoặc đồng bộ read-only trước.

### Bước 7: Chuyển traffic và giữ đường quay lui

Chuyển traffic theo từng bước hoặc theo kế hoạch cutover. Theo dõi error rate, latency, queue lag và metric nghiệp vụ. Giữ môi trường cũ trong thời gian rollback đã định; không xóa trước khi xác minh dữ liệu và dependency.

### Bước 8: Thu hồi quyền và tài nguyên cũ

Sau khi xác nhận hệ thống đích ổn định, thu hồi credential cũ, quyền RBAC, route, secret và resource không còn cần. Cập nhật inventory, ownership, runbook và sơ đồ hạ tầng.

## 14. Tình huống thực tế

### Hai team sản phẩm cùng phát triển dịch vụ stateless

Hai team dùng cùng phiên bản Kubernetes, không cần cluster admin và tuân thủ cùng baseline. Mỗi team có Deployment, Service và ConfigMap riêng; quota và network policy có thể áp dụng rõ. Namespace riêng trong shared cluster thường đủ, với nhóm platform giữ quyền cluster-scoped.

### Một team cần thử CNI hoặc admission webhook mới

Thay đổi CNI hoặc admission webhook có thể ảnh hưởng toàn cluster. Tạo namespace riêng không cô lập được control plane hoặc network dataplane. Nên thử nghiệm trên cluster riêng hoặc môi trường sandbox trước khi triển khai vào shared cluster.

### Tenant chạy mã do khách hàng tải lên

Mã tenant có thể cố truy cập host, metadata service hoặc network nội bộ. Namespace và RBAC vẫn hữu ích nhưng không đủ làm ranh giới tin cậy duy nhất. Cần runtime sandbox, hạn chế egress, node/cluster chuyên biệt và có thể account/network riêng tùy threat model.

### Production có dữ liệu nhạy cảm

Nếu yêu cầu audit, IAM, key và network độc lập, cluster riêng có thể là bước đầu. Nếu compliance yêu cầu account/project, storage, backup hoặc nhân sự quản trị tách biệt, cần tách cả các lớp hạ tầng liên quan. Cần xác minh yêu cầu kiểm toán cụ thể thay vì giả định cluster riêng tự đáp ứng mọi điều kiện.

### Workload batch gây noisy neighbor

Nếu batch làm API latency tăng do tranh chấp CPU, memory hoặc I/O, bắt đầu bằng requests/limits, ResourceQuota, PriorityClass, scheduling và node pool riêng. Nếu tranh chấp do storage backend, network hoặc control plane, cần giải quyết đúng dependency; node pool riêng có thể không đủ.

## 15. Những hiểu lầm thường gặp

**Namespace là security boundary tương đương cluster.** Namespace phân chia resource và hỗ trợ policy; nó không tách kernel, API server, etcd hoặc cluster-scoped resources.

**Mỗi team luôn cần một cluster.** Nhiều nhóm có thể dùng shared cluster an toàn nếu cùng mức tin cậy và có guardrail phù hợp. Cluster riêng làm tăng chi phí và công việc quản trị.

**Cluster riêng nghĩa là không còn dependency chung.** Nhiều cluster có thể dùng chung account, VPC, DNS, registry, KMS, storage hoặc CI/CD. Các thành phần đó vẫn là điểm lỗi chung.

**Node pool riêng là ranh giới bảo mật hoàn chỉnh.** Node pool giúp tách compute nhưng vẫn chia sẻ control plane, CNI, admission và cluster RBAC. Taint/toleration chỉ điều khiển scheduling.

**ResourceQuota bảo đảm team luôn có tài nguyên.** Quota giới hạn mức sử dụng, không bảo đảm cluster có đủ capacity để cấp phát request ở thời điểm cần.

**NetworkPolicy tự hoạt động khi resource được tạo.** CNI phải hỗ trợ và thực thi policy; cần kiểm thử traffic thực tế.

**Tách cluster tự đáp ứng compliance.** Compliance có thể yêu cầu thêm account, network, encryption key, storage, backup, audit và phân tách quyền con người.

**Nhiều cluster luôn tăng độ sẵn sàng.** Nếu tất cả cluster dùng chung region, DNS, identity hoặc registry, một sự cố chung vẫn có thể làm nhiều cluster ngừng hoạt động.

## 16. Checklist ra quyết định

Trước khi chọn mức phân tách, hãy trả lời:

- Các nhóm có cùng mức tin cậy và cùng chính sách bảo mật không?
- Nhóm có cần quyền quản trị cấp cluster hoặc cài CRD/controller riêng không?
- Có cần phiên bản Kubernetes, CNI/CSI hoặc lịch nâng cấp khác nhau không?
- Dữ liệu có yêu cầu account, key, storage hoặc backup độc lập không?
- Có cần tách network, egress, route hoặc identity không?
- Workload có chạy mã không tin cậy hoặc có nguy cơ đối kháng không?
- Noisy neighbor có thể kiểm soát bằng quota, requests/limits và node pool không?
- Sự cố API server, etcd, admission, CNI hoặc controller chung có được chấp nhận không?
- Ai chịu trách nhiệm vận hành, nâng cấp, quan sát và khôi phục từng cluster?
- Chi phí quản trị nhiều cluster có phù hợp với đội ngũ và SLO không?
- Nếu tách, những dependency nào vẫn được chia sẻ và có cần tách tiếp không?
- Có kế hoạch migration, kiểm thử, cutover và rollback chưa?

## 17. Nguyên tắc vận hành

- **Chọn ranh giới theo rủi ro:** namespace cho phân vùng logic, cluster cho control plane và quyền quản trị, hạ tầng riêng cho IAM/network/storage/failure domain cần độc lập.
- **Không dùng namespace thay cho mọi lớp bảo mật:** kết hợp RBAC, admission, NetworkPolicy, quota và node controls.
- **Tách node khi cần capacity hoặc compute riêng:** nhưng ghi nhận rõ control plane và policy vẫn được chia sẻ.
- **Tách cluster khi cần độc lập vận hành:** phiên bản, CRD, controller, admission, RBAC hoặc blast radius.
- **Tách hạ tầng khi dependency chung là rủi ro:** account, VPC, KMS, registry, storage, backup và region.
- **Đánh giá dependency xuyên ranh giới:** cluster riêng không tự loại bỏ điểm lỗi chung bên ngoài.
- **Chuẩn hóa quản trị nhiều cluster:** dùng GitOps, policy-as-code, inventory, observability và quy trình nâng cấp thống nhất.
- **Đo tổng chi phí sở hữu:** tính cả node, control plane, nhân sự, nâng cấp, backup, bảo mật và xử lý sự cố.
- **Diễn tập failure và migration:** xác minh ranh giới thực tế bằng kiểm thử quyền, network, restore và sự cố.

Đánh giá mức phân tách cho nhiều nhóm là bài toán cân bằng giữa quyền kiểm soát, mức tin cậy, blast radius, hiệu năng và chi phí vận hành. Namespace thường đủ khi các nhóm dùng chung nền tảng và chỉ cần phân vùng quyền/tài nguyên. Cluster riêng phù hợp khi cần control plane, policy hoặc vòng đời độc lập. Hạ tầng riêng cần thiết khi các dependency như IAM, network, storage, key hoặc failure domain cũng phải được tách. Quyết định tốt bắt đầu từ threat model và dependency graph, sau đó kiểm chứng ranh giới bằng policy, quyền hiệu lực và diễn tập thực tế.
