# Hiểu state có thể thay đổi dù không có tài nguyên được tạo mới

Terraform state thường được hình dung như nơi ghi lại các resource mà Terraform đã tạo. Cách hiểu đó chưa đầy đủ. State là bản ghi ánh xạ giữa địa chỉ đối tượng trong cấu hình và đối tượng thực tế mà provider quản lý, đồng thời lưu nhiều thuộc tính cần thiết để Terraform lập kế hoạch cho lần chạy tiếp theo. Vì vậy state có thể thay đổi khi Terraform đọc lại hạ tầng, cập nhật thuộc tính đã biết, tính lại output, tiếp nhận một đối tượng có sẵn hoặc thay đổi cách định danh resource.

Một lần chạy không có hành động `create` vẫn có thể làm thay đổi state. Có trường hợp chỉ state được cập nhật trong khi hạ tầng từ xa giữ nguyên; có trường hợp một resource được cập nhật tại chỗ và state ghi nhận kết quả mới; cũng có trường hợp một resource bị xóa bên ngoài khiến binding trong state cần được điều chỉnh. Hiểu các tình huống này giúp phân biệt thay đổi hạ tầng với thay đổi bản ghi, kiểm tra drift và bảo vệ state trong quy trình plan/apply.

## 1. State lưu điều gì?

Terraform state giữ thông tin để Terraform liên hệ cấu hình HCL với các đối tượng bên ngoài. Với mỗi resource được quản lý, state thường ghi nhận:

- Địa chỉ resource hoặc module instance trong cấu hình.
- Định danh từ hệ thống đích, chẳng hạn ID, ARN hoặc tên tài nguyên.
- Các thuộc tính do provider đọc được, bao gồm thuộc tính cấu hình và thuộc tính được hệ thống đích sinh ra.
- Thông tin provider và dữ liệu cần thiết để tiếp tục quản lý đối tượng.
- Các output được lưu cùng state snapshot.

Ví dụ, cấu hình có resource:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

State có thể ánh xạ địa chỉ `aws_instance.application` tới một EC2 instance cụ thể và lưu ID, địa chỉ mạng, trạng thái cùng các thuộc tính provider trả về. Những giá trị thực tế trong state không nhất thiết giống nguyên văn biểu thức HCL. HCL mô tả trạng thái mong muốn; provider đọc trạng thái thực tế; state lưu thông tin Terraform cần để so sánh và tiếp tục quản lý.

State không phải nhật ký đầy đủ của mọi thao tác API và cũng không phải bản sao chính xác của toàn bộ hạ tầng trong tài khoản cloud. Terraform chủ yếu quản lý những đối tượng đã được liên kết với cấu hình/state hoặc được đọc qua data source.

## 2. Không có resource mới không đồng nghĩa state không đổi

Khi xem plan, cần phân biệt ba câu hỏi:

1. Terraform có đề xuất tạo resource mới hay không?
2. Terraform có đề xuất thay đổi hoặc xóa resource từ xa hay không?
3. Terraform có cần cập nhật state snapshot hay binding của resource hay không?

Ba câu hỏi này có liên quan nhưng không đồng nghĩa. Ví dụ:

| Tình huống | Hạ tầng từ xa | State |
| --- | --- | --- |
| Đọc lại thuộc tính resource hiện có và áp dụng refresh-only | Không đổi | Có thể cập nhật |
| Đọc data source mới nhất và lưu kết quả khi apply | Không nhất thiết đổi | Có thể cập nhật |
| Resource được cập nhật tại chỗ | Có thay đổi thuộc tính | Ghi nhận giá trị mới |
| Import một resource đã tồn tại | Không tạo resource | Thêm binding vào state |
| `terraform state mv` | Không đổi | Đổi địa chỉ binding |
| `terraform state rm` | Không xóa resource từ xa | Bỏ binding khỏi state |
| Xóa resource ngoài Terraform rồi refresh-only | Đã bị thay đổi bên ngoài | Có thể bỏ binding không còn tồn tại |

Do đó, khi plan không có hành động `+ create`, không thể kết luận rằng state sẽ giữ nguyên. Hãy đọc loại plan, các thuộc tính thay đổi và thao tác state đang được thực hiện.

## 3. Refresh: đọc lại trạng thái thực tế

