# Điều tra lỗi xác thực, phân quyền, tài khoản và vùng triển khai

## 1. Vì sao cần tách các nhóm lỗi?

Terraform thường gọi nhiều hệ thống trong một lần chạy: cloud provider API, state backend, module registry, secret manager, Kubernetes API hoặc dịch vụ nội bộ. Một lỗi kết nối hay quyền truy cập có thể xuất hiện ở bước init, plan, refresh hoặc apply, nhưng nguyên nhân nằm ở các lớp khác nhau.

Khi điều tra, cần phân biệt ít nhất bốn câu hỏi:

1. **Xác thực (authentication):** hệ thống có xác định được danh tính đang gọi API không?
2. **Phân quyền (authorization):** danh tính đó có được phép thực hiện hành động trên tài nguyên không?
3. **Ngữ cảnh tài khoản (account context):** request có đang nhắm đúng account, subscription, project, tenant hoặc role không?
4. **Vùng và endpoint (region/endpoint):** request có đi tới đúng region, partition, cloud environment và API endpoint không?

Một credential hợp lệ vẫn có thể không có quyền. Một role có đủ quyền vẫn có thể được assume trong nhầm account. Một account đúng vẫn có thể gọi nhầm region hoặc endpoint. Nếu chỉ tăng quyền hoặc thay token ngay khi thấy lỗi, nhóm có thể che mất nguyên nhân và mở rộng blast radius.

Hãy phân loại lỗi trước, xác minh identity và target context, sau đó mới điều chỉnh credential, policy hoặc cấu hình provider.

## 2. Phân biệt authentication và authorization

**Authentication** xác minh caller là ai. Ví dụ: access key hợp lệ, OIDC token được trust, service principal đăng nhập thành công hoặc Kubernetes token được API server chấp nhận.

**Authorization** quyết định caller được làm gì. Ví dụ: role có quyền tạo volume, principal có quyền đọc resource group hoặc Kubernetes RoleBinding cho phép cập nhật Deployment trong namespace.

| Quan sát | Lớp có khả năng liên quan | Câu hỏi đầu tiên |
|---|---|---|
| Invalid credentials, invalid signature | Authentication | Credential source có đúng và còn hiệu lực không? |
| Expired token/session | Authentication/session | Token hết hạn hay refresh không hoạt động? |
| AccessDenied, Forbidden | Authorization | Principal và policy nào đang được áp dụng? |
| Resource not found ở account khác | Account context | Provider đang dùng đúng account/project chưa? |
| Endpoint/region unavailable | Region/endpoint | Provider đang gọi đúng region và partition không? |
| DNS timeout hoặc TLS error | Network/endpoint | Runner có phân giải và xác minh đúng endpoint không? |

HTTP status không phải lúc nào cũng đủ để kết luận. Một số API trả 404 để che sự tồn tại của tài nguyên mà caller không được phép xem. Hãy kết hợp response, provider diagnostic, identity hiện tại và audit log.

## 3. Vẽ credential chain trước khi thay đổi cấu hình

Provider có thể lấy credential từ nhiều nguồn: biến môi trường, profile, file cấu hình, workload identity, instance role, managed identity hoặc credential process. Thứ tự ưu tiên phụ thuộc SDK, provider và môi trường chạy.

Trước khi sửa, ghi lại:

- Provider alias nào phát sinh lỗi.
- Credential source dự kiến.
- Credential source thực tế trên runner.
- Identity/role cuối cùng sau khi assume role hoặc federation.
- Account/project/subscription đích.
- Region và endpoint.
- Job hoặc người đã khởi chạy Terraform.

Không in toàn bộ environment hoặc file credential để tìm key. Các thao tác đó có thể làm lộ secret vào log CI. Dùng lệnh identity của cloud CLI hoặc data source chỉ hiển thị định danh không nhạy cảm, và kiểm soát quyền đọc output.

## 4. Provider credentials và backend credentials là hai luồng riêng

Terraform khởi tạo backend bằng lệnh init. Backend xác thực để đọc/ghi state và thực hiện locking. Provider xác thực để gọi API quản lý resource.

Hai luồng này có thể dùng cùng credential chain nhưng không mặc nhiên giống nhau.

Ví dụ một cấu hình dùng AWS provider và S3 backend:

