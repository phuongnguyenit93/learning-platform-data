# Chuyển resource vào module và giữ ánh xạ tới tài nguyên hiện có

## Mục tiêu

Khi cấu hình Terraform phát triển, một resource ban đầu được khai báo trực tiếp trong root module có thể cần được chuyển vào child module để tái sử dụng hoặc tách trách nhiệm. Nếu chỉ xóa resource block cũ rồi thêm một resource block mới trong module, Terraform có thể hiểu đó là hai địa chỉ khác nhau và đề xuất destroy tài nguyên cũ cùng create tài nguyên mới. Với resource đang phục vụ production, hành vi này có thể gây gián đoạn hoặc mất dữ liệu.

Terraform cung cấp cơ chế di chuyển địa chỉ resource trong state để refactor cấu trúc HCL mà vẫn giữ ownership của tài nguyên thật. Bài học này hướng dẫn cách chuyển resource vào module bằng `moved` block hoặc `terraform state mv`, cách xác minh ánh xạ mới và cách triển khai thay đổi an toàn qua nhiều workspace.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương `Tái cấu trúc an toàn`, trọng tâm là thay đổi địa chỉ quản lý trong Terraform mà không vô tình thay đổi tài nguyên đang tồn tại.

Sau khi hoàn thành, bạn có thể:

- Giải thích vì sao chuyển resource vào module làm thay đổi resource address.
- Phân biệt refactor cấu hình với thay đổi hạ tầng thật.
- Dùng `moved` block để khai báo địa chỉ cũ và địa chỉ mới.
- Chuyển resource từ root module vào child module mà giữ nguyên resource identity.
- Xử lý địa chỉ có `count`, `for_each` và module instance key.
- Dùng `terraform state mv` trong migration có kiểm soát khi phù hợp.
- Đọc plan để xác nhận Terraform nhận diện thao tác move thay vì destroy/create.
- Lập kế hoạch migration cho nhiều workspace/state và giữ lại lịch sử moved block cần thiết.

## Resource address là danh tính trong cấu hình Terraform

Terraform nhận diện một resource thông qua địa chỉ trong cấu hình. Ví dụ resource khai báo trực tiếp ở root module:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Địa chỉ của resource này là:

```text
aws_instance.app
```

Khi chuyển resource vào child module `application`, cấu trúc có thể trở thành:

```hcl
module "application" {
  source = "./modules/application"

  ami_id       = var.ami_id
  instance_type = "t3.small"
}
```

Trong `modules/application/main.tf`, resource có thể được khai báo:

```hcl
resource "aws_instance" "this" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Địa chỉ mới là:

```text
module.application.aws_instance.this
```

Terraform state vẫn đang ghi địa chỉ cũ `aws_instance.app`. Nếu không khai báo mối liên hệ giữa hai địa chỉ, Terraform có thể xem địa chỉ cũ đã bị xóa khỏi cấu hình và địa chỉ mới là resource cần tạo. Mục tiêu của refactor an toàn là nói cho Terraform biết hai địa chỉ này đại diện cho cùng một resource đã tồn tại.

## Refactor cấu trúc không đồng nghĩa thay đổi tài nguyên

Có hai loại thay đổi cần phân biệt:

| Loại thay đổi | Ví dụ | Tác động mong muốn |
|---|---|---|
| Refactor địa chỉ | Chuyển `aws_instance.app` vào `module.application.aws_instance.this` | Cập nhật địa chỉ trong state, giữ nguyên resource thật |
| Thay đổi thuộc tính hạ tầng | Đổi AMI, instance type hoặc subnet | Provider có thể update hoặc replace resource tùy thuộc tính |

Khi chuyển resource vào module, hãy cố gắng giữ các thuộc tính resource giống trạng thái trước refactor. Tách riêng thay đổi địa chỉ khỏi thay đổi cấu hình sẽ giúp đọc plan dễ hơn và xác định nguyên nhân nếu Terraform đề xuất update hoặc replace.

Một lần refactor thành công thường cho plan thông báo resource đã được moved từ địa chỉ cũ sang địa chỉ mới, và không có hành động create/destroy ngoài ý muốn. Nếu plan đồng thời hiển thị thay đổi thuộc tính, hãy xem đó là một thay đổi bổ sung cần giải thích và review riêng.

## Cách 1: Dùng moved block

`moved` block khai báo địa chỉ trước đây và địa chỉ hiện tại của resource. Terraform hỗ trợ moved block từ phiên bản 1.1.0.

Trong root module, thêm:

```hcl
moved {
  from = aws_instance.app
  to   = module.application.aws_instance.this
}
```

Trong đó:

- `from` là địa chỉ đang được lưu trong state trước khi refactor.
- `to` là địa chỉ mới tồn tại trong cấu hình sau refactor.
- Cả hai địa chỉ phải chỉ tới resource tương thích để Terraform có thể chuyển state.

`moved` block đặt trong module configuration, thường ở root module điều phối việc chuyển resource. Nó không tạo resource mới và không gọi API để đổi ID của tài nguyên cloud; Terraform chỉ chuyển ánh xạ state từ địa chỉ cũ sang địa chỉ mới.

### Ví dụ hoàn chỉnh

Trước refactor, root module có:

```hcl
resource "aws_instance" "app" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.subnet_id
  vpc_security_group_ids = var.security_group_ids

  tags = {
    Name        = "orders-api"
    Environment = var.environment
  }
}
```

Sau refactor, tạo `modules/application/variables.tf`:

```hcl
variable "ami_id" {
  description = "AMI ID của ứng dụng."
  type        = string
}

