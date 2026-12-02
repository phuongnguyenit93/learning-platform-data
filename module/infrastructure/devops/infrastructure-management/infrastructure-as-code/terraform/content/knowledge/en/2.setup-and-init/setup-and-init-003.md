# Lựa chọn provider thực hành và chuẩn bị thông tin xác thực cần thiết

Khi làm việc với Terraform, provider là thành phần kết nối Terraform với API của một nền tảng hoặc dịch vụ. Provider cung cấp các resource để tạo và quản lý đối tượng, cùng các data source để đọc thông tin đang tồn tại. Chọn đúng provider và chuẩn bị đúng danh tính truy cập giúp cấu hình có thể khởi tạo, lập kế hoạch và triển khai trong một môi trường xác định.

Trong phạm vi quản lý hạ tầng bằng Terraform, cần phân biệt provider với backend. Provider thao tác với tài nguyên đích như mạng, máy ảo, DNS hoặc dịch vụ lưu trữ. Backend quyết định nơi Terraform lưu state và cách các lần chạy cùng truy cập state đó. Một dự án có thể dùng AWS provider nhưng lưu state ở một backend từ xa; hai cấu hình này giải quyết hai nhiệm vụ khác nhau.

## Mục tiêu

Sau bài học, người học có thể:

- Chọn provider dựa trên nền tảng thực hành, khả năng truy cập, tài liệu và yêu cầu phiên bản.
- Khai báo nguồn provider và ràng buộc phiên bản trong cấu hình Terraform.
- Chuẩn bị thông tin xác thực phù hợp cho môi trường cá nhân hoặc CI/CD.
- Xác minh danh tính và phạm vi tài khoản trước khi chạy `terraform plan`.
- Bảo vệ thông tin xác thực và state trong quá trình làm việc.

## 1. Xác định provider phù hợp

Mỗi provider có địa chỉ nguồn, nhà phát hành, tài liệu và tập resource/data source riêng. Ví dụ, provider AWS có địa chỉ `hashicorp/aws`; provider Azure Resource Manager có địa chỉ `hashicorp/azurerm`; provider Google Cloud có địa chỉ `hashicorp/google`. Địa chỉ nguồn đầy đủ thường có dạng `namespace/type` và giúp Terraform xác định plugin cần tải.

Trước khi chọn, hãy kiểm tra các yếu tố sau:

| Tiêu chí | Điều cần xác minh |
| --- | --- |
| Mục tiêu bài thực hành | Provider có quản lý được loại tài nguyên cần học hay không? |
| Môi trường | Người học có tài khoản, subscription hoặc project thử nghiệm và quyền truy cập phù hợp không? |
| Tài liệu | Có tài liệu chính thức cho cấu hình provider, resource, data source và xác thực không? |
| Nguồn phát hành | Namespace và nhà phát hành có đáng tin cậy, đúng với nền tảng dự định dùng không? |
| Phiên bản | Provider có tương thích với phiên bản Terraform và các module đang sử dụng không? |
| Chi phí và giới hạn | Tài nguyên thử nghiệm có thể phát sinh phí, quota hoặc giới hạn vùng nào? |
| Tính lặp lại | Có thể khóa phiên bản và tái tạo cùng môi trường trên máy khác hoặc trong CI không? |

Ưu tiên provider được nhà cung cấp nền tảng hoặc tổ chức có uy tín duy trì. Đọc trang tài liệu của đúng provider và đúng phiên bản trước khi sử dụng resource. Tên resource đôi khi giống nhau nhưng thuộc tính, hành vi thay thế tài nguyên và cách xác thực có thể khác nhau giữa các provider.

Nếu mục tiêu chỉ là luyện cú pháp hoặc kiểm tra một thay đổi nhỏ trên máy cá nhân, có thể chọn provider làm việc với tài nguyên cục bộ hoặc dữ liệu giả lập. Cách này tránh phải tạo tài khoản cloud và hạn chế chi phí, nhưng không thay thế được bài thực hành về quyền IAM, mạng hoặc vòng đời tài nguyên trên cloud. Khi học triển khai hạ tầng thực tế, hãy chọn nền tảng mà nhóm hoặc khóa học đang sử dụng và dùng một tài khoản thử nghiệm riêng.

Trong ví dụ tiếp theo, AWS được dùng để minh họa. Với Azure hoặc Google Cloud, quy trình vẫn tương tự: chọn provider chính xác, cố định phiên bản, chuẩn bị danh tính có quyền phù hợp, xác minh tài khoản đích rồi mới lập kế hoạch.

