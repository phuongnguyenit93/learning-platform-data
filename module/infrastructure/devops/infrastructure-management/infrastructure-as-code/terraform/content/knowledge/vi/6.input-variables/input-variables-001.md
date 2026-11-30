# Khai báo variable với type, description và default

Input variable giúp một cấu hình Terraform nhận giá trị từ bên ngoài module. Nhờ đó, cùng một bộ mã có thể triển khai ở nhiều môi trường với region, kích thước máy, số lượng instance hoặc tên tài nguyên khác nhau mà không phải sửa trực tiếp các resource. Khi khai báo variable, ba thuộc tính thường dùng là `type`, `description` và `default`: chúng xác định kiểu dữ liệu được chấp nhận, giải thích mục đích của đầu vào và quyết định biến có bắt buộc người gọi cung cấp hay không.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, input variable là một phần của cách đóng gói cấu hình thành module có thể tái sử dụng. Một khai báo rõ ràng giúp người dùng module hiểu cần truyền dữ liệu gì, giảm lỗi kiểu dữ liệu và tạo điều kiện cho quy trình `plan/apply` được kiểm soát giữa các môi trường.

## 1. Cấu trúc cơ bản của một variable block

Input variable được khai báo bằng block `variable` trong tệp `.tf`. Ví dụ:

```hcl
variable "region" {
  type        = string
  description = "Region where resources will be deployed"
  default     = "ap-southeast-1"
}
```

Block này có bốn phần cần nhận biết:

- `variable "region"` khai báo một input variable có tên `region`. Tên biến được dùng khi tham chiếu trong cấu hình và khi truyền giá trị từ bên ngoài.
- `type` xác định kiểu dữ liệu hoặc type constraint mà giá trị đầu vào phải đáp ứng.
- `description` mô tả ý nghĩa, đơn vị, phạm vi hoặc cách sử dụng biến. Đây là thông tin tài liệu cho người dùng module.
- `default` cung cấp giá trị mặc định khi người gọi không truyền giá trị khác. Nếu bỏ thuộc tính này, biến là bắt buộc phải có giá trị khi Terraform cần đánh giá cấu hình.

Các thuộc tính `type`, `description` và `default` không có vai trò giống nhau. `type` giúp Terraform kiểm tra và chuyển đổi kiểu khi có thể; `description` giúp con người hiểu hợp đồng đầu vào; `default` quyết định hành vi khi không có giá trị được truyền vào.

Tên biến nên mô tả đúng nội dung, dùng chữ thường và dấu gạch dưới để dễ đọc, ví dụ `instance_count`, `environment`, `subnet_ids`. Tránh những tên chung chung như `value`, `input1` hoặc `setting` nếu không có ngữ cảnh giải thích.

## 2. Khai báo type để kiểm soát dữ liệu đầu vào

Type constraint cho biết Terraform mong đợi kiểu dữ liệu nào. Khai báo kiểu rõ ràng giúp phát hiện lỗi sớm và làm rõ cách người gọi module phải cung cấp dữ liệu.

### 2.1. Các kiểu dữ liệu nguyên thủy

Terraform có ba kiểu nguyên thủy thường dùng:

| Kiểu | Dữ liệu | Ví dụ |
|---|---|---|
| `string` | Chuỗi ký tự | `"production"`, `"ap-southeast-1"` |
| `number` | Số nguyên hoặc số thập phân | `2`, `0.75`, `1024` |
| `bool` | Giá trị logic | `true`, `false` |

Ví dụ khai báo:

```hcl
variable "environment" {
  type        = string
  description = "Deployment environment name"
  default     = "development"
}

variable "instance_count" {
  type        = number
  description = "Number of application instances"
  default     = 2
}

variable "enable_monitoring" {
  type        = bool
  description = "Whether monitoring resources should be enabled"
  default     = true
}
```

Khi tham chiếu trong cấu hình, dùng tiền tố `var.` theo sau là tên biến:

```hcl
resource "example_instance" "app" {
  count = var.instance_count

  # Các thuộc tính khác phụ thuộc provider cụ thể.
}
```

