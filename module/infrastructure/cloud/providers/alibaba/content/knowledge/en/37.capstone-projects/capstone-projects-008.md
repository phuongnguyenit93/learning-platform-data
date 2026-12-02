# Tự động hóa hạ tầng và phát hành ứng dụng qua Terraform và GitOps

> **Chương:** Dự án thực hành tổng hợp  
> **Module:** `CLOUD_PROVIDERS_ALIBABA` — xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, RAM, VPC, ECS, OSS, database đến container, serverless, tích hợp sự kiện; chú trọng hạ tầng an toàn, mở rộng, giám sát và kiểm soát chi phí.  
> **Đề tài:** Xây dựng một pipeline có thể kiểm toán: **Terraform tạo/quản lý hạ tầng Alibaba Cloud**, **CI xây dựng và kiểm thử ứng dụng Java**, **ACR lưu image bất biến**, còn **GitOps/Argo CD đồng bộ trạng thái Kubernetes mong muốn lên ACK**. Bài có thể thực hiện theo nhánh sandbox trả phí hoặc mô phỏng khi không có tài khoản. Mọi ID, endpoint, Git URL và ngưỡng là ví dụ; không tự chạy lệnh tạo/xóa tài nguyên production.

Một nhóm phát triển có thể deploy `orders-api` trên Kubernetes bằng cách sao chép một lệnh `kubectl set image` vào terminal. Cách đó nhanh lúc thử nghiệm, nhưng khi có ba môi trường và nhiều kỹ sư, các câu hỏi quan trọng trở nên khó trả lời: Ai đã tạo VPC/ACK? Vì sao container đang chạy không khớp Git? Image nào phục vụ khách hàng vào 10:15? Làm sao quay lại bản trước mà không mất thay đổi database? Ai có quyền sửa Security Group hoặc xóa tài nguyên? Phí NAT/ALB/EIP đến từ đâu?

Capstone này giải quyết bằng **phân tách quyền sở hữu hai vòng đời**:

- **Infrastructure lifecycle:** Terraform lập kế hoạch, tạo, thay đổi và kiểm tra drift cho VPC/vSwitch, Security Group, ACK/node pool, ACR và các dịch vụ phụ trợ.
- **Application delivery lifecycle:** CI kiểm thử/build image và đề xuất thay đổi **GitOps repository**; Argo CD/ACK One GitOps đọc Git, so sánh **desired state ↔ live state**, rồi đồng bộ Deployment/Service/ConfigMap/Ingress theo chính sách.

**Điểm hoàn thành không chỉ là HTTP 200.** Một bài làm đạt phải có source repo, cấu hình có thể xem xét, Terraform plan được phê duyệt, image có digest, GitOps Application ở trạng thái Synced + Healthy, bằng chứng rollback/drift detection, phân quyền tối thiểu, monitoring và chi phí/cleanup.

## 1. Mục tiêu, sản phẩm bàn giao và điều kiện đầu vào

### 1.1. Sau dự án, người học làm được gì?

1. Thiết kế **landing zone tối thiểu** cho ứng dụng Java trên Alibaba Cloud, phân biệt các tài nguyên bắt buộc và tùy chọn.
2. Tổ chức Terraform modules, environments, remote state/locking, provider version, RAM temporary credentials, plan/apply approval.
3. Tạo VPC, vSwitch, Security Group và ACK managed cluster/node pool qua Terraform; kiểm chứng network CIDRs, quota và billing.
4. Tạo image ứng dụng Spring Boot với Dockerfile, kiểm thử, scan và đẩy vào Alibaba Cloud Container Registry (ACR).
5. Tạo manifest Kubernetes theo GitOps bằng **Kustomize hoặc Helm**, cố định image theo immutable tag/digest; cấu hình probes, resources, rollout strategy và namespace.
6. Kết nối repository tới **Argo CD tự quản** hoặc **ACK One GitOps**, cấu hình Application và sync policy theo môi trường.
7. Thực hiện promotion từ dev → staging → production qua PR/approval, đo SLO, rollback Git commit và xử lý trạng thái out-of-sync.
8. Bảo vệ secrets/IAM/cluster RBAC, có khả năng audit, backup/state recovery và kiểm soát destructive changes.
9. Điều tra lỗi build, image pull, routing, readiness, Argo CD sync, Terraform drift/lock và dữ liệu ứng dụng.
10. Viết báo cáo nghiệm thu, đánh giá chi phí chạy thử, cleanup không phá tài nguyên chung.

### 1.2. Bài toán minh họa

Triển khai `orders-demo` viết bằng Spring Boot (Java 21 được chọn cho lab), có endpoints:

| Endpoint | Chức năng | Tiêu chí |
| --- | --- | --- |
| `GET /actuator/health/liveness` | Chứng minh JVM/process còn chạy | Không bắt buộc truy cập RDS để tránh restart vô ích |
| `GET /actuator/health/readiness` | Chứng minh sẵn sàng nhận traffic | Đánh giá phụ thuộc thật có mức quan trọng phù hợp |
| `GET /api/v1/orders/demo` | Trả dữ liệu giả, không chứa thông tin khách hàng | Trả JSON có `release`/`build_id` để đối chiếu |
| `GET /actuator/prometheus` (nếu bật) | Xuất metrics JVM/app | Chỉ expose nội bộ, RBAC/network hợp lệ |

Phiên bản cơ sở là `v1`, sau đó phát hành `v2` với thay đổi nhỏ trong JSON response. Người học cố tình tạo một phiên bản `v3-bad` lỗi readiness hoặc trả 5xx ở lab để chứng minh rollback có hiệu lực, **không đưa lỗi cố ý vào production**.

**Dữ liệu nền:** Bản lab bắt buộc dùng ứng dụng **stateless**. RDS và OSS là bài mở rộng để mô phỏng kết nối dữ liệu thật; nếu thêm RDS, phải thiết kế migration/backup/PITR trước khi chạy rollback. Không dùng tài khoản, hóa đơn, AccessKey hay thông tin người dùng thật.

### 1.3. Danh mục đầu ra

| Deliverable | Nội dung cụ thể | Được xác minh bằng |
| --- | --- | --- |
| Architecture Decision Record | Lý do dùng ACK, ACR, Terraform, GitOps; giới hạn rủi ro/chi phí | ADR trong Git đã review |
| Infrastructure repo | Terraform modules, env dev/staging/prod, backend config không chứa secret | `terraform fmt -check`, `validate`, `plan` |
| State store | OSS bucket private, Tablestore lock và hướng phục hồi | State locking/permission/versioning đã thử ở sandbox |
| CI pipeline | Unit tests, SBOM/scan, build/push image, provenance/digest | Job logs, image digest |
| GitOps repo | Base/overlays, Application YAML, commit promotion | PR, sync commit/revision |
| ACK application | Deployment/Service, probes, resources, ReplicaSet rollout | `kubectl rollout status` và business smoke test |
| Policy/security | RAM role, K8s RBAC, KMS secrets model, branch protection | Role/policy review, no plaintext secrets |
| Observability | Metrics, logs, traces, alert thresholds, release marker | SLS/ARMS/CloudMonitor dashboard hoặc lab proof |
| Failure tests | ImagePullBackOff, bad image, drift, failed rollout và rollback | Incident notes và khôi phục |
| Cost + cleanup | Dự toán/usage, tags, danh sách tài nguyên xóa/giữ | Resource inventory + review report |

## 2. Kiến trúc đích và ranh giới Terraform–GitOps

### 2.1. Sơ đồ end-to-end

~~~mermaid
flowchart TB
    DEV["Developer commit/PR"] --> SR["App source Git"]
    SR --> CI["CI: test, scan, build"]
    CI --> ACR["Alibaba Cloud ACR: immutable image + digest"]
    CI --> PR["Promotion PR (image digest/manifest)"]
    PR --> GR["GitOps repository: desired state"]
    GR --> ARGO["Argo CD / ACK One GitOps reconciler"]
    ARGO --> ACK["ACK cluster: Namespace/Deployment/Service"]
    ACR --> ACK
    USER["Test user / ALB"] --> ACK

    IAC["Terraform IaC repository"] --> REVIEW["Plan review + approval"]
    REVIEW --> TF["Terraform runner with RAM role"]
    TF --> VPC["VPC / vSwitch / SG / NAT"]
    TF --> CLOUD["ACK + node pool + ACR / optional RDS, OSS"]
    VPC --> ACK
    CLOUD --> ACK

    TF -. "State" .-> OSSSTATE["Private OSS bucket: Terraform state"]
    TF -. "Lock" .-> OTS["Tablestore: LockID"]
    ACK --> OBS["CloudMonitor / SLS / ARMS"]
    ARGO --> OBS
~~~

**Luồng dữ liệu không có nghĩa mọi component trên sơ đồ đều miễn phí hoặc được tạo cùng một Terraform apply.** ACK managed control plane/node pools, NAT, ALB, ACR Enterprise, EIP/egress, OSS và Tablestore có chính sách tính phí riêng. Với lab nhỏ, chỉ tạo tài nguyên tối thiểu sau khi kiểm tra giá tại region.

### 2.2. Một đối tượng chỉ nên có một nguồn quản lý chính

| Đối tượng | Nguồn chân lý đề xuất | Ai thực hiện thay đổi | Quy tắc |
| --- | --- | --- | --- |
| VPC/vSwitch/route, Security Group | Terraform IaC repo/state | Terraform runner, sau PR | Không chỉnh console để thành thay đổi bền vững |
| ACK cluster/node pool, RAM cloud roles | Terraform | Platform/infra pipeline | Bảo vệ resource quan trọng khỏi destroy vô ý |
| ACR registry/repository metadata | Terraform hoặc setup có quản trị | Platform owner | CI chỉ push image, không tự sửa ACL rộng |
| Kubernetes Namespace/Deployment/Service/Ingress | GitOps repository | Argo CD | Không để Terraform/Kubectl CI cùng quản lý các objects |
| Workload image | ACR chứa image, GitOps pin digest | CI tạo, PR duyệt, Argo sync | Không dùng `latest` cho môi trường cần truy vết |
| Application secrets | KMS/secret manager + controller được duyệt | Security/platform | Không lưu plaintext trong Terraform state/Git |
| Kubernetes RBAC, NetworkPolicy | GitOps hoặc một lớp platform được phân quyền | Platform security | Quy định rõ owner, tránh hai controllers ghi đè |
| Terraform state | OSS remote backend + Tablestore lock | Terraform backend | Không coi là file cấu hình có thể sửa tay |

