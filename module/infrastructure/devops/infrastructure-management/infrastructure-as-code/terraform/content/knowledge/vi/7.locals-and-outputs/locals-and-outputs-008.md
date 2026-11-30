# Thiết kế hợp đồng đầu ra ổn định cho người dùng module

Output là phần giao diện mà một Terraform module công bố cho cấu hình gọi nó. Một module có thể tạo mạng, subnet, máy ảo hoặc dịch vụ, nhưng bên gọi thường chỉ cần một số thông tin cụ thể như ID mạng, danh sách subnet, địa chỉ endpoint hoặc tên tài nguyên. Thiết kế output tốt giúp người dùng lấy đúng dữ liệu cần thiết mà không phải phụ thuộc vào cách module triển khai bên trong.

Khi module được dùng ở nhiều dự án hoặc nhiều nhóm, tên output, kiểu dữ liệu và ý nghĩa của chúng trở thành một hợp đồng. Thay đổi output có thể làm cấu hình của người gọi không còn hợp lệ, ngay cả khi các resource bên trong module vẫn hoạt động. Bài học này hướng dẫn cách thiết kế hợp đồng output tối thiểu, dễ hiểu, an toàn và có thể phát triển qua nhiều phiên bản.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của output trong root module và child module.
- Khai báo output có tên, mô tả và giá trị phù hợp với nhu cầu của bên gọi.
- Thiết kế tên và cấu trúc output có ý nghĩa, tránh công bố chi tiết triển khai không cần thiết.
- Phân biệt output đơn giản, danh sách, map và object.
- Tái xuất output từ child module qua root module.
- Bảo vệ dữ liệu nhạy cảm bằng `sensitive` và hiểu giới hạn của thuộc tính này.
- Sử dụng output precondition và `depends_on` khi có yêu cầu thực sự.
- Đánh giá ảnh hưởng tương thích khi thêm, đổi tên, đổi kiểu hoặc loại bỏ output.
- Kiểm tra output bằng Terraform CLI và tích hợp kiểm tra vào quy trình phát hành module.

## 2. Output là giao diện công khai của module

### 2.1. Output dùng để công bố kết quả

Khối `output` đặt tên cho một giá trị mà module muốn cung cấp cho người sử dụng. Một output thường có `value` và nên có `description` giải thích ý nghĩa:

```hcl
output "network_id" {
  description = "ID của mạng được module tạo"
  value       = aws_vpc.this.id
}
```

Trong ví dụ, `network_id` là tên output. `value` tham chiếu ID của resource `aws_vpc.this`. Người dùng module có thể sử dụng output này mà không cần biết resource được đặt tên nội bộ là `this`.

Output không tạo tài nguyên hạ tầng. Nó công bố một giá trị được tính từ cấu hình, data source hoặc resource. Việc thêm output thường không tạo hay thay đổi resource, nhưng giá trị output được ghi vào state và có thể được cấu hình khác sử dụng.

### 2.2. Output trong root module và child module

Trong root module, output được hiển thị sau khi apply và có thể xem bằng lệnh `terraform output`. Trong child module, output là cách module gọi truy cập giá trị được module con công bố.

Ví dụ root module gọi module mạng:

```hcl
module "network" {
  source = "./modules/network"

  name     = var.network_name
  vpc_cidr = var.vpc_cidr
}

output "network_id" {
  description = "ID mạng được module network tạo"
  value       = module.network.network_id
}
```

Biểu thức `module.network.network_id` đọc output `network_id` từ module có nhãn `network`. Root module có thể tái xuất output này dưới tên riêng hoặc kết hợp nó với dữ liệu khác trước khi công bố.

Output của child module không tự động xuất hiện như output của root module. Nếu người dùng cấu hình ở tầng trên cần đọc giá trị đó, root module phải khai báo một output tương ứng.

### 2.3. Người dùng nên phụ thuộc vào output

