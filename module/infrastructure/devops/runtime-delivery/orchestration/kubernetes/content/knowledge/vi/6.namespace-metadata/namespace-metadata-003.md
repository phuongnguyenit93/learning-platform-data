# Namespace mặc định và các namespace hệ thống

Khi mới có một cluster Kubernetes, nhiều người thường bắt đầu bằng lệnh `kubectl get pods`, thấy danh sách trống rồi kết luận “cluster chưa có Pod nào”. Nhưng sau khi chạy `kubectl get pods -A`, họ lại nhìn thấy các Pod cung cấp DNS, mạng hoặc thành phần điều khiển. Hai lệnh không mâu thuẫn: chúng đang **quan sát hai phạm vi namespace khác nhau**.

Namespace là cơ chế tổ chức tài nguyên bên trong **một cluster**. Hiểu namespace `default` và các namespace hệ thống giúp bạn đọc đúng trạng thái cluster, triển khai ứng dụng vào đúng chỗ và tránh thay đổi nhầm thành phần quan trọng. Đây là nội dung của chương **Namespace và metadata**, đồng thời là nền tảng cho việc sử dụng kubectl, quản lý Pod/Deployment/Service, networking, lưu trữ, scheduling, RBAC, autoscaling và xử lý sự cố theo nguyên tắc trạng thái mong muốn.

Sau bài học, bạn sẽ có thể:

- Giải thích vì sao `kubectl get pods` có thể không hiện các Pod hệ thống.
- Nhận diện vai trò của bốn namespace thường có sẵn: `default`, `kube-system`, `kube-public` và `kube-node-lease`.
- Phân biệt **namespace có tên `default`** với **namespace mặc định của context kubeconfig**.
- Phân biệt tài nguyên **namespaced** với tài nguyên **cluster-scoped**.
- Sử dụng các tùy chọn `-n`, `-A` và context để quan sát đúng phạm vi.
- Tạo hai namespace thử nghiệm, chứng minh hai tài nguyên cùng tên có thể cùng tồn tại và dọn dẹp an toàn.
- Nhận diện giới hạn của namespace về cách ly bảo mật, tài nguyên và mạng.

## 1. Namespace giải quyết vấn đề gì?

Một cluster có thể phục vụ nhiều nhóm phát triển, nhiều môi trường hoặc nhiều ứng dụng. Giả sử cả nhóm A và nhóm B đều muốn tạo Deployment tên `web`. Nếu mọi tài nguyên cùng chia sẻ một không gian tên duy nhất, cách đặt tên và phân quyền sẽ nhanh chóng trở nên khó quản lý.

Namespace cung cấp một **phạm vi tên logic** cho nhiều loại tài nguyên:

~~~text
Cluster Kubernetes
├── namespace: team-a
│   ├── Deployment/web
│   ├── Service/web
│   └── ConfigMap/web-config
├── namespace: team-b
│   ├── Deployment/web
│   ├── Service/web
│   └── ConfigMap/web-config
└── namespace: kube-system
    └── Các tài nguyên hạ tầng, tùy bản phân phối
~~~

Ở đây, `Deployment/web` trong `team-a` và `Deployment/web` trong `team-b` là **hai đối tượng khác nhau**, vì danh tính của tài nguyên namespaced gồm cả namespace. Tuy nhiên, hai đối tượng vẫn chia sẻ tài nguyên nền của cùng một cluster như node, API server và đôi khi cả hệ thống mạng hoặc lưu trữ.

Namespace thường được dùng để:

| Nhu cầu | Namespace hỗ trợ như thế nào? | Điều cần thiết thêm |
| --- | --- | --- |
| Nhóm tài nguyên của ứng dụng | Tập hợp Pod, Service, ConfigMap, Secret, PVC cùng một phạm vi | Quy ước tên, nhãn và quy trình triển khai |
| Cho phép trùng tên trong các nhóm | Mỗi namespace có phạm vi tên riêng cho tài nguyên namespaced | Tên vẫn phải duy nhất trong cùng namespace và cùng loại tài nguyên |
| Phân quyền theo nhóm | Role và RoleBinding có thể giới hạn quyền trong namespace | Cấu hình RBAC hoặc cơ chế ủy quyền phù hợp |
| Quản lý ngân sách tài nguyên | ResourceQuota và LimitRange áp dụng theo namespace | Chính sách quota/limit do quản trị viên thiết lập |
| Phân đoạn lưu lượng | NetworkPolicy có thể điều khiển ingress/egress theo Pod/namespace | CNI hỗ trợ thực thi NetworkPolicy; cấu hình policy thực tế |
| Dọn môi trường thử nghiệm | Có thể xóa một namespace để xóa nhiều tài nguyên namespaced | Kiểm tra dữ liệu, finalizer và tác động trước khi xóa |

**Namespace tự nó không phải một ranh giới bảo mật hoàn chỉnh.** Tạo namespace không tự sinh NetworkPolicy chặn kết nối, không cấp quota, không cô lập node hoặc tạo cluster riêng. Hiệu quả cách ly còn phụ thuộc RBAC, Pod Security Admission, mạng, quota, scheduling và các chính sách quản trị khác.

### 1.1. Namespace là đối tượng cluster-scoped

Một điểm dễ nhầm: **đối tượng Namespace không nằm bên trong namespace nào cả**. Namespace là tài nguyên có phạm vi toàn cluster, được tạo và liệt kê ở cấp cluster.

~~~bash
kubectl get namespaces
kubectl get namespace default
kubectl describe namespace default
~~~

