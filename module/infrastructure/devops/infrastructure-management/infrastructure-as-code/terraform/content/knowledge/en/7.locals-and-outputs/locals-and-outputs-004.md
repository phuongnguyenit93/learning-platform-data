# Khai báo output để công bố kết quả của root module và child module

## Output là giao diện công bố kết quả của module

Trong Terraform, resource mô tả tài nguyên cần quản lý, còn output công bố những giá trị mà người dùng hoặc module khác cần nhận được sau khi đánh giá cấu hình. Output thường dùng để hiển thị ID, địa chỉ, tên, endpoint hoặc tập hợp thông tin được tạo từ các resource và biểu thức HCL.

Một module có thể chứa nhiều tệp `.tf`; việc đặt output trong `outputs.tf` là quy ước phổ biến giúp người đọc tìm thấy giao diện đầu ra, nhưng Terraform nạp tất cả tệp cấu hình trong cùng thư mục module nên tên tệp không làm thay đổi ý nghĩa của khối `output`.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, output giúp kết nối các lớp hạ tầng: root module có thể công bố thông tin triển khai cho người vận hành hoặc pipeline; child module có thể công bố kết quả để module cha sử dụng. Khi thiết kế output rõ ràng, module dễ tái sử dụng, kiểm thử và tích hợp vào quy trình `plan`/`apply` cũng như CI/CD.

## Cấu trúc của khối output

Một khối output có dạng:

```hcl
output "output_name" {
  description = "Mô tả ngắn về giá trị được công bố."
  value       = expression
  sensitive   = false
}
```

Các thành phần thường dùng:

- **Tên output** (`output_name`) là định danh duy nhất trong phạm vi module. Tên này được dùng khi tham chiếu output của child module hoặc truy vấn output của root module từ CLI.
- **`description`** mô tả ý nghĩa, đơn vị hoặc cách sử dụng của giá trị. Mô tả hữu ích khi người khác dùng module mà không cần đọc toàn bộ phần triển khai.
- **`value`** là biểu thức HCL tạo ra giá trị output. Đây là thuộc tính bắt buộc; Terraform suy ra kiểu từ biểu thức, không khai báo `type` trực tiếp trong khối output.
- **`sensitive`** đánh dấu giá trị nhạy cảm để Terraform che giá trị trong một số thông báo và đầu ra thông thường. Mặc định là `false`.
- **`depends_on`** khai báo phụ thuộc tường minh khi quan hệ cần chờ không thể suy ra từ biểu thức `value`. Chỉ nên dùng khi có lý do rõ ràng.

Output có thể trả về nhiều kiểu giá trị: string, number, bool, list, set, map, object hoặc tuple. Giá trị có thể là thuộc tính của một resource, một local value, biểu thức tổng hợp hoặc output của module con.

## Khai báo output trong root module

Root module là module ở thư mục làm việc mà bạn chạy các lệnh Terraform như `terraform plan`, `terraform apply` và `terraform output`. Output của root module là giao diện hiển thị kết quả cho người vận hành, pipeline hoặc hệ thống gọi Terraform.

Ví dụ, root module tạo một VPC và hai subnet:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"

  tags = {
    Name = "application-network"
  }
}

resource "aws_subnet" "public" {
  for_each = {
    a = "10.40.1.0/24"
    b = "10.40.2.0/24"
  }

  vpc_id     = aws_vpc.main.id
  cidr_block = each.value
}

output "vpc_id" {
  description = "ID của VPC được tạo cho ứng dụng."
  value       = aws_vpc.main.id
}

output "public_subnet_ids" {
  description = "Map ID subnet công khai theo khóa cấu hình."
  value = {
    for key, subnet in aws_subnet.public : key => subnet.id
  }
}
```

Ở đây, `vpc_id` công bố ID VPC, còn `public_subnet_ids` công bố một map có khóa `a` và `b`. Vì các biểu thức output tham chiếu trực tiếp thuộc tính resource, Terraform tự suy ra output phụ thuộc vào các resource đó. Nếu resource mới được tạo, giá trị ID có thể chưa biết trong plan và được xác định sau khi apply.

Output có thể công bố một giá trị đã được chuẩn hóa bằng local value thay vì lặp lại biểu thức dài:

```hcl
locals {
  service_endpoint = "https://${aws_lb.app.dns_name}"
  common_tags = {
    ManagedBy = "Terraform"
    Service   = var.service_name
  }
}

