# Sử dụng nhiều cấu hình provider bằng alias

Terraform provider là thành phần kết nối cấu hình HCL với API của một nền tảng hoặc dịch vụ. Một dự án có thể cần làm việc với nhiều vùng, tài khoản hoặc môi trường trên cùng một nền tảng. Ví dụ, một hệ thống cần tạo tài nguyên ở vùng chính và vùng dự phòng, hoặc triển khai mạng dùng chung trong một tài khoản rồi cấp tài nguyên ứng dụng ở tài khoản khác. Trong những trường hợp đó, một cấu hình provider duy nhất thường không đủ.

Terraform cho phép khai báo nhiều cấu hình cho cùng một provider bằng thuộc tính `alias`. Mỗi cấu hình có thể mang thông tin vùng, tài khoản, vai trò hoặc thiết lập riêng. Resource, data source và module có thể được gắn với đúng cấu hình thông qua tham chiếu provider tĩnh. Thiết kế alias rõ ràng giúp tránh tạo tài nguyên nhầm vùng hoặc nhầm tài khoản, đồng thời làm cho quan hệ giữa cấu hình và hạ tầng dễ review.

Sau bài học này, người học có thể:

- Phân biệt provider source, provider requirement và provider configuration.
- Khai báo nhiều cấu hình của cùng một provider bằng `alias`.
- Chỉ định cấu hình provider cho resource và data source.
- Truyền provider configuration và alias từ root module sang child module.
- Hiểu quy tắc kế thừa provider mặc định và các giới hạn của tham chiếu provider.
- Kiểm tra vùng, tài khoản và dependency provider trước khi lập kế hoạch thay đổi.

## 1. Provider requirement và provider configuration

Trước khi dùng alias, cần phân biệt hai khái niệm thường xuất hiện trong cấu hình Terraform.

**Provider requirement** cho Terraform biết module cần provider nào, lấy provider từ địa chỉ nguồn nào và chấp nhận phiên bản nào. Khai báo này thường nằm trong khối `terraform.required_providers`:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}
```

Trong ví dụ này, `aws` là tên cục bộ mà cấu hình dùng để tham chiếu provider; `hashicorp/aws` là địa chỉ nguồn provider trên Terraform Registry; `version` là ràng buộc phiên bản. Khai báo này không chọn vùng hoặc tài khoản AWS.

**Provider configuration** cung cấp các thiết lập để provider giao tiếp với nền tảng, chẳng hạn vùng, endpoint, profile hoặc thông tin assume role:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}
```

Khối `provider` là cấu hình thực tế. Nếu không có thuộc tính `alias`, đây là cấu hình mặc định của provider `aws` trong module hiện tại.

Một provider có thể có nhiều provider configuration nhưng vẫn dùng cùng một provider source và phiên bản plugin. Alias đặt tên cho từng cấu hình để Terraform có thể phân biệt chúng.

## 2. Khai báo nhiều cấu hình provider bằng alias

Giả sử một hệ thống cần triển khai tài nguyên tại Singapore và Sydney. Có thể khai báo một cấu hình mặc định và một cấu hình có alias:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "sydney"
  region = "ap-southeast-2"
}
```

Trong cấu hình trên:

- `aws` không có alias là provider configuration mặc định.
- `aws.sydney` là cấu hình thứ hai, được nhận diện bằng alias `sydney`.
- Cả hai cấu hình đều thuộc cùng provider `hashicorp/aws`.
- Alias chỉ định danh cấu hình, không tạo một provider plugin hoặc một phiên bản provider mới.

Có thể khai báo nhiều alias theo cùng cách:

```hcl
provider "aws" {
  alias  = "development"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "production"
  region = "ap-southeast-2"
}

