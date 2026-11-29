# Phân quyền, leader election và quản lý nhiều bản sao controller

## 1. Vì sao mở rộng controller phải xét đồng thời quyền hạn và tính sẵn sàng?

Kubernetes vận hành theo nguyên tắc **trạng thái mong muốn** (desired state): một controller quan sát đối tượng qua API server, so sánh với trạng thái thực tế, rồi thực hiện những thay đổi cần thiết để đưa hệ thống về trạng thái mong muốn. Khi tự phát triển controller/operator, ta đang thêm một thành phần có quyền tác động đến tài nguyên trong cluster. Hai câu hỏi lập tức xuất hiện:

1. **Controller được phép làm gì, trên những tài nguyên nào?** Quyền quá rộng làm tăng tác động khi có lỗi hoặc bị chiếm quyền; quyền quá hẹp làm vòng reconcile lỗi liên tục.
2. **Nếu chạy nhiều bản sao controller để chịu lỗi, bản sao nào thực hiện hành động?** Nhiều process cùng nhận sự kiện và ghi lên cùng đối tượng có thể tạo xung đột, cập nhật lặp hoặc phát sinh tác dụng phụ ngoài Kubernetes.

Bài học thuộc module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, bao quát Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC, autoscaling và cách triển khai, giám sát, xử lý sự cố workload theo trạng thái mong muốn. Trong chương **Mở rộng Kubernetes**, bài này tập trung vào ba cơ chế liên quan nhau: **RBAC theo quyền tối thiểu**, **leader election bằng Lease** và **vận hành controller nhiều replica**.

Sau khi học, bạn có thể:

- Vẽ ranh giới quyền cho ServiceAccount của một custom controller, kể cả quyền đọc/ghi custom resource, `status`, `finalizers` và đối tượng Lease.
- Phân biệt `Role`/`ClusterRole` và `RoleBinding`/`ClusterRoleBinding`; chẩn đoán lỗi `Forbidden` do scope hoặc động từ API.
- Giải thích cơ chế leader election và failover, giới hạn của Lease và tại sao nó không bảo đảm xử lý `exactly once`.
- Triển khai nhiều replica controller với một leader đang hoạt động, tránh nhầm lẫn giữa **Pod Ready** và **đang giữ leadership**.
- Xây dựng reconcile idempotent, theo dõi bầu leader và kiểm thử failover an toàn trên staging.
- Biết khi nào cần tăng `MaxConcurrentReconciles`, khi nào cần sharding và tại sao tăng `replicas` không luôn làm tăng throughput.

## 2. Bức tranh tổng thể: control loop, quyền và bản sao dự phòng

Một controller thường đăng ký watch/informer cho loại tài nguyên mà nó quản lý, đưa khóa đối tượng vào workqueue và chạy logic `Reconcile`. Hệ thống thực thi Kubernetes API request bằng danh tính của **ServiceAccount** gắn với Pod controller.

~~~mermaid
flowchart TD
    API["Kubernetes API Server"]
    SA["ServiceAccount + RBAC"]
    L["Lease coordination.k8s.io"]
    A["Controller Pod A"]
    B["Controller Pod B"]
    C["Controller Pod C"]
    Q["Reconcile queue"]
    OBJ["Custom Resource Widget và các tài nguyên con"]
    SA --> A
    SA --> B
    SA --> C
    A <--> L
    B <--> L
    C <--> L
    API <--> A
    API <--> B
    API <--> C
    A -->|"Nếu giữ leadership"| Q
    B -->|"Nếu giữ leadership"| Q
    C -->|"Nếu giữ leadership"| Q
    Q --> OBJ
    OBJ <--> API
~~~

Sơ đồ mô tả chế độ leader election của một controller manager phổ biến: tất cả Pod có thể chạy và giao tiếp API server, nhưng chỉ **một instance giữ cùng một khóa Lease** được chạy nhóm reconcile yêu cầu leadership. Bản sao còn lại sẵn sàng tiếp quản khi leader mất khả năng gia hạn. Đây là mô hình **active–standby** cho một nhóm công việc, không phải cơ chế mặc định của mọi controller.

**Điểm then chốt:** Leader election chỉ điều phối những process **cùng tham gia một khóa bầu chọn**. Nó không thay thế RBAC, không cấp quyền truy cập API, không làm các thao tác bên ngoài trở nên nguyên tử, và không bảo đảm một controller được cấu hình sai sẽ tuân thủ kết quả bầu chọn.

### Bốn khái niệm dễ nhầm

| Khái niệm | Chức năng | Không đồng nghĩa với |
| --- | --- | --- |
| `replicas` của Deployment | Duy trì số Pod mong muốn và hỗ trợ reschedule/rolling update | Số controller đang reconcile đồng thời |
| Leader election | Chọn một process giữ leadership cho một khóa trong một khoảng thời gian | Distributed transaction hay exactly-once |
| `MaxConcurrentReconciles` | Cho phép một process xử lý nhiều khóa đối tượng song song | Số Pod hoặc số leader |
| Horizontal sharding | Phân chia tập đối tượng thành nhiều miền xử lý độc lập | Tăng replica của cùng một lock |

Nếu bật leader election cho ba replica dùng **cùng namespace và tên khóa**, thông thường một replica reconcile và hai replica chờ. Muốn tăng năng lực xử lý, trước tiên phải đo backlog/reconcile duration, sau đó mới chọn concurrency, chia shard hay kiến trúc khác.

## 3. RBAC: thiết kế quyền từ hành vi của controller

Kubernetes RBAC đánh giá một yêu cầu theo **danh tính**, **resource/subresource**, **verb** và **scope**. Controller Pod có thể dùng ServiceAccount token gắn qua projected volume để xác thực với API server; RBAC quyết định token đó được phép gọi API nào.

