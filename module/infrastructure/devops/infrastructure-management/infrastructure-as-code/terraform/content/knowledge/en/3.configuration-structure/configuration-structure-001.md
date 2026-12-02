# Phân biệt root module với child module trong một dự án

## 1. Vì sao cần hiểu cấu trúc module?

Một dự án Terraform có thể bắt đầu chỉ với vài tài nguyên trong một thư mục. Khi hạ tầng phát triển, cấu hình thường tăng lên: mạng, máy chủ, cơ sở dữ liệu, lưu trữ, quyền truy cập và các dịch vụ dùng chung. Nếu tất cả được đặt trong một nhóm tệp lớn, việc tìm kiếm, thay đổi và tái sử dụng cấu hình sẽ ngày càng khó khăn.

Terraform cung cấp cơ chế module để tổ chức cấu hình thành những đơn vị có giao diện rõ ràng. Trong một dự án, **root module** là module ở thư mục mà người vận hành dùng làm điểm chạy Terraform; **child module** là module được gọi từ một module khác thông qua khối `module`. Root module thường điều phối toàn bộ cấu hình triển khai, còn child module đóng gói một phần hạ tầng để có thể tái sử dụng và quản lý độc lập về mặt cấu trúc mã.

Phân biệt đúng hai loại module giúp người viết HCL xác định nơi đặt cấu hình provider, biến đầu vào, output, tài nguyên và cách truyền dữ liệu giữa các phần của dự án. Đây là nền tảng để xây dựng cấu hình Terraform có tổ chức, kiểm soát được đồ thị phụ thuộc và hỗ trợ quy trình plan/apply.

## 2. Module trong Terraform là gì?

Module là tập hợp các tệp cấu hình Terraform trong cùng một thư mục. Các tệp `.tf` trong một thư mục được Terraform đọc như một cấu hình thống nhất, không phụ thuộc việc người viết chia chúng thành `main.tf`, `variables.tf`, `outputs.tf` hay các tên tệp khác.

Một module có thể bao gồm:

- **Resource:** khai báo tài nguyên hạ tầng cần quản lý.
- **Data source:** đọc thông tin về tài nguyên hoặc dữ liệu đã tồn tại.
- **Input variable:** nhận giá trị từ nơi gọi module.
- **Output:** công bố giá trị để module gọi có thể sử dụng.
- **Provider requirement:** khai báo module cần provider nào và các ràng buộc phiên bản liên quan.
- **Terraform settings:** khai báo các yêu cầu và thiết lập Terraform áp dụng cho module.

Module có thể được sử dụng trực tiếp làm root module hoặc được một module khác gọi làm child module. Vì vậy, root và child mô tả **vai trò của module trong một lần chạy Terraform**, không phải hai loại cú pháp hay hai loại tài nguyên khác nhau.

## 3. Root module

Root module là module gốc mà Terraform sử dụng khi người vận hành chạy các lệnh như `terraform init`, `terraform plan` và `terraform apply`. Trong cách làm phổ biến, đó là thư mục làm việc hiện tại chứa các tệp cấu hình của lần triển khai.

Ví dụ, nếu chạy Terraform trong thư mục `environments/dev`, các tệp Terraform ở thư mục đó tạo thành root module của lần chạy:

```text
terraform-project/
└── environments/
    └── dev/
        ├── main.tf
        ├── variables.tf
        ├── outputs.tf
        └── terraform.tf
```

Root module thường đảm nhiệm các trách nhiệm sau:

1. Khai báo các yêu cầu chung của lần triển khai, như phiên bản Terraform và các provider cần dùng.
2. Cấu hình provider, ví dụ chọn khu vực AWS hoặc thông tin kết nối đến nền tảng.
3. Nhận các giá trị đầu vào cho môi trường triển khai.
4. Gọi các child module cần thiết và truyền dữ liệu cho chúng.
5. Kết nối output giữa các module và công bố những giá trị mà người vận hành hoặc hệ thống bên ngoài cần sử dụng.

Root module có thể khai báo resource trực tiếp. Việc dùng child module là lựa chọn tổ chức cấu hình; Terraform không yêu cầu mọi resource đều phải nằm trong module con.

Một dự án có thể có nhiều thư mục root module, chẳng hạn `environments/dev` và `environments/prod`. Khi chạy Terraform trong mỗi thư mục, mỗi thư mục trở thành một root module riêng và thường có state riêng theo cách cấu hình backend hoặc workspace của dự án.

## 4. Child module

Child module là module được gọi từ một module khác bằng khối `module`. Nó thường nằm trong thư mục con của dự án hoặc được lấy từ Terraform Registry, kho Git hay nguồn module được hỗ trợ khác.

