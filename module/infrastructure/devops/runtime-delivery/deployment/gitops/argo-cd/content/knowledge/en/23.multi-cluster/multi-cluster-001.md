# Đăng ký cluster qua CLI hoặc Secret theo khai báo

Đăng ký cluster với Argo CD là cung cấp danh tính, endpoint và cấu hình xác thực để Argo CD kết nối tới Kubernetes API của cluster đó. Sau khi đăng ký, Application mới có thể chọn cluster làm destination; việc được phép triển khai tiếp tục phụ thuộc AppProject và quyền Kubernetes của credential đã cấp.

Trong module **DEVOPS_ARGO_CD**, thao tác này mở rộng GitOps từ một cluster sang nhiều cluster: Git vẫn lưu trạng thái mong muốn, còn Argo CD dùng cấu hình kết nối phù hợp để đối soát và phân phối manifest tới từng đích. Đăng ký không tạo cluster Kubernetes, không cài Argo CD vào cluster đích và không tự triển khai tất cả repo lên cluster mới.

Bài học trình bày hai đường: `argocd cluster add` để đăng ký qua CLI, và Secret có nhãn nhận diện để khai báo cấu hình. Phần thực hành dùng một cluster quản lý Argo CD và một cluster workload dùng thử. Các tên context, địa chỉ và credential minh họa cần được thay bằng dữ liệu môi trường thật trước khi chạy.

## 1. Phân biệt cluster quản lý và cluster đích

Giả sử Argo CD chạy trong cluster `management`, namespace `argocd`. Ứng dụng sẽ được phân phối sang cluster `workload-dev`, namespace `team-a`.

```mermaid
flowchart LR
    U[Máy vận hành và kubeconfig] -->|bootstrap quyền| K[Kubernetes API workload-dev]
    U -->|đăng ký qua Argo CD API| A[Argo CD trong management]
    S[Cluster Secret trong namespace argocd] --> A
    G[Git: manifest ứng dụng] --> A
    A -->|TLS, credential và Kubernetes RBAC| K
    K --> N[Namespace team-a và workload]
```

Có ba kết nối cần phân biệt:

| Kết nối | Ai sử dụng | Mục đích |
|---|---|---|
| Máy vận hành → Argo CD API | CLI `argocd` | Tạo cấu hình cluster, xem Application, yêu cầu sync |
| Máy vận hành → Kubernetes API đích | `kubectl` hoặc bootstrap của CLI | Tạo ServiceAccount, Role, Binding hoặc lấy thông tin kết nối |
| Thành phần Argo CD → Kubernetes API đích | Controller và thành phần cần truy cập cluster | Đọc trạng thái, thực hiện thao tác Kubernetes được cấp quyền |

Máy cá nhân truy cập được cluster không chứng minh Pod Argo CD truy cập được. Một kubeconfig trỏ tới `127.0.0.1`, SSH tunnel cục bộ hoặc endpoint chỉ có trên VPN laptop có thể dùng được từ máy vận hành nhưng không dùng được từ Argo CD.

Ngược lại, kubeconfig cá nhân không nhất thiết được sao chép nguyên vẹn vào Argo CD. Khi đăng ký bằng đường ServiceAccount thông thường, credential dùng để bootstrap và credential dùng lâu dài để đối soát là hai danh tính khác nhau. Cần biết chính xác danh tính nào được API server đích nhìn thấy.

## 2. Hai cách đăng ký và trách nhiệm tương ứng

| Nội dung | CLI `argocd cluster add` | Secret khai báo |
|---|---|---|
| Nơi gửi yêu cầu chính | Argo CD API, đồng thời có thể bootstrap cluster đích | Kubernetes API của cluster quản lý |
| Đầu vào | Context trong kubeconfig, tham số đăng ký | Server, name, config JSON và metadata |
| Cấp quyền ở cluster đích | Đường mặc định có thể tạo ServiceAccount và RBAC | Phải chuẩn bị riêng trước |
| Quản lý vòng đời | Cần xác định các thay đổi do CLI tạo | Có thể tích hợp vào nguồn khai báo và hệ thống quản lý secret |
| Khôi phục cấu hình | Cần lưu inventory và nguồn credential | Có thể tái tạo từ nguồn khai báo được bảo vệ |
| Rủi ro dễ gặp | Chọn nhầm context hoặc cấp quyền rộng ngoài dự định | Secret đúng schema nhưng endpoint, token hoặc RBAC sai |

Tài liệu [Cluster Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/) mô tả CLI là thao tác kết nối cluster và cài tài nguyên cần thiết, do đó cần quyền bootstrap phù hợp. Với [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters), Secret chỉ mô tả cách kết nối; nó không chạy một bước tự cấp quyền trên cluster đích.

