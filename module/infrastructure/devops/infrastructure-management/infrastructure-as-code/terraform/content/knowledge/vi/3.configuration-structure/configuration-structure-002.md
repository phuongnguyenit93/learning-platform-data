# Tổ chức các tệp .tf và hiểu cách Terraform nạp cấu hình trong thư mục

Terraform cho phép chia cấu hình hạ tầng thành nhiều tệp để người vận hành dễ tìm, đọc và review. Tuy nhiên, cách chia tệp có quy tắc rõ ràng: **các tệp cấu hình thuộc cùng một thư mục làm việc được Terraform ghép thành một module**, còn thư mục con là một module riêng và chỉ được sử dụng khi được tham chiếu rõ ràng.

Hiểu cách Terraform chọn thư mục, nhận diện tệp và ghép các block giúp tránh lỗi khai báo trùng, tránh đặt nhầm cấu hình vào thư mục không được nạp, đồng thời tạo nền tảng cho việc tổ chức provider, resource, module, biến và output trong một dự án hạ tầng có thể duy trì lâu dài.

## 1. Thư mục làm việc và root module

Một **module** là tập hợp các tệp cấu hình Terraform được xử lý cùng nhau. Khi chạy lệnh Terraform, thư mục cấu hình đang được chọn trở thành module của lần chạy đó. Trong trường hợp phổ biến, thư mục hiện tại của terminal là nơi Terraform tìm cấu hình root module.

Ví dụ, một dự án có thể được tổ chức như sau:

```text
terraform-project/
├── versions.tf
├── providers.tf
├── variables.tf
├── locals.tf
├── main.tf
├── outputs.tf
├── terraform.tfvars
├── .terraform.lock.hcl
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
```

Nếu chạy `terraform plan` trong `terraform-project/`, Terraform nạp cấu hình root module từ các tệp phù hợp nằm trực tiếp trong thư mục đó. Nó không tự động đi sâu vào `modules/network/` để ghép các tệp ở đó vào root module.

Để dùng module mạng, root module cần khai báo một module call, ví dụ:

```hcl
module "network" {
  source = "./modules/network"

  name       = var.project_name
  cidr_block = var.network_cidr
}
```

Khi đánh giá module call, Terraform nạp cấu hình trong thư mục được chỉ định bởi `source` như một module con riêng. Module con có phạm vi biến, resource và output của chính nó; root module truyền đầu vào qua các đối số của module call và nhận kết quả qua output.

Có thể chọn thư mục làm việc khác bằng tùy chọn toàn cục `-chdir`:

```bash
terraform -chdir=./environments/dev init
terraform -chdir=./environments/dev plan
```

Ở đây `environments/dev/` là root module cho các lệnh trên. Vì vậy, trước khi chạy lệnh, cần xác định rõ thư mục nào đang được chọn và state/backend nào gắn với module đó.

## 2. Terraform nhận diện những tệp nào?

Trong một thư mục module, Terraform tự động nạp các tệp cấu hình có phần mở rộng:

- `.tf`: cấu hình viết bằng cú pháp HCL.
- `.tf.json`: cấu hình viết theo dạng JSON tương ứng với mô hình cấu hình Terraform.

Ví dụ, `main.tf`, `network.tf`, `variables.tf` và `outputs.tf` trong cùng một thư mục đều được xem là thành phần của cùng module. Tên tệp không quyết định Terraform sẽ tạo resource nào trước hay sau. Các tệp `.tf` không được thực thi lần lượt như các dòng lệnh; Terraform ghép và đánh giá các khai báo như một cấu hình thống nhất.

Các tệp như `README.md`, `notes.txt`, `diagram.png` hoặc tệp script không phải tệp cấu hình Terraform và không được ghép vào module chỉ vì chúng nằm cùng thư mục. Tệp `.tfvars` cũng có vai trò riêng: nó cung cấp giá trị cho input variable, không khai báo resource, provider hay module call.

