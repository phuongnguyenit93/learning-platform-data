# Quản lý thông tin kết nối, danh tính và quyền truy cập API

Trong chương **Kubernetes và dịch vụ** của module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, bài học này trình bày cách Terraform kết nối tới Kubernetes API, cách xác định danh tính của tiến trình triển khai và workload, cũng như cách cấp quyền truy cập theo nguyên tắc tối thiểu. Các cấu hình này cần được quản lý cùng quy trình plan/apply, state, backend và khóa của Terraform để mọi thay đổi về quyền có thể được xem xét, truy vết và khôi phục.

Một hệ thống có thể chạy Kubernetes ổn định nhưng vẫn gặp lỗi triển khai nếu Terraform dùng sai cluster context, thông tin xác thực hết hạn hoặc danh tính triển khai không có quyền cần thiết. Ngược lại, cấp quyền quá rộng để làm cho lệnh triển khai chạy được có thể khiến một lỗi trong pipeline ảnh hưởng đến toàn bộ cluster. Vì vậy, cần tách rõ ba câu hỏi: Terraform kết nối tới API nào, yêu cầu được gửi dưới danh tính nào và danh tính đó được phép thực hiện hành động gì.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Cấu hình Kubernetes provider để trỏ tới đúng cluster và context.
- Phân biệt danh tính dùng bởi Terraform với ServiceAccount mà ứng dụng trong Pod sử dụng.
- Dùng ServiceAccount, Role, ClusterRole, RoleBinding và ClusterRoleBinding để cấp quyền có phạm vi rõ ràng.
- Chọn ConfigMap hoặc Secret phù hợp với loại dữ liệu cần lưu trữ và hiểu rủi ro của dữ liệu nhạy cảm trong Terraform state.
- Kiểm tra quyền trước khi triển khai, đọc lỗi xác thực và phân quyền, đồng thời quản lý thay đổi quyền qua plan/apply.

## 1. Luồng kết nối và kiểm soát truy cập

Kubernetes API là điểm tiếp nhận các thao tác tạo, đọc, cập nhật và xóa tài nguyên. Terraform sử dụng Kubernetes provider để gửi các yêu cầu đó. API server xác thực thông tin nhận dạng của yêu cầu, sau đó kiểm tra quyền trước khi chấp nhận thao tác.

```mermaid
flowchart TD
    A[Terraform runner] --> B[Kubernetes provider]
    B --> C[Kubernetes API server]
    C --> D[Xác thực danh tính]
    D --> E[Kiểm tra quyền RBAC]
    E --> F[Đọc hoặc thay đổi tài nguyên]
    G[Pod / ứng dụng] --> H[ServiceAccount token]
    H --> C
```

Có hai nhóm danh tính thường gặp:

| Danh tính | Được sử dụng bởi | Mục đích |
|---|---|---|
| Danh tính của Terraform runner | Máy phát triển, máy CI hoặc hệ thống tự động chạy Terraform | Tạo và quản lý tài nguyên Kubernetes qua API |
| ServiceAccount của workload | Pod hoặc thành phần chạy bên trong cluster | Gọi Kubernetes API khi ứng dụng thực sự cần truy cập tài nguyên của cluster |

Hai danh tính này độc lập. Quyền mà Terraform runner có không tự động được chuyển cho Pod. Tương tự, ServiceAccount của ứng dụng không nên được dùng làm thông tin đăng nhập mặc định cho pipeline triển khai. Tách chúng giúp giới hạn ảnh hưởng khi thông tin xác thực của một thành phần bị lộ hoặc cấu hình sai.

Một yêu cầu chỉ thành công khi đường mạng tới API server hoạt động, thông tin xác thực hợp lệ và danh tính có quyền tương ứng. Có thể hình dung quá trình xử lý theo thứ tự: kết nối mạng và TLS, xác thực (authentication), phân quyền (authorization), sau đó mới đến các bước xử lý và kiểm tra khác của API server. Vì thế, lỗi kết nối, lỗi chứng chỉ, lỗi xác thực và lỗi RBAC cần được chẩn đoán riêng.