Trước khi lập kế hoạch, Terraform thường gọi provider để đọc lại các resource đang được quản lý. Quá trình này gọi là **refresh**. Provider truy vấn hệ thống đích và trả về thuộc tính hiện tại; Terraform so sánh chúng với dữ liệu state trước đó và cấu hình mong muốn.

Ví dụ, state đang ghi instance có loại `t3.small`, nhưng một quản trị viên đổi instance trực tiếp trên AWS thành `t3.medium`. Trong lần plan tiếp theo, provider đọc giá trị hiện tại và Terraform phát hiện khác biệt so với cấu hình HCL.

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Refresh có thể phát hiện:

- Thuộc tính bị thay đổi ngoài Terraform, như tag, kích thước hoặc cấu hình.
- Thuộc tính được hệ thống đích cập nhật tự động, chẳng hạn trạng thái hoặc địa chỉ được cấp.
- Resource không còn tồn tại ở hệ thống đích.
- Giá trị computed attribute thay đổi mà không cần tạo resource mới.

Lệnh `terraform plan` mặc định refresh các resource trước khi tính toán kế hoạch. Refresh trong giai đoạn plan giúp Terraform lập kế hoạch dựa trên dữ liệu mới nhất mà provider đọc được. Tuy nhiên, việc plan đọc lại không có nghĩa Terraform đã thực hiện một thay đổi hạ tầng từ xa.

## 4. Phân biệt refresh trong plan với việc ghi state

Khi chạy `terraform plan`, Terraform đọc lại trạng thái và sử dụng dữ liệu refresh để tính toán kế hoạch. Bản plan cho biết những khác biệt được phát hiện và hành động Terraform dự định thực hiện. Việc chạy plan thông thường không phải là bước commit thay đổi state snapshot cuối cùng.

Nếu muốn ghi nhận trạng thái từ xa vào state mà không thay đổi resource từ xa, hãy dùng chế độ refresh-only:

```bash
terraform plan -refresh-only
```

Lệnh trên tạo kế hoạch chỉ cập nhật state và output để phản ánh những gì provider đọc được. Nó không tự thực hiện việc ghi state. Hãy review plan, sau đó mới apply:

```bash
terraform apply -refresh-only
```

Hoặc lưu plan để review trước:

```bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
terraform apply refresh.tfplan
```

Khi apply refresh-only thành công, Terraform cập nhật state theo trạng thái thực tế được provider quan sát. Resource từ xa không bị thay đổi bởi chế độ này. Đây là cách phù hợp khi tổ chức chủ động chấp nhận thay đổi đã xảy ra bên ngoài và muốn state phản ánh thực tế mới.

### So sánh các chế độ

| Lệnh/chế độ | Đọc trạng thái thực tế | Có thể cập nhật state khi apply | Có thay đổi resource từ xa theo cấu hình |
| --- | --- | --- | --- |
| `terraform plan` mặc định | Có | Plan chưa commit state snapshot | Chỉ đề xuất hành động |
| `terraform apply` mặc định | Có | Có | Có thể tạo, cập nhật hoặc xóa theo plan |
| `terraform plan -refresh-only` | Có | Chưa, chỉ tạo plan | Không |
| `terraform apply -refresh-only` | Có | Có | Không |
| `terraform plan -refresh=false` | Bỏ qua refresh | Không ghi nhận dữ liệu refresh mới | Plan có thể dựa trên state cũ |

Không nên dùng `-refresh=false` như cách xử lý drift thông thường. Nó có thể khiến plan bỏ qua thay đổi đã xảy ra ngoài Terraform và tạo kế hoạch không phản ánh đầy đủ thực tế.

## 5. Resource đã bị thay đổi bên ngoài Terraform

Drift là sự khác biệt giữa cấu hình mong muốn và trạng thái thực tế của resource được Terraform quản lý. Drift có thể xuất hiện do người vận hành thay đổi thủ công, một hệ thống tự động khác cập nhật thuộc tính hoặc một dịch vụ tự điều chỉnh giá trị.

Ví dụ, resource được cấu hình với tag:

```hcl
resource "aws_s3_bucket" "assets" {
  bucket = var.bucket_name

  tags = {
    Environment = "staging"
    ManagedBy   = "Terraform"
  }
}
```

Nếu người vận hành thêm tag `Temporary = "true"` trực tiếp trên AWS, lần plan tiếp theo có thể hiển thị khác biệt. Terraform có thể đề xuất bỏ tag đó để đưa resource về cấu hình HCL, tùy schema và cách provider xử lý tags.