Ví dụ cấu trúc dự án:

```text
terraform-project/
├── environments/
│   └── dev/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
```

Trong cấu trúc này, `environments/dev` là root module khi chạy Terraform tại đó. `modules/network` là child module nếu root module gọi nó qua `module "network"`.

Child module thường đóng gói một trách nhiệm cụ thể, ví dụ:

- Tạo mạng ảo và subnet.
- Tạo cụm máy chủ và cấu hình liên quan.
- Tạo bucket lưu trữ cùng chính sách truy cập.
- Thiết lập một nhóm tài nguyên dùng chung cho nhiều môi trường.

Một child module nên có giao diện dễ hiểu. Input variables mô tả dữ liệu mà module cần nhận; outputs mô tả kết quả module cung cấp. Nhờ đó, nơi gọi không cần phụ thuộc vào từng chi tiết triển khai bên trong module.

## 5. Root module gọi child module như thế nào?

Root module gọi child module bằng một khối `module`. Thuộc tính `source` cho biết vị trí lấy module. Với module cục bộ trong ví dụ trên, root module dùng đường dẫn tương đối:

```hcl
module "network" {
  source = "../../modules/network"

  name     = "dev-network"
  vpc_cidr = var.vpc_cidr
}
```

Tên `network` là nhãn của lần gọi module. Root module có thể tham chiếu các output của lần gọi này bằng biểu thức `module.network.<output_name>`. Đường dẫn `source` ở ví dụ được tính từ thư mục của module đang gọi.

Các giá trị được gán trong khối `module` tương ứng với input variables mà child module khai báo. Nếu child module yêu cầu một biến bắt buộc mà nơi gọi không truyền giá trị và biến đó không có giá trị mặc định, Terraform sẽ báo lỗi khi đánh giá cấu hình.

### Ví dụ hoàn chỉnh với một module mạng

Ví dụ sau dùng AWS để minh họa cách root module gọi child module. Child module tạo một VPC; root module truyền tên và dải CIDR rồi xuất ID của VPC.

**Cấu trúc thư mục**

```text
terraform-project/
└── environments/
    └── dev/
        ├── main.tf
        ├── variables.tf
        ├── outputs.tf
        └── modules/
            └── network/
                ├── main.tf
                ├── variables.tf
                └── outputs.tf
```

Để giữ ví dụ gọn, child module được đặt bên trong thư mục `dev`. Với cách tổ chức dùng chung nhiều môi trường, có thể đặt thư mục `modules` ở cấp dự án và điều chỉnh đường dẫn `source` tương ứng.

**Root module — `main.tf`**

```hcl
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

module "network" {
  source = "./modules/network"

  name     = "dev-network"
  vpc_cidr = var.vpc_cidr
}
```

**Root module — `variables.tf`**

```hcl
variable "vpc_cidr" {
  description = "Dải địa chỉ IPv4 của VPC môi trường dev"
  type        = string
  default     = "10.20.0.0/16"
}
```

**Root module — `outputs.tf`**

```hcl
output "vpc_id" {
  description = "ID của VPC do child module tạo"
  value       = module.network.vpc_id
}
```

**Child module — `modules/network/main.tf`**

```hcl
resource "aws_vpc" "this" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name = var.name
  }
}
```

**Child module — `modules/network/variables.tf`**

```hcl
variable "name" {
  description = "Tên gắn cho VPC"
  type        = string
}

variable "vpc_cidr" {
  description = "Dải địa chỉ IPv4 của VPC"
  type        = string
}
```

**Child module — `modules/network/outputs.tf`**

```hcl
output "vpc_id" {
  description = "ID của VPC được tạo"
  value       = aws_vpc.this.id
}
```

Khi Terraform xử lý cấu hình, root module truyền `name` và `vpc_cidr` vào child module. Child module dùng hai giá trị đó để cấu hình resource `aws_vpc.this`, rồi xuất `vpc_id`. Root module đọc giá trị này thông qua `module.network.vpc_id` và công bố lại dưới tên output `vpc_id`.

Ví dụ thể hiện luồng dữ liệu một chiều qua giao diện module:

```mermaid
flowchart TD
    A[Input của root module] --> B[Khối module network]
    B --> C[Input variables của child module]
    C --> D[Resource aws_vpc.this]
    D --> E[Output vpc_id của child]
    E --> F[Output của root module]
```

