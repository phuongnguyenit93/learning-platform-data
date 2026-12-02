# Sử dụng provider phù hợp để quản lý Kubernetes hoặc dịch vụ bên ngoài

Terraform quản lý hạ tầng bằng cách mô tả trạng thái mong muốn trong các tệp cấu hình. Để giao tiếp với từng nền tảng, Terraform sử dụng **provider**: các plugin hiểu API, kiểu tài nguyên và quy trình xác thực của nền tảng đó. Trong module Terraform, việc chọn đúng provider quyết định những đối tượng có thể quản lý, cách Terraform đọc trạng thái thực tế và cách thay đổi được gửi đến hệ thống.

Module này hướng đến việc quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Khi làm việc với Kubernetes hoặc các dịch vụ bên ngoài, cần xác định rõ provider nào chịu trách nhiệm cho từng lớp tài nguyên, cấu hình quyền truy cập an toàn và kiểm soát phiên bản provider để thay đổi có thể lặp lại.

## 1. Provider làm gì trong Terraform?

Provider là cầu nối giữa Terraform và một nền tảng hoặc API. Provider cung cấp ba nhóm khả năng chính:

- **Resource** mô tả đối tượng Terraform có thể tạo, đọc, cập nhật hoặc xóa, chẳng hạn namespace, deployment, repository hay bản ghi DNS.
- **Data source** truy vấn thông tin của đối tượng đã tồn tại để cấu hình khác có thể sử dụng. Data source không nhận quyền sở hữu vòng đời đối tượng đó.
- **Cấu hình provider** xác định cách kết nối với nền tảng, ví dụ endpoint, cluster context, region, tài khoản và cơ chế xác thực.

Hai phần cấu hình thường đi cùng nhau nhưng có mục đích khác nhau:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| `required_providers` trong khối `terraform` | Khai báo provider nguồn nào cần dùng và giới hạn phiên bản | `hashicorp/kubernetes`, `hashicorp/helm` |
| Khối `provider` | Cấu hình kết nối và danh tính để provider gọi API | kubeconfig, context hoặc token |
| Khối `resource` | Khai báo đối tượng mà Terraform quản lý vòng đời | `kubernetes_namespace_v1`, `helm_release` |
| Khối `data` | Đọc thông tin từ đối tượng hiện có | Namespace hoặc thông tin tài khoản đã được tạo trước |

Tên provider cục bộ ở bên trái trong `required_providers` được dùng trong cấu hình HCL. Nguồn provider ở thuộc tính `source` xác định nhà phát hành và tên provider trên Terraform Registry. Ví dụ, tên cục bộ `kubernetes` ánh xạ tới `hashicorp/kubernetes`.

## 2. Chọn provider theo đối tượng cần quản lý

Không nên chọn provider chỉ dựa trên tên nền tảng. Hãy bắt đầu từ câu hỏi: đối tượng nào cần được Terraform quản lý, và API nào là nguồn sự thật của đối tượng đó?

| Nhu cầu | Provider thường phù hợp | Phạm vi quản lý |
| --- | --- | --- |
| Quản lý trực tiếp các đối tượng Kubernetes | Kubernetes provider | Namespace, Deployment, Service, ConfigMap, Ingress và các đối tượng Kubernetes được provider hỗ trợ |
| Cài đặt ứng dụng được đóng gói thành Helm chart | Helm provider | Vòng đời của một Helm release, giá trị cấu hình và phiên bản chart |
| Tạo cluster và tài nguyên hạ tầng cloud | Provider của cloud tương ứng | Network, máy ảo, cluster Kubernetes được cung cấp bởi cloud và các dịch vụ nền tảng |
| Quản lý API của dịch vụ SaaS hoặc hệ thống bên ngoài | Provider do nhà cung cấp dịch vụ phát hành hoặc duy trì | Repository, DNS, chính sách truy cập, giám sát hoặc tài nguyên riêng của dịch vụ |