- `ServiceAccount`: danh tính của process trong namespace.
- `Role`: các quy tắc quyền trong **một namespace**.
- `ClusterRole`: tập quy tắc có thể áp dụng cho resource ở cấp cluster; cũng có thể được bind trong một namespace để cấp quyền cho resource namespaced.
- `RoleBinding`: gán quyền Role hoặc ClusterRole **trong namespace chứa RoleBinding**.
- `ClusterRoleBinding`: gán ClusterRole trên **phạm vi toàn cluster** cho những tài nguyên mà quy tắc đó bao phủ.

Đừng nhầm **nơi ServiceAccount tồn tại** với **phạm vi resource được thao tác**. Một ServiceAccount ở namespace `demo-ops` có thể được cấp quyền tới namespace khác nếu có RoleBinding ở namespace đó; nếu cần watch custom resource trên tất cả namespace, thường phải cân nhắc ClusterRole/ClusterRoleBinding phù hợp. Quyền cluster-wide chỉ nên cấp khi thực sự cần.

### Từ reconcile logic suy ra quyền

Giả sử controller quản lý tài nguyên `Widget` thuộc API group `example.com`. Trong ví dụ, `Widget` là **custom resource namespaced đã được cài CRD trước**, controller chỉ theo dõi namespace `demo-ops`, và logic reconcile thực hiện:

| Hành vi của controller | API resource | Verbs cần cân nhắc |
| --- | --- | --- |
| List/watch và đọc Widget | `widgets` trong `example.com` | `get`, `list`, `watch` |
| Gắn/gỡ finalizer trong metadata | `widgets` và nếu API cung cấp `widgets/finalizers` | `get`, `patch`/`update` tùy cách ghi; `update` cho subresource finalizers nếu dùng |
| Ghi trạng thái quan sát được | `widgets/status` | `get` khi cần, `patch` hoặc `update` |
| Tạo/cập nhật đối tượng con | Deployment/ConfigMap/Service, v.v. | Chỉ những verbs cho từng loại thực sự được logic sử dụng |
| Ghi Event để hỗ trợ vận hành | `events` | Thường `create`, `patch`; phụ thuộc event recorder |
| Giữ leadership | `leases` thuộc `coordination.k8s.io` | `get`, `create`, `update` và các verbs khác tùy client leader election |

**Không tự cấp quyền `secrets`, `nodes`, `*` hoặc `cluster-admin`** chỉ vì controller cần chạy ổn định. Nếu controller cần đọc Secret cụ thể, phải mô tả lý do, cách scope và tránh ghi nội dung Secret vào log.

Sự khác nhau giữa `widgets` và `widgets/status` rất quan trọng: khi CRD bật `status` subresource, việc cập nhật trường `status` đi qua subresource riêng và có quyền riêng. Ngược lại, cập nhật finalizer thường là thay đổi phần `metadata` trên tài nguyên gốc; subresource `finalizers` nếu có còn phụ thuộc loại tài nguyên và client cụ thể.

## 4. Ví dụ RBAC tối thiểu cho controller namespaced

Các manifest sau minh họa controller chỉ xử lý `Widget` trong `demo-ops`, dùng Lease cũng ở namespace này. **Cần namespace `demo-ops` và CRD `widgets.example.com` tồn tại trước.** Một số quyền như `events` là tùy chọn; nếu không ghi Event thì loại khỏi Role.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: widgets-controller
  namespace: demo-ops
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: widgets-controller
  namespace: demo-ops