**Ranh giới thay đổi:** Khi Terraform provision ACK và kubeconfig cần thiết, nó **không mặc định tiếp tục quản lý từng Deployment**. Khi Argo CD sửa Deployment, Terraform không được cùng lúc áp `kubernetes_deployment` cho đối tượng đó, vì hai công cụ có thể tranh nhau reconcile.

### 2.3. GitOps và CI/CD không phải hai từ đồng nghĩa

- **CI** tạo artifact có thể kiểm chứng: unit tests, build, scan, image push, digest. Không cần/không nên có quyền cluster-admin để chạy test.
- **CD bằng GitOps** thay desired state trong Git rồi controller trong cluster/fleet reconcile; audit lưu ở Git commits, PR và Argo events.
- **Terraform** thay hạ tầng qua plan/apply và state; không coi một Argo Application là công cụ tự động quản lý toàn bộ VPC/RDS theo cùng cơ chế.
- **Rollback app** có thể thực hiện bằng revert Git desired state và quan sát Argo sync. **Rollback hạ tầng hoặc migration dữ liệu** yêu cầu plan/state/backup riêng, không thể giả định cùng một lệnh `git revert` phục hồi mọi thứ.

## 3. Phạm vi, chi phí và điều kiện an toàn trước lab

### 3.1. Phân cấp triển khai

| Chế độ | Phạm vi | Kết quả có thể đánh giá |
| --- | --- | --- |
| **Mô phỏng offline** | Viết Terraform/manifests, fmt/validate/plan có môi trường phù hợp, đọc design | Kiến trúc, code quality, test logic; **không** nói đã deploy |
| **Sandbox tối thiểu** | VPC/vSwitch, một ACK managed cluster + node pool nhỏ và ACR phù hợp | Deploy/rollback thật, kiểm thử health, billing |
| **Mở rộng production-like** | Multi-AZ, private ingress, KMS, RDS/OSS, GitOps fleet, SLO dashboards | Resilience, separation of duties, RPO/RTO, cost review |

Lab đòi tài khoản Alibaba Cloud có billing được kích hoạt, RAM role được phép tạo resource, quota cluster/ECS/EIP, VPC CIDRs không chồng lấn, region hỗ trợ ACK và công cụ GitOps đã chọn. **Không yêu cầu mọi người học bật public Argo CD hoặc public Kubernetes API**; ưu tiên private endpoints, VPN/bastion và quyền có thời hạn.

### 3.2. Prerequisite checklist

- Terraform CLI tương thích provider, Git, Docker/BuildKit hoặc builder CI, kubectl và Kustomize/Helm/Argo CD CLI khi chọn.
- Account sandbox hoặc resource group riêng, budget/cost alert, tagging `application`, `environment`, `owner_team`, `managed_by`, `lab_expires_at`.
- Region/zone và instance types còn quota, VPC/vSwitch CIDR không trùng Pod/Service CIDRs.
- Service-linked RAM roles cho ACK/ACR được cho phép, có tài khoản RAM/role operator ít quyền, không dùng root main account cho CI.
- Chọn **một** phương án GitOps: self-managed Argo CD trên ACK cho lab một cluster, hoặc **ACK One Fleet GitOps** với điều kiện Fleet/clusters/quyền và billing phù hợp.
- ACR namespace/repository và chính sách tag, vulnerability scanning, image retention.
- Kết nối tới repo Git, container registry và các endpoint cần thiết qua private network/NAT theo thiết kế.
- Kubernetes API access qua mạng an toàn; kubeconfig lưu trên máy được phép, không commit vào repo.
- Người có quyền dừng và dọn resources sau lab; kế hoạch không đụng vào hạ tầng chung.

### 3.3. Chi phí có thể phát sinh dù không có traffic

| Resource | Nhóm phí có thể có | Kiểm soát |
| --- | --- | --- |
| ACK managed cluster | Control-plane/cluster management theo edition, ECS worker nodes và disks | Giới hạn thời gian lab, xác minh billing |
| NAT Gateway/EIP | NAT instance/CU, IP/bandwidth/Internet outbound | Không tạo NAT mặc định nếu không cần; đọc plan |
| ALB/SLB | Instance và capacity/traffic charges | Dùng Ingress public chỉ khi cần test end-to-end |
| ACR | Phiên bản sử dụng và lưu trữ/request/egress theo gói | Chọn edition thích hợp và cleanup |
| OSS Terraform state | Object storage/request và versioning | Bucket tách biệt, retention/backup phù hợp |
| Tablestore state lock | Instance/table/request/storage | Xem giá/edition và không xóa lock đang dùng |
| ACK One GitOps | Managed GitOps tạo ECI/SLB và các resource liên quan | Xác minh trước khi bật, gỡ sau lab nếu được phép |
| SLS/ARMS/CloudMonitor | Log ingestion, retention và observability | Giới hạn thời gian/volume và tắt resource thử nghiệm |
| RDS/OSS tùy chọn | Instance/storage/backup/network requests | Không thêm nếu chưa có nhu cầu và ngân sách |

Theo tài liệu **ACK One GitOps** tháng 6/2026, việc bật GitOps trong Fleet có thể tạo resource tính phí như **ECI** và **SLB**; không diễn giải "Argo CD managed" là miễn phí toàn phần.

## 4. Repo và nhánh: tách nguồn ứng dụng, IaC và GitOps

### 4.1. Cấu trúc tham chiếu

~~~text
capstone/
  app/                          # Spring Boot source, tests, Dockerfile
    src/
    pom.xml
    Dockerfile
  infra/                        # Terraform là owner hạ tầng cloud
    modules/
      network/
      ack/
      registry/
      optional-database/
    envs/
      dev/
        backend.tf
        backend.dev.hcl.example
        main.tf
        variables.tf
        outputs.tf
        terraform.tfvars.example
      staging/
      prod/
  deploy/                       # Argo CD là owner Kubernetes desired state
    apps/
      orders-demo/
        base/
          deployment.yaml
          service.yaml
          kustomization.yaml
        overlays/
          dev/
            kustomization.yaml
          staging/
            kustomization.yaml
          prod/
            kustomization.yaml
    argocd/
      orders-demo-dev.yaml
      orders-demo-staging.yaml
      orders-demo-prod.yaml
  docs/
    adr/
    runbooks/
    test-evidence/
    cost-and-cleanup.md
~~~

Có thể tách thành **ba Git repositories** thật (ứng dụng, hạ tầng, GitOps), hoặc ba thư mục trong một mono-repo cho lab. Điều quan trọng là **quyền và approval policy khác nhau**, nhất là production infra và GitOps desired state. Không dùng pipeline có quyền repo + cloud admin + Kubernetes cluster-admin đồng thời nếu không cần.

### 4.2. Quy trình PR, review và nguồn chân lý

| Thay đổi | PR vào repo | Automated checks | Phê duyệt |
| --- | --- | --- | --- |
| VPC CIDR, node pool size, RDS | Infrastructure | fmt/validate, policy/security scan, plan | Platform + security, production manual |
| Java code/dependency | Application | Unit/integration tests, SAST, SBOM, image scan | App team |
| Image digest dev | GitOps overlay dev | Kustomize render, policy, image exists | Dev CD tự động khi được duyệt |
| Staging promotion | GitOps overlay staging | Diff, integration/e2e tests | Reviewer hoặc release manager |
| Production promotion | GitOps overlay prod | Diff, SLO/preflight/change window | Business/operations approval |
| KMS secret policy/role | Infra/security repo | IAM policy validation | Security owner |

**Không commit** `terraform.tfstate`, `.terraform/`, `*.tfplan`, kubeconfig, token, private key, unencrypted secret, dump database hoặc file chứa endpoint/password vào Git. `.terraform.lock.hcl` **nên commit** để pin provider selections, còn GitOps commit phải pin image version/digest, tránh tag trôi.

## 5. Terraform provider, xác thực và lưu state

### 5.1. Provider configuration

Ví dụ `infra/envs/dev/versions.tf`:

~~~hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    alicloud = {
      source  = "aliyun/alicloud"
      version = ">= 1.260.0, < 2.0.0"
    }
  }
}

provider "alicloud" {
  region = var.region
}

variable "region" {
  type        = string
  description = "Alibaba Cloud region for this environment."
}
~~~

**Lưu ý:** Version constraint chỉ là ví dụ; khóa chính xác bằng `.terraform.lock.hcl` sau khi thử nghiệm compatibility. Với provider mới có thể có deprecated/removed fields (đặc biệt ACK). Trước khi `apply` phải so với **Terraform Registry docs của phiên bản đã lock**, không lấy mẫu cũ cho provider mới rồi đoán mọi argument vẫn tồn tại.

### 5.2. Xác thực không dùng AccessKey dài hạn trong Git

Theo tài liệu Terraform Authentication cập nhật 2026, nên ưu tiên một trong:

- RAM role được ECS runner assume qua instance metadata, có quyền đúng Terraform module/account.
- STS AssumeRole với role session ngắn hạn; dùng một identity broker phù hợp.
- OIDC-based role assumption cho runner/CI được nhà cung cấp và Alibaba Cloud hỗ trợ, với subject/audience restrictions.
- Shared credential profile như CloudSSO/OAuth/External khi được hỗ trợ; không hardcode credential vào HCL.

**Phân quyền tách biệt** runner `plan` (đọc metadata/refresh, IAM phù hợp) và runner `apply` (quyền tạo/sửa/xóa đã duyệt) nếu workflow có thể áp dụng. Backend OSS/Tablestore cũng cần RAM permissions riêng. Đừng gán `AdministratorAccess` cho mọi CI job và đừng in token vào logs/artifacts.

### 5.3. Remote state OSS + Tablestore locking

Terraform `terraform.tfstate` lưu trạng thái và đôi khi chứa **giá trị nhạy cảm** dù output đánh dấu sensitive. Backend OSS giúp chia sẻ state; **Tablestore lock** tránh hai người apply cùng state, nhưng **chỉ nếu cấu hình và quyền lock hoạt động**.

