# Nhận diện khác biệt giữa đổi tên cấu hình và thay thế tài nguyên thật

Khi tái cấu trúc Terraform, đổi tên resource block, module hoặc key của `for_each` có thể làm thay đổi địa chỉ mà Terraform dùng để theo dõi đối tượng. Thay đổi địa chỉ này không nhất thiết có nghĩa phải tạo lại tài nguyên trên cloud. Ngược lại, sửa một thuộc tính của resource có thể làm thay đổi chính đối tượng thật và buộc provider thay thế nó.

Điểm cần phân biệt là **resource address** trong cấu hình/state và **remote object identity** do provider/nền tảng quản lý. Nếu chỉ đổi địa chỉ mà đối tượng vẫn là cùng một đối tượng, cần di chuyển binding bằng `moved` block hoặc `terraform state mv`. Nếu thay đổi thuộc tính khiến provider yêu cầu tạo lại, plan sẽ thể hiện replacement và cần được đánh giá như một thay đổi hạ tầng.

Bài học này hướng dẫn nhận diện hai loại thay đổi, đọc plan, chọn công cụ migration phù hợp và review an toàn trước khi apply.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt resource address với ID hoặc định danh của đối tượng thật trên nền tảng.
- Nhận diện thay đổi chỉ ảnh hưởng đến tên resource, module path hoặc instance key.
- Dùng `moved` block để mô tả việc đổi địa chỉ mà giữ nguyên đối tượng.
- Dùng `terraform state mv` khi cần di chuyển binding trực tiếp trong cùng state.
- Nhận diện thay đổi thuộc tính remote có thể cập nhật tại chỗ hoặc buộc replacement.
- Đọc các dấu hiệu `has moved to`, `forces replacement`, `-/+` và `+/-` trong plan.
- Phân biệt refactor địa chỉ với import một đối tượng khác.
- Đánh giá tác động của `count`, `for_each`, `create_before_destroy` và `prevent_destroy`.
- Lập quy trình refactor có backup, plan review và xác minh remote identity.

## 2. Hai khái niệm không nên nhầm lẫn

### 2.1. Resource address là địa chỉ trong Terraform

Resource address cho biết vị trí của một resource instance trong cấu hình Terraform. Địa chỉ có thể bao gồm module path, resource type, resource label và khóa instance.

| Cấu trúc | Ví dụ resource address |
|---|---|
| Resource tại root module | `aws_instance.app` |
| Resource có `count` | `aws_instance.worker[0]` |
| Resource có `for_each` | `aws_instance.worker["api"]` |
| Resource trong child module | `module.network.aws_subnet.private` |
| Resource trong module có `for_each` | `module.application["prod"].aws_instance.app` |

Địa chỉ này được dùng để tham chiếu resource trong HCL và tìm binding tương ứng trong state. Đổi label `app` thành `application` làm thay đổi địa chỉ Terraform dù máy ảo có thể vẫn là cùng một máy.

### 2.2. Remote object identity là định danh của tài nguyên thật

Provider liên kết resource trong state với đối tượng trên nền tảng bằng ID hoặc định danh riêng của dịch vụ. Ví dụ:

```text
Terraform address: aws_instance.app
Remote object ID:  i-0123456789abcdef0
Cloud Name tag:    orders-api
```

Ba giá trị trên có ý nghĩa khác nhau:

- `aws_instance.app` là địa chỉ nội bộ của Terraform.
- `i-0123456789abcdef0` là ID của EC2 instance trên AWS.
- `orders-api` là giá trị tag `Name`, có thể đổi mà không nhất thiết tạo instance mới.

Không suy luận rằng đổi tên trong HCL đồng nghĩa đổi tên trên cloud, hoặc đổi tag `Name` đồng nghĩa đổi resource address.

### 2.3. State binding nối hai phía

State lưu binding giữa resource address và đối tượng thật. Khi Terraform đọc cấu hình, state và dữ liệu provider, nó quyết định cần giữ nguyên, cập nhật, tạo mới, thay thế hay hủy resource.

Ví dụ binding:

```text
aws_instance.app -> i-0123456789abcdef0
```

Nếu đổi địa chỉ thành `aws_instance.application` nhưng không hướng dẫn Terraform di chuyển binding, Terraform có thể xem địa chỉ cũ không còn được cấu hình yêu cầu và địa chỉ mới chưa có đối tượng. Kết quả có thể là destroy/create dù mục tiêu ban đầu chỉ là đổi tên block.

