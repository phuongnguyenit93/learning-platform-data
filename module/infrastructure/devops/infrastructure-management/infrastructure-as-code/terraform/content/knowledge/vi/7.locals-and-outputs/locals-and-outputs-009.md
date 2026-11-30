# Tránh công bố toàn bộ đối tượng tài nguyên khi chỉ cần một số thuộc tính

## 1. Vì sao không nên xuất toàn bộ resource object?

Trong Terraform, tham chiếu đến một resource như `aws_instance.web` biểu diễn đối tượng resource với nhiều thuộc tính, gồm giá trị cấu hình, giá trị do provider tính toán và có thể cả thông tin nhạy cảm. Nếu dùng trực tiếp toàn bộ đối tượng làm output, module có thể vô tình công bố nhiều dữ liệu hơn consumer thực sự cần.

Ví dụ, một module tạo máy chủ có thể chỉ cần cung cấp ID và địa chỉ IP riêng cho root module. Nếu output toàn bộ `aws_instance.web`, consumer sẽ phụ thuộc vào một tập thuộc tính rộng hơn, bao gồm cả những trường có thể thay đổi theo provider version hoặc chứa dữ liệu không nên chia sẻ.

Thiết kế output tốt nên trả lời rõ:

- Consumer cần thông tin nào để tiếp tục công việc?
- Thuộc tính nào ổn định và có ý nghĩa với người dùng module?
- Có thuộc tính nào nhạy cảm hoặc chỉ dùng nội bộ không?
- Nếu schema resource/provider thay đổi, output contract có bị ảnh hưởng không?

Nguyên tắc thực hành là công bố giao diện nhỏ, có tên rõ nghĩa và chỉ chứa các thuộc tính cần thiết. Điều này giảm coupling, giới hạn dữ liệu đi qua ranh giới module và giúp nâng cấp module dễ kiểm soát hơn.

## 2. Resource reference là một đối tượng có nhiều thuộc tính

Một resource block:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = var.subnet_id
}
```

Có thể được tham chiếu trong expression bằng địa chỉ `aws_instance.web`. Giá trị này là object với các thuộc tính được provider/resource schema định nghĩa, chẳng hạn `id`, `arn`, `private_ip`, `public_ip`, `instance_type` và nhiều trường khác.

Không phải mọi thuộc tính đều có giá trị ngay trong giai đoạn plan. Một số giá trị được provider trả về sau khi tạo resource và chỉ biết sau apply. Một số thuộc tính cũng có thể là nested object hoặc collection.

Khi viết:

```hcl
output "web_instance" {
  value = aws_instance.web
}
```

output nhận toàn bộ object mà resource reference cung cấp. Consumer có thể bắt đầu tham chiếu đến các trường không được module chủ ý hỗ trợ như một phần API công khai. Khi resource schema thay đổi, output object rộng cũng có thể làm thay đổi giao diện downstream.

## 3. Chỉ xuất các thuộc tính cần thiết

Nếu consumer chỉ cần ID và địa chỉ IP riêng, hãy chọn đúng hai thuộc tính:

```hcl
output "web_instance_id" {
  description = "ID của máy chủ web"
  value       = aws_instance.web.id
}

output "web_private_ip" {
  description = "Địa chỉ IP riêng của máy chủ web"
  value       = aws_instance.web.private_ip
}
```

Hai output này mô tả rõ thông tin được cung cấp. Consumer không phụ thuộc vào toàn bộ schema `aws_instance` và không nhận các trường không liên quan.

Nếu cần một nhóm thuộc tính có quan hệ, có thể trả về object được chọn lọc:

```hcl
output "web_connection_info" {
  description = "Thông tin không nhạy cảm cần cho bước cấu hình tiếp theo"
  value = {
    instance_id = aws_instance.web.id
    private_ip  = aws_instance.web.private_ip
    subnet_id   = aws_instance.web.subnet_id
  }
}
```

Object này vẫn là một output, nhưng chỉ chứa các trường module chủ động hỗ trợ. Khi thêm hoặc bỏ thuộc tính, hãy đánh giá ảnh hưởng đến consumer như một thay đổi API.

## 4. Phân biệt locals và outputs

`locals` dùng để đặt tên cho biểu thức hoặc giá trị trung gian bên trong một module. Output dùng để công bố một giá trị ra ngoài module hoặc hiển thị ở root module.

```hcl
locals {
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
  }

  web_summary = {
    id         = aws_instance.web.id
    private_ip = aws_instance.web.private_ip
  }
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
  tags          = local.common_tags
}

