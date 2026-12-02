# Không tải được image do đường dẫn, phiên bản, mạng hoặc quyền registry

Khi Kubernetes tạo Pod, kubelet yêu cầu container runtime tải image trước khi khởi động container. Nếu image reference sai, tag hoặc digest không tồn tại, node không kết nối được registry, chứng chỉ TLS không hợp lệ hoặc thông tin xác thực không có quyền đọc repository, container sẽ không thể khởi động. Pod thường xuất hiện với trạng thái `ErrImagePull` rồi chuyển sang `ImagePullBackOff` khi kubelet tiếp tục thử lại theo backoff.

Đây là sự cố ở bước chuẩn bị image trên node. Nó khác với trường hợp container đã khởi động nhưng ứng dụng lỗi, ví dụ `CrashLoopBackOff`, hoặc Pod chưa được scheduler chọn node do thiếu tài nguyên. Phân biệt đúng giai đoạn giúp khoanh vùng nguyên nhân nhanh hơn.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, workload có thể được tạo bởi Deployment, StatefulSet, DaemonSet, Job, CronJob hoặc Operator. Tất cả đều phụ thuộc vào khả năng lấy đúng image trên node được chọn. Bài này trình bày cách lần theo luồng image pull, phân loại lỗi theo event, kiểm tra reference, registry, mạng và quyền truy cập, sau đó xác minh workload hoạt động trở lại.

## 1. Luồng tải image trong Kubernetes

Khi một Pod được tạo, luồng cơ bản diễn ra như sau:

1. API server lưu Pod object.
2. Scheduler chọn node phù hợp và gán Pod vào node đó.
3. Kubelet trên node đọc Pod spec và xác định các container cần chạy.
4. Kubelet yêu cầu container runtime qua Container Runtime Interface (CRI) lấy image.
5. Runtime phân giải registry/repository/tag hoặc digest, xác thực với registry và tải manifest cùng các layer cần thiết.
6. Runtime kiểm tra, giải nén layer và chuẩn bị image.
7. Kubelet yêu cầu runtime tạo container, sau đó startup/readiness/liveness probe có thể bắt đầu theo cấu hình.

~~~mermaid
flowchart TD
    A["Pod được tạo"] --> B["Scheduler chọn node"]
    B --> C["Kubelet đọc Pod spec"]
    C --> D["CRI: yêu cầu pull image"]
    D --> E["Resolve registry / repository / tag"]
    E --> F["DNS, network, TLS"]
    F --> G["Authenticate và authorize"]
    G --> H["Tải manifest và image layers"]
    H --> I["Unpack image"]
    I --> J["Tạo container"]
    J --> K["Startup / readiness"]
    E --> X["Pull failure"]
    F --> X
    G --> X
    H --> X
    X --> Y["ErrImagePull / ImagePullBackOff"]
~~~

Image pull thường do container runtime trên node thực hiện. Vì vậy, kết nối cần kiểm tra là đường đi từ node tới registry và các endpoint phụ trợ, không chỉ kết nối từ bên trong container ứng dụng. NetworkPolicy áp dụng cho traffic của Pod thường không kiểm soát trực tiếp lưu lượng pull của runtime trên host; tuy nhiên firewall, host network policy, proxy, route và egress policy ở tầng node hoặc cloud vẫn có thể chặn.

## 2. Nhận diện trạng thái và thông báo lỗi

`ImagePullBackOff` mô tả trạng thái kubelet đang trì hoãn lần pull tiếp theo sau một lần thất bại. Nó không phải nguyên nhân gốc. Cần xem message trong Pod Events để biết registry trả lỗi gì.

| Trạng thái / event | Ý nghĩa thường gặp | Hướng kiểm tra |
|---|---|---|
| `ErrImagePull` | Lần pull vừa thất bại | Đọc message gốc trong Events |
| `ImagePullBackOff` | Kubelet đang chờ trước lần thử lại | Sửa nguyên nhân gốc; theo dõi lần retry tiếp |
| `InvalidImageName` | Image reference sai cú pháp hoặc không hợp lệ | Kiểm tra registry, repository, tag/digest |
| `ErrImageNeverPull` | Policy `Never` nhưng image không có sẵn trên node | Kiểm tra image cache hoặc đổi policy theo thiết kế |
| `FailedToRetrieveImagePullSecret` | Kubelet không lấy được Secret được tham chiếu | Kiểm tra tên Secret và namespace |
| `Failed` với `unauthorized` | Credential thiếu/sai hoặc không được chấp nhận | Kiểm tra auth và credential provider |
| `denied` / `forbidden` | Identity không có quyền pull repository | Kiểm tra repository scope và IAM/RBAC registry |
| `manifest unknown` / `not found` | Repository, tag hoặc digest không tồn tại | Kiểm tra chính xác image reference |
| `no matching manifest` | Registry không có image variant cho OS/architecture của node | Kiểm tra manifest list và node platform |
| `x509: certificate...` | Runtime không tin chứng chỉ registry hoặc hostname không khớp | Kiểm tra CA và cấu hình TLS trên node |
| `i/o timeout`, `no such host`, `connection refused` | DNS, route, firewall, proxy hoặc registry endpoint lỗi | Kiểm tra mạng từ node |
| `429 Too Many Requests` | Registry áp dụng rate limit | Kiểm tra quota, auth và pull-through cache |

