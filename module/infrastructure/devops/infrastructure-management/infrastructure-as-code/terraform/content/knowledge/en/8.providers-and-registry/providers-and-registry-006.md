# Truyền provider vào child module và khai báo configuration_aliases

**Chương: Provider và Registry**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Khi một hệ thống được chia thành nhiều module hoặc triển khai trên nhiều vùng, mỗi module cần nhận đúng cấu hình provider để tạo, đọc, cập nhật và xóa tài nguyên trên nền tảng đích. Truyền provider rõ ràng giúp module con tái sử dụng được, tránh cấu hình sai vùng hoặc tài khoản và giữ quyền kiểm soát kết nối ở root module.

Bài học này giải thích cách Terraform kế thừa cấu hình provider mặc định, cách truyền provider qua đối số **providers** của khối **module**, và cách khai báo **configuration_aliases** khi module con cần nhiều cấu hình của cùng một provider. Các ví dụ dùng AWS provider để minh họa triển khai hai VPC ở hai vùng; nguyên tắc tương tự áp dụng cho những provider khác có hỗ trợ nhiều configuration.

## 1. Phân biệt provider requirement và provider configuration

Trước khi truyền provider, cần phân biệt hai khái niệm thường bị gọi chung là “provider”:

- **Provider requirement** xác định module sử dụng provider nào, địa chỉ nguồn của provider và các ràng buộc phiên bản. Phần này được khai báo trong khối **terraform.required_providers**.
- **Provider configuration** chứa các thiết lập để provider kết nối và thao tác với nền tảng, ví dụ region, endpoint, credential hoặc subscription. Phần này được khai báo trong khối **provider**.

Ví dụ:

~~~hcl
terraform {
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
~~~

Khối **required_providers** nói rằng module cần AWS provider từ **hashicorp/aws** với phiên bản tương thích ràng buộc đã khai báo. Khối **provider "aws"** tạo một cấu hình kết nối cụ thể, ở đây là vùng **ap-southeast-1**.

Mỗi module cần khai báo provider requirement mà chính module đó sử dụng. Terraform dùng các yêu cầu này để lựa chọn và cài provider trong quá trình **terraform init**. Provider configuration thường được định nghĩa ở root module và được truyền xuống các module con.

## 2. Provider configuration thuộc về root module

Root module là module tại thư mục nơi người vận hành chạy các lệnh Terraform như **init**, **plan** và **apply**. Đây là nơi phù hợp để quản lý cấu hình kết nối đến các tài khoản, dự án, vùng hoặc endpoint khác nhau.

Một module con có thể khai báo resource và data source cần provider, nhưng module con có thể tái sử dụng không nên tự tạo provider configuration riêng bằng khối **provider**. Thay vào đó, module con khai báo provider requirement và nhận cấu hình từ module gọi nó.

Ví dụ, root module cấu hình AWS:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}
~~~

Nếu module con sử dụng AWS provider và module được gọi theo cơ chế kế thừa mặc định, cấu hình AWS mặc định từ root module có thể được truyền xuống tự động. Module con không cần lặp lại khối **provider "aws"**.

Việc đặt provider configuration bên trong module con có thể gây khó khăn khi module được gọi nhiều lần, khi module sử dụng **count** hoặc **for_each**, hoặc khi cần quản lý vòng đời tài nguyên tập trung ở root. Vì vậy, hãy giữ cấu hình kết nối ở root module và để module con nhận cấu hình cần thiết qua cơ chế kế thừa hoặc ánh xạ tường minh.

## 3. Kế thừa provider configuration mặc định

Khi một khối **module** không có đối số **providers**, Terraform tự động truyền provider configuration mặc định của root module xuống module con cho những provider có cùng local name và cùng provider source.

Root module:

~~~hcl
terraform {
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

module "application_network" {
  source = "./modules/network"

  vpc_cidr = "10.20.0.0/16"
}
~~~

Module con tại **./modules/network**:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}
~~~

Trong ví dụ, resource **aws_vpc.main** trong module con sử dụng cấu hình AWS mặc định được kế thừa từ root module. Module con cần khai báo input variable **vpc_cidr**, nhưng không cần khai báo lại khối provider.

Kế thừa mặc định phù hợp khi module con chỉ cần một cấu hình provider mặc định. Khi module con cần nhiều cấu hình khác nhau của cùng provider, chẳng hạn hai tài khoản hoặc hai vùng AWS, cần khai báo alias và truyền chúng rõ ràng.

## 4. Provider alias ở root module