output "web_summary" {
  value = local.web_summary
}
```

`local.web_summary` chỉ là tên nội bộ trong module. Consumer không thể tham chiếu trực tiếp `local.web_summary` từ root module khác. Consumer chỉ truy cập giá trị được công bố qua `module.<name>.<output_name>`.

Không cần tạo output cho mọi local. Chỉ tạo output khi một consumer thực sự cần sử dụng giá trị đó. Nếu giá trị chỉ phục vụ biểu thức nội bộ, giữ nó trong locals để không mở rộng public interface.

## 5. Thiết kế output như một hợp đồng module

Output là một phần public API của module. Khi root module gọi child module, nó chỉ nên dựa vào các output được tài liệu hóa.

Ví dụ child module:

```hcl
module "network" {
  source = "./modules/network"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = module.network.application_subnet_id
}
```

Root module sử dụng output `application_subnet_id`, không cần biết module mạng tạo resource nội bộ có tên gì, dùng bao nhiêu subnet hay provider schema có thêm thuộc tính nào.

Một output contract tốt thường có:

- Tên mô tả ý nghĩa nghiệp vụ, không chỉ lặp tên resource nội bộ.
- Kiểu dữ liệu rõ ràng và ổn định.
- Description giải thích nội dung, đơn vị và điều kiện có giá trị.
- Chỉ chứa trường cần thiết cho consumer.
- Không đưa secret vào output nếu có thể truyền reference hoặc để workload lấy secret lúc runtime.
- Được kiểm thử qua root module/example để phát hiện thay đổi phá vỡ tương thích.

## 6. Tránh output object phụ thuộc quá chặt vào provider schema

Provider có thể bổ sung, đổi hoặc loại bỏ thuộc tính theo phiên bản. Nếu module xuất toàn bộ resource object, consumer có thể bắt đầu dựa vào bất kỳ trường nào đang tình cờ có mặt.

Ví dụ không nên dùng làm public contract:

```hcl
output "database" {
  value = aws_db_instance.main
}
```

Consumer sau đó có thể tham chiếu `module.database.database.endpoint`, `module.database.database.password`, `module.database.database.tags_all` hoặc một trường provider-specific khác. Module đã vô tình chuyển schema nội bộ thành API công khai.

Thay vào đó, chọn các thuộc tính có ý nghĩa với người dùng:

```hcl
output "database_endpoint" {
  description = "Hostname endpoint của database"
  value       = aws_db_instance.main.address
}

output "database_port" {
  description = "Cổng kết nối database"
  value       = aws_db_instance.main.port
}

output "database_resource_id" {
  description = "Định danh resource database trên cloud"
  value       = aws_db_instance.main.id
}
```

Các thuộc tính cụ thể phụ thuộc resource/provider version. Hãy xác nhận tên và kiểu trong tài liệu provider đang dùng. Public output nên giữ ngữ nghĩa ổn định ngay cả khi cách triển khai nội bộ thay đổi.

## 7. Không xuất secret chỉ vì resource có thuộc tính đó

Một resource có thể chứa password, token, connection string hoặc thông tin xác thực. Không nên xuất toàn bộ object chỉ để consumer lấy một trường không nhạy cảm.

Ví dụ, thay vì:

```hcl
output "database" {
  value = aws_database_instance.main
}
```

hãy xuất riêng endpoint và port nếu đó là thông tin consumer cần:

```hcl
output "database_connection_target" {
  value = {
    host = aws_database_instance.main.address
    port = aws_database_instance.main.port
  }
}
```

Nếu thật sự phải xuất một giá trị nhạy cảm, đánh dấu output là sensitive:

```hcl
output "database_password" {
  description = "Mật khẩu database; chỉ consumer được cấp quyền mới được truy cập"
  value       = aws_database_instance.main.password
  sensitive   = true
}
```

`sensitive = true` che giá trị trong một số hiển thị CLI, nhưng không mã hóa state hoặc loại giá trị khỏi state. Người có quyền đọc state hoặc dùng `terraform output -json`/`-raw` có thể truy cập giá trị. Tốt hơn là không chuyển password qua output; hãy xuất ARN/secret reference và để ứng dụng lấy secret trực tiếp từ secret manager bằng workload identity.

## 8. Chọn cấu trúc output cho một resource đơn

Với một resource đơn, có thể xuất các scalar riêng biệt hoặc một object có schema rõ ràng. Chọn dựa trên cách consumer sử dụng.

Các output riêng:

```hcl
output "load_balancer_dns_name" {
  value = aws_lb.app.dns_name
}

