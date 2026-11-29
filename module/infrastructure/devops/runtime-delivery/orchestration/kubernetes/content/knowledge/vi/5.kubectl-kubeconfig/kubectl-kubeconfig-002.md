# Chọn context an toàn và kiểm tra cụm đích trước khi thay đổi

## Mục tiêu bài học

Bạn mở terminal, gõ `kubectl apply -f deployment.yaml` và nhận thông báo `configured`. Nhưng Deployment vừa được cập nhật ở **cluster nào**, trong **namespace nào**, dưới **danh tính có quyền gì**? Nếu máy đang lưu nhiều kubeconfig hoặc CI đang dùng một tài khoản khác, trả lời sai ba câu hỏi này có thể khiến một thay đổi vốn dành cho môi trường thử nghiệm đi vào production.

Bài học thuộc chương **kubectl và kubeconfig**, trong module điều phối Kubernetes. Trọng tâm là chọn chính xác đích thao tác trước khi triển khai, cập nhật, giám sát hoặc khắc phục sự cố Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling.

Sau bài này, bạn có thể:

- Giải thích sự liên hệ giữa **kubeconfig**, `cluster`, `user`, `context`, `current-context` và `namespace`.
- Liệt kê context, xác định context đang chọn, tra cứu API server của cluster đích và hiểu vì sao tên context chỉ là bí danh.
- Dùng `--context`, `--namespace`/`-n` và `--kubeconfig` để hạn chế phụ thuộc vào cấu hình mặc định.
- Phân biệt việc chọn đúng API server với việc xác minh danh tính, quyền RBAC, namespace và tài nguyên đích.
- Xây dựng **preflight** gồm bước đọc không gây thay đổi, xem khác biệt, server-side dry-run và kiểm tra lại trước khi áp dụng.
- Nhận biết các lỗi thường gặp: sai context, thông tin đăng nhập hết hạn, lỗi TLS, namespace không tồn tại, thiếu quyền, kết quả rỗng do đọc sai namespace.
- Thực hành trên cluster lab riêng và dùng một quy trình có thể lặp lại trong terminal hoặc CI/CD.

**Yêu cầu nền:** biết dùng terminal, hiểu Pod/Deployment/Service và có `kubectl`. Phần lý thuyết và lệnh chỉ đọc áp dụng với một cluster bạn được cấp quyền; phần tạo/xóa tài nguyên chỉ dùng trên cluster lab thuộc quyền quản lý của bạn.

## 1. Vấn đề: kubectl luôn cần biết “đích” của yêu cầu

`kubectl` là **client** của Kubernetes API. Nó không tự phán đoán môi trường bạn muốn quản trị từ thư mục hiện tại, tên repo, tên file manifest hoặc biến `NODE_ENV` của ứng dụng. Nếu bạn không chỉ rõ, nó dùng cấu hình hiện hành để lựa chọn đích.

Giả sử một kỹ sư thường làm việc trên ba cluster:

| Cluster thực tế | Mục đích | Một context có thể có |
|---|---|---|
| Cluster phát triển | Thử nhanh các thay đổi | `dev-orders` |
| Cluster staging | Kiểm thử tích hợp trước phát hành | `staging-orders` |
| Cluster production | Phục vụ người dùng | `prod-orders` |

Đang xem log ở production, kỹ sư chạy `kubectl config use-context prod-orders`. Sau đó chuyển sang repo dành cho staging và chạy `kubectl apply -f deployment.yaml` mà không kiểm tra context. **Tên thư mục repo không thay đổi Kubernetes context**; lệnh có thể gửi manifest tới production nếu danh tính có quyền.

Lỗi tương tự xảy ra khi một context dùng namespace mặc định khác kỳ vọng, khi biến môi trường `KUBECONFIG` thay đổi hoặc khi một công cụ tạo cluster local tự điều chỉnh current-context.

Quy trình an toàn cần trả lời năm câu hỏi trước khi thay đổi:

1. **Cluster nào?** API endpoint và danh tính cluster có phù hợp với môi trường đã được chỉ định không?
2. **Danh tính nào?** Thao tác đang chạy bằng tài khoản/cơ chế xác thực nào?
3. **Namespace nào?** Tài nguyên nằm trong namespace nào, hay là tài nguyên phạm vi cluster?
4. **Tài nguyên và tác động nào?** Lệnh sẽ tạo, sửa, xóa gì và có tác động ngoài namespace không?
5. **Tôi có thấy kết quả dự kiến không?** Preview/diff, quyền, tình trạng API và các phụ thuộc có cho phép thực hiện thay đổi hợp lý không?

## 2. Cấu trúc kubeconfig: cluster + user + context

**Kubeconfig** là tệp cấu hình mà các client Kubernetes như `kubectl` dùng để tìm địa chỉ API server, thông tin tin cậy TLS, danh tính xác thực và context. Kubeconfig thường là YAML theo `apiVersion: v1`, `kind: Config`.

Ba nhóm quan trọng:

| Thành phần | Chứa gì? | Trả lời câu hỏi |
|---|---|---|
| `clusters` | Tên bí danh cluster, `server` URL, CA/cấu hình TLS | Tôi gửi request tới API endpoint nào và tin cậy chứng chỉ nào? |
| `users` | Tên bí danh `authinfo` và cấu hình xác thực (token, certificate, exec plugin...) | Client dùng credential/cơ chế nào để chứng minh danh tính? |
| `contexts` | Liên kết một `cluster` với một `user` và có thể một `namespace` mặc định | Một lựa chọn thao tác gồm cluster, authinfo, namespace nào? |
| `current-context` | Tên context đang được chọn mặc định | Khi không có `--context`, context nào được dùng? |

Ví dụ kubeconfig **minh họa**, không có thông tin đăng nhập thực:

```yaml
apiVersion: v1
kind: Config
clusters:
  - name: staging-cluster
    cluster:
      server: https://api.staging.example.invalid:6443
      certificate-authority: /safe/path/to/staging-ca.crt
  - name: production-cluster
    cluster:
      server: https://api.production.example.invalid:6443
      certificate-authority: /safe/path/to/production-ca.crt
users:
  - name: staging-deployer
    user:
      # Minh họa: authinfo thực có thể dùng exec plugin,
      # token hoặc client certificate; không ghi secret vào tài liệu.
      token: REDACTED_EXAMPLE_ONLY
  - name: production-viewer
    user:
      token: REDACTED_EXAMPLE_ONLY
contexts:
  - name: staging-orders
    context:
      cluster: staging-cluster
      user: staging-deployer
      namespace: orders-staging
  - name: production-orders-readonly
    context:
      cluster: production-cluster
      user: production-viewer
      namespace: orders
current-context: staging-orders
```

Ở đây `staging-orders` và `production-orders-readonly` là **tên do người cấu hình đặt**, không có hiệu lực bảo mật đặc biệt. Context tên `production-orders-readonly` không tự bảo đảm read-only; quyền thực tế phụ thuộc danh tính và RBAC được API server áp dụng.

### 2.1. Namespace trong context có tác dụng gì?

