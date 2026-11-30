# Thực hành đóng gói một thành phần hạ tầng thành module có thể tái sử dụng

## 1. Vì sao nên đóng gói hạ tầng thành module?

Một cấu hình Terraform ban đầu thường chỉ có vài resource. Khi hệ thống phát triển, cùng một mẫu hạ tầng có thể xuất hiện ở nhiều ứng dụng hoặc môi trường: VPC và subnet, security group, máy ảo, bucket lưu trữ, database hoặc cụm dịch vụ. Nếu mỗi nhóm tự sao chép các block HCL, cấu hình dễ bị lệch về tên, tags, quy tắc bảo mật, phiên bản provider và cách đặt biến.

**Module Terraform** là một tập hợp các tệp cấu hình HCL được quản lý cùng nhau để thực hiện một mục đích hạ tầng. Mỗi thư mục chứa các tệp `.tf` là một module. Module có thể bao gồm resource, data source, input variable, local value, output và các module con.

Đóng gói một thành phần thành module giúp:

- Tái sử dụng một mẫu hạ tầng ở nhiều dự án hoặc môi trường.
- Chuẩn hóa cấu hình và các quy tắc vận hành.
- Công bố một giao diện rõ ràng qua input variables và outputs.
- Giảm sao chép HCL giữa các root module.
- Kiểm soát thay đổi và phiên bản của thành phần hạ tầng.
- Tách chi tiết triển khai bên trong khỏi phần cấu hình gọi module.

Một module tốt tập trung vào một trách nhiệm có ý nghĩa, có đầu vào và đầu ra dễ hiểu, đồng thời không buộc người dùng phải biết mọi chi tiết bên trong. Ví dụ, module mạng có thể nhận CIDR, tên môi trường và cấu hình subnet; sau đó xuất VPC ID, subnet IDs và các thông tin cần thiết để module ứng dụng sử dụng.

## 2. Hiểu root module và child module

Khi chạy Terraform trong một thư mục làm việc, tất cả các tệp cấu hình `.tf` tại thư mục đó cùng tạo thành **root module**. Root module là điểm bắt đầu của một lần chạy Terraform.

Một module được gọi từ block `module` trong root module hoặc từ một module khác được gọi là **child module**.

Ví dụ cấu trúc dự án:

```text
terraform-project/
├── main.tf
├── variables.tf
├── outputs.tf
├── versions.tf
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        ├── outputs.tf
        └── versions.tf
```

Trong ví dụ:

- Thư mục `terraform-project` là root module.
- Thư mục `modules/network` là child module khi được root module gọi.
- Root module chịu trách nhiệm cấu hình backend, truyền đầu vào và kết nối các thành phần.
- Child module mô tả thành phần mạng và công bố các output cần thiết.

Terraform không bắt buộc module phải có đúng tên tệp `main.tf`, `variables.tf` hay `outputs.tf`. Terraform tải và kết hợp các tệp `.tf` trong cùng thư mục. Tuy nhiên, cách chia tệp theo vai trò giúp người đọc nhanh chóng tìm được resource, input và output.

Một module có thể được gọi nhiều lần với các bộ input khác nhau. Mỗi lần gọi tạo một module instance riêng trong dependency graph và state.

## 3. Chọn thành phần phù hợp để đóng gói

Không nên gom mọi resource của một hệ thống vào một module lớn. Trước khi tạo module, hãy xác định một thành phần có trách nhiệm và ranh giới rõ ràng.

Ví dụ có thể đóng gói:

| Thành phần | Trách nhiệm chính | Input điển hình | Output điển hình |
|---|---|---|---|
| Network | Tạo VPC, subnet và route cơ bản | CIDR, vùng sẵn sàng, tags | VPC ID, subnet IDs |
| Security group | Quản lý quy tắc truy cập mạng | VPC ID, ingress/egress rules | Security group ID |
| Application instance | Tạo máy chủ cho một ứng dụng | AMI, instance type, subnet, security groups | Instance ID, private IP |
| Object storage | Tạo bucket và cấu hình bảo vệ | Bucket name, encryption, versioning | Bucket name, ARN |
| Database | Tạo database và cấu hình kết nối | Engine, size, subnet group, security policy | Endpoint, port, identifier |