Một provider có thể có nhiều cấu hình trong cùng root module. Cấu hình không có thuộc tính **alias** là cấu hình mặc định; mỗi cấu hình bổ sung phải có một alias duy nhất.

Ví dụ:

~~~hcl
variable "primary_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "replica_region" {
  type    = string
  default = "ap-northeast-1"
}

provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "replica_region"
  region = var.replica_region
}
~~~

Trong cấu hình này:

- **aws** là cấu hình mặc định, kết nối tới vùng chính.
- **aws.replica_region** là cấu hình có alias, kết nối tới vùng bản sao.

Alias là tên định danh cho một provider configuration trong module hiện tại. Nó không tạo một provider mới và không thay đổi source address **hashicorp/aws**. Một alias khác có thể dùng cùng provider source nhưng thiết lập region, endpoint, credential hoặc tài khoản khác.

Có thể dùng trực tiếp alias ở resource thuộc root module:

~~~hcl
resource "aws_vpc" "primary" {
  cidr_block = "10.20.0.0/16"
}

resource "aws_vpc" "replica" {
  provider   = aws.replica_region
  cidr_block = "10.30.0.0/16"
}
~~~

Resource **aws_vpc.primary** dùng cấu hình mặc định; **aws_vpc.replica** chỉ định rõ cấu hình **aws.replica_region**. Meta-argument **provider** nhận tham chiếu provider configuration tĩnh. Không thể chọn alias bằng một biểu thức điều kiện hoặc giá trị biến như chọn một chuỗi thông thường.

## 5. Vì sao module con cần configuration_aliases?

Khi module con cần dùng nhiều provider configuration của cùng một provider, module con phải khai báo các cấu hình bổ sung mà nó mong đợi. Việc khai báo này được thực hiện trong thuộc tính **configuration_aliases** của provider requirement.

Ví dụ, module con cần cấu hình AWS mặc định để tạo VPC chính và cấu hình AWS alias **replica** để tạo VPC ở vùng thứ hai. Trong file cấu hình của module con:

~~~hcl
terraform {
  required_providers {
    aws = {
      source                = "hashicorp/aws"
      version               = "~> 5.0"
      configuration_aliases = [aws.replica]
    }
  }
}
~~~

**configuration_aliases = [aws.replica]** khai báo rằng module con chấp nhận thêm một cấu hình AWS có tên alias **replica**. Đây là khai báo về các provider configuration mà module sử dụng; nó không tạo cấu hình kết nối và không cung cấp region hay credential.

Module con vẫn không định nghĩa khối **provider "aws"** cho alias đó. Cấu hình thực tế được module gọi truyền vào thông qua **providers** map của khối module.

Nếu module con chỉ dùng cấu hình mặc định, không cần khai báo **configuration_aliases**. Nếu module con tham chiếu **aws.replica** mà không khai báo alias tương ứng, Terraform sẽ báo lỗi về provider configuration chưa được khai báo hoặc không được cấu hình đúng.

## 6. Truyền provider qua đối số providers của module

Đối số **providers** trong khối **module** là một ánh xạ giữa tên provider configuration mà module con sử dụng và cấu hình provider do module gọi cung cấp.

Ví dụ root module truyền cả cấu hình mặc định và cấu hình alias:

~~~hcl
module "network" {
  source = "./modules/network"

  providers = {
    aws         = aws
    aws.replica = aws.replica_region
  }

  primary_cidr = "10.20.0.0/16"
  replica_cidr = "10.30.0.0/16"
}
~~~

Ý nghĩa của từng ánh xạ:

| Khóa trong providers | Provider configuration ở root | Ý nghĩa trong module con |
|---|---|---|
| **aws** | **aws** | Cấu hình AWS mặc định |
| **aws.replica** | **aws.replica_region** | Cấu hình AWS có alias replica mà module con đã khai báo trong configuration_aliases |

Tên alias ở hai phía không bắt buộc phải giống nhau. Khóa bên trái là tên cấu hình mà module con biết; giá trị bên phải là cấu hình provider cụ thể trong module gọi.

Module con có thể sử dụng hai cấu hình đó:

~~~hcl
resource "aws_vpc" "primary" {
  cidr_block = var.primary_cidr
}

resource "aws_vpc" "replica" {
  provider   = aws.replica
  cidr_block = var.replica_cidr
}
~~~

Resource **primary** dùng cấu hình mặc định đã được truyền vào khóa **aws**; resource **replica** dùng alias đã được ánh xạ vào khóa **aws.replica**.