output "load_balancer_zone_id" {
  value = aws_lb.app.zone_id
}
```

Object có chọn lọc:

```hcl
output "load_balancer_info" {
  value = {
    dns_name = aws_lb.app.dns_name
    zone_id  = aws_lb.app.zone_id
  }
}
```

Các output riêng phù hợp khi consumer chỉ dùng từng giá trị độc lập. Object phù hợp khi các trường tạo thành một hợp đồng có ý nghĩa chung và thường được tiêu thụ cùng nhau. Tránh output object chỉ là bản sao toàn bộ resource.

## 9. Chọn thuộc tính từ resource dùng count

Resource dùng `count` tạo collection dạng list. Có thể dùng splat expression để lấy một thuộc tính từ mọi instance:

```hcl
resource "aws_instance" "worker" {
  count         = var.worker_count
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_ids[count.index]
}

output "worker_instance_ids" {
  description = "Danh sách ID máy chủ worker"
  value       = aws_instance.worker[*].id
}

output "worker_private_ips" {
  description = "Danh sách IP riêng theo thứ tự count index"
  value       = aws_instance.worker[*].private_ip
}
```

Output trả về list các scalar, không trả toàn bộ object của từng instance. Consumer vẫn cần hiểu thứ tự list gắn với index của `count`; nếu cần định danh ổn định theo khóa nghiệp vụ, cân nhắc `for_each`.

## 10. Chọn thuộc tính từ resource dùng for_each

Resource dùng `for_each` tạo map instance theo key. Có thể dùng `for` expression để tạo map output chỉ gồm các trường cần thiết:

```hcl
resource "aws_instance" "app" {
  for_each      = var.applications
  ami           = var.ami_id
  instance_type = each.value.instance_type
  subnet_id     = each.value.subnet_id
}

output "application_instance_ids" {
  description = "Map ID theo khóa ứng dụng"
  value = {
    for name, instance in aws_instance.app :
    name => instance.id
  }
}

output "application_endpoints" {
  description = "Map địa chỉ riêng theo khóa ứng dụng"
  value = {
    for name, instance in aws_instance.app :
    name => instance.private_ip
  }
}
```

Consumer nhận map có key ổn định và giá trị đã chọn lọc. Khi thêm hoặc xóa ứng dụng, map phản ánh tập instance hiện tại mà không buộc consumer hiểu resource object đầy đủ.

## 11. Chuẩn hóa output bằng local value

Khi cần tạo nhiều output liên quan, dùng locals để chuẩn hóa biểu thức:

```hcl
locals {
  application_summary = {
    for name, instance in aws_instance.app :
    name => {
      id         = instance.id
      private_ip = instance.private_ip
      subnet_id  = instance.subnet_id
    }
  }
}

output "application_summary" {
  description = "Thông tin chọn lọc cho các ứng dụng"
  value       = local.application_summary
}
```

Local `application_summary` tập hợp đúng ba trường cần thiết. Nếu nhiều output cần dùng chung biểu thức, local giúp tránh lặp logic. Không đưa các trường chỉ phục vụ debug hoặc nội bộ vào local được công bố.

## 12. Dùng output để tạo dependency giữa module

Output giúp module khác nhận dữ liệu cần thiết mà không truy cập trực tiếp resource nội bộ.

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  subnet_id = module.network.application_subnet_id
}
```

Tham chiếu `module.network.application_subnet_id` tạo dependency graph ngầm giữa module application và output của module network. Terraform có thể xác định thứ tự cần thiết mà không cần thêm `depends_on` nếu dependency đã được thể hiện qua expression.

Không xuất toàn bộ `aws_subnet.application` chỉ để module khác lấy `id`. Một output scalar `application_subnet_id` đủ để tạo dependency và giảm coupling với schema resource.

## 13. Output không phải là data access control