## 2. Cấu hình kết nối của Kubernetes provider

Kubernetes provider cần biết địa chỉ cluster và cách lấy thông tin xác thực. Trong môi trường phát triển, cách phổ biến là dùng kubeconfig đã được thiết lập bởi công cụ quản lý cluster. Có thể chỉ rõ cả đường dẫn kubeconfig lẫn context để tránh vô tình triển khai vào cluster đang được chọn mặc định trên máy.

```hcl
terraform {
  required_providers {
    kubernetes = {
      source = "hashicorp/kubernetes"
    }
  }
}

variable "kubeconfig_path" {
  description = "Đường dẫn tới kubeconfig đã được cấp quyền"
  type        = string
}

variable "kube_context" {
  description = "Tên context của cluster đích"
  type        = string
}

provider "kubernetes" {
  config_path    = var.kubeconfig_path
  config_context = var.kube_context
}
```

Giá trị `config_context` phải khớp với một context có trong kubeconfig. Kubeconfig thường chứa thông tin cluster, người dùng hoặc cơ chế lấy token và context kết hợp các thông tin đó. Không đưa kubeconfig có thông tin xác thực vào Git, image container hay artifact pipeline. Hãy cấp file này qua cơ chế quản lý bí mật của môi trường chạy và giới hạn quyền đọc file.

Trong CI/CD, nên dùng danh tính máy hoặc danh tính workload do nền tảng cung cấp, chẳng hạn cơ chế đăng nhập ngắn hạn qua plugin `exec` trong kubeconfig hoặc tích hợp danh tính của nhà cung cấp cloud. Cách triển khai cụ thể phụ thuộc cluster và nền tảng. Tránh viết token tĩnh, private key hoặc mật khẩu trực tiếp trong `provider` block, biến mặc định, file `.tfvars` được commit hay tham số dòng lệnh có thể xuất hiện trong log.

Một số nguyên tắc khi cấu hình provider:

- Chỉ định rõ cluster context trong môi trường có nhiều cluster; tên workspace Terraform không thay thế cho việc xác định cluster đích.
- Dùng phiên bản provider có ràng buộc phù hợp với dự án và lưu lockfile `.terraform.lock.hcl` để các lần khởi tạo dùng cùng bộ provider đã được chọn.
- Đảm bảo runner có thể phân giải DNS, truy cập endpoint API và tin cậy CA của cluster.
- Cấp quyền cho runner theo đúng tài nguyên mà cấu hình Terraform cần quản lý. Không dùng tài khoản quản trị cluster chỉ để tránh lỗi `Forbidden`.
- Không để nhiều tiến trình đồng thời sửa cùng một nhóm tài nguyên mà không có quy ước ownership rõ ràng.

## 3. Quản lý cấu hình ứng dụng và dữ liệu nhạy cảm

Kubernetes cung cấp ConfigMap và Secret cho hai loại dữ liệu khác nhau. ConfigMap phù hợp với cấu hình không bí mật như tên môi trường, mức log hoặc địa chỉ dịch vụ. Secret dành cho dữ liệu nhạy cảm như mật khẩu, token hoặc khóa API. Việc chọn đúng loại tài nguyên giúp ứng dụng và người vận hành hiểu rõ mức độ bảo vệ cần thiết.

### ConfigMap cho cấu hình thông thường

Ví dụ sau tạo một namespace và ConfigMap chứa cấu hình không nhạy cảm:

```hcl
resource "kubernetes_namespace_v1" "orders" {
  metadata {
    name = "orders"
  }
}

resource "kubernetes_config_map_v1" "orders_settings" {
  metadata {
    name      = "orders-settings"
    namespace = kubernetes_namespace_v1.orders.metadata[0].name
  }

  data = {
    APP_ENV   = "production"
    LOG_LEVEL = "info"
    API_URL   = "https://orders.internal.example"
  }
}
```

