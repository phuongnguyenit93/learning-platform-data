# Tách tài nguyên theo đội ngũ, dự án và môi trường

## Vì sao cần chính sách đa nhóm?

Một Kubernetes cluster có thể phục vụ nhiều đội ngũ cùng triển khai các sản phẩm khác nhau. Nhóm commerce có API và database của cửa hàng; nhóm analytics chạy pipeline xử lý dữ liệu; nhóm platform vận hành ingress, monitoring và các dịch vụ dùng chung. Mỗi nhóm có nhịp phát hành, nhu cầu tài nguyên, mức độ nhạy cảm dữ liệu và quyền vận hành riêng.

Nếu tất cả workload cùng dùng một namespace và cùng một bộ quyền, các nhóm dễ nhìn thấy hoặc thay đổi tài nguyên của nhau. Một nhóm có thể vô tình xóa Deployment của nhóm khác, một ứng dụng dev có thể truy cập dịch vụ production, hoặc một batch job tiêu thụ hết CPU và bộ nhớ khiến dịch vụ quan trọng thiếu tài nguyên. Khi không có quy ước về nhãn, quota và chủ sở hữu, việc phân bổ chi phí và điều tra sự cố cũng khó khăn.

Kubernetes cung cấp các cơ chế để tổ chức cluster theo nhiều tenant:

- **Namespace** nhóm tài nguyên theo đội ngũ, dự án hoặc môi trường.
- **ResourceQuota** giới hạn tổng tài nguyên và số object trong namespace.
- **LimitRange** đặt mặc định và giới hạn tài nguyên cho container hoặc Pod.
- **RBAC** xác định nhóm người dùng và ServiceAccount được phép thao tác tài nguyên nào.
- **NetworkPolicy** kiểm soát luồng mạng giữa Pod và namespace nếu CNI hỗ trợ thực thi.
- **Pod Security Admission** áp dụng mức bảo vệ cho Pod trong namespace.
- **Node pool, taint, affinity và storage policy** hỗ trợ phân tách workload theo năng lực và mức độ tin cậy.

Các cơ chế này phối hợp để tạo một mô hình vận hành nhiều nhóm có thể kiểm soát. Namespace là ranh giới tổ chức và phạm vi của nhiều chính sách Kubernetes, nhưng bản thân nó không phải ranh giới bảo mật hoàn chỉnh. Với workload không tin cậy hoặc yêu cầu tuân thủ nghiêm ngặt, có thể cần node hoặc cluster riêng cùng các biện pháp bảo vệ ở hạ tầng.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần thiết kế cách chia tài nguyên theo đội ngũ, dự án và môi trường, cấp quyền theo nguyên tắc tối thiểu, giới hạn mức tiêu thụ và kiểm soát giao tiếp giữa các tenant mà vẫn duy trì khả năng vận hành cluster.

## Chọn mô hình phân chia namespace

Namespace tạo phạm vi tên cho nhiều resource namespaced như Deployment, Pod, Service, ConfigMap, Secret, Job, Role và RoleBinding. Các tài nguyên như Node, Namespace, PersistentVolume và StorageClass có phạm vi cluster, không nằm bên trong một namespace.

Một mô hình phổ biến là tạo namespace theo đội ngũ, dự án và môi trường. Ví dụ:

| Namespace | Đội ngũ | Dự án | Môi trường |
| --- | --- | --- | --- |
| commerce-dev | commerce | commerce-platform | dev |
| commerce-staging | commerce | commerce-platform | staging |
| commerce-prod | commerce | commerce-platform | prod |
| analytics-dev | analytics | data-pipeline | dev |
| analytics-prod | analytics | data-pipeline | prod |
| platform-system | platform | shared-services | system |

Cách đặt tên nên nhất quán, ngắn và dễ dùng trong lệnh vận hành. Namespace name phải tuân thủ quy tắc DNS label của Kubernetes; không nên đưa tên người dùng hoặc thông tin nhạy cảm vào tên.

### Chọn ranh giới theo nhu cầu vận hành

Có nhiều cách tổ chức namespace:

- **Một namespace cho mỗi team:** đơn giản, nhưng khó tách quyền và quota giữa nhiều dự án hoặc môi trường của cùng team.
- **Một namespace cho mỗi project:** phù hợp khi dự án có nhiều workload cùng vòng đời; cần thêm quy ước để phân biệt môi trường.
- **Một namespace cho mỗi project và environment:** tạo ranh giới rõ hơn cho dev, staging và production, dễ áp dụng quyền, quota và policy khác nhau.
- **Namespace dùng chung cho dịch vụ nền tảng:** dành cho ingress controller, monitoring, logging, DNS và operator; chỉ nhóm platform được thay đổi.

