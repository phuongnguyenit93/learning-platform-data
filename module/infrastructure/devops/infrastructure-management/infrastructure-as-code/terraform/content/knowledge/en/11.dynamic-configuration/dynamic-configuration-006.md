# Tạo tài nguyên có điều kiện và xử lý đầu ra khi tài nguyên không tồn tại

Các đoạn HCL trong bài là ví dụ theo từng tình huống. Khi kết hợp chúng vào một module thực tế, hãy hợp nhất các khai báo biến và resource trùng tên thành một khai báo duy nhất, đồng thời bổ sung các input/output của module con theo giao diện mà ví dụ sử dụng.

Trong Terraform, không phải tài nguyên nào cũng cần tồn tại ở mọi môi trường hoặc mọi lần triển khai. Một máy chủ giám sát có thể chỉ cần ở môi trường production; một log group có thể chỉ được tạo khi bật audit; một module backup có thể chỉ được dùng cho hệ thống lưu trữ quan trọng. HCL cung cấp `count` và `for_each` để tạo resource, data source hoặc module theo điều kiện.

Khi một đối tượng có thể không được tạo, cách tham chiếu và công bố đầu ra cũng phải tính đến trường hợp không có instance. Nếu cấu hình vẫn truy cập phần tử `[0]` khi số instance bằng không, Terraform sẽ báo lỗi. Bài này trình bày cách tạo tài nguyên có điều kiện, chọn giữa `count` và `for_each`, và thiết kế output an toàn khi tài nguyên không tồn tại trong module Terraform.

## 1. Tạo tài nguyên tùy chọn với count

`count` xác định số instance của một resource, data source hoặc module. Với tài nguyên tùy chọn chỉ có hai trạng thái bật/tắt, biểu thức điều kiện thường trả về `1` hoặc `0`:

```hcl
variable "enable_monitoring" {
  description = "Có tạo máy chủ giám sát hay không"
  type        = bool
  default     = false
}

variable "ami_id" {
  type = string
}

variable "instance_type" {
  type    = string
  default = "t3.small"
}

resource "aws_instance" "monitoring" {
  count = var.enable_monitoring ? 1 : 0

  ami           = var.ami_id
  instance_type = var.instance_type
  tags = {
    Name = "monitoring"
  }
}
```

Khi `enable_monitoring` là `true`, Terraform quản lý một instance có địa chỉ `aws_instance.monitoring[0]`. Khi giá trị là `false`, `count` bằng `0`, resource không có instance nào trong cấu hình hiện tại.

`count` cũng có thể tạo nhiều instance bằng một số nguyên lớn hơn một. Trong trường hợp đó, Terraform gắn chỉ số từ `0` đến `count - 1` cho từng instance. Với mục đích bật/tắt một resource đơn lẻ, mẫu `condition ? 1 : 0` là cách phổ biến và dễ đọc.

## 2. Tránh truy cập phần tử khi count bằng không

Resource dùng `count` được tham chiếu như một collection. Vì vậy, biểu thức `aws_instance.monitoring.id` không hợp lệ khi resource có `count`; cần tham chiếu một instance cụ thể hoặc dùng splat expression để lấy thuộc tính từ tất cả instance.

Ví dụ sau có thể gây lỗi khi `enable_monitoring` là `false`:

```hcl
output "monitoring_instance_id" {
  value = aws_instance.monitoring[0].id
}
```

Khi `count = 0`, không có phần tử ở chỉ số `0`. Terraform không thể lấy `id` của một instance không tồn tại. Có một số cách xử lý phù hợp tùy hợp đồng output mà module muốn công bố.

### Dùng one với splat expression

Với resource tùy chọn chỉ có tối đa một instance, `one` là cách ngắn gọn để trả về một giá trị hoặc `null`:

```hcl
output "monitoring_instance_id" {
  description = "ID máy chủ giám sát; null nếu không tạo"
  value       = one(aws_instance.monitoring[*].id)
}
```

Splat expression `aws_instance.monitoring[*].id` tạo danh sách ID của các instance. Hàm `one` xử lý danh sách đó như sau:

| Số phần tử | Kết quả của `one(...)` |
| --- | --- |
| 0 | `null` |
| 1 | Giá trị duy nhất trong danh sách |
| Lớn hơn 1 | Lỗi vì hàm yêu cầu tối đa một phần tử |

Cách này thể hiện rõ ý nghĩa của output: module có thể cung cấp một ID nếu tài nguyên được bật, hoặc `null` nếu tài nguyên không được tạo. Chỉ dùng `one` khi logic bảo đảm danh sách có tối đa một phần tử.

### Dùng biểu thức điều kiện

Có thể kiểm tra cùng điều kiện dùng để tạo resource:

```hcl
output "monitoring_instance_id" {
  value = var.enable_monitoring ? aws_instance.monitoring[0].id : null
}
```

Khi điều kiện là `false`, nhánh truy cập `[0]` không được chọn và output là `null`. Cách này dễ hiểu khi điều kiện tạo resource đơn giản và được dùng nhất quán. Tuy nhiên, nếu logic tạo resource thay đổi mà biểu thức output không được cập nhật tương ứng, hai điều kiện có thể lệch nhau. `one` gắn trực tiếp với collection instance nên thường ít lặp logic hơn.

### Dùng try cho trường hợp truy cập có thể phát sinh lỗi

`try` có thể trả về giá trị dự phòng nếu biểu thức truy cập gặp lỗi động:

```hcl
output "monitoring_instance_id" {
  value = try(aws_instance.monitoring[0].id, null)
}
```

Ví dụ này trả `null` khi không có phần tử `[0]`. `try` hữu ích khi xử lý cấu trúc đầu vào không đồng nhất hoặc khóa có thể vắng mặt. Với resource có `count` và mục tiêu là lấy giá trị duy nhất hoặc `null`, `one(resource[*].attribute)` thường diễn đạt ý định rõ hơn.

`try` không phải cơ chế bỏ qua mọi lỗi Terraform. Nó xử lý lỗi phát sinh trong quá trình đánh giá biểu thức; lỗi tham chiếu tĩnh như tên resource không tồn tại vẫn cần sửa trong cấu hình.

## 3. Sơ đồ quyết định và kết quả output

Luồng đơn giản của một resource tùy chọn dùng `count`:

```mermaid
flowchart TD
  A[Đọc biến enable_monitoring] --> B{Có bật không?}
  B -->|Có| C[count = 1]
  B -->|Không| D[count = 0]
  C --> E[Tạo instance]
  D --> F[Không có instance]
  E --> G[one(splat) trả ID]
  F --> H[one(splat) trả null]
```

Điểm quan trọng là output phải phù hợp với số instance thực tế. Nếu tài nguyên có thể có nhiều instance, hãy trả về danh sách ID thay vì dùng `one`:

```hcl
output "monitoring_instance_ids" {
  description = "Danh sách ID các máy chủ giám sát"
  value       = aws_instance.monitoring[*].id
}
```

Khi không có instance, output danh sách trả về danh sách rỗng. Đây là hợp đồng khác với output đơn trả về `null`; hãy chọn kiểu kết quả phù hợp với cách module gọi sẽ sử dụng dữ liệu.

## 4. Dùng for_each khi cần định danh instance ổn định

`for_each` tạo một instance cho mỗi phần tử trong map hoặc set(string). Mỗi instance được định danh bằng key thay vì chỉ số:

```hcl
variable "create_optional_services" {
  description = "Tập tên các dịch vụ tùy chọn cần tạo"
  type        = set(string)
  default     = []
}

resource "aws_cloudwatch_log_group" "service" {
  for_each = var.create_optional_services

  name              = "/services/${each.key}"
  retention_in_days = 30
}
```

Nếu set rỗng, Terraform không tạo log group nào. Nếu set chứa `api` và `worker`, Terraform tạo hai instance với địa chỉ:

- `aws_cloudwatch_log_group.service["api"]`
- `aws_cloudwatch_log_group.service["worker"]`

`each.key` là khóa hoặc phần tử định danh; `each.value` là giá trị tương ứng khi dùng map. Với set(string), key và value là cùng một chuỗi.

`for_each` phù hợp khi mỗi instance có danh tính riêng, chẳng hạn tên dịch vụ, subnet, nhóm quyền hoặc cấu hình theo môi trường. Key ổn định giúp Terraform theo dõi đúng instance khi tập phần tử thay đổi.

