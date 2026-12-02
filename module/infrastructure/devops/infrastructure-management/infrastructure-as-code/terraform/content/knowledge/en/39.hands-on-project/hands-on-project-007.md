# Đổi tên và chuyển tài nguyên vào module mà không tái tạo hạ tầng

Khi cấu hình Terraform phát triển, nhóm thường cần đổi tên resource cho dễ hiểu, gom các resource liên quan vào module hoặc đổi cấu trúc module để tái sử dụng. Những thay đổi này làm thay đổi địa chỉ resource trong Terraform configuration. Nếu Terraform không biết địa chỉ cũ và địa chỉ mới đại diện cho cùng một đối tượng, plan có thể đề xuất xóa resource cũ rồi tạo resource mới.

Đối với máy chủ, database, network, load balancer hoặc volume đang phục vụ hệ thống, thao tác thay thế ngoài ý muốn có thể gây downtime, mất dữ liệu hoặc phát sinh chi phí. Terraform cung cấp cơ chế khai báo di chuyển địa chỉ bằng moved block; ngoài ra có thể dùng lệnh terraform state mv cho một số quy trình migration thủ công. Cả hai cách đều thay đổi cách Terraform nhận diện đối tượng trong state, trong khi đối tượng hạ tầng từ xa được giữ nguyên nếu mapping chính xác.

Bài thực hành này hướng dẫn đổi tên resource, chuyển resource từ root module vào child module, đổi tên module call, chuyển các instance dùng count hoặc for_each, và xác minh plan không tạo lại hạ tầng. Bài cũng phân biệt address migration với thay đổi thuộc tính thực tế, hướng dẫn sao lưu state, xử lý backend lock và nhận biết khi nào cần quy trình migration riêng.

## 1. Hiểu địa chỉ Terraform và định danh hạ tầng

Terraform dùng resource address để xác định một đối tượng trong cấu hình và state. Địa chỉ thường gồm:

- Module path, ví dụ module.application.
- Resource mode/type, ví dụ aws_instance.
- Local resource name, ví dụ web.
- Instance key nếu resource dùng count hoặc for_each.

Ví dụ địa chỉ:

| Địa chỉ | Ý nghĩa |
| --- | --- |
| aws_instance.web | Resource đơn trong root module |
| module.application.aws_instance.web | Resource web bên trong module application |
| aws_instance.worker[0] | Instance thứ nhất của resource dùng count |
| aws_instance.worker["blue"] | Instance có key blue của resource dùng for_each |
| module.application.aws_instance.worker["blue"] | Instance blue bên trong module application |

Địa chỉ Terraform là tên định danh trong cấu hình/state. Nó khác với ID của đối tượng từ xa do cloud provider cấp, ví dụ EC2 instance ID hoặc database identifier. Đổi địa chỉ Terraform không đồng nghĩa đổi tên hoặc tạo lại đối tượng từ xa.

## 2. Vì sao đổi tên có thể tạo đề xuất destroy/create?

Terraform đối chiếu địa chỉ trong cấu hình với địa chỉ đã lưu trong state. Giả sử state đang có aws_instance.web, nhưng cấu hình mới chỉ khai báo aws_instance.frontend. Nếu không có chỉ dẫn migration, Terraform có thể hiểu:

- aws_instance.web không còn trong cấu hình nên cần destroy.
- aws_instance.frontend chưa có trong state nên cần create.

Hai địa chỉ có thể cùng mô tả một máy chủ mong muốn, nhưng Terraform không tự suy đoán điều đó chỉ từ việc các thuộc tính HCL giống nhau. Cần khai báo rõ mapping từ địa chỉ cũ sang địa chỉ mới.

Với moved block, mapping được lưu trong cấu hình và Terraform có thể chuyển state address trước khi tính thay đổi. Nếu chỉ là refactor địa chỉ, plan thường cho biết resource đã được move và không đề xuất create, update hoặc destroy.