Không có cấu trúc namespace duy nhất phù hợp mọi tổ chức. Cần chọn theo ranh giới sở hữu, quyền truy cập, quota, mạng, dữ liệu và quy trình release. Nếu hai nhóm có mức tin cậy hoặc yêu cầu tuân thủ rất khác nhau, việc dùng chung cluster có thể không phù hợp.

### Namespace không tự tạo cách ly hoàn chỉnh

Namespace giúp giới hạn tên và phạm vi của nhiều API object. RBAC có thể giới hạn người dùng theo namespace; ResourceQuota có thể giới hạn tài nguyên; NetworkPolicy có thể kiểm soát luồng mạng. Tuy nhiên:

- Một số tài nguyên có phạm vi cluster, chẳng hạn Node, PersistentVolume, StorageClass, ClusterRole và ClusterRoleBinding.
- Pod trong các namespace khác nhau vẫn có thể giao tiếp qua mạng nếu không có chính sách chặn và CNI thực thi NetworkPolicy.
- Pod có quyền quá rộng, đặc quyền hoặc khả năng truy cập node có thể vượt qua ranh giới tenant dự kiến.
- Secret chỉ được phân tách theo namespace ở API; cần kiểm soát RBAC, encryption at rest, backup và quyền truy cập control plane.
- Dùng chung node, kernel, runtime và control plane vẫn tạo ra một số rủi ro liên tenant.

Vì vậy, hãy xem namespace là lớp phân vùng quản trị đầu tiên. Với tenant không tin cậy, workload chạy mã tùy ý hoặc dữ liệu có yêu cầu cách ly cao, cân nhắc sandbox runtime, node pool riêng hoặc cluster riêng.

## Chuẩn hóa metadata cho team, project và environment

Labels giúp tìm kiếm, chọn workload, áp dụng policy và phân bổ chi phí. Mỗi namespace nên có bộ nhãn chuẩn để nhận diện chủ sở hữu và mục đích sử dụng.

Ví dụ:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: commerce-prod
  labels:
    platform.example.com/team: commerce
    platform.example.com/project: commerce-platform
    platform.example.com/environment: prod
    platform.example.com/cost-center: cc-042
    platform.example.com/data-classification: confidential
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit-version: latest
    pod-security.kubernetes.io/warn-version: latest
~~~

Các nhãn trên là ví dụ cho một tổ chức giả định. Tiền tố domain cần được thay bằng domain do tổ chức sở hữu. Nhãn team, project và environment nên có từ điển giá trị thống nhất; không để mỗi nhóm tự tạo nhiều biến thể như prod, production, live và prd.

Labels là metadata, không phải cơ chế phân quyền. Một người có quyền sửa Namespace có thể thay đổi nhãn; do đó không nên chỉ dựa vào nhãn do người dùng tự sửa để quyết định quyền truy cập nhạy cảm. Cần giới hạn quyền sửa Namespace và dùng admission policy để kiểm tra nhãn bắt buộc.

Có thể áp dụng quy ước tương tự lên Pod template và các tài nguyên quan trọng để hệ thống monitoring, cost reporting và inventory có thể tổng hợp dữ liệu nhất quán. Annotation phù hợp cho thông tin mô tả không dùng làm selector, chẳng hạn URL runbook hoặc mã ticket.

### Gắn nhãn cho workload

Ví dụ Deployment có nhãn team, project và environment trong Pod template:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: commerce-prod
  labels:
    platform.example.com/team: commerce
    platform.example.com/project: commerce-platform
    platform.example.com/environment: prod
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
        platform.example.com/team: commerce
        platform.example.com/project: commerce-platform
        platform.example.com/environment: prod
    spec:
      containers:
        - name: api
          image: registry.example.com/commerce/order-api:v3.2.0
~~~

Nhãn trong metadata của Deployment và nhãn trong Pod template phục vụ các mục đích khác nhau. Selector của Deployment phải khớp ổn định với nhãn Pod; không thay đổi selector tùy tiện sau khi tạo Deployment vì trường selector là immutable. Nhãn team/project/environment bổ sung khả năng lọc và báo cáo, không nên thay thế nhãn ứng dụng dùng để chọn Pod.

## Giới hạn mức tiêu thụ bằng ResourceQuota

ResourceQuota giới hạn tổng mức sử dụng tài nguyên hoặc số lượng object trong một namespace. Khi tổng yêu cầu mới vượt quota, API server có thể từ chối tạo hoặc cập nhật tài nguyên liên quan.

Quota có thể áp dụng cho:

- Tổng CPU requests và limits.
- Tổng memory requests và limits.
- Số lượng Pod, Deployment, Job, PVC, Service hoặc các object khác.
- Tổng dung lượng lưu trữ được yêu cầu.
- Một số tài nguyên mở rộng hoặc quota theo scope.

