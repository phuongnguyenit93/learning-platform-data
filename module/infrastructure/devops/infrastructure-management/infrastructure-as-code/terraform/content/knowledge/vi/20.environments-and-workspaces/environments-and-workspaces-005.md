# So sánh tệp biến, workspace và tài khoản riêng theo yêu cầu cô lập

Terraform có nhiều cách tổ chức cấu hình cho development, staging và production. Có thể dùng các tệp biến khác nhau, tạo workspace riêng trong cùng backend hoặc triển khai từng môi trường trong tài khoản cloud riêng. Ba cách này giải quyết những nhu cầu khác nhau: tệp biến thay đổi tham số, workspace tách state, còn tài khoản riêng tạo ranh giới về danh tính, quyền truy cập và phạm vi ảnh hưởng trên nền tảng.

Khi chọn mô hình, cần xác định muốn cô lập điều gì: giá trị cấu hình, state, credential, quyền apply, chi phí, mạng hay rủi ro khi có thao tác sai. Không nên xem việc đổi file tfvars hoặc workspace là tương đương với việc tách tài khoản và quyền truy cập.

## 1. Phân biệt cấu hình, state và ranh giới tài khoản

Một môi trường Terraform có ít nhất ba lớp cần xem xét:

- **Cấu hình mong muốn:** resource, module, biến đầu vào và các giá trị được truyền khi chạy Terraform.
- **State và backend:** nơi Terraform lưu ánh xạ giữa resource address với đối tượng thực tế.
- **Danh tính và phạm vi cloud:** credential, account/subscription/project, region, IAM policy và quyền mà provider dùng để gọi API.

Tệp biến chủ yếu điều chỉnh lớp cấu hình. Workspace tạo một state riêng trong cùng cấu hình/backend. Tài khoản cloud riêng tạo ranh giới quyền và phạm vi tài nguyên ở tầng nền tảng; để có ranh giới quản lý đầy đủ, thường kết hợp với root module, backend key và danh tính triển khai riêng.

| Cách tổ chức | Cô lập tham số | Cô lập state | Cô lập credential/quyền cloud | Phù hợp với |
|---|---|---|---|---|
| Nhiều tệp tfvars | Có | Không tự động | Không | Cùng một cấu trúc, khác giá trị đầu vào |
| Nhiều workspace | Có thể kết hợp với tfvars | Có, mỗi workspace có state riêng | Không tự động | Nhiều bản triển khai cùng cấu hình và cùng mô hình quyền |
| Tài khoản/subscription/project riêng | Có thể | Không tự động; cần backend/state riêng nếu muốn | Có, theo IAM và danh tính riêng | Cần ranh giới bảo mật, billing và blast radius |
| Root module và backend riêng | Có | Có | Có thể tách riêng | Môi trường có vòng đời, quyền và cấu trúc khác nhau |

Các cách này có thể kết hợp. Ví dụ, mỗi account có root module và state riêng, trong mỗi root module lại dùng tệp tfvars để chọn kích thước máy hoặc số lượng subnet.

## 2. Dùng tệp biến khi chỉ khác tham số

Khi development, staging và production dùng cùng một cấu trúc hạ tầng nhưng khác AMI, instance size, CIDR hoặc tag, tệp biến là lựa chọn đơn giản.

Khai báo biến trong cấu hình:

~~~hcl
variable "environment" {
  type        = string
  description = "Tên môi trường triển khai"
}

variable "ami_id" {
  type        = string
  description = "AMI ID dùng để tạo máy chủ ứng dụng"
}

variable "instance_type" {
  type        = string
  description = "Loại máy chủ ứng dụng"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Environment = var.environment
  }
}
~~~

Tạo tệp biến riêng cho từng môi trường:

~~~hcl
# dev.tfvars
environment      = "development"
ami_id           = "ami-0123456789abcdef0"
instance_type    = "t3.micro"
~~~

~~~hcl
# prod.tfvars
environment      = "production"
ami_id           = "ami-0abcdef1234567890"
instance_type    = "m6i.large"
~~~