Ví dụ `infra/envs/dev/backend.tf`:

~~~hcl
terraform {
  backend "oss" {}
}
~~~

Ví dụ `backend.dev.hcl.example` (thay mọi placeholder bằng resource được tạo ở bootstrap):

~~~hcl
bucket              = "REPLACE-WITH-PRIVATE-STATE-BUCKET"
key                 = "capstone/dev/terraform.tfstate"
region              = "ap-southeast-1"
acl                 = "private"
encrypt             = true
tablestore_endpoint = "https://REPLACE-WITH-OTS-ENDPOINT"
tablestore_table    = "REPLACE-WITH-OTS-LOCK-TABLE"
~~~

**Chuẩn bị trước khi init:** Tạo bucket OSS private **riêng cho Terraform state** và một Tablestore instance/table để lock; theo HashiCorp OSS backend, lock table phải có **primary key `LockID` kiểu String**. Bootstrap backend là một công việc riêng: có thể tạo thủ công có phê duyệt, bằng Terraform **local state tạm** rồi migrate state sang remote, hoặc module chuyên dụng; không đặt bucket state đang sử dụng vào cùng lifecycle dễ bị `terraform destroy` xóa mất state.

~~~bash
# Chạy trong thư mục infra/envs/dev, sau khi đã có backend và identity.
terraform init -backend-config=backend.dev.hcl
terraform fmt -check -recursive
terraform validate
terraform plan -var-file=dev.tfvars -out=dev.tfplan

# Không apply tự động vào production; review plan và approvals trước.
# terraform apply dev.tfplan
~~~

`dev.tfvars`, `backend.dev.hcl` nếu chứa metadata nhạy cảm, `dev.tfplan` và `.terraform/` không được commit. Terraform OSS backend docs khuyến cáo **không nhúng secrets trực tiếp vào backend config** vì có thể bị lưu ở `.terraform` và plan artifacts. Cần cấu hình versioning/encryption, object ACL, audit, backup/retention và quyền xóa. **Không dùng `-lock=false` hoặc `terraform force-unlock` tùy tiện** khi apply đang chạy; kiểm tra lock holder trước.

### 5.4. Lý do không dùng một state cho mọi môi trường

| Vấn đề | Một state chung | State tách theo môi trường |
| --- | --- | --- |
| Blast radius | Có thể replace/delete cả prod khi sửa dev | Giới hạn vào state/environment |
| Permissions | Mọi CI job thấy state của nhau | RAM roles khác nhau |
| Concurrent applies | Thường tranh một lock | Lock độc lập mỗi env |
| Secrets | Tập trung nhiều secret/IDs | Phân tách theo scope |
| Recovery | Rất khó restore một phần | Có version/backup riêng |
| Approvals | Khó đặt gate theo env | Prod có manual approval |

Tách **backend key**, account/resource group, state access role và policy cho mỗi environment. Workspace có thể hữu ích nhưng **không thay thế isolation về IAM/network/account** nếu cần môi trường prod an toàn.

## 6. Khai báo VPC, vSwitch, Security Group bằng Terraform

Một ví dụ hạ tầng **sandbox** cho một region/zone. Không dùng CIDR mẫu nếu trùng mạng công ty, VPC khác hoặc Pod/Service CIDRs; không đưa cluster API hay RDS ra Internet để làm lab cho nhanh.

~~~hcl
variable "region" {
  type = string
}

variable "zone_id" {
  type = string
}

variable "name_prefix" {
  type    = string
  default = "capstone-dev"
}

resource "alicloud_vpc" "lab" {
  vpc_name   = var.name_prefix
  cidr_block = "10.40.0.0/16"
  tags = {
    project     = "terraform-gitops-capstone"
    environment = "dev"
    managed_by  = "terraform"
  }
}

resource "alicloud_vswitch" "app" {
  vpc_id       = alicloud_vpc.lab.id
  vswitch_name = "capstone-app"
  cidr_block   = "10.40.1.0/24"
  zone_id      = var.zone_id
}

resource "alicloud_security_group" "app" {
  security_group_name = "capstone-app-sg"
  vpc_id              = alicloud_vpc.lab.id
  description         = "Lab only - access rules reviewed separately"
}
~~~

Đây là **mẫu thành phần**, chưa phải `main.tf` hoàn chỉnh: cần provider versions/auth/backend từ mục 5, subnet/route/SNAT, security group ingress/egress theo dịch vụ, IAM, node pool và cluster. Không tạo rule `0.0.0.0/0` vào database/SSH, không copy cấu hình vào prod mà bỏ HA/multi-zone. Khi Terraform plan cho biết Security Group bị replace hoặc CIDR thay đổi, phải phân tích impact và có rollback.

### 6.1. Điều gì nên là Terraform output?

~~~hcl
output "vpc_id" {
  value = alicloud_vpc.lab.id
}

output "app_vswitch_id" {
  value = alicloud_vswitch.app.id
}

output "app_security_group_id" {
  value = alicloud_security_group.app.id
}
~~~

Không xuất `kubeconfig`, token, database password hoặc secret dưới dạng output thông thường. Terraform `sensitive=true` chỉ ẩn trên CLI, **không bảo đảm secret bị xóa khỏi state**. Đọc output bằng role được phân quyền và chỉ dùng non-sensitive IDs để liên kết các bước.

## 7. ACK cluster, node pool và ACR: thành phần hạ tầng cho GitOps

### 7.1. Tạo ACK với Terraform

Ví dụ sau **minh họa resource API** theo provider version tương thích, nối với VPC/vSwitch ở mục 6:

~~~hcl
variable "worker_instance_type" {
  type        = string
  description = "Available ECS type for ACK worker in selected zone."
}

variable "node_login_key_name" {
  type        = string
  description = "Existing sandbox SSH keypair name; restrict node SSH access."
}

resource "alicloud_cs_managed_kubernetes" "lab" {
  name_prefix          = "capstone-gitops-"
  cluster_spec         = "ack.pro.small"
  vswitch_ids          = [alicloud_vswitch.app.id]
  new_nat_gateway      = true
  pod_cidr             = "10.60.0.0/16"
  service_cidr         = "172.21.0.0/20"
  slb_internet_enabled = false
  enable_rrsa          = true

  tags = {
    environment = "dev"
    project     = "terraform-gitops-capstone"
  }
}

resource "alicloud_cs_kubernetes_node_pool" "worker" {
  cluster_id           = alicloud_cs_managed_kubernetes.lab.id
  node_pool_name       = "capstone-workers"
  vswitch_ids          = [alicloud_vswitch.app.id]
  instance_types       = [var.worker_instance_type]
  desired_size         = 1
  key_name             = var.node_login_key_name
  system_disk_category = "cloud_essd"
  system_disk_size     = 80
  install_cloud_monitor = true
}
~~~

**Quan trọng:** Đây là **skeleton lab minh họa**, không phải bảo đảm `terraform apply` chạy trên mọi zone/provider version:

- `cluster_spec`/`instance_types`, node pool image/disk, control-plane vSwitch, service-linked roles và quota phải được chọn theo docs và region thực; `ACK Pro` có billing riêng.
- `new_nat_gateway = true` có thể **tạo NAT và egress resources có phí**. Trong production, thiết kế NAT/route/SG riêng và review Terraform plan chứ không bật mặc định mà không biết kết quả.
- `slb_internet_enabled=false` tránh tự mở public Kubernetes API, nhưng muốn chạy `kubectl`/Argo CD thì runner phải **truy cập được private endpoint** qua VPC/VPN/bastion.
- Pod và Service CIDRs phải **không chồng lấn** VPC, peering/CEN/hybrid routes; phần này có nhiều giới hạn không thể sửa sau khi tạo.
- `enable_rrsa=true` chuẩn bị hỗ trợ RAM Roles for Service Accounts theo điều kiện ACK, nhưng **không tự cấp quyền secret/OSS/RDS** cho mọi Pod.
- Một node lab không chịu lỗi node/zone; khi cần production-like phải thiết kế multi-AZ, đủ nodes/quota, autoscaling và PodDisruptionBudget phù hợp.
- Terraform Registry hiện khuyến nghị **node pool riêng**, tránh worker-related fields cũ đã bị deprecated/removed khỏi `alicloud_cs_managed_kubernetes`; kiểm tra phiên bản resource cụ thể.

**Không tự truyền kubeconfig/certificate từ resource vào Git artifact.** Khi cần client access, dùng cơ chế ACK/`alicloud_cs_cluster_credential` phù hợp, đặt file ngoài repo và giữ thời hạn quyền ngắn.

### 7.2. Khi nào phải chọn khác ACK managed?

| Lựa chọn | Phù hợp | Trade-off |
| --- | --- | --- |
| **ACK managed/pro** | Cần Kubernetes control, add-ons, node pools, policy và GitOps tiêu chuẩn | Cluster fee, nodes, ops, quota, network |
| **ACK Serverless/ACS theo dịch vụ hỗ trợ** | Muốn giảm quản lý worker nodes cho workload phù hợp | Billing theo tài nguyên sử dụng và giới hạn runtime |
| **ECS + Docker** | Lab rất nhỏ hoặc app legacy không cần K8s | Không thực hành GitOps reconcile theo ACK |
| **SAE** | Java/container PaaS khi không cần K8s control plane trực tiếp | Quy trình CD/manifest khác |
| **ACK One GitOps** | Quản lý nhiều clusters/fleets theo mô hình Argo CD managed | Yêu cầu Fleet, quyền, endpoints, resource billing |

Bài capstone này chọn **ACK** để người học thực hành reconciliation thực tế, nhưng không khẳng định K8s luôn là phương án rẻ nhất cho mọi ứng dụng.

### 7.3. ACR là nguồn artifact, không phải GitOps controller

Theo tài liệu ACR cập nhật tháng 10/2026, có **Personal Edition** phù hợp học/lab và **Enterprise Basic/Advanced** phục vụ quy mô/kiểm soát cao hơn. Hãy chọn edition theo nhu cầu, region, quota, network/VPC ACL và giá thực.

Hướng triển khai:

1. Tạo namespace/repository private qua Terraform resource được provider hỗ trợ hoặc thao tác bootstrap có quản trị.
2. Chọn tên ảnh không thay đổi theo môi trường, ví dụ `REGISTRY.example.invalid/capstone/orders-demo`; endpoint thật được cấp bởi ACR.
3. CI tạo image gắn commit SHA và ghi **OCI digest (`sha256:...`)**, đẩy vào ACR.
4. GitOps manifest chỉ tới digest đó; môi trường mới **không build lại image từ cùng source** khi promote.
5. ACK worker/Pod phải được phép pull registry. Tùy ACR edition, account và ACK version có thể dùng credential-free helper/RAM role hoặc `imagePullSecrets` được quản lý an toàn.
6. Kiểm tra image exists, signed/scanned policy, registry connectivity và pull success trước khi Argo sync.

**Giới hạn quan trọng:** Tài liệu ACK/ACR 2026 lưu ý credential-free helper cho **ACR Personal Edition mới** (tạo từ 09/09/2024) không áp dụng như Enterprise Edition; theo tài liệu, cần chọn phương thức `imagePullSecrets` hoặc cơ chế được sản phẩm hỗ trợ thay vì mặc định "không cần secret". Kubernetes Secret chỉ Base64-encode, **không tự bảo vệ password**; phải có mã hóa và quyền phù hợp.

## 8. CI: kiểm thử Java, build và xuất image bất biến

### 8.1. Một Dockerfile mẫu cho Spring Boot