## 3. Phân biệt address refactor và thay đổi hạ tầng

Không phải mọi thay đổi đi cùng việc chuyển resource đều chỉ là đổi địa chỉ.

| Thay đổi | Ý nghĩa | Khả năng tác động hạ tầng |
| --- | --- | --- |
| Đổi local name web thành frontend | Đổi resource address | Không cần thay đối tượng từ xa nếu chỉ đổi tên |
| Chuyển aws_instance.web vào module.application | Đổi module path/address | Không cần thay đối tượng từ xa nếu mapping đúng |
| Đổi module call application thành app | Đổi module path | Không cần thay đối tượng từ xa nếu nội dung tương đương |
| Đổi ami, subnet hoặc instance type | Thay đổi thuộc tính resource | Có thể update hoặc replace tùy provider/schema |
| Đổi thuộc tính name của dịch vụ | Thay đổi thuộc tính từ xa | Có thể update hoặc replace |
| Chuyển resource sang account/region khác | Thay đổi phạm vi provider | Thường là migration hạ tầng riêng, không phải rename |

Khi refactor, nên tách thay đổi địa chỉ khỏi thay đổi thuộc tính. Nếu gộp nhiều thay đổi, plan khó phân biệt resource nào được giữ nguyên và resource nào cần cập nhật thật.

## 4. Điều kiện trước khi bắt đầu

Trước khi di chuyển resource, xác nhận:

1. Đúng Terraform working directory, backend, workspace và account/region.
2. Không có một plan/apply khác đang chạy trên cùng state.
3. Có quyền đọc state và kiểm tra remote object.
4. Biết chính xác địa chỉ hiện tại của resource.
5. Biết địa chỉ đích sau refactor.
6. Đã đọc provider/module version và provider configuration đang dùng.
7. Có bản sao lưu state hoặc state version có thể khôi phục.
8. Có kế hoạch review và xử lý nếu plan đề xuất replacement.

Không thực hiện migration chỉ dựa trên tên resource trong HCL. Hãy xác nhận địa chỉ trong state và remote ID thực tế trước khi thay đổi.

## 5. Xem địa chỉ hiện tại trong state

Các lệnh đọc state thường dùng:

```bash
terraform workspace show
terraform state list
terraform state show aws_instance.web
```

terraform state list liệt kê các địa chỉ Terraform đang quản lý. terraform state show hiển thị thuộc tính state của một địa chỉ, trong đó thường có ID của đối tượng từ xa. So sánh ID này với console/API hoặc inventory có thẩm quyền để chắc chắn resource cần chuyển đúng là đối tượng đang vận hành.

State có thể chứa secret hoặc dữ liệu nhạy cảm. Không dán nguyên state vào ticket công khai, chat hoặc repository. Chỉ trích xuất các thuộc tính cần thiết và lưu bản backup trong kho được kiểm soát quyền truy cập.

## 6. Đổi tên resource trong cùng module bằng moved block

Giả sử cấu hình cũ khai báo:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}
```

Nhóm muốn đổi tên local resource thành frontend để phản ánh vai trò thực tế. Cấu hình mới:

```hcl
resource "aws_instance" "frontend" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}

moved {
  from = aws_instance.web
  to   = aws_instance.frontend
}
```

moved block được khai báo ở cấp module, cùng phạm vi cấu hình có thể nhìn thấy hai địa chỉ. Nó nói với Terraform rằng state của aws_instance.web cần được nhận diện dưới địa chỉ aws_instance.frontend.

Khi resource type và cấu hình thực tế tương thích, plan sẽ hiển thị thông tin migration thay vì xem đây là một resource hoàn toàn mới. Nếu đồng thời đổi AMI, subnet hoặc thuộc tính replacement, plan vẫn có thể đề xuất thay đổi hạ tầng; moved block không triệt tiêu diff của các thuộc tính đó.

## 7. Chuyển resource từ root module vào child module

Đây là refactor phổ biến khi nhóm gom các resource của một ứng dụng vào module dùng chung.

**Cấu hình trước refactor trong root module:**

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}
```