Nếu context `staging-orders` có `namespace: orders-staging` thì lệnh namespaced như `kubectl get pods` thường truy vấn namespace đó khi không có `-n`. Nó **không** biến namespace thành một cluster riêng và **không** hạn chế phạm vi quyền của tài khoản.

Ví dụ:

```bash
# Dựa vào namespace mặc định của context được chọn
kubectl get pods

# Chỉ định namespace cho riêng một lệnh
kubectl -n orders-staging get pods

# Chỉ định cả context và namespace cho riêng một lệnh
kubectl --context staging-orders -n orders-staging get pods
```

Các tài nguyên như Node, Namespace, ClusterRole, ClusterRoleBinding hoặc CustomResourceDefinition có **phạm vi toàn cluster**. Thêm `-n orders-staging` không biến một thao tác trên tài nguyên toàn cluster thành thay đổi chỉ trong namespace đó.

### 2.2. Namespace mặc định khác với phạm vi của file YAML

Một manifest có thể khai báo sẵn:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-production
spec:
  # ...
```

Nếu bạn tin rằng `-n orders-staging` luôn “ép” mọi tài nguyên vào staging thì có nguy cơ hiểu sai. Với tài nguyên namespaced, `kubectl` thường kiểm tra sự nhất quán giữa namespace trong manifest và namespace đã yêu cầu; mismatch có thể bị từ chối. **Không dùng `-n` như hàng rào duy nhất.** Hãy kiểm tra cả `metadata.namespace`, các resource cluster-scoped và nội dung tệp trước khi apply.

## 3. kubectl tìm kubeconfig ở đâu? Thứ tự lựa chọn và tác động phụ

Khi không cung cấp đường dẫn cấu hình cụ thể, `kubectl` thường đọc `~/.kube/config` của người dùng hiện hành. Biến môi trường `KUBECONFIG` có thể chỉ định một hoặc nhiều tệp; Kubernetes client có quy tắc ghép cấu hình từ các nguồn đó. Cờ `--kubeconfig` cho phép chỉ định **một tệp** cụ thể cho lệnh đang chạy.

| Cách chỉ định | Phạm vi tác động | Dùng khi nào? |
|---|---|---|
| Không khai báo gì | Sử dụng kubeconfig mặc định/biến môi trường và `current-context` | Chỉ nên thao tác đọc khi đã hiểu cấu hình |
| `KUBECONFIG=/path/to/file` | Ảnh hưởng các lệnh chạy trong môi trường shell đó và tiến trình con | Tách cấu hình cho một phiên hoặc job |
| `kubectl --kubeconfig /path/to/file ...` | Chỉ lệnh `kubectl` đó sử dụng file chỉ định | CI, script cần cấu hình cố định rõ ràng |
| `kubectl --context staging-orders ...` | Chỉ định context cho **lệnh đó**, không sửa current-context | Lệnh đọc và thay đổi có thể kiểm soát |
| `kubectl -n orders-staging ...` | Chỉ định namespace cho lệnh áp dụng với tài nguyên namespaced | Tránh phụ thuộc namespace mặc định |

**Đừng nhầm `--kubeconfig` với `--context`:** đường dẫn kubeconfig cho biết **đọc file nào**; context cho biết **chọn cặp cluster + user + namespace nào trong file đó**. Nếu file không chứa context bạn nêu, lệnh sẽ lỗi.

### 3.1. KUBECONFIG có thể chứa nhiều đường dẫn

Trên Linux/macOS, các đường dẫn trong `KUBECONFIG` thường phân cách bằng dấu hai chấm (`:`). Trên Windows, dấu phân cách thường là dấu chấm phẩy (`;`). Khi ghép file, khóa tên trùng nhau có thể ảnh hưởng lựa chọn cluster/user/context theo quy tắc merge của kubeconfig.

Ví dụ minh họa:

```bash
# Bash, Linux/macOS; thay bằng đường dẫn file của bạn
export KUBECONFIG="/path/to/team-dev.yaml:/path/to/team-staging.yaml"
kubectl config get-contexts
```

```powershell
# PowerShell, Windows; chỉ minh họa đường dẫn do bạn quản lý
$env:KUBECONFIG = "C:\kube\team-dev.yaml;C:\kube\team-staging.yaml"
kubectl config get-contexts
```

Trong CI hoặc môi trường có nhiều file, nên dùng kubeconfig riêng cho job/môi trường để giảm khả năng tên context trùng và thay đổi ngoài ý muốn. **Không sửa/xóa những tệp kubeconfig dùng chung khi chưa biết ai phụ thuộc chúng.**

### 3.2. Cẩn thận khi xem nội dung kubeconfig

`kubectl config view` thường che những trường xác thực nhạy cảm, còn cờ `--raw` có thể làm lộ credential trong output. Không gửi bản kubeconfig đầy đủ, token hoặc certificate key vào log CI, issue tracker hoặc tài liệu học.

Ngoài ra, kubeconfig có thể chứa **exec credential plugin**: client chạy một chương trình cục bộ để lấy credential. Vì vậy kubeconfig từ nguồn không tin cậy có thể gây rủi ro ngay khi được dùng để kết nối. Chỉ nhận kubeconfig và plugin xác thực từ nguồn đã xác minh theo chính sách tổ chức.

## 4. Đọc context mà không thay đổi cluster

Những lệnh dưới đây hữu ích khi mở một terminal mới, chuyển repository, thay VPN hoặc quay lại việc Kubernetes sau thời gian dài.

### 4.1. Liệt kê toàn bộ context và context đang được chọn

```bash
# Liệt kê tên context, cluster alias, authinfo alias và namespace mặc định
kubectl config get-contexts

# Chỉ in tên current-context
kubectl config current-context

# Xem một context cụ thể trong kubeconfig
kubectl config get-contexts staging-orders
```

Ví dụ output giả định:

```text
CURRENT   NAME                       CLUSTER              AUTHINFO           NAMESPACE
*         staging-orders             staging-cluster      staging-deployer   orders-staging
          production-orders-readonly production-cluster   production-viewer  orders
```

**Dấu `*` là context mặc định hiện tại của kubeconfig, không phải dấu xác nhận đó là môi trường an toàn.** Các giá trị CLUSTER và AUTHINFO đều là bí danh trong tệp. Tên context có thể bị đặt sai hoặc trỏ tới endpoint khác sau khi kubeconfig được cập nhật.

### 4.2. Xem endpoint gắn với context

Trên context hiện đang chọn, có thể xem cấu hình thu gọn:

```bash
kubectl config view --minify

# Chỉ lấy URL API server của context mặc định hiện tại
kubectl config view --minify \
  -o jsonpath='{.clusters[0].cluster.server}{"\n"}'
```

Bạn cần hiểu khác biệt giữa **tên alias** và **API server URL**. Ví dụ alias `staging-cluster` có thể trỏ tới `https://10.0.0.20:6443` hoặc DNS phía sau load balancer; URL này nên khớp với thông tin môi trường do đội hạ tầng cung cấp.

