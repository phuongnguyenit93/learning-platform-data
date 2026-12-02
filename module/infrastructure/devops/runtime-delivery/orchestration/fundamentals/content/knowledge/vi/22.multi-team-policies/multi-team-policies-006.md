# Quy định nhãn, chủ sở hữu, ngân sách và trách nhiệm vận hành

Trong module DEVOPS_ORCHESTRATION_FUNDAMENTALS, một cluster Kubernetes có thể phục vụ nhiều nhóm phát triển, vận hành và sản phẩm. Nếu mỗi nhóm tự đặt tên tài nguyên, tự cấp quyền và sử dụng tài nguyên không có giới hạn, cluster nhanh chóng khó kiểm soát: không biết workload thuộc ai, ai xử lý sự cố, nhóm nào đang tiêu thụ CPU/memory/storage và thay đổi nào được phép trong từng namespace.

Chính sách đa nhóm thiết lập một hợp đồng vận hành chung. Nhãn và annotation giúp nhận diện workload; ownership xác định người chịu trách nhiệm; ResourceQuota và ngân sách kiểm soát mức sử dụng; RBAC và admission policy giới hạn hành động; NetworkPolicy tạo ranh giới giao tiếp; quy trình self-service giúp nhóm triển khai nhanh trong guardrail đã thống nhất.

## 1. Mục tiêu của quản trị đa nhóm

Một mô hình multi-team tốt cần đạt các mục tiêu:

- **Nhận diện:** biết tài nguyên thuộc sản phẩm, dịch vụ, môi trường và nhóm nào.
- **Trách nhiệm:** xác định owner, kênh hỗ trợ, người trực và người phê duyệt thay đổi rủi ro.
- **Công bằng tài nguyên:** mỗi nhóm có quota và giới hạn phù hợp, tránh một workload chiếm hết cluster.
- **Cô lập:** hạn chế truy cập API, network, Secret và dữ liệu giữa các nhóm.
- **Tự phục vụ:** nhóm có thể tạo và cập nhật workload theo mẫu chuẩn mà không cần quyền quản trị toàn cluster.
- **Kiểm toán:** truy vết ai thay đổi tài nguyên, thay đổi gì và thay đổi đó thuộc hệ thống nào.
- **Chi phí minh bạch:** phân bổ chi phí compute, storage và network cho đúng nhóm hoặc dịch vụ.

Các chính sách cần nhất quán nhưng vẫn cho phép ngoại lệ có kiểm soát. Một workload hệ thống hoặc dịch vụ có yêu cầu đặc biệt có thể cần quyền khác ứng dụng thông thường; ngoại lệ phải có owner, lý do, phạm vi và thời hạn.

## 2. Namespace là đơn vị tổ chức workload theo nhóm

Namespace giúp chia tài nguyên API thành các phạm vi quản lý. Có thể tạo namespace theo team, sản phẩm, môi trường hoặc miền nghiệp vụ. Cách chọn phụ thuộc quy mô và mức độ cô lập mong muốn.

| Mô hình | Ví dụ | Ưu điểm | Điểm cần cân nhắc |
|---|---|---|---|
| Theo team | team-payments, team-catalog | Quyền và quota gắn trực tiếp với nhóm | Một team có thể có nhiều ứng dụng khác mức độ quan trọng |
| Theo ứng dụng | payments-api, payments-worker | Ownership và policy sát từng service | Số namespace tăng |
| Theo môi trường | payments-dev, payments-prod | Tách quyền và rủi ro giữa dev/prod | Cần quản lý metadata để biết team owner |
| Kết hợp team và môi trường | payments-dev, payments-prod | Dễ đặt guardrail và phê duyệt theo môi trường | Cần quy ước tên rõ ràng |

Không có một cấu trúc namespace phù hợp cho mọi tổ chức. Cần tránh tạo namespace chỉ để phân nhóm tên gọi mà không có quyền, quota, ownership và chính sách tương ứng.

Namespace Kubernetes không phải ranh giới bảo mật kernel hoàn chỉnh. Pod ở hai namespace vẫn có thể chạy trên cùng node, dùng chung kernel và có thể giao tiếp qua network nếu chính sách cho phép. Multi-tenancy cần kết hợp RBAC, Pod Security Admission, NetworkPolicy, quota, node placement và bảo vệ control plane.

## 3. Quy ước nhãn để nhận diện tài nguyên