Người gọi module nên tham chiếu output qua `module.<module_label>.<output_name>`. Họ không nên dựa vào địa chỉ resource bên trong child module, tên file hoặc local value nội bộ. Những chi tiết đó có thể được thay đổi khi tác giả tái cấu trúc module.

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = module.network.private_subnet_ids[0]
}
```

Ở đây, cấu hình ứng dụng chỉ phụ thuộc vào output `private_subnet_ids`. Module mạng có thể thay đổi cách tạo subnet, chia resource thành nhiều module con hoặc thay đổi tên resource nội bộ mà không buộc người gọi sửa cấu hình, miễn là hợp đồng output vẫn được giữ.

## 3. Cấu trúc của một output block

Một output block cơ bản có dạng:

```hcl
output "output_name" {
  description = "Ý nghĩa của giá trị được công bố"
  value       = local.computed_value
  sensitive   = false
}
```

`value` là biểu thức bắt buộc. Terraform suy ra kiểu dữ liệu của output từ giá trị biểu thức; output block không có thuộc tính `type` giống input variable. `description` là văn bản giải thích ý nghĩa, đơn vị, phạm vi hoặc điều kiện sử dụng. `sensitive` đánh dấu giá trị cần được che trong một số đầu ra CLI.

Output block còn hỗ trợ `depends_on` và `precondition` cho các trường hợp nâng cao. Chỉ thêm chúng khi cần biểu đạt quan hệ hoặc điều kiện mà giá trị `value` chưa thể hiện đầy đủ.

### 3.1. Chọn tên output

Tên output là một phần của API module. Nên chọn tên ngắn, rõ nghĩa và thể hiện loại dữ liệu hoặc vai trò:

| Tên output | Ý nghĩa |
|---|---|
| `vpc_id` | ID của mạng VPC |
| `private_subnet_ids` | Danh sách ID các subnet riêng |
| `service_endpoint` | Endpoint mà ứng dụng có thể truy cập |
| `database_address` | Địa chỉ máy chủ database |
| `load_balancer_dns_name` | Tên DNS của load balancer |
| `security_group_ids` | Danh sách ID security group |

Tránh tên quá chung như `value`, `result`, `data` hoặc tên phụ thuộc vào cách triển khai như `aws_vpc_this_id`. Người gọi cần hiểu ý nghĩa của output mà không phải đọc source code bên trong module.

### 3.2. Viết description có ích

Description nên trả lời những câu hỏi mà tên output chưa thể hiện:

- Giá trị định danh đối tượng nào?
- Đây là ID, ARN, hostname, URL hay danh sách?
- Giá trị thuộc môi trường hoặc vùng nào?
- Có điều kiện nào cần thỏa mãn trước khi sử dụng?
- Giá trị có thể rỗng hoặc chưa được xác định trong một số cấu hình không?

```hcl
output "private_subnet_ids" {
  description = "ID các private subnet theo thứ tự từ điển của key trong cấu hình subnet đầu vào"
  value       = [for subnet in aws_subnet.private : subnet.id]
}
```

Description này giải thích đây là danh sách ID và nói rõ quy tắc thứ tự. Nếu thứ tự không được đảm bảo hoặc không có ý nghĩa, không nên mô tả một quy tắc thứ tự mà module không thực sự bảo đảm.

## 4. Chọn kiểu và hình dạng dữ liệu output

### 4.1. Output dạng scalar

Khi bên gọi chỉ cần một giá trị, hãy xuất scalar như string, number hoặc boolean:

```hcl
output "vpc_id" {
  description = "ID của VPC"
  value       = aws_vpc.this.id
}

output "vpc_cidr_block" {
  description = "Dải IPv4 CIDR của VPC"
  value       = aws_vpc.this.cidr_block
}

output "internet_gateway_enabled" {
  description = "Cho biết module có cấu hình Internet Gateway hay không"
  value       = var.create_internet_gateway
}
```

Scalar phù hợp khi người gọi chỉ cần một thuộc tính ổn định. Hạn chế xuất nhiều scalar trùng ý nghĩa hoặc có thể được tính dễ dàng từ một output khác, trừ khi chúng giúp API rõ ràng hơn.

### 4.2. Output dạng list hoặc set

Khi có nhiều giá trị cùng loại, xuất một collection thay vì tạo output riêng cho từng phần tử:

```hcl
output "private_subnet_ids" {
  description = "Danh sách ID của các private subnet"
  value       = [for subnet in aws_subnet.private : subnet.id]
}

