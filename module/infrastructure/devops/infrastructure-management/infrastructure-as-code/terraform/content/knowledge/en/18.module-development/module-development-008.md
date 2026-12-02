# Thiết lập yêu cầu Terraform, provider và cách nhận cấu hình provider

## Mục tiêu

Một module Terraform cần biết phiên bản Terraform CLI nào được hỗ trợ, provider nào cung cấp các resource và data source mà module sử dụng, cùng cách module nhận cấu hình kết nối tới nền tảng đích. Nếu các yêu cầu này không được khai báo rõ, cấu hình có thể hoạt động trên máy của một kỹ sư nhưng thất bại trong CI/CD, hoặc module con có thể kết nối nhầm tài khoản hay region.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương `Xây dựng module`, bài này tập trung vào cách khai báo yêu cầu Terraform/provider và cách truyền provider configuration từ root module tới child module.

Sau khi hoàn thành, bạn có thể:

- Phân biệt `required_version`, `required_providers` và `provider` configuration.
- Khai báo source address và version constraint cho provider.
- Hiểu cách các ràng buộc provider của nhiều module được kết hợp.
- Phân biệt provider configuration mặc định và provider alias.
- Cấp credential qua identity chain của nền tảng thay vì hard-code trong HCL.
- Giải thích cách child module nhận provider configuration từ root module.
- Dùng `providers` map và `configuration_aliases` để truyền nhiều provider alias.
- Thiết kế module tái sử dụng mà không gắn cứng tài khoản, region hoặc credential.

## Ba khái niệm cần phân biệt

Terraform có ba cấu phần thường xuất hiện cạnh nhau nhưng giải quyết ba vấn đề khác nhau:

| Cấu phần | Khai báo ở đâu | Trả lời câu hỏi nào? |
|---|---|---|
| `required_version` | Trong `terraform` block | Phiên bản Terraform CLI nào có thể chạy cấu hình này? |
| `required_providers` | Trong `terraform` block | Module cần provider nào, lấy từ source nào và chấp nhận phiên bản nào? |
| `provider` configuration | Trong `provider` block | Provider sẽ kết nối tới tài khoản, region hoặc endpoint nào và xác thực ra sao? |

Ví dụ:

```hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}
```

`required_version` không chọn phiên bản AWS provider. `required_providers` không chỉ định tài khoản AWS hoặc region. `provider` block không thay thế việc khai báo source và version constraint. Cần có đủ các phần phù hợp với module đang xây dựng.

## Khai báo phiên bản Terraform CLI bằng required_version