Trong ví dụ, `var.instance_count` là giá trị đầu vào của module. Terraform dùng nó để xác định số instance cần quản lý. `example_instance` chỉ là tên minh họa, không phải resource type của một provider cụ thể.

### 2.2. Kiểu collection: list, set và map

Collection chứa nhiều phần tử. Kiểu phần tử được đặt trong ngoặc của type constraint.

| Kiểu | Đặc điểm | Ví dụ |
|---|---|---|
| `list(string)` | Danh sách có thứ tự, phần tử cùng kiểu | `["web", "api"]` |
| `set(string)` | Tập hợp các phần tử duy nhất, không dựa vào thứ tự | `["web", "api"]` |
| `map(string)` | Tập hợp cặp khóa và giá trị, mọi giá trị cùng kiểu | `{ owner = "platform", env = "dev" }` |

Ví dụ:

```hcl
variable "availability_zones" {
  type        = list(string)
  description = "Availability zones used by the deployment"
  default     = ["ap-southeast-1a", "ap-southeast-1b"]
}

variable "allowed_cidrs" {
  type        = set(string)
  description = "Unique CIDR ranges allowed to access the service"
  default     = ["10.10.0.0/16", "10.20.0.0/16"]
}

variable "common_tags" {
  type        = map(string)
  description = "Tags applied to resources managed by this module"
  default = {
    managed_by = "terraform"
    team       = "platform"
  }
}
```

Dùng `list` khi thứ tự phần tử có ý nghĩa hoặc cần truy cập theo chỉ số. Dùng `set` khi chỉ quan tâm tập giá trị duy nhất. Dùng `map` khi cần tra cứu theo khóa, chẳng hạn nhóm tag hoặc cấu hình theo tên môi trường.

### 2.3. Kiểu cấu trúc: object và tuple

`object` mô tả một giá trị gồm nhiều thuộc tính có tên, mỗi thuộc tính có kiểu riêng. `tuple` mô tả một dãy phần tử theo vị trí, trong đó mỗi vị trí có thể có kiểu khác nhau.

Ví dụ object:

```hcl
variable "network" {
  type = object({
    name       = string
    cidr_block = string
    public     = bool
  })

  description = "Network settings used by this module"

  default = {
    name       = "app-network"
    cidr_block = "10.30.0.0/16"
    public     = false
  }
}
```

Giá trị truyền vào `network` phải có các thuộc tính được khai báo trong object type với kiểu tương ứng. Khi sử dụng, có thể truy cập từng thuộc tính bằng biểu thức như `var.network.cidr_block`.

Ví dụ tuple:

```hcl
variable "service_ports" {
  type        = tuple([string, number, bool])
  description = "Service name, port number, and whether TLS is enabled"
  default     = ["https", 443, true]
}
```

Tuple phù hợp với cấu trúc có số phần tử và kiểu tại từng vị trí cố định. Trong cấu hình hạ tầng thông thường, `object` thường dễ đọc hơn khi các giá trị có ý nghĩa riêng và cần được truy cập theo tên thuộc tính.

### 2.4. Kiểu any

`any` là một placeholder trong type constraint, cho phép Terraform suy luận kiểu phù hợp từ giá trị thực tế. Nó hữu ích khi module thực sự cần nhận dữ liệu có cấu trúc chưa biết trước, chẳng hạn một module trung gian chuyển tiếp giá trị tới một module khác.

```hcl
variable "custom_settings" {
  type        = any
  description = "Custom settings forwarded to a downstream module"
}
```

Không nên dùng `any` chỉ để tránh suy nghĩ về kiểu dữ liệu. Nếu cấu trúc đầu vào đã biết, hãy khai báo `object`, `map`, `list` hoặc kiểu cụ thể. Type constraint rõ ràng giúp người dùng hiểu hợp đồng đầu vào và Terraform phát hiện lỗi sớm hơn.

## 3. Viết description có ích cho người dùng module

