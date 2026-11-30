# Kiểm tra kế hoạch theo môi trường, tài khoản, vùng và phạm vi tài nguyên

## Mục tiêu

Một bản `terraform plan` có thể hợp lệ về cú pháp nhưng vẫn nguy hiểm nếu được tạo trong sai workspace, dùng nhầm backend, xác thực vào tài khoản cloud khác, triển khai ở sai region hoặc tác động đến nhiều tài nguyên hơn dự kiến. Trước khi phê duyệt, người review cần xác minh ngữ cảnh triển khai và phạm vi thay đổi, sau đó mới đánh giá từng hành động Terraform đề xuất.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Bài này tập trung vào cách xác nhận môi trường, cloud account, region và resource scope trước khi duyệt kế hoạch.

Sau khi hoàn thành, bạn có thể:

- Xác định root module, working directory, workspace và backend đang được dùng.
- Kiểm tra tài khoản cloud và role mà provider thực sự sử dụng.
- Xác nhận region và provider alias của từng nhóm tài nguyên.
- Kiểm tra file biến và các giá trị đầu vào theo môi trường.
- Đọc phạm vi tài nguyên, module address và hành động create/update/delete/replace trong plan.
- Nhận biết rủi ro khi dùng `-target` hoặc tái sử dụng saved plan không đúng ngữ cảnh.
- Thiết kế checklist review để plan được gắn với đúng commit, môi trường và approval.

## Vì sao phải kiểm tra ngữ cảnh trước khi đọc diff?

Terraform lấy thông tin từ nhiều thành phần độc lập. Workspace và backend xác định state được đọc; provider configuration xác định API, tài khoản và region mà resource được quản lý; input variables quyết định giá trị cấu hình; resource blocks và module calls xác định phạm vi tài nguyên.

Nếu một thành phần sai, cùng một cấu hình có thể tác động tới môi trường khác với dự định. Ví dụ, `prod.tfvars` có thể đúng nhưng AWS provider lại assume role vào tài khoản staging; hoặc provider đúng tài khoản nhưng backend trỏ tới state key của một hệ thống khác.

Hãy xác minh các lớp theo thứ tự:

| Lớp | Cần xác nhận | Câu hỏi review |
|---|---|---|
| Source và working directory | Repository, commit, root module, thư mục chạy | Plan được tạo từ đúng phiên bản cấu hình và đúng root module chưa? |
| Backend và workspace | Backend type, bucket/container, key/path, workspace | Terraform đang đọc đúng state của môi trường nào? |
| Input variables | File `.tfvars`, biến môi trường, tham số CLI | Các giá trị có đúng môi trường và đúng nguồn đã duyệt không? |
| Provider identity | Account, subscription/project, role, credential | Provider có quyền vào đúng tài khoản đích không? |
| Region/location | Region hoặc vùng triển khai của từng provider alias | Resource có được tạo ở đúng khu vực không? |
| Resource scope | Resource address, module, count/for_each key | Plan có chỉ tác động tới tài nguyên dự kiến không? |
| Saved plan và approval | Commit, state snapshot, artifact, người phê duyệt | Artifact có phải đúng plan đã được review không? |

Không nên chỉ nhìn dòng tổng kết `Plan: ...` rồi phê duyệt. Dòng đó không cho biết đầy đủ tài khoản, backend, region hoặc ý nghĩa của từng resource address.

## Xác nhận root module và working directory

Terraform đọc các file `.tf` trong thư mục hiện tại để tạo root module. Trước khi plan, xác nhận terminal hoặc CI job đang ở đúng thư mục dự án:

```shell
pwd
terraform version
git rev-parse HEAD
```

`pwd` cho biết thư mục làm việc, `terraform version` cho biết CLI đang chạy và `git rev-parse HEAD` xác định commit hiện tại trong repository Git. Các lệnh Git chỉ áp dụng nếu dự án được quản lý bằng Git. Khi review plan, cần đối chiếu commit với pull request hoặc change request được phê duyệt.

Nếu repository chứa nhiều root module, ví dụ `network/`, `database/` và `application/`, phải chạy plan từ đúng thư mục hoặc dùng đúng `-chdir` đã được pipeline quy định. Chạy nhầm root module có thể dẫn tới một plan hoàn toàn hợp lệ nhưng không liên quan tới yêu cầu thay đổi.

## Xác nhận workspace và backend

Workspace là một phạm vi state logic trong một backend. Kiểm tra workspace hiện tại:

