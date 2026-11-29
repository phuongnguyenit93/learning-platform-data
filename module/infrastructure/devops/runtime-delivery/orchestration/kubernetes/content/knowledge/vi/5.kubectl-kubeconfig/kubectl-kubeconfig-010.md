# Giới hạn quyền và bảo vệ kubeconfig khi làm việc nhiều môi trường

## 1. Mục tiêu và tình huống thực tế

Khi vận hành Kubernetes, một kỹ sư có thể đồng thời truy cập các cluster **development**, **staging** và **production**. Chỉ một lệnh `kubectl apply` hoặc `kubectl delete` chạy nhầm context cũng có thể ảnh hưởng workload ngoài ý muốn. Một tệp kubeconfig bị lộ còn có thể trao cho người khác khả năng xác thực vào cluster với quyền của danh tính nằm trong tệp.

Bài học thuộc chương **kubectl và kubeconfig** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Trong toàn bộ quá trình triển khai, cập nhật, giám sát và khắc phục sự cố Pod, Deployment, Service, networking, storage, scheduling, RBAC và autoscaling, mục tiêu là chỉ tác động lên **đúng cluster, đúng namespace, bằng đúng danh tính và đúng mức quyền**.

Sau khi học, bạn có thể:

- Giải thích kubeconfig gồm `clusters`, `users`, `contexts` và `current-context`; phân biệt lựa chọn đích với quyền được cấp.
- Dùng `--kubeconfig`, `--context` và `--namespace` để chọn môi trường rõ ràng; nhận biết rủi ro khi ghép nhiều tệp cấu hình hoặc thay context mặc định.
- Kiểm tra quyền thực tế bằng `kubectl auth can-i`, thiết kế Role/RoleBinding cho ServiceAccount theo nguyên tắc **đặc quyền tối thiểu** (*least privilege*).
- Bảo vệ thông tin xác thực trong kubeconfig, phát hiện rủi ro từ `exec` credential plugin và kết nối TLS thiếu kiểm chứng.
- Chuẩn bị quy trình kiểm tra trước thay đổi, xử lý lỗi `Unauthorized` / `Forbidden` / sai context và thu hồi quyền khi cần.

**Giới hạn thực hành:** Những tên context, cluster, API endpoint, người dùng và namespace dưới đây chỉ là **ví dụ**. Không chạy lệnh ghi/xóa vào môi trường production nếu chưa xác nhận danh tính, đích và quy trình thay đổi của tổ chức. Bạn không cần quyền quản trị cluster để thực hiện phần kiểm tra chỉ đọc.

## 2. Kubeconfig xác định “đi đâu” và “dùng danh tính nào”

Kubeconfig là tệp cấu hình để các client như `kubectl` tìm API server, kiểm tra kết nối và lấy thông tin xác thực. Mặc định, `kubectl` tìm cấu hình ở `~/.kube/config` trên Linux/macOS hoặc trong thư mục `.kube` của home người dùng trên Windows, trừ khi được chỉ định cách khác.

Một kubeconfig thường có bốn phần chính:

| Thành phần | Chức năng | Ví dụ thông tin |
| --- | --- | --- |
| `clusters[]` | Mô tả API endpoint và thông tin kiểm tra chứng chỉ TLS | `server`, `certificate-authority` / `certificate-authority-data` |
| `users[]` (AuthInfo) | Chỉ ra phương thức xác thực cho client | Client certificate/key, token hoặc `exec` plugin |
| `contexts[]` | Ghép **cluster + user + namespace mặc định** thành lựa chọn sử dụng | `dev-team-a` → cluster dev, identity dev, namespace team-a |
| `current-context` | Context được sử dụng khi lệnh không chỉ định `--context` | `dev-team-a` |

Ví dụ **cấu trúc minh họa**, không phải cấu hình chạy thực tế:

```yaml
apiVersion: v1
kind: Config
clusters:
  - name: dev-cluster
    cluster:
      server: https://api.dev.example.invalid
      certificate-authority: /secure/path/dev-ca.pem
users:
  - name: dev-identity
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        command: approved-sso-helper
        interactiveMode: IfAvailable
contexts:
  - name: dev-team-a
    context:
      cluster: dev-cluster
      user: dev-identity
      namespace: team-a
current-context: dev-team-a
```

`approved-sso-helper` chỉ là tên giả định để minh họa cấu trúc `exec`; **không cài hoặc chạy** một chương trình mang tên này. Trong thực tế, công cụ SSO phải do tổ chức phân phối và được tin cậy.

Sơ đồ quan hệ:

```mermaid
flowchart LR
    cmd["kubectl + flags"] --> cfg["Kubeconfig"]
    cfg --> ctx["Context đã chọn"]
    ctx --> clu["Cluster: API server + CA"]
    ctx --> usr["User/AuthInfo: chứng chỉ, token, SSO"]
    ctx --> ns["Namespace mặc định"]
    usr --> authn["API server xác thực: Bạn là ai?"]
    clu --> authn
    authn --> authz["Authorization/RBAC: Bạn được làm gì?"]
    ns --> req["Yêu cầu thao tác lên resource"]
    authz --> req
```