Ví dụ, khi triển khai ứng dụng trên một cluster Kubernetes chạy trong cloud, có thể cần provider cloud để tạo network và cluster, Kubernetes provider để tạo namespace và deployment, cùng Helm provider để cài một chart. Mỗi provider quản lý một lớp đối tượng khác nhau.

Sơ đồ quan hệ điển hình:

```mermaid
flowchart TD
    A[Cloud provider] --> B[Cluster Kubernetes]
    B --> C[Kubernetes provider]
    B --> D[Helm provider]
    C --> E[Namespace, Deployment, Service]
    D --> F[Helm release]
    G[Provider của dịch vụ bên ngoài] --> H[DNS, repository hoặc tài nguyên SaaS]
```

Trước khi quyết định, hãy kiểm tra các tiêu chí sau:

1. **Độ bao phủ API:** provider có resource và data source cho đúng đối tượng cần quản lý hay không? Có hỗ trợ thuộc tính quan trọng và phiên bản API đang dùng không?
2. **Nguồn và mức độ duy trì:** provider có nguồn phát hành rõ ràng, tài liệu, lịch sử phiên bản và quy trình xử lý lỗi đủ tin cậy không?
3. **Xác thực:** provider hỗ trợ danh tính workload, cơ chế đăng nhập của nền tảng hoặc cách cấp token phù hợp với môi trường chạy Terraform không?
4. **Vòng đời và state:** resource có thể đọc lại trạng thái thực tế ổn định không? Provider xử lý import, cập nhật và xóa như thế nào?
5. **Tính tương thích:** phiên bản provider có tương thích với phiên bản Terraform, API server, chart hoặc dịch vụ đang sử dụng không?
6. **Ranh giới sở hữu:** có công cụ khác đang quản lý cùng đối tượng không? Một đối tượng nên có một chủ sở hữu vòng đời rõ ràng để tránh các công cụ ghi đè lẫn nhau.

Với Kubernetes, Kubernetes provider phù hợp khi muốn mô tả từng đối tượng bằng HCL. Helm provider phù hợp khi đơn vị triển khai là một chart đã đóng gói nhiều tài nguyên. Nếu một chart đã quản lý Deployment và Service, không nên đồng thời khai báo các đối tượng đó thành resource Kubernetes độc lập trong Terraform, trừ khi đã thiết kế rõ cách chuyển giao quyền sở hữu.

## 3. Khai báo và cấu hình Kubernetes provider

Khai báo provider trong khối `terraform` giúp Terraform biết nguồn tải plugin và phiên bản được phép sử dụng. Ví dụ sau dùng Kubernetes provider và Helm provider thuộc nhóm phiên bản 2.x:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.0"
    }

    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.0"
    }
  }
}

variable "kubeconfig_path" {
  type        = string
  description = "Đường dẫn đến kubeconfig được cấp cho tiến trình Terraform"
}

variable "kube_context" {
  type        = string
  description = "Context của cluster cần quản lý"
}

provider "kubernetes" {
  config_path    = var.kubeconfig_path
  config_context = var.kube_context
}