```shell
terraform workspace show
terraform workspace list
```

Tên workspace giúp nhận biết state đang được sử dụng, nhưng workspace không phải ranh giới bảo mật và không tự chọn tài khoản cloud. Hai workspace có thể vẫn dùng cùng một provider credential; quyền truy cập và cách phân tách môi trường phải được thiết kế riêng.

Backend xác định nơi lưu state. Ví dụ cấu hình S3 backend:

```hcl
terraform {
  required_version = ">= 1.10.0"

  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "network/prod/terraform.tfstate"
    region       = "ap-southeast-1"
    use_lockfile = true
    encrypt      = true
  }
}
```

Khi review, kiểm tra backend type, bucket, key, region và workspace key được dùng cho môi trường đó. Với S3 backend, `key` xác định vị trí state; nếu dùng workspace khác `default`, backend tạo đường dẫn state riêng theo quy tắc workspace của backend. Cần biết chính xác state đang được đọc trước khi plan.

Thông tin xác thực backend có thể khác thông tin xác thực provider. Ví dụ, Terraform có thể đọc state từ một bucket trong tài khoản nền tảng, sau đó assume role vào tài khoản ứng dụng để tạo resource. Xác minh hai luồng quyền riêng biệt. Không in credential hoặc nội dung state vào log để chứng minh backend đang dùng.

Không dùng `terraform workspace select` hoặc đổi backend chỉ để làm cho plan khớp một ảnh chụp màn hình. Nếu cần chuyển môi trường, hãy xác định state đích, quyền truy cập và quy trình migration trước khi thay đổi.

## Xác nhận input variables theo môi trường

File biến cần phản ánh môi trường đang review. Ví dụ:

`prod.tfvars`:

```hcl
environment       = "prod"
aws_region        = "ap-southeast-1"
instance_count    = 3
deployment_role_arn = "arn:aws:iam::111122223333:role/terraform-deploy"
```

Khi tạo plan, chỉ rõ file biến:

```shell
terraform plan -var-file="prod.tfvars" -out="prod.tfplan"
```

Kiểm tra các giá trị quan trọng như environment, region, account/role identifier, CIDR, cluster name, replica count và resource naming prefix. Nếu cùng một biến có thể được gán từ `terraform.tfvars`, `*.auto.tfvars`, `TF_VAR_` hoặc `-var`, hãy xác định nguồn nào thắng theo quy tắc ưu tiên của Terraform. Tránh để một giá trị production bị ghi đè âm thầm bởi biến môi trường của runner.

Không đưa secret vào file biến được commit. Credential nên được cấp từ secret store hoặc workload identity. Nếu variable nhạy cảm được đánh dấu `sensitive`, giá trị vẫn có thể nằm trong state hoặc saved plan; artifact cần được bảo vệ.

## Xác nhận cloud account và role của provider

Một trong những lỗi nguy hiểm nhất là provider kết nối đúng dịch vụ nhưng sai tài khoản. Có thể dùng data source của provider để hiển thị danh tính mà provider đang sử dụng trong plan:

```hcl
provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.deployment_role_arn
  }
}

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

output "review_aws_account_id" {
  description = "Account ID mà provider AWS đang sử dụng."
  value       = data.aws_caller_identity.current.account_id
}

output "review_aws_region" {
  description = "Region mà provider AWS đang sử dụng."
  value       = data.aws_region.current.name
}
```

Các output này đưa account ID và region do provider xác định vào dữ liệu plan để người review hoặc policy kiểm tra. Ở giao diện text, output thường được in khi có thay đổi; trong pipeline có thể kiểm tra `planned_values` của JSON plan nếu cần xác minh tự động cả những giá trị không đổi. `aws_caller_identity` phản ánh danh tính của credential mà provider AWS sử dụng; `aws_region` phản ánh region của provider configuration tương ứng. Đây là bằng chứng trực tiếp hơn việc chỉ nhìn biến `aws_region` hoặc một biến tên `account_id` do người dùng tự truyền.

AWS account ID trong ví dụ là giá trị minh họa. Trong thực tế, hãy so sánh với danh sách tài khoản đã được tổ chức phê duyệt. Không coi account ID trong file `.tfvars` là bằng chứng provider thực sự đã assume role vào tài khoản đó.

Có thể kiểm tra nhanh credential chain của AWS CLI bằng:

```shell
aws sts get-caller-identity
```

