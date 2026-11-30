# Nhận diện khó khăn khi provider cần kết nối tới hạ tầng chưa được tạo

## Mục tiêu

Terraform có thể tạo một Kubernetes cluster bằng provider cloud, sau đó dùng Kubernetes hoặc Helm provider để cài namespace, workload, chart và policy. Khó khăn xuất hiện khi cluster chưa tồn tại nhưng Kubernetes provider đã cần endpoint API, CA certificate và thông tin xác thực để khởi tạo kết nối. Terraform phải lập plan trước khi apply, trong khi các thông tin kết nối chỉ được tạo ra sau khi cloud resource hoàn tất. Đây là xung đột về thời điểm và dependency, không đơn thuần là thiếu một dòng cấu hình.

Nếu cố tạo cluster và Kubernetes resource trong cùng một lần apply, provider có thể không được cấu hình đầy đủ khi Terraform cần đọc schema, refresh resource hoặc thực hiện plan. Thêm dependency vào workload không làm endpoint của provider trở nên sẵn sàng trước khi cluster được tạo. Cách triển khai đáng tin cậy thường chia quá trình thành hai giai đoạn: tạo control plane và lấy thông tin kết nối trước; sau đó cấu hình provider để quản lý tài nguyên bên trong cluster.

Bài học thuộc module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương **Kubernetes và dịch vụ**, bài này tập trung nhận diện khó khăn khi provider cần kết nối tới hạ tầng chưa được tạo, thiết kế ranh giới triển khai và tổ chức pipeline để cluster cùng workload được quản lý theo đúng thứ tự.

Sau khi hoàn thành, bạn có thể:

- Giải thích vì sao Kubernetes/Helm provider cần cluster API sẵn sàng trước khi thực hiện nhiều thao tác.
- Phân biệt dependency của resource với thời điểm cấu hình provider.
- Nhận diện lỗi khi endpoint, CA hoặc credential vẫn unknown hoặc chưa tồn tại trong plan.
- Giải thích vì sao thêm depends_on vào Kubernetes resource thường không giải quyết được vấn đề provider bootstrap.
- Thiết kế quy trình hai giai đoạn: provision cluster rồi deploy Kubernetes resources.
- Truyền endpoint, CA và cluster identity giữa hai giai đoạn qua output có kiểm soát.
- Cấu hình authentication bằng cloud identity hoặc exec credential plugin.
- Xử lý private endpoint, network reachability, RBAC và cluster readiness.
- Nhận diện thêm vấn đề schema discovery khi CRD chưa được cài.
- Thiết kế thứ tự destroy, state boundary và CI/CD orchestration an toàn.

## Vấn đề bắt đầu từ thời điểm provider cần kết nối

Một Terraform provider là plugin giao tiếp với một API hoặc hệ thống đích. AWS/Azure/Google provider có thể tạo hạ tầng cloud; Kubernetes provider giao tiếp với Kubernetes API server; Helm provider dùng Kubernetes connection để cài và quản lý Helm release.

Để cấu hình Kubernetes provider, thường cần một số thông tin:

- Địa chỉ API server, thường là HTTPS endpoint.
- CA certificate để xác minh chứng thư của API server.
- Credential hoặc cơ chế lấy credential.
- Context/cluster identity phù hợp.
- Network path từ máy chạy Terraform tới API endpoint.

Ví dụ cấu hình provider:

~~~hcl
provider "kubernetes" {
  host                   = var.cluster_endpoint
  cluster_ca_certificate = base64decode(var.cluster_ca_certificate)

  exec {
    api_version = "client.authentication.k8s.io/v1beta1"
    command     = "aws"
    args        = ["eks", "get-token", "--cluster-name", var.cluster_name]
  }
}
~~~

Provider cần endpoint và CA trước khi có thể thiết lập client. Exec plugin giúp lấy token tại thời điểm cần, nhưng không tạo ra endpoint hoặc CA của cluster. Nếu cluster chưa được tạo, các giá trị này chưa tồn tại hoặc chưa thể đọc được. Giá trị api_version của exec phải khớp với phiên bản ExecCredential mà plugin thực tế trả về; ví dụ trên dùng v1beta1 để minh họa AWS CLI EKS token flow.