## 5. Tạo hoặc bỏ toàn bộ nhóm tài nguyên bằng điều kiện

Để bật/tắt một nhóm tài nguyên dùng `for_each`, có thể trả về map hoặc set rỗng khi điều kiện tắt:

```hcl
variable "enable_audit" {
  description = "Có tạo log group audit hay không"
  type        = bool
  default     = false
}

locals {
  audit_keys = var.enable_audit ? toset(["audit"]) : toset([])
}

resource "aws_cloudwatch_log_group" "audit" {
  for_each = local.audit_keys

  name              = "/platform/${each.key}"
  retention_in_days = 90
}
```

Khi `enable_audit` là `true`, collection có key `audit` và một log group được tạo. Khi biến là `false`, collection rỗng và không có instance. Cách này giữ địa chỉ instance ổn định theo key, không phụ thuộc vị trí phần tử trong danh sách.

Với nhiều cấu hình khác nhau, dùng map để mỗi key gắn với một object cấu hình:

```hcl
variable "enable_optional_endpoints" {
  type    = bool
  default = false
}

locals {
  optional_endpoints = var.enable_optional_endpoints ? {
    internal = {
      path        = "/internal"
      description = "Endpoint nội bộ"
    }
    health = {
      path        = "/health"
      description = "Endpoint kiểm tra tình trạng"
    }
  } : {}
}

resource "example_endpoint" "optional" {
  for_each = local.optional_endpoints

  name        = each.key
  path        = each.value.path
  description = each.value.description
}
```

Các resource `example_endpoint` là ví dụ tổng quát; trong module thật, thay bằng resource do provider đang dùng cung cấp. Khi điều kiện tắt, map rỗng nên không có endpoint nào được tạo. Khi bật, mỗi key là một địa chỉ ổn định và mỗi value chứa cấu hình tương ứng.

## 6. Chọn count hay for_each?

Hai meta-argument đều có thể tạo tài nguyên có điều kiện, nhưng phù hợp với cách định danh khác nhau:

| Tiêu chí | `count` | `for_each` |
| --- | --- | --- |
| Định danh instance | Chỉ số `[0]`, `[1]`, ... | Key của map hoặc phần tử của set(string) |
| Trường hợp phù hợp | Một resource tùy chọn hoặc nhiều instance tương đương | Tập tài nguyên có danh tính hoặc cấu hình riêng |
| Truy cập | `resource.name[0]` hoặc splat `[*]` | `resource.name["key"]` |
| Khi bỏ một phần tử | Các chỉ số phía sau có thể thay đổi theo danh sách | Các key còn lại giữ danh tính |
| Output nhiều instance | Danh sách qua splat | Map qua biểu thức `for` |

Quy tắc thực hành:

- Chọn `count = condition ? 1 : 0` cho một resource đơn lẻ chỉ có trạng thái bật/tắt.
- Chọn `for_each` khi các instance có tên hoặc key riêng, hoặc cần cấu hình theo từng phần tử.
- Không dùng cả `count` và `for_each` trong cùng một resource hoặc module block.
- Tránh dùng `count` cho danh sách có phần tử thường xuyên thêm/xóa ở giữa nếu danh tính instance cần ổn định.

## 7. Xử lý output của resource dùng for_each

Resource dùng `for_each` được biểu diễn như một map các instance. Có thể công bố toàn bộ kết quả dưới dạng map bằng biểu thức `for`:

```hcl
output "service_log_group_names" {
  description = "Tên log group theo từng dịch vụ"
  value = {
    for key, log_group in aws_cloudwatch_log_group.service :
    key => log_group.name
  }
}
```

Nếu không có instance, biểu thức `for` trên map rỗng trả về map rỗng. Đây thường là lựa chọn tốt khi người gọi cần xử lý toàn bộ tập tài nguyên và muốn phân biệt rõ "không có phần tử" với "không có một giá trị đơn".

Nếu module chỉ quan tâm một key cụ thể có thể không tồn tại, dùng `try` để trả `null`:

```hcl
output "audit_log_group_name" {
  description = "Tên log group audit; null nếu không bật audit"
  value       = try(aws_cloudwatch_log_group.audit["audit"].name, null)
}
```