Không cần `-n default` khi lấy chính đối tượng `Namespace/default`, vì Namespace là tài nguyên **cluster-scoped**. Cờ namespace có ý nghĩa với nhiều tài nguyên thuộc namespace như Pod, Deployment, Service, ConfigMap và Secret.

Một Namespace thường có cấu trúc cơ bản:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-demo
  labels:
    owner: learning-team
spec: {}
~~~

Đây là ví dụ khai báo namespace mới, **không phải tài liệu mô tả namespace hệ thống có sẵn**. API server cấp danh tính và metadata bổ sung khi tạo. Các label có thể dùng để phân loại hoặc lựa chọn namespace trong policy; bản thân label `owner: learning-team` không cấp quyền và không thực thi cách ly.

## 2. Bốn namespace thường có sẵn khi cluster hoạt động

Kubernetes khởi tạo một số namespace chuẩn. Trong cluster thông thường, có thể gặp bốn tên:

| Namespace | Mục đích chính | Ví dụ tài nguyên có thể gặp | Cách ứng xử khi vận hành |
| --- | --- | --- | --- |
| `default` | Phạm vi mặc định cho tài nguyên namespaced khi client không chỉ định namespace khác | Pod/Service ứng dụng do người dùng triển khai; Service `kubernetes` | Có thể dùng cho học tập, nhưng môi trường thực tế nên có quy ước namespace ứng dụng rõ ràng |
| `kube-system` | Chứa các tài nguyên phục vụ vận hành hệ thống Kubernetes | DNS cluster, thành phần CNI, add-on, thành phần control plane trên một số bản phân phối | Chủ yếu quan sát; chỉ sửa theo quy trình quản trị cluster |
| `kube-public` | Phạm vi dành cho thông tin có chủ đích công bố rộng trong cluster | Có thể có ConfigMap `cluster-info` phục vụ bootstrap trên một số cluster | Không giả định dữ liệu trong đó luôn công khai hoặc an toàn để đăng bí mật |
| `kube-node-lease` | Chứa Lease của các node để hỗ trợ cập nhật heartbeat hiệu quả | Tài nguyên `Lease` có tên tương ứng với node | Tránh chỉnh sửa; dùng để hỗ trợ quan sát tình trạng node khi có quyền |

Các namespace này có thể tồn tại ngay cả khi chưa triển khai ứng dụng. **Số lượng Pod, ConfigMap hoặc Lease cụ thể không cố định**: cluster do cloud provider quản lý, cluster kubeadm, k3s, kind hay bản phân phối khác nhau có thể sắp xếp add-on không giống nhau.

Kiểm tra thực tế:

~~~bash
kubectl get namespaces
kubectl get namespaces --show-labels
kubectl get pods -A
~~~

Ví dụ đầu ra **minh họa**, không phải kết quả của cluster đang dùng:

~~~text
NAME               STATUS   AGE
default            Active   21d
kube-node-lease    Active   21d
kube-public        Active   21d
kube-system        Active   21d
~~~

Nếu cluster có thêm namespace do nhà cung cấp, đội vận hành hoặc người dùng tạo, điều đó bình thường. Không suy luận rằng một namespace lạ là không hợp lệ chỉ vì nó không nằm trong bốn tên chuẩn.

### 2.1. Minh họa mối quan hệ giữa cluster và namespace

~~~mermaid
flowchart TB
    C["Một Kubernetes cluster"] --> D["Namespace default"]
    C --> S["Namespace kube-system"]
    C --> P["Namespace kube-public"]
    C --> L["Namespace kube-node-lease"]
    C --> A["Namespace ứng dụng: team-a"]
    D --> D1["Pod / Service mặc định"]
    S --> S1["Các add-on hệ thống"]
    P --> P1["Thông tin chia sẻ khi được cấu hình"]
    L --> L1["Lease của node"]
    A --> A1["Deployment / Service / PVC của team-a"]
~~~

Sơ đồ cho thấy namespace là **phân vùng logic bên trong cùng cluster**. Nó không khẳng định các Pod ở hai namespace chạy trên node vật lý khác nhau.

## 3. Namespace `default`: mặc định của hệ thống và mặc định của client

Cụm từ “namespace mặc định” có **hai ý nghĩa liên quan nhưng không đồng nhất**:

1. **Namespace mang tên `default`**: một đối tượng Namespace tồn tại trong cluster.
2. **Namespace được chọn mặc định trong kubeconfig context**: giá trị client dùng khi chạy lệnh có phạm vi namespace mà không ghi `-n`.

Nếu context không khai báo namespace, `kubectl` thường chọn **namespace có tên `default`**. Nhưng khi context được cấu hình `namespace: team-a`, lệnh `kubectl get pods` sẽ xem Pod trong `team-a`, **không** xem `default`.

### 3.1. Xác định context và namespace đang chọn

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify -o jsonpath='{.contexts[0].context.namespace}'
~~~

Lệnh JSONPath cuối có thể in **chuỗi rỗng** nếu context không khai báo namespace. Với tài nguyên namespaced, khi không có lựa chọn khác, `kubectl` sẽ dùng tên `default`.

Giả sử context hiện tại mang namespace `team-a`:

| Câu lệnh | Phạm vi thực tế |
| --- | --- |
| `kubectl get pods` | Pod ở `team-a` |
| `kubectl -n default get pods` | Pod ở `default` |
| `kubectl --namespace=kube-system get pods` | Pod ở `kube-system`, nếu có quyền |
| `kubectl get pods -A` | Pod ở mọi namespace mà quyền đọc cho phép |
| `kubectl get namespaces` | Danh sách Namespace của cluster, không phụ thuộc namespace context |
| `kubectl get nodes` | Node của cluster; Node không nằm trong namespace |