provider "aws" {
  alias  = "security"
  region = "us-east-1"
}
```

Tên alias nên thể hiện mục đích hoặc phạm vi sử dụng, ví dụ `primary`, `dr`, `shared_services`, `development` hoặc `production`. Tên rõ nghĩa giúp người review nhận biết cấu hình nào được dùng cho từng resource.

### Lưu ý về cấu hình mặc định ngầm

Nếu một module chỉ khai báo các provider configuration có alias và không khai báo cấu hình mặc định không alias, Terraform vẫn tạo một cấu hình mặc định ngầm với nội dung rỗng. Một resource không chỉ định `provider` sẽ sử dụng cấu hình mặc định này.

Điều đó có thể dẫn đến lỗi khó nhận ra: resource không gắn alias có thể dùng cấu hình rỗng và provider không tìm thấy vùng hoặc thông tin xác thực cần thiết. Khi tất cả cấu hình đều có alias, hãy chỉ định provider rõ ràng cho resource và truyền provider rõ ràng vào module con.

## 3. Gắn provider configuration cho resource

Resource dùng cấu hình mặc định nếu không có meta-argument `provider`. Để chọn một cấu hình có alias, dùng tham chiếu dạng `<local-provider-name>.<alias>`.

Ví dụ:

```hcl
resource "aws_s3_bucket" "primary" {
  bucket = var.primary_bucket_name
}

resource "aws_s3_bucket" "replica" {
  provider = aws.sydney
  bucket   = var.replica_bucket_name
}
```

Resource `primary` dùng cấu hình mặc định `aws`; resource `replica` dùng cấu hình `aws.sydney`. Tên `primary` và `replica` sau loại resource là tên định danh resource trong state, không phải alias provider.

Meta-argument `provider` cũng áp dụng cho data source:

```hcl
data "aws_caller_identity" "default_account" {}

data "aws_caller_identity" "sydney_account" {
  provider = aws.sydney
}
```

Hai data source có thể trả về thông tin tài khoản khác nhau nếu các provider configuration dùng credential hoặc role khác nhau. Nếu chỉ khác vùng nhưng cùng danh tính, account ID có thể giống nhau.

### Xác minh cấu hình đang được sử dụng

Khi triển khai nhiều vùng hoặc tài khoản, nên tạo các kiểm tra rõ ràng để phát hiện cấu hình nhầm. Ví dụ:

```hcl
data "aws_region" "primary" {}

data "aws_region" "sydney" {
  provider = aws.sydney
}

data "aws_caller_identity" "primary" {}

data "aws_caller_identity" "sydney" {
  provider = aws.sydney
}

output "provider_targets" {
  value = {
    primary = {
      region     = data.aws_region.primary.name
      account_id = data.aws_caller_identity.primary.account_id
    }
    sydney = {
      region     = data.aws_region.sydney.name
      account_id = data.aws_caller_identity.sydney.account_id
    }
  }
}
```

Output này giúp người vận hành xem lại mục tiêu provider trong plan hoặc output sau apply. Trong môi trường thực tế, cần tránh đưa thông tin nhạy cảm vào output hoặc log; account ID và region thường là thông tin định danh hạ tầng, nên vẫn cần tuân thủ chính sách chia sẻ nội bộ.

## 4. Kết hợp alias với nhiều tài khoản hoặc vai trò

Alias có thể đại diện cho các vùng khác nhau trong cùng tài khoản hoặc các tài khoản khác nhau. Provider configuration xác định credential và vai trò mà plugin sử dụng; alias giúp resource chọn đúng cấu hình đó.

Ví dụ dùng hai IAM role khác nhau:

```hcl
variable "primary_region" {
  type = string
}

variable "dr_region" {
  type = string
}

variable "primary_role_arn" {
  type = string
}

variable "dr_role_arn" {
  type = string
}

provider "aws" {
  alias  = "primary"
  region = var.primary_region

  assume_role {
    role_arn = var.primary_role_arn
  }
}

