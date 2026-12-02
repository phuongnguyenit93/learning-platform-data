# Quy ước tên tài nguyên, biến, đầu ra và thành phần dùng chung

Mã Infrastructure as Code (IaC) thường được đọc và thay đổi bởi nhiều người trong suốt vòng đời của hạ tầng. Khi tên tài nguyên, biến, đầu ra và module không theo quy ước thống nhất, người đọc khó hiểu mục đích của cấu hình, dễ truyền nhầm dữ liệu và khó nhận ra tác động của một thay đổi. Quy ước đặt tên tốt giúp mã dễ tìm, dễ rà soát và có thể tái sử dụng giữa các môi trường.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, tổ chức mã nguồn cần hỗ trợ mô tả trạng thái mong muốn, quản lý phụ thuộc và state, kiểm tra kế hoạch thay đổi và tích hợp CI/CD an toàn. Bài viết dùng Terraform/HCL làm ví dụ cụ thể; khi dùng công cụ khác, hãy áp dụng cùng nguyên tắc nhưng tuân theo cú pháp và giới hạn tên của công cụ, provider hoặc nền tảng đích.

## 1. Nguyên tắc đặt tên

Một tên tốt nên cho biết **đối tượng là gì**, **vai trò của nó** và khi cần, **phạm vi mà nó thuộc về**. Tên cần nhất quán trong toàn bộ repository, dễ đọc trong code review, log, plan và thông báo pipeline.

Các nguyên tắc cơ bản:

1. **Rõ nghĩa:** dùng từ thể hiện chức năng hoặc vai trò, ví dụ `private_subnet`, `app_server`, `database_endpoint`.
2. **Nhất quán:** chọn một kiểu chữ và áp dụng cho cùng loại định danh trong toàn module.
3. **Ngắn vừa đủ:** tránh tên quá dài nhưng cũng không rút gọn đến mức chỉ người viết mới hiểu.
4. **Có ngữ cảnh:** khi một tên chỉ có ý nghĩa trong một phạm vi rộng hơn, thêm thành phần nhận diện như `app`, `network`, `logging` hoặc `production` ở đúng lớp.
5. **Ổn định:** tránh đổi tên định danh logic thường xuyên vì địa chỉ tài nguyên có thể gắn với state.
6. **Không chứa bí mật hoặc dữ liệu cá nhân:** tên tài nguyên có thể xuất hiện trong log, state, plan và giao diện quản trị.
7. **Tôn trọng giới hạn nền tảng:** tên hiển thị gửi lên cloud có thể có giới hạn độ dài, ký tự, tính duy nhất và quy tắc viết hoa riêng.

Không cần áp dụng một mẫu tên duy nhất cho mọi loại định danh. Tên biến, tên resource trong mã, tên module và tên tài nguyên vật lý trên cloud phục vụ những mục đích khác nhau.

## 2. Phân biệt tên logic và tên tài nguyên thực tế

Trong Terraform, một khai báo resource có dạng tổng quát:

```hcl
resource "<resource_type>" "<local_name>" {
  # arguments
}
```

- `resource_type` xác định loại tài nguyên do provider cung cấp.
- `local_name` là tên logic trong module, dùng để tham chiếu trong cấu hình và tạo thành một phần địa chỉ resource trong state.
- Thuộc tính như `name`, `display_name` hoặc `hostname` (tùy schema) có thể xác định tên vật lý mà nền tảng hiển thị hoặc yêu cầu.

Ví dụ:

```hcl
resource "example_network" "application" {
  name       = "acme-prod-app-network"
  cidr_block = "10.90.0.0/16"
}
```

Ở đây, `application` là tên logic trong mã; `acme-prod-app-network` là tên vật lý gửi đến provider qua thuộc tính `name`. Tên logic có thể ngắn và ổn định trong module, trong khi tên vật lý có thể chứa thông tin về tổ chức, môi trường hoặc vùng theo quy tắc của nền tảng.