Một module nên có một mục tiêu mà người dùng có thể mô tả ngắn gọn. Nếu module có quá nhiều input không liên quan hoặc output khó giải thích, có thể nó đang kết hợp nhiều trách nhiệm khác nhau.

Khi chọn ranh giới, hãy xem:

- Những resource nào thường được tạo và thay đổi cùng nhau?
- Những resource nào có vòng đời hoặc quyền sở hữu khác nhau?
- Thành phần nào cần được dùng lại ở nhiều nơi?
- Dữ liệu nào cần truyền vào và dữ liệu nào cần công bố ra?
- Thành phần có cần một state độc lập hay chỉ là một phần của root module?

Không phải mọi nhóm resource đều cần trở thành module. Với một cấu hình nhỏ chỉ dùng một lần, giữ resource trong root module có thể dễ hiểu hơn.

## 4. Thiết kế giao diện module trước khi viết resource

Module được gọi thông qua block `module`. Các argument của block này thường tương ứng với input variables được khai báo trong child module. Các output của child module được truy cập qua `module.<name>.<output>`.

Trước khi triển khai, hãy phác thảo giao diện:

**Ví dụ module network:**

- Input bắt buộc: `name`, `vpc_cidr`.
- Input tùy chọn: `public_subnets`, `private_subnets`, `tags`.
- Output: `vpc_id`, `public_subnet_ids`, `private_subnet_ids`.

Giao diện nên mô tả nhu cầu của người dùng module thay vì phơi bày mọi chi tiết resource nội bộ. Nếu người dùng chỉ cần một danh sách subnet, module có thể xuất danh sách ID thay vì yêu cầu họ tham chiếu trực tiếp vào tên resource bên trong.

Một giao diện tốt có các đặc điểm:

- Tên biến thể hiện rõ ý nghĩa.
- Kiểu dữ liệu cụ thể, ưu tiên object/map có cấu trúc khi cần nhiều thuộc tính.
- Description giải thích mục đích và đơn vị của giá trị.
- Giá trị mặc định hợp lý cho các tùy chọn thực sự có thể mặc định.
- Validation kiểm tra điều kiện nghiệp vụ quan trọng.
- Output chỉ công bố dữ liệu cần thiết.
- Thay đổi giao diện được xem xét như thay đổi có thể ảnh hưởng người gọi.

## 5. Tạo cấu trúc module network

Ta sẽ đóng gói một VPC cùng các subnet thành module `network`. Module nhận CIDR của VPC và danh sách subnet; sau đó xuất VPC ID và subnet IDs.

Cấu trúc:

```text
terraform-project/
├── main.tf
├── variables.tf
├── outputs.tf
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        ├── outputs.tf
        └── versions.tf
```

Mục tiêu của ví dụ là minh họa cách đóng gói một thành phần hạ tầng thành giao diện tái sử dụng. Các giá trị CIDR, vùng triển khai và provider cần được điều chỉnh theo tài khoản và môi trường thực tế.

### Khai báo provider requirement

Trong `modules/network/versions.tf`:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
```

Child module khai báo provider mà nó cần và source address tương ứng. Root module cũng cần khai báo requirement phù hợp. Version constraint trong module là ràng buộc tương thích; phiên bản cụ thể được Terraform lựa chọn và ghi trong lock file của root module.

Module con thông thường không nên tự cấu hình provider bằng block `provider`. Provider configuration thường được tạo ở root module rồi truyền xuống child module. Cách này giúp người gọi kiểm soát region, credentials, endpoint và provider alias.

## 6. Khai báo input variables

Trong `modules/network/variables.tf`:

```hcl
variable "name" {
  description = "Tên logic của mạng"
  type        = string

  validation {
    condition     = length(trimspace(var.name)) > 0
    error_message = "name không được để trống."
  }
}

variable "vpc_cidr" {
  description = "Dải IPv4 CIDR của VPC"
  type        = string

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr phải là một CIDR IPv4 hợp lệ."
  }
}

