# Phân chia vòng đời cụm với tài nguyên phụ thuộc bên trong cụm

**Chương: Kubernetes và dịch vụ**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Khi dùng Terraform để quản lý Kubernetes, có hai nhóm tài nguyên có vòng đời liên quan nhưng không giống nhau: hạ tầng tạo nên cụm Kubernetes và các đối tượng chỉ tồn tại bên trong Kubernetes API của cụm đó.

Nhóm thứ nhất gồm control plane, node group, network, IAM hoặc identity integration và các thành phần nền tảng để cụm có thể hoạt động. Nhóm thứ hai gồm namespace, service account, RBAC, deployment, service, ingress, Helm release, custom resource và những đối tượng ứng dụng khác. Nhóm thứ hai cần cụm và Kubernetes API sẵn sàng trước khi Terraform có thể tạo hoặc đọc chúng.

Nếu hai nhóm bị gộp vào một quy trình không xét đến thời điểm provider có thể kết nối, Terraform có thể không lập được plan, không khởi tạo được provider hoặc không xóa được đối tượng bên trong cụm khi cụm đã bị hủy. Bài học này giải thích cách chia ranh giới cấu hình, state và pipeline để bảo đảm cụm được tạo trước các tài nguyên phụ thuộc, còn các tài nguyên bên trong cụm được dọn trước khi hủy cụm.

## 1. Hai lớp tài nguyên có vòng đời khác nhau

Một nền tảng Kubernetes thường có hai lớp:

| Lớp | Ví dụ | Điều kiện để hoạt động |
|---|---|---|
| Hạ tầng và vòng đời cụm | VPC, subnet, security group, Kubernetes control plane, node group, cluster identity | Cloud API, network và quyền quản trị hạ tầng |
| Tài nguyên bên trong cụm | Namespace, RBAC, Deployment, Service, Ingress, ConfigMap, Secret, Helm release, custom resource | Kubernetes API của một cụm đang hoạt động và có thể truy cập |

Với Amazon EKS, nhóm đầu có thể gồm EKS cluster, managed node group, IAM role, VPC và EKS add-on do dịch vụ quản lý. Nhóm sau có thể gồm namespace, service account, role binding, deployment, service và Helm release được cài thông qua Kubernetes hoặc Helm provider.

Với GKE hoặc AKS, cách phân chia tương tự: Terraform tạo cluster và hạ tầng cloud; sau đó một cấu hình khác kết nối vào Kubernetes API để quản lý các đối tượng trong cụm.

Không phải mọi add-on đều thuộc cùng một lớp. Một add-on được cloud provider quản lý như một cluster add-on có thể thuộc vòng đời cụm; một chart được cài bằng Helm hoặc một Kubernetes Deployment có thể thuộc vòng đời tài nguyên bên trong cụm. Hãy xác định ai sở hữu từng đối tượng và công cụ nào chịu trách nhiệm cập nhật nó.

## 2. Vì sao tài nguyên bên trong cụm phụ thuộc vào cluster?

Terraform Kubernetes provider cần thông tin kết nối và xác thực để gọi Kubernetes API. Thông tin đó thường bao gồm:

- API server endpoint.
- Certificate authority data hoặc trust configuration.
- Credential hoặc cơ chế xác thực như cloud identity/exec plugin.
- Network route, DNS và firewall cho phép runner truy cập API.
- Quyền RBAC phù hợp với loại đối tượng cần quản lý.

Các thông tin này thường chỉ có sau khi cluster được tạo. Ví dụ, endpoint và certificate authority của một EKS cluster mới là output của thao tác tạo cluster.

Một Kubernetes resource như namespace hoặc deployment không thể được tạo nếu API server chưa tồn tại hoặc runner chưa thể kết nối. Vì vậy, dependency không chỉ là quan hệ giữa hai resource trong HCL; nó còn là điều kiện về thời điểm provider được cấu hình và môi trường thực thi.

## 3. Phân biệt dependency graph với thứ tự triển khai nhiều giai đoạn

Trong một Terraform root configuration, tham chiếu thuộc tính resource tạo dependency edge. Terraform có thể dùng graph để tạo resource theo thứ tự và hủy resource theo thứ tự ngược.

Ví dụ, một volume attachment tham chiếu volume ID và instance ID nên Terraform biết hai đối tượng cần tồn tại trước attachment. Nhưng Kubernetes provider là thành phần cần được cấu hình để truy cập một API server. Nếu endpoint của API server chỉ được tạo trong cùng lần apply, provider có thể không có cấu hình đã biết tại thời điểm Terraform cần khởi tạo provider.

Đây là điểm khác nhau quan trọng:

