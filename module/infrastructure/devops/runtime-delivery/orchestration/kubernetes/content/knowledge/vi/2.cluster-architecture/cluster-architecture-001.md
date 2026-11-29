# Vai trò kube-apiserver trong truy cập và thay đổi trạng thái cụm

Trong kiến trúc cụm Kubernetes, **kube-apiserver** là điểm tiếp nhận yêu cầu tới Kubernetes API và là cửa ngõ của **control plane**. Khi người vận hành triển khai một Deployment, khi scheduler gán Pod vào node, hoặc khi kubelet báo tình trạng Pod, các thành phần đó đều làm việc thông qua API server. Hiểu đúng vai trò này giúp phân biệt việc **ghi nhận trạng thái mong muốn** với việc **workload thực sự đã chạy**, đồng thời giúp chẩn đoán lỗi truy cập, phân quyền và cập nhật tài nguyên.

Bài học thuộc chương **Kiến trúc cụm** của lộ trình điều phối Kubernetes, nối kiến thức về Pod, Deployment và Service với networking, lưu trữ, scheduling, RBAC, autoscaling và vận hành cluster theo cơ chế đối soát trạng thái.

## 1. Sau bài học, bạn có thể làm gì?

- Giải thích kube-apiserver nằm ở đâu và giao tiếp với những thành phần nào trong control plane và trên worker node.
- Mô tả một yêu cầu đọc/ghi API đi qua xác thực, phân quyền, admission, kiểm tra hợp lệ và lưu trữ như thế nào.
- Phân biệt các trường **spec**, **status**, **metadata.generation**, **metadata.resourceVersion** và ý nghĩa của chúng khi theo dõi trạng thái.
- Theo dấu một lệnh cập nhật Deployment từ khi API server chấp nhận đến lúc controller, scheduler và kubelet tạo ra trạng thái thực tế.
- Dùng kubectl để kiểm tra quyền, xem kết quả cập nhật, xác định lỗi API phổ biến và thao tác an toàn.

## 2. kube-apiserver ở đâu trong kiến trúc cluster?

Một cluster thường gồm **control plane** và các **worker node**. Trong control plane, kube-apiserver công bố Kubernetes API qua HTTPS; **etcd** là kho dữ liệu khóa–giá trị lưu trạng thái Kubernetes; **kube-controller-manager** chạy các vòng điều khiển; **kube-scheduler** chọn node cho Pod chưa được gán. Trên worker node, **kubelet** quản lý vòng đời Pod thông qua container runtime.

~~~mermaid
flowchart LR
    U["kubectl / CI-CD / ứng dụng"] <-->|"HTTPS Kubernetes API"| API["kube-apiserver"]
    CM["kube-controller-manager"] <-->|"watch và cập nhật"| API
    S["kube-scheduler"] <-->|"watch và binding"| API
    K["kubelet trên worker node"] <-->|"nhận Pod và báo status"| API
    API <-->|"đọc / ghi trạng thái"| E[("etcd")]
    K --> CR["Container runtime"]
    CR --> P["Các container / Pod"]
~~~

| Thành phần | Trách nhiệm chính | Quan hệ với kube-apiserver |
| --- | --- | --- |
| kubectl, pipeline CI/CD, operator | Gửi yêu cầu xem, tạo, sửa, xóa tài nguyên | Là API client; dùng kubeconfig, token hoặc thông tin xác thực phù hợp |
| kube-apiserver | Cung cấp API, kiểm soát yêu cầu và điều phối việc truy cập trạng thái | Tiếp nhận yêu cầu, thực thi các bước bảo vệ/hợp lệ và làm việc với hệ thống lưu trữ |
| etcd | Lưu dữ liệu trạng thái cluster | Thông thường các thành phần Kubernetes truy cập dữ liệu này qua API server, không tự sửa etcd |
| Controller manager / custom controller | Quan sát tài nguyên rồi đối soát trạng thái mong muốn | Watch các thay đổi; tạo hoặc cập nhật đối tượng qua API |
| Scheduler | Tìm node phù hợp cho Pod chưa được gán | Đọc Pod và Node qua API; ghi quyết định gán Pod qua API |
| Kubelet | Đảm bảo container của các Pod được giao hoạt động trên node | Theo dõi Pod được gán; báo Pod/Node status về API |