output "availability_zones" {
  description = "Các availability zone được module sử dụng"
  value       = [for subnet in aws_subnet.private : subnet.availability_zone]
}
```

List giữ thứ tự phần tử. Nếu thứ tự được xác định từ map hoặc `for_each`, hãy mô tả rõ quy tắc sắp xếp nếu người gọi cần dựa vào nó. Nếu thứ tự không quan trọng, set có thể phù hợp hơn, nhưng cần cân nhắc rằng nhiều API hoặc resource đầu vào mong đợi list.

Không tạo `private_subnet_1_id`, `private_subnet_2_id`, `private_subnet_3_id` nếu số lượng subnet có thể thay đổi. Một output collection có thể thích ứng với cấu hình có 0, 1 hoặc nhiều phần tử.

### 4.3. Output dạng map

Map phù hợp khi mỗi phần tử có một key ổn định mà người gọi có thể dùng để tra cứu:

```hcl
output "private_subnet_ids_by_name" {
  description = "Map tên subnet sang ID của private subnet tương ứng"
  value = {
    for name, subnet in aws_subnet.private : name => subnet.id
  }
}
```

Người gọi có thể truy cập `module.network.private_subnet_ids_by_name["private-a"]`. Cách này tránh phụ thuộc vào vị trí phần tử trong list. Key phải được mô tả và duy trì ổn định vì người gọi có thể lưu hoặc tham chiếu trực tiếp key đó.

### 4.4. Output dạng object

Object giúp công bố một nhóm giá trị có liên quan dưới một tên duy nhất:

```hcl
output "network_details" {
  description = "Thông tin kết nối cơ bản của mạng"
  value = {
    id                 = aws_vpc.this.id
    cidr_block         = aws_vpc.this.cidr_block
    private_subnet_ids = [for subnet in aws_subnet.private : subnet.id]
  }
}
```

Người gọi tham chiếu `module.network.network_details.id` hoặc `module.network.network_details.private_subnet_ids`. Object giúp gom dữ liệu cùng khái niệm, nhưng mọi thuộc tính công bố đều trở thành một phần của hợp đồng. Chỉ thêm thuộc tính khi nó có ý nghĩa ổn định và cần thiết cho người dùng.

### 4.5. Tránh xuất toàn bộ resource object

Không nên mặc định xuất toàn bộ object của resource chỉ để người gọi có thể truy cập mọi thuộc tính:

```hcl
# Nên tránh nếu người gọi chỉ cần một vài trường
output "vpc" {
  value = aws_vpc.this
}
```

Resource object có thể chứa nhiều thuộc tính gắn với provider, kể cả thuộc tính được bổ sung hoặc thay đổi theo phiên bản provider. Khi xuất toàn bộ object, người gọi dễ phụ thuộc vào chi tiết mà module không chủ định hỗ trợ.

Hãy xuất các trường cụ thể như `vpc_id`, `vpc_cidr_block` hoặc `private_subnet_ids`. Nếu cần một object, tự xây dựng object với các thuộc tính được chọn và mô tả rõ cấu trúc.

## 5. Thiết kế output theo nhu cầu của người gọi

### 5.1. Xuất giá trị có ích cho bước tiếp theo

Output nên phục vụ một hành động tiếp theo của người sử dụng module, chẳng hạn:

- Gắn workload vào subnet do module mạng tạo.
- Cấu hình DNS trỏ đến load balancer.
- Kết nối ứng dụng đến endpoint database.
- Gán quyền truy cập cho service account hoặc role.
- Cung cấp ID hoặc ARN cho một module khác.

Ví dụ module load balancer có thể xuất DNS name và zone ID để module DNS sử dụng:

```hcl
output "load_balancer_dns_name" {
  description = "DNS name của load balancer để cấu hình bản ghi DNS"
  value       = aws_lb.application.dns_name
}