Không nên mặc định tên logic phải trùng tên vật lý. Một resource có thể được tham chiếu bằng tên logic `application` dù tên vật lý thay đổi theo môi trường. Tách hai lớp tên giúp tái sử dụng module và giảm thay đổi địa chỉ trong state.

## 3. Quy ước tên resource và data source

Với Terraform, tên logic của resource và data source nên dùng `snake_case` (chữ thường, các từ ngăn cách bằng dấu gạch dưới). Chọn danh từ hoặc cụm danh từ mô tả vai trò của đối tượng.

Ví dụ:

```hcl
resource "example_network" "main" {
  name = "shared-network"
}

resource "example_subnet" "private_app" {
  name       = "private-app-subnet"
  network_id = example_network.main.id
}

resource "example_server" "api" {
  name      = "api-server"
  subnet_id = example_subnet.private_app.id
}

data "example_image" "approved_linux" {
  most_recent = true
}
```

Các tên `main`, `private_app`, `api` và `approved_linux` thể hiện vai trò trong module. Khi đọc tham chiếu như `example_subnet.private_app.id`, người đọc có thể hiểu ngay máy chủ đang dùng subnet nào.

### Chọn tên theo vai trò, không theo thứ tự khai báo

Tránh các tên như `resource1`, `resource2`, `server_new` hoặc `network_final`. Chúng không cho biết vai trò và nhanh chóng mất ý nghĩa khi cấu hình thay đổi.

| Tên khó hiểu | Tên dễ hiểu hơn | Lý do |
|---|---|---|
| `server1` | `api` hoặc `worker` | Nêu vai trò của máy chủ |
| `subnet2` | `private_app` | Nêu loại và mục đích subnet |
| `sg_new` | `application_ingress` | Nêu chức năng nhóm quy tắc |
| `image_latest` | `approved_linux` | Nêu ý nghĩa lựa chọn ảnh, không gắn với thời điểm |
| `resource_final` | `application_database` | Tránh tên tạm thời hoặc phụ thuộc lịch sử chỉnh sửa |

### Tên logic ổn định vì liên quan đến state

Địa chỉ resource trong Terraform được hình thành từ loại resource, tên logic và có thể gồm chỉ số `count` hoặc khóa `for_each`. Đổi tên logic có thể khiến Terraform xem địa chỉ cũ đã bị loại bỏ và địa chỉ mới là tài nguyên khác, từ đó đề xuất destroy/create nếu không có chỉ dẫn di chuyển state.

Nếu cần đổi tên resource, hãy xem xét cơ chế `moved` block hoặc lệnh di chuyển state phù hợp với phiên bản và quy trình của nhóm. Không đổi tên hàng loạt chỉ để làm đẹp code khi chưa đánh giá tác động lên state.

## 4. Quy ước tên biến đầu vào

Tên biến nên thể hiện dữ liệu mà người gọi cần cung cấp. Với Terraform, `snake_case` là quy ước phổ biến và phù hợp với tên resource logic.

Ví dụ:

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string
}

variable "instance_count" {
  description = "Số máy chủ ứng dụng"
  type        = number
  default     = 2
}

variable "enable_public_endpoint" {
  description = "Cho phép tạo endpoint công khai"
  type        = bool
  default     = false
}