~~~hcl
terraform {
  backend "s3" {
    bucket = "company-tf-state"
    key    = "network/production.tfstate"
    region = "ap-southeast-1"
  }
}

provider "aws" {
  region = "ap-southeast-1"
}
~~~

Nếu init báo AccessDenied, kiểm tra quyền backend như đọc/ghi object, truy cập lock mechanism và KMS key. Nếu init thành công nhưng plan báo AccessDenied khi gọi EC2, kiểm tra provider identity và IAM permission cho API tương ứng.

Provider assume_role không tự động cấu hình quyền cho S3 backend. Backend cần credential và target riêng theo cơ chế backend hỗ trợ.

## 5. Xác minh danh tính thực tế trước khi plan/apply

Không nên suy luận identity từ tên profile, tên role trong biến hoặc tên job. Hãy xác minh principal thực sự được cloud nhận diện.

Ví dụ AWS data source:

~~~hcl
data "aws_caller_identity" "current" {}

data "aws_region" "current" {}

output "execution_identity" {
  value = {
    account_id = data.aws_caller_identity.current.account_id
    arn        = data.aws_caller_identity.current.arn
    region     = data.aws_region.current.name
  }
}
~~~

Output trên cung cấp account ID, ARN và region để kiểm tra ngữ cảnh. Không output access key, secret key, session token hoặc credential file.

Trong CI, có thể dùng cloud CLI identity command trước khi chạy Terraform, nhưng phải bảo đảm CLI và Terraform sử dụng cùng credential source. Nếu CLI dùng profile A còn provider lấy environment credential B, kết quả xác minh CLI không đại diện cho provider.

Nếu có nhiều provider alias, cần xác minh từng alias hoặc từng role/account đích.

## 6. Điều tra AWS authentication

AWS provider có thể nhận credential qua nhiều cơ chế, ví dụ:

- Environment variables.
- Shared credentials/configuration profile.
- IAM role gắn với compute.
- Web identity/OIDC.
- Assume role từ source identity.
- Credential process hoặc SDK chain.

Lỗi thường gặp:

- Access key ID không hợp lệ hoặc đã bị vô hiệu hóa.
- Secret key không khớp.
- Session token bị thiếu hoặc hết hạn.
- OIDC token có issuer/audience/subject không khớp trust policy.
- Runner lấy nhầm profile hoặc biến môi trường.
- Clock trên runner lệch làm chữ ký request không hợp lệ.
- Role assumption bị từ chối hoặc session không được refresh.

Không tạo key mới ngay khi thấy lỗi. Trước tiên xác minh Terraform đang dùng credential source nào, thời điểm hết hạn, role cuối cùng và CloudTrail event tương ứng.

## 7. AWS AssumeRole và chuỗi role

Một pipeline có thể bắt đầu từ OIDC role rồi assume một deployment role trong account đích.

Luồng khái quát:

~~~text
CI workload
  -> OIDC token
  -> source role
  -> sts:AssumeRole
  -> target role
  -> AWS provider API
~~~

Cần kiểm tra cả hai phía:

- Source principal có quyền gọi AssumeRole trên target role không?
- Trust policy của target role có tin cậy source principal không?
- External ID hoặc session tag có được yêu cầu không?
- Target role có policy cho resource/action cần thiết không?
- Session duration có nằm trong giới hạn không?
- SCP, permission boundary hoặc session policy có thu hẹp quyền không?

Ví dụ provider:

~~~hcl
provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn     = var.deployment_role_arn
    session_name = "terraform-deploy"
  }
}
~~~

Ví dụ này chỉ minh họa provider assume role. Credential nguồn vẫn phải được cung cấp bằng cơ chế phù hợp; target role phải có trust policy cho phép source identity.

## 8. Lỗi token hết hạn và refresh

Thông báo ExpiredToken hoặc tương đương thường xuất hiện khi session credential hết hạn trước khi Terraform hoàn tất.

Các nguyên nhân có thể gồm:

- Plan/apply chạy lâu hơn session duration.
- CI chỉ cấp token một lần và không refresh.
- Credential process bị lỗi hoặc không còn chạy.
- OIDC token có thời hạn ngắn nhưng job chờ approval quá lâu.
- Apply job tái sử dụng artifact nhưng không cấp credential mới.
- Runner giữ credential cache cũ.