Chạy plan với tệp tương ứng:

~~~bash
terraform plan -var-file="dev.tfvars"
terraform plan -var-file="prod.tfvars"
~~~

Terraform tự nạp một số tệp biến theo quy ước, như terraform.tfvars và các tệp *.auto.tfvars. Với tệp có tên riêng như dev.tfvars hoặc prod.tfvars, cần truyền rõ bằng -var-file. Việc chọn tệp biến không tự tạo state riêng: nếu hai lệnh dùng cùng backend key và workspace, chúng vẫn tác động cùng state.

Tệp biến phù hợp để quản lý giá trị không bí mật trong version control. Với password, token hoặc secret, hãy lấy từ secret manager hoặc cơ chế environment/identity được kiểm soát; không commit bí mật vào tfvars. Gắn nhãn sensitive cho biến giúp hạn chế hiển thị ở một số đầu ra, nhưng không mã hóa nội dung state.

## 3. Giới hạn của tệp biến

Hai lần chạy cùng root module với hai tệp biến có thể tạo ra hai cấu hình mong muốn khác nhau, nhưng Terraform vẫn cần biết chúng thuộc state nào. Nếu không tách backend key hoặc workspace, lần chạy thứ hai có thể cập nhật hoặc thay thế tài nguyên của lần chạy thứ nhất.

Ví dụ nguy hiểm:

~~~bash
terraform apply -var-file="dev.tfvars"
terraform apply -var-file="prod.tfvars"
~~~

Nếu cả hai lệnh chạy trong cùng root module, backend key và workspace, lệnh thứ hai không tạo ra một môi trường production độc lập. Nó yêu cầu Terraform thay đổi state hiện tại để khớp giá trị production; có thể đề xuất thay thế VPC, instance hoặc database của môi trường development.

Trước khi dùng tệp biến cho nhiều môi trường, hãy xác định cách phân tách state và kiểm tra plan. Nếu môi trường cần quyền apply, credential hoặc vòng đời riêng, cần thêm ranh giới ở backend/root module/tài khoản.

## 4. Workspace tạo nhiều state cho cùng cấu hình

Terraform CLI workspace cho phép một working directory và một cấu hình dùng nhiều state độc lập trong cùng backend. Mỗi workspace có một state riêng, nên cùng resource address trong hai workspace đại diện cho hai instance quản lý khác nhau.

Các lệnh thường dùng:

~~~bash
terraform workspace list
terraform workspace show
terraform workspace new development
terraform workspace select development
terraform workspace select default
terraform workspace delete development
~~~

Workspace mặc định tên là default. Nó được tạo tự động và không thể xóa. Các workspace khác cần được chọn rõ trước khi chạy plan/apply.

Không thể xóa workspace đang được chọn. Trước khi xóa development, cần chuyển sang workspace khác như default. Ngoài ra, không xóa workspace còn quản lý tài nguyên nếu chưa có kế hoạch destroy hoặc chuyển giao state. Lệnh workspace delete được thiết kế để từ chối xóa workspace còn resource được quản lý, trừ khi dùng tùy chọn ép buộc; không dùng ép buộc như cách dọn dẹp thông thường.

Có thể sử dụng tên workspace trong biểu thức Terraform:

~~~hcl
locals {
  environment = terraform.workspace
}

resource "aws_s3_bucket" "logs" {
  bucket = format("company-app-logs-%s", terraform.workspace)

  tags = {
    Environment = local.environment
  }
}
~~~

Ví dụ minh họa cách đọc tên workspace. Trong cấu hình thực tế, tên bucket phải duy nhất theo quy tắc của dịch vụ và nên được tạo từ quy ước đặt tên đã kiểm tra. Không nên dựa duy nhất vào workspace name để chọn account hoặc credential.

## 5. Workspace không phải ranh giới bảo mật

Workspace tách state nhưng không tự tách:

- Provider credentials và quyền IAM.
- Backend credentials và quyền đọc state.
- Quyền của người dùng được phép chạy apply.
- Provider configuration, source code và module.
- Mạng, quota, billing hoặc policy của tài khoản cloud.

