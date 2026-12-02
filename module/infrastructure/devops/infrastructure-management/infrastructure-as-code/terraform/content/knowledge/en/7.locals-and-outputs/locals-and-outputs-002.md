# Phân biệt local value với input variable và output value

Trong Terraform, input variable, local value và output value đều mang dữ liệu trong cấu hình, nhưng chúng giải quyết ba nhu cầu khác nhau. Input variable nhận giá trị từ người dùng hoặc module cha; local value đặt tên cho biểu thức được tính bên trong một module; output value công bố kết quả mà module muốn cung cấp cho người gọi hoặc người vận hành.

Phân biệt đúng ba khái niệm này giúp thiết kế module có giao diện rõ ràng, tránh lặp biểu thức và kiểm soát luồng dữ liệu khi triển khai hạ tầng. Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, chúng kết nối với provider, resource, module, đồ thị phụ thuộc và quy trình plan/apply. Bài thuộc chương **Giá trị cục bộ và đầu ra**.

## 1. Ba vai trò trong một module Terraform

| Khái niệm | Khai báo bằng | Mục đích | Ai cung cấp hoặc sử dụng? |
|---|---|---|---|
| Input variable | variable block | Nhận cấu hình từ bên ngoài module | Người chạy root module hoặc module cha truyền vào |
| Local value | locals block | Đặt tên và tái sử dụng biểu thức nội bộ | Các biểu thức khác trong cùng module tham chiếu |
| Output value | output block | Công bố một giá trị từ module | Module cha hoặc người vận hành root module sử dụng |

Có thể hình dung luồng dữ liệu như sau:

```mermaid
flowchart LR
    A["Người chạy Terraform hoặc module cha"] --> B["Input variables: var.*"]
    B --> C["Local values: local.*"]
    B --> D["Resource và data source"]
    D --> C
    C --> E["Resource arguments"]
    C --> F["Output values"]
    D --> F
    F --> G["Module cha hoặc terraform output"]
```

Sơ đồ thể hiện luồng thường gặp. Một local value có thể tham chiếu input variable, resource, data source hoặc output của module con; output value có thể công bố local value hoặc thuộc tính của tài nguyên. Terraform xác định các phụ thuộc thông qua những tham chiếu này khi xây dựng đồ thị thực thi.

## 2. Input variable: dữ liệu đi vào module

Input variable là giao diện để người dùng cấu hình module từ bên ngoài. Nó cho phép thay đổi hành vi hoặc tham số triển khai mà không cần sửa mã nguồn của module.

Khai báo bằng block variable:

```hcl
variable "project_name" {
  type        = string
  description = "Short name used to identify the project"
}

variable "environment" {
  type        = string
  description = "Deployment environment"
  default     = "development"
}

variable "instance_count" {
  type        = number
  description = "Number of application instances"
  default     = 2
}
```

Trong ví dụ:

- project_name không có default, vì vậy người gọi phải cung cấp giá trị.
- environment có giá trị mặc định là development.
- instance_count nhận một số và mặc định là 2.

Bên trong module, tham chiếu input variable bằng tiền tố var.:

```hcl
locals {
  deployment_label = format("%s-%s", var.project_name, var.environment)
}
```

Input variable phù hợp với các thông tin mà người dùng cần quyết định, chẳng hạn tên dự án, region, số lượng máy, CIDR mạng, kích thước instance hoặc lựa chọn bật/tắt một tính năng.

Giá trị cho input variable có thể đến từ nhiều nguồn như tệp tfvars, tham số -var, biến môi trường TF_VAR_..., giá trị mặc định hoặc đối số do module cha truyền vào. Cách cung cấp giá trị cần được hiểu rõ khi chạy trong CI/CD để tránh pipeline phụ thuộc vào nhập tương tác.

### 2.1. Ràng buộc và kiểm tra đầu vào

Input variable có thể khai báo type, description, default và các thuộc tính khác như sensitive hoặc validation. Type constraint giúp Terraform kiểm tra cấu trúc dữ liệu; validation giúp đặt quy tắc nghiệp vụ cho giá trị.

```hcl
variable "environment" {
  type        = string
  description = "Deployment environment: development, staging, or production"
  default     = "development"

  validation {
    condition = contains(
      ["development", "staging", "production"],
      var.environment
    )
    error_message = "environment must be development, staging, or production."
  }
}
```