### Lấy bằng chứng đầu tiên

Xác định Pod, namespace, node và container có lỗi:

~~~bash
kubectl get pods -n shop -o wide
kubectl describe pod <pod-name> -n shop
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
~~~

Trong phần `Events` của `describe`, tìm các dòng `Pulling`, `Failed`, `BackOff` hoặc `FailedToRetrieveImagePullSecret`. Message ở đây thường cho biết registry host, repository, HTTP status hoặc lỗi mạng.

Lấy image reference của cả container chính và init container:

~~~bash
kubectl get pod <pod-name> -n shop -o jsonpath='{.spec.containers[*].image}'
kubectl get pod <pod-name> -n shop -o jsonpath='{.spec.initContainers[*].image}'
~~~

Nếu Pod do Deployment, StatefulSet, DaemonSet hoặc Job tạo, kiểm tra cả Pod template của workload. Sửa trực tiếp Pod do controller quản lý thường không phải thay đổi bền vững vì controller sẽ tạo lại Pod theo template.

### Phân biệt lỗi pull với lỗi sau khi pull

- `Pending` cùng `FailedScheduling`: scheduler chưa tìm được node phù hợp; xử lý resource, affinity, taint, quota hoặc capacity.
- `ErrImagePull` / `ImagePullBackOff`: runtime không lấy được image.
- `CreateContainerConfigError`: thường liên quan cấu hình container, Secret hoặc ConfigMap cần thiết.
- `CrashLoopBackOff`: container đã được tạo/chạy nhưng process thoát lặp lại.
- `Running` nhưng `NotReady`: ứng dụng hoặc readiness probe chưa đạt.

Không thay đổi registry credential để xử lý `FailedScheduling`, và không tăng CPU/memory chỉ vì thấy Pod chưa Running khi Events cho biết registry trả `unauthorized`.

## 3. Kiểm tra image reference: registry, repository, tag và digest

Một image reference thường có dạng:

~~~text
registry.example.com:5000/team/orders-api:2.4.1
~~~

Các phần:

- `registry.example.com:5000`: registry host và port.
- `team`: namespace hoặc project trong registry.
- `orders-api`: repository/image name.
- `2.4.1`: tag.

Có thể tham chiếu image bằng digest:

~~~text
registry.example.com/team/orders-api@sha256:<digest>
~~~

### Kiểm tra từng phần

1. Registry host có đúng môi trường không: dev, staging hay production?
2. Port có được khai báo nếu registry không dùng port mặc định không?
3. Repository path có đúng chữ hoa/thường và namespace không?
4. Tag có tồn tại và được push thành công không?
5. Digest có đúng với artifact đã publish không?
6. Registry có yêu cầu project/repository prefix cụ thể không?

Registry và repository path thường phân biệt chữ hoa/thường theo hệ thống. Một khác biệt nhỏ trong tên project hoặc tag cũng có thể tạo lỗi `not found`.

### Quy tắc mặc định của image reference

- Nếu không chỉ rõ registry host, Docker image reference thường được phân giải qua Docker Hub.
- Nếu không chỉ rõ namespace trên Docker Hub, repository thường được hiểu trong namespace `library` đối với image official.
- Nếu không chỉ rõ tag hoặc digest, tag mặc định là `latest`.

Không dựa vào các giá trị mặc định này trong production. Khai báo đầy đủ registry, repository và tag/digest giúp tránh pull nhầm nguồn.

### Tag và digest

Tag có thể được registry cho phép di chuyển sang image khác. Digest nhận diện nội dung image cụ thể và phù hợp hơn cho release có khả năng tái lập.

Ví dụ:

~~~yaml
containers:
  - name: api
    image: registry.example.com/team/orders-api@sha256:<approved-digest>
~~~

Khi triển khai bằng digest, pipeline phải chuyển đúng digest đã được build, kiểm thử và phê duyệt. Không tự thay placeholder trong ví dụ thành một digest giả.