variable "instance_type" {
  description = "Loại EC2 instance."
  type        = string
}

variable "subnet_id" {
  description = "Subnet triển khai ứng dụng."
  type        = string
}

variable "security_group_ids" {
  description = "Các security group gắn với instance."
  type        = list(string)
}

variable "environment" {
  description = "Môi trường triển khai."
  type        = string
}
```

Tạo `modules/application/main.tf`:

```hcl
resource "aws_instance" "this" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.subnet_id
  vpc_security_group_ids = var.security_group_ids

  tags = {
    Name        = "orders-api"
    Environment = var.environment
  }
}
```

Root module gọi child module và giữ moved block:

```hcl
module "application" {
  source = "./modules/application"

  ami_id             = var.ami_id
  instance_type      = var.instance_type
  subnet_id          = var.subnet_id
  security_group_ids = var.security_group_ids
  environment        = var.environment
}

moved {
  from = aws_instance.app
  to   = module.application.aws_instance.this
}
```

Sau khi chuyển, xóa resource block cũ khỏi root module. Các input được truyền vào module cần giữ nguyên giá trị trước refactor. Nếu provider configuration được chỉ định riêng, hãy bảo đảm child module nhận đúng provider từ root module.

### Đọc plan có moved block

Chạy:

```shell
terraform init
terraform fmt -recursive
terraform validate
terraform plan
```

Plan cần thể hiện resource được chuyển từ địa chỉ cũ sang địa chỉ mới. Cách hiển thị chính xác tùy phiên bản Terraform, nhưng thông tin quan trọng là Terraform nhận diện thao tác move và không đề xuất destroy/create chỉ vì địa chỉ thay đổi.

Nếu plan hiển thị `-/+` hoặc một hành động destroy/create cho resource đã refactor, dừng lại. Kiểm tra `from`, `to`, resource type, module path, key/index, provider mapping và các thuộc tính đã thay đổi. Không apply để “thử xem” khi plan chưa giải thích được.

## Chuyển resource có count hoặc for_each

Resource dùng `count` hoặc `for_each` có địa chỉ instance riêng. Khi chuyển vào module, cần bảo toàn đúng index hoặc key để Terraform ánh xạ đúng tài nguyên.

### Resource dùng count

Trước refactor:

```hcl
resource "aws_instance" "worker" {
  count         = 2
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Các địa chỉ instance là:

```text
aws_instance.worker[0]
aws_instance.worker[1]
```

Nếu module mới có một resource `aws_instance.this` với `count` tương ứng, có thể khai báo moved block cho địa chỉ resource đầy đủ khi toàn bộ tập instance giữ cùng cấu trúc và index. Nếu cần ánh xạ từng instance khác nhau, khai báo rõ địa chỉ có index:

```hcl
moved {
  from = aws_instance.worker[0]
  to   = module.application.aws_instance.this[0]
}

moved {
  from = aws_instance.worker[1]
  to   = module.application.aws_instance.this[1]
}
```

Không thay đổi thứ tự danh sách hoặc logic `count` trong cùng một bước nếu chưa đánh giá tác động. Nếu index mới không còn đại diện cho cùng instance, cần mapping chính xác thay vì dựa vào thứ tự.

### Resource dùng for_each

Trước refactor:

```hcl
resource "aws_instance" "service" {
  for_each      = var.services
  ami           = each.value.ami_id
  instance_type = each.value.instance_type
}
```

State có các địa chỉ như:

```text
aws_instance.service["api"]
aws_instance.service["worker"]
```

Nếu module mới cũng được gọi bằng cùng keys và resource bên trong giữ keys tương ứng, có thể khai báo mapping cho từng key:

```hcl
module "application" {
  source   = "./modules/application"
  for_each = var.services

  service = each.value
}

moved {
  from = aws_instance.service["api"]
  to   = module.application["api"].aws_instance.this
}

moved {
  from = aws_instance.service["worker"]
  to   = module.application["worker"].aws_instance.this
}
```

Ví dụ giả định mỗi module instance chứa một resource `aws_instance.this` không có `count` hoặc `for_each` bên trong. Nếu resource bên trong module cũng có key/index, địa chỉ `to` phải bao gồm phần đó. Key string cần được viết đúng cú pháp địa chỉ Terraform.

Khi đổi key `for_each`, đừng giả định Terraform biết hai key cũ và mới đại diện cho cùng tài nguyên. Dùng moved block ánh xạ key cũ sang địa chỉ mới một cách tường minh và kiểm tra từng resource ID trong plan.

## Chuyển cả module hoặc module instance

Ngoài resource riêng lẻ, có thể refactor tên module call hoặc di chuyển một module instance. Ví dụ đổi tên module call:

```hcl
module "old_application" {
  source = "./modules/application"
}

moved {
  from = module.old_application
  to   = module.application
}
```

Trong cấu hình cuối cùng, giữ module call `application` và bỏ block cũ `old_application`. Moved block cho biết toàn bộ địa chỉ module cũ được chuyển sang địa chỉ module mới. Các resource bên trong module được giữ ánh xạ tương ứng nếu cấu trúc resource tương thích.

Với module dùng `for_each` hoặc `count`, địa chỉ module có key/index. Nếu chỉ chuyển một instance, nêu rõ instance trong `from` và `to`, ví dụ:

```hcl
moved {
  from = module.application["legacy"]
  to   = module.application["api"]
}
```

Chỉ dùng mapping này nếu module instance đích thực sự đại diện cho cùng tập resource trước đó. Đổi key không được làm thay đổi ý nghĩa nghiệp vụ hoặc khiến resource của service này bị gán sang service khác.

## Cách 2: Dùng terraform state mv

`terraform state mv` là thao tác imperative để di chuyển địa chỉ trong state. Cách này có thể hữu ích khi thực hiện migration một lần, phối hợp chuyển ownership hoặc khi cần cập nhật state theo runbook cụ thể.

Ví dụ chuyển resource từ root vào module:

```shell
terraform state mv \
  'aws_instance.app' \
  'module.application.aws_instance.this'
```

Trên PowerShell, có thể chạy một dòng:

```powershell
terraform state mv 'aws_instance.app' 'module.application.aws_instance.this'
```

Lệnh đọc state hiện tại và chuyển địa chỉ resource trong state sang địa chỉ mới. Nó không tạo hoặc xóa EC2 instance trên cloud. Cấu hình phải được cập nhật tương ứng để địa chỉ nguồn không còn là địa chỉ đích mong muốn và địa chỉ mới tồn tại.

Trước khi chạy `state mv`:

1. Xác nhận đúng working directory, backend và workspace.
2. Tạm dừng các pipeline hoặc operator có thể ghi cùng state.
3. Tạo backup state và xác minh có thể đọc.
4. Xác nhận resource address nguồn và đích chính xác.
5. Bảo đảm resource block mới tương thích với resource cũ.
6. Dùng backend locking; không tắt lock để vượt qua lỗi cạnh tranh.

Sau lệnh, kiểm tra:

```shell
terraform state list
terraform state show module.application.aws_instance.this
terraform plan
```

`state mv` cập nhật state trực tiếp. Nếu thao tác giữa chừng thất bại hoặc địa chỉ đích sai, dừng các pipeline, xem lại backup và state hiện tại trước khi thử lại. Không chạy lặp lệnh một cách mù quáng.

## Chọn moved block hay state mv?

| Tiêu chí | `moved` block | `terraform state mv` |
|---|---|---|
| Cách khai báo | Trong HCL, được review cùng thay đổi cấu hình | Lệnh CLI tác động trực tiếp tới state |
| Tái lập | Có thể áp dụng qua các workspace/state khi chúng dùng cấu hình chứa moved block | Cần thực hiện riêng cho từng state cần di chuyển |
| Review | Plan hiển thị việc chuyển địa chỉ trước khi apply | Thao tác state diễn ra trực tiếp, cần runbook và backup |
| Phù hợp | Refactor có thể khai báo và lưu trong repository | Migration vận hành một lần hoặc trường hợp cần thao tác state trực tiếp |
| Lịch sử | Có thể giữ block làm migration history cho người dùng cũ | Lịch sử thường nằm trong change record/runbook |

Ưu tiên `moved` block cho refactor cấu hình có thể mô tả bằng HCL và cần review qua plan. Dùng `terraform state mv` khi có lý do vận hành cụ thể và đã có quy trình khóa, backup cùng xác minh. Không cần dùng cả hai cơ chế cho cùng một địa chỉ trong cùng một lần migration; chọn một phương pháp rõ ràng để tránh trạng thái không nhất quán.

## Giữ nguyên provider configuration khi chuyển vào module

Resource trước refactor có thể dùng provider mặc định hoặc provider alias. Khi chuyển vào child module, cần bảo đảm module nhận đúng provider configuration.

Ví dụ root module có alias:

```hcl
provider "aws" {
  alias  = "production"
  region = var.aws_region
}

module "application" {
  source = "./modules/application"

  providers = {
    aws = aws.production
  }

  ami_id = var.ami_id
}
```

Child module khai báo provider requirement của chính nó:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

Nếu provider configuration thay đổi trong cùng lúc với resource address, plan có thể chứa thay đổi thuộc tính hoặc thao tác API không liên quan tới refactor. Hãy giữ nguyên account, region, role và provider alias trong lần chuyển đầu tiên; thực hiện thay đổi provider riêng sau khi địa chỉ mới đã ổn định.

## Quy trình refactor an toàn theo từng bước

### Bước 1: Kiểm kê địa chỉ hiện tại

Chạy từ root module và workspace đúng:

```shell
terraform workspace show
terraform state list
terraform state show aws_instance.app
```

Ghi nhận resource address, ID thật, provider, workspace, backend key và các resource phụ thuộc. Xác định resource có đang được một state khác quản lý không.

### Bước 2: Tạo backup và đóng băng thay đổi

Tạo backup state theo quy trình của backend, bảo đảm locking và tạm dừng các apply job trên state trong thời gian migration. Với remote backend, kiểm tra versioning và quyền restore. Không chỉnh sửa trực tiếp JSON state.

### Bước 3: Tạo child module

Chuyển resource block vào module mới. Tách input variables cho các giá trị cần truyền từ root module. Giữ nguyên resource type, các thuộc tính, lifecycle settings và provider mapping trong lần refactor đầu tiên.

### Bước 4: Gọi module và khai báo địa chỉ cũ/mới

Thêm module call vào root module và khai báo `moved` block. Đối với `count` hoặc `for_each`, kiểm tra key/index của cả địa chỉ nguồn và đích. Không thay đổi naming, AMI, subnet, tags hoặc thuộc tính khác nếu mục tiêu chỉ là di chuyển cấu trúc.

### Bước 5: Format, validate và review plan

```shell
terraform fmt -recursive
terraform validate
terraform plan -out=refactor.tfplan
terraform show refactor.tfplan
```

Xác nhận plan thể hiện move và không có destroy/create ngoài dự kiến. Nếu có update, replace hoặc destroy, phân loại nguyên nhân trước khi tiếp tục.

### Bước 6: Apply và xác minh state

Sau khi plan được review và phê duyệt:

```shell
terraform apply refactor.tfplan
terraform state list
terraform state show module.application.aws_instance.this
```

Xác minh địa chỉ mới trỏ tới cùng resource ID. Chạy một plan mới để kiểm tra cấu hình và state đã hội tụ; kết quả lý tưởng là không còn thay đổi cho phần refactor.

### Bước 7: Lặp lại cho từng workspace/state

Nếu cùng root module được dùng với nhiều CLI workspace, kiểm tra từng workspace có resource address cũ trong state hay không. Moved block phải được áp dụng cho từng state có địa chỉ cũ; không giả định việc apply ở workspace `dev` tự cập nhật state của `staging` hoặc `prod`.

Với backend/root module riêng, thực hiện migration trong từng state theo lịch và approval của owner. Giữ backup và record kết quả cho từng môi trường.

## Moved block trong module tái sử dụng

Nếu bạn phát triển module dùng bởi nhiều root module khác nhau, moved block có thể giúp người dùng nâng cấp module mà không cần tự chạy state migration. Ví dụ module version mới đổi tên resource nội bộ:

```hcl
resource "aws_security_group" "service" {
  name = var.security_group_name
}

moved {
  from = aws_security_group.this
  to   = aws_security_group.service
}
```

Người dùng nâng cấp module có state theo địa chỉ cũ sẽ được Terraform chuyển sang địa chỉ mới khi plan. Với module Registry, giữ moved block đủ lâu để những người dùng còn state cũ có thể nâng cấp an toàn. Xóa moved block quá sớm có thể khiến người dùng cũ thấy Terraform đề xuất destroy/create.

Trong root module nội bộ, chỉ cân nhắc xóa moved block sau khi tất cả workspace/state cần migration đã được cập nhật và chính sách repository cho phép loại bỏ migration history. Với module công khai hoặc chia sẻ cho nhiều nhóm, giữ moved block thường an toàn hơn.

## Khi plan không thể chuyển state như mong muốn

Một số tình huống có thể làm migration không hợp lệ hoặc tạo plan ngoài dự kiến:

- Địa chỉ `from` không tồn tại trong state đang chọn.
- Địa chỉ `to` sai module path, resource name hoặc instance key.
- Resource type ở địa chỉ mới không tương thích với state cũ.
- Module call chưa tồn tại hoặc module source chưa được khởi tạo.
- Provider configuration hoặc alias đã đổi cùng lúc.
- Giá trị input mới khác giá trị resource hiện có.
- `count`/`for_each` thay đổi index hoặc key ngoài chủ đích.
- State đang bị một pipeline khác cập nhật hoặc backend lock không được giữ.

Khi gặp lỗi, dừng trước apply. Xác minh state bằng `terraform state list` và `terraform state show`, đối chiếu resource ID thật với địa chỉ mong muốn, rồi sửa mapping hoặc cấu hình. Không xóa state entry để làm plan “sạch” nếu chưa có phương án ownership rõ ràng.

## Những thao tác dễ gây mất ownership

### Xóa resource block cũ mà không có mapping

Terraform không tự suy ra resource mới trong module chính là resource cũ ở root. Nếu không có moved block hoặc state migration, plan có thể đề xuất destroy/create.

### Dùng state rm thay cho state mv

`terraform state rm` loại bỏ ánh xạ khỏi state mà không xóa tài nguyên thật. Nó không chuyển địa chỉ tới module mới. Nếu dùng nhầm, resource trở thành unmanaged và lần plan sau có thể đề xuất tạo một resource mới.

### Import lại khi resource vẫn thuộc state cũ

Import cùng resource vào state mới trong khi state cũ vẫn quản lý nó tạo ownership trùng. Hãy chuyển state có kiểm soát hoặc dùng moved block trong cùng state, không import để né lỗi địa chỉ.

### Thay đổi thuộc tính cùng lúc với địa chỉ

Đổi instance type, subnet, AMI hoặc lifecycle trong cùng commit khiến khó phân biệt thay đổi do refactor với thay đổi hạ tầng. Tách thành các bước riêng để plan có thể được review rõ ràng.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Plan đề xuất destroy resource cũ và create resource trong module | Chưa có moved block hoặc state chưa được chuyển | Kiểm tra địa chỉ cũ/mới và khai báo mapping đúng |
| `moved` block báo địa chỉ nguồn không tồn tại | Đang chọn sai workspace/state hoặc địa chỉ nguồn sai | Chạy `workspace show`, `state list` và xác minh backend/key |
| Địa chỉ đích không hợp lệ | Module call/resource chưa tồn tại hoặc sai key/index | Kiểm tra module source, resource name và instance address |
| Plan có replace dù đã có moved block | Thuộc tính resource cũng thay đổi hoặc resource type/provider state không tương thích | Tách refactor khỏi thay đổi thuộc tính; kiểm tra provider schema và diff |
| Một workspace đã move nhưng workspace khác vẫn destroy/create | Chỉ migration một state | Áp dụng moved block hoặc migration riêng trong từng workspace/state |
| `state mv` báo object không tồn tại | Sai address, state chưa được init hoặc workspace khác | Xác minh backend, workspace và `terraform state list` |
| Resource biến mất khỏi state sau migration | Dùng `state rm` hoặc chuyển sai state | Dừng pipeline, khôi phục backup/ownership theo runbook và xác minh ID |
| Module mới dùng nhầm account/region | Provider alias không được truyền đúng | Khôi phục provider mapping và xác minh identity trước apply |
| Người dùng module cũ gặp destroy/create sau nâng cấp | Moved block đã bị xóa trước khi họ migrate state | Khôi phục migration block hoặc cung cấp hướng dẫn chuyển state có kiểm soát |

## Checklist trước khi apply refactor

- [ ] Đúng root module, backend, state key và workspace.
- [ ] Resource nguồn đang tồn tại trong state và ID thật đã được xác nhận.
- [ ] Resource đích tồn tại trong cấu hình mới và có đúng type.
- [ ] `moved` block hoặc state migration ánh xạ chính xác địa chỉ cũ sang mới.
- [ ] `count` index, `for_each` key và module instance address được giữ đúng.
- [ ] Provider source, account, region, role và alias không đổi ngoài chủ đích.
- [ ] Thuộc tính resource được giữ nguyên trong bước refactor.
- [ ] State backup có thể phục hồi và locking được bật.
- [ ] Plan thể hiện move, không có destroy/create/replace ngoài dự kiến.
- [ ] Mọi update bổ sung đã được giải thích và phê duyệt riêng.
- [ ] Đã xác định các workspace/state khác cần áp dụng migration.
- [ ] Có kế hoạch giữ moved block cho tới khi mọi state cần thiết được chuyển.

## Bài tự kiểm tra

1. Vì sao `aws_instance.app` và `module.application.aws_instance.this` là hai địa chỉ khác nhau dù có thể cùng đại diện cho một EC2 instance?
2. `moved` block làm thay đổi state hay gọi API để tạo lại resource?
3. Khi resource dùng `for_each`, cần bảo toàn thông tin nào trong địa chỉ nguồn và đích?
4. Khác biệt chính giữa `moved` block và `terraform state mv` là gì?
5. Vì sao cần kiểm tra từng workspace khi chuyển resource vào module?
6. Điều gì xảy ra nếu dùng `terraform state rm` thay cho thao tác move?
7. Vì sao nên giữ provider configuration và thuộc tính resource ổn định trong lần refactor đầu tiên?
8. Khi nào có thể cân nhắc gỡ moved block khỏi module hoặc root module?

Bạn hoàn thành bài khi có thể chuyển một resource từ root module vào child module, giữ nguyên resource ID trong state, đọc plan để xác nhận không có destroy/create ngoài dự kiến và lập kế hoạch áp dụng migration cho mọi workspace/state liên quan.

Trong module Terraform, thay đổi vị trí resource trong HCL là một refactor địa chỉ cần được khai báo rõ với state. Hãy tạo module mới, giữ nguyên cấu hình resource, ánh xạ địa chỉ cũ sang mới bằng `moved` block hoặc `terraform state mv`, rồi xác minh plan và resource ID trước khi apply. Một refactor an toàn giữ nguyên ownership và vòng đời của tài nguyên thật trong suốt quá trình thay đổi cấu trúc.