variable "private_subnet_cidrs" {
  description = "Các dải CIDR của subnet riêng"
  type        = map(string)
}
```

Một số quy tắc hữu ích:

- Dùng danh từ cho dữ liệu: `environment`, `region`, `instance_type`, `subnet_cidrs`.
- Dùng tiền tố `enable_` hoặc `use_` cho biến Boolean khi giúp làm rõ ý nghĩa: `enable_monitoring`, `use_private_endpoint`.
- Ghi đơn vị vào tên khi giá trị số có thể gây nhầm lẫn: `retention_days`, `disk_size_gib`, `timeout_seconds`.
- Dùng số ít cho một giá trị và số nhiều cho tập hợp: `subnet_id`, `subnet_ids`.
- Tránh tên quá chung như `value`, `config`, `setting` nếu không có ngữ cảnh bổ sung.
- Thêm `description`, `type`, `default` và `validation` phù hợp để tên không phải gánh toàn bộ ý nghĩa.

Tên biến Boolean nên đọc được như một câu hỏi hoặc trạng thái. Ví dụ `enable_deletion_protection` rõ hơn `deletion_protection_flag` nếu biến được dùng để bật/tắt một tính năng.

## 5. Quy ước tên local và biểu thức trung gian

`locals` dùng để đặt tên cho giá trị được tính toán hoặc dùng chung trong module. Tên local nên thể hiện kết quả hoặc mục đích, không chỉ mô tả cách tính.

```hcl
locals {
  common_tags = {
    environment = var.environment
    managed_by  = "terraform"
    service     = "payments"
  }

  application_name = "${var.environment}-payments"
  private_subnet_count = length(var.private_subnet_cidrs)
}
```

Tên `common_tags`, `application_name` và `private_subnet_count` giúp người đọc hiểu giá trị được dùng ở đâu. Với biểu thức phức tạp, chia thành các local có tên theo từng ý nghĩa trung gian để tránh lặp logic hoặc tạo một biểu thức khó kiểm tra.

Không nên tạo local chỉ để đổi tên một biểu thức đơn giản nếu tên mới không bổ sung ý nghĩa. Cũng không nên dùng một local chung cho những giá trị có vòng đời hoặc mục đích khác nhau chỉ vì chúng tình cờ có cùng giá trị tại thời điểm hiện tại.

## 6. Quy ước tên output

Output là giao diện công khai của module. Tên output cần nói rõ giá trị được trả về và giữ ổn định để module gọi hoặc pipeline có thể sử dụng.

```hcl
output "network_id" {
  description = "ID của mạng được tạo"
  value       = example_network.main.id
}

output "private_subnet_ids" {
  description = "Ánh xạ tên subnet sang ID"
  value = {
    for name, subnet in example_subnet.private : name => subnet.id
  }
}

output "application_endpoint" {
  description = "DNS endpoint của ứng dụng"
  value       = example_load_balancer.application.dns_name
}
```

Quy tắc đặt tên output:

- Dùng hậu tố `_id`, `_ids`, `_arn`, `_url`, `_endpoint`, `_name` hoặc đơn vị phù hợp với dữ liệu thực tế.
- Dùng số ít/số nhiều nhất quán với kiểu dữ liệu.
- Nếu output là map, mô tả ý nghĩa của khóa và giá trị trong `description`.
- Không xuất dữ liệu nội bộ không cần thiết chỉ để người gọi có thể truy cập mọi thuộc tính.
- Xem output là hợp đồng module; đổi tên hoặc đổi kiểu có thể làm hỏng cấu hình gọi.

Không dùng tên như `result`, `output1` hoặc `data` khi có thể gọi chính xác `network_id` hay `application_endpoint`.

## 7. Quy ước tên module và thành phần dùng chung

Module nên được đặt tên theo trách nhiệm hoặc năng lực mà nó cung cấp, ví dụ `network`, `compute`, `database`, `monitoring` hoặc `iam`. Tránh tên gắn với một lần triển khai cụ thể như `project_a_prod_final` nếu module được thiết kế để tái sử dụng.

Một cấu trúc thư mục tham khảo:

```text
infrastructure/
  environments/
    development/
      main.tf
      terraform.tfvars
    production/
      main.tf
      terraform.tfvars
  modules/
    network/
      main.tf
      variables.tf
      outputs.tf
    compute/
      main.tf
      variables.tf
      outputs.tf
    monitoring/
      main.tf
      variables.tf
      outputs.tf