Hai cách cuối cùng đều dẫn tới cấu hình cluster mà Argo CD sử dụng. Không quản lý cùng một đăng ký đồng thời bằng nhiều luồng độc lập mà không xác định chủ sở hữu. Nếu Git ghi lại Secret mỗi vài phút trong khi CLI cập nhật token, credential mới có thể bị nguồn khai báo ghi đè.

## 3. Kiểm tra đầu vào và đường mạng trước khi đăng ký

Ghi nhận tối thiểu các thông tin sau:

- Context của cluster quản lý và context của cluster đích.
- Namespace nơi Argo CD lưu cấu hình cluster.
- URL API server mà chính Argo CD có thể truy cập.
- CA tin cậy và hostname được chứng chỉ API server bảo vệ.
- Cơ chế xác thực: token, client certificate hoặc tích hợp danh tính phù hợp.
- Namespace/resource được phép quản lý và người chịu trách nhiệm xoay credential.

Các lệnh kiểm tra đầu tiên không cần in credential:

```bash
kubectl config get-contexts
kubectl --context management -n argocd get pods
kubectl --context workload-dev get namespace team-a
kubectl --context workload-dev get --raw=/version
argocd version
argocd context
argocd cluster add --help
```

Nếu namespace `team-a` chưa tồn tại, tạo nó như một phần bootstrap có chủ đích. Trong lab này, namespace workload được tạo trước; Application không cần được cấp quyền tạo Namespace toàn cluster.

Kiểm tra DNS, route, firewall, NetworkPolicy và proxy theo hướng từ nơi Argo CD chạy tới API server đích. Với private endpoint, thường cần kết nối mạng riêng hoặc đường định tuyến thích hợp. Mở UI Argo CD từ trình duyệt không giải quyết được đường mạng này.

`https://kubernetes.default.svc` là endpoint nội bộ của cluster nơi client đang chạy. Nếu Argo CD ở `management`, địa chỉ đó không tự trỏ sang `workload-dev`. Không dùng `--in-cluster` cho một cluster từ xa chỉ vì tên cluster đích có chữ “internal”.

TLS có hai lớp riêng: TLS giữa CLI và Argo CD API, và TLS giữa Argo CD với Kubernetes API đích. Cờ `--insecure` dùng cho kết nối CLI tới Argo CD không sửa CA của cluster đích. Cần sửa đúng endpoint, CA và hostname thay vì bỏ xác minh TLS như cấu hình mặc định.

## 4. Đăng ký qua CLI với phạm vi namespace rõ ràng

Đầu tiên đăng nhập đúng Argo CD server bằng phương thức của hệ thống, chẳng hạn:

```bash
argocd login argocd.example.com
argocd context
kubectl config get-contexts
```

Chọn context đích theo tên đã kiểm tra. Ví dụ sau dùng đường bootstrap mặc định, nhưng giới hạn namespace quản lý vào `team-a`:

```bash
argocd cluster add workload-dev \
  --name workload-dev \
  --namespace team-a \
  --label environment=dev
```

Lệnh này là thao tác ghi: có thể tạo ServiceAccount/RBAC trên cluster đích và tạo đăng ký trong Argo CD. Đọc kỹ thông báo cấp quyền mà CLI hiển thị trước khi tiếp tục. Bỏ `--namespace` có thể dẫn tới phạm vi quản lý rộng hơn nhiều; chỉ dùng khi chủ đích là quản lý toàn cluster.

Theo tham chiếu CLI, ServiceAccount mặc định là `argocd-manager` trong system namespace mặc định `kube-system`. Phạm vi namespace có thể được lặp lại bằng nhiều cờ `--namespace`; `--cluster-resources` có ý nghĩa khi danh sách namespace bị giới hạn và cần quản lý thêm tài nguyên cấp cluster. Bài lab không bật cờ này. Xem [argocd cluster add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_add/).

Một số tham số cần phân biệt:

| Tham số | Ý nghĩa |
|---|---|
| Đối số `workload-dev` | Context đích trong kubeconfig của máy chạy CLI |
| `--name workload-dev` | Tên đăng ký cluster trong Argo CD |
| `--kubeconfig <path>` | Chọn kubeconfig khác cho thao tác bootstrap |
| `--namespace team-a` | Namespace workload được phép quản lý |
| `--system-namespace <name>` | Namespace dùng cho ServiceAccount hệ thống |
| `--service-account <name>` | Dùng ServiceAccount đã chuẩn bị thay đường tạo mặc định |
| `--label key=value` | Metadata của đăng ký, có thể được Cluster generator sử dụng |
| `--upsert` | Cho phép ghi đè cấu hình đăng ký khác hiện có |