Ví dụ này giới hạn tên môi trường vào một tập giá trị cho phép. Khi người dùng truyền giá trị khác, Terraform báo lỗi validation và không tiếp tục lập kế hoạch như thể đầu vào hợp lệ.

Input variable là phần hợp đồng công khai của module. Vì vậy, nên đặt tên rõ nghĩa, mô tả đơn vị hoặc phạm vi giá trị và chỉ đặt default khi module thực sự có lựa chọn mặc định hợp lý.

## 3. Local value: tên gọi cho biểu thức nội bộ

Local value cho phép đặt tên cho một biểu thức để tái sử dụng trong cùng module. Local value được khai báo trong một hoặc nhiều block locals (có chữ s) và được tham chiếu bằng tiền tố local.

```hcl
locals {
  name_prefix = format("%s-%s", var.project_name, var.environment)

  common_tags = {
    managed_by = "terraform"
    project    = var.project_name
    env        = var.environment
  }

  enable_backups = var.environment == "production"
}
```

Các local value trên lần lượt:

- Tạo tiền tố tên tài nguyên từ tên dự án và môi trường.
- Tạo map tag dùng chung cho các tài nguyên.
- Tính toán một giá trị boolean dựa trên môi trường.

Sau khi khai báo, các phần khác trong cùng module có thể tham chiếu:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = format("%s-logs", local.name_prefix)
  tags   = local.common_tags
}
```

Đây là ví dụ minh họa cho AWS provider; tên bucket thực tế phải đáp ứng quy tắc đặt tên của S3 và không trùng trong phạm vi áp dụng. Cấu hình provider và các điều kiện triển khai cụ thể được khai báo ở phần tương ứng của dự án.

Local value hữu ích khi:

- Một biểu thức dài được dùng ở nhiều vị trí.
- Nhiều resource cần cùng một bộ tag hoặc quy ước tên.
- Cần gom logic tính toán từ nhiều input variable.
- Muốn làm rõ ý nghĩa nghiệp vụ của một biểu thức trong cấu hình.
- Muốn thay đổi cách tính nội bộ mà không làm thay đổi giao diện input/output của module.

Local value không phải tham số đầu vào. Người gọi module không truyền trực tiếp giá trị cho local.name_prefix và cũng không thể ghi đè local value bằng đối số module. Muốn người gọi lựa chọn giá trị, hãy khai báo input variable rồi dùng local để tính toán từ biến đó.

### 3.1. Phạm vi và cách tham chiếu local value

Local value chỉ có phạm vi trong module nơi nó được khai báo. Một module con không thể tham chiếu trực tiếp local của module cha, và module cha cũng không thể đọc trực tiếp local value của module con.

Ví dụ:

```hcl
locals {
  resource_name = format("%s-api", var.project_name)
}

resource "example_service" "api" {
  name = local.resource_name
}
```

Trong ví dụ này, local.resource_name chỉ dùng được trong module chứa block locals. Nếu module khác cần giá trị đó, module hiện tại phải công bố nó bằng output value.

Resource type example_service trong đoạn mã là tên minh họa cho một resource của provider cụ thể; khi thực hành, thay bằng resource type thực tế mà provider đang sử dụng.

Có thể khai báo nhiều block locals trong cùng module để tổ chức cấu hình theo nhóm. Tuy nhiên, mỗi local name trong module phải duy nhất. Không dùng cùng một tên local ở hai block khác nhau để mong Terraform tự chọn một giá trị.

Local value có thể tham chiếu input variable, local value khác, data source, resource và module output. Terraform phân tích các tham chiếu để xác định thứ tự phụ thuộc. Tránh tạo vòng tham chiếu, ví dụ local.a phụ thuộc local.b trong khi local.b lại phụ thuộc local.a.

### 3.2. Local value không phải tài nguyên được quản lý

Một local value chỉ là một biểu thức có tên trong cấu hình. Nó không tạo ra tài nguyên, không có địa chỉ resource riêng và không được quản lý như một đối tượng độc lập trong state.

Ví dụ:

```hcl
locals {
  app_name = format("%s-%s", var.project_name, var.environment)
}
```

local.app_name được Terraform tính toán khi cần đánh giá cấu hình. Nếu giá trị đầu vào thay đổi, kết quả của biểu thức cũng có thể thay đổi. Bản thân local không tạo ra thao tác tạo, sửa hoặc xóa hạ tầng; các resource sử dụng kết quả đó mới quyết định thay đổi tài nguyên.

## 4. Output value: dữ liệu đi ra khỏi module

Output value công bố một giá trị từ module. Nó tạo thành giao diện đầu ra để module cha có thể sử dụng kết quả, hoặc để người vận hành xem thông tin quan trọng sau khi triển khai root module.

Khai báo bằng block output:

```hcl
output "application_name" {
  description = "Computed name used by the application resources"
  value       = local.name_prefix
}
```

Trong ví dụ, output application_name công bố giá trị local name_prefix. Người gọi không truy cập local trực tiếp; họ đọc output đã được module công bố.

Output cũng thường trả về thuộc tính của resource:

```hcl
output "logs_bucket_name" {
  description = "Name of the log storage bucket"
  value       = aws_s3_bucket.logs.bucket
}
```

Giá trị output chỉ được xác định khi biểu thức tương ứng có thể được Terraform đánh giá. Nếu output tham chiếu thuộc tính của resource vừa tạo, Terraform sẽ xử lý phụ thuộc để lấy giá trị sau khi resource được tạo hoặc đọc.

### 4.1. Output của module con và root module

Giả sử một dự án có cấu trúc:

```text
terraform-project/
├── main.tf
├── variables.tf
├── outputs.tf
└── modules/
    └── application/
        ├── main.tf
        ├── variables.tf
        ├── locals.tf
        └── outputs.tf