### Hai vòng đời khác nhau

Trong một hệ thống Kubernetes do Terraform quản lý, có ít nhất hai vòng đời:

1. **Cluster infrastructure:** VPC, subnet, security group, control plane, node group, identity và endpoint.
2. **Cluster configuration:** namespace, service account, RBAC, deployment, service, ingress, Helm release, CRD và custom resource.

Vòng đời thứ hai phụ thuộc vào vòng đời thứ nhất. Cluster phải tồn tại, endpoint phải truy cập được, authentication phải hoạt động và API server phải sẵn sàng trước khi Terraform có thể quản lý tài nguyên Kubernetes.

~~~mermaid
flowchart TD
    A[Cloud network and identity] --> B[Kubernetes control plane]
    B --> C[Cluster endpoint and CA]
    C --> D[Provider authentication]
    D --> E[Kubernetes API reachable]
    E --> F[Namespaces, RBAC and CRDs]
    F --> G[Helm releases and workloads]
~~~

Nếu tất cả được đặt trong một root module và một apply, Terraform cần giải quyết provider configuration trong lúc cluster infrastructure vẫn đang được tạo. Khi endpoint/CA phụ thuộc vào resource chưa được apply, provider có thể không được khởi tạo đúng thời điểm.

## Provider configuration khác resource dependency

Terraform xây dựng dependency graph cho resource và data source. Một tham chiếu như subnet ID trong thuộc tính của EC2 instance tạo dependency để subnet được tạo trước instance. Tuy nhiên, provider configuration là thông tin để Terraform biết cách giao tiếp với API mà các resource thuộc provider đó sử dụng.

Ví dụ:

~~~hcl
resource "aws_eks_cluster" "main" {
  name     = var.cluster_name
  role_arn = aws_iam_role.cluster.arn

  vpc_config {
    subnet_ids = var.private_subnet_ids
  }
}

provider "kubernetes" {
  host                   = aws_eks_cluster.main.endpoint
  cluster_ca_certificate = base64decode(
    aws_eks_cluster.main.certificate_authority[0].data
  )
  token = data.aws_eks_cluster_auth.main.token
}

data "aws_eks_cluster_auth" "main" {
  name = aws_eks_cluster.main.name
}

resource "kubernetes_namespace" "platform" {
  metadata {
    name = "platform"
  }
}
~~~

Đoạn cấu hình thể hiện ý định hợp lý: tạo EKS cluster rồi dùng endpoint và CA để kết nối. Nhưng endpoint và CA là computed attributes chỉ có sau khi cluster được tạo. Terraform cần cấu hình provider để xử lý Kubernetes resources trong quá trình plan/refresh; provider không thể dùng một endpoint chưa tồn tại để kết nối tới API server.

### Vì sao depends_on không giải quyết được?

Bạn có thể nghĩ rằng khai báo:

~~~hcl
resource "kubernetes_namespace" "platform" {
  depends_on = [aws_eks_cluster.main]

  metadata {
    name = "platform"
  }
}
~~~

sẽ buộc Terraform tạo cluster trước namespace. Dependency này chỉ điều khiển thứ tự thao tác giữa các node trong graph. Nó không làm cho provider configuration trở thành một resource có thể chờ apply xong rồi mới được khởi tạo theo cách tổng quát. Provider vẫn cần được cấu hình để Terraform có thể đọc schema, refresh hoặc lập kế hoạch cho resource thuộc provider đó.

Tương tự, module-level depends_on có thể thêm dependency cho các resource trong module nhưng không phải cơ chế bootstrap provider đáng tin cậy. Nếu provider cần dữ liệu chỉ được sinh ra sau khi apply một resource ở cùng lần chạy, hãy tách ranh giới triển khai.

### Các dấu hiệu thường gặp

- Kubernetes provider báo không có cấu hình cluster hoặc không thể xác định host.
- Plan cố refresh Kubernetes resource nhưng API endpoint chưa tồn tại.
- Provider báo lỗi parse CA certificate hoặc endpoint rỗng.
- Provider khởi tạo được nhưng API server chưa sẵn sàng nhận request.
- Terraform plan hoạt động sau lần apply đầu tiên nhưng thất bại khi tạo cluster mới từ trạng thái trống.
- Lần destroy thất bại vì cluster đã bị xóa trước khi Kubernetes provider xóa resource bên trong.