Không dùng `--upsert` chỉ để bỏ qua lỗi “đã tồn tại”. Trước tiên xem server, tên, chủ sở hữu và credential hiện tại. Cũng không thêm `--yes` vào ví dụ đầu tiên: cần nhìn rõ thao tác bootstrap sẽ thực hiện trước khi tự động hóa.

Sau khi chạy, kiểm tra:

```bash
argocd cluster list
kubectl --context management -n argocd get secrets \
  -l argocd.argoproj.io/secret-type=cluster
```

Lệnh `get secrets` ở dạng bảng chỉ liệt kê metadata, không giải mã token. Không cần xuất toàn bộ Secret ra terminal để chứng minh đăng ký đã được tạo.

## 5. Dùng ServiceAccount đã chuẩn bị với CLI

Nếu đội nền tảng quản lý RBAC riêng, có thể tạo ServiceAccount và quyền cần thiết trước rồi chỉ định nó khi đăng ký:

```bash
argocd cluster add workload-dev \
  --name workload-dev \
  --service-account argocd-team-a \
  --system-namespace argocd-access \
  --namespace team-a
```

ServiceAccount trong ví dụ phải tồn tại ở cluster đích, có credential mà đường CLI của phiên bản đang dùng lấy được và có quyền đã kiểm chứng. Đừng hiểu cờ này là một yêu cầu tự sinh Role tối thiểu đúng với ứng dụng.

Quyền của người chạy bootstrap và quyền của ServiceAccount là hai tập khác nhau. Người vận hành có thể cần quyền lấy hoặc tạo credential; Argo CD chỉ cần quyền chạy thường xuyên. Sau bootstrap, không nên tiếp tục dùng kubeconfig quản trị cá nhân làm credential ứng dụng nếu có thể cấp danh tính riêng.

Với EKS/GKE/AKS hoặc hệ thống dùng exec credential plugin, context trên laptop có thể phụ thuộc công cụ và phiên đăng nhập tương tác. Những thành phần đó không tự xuất hiện trong container Argo CD. Chọn cơ chế xác thực dành cho workload và kiểm tra runtime tương ứng; không giả định thêm một context có `exec` là đã chuyển toàn bộ môi trường xác thực cá nhân sang Argo CD.

## 6. Cấu trúc Cluster Secret theo khai báo

Cluster Secret nằm trong namespace của Argo CD ở cluster quản lý. Nhãn nhận diện quan trọng là `argocd.argoproj.io/secret-type: cluster`; tên Kubernetes Secret và tên cluster bên trong Secret là hai giá trị khác nhau.

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: workload-dev-cluster
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: cluster
    environment: dev
type: Opaque
stringData:
  name: workload-dev
  server: https://api.workload-dev.example.com:6443
  namespaces: team-a
  clusterResources: "false"
  config: |
    {
      "bearerToken": "<TOKEN_CAP_CHO_ARGO_CD>",
      "tlsClientConfig": {
        "insecure": false,
        "caData": "<BASE64_CUA_CA_PEM>"
      }
    }
```

Đây là mẫu cấu trúc, không phải credential hoạt động. Không apply nguyên các placeholder. `config` là một **chuỗi JSON hợp lệ** bên trong YAML, không phải map YAML tùy ý. `insecure` trong JSON là boolean `false`; `clusterResources` trong `stringData` lại là chuỗi `"false"`.

| Trường | Vai trò |
|---|---|
| `metadata.name` | Định danh Secret trong namespace Argo CD |
| `stringData.name` | Tên cluster để Argo CD hiển thị hoặc Application tham chiếu |
| `server` | URL Kubernetes API chính xác cho destination |
| `namespaces` | Danh sách namespace, phân tách bằng dấu phẩy khi có nhiều namespace |
| `clusterResources` | Khi đã giới hạn namespace, có quản lý tài nguyên cấp cluster hay không |
| `config.bearerToken` | Token của danh tính được API server đích chấp nhận |
| `config.tlsClientConfig.caData` | CA PEM được mã hóa base64 theo schema config |

Khi không khai báo `namespaces`, không dùng `clusterResources: "false"` như một công tắc độc lập để bảo đảm chỉ quản lý resource trong namespace. Phải hiểu hai trường này cùng nhau và kiểm tra thêm Kubernetes RBAC.

`stringData` giúp người viết không phải base64 toàn bộ từng giá trị Secret. Nhưng `caData` bên trong JSON vẫn cần base64 của CA theo schema TLS. Khi dùng `data` thay `stringData`, còn có lớp base64 của chính giá trị Secret. Nhầm hai lớp thường gây lỗi CA hoặc JSON. Kubernetes mô tả cách chuyển `stringData` sang `data` tại [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

## 7. Chuẩn bị danh tính và RBAC cho đường khai báo

Secret ở `management` không tạo ServiceAccount tại `workload-dev`. Lab dưới đây chuẩn bị riêng một danh tính `argocd-team-a` trong namespace `argocd-access`, rồi cấp quyền ở namespace `team-a`.

Bootstrap namespace trên cluster đích nếu chưa tồn tại:

```bash
kubectl --context workload-dev create namespace argocd-access
kubectl --context workload-dev create namespace team-a
```

Manifest `target-access.yaml` minh họa quyền đọc các resource trong `team-a` để quan sát trạng thái, và quyền ghi ConfigMap để làm phép thử nhỏ:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: argocd-team-a
  namespace: argocd-access
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: argocd-team-a-access
  namespace: team-a
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: [get, list, watch]
  - apiGroups: [""]
    resources: [configmaps]
    verbs: [create, update, patch, delete]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: argocd-team-a-access
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: argocd-team-a
    namespace: argocd-access
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: argocd-team-a-access
```