provider "helm" {
  kubernetes {
    config_path    = var.kubeconfig_path
    config_context = var.kube_context
  }
}
```

Trong ví dụ, `~> 2.0` cho phép các phiên bản tương thích trong nhánh 2.x theo quy tắc version constraint của Terraform. Ràng buộc phiên bản cần phản ánh phiên bản đã được kiểm thử trong dự án. Với hệ thống có yêu cầu tái lập cao, hãy kiểm soát thay đổi constraint và commit tệp `.terraform.lock.hcl` để các lần khởi tạo sử dụng cùng lựa chọn provider đã được khóa.

Khi chạy `terraform init`, Terraform tải các provider cần thiết và ghi lựa chọn phiên bản vào lock file. Chỉ dùng `terraform init -upgrade` khi chủ động nâng cấp và đã sẵn sàng kiểm tra thay đổi trong plan. Không nên dùng ràng buộc phiên bản quá rộng mà không có quy trình kiểm thử tương ứng.

Kubeconfig cho phép Kubernetes client xác định cluster, user và context. Context giúp chọn đúng cluster khi một kubeconfig chứa nhiều môi trường. Trong CI/CD, đường dẫn kubeconfig có thể được tạo tạm từ danh tính của pipeline hoặc từ hệ thống cấp thông tin xác thực. Không commit kubeconfig có thông tin đăng nhập vào repository và không đưa token trực tiếp vào mã nguồn.

## 4. Quản lý đối tượng Kubernetes bằng resource

Kubernetes provider cung cấp các resource có hậu tố phiên bản, ví dụ `kubernetes_namespace_v1` và `kubernetes_deployment_v1`. Hậu tố giúp cấu hình thể hiện rõ nhóm phiên bản API mà resource hỗ trợ.

Ví dụ sau tạo namespace và một Deployment trong namespace đó:

```hcl
resource "kubernetes_namespace_v1" "payments" {
  metadata {
    name = "payments"

    labels = {
      "managed-by" = "terraform"
    }
  }
}

resource "kubernetes_deployment_v1" "api" {
  metadata {
    name      = "api"
    namespace = kubernetes_namespace_v1.payments.metadata[0].name

    labels = {
      app = "api"
    }
  }

  spec {
    replicas = 2

    selector {
      match_labels = {
        app = "api"
      }
    }

    template {
      metadata {
        labels = {
          app = "api"
        }
      }

      spec {
        container {
          name  = "api"
          image = "nginx:1.27"

          port {
            container_port = 80
          }
        }
      }
    }
  }
}
```

Thuộc tính namespace của Deployment tham chiếu tới output của resource namespace. Tham chiếu này tạo cạnh phụ thuộc trong đồ thị Terraform: namespace được tạo trước Deployment và Terraform có thể xác định thứ tự xóa ngược lại. Cách viết tham chiếu cũng giúp tránh lặp lại tên namespace ở nhiều nơi.

Khi cần đọc một đối tượng đã tồn tại, dùng data source nếu provider hỗ trợ. Ví dụ, có thể đọc metadata của namespace hệ thống để sử dụng tên hoặc nhãn trong cấu hình khác. Data source không có nghĩa Terraform sẽ tạo hay xóa namespace đó. Trước khi dùng, cần xác minh cú pháp data source trong tài liệu của đúng phiên bản provider đã khóa.

Provider chỉ quản lý những trường được khai báo hoặc được API trả về theo cách provider hỗ trợ. Một số trường do Kubernetes tự điền, chuẩn hóa hoặc thay đổi khi admission controller hoạt động. Vì vậy, hãy xem kỹ plan khi provider đề xuất thay đổi lặp lại ở các trường do hệ thống điều khiển. Chỉ dùng `ignore_changes` cho những trường đã xác định rõ chủ sở hữu và lý do bỏ qua drift.

## 5. Dùng Helm provider cho ứng dụng đóng gói

Helm chart thường chứa nhiều manifest và cho phép cấu hình ứng dụng bằng values. Khi muốn quản lý vòng đời chart như một đơn vị, Helm provider và resource `helm_release` thường phù hợp hơn việc tách mọi manifest thành resource riêng.

```hcl
resource "helm_release" "metrics_server" {
  name       = "metrics-server"
  repository = "https://kubernetes-sigs.github.io/metrics-server/"
  chart      = "metrics-server"
  namespace  = "kube-system"

  # Trong môi trường thật, hãy khóa chart version đã được kiểm thử.
  values = [
    yamlencode({
      replicas = 1
    })
  ]
}
```

Helm provider sử dụng cấu hình Kubernetes lồng bên trong để kết nối cluster. Resource `helm_release` đại diện cho release Helm; chart có thể tạo Deployment, Service, ServiceAccount và nhiều đối tượng khác. Terraform theo dõi release thông qua Helm provider, vì vậy cần tránh khai báo lại các đối tượng do chart sở hữu bằng Kubernetes provider.

Hãy khóa phiên bản chart và kiểm tra values trước khi áp dụng. Chart có thể thay đổi tên resource, selector, mặc định bảo mật hoặc cấu trúc values giữa các phiên bản. Một plan chỉ hiển thị thay đổi release không có nghĩa mọi thay đổi bên trong chart đều dễ đọc; cần xem diff values, phiên bản chart và ghi chú phát hành của chart.

## 6. Quản lý dịch vụ bên ngoài Kubernetes

Provider không bị giới hạn ở Kubernetes. Nhiều dịch vụ bên ngoài cung cấp provider để Terraform quản lý tài nguyên thông qua API riêng. Ví dụ, provider GitHub có thể quản lý repository, quyền truy cập và một số thiết lập của tổ chức.

Ví dụ độc lập dưới đây minh họa cách khai báo provider GitHub. Trong dự án thật, hãy gộp khai báo này vào khối `required_providers` hiện có thay vì tạo nhiều khối khai báo trùng lặp:

```hcl
terraform {
  required_providers {
    github = {
      source  = "integrations/github"
      version = "~> 6.0"
    }
  }
}