Lỗi cụ thể phụ thuộc provider version, resource type và cách Terraform xử lý graph ở thời điểm đó. Không nên coi việc một cấu hình tình cờ chạy được trên một phiên bản là bằng chứng rằng một apply duy nhất luôn an toàn.

## Thiết kế hai giai đoạn

Mẫu triển khai phổ biến là chia cluster và Kubernetes resources thành hai root module, hai workspace hoặc hai pipeline stage độc lập.

| Giai đoạn | Phạm vi | Provider chính | Kết quả |
|---|---|---|---|
| Stage 1: cluster | Network, IAM, control plane, node group | Cloud provider | Cluster endpoint, CA, cluster name/ID và identity |
| Stage 2: workloads | Namespace, RBAC, Helm, deployment, service | Kubernetes và Helm provider | Tài nguyên bên trong cluster |

Stage 1 hoàn tất và lưu state trước khi Stage 2 được plan. Stage 2 lấy các giá trị kết nối từ output đã được công bố hoặc service catalog, rồi khởi tạo provider.

~~~text
cluster/
  providers.tf
  network.tf
  iam.tf
  eks.tf
  outputs.tf

workloads/
  providers.tf
  namespaces.tf
  rbac.tf
  helm.tf
  applications.tf
~~~

Tách root module giúp mỗi lần plan chỉ cần những provider tương ứng với hạ tầng đã sẵn sàng. Nó cũng làm rõ ownership: cluster state quản lý control plane và node infrastructure; workloads state quản lý đối tượng bên trong Kubernetes API.

### Stage 1: tạo cluster và công bố output

Ví dụ rút gọn với AWS EKS:

~~~hcl
resource "aws_eks_cluster" "main" {
  name     = var.cluster_name
  role_arn = aws_iam_role.cluster.arn
  version  = var.kubernetes_version

  vpc_config {
    subnet_ids              = var.private_subnet_ids
    endpoint_private_access = true
    endpoint_public_access  = false
  }
}

output "cluster_name" {
  description = "Tên EKS cluster cho workload deployment stage."
  value       = aws_eks_cluster.main.name
}

output "cluster_endpoint" {
  description = "Endpoint API server của cluster."
  value       = aws_eks_cluster.main.endpoint
}

output "cluster_ca_data" {
  description = "CA data do EKS công bố."
  value       = aws_eks_cluster.main.certificate_authority[0].data
  sensitive   = true
}
~~~

Output tạo contract giữa hai stage. CA data không phải private key, nhưng nên được bảo vệ cùng các metadata nội bộ. Nếu output được đánh dấu sensitive, Terraform sẽ redacts khi hiển thị thông thường; raw state và các kênh xuất dữ liệu vẫn cần kiểm soát.

Sau khi Stage 1 apply thành công, xác minh:

- Cluster status là ACTIVE hoặc trạng thái sẵn sàng tương đương.
- Endpoint và CA đã được công bố.
- Node group hoặc compute capacity cần thiết đã sẵn sàng.
- API endpoint truy cập được từ runner sẽ chạy Stage 2.
- Identity của runner có quyền xác thực và quyền Kubernetes phù hợp.

Không khởi chạy Stage 2 chỉ vì resource tạo cluster đã xuất hiện trong state. Control plane và node group có thể cần thêm thời gian để hoàn tất.

### Stage 2: cấu hình Kubernetes provider từ input

Workloads root module nhận thông tin cluster như input:

~~~hcl
variable "cluster_endpoint" {
  description = "Kubernetes API endpoint do cluster stage công bố."
  type        = string
}

variable "cluster_ca_data" {
  description = "CA certificate data của cluster."
  type        = string
  sensitive   = true
}

variable "cluster_name" {
  description = "Tên cluster dùng cho credential plugin."
  type        = string
}