### Xác minh image có tồn tại

Đối chiếu image reference trong manifest với đầu ra của build/publish pipeline hoặc registry UI/API. Nếu có công cụ như `crane`, `skopeo` hoặc `docker buildx imagetools`, có thể dùng để kiểm tra manifest từ máy quản trị đã được cấp quyền:

~~~bash
crane manifest registry.example.com/team/orders-api:2.4.1
skopeo inspect docker://registry.example.com/team/orders-api:2.4.1
docker buildx imagetools inspect registry.example.com/team/orders-api:2.4.1
~~~

Các công cụ này cần credential và network tương ứng. Một lần inspect thành công từ laptop không chứng minh node trong cluster có cùng DNS, route, CA hoặc credential.

## 4. Kiểm tra imagePullPolicy và cache trên node

`imagePullPolicy` quyết định cách kubelet yêu cầu runtime xử lý image:

| Policy | Hành vi |
|---|---|
| `Always` | Mỗi lần khởi chạy container, kubelet yêu cầu runtime phân giải image reference qua registry; các layer đã có trong cache có thể được tái sử dụng |
| `IfNotPresent` | Chỉ pull khi image chưa có trên node |
| `Never` | Không pull; image phải có sẵn trên node |

Nếu không khai báo, Kubernetes mặc định policy theo image reference tại thời điểm object được tạo:

- Tag là `latest` hoặc không có tag: mặc định `Always`.
- Tag khác `latest`: mặc định `IfNotPresent`.
- Tham chiếu bằng digest: mặc định `IfNotPresent`.

Giá trị mặc định được gán khi object được tạo; đổi tag sau đó không tự động làm Kubernetes tính lại `imagePullPolicy`.

### Cache có thể che giấu lỗi credential

Với `IfNotPresent`, một node đã cache image có thể chạy workload mà không cần truy cập registry ở lần đó. Pod mới được schedule sang node khác có thể gặp `ImagePullBackOff` vì node mới chưa có image hoặc không có credential phù hợp.

Điều này giải thích vì sao lỗi có thể chỉ xảy ra trên một node pool, sau khi scale-out hoặc sau khi thay node. Kiểm tra image cache và khả năng pull trên các nhóm node khác nhau.

### Không dùng Never như cách sửa registry

`Never` chỉ phù hợp khi quy trình bảo đảm image đã được preload trên mọi node có thể chạy workload. Trong cluster autoscaling hoặc node ephemeral, giả định này thường không an toàn. Nếu image không có sẵn, Pod nhận `ErrImageNeverPull`.

## 5. Kiểm tra tag, digest và nền tảng CPU/OS

Một image có thể tồn tại nhưng không có variant phù hợp với node. Ví dụ image chỉ được build cho `linux/amd64`, trong khi Pod được schedule lên node `linux/arm64`.

Xem OS và architecture của node:

~~~bash
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch
kubectl get pod <pod-name> -n shop -o wide
~~~

Kiểm tra manifest list/image index của image trong registry để xác nhận có platform tương ứng, ví dụ:

- `linux/amd64`
- `linux/arm64`
- `windows/amd64`

Với multi-platform image, manifest index trỏ tới các image manifest theo từng platform. Runtime chọn variant tương ứng với node. Nếu thiếu variant, message thường chứa `no matching manifest`.

### Cách khắc phục

- Build và publish multi-platform image nếu workload cần chạy trên nhiều architecture.
- Dùng `nodeSelector`, node affinity hoặc taint/toleration để giới hạn workload vào node pool có platform được hỗ trợ.
- Xác minh image digest trong registry trỏ tới manifest list mong muốn.
- Kiểm tra OS/architecture của node mới được autoscaler tạo ra.

Không giải quyết lỗi platform bằng cách thay tag ngẫu nhiên. Trước tiên xác định artifact nào đã được publish và node nào được phép chạy workload.

## 6. Kiểm tra mạng và DNS từ node

Kubelet/container runtime trên node cần truy cập registry. Đường đi có thể bao gồm:

- DNS resolver mà node sử dụng.
- Registry endpoint, thường qua HTTPS.
- Authentication endpoint hoặc token service của registry.
- Object storage/CDN nơi registry phục vụ image layer.
- Proxy, NAT gateway, firewall, route và private endpoint.
- Registry mirror hoặc pull-through cache nếu được cấu hình.

### Vì sao test từ Pod có thể gây hiểu nhầm?

Một Pod test `curl registry.example.com` kiểm tra mạng trong network namespace của Pod. Image pull do runtime trên node thực hiện với cấu hình mạng và proxy của host/runtime. Hai đường đi có thể khác nhau.

