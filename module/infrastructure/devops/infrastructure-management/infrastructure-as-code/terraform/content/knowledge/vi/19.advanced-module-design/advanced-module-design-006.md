# Sử dụng count, for_each và depends_on khi gọi module

Terraform module có thể được gọi một lần hoặc tạo thành nhiều instance theo điều kiện và dữ liệu đầu vào. `count` tạo các instance được đánh số; `for_each` tạo instance theo khóa ổn định từ map hoặc set(string). Khi các module có quan hệ phụ thuộc mà Terraform không thể suy ra từ những tham chiếu đầu vào, `depends_on` cho phép khai báo thứ tự thực hiện rõ ràng.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, thiết kế module nâng cao cần giữ identity của từng instance ổn định và thể hiện đúng dependency graph. Bài học này trình bày cách dùng `count`, `for_each` và `depends_on` trong module block, cách truy cập output, giới hạn plan-time và cách chuyển đổi địa chỉ state khi thay đổi chiến lược tạo instance.

## Mục tiêu

Sau bài học, người học có thể:

- Dùng `count` để tạo số lượng module instance theo điều kiện hoặc số lượng đầu vào.
- Dùng `for_each` để tạo module instance theo map hoặc set(string) có khóa ổn định.
- Phân biệt địa chỉ và kiểu dữ liệu output khi module dùng `count` hoặc `for_each`.
- Xác định điều kiện phải biết tại plan time.
- Phân biệt dependency ngầm qua tham chiếu với dependency tường minh bằng `depends_on`.
- Đánh giá ảnh hưởng của dependency rộng tới data source và plan.
- Chuyển module từ `count` sang `for_each` bằng `moved` block khi identity không đổi.

## 1. Module instance và địa chỉ trong state

Một module block không có `count` hoặc `for_each` tạo một module instance. Ví dụ:

```hcl
module "network" {
  source     = "./modules/network"
  name       = "orders-dev"
  cidr_block = "10.20.0.0/16"
}
```

Địa chỉ module là `module.network`. Resource bên trong module có địa chỉ đầy đủ, ví dụ `module.network.aws_vpc.this`.

Khi thêm `count` hoặc `for_each`, Terraform tạo nhiều instance độc lập. Phần chỉ số hoặc khóa được thêm vào địa chỉ:

```text
module.network[0]
module.network[1]
module.network["dev"]
module.network["prod"]
```

Địa chỉ này được lưu trong state và xác định identity của module instance. Thay đổi cách đánh số hoặc khóa có thể khiến Terraform xem instance cũ và mới là hai địa chỉ khác nhau, dẫn tới kế hoạch tạo/xóa nếu không có chỉ dẫn di chuyển state.

## 2. Dùng count khi số lượng module instance được xác định bằng số

`count` nhận một số nguyên không âm và tạo một instance cho mỗi chỉ số từ `0` đến `count - 1`. Trong module block, có thể dùng `count.index` để truyền dữ liệu khác nhau cho từng instance.

Ví dụ tạo ba môi trường sandbox:

```hcl
variable "sandbox_count" {
  type    = number
  default = 3
}

module "sandbox" {
  count  = var.sandbox_count
  source = "./modules/environment"

  environment_name = "sandbox-${count.index + 1}"
  cidr_block       = "10.${count.index + 20}.0.0/16"
}
```

Với `sandbox_count = 3`, Terraform tạo:

```text
module.sandbox[0]
module.sandbox[1]
module.sandbox[2]
```

`count.index` bắt đầu từ `0`. Có thể dùng `count` khi số lượng instance là yếu tố chính, chẳng hạn tạo một số worker giống nhau hoặc bật/tắt một module tùy biến boolean.

### count để bật hoặc tắt một module

Một mẫu phổ biến là dùng biểu thức điều kiện để tạo không hoặc một instance:

```hcl
variable "enable_monitoring" {
  type    = bool
  default = true
}

module "monitoring" {
  count  = var.enable_monitoring ? 1 : 0
  source = "./modules/monitoring"

  service_name = "orders-api"
}
```