Nếu cùng một danh tính có thể truy cập mọi workspace trong backend và có quyền triển khai vào production, workspace name không ngăn được thao tác sai môi trường. Người dùng có quyền backend có thể chọn workspace khác; pipeline cũng có thể chọn nhầm workspace nếu biến cấu hình không được kiểm tra.

Workspace phù hợp khi các môi trường tương tự nhau, cùng nhóm vận hành, cùng mô hình xác thực và chỉ cần state riêng. Khi production cần quyền truy cập khác development hoặc có yêu cầu phê duyệt riêng, nên dùng backend/root module và danh tính triển khai tách biệt.

## 6. Workspace và tệp biến có thể kết hợp

Tệp biến và workspace không loại trừ nhau. Workspace chọn state; tệp biến chọn tham số cho lần chạy. Có thể dùng workspace để tách state và tệp biến để cung cấp cấu hình tương ứng:

~~~bash
terraform workspace select development
terraform plan -var-file="dev.tfvars"

terraform workspace select staging
terraform plan -var-file="staging.tfvars"
~~~

Điều quan trọng là phải bảo đảm cặp workspace/tệp biến luôn khớp. Nếu chọn workspace development nhưng truyền prod.tfvars, Terraform sẽ lập kế hoạch thay đổi state development theo thông số production.

Có thể thêm validation để phát hiện lựa chọn không nhất quán. Ví dụ:

~~~hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "environment phải là development, staging hoặc production."
  }
}

check "workspace_matches_environment" {
  assert {
    condition     = terraform.workspace == var.environment
    error_message = "Workspace hiện tại phải khớp với biến environment."
  }
}
~~~

Check block được đánh giá trong quá trình plan/apply và có thể tạo cảnh báo khi điều kiện không đúng theo ngữ cảnh. Với yêu cầu chặn tuyệt đối, nên thiết kế pipeline validation và approval phù hợp, không dựa duy nhất vào check warning.

Check block được hỗ trợ từ Terraform 1.5.0. Hãy xác minh phiên bản Terraform của runner trước khi dùng cấu trúc này trong module.

## 7. Tài khoản cloud riêng tạo ranh giới mạnh hơn

Nhiều tổ chức dùng account riêng cho development, staging và production. Tùy nền tảng, ranh giới này có thể là AWS account, Azure subscription hoặc Google Cloud project.

Tài khoản riêng có thể cung cấp:

- IAM boundary riêng, danh tính và role triển khai riêng.
- Billing, quota và budget riêng.
- Service control policy, Azure Policy hoặc Organization Policy riêng.
- Mạng, VPC/VNet, firewall và kết nối riêng.
- Audit log và quy trình phê duyệt riêng.
- Blast radius giới hạn hơn khi credential hoặc cấu hình bị lộ.

Tách account không tự tạo state riêng. Một root module có thể dùng provider alias để quản lý nhiều account trong cùng state. Nếu mục tiêu là cô lập cả quyền quản lý và dữ liệu state, nên kết hợp account riêng với root module, backend key/workspace và danh tính pipeline riêng.

## 8. Chọn provider credentials theo account

Provider configuration xác định danh tính gọi API cloud. Với AWS, có thể dùng assume role cho từng account:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"

  assume_role {
    role_arn = "arn:aws:iam::111122223333:role/TerraformDevelopment"
  }
}
~~~

Một root module khác cho production có thể dùng role riêng:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"

  assume_role {
    role_arn = "arn:aws:iam::444455556666:role/TerraformProduction"
  }
}
~~~

Trong mô hình tách root module, mỗi cấu hình chỉ cần provider role của account tương ứng. Danh tính pipeline phải được phép assume role; trust policy ở account đích phải tin cậy đúng principal; role đích chỉ nên có quyền cần thiết.

Nếu một root module cần triển khai nhiều account, có thể khai báo provider alias và truyền provider vào module. Tuy nhiên, alias chỉ chọn cấu hình provider; nó không tự phân tách state hoặc quyền của người có thể chạy Terraform.