```

Module con application khai báo output:

```hcl
# modules/application/outputs.tf
output "application_name" {
  description = "Name assigned to the application"
  value       = local.application_name
}

output "bucket_name" {
  description = "Name of the application log bucket"
  value       = aws_s3_bucket.logs.bucket
}
```

Root module gọi module con và truyền input:

```hcl
# main.tf in root module
module "application" {
  source = "./modules/application"

  project_name = var.project_name
  environment  = var.environment
}
```

Root module có thể tham chiếu output của module con bằng cú pháp module.<module_name>.<output_name>:

```hcl
# outputs.tf in root module
output "application_name" {
  description = "Application name returned by the child module"
  value       = module.application.application_name
}

output "logs_bucket_name" {
  description = "Log bucket returned by the child module"
  value       = module.application.bucket_name
}
```

Chỉ những giá trị được module con công bố qua output mới có thể được module cha tham chiếu theo cách này. Nếu một giá trị nội bộ cần được sử dụng bên ngoài module, hãy cân nhắc có nên đưa nó thành output hay không. Không nên công bố quá nhiều chi tiết nội bộ khiến giao diện module khó thay đổi.

### 4.2. Xem output sau khi triển khai

Với root module, có thể xem các output đã được lưu bằng lệnh:

```shell
terraform output
terraform output application_name
terraform output -json
```

Lệnh đầu tiên hiển thị các output của root module. Lệnh thứ hai truy vấn một output cụ thể. Tùy chọn -json xuất dữ liệu ở định dạng JSON, hữu ích cho script hoặc công cụ tự động hóa.

Lưu ý rằng các output được đánh dấu sensitive thường được che trong đầu ra thông thường, nhưng các tùy chọn -json và -raw có thể hiển thị giá trị nhạy cảm ở dạng rõ. Chỉ dùng các tùy chọn này trong môi trường và quy trình có kiểm soát quyền truy cập; tránh đưa kết quả vào log hoặc artifact công khai.

Output của module con không tự động trở thành output hiển thị ở root. Nếu muốn người vận hành xem hoặc hệ thống bên ngoài sử dụng một giá trị, root module cần công bố lại giá trị đó qua output của chính root module.

### 4.3. Bảo vệ output nhạy cảm

Nếu output chứa dữ liệu nhạy cảm, có thể đánh dấu sensitive = true:

```hcl
output "service_endpoint" {
  description = "Endpoint used by internal application clients"
  value       = aws_db_instance.app.endpoint
  sensitive   = true
}
```

Thuộc tính sensitive giúp Terraform che giá trị trong một số đầu ra CLI và giao diện. Nó không mã hóa giá trị và không loại giá trị khỏi state. Người có quyền đọc state hoặc truy vấn output theo cách phù hợp vẫn có thể lấy dữ liệu đó. Vì vậy, cần bảo vệ backend, phân quyền truy cập state và cẩn trọng khi xuất output vào log hoặc artifact.

Không nên công bố mật khẩu, token hoặc private key qua output chỉ vì có thể đánh dấu sensitive. Hãy cân nhắc liệu module có thực sự cần trả dữ liệu đó hay không và dùng secret manager hoặc cơ chế chia sẻ bí mật phù hợp.

## 5. So sánh trực tiếp input variable, local value và output value

| Tiêu chí | Input variable | Local value | Output value |
|---|---|---|---|
| Hướng dữ liệu | Đi vào module | Dùng nội bộ module | Đi ra khỏi module |
| Cú pháp khai báo | variable "name" {} | locals { name = ... } | output "name" {} |
| Cách tham chiếu | var.name | local.name | module.child.name từ module cha; terraform output ở root |
| Người quyết định giá trị | Người chạy hoặc module cha | Biểu thức trong module | Biểu thức do module công bố |
| Có default? | Có thể có | Giá trị là biểu thức | Không có default |
| Phạm vi | Module khai báo biến | Module khai báo local | Công bố qua giao diện module |
| Mục đích | Cấu hình module | Tổ chức logic và tránh lặp | Chia sẻ kết quả |

Có thể nhớ theo ba câu hỏi:

- **Input variable:** Module cần nhận thông tin nào từ bên ngoài?
- **Local value:** Module cần tính toán hoặc đặt tên cho giá trị trung gian nào?
- **Output value:** Module muốn cung cấp kết quả nào cho bên ngoài?

Ba khái niệm có thể kết hợp trong một luồng:

```hcl
variable "project_name" {
  type        = string
  description = "Project name"
}