**Điểm cần nhớ:** Một context là cách client chọn endpoint, danh tính và namespace mặc định; tên context **không phải quyền bảo mật**. Bạn có thể đặt context tên `prod-readonly`, nhưng nếu danh tính thực tế được cấp quyền ghi qua RBAC, tên gọi đó không ngăn được thay đổi. Ngược lại, cấu hình đúng endpoint không bảo đảm bạn có quyền truy cập resource.

### 2.1. Xác thực và phân quyền là hai bước riêng

1. **Authentication (xác thực):** API server xác định danh tính request qua chứng chỉ client, bearer token, OIDC/exec credential plugin hoặc cơ chế được cluster cấu hình. Danh tính có thể mang tên user, nhóm hoặc ServiceAccount.
2. **Authorization (phân quyền):** API server xác định liệu danh tính đó có được thực hiện *verb* cụ thể trên *resource* và *namespace* hay không. RBAC là một cơ chế authorization phổ biến; một số cluster có thể kết hợp cơ chế khác.
3. **Admission:** Sau xác thực/phân quyền, các policy và admission controller có thể tiếp tục kiểm tra hoặc điều chỉnh một yêu cầu ghi, ví dụ quy tắc Pod Security và validation webhook.

Kubeconfig là đầu vào của client, còn **RBAC được thực thi ở phía API server**. Không thể nâng quyền thực chỉ bằng cách sửa tên context, đổi namespace mặc định hoặc tạo alias kubeconfig.

## 3. Tránh nhầm cluster, context và namespace

### 3.1. Kiểm tra trước mọi thao tác