Khi `enable_monitoring = true`, địa chỉ là `module.monitoring[0]`. Khi giá trị là `false`, module không có instance. Vì module có `count`, output của nó được truy cập theo dạng collection, kể cả khi chỉ có tối đa một instance.

### Hạn chế của count với danh sách có thể thay đổi

`count` gắn identity với vị trí số nguyên. Nếu danh sách đầu vào thay đổi thứ tự hoặc xóa một phần tử ở giữa, các chỉ số phía sau có thể đại diện cho đối tượng khác.

Ví dụ ban đầu:

```hcl
variable "services" {
  type    = list(string)
  default = ["api", "worker", "scheduler"]
}

module "service" {
  count  = length(var.services)
  source = "./modules/service"

  name = var.services[count.index]
}
```

Địa chỉ tương ứng:

```text
module.service[0]  # api
module.service[1]  # worker
module.service[2]  # scheduler
```

Nếu xóa `worker` khỏi list, `scheduler` chuyển từ index `2` về index `1`. Terraform có thể đề xuất cập nhật hoặc thay thế instance tại địa chỉ đó vì input gắn với địa chỉ đã thay đổi. Với các đối tượng có tên và vòng đời độc lập, `for_each` thường biểu đạt identity tốt hơn.

## 3. Dùng for_each để tạo module theo khóa ổn định

`for_each` nhận map hoặc set(string). Terraform tạo một instance cho mỗi khóa map hoặc mỗi phần tử string trong set. Khóa được dùng trong địa chỉ state, giúp instance giữ identity khi thứ tự dữ liệu thay đổi.

Ví dụ map cấu hình từng môi trường:

```hcl
variable "environments" {
  type = map(object({
    cidr_block = string
    region     = string
  }))

  default = {
    dev = {
      cidr_block = "10.20.0.0/16"
      region     = "ap-southeast-1"
    }
    prod = {
      cidr_block = "10.40.0.0/16"
      region     = "ap-southeast-1"
    }
  }
}

module "network" {
  for_each = var.environments
  source   = "./modules/network"

  name       = each.key
  cidr_block = each.value.cidr_block
  region     = each.value.region
}
```

Terraform tạo:

```text
module.network["dev"]
module.network["prod"]
```

Trong module block:

- `each.key` là khóa map, ví dụ `dev` hoặc `prod`.
- `each.value` là object cấu hình tương ứng với khóa.
- Khóa trở thành identity của instance; thay đổi CIDR hoặc region không tự đổi khóa.

Với set(string), `each.key` và `each.value` đều là chuỗi của phần tử set. Set phù hợp khi chính chuỗi đó là định danh, còn map phù hợp khi mỗi instance có nhiều thuộc tính cấu hình.

## 4. Chọn giữa count và for_each

| Tiêu chí | `count` | `for_each` |
| --- | --- | --- |
| Đầu vào | Số nguyên không âm | Map hoặc set(string) |
| Identity | Chỉ số số nguyên | Khóa map hoặc phần tử string |
| Giá trị trong block | `count.index` | `each.key`, `each.value` |
| Truy cập module instance | `module.example[0]` | `module.example["key"]` |
| Output collection | List/tuple theo index | Map theo key |
| Phù hợp | Số lượng instance đơn giản hoặc điều kiện 0/1 | Đối tượng có tên và cấu hình riêng, cần identity ổn định |
| Rủi ro thường gặp | Thay đổi thứ tự list làm dịch chuyển index | Đổi khóa làm thay đổi địa chỉ instance |

Chọn `count` khi số lượng là thông tin quan trọng và các instance có thể hoán đổi theo vị trí mà không gây nhầm identity. Chọn `for_each` khi mỗi module instance đại diện cho một đối tượng có tên, môi trường hoặc mã định danh ổn định.