`description` là chuỗi văn bản giải thích ý nghĩa của biến. Terraform có thể hiển thị mô tả này trong tài liệu sinh tự động hoặc giao diện quản lý module. Một mô tả tốt giúp người dùng hiểu cả nội dung lẫn kỳ vọng đối với giá trị đầu vào.

Ví dụ mô tả chưa rõ:

```hcl
variable "size" {
  type        = string
  description = "Size"
}
```

Mô tả tốt hơn:

```hcl
variable "instance_size" {
  type        = string
  description = "Instance size supported by the selected compute provider, such as a small or medium profile."
}
```

Khi viết description, nên trả lời những câu hỏi phù hợp:

- Biến đại diện cho thành phần hoặc quyết định nào?
- Giá trị dùng tên, ID, CIDR, số lượng hay đơn vị đo nào?
- Giá trị có giới hạn hoặc quy ước đặt tên nào?
- Biến áp dụng cho môi trường, region hoặc nhóm tài nguyên nào?
- Có giá trị nào được khuyến nghị cho môi trường phát triển hoặc production không?

Tránh đưa bí mật, token hoặc dữ liệu môi trường thật vào description. Đây là tài liệu có thể xuất hiện trong tài liệu module, log hoặc giao diện chia sẻ.

## 4. Dùng default để xác định biến bắt buộc hay tùy chọn

`default` xác định giá trị Terraform sử dụng khi người gọi không cung cấp giá trị cho biến.

### 4.1. Biến không có default là biến bắt buộc

```hcl
variable "project_id" {
  type        = string
  description = "Identifier of the target project"
}
```

Vì không có `default`, người gọi module cần truyền `project_id`. Nếu thiếu giá trị, Terraform sẽ yêu cầu nhập tương tác trong một số ngữ cảnh hoặc báo lỗi khi chạy không tương tác, chẳng hạn trong pipeline.

Biến bắt buộc phù hợp với thông tin mà module không thể tự quyết định an toàn, ví dụ ID tài khoản hoặc project đích, CIDR mạng đã được phê duyệt hoặc tên môi trường triển khai.

### 4.2. Biến có default là biến tùy chọn

```hcl
variable "instance_count" {
  type        = number
  description = "Desired number of application instances"
  default     = 2
}
```

Nếu người gọi không truyền `instance_count`, Terraform sử dụng giá trị `2`. Người gọi vẫn có thể truyền một giá trị khác để điều chỉnh số instance theo môi trường.

Giá trị mặc định nên hợp lý, dễ hiểu và an toàn cho trường hợp sử dụng phổ biến. Không nên đặt mặc định có thể tạo ra chi phí lớn, mở rộng quyền truy cập hoặc làm thay đổi hạ tầng ngoài dự kiến.

### 4.3. Kiểu dữ liệu của default phải phù hợp với type

Giá trị mặc định phải đáp ứng type constraint. Ví dụ sau không hợp lệ vì `default` là chuỗi trong khi biến yêu cầu số:

```hcl
variable "instance_count" {
  type        = number
  description = "Number of instances"
  default     = "two"
}
```

Sửa bằng giá trị số:

```hcl
variable "instance_count" {
  type        = number
  description = "Number of instances"
  default     = 2
}
```

Terraform có thể tự chuyển đổi một số giá trị tương thích, nhưng không nên dựa vào chuyển đổi ngầm để thiết kế giao diện module. Hãy truyền đúng kiểu dữ liệu và dùng giá trị có ý nghĩa rõ ràng.

Giá trị `default` cần là biểu thức hằng có thể xác định khi khai báo biến. Không dùng giá trị của resource, data source hoặc input variable khác làm default. Nếu giá trị cần được tính từ dữ liệu khác, hãy xử lý bằng local value hoặc biểu thức tại nơi sử dụng.

### 4.4. Dùng null khi muốn biểu diễn giá trị chưa có

Terraform cho phép `null` làm giá trị biểu diễn sự vắng mặt của một giá trị. Ví dụ:

```hcl
variable "description" {
  type        = string
  description = "Optional description for the resource"
  default     = null
}
```