Các lệnh chỉ đọc cơ bản:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl config view --minify
```

- `get-contexts` cho biết các context và dấu `*` ở context mặc định đang chọn.
- `current-context` trả về tên context hiện tại.
- `view --minify` hiển thị phần cấu hình liên quan context được chọn, giúp xác nhận cluster, user và namespace mặc định; **đừng tự động chia sẻ toàn bộ output** vì cấu hình có thể chứa thông tin nội bộ.

Để xem **địa chỉ API server** mà context đang trỏ đến:

```bash
kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}'
```

Nếu chưa có current context hoặc cấu hình thiếu thông tin, lệnh JSONPath có thể không cho kết quả mong đợi. Trong quy trình an toàn, kiểm tra thêm tên cụm và endpoint đã được tổ chức xác nhận; chỉ dựa vào tên context có thể bị đánh lừa bởi alias đặt sai.

### 3.2. Ưu tiên chọn đích rõ ràng cho từng lệnh

Giả sử tổ chức có các context `dev-team-a`, `staging-team-a` và `prod-team-a`. Khi muốn đọc Deployment trong dev:

```bash
kubectl --context=dev-team-a --namespace=team-a get deployments
kubectl --context=dev-team-a --namespace=team-a get pods -o wide
kubectl --context=dev-team-a cluster-info
```

Khi chỉ kiểm tra production, nêu rõ cả ba tham số liên quan:

```bash
kubectl --context=prod-team-a --namespace=payments get deployments
```

Cú pháp `--context` và `--namespace` là global flags của `kubectl`; bạn có thể đặt chúng trước subcommand để dễ nhận diện đích. Trong tài liệu tự động hóa, việc luôn truyền tường minh context và namespace làm cho các lệnh ít phụ thuộc vào cấu hình mặc định của máy đang chạy.

**Phân biệt ba phạm vi:**

- **Cluster:** API server và toàn bộ tài nguyên do cụm quản lý.
- **Context:** lựa chọn endpoint + danh tính + namespace mặc định cho client.
- **Namespace:** phạm vi tên và nhiều chính sách truy cập đối với resource *namespaced*. Namespace **không** tự tạo ranh giới cách ly mạng, node hoặc bảo mật tuyệt đối; cần RBAC, NetworkPolicy, admission và các cơ chế khác.

### 3.3. Tránh thay đổi mặc định ngoài ý muốn

Các lệnh sau **thay cấu hình được lưu** và có thể làm các lệnh tiếp theo tác động sang đích khác:

```bash
kubectl config use-context staging-team-a
kubectl config set-context --current --namespace=team-b
```

Chỉ thực hiện khi thực sự muốn đổi lựa chọn mặc định. Với lệnh có tác dụng mạnh hoặc script CI, dùng `--context=...` và `--namespace=...` trực tiếp sẽ minh bạch hơn. Khi phải đổi context, đọc lại `kubectl config current-context` trước lệnh ghi kế tiếp.

Một alias shell chỉ đổi tên lệnh, không phải cơ chế phân quyền. Lệnh `kubectl config rename-context` cũng chỉ thay tên context; không làm thay đổi thực quyền.

## 4. Tách kubeconfig giữa development, staging và production

### 4.1. Một tệp chung hay nhiều tệp?

Có thể tổ chức mỗi môi trường trong một tệp độc lập (ví dụ `config-dev.yaml`, `config-staging.yaml`, `config-prod.yaml`) và chỉ nạp tệp cần thiết trong từng phiên làm việc. Điều này giảm khả năng truy cập nhầm môi trường khi không cần, dù không thay thế RBAC hoặc quản lý credential.

Khi muốn dùng **chính xác một tệp** mà không ghép cấu hình từ các nguồn khác, chỉ định:

```bash
kubectl --kubeconfig=./config-dev.yaml config get-contexts
kubectl --kubeconfig=./config-dev.yaml --context=dev-team-a --namespace=team-a get pods
```

`--kubeconfig` yêu cầu `kubectl` dùng tệp chỉ định. Điều kiện tiên quyết là tệp đó có đủ khai báo cluster, user và context tương ứng; dùng tên tệp có ý nghĩa giúp tránh nhập sai đường dẫn.

### 4.2. Hiểu `KUBECONFIG` và cơ chế ghép nhiều tệp

Biến môi trường `KUBECONFIG` có thể chứa danh sách nhiều đường dẫn, nối bằng ký tự phân cách của hệ điều hành:

**Linux/macOS (Bash):**

```bash
export KUBECONFIG="$HOME/.kube/config-dev:$HOME/.kube/config-staging"
kubectl config get-contexts
```

**Windows (PowerShell):**

```powershell
$env:KUBECONFIG = "$HOME\.kube\config-dev;$HOME\.kube\config-staging"
kubectl config get-contexts
```

Trên Linux/macOS dùng dấu `:`, trên Windows dùng dấu `;`. Các tệp được **ghép** theo quy tắc precedence của kubeconfig: khi trùng tên map key hoặc giá trị đã được đặt, mục trong tệp được xử lý trước thường chiếm ưu tiên. Vì vậy, hai tệp có cùng tên `clusters`, `users` hoặc `contexts` có thể cho kết quả khác với điều bạn dự đoán khi nhìn một tệp riêng lẻ.

Khi cần kiểm tra kết quả ghép:

```bash
kubectl config get-contexts
kubectl config view --minify
```

**Không** suy ra danh tính thực tế chỉ từ tên tệp hoặc tên context. Nếu tổ chức cần cô lập rủi ro chặt chẽ giữa môi trường, ưu tiên dùng `--kubeconfig` trỏ tới **một cấu hình đã kiểm soát**, kèm `--context` và namespace rõ ràng.

### 4.3. Khác biệt giữa kubeconfig và thông tin xác thực

Thông tin `users` trong kubeconfig có thể lưu trực tiếp token, chứng chỉ/key hoặc chỉ ra nơi lấy credential qua `exec`/công cụ ngoài. Hai kubeconfig không có cùng cấp độ nhạy cảm: có tệp chứa private key, có tệp chỉ chứa đường dẫn tới plugin, nhưng **cả hai đều cần kiểm soát** vì có thể cung cấp đường dẫn xác thực và lệnh chạy cục bộ.

Khi chia sẻ tệp để hỗ trợ sự cố, tạo bản cấu hình được rà soát và loại bỏ thông tin nhạy cảm theo quy định nội bộ. Đừng giả định rằng việc đổi tên tệp, đổi tên context hoặc mã hóa base64 đồng nghĩa credential đã an toàn.

## 5. Giới hạn quyền bằng RBAC

Kubernetes RBAC ghép **principal** (user, group hoặc ServiceAccount), **verb** (get, list, watch, create, update, patch, delete...) và **resource** trong phạm vi cụ thể.

| Đối tượng RBAC | Ý nghĩa |
| --- | --- |
| `Role` | Định nghĩa tập quyền trong **một namespace**; đối với resource namespaced |
| `RoleBinding` | Gắn Role hoặc ClusterRole cho principal trong một namespace |
| `ClusterRole` | Định nghĩa quyền có thể dùng trên phạm vi cluster hoặc được tham chiếu bởi RoleBinding |
| `ClusterRoleBinding` | Gắn ClusterRole ở phạm vi toàn cluster |
| `ServiceAccount` | Danh tính dành cho workload hoặc tự động hóa; tồn tại trong một namespace |

RBAC thường có tính **cộng dồn**: nhiều binding trao quyền bổ sung, không có quy tắc “deny” trong RBAC để trừ đi quyền đã cấp bởi binding khác. Nếu một user được cấp quyền rộng bằng ClusterRoleBinding, thêm Role giới hạn trong namespace **không thu hồi** quyền đã có.

**Nguyên tắc thiết kế quyền:**

1. Cấp đúng *verb* và đúng loại *resource* cần cho công việc; quyền chỉ xem không cần `create/update/patch/delete`.
2. Ưu tiên RoleBinding theo namespace; chỉ cấp cluster scope khi nhiệm vụ thật sự đòi hỏi.
3. Tách danh tính đọc/giám sát với danh tính deploy; tách danh tính dev và prod.
4. Không mặc định cấp quyền đọc `secrets`, `pods/exec`, `pods/attach`, `pods/portforward`, `roles` hoặc `rolebindings` nếu không có nhu cầu cụ thể.
5. Ghi nhận và rà soát cả quyền **gián tiếp**: người có thể tạo Pod/Deployment trong một namespace đôi khi có thể chạy workload dưới ServiceAccount có quyền mạnh hơn hoặc truy cập các volume/credential được Pod sử dụng. Cần RBAC, thiết kế ServiceAccount, policy admission và cấu hình Pod phù hợp cùng nhau.

Đặc biệt, quyền `list secrets` có thể lộ nhiều credential. Một bản ghi Secret được mã hóa base64 **không phải dữ liệu đã được mã hóa bảo mật** khi xuất ra client.

### 5.1. Kiểm tra danh tính và quyền thật sự

Với một tài khoản đang kết nối dev:

```bash
kubectl --context=dev-team-a auth whoami
kubectl --context=dev-team-a --namespace=team-a auth can-i get deployments
kubectl --context=dev-team-a --namespace=team-a auth can-i patch deployments
kubectl --context=dev-team-a --namespace=team-a auth can-i get secrets
kubectl --context=dev-team-a --namespace=team-a auth can-i create rolebindings
```

- `kubectl auth whoami` trả thông tin danh tính do API server nhận diện; lệnh yêu cầu phiên bản `kubectl` và cluster hỗ trợ endpoint tương ứng.
- `auth can-i` trả `yes` hoặc `no` cho hành động cụ thể; tên context không bảo đảm kết quả.
- Thêm `--namespace` nếu đang hỏi về resource namespaced. Với resource cluster-scoped, phải kiểm tra đúng scope.
- Các lệnh trên là **kiểm tra quyền**, không đọc nội dung Secret hay tự tạo RoleBinding.

Có thể dùng `kubectl ... auth can-i --list` để tham khảo các quyền trong namespace, nhưng kết quả liệt kê có thể không mô tả đầy đủ mọi ràng buộc của tất cả authorizer; luôn kiểm tra những thao tác quan trọng bằng câu hỏi cụ thể.

Khi điều tra quyền của ServiceAccount khác, quản trị viên có quyền impersonate có thể dùng:

```bash
kubectl --context=dev-team-a --namespace=team-a auth can-i update deployments --as=system:serviceaccount:team-a:release-bot
```

`--as` không phải cách vượt RBAC: request impersonation cũng cần được API server cho phép. Nếu không được cấp quyền giả lập danh tính, lệnh có thể trả `Forbidden`.

### 5.2. Ví dụ: chỉ cấp quyền triển khai Deployment trong namespace

Giả sử quản trị viên đã tạo namespace `team-a` và tổ chức muốn một ServiceAccount `release-bot` trong namespace đó có thể triển khai Deployment, đọc Pod/ReplicaSet/Event để kiểm tra rollout nhưng **không có quyền đọc Secret hoặc quản trị RBAC**.

Tệp `rbac-release-bot.yaml` dành riêng cho môi trường học tập/dev:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: release-bot
  namespace: team-a
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-writer
  namespace: team-a
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "update", "patch"]
  - apiGroups: ["apps"]
    resources: ["replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods", "events"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: release-bot-deployment-writer
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: release-bot
    namespace: team-a
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: deployment-writer
```