Drift không tự động đồng nghĩa với lỗi. Có thể thay đổi bên ngoài là:

- Một thao tác khẩn cấp đã được phê duyệt.
- Một cập nhật vận hành cần được đưa ngược vào cấu hình.
- Một thay đổi ngoài quy trình cần hoàn nguyên.
- Một thuộc tính được dịch vụ tự điều chỉnh và cần được xử lý theo semantics của provider.

Không nên apply ngay khi phát hiện drift. Trước hết xác định ai thay đổi, lý do, tác động và trạng thái mong muốn. Sau đó chọn cập nhật HCL, chấp nhận thay đổi bằng refresh-only hoặc để Terraform đưa hạ tầng về cấu hình đã khai báo.

## 6. Resource đã bị xóa ngoài hệ thống

Giả sử state có binding đến một database, nhưng database đã bị xóa thủ công trên cloud. Trong lần refresh, provider không tìm thấy đối tượng. Terraform có thể xem resource đó là không còn tồn tại và loại binding tương ứng khỏi trạng thái refresh trong bộ nhớ để tính plan.

Với cấu hình thông thường vẫn khai báo resource, plan có thể đề xuất tạo lại database:

```hcl
resource "aws_db_instance" "application" {
  identifier        = "application-db"
  allocated_storage = 20
  engine            = "postgres"
  instance_class    = "db.t3.micro"
}
```

Nếu mục tiêu là khôi phục database theo cấu hình, plan tạo mới có thể là hành động đúng, nhưng phải đánh giá dữ liệu và khả năng khôi phục trước khi apply. Nếu resource bị xóa có chủ đích và không muốn Terraform tạo lại, cần cập nhật cấu hình hoặc xử lý binding theo quy trình phù hợp.

Chế độ refresh-only có thể cập nhật state để phản ánh resource không còn tồn tại, mà không tạo lại resource. Điều này có thể khiến state không còn quản lý đối tượng đó trong khi HCL vẫn khai báo resource. Ở lần plan thông thường tiếp theo, Terraform sẽ thấy cấu hình yêu cầu một resource chưa có và có thể đề xuất tạo lại. Vì vậy, nếu muốn ngừng quản lý, cần đồng bộ cả cấu hình và state theo ý định đã được review.

## 7. Data source có thể làm state thay đổi

Data source dùng để đọc thông tin từ hệ thống bên ngoài mà Terraform không trực tiếp quản lý vòng đời của đối tượng đó. Kết quả đọc data source được lưu trong state để các biểu thức và output có thể sử dụng.

Ví dụ:

```hcl
data "aws_ami" "base" {
  most_recent = true

  owners = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }
}

output "selected_ami_id" {
  value = data.aws_ami.base.id
}
```

Nếu nhà phát hành công bố AMI mới phù hợp bộ lọc, lần đọc data source có thể trả về ID khác. Không có AMI nào được tạo bởi resource trong module, nhưng kết quả data source và output có thể thay đổi trong state. Resource khác sử dụng `data.aws_ami.base.id` có thể nhận ra đầu vào mới và cần được thay thế hoặc cập nhật theo quy tắc của provider.

Data source thường được đọc trong plan khi đầu vào đã biết. Nếu đầu vào phụ thuộc vào giá trị chỉ có sau apply hoặc có dependency làm Terraform trì hoãn việc đọc, dữ liệu có thể chỉ xác định trong giai đoạn apply. Khi đó output hoặc thuộc tính resource phụ thuộc cũng có thể hiện là unknown trong plan.

## 8. Output thay đổi khi dữ liệu nguồn thay đổi

Output là giá trị Terraform công bố từ state của root module hoặc module con. Output có thể thay đổi dù không có resource mới, vì nó được tính từ thuộc tính resource, data source hoặc local value.

Ví dụ:

```hcl
output "application_private_ip" {
  description = "Địa chỉ IP riêng của máy chủ ứng dụng"
  value       = aws_instance.application.private_ip
}

output "selected_ami_id" {
  description = "AMI được data source lựa chọn"
  value       = data.aws_ami.base.id
}
```

Nếu private IP được cấp lại sau một thay đổi hạ tầng hoặc data source chọn AMI khác, output tương ứng có thể thay đổi. Khi apply lưu kết quả mới, state snapshot sẽ chứa output mới.