~~~dockerfile
# Ví dụ build multi-stage, cần thay version base image và xác minh signature.
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml .
COPY src ./src
RUN mvn -B -DskipTests=false verify
RUN mkdir -p target/app && cp target/*.jar target/app/app.jar

FROM eclipse-temurin:21-jre
WORKDIR /app
RUN useradd --uid 10001 --create-home appuser
COPY --from=build /workspace/target/app/app.jar /app/app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Đây là **ví dụ học thuật**, không phải Dockerfile được build/scan thực tế trong lượt tạo bài. Kiểm tra loại JAR (Spring Boot executable), base image provenance/digest, kiến trúc CPU, user permissions, `JAVA_TOOL_OPTIONS` và build cache. Không chép `application-prod.yml` chứa password vào image; config/secret lấy từ runtime mechanism. Với production cần ưu tiên image pin digest, scan CVE và cập nhật base đúng chính sách.

### 8.2. CI pipeline ở mức logic

~~~mermaid
flowchart LR
    P["Push app PR"] --> T["Unit + contract tests"]
    T --> S["SAST, dependency scan, policy"]
    S --> B["Build OCI image"]
    B --> V["SBOM/signature/vulnerability checks"]
    V --> ACR["Push ACR + record digest"]
    ACR --> G["Open PR to GitOps dev overlay"]
    G --> R["Manifest/security review"]
    R --> ARGO["Argo CD sync"]
    ARGO --> SMOKE["Smoke + SLO checks"]
~~~

Một CI workflow nên có **hai luồng**:

- **Pull request validation:** test, dependency scan, Docker build thử, IaC lint và manifest render; **không tự push prod/deploy cluster**.
- **Trusted main branch/release:** kiểm tra mọi gate rồi publish một image digest; tạo PR thay `deploy/apps/orders-demo/overlays/dev`, không sửa trực tiếp cluster.

### 8.3. Pseudocode CI độc lập nhà cung cấp

~~~yaml
# PSEUDOCODE, không phải file GitHub Actions/GitLab CI chạy ngay.
pipeline: app-build-release
on:
  - pull_request
  - protected_main_merge

jobs:
  quality:
    steps:
      - checkout
      - run_unit_and_integration_tests
      - check_dependency_licenses_and_CVEs
      - produce_SBOM

  publish:
    requires: quality
    only: protected_main_merge
    identity: temporary_RAM_role_via_supported_OIDC_or_STS
    steps:
      - verify_protected_branch
      - build_deterministic_image_with_commit_sha
      - scan_and_sign_artifact
      - push_image_to_ACR
      - capture_digest_and_provenance
      - create_GitOps_PR_for_dev_image_digest

  promote:
    requires: dev_smoke_test_pass
    steps:
      - require_staging_approval
      - create_staging_overlay_PR_reusing_same_digest
      - require_production_change_approval_before_prod
~~~

**Không** coi snippet này là YAML hợp lệ cho một CI product cụ thể. Khi triển khai GitHub Actions, GitLab CI, Alibaba Cloud DevOps pipeline hoặc Container Registry CI, phải viết cú pháp thực của engine, configure OIDC trust/role permissions, registry login và artifact handoff. Không dùng AccessKey dài hạn như secrets nếu có phương án STS/OIDC hợp lệ.

### 8.4. Build SHA và image digest

Phân biệt:

- **Commit SHA:** Nhận diện phiên bản source, ví dụ `git rev-parse HEAD`.
- **Image tag:** Nhãn có thể di chuyển nếu registry cho phép overwrite, ví dụ `orders-demo:git-4e5a1c`.
- **Image digest:** Nội dung OCI bất biến theo hash, ví dụ `orders-demo@sha256:REPLACE_WITH_REAL_DIGEST`.
- **Deployment Git commit:** Phiên bản cấu hình chạy ở cluster, có thể thay env vars/probes/resources mà giữ nguyên image.
- **Release record:** Liên kết app commit + image digest + deployment commit + environment + thời điểm sync + approvals.

**Không copy chuỗi `REPLACE_WITH_REAL_DIGEST` vào cluster.** CI phải nhận digest thật sau push và kiểm tra registry image có thể pull. Đừng chấp nhận image `latest` cho production vì Git commit không bảo đảm byte-level workload đã deploy.

## 9. Khai báo Kubernetes desired state bằng Kustomize

### 9.1. Base Deployment dành cho ứng dụng stateless

Tệp `deploy/apps/orders-demo/base/deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-demo
  labels:
    app.kubernetes.io/name: orders-demo
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-demo
  template:
    metadata:
      labels:
        app: orders-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
      containers:
        - name: orders-demo
          image: REGISTRY.example.invalid/capstone/orders-demo:REPLACE_IMAGE
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            initialDelaySeconds: 20
            periodSeconds: 10
          resources:
            requests:
              cpu: "100m"
              memory: "256Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
~~~

Đây là **base minh họa**, không phải manifest đã được kiểm thử với một JAR cụ thể. `/actuator/health/readiness` và `/liveness` phải được bật đúng cách trong Spring Boot Actuator (ví dụ probes của Spring Boot). Với cluster đã bật restricted Pod Security Standards có thể cần `seccompProfile: RuntimeDefault`, read-only root filesystem hoặc permissions bổ sung; kiểm tra trước khi deploy.

**Một số lỗi thường gặp:**

- `readinessProbe` phải trả thành công khi **pod có thể phục vụ**, không chỉ khi process JVM sống.
- `livenessProbe` không nên phụ thuộc database ngoài quá mức; DB tạm mất không nên dẫn tới toàn bộ pods bị restart rồi gây reconnect storm.
- `replicas=2` và `maxUnavailable=0` giúp rolling update với node capacity đủ. Nếu node pool chỉ có một node không còn room, rollout có thể pending; lab phải xem scheduling/quotas.
- Resource requests/limits ảnh hưởng QoS/chi phí/khả năng chạy; cần đo memory Java thực. JVM với `512Mi` limit có thể OOM nếu heap/native overhead không phù hợp.

### 9.2. Service và Kustomization

Tệp `base/service.yaml`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-demo
spec:
  type: ClusterIP
  selector:
    app: orders-demo
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Tệp `base/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
commonLabels:
  app.kubernetes.io/part-of: capstone-orders
~~~

Tệp `overlays/dev/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: orders-dev
resources:
  - ../../base
images:
  - name: REGISTRY.example.invalid/capstone/orders-demo
    newName: REGISTRY.example.invalid/capstone/orders-demo
    digest: sha256:REPLACE_WITH_REAL_DIGEST
replicas:
  - name: orders-demo
    count: 1
~~~

**Lưu ý cú pháp:** `digest` trong Kustomize phải là SHA-256 hex của image thật (64 ký tự) do CI cung cấp, không phải placeholder. Tài liệu kustomize phiên bản đang dùng có thể đổi behavior của `commonLabels` và selector; trong production dùng labels/patches có kiểm soát để tránh sửa selector bất biến.

Kiểm tra render trước khi tạo GitOps Application:

~~~bash
kubectl kustomize deploy/apps/orders-demo/overlays/dev

# Kiểm tra manifest đúng API schema bằng tooling cho cluster/version đó:
# kubeconform -strict ...
# kubectl apply --dry-run=server ... (chỉ khi đã có quyền và cluster)
~~~

**Kubernetes namespace `orders-dev` phải tồn tại** nếu dùng config trên; có thể được tạo và version trong GitOps repo bằng namespace manifest riêng, hoặc Argo CD `CreateNamespace=true` với quyền/giới hạn phù hợp. Không vừa để Terraform vừa để Argo CD tạo và tranh quản lý namespace.

### 9.3. Production overlays không chỉ thay replica

Các điểm khác nên xem xét ở staging/prod:

- `resources` theo workload thực, HPA/PodDisruptionBudget và multiple nodes/zones.
- NetworkPolicy ingress/egress, ServiceAccount và IRSA/RRSA hoặc mechanism Alibaba Cloud tương ứng.
- ConfigMap non-sensitive; secret refs (không có mật khẩu plaintext).
- Liveness/readiness/startupProbe phù hợp Java cold start.
- Ingress/ALB, certificates, WAF và DNS theo owner được quy định.
- Logging/SLS/ARMS instrumentation, OpenTelemetry config và sampling.
- Probes smoke/e2e, cảnh báo rollback và change record.

Với GitOps, chọn **một nơi** quản lý số replicas: nếu HPA đang điều chỉnh replicas, tránh GitOps auto-sync liên tục reset con số bằng cách thiết kế manifest/ignoreDifferences phù hợp. Không thêm HPA cho lab nếu metrics server/quota chưa sẵn.

## 10. Tạo Argo CD Application và chọn loại GitOps

### 10.1. Hai mô hình thực tế

| Mô hình | Khi dùng | Trách nhiệm/cost |
| --- | --- | --- |
| **Argo CD tự quản trong ACK** | Một cluster lab, cần học nội bộ controller | Tự cài, vá, nâng cấp Argo; workload CPU/memory trên cluster |
| **ACK One GitOps (managed Argo CD)** | Fleet/multi-cluster, SSO và lifecycle managed | Phải có ACK One Fleet và clusters/permissions theo docs; có phí ECI/SLB/resources |

Theo hướng dẫn ACK One GitOps cập nhật 2026, việc sử dụng GitOps dạng managed gắn với **Fleet instance**, association clusters và RAM roles tương ứng. Phần hướng dẫn thao tác có ví dụ cần **nhiều clusters**; vì vậy lab chỉ một ACK cluster **không được mặc định tự đủ điều kiện bật ACK One GitOps**. Khi không đáp ứng, có thể chọn Argo CD tự quản hoặc thực hành manifests/PR và ghi hạn chế.

### 10.2. Application manifest

Ví dụ `deploy/argocd/orders-demo-dev.yaml` cho Argo CD, dùng URL repo hợp lệ do team cung cấp:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-demo-dev
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.invalid/org/capstone-deploy.git
    targetRevision: main
    path: apps/orders-demo/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
  syncPolicy:
    automated:
      prune: false
      selfHeal: true
    syncOptions:
      - CreateNamespace=true
~~~

**Các placeholder không deploy được.** `git.example.invalid` cần thay bằng URL repo do người học sở hữu. `destination.server=https://kubernetes.default.svc` chỉ đúng khi Argo CD đang quản lý **cluster nội bộ nơi controller chạy**; với ACK One Fleet/multi-cluster, phải dùng destination cluster ID/URL theo **associated cluster** thực và chính sách quyền. Namespace của Application CRD thường nằm ở `argocd` với self-managed Argo CD, nhưng ở ACK One GitOps phải làm theo namespace/project conventions của hệ thống.

### 10.3. Sync policy khác theo môi trường

| Môi trường | Sync policy đề xuất | Vì sao |
| --- | --- | --- |
| Dev | Automated + self-heal; prune có review | Phản hồi nhanh và luyện drift |
| Staging | Manual hoặc auto theo release gate | Kiểm thử tích hợp/e2e trước prod |
| Production | Manual sync hoặc automation được ràng buộc approval/change window | Tránh auto-promote phiên bản chưa duyệt |
| Critical infra add-ons | Khóa owner và AppProject RBAC | Ngăn người viết app manifest thay cluster-wide objects |

`prune=false` trong ví dụ giảm rủi ro xóa nhầm lúc học; **đổi desired state rồi xóa resource khỏi Git không tự đảm bảo resource biến mất**. Khi dùng prune trong môi trường thật, phải có review và biết cách bảo vệ PVC/Namespace/CRD. `selfHeal=true` có thể ghi đè chỉnh sửa tay ở cluster; đó là behavior mong đợi cho declarative config, nhưng khi incident cần quy trình "break glass" rõ ràng để tránh vòng tự khôi phục sai.

### 10.4. Synced không đồng nghĩa Healthy

- **Synced:** Live spec phù hợp với desired spec trong Git theo quy tắc Argo CD diff.
- **Healthy:** Controller health checks đánh giá Deployment/Service/CRD ở trạng thái mong đợi; không chứng minh người dùng đặt hàng thành công.
- **Degraded / Progressing:** Deployment không đạt replicas/readiness hoặc đang rollout; cần `kubectl describe` và events.
- **OutOfSync:** Có khác biệt, có thể do thay đổi Git, thao tác tay, HPA hoặc controller khác; không mặc định phải force-sync trước khi điều tra.

**Cửa nghiệm thu cuối:** Argo CD Synced + Healthy **và** business smoke test/p95/5xx đạt.

## 11. Promotion: đưa cùng artifact từ dev đến production

### 11.1. Bốn SHA cần có trong release record

| Dấu mốc | Ý nghĩa |
| --- | --- |
| `app_commit_sha` | Code gốc tạo artifact |
| `image_digest_sha256` | Byte-level image đã push vào ACR |
| `deploy_git_sha` | Manifest version Argo CD sync |
| `infra_git_sha` + `tf_state_version` | Phiên bản cấu hình hạ tầng đang phục vụ |

Ví dụ một bản ghi nội bộ:

~~~yaml
# Release evidence, không phải API Alibaba Cloud.
release_id: orders-demo-20261129-01
application_commit: 4e5a1c0_example
acr_image_digest: "sha256:REPLACE_WITH_REAL_DIGEST"
environment: staging
gitops_commit: b71f210_example
infra_commit: 9c12ff0_example
terraform_state_backend: oss
terraform_state_key: capstone/staging/terraform.tfstate
required_checks:
  - unit-tests
  - image-scan
  - kustomize-render
  - integration-smoke
  - security-approval
sync_result: not_executed
business_result: not_executed
~~~

Giá trị `not_executed` là trung thực khi bài mới viết trên giấy; **không** ghi `passed` nếu chưa chạy CI/cluster.

### 11.2. Luồng promotion

~~~mermaid
flowchart TD
    C["App commit / CI image digest"] --> D["PR overlay dev"]
    D --> A["Dev Argo auto sync"]
    A --> T{"Smoke + security checks?"}
    T -- "Không" --> F["Fix app or revert dev PR"]
    T -- "Có" --> S["PR overlay staging: SAME digest"]
    S --> E{"Integration/e2e + approval?"}
    E -- "Không" --> F
    E -- "Có" --> P["PR overlay prod: SAME digest"]
    P --> G{"Change approval + window?"}
    G -- "Không" --> H["Hold release"]
    G -- "Có" --> R["Prod Argo sync"]
    R --> V{"SLO + business acceptance?"}
    V -- "Không" --> RB["Rollback Git desired state / incident"]
    V -- "Có" --> O["Record evidence and close release"]
~~~

Không dùng `kubectl set image` trực tiếp trong production như lối deploy mặc định: Argo CD sẽ báo out-of-sync hoặc tự sửa lại nếu bật self-heal. Đối với hotfix, vẫn cần commit desired state, hoặc có break-glass runbook ghi rõ việc đồng bộ trở lại Git.

### 11.3. Rollback ứng dụng

- **Trước sync prod:** Revert/close GitOps PR; không có thay đổi live.
- **Sau sync nhưng trước ảnh hưởng dữ liệu:** Revert GitOps commit về image digest hợp lệ trước đó, Argo sync và kiểm tra rollout/health.
- **Sau migration DB hoặc ghi dữ liệu mới:** Revert image có thể không tương thích schema/state; cần thiết kế expand–migrate–contract, backward compatibility, backup/PITR và reconciliation riêng.
- **Khi manifest từng chứa secret bị lộ:** Revert Git không xóa secret khỏi Git history/registry; revoke/rotate secret và xử lý repo history theo security process.
- **Khi live drift là khẩn cấp:** Dừng auto-sync theo change approval nếu cần, lưu diff/event, sau đó cập nhật Git và mở lại reconcile.

Một rollback chỉ được coi thành công khi **Deployment rollout**, **business smoke tests**, **metrics SLO** và **log/traces** trở lại ngưỡng chấp nhận.

## 12. Bảo mật: RAM, RBAC, KMS và registry identity

### 12.1. Ranh giới quyền truy cập

| Actor | Quyền cần có | Không cần |
| --- | --- | --- |
| Terraform plan runner | Đọc resources/remote state, state lock và đọc API cho plan | Tự hủy resource production |
| Terraform apply runner | Tạo/sửa đúng scope, kiểm soát state và lock | Quyền broad root account |
| CI build job | Read source/test, push ACR repo được giao, tạo PR GitOps | Kubernetes cluster-admin |
| Argo CD controller | Read Git repo, apply objects vào namespace/cluster được duyệt | RAM root, quyền xóa mọi cloud resources |
| Application Pod | Quyền gọi APIs cụ thể qua RRSA/KMS/secret mechanism | AccessKey dài hạn trong image |
| Developer | PR và xem deployment/log trong phạm vi | Thao tác tay với VPC/RDS prod |
| Reviewer/security | Xem plan/diff, approval, audit, access policy | Nhận secret plaintext để review |

Terraform state có thể chứa plaintext secret/resource metadata; tách bucket/key và cấp phép chặt chẽ, không xuất state cho người chỉ cần xem Git diff.

### 12.2. KMS secrets vào ACK

Alibaba Cloud tài liệu 2026 mô tả các lựa chọn **`ack-secret-manager`**, **CSI Secrets Store Provider for Alibaba Cloud** và tích hợp KMS cho ACK. Một workflow an toàn:

1. Tạo secret trong KMS/secret store bằng quy trình bảo mật, gắn tên/version rõ.
2. Cấp RAM permissions chính xác cho ServiceAccount qua RRSA hoặc mechanism supported, chỉ cho phép đọc đúng secret.
3. Cài controller/plug-in tương thích cluster/region, tạo `SecretStore/ExternalSecret` hoặc CSI mount theo docs.
4. Từ GitOps chỉ lưu **tham chiếu đến secret**, không lưu giá trị bí mật.
5. Kiểm tra Pod có secret và workload đọc được, đo rotation/restart behavior.
6. Audit/revoke/rotate khi credential bị lộ hoặc service owner thay đổi.

**Không chỉ Base64 encode password rồi commit Kubernetes Secret YAML.** Base64 là biểu diễn dữ liệu, không mã hóa bảo mật. K8s Secret còn cần encryption-at-rest, cluster RBAC và etcd/KMS integration khi phù hợp.

### 12.3. Network và supply chain controls

- ACK API private, ALB public chỉ qua Ingress cần thiết; TLS/certificate, WAF nếu yêu cầu.
- ACR private repository, image scan, signature verification/admission policy, dependency/SBOM; tránh base image không rõ nguồn.
- NetworkPolicy hạn chế egress và service-to-service traffic; kiểm tra dataplane/CNI enforcement thật.
- Terraform scan/OPA/Conftest/checkov/tfsec hoặc tooling tương đương để chặn public RDS, `0.0.0.0/0` vào SSH, weak encryption, privileged containers.
- Branch protection, signed commits/CI provenance, role assumption trust giới hạn repo/ref/audience và token TTL.
- Không nhầm `Kubernetes RBAC` với `Alibaba Cloud RAM`: RAM kiểm soát cloud API, Kubernetes RBAC kiểm soát API trong cluster, RRSA liên kết workload identity với cloud role theo tính năng được hỗ trợ.

## 13. Giám sát rollout, drift và sức khỏe hệ thống

### 13.1. SLO tối thiểu cho capstone

| Chỉ số | Mục tiêu lab minh họa | Bằng chứng |
| --- | --- | --- |
| Availability | `GET /api/v1/orders/demo` trả 2xx trong các kiểm thử hợp lệ | Smoke logs, success count |
| Deployment readiness | Số ready replicas bằng desired | `kubectl get deploy`, Argo health |
| Latency | p95 demo endpoint dưới ngưỡng do nhóm tự đặt | ARMS/Prometheus/SLS latency |
| Error rate | 5xx dưới ngưỡng thỏa thuận sau rollout | Ingress/app metrics |
| Reconciliation | Argo status Synced và Health Healthy sau cửa sổ sync | Argo UI/CLI screenshot/log |
| Image integrity | Live image ID/digest khớp release record | Pod imageID, ACR digest |
| IaC consistency | Terraform plan sau apply không có thay đổi không mong đợi | Plan artifact đã redaction |
| Security | Không có privileged Pod/secret plaintext/public DB | Policy scan, RBAC review |
| Cost | Chi phí lab trong budget, resource có owner/tag | Billing/cost alert, cleanup list |

Các ngưỡng ví dụ **không phải SLA của Alibaba Cloud**. SLO phải có nguồn metric, chu kỳ quan sát và phạm vi dịch vụ rõ. Một bản rollout có thể Healthy nhưng không đáp ứng nghiệp vụ (ví dụ JSON sai schema), nên cần contract/integration test.

### 13.2. Phân loại drift đúng owner

| Drift | Tín hiệu | Xử lý |
| --- | --- | --- |
| Terraform-managed cloud resource bị đổi ở console | `terraform plan -refresh-only`/normal plan thấy khác state/config | Tạo change ticket, khôi phục bằng Terraform hoặc import/refactor có review |
| Kubernetes Deployment bị `kubectl edit` | Argo OutOfSync, selfHeal có thể reconcile | Xác định vì sao thay tay, sửa Git desired state |
| HPA thay replicas | Argo diff theo `replicas` khi không thiết kế đúng | Thiết lập một nguồn ownership của scale, ignoreDifferences khi phù hợp |
| Controller khác thay annotations/fields | OutOfSync do mutation | Thêm ignore rules có phạm vi, không ignore tất cả |
| Registry tag bị overwrite | Live digest khác dự kiến dù tag giống | Pin digest, immutable tags/signing |
| Terraform state lock cũ | Backend lock error | Xác minh job còn chạy trước unlock, không force khi chưa kiểm tra |

### 13.3. Dashboard/alert và release marker

Đặt release metadata trong labels/annotations hoặc log correlation có kiểm soát: `application_commit`, `image_digest`, `gitops_revision`, `infra_revision`, `environment`. Hạn chế cardinality cao của metric labels; không đưa token/PII. Dùng CloudMonitor/SLS/ARMS hoặc Prometheus stack phù hợp:

- HTTP p95/5xx, JVM GC/memory, thread pool, DB pool nếu có.
- Pod restarts/OOMKilled, Ready/Unavailable, Pending/FailedScheduling, ImagePullBackOff.
- ACK node capacity, CPU/memory, ingress/ALB latency, network/data transfer.
- Argo CD sync health, reconcile failures, repo auth errors.
- Terraform plan drift và state lock failure trong CI.
- Cost/billing cho NAT/EIP, ACK nodes, ACR, OSS/Tablestore, logs.

Một alert chỉ có ý nghĩa khi có **owner và runbook**. Khi rollback, ghi timestamp của Git revert, Argo sync, các ReplicaSet và thời điểm SLO phục hồi.

## 14. Quy trình thực hành end-to-end theo các chặng có cổng kiểm tra

Dự án chỉ được triển khai trong **account/resource group sandbox** do người học được phép sử dụng. Không thực hiện `terraform apply` vào môi trường không rõ chủ sở hữu, không tải dữ liệu thật và không tự xóa hạ tầng chung. Mỗi chặng có **entry gate**, thao tác và **exit evidence**.

### 14.1. Chặng A — Chuẩn bị hạ tầng và state

**Entry:** Account, RAM temporary role, region/zone/quota, budget alert và naming/tags đã được chấp nhận.

1. Khởi tạo ba thư mục/repositories `app`, `infra`, `deploy` như mục 4.
2. Định nghĩa Terraform provider, versions và resource names/CIDRs từ variables.
3. Tạo **state bootstrap** bằng quy trình được duyệt: bucket OSS private, versioning/encryption, Tablestore table với `LockID` kiểu String, permissions của runner.
4. Chạy `terraform init` với backend file, `fmt -check`, `validate` và `plan`; xác nhận plan **không xóa/recreate resource ngoài scope**.
5. Review VPC routes, SG, ACK/node pool, NAT/EIP, cluster control-plane access và chi phí; sau phê duyệt mới apply trên sandbox.
6. Kiểm tra Terraform output IDs (chỉ non-sensitive), VPC/vSwitch/ACK tồn tại trong đúng account/region, node pool có số node mong đợi.
7. Chạy plan lần nữa và ghi nhận `No changes` hoặc giải thích sự khác biệt do provider/cloud.

**Exit evidence:** `terraform.lock.hcl` đã commit, state key/lock được kiểm chứng, plan/apply logs được che secrets, resource inventory gồm IDs và cost owner. Nếu hạ tầng không được tạo thật, ghi `not_executed` thay vì ngụy tạo screenshot hay ID.

### 14.2. Chặng B — Container image và ACR

**Entry:** Ứng dụng Java chạy unit tests, Dockerfile không chứa secrets, ACR repository private đã có.

1. Chạy `mvn -B verify` hoặc lệnh build/test của dự án; lưu kết quả, unit test coverage nếu có.
2. Build image trên CI runner bằng build tool được duyệt, dùng commit SHA làm tag truy xuất.
3. Quét dependencies/image và tạo SBOM; review các CVE có mức độ nghiêm trọng.
4. Dùng ACR credentials có thời hạn hoặc role-based mechanism được hỗ trợ để push image vào **đúng private repo**.
5. Đọc **image digest thực** sau push; không ghi `latest` làm source of truth.
6. Kiểm tra ACK cluster pull được image, gồm VPC ACL của ACR Enterprise, registry authentication/RAM helper hoặc `imagePullSecrets` theo edition.
7. Tạo một release record liên kết app commit, digest và thời gian publish.

**Exit evidence:** Test logs, image digest và checksum, ACR repository/image list, vulnerability report. **Image push success chưa chứng minh Pod pull success**, do ACK có thể chưa được cấp quyền/mạng.

### 14.3. Chặng C — GitOps dev

**Entry:** ACK có ít nhất một node Ready, K8s RBAC và Argo CD sẵn, GitOps repo có manifests render thành công.

1. Tạo `base` và `overlays/dev`, pin image digest thực.
2. Kiểm tra `kubectl kustomize`, API schema/OPA policies và resource requests/limits.
3. Cấu hình Argo CD source repository với read-only credentials/SSH deploy key, bật TLS verification; không dùng `skip server verification` trong production.
4. Tạo Argo CD Application vào **destination cluster** đúng; self-managed Argo dùng in-cluster URL, ACK One Fleet dùng cluster association.
5. Bật auto sync cho dev nếu được duyệt; đảm bảo namespace, ServiceAccount và image pull policy hợp lệ.
6. Quan sát `Synced` và `Healthy`, kiểm tra Pods Ready, service endpoint, logs/traces và test API nội bộ.
7. Tạo một thay đổi cấu hình có kiểm soát trên Git, quan sát Argo tự reconcile; không `kubectl edit` để deploy bản mới.

Lệnh **chỉ quan sát** từ môi trường đã cấu hình kubeconfig quyền thấp:

~~~bash
kubectl get namespaces
kubectl -n orders-dev get deploy,rs,pods,svc
kubectl -n orders-dev rollout status deployment/orders-demo
kubectl -n orders-dev describe deployment orders-demo
kubectl -n orders-dev get events --sort-by=.metadata.creationTimestamp
kubectl kustomize deploy/apps/orders-demo/overlays/dev
~~~

Lệnh `kubectl get events` chỉ có dữ liệu theo retention/thời gian cluster; khi không thấy sự kiện cũ, xem logs/Argo history phù hợp. Không hiển thị Kubernetes Secrets nguyên văn trong minh chứng.

**Exit evidence:** GitOps commit, Argo sync revision/health, Pod image digest, API response JSON có release ID và timestamp test.

### 14.4. Chặng D — Staging và production promotion

1. Dùng **cùng image digest** đã qua dev, tạo PR đổi staging overlay.
2. Staging chạy contract tests, integration tests, basic load test, security check, observability và health metrics.
3. Chạy `terraform plan` trên production infra riêng (nếu infrastructure đổi), không gộp cùng quyền với GitOps promotion.
4. Tạo PR đổi production overlay, không build image mới, ghi diff của settings/ingress/replicas và migration plan nếu có.
5. Reviewer ký change approval; production Argo sync theo window/gate đã xác định.
6. Quan sát rollback budget: p95, 5xx, readiness, image digest, logging và business smoke tests.
7. Lưu biên bản phát hành với người duyệt và điểm revert.

Nếu lab không có production cluster, dùng **namespace staging/prod giả lập** trong sandbox có isolation rõ, hoặc chỉ mô phỏng PR/approval. **Không tuyên bố multi-cluster hoặc production-ready chỉ vì tạo ba namespace.**

### 14.5. Chặng E — Kiểm thử rollback và drift

1. Giữ `v1` đã xác minh và deploy `v2` hợp lệ.
2. Trong sandbox, tạo `v3-bad` lỗi có kiểm soát, ví dụ trả `readiness=false` chứ **không** xóa dữ liệu.
3. Tạo PR cập nhật dev/staging overlay tới digest `v3-bad`, quan sát Argo health Degraded/Progressing, Pod readiness và `kubectl describe`.
4. **Revert GitOps commit** về digest `v2`; Argo sync lại, kiểm tra ReplicaSet rollout và API business result.
5. Thử drift Kubernetes: thao tác tạm thời được phép trên dev, Argo OutOfSync/self-heal; ghi lại diff và đường khôi phục. Không làm trên cluster chung.
6. Thử Terraform drift chỉ với sandbox, thay một tag được phép ngoài Terraform hoặc mô phỏng plan, chạy `terraform plan`, rồi sửa **qua IaC** theo approval.
7. Kiểm tra state locking bằng hai thử nghiệm không phá hủy theo hướng dẫn của backend; không dùng `-lock=false` để "chạy cho nhanh".
8. Viết runbook nếu rollback không thể hoàn tất do RDS schema/state thay đổi; đề xuất **roll-forward/backup/PITR** thay vì revert app bừa.

**Exit evidence:** Trước/sau Argo health, Git revert commit, Pod/image status, business smoke/p95 và Terraform drift plan (đã che secrets).

## 15. Ma trận kiểm thử và các lỗi buộc phải phát hiện

| ID | Tình huống kiểm thử | Cách tạo/quan sát trong sandbox | Kết quả đúng |
| --- | --- | --- | --- |
| T01 | Terraform provider lockfile không commit | Review repo/CI | Chặn PR hoặc yêu cầu lockfile |
| T02 | Backend OSS không có Tablestore lock | Review backend config và lock behavior | Không cho hai applies đồng thời |
| T03 | Infra PR làm replace ACK/RDS | Terraform plan diff | Cảnh báo destructive changes, cần phê duyệt cấp cao |
| T04 | HCL fmt/validate fail | CI checks | Không apply |
| T05 | VPC/Pod CIDRs chồng lấn | Network validation | No-go, sửa thiết kế trước create |
| T06 | CI dùng AccessKey hardcoded | Secret/policy scanner | Chặn build, yêu cầu STS/OIDC/role |
| T07 | Registry image không tồn tại | Argo/Kubernetes Pod events | ImagePullBackOff, không khai Healthy |
| T08 | Pod chưa có ACR permissions | Pod events/registry logs | Fix role/helper/secret theo edition |
| T09 | Readiness URL sai | Pod conditions/events | Rollout không đạt, revert Git |
| T10 | CI build image tag trôi `latest` | Manifest/image review | Yêu cầu digest bất biến |
| T11 | Dev GitOps drift do `kubectl edit` | Argo diff | Reconcile từ Git hoặc break-glass có record |
| T12 | Prod overlay tự sync không có approval | Repo/Argo policy | Chặn promotion; sửa sync policy/quyền |
| T13 | HPA và Argo tranh replicas | Argo OutOfSync loop | Quy định owner scale, reconcile strategy |
| T14 | ConfigMap chứa password | Git secret scan | Chặn PR, chuyển KMS/secret ref |
| T15 | Kubernetes Service public không cần thiết | Policy scan/network inventory | Dùng ClusterIP, ingress public có approval |
| T16 | Argo Synced nhưng API trả 500 | Business smoke/metrics | Không ký nghiệm thu |
| T17 | v3 lỗi readiness | Dev/staging only | Revert Git, API hồi phục và có evidence |
| T18 | DB migration không backward-compatible | Schema/app compatibility tests | Không hứa rollback app đơn giản |
| T19 | Terraform state bị xóa/thay | OSS versioning/permissions drill | Có recovery procedure, không tự ghi state tay |
| T20 | Cluster xóa nhưng NAT/EIP/ALB còn | Billing/resource inventory | Cleanup theo owner, không báo dọn xong giả |
| T21 | Log/ARMS không thấy release marker | Observability check | Bổ sung tracking trước prod gate |
| T22 | Pipeline deploy trực tiếp Kubernetes mà bỏ qua Git | CI audit | Chuyển thay đổi sang PR GitOps |
| T23 | PR sửa Terraform SG thành mở toàn Internet | IaC policy + security review | Chặn ingress không được phép |
| T24 | Chỉ test ở một node nhưng ghi "HA" | Architecture review | Không đạt resilience criterion |
| T25 | GitOps controller mất quyền repo | Argo repo/secret alerts | Không force sync; sửa access theo policy |
| T26 | Môi trường thử thiếu quota/không có ACK One Fleet | Preflight | Chuyển mô phỏng/self-managed, ghi giới hạn |
| T27 | Cố xóa state bucket trong cùng apply | Terraform plan + lifecycle review | Chặn destructive state bootstrap action |
| T28 | Rollback sau khi ghi data ở DB mới | Business consistency review | Phải có migration/restore plan, không chỉ revert image |

Mỗi test phải có kết quả **pass/fail/not_executed**, bằng chứng có timestamp và người xác nhận. Các tình huống lỗi phải xảy ra **chỉ trên sandbox hoặc trong mô phỏng**, không cố ý gây hỏng dữ liệu production.

## 16. Troubleshooting theo từng chặng

### 16.1. Terraform `init/plan/apply` lỗi

| Lỗi | Nguồn thường gặp | Bước điều tra |
| --- | --- | --- |
| Provider download/version conflict | Version constraint, lockfile, proxy/TLS | Kiểm tra init logs, pinned version, network |
| Backend access denied | RAM policy, bucket ACL, OTS permissions | Xác minh role/session, state key/table, encryption |
| State locked | Job khác đang apply hoặc lock chưa giải phóng | Tìm lock holder, chờ/giải quyết theo runbook |
| Unsupported argument | Provider version đã remove/deprecate field | Mở đúng version docs, sửa module theo migration guide |
| CIDR/zone/quota invalid | Network planning/availability | Xem region, zone, instance types, VPC routes |
| Apply partially failed | API quota, role, dependency, service-linked role | Xem state/plan và API events; không xóa tay ngẫu nhiên |
| Plan muốn replace resource quan trọng | Field `ForceNew`, drift/rename | Review blast radius, backup/change gate |
| Terraform báo "No changes" nhưng app sai | Terraform không quản app manifests | Chuyển điều tra GitOps/ACK |

**Không chạy liên tiếp `terraform destroy` hay `terraform state rm` như cách chữa lỗi lạ.** `state rm` chỉ bỏ mapping khỏi state, không xóa cloud resource; có thể tạo orphan và rủi ro duplicate. Mọi state surgery phải có backup/owner và review.

### 16.2. CI/ACR lỗi

- Tests fail → không push artifact, ưu tiên sửa code/dependencies.
- Image build pass nhưng push denied → kiểm tra registry hostname, repo scope, RAM/ACR credentials, session expiry và network.
- ACR pull denied → phiên bản ACR, Kubernetes ServiceAccount/imagePullSecrets, helper compatibility, VPC ACL, cross-account permissions.
- Image vuln scan fail → không promote; sửa dependency/base image và build lại (digest mới).
- Sai architecture → image exec format error; kiểm tra image manifest architecture/worker node CPU.
- Private registry network không reachable → xem route/NAT/private endpoint/certificate, không đổi public repository như workaround mặc định.

### 16.3. Argo CD/ACK lỗi

~~~text
Argo Application status?
  OutOfSync
    -> compare Git desired and live, check mutating controllers/HPA
  Synced but Degraded
    -> describe Pod/Deployment, readiness, image, resources
  Repo connection error
    -> SSH/deploy key, TLS CA, URL, revision, RBAC
  PermissionDenied
    -> Argo AppProject / Kubernetes RBAC / cluster association
  ComparisonError
    -> invalid manifest, Kustomize/Helm render error, CRD missing
  Progressing forever
    -> PendingScheduling, ImagePullBackOff, CrashLoopBackOff,
       readiness failure, rollout strategy / node capacity
~~~

Dùng các lệnh đọc `kubectl get/describe/logs` theo namespace và role được phép. Khi truy cập incident, không tắt tự động `prune/self-heal` bừa bãi mà không ghi change ticket; nếu cần break-glass phải có thời hạn, owner và bước khôi phục Git source of truth.

## 17. Đánh giá resilience, chi phí và cleanup

### 17.1. Năng lực phải chứng minh trước khi gọi là production-ready

- **Availability:** Chạy nhiều nodes/zones, budget rollout, probes đúng, PDB, autoscaling và node drain test phù hợp.
- **Security:** Least privilege RAM/K8s RBAC, KMS secrets, private control plane, image scanning/signature, network policies, audit.
- **Recoverability:** Terraform state recovery, GitOps repo history, container digest retention, backup/PITR RDS/OSS và runbook phục hồi.
- **Observability:** SLS/ARMS/CloudMonitor, health/synthetic tests, alert owner và error budget; có ability correlate release ↔ incidents.
- **Operational control:** Plan review, drift policy, approvals, release freeze, separation of duties.
- **Data safety:** Zero-downtime app rollout **không** đồng nghĩa DB schema migration an toàn; dùng backward-compatible schema/backup và tách data cutover.
- **Scalability/cost:** Requests/limits, HPA, node pool scaling, ALB/NAT/EIP/CDT network fees và log retention nằm trong ngân sách.

### 17.2. Cost model của capstone

~~~text
lab_total_cost =
    ACK_cluster_management
  + ECS_worker_nodes_and_disks
  + NAT_EIP_ALB_and_outbound_transfer
  + ACR_storage_and_network
  + OSS_state_storage_and_requests
  + Tablestore_lock_instance_table_requests
  + optional_RDS_OSS_application_data
  + GitOps_hosting_or_ACK_One_ECI_SLB
  + logging_monitoring_backup
~~~

Đây là **mô hình thành phần**, không phải công thức giá chính thức. Các sản phẩm có thể có phí fixed/hour, request, GB, throughput, storage, license hoặc subscription. Tạo budget theo ngày/tuần, giám sát **resource ngoài Git** phát sinh bởi ACK/Ingress/NAT và tắt đúng scope.

### 17.3. Cleanup có kiểm soát

**Không chạy `terraform destroy` ngay khi hết phiên học nếu có tài nguyên chung hay state bucket dùng lại.** Thứ tự gợi ý:

1. Lưu bằng chứng không có secrets, xác minh owner và ứng dụng không chứa dữ liệu cần giữ.
2. Dừng promotion/pipelines theo quyền, disable Argo auto-sync nếu teardown theo kế hoạch.
3. Xóa Argo Applications/workloads trong scope sandbox theo finalizers/prune policy; bảo vệ PVC/data cần giữ.
4. Xem Service `LoadBalancer`, Ingress/ALB, EIP, NAT và volume/PV/PVC còn liên kết; dọn theo owner và dependency.
5. Chạy Terraform plan cho hạ tầng sandbox với destructive diff, phê duyệt rồi mới `destroy` theo change policy; **không** xóa remote-state bucket hoặc lock table đang dùng bởi environments khác.
6. Xác nhận ACK node pool/cluster/managed add-ons, ACR image retention và resources được tạo tự động đã được gỡ theo đúng quy tắc.
7. Nếu ACK One Fleet GitOps được bật cho lab, thực hiện disable theo docs **sau khi xóa Applications**, review ECI/SLB còn phí.
8. Giữ Terraform state/version/approval logs theo retention trước khi quyết định xóa bootstrap state resources.
9. Kiểm tra Bills/Expenses and Costs sau độ trễ phù hợp; tránh nói phí bằng 0 chỉ vì console chưa có hóa đơn ngay.

### 17.4. Biên bản cleanup minh họa

~~~yaml
cleanup_id: CAPSTONE-DEV-20261129
environment: sandbox
owner_team: platform-learning
scope:
  - orders-demo-dev
  - capstone-dev-ack
  - capstone-dev-vpc
status: pending
requires_approval:
  - cluster_destroy_plan_review
  - remote_state_retention_decision
  - release_evidence_archived
verify:
  - no_orphan_load_balancers
  - no_orphan_eip_or_nat
  - no_unauthorized_state_deletion
  - no_leftover_registry_credentials
  - billing_check_after_settlement_delay
~~~

Mẫu YAML không phải Terraform hay Alibaba Cloud API. Người học phải thay `pending` thành kết quả thực dựa trên chứng cứ, không tự điền `completed` khi chưa kiểm tra.

## 18. Tiêu chí nghiệm thu và thang điểm

### 18.1. Rubric 100 điểm

| Nhóm | Điểm | Đạt khi |
| --- | ---: | --- |
| Thiết kế hệ thống, owner boundaries, ADR | 10 | Sơ đồ có Terraform/CI/ACR/GitOps/ACK và trách nhiệm rõ |
| Terraform modules/state/locking | 18 | fmt/validate/plan; OSS remote state + Tablestore lock, IAM phù hợp |
| VPC/ACK/ACR infrastructure | 12 | Network/CIDR/quota/ACK node pool/ACR config đúng, cost review |
| CI build/test/image provenance | 12 | Tests pass, SBOM/scan, immutable digest, push đúng ACR |
| GitOps manifests/Argo reconciliation | 16 | Kustomize render, Application Synced + Healthy, deploy từ Git |
| Promotion/approval/rollback | 12 | Dev → staging → prod policy, revert Git, không duplicate image build |
| Bảo mật và policy | 8 | Least privilege, no plaintext secret, private endpoints/policies |
| SLO/observability/troubleshooting | 7 | Metrics/logs/traces, negative test và incident evidence |
| Chi phí, cleanup và báo cáo | 5 | Budget, resource inventory, teardown plan, honest execution status |
| **Tổng** | **100** | |

Gợi ý mức đạt: **85–100** nếu hoàn chỉnh và được kiểm chứng trên sandbox, **70–84** nếu còn hạn chế vừa phải, dưới **70** cần bổ sung. Điểm này là **rubric của bài học**, không phải một chứng chỉ hay yêu cầu của Alibaba Cloud.

### 18.2. Điều kiện "không đạt" bất kể tổng điểm

- Đẩy credential/personal data thật vào Git, image, Terraform state/log công khai.
- `terraform apply/destroy` trên tài khoản/tài nguyên không được phép hoặc xóa resource chung.
- Production deploy trực tiếp bằng `kubectl` nhưng nói rằng tuân thủ GitOps với audit qua PR.
- Tuyên bố đã triển khai/đã rollback/đã kiểm thử HA khi không có bằng chứng thực hiện.
- Không có phương án rollback khi GitOps desired state khiến app không phục vụ được.
- Để RDS/database public không cần thiết hoặc dùng role full admin cho toàn bộ pipeline.
- Tuyên bố Git revert có thể tự rollback dữ liệu giao dịch hay hạ tầng đã bị xóa.
- Image được triển khai bằng tag `latest` trôi nhưng không biết digest chạy thật.

### 18.3. Checklist nộp bài

~~~text
[ ] Architecture diagram và ADR về Terraform ↔ GitOps ownership
[ ] Terraform modules/envs, lockfile và backend architecture
[ ] Resource inventory, region, zone, CIDR, tags và cost estimate
[ ] Terraform fmt/validate/plan evidence, reviewer + approval
[ ] Backend OSS state/Tablestore lock/recovery evidence hoặc not_executed
[ ] Java app tests, Dockerfile, image digest, security/SBOM evidence
[ ] GitOps base/overlays, manifest render và Argo Application
[ ] Dev sync status, Pod readiness, image digest, smoke API result
[ ] Staging/prod promotion PR/release evidence hoặc simulation status
[ ] Failure experiment + Git revert/rollback + SLO recovery proof
[ ] RAM/K8s RBAC/KMS/registry access policy review
[ ] Monitoring, alert, incident and drift runbooks
[ ] Cost/cleanup plan, list of remaining resources and owners
[ ] Distinguish actual execution from simulated/not_executed
~~~

## 19. Lộ trình mở rộng sau bài capstone

1. **Tách nhiều accounts/environments:** Resource Directory, RAM cross-account roles, tách OSS backend và GitOps AppProjects, audit xuyên account.
2. **GitOps multi-cluster:** Dùng ACK One Fleet managed Argo CD và ApplicationSet, triển khai policy khác nhau cho staging/prod, đánh giá ECI/SLB cost.
3. **Canary/progressive delivery:** Phân phối 5% → 25% → 100% traffic qua ALB/Ingress hoặc tooling Argo Rollouts phù hợp, dùng metrics-based promotion và rollback.
4. **Database migration an toàn:** RDS/PITR, Flyway/Liquibase schema expand–migrate–contract và release ordering; tránh phá ứng dụng phiên bản cũ.
5. **Cloud-native IAM:** RRSA cho Pod truy cập OSS/KMS, OIDC của CI runner, secret rotation không downtime.
6. **Terraform policy-as-code:** Cấm public endpoints/SSH unrestricted, enforce encryption/tags/cost budgets, plan attestation và review destructive actions.
7. **Disaster recovery:** Thử phục hồi OSS state từ versioning, tạo lại ACK từ Terraform, deploy app từ Git + ACR digest, backup/restore DB và xác minh RTO/RPO.
8. **FinOps:** Tối ưu node pools/spot workload phù hợp, image pull traffic, log retention, managed GitOps vs self-managed cost và cloud egress.
9. **Governance:** Tách modules/platform APIs với application APIs, sử dụng service catalog, GitOps drift dashboard và owner sign-offs.
10. **Supply-chain security:** Sign artifacts, verify admission policy, SBOM provenance, immutable base images, periodic dependency updates.

**Thành công cuối cùng:** Một người khác có đủ quyền và tài liệu có thể dựng **môi trường sandbox tương đương**, kiểm chứng source commit → image digest → GitOps desired state → ACK live state, phát hành có kiểm soát và **phục hồi sau lỗi**, mà không cần hỏi ai đã gõ lệnh thủ công nào trên cluster.

## 20. Tài liệu tham khảo chính thức

Tài liệu thay đổi theo region, provider version, ACK/ACR edition, quota và thời điểm. Những link sau là nguồn đối chiếu khi thực hành:

- [Terraform — Using the Alibaba Cloud provider](https://www.alibabacloud.com/help/en/terraform/how-to-use-terraform-provider/): quy trình write/plan/apply và provider basics.
- [Terraform — Authentication methods](https://www.alibabacloud.com/help/en/terraform/terraform-authentication): STS, RAM role, OIDC, shared profile và tránh AccessKey hardcoded.
- [Terraform — Alibaba Cloud OSS backend](https://www.alibabacloud.com/help/en/terraform/five-minute-introduction-to-alibaba-cloud-terraform-oss-backend): OSS state, Tablestore lock và backend setup.
- [HashiCorp Terraform — OSS backend reference](https://developer.hashicorp.com/terraform/language/backend/oss): các tham số backend và lock table `LockID`.
- [Terraform Registry — alicloud provider resources](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources): đối chiếu schema và version.
- [Terraform Registry — Managed Kubernetes](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/cs_managed_kubernetes): tạo ACK managed cluster.
- [Terraform Registry — ACK node pool](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/cs_kubernetes_node_pool): quản lý node pools, desired size, security và disk.
- [Alibaba Cloud — Create ACK managed cluster using Terraform](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/developer-reference/use-terraform-to-create-an-ack-managed-cluster): Terraform cluster, network và node pool theo tài liệu chính thức.
- [ACK — Get started](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/getting-started/guidelines): quyền RAM/RBAC, cluster và ứng dụng.
- [ACK One — GitOps overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/gitops-overview): Argo CD managed và Fleet topology.
- [ACK One — Getting started with GitOps](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/work-with-gitops): enable/associate clusters, Git repo, Application, billing.
- [ACK One — GitOps best practices](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/best-practice-overview): ACR + GitOps CI/CD và promotion/rollback.
- [ACK One — Deploy applications using GitOps](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/deploy-an-application-using-ack-one-gitops): UI/CLI deployment, update và rollback.
- [ACR — Product overview and editions](https://www.alibabacloud.com/help/en/acr/product-overview/what-is-container-registry): Personal/Enterprise features và phạm vi.
- [ACK — ACR credential-free pulls](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/non-secret-pulling-container-image): điều kiện theo ACR edition/account.
- [ACK — Use KMS to encrypt Kubernetes Secrets](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/use-kms-to-encrypt-kubernetes-secrets-2): encryption-at-rest và phân quyền.
- [KMS — Integrate secrets with ACK](https://www.alibabacloud.com/help/en/kms/key-management-service/integrate-kms-secrets-into-ack): `ack-secret-manager` và secret syncing.
- [Argo CD — Core concepts](https://argo-cd.readthedocs.io/en/stable/core_concepts/): Application, sync, health, diff và reconciliation.
- [Kubernetes — Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/): base/overlays và manifest rendering.
- [Kubernetes — Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rollout/rollback và availability.
- [Kubernetes — Configure liveness, readiness, startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): health checks và khởi động.