Saved plan có thể được tạo ở job plan, nhưng apply job thường cần credential hợp lệ riêng tại thời điểm apply. Không lưu session token trong artifact để dùng lại sau approval.

Cách xử lý:

1. Kiểm tra thời điểm cấp và hết hạn credential.
2. Xác minh provider/SDK có hỗ trợ refresh cho credential source đó không.
3. Cấp credential mới trong apply job sau approval.
4. Chọn session duration phù hợp với thời gian job và giới hạn nền tảng.
5. Nếu apply thất bại giữa chừng, kiểm tra state và tài nguyên trước khi chạy lại.

Không giả định mọi loại credential đều tự refresh. Hãy kiểm tra behavior của SDK/provider và execution environment thực tế.

## 9. OIDC federation: kiểm tra issuer, audience và subject

Khi CI dùng OIDC, cloud identity provider xác minh token dựa trên claims. Ba thuộc tính thường quan trọng:

- **Issuer (iss):** hệ thống phát hành token.
- **Audience (aud):** dịch vụ mà token được cấp cho.
- **Subject (sub):** danh tính workload, repository, branch, environment hoặc workflow theo nền tảng.

Nếu một claim không khớp trust policy, AssumeRole hoặc federation có thể bị từ chối dù job đã xin được token.

Kiểm tra:

- Issuer URL đúng và đã đăng ký.
- Audience khớp giá trị cloud mong đợi.
- Subject đúng repository/ref/environment.
- Workflow event có nằm trong phạm vi tin cậy.
- Protected branch/environment được cấu hình.
- Token được cấp đúng job và không bị lộ vào log.

Không nới trust condition thành wildcard rộng chỉ để pipeline chạy qua. Hãy xác định claim thực tế từ tài liệu CI và policy, rồi giới hạn theo nguồn chạy cần thiết.

## 10. Điều tra Azure authentication

Azure provider có thể xác thực bằng service principal, managed identity, workload identity federation hoặc Azure CLI tùy môi trường và cấu hình provider.

Các câu hỏi cần xác minh:

- Tenant ID nào đang được dùng?
- Client/application ID nào đang xác thực?
- Credential hoặc federated identity có hợp lệ không?
- Subscription context nào được chọn?
- Principal có role assignment ở scope cần thiết không?
- Provider có đang dùng cloud environment đúng không?

Lỗi đăng nhập thường liên quan tenant, client ID, secret/certificate, federated credential hoặc token audience. Lỗi quyền thường liên quan role assignment, scope hoặc deny assignment.

Không nhầm Tenant ID với Subscription ID. Tenant là ranh giới danh tính; subscription là phạm vi tài nguyên và billing trong Azure.

## 11. Azure provider: xác minh tenant và subscription

Ví dụ cấu hình provider:

~~~hcl
provider "azurerm" {
  features {}

  tenant_id       = var.tenant_id
  subscription_id = var.subscription_id
}
~~~

Có thể dùng data source để xem context mà provider đang sử dụng:

~~~hcl
data "azurerm_client_config" "current" {}

output "azure_execution_context" {
  value = {
    tenant_id       = data.azurerm_client_config.current.tenant_id
    subscription_id = data.azurerm_client_config.current.subscription_id
    client_id       = data.azurerm_client_config.current.client_id
    object_id       = data.azurerm_client_config.current.object_id
  }
}
~~~

Các giá trị trên là định danh, không phải secret. Tuy vậy, chỉ hiển thị chúng trong nơi có quyền truy cập phù hợp vì account metadata có thể là thông tin nội bộ.

So sánh tenant/subscription thực tế với target environment đã được phê duyệt trước khi apply.

## 12. Azure RBAC và scope

Azure role assignment có thể được gán ở nhiều scope:

- Management group.
- Subscription.
- Resource group.
- Resource cụ thể.

Một principal có Contributor ở resource group A không mặc nhiên có quyền trên resource group B. Role assignment cũng có thể bị giới hạn bởi deny assignment, management policy hoặc quyền ở tầng cao hơn.

Khi gặp AuthorizationFailed, xác định:

1. Principal object ID thực tế.
2. Action bị từ chối.
3. Resource ID và scope.
4. Role assignment hiện có.
5. Deny assignment hoặc policy liên quan.
6. Thời điểm role assignment được tạo và thời gian propagation.