**Cấu hình sau refactor trong root module:**

```hcl
module "application" {
  source = "./modules/application"

  ami_id        = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}

moved {
  from = aws_instance.web
  to   = module.application.aws_instance.web
}
```

**Resource trong modules/application/main.tf:**

```hcl
variable "ami_id" {
  type = string
}

variable "instance_type" {
  type = string
}

variable "subnet_id" {
  type = string
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}
```

Địa chỉ cũ là aws_instance.web; địa chỉ mới là module.application.aws_instance.web. moved block ở root module khai báo quan hệ giữa hai địa chỉ này. Module mới phải nhận đúng các input cần thiết và dùng provider configuration tương thích với resource cũ.

## 8. Đổi tên module call

Tên module call cũng là một phần của resource address. Ví dụ cấu hình cũ:

```hcl
module "application" {
  source = "./modules/application"
}
```

Sau khi đổi tên module call thành frontend:

```hcl
module "frontend" {
  source = "./modules/application"
}

moved {
  from = module.application
  to   = module.frontend
}
```

Mapping module address cho phép Terraform di chuyển các resource thuộc module call đó theo cấu trúc mới. Cần kiểm tra cả resource lồng bên trong, output, module reference và các module khác đang tham chiếu output của module được đổi tên.

Đổi tên module call khác với thay source của module. Nếu vẫn giữ cùng module address nhưng thay nội dung module source, Terraform sẽ so sánh resource theo address hiện tại và có thể phát hiện thay đổi thuộc tính. Nếu mục tiêu chỉ là chuyển resource sang module call mới, cần khai báo mapping đúng.

## 9. Chuyển resource sâu hơn vào nested module

Một module có thể được tổ chức lại thành các module con. Ví dụ resource cũ:

module.application.aws_instance.web

được chuyển vào module con compute:

module.application.module.compute.aws_instance.web

Ở root module, mapping có thể khai báo:

```hcl
moved {
  from = module.application.aws_instance.web
  to   = module.application.module.compute.aws_instance.web
}
```

Địa chỉ to phải khớp chính xác module call và resource address mới. Module con cần được khai báo trong module cha, có input/output đúng và dùng provider phù hợp. Hãy kiểm tra graph và plan sau khi chuyển vì việc thêm tầng module có thể làm thay đổi các dependency được biểu đạt qua input/output.

## 10. Di chuyển instance dùng count

Resource dùng count có địa chỉ kèm chỉ số:

```hcl
resource "aws_instance" "worker" {
  count         = 2
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}
```

Nếu chuyển hai instance này vào module compute, cần ánh xạ các địa chỉ instance tương ứng:

```hcl
moved {
  from = aws_instance.worker[0]
  to   = module.compute.aws_instance.worker[0]
}

moved {
  from = aws_instance.worker[1]
  to   = module.compute.aws_instance.worker[1]
}
```

Mỗi chỉ số đại diện cho một instance state riêng. Không ánh xạ nhầm chỉ số nếu danh sách đầu vào đã thay đổi thứ tự. Nếu đồng thời đổi count sang for_each, phải ánh xạ từng instance từ chỉ số cũ sang key mới một cách tường minh.

## 11. Chuyển từ count sang for_each

count định danh instance bằng chỉ số; for_each định danh bằng key. Chuyển đổi có thể giúp địa chỉ ổn định hơn, nhưng cần mapping rõ ràng.

Ví dụ resource mới:

```hcl
resource "aws_instance" "worker" {
  for_each = {
    blue  = var.blue_subnet_id
    green = var.green_subnet_id
  }

  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = each.value
}

moved {
  from = aws_instance.worker[0]
  to   = aws_instance.worker["blue"]
}

moved {
  from = aws_instance.worker[1]
  to   = aws_instance.worker["green"]
}
```

