# Quản lý module dùng nhiều provider và yêu cầu configuration_aliases

**Chương: Thiết kế module nâng cao**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Khi một năng lực hạ tầng cần triển khai trên nhiều region, account, subscription hoặc nền tảng cloud, module có thể cần nhiều cấu hình provider cùng lúc. Terraform hỗ trợ trường hợp này thông qua provider alias, đối số **providers** của module và khai báo **configuration_aliases** trong **required_providers**.

Thiết kế đúng giúp module dùng được với nhiều cấu hình xác thực mà vẫn giữ quyền kiểm soát provider ở root module. Thiết kế sai có thể khiến module gọi nhầm account hoặc region, không tìm thấy resource trong state, tạo tài nguyên trùng lặp hoặc không thể destroy những đối tượng đã được quản lý.

Bài học này tập trung vào cách khai báo provider requirements, phân biệt nhiều provider type với nhiều cấu hình của cùng provider, truyền alias vào child module, chuyển tiếp provider qua module lồng nhau và quản lý thay đổi provider configuration an toàn.

## 1. Phân biệt provider type và provider configuration

Terraform cần biết hai thông tin riêng:

- **Provider type:** plugin dùng để giao tiếp với một nền tảng hoặc dịch vụ, ví dụ hashicorp/aws, hashicorp/azurerm hoặc hashicorp/google.
- **Provider configuration:** một cấu hình cụ thể của provider type, gồm các thông tin như region, account, endpoint và cơ chế xác thực.

Một provider type có thể có nhiều cấu hình. Ví dụ, cùng AWS provider có thể kết nối tới hai region hoặc hai AWS account khác nhau. Mỗi cấu hình có thể được đặt một alias để resource và module chọn đúng nơi thực thi.

~~~hcl
provider "aws" {
  alias  = "primary"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-southeast-2"
}
~~~

Hai block trên vẫn sử dụng cùng provider type hashicorp/aws; primary và secondary là tên của hai provider configuration. Chúng không phải hai plugin hoặc hai provider source độc lập.

Provider configuration chứa credential hoặc thông tin định tuyến có thể quyết định Terraform tác động vào môi trường nào. Vì vậy, cần đặt tên alias theo vai trò hoặc phạm vi dễ hiểu và quản lý quyền xác thực ở một nơi có kiểm soát.

## 2. Provider local name và provider source address

Trong khối required_providers, Terraform ánh xạ một local name sang provider source address:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0.0"
    }
  }
}
~~~

Trong ví dụ:

- aws là local name mà module dùng trong HCL.
- hashicorp/aws là source address xác định provider plugin.
- version là ràng buộc phiên bản mà module chấp nhận.

Alias được gắn với local name. Ví dụ aws.primary nghĩa là provider configuration có alias primary của local provider name aws.

Nếu module dùng nhiều provider type, mỗi type cần được khai báo riêng:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0.0"
    }

    azurerm = {
      source  = "hashicorp/azurerm"
      version = ">= 3.0.0"
    }
  }
}
~~~

Việc dùng hai provider type khác nhau không tự động yêu cầu configuration_aliases. Thuộc tính này cần khi child module tham chiếu các cấu hình có alias, chẳng hạn aws.primary và aws.secondary.

## 3. Alias được dùng như thế nào?

Trong một module, resource hoặc data source có thể chỉ định provider configuration qua meta-argument provider.

~~~hcl
resource "aws_vpc" "primary" {
  provider   = aws.primary
  cidr_block = "10.140.0.0/16"
}

resource "aws_vpc" "secondary" {
  provider   = aws.secondary
  cidr_block = "10.150.0.0/16"
}

data "aws_caller_identity" "primary" {
  provider = aws.primary
}

data "aws_caller_identity" "secondary" {
  provider = aws.secondary
}
~~~

Resource VPC thứ nhất dùng cấu hình aws.primary; resource thứ hai dùng aws.secondary. Hai data source cũng chọn cấu hình tương ứng để đọc account identity.