- Dependency graph sắp xếp các thao tác resource mà Terraform đã có thể lập kế hoạch.
- Provider configuration cần có đủ thông tin để khởi tạo provider và giao tiếp với API.
- Pipeline nhiều giai đoạn bảo đảm một hệ thống nền tảng được tạo và sẵn sàng trước khi cấu hình phụ thuộc bắt đầu.

Thêm một dependency vào resource không tự làm cho Kubernetes API xuất hiện sớm hơn, cũng không biến endpoint unknown thành một giá trị đã biết trong plan.

## 4. Hạn chế khi tạo cluster và Kubernetes resources trong cùng một lần apply

Một cấu hình có thể khai báo module tạo EKS cluster và Kubernetes provider dùng endpoint từ module đó. Tuy nhiên, nếu endpoint, certificate hoặc token chỉ có sau khi cluster được tạo, provider có thể không khởi tạo được ở thời điểm cần thiết.

Một số triệu chứng thường gặp:

- Provider báo thiếu host hoặc cấu hình kết nối.
- Terraform không thể xác định giá trị cần thiết để khởi tạo provider.
- Data source dùng để lấy thông tin cluster bị trì hoãn đến apply, trong khi provider cần dữ liệu đó sớm hơn.
- Plan đầu tiên thất bại dù module cluster có dependency đúng.
- Một lần apply tiếp theo chạy được vì cluster đã tồn tại từ trước.

Không nên dựa vào việc chạy lại apply như một giải pháp kiến trúc. Cấu hình cần có ranh giới rõ giữa giai đoạn tạo cluster và giai đoạn quản lý tài nguyên bên trong cluster.

## 5. Kiến trúc hai giai đoạn

Một cách tổ chức dễ vận hành là chia thành hai root configuration hoặc hai pipeline stage:

1. **Cluster foundation:** tạo network, identity, control plane, node group và các thành phần nền tảng.
2. **In-cluster resources:** sau khi cluster sẵn sàng, đọc thông tin cluster, cấu hình Kubernetes/Helm provider và tạo namespace, RBAC, workload cùng add-on thuộc lớp này.

~~~text
Repository
├── cluster/
│   ├── versions.tf
│   ├── main.tf
│   ├── variables.tf
│   └── outputs.tf
└── in-cluster/
    ├── versions.tf
    ├── providers.tf
    ├── namespaces.tf
    ├── workloads.tf
    └── variables.tf

Pipeline
  1. plan/apply cluster/
  2. kiểm tra cluster ACTIVE và API truy cập được
  3. plan/apply in-cluster/
~~~

Hai root configuration có state riêng. Giai đoạn thứ hai chỉ bắt đầu khi giai đoạn thứ nhất đã hoàn tất và điều kiện readiness được xác minh.

Việc chia thành hai stage không bắt buộc phải là hai repository. Có thể dùng một repository với hai thư mục root, hai pipeline job hoặc hai workspace có dependency được điều phối rõ ràng.

## 6. Phân biệt module boundary và state boundary

Module là cách tổ chức và tái sử dụng cấu hình. Các module con được gọi từ cùng một root module vẫn thuộc cùng một Terraform state.

Ví dụ:

~~~hcl
module "cluster" {
  source = "./modules/cluster"
}

module "in_cluster" {
  source = "./modules/in-cluster"
}
~~~

Hai module trên vẫn được quản lý trong cùng một root configuration và state. Chia thư mục hoặc tạo module con không tự tạo ra một giai đoạn triển khai độc lập.

Nếu muốn tách state, cần có các root configuration/backend/workspace độc lập. Khi đó:

- Cluster state sở hữu tài nguyên cloud và vòng đời cụm.
- In-cluster state sở hữu các đối tượng Kubernetes/Helm.
- Pipeline chuyển thông tin cluster từ stage thứ nhất sang stage thứ hai.
- Pipeline cũng phải điều phối thứ tự destroy theo chiều ngược lại.

State boundary nên phản ánh ownership, quyền truy cập và vòng đời thực tế. Không tách state chỉ để tăng số lượng workspace; mỗi state bổ sung thêm quy trình truyền dữ liệu, locking, backup và phối hợp.

## 7. Xác định contract giữa hai giai đoạn

Giai đoạn cluster cần công bố đủ thông tin để giai đoạn in-cluster kết nối, nhưng không nên xuất credential lâu dài.

Một contract có thể gồm:

| Giá trị | Mục đích |
|---|---|
| Cluster name | Định danh cụm |
| Cloud region/project/resource group | Xác định phạm vi cloud |
| API endpoint | Địa chỉ Kubernetes API |
| CA certificate data | Xác minh máy chủ API |
| Cluster identifier/ARN | Liên kết với cloud resource và audit |
| Identity role hoặc access method | Cách runner xác thực |

Endpoint và CA data không phải credential thay cho IAM/RBAC. Không công bố token ngắn hạn hoặc private key trong output chỉ để stage sau sử dụng.