Labels là cặp key/value gắn vào object Kubernetes. Chúng hỗ trợ selector, truy vấn, phân nhóm, routing của controller và báo cáo vận hành. Nên dùng bộ nhãn chuẩn trên Namespace, Deployment, StatefulSet, Job, Service và Pod template.

Các nhãn chuẩn được Kubernetes khuyến nghị cho ứng dụng:

| Label | Ý nghĩa |
|---|---|
| app.kubernetes.io/name | Tên ứng dụng |
| app.kubernetes.io/instance | Instance cụ thể của ứng dụng |
| app.kubernetes.io/component | Thành phần như api, worker, database |
| app.kubernetes.io/part-of | Hệ thống hoặc sản phẩm lớn hơn |
| app.kubernetes.io/managed-by | Công cụ quản lý như Helm hoặc Argo CD |
| app.kubernetes.io/version | Phiên bản ứng dụng |

Tổ chức có thể bổ sung nhãn riêng có prefix thuộc domain mình kiểm soát, ví dụ:

| Label nội bộ | Ví dụ giá trị | Mục đích |
|---|---|---|
| platform.example.com/team | payments | Nhóm sở hữu |
| platform.example.com/cost-center | cc-1042 | Trung tâm chi phí |
| platform.example.com/environment | production | Môi trường |
| platform.example.com/criticality | tier-1 | Mức độ quan trọng |
| platform.example.com/data-classification | confidential | Phân loại dữ liệu |
| platform.example.com/service-tier | gold | Mức dịch vụ |
| platform.example.com/lifecycle | active | Trạng thái vòng đời |

Prefix example.com chỉ là miền minh họa; tổ chức cần thay bằng domain do mình quản lý. Key/value phải tuân thủ quy tắc cú pháp label của Kubernetes. Không đưa password, token, email cá nhân hoặc dữ liệu nhạy cảm vào label vì label có thể được đọc qua API và thường được dùng trong hệ thống báo cáo.

## 4. Labels và annotations có vai trò khác nhau

Labels dùng cho nhận diện và selector. Annotations lưu metadata bổ sung không cần dùng để chọn object.

| Nội dung | Nên đặt ở | Lý do |
|---|---|---|
| Team owner | Label | Có thể truy vấn và nhóm workload theo team |
| Cost center | Label | Phục vụ phân bổ chi phí |
| Environment | Label | Phân biệt dev/staging/production |
| Application version | Label | Lọc Pod theo phiên bản |
| Runbook URL | Annotation | Metadata phục vụ người vận hành |
| Change ticket/reference | Annotation | Liên kết tới lịch sử thay đổi |
| Contact route hoặc escalation policy | Annotation | Thông tin hỗ trợ có thể dài và không cần selector |
| Mô tả triển khai | Annotation | Nội dung bổ sung cho con người và công cụ |

Không dùng annotation để thay thế ownership label nếu cần báo cáo hoặc policy selector. Ngược lại, không nhồi nội dung dài, URL hoặc thông tin biến động cao vào label.

## 5. Gắn metadata nhất quán từ Namespace tới Pod

Metadata ở Namespace giúp nhận diện phạm vi quản lý, nhưng nhiều công cụ cost và observability phân bổ theo label của Pod. Vì vậy, cần gắn nhãn lên cả Pod template, không chỉ Namespace.

Ví dụ Deployment:

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: payments-prod
  labels:
    app.kubernetes.io/name: payments
    app.kubernetes.io/instance: payments-prod
    app.kubernetes.io/component: api
    app.kubernetes.io/part-of: checkout
    app.kubernetes.io/managed-by: helm
    app.kubernetes.io/version: "2.8.1"
    platform.example.com/team: payments
    platform.example.com/cost-center: cc-1042
    platform.example.com/environment: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: payments
      app.kubernetes.io/component: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: payments
        app.kubernetes.io/instance: payments-prod
        app.kubernetes.io/component: api
        app.kubernetes.io/part-of: checkout
        app.kubernetes.io/version: "2.8.1"
        platform.example.com/team: payments
        platform.example.com/cost-center: cc-1042
        platform.example.com/environment: production
    spec:
      containers:
        - name: api
          image: ghcr.io/example/payments-api:2.8.1
~~~~