variable "environment" {
  type        = string
  description = "Deployment environment"
  default     = "development"
}

locals {
  application_name = format("%s-%s", var.project_name, var.environment)
}

output "application_name" {
  description = "Computed application name"
  value       = local.application_name
}
```

Người chạy truyền project_name và có thể chọn environment; Terraform dùng hai input để tính local.application_name; module công bố kết quả qua output application_name.

## 6. Kết hợp cả ba trong một ví dụ thực tế

Giả sử cần tạo một module lưu trữ log cho ứng dụng. Người dùng chọn tên dự án và môi trường; module tính tên bucket, gắn tag chung và trả về tên bucket sau khi tạo.

**Tệp variables.tf:**

```hcl
variable "project_name" {
  type        = string
  description = "Short project identifier used in resource names"
}

variable "environment" {
  type        = string
  description = "Environment in which the bucket is deployed"
  default     = "development"
}
```

**Tệp locals.tf:**

```hcl
locals {
  bucket_name = format(
    "%s-%s-logs",
    var.project_name,
    var.environment
  )

  common_tags = {
    project     = var.project_name
    environment = var.environment
    managed_by  = "terraform"
  }
}
```

**Tệp main.tf:**

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = local.bucket_name
  tags   = local.common_tags
}
```

**Tệp outputs.tf:**

```hcl
output "logs_bucket_name" {
  description = "Name of the bucket created for application logs"
  value       = aws_s3_bucket.logs.bucket
}
```

Luồng xử lý:

1. Người chạy cung cấp project_name; environment nhận giá trị được truyền vào hoặc dùng default.
2. Terraform tính local.bucket_name và local.common_tags.
3. Resource aws_s3_bucket.logs dùng các local value để cấu hình bucket.
4. Output logs_bucket_name công bố tên bucket từ thuộc tính resource.
5. Nếu đây là module con, module cha có thể lấy giá trị qua module.<tên_module>.logs_bucket_name. Nếu đây là root module, người vận hành có thể xem bằng lệnh terraform output logs_bucket_name.

Tên bucket trong ví dụ cần được kiểm tra theo quy tắc đặt tên và tính duy nhất của S3. Cấu hình provider và phiên bản provider cũng phải được khai báo phù hợp trước khi khởi tạo dự án.

## 7. Quan hệ phụ thuộc và lỗi thường gặp

Terraform tạo đồ thị phụ thuộc dựa trên tham chiếu giữa các biểu thức. Ví dụ, resource sử dụng local.bucket_name, trong khi local này sử dụng var.project_name. Terraform hiểu rằng giá trị đầu vào cần có trước khi đánh giá local và resource cần local trước khi cấu hình resource được hoàn tất.