provider "kubernetes" {
  host                   = var.cluster_endpoint
  cluster_ca_certificate = base64decode(var.cluster_ca_data)

  exec {
    api_version = "client.authentication.k8s.io/v1beta1"
    command     = "aws"
    args        = ["eks", "get-token", "--cluster-name", var.cluster_name]
  }
}

resource "kubernetes_namespace" "platform" {
  metadata {
    name = "platform"
  }
}
~~~

Các biến phải có giá trị trước khi Stage 2 chạy plan. Credential được lấy bằng AWS CLI exec plugin trên runner; runner cần có AWS identity hợp lệ, CLI tương thích và network tới endpoint. Không đưa token tĩnh vào tfvars hoặc source code.

## Truyền output giữa hai stage

Có nhiều cách truyền endpoint, CA và cluster identity. Chọn cơ chế phù hợp với backend, quyền truy cập và yêu cầu audit.

### Remote state

Workloads stage có thể dùng data source remote state để đọc output từ cluster state:

~~~hcl
data "terraform_remote_state" "cluster" {
  backend = "remote"

  config = {
    organization = var.tfc_organization

    workspaces = {
      name = var.cluster_workspace
    }
  }
}

provider "kubernetes" {
  host = data.terraform_remote_state.cluster.outputs.cluster_endpoint
  cluster_ca_certificate = base64decode(
    data.terraform_remote_state.cluster.outputs.cluster_ca_data
  )

  exec {
    api_version = "client.authentication.k8s.io/v1beta1"
    command     = "aws"
    args = [
      "eks", "get-token",
      "--cluster-name",
      data.terraform_remote_state.cluster.outputs.cluster_name
    ]
  }
}
~~~

Ví dụ dùng remote backend minh họa cách tiêu thụ output; cấu hình xác thực backend và quyền workspace phải theo môi trường HCP Terraform thực tế. Remote state data source là quyền đọc state của workspace nguồn trong nhiều backend design, nên có thể cấp quyền rộng hơn một output riêng lẻ. Không chia sẻ state production rộng chỉ để consumer lấy endpoint.

Nếu nền tảng hỗ trợ output sharing có phạm vi hẹp, service catalog hoặc API phát hành metadata, cân nhắc dùng giao diện đó. Chỉ công bố các trường consumer cần; không xuất raw state hoặc các giá trị nhạy cảm khác.

### Pipeline variables hoặc artifact metadata

CI/CD có thể đọc output từ Stage 1 rồi truyền sang Stage 2 dưới dạng pipeline variable hoặc file metadata được bảo vệ. Cách này cần:

- Gắn dữ liệu với đúng cluster, environment và commit/run ID.
- Bảo vệ CA/config và không lưu credential runtime vào artifact.
- Hạn chế ai có quyền đọc và sửa variable/artifact.
- Kiểm tra endpoint và cluster identity trước khi sử dụng.
- Không dùng artifact do PR không tin cậy tạo ra để cấu hình provider trong job đặc quyền.

Nếu metadata được lưu lâu dài, quản lý version và lifecycle khi cluster endpoint/CA thay đổi. Không dùng một file kubeconfig cũ vô thời hạn.

### Service catalog hoặc module contract

Trong tổ chức có nhiều workload team, platform team có thể công bố cluster metadata qua service catalog. Consumer nhận cluster ID, API endpoint, CA reference, environment và hướng dẫn authentication. Contract cần có owner, version, quyền đọc và quy trình thay đổi.

Đây là cách tách consumer khỏi chi tiết backend state. Module ứng dụng chỉ cần interface đã chuẩn hóa, không cần quyền đọc toàn bộ state của cluster foundation.

## Authentication: tránh lưu credential tĩnh

Kubernetes provider cần credential để gọi API. Credential nên được lấy tại runtime từ cloud identity, exec plugin hoặc cơ chế federation, thay vì hard-code token hoặc certificate private key.

### EKS với AWS exec authentication

Ví dụ Stage 2 ở trên dùng AWS CLI để lấy token cho EKS. Điều kiện:

- Runner đã được xác thực bằng IAM role hoặc OIDC federation.
- Role được phép gọi thao tác lấy token cho cluster.
- IAM principal được ánh xạ vào quyền Kubernetes qua cơ chế access entry/RBAC đang sử dụng.
- AWS CLI và plugin protocol tương thích với provider version.
- Runner truy cập được EKS endpoint.