provider "aws" {
  alias  = "dr"
  region = var.dr_region

  assume_role {
    role_arn = var.dr_role_arn
  }
}
```

Trong ví dụ, Terraform dùng thông tin xác thực ban đầu có sẵn trong môi trường chạy để assume role tương ứng cho từng provider configuration. Nguồn credential ban đầu có thể là role của máy chạy, biến môi trường, profile hoặc cơ chế xác thực được tổ chức cho phép. Không nên ghi access key hoặc secret key trực tiếp vào file `.tf` hay commit chúng vào repository.

Resource có thể gắn với từng tài khoản:

```hcl
resource "aws_s3_bucket" "primary" {
  provider = aws.primary
  bucket   = var.primary_bucket_name
}

resource "aws_s3_bucket" "dr" {
  provider = aws.dr
  bucket   = var.dr_bucket_name
}
```

Nên xác minh danh tính của từng cấu hình bằng data source `aws_caller_identity` trước khi tạo tài nguyên quan trọng. Với môi trường production, có thể bổ sung điều kiện kiểm tra account ID mong đợi trong quy trình kiểm thử hoặc review plan.

## 5. Truyền provider alias từ root module sang child module

Provider configuration thường được khai báo và quản lý tại root module. Child module nhận provider configuration từ root module thông qua cơ chế kế thừa mặc định hoặc đối số `providers` trong lời gọi module.

Khi child module chỉ dùng provider mặc định và không cần alias riêng, Terraform có thể tự kế thừa provider configuration mặc định từ module cha. Khi child module cần nhiều cấu hình của cùng provider, phải khai báo các alias mà module con mong đợi và ánh xạ chúng từ module cha.

### Khai báo alias mà child module mong đợi

Ví dụ child module `modules/storage` cần một provider mặc định và một provider alias `replica`.

**modules/storage/versions.tf**

```hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
      configuration_aliases = [
        aws.replica,
      ]
    }
  }
}
```

`configuration_aliases` khai báo các provider configuration alias mà child module cần nhận từ module gọi nó. Đây là khai báo yêu cầu cấu hình; child module không tự tạo credential hoặc vùng cho alias đó.

**modules/storage/main.tf**

```hcl
variable "primary_bucket_name" {
  type = string
}

variable "replica_bucket_name" {
  type = string
}

resource "aws_s3_bucket" "primary" {
  bucket = var.primary_bucket_name
}

resource "aws_s3_bucket" "replica" {
  provider = aws.replica
  bucket   = var.replica_bucket_name
}
```

Resource `primary` sử dụng provider mặc định mà module cha truyền vào; resource `replica` sử dụng alias `aws.replica`.

### Ánh xạ cấu hình từ root module

Trong root module, khai báo hai provider configuration và truyền cả hai vào module:

```hcl
provider "aws" {
  alias  = "primary"
  region = var.primary_region
}

provider "aws" {
  alias  = "dr"
  region = var.dr_region
}

module "storage" {
  source = "./modules/storage"

  providers = {
    aws         = aws.primary
    aws.replica = aws.dr
  }