Không cấp Owner trên toàn subscription chỉ để khắc phục một lỗi tạo resource. Xác định action thiếu và cấp role/scope hẹp nhất đáp ứng nhu cầu.

## 13. Điều tra Google Cloud authentication

Google provider thường dùng Application Default Credentials (ADC), service account impersonation hoặc Workload Identity Federation.

Cần xác minh:

- Credential source đang được chọn.
- Principal cuối cùng sau impersonation.
- Project ID mục tiêu.
- Organization/folder/project hierarchy.
- API cần thiết đã được enable chưa.
- IAM role có scope đúng project/resource không.
- Quota project có được cấu hình đúng nếu cần.

Một lỗi authentication có thể do ADC lấy nhầm tài khoản local hoặc credential file không phù hợp với CI. Lỗi authorization có thể do service account thiếu IAM role, hoặc principal không có quyền impersonate service account đích.

Không đưa service account private key JSON vào repository hoặc artifact. Ưu tiên Workload Identity Federation hoặc cơ chế credential ngắn hạn.

## 14. Google Cloud project và impersonation

Ví dụ cấu hình provider:

~~~hcl
provider "google" {
  project = var.project_id
  region  = var.region
}
~~~

Nếu dùng service account impersonation, provider cần principal nguồn có quyền impersonate service account đích theo policy phù hợp.

Xác minh các giá trị:

- Project ID, không chỉ project display name.
- Project number nếu policy hoặc service yêu cầu.
- Service account email được impersonate.
- Principal nguồn.
- Role impersonation cần thiết.
- IAM permission trên tài nguyên đích.
- API enablement và quota project.

Project được chọn trong provider có thể khác project dùng cho quota hoặc credential. Kiểm tra rõ từng context khi API trả lỗi quota hoặc permission.

## 15. Phân biệt account context và quyền truy cập

Một lỗi “resource not found” có thể do:

- Resource thực sự không tồn tại.
- Provider đang ở account/subscription/project khác.
- Region không đúng.
- Resource ID hoặc name sai.
- Principal không được phép nhìn thấy resource.
- API endpoint hoặc cloud partition không đúng.

Đừng kết luận resource đã bị xóa chỉ từ một thông báo 404. Hãy xác minh caller identity, target account, region, resource ID và audit log.

Đối với môi trường nhiều account, nên ghi rõ target account/project/subscription trong pipeline metadata và output chẩn đoán. Có thể dùng policy để chặn apply nếu identity hoặc account không nằm trong allowlist.

## 16. Kiểm tra account guardrail trước khi apply

Có thể thêm precondition hoặc policy check để xác minh account mục tiêu. Ví dụ AWS:

~~~hcl
data "aws_caller_identity" "current" {}

variable "expected_account_id" {
  type = string
}

resource "aws_s3_bucket" "logs" {
  bucket = var.bucket_name

  lifecycle {
    precondition {
      condition     = data.aws_caller_identity.current.account_id == var.expected_account_id
      error_message = "AWS provider đang dùng sai account so với môi trường đã chọn."
    }
  }
}
~~~

Precondition giúp dừng resource operation khi account không đúng. Trong module thực tế, nên đặt guardrail ở vị trí phù hợp với resource scope hoặc policy layer để không lặp logic quá nhiều.

Một check trong HCL không thay thế bảo vệ IAM, trust policy hoặc CI environment. Kẻ có quyền sửa cấu hình vẫn có thể sửa expected account. Hãy kết hợp protected variables, review và organization policy.

## 17. Region và endpoint là một phần của target context

Region không chỉ là biến tiện lợi. Nó quyết định API endpoint, nơi resource được tạo, khả năng truy cập dịch vụ và một số giới hạn.

Các lỗi thường gặp:

- Provider dùng region mặc định từ environment thay vì biến module.
- Profile local chọn region khác CI.
- Provider alias trỏ tới region khác.
- Resource được tham chiếu ở region không đúng.
- Service chưa có mặt ở region được chọn.
- Endpoint riêng hoặc cloud partition không khớp.
- Region của snapshot, volume hoặc key không tương thích.

