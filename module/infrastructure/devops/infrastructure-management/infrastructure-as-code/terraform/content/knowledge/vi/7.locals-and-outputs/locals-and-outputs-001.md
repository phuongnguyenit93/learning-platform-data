# Sử dụng locals để đặt tên cho biểu thức và giảm lặp

Khi cấu hình Terraform lớn dần, một biểu thức có thể xuất hiện ở nhiều resource hoặc module call. Ví dụ, nhiều tài nguyên cùng cần tiền tố tên theo dự án và môi trường, cùng bộ tags, hoặc cùng một quy tắc chuẩn hóa chuỗi. Nếu lặp lại biểu thức ở từng nơi, thay đổi một quy tắc nhỏ sẽ buộc người viết sửa nhiều vị trí và dễ tạo ra các giá trị không nhất quán.

`locals` cho phép đặt tên cho các biểu thức được tính từ input variable, data source, resource attribute hoặc các giá trị khác. Sau khi khai báo, cấu hình tham chiếu đến giá trị đó bằng `local.<tên>`. Local value giúp biểu thức có ý nghĩa, gom quy tắc dùng chung và làm cho resource dễ đọc hơn.

Bài học này tập trung vào cách khai báo và sử dụng local values trong một module Terraform, cách kết hợp chúng với biến đầu vào và resource, cũng như cách tránh tạo ra các lớp gián tiếp không cần thiết.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của `locals` và cách tham chiếu bằng `local.<name>`.
- Đặt tên cho biểu thức dài hoặc có ý nghĩa nghiệp vụ để cấu hình dễ đọc.
- Chuẩn hóa tên, tạo tiền tố, tags và cấu trúc dữ liệu dùng chung.
- Tái sử dụng local values trong resource, module call và output.
- Hiểu quan hệ phụ thuộc giữa các local values và cách Terraform phát hiện chu trình.
- Phân biệt local value với input variable và output.
- Xác định khi nào nên tạo local và khi nào biểu thức nên được giữ trực tiếp tại nơi sử dụng.

## 2. Local value là gì?

`locals` là một block HCL chứa một hoặc nhiều local values. Mỗi thuộc tính trong block là một biểu thức được gán cho một tên. Trong phần còn lại của cùng module, tham chiếu local value bằng namespace `local` ở dạng số ít:

```hcl
locals {
  service_name = "orders-api"
  environment  = "staging"
  name_prefix  = "${local.service_name}-${local.environment}"
}

resource "aws_s3_bucket" "logs" {
  bucket = "${local.name_prefix}-logs"
}
```

Trong ví dụ, `service_name` và `environment` là hai local values. `name_prefix` được tính từ hai giá trị đó. Resource tham chiếu `local.name_prefix` để tạo tên bucket.

Điểm cần nhớ là tên block là `locals`, còn namespace tham chiếu là `local`. Viết `locals.name_prefix` trong biểu thức sẽ không đúng.

### 2.1. Local value là giá trị tính từ biểu thức

Local value có thể chứa:

- Một hằng chuỗi, số hoặc boolean.
- Một biểu thức dùng input variable hoặc local value khác.
- Kết quả hàm như `lower`, `replace`, `format`, `merge`, `toset` hoặc `jsonencode`.
- Danh sách, map, object hoặc kết quả của `for` expression.
- Thuộc tính của data source hoặc resource.

```hcl
locals {
  project_slug = lower(replace(trimspace(var.project_name), " ", "-"))
  name_prefix  = format("%s-%s", local.project_slug, var.environment)
  is_production = var.environment == "prod"
  subnet_ids    = [for subnet in data.aws_subnets.private.ids : subnet]
}
```

Local values không phải tài nguyên hạ tầng. Terraform không tạo một resource riêng trong cloud chỉ vì bạn khai báo local. Chúng là tên trong cấu hình giúp tổ chức các biểu thức và dữ liệu được tính trong quá trình đánh giá module.

### 2.2. Phạm vi của local value

Local value chỉ có phạm vi trong module nơi nó được khai báo. Root module có namespace `local` của root module; child module có namespace riêng của child module. Child module không tự động nhìn thấy local values của module gọi nó.

Khi cần dùng một giá trị ở child module, hãy truyền nó qua input variable của module đó:

```hcl
locals {
  resource_prefix = "${var.project}-${var.environment}"
}

module "network" {
  source          = "./modules/network"
  resource_prefix = local.resource_prefix
}
```