ConfigMap không phải nơi lưu mật khẩu hoặc token. Dữ liệu trong ConfigMap có thể được đọc bởi bất kỳ danh tính nào được cấp quyền đọc ConfigMap trong namespace đó. Nếu ứng dụng nhận cấu hình qua biến môi trường, thay đổi ConfigMap thường không tự cập nhật giá trị đã nạp trong tiến trình đang chạy; cần thiết kế cơ chế reload hoặc rollout lại Pod khi phù hợp.

### Secret cho dữ liệu nhạy cảm

Nếu cần tạo Secret bằng Terraform, có thể khai báo đầu vào là sensitive:

```hcl
variable "orders_api_key" {
  description = "Khóa API do hệ thống quản lý bí mật cấp"
  type        = string
  sensitive   = true
}

resource "kubernetes_secret_v1" "orders_api_credentials" {
  metadata {
    name      = "orders-api-credentials"
    namespace = kubernetes_namespace_v1.orders.metadata[0].name
  }

  type = "Opaque"

  data = {
    "api-key" = var.orders_api_key
  }
}
```

Thuộc tính `sensitive = true` giúp Terraform che giá trị trong một số đầu ra của CLI và giao diện, nhưng không có nghĩa là giá trị bị loại khỏi state. Khi Terraform quản lý Secret theo cách này, dữ liệu nhạy cảm có thể được lưu trong state và trong các bản sao state. Vì vậy, nếu buộc phải quản lý Secret trực tiếp bằng Terraform, cần dùng backend từ xa có mã hóa khi lưu trữ và truyền tải, bật khóa state, giới hạn chặt quyền đọc state, bảo vệ bản sao lưu và tránh in giá trị ra output hoặc log.

Base64 trong biểu diễn Secret của Kubernetes chỉ là mã hóa biểu diễn, không phải mã hóa bảo mật. Khả năng mã hóa dữ liệu Secret khi lưu trong etcd còn phụ thuộc cấu hình cluster. Người vận hành cần kiểm tra chính sách mã hóa at rest và quyền đọc Secret trong RBAC.

Với bí mật có vòng đời độc lập với hạ tầng, lựa chọn tốt hơn thường là lưu giá trị trong hệ thống quản lý bí mật chuyên dụng. Terraform có thể tạo các tài nguyên cần thiết hoặc tham chiếu tên bí mật, trong khi một cơ chế như External Secrets hoặc Secrets Store CSI đồng bộ bí mật vào workload theo chính sách của tổ chức. Nhờ đó, giá trị bí mật ít phải đi qua mã nguồn, biến Terraform và state hơn. Không xuất Secret ra output chỉ để tiện kiểm tra.

## 4. ServiceAccount và quyền RBAC

ServiceAccount đại diện cho một workload khi workload gọi Kubernetes API. Bản thân ServiceAccount chỉ cung cấp danh tính; nó không tự cấp quyền đọc hay thay đổi tài nguyên. Quyền được cấp thông qua RBAC.

RBAC sử dụng các thành phần chính sau:

| Thành phần | Phạm vi và chức năng |
|---|---|
| ServiceAccount | Danh tính cho Pod hoặc tiến trình chạy trong cluster; thuộc một namespace |
| Role | Tập hợp quy tắc quyền trong một namespace |
| RoleBinding | Gắn Role hoặc ClusterRole vào một hay nhiều chủ thể trong namespace |
| ClusterRole | Tập hợp quy tắc có thể dùng cho phạm vi cluster hoặc được tham chiếu trong namespace |
| ClusterRoleBinding | Gắn ClusterRole ở phạm vi toàn cluster |

### Ví dụ: chỉ đọc Pod và ConfigMap trong một namespace