Bản Role này cố ý không có `delete deployments`, không có quyền xem Secret, sửa RoleBinding, thao tác node hay tài nguyên cluster-scoped. Nó cũng không cấp `pods/log` vì log ứng dụng có thể chứa dữ liệu nhạy cảm; nếu cần log, phải cân nhắc cấp quyền riêng.

Quản trị viên **đã được ủy quyền tạo ServiceAccount, Role và RoleBinding** có thể kiểm tra manifest bằng dry-run rồi mới áp dụng trong dev:

```bash
kubectl --context=dev-team-a --namespace=team-a apply --dry-run=server -f rbac-release-bot.yaml
kubectl --context=dev-team-a --namespace=team-a apply -f rbac-release-bot.yaml
kubectl --context=dev-team-a --namespace=team-a get role,rolebinding,serviceaccount
```

`--dry-run=server` gửi yêu cầu kiểm tra tới API server nhưng không lưu object; admission policy, trạng thái cluster và quyền vẫn có thể làm yêu cầu thất bại. Chạy `apply` thực sự là thao tác ghi, chỉ dành cho người có thẩm quyền trong namespace và đã xem xét manifest.

**Giới hạn ví dụ:** RoleBinding cấp quyền cho **ServiceAccount** `release-bot`, **không cấp quyền cho kubeconfig hiện tại** chỉ vì người dùng đã tạo binding. Muốn client hoặc workload sử dụng danh tính đó cần thiết lập phương thức xác thực hợp lệ; với Pod, nên dùng ServiceAccount và token dự kiến trong Pod, không xuất token dùng lâu dài ra máy cá nhân.

Ngay cả quyền tạo Deployment cũng có rủi ro vì Deployment tạo Pod; do đó mẫu trên chỉ là điểm bắt đầu cho bài thực hành, chưa phải sandbox an toàn cho tenant không tin cậy. Với hệ thống nhiều đội, phối hợp thêm Pod Security Admission, kiểm soát ServiceAccount, giới hạn volume và NetworkPolicy.