Nếu bỏ provider khỏi resource, Terraform dùng provider configuration mặc định của local provider name đó trong module. Provider configuration có alias không tự trở thành mặc định.

Hãy chọn provider rõ ràng cho resource cần triển khai ở account hoặc region cụ thể. Việc chỉ dựa vào tên resource hoặc input region không làm Terraform tự chọn alias.

## 4. Khi nào child module cần configuration_aliases?

Child module có thể khai báo provider requirement và dùng cấu hình mặc định được kế thừa từ caller. Tuy nhiên, provider configuration có alias không được tự động kế thừa. Nếu child module cần tham chiếu alias, nó phải khai báo các alias đó trong configuration_aliases.

Ví dụ child module cần hai cấu hình AWS:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0.0"

      configuration_aliases = [
        aws.primary,
        aws.secondary
      ]
    }
  }
}
~~~

Khai báo này thông báo rằng module cần hai provider configuration thuộc local provider name aws, với alias primary và secondary. Nó không tạo credential, region hoặc account. Các cấu hình thực tế phải được module gọi truyền vào.

Nếu child module chỉ dùng provider mặc định aws, không cần khai báo configuration_aliases cho aws. Nếu child module dùng alias chưa được khai báo, Terraform sẽ báo lỗi cấu hình provider khi khởi tạo hoặc kiểm tra module.

Child module tái sử dụng thường không nên chứa block provider để tự cấu hình credential hoặc region. Các module kiểu cũ có provider configuration riêng bên trong cũng không tương thích với meta-argument count, for_each và depends_on ở module call. Hãy chuyển provider configuration lên root module rồi truyền vào qua providers.

## 5. Truyền provider configuration bằng providers meta-argument

Root module khai báo provider configuration thực tế và truyền chúng vào child module qua providers:

~~~hcl
provider "aws" {
  alias  = "primary"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-southeast-2"
}

module "regional_network" {
  source = "./modules/regional-network"

  providers = {
    aws.primary   = aws.primary
    aws.secondary = aws.secondary
  }

  primary_vpc_cidr   = "10.140.0.0/16"
  secondary_vpc_cidr = "10.150.0.0/16"
}
~~~

Vế trái của mapping là provider configuration mà child module khai báo cần dùng. Vế phải là provider configuration đã được root module định nghĩa.

Trong ví dụ, aws.primary của child được nối với aws.primary của root; aws.secondary của child được nối với aws.secondary của root. Nhờ đó child module có thể dùng cả hai cấu hình mà không cần biết credential được lấy từ đâu.

Khi dùng providers trên module block, hãy khai báo đầy đủ các provider configuration mà child module yêu cầu. Việc truyền provider tường minh thay thế cơ chế tự động kế thừa cho module call đó. Nếu child module còn dùng provider mặc định, cũng cần ánh xạ provider mặc định tương ứng.

## 6. Ví dụ hoàn chỉnh: module triển khai hai VPC ở hai region

Một module có thể tạo hai VPC ở hai region để minh họa cách sử dụng nhiều cấu hình cùng provider. Ví dụ này tập trung vào provider wiring; các CIDR và region chỉ mang tính minh họa.

### 6.1. Cấu trúc thư mục

~~~text
terraform/
├── main.tf
├── variables.tf
├── versions.tf
└── modules/
    └── regional-network/
        ├── main.tf
        ├── variables.tf
        ├── outputs.tf
        └── versions.tf
~~~

### 6.2. Khai báo provider requirements trong child module

File modules/regional-network/versions.tf:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0.0"

      configuration_aliases = [
        aws.primary,
        aws.secondary
      ]
    }
  }
}
~~~

Child module yêu cầu AWS provider và khai báo hai alias. Module không chứa block provider aws để cấu hình credential hoặc region.

### 6.3. Khai báo input

File modules/regional-network/variables.tf:

~~~hcl
variable "name" {
  description = "Logical name for the network pair"
  type        = string
}

variable "primary_vpc_cidr" {
  description = "CIDR block for the primary VPC"
  type        = string
}

variable "secondary_vpc_cidr" {
  description = "CIDR block for the secondary VPC"
  type        = string
}
~~~

Region và credential không phải input variable trong ví dụ. Chúng thuộc provider configuration ở root module. Cách tách này giúp module không phải tự xác thực hoặc tự chọn account bằng logic HCL.

### 6.4. Chọn provider cho từng resource

File modules/regional-network/main.tf:

~~~hcl
resource "aws_vpc" "primary" {
  provider   = aws.primary
  cidr_block = var.primary_vpc_cidr

  tags = {
    Name = format("%s-primary", var.name)
    Role = "primary"
  }
}

resource "aws_vpc" "secondary" {
  provider   = aws.secondary
  cidr_block = var.secondary_vpc_cidr

  tags = {
    Name = format("%s-secondary", var.name)
    Role = "secondary"
  }
}

data "aws_caller_identity" "primary" {
  provider = aws.primary
}

data "aws_caller_identity" "secondary" {
  provider = aws.secondary
}
~~~

Hai resource VPC chọn provider configuration riêng. Hai data source giúp quan sát account identity mà mỗi alias đang sử dụng; chúng hữu ích khi kiểm tra wiring trước khi triển khai resource quan trọng.

### 6.5. Công bố output

File modules/regional-network/outputs.tf:

~~~hcl
output "primary_vpc_id" {
  description = "VPC ID in the primary provider configuration"
  value       = aws_vpc.primary.id
}

output "secondary_vpc_id" {
  description = "VPC ID in the secondary provider configuration"
  value       = aws_vpc.secondary.id
}

output "account_ids" {
  description = "AWS account IDs used by each provider configuration"
  value = {
    primary   = data.aws_caller_identity.primary.account_id
    secondary = data.aws_caller_identity.secondary.account_id
  }
}
~~~

Output công bố các giá trị cần thiết để root module hoặc module khác tích hợp. Không xuất credential hoặc secret của provider.

### 6.6. Cấu hình provider và gọi child module

File root versions.tf:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

File root main.tf:

~~~hcl
provider "aws" {
  alias  = "primary"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-southeast-2"
}

module "regional_network" {
  source = "./modules/regional-network"

  providers = {
    aws.primary   = aws.primary
    aws.secondary = aws.secondary
  }

  name                = "orders"
  primary_vpc_cidr    = "10.140.0.0/16"
  secondary_vpc_cidr  = "10.150.0.0/16"
}

output "regional_vpc_ids" {
  value = {
    primary   = module.regional_network.primary_vpc_id
    secondary = module.regional_network.secondary_vpc_id
  }
}

output "provider_account_ids" {
  value = module.regional_network.account_ids
}
~~~

Root module là nơi chọn region và cung cấp provider configurations. Child module chỉ biết hai alias đã được khai báo trong configuration_aliases; nó không cần chứa thông tin xác thực cụ thể.

Trong môi trường thật, hãy cấp quyền cho mỗi provider configuration đúng account và region, ưu tiên role hoặc workload identity. Không dựa vào tên alias để suy luận danh tính account; hãy kiểm tra account ID và quyền thực tế.

## 7. Dùng nhiều provider type trong cùng một module

Một module cũng có thể cần nhiều provider type khác nhau, ví dụ AWS để tạo network và Kubernetes provider để cấu hình cluster. Đây là trường hợp khác với hai alias của cùng một provider.

Child module có thể khai báo:

~~~hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }

    kubernetes = {
      source = "hashicorp/kubernetes"
    }
  }
}
~~~

Root module truyền hai provider configuration:

~~~hcl
module "application_platform" {
  source = "./modules/application-platform"

  providers = {
    aws        = aws.platform
    kubernetes = kubernetes.cluster
  }
}
~~~