## 3. Phân loại thay đổi trước khi sửa

| Thay đổi | Điều thay đổi | Hành động thường cần xem xét |
|---|---|---|
| Đổi resource label | Resource address | `moved` block hoặc `state mv` |
| Chuyển resource vào module | Module path/address | `moved` block hoặc `state mv` |
| Đổi key `for_each` | Instance address | `moved` block nếu vẫn là cùng đối tượng |
| Đổi chỉ số `count` | Instance address | Migration binding hoặc đánh giá create/destroy |
| Đổi tag hoặc thuộc tính hỗ trợ update | Thuộc tính remote | Update in-place theo provider |
| Đổi thuộc tính bất biến | Remote object cần thay mới | Replacement theo provider |
| Chuyển sang quản lý một đối tượng khác | Remote identity | Import đối tượng mới và xử lý binding cũ |

Đây là phân loại ban đầu. Hành động cuối cùng phụ thuộc schema và hành vi của provider, trạng thái thực tế, cũng như cấu hình hiện tại. Luôn dùng plan để xác nhận.

## 4. Đổi tên resource block nhưng giữ nguyên tài nguyên

### 4.1. Trước khi đổi tên

Giả sử root module đang quản lý một EC2 instance:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Name = "orders-api"
  }
}
```

Địa chỉ trong state là `aws_instance.app`. Remote ID của instance có thể là `i-0123456789abcdef0`.

### 4.2. Đổi label trong cấu hình

Nhóm muốn tên resource rõ nghĩa hơn và đổi block thành:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Name = "orders-api"
  }
}
```

Địa chỉ mới là `aws_instance.application`. Nếu chỉ sửa block mà không di chuyển binding, Terraform không tự biết hai địa chỉ đại diện cho cùng một instance.

### 4.3. Dùng `moved` block

Khai báo địa chỉ cũ và mới trong cùng cấu hình:

```hcl
moved {
  from = aws_instance.app
  to   = aws_instance.application
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Name = "orders-api"
  }
}
```

`moved` block cho Terraform biết binding cũ cần được chuyển sang địa chỉ mới. Từ Terraform 1.1, đây là cách khai báo migration địa chỉ trong cấu hình để có thể review cùng pull request và áp dụng cho những state còn dùng địa chỉ cũ.

Khi plan, Terraform thường hiển thị thông tin tương tự:

```text
# aws_instance.app has moved to aws_instance.application
```

Nếu các thuộc tính remote không thay đổi và provider không yêu cầu hành động khác, plan có thể không cần tạo, cập nhật hoặc hủy instance. Sau khi migration được xử lý, state binding nằm ở địa chỉ mới nhưng remote ID vẫn là instance cũ.

### 4.4. Vì sao nên giữ `moved` block trong module dùng chung?

Với module được nhiều root module tiêu thụ, người dùng có thể nâng cấp từ các phiên bản khác nhau. Giữ `moved` block trong một giai đoạn tương thích giúp state cũ vẫn có đường di chuyển đến địa chỉ mới.

Chỉ loại bỏ migration block khi nhóm đã xác định không còn consumer cần nâng cấp từ địa chỉ cũ hoặc có kế hoạch migration khác được tài liệu hóa. Xóa block quá sớm có thể khiến người dùng nâng cấp trực tiếp từ phiên bản cũ gặp destroy/create ngoài dự kiến.

## 5. Chuyển resource vào hoặc ra child module

### 5.1. Địa chỉ thay đổi theo module path

Trước khi refactor, resource có thể nằm ở root module:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "platform-build-artifacts"
}
```

Sau khi chuyển vào child module:

```hcl
module "artifact_storage" {
  source = "./modules/artifact-storage"
}
```

Bên trong module `artifact-storage`, resource có thể vẫn dùng label `aws_s3_bucket.artifacts`. Tuy nhiên, địa chỉ đầy đủ trong root module trở thành `module.artifact_storage.aws_s3_bucket.artifacts`.

### 5.2. Mô tả việc di chuyển module path

Có thể dùng `moved` block tại root module:

```hcl
moved {
  from = aws_s3_bucket.artifacts
  to   = module.artifact_storage.aws_s3_bucket.artifacts
}