Không khai báo `count` và `for_each` cùng lúc trong một module block. Hãy chọn một chiến lược identity cho mỗi block.

## 5. Điều kiện phải biết tại thời điểm plan

Terraform cần xác định số lượng và địa chỉ module instance trước khi thực hiện các thao tác tạo resource.

Với `count`, biểu thức tính số lượng phải biết được tại thời điểm plan. Ví dụ `length(var.environments)` có thể biết nếu biến đầu vào đã có giá trị; số lượng lấy từ một ID chỉ được tạo khi apply thì không thể dùng để xác định trước instance.

Với `for_each`, tập khóa phải biết tại plan time. Với map, giá trị của một số thuộc tính trong `each.value` có thể chưa biết, miễn là khóa đã biết và Terraform có thể xác định các instance. Với set(string), từng chuỗi đồng thời là khóa nên tất cả giá trị phải biết trước.

Ví dụ thiết kế phù hợp:

```hcl
locals {
  services = {
    api = {
      name = "orders-api"
      # Một thuộc tính có thể tham chiếu output chưa biết từ resource khác.
    }
  }
}

module "service" {
  for_each = local.services
  source   = "./modules/service"

  name = each.value.name
}
```

Khóa `api` đã biết, vì vậy Terraform xác định được địa chỉ `module.service["api"]`. Nếu một thuộc tính khác trong object tham chiếu resource đang tạo, giá trị đó có thể được hoàn thiện sau khi dependency sẵn sàng.

Không dùng secret, giá trị nhạy cảm hoặc hàm không thuần như `uuid()` hay `timestamp()` để tạo khóa `for_each`. Địa chỉ instance có thể xuất hiện trong plan, state và log, đồng thời phải ổn định giữa các lần chạy.

## 6. Đọc output của module dùng count

Khi module dùng `count`, Terraform biểu diễn kết quả của module như một collection theo index. Có thể truy cập một instance bằng index hoặc dùng splat để lấy output của tất cả instance.

Ví dụ:

```hcl
module "service" {
  count  = 2
  source = "./modules/service"

  name = "service-${count.index}"
}

output "service_endpoints" {
  value = module.service[*].endpoint
}
```

`module.service[*].endpoint` trả về danh sách endpoint theo thứ tự index. Có thể truy cập `module.service[0].endpoint` nếu cần một instance cụ thể và chắc chắn instance đó tồn tại.

Với module bật/tắt bằng count 0/1, dùng `one()` để lấy output hoặc trả về null khi không có instance:

```hcl
output "monitoring_endpoint" {
  value = one(module.monitoring[*].endpoint)
}
```

`one()` phù hợp khi collection có không quá một phần tử. Nếu có nhiều hơn một phần tử, hàm báo lỗi thay vì tự chọn một giá trị.

## 7. Đọc output của module dùng for_each

Module dùng `for_each` được truy cập như một map theo khóa. Có thể lấy output của một instance theo key hoặc dùng `for` expression để tạo map output.

```hcl
module "network" {
  for_each = var.environments
  source   = "./modules/network"

  name       = each.key
  cidr_block = each.value.cidr_block
}

output "network_ids" {
  value = {
    for name, network in module.network : name => network.network_id
  }
}
```

Kết quả output có dạng map:

```hcl
{
  dev  = "vpc-..."
  prod = "vpc-..."
}
```

Truy cập riêng `module.network["prod"].network_id` khi cần một môi trường cụ thể. Không dùng splat như với count để kỳ vọng một list theo index; `for_each` giữ khóa để caller có thể tra cứu theo identity.

## 8. Dependency ngầm qua input module

Terraform tự suy ra dependency khi một resource hoặc module sử dụng giá trị tham chiếu tới resource/module khác. Đây là implicit dependency và thường là cách thể hiện tốt nhất vì dependency gắn với dữ liệu thực sự được sử dụng.

Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"
}

module "application" {
  source = "./modules/application"