Selector của Deployment phải khớp với labels trong Pod template. Các label ownership/cost cần được giữ nhất quán giữa Namespace, workload và Pod để công cụ báo cáo không phân loại thiếu hoặc sai.

Không nên dùng label có giá trị thay đổi liên tục như request ID, timestamp hoặc commit hash đầy đủ làm nhãn Pod; các giá trị có cardinality cao phù hợp hơn với annotation, log hoặc trace.

## 6. Xác định owner rõ ràng

Mỗi Namespace và workload cần có owner chịu trách nhiệm. Ownership không nên chỉ là tên một cá nhân vì nhân sự thay đổi, nghỉ phép hoặc chuyển nhóm. Dùng tên team hoặc service owner group làm định danh chính, sau đó liên kết tới lịch trực và kênh hỗ trợ trong hệ thống tổ chức.

Một bộ metadata ownership có thể gồm:

- Team owner: nhóm chịu trách nhiệm kỹ thuật.
- Service owner: dịch vụ hoặc sản phẩm mà workload phục vụ.
- Cost center: đơn vị chịu chi phí.
- On-call route: kênh hoặc lịch trực tiếp nhận cảnh báo.
- Runbook: hướng dẫn xử lý sự cố.
- Environment: dev, staging hoặc production.
- Criticality/SLO tier: mức độ quan trọng và cam kết dịch vụ.
- Data classification: loại dữ liệu workload xử lý.

Ví dụ annotation trên Namespace:

~~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments-prod
  labels:
    platform.example.com/team: payments
    platform.example.com/cost-center: cc-1042
    platform.example.com/environment: production
    platform.example.com/criticality: tier-1
  annotations:
    platform.example.com/runbook: https://runbooks.example.com/payments
    platform.example.com/on-call-route: payments-primary
    platform.example.com/service-catalog-id: svc-payments
~~~~

Các giá trị URL và ID là ví dụ. Thông tin ownership phải được xác nhận với danh mục dịch vụ và hệ thống trực thực tế của tổ chức.

## 7. Ownership phải đi cùng vòng đời

Owner có trách nhiệm từ lúc tạo workload tới khi xóa:

1. Đăng ký service, team owner và cost center.
2. Chọn môi trường, mức criticality và phân loại dữ liệu.
3. Ước lượng CPU, memory, storage và network.
4. Cấu hình health checks, SLO, dashboard và alert.
5. Duy trì image, dependency, Secret và bản vá.
6. Phản hồi cảnh báo, điều tra sự cố và cập nhật runbook.
7. Review quota, chi phí và quyền truy cập định kỳ.
8. Ngừng workload, thu hồi quyền và dọn tài nguyên khi service hết vòng đời.

Một namespace không có owner hoặc runbook là rủi ro vận hành. Platform team nên có quy trình phát hiện metadata thiếu, thông báo tới owner và escalates nếu không được cập nhật trong thời hạn.

## 8. Phân định trách nhiệm giữa Platform Team và Application Team

| Hoạt động | Platform Team | Application Team |
|---|---|---|
| Cài đặt và nâng cấp cluster | Chịu trách nhiệm chính | Phối hợp kiểm thử |
| Namespace template và guardrail | Thiết kế, duy trì | Tuân thủ, đề xuất cải tiến |
| RBAC nền tảng và admission | Thiết lập cơ chế | Quản lý quyền trong phạm vi được giao |
| Application image và cấu hình | Cung cấp chuẩn | Chịu trách nhiệm |
| Resource request/limit | Đặt policy, tư vấn | Đo tải và khai báo phù hợp |
| SLO và application alert | Cung cấp nền tảng quan sát | Định nghĩa và trực xử lý |
| Node, network và storage nền | Chịu trách nhiệm nền tảng | Báo yêu cầu và phối hợp |
| Incident ứng dụng | Hỗ trợ cluster/platform | Chịu trách nhiệm khôi phục dịch vụ |
| Chi phí | Cung cấp dữ liệu phân bổ | Theo dõi và tối ưu workload |
| Xóa service | Cung cấp quy trình | Xác nhận dữ liệu, owner và tài nguyên cần thu hồi |

Security, FinOps và service owner có thể là các vai trò riêng. Cần ghi rõ ai phê duyệt ngoại lệ, ai chịu ngân sách và ai chịu rủi ro dữ liệu. Trách nhiệm không nên bị bỏ trống giữa các nhóm.

## 9. RBAC giới hạn quyền theo namespace