  primary_bucket_name = var.primary_bucket_name
  replica_bucket_name = var.replica_bucket_name
}
```

Trong map `providers`:

- Khóa `aws` là cấu hình mặc định mà child module gọi là `aws`.
- Khóa `aws.replica` là alias được child module khai báo trong `configuration_aliases`.
- Giá trị `aws.primary` và `aws.dr` là các provider configuration thực tế trong root module.

Khi lời gọi module có đối số `providers`, hãy ánh xạ đầy đủ các provider configuration mà child module cần. Không giả định rằng các cấu hình mặc định khác vẫn tự động được kế thừa cùng lúc. Cách viết tường minh giúp người review biết module con đang thao tác trên tài khoản và vùng nào.

### Không khai báo provider configuration bên trong module dùng lại

Một child module có thể khai báo `required_providers` và `configuration_aliases`, nhưng thông thường không nên tự khai báo các khối `provider` có thiết lập vùng hoặc credential. Hãy để root module quyết định cấu hình thực tế rồi truyền vào module con. Cách này giúp module được dùng lại ở nhiều tài khoản và môi trường.

Các module cũ tự chứa provider configuration bên trong có thể bị hạn chế khi gọi bằng `count`, `for_each` hoặc `depends_on` ở module block. Khi phát triển module mới, nên thiết kế theo mô hình root module quản lý provider configuration và child module nhận cấu hình từ bên ngoài.

## 6. Quy tắc kế thừa và lựa chọn provider

Terraform có quy tắc xác định provider configuration cho từng resource và module. Hiểu các quy tắc này giúp tránh lỗi thiếu cấu hình hoặc vô tình sử dụng provider mặc định.

| Trường hợp | Cấu hình được sử dụng |
| --- | --- |
| Resource không có `provider` | Provider configuration mặc định của tên provider trong module hiện tại. |
| Resource có `provider = aws.dr` | Provider configuration có alias `dr` của provider `aws`. |
| Child module không có `providers` và cần provider mặc định | Có thể kế thừa provider configuration mặc định từ module cha. |
| Child module cần alias | Khai báo alias bằng `configuration_aliases` và ánh xạ trong `providers` ở lời gọi module. |
| Root module chỉ khai báo provider có alias | Terraform tạo cấu hình mặc định ngầm, thường rỗng; resource không chỉ định alias có thể dùng cấu hình này. |

Alias thuộc phạm vi tên cục bộ của provider trong module. Ví dụ, `aws.dr` là tham chiếu tới alias `dr` của local provider name `aws`; nó không phải địa chỉ nguồn Registry `hashicorp/aws.dr`.

### Provider reference phải tĩnh

Tham chiếu trong meta-argument `provider` phải là tham chiếu provider configuration tĩnh. Không thể chọn alias bằng biểu thức điều kiện hoặc ghép chuỗi:

```hcl
# Không hợp lệ: provider không nhận kết quả của biểu thức điều kiện
resource "aws_s3_bucket" "example" {
  provider = var.use_dr ? aws.dr : aws.primary
  bucket   = var.bucket_name
}
```

Thay vào đó, hãy viết các resource hoặc lời gọi module riêng cho từng provider configuration:

```hcl
resource "aws_s3_bucket" "primary" {
  provider = aws.primary
  bucket   = var.primary_bucket_name
}

resource "aws_s3_bucket" "dr" {
  provider = aws.dr
  bucket   = var.dr_bucket_name
}
```

Nếu cần bật/tắt theo môi trường, có thể dùng điều kiện hoặc `count` trên từng resource/module block trong khi giữ tham chiếu provider tĩnh. Với module có nhiều cấu hình provider, mỗi module block cần ánh xạ provider configuration rõ ràng.

## 7. Alias không tạo phiên bản provider riêng

Một dự án có thể khai báo nhiều alias cho provider `aws`, nhưng Terraform vẫn cài provider plugin theo provider requirement. Các alias không có phiên bản độc lập.

Ví dụ:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

provider "aws" {
  alias  = "primary"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "dr"
  region = "ap-southeast-2"
}
```

Hai cấu hình dùng cùng provider source và phiên bản plugin đã được Terraform chọn theo ràng buộc. File `.terraform.lock.hcl` ghi nhận lựa chọn phiên bản provider cùng checksum để những lần khởi tạo sau có thể cài đặt nhất quán. Lock file không lưu vùng, alias, profile hoặc thông tin credential của provider configuration.

Các lệnh thường dùng:

```bash
# Khởi tạo provider theo cấu hình và lock file hiện tại
terraform init

# Yêu cầu Terraform kiểm tra và nâng cấp provider trong phạm vi version constraint
terraform init -upgrade

# Hiển thị các provider mà cấu hình và state yêu cầu
terraform providers
```