Để thực hành, cần có thông tin xác thực AWS hợp lệ và quyền tạo VPC. Ví dụ chỉ minh họa cấu trúc module; hãy chạy `terraform init` và `terraform validate` trước khi xem `terraform plan`. Chỉ thực hiện `terraform apply` sau khi đã xem xét kế hoạch và xác nhận tài nguyên, khu vực cùng chi phí dự kiến phù hợp.

## 6. Truyền provider từ root module xuống child module

Provider là thành phần kết nối Terraform với nền tảng quản lý hạ tầng. Trong thiết kế module phổ biến, root module cấu hình provider, còn child module khai báo provider mà nó yêu cầu và nhận cấu hình provider từ module gọi.

Ví dụ trên khai báo cấu hình `provider "aws"` ở root module. Child module có thể sử dụng cấu hình AWS mặc định được kế thừa từ root module. Child module vẫn nên khai báo `required_providers` để xác định địa chỉ nguồn provider và ràng buộc phiên bản mà nó cần:

```hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}
```

Khối này khai báo yêu cầu provider, không tạo một cấu hình kết nối AWS riêng. Thông tin như khu vực hoặc cấu hình xác thực thường được quản lý ở root module để các module con sử dụng nhất quán.

Nếu dự án cần nhiều cấu hình provider, chẳng hạn hai khu vực AWS hoặc hai tài khoản, root module có thể khai báo provider alias rồi truyền cấu hình cụ thể qua thuộc tính `providers` trong khối `module`:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-northeast-1"
}

module "network_secondary" {
  source = "./modules/network"

  providers = {
    aws = aws.secondary
  }

  name     = "secondary-network"
  vpc_cidr = "10.30.0.0/16"
}
```

Trong ví dụ này, child module nhận cấu hình provider được ánh xạ từ `aws.secondary`. Khi dùng provider alias, cần khai báo và truyền ánh xạ phù hợp; không nên giả định mọi cấu hình alias đều tự động được kế thừa như provider mặc định.

## 7. Root module và child module phối hợp trong đồ thị phụ thuộc

Terraform xây dựng đồ thị phụ thuộc từ các tham chiếu trong cấu hình. Khi root module truyền một giá trị vào child module, hoặc một resource tham chiếu output của module, các mối quan hệ đó giúp Terraform xác định thứ tự thao tác.

Ví dụ, nếu một module mạng xuất ra subnet ID và một module máy chủ nhận subnet ID làm input, Terraform có thể suy ra module máy chủ phụ thuộc vào kết quả của module mạng. Nhờ vậy, tài nguyên mạng cần thiết sẽ được xử lý trước khi tài nguyên máy chủ sử dụng nó.

```mermaid
flowchart TD
    A[Root module] --> B[Child module: network]
    A --> C[Child module: compute]
    B --> D[Output subnet_id]
    D --> E[Input subnet_id của compute]
    E --> F[Resource máy chủ]