## 2. Khai báo provider và khóa phiên bản

Terraform khai báo provider cần thiết trong khối `terraform`, bên trong `required_providers`. Khối `provider` cấu hình cách provider kết nối tới nền tảng, chẳng hạn vùng triển khai hoặc profile xác thực.

Ví dụ cấu hình AWS:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

variable "aws_region" {
  description = "Vùng AWS dùng cho môi trường thực hành"
  type        = string
  default     = "ap-southeast-1"
}

variable "aws_profile" {
  description = "Tên profile AWS CLI đã được xác thực"
  type        = string
  default     = "terraform-lab"
}

provider "aws" {
  region  = var.aws_region
  profile = var.aws_profile
}
```

Trong ví dụ, `source` xác định provider cần tải. Ràng buộc `~> 6.0` cho phép các bản phát hành tương thích trong nhánh 6.x, đồng thời tránh tự động chuyển sang major version 7.x. Hãy chọn ràng buộc phù hợp với phiên bản được nhóm kiểm thử và tài liệu provider hỗ trợ; không sao chép máy móc con số phiên bản từ một dự án khác.

Khi chạy `terraform init`, Terraform tải provider thỏa mãn ràng buộc và tạo hoặc cập nhật `.terraform.lock.hcl` để ghi lại phiên bản đã chọn cùng thông tin kiểm tra gói. Nên đưa `.terraform.lock.hcl` vào hệ thống quản lý phiên bản để các máy và pipeline sử dụng cùng lựa chọn provider. Chỉ dùng `terraform init -upgrade` khi chủ động muốn cập nhật provider và đã sẵn sàng xem xét thay đổi do phiên bản mới tạo ra.

Các giá trị như vùng và tên profile không phải bí mật, nên có thể đặt trong biến cấu hình hoặc file biến phù hợp. Thông tin xác thực phải được cung cấp qua cơ chế xác thực của nền tảng hoặc kho bí mật, không ghi trực tiếp vào khối `provider`.

## 3. Chuẩn bị danh tính và quyền truy cập

Terraform thực hiện thao tác bằng danh tính mà provider sử dụng. Vì vậy, trước khi khởi tạo hoặc lập kế hoạch, hãy xác định rõ:

1. **Tài khoản đích:** account, subscription hoặc project nào sẽ nhận tài nguyên.
2. **Danh tính thực thi:** người dùng, role, service principal hoặc service account nào sẽ chạy Terraform.
3. **Quyền cần thiết:** danh tính có đủ quyền đọc trạng thái hiện tại và thực hiện các thao tác dự kiến hay không.
4. **Thời hạn thông tin xác thực:** thông tin có hết hạn không và cách làm mới là gì.
5. **Môi trường sử dụng:** máy cá nhân, máy chạy CI hay workload trên cloud cần cơ chế xác thực nào.

Áp dụng nguyên tắc quyền tối thiểu: chỉ cấp các quyền cần cho phạm vi bài thực hành, giới hạn trong tài khoản hoặc project thử nghiệm và tránh dùng tài khoản quản trị toàn quyền. Tách danh tính thực hành khỏi danh tính quản trị cá nhân để dễ kiểm soát và thu hồi quyền.

### AWS

Với máy cá nhân, AWS IAM Identity Center (SSO) thường thuận tiện hơn việc tạo access key dài hạn. Cấu hình một profile dành riêng cho bài thực hành:

```bash
aws configure sso --profile terraform-lab
aws sso login --profile terraform-lab
aws sts get-caller-identity --profile terraform-lab
```

Lệnh cuối trả về account và ARN của danh tính đang được dùng. Hãy kiểm tra kết quả đúng tài khoản thử nghiệm và đúng role trước khi chạy Terraform. Khối `provider "aws"` ở phần trước sử dụng profile `terraform-lab`; AWS SDK sẽ lấy thông tin phiên đăng nhập từ cấu hình AWS CLI.

Nếu môi trường đã thiết lập profile mặc định, có thể bỏ thuộc tính `profile` và dùng cơ chế phân giải thông tin xác thực tiêu chuẩn của AWS. Trong pipeline, ưu tiên danh tính ngắn hạn thông qua OIDC hoặc role được gán cho workload. Khi buộc phải dùng access key, lưu chúng trong secret store của hệ thống CI và cấp quyền tối thiểu; không đưa giá trị key vào mã nguồn.

### Azure

Trên máy cá nhân, có thể đăng nhập bằng Azure CLI và chọn đúng subscription:

```bash
az login
az account set --subscription "<subscription-id>"
az account show --output table
```

Đọc kết quả `az account show` để xác nhận tenant và subscription. Provider `azurerm` có thể sử dụng phiên đăng nhập Azure CLI cho môi trường phát triển cục bộ. Với AzureRM 4.x, cần xác định subscription đích bằng thuộc tính `subscription_id` hoặc biến môi trường `ARM_SUBSCRIPTION_ID`; ví dụ:

```hcl
provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
}
```

Subscription ID không phải secret, nhưng vẫn cần kiểm tra để tránh thao tác nhầm môi trường. Với pipeline, ưu tiên workload identity federation hoặc danh tính được quản lý khi nền tảng chạy hỗ trợ. Nếu phải dùng service principal với secret, truyền các giá trị cần thiết qua biến môi trường được bảo vệ hoặc secret store; không lưu secret trong file HCL hay kho mã nguồn.

### Google Cloud

Trên máy cá nhân, có thể thiết lập Application Default Credentials (ADC) và project làm việc:

```bash
gcloud auth application-default login
gcloud config set project "<project-id>"
gcloud config get-value project
```

Xác minh project trả về đúng môi trường thử nghiệm. Provider Google có thể sử dụng ADC để tìm thông tin xác thực. Khai báo project và region rõ ràng trong provider để cấu hình thể hiện trực tiếp đích triển khai:

```hcl
provider "google" {
  project = var.gcp_project_id
  region  = var.gcp_region
}
```

Trong CI/CD, ưu tiên Workload Identity Federation hoặc cơ chế impersonation service account. Tránh tạo và tải xuống khóa JSON dài hạn nếu có thể dùng danh tính liên kết.

Tên biến môi trường, thuộc tính provider và quy trình đăng nhập có thể thay đổi theo phiên bản provider hoặc môi trường chạy. Khi cấu hình khác với ví dụ, hãy đối chiếu tài liệu xác thực của đúng provider và phiên bản đang khóa trong dự án.

## 4. Bảo vệ thông tin xác thực và state

Thông tin xác thực cho phép thực hiện hành động trên tài khoản cloud. Một lần lộ access key, client secret hoặc khóa service account có thể dẫn tới việc tạo tài nguyên trái phép, đọc dữ liệu hoặc phát sinh chi phí. Hãy áp dụng các nguyên tắc sau:

- Không viết secret trực tiếp trong file `.tf`, file biến được commit hoặc ví dụ mã nguồn.
- Không đưa secret vào tham số dòng lệnh nếu shell history, log hoặc danh sách tiến trình có thể lưu lại giá trị đó.
- Dùng thông tin xác thực ngắn hạn, SSO, OIDC hoặc workload identity khi nền tảng hỗ trợ.
- Lưu secret cần thiết trong secret manager hoặc kho bí mật của CI/CD; giới hạn người và job có thể đọc.
- Thu hồi hoặc xoay vòng thông tin xác thực khi nghi ngờ bị lộ hoặc khi không còn cần sử dụng.
- Bảo vệ state vì state có thể chứa giá trị nhạy cảm của tài nguyên và output.

Thuộc tính `sensitive = true` giúp Terraform che giá trị trong một số đầu ra của CLI, nhưng không mã hóa hoặc loại bỏ giá trị khỏi state. Vì vậy, cần phân quyền truy cập state, bật mã hóa tại nơi lưu trữ và dùng cơ chế khóa state phù hợp khi nhiều người hoặc pipeline cùng thao tác.

Ví dụ `.gitignore` tối thiểu cho một thư mục thực hành:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfvars
*.tfplan
```