Khi biến có giá trị `null`, thuộc tính được gán từ biến có thể được Terraform xem như chưa được cấu hình, tùy thuộc vào nơi sử dụng. Chỉ dùng cách này khi resource hoặc module nhận giá trị đó có hành vi phù hợp với `null`. Nếu không cần phân biệt giữa chuỗi rỗng và giá trị chưa cung cấp, một default rõ ràng như `""` có thể dễ hiểu hơn.

## 5. Kết hợp type, description và default trong variables.tf

Một dự án có thể gom các khai báo input variable vào tệp `variables.tf`. Terraform đọc tất cả tệp `.tf` trong cùng một module như một cấu hình thống nhất; tên tệp chỉ là quy ước tổ chức, không quyết định thứ tự thực thi.

Ví dụ một module triển khai ứng dụng:

```hcl
variable "project_name" {
  type        = string
  description = "Short name used to identify the project resources"
}

variable "environment" {
  type        = string
  description = "Deployment environment, such as development, staging, or production"
  default     = "development"
}

variable "region" {
  type        = string
  description = "Cloud region where the application resources will be created"
  default     = "ap-southeast-1"
}

variable "instance_count" {
  type        = number
  description = "Number of application instances to create"
  default     = 2
}

variable "enable_monitoring" {
  type        = bool
  description = "Whether monitoring resources should be enabled"
  default     = true
}

variable "tags" {
  type        = map(string)
  description = "Common tags applied to supported resources"
  default = {
    managed_by = "terraform"
    component  = "application"
  }
}
```

Trong ví dụ này:

- `project_name` là bắt buộc vì mỗi lần triển khai phải xác định dự án cụ thể.
- `environment` và `region` có default để người học có thể chạy thử trong môi trường mẫu.
- `instance_count` có kiểu `number`, giúp thể hiện rõ đây là số lượng.
- `enable_monitoring` dùng `bool` để điều khiển một lựa chọn bật/tắt.
- `tags` dùng `map(string)` để truyền các cặp khóa và giá trị dạng chuỗi.

Khi sử dụng, các biến được tham chiếu qua `var.<tên_biến>`. Ví dụ:

```hcl
locals {
  resource_name = format("%s-%s", var.project_name, var.environment)
  common_tags   = var.tags
}
```

`locals` ở đây chỉ minh họa cách kết hợp các input variable trong biểu thức cấu hình. Các giá trị `project_name`, `environment` và `tags` được cung cấp ở thời điểm chạy module.

## 6. Truyền giá trị cho input variable

Khai báo variable xác định module có thể nhận gì; người gọi module hoặc người chạy Terraform cung cấp giá trị cụ thể. Một số cách truyền phổ biến:

**Dùng tệp biến `.tfvars`:**

```hcl
project_name      = "sample-app"
environment       = "staging"
region            = "ap-southeast-1"
instance_count    = 3
enable_monitoring = true
tags = {
  managed_by = "terraform"
  owner      = "platform-team"
}
```

Lưu các giá trị theo môi trường trong tệp như `staging.tfvars`, sau đó gọi:

```shell
terraform plan -var-file="staging.tfvars"
```

**Truyền trực tiếp trên dòng lệnh:**

```shell
terraform plan -var="project_name=sample-app" -var="instance_count=3"
```

**Dùng biến môi trường:**

```shell
TF_VAR_project_name="sample-app" terraform plan
```

Cần bảo vệ tệp `.tfvars` nếu nó chứa giá trị nhạy cảm. Không commit giá trị thật vào Git; hãy dùng tệp mẫu với dữ liệu giả hoặc secret manager phù hợp với môi trường.

Khi một module con được gọi từ module cha, giá trị được truyền qua các đối số trong block `module`:

```hcl
module "application" {
  source = "./modules/application"

  project_name = var.project_name
  environment  = var.environment
  region       = var.region
}
```

Các đối số bên trong block module phải khớp với tên input variable mà module con khai báo. Nếu tên sai hoặc kiểu dữ liệu không tương thích, Terraform sẽ báo lỗi trong quá trình kiểm tra hoặc lập kế hoạch.