output "service_endpoint" {
  description = "Địa chỉ truy cập dịch vụ sau khi triển khai."
  value       = local.service_endpoint
}
```

Local value giúp gom biểu thức và quy tắc tính toán trong module; output quyết định giá trị nào được công bố ra bên ngoài. Không phải local value nào cũng cần trở thành output. Chỉ công bố những giá trị thực sự có người dùng hoặc module gọi cần đến.

## Đọc output của root module từ CLI

Sau khi apply thành công, có thể xem tất cả output của root module bằng:

```bash
terraform output
```

Để xem một output cụ thể:

```bash
terraform output vpc_id
```

Với output có kiểu đơn giản như string, có thể dùng `-raw` để lấy giá trị không kèm định dạng trình bày:

```bash
terraform output -raw service_endpoint
```

Để nhận cấu trúc dữ liệu dưới dạng JSON, dùng:

```bash
terraform output -json
```

Đầu ra JSON hữu ích cho script và pipeline vì giữ được cấu trúc map, list và object. Tuy nhiên, nếu output được đánh dấu `sensitive`, lệnh `-json` hoặc `-raw` có thể hiển thị giá trị thật. Hãy xử lý đầu ra như dữ liệu nhạy cảm, tránh ghi vào log công khai hoặc lưu trong artifact không được bảo vệ.

Lệnh `terraform output` đọc giá trị output đã lưu trong state sau lần apply gần nhất; nó không tự chạy một plan mới hoặc cập nhật hạ tầng. Nếu vừa thay đổi cấu hình mà chưa apply, output đang lưu có thể chưa phản ánh trạng thái mong muốn mới.

Trong một plan, output phụ thuộc vào resource sắp được tạo hoặc cập nhật có thể hiển thị là `(known after apply)`. Đây là trạng thái unknown trong giai đoạn lập kế hoạch, không phải lỗi của output. Sau khi apply hoàn tất và provider trả kết quả, Terraform có thể lưu giá trị cụ thể vào state và hiển thị nó.

## Khai báo output trong child module

Child module là module được gọi từ một module khác bằng khối `module`. Output của child module tạo thành giao diện để module cha lấy kết quả mà không cần truy cập trực tiếp vào chi tiết resource bên trong.

Giả sử cấu trúc thư mục như sau:

```text
terraform-project/
├── main.tf
├── outputs.tf
└── modules/
    └── network/
        ├── main.tf
        └── outputs.tf
```

Trong `modules/network/main.tf`, child module tạo VPC và subnet:

```hcl
resource "aws_vpc" "this" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  for_each = var.private_subnet_cidrs

  vpc_id     = aws_vpc.this.id
  cidr_block = each.value
}
```

Child module công bố kết quả trong `modules/network/outputs.tf`:

```hcl
output "vpc_id" {
  description = "ID của VPC do module network quản lý."
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "Map ID subnet riêng theo khóa cấu hình."
  value = {
    for key, subnet in aws_subnet.private : key => subnet.id
  }
}
```

Root module gọi child module và có thể sử dụng các output đó:

```hcl
module "network" {
  source = "./modules/network"

  vpc_cidr = "10.50.0.0/16"
  private_subnet_cidrs = {
    app  = "10.50.1.0/24"
    data = "10.50.2.0/24"
  }
}

resource "aws_security_group" "application" {
  name   = "application"
  vpc_id = module.network.vpc_id
}

output "network_vpc_id" {
  description = "ID VPC do child module network tạo."
  value       = module.network.vpc_id
}