`-n` hoặc `--namespace` chỉ chọn namespace **cho lần thực thi lệnh đó**. Cờ `-A` hoặc `--all-namespaces` yêu cầu truy vấn trên tất cả namespace đối với loại tài nguyên hỗ trợ; cần quyền phù hợp và không có nghĩa bạn đã chuyển current-context.

Lệnh xem nhanh:

~~~bash
kubectl get pods
kubectl get pods -n default
kubectl get pods -n kube-system
kubectl get pods -A -o wide
~~~

Nếu không có quyền đọc `kube-system`, bạn có thể nhận `Forbidden`. Điều đó là **giới hạn RBAC**, không nhất thiết là lỗi hạ tầng.

### 3.2. Vì sao lệnh không ghi namespace dễ gây hiểu lầm?

Giả sử một kỹ sư vừa dùng:

~~~bash
kubectl config set-context --current --namespace=team-a
~~~

Từ thời điểm này, `kubectl get deployments` sẽ tìm trong `team-a` theo mặc định. Người khác vẫn chạy cùng câu lệnh nhưng context mặc định là `default` có thể thấy kết quả khác. Do đó:

- Khi giám sát hoặc xử lý sự cố, hãy **ghi rõ `-n`** để bản ghi lệnh có ý nghĩa độc lập với cấu hình cá nhân.
- Khi tìm workload không thấy, kiểm tra `current-context`, namespace hiện tại và có cần `-A` hay không.
- Trong pipeline triển khai, chỉ định cluster/context và namespace tường minh, tránh phụ thuộc cấu hình còn sót của phiên làm việc trước.

**Không nhầm namespace với cluster.** `kubectl -n production get pods` có thể truy vấn namespace tên `production` trên cluster staging nếu context hiện tại đang trỏ staging. Cờ `-n` không chuyển cluster.

### 3.3. Namespace trong manifest

Tài nguyên namespaced có thể ghi rõ `metadata.namespace`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: team-a
data:
  mode: test
~~~

Trong trường hợp này, manifest đã chỉ định namespace `team-a`. Khi dùng cờ `-n` mâu thuẫn với namespace khai báo trong manifest, lệnh Kubernetes có thể báo lỗi không khớp tùy thao tác; hãy thống nhất trước khi apply. Tránh dựa vào context ngầm định để quyết định nơi ghi tài nguyên khi triển khai production.

Ngược lại, **manifest của chính đối tượng Namespace** không nên có `metadata.namespace`; nó là tài nguyên toàn cluster.

### 3.4. Service và ServiceAccount trong default

Nhiều cluster có Service `kubernetes` trong namespace `default`, cung cấp một đầu mối để workload trong cluster truy cập Kubernetes API. Khi DNS được thiết lập theo thông lệ, tên `kubernetes.default.svc` phân giải tới Service này. Đây **không phải** ứng dụng nghiệp vụ người dùng tự triển khai.

Mỗi namespace thường có một ServiceAccount tên `default` (do cơ chế điều khiển liên quan tạo). **ServiceAccount `default` không phải Namespace `default`**: ví dụ, `default` ServiceAccount trong `team-a` là tài nguyên khác `default` ServiceAccount trong `team-b`. Việc dùng ServiceAccount `default` cũng không đồng nghĩa có quyền quản trị cluster; quyền vẫn phụ thuộc RBAC và các chính sách xác thực/ủy quyền.

## 4. Namespace `kube-system`: thành phần vận hành cluster

`kube-system` dành cho các tài nguyên phục vụ hệ thống Kubernetes. Tùy bản phân phối, tại đây có thể xuất hiện:

- **CoreDNS** hoặc thành phần DNS cluster: phân giải tên Service cho Pod.
- Thành phần **CNI** hoặc tác nhân mạng chạy dưới dạng DaemonSet/Deployment: cung cấp kết nối mạng Pod.
- **kube-proxy** trên cluster sử dụng nó, hoặc dataplane thay thế: hiện thực đường đi lưu lượng Service.
- Các **add-on** như Metrics Server, controller quản lý lưu trữ, plugin cloud hoặc thành phần quan sát, nếu được cài.
- Một số **static Pod** của control plane trên cluster kiểu kubeadm; cluster được quản lý có thể không hiển thị chúng ở đây cho người dùng.

Quan sát:

~~~bash
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get deployments
kubectl -n kube-system get daemonsets
kubectl -n kube-system get services
kubectl -n kube-system get events --sort-by=.lastTimestamp
~~~

Các lệnh là **đọc trạng thái**. Không nên tự ý xóa, scale hoặc sửa Deployment/DaemonSet trong `kube-system` khi chưa xác định đúng thành phần và cơ chế quản lý (GitOps, Helm, operator, nhà cung cấp cloud...). Một thay đổi tưởng như nhỏ có thể ảnh hưởng kết nối mạng, DNS hoặc chức năng điều khiển của toàn cluster.

### 4.1. Vai trò của kube-system khi DNS hoặc mạng gặp lỗi

Giả sử Pod ứng dụng `Running` nhưng không phân giải được tên `orders.team-a.svc`. Một hướng kiểm tra hợp lý là:

1. Đọc `/etc/resolv.conf` trong Pod và kiểm tra query DNS từ bên trong Pod.
2. Kiểm tra Service DNS/EndpointSlice có khớp với hệ thống DNS đang dùng.
3. Khi được cấp quyền, đọc tình trạng Pod DNS trong `kube-system` và sự kiện/log liên quan.
4. Kiểm tra NetworkPolicy, CNI hoặc data plane nếu DNS server hoạt động nhưng lưu lượng không tới được.

Không giả định tên Pod DNS luôn là `coredns-*` hoặc Service DNS luôn là `kube-dns` trên mọi bản phân phối. Cần quan sát **kiến trúc thực tế**.

### 4.2. “Pod hệ thống” không đồng nghĩa “node control plane”

Pod trong `kube-system` có thể được scheduler đặt trên worker node, control-plane node hoặc node chuyên dụng tùy taint, affinity và bản phân phối. Ngược lại, kubelet và container runtime là tiến trình trên node, không nhất thiết xuất hiện dưới dạng Pod trong `kube-system`.

Vì vậy, không nên suy từ namespace để kết luận tài nguyên đang chạy ở node nào. Để xác minh, dùng:

~~~bash
kubectl -n kube-system get pods -o wide
kubectl get nodes -o wide
~~~

## 5. Namespace `kube-public`: nơi chia sẻ thông tin có chủ đích

`kube-public` được thiết kế cho một số tài nguyên có thể cần được truy cập rộng trong cluster. Trên một số cluster sử dụng cơ chế bootstrap với kubeadm, nó có thể chứa ConfigMap `cluster-info` để hỗ trợ discovery.

~~~bash
kubectl -n kube-public get configmaps
kubectl -n kube-public get configmap cluster-info
~~~

Lệnh thứ hai có thể trả `NotFound` nếu cluster không dùng ConfigMap này, hoặc `Forbidden` khi danh tính không có quyền đọc. Cả hai **không tự động là lỗi cluster**.

**Không hiểu tên “public” là quyền công khai tuyệt đối.** Khả năng đọc một tài nguyên phụ thuộc RBAC và cấu hình cụ thể của cluster. Ngay cả khi một ConfigMap được phép đọc rộng, không nên lưu token, private key, thông tin đăng nhập hay dữ liệu bí mật ở đó. Secret cũng không tự trở nên an toàn chỉ vì nằm trong một namespace tên khác; phải quản trị quyền và vòng đời bí mật phù hợp.

Khi kiểm tra namespace này, mục tiêu là hiểu tài nguyên dùng để chia sẻ thông tin gì và ai được phép đọc, **không phải tìm nơi triển khai ứng dụng mặc định**.

## 6. Namespace `kube-node-lease`: heartbeat của node

Kubernetes sử dụng đối tượng **Lease** trong API group `coordination.k8s.io` để hỗ trợ cơ chế heartbeat hiệu quả của node. Trong một cluster điển hình, mỗi node sẽ cập nhật một Lease mang tên tương ứng trong namespace `kube-node-lease`. Cơ chế này giảm tải so với việc liên tục cập nhật toàn bộ đối tượng Node chỉ để thông báo còn sống.

Quan sát khi có quyền:

~~~bash
kubectl -n kube-node-lease get leases
kubectl -n kube-node-lease describe lease NODE_NAME
kubectl get nodes
~~~

Thay `NODE_NAME` bằng tên node thực tế. Có thể thấy thông tin như `holderIdentity` và `renewTime` trong `spec` của Lease.

### 6.1. Lease nói được gì và chưa nói được gì?

| Quan sát | Cách hiểu |
| --- | --- |
| Lease được gia hạn gần đây | Có tín hiệu heartbeat từ thành phần phụ trách node, thường là kubelet |
| `renewTime` quá cũ | Nên kiểm tra node, đường kết nối API, kubelet và tình trạng cluster |
| Node báo `Ready` | Node controller ghi nhận điều kiện sẵn sàng tại thời điểm quan sát |
| Không có quyền đọc Lease | Không thể kết luận node lỗi chỉ vì `Forbidden` |

**Lease không phải chứng minh duy nhất về sức khỏe node.** Để chẩn đoán, còn cần Node Conditions, Pod events, khả năng lập lịch, CNI, CPU/memory và log node phù hợp. Các giá trị thời gian có thể bị ảnh hưởng bởi thời gian hệ thống và độ trễ; việc cập nhật Lease là một tín hiệu trong cơ chế theo dõi node.

Không sửa hoặc xóa Lease để thử “node có tự phục hồi không”: điều đó can thiệp cơ chế heartbeat và có thể tạo tín hiệu tình trạng node sai lệch.

## 7. Tài nguyên nào thuộc namespace, tài nguyên nào ở toàn cluster?

Một namespace **không chứa mọi đối tượng Kubernetes**. Một số loại có phạm vi cluster, vì chúng đại diện tài nguyên chung hoặc đơn vị tổ chức toàn cluster.

| Loại tài nguyên | Phạm vi | Ví dụ lệnh |
| --- | --- | --- |
| Pod | Namespaced | `kubectl -n team-a get pods` |
| Deployment / StatefulSet / DaemonSet | Namespaced | `kubectl -n team-a get deployments` |
| Service / Ingress / ConfigMap / Secret | Namespaced | `kubectl -n team-a get services` |
| PersistentVolumeClaim (PVC) | Namespaced | `kubectl -n team-a get pvc` |
| ServiceAccount / Role / RoleBinding | Namespaced | `kubectl -n team-a get serviceaccounts` |
| HorizontalPodAutoscaler (HPA) | Namespaced | `kubectl -n team-a get hpa` |
| NetworkPolicy / ResourceQuota / LimitRange | Namespaced | `kubectl -n team-a get networkpolicies` |
| Node / Namespace | Cluster-scoped | `kubectl get nodes`, `kubectl get namespaces` |
| PersistentVolume (PV) / StorageClass | Cluster-scoped | `kubectl get pv`, `kubectl get storageclass` |
| ClusterRole / ClusterRoleBinding | Cluster-scoped | `kubectl get clusterroles` |
| CustomResourceDefinition (CRD) | Cluster-scoped | `kubectl get crds` |