Mapping chỉ đúng nếu instance ở index 0 thực sự tương ứng với key blue, và index 1 tương ứng với green. Xác nhận bằng state ID, subnet, tag hoặc inventory trước khi viết mapping.

Không dựa vào thứ tự map để suy đoán quan hệ. Với production, hãy lập bảng old address → remote ID → new key → new address và review trước khi apply.

## 12. Di chuyển instance for_each vào module

Nếu resource đã dùng key ổn định, giữ nguyên key trong địa chỉ mới:

```hcl
moved {
  from = aws_instance.worker["blue"]
  to   = module.compute.aws_instance.worker["blue"]
}

moved {
  from = aws_instance.worker["green"]
  to   = module.compute.aws_instance.worker["green"]
}
```

Nếu module mới thay đổi tên resource hoặc key, mapping phải phản ánh cả hai thay đổi. Với nhiều instance, có thể cần nhiều moved block. Tránh dùng key phụ thuộc giá trị chỉ biết sau apply vì Terraform cần xác định instance address khi lập plan.

## 13. Duy trì moved block như lịch sử migration

moved block là một phần của cấu hình và được đọc khi Terraform tạo plan. Nó giúp các state đang ở địa chỉ cũ được chuyển sang địa chỉ mới khi người dùng nâng cấp cấu hình.

Với root module nội bộ, nhóm chỉ nên gỡ moved block sau khi mọi workspace/state liên quan đã được nâng cấp và không còn cần hỗ trợ địa chỉ cũ. Với module được chia sẻ hoặc phát hành cho nhiều nhóm, nên giữ các moved block như lịch sử migration để người dùng nâng cấp từ phiên bản cũ vẫn được hỗ trợ.

Không xóa moved block ngay sau khi một workspace đã apply thành công nếu còn workspace khác chưa migration. Một workspace đã chuyển địa chỉ không chứng minh mọi state khác cũng đã chuyển.

## 14. Khi nào dùng terraform state mv?

terraform state mv là cách di chuyển địa chỉ trực tiếp trong state. Lệnh này hữu ích khi:

- Thực hiện migration một lần theo runbook được kiểm soát.
- Cần di chuyển state object trong tình huống không thể biểu đạt bằng moved block.
- Thực hiện thao tác state thủ công có backup, lock và người review.

Ví dụ kiểm tra mapping:

```bash
terraform state mv -dry-run aws_instance.web module.application.aws_instance.web
```

Sau khi xác nhận source và destination chính xác, thao tác thực tế:

```bash
terraform state mv -lock-timeout=5m aws_instance.web module.application.aws_instance.web
```

Lệnh chỉ thay đổi địa chỉ mà Terraform dùng để theo dõi object trong state. Nó không gọi API để đổi tên máy chủ hoặc tạo lại máy chủ. Tuy nhiên, nếu destination không khớp cấu hình mới hoặc chọn nhầm source, plan sau đó có thể tạo thay đổi ngoài dự kiến.

Với migration thông thường trong cấu hình version-controlled, moved block thường dễ review và lặp lại hơn vì mapping được lưu cùng code. state mv cần quy trình vận hành riêng vì thao tác trực tiếp lên state.

## 15. Sao lưu state trước khi migration

Trước khi thay đổi state, lưu bản sao lưu an toàn. Với backend hỗ trợ state pull, có thể dùng:

```bash
terraform state pull > state-before-refactor.json
```

State có thể chứa password, token, connection string và thuộc tính nhạy cảm dù chúng được đánh dấu sensitive trong HCL. Bản backup phải được lưu ở nơi mã hóa, giới hạn quyền truy cập, có thời hạn retention và không commit vào Git.

Nếu dùng Terraform Cloud hoặc backend có state versioning, ghi lại state version hiện tại và cách khôi phục theo quy trình của backend. Không giả định mọi backend đều có cùng cơ chế restore.