output "private_subnet_ids" {
  description = "Các subnet riêng được module network công bố."
  value       = module.network.private_subnet_ids
}
```

Cú pháp `module.network.vpc_id` có nghĩa là lấy output tên `vpc_id` từ instance module có tên `network`. Output của child module không tự động xuất hiện trong giao diện root module. Nếu muốn người chạy lệnh `terraform output` nhìn thấy giá trị đó, root module phải khai báo một output riêng để chuyển tiếp giá trị, như `network_vpc_id` trong ví dụ.

Module cha cũng có thể dùng output của child module trực tiếp trong biểu thức resource, local hoặc output khác. Cách này giúp module cha phụ thuộc vào giao diện công bố của child module thay vì tham chiếu trực tiếp vào resource nội bộ của nó.

## Output là hợp đồng giao diện của module

Khi thiết kế một module có thể tái sử dụng, hãy xem tên và cấu trúc output như một phần của hợp đồng giao diện:

- Chọn tên mô tả đúng ý nghĩa, chẳng hạn `vpc_id`, `private_subnet_ids`, `load_balancer_dns_name`.
- Viết `description` cho biết giá trị đại diện cho điều gì, có đơn vị nào và được dùng trong trường hợp nào.
- Chọn kiểu dữ liệu phù hợp. Nếu người gọi cần tra cứu theo tên subnet, một map có thể hữu ích hơn list không có khóa.
- Chỉ công bố những thuộc tính cần thiết; không làm lộ các chi tiết triển khai nội bộ mà module có thể thay đổi.
- Giữ giao diện ổn định khi có thể. Đổi tên hoặc đổi kiểu output có thể làm hỏng module gọi và pipeline đang tiêu thụ output đó.

Ví dụ, nếu child module trả về một map:

```hcl
output "subnet_ids" {
  description = "Map ID subnet theo tên logic."
  value = {
    for name, subnet in aws_subnet.this : name => subnet.id
  }
}
```

Module cha có thể truy cập theo khóa như `module.network.subnet_ids["app"]`. Cách công bố này giữ được mối liên hệ giữa tên logic và ID, thuận tiện hơn khi tập subnet có thể mở rộng.

## Output và đồ thị phụ thuộc

Khi `value` của output tham chiếu một resource hoặc output module khác, Terraform tự suy ra quan hệ phụ thuộc từ tham chiếu đó. Ví dụ:

```hcl
output "database_endpoint" {
  value = aws_db_instance.main.endpoint
}
```

Terraform biết output cần thuộc tính `endpoint` của database. Nếu database đang được tạo, output sẽ chờ giá trị đó được provider trả về.

Đôi khi output cần biểu thị rằng một thao tác khác đã hoàn tất dù giá trị output không trực tiếp tham chiếu thao tác đó. Khi đó có thể dùng `depends_on`:

```hcl
resource "aws_iam_role" "application" {
  name = "application-role"

  assume_role_policy = data.aws_iam_policy_document.assume_role.json
}

resource "aws_iam_role_policy_attachment" "application" {
  role       = aws_iam_role.application.name
  policy_arn = var.application_policy_arn
}

