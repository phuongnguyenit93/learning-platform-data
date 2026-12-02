# Hiểu provider là lớp giao tiếp giữa Terraform với API bên ngoài

Terraform mô tả trạng thái hạ tầng mong muốn bằng HCL, nhưng bản thân Terraform Core không chứa mã tích hợp riêng cho mọi nền tảng cloud, dịch vụ SaaS hay hệ thống nội bộ. Provider bổ sung khả năng đó. Provider là plugin mà Terraform sử dụng để hiểu schema của resource và data source, cấu hình kết nối, đọc trạng thái thực tế và thực hiện các thao tác cần thiết thông qua API của hệ thống đích.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, provider là một phần của chuỗi từ cấu hình HCL đến tài nguyên đang chạy. Người học cần hiểu vai trò của provider trong kiến trúc Terraform, cách Terraform tìm và cài plugin từ registry, cách ràng buộc phiên bản và cách resource chọn provider để giao tiếp với API. Những kiến thức này giúp cấu hình có thể tái lập và giúp xác định lỗi thuộc về Terraform, provider, xác thực hay dịch vụ đích.

## Mục tiêu

Sau bài học, người học có thể:

- Giải thích provider là plugin kết nối Terraform với API bên ngoài.
- Phân biệt trách nhiệm của Terraform Core, provider, resource, data source và backend.
- Đọc địa chỉ nguồn provider và hiểu cách registry phân phối plugin.
- Khai báo provider trong `required_providers` và khóa phiên bản phù hợp.
- Hiểu cách provider được cấu hình, xác thực và gắn với resource hoặc module.
- Nhận biết các lỗi thường gặp khi tải, cấu hình hoặc gọi provider.

## 1. Vì sao Terraform cần provider?

Terraform Core cung cấp ngôn ngữ cấu hình, bộ đánh giá biểu thức, dependency graph, cơ chế lập kế hoạch, state và quy trình điều phối thao tác. Nhưng mỗi nền tảng có API, kiểu tài nguyên, quy tắc xác thực và vòng đời riêng. Provider là plugin mở rộng Terraform để làm việc với những hệ thống đó.

Ví dụ:

- `hashicorp/aws` cung cấp resource và data source để quản lý Amazon Web Services.
- `hashicorp/azurerm` cung cấp tích hợp với Azure Resource Manager.
- `hashicorp/google` cung cấp tích hợp với Google Cloud.
- `hashicorp/kubernetes` làm việc với Kubernetes API.
- `hashicorp/local` quản lý một số đối tượng cục bộ trên máy chạy Terraform.

Provider thường cung cấp hai nhóm giao diện chính:

- **Resource:** mô tả đối tượng Terraform có thể tạo, đọc, cập nhật hoặc xóa, ví dụ một bucket lưu trữ, mạng ảo hoặc namespace Kubernetes.
- **Data source:** đọc thông tin từ hệ thống bên ngoài để cấu hình có thể sử dụng, ví dụ thông tin tài khoản hiện tại, một image đã có hoặc một subnet được tạo trước.

Resource thể hiện vòng đời mà Terraform quản lý. Data source thường chỉ truy vấn dữ liệu; nó không yêu cầu Terraform sở hữu vòng đời của đối tượng được đọc.

## 2. Provider hoạt động trong kiến trúc Terraform như thế nào?

Provider được phân phối dưới dạng plugin thực thi riêng. Khi chạy Terraform, Core khởi động và giao tiếp với plugin theo giao thức provider của Terraform. Provider công bố schema và xử lý các yêu cầu liên quan đến resource, data source và cấu hình của chính nó.

Luồng xử lý khái quát:

```mermaid
flowchart TD
    A[HCL: provider, resource, data source] --> B[Terraform Core]
    B --> C[Dependency graph và plan]
    B <--> D[Provider plugin]
    D --> E[API bên ngoài]
    E --> D
    D --> B
    B --> F[Terraform state và output]
```

Một lần chạy thường diễn ra theo các bước sau:

1. Terraform đọc các file `.tf`, xác định provider cần thiết và kiểm tra cấu hình.
2. Terraform khởi động provider plugin đã được cài đặt và lấy schema mà plugin công bố.
3. Terraform xây dựng dependency graph, xác định thứ tự đọc dữ liệu và xử lý tài nguyên.
4. Khi lập kế hoạch, Terraform phối hợp với provider để làm mới dữ liệu hiện tại và tính toán hành động dự kiến.
5. Khi apply, Terraform gửi yêu cầu thao tác tới provider; provider gọi API của hệ thống đích.
6. Kết quả được trả về Terraform để cập nhật state và tiếp tục xử lý các node phụ thuộc.