Chỉ xuất một số thuộc tính giúp giảm bề mặt API, nhưng không làm các thuộc tính còn lại biến mất khỏi Terraform state. Terraform vẫn cần lưu dữ liệu resource để quản lý vòng đời, refresh và lập plan.

Do đó:

- Output tối thiểu giúp consumer chỉ nhìn thấy các giá trị được module công bố.
- State backend vẫn có thể chứa nhiều thuộc tính hơn output.
- Người có quyền đọc state có thể thấy dữ liệu không được xuất qua output.
- `sensitive` không thay thế encryption, backend access control hoặc secret manager.
- Không dùng output như cơ chế phân quyền giữa các team.

Nếu yêu cầu là ngăn một nhóm đọc thuộc tính nhạy cảm trong state, cần tách state/backend và quyền truy cập theo ranh giới phù hợp, hoặc thay đổi kiến trúc để secret không đi qua Terraform state. Chỉ thu hẹp output không giải quyết được quyền đọc state.

## 14. Giữ output contract ổn định khi refactor

Khi thay đổi cấu trúc resource bên trong module, cố gắng giữ nguyên tên và ý nghĩa output công khai. Ví dụ module có thể chuyển từ một resource đơn sang `for_each`, nhưng vẫn giữ output `application_instance_ids` dưới dạng map theo key ổn định.

Trước khi thay đổi output:

1. Tìm các consumer trong root module và module khác.
2. Kiểm tra tên, kiểu và cấu trúc giá trị mà consumer đang tham chiếu.
3. Xác định thay đổi có breaking hay không.
4. Nếu cần đổi tên, có thể giữ output cũ trong giai đoạn chuyển tiếp.
5. Cập nhật examples, README và upgrade guide.
6. Chạy validate/test/plan ở các consumer đại diện.

Xóa output hoặc đổi kiểu từ string sang object có thể làm cấu hình downstream không validate. Thay đổi thứ tự list hoặc key của map cũng có thể làm consumer xử lý sai dù Terraform vẫn chạy thành công.

## 15. Kiểm thử output bằng Terraform test

Terraform test có thể kiểm tra output để bảo đảm module chỉ trả về dữ liệu được chọn lọc. Ví dụ:

```hcl
run "exposes_only_required_instance_fields" {
  command = apply

  variables {
    ami_id        = "ami-0123456789abcdef0"
    instance_type = "t3.small"
    subnet_id     = "subnet-0123456789abcdef0"
  }

  assert {
    condition     = output.web_instance_id != null
    error_message = "Module phải công bố ID máy chủ web."
  }
}
```

Đây là ví dụ integration test; resource và output cần tồn tại trong module thực tế. Vì assertion kiểm tra ID được provider cấp, test dùng `command = apply` để giá trị được xác định sau khi tạo resource. Chỉ chạy kiểu test này trong account/project sandbox, với quyền giới hạn và cleanup được kiểm tra. Với mock provider, có thể kiểm tra biểu thức và shape của output mà không gọi API cloud; khi dùng `command = plan`, hãy assert các giá trị đã biết trong plan thay vì yêu cầu một computed ID phải có giá trị trước apply.

Ngoài Terraform test, nên có một example root module tham chiếu các output công khai. Nếu output đổi tên hoặc kiểu, example sẽ giúp phát hiện consumer bị ảnh hưởng.

## 16. Output cho dữ liệu tùy chọn và null

Một số resource chỉ được tạo khi điều kiện đúng. Output cần xử lý trường hợp không có instance để tránh tham chiếu index không tồn tại.

Ví dụ:

```hcl
resource "aws_eip" "optional" {
  count  = var.create_eip ? 1 : 0
  domain = "vpc"
}

output "optional_eip_public_ip" {
  description = "Địa chỉ IP công cộng nếu EIP được tạo"
  value       = one(aws_eip.optional[*].public_ip)
}
```

`one` trả về phần tử duy nhất nếu collection có một phần tử và trả `null` nếu collection rỗng; nếu có nhiều hơn một phần tử thì biểu thức báo lỗi. Chỉ dùng khi logic bảo đảm số lượng là không hoặc một.

Với `for_each`, output map rỗng là một kết quả hợp lệ nếu không có instance. Hãy tài liệu hóa khi nào output có thể là `null`, list rỗng hoặc map rỗng để consumer xử lý đúng.

## 17. Đặt tên và mô tả output dễ hiểu