Quyền IAM cho phép lấy token không tự động đồng nghĩa với quyền quản trị Kubernetes. Cần cấu hình authorization trong cluster riêng biệt.

### GKE với Google identity

Với GKE, provider có thể dùng endpoint và CA do cluster stage công bố, còn credential được cấp qua Google Application Default Credentials hoặc exec plugin phù hợp. Runner có thể dùng Workload Identity Federation để nhận identity ngắn hạn.

Không tạo và tải service account key JSON xuống runner nếu workload identity federation đáp ứng được. Tách quyền đọc cluster metadata khỏi quyền thay đổi workload nếu có thể.

### AKS với Azure identity

Với AKS, có thể dùng Azure CLI authentication hoặc exec plugin như kubelogin tùy cách tổ chức quản lý identity. Runner phải đăng nhập đúng tenant/subscription và có quyền đọc cluster credentials/metadata theo chính sách. Azure RBAC for Kubernetes hoặc Kubernetes RBAC quyết định quyền bên trong cluster.

Không lưu admin kubeconfig hoặc client private key vào repository. Nếu pipeline cần kubeconfig, lấy theo identity ngắn hạn và bảo vệ file tạm.

### Phân biệt authentication và authorization

| Khâu | Câu hỏi | Ví dụ |
|---|---|---|
| Authentication | Bạn là ai? | OIDC role, AWS IAM principal, Azure identity, GCP service account |
| Authorization | Bạn được làm gì? | Kubernetes RBAC Role/ClusterRole và binding |
| Network access | Bạn có thể tới API server không? | Private routing, firewall, DNS, VPN, runner subnet |
| TLS trust | Bạn có tin API server không? | CA certificate đúng với cluster endpoint |

Một token hợp lệ vẫn có thể bị Forbidden nếu principal không có RBAC permission. Một identity có quyền admin vẫn không thể kết nối nếu runner không có route tới private endpoint.

## Network readiness và private cluster endpoint

Một cluster có thể được tạo thành công nhưng endpoint chỉ private. Khi đó runner chạy Terraform phải ở network có thể truy cập endpoint, ví dụ:

- Self-hosted runner trong VPC/VNet hoặc subnet được phép.
- Hosted runner kết nối qua VPN/private connectivity được tổ chức hỗ trợ.
- Runner trong network hub có route, DNS và firewall phù hợp.
- Bastion/proxy được thiết kế để hỗ trợ API access nếu nền tảng cho phép.

Không bật public endpoint chỉ để pipeline dễ kết nối nếu policy yêu cầu private control plane. Hãy thiết kế runner placement và network path theo security boundary.

### Checklist network

- DNS resolve endpoint tới địa chỉ đúng.
- Route table có đường tới private endpoint.
- Security group/firewall/network policy cho phép HTTPS tới API server.
- NACL hoặc firewall trung gian không chặn response traffic.
- Proxy/TLS inspection không làm sai certificate validation.
- Runner không bị giới hạn egress khiến auth plugin không thể gọi identity endpoint.
- Private DNS zone và resolver hoạt động từ subnet của runner.

Nếu endpoint public có IP allowlist, cập nhật runner egress range theo nguồn được kiểm soát. Không mở API server tới toàn Internet để giải quyết lỗi tạm thời.

## Cluster readiness không đồng nghĩa resource đã sẵn sàng

Cloud API có thể trả trạng thái cluster ACTIVE trước khi mọi thành phần phụ trợ đã hoạt động. Kubernetes API server có thể nhận request trong khi node group, CNI, CoreDNS, storage driver hoặc ingress controller vẫn đang khởi tạo.

Trước khi deploy workload, kiểm tra readiness theo lớp:

1. Control plane đã sẵn sàng và API endpoint phản hồi.
2. Authentication và authorization hoạt động.
3. Node group có node Ready.
4. CNI và DNS core đã chạy.
5. StorageClass/CSI driver có sẵn nếu workload cần persistent volume.
6. Ingress controller hoặc load balancer controller có sẵn nếu manifest phụ thuộc.
7. CRD đã được cài trước khi custom resource được plan/apply.