Một tên endpoint có chữ `staging` chỉ là tín hiệu tham khảo, **không phải bằng chứng tuyệt đối**. Có thể có proxy, load balancer, tunnel hoặc cấu hình lỗi. Khi môi trường có yêu cầu kiểm soát cao, đối chiếu endpoint, CA/TLS và dấu hiệu nhận diện được cung cấp qua kênh tin cậy như inventory do nhóm hạ tầng quản lý.

### 4.3. Chọn context cho một lệnh hoặc thay đổi current-context

Hai cách sau **khác nhau**:

```bash
# Cách ưu tiên cho thao tác có thể ảnh hưởng tài nguyên:
# Chỉ định context trên đúng lệnh này, không đổi mặc định.
kubectl --context staging-orders -n orders-staging get deployments

# Thay context mặc định được lưu trong kubeconfig:
kubectl config use-context staging-orders
```

`use-context` sửa lựa chọn hiện hành trong kubeconfig; nó **không** cập nhật cluster hay quyền, nhưng những lệnh tiếp theo không có `--context` sẽ dùng context mới. Trong công việc nhiều cluster, ưu tiên gắn `--context` cho lệnh thay đổi để ý định được hiển thị ngay tại câu lệnh.

Nếu cần đổi namespace mặc định của context:

```bash
kubectl config set-context staging-orders --namespace=orders-staging
```

Lệnh này **chỉnh nội dung kubeconfig**, không tạo namespace mới, không đổi RBAC và không sửa workload. Trên môi trường chia sẻ, nên ưu tiên `-n` trong lệnh thay vì âm thầm thay namespace mặc định.

## 5. “Đúng context” chưa đủ: xác minh cluster thật sự

Một preflight tốt phân biệt ba tầng:

1. **Cấu hình client:** context trỏ cluster alias nào, authinfo alias nào, namespace mặc định nào?
2. **Điểm cuối và tính sẵn sàng của API:** API endpoint có thể kết nối qua mạng/TLS và trả lời yêu cầu hiện tại không?
3. **Danh tính và phạm vi quyền thực tế:** client được API nhận là ai, có quyền đọc/ghi loại đối tượng trong namespace đích không?

```mermaid
flowchart TD
    START["Chuẩn bị thao tác thay đổi"] --> CFG["Kiểm tra kubeconfig / context<br/>cluster alias, user alias, namespace"]
    CFG --> EP["Đối chiếu endpoint, CA và<br/>dấu hiệu cluster với inventory"]
    EP --> NET["Kiểm tra API connectivity<br/>kubectl cluster-info / get nodes"]
    NET --> AUTH["Xác minh danh tính và RBAC<br/>auth whoami / auth can-i"]
    AUTH --> NS["Xác định namespace và<br/>tài nguyên cụ thể"]
    NS --> PREVIEW["Review manifest + server dry-run<br/>+ diff trong cluster đích"]
    PREVIEW --> DECIDE{"Mọi thông tin khớp<br/>và thao tác được phép?"}
    DECIDE -->|Có| APPLY["Thực hiện bằng --context,<br/>-n hoặc namespace rõ ràng"]
    DECIDE -->|Không| STOP["Dừng và xác minh nguyên nhân"]
    APPLY --> VERIFY["Đọc lại workload, event,<br/>rollout, endpoint"]
```

### 5.1. Kiểm tra API endpoint và trạng thái cluster

```bash
# Lệnh chỉ đọc, context được chỉ định rõ
kubectl --context staging-orders cluster-info
kubectl --context staging-orders get nodes -o wide
kubectl --context staging-orders get namespaces
```

`cluster-info` giúp xác định client đang liên hệ control plane nào và một số dịch vụ liên quan. `get nodes` cho thấy Node đã đăng ký và các trạng thái cơ bản. **Hai lệnh không đảm bảo toàn bộ ứng dụng, DNS, CSI, Service dataplane hoặc các Node đều khỏe.** Nếu thiếu quyền đọc Node, `get nodes` có thể bị RBAC từ chối dù cluster vẫn chạy bình thường.

Để xem API server tự báo sẵn sàng, trong môi trường được cấp quyền bạn có thể thử:

```bash
kubectl --context staging-orders get --raw='/readyz'
```

Endpoint `/readyz` là tín hiệu sẵn sàng của **API server**, không phải kiểm tra end-to-end mọi workload. Một phản hồi `ok` chưa chứng minh bạn chọn đúng môi trường. Đối chiếu endpoint, chứng chỉ và thông tin inventory vẫn cần thiết.

### 5.2. Dùng một dấu hiệu cluster do tổ chức xác nhận

Nhiều tổ chức duy trì bảng inventory gồm môi trường, endpoint, CA/trust, account, namespace được phép, tên cluster và các nhãn/định danh xác nhận. Bạn nên so sánh cấu hình `kubectl` với **nguồn đáng tin cậy** đó.

Trong môi trường lab, UID của namespace hệ thống có thể là một dấu hiệu kỹ thuật hỗ trợ phân biệt hai cluster đã tồn tại:

```bash
kubectl --context staging-orders get namespace kube-system \
  -o jsonpath='{.metadata.uid}{"\n"}'
```

UID khác giữa những lần tạo mới namespace/cluster và không phải định danh được ký hay bảo đảm mật mã. **Đừng coi nó là bằng chứng bảo mật độc lập**, cũng đừng yêu cầu mọi người có quyền đọc namespace hệ thống; quyền RBAC có thể không cho phép. Inventory được quản lý đúng vẫn là căn cứ chính.

### 5.3. Xác minh danh tính thật và quyền RBAC

Alias `user: staging-deployer` trong kubeconfig có thể đại diện cho một exec plugin, chứng chỉ hoặc token lấy khi chạy. Alias **không chắc bằng tên người dùng mà API server nhìn thấy**.

Nếu cluster và phiên bản `kubectl` hỗ trợ:

```bash
kubectl --context staging-orders auth whoami
```

Lệnh có thể dùng SelfSubjectReview để hỏi API server về danh tính. Nếu API phiên bản cũ hoặc quyền/chính sách không cho dùng, lệnh có thể lỗi; khi đó kiểm tra định danh qua cơ chế IAM/OIDC và công cụ quản trị được tổ chức chấp thuận. Đừng suy ra “đã được xác thực đúng” chỉ từ tên authinfo.

Kiểm tra quyền đọc và quyền thay đổi **đúng tài nguyên, đúng namespace**:

```bash
# Các lệnh dưới đây chỉ hỏi quyền, không tạo Deployment
kubectl --context staging-orders auth can-i get deployments \
  --namespace orders-staging
kubectl --context staging-orders auth can-i create deployments \
  --namespace orders-staging
kubectl --context staging-orders auth can-i patch deployments \
  --namespace orders-staging
kubectl --context staging-orders auth can-i delete deployments \
  --namespace orders-staging
```

`auth can-i` là kiểm tra ủy quyền hữu ích, nhưng không kiểm tra hết mọi admission webhook, quota, constraint hoặc những hành động mà controller phải thực hiện sau đó. Quyền `create` không tự bảo đảm `patch` hay `delete`; `kubectl apply` thường cần quyền tạo và/hoặc cập nhật/patch tùy tài nguyên và tình trạng hiện có.