Tên output nên mô tả giá trị công bố và ngữ cảnh sử dụng. Ví dụ:

| Tên nên dùng | Tên khó hiểu |
| --- | --- |
| `application_subnet_id` | `subnet` |
| `database_endpoint` | `db` |
| `worker_instance_ids` | `instances` |
| `load_balancer_dns_name` | `lb_value` |
| `private_zone_name_servers` | `result` |

Description nên nói rõ:

- Giá trị đại diện cho điều gì.
- Đơn vị hoặc định dạng nếu cần.
- Giá trị có thể null/rỗng trong điều kiện nào.
- Có nhạy cảm hoặc hạn chế consumer không.
- Có phải định danh ổn định để tham chiếu từ module khác không.

Không cần đưa mọi chi tiết provider vào description. Hãy mô tả contract mà consumer cần biết và liên kết tới tài liệu module nếu có hướng dẫn sử dụng dài hơn.

## 18. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| `value = aws_instance.web` | Công bố toàn bộ resource object và mở rộng coupling | Chọn `id`, `private_ip` hoặc object có schema tối thiểu |
| Xuất resource object có thuộc tính nhạy cảm | Consumer có thể truy cập dữ liệu không cần thiết | Không xuất secret; dùng secret reference hoặc runtime retrieval |
| Nghĩ output tối thiểu làm state nhỏ lại | State vẫn lưu dữ liệu resource cần quản lý | Bảo vệ backend/state độc lập |
| Tạo output cho mọi local | Public interface phình to và khó duy trì | Chỉ xuất giá trị có consumer thực sự cần |
| Dùng list index không ổn định | Consumer có thể gắn nhầm giá trị khi thứ tự thay đổi | Dùng map với `for_each` key ổn định khi phù hợp |
| Đổi output name/type không đánh giá consumer | Root module downstream không validate hoặc xử lý sai | Kiểm tra consumer, SemVer và upgrade guide |
| Xuất secret chỉ vì provider có thuộc tính | Tăng đường đi của secret qua state/plan/output | Dùng secret manager và workload identity |
| Dùng output như cơ chế authorization | Người đọc state vẫn có thể thấy dữ liệu | Phân quyền backend/state và tách ranh giới bảo mật |

## 19. Checklist thiết kế output tối thiểu

- [ ] Mỗi output có consumer và mục đích rõ ràng.
- [ ] Không dùng toàn bộ resource object làm output mặc định.
- [ ] Chỉ chọn các thuộc tính cần thiết và có ngữ nghĩa ổn định.
- [ ] Dùng object/map có schema chủ động nếu cần nhóm nhiều giá trị.
- [ ] Resource `count`/`for_each` được chuyển thành list/map các thuộc tính cần thiết.
- [ ] Output tùy chọn xử lý rõ `null`, list rỗng hoặc map rỗng.
- [ ] Secret không được công bố nếu consumer có thể lấy trực tiếp từ secret manager.
- [ ] Output nhạy cảm được đánh dấu `sensitive` khi thực sự cần, nhưng state vẫn được bảo vệ riêng.
- [ ] Locals chỉ giữ logic nội bộ; outputs là public contract có tài liệu.
- [ ] Đã kiểm tra consumer trước khi đổi tên, kiểu hoặc cấu trúc output.
- [ ] Examples và Terraform tests kiểm tra output contract.
- [ ] Backend/state access control không dựa vào output để bảo vệ dữ liệu.

## 20. Kết luận

Tham chiếu resource như `aws_instance.web` là một object có nhiều thuộc tính. Đưa trực tiếp object đó vào output có thể công bố nhiều dữ liệu hơn consumer cần và làm public API phụ thuộc chặt vào schema provider. Hãy chọn thuộc tính cụ thể như ID, endpoint hoặc private IP; nếu cần nhóm giá trị, tạo object/map có schema tối thiểu và ổn định.

Locals phù hợp cho biểu thức nội bộ, còn outputs là hợp đồng công khai giữa module với consumer. Output tối thiểu giảm coupling và đường truyền dữ liệu, nhưng không loại các thuộc tính khác khỏi state. Vì vậy, vẫn phải bảo vệ backend/state và tránh đưa secret vào output. Kiểm thử output contract qua examples và Terraform test giúp phát hiện thay đổi phá vỡ tương thích trước khi phát hành module.