module "artifact_storage" {
  source = "./modules/artifact-storage"
}
```

Đảm bảo module đích khai báo resource tương ứng và các input tạo ra cấu hình tương đương. Sau đó chạy plan để xác nhận Terraform nhận migration địa chỉ, không đề xuất thay thế bucket ngoài ý muốn.

### 5.3. Refactor module path không có nghĩa thay tài nguyên

Chuyển resource vào module là thay đổi tổ chức cấu hình. Nếu mục tiêu chỉ là làm code dễ tái sử dụng, remote object thường cần được giữ nguyên. `moved` block bảo toàn binding để Terraform không hiểu nhầm đây là resource mới.

Nếu đồng thời thay đổi bucket name, encryption, policy hoặc thuộc tính khác, plan có thể chứa update/replacement bên cạnh migration địa chỉ. Review riêng từng diff để biết phần nào đến từ refactor và phần nào làm thay đổi tài nguyên thật.

## 6. Đổi key `for_each` hoặc chỉ số `count`

### 6.1. Đổi key `for_each` làm đổi địa chỉ instance

Ví dụ resource đang dùng key `"api"`:

```hcl
resource "aws_instance" "service" {
  for_each = {
    api = {
      ami = var.api_ami_id
    }
  }

  ami           = each.value.ami
  instance_type = "t3.small"
}
```

Địa chỉ instance là `aws_instance.service["api"]`. Nếu nhóm đổi key thành `"backend"`, địa chỉ thay đổi dù giá trị AMI và instance type có thể giữ nguyên.

### 6.2. Di chuyển key khi vẫn là cùng instance

```hcl
moved {
  from = aws_instance.service["api"]
  to   = aws_instance.service["backend"]
}

resource "aws_instance" "service" {
  for_each = {
    backend = {
      ami = var.api_ami_id
    }
  }

  ami           = each.value.ami
  instance_type = "t3.small"
}
```

Chỉ khai báo mapping này nếu `"backend"` là tên mới của cùng một instance trước đây được gọi là `"api"`. Nếu key mới đại diện cho một service khác, không di chuyển binding; hãy để Terraform tạo instance mới theo mục tiêu.

### 6.3. Đổi `count` sang `for_each`

Resource dùng `count` có địa chỉ theo số thứ tự như `aws_instance.worker[0]`. Khi chuyển sang `for_each`, địa chỉ có thể trở thành `aws_instance.worker["worker-a"]`.

Có thể mô tả mapping nếu instance ở chỉ số cũ và key mới thực sự là cùng đối tượng:

```hcl
moved {
  from = aws_instance.worker[0]
  to   = aws_instance.worker["worker-a"]
}
```

Với nhiều instance, cần khai báo mapping cho từng instance cần giữ lại và kiểm tra những instance bị thêm hoặc loại bỏ. Không dựa vào vị trí trong list để đoán remote identity; đối chiếu state và ID trước khi migration.

### 6.4. Chọn key ổn định ngay từ đầu

Khi resource có định danh tự nhiên, map với `for_each` thường giúp địa chỉ rõ nghĩa hơn list dùng `count`:

```hcl
variable "workers" {
  type = map(object({
    ami           = string
    instance_type = string
  }))
}