output "load_balancer_zone_id" {
  description = "Hosted zone ID của load balancer dùng khi tạo alias record"
  value       = aws_lb.application.zone_id
}
```

Người gọi không cần biết tên resource `aws_lb.application`; họ chỉ cần hợp đồng output đã được tài liệu hóa.

### 5.2. Không xuất thông tin không có người dùng

Mỗi output làm tăng bề mặt API mà module phải duy trì. Trước khi thêm output, hãy xác định ai sẽ dùng nó và cho mục đích gì. Không xuất mọi thuộc tính chỉ vì chúng có sẵn trong resource.

Đặc biệt, không công bố các giá trị nội bộ như chuỗi debug, dữ liệu tạm, ID không có ý nghĩa với người gọi hoặc thông tin nhạy cảm không cần thiết. Nếu giá trị chỉ phục vụ logic nội bộ, giữ nó trong local value.

### 5.3. Duy trì ý nghĩa nhất quán

Output nên giữ cùng một ý nghĩa qua các môi trường và phiên bản. Ví dụ, `service_endpoint` không nên trả URL trong môi trường này nhưng lại trả hostname không có scheme ở môi trường khác. Nếu một giá trị có thể vắng mặt, hãy xác định rõ hợp đồng biểu diễn nó bằng `null`, chuỗi rỗng, list rỗng hay một output riêng.

Không dùng giá trị giả như `"none"`, `"unknown"` hoặc `"not-created"` để thay cho giá trị không tồn tại nếu người gọi có thể nhầm chúng với dữ liệu thật. Chọn biểu diễn theo kiểu dữ liệu và tài liệu hóa hành vi đó.

## 6. Output và ranh giới module

### 6.1. Child module công bố, root module tái xuất

Giả sử module mạng có hai output:

```hcl
# modules/network/outputs.tf
output "vpc_id" {
  description = "ID của VPC"
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "Danh sách ID của private subnet"
  value       = [for subnet in aws_subnet.private : subnet.id]
}
```

Root module có thể tái xuất các giá trị cần thiết:

```hcl
# root/outputs.tf
output "network_id" {
  description = "ID mạng dùng chung cho workload"
  value       = module.network.vpc_id
}

output "application_subnet_ids" {
  description = "Danh sách subnet dành cho ứng dụng"
  value       = module.network.private_subnet_ids
}
```

Root module có thể đổi tên output để phù hợp với ngữ cảnh của hệ thống lớn hơn. Việc tái xuất cũng là nơi thích hợp để giới hạn thông tin mà cấu hình cấp trên được phép phụ thuộc.

### 6.2. Không thể tham chiếu trực tiếp resource trong child module

Địa chỉ resource thuộc phạm vi module chứa nó. Cấu hình bên ngoài không nên cố tham chiếu trực tiếp `aws_vpc.this.id` bên trong child module. Thay vào đó, child module xuất `vpc_id`, còn module gọi đọc `module.network.vpc_id`.

Quy tắc này tạo ranh giới rõ ràng: module con chịu trách nhiệm triển khai, module cha chịu trách nhiệm kết nối các thành phần qua giao diện được công bố.

### 6.3. Truyền output sang module khác

Output của một module có thể được dùng làm input cho module khác:

```hcl
module "network" {
  source = "./modules/network"
  # các input của mạng
}

module "application" {
  source = "./modules/application"