**Quan trọng:** trong bài học, quyền rộng hơn chỉ để minh họa câu hỏi. Khi triển khai thực tế, nguyên tắc là **ít quyền cần thiết nhất**. Nếu người dùng không được phép sửa cluster đích, đừng dùng một kubeconfig quản trị mạnh hơn chỉ để bỏ qua quy trình.

## 6. Xác minh namespace và tài nguyên trước khi thay đổi

Địa chỉ API đúng nhưng namespace sai vẫn có thể tác động một dịch vụ khác. Ví dụ `orders-staging` và `orders` có cùng Deployment tên `api`, nhưng tác động rất khác nhau.

```bash
# Xác nhận namespace đích tồn tại
kubectl --context staging-orders get namespace orders-staging

# Xem tài nguyên đúng namespace
kubectl --context staging-orders -n orders-staging get deployments
kubectl --context staging-orders -n orders-staging get services
kubectl --context staging-orders -n orders-staging get pods -o wide

# Kiểm tra một Deployment cụ thể
kubectl --context staging-orders -n orders-staging \
  get deployment orders-api -o yaml
```

Trong output Deployment, quan sát `metadata.name`, `metadata.namespace`, `spec.replicas`, image, labels và selectors, điều kiện `status` cùng thế hệ quan sát. Tài nguyên không tồn tại có thể là **trạng thái đúng trước khi tạo mới**; đừng tự chuyển sang namespace khác chỉ vì lệnh `get` báo `NotFound`.

### 6.1. Tránh hiểu nhầm output rỗng

`kubectl get pods` chỉ hiển thị Pod trong namespace mặc định hiện tại. Khi ra `No resources found`, có ít nhất ba khả năng:

- Không có Pod trong namespace đó.
- Namespace đang chọn không phải namespace bạn muốn xem.
- Bạn đang nhìn đúng namespace nhưng sai cluster/context.

Lệnh `get pods -A` có thể giúp tìm rộng hơn **nếu được cho phép**, nhưng không nên biến nó thành thao tác mặc định trong script thay đổi. Cần quay về xác định rõ đối tượng và phạm vi đích.

### 6.2. Tệp manifest nhiều tài nguyên có thể vượt phạm vi namespace

Một thư mục YAML có thể chứa Deployment, Service, ConfigMap và cả Namespace, ClusterRole, ClusterRoleBinding hoặc CRD. Lệnh:

```bash
kubectl --context staging-orders -n orders-staging apply -f ./manifests/
```

có thể chạm tới **tài nguyên phạm vi cluster**, tùy nội dung. Thêm `-n` không giới hạn tác động của tài nguyên cluster-scoped. Trước khi áp dụng, hãy xem toàn bộ file được chọn, kind, `metadata.namespace`, tên, label và các thay đổi có thể phát sinh từ Helm/Kustomize.

Đặc biệt chú ý các thao tác có tác động rộng: `delete -A`, `delete namespace`, `drain node`, `cordon`, `rollout restart` hàng loạt, `scale --replicas=0`, thay đổi StorageClass hoặc RBAC cluster-wide. Chỉ áp dụng sau khi xác nhận mục tiêu và phạm vi thực tế.

## 7. Preflight thay đổi: xem trước rồi mới áp dụng

Khi đã xác minh cluster, danh tính và namespace, quy trình hợp lý tiếp theo là:

1. Đọc manifest/giá trị Helm/Kustomize dự kiến.
2. Kiểm tra file đúng đích và những tài nguyên cluster-scoped nếu có.
3. Dùng client dry-run khi cần kiểm tra dựng đối tượng cục bộ.
4. Dùng **server-side dry-run** để API server/admission kiểm tra một yêu cầu mà không lưu thay đổi, khi được hỗ trợ.
5. Xem **diff** với trạng thái hiện tại.
6. Xác nhận quyết định thay đổi qua quy trình review rồi áp dụng với context/namespace tường minh.
7. Đọc lại `status`, rollout, event và tín hiệu ứng dụng.

### 7.1. Ví dụ ConfigMap có namespace ghi rõ

Giả sử namespace `orders-staging` đã tồn tại. Lưu `example-configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: rollout-preflight-demo
  namespace: orders-staging
  labels:
    app.kubernetes.io/part-of: orders-staging
data:
  purpose: "preflight example"
  version: "1"
```

ConfigMap chỉ lưu dữ liệu cấu hình không bí mật trong ví dụ này. Với thông tin nhạy cảm, không đặt token/password vào ConfigMap; áp dụng chính sách Secret hoặc hệ thống quản lý bí mật phù hợp.

### 7.2. Kiểm tra manifest mà chưa ghi lên cluster

```bash
# Client dry-run: kiểm tra dựng đối tượng, không lưu vào cluster
kubectl --context staging-orders -n orders-staging \
  apply --dry-run=client -f example-configmap.yaml -o yaml

# Server dry-run: API server áp dụng validation/admission phù hợp,
# nhưng không lưu cấu hình nếu yêu cầu được hỗ trợ.
kubectl --context staging-orders -n orders-staging \
  apply --dry-run=server -f example-configmap.yaml -o yaml
```

**Điểm khác nhau:**

| Cách kiểm tra | Có liên hệ API server? | Điều xác minh được | Giới hạn |
|---|---|---|---|
| `--dry-run=client` | Không ghi đối tượng; mức độ liên hệ server tùy lệnh/discovery | Dựng manifest và một phần validation ở client | Không xác nhận đầy đủ RBAC, admission, quota, trạng thái thực tế |
| `--dry-run=server` | Có | Server validation, quyền và các admission tương thích với dry-run | Có thể bị từ chối nếu webhook không hỗ trợ dry-run; không chạy các controller như một rollout thật |
| `kubectl diff -f ...` | Có | Khác biệt mong muốn giữa đối tượng khai báo và trạng thái hiện hành | Không bảo đảm tác động phụ, dữ liệu, độ sẵn sàng hoặc kết quả cuối của rollout |

Server-side dry-run yêu cầu **namespace đích và API liên quan đã sẵn sàng**; với manifest tạo đồng thời Namespace mới và resource nằm trong namespace đó, việc dry-run cả tập có thể báo namespace chưa tồn tại. Trong trường hợp đó, không bỏ qua lỗi một cách vô điều kiện: cần chia quy trình bootstrap/đối soát theo bước phù hợp.

Các admission webhook phải khai báo/tuân theo khả năng xử lý dry-run. Việc dry-run thành công **chưa phải cam kết rằng bước apply thực sự hay controller phía sau sẽ hoàn tất thành công**.

### 7.3. Xem diff và hiểu mã thoát

```bash
kubectl --context staging-orders -n orders-staging \
  diff -f example-configmap.yaml
```

Với `kubectl diff`, quy ước thông dụng:

- Exit code **0**: không có khác biệt.
- Exit code **1**: có khác biệt.
- Exit code **lớn hơn 1**: có lỗi khi tính diff.