Có thể dùng health check/API readiness trong pipeline để xác nhận. Terraform provider retry có giới hạn không thay thế readiness gate cho các dependency cấp ứng dụng.

## Vấn đề CRD và schema discovery

Một khó khăn liên quan khác xuất hiện khi Terraform quản lý Custom Resource Definition (CRD) và custom resource trong cùng một lần plan. Kubernetes provider hoặc resource kiểu manifest có thể cần đọc schema của API server để validate custom resource. Nếu CRD chưa được cài, API server chưa biết loại custom resource đó.

Ví dụ:

~~~text
Stage A: tạo cluster
Stage B: cài operator và CRD
Stage C: tạo custom resources dùng CRD
~~~

Đối với Helm chart cài operator/CRD, cần xác định chart có cài CRD trong lần đầu hay không, CRD được cập nhật như thế nào và provider có thể discovery schema ở thời điểm plan hay không. Tách chart/CRD và custom resource thành các stage riêng thường dễ vận hành hơn.

Không giả định depends_on giữa Helm release và custom resource luôn đủ để giải quyết schema discovery. Resource graph có thể sắp xếp apply nhưng provider cần schema ngay trong plan.

## Tổ chức module và state boundary

Một cách bố trí dễ hiểu:

~~~text
terraform/
  cluster-foundation/
    network/
    identity/
    control-plane/
  cluster-addons/
    crds/
    operators/
    ingress/
  workloads/
    namespaces/
    applications/
~~~

Không nhất thiết mỗi thư mục phải là một state riêng. Chọn boundary dựa trên:

- Ai sở hữu và phê duyệt thay đổi?
- Resource có thể được tạo/hủy độc lập không?
- Provider có phụ thuộc vào output của stage trước không?
- Có cần triển khai thường xuyên hơn cluster không?
- Có yêu cầu bảo vệ state hoặc quyền khác nhau không?
- Có thể chạy plan/apply độc lập mà không phá contract không?

Tách state làm rõ quyền và lifecycle, nhưng cũng tạo thêm output contract, pipeline orchestration và dependency management. Đừng chia state chỉ vì muốn giảm số dòng HCL; hãy chia khi ranh giới ownership, quyền hoặc thời điểm thực thi thực sự khác nhau.

### Tránh để nhiều state cùng quản lý một resource

Cluster foundation state nên sở hữu control plane, node group và cloud network resource. Workload state nên sở hữu namespace, deployment, service và Helm release được giao cho team ứng dụng. Không import hoặc khai báo lại cùng một Kubernetes object trong hai state.

Nếu hai state cùng quản lý một resource, mỗi bên có thể ghi đè thay đổi của bên kia hoặc tạo plan xóa/cập nhật bất ngờ. Dùng output/reference để consumer đọc thông tin, không nhận ownership trùng.

## Destroy order và provider lifecycle

Thứ tự destroy thường ngược với thứ tự create:

1. Xóa workload và Helm release.
2. Xóa custom resource/operator/CRD theo dependency.
3. Xác minh cluster không còn resource cần giữ.
4. Xóa node group và control plane.
5. Xóa network/identity chỉ khi không còn consumer.

Nếu cluster và Kubernetes resources ở hai state, destroy workloads state trước, rồi mới destroy cluster state. Nếu cluster bị xóa trước, Kubernetes provider không còn API endpoint để refresh hoặc xóa resource bên trong. State workloads có thể còn các object không thể truy cập.

### Provider configuration phải còn tồn tại khi destroy

Terraform cần provider để refresh và destroy các resource thuộc provider đó. Không xóa cấu hình provider hoặc credential/network access quá sớm khi state vẫn còn Kubernetes resources. Giữ cluster và auth path sẵn sàng cho đến khi workloads state đã được làm sạch.

Khi cluster đã bị xóa ngoài Terraform, có thể cần quy trình recovery có kiểm soát để xử lý state còn sót. Không xóa state resource một cách tùy tiện; xác minh remote object thực sự không còn và lưu audit trước khi dùng state removal/reconciliation procedure.