`required_version` xác định dải phiên bản Terraform CLI mà cấu hình hỗ trợ. Đây là ràng buộc ở cấp Terraform core, không phải provider:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
```

Ví dụ cho phép Terraform từ 1.6.0 trở lên nhưng chưa chấp nhận phiên bản 2.0.0. Khi CLI hiện tại không thỏa ràng buộc, Terraform dừng và báo lỗi trước khi tiếp tục thao tác.

Các toán tử constraint thường gặp:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| `=` | Chỉ chấp nhận đúng phiên bản | `= 1.6.6` |
| `!=` | Loại trừ một phiên bản | `!= 1.7.0` |
| `>` / `>=` | Lớn hơn / lớn hơn hoặc bằng | `>= 1.6.0` |
| `<` / `<=` | Nhỏ hơn / nhỏ hơn hoặc bằng | `< 2.0.0` |
| `~>` | Pessimistic constraint, giới hạn theo phần phiên bản được chỉ định | `~> 1.6.0` |

Phân biệt `~> 1.6.0` và `~> 1.6`: dạng đầu cho phép các bản vá từ 1.6.0 nhưng không lên 1.7.0; dạng sau cho phép các phiên bản trong nhánh 1.x bắt đầu từ 1.6.0 nhưng không lên 2.0.0. Hãy chọn ràng buộc dựa trên mức tương thích đã kiểm thử.

`required_version` là một phần của hợp đồng module. Với module dùng trong nhiều dự án, tránh đặt ràng buộc quá hẹp nếu không cần tính năng mới; nhưng cũng không khai báo hỗ trợ một dải phiên bản rộng hơn mức module thực sự tương thích. Trong CI/CD, cố định phiên bản CLI của job và kiểm tra nó thỏa ràng buộc của cấu hình.

## Khai báo provider bằng required_providers

Mỗi module cần khai báo các provider mà module đó trực tiếp sử dụng. Khối `required_providers` nằm trong `terraform` block:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

Trong ví dụ:

- `aws` là local provider name mà module dùng trong các block resource, data source và provider configuration.
- `source` xác định địa chỉ provider trên registry hoặc nguồn provider được hỗ trợ.
- `version` là ràng buộc phiên bản mà module chấp nhận.

Địa chỉ `hashicorp/aws` được hiểu theo dạng `registry.terraform.io/hashicorp/aws`. Nên khai báo source rõ ràng thay vì phụ thuộc vào cách Terraform suy đoán provider theo tên resource.

Provider khác có thể dùng source address khác:

```hcl
terraform {
  required_providers {
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}
```

Tên local provider thường được đặt theo tên ngắn dễ nhận biết, ví dụ `aws`, `azurerm`, `google`, `random`. Nếu local name khác với prefix của resource type, cần khai báo mapping rõ ràng trong `required_providers`; tên local phải được dùng nhất quán khi tham chiếu provider trong module.

### Version constraint và lock file

Version constraint mô tả tập phiên bản được chấp nhận; nó không nhất thiết chọn một phiên bản duy nhất. Khi chạy `terraform init`, Terraform tìm phiên bản thỏa tất cả constraint và ghi lựa chọn cùng checksum vào `.terraform.lock.hcl`.

Ví dụ:

```hcl
aws = {
  source  = "hashicorp/aws"
  version = "~> 5.0"
}
```

`~> 5.0` cho phép phiên bản từ 5.0.0 đến trước 6.0.0. Lock file giữ lại phiên bản cụ thể đã được chọn để những lần khởi tạo sau có thể cài lại cùng gói provider. Hãy commit `.terraform.lock.hcl` của root module vào Git để nhóm và pipeline dùng cùng lựa chọn provider.

Khi nhiều module trong cùng cấu hình khai báo constraint cho cùng một provider source, Terraform phải chọn một phiên bản thỏa tất cả ràng buộc. Ví dụ root module chấp nhận `~> 5.0`, còn một child module yêu cầu `>= 5.20.0`; Terraform cần chọn phiên bản nằm trong phần giao của hai tập constraint. Nếu không có phiên bản thỏa mãn, `terraform init` sẽ báo xung đột dependency.

Mỗi module phải tự khai báo `required_providers` cho provider mà nó dùng. Provider configuration có thể được truyền từ root xuống child module, nhưng khai báo yêu cầu provider của root không tự động thay thế khai báo yêu cầu provider trong child module.

## Provider configuration xác định cách kết nối

Sau khi khai báo provider source và version, cấu hình `provider` xác định cách plugin làm việc với nền tảng đích. Ví dụ AWS:

```hcl
variable "aws_region" {
  description = "Region triển khai tài nguyên."
  type        = string
  default     = "ap-southeast-1"
}

provider "aws" {
  region = var.aws_region
}
```

Các tham số provider có thể gồm region, endpoint, profile, assume role hoặc những thiết lập đặc thù của provider. Hãy tham khảo tài liệu của provider cho từng tham số; không phải provider nào cũng có cùng cấu trúc cấu hình.

Provider configuration thường được đặt trong root module để root quyết định tài khoản, region và identity của lần triển khai. Các module con nên nhận cấu hình provider từ module gọi, nhờ vậy module có thể tái sử dụng ở nhiều tài khoản hoặc môi trường.

Provider configuration có thể sử dụng input variables và một số biểu thức có giá trị xác định trước khi Terraform thực hiện thao tác resource. Không thể cấu hình provider dựa trên thuộc tính của resource chỉ được tạo sau apply, vì Terraform cần khởi tạo provider trước khi có thể quản lý resource đó.

## Nhận credential từ môi trường thực thi

Không hard-code access key, client secret hoặc password trong provider block. Provider thường hỗ trợ credential chain từ môi trường chạy, chẳng hạn:

- Workload identity hoặc OIDC federation của CI/CD.
- IAM role hoặc managed identity gắn với máy chạy.
- Profile được cấu hình sẵn trên máy phát triển.
- Biến môi trường hoặc secret store được nền tảng inject khi chạy.

Ví dụ AWS provider sử dụng assume role:

```hcl
variable "deployment_role_arn" {
  description = "Role mà Terraform sẽ assume để triển khai."
  type        = string
}

provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.deployment_role_arn
  }
}
```

Credential gốc để gọi STS được lấy từ credential chain của AWS SDK/provider. `deployment_role_arn` chỉ xác định role đích; nó không phải secret. Job CI cần được cấp quyền assume role đó và role đích cần có quyền thao tác đúng phạm vi.

Không đưa access key vào file `.tfvars` được commit, command line hoặc log. Dùng identity tạm thời và least privilege; tách quyền đọc state/plan với quyền thay đổi tài nguyên khi kiến trúc pipeline yêu cầu.

## Provider mặc định và provider alias

Một module có thể có nhiều cấu hình cho cùng một provider, ví dụ hai AWS region hoặc hai account. Provider configuration không alias là cấu hình mặc định; cấu hình có `alias` tạo một tên riêng.

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "dr"
  region = "ap-southeast-2"
}
```