Có thể truyền cluster name và region qua pipeline variables rồi dùng cloud data source ở stage in-cluster để đọc endpoint/CA. Cách này giảm việc phải chia sẻ toàn bộ Terraform state cho consumer.

## 8. Hạn chế khi dùng remote state để truyền thông tin

Data source terraform_remote_state có thể đọc output của state khác. Tuy nhiên, người có quyền đọc remote state có thể tiếp cận toàn bộ state snapshot tùy backend và cơ chế truy cập, không chỉ một output được tham chiếu trong HCL.

Nếu chỉ cần cluster name, region hoặc một endpoint, hãy cân nhắc:

- Truyền các giá trị không nhạy cảm qua pipeline artifact/variables.
- Đọc resource bằng data source của cloud provider.
- Dùng một registry/config store có quyền truy cập hẹp.
- Chỉ dùng remote state khi consumer thực sự cần contract output và quyền đọc state đã được chấp nhận.

Không lưu token Kubernetes dài hạn trong Terraform output hoặc remote state. Credential nên được tạo theo danh tính workload/runner và có thời hạn phù hợp.

## 9. Ví dụ cluster stage công bố thông tin cụm

Ví dụ dưới đây minh họa root configuration tạo EKS cluster thông qua một module. Module source chỉ là ví dụ; trong dự án thực tế cần chọn module và version đã được tổ chức kiểm duyệt.

~~~hcl
module "cluster" {
  source  = "terraform-aws-modules/eks/aws"
  version = "~> 20.0"

  cluster_name    = var.cluster_name
  cluster_version = var.kubernetes_version
  vpc_id          = var.vpc_id
  subnet_ids      = var.private_subnet_ids

  eks_managed_node_groups = {
    application = {
      instance_types = ["m6i.large"]
      min_size       = 2
      max_size       = 4
      desired_size   = 2
    }
  }
}

output "cluster_name" {
  description = "Name of the Kubernetes cluster"
  value       = module.cluster.cluster_name
}

output "cluster_arn" {
  description = "Cloud identifier of the cluster"
  value       = module.cluster.cluster_arn
}
~~~

Các input như VPC ID và subnet IDs được giả định là đã có từ network foundation. Module EKS cụ thể có thể yêu cầu thêm IAM, access entries, encryption, logging, endpoint access và các thiết lập khác. Cần cấu hình theo version module được pin và chuẩn bảo mật của tổ chức.

Cluster stage không cần tạo Deployment hoặc Helm release của ứng dụng. Nó tập trung vào nền tảng để Kubernetes API có thể hoạt động.

## 10. Cấu hình provider trong in-cluster stage

Sau khi cluster đã tồn tại, root configuration thứ hai có thể đọc thông tin cluster bằng data source. Ví dụ với EKS:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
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

provider "aws" {
  region = var.aws_region
}

data "aws_eks_cluster" "target" {
  name = var.cluster_name
}

data "aws_eks_cluster_auth" "target" {
  name = var.cluster_name
}

provider "kubernetes" {
  host                   = data.aws_eks_cluster.target.endpoint
  cluster_ca_certificate = base64decode(
    data.aws_eks_cluster.target.certificate_authority[0].data
  )
  token = data.aws_eks_cluster_auth.target.token
}

provider "helm" {
  kubernetes {
    host                   = data.aws_eks_cluster.target.endpoint
    cluster_ca_certificate = base64decode(
      data.aws_eks_cluster.target.certificate_authority[0].data
    )
    token = data.aws_eks_cluster_auth.target.token
  }
}
~~~

Ví dụ giả định cluster đã tồn tại trước khi stage này chạy, AWS provider có quyền đọc thông tin cluster và runner có network route tới Kubernetes API. Token được lấy theo cơ chế xác thực EKS của AWS; trong môi trường thật cần cân nhắc credential ngắn hạn, exec authentication và cách provider version hỗ trợ.

Không dùng ví dụ này để tạo cluster và cấu hình Kubernetes provider phụ thuộc endpoint mới trong cùng lần apply đầu tiên. Mục tiêu của stage riêng là để endpoint và thông tin kết nối đã tồn tại trước khi provider Kubernetes được khởi tạo.

## 11. Tạo namespace và workload trong stage phụ thuộc

Khi provider đã kết nối được, có thể quản lý các đối tượng Kubernetes:

~~~hcl
resource "kubernetes_namespace_v1" "application" {
  metadata {
    name = var.namespace

    labels = {
      environment = var.environment
      managed-by  = "terraform"
    }
  }
}

