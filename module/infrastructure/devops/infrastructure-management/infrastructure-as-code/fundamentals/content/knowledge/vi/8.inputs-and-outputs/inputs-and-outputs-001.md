# Biến đầu vào, giá trị mặc định và tham số bắt buộc

Infrastructure as Code (IaC) cần nhận dữ liệu để mô tả hạ tầng phù hợp với từng môi trường và mục đích triển khai. Những dữ liệu đó có thể là vùng cloud, dải địa chỉ mạng, kích thước máy, số bản sao, tên dịch vụ hoặc cấu hình sao lưu. Nếu ghi cứng mọi giá trị vào mã, việc tái sử dụng cấu hình giữa dev, staging và production sẽ khó khăn; nếu biến mọi thứ thành tham số tùy chọn, cấu hình lại khó dự đoán và có thể vô tình dùng giá trị không an toàn.

Biến đầu vào (input variable) tạo ra giao diện để người gọi cung cấp dữ liệu cho cấu hình hoặc module. Giá trị mặc định giúp xác định hành vi khi người gọi không truyền giá trị. Tham số bắt buộc buộc người triển khai phải cung cấp thông tin cần thiết trước khi công cụ có thể tiếp tục. Thiết kế tốt cần phân biệt rõ dữ liệu nào có thể dùng mặc định, dữ liệu nào phải được cung cấp và dữ liệu nào cần được kiểm tra trước khi tạo hạ tầng.

## 1. Biến đầu vào là gì?

Trong Terraform, biến đầu vào được khai báo bằng khối `variable`. Một biến có tên, kiểu dữ liệu và có thể có mô tả, giá trị mặc định, điều kiện kiểm tra hoặc thuộc tính bảo vệ dữ liệu nhạy cảm.

Ví dụ:

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string
}

variable "instance_type" {
  description = "Loại máy ảo cho ứng dụng"
  type        = string
  default     = "t3.small"
}
```

Ví dụ chỉ tập trung vào cách khai báo biến; các biến như `ami_id` và resource `aws_subnet.app` được giả định đã khai báo ở phần cấu hình liên quan.

`environment` không có `default`, vì vậy người gọi phải cung cấp giá trị. `instance_type` có giá trị mặc định, do đó người gọi có thể bỏ qua và dùng `t3.small`. Các biến có thể được sử dụng trong resource, module hoặc biểu thức thông qua tiền tố `var`, ví dụ `var.environment`.

Biến đầu vào có một số vai trò chính:

- Tách dữ liệu thay đổi theo môi trường khỏi cấu trúc hạ tầng dùng chung.
- Tạo giao diện rõ ràng giữa module và nơi gọi module.
- Cho phép tái sử dụng cấu hình với các bộ giá trị khác nhau.
- Giúp kiểm tra dữ liệu trước khi công cụ gửi yêu cầu đến API nền tảng.
- Làm rõ những quyết định mà người triển khai phải đưa ra.

Biến đầu vào nên đại diện cho một quyết định hoặc dữ liệu có ý nghĩa. Không nên tạo biến cho mọi giá trị nhỏ nếu điều đó khiến giao diện module trở nên rườm rà.

## 2. Kiểu dữ liệu và cấu trúc đầu vào

Khai báo kiểu dữ liệu giúp Terraform kiểm tra giá trị và cho người sử dụng biết module mong đợi dữ liệu gì. Các kiểu cơ bản thường dùng gồm:

| Kiểu | Ý nghĩa | Ví dụ |
|---|---|---|
| `string` | Chuỗi ký tự | `"production"`, `"ap-southeast-1"` |
| `number` | Số nguyên hoặc số thực | `2`, `0.75` |
| `bool` | Giá trị đúng hoặc sai | `true`, `false` |
| `list(T)` | Danh sách có thứ tự gồm các phần tử cùng kiểu | `["web", "api"]` |
| `set(T)` | Tập hợp phần tử không trùng lặp | `toset(["dev", "prod"])` |
| `map(T)` | Ánh xạ khóa sang các giá trị cùng kiểu | `{dev = "t3.small", prod = "m6i.large"}` |
| `object({...})` | Đối tượng có các trường và kiểu được xác định | `{name = "web", replicas = 2}` |
| `tuple([...])` | Bộ giá trị có thứ tự và kiểu từng vị trí xác định | `["web", 2, true]` |

Ví dụ dùng object để gom các tham số có liên quan:

```hcl
variable "application" {
  description = "Cấu hình triển khai ứng dụng"
  type = object({
    name     = string
    replicas = number
    enabled  = bool
  })
}
```

Người gọi phải truyền một object có đủ trường và đúng kiểu. Cách này hữu ích khi nhiều giá trị cùng mô tả một khái niệm, chẳng hạn cấu hình ứng dụng hoặc chính sách sao lưu. Với giao diện lớn, cần cân nhắc chia object theo trách nhiệm để người dùng không phải truyền một cấu trúc quá sâu và khó hiểu.

## 3. Giá trị mặc định và tham số bắt buộc

### Khi nào nên đặt giá trị mặc định?

Một biến có `default` là biến tùy chọn đối với người gọi: nếu không có giá trị khác được cung cấp, Terraform dùng giá trị mặc định. Giá trị mặc định phù hợp khi có một lựa chọn thông thường, an toàn và ít gây bất ngờ.

Ví dụ:

```hcl
variable "instance_count" {
  description = "Số máy chủ ứng dụng"
  type        = number
  default     = 2
}