  subnet_ids = module.network.private_subnet_ids
}
```

Terraform suy ra dependency từ biểu thức tham chiếu output. Vì vậy, module ứng dụng phụ thuộc vào giá trị mà module mạng công bố và Terraform có thể lập thứ tự phù hợp trong đồ thị phụ thuộc.

## 7. Bảo vệ output nhạy cảm

### 7.1. Dùng `sensitive = true`

Khi output chứa mật khẩu, token hoặc dữ liệu không nên hiển thị trong đầu ra thông thường, đánh dấu output là nhạy cảm:

```hcl
output "database_password" {
  description = "Mật khẩu database do module tạo"
  value       = random_password.database.result
  sensitive   = true
}
```

Terraform che giá trị sensitive trong một số kết quả CLI thông thường. Nếu output nhạy cảm được chuyển qua module, output ở module gọi cũng phải được đánh dấu `sensitive = true` khi công bố lại giá trị đó.

```hcl
output "application_database_password" {
  description = "Mật khẩu database dành cho ứng dụng"
  value       = module.database.database_password
  sensitive   = true
}
```

### 7.2. Sensitive không phải mã hóa

`sensitive = true` không xóa giá trị khỏi state và không mã hóa dữ liệu. Giá trị nhạy cảm có thể được lưu trong state, file plan hoặc được hiển thị khi người có quyền truy cập yêu cầu xem rõ giá trị.

Ví dụ, `terraform output -json` có thể trả giá trị nhạy cảm dưới dạng văn bản rõ cùng metadata của output. `terraform output -raw` cũng có thể in giá trị của một output nhạy cảm khi người dùng chủ động yêu cầu. Chỉ cấp quyền đọc state và output cho danh tính thực sự cần thiết.

Các biện pháp bảo vệ cần đi cùng nhau:

- Dùng remote backend có mã hóa và phân quyền truy cập state.
- Bảo vệ file plan và artifact CI vì chúng có thể chứa giá trị nhạy cảm.
- Không ghi bí mật ra log, output debug hoặc tài liệu repository.
- Hạn chế người và pipeline có thể chạy lệnh đọc output hoặc state.
- Ưu tiên truyền bí mật trực tiếp từ secret manager đến nơi cần dùng khi kiến trúc cho phép.

### 7.3. Không dùng output để phân phối bí mật tùy tiện

Output nhạy cảm vẫn là một phần của state và giao diện module. Nếu bên gọi chỉ cần sử dụng bí mật để cấu hình một resource tiếp theo, hãy cân nhắc truyền giá trị qua module input trong cùng cấu hình thay vì tạo thêm nhiều output ở các tầng không cần thiết.

Không đánh dấu mọi output là sensitive để che toàn bộ dữ liệu. Điều đó làm giảm khả năng quan sát và không thay thế việc xác định đúng dữ liệu nào thật sự cần bảo vệ.

## 8. Điều kiện và dependency của output

### 8.1. Output precondition

Từ Terraform 1.2, output có thể có khối `precondition` để kiểm tra điều kiện trước khi Terraform công bố giá trị. Đây là cách bảo vệ hợp đồng khi một output chỉ hợp lệ nếu một điều kiện nào đó được đáp ứng. Nếu module hỗ trợ phiên bản Terraform cũ hơn, cần kiểm tra `required_version` và chọn cách kiểm tra tương thích:

```hcl
output "service_endpoint" {
  description = "Endpoint của dịch vụ đã được cấu hình"
  value       = aws_lb.application.dns_name

  precondition {
    condition     = length(aws_lb.application.dns_name) > 0
    error_message = "Load balancer chưa có DNS name hợp lệ."
  }
}
```

Điều kiện cần diễn đạt một yêu cầu có ý nghĩa đối với người dùng output. Không thêm precondition chỉ để lặp lại điều mà kiểu dữ liệu hoặc resource đã bảo đảm. Khi điều kiện không đạt, Terraform báo lỗi với `error_message` giúp người vận hành hiểu nguyên nhân.

### 8.2. Khi nào cần `depends_on`?

Thông thường, biểu thức trong `value` đã thể hiện dependency. Nếu output tham chiếu `aws_lb.application.dns_name`, Terraform biết output cần giá trị của load balancer.

`depends_on` chỉ nên dùng khi có một dependency thực tế nhưng không thể hiện qua biểu thức output. Ví dụ, endpoint có thể chỉ được xem là sẵn sàng sau khi một resource cấu hình quyền hoặc policy đã hoàn tất:

```hcl
output "application_endpoint" {
  description = "Endpoint ứng dụng sau khi listener được tạo"
  value       = aws_lb.application.dns_name
  depends_on  = [aws_lb_listener.application]
}
```

Đây là ví dụ minh họa cho dependency ẩn; chỉ thêm `depends_on` nếu resource đó thực sự ảnh hưởng đến tính đúng đắn hoặc trạng thái sẵn sàng của giá trị được công bố. Dependency dư thừa làm đồ thị khó hiểu và có thể buộc Terraform thực hiện nhiều thao tác tuần tự hơn.

## 9. Quản lý tính tương thích của hợp đồng output

### 9.1. Thêm output

Thêm một output mới thường là thay đổi mở rộng vì người dùng hiện tại không bắt buộc phải tham chiếu output đó. Tuy nhiên, output mới vẫn cần tên, description và kiểu dữ liệu nhất quán. Không thay đổi output cũ chỉ để đồng bộ tên nếu việc đổi tên sẽ phá vỡ cấu hình gọi module.

### 9.2. Đổi tên output

Đổi tên output là thay đổi phá vỡ tương thích đối với người gọi đang tham chiếu tên cũ. Terraform không tự tạo alias giữa hai output.

Ví dụ cấu hình cũ dùng:

```hcl
module.network.vpc_id
```

Nếu muốn chuyển sang `network_id`, có thể thêm output mới và giữ output cũ trong một giai đoạn chuyển tiếp:

```hcl
output "network_id" {
  description = "ID của mạng được module tạo"
  value       = aws_vpc.this.id
}