resource "kubernetes_deployment_v1" "application" {
  metadata {
    name      = "application"
    namespace = kubernetes_namespace_v1.application.metadata[0].name
  }

  spec {
    replicas = var.replicas

    selector {
      match_labels = {
        app = "application"
      }
    }

    template {
      metadata {
        labels = {
          app = "application"
        }
      }

      spec {
        container {
          name  = "application"
          image = var.container_image

          port {
            container_port = 8080
          }
        }
      }
    }
  }
}
~~~

Deployment tham chiếu namespace resource nên Terraform có dependency edge rõ ràng. Terraform tạo namespace trước workload và hủy workload trước namespace khi cả hai thuộc cùng một state.

Ví dụ rút gọn để minh họa quan hệ; cấu hình thực tế cần thêm resource requests/limits, probes, security context, image pull policy, rollout strategy và các yêu cầu network/security.

## 12. Quản lý Helm release và namespace

Helm provider cũng cần Kubernetes API sẵn sàng. Có thể quản lý namespace riêng rồi cài chart vào namespace đó:

~~~hcl
resource "helm_release" "application" {
  name       = "application"
  repository = var.chart_repository
  chart      = var.chart_name
  version    = var.chart_version
  namespace  = kubernetes_namespace_v1.application.metadata[0].name

  create_namespace = false
  wait              = true
  timeout           = 600

  values = var.chart_values
}
~~~

Helm release tham chiếu namespace nên Terraform biết thứ tự tạo/hủy. Chỉ nên để một công cụ sở hữu một release hoặc một Kubernetes object. Không quản lý cùng một Deployment bằng Helm, Kubernetes provider và GitOps controller cùng lúc nếu không có ranh giới ownership rõ.

Nếu Argo CD hoặc Flux sở hữu workload sau khi bootstrap, Terraform nên quản lý phần nền tảng cần thiết và giao quyền quản lý ứng dụng cho GitOps. Tránh để Terraform và GitOps liên tục ghi đè cấu hình của nhau.

## 13. Tách cluster-scoped và namespaced resources

Kubernetes có hai phạm vi đối tượng:

- **Cluster-scoped:** không nằm trong namespace, ví dụ ClusterRole, ClusterRoleBinding, CustomResourceDefinition và một số policy/network objects.
- **Namespaced:** thuộc một namespace, ví dụ Deployment, Service, ConfigMap, Secret, Role và RoleBinding.

Cluster-scoped resources có thể ảnh hưởng nhiều workload hoặc nhiều namespace. Nên xác định owner và quyền quản trị riêng, đặc biệt với RBAC và CRD.

Một cấu trúc có thể chia:

~~~text
in-cluster/
├── cluster-scoped/
│   ├── crds.tf
│   ├── cluster-rbac.tf
│   └── admission-policy.tf
├── namespaces/
│   └── namespaces.tf
└── applications/
    ├── services.tf
    └── helm-releases.tf
~~~

Đây là cách chia file trong một root configuration; nó chưa tự tạo state riêng. Nếu CRD hoặc cluster-scoped resource có vòng đời và owner độc lập, có thể cân nhắc root configuration/state riêng sau khi đánh giá chi phí điều phối.

## 14. CRD và custom resources cần thứ tự riêng

CustomResourceDefinition (CRD) mở rộng Kubernetes API bằng một loại resource mới. Custom resource chỉ có thể được tạo khi API server đã nhận và phục vụ schema của CRD tương ứng.

Ví dụ:

1. Cài CRD của một operator.
2. Chờ API server đăng ký CRD và discovery endpoint sẵn sàng.
3. Cài operator controller.
4. Tạo custom resource mà controller quản lý.

Chỉ có dependency edge giữa hai Terraform resource chưa chắc đủ nếu provider cần schema của CRD ngay trong plan. Với một số provider/resource như Kubernetes manifest, schema discovery có thể xảy ra trước apply. Khi đó, tạo CRD và custom resource trong cùng một plan có thể thất bại dù có tham chiếu hoặc depends_on.

Giải pháp chắc chắn hơn là chia thành các giai đoạn:

- Stage A: cài CRD và thành phần API cần thiết.
- Stage B: xác minh CRD đã được đăng ký và API discovery hoạt động.
- Stage C: tạo custom resources.

Nếu operator hoặc chart tự cài CRD, cần kiểm tra hành vi của chart version và provider. Không giả định CRD được cài xong đồng nghĩa custom resource có thể lập plan ngay lập tức.

## 15. Vì sao depends_on không giải quyết mọi vấn đề?

depends_on thêm quan hệ thứ tự trong dependency graph. Nó hữu ích khi có một dependency hành vi mà Terraform không thể suy ra từ tham chiếu thuộc tính.

Tuy nhiên, depends_on không:

- Tạo cluster trước thời điểm provider cần khởi tạo.
- Làm endpoint unknown trở thành known trong plan.
- Tự cấp quyền RBAC hoặc cloud IAM.
- Tự bảo đảm API server đã sẵn sàng nhận mọi loại resource.
- Chờ CRD discovery hoặc controller readiness nếu provider không có cơ chế wait tương ứng.
- Tạo thứ tự giữa hai root configuration/state độc lập.

Với hai state riêng, thứ tự phải được điều phối bởi pipeline hoặc hệ thống orchestration bên ngoài Terraform. Một depends_on trong state in-cluster không thể tham chiếu resource thuộc state cluster khác như một resource graph nội bộ.

## 16. Điều phối thứ tự apply trong CI/CD

Pipeline nên biểu diễn rõ quan hệ stage:

~~~mermaid
flowchart TD
    A[Checkout và xác định versions] --> B[Cluster plan]
    B --> C[Review và approve cluster plan]
    C --> D[Apply cluster]
    D --> E[Kiểm tra cluster ACTIVE]
    E --> F[Kiểm tra endpoint, auth và network]
    F --> G[In-cluster plan]
    G --> H[Review policy và workload diff]
    H --> I[Approve in-cluster apply]
    I --> J[Apply namespaces, RBAC, Helm và workloads]
    J --> K[Smoke test và quan sát rollout]
~~~

Không nên chỉ dựa vào việc cluster resource đã được tạo trong state. Cần kiểm tra readiness ở lớp dịch vụ: control plane hoạt động, node capacity sẵn sàng, API endpoint truy cập được và runner có quyền cần thiết.

Pipeline cũng nên có cơ chế serialization theo state. Hai run cùng ghi một state cần được xếp hàng hoặc khóa phù hợp để tránh xung đột.

## 17. Thứ tự destroy phải đi ngược thứ tự provision

Nếu in-cluster resources phụ thuộc cluster, phải dọn chúng khi Kubernetes API vẫn còn hoạt động.

Thứ tự decommission:

1. Dừng hoặc chuyển workload theo kế hoạch.
2. Hủy Helm release và các ứng dụng do Terraform quản lý.
3. Xóa namespaced resources.
4. Xóa custom resources trước khi xóa CRD/operator nếu dependency yêu cầu.
5. Xóa cluster-scoped resources và add-on do in-cluster state quản lý.
6. Xác minh state in-cluster đã được dọn và không còn resource cần giữ.
7. Hủy node group và cluster.
8. Hủy network/identity chỉ khi không còn consumer.

~~~mermaid
flowchart TD
    A[Freeze thay đổi ứng dụng] --> B[Destroy workload và Helm releases]
    B --> C[Destroy custom resources]
    C --> D[Destroy CRD/operator theo dependency]
    D --> E[Destroy RBAC và namespace]
    E --> F[Verify in-cluster state sạch]
    F --> G[Destroy node groups]
    G --> H[Destroy control plane]
    H --> I[Retire network và identity khi an toàn]
~~~

Không hủy cluster state trước rồi mới cố chạy terraform destroy cho in-cluster state. Khi API server không còn, Kubernetes provider có thể không kết nối được để xóa resource, dẫn đến orphaned objects trong state hoặc lỗi destroy.

Nếu cần giữ dữ liệu trong PersistentVolume hoặc dịch vụ ngoài cluster, phải có kế hoạch backup/transfer trước khi xóa workload và PVC.

## 18. PersistentVolume và dữ liệu không nên bị xóa nhầm

Kubernetes storage có các đối tượng PersistentVolume (PV), PersistentVolumeClaim (PVC) và StorageClass. Vòng đời dữ liệu có thể khác vòng đời Deployment hoặc cluster.

Các điểm cần xem xét:

- PVC có thuộc workload sắp bị xóa không?
- PV reclaim policy là Retain hay Delete?
- Storage backend là EBS, disk cloud, file storage hay dịch vụ khác?
- Snapshot/backup có được tạo và xác minh không?
- Khi xóa namespace, PVC có bị xóa theo không?
- Khi xóa PVC, PV hoặc backing disk có bị xóa không?

Reclaim policy Delete có thể dẫn đến xóa backing storage sau khi claim được giải phóng. Retain giữ lại volume để xử lý thủ công, nhưng cần quy trình ownership và cleanup riêng.

Terraform destroy không nên được dùng như một lệnh dọn ứng dụng chung khi namespace có dữ liệu cần giữ. Tách state hoặc resource ownership cho storage quan trọng và kiểm tra reclaim policy trước decommission.

## 19. Quản lý Secret và dữ liệu nhạy cảm

Kubernetes Secret có thể được tạo bằng Kubernetes provider, nhưng giá trị secret có thể xuất hiện trong Terraform state hoặc plan. Đánh dấu sensitive chủ yếu kiểm soát hiển thị; nó không làm dữ liệu biến mất khỏi state.

Nguyên tắc:

- Không đưa password/token trực tiếp vào HCL hoặc repository.
- Ưu tiên external secret manager và workload identity khi phù hợp.
- Giới hạn quyền đọc state in-cluster.
- Bảo vệ plan artifact và CI logs.
- Tránh output secret sang cluster state khác.
- Xoay vòng credential và xác định owner.

Nếu dùng External Secrets Operator hoặc CSI Secret Store, Terraform có thể quản lý cấu hình tích hợp và quyền truy cập, còn secret material được lấy từ secret manager theo runtime identity. Phân định rõ Terraform quản lý policy/configuration nào và dịch vụ nào sở hữu secret value.

## 20. Provider authentication và quyền truy cập

Provider có thể được cấu hình bằng token, client certificate, cloud identity hoặc exec plugin tùy nền tảng. Trong môi trường CI, nên dùng identity ngắn hạn và quyền tối thiểu.

Với EKS, runner có thể xác thực bằng IAM identity được cấp quyền truy cập Kubernetes cluster. Sau đó Kubernetes RBAC hoặc access entries quyết định các thao tác được phép. Cloud IAM permission để mô tả cluster không đồng nghĩa tự động có mọi quyền trong Kubernetes API.

Với GKE và AKS, cũng cần phân biệt quyền cloud resource với quyền Kubernetes API. Một runner có quyền đọc cluster metadata vẫn có thể thiếu quyền tạo namespace, deployment hoặc CRD.

Không cấp cluster-admin cho mọi pipeline chỉ để tránh lỗi authorization. Hãy xác định API groups, verbs và resources mà stage in-cluster thực sự cần.

## 21. Runner phải truy cập được Kubernetes API

Một cluster có thể ở trạng thái ACTIVE nhưng endpoint chỉ mở trong private network. Remote runner bên ngoài mạng đó sẽ không kết nối được.

Trước khi chạy in-cluster stage, xác minh:

- DNS phân giải đúng endpoint.
- Route và firewall cho phép kết nối.
- Security group/network policy không chặn runner.
- Proxy và certificate trust được cấu hình.
- Agent hoặc self-hosted runner nằm trong network phù hợp.
- Credential còn hiệu lực trong toàn bộ thời gian run.
- Kubernetes API server sẵn sàng và không quá tải.

Nếu dùng HCP Terraform hoặc Terraform Enterprise, agent-based execution có thể giúp chạy trong network riêng. Agent chỉ cung cấp môi trường thực thi; nó không tự tạo route, quyền IAM hoặc RBAC.

## 22. Quản lý add-on và quyền sở hữu

Một cluster thường có add-on như CoreDNS, kube-proxy, CNI, metrics server, ingress controller, cert manager hoặc external secrets operator.

Trước khi quản lý add-on, cần xác định:

- Add-on do cloud provider quản lý hay do nhóm platform cài?
- Có được tạo bằng EKS/GKE/AKS managed add-on resource không?
- Có được cài bằng Helm không?
- Có được GitOps controller sở hữu không?
- Ai chịu trách nhiệm nâng version và rollback?

Không để hai công cụ cùng sở hữu một add-on. Ví dụ, nếu cloud provider quản lý version của CoreDNS, không đồng thời để một Helm release khác thay đổi cùng đối tượng mà không có quy trình handoff rõ.

Một mô hình phổ biến là Terraform cluster stage quản lý managed add-ons cần cho nền tảng; in-cluster stage quản lý những chart hoặc object do platform team sở hữu; GitOps quản lý ứng dụng sau khi cluster bootstrap xong.

## 23. Version compatibility và provider lock file

Kubernetes API thay đổi theo version của cluster. Provider và chart cũng có version/schema riêng.

Hãy pin:

- Terraform CLI version.
- AWS/Azure/Google provider version.
- Kubernetes provider version.
- Helm provider version.
- Module source version.
- Chart version và image version.

Commit .terraform.lock.hcl để provider selection có thể tái lập. Lock file không pin Terraform module source hoặc Helm chart version thay cho cấu hình riêng; cần quản lý từng dependency theo cơ chế của nó.

Khi nâng Kubernetes minor version, kiểm tra API đã deprecated/removed, CRD schema, admission controller và chart compatibility trước khi apply.

## 24. Tránh ownership conflict với kubectl và GitOps

Nếu Terraform, kubectl thủ công và GitOps controller cùng sửa một object, trạng thái mong muốn có thể liên tục bị ghi đè.

Ví dụ:

- Terraform đặt replicas bằng 3.
- HPA tăng replicas lên 6.
- Terraform plan lại muốn đưa replicas về 3.

Hoặc:

- Terraform tạo Deployment.
- Argo CD cũng quản lý cùng Deployment từ Git.
- Mỗi hệ thống liên tục reconcile giá trị của hệ thống còn lại.