Apply bằng danh tính bootstrap trên đúng cluster đích:

```bash
kubectl --context workload-dev apply -f target-access.yaml
```

Quyền đọc wildcard ở đây bao gồm đọc Secret trong `team-a`; đây là namespace lab dành riêng, không phải một mẫu quyền tối thiểu dùng nguyên cho mọi tenant. Khi thiết kế thực tế, đánh giá nhu cầu quan sát của Argo CD, loại resource được quản lý và cơ chế giới hạn cache phù hợp phiên bản. Không mở thêm quyền ghi toàn cluster chỉ để làm biến mất một lỗi cache.

`automountServiceAccountToken: false` ngăn tự gắn token cho Pod dùng ServiceAccount này; nó không cấm một người có quyền gọi TokenRequest. Lab sẽ dùng token ngắn hạn được yêu cầu rõ ràng ở bước tiếp theo. Kubernetes hiện đại không bảo đảm tự tạo sẵn Secret token dài hạn cho mỗi ServiceAccount; xem [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

## 8. Tạo đăng ký khai báo trong lab mà không in token

Chọn **một** trong hai cách đăng ký cho cùng endpoint. Nếu đã dùng CLI ở phần trước, không tạo thêm một Cluster Secret độc lập cho cùng server để thử phần này. Hãy dùng một cluster lab khác, hoặc thực hiện chuyển quyền sở hữu có kiểm soát như phần 12.

Đối với đường khai báo, có thể yêu cầu token thời hạn ngắn của ServiceAccount đã chuẩn bị. Ví dụ PowerShell dưới đây thu token vào biến, đọc đúng trường CA và server trong kubeconfig, rồi gửi Secret trực tiếp tới API của cluster quản lý. Nó không ghi token thành file hay đưa token vào đối số `--token`.

```powershell
$clusterToken = (kubectl --context workload-dev -n argocd-access `
  create token argocd-team-a --duration=1h).Trim()
if ($LASTEXITCODE -ne 0 -or -not $clusterToken) {
  throw 'Không lấy được token lab'
}

$clusterServer = (kubectl --context workload-dev config view --minify `
  -o jsonpath='{.clusters[0].cluster.server}').Trim()
if ($LASTEXITCODE -ne 0 -or -not $clusterServer) {
  throw 'Không đọc được API endpoint'
}

$clusterCa = (kubectl --context workload-dev config view --minify --flatten --raw `
  -o jsonpath='{.clusters[0].cluster.certificate-authority-data}').Trim()
if ($LASTEXITCODE -ne 0 -or -not $clusterCa) {
  throw 'Lab này yêu cầu CA data đã xác định'
}

$clusterConfig = @{
  bearerToken = $clusterToken
  tlsClientConfig = @{
    insecure = $false
    caData = $clusterCa
  }
} | ConvertTo-Json -Depth 5 -Compress

$registrationDocument = @{
  apiVersion = 'v1'
  kind = 'Secret'
  metadata = @{
    name = 'workload-dev-cluster'
    namespace = 'argocd'
    labels = @{
      'argocd.argoproj.io/secret-type' = 'cluster'
      environment = 'dev'
    }
  }
  type = 'Opaque'
  stringData = @{
    name = 'workload-dev'
    server = $clusterServer
    namespaces = 'team-a'
    clusterResources = 'false'
    config = $clusterConfig
  }
} | ConvertTo-Json -Depth 8

$registrationDocument | kubectl --context management -n argocd apply -f -
if ($LASTEXITCODE -ne 0) {
  throw 'Không tạo được đăng ký cluster'
}