Khi đã chỉ định đối số **providers** trong một khối module, không nên dựa vào việc Terraform tự kế thừa các cấu hình khác. Hãy ánh xạ đầy đủ tất cả provider configuration mà module con sử dụng, bao gồm cấu hình mặc định nếu module con cần nó.

## 7. Ví dụ hoàn chỉnh: module triển khai hai vùng AWS

Một cấu trúc thư mục có thể được tổ chức như sau:

~~~text
terraform/
├── main.tf
├── variables.tf
├── versions.tf
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        └── versions.tf
~~~

### 7.1. Root module

File **versions.tf**:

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

File **variables.tf**:

~~~hcl
variable "primary_region" {
  description = "AWS region for the primary network"
  type        = string
  default     = "ap-southeast-1"
}

variable "replica_region" {
  description = "AWS region for the replica network"
  type        = string
  default     = "ap-northeast-1"
}
~~~

File **main.tf**:

~~~hcl
provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "replica_region"
  region = var.replica_region
}

module "network" {
  source = "./modules/network"

  providers = {
    aws         = aws
    aws.replica = aws.replica_region
  }

  primary_cidr = "10.20.0.0/16"
  replica_cidr = "10.30.0.0/16"
}
~~~

### 7.2. Child module modules/network

File **versions.tf**:

~~~hcl
terraform {
  required_providers {
    aws = {
      source                = "hashicorp/aws"
      version               = "~> 5.0"
      configuration_aliases = [aws.replica]
    }
  }
}
~~~

File **variables.tf**:

~~~hcl
variable "primary_cidr" {
  description = "CIDR block for the primary VPC"
  type        = string
}

variable "replica_cidr" {
  description = "CIDR block for the replica VPC"
  type        = string
}
~~~

File **main.tf**:

~~~hcl
resource "aws_vpc" "primary" {
  cidr_block = var.primary_cidr

  tags = {
    Name = "primary-network"
  }
}

resource "aws_vpc" "replica" {
  provider   = aws.replica
  cidr_block = var.replica_cidr

  tags = {
    Name = "replica-network"
  }
}
~~~

Khi chạy **terraform plan** ở root module, Terraform biết VPC chính sử dụng cấu hình AWS mặc định và VPC bản sao sử dụng cấu hình alias **replica_region**. Provider alias được ánh xạ tường minh vào tên **aws.replica** mà child module đã khai báo.

Ví dụ này chỉ minh họa cách truyền provider. Để triển khai thực tế, cần xác thực credential và quyền IAM cho cả hai vùng, kiểm tra CIDR không xung đột với mạng hiện có, bổ sung subnet và route phù hợp, đồng thời đánh giá chi phí và yêu cầu kết nối giữa hai vùng.

## 8. Phạm vi và quy tắc của provider mapping

Khi đọc hoặc thiết kế provider mapping, cần nắm một số quy tắc:

1. **Tên provider local phải nhất quán trong module.** Tên **aws** trong **required_providers** là local name; source address xác định provider thực tế là **hashicorp/aws**.
2. **Alias thuộc phạm vi module.** Root module có thể đặt alias **replica_region**, trong khi child module gọi alias tương ứng là **replica**. **providers** map nối hai tên này.
3. **Alias phải được khai báo trong child module.** Mọi alias mà child module tham chiếu cần có trong **configuration_aliases**.
4. **Provider configuration được truyền từ module gọi.** Child module khai báo requirement và alias, còn root module cung cấp region, credential và các thiết lập kết nối.
5. **providers map cần đầy đủ.** Khi dùng map tường minh, ánh xạ mọi cấu hình mà child module cần, bao gồm cấu hình mặc định nếu có sử dụng.
6. **Provider meta-argument là tham chiếu tĩnh.** **provider = aws.replica** là hợp lệ; chọn provider bằng điều kiện hoặc biến chuỗi không phải cách cấu hình provider.
7. **Module con có thể nhận nhiều provider.** Cùng một module có thể dùng nhiều cấu hình của cùng provider hoặc nhiều provider khác nhau nếu khai báo và ánh xạ tương ứng.

Nếu child module gọi thêm module con khác, việc truyền provider tiếp xuống tầng sâu hơn cũng cần được thiết kế rõ ràng. Mỗi module phải khai báo provider requirement và alias mà chính nó sử dụng; module cha truyền các cấu hình cần thiết cho module con qua **providers**.

## 9. Truyền nhiều provider khác nhau

Một module có thể cần nhiều provider source, chẳng hạn AWS để tạo hạ tầng và Kubernetes để triển khai một số đối tượng trong cụm. Mỗi provider có local name riêng trong module và có thể có alias riêng.