### 5.3. RoleBinding tới ClusterRole không giống ClusterRoleBinding

Ví dụ ClusterRole `view` (có sẵn trên nhiều cluster) được gắn qua **RoleBinding trong namespace** sẽ cấp các quyền namespaced tương ứng chỉ trong namespace đó. Nếu dùng **ClusterRoleBinding**, quyền của ClusterRole có thể áp dụng ở phạm vi toàn cluster theo định nghĩa role. Cần xem rõ loại binding trước khi duyệt một PR thay đổi RBAC.

Một Role không thể dùng để cấp quyền lên resource không thuộc namespace như `nodes` hoặc `persistentvolumes`. Đối với resource cluster-scoped, phải xem chính sách cấp quyền cấp cluster thích hợp.

## 6. Bảo vệ kubeconfig và credential

### 6.1. Xem kubeconfig như một tài liệu nhạy cảm

Một tệp kubeconfig có thể chứa hoặc dẫn tới:

- `token`: bearer token; ai sở hữu token hợp lệ có thể xác thực trong phạm vi quyền của danh tính đó.
- `client-key-data` hoặc `client-key`: private key đi với client certificate; key cần bảo vệ nghiêm ngặt.
- `exec.command`, `exec.args` và `exec.env`: hướng dẫn client chạy chương trình cục bộ để nhận credential; cấu hình giả mạo có thể thực thi lệnh ngoài ý muốn.
- `server` và CA: chỉ ra API endpoint tin cậy; thay đổi chúng có thể chuyển request đến endpoint khác.

Trên Linux/macOS, với tệp cấu hình người dùng quản lý riêng, thiết lập quyền đọc/ghi tối thiểu:

```bash
chmod 600 ~/.kube/config
```

Lệnh này chỉ áp dụng cho tệp đó, không bảo vệ tất cả tệp được liệt kê bởi `KUBECONFIG` hoặc các file client key liên quan. Trên Windows, dùng quyền truy cập tệp NTFS/ACL để chỉ cấp quyền cho tài khoản cần thiết; không dùng `chmod` như hướng dẫn chung cho mọi hệ điều hành.

Áp dụng thêm quy tắc vận hành:

- Không commit kubeconfig chứa credential vào Git, không đính kèm vào ticket/chat công khai và không đưa vào image container.
- Không lưu token vào biến môi trường hay command-line args được in ra log dài hạn nếu có giải pháp credential provider tốt hơn.
- Dùng identity provider, cơ chế cấp token ngắn hạn hoặc workload identity được tổ chức hỗ trợ; ưu tiên cơ chế thu hồi và xoay credential rõ ràng.
- Tách danh tính production khỏi dev và staging. Tài khoản CI không nên tái sử dụng kubeconfig quyền quản trị của con người.
- Bảo vệ bản sao lưu và workspace tạm; xóa tệp nháp không còn cần theo chính sách lưu giữ của tổ chức.

### 6.2. Những tùy chọn dễ vô tình làm lộ thông tin

`kubectl config view` thường che một số trường nhạy cảm trong output. Tuy nhiên:

| Lệnh/tùy chọn | Nguy cơ cần biết |
| --- | --- |
| `kubectl config view --raw` | Có thể xuất token, client key và dữ liệu credential nguyên gốc; **không đưa output vào log/ticket** |
| `kubectl config view --flatten` | Có thể nhúng dữ liệu chứng chỉ/key từ tệp tham chiếu vào cấu hình tổng hợp; file kết quả có thể nhạy cảm hơn |
| `kubectl config view --minify` | Chỉ giới hạn theo context, **không phải tính năng ẩn mọi bí mật** |
| `kubectl config set-credentials ...` | Có thể ghi credential vào file cấu hình; cần bảo vệ file và lịch sử shell phù hợp |
| `kubectl get secret -o yaml` | Có thể tiết lộ Secret nếu được cấp quyền; base64 không có tác dụng bảo mật nội dung |

Khi điều tra lỗi, chia sẻ **tên context, namespace, loại lỗi, API endpoint đã được phép chia sẻ và quyền cần kiểm tra** trước; chỉ cung cấp credential qua kênh được kiểm soát nếu quy trình bảo mật thực sự yêu cầu.

### 6.3. Tệp kubeconfig không tin cậy có thể gây chạy lệnh cục bộ

Cấu hình authentication bằng `users[].user.exec` cho phép `kubectl` gọi chương trình do kubeconfig chỉ định. Đây là cơ chế hợp lệ để đăng nhập qua SSO, nhưng cũng là lý do **không mở và sử dụng kubeconfig nhận từ nguồn không tin cậy một cách mù quáng**. Kiểm tra lệnh, đối số, đường dẫn executable, nguồn cung cấp plugin và các biến môi trường trước khi chạy `kubectl` với cấu hình đó.