Child module cần khai báo `variable "resource_prefix"` và sử dụng `var.resource_prefix`. Nếu cần đưa một giá trị từ child module trở lại root module, child module công bố output và root module tham chiếu `module.network.<output_name>`.

## 3. Khai báo và tham chiếu local values

### 3.1. Một block có nhiều local values

Một block `locals` có thể khai báo nhiều thuộc tính. Tên mỗi thuộc tính là tên local value:

```hcl
locals {
  project_name = "checkout"
  environment  = "dev"
  region       = "ap-southeast-1"
  name_prefix  = "${local.project_name}-${local.environment}"
  description  = "${local.project_name} service in ${local.environment}"
}
```

Có thể dùng nhiều block `locals` trong cùng một module. Terraform xem chúng thuộc cùng một namespace `local`; vì vậy tên local value phải duy nhất trong module, kể cả khi chúng nằm ở các file hoặc block khác nhau.

Ví dụ, có thể đặt local values liên quan đến tên trong `locals-naming.tf` và local values liên quan đến tags trong `locals-tags.tf`. Việc chia file là quy ước tổ chức cho người đọc; Terraform ghép các file `.tf` trong cùng thư mục thành một cấu hình.

### 3.2. Tham chiếu một local value

Khi sử dụng local value, luôn dùng `local.<name>`:

```hcl
locals {
  app_name    = "inventory-api"
  environment = var.environment
  full_name   = "${local.app_name}-${local.environment}"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name        = local.full_name
    Environment = local.environment
  }
}
```

Local value có thể được dùng trong nhiều biểu thức của cấu hình, chẳng hạn thuộc tính resource, đối số module, output, điều kiện, `for_each`, `count` và dynamic block. Tuy nhiên, giá trị dùng cho `count` hoặc khóa của `for_each` phải xác định được tại thời điểm plan; local tham chiếu đến thuộc tính chỉ biết sau apply có thể chưa đáp ứng điều kiện này.

### 3.3. Không phụ thuộc thứ tự khai báo

Terraform xây dựng quan hệ phụ thuộc từ các tham chiếu trong biểu thức. Vì vậy, một local value có thể tham chiếu đến local value khác dù tên được khai báo ở vị trí sau trong file:

```hcl
locals {
  resource_name = "${local.project_slug}-${var.environment}"
  project_slug  = lower(replace(var.project_name, " ", "-"))
}
```

Không cần sắp xếp thuộc tính theo thứ tự thực thi. Dù vậy, nên đặt các giá trị nền tảng trước các giá trị được tính từ chúng để con người dễ đọc và theo dõi.

## 4. Đặt tên cho biểu thức để giảm lặp

### 4.1. Tạo tiền tố tên dùng chung

Một quy tắc đặt tên thường gồm dự án, môi trường, thành phần hoặc vùng triển khai. Nếu lặp lại chuỗi ghép ở nhiều resource, hãy đặt tên cho quy tắc đó:

```hcl
variable "project_name" {
  type = string
}

variable "environment" {
  type = string
}

locals {
  normalized_project = lower(replace(trimspace(var.project_name), " ", "-"))
  name_prefix        = "${local.normalized_project}-${var.environment}"

  network_name = "${local.name_prefix}-network"
  app_name     = "${local.name_prefix}-app"
  logs_name    = "${local.name_prefix}-logs"
}
```

Khi quy tắc chuẩn hóa tên thay đổi, chỉ cần cập nhật `normalized_project` hoặc `name_prefix`. Các giá trị phụ thuộc được tính lại từ biểu thức mới.

Quy tắc trong ví dụ chỉ minh họa. Mỗi nền tảng có giới hạn riêng về độ dài, ký tự hợp lệ và tính duy nhất của tên. Hãy kiểm tra quy tắc đặt tên của resource đích và validate input trước khi triển khai.

### 4.2. Gom tags dùng chung

Tags thường lặp lại trên nhiều tài nguyên. Có thể khai báo một map dùng chung rồi dùng `merge()` để bổ sung tags riêng cho từng resource:

```hcl
variable "project_name" {
  type = string
}

variable "environment" {
  type = string
}

variable "owner" {
  type = string
}

variable "extra_tags" {
  type    = map(string)
  default = {}
}

locals {
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    Owner       = var.owner
    ManagedBy   = "Terraform"
  }

  application_tags = merge(local.common_tags, var.extra_tags, {
    Component = "application"
  })
}

resource "aws_s3_bucket" "artifacts" {
  bucket = var.artifacts_bucket_name
  tags   = local.common_tags
}

resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name
  tags   = local.application_tags
}
```