RBAC xác định ai có thể thực hiện hành động nào trên tài nguyên Kubernetes. Với mô hình đa nhóm, cấp quyền theo namespace thông qua Role và RoleBinding khi có thể; chỉ cấp ClusterRole/ClusterRoleBinding cho tác vụ thật sự cần phạm vi cluster.

Ví dụ Role cho thành viên team xem Deployment, Pod, Service và log trong namespace:

~~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: payments-observer
  namespace: payments-prod
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods", "services", "events", "pods/log"]
    verbs: ["get", "list", "watch"]
~~~~

RoleBinding gắn Role với một nhóm danh tính:

~~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: payments-observer-binding
  namespace: payments-prod
subjects:
  - kind: Group
    name: team-payments
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: payments-observer
  apiGroup: rbac.authorization.k8s.io
~~~~

Tên Group phải khớp danh tính do hệ thống authentication/identity provider cung cấp. RBAC chỉ phân quyền API; nó không thay thế NetworkPolicy hoặc kiểm soát truy cập dữ liệu ở database.

Không cấp quyền đọc Secret, tạo Role/RoleBinding hoặc sửa Namespace cho mọi developer nếu không cần. Quyền tạo Pod cũng có thể gián tiếp cho phép sử dụng ServiceAccount hoặc mount Secret trong phạm vi namespace; cần review quyền theo khả năng thực tế của người tạo workload.

## 10. Quyền deploy và quyền vận hành khác nhau

Một team có thể cần nhiều nhóm quyền:

- Developer: xem log, trạng thái và event; có thể deploy qua pipeline.
- Release operator: cập nhật Deployment hoặc khởi động rollout theo quy trình.
- On-call engineer: scale, rollback hoặc restart workload trong tình huống được cho phép.
- Namespace administrator: quản lý một số tài nguyên namespace theo phạm vi được phê duyệt.
- Platform administrator: quản lý node, cluster-wide resources và policy nền tảng.

Không nên mặc định mọi thành viên team đều có quyền admin namespace. Có thể dùng nhóm IdP, Role/RoleBinding riêng, quyền tạm thời và audit để tách quyền thường ngày khỏi quyền break-glass.

Break-glass access là quyền khẩn cấp, cần thời hạn, lý do, người phê duyệt và log audit. Sau sự cố, quyền tạm thời phải được thu hồi và hành động được review.

## 11. ResourceQuota là ngân sách tài nguyên ở cấp Namespace

ResourceQuota giới hạn tổng tài nguyên được yêu cầu hoặc số lượng object trong một Namespace. Nó giúp kiểm soát mức tiêu thụ và tránh một team tạo quá nhiều workload.

Ví dụ quota cho production namespace:

~~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: payments-budget
  namespace: payments-prod
spec:
  hard:
    requests.cpu: "20"
    limits.cpu: "40"
    requests.memory: 40Gi
    limits.memory: 80Gi
    pods: "100"
    services: "30"
    persistentvolumeclaims: "20"
    requests.storage: 500Gi
    services.loadbalancers: "2"
~~~~

Quota này giới hạn tổng CPU/memory requests và limits, số Pod, Service, PVC, storage request và LoadBalancer Service. Giá trị chỉ là ví dụ; cần căn cứ capacity cluster, criticality, tăng trưởng và chi phí.

ResourceQuota không đặt trước node capacity cho team và không bảo đảm Pod sẽ schedule thành công. Nó chỉ giới hạn mức sử dụng được ghi nhận trong namespace. Scheduler vẫn phải tìm node đủ tài nguyên và thỏa các ràng buộc topology, affinity, taint và storage.

Khi quota đạt giới hạn, API có thể từ chối tạo hoặc cập nhật tài nguyên. Người vận hành cần kiểm tra quota usage và event thay vì chỉ tăng replica hoặc sửa manifest nhiều lần.

## 12. LimitRange đặt mặc định và giới hạn cho từng container

LimitRange có thể đặt request/limit mặc định và giới hạn min/max cho container hoặc Pod. Nó giúp workload mới không bị bỏ trống tài nguyên.

~~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: payments-defaults
  namespace: payments-prod
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 250m
        memory: 256Mi
      default:
        cpu: "1"
        memory: 1Gi
      min:
        cpu: 100m
        memory: 128Mi
      max:
        cpu: "4"
        memory: 8Gi