Hãy xác định node của Pod trước:

~~~bash
kubectl get pod <pod-name> -n shop -o wide
kubectl describe node <node-name>
~~~

Sau đó nhờ người có quyền quản trị node kiểm tra DNS, route, proxy và kết nối tới registry từ chính node hoặc môi trường runtime tương đương. Không đưa credential vào lệnh kiểm tra mạng.

### Dấu hiệu thường gặp

| Message | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| `no such host` | DNS không phân giải registry/token endpoint | Resolver, DNS forwarder, private DNS zone |
| `i/o timeout` | Route, firewall, NAT, proxy hoặc registry quá tải | Egress từ node, endpoint allowlist, timeout |
| `connection refused` | Sai port, endpoint không lắng nghe hoặc proxy lỗi | Host/port và registry service |
| `TLS handshake timeout` | Đường truyền hoặc TLS endpoint phản hồi chậm | Proxy, MTU, firewall, registry health |
| `x509: certificate signed by unknown authority` | Node runtime không tin CA | CA bundle và trust config của runtime |
| `certificate is valid for ..., not ...` | Hostname không khớp chứng chỉ | Registry URL, DNS alias và certificate SAN |
| `unexpected EOF` | Kết nối bị đóng giữa chừng | Proxy, load balancer, CDN và network path |

### Kiểm tra registry endpoint phụ trợ

Một số registry trả manifest từ registry host nhưng tải layer từ object storage hoặc CDN khác. Allowlist chỉ registry hostname có thể chưa đủ. Dựa vào tài liệu của registry để cho phép tất cả endpoint cần thiết, với phạm vi và port tối thiểu.

### Proxy và CA trên container runtime

Nếu node dùng proxy, kiểm tra cấu hình môi trường của kubelet và container runtime theo cách triển khai của cluster. Cấu hình proxy trong Pod application không tự động áp dụng cho image pull.

Với registry dùng private CA, cài CA đúng vào trust store hoặc cấu hình registry của runtime trên node theo quy trình quản trị. Không tắt TLS verification hoặc bật insecure registry toàn cục để né lỗi chứng chỉ.

### NetworkPolicy

NetworkPolicy thường kiểm soát traffic vào/ra Pod. Image pull diễn ra trước khi container chạy và do runtime trên node thực hiện, vì vậy sửa NetworkPolicy của ứng dụng thường không khắc phục được lỗi node không tới registry. Kiểm tra host firewall, node security group, subnet route, proxy và policy egress ở tầng hạ tầng.

## 7. Kiểm tra authentication và authorization của registry

Có thể phân biệt hai câu hỏi:

- **Authentication:** registry có xác định được client không?
- **Authorization:** identity đó có quyền đọc đúng repository/image không?

Một credential hợp lệ ở registry nhưng chỉ có quyền push vào project khác vẫn không pull được image cần thiết.

### Đọc message lỗi

- `unauthorized: authentication required`: credential không được gửi, không hợp lệ, hết hạn hoặc registry không nhận diện được.
- `denied: requested access to the resource is denied`: identity đã xác thực nhưng thiếu quyền, sai repository scope hoặc policy chặn.
- `pull access denied`: có thể do repository private, path sai hoặc credential không đủ quyền.

Message từ registry có thể dùng từ ngữ khác nhau. Đối chiếu status code, registry audit log và repository permission để xác định chính xác.

### ImagePullSecrets

Kubernetes hỗ trợ tham chiếu Secret chứa registry credentials trong Pod spec qua `imagePullSecrets`. Secret phải:

- Nằm trong cùng namespace với Pod.
- Có type phù hợp, thường là `kubernetes.io/dockerconfigjson` hoặc `kubernetes.io/dockercfg`.
- Chứa cấu hình registry host khớp với image reference, gồm cả port nếu có; credential cần có quyền đọc đúng repository.
- Dùng credential còn hiệu lực và có quyền pull repository tương ứng.

Kiểm tra Pod có tham chiếu Secret:

~~~bash
kubectl get pod <pod-name> -n shop -o jsonpath='{.spec.imagePullSecrets[*].name}'
kubectl get secret regcred -n shop -o jsonpath='{.type}'
~~~

Lệnh thứ hai chỉ in type, không in dữ liệu xác thực. Tránh `kubectl get secret -o yaml` trong ticket, chat hoặc log vì trường `.data` có thể được giải mã base64 dễ dàng.

### Tạo Secret từ file Docker config