`terraform init -upgrade` có thể cập nhật lựa chọn phiên bản provider trong giới hạn ràng buộc và thay đổi lock file. Hãy review diff của `.terraform.lock.hcl` khi lệnh này được chạy trong dự án có kiểm soát phiên bản.

## 8. Ví dụ tổng hợp: triển khai hai vùng AWS

Giả sử một ứng dụng cần một bucket ở vùng chính và một bucket ở vùng dự phòng. Cả hai dùng cùng provider AWS nhưng có cấu hình region riêng.

**variables.tf**

```hcl
variable "primary_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "dr_region" {
  type    = string
  default = "ap-southeast-2"
}

variable "primary_bucket_name" {
  type = string
}

variable "dr_bucket_name" {
  type = string
}
```

**providers.tf**

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

provider "aws" {
  alias  = "primary"
  region = var.primary_region
}

provider "aws" {
  alias  = "dr"
  region = var.dr_region
}
```

**main.tf**

```hcl
resource "aws_s3_bucket" "primary" {
  provider = aws.primary
  bucket   = var.primary_bucket_name
}

resource "aws_s3_bucket" "dr" {
  provider = aws.dr
  bucket   = var.dr_bucket_name
}

data "aws_region" "primary" {
  provider = aws.primary
}

data "aws_region" "dr" {
  provider = aws.dr
}

output "bucket_regions" {
  value = {
    primary = data.aws_region.primary.name
    dr      = data.aws_region.dr.name
  }
}
```

Do root module chỉ có các cấu hình AWS có alias. Vì vậy, tất cả resource và data source đều chỉ định `provider` tường minh. Credential được lấy từ chuỗi xác thực mà AWS provider hỗ trợ trong môi trường thực thi; ví dụ này không lưu access key trong mã nguồn.

Trước khi triển khai, kiểm tra:

```bash
terraform init
terraform fmt -check -recursive
terraform validate
terraform providers
terraform plan
```

Khi review plan, xác nhận từng resource gắn đúng alias và tên bucket đáp ứng quy tắc của S3. Việc cấu hình hai vùng không tự tạo cơ chế sao chép dữ liệu giữa hai bucket; replication cần thêm các tài nguyên và chính sách tương ứng. Alias chỉ xác định provider configuration dùng để quản lý từng tài nguyên.

## 9. Lỗi thường gặp khi sử dụng alias

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Resource tạo ở sai vùng | Resource không có `provider` nên dùng cấu hình mặc định. | Kiểm tra alias trên resource và vùng trong từng provider block. |
| Provider báo thiếu region hoặc credential | Resource đang dùng cấu hình mặc định ngầm rỗng do mọi provider block đều có alias. | Gắn alias rõ ràng hoặc khai báo cấu hình mặc định có thiết lập cần thiết. |
| Child module báo thiếu provider configuration | Module cần alias nhưng root chưa ánh xạ alias đó. | Khai báo `configuration_aliases` trong child module và truyền alias qua `providers`. |
| Child module dùng nhầm tài khoản | Map `providers` ánh xạ sai alias hoặc cấu hình root dùng sai role. | Đối chiếu khóa ở module con với giá trị provider configuration ở root; kiểm tra account ID bằng data source. |
| Terraform không chấp nhận provider trong biểu thức điều kiện | Meta-argument `provider` yêu cầu tham chiếu tĩnh. | Tách resource hoặc module block theo từng cấu hình provider. |
| `terraform init` báo lỗi provider source/version | `required_providers` thiếu source hoặc các module có ràng buộc phiên bản không tương thích. | Kiểm tra provider requirement trong module liên quan và chạy init sau khi điều chỉnh có chủ đích. |
| Thay alias nhưng Terraform đề xuất thay đổi lớn | Resource đang gắn với cấu hình khác hoặc state cần được đọc bằng provider configuration phù hợp. | Review plan, xác nhận vùng/tài khoản và làm theo hướng dẫn chuyển đổi provider configuration trước khi apply. |

Không xóa alias hoặc provider configuration đang được state sử dụng một cách tùy tiện. Terraform cần provider configuration phù hợp để đọc, cập nhật hoặc hủy các resource hiện có. Khi đổi tên alias hoặc tái cấu trúc provider, hãy bảo đảm cấu hình cũ vẫn sẵn sàng trong giai đoạn chuyển đổi và kiểm tra plan kỹ trước khi apply.

## 10. Quy trình thiết kế và review nhiều provider configuration

Khi một module cần nhiều cấu hình provider, thực hiện lần lượt:

1. **Xác định ranh giới cấu hình.** Liệt kê vùng, tài khoản, role hoặc endpoint mà tài nguyên cần sử dụng.
2. **Khai báo provider requirement.** Chọn đúng source và ràng buộc phiên bản cho provider trong `required_providers`.
3. **Tạo alias có ý nghĩa.** Dùng tên thể hiện vai trò như `primary`, `dr` hoặc `shared`.
4. **Thiết lập xác thực riêng.** Đảm bảo từng cấu hình dùng credential, profile hoặc role đúng quyền và đúng tài khoản.
5. **Gắn provider cho resource/data source.** Dùng meta-argument `provider` ở những nơi cần alias.
6. **Khai báo yêu cầu của child module.** Dùng `configuration_aliases` cho các alias mà module con tham chiếu.
7. **Ánh xạ ở lời gọi module.** Truyền đầy đủ provider configuration bằng đối số `providers`.
8. **Xác minh mục tiêu.** Kiểm tra region, account ID và provider mapping bằng data source hoặc các kiểm tra của tổ chức.
9. **Khởi tạo và review.** Chạy `terraform init`, `terraform validate`, `terraform providers` và `terraform plan`; kiểm tra lock file và plan trước khi apply.

Sơ đồ luồng provider từ root module đến child module:

```mermaid
flowchart TD
    A[Root module] --> B[aws.primary]
    A --> C[aws.dr]
    B --> D[Module providers map: aws]
    C --> E[Module providers map: aws.replica]
    D --> F[Child resource dùng provider mặc định]
    E --> G[Child resource dùng aws.replica]
