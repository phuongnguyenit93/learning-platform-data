# Phân biệt ranh giới tổ chức logic với mức cô lập bảo mật thực tế

Trong một Kubernetes cluster, nhiều nhóm có thể cùng triển khai ứng dụng, dùng chung node, network, control plane và hệ thống lưu trữ. Namespace giúp chia tài nguyên theo nhóm, môi trường hoặc ứng dụng; RBAC, quota và policy giúp quản trị quyền sử dụng. Tuy nhiên, việc đặt hai nhóm vào hai namespace khác nhau không tự động tạo ra hai vùng bảo mật độc lập.

Ranh giới tổ chức logic trả lời câu hỏi “tài nguyên thuộc team nào, ai quản lý và được cấp ngân sách bao nhiêu?”. Ranh giới bảo mật trả lời câu hỏi “một nhóm có thể đọc dữ liệu, gọi workload, chiếm tài nguyên hoặc tác động tới nhóm khác đến mức nào nếu tài khoản hay workload của họ bị xâm nhập?”.

Hai mục tiêu này liên quan nhưng không đồng nhất. Một namespace riêng có thể giúp quản lý ownership và quota, nhưng nếu không có RBAC phù hợp, network policy, admission controls và giới hạn quyền lên node, một tenant vẫn có thể tác động tới tài nguyên dùng chung hoặc workload của tenant khác.

## 1. Ranh giới logic và ranh giới bảo mật

**Ranh giới logic** là cách tổ chức tài nguyên để nhiều team làm việc có trật tự. Ví dụ, team thanh toán dùng namespace `payments`, team catalog dùng namespace `catalog`, còn mỗi team có quota và quy ước label riêng.

**Ranh giới bảo mật** là tập hợp cơ chế kỹ thuật ngăn một principal vượt khỏi quyền được cấp. Cơ chế đó phải kiểm soát API, network, workload, node, dữ liệu và các thành phần control plane dùng chung.

| Câu hỏi | Ranh giới logic | Ranh giới bảo mật |
| --- | --- | --- |
| Tài nguyên thuộc ai? | Namespace, label, annotation, naming convention | RBAC và admission policy xác định ai được xem/sửa |
| Ai được thao tác? | Quy ước ownership của team | User/group/ServiceAccount và quyền API thực tế |
| Team có nhìn thấy nhau không? | Dashboard, folder, namespace filter | Authorization, Secret access và API discovery |
| Workload có gọi nhau được không? | Service name và namespace | NetworkPolicy, CNI enforcement, mTLS và identity |
| Team có ảnh hưởng tài nguyên chung không? | Quota và quy trình vận hành | Admission controls, RBAC, resource governance và node isolation |
| Một workload bị chiếm quyền sẽ ảnh hưởng tới đâu? | Không thể kết luận chỉ từ namespace | Phải đánh giá toàn bộ trust boundary và failure domain |

Một thiết kế multi-team tốt dùng namespace làm đơn vị tổ chức, sau đó bổ sung những lớp cô lập phù hợp với mức độ tin cậy và rủi ro của từng nhóm.

## 2. Namespace giúp phân chia tài nguyên, không phải security boundary hoàn chỉnh

Namespace là phạm vi tên và quản lý cho nhiều tài nguyên Kubernetes như Pod, Deployment, Service, ConfigMap, Secret, Role và RoleBinding. Hai namespace có thể chứa tài nguyên trùng tên mà không xung đột.

Namespace hữu ích để:

- Tách tài nguyên theo team, ứng dụng hoặc môi trường.
- Gắn quota và LimitRange.
- Áp dụng Pod Security Admission theo namespace.
- Gắn NetworkPolicy cho workload.
- Phân quyền bằng Role và RoleBinding.
- Lọc dashboard, log và chi phí theo ownership.

Nhưng namespace không tạo control plane riêng, không tạo kernel riêng và cũng không tự ngăn traffic giữa các Pod. Nhiều namespace vẫn dùng chung:

- Kubernetes API server và control plane.
- Worker node, kernel, container runtime và kubelet.
- CNI, DNS, ingress/gateway và hạ tầng mạng.
- Storage backend, CSI controller và một số tài nguyên cluster-scoped.
- CRD, operator, admission webhook và controller dùng chung.

Một số tài nguyên có phạm vi cluster thay vì namespace, ví dụ Node, PersistentVolume, StorageClass, ClusterRole, ClusterRoleBinding, CustomResourceDefinition và nhiều loại policy cấp cluster. Quyền quản lý chúng cần được kiểm soát riêng.

### 2.1. Mô hình mặc định không nên được hiểu là cách ly network

Nếu cluster chưa có NetworkPolicy phù hợp và CNI không áp dụng chính sách khác, Pod có thể giao tiếp với Pod khác theo cấu hình network của cluster. Việc hai Pod nằm ở hai namespace khác nhau không tự động chặn kết nối.

Tương tự, một Service trong namespace `payments` có thể được gọi từ namespace `catalog` nếu network và ứng dụng cho phép. Tên DNS đầy đủ thường có dạng:

~~~text
<service>.<namespace>.svc.cluster.local
~~~

DNS giúp tìm địa chỉ service; nó không phải cơ chế authorization.