**Giới hạn trách nhiệm quan trọng:** kube-apiserver không trực tiếp chạy container, chọn node, dựng volume hay thực thi ReplicaSet. Nó cũng không phải thành phần cân bằng lưu lượng ứng dụng đi qua Kubernetes Service. Một số thao tác quản trị như logs hoặc exec đi qua Kubernetes API, nhưng luồng dữ liệu giữa người dùng ứng dụng và Pod thuộc phần networking/data plane của cluster.

Trong triển khai có tính sẵn sàng cao, nhiều bản sao kube-apiserver có thể chạy sau load balancer. Người dùng vẫn truy cập một API endpoint logic; tính nhất quán của quá trình điều khiển dựa trên tài nguyên lưu trong etcd và các vòng đối soát, không dựa trên việc một tiến trình API server tự ghi nhớ trạng thái ở RAM.

## 3. Kubernetes API quản lý những đối tượng nào?

Kubernetes biểu diễn tài nguyên thành **API object**. Một đối tượng thường có các thành phần:

- **apiVersion** và **kind**: phiên bản API và loại tài nguyên, ví dụ Deployment thuộc nhóm API apps/v1.
- **metadata**: tên, namespace, labels, annotations và thông tin quản lý phiên bản.
- **spec**: trạng thái **mong muốn** do người dùng hoặc một controller khai báo.
- **status**: trạng thái **quan sát được** do các controller hoặc thành phần liên quan cập nhật, tùy loại tài nguyên.

Với tài nguyên có namespace, các đường dẫn API minh họa là:

~~~text
GET   /api/v1/namespaces/demo/pods
GET   /apis/apps/v1/namespaces/demo/deployments/web
PATCH /apis/apps/v1/namespaces/demo/deployments/web
GET   /apis/apps/v1/namespaces/demo/deployments/web/status
~~~

**Core API** như Pod, Service và ConfigMap sử dụng đường dẫn /api/v1. Các nhóm API khác như apps/v1 sử dụng /apis/{group}/{version}. Không phải tài nguyên nào cũng có namespace: Node và Namespace là ví dụ có phạm vi cluster.

Kubernetes còn có **subresource**: chẳng hạn subresource status cho phép thành phần có quyền thích hợp cập nhật tình trạng mà không phải thay đổi spec; subresource scale cung cấp giao diện cập nhật số bản sao cho những workload hỗ trợ nó. Việc phân quyền tới resource và subresource có thể khác nhau.

### Các trường hỗ trợ hiểu thay đổi

| Trường | Ý nghĩa trong thực hành |
| --- | --- |
| spec | Ý định được khai báo, ví dụ một Deployment cần 3 replicas |
| status | Thông tin quan sát được, ví dụ số replicas đã sẵn sàng |
| metadata.generation | Thường tăng khi phần trạng thái mong muốn của đối tượng thay đổi |
| status.observedGeneration | Nếu controller công bố trường này, cho biết thế hệ spec mà controller đã xử lý |
| metadata.resourceVersion | Mã phiên bản tài nguyên dùng cho watch và điều kiện đồng thời; xem là giá trị **opaque**, không tự cộng hoặc so sánh số học |
| metadata.managedFields | Thông tin các field manager quản lý trường nào, đặc biệt hữu ích khi dùng server-side apply |

Không nên giả định cứ thấy **spec.replicas = 3** thì đã có ba Pod sẵn sàng. API server có thể đã lưu bản spec mới, còn controller, scheduler và kubelet vẫn cần thời gian thực hiện.

## 4. Một yêu cầu đi qua kube-apiserver như thế nào?

Xét người vận hành gửi lệnh tạo hoặc sửa Deployment. Về mặt khái niệm, một yêu cầu ghi trải qua các lớp sau:

1. **Kết nối và định tuyến:** client kết nối HTTPS tới địa chỉ API server, chỉ rõ HTTP method, endpoint và nội dung yêu cầu.
2. **Authentication (xác thực):** API server xác định danh tính yêu cầu, ví dụ người dùng trong kubeconfig, chứng chỉ client, token ServiceAccount hoặc cơ chế xác thực được cấu hình.
3. **Authorization (phân quyền):** API server kiểm tra danh tính đó có quyền thực hiện động từ tương ứng trên resource/subresource trong namespace hay không. **RBAC** là cơ chế thường gặp.
4. **Admission và kiểm tra hợp lệ:** đối với thao tác phù hợp, các cơ chế admission có thể thay đổi (mutating) hoặc từ chối (validating) đối tượng theo chính sách cluster. API server cũng thực hiện defaulting và kiểm tra schema, kiểu dữ liệu, điều kiện hợp lệ của tài nguyên. Các bước chi tiết có thể khác tùy loại yêu cầu.
5. **Lưu trạng thái:** khi được chấp nhận, thay đổi được ghi vào hệ thống lưu trữ của Kubernetes, thông thường là etcd.
6. **Thông báo tới thành phần quan sát:** các client sử dụng LIST/WATCH có thể nhận thay đổi để xử lý tiếp; API server trả phản hồi cho client theo kết quả của yêu cầu.

~~~mermaid
flowchart TD
    R["Yêu cầu gửi tới Kubernetes API"] --> A{"Authentication hợp lệ?"}
    A -->|Không| E401["401 Unauthorized"]
    A -->|Có| Z{"Authorization cho phép?"}
    Z -->|Không| E403["403 Forbidden"]
    Z -->|Có| V["Admission, defaulting và validation phù hợp"]
    V -->|Không hợp lệ / bị từ chối| E4["Phản hồi lỗi 4xx"]
    V -->|Hợp lệ| DB["Ghi trạng thái vào etcd"]
    DB --> OK["Trả kết quả; client watch quan sát thay đổi"]
~~~

Đối với các lệnh chỉ đọc như **GET**, API server vẫn kiểm tra xác thực và phân quyền, nhưng các admission controller thông thường không chạy như một chuỗi kiểm tra ghi đối tượng. Các thao tác đặc biệt như CONNECT có quy tắc riêng. Trình tự trên là mô hình để hiểu trách nhiệm, không phải bảng kiểm cố định cho mọi endpoint và mọi plugin.

### Authentication khác Authorization

Một token ServiceAccount hợp lệ có thể giúp yêu cầu vượt qua authentication, nhưng vẫn nhận **403 Forbidden** nếu ServiceAccount không có Role hoặc ClusterRole phù hợp. Ngược lại, lỗi **401 Unauthorized** thường liên quan đến thông tin xác thực thiếu, sai hoặc không được chấp nhận. Cả hai đều xảy ra trước khi yêu cầu được phép thay đổi trạng thái cluster.

### Admission bảo vệ cluster theo chính sách

Ví dụ, một cluster có thể dùng **ResourceQuota** để giới hạn tài nguyên theo namespace, **Pod Security Admission** để thực thi mức bảo mật Pod, hoặc **ValidatingAdmissionPolicy / admission webhook** để kiểm tra quy tắc tổ chức. Các chính sách này có thể từ chối một Deployment/Pod dù người dùng đã có quyền RBAC. Một số webhook còn có khả năng bổ sung hoặc biến đổi thông tin đối tượng trước khi được lưu.

**Kết quả API thành công không có nghĩa ứng dụng đã chạy thành công.** Nó trước tiên xác nhận thao tác API đã được xử lý theo semantics của endpoint. Các controller tiếp tục làm việc bất đồng bộ để đưa cluster tới trạng thái mong muốn.

## 5. Từ lệnh apply đến Pod chạy: ai thực sự thay đổi trạng thái?

Giả sử trong namespace **demo** có Deployment tên **web** với hai bản sao. Tập tin **web.yaml**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27.5
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 128Mi
~~~

Hình dung người vận hành gửi yêu cầu tạo Deployment bằng **kubectl apply**. Quy trình sau tiếp tục diễn ra:

~~~mermaid
sequenceDiagram
    participant U as kubectl
    participant API as kube-apiserver
    participant E as etcd
    participant C as Deployment / ReplicaSet controllers
    participant S as Scheduler
    participant K as Kubelet
    U->>API: Tạo/cập nhật Deployment (replicas=2)
    Note over API: Xác thực, phân quyền, admission, validation
    API->>E: Lưu Deployment
    E-->>API: Đã ghi
    API-->>U: Phản hồi thành công của thao tác API
    API-->>C: Watch báo thay đổi
    C->>API: Tạo/cập nhật ReplicaSet và Pod
    API-->>S: Watch thấy Pod chưa được gán node
    S->>API: Gửi quyết định gán Pod vào node
    API-->>K: Pod được gán xuất hiện qua API
    K->>K: Chạy container bằng runtime
    K->>API: Cập nhật tình trạng Pod
    C->>API: Cập nhật tình trạng Deployment
~~~

Diễn giải theo từng lớp:

1. **kube-apiserver** chấp nhận, kiểm tra và lưu Deployment có **spec.replicas = 2**.
2. **Deployment controller** quan sát Deployment và điều chỉnh ReplicaSet tương ứng.
3. **ReplicaSet controller** đối soát số Pod theo template và số lượng mong muốn.
4. **Scheduler** chọn node cho Pod chưa được gán, nếu có node thỏa ràng buộc.
5. **Kubelet** tại node được chọn kéo image, phối hợp runtime/volume/network plugin và quản lý container.
6. **Các controller và kubelet** báo trạng thái trở lại qua Kubernetes API; người vận hành đọc status và events để biết tiến độ.

Đây là cốt lõi của nguyên tắc **desired state + reconciliation loop**. Nếu một Pod chết hoặc bị xóa, ReplicaSet controller có thể tạo Pod thay thế để duy trì số lượng đã khai báo. Nếu cluster thiếu CPU, node có taint không phù hợp hoặc image không kéo được, yêu cầu API vẫn có thể thành công trong khi Pod ở trạng thái Pending hoặc ImagePullBackOff. Lúc này cần kiểm tra trạng thái và sự kiện, thay vì lặp lại lệnh apply một cách mù quáng.

### Lệnh scale ghi điều gì?

~~~bash
kubectl -n demo scale deployment/web --replicas=3
~~~

Lệnh trên cập nhật số replica mong muốn của Deployment qua Kubernetes API. Nó **không** tự tạo container trên node. Các controller tiếp nhận thay đổi rồi thực hiện những bước thích hợp. Nếu HPA, GitOps hay một controller khác cũng quản lý replicas, giá trị có thể tiếp tục được điều chỉnh theo cơ chế quản lý của hệ thống; cần xác định bên sở hữu cấu hình trước khi scale trong môi trường thật.

## 6. Đọc, ghi, watch và xử lý cập nhật đồng thời

Các thao tác API phổ biến tương ứng với những nhu cầu khác nhau:

| Thao tác | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| GET / LIST | Đọc một hoặc nhiều tài nguyên | Xem Deployment, Pod, Service |
| POST | Tạo tài nguyên mới | Tạo Deployment |
| PUT | Thay thế nội dung theo semantics của endpoint | Cập nhật toàn bộ representation phù hợp |
| PATCH | Sửa một phần đối tượng | Scale, thay đổi image, apply |
| DELETE | Yêu cầu xóa đối tượng | Xóa Deployment |
| WATCH | Nhận các sự kiện thay đổi theo luồng | Controller theo dõi Pod và Deployment |

Các vòng điều khiển thường kết hợp **LIST** để có ảnh chụp trạng thái hiện có và **WATCH** để theo dõi thay đổi tiếp theo. Khi luồng watch gián đoạn hoặc resourceVersion quá cũ, client cần xử lý kết nối lại và có thể phải LIST lại theo giao thức API. Watch không phải cơ chế đảm bảo rằng một sự kiện chỉ phát đúng một lần; controller phải đối soát dựa trên trạng thái.

Hai client có thể cố sửa cùng một đối tượng. Kubernetes hỗ trợ **optimistic concurrency** dựa trên **resourceVersion**. Nếu điều kiện phiên bản không còn phù hợp, API có thể trả **409 Conflict**. Client cần đọc lại bản hiện hành, xử lý sự khác biệt rồi thử lại an toàn; không nên ghi đè bừa.

**Server-side apply (SSA)** cho phép API server quản lý quyền sở hữu các trường thông qua **field manager**. Chẳng hạn:

~~~bash
kubectl apply --server-side --field-manager=lesson-demo -f web.yaml
~~~