Điều này quan trọng trong CI: nếu script coi mọi exit code khác 0 là hỏng, nó có thể nhầm “có thay đổi cần review” thành “lệnh lỗi”. Ngược lại, không được bỏ qua lỗi thực chỉ để pipeline tiếp tục.

**Diff là bản xem trước, không phải quyết định thay đổi.** Kiểm tra tác động ở workload có trạng thái, volume, migration database, secret, NetworkPolicy hoặc RBAC bằng những tiêu chí bổ sung.

### 7.4. Áp dụng và xác minh sau áp dụng

Chỉ thực hiện trên cluster/namespace được phân quyền và đã qua quy trình review:

```bash
kubectl --context staging-orders -n orders-staging \
  apply -f example-configmap.yaml

kubectl --context staging-orders -n orders-staging \
  get configmap rollout-preflight-demo -o yaml
```

Với Deployment, cần thêm:

```bash
kubectl --context staging-orders -n orders-staging \
  rollout status deployment/orders-api --timeout=180s

kubectl --context staging-orders -n orders-staging \
  get deployments,pods,services -o wide

kubectl --context staging-orders -n orders-staging \
  get events --sort-by=.metadata.creationTimestamp
```

Lệnh rollout chỉ dùng khi Deployment đó tồn tại và bạn vừa có thay đổi liên quan. `rollout status` thành công nghĩa Deployment đạt tiêu chí rollout của Kubernetes, **chưa chứng minh toàn bộ request nghiệp vụ, lưu trữ, mạng hoặc dữ liệu đều đúng**. Kiểm tra health/metric và hành vi thực tế của ứng dụng.

## 8. Tại sao nên dùng --context và -n trong lệnh thay đổi?

So sánh hai câu lệnh:

```bash
# Phụ thuộc ngầm vào current-context và namespace mặc định
kubectl apply -f ./manifests/deployment.yaml

# Hiển thị rõ đích cần thao tác
kubectl --context staging-orders \
  --namespace orders-staging \
  apply -f ./manifests/deployment.yaml
```

Cách thứ hai làm ý định dễ đọc hơn trong shell history, PR script và log CI. Nó cũng giảm nguy cơ nhầm khi một thao tác khác đã đổi current-context. Nhưng **không thay thế review manifest**: nếu file chứa resource cluster-scoped, policy hoặc nhiều namespace, vẫn cần xác minh toàn bộ phạm vi.

### 8.1. Script Bash có điều kiện dừng rõ ràng

Ví dụ dưới đây chỉ **kiểm tra đích**, không tự áp dụng thay đổi. Đặt tại shell Bash của máy quản trị:

```bash
#!/usr/bin/env bash
set -euo pipefail

TARGET_CONTEXT="staging-orders"
TARGET_NAMESPACE="orders-staging"
EXPECTED_CONTEXT="staging-orders"

if [[ "$TARGET_CONTEXT" != "$EXPECTED_CONTEXT" ]]; then
  echo "Context không khớp mục tiêu đã xác nhận" >&2
  exit 1
fi

kubectl config get-contexts "$TARGET_CONTEXT"
kubectl --context "$TARGET_CONTEXT" cluster-info
kubectl --context "$TARGET_CONTEXT" get namespace "$TARGET_NAMESPACE"
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" get deployments
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  auth can-i create configmaps
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  auth can-i patch configmaps

echo "Đã chạy kiểm tra chỉ đọc; hãy đối chiếu cluster và quyền trước khi thay đổi."
```

**Giới hạn quan trọng:** `TARGET_CONTEXT` và `EXPECTED_CONTEXT` ở ví dụ đều là chuỗi do tác giả đặt, nên phép so sánh chỉ chống sai biến nhập liệu; nó **không xác thực danh tính cluster**. Trong hệ thống thật, kết hợp endpoint/CA với inventory tin cậy, quyền người chạy và quy trình xác nhận ngoài script. Hơn nữa, `kubectl auth can-i` thường trả output `yes` hoặc `no`; script trên chưa tự diễn giải `no` thành lỗi buộc dừng, vì đây là bản minh họa các bước quan sát. Script tự động chặn thay đổi cần kiểm tra và xử lý output quyền rõ ràng.

### 8.2. PowerShell: cú pháp biến khác Bash

Trên Windows/PowerShell, một cách đọc đơn giản:

```powershell
$TargetContext = "staging-orders"
$TargetNamespace = "orders-staging"

kubectl config get-contexts $TargetContext
kubectl --context $TargetContext cluster-info
kubectl --context $TargetContext get namespace $TargetNamespace
kubectl --context $TargetContext -n $TargetNamespace get deployments
kubectl --context $TargetContext -n $TargetNamespace auth can-i create configmaps
```

Khi viết script PowerShell chạy thật, cần kiểm tra mã thoát `$LASTEXITCODE` sau các lệnh ngoài shell và dừng khi lỗi; đừng giả định `$?` luôn biểu diễn đầy đủ ý nghĩa kết quả của một CLI bên ngoài.

### 8.3. Helm và CI/CD có lựa chọn context riêng

Khi dùng Helm:

```bash
helm --kube-context staging-orders --namespace orders-staging \
  list
```

Helm dùng cờ `--kube-context` thay vì `kubectl --context` trong ví dụ trên. Tương tự, GitOps/CI có thể dùng kubeconfig hoặc service account riêng; việc bạn chọn context đúng trong terminal cá nhân **không tự bảo đảm pipeline sẽ áp dụng lên cluster đó**. Cần kiểm tra cả cấu hình đích và quyền chạy thực tế của pipeline.

## 9. Thực hành có kiểm soát trên kind: hai context và một đích thay đổi

Lab này chỉ yêu cầu **một cluster kind local được bạn tạo riêng**. Nếu đã có cluster lab riêng được cấp quyền, bạn có thể bỏ bước tạo kind và thay tên context cho phù hợp. Mục tiêu là thao tác chọn context chính xác; không cần production hoặc quyền quản trị trên cluster công ty.

### 9.1. Điều kiện và lưu ý

Bạn cần:

- `kubectl` và `kind` trên máy.
- Docker hoặc container engine được kind hỗ trợ, cùng tài nguyên CPU/RAM/đĩa cho một cluster lab.
- Quyền tạo/xóa cluster local và khả năng kéo Node image cần thiết.
- Không có cluster kind tên `context-safety-lab` đang được người khác dùng.

Kiểm tra trước:

```bash
kubectl version --client
kind version
kind get clusters
```

Chỉ khi xác nhận chưa có cluster cùng tên do người khác sở hữu, tạo:

```bash
kind create cluster --name context-safety-lab
```

Sau khi tạo, kind thường thêm context `kind-context-safety-lab` vào kubeconfig và có thể đặt nó làm current-context. **Đừng dựa vào việc kind tự chọn context**; các bước sau dùng tên context rõ ràng.

### 9.2. Đọc và đối chiếu đích lab

```bash
kubectl config get-contexts
kubectl config current-context
kubectl config get-contexts kind-context-safety-lab

kubectl --context kind-context-safety-lab cluster-info
kubectl --context kind-context-safety-lab get nodes -o wide
kubectl --context kind-context-safety-lab get namespaces
```