Có thể tạo Docker config JSON trong một vị trí bảo mật bằng credential manager/secret manager, sau đó đưa file vào Kubernetes Secret:

~~~powershell
kubectl create secret generic regcred --from-file=.dockerconfigjson=/secure/path/config.json --type=kubernetes.io/dockerconfigjson -n shop
~~~

File config phải được bảo vệ quyền đọc, không commit vào Git và được xóa an toàn sau khi tạo Secret theo quy trình tổ chức.

Không đặt password thật trực tiếp trong command line nếu shell history, process list hoặc log terminal có thể lưu lại. Ưu tiên secret manager hoặc quy trình tạo credential có kiểm soát.

### Gắn imagePullSecrets vào Pod template

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      imagePullSecrets:
        - name: regcred
      containers:
        - name: api
          image: registry.example.com/team/orders-api:2.4.1
          imagePullPolicy: IfNotPresent
~~~

Đặt `imagePullSecrets` trên Pod template để các Pod mới do Deployment tạo có thể dùng Secret. Không tạo Secret ở namespace khác rồi tham chiếu chéo; Kubernetes không hỗ trợ Pod dùng Secret trực tiếp từ namespace khác.

### Gắn Secret qua ServiceAccount

Nếu nhiều workload trong namespace dùng cùng registry credential, có thể cấu hình `imagePullSecrets` trong ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: shop
imagePullSecrets:
  - name: regcred
~~~

Sau đó Pod sử dụng:

~~~yaml
spec:
  serviceAccountName: orders-api
~~~

ServiceAccount admission có thể đưa các image pull secrets được cấu hình vào Pod khi Pod được tạo. Nếu cập nhật ServiceAccount, hãy xác minh Pod mới thực sự có `spec.imagePullSecrets`; Pod đã tồn tại không nên được giả định sẽ tự nhận thay đổi admission hồi tố.

### Least privilege và rotation

- Dùng credential chỉ có quyền pull/read đúng repository cần thiết.
- Tách credential giữa môi trường hoặc namespace khi cần.
- Đặt expiry và rotation theo chính sách.
- Không dùng tài khoản registry cá nhân cho workload production.
- Theo dõi audit log của registry để phát hiện credential bị từ chối hoặc sử dụng bất thường.

## 8. Credential provider của node và cloud registry

Một số nền tảng tích hợp registry với identity của node hoặc kubelet credential provider plugin. Khi đó runtime/kubelet có thể lấy credential tạm thời từ cloud provider thay vì dùng Secret tĩnh trong Pod.

Kiểm tra:

- Node pool hoặc node role có quyền pull đúng registry/project/repository không.
- Kubelet credential provider plugin có được cài và cấu hình trên node không.
- Plugin có match đúng registry host và image path không.
- Identity/role có quyền lấy token và token còn hiệu lực không.
- Node mới được provision có cùng cấu hình và quyền như node cũ không.

Không mặc định rằng ServiceAccount của ứng dụng có quyền pull image. Pod ServiceAccount thường dùng cho workload gọi Kubernetes API hoặc dịch vụ cloud sau khi container chạy; image pull là bước trước đó và thường dựa vào `imagePullSecrets`, node identity hoặc credential provider theo cấu hình nền tảng.

Nếu cluster dùng workload identity integration đặc thù cho image pull, xác minh đúng cơ chế của nền tảng đang triển khai. Không cấp quyền registry rộng cho toàn bộ node role chỉ để xử lý một repository.

## 9. Registry rate limit và image quá lớn

Registry có thể giới hạn số lần pull hoặc request manifest, đặc biệt khi nhiều node cùng scale-out và pull image giống nhau.

Dấu hiệu:

- HTTP `429 Too Many Requests`.
- Pull thành công ở tải thấp nhưng thất bại khi rollout nhiều replica.
- Nhiều Pod trên node mới cùng pull một image.
- Registry audit/metrics ghi nhận vượt quota hoặc anonymous pull limit.

### Cách giảm tải

- Dùng credential có quota phù hợp thay cho anonymous pull nếu registry yêu cầu.
- Dùng registry mirror hoặc pull-through cache được quản lý.
- Giảm kích thước image và số layer không cần thiết.
- Dùng rollout strategy có giới hạn mức tăng Pod đồng thời.
- Tránh các pipeline liên tục tạo tag mới không cần thiết.
- Theo dõi registry request rate và pull latency.

Không giảm bảo mật hoặc dùng chung một credential có quyền quá rộng để né rate limit. Cần xác định quota theo registry và quyền truy cập đúng scope.

## 10. Image reference, Secret và runtime: bảng khoanh vùng nhanh