Phạm vi của từng **custom resource** do CRD định nghĩa; một CRD cluster-scoped có thể khai báo các **instance custom resource namespaced hoặc cluster-scoped**. Vì vậy không suy luận phạm vi tài nguyên chỉ từ tên có chữ “Cluster” hay “Namespace”.

Bạn có thể hỏi trực tiếp API discovery về các loại tài nguyên:

~~~bash
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
~~~

Lệnh này lấy thông tin từ API server; nếu RBAC, kết nối hoặc API discovery có sự cố, bạn có thể không nhận được danh sách đầy đủ. Khi sử dụng CRD, hãy quan sát trường `NAMESPACED` thực tế.

### 7.1. Tên tài nguyên chỉ duy nhất trong phạm vi thích hợp

Tạo ConfigMap `app-config` trong `team-a` không ngăn tạo ConfigMap `app-config` trong `team-b`. Nhưng trong cùng `team-a` không thể có **hai ConfigMap cùng tên**, dù chúng có label khác nhau.

Tên Deployment `web` và tên Service `web` có thể cùng tồn tại **trong một namespace** vì đó là hai loại tài nguyên khác nhau. Việc Service chọn Pod nào không do trùng tên với Deployment quyết định, mà thường do `spec.selector` khớp nhãn của Pod.

### 7.2. Quan hệ với networking và lưu trữ

Service `web` trong `team-a` có thể được truy cập bằng dạng tên `web.team-a.svc` từ namespace khác nếu DNS và mạng cho phép. Hậu tố domain đầy đủ thường là `cluster.local`, nhưng có thể được cấu hình khác.

DNS tên Service không biến namespace thành hàng rào mạng. Nếu muốn hạn chế traffic giữa các namespace, cần NetworkPolicy phù hợp và CNI hỗ trợ thực thi; nếu không có chính sách hạn chế, Pod ở hai namespace vẫn có thể liên lạc.

Với lưu trữ, Pod phải dùng PVC **trong namespace của chính nó**. PV là tài nguyên toàn cluster, nhưng PVC là namespaced; không thể tham chiếu trực tiếp PVC ở namespace khác bằng cách chỉ thay một tên trong `claimName`. Cách chia sẻ dữ liệu cần được thiết kế qua hệ thống lưu trữ, access mode và cơ chế riêng.

## 8. Thực hành an toàn: hai namespace có hai ConfigMap cùng tên

Phần lab sử dụng ConfigMap để **không cần tải image, chạy Pod hay tác động tới namespace hệ thống**. Bạn cần `kubectl` kết nối tới cluster thử nghiệm và quyền tạo/xóa Namespace, ConfigMap. Nếu không có quyền tạo Namespace, thực hiện phần đọc và đánh dấu phần ghi là `BLOCKED: RBAC`; không xin quyền cluster-admin chỉ để hoàn thành bài.

### 8.1. Kiểm tra cluster và quyền

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl auth can-i create configmaps --namespace=ns-demo-a
kubectl get namespaces
~~~

Lưu ý kết quả `can-i` đối với namespace chưa tồn tại có thể chỉ là một kiểm tra quyền theo yêu cầu được mô tả; admission policy, quota hoặc ràng buộc khác vẫn có thể từ chối thao tác khi tạo thực tế.

**Chỉ tiếp tục nếu** context là cluster thử nghiệm được bạn phép sử dụng, hai tên `ns-demo-a` và `ns-demo-b` chưa tồn tại và bạn có quyền tạo/xóa tài nguyên cần thiết.

### 8.2. Tạo hai namespace

~~~bash
kubectl create namespace ns-demo-a
kubectl create namespace ns-demo-b
kubectl get namespaces
~~~

Kỳ vọng cả hai Namespace ở trạng thái `Active`. Kiểm tra metadata:

~~~bash
kubectl get namespace ns-demo-a -o yaml
kubectl describe namespace ns-demo-b
~~~

Nếu tạo namespace không thành công, đọc thông báo `Forbidden`, `AlreadyExists` hoặc admission error; không xóa namespace có sẵn của người khác để vượt qua lỗi trùng tên.

### 8.3. Tạo ConfigMap trùng tên ở hai namespace

~~~bash
kubectl -n ns-demo-a create configmap app-config --from-literal=owner=team-a
kubectl -n ns-demo-b create configmap app-config --from-literal=owner=team-b
kubectl -n ns-demo-a get configmap app-config -o yaml
kubectl -n ns-demo-b get configmap app-config -o yaml
~~~

Kỳ vọng:

- Hai ConfigMap đều tên `app-config`, nhưng `metadata.namespace` lần lượt là `ns-demo-a` và `ns-demo-b`.
- Trường `data.owner` lần lượt là `team-a` và `team-b`.
- Không có xung đột tên giữa hai namespace.

Để chứng minh việc chọn namespace thay đổi kết quả đọc:

~~~bash
kubectl -n ns-demo-a get configmap app-config -o jsonpath='{.data.owner}'
kubectl -n ns-demo-b get configmap app-config -o jsonpath='{.data.owner}'
kubectl -n default get configmap app-config
~~~