`merge()` kết hợp các map theo thứ tự đối số. Nếu nhiều map có cùng key, giá trị ở map xuất hiện sau sẽ ghi đè giá trị trước. Trong ví dụ, `extra_tags` có thể ghi đè key của `common_tags`, còn `Component` trong map cuối cùng được ưu tiên.

Đây là cách rõ ràng để xác định thứ tự ưu tiên của tags. Nếu tổ chức yêu cầu một số tags bắt buộc không thể bị ghi đè, hãy đặt map bắt buộc ở cuối `merge()` hoặc dùng validation/policy phù hợp.

### 4.3. Chuẩn hóa dữ liệu đầu vào

Local values có thể biểu diễn dạng chuẩn của một input để nhiều resource cùng dùng:

```hcl
variable "allowed_cidrs" {
  type    = list(string)
  default = []
}

locals {
  normalized_allowed_cidrs = toset([
    for cidr in var.allowed_cidrs : trimspace(cidr)
    if trimspace(cidr) != ""
  ])
}
```

Trong ví dụ, mỗi phần tử được loại bỏ khoảng trắng ở hai đầu, phần tử rỗng bị loại và kết quả chuyển thành set để loại bỏ giá trị trùng. Cần chọn kiểu kết quả theo yêu cầu của resource; set không giữ thứ tự phần tử như list.

Không dùng local để che giấu input sai. Nếu dữ liệu phải tuân thủ một định dạng, hãy dùng `validation` trong khai báo variable để báo lỗi gần nguồn nhập. Local phù hợp để tính dạng chuẩn hoặc kết hợp giá trị đã hợp lệ.

## 5. Dùng local values với biểu thức phức hợp

### 5.1. Tạo map và object

Local value có thể đặt tên cho một cấu trúc dữ liệu để tái sử dụng nhiều lần:

```hcl
locals {
  application_config = {
    name        = var.application_name
    environment = var.environment
    replicas    = var.replica_count
    logging = {
      level  = var.log_level
      format = "json"
    }
  }
}

resource "some_service" "application" {
  name        = local.application_config.name
  environment = local.application_config.environment
  replicas    = local.application_config.replicas
}
```

Object giúp gom các giá trị liên quan về cùng một khái niệm. Nên dùng tên phản ánh mục đích, ví dụ `application_config`, `network_settings` hoặc `common_tags`, thay vì các tên chung chung như `data1` hay `values`.

### 5.2. Dùng `for` expression

`for` expression giúp chuyển đổi danh sách hoặc map. Đặt kết quả trong local value sẽ làm resource phía sau ngắn và dễ hiểu hơn:

```hcl
variable "subnets" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
}

locals {
  subnet_definitions = [
    for name, subnet in var.subnets : {
      name              = name
      cidr_block        = subnet.cidr_block
      availability_zone = subnet.availability_zone
      is_private        = startswith(name, "private-")
    }
  ]
}
```

Local `subnet_definitions` chứa một danh sách object đã được làm giàu với trường `is_private`. Có thể tái sử dụng danh sách này cho nhiều biểu thức hoặc dùng nó làm dữ liệu đầu vào cho module khác.

Khi cần `for_each`, thường nên tạo map có key ổn định thay vì list nếu mỗi phần tử có một định danh tự nhiên:

```hcl
locals {
  private_subnets = {
    for name, subnet in var.subnets : name => subnet
    if startswith(name, "private-")
  }
}

resource "some_subnet" "private" {
  for_each = local.private_subnets

  name       = each.key
  cidr_block = each.value.cidr_block
}
```

Các key của `for_each` phải biết được tại thời điểm plan. Nếu map được tạo từ một resource có ID chỉ có sau apply, hãy chọn một key ổn định từ input hoặc cấu trúc cấu hình đã biết.

### 5.3. Kết hợp điều kiện

Local values có thể đặt tên cho một biểu thức điều kiện phức tạp để không phải lặp lại điều kiện ở nhiều resource:

```hcl
locals {
  is_production = var.environment == "prod"
  deletion_protection = local.is_production ? true : false
  backup_retention_days = local.is_production ? 30 : 7
}
```