## 9. Tách backend và state theo môi trường

Backend lưu state, độc lập với provider dùng để tạo tài nguyên. Với S3, có thể sử dụng key riêng cho mỗi root module/môi trường:

~~~hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "development/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
~~~

Root module production có thể dùng key riêng như production/network/terraform.tfstate và quyền backend được giới hạn phù hợp. Nếu dùng một root module cho nhiều workspace, backend sẽ ánh xạ mỗi workspace tới state riêng theo quy tắc của backend.

Backend configuration không thể tham chiếu biến input thông thường. Khi cần chọn cấu hình backend theo môi trường, có thể dùng partial backend configuration và truyền file khi khởi tạo:

~~~bash
terraform init -backend-config="backend-dev.hcl"
~~~

Ví dụ backend-dev.hcl chứa bucket, key, region và các thiết lập backend cần thiết. Không lưu credential bí mật trong file được commit; dùng environment hoặc cơ chế xác thực an toàn. Sau khi đổi backend, cần hiểu rõ khác biệt giữa reconfigure và migrate-state trước khi xác nhận.

Nếu dùng S3 native lockfile qua use_lockfile, cần Terraform 1.10.0 trở lên và quyền phù hợp trên state object cùng lockfile object.

Không dùng chung một backend key cho hai root module độc lập. Hai cấu hình cùng ghi một state có thể làm mất mapping hoặc khiến mỗi root module đề xuất xóa resource mà cấu hình còn lại tạo.

## 10. So sánh ba mô hình qua ví dụ

Giả sử tổ chức cần ba môi trường development, staging và production.

### Mô hình A: cùng state, chỉ đổi tfvars

~~~text
root/
  main.tf
  dev.tfvars
  prod.tfvars
  terraform.tfstate
~~~

Đây không phải mô hình ba môi trường độc lập. Hai bộ biến cùng tác động một state; apply lần sau có thể cập nhật hoặc thay thế hạ tầng của lần trước.

### Mô hình B: workspace riêng, cùng cấu hình

~~~text
root/
  main.tf
  dev.tfvars
  staging.tfvars
  prod.tfvars
  backend configuration
  workspace: development
  workspace: staging
  workspace: production
~~~

Mỗi workspace có state riêng, cùng sử dụng cấu hình và backend. Mô hình này phù hợp khi các môi trường tương tự, cùng nhóm vận hành và cùng mô hình quyền truy cập. Cần bảo đảm pipeline chọn đúng workspace và tệp biến.

### Mô hình C: root module, backend và account riêng

~~~text
environments/
  development/
    main.tf
    backend.hcl
    dev.tfvars
  staging/
    main.tf
    backend.hcl
    staging.tfvars
  production/
    main.tf
    backend.hcl
    prod.tfvars
~~~

Mỗi môi trường có thể dùng state key, provider role, account/subscription/project và quyền pipeline riêng. Có thể tái sử dụng child module chung để tránh lặp HCL, nhưng root module và state tách biệt. Đây thường là lựa chọn phù hợp khi production có yêu cầu bảo mật, approval và blast radius khác rõ rệt.

## 11. Quy trình chọn mô hình theo yêu cầu cô lập

Trước khi triển khai, hãy trả lời:

1. Các môi trường có cùng cấu trúc resource hay khác nhau đáng kể?
2. Có cần state độc lập để plan/apply một môi trường mà không tác động môi trường khác không?
3. Người được phép apply development có được phép apply production không?
4. Mỗi môi trường có cần credential, role hoặc policy khác nhau không?
5. Có yêu cầu billing, quota, network hoặc audit tách biệt không?
6. Một lỗi trong pipeline có thể tác động tới bao nhiêu môi trường?
7. Có cần chu kỳ phát hành và approval riêng không?