  vpc_id = aws_vpc.main.id
}
```

Module application nhận `vpc_id` từ `aws_vpc.main.id`. Terraform biết module cần giá trị này nên sẽ tạo dependency và bảo đảm VPC được xử lý trước khi module cần ID đó.

Một ví dụ khác là module con nhận subnet ID từ module mạng:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source    = "./modules/application"
  subnet_id = module.network.private_subnet_id
}
```

Tham chiếu output tạo dependency từ module application tới module network. Trong trường hợp này, không cần thêm `depends_on = [module.network]` vì dependency đã được thể hiện qua input.

## 9. Khi nào cần depends_on?

`depends_on` khai báo dependency tường minh khi có quan hệ cần thứ tự nhưng không thể hiện qua một tham chiếu dữ liệu trực tiếp. Nó thường cần thiết khi một module phụ thuộc vào một thao tác hoặc cấu hình bên ngoài mà input variables không thể biểu đạt.

Ví dụ, module application nhận role ARN, nhưng cũng cần policy attachment hoàn tất trước khi khởi tạo các resource bên trong:

Giả sử data source tạo assume-role policy và resource `aws_iam_policy.application` đã được khai báo ở phần cấu hình khác.

```hcl
resource "aws_iam_role" "application" {
  name               = "orders-api-role"
  assume_role_policy = data.aws_iam_policy_document.assume.json
}

resource "aws_iam_role_policy_attachment" "application" {
  role       = aws_iam_role.application.name
  policy_arn = aws_iam_policy.application.arn
}

module "application" {
  source = "./modules/application"

  role_arn = aws_iam_role.application.arn

  depends_on = [
    aws_iam_role_policy_attachment.application
  ]
}
```

Tham chiếu `role_arn` tạo dependency ngầm tới role. `depends_on` bổ sung dependency tới policy attachment, vì module cần quyền đã được gắn trước khi các thao tác bên trong bắt đầu.

Lưu ý: `depends_on` chỉ điều phối thứ tự trong dependency graph của Terraform. Nó không bảo đảm dịch vụ IAM đã lan truyền quyền tới mọi API hoặc mọi region ngay lập tức. Nếu nền tảng có độ trễ eventual consistency, module/provider vẫn cần retry hoặc cơ chế kiểm tra readiness phù hợp.

## 10. Cú pháp depends_on trong module block

`depends_on` nhận một danh sách tham chiếu tĩnh tới resource hoặc module cần hoàn thành trước khi module hiện tại được xử lý.

Ví dụ phụ thuộc vào module khác:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  depends_on = [
    module.network
  ]
}
```

Ví dụ phụ thuộc vào nhiều resource:

```hcl
module "application" {
  source = "./modules/application"

  depends_on = [
    aws_iam_role_policy_attachment.application,
    aws_security_group_rule.application_ingress
  ]
}
```

Các tham chiếu trong `depends_on` cần xác định được trong cấu hình. Không truyền tên resource dưới dạng chuỗi và không tạo danh sách dependency bằng biểu thức runtime tùy ý. Hãy khai báo các địa chỉ cụ thể để Terraform xây dựng dependency graph trước khi thực hiện plan/apply.

## 11. Vì sao không nên lạm dụng depends_on?

Dependency tường minh ở cấp module có phạm vi rộng. Khi một module block phụ thuộc vào resource hoặc module khác, Terraform xem các đối tượng bên trong module đó phụ thuộc vào dependency được khai báo. Điều này có thể làm graph bảo thủ hơn mức cần thiết.

Hệ quả có thể gồm:

- Nhiều resource bên trong module phải chờ dù chỉ một phần nhỏ thực sự cần dependency.
- Data source bên trong module có thể bị trì hoãn đọc tới apply.
- Một số giá trị trong plan trở thành `known after apply` vì Terraform không thể đọc sớm.
- Ít thao tác có thể chạy song song hơn, làm thời gian triển khai tăng.
- Dependency graph khó hiểu và khó chẩn đoán khi có nhiều module phụ thuộc vòng quanh nhau.

Ưu tiên truyền output cần thiết qua input variables để Terraform tự suy ra dependency. Chỉ dùng `depends_on` cho quan hệ ẩn mà không thể thể hiện bằng tham chiếu dữ liệu.

Ví dụ nên dùng tham chiếu input:

```hcl
module "application" {
  source    = "./modules/application"
  subnet_id = module.network.private_subnet_id
}
```

Thay vì thêm `depends_on` rộng khi input đã tạo dependency, hãy để tham chiếu thể hiện chính xác module cần giá trị nào từ module khác.

## 12. Dependency graph và thứ tự thực hiện

Terraform xây dựng graph từ tham chiếu giữa resource, module, data source và các dependency tường minh. Graph mô tả quan hệ trước/sau, không phải một danh sách thực thi cố định duy nhất. Những node độc lập có thể được xử lý song song trong giới hạn `-parallelism`.

Ví dụ quan hệ:

```mermaid
flowchart TD
    A[aws_vpc.main] --> B[module.network]
    B --> C[module.application]
    D[aws_iam_policy_attachment.application] --> C
    C --> E[module.monitoring]