Hãy xác minh region thực tế của từng provider alias và so sánh với environment target. Đừng chỉ nhìn biến đầu vào; environment hoặc profile có thể ghi đè tùy credential/configuration chain.

## 18. AWS region, partition và endpoint

AWS có nhiều partition, ví dụ commercial, China và GovCloud. ARN và endpoint phụ thuộc partition. Một role ARN hoặc service endpoint hợp lệ trong partition này có thể không dùng được ở partition khác.

Ví dụ provider:

~~~hcl
provider "aws" {
  region = var.aws_region
}
~~~

Khi dùng endpoint override hoặc private endpoint, hãy kiểm tra:

- Region.
- Partition.
- Service endpoint.
- DNS resolution.
- TLS certificate.
- Proxy.
- VPC endpoint policy.
- IAM permission và resource policy.

Không cấu hình endpoint override để che lỗi DNS hoặc dùng sai region. Endpoint phải khớp cloud environment và dịch vụ thật.

## 19. Provider alias cho nhiều account hoặc region

Một root module có thể quản lý nhiều account/region. Provider alias làm rõ context:

~~~hcl
provider "aws" {
  alias  = "primary"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "backup"
  region = "ap-southeast-2"

  assume_role {
    role_arn = var.backup_role_arn
  }
}

resource "aws_s3_bucket" "primary_logs" {
  provider = aws.primary
  bucket   = var.primary_bucket_name
}

resource "aws_s3_bucket" "backup_logs" {
  provider = aws.backup
  bucket   = var.backup_bucket_name
}
~~~

Với alias, cần xác minh identity và region riêng cho từng provider. Không suy ra resource thuộc account nào chỉ từ tên resource address.

Child module cần khai báo provider requirements và nhận provider configuration phù hợp qua meta-argument providers. Nếu mapping alias sai, module có thể tạo resource trong account/region khác dự kiến.

## 20. Child module và provider mapping

Ví dụ gọi module với provider alias:

~~~hcl
module "regional_network" {
  source = "./modules/network"

  providers = {
    aws = aws.primary
  }

  vpc_cidr = var.vpc_cidr
}
~~~

Nếu module cần nhiều alias, khai báo configuration_aliases trong required_providers của child module và truyền từng alias từ caller theo đúng tên.

Lỗi provider configuration thường xuất hiện khi child module yêu cầu alias nhưng caller không truyền, hoặc module dùng default provider ngoài dự kiến.

Khi điều tra, đọc provider requirements của module đang chạy và xác định mapping thực tế. Không thêm provider block tùy tiện vào child module dùng chung nếu kiến trúc yêu cầu caller kiểm soát credential.

## 21. Lỗi 401, 403 và 404

Các mã thường gặp:

| Mã | Ý nghĩa phổ biến | Hướng điều tra |
|---|---|---|
| 401 Unauthorized | Credential thiếu, sai, hết hạn hoặc token không được chấp nhận | Xác minh credential source, issuer, audience, thời hạn |
| 403 Forbidden | Identity đã được nhận diện nhưng không có quyền hoặc bị policy chặn | Xác minh principal, action, resource scope, deny policy |
| 404 Not Found | Resource không tồn tại hoặc API che resource do quyền/context | Xác minh account, region, resource ID và quyền đọc |
| 429 Too Many Requests | Rate limit hoặc quota API | Kiểm tra throttling, retry và concurrency |
| 5xx | Lỗi dịch vụ hoặc endpoint | Kiểm tra service health, endpoint và retry có kiểm soát |

Một số provider chuyển lỗi API thành thông báo riêng. Dùng diagnostic đầy đủ nhưng đã lọc secret; kết hợp audit event để biết principal, action và resource thực tế.

Không thay 401 bằng cách cấp thêm IAM policy. Không thay 403 bằng cách tạo key mới nếu authentication đã thành công.

## 22. Lỗi AccessDenied và cách tìm policy gây từ chối

Một request có thể bị từ chối bởi nhiều lớp policy:

- Identity policy gắn với user/role/service account.
- Resource-based policy.
- Trust policy khi assume role.
- Permission boundary.
- Session policy.
- Organization policy hoặc service control policy.
- VPC endpoint policy.
- Key policy của KMS.
- Deny assignment hoặc policy ở nền tảng khác.

Policy allow ở một lớp không bảo đảm request được phép nếu có explicit deny hoặc một lớp kiểm soát khác chặn.