Provider không phải một proxy HTTP đơn giản. Mỗi provider hiểu mô hình tài nguyên của dịch vụ đích, chuyển đổi giữa schema Terraform và API, xử lý lỗi, làm mới thuộc tính và thực hiện các thao tác theo khả năng của nền tảng.

## 3. Phân biệt Terraform Core, provider, resource và backend

Các thành phần có liên hệ với nhau nhưng đảm nhiệm những việc khác nhau:

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| Terraform Core | Đọc HCL, đánh giá biểu thức, xây dependency graph, lập kế hoạch, điều phối plugin và quản lý state. | Lệnh `terraform plan`, `terraform apply`. |
| Provider | Cung cấp schema và tích hợp API của một hệ thống. | `hashicorp/aws`. |
| Resource | Khai báo một đối tượng mà Terraform quản lý vòng đời. | `aws_s3_bucket`, `azurerm_resource_group`. |
| Data source | Đọc dữ liệu từ hệ thống đích để dùng trong cấu hình. | `aws_caller_identity`, `aws_ami`. |
| Backend | Quy định nơi và cách lưu state, cùng cơ chế khóa nếu backend hỗ trợ. | Local backend hoặc S3 backend. |
| Module | Đóng gói các resource, data source, variable và output thành một đơn vị cấu hình có thể tái sử dụng. | Module mạng hoặc module ứng dụng. |

Provider và backend đặc biệt dễ bị nhầm. AWS provider gọi AWS API để quản lý tài nguyên AWS; S3 backend lưu Terraform state trong một bucket. Một dự án có thể sử dụng AWS provider cùng một remote backend, nhưng hai thành phần có cấu hình và nhiệm vụ riêng.

## 4. Resource và data source sử dụng provider

Tên resource thường có dạng `provider_type.resource_name`, trong đó phần đầu cho biết provider cung cấp schema. Ví dụ:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

data "aws_caller_identity" "current" {}

resource "aws_s3_bucket" "logs" {
  bucket = "example-platform-logs-123456"
}