variable "enable_monitoring" {
  description = "Bật giám sát cơ bản"
  type        = bool
  default     = true
}
```

Người triển khai có thể dùng hai giá trị mặc định này cho môi trường thử nghiệm hoặc trường hợp thông thường. Nếu cần số lượng khác hoặc thay đổi tính năng, họ có thể truyền giá trị riêng.

Nên đặt mặc định khi:

- Giá trị có ý nghĩa chung và phù hợp với phần lớn trường hợp sử dụng.
- Giá trị có rủi ro thấp và không làm giảm mức bảo mật.
- Người gọi có thể hiểu hành vi mà không cần tra cứu nhiều tài liệu.
- Thay đổi giá trị mặc định không tạo ra tác động bất ngờ đến tài nguyên đang quản lý.

Không nên đặt mặc định tùy tiện cho tài khoản, vùng triển khai, dải mạng, danh tính có quyền cao, khóa mã hóa hoặc tham số bảo mật quan trọng. Một mặc định không phù hợp có thể khiến hạ tầng được tạo nhầm môi trường hoặc mở rộng quyền ngoài dự kiến.

### Khi nào phải dùng tham số bắt buộc?

Nếu một biến không có `default`, người gọi module phải cung cấp giá trị. Đây là cách thể hiện rõ một thông tin cần được quyết định ở nơi triển khai.

Ví dụ:

```hcl
variable "vpc_id" {
  description = "ID của VPC đích"
  type        = string
}

variable "ami_id" {
  description = "ID image hệ điều hành đã được phê duyệt"
  type        = string
}