Remove-Variable clusterToken, clusterConfig, registrationDocument
```

Script dành cho PowerShell; dấu backtick cuối dòng là ký hiệu nối dòng của shell này. Các block `bash` trong bài dùng dấu gạch chéo ngược. Không trộn hai kiểu nối dòng trong cùng terminal.

`--raw` chỉ được dùng cùng JSONPath chọn CA trong ví dụ; không xuất toàn bộ kubeconfig raw. Dữ liệu server phải được kiểm tra là endpoint Argo CD truy cập được trước khi chạy script. `--flatten` giúp đưa CA được tham chiếu bằng file về dữ liệu trong cấu hình; nếu cluster dùng CA công khai trong trust store thay vì CA riêng, thiết kế TLS tương ứng thay vì cố điền một CA giả để vượt điều kiện lab.

Thời hạn một giờ là thời hạn yêu cầu; API server có thể áp chính sách thời hạn riêng. Token đã chép vào Cluster Secret là một chuỗi tĩnh. Argo CD không tự gọi lại `kubectl create token` để gia hạn chuỗi đó. Khi token hết hạn, kết nối sẽ cần credential mới hoặc một cơ chế xác thực tự làm mới đã được tích hợp đúng.

Không bật transcript hoặc log toàn bộ biến trong phiên lab có credential thật. Với vận hành lâu dài, dùng hệ thống quản lý secret/danh tính đã chọn và định nghĩa quy trình xoay vòng; không coi đoạn script tạo token ngắn hạn là một giải pháp tự gia hạn hoàn chỉnh.

Sau khi tạo Secret, đọc metadata và danh sách cluster:

```bash
kubectl --context management -n argocd get secret workload-dev-cluster \
  -o custom-columns='NAME:.metadata.name,TYPE:.type,SECRET_TYPE:.metadata.labels.argocd\.argoproj\.io/secret-type'
argocd cluster list
```

Không cần giải mã `.data.config` để xác nhận nhãn và tên Secret. Khi cần chẩn đoán nội dung config, chỉ hiển thị các trường không nhạy cảm và xác minh JSON bằng công cụ không ghi credential vào log.

## 9. Xác minh bằng Application nhỏ trên đúng destination

Một cluster xuất hiện trong danh sách chưa chứng minh rằng Argo CD có thể thực hiện đúng thao tác ứng dụng cần. Làm phép thử nhỏ có phạm vi rõ ràng: đồng bộ một ConfigMap vào `team-a`, rồi kiểm tra nó xuất hiện trên cluster đích.

Trong repo Git dành cho lab, tạo `clusters/workload-dev/probe/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: registration-probe
data:
  expectedCluster: workload-dev
  releaseMarker: v1
```

Manifest không chỉ định namespace; Application đưa nó vào `team-a`. Trước khi sync, kiểm tra manifest thực không chứa resource cấp cluster hoặc namespace khác.

AppProject giới hạn repo, destination và loại resource của phép thử:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: multi-cluster-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/cluster-lab.git
  destinations:
    - server: https://api.workload-dev.example.com:6443
      namespace: team-a
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Thay URL repo và `server` bằng giá trị thực đã đăng ký. AppProject chỉ cho phép destination phù hợp; nó không tạo RoleBinding trên `workload-dev` và không sửa token.

Application dùng tên đăng ký cluster:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: registration-probe
  namespace: argocd
spec:
  project: multi-cluster-lab
  source:
    repoURL: https://git.example.com/platform/cluster-lab.git
    targetRevision: '<COMMIT_SHA_CUA_LAB>'
    path: clusters/workload-dev/probe
  destination:
    name: workload-dev
    namespace: team-a
```

Thay commit placeholder bằng SHA thực chứa manifest. Có thể dùng `destination.server` thay cho `destination.name`, nhưng chỉ chọn một cách định danh cluster trong destination. Dùng tên giúp đọc dễ hơn; dùng server cần khớp URL đăng ký. Cả hai vẫn phải thỏa điều kiện AppProject.

Apply project và Application vào cluster quản lý bằng nguồn khai báo hoặc quy trình lab đã chọn. Application không bật automated sync để bước ghi đầu tiên được quan sát rõ:

```bash
argocd app get registration-probe
argocd app diff registration-probe
argocd app sync registration-probe
argocd app wait registration-probe --sync --timeout 120
kubectl --context workload-dev -n team-a get configmap registration-probe \
  -o jsonpath='{.data.expectedCluster}'
```

Kết quả cuối phải là `workload-dev` tại đúng cluster đích. Kiểm tra thêm manifest đó không xuất hiện nhầm trong namespace của cluster quản lý do chọn sai destination. ConfigMap không chứng minh readiness của một dịch vụ; nó chỉ là phép thử đọc/ghi và đối soát cần thiết cho bài đăng ký cluster.

Sửa `releaseMarker` trong Git thành `v2`, commit và cập nhật desired revision theo cách quản lý Application. Xem diff rồi sync lại; đọc ConfigMap live để chứng minh đăng ký dùng được qua nhiều vòng đối soát, không chỉ qua bước thêm cluster ban đầu.