resource "aws_instance" "worker" {
  for_each = var.workers

  ami           = each.value.ami
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
```

Key `"api"` hoặc `"worker-a"` là một phần resource address. Chọn key ổn định, có ý nghĩa và không phụ thuộc thứ tự tạm thời.

## 7. Dùng `terraform state mv` khi cần đổi binding trực tiếp

### 7.1. Lệnh state mv làm gì?

`terraform state mv` chuyển binding từ địa chỉ cũ sang địa chỉ mới trong state đang được chọn. Nó không gọi provider để đổi tên, tạo lại hoặc sửa đối tượng trên nền tảng.

```bash
terraform state mv aws_instance.app aws_instance.application
```

Sau lệnh, state theo dõi cùng remote object ID dưới địa chỉ mới. Cấu hình cũng phải được cập nhật để khớp địa chỉ đích; nếu không, plan có thể đề xuất thay đổi tiếp theo.

### 7.2. Khi nào dùng state mv?

Phù hợp khi cần thực hiện một lần migration state trực tiếp, ví dụ:

- Refactor resource label trong cùng root module.
- Chuyển resource từ root module vào module address trong cùng state.
- Di chuyển một instance sang key `for_each` mới.
- Sửa binding address sau khi đã xác minh mapping cũ/mới.

Với module phát hành cho nhiều consumer, `moved` block thường thuận tiện hơn vì migration được lưu cùng code và có thể được áp dụng khi từng consumer nâng cấp.

### 7.3. Kiểm soát trước khi chạy

`state mv` là thao tác ghi state. Trước khi chạy:

1. Xác nhận đúng root module, backend và workspace.
2. Chạy `terraform state list` để xác nhận địa chỉ nguồn.
3. Dùng `terraform state show` để xác minh remote ID.
4. Backup state theo quy trình backend.
5. Tạm dừng các apply khác trên cùng state.
6. Kiểm tra địa chỉ đích chưa có binding xung đột.
7. Chạy state mv và kiểm tra lại `state list`/`state show`.
8. Chạy plan để xác nhận không có create/destroy ngoài dự kiến.

Không chỉnh sửa JSON state bằng tay để thay địa chỉ. Dùng migration mechanism mà Terraform cung cấp.

### 7.4. Không dùng state mv như chuyển state giữa hai backend

`terraform state mv` không phải transaction tự động giữa hai state độc lập. Nếu cần chuyển ownership sang backend/root module khác, cần quy trình source/target có backup, đóng băng apply, bỏ binding nguồn và import vào state đích.

## 8. Thay đổi thuộc tính của tài nguyên thật

### 8.1. Update in-place

Một số thuộc tính có thể cập nhật qua API mà không thay đối tượng. Ví dụ đổi tag `Name` của EC2 instance:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Name        = "orders-api-v2"
    Environment = "staging"
  }
}
```

Nếu provider hỗ trợ cập nhật tags tại chỗ, plan thường hiển thị `~` và remote instance ID vẫn giữ nguyên. Tag `Name` thay đổi giá trị nhưng không đồng nghĩa EC2 instance bị thay thế.

Update in-place vẫn có thể gây tác động vận hành như restart, gián đoạn kết nối hoặc thay đổi policy. Kiểm tra hành vi API và tài liệu provider cho thuộc tính cụ thể.

### 8.2. Thuộc tính bất biến có thể buộc replacement

Một số thuộc tính không thể thay đổi sau khi đối tượng được tạo. Provider có thể đánh dấu chúng là yêu cầu replacement. Ví dụ tên bucket S3 là định danh duy nhất và không thể đổi trực tiếp trên bucket hiện có:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "platform-build-artifacts-v2"
}
```

Nếu state đang quản lý bucket `platform-build-artifacts`, thay `bucket` thành `platform-build-artifacts-v2` có thể khiến provider đề xuất destroy bucket cũ và tạo bucket mới. Đây là thay đổi remote identity, không phải đổi label Terraform.

Với bucket chứa dữ liệu, cần thiết kế migration dữ liệu, policy, replication, consumer cutover và retention trước khi apply. Không giả định Terraform tự sao chép dữ liệu từ bucket cũ sang bucket mới.

### 8.3. Provider quyết định hành vi thuộc tính

Không có quy tắc chung rằng mọi trường tên đều buộc replacement hoặc mọi trường cấu hình đều update in-place. Hành vi phụ thuộc:

- Schema và implementation của provider version đang được khóa.
- API và giới hạn của dịch vụ đích.
- Giá trị cũ, giá trị mới và trạng thái thực tế.
- Các thuộc tính khác có quan hệ với trường đang thay đổi.

Khi plan ghi `forces replacement`, xem đó là dấu hiệu cần điều tra. Đọc tài liệu resource, changelog provider và plan cụ thể trước khi quyết định.

## 9. Đọc plan để phân biệt refactor và replacement

### 9.1. Dấu hiệu migration địa chỉ

Plan có thể hiển thị:

```text
# aws_instance.app has moved to aws_instance.application
```

Điều này cho biết Terraform nhận ra địa chỉ cũ được chuyển sang địa chỉ mới. Nếu không có thay đổi thuộc tính remote, plan có thể báo không cần thay đổi hạ tầng.

### 9.2. Dấu hiệu update tại chỗ

```text
# aws_instance.application will be updated in-place
~ resource "aws_instance" "application" {
      id = "i-0123456789abcdef0"
    ~ tags = {
        "Name" = "orders-api" -> "orders-api-v2"
      }
  }