## 7. Lỗi thường gặp khi khai báo variable

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Terraform yêu cầu nhập biến khi chạy | Biến không có `default` và chưa được truyền giá trị | Truyền qua `-var`, `-var-file`, biến môi trường hoặc module cha |
| Giá trị không đúng kiểu | Giá trị đầu vào không đáp ứng type constraint | Kiểm tra kiểu khai báo và kiểu giá trị được truyền |
| Default không hợp lệ | Giá trị mặc định không tương thích với type | Sửa default để phù hợp với type constraint |
| Không tìm thấy biến khi tham chiếu | Sai tên hoặc dùng thiếu tiền tố `var.` | Đối chiếu tên khai báo và tham chiếu |
| Module con thiếu đầu vào | Module cha chưa truyền một biến bắt buộc | Bổ sung đối số trong block `module` hoặc khai báo default nếu có giá trị mặc định hợp lý |
| Object thiếu thuộc tính | Giá trị truyền vào không đáp ứng cấu trúc object type | Bổ sung thuộc tính bắt buộc và kiểm tra kiểu từng thuộc tính |
| Default làm thay đổi hạ tầng ngoài dự kiến | Chọn giá trị mặc định không an toàn hoặc không phù hợp môi trường | Dùng default bảo thủ hoặc biến bắt buộc để người triển khai quyết định rõ ràng |

Có thể kiểm tra định dạng và tính hợp lệ của khai báo bằng các lệnh:

```shell
terraform fmt -recursive
terraform init
terraform validate
```

`terraform validate` giúp phát hiện lỗi cấu trúc và kiểu trong cấu hình sau khi thư mục làm việc đã được khởi tạo. Lệnh này không thay thế `terraform plan`, vì plan còn cần đánh giá giá trị đầu vào, state và thông tin từ provider.

## 8. Nguyên tắc thiết kế input variable dễ dùng và dễ bảo trì

- Khai báo `type` rõ ràng cho hầu hết biến để tạo hợp đồng dữ liệu ổn định.
- Viết `description` có ngữ cảnh, đơn vị và kỳ vọng về giá trị; tránh mô tả chung chung.
- Chỉ đặt `default` khi module có một lựa chọn mặc định hợp lý. Để biến bắt buộc nếu người gọi cần quyết định rõ.
- Không dùng default chứa credential, token hoặc thông tin môi trường thật.
- Dùng collection và object type để nhóm dữ liệu có quan hệ, thay vì tạo quá nhiều biến rời rạc.
- Chọn tên biến thể hiện ý nghĩa và thống nhất cách đặt tên trong toàn module.
- Truyền giá trị nhạy cảm qua secret manager hoặc cơ chế xác thực phù hợp; bảo vệ state và tệp kế hoạch.
- Kiểm tra cấu hình bằng `terraform fmt` và `terraform validate`, sau đó xem `terraform plan` trước khi áp dụng thay đổi.

## Checklist

- [ ] Mỗi input variable có tên mô tả đúng mục đích.
- [ ] `type` phản ánh đúng kiểu dữ liệu mà module mong đợi.
- [ ] `description` giải thích rõ ý nghĩa và yêu cầu đầu vào.
- [ ] `default` chỉ được đặt khi có lựa chọn mặc định an toàn và hợp lý.
- [ ] Biến không có default đã được truyền giá trị từ người gọi.
- [ ] Giá trị mặc định và giá trị được truyền đáp ứng type constraint.
- [ ] Biến được tham chiếu bằng `var.<tên_biến>`.
- [ ] Module cha truyền đúng tên và kiểu đầu vào cho module con.
- [ ] Không đưa bí mật vào default, ví dụ hoặc tệp biến được commit.
- [ ] Cấu hình vượt qua `terraform fmt` và `terraform validate`.

## Tài liệu tham khảo

- [Terraform Language: Input Variables](https://developer.hashicorp.com/terraform/language/values/variables)
- [Terraform Language: Type Constraints](https://developer.hashicorp.com/terraform/language/expressions/type-constraints)
- [Terraform CLI: validate](https://developer.hashicorp.com/terraform/cli/commands/validate)
- [Terraform CLI: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