Ghi lại:

- Tên context lab.
- Alias cluster/user context dùng.
- API endpoint mà cluster báo.
- Node Ready hay không.
- Namespace mặc định của context (nếu có).

Với một cluster khác có tên gần giống, **không lấy tên context làm căn cứ duy nhất**. Trong lab, xem thêm namespace `kube-system` và các thông tin kubeconfig của cluster bạn vừa tạo để xác nhận.

### 9.3. Chỉ tạo namespace lab khi đích đã được xác nhận

Namespace `context-guard-lab` dùng riêng cho bài thực hành. Trước khi tạo, kiểm tra:

```bash
kubectl --context kind-context-safety-lab get namespace context-guard-lab
```

Nếu thấy `NotFound` đúng như kỳ vọng và bạn chắc chắn cluster vừa tạo là lab của mình, tạo namespace:

```bash
kubectl --context kind-context-safety-lab \
  create namespace context-guard-lab

kubectl --context kind-context-safety-lab \
  get namespace context-guard-lab
```

Nếu namespace **đã tồn tại** hoặc chứa tài nguyên của người khác, không dùng nó cho lab; chọn namespace riêng khác do bạn sở hữu và thay toàn bộ ví dụ tương ứng. Lệnh `create namespace` là một thay đổi cluster, nên vẫn cần đích được xác nhận trước.

### 9.4. Tạo file ConfigMap để thực hành dry-run và diff

Lưu `context-guard.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: context-guard-demo
  namespace: context-guard-lab
  labels:
    app.kubernetes.io/part-of: context-safety-lab
data:
  purpose: "verify-context-and-namespace"
  owner: "kubernetes-learning-lab"
```

Đây là ConfigMap không chứa bí mật. Đọc lại `kind`, `metadata.name` và `metadata.namespace` trước khi gửi tới cluster.

Kiểm tra quyền và dry-run:

```bash
kubectl --context kind-context-safety-lab \
  auth can-i create configmaps -n context-guard-lab

kubectl --context kind-context-safety-lab -n context-guard-lab \
  apply --dry-run=server -f context-guard.yaml -o yaml

kubectl --context kind-context-safety-lab -n context-guard-lab \
  diff -f context-guard.yaml
```

Đến đây **chưa có ConfigMap nào được lưu do dry-run/diff**. `diff` có thể trả exit code 1 để báo có thay đổi — đó là kết quả bình thường cần xem. Nếu dry-run bị từ chối, dừng kiểm tra lý do trước khi quyết định tiếp.

Áp dụng đúng đích sau khi đã đối chiếu:

```bash
kubectl --context kind-context-safety-lab -n context-guard-lab \
  apply -f context-guard.yaml

kubectl --context kind-context-safety-lab -n context-guard-lab \
  get configmap context-guard-demo -o yaml

kubectl --context kind-context-safety-lab -n context-guard-lab \
  diff -f context-guard.yaml
```

Sau khi apply, lần diff sau thường không còn thay đổi nếu manifest và object hiện hành khớp. Nếu có hệ thống quản lý cấu hình khác đồng thời chỉnh object, kết quả có thể khác. Tình huống này minh họa nguyên tắc **đích đúng + kiểm tra trước + đối soát sau**.

### 9.5. Thử kiểm soát khi context không tồn tại

Không cần thêm cluster thứ hai để thấy lỗi chọn context. Gọi một context cố tình không tồn tại:

```bash
kubectl --context context-khong-ton-tai \
  get pods -n context-guard-lab
```

Lệnh phải báo lỗi không tìm thấy context trong kubeconfig, và **không nên lặng lẽ quay về current-context**. Trong script hoặc pipeline, lỗi này phải làm dừng thao tác thay đổi, không được tự loại bỏ cờ `--context` rồi chạy lại.

Tương tự, thử truy vấn namespace sai bằng **lệnh chỉ đọc**:

```bash
kubectl --context kind-context-safety-lab \
  get configmap context-guard-demo -n default
```

Nếu nhận `NotFound`, điều đó không có nghĩa ConfigMap chưa được tạo: nó đang nằm trong `context-guard-lab`. Đây là bài học quan trọng khi xem log hoặc chẩn đoán workload.

### 9.6. Dọn dẹp đúng cluster

Chỉ khi cluster `context-safety-lab` và namespace `context-guard-lab` đều do bạn tạo cho bài:

```bash
# Xác nhận lại đích trước khi xóa
kubectl --context kind-context-safety-lab cluster-info
kubectl --context kind-context-safety-lab -n context-guard-lab \
  get configmaps

# Chỉ xóa ConfigMap của lab
kubectl --context kind-context-safety-lab -n context-guard-lab \
  delete configmap context-guard-demo

# Nếu namespace này chỉ phục vụ lab và không có resource khác
kubectl --context kind-context-safety-lab \
  delete namespace context-guard-lab

# Chỉ xóa cluster kind nếu nó được tạo riêng cho lab và không chứa dữ liệu cần giữ
kind delete cluster --name context-safety-lab
```

Xóa namespace xóa các tài nguyên trong phạm vi namespace đó; xóa cluster kind là hành động rộng hơn, loại bỏ **toàn bộ cluster local** có tên đó. Không dùng lệnh dọn dẹp trên cluster có người khác sử dụng.

## 10. Lỗi thường gặp khi chọn context và cách chẩn đoán

| Triệu chứng | Khả năng cần kiểm tra | Bước tiếp theo |
|---|---|---|
| `current-context is not set` | Kubeconfig chưa có lựa chọn mặc định | `kubectl config get-contexts`; chỉ định `--context` đúng |
| `context ... does not exist` | Tên context sai hoặc file kubeconfig không chứa context | Kiểm tra `--kubeconfig`, `KUBECONFIG` và context có trong file |
| `The connection to the server ... was refused` | API endpoint không nhận kết nối, cluster dừng hoặc proxy/VPN sai | Xem endpoint, mạng, cluster status; không tự đổi context sang môi trường khác |
| `i/o timeout` hoặc lỗi DNS | API endpoint không truy cập được từ máy | Kiểm tra DNS, VPN, routing, firewall và địa chỉ API |
| `x509: certificate signed by unknown authority` | Không khớp CA/TLS hoặc kết nối nhầm endpoint | Xác thực kubeconfig và CA từ nguồn tin cậy; không tắt TLS verification |
| `Unauthorized` | Credential không hợp lệ, hết hạn hoặc thiếu xác thực | Kiểm tra plugin/IAM/session, token/certificate theo quy trình |
| `Forbidden` | Danh tính có thể đã được xác thực nhưng RBAC/admission từ chối | `kubectl auth can-i`, Role/RoleBinding và policy theo quyền |
| `namespace ... not found` | Namespace chưa tồn tại hoặc sai tên/cluster | Kiểm tra tên, context, namespace; không tự tạo trong production |
| `No resources found` | Sai namespace, sai context hoặc thật sự rỗng | Kiểm tra `-n`, `get-contexts` và inventory đích |
| `kubectl top` không có metric | Metrics API/Metrics Server chưa có hoặc lỗi | Kiểm tra add-on và APIService; không quy kết context sai ngay |
| Manifest được apply nhưng rollout kẹt | Controller đã nhận cấu hình nhưng Pod không Ready | Xem Deployment status, Pod events, image, scheduling, readiness |
| Thao tác đã thành công nhưng sai cluster | Context mặc định sai hoặc kubeconfig bị thay | Đối chiếu audit log/change record; xử lý sự cố theo quy trình và xác minh phạm vi tác động |