Giả sử một thành phần trong ứng dụng `orders` cần đọc danh sách Pod và cấu hình ConfigMap trong namespace `orders` để hiển thị trạng thái. Thành phần này không cần tạo Pod, xóa tài nguyên hay đọc Secret. Ta tạo ServiceAccount, Role và RoleBinding như sau:

```hcl
resource "kubernetes_service_account_v1" "orders_observer" {
  metadata {
    name      = "orders-observer"
    namespace = kubernetes_namespace_v1.orders.metadata[0].name
  }
}

resource "kubernetes_role_v1" "orders_observer" {
  metadata {
    name      = "orders-observer"
    namespace = kubernetes_namespace_v1.orders.metadata[0].name
  }

  rule {
    api_groups = [""]
    resources  = ["pods", "configmaps"]
    verbs      = ["get", "list", "watch"]
  }
}

resource "kubernetes_role_binding_v1" "orders_observer" {
  metadata {
    name      = "orders-observer"
    namespace = kubernetes_namespace_v1.orders.metadata[0].name
  }

  subject {
    kind      = "ServiceAccount"
    name      = kubernetes_service_account_v1.orders_observer.metadata[0].name
    namespace = kubernetes_namespace_v1.orders.metadata[0].name
  }

  role_ref {
    api_group = "rbac.authorization.k8s.io"
    kind      = "Role"
    name      = kubernetes_role_v1.orders_observer.metadata[0].name
  }
}
```

Trong quy tắc trên, `api_groups = [""]` chỉ nhóm API lõi, nơi có Pod và ConfigMap. Các động từ `get`, `list`, `watch` cho phép đọc một tài nguyên, liệt kê tài nguyên và theo dõi thay đổi. RoleBinding gắn các quyền đó với đúng ServiceAccount trong namespace `orders`.

Nếu workload không cần gọi Kubernetes API, nên tắt việc tự động gắn ServiceAccount token vào Pod bằng `automount_service_account_token = false` ở ServiceAccount hoặc cấu hình Pod tương ứng. Nếu workload cần gọi API, chỉ bật hoặc mount token theo nhu cầu và dùng token ngắn hạn do Kubernetes quản lý. Không tạo token dài hạn dùng chung cho nhiều ứng dụng.

### Khi nào cần ClusterRole?

Role và RoleBinding là lựa chọn mặc định khi workload chỉ cần quyền trong một namespace. ClusterRole và ClusterRoleBinding phù hợp với thành phần quản trị cần thao tác tài nguyên toàn cluster, ví dụ controller theo dõi Pod ở nhiều namespace hoặc một công cụ vận hành cluster. Trước khi cấp quyền ở phạm vi cluster, hãy xác định rõ vì sao quyền theo namespace không đủ.

Một ClusterRole có thể được tham chiếu bởi RoleBinding để áp dụng các quy tắc của nó trong một namespace cụ thể. Nếu dùng ClusterRoleBinding, các quyền được cấp ở phạm vi cluster cho chủ thể được liên kết. Hai cách gắn này có phạm vi ảnh hưởng khác nhau, vì vậy cần xem kỹ `kind` của binding và chủ thể trước khi apply.

### Áp dụng nguyên tắc quyền tối thiểu

- Chỉ cấp các API group, resource và verb mà ứng dụng thực sự cần.
- Tránh dùng wildcard `*` cho API group, resource hoặc verb trong môi trường production.
- Không cấp quyền đọc Secret nếu ứng dụng chỉ cần đọc Pod hoặc ConfigMap.
- Không dùng ServiceAccount `default` làm danh tính chung cho nhiều workload.
- Tách ServiceAccount theo ứng dụng hoặc vai trò vận hành để có thể thu hồi quyền độc lập.
- Chỉ cấp quyền tạo hoặc sửa RBAC cho pipeline hay người vận hành có trách nhiệm quản lý quyền.
- Đánh giá tác động của việc xóa ServiceAccount hoặc RoleBinding: Pod có thể mất danh tính hoặc mất quyền gọi API ngay cả khi tiến trình vẫn đang chạy.