```

Trong graph trên:

- Module network cần VPC.
- Module application cần output của network và policy attachment.
- Module monitoring cần output từ application.
- Terraform có thể chạy các node độc lập song song nếu không có đường phụ thuộc giữa chúng.

Khi có vòng phụ thuộc, Terraform không thể xác định thứ tự thực hiện hợp lệ và sẽ báo lỗi cycle. Hãy xem lại thiết kế interface và ranh giới module thay vì thêm `depends_on` tùy tiện.

## 13. count và for_each kết hợp với depends_on

Một module block có thể dùng `count` hoặc `for_each` đồng thời với `depends_on`. `count` hoặc `for_each` quyết định số instance và identity; `depends_on` quyết định các dependency cần hoàn tất trước module.

Ví dụ:

```hcl
module "environment" {
  for_each = var.environments
  source   = "./modules/environment"

  name       = each.key
  cidr_block = each.value.cidr_block

  depends_on = [
    aws_iam_role_policy_attachment.environment
  ]
}
```

Mỗi environment có một module instance theo khóa. Tất cả các instance của module block có dependency được khai báo tới policy attachment. Nếu mỗi instance cần một dependency khác nhau, hãy xem lại cách mô hình hóa dữ liệu và module boundary; `depends_on` của block không được tính động riêng theo từng phần tử.

Không thể đặt cả `count` và `for_each` trong cùng module block. Nếu cần tạo các nhóm module khác nhau, có thể tách thành các module block riêng với source tĩnh và chiến lược instance phù hợp.

## 14. Thay đổi count sang for_each và di chuyển state

Giả sử module trước đây dùng `count`:

```hcl
module "service" {
  count  = length(var.service_names)
  source = "./modules/service"

  name = var.service_names[count.index]
}
```

State có các địa chỉ:

```text
module.service[0]
module.service[1]
```

Sau đó nhóm chuyển sang map và `for_each`:

```hcl
module "service" {
  for_each = var.services
  source   = "./modules/service"