output "account_id" {
  value = data.aws_caller_identity.current.account_id
}
```

Trong ví dụ:

- `required_providers` khai báo provider có tên cục bộ `aws`, nguồn `hashicorp/aws` và ràng buộc phiên bản.
- `provider "aws"` cấu hình region mà provider sử dụng khi gọi AWS API.
- `data "aws_caller_identity" "current"` yêu cầu provider đọc danh tính AWS hiện tại.
- `resource "aws_s3_bucket" "logs"` yêu cầu provider quản lý một bucket.
- `output` lấy thuộc tính do data source trả về.

Tên bucket trong ví dụ chỉ minh họa cấu trúc. Trước khi apply thực tế, hãy thay bằng tên duy nhất theo quy tắc đặt tên của Amazon S3 và kiểm tra quyền của danh tính đang dùng.

Tên local `aws` trong `required_providers` là tên module dùng để tham chiếu tới provider requirement trong khối `provider` và meta-argument `provider`. Hãy dùng nhất quán tên này trong module và khai báo source address đầy đủ để Terraform biết chính xác plugin cần tải.

Resource và data source được gắn với provider phù hợp dựa trên tên loại và cấu hình provider đang có. Khi có nhiều cấu hình của cùng provider, có thể chọn cấu hình bằng meta-argument `provider`; phần alias được trình bày ở phần sau.

## 5. Provider Registry là gì?

Provider Registry là nơi công bố và phân phối provider. Registry lưu thông tin về provider, phiên bản phát hành, nền tảng được hỗ trợ, gói cài đặt và checksum. Khi chạy `terraform init`, Terraform dùng địa chỉ nguồn đã khai báo để tìm provider và tải gói tương ứng.

Terraform Registry công khai mặc định tại `registry.terraform.io`. Ngoài registry công khai, tổ chức có thể dùng private registry để phân phối provider nội bộ hoặc kiểm soát nguồn cung plugin. Private registry thường có hostname riêng và có thể được tích hợp với quy trình xác thực của tổ chức.

Một trang provider trên registry thường cung cấp:

- Namespace và tên provider.
- Nhà phát hành hoặc tổ chức duy trì.
- Các phiên bản phát hành và nền tảng tương thích.
- Tài liệu cấu hình provider, resource và data source.
- Hướng dẫn xác thực, ví dụ và thông tin thay đổi theo phiên bản.

Trước khi sử dụng một provider, hãy kiểm tra nhà phát hành, địa chỉ nguồn, tài liệu chính thức, phiên bản mới nhất tương thích và các thay đổi có thể ảnh hưởng đến cấu hình. Không chọn provider chỉ dựa vào tên hiển thị gần giống một sản phẩm.

## 6. Đọc địa chỉ nguồn provider

Địa chỉ provider thường có dạng:

```text
hostname/namespace/type
```

Trong đó:

- `hostname` xác định registry lưu provider. Nếu bỏ qua, Terraform mặc định dùng `registry.terraform.io`.
- `namespace` xác định tổ chức hoặc nhà phát hành trong registry.
- `type` là tên provider.

Ví dụ:

| Địa chỉ đầy đủ | Ý nghĩa |
| --- | --- |
| `registry.terraform.io/hashicorp/aws` | AWS provider do namespace `hashicorp` phát hành trên Terraform Registry công khai. |
| `registry.terraform.io/hashicorp/random` | Random provider trên Terraform Registry. |
| `registry.terraform.io/hashicorp/kubernetes` | Kubernetes provider trên Terraform Registry. |
| `registry.example.internal/platform/network` | Ví dụ provider `network` do namespace `platform` cung cấp trên registry nội bộ. |

Khi khai báo `source = "hashicorp/aws"`, Terraform hiểu hostname mặc định là `registry.terraform.io`. Với private registry, hostname là một phần của source address. Source address xác định danh tính provider; nó không phải URL của API cloud mà provider sẽ gọi.

Tên trong `required_providers` là tên local mà module dùng trong khối `provider` và meta-argument `provider`. Với các provider phổ biến, hãy giữ tên local theo quy ước quen thuộc, chẳng hạn `aws`, `azurerm` hoặc `google`, để cách khai báo resource và provider dễ nhận biết. Khi cần dùng nhiều cấu hình của cùng một provider, dùng `alias` thay vì tạo thêm một tên local cho cùng plugin.

## 7. Khai báo provider requirement và ràng buộc phiên bản

Provider requirement được khai báo trong khối `terraform`:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }

    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}
```

`required_version` ràng buộc phiên bản Terraform CLI; `required_providers` khai báo các plugin mà module cần. `source` xác định provider; `version` xác định tập phiên bản được phép chọn.

Một số toán tử phiên bản thường gặp:

| Ràng buộc | Ý nghĩa khái quát |
| --- | --- |
| `= 6.2.0` | Chỉ chấp nhận đúng phiên bản 6.2.0. |
| `>= 6.0.0` | Chấp nhận 6.0.0 và các phiên bản mới hơn đáp ứng điều kiện. |
| `~> 6.2` | Cho phép các phiên bản từ 6.2.0 trở lên nhưng vẫn trong nhánh 6.x. |
| `~> 6.2.0` | Cho phép các bản patch thuộc nhánh 6.2.x. |
| `>= 6.0.0, < 7.0.0` | Chấp nhận các phiên bản trong khoảng từ 6.0.0 đến trước 7.0.0. |

Ràng buộc quá rộng có thể khiến một lần khởi tạo mới chọn phiên bản chưa được nhóm kiểm thử. Ràng buộc quá chặt có thể làm dự án khó nhận bản sửa lỗi. Chọn khoảng phiên bản theo chính sách cập nhật của dự án và kiểm tra tài liệu thay đổi của provider.

Mỗi module khai báo provider requirement mà chính module đó sử dụng. Root module thường quản lý provider configuration và truyền provider phù hợp xuống child module. Child module nên khai báo source và version constraint của provider cần dùng, nhưng thường không tự cấu hình credentials hoặc region cho người gọi.

## 8. Điều gì xảy ra khi chạy terraform init?

`terraform init` chuẩn bị thư mục làm việc cho một root module. Với provider, lệnh này thực hiện các công việc chính:

1. Đọc `required_providers` từ các file cấu hình.
2. Xác định source address và tìm phiên bản đáp ứng các ràng buộc.
3. Tải gói provider phù hợp với hệ điều hành và kiến trúc máy chạy Terraform.
4. Kiểm tra checksum và ghi nhận lựa chọn phiên bản vào `.terraform.lock.hcl` khi phù hợp.
5. Chuẩn bị plugin để Terraform sử dụng trong các lệnh tiếp theo.

Ví dụ:

```bash
terraform init
terraform providers
```

`terraform providers` hiển thị các provider được yêu cầu trong cấu hình và module. Có thể quan sát thư mục `.terraform/providers/` để biết plugin đã được cài cục bộ ở đâu. Đường dẫn cụ thể phụ thuộc source address, phiên bản, hệ điều hành và kiến trúc máy.

Khi chạy `terraform init` lần đầu, Terraform thường tạo `.terraform.lock.hcl`. File này ghi phiên bản provider đã chọn và checksum của các gói đã xác minh. Nên commit lock file để các lần chạy tiếp theo dùng cùng lựa chọn provider và để reviewer thấy thay đổi phiên bản trong Git diff.

Khi chủ động nâng cấp provider trong phạm vi version constraint, dùng:

```bash
terraform init -upgrade
```

Lệnh này yêu cầu Terraform tìm các phiên bản mới hơn thỏa mãn ràng buộc và cập nhật lock file. Sau khi nâng cấp, cần đọc diff, xem changelog và chạy lại các bước kiểm tra, plan hoặc test phù hợp. Không xóa lock file chỉ để khắc phục lỗi tải plugin; hãy xác định nguyên nhân trước.

## 9. Provider configuration và thông tin xác thực

`required_providers` khai báo plugin nào cần có. Khối `provider` cấu hình cách một instance của plugin hoạt động, chẳng hạn region, endpoint hoặc tùy chọn dịch vụ:

```hcl
variable "aws_region" {
  description = "Region AWS dùng cho triển khai"
  type        = string
  default     = "ap-southeast-1"
}

provider "aws" {
  region = var.aws_region
}
```

Thông tin xác thực thường được provider lấy từ các nguồn chuẩn của SDK hoặc nền tảng, ví dụ profile CLI, biến môi trường, SSO, workload identity hoặc role gắn với máy chạy. Cách cụ thể phụ thuộc provider. Không nên ghi access key, client secret hay token trực tiếp trong file HCL được commit.

Ví dụ với AWS, có thể dùng profile đã đăng nhập bằng AWS CLI:

```hcl
provider "aws" {
  region  = var.aws_region
  profile = "terraform-lab"
}
```

Trước khi chạy plan, hãy xác minh profile trỏ tới đúng account và role. Trong CI/CD, ưu tiên thông tin xác thực ngắn hạn hoặc cơ chế liên kết danh tính như OIDC khi nền tảng hỗ trợ. Provider configuration không thay thế việc cấp quyền IAM tối thiểu cho danh tính thực thi.

## 10. Nhiều cấu hình của cùng một provider

Một root module có thể cần làm việc với nhiều region, account hoặc subscription. Dùng `alias` để khai báo nhiều provider configuration cùng loại:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "tokyo"
  region = "ap-northeast-1"
}

resource "aws_s3_bucket" "singapore_logs" {
  bucket = "example-singapore-logs-123456"
}

resource "aws_s3_bucket" "tokyo_logs" {
  provider = aws.tokyo
  bucket   = "example-tokyo-logs-123456"
}
```

Provider configuration không có alias là cấu hình mặc định. Resource đầu tiên sử dụng cấu hình mặc định; resource thứ hai chọn alias `aws.tokyo` bằng meta-argument `provider`.

Alias giúp thể hiện rõ resource nào thuộc account hoặc region nào. Hãy đặt tên alias theo mục đích hoặc môi trường, ví dụ `primary`, `dr` hoặc `audit`, và bảo đảm thông tin xác thực của từng cấu hình có quyền đúng trên đích tương ứng.

### Truyền provider vào child module

Child module có thể kế thừa provider mặc định từ module cha. Khi cần cấu hình có alias hoặc tên local khác, root module truyền rõ qua meta-argument `providers`:

```hcl
module "regional_logs" {
  source = "./modules/logging"