## 5. Quản lý thay đổi bằng Terraform

Các tài nguyên kết nối, danh tính và RBAC nên được quản lý như một phần của cấu hình hạ tầng có kiểm soát. Một quy trình triển khai có thể thực hiện theo các bước sau:

1. **Xác nhận cluster đích.** Kiểm tra kubeconfig, context, endpoint và môi trường chạy Terraform. Đảm bảo pipeline đang dùng danh tính dự kiến.
2. **Kiểm tra quyền của runner.** Xác nhận runner có thể đọc và quản lý đúng các loại tài nguyên mà cấu hình khai báo. Nếu cần cấp quyền quản trị RBAC, tách bước này theo quy trình phê duyệt quyền của tổ chức.
3. **Khởi tạo và lập kế hoạch.** Chạy `terraform init`, sau đó `terraform plan`. Đọc kỹ các thay đổi đối với Role, RoleBinding, ServiceAccount, ConfigMap và Secret; đặc biệt chú ý thao tác xóa hoặc mở rộng phạm vi quyền.
4. **Áp dụng thay đổi đã được xem xét.** Dùng `terraform apply` theo quy trình triển khai của nhóm. Với môi trường production, nên dùng plan đã được kiểm tra và quản lý quyền thực thi apply.
5. **Kiểm tra sau triển khai.** Xác nhận tài nguyên tồn tại trong đúng namespace và kiểm tra quyền thực tế của danh tính workload.

Có thể kiểm tra quyền bằng `kubectl auth can-i`. Ví dụ sau kiểm tra ServiceAccount `orders-observer` có được liệt kê Pod trong namespace `orders` hay không:

```bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:orders:orders-observer \
  --namespace=orders
```

Kết quả `yes` cho biết yêu cầu được phép theo chính sách đang có hiệu lực; `no` cho biết quyền chưa được cấp hoặc bị giới hạn bởi một cơ chế phân quyền khác. Người chạy lệnh impersonation cần có quyền impersonate chủ thể tương ứng. Có thể kiểm tra một hành động nhạy cảm mà workload không nên có, chẳng hạn đọc Secret:

```bash
kubectl auth can-i get secrets \
  --as=system:serviceaccount:orders:orders-observer \
  --namespace=orders
```

Với cấu hình ở ví dụ trên, kết quả mong đợi là `no`. Kiểm tra cả hành động được phép lẫn hành động bị từ chối giúp phát hiện quyền thừa.

Terraform state cũng là một phần của kiểm soát truy cập. Dùng remote backend phù hợp, bật mã hóa và state locking, giới hạn người hoặc pipeline được đọc state, và giữ bản sao lưu theo chính sách. Không để hai pipeline đồng thời sửa cùng state khi backend không có cơ chế khóa. Nếu tài nguyên đã tồn tại ngoài Terraform, cần xác định ownership và quy trình import trước khi đưa vào quản lý để tránh tạo trùng hoặc ghi đè cấu hình đang được hệ thống khác điều khiển.

Khi quyền thay đổi ngoài Terraform, plan có thể phát hiện drift nếu provider đọc được trạng thái thực tế. Hãy xem xét nguyên nhân trước khi apply: thay đổi thủ công có thể là sửa lỗi khẩn cấp, thay đổi do một controller khác quản lý hoặc dấu hiệu có thao tác trái quy trình. Chọn một nguồn quản lý rõ ràng cho từng tài nguyên để tránh Terraform và công cụ khác liên tục ghi đè lẫn nhau.

## 6. Chẩn đoán lỗi thường gặp