Một output thay đổi không nhất thiết có nghĩa resource được tạo. Hãy truy ngược biểu thức output để xác định giá trị phụ thuộc vào resource nào, data source nào và thuộc tính nào.

## 9. Cập nhật tại chỗ cũng cập nhật state

Không có hành động `create` nhưng Terraform vẫn có thể cập nhật resource hiện hữu tại chỗ. Ví dụ, thay đổi tag hoặc một thuộc tính mà provider hỗ trợ cập nhật không cần thay thế resource.

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name        = "catalog-api"
    Environment = var.environment
  }
}
```

Nếu thay đổi `Environment` hoặc một thuộc tính có thể cập nhật tại chỗ, plan có thể hiển thị hành động update (`~`) thay vì create (`+`) hoặc replace (`-/+`). Sau khi apply thành công, provider trả lại thuộc tính hiện tại và Terraform lưu state mới.

Một số thuộc tính khác buộc resource phải thay thế. Khi đó plan có thể hiển thị destroy/create hoặc create/destroy tùy lifecycle. Cần đọc ký hiệu và phần chú giải plan để hiểu hành động chính xác; không suy luận chỉ từ việc state snapshot thay đổi.

## 10. Các thao tác state không tạo resource từ xa

Terraform có các lệnh quản trị state để thay đổi binding hoặc metadata mà không gọi API tạo resource. Chúng cần được sử dụng thận trọng vì thay đổi cách Terraform nhận diện và quản lý tài nguyên.

### Import đối tượng đã tồn tại

Import liên kết một resource đã có trên hệ thống đích với địa chỉ resource trong cấu hình:

```bash
terraform import aws_s3_bucket.assets existing-assets-bucket
```

Lệnh này không tạo bucket. Nó đọc đối tượng hiện hữu và thêm binding vào state. Sau import, cần có cấu hình HCL tương ứng và chạy plan để xác nhận cấu hình mô tả đúng đối tượng đã import.

Cũng có thể khai báo import block để đưa thao tác import vào quy trình plan/apply:

```hcl
import {
  to = aws_s3_bucket.assets
  id = "existing-assets-bucket"
}
```

Import không thay thế việc review cấu hình sau khi liên kết. Nếu HCL không khớp trạng thái hiện tại, plan có thể đề xuất thay đổi resource.

### Đổi địa chỉ bằng state mv

Khi refactor tên resource hoặc chuyển vị trí trong module, `terraform state mv` có thể đổi địa chỉ binding trong state mà không tạo lại đối tượng từ xa:

```bash
terraform state mv \
  aws_instance.application \
  aws_instance.api