| Triệu chứng | Nguyên nhân ưu tiên | Bằng chứng tiếp theo |
|---|---|---|
| `manifest unknown` | Tag/digest không tồn tại hoặc sai path | Đối chiếu output publish và registry manifest |
| `repository does not exist` | Sai project/repository hoặc chưa publish | Kiểm tra registry path và project |
| `unauthorized` | Thiếu/sai credential hoặc token hết hạn | Kiểm tra imagePullSecret/credential provider |
| `denied` | Thiếu quyền pull repository | Kiểm tra read scope, IAM và registry audit |
| `FailedToRetrieveImagePullSecret` | Secret không tồn tại trong namespace hoặc sai tên | Kiểm tra Pod spec và Secret metadata |
| `no matching manifest` | Thiếu OS/architecture variant | So sánh node labels với image index |
| `x509` | Node runtime thiếu CA hoặc hostname mismatch | Kiểm tra trust store và registry certificate |
| `no such host` | Node DNS không resolve registry | Kiểm tra DNS resolver/private zone |
| `timeout` / `EOF` | Node egress, proxy, firewall hoặc CDN | Kiểm tra đường đi từ node tới mọi endpoint |
| `429` | Rate limit hoặc quota | Registry metrics, auth và cache |
| Chỉ node mới bị lỗi | Cache, node role, runtime config hoặc node pool khác biệt | So sánh node labels, IAM, CA, proxy và runtime |
| Chỉ init container bị lỗi | Image reference/credential của init container | Kiểm tra `.spec.initContainers` |

## 11. Runbook xử lý ImagePullBackOff

Thực hiện theo thứ tự từ bằng chứng của Pod tới môi trường node.

### Bước 1: Xác định workload và Pod lỗi

~~~bash
kubectl get pods -n shop -o wide
kubectl describe pod <pod-name> -n shop
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
~~~

Ghi nhận:

- Namespace, Pod, owner workload và node.
- Container hoặc init container bị lỗi.
- Image reference chính xác.
- Event message và thời điểm lỗi.
- Lỗi xảy ra trên một node hay nhiều node.

### Bước 2: Xác minh reference và artifact

- Đối chiếu registry host, repository, tag hoặc digest với release manifest.
- Kiểm tra build/publish pipeline có thực sự push artifact thành công.
- Kiểm tra tag có bị ghi đè hoặc xóa sau khi deploy không.
- Kiểm tra image index có platform tương thích với node không.

### Bước 3: Xác minh image pull policy và cache

- Kiểm tra `imagePullPolicy`.
- Xác định node đã cache image hay chưa.
- Kiểm tra workload có phụ thuộc vào image preload không.
- Xem lỗi có xuất hiện khi scale sang node mới hoặc sau node replacement không.

### Bước 4: Xác minh credential

- Pod có tham chiếu đúng `imagePullSecrets` không?
- Secret có tồn tại trong namespace của Pod không?
- Secret type có đúng không?
- Registry host/port trong Docker config có khớp image reference không?
- Credential có quyền pull đúng repository và còn hiệu lực không?
- Nếu dùng node identity/credential provider, node pool có role/plugin đúng không?

Không in hoặc gửi nội dung Secret để xác minh. Dùng registry audit log hoặc kiểm tra credential qua công cụ bảo mật đã được phê duyệt.

### Bước 5: Xác minh network và TLS trên node

- Node có resolve registry host và token endpoint không?
- Node có route/egress tới registry và layer storage/CDN không?
- Firewall, security group, NAT hoặc proxy có chặn không?
- Node runtime có trust CA và certificate hostname đúng không?
- Node mới có cấu hình runtime giống node khỏe không?

### Bước 6: Khắc phục đúng lớp

| Nguyên nhân | Khắc phục |
|---|---|
| Sai image path/tag | Sửa nguồn manifest/build release và triển khai lại |
| Digest sai hoặc artifact chưa publish | Publish artifact đúng rồi cập nhật digest đã xác minh |
| Thiếu platform variant | Build multi-platform hoặc ràng buộc workload vào node phù hợp |
| Secret thiếu/sai namespace | Tạo hoặc sửa Secret đúng namespace và gắn vào Pod template/ServiceAccount |
| Credential hết hạn/thiếu quyền | Rotate credential hoặc cấp quyền pull tối thiểu |
| Node role/plugin sai | Sửa node identity hoặc kubelet credential provider qua cấu hình nền tảng |
| DNS/network/firewall | Sửa resolver, route, egress, proxy hoặc allowlist node |
| CA/TLS lỗi | Cài CA và certificate chain đúng cho runtime |
| Rate limit | Điều chỉnh quota, auth, mirror/cache và rollout concurrency |