variable "environment" {
  description = "Môi trường đích: dev, staging hoặc prod"
  type        = string
}
```

Các biến trên không có giá trị mặc định vì cấu hình không nên tự đoán VPC, image hoặc môi trường đích. Nếu thiếu một giá trị bắt buộc, Terraform sẽ báo lỗi khi cần đánh giá cấu hình và không thể tiếp tục lập kế hoạch hợp lệ.

Trong Terraform, `nullable` mặc định là `true`. Vì vậy, một biến không có `default` yêu cầu người gọi cung cấp giá trị, nhưng giá trị `null` vẫn có thể được chấp nhận nếu không đặt `nullable = false`. Khi biến phải luôn có giá trị thực, hãy khai báo rõ:

```hcl
variable "environment" {
  type     = string
  nullable = false
}
```

Việc bắt buộc cung cấp giá trị và việc cấm giá trị `null` là hai điều kiện liên quan nhưng khác nhau. Ngoài ra, chuỗi rỗng `""` vẫn là một chuỗi; nếu không chấp nhận chuỗi rỗng, cần thêm validation.

## 4. Nguồn cung cấp giá trị cho biến

Terraform có thể nhận giá trị biến từ nhiều nguồn. Cách truyền phổ biến gồm:

- **Giá trị mặc định** trong khai báo `variable`.
- **Biến môi trường** có tên bắt đầu bằng `TF_VAR_`, ví dụ `TF_VAR_environment`.
- **Tệp `terraform.tfvars` hoặc `terraform.tfvars.json`** trong thư mục làm việc.
- **Tệp tự động nạp** có tên kết thúc bằng `.auto.tfvars` hoặc `.auto.tfvars.json`.
- **Tham số dòng lệnh** `-var` và `-var-file` khi chạy Terraform.

Với Terraform CLI, khi cùng một biến được gán từ nhiều nguồn, nguồn có độ ưu tiên cao hơn sẽ ghi đè nguồn thấp hơn. Thứ tự ưu tiên thông thường từ thấp đến cao là: giá trị mặc định, biến môi trường, `terraform.tfvars`/`terraform.tfvars.json`, các tệp `*.auto.tfvars` theo thứ tự tên, rồi các tham số `-var`/`-var-file` trên dòng lệnh. Nếu truyền nhiều tham số dòng lệnh cho cùng biến, giá trị xuất hiện sau có thể ghi đè giá trị trước.

Ví dụ tệp `dev.tfvars`:

```hcl
environment    = "dev"
instance_count = 1
instance_type  = "t3.small"
```

Có thể chạy:

```bash
terraform plan -var-file="dev.tfvars"
```

Trong CI/CD, nên chọn rõ tệp giá trị hoặc nguồn biến dành cho môi trường đích. Tránh để một tệp `*.auto.tfvars` ngoài dự kiến tự động được nạp và ghi đè cấu hình đang dùng. Với các giá trị quan trọng, cần lưu lại nguồn cung cấp để người rà soát biết tại sao kế hoạch có giá trị đó.

## 5. Kiểm tra dữ liệu đầu vào

Kiểu dữ liệu chỉ xác nhận giá trị có đúng dạng. Nó không bảo đảm giá trị có ý nghĩa hoặc an toàn. Ví dụ, `instance_count = -3` là một số hợp lệ về kiểu nhưng không phải số lượng máy chủ hợp lệ.

Terraform hỗ trợ khối `validation` trong khai báo biến để kiểm tra điều kiện và hiển thị thông báo khi giá trị không phù hợp:

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}

variable "instance_count" {
  description = "Số máy chủ ứng dụng"
  type        = number
  default     = 2

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 20
    error_message = "instance_count phải nằm trong khoảng từ 1 đến 20."
  }
}

variable "name_prefix" {
  description = "Tiền tố tên tài nguyên"
  type        = string
  nullable    = false

  validation {
    condition     = length(trimspace(var.name_prefix)) > 0
    error_message = "name_prefix không được để trống hoặc chỉ chứa khoảng trắng."
  }
}
```

Validation nên kiểm tra các ràng buộc có ý nghĩa đối với module: tập giá trị được phép, giới hạn số lượng, định dạng tên, vùng được hỗ trợ hoặc quan hệ giữa các trường. Thông báo lỗi cần nói rõ điều kiện cần đáp ứng để người dùng có thể sửa nhanh.

Không nên dùng `try`, `lookup` hoặc giá trị mặc định để âm thầm thay thế mọi dữ liệu thiếu. Những cơ chế đó hữu ích khi trường thực sự tùy chọn, nhưng có thể che giấu lỗi đánh máy hoặc thiếu cấu hình quan trọng.

## 6. Biến đầu vào và giá trị nội bộ

Không phải giá trị nào được dùng trong cấu hình cũng cần trở thành biến đầu vào. Cần phân biệt:

- **Input variable:** dữ liệu do người gọi hoặc môi trường triển khai cung cấp.
- **Local value:** giá trị được tính từ biến hoặc biểu thức bên trong cấu hình để tránh lặp lại và làm rõ logic.
- **Output value:** thông tin được module công bố cho nơi gọi sử dụng.

Ví dụ:

```hcl
variable "environment" {
  type = string
}

variable "application_name" {
  type = string
}

locals {
  resource_name = "${var.environment}-${var.application_name}"
  common_tags = {
    Environment = var.environment
    Application = var.application_name
    ManagedBy   = "Terraform"
  }
}
```

Người gọi chỉ cần cung cấp môi trường và tên ứng dụng. `resource_name` và `common_tags` là kết quả nội bộ được tính toán nhất quán. Nếu cho người gọi truyền cả những giá trị có thể suy ra từ đầu vào, module sẽ có nhiều tham số dư thừa và có nguy cơ nhận các giá trị mâu thuẫn.

## 7. Thiết kế giao diện biến cho module

Một module tốt cần có giao diện dễ hiểu, ổn định và phù hợp với trách nhiệm của module.

Một số nguyên tắc:

1. **Đặt tên theo ý nghĩa.** Dùng `instance_count`, `vpc_id` hoặc `backup_enabled` thay vì tên mơ hồ như `value1` hay `flag`.
2. **Khai báo kiểu rõ ràng.** Hạn chế dùng `any` nếu module có thể xác định cấu trúc dữ liệu cụ thể.
3. **Viết mô tả cho biến quan trọng.** Nêu đơn vị, định dạng, mục đích hoặc điều kiện sử dụng nếu tên chưa đủ rõ.
4. **Dùng mặc định có chủ đích.** Mặc định cần an toàn, phổ biến và không che giấu quyết định mà người triển khai phải đưa ra.
5. **Bắt buộc dữ liệu nền tảng.** Những thông tin quyết định phạm vi hoặc vị trí triển khai nên được cung cấp rõ ràng.
6. **Xác thực đầu vào.** Kiểm tra miền giá trị và các ràng buộc quan trọng trước khi tạo tài nguyên.
7. **Tránh tham số dư thừa.** Dùng local cho giá trị có thể tính toán từ đầu vào khác.
8. **Giữ tương thích khi thay đổi.** Thêm, đổi tên hoặc thay đổi kiểu biến có thể ảnh hưởng đến các nơi đang gọi module; cần rà soát và quản lý phiên bản.

Ví dụ giao diện module cho một nhóm máy ứng dụng:

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string
}

variable "subnet_id" {
  description = "Subnet nơi đặt máy ứng dụng"
  type        = string
}

variable "instance_type" {
  description = "Loại máy ảo"
  type        = string
  default     = "t3.small"
}

variable "instance_count" {
  description = "Số máy cần duy trì"
  type        = number
  default     = 2

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 10
    error_message = "instance_count phải nằm trong khoảng từ 1 đến 10."
  }
}
```

Ở đây, `environment` và `subnet_id` là đầu vào bắt buộc vì chúng xác định nơi triển khai. `instance_type` và `instance_count` có mặc định phù hợp cho trường hợp thông thường, nhưng có thể được ghi đè theo môi trường. Trong production, nhóm có thể chọn giá trị khác thông qua tệp biến đã được rà soát.

## 8. Quản lý biến nhạy cảm

Một số biến chứa mật khẩu, token, khóa hoặc dữ liệu nhạy cảm. Terraform cho phép đánh dấu biến bằng `sensitive = true` để hạn chế hiển thị giá trị trong một số thông báo và đầu ra:

```hcl
variable "database_password" {
  description = "Mật khẩu kết nối cơ sở dữ liệu"
  type        = string
  sensitive   = true
  nullable    = false
}
```

`sensitive = true` chủ yếu kiểm soát cách Terraform hiển thị giá trị; nó không tự động loại bỏ giá trị khỏi state hoặc mọi tệp kế hoạch. Vì vậy:

- Không commit mật khẩu, token hoặc khóa vào kho mã nguồn.
- Lấy bí mật từ secret manager hoặc cơ chế bí mật của CI/CD.
- Dùng danh tính và thông tin xác thực ngắn hạn khi có thể.
- Giới hạn quyền đọc state, tệp kế hoạch và log.
- Không in giá trị bí mật trong output hoặc thông báo debug.

Đánh dấu biến là `sensitive` không thay thế việc bảo vệ nguồn cấp bí mật và backend state. Nếu một giá trị không cần tồn tại lâu trong state, hãy xem xét các cơ chế xử lý dữ liệu nhạy cảm phù hợp với phiên bản Terraform và tài nguyên sử dụng; kiểm tra kỹ tài liệu trước khi áp dụng.

## 9. Đầu ra của module

Biến đầu vào nhận dữ liệu từ nơi gọi; output công bố thông tin hữu ích sau khi module được đánh giá hoặc áp dụng. Output có thể là ID mạng, địa chỉ endpoint, tên tài nguyên hoặc thông tin để module khác tham chiếu.

Ví dụ:

```hcl
output "application_instance_ids" {
  description = "ID các máy ứng dụng đã quản lý"
  value       = aws_instance.app[*].id
}