```

Đây là một cách tổ chức tham khảo. Có thể chọn cấu trúc khác theo quy mô và cách chia state của nhóm. Điều quan trọng là ranh giới module rõ, mỗi module có trách nhiệm tập trung và giao diện input/output có chủ đích.

### Thành phần nào nên dùng chung?

Có thể đóng gói thành module hoặc thành phần dùng chung khi một nhóm tài nguyên:

- được sử dụng lặp lại ở nhiều môi trường hoặc ứng dụng;
- có trách nhiệm độc lập và giao diện đầu vào/đầu ra ổn định;
- cần áp dụng cùng một chuẩn bảo mật, gắn nhãn hoặc cấu hình;
- có thể được kiểm thử và phát hành phiên bản riêng.

Ví dụ, module `network` có thể tạo mạng và subnet; module `compute` nhận subnet ID và cấu hình máy; module `monitoring` nhận thông tin dịch vụ để tạo dashboard hoặc cảnh báo.

Không nên tách module chỉ vì muốn giảm số dòng trong một file. Module quá nhỏ có thể tạo nhiều lớp truyền biến, phụ thuộc giữa module và khó theo dõi state. Một thành phần dùng chung nên có trách nhiệm có ý nghĩa, không chỉ là một lớp bọc quanh một resource đơn giản.

### Tên module và phiên bản

Tên thư mục module nên ngắn, viết thường và mô tả chức năng. Khi module được chia sẻ giữa nhiều repository, cần có quy tắc phiên bản và nguồn tham chiếu rõ ràng. Có thể dùng semantic versioning cho module được phát hành như artifact; thay đổi phá vỡ giao diện input/output nên được xem xét như thay đổi tương thích.

Với module cục bộ, tham chiếu bằng đường dẫn tương đối giúp code dễ di chuyển trong repository:

```hcl
module "network" {
  source = "../../modules/network"

  environment = var.environment
  cidr_block  = var.network_cidr
}
```

Tên khối `module "network"` là định danh logic trong cấu hình gọi. Tên thư mục `modules/network` thể hiện chức năng module. Hai tên nên nhất quán để người đọc dễ theo dõi luồng dữ liệu.

## 8. Quy ước tên vật lý trên nền tảng hạ tầng

Tên vật lý thường được gửi đến API của cloud hoặc nền tảng. Quy tắc cụ thể phụ thuộc loại tài nguyên: có tài nguyên yêu cầu tên duy nhất toàn cục, có tài nguyên chỉ cần duy nhất trong một vùng hoặc tài khoản, có tài nguyên cho phép chữ hoa, dấu gạch ngang hoặc dấu gạch dưới.

Một mẫu tên vật lý có thể gồm:

```text
<organization>-<environment>-<service>-<role>-<region>
```

Ví dụ:

```text
acme-prod-payments-api-ap-southeast
acme-dev-platform-private-network
acme-staging-orders-worker
```

Không phải tài nguyên nào cũng cần tất cả thành phần. Nếu tên bị giới hạn độ dài, hãy ưu tiên các phần giúp nhận dạng và vận hành, đồng thời dùng tag/label để lưu thêm metadata. Không nhúng thông tin bí mật, địa chỉ email cá nhân hoặc dữ liệu nhạy cảm vào tên.

### Tách tên và metadata

Tên vật lý nên phục vụ nhận diện nhanh; metadata nên được biểu diễn bằng tag/label nếu nền tảng hỗ trợ.

```hcl
locals {
  common_tags = {
    environment = var.environment
    service     = "payments"
    owner_team  = "platform"
    managed_by  = "terraform"
  }
}