Trong ví dụ này, child module dùng provider mặc định theo local name aws và kubernetes, nhưng root ánh xạ chúng tới các cấu hình cụ thể có alias platform và cluster.

Nếu child module cần hai cấu hình Kubernetes có alias, chẳng hạn kubernetes.management và kubernetes.workload, nó cũng phải khai báo các alias tương ứng trong configuration_aliases.

## 8. Khi child module cần cả default provider và aliases

Một child module có thể dùng cấu hình mặc định và một hoặc nhiều alias của cùng provider. Ví dụ module tạo resource ở region mặc định và đọc dữ liệu ở region phụ:

~~~hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
      configuration_aliases = [
        aws.audit
      ]
    }
  }
}

variable "bucket_name" {
  description = "Name of the application bucket"
  type        = string
}

resource "aws_s3_bucket" "application" {
  bucket = var.bucket_name
}

data "aws_caller_identity" "audit" {
  provider = aws.audit
}
~~~

Khi gọi module, root cần ánh xạ cả provider mặc định và alias:

~~~hcl
provider "aws" {
  alias  = "primary"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "audit"
  region = "ap-southeast-2"
}

module "storage" {
  source = "./modules/storage"

  providers = {
    aws       = aws.primary
    aws.audit = aws.audit
  }

  bucket_name = "company-application-data"
}
~~~

aws ở vế trái là cấu hình mặc định mà child module sử dụng. aws.audit là alias mà child module khai báo trong configuration_aliases. Cả hai đều được nối tới provider configuration do root module quản lý.

## 9. Chuyển tiếp provider qua module lồng nhau

Khi một child module gọi module con khác, provider alias không tự đi xuyên qua mọi tầng. Module trung gian phải khai báo các alias mà nó cần nhận, rồi chuyển tiếp chúng bằng providers trong module call tiếp theo.

Ví dụ cấu trúc:

~~~text
root module
  └── platform module
        └── regional-network module
~~~

Root module truyền hai alias vào platform:

~~~hcl
module "platform" {
  source = "./modules/platform"

  providers = {
    aws.primary   = aws.primary
    aws.secondary = aws.secondary
  }
}
~~~

Module platform phải khai báo yêu cầu:

~~~hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
      configuration_aliases = [
        aws.primary,
        aws.secondary
      ]
    }
  }
}
~~~

Sau đó module platform chuyển tiếp các alias tới module con:

~~~hcl
module "regional_network" {
  source = "../regional-network"

  providers = {
    aws.primary   = aws.primary
    aws.secondary = aws.secondary
  }
}
~~~

Module trung gian không cần tạo lại provider configuration. Nó chỉ nhận và chuyển tiếp các cấu hình đã được root quản lý. Nếu bỏ một alias trong quá trình chuyển tiếp, module con có thể báo thiếu provider configuration hoặc dùng sai cấu hình mặc định nếu giao diện không được khai báo rõ.

## 10. Provider configuration không phải input variable

Không truyền tên provider alias dưới dạng string:

~~~hcl
variable "provider_name" {
  type    = string
  default = "aws.secondary"
}
~~~

Không thể dùng giá trị string này như một tham chiếu provider. Provider meta-argument không nhận chuỗi alias động.

Provider configuration được nối bằng tham chiếu tĩnh trong providers map hoặc provider meta-argument. Nó không phải dữ liệu thông thường để tính toán bằng conditional, local hoặc for_each.

Nếu cần triển khai nhiều instance của module ở các region khác nhau, có thể tạo các module call riêng với mapping tĩnh cho từng alias. Không thể tạo provider alias động theo từng phần tử của map rồi chọn bằng biểu thức như aws[each.key].

Ví dụ hai module call:

~~~hcl
module "network_primary" {
  source = "./modules/regional-network"

  providers = {
    aws.primary   = aws.primary
    aws.secondary = aws.secondary
  }