| Biểu hiện | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Không kết nối được API server hoặc timeout | Endpoint sai, DNS hoặc mạng bị chặn, cluster chưa sẵn sàng | Kiểm tra endpoint, kết nối mạng từ runner và trạng thái cluster |
| Lỗi TLS hoặc `x509` | CA không đúng, chứng chỉ không được tin cậy hoặc endpoint không khớp | Kiểm tra CA trong kubeconfig và cấu hình TLS của cluster |
| `Unauthorized` hoặc HTTP 401 | Thiếu thông tin xác thực, token hết hạn hoặc cơ chế đăng nhập không hoạt động | Kiểm tra user/context và plugin đăng nhập của kubeconfig |
| `Forbidden` hoặc HTTP 403 | Danh tính đã được xác thực nhưng không có quyền RBAC cần thiết | Kiểm tra Role, ClusterRole, binding, namespace, resource và verb |
| Tài nguyên được tạo ở sai cluster hoặc namespace | Context hoặc giá trị namespace không đúng | Xác nhận context provider và các tham chiếu namespace trong HCL |
| Terraform liên tục đề xuất thay đổi quyền | Có thay đổi ngoài Terraform, khác biệt giữa cấu hình và trạng thái thực tế hoặc nhiều công cụ cùng quản lý | Kiểm tra plan, lịch sử thay đổi và ownership của tài nguyên |

Không nên xử lý lỗi `Forbidden` bằng cách cấp `cluster-admin` ngay lập tức. Hãy xác định chính xác API group, resource, namespace và verb bị thiếu, sau đó bổ sung đúng quyền tối thiểu. Nếu lỗi là `Unauthorized`, thay đổi RoleBinding sẽ không giải quyết được vì danh tính chưa được xác thực thành công.

## 7. Tình huống tổng hợp

Một nhóm vận hành triển khai ứng dụng `orders` bằng Terraform. Pipeline cần quyền tạo namespace, ConfigMap, Secret, ServiceAccount và các đối tượng RBAC trong cluster. Ứng dụng chỉ cần đọc Pod và ConfigMap trong namespace của chính nó.

Thiết kế phù hợp gồm hai danh tính riêng. Pipeline đăng nhập bằng danh tính máy có quyền quản lý các tài nguyên được giao. Ứng dụng chạy bằng ServiceAccount `orders-observer`, được gắn Role chỉ cho phép `get`, `list`, `watch` trên Pod và ConfigMap. Pipeline không cần dùng token của ứng dụng; ứng dụng cũng không cần quyền quản trị cluster. Cấu hình không nhạy cảm được đặt trong ConfigMap. Khóa API được lấy từ hệ thống quản lý bí mật và chỉ đồng bộ vào Kubernetes Secret theo chính sách của môi trường.

Trước khi apply, nhóm kiểm tra context, quyền của runner và plan. Sau khi triển khai, nhóm xác nhận workload có thể đọc Pod và ConfigMap, đồng thời không thể đọc Secret. State được lưu trong backend từ xa có mã hóa, khóa và quyền truy cập giới hạn. Khi cần thay đổi quyền, nhóm cập nhật HCL, xem plan, áp dụng qua pipeline và kiểm tra lại cả quyền được cấp lẫn quyền bị từ chối.

## 8. Tự kiểm tra

1. Vì sao danh tính dùng bởi Terraform runner cần tách khỏi ServiceAccount của ứng dụng?
2. Khi nào nên dùng Role/RoleBinding thay vì ClusterRole/ClusterRoleBinding?
3. Vì sao `sensitive = true` không đủ để bảo vệ một giá trị Secret được Terraform quản lý?
4. Một yêu cầu trả về HTTP 401 khác HTTP 403 ở điểm nào?
5. Với workload chỉ cần đọc Pod và ConfigMap trong một namespace, cần những resource và verb RBAC nào? Vì sao không nên cấp quyền đọc Secret?

Khi thiết kế kết nối và quyền truy cập Kubernetes bằng Terraform, hãy xác định rõ cluster đích, danh tính của từng thành phần và phạm vi quyền cần thiết. Quản lý các cấu hình này trong HCL, xem xét thay đổi qua plan/apply và bảo vệ state giúp quy trình triển khai có thể kiểm soát, kiểm toán và lặp lại an toàn hơn.