resource "example_server" "api" {
  name = "acme-${var.environment}-payments-api"
  tags = local.common_tags
}
```

Tag giúp truy vấn, phân bổ chi phí, kiểm kê và áp dụng chính sách. Cần thống nhất cách viết key, giá trị được phép và tag bắt buộc; tránh dùng tag thay cho kiểm soát quyền truy cập nếu nền tảng không thiết kế tag như một cơ chế bảo mật.

## 9. Quy ước tên file và nhóm cấu hình

Tên file nên phản ánh loại nội dung để người đọc tìm nhanh. Với Terraform, các file `.tf` trong cùng thư mục thuộc cùng một module; việc chia file chủ yếu phục vụ tổ chức và khả năng đọc, không tạo ra ranh giới thực thi độc lập.

Một cách chia phổ biến:

| File | Nội dung thường đặt |
|---|---|
| `versions.tf` | Ràng buộc phiên bản Terraform và provider |
| `providers.tf` | Cấu hình provider và alias nếu cần |
| `main.tf` | Tài nguyên chính hoặc điểm vào cấu hình |
| `variables.tf` | Khai báo biến đầu vào |
| `locals.tf` | Giá trị trung gian và quy tắc dùng chung |
| `data.tf` | Data source |
| `outputs.tf` | Giao diện đầu ra |
| `network.tf`, `compute.tf` | Có thể dùng khi module lớn và cần nhóm tài nguyên theo chức năng |

Không cần tạo mọi file nếu module nhỏ. Khi số lượng tài nguyên tăng, chia theo năng lực hoặc miền chức năng thay vì chia tùy tiện theo số dòng. Tránh tạo nhiều file có tên chung chung như `misc.tf`, `stuff.tf` hoặc `final2.tf`.

## 10. Quy ước provider, module và dependency

Provider alias nên mô tả mục đích hoặc vùng/tài khoản được dùng để tránh nhầm lẫn khi một cấu hình làm việc với nhiều provider instance.

```hcl
provider "example" {
  region = var.primary_region
}

provider "example" {
  alias  = "secondary"
  region = var.secondary_region
}
```

Khi truyền provider vào module con, dùng tên alias rõ ràng theo đúng cấu hình đã khai báo. Không đặt alias mơ hồ như `p1`, `p2` nếu vai trò của chúng không được giải thích ở nơi khác.

Với dependency:

- Khai báo nguồn provider/module rõ ràng.
- Đặt version constraint có chủ đích và dùng lock file khi công cụ hỗ trợ.
- Tránh tham chiếu module bằng nhánh hoặc phiên bản trôi nổi nếu cần tái lập.
- Giữ tên khóa `for_each` ổn định và có ý nghĩa nghiệp vụ.
- Không dùng tên chứa dữ liệu thay đổi ngẫu nhiên làm định danh logic nếu không cần thiết.

Quy ước tên tốt không thay thế việc pin dependency. Tên dễ hiểu giúp nhận diện thành phần; phiên bản được khóa giúp biết chính xác thành phần nào đã được sử dụng.

## 11. Ví dụ tổng hợp về quy ước nhất quán

Ví dụ sau kết hợp tên biến, local, resource, module và output theo một phong cách thống nhất:

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string
}

variable "network_cidr" {
  description = "CIDR của mạng ứng dụng"
  type        = string
}

variable "private_subnets" {
  description = "Các subnet riêng theo tên logic"
  type = map(object({
    cidr_block = string
    zone       = string
  }))
}

locals {
  service_name = "payments"

  common_tags = {
    environment = var.environment
    service     = local.service_name
    managed_by  = "terraform"
  }
}

resource "example_network" "main" {
  name       = "acme-${var.environment}-${local.service_name}-network"
  cidr_block = var.network_cidr
  tags       = local.common_tags
}

resource "example_subnet" "private" {
  for_each = var.private_subnets

  name       = "acme-${var.environment}-${each.key}"
  network_id = example_network.main.id
  cidr_block = each.value.cidr_block
  zone       = each.value.zone
  tags       = local.common_tags
}

output "network_id" {
  description = "ID mạng ứng dụng"
  value       = example_network.main.id
}

output "private_subnet_ids" {
  description = "Ánh xạ tên subnet riêng sang ID"
  value = {
    for name, subnet in example_subnet.private : name => subnet.id
  }
}
```

Trong ví dụ, tên logic của resource ngắn và ổn định; tên vật lý được ghép từ môi trường và dịch vụ; biến thể hiện rõ kiểu dữ liệu; local gom metadata dùng chung; output công bố đúng dữ liệu cần cho module khác. Khóa map giữ danh tính của từng subnet qua các lần cập nhật.