Resource có thể tham chiếu `local.deletion_protection` hoặc `local.backup_retention_days`. Tên local nên thể hiện ý nghĩa nghiệp vụ, giúp người review hiểu quyết định cấu hình mà không cần đọc lại một biểu thức dài.

## 6. Quan hệ phụ thuộc giữa local values

### 6.1. Terraform tự suy ra dependency

Khi một local value tham chiếu local value khác, Terraform tạo quan hệ phụ thuộc từ biểu thức. Ví dụ:

```hcl
locals {
  project_slug = lower(replace(var.project_name, " ", "-"))
  name_prefix  = "${local.project_slug}-${var.environment}"
  log_group    = "/apps/${local.name_prefix}/logs"
}
```

`name_prefix` phụ thuộc vào `project_slug` và `var.environment`; `log_group` phụ thuộc vào `name_prefix`. Terraform tính các biểu thức theo đồ thị phụ thuộc, không dựa vào thứ tự dòng trong file.

### 6.2. Chu trình tham chiếu

Không tạo các local values phụ thuộc vòng tròn:

```hcl
# Ví dụ sai: hai local values phụ thuộc lẫn nhau
locals {
  service_name = "${local.resource_name}-api"
  resource_name = "${local.service_name}-prod"
}
```

Terraform không thể tính được giá trị nếu `service_name` cần `resource_name` trong khi `resource_name` lại cần `service_name`. Hãy tìm một giá trị đầu vào độc lập hoặc tách biểu thức thành các bước theo một chiều.

```hcl
locals {
  base_name     = lower(var.project_name)
  resource_name = "${local.base_name}-${var.environment}"
  service_name  = "${local.resource_name}-api"
}
```

### 6.3. Local values có thể phụ thuộc resource

Local value có thể dùng thuộc tính của resource hoặc data source:

```hcl
locals {
  instance_private_ips = [
    for instance in aws_instance.app : instance.private_ip
  ]
}

output "private_ips" {
  description = "Địa chỉ IP riêng của các máy ứng dụng"
  value       = local.instance_private_ips
}
```

Nếu thuộc tính chỉ được biết khi tạo resource, local value phụ thuộc vào nó cũng có thể mang giá trị chưa biết trong giai đoạn plan. Đây là hành vi bình thường của dependency graph. Tuy nhiên, không thể dùng giá trị chưa biết làm key `for_each` hoặc quyết định số lượng `count` khi Terraform cần xác định cấu trúc resource trước khi apply.

## 7. Phân biệt locals, input variables và outputs

Ba thành phần này phục vụ các vai trò khác nhau trong giao diện của module:

| Thành phần | Vai trò | Ai cung cấp hoặc sử dụng? |
|---|---|---|
| Input variable (`var.*`) | Nhận dữ liệu từ bên gọi hoặc từ nguồn input của root module | Người chạy Terraform hoặc module cha cung cấp |
| Local value (`local.*`) | Đặt tên cho biểu thức và giá trị tính toán nội bộ | Module tự tính từ input, data, resource hoặc local khác |
| Output (`module.<name>.*` ở bên gọi) | Công bố kết quả của module cho bên gọi | Người dùng module đọc giá trị được module xuất ra |

Ví dụ:

```hcl
variable "project_name" {
  type        = string
  description = "Tên dự án do bên gọi cung cấp"
}

variable "environment" {
  type        = string
  description = "Môi trường triển khai"
}

locals {
  resource_prefix = "${lower(var.project_name)}-${var.environment}"
}

output "resource_prefix" {
  description = "Tiền tố tên tài nguyên đã chuẩn hóa"
  value       = local.resource_prefix
}
```

Input variable là phần module nhận vào. Local value là cách module tổ chức phép tính bên trong. Output là phần module công bố ra ngoài. Một local value không thể được bên gọi tham chiếu trực tiếp; nếu cần công bố nó, hãy tạo output.

Local values không có `type`, `default`, `description` hoặc `validation` như input variable. Không thể ghi đè local bằng `-var`, `-var-file` hay `TF_VAR_`. Nếu người dùng cần tự cấu hình một giá trị, khai báo input variable rồi có thể dùng local để chuẩn hóa hoặc tính giá trị dẫn xuất từ input đó.

## 8. Cách tổ chức locals trong dự án

### 8.1. Chia theo mục đích

Với module nhỏ, một block `locals` trong `main.tf` có thể đủ. Khi số lượng biểu thức tăng, có thể tách theo nhóm:

```text
terraform-module/
  main.tf
  variables.tf
  outputs.tf
  locals-naming.tf
  locals-tags.tf
  locals-network.tf
```

Ví dụ:

- `locals-naming.tf`: chuẩn hóa tên, tiền tố và hậu tố.
- `locals-tags.tf`: tags chung và tags theo thành phần.
- `locals-network.tf`: CIDR đã chuẩn hóa, subnet definitions hoặc map định tuyến.

Tên file là quy ước cho người đọc; tất cả các file `.tf` trong cùng thư mục vẫn thuộc cùng một module. Không tách file chỉ để tạo thật nhiều file nhỏ mà không làm cấu hình dễ tìm hơn.

### 8.2. Đặt tên local value có ý nghĩa

Chọn tên thể hiện nội dung và mục đích của giá trị:

| Tên nên dùng | Ý nghĩa |
|---|---|
| `name_prefix` | Tiền tố tên tài nguyên |
| `normalized_project_name` | Tên dự án đã chuẩn hóa |
| `common_tags` | Tags dùng chung |
| `private_subnet_map` | Map subnet riêng theo key |
| `is_production` | Điều kiện xác định môi trường production |
| `backup_retention_days` | Số ngày lưu backup được tính |

Tránh tên mơ hồ như `tmp`, `value`, `data` hoặc `x` nếu giá trị tồn tại lâu dài và được dùng ở nhiều nơi. Tên tốt giúp reviewer hiểu biểu thức mà không phải lần theo từng toán tử.

### 8.3. Khi nào không cần local?

Không phải biểu thức nào cũng cần đưa vào `locals`. Nếu một giá trị đơn giản chỉ dùng một lần, viết trực tiếp ở thuộc tính resource có thể dễ đọc hơn:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  tags = {
    Name = "${var.project_name}-${var.environment}-app"
  }
}
```

Nếu biểu thức chỉ có một phép ghép ngắn và không mang ý nghĩa được tái sử dụng, local trung gian có thể làm người đọc phải chuyển qua lại giữa nhiều vị trí. Tạo local khi nó đặt tên cho một khái niệm, loại bỏ lặp lại thực sự hoặc giúp biểu thức phức tạp dễ kiểm tra.

## 9. Những giới hạn và lưu ý

- Local value thuộc phạm vi một module; muốn truyền sang module khác phải dùng input variable hoặc output.
- Local value không phải input; người chạy không thể ghi đè trực tiếp bằng CLI hoặc file tfvars.
- Local value không tạo resource và không có lifecycle riêng trong state.
- Local value có thể phụ thuộc resource, vì vậy kết quả có thể chưa biết cho đến khi apply.
- Không tạo tham chiếu vòng tròn giữa các local values.
- Không dùng giá trị chưa biết tại plan làm key `for_each` hoặc số lượng `count`.
- Các giá trị nhạy cảm truyền qua local vẫn cần được bảo vệ; việc đặt tên bằng local không mã hóa hay xóa chúng khỏi state.
- Backend configuration và một số thiết lập khởi tạo Terraform cần giá trị tĩnh; không thiết kế locals để thay thế các giá trị mà Terraform yêu cầu phải biết trước khi khởi tạo backend.

### 9.1. Xử lý giá trị nhạy cảm

Local value có thể phụ thuộc vào input variable được đánh dấu `sensitive`. Tính nhạy cảm được lan truyền qua các biểu thức, do đó không nên tạo output hoặc log để lộ giá trị đó:

```hcl
variable "database_password" {
  type      = string
  sensitive = true
}

locals {
  database_connection_secret = var.database_password
}

