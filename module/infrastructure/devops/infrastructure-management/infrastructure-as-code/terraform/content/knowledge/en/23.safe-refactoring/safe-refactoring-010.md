# Duy trì lịch sử di chuyển và hướng dẫn nâng cấp cho người dùng module

Module Terraform thường được nhiều root module sử dụng qua nhiều môi trường và nhiều phiên bản. Khi module đổi tên resource, chuyển resource vào module con, đổi `count` sang `for_each` hoặc thay đổi cấu trúc triển khai, Terraform có thể hiểu địa chỉ mới là một resource khác. Nếu không giữ lịch sử di chuyển, plan có thể đề xuất tạo mới và hủy tài nguyên đang chạy dù mục tiêu chỉ là tái cấu trúc mã nguồn.

Một module được duy trì tốt cần công bố lịch sử thay đổi địa chỉ state, hướng dẫn nâng cấp và yêu cầu tương thích. `moved` block giúp mô tả việc chuyển địa chỉ trong cấu hình để Terraform cập nhật mapping state mà không thay đổi remote object. Release notes và migration guide giúp người dùng hiểu điều kiện nâng cấp, hành động cần thực hiện, kết quả plan mong đợi và cách xử lý nếu gặp lỗi.

Sau bài học này, người học có thể:

- Giải thích vì sao refactor địa chỉ resource có thể làm Terraform đề xuất create/destroy.
- Dùng `moved` block để lưu lịch sử đổi địa chỉ resource và module.
- Chuyển resource từ root module vào child module và từ `count` sang `for_each` có kiểm soát.
- Phân biệt `moved`, `terraform state mv`, `removed` và import.
- Quyết định khi nào cần migration thủ công và khi nào có thể dùng migration khai báo.
- Duy trì lịch sử di chuyển qua nhiều phiên bản module.
- Viết release notes và migration guide có ví dụ, điều kiện tiên quyết, plan mong đợi và phương án phục hồi.
- Kiểm thử nâng cấp trên nhiều consumer, workspace và state trước khi phát hành.

## 1. Vì sao cần giữ lịch sử di chuyển?

Terraform nhận diện resource qua resource address trong state. Address thường bao gồm resource type, tên resource, module path và instance key/index. Ví dụ:

```text
aws_instance.web
aws_instance.worker[0]
aws_instance.worker["api"]
module.network.aws_vpc.main
module.application.aws_instance.web
```

Khi đổi tên resource hoặc di chuyển nó sang module khác, address mới có thể khác address đã được ghi trong state. Nếu Terraform không có chỉ dẫn rằng hai address đại diện cho cùng một đối tượng, plan có thể coi address cũ cần bị xóa và address mới cần được tạo.

Ví dụ ban đầu:

```hcl
resource "aws_security_group" "application" {
  name   = "application"
  vpc_id = var.vpc_id
}
```

Sau refactor, nhóm đổi tên resource:

```hcl
resource "aws_security_group" "app" {
  name   = "application"
  vpc_id = var.vpc_id
}
```

Remote security group vẫn là một đối tượng hiện có, nhưng Terraform thấy địa chỉ cũ `aws_security_group.application` và địa chỉ mới `aws_security_group.app`. Nếu không khai báo migration, Terraform có thể lập kế hoạch tạo resource mới và hủy resource cũ.

Lịch sử di chuyển giải thích mối quan hệ giữa địa chỉ cũ và mới. Nó giúp Terraform cập nhật state mapping, còn người dùng module có thể nâng cấp theo từng phiên bản mà không phải tự đoán cách xử lý state.

## 2. `moved` block là lịch sử di chuyển khai báo

`moved` block được hỗ trợ từ Terraform 1.1. Nó khai báo một resource address hoặc module address cũ được chuyển sang address mới trong cùng state.

Ví dụ đổi tên resource:

```hcl
resource "aws_security_group" "app" {
  name   = "application"
  vpc_id = var.vpc_id
}

moved {
  from = aws_security_group.application
  to   = aws_security_group.app
}
```

Khi Terraform đọc cấu hình mới và state còn chứa address cũ, nó áp dụng chỉ dẫn di chuyển trước khi so sánh trạng thái. Plan sẽ thể hiện resource được chuyển từ address cũ sang address mới. Việc chuyển address không gọi thao tác tạo hoặc xóa remote security group chỉ vì đổi tên trong HCL.

### Điều `moved` block làm và không làm

`moved` block:

- Ghi lại quan hệ giữa địa chỉ state cũ và mới trong cấu hình.
- Giúp Terraform chuyển mapping trong state khi người dùng nâng cấp module.
- Có thể hỗ trợ đổi tên resource, đổi module path và một số thay đổi instance address.
- Cho phép migration được review qua Git và Terraform plan.