## 12. Lỗi thường gặp và cách khắc phục

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng tên `resource1`, `temp`, `final` | Người đọc không hiểu vai trò và khó tìm trong plan | Đặt tên theo chức năng như `application`, `private_app`, `database` |
| Dùng nhiều kiểu chữ trong cùng một lớp định danh | Khó dự đoán và tìm kiếm tên | Chọn `snake_case` cho định danh HCL và quy ước riêng cho tên vật lý |
| Trộn tên logic với tên vật lý | Đổi tên cloud có thể kéo theo thay đổi địa chỉ state | Tách local name và thuộc tính tên vật lý |
| Đổi tên resource tùy tiện | Công cụ có thể đề xuất destroy/create | Đánh giá state migration và dùng cơ chế moved phù hợp |
| Dùng output tên chung như `result` | Module gọi khó hiểu dữ liệu nhận được | Dùng tên theo dữ liệu như `network_id`, `application_endpoint` |
| Tạo module dùng chung quá nhỏ hoặc quá rộng | Tăng phụ thuộc hoặc làm giao diện khó sử dụng | Chia theo trách nhiệm và vòng đời có ý nghĩa |
| Đặt metadata vào tên vật lý quá dài | Có thể vượt giới hạn tên của nền tảng | Giữ tên ngắn, đưa thông tin bổ sung vào tag/label |
| Dùng khóa `for_each` không ổn định | Địa chỉ tài nguyên thay đổi giữa các lần chạy | Dùng khóa logic ổn định, không chứa giá trị ngẫu nhiên |
| Không mô tả biến và output | Người gọi không biết yêu cầu và ý nghĩa dữ liệu | Thêm `description`, `type`, validation và mô tả output |

## 13. Quy trình áp dụng quy ước trong nhóm

Để quy ước tên được duy trì, nhóm có thể thực hiện theo trình tự:

1. Xác định các loại định danh cần chuẩn hóa: resource, data source, variable, local, output, module, file, provider alias và tên vật lý.
2. Chọn quy tắc viết hoa, dấu phân cách, tiền tố/hậu tố và cách biểu diễn đơn vị.
3. Viết ví dụ đúng/sai và lưu quy ước trong tài liệu phát triển của repository.
4. Áp dụng quy ước vào module mới; với mã hiện hữu, ưu tiên thay đổi có lợi rõ ràng và đánh giá tác động state.
5. Dùng formatter, linter hoặc policy check để phát hiện sai lệch có thể tự động kiểm tra.
6. Review tên input/output như một phần của hợp đồng module, xem xét ảnh hưởng đến các module gọi.
7. Khi phát hành module dùng chung, quản lý phiên bản và ghi nhận thay đổi tương thích.

Không nên đổi tên chỉ để đồng bộ hình thức nếu thay đổi đó làm xáo trộn địa chỉ resource hoặc phá vỡ giao diện đang được sử dụng. Mọi thay đổi định danh cần được xem xét cùng plan, state và các consumer liên quan.

## 14. Tự kiểm tra

Với một module IaC triển khai mạng riêng, máy chủ API và cơ sở dữ liệu, hãy trả lời:

- Tên logic nào giúp phân biệt mạng, subnet, máy chủ API và database?
- Tên vật lý có cần chứa môi trường, dịch vụ hoặc vùng không? Giới hạn của nền tảng là gì?
- Các biến đầu vào đã thể hiện kiểu dữ liệu, đơn vị và mục đích chưa?
- Output nào là hợp đồng cần thiết cho module gọi?
- Giá trị dùng chung nào nên gom trong `locals` hoặc module riêng?
- Nếu đổi tên resource đã có trong state, cần di chuyển địa chỉ như thế nào?
- Quy ước nào có thể được formatter, linter hoặc code review kiểm tra tự động?

Khi thống nhất cách đặt tên cho tài nguyên, biến, đầu ra và thành phần dùng chung, nhóm có thể đọc kế hoạch thay đổi nhanh hơn, giảm lỗi khi kết nối module và duy trì cấu hình IaC ổn định qua nhiều môi trường.