Nếu manager khác đang sở hữu một trường và có xung đột thay đổi, SSA có thể báo conflict. Cần xem chủ sở hữu trường và thiết kế luồng GitOps/Helm/HPA/operator thống nhất, thay vì mặc định dùng tùy chọn ép ghi. **kubectl apply** mặc định và **kubectl apply --server-side** không có cùng cơ chế ghi nhận field ownership.

## 7. API server là điểm kiểm soát truy cập và bảo mật

Tất cả các client cần dùng **đúng cluster context** và thông tin xác thực phù hợp. kubeconfig thường chứa endpoint, CA/cơ chế xác minh TLS và thông tin giúp client xác thực. Đối với workload chạy trong cluster, ServiceAccount là một danh tính phổ biến; quyền của ServiceAccount vẫn phải được cấp tường minh theo nhu cầu.

Kiểm tra context và quyền hiện tại:

~~~bash
kubectl config current-context
kubectl auth can-i get deployments -n demo
kubectl auth can-i create deployments -n demo
kubectl auth can-i update deployments -n demo
~~~

Trong RBAC, một **Role** có phạm vi namespace có thể cấp quyền chỉ đọc Deployment. Ví dụ sau gắn quyền cho ServiceAccount **viewer** trong namespace demo (ServiceAccount và namespace cần tồn tại):

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-reader
  namespace: demo
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: deployment-reader-binding
  namespace: demo
subjects:
  - kind: ServiceAccount
    name: viewer
    namespace: demo
roleRef:
  kind: Role
  name: deployment-reader
  apiGroup: rbac.authorization.k8s.io
~~~

Role này không cấp quyền tạo, cập nhật hay xóa Deployment. Nó cũng không tự động cho phép đọc Secret hoặc mọi resource trong namespace. Nếu quyền liên quan đến **deployments/status**, **deployments/scale** hay resource khác, cần xét đúng subresource/resource và verb. **ClusterRole** và **ClusterRoleBinding** dành cho những trường hợp phạm vi quyền khác; không nên cấp cluster-admin chỉ để khắc phục một lỗi 403 đơn lẻ.

Các nguyên tắc vận hành gắn với API server:

- Bật xác minh TLS và quản lý kubeconfig, chứng chỉ, token như thông tin nhạy cảm; tránh lưu token có quyền cao trong repository.
- Áp dụng **least privilege** cho người dùng, pipeline và ServiceAccount; tách quyền quan sát khỏi quyền thay đổi.
- Sử dụng admission policy phù hợp để chặn cấu hình vi phạm yêu cầu an toàn.
- Cấu hình và khai thác **audit logs** khi cần biết ai đã làm gì với tài nguyên; log truy cập API, Kubernetes Events và log ứng dụng phục vụ các mục đích khác nhau.
- Bảo vệ và sao lưu etcd theo quy trình vận hành cluster; không sửa trực tiếp dữ liệu etcd để “đi đường tắt” qua các kiểm tra của API server.

## 8. Thực hành: xác minh một thay đổi đã được ghi và được thực thi

**Điều kiện:** Có cluster thử nghiệm, kubectl đã trỏ đúng context, và tài khoản có quyền tạo namespace/Deployment hoặc được cấp namespace sẵn. Ví dụ sử dụng file **web.yaml** ở mục 5. Không thực hiện trên namespace dùng chung nếu chưa xác nhận phạm vi thao tác.

### Bước 1 — Chọn cluster và chuẩn bị namespace

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace demo
~~~

Nếu namespace demo đã tồn tại, có thể bỏ qua lệnh tạo. Kiểm tra context trước khi chạy lệnh ghi hoặc xóa để tránh tác động nhầm cluster.

### Bước 2 — Để API server kiểm tra manifest trước khi ghi

~~~bash
kubectl apply --server-side --dry-run=server -f web.yaml
kubectl diff --server-side -f web.yaml
~~~

**--dry-run=server** yêu cầu API server xử lý phép thử nhưng không lưu thay đổi; một admission webhook không tương thích dry-run có thể khiến phép thử bị từ chối. **kubectl diff** hiển thị sự khác biệt dự kiến; mã thoát 1 có thể chỉ có nghĩa là có khác biệt, không nhất thiết là lỗi triển khai. Cả hai công cụ đều hữu ích để tránh thao tác sai ý định.