### 10.1. Phân biệt lỗi kết nối, xác thực và phân quyền

`kubectl cluster-info` có thể lỗi vì không liên lạc được với API; `Unauthorized` biểu thị vấn đề xác thực; `Forbidden` thường cho biết yêu cầu bị từ chối theo quyền hoặc chính sách áp dụng. Ba nhóm lỗi cần hướng xử lý khác nhau.

**Không bỏ qua lỗi bằng `--insecure-skip-tls-verify`.** Làm như vậy đánh mất bước xác thực danh tính API endpoint qua TLS và có thể khiến client kết nối đến một đích không tin cậy. Sửa CA, hostname hoặc endpoint theo thông tin chuẩn của môi trường.

### 10.2. Không tự “sửa” bằng cách bỏ cờ --context

Một script gặp lỗi `context not found` rồi chạy lại `kubectl apply` **không có `--context`** rất nguy hiểm: lệnh có thể đi tới cluster mặc định khác. Quy tắc nên áp dụng là **preflight thất bại thì dừng** và điều tra cấu hình, không tiếp tục với đích không xác định.

Tương tự, nếu namespace đích không tồn tại, không tự chọn namespace `default` hay namespace có tên gần giống để “chạy cho được”. Hãy xác minh namespace từ yêu cầu thay đổi hoặc bảng inventory đã phê duyệt.

## 11. Hành vi bất đồng bộ: kiểm tra lại sau khi thay đổi

Ngay cả khi context, namespace và RBAC đều chính xác, Kubernetes vẫn hoạt động theo **trạng thái mong muốn**. `kubectl apply` gửi cấu hình; các controller, scheduler, kubelet và thành phần networking/storage sẽ tiếp tục đối soát sau đó.

Ví dụ Deployment đặt `replicas: 3`:

```mermaid
sequenceDiagram
    participant O as Operator / CI
    participant A as kube-apiserver của context đích
    participant C as Deployment / ReplicaSet controllers
    participant S as Scheduler / kubelet
    O->>A: apply Deployment (spec.replicas=3)
    A-->>O: API chấp nhận cấu hình
    A-->>C: Desired state thay đổi
    C->>A: Tạo ReplicaSet / các Pod
    A-->>S: Pod cần gán Node và chạy
    S->>A: Pod status / readiness
    O->>A: get deployment, rollout status, events
    A-->>O: Trạng thái quan sát mới nhất
```

Nếu `kubectl apply` thành công nhưng `status.readyReplicas=1`, nguyên nhân có thể là image pull lỗi, quota, CPU/RAM thiếu, readiness không đạt hoặc volume chưa mount. **Đừng coi thao tác chọn context thành công là đủ xác nhận phát hành.**

Các câu hỏi nên đặt sau thay đổi:

- `metadata.generation` và `status.observedGeneration` cho biết controller đã quan sát phiên bản spec mới nhất chưa?
- Số replica Ready/Available có đạt mục tiêu không?
- Pod được scheduler gán tới Node nào? Có Pod `Pending`, `CrashLoopBackOff` hoặc `ImagePullBackOff` không?
- Service/EndpointSlice có backend sẵn sàng? DNS, network policy và routing hoạt động không?
- Nếu có PVC, volume đã `Bound` và mount được chưa? Dữ liệu có cần rollback hay khôi phục riêng không?
- Tỷ lệ lỗi, latency, metric nghiệp vụ và cảnh báo có trong ngưỡng chấp nhận không?

Đây là phần nối trực tiếp quy trình kubeconfig với vận hành rollout, giám sát và sửa sự cố của Kubernetes.

## 12. Quy trình dành cho đội nhóm và tự động hóa

Một người có thể nhớ đổi context, nhưng môi trường nhiều nhóm hoặc CI/CD cần cơ chế dễ review và lặp lại. Một cách tổ chức:

| Bước | Bằng chứng cần lưu/đọc | Lý do |
|---|---|---|
| Chỉ định môi trường mục tiêu | Cluster ID/endpoint từ inventory, context hoặc kubeconfig dành riêng cho môi trường | Tránh suy luận từ tên nhánh/repo |
| Chỉ định danh tính triển khai | ServiceAccount/IAM/OIDC principal có quyền tối thiểu | Giảm phạm vi ảnh hưởng nếu sai đích |
| Chỉ định namespace/tài nguyên | Manifest và namespace được review, danh sách cluster-scoped resources | Tránh rơi vào `default` hoặc tác động rộng |
| Kiểm tra môi trường trước mutation | Đọc API/Node/namespace, quyền, thông tin cluster | Phát hiện lệch cấu hình sớm |
| Preview thay đổi | Server dry-run, diff, kết quả render Helm/Kustomize | Giúp reviewer thấy cái gì sẽ khác |
| Áp dụng có kiểm soát | Lệnh tường minh `--context`, `-n` / kubeconfig riêng cho job | Dễ truy xuất đích và tái hiện |
| Xác minh trạng thái | Rollout, Pod, Events, Service, metric ứng dụng | Đánh giá hành vi thực tế, không chỉ phản hồi API |
| Ghi nhận kết quả | Audit log, phiên bản manifest, quyết định rollback nếu có | Dễ điều tra và phục hồi |

### 12.1. Không để production và staging dùng chung quyền cao

Kể cả khi script có guard context, một kubeconfig có quyền cluster-admin trên nhiều cluster vẫn tạo rủi ro lớn nếu cấu hình sai. Cách giảm rủi ro:

- Tách credential theo môi trường, ưu tiên danh tính ngắn hạn và RBAC tối thiểu.
- Hạn chế quyền ghi production cho pipeline/phê duyệt phù hợp, không cấp rộng cho môi trường local.
- Dùng kubeconfig/CI secret scope riêng, tránh log token và tránh upload kubeconfig nguyên vẹn.
- Với thao tác có rủi ro cao, yêu cầu review danh sách tài nguyên cùng namespace và diff trước khi áp dụng.
- Kết hợp admission policy, policy-as-code hoặc quyền cluster-scoped riêng khi hệ thống cần lớp bảo vệ thêm.

### 12.2. Phân biệt xác nhận của con người và xác nhận kỹ thuật

Preflight có thể chứng minh API server nhận credential và tài nguyên tồn tại, nhưng **không thể tự chứng minh “đây chính là môi trường mà yêu cầu thay đổi đã được phê duyệt”** nếu không có nguồn đối chiếu đáng tin cậy. Vì vậy nên giữ mối liên hệ giữa ticket/PR, inventory môi trường, context/kubeconfig và danh tính triển khai.