### Bước 7: Chờ retry và xác minh

Kubelet thường tự thử lại image pull với backoff tăng dần; mặc định phổ biến có giới hạn tối đa khoảng 5 phút giữa các lần thử, nhưng cấu hình và phiên bản cluster có thể khác. Sau khi sửa nguyên nhân, quan sát Events và container state cho tới khi pull thành công.

Nếu cần khởi tạo lần thử mới ngay hoặc Pod spec đã thay đổi, cập nhật Pod template để Deployment/StatefulSet thực hiện rollout. Với Job, tạo Job mới hoặc xóa và tạo lại Job theo quy trình vì Pod template của Job hiện có thường không được cập nhật tùy ý. Không xóa Pod đơn lẻ một cách tùy tiện nếu đó là workload singleton hoặc stateful; xác minh availability và disruption policy trước.

~~~bash
kubectl rollout status deployment/orders-api -n shop --timeout=180s
kubectl get pods -n shop -l app=orders-api -o wide
kubectl describe pod <new-pod-name> -n shop
~~~

## 12. Ví dụ Pod kiểm tra quyền pull trong namespace

Sau khi Secret `regcred` đã được tạo và xác minh metadata, có thể dùng một Pod test trong namespace để kiểm tra cùng registry path và pull credential:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: image-pull-check
  namespace: shop
spec:
  restartPolicy: Never
  imagePullSecrets:
    - name: regcred
  containers:
    - name: check
      image: registry.example.com/team/orders-api:2.4.1
      command: ["/bin/sh", "-c", "echo image-pull-ok"]
~~~

Ví dụ này giả định image có shell `/bin/sh`. Nếu image distroless, không có shell hoặc entrypoint phù hợp, dùng image test riêng được phê duyệt nhưng vẫn pull từ cùng registry/project. Không để credential trong Pod command, environment hoặc log.

Áp dụng và quan sát:

~~~bash
kubectl apply -f image-pull-check.yaml
kubectl describe pod image-pull-check -n shop
kubectl get pod image-pull-check -n shop -o wide
kubectl logs image-pull-check -n shop
~~~

Test Pod kiểm tra pull path/credential trong điều kiện node được chọn. Nó không thay thế kiểm tra mọi node pool; Pod có thể được schedule lên node đã cache image. Để kiểm tra node mới, dùng image digest chưa cache trong môi trường test hoặc một node pool test có kiểm soát.

## 13. Bảo vệ credential và chuỗi cung ứng image

Image pull failure thường dẫn tới đề xuất cấp thêm quyền registry. Hãy giới hạn quyền và giữ nguyên khả năng truy vết.

- Dùng robot/service account riêng cho pull.
- Chỉ cấp quyền read/pull đúng repository hoặc project.
- Lưu credential qua secret manager hoặc cơ chế external secret được tổ chức phê duyệt.
- Không commit Docker config, password hoặc access token vào Git.
- Không đưa Secret YAML đã encode base64 vào ticket.
- Rotate credential và thu hồi token cũ sau khi thay.
- Dùng image digest đã được kiểm thử và phê duyệt.
- Bật registry audit log và image scanning/signature verification theo policy.
- Kiểm soát registry mirror để tránh kéo image từ nguồn không tin cậy.

Không tắt TLS verification, không dùng registry public thay cho private registry chỉ để workload chạy tạm, và không cấp quyền admin/push cho identity chỉ cần pull.

## 14. Kiểm tra sau khi image đã pull thành công

Pull thành công mới chỉ xác nhận node lấy được image. Cần xác minh container thực sự khởi động và dịch vụ hoạt động:

1. Pod không còn `ErrImagePull` hoặc `ImagePullBackOff`.
2. Đối chiếu `containerStatuses[].imageID` do runtime báo cáo với image identity/digest được kỳ vọng theo định dạng của runtime.
3. Container state chuyển sang Running.
4. Startup probe thành công nếu có cấu hình.
5. Readiness condition đạt trước khi nhận traffic.
6. Service EndpointSlice công bố endpoint đủ điều kiện.
7. Smoke test qua Service DNS trả đúng response.
8. Không phát sinh `CrashLoopBackOff`, `CreateContainerConfigError` hoặc lỗi ứng dụng mới.

Lấy trạng thái container:

~~~bash
kubectl get pod <pod-name> -n shop -o jsonpath='{.status.containerStatuses[*].imageID}'
kubectl get pod <pod-name> -n shop -o jsonpath='{.status.containerStatuses[*].state}'
kubectl wait --for=condition=Ready pod/<pod-name> -n shop --timeout=120s
~~~