### Bước 3 — Ghi trạng thái mong muốn

~~~bash
kubectl apply --server-side --field-manager=lesson-demo -f web.yaml
kubectl -n demo get deployment web -o wide
kubectl -n demo get deployment web -o yaml
~~~

Trong kết quả YAML, đối chiếu **spec.replicas** với **status.replicas**, **status.availableReplicas**, **metadata.generation** và **status.observedGeneration** (khi có). Sự khác nhau là dấu hiệu các controller chưa hoàn tất việc đối soát hoặc workload đang gặp vấn đề.

### Bước 4 — Quan sát vòng đối soát

~~~bash
kubectl -n demo get replicasets,pods -l app=web
kubectl -n demo rollout status deployment/web --timeout=120s
kubectl -n demo describe deployment web
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
~~~

Dùng **rollout status** để theo dõi tiến độ Deployment thay vì coi phản hồi “applied” là đã sẵn sàng. Nếu Pod vẫn Pending, xem phần **Events** trong **kubectl describe pod** để xác định vấn đề scheduling, quota hoặc volume. Nếu Pod báo lỗi kéo image, kiểm tra image, quyền registry và kết nối mạng của node.

### Bước 5 — Thay đổi số replica và quan sát kết quả

~~~bash
kubectl -n demo scale deployment/web --replicas=3
kubectl -n demo get deployment web
kubectl -n demo get pods -l app=web -o wide
~~~

Bạn vừa gửi một yêu cầu API làm thay đổi desired state; việc xuất hiện Pod thứ ba đến từ các controller, scheduler và kubelet. Nếu muốn trả lại số lượng ban đầu theo manifest, áp dụng lại manifest với manager/chiến lược quản lý trường nhất quán, và kiểm tra xung đột sở hữu trường nếu có.

### Bước 6 — Dọn tài nguyên thử nghiệm khi đã xác nhận đúng phạm vi

~~~bash
kubectl -n demo delete deployment web
~~~

Chỉ xóa namespace demo nếu namespace này do bạn tạo riêng cho bài lab và không chứa tài nguyên của người khác. Việc xóa namespace sẽ xóa các tài nguyên có namespace thuộc phạm vi đó.

## 9. Phân tích lỗi từ góc nhìn kube-apiserver

| Dấu hiệu | Lớp cần kiểm tra trước | Hướng xác minh |
| --- | --- | --- |
| Không kết nối được API endpoint, lỗi TLS hoặc timeout | Kết nối tới API server, DNS/load balancer, chứng chỉ, control plane | Kiểm tra kubeconfig/context, mạng tới endpoint và tình trạng API server |
| 401 Unauthorized | Authentication | Kiểm tra thời hạn token, cấu hình certificate và cơ chế login |
| 403 Forbidden | Authorization/RBAC hoặc chính sách có liên quan | Dùng kubectl auth can-i; xem resource, subresource, verb, namespace và thông báo lỗi |
| 404 Not Found | Đường dẫn API, resource, tên hoặc namespace | Kiểm tra apiVersion/kind, namespace và resource hiện có; đọc thông điệp lỗi |
| 409 Conflict | Cập nhật đồng thời, resourceVersion hoặc field ownership | Đọc lại đối tượng và managedFields; phân giải conflict trước khi cập nhật |
| 422 Unprocessable Entity | Nội dung đối tượng không hợp lệ | Đọc lỗi validation, schema, selector và các ràng buộc của API |
| 429 Too Many Requests | Hạn chế lưu lượng/ưu tiên công bằng phía API | Giảm truy vấn dồn dập, retry có backoff, xem sức tải control plane |
| API ghi thành công nhưng Pod không Ready | Reconciliation, scheduler, kubelet, runtime hoặc phụ thuộc workload | Xem status, conditions, events, describe Pod, logs và tình trạng Node |

Các mã HTTP là gợi ý điểm bắt đầu; nguyên nhân chính xác phải được xác định từ thông điệp lỗi và bối cảnh cluster. Ví dụ, thông báo **Forbidden** của admission policy có thể khác với từ chối RBAC và không nên tự động kết luận mọi 403 đều xuất phát từ một RoleBinding thiếu.