Trước migration, ghi lại:

- Workspace và backend đang dùng.
- State lineage/serial hoặc state version tương ứng.
- Resource address cũ.
- Remote object ID.
- Resource address mới.
- Provider configuration và region/account.
- Thời điểm, người thực hiện và change record.

## 16. State mv với remote backend và locking

Khi dùng remote backend, Terraform có thể khóa state trong các thao tác hỗ trợ locking. Giữ locking bật trong migration và dùng -lock-timeout phù hợp để chờ lock nếu state đang được sử dụng.

Không chạy song song các thao tác sau trên cùng state:

- terraform apply.
- terraform state mv.
- terraform state rm.
- terraform import hoặc các thao tác ghi state khác.
- Một pipeline khác đang thay đổi cùng workspace.

Nếu backend không hỗ trợ locking, cần cơ chế phối hợp để bảo đảm chỉ một người hoặc pipeline ghi state tại một thời điểm. Không tự ý bỏ qua lock để làm migration nhanh hơn.

## 17. Chuyển resource giữa hai state khác nhau

moved block di chuyển địa chỉ trong cùng một state. Nó không tự chuyển resource giữa hai backend/workspace độc lập.

Khi cần chuyển ownership từ state A sang state B, đây là một migration state riêng:

1. Đóng băng thay đổi ở cả hai state.
2. Xác nhận remote object ID và owner hiện tại.
3. Sao lưu state A và state B.
4. Chọn phương pháp chuyển state được backend và Terraform version hỗ trợ.
5. Bảo đảm object không bị quản lý đồng thời trong hai state.
6. Xác minh object đã xuất hiện đúng một lần trong state đích.
7. Xác minh state nguồn không còn quản lý object đó.
8. Tạo plan ở cả hai state để kiểm tra không có create/destroy ngoài ý muốn.

Tùy backend, quy trình có thể dùng state migration được hỗ trợ, thao tác state move giữa state file, hoặc import vào state đích rồi loại địa chỉ khỏi state nguồn sau khi đã xác minh. Không áp dụng máy móc một lệnh cho mọi backend. Cần giữ backup và khóa phù hợp cho cả hai state.

Không dùng terraform state rm ở state nguồn trước khi state đích nhận diện đúng object. Nếu làm vậy, lần apply tiếp theo ở state nguồn hoặc state đích có thể tạo resource trùng hoặc để object không còn owner.

## 18. Phân biệt move với import

Move áp dụng khi Terraform đã quản lý object trong state và nhóm muốn đổi địa chỉ theo cấu hình mới.

Import áp dụng khi object từ xa tồn tại nhưng chưa được địa chỉ Terraform đích quản lý trong state.

Ví dụ import block:

```hcl
import {
  to = module.application.aws_instance.web
  id = "i-0123456789abcdef0"
}
```

Không dùng import để thay thế moved block khi resource đã có trong state cũ. Import một object đang được quản lý ở địa chỉ khác có thể tạo tình trạng một remote object được ghi nhận ở nhiều địa chỉ/state. Nếu object đã nằm trong state, hãy dùng moved block hoặc quy trình state migration phù hợp.

## 19. Giữ provider configuration tương thích

Resource trong child module sử dụng provider configuration được truyền từ root module hoặc provider mặc định theo quy tắc của Terraform. Khi chuyển resource vào module:

- Giữ cùng cloud account, subscription/project và region.
- Kiểm tra provider alias nếu resource trước đây dùng alias.
- Truyền provider rõ ràng qua providers map khi module cần alias.
- Giữ provider source và version tương thích.
- Chạy terraform init khi thay đổi module/provider dependency theo yêu cầu.
- Không xóa provider configuration cũ nếu state vẫn còn resource gắn với nó.

Ví dụ truyền provider alias:

```hcl
provider "aws" {
  alias  = "workload"
  region = var.workload_region
}

module "application" {
  source = "./modules/application"

  providers = {
    aws = aws.workload
  }
}
```

Module con cần khai báo yêu cầu provider tương ứng. Việc chuyển resource address không tự bảo đảm resource được quản lý ở cùng account/region nếu provider mapping thay đổi. Hãy xác nhận provider context trước khi apply.

## 20. Giữ output và dependency contract ổn định

Khi chuyển resource vào module, các module hoặc root outputs đang tham chiếu trực tiếp resource cũ phải được cập nhật. Thay vì để caller phụ thuộc sâu vào địa chỉ nội bộ, module nên xuất output có ý nghĩa:

```hcl
output "instance_id" {
  description = "ID của instance ứng dụng"
  value       = aws_instance.web.id
}

output "private_ip" {
  description = "Địa chỉ IP nội bộ của instance"
  value       = aws_instance.web.private_ip
}
```

Root module sử dụng:

```hcl
module "application" {
  source = "./modules/application"
}

output "application_instance_id" {
  value = module.application.instance_id
}
```

Output contract ổn định giúp caller ít phụ thuộc vào cách module tổ chức resource bên trong. Khi refactor, kiểm tra mọi reference, output, depends_on, data source và module input liên quan.

## 21. Kiểm tra plan sau khi thêm moved block

Sau khi cập nhật cấu hình và moved block, tạo plan có lưu file:

```bash
terraform plan -out=tfplan
terraform show tfplan
```

Với một refactor chỉ đổi địa chỉ, plan thường thể hiện dòng migration tương tự:

```text
# aws_instance.web has moved to module.application.aws_instance.web
```

Nếu không có thay đổi thuộc tính khác, phần tổng kết dự kiến là:

```text
Plan: 0 to add, 0 to change, 0 to destroy.
```

Đây là kết quả mong đợi cho một address-only refactor. Nếu plan có -/+ (destroy and then create), + hoặc - ở resource đang chuyển, dừng lại để tìm nguyên nhân. Không apply chỉ vì moved block đã được khai báo.

Một plan có 0 to add, 0 to change, 0 to destroy vẫn cần được xem cùng toàn bộ nội dung plan và thông báo migration. Nếu có thay đổi thuộc tính được yêu cầu trong cùng commit, cần tách hoặc giải thích riêng.

## 22. Dấu hiệu plan cần dừng để điều tra

| Dấu hiệu | Nguyên nhân có thể | Việc cần kiểm tra |
| --- | --- | --- |
| Resource cũ bị destroy và resource mới bị create | Thiếu moved mapping hoặc địa chỉ sai | So sánh from/to với state list và cấu hình |
| Plan báo không tìm thấy source address | State đã chuyển hoặc source address không đúng | Đọc lại state và xác định workspace |
| Plan đề xuất replacement | Có thuộc tính immutable thay đổi | So sánh AMI, subnet, region, provider và schema |
| Module/resource mới có nhiều unknown | Input/output hoặc data source bị trì hoãn | Kiểm tra dependency và giá trị đầu vào |
| Provider báo lỗi configuration | Provider alias hoặc required_providers chưa đúng | Kiểm tra provider mapping và module declaration |
| Một số workspace vẫn đề xuất destroy/create | Workspace đó chưa migration mapping/state | Kiểm tra từng state riêng |

Nếu chưa giải thích được mọi thao tác destroy/create, không tiếp tục apply. Quay lại cấu hình, state backup và mapping để xác định điểm sai.

## 23. Apply và xác minh sau migration

Khi plan đã được review và không có thay đổi hạ tầng ngoài ý muốn, apply đúng saved plan:

```bash
terraform apply tfplan
```

Sau apply:

1. Chạy terraform state list và xác nhận địa chỉ mới tồn tại.
2. Chạy terraform state show trên địa chỉ mới.
3. Xác nhận remote ID không đổi.
4. Xác nhận địa chỉ cũ không còn trong state.
5. Kiểm tra output của root module.
6. Tạo một plan mới để xác nhận trạng thái ổn định.
7. Kiểm tra dịch vụ từ góc nhìn vận hành nếu thay đổi có liên quan đến workload.

Plan tiếp theo lý tưởng không còn đề xuất migration hoặc thay đổi không mong muốn. Nếu state đã chuyển nhưng output hoặc dependency sai, sửa cấu hình theo plan mới có kiểm soát; không tự ý rollback state bằng cách ghi đè backup cũ.

## 24. Xử lý nhiều workspace và môi trường

Một root module có thể được dùng bởi nhiều workspace hoặc backend state khác nhau. moved block nằm trong cấu hình dùng chung, nhưng mỗi state cần được migration khi chạy plan/apply trên workspace đó.

Quy trình rollout:

1. Thử migration trên workspace development.
2. Xác nhận plan không tạo/destroy resource.
3. Apply và xác minh remote ID.
4. Thực hiện tương tự ở staging.
5. Review production state riêng và kiểm tra backup/lock.
6. Apply production trong change window phù hợp.
7. Theo dõi mọi workspace còn ở địa chỉ cũ.

Không xóa moved block chỉ vì development đã thành công. Mỗi workspace có state riêng và có thể đang ở một địa chỉ khác nhau.

## 25. Xử lý khi đã dùng state mv nhưng cấu hình chưa đúng

Nếu đã chuyển state address thủ công nhưng plan tiếp theo vẫn có diff:

- Dừng apply.
- Đọc state tại địa chỉ mới.
- Kiểm tra remote ID và provider context.
- So sánh cấu hình mới với thuộc tính thực tế.
- Xác định diff là update hợp lệ, replacement hay do mapping sai.
- Khôi phục theo state backup/version chỉ khi đã xác định chính xác điểm cần phục hồi và có kế hoạch tránh ghi đè thay đổi mới.

Không chạy state mv ngược chỉ để làm mất diff. Di chuyển ngược chỉ thay address trong state; nó không sửa sai khác giữa HCL và remote object.

## 26. Những anti-pattern thường gặp

| Anti-pattern | Rủi ro | Cách làm tốt hơn |
| --- | --- | --- |
| Đổi tên resource mà không khai báo moved mapping | Terraform có thể đề xuất destroy/create | Dùng moved block hoặc state migration có kiểm soát |
| Sửa nhiều thuộc tính cùng lúc chuyển module | Khó phân biệt refactor với thay đổi hạ tầng | Tách address migration khỏi functional change |
| Dùng state rm rồi apply để đổi địa chỉ | Object mất owner và có thể bị tạo trùng | Dùng moved block hoặc state mv |
| Ánh xạ count index theo phỏng đoán | Có thể gắn nhầm state với instance | Đối chiếu remote ID và mapping từng instance |
| Đổi provider alias khi chuyển module mà không kiểm tra | Có thể truy cập sai account/region | Truyền provider rõ ràng và xác minh context |
| Xóa moved block sau một workspace | Workspace khác có thể chưa migration | Chờ tất cả state liên quan được nâng cấp |
| Apply plan có destroy/create chưa giải thích | Có thể gây downtime hoặc mất dữ liệu | Dừng và điều tra plan |
| Di chuyển giữa hai state bằng moved block | Cơ chế không hỗ trợ state boundary riêng | Dùng quy trình state migration giữa hai state |

## 27. Bài thực hành tổng hợp

Giả sử root module đang quản lý một EC2 instance với địa chỉ aws_instance.web. Nhóm muốn đưa resource vào module application, đổi tên resource thành frontend, đồng thời giữ nguyên instance đang chạy.

**Yêu cầu:**