### 2.2. Quyền tạo Pod có thể làm lộ Secret cùng namespace

Một điểm dễ bị bỏ sót: không có quyền gọi API `get secrets` không đồng nghĩa người dùng không thể lấy Secret. Nếu principal được phép tạo hoặc sửa Pod/Deployment trong namespace, họ có thể khai báo Pod mount Secret mà workload đó có thể đọc, tùy các admission policy và cơ chế bảo vệ khác.

Vì vậy, quyền `create`/`patch` workload trong một namespace có thể tương đương quyền sử dụng những Secret mà Pod được phép tham chiếu trong namespace đó. Không đặt Secret của các trust domain khác nhau chung một namespace rồi kỳ vọng chỉ cần bỏ quyền `get secrets` là đủ cách ly.

Quyền `pods/exec`, `pods/attach`, `pods/portforward`, sửa ServiceAccount hoặc sửa RoleBinding cũng cần được xem xét như quyền có thể tác động tới dữ liệu và workload của nhóm.

## 3. Chọn mô hình multi-tenancy theo mức độ tin cậy

Không có một mô hình phù hợp cho mọi tổ chức. Cần xác định các nhóm có tin cậy lẫn nhau không, có dùng chung dữ liệu không, yêu cầu tuân thủ ra sao và mức ảnh hưởng chấp nhận được nếu một tenant bị xâm nhập.

| Mô hình | Cách tổ chức | Ưu điểm | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| Nhiều team trong một namespace | Các team chia sẻ tài nguyên và quyền trong cùng namespace | Đơn giản cho nhóm nhỏ, ứng dụng gắn kết | Khó giới hạn Secret, quyền tạo Pod, quota và ownership giữa trust domain |
| Namespace riêng cho mỗi team | Mỗi team có namespace và RoleBinding riêng | Dễ phân bổ quota, policy và ownership | Vẫn chia sẻ node, kernel, control plane và hạ tầng mạng |
| Namespace riêng theo team và môi trường | Ví dụ `payments-dev`, `payments-prod` | Giảm ảnh hưởng giữa dev/prod, dễ áp policy khác nhau | Tăng số namespace và yêu cầu tự động hóa governance |
| Cluster riêng cho từng trust domain | Tách control plane và worker pool | Cách ly mạnh hơn ở lớp Kubernetes và node | Chi phí, vận hành, upgrade và observability phức tạp hơn |
| Hạ tầng/tài khoản cloud riêng | Tách cluster, network, identity và account/project | Ranh giới quản trị và blast radius mạnh hơn | Tăng chi phí và yêu cầu vận hành liên vùng |

### 3.1. Khi nào namespace riêng thường đủ?

Namespace riêng có thể phù hợp khi:

- Các team thuộc cùng tổ chức và có mức tin cậy tương đương.
- Workload không chạy code tùy ý của người dùng không tin cậy.
- Quyền cluster-admin và quyền lên node chỉ thuộc platform team.
- RBAC, network policy, Pod Security Admission và quota được áp dụng tập trung.
- Rủi ro chia sẻ kernel, control plane và node được chấp nhận.

### 3.2. Khi nào cần cluster hoặc hạ tầng riêng?

Nên xem xét cluster riêng hoặc tài khoản/hạ tầng riêng khi:

- Tenant không tin cậy lẫn nhau hoặc chạy workload do khách hàng cung cấp.
- Có yêu cầu pháp lý, compliance hoặc data residency cần tách biệt rõ.
- Workload cần privileged container, kernel module, host access hoặc quyền hạ tầng đặc biệt.
- Một tenant có thể gây ảnh hưởng nghiêm trọng tới availability của tenant khác.
- Cần giới hạn quyền quản trị control plane, CRD, operator hoặc admission webhook.
- Chấp nhận chi phí vận hành cao hơn để giảm blast radius.

Cluster riêng tạo ranh giới mạnh hơn namespace, nhưng vẫn cần xem xét cloud account, VPC/VNet, IAM, registry, DNS, storage và tài khoản vận hành có còn dùng chung hay không. “Cluster riêng” không tự động có nghĩa toàn bộ hạ tầng đã độc lập.

## 4. Xây dựng danh tính và RBAC theo team

Kubernetes xác thực principal qua user, group, ServiceAccount hoặc cơ chế tích hợp identity provider. RBAC quyết định principal được phép thực hiện hành động nào trên API.

### 4.1. Role và RoleBinding cho quyền namespaced

Role định nghĩa quyền trong một namespace. RoleBinding gắn Role hoặc ClusterRole với user/group/ServiceAccount trong namespace đó.

