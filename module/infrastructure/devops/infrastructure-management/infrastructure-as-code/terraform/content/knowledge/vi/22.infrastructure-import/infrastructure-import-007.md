# Nhập tài nguyên nằm trong module hoặc có count, for_each

## 1. Vì sao cần nhập tài nguyên theo đúng địa chỉ?

Trong nhiều môi trường, tài nguyên cloud đã tồn tại trước khi nhóm bắt đầu quản lý bằng Terraform. Khi đưa chúng vào một module hoặc chuyển cấu hình từ resource đơn lẻ sang `count`/`for_each`, Terraform cần biết chính xác resource instance nào trong cấu hình đại diện cho đối tượng đang tồn tại.

Terraform nhận diện mỗi instance bằng một resource address. Khi resource nằm trong module, address bao gồm đường dẫn module. Khi resource hoặc module dùng `count`, address có chỉ số; khi dùng `for_each`, address có khóa. Nếu nhập sai address, Terraform có thể ghi nhận đối tượng vào sai instance và lần plan tiếp theo đề xuất cập nhật, thay thế hoặc xóa tài nguyên ngoài ý muốn.

Mục tiêu của import là gắn một đối tượng thực tế vào đúng resource instance trong state. Import không tự tạo cấu hình HCL, không tự chuyển tài nguyên sang kiến trúc mới và không chứng minh cấu hình hiện tại khớp với đối tượng. Sau khi nhập, cần chạy plan để kiểm tra sự khác biệt giữa cấu hình, state và tài nguyên thật.

## 2. Hai cách nhập tài nguyên: import block và CLI

Terraform hỗ trợ hai cách thường dùng:

| Cách | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| `import` block | Khai báo địa chỉ và ID trong HCL; có thể review qua `terraform plan` rồi `apply` | Nhiều tài nguyên, cần quy trình khai báo, review và audit rõ ràng |
| `terraform import` CLI | Nhập trực tiếp một resource instance vào state bằng lệnh | Thao tác thủ công có kiểm soát hoặc quy trình migration nhỏ |

Import block được hỗ trợ từ Terraform 1.5.0. `for_each` trong import block được hỗ trợ từ Terraform 1.7.0. Lệnh CLI `terraform import` có từ các phiên bản Terraform trước đó và vẫn hữu ích cho thao tác đơn lẻ.

Ví dụ import block:

```hcl
import {
  to = aws_instance.app
  id = "i-0123456789abcdef0"
}
```

Ví dụ CLI:

```bash
terraform import aws_instance.app i-0123456789abcdef0
```

Trong cả hai trường hợp, `aws_instance.app` phải là địa chỉ của resource đã được khai báo trong cấu hình. ID phải theo định dạng import mà provider yêu cầu cho resource type đó.

## 3. Cấu hình resource trước khi import

Trước khi nhập, cần có resource block mô tả loại tài nguyên muốn quản lý. Ví dụ:

```hcl
resource "aws_instance" "app" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.small"

  tags = {
    Name = "catalog-app"
  }
}
```

Sau đó mới khai báo import tương ứng. Với import block, có thể đặt block trong root module và trỏ tới resource ở root hoặc module con. Resource block đích phải tồn tại trong cấu hình được Terraform nạp.

Với CLI import, Terraform không tự sinh cấu hình HCL. Nếu chỉ nhập vào state mà không có resource block tương ứng, lần plan tiếp theo có thể đề xuất tạo hoặc xóa đối tượng theo cấu hình hiện có. Hãy chuẩn bị cấu hình phù hợp trước, sau đó import và review plan.

Không dùng `data` source thay cho managed resource nếu mục tiêu là Terraform quản lý vòng đời tài nguyên. Data source chỉ đọc thông tin; import gắn đối tượng vào một resource instance được quản lý.

## 4. Hiểu cấu trúc resource address trong module

Một resource address trong module có dạng tổng quát:

```text
module.<module_call>.<resource_type>.<resource_name>
```

Ví dụ:

```text
module.network.aws_vpc.main
```

Địa chỉ này chỉ đến resource `aws_vpc.main` bên trong module call `network`. Nếu module có module con, mỗi cấp được thêm vào đường dẫn:

```text
module.network.module.subnets.aws_subnet.private
```

Đường dẫn address dựa trên tên module call trong root/module cha, không dựa trên tên thư mục chứa module source. Nếu module call được đổi tên, address state cũng thay đổi.

## 5. Nhập resource nằm trong module con