  providers = {
    aws = aws.tokyo
  }
}
```

Child module cần khai báo provider requirement tương ứng trong `required_providers`. Provider configuration thường được đặt ở root module để người gọi kiểm soát account, region và credentials. Việc truyền provider tường minh giúp tránh nhầm môi trường khi module được tái sử dụng.

## 11. Provider, module và dependency graph

Một resource phụ thuộc provider để thực hiện các thao tác. Terraform cũng xây dependency graph giữa các resource, data source và module. Provider là một thành phần trong graph và phải được cấu hình trước khi Terraform có thể gọi các thao tác tương ứng.

Ví dụ một data source đọc account ID trước khi tạo tên bucket:

```hcl
data "aws_caller_identity" "current" {}

resource "aws_s3_bucket" "audit" {
  bucket = "audit-${data.aws_caller_identity.current.account_id}"
}
```

Terraform nhận ra resource cần kết quả của data source qua biểu thức tham chiếu, từ đó xác định thứ tự xử lý phù hợp. Provider thực hiện truy vấn API cho data source và thao tác API cho resource. Nếu provider không thể xác thực hoặc API không phản hồi, các node cần provider đó có thể không hoàn tất.

Không phải mọi lỗi plan đều do provider. Lỗi cú pháp HCL, kiểu dữ liệu, tham chiếu vòng hoặc cấu hình graph có thể được phát hiện trước khi provider gọi API. Phân biệt giai đoạn lỗi giúp xử lý nhanh hơn.

## 12. Registry công khai, private registry và nguồn provider nội bộ

Với registry công khai, Terraform có thể tải provider từ Terraform Registry khi máy chạy có kết nối phù hợp. Với tổ chức cần quản lý provider nội bộ, private registry cho phép công bố provider theo hostname và namespace riêng.

Ví dụ source address của provider nội bộ:

```hcl
terraform {
  required_providers {
    company_network = {
      source  = "registry.example.internal/platform/network"
      version = "~> 1.4"
    }
  }
}
```

Địa chỉ ví dụ này minh họa cấu trúc source address; hostname và namespace phải được thay bằng thông tin registry thật của tổ chức. Máy chạy Terraform cần được cấu hình để truy cập registry, xác thực nếu cần và tin cậy chứng chỉ TLS của endpoint.

Trong môi trường doanh nghiệp, việc sử dụng private registry hoặc mirror có thể giúp:

- Kiểm soát provider được phép dùng trong tổ chức.
- Phân phối provider nội bộ đã được phát triển cho API riêng.
- Giảm phụ thuộc trực tiếp vào registry công khai trong môi trường hạn chế mạng.
- Áp dụng quy trình kiểm duyệt, ký phát hành và quản lý phiên bản thống nhất.

Terraform CLI cũng hỗ trợ cấu hình mirror hoặc cache plugin theo chính sách cài đặt. Cấu hình mirror ảnh hưởng nơi Terraform lấy gói; source address trong module vẫn là danh tính provider mà cấu hình yêu cầu. Hãy làm theo cấu hình CLI và quy trình cung cấp plugin của tổ chức, không thay source address tùy tiện để né kiểm soát nguồn.

## 13. Quản lý cập nhật và tính toàn vẹn provider

Provider là mã thực thi có quyền truy cập API và thông tin xác thực của môi trường. Vì vậy, chọn nguồn và quản lý phiên bản là một phần của bảo vệ chuỗi cung ứng phần mềm.

Các thực hành nên áp dụng:

- Dùng source address chính xác và xác minh nhà phát hành trước khi thêm provider.
- Khai báo version constraint phù hợp với chính sách tương thích.
- Commit `.terraform.lock.hcl` để cố định lựa chọn phiên bản và checksum.
- Review lock file diff khi cập nhật provider.
- Dùng registry hoặc mirror được tổ chức tin cậy trong môi trường doanh nghiệp.
- Hạn chế quyền truy cập network và credentials mà provider cần.
- Kiểm tra changelog, migration notes và hành vi resource trước khi nâng major version.
- Dùng `terraform providers lock` khi cần cập nhật checksum lock file cho các nền tảng mục tiêu theo quy trình nhóm.

Version constraint và lock file giải quyết hai vấn đề khác nhau. Constraint mô tả tập phiên bản được phép; lock file ghi lại phiên bản cụ thể đã được chọn cùng checksum. Constraint không tự cố định một phiên bản duy nhất nếu khoảng cho phép còn nhiều lựa chọn.

## 14. Chẩn đoán lỗi provider thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `Failed to query available provider packages` | Source address sai, registry không truy cập được hoặc version constraint không có phiên bản phù hợp | Kiểm tra `required_providers`, hostname, mạng, proxy và ràng buộc phiên bản. |
| `Provider installation was canceled` hoặc tải plugin thất bại | Kết nối gián đoạn, registry/mirror lỗi hoặc checksum không xác minh được | Kiểm tra registry, mirror, chứng chỉ và thử lại theo chính sách cài đặt. |
| `No provider configuration` hoặc provider configuration không được tìm thấy | Resource/module tham chiếu provider alias chưa được khai báo hoặc truyền vào | Kiểm tra `provider` và `providers` map của module. |
| Provider yêu cầu region hoặc subscription | Thiếu cấu hình bắt buộc cho provider hoặc biến môi trường chưa được đặt | Đọc tài liệu provider và khai báo giá trị đích rõ ràng. |
| `Unauthorized`, `AccessDenied` hoặc `Forbidden` | Danh tính đã được nhận diện nhưng thiếu quyền hoặc token không hợp lệ | Xác minh account/role, làm mới phiên đăng nhập và cấp quyền tối thiểu cần thiết. |
| Resource không tồn tại trong schema provider | Sai loại resource, dùng tài liệu của phiên bản khác hoặc plugin chưa được cập nhật | Kiểm tra source, version lock và tài liệu đúng phiên bản. |
| Sau nâng cấp provider, plan thay đổi nhiều | Thay đổi schema, default, diff logic hoặc hành vi resource | Đọc changelog, xem plan, kiểm thử trong môi trường lab và đánh giá migration. |

Có thể dùng các lệnh sau để quan sát yêu cầu và lựa chọn provider:

```bash
terraform providers
terraform version
terraform init
terraform validate
terraform plan
```

Nếu lỗi xảy ra trước khi plugin được cài, tập trung vào source address, registry và kết nối. Nếu plugin đã khởi động nhưng API từ chối, tập trung vào provider configuration, danh tính và quyền. Nếu schema không nhận thuộc tính, kiểm tra tài liệu của đúng phiên bản provider đã khóa.

## 15. Bài thực hành

Mục tiêu bài thực hành là quan sát provider plugin và phân biệt các bước cài đặt với bước giao tiếp API.

Tạo root module mới với nội dung:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

resource "random_pet" "deployment_label" {
  length    = 2
  separator = "-"
}

output "deployment_label" {
  value = random_pet.deployment_label.id
}
```