  name = each.key
}
```

Nếu instance index `0` trước đây đúng là service `api`, có thể khai báo `moved` block trên phiên bản Terraform hỗ trợ:

```hcl
moved {
  from = module.service[0]
  to   = module.service["api"]
}
```

Tạo một moved block tương ứng cho mỗi instance cũ. Terraform sẽ chuyển địa chỉ module instance và các resource nằm bên trong sang địa chỉ mới nếu mapping hợp lệ.

Trước khi di chuyển:

1. Xác định chính xác instance cũ và identity mới tương ứng.
2. Kiểm tra state hiện tại và backup theo quy trình.
3. Viết map mới sao cho key phản ánh identity ổn định.
4. Thêm moved block cho từng địa chỉ cũ.
5. Chạy plan và xác nhận Terraform báo di chuyển state thay vì destroy/create ngoài dự kiến.
6. Kiểm tra output vì kiểu dữ liệu đã chuyển từ list sang map.

Không dùng moved block nếu đối tượng thực tế đã thay đổi identity hoặc cần được thay thế. Di chuyển state chỉ phù hợp khi resource cũ và mới là cùng một đối tượng được quản lý dưới địa chỉ khác.

## 15. Tránh dependency cycle khi thiết kế module

Dependency cycle xuất hiện khi một module hoặc resource cần một giá trị từ đối tượng khác, trong khi đối tượng kia lại cần một giá trị phụ thuộc ngược lại.

Ví dụ thiết kế có vấn đề:

- Module network cần output từ module application để tạo rule.
- Module application lại cần subnet output từ module network.

Khi hai module tham chiếu vòng nhau, Terraform không thể xây graph có thứ tự. Các cách xử lý:

- Tách phần cấu hình chung thành resource hoặc module nền tảng riêng.
- Đưa input/output cần thiết vào một module cha chịu trách nhiệm điều phối.
- Tách resource có vòng đời độc lập khỏi module đang tạo cycle.
- Thiết kế interface theo một chiều: module nền tảng tạo output, module ứng dụng tiêu thụ output.
- Tránh dùng `depends_on` để cố che giấu vòng phụ thuộc thật.

Một module tốt nên có hướng dependency rõ ràng. Hạ tầng nền tảng như network, identity và key management thường được tạo trước; workload và monitoring tiêu thụ output của chúng.

## 16. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Module output báo cần index | Module dùng `count` hoặc `for_each` nên output là collection | Dùng index cho count hoặc key cho for_each; cân nhắc splat/for expression. |
| Module không có instance khi tham chiếu `[0]` | `count` đang bằng `0` | Dùng điều kiện phù hợp hoặc `one(module.example[*].output)`. |
| Resource bị thay đổi sau khi xóa phần tử list | `count.index` gắn identity theo vị trí | Dùng map/set và `for_each` với khóa ổn định. |
| Terraform không xác định được số instance | count phụ thuộc giá trị chỉ biết khi apply | Đưa số lượng vào input biết trước plan time. |
| for_each báo key unknown | Khóa map/set phụ thuộc computed value | Dùng khóa ổn định từ input; giữ computed values trong each.value. |
| Plan có nhiều giá trị unknown sau khi thêm depends_on | Dependency module-level quá rộng hoặc trì hoãn data source | Ưu tiên implicit dependency qua input/output. |
| Dependency cycle | Các module/resource tham chiếu vòng nhau | Tách module, điều chỉnh interface và hướng dependency. |
| Module chạy trước khi policy attachment hoàn tất | Quan hệ phụ thuộc ẩn chưa được khai báo | Thêm depends_on chính xác nếu không thể biểu đạt qua input. |
| Chuyển count sang for_each gây replacement | Địa chỉ index và key khác nhau | Xác định mapping và dùng moved block khi identity không đổi. |
| Dùng count và for_each cùng một block | Hai meta-argument loại trừ nhau | Chọn một chiến lược instance cho mỗi module block. |

## 17. Quy trình review module có count, for_each và depends_on

Khi review module block, thực hiện các bước:

1. Xác định mỗi module instance đại diện cho đối tượng nào.
2. Chọn `count` nếu identity theo số lượng/index phù hợp; chọn `for_each` nếu cần khóa ổn định.
3. Kiểm tra giá trị count và tập khóa for_each đã biết ở plan time.
4. Xác nhận key không nhạy cảm, không sinh ngẫu nhiên và không đổi theo thứ tự dữ liệu.
5. Kiểm tra output được truy cập đúng kiểu list hoặc map.
6. Tìm các tham chiếu input/output để xác định implicit dependencies.
7. Chỉ thêm `depends_on` cho quan hệ ẩn và dùng danh sách tham chiếu hẹp nhất có thể.
8. Kiểm tra data source có bị trì hoãn tới apply và có làm plan kém xác định không.
9. Kiểm tra dependency graph có cycle hoặc thứ tự không cần thiết không.
10. Nếu đổi count/for_each, review state address và moved blocks.
11. Chạy plan trong môi trường phù hợp và kiểm tra create/update/destroy/replacement.

Các câu hỏi review quan trọng:

- Nếu thêm một đối tượng ở giữa danh sách, địa chỉ các instance hiện có có đổi không?
- Khi một key bị xóa, Terraform sẽ destroy đúng instance nào?
- Module output đang là list hay map và caller có xử lý đúng không?
- Dependency có thể thể hiện bằng một input reference không?
- `depends_on` có đang làm toàn bộ module chờ một resource không cần thiết không?
- Việc chuyển địa chỉ có giữ nguyên identity resource trong state không?

## 18. Bài thực hành

Tạo hai module lab dùng `terraform_data` để so sánh count, for_each và dependency. Không cần tài khoản cloud.

### Module con

Trong `modules/service/main.tf`:

```hcl
variable "name" {
  type = string
}