variable "github_token" {
  type        = string
  sensitive   = true
  description = "Token được cấp quyền phù hợp để Terraform quản lý repository"
}

variable "github_owner" {
  type        = string
  description = "Tổ chức hoặc tài khoản sở hữu repository"
}

provider "github" {
  token = var.github_token
  owner = var.github_owner
}

resource "github_repository" "platform_docs" {
  name        = "platform-docs"
  description = "Tài liệu vận hành nền tảng"
  visibility  = "private"
}
```

Ví dụ cho thấy cùng một mô hình cấu hình được áp dụng cho API bên ngoài: khai báo nguồn provider, giới hạn phiên bản, cung cấp danh tính và tạo resource tương ứng. Trước khi dùng một provider cụ thể, cần kiểm tra tên nguồn, thuộc tính xác thực và schema resource trong tài liệu phiên bản đó; các provider khác nhau có thể dùng tên thuộc tính hoặc cách cấp token khác nhau.

Khi một thay đổi liên quan đến nhiều hệ thống, hãy chia ranh giới theo quyền sở hữu. Ví dụ, Terraform có thể tạo bản ghi DNS bằng provider DNS và triển khai ứng dụng bằng Kubernetes provider. Việc tạo DNS không tự đảm bảo ứng dụng đã sẵn sàng nhận traffic; cần thêm bước kiểm tra endpoint hoặc health check phù hợp với kiến trúc.

## 7. Dùng nhiều cấu hình provider với alias

Một cấu hình provider mặc định có thể không đủ khi cần quản lý nhiều cluster, tài khoản hoặc region. Terraform cho phép khai báo nhiều cấu hình cho cùng một provider bằng thuộc tính `alias`.

```hcl
provider "kubernetes" {
  alias         = "production"
  config_path   = var.production_kubeconfig_path
  config_context = var.production_kube_context
}

resource "kubernetes_namespace_v1" "platform" {
  provider = kubernetes.production

  metadata {
    name = "platform"
  }
}
```

Thuộc tính `provider` trên resource chỉ rõ cấu hình nào sẽ thực hiện thao tác. Điều này hữu ích khi cùng một repository quản lý môi trường staging và production hoặc khi một module triển khai workload lên cluster được chọn từ bên ngoài.

Khi gọi child module, có thể truyền provider đã cấu hình qua thuộc tính `providers`:

```hcl
module "production_workloads" {
  source = "./modules/workloads"