Provider `random` không cần credentials cloud; nó giúp quan sát cơ chế cài plugin và quản lý resource mà không tạo tài nguyên cloud.

Thực hiện các yêu cầu:

1. Chạy `terraform init` và quan sát thư mục `.terraform/providers/`.
2. Mở `.terraform.lock.hcl`, xác định source address, phiên bản và checksum đã ghi.
3. Chạy `terraform providers` để xem provider requirement của root module.
4. Chạy `terraform validate` và `terraform plan`; xác định resource nào do provider `random` cung cấp.
5. Chạy `terraform apply` trong thư mục lab và xem output `deployment_label`.
6. Chạy `terraform state show random_pet.deployment_label` để xem thuộc tính resource trong state.
7. Đổi version constraint sang một khoảng khác phù hợp, chạy `terraform init -upgrade` và quan sát thay đổi trong lock file; không nâng cấp tùy tiện trong dự án đang triển khai.
8. Giải thích vì sao provider `random` không gọi API cloud nhưng vẫn là provider plugin của Terraform.

Sau bài tập, trả lời: provider được tải ở bước nào, Terraform Core giao tiếp với plugin ra sao, resource schema đến từ đâu và lock file giúp tái lập điều gì?

## Tự kiểm tra

- Vì sao Terraform Core cần provider để quản lý các nền tảng bên ngoài?
- Provider khác resource và data source ở điểm nào?
- Provider khác backend lưu state như thế nào?
- Source address `hostname/namespace/type` xác định điều gì?
- `terraform init` làm gì với provider và lock file?
- Version constraint khác lock file như thế nào?
- Vì sao nên đặt provider configuration ở root module và truyền vào child module?
- Khi một resource dùng provider alias, cấu hình được chọn bằng cách nào?
- Khi gặp `AccessDenied`, nên kiểm tra phần nào trước?