Ví dụ team catalog được xem và quản lý Deployment, Pod, Service trong namespace `catalog-dev`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-developer
  namespace: catalog-dev
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch", "create", "update", "patch"]
  - apiGroups: [""]
    resources: ["pods", "services", "configmaps"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-developers
  namespace: catalog-dev
subjects:
  - kind: Group
    name: team-catalog
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-developer
~~~

Tên group trong ví dụ phải khớp với group mà identity provider hoặc authenticator cung cấp. Không tự tạo group bằng cách đặt tên trong YAML; danh tính cần được cấu hình ở lớp xác thực.

RoleBinding giới hạn quyền namespaced vào namespace được khai báo. Dù nó tham chiếu một ClusterRole, quyền được cấp qua RoleBinding vẫn bị giới hạn theo namespace đối với tài nguyên namespaced.

### 4.2. ClusterRole và ClusterRoleBinding cần được kiểm soát chặt

ClusterRole định nghĩa quyền có thể áp dụng cho tài nguyên cấp cluster hoặc được tái sử dụng trong namespace. ClusterRoleBinding gắn quyền ở phạm vi cluster.

Không cấp `cluster-admin` cho developer hoặc workload thông thường. Quyền quản lý Node, Namespace, ClusterRole, ClusterRoleBinding, CRD, admission webhook hoặc StorageClass có thể ảnh hưởng toàn cluster.

Tách các vai trò:

- Platform administrator quản lý cluster, node, CNI, CSI, CRD và policy cấp cluster.
- Namespace/team administrator quản lý workload và tài nguyên trong namespace được giao.
- Developer triển khai và xem trạng thái ứng dụng trong phạm vi cần thiết.
- ServiceAccount của ứng dụng chỉ có quyền API tối thiểu, hoặc tắt token tự động nếu không cần gọi Kubernetes API.

### 4.3. Quyền quản lý workload phải được xem như quyền nhạy cảm

Khi cấp quyền `create`, `update` hoặc `patch` Deployment/Pod, cần xem xét người dùng có thể:

- Chọn ServiceAccount khác trong cùng namespace.
- Mount Secret hoặc ConfigMap.
- Chạy image tùy ý.
- Thêm volume, init container hoặc sidecar.
- Khai báo hostPath, hostNetwork hoặc privileged nếu admission policy cho phép.
- Chạy lệnh trong Pod qua `exec` nếu có quyền tương ứng.

RBAC chỉ kiểm soát thao tác API, không diễn giải đầy đủ ý nghĩa bảo mật của mọi trường Pod spec. Cần admission policy để giới hạn những cấu hình workload được phép.

### 4.4. Kiểm tra quyền hiệu lực

~~~bash
kubectl auth can-i create deployments \
  --as=alice@example.internal \
  -n catalog-dev

kubectl auth can-i get secrets \
  --as=alice@example.internal \
  -n catalog-dev

kubectl auth can-i create clusterrolebindings \
  --as=alice@example.internal
~~~

Lệnh impersonation cần người thực hiện có quyền impersonate principal tương ứng. Kiểm tra quyền trực tiếp bằng `kubectl auth can-i` và rà soát tất cả RoleBinding/ClusterRoleBinding; không suy ra quyền chỉ từ một Role.

## 5. Namespace quota và resource governance

ResourceQuota giới hạn tổng tài nguyên hoặc số lượng object trong namespace. LimitRange có thể đặt request/limit mặc định và giới hạn cho từng Pod/container.

Ví dụ quota cho namespace của team:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: catalog-budget
  namespace: catalog-dev
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    pods: "40"
    services: "20"
    persistentvolumeclaims: "10"
~~~

Ví dụ LimitRange:

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: catalog-container-defaults
  namespace: catalog-dev
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: "1"
        memory: 1Gi
      max:
        cpu: "4"
        memory: 8Gi
~~~

Quota giúp ngăn một team sử dụng hết capacity được chia sẻ. Tuy nhiên:

- Quota không phải ranh giới bí mật dữ liệu.
- Quota không bảo đảm tài nguyên còn lại nằm đúng node hoặc zone.
- Quota không tự phân bổ CPU vật lý riêng cho team.
- Quota không thay thế node capacity planning hoặc autoscaling.
- Một số tài nguyên cluster-scoped không được giới hạn bằng quota namespaced thông thường.

Đặt requests/limits và quota dựa trên nhu cầu, mức ưu tiên và headroom vận hành. Quota quá thấp có thể chặn rollout; quota quá cao có thể làm nhiều team cùng cạnh tranh tài nguyên node.

### 5.1. Giới hạn tác động từ workload ưu tiên cao

PriorityClass và preemption ảnh hưởng tới việc Pod nào được ưu tiên khi thiếu tài nguyên. Không cho tenant tự tạo PriorityClass có giá trị tùy ý hoặc dùng class đặc quyền. Platform team nên quản lý các class dùng chung và admission policy để giới hạn nhóm được phép tham chiếu.

ResourceQuota có thể dùng `scopeSelector` với `scopeName: PriorityClass` để giới hạn số Pod được tạo với một nhóm PriorityClass nhất định. Cách này kiểm soát mức sử dụng Pod theo class; nó không thay thế việc kiểm soát ai được tạo PriorityClass hoặc gán class có giá trị cao.

Ví dụ giới hạn tối đa 10 Pod dùng PriorityClass `team-standard` trong namespace:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: standard-priority-pods
  namespace: catalog-dev
spec:
  hard:
    pods: "10"
  scopeSelector:
    matchExpressions:
      - scopeName: PriorityClass
        operator: In
        values:
          - team-standard
~~~

## 6. NetworkPolicy tạo ranh giới giao tiếp giữa workload

NetworkPolicy xác định traffic ingress và egress được phép đối với Pod được chọn. Chính sách chỉ có hiệu lực nếu CNI plugin trong cluster hỗ trợ và thực thi NetworkPolicy.

Mặc định, nếu chưa có policy cô lập Pod, traffic thường được cho phép theo network model của cluster. Khi một policy chọn Pod và đặt ingress hoặc egress isolation, chỉ các luồng được rule cho phép mới được chấp nhận theo hướng tương ứng. Nhiều policy cho phép có tính cộng dồn; một policy allow không tạo deny rule để ghi đè policy allow khác.

### 6.1. Default deny cho namespace

Ví dụ cô lập ingress và egress cho toàn bộ Pod trong namespace `catalog-dev`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: catalog-dev
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Sau khi áp dụng default deny, cần thêm rule cho DNS, ingress gateway, dependency và monitoring cần thiết. Nếu quên DNS egress, Pod có thể không phân giải được Service name.

### 6.2. Chỉ cho phép traffic từ namespace gateway

Ví dụ cho phép Pod có label `app: catalog-api` nhận traffic từ Pod thuộc namespace có label `platform.example/role: ingress`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-ingress-gateway
  namespace: catalog-dev
spec:
  podSelector:
    matchLabels:
      app: catalog-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              platform.example/role: ingress
      ports:
        - protocol: TCP
          port: 8080
~~~

Namespace label dùng trong selector phải do platform team quản lý và bảo vệ quyền thay đổi. Nếu tenant có thể tự gắn label được tin cậy lên namespace của họ, họ có thể làm selector khớp ngoài ý muốn.

### 6.3. Chỉ cho phép egress tới DNS và database

Một policy egress có thể giới hạn Pod chỉ gọi DNS và database đã xác định. Ví dụ sau minh họa DNS UDP/TCP port 53 và database qua Pod selector trong namespace `data`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-egress
  namespace: catalog-dev
spec:
  podSelector:
    matchLabels:
      app: catalog-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: catalog-db
      ports:
        - protocol: TCP
          port: 5432
~~~

Đây là ví dụ cần điều chỉnh theo CNI, DNS deployment và label thực tế. Pod selector cùng namespaceSelector trong một peer được kết hợp theo logic AND. Nếu chỉ dùng namespaceSelector và podSelector ở hai peer riêng biệt, kết quả sẽ là OR và có thể mở quyền rộng hơn dự kiến.

### 6.4. NetworkPolicy có giới hạn

- NetworkPolicy chuẩn chủ yếu kiểm soát L3/L4, không thay thế authorization ở HTTP/gRPC.
- NetworkPolicy không mã hóa traffic.
- NetworkPolicy không tự xác thực danh tính ứng dụng.
- Hỗ trợ policy egress theo FQDN không thuộc API NetworkPolicy chuẩn; một số CNI cung cấp extension riêng.
- Cách xử lý traffic tới node, hostNetwork và một số loại traffic đặc biệt phụ thuộc CNI.
- Không có tác dụng nếu CNI không thực thi NetworkPolicy.

Với service-to-service identity và mã hóa, cân nhắc mTLS/service mesh hoặc cơ chế tương đương, nhưng vẫn phải giữ network policy để giới hạn reachability.

## 7. Pod Security Admission và giới hạn quyền của container

Pod Security Admission (PSA) áp dụng Pod Security Standards theo namespace với các mức `privileged`, `baseline` và `restricted`. Có thể cấu hình các chế độ `enforce`, `audit` và `warn`.

Ví dụ namespace production áp dụng mức restricted:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: catalog-prod
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~

Trong môi trường production, nên ghim phiên bản policy tương thích với phiên bản cluster thay vì dùng `latest` nếu muốn hành vi ổn định qua lần nâng cấp. Namespace labels có thể ảnh hưởng trực tiếp tới việc Pod được admission hay không; chỉ platform administrator nên có quyền sửa các label bảo mật này.

Mức `restricted` yêu cầu nhiều kiểm soát như chạy non-root, giới hạn privilege escalation, seccomp phù hợp, drop Linux capabilities và cấu hình volume/host access an toàn. Ứng dụng cần được kiểm thử để tương thích trước khi bật enforce.

### 7.1. Ví dụ securityContext

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: example/catalog-api:1.0
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
~~~

SecurityContext giúp giảm quyền trong container, nhưng không thay thế RBAC hoặc NetworkPolicy. Container vẫn chạy trên kernel của node trong runtime thông thường; rủi ro kernel/container escape là một phần của shared-node threat model.

### 7.2. Những cấu hình cần kiểm soát

Admission policy nên hạn chế hoặc yêu cầu phê duyệt cho:

- `privileged: true`.
- `hostPID`, `hostIPC`, `hostNetwork`.
- `hostPath` và mount đường dẫn nhạy cảm của node.
- Thêm Linux capabilities nhạy cảm.
- Chạy UID 0 hoặc cho phép privilege escalation.
- Dùng image không rõ nguồn, không có digest hoặc registry ngoài allowlist.
- Gán ServiceAccount đặc quyền.
- Gắn RuntimeClass hoặc PriorityClass dành riêng cho platform.

PSA kiểm soát một tập cấu hình Pod theo chuẩn. Các quy tắc tổ chức cụ thể như registry allowlist, label bắt buộc, ServiceAccount được phép hoặc giới hạn hostPath có thể cần ValidatingAdmissionPolicy, admission webhook hoặc policy engine tương ứng.

## 8. Node isolation và runtime isolation

Namespace và NetworkPolicy không tạo kernel riêng. Nếu nhiều tenant chạy trên cùng node, họ vẫn chia sẻ kernel, kubelet, container runtime, CPU cache, memory subsystem và một số thành phần host.

### 8.1. Dedicated node pool

Với workload cần mức cô lập cao hơn, platform team có thể dành node pool riêng và dùng taint/toleration cùng node affinity để đặt workload đúng pool.

Ví dụ node được gắn taint:

~~~bash
kubectl taint nodes worker-secure-01 \
  workload.example.com/team=payments:NoSchedule
~~~

Pod thuộc workload được phép chạy trên node đó cần toleration tương ứng và node affinity/selector phù hợp. Tuy nhiên, taint/toleration chủ yếu điều khiển scheduling; chúng không phải ranh giới bảo mật độc lập.

Nếu tenant có thể tự thêm toleration, đặt `nodeName`, chọn node label hoặc tạo workload tùy ý, họ có thể vượt qua ý định phân vùng. Cần admission policy và RBAC để chỉ cho phép platform-controlled scheduling attributes.

### 8.2. Bảo vệ node labels

Node labels được dùng trong nodeSelector/affinity và topology. Với node isolation, các label đánh dấu node nhạy cảm phải được bảo vệ khỏi việc kubelet hoặc tenant tự sửa. Kubernetes có Node authorizer và NodeRestriction admission plugin để giới hạn một số thao tác của kubelet; nhãn thuộc miền `node-restriction.kubernetes.io/` có thể dùng trong mô hình bảo vệ khi các cơ chế liên quan được bật và cấu hình đúng.

Đừng xem một label tự đặt là bằng chứng bảo mật nếu tenant có quyền thay đổi nó hoặc có thể tạo Pod tùy ý nhắm tới node.

### 8.3. RuntimeClass và sandboxed runtime

RuntimeClass cho phép chọn runtime handler khác nhau cho Pod. Một số nền tảng hỗ trợ sandboxed runtime như gVisor hoặc Kata Containers để tăng mức cô lập giữa workload. Khả năng này phụ thuộc runtime, node configuration và hỗ trợ của cluster.

Sandbox runtime có thể giảm một số rủi ro chia sẻ kernel trực tiếp, nhưng không loại bỏ mọi rủi ro về network, storage, control plane, cấu hình sai hoặc quyền quản trị. Cần kiểm tra compatibility, overhead và threat model trước khi dùng.

## 9. Dữ liệu, Secret và storage giữa các team

Secret, ConfigMap và PVC thường có phạm vi namespace. Tuy nhiên, phạm vi namespace không tự đảm bảo chỉ đúng team mới có thể đọc nội dung.

Thực hành cần có:

- Tạo Secret riêng theo ứng dụng và môi trường.
- Không dùng chung ServiceAccount đặc quyền giữa các team.
- Tắt `automountServiceAccountToken` khi workload không cần Kubernetes API.
- Giới hạn `get/list/watch secrets` và quyền tạo/sửa Pod.
- Mount Secret vào đúng container cần dùng.
- Dùng external Secret manager hoặc workload identity khi phù hợp.
- Mã hóa dữ liệu at rest và quản lý key theo yêu cầu nền tảng.
- Dùng StorageClass và policy lưu trữ theo phân loại dữ liệu.
- Kiểm soát snapshot, backup và quyền restore.

PersistentVolume là tài nguyên cluster-scoped, còn PersistentVolumeClaim thuộc namespace. Access mode của volume không phải cơ chế authorization hoàn chỉnh. Cần kiểm tra CSI driver, backend storage ACL, encryption, snapshot permissions và cách volume được attach.

Nếu nhiều team dùng chung database hoặc bucket, cần quyền ở chính hệ thống dữ liệu: database role/schema, bucket policy, object prefix, encryption key và audit. Kubernetes namespace không giới hạn truy cập bên trong database hoặc object storage.

## 10. Cluster-scoped components là vùng ảnh hưởng chung

Một cluster dùng chung thường có thành phần có thể tác động tới nhiều namespace:

- CRD và operator/controller.
- ClusterRole và ClusterRoleBinding.
- Admission webhook và ValidatingAdmissionPolicy.
- CNI, CSI, DNS và ingress controller.
- StorageClass, Node, PriorityClass và RuntimeClass.
- Metrics adapter, autoscaler và policy controller.

Nếu một team được phép cài operator với ClusterRole rộng hoặc sửa admission webhook, họ có thể ảnh hưởng toàn cluster. Vì vậy, cài đặt extension và controller cấp cluster nên do platform team quản lý theo quy trình review.

Các operator dùng chung cần:

- ServiceAccount riêng với quyền tối thiểu.
- Namespace và node placement phù hợp.
- Version pinning và quy trình nâng cấp.
- Resource requests/limits và quota.
- Admission policy cho custom resources nếu cần.
- Monitoring, audit và kế hoạch rollback.

## 11. Một blueprint multi-team cơ bản

Với các team có mức tin cậy tương đương và dùng chung cluster, có thể áp dụng bộ cấu hình sau cho từng namespace:

1. Namespace riêng theo team và môi trường.
2. Label ownership do platform quản lý.
3. Role/RoleBinding theo group từ identity provider.
4. ServiceAccount riêng theo workload.
5. ResourceQuota và LimitRange.
6. Pod Security Admission ở mức phù hợp.
7. Default-deny NetworkPolicy rồi allow các luồng cần thiết.
8. Admission controls cho registry, host access, ServiceAccount và node placement.
9. Secret/storage policy theo phân loại dữ liệu.
10. Log, metrics, audit và chargeback/showback theo namespace.

Ví dụ cấu trúc tổ chức:

| Namespace | Owner | Môi trường | Trust level | Network |
| --- | --- | --- | --- | --- |
| `catalog-dev` | Team Catalog | Development | Nội bộ | Chỉ ingress từ gateway dev và dependency dev |
| `catalog-prod` | Team Catalog | Production | Nội bộ, dữ liệu production | Chỉ gateway prod và dependency được duyệt |
| `payments-dev` | Team Payments | Development | Nội bộ | Tách khỏi production data |
| `payments-prod` | Team Payments | Production | Cao hơn do dữ liệu giao dịch | Chỉ luồng payment và dependency thiết yếu |
| `platform-system` | Platform Team | Shared | Hệ thống | Chỉ workload platform và luồng quản trị |

Không nên dùng label hoặc tên namespace làm bằng chứng duy nhất cho trust. Các label ảnh hưởng admission, network selector và scheduling cần được bảo vệ bằng quyền API.

## 12. Shared cluster hay cluster riêng?

| Tiêu chí | Shared cluster với policy đầy đủ | Cluster riêng |
| --- | --- | --- |
| Chi phí control plane/node | Có thể dùng chung, hiệu quả hơn | Cao hơn do nhiều cluster |
| Governance | Cần policy và automation chặt | Mỗi cluster có cấu hình riêng, vẫn cần chuẩn hóa |
| Blast radius từ lỗi node | Có thể ảnh hưởng nhiều team cùng node/zone | Giới hạn theo cluster nếu node/network tách biệt |
| Control plane/CRD | Dùng chung | Tách theo cluster |
| Kernel/runtime | Có thể dùng chung node | Có thể tách node và runtime theo cluster |
| Nâng cấp | Một thay đổi có thể ảnh hưởng nhiều tenant | Lịch nâng cấp độc lập |
| Tuân thủ và data boundary | Phải chứng minh hiệu quả các lớp policy | Dễ tạo ranh giới mạnh hơn nếu hạ tầng cũng tách |
| Vận hành | Ít cluster hơn nhưng governance phức tạp | Nhiều cluster cần patch, backup, monitor và quản lý |

Quyết định nên dựa trên threat model, yêu cầu tuân thủ, mức độ tin cậy giữa tenant, blast radius có thể chấp nhận và năng lực vận hành. Không nên tách cluster chỉ theo số lượng team nếu các team có cùng trust model và platform chưa đủ năng lực vận hành nhiều cluster; cũng không nên ép tất cả tenant vào một cluster nếu họ có quyền hoặc rủi ro không tương thích.

## 13. Kiểm thử ranh giới bảo mật thực tế

Một policy chỉ có giá trị khi được kiểm thử từ góc nhìn của principal và workload tenant.

### 13.1. Kiểm tra RBAC

~~~bash
kubectl auth can-i list pods -n catalog-dev \
  --as=alice@example.internal

kubectl auth can-i get secrets -n payments-prod \
  --as=alice@example.internal

kubectl auth can-i create pods -n payments-prod \
  --as=alice@example.internal

kubectl auth can-i create clusterroles \
  --as=alice@example.internal
~~~

Kiểm tra cả quyền trực tiếp và quyền kế thừa qua group, RoleBinding, ClusterRoleBinding. Đánh giá riêng quyền tạo workload vì quyền đó có thể cho phép sử dụng Secret trong namespace.

### 13.2. Kiểm tra network

Tạo Pod thử nghiệm trong namespace A và B rồi xác minh:

- Pod A có gọi được service B khi chưa có allow policy không?
- Sau default deny, DNS có còn hoạt động không?
- Chỉ luồng ingress/egress đã cho phép có thể kết nối không?
- NetworkPolicy có thực sự được CNI enforce không?
- Traffic IPv4/IPv6, hostNetwork và node-level có hành vi đúng theo thiết kế không?

Không chỉ kiểm tra YAML tồn tại. Dùng kết nối thực tế và flow logs của CNI nếu có.

### 13.3. Kiểm tra admission và workload isolation

Thử tạo Pod lab với:

- `privileged: true`.
- `hostNetwork: true`.
- `hostPath`.
- UID 0 hoặc privilege escalation.
- ServiceAccount không được phép.
- Image từ registry ngoài allowlist.
- Toleration nhắm vào node pool dành riêng.

Xác nhận API server từ chối hoặc audit/warn theo policy đã chọn. Nếu policy ở chế độ warn/audit, cần biết rằng Pod vẫn có thể được tạo; chỉ `enforce` mới chặn admission theo rule đó.

### 13.4. Kiểm tra Secret exposure

Trong namespace lab, dùng principal có quyền triển khai workload nhưng không có quyền `get secrets`. Kiểm tra admission controls có ngăn workload tham chiếu Secret không được phép hay không. Bài thử phải dùng Secret giả, không dùng credential thật.

## 14. Chẩn đoán sự cố multi-team

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Team đọc được Pod của namespace khác | RoleBinding/ClusterRoleBinding quá rộng hoặc group membership sai | `kubectl auth can-i`, rà soát subjects và roleRef |
| Pod gọi được service của team khác | Thiếu default-deny hoặc CNI không enforce NetworkPolicy | Kiểm tra policy, CNI, flow logs và kết nối thực tế |
| Pod không phân giải DNS sau default deny | Chưa allow DNS egress hoặc selector sai | Kiểm tra DNS namespace/labels, UDP/TCP 53 và resolver thực tế |
| Developer không đọc Secret qua API nhưng Pod vẫn lấy được | Có quyền tạo workload và mount Secret cùng namespace | Rà soát quyền workload, admission policy và Secret placement |
| Pod privileged được tạo trong namespace | PSA không enforce hoặc policy labels bị thay đổi | Kiểm tra namespace labels, admission configuration và audit |
| Pod tenant chạy trên node dành riêng | Toleration/node selector được phép quá rộng hoặc node label không được bảo vệ | Kiểm tra taint, affinity, NodeRestriction và admission |
| Một team làm cạn CPU/memory cluster | Quota/requests/limits thiếu hoặc quota quá rộng | Kiểm tra ResourceQuota, LimitRange, requests và node allocatable |
| Operator của một team tác động nhiều namespace | CRD/controller có quyền cluster-wide | Rà soát ClusterRole, ServiceAccount và phạm vi reconcile |
| Dữ liệu object storage bị truy cập chéo | Bucket policy/IAM dùng chung quá rộng | Kiểm tra quyền tại storage/cloud IAM, không chỉ Kubernetes RBAC |

Khi điều tra, phân biệt lỗi authorization (`403`), authentication (`401`), network timeout, DNS failure và admission rejection. Mỗi loại cần bằng chứng từ API audit, CNI, admission controller hoặc log của dependency tương ứng.

## 15. Quy trình thiết kế policy đa nhóm

1. **Phân loại tenant:** team nội bộ, workload khách hàng, môi trường dev/test/prod và mức tin cậy.
2. **Vẽ trust boundary:** xác định dữ liệu, node, network, control plane và dependency nào được chia sẻ.
3. **Chọn đơn vị tổ chức:** namespace theo team, môi trường hoặc ứng dụng; cluster riêng khi cần boundary mạnh hơn.
4. **Thiết kế identity:** map user/group từ IdP; ServiceAccount riêng cho từng workload.
5. **Thiết kế RBAC:** Role/RoleBinding tối thiểu; giới hạn quyền tạo workload, exec, Secret và cluster-scoped resources.
6. **Thiết kế network:** default deny, allow theo luồng, bảo vệ DNS và xác minh CNI enforcement.
7. **Thiết kế workload security:** PSA, securityContext, image policy và admission controls.
8. **Thiết kế node/runtime:** node pool riêng, taint/affinity được bảo vệ hoặc sandbox runtime khi threat model yêu cầu.
9. **Thiết kế resource governance:** ResourceQuota, LimitRange, PriorityClass và capacity headroom.
10. **Thiết kế dữ liệu:** Secret manager, storage ACL, encryption, backup và audit theo trust domain.
11. **Kiểm thử boundary:** xác minh cả truy cập được phép lẫn truy cập phải bị chặn.
12. **Theo dõi drift:** audit thay đổi RBAC, namespace labels, NetworkPolicy, admission policy và cluster-scoped resources.
13. **Diễn tập compromise:** giả định một ServiceAccount hoặc workload của một team bị xâm nhập và đo phạm vi ảnh hưởng.

## 16. Những lỗi thiết kế thường gặp

- **Coi namespace là ranh giới bảo mật hoàn chỉnh.** Namespace chủ yếu phân chia tài nguyên và phạm vi tên; các lớp hạ tầng vẫn dùng chung.
- **Chỉ dùng RBAC mà bỏ qua network.** Một Pod không gọi được Kubernetes API vẫn có thể gọi service khác qua network nếu không có policy.
- **Bỏ quyền `get secrets` nhưng cho tạo Pod tùy ý.** Tenant có thể mount Secret cùng namespace qua Pod spec nếu không có admission guardrail.
- **Cho developer quyền cluster-admin để triển khai nhanh.** Một tài khoản bị xâm nhập có thể ảnh hưởng toàn cluster.
- **Dùng chung ServiceAccount giữa nhiều team.** Khó truy vết và một workload bị xâm nhập có thể thừa hưởng quyền của workload khác.
- **Không bật default-deny NetworkPolicy.** Tách namespace nhưng traffic vẫn mở theo cấu hình network.
- **Tin rằng NetworkPolicy tự hoạt động trên mọi CNI.** CNI không hỗ trợ/enforce thì policy không tạo hiệu quả mong muốn.
- **Không bảo vệ namespace labels.** Tenant có thể thay đổi selector dùng trong PSA hoặc NetworkPolicy nếu được cấp quyền.
- **Dùng taint như security boundary duy nhất.** Toleration hoặc node placement có thể được khai báo bởi tenant nếu không có admission control.
- **Dùng quota như cách ly CPU vật lý.** Quota giới hạn tổng requests/objects, không tạo node riêng.
- **Cho tenant cài CRD/operator có quyền cluster-wide.** Một controller có thể tác động tới tài nguyên ngoài namespace.
- **Không kiểm tra storage/cloud IAM.** Kubernetes RBAC không giới hạn quyền bên trong bucket, database hoặc cloud account.
- **Chỉ kiểm tra policy bằng YAML.** Policy có thể không được enforce bởi CNI/admission hoặc selector không khớp.
- **Dùng chung cluster cho workload không tin cậy mà không đánh giá kernel/runtime boundary.** Container thông thường chia sẻ kernel node.

## 17. Bài thực hành

### Bài 1: Tạo hai namespace cho hai team

Tạo `catalog-dev` và `payments-dev`. Gắn label ownership, tạo Role/RoleBinding riêng và kiểm tra team catalog không thể đọc hoặc sửa tài nguyên của payments.

Trả lời: Những tài nguyên nào namespaced? Những tài nguyên nào vẫn cluster-scoped?

### Bài 2: Phát hiện Secret exposure qua quyền tạo Pod

Trong namespace lab, tạo Secret giả. Cấp cho một principal quyền tạo Deployment nhưng không có quyền `get secrets`. Thử mount Secret trong Pod và đọc giá trị giả. Sau đó thêm admission policy hạn chế Secret reference và kiểm tra lại.

Trả lời: Vì sao bỏ quyền `get secrets` chưa đủ nếu principal vẫn có quyền tạo workload?

### Bài 3: Cô lập network giữa namespace

Áp default-deny cho hai namespace, sau đó chỉ cho phép catalog gọi API cần thiết. Kiểm tra DNS, ingress gateway và kết nối giữa hai namespace. Xác minh CNI thực thi policy.

### Bài 4: Áp dụng Pod Security Admission

Áp dụng `warn` và `audit` ở mức restricted cho namespace lab. Thử Pod privileged/hostPath, sửa workload để tuân thủ, rồi chuyển `enforce` sau khi xác nhận ứng dụng tương thích.

### Bài 5: Kiểm tra node isolation

Trong cluster thử nghiệm, tạo node pool riêng, taint node và cấu hình Pod affinity/toleration. Dùng admission policy để giới hạn tenant được khai báo toleration. Kiểm tra tenant không thể tự chọn node pool đặc quyền.

### Bài 6: Quyết định shared cluster hay cluster riêng

Lập threat model cho hai nhóm: một team phát triển nội bộ và một tenant chạy code do khách hàng cung cấp. So sánh namespace riêng, node pool riêng, sandbox runtime và cluster/account riêng theo blast radius, chi phí và năng lực vận hành.

## 18. Checklist đánh giá ranh giới multi-team

- [ ] Đã xác định trust level và loại workload của từng tenant chưa?
- [ ] Namespace được dùng cho ownership và policy scope rõ ràng chưa?
- [ ] Đã đánh giá những thành phần cluster-scoped và shared control plane chưa?
- [ ] RBAC có dùng group từ IdP và Role/RoleBinding tối thiểu không?
- [ ] Quyền tạo/sửa workload, exec, Secret và ServiceAccount đã được đánh giá như quyền nhạy cảm chưa?
- [ ] Workload có ServiceAccount riêng và tắt automount token khi không cần không?
- [ ] Có default-deny NetworkPolicy và allow rule theo luồng không?
- [ ] CNI thực sự enforce NetworkPolicy chưa?
- [ ] DNS egress và luồng ingress cần thiết có được cho phép có chủ đích không?
- [ ] Pod Security Admission có enforce mức phù hợp không?
- [ ] Admission policy có giới hạn privileged, host access, image, ServiceAccount và node placement không?
- [ ] Namespace labels dùng cho selector/policy có được bảo vệ không?
- [ ] ResourceQuota, LimitRange và PriorityClass có ngăn một team chiếm hết tài nguyên không?
- [ ] Node pool/RuntimeClass có đủ mức cô lập cho workload nhạy cảm không?
- [ ] Secret, PVC, database và cloud IAM có boundary riêng không?
- [ ] Operator, CRD, webhook và cluster-scoped permissions do platform team kiểm soát không?
- [ ] Có kiểm thử truy cập được phép và truy cập phải bị từ chối từ góc nhìn tenant không?
- [ ] Có runbook khi ServiceAccount hoặc workload của một team bị xâm nhập không?

Người học nắm vững chủ đề khi có thể giải thích vì sao namespace là ranh giới tổ chức hữu ích nhưng không phải security boundary hoàn chỉnh, đánh giá được blast radius của một shared cluster và thiết kế các lớp RBAC, NetworkPolicy, admission, node/runtime cùng storage phù hợp. Mục tiêu là để mỗi team tự triển khai trong phạm vi được giao mà không có quyền hoặc đường mạng mặc định để tác động tới team khác.