```

## 11. Checklist

Trước khi hoàn tất cấu hình alias, hãy kiểm tra:

- `required_providers` đã khai báo đúng local name, source và version constraint chưa?
- Mỗi provider configuration có alias và region/endpoint đúng mục đích chưa?
- Nguồn credential hoặc assume role có trỏ đến đúng tài khoản và có đủ quyền cần thiết không?
- Resource và data source có gắn đúng provider configuration không?
- Root module có cấu hình mặc định hay tất cả provider configuration đều có alias? Nếu chỉ có alias, các resource có chỉ định provider đầy đủ không?
- Child module đã khai báo `configuration_aliases` cho alias cần dùng chưa?
- Đối số `providers` của module đã ánh xạ đúng cả provider mặc định lẫn alias cần thiết chưa?
- Có biểu thức động nào đang cố chọn provider configuration không?
- `terraform providers` có hiển thị dependency như mong đợi không?
- Plan có cho thấy tài nguyên được tạo hoặc quản lý ở đúng vùng/tài khoản không?
- Khi đổi alias, cấu hình cũ có còn sẵn sàng để Terraform quản lý resource trong state không?

## Kết luận

Provider alias cho phép một module Terraform sử dụng nhiều cấu hình của cùng provider, chẳng hạn nhiều vùng hoặc nhiều tài khoản. Resource và data source chọn cấu hình bằng tham chiếu tĩnh; child module khai báo alias cần nhận qua `configuration_aliases` và root module ánh xạ chúng bằng đối số `providers`. Khi quản lý rõ provider requirement, credential, alias, kế thừa và lock file, nhóm có thể triển khai hạ tầng đa vùng hoặc đa tài khoản với mục tiêu xác định và dễ review.