Quy trình:

1. Ghi lại action và resource bị từ chối.
2. Xác định principal thực tế.
3. Xác định account/project/subscription và scope.
4. Tìm audit event tương ứng.
5. Kiểm tra identity policy và resource policy.
6. Kiểm tra boundary, organization policy và endpoint policy.
7. Thay đổi policy hẹp nhất cần thiết.
8. Chạy lại plan và review tác động.

Không dùng quyền administrator tạm thời như cách chẩn đoán mặc định. Nếu cần break-glass, phải có approval, thời hạn, audit và thu hồi rõ ràng.

## 23. Lỗi region hoặc resource không tìm thấy

Nếu resource được tạo ở region A nhưng data source tìm ở region B, Terraform có thể báo không tìm thấy dù resource vẫn tồn tại.

Với nhiều provider alias, kiểm tra:

- Resource được tạo bởi alias nào.
- Data source dùng alias nào.
- Module nhận provider mapping nào.
- Region của resource và data source.
- Account của cả hai.
- Provider endpoint override.

Một resource address trong Terraform state không tự chỉ ra cloud region nếu provider context thay đổi. Không sửa state để giải quyết lỗi region trước khi xác minh remote object.

## 24. DNS, proxy và private endpoint

Lỗi authentication có thể bị nhầm với lỗi network. Ví dụ, runner gọi endpoint sai hoặc proxy trả response HTML/401 thay vì API response dự kiến.

Kiểm tra theo lớp:

1. DNS có phân giải hostname đúng không?
2. TCP/TLS có kết nối tới endpoint không?
3. Certificate chain và hostname có hợp lệ không?
4. Proxy có sửa request/header hoặc chặn endpoint không?
5. Private endpoint có đúng region/VPC/subnet không?
6. Token có được gửi tới đúng audience/service không?

Không tắt certificate verification hoặc bỏ qua proxy policy để “thử cho chạy”. Hãy sửa trust store, DNS, allowlist hoặc endpoint configuration theo kiến trúc.

## 25. Thời gian hệ thống và chữ ký request

Một số cơ chế xác thực ký request dựa trên timestamp. Nếu đồng hồ runner lệch nhiều, chữ ký có thể bị từ chối dù access key đúng.

Dấu hiệu:

- SignatureDoesNotMatch.
- Request timestamp nằm ngoài cửa sổ cho phép.
- Token “not yet valid” hoặc đã hết hạn.
- Lỗi chỉ xuất hiện trên một runner.

Kiểm tra đồng bộ thời gian của host/container và cấu hình NTP theo môi trường. Không chia sẻ log chứa Authorization header hoặc signed request URL vì chúng có thể chứa thông tin dùng để truy cập.

## 26. Provider configuration và biến môi trường

Biến môi trường có thể ảnh hưởng provider selection, credential source, region hoặc endpoint. Một runner tái sử dụng có thể còn biến từ job trước nếu không được cô lập đúng cách.

Các thực hành:

- Dùng runner ephemeral hoặc job isolation khi phù hợp.
- Khai báo region/account rõ ràng.
- Không dump toàn bộ environment.
- Xóa credential file tạm sau job theo policy.
- Không dùng cùng profile mặc định cho nhiều môi trường.
- Tránh để biến môi trường ghi đè cấu hình một cách khó nhận biết.
- Ghi metadata không nhạy cảm về identity và target context.

Khi lỗi chỉ xảy ra trên CI mà local chạy được, so sánh credential source, provider version, environment variables, runner image, DNS/proxy và target context. Không copy toàn bộ credential local lên CI.

## 27. Chẩn đoán trong Terraform plan/apply

Plan và apply có thể gọi API khác nhau. Plan thường refresh resource, truy vấn data source và tính thay đổi; apply còn gọi các API tạo, cập nhật hoặc xóa.

Vì vậy:

- Plan thành công không chứng minh apply role có quyền ghi.
- Apply bị 403 không nhất thiết có nghĩa plan role sai.
- Một data source có thể cần quyền đọc riêng.
- Refresh có thể thất bại trước khi Terraform hiển thị resource diff.
- Provider alias có thể dùng role khác nhau cho các resource.