Ngoài rủi ro `exec`, kubeconfig lạ có thể chỉ API server của kẻ khác. Xác nhận endpoint và CA theo kênh tin cậy trước khi tương tác. Không tự động sửa lỗi chứng chỉ bằng cách bật `insecure-skip-tls-verify: true` hoặc `--insecure-skip-tls-verify`: thao tác đó bỏ kiểm chứng TLS và tăng nguy cơ nghe lén/giả mạo endpoint.

### 6.4. Nếu kubeconfig hoặc token bị lộ

Quy trình ứng phó phụ thuộc phương thức xác thực:

1. Báo cho đội vận hành an toàn thông tin và xác định **danh tính, cluster, khoảng thời gian, mức quyền** có thể bị ảnh hưởng.
2. Thu hồi/đổi token, chứng chỉ hoặc phiên đăng nhập theo cơ chế provider; chỉ xóa tệp local **không vô hiệu hóa** credential đã sao chép.
3. Kiểm tra audit log, thay đổi RBAC, workload và tài nguyên nhạy cảm trong khoảng thời gian ảnh hưởng.
4. Thay thế cấu hình, siết quyền và rà soát pipeline/repository để ngăn lộ lại.

Đối với ServiceAccount, nên ưu tiên token theo cơ chế TokenRequest/được chiếu vào Pod với tuổi thọ hữu hạn thay vì tạo Secret token tĩnh lâu dài. Việc cấp token, thời hạn và quyền gọi TokenRequest tùy cluster và chính sách tổ chức.

## 7. Quy trình vận hành nhiều môi trường có kiểm soát

Một thay đổi có thể đúng về mặt YAML nhưng sai môi trường. Hãy đặt bước **xác minh đích và quyền** ngay trước thao tác ghi.

### 7.1. Trước khi đọc/giám sát

Giả sử đang làm trong namespace `team-a` của dev:

```bash
kubectl --kubeconfig=./config-dev.yaml config get-contexts
kubectl --kubeconfig=./config-dev.yaml --context=dev-team-a auth whoami
kubectl --kubeconfig=./config-dev.yaml --context=dev-team-a --namespace=team-a get deployments
kubectl --kubeconfig=./config-dev.yaml --context=dev-team-a --namespace=team-a get pods -o wide
```

Không bắt buộc dùng tệp `config-dev.yaml` nếu tổ chức đã quản lý config chuẩn, nhưng phải biết rõ nguồn cấu hình được nạp. Đối chiếu endpoint API và nhãn môi trường trong hệ thống quản lý cluster của tổ chức trước khi quyết định.

### 7.2. Trước khi triển khai

Đối với manifest `deployment.yaml` đã được kiểm tra, các bước điển hình trong **dev**:

```bash
kubectl --kubeconfig=./config-dev.yaml --context=dev-team-a --namespace=team-a auth can-i patch deployments
kubectl --kubeconfig=./config-dev.yaml --context=dev-team-a --namespace=team-a apply --dry-run=server -f deployment.yaml
kubectl --kubeconfig=./config-dev.yaml --context=dev-team-a --namespace=team-a diff -f deployment.yaml
```

Lệnh `diff` so sánh trạng thái mong muốn với cluster và có thể cần quyền đọc/ghi để thực hiện kiểm tra phía server; output phụ thuộc cách resource được áp dụng. Lệnh `--dry-run=server` không bảo đảm workload sau triển khai sẽ healthy, và có thể bị từ chối nếu admission webhook chưa hỗ trợ dry-run.

Chỉ khi **manifest, context, namespace, danh tính, quyền, mục tiêu thay đổi** đã xác nhận và người thực hiện có quyền triển khai, mới chạy lệnh ghi trong môi trường được phép:

```bash
kubectl --kubeconfig=./config-dev.yaml --context=dev-team-a --namespace=team-a apply -f deployment.yaml
kubectl --kubeconfig=./config-dev.yaml --context=dev-team-a --namespace=team-a rollout status deployment/WEB_NAME --timeout=180s
```

Thay `WEB_NAME` bằng tên Deployment thực tế. Kiểm tra thêm readiness, events, logs và giám sát dịch vụ phù hợp; `apply` thành công chỉ cho biết API chấp nhận yêu cầu, không chứng minh ứng dụng hoạt động bình thường.

### 7.3. Với production

Áp dụng cùng nguyên tắc nhưng qua quy trình thay đổi của tổ chức: xác nhận người phê duyệt, lịch triển khai, cơ chế rollback, giám sát và phương thức GitOps/CI hiện hành. Tránh thao tác thủ công trực tiếp nếu GitOps đang quản lý trạng thái mong muốn, vì controller có thể đồng bộ lại hoặc tạo xung đột.

Thực tế nên tách:

- **Danh tính đọc production:** có thể xem trạng thái cần thiết nhưng không được thay đổi workloads.
- **Danh tính deploy production:** chỉ được sử dụng trong phạm vi pipeline/quy trình được duyệt, có giới hạn namespace và resource.
- **Danh tính quản trị cluster:** chỉ dành cho công việc cần thiết được ủy quyền, sử dụng có ghi nhận và rà soát.