Resource mặc định dùng provider configuration mặc định. Muốn dùng alias, chỉ định `provider` meta-argument:

```hcl
resource "aws_s3_bucket" "primary_logs" {
  bucket = var.primary_logs_bucket
}

resource "aws_s3_bucket" "dr_logs" {
  provider = aws.dr
  bucket   = var.dr_logs_bucket
}
```

Data source cũng có thể chỉ định alias:

```hcl
data "aws_caller_identity" "dr" {
  provider = aws.dr
}

data "aws_region" "dr" {
  provider = aws.dr
}
```

Alias giúp phân biệt rõ resource được tạo ở provider configuration nào. Khi review plan nhiều account/region, cần đối chiếu resource với provider alias thay vì chỉ đọc một biến region ở root.

Nếu mọi provider block đều có alias, Terraform có thể tạo một cấu hình mặc định ngầm định nhưng rỗng. Resource không chỉ định alias có thể dùng cấu hình rỗng này và gặp lỗi thiếu region hoặc credential. Hãy khai báo provider mặc định tường minh khi cấu hình có resource cần dùng default provider.

Provider block không hỗ trợ `count` hoặc `for_each` để tạo hàng loạt provider configuration. Khi cần nhiều account hoặc region, khai báo các alias cụ thể và truyền chúng tới resource/module phù hợp.

## Cách child module nhận provider mặc định

Child module khai báo provider requirement của chính nó nhưng thường không tự cấu hình tài khoản hoặc region. Khi module call không có thuộc tính `providers`, Terraform tự động truyền provider configuration mặc định tương ứng từ parent module xuống child module.

Ví dụ child module `modules/network` khai báo:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

resource "aws_vpc" "this" {
  cidr_block = var.vpc_cidr
}
```

Root module cấu hình provider và gọi child module:

```hcl
provider "aws" {
  region = var.aws_region
}

module "network" {
  source   = "./modules/network"
  vpc_cidr = var.vpc_cidr
}
```

Child module nhận default `aws` configuration từ root module. Nó không cần khai báo lại region hoặc credential. Khi dùng cách này, module có thể được gọi từ nhiều root module với các cấu hình provider khác nhau.

Điều quan trọng là child module vẫn phải khai báo `required_providers` để Terraform biết local name và source address mà module sử dụng. Việc kế thừa provider configuration không đồng nghĩa kế thừa provider requirement.

## Truyền provider alias bằng providers map

Provider alias không tự động được kế thừa như default provider configuration. Nếu child module cần hai cấu hình AWS, chẳng hạn một account nguồn và một account đích, child module phải khai báo các alias mà nó mong đợi bằng `configuration_aliases`.

Trong `modules/replication/versions.tf`:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"

      configuration_aliases = [aws.src, aws.dst]
    }
  }
}
```