Lệnh thứ ba có thể báo `NotFound` nếu namespace `default` không có ConfigMap tên đó. Đây là **kết quả hợp lý**, không phải lỗi tạo ConfigMap: tài nguyên nằm ở hai namespace thử nghiệm. Nếu namespace `default` đã có một ConfigMap cùng tên từ trước, kết quả sẽ khác; điều đó không ảnh hưởng hai tài nguyên trong lab.

### 8.4. Quan sát từ nhiều namespace

~~~bash
kubectl get configmaps -A
kubectl get namespaces --show-labels
kubectl config current-context
kubectl config get-contexts
~~~

Vì `-A` yêu cầu quyền liệt kê ConfigMap ở phạm vi rộng, nếu lệnh này nhận `Forbidden`, dùng hai lệnh `-n ns-demo-a` và `-n ns-demo-b` thay thế. Hạn chế RBAC ở namespace không phủ nhận kết quả tạo và đọc riêng ở từng namespace.

Không cần dùng `kubectl config set-context --current` trong bài lab, vì thao tác này sẽ thay namespace mặc định được lưu vào kubeconfig và có thể ảnh hưởng lệnh tiếp theo. Cờ `-n` đủ để chứng minh cách chọn namespace mà không đổi cấu hình người dùng.

### 8.5. Dọn dẹp

Sau khi ghi lại kết quả và kiểm tra hai namespace chỉ chứa tài nguyên do bài này tạo:

~~~bash
kubectl -n ns-demo-a get all
kubectl -n ns-demo-a get configmaps
kubectl -n ns-demo-b get all
kubectl -n ns-demo-b get configmaps
kubectl delete namespace ns-demo-a ns-demo-b
~~~

Lệnh xóa Namespace là thao tác **có thể phá hủy nhiều tài nguyên**. `kubectl get all` không liệt kê mọi loại tài nguyên, vì vậy hãy bảo đảm bạn sở hữu hai namespace và biết rõ những gì được tạo trong đó trước khi xóa. Chỉ xóa hai namespace lab do bạn tạo và không có dữ liệu cần giữ.

Nếu một namespace vẫn ở trạng thái `Terminating`, đừng vội loại bỏ finalizer bằng tay. Hãy xem điều kiện của namespace và nguyên nhân cleanup bị chặn (ví dụ tài nguyên còn finalizer hoặc APIService không khả dụng), rồi xử lý đúng controller chịu trách nhiệm.

## 9. Namespace không tự tạo ra cách ly hoàn chỉnh

Những namespace có tên `dev`, `test`, `prod` không đồng nghĩa cluster đã có ba môi trường độc lập. Chúng vẫn có thể dùng chung node, CNI, hệ thống lưu trữ, control plane và một số phụ thuộc.

### 9.1. RBAC: danh tính và quyền là riêng

Namespace giúp giới hạn phạm vi của **Role** và **RoleBinding**, nhưng người dùng có thể được trao quyền ở nhiều namespace hoặc trên toàn cluster. Ví dụ, một RoleBinding trong `team-a` có thể cấp quyền `get/list` Pod cho một danh tính ở namespace đó, còn ClusterRoleBinding có thể trao quyền rộng hơn tùy policy.

Kiểm tra quyền:

~~~bash
kubectl auth can-i list pods -n default
kubectl auth can-i list pods -n kube-system
kubectl auth can-i create deployments -n ns-demo-a
~~~

Kết quả khác nhau theo namespace là bình thường. `-n kube-system` trong lệnh **không làm danh tính có thêm quyền**.

### 9.2. ResourceQuota và LimitRange

Để hạn chế số Pod, CPU, memory hoặc storage một nhóm có thể sử dụng, quản trị viên có thể thiết lập:

- **ResourceQuota:** giới hạn tổng số lượng hoặc tổng mức request/limit của các tài nguyên trong namespace.
- **LimitRange:** quy định mặc định và giới hạn cho các đối tượng như container, Pod hoặc PVC trong namespace, tùy loại.

Quan sát:

~~~bash
kubectl -n default get resourcequota
kubectl -n default get limitrange
kubectl -n kube-system get resourcequota
~~~

Không có ResourceQuota **không** có nghĩa namespace được bảo đảm vô hạn tài nguyên. Cluster vẫn bị giới hạn bởi năng lực node, quota hạ tầng, policy admission và scheduler. Một yêu cầu vượt quota có thể bị API server từ chối, khác với Pod `Pending` do scheduler không đủ tài nguyên.

### 9.3. NetworkPolicy và Pod Security Admission

NetworkPolicy có thể chọn Pod theo label và dùng `namespaceSelector` để diễn đạt nguồn/đích từ các namespace. Việc thực thi thực tế phụ thuộc CNI hỗ trợ policy. **Tạo namespace mới không tự chặn traffic giữa Pod của nó với Pod trong namespace khác**.

Các label namespace còn có thể tham gia cấu hình **Pod Security Admission**, chẳng hạn nhãn `pod-security.kubernetes.io/enforce` với giá trị policy phù hợp. Nhưng chỉ đặt tên namespace là `secure` hoặc `production` không kích hoạt các yêu cầu bảo mật này.

Những namespace hệ thống có thể chứa workload đặc biệt cần quyền truy cập host/network/volume; không áp một policy bảo mật mới lên `kube-system` mà chưa hiểu tác động tới các add-on đang chạy.

## 10. Chẩn đoán sự cố liên quan namespace

Khi triển khai hoặc quan sát thất bại, cần phân biệt lỗi **phạm vi** với lỗi **trạng thái workload**.