## CI/CD orchestration cho hai giai đoạn

Pipeline có thể triển khai theo các job tuần tự:

~~~text
Commit được review
      |
      v
Cluster plan
      |
      v
Cluster approval/apply
      |
      v
Wait for cluster readiness
      |
      v
Publish endpoint/CA/cluster identity
      |
      v
Workloads plan
      |
      v
Workloads approval/apply
      |
      v
Post-deploy health checks
~~~

Mỗi stage cần dùng identity và quyền đúng phạm vi. Cluster apply identity có quyền quản lý cloud infrastructure; workloads identity có quyền truy cập Kubernetes API và RBAC theo namespace hoặc phạm vi được giao.

### Kiểm soát pipeline

- Chỉ trigger Stage 2 khi Stage 1 thành công và readiness check pass.
- Gắn metadata với commit SHA, cluster ID, environment và run ID.
- Không truyền kubeconfig admin hoặc token dài hạn qua artifact.
- Dùng OIDC/federation hoặc exec credential plugin khi có thể.
- Giới hạn concurrency theo cluster/workspace để tránh nhiều pipeline ghi cùng state.
- Bảo vệ plan, state và artifact; không đưa raw state vào log.
- Có approval riêng cho production cluster và workload deployment.
- Khi Stage 1 thay đổi endpoint/CA/identity, invalidate metadata cũ và chạy lại Stage 2 plan.
- Khi Stage 2 lỗi, không tự động hủy cluster foundation nếu cluster vẫn cần cho workload khác.

### Thay đổi cluster version hoặc endpoint

Nâng cấp Kubernetes version, đổi endpoint access hoặc thay identity có thể ảnh hưởng provider connection. Trước khi apply:

1. Kiểm tra tương thích Terraform provider, Kubernetes provider và Helm provider.
2. Xác định endpoint/CA có thay đổi không.
3. Bảo đảm runner có network path tới endpoint mới.
4. Kiểm tra credential plugin và RBAC.
5. Chạy cluster stage và đợi readiness.
6. Cập nhật metadata contract.
7. Chạy workloads stage plan để phát hiện thay đổi.
8. Apply theo change window và theo dõi health.

Không dùng provider config hoặc kubeconfig cache từ cluster cũ khi endpoint/CA đã thay đổi.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Provider báo host rỗng hoặc chưa cấu hình | Cluster endpoint chưa tồn tại khi provider được khởi tạo | Tách cluster provision và workload deployment thành hai stage |
| Plan lỗi trước khi apply cluster | Provider cần kết nối trong lúc lập plan/refresh | Dùng root module/state riêng cho Kubernetes resources |
| depends_on không sửa được lỗi provider | Dependency chỉ điều khiển resource graph, không tạo endpoint trước provider initialization | Chuyển provider sang stage chạy sau khi cluster sẵn sàng |
| TLS/x509 unknown authority | CA không đúng, decode sai hoặc endpoint không khớp cluster | Lấy CA từ đúng cluster output, decode đúng một lần và xác minh TLS |
| Connection timeout | Runner không có route tới private endpoint hoặc firewall chặn | Đặt runner trong network phù hợp, kiểm tra DNS/route/firewall |
| Unauthorized | Credential hết hạn, sai account hoặc exec plugin không hoạt động | Kiểm tra identity chain, CLI/plugin version và token acquisition |
| Forbidden | Authentication thành công nhưng RBAC thiếu quyền | Cấp Role/ClusterRole tối thiểu và binding đúng principal |
| Cluster ACTIVE nhưng resource tạo thất bại | Node, CNI, DNS hoặc API extension chưa sẵn sàng | Thêm readiness gate và chờ thành phần phụ trợ |
| Custom resource không nhận diện được | CRD chưa được cài khi provider discovery schema | Tách CRD/operator và custom resource thành các stage |
| Destroy lỗi vì API server không truy cập được | Cluster đã bị xóa trước workloads hoặc provider auth/network đã bị gỡ | Giữ cluster/auth đến khi workloads state được destroy |
| Kubeconfig cũ vẫn được dùng | Runner cache hoặc context không được cập nhật | Tạo credential/config runtime mới và xác minh cluster identity |
| Hai pipeline thay đổi cùng namespace/resource | Không có concurrency hoặc ownership boundary | Tuần tự hóa theo cluster và phân chia namespace/resource owner |
| Remote state access bị từ chối | Consumer không có quyền đọc state nguồn | Cấp output sharing/service catalog có phạm vi hẹp hoặc role read-only phù hợp |
| Provider version không tương thích | CLI/provider/cluster API version lệch nhau | Khóa provider version, kiểm tra compatibility matrix và nâng cấp có kế hoạch |