Terraform có thể dùng đồng thời HCL và JSON trong một module, nhưng một dự án thường nên thống nhất một kiểu viết chính để dễ đọc và review. HCL là lựa chọn phổ biến vì thể hiện cấu trúc lồng nhau và biểu thức rõ ràng.

## 3. Các tệp .tf trong cùng thư mục được ghép như thế nào?

Terraform xử lý các tệp `.tf` và `.tf.json` trong cùng thư mục như các phần của một module. Ví dụ, các khai báo dưới đây có thể được chia thành nhiều tệp mà vẫn thuộc cùng root module:

**`versions.tf`** — yêu cầu phiên bản Terraform và provider:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

**`providers.tf`** — cấu hình provider:

```hcl
provider "aws" {
  region = var.aws_region
}
```

**`variables.tf`** — khai báo input variable:

```hcl
variable "aws_region" {
  description = "AWS region triển khai tài nguyên"
  type        = string
  default     = "ap-southeast-1"
}

variable "project_name" {
  description = "Tên ngắn của dự án"
  type        = string
}
```

**`main.tf`** — khai báo tài nguyên chính:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"

  tags = {
    Name = "${var.project_name}-vpc"
  }
}
```

**`outputs.tf`** — công bố kết quả cần dùng từ module:

```hcl
output "vpc_id" {
  description = "ID của VPC được tạo"
  value       = aws_vpc.main.id
}
```

Terraform đánh giá `aws_vpc.main` dù resource được khai báo trong `main.tf` và output nằm trong `outputs.tf`. Output có thể tham chiếu resource vì cả hai cùng thuộc một module. Tương tự, provider trong `providers.tf` có thể sử dụng biến được khai báo trong `variables.tf`.

Thứ tự các tệp không tạo ra thứ tự phụ thuộc. Terraform xây dựng đồ thị phụ thuộc từ tham chiếu giữa các block. Ví dụ, biểu thức `aws_vpc.main.id` tạo quan hệ phụ thuộc giữa output và resource. Khi cần biểu diễn phụ thuộc mà không có tham chiếu dữ liệu trực tiếp, có thể dùng `depends_on` ở những vị trí Terraform hỗ trợ.

## 4. Tên tệp là quy ước tổ chức, không phải cú pháp bắt buộc

Terraform không yêu cầu phải có tệp tên `main.tf`, `variables.tf` hay `outputs.tf`. Những tên này là quy ước phổ biến giúp người đọc tìm đúng loại khai báo.

| Tên tệp thường dùng | Nội dung thường đặt trong đó |
| --- | --- |
| `versions.tf` | `terraform` block, phiên bản Terraform và yêu cầu provider |
| `providers.tf` | Các cấu hình provider và alias provider |
| `variables.tf` | Khai báo input variable |
| `locals.tf` | Các giá trị local dùng lại trong module |
| `main.tf` | Resource và module call chính |
| `network.tf`, `compute.tf`, `storage.tf` | Resource được nhóm theo miền chức năng |
| `data.tf` | Data source dùng để đọc thông tin từ nền tảng hoặc module khác |
| `outputs.tf` | Output của module |

Với module nhỏ, một tệp `main.tf` có thể đủ rõ ràng. Khi số lượng tài nguyên tăng, có thể tách theo loại tài nguyên hoặc miền nghiệp vụ. Mục tiêu là giúp người review hiểu phạm vi thay đổi và quan hệ giữa các thành phần, không phải đạt một số lượng tệp cố định.

Không nên tách mỗi resource thành một tệp riêng nếu điều đó làm việc tìm kiếm và review khó hơn. Ngược lại, một tệp quá dài chứa nhiều thành phần ít liên quan cũng làm tăng chi phí bảo trì. Hãy chọn ranh giới tệp theo cách nhóm có thể hiểu và cập nhật cấu hình một cách nhất quán.

## 5. Tên và phạm vi khai báo phải duy nhất trong module

Vì nhiều tệp được ghép thành một module, các khai báo cùng loại phải có địa chỉ hoặc tên phù hợp để phân biệt. Ví dụ, hai tệp trong cùng thư mục không thể cùng khai báo hai resource có cùng type và local name:

```hcl
# main.tf
resource "aws_s3_bucket" "logs" {
  bucket = "example-project-logs"
}
```

```hcl
# storage.tf
resource "aws_s3_bucket" "logs" {
  bucket = "example-project-archive"
}
```

Hai block trên cùng tạo địa chỉ `aws_s3_bucket.logs` trong một module nên gây lỗi khai báo trùng. Nếu cần hai bucket, hãy đặt local name khác nhau:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "example-project-logs"
}

resource "aws_s3_bucket" "archive" {
  bucket = "example-project-archive"
}
```