## 10. Kiểm tra các lớp quyền độc lập

Có thể nghĩ một thao tác sync cần đi qua các lớp: người/token có quyền yêu cầu Argo CD; Application được AppProject cho phép; Argo CD có credential hợp lệ; Kubernetes RBAC cho phép thao tác; các điều kiện admission của cluster chấp nhận resource.

| Lớp | Ví dụ lỗi | Nơi cần sửa |
|---|---|---|
| Argo CD RBAC | Người dùng không được sync Application | Policy và vai trò Argo CD |
| AppProject | Destination hoặc repo không được phép | Cấu hình project theo phạm vi được chấp thuận |
| Xác thực API đích | Token hết hạn hoặc sai audience | Credential và cơ chế cấp danh tính |
| Kubernetes RBAC | ServiceAccount không được create ConfigMap | Role/Binding của đúng danh tính trên cluster đích |
| Admission/policy | Resource bị webhook hoặc policy từ chối | Manifest ứng dụng hoặc policy hợp lệ của cluster |

Để kiểm tra quyền được cấp cho ServiceAccount, người bootstrap có quyền impersonation có thể dùng:

```bash
kubectl --context workload-dev auth can-i create configmaps \
  --namespace team-a \
  --as=system:serviceaccount:argocd-access:argocd-team-a
kubectl --context workload-dev auth can-i create configmaps \
  --namespace another-team \
  --as=system:serviceaccount:argocd-access:argocd-team-a
kubectl --context workload-dev auth can-i create namespaces \
  --as=system:serviceaccount:argocd-access:argocd-team-a
```

Với Role lab chưa có binding bổ sung, kỳ vọng lần lượt là `yes`, `no`, `no`. Nếu thấy `yes` ngoài dự định, kiểm tra mọi binding đang cấp quyền cho ServiceAccount hoặc các nhóm mà nó thuộc. Một Role hẹp không thu hồi quyền đã được cấp bằng binding khác.

`auth can-i --as` kiểm tra quyết định phân quyền cho danh tính được giả lập; nó cần người gọi có quyền impersonation. Nó không kiểm tra token trong Cluster Secret còn hạn, đường mạng từ Pod Argo CD hay việc admission sẽ nhận một manifest cụ thể. Phép sync ConfigMap thực tế bổ sung những bằng chứng còn thiếu.

Trường `namespaces` trong Cluster Secret là cấu hình phạm vi quản lý của Argo CD, không phải hàng rào thay thế Kubernetes RBAC. Nếu token bị sử dụng ngoài Argo CD, API server vẫn quyết định theo RBAC thật của token đó. Cần giữ hai lớp nhất quán thay vì chỉ giới hạn namespace trên UI.

## 11. TLS, token và tích hợp cloud cần xử lý riêng

Khi API đích dùng CA nội bộ, `caData` phải chứa CA hoặc chuỗi tin cậy phù hợp, không phải một chuỗi ngẫu nhiên hay bản base64 của URL. Chứng chỉ server phải hợp lệ cho hostname mà client kiểm tra. Nếu cần `serverName` để cấu hình SNI/tên xác minh, đặt có chủ đích theo chứng chỉ và đường kết nối, không dùng để che một endpoint nhập sai.

Với xác thực bằng client certificate, cấu hình có thể dùng `certData` và `keyData` trong `tlsClientConfig`. Private key cần được bảo vệ như token. Chứng chỉ có ngày hết hạn riêng; đổi CA, server certificate và client certificate là những việc khác nhau.