## Checklist thiết kế provider bootstrap

- [ ] Phân tách cluster infrastructure và Kubernetes resources theo lifecycle/ownership.
- [ ] Provider config chỉ dùng endpoint/CA đã tồn tại trước khi plan.
- [ ] Không trông chờ resource-level depends_on để bootstrap provider.
- [ ] Cluster stage công bố output tối thiểu và có owner rõ ràng.
- [ ] Workloads stage nhận endpoint, CA và cluster identity từ nguồn tin cậy.
- [ ] Không lưu token hoặc admin kubeconfig dài hạn trong repository/tfvars.
- [ ] Runner có network path và DNS tới API endpoint.
- [ ] Authentication và Kubernetes RBAC được kiểm tra riêng.
- [ ] Cluster readiness được xác minh trước workload plan/apply.
- [ ] CRD được cài trước khi plan custom resource cần schema đó.
- [ ] Remote state/output access được giới hạn theo nguyên tắc least privilege.
- [ ] State ownership không bị trùng giữa cluster và workloads.
- [ ] CI concurrency được đặt theo cluster/workspace.
- [ ] Destroy workloads trước cluster và giữ provider access đến cuối.
- [ ] Có runbook khi cluster bị xóa ngoài Terraform hoặc state bị stale.

## Bài tự kiểm tra

1. Kubernetes provider cần những thông tin nào để kết nối API server?
2. Vì sao endpoint và CA của cluster mới tạo có thể chưa dùng được trong cùng lần plan?
3. Dependency của resource khác với thời điểm provider configuration như thế nào?
4. Vì sao thêm depends_on vào namespace không đảm bảo provider có thể khởi tạo?
5. Mô hình hai giai đoạn tách cluster và workloads giải quyết vấn đề gì?
6. Khi truyền output qua remote state, cần cân nhắc rủi ro quyền đọc nào?
7. Authentication thành công nhưng nhận Forbidden có nghĩa là gì?
8. Vì sao private cluster endpoint cần runner ở network phù hợp?
9. Tại sao nên tách CRD và custom resource nếu provider cần schema discovery?
10. Khi destroy, vì sao phải xóa workloads trước cluster?

Bạn hoàn thành bài khi có thể thiết kế pipeline tạo một Kubernetes cluster mới từ trạng thái trống, công bố endpoint/CA an toàn, khởi tạo Kubernetes provider ở giai đoạn sau, triển khai workload và destroy theo thứ tự ngược mà không để state hoặc resource bị bỏ sót.

Khi provider cần kết nối tới hạ tầng chưa được tạo, vấn đề cốt lõi là provider cần endpoint, CA, authentication và network path trước khi có thể quản lý resource. Hãy tạo cluster trước, xác minh readiness, rồi mới chạy root module dùng Kubernetes/Helm provider. Tách state theo ownership, truyền output tối thiểu, dùng credential runtime, quản lý CRD riêng khi cần schema discovery và luôn destroy workload trước cluster.

## Tài liệu tham khảo

- [Terraform: Provider configuration](https://developer.hashicorp.com/terraform/language/providers/configuration)
- [Terraform: Data sources](https://developer.hashicorp.com/terraform/language/data-sources)
- [Kubernetes provider for Terraform](https://registry.terraform.io/providers/hashicorp/kubernetes/latest/docs)
- [Helm provider for Terraform](https://registry.terraform.io/providers/hashicorp/helm/latest/docs)
- [Amazon EKS: Cluster authentication](https://docs.aws.amazon.com/eks/latest/userguide/cluster-auth.html)
- [Kubernetes: API access and authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/)