`moved` block không:

- Thay đổi thuộc tính hoặc cấu hình của remote resource.
- Chuyển resource giữa hai state backend độc lập.
- Tự động chuyển mọi resource type sang resource type khác trong mọi provider.
- Thay thế việc kiểm tra plan, backup state hoặc xác minh remote ID.
- Giải quyết xung đột khi cùng một remote object bị quản lý bởi nhiều state.

Một số thay đổi resource type chỉ có thể được provider hỗ trợ thông qua cơ chế state move tương ứng. Không giả định đổi `from` và `to` sang hai resource type bất kỳ là đủ; cần kiểm tra khả năng tương thích của provider.

## 3. Đổi tên resource mà không thay đổi hạ tầng

Giả sử module cũ khai báo:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.bucket_name
}
```

Nhóm muốn tên resource thể hiện rõ hơn vai trò:

```hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = var.bucket_name
}

moved {
  from = aws_s3_bucket.logs
  to   = aws_s3_bucket.application_logs
}
```

Người dùng nâng cấp module sẽ thấy Terraform chuyển address `aws_s3_bucket.logs` sang `aws_s3_bucket.application_logs`. Nếu không có thay đổi thuộc tính khác, plan không nên đề xuất tạo hoặc hủy bucket chỉ vì đổi tên.

### Kiểm tra sau khi đổi tên

Trước khi apply:

1. Xác nhận state hiện tại có address cũ.
2. Xác nhận address mới tồn tại trong cấu hình.
3. Xác nhận `from` và `to` đúng resource type, module path và instance.
4. Chạy plan và đọc phần thông báo chuyển địa chỉ.
5. Kiểm tra không có create/destroy ngoài dự kiến.
6. Apply plan đã được review.
7. Kiểm tra `terraform state list` và plan tiếp theo.

Nếu plan cho thấy replacement, cần tìm nguyên nhân thuộc tính khác, provider schema hoặc cấu hình thay đổi cùng lúc. Không kết luận rằng mọi replacement đều do `moved` block.

## 4. Chuyển resource từ root module vào child module

Một refactor phổ biến là chuyển resource từ root module vào module tái sử dụng. Ví dụ trước đây root module tự tạo security group:

```hcl
resource "aws_security_group" "application" {
  name   = "application"
  vpc_id = var.vpc_id
}
```

Sau đó nhóm tạo child module:

```hcl
module "network_security" {
  source = "../../modules/network-security"