variable "subnets" {
  description = "Map subnet theo khóa định danh ổn định"
  type = map(object({
    cidr_block        = string
    availability_zone = string
    public            = bool
  }))
  default = {}
}

variable "tags" {
  description = "Các tag bổ sung áp dụng cho tài nguyên mạng"
  type        = map(string)
  default     = {}
}
```

Các input được thiết kế theo ý nghĩa của thành phần mạng:

- `name` là tên logic dùng cho tags.
- `vpc_cidr` xác định dải địa chỉ của VPC.
- `subnets` là map để mỗi subnet có khóa ổn định và một object cấu hình.
- `tags` cho phép người gọi bổ sung metadata.

Dùng map cho subnet giúp giữ định danh theo khóa, không phụ thuộc vào vị trí trong list. Mỗi key có thể là `public_a`, `private_a` hoặc tên logic tương tự. Các thuộc tính CIDR và availability zone nằm trong value.

Không nên đặt default cho input bắt buộc nếu module không thể chọn một giá trị an toàn và phù hợp cho mọi môi trường. Với CIDR và tên mạng, yêu cầu người gọi truyền giá trị rõ ràng giúp tránh tạo hạ tầng ngoài dự kiến.

## 7. Tạo resource bên trong module

Trong `modules/network/main.tf`:

```hcl
resource "aws_vpc" "this" {
  cidr_block = var.vpc_cidr

  tags = merge(var.tags, {
    Name = var.name
  })
}

resource "aws_subnet" "this" {
  for_each = var.subnets

  vpc_id            = aws_vpc.this.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone

  tags = merge(var.tags, {
    Name = "${var.name}-${each.key}"
    Tier = each.value.public ? "public" : "private"
  })
}
```

Resource VPC sử dụng input `vpc_cidr`. Mỗi subnet được tạo theo một khóa trong `var.subnets`.

Terraform suy ra dependency giữa subnet và VPC thông qua tham chiếu `aws_vpc.this.id`. Không cần thêm `depends_on` cho quan hệ đã được biểu diễn trực tiếp bằng dữ liệu.

Hàm `merge` kết hợp tags chung với tags riêng của resource. Map đứng sau có thể ghi đè khóa trùng từ map đứng trước; vì vậy module chủ động đặt `Name` và `Tier` sau `var.tags` để giữ quy tắc đặt tên của module.

Module nên giữ tên resource nội bộ đơn giản và nhất quán. Người gọi thường không cần biết local name `this`; họ nên sử dụng output mà module công bố.

## 8. Công bố output cho module gọi

Trong `modules/network/outputs.tf`:

```hcl
output "vpc_id" {
  description = "ID của VPC được tạo bởi module"
  value       = aws_vpc.this.id
}

output "subnet_ids" {
  description = "Map ID subnet theo khóa đầu vào"
  value = {
    for key, subnet in aws_subnet.this :
    key => subnet.id
  }
}

output "public_subnet_ids" {
  description = "Danh sách ID của các subnet public"
  value = [
    for key, subnet in aws_subnet.this :
    subnet.id
    if var.subnets[key].public
  ]
}

output "private_subnet_ids" {
  description = "Danh sách ID của các subnet private"
  value = [
    for key, subnet in aws_subnet.this :
    subnet.id
    if !var.subnets[key].public
  ]
}
```

Output là giao diện để module gọi sử dụng dữ liệu do child module tạo ra. Output có thể chứa một giá trị đơn, list, map hoặc object.

Trong ví dụ:

- `vpc_id` cung cấp ID của VPC.
- `subnet_ids` giữ ánh xạ giữa khóa logic và ID subnet.
- `public_subnet_ids` chỉ cung cấp các subnet được đánh dấu public.

Không nên xuất tất cả thuộc tính nội bộ một cách tùy tiện. Output càng nhiều càng làm giao diện khó ổn định và có thể vô tình công bố dữ liệu nhạy cảm.

Nếu output chứa password, token hoặc dữ liệu nhạy cảm khác, cần đánh dấu `sensitive = true` khi phù hợp và bảo vệ state. Đánh dấu sensitive chỉ kiểm soát một số cách hiển thị; giá trị vẫn có thể được lưu trong state.

## 9. Gọi module từ root module

Trong root module, khai báo provider configuration và gọi module:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

module "network" {
  source = "./modules/network"

  name     = "application"
  vpc_cidr = "10.140.0.0/16"

  subnets = {
    public_a = {
      cidr_block        = "10.140.1.0/24"
      availability_zone = "ap-southeast-1a"
      public            = true
    }
    private_a = {
      cidr_block        = "10.140.2.0/24"
      availability_zone = "ap-southeast-1a"
      public            = false
    }
  }

  tags = {
    Environment = "dev"
    ManagedBy   = "Terraform"
  }
}
```