Chỉ truy cập key `audit` khi nó tồn tại. Nếu key không có, `try` trả về `null`. Khi cần kiểm tra một key tùy chọn từ map đầu vào, hãy dùng đúng key nghiệp vụ thay vì lấy phần tử đầu tiên theo vị trí.

## 8. Xử lý output khi module có count hoặc for_each

Module block cũng hỗ trợ `count` và `for_each`. Vì vậy, output của module có thể trở thành collection instance thay vì một object đơn.

Ví dụ module tùy chọn dùng `count`:

```hcl
module "monitoring" {
  source = "./modules/monitoring"
  count  = var.enable_monitoring ? 1 : 0

  environment = var.environment
}

output "monitoring_endpoint" {
  description = "Endpoint monitoring; null nếu module không được tạo"
  value       = one(module.monitoring[*].endpoint)
}
```

Khi `count` bằng `0`, splat trả danh sách rỗng và `one` trả `null`. Khi `count` bằng `1`, `one` trả output `endpoint` của module instance duy nhất.

Với module dùng `for_each`, có thể công bố map output:

```hcl
module "service" {
  source   = "./modules/service"
  for_each = var.services

  service_name = each.key
  config       = each.value
}

output "service_endpoints" {
  value = {
    for name, service_module in module.service :
    name => service_module.endpoint
  }
}
```

Output `service_endpoints` giữ key của từng module instance. Khi map đầu vào rỗng, kết quả cũng là map rỗng.

## 9. Điều kiện tạo tài nguyên phải biết được khi lập kế hoạch

Terraform cần biết số lượng instance hoặc tập key của `count`/`for_each` trong giai đoạn plan để xây dựng đồ thị. Vì vậy, điều kiện bật/tắt và các key phải được xác định trước khi Terraform thực hiện các thao tác tạo resource.

Ví dụ có thể dùng biến đầu vào:

```hcl
variable "create_database" {
  type    = bool
  default = true
}

resource "aws_db_instance" "application" {
  count = var.create_database ? 1 : 0

  # Các thuộc tính cấu hình database được khai báo tại đây.
}
```

Ngược lại, nếu `count` phụ thuộc vào một thuộc tính chỉ được biết sau khi tạo resource khác, Terraform có thể không xác định được số instance trong plan và báo lỗi. Với `for_each`, các key của map hoặc các phần tử của set phải biết trước; giá trị cấu hình đi kèm có thể có một số thuộc tính chưa biết cho đến apply.

Thiết kế đầu vào sao cho quyết định tạo hay không tạo tài nguyên đến từ biến, cấu hình môi trường hoặc dữ liệu đã biết trong plan. Không dùng output chỉ có sau apply để quyết định số instance trong cùng đồ thị triển khai.

## 10. Biểu thức điều kiện và kiểu dữ liệu của hai nhánh

Khai báo biến đầu vào cho ví dụ:

```hcl
variable "use_large_instance" {
  type    = bool
  default = false
}
```

Biểu thức điều kiện có dạng `condition ? true_value : false_value`. Hai nhánh phải có kiểu tương thích để Terraform xác định kiểu kết quả. Khi trả về giá trị tùy chọn, `null` thường được dùng để thể hiện không có kết quả:

```hcl
locals {
  selected_instance_type = var.use_large_instance ? "m6i.large" : null
}
```

Nếu biểu thức được dùng trong thuộc tính resource, hãy kiểm tra provider có chấp nhận `null` và có quy tắc mặc định phù hợp hay không. `null` không giống chuỗi rỗng, số `0` hay boolean `false`; nó biểu thị không cung cấp giá trị cho thuộc tính hoặc output đó.

Không nên dùng một nhánh trả về chuỗi và nhánh còn lại trả về một object có cấu trúc không tương thích rồi kỳ vọng Terraform tự chọn kiểu theo nhánh chạy. Hãy làm rõ kiểu dữ liệu đầu ra, hoặc tách biểu thức thành các local có kiểu nhất quán.

## 11. Output null, collection rỗng và giá trị mặc định

Khi resource không tồn tại, có ba kiểu hợp đồng output thường gặp:

| Kiểu output | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `null` | Không có một giá trị đơn | ID resource tùy chọn chưa được tạo |
| Collection rỗng | Không có instance trong tập kết quả | Danh sách ID hoặc map endpoint rỗng |
| Giá trị mặc định | Người gọi luôn nhận một giá trị thay thế | Chuỗi mô tả mặc định hoặc cổng mặc định |

Hãy chọn theo ý nghĩa dữ liệu. Không nên trả chuỗi `"none"` để thay cho `null` nếu output được dùng như ID hoặc ARN, vì chuỗi đó vẫn là một giá trị và có thể bị truyền nhầm vào resource khác.

Ví dụ output rõ ràng:

```hcl
output "optional_bucket_arn" {
  description = "ARN bucket; null nếu không tạo bucket"
  value       = one(aws_s3_bucket.optional[*].arn)
}

output "worker_instance_ids" {
  description = "Danh sách ID worker, có thể rỗng"
  value       = aws_instance.worker[*].id
}
```

Output đơn và output collection có hợp đồng khác nhau. Mô tả output nên nói rõ trường hợp không có tài nguyên để module gọi không phải đoán.

## 12. Kết hợp điều kiện với validation và precondition

Điều kiện tạo resource thường dựa trên input variable. Nên kiểm tra đầu vào để tránh cấu hình mâu thuẫn, ví dụ yêu cầu bật monitoring nhưng chưa cung cấp subnet hoặc AMI hợp lệ.

Ví dụ validation cho biến:

```hcl
variable "ami_id" {
  type = string

  validation {
    condition     = length(trimspace(var.ami_id)) > 0
    error_message = "ami_id không được để trống."
  }
}
```

Nếu một giá trị chỉ bắt buộc khi bật tính năng, có thể kiểm tra điều kiện kết hợp trong validation của biến phù hợp hoặc dùng precondition ở resource/module. Ví dụ:

```hcl
variable "monitoring_subnet_id" {
  type    = string
  default = null
}

resource "aws_instance" "monitoring" {
  count = var.enable_monitoring ? 1 : 0

  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.monitoring_subnet_id

  lifecycle {
    precondition {
      condition     = !var.enable_monitoring || var.monitoring_subnet_id != null
      error_message = "Cần subnet ID khi bật monitoring."
    }
  }
}
```

Validation và precondition giúp phát hiện đầu vào không đáp ứng hợp đồng sớm hơn. Chúng không thay thế điều kiện `count` hoặc `for_each`; chúng kiểm tra tính hợp lệ của cấu hình đã chọn. Trong module thực tế, hãy bảo đảm mọi biến được tham chiếu đều được khai báo và có type constraint phù hợp.

## 13. Những lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Invalid index khi output | Resource có `count = 0` nhưng vẫn truy cập `[0]` | Dùng `one(resource[*].attribute)`, điều kiện hoặc `try` |
| Không truy cập được resource bằng `.id` | Resource dùng `count` hoặc `for_each` nên là collection | Dùng `[index]`, `["key"]`, splat hoặc biểu thức `for` |
| Instance bị thay thế ngoài dự kiến | Dùng `count` cho danh sách mà phần tử thường xuyên bị xóa/thêm ở giữa | Chuyển sang `for_each` với key ổn định |
| Invalid count argument | Giá trị count chưa biết trong giai đoạn plan | Dùng input hoặc giá trị đã biết khi plan |
| for_each không xác định được key | Key hoặc phần tử set phụ thuộc vào giá trị chỉ có sau apply | Tạo key từ dữ liệu đã biết trước plan |
| Output trả chuỗi không mong muốn | Dùng `"none"` hoặc `""` thay cho trạng thái không có giá trị | Chọn `null` hoặc collection rỗng theo hợp đồng |
| `one` báo lỗi | Collection có nhiều hơn một phần tử | Dùng output danh sách/map hoặc bảo đảm tối đa một instance |

Khi gặp lỗi, hãy kiểm tra `count`/`for_each` thực tế, kiểu collection của resource, key hoặc index đang truy cập và hợp đồng output. Không nên chỉ bọc mọi biểu thức trong `try` vì điều đó có thể che khuất lỗi thiết kế.