output "application_subnet_id" {
  description = "ID subnet của ứng dụng"
  value       = var.subnet_id
}
```

Ví dụ đầu ra giả định module có resource `aws_instance.app` được khai báo ở phần cấu hình khác.

Module gọi có thể tham chiếu output thông qua `module.<module_name>.<output_name>`. Output cũng cần được thiết kế có chủ đích: chỉ công bố dữ liệu mà nơi gọi thực sự cần, tránh xuất bí mật hoặc dữ liệu nội bộ không cần thiết. Output được đánh dấu `sensitive` khi chứa giá trị nhạy cảm, nhưng vẫn phải bảo vệ state.

## 10. Quy trình kiểm tra biến trước khi áp dụng

Trước khi triển khai, nhóm nên kiểm tra:

1. Tất cả tham số bắt buộc đã được cung cấp.
2. Giá trị có đúng kiểu và đúng miền cho phép.
3. Giá trị mặc định có phù hợp với môi trường đích hay không.
4. Nguồn cấp biến có được xác định rõ và có ghi đè ngoài dự kiến không.
5. Các biến nhạy cảm được lấy từ nguồn an toàn và không xuất hiện trong log.
6. Kế hoạch thay đổi thể hiện đúng tài nguyên và thuộc tính theo đầu vào.
7. Output chỉ công bố thông tin cần thiết và không làm lộ bí mật.

Với Terraform, có thể chạy `terraform fmt -check`, `terraform validate` và `terraform plan` để kiểm tra cấu hình, kiểu dữ liệu và tác động dự kiến. Việc tạo plan thành công không chứng minh mọi quyết định đầu vào đều đúng; người rà soát vẫn cần xác nhận môi trường, vùng, quyền, số lượng, mạng và các tham số có ảnh hưởng lớn.

## 11. Tình huống thực tế

Một nhóm dùng cùng module để triển khai ứng dụng ở dev và production. Module yêu cầu người gọi cung cấp `environment`, `subnet_id` và `ami_id`, vì các giá trị này phụ thuộc vào môi trường. Module đặt mặc định `instance_count = 2` cho trường hợp thông thường và kiểm tra số lượng nằm trong giới hạn cho phép.

Dev dùng tệp `dev.tfvars` với một máy chủ và loại máy nhỏ. Production dùng tệp `prod.tfvars` với số lượng lớn hơn và loại máy đã được phê duyệt. Pipeline chọn đúng tệp biến dựa trên môi trường đích, chạy validation và tạo plan. Người rà soát kiểm tra rằng subnet, image, số lượng và loại máy đúng với production trước khi phê duyệt apply.

Mật khẩu cơ sở dữ liệu được lấy từ secret manager trong lúc chạy và đánh dấu `sensitive` trong cấu hình. State backend có mã hóa và giới hạn quyền đọc. Sau khi áp dụng, module xuất ID tài nguyên và endpoint cần thiết để pipeline kiểm tra dịch vụ.

Ví dụ này cho thấy việc tách biến bắt buộc, giá trị mặc định, dữ liệu theo môi trường và bí mật giúp một module có thể tái sử dụng mà vẫn giữ rõ trách nhiệm của người gọi.

## 12. Những điểm cần ghi nhớ

- Biến đầu vào là giao diện để người gọi cung cấp dữ liệu cho cấu hình hoặc module.
- Biến có `default` là tùy chọn; biến không có `default` yêu cầu người gọi cung cấp giá trị.
- `nullable = false` dùng khi biến không được phép nhận `null`; chuỗi rỗng vẫn cần validation riêng nếu không chấp nhận.
- Chọn kiểu dữ liệu cụ thể và xác thực miền giá trị để phát hiện lỗi sớm.
- Dùng mặc định cho giá trị an toàn, phổ biến; yêu cầu rõ các tham số quyết định phạm vi và bảo mật.
- Hiểu nguồn cấp biến và thứ tự ưu tiên để tránh ghi đè ngoài ý muốn.
- Dùng local cho giá trị nội bộ có thể tính từ đầu vào; dùng output để công bố thông tin cần thiết cho nơi gọi.
- Bảo vệ bí mật trong nguồn cấp, state, tệp kế hoạch và log; `sensitive` không thay thế bảo vệ lưu trữ.

Khi thiết kế biến đầu vào, hãy xác định người gọi cần quyết định điều gì, giá trị nào có thể mặc định an toàn và điều kiện nào phải được kiểm tra. Giao diện rõ ràng giúp module dễ tái sử dụng, giúp kế hoạch thay đổi dễ rà soát và giảm nguy cơ triển khai sai môi trường.