`source` chỉ ra nơi Terraform lấy module. Với đường dẫn tương đối, Terraform dùng module nằm trong repository. Các argument còn lại truyền giá trị cho input variables của child module.

Root module có thể dùng output:

```hcl
output "vpc_id" {
  value = module.network.vpc_id
}

output "private_subnet_ids" {
  value = module.network.private_subnet_ids
}
```

Trong một hệ thống lớn, nên xuất các giá trị đã có ý nghĩa trực tiếp từ child module thay vì lặp lại logic lọc nếu module đã có output phù hợp. Ví dụ trên minh họa cách truy cập output qua `module.network`.

## 10. Truyền provider vào child module

Provider configuration thuộc về root module hoặc module cấp cao được thiết kế để cấu hình provider. Child module khai báo `required_providers` để xác định provider source mà nó cần.

Trong trường hợp đơn giản, Terraform tự truyền cấu hình provider mặc định phù hợp từ module gọi xuống module con. Khi cần provider alias, root module có thể truyền rõ qua argument `providers`:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-southeast-2"
}

module "network_secondary" {
  source = "./modules/network"

  providers = {
    aws = aws.secondary
  }

  name     = "secondary"
  vpc_cidr = "10.150.0.0/16"
}
```

Child module vẫn dùng local provider name `aws`; root module ánh xạ local name đó sang cấu hình alias `aws.secondary`.

Với module dùng nhiều provider configuration hoặc nhiều alias, hãy khai báo `configuration_aliases` trong `required_providers` của child module theo yêu cầu. Không nên thêm block provider bên trong module con chỉ để ép region hoặc credentials, vì điều đó làm giảm khả năng tái sử dụng và có thể gây khó khăn khi dùng module với `for_each`, `count` hoặc `depends_on`.

## 11. Module không nên tự khai báo backend

Backend được cấu hình ở root module để xác định nơi lưu state cho toàn bộ lần chạy. Child module không khai báo backend riêng.

Ví dụ, không đặt block sau trong child module:

```hcl
terraform {
  backend "s3" {
    bucket = "company-state"
    key    = "network.tfstate"
    region = "ap-southeast-1"
  }
}
```

Một child module được gọi trong root module chia sẻ state và graph của lần chạy đó. Nếu muốn thành phần hạ tầng có state độc lập, cần thiết kế một root module hoặc một lần chạy Terraform riêng với backend/workspace phù hợp.

Tách module và tách state là hai quyết định khác nhau:

- Module giúp tái sử dụng và tổ chức cấu hình.
- Root module/backend/workspace xác định ranh giới state và phạm vi quản lý.

Không nên tạo một backend riêng trong child module để mong module tự quản lý state độc lập. Hãy thiết kế ranh giới root module rõ ràng nếu cần quyền, lịch triển khai hoặc vòng đời state riêng.

## 12. Kiểm soát input và validation

Module được dùng lại ở nhiều nơi nên cần xác thực input. Type constraint kiểm tra cấu trúc và kiểu dữ liệu; validation kiểm tra các điều kiện nghiệp vụ bổ sung.

Ví dụ kiểm tra CIDR subnet nằm trong VPC có thể được thực hiện bằng expression hoặc validation phù hợp với cách thiết kế module. Một số điều kiện phụ thuộc nhiều giá trị nên được kiểm tra bằng `precondition` tại resource hoặc bằng công cụ kiểm thử module.

Ví dụ validation đơn giản cho subnet map:

```hcl
variable "subnets" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
    public            = bool
  }))
  default = {}

  validation {
    condition = alltrue([
      for name in keys(var.subnets) : can(regex("^[a-z0-9_]+$", name))
    ])
    error_message = "Khóa subnet chỉ được chứa chữ thường, chữ số và dấu gạch dưới."
  }
}
```

Với map, khóa đã duy nhất theo định nghĩa kiểu dữ liệu; validation ở đây kiểm tra quy ước tên khóa. Trong module thực tế, nên dùng validation cho điều kiện mang ý nghĩa bổ sung như quy ước tên, tập giá trị được phép hoặc giới hạn số lượng.

Ví dụ giới hạn tên môi trường:

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}
```