| Dấu hiệu | Nguyên nhân có thể | Bước kiểm chứng |
| --- | --- | --- |
| `kubectl get pods` in “No resources found” | Namespace context hiện tại không có Pod | Xem `kubectl config get-contexts`; thử `-n` đúng namespace hoặc `-A` khi được phép |
| `pods "web-..." not found` | Nhầm namespace, tên Pod đã đổi hoặc Pod bị xóa | `kubectl -n TEN_NS get pods -o wide`, Deployment/ReplicaSet liên quan |
| `namespaces "team-a" not found` | Namespace chưa tồn tại, sai tên hoặc sai cluster | `kubectl get namespaces`, `kubectl config current-context` |
| `Forbidden` khi xem `kube-system` | Danh tính không có quyền đọc | `kubectl auth can-i list pods -n kube-system` và quy trình RBAC |
| Deployment có Pod nhưng Service không truy cập được | Service/Pod sai namespace, selector hoặc readiness/network | Kiểm tra `metadata.namespace`, Service selector, EndpointSlice, DNS và NetworkPolicy |
| Pod không thấy PVC | PVC ở namespace khác hoặc không tồn tại | `kubectl -n TEN_NS get pvc`; kiểm tra Pod volume claimName |
| HPA không tìm thấy Deployment | HPA và scale target phải ở namespace phù hợp | Kiểm tra namespace của HPA và Deployment |
| Namespace `Terminating` kéo dài | Tài nguyên/finalizer hoặc điều kiện API discovery/cleanup chưa xong | `kubectl describe namespace TEN_NS`; xử lý controller/CRD liên quan |
| Node không thấy khi dùng `-n` | Node là cluster-scoped, không lọc bằng namespace | `kubectl get nodes`, kiểm tra quyền cluster |

### 10.1. Quy trình bốn câu hỏi

Với bất kỳ lệnh nào có kết quả bất ngờ:

1. **Cluster nào?** `kubectl config current-context` và API endpoint hiện hành có đúng không?
2. **Namespace nào?** Cờ `-n`, trường namespace của context, hay `metadata.namespace` trong manifest?
3. **Tài nguyên namespaced hay cluster-scoped?** Tra `kubectl api-resources`.
4. **Danh tính có quyền hay tài nguyên thực sự lỗi?** Phân biệt `Forbidden`, `NotFound`, `Pending`, `CrashLoopBackOff` và các Events.

Nếu chưa trả lời bốn câu hỏi này, việc xóa Pod, restart Deployment hoặc đổi RBAC có thể khiến vấn đề nghiêm trọng hơn mà không sửa đúng nguyên nhân.

### 10.2. Ví dụ cụ thể: không thấy DNS Pod

Giả sử lệnh:

~~~bash
kubectl get pods
~~~

trả danh sách trống. Không kết luận CoreDNS không chạy. Trước hết hãy thử:

~~~bash
kubectl config get-contexts
kubectl -n kube-system get pods
kubectl -n kube-system get services
~~~

Ngay cả khi không thấy Pod tên `coredns`, cluster vẫn có thể dùng cơ chế DNS khác. Để xác minh **DNS hoạt động**, cần thử phân giải tên Service từ một Pod trong cluster, kiểm tra cấu hình resolver và đường mạng, chứ không chỉ tìm một tên Pod cố định.

## 11. Vận hành an toàn với các namespace hệ thống

Các namespace chuẩn được hệ thống sử dụng để duy trì chức năng quan trọng. Một số thói quen nên áp dụng:

1. **Quan sát trước khi thay đổi:** xác nhận context, namespace, loại tài nguyên, owner/reference, nhãn và cơ chế quản lý workload.
2. **Dùng `-n` tường minh trong lệnh nhạy cảm:** ví dụ `kubectl -n team-a rollout status deployment/web` để tránh phụ thuộc context mặc định.
3. **Không xóa namespace hệ thống:** `default`, `kube-system`, `kube-public` và `kube-node-lease` không phải namespace thử nghiệm để làm sạch.
4. **Không sử dụng kube-system để đặt ứng dụng nghiệp vụ tùy tiện:** quản trị hạ tầng và vòng đời ứng dụng nên được tổ chức theo chính sách của đội.
5. **Không tự ý sửa quyền, quota, policy hoặc add-on hệ thống:** thay đổi NetworkPolicy, Pod Security hay Deployment DNS có thể tác động toàn cluster.
6. **Không chứa Secret nhạy cảm ở nơi được đọc rộng:** đặc biệt với thông tin dự định đưa vào `kube-public`.
7. **Lưu ý tự động hóa:** thiết lập namespace và context rõ ràng trong CI/CD; xác minh trước `apply`, `delete`, `scale`, `rollout restart`.

Các cảnh báo trên gắn với thao tác thật: xóa namespace có thể kéo theo xóa PVC và khiến backend storage dọn volume theo reclaim policy; xóa Pod DNS có thể gây gián đoạn phân giải; chỉnh Lease có thể làm sai tín hiệu heartbeat node. Vì thế ví dụ trong bài dùng namespace lab riêng và chỉ **đọc** namespace hệ thống.

## 12. Bài tập vận dụng