Không bỏ qua `.terraform.lock.hcl`: file này giúp tái lập phiên bản provider. Nếu cần chia sẻ cấu trúc biến, có thể commit file mẫu như `terraform.tfvars.example` với giá trị minh họa không nhạy cảm, nhưng không commit file biến chứa thông tin xác thực thật.

## 5. Kiểm tra trước khi lập kế hoạch

Thực hiện các bước sau trong thư mục root module:

1. Đăng nhập bằng danh tính đã chọn và kiểm tra account, subscription hoặc project đích bằng CLI của nền tảng.
2. Kiểm tra profile hoặc cơ chế xác thực mà provider sẽ sử dụng. Đảm bảo phiên đăng nhập còn hiệu lực.
3. Chạy `terraform init` để tải provider và thiết lập thư mục làm việc.
4. Chạy `terraform fmt -check` và `terraform validate` để phát hiện lỗi định dạng hoặc cấu hình.
5. Chạy `terraform plan` và đọc kỹ các thao tác Terraform dự kiến thực hiện.

Với AWS, có thể kiểm tra danh tính ngay trước khi lập kế hoạch bằng:

```bash
aws sts get-caller-identity --profile terraform-lab
terraform init
terraform fmt -check
terraform validate
terraform plan
```

Nếu dùng Azure hoặc Google Cloud, thay bước xác minh danh tính bằng lệnh CLI tương ứng. Không tiếp tục chỉ vì lệnh đăng nhập trả về thành công: cần xác nhận đúng tài khoản và đúng phạm vi quyền. Khi plan hiển thị thao tác xóa, thay thế hoặc thay đổi ngoài dự kiến, hãy dừng lại để kiểm tra cấu hình, workspace, biến đầu vào và danh tính đang dùng. Chỉ apply sau khi kế hoạch đã được xem xét và được chấp thuận theo quy trình của môi trường.