~~~~

LimitRange không thay thế benchmark. Default request/limit chỉ là giá trị khởi đầu; application team vẫn phải đo tải và điều chỉnh. Cần hiểu rõ cách admission áp dụng default và validation khi request/limit không phù hợp.

Khi ResourceQuota quản lý requests/limits, Pod có thể cần khai báo tài nguyên để được chấp nhận. Kết hợp LimitRange và ResourceQuota giúp tránh Pod không khai báo tài nguyên hoặc một container yêu cầu mức quá lớn.

## 13. Ngân sách không chỉ là CPU và memory

Một team có thể sử dụng ít CPU nhưng vẫn tạo chi phí lớn từ storage, network hoặc dịch vụ cloud. Ngân sách cần xét:

- CPU/memory requests và usage.
- Node pool hoặc accelerator như GPU.
- Persistent volume, snapshot và backup.
- LoadBalancer, public IP và gateway.
- Network egress và traffic liên vùng.
- Log ingestion, metrics cardinality và trace retention.
- Managed database, message broker và dịch vụ cloud ngoài cluster.
- Chi phí idle capacity để đáp ứng availability hoặc autoscaling.

ResourceQuota chỉ kiểm soát những tài nguyên Kubernetes hỗ trợ. Nó không tự giới hạn hóa đơn cloud, egress, dịch vụ managed hoặc chi phí observability. Cần kết hợp dữ liệu billing, cost allocation và cảnh báo ngân sách.

## 14. Showback và chargeback

**Showback** cung cấp báo cáo chi phí cho từng team để họ hiểu phần tài nguyên mình tiêu thụ. **Chargeback** phân bổ chi phí vào ngân sách hoặc tài khoản của team theo quy tắc tài chính.

Để phân bổ chính xác:

1. Chuẩn hóa team, service, environment và cost-center labels.
2. Gắn labels lên Namespace và Pod template.
3. Đồng bộ metadata với hệ thống cloud billing và cost tool.
4. Xác định cách chia chi phí node dùng chung và idle capacity.
5. Phân bổ storage, network, load balancer và observability theo owner.
6. Báo cáo theo ngày/tháng và so sánh với budget.
7. Xử lý tài nguyên không có owner vào một nhóm unallocated để yêu cầu bổ sung metadata.

Chi phí node dùng chung thường cần phân bổ theo requests, usage, thời gian sử dụng hoặc mô hình kết hợp. Phải công bố phương pháp để các team hiểu vì sao chi phí được phân bổ như vậy. Không nên coi tổng CPU usage là toàn bộ chi phí workload.

## 15. Ngân sách và capacity planning

Quota của namespace cần nằm trong capacity tổng của cluster và node pool. Nếu tổng quota cấp cho mọi team lớn hơn capacity thực, quota không tự tạo ra tài nguyên; nhiều nhóm có thể cùng gặp Pending khi tải cao.

Khi phân bổ budget:

- Dành capacity cho system workload, DaemonSet và control-plane phụ trợ.
- Dự phòng cho rollout surge, node maintenance và failure domain.
- Phân biệt quota dev/test với production.
- Xác định quota tối thiểu và mức tăng cần phê duyệt.
- Theo dõi requests so với usage để tìm over-requesting hoặc under-requesting.
- Xem xét HPA maxReplicas và Cluster Autoscaler giới hạn node group.
- Đặt quota riêng cho GPU, storage class hoặc tài nguyên đặc biệt nếu cần.

Quota là guardrail sử dụng, còn capacity planning là bài toán đảm bảo node và dependency đủ sức chạy workload. Cần kiểm tra cả hai.

## 16. Chính sách Pod Security theo môi trường

Pod Security Admission có thể enforce mức Pod Security Standards theo Namespace. Với ứng dụng thông thường, Restricted là mục tiêu tốt nếu image và workload tương thích.

~~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments-prod
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/enforce-version: v1.30
~~~~

Version ở ví dụ cần khớp policy version mà cluster hỗ trợ. Trước khi enforce, dùng audit/warn để tìm workload không tương thích. Namespace chạy node agent hoặc workload hệ thống có thể cần profile khác, nhưng không nên hạ policy cho cả team chỉ vì một workload đặc biệt; tách namespace và giới hạn ngoại lệ.