1. Cluster có Pod `api` trong namespace `payments`. Vì sao `kubectl get pods` có thể không thấy Pod đó? Hãy viết hai lệnh kiểm chứng.
2. Một context có namespace mặc định `dev`. Lệnh `kubectl -n kube-system get pods` truy vấn namespace nào và có sửa kubeconfig không?
3. Vì sao có thể tạo hai ConfigMap tên `app-config` ở hai namespace khác nhau, nhưng không thể tạo hai ConfigMap cùng tên trong cùng namespace?
4. Hãy nêu vai trò chính của `default`, `kube-system`, `kube-public` và `kube-node-lease`. Vì sao không nên coi cấu trúc Pod bên trong từng namespace là cố định ở mọi bản phân phối?
5. Một Pod ở `team-a` tham chiếu PVC `shared-data` chỉ có trong `team-b`. Vì sao Pod có thể không mount được volume? Có thể khắc phục bằng cách thêm namespace vào `claimName` không?
6. Người vận hành nhận `Forbidden` khi xem Pod trong `kube-system` nhưng xem Pod trong `default` được. Điều đó chứng minh thành phần hệ thống đang lỗi không? Cần kiểm tra lớp nào?
7. Nếu tạo namespace `secure`, có mặc định chặn mọi kết nối Pod từ namespace khác không? Cần cơ chế gì để áp chính sách mạng?
8. Tại sao `kubectl get nodes -n kube-system` không phải cách lọc “node của kube-system”?
9. Thử nghiệm xóa Pod trong namespace lab hoàn tất, nhưng muốn xóa namespace lab thì nó bị `Terminating`. Bạn cần quan sát điều gì trước khi can thiệp finalizer?
10. Sự khác nhau giữa tài nguyên `Namespace` và trường `metadata.namespace` trên một Deployment là gì?

### Đáp án gợi ý

- **Câu 1:** context có thể đang chọn `default` hoặc namespace khác; dùng `kubectl -n payments get pods` và `kubectl config get-contexts`, hoặc `kubectl get pods -A` nếu được phép.
- **Câu 2:** truy vấn `kube-system` cho một lệnh; không thay đổi context được lưu.
- **Câu 3:** tên duy nhất trong cùng loại tài nguyên và namespace; hai namespace là hai phạm vi tên độc lập.
- **Câu 4:** `default` là namespace dự phòng khi không chọn khác; `kube-system` dành cho hệ thống; `kube-public` cho thông tin được chia sẻ theo cấu hình; `kube-node-lease` chứa Lease heartbeat node. Add-on và cách triển khai khác nhau theo cluster.
- **Câu 5:** Pod chỉ tham chiếu PVC trong cùng namespace; `claimName` không có trường namespace để trỏ PVC ở namespace khác.
- **Câu 6:** chưa; `Forbidden` là kiểm tra ủy quyền/RBAC. Không kết luận trạng thái Pod từ quyền đọc bị từ chối.
- **Câu 7:** không; cần NetworkPolicy và CNI thực thi, cùng các quy tắc ingress/egress được cấu hình.
- **Câu 8:** Node là cluster-scoped, không thuộc một namespace.
- **Câu 9:** xem `describe namespace`, tài nguyên còn tồn tại, finalizer và tình trạng API discovery/controller; tránh bỏ finalizer thủ công khi chưa hiểu tác động.
- **Câu 10:** `Namespace` là đối tượng cluster-scoped định nghĩa phạm vi; `metadata.namespace` là trường chọn phạm vi chứa một tài nguyên namespaced.

## 13. Checklist kiểm tra khi nhận cluster mới

| Điều cần kiểm chứng | Lệnh gợi ý | Kết quả cần hiểu |
| --- | --- | --- |
| Cluster/context đang sử dụng | `kubectl config current-context` | Đúng môi trường cần thao tác |
| Namespace mặc định của context | `kubectl config get-contexts` | Có namespace rõ ràng hay fallback `default` |
| Danh sách namespace | `kubectl get ns` | Bốn namespace chuẩn và các namespace ứng dụng |
| Workload ở default | `kubectl -n default get pods` | Có thể trống; không kết luận cluster trống |
| Thành phần hệ thống | `kubectl -n kube-system get pods -o wide` | Tình trạng add-on; RBAC có thể giới hạn |
| Thông tin công bố rộng | `kubectl -n kube-public get configmaps` | Tùy cluster, không mặc định có `cluster-info` |
| Node heartbeat | `kubectl -n kube-node-lease get leases` | Quan sát Lease nếu có quyền |
| Loại tài nguyên namespaced | `kubectl api-resources --namespaced=true` | Không nhầm với tài nguyên toàn cluster |
| Phân quyền theo namespace | `kubectl auth can-i list pods -n TEN_NS` | Có quyền thao tác trong namespace đích |
| Khả năng cách ly | Kiểm tra RBAC, quota, NetworkPolicy, Pod Security | Namespace không tự áp chính sách |

## Ghi nhớ

**`default`, `kube-system`, `kube-public` và `kube-node-lease` là những namespace chuẩn có vai trò khác nhau trong cùng Kubernetes cluster.** `default` là namespace thường được sử dụng khi client không chỉ định namespace, nhưng context kubeconfig có thể chọn một namespace khác làm mặc định. `kube-system` phục vụ hạ tầng Kubernetes; `kube-public` dành cho thông tin chia sẻ theo cấu hình; `kube-node-lease` lưu Lease hỗ trợ heartbeat của node. Namespace tổ chức tài nguyên namespaced và có thể kết hợp RBAC, quota, NetworkPolicy, Pod Security để phân quyền và áp chính sách. Khi vận hành, hãy luôn **xác định đúng cluster, namespace, phạm vi tài nguyên và quyền truy cập**, đọc trạng thái hệ thống theo namespace cụ thể và chỉ thực hành thay đổi trong môi trường được phép.