Thông báo lỗi nên nói rõ giá trị nào không hợp lệ và cách sửa. Validation tốt giúp người dùng module phát hiện lỗi gần nơi truyền input, thay vì nhận lỗi khó hiểu từ provider.

## 13. Tổ chức module có thể tái sử dụng

Một module nên có cấu trúc dễ khám phá. Cách chia tệp phổ biến:

| Tệp | Nội dung |
|---|---|
| `main.tf` | Resource và data source chính |
| `variables.tf` | Input variables và validation |
| `outputs.tf` | Output được công bố |
| `versions.tf` | Terraform và provider requirements |
| `locals.tf` | Các giá trị nội bộ được tính toán |
| `README.md` | Mục đích, cách dùng, input/output và ví dụ |

Đây là quy ước tổ chức, không phải yêu cầu bắt buộc của Terraform. Với module nhỏ, có thể dùng ít tệp hơn; với module lớn, có thể chia theo nhóm tài nguyên.

Nên giữ cấu trúc nhất quán trong cùng repository để thành viên dễ chuyển giữa các module. README cần giải thích:

- Module giải quyết vấn đề gì?
- Những resource chính nào được tạo?
- Input nào bắt buộc và input nào tùy chọn?
- Output nào có thể dùng ở module khác?
- Provider và phiên bản Terraform nào được hỗ trợ?
- Có yêu cầu IAM, quota hoặc điều kiện môi trường nào không?
- Có ví dụ gọi module tối thiểu không?

Không cần tạo quá nhiều tệp chỉ để tuân thủ một khuôn mẫu. Mục tiêu là giúp người dùng tìm nhanh giao diện và logic liên quan.

## 14. Chọn nguồn module và version

Terraform hỗ trợ nhiều loại module source:

- Đường dẫn local trong repository.
- Terraform Registry.
- Git repository.
- Archive hoặc nguồn được hỗ trợ khác.

Ví dụ local module:

```hcl
module "network" {
  source = "./modules/network"
}
```

Ví dụ module từ Registry:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "x.y.z"
}
```

Ví dụ trên chỉ minh họa cách khai báo; hãy chọn phiên bản thực tế từ Registry và đọc tài liệu tương ứng trước khi sử dụng.

Ví dụ module từ Git:

```hcl
module "network" {
  source = "git::https://example.com/platform/terraform-modules.git//network?ref=v1.2.0"
}
```

Với Git source, `ref` có thể trỏ đến tag, branch hoặc commit. Để triển khai có thể tái tạo, nên dùng tag phát hành hoặc commit cụ thể thay vì phụ thuộc vào branch có thể thay đổi.

Khác với provider, module source không được quản lý bằng `.terraform.lock.hcl` theo cùng cơ chế provider lock. Cần quản lý version module rõ ràng trong source configuration và quy trình review thay đổi module.

Sau khi đổi source hoặc version module, chạy `terraform init` để tải/cập nhật module. Review thay đổi mã nguồn module và plan trước khi apply.

## 15. Gọi cùng một module nhiều lần

Một module có thể được gọi nhiều lần với input khác nhau:

```hcl
module "network_dev" {
  source = "./modules/network"

  name     = "dev"
  vpc_cidr = "10.160.0.0/16"
}

module "network_prod" {
  source = "./modules/network"