## 14. Quy trình thiết kế tài nguyên tùy chọn

Khi xây dựng module có resource bật/tắt theo môi trường, có thể làm theo trình tự:

1. Xác định tài nguyên là một instance tùy chọn hay một tập instance có danh tính riêng.
2. Chọn `count` cho trường hợp đơn giản bật/tắt; chọn `for_each` cho map hoặc set có key ổn định.
3. Bảo đảm điều kiện và key có thể xác định trong giai đoạn plan.
4. Thiết kế output trả `null`, collection rỗng hoặc giá trị mặc định theo ý nghĩa dữ liệu.
5. Dùng `one` cho collection tối đa một phần tử; dùng splat hoặc biểu thức `for` cho nhiều instance.
6. Kiểm tra input bằng validation hoặc precondition khi có điều kiện phụ thuộc lẫn nhau.
7. Chạy `terraform fmt -check`, `terraform validate` và `terraform plan` với cả trạng thái bật và tắt.
8. Đọc plan để xác nhận khi tắt tính năng, Terraform chỉ đề xuất xóa đúng tài nguyên liên quan và không ảnh hưởng tài nguyên khác.

Ví dụ kiểm tra:

```bash
terraform fmt -check
terraform validate
terraform plan -var="enable_monitoring=true"
terraform plan -var="enable_monitoring=false"
```

Các lệnh plan cần có đầy đủ biến bắt buộc khác của module và môi trường thử nghiệm phù hợp. Không chạy apply chỉ để xác minh nhánh điều kiện nếu chưa có yêu cầu triển khai và phê duyệt tương ứng.

## 15. Những nhầm lẫn thường gặp

**"Resource có `count = 0` vẫn tồn tại để tham chiếu `[0]`."** Không đúng. Khi count bằng không, collection instance rỗng và không có phần tử ở chỉ số 0.

**"Dùng `try` là đủ để xử lý mọi output tùy chọn."** Không đúng. `try` chỉ xử lý lỗi đánh giá phù hợp; với resource `count` tối đa một instance, `one(splat)` thể hiện ý định rõ hơn.

**"`count` và `for_each` có thể dùng cùng nhau trong một block."** Không đúng. Mỗi resource hoặc module block chỉ chọn một cơ chế tạo instance.

**"`for_each` luôn tương đương `count`."** Không đúng. `for_each` định danh instance bằng key, còn `count` dùng chỉ số; điều này ảnh hưởng đến cách Terraform theo dõi instance khi tập đầu vào thay đổi.

**"Output rỗng và output null có cùng ý nghĩa."** Không đúng. `null` biểu thị không có một giá trị đơn; collection rỗng biểu thị tập kết quả hiện không có phần tử.

**"Có thể quyết định count bằng một ID chỉ xuất hiện sau apply."** Không đúng. Terraform cần biết số instance trong plan để xây dựng đồ thị.

**"depends_on có thể thay thế điều kiện tạo resource."** Không đúng. `depends_on` điều khiển thứ tự; `count` và `for_each` quyết định số instance và tập instance.

## 16. Tự kiểm tra mức độ hiểu bài

1. Khi nào nên dùng `count = condition ? 1 : 0` để tạo resource tùy chọn?
2. Vì sao tham chiếu `resource.example[0].id` có thể gây lỗi khi `count = 0`?
3. `one(resource.example[*].id)` trả kết quả gì khi collection rỗng, có một phần tử hoặc có nhiều phần tử?
4. Vì sao `for_each` phù hợp hơn `count` khi mỗi tài nguyên có một key ổn định?
5. Làm thế nào để công bố map output cho resource dùng `for_each`?
6. Vì sao key của `for_each` phải biết trong giai đoạn plan?
7. Nên chọn `null` hay collection rỗng cho output khi resource không tồn tại? Hãy giải thích theo hợp đồng module.
8. Phân biệt vai trò của `count`, `for_each`, validation và `depends_on`.

Khi trả lời được các câu hỏi này, người học có thể tạo resource và module theo điều kiện, chọn đúng cơ chế định danh instance, thiết kế output an toàn khi không có tài nguyên và dự đoán được thay đổi mà Terraform sẽ đề xuất trong plan.