## 6. Nhận biết lỗi xác thực thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Không tìm thấy credentials | Chưa đăng nhập, profile sai hoặc provider không đọc được nguồn xác thực | Kiểm tra tên profile, đăng nhập lại và xác minh bằng CLI của nền tảng. |
| Phiên đăng nhập hết hạn | SSO hoặc token ngắn hạn đã hết hiệu lực | Làm mới phiên đăng nhập, sau đó chạy lại lệnh xác minh danh tính. |
| Access denied hoặc permission denied | Danh tính đã xác thực nhưng thiếu quyền cho thao tác cần thiết | Xác nhận role và chính sách quyền; chỉ bổ sung quyền cần thiết cho bài thực hành. |
| Tài nguyên xuất hiện ở sai vùng hoặc sai tài khoản | Profile, vùng, subscription hoặc project đang chọn không đúng | Kiểm tra lại danh tính, biến đầu vào và cấu hình provider trước khi chạy plan. |
| Không tải được provider | Sai địa chỉ nguồn, ràng buộc phiên bản hoặc kết nối tới registry bị hạn chế | Kiểm tra `required_providers`, lock file, proxy và quyền truy cập registry. |

Không xử lý lỗi bằng cách tùy tiện nâng quyền lên administrator hoặc xóa lock file. Trước tiên hãy xác định lỗi thuộc về danh tính, quyền, cấu hình provider hay quá trình tải plugin; sau đó sửa đúng nguyên nhân và chạy lại các bước kiểm tra.

## 7. Bài thực hành

Giả sử bạn được giao chuẩn bị một môi trường AWS thử nghiệm tại vùng Singapore (`ap-southeast-1`). Hãy hoàn thành các yêu cầu sau:

1. Xác nhận tài khoản AWS thử nghiệm và role được cấp cho bài học.
2. Tạo profile `terraform-lab` bằng AWS IAM Identity Center, đăng nhập và xác minh bằng `aws sts get-caller-identity`.
3. Khai báo provider `hashicorp/aws`, đặt ràng buộc phiên bản và cấu hình vùng `ap-southeast-1`.
4. Chạy `terraform init`, kiểm tra `.terraform.lock.hcl` và bảo đảm file này được quản lý bằng Git.
5. Chạy `terraform fmt -check`, `terraform validate` và `terraform plan`.
6. Ghi lại account, role, vùng, phiên bản provider và kết quả plan; không ghi token hoặc secret vào báo cáo.

Nếu không có tài khoản AWS thử nghiệm, hãy thực hiện phần khai báo provider bằng nền tảng mà bạn được cấp quyền, hoặc dùng provider cục bộ để luyện quy trình `init` và `validate`. Ghi rõ giới hạn của môi trường để người khác không nhầm kết quả kiểm tra cú pháp với việc xác minh quyền truy cập cloud.

## Tự kiểm tra

- Provider và backend khác nhau ở nhiệm vụ nào?
- Vì sao cần khai báo `source` và ràng buộc phiên bản trong `required_providers`?
- `.terraform.lock.hcl` có vai trò gì khi nhiều máy cùng chạy một dự án?
- Trước khi chạy `terraform plan`, cần xác minh những thông tin nào về danh tính và tài khoản đích?
- Vì sao `sensitive = true` không đủ để bảo vệ secret và state?