Không cần khai báo depends_on chỉ để mô tả các tham chiếu dữ liệu đã thể hiện rõ trong biểu thức. depends_on phù hợp với phụ thuộc ẩn mà Terraform không thể suy ra từ tham chiếu trực tiếp; dùng không cần thiết có thể làm đồ thị phức tạp và giảm khả năng lập kế hoạch chính xác.

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Không tìm thấy var.name | Chưa khai báo input variable hoặc tham chiếu sai tên | Kiểm tra block variable và tên biến |
| Không tìm thấy local.name | Local chưa được khai báo hoặc sai tên | Kiểm tra các block locals trong đúng module |
| Module cha không truy cập được local của module con | Local value chỉ có phạm vi nội bộ module | Khai báo output trong module con rồi tham chiếu output từ module cha |
| Module cha không thấy output | Module con chưa khai báo output hoặc sai tên output | Kiểm tra block output và biểu thức module.<name>.<output> |
| Có vòng phụ thuộc | Các local hoặc resource tham chiếu lẫn nhau tạo chu trình | Tách biểu thức và loại bỏ tham chiếu vòng |
| Output chưa có giá trị trước apply | Output phụ thuộc thuộc tính chỉ có sau khi resource được tạo hoặc đọc | Chạy plan để xem dự kiến và apply theo quy trình được phê duyệt trước khi lấy kết quả cuối |
| Giá trị nhạy cảm xuất hiện trong log | Chưa đánh dấu sensitive hoặc công cụ bên ngoài in dữ liệu | Kiểm tra output, quyền truy cập state và cách pipeline xử lý dữ liệu |

Các lệnh thường dùng để kiểm tra cấu hình:

```shell
terraform fmt -recursive
terraform init
terraform validate
terraform plan
```

Lệnh terraform validate kiểm tra cấu trúc và tính hợp lệ của cấu hình sau khi khởi tạo thư mục làm việc. Lệnh terraform plan đánh giá thay đổi dựa trên cấu hình, input, state và provider. Hãy xem xét kế hoạch trước khi chạy lệnh terraform apply.

## 8. Nguyên tắc thiết kế module rõ ràng

- Dùng input variable cho những giá trị mà người gọi cần quyết định hoặc tùy chỉnh.
- Dùng local value cho biểu thức trung gian, quy tắc đặt tên và dữ liệu dùng chung trong module.
- Dùng output value để công bố các kết quả thực sự hữu ích cho module cha hoặc người vận hành.
- Đặt tên nhất quán và mô tả rõ mục đích của variable, local và output.
- Giữ local value trong phạm vi nội bộ; chỉ công bố qua output khi có nhu cầu tích hợp.
- Tránh lặp lại biểu thức dài trong nhiều resource; gom phần tính toán phù hợp vào locals.
- Không tạo output dư thừa làm lộ chi tiết nội bộ hoặc dữ liệu nhạy cảm.
- Bảo vệ state và output nhạy cảm; sensitive không thay thế việc phân quyền truy cập.
- Kiểm tra cấu hình bằng terraform fmt, terraform validate và terraform plan trước khi áp dụng.

## Checklist

- [ ] Input variable đại diện cho giá trị cần nhận từ người dùng hoặc module cha.
- [ ] Input variable có type và description phù hợp; default chỉ dùng khi có lựa chọn hợp lý.
- [ ] Local value được khai báo trong block locals và tham chiếu bằng local.<name>.
- [ ] Local value chỉ được sử dụng trong module nơi nó được khai báo.
- [ ] Các biểu thức dùng chung được gom vào locals khi điều đó giúp cấu hình dễ đọc.
- [ ] Output value được khai báo bằng block output và có biểu thức value.
- [ ] Module cha truy cập output của module con bằng module.<module_name>.<output_name>.
- [ ] Root module công bố lại output cần hiển thị cho người vận hành.
- [ ] Giá trị nhạy cảm được bảo vệ trong state, output, log và artifact.
- [ ] Không có vòng phụ thuộc giữa locals và resource.
- [ ] Cấu hình vượt qua terraform fmt, terraform validate và đã được xem xét bằng terraform plan.

## Tài liệu tham khảo

- [Terraform Language: Local Values](https://developer.hashicorp.com/terraform/language/values/locals)
- [Terraform Language: Input Variables](https://developer.hashicorp.com/terraform/language/values/variables)
- [Terraform Language: Output Values](https://developer.hashicorp.com/terraform/language/values/outputs)
- [Terraform Language: References to Values](https://developer.hashicorp.com/terraform/language/expressions/references)
- [Terraform CLI: output](https://developer.hashicorp.com/terraform/cli/commands/output)