Nếu quản trị control plane, có thể kiểm tra các endpoint sức khỏe được cấp quyền, ví dụ:

~~~bash
kubectl get --raw='/readyz?verbose'
kubectl get --raw='/livez'
~~~

**readyz** phản ánh mức độ sẵn sàng phục vụ yêu cầu, trong khi **livez** tập trung vào tính sống của tiến trình. Khả năng truy cập endpoint phụ thuộc cấu hình và quyền. Đối với cluster do nhà cung cấp quản lý, cách xem API server logs, audit logs, metrics và tình trạng etcd phụ thuộc dịch vụ; không mặc định mọi người dùng đều có quyền đọc Pod control plane.

### Ví dụ chẩn đoán nhanh

**Tình huống A — “deployments.apps is forbidden”:** Xác nhận context, identity, namespace và dùng **kubectl auth can-i create deployments -n demo**. Nếu thiếu quyền, xin cấp đúng Role/RoleBinding cho hành động cần thiết. Không giải quyết bằng cách tăng quyền rộng vô điều kiện.

**Tình huống B — “deployment configured” nhưng không có Pod Ready:** API server đã nhận thao tác ghi. Tiếp tục kiểm tra Deployment/ReplicaSet/Pod và events; tìm lỗi scheduling, image, resource requests, readiness hoặc quota. Không kết luận kube-apiserver hỏng chỉ vì ứng dụng chưa Ready.

**Tình huống C — sửa replicas liên tục nhưng số lượng tự đổi lại:** Kiểm tra HPA, GitOps, operator và **metadata.managedFields**. Có thể nhiều bên cùng quản lý một trường; cần xác định nguồn cấu hình chính và quy tắc quản lý thay đổi.

## 10. Những nhầm lẫn dễ gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “kube-apiserver chạy Pod” | Kubelet cùng container runtime mới thực thi container; API server quản lý quyền truy cập và trạng thái API |
| “kubectl apply thành công nghĩa là dịch vụ hoạt động” | Thành công của API write và trạng thái Ready của workload là hai mốc riêng |
| “etcd là API cho mọi thành phần tự ghi” | Kubernetes chủ yếu trao đổi trạng thái thông qua API server để dùng các lớp kiểm soát và semantics chung |
| “spec và status luôn trùng nhau” | spec biểu thị mục tiêu; status biểu thị tiến độ và quan sát thực tế |
| “đã đăng nhập thì có quyền làm mọi việc” | Authentication xác nhận danh tính; authorization quyết định quyền với từng yêu cầu |
| “khi hai người cùng chỉnh, ghi cuối luôn an toàn” | Phải xét resourceVersion, conflict và field ownership; cập nhật không kiểm soát có thể làm mất ý định của bên khác |
| “Service gửi traffic người dùng qua API server” | Service networking do các thành phần data plane đảm nhiệm; API server quản lý đối tượng Service và các tài nguyên liên quan |

## 11. Câu hỏi tự kiểm tra

1. Một Deployment được tạo qua API và trả phản hồi thành công, nhưng Pod vẫn Pending. Những thành phần nào tiếp tục xử lý sau kube-apiserver và bạn xem thông tin ở đâu?
2. Vì sao một ServiceAccount có token hợp lệ vẫn không được phép cập nhật Deployment?
3. Khi **spec.replicas** là 4 nhưng **status.availableReplicas** là 2, có thể kết luận gì và chưa thể kết luận gì?
4. Khi một pipeline và một operator cùng cập nhật Deployment, **resourceVersion** và **managedFields** giúp bạn phân tích vấn đề thế nào?
5. Vì sao cần phân biệt lỗi API endpoint với lỗi scheduling, image pull hoặc readiness khi khắc phục sự cố?

**Điểm cần nhớ:** kube-apiserver là giao diện kiểm soát truy cập và thay đổi trạng thái Kubernetes; etcd lưu trạng thái, còn controller, scheduler và kubelet liên tục đối soát để hiện thực hóa trạng thái mong muốn. Vận hành an toàn đòi hỏi đọc đúng **quyền truy cập**, **kết quả API write** và **trạng thái thực tế** của workload.