Giả sử root module gọi một module mạng:

```hcl
module "network" {
  source = "./modules/network"

  name       = "catalog-prod"
  cidr_block = "10.80.0.0/16"
}
```

Trong `modules/network/main.tf`, resource được khai báo:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.cidr_block

  tags = {
    Name = var.name
  }
}
```

Địa chỉ đầy đủ của resource là:

```text
module.network.aws_vpc.main
```

Import block được khai báo trong root module, kể cả khi resource đích nằm trong module con. Root module có thể nhập tài nguyên hiện hữu bằng import block:

```hcl
import {
  to = module.network.aws_vpc.main
  id = "vpc-0123456789abcdef0"
}
```

Hoặc dùng CLI:

```bash
terraform import module.network.aws_vpc.main vpc-0123456789abcdef0
```

Import block nằm trong cấu hình root module, còn `to` trỏ đến resource được khai báo bên trong module. Nếu module source chưa khai báo resource đích, cần điều chỉnh module hoặc chọn module có resource phù hợp trước khi import.

## 6. Địa chỉ khi module call có count

Nếu module call sử dụng `count`, mỗi module instance có chỉ số ngay sau tên module:

```hcl
module "network" {
  count  = length(var.environments)
  source = "./modules/network"

  name       = var.environments[count.index].name
  cidr_block = var.environments[count.index].cidr_block
}
```

Giả sử cần nhập VPC vào module instance thứ hai, địa chỉ là:

```text
module.network[1].aws_vpc.main
```

Import block:

```hcl
import {
  to = module.network[1].aws_vpc.main
  id = "vpc-0123456789abcdef0"
}
```

CLI:

```bash
terraform import 'module.network[1].aws_vpc.main' vpc-0123456789abcdef0
```

Chỉ số module bắt đầu từ `0`. Địa chỉ `[1]` tương ứng với module instance thứ hai. Giá trị `count` phải tạo ra instance ở chỉ số đó trong cấu hình hiện tại; không thể nhập vào một chỉ số không tồn tại.

Nếu module bên trong cũng có resource dùng `count`, địa chỉ có cả hai chỉ số:

```text
module.network[1].aws_subnet.private[0]
```

Chỉ số đầu tiên chọn module instance; chỉ số cuối chọn resource instance bên trong module.

## 7. Địa chỉ khi module call có for_each

Khi module call dùng `for_each`, địa chỉ module chứa khóa map/set:

```hcl
module "network" {
  for_each = var.environments
  source   = "./modules/network"