  name               = "primary"
  primary_vpc_cidr   = "10.160.0.0/16"
  secondary_vpc_cidr = "10.161.0.0/16"
}

module "network_recovery" {
  source = "./modules/regional-network"

  providers = {
    aws.primary   = aws.secondary
    aws.secondary = aws.primary
  }

  name               = "recovery"
  primary_vpc_cidr   = "10.170.0.0/16"
  secondary_vpc_cidr = "10.171.0.0/16"
}
~~~

Ví dụ đảo mapping để minh họa tính tường minh; trong thực tế chỉ thực hiện khi vai trò và account/region đích đã được xác nhận. Một mapping sai có thể khiến Terraform thao tác lên môi trường không mong muốn.

## 11. Provider alias và state

Terraform ghi nhận provider configuration liên quan tới resource đã được quản lý. Vì vậy, provider configuration cần tiếp tục tồn tại trong khi state còn resource cần dùng cấu hình đó để refresh, update hoặc destroy.

Một số tình huống rủi ro:

- Xóa provider alias khỏi root module khi resource vẫn còn trong state.
- Đổi mapping của alias từ account cũ sang account mới mà không kiểm tra resource.
- Xóa module call hoặc thay đổi provider wiring trong khi resource cũ vẫn cần được quản lý.
- Đổi tên alias nhưng không giữ cấu hình cũ trong giai đoạn chuyển tiếp.

Nếu Terraform cần destroy resource nhưng provider configuration từng quản lý resource đó không còn, thao tác có thể thất bại vì Terraform không có cấu hình phù hợp để gọi API.

Quy trình an toàn khi ngừng một alias:

1. Xác định các resource và module instance đang dùng alias đó.
2. Chuyển hoặc destroy các resource theo kế hoạch đã review.
3. Chạy plan và xác nhận không còn resource cần provider configuration cũ.
4. Chỉ sau đó mới xóa provider configuration hoặc alias không còn sử dụng.

Không nhầm việc đổi alias với terraform state replace-provider. Lệnh replace-provider thay đổi địa chỉ provider source trong state, chẳng hạn chuyển từ một provider source sang source khác; nó không phải công cụ tổng quát để đổi tên alias của provider configuration.

## 12. Quản lý phiên bản provider trong module dùng nhiều alias

Provider type chỉ được cài đặt một phiên bản được chọn cho toàn bộ module tree của một root configuration. Các ràng buộc version trong root module và child module được kết hợp để tìm phiên bản thỏa mãn tất cả yêu cầu.

Ví dụ child module có thể yêu cầu:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0.0, < 6.0.0"
      configuration_aliases = [
        aws.primary,
        aws.secondary
      ]
    }
  }
}
~~~

Root module có thể giới hạn phạm vi tương thích chặt hơn:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

Alias không cài thêm một bản provider khác. aws.primary và aws.secondary dùng cùng provider plugin version, nhưng mỗi alias có cấu hình riêng.

File .terraform.lock.hcl của root module ghi nhận phiên bản provider đã được chọn và checksum tương ứng. Hãy review thay đổi lock file khi nâng cấp provider; không xóa lock file chỉ để xử lý lỗi alias hoặc mapping.

## 13. Thiết kế tên alias và hợp đồng module

Tên alias nên thể hiện vai trò ổn định thay vì chỉ dùng tên ngắn khó hiểu. Ví dụ:

| Tên alias | Ý nghĩa |
|---|---|
| aws.primary | Account/region chính |
| aws.secondary | Account/region phụ hoặc dự phòng |
| aws.security | Account quản lý bảo mật |
| aws.audit | Account hoặc phạm vi dùng để đọc audit |
| kubernetes.management | Cluster quản trị |
| kubernetes.workload | Cluster chạy workload |

Hãy mô tả trong README:

- Provider type và source address cần thiết.
- Các alias child module yêu cầu.
- Vai trò dự kiến của từng alias.
- Provider mapping mẫu ở root module.
- Quyền API tối thiểu cho từng cấu hình.
- Region, account hoặc subscription cần có.
- Output và các giả định liên quan.