output "vpc_id" {
  description = "DEPRECATED: dùng network_id trong cấu hình mới"
  value       = aws_vpc.this.id
}
```

Terraform không có thuộc tính `deprecated` dành riêng cho output trong block này; ghi chú trong description và changelog giúp thông báo rõ việc chuyển đổi. Sau thời gian chuyển tiếp và theo chính sách phiên bản của module, có thể loại bỏ output cũ trong một bản phát hành major.

### 9.3. Đổi kiểu hoặc ý nghĩa output

Đổi từ string sang list, từ list sang map, đổi key của map hoặc đổi ý nghĩa của một output có thể làm người gọi lỗi hoặc nhận dữ liệu sai. Đây là thay đổi hợp đồng ngay cả khi tên output không đổi.

Ví dụ, nếu `private_subnet_ids` trước đây là `list(string)` nhưng sau đó đổi thành `map(string)`, biểu thức `module.network.private_subnet_ids[0]` của người gọi sẽ không còn hợp lệ. Hãy tạo output mới với tên thể hiện cấu trúc mới, cập nhật tài liệu và duy trì output cũ nếu cần giai đoạn chuyển đổi.

### 9.4. Xóa output

Chỉ xóa output sau khi đã xác định người dùng không còn phụ thuộc vào nó hoặc đã có lộ trình nâng cấp. Trước khi phát hành, tìm các tham chiếu trong cấu hình sử dụng module, ví dụ, kiểm thử và tài liệu của repository có liên quan trong phạm vi quy trình review của dự án.

Không nhầm thay đổi output với thay đổi địa chỉ resource. `moved` block hỗ trợ di chuyển địa chỉ resource hoặc module trong state; nó không tự chuyển tên output cũ thành output mới.

### 9.5. Gắn output với phiên bản module

Khi module được phát hành qua registry hoặc Git, người dùng nên ghim phiên bản hoặc revision đã review. Tài liệu phiên bản cần ghi rõ output mới, output đổi cấu trúc hoặc output bị loại bỏ.

Có thể áp dụng nguyên tắc tương thích:

| Thay đổi | Ảnh hưởng thường gặp | Cách phát hành nên cân nhắc |
|---|---|---|
| Thêm output mới | Mở rộng API | Minor version nếu theo SemVer |
| Sửa description cho rõ hơn | Không đổi giá trị hoặc ý nghĩa | Patch hoặc minor theo chính sách nhóm |
| Đổi tên output | Người gọi tham chiếu tên cũ bị lỗi | Giai đoạn chuyển tiếp rồi major version |
| Đổi kiểu hoặc cấu trúc output | Biểu thức bên gọi có thể lỗi hoặc sai dữ liệu | Output mới và kế hoạch chuyển đổi; major khi bỏ cũ |
| Xóa output | Cấu hình phụ thuộc output bị lỗi | Major version sau khi thông báo và chuyển đổi |

SemVer là quy ước quản lý phát hành; điều quan trọng là module phải mô tả rõ thay đổi và kiểm thử các ví dụ người dùng trước khi phát hành.

## 10. Tài liệu hóa output

README của module nên có bảng output được duy trì cùng code:

| Output | Kiểu dữ liệu dự kiến | Mô tả | Sensitive? |
|---|---|---|---|
| `vpc_id` | `string` | ID VPC được tạo | Không |
| `private_subnet_ids` | `list(string)` | ID các private subnet | Không |
| `private_subnet_ids_by_name` | `map(string)` | Map tên subnet sang ID | Không |
| `database_password` | `string` | Mật khẩu database | Có |

Kiểu trong bảng là kiểu dự kiến suy ra từ biểu thức `value`; Terraform không yêu cầu khai báo một thuộc tính `type` trong output block. Nếu output là object, tài liệu nên mô tả từng thuộc tính và kiểu tương ứng.

Với mỗi output, tài liệu nên nêu:

- Tên và mục đích sử dụng.
- Hình dạng dữ liệu và cách truy cập.
- Điều kiện để giá trị tồn tại hoặc có ý nghĩa.
- Quy tắc thứ tự hoặc key nếu là collection.
- Trạng thái sensitive và lưu ý về state.
- Thay đổi tương thích nếu output được đổi hoặc loại bỏ.

Ví dụ sử dụng trong README:

```hcl
module "network" {
  source  = "example/network/aws"
  version = "1.2.0"