Lệnh này cho biết danh tính AWS CLI hiện tại. Tuy nhiên, kết quả chỉ chứng minh credential của AWS CLI, không nhất thiết là credential provider Terraform đang dùng nếu provider có `assume_role`, profile hoặc cấu hình riêng. Khi cần xác nhận provider identity, ưu tiên data source gắn với đúng provider configuration.

## Kiểm tra provider alias và nhiều tài khoản

Một root module có thể dùng nhiều provider configuration để quản lý tài nguyên ở nhiều region hoặc account. Mỗi alias cần được review độc lập:

```hcl
provider "aws" {
  alias  = "prod"
  region = "ap-southeast-1"

  assume_role {
    role_arn = var.prod_role_arn
  }
}

provider "aws" {
  alias  = "shared"
  region = "ap-southeast-2"

  assume_role {
    role_arn = var.shared_role_arn
  }
}

data "aws_caller_identity" "prod" {
  provider = aws.prod
}

data "aws_region" "prod" {
  provider = aws.prod
}

data "aws_caller_identity" "shared" {
  provider = aws.shared
}

data "aws_region" "shared" {
  provider = aws.shared
}
```

Resource có thể chỉ định provider alias:

```hcl
resource "aws_s3_bucket" "application_logs" {
  provider = aws.prod
  bucket   = var.application_logs_bucket_name
}
```

Khi gọi child module, truyền provider configuration phù hợp:

```hcl
module "shared_dns" {
  source = "./modules/dns"

  providers = {
    aws = aws.shared
  }
}
```

Khi review plan có nhiều provider alias, xác định từng resource thuộc provider nào, account nào và region nào. Không giả định mọi resource trong root module đều dùng provider mặc định. Nếu module cần nhiều alias, kiểm tra mapping trong `providers` và các `configuration_aliases` mà child module khai báo.

## Xác nhận region hoặc vùng triển khai

Region có thể được cấu hình ở provider block, được chọn qua alias hoặc nhận từ input variable. Hãy kiểm tra region thực tế của từng provider configuration, không chỉ kiểm tra một biến môi trường duy nhất.

Với AWS, data source `aws_region` có thể xác nhận region của provider gắn với data source. Với Azure hoặc Google Cloud, dùng data source/identity phù hợp của provider để xác minh subscription/project và location. Đối với resource có thuộc tính region/location riêng, hãy kiểm tra thuộc tính đó trong plan vì một số dịch vụ hỗ trợ chỉ định vùng ở cấp resource.

Một plan có thể chứa nhiều region nếu cấu hình dùng nhiều provider alias. Trong trường hợp đó, ghi rõ mapping resource → provider alias → account/project → region trong nội dung review. Nếu tổ chức chỉ cho phép một số region, hãy đối chiếu với policy và danh sách region được phê duyệt.

## Đọc phạm vi tài nguyên trong plan

Sau khi xác minh ngữ cảnh, xem tổng quan kế hoạch:

```shell
terraform plan -var-file="prod.tfvars" -out="prod.tfplan"
terraform show -no-color "prod.tfplan"
```

Đọc cả dòng tổng kết và từng resource address. Một số ký hiệu phổ biến:

| Ký hiệu | Hành động | Ý nghĩa khi review |
|---|---|---|
| `+` | Create | Tạo resource mới |
| `~` | Update in-place | Thay đổi thuộc tính trên resource hiện có |
| `-` | Destroy | Xóa resource |
| `-/+` | Destroy then create | Thay thế resource; có thể gây gián đoạn |
| `+/-` | Create then destroy | Tạo resource thay thế trước rồi mới xóa resource cũ nếu lifecycle và dependency cho phép |
| `<=` | Read data source | Đọc dữ liệu từ provider; không phải tạo resource quản lý |

Kiểm tra địa chỉ đầy đủ như `module.network.aws_subnet.private["app-a"]` hoặc `aws_instance.app[0]`. Địa chỉ cho biết module, resource type, resource name và key/index của instance. Đối chiếu với yêu cầu thay đổi để phát hiện resource ngoài phạm vi.

Hãy hỏi:

- Có đúng module và resource được yêu cầu không?
- Có resource nào bị destroy hoặc replace không? Lý do là gì?
- Số lượng instance tạo/xóa có khớp thay đổi mong muốn không?
- Có resource dùng provider alias hoặc region không đúng không?
- Có data source nào đọc nhầm tài khoản hoặc vùng không?
- Các thuộc tính nhạy cảm, network exposure, IAM policy, encryption và backup có thay đổi không?
- Những resource không liên quan có xuất hiện trong plan không? Nếu có, vì sao?