Ghi rõ bước thất bại: init, refresh, data source, plan, create, update, delete hay state write. Từ đó khoanh vùng backend, provider và action.

Không bật debug log chứa request/response nhạy cảm trên pipeline công khai. Nếu cần diagnostic sâu, dùng runner hạn chế quyền, thời gian lưu ngắn và lọc token/header trước khi chia sẻ.

## 28. Quy trình điều tra theo thứ tự

Một runbook ngắn:

**Bước 1 — Xác định phạm vi**

- Workspace, run ID, commit và root module.
- Job và bước Terraform thất bại.
- Provider resource/data source liên quan.
- Environment và target account.

**Bước 2 — Xác minh identity**

- Credential source dự kiến và thực tế.
- Principal/role cuối cùng.
- Token/session còn hạn.
- Trust/federation condition.

**Bước 3 — Xác minh target context**

- Account/subscription/project.
- Tenant/organization.
- Region/partition/endpoint.
- Provider alias và child module mapping.

**Bước 4 — Phân loại lỗi**

- Authentication.
- Authorization.
- Account mismatch.
- Region/endpoint.
- Network/DNS/TLS.
- Quota/rate limit hoặc service error.

**Bước 5 — Kiểm tra policy/audit**

- Action và resource bị từ chối.
- Role assignment/identity policy.
- Resource policy, boundary và organization policy.
- Audit event.

**Bước 6 — Sửa tối thiểu và xác minh**

- Điều chỉnh đúng credential, context hoặc permission.
- Tạo plan mới nếu cấu hình hoặc identity thay đổi.
- Review plan.
- Chạy apply chỉ sau approval phù hợp.
- Ghi lại kết quả và nguyên nhân gốc.

## 29. Bảng triệu chứng và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
|---|---|---|
| InvalidClientTokenId | Access key sai hoặc đã bị thu hồi | Kiểm tra source và trạng thái credential |
| ExpiredToken | Session hết hạn | Kiểm tra thời hạn và refresh |
| AccessDenied khi AssumeRole | Source thiếu quyền hoặc trust policy sai | Kiểm tra hai phía role assumption |
| AccessDenied khi tạo resource | IAM action hoặc resource scope thiếu | Tìm action/resource trong audit |
| 401 từ Azure API | Tenant/client/federation không đúng | Xác minh tenant, client ID và audience |
| 403 từ Azure Resource Manager | RBAC scope hoặc deny assignment | Kiểm tra principal và role assignment |
| Google ADC lấy sai account | Credential chain ưu tiên nguồn khác | Xác minh ADC source và impersonation |
| Google permission denied | IAM role thiếu hoặc sai project | Kiểm tra project ID và policy |
| Resource not found | Sai account, region hoặc ID | Xác minh identity và target context |
| Endpoint timeout | DNS, route, proxy hoặc firewall | Kiểm tra từ chính runner |
| SignatureDoesNotMatch | Credential hoặc clock/request signing | Kiểm tra credential source và thời gian |
| Plan chạy được, apply bị từ chối | Apply cần write permission riêng | Kiểm tra apply identity và action |

## 30. Ví dụ kiểm tra target account bằng policy

Ngoài HCL precondition, tổ chức có thể dùng policy-as-code để chặn plan khi account/project không nằm trong danh sách cho phép.

Một policy nên kiểm tra:

- Provider configuration target.
- Resource account/project/subscription.
- Environment tag hoặc workspace mapping.
- Principal/role được dùng cho apply nếu metadata có sẵn.
- Region allowlist.
- Resource type và phạm vi thay đổi.

Policy chỉ có thể kiểm tra dữ liệu được cung cấp trong input. Không giả định mọi credential claim đều xuất hiện trong JSON plan. Với identity thực tế, cần lấy metadata từ runner/cloud audit hoặc một bước preflight đáng tin cậy.

Không đặt account allowlist chỉ trong biến do PR không tin cậy có thể tự sửa. Dùng protected environment variables, policy repository được bảo vệ hoặc organization-level guardrail.

## 31. Bảo vệ dữ liệu khi điều tra

Diagnostic output có thể chứa thông tin nhạy cảm. Trước khi lưu log hoặc gửi cho người khác, hãy loại bỏ:

- Access key, secret key và session token.
- Authorization header và signed URL.
- Client secret, private key và certificate private material.
- Nội dung credential file.
- Raw state hoặc saved plan.
- Secret value từ variable/data source.
- Endpoint nội bộ nếu policy yêu cầu hạn chế chia sẻ.

Nên lưu run ID, timestamp, principal ARN/object ID, account/project ID, region, action, resource ID và error code nếu các metadata đó được phép chia sẻ.

Không yêu cầu developer gửi token hoặc password vào ticket để chẩn đoán. Dùng audit log và identity metadata thay cho bí mật xác thực.

## 32. Những cách sửa dễ làm tình hình xấu hơn

| Cách xử lý sai | Rủi ro | Cách làm phù hợp |
|---|---|---|
| Cấp Administrator/Owner để hết 403 | Blast radius tăng mạnh | Tìm action và scope bị thiếu |
| Tạo static key mới ngay khi 401 | Che credential chain đang lấy nhầm nguồn | Xác minh principal và credential source |
| Tắt MFA hoặc federation condition | Hạ thấp trust boundary | Sửa claim hoặc trust mapping chính xác |
| Đổi region ngẫu nhiên | Resource có thể được tạo nhầm nơi | Xác minh target environment và provider alias |
| Bỏ endpoint TLS verification | Mở nguy cơ MITM | Sửa CA trust và endpoint |
| In toàn bộ environment | Lộ token và secret | In allowlist metadata không nhạy cảm |
| Sửa state để resource “xuất hiện” | Làm sai mapping và che nguyên nhân | Xác minh account/region rồi mới cân nhắc state operation |
| Retry apply cũ sau khi credential lỗi | State có thể đã thay đổi một phần | Kiểm tra state và tạo plan mới |
| Dùng một role cho mọi account | Khó giới hạn quyền và audit | Tách role theo environment/account |
| Cấp quyền backend quá rộng | Lộ state và dữ liệu nhạy cảm | Tách quyền state access theo key/workspace |

## 33. Checklist trước khi apply

**Authentication**

- Credential source có được xác định rõ không?
- Principal thực tế có khớp workload hoặc người chạy không?
- Token/session còn hiệu lực trong thời gian job không?
- OIDC issuer, audience và subject có khớp trust policy không?
- Có tránh lưu static key và in secret ra log không?

**Authorization**

- Role có action cần thiết cho resource không?
- Resource scope có hẹp đúng phạm vi không?
- Trust policy, resource policy, boundary và organization policy đã được kiểm tra chưa?
- Backend có quyền state/lock riêng phù hợp không?

**Account và region**

- Account/subscription/project/tenant có đúng môi trường không?
- Provider alias và child module mapping có chính xác không?
- Region/partition/endpoint có đúng không?
- Data source và resource có dùng cùng context mong đợi không?
- Có guardrail chặn apply vào account ngoài allowlist không?

**Vận hành**

- Đã biết bước nào thất bại và action/resource cụ thể chưa?
- Audit log có thể xác định principal và lý do từ chối không?
- Plan đã được tạo lại sau khi thay đổi context/policy chưa?
- Approval có gắn với đúng plan không?
- Có lưu run metadata mà không lưu credential không?

## 34. Ghi nhớ

Khi Terraform gặp lỗi xác thực, phân quyền, account hoặc region, hãy kiểm tra theo bốn lớp riêng: credential có xác thực được không, principal có quyền thực hiện action không, provider đang nhắm đúng account/project/subscription không, và request có đi tới đúng region/endpoint không. Provider credentials và backend credentials cũng cần được điều tra riêng.

Xác minh identity thực tế thay vì suy đoán từ profile hoặc tên role. Kiểm tra trust policy khi assume role/federation, policy và resource scope khi gặp 403, account context khi gặp 404, region/partition/endpoint khi resource không được tìm thấy hoặc API không khả dụng. Với nhiều provider alias, xác minh từng alias và mapping vào child module.

Sửa nguyên nhân hẹp nhất, bảo vệ credential và diagnostic output, tạo plan mới khi identity hoặc target context thay đổi, rồi review trước apply. Không cấp quyền quản trị rộng, tắt TLS/MFA hoặc sửa state để che lỗi. Một quy trình chẩn đoán tốt giúp khôi phục pipeline mà vẫn giữ được least privilege, đúng môi trường và khả năng audit.