output "application_role_arn" {
  description = "ARN role sau khi policy ứng dụng được gắn."
  value       = aws_iam_role.application.arn

  depends_on = [aws_iam_role_policy_attachment.application]
}
```

Giá trị output chỉ tham chiếu ARN của role, nên nếu không có `depends_on`, Terraform không biết rằng người dùng muốn đợi cả thao tác gắn policy hoàn tất trước khi xem output là sẵn sàng. `depends_on` bổ sung quan hệ phụ thuộc ngầm này. Chỉ dùng khi phụ thuộc không thể diễn đạt qua tham chiếu giá trị; lạm dụng nó có thể làm đồ thị phụ thuộc rộng hơn và giảm khả năng thực hiện song song.

## Bảo vệ output nhạy cảm

Một output có thể chứa thông tin nhạy cảm như mật khẩu, token hoặc chuỗi kết nối. Có thể đánh dấu bằng `sensitive = true`:

```hcl
output "database_password" {
  description = "Mật khẩu quản trị cơ sở dữ liệu."
  value       = random_password.database.result
  sensitive   = true
}
```

Terraform sẽ che giá trị trong một số đầu ra thông thường, chẳng hạn phần hiển thị output của `plan` hoặc `apply`. Đánh dấu sensitive không mã hóa dữ liệu và không ngăn giá trị được lưu trong state. Người có quyền đọc state hoặc gọi lệnh hiển thị output theo định dạng có thể lấy được giá trị thật.

Vì vậy:

- Hạn chế output secret nếu module gọi không thực sự cần nhận giá trị đó.
- Dùng remote backend có mã hóa, kiểm soát quyền truy cập và audit phù hợp.
- Không đưa output nhạy cảm vào log CI, thông báo chat hoặc artifact không được bảo vệ.
- Cấp quyền đọc state theo nguyên tắc tối thiểu; state có thể chứa cả dữ liệu nhạy cảm không được đánh dấu sensitive.
- Dùng secret manager hoặc cơ chế cấp phát danh tính phù hợp để phân phối bí mật đến ứng dụng thay vì truyền bí mật qua nhiều lớp output nếu có thể.

Output `sensitive` vẫn có thể được dùng trong biểu thức HCL và được truyền từ child module lên root module. Tính nhạy cảm có thể được lan truyền đến output phụ thuộc vào giá trị đó; không nên bỏ cờ sensitive chỉ để làm cho đầu ra hiển thị dễ hơn.

## Kiểm tra và sử dụng output trong CI/CD

Một quy trình đơn giản để kiểm tra output có thể gồm:

1. Chạy `terraform init` để khởi tạo provider và module.
2. Chạy `terraform fmt -check` và `terraform validate` để kiểm tra cấu hình.
3. Chạy `terraform plan` và xem các output dự kiến, chú ý giá trị unknown hoặc thay đổi không mong muốn.
4. Sau khi plan được review và apply theo quy trình, dùng `terraform output` để đọc kết quả root module.
5. Nếu pipeline cần truyền giá trị sang bước khác, dùng định dạng có cấu trúc như `terraform output -json` và bảo vệ dữ liệu nhạy cảm trong toàn bộ luồng xử lý.

Có thể kiểm tra output bằng `terraform console` để thử biểu thức như `module.network.vpc_id` sau khi state có dữ liệu phù hợp. Console giúp quan sát cách Terraform đánh giá biểu thức, nhưng không thay thế việc kiểm tra output sau apply trong môi trường đích.

Không nên giả định output luôn có giá trị ngay trong plan. Nếu output phụ thuộc vào resource mới hoặc data source được đọc sau apply, nó có thể unknown cho đến khi thao tác hoàn tất. Pipeline cần xử lý trường hợp này theo đúng giai đoạn thay vì cố đọc một giá trị chưa được tạo.

## Lỗi thường gặp và cách xử lý

**Không tìm thấy output khi chạy `terraform output`.** CLI chỉ liệt kê output của root module đã được lưu trong state. Nếu giá trị nằm trong child module, hãy tạo output ở root module để chuyển tiếp, sau đó apply và chạy lại lệnh.

**Module cha không truy cập được `module.child.name`.** Kiểm tra child module đã khai báo output tên `name` chưa, tên instance module trong root có đúng không và biểu thức có viết đúng `module.<module_name>.<output_name>` không.

**Output hiển thị `(known after apply)`.** Kiểm tra giá trị có phụ thuộc resource mới, thuộc tính provider chưa có hoặc data source bị trì hoãn không. Nếu phụ thuộc hợp lệ, giá trị sẽ được xác định sau apply.

**Output bị che thành giá trị nhạy cảm.** Kiểm tra `sensitive` ở output và các giá trị nguồn. Nếu pipeline cần sử dụng secret, truyền nó qua một kênh bí mật được kiểm soát; không tắt sensitive chỉ để in giá trị ra log.

**Output thay đổi ngoài dự kiến.** Lần theo biểu thức `value`, các local value và output của child module mà nó tham chiếu. Kiểm tra resource hoặc dữ liệu bên ngoài đã thay đổi hay chưa, rồi review plan trước khi apply.

## Kết luận

Khối `output` công bố kết quả mà người dùng hoặc module khác cần nhận được. Root module output xuất hiện qua `terraform output` và có thể được pipeline tiêu thụ; child module output tạo giao diện để module cha tham chiếu bằng `module.<tên_module>.<tên_output>`. Các tham chiếu giá trị tạo phụ thuộc tự động, còn `depends_on` chỉ nên dùng cho quan hệ ẩn cần chờ rõ ràng. Khi chọn tên, kiểu dữ liệu và mô tả ổn định, đồng thời bảo vệ output nhạy cảm cùng state, nhóm có thể xây dựng các module Terraform dễ kết hợp, dễ kiểm thử và vận hành an toàn hơn.