Việc chia block sang các tệp khác nhau không tạo ra namespace mới. Namespace riêng chỉ xuất hiện khi khai báo nằm trong module khác, ví dụ một module con được gọi bằng `module "network"`.

## 6. Phân biệt tệp cấu hình .tf và tệp giá trị .tfvars

Tệp `.tf` khai báo cấu trúc module: resource, data source, provider, variable, local, output và module call. Tệp `.tfvars` gán giá trị cho các input variable đã khai báo trong cấu hình.

Ví dụ, `variables.tf` khai báo:

```hcl
variable "project_name" {
  type = string
}

variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}
```

Trong khi đó, `terraform.tfvars` có thể cung cấp:

```hcl
project_name = "payments-dev"
aws_region   = "ap-southeast-1"
```

Terraform tự động nạp các tệp giá trị theo các quy tắc thông dụng sau:

- `terraform.tfvars` và `terraform.tfvars.json` được tự động nạp nếu tồn tại.
- Các tệp có tên kết thúc bằng `.auto.tfvars` hoặc `.auto.tfvars.json` cũng được tự động nạp; nếu có nhiều tệp, Terraform xử lý theo thứ tự tên tệp từ điển.
- Có thể chỉ định tệp khác bằng `-var-file=ten-tep.tfvars` khi chạy lệnh hỗ trợ biến đầu vào.
- Có thể truyền trực tiếp giá trị qua `-var`, hoặc dùng biến môi trường theo quy ước `TF_VAR_<ten_bien>`.

Khi nhiều nguồn cùng gán một biến, quy tắc ưu tiên của Terraform quyết định giá trị cuối cùng. Theo thứ tự ưu tiên tăng dần: giá trị `default` trong khai báo variable, biến môi trường `TF_VAR_...`, tệp `terraform.tfvars`/`terraform.tfvars.json`, các tệp `*.auto.tfvars`/`*.auto.tfvars.json`, rồi các tùy chọn `-var` và `-var-file` trên dòng lệnh. Với nhiều tệp auto hoặc nhiều đối số dòng lệnh, giá trị được xử lý sau cùng có độ ưu tiên cao hơn. Khi debug một giá trị không như mong đợi, hãy kiểm tra toàn bộ nguồn đầu vào và thứ tự ưu tiên này.

Tệp `.tfvars` không tự khai báo biến. Nếu gán một tên không có input variable tương ứng, Terraform sẽ cảnh báo về giá trị của biến chưa được khai báo. Vì vậy cần khai báo biến trong `.tf` trước, sau đó mới gán giá trị trong `.tfvars`. Các giá trị trong tệp biến của root module không tự động trở thành giá trị của module con; root module cần truyền chúng qua các đối số trong module call.

Các tệp biến có thể chứa thông tin nhạy cảm. Hãy dùng biến môi trường hoặc kho bí mật phù hợp cho dữ liệu bí mật, giới hạn quyền đọc và tránh commit tệp chứa mật khẩu, token hoặc khóa vào kho mã nguồn. `.gitignore` có thể được dùng để loại các tệp biến cục bộ khỏi Git; nhóm vẫn nên cung cấp một tệp ví dụ không chứa bí mật như `terraform.tfvars.example` để mô tả các đầu vào cần thiết.