Hãy xác định một owner cho từng field/object. Nếu HPA sở hữu replicas, Terraform có thể cần cấu hình lifecycle ignore_changes phù hợp với thuộc tính đó, nhưng chỉ dùng khi ownership đã được thiết kế rõ và nhóm hiểu tác động drift.

ignore_changes không phải giải pháp chung để che mọi xung đột. Nó làm Terraform bỏ qua một số thay đổi thuộc tính khi lập kế hoạch; cần ghi rõ ai đang sở hữu giá trị và cách kiểm tra trạng thái thực tế.

## 25. Khi nào có thể dùng một state duy nhất?

Một root configuration duy nhất có thể quản lý cả cluster và in-cluster resources trong một số trường hợp:

- Cluster đã tồn tại trước khi Terraform quản lý workload.
- Provider configuration có thể được xác định ngay trong plan.
- Runner có quyền và network truy cập API.
- Provider có thể hoạt động ổn định qua lifecycle của các resource.
- Dependency graph thể hiện rõ thứ tự tạo và hủy.

Ngay cả khi dùng một state, vẫn cần đánh giá cluster replacement. Nếu cluster bị thay thế hoặc endpoint thay đổi, provider Kubernetes có thể cần kết nối lại và các resource bên trong có thể cần migration.

Với cluster được tạo mới trong cùng apply, hoặc hệ thống cần tách quyền/ownership và vòng đời rõ, hai root configuration/state thường dễ kiểm soát hơn.

## 26. Quy trình bootstrap một cluster mới

Một quy trình triển khai có thể thực hiện như sau:

1. Tạo network và identity prerequisites.
2. Tạo cluster control plane.
3. Tạo node group hoặc compute pool.
4. Cấu hình managed add-ons cần để cluster hoạt động.
5. Chờ cluster và node capacity sẵn sàng.
6. Xác minh API endpoint, certificate và runner network.
7. Cấp quyền Kubernetes cho in-cluster runner.
8. Khởi tạo in-cluster state và provider.
9. Tạo namespace, RBAC và policy nền tảng.
10. Cài CRD/operator theo từng stage nếu cần.
11. Tạo Helm release và workload.
12. Chạy smoke test, rollout verification và kiểm tra observability.

Không coi trạng thái cluster ACTIVE là điều kiện readiness duy nhất. Node group có thể chưa sẵn sàng, CNI có thể chưa hoạt động hoặc runner có thể chưa có RBAC.

## 27. Quy trình nâng cấp hoặc thay thế cluster

Cluster replacement có thể xảy ra khi thay đổi kiến trúc, version hoặc network. Với workload stateful, cần kế hoạch di chuyển dữ liệu và cutover.

Một cách triển khai blue/green:

1. Tạo cluster mới và add-ons.
2. Xác minh version, network, identity và policy.
3. Triển khai workload lên cluster mới.
4. Đồng bộ dữ liệu hoặc kết nối dịch vụ dùng chung.
5. Kiểm tra health, traffic và observability.
6. Chuyển traffic theo chiến lược đã duyệt.
7. Theo dõi ổn định và giữ cluster cũ trong thời gian rollback.
8. Dọn workload cũ.
9. Hủy cluster cũ sau khi xác nhận không còn consumer.

Không xóa cluster cũ ngay khi cluster mới vừa tạo xong. Cần xác minh workload, dữ liệu, DNS, ingress, secrets và kết nối phụ thuộc đã được chuyển.

## 28. Xử lý lỗi khi hai giai đoạn không đồng bộ

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Kubernetes provider không có host | Cluster chưa tồn tại hoặc endpoint chưa known | Chạy cluster stage trước, truyền cluster name/endpoint hợp lệ |
| Provider không kết nối được | Private endpoint, DNS, route hoặc firewall | Kiểm tra runner/agent network |
| Unauthorized | Cloud identity hoặc token không hợp lệ | Xác minh identity và credential |
| Forbidden | Thiếu Kubernetes RBAC/access entry | Cấp quyền tối thiểu cho đúng API resources |
| Namespace not found | Stage workload chạy trước namespace | Khai báo reference hoặc chia stage đúng thứ tự |
| CRD schema unavailable | CRD chưa được đăng ký khi plan | Tách CRD và custom resource thành các stage |
| Destroy in-cluster thất bại | Cluster đã bị hủy hoặc API không còn truy cập | Khôi phục cluster access nếu có thể, sau đó dọn state/resource có kiểm soát |
| Orphaned object | State bị xóa hoặc resource bị bỏ ngoài Terraform | Import/reconcile theo ownership và backup state |
| Terraform và GitOps liên tục ghi đè | Nhiều công cụ cùng sở hữu object/field | Chọn một owner và xác định field ownership |
| PVC/PV mất dữ liệu | Reclaim policy hoặc namespace cleanup không phù hợp | Kiểm tra retention, snapshot và storage ownership trước destroy |