Trong CI/CD, tránh script tự chọn context đầu tiên có tên chứa `prod` hoặc `staging`. Chỉ định chính xác cluster ID/endpoint và credential đã được gán cho job, rồi dừng nếu bất kỳ tiền điều kiện nào không khớp.

## 13. Tình huống tổng hợp: phát hành Deployment sang staging

Giả sử nhóm yêu cầu cập nhật `orders-api` từ image `v2.3.0` lên `v2.3.1` trên cluster staging, namespace `orders-staging`. Workload có Deployment, Service, ConfigMap và HPA.

**Bước 1 – Xác nhận đích:** đọc yêu cầu thay đổi, xem inventory của nhóm hạ tầng, kiểm tra `kubectl config get-contexts staging-orders` và địa chỉ API. Chỉ định `--context staging-orders` trong toàn bộ lệnh.

**Bước 2 – Xác nhận namespace và danh tính:** `kubectl --context staging-orders get namespace orders-staging`, `auth whoami` khi khả dụng, `auth can-i patch deployments -n orders-staging`. Nếu quyền thiếu, yêu cầu đúng quy trình cấp quyền.

**Bước 3 – Kiểm tra hệ thống hiện tại:** đọc Deployment, Pod Ready, Service, EndpointSlice, HPA và Events. Nếu workload đang lỗi trước phát hành, ghi nhận để tránh nhầm nguyên nhân với thay đổi mới.

**Bước 4 – Review manifest:** kiểm tra image tag/digest, requests/limits, readiness, chiến lược rollout, biến cấu hình; kiểm tra không có CRD/ClusterRole/Namespace ngoài phạm vi. Lưu ý HPA có thể quản lý số replica, vì vậy không tự ép `spec.replicas` trong pipeline theo một giá trị xung đột.

**Bước 5 – Preview:** chạy server dry-run và diff bằng context/namespace đích; nếu có lỗi admission hoặc schema, sửa manifest thay vì bỏ kiểm tra.

**Bước 6 – Áp dụng và quan sát:** theo dõi `kubectl rollout status`, `get pods`, `describe deployment`, Events và metric ứng dụng. Với image không hợp lệ, Kubernetes có thể tiếp tục thử nhưng không tự “sửa” tag; cần sửa cấu hình hoặc rollback theo quy trình.

**Bước 7 – Ghi nhận:** cập nhật kết quả thay đổi, đường dẫn commit/manifest và bằng chứng rollout/kiểm tra nghiệp vụ để người khác biết chính xác cluster, namespace và phiên bản đã triển khai.

Chuỗi công việc này thể hiện mục đích thực sự của việc chọn context an toàn: **mỗi thay đổi tới đúng nơi, đúng quyền, đúng tài nguyên và được kiểm chứng đến khi workload đáp ứng trạng thái mong muốn**.

## 14. Tự kiểm tra

### Câu hỏi ngắn

1. Một kubeconfig có hai cluster, ba user và bốn context. Context chứa những thành phần nào và `current-context` có vai trò gì?
2. Tại sao context tên `prod-readonly` không chứng minh tài khoản không thể sửa production?
3. `kubectl config use-context staging-orders` khác gì với `kubectl --context staging-orders get pods`?
4. Nếu `kubectl get pods` trả `No resources found`, ba khả năng nào cần kiểm tra trước khi kết luận cluster không có Pod?
5. Vì sao `--namespace orders-staging` không bảo vệ được một thao tác tạo ClusterRole?
6. `kubectl auth whoami` cho biết điều gì khác với tên user alias trong kubeconfig?
7. Vì sao `kubectl diff` trả exit code 1 không nhất thiết là lỗi?
8. Server-side dry-run đã qua có chứng minh Deployment sẽ có đủ Pod Ready không? Vì sao?
9. Vì sao không nên dùng `--insecure-skip-tls-verify` để “sửa nhanh” lỗi chứng chỉ?
10. Khi context không tồn tại, script có nên bỏ `--context` và thử lại lệnh apply không?

### Bài tập phân tích lỗi

| Tình huống | Điều cần làm trước |
|---|---|
| Bạn đang ở repo staging nhưng current-context là production | Dừng mutation, chọn tường minh staging context và xác minh cluster |
| Context `staging-orders` có cluster alias `test` | Đối chiếu API endpoint/CA với inventory; alias không đủ để kết luận |
| `kubectl --context staging-orders get nodes` bị `Forbidden` | Kiểm tra RBAC; đừng kết luận Node hỏng hoặc tự cấp quyền cao |
| `kubectl -n orders-staging get pods` rỗng | Xác nhận context, namespace và workload/selector đúng |
| `kubectl apply --dry-run=server` lỗi Namespace chưa tồn tại | Xác nhận quy trình tạo Namespace trước; không áp dụng mù vào namespace khác |
| `kubectl diff` hiển thị thay đổi ClusterRole ngoài ý định | Dừng để review phạm vi cluster-scoped và quyền phê duyệt |
| Apply Deployment thành công nhưng Pod mới `ImagePullBackOff` | Điều tra image/registry, Events, rollout; không coi API success là rollout success |
| HPA thay đổi replica sau khi pipeline apply Deployment | Xác định HPA đang quản lý `spec.replicas`; tránh hai nguồn ghi xung đột |

### Bài tập thực hành nâng cao

Trong lab ở mục 9, hãy trả lời bằng lệnh và bằng chứng:

- Từ một context bất kỳ, chỉ dùng lệnh **đọc**, làm sao biết API server endpoint đang chọn?
- Làm sao gửi `get configmap context-guard-demo` tới đúng cluster/namespace **mà không sửa current-context**?
- Làm sao tạo một bản xem trước của ConfigMap được API server kiểm tra, chưa lưu vào cluster?
- Làm sao phân biệt kết quả `NotFound` vì nhầm namespace với `context does not exist` vì nhầm kubeconfig?
- Sau một lần `apply`, phải kiểm tra điều gì để chứng minh object đã tồn tại ở đúng namespace?

## 15. Tổng kết

**Context là lựa chọn client gồm cluster, danh tính xác thực và namespace mặc định; kubeconfig là nơi lưu các lựa chọn đó.** `kubectl` không tự hiểu môi trường từ repo hoặc tên manifest. Trước khi thay đổi, hãy xác định context/kubeconfig, đối chiếu API endpoint và danh tính cluster với nguồn tin cậy, xác minh namespace, tài nguyên và quyền thực tế.

Ưu tiên **`--context` và `--namespace` tường minh** cho thao tác có thể gây thay đổi; xem manifest, chạy server-side dry-run và diff khi phù hợp, rồi xác minh trạng thái sau khi áp dụng. Hãy nhớ tên context chỉ là bí danh, `-n` không hạn chế tài nguyên cluster-scoped và việc API chấp nhận một thay đổi không đồng nghĩa Pod/Deployment/Service đã sẵn sàng.

Thói quen này là nền tảng để triển khai, cập nhật, giám sát, autoscaling và khắc phục sự cố Kubernetes theo **trạng thái mong muốn**, với khả năng kiểm soát phạm vi và quyền thao tác an toàn hơn.