```

Ký hiệu `~` thường biểu thị cập nhật tại chỗ. Kiểm tra ID cũ/mới và thuộc tính thay đổi để xác nhận đối tượng vẫn là cùng instance.

### 9.3. Dấu hiệu replacement

```text
# aws_s3_bucket.artifacts must be replaced
-/+ resource "aws_s3_bucket" "artifacts" {
      ~ bucket = "platform-build-artifacts" -> "platform-build-artifacts-v2" # forces replacement
  }
```

`-/+` biểu thị hủy đối tượng cũ rồi tạo đối tượng mới. Plan có thể dùng `+/-` nếu cấu hình lifecycle yêu cầu tạo trước rồi mới hủy.

Replacement có thể đổi ID, ARN, endpoint, IP hoặc các thuộc tính được consumer tham chiếu. Đánh giá dependency và cutover trước khi apply.

### 9.4. Dấu hiệu destroy/create do thiếu migration

Khi đổi resource label mà không có moved mapping, plan có thể hiển thị một địa chỉ cũ bị destroy và địa chỉ mới được create:

```text
# aws_instance.app will be destroyed
- resource "aws_instance" "app" {
    id = "i-0123456789abcdef0"
  }

# aws_instance.application will be created
+ resource "aws_instance" "application" {
    id = (known after apply)
  }
```

Đây có thể là dấu hiệu quên `moved` block hoặc state migration. Nếu mục tiêu chỉ là đổi label, dừng lại và sửa mapping trước khi apply.

### 9.5. Tổng số add/change/destroy không đủ để kết luận

Plan summary có thể đếm replacement vào cả số resource thêm và hủy. Luôn đọc từng resource, địa chỉ, ID, thuộc tính `forces replacement` và dependency.

## 10. Phân biệt rename, replacement và import

### 10.1. Rename địa chỉ

Đối tượng thật không đổi; chỉ địa chỉ Terraform đổi. Dùng `moved` block hoặc `state mv` để chuyển binding.

### 10.2. Replacement

Đối tượng hiện tại bị thay bằng một đối tượng mới. Terraform tạo remote object mới và hủy object cũ theo thứ tự trong plan. Cần đánh giá dữ liệu, downtime và consumer.

### 10.3. Import

Import gắn một đối tượng đã tồn tại nhưng chưa được state hiện tại quản lý vào resource address. Nó không phải rename binding cũ và cũng không tạo đối tượng mới.

Ví dụ import một bucket hiện có:

```hcl
resource "aws_s3_bucket" "archive" {
  bucket = "company-existing-archive"
}

import {
  to = aws_s3_bucket.archive
  id = "company-existing-archive"
}
```

Import block từ Terraform 1.5 cho phép mô tả việc import trong cấu hình và xem kết quả qua plan. Định dạng ID phụ thuộc resource/provider. Sau import, review các khác biệt giữa HCL và trạng thái thực tế.

### 10.4. Bảng quyết định

| Câu hỏi | Hướng xử lý |
|---|---|
| Cùng remote object, chỉ đổi resource label? | `moved` block hoặc `state mv` |
| Cùng remote object, chuyển vào module hoặc đổi key? | Moved mapping đúng địa chỉ cũ/mới |
| Thuộc tính remote thay đổi nhưng provider hỗ trợ update? | Review update in-place |
| Thuộc tính remote buộc tạo lại? | Review replacement và migration vận hành |
| Đối tượng khác đã tồn tại nhưng chưa có binding? | Import vào đúng địa chỉ |
| Chuyển object sang state/backend khác? | Quy trình bàn giao source/target có backup và freeze |

## 11. Lifecycle meta-arguments không thay thế việc hiểu plan

### 11.1. `create_before_destroy`

`create_before_destroy = true` yêu cầu Terraform cố gắng tạo bản thay thế trước khi hủy bản cũ khi điều kiện cho phép:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    create_before_destroy = true
  }
}
```

Tùy chọn này thay đổi thứ tự replacement, không biến replacement thành rename và không giữ nguyên remote identity cũ. Hai instance phải có thể cùng tồn tại; cần xem quota, tên duy nhất, IP, volume, dữ liệu và khả năng chuyển traffic.