Với `execProviderConfig`, command phải tồn tại trong image Argo CD của thành phần gọi nó, chạy không tương tác và nhận được danh tính/biến môi trường cần thiết. Một plugin thành công trên laptop không chứng minh runtime trong Pod hoạt động. Ví dụ EKS, GKE, AKS còn cần cấu hình quyền cloud và quyền Kubernetes tương ứng; tham khảo hướng dẫn theo provider trong [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

Không sao chép token cloud ngắn hạn từ phiên đăng nhập cá nhân vào `bearerToken` rồi kỳ vọng tự làm mới. Cần biết thành phần nào cấp credential mới, thành phần nào tiêu thụ nó và cách theo dõi thời điểm hết hạn.

Nếu có proxy, phân biệt proxy tới Argo CD API với proxy tới Kubernetes API. Đường đi có thể khác giữa máy CLI, argocd-server và application-controller. Lỗi TLS hoặc timeout cần được kiểm tra từ đúng thành phần, dùng đúng endpoint và không in header Authorization.

## 12. Quản lý credential và chuyển quyền sở hữu đăng ký

Một đăng ký ổn định cần có chủ sở hữu rõ: Git/secret controller quản lý Secret hay quy trình CLI quản lý nó. Thay đổi token, server, CA hoặc namespace phải đi qua nguồn đó để không bị ghi lại ở vòng reconcile sau.

Với GitOps, có thể lưu cấu trúc và metadata trong Git, còn credential lấy từ hệ thống quản lý secret phù hợp. Base64 trong Kubernetes Secret chỉ là biểu diễn dữ liệu, không phải mã hóa bảo mật. Không commit token thật chỉ vì đã đổi `stringData` sang `data`.

Một quy trình xoay credential có thể thực hiện theo thứ tự:

1. Tạo credential mới cho danh tính và phạm vi quyền đã định.
2. Kiểm tra credential mới với đường kết nối dự kiến.
3. Cập nhật đúng Secret đang được đăng ký hoặc nguồn quản lý của nó.
4. Đợi Argo CD nhận cấu hình mới và thực hiện phép đọc/sync nhỏ.
5. Thu hồi credential cũ theo cơ chế của loại credential đó.
6. Kiểm tra lần reconcile tiếp theo vẫn hoạt động và nguồn cũ không ghi đè.

Thu hồi token không đồng nghĩa luôn có một nút xóa chuỗi bất kỳ. Cách thu hồi phụ thuộc token được phát hành như thế nào, được ràng buộc với object nào và chính sách API server. Với token ngắn hạn, theo dõi thời hạn và cơ chế phát hành; với credential bị lộ, xử lý cả quyền và danh tính thay vì chỉ xóa một bản sao ở cluster quản lý.

Khi chuyển từ CLI sang khai báo, không xóa đăng ký rồi thêm lại theo thói quen. Trước tiên kiểm kê Secret đang dùng, Application tham chiếu tên/server, nhãn Cluster generator và nguồn đã tạo Secret. Chuẩn bị nguồn khai báo khớp đăng ký hiện hữu, bảo vệ credential và thực hiện chuyển ownership theo phương pháp triển khai đang dùng.

Tên Secret có thể ảnh hưởng cách nguồn Git quản lý object; tên cluster có thể được Application dùng làm destination; nhãn có thể quyết định ApplicationSet sinh những Application nào. Một thay đổi “chỉ metadata” cũng có thể mở rộng hoặc thu hẹp tập triển khai. Kiểm tra ảnh hưởng đó trước khi gắn nhãn như `environment=prod` hoặc thay server.

## 13. Chẩn đoán theo từng tầng thay vì cấp thêm quyền

Bắt đầu từ message trong `argocd cluster list` và Application conditions, sau đó phân loại lỗi. Những trạng thái cần thời gian cache/reconcile cập nhật không nên được kết luận từ một ảnh chụp ngay sau khi tạo Secret.

```bash
argocd cluster list
argocd app get registration-probe
kubectl --context management -n argocd get application registration-probe -o yaml
kubectl --context management -n argocd logs \
  statefulset/argocd-application-controller --since=10m
```

Tên/kind workload controller ở trên theo một kiểu cài đặt phổ biến; nếu bản cài dùng Deployment hoặc tên khác, chọn workload thực tế. Không cần xuất Secret config hay token vào báo cáo sự cố.

| Dấu hiệu | Khả năng cần kiểm tra | Hướng xử lý |
|---|---|---|
| Không thấy cluster sau khi apply Secret | Sai namespace, thiếu nhãn, cấu hình không được nhận | Đọc metadata và event/log; kiểm tra đúng Argo CD instance |
| DNS lookup failed | Hostname không phân giải từ nơi Argo CD chạy | Kiểm tra DNS và endpoint đích |
| Timeout, no route, connection refused | Route, firewall, port, NetworkPolicy hoặc API chưa sẵn sàng | Sửa đường mạng trước khi đổi credential |
| Certificate signed by unknown authority | CA thiếu, sai hoặc đã thay đổi | Cập nhật trust đúng nguồn |
| Certificate valid for tên khác | Server URL/SNI không khớp chứng chỉ | Chọn endpoint và tên xác minh hợp lệ |
| Unauthorized, HTTP 401 | Token hết hạn, sai audience hoặc không được chấp nhận | Kiểm tra cơ chế phát hành/xác thực |
| Forbidden, HTTP 403 | Đúng danh tính nhưng thiếu quyền | Sửa Role/Binding đúng resource, verb và namespace |
| Application báo destination không được phép | AppProject không cho phép đích | Kiểm tra project; không thêm cluster-admin để sửa lỗi project |
| Không chạy được exec command | Binary, môi trường hoặc danh tính cloud thiếu trong Pod | Sửa runtime và tích hợp provider |
| Cluster hiện Unknown hoặc chưa có trạng thái như mong đợi | Chưa có Application sử dụng hoặc cache chưa hoàn tất, cũng có thể có lỗi kết nối | Đọc message và thực hiện phép thử nhỏ, không suy từ tên trạng thái |
| Vừa chạy được rồi lỗi sau một giờ | Credential lab hết hạn hoặc nguồn cũ ghi lại | Xác minh thời hạn và owner của Secret |

Nếu CLI đăng ký thất bại sau một số bước, có thể RBAC ở target đã được tạo dù đăng ký ở Argo CD chưa thành công. Kiểm tra từng đầu thay vì lặp lại lệnh với quyền rộng hơn. Tương tự, apply Secret thành công chỉ chứng minh API server quản lý đã lưu object, không chứng minh Argo CD xác thực được với API đích.

Lưu bằng chứng không nhạy cảm: cluster name/server, namespace quản lý, phiên bản CLI/controller, tên Secret, kiểu credential, thời điểm lỗi, API group/resource/verb bị từ chối và kết quả phép thử. Thông tin này đủ giúp định vị phần lớn lỗi mà không công bố token.

## 14. Gỡ đăng ký có kiểm soát và tiêu chí hoàn thành

Trước khi gỡ cluster, kiểm kê Application trỏ tới nó và mọi ApplicationSet chọn nó qua Cluster generator. Quyết định rõ giữ hay xóa workload, chuyển quản lý sang Argo CD khác hay chỉ thay credential. Xóa đăng ký không phải một kế hoạch migration workload hoàn chỉnh.

Đặc biệt, xóa Cluster Secret hoặc đổi nhãn có thể làm đầu ra Cluster generator mất phần tử. ApplicationSet có thể tiếp tục xóa Application tương ứng tùy policy; finalizer của Application lại có thể kéo theo xóa workload. Vì vậy không coi xóa Secret là thao tác chỉ ảnh hưởng một dòng trong danh sách cluster.

Với đăng ký được quản lý qua CLI, lệnh gỡ có dạng:

```bash
argocd cluster rm workload-dev
```

Chỉ thực hiện sau khi đã xử lý các đối tượng phụ thuộc của lab. Cần đọc hành vi của phiên bản đang dùng: CLI có thể thực hiện thêm bước dọn RBAC trên cluster đích. Trong mã nguồn nhánh stable được đối chiếu, thao tác xóa đăng ký diễn ra trước bước lấy kubeconfig theo tên cluster và gỡ RBAC mặc định. Nếu thiếu context/quyền ở bước sau, có thể xảy ra thành công một phần. Xem [tham chiếu cluster rm](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_rm/) và [mã lệnh cluster](https://github.com/argoproj/argo-cd/blob/stable/cmd/argocd/commands/cluster.go).

Đừng khẳng định rằng mọi phiên bản `cluster rm` chỉ xóa Secret, hoặc rằng nó chắc chắn thu hồi mọi credential/RBAC tùy chỉnh. Cần kiểm tra riêng danh tính đã cấp, RoleBinding, token và nguồn khai báo. Nếu một Git controller vẫn quản lý Cluster Secret, xóa qua CLI có thể chỉ là tạm thời rồi đăng ký được tạo lại.

Với đường khai báo, gỡ từ nguồn sở hữu Secret và thực hiện quy trình thu hồi danh tính đích tương ứng. Không tự xóa `argocd-manager` dùng chung khi chưa biết có Argo CD instance hoặc tích hợp khác đang sử dụng nó. Namespace lab chỉ nên được xóa khi mọi tài nguyên cần giữ đã được xử lý.

Một lần đăng ký đạt yêu cầu khi có đủ các bằng chứng sau:

| Tiêu chí | Bằng chứng |
|---|---|
| Đúng cluster | Context, server và danh tính target đã đối chiếu |
| Đúng nơi lưu cấu hình | Secret ở namespace Argo CD, có nhãn nhận diện |
| Đường kết nối hoạt động | Argo CD đọc được API đích với TLS hợp lệ |
| Quyền phù hợp | Ghi ConfigMap trong `team-a`, không được ghi ngoài phạm vi dự kiến |
| GitOps hoạt động | ConfigMap được sync từ commit cụ thể và cập nhật marker qua vòng tiếp theo |
| Credential có vòng đời | Có owner, thời hạn/cơ chế gia hạn và cách thu hồi |
| Không có quản lý chồng chéo | CLI, Git và secret controller có trách nhiệm thống nhất |
| Có phương án gỡ | Đã xét Application, ApplicationSet, finalizer và RBAC đích |

Khi các tiêu chí này rõ ràng, chọn CLI hay Secret trở thành lựa chọn về cách quản lý vòng đời cấu hình. Cả hai đều cần endpoint đúng, danh tính hợp lệ và quyền Kubernetes phù hợp để Argo CD phân phối ứng dụng đến đúng cluster mong muốn.