  name       = each.key
  cidr_block = each.value.cidr_block
}
```

Nếu module instance có khóa `prod`, resource VPC bên trong có địa chỉ:

```text
module.network["prod"].aws_vpc.main
```

Import block:

```hcl
import {
  to = module.network["prod"].aws_vpc.main
  id = "vpc-0123456789abcdef0"
}
```

CLI:

```bash
terraform import 'module.network["prod"].aws_vpc.main' vpc-0123456789abcdef0
```

Khóa phải tồn tại trong tập khóa của `for_each` ở cấu hình hiện tại. Nếu đổi khóa `prod` thành `production`, địa chỉ state thay đổi; cần đánh giá migration address riêng thay vì xem đó là cùng một chuỗi tùy ý.

## 8. Nhập resource có count

Khi resource block dùng `count`, mỗi instance được nhận diện bằng chỉ số:

```hcl
resource "aws_instance" "app" {
  count = length(var.instances)

  ami           = var.ami_id
  instance_type = var.instances[count.index].instance_type

  tags = {
    Name = var.instances[count.index].name
  }
}
```

Nếu cần nhập máy chủ thứ nhất, địa chỉ là `aws_instance.app[0]`. Import block:

```hcl
import {
  to = aws_instance.app[0]
  id = "i-0123456789abcdef0"
}
```

CLI:

```bash
terraform import 'aws_instance.app[0]' i-0123456789abcdef0
```

Với resource nằm trong module, thêm module path vào trước resource address. Ví dụ `module.compute.aws_instance.app[0]`.

`count` tạo dãy instance liên tục từ `0` đến `count - 1`. Nếu danh sách có thể chèn, xóa hoặc sắp xếp lại phần tử, chỉ số có thể đại diện cho một đối tượng khác ở lần plan sau. Hãy bảo đảm thứ tự dữ liệu khớp với các instance cần nhập và đánh giá việc dùng `for_each` với khóa ổn định nếu mỗi đối tượng có danh tính riêng.

## 9. Nhập resource có for_each

Với `for_each`, mỗi instance được nhận diện bằng khóa map hoặc phần tử set:

```hcl
resource "aws_instance" "app" {
  for_each = var.instances

  ami           = var.ami_id
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
```

Nếu khóa là `web`, địa chỉ resource là:

```text
aws_instance.app["web"]
```

Import block:

```hcl
import {
  to = aws_instance.app["web"]
  id = "i-0123456789abcdef0"
}
```

CLI:

```bash
terraform import 'aws_instance.app["web"]' i-0123456789abcdef0
```

Với resource nằm trong module for_each, địa chỉ có cả module key và resource key:

```text
module.network["prod"].aws_subnet.private["app"]
```

Khóa `prod` chọn module instance; khóa `app` chọn resource instance bên trong module. Cả hai khóa phải có trong cấu hình.

## 10. Dùng for_each trong import block để nhập nhiều instance

Từ Terraform 1.7.0, import block hỗ trợ `for_each`. Cách này giúp mô tả nhiều lần nhập bằng một block thay vì viết lặp từng block.

Ví dụ biến đầu vào và resource:

```hcl
variable "instances" {
  type = map(object({
    instance_type = string
    import_id     = string
  }))
}

resource "aws_instance" "app" {
  for_each = var.instances

  ami           = var.ami_id
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
```

Import block dùng cùng tập khóa:

```hcl
import {
  for_each = var.instances

  to = aws_instance.app[each.key]
  id = each.value.import_id
}
```

Ví dụ `terraform.tfvars`:

```hcl
instances = {
  web = {
    instance_type = "t3.small"
    import_id     = "i-0123456789abcdef0"
  }
  worker = {
    instance_type = "t3.medium"
    import_id     = "i-0abcdef0123456789"
  }
}
```

Terraform tạo một lần import cho mỗi khóa đã biết trong `var.instances`. Các khóa và giá trị cần thiết để tính `for_each`, địa chỉ đích và ID phải xác định được trong giai đoạn plan. Không dùng danh sách hoặc map được tạo ra từ thuộc tính chỉ biết sau apply cho việc xác định các địa chỉ import.

Không nên đưa credential hoặc secret vào map import. ID tài nguyên thường là định danh cần thiết, nhưng vẫn cần xem xét chính sách dữ liệu và quyền truy cập của tệp biến.

## 11. Kết hợp module for_each với import for_each

Giả sử root module tạo nhiều module instance theo môi trường, mỗi module chứa một VPC:

```hcl
variable "networks" {
  type = map(object({
    cidr_block = string
    vpc_id     = string
  }))
}

module "network" {
  for_each = var.networks
  source   = "./modules/network"

  name       = each.key
  cidr_block = each.value.cidr_block
}
```

Có thể nhập VPC cho từng module instance bằng:

```hcl
import {
  for_each = var.networks

  to = module.network[each.key].aws_vpc.main
  id = each.value.vpc_id
}
```

Ở đây `each.key` chọn module instance, còn resource đích là `aws_vpc.main` bên trong module đó. Nếu resource bên trong module cũng có `for_each`, địa chỉ cần thêm khóa resource tương ứng, ví dụ:

```text
module.network["prod"].aws_subnet.private["application"]
```

Hãy phân biệt khóa dùng để chọn module instance với khóa dùng để chọn resource instance. Nhầm vị trí hai khóa sẽ khiến Terraform trỏ đến address không tồn tại hoặc không đúng đối tượng cần nhập.

## 12. Kết hợp count ở module và resource

Địa chỉ có thể chứa nhiều chỉ số khi module call và resource đều dùng `count`:

```text
module.network[0].aws_subnet.private[1]
```

Trong địa chỉ này:

- `module.network[0]` chọn module instance đầu tiên.
- `aws_subnet.private[1]` chọn subnet instance thứ hai bên trong module đó.

Import block:

```hcl
import {
  to = module.network[0].aws_subnet.private[1]
  id = "subnet-0123456789abcdef0"
}
```

Trước khi nhập, kiểm tra cả hai cấp `count` đều tạo ra index tương ứng. Nếu module hoặc resource có count bằng `0`, địa chỉ instance không tồn tại và không thể dùng làm đích import.

## 13. Bảng tra cứu vị trí index và key

| Cấu hình | Resource address | Thành phần được chọn |
| --- | --- | --- |
| Resource đơn trong root | `aws_vpc.main` | Resource instance duy nhất |
| Resource count | `aws_vpc.main[0]` | Instance theo chỉ số |
| Resource for_each | `aws_vpc.main["prod"]` | Instance theo khóa |
| Resource trong module | `module.network.aws_vpc.main` | Resource trong module call |
| Module count | `module.network[0].aws_vpc.main` | Module instance theo chỉ số |
| Module for_each | `module.network["prod"].aws_vpc.main` | Module instance theo khóa |
| Module và resource cùng count | `module.network[0].aws_subnet.private[1]` | Chỉ số ở cả hai cấp |
| Module và resource cùng for_each | `module.network["prod"].aws_subnet.private["app"]` | Khóa ở cả hai cấp |

Địa chỉ đầy đủ là yếu tố quyết định Terraform ghi đối tượng vào đâu trong state. Trước khi import, hãy kiểm tra địa chỉ bằng cấu hình và cách Terraform hiển thị resource hiện tại.

## 14. Dùng terraform import CLI cho địa chỉ có index/key

Lệnh CLI có dạng:

```bash
terraform import ADDRESS ID
```

Ví dụ import resource có `for_each` trong module:

```bash
terraform import 'module.network["prod"].aws_subnet.private["app"]' subnet-0123456789abcdef0
```

Dùng dấu nháy đơn bao quanh address trong Bash để shell không diễn giải dấu ngoặc vuông hoặc dấu ngoặc kép bên trong. Với PowerShell, cũng có thể dùng chuỗi nháy đơn để truyền nguyên địa chỉ tới Terraform.

CLI import cập nhật state trực tiếp và không tạo một saved plan để review trước như quy trình import block. Vì vậy, trước khi chạy cần:

- Xác nhận đúng backend và workspace.
- Sao lưu state theo chính sách.
- Bảo đảm resource block và instance đích tồn tại.
- Kiểm tra ID theo tài liệu import của provider.
- Bảo đảm không có tiến trình Terraform khác đang thao tác cùng state.
- Dùng state locking của backend và quyền truy cập tối thiểu.

Sau khi CLI import hoàn tất, dùng `terraform state show` và `terraform plan` để xác minh.

## 15. Chọn đúng import ID theo provider

Import ID không có một định dạng chung cho mọi resource. Provider định nghĩa cách nhận diện từng resource type. Ví dụ:

- Một số resource dùng ID ngắn do cloud cấp như `vpc-...`, `subnet-...` hoặc `i-...`.
- Một số resource dùng tên, ARN hoặc đường dẫn đầy đủ.
- Một số resource dùng chuỗi ghép nhiều thành phần như `project/region/name`.
- Một số resource cần ID kết hợp hoặc định dạng đặc biệt.

Không suy đoán ID từ tên resource hoặc console URL. Tra cứu tài liệu import của đúng provider và đúng resource type. Cũng cần xác minh provider configuration đang trỏ đến đúng account/project/region chứa tài nguyên.

Nếu ID hợp lệ về cú pháp nhưng trỏ đến đối tượng ở account khác, provider có thể không tìm thấy hoặc nhập nhầm đối tượng nếu credential có phạm vi rộng. Xác minh môi trường và cloud identity trước khi import.

## 16. Kiểm tra sau khi import

Sau import block, quy trình thông thường là:

```bash
terraform plan -out=tfplan
terraform show tfplan
```

Review plan để xác định resource vừa nhập đã khớp với cấu hình hay chưa. Nếu plan không còn thay đổi ngoài dự kiến, có thể tiếp tục theo quy trình review/apply của nhóm. Nếu plan đề xuất update, replacement hoặc destroy, cần hiểu nguyên nhân trước khi apply.

Với CLI import, kiểm tra state:

```bash
terraform state list
terraform state show 'module.network["prod"].aws_subnet.private["app"]'
```

`terraform state show` giúp xem thuộc tính được provider đọc về và lưu trong state. Đối chiếu với HCL để bổ sung hoặc sửa cấu hình cho khớp trạng thái mong muốn. Không chỉnh state thủ công chỉ để làm plan biến mất.

Import không có nghĩa resource đã được kiểm tra đầy đủ về bảo mật, chi phí hoặc dependency. Hãy review các thuộc tính quan trọng như CIDR, encryption, IAM, tags, lifecycle và các tài nguyên phụ thuộc.

## 17. Phân biệt import với moved và state mv

Import và di chuyển địa chỉ state là hai thao tác khác nhau:

| Thao tác | Mục đích | Đối tượng nguồn |
| --- | --- | --- |
| `import` | Đưa tài nguyên đang tồn tại ngoài state vào một resource address | Tài nguyên thực tế trên provider |
| `moved` block | Chuyển một resource address cũ sang address mới trong cùng state | Resource đã được quản lý trong state |
| `terraform state mv` | Di chuyển địa chỉ state bằng lệnh quản trị | Resource instance đã có trong state |

Nếu tài nguyên đã được Terraform quản lý ở address cũ và chỉ cần chuyển vào module hoặc đổi khóa, hãy xem xét `moved` block hoặc `terraform state mv`. Không import lại cùng một đối tượng vào address mới khi nó vẫn đang được quản lý ở address cũ.

Mỗi remote object nên được quản lý bởi đúng một resource address trong state phù hợp. Ghi cùng một đối tượng vào nhiều address có thể làm hai resource block cùng tác động đến một tài nguyên, dẫn đến hành vi cập nhật hoặc xóa khó dự đoán.

## 18. Các lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Thiếu `module.` trong address | Resource thực tế nằm trong module con | Dùng address đầy đủ từ root module |
| Đặt index sai cấp | Nhầm module count với resource count | Đọc address từ ngoài vào trong và xác định từng instance |
| Dùng key không tồn tại | Khóa không có trong map/set `for_each` | Kiểm tra tập khóa và giữ khóa ổn định |
| Import vào count index không tồn tại | `count` hiện tại không tạo instance đó | Sửa cấu hình/index trước hoặc chọn thiết kế phù hợp |
| Dùng ID sai định dạng | Mỗi provider/resource có quy tắc import riêng | Tra tài liệu import của resource type |
| Không có resource block đích | Import chỉ gắn vào resource address được cấu hình | Viết cấu hình trước khi import |
| Nghĩ import tự sinh HCL | Import chủ yếu cập nhật state | Tự viết/hoàn thiện resource block và review plan |
| Dùng import cho resource đã ở address khác | Cùng object bị quản lý ở hai địa chỉ | Dùng moved block hoặc state mv để chuyển address |
| Chạy CLI import trên state đang được dùng | Có thể xung đột thao tác hoặc cập nhật state đồng thời | Điều phối, backup và dùng locking |
| Apply ngay sau import mà không đọc plan | Cấu hình có thể không khớp tài nguyên hiện hữu | Review update/replacement/destroy trước |

## 19. Quy trình nhập tài nguyên an toàn

1. Xác định resource hiện hữu, provider, account/project, region và import ID.
2. Xác định module path, module instance và resource instance đích.
3. Kiểm tra `count` index hoặc `for_each` key có tồn tại trong cấu hình.
4. Viết resource block và các input cần thiết để mô tả tài nguyên mong muốn.
5. Xác nhận backend, workspace, state locking và tạo backup phù hợp.
6. Chọn import block để review qua plan/apply hoặc CLI import cho thao tác đơn lẻ có kiểm soát.
7. Với import block, chạy plan và kiểm tra địa chỉ/ID; với CLI, kiểm tra kết quả bằng state show.
8. Review plan sau import để tìm thuộc tính lệch, replacement, destroy và tác động phụ thuộc.
9. Chỉnh HCL hoặc migration address nếu cần, rồi chạy plan lại.
10. Chỉ apply các thay đổi tiếp theo sau khi đã được review và phê duyệt.
11. Ghi lại resource address, ID, môi trường, commit và bằng chứng import trong ticket/audit trail.

## 20. Kết luận

Nhập tài nguyên nằm trong module hoặc được tạo bằng `count`/`for_each` đòi hỏi xác định đúng resource address ở từng cấp. Module call có index hoặc key ngay sau tên module; resource instance có index hoặc key sau tên resource. Khi cả hai cấp đều dùng `count` hoặc `for_each`, address chứa đủ các thành phần tương ứng.

Import block giúp khai báo việc nhập trong HCL và review qua plan/apply; `terraform import` CLI cập nhật state trực tiếp. Cả hai đều cần resource block và import ID đúng theo provider. Với nhiều instance, import block `for_each` từ Terraform 1.7.0 giúp ánh xạ các khóa rõ ràng. Sau khi nhập, luôn kiểm tra state và plan, phân biệt import với moved/state mv, giữ backup và bảo đảm mỗi đối tượng thực tế chỉ được quản lý bởi một resource address. Cách làm này giúp đưa hạ tầng hiện hữu vào Terraform mà vẫn kiểm soát được state và vòng đời tài nguyên.