# Chỉ truyền local này tới thuộc tính cần secret.
```

Đặt tên biến là `secret` hoặc `sensitive_value` không thay thế cơ chế bảo vệ. State và plan có thể lưu giá trị; cần mã hóa backend, giới hạn quyền đọc và bảo vệ artifact theo quy trình của nhóm.

## 10. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách cải thiện |
|---|---|---|
| Viết `locals.name` | Namespace tham chiếu dùng số ít `local` | Dùng `local.name` |
| Khai báo trùng tên ở hai block locals | Tất cả block `locals` trong module dùng chung namespace | Đặt tên duy nhất trong module |
| Cố truyền local bằng `-var` | Local value không phải input variable | Khai báo input variable nếu bên gọi cần cấu hình |
| Child module tham chiếu local của root | Local values không vượt qua ranh giới module | Truyền giá trị qua input variable của child module |
| Lặp cùng biểu thức ở nhiều resource | Chưa đặt tên cho quy tắc dùng chung | Tạo local có tên thể hiện ý nghĩa |
| Tạo local cho mọi biểu thức nhỏ | Tăng số lớp gián tiếp và khó theo dõi | Chỉ tạo local khi cải thiện ý nghĩa hoặc giảm lặp |
| Local values tham chiếu vòng tròn | Dependency graph có chu trình | Tách biểu thức thành các bước phụ thuộc một chiều |
| Dùng local chưa biết làm key `for_each` | Key phải xác định ở thời điểm plan | Chọn key ổn định từ input đã biết |
| Dùng local để thay validation | Biểu thức có thể biến đổi hoặc che input sai | Validate input tại khối variable |

## 11. Quy trình thực hành

Có thể luyện tập với một module ứng dụng đơn giản theo các bước:

1. Khai báo input `project_name`, `environment`, `owner` và `extra_tags`.
2. Tạo local `normalized_project_name` bằng `trimspace`, `lower` và `replace`.
3. Tạo `name_prefix` từ tên dự án đã chuẩn hóa và môi trường.
4. Tạo `common_tags` và dùng `merge()` để thêm tags riêng cho một resource.
5. Dùng cùng `name_prefix` trong hai resource và một module call.
6. Tạo một local map bằng `for` expression để lọc các subnet riêng.
7. Tạo output công bố một giá trị local mà bên gọi cần sử dụng.
8. Thử tạo một tham chiếu vòng tròn, đọc lỗi Terraform và sửa thành dependency một chiều.
9. Thay đổi input trong file tfvars rồi chạy plan để quan sát các giá trị dẫn xuất.

Trong quá trình thực hành, dùng sandbox và đọc plan trước khi apply. Có thể kiểm tra các biểu thức thuần bằng `terraform console`; không cần tạo tài nguyên thật chỉ để kiểm tra cách `local` tham chiếu một biểu thức.

## 12. Checklist review local values

- [ ] Mỗi local value có tên thể hiện mục đích hoặc khái niệm mà nó đại diện.
- [ ] Tham chiếu dùng đúng namespace `local.<name>`.
- [ ] Không có tên local bị khai báo trùng trong cùng module.
- [ ] Biểu thức dài hoặc được dùng nhiều lần đã được đặt tên hợp lý.
- [ ] Các biểu thức đơn giản chỉ dùng một lần không bị tách thành quá nhiều local trung gian.
- [ ] Giá trị có thể cấu hình từ bên ngoài được khai báo thành input variable.
- [ ] Giá trị cần chia sẻ qua ranh giới module được truyền qua input hoặc output.
- [ ] Không có chu trình phụ thuộc giữa local values.
- [ ] Giá trị dùng cho `for_each` hoặc `count` đã biết ở thời điểm plan.
- [ ] Input được validation tại nguồn; local chỉ thực hiện phép tính hoặc chuẩn hóa phù hợp.
- [ ] Giá trị nhạy cảm vẫn được bảo vệ trong state, plan và log.
- [ ] Output chỉ công bố các giá trị mà bên gọi thực sự cần.

## 13. Câu hỏi tự đánh giá

1. `locals` khai báo giá trị như thế nào và vì sao tham chiếu dùng `local` ở dạng số ít?
2. Local value khác input variable ở điểm nào? Vì sao không thể gán local bằng `-var`?
3. Vì sao child module không thể tham chiếu trực tiếp `local.name_prefix` của root module?
4. Khi nào nên tạo local để đặt tên cho biểu thức và giảm lặp?
5. `merge()` xử lý các key trùng nhau theo thứ tự đối số ra sao?
6. Terraform xác định dependency giữa các local values bằng cách nào?
7. Vì sao local phụ thuộc resource có thể chưa biết giá trị ở thời điểm plan?
8. Tại sao key của `for_each` phải biết trước khi apply?
9. Local value có thay thế được output khi muốn công bố giá trị cho bên gọi không?

Người học sẵn sàng cho bài tiếp theo khi có thể thiết kế một nhóm local values có tên rõ ràng, loại bỏ biểu thức lặp mà vẫn giữ cấu hình dễ theo dõi, và giải thích được cách các giá trị đó liên kết với input, resource, module và output.