Trong child module, khai báo input cho tên bucket đích và chọn provider configuration tương ứng:

```hcl
variable "destination_bucket_name" {
  description = "Tên bucket đích trong tài khoản recovery."
  type        = string
}

resource "aws_s3_bucket" "destination" {
  provider = aws.dst
  bucket   = var.destination_bucket_name
}

data "aws_caller_identity" "source" {
  provider = aws.src
}
```

Root module khai báo hai provider alias và ánh xạ vào child module:

```hcl
provider "aws" {
  alias  = "primary"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "recovery"
  region = "ap-southeast-2"
}

module "replication" {
  source = "./modules/replication"

  destination_bucket_name = var.destination_bucket_name

  providers = {
    aws.src = aws.primary
    aws.dst = aws.recovery
  }
}
```

Trong `providers` map:

- Vế trái là tên provider configuration mà child module khai báo và sử dụng.
- Vế phải là provider configuration có sẵn trong parent/root module.
- `configuration_aliases` trong child module khai báo những alias mà module có thể nhận.

Khi một module call có `providers` map, hãy ánh xạ đầy đủ các provider configuration mà child module cần; không dựa vào giả định rằng các alias sẽ tự được truyền. Cách khai báo tường minh giúp reviewer thấy rõ module đang nhận provider nào.

## Child module nên khai báo requirement, không gắn cứng provider configuration

Trong module tái sử dụng, tránh đặt provider configuration có credential hoặc region cố định bên trong child module. Hãy khai báo `required_providers` và nhận provider configuration từ parent.

Thiết kế này có lợi vì:

- Cùng một module có thể được gọi ở nhiều account hoặc region.
- Root module giữ quyền quyết định identity và phạm vi triển khai.
- Credential không bị đóng gói trong source module.
- Provider alias có thể được truyền rõ ràng khi cần thao tác đa tài khoản.
- Module dễ được kiểm thử trong môi trường riêng.

Các module cũ có thể chứa `provider` block bên trong child module. Đây là kiểu module legacy, có thể hạn chế việc dùng `count`, `for_each` hoặc `depends_on` trên module call. Khi phát triển module mới, hãy chuyển provider configuration lên root module và truyền xuống qua cơ chế kế thừa hoặc `providers` map.

## Cấu hình provider và cấu hình module là hai hợp đồng khác nhau

Input variable của module mô tả dữ liệu nghiệp vụ mà module cần, ví dụ CIDR, tên bucket hoặc instance type. Provider configuration mô tả cách Terraform kết nối và xác thực với nền tảng. Không nên biến credential thành input variable thông thường chỉ để truyền từ module cha xuống module con.

| Nội dung | Nên đặt ở đâu? | Ví dụ |
|---|---|---|
| CIDR, instance type, tên dịch vụ | Input variable của module | `var.vpc_cidr`, `var.instance_type` |
| Region, endpoint, assume role | Provider configuration ở root | `provider "aws" { region = var.aws_region }` |
| Provider source và version | `required_providers` trong từng module | `source = "hashicorp/aws"` |
| Credential tạm thời | Workload identity, environment hoặc secret store | OIDC/IAM role |
| Provider alias cần dùng trong child module | `configuration_aliases` và `providers` map | `aws.src`, `aws.dst` |

Nếu module cần một ID tài nguyên do module khác tạo, hãy truyền ID qua input/output. Nếu module cần một provider configuration để tạo tài nguyên, hãy truyền provider qua `providers` map. Hai cơ chế phục vụ hai loại dependency khác nhau.

## Kiểm tra provider requirements và cấu hình

Sau khi khai báo provider và module, thực hiện các bước kiểm tra tại root module:

```shell
terraform init
terraform providers
terraform validate
terraform plan
```

Ý nghĩa:

- `terraform init` tải provider/module và giải quyết dependency version.
- `terraform providers` hiển thị các provider requirements được sử dụng bởi cấu hình và state, hữu ích khi kiểm tra nguồn provider theo module.
- `terraform validate` kiểm tra cấu trúc và tính nhất quán của cấu hình.
- `terraform plan` kiểm tra các giá trị cấu hình và cho thấy provider sẽ được dùng để đọc hoặc thay đổi tài nguyên.

Khi có nhiều alias, nên thêm output hoặc data source kiểm tra danh tính phù hợp với từng provider configuration. Ví dụ `aws_caller_identity` có thể xác nhận account ID mà một alias đang sử dụng. Không chỉ dựa vào tên alias như `prod` hoặc `dr`; alias là tên do cấu hình đặt, không chứng minh credential thực tế đang ở account tương ứng.

Trong CI/CD, pin phiên bản Terraform CLI, commit `.terraform.lock.hcl`, cấp credential tạm thời và giới hạn quyền provider theo môi trường. Không dùng `terraform init -upgrade` vô điều kiện trong mọi job nếu mục tiêu là cài lại dependency đã được review.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `Failed to query available provider packages` | Source address sai, registry không truy cập được hoặc version constraint không có phiên bản phù hợp | Kiểm tra `source`, constraint, network và provider mirror |
| Xung đột provider version giữa module | Các constraint trong root và child module không có phần giao | Kiểm tra requirement từng module và chọn dải tương thích chung |
| `Provider configuration not present` | Resource trong state cần provider alias đã bị xóa hoặc chưa được truyền | Khôi phục cấu hình provider phù hợp, xử lý resource/state rồi mới gỡ alias |
| Child module không nhận được alias | Alias chưa khai báo trong `configuration_aliases` hoặc thiếu mapping | Khai báo alias trong child và truyền qua `providers` map |
| Resource dùng sai region | Không chỉ định alias hoặc module nhận nhầm provider configuration | Kiểm tra `provider` meta-argument và mapping ở module call |
| Thiếu credential hoặc AccessDenied | Runner chưa có identity phù hợp hoặc role thiếu quyền | Cấp workload identity/role và quyền tối thiểu; không hard-code key |
| Child module có provider block riêng và không dùng được `for_each` | Module sử dụng legacy embedded provider configuration | Chuyển provider configuration lên root và truyền xuống child module |
| Provider default bị rỗng | Tất cả provider block đều khai báo alias nhưng resource dùng default | Khai báo default provider configuration tường minh hoặc gán alias cho resource |

Khi chẩn đoán, lần lượt kiểm tra provider source/version, lock file, provider configuration, credential chain, alias và mapping tại module call. Các lỗi dependency khi init khác với lỗi xác thực khi provider gọi API; xác định đúng lớp sẽ giúp sửa nhanh hơn.

## Bài tự kiểm tra

1. `required_version` khác `required_providers` ở điểm nào?
2. `source` trong provider requirement xác định điều gì?
3. Vì sao mỗi child module phải khai báo provider requirement dù provider configuration được kế thừa từ root?
4. Provider alias khác default provider configuration như thế nào?
5. `configuration_aliases` có vai trò gì trong child module?
6. Trong `providers` map, vế trái và vế phải đại diện cho provider configuration nào?
7. Vì sao không nên hard-code credential hoặc region production trong một child module tái sử dụng?

Bạn hoàn thành bài khi có thể khai báo yêu cầu Terraform/provider, cấu hình provider mặc định và alias ở root module, truyền các cấu hình đó xuống child module đúng cách, và giải thích được nguồn credential mà provider sử dụng.

Trong module Terraform, hãy để mỗi module khai báo provider requirement mà nó trực tiếp sử dụng, còn root module quyết định provider configuration và identity triển khai. Dùng kế thừa cho default provider khi phù hợp, `configuration_aliases` cùng `providers` map cho trường hợp nhiều alias, và quản lý dependency bằng version constraint cùng lock file để cấu hình có thể tái lập trong môi trường phát triển lẫn CI/CD.