Dòng tổng kết `Plan: x to add, y to change, z to destroy` chỉ là bản tóm tắt. Một lần replace thường được tính vào cả add và destroy; cần đọc từng block để hiểu chính xác tác động và thứ tự lifecycle.

## Hiểu phạm vi module và resource address

Resource scope có thể trải qua nhiều module. Ví dụ:

```text
module.network.aws_vpc.this
module.network.aws_subnet.private["app-a"]
module.application.aws_instance.api[0]
module.database.aws_db_instance.primary
```

Khi change request chỉ yêu cầu thêm subnet cho ứng dụng, plan có thể hợp lý nếu tạo một subnet và cập nhật một output. Nếu plan đồng thời thay thế database hoặc xóa VPC, cần dừng review và tìm nguyên nhân.

Với resource dùng `count`, địa chỉ có index số như `[0]`, `[1]`. Với `for_each`, địa chỉ chứa key như `["app-a"]`. Thay đổi thứ tự list có thể ảnh hưởng địa chỉ dùng count; thay đổi key của for_each có thể được xem là xóa instance cũ và tạo instance mới nếu không có moved mapping. Khi thấy nhiều địa chỉ thay đổi, kiểm tra input collection và mapping trước khi phê duyệt.

## Cẩn trọng với `-target`

`-target` giới hạn plan vào một resource address và các phụ thuộc cần thiết. Nó được thiết kế cho một số tình huống phục hồi hoặc thao tác đặc biệt, không phải cách thông thường để làm plan nhỏ hơn:

```shell
terraform plan -target=aws_instance.app[0]
```

Một targeted plan có thể bỏ qua thay đổi ở phần còn lại của cấu hình. Vì vậy, nó không thể hiện đầy đủ toàn bộ trạng thái mong muốn của root module và không nên được dùng như bằng chứng rằng toàn bộ môi trường đã được review. Nếu có lý do vận hành bắt buộc phải target, ghi rõ lý do, resource address, phụ thuộc bị kéo theo và kế hoạch chạy một full plan sau đó.

Không nhầm `-target` với việc kiểm tra resource scope. Để review scope, hãy đọc toàn bộ plan và xác định những resource được đề xuất thay đổi; không cắt bỏ phần không mong muốn chỉ để kết quả trông gọn hơn.

## Saved plan phải gắn với đúng ngữ cảnh

Để người review và job apply dùng cùng một kế hoạch, tạo saved plan:

```shell
terraform plan -input=false -var-file="prod.tfvars" -out="prod.tfplan"
terraform show -no-color "prod.tfplan"
```

Artifact review nên được gắn với:

- Commit ID hoặc pull request đã tạo plan.
- Root module và working directory.
- Backend, state key và workspace.
- Environment và file biến đã dùng.
- Provider account/role và region.
- Thời điểm tạo plan và người/job tạo plan.
- Kết quả review, approval và người cho phép apply.

Sau khi được phê duyệt, apply đúng saved plan:

```shell
terraform apply -input=false "prod.tfplan"
```

Không tạo lại plan trong job apply rồi áp dụng một kết quả khác với artifact đã review. Nếu cấu hình, state hoặc ngữ cảnh môi trường thay đổi khiến saved plan không còn hợp lệ, tạo plan mới và review lại.

Saved plan có thể chứa giá trị nhạy cảm. Bảo vệ artifact bằng quyền truy cập, thời hạn lưu và kênh truyền phù hợp; không commit file plan hoặc đính kèm vào log công khai. Không chia sẻ raw JSON plan rộng rãi vì dữ liệu nhạy cảm có thể xuất hiện trong đó.

## Tự động hóa kiểm tra ngữ cảnh trong CI/CD

Pipeline có thể đưa một số giá trị review vào output để người phê duyệt nhìn thấy account và region mà provider thực sự sử dụng. Với kiểm tra tự động, pipeline có thể đọc `planned_values` từ JSON plan để xác minh các output này kể cả khi chúng không tạo ra thay đổi hiển thị trong text plan. Có thể kết hợp với policy-as-code để từ chối plan nếu account ID, region, workspace hoặc resource scope không thuộc danh sách được phép; cần bảo vệ JSON plan vì nó có thể chứa dữ liệu nhạy cảm.

Một pipeline production nên tách rõ các bước:

1. Checkout đúng commit và root module.
2. Chọn backend/workspace theo cấu hình môi trường đã kiểm soát.
3. Inject identity và file biến production từ nguồn đáng tin cậy.
4. Khởi tạo provider/module, validate và tạo saved plan.
5. Xác minh account, region, resource scope và hành động phá hủy/thay thế.
6. Publish artifact ở nơi bảo mật và chờ approval.
7. Apply đúng saved plan bằng identity được cấp quyền triển khai.
8. Ghi nhận kết quả, output và audit trail.

Không dùng một biến `ENV=prod` làm kiểm soát duy nhất. Cần đối chiếu đồng thời backend, workspace, provider identity, region và file biến; các lớp này độc lập và một lớp có thể cấu hình đúng trong khi lớp khác bị trỏ nhầm.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Plan production nhưng account ID là staging | Provider credential hoặc assume role sai | Dừng apply, kiểm tra role ARN và provider identity data source |
| File biến đúng nhưng resource ở sai region | Provider alias hoặc region override khác với biến dự kiến | Kiểm tra từng provider configuration và region data source |
| Workspace hiển thị đúng nhưng state sai | Backend key hoặc working directory trỏ tới state khác | Xác minh backend type, bucket/key/path và workspace mapping |
| Plan có nhiều resource ngoài yêu cầu | Input thay đổi, module dependency hoặc resource address bị dịch chuyển | Đọc toàn bộ diff, kiểm tra count/for_each keys và module inputs |
| Replace resource quan trọng | Thay đổi thuộc tính buộc thay thế hoặc địa chỉ instance đổi | Xác định nguyên nhân, downtime, backup và lifecycle trước approval |
| Targeted plan trông sạch nhưng full plan còn thay đổi | `-target` chỉ bao phủ một phần graph | Tạo full plan và review toàn bộ cấu hình |
| Apply báo saved plan không còn hợp lệ | State hoặc cấu hình thay đổi sau khi plan được tạo | Tạo plan mới, review và approval lại |
| AWS CLI identity khác Terraform provider | Provider dùng profile, assume role hoặc credential chain riêng | Xác minh bằng `aws_caller_identity` gắn với đúng provider config |

## Checklist trước khi phê duyệt plan

- [ ] Đúng repository, commit, root module và working directory.
- [ ] Đúng backend type, state key/path và workspace.
- [ ] Đúng file biến và các giá trị environment.
- [ ] Provider sử dụng đúng account/subscription/project và role.
- [ ] Mỗi provider alias sử dụng đúng region/location.
- [ ] Resource address và module scope nằm trong change request.
- [ ] Số lượng create/update/destroy/replace đã được giải thích.
- [ ] Không có destroy hoặc replacement ngoài dự kiến.
- [ ] Các thay đổi IAM, network, encryption, backup và dữ liệu đã được review.
- [ ] Không dùng `-target` để che phần thay đổi còn lại.
- [ ] Saved plan gắn với đúng commit, backend, workspace và môi trường.
- [ ] Artifact, state và log được bảo vệ; approval được ghi nhận.

## Bài tự kiểm tra

1. Vì sao kiểm tra file `prod.tfvars` chưa đủ để chứng minh plan đang nhắm tới production?
2. Workspace và backend khác nhau ở điểm nào? Workspace có phải ranh giới bảo mật không?
3. Data source nào của AWS provider giúp xác nhận account ID và region mà provider sử dụng?
4. Vì sao kết quả `aws sts get-caller-identity` có thể khác danh tính Terraform provider?
5. Khi plan có resource address ngoài phạm vi change request, bạn cần kiểm tra những gì?
6. Vì sao targeted plan không thay thế full plan trong review thông thường?
7. Những thông tin nào cần gắn với saved plan để bảo đảm artifact được apply đúng ngữ cảnh?

Bạn hoàn thành bài khi có thể kiểm tra độc lập backend/workspace, input variables, provider identity, region và resource scope; giải thích được từng hành động trong plan; và xác nhận saved plan được review gắn với đúng commit cùng môi trường trước khi apply.

Trong module Terraform, plan review là một điểm kiểm soát vận hành. Hãy xác minh ngữ cảnh trước, đọc phạm vi tài nguyên sau, rồi mới đánh giá tác động và phê duyệt. Quy trình này giảm nguy cơ một cấu hình hợp lệ vô tình thay đổi nhầm tài khoản, vùng hoặc tài nguyên đang phục vụ môi trường khác.