```

Hãy ưu tiên thể hiện phụ thuộc bằng tham chiếu dữ liệu thực tế, ví dụ `subnet_id = module.network.subnet_id`. Cách này vừa truyền dữ liệu vừa giúp Terraform hiểu quan hệ giữa các phần. Chỉ dùng `depends_on` khi có một phụ thuộc cần thiết mà Terraform không thể suy ra từ các tham chiếu thông thường.

## 8. Module có state riêng không?

Một nhầm lẫn phổ biến là cho rằng mỗi child module có một state độc lập. Trong một lần chạy Terraform, các resource thuộc root module và các child module được quản lý trong state của root module đó. Child module giúp chia cấu hình thành các phần có ranh giới rõ ràng, nhưng bản thân việc tách thư mục và gọi bằng khối `module` không tạo ra state riêng.

Ví dụ, resource VPC trong child module ở trên có địa chỉ trong state tương tự:

```text
module.network.aws_vpc.this
```

Địa chỉ này cho biết resource nằm trong lần gọi module có nhãn `network`, thuộc loại `aws_vpc` và tên cục bộ `this`. Root module có thể dùng output của child module, còn Terraform quản lý toàn bộ các resource trong cây module bằng state của root module.

Nếu cần tách vòng đời triển khai hoặc quyền quản lý state, hãy thiết kế các root module riêng với backend hoặc workspace phù hợp. Không nên xem child module như một ranh giới bảo mật, phân quyền hay triển khai độc lập.

## 9. So sánh root module và child module

| Khía cạnh | Root module | Child module |
|---|---|---|
| Vai trò | Điểm bắt đầu của một lần chạy Terraform | Đơn vị được module khác gọi |
| Vị trí | Thư mục mà người vận hành chạy lệnh Terraform | Thư mục được tham chiếu trong thuộc tính `source` |
| Cách sử dụng | Chạy `init`, `plan`, `apply` tại đây | Được tải và đánh giá như một phần của root module |
| Provider | Thường cấu hình provider cho lần triển khai | Khai báo provider requirement và nhận cấu hình provider từ nơi gọi |
| Đầu vào | Nhận biến từ tệp biến, môi trường hoặc tham số CLI | Nhận input variables từ khối `module` |
| Đầu ra | Công bố kết quả cho người vận hành hoặc hệ thống bên ngoài | Công bố output để module gọi sử dụng |
| State | Gắn với state của lần chạy Terraform | Resource được ghi trong state của root module gọi nó |
| Mục đích tổ chức | Kết nối các phần của một môi trường triển khai | Đóng gói, tái sử dụng và phân chia trách nhiệm cấu hình |

## 10. Nguyên tắc tổ chức module trong dự án

Khi thiết kế cấu trúc Terraform, có thể áp dụng các nguyên tắc sau:

- **Đặt ranh giới theo trách nhiệm:** mỗi child module nên giải quyết một nhóm chức năng hạ tầng có ý nghĩa, chẳng hạn mạng, lưu trữ hoặc máy chủ.
- **Thiết kế input và output rõ ràng:** chỉ yêu cầu các giá trị module thực sự cần và chỉ xuất những dữ liệu nơi gọi cần sử dụng.
- **Giữ cấu hình môi trường ở root module:** root module thường tập trung provider, giá trị theo môi trường và cách ghép các module.
- **Hạn chế phụ thuộc ngầm:** truyền dữ liệu qua input/output để thể hiện mối quan hệ giữa các module.
- **Tái sử dụng có chủ đích:** tạo module dùng chung khi có nhu cầu thực tế; tránh chia quá nhỏ khiến người đọc phải lần theo nhiều tầng chỉ để hiểu một thay đổi đơn giản.
- **Quản lý nguồn module:** với module từ Registry hoặc Git, nên chọn phiên bản hoặc ref rõ ràng và xem xét thay đổi trước khi nâng cấp.
- **Kiểm tra trước khi áp dụng:** sau khi thay đổi module, chạy `terraform init` khi nguồn hoặc yêu cầu module thay đổi, kiểm tra cấu hình và đọc kỹ `terraform plan`.

Một module tốt có giao diện ổn định, trách nhiệm dễ giải thích và ít phụ thuộc vào chi tiết nội bộ của nơi gọi. Khi cần thay đổi cách triển khai, người duy trì có thể chỉnh sửa bên trong module mà ít làm ảnh hưởng đến cấu hình gọi nếu giao diện input/output vẫn tương thích.

## 11. Những hiểu lầm thường gặp

- **“Mọi thư mục con đều tự động là child module.”** Không đúng. Terraform xử lý một thư mục như một module riêng; thư mục con chỉ tham gia cây module khi được gọi bằng khối `module`.
- **“Root module luôn là thư mục gốc của kho Git.”** Không đúng. Root module là thư mục được dùng làm điểm chạy Terraform. Một kho mã có thể chứa nhiều root module ở các thư mục khác nhau.
- **“Tên tệp quyết định module.”** Không đúng. Các tệp `.tf` trong cùng thư mục thuộc cùng module; việc đặt tên `main.tf` hay `network.tf` chỉ giúp tổ chức nội dung.
- **“Child module tự có state độc lập.”** Không đúng. Các module trong cùng một lần chạy chia sẻ state của root module.
- **“Child module phải tự cấu hình provider và thông tin xác thực.”** Không đúng. Thiết kế phổ biến là root module cấu hình provider và truyền cấu hình cần thiết xuống module con.
- **“Tách cấu hình thành nhiều module luôn tốt hơn.”** Không hẳn. Module có ích khi ranh giới trách nhiệm và khả năng tái sử dụng đủ rõ; quá nhiều module nhỏ làm tăng độ phức tạp khi đọc và thay đổi.

## 12. Ghi nhớ

Root module là điểm bắt đầu của một lần chạy Terraform, nơi thường cấu hình provider, nhận dữ liệu theo môi trường và kết nối các phần hạ tầng. Child module là cấu hình được gọi qua khối `module`, nhận input variables và cung cấp outputs để đóng gói một phần chức năng hạ tầng.

Hai loại module phối hợp thông qua `source`, input variables, outputs và cấu hình provider được truyền từ nơi gọi. Terraform xây dựng đồ thị phụ thuộc từ các tham chiếu giữa chúng và quản lý các resource trong state của root module. Hiểu rõ ranh giới này giúp tổ chức dự án Terraform dễ đọc, tái sử dụng và triển khai có kiểm soát hơn.