Pod Security Admission kiểm tra cấu hình Pod theo tiêu chuẩn. Nó không thay thế RBAC, image scanning, secret management, NetworkPolicy hoặc kiểm soát dữ liệu.

## 17. NetworkPolicy tạo ranh giới giao tiếp

Mặc định, nếu không có NetworkPolicy chọn Pod, nhiều CNI cho phép Pod giao tiếp tự do trong network cluster. NetworkPolicy có thể giới hạn ingress/egress theo Pod, Namespace và CIDR nếu CNI hỗ trợ.

Một cách triển khai là bắt đầu bằng default deny cho workload nhạy cảm:

~~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: payments-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~~

Sau đó tạo policy cho các luồng cần thiết như ingress từ gateway, egress tới DNS và database. Ví dụ minh họa cho phép traffic từ namespace gateway tới API:

~~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-edge-to-payments
  namespace: payments-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/component: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
      ports:
        - protocol: TCP
          port: 8080
~~~~

NetworkPolicy có hiệu lực khi CNI triển khai hỗ trợ NetworkPolicy. Policy chỉ cho phép luồng mạng; nó không thay thế xác thực ứng dụng hoặc TLS. Cần kiểm tra label Namespace, Pod selector và đường đi thực tế; một policy sai có thể làm health check hoặc traffic hợp lệ bị chặn.

## 18. Bảo vệ Secret và dữ liệu giữa các nhóm

Namespace không tự ngăn mọi người dùng trong cluster đọc Secret. RBAC quyết định ai được gọi API để xem Secret; quyền tạo Pod có thể tạo rủi ro gián tiếp nếu người dùng có thể mount Secret mà họ không được phép đọc trực tiếp.

Quy tắc quản trị:

- Không cấp quyền list/get Secret cho mọi developer theo mặc định.
- Tách ServiceAccount theo workload và chỉ mount Secret cần thiết.
- Không lưu Secret trong Git dạng plaintext hoặc image.
- Dùng encryption at rest và tích hợp external Secret manager khi phù hợp.
- Hạn chế quyền tạo Pod/Deployment trong namespace chứa dữ liệu nhạy cảm.
- Phân loại dữ liệu và xác định namespace/team được phép xử lý.
- Audit truy cập Secret và thay đổi quyền.

Nếu hai team cần dùng chung một Secret hoặc database, ưu tiên cơ chế cấp credential riêng theo service thay vì chia sẻ một credential rộng giữa nhiều namespace.

## 19. Admission policy để thực thi quy ước

Tài liệu quy ước chỉ có giá trị khi được kiểm tra tự động. Admission policy có thể yêu cầu:

- Namespace phải có team, cost-center và environment label.
- Deployment/StatefulSet/Job phải có owner labels trên Pod template.
- Container phải khai báo CPU/memory requests và limits.
- Không cho privileged container hoặc hostPath ngoài danh sách được phép.
- Image phải đến từ registry tin cậy và có tag/digest theo chuẩn.
- Không dùng hostNetwork/hostPID/hostIPC nếu chưa được phê duyệt.
- Pod phải có securityContext theo baseline.
- Service LoadBalancer hoặc PVC lớn cần quota/approval phù hợp.

Có thể dùng Pod Security Admission cho Pod Security Standards, ValidatingAdmissionPolicy cho một số quy tắc native, hoặc công cụ policy-as-code như Kyverno/Gatekeeper tùy nền tảng. Cần phân biệt policy validate và mutate: validate từ chối tài nguyên không hợp lệ; mutate có thể thêm label/default nhưng phải tránh che giấu cấu hình sai.

Nên triển khai theo các giai đoạn:

1. Audit để phát hiện vi phạm hiện tại.
2. Warn để nhóm thấy cảnh báo khi deploy.
3. Sửa template và pipeline.
4. Enforce với phạm vi rõ ràng.
5. Theo dõi exception, false positive và cập nhật policy có kiểm soát.

## 20. Self-service namespace theo mẫu chuẩn

Platform team có thể cung cấp một quy trình yêu cầu namespace. Người dùng khai báo team, service, environment, cost center, criticality và nhu cầu tài nguyên. Hệ thống tạo namespace kèm:

- Ownership labels và runbook annotations.
- ResourceQuota và LimitRange.
- RoleBinding cho nhóm tương ứng.
- Pod Security Admission labels.
- NetworkPolicy baseline.
- ServiceAccount mặc định hoặc hướng dẫn tạo riêng.
- Dashboard, alert và cost allocation metadata.
- Policy để kiểm tra Pod template và image.