  providers = {
    kubernetes = kubernetes.production
  }
}
```

Child module cần khai báo yêu cầu provider tương ứng và sử dụng tên cục bộ được truyền vào. Nếu module chỉ nhận provider từ bên gọi, không nên tự tạo một cấu hình xác thực khác bên trong module. Cách này làm rõ nơi quyết định cluster đích và giúp tái sử dụng module.

Khi chỉ khai báo các cấu hình có alias, Terraform có thể tạo một cấu hình mặc định không có thuộc tính cấu hình. Resource không chỉ định alias sẽ dùng cấu hình mặc định đó và có thể thất bại khi kết nối. Vì vậy, hãy kiểm tra mọi resource và module có dùng đúng provider alias.

## 8. Xử lý phụ thuộc giữa cluster và tài nguyên Kubernetes

Một tình huống phổ biến là dùng cloud provider để tạo cluster, sau đó dùng Kubernetes provider để triển khai workload. Hai lớp này có phụ thuộc về mặt vận hành:

1. Cloud provider tạo network, identity và cluster.
2. Cluster hoàn tất khởi tạo, API endpoint có thể truy cập và danh tính triển khai có quyền phù hợp.
3. Kubernetes provider kết nối cluster để tạo namespace, workload và service.
4. Helm provider cài chart sau khi cluster sẵn sàng và các namespace cần thiết đã tồn tại.

Provider configuration thường cần thông tin kết nối ngay trong quá trình Terraform lập kế hoạch và khởi tạo thao tác. Nếu cluster chưa tồn tại hoặc endpoint chưa sẵn sàng, chỉ thêm `depends_on` vào resource Kubernetes không phải lúc nào cũng giải quyết được vấn đề kết nối của provider.

Với môi trường quan trọng, nên tách việc tạo cluster và triển khai workload thành các root module hoặc state riêng, có đầu ra rõ ràng như endpoint, certificate authority và thông tin định danh cần thiết. Pipeline thực hiện giai đoạn tạo cluster trước, kiểm tra cluster hoạt động, sau đó mới chạy Terraform cho workload. Cách này cũng giới hạn phạm vi plan và quyền truy cập của từng giai đoạn.

Nếu hai resource có quan hệ phụ thuộc mà Terraform không thể suy ra từ tham chiếu thuộc tính, có thể dùng `depends_on` để khai báo thứ tự. Chỉ thêm phụ thuộc tường minh khi có lý do thực tế; phụ thuộc quá rộng làm đồ thị khó hiểu và giảm khả năng thực hiện song song.

## 9. Bảo vệ thông tin xác thực và state

Provider cần danh tính có quyền truy cập API. Hãy cấp quyền tối thiểu theo công việc Terraform thực hiện, tách danh tính giữa môi trường và ưu tiên cơ chế xác thực ngắn hạn hoặc danh tính workload do nền tảng hỗ trợ.

Một số nguyên tắc thực hành:

- Lấy token hoặc thông tin đăng nhập từ biến môi trường, secret manager hoặc cơ chế identity của CI/CD. Không ghi bí mật vào tệp HCL, tệp biến được commit hoặc câu lệnh hiển thị trong log.
- Đánh dấu biến nhạy cảm bằng `sensitive = true` để Terraform hạn chế hiển thị giá trị trong một số đầu ra. Thuộc tính này không mã hóa hay loại bỏ giá trị khỏi state.
- Dùng remote backend có mã hóa khi lưu trữ, kiểm soát quyền đọc/ghi, bật khóa state nếu backend hỗ trợ và giới hạn người có thể truy cập state.
- Xem state như dữ liệu nhạy cảm. Resource Kubernetes Secret hoặc thuộc tính do API trả về có thể làm lộ dữ liệu nhạy cảm trong state, kể cả khi đầu ra được đánh dấu sensitive.
- Cân nhắc dùng hệ thống quản lý secret chuyên dụng và cơ chế đồng bộ secret vào cluster. Chỉ đưa giá trị secret trực tiếp vào Terraform khi đã hiểu rõ nơi lưu, quyền truy cập và thời hạn lưu giữ.
- Không chia sẻ kubeconfig hoặc token production giữa người dùng và pipeline nếu không cần thiết. Ghi rõ danh tính, cluster và môi trường đích trong quy trình triển khai.

Ví dụ `github_token` ở trên được đánh dấu sensitive để hạn chế hiển thị trong plan và log. Tuy vậy, token vẫn phải được truyền từ nguồn bí mật an toàn và state vẫn cần được bảo vệ. Không nên xem `sensitive` là biện pháp thay thế cho quản lý bí mật.

## 10. Quy trình làm việc với provider

Một quy trình có kiểm soát giúp phát hiện lỗi xác thực, sai cluster hoặc thay đổi ngoài dự kiến trước khi tác động đến hệ thống:

1. **Xác định đối tượng và chủ sở hữu.** Liệt kê đối tượng cần quản lý, API tạo ra đối tượng và công cụ đang quản lý chúng. Chọn một provider chịu trách nhiệm cho mỗi vòng đời.
2. **Kiểm tra provider.** Xác nhận nguồn phát hành, resource/data source, phiên bản Terraform tương thích, cách xác thực và các giới hạn API.
3. **Khai báo phiên bản.** Đặt source và version constraint trong `required_providers`; chạy `terraform init` để tạo hoặc cập nhật lock file theo quy trình của dự án.
4. **Cấu hình danh tính và đích kết nối.** Xác nhận account, region, cluster context, namespace và quyền của danh tính đang chạy Terraform.
5. **Định dạng và xác thực cấu hình.** Chạy `terraform fmt -check` và `terraform validate` trong quy trình kiểm tra mã.
6. **Đọc plan.** Chạy `terraform plan`, kiểm tra resource được tạo, cập nhật, thay thế hoặc xóa. Xác nhận mọi thay đổi thuộc đúng môi trường và đúng provider.
7. **Áp dụng có kiểm soát.** Chỉ áp dụng plan đã được người có trách nhiệm xem xét và phê duyệt theo quy trình của nhóm.
8. **Kiểm tra trạng thái sau triển khai.** Đọc lại trạng thái bằng Terraform và kiểm tra đối tượng qua công cụ của nền tảng, ví dụ Kubernetes API hoặc giao diện dịch vụ bên ngoài.
9. **Quản lý đối tượng đã tồn tại.** Nếu cần đưa một đối tượng có sẵn vào Terraform, hãy dùng quy trình import phù hợp với resource và phiên bản Terraform, sau đó đối chiếu cấu hình với trạng thái thực tế trước khi áp dụng.
10. **Nâng cấp có kế hoạch.** Khi đổi phiên bản provider hoặc chart, đọc ghi chú phát hành, cập nhật lock file có chủ đích, tạo plan và kiểm thử trong môi trường phù hợp.

Không nên chạy plan bằng một kubeconfig rồi apply bằng một context khác. Cùng một địa chỉ resource trong state có thể trỏ tới các cluster khác nhau tùy cấu hình provider. Vì vậy, phải cố định và ghi nhận môi trường đích trong pipeline, đồng thời hạn chế thay đổi provider alias giữa các lần áp dụng.

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Provider không tải được hoặc không tìm thấy | Sai source, version constraint không phù hợp hoặc registry không truy cập được | Kiểm tra `required_providers`, lock file, mạng và nguồn phát hành |
| Kubernetes API trả về lỗi xác thực | Kubeconfig hết hạn, context sai hoặc danh tính thiếu quyền | Xác minh context, cơ chế cấp token và quyền RBAC của danh tính pipeline |
| Resource bị tạo ở cluster không mong muốn | Provider alias hoặc biến context trỏ nhầm môi trường | Đối chiếu provider được gắn vào resource, context và thông tin endpoint trước plan |
| Plan lặp lại thay đổi không cần thiết | API server chuẩn hóa giá trị, controller thay đổi trường hoặc provider xử lý default khác nhau | Xem diff chi tiết, xác định chủ sở hữu của trường và kiểm tra tài liệu provider |
| Helm release không cài được | Sai repository/chart/version, namespace chưa tồn tại hoặc cluster chưa sẵn sàng | Kiểm tra thông tin chart, quyền truy cập, namespace và trạng thái API server |
| Provider bên ngoài trả lỗi giới hạn hoặc quyền | Token thiếu scope, hết hạn hoặc API áp dụng rate limit | Thu hẹp quyền đúng mức, cấp lại danh tính theo quy trình và điều chỉnh tần suất thao tác |
| Xóa resource gây ảnh hưởng workload | Terraform đang sở hữu đối tượng quan trọng hoặc chart bị thay thế | Đọc plan, kiểm tra quan hệ phụ thuộc và chính sách bảo vệ trước khi apply |

Khi gặp lỗi, nên phân loại trước: lỗi tải plugin, lỗi cấu hình provider, lỗi xác thực, lỗi API/schema hay lỗi phụ thuộc. Phân loại đúng giúp tránh thay đổi resource khi vấn đề thực tế nằm ở kết nối hoặc danh tính.

## 12. Tình huống thực hành

Một nhóm nền tảng cần triển khai ứng dụng thanh toán lên cluster production và tạo repository chứa cấu hình vận hành. Nhóm quyết định:

- Cloud team đã tạo cluster và quản lý vòng đời cluster bằng cloud provider.
- Terraform workload stack dùng Kubernetes provider để tạo namespace và Deployment.
- Một chart giám sát được cài bằng Helm provider.
- GitHub provider tạo repository riêng cho tài liệu vận hành.

Trước khi viết HCL, nhóm lập bảng sở hữu:

| Đối tượng | Provider | Chủ sở hữu vòng đời |
| --- | --- | --- |
| Cluster production | Cloud provider | Cloud infrastructure stack |
| Namespace và Deployment của ứng dụng | Kubernetes provider | Workload stack |
| Release của chart giám sát | Helm provider | Workload stack |
| Repository tài liệu vận hành | GitHub provider | Repository stack |

Nhóm cấu hình danh tính riêng cho pipeline production và pipeline repository. Workload stack chỉ chạy sau khi cluster health check thành công. Các resource do Helm chart tạo không được khai báo lại thành resource Kubernetes độc lập. State được lưu trong backend có kiểm soát quyền truy cập và khóa.

Khi review plan, người vận hành cần xác nhận Kubernetes provider đang trỏ đúng context production, Deployment chỉ thay đổi số replica hoặc image theo yêu cầu, Helm release dùng đúng chart version đã kiểm thử và GitHub provider chỉ thay đổi repository thuộc tổ chức được chỉ định. Sau apply, nhóm kiểm tra Deployment rollout, trạng thái release Helm và quyền truy cập repository.

Nếu cần chuyển một Deployment từ cách quản lý thủ công sang Terraform, nhóm phải xác định resource address, import đối tượng theo hướng dẫn của provider và so sánh cấu hình HCL với trạng thái hiện có. Việc import chỉ đưa đối tượng vào state; nó không tự tạo ra cấu hình chính xác và không bảo đảm plan tiếp theo không thay đổi đối tượng. Chỉ áp dụng sau khi plan đã được rà soát.

## 13. Câu hỏi tự kiểm tra

1. `required_providers` và khối `provider` giải quyết hai nhiệm vụ nào khác nhau?
2. Trong trường hợp nào Kubernetes provider phù hợp hơn Helm provider, và ngược lại?
3. Vì sao nên tách giai đoạn tạo cluster khỏi giai đoạn triển khai workload trong một số kiến trúc?
4. Khi dùng provider alias cho nhiều cluster, thuộc tính nào trên resource xác định cấu hình provider cần dùng?
5. Vì sao `sensitive = true` không đủ để bảo vệ token hoặc Kubernetes Secret?
6. Nếu một Helm chart tạo Deployment, điều gì có thể xảy ra nếu Terraform đồng thời quản lý Deployment đó bằng Kubernetes provider?

Khi trả lời, hãy liên hệ mỗi lựa chọn provider với đối tượng được quản lý, danh tính truy cập, state và quy trình thay đổi. Một cấu hình tốt phải giúp người review xác định được Terraform sẽ gọi API nào, tác động tới môi trường nào và ai chịu trách nhiệm cho vòng đời của từng đối tượng.