```

Lệnh phải được phối hợp với thay đổi địa chỉ tương ứng trong HCL. Nếu chỉ đổi HCL mà không dùng `moved` block hoặc thao tác state phù hợp, Terraform có thể hiểu resource cũ đã bị bỏ và resource mới cần tạo.

Với module được chia sẻ, `moved` block thường là cách khai báo thay đổi địa chỉ có thể review cùng mã nguồn:

```hcl
moved {
  from = aws_instance.application
  to   = aws_instance.api
}
```

Khi áp dụng thay đổi địa chỉ, Terraform cập nhật binding để tiếp tục quản lý cùng đối tượng. Không có resource mới được tạo chỉ vì địa chỉ trong cấu hình thay đổi.

### Bỏ binding bằng state rm

```bash
terraform state rm aws_instance.legacy
```

`terraform state rm` xóa binding khỏi state nhưng không xóa resource từ xa. Nếu cấu hình vẫn khai báo `aws_instance.legacy`, plan tiếp theo có thể đề xuất tạo một instance mới vì Terraform không còn binding đến instance cũ. Chỉ dùng khi đã có kế hoạch tiếp nhận hoặc bàn giao quyền quản lý rõ ràng.

### Các lệnh quan sát state

```bash
terraform state list
terraform state show aws_instance.application
terraform state pull
```

`state list` liệt kê địa chỉ đang được quản lý; `state show` hiển thị thuộc tính của một instance; `state pull` đọc state hiện tại từ backend và in ra định dạng state. Kết quả `state pull` có thể chứa secret hoặc dữ liệu nhạy cảm, vì vậy không đưa đầu ra vào log công khai hoặc chia sẻ tùy tiện.

## 11. State snapshot, serial và lineage

State snapshot có metadata giúp Terraform nhận biết lịch sử và tính liên tục của state:

- `lineage` là định danh của dòng state, giúp phân biệt các state độc lập.
- `serial` là số thứ tự snapshot, tăng khi state được ghi thành phiên bản mới.
- Thông tin phiên bản định dạng state cho biết cách dữ liệu được biểu diễn.

Khi state được cập nhật do refresh-only, import, state move hoặc apply một thay đổi tại chỗ, snapshot mới có thể được ghi với serial mới. Không nên sửa serial, lineage hoặc nội dung state JSON bằng tay để ép Terraform chấp nhận một thay đổi.

Serial không phải số lần tạo resource. Một state có thể tăng serial dù không có resource mới, vì state snapshot đã được cập nhật. Lineage cũng không phải tên môi trường hay workspace; nó là định danh state độc lập.

## 12. State locking và phối hợp nhiều tiến trình

Remote backend có hỗ trợ locking sẽ khóa state trong các thao tác cần bảo vệ để ngăn hai tiến trình cùng ghi đè snapshot. Khi một tiến trình đang apply hoặc cập nhật state, tiến trình khác phải chờ hoặc nhận lỗi lock.

Ví dụ đặt thời gian chờ:

```bash
terraform plan -lock-timeout=5m
terraform apply -lock-timeout=5m
```

Lock bảo vệ thao tác state trong backend. Nó không ngăn quản trị viên thay đổi resource trực tiếp trên cloud và không thay thế review drift. Không dùng `-lock=false` như cách giải quyết thông thường khi có lock conflict; cần xác định tiến trình đang giữ lock và xử lý theo quy trình backend.

Với local state hoặc backend không hỗ trợ locking, cần có quy trình độc quyền để tránh nhiều người hoặc nhiều job cùng cập nhật một state. Không chia sẻ cùng thư mục làm việc cục bộ cho các job song song nếu chúng có thể chạy init, plan hoặc apply đồng thời.

## 13. Bảo vệ state và bản sao lưu

State có thể chứa mật khẩu, token, connection string, thông tin mạng và các thuộc tính nhạy cảm mà provider trả về. Đánh dấu variable là `sensitive` chỉ hạn chế việc hiển thị trong một số đầu ra; nó không bảo đảm giá trị không được lưu trong state.

Các nguyên tắc bảo vệ:

- Dùng remote backend có kiểm soát truy cập và mã hóa phù hợp.
- Hạn chế quyền đọc/ghi state theo vai trò công việc.
- Bật state locking nếu backend hỗ trợ.
- Bảo vệ file backup, plan artifact và bản sao được tạo khi thao tác state.
- Không commit state hoặc file backup vào repository công khai.
- Không in state hoặc plan chứa secret vào log CI.
- Ghi lại người thực hiện, lý do và thay đổi liên quan khi import, move hoặc remove binding.

Trước thao tác state có rủi ro, tạo bản sao lưu theo quy trình được tổ chức phê duyệt. Một số lệnh Terraform tự tạo backup cục bộ, nhưng cần biết backup được ghi ở đâu và ai có quyền truy cập. Không dựa vào một file backup không được quản lý như cơ chế phục hồi duy nhất.

## 14. Quy trình điều tra khi state có thay đổi bất ngờ

Khi phát hiện state thay đổi mà không có resource mới, hãy đi theo trình tự:

1. Xác định lệnh nào đã chạy: `plan`, `apply`, refresh-only, import hay lệnh `terraform state`.
2. Xác định workspace, backend và state lineage đang được dùng.
3. Đọc plan hoặc log để biết provider đã refresh thuộc tính nào và output nào thay đổi.
4. Kiểm tra resource có bị thay đổi hoặc xóa ngoài Terraform hay không.
5. Phân biệt thay đổi state với hành động create/update/delete trên hệ thống đích.
6. Review thay đổi HCL, data source, output và các thao tác state gần nhất.
7. Nếu cần chấp nhận drift, tạo refresh-only plan, review rồi apply.
8. Nếu cần đưa hạ tầng về cấu hình, tạo plan thông thường và đánh giá các hành động trước khi apply.
9. Lưu lại lý do, plan đã duyệt và kết quả để phục vụ kiểm toán.

Các lệnh quan sát hữu ích:

```bash
terraform workspace show
terraform state list
terraform state show aws_instance.application
terraform plan
terraform plan -refresh-only
```

Chỉ chạy `terraform apply` sau khi đã xác định rõ mục tiêu: cập nhật state để chấp nhận thực tế, hay thay đổi hạ tầng để khớp HCL. Hai quyết định này có tác động khác nhau.

## 15. Ví dụ: chấp nhận thay đổi bên ngoài bằng refresh-only

Giả sử một người vận hành đã thay đổi tag của một instance ngoài Terraform và nhóm quyết định chấp nhận tag mới làm trạng thái hiện tại. Quy trình có thể là:

```bash
# 1. Đọc plan chỉ refresh để xem state sẽ thay đổi thế nào.
terraform plan -refresh-only -out=accept-drift.tfplan