Ví dụ quota cho namespace production của commerce:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: commerce-prod-budget
  namespace: commerce-prod
spec:
  hard:
    requests.cpu: "20"
    requests.memory: 40Gi
    limits.cpu: "40"
    limits.memory: 80Gi
    pods: "60"
    persistentvolumeclaims: "20"
    requests.storage: 500Gi
    services.loadbalancers: "2"
~~~

Quota này giới hạn tổng CPU requests ở 20 core, memory requests ở 40 GiB, CPU limits ở 40 core, memory limits ở 80 GiB, tối đa 60 Pod, 20 PVC, 500 GiB dung lượng yêu cầu và 2 Service kiểu LoadBalancer trong namespace.

Quota là giới hạn tổng của namespace, không tự chia phần tài nguyên công bằng giữa các Deployment hoặc giữa các thành viên trong team. Nếu một ứng dụng dùng hết quota, ứng dụng khác trong cùng namespace có thể không tạo thêm Pod hoặc PVC. Vì vậy, có thể cần chia namespace nhỏ hơn hoặc dùng thêm chính sách nội bộ để phân bổ ngân sách giữa các dự án.

### ResourceQuota và requests/limits

CPU và memory quota thường dựa trên tổng requests và limits được khai báo trong Pod. Requests ảnh hưởng đến scheduling và cách Kubernetes tính mức tài nguyên được yêu cầu; limits đặt mức sử dụng tối đa ở cấp container theo cơ chế runtime.

Khi quota yêu cầu limits.cpu hoặc limits.memory, Pod có thể bị từ chối nếu container không khai báo limit tương ứng và không có LimitRange tự điền giá trị mặc định. Khi quota yêu cầu requests, workload cần khai báo requests hoặc được áp dụng default request phù hợp.

Không nên đặt quota chỉ theo mức sử dụng trung bình. Cần dựa trên capacity node, nhu cầu giờ cao điểm, mức dự phòng, số replica khi autoscaling và phần tài nguyên dành cho hệ thống nền tảng. Tổng quota của các namespace có thể lớn hơn capacity thực của cluster; quota là giới hạn quản trị, không phải cam kết tài nguyên luôn có sẵn.

### Giới hạn số lượng object

Quota object ngăn một tenant tạo quá nhiều tài nguyên điều khiển hoặc object lưu trữ. Ví dụ, giới hạn số Deployment, Job và Service giúp giảm nguy cơ một pipeline lỗi tạo hàng nghìn object.

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: commerce-object-counts
  namespace: commerce-dev
spec:
  hard:
    count/deployments.apps: "30"
    count/jobs.batch: "100"
    count/cronjobs.batch: "20"
    services: "40"
    configmaps: "100"
    secrets: "100"
~~~

Quota object cần được lựa chọn theo cách workload hoạt động. Job tạo theo từng lần chạy có thể tích lũy nhanh nếu không có TTL cleanup. Hãy kết hợp quota với chính sách dọn dẹp và lưu log ở hệ thống bên ngoài.

## Dùng LimitRange để đặt mặc định và giới hạn từng container

ResourceQuota kiểm soát tổng namespace. LimitRange đặt giá trị mặc định, mức tối thiểu và tối đa cho từng container hoặc Pod theo loại tài nguyên.

Ví dụ:

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: default-container-resources
  namespace: commerce-dev
spec:
  limits:
    - type: Container
      default:
        cpu: "1"
        memory: 1Gi
      defaultRequest:
        cpu: 200m
        memory: 256Mi
      min:
        cpu: 100m
        memory: 128Mi
      max:
        cpu: "2"
        memory: 2Gi
~~~

Trong ví dụ, container không khai báo limit sẽ nhận mặc định 1 CPU và 1 GiB memory; request mặc định là 200 millicore và 256 MiB. Mỗi container phải nằm trong khoảng tối thiểu và tối đa đã đặt.

LimitRange giúp workload mới có requests/limits ngay cả khi nhóm phát triển quên khai báo. Tuy nhiên, giá trị mặc định không phù hợp với mọi ứng dụng. Container xử lý dữ liệu lớn, JVM hoặc proxy sidecar có thể cần profile riêng. Nên công bố profile tài nguyên theo loại workload và theo dõi tỷ lệ throttling, OOMKilled cùng mức sử dụng thực tế để điều chỉnh.

Khi LimitRange và ResourceQuota cùng áp dụng, cần kiểm tra tính nhất quán. Ví dụ, nếu quota giới hạn tổng CPU requests nhưng defaultRequest quá cao, một nhóm có thể chỉ tạo được ít Pod hơn dự kiến.