Không xử lý lỗi bằng cách xóa state ngay lập tức. State removal không xóa resource thật và có thể làm Terraform mất khả năng quản lý object. Trước khi import, state rm hoặc force-unlock, cần xác định rõ trạng thái remote và ownership.

## 29. Kiểm soát state và quyền theo vòng đời

Tách cluster state và in-cluster state giúp phân quyền theo trách nhiệm:

- Cloud/platform team có quyền quản lý network và cluster foundation.
- Kubernetes platform team có quyền quản lý cluster-scoped resources.
- Application team có quyền quản lý namespace/workload được giao.
- CI identity chỉ có quyền đọc state và thực hiện run trong phạm vi cần thiết.

State in-cluster có thể chứa cấu hình Secret hoặc dữ liệu nhạy cảm. State cluster có thể chứa endpoint, certificate data, network metadata và identity information. Cả hai đều cần encryption, access control, locking, backup và audit.

Không cấp quyền đọc mọi state chỉ vì một pipeline cần cluster name. Dùng output contract hẹp hoặc data source khi có thể.

## 30. Checklist thiết kế ranh giới vòng đời

- [ ] Đã phân loại cluster foundation, managed add-ons và in-cluster resources.
- [ ] Đã xác định owner cho từng resource/object.
- [ ] Đã chọn một hay nhiều root configuration/state theo lifecycle và trust boundary.
- [ ] Provider Kubernetes/Helm chỉ được khởi tạo khi endpoint và credential đã sẵn sàng.
- [ ] Cluster stage công bố contract đủ dùng cho stage phụ thuộc.
- [ ] Không chia sẻ token/secret dài hạn qua output hoặc artifact.
- [ ] Runner có DNS, route, certificate trust và network access tới API.
- [ ] Cloud IAM và Kubernetes RBAC được phân biệt, cấp theo least privilege.
- [ ] Namespace, RBAC và workload có dependency rõ.
- [ ] CRD được cài và xác minh trước custom resources khi provider cần schema.
- [ ] Terraform và GitOps không cùng sở hữu một object/field ngoài quy trình handoff.
- [ ] PersistentVolume/PVC có reclaim policy, backup và owner rõ.
- [ ] Provider, module, chart và CLI versions được pin.
- [ ] CI/CD điều phối apply theo thứ tự cluster trước, in-cluster sau.
- [ ] Destroy được thực hiện theo thứ tự ngược khi API vẫn còn hoạt động.
- [ ] State được bảo vệ bằng encryption, locking, backup và audit.

## 31. Checklist trước khi destroy cluster

- [ ] Đã dừng hoặc chuyển traffic theo kế hoạch.
- [ ] In-cluster state đã được plan và destroy trong khi API còn truy cập được.
- [ ] Helm releases, workloads và custom resources đã được xử lý.
- [ ] CRD/operator được xóa theo đúng dependency.
- [ ] Namespace cleanup không làm mất PVC/PV hoặc dữ liệu cần giữ.
- [ ] Backup/snapshot và restore path đã được xác minh.
- [ ] Không còn controller/GitOps pipeline tạo lại object trong lúc destroy.
- [ ] Không còn workload hoặc consumer phụ thuộc cluster.
- [ ] Cluster state plan chỉ destroy đúng tài nguyên dự kiến.
- [ ] Node group, control plane, network và identity chỉ bị xóa khi không còn consumer.

## 32. Kết luận

Cluster Kubernetes và tài nguyên bên trong cụm có quan hệ phụ thuộc nhưng không nhất thiết nên dùng chung một vòng đời triển khai. Terraform có thể quản lý cloud infrastructure ở một root configuration/state và quản lý Kubernetes/Helm resources ở một root configuration/state khác. Cách chia này giúp provider được cấu hình sau khi cluster tồn tại, đồng thời tách quyền và ownership giữa platform với workload.

Khi triển khai, hãy tạo cluster trước, xác minh API readiness, network và RBAC rồi mới chạy in-cluster stage. Khi decommission, hãy dọn workload, custom resources, CRD, namespace và các đối tượng phụ thuộc trước khi hủy node group và control plane. Pipeline phải điều phối thứ tự giữa các state vì dependency graph của một state không thể sắp xếp resource thuộc state khác.

Tách state không tự động bảo vệ dữ liệu hoặc giải quyết mọi dependency. Cần quản lý riêng PersistentVolume, Secret, provider authentication, CRD discovery, GitOps ownership và state access. Khi mỗi lớp có owner, contract và quy trình provision/destroy rõ ràng, Terraform có thể quản lý vòng đời Kubernetes an toàn và dễ kiểm soát hơn.