## 7. Những tệp và thư mục phụ trợ thường gặp

Không phải mọi tệp xuất hiện trong thư mục dự án đều là cấu hình module.

| Tệp hoặc thư mục | Vai trò | Cách quản lý |
| --- | --- | --- |
| `.terraform/` | Dữ liệu làm việc cục bộ, metadata backend và provider/module đã tải | Thường không commit; có thể tạo lại bằng `terraform init` |
| `.terraform.lock.hcl` | Ghi nhận phiên bản provider đã chọn và checksum liên quan | Thường nên commit để các lần khởi tạo có lựa chọn provider nhất quán |
| `terraform.tfstate` | State khi dùng local backend mặc định | Có thể chứa dữ liệu nhạy cảm; bảo vệ và sao lưu, không commit công khai |
| `terraform.tfstate.backup` | Bản sao state cục bộ được tạo trong một số thao tác | Bảo vệ như state chính |
| `*.tfplan` hoặc `tfplan` | Kế hoạch đã lưu để review và apply | Có thể chứa dữ liệu nhạy cảm; giới hạn quyền truy cập và thời gian lưu |
| `*.tfvars` | Giá trị đầu vào theo môi trường | Quản lý cẩn thận, không đưa bí mật vào Git |
| `README.md` | Hướng dẫn sử dụng module hoặc dự án | Tài liệu cho con người, không phải cấu hình Terraform |

`.terraform.lock.hcl` có tên chứa `.hcl`, nhưng đây là tệp khóa dependency được Terraform quản lý, không phải nơi để viết resource hay biến. Tương tự, state và plan là dữ liệu phục vụ vòng đời vận hành; chúng không thay thế các tệp HCL nguồn.

## 8. Tổ chức root module và các module con theo môi trường

Một dự án có thể chọn một trong nhiều cách tổ chức thư mục. Ví dụ, mỗi môi trường có root module riêng và cùng gọi các module dùng chung:

```text
infrastructure/
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   └── application/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
└── environments/
    ├── dev/
    │   ├── versions.tf
    │   ├── providers.tf
    │   ├── main.tf
    │   └── dev.tfvars
    └── prod/
        ├── versions.tf
        ├── providers.tf
        ├── main.tf
        └── prod.tfvars
```

Trong ví dụ này, `environments/dev/` và `environments/prod/` là hai root module riêng. Mỗi thư mục có thể có backend, workspace, đầu vào và state riêng theo thiết kế triển khai. Các thư mục trong `modules/` là module con được gọi qua `source`; chúng không tự trở thành root module chỉ vì nằm trong cùng repository.

Ví dụ `environments/dev/main.tf`:

```hcl
module "network" {
  source = "../../modules/network"

  name       = "payments-dev"
  cidr_block = "10.30.0.0/16"
}

module "application" {
  source = "../../modules/application"

  environment = "dev"
  network_id  = module.network.vpc_id
}
```

Tham chiếu `module.network.vpc_id` giúp Terraform xác định phụ thuộc giữa module ứng dụng và module mạng. Terraform có thể lập đồ thị để tạo mạng trước khi tạo thành phần ứng dụng cần ID của mạng đó.

Việc tách môi trường thành các root module giúp ranh giới state và quyền triển khai rõ ràng, nhưng cũng cần chuẩn hóa module dùng chung và cách truyền đầu vào. Không nên sao chép toàn bộ cấu hình giữa các môi trường nếu có thể tái sử dụng module và chỉ thay đổi giá trị đầu vào có chủ đích.

## 9. Kiểm tra cách Terraform nạp cấu hình

Có thể dùng quy trình sau để kiểm tra một thư mục cấu hình:

```bash
# Chọn đúng thư mục root module
terraform -chdir=./environments/dev init

# Định dạng các tệp HCL trong module đang làm việc
terraform -chdir=./environments/dev fmt -check

# Kiểm tra cấu hình sau khi đã khởi tạo dependency
terraform -chdir=./environments/dev validate

# Xem kế hoạch với tệp giá trị cụ thể
terraform -chdir=./environments/dev plan -var-file=dev.tfvars
```

`terraform fmt` giúp định dạng nhất quán các tệp cấu hình. `terraform validate` kiểm tra cú pháp và tính nhất quán nội bộ của cấu hình; lệnh này thường cần thư mục đã được khởi tạo bằng `terraform init`. `terraform plan` đánh giá cấu hình trong root module đang chọn cùng các module con được gọi, đầu vào và thông tin state tương ứng.

Nếu một resource được đặt trong thư mục con nhưng không xuất hiện trong kế hoạch, hãy kiểm tra xem thư mục đó có được gọi bằng module block hay không. Nếu một biến nhận giá trị bất ngờ, kiểm tra các tệp `.tfvars`, biến môi trường và đối số dòng lệnh. Nếu Terraform báo khai báo trùng, tìm các block cùng địa chỉ trong tất cả tệp `.tf` và `.tf.json` của module, vì lỗi có thể nằm ở hai tệp khác nhau.

## 10. Những nhầm lẫn thường gặp

**“Terraform chỉ đọc `main.tf`.”** Không đúng. Terraform nạp các tệp `.tf` và `.tf.json` trong thư mục module; `main.tf` chỉ là quy ước đặt tên.

**“Tệp `.tf` được chạy theo thứ tự tên tệp.”** Không đúng. Các tệp được ghép thành một module và Terraform xây dựng quan hệ phụ thuộc từ tham chiếu giữa các block.

**“Terraform tự động nạp mọi thư mục con.”** Không đúng. Thư mục con là module riêng và cần được tham chiếu qua module call hoặc được chọn trực tiếp làm thư mục root module cho một lần chạy.

**“`terraform.tfvars` là nơi khai báo resource.”** Không đúng. Tệp này gán giá trị cho input variable; khai báo resource và variable nằm trong tệp cấu hình `.tf` hoặc `.tf.json`.

**“Đặt hai resource trong hai tệp khác nhau thì chúng có thể dùng cùng tên.”** Không đúng. Các tệp trong cùng module dùng chung phạm vi tên của module; resource cùng type và local name vẫn bị trùng địa chỉ.

## 11. Tự kiểm tra mức độ hiểu bài

1. Trong một thư mục có `main.tf`, `network.tf`, `variables.tf` và `outputs.tf`, Terraform xem chúng là một hay nhiều module? Vì sao?
2. Nếu đặt một resource trong `modules/network/main.tf`, điều gì cần có trong root module để Terraform sử dụng resource đó?
3. Tên `main.tf` có ý nghĩa đặc biệt với Terraform hay chỉ là quy ước? Các tệp cấu hình được xử lý theo thứ tự tên tệp hay theo đồ thị phụ thuộc?
4. Phân biệt mục đích của `variables.tf` và `terraform.tfvars`.
5. Khi cùng một biến được gán trong `terraform.tfvars`, `dev.auto.tfvars` và bằng tùy chọn `-var`, nguồn nào có độ ưu tiên cao nhất?
6. Vì sao không nên commit state, tệp plan hoặc tệp biến có bí mật vào repository công khai?
7. Nếu Terraform báo hai resource có cùng địa chỉ dù chúng nằm trong hai tệp khác nhau, cần kiểm tra điều gì?

Khi trả lời được các câu hỏi này, người học có thể chọn đúng root module, tổ chức các tệp `.tf` theo quy ước dễ bảo trì, hiểu ranh giới giữa module cha và module con, đồng thời chẩn đoán các lỗi thường gặp liên quan đến cách Terraform nạp cấu hình.