Nhờ vậy, nhóm ứng dụng có thể tự triển khai trong namespace đã được chuẩn bị mà không cần quyền cluster-admin. Quy trình tự phục vụ cần có validation và audit, không chỉ là script tạo namespace không kiểm tra đầu vào.

## 21. GitOps và nguồn sự thật của chính sách

Khi dùng GitOps, namespace, quota, RBAC, NetworkPolicy và workload manifest có thể được quản lý dưới dạng code. Điều này giúp review, versioning, rollback và audit.

Nên tách:

- Platform baseline: policy chung, admission, node pool và cấu hình cluster.
- Team configuration: namespace labels, quota, RoleBinding và NetworkPolicy.
- Application configuration: Deployment, Service, HPA, PDB và Secret reference.

Quyền ghi repository hoặc thư mục cấu hình cần được kiểm soát theo ownership. Một team không nên sửa quota, RoleBinding hoặc policy của team khác. Thay đổi production nên có review phù hợp với mức độ rủi ro.

Tránh để hai controller cùng quản lý một trường spec. Ví dụ, nếu HPA điều khiển replica count, GitOps cần cấu hình để không liên tục ghi đè spec.replicas bằng một giá trị tĩnh.

## 22. Quy trình yêu cầu tăng quota hoặc ngoại lệ

Khi team cần vượt budget, yêu cầu nên cung cấp:

- Namespace, service và owner.
- Mức quota hiện tại và mức cần tăng.
- Dữ liệu usage/peak và lý do tăng.
- Thời gian cần dùng mức tăng.
- Ảnh hưởng tới node pool, storage và dependency.
- Dự báo chi phí và cost center.
- Kế hoạch giảm hoặc thời điểm review lại.

Platform/FinOps đánh giá capacity và chi phí; application owner xác nhận nhu cầu; security review nếu ngoại lệ làm tăng quyền hoặc phạm vi dữ liệu. Quota tạm thời nên có ngày hết hạn và tự động nhắc review.

Không nên cấp ngoại lệ không thời hạn hoặc dùng quota tăng để che ứng dụng có memory leak, over-requesting hoặc scaling sai. Cần phân biệt tăng capacity có căn cứ với việc cần sửa nguyên nhân gốc.

## 23. Trách nhiệm khi xảy ra sự cố

Một ma trận trách nhiệm rõ ràng giúp tránh đổ lỗi giữa các team:

| Sự cố | Owner chính | Nhóm phối hợp |
|---|---|---|
| Pod crash do bug ứng dụng | Application team | Platform nếu liên quan runtime/node |
| Pod Pending do quota namespace | Application owner và platform theo quy trình quota | FinOps/capacity |
| Node NotReady hoặc runtime lỗi | Platform/SRE | Application team xác nhận tác động |
| NetworkPolicy chặn traffic | Owner policy và platform/network | Application team cung cấp luồng cần thiết |
| Secret hết hạn hoặc sai credential | Owner credential/service | Security/platform nếu dùng hệ thống chung |
| Hóa đơn tăng bất thường | Cost center owner và FinOps | Application team, platform |
| Lộ quyền hoặc truy cập trái phép | Security incident lead | Platform và application owner |

Trong incident, xác định incident commander, người điều tra kỹ thuật, người cập nhật trạng thái và người phê duyệt hành động rủi ro. Runbook cần có bước rollback, cô lập traffic, thu hồi credential và bảo toàn bằng chứng khi cần.

## 24. Báo cáo tuân thủ và chất lượng metadata

Nên có báo cáo định kỳ về:

- Namespace thiếu team owner hoặc cost center.
- Workload thiếu labels bắt buộc.
- Deployment không khai báo requests/limits.
- Namespace vượt hoặc thường xuyên chạm quota.
- Workload chạy privileged hoặc dùng hostPath.
- ServiceAccount có quyền quá rộng.
- Namespace thiếu NetworkPolicy baseline.
- Secret hoặc PVC không còn owner.
- Workload không có runbook/on-call route.
- Tài nguyên không hoạt động hoặc không còn được sử dụng.

Chỉ số tuân thủ cần gắn với owner và thời hạn xử lý. Một dashboard chỉ liệt kê vi phạm mà không có người chịu trách nhiệm sẽ không cải thiện governance.