resource "terraform_data" "service" {
  input = {
    name = var.name
  }
}

output "service_id" {
  value = terraform_data.service.id
}
```

### Root module dùng count

```hcl
variable "service_names" {
  type    = list(string)
  default = ["api", "worker", "scheduler"]
}

module "service_count" {
  count  = length(var.service_names)
  source = "./modules/service"

  name = var.service_names[count.index]
}

output "count_service_ids" {
  value = module.service_count[*].service_id
}
```

### Root module dùng for_each

```hcl
variable "services" {
  type = map(string)
  default = {
    api       = "orders-api"
    worker    = "orders-worker"
    scheduler = "orders-scheduler"
  }
}

module "service_each" {
  for_each = var.services
  source   = "./modules/service"

  name = each.value
}

output "each_service_ids" {
  value = {
    for name, service in module.service_each : name => service.service_id
  }
}
```

Thực hiện:

1. Chạy `terraform init`, `terraform validate` và `terraform plan`.
2. Apply trong thư mục lab rồi dùng `terraform state list` để quan sát địa chỉ module instance.
3. Xóa phần tử `worker` khỏi list của count và quan sát thay đổi index.
4. Xóa khóa `worker` khỏi map của for_each và so sánh địa chỉ các instance còn lại.
5. Thay đổi thứ tự list nhưng giữ nguyên map key; ghi nhận cách identity được xác định.
6. Thử module count 0/1 và dùng `one(module.example[*].output)` để lấy output an toàn.
7. Thêm một resource prerequisite và khai báo `depends_on` trong module block; xem thứ tự graph và plan.
8. So sánh explicit dependency với trường hợp truyền output resource vào input module.
9. Mô tả cách dùng `moved` block khi chuyển module từ count sang for_each.
10. Dùng `terraform destroy` trong thư mục lab để dọn các resource thử nghiệm.

Trong báo cáo, lập bảng địa chỉ module instance trước/sau khi thay đổi đầu vào, giải thích output collection và chỉ ra dependency nào là implicit, dependency nào cần khai báo tường minh.

## Tự kiểm tra

- `count` và `for_each` khác nhau thế nào khi gọi module?
- Vì sao count phù hợp với số lượng nhưng có thể không phù hợp với list identity?
- Khóa của for_each ảnh hưởng tới địa chỉ state ra sao?
- Output của module dùng count và for_each có kiểu collection nào?
- Vì sao `one(module.example[*].output)` hữu ích với count 0/1?
- Khi nào Terraform tự suy ra dependency qua input module?
- `depends_on` cấp module có phạm vi ảnh hưởng như thế nào?
- Vì sao dependency rộng có thể làm data source bị đọc muộn và tăng số giá trị unknown?
- Làm thế nào để chuyển module từ count sang for_each mà giữ identity?
- Cần làm gì khi dependency graph có cycle?