Đây là cách giảm hậu quả khi nhầm context hoặc lộ credential. Trong cơ chế trạng thái mong muốn của Kubernetes, RBAC giới hạn **ai có thể thay đổi spec**, còn controller mới đảm bảo hệ thống tiến dần đến trạng thái đó.

## 8. Phân biệt lỗi xác thực, phân quyền và chọn nhầm đích

Bắt đầu xử lý sự cố bằng các lệnh không làm thay đổi cluster:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl auth whoami
kubectl --namespace=team-a auth can-i get deployments
```

Nếu đang dùng nhiều tệp, thêm đúng `--kubeconfig` và `--context` như phần trên để tránh suy đoán.

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra và xử lý |
| --- | --- | --- |
| `error: current-context is not set` | Chưa chọn context hoặc kubeconfig chưa hoàn chỉnh | `kubectl config get-contexts`; chọn context do tổ chức cung cấp |
| `context ... does not exist` | Tên sai, tệp kubeconfig chưa được nạp hoặc cấu hình merge khác dự kiến | Xem `get-contexts` và nguồn tệp; dùng `--kubeconfig` cụ thể |
| `Unauthorized` (HTTP 401) | Token hết hạn, không hợp lệ; lỗi đăng nhập hoặc credential provider | Kiểm tra thời hạn và phương thức đăng nhập; xác thực lại qua kênh tin cậy |
| `Forbidden` (HTTP 403) | Đã xác thực nhưng không có quyền theo authorizer/RBAC | `auth can-i` đúng verb/resource/namespace; rà soát RoleBinding, ClusterRoleBinding và principal |
| `x509: certificate signed by unknown authority` | CA không đúng hoặc API endpoint không khớp | Kiểm tra endpoint và CA do quản trị xác nhận; không tắt TLS verification |
| `exec: executable ... not found` | Credential plugin chưa cài, đường dẫn sai hoặc PATH chưa có | Kiểm tra `exec.command` trong cấu hình tin cậy, cài bản chính thức được duyệt |
| `connection refused` hoặc timeout | API không truy cập được, mạng/VPN/endpoint sai hoặc cluster ngừng hoạt động | Kiểm tra VPN, DNS, firewall, server URL, trạng thái cluster; phân biệt với lỗi RBAC |
| `No resources found` | Có thể đang xem namespace sai hoặc nơi đó chưa có resource | Kiểm tra namespace trong context và `--namespace`; không xem đó là lỗi kết nối |
| Lệnh chạy được nhưng thấy workload “không đúng” | Đang trỏ nhầm context, cluster hoặc namespace | Dừng mọi lệnh ghi, đối chiếu `current-context`, endpoint và namespace ngay |
| User nhìn thấy quá nhiều tài nguyên | Binding hoặc danh tính có quyền rộng ngoài dự kiến | Rà soát toàn bộ RoleBinding/ClusterRoleBinding và source of truth RBAC |
| CI hoạt động nhưng máy cá nhân báo 403 | ServiceAccount của CI khác user địa phương | Kiểm tra danh tính từng bên; không sao chép credential CI sang máy cá nhân |

Lưu ý rằng `403` có thể đến từ webhook authorization hoặc cơ chế policy khác ngoài RBAC; không sửa RoleBinding một cách máy móc khi chưa hiểu cluster dùng authorizer nào. Ngược lại, `401` nói về xác thực không hợp lệ, nên thêm quyền RBAC sẽ không chữa được lỗi token hết hạn.

## 9. Bài thực hành chỉ đọc: kiểm tra ranh giới môi trường

Thực hiện với **cluster lab/dev** đã được cấp quyền, namespace sẵn có và thông tin context do người quản trị xác nhận. Nếu chỉ có một context, thay tên ví dụ bằng context được phép dùng; không tạo alias giả để đạt số lượng môi trường.

### Bước 1 — Lập bảng phạm vi truy cập

```bash
kubectl config get-contexts
kubectl config current-context
kubectl config view --minify
```

Ghi vào sổ học tập **tên context, endpoint API được phép ghi nhận, namespace mặc định và loại danh tính**. Không ghi token, client key hoặc thông tin mật.

### Bước 2 — Kiểm tra quyền quan trọng

Thay `dev-team-a` và `team-a` bằng context/namespace thực tế:

```bash
kubectl --context=dev-team-a --namespace=team-a auth can-i get pods
kubectl --context=dev-team-a --namespace=team-a auth can-i patch deployments
kubectl --context=dev-team-a --namespace=team-a auth can-i delete deployments
kubectl --context=dev-team-a --namespace=team-a auth can-i get secrets
kubectl --context=dev-team-a --namespace=team-a auth can-i create rolebindings
```

Lập bảng `yes/no` và giải thích **tại sao** mỗi quyền cần hoặc không cần cho nhiệm vụ. Không dùng kết quả `yes` như lý do để thực hiện thao tác ghi thử.

### Bước 3 — So sánh hai cách chỉ định context

Nếu chỉ có một context hợp lệ, so sánh:

```bash
kubectl --context=dev-team-a --namespace=team-a get pods
kubectl config current-context
```

Quan sát rằng lệnh `get pods` với `--context` **không cần đổi current-context** lưu trong tệp. Trong bài thực hành nhiều môi trường, lặp lại lệnh đọc với context khác **chỉ khi đã được cấp quyền**; không dùng lệnh xóa hoặc triển khai để kiểm tra.

### Bước 4 — Phân tích một thay đổi RBAC

Đọc manifest Role/RoleBinding ở mục 5.2 và trả lời: ServiceAccount có được `get secrets` không? Có thể `delete deployments` không? Có được đọc Pod ở namespace khác không? Có thể tạo Deployment khai báo Pod dùng ServiceAccount khác trong cùng namespace không? Vì sao câu trả lời cuối phụ thuộc thêm admission và chính sách tổ chức?

**Điều kiện đạt:** Bạn xác định được cluster, danh tính, namespace và quyền cụ thể trước khi thao tác. Bạn giải thích được quyền trực tiếp và rủi ro quyền gián tiếp khi có khả năng tạo workload.

## 10. Tình huống vận hành và câu hỏi tự kiểm tra

**Tình huống A — Sao chép kubeconfig qua chat:** Một đồng nghiệp yêu cầu bạn gửi nguyên tệp kubeconfig để gỡ lỗi. Bạn sẽ cung cấp những thông tin không nhạy cảm nào trước? Khi nào cần luân chuyển credential, và vì sao dùng `config view --raw` là lựa chọn nguy hiểm?

**Tình huống B — Context tên “staging” nhưng API server khác:** `kubectl config get-contexts` hiển thị `staging-team-a`, song endpoint lại khớp với production. Bạn sẽ xác minh qua kênh nào và nên làm gì trước lệnh `apply`?

**Tình huống C — Hai RoleBinding cùng tác động:** Một user có RoleBinding `view` namespace `team-a` và ClusterRoleBinding `cluster-admin`. User bị giới hạn quyền bởi RoleBinding `view` hay không? Hãy giải thích tính cộng dồn của RBAC và ảnh hưởng tới thiết kế tài khoản production.

**Tình huống D — CI bị lỗi 403:** Pipeline có thể xác thực nhưng không thể `patch deployments` trong namespace `team-a`. Cần xác định ServiceAccount/principal thực tế, verb/resource, namespace và binding nào trước khi yêu cầu thêm quyền? Vì sao không nên giải quyết bằng `cluster-admin`?

**Tình huống E — File kubeconfig có `exec.command` lạ:** Một tệp lấy từ Internet cấu hình chương trình credential helper không rõ nguồn gốc. Rủi ro nào xuất hiện trước cả khi API server kiểm tra RBAC?

### Bảng kiểm trước thao tác có tác động

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Đang thao tác đúng cluster? | Context và API endpoint khớp môi trường được xác nhận |
| Đúng namespace? | `--namespace` tường minh hoặc namespace xác minh từ context |
| Đúng danh tính? | `kubectl auth whoami` hoặc thông tin principal được quản trị xác nhận |
| Đủ và không quá nhiều quyền? | `kubectl auth can-i` cho đúng verb/resource/scope; rà soát binding |
| Credential và kết nối có an toàn? | Tệp được bảo vệ, helper tin cậy, TLS xác thực CA, credential còn hiệu lực |
| Thay đổi có kiểm soát? | Manifest được review, kiểm tra dry-run/diff phù hợp, có rollback và giám sát |
| Có thể đánh giá trạng thái sau thay đổi? | Rollout, readiness, events và chỉ số vận hành được xác định trước |

## 11. Ghi nhớ

- **Kubeconfig chọn endpoint, danh tính và context; RBAC quyết định quyền.** Đổi context hoặc namespace mặc định không cấp thêm hay thu hồi quyền thực.
- **Mọi lệnh có tác động nên chỉ rõ đích.** Tách file kubeconfig theo môi trường, truyền `--kubeconfig`, `--context`, `--namespace` khi cần tính xác định.
- **RBAC cấp quyền cộng dồn.** Dùng RoleBinding theo namespace, hạn chế ClusterRoleBinding và đặc biệt thận trọng với quyền tạo workload, Secret và RBAC.
- **Kubeconfig là tài sản nhạy cảm.** Bảo vệ private key/token, không công bố output `--raw`, kiểm tra `exec` plugin và không bỏ qua TLS.
- **Xác minh trước khi thay đổi, giám sát sau khi thay đổi.** API chấp nhận manifest không đồng nghĩa Deployment, Service hoặc Pod đã vận hành an toàn.

### Tài liệu tham khảo

- [Kubernetes: Organizing Cluster Access Using kubeconfig Files](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/)
- [Kubernetes: Configure Access to Multiple Clusters](https://kubernetes.io/docs/tasks/access-application-cluster/configure-access-multiple-clusters/)
- [Kubernetes: Authenticating](https://kubernetes.io/docs/reference/access-authn-authz/authentication/)
- [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/)
- [Kubernetes: Good Practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/)
- [kubectl config reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_config/)
- [kubectl auth can-i reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/)