## Cấp quyền theo team bằng RBAC

RBAC kiểm soát ai được thực hiện hành động nào trên tài nguyên Kubernetes. Trong mô hình đa nhóm, nên ánh xạ nhóm từ identity provider hoặc hệ thống định danh tổ chức vào RoleBinding trong namespace tương ứng.

- **Role** định nghĩa quyền trong một namespace.
- **RoleBinding** gắn Role hoặc ClusterRole vào user, group hoặc ServiceAccount trong namespace đó.
- **ClusterRole** định nghĩa quyền ở phạm vi cluster hoặc tập resource có thể dùng lại.
- **ClusterRoleBinding** cấp quyền ở phạm vi toàn cluster.

Một nhóm phát triển thường cần quản lý Deployment, Job, Service và ConfigMap trong namespace sở hữu. Họ có thể cần đọc Pod và log để chẩn đoán. Quyền đọc Secret, tạo RoleBinding, sửa NetworkPolicy hoặc xóa Namespace nên được cấp riêng theo trách nhiệm.

Ví dụ Role cho nhóm phát triển commerce:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: commerce-developer
  namespace: commerce-dev
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
  - apiGroups: ["apps"]
    resources: ["replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods", "configmaps", "events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["create", "update", "patch", "delete"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
  - apiGroups: ["batch"]
    resources: ["jobs", "cronjobs"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: commerce-developers
  namespace: commerce-dev
subjects:
  - kind: Group
    name: team-commerce
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: commerce-developer
  apiGroup: rbac.authorization.k8s.io
~~~

RoleBinding chỉ cấp quyền cho group team-commerce trong namespace commerce-dev. Cùng một Role có thể được dùng ở các namespace khác bằng các RoleBinding riêng, nhưng không nên tự động bind quyền dev sang staging hoặc production nếu mức trách nhiệm khác nhau.

Ví dụ trên không cấp quyền đọc Secret, sửa RBAC, tạo Pod đặc quyền, thao tác Node hoặc quản lý Namespace. Những quyền đó cần được xem xét riêng. Quyền tạo Pod hoặc workload cũng có thể gián tiếp cho phép sử dụng một ServiceAccount hoặc mount Secret trong namespace; cần đánh giá rủi ro của các quyền này thay vì chỉ nhìn danh sách resource mà Role cho phép.

### Quyền con người và quyền workload

Tách danh tính người vận hành khỏi ServiceAccount của ứng dụng:

- Người dùng tương tác qua OIDC hoặc cơ chế xác thực của tổ chức và được ánh xạ vào Group.
- Pipeline CI/CD dùng ServiceAccount hoặc workload identity riêng, chỉ có quyền triển khai vào namespace được giao.
- Operator dùng ServiceAccount riêng với quyền cần thiết cho các custom resource và tài nguyên mà nó quản lý.
- Ứng dụng chỉ nhận quyền truy cập Kubernetes API nếu thật sự cần.

Không dùng một ServiceAccount cluster-admin cho mọi pipeline. Nếu token của pipeline bị lộ, phạm vi tác động sẽ rất lớn. Ưu tiên token ngắn hạn, audience phù hợp và quyền tối thiểu.

### Kiểm tra quyền trước khi vận hành

Dùng kubectl auth can-i để kiểm tra quyền của danh tính hiện tại:

~~~bash
kubectl auth can-i create deployments -n commerce-dev
kubectl auth can-i delete pods -n commerce-prod
kubectl auth can-i get secrets -n commerce-dev
kubectl auth can-i --list -n commerce-dev
~~~

Kết quả phụ thuộc context và danh tính đang sử dụng. Kiểm tra cả quyền được cấp qua RoleBinding và ClusterRoleBinding. Nếu người dùng có quyền từ nhiều binding, quyền hiệu lực là tổng hợp các quyền được cấp; RoleBinding hạn chế phạm vi của binding đó nhưng không thể thu hồi quyền rộng đã được cấp ở nơi khác.

## Kiểm soát giao tiếp giữa các nhóm bằng NetworkPolicy

Mặc định, Pod có thể giao tiếp qua mạng cluster theo cấu hình CNI và Service. Namespace riêng không tự chặn lưu lượng giữa các namespace. NetworkPolicy xác định ingress và egress được phép cho nhóm Pod được chọn.

NetworkPolicy chỉ có hiệu lực nếu network plugin/CNI của cluster hỗ trợ thực thi. Một manifest được API server chấp nhận không bảo đảm traffic đã bị chặn nếu CNI không triển khai tính năng này.

### Bắt đầu bằng chính sách mặc định từ chối

Ví dụ trong namespace commerce-prod, chặn ingress và egress của mọi Pod trước khi thêm các luật cho phép cụ thể:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: commerce-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Sau khi áp dụng default deny, cần thêm các policy cho phép DNS, ingress từ gateway được tin cậy và egress đến dependency bắt buộc. Nếu quên luật DNS, Pod có thể không phân giải được tên Service. Nếu quên egress đến database, ứng dụng có thể báo timeout dù database đang khỏe.

### Cho phép DNS đến CoreDNS

Ví dụ cho phép Pod trong namespace commerce-prod gửi truy vấn DNS đến Pod DNS trong kube-system:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns
  namespace: commerce-prod
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

Nhãn k8s-app=kube-dns là nhãn phổ biến nhưng không bắt buộc ở mọi bản phân phối. Cần kiểm tra nhãn Pod DNS thực tế của cluster và thay selector cho phù hợp. Một số cluster dùng NodeLocal DNSCache hoặc kiến trúc DNS khác; khi đó chính sách egress phải cho phép đúng đích DNS mà Pod sử dụng.

### Chỉ cho phép API truy cập database

Giả sử database chạy trong namespace data, Pod database có nhãn app=postgres và API có nhãn app=order-api trong namespace commerce-prod. Trước tiên, namespace data cũng cần được cách ly ingress để luật allowlist thực sự giới hạn nguồn kết nối:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: data-default-deny-ingress
  namespace: data
spec:
  podSelector: {}
  policyTypes:
    - Ingress
~~~

NetworkPolicy ở namespace data sau đó chỉ cho phép các Pod API đã chọn truy cập cổng PostgreSQL:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-commerce-api-to-postgres
  namespace: data
spec:
  podSelector:
    matchLabels:
      app: postgres
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              platform.example.com/team: commerce
              platform.example.com/environment: prod
          podSelector:
            matchLabels:
              app: order-api
      ports:
        - protocol: TCP
          port: 5432
~~~

Trong một peer, namespaceSelector và podSelector cùng xuất hiện sẽ được kết hợp theo phép AND: Pod phải nằm trong namespace có nhãn phù hợp và chính Pod đó phải có nhãn app=order-api. Namespace data cũng cần nhãn đúng theo quy ước của tổ chức. Các workload khác không được phép vào database qua luật này, trừ khi có NetworkPolicy cho phép khác.

NetworkPolicy có tính cộng dồn: nếu nhiều policy chọn cùng Pod, tập lưu lượng được cho phép là hợp của các luật ingress hoặc egress tương ứng. Một policy cho phép không thể bị policy khác phủ định bằng một luật deny cụ thể. Vì vậy, khi thiết kế cần kiểm tra toàn bộ policy áp dụng lên Pod, không chỉ một file.

Khi namespace commerce-prod đã bật default deny egress, Pod API cũng cần một luật egress cho phép kết nối đến PostgreSQL. Luồng mạng phải được cho phép ở cả phía gửi và phía nhận:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-order-api-to-postgres
  namespace: commerce-prod
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: postgres
      ports:
        - protocol: TCP
          port: 5432
~~~

## Bảo vệ Pod theo môi trường

Pod Security Admission cung cấp ba chế độ chính để áp dụng tiêu chuẩn bảo mật Pod ở cấp namespace:

- **enforce:** từ chối Pod không đáp ứng mức chính sách.
- **audit:** ghi nhận vi phạm trong audit event/log theo cấu hình.
- **warn:** trả cảnh báo cho người tạo hoặc cập nhật Pod.

Các mức chuẩn gồm privileged, baseline và restricted. Môi trường production thường hướng tới restricted nếu workload tương thích. Có thể bắt đầu bằng audit và warn, xử lý workload vi phạm rồi mới bật enforce để tránh làm hỏng rollout bất ngờ.

Namespace mẫu ở phần nhãn dùng enforce=restricted và audit/warn=restricted. Nhãn phiên bản chính sách nên được cố định theo phiên bản Kubernetes đã kiểm thử hoặc dùng latest khi tổ chức chủ động chấp nhận thay đổi theo phiên bản cluster. Khi nâng cấp Kubernetes, cần đánh giá lại workload có còn đáp ứng tiêu chuẩn hay không.

Pod Security Admission kiểm soát cấu hình Pod theo chuẩn bảo mật, nhưng không thay thế RBAC, NetworkPolicy, image scanning, secret management hoặc bảo vệ node. Một số ngoại lệ cho workload hệ thống cần được giới hạn trong namespace riêng và quy trình phê duyệt.

## Phân tách node và storage cho workload đặc thù

Một số workload cần phần cứng hoặc mức cách ly khác nhau: GPU, dữ liệu nhạy cảm, license đặc biệt, I/O cao hoặc yêu cầu chạy trên node có kiểm soát. Có thể dùng node pool riêng, label, taint, toleration, node affinity và storage policy.

### Node pool riêng

Ví dụ node dành cho workload thanh toán được gắn nhãn trong miền được bảo vệ và taint bởi nhóm quản trị hạ tầng:

~~~bash
kubectl label node worker-pay-01 platform.example.com.node-restriction.kubernetes.io/pool=payments
kubectl taint node worker-pay-01 dedicated=payments:NoSchedule
~~~

Pod cần node pool này phải có nodeSelector hoặc node affinity cùng toleration tương ứng:

~~~yaml
spec:
  nodeSelector:
    platform.example.com.node-restriction.kubernetes.io/pool: payments
  tolerations:
    - key: dedicated
      operator: Equal
      value: payments
      effect: NoSchedule
~~~

Taint ngăn Pod không có toleration được scheduler đặt lên node; toleration cho phép Pod phù hợp chạy ở đó. NodeSelector yêu cầu Pod chọn node có nhãn tương ứng. Toleration một mình không buộc Pod chạy trên node chuyên dụng.

Nhãn node dùng cho cách ly cần được bảo vệ khỏi việc kubelet hoặc tenant tự sửa. Với yêu cầu bảo mật cao, bật Node authorizer và admission plugin NodeRestriction, rồi dùng nhãn thuộc miền node-restriction.kubernetes.io như ví dụ; đồng thời chỉ nhóm platform được quyền sửa Node. Taint và label là tín hiệu scheduling, không thay thế cách ly kernel hoặc hạ tầng riêng.

### Storage theo tenant và môi trường

PVC là tài nguyên namespaced; PersistentVolume và StorageClass có phạm vi cluster. Việc tạo PVC trong namespace riêng không tự đảm bảo backend volume được tách biệt về quyền, mã hóa hoặc hiệu năng.

Khi thiết kế storage đa nhóm, cần thống nhất:

- StorageClass nào được phép dùng ở dev, staging và production.
- Dung lượng tối đa, quota PVC và tổng dung lượng yêu cầu.
- Access mode và topology phù hợp với workload.
- Chính sách reclaim khi PVC bị xóa.
- Mã hóa dữ liệu, quyền truy cập backend và phân tách tài khoản cloud.
- Snapshot, backup, retention và nơi lưu bản sao.
- Quy trình mở rộng volume và xử lý sự cố attach/mount.

Có thể dùng ResourceQuota để giới hạn số PVC và tổng requests.storage trong namespace. StorageClass có thể phản ánh các profile như standard, fast-ssd hoặc encrypted, nhưng tên class không tự chứng minh backend đã đáp ứng yêu cầu; nhóm platform cần công bố và kiểm thử đặc tính thực tế.

## Mẫu baseline cho một namespace mới

Một namespace dùng cho team/project/environment thường cần một bộ tài nguyên nền tảng thống nhất:

1. Namespace với nhãn team, project, environment, cost center và data classification.
2. ResourceQuota cho CPU, memory, Pod, PVC, storage và object count.
3. LimitRange đặt requests/limits mặc định và min/max.
4. Role và RoleBinding cho group của team.
5. ServiceAccount riêng cho pipeline và workload cần gọi API.
6. NetworkPolicy mặc định từ chối và các luật cho phép có chủ đích.
7. Pod Security Admission labels phù hợp môi trường.
8. StorageClass và quy tắc backup được công bố cho tenant.
9. Resource monitoring, log, alert và cost allocation.
10. Owner, contact và runbook để tiếp nhận sự cố.

Không nên cho mỗi team tự tạo namespace production bằng quyền cluster-admin. Nhóm platform có thể cung cấp namespace qua GitOps hoặc một quy trình self-service có kiểm tra policy. Template chuẩn giúp mỗi tenant nhận cùng baseline và giảm sai lệch cấu hình.

## Ví dụ chính sách theo từng môi trường

| Thành phần | Dev | Staging | Production |
| --- | --- | --- | --- |
| Người có quyền triển khai | Thành viên team và pipeline dev | Team/pipeline release | Pipeline release; quyền khẩn cấp có kiểm soát |
| ResourceQuota | Phù hợp thử nghiệm, giới hạn rõ | Gần cấu hình production nhưng có ngân sách riêng | Dựa trên capacity, SLO và headroom |
| NetworkPolicy | Hạn chế giữa namespace, cho phép dependency dev | Gần giống production | Default deny, allowlist luồng cần thiết |
| Pod Security | Baseline hoặc Restricted theo workload | Restricted là mục tiêu | Restricted và ngoại lệ được duyệt |
| Secret | Dữ liệu thử nghiệm, không dùng credential production | Credential riêng | Secret production qua secret manager và rotation |
| Node placement | Node pool dùng chung có quota | Node pool phù hợp kiểm thử | Pool chuyên dụng nếu yêu cầu tin cậy hoặc hiệu năng |
| Storage | Dữ liệu có thể tái tạo | Snapshot/backup theo mục đích thử nghiệm | Mã hóa, backup, restore drill và retention được xác định |
| Thay đổi policy | Linh hoạt trong phạm vi team | Qua review | Có phê duyệt, audit và kế hoạch rollback |

Không nên sao chép dữ liệu production sang dev chỉ để tạo dữ liệu thử nghiệm. Nếu cần dữ liệu gần thực tế, hãy dùng dữ liệu đã được làm sạch hoặc ẩn danh theo chính sách dữ liệu của tổ chức.

## Quản lý policy bằng GitOps và admission control

Các tài nguyên nền tảng như Namespace, ResourceQuota, LimitRange, RoleBinding, NetworkPolicy và Pod Security labels nên được quản lý từ repository hoặc hệ thống policy tập trung. Mỗi thay đổi cần có owner, review và lịch sử để có thể truy vết.

Admission control giúp ngăn cấu hình sai trước khi object được lưu:

- Bắt buộc namespace có nhãn team, project và environment.
- Từ chối workload production không có requests/limits.
- Chặn container privileged, hostPath hoặc hostNetwork nếu không có ngoại lệ được duyệt.
- Hạn chế image registry theo allowlist.
- Không cho team tự tạo ClusterRoleBinding hoặc sửa Namespace ngoài phạm vi.
- Yêu cầu ServiceAccount riêng cho workload có truy cập API.

Có thể triển khai policy bằng Pod Security Admission, ValidatingAdmissionPolicy hoặc công cụ như Kyverno/Gatekeeper tùy cluster. Policy nên có giai đoạn audit/warn, thử nghiệm trên staging và quy trình ngoại lệ có thời hạn. Một policy mới áp dụng trực tiếp ở enforce có thể chặn rollout của ứng dụng hiện hữu.

GitOps cũng cần phân tách quyền: team có thể thay đổi manifest trong namespace sở hữu; repository platform giữ baseline và policy dùng chung. Không cấp quyền sửa policy toàn cluster cho nhóm chỉ cần triển khai ứng dụng.

## Theo dõi công bằng tài nguyên và phân bổ chi phí

Quản trị đa nhóm không dừng ở việc từ chối request vượt quota. Nhóm platform cần theo dõi mức sử dụng thực tế và khả năng đáp ứng của cluster:

- CPU request so với CPU usage, throttling và mức độ bận của node.
- Memory request so với usage, OOMKilled và memory pressure.
- Số Pod Pending, restart, quota rejection và thời gian scheduling.
- Dung lượng PVC, tốc độ tăng trưởng, IOPS và throughput.
- Network traffic giữa namespace và lưu lượng ra ngoài.
- Chi phí theo team, project, environment và cost center.

Labels giúp gắn tài nguyên với owner và cost center, nhưng hệ thống chargeback/showback cần thu thập metric và chi phí thực tế từ node, storage, load balancer và dịch vụ dùng chung. Cần thống nhất cách phân bổ chi phí shared infrastructure để tổng chi phí tenant không bị thiếu hoặc tính trùng.

Khi một team liên tục chạm quota, cần phân tích xem do nhu cầu tăng trưởng, requests quá cao, Pod rò rỉ hay quota ban đầu không phù hợp. Tăng quota chỉ là một lựa chọn sau khi đã đánh giá capacity và ảnh hưởng đến các tenant khác.

## Chẩn đoán sự cố chính sách đa nhóm

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Pod bị từ chối khi tạo | ResourceQuota hoặc LimitRange không đáp ứng | Describe namespace, quota, limitrange và event |
| Pod Pending dù quota còn | Thiếu capacity node, taint/affinity hoặc PVC chưa bind | Describe Pod, scheduler event, node và PVC |
| Người dùng nhận Forbidden | Thiếu Role/RoleBinding hoặc bị ràng buộc ở cluster scope | Kiểm tra context, auth can-i, RoleBinding và ClusterRoleBinding |
| Pod không truy cập được database | NetworkPolicy thiếu luật egress/ingress, DNS hoặc CNI không thực thi policy | Kiểm tra policy hai namespace, EndpointSlice và CNI |
| Workload production bị admission từ chối | Pod không đáp ứng Pod Security hoặc policy tùy chỉnh | Đọc warning/audit, securityContext và policy violation |
| Team nhìn thấy hoặc sửa tài nguyên ngoài phạm vi | RoleBinding quá rộng hoặc có ClusterRoleBinding ngoài dự kiến | Kiểm tra quyền hiệu lực và audit log |
| Chi phí không gắn được owner | Thiếu hoặc sai labels | Kiểm tra namespace/workload labels và quy tắc cost reporting |
| PVC bị cấp sai profile | StorageClass hoặc quyền tạo PVC không được kiểm soát | Kiểm tra PVC, StorageClass, quota và backend policy |

Các lệnh thường dùng:

~~~bash
# Xem namespace và nhãn
kubectl get namespaces --show-labels
kubectl describe namespace commerce-prod

# Kiểm tra quota và giới hạn
kubectl get resourcequota,limitrange -n commerce-prod
kubectl describe resourcequota -n commerce-prod

# Kiểm tra RBAC hiệu lực
kubectl auth can-i create deployments -n commerce-dev
kubectl auth can-i get secrets -n commerce-prod
kubectl get rolebindings -n commerce-prod

# Kiểm tra NetworkPolicy
kubectl get networkpolicy -A
kubectl describe networkpolicy -n commerce-prod

# Kiểm tra scheduling và storage
kubectl get pods -n commerce-prod -o wide
kubectl describe pod <pod-name> -n commerce-prod
kubectl get pvc -n commerce-prod
kubectl get storageclass
~~~

Khi kiểm tra quyền của một người dùng khác, cần dùng danh tính hoặc cơ chế impersonation được cấp phép; lệnh auth can-i mặc định kiểm tra danh tính hiện tại. Không dùng quyền admin để kết luận rằng quyền của team đã được cấu hình đúng.

## Checklist onboarding một team mới

1. Xác định team owner, project owner, môi trường và cost center.
2. Chọn namespace theo ranh giới dự án và môi trường.
3. Gắn nhãn chuẩn và kiểm soát quyền sửa metadata.
4. Đặt ResourceQuota theo capacity và ngân sách được duyệt.
5. Tạo LimitRange với mặc định phù hợp workload của team.
6. Ánh xạ Group từ identity provider vào RoleBinding đúng namespace.
7. Cấp ServiceAccount riêng cho pipeline và ứng dụng cần gọi API.
8. Áp dụng NetworkPolicy mặc định từ chối và mở các luồng cần thiết.
9. Bật Pod Security Admission theo mức phù hợp và ghi nhận ngoại lệ.
10. Chọn StorageClass, backup, retention và quy trình restore.
11. Cấu hình node placement nếu workload có yêu cầu đặc biệt.
12. Bật monitoring, logging, alert, cost reporting và runbook.
13. Thử nghiệm quyền, quota, network và admission trên workload mẫu trước khi bàn giao.
14. Xác nhận quy trình thay đổi, escalation và thu hồi quyền khi thành viên rời team.

## Nguyên tắc vận hành

- Chia namespace theo ranh giới sở hữu, dự án và môi trường có ý nghĩa vận hành.
- Xem namespace là lớp phân vùng quản trị, không phải ranh giới bảo mật duy nhất.
- Chuẩn hóa labels để truy vết owner, môi trường, dữ liệu và chi phí; không dùng label thay cho RBAC.
- Dùng ResourceQuota để giới hạn tổng tài nguyên và object; dùng LimitRange để đặt mặc định và min/max.
- Cấp quyền qua Group, Role và RoleBinding theo nguyên tắc tối thiểu.
- Tách danh tính con người, pipeline, operator và workload.
- Áp dụng NetworkPolicy có chủ đích và xác minh CNI thực thi chính sách.
- Dùng Pod Security Admission cùng admission policy để ngăn cấu hình rủi ro.
- Tách node hoặc cluster khi mức độ tin cậy, tuân thủ hoặc rủi ro yêu cầu cách ly mạnh hơn.
- Quản lý baseline bằng GitOps, audit thay đổi và có quy trình ngoại lệ.
- Theo dõi mức sử dụng và công bằng tài nguyên để điều chỉnh quota dựa trên dữ liệu.

Một cluster đa nhóm vận hành tốt cần ranh giới sở hữu rõ, quyền truy cập tối thiểu, ngân sách tài nguyên, chính sách mạng và tiêu chuẩn bảo mật nhất quán. Namespace giúp tổ chức workload; quota và LimitRange kiểm soát tiêu thụ; RBAC điều khiển thao tác API; NetworkPolicy giới hạn giao tiếp; Pod Security Admission và node/storage policy bổ sung các lớp bảo vệ. Khi các chính sách này được chuẩn hóa và quản lý có kiểm soát, nhiều đội ngũ có thể chia sẻ nền tảng Kubernetes mà vẫn giữ được khả năng tự chủ, truy vết và vận hành an toàn.