Alias là một phần của giao diện module. Đổi tên alias hoặc thay đổi ý nghĩa của alias có thể buộc mọi consumer cập nhật provider mapping. Hãy xem đó là thay đổi giao diện cần thông báo và kiểm thử.

## 14. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Child module dùng aws.secondary nhưng không khai báo alias | Thiếu configuration_aliases | Khai báo alias trong required_providers |
| Child module có alias nhưng module call không truyền | Provider alias không được tự động kế thừa | Thêm mapping trong providers |
| Mapping dùng sai vế trái | Vế trái không khớp local provider name/alias của child | Đối chiếu required_providers của child |
| Chỉ truyền aliases nhưng child còn dùng provider mặc định | Module call thiếu mapping default khi providers được chỉ định | Truyền đầy đủ provider configurations cần thiết |
| Đặt block provider trong child module tái sử dụng | Module tự sở hữu credential và khó composition | Đưa provider configuration lên root |
| Dùng provider alias như string variable | Provider meta-argument cần tham chiếu tĩnh | Dùng providers mapping hoặc module call riêng |
| Cho rằng hai alias có thể dùng hai version provider khác nhau | Alias là nhiều cấu hình của cùng provider type | Quản lý version ở required_providers |
| Đổi alias khi resource còn trong state | Terraform có thể mất provider configuration cần thiết | Chuyển/destroy resource trước khi bỏ alias |
| Mapping nhầm account hoặc region | Resource được tạo hoặc đọc ở môi trường sai | Kiểm tra caller identity, region và plan |
| Module lồng nhau không chuyển tiếp alias | Module con không nhận được provider configuration | Khai báo alias và forward qua từng tầng |

## 15. Quy trình kiểm tra module dùng nhiều provider

Trước khi sử dụng module có nhiều provider configuration:

1. Xác định mọi provider type và source address module cần.
2. Đọc required_providers của child module để biết các local name và alias.
3. Xác nhận configuration_aliases liệt kê đầy đủ alias mà child tham chiếu.
4. Kiểm tra root module có cấu hình provider cho từng account, region hoặc endpoint cần dùng.
5. Kiểm tra mapping trong providers của từng module call.
6. Nếu có module lồng nhau, kiểm tra alias được chuyển tiếp qua từng tầng.
7. Kiểm tra provider version constraints có giao nhau và lock file nhất quán.
8. Chạy terraform init, terraform validate và terraform plan trong môi trường an toàn.
9. Kiểm tra account identity, region và địa chỉ resource trong plan.
10. Review các thay đổi state trước khi đổi hoặc loại bỏ provider configuration.

Các lệnh kiểm tra thường dùng:

~~~bash
terraform init
terraform providers
terraform validate
terraform plan
~~~

Lệnh terraform providers giúp quan sát provider requirements và source address trong module tree. Nó không tự xác minh rằng credential đang trỏ tới đúng account; cần kiểm tra identity và quyền truy cập của từng provider configuration.

## 16. Kết luận

Một module dùng nhiều provider cần tách rõ provider type, provider configuration và provider alias. Child module khai báo source và version trong required_providers; khi cần dùng alias, nó phải liệt kê các cấu hình đó trong configuration_aliases. Root module tạo provider configuration thực tế rồi truyền vào child qua providers map. Module trung gian tiếp tục khai báo và chuyển tiếp alias nếu module con cần dùng.

Provider configuration là một phần của vòng đời resource và state. Hãy giữ provider ownership ở root, dùng mapping tĩnh và rõ ràng, kiểm tra account/region trước khi apply, quản lý version tập trung và chỉ loại bỏ alias sau khi resource không còn phụ thuộc. Những nguyên tắc này giúp module hỗ trợ triển khai đa region hoặc đa account mà vẫn dễ kiểm tra, tái sử dụng và vận hành an toàn.