Ví dụ phần khai báo requirement ở child module:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }

    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.0"
    }
  }
}
~~~

Nếu module chỉ cần một cấu hình mặc định của mỗi provider, root module có thể truyền các cấu hình tương ứng hoặc dùng kế thừa mặc định khi phù hợp. Nếu module cần nhiều configuration của một provider, khai báo alias bằng **configuration_aliases** và ánh xạ từng alias.

Không dùng một alias của provider này thay cho provider khác. Ví dụ **aws.replica** chỉ là một cấu hình của AWS provider; nó không thể được ánh xạ vào local name **kubernetes** vì hai provider có source và schema khác nhau.

## 10. Lỗi thường gặp khi truyền provider

| Lỗi | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Child module báo thiếu provider configuration | Child module tham chiếu alias chưa được truyền | Khai báo alias trong **configuration_aliases** và ánh xạ ở root module |
| Dùng **aws.replica** nhưng quên khai báo alias | Terraform không biết module con cần cấu hình bổ sung nào | Thêm **configuration_aliases = [aws.replica]** trong provider requirement |
| Gán nhầm hai alias | Nhầm tên alias cục bộ với tên alias ở root module | Kiểm tra khóa bên trái và giá trị bên phải của **providers** map |
| Resource tạo ở sai region | Resource dùng provider mặc định trong khi cần alias | Thêm meta-argument **provider** vào đúng resource |
| Chỉ truyền alias mà quên default provider | Module con vẫn có resource dùng cấu hình mặc định | Ánh xạ cả **aws = aws** và các alias cần thiết |
| Định nghĩa provider block trong child module tái sử dụng | Cấu hình kết nối bị gắn chặt vào module con | Chuyển provider configuration lên root module |
| Dùng biến để chọn provider alias | Provider meta-argument yêu cầu tham chiếu provider configuration tĩnh | Tổ chức module call hoặc cấu hình riêng với mapping tĩnh |
| Khai báo sai source address | Local name hoặc source của provider không khớp giữa các module | Kiểm tra **required_providers** trong root và child module |
| Xóa provider configuration quá sớm | Terraform không còn provider cần thiết để quản lý hoặc xóa resource cũ | Giữ cấu hình provider cho đến khi các tài nguyên sử dụng nó đã được xử lý |

## 11. Kiểm tra provider mapping trước khi apply

Một quy trình kiểm tra có thể thực hiện theo thứ tự:

1. Đọc **required_providers** của root module và child module để xác nhận local name, source address và version constraint.
2. Liệt kê các provider configuration ở root module, gồm cấu hình mặc định và từng alias.
3. Đọc các resource và data source trong child module để xác định chúng dùng cấu hình mặc định hay alias nào.
4. Đối chiếu từng alias trong **configuration_aliases** với khóa tương ứng trong **providers** map.
5. Chạy **terraform init** để tải provider theo yêu cầu.
6. Chạy **terraform validate** để kiểm tra cấu hình.
7. Chạy **terraform plan** và xác nhận các resource được tạo ở đúng tài khoản, project, subscription hoặc region dự kiến.
8. Review các thay đổi thay thế hoặc xóa trước khi apply.

Các lệnh kiểm tra cơ bản:

~~~bash
terraform init
terraform fmt -check
terraform validate
terraform plan
~~~

**terraform validate** kiểm tra cấu trúc và tính nhất quán nội bộ của cấu hình; nó không chứng minh credential có đủ quyền trên nền tảng đích hoặc resource sẽ được tạo ở đúng tài khoản. Plan và các kiểm tra xác thực phù hợp với nền tảng vẫn cần được thực hiện trước khi apply.

Trong CI/CD, nên review cấu hình provider và mapping cùng với plan. Nếu một thay đổi làm chuyển provider alias, thay đổi account hoặc region, tác động có thể rất lớn dù phần resource HCL chỉ thay đổi một dòng.

## 12. Kết luận

Provider requirement xác định module cần provider nào; provider configuration xác định cách kết nối đến nền tảng. Root module thường sở hữu các cấu hình kết nối, còn child module khai báo provider requirement và nhận cấu hình từ module gọi.

Kế thừa mặc định phù hợp khi child module chỉ cần một cấu hình provider mặc định. Khi child module cần nhiều cấu hình của cùng provider, hãy khai báo từng alias bằng **configuration_aliases**, sau đó truyền chúng qua **providers** map. Ánh xạ đúng tên local, alias và source giúp module tái sử dụng được giữa nhiều vùng hoặc tài khoản, đồng thời giữ plan/apply có thể kiểm tra và kiểm soát.