Nếu image pull đã thành công nhưng container crash, chuyển sang điều tra entrypoint, command, environment, volume, permission bên trong container hoặc lỗi ứng dụng. Không tiếp tục thay registry credential khi event đã chuyển sang lỗi sau khi tạo container.

## 15. Những nhầm lẫn thường gặp

**“ImagePullBackOff chính là nguyên nhân.”** Đây là trạng thái backoff sau lần pull thất bại. Event message mới chỉ ra nguyên nhân cụ thể.

**“Pod test truy cập được registry thì node pull được image.”** Pod và runtime trên node có thể dùng network, DNS, proxy và credential khác nhau.

**“ServiceAccount của ứng dụng tự có quyền pull registry.”** Quyền gọi Kubernetes API hoặc cloud API sau khi container chạy không mặc nhiên là quyền pull image trước khi chạy.

**“Secret tồn tại trong cluster là Pod dùng được.”** Secret phải ở cùng namespace, đúng type, được tham chiếu và khớp registry host/path.

**“Base64 trong Secret là mã hóa.”** Base64 chỉ là encoding. Không in `.data` ra log và phải bảo vệ quyền đọc Secret.

**“Nếu node hiện tại chạy được image thì node mới cũng chạy được.”** Node mới có thể thiếu cache, IAM role, CA, proxy hoặc cấu hình credential provider.

**“NetworkPolicy của Pod mở egress là đủ.”** Pull thường do runtime trên node thực hiện; cần kiểm tra egress ở tầng node/hạ tầng.

**“Đổi imagePullPolicy sang Always sẽ sửa lỗi.”** Policy không sửa path, auth, DNS, TLS hoặc quyền repository. `Always` còn yêu cầu registry resolve reference mỗi lần khởi chạy.

**“Xóa Pod luôn giải quyết ImagePullBackOff.”** Nếu nguyên nhân chưa sửa, Pod mới vẫn lỗi; xóa Pod stateful hoặc singleton có thể gây gián đoạn không cần thiết.

**“Pull thành công nghĩa ứng dụng khỏe.”** Container có thể crash hoặc không Ready sau khi image được tải.

## 16. Checklist phòng ngừa

| Lớp | Kiểm tra |
|---|---|
| Artifact | Image path rõ ràng, tag/digest tồn tại, build publish thành công |
| Platform | Image hỗ trợ OS/architecture của các node pool |
| Pull policy | `Always`, `IfNotPresent` hoặc `Never` được chọn theo chiến lược cache/release |
| Authentication | Secret/credential provider đúng registry host và còn hiệu lực |
| Authorization | Identity chỉ có quyền pull đúng repository |
| Namespace | ImagePullSecret tồn tại trong namespace của Pod |
| Node identity | Node role và credential provider nhất quán giữa các node pool |
| Network | Node egress tới registry, auth endpoint và layer storage/CDN |
| TLS | Runtime trust đúng CA và hostname certificate |
| Capacity/rate limit | Registry quota và rollout concurrency đủ cho scale-out |
| Observability | Có event, registry audit, pull latency và lỗi theo node pool |
| Security | Không lộ credential; dùng digest và registry policy đã duyệt |

## 17. Tự kiểm tra

1. Vì sao `ImagePullBackOff` không cho biết nguyên nhân gốc?
2. Luồng image pull đi qua những thành phần nào từ Pod creation tới container start?
3. Vì sao test DNS/HTTP từ một Pod không chứng minh container runtime trên node truy cập registry được?
4. Phân biệt `ErrImagePull`, `ImagePullBackOff`, `ErrImageNeverPull` và `CrashLoopBackOff`.
5. Image reference gồm những phần nào? Điều gì xảy ra khi thiếu registry host hoặc tag?
6. `IfNotPresent` có thể che giấu vấn đề credential trong trường hợp nào?
7. Vì sao imagePullSecret phải ở cùng namespace với Pod?
8. Khi registry trả `unauthorized` hoặc `denied`, cần kiểm tra authentication và authorization ra sao?
9. `no matching manifest` liên quan thế nào tới OS/architecture của node?
10. Sau khi image pull thành công, cần kiểm tra thêm những điều kiện nào để xác nhận dịch vụ hoạt động?

Điều tra image pull hiệu quả bắt đầu từ Pod Events và image reference thực tế, sau đó đi theo đúng đường đi của kubelet/runtime tới registry. Phân biệt lỗi path, tag/digest, platform, mạng, TLS, authentication và authorization giúp sửa đúng lớp, bảo vệ credential và xác minh workload thực sự phục vụ trở lại.