  name   = "application"
  vpc_id = var.vpc_id
}
```

Trong child module, resource có address `module.network_security.aws_security_group.this`. Root module khai báo migration:

```hcl
moved {
  from = aws_security_group.application
  to   = module.network_security.aws_security_group.this
}
```

`moved` block được đặt ở root module có thể nhìn thấy address cũ và address đích trong cấu hình sau refactor. Với resource được di chuyển bên trong một module được phát hành, lịch sử di chuyển tương ứng thường được đặt trong chính module đó để consumer nhận được chỉ dẫn khi nâng cấp.

### Giữ giao diện module ổn định

Khi chuyển resource vào child module, output của root module nên tiếp tục giữ cùng tên và ý nghĩa nếu consumer đang sử dụng chúng:

```hcl
output "application_security_group_id" {
  description = "ID security group dành cho application"
  value       = module.network_security.security_group_id
}
```

Nhờ đó, consumer không phải đổi tham chiếu output chỉ vì implementation được chuyển vào module con. Đây là hai loại thay đổi riêng: migration địa chỉ state bên trong producer và thay đổi public interface của module. Cần quản lý cả hai một cách có chủ đích.

## 5. Chuyển từ `count` sang `for_each`

Resource dùng `count` có address theo index số:

```hcl
resource "aws_instance" "worker" {
  count         = 2
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

State có thể chứa:

```text
aws_instance.worker[0]
aws_instance.worker[1]
```

Khi chuyển sang `for_each`, address dùng key có ý nghĩa:

```hcl
resource "aws_instance" "worker" {
  for_each = {
    api    = "subnet-0123456789abcdef0"
    worker = "subnet-0abcdef0123456789"
  }

  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = each.value
}
```

Terraform cần biết instance cũ nào tương ứng với key mới nào. Khai báo từng mapping:

```hcl
moved {
  from = aws_instance.worker[0]
  to   = aws_instance.worker["api"]
}

moved {
  from = aws_instance.worker[1]
  to   = aws_instance.worker["worker"]
}
```

Không ánh xạ dựa trên thứ tự tùy tiện. Trước khi viết migration, đối chiếu từng instance index với remote ID, tên, tag, subnet và vai trò thực tế. Nếu `worker[0]` là API nhưng lại chuyển sang key `worker`, Terraform có thể giữ mapping sai đối tượng dù plan không tạo lại resource.

### Khi danh sách instance thay đổi

Nếu vừa đổi `count` sang `for_each` vừa thêm hoặc bỏ instance, tách hai mục tiêu khi có thể:

1. Chuyển address của các instance hiện có.
2. Xác minh state mapping và plan không có replacement.
3. Sau đó thêm/bỏ instance trong một thay đổi riêng có review.

Tách thay đổi giúp reviewer xác định chính xác tác động của migration và tránh trộn refactor địa chỉ với thay đổi quy mô hạ tầng.

## 6. Đổi tên module call hoặc module path

Module call cũng có address trong state. Ví dụ root module ban đầu gọi:

```hcl
module "network" {
  source = "./modules/network"
}
```

Sau khi đổi tên call thành `vpc`:

```hcl
module "vpc" {
  source = "./modules/network"
}

moved {
  from = module.network
  to   = module.vpc
}
```

Các resource con được quản lý dưới module path cũ sẽ được chuyển theo module address. Điều này giúp Terraform giữ mapping cho toàn bộ module instance khi refactor tên module call.

Nếu module được gọi bằng `for_each` hoặc `count`, address có thêm instance key/index. Hãy xác minh đầy đủ module address và trường hợp cụ thể trước khi migration. Không dùng một chỉ dẫn tổng quát nếu chỉ một instance được chuyển hoặc các instance có ownership khác nhau.

## 7. Duy trì lịch sử di chuyển qua nhiều phiên bản

Một module được nhiều nhóm sử dụng có thể được nâng cấp theo các bước khác nhau. Người dùng production có thể bỏ qua nhiều phiên bản trung gian vì lịch triển khai, cửa sổ thay đổi hoặc chính sách kiểm thử.

Giả sử module có lịch sử:

| Phiên bản | Địa chỉ resource |
| --- | --- |
| `1.0.0` | `aws_security_group.application` |
| `1.5.0` | `aws_security_group.app` |
| `2.0.0` | `module.network_security.aws_security_group.this` |

Nếu module phiên bản `2.0.0` chỉ chứa migration từ `1.5.0` sang `2.0.0`, người dùng nâng cấp trực tiếp từ `1.0.0` có thể không còn chỉ dẫn chuyển từ address cũ nhất. Vì vậy, lịch sử di chuyển cần bao phủ các đường nâng cấp mà module cam kết hỗ trợ.

Ví dụ giữ các bước chuyển tiếp:

```hcl
moved {
  from = aws_security_group.application
  to   = aws_security_group.app
}

moved {
  from = aws_security_group.app
  to   = module.network_security.aws_security_group.this
}
```

Terraform có thể xử lý chuỗi migration để state đi từ address cũ đến address hiện tại. Cần kiểm thử đường nâng cấp từ các phiên bản nguồn được hỗ trợ, không chỉ từ phiên bản ngay trước đó.

### Khi nào nên giữ `moved` block?

Với module dùng chung, giữ các `moved` block lịch sử trong thời gian dài thường giúp người dùng nâng cấp trực tiếp từ bản cũ. Chỉ loại bỏ khi:

- Chính sách hỗ trợ đã công bố rõ phiên bản nguồn tối thiểu.
- Người dùng có đủ thời gian và hướng dẫn thực hiện migration.
- Các đường nâng cấp được hỗ trợ không còn cần mapping cũ.
- Việc bỏ block đã được kiểm thử với consumer đại diện.

Xóa `moved` block quá sớm có thể khiến người dùng bỏ qua một phiên bản trung gian gặp plan create/destroy. Nếu cần loại bỏ, đó phải là một breaking change được công bố và có hướng dẫn migration thủ công cụ thể.

## 8. `moved` block, `terraform state mv`, `removed` và import

Các công cụ này có mục đích khác nhau:

| Cơ chế | Mục đích | Có thay đổi remote object không? | Cách review |
| --- | --- | --- | --- |
| `moved` block | Khai báo chuyển address trong cùng state. | Không, chỉ thay đổi mapping. | Có thể review qua Git và plan. |
| `terraform state mv` | Chuyển address state bằng lệnh CLI. | Không, chỉ thay đổi mapping. | Cần quy trình vận hành, backup và bằng chứng riêng. |
| `removed` block với `destroy = false` | Bỏ resource khỏi state mà không hủy remote object. | Không hủy remote object. | Review qua plan/apply. |
| Import/import block | Gắn remote object hiện có vào address trong state. | Không tạo resource chỉ vì import. | Import block có thể review qua plan; CLI import ghi state trực tiếp. |
| Xóa resource block và apply thông thường | Terraform có thể hủy resource đang được quản lý. | Có thể có, tùy plan và lifecycle. | Review plan trước apply. |

### Dùng `terraform state mv` khi nào?

`terraform state mv` hữu ích khi cần thực hiện migration trực tiếp, ví dụ phiên bản Terraform chưa hỗ trợ `moved` block hoặc một tình huống state đặc biệt không thể biểu diễn trong cấu hình. Lệnh ví dụ:

```bash
terraform state mv \
  'aws_instance.worker[0]' \
  'aws_instance.worker["api"]'
```

Lệnh này thao tác trên state được chọn bởi working directory/backend hiện tại. Trước khi chạy cần xác minh đúng state, backup, lock, source/destination address và không có tiến trình khác đang apply. Sau lệnh, chạy plan để xác nhận HCL và state khớp.

Ưu tiên migration khai báo khi module có nhiều consumer vì `moved` block mang lịch sử trong source code. Lệnh CLI có thể cần được chạy riêng trên từng state và dễ bị bỏ sót ở môi trường khác.

### Dùng `removed` block khi bỏ quản lý nhưng giữ resource

Terraform 1.7 trở lên hỗ trợ `removed` block. Ví dụ bỏ bucket khỏi state mà không yêu cầu Terraform hủy bucket:

```hcl
removed {
  from = aws_s3_bucket.legacy

  lifecycle {
    destroy = false
  }
}
```

Sau khi apply, Terraform ngừng quản lý resource đó trong state; remote bucket vẫn tồn tại. Cần chuyển ownership sang hệ thống hoặc state khác theo kế hoạch. `removed` không phải cách đổi địa chỉ; nếu resource vẫn thuộc module nhưng chỉ đổi address, dùng `moved`.

## 9. Migration giữa hai state là một quy trình riêng

`moved` block chỉ chuyển mapping trong cùng state. Khi tách một resource sang backend hoặc state khác, không thể chỉ thêm `moved` block ở một trong hai root module rồi kỳ vọng Terraform chuyển resource xuyên backend.

Migration giữa state cần:

1. Xác định state nguồn và state đích.
2. Xác nhận remote resource có đúng một owner trong suốt quy trình.
3. Dừng các pipeline có thể thay đổi resource ở cả hai state.
4. Sao lưu hai state và ghi lại lineage/serial hoặc backend version.
5. Chọn phương thức chuyển mapping phù hợp với backend và phiên bản Terraform.
6. Xác minh resource không còn được quản lý đồng thời ở hai state.
7. Chạy plan ở state đích và state nguồn.
8. Chỉ mở lại pipeline khi ownership và mapping đã đúng.

Không dùng `terraform state rm` ở state nguồn rồi import vào state đích theo cách không có khoảng kiểm soát. Nếu thao tác bị ngắt giữa chừng, resource có thể không còn được quản lý hoặc bị quản lý trùng. Cần runbook có thứ tự, backup và người chịu trách nhiệm.

## 10. Thiết kế versioning cho module

Module phát hành qua Registry hoặc Git nên có version rõ ràng. Semantic versioning là một quy ước hữu ích:

- **Patch:** sửa lỗi hoặc thay đổi tương thích mà không đổi public contract.
- **Minor:** thêm chức năng hoặc output/input tùy chọn theo cách tương thích.
- **Major:** thay đổi breaking như xóa/đổi tên input-output, thay đổi kiểu hoặc loại bỏ migration path đã công bố.

Một `moved` block thường giúp người dùng nâng cấp an toàn trong một thay đổi cấu trúc. Tuy nhiên, nếu module bỏ lịch sử migration, thay đổi input bắt buộc hoặc đổi ý nghĩa output, release vẫn có thể là breaking change.

Ví dụ root module ghim version:

```hcl
module "network" {
  source  = "app.terraform.io/company/network/aws"
  version = "~> 2.4"

  vpc_cidr = var.vpc_cidr
}
```

Người dùng nên nâng cấp module theo từng release có kiểm soát, đọc changelog và tạo plan cho từng state. Version constraint không thay thế migration guide hoặc kiểm thử tương thích.

### Provider và Terraform CLI constraints

Module cần công bố phiên bản Terraform tối thiểu nếu sử dụng tính năng như `moved` hoặc `removed` block. Ví dụ:

```hcl
terraform {
  required_version = ">= 1.1.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

Nếu module dùng `removed` block, cần đặt minimum Terraform version phù hợp, chẳng hạn `>= 1.7.0`. Không đặt version thấp hơn tính năng mà cấu hình thực tế yêu cầu. Provider version constraints và `.terraform.lock.hcl` của root module cũng cần được quản lý, review và kiểm thử trong quá trình nâng cấp.

## 11. Viết release notes cho mỗi phiên bản

Release notes giúp người dùng biết điều gì thay đổi và có cần hành động hay không. Một ghi chú tốt không chỉ liệt kê commit; nó giải thích ảnh hưởng đến cấu hình, state và cách nâng cấp.

Các mục nên có:

- Phiên bản và ngày phát hành.
- Tóm tắt thay đổi.
- Tính năng mới và sửa lỗi.
- Thay đổi input/output và provider constraints.
- Thay đổi resource address hoặc state migration.
- Breaking changes và phiên bản nguồn bị ảnh hưởng.
- Hướng dẫn nâng cấp và kết quả plan mong đợi.
- Phiên bản Terraform/provider tối thiểu.
- Hành động thủ công hoặc điều kiện tiên quyết.
- Liên kết tới migration guide và ví dụ.

### Ví dụ release note

```markdown
## 2.0.0 — 2026-11-30

### Changed
- Chuyển security group application vào child module `network_security`.
- Đổi resource address từ `aws_security_group.app` sang
  `module.network_security.aws_security_group.this`.

### Migration
- Thêm `moved` block để hỗ trợ state từ phiên bản 1.x.
- Người dùng cần chạy plan trước apply và xác nhận không có
  create/destroy ngoài dự kiến.

### Requirements
- Terraform >= 1.1.0.
- AWS provider trong dải version được module công bố.

### Compatibility
- Input và output công khai giữ nguyên.
- Nâng cấp trực tiếp từ các phiên bản 1.x được hỗ trợ.
```

Đây là ví dụ minh họa. Chỉ tuyên bố nâng cấp trực tiếp từ mọi phiên bản 1.x nếu module đã kiểm thử đầy đủ các đường migration đó.

## 12. Viết migration guide cho người dùng module

Migration guide nên trả lời bốn câu hỏi: ai bị ảnh hưởng, cần chuẩn bị gì, phải làm những bước nào và kết quả nào chứng minh nâng cấp thành công.

Một cấu trúc đề xuất:

1. Phiên bản nguồn và đích được hỗ trợ.
2. Tóm tắt lý do và tác động của thay đổi.
3. Yêu cầu phiên bản Terraform/provider.
4. Điều kiện tiên quyết về backend, state và backup.
5. Bảng mapping địa chỉ cũ sang mới.
6. Các thay đổi HCL cần thực hiện.
7. Lệnh plan và cách đọc kết quả mong đợi.
8. Cách apply và xác minh state.
9. Phương án xử lý nếu plan khác dự kiến.
10. Cách phục hồi hoặc rollback theo trạng thái thực tế.
11. Các lưu ý cho nhiều workspace/môi trường.
12. Kênh hỗ trợ và thời hạn deprecation nếu có.

### Bảng mapping địa chỉ

| Phiên bản cũ | Phiên bản mới | Lý do | Hành động |
| --- | --- | --- | --- |
| `aws_security_group.app` | `module.network_security.aws_security_group.this` | Chuyển resource vào child module. | Dùng `moved` block. |
| `aws_instance.worker[0]` | `aws_instance.worker["api"]` | Đổi `count` sang `for_each`. | Xác minh instance identity rồi map index sang key. |
| `module.network` | `module.vpc` | Đổi tên module call. | Dùng module-level `moved` block. |

### Ví dụ migration guide

```markdown
# Nâng cấp network module từ 1.x lên 2.0

## Phạm vi
- Nâng cấp từ phiên bản 1.x được hỗ trợ lên 2.0.
- Resource security group được chuyển vào child module.
- Input/output công khai giữ nguyên.

## Điều kiện tiên quyết
- Terraform >= 1.1.0.
- Có quyền đọc/ghi đúng backend state.
- Sao lưu state hoặc xác nhận backend versioning.
- Không có apply khác đang chạy trên cùng state.

## Các bước
1. Cập nhật module version lên 2.0.
2. Chạy terraform init.
3. Chạy terraform plan và kiểm tra phần moved.
4. Xác nhận không có create/destroy ngoài dự kiến.
5. Apply saved plan đã được review.
6. Kiểm tra terraform state list và chạy plan lại.

## Kết quả mong đợi
- Address cũ được chuyển sang module path mới.
- Remote security group giữ nguyên ID.
- Plan tiếp theo không đề xuất thay đổi ngoài dự kiến.
```

Không hướng dẫn người dùng bỏ qua replacement hoặc dùng `-lock=false` để vượt qua plan. Nếu kết quả khác mong đợi, dừng và điều tra trước apply.

## 13. Hướng dẫn nâng cấp cần mô tả plan mong đợi

Plan là bằng chứng quan trọng nhất để người dùng xác nhận migration có đúng hay không. Migration guide nên giải thích cách nhận biết resource được chuyển địa chỉ và các thay đổi nào là ngoài phạm vi.

Khi dùng `moved` block, plan thường hiển thị thông tin tương tự:

```text
# aws_security_group.app has moved to
# module.network_security.aws_security_group.this
```

Thông điệp chính xác phụ thuộc phiên bản Terraform và loại migration. Người dùng cần kiểm tra:

- Source address và destination address có đúng không?
- Remote ID có được giữ nguyên không?
- Có create/destroy hoặc replacement không mong đợi không?
- Có thay đổi thuộc tính nào khác do provider/module upgrade không?
- Có resource nào bị bỏ sót khỏi migration map không?
- Plan có đúng backend, workspace, account và provider identity không?

Nếu migration cùng lúc nâng cấp provider hoặc thay đổi cấu hình resource, tách thành nhiều thay đổi khi có thể. Việc tách giúp xác định diff phát sinh từ address move hay từ thay đổi hành vi provider.

## 14. Kiểm thử lịch sử migration

Module không chỉ cần test cấu hình mới; cần kiểm tra đường nâng cấp từ state cũ. Một test migration tốt có state fixture hoặc môi trường kiểm thử đại diện cho phiên bản nguồn.

### Các trường hợp cần kiểm tra

- Nâng cấp từ phiên bản ngay trước đó.
- Nâng cấp trực tiếp từ phiên bản cũ nhất còn được hỗ trợ.
- Đổi tên resource đơn lẻ.
- Chuyển resource vào/ra child module.
- Đổi tên module call.
- Chuyển `count` sang `for_each` với mapping instance cụ thể.
- Nâng cấp nhiều workspace/state độc lập.
- Consumer đã có state và consumer mới chưa có state.
- Người dùng bỏ qua một hoặc nhiều phiên bản module.
- Phiên bản Terraform tối thiểu được công bố.

### Tiêu chí pass

- Plan nhận diện đúng moved address.
- Remote ID không thay đổi ngoài ý muốn.
- Không có create/destroy/replacement ngoài dự kiến.
- Output/input công khai giữ tương thích theo cam kết.
- State mới có address đúng sau apply.
- Plan tiếp theo ổn định.
- Migration guide khớp với hành vi thực tế.

### Dùng fixture state an toàn

Có thể tạo root module và backend test cô lập để mô phỏng state cũ, sau đó dùng module phiên bản mới để chạy plan. Không dùng production state hoặc credential production cho migration test. Nếu cần fixture state, bảo vệ nó như dữ liệu nhạy cảm và không commit raw state vào repository.

## 15. Nâng cấp qua nhiều môi trường và workspace

Một module có thể được dùng ở dev, staging và production với state độc lập. `moved` block trong module được đọc bởi mỗi root module khi nâng cấp, nhưng từng state vẫn cần chạy plan/apply riêng.

Quy trình promote:

1. Nâng cấp dev lên module version mới.
2. Review plan, xác minh migration và apply.
3. Kiểm thử service và output sau triển khai.
4. Nâng cấp staging với cùng module revision.
5. So sánh plan và xác minh state mapping.
6. Chờ approval production.
7. Tạo plan production riêng, review và apply.
8. Ghi nhận phiên bản đã nâng cấp ở từng môi trường.

Không dùng saved plan của dev để apply staging hoặc production. Mỗi state có lineage, dữ liệu và provider context riêng. Plan phải được tạo riêng trong đúng root module, backend và workspace.

### Nhiều workspace trong cùng root module

Nếu một root module dùng CLI workspaces, mỗi workspace có state riêng. Cần xác minh tất cả workspace nằm trong phạm vi hỗ trợ đã được kiểm thử migration. Một lần apply ở workspace `default` không chứng minh workspace khác đã được chuyển.

Pipeline có thể liệt kê các workspace theo quy trình được kiểm soát, nhưng cần tránh thao tác nhầm workspace và lưu kết quả migration riêng cho từng state.

## 16. Rollback và phục hồi khi migration không đạt

Rollback trong Terraform không đơn giản là checkout commit cũ rồi apply. Sau khi migration đã cập nhật state, cấu hình cũ có thể không còn khớp address hiện tại. Nếu remote resource đã bị thay đổi, rollback code không tự khôi phục remote attributes.

### Trước khi apply

Nếu plan có create/destroy ngoài dự kiến:

- Không apply.
- Kiểm tra `from`/`to`, module path và instance keys.
- Xác minh state và provider identity.
- Sửa migration hoặc HCL, tạo plan mới.

### Sau khi apply migration

Nếu state đã được chuyển nhưng phát hiện vấn đề:

- Giữ nguyên log, plan artifact và state version.
- Xác định remote object có bị thay đổi hay chỉ address thay đổi.
- Không tự động khôi phục backup cũ nếu state đã có các thay đổi hợp lệ khác.
- Lập kế hoạch chuyển address ngược hoặc sửa cấu hình theo trạng thái hiện tại.
- Tạo plan mới, review và ghi nhận recovery.

### Nếu cần khôi phục state backup

Khôi phục backup chỉ thực hiện theo quy trình backend và sau khi đánh giá các thay đổi đã xảy ra kể từ backup. State cũ có thể không phản ánh remote infrastructure hiện tại. Không dùng `terraform state push -force` hoặc chỉnh JSON state thủ công như giải pháp mặc định.

### Rollback guide nên có gì?

- Điều kiện kích hoạt rollback.
- Phiên bản cấu hình và state version liên quan.
- Các thao tác đã thực hiện và remote resource có bị thay đổi không.
- Hướng chuyển mapping trở lại nếu phù hợp.
- Điều kiện không được rollback tự động.
- Người phê duyệt và người thực hiện.
- Cách xác minh plan/state sau phục hồi.

## 17. Deprecation và thay đổi breaking

Khi module muốn đổi input/output hoặc bỏ một resource, nên có giai đoạn deprecation nếu có thể. Người dùng cần thời gian chuyển sang contract mới trước khi module xóa phần cũ.

Ví dụ thêm output mới và giữ output cũ:

```hcl
output "private_subnet_ids" {
  description = "Subnet IDs theo khóa logic"
  value       = module.network.private_subnet_ids
}

output "subnet_ids" {
  description = "Deprecated: use private_subnet_ids"
  value       = module.network.private_subnet_ids
}
```

Output cũ có thể được giữ trong một hoặc nhiều release theo chính sách hỗ trợ. Release notes cần chỉ rõ phiên bản dự kiến loại bỏ và cách chuyển consumer.

Đối với input, có thể thêm biến mới với default tương thích, đọc biến cũ trong giai đoạn chuyển tiếp hoặc phát hành major version nếu không thể duy trì tương thích. Không âm thầm đổi ý nghĩa một biến đang được nhiều consumer sử dụng.

## 18. Tổ chức lịch sử migration trong repository

Mỗi release module nên có thông tin đủ để tái dựng quá trình nâng cấp. Có thể tổ chức tài liệu theo cách sau:

```text
modules/network/
├── main.tf
├── variables.tf
├── outputs.tf
├── moved.tf
├── README.md
└── CHANGELOG.md

docs/
└── migrations/
    ├── 1.x-to-2.0.md
    ├── 2.0-to-2.1.md
    └── upgrade-matrix.md
```

Đây là ví dụ cấu trúc tài liệu. Tên file không quan trọng bằng việc lịch sử migration được version hóa, có người chịu trách nhiệm và được kiểm thử cùng module.

### Upgrade matrix

| Phiên bản nguồn | Phiên bản đích | Terraform tối thiểu | Có moved path | Hướng dẫn |
| --- | --- | --- | --- | --- |
| `1.0.x` | `2.0.x` | `1.1.0` | Có | `1.x-to-2.0.md` |
| `2.0.x` | `2.1.x` | `1.1.0` | Có/không tùy release | `2.0-to-2.1.md` |
| `2.1.x` | `3.0.x` | Theo release | Có thể có breaking changes | `2.x-to-3.0.md` |

Chỉ ghi `Có` nếu đường nâng cấp đã được kiểm thử. Nếu người dùng cần nâng cấp qua một phiên bản trung gian, phải nói rõ trong matrix và release notes.

## 19. Quy trình phát hành module có migration

1. **Xác định thay đổi:** liệt kê resource address cũ, address mới và consumer bị ảnh hưởng.
2. **Phân loại tương thích:** xác định thay đổi patch, minor hay major.
3. **Viết migration:** thêm `moved` block hoặc runbook state migration phù hợp.
4. **Giữ contract:** kiểm tra input/output có thay đổi ngoài ý muốn không.
5. **Viết tài liệu:** cập nhật changelog, release notes, migration guide và upgrade matrix.
6. **Tạo fixture:** mô phỏng state từ các phiên bản nguồn được hỗ trợ.
7. **Kiểm tra plan:** xác nhận moved mapping và không có create/destroy ngoài dự kiến.
8. **Kiểm thử consumer:** chạy trên root module đại diện và workspace/state độc lập.
9. **Review:** yêu cầu người duyệt kiểm tra migration path và tài liệu.
10. **Phát hành:** gắn version/tag bất biến và công bố yêu cầu Terraform/provider.
11. **Theo dõi adoption:** ghi nhận consumer đã nâng cấp và phiên bản cũ còn được hỗ trợ.
12. **Dọn lịch sử có kiểm soát:** chỉ loại migration cũ khi chính sách hỗ trợ cho phép và có hướng dẫn thay thế.

## 20. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Plan tạo mới và hủy resource sau khi đổi tên | Thiếu `moved` block hoặc mapping sai. | Khai báo đúng address cũ/mới và plan lại. |
| Resource chuyển sang key `for_each` sai | Ánh xạ index dựa trên thứ tự thay vì remote identity. | Đối chiếu từng instance với ID/tag/role trước khi map. |
| Người dùng nâng cấp qua nhiều phiên bản bị mất migration | Release mới chỉ giữ bước move gần nhất. | Giữ chuỗi `moved` blocks cho các đường nâng cấp được hỗ trợ. |
| Module call đổi tên làm toàn bộ resource bị tạo lại | Không có module-level move. | Thêm `moved` block từ module address cũ sang mới. |
| `moved` block không xử lý được chuyển state | Đang chuyển giữa hai backend/state độc lập. | Thực hiện migration state riêng có backup và ownership control. |
| `terraform state mv` chạy nhầm môi trường | Sai working directory, backend hoặc workspace. | Dừng, xác minh state identity và phục hồi theo runbook nếu cần. |
| Bỏ resource block làm Terraform destroy resource | Không dùng `removed` block với `destroy = false` khi mục tiêu là ngừng quản lý. | Chọn cơ chế removed phù hợp và review plan. |
| Migration guide không khớp plan thực tế | Chỉ thử trên state mới hoặc phiên bản liền trước. | Test từ các state fixture và version nguồn được hỗ trợ. |
| Người dùng dùng plan cũ sau khi state đổi | Saved plan không còn phù hợp. | Tạo plan mới, review và approve lại. |
| Rollback code nhưng state đã chuyển | Nhầm lẫn code rollback với state rollback. | Đánh giá address/state hiện tại và lập migration ngược có kiểm soát. |

## 21. Checklist review lịch sử di chuyển và tài liệu nâng cấp

**Migration**

- Address cũ và mới đã được ghi chính xác chưa?
- `moved` block có nằm trong module/root module phù hợp không?
- Có hỗ trợ đường nâng cấp từ phiên bản nguồn đã cam kết không?
- Chuyển `count` sang `for_each` có mapping theo remote identity không?
- Có đang vô tình chuyển resource giữa hai state độc lập không?
- State backup, lock và ownership đã được xác minh chưa?

**Plan và kiểm thử**

- Plan có thể hiện moved address đúng không?
- Remote ID có được giữ nguyên không?
- Có create/destroy/replacement ngoài dự kiến không?
- Đã test từ phiên bản cũ nhất còn hỗ trợ chưa?
- Đã test nhiều workspace và môi trường chưa?
- Plan tiếp theo có ổn định sau migration không?

**Release notes và migration guide**

- Phiên bản nguồn/đích và yêu cầu Terraform/provider có rõ không?
- Breaking changes và deprecation có được nêu rõ không?
- Bảng mapping cũ/mới có đầy đủ không?
- Điều kiện tiên quyết, backup và quyền backend có được mô tả không?
- Lệnh plan/apply và kết quả mong đợi có chính xác không?
- Có hướng dẫn xử lý khi plan khác dự kiến không?
- Rollback/recovery có phân biệt code và state không?
- Upgrade matrix có phản ánh đường nâng cấp đã test không?

## Kết luận

Lịch sử di chuyển và hướng dẫn nâng cấp là một phần của hợp đồng vận hành của module Terraform. `moved` block giúp Terraform hiểu resource address cũ và mới đại diện cho cùng một đối tượng trong cùng state; `terraform state mv` dành cho migration trực tiếp có kiểm soát, còn `removed` dùng khi ngừng quản lý mà vẫn giữ remote object. Để người dùng nâng cấp an toàn, module cần giữ các đường migration được hỗ trợ, công bố version và breaking changes, mô tả plan mong đợi, cung cấp runbook backup/rollback và kiểm thử từ state của nhiều phiên bản. Tài liệu tốt giúp refactor nội bộ diễn ra mà không biến một thay đổi tên hoặc cấu trúc thành sự cố hạ tầng.