rules:
  - apiGroups: ["example.com"]
    resources: ["widgets"]
    verbs: ["get", "list", "watch", "patch", "update"]
  - apiGroups: ["example.com"]
    resources: ["widgets/status"]
    verbs: ["get", "patch", "update"]
  - apiGroups: ["example.com"]
    resources: ["widgets/finalizers"]
    verbs: ["update"]
  - apiGroups: ["coordination.k8s.io"]
    resources: ["leases"]
    verbs: ["get", "list", "watch", "create", "update", "patch"]
  - apiGroups: [""]
    resources: ["events"]
    verbs: ["create", "patch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: widgets-controller
  namespace: demo-ops
subjects:
  - kind: ServiceAccount
    name: widgets-controller
    namespace: demo-ops
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: widgets-controller
~~~

Lưu thành `controller-rbac.yaml` trong môi trường thực hành. Phần `widgets` chỉ hoạt động khi CRD tương ứng đã được định nghĩa; không dùng ví dụ này như manifest cài CRD. Nếu controller còn tạo Deployment hoặc Service cho từng Widget, phải thêm **quyền đúng resource, đúng verb** sau khi xem phương thức API mà reconciler gọi. Không cấp trước một ClusterRole rộng chỉ để tránh lỗi `Forbidden` sau này.

### Phân quyền Lease và phân quyền workload là hai việc khác nhau

Quyền ghi `leases` cho phép controller tranh leadership; quyền `widgets` cho phép controller thực hiện công việc. Một controller có thể giành leadership nhưng reconcile liên tục lỗi `Forbidden` do không được đọc Widget. Ngược lại, nó có thể đọc Widget bình thường nhưng không giành được leadership vì thiếu quyền tạo/cập nhật Lease.

Một Role chung giúp minh họa ngắn gọn, nhưng trong production có thể tách Rule hoặc Role/RoleBinding cho **quyền election** và **quyền nghiệp vụ** để việc audit dễ hơn. Nếu controller đặt Lease trong namespace riêng, cần RoleBinding phù hợp **ở namespace chứa Lease**.

### Giới hạn `resourceNames`

Có thể cân nhắc hạn chế `get`/`update`/`patch` của Lease vào tên khóa cụ thể bằng `resourceNames`. Tuy nhiên, thao tác **create** Lease không thể giới hạn theo `resourceNames` một cách tương đương vì tài nguyên chưa tồn tại khi tạo. Nếu thiết kế quyền rất chặt, cần nghiên cứu phương án tạo sẵn Lease và chính sách admission, đồng thời xác nhận client leader election hoạt động với các quyền được cấp. Không thêm `resourceNames` theo cảm tính rồi cho rằng toàn bộ luồng election vẫn chạy.

## 5. Xác minh RBAC bằng danh tính thực tế

Sau khi áp dụng RBAC trên **staging** được cho phép, kiểm tra quyền bằng Kubernetes API. Câu lệnh `kubectl auth can-i --as` giả lập danh tính ServiceAccount; người thực hiện cần quyền **impersonate**. Nếu không có quyền đó, kết quả có thể là lỗi quyền impersonation, không phải kết luận về ServiceAccount.

~~~bash
kubectl apply -f controller-rbac.yaml

# Các lệnh --as chỉ dùng khi tài khoản quản trị được phép impersonate.
kubectl auth can-i get widgets.example.com \
  --as=system:serviceaccount:demo-ops:widgets-controller -n demo-ops

kubectl auth can-i patch widgets/status \
  --as=system:serviceaccount:demo-ops:widgets-controller -n demo-ops

kubectl auth can-i create leases.coordination.k8s.io \
  --as=system:serviceaccount:demo-ops:widgets-controller -n demo-ops

kubectl auth can-i update leases.coordination.k8s.io \
  --as=system:serviceaccount:demo-ops:widgets-controller -n demo-ops

# Ví dụ quyền không mong muốn: kiểm tra phải trả "no" nếu không bind quyền khác.
kubectl auth can-i list secrets \
  --as=system:serviceaccount:demo-ops:widgets-controller -n demo-ops
~~~

Lưu ý `--as` chỉ thay danh tính; các group đi kèm ServiceAccount trong request giả lập có thể cần chỉ định thêm `--as-group` nếu quy tắc RBAC phụ thuộc group. Cách kiểm chứng sát thực tế hơn là dùng `SelfSubjectAccessReview` từ tiến trình chạy dưới đúng ServiceAccount. Khi khắc phục lỗi, đọc thông báo `Forbidden` để biết **verb**, **resource**, **API group** và **namespace** bị từ chối, rồi thay đổi quyền nhỏ nhất cần thiết.

**Quy trình kiểm kê quyền:** (1) đọc code client và watch scope, (2) thống kê request dự kiến, (3) định nghĩa Role/ClusterRole, (4) kiểm tra quyền được cấp, (5) chạy reconcile thực tế trên staging, (6) đối chiếu audit log và loại bỏ quyền thừa. Quyền đọc/watch toàn cluster nên được đánh giá riêng trong môi trường multi-tenant.

## 6. Leader election bằng Lease hoạt động như thế nào?

Kubernetes cung cấp API `Lease` trong nhóm `coordination.k8s.io/v1`. Các controller thường dùng thư viện leader election của `client-go`, hoặc cơ chế sẵn có trong `controller-runtime`. Các process cùng tranh **một Lease** với cặp định danh **namespace + name**.

Quy trình khái quát:

1. Mỗi instance có một danh tính riêng (thường liên quan Pod/hostname và giá trị bổ sung do thư viện tạo).
2. Ứng viên đọc Lease. Nếu chưa tồn tại, một ứng viên có thể tạo Lease; nếu leadership đã hết hiệu lực theo quy tắc thư viện, ứng viên có thể tranh quyền cập nhật.
3. Một instance giành được Lease, trở thành leader và bắt đầu các công việc được bảo vệ bằng leader election.
4. Leader gia hạn Lease định kỳ qua API server; các ứng viên khác quan sát để tranh quyền khi leader mất khả năng gia hạn.
5. Khi leader dừng hoặc không gia hạn trong ngưỡng cho phép, instance khác có thể được chọn; reconcile trên leader mới cần xử lý các tác vụ dang dở.

~~~mermaid
sequenceDiagram
    participant A as Pod A
    participant B as Pod B
    participant API as API server / Lease
    A->>API: Tạo hoặc giành Lease
    API-->>A: Thành công
    A->>API: Gia hạn Lease định kỳ
    B->>API: Đọc Lease, thấy leader A
    Note over B: Chờ / tiếp tục tranh cử
    Note over A: Bị dừng hoặc không thể gia hạn
    B->>API: Giành Lease khi đủ điều kiện
    API-->>B: Thành công
    B->>B: Khởi động reconcile thuộc nhóm leader
~~~

Đối tượng Lease có các trường đáng chú ý:

| Trường | Ý nghĩa khi vận hành |
| --- | --- |
| `metadata.namespace` + `metadata.name` | Tạo thành khóa bầu chọn; mọi replica của **cùng nhóm** phải sử dụng đúng cặp này |
| `spec.holderIdentity` | Danh tính instance đang được ghi là holder |
| `spec.leaseDurationSeconds` | Khoảng thời gian cho phép trước khi ứng viên khác đánh giá Lease đã hết hiệu lực, theo thuật toán client |
| `spec.acquireTime` | Mốc ghi nhận việc leader hiện tại giành quyền |
| `spec.renewTime` | Mốc gia hạn gần đây trong Lease |
| `spec.leaseTransitions` | Bộ đếm chuyển leadership, dùng như tín hiệu điều tra |

Ví dụ kiểm tra chỉ đọc:

~~~bash
kubectl -n demo-ops get leases.coordination.k8s.io
kubectl -n demo-ops get lease widgets-controller.example.com -o yaml
kubectl -n demo-ops get lease widgets-controller.example.com -w
~~~

Lệnh cuối theo dõi thay đổi và có thể dừng bằng `Ctrl+C`. Tên Lease ở đây khớp với `LeaderElectionID` trong ví dụ mục sau; trong hệ thống khác phải dùng đúng tên được cấu hình thực tế.

### Leader election không tạo tính đúng đắn tuyệt đối

**Lease không phải cơ chế fencing chặt tuyệt đối cho tác dụng phụ bên ngoài cluster.** Nếu mất kết nối hoặc có độ trễ, một leader cũ có thể vẫn đang thực hiện công việc trước khi phát hiện mất quyền, trong khi leader mới đã bắt đầu. Các thao tác dài, request đến hệ thống ngoài hoặc hiệu ứng không đảo ngược có thể trùng lặp.

Để vận hành an toàn:

- Reconcile phải **idempotent**: chạy lại cùng trạng thái mong muốn không tạo thêm tác dụng ngoài ý muốn.
- Với cập nhật Kubernetes object, dùng `resourceVersion`/optimistic concurrency hoặc server-side apply đúng trường hợp để xử lý ghi cạnh tranh.
- Với hệ thống ngoài (ví dụ phát lệnh thanh toán, tạo tài khoản, gửi thông điệp), sử dụng **idempotency key**, unique constraint, deduplication hoặc **fencing token/epoch** do hệ đích kiểm chứng nếu có thể.
- Mỗi vòng reconcile phải chấp nhận rằng trạng thái có thể đã đổi kể từ lúc đọc; luôn xử lý conflict, retry và restart.
- Không tự tạo hai luồng độc lập cùng tác động tài nguyên mà chỉ một luồng tham gia election.

Cần phân biệt **at-least-once reconciliation** với **exactly-once business effect**: Kubernetes controller thường tái thử, vì vậy tác dụng phụ nghiệp vụ cần được bảo vệ riêng.

## 7. Bật leader election trong controller-runtime

Ví dụ này sử dụng `controller-runtime` phổ biến khi xây dựng Operator bằng Go. Đoạn code chỉ minh họa cách cấu hình manager; giả định project đã có `scheme` đăng ký `Widget` và đã tạo `WidgetReconciler`. Tên trường/cơ chế quản lý cache phải được đối chiếu với **phiên bản controller-runtime của dự án** trước khi biên dịch.

~~~go
// Trích phần cấu hình manager trong main.go.
// Các import cần có:
//   ctrl "sigs.k8s.io/controller-runtime"
//   "sigs.k8s.io/controller-runtime/pkg/cache"
//   "sigs.k8s.io/controller-runtime/pkg/healthz"

mgr, err := ctrl.NewManager(ctrl.GetConfigOrDie(), ctrl.Options{
    Scheme: scheme, // Đã đăng ký API types của controller.

    // Tất cả replica cùng controller sử dụng một lock.
    LeaderElection:          true,
    LeaderElectionID:        "widgets-controller.example.com",
    LeaderElectionNamespace: "demo-ops",

    // Giới hạn cache/watch vào đúng namespace được cấp quyền.
    Cache: cache.Options{
        DefaultNamespaces: map[string]cache.Config{
            "demo-ops": {},
        },
    },

    HealthProbeBindAddress: ":8081",
})
if err != nil {
    panic(err)
}

// Trong chương trình thật: đăng ký WidgetReconciler bằng SetupWithManager(mgr).
// Health/readiness phản ánh tình trạng tiến trình, không nhất thiết "đang là leader".
if err := mgr.AddHealthzCheck("healthz", healthz.Ping); err != nil {
    panic(err)
}
if err := mgr.AddReadyzCheck("readyz", healthz.Ping); err != nil {
    panic(err)
}
if err := mgr.Start(ctrl.SetupSignalHandler()); err != nil {
    panic(err)
}
~~~

Giải thích các tùy chọn quan trọng:

- `LeaderElection: true` yêu cầu manager sử dụng leader election.
- `LeaderElectionID` xác định tên khóa; **mọi replica của cùng controller phải dùng cùng ID**, còn hai loại controller độc lập thường cần ID khác để tránh chặn nhau.
- `LeaderElectionNamespace` chọn nơi chứa Lease. ServiceAccount phải có quyền tương ứng ở namespace đó.
- `Cache.DefaultNamespaces` giới hạn phạm vi watch của cache; nó phải nhất quán với RBAC. Nếu xóa giới hạn namespace mà vẫn dùng Role namespaced, manager có thể gặp `Forbidden` khi list/watch ở phạm vi cluster.
- `AddReadyzCheck` với `healthz.Ping` chỉ kiểm tra handler hoạt động. Nếu sản phẩm cần phân biệt “Pod sống”, “đã đồng bộ cache” và “đã nhận leadership”, phải thiết kế probe/metric riêng, tránh dùng trạng thái leader làm liveness rồi khiến standby restart vô hạn.

Đoạn trích không bao gồm định nghĩa reconciler, Scheme registration và import đầy đủ nên không phải file `main.go` chạy độc lập. Khi áp dụng cho project thực tế, cần đọc logic setup của các runnable: một số task nền có thể được cấu hình **không yêu cầu leader election**, vì vậy các tác vụ đó sẽ chạy ở nhiều bản sao. Luôn xác định task nào được bảo vệ bởi lock và task nào chạy ở mọi process.

### Các ngưỡng thời gian của leader election

Client leader election thường có ba tham số khái niệm:

- **LeaseDuration:** thời gian một holder được coi còn hiệu lực nếu ứng viên không thấy gia hạn mới.
- **RenewDeadline:** thời gian leader cho phép để gia hạn thành công trước khi tự nhường leadership.
- **RetryPeriod:** tần suất thử các thao tác election.

Những ngưỡng này phải có quan hệ hợp lý (thông thường `LeaseDuration > RenewDeadline > RetryPeriod`) và phù hợp độ trễ API server, network jitter, timeout, thời gian dừng process và mức chịu failover. Không sao chép các con số từ một môi trường khác nếu chưa thử nghiệm. Ngưỡng quá ngắn gây leader flapping; quá dài làm chậm tiếp quản khi Pod bị mất. Controller-runtime/client-go có giá trị mặc định phụ thuộc phiên bản; kiểm tra tài liệu API tương ứng.

## 8. Chạy nhiều replica bằng Deployment

Ví dụ Deployment cho controller có ba Pod sử dụng **một ServiceAccount** và một cấu hình leader election như ở mục 7. Image `registry.example.com/widgets-controller:v1.0.0` là giá trị minh họa; cần build và publish image thực tế trước khi triển khai. Project phải khởi tạo HTTP health endpoints trên cổng 8081 tương ứng.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: widgets-controller
  namespace: demo-ops
spec:
  replicas: 3
  selector:
    matchLabels:
      app: widgets-controller
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: widgets-controller
    spec:
      serviceAccountName: widgets-controller
      terminationGracePeriodSeconds: 30
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: widgets-controller
      containers:
        - name: manager
          image: registry.example.com/widgets-controller:v1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: health
              containerPort: 8081
          livenessProbe:
            httpGet:
              path: /healthz
              port: health
            initialDelaySeconds: 5
            periodSeconds: 10
          readinessProbe:
            httpGet:
              path: /readyz
              port: health
            initialDelaySeconds: 5
            periodSeconds: 10
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 256Mi
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: widgets-controller
  namespace: demo-ops
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: widgets-controller
~~~

**Điều kiện để ví dụ hoạt động:** image phải có user không phải root và không ghi các file cần thiết vào root filesystem; nếu có cache/temp phải mount volume phù hợp. Cấu hình probe, tài nguyên, PDB, scheduling và grace period cần kiểm chứng theo đặc tính thật của controller. PDB giúp kiểm soát **voluntary disruption** qua Eviction API, không ngăn node chết hay bảo đảm leader không bao giờ mất. Nếu cluster chỉ có một node hoặc không đủ capacity, ba Pod vẫn có thể cùng nằm một nơi hay bị Pending; cần kiểm tra vị trí scheduling thực tế.

### Vì sao standby có thể là Ready?

Nếu readiness probe chỉ xác nhận process đã khởi động và sẵn sàng tiếp quản, một Pod standby có thể Ready dù không chạy reconcile. Đây không nhất thiết là lỗi. Tuy nhiên:

- `kubectl get pods` thấy `3/3 Ready` **không có nghĩa có ba leader**.
- Việc có ba Pod Ready không có nghĩa ba bản sao đang xử lý Widget cùng lúc.
- Kiểm tra holder của Lease và log/metric nội bộ để xác định leader hiện tại.
- Nếu readiness bắt buộc “đang là leader”, các standby có thể NotReady, ảnh hưởng PDB, rollout hoặc HPA; cần xác định rõ mục tiêu trước khi đổi probe.

## 9. Kiểm thử leader election và failover trên staging

Không kiểm tra bằng cách xóa tùy tiện Pod đang phục vụ production. Thực hiện trong môi trường staging, có quyền vận hành, có đối tượng Widget mẫu và quan sát được các tác dụng reconcile.

### Bước 1: triển khai và kiểm tra trạng thái

Sau khi namespace, CRD và image đã sẵn sàng, lưu RBAC/Deployment vào các file tương ứng:

~~~bash
kubectl config current-context
kubectl apply -f controller-rbac.yaml
kubectl apply -f controller-deployment.yaml

kubectl -n demo-ops rollout status deployment/widgets-controller
kubectl -n demo-ops get deployment widgets-controller
kubectl -n demo-ops get pods -l app=widgets-controller -o wide
kubectl -n demo-ops get lease widgets-controller.example.com -o yaml
~~~

Nếu Lease không xuất hiện, đừng kết luận ngay controller chưa chạy: kiểm tra manager đã bật leader election, tên/namespace khóa, ServiceAccount, quyền và log của Pod.

### Bước 2: xác định leader và đối chiếu reconcile

~~~bash
kubectl -n demo-ops get lease widgets-controller.example.com \
  -o jsonpath='{.spec.holderIdentity}{"\n"}'

kubectl -n demo-ops logs deployment/widgets-controller \
  --all-pods=true --prefix=true --since=10m
~~~

Tùy phiên bản `kubectl`, tùy chọn `--all-pods` cho `kubectl logs deployment/...` có thể không khả dụng. Khi đó lấy danh sách Pod bằng `kubectl get pods` rồi xem log từng Pod, hoặc dùng hệ thống log tập trung. Log nên phân biệt `acquired lease`, `renewed`, `stopped leading` và kết quả reconcile, nhưng thông điệp chính xác tùy thư viện.

Tạo hoặc cập nhật **Widget mẫu** theo CRD của bài thực hành; vì schema Widget không được định nghĩa trong bài này, không có manifest giả định trường `spec`. Quan sát status của Widget, resource con và Event để xác nhận chỉ leader xử lý trong mô hình đã thiết kế.

### Bước 3: mô phỏng leader lỗi trong staging

1. Ghi holderIdentity và thời điểm bắt đầu.
2. Xác định chính xác Pod đang giữ leadership (holderIdentity có thể chứa thông tin nhiều hơn tên Pod; đối chiếu log/metadata thay vì suy tên từ một chuỗi).
3. Với **quyền và phê duyệt trên staging**, xóa **đúng Pod leader** để Deployment tạo Pod thay thế; không xóa cả Deployment.
4. Quan sát Lease, Pod, log và thời gian từ khi leader cũ dừng đến khi leader mới reconcile thành công.
5. Kích hoạt một thay đổi Widget an toàn; xác minh reconcile được tiếp tục và không tạo resource/tác dụng phụ trùng.

Ví dụ lệnh sau chỉ chạy sau khi đã xác nhận `LEADER_POD_NAME` là đúng Pod cần thử:

~~~bash
kubectl -n demo-ops delete pod LEADER_POD_NAME

kubectl -n demo-ops get pods -l app=widgets-controller -w
# Ở một cửa sổ khác:
kubectl -n demo-ops get lease widgets-controller.example.com -w
~~~

Theo dõi thêm độ trễ API server, các lỗi `Conflict`/`Forbidden`, event của Deployment, số reconcile thất bại và thời gian gián đoạn nghiệp vụ. Không lấy một lần failover thành công làm bằng chứng hoàn toàn không thể xảy ra xử lý trùng trong tình huống network partition.

### Bước 4: đánh giá kết quả

| Kiểm tra | Kỳ vọng |
| --- | --- |
| Quyền | Controller chỉ được quyền cần thiết; thao tác ngoài phạm vi bị RBAC từ chối |
| Election | Tất cả Pod dùng chung một namespace/ID; Lease được tạo và gia hạn |
| Steady state | Một leader cho nhóm reconcile bảo vệ bằng election; standby sẵn sàng |
| Failover | Leader mới tiếp quản trong mục tiêu thời gian đã xác định |
| Tính đúng đắn | Trạng thái Widget/resource con cuối cùng chính xác; không có tác dụng phụ trùng |
| Rollout | Cập nhật image cấu hình phù hợp, không mất lock vô thời hạn, không bỏ sót reconcile |
| Observability | Có log/metric cảnh báo thiếu leader, leader flapping và reconcile errors |

## 10. Thiết kế reconcile an toàn khi có nhiều process

Ngay cả một controller chỉ có một leader tại một thời điểm thông thường vẫn có thể xử lý một resource **nhiều lần**: watch lặp, retry sau conflict, process restart, resync hoặc leadership chuyển tiếp.

Một reconcile tốt nên tuân theo:

1. **Đọc trạng thái mới nhất** theo khóa namespace/name; chấp nhận resource có thể đã bị xóa giữa chừng.
2. **Tính trạng thái mong muốn** từ `spec` và các ràng buộc nghiệp vụ.
3. **So sánh trước khi ghi**, chỉ tạo/patch resource con khi có khác biệt thực tế.
4. **Ghi có kiểm soát xung đột**: xử lý `409 Conflict`, quản lý `resourceVersion`/field ownership; tránh ghi đè thay đổi của controller khác.
5. **Ghi `status` để báo trạng thái quan sát được**, nhưng không coi status là nguồn duy nhất của sự thật.
6. **Xử lý finalizer idempotent**: nếu resource đã được dọn dẹp hoặc tác dụng phụ đã hoàn tất thì chạy lại không tạo thêm lỗi.
7. **Retry có giới hạn hợp lý** và log đủ ngữ cảnh; không gọi dịch vụ ngoài lặp vô hạn do API timeout.

Ví dụ pseudocode:

~~~text
reconcile(key):
    obj = get_widget(key)
    if obj_not_found:
        return success

    desired_children = derive_from_spec(obj)
    for child in desired_children:
        existing = get_child(child.key)
        if different(existing, child):
            apply_with_conflict_handling(child)

    if requires_external_action(obj):
        action_key = stable_key(obj.uid, obj.generation, action_type)
        execute_idempotently(action_key)

    update_status_if_changed(obj, observed_state)
    return success_or_retryable_error
~~~

`stable_key` phải được thiết kế theo ngữ nghĩa nghiệp vụ; không phải cứ ghép UID và generation là giải quyết được mọi trường hợp. Nếu hệ ngoài không hỗ trợ deduplication/fencing, cần có cơ chế transaction/outbox hoặc xác nhận lại kết quả trước khi thử lần nữa. Với API server, `retry-on-conflict` cần **đọc lại đối tượng** trước khi tính patch mới, không gửi lại nguyên bản dữ liệu cũ.

### Leader election không thay thế đồng bộ xử lý nội bộ

Một process leader có thể chạy `MaxConcurrentReconciles > 1`, khiến nhiều Widget được xử lý đồng thời. Nếu các Widget cùng sửa một resource chung, cần có chiến lược concurrency riêng. Nếu nhiều controller loại khác nhau thao tác cùng đối tượng, xác định rõ **ownership** hoặc dùng cơ chế áp dụng trường để tránh liên tục ghi đè lẫn nhau.

Việc đặt `MaxConcurrentReconciles: 1` chỉ giảm song song trong một controller instance; nó vẫn không tạo exactly-once khi restart, failover hoặc client gọi dịch vụ ngoài.

## 11. Tăng khả năng sẵn sàng mà không làm sai trạng thái

### A. Replicas và phân bố lỗi

- Ít nhất hai replica nếu cần takeover khi một process/Pod thất bại; ba replica có thể giúp chịu rolling update hoặc lỗi node trong giới hạn capacity.
- Phân tán Pod qua các node/zone phù hợp bằng `topologySpreadConstraints` hoặc pod anti-affinity; đo thực tế vị trí Pod thay vì chỉ nhìn manifest.
- Cấu hình requests/limits để tránh OOMKilled, CPU throttling hoặc trạng thái Pending kéo dài.
- Chuẩn bị graceful shutdown và thử thời gian failover với tín hiệu dừng, node mất, API server chậm.
- PDB và rollingUpdate bảo vệ trước một số **disruption có kế hoạch**, nhưng không thể ngăn mọi nguyên nhân downtime.

### B. Thông lượng: tăng replica chưa chắc xử lý nhanh hơn

Trong mô hình **một lock, một leader**, tăng Deployment từ 2 lên 10 replica vẫn thường chỉ có một process chạy reconcile. Để mở rộng xử lý:

| Phương án | Khi phù hợp | Rủi ro/giới hạn |
| --- | --- | --- |
| Tăng `MaxConcurrentReconciles` | Nhiều đối tượng độc lập; bottleneck nằm ở vòng reconcile | Cạnh tranh API server, giới hạn rate, xung đột trên tài nguyên chung |
| Tối ưu watch/cache/filter | Nhiều event vô ích, list/watch quá rộng | Có thể bỏ sót update cần thiết nếu predicate cấu hình sai |
| Sharding theo namespace/label/hash | Các nhóm đối tượng độc lập và có thể phân vùng rõ | Cần bảo đảm một đối tượng chỉ thuộc đúng một shard và có cơ chế chuyển shard |
| Một lock/leader cho mỗi shard | Muốn HA độc lập từng miền xử lý | Phải cấu hình ID/namespace lock riêng cho từng shard |
| Active-active idempotent | Controller được thiết kế chịu nhiều writer và conflict an toàn | Không phù hợp tác dụng phụ ngoài không có deduplication |

Đừng thay lock name ngẫu nhiên theo Pod để “có nhiều leader”: khi đó mỗi Pod thành một nhóm election riêng và có nguy cơ mọi Pod cùng thao tác toàn bộ đối tượng. Nếu sharding, **phân vùng dữ liệu phải trùng với phân vùng leader election**.

### C. Multi-cluster và multi-tenant

Lease tồn tại trong **một cluster và namespace**. Nó không tự phối hợp controller thao tác trên nhiều Kubernetes cluster khác nhau. Hệ thống quản lý multi-cluster cần chỉ rõ cluster nào giữ khóa, phạm vi leadership và bảo đảm phù hợp cho external state; không giả định Lease ở cluster A ràng buộc process đang hoạt động độc lập ở cluster B.

Với multi-tenant, namespace-scoped controller/Role có thể giảm vùng ảnh hưởng. Nếu controller watch toàn cluster, phân tích khả năng nhìn thấy metadata của tenant khác, các resource có Secret và cách hệ thống áp dụng policy. Đặc biệt cẩn trọng với quyền `escalate`, `bind`, `impersonate`, `secrets`, `pods/exec` và CRD controller có quyền tạo các workload đặc quyền.

## 12. Theo dõi, cảnh báo và xử lý sự cố

Một controller đa replica cần được giám sát trên **hai mặt tách biệt**: còn Pod hoạt động hay không và còn controller hữu ích đang reconcile hay không.

Những tín hiệu nên thu thập:

| Tín hiệu | Điều cần đánh giá |
| --- | --- |
| Số replica mong muốn/Ready/Available | Có đủ process dự phòng và capacity để reschedule không? |
| Holder của Lease, thời điểm renew, số lần chuyển | Có leader hiện tại, leader flapping hoặc chuyển leader ngoài kế hoạch không? |
| Reconcile errors/duration, queue backlog | Workload có hội tụ về desired state trong ngưỡng kỳ vọng không? |
| API `Forbidden`, `Conflict`, throttling, timeout | Có thiếu quyền, cạnh tranh ghi, quá tải hoặc lỗi API không? |
| Số tài nguyên `ObservedGeneration` chậm hơn `generation` | Controller có đang tồn đọng cập nhật của người dùng không? |
| Tác dụng phụ ngoài cluster | Có duplicated requests, retry bất thường hoặc thiếu idempotency key không? |
| Sự kiện Pod/Deployment/Node | OOMKilled, crash loop, rollout, node drain, scheduling kẹt |

Tên metric chính xác phụ thuộc phiên bản thư viện, export endpoint và công cụ giám sát; không mặc định mọi controller đều phát metric leadership. Nếu không có metric ổn định, kết hợp đối chiếu Lease, logs và tình trạng reconcile. Chỉ nhìn `kubectl get deployment` không đủ chứng minh controller đang phục vụ chức năng.

### Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `leases.coordination.k8s.io is forbidden` | Thiếu Role/RoleBinding ở namespace giữ Lease | Kiểm tra ServiceAccount, election namespace và verbs `get/create/update` |
| `widgets.example.com is forbidden` | Scope cache/watch rộng hơn Role hoặc thiếu permission cho CRD | Đối chiếu cache, namespace, resource, verb; cấp đúng quyền |
| `widgets/status is forbidden` | Thiếu quyền subresource `status` | Thêm rule riêng cho `widgets/status` với verb cần thiết |
| Nhiều Pod đều log “leader” | Mỗi Pod dùng namespace/ID lock khác, election tắt, hoặc runnable ngoài election | So sánh cấu hình lock, holder, startup mode và runnable |
| Không có leader khi Pod vẫn Ready | Cấp quyền Lease sai, API timeout, ID lock không hợp lệ, lỗi startup | Xem log, Lease, Events, kết nối API và RBAC |
| Leadership thay đổi liên tục | Pod restart/OOM, network delay, API quá tải, deadline quá thấp | Kiểm tra nguyên nhân restart, metrics, thời gian và latency |
| Sau failover có tài nguyên tạo trùng | Reconcile hoặc external action không idempotent | Bổ sung deduplication, unique key, conflict/fencing |
| Tăng replicas nhưng throughput không đổi | Một lock duy nhất chỉ có một leader | Đo queue và cân nhắc concurrency hoặc sharding |
| Standby bị liveness kill liên tục | Probe đòi Pod phải là leader | Phân biệt process health và leadership; điều chỉnh probe |
| Update CRD khiến controller lỗi | Cache scheme/CRD version hoặc RBAC không tương thích | Kiểm tra scheme registration, CRD versions, rollout order và quyền |

### Kiểm tra khi xảy ra sự cố

~~~bash
kubectl -n demo-ops get deployment widgets-controller -o wide
kubectl -n demo-ops get pods -l app=widgets-controller -o wide
kubectl -n demo-ops describe deployment widgets-controller
kubectl -n demo-ops get events --sort-by=.lastTimestamp
kubectl -n demo-ops get lease widgets-controller.example.com -o yaml

# Kiểm tra riêng một Pod lỗi, thay POD_NAME bằng tên thực tế.
kubectl -n demo-ops describe pod POD_NAME
kubectl -n demo-ops logs POD_NAME --previous
~~~

`kubectl logs --previous` chỉ có dữ liệu khi container có instance trước đó còn log; lỗi `previous terminated container not found` không tự chỉ ra nguyên nhân leader election. Xác nhận context, namespace, nhãn và tên lock trước khi kết luận.

## 13. Bài thực hành: ba replica, một leader, quyền giới hạn

Thực hiện trong cluster staging hoặc môi trường học đã được phép triển khai. Hệ thống phải có CRD `Widget` hợp lệ và image controller hỗ trợ leader election.

1. **Đọc design:** chỉ ra các API mà reconciler sẽ gọi; tách quyền cần cho Widget, status, finalizer, Event, Lease và resource con. Không cấp trước `cluster-admin`.
2. **Cài RBAC:** áp dụng `controller-rbac.yaml` và dùng `kubectl auth can-i`/SelfSubjectAccessReview kiểm tra quyền mong đợi và quyền không mong đợi.
3. **Cấu hình manager:** cùng `LeaderElectionID` và namespace, cache giới hạn vào `demo-ops`; đăng ký reconciler, health checks và shutdown handler.
4. **Triển khai ba replica:** áp dụng `controller-deployment.yaml`; kiểm tra rollout, Pod, vị trí scheduling và Lease.
5. **Kiểm thử bình thường:** thay đổi một Widget mẫu; kiểm tra resource con/status được đưa về desired state và chỉ một leader xử lý nhóm công việc cần election.
6. **Kiểm thử failover:** trong staging, dừng đúng leader và đo thời gian instance khác tiếp quản; xác nhận không tạo sự kiện nghiệp vụ trùng.
7. **Kiểm thử lỗi quyền:** trong môi trường thử, tạm thu hẹp quyền Lease hoặc status, quan sát lỗi `Forbidden`; phục hồi Role theo manifest đã được kiểm duyệt và xác nhận reconcile tiếp tục.
8. **Đo tải:** tạo nhiều Widget độc lập; đo queue và thời gian reconcile trước khi thay đổi concurrency/replica. Giải thích kết quả thay vì giả định thêm Pod là nhanh hơn.

### Mẫu biên bản kết quả

| Mục | Giá trị cần ghi |
| --- | --- |
| Cluster/context, namespace, giờ UTC | Bối cảnh bài thực hành |
| Controller image và version `controller-runtime` | Phiên bản triển khai |
| ServiceAccount/Role/RoleBinding | Bằng chứng quyền được cấp |
| Lock namespace/name | Khóa election thực tế |
| Replicas desired/ready, Pod/node | Bằng chứng HA và scheduling |
| Holder trước/sau failover | Bằng chứng chuyển leadership |
| Thời gian failover | Từ leader mất đến reconcile tiếp tục |
| Kết quả Widget/status | Đúng desired state và không phát sinh bản sao ngoài ý muốn |
| Cảnh báo, lỗi, giới hạn | Các vấn đề cần giải quyết |
| Kết luận | `PASS`, `FAIL` hoặc `CHƯA RÕ` kèm bằng chứng |

**Đạt bài thực hành** khi chỉ ra được bản đồ quyền, chứng minh leader election hoạt động, failover trong ngưỡng đã chọn và xác nhận reconcile vẫn đúng sau restart/chuyển leader. Nếu chỉ thấy ba Pod Ready mà không xem Lease hoặc không thử hành vi nghiệp vụ, kết quả còn thiếu bằng chứng.

## 14. Câu hỏi tự kiểm tra

1. Vì sao controller tạo Pod trong một namespace cần cả quyền cho `pods` và quyền riêng để ghi `leases`, nếu dùng leader election?
2. `RoleBinding` tới một `ClusterRole` ở namespace A có tự cấp quyền cho resource namespaced ở namespace B hay không?
3. Khi controller watch mọi namespace nhưng chỉ có `Role` trong `demo-ops`, lỗi nào dễ xuất hiện và nên sửa ở cấu hình watch hay RBAC?
4. Ba replica cùng Lease có bao nhiêu instance thường được thực hiện reconcile leader-only? Vì sao kết quả có thể khác nếu một runnable không tham gia election?
5. Nếu leader cũ vẫn gửi request ra dịch vụ ngoài sau khi mất Lease, leader election có ngăn được tác dụng phụ trùng không? Cần thêm cơ chế gì?
6. Tăng `MaxConcurrentReconciles` khác tăng `replicas` như thế nào về throughput và cạnh tranh ghi?
7. Vì sao Pod `Ready` chưa chứng minh Pod đó là leader? Khi nào việc dùng “isLeader” làm readiness gây vấn đề?
8. Với sharding, tại sao phải thống nhất cách phân vùng đối tượng và khóa leader election?

## 15. Nguồn tham khảo

- [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — phân quyền Role, ClusterRole, Binding và các nguyên tắc scope.
- [Kubernetes: Leases](https://kubernetes.io/docs/concepts/architecture/leases/) — Lease API và trường hợp dùng để phối hợp.
- [Kubernetes: Operator Pattern](https://kubernetes.io/docs/concepts/extend-kubernetes/operator/) — mô hình controller/operator mở rộng Kubernetes.
- [client-go: leaderelection](https://pkg.go.dev/k8s.io/client-go/tools/leaderelection) — thuật toán, các giới hạn quan trọng của leader election.
- [controller-runtime: manager](https://pkg.go.dev/sigs.k8s.io/controller-runtime/pkg/manager) — các tùy chọn manager, leader election và runnable.
- [Kubernetes: Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — giới hạn và tác dụng của PDB.

**Kết luận học tập:** Controller có thể an toàn và sẵn sàng cao khi được cấp **đúng quyền**, các bản sao được điều phối bởi **khóa election nhất quán**, và logic reconcile **chịu được retry, restart, failover và xung đột**. Một Lease giải quyết việc chọn leader; tính đúng đắn của trạng thái ứng dụng vẫn phải được thiết kế, quan sát và kiểm chứng độc lập.