## 25. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Namespace không có owner | Không biết ai xử lý hoặc trả chi phí | Bắt buộc owner team và cost center |
| Chỉ gắn label ở Namespace | Cost tool không phân loại được Pod | Propagate labels tới workload và Pod template |
| Dùng label làm cơ chế authorization | Người dùng có thể tự sửa metadata | Enforce bằng RBAC/admission và identity |
| Cấp cluster-admin cho team | Một team có thể ảnh hưởng toàn cluster | Role/RoleBinding theo namespace |
| Không có ResourceQuota | Một team có thể tiêu thụ quá nhiều tài nguyên | Quota và capacity review |
| Chỉ có quota, không có LimitRange | Pod có thể thiếu requests/limits | Default và validation tài nguyên |
| Coi quota là capacity được giữ riêng | Pod vẫn Pending khi node thiếu | Capacity planning và node pool headroom |
| Không có NetworkPolicy | Workload có thể giao tiếp rộng | Default deny và allow theo luồng cần thiết |
| Coi Namespace là ranh giới bảo mật hoàn chỉnh | Đánh giá thấp rủi ro dùng chung kernel/node | Kết hợp PSA, RBAC, network và node isolation |
| Ngoại lệ không có hạn | Quyền rộng tồn tại mãi | Owner, lý do, expiry và review |
| Không phân bổ chi phí shared infrastructure | Team không hiểu chi phí thực | Công bố mô hình showback/chargeback |

## 26. Checklist thiết lập namespace cho một team

- Namespace có tên theo convention và environment rõ ràng?
- Team owner, service owner và cost center đã được xác nhận?
- Labels chuẩn và annotations runbook/on-call đã có?
- Workload và Pod template có metadata nhất quán?
- RBAC chỉ cấp quyền cần thiết trong namespace?
- Có tách quyền deploy, observe và break-glass?
- ResourceQuota bao gồm CPU, memory, Pod, PVC, storage và dịch vụ cần kiểm soát?
- LimitRange đặt default/min/max hợp lý?
- Có capacity dự phòng cho rollout, autoscaling và node failure?
- Pod Security Admission phù hợp với workload?
- NetworkPolicy cho phép đúng luồng và đã kiểm tra CNI hỗ trợ?
- ServiceAccount và Secret access theo least privilege?
- Có dashboard, alert, SLO và runbook?
- Cost allocation bao gồm compute, storage, network và shared infrastructure?
- Có quy trình tăng quota, exception và thu hồi tài nguyên?
- Có owner chịu trách nhiệm review metadata và policy định kỳ?

## 27. Những điểm cần nắm vững

- Namespace tổ chức workload và phạm vi RBAC/quota, nhưng không tự tạo ranh giới kernel hoàn chỉnh.
- Labels hỗ trợ selector, báo cáo và phân bổ chi phí; annotations lưu metadata vận hành bổ sung.
- Ownership cần gắn với team/service, on-call, runbook, cost center và vòng đời workload.
- Platform team chịu trách nhiệm guardrail và nền tảng; application team chịu trách nhiệm ứng dụng, SLO, resource sizing và phản hồi sự cố.
- RBAC nên cấp quyền theo namespace và theo vai trò; không cấp cluster-admin mặc định.
- ResourceQuota giới hạn tổng tài nguyên/object của namespace nhưng không giữ sẵn node capacity.
- LimitRange đặt default/min/max cho container và hỗ trợ chuẩn hóa request/limit.
- Ngân sách cần bao gồm compute, storage, network, accelerator, observability và shared infrastructure.
- Showback minh bạch chi phí; chargeback phân bổ chi phí vào ngân sách của owner.
- Pod Security Admission, NetworkPolicy và admission policy biến quy ước thành guardrail có thể kiểm tra.
- Self-service và GitOps giúp nhóm triển khai độc lập trong phạm vi policy đã thống nhất.
- Ngoại lệ cần owner, lý do, phạm vi, thời hạn và quy trình review.

Khi chuẩn hóa nhãn, ownership, ngân sách và trách nhiệm vận hành, nhiều nhóm có thể cùng sử dụng cluster với quyền hạn rõ ràng, chi phí minh bạch và guardrail nhất quán, đồng thời vẫn giữ được khả năng tự phục vụ trong phạm vi được giao.