| Nhu cầu | Lựa chọn phù hợp |
|---|---|
| Chỉ khác số lượng, kích thước hoặc tag | Tệp tfvars |
| Cùng cấu hình, cần state riêng, cùng nhóm và quyền | Workspace kết hợp tệp biến |
| Cần state riêng và quyền truy cập riêng | Root module/backend riêng |
| Cần ranh giới IAM, billing, policy và blast radius | Tài khoản/subscription/project riêng |
| Môi trường production có vòng đời độc lập | Tài khoản và root module/state riêng |
| Nhiều môi trường dùng chung logic nhưng khác tham số | Child module dùng lại, root module riêng theo môi trường |

Không có một mô hình duy nhất phù hợp cho mọi tổ chức. Hãy chọn ranh giới nhỏ nhất đáp ứng được yêu cầu bảo mật và vận hành, đồng thời tránh tạo thêm state hoặc tài khoản nếu không có lợi ích rõ ràng.

## 12. Thiết kế pipeline để tránh chọn nhầm môi trường

Pipeline nên nhận biết rõ môi trường mục tiêu và ràng buộc các giá trị liên quan. Một luồng triển khai có thể:

1. Chọn root module hoặc working directory đúng.
2. Khởi tạo backend đúng với môi trường.
3. Xác minh workspace hiện tại hoặc backend key.
4. Xác minh account/subscription/project ID và danh tính provider.
5. Chọn đúng file tfvars.
6. Chạy plan và lưu plan artifact gắn với commit/môi trường.
7. Review hành động create, update, destroy và replacement.
8. Yêu cầu approval riêng cho production.
9. Apply đúng plan artifact bằng danh tính có quyền phù hợp.
10. Ghi log môi trường, workspace, account ID, backend và commit.

Không chỉ dựa vào tên job hoặc tên branch để xác định môi trường. Nên kiểm tra account identity và state destination trước khi apply. Nếu thông tin workspace, file biến và account không khớp, pipeline cần dừng trước thao tác ghi.

## 13. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Apply prod.tfvars làm thay đổi dev | Hai lần chạy dùng cùng state | Tách workspace hoặc backend key/root module |
| Chọn workspace sai | Pipeline giữ workspace từ lần chạy trước hoặc không kiểm tra | Chạy workspace show và xác minh trước plan/apply |
| Workspace riêng nhưng vẫn truy cập được production | Workspace không tách IAM hoặc backend permissions | Tách danh tính, quyền backend và account |
| Resource tạo nhầm account | Provider credentials/alias sai | Kiểm tra account ID và assume role trước apply |
| Backend đọc nhầm state | Key, prefix hoặc workspace mapping sai | Xác minh backend config và state path |
| Secret bị commit trong tfvars | Dùng tệp biến làm kho bí mật | Chuyển secret sang secret manager hoặc environment identity |
| Production bị ảnh hưởng bởi thay đổi dev | Cùng root/state hoặc cấu hình chọn nhầm biến | Tách state, thêm validation và pipeline approval |
| Quá nhiều workspace khó quản lý | Dùng workspace thay cho ranh giới ownership | Tách root module/account khi quyền và vòng đời khác nhau |

## 14. Thực hành tốt

Hãy dùng tệp biến để mô tả khác biệt tham số, workspace để tạo state riêng cho các bản triển khai tương tự trong cùng mô hình quyền và tài khoản riêng khi cần cô lập danh tính, policy, billing hoặc blast radius. Kết hợp root module/backend riêng khi mỗi môi trường cần vòng đời và quyền apply độc lập.

Đặt tên backend key và workspace rõ ràng, kiểm tra account identity trước apply, không lưu secret trong tfvars và luôn review plan. Tái sử dụng child module để giữ logic nhất quán, nhưng để root module của từng môi trường quyết định provider, backend, credential và input.

Việc chọn mô hình cô lập đúng giúp Terraform triển khai nhiều môi trường có kiểm soát. Tham số, state và danh tính là ba ranh giới riêng; khi mỗi ranh giới được thiết kế theo yêu cầu thực tế, nhóm có thể giảm nguy cơ thao tác nhầm, hạn chế phạm vi sự cố và duy trì quy trình phát hành rõ ràng.