  name     = "payments"
  vpc_cidr = "10.50.0.0/16"
}

module "application" {
  source = "./modules/application"

  subnet_ids = module.network.private_subnet_ids
}
```

Người đọc có thể hiểu cách nối module qua output mà không phải tìm tên resource nội bộ của module mạng.

## 11. Kiểm tra output

### 11.1. Dùng Terraform CLI

Sau khi apply root module, có thể xem tất cả output:

```bash
terraform output
```

Xem một output cụ thể:

```bash
terraform output network_id
```

Để lấy giá trị dạng chuỗi đơn giản cho script:

```bash
terraform output -raw network_id
```

Để nhận dữ liệu có cấu trúc:

```bash
terraform output -json
```

`-raw` phù hợp với giá trị scalar mà CLI có thể biểu diễn thành chuỗi; với list hoặc object, dùng JSON. Kết quả JSON bao gồm metadata như kiểu và trạng thái sensitive cùng giá trị. Coi đầu ra JSON như dữ liệu có thể chứa bí mật và không ghi vào log công khai.

### 11.2. Kiểm tra sau khi apply

Khi review output, kiểm tra:

- Giá trị có đúng resource hoặc dịch vụ dự kiến không?
- Tên, kiểu và cấu trúc có khớp tài liệu không?
- Collection có đúng số lượng, key và thứ tự đã cam kết không?
- Giá trị rỗng hoặc null có được xử lý đúng theo hợp đồng không?
- Output nhạy cảm có được đánh dấu và bảo vệ không?
- Module gọi có thể sử dụng output mà không cần truy cập resource nội bộ không?

Output là dữ liệu của module tại thời điểm state được cập nhật. Nếu hạ tầng thay đổi ngoài Terraform, output trong state có thể không phản ánh ngay thực tế cho đến khi refresh hoặc lần chạy tiếp theo cập nhật state.

### 11.3. Kiểm thử output trong module

Với Terraform 1.6 trở lên, native Terraform tests có thể kiểm tra output bằng assertion trong các `run` block. Ví dụ khái niệm:

```hcl
run "network_outputs_are_exposed" {
  command = plan

  assert {
    condition     = output.vpc_id != ""
    error_message = "vpc_id phải là chuỗi không rỗng."
  }
}
```

Để test này chạy được, cấu hình module và provider phải hỗ trợ `plan` trong môi trường test, và output phải xác định được ở giai đoạn plan. Nếu giá trị chỉ biết sau apply, dùng chiến lược test phù hợp và môi trường sandbox. Test có `command = apply` có thể tạo tài nguyên thật; hãy kiểm soát quyền, chi phí và cleanup.

### 11.4. Kiểm tra tương thích của ví dụ người dùng

Ví dụ trong `examples/` là một phần quan trọng của hợp đồng. Khi đổi output, chạy validate/plan cho ví dụ và kiểm tra các biểu thức tham chiếu `module.<name>.<output>`. Nếu một output đổi kiểu, ví dụ cũ có thể phát hiện lỗi ngay cả khi bản thân module vẫn validate thành công.

## 12. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Xuất toàn bộ resource object | Người gọi phụ thuộc vào chi tiết provider và cấu trúc nội bộ | Chỉ xuất thuộc tính cần thiết hoặc object tự thiết kế |
| Output tên chung chung | Người dùng khó hiểu giá trị đại diện cho gì | Dùng tên theo ý nghĩa như `vpc_id`, `service_endpoint` |
| Thiếu description | Người gọi không biết đơn vị, phạm vi hoặc điều kiện sử dụng | Viết description cho từng output công khai |
| Dùng list khi cần key ổn định | Người gọi phụ thuộc vào chỉ số và thứ tự | Dùng map với key có ý nghĩa |
| Đổi tên output không báo trước | Cấu hình gọi module bị lỗi | Thêm output mới, giữ output cũ trong giai đoạn chuyển đổi |
| Đổi kiểu nhưng giữ tên | Biểu thức bên gọi có thể lỗi hoặc nhận dữ liệu khác | Tạo output mới và phát hành theo chính sách tương thích |
| Quên đánh dấu sensitive khi tái xuất | Giá trị bí mật có thể lộ trong CLI | Đánh dấu sensitive ở mọi output công bố lại |
| Nghĩ sensitive mã hóa state | Bí mật vẫn nằm trong state hoặc plan | Mã hóa backend, phân quyền và bảo vệ artifact |
| Dùng depends_on quá nhiều | Đồ thị phụ thuộc phức tạp, giảm khả năng song song | Dựa vào tham chiếu value; chỉ khai báo dependency ẩn |
| Output mọi dữ liệu nội bộ | API phình to và khó duy trì | Chỉ công bố giá trị có người dùng rõ ràng |

## 13. Quy trình thiết kế và phát hành output

Có thể áp dụng trình tự sau khi xây dựng hoặc thay đổi module:

1. Xác định người dùng module cần thông tin nào để kết nối bước tiếp theo.
2. Chọn giá trị nhỏ nhất đáp ứng nhu cầu: scalar, list, map hoặc object.
3. Đặt tên output theo ý nghĩa công khai, không theo tên resource nội bộ.
4. Viết description nêu rõ nội dung, kiểu, đơn vị và điều kiện sử dụng.
5. Đánh dấu `sensitive` nếu giá trị không nên hiển thị trong CLI thông thường.
6. Tái xuất output qua root module nếu cấu hình cấp trên cần sử dụng.
7. Kiểm tra dependency và precondition; chỉ thêm `depends_on` khi có quan hệ ẩn thực sự.
8. Cập nhật README, ví dụ, test và changelog.
9. Đánh giá thay đổi có tương thích với người dùng phiên bản trước không.
10. Chạy fmt, validate, test và plan trong môi trường phù hợp trước khi phát hành.

## 14. Checklist review hợp đồng output

- [ ] Mỗi output có tên phản ánh ý nghĩa mà người dùng module cần.
- [ ] Mỗi output công khai có description đầy đủ.
- [ ] `value` chỉ công bố thuộc tính cần thiết, không xuất toàn bộ resource nếu không có lý do.
- [ ] Kiểu dữ liệu và cấu trúc collection/object được mô tả rõ.
- [ ] Quy tắc key, thứ tự, giá trị rỗng và null được xác định.
- [ ] Output child module được tái xuất qua root module khi bên gọi cần.
- [ ] Output nhạy cảm được đánh dấu `sensitive = true` ở các tầng công bố.
- [ ] State, plan, JSON output và log được bảo vệ phù hợp.
- [ ] `precondition` diễn đạt một điều kiện có ý nghĩa nếu cần.
- [ ] `depends_on` chỉ dùng cho dependency ẩn mà biểu thức value chưa thể hiện.
- [ ] Thay đổi tên, kiểu hoặc ý nghĩa output đã được đánh giá về tương thích.
- [ ] README, examples, tests và changelog phản ánh hợp đồng hiện tại.

## 15. Câu hỏi tự đánh giá

1. Output của child module được module cha truy cập bằng cú pháp nào?
2. Vì sao root module phải tái xuất output nếu người dùng cấp trên cần đọc giá trị từ module con?
3. Khi nào nên chọn list, map hoặc object cho output?
4. Vì sao không nên xuất toàn bộ resource object?
5. `sensitive = true` bảo vệ output theo cách nào và không bảo vệ điều gì?
6. Khi nào cần output precondition hoặc `depends_on`?
7. Vì sao đổi tên output có thể là thay đổi phá vỡ tương thích?
8. Làm thế nào để chuyển người dùng từ output cũ sang output mới?
9. Những phần nào cần được kiểm tra khi output thay đổi cấu trúc?

Người học sẵn sàng thiết kế giao diện module khi có thể chọn các output tối thiểu nhưng đủ dùng, mô tả chính xác kiểu và ý nghĩa, bảo vệ dữ liệu nhạy cảm, và lập kế hoạch thay đổi mà không làm người dùng module bất ngờ.