### 11.2. `prevent_destroy`

`prevent_destroy = true` giúp Terraform báo lỗi khi plan cần destroy resource trong khi block còn tồn tại:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = var.bucket_name

  lifecycle {
    prevent_destroy = true
  }
}
```

Đây là guardrail, không phải backup hoặc cơ chế migration. Nó không ngăn người có quyền xóa trực tiếp trên nền tảng và không còn hiệu lực nếu resource block bị loại khỏi cấu hình.

### 11.3. Không dùng `ignore_changes` để che replacement

`ignore_changes` chỉ định các thuộc tính Terraform bỏ qua khi lập kế hoạch cập nhật. Nó không phải cách sửa resource address sai, không di chuyển binding và không bảo đảm provider không cần replacement do thuộc tính khác.

Chỉ ignore thuộc tính có chủ sở hữu ngoài được xác định rõ. Không dùng nó để làm sạch plan mà chưa hiểu nguyên nhân diff.

## 12. Quy trình refactor an toàn

### Bước 1: Xác định mục tiêu thay đổi

Viết rõ thay đổi chỉ là đổi địa chỉ cấu hình hay có thay đổi thuộc tính remote. Nếu có cả hai, tách chúng thành các phần review riêng khi có thể.

### Bước 2: Xác nhận đúng state và resource

```bash
terraform workspace show
terraform state list
terraform state show aws_instance.app
```

Xác nhận backend, workspace, account/region, resource address và remote ID. Không dựa vào tên resource block để suy đoán đối tượng thật.

### Bước 3: Chọn migration mechanism

- Đổi địa chỉ trong cùng state: ưu tiên `moved` block cho thay đổi được quản lý qua Git/module; dùng `state mv` cho thao tác trực tiếp có kiểm soát.
- Thay đổi thuộc tính remote: để provider lập kế hoạch update hoặc replacement và review nguyên nhân.
- Nhận quản lý một object khác: dùng import theo đúng resource ID.
- Chuyển state: lập quy trình source/target riêng, không coi moved block là cross-backend transaction.

### Bước 4: Backup và điều phối

Backup state theo hướng dẫn backend, bảo vệ file backup và tạm dừng các apply khác trên state trong lúc thao tác state trực tiếp. Backend locking giúp ngăn ghi đồng thời trên một state nếu được hỗ trợ, nhưng không thay thế phối hợp khi có nhiều state.

### Bước 5: Tạo plan và đọc từng địa chỉ

```bash
terraform plan -out=refactor.tfplan
terraform show refactor.tfplan
```

Kiểm tra migration address, remote ID, các thuộc tính thay đổi, `forces replacement`, resource phụ thuộc và tổng số create/update/destroy. Nếu plan có destroy/create ngoài mục tiêu, không apply.

### Bước 6: Xác minh sau migration

```bash
terraform state list
terraform state show aws_instance.application
terraform plan
```

Xác nhận địa chỉ mới trỏ đến cùng remote ID như trước khi refactor. Plan tiếp theo nên ổn định và không tiếp tục đề xuất migration hoặc replacement ngoài dự kiến.

## 13. Ví dụ tổng hợp: đổi label và đổi tên thật

Giả sử state đang quản lý bucket:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "platform-build-artifacts"

  tags = {
    Environment = "prod"
  }
}
```

Nhóm muốn đổi label `artifacts` thành `build_storage` nhưng giữ nguyên bucket. Thêm moved block:

```hcl
moved {
  from = aws_s3_bucket.artifacts
  to   = aws_s3_bucket.build_storage
}

resource "aws_s3_bucket" "build_storage" {
  bucket = "platform-build-artifacts"

  tags = {
    Environment = "prod"
  }
}
```

Plan cần thể hiện địa chỉ được di chuyển và không đề xuất destroy/create bucket. Remote bucket name và ID vẫn giữ nguyên.

Sau đó, nếu nhóm đổi `bucket` thành `platform-build-artifacts-v2`, đó là thay đổi tên bucket thật. AWS S3 không hỗ trợ đổi tên bucket hiện có; provider có thể đề xuất replacement. Nhóm cần tạo bucket đích, sao chép dữ liệu, đồng bộ policy/lifecycle/encryption, chuyển consumer và chỉ xóa bucket cũ sau khi xác minh.