1. Ghi lại workspace, backend, địa chỉ hiện tại và remote instance ID.
2. Sao lưu state theo chính sách của backend.
3. Tạo child module modules/application.
4. Chuyển resource block vào child module và đổi local name thành frontend.
5. Truyền các input cần thiết như AMI ID, instance type và subnet ID.
6. Thêm moved mapping từ aws_instance.web tới module.application.aws_instance.frontend.
7. Cập nhật output và reference của root module.
8. Tạo plan và xác nhận resource được move, không có replacement.
9. Apply saved plan trong môi trường thử nghiệm.
10. Xác nhận địa chỉ mới giữ nguyên remote instance ID.
11. Tạo plan lần nữa và xác nhận không có thay đổi ngoài ý muốn.
12. Lặp lại theo từng workspace sau khi được review.

Mapping chính:

```hcl
module "application" {
  source        = "./modules/application"
  ami_id        = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}

moved {
  from = aws_instance.web
  to   = module.application.aws_instance.frontend
}
```

Kết quả cần đạt: state ghi nhận resource ở địa chỉ mới; remote instance ID không đổi; plan không đề xuất tạo hoặc xóa instance; output và các module caller tiếp tục hoạt động.

## 28. Checklist trước và sau khi chuyển resource

**Trước khi refactor**

- [ ] Đã xác nhận backend, workspace, account và region.
- [ ] Đã lưu địa chỉ cũ và remote object ID.
- [ ] Đã sao lưu state hoặc xác định state version có thể khôi phục.
- [ ] Đã xác nhận không có plan/apply khác đang ghi cùng state.
- [ ] Đã chuẩn bị địa chỉ đích và resource/module mới.
- [ ] Đã kiểm tra provider configuration và module requirements.
- [ ] Đã lập mapping cho từng instance count hoặc for_each.

**Khi refactor**

- [ ] Chỉ thay đổi cấu trúc/địa chỉ trong phạm vi đã định.
- [ ] moved block có đúng from và to.
- [ ] Module mới nhận đủ input và provider.
- [ ] Output/reference của caller đã được cập nhật.
- [ ] Không vô tình đổi thuộc tính buộc resource replacement.

**Trước apply**

- [ ] Plan thể hiện đúng migration address.
- [ ] Không có destroy/create ngoài dự kiến.
- [ ] Mọi diff thuộc tính đều được giải thích.
- [ ] Saved plan thuộc đúng workspace và state vừa review.
- [ ] Đã có approval theo quy trình môi trường.

**Sau apply**

- [ ] Địa chỉ mới xuất hiện trong state.
- [ ] Địa chỉ cũ không còn trong state.
- [ ] Remote object ID không đổi.
- [ ] Output và caller hoạt động.
- [ ] Plan tiếp theo ổn định.
- [ ] Mọi workspace liên quan đã được migration hoặc có kế hoạch rõ ràng.

## 29. Tự kiểm tra mức độ hiểu bài

1. Resource address khác remote object ID như thế nào?
2. Vì sao đổi tên local resource có thể làm Terraform đề xuất destroy/create?
3. moved block khai báo ở đâu và cần những địa chỉ nào?
4. Làm thế nào chuyển resource từ root module vào child module?
5. Khi đổi tên module call, địa chỉ của resource bên trong thay đổi ra sao?
6. Vì sao chuyển count sang for_each cần mapping từng instance?
7. terraform state mv khác moved block ở cách vận hành nào?
8. Vì sao cần backup state và locking trước migration?
9. Khi nào cần quy trình migration giữa hai state thay vì moved block?
10. Import khác move ở tình huống nào?
11. Những dấu hiệu nào trong plan buộc phải dừng trước apply?
12. Làm sao xác nhận resource không bị tạo lại sau refactor?

Khi hoàn thành bài thực hành, người học có thể thay đổi cấu trúc Terraform một cách có kiểm soát, giữ nguyên định danh của hạ tầng từ xa, xác minh state migration bằng plan và tránh downtime do Terraform hiểu nhầm một resource cũ thành resource mới.