# 2. Xem chi tiết plan đã lưu.
terraform show accept-drift.tfplan

# 3. Sau khi review và phê duyệt, cập nhật state.
terraform apply accept-drift.tfplan
```

Sau bước apply, state phản ánh giá trị mới provider đọc được. Terraform không gọi API để thay đổi tag của instance trong chế độ refresh-only. Tuy nhiên, nếu HCL vẫn khai báo tag cũ, một lần plan thông thường sau đó có thể đề xuất đổi tag về giá trị trong cấu hình.

Vì vậy, nếu nhóm quyết định giữ tag mới lâu dài, cần cập nhật HCL để biểu diễn trạng thái mong muốn. Refresh-only chỉ cập nhật state; nó không sửa cấu hình.

## 16. Những nhầm lẫn thường gặp

**"State chỉ thay đổi khi Terraform tạo resource."** Không đúng. Refresh, import, di chuyển binding, cập nhật output hoặc apply thay đổi tại chỗ đều có thể làm state thay đổi mà không có resource mới.

**"`terraform plan` đã ghi mọi kết quả refresh vào state."** Không đúng. Plan dùng dữ liệu refresh để lập kế hoạch; muốn commit thay đổi state theo refresh-only cần apply kế hoạch đó.

**"`terraform apply -refresh-only` sửa resource từ xa cho khớp HCL."** Không đúng. Chế độ này cập nhật state theo thực tế provider đọc được, không thực hiện thay đổi resource từ xa theo cấu hình.

**"Resource bị xóa ngoài cloud sẽ tự động bị tạo lại ngay khi refresh."** Không đúng. Refresh phát hiện resource không còn tồn tại; plan thông thường có thể đề xuất tạo lại, nhưng cần apply để thực hiện.

**"`terraform state rm` xóa resource trên cloud."** Không đúng. Lệnh này chỉ bỏ binding khỏi state; resource từ xa vẫn tồn tại.

**"`terraform import` tạo resource rồi thêm vào state."** Không đúng. Import liên kết một resource đã tồn tại với địa chỉ trong cấu hình.

**"Serial tăng nghĩa là có thêm resource."** Không đúng. Serial biểu thị phiên bản snapshot state, không phải số resource hoặc số lần create.

**"Biến sensitive bảo đảm secret không nằm trong state."** Không đúng. State và plan vẫn có thể chứa giá trị nhạy cảm; cần bảo vệ chúng như dữ liệu bí mật.

## 17. Tự kiểm tra mức độ hiểu bài

1. Vì sao state có thể thay đổi dù plan không có hành động `create`?
2. Phân biệt refresh trong `terraform plan` với việc ghi state bằng `terraform apply -refresh-only`.
3. Khi resource bị xóa ngoài cloud, Terraform có thể hiển thị hành động gì trong plan thông thường?
4. Vì sao data source có thể làm output thay đổi dù module không tạo resource mới?
5. Phân biệt `terraform state mv`, `terraform state rm` và `terraform import`.
6. `serial` và `lineage` giúp Terraform điều gì? Vì sao serial không phải số lần tạo resource?
7. Refresh-only có sửa cấu hình HCL hoặc thay đổi resource từ xa không?
8. Vì sao state lock không ngăn được drift do thay đổi trực tiếp trên cloud?
9. Khi phát hiện drift, cần chọn giữa refresh-only và plan thông thường dựa trên quyết định nào?
10. Vì sao phải bảo vệ state, backup và plan artifact ngay cả khi variable đã đánh dấu `sensitive`?

Khi trả lời được các câu hỏi này, người học có thể giải thích các nguyên nhân làm state thay đổi ngoài thao tác tạo resource, đọc đúng refresh-only plan, phân biệt thay đổi state với thay đổi hạ tầng và xử lý drift theo quy trình có review.