  name     = "prod"
  vpc_cidr = "10.170.0.0/16"
}
```

Mỗi block module có local name riêng và tạo một module instance trong root module. Output được truy cập qua tên tương ứng:

```hcl
output "dev_vpc_id" {
  value = module.network_dev.vpc_id
}

output "prod_vpc_id" {
  value = module.network_prod.vpc_id
}
```

Khi có nhiều thành phần cùng loại, có thể dùng `for_each` hoặc `count` trên module call nếu cấu hình và provider phù hợp. Khóa của `for_each` sẽ trở thành một phần địa chỉ module trong state, vì vậy cần chọn khóa ổn định và biết được tại thời điểm plan.

Không nên dùng một module call để gộp các môi trường có yêu cầu quyền, lịch triển khai hoặc state khác nhau nếu điều đó làm ranh giới vận hành khó kiểm soát. Có thể dùng cùng source module trong các root module riêng để duy trì tái sử dụng mà vẫn tách state.

## 16. Module interface và tính tương thích ngược

Khi module đã được nhiều root module sử dụng, input và output trở thành giao diện công khai. Thay đổi giao diện có thể làm các module gọi cũ không còn hoạt động.

Các thay đổi cần cân nhắc:

- Xóa hoặc đổi tên input variable.
- Chuyển input từ string sang object hoặc ngược lại.
- Thay đổi default khiến tài nguyên được cấu hình khác.
- Xóa hoặc đổi tên output mà caller đang tham chiếu.
- Thay đổi semantics của một input dù kiểu dữ liệu không đổi.
- Đổi resource address nội bộ khiến Terraform đề xuất thay thế nếu không migration state.

Khi refactor địa chỉ resource bên trong module, có thể dùng `moved` block để giúp Terraform nhận diện việc chuyển địa chỉ trong state. Với module đã phát hành, cần xem xét thời gian giữ lại các moved blocks để người dùng nâng cấp từ phiên bản cũ có thể migrate an toàn.

Nên áp dụng versioning cho module:

- Patch release cho sửa lỗi không thay đổi giao diện hoặc hành vi tương thích.
- Minor release cho tính năng bổ sung tương thích ngược.
- Major release cho thay đổi phá vỡ giao diện hoặc hành vi.

Đây là quy ước semantic versioning phổ biến; nhóm có thể định nghĩa chính sách cụ thể, nhưng cần công bố rõ để người dùng biết mức độ ảnh hưởng.

## 17. Kiểm tra module trước khi tái sử dụng

Trước khi phát hành hoặc dùng module trong nhiều môi trường, cần kiểm tra cấu hình và hành vi dự kiến.

Các bước cơ bản:

```bash
terraform fmt -recursive
terraform init
terraform validate
terraform plan
```

- `terraform fmt -recursive` chuẩn hóa định dạng HCL trong cây thư mục.
- `terraform init` tải module/provider và khởi tạo backend cho root module.
- `terraform validate` kiểm tra cấu hình có hợp lệ hay không.
- `terraform plan` cho thấy các thay đổi dự kiến khi dùng module trong root module.

Với module có thể tái sử dụng, nên kiểm tra ít nhất:

- Input bắt buộc và input tùy chọn.
- Giá trị biên và input không hợp lệ.
- Output có đúng dữ liệu người gọi cần không.
- Các resource có dependency đúng không.
- Thay đổi input có gây replace hoặc delete ngoài dự kiến không.
- Module có hoạt động với provider alias được truyền vào không.
- Phiên bản Terraform và provider trong phạm vi hỗ trợ có tương thích không.

Terraform có thể dùng test framework tích hợp ở các phiên bản hỗ trợ để kiểm tra module; ngoài ra nhóm có thể kiểm thử trong root module mẫu hoặc môi trường sandbox. Chọn cách kiểm tra phù hợp với độ rủi ro và chính sách của dự án.

Không nên coi `terraform validate` thành công là bằng chứng module triển khai an toàn. Validate không thay thế plan, kiểm thử môi trường và review tác động thực tế.

## 18. Những lỗi thường gặp khi đóng gói module

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Module con không tìm thấy provider | Thiếu hoặc sai `required_providers` | Khai báo source address và provider requirement trong module |
| Child module dùng sai region | Provider config bị hard-code trong module | Truyền provider từ root module |
| Không truy cập được output | Output chưa khai báo hoặc sai tên | Khai báo output và tham chiếu `module.<name>.<output>` |
| Input quá khó sử dụng | Giao diện phơi bày quá nhiều chi tiết | Thiết kế input theo nhu cầu người gọi |
| Module tạo nhiều resource ngoài dự kiến | Default hoặc logic nội bộ không rõ | Làm rõ default, validation và plan |
| Refactor module gây replace | Resource address thay đổi | Dùng moved block hoặc quy trình state migration phù hợp |
| Module source thay đổi bất ngờ | Dùng branch Git có thể thay đổi | Pin tag hoặc commit cụ thể |
| Child module chứa backend | Nhầm module với root module | Chỉ cấu hình backend ở root module |
| Output làm lộ secret | Công bố thuộc tính nhạy cảm không cần thiết | Giảm output, đánh dấu sensitive và bảo vệ state |
| Module quá lớn và khó tái sử dụng | Kết hợp nhiều trách nhiệm | Chia theo ranh giới thành phần và vòng đời |

Khi gặp lỗi, hãy xác định lỗi nằm ở giao diện input/output, provider requirement, module source, dependency graph hay state. Không nên sửa bằng cách thêm output hoặc input tùy tiện mà chưa hiểu ranh giới module.

## 19. Quy trình đóng gói một thành phần hạ tầng

Một quy trình thực hành có thể triển khai theo các bước:

1. **Chọn trách nhiệm:** xác định thành phần hạ tầng có thể tái sử dụng, ví dụ mạng hoặc bucket.
2. **Xác định giao diện:** liệt kê input bắt buộc, input tùy chọn và output cần công bố.
3. **Tạo thư mục module:** đặt module trong `modules/<name>` hoặc repository riêng.
4. **Khai báo requirements:** xác định Terraform version và provider source/version constraint.
5. **Viết input variables:** chọn kiểu dữ liệu, description, default và validation.
6. **Tạo resource:** sử dụng input và locals; thể hiện dependency bằng tham chiếu thuộc tính.
7. **Công bố output:** chỉ xuất các giá trị caller cần.
8. **Gọi từ root module:** truyền provider và input phù hợp.
9. **Kiểm tra:** fmt, init, validate, plan và kiểm thử input/output.
10. **Review giao diện:** đánh giá khả năng tương thích và tác động state.
11. **Phát hành:** gắn version và tài liệu hướng dẫn.
12. **Nâng cấp có kiểm soát:** cập nhật module source/version, review plan và migration khi cần.

Sơ đồ quy trình:

```mermaid
flowchart TD
    A["Chọn thành phần hạ tầng"] --> B["Thiết kế input/output"]
    B --> C["Tạo cấu trúc module"]
    C --> D["Khai báo provider requirements"]
    D --> E["Viết resource và locals"]
    E --> F["Công bố outputs"]
    F --> G["Gọi từ root module"]
    G --> H["fmt / init / validate / plan"]
    H --> I{"Review đạt?"}
    I -->|Không| B
    I -->|Có| J["Version và phát hành"]
    J --> K["Tái sử dụng ở môi trường khác"]
```

## 20. Ghi nhớ

Module Terraform là tập hợp cấu hình HCL có thể được gọi và tái sử dụng. Root module là điểm bắt đầu của lần chạy; child module đóng gói một thành phần có trách nhiệm rõ ràng. Giao diện module được thể hiện qua input variables và outputs; provider requirement xác định plugin cần dùng, còn root module thường truyền provider configuration xuống child module.

Khi đóng gói một thành phần, hãy thiết kế input/output trước, dùng kiểu dữ liệu cụ thể, validation phù hợp, giữ resource nội bộ có dependency rõ ràng và chỉ công bố dữ liệu cần thiết. Không cấu hình backend riêng trong child module. Quản lý source/version, tài liệu và thay đổi giao diện như một sản phẩm có vòng đời. Kết hợp fmt, init, validate, plan và review giúp module có thể được tái sử dụng mà vẫn kiểm soát được tác động đến state và hạ tầng.