Hai thay đổi có thể cùng xuất hiện trong một pull request, nhưng chúng có bản chất khác nhau. Tách thành hai bước giúp reviewer xác nhận refactor address độc lập trước khi chấp thuận migration dữ liệu.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Nghĩ đổi resource label là đổi tên cloud resource | Không nhận ra state address đã thay đổi | Phân biệt label, remote ID và thuộc tính dịch vụ |
| Đổi label mà không có moved mapping | Terraform có thể đề xuất destroy/create | Thêm `moved` block hoặc chạy state mv có kiểm soát |
| Dùng moved block khi thực sự muốn tạo resource mới | Binding cũ được gắn nhầm vào địa chỉ mới | Xác nhận remote identity và mục tiêu trước khi mapping |
| Đổi thuộc tính ForceNew nhưng nghĩ chỉ là rename | Có thể xóa tài nguyên thật hoặc mất dữ liệu | Đọc `forces replacement` và lập migration plan |
| Dùng `state mv` ở sai workspace | Binding của môi trường khác bị thay đổi | Xác nhận backend/workspace và backup trước lệnh |
| Dùng import thay cho moved mapping | Có thể tạo binding trùng cho cùng đối tượng | Chỉ import khi object chưa có binding trong state đích |
| Bật `create_before_destroy` rồi cho rằng không có downtime | Resource mới có thể không tạo được hoặc traffic chưa chuyển | Kiểm tra quota, tên, dữ liệu và cutover |
| Dùng `prevent_destroy` như backup | Không bảo vệ khỏi thao tác ngoài Terraform hoặc xóa block | Có backup và quyền kiểm soát riêng |
| Bỏ qua provider version | Hành vi plan/schema có thể đổi sau nâng cấp | Kiểm tra `.terraform.lock.hcl` và release notes |
| Chỉ xem plan summary | Bỏ sót replacement hoặc destroy quan trọng | Review từng resource và dependency |

## 15. Checklist trước khi merge refactor

- [ ] Đã xác định rõ thay đổi là địa chỉ Terraform hay remote object.
- [ ] Đã xác nhận backend, workspace, provider account và region.
- [ ] Đã ghi lại resource address cũ và mới.
- [ ] Đã xác minh remote ID trước migration.
- [ ] Mọi đổi label/module path/key có moved mapping phù hợp.
- [ ] Không có hai địa chỉ trong state cùng sở hữu một remote object.
- [ ] Các thuộc tính remote thay đổi đã được phân loại update hay replacement.
- [ ] Đã đọc mọi chú thích `forces replacement` trong plan.
- [ ] Đã đánh giá downtime, dữ liệu, endpoint, IP và consumer dependencies.
- [ ] Đã backup state trước thao tác trực tiếp.
- [ ] `create_before_destroy` chỉ được dùng khi hai bản có thể cùng tồn tại.
- [ ] `prevent_destroy` không bị xem là cơ chế backup.
- [ ] Plan không có destroy/create ngoài mục tiêu refactor.
- [ ] Sau migration, địa chỉ mới vẫn trỏ đến đúng remote ID.
- [ ] README hoặc migration note được cập nhật nếu interface module thay đổi.

## 16. Câu hỏi tự đánh giá

1. Resource address khác remote object ID ở điểm nào?
2. Vì sao đổi `aws_instance.app` thành `aws_instance.application` không nhất thiết cần tạo instance mới?
3. `moved` block giúp Terraform xử lý binding như thế nào?
4. Khi nào dùng `terraform state mv` thay cho moved block?
5. Đổi key `for_each` có thể gây thay đổi gì trong state?
6. Làm thế nào phân biệt update in-place với replacement trong plan?
7. Vì sao đổi tên bucket S3 khác với đổi tag `Name` của EC2 instance?
8. Import khác moved mapping như thế nào?
9. `create_before_destroy` có loại bỏ replacement không?
10. Cần xác minh điều gì sau khi refactor địa chỉ?

Người học sẵn sàng tái cấu trúc an toàn khi có thể chứng minh thay đổi chỉ ảnh hưởng địa chỉ Terraform hay thực sự thay đổi đối tượng từ xa, chọn đúng migration mechanism và xác nhận plan giữ nguyên tài nguyên ngoài phạm vi thay đổi.
