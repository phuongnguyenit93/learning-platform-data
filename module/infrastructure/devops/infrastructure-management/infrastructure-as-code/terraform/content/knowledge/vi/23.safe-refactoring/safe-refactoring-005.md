# Di chuyển địa chỉ bằng terraform state mv trong tình huống phù hợp

`terraform state mv` là lệnh dùng để chuyển binding của một resource, resource instance hoặc module từ địa chỉ cũ sang địa chỉ mới trong state đang được chọn. Lệnh thay đổi cách Terraform nhận diện đối tượng trong state; nó không gọi API để đổi tên, cập nhật hoặc tạo lại tài nguyên trên nền tảng.

Lệnh này hữu ích khi cần refactor địa chỉ Terraform nhưng muốn giữ nguyên đối tượng thật, chẳng hạn đổi resource label, chuyển resource vào child module hoặc đổi key của `for_each`. Tuy nhiên, `state mv` là thao tác ghi state trực tiếp. Cần xác nhận đúng backend/workspace, backup state, ngăn thao tác đồng thời và kiểm tra plan sau khi di chuyển.

Bài học này tập trung vào các trường hợp phù hợp để dùng `terraform state mv`, cú pháp địa chỉ, quy trình vận hành an toàn và cách phân biệt lệnh này với `moved` block, import hoặc chuyển tài nguyên giữa các state.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích `terraform state mv` thay đổi binding nào và không thay đổi điều gì trên nền tảng.
- Xác định trường hợp đổi resource address nhưng vẫn giữ nguyên remote object.
- Dùng cú pháp `SOURCE DESTINATION` cho resource, instance và module address.
- Di chuyển một resource có `count` hoặc `for_each` mà không nhầm key/instance.
- Dùng `-dry-run` và `-lock-timeout` đúng mục đích.
- Xử lý quoting địa chỉ có dấu ngoặc vuông và key dạng chuỗi.
- Chuẩn bị backend, workspace, backup và state lock trước thao tác.
- Xác minh binding sau khi di chuyển bằng `state list`, `state show` và `plan`.
- Phân biệt `state mv` với `moved` block, import, `state rm` và cross-state migration.
- Nhận biết lỗi thường gặp và cách khôi phục có kiểm soát.

## 2. `terraform state mv` làm gì?

### 2.1. Chuyển binding giữa hai địa chỉ

Terraform state liên kết resource address trong cấu hình với đối tượng thật mà provider quản lý. Ví dụ:

```text
Trước khi di chuyển:
  aws_instance.app -> i-0123456789abcdef0

Sau khi di chuyển:
  aws_instance.application -> i-0123456789abcdef0
```

`terraform state mv` đổi địa chỉ ở phía trái. Remote ID ở phía phải vẫn là cùng một instance.

### 2.2. Lệnh không thay đổi hạ tầng thật

`state mv` không thực hiện các hành động sau:

- Không đổi tên resource trên cloud.
- Không thay đổi thuộc tính resource qua provider API.
- Không tạo resource mới hoặc destroy resource cũ trên nền tảng.
- Không sao chép dữ liệu hoặc di chuyển workload.
- Không thay provider account, region hoặc credentials.

Lệnh chỉ cập nhật state mapping. Sau đó cấu hình HCL phải khớp với địa chỉ đích; nếu không, lần plan tiếp theo có thể đề xuất create/destroy hoặc các thay đổi khác.

### 2.3. Điều kiện cốt lõi

Chỉ dùng `state mv` khi địa chỉ nguồn và địa chỉ đích đại diện cho cùng một đối tượng hoặc cùng một nhóm instance cần giữ nguyên. Trước khi chạy, phải biết chính xác remote ID nào đang được chuyển.

Không dùng lệnh để gắn một remote object khác vào địa chỉ mới. Trường hợp nhận quản lý đối tượng khác đã tồn tại thường cần import; trường hợp thay đổi thuộc tính bất biến cần review replacement.

## 3. Khi nào phù hợp để dùng state mv?

### 3.1. Đổi tên resource label

Ví dụ đổi `aws_instance.app` thành `aws_instance.application` để tên trong cấu hình rõ nghĩa hơn. Nếu instance vẫn là cùng đối tượng, có thể chuyển binding từ địa chỉ cũ sang địa chỉ mới.

### 3.2. Chuyển resource vào hoặc ra child module

Ví dụ chuyển `aws_s3_bucket.artifacts` từ root module vào `module.artifact_storage.aws_s3_bucket.artifacts`. Nếu module mới quản lý cùng bucket, binding có thể được di chuyển thay vì tạo bucket mới.

### 3.3. Đổi key của for_each

Ví dụ đổi key `"api"` thành `"backend"` trong cùng resource collection. Nếu hai key đại diện cho cùng một instance, cần chuyển địa chỉ instance tương ứng.

### 3.4. Chuyển đổi count sang for_each

Resource có địa chỉ theo chỉ số như `aws_instance.worker[0]` có thể được chuyển sang địa chỉ có key như `aws_instance.worker["worker-a"]` nếu instance đích vẫn là cùng đối tượng.

### 3.5. Di chuyển module instance

Có thể đổi địa chỉ module call hoặc chuyển module instance sang một địa chỉ khác khi cấu trúc module thay đổi nhưng các resource bên trong cần tiếp tục được state nhận diện.

### 3.6. Khi nào không phù hợp?

Không dùng `state mv` như giải pháp mặc định khi:

- Thuộc tính remote thay đổi và provider yêu cầu replacement.
- Địa chỉ đích đại diện cho một đối tượng mới hoặc khác remote ID.
- Muốn đưa một đối tượng chưa được quản lý vào state: dùng import.
- Muốn ngừng quản lý đối tượng nhưng giữ nó trên nền tảng: cân nhắc `state rm` hoặc `removed` block phù hợp.
- Muốn chuyển resource giữa hai backend/state độc lập: cần quy trình bàn giao source/target riêng.
- Chưa xác định được state, workspace hoặc remote ID của đối tượng.

## 4. Cú pháp và các tùy chọn

### 4.1. Cú pháp cơ bản

```bash
terraform state mv SOURCE DESTINATION
```

`SOURCE` là địa chỉ hiện có trong state. `DESTINATION` là địa chỉ mới mà binding sẽ được chuyển đến. Cả hai phải mô tả loại đối tượng tương thích theo quy tắc của Terraform.

### 4.2. Các tùy chọn thường dùng

| Tùy chọn | Công dụng | Lưu ý |
|---|---|---|
| `-dry-run` | Liệt kê các đối tượng khớp địa chỉ nguồn mà lệnh sẽ di chuyển | Không thực hiện thay đổi state |
| `-lock-timeout=5m` | Chờ tối đa khoảng thời gian chỉ định để lấy state lock | Chỉ có ý nghĩa khi backend hỗ trợ locking |
| `-lock=false` | Tắt cơ chế lấy lock | Tránh dùng trong vận hành thông thường vì có thể gây ghi đồng thời |

Ví dụ chạy dry-run:

```bash
terraform state mv -dry-run aws_instance.app aws_instance.application
```

`-dry-run` giúp kiểm tra phạm vi địa chỉ nguồn, đặc biệt khi nguồn là địa chỉ resource có nhiều instance. Nó không thay thế `terraform plan` và không chứng minh cấu hình đích tương thích.

Ví dụ chờ lock tối đa năm phút:

```bash
terraform state mv -lock-timeout=5m aws_instance.app aws_instance.application
```

Giữ locking mặc định. Nếu không lấy được lock, điều tra tiến trình đang giữ lock và backend trước khi thử lại; không tắt lock chỉ để lệnh chạy qua.

### 4.3. Resource address và module address

Địa chỉ có thể chỉ một resource, một resource instance hoặc một module instance. Ví dụ:

```text
aws_instance.app
aws_instance.worker[0]
aws_instance.worker["api"]
module.network
module.network.aws_subnet.private
module.application["prod"].aws_instance.app
```

Khi di chuyển cả module address, các resource nằm bên trong module sẽ đi theo module instance đó. Khi di chuyển một resource address cụ thể, chỉ binding resource được chỉ định được chuyển.

### 4.4. Di chuyển cả resource hay một instance?

Nếu resource dùng `count` hoặc `for_each`, địa chỉ resource không có index/key có thể đại diện cho toàn bộ resource collection. Địa chỉ có `[0]` hoặc `["api"]` xác định một instance cụ thể.

Trước khi dùng địa chỉ tổng thể, kiểm tra số instance trong state và xác nhận tất cả đều cần chuyển. Nếu chỉ đổi một instance, dùng địa chỉ có index/key rõ ràng.

## 5. Ví dụ 1: đổi resource label

### 5.1. Cấu hình cũ

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Name = "orders-api"
  }
}
```

State có binding:

```text
aws_instance.app -> i-0123456789abcdef0
```

### 5.2. Cấu hình mới

Đổi label trong HCL:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Name = "orders-api"
  }
}
```

Địa chỉ mới là `aws_instance.application`. Nếu không di chuyển binding, Terraform có thể xem địa chỉ cũ cần bị loại bỏ và địa chỉ mới cần được tạo.

### 5.3. Chuyển binding

```bash
terraform state mv aws_instance.app aws_instance.application
```

Sau khi lệnh thành công, state theo dõi cùng instance ID dưới địa chỉ mới. Kiểm tra:

```bash
terraform state list
terraform state show aws_instance.application
```

Đối chiếu ID hiển thị với ID trước thao tác. Sau đó tạo plan mới và xác nhận không có destroy/create ngoài mục tiêu.

## 6. Ví dụ 2: chuyển resource vào child module

### 6.1. Cấu hình mới

Giả sử trước đó resource nằm ở root module:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "platform-build-artifacts"
}
```

Nhóm chuyển resource vào module:

```hcl
module "artifact_storage" {
  source = "./modules/artifact-storage"
}
```

Bên trong `modules/artifact-storage/main.tf`:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = var.bucket_name
}
```

Địa chỉ đích đầy đủ từ root module là `module.artifact_storage.aws_s3_bucket.artifacts`.

### 6.2. Di chuyển địa chỉ

```bash
terraform state mv \
  aws_s3_bucket.artifacts \
  module.artifact_storage.aws_s3_bucket.artifacts
```

Đảm bảo child module đã được gọi trong root module và resource address đích là hợp lệ. Sau khi di chuyển, kiểm tra state và plan để xác nhận bucket ID không đổi.

### 6.3. Kiểm tra input của module

Resource trong child module có thể dùng biến `var.bucket_name` thay cho giá trị literal. Giá trị input phải tương đương với cấu hình cũ nếu mục tiêu chỉ là refactor địa chỉ.

Nếu đồng thời đổi bucket name, encryption, policy hoặc lifecycle, plan có thể xuất hiện thay đổi remote ngoài việc chuyển binding. Tách refactor và thay đổi hành vi thành các bước riêng giúp review rõ ràng hơn.

## 7. Ví dụ 3: đổi key for_each

### 7.1. Địa chỉ cũ

```hcl
resource "aws_instance" "service" {
  for_each = {
    api = {
      ami = var.ami_id
    }
  }

  ami           = each.value.ami
  instance_type = "t3.small"
}
```

State theo dõi `aws_instance.service["api"]`.

### 7.2. Địa chỉ mới

```hcl
resource "aws_instance" "service" {
  for_each = {
    backend = {
      ami = var.ami_id
    }
  }

  ami           = each.value.ami
  instance_type = "t3.small"
}
```

Địa chỉ mới là `aws_instance.service["backend"]`. Nếu đây vẫn là cùng instance, chuyển binding bằng:

```bash
terraform state mv \
  'aws_instance.service["api"]' \
  'aws_instance.service["backend"]'
```

### 7.3. Xác nhận key đại diện cùng đối tượng

Đổi key chỉ là rename logic khi `"api"` và `"backend"` cùng đại diện một remote object. Nếu key mới mô tả một service khác, không chuyển binding cũ sang key mới.

Với nhiều instance, lập bảng mapping trước khi thao tác:

| Địa chỉ cũ | Địa chỉ mới | Remote ID cần giữ |
|---|---|---|
| `aws_instance.service["api"]` | `aws_instance.service["backend"]` | `i-0123456789abcdef0` |
| `aws_instance.service["worker"]` | `aws_instance.service["jobs"]` | `i-0abcdef1234567890` |

Không suy ra remote ID chỉ từ key; xác minh bằng `terraform state show` trước khi di chuyển.

## 8. Ví dụ 4: chuyển count sang for_each

### 8.1. Cấu hình count cũ

```hcl
resource "aws_instance" "worker" {
  count         = 1
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Địa chỉ instance là `aws_instance.worker[0]`.

### 8.2. Cấu hình for_each mới

```hcl
resource "aws_instance" "worker" {
  for_each = {
    worker-a = var.ami_id
  }

  ami           = each.value
  instance_type = "t3.small"
}
```

Địa chỉ mới là `aws_instance.worker["worker-a"]`. Nếu remote ID phải được giữ nguyên, chạy:

```bash
terraform state mv \
  'aws_instance.worker[0]' \
  'aws_instance.worker["worker-a"]'
```

### 8.3. Khi có nhiều instance

Khi chuyển nhiều phần tử, cần xác định mapping từng index sang key mới. Không giả định index và key có cùng thứ tự hoặc ý nghĩa. Dùng `terraform state list` và `terraform state show` để lập bảng mapping dựa trên remote IDs.

Nếu một index bị loại bỏ vì instance không còn cần thiết, không chuyển binding đó sang một key bất kỳ chỉ để tránh destroy. Xác định rõ tài nguyên nào được giữ, tài nguyên nào được destroy và vì sao.

## 9. Di chuyển module address

### 9.1. Đổi tên module call

Ví dụ đổi module call từ:

```hcl
module "network" {
  source = "./modules/network"
}
```

sang:

```hcl
module "shared_network" {
  source = "./modules/network"
}
```

Địa chỉ module thay đổi từ `module.network` thành `module.shared_network`. Nếu muốn giữ toàn bộ resource instance bên trong, có thể di chuyển module address:

```bash
terraform state mv module.network module.shared_network
```

### 9.2. Di chuyển module instance có key

Với module sử dụng `for_each`, có thể cần địa chỉ như `module.application["dev"]`. Đảm bảo quoting và mapping đúng instance. Nếu chuyển cả module instance, tất cả resource con trong instance đó sẽ đi theo.

### 9.3. Xác minh nội dung module đích

Module source đích cần khai báo các resource tương ứng với binding được chuyển. Nếu module mới không còn một resource, Terraform có thể đề xuất destroy hoặc quên binding tùy cấu hình migration tiếp theo.

Không chuyển module address chỉ dựa vào tên thư mục. Đọc cấu hình đích và kiểm tra địa chỉ đầy đủ trước khi chạy lệnh.

## 10. Quy trình vận hành an toàn

### Bước 1: xác định đúng root module và state

Kiểm tra thư mục làm việc, backend và workspace trước mọi thao tác:

```bash
terraform workspace show
terraform workspace list
terraform state list
```

State command tác động lên state context đang được khởi tạo. Chạy nhầm workspace có thể di chuyển binding của môi trường khác.

### Bước 2: xác minh địa chỉ và remote ID

```bash
terraform state show aws_instance.app
```

Ghi nhận remote ID, provider/account/region và các thuộc tính quan trọng. Xác nhận destination address chưa có binding xung đột.

### Bước 3: lập kế hoạch địa chỉ cũ/mới

Viết bảng mapping cho từng resource hoặc instance cần di chuyển. Xác định mục tiêu là giữ nguyên remote object hay chủ động tạo object mới. Không chạy lệnh nếu mapping còn mơ hồ.

### Bước 4: backup state

Với remote backend, dùng cơ chế backup/versioning của backend hoặc xuất snapshot state bằng quy trình được tổ chức phê duyệt. Ví dụ có thể lấy state hiện tại qua:

```bash
terraform state pull
```

Output của `state pull` có thể chứa thông tin nhạy cảm. Nếu lưu thành file backup, hạn chế quyền đọc, mã hóa và không commit vào repository hoặc đính kèm ticket công khai.

Không dựa vào việc backend có versioning hoặc Terraform tạo backup local để bỏ qua quy trình backup đã được nhóm quy định.

### Bước 5: đóng băng các thao tác ghi

Thông báo migration và tạm dừng các pipeline/apply khác có thể ghi vào cùng state. State lock mặc định giúp bảo vệ thao tác ghi đồng thời nếu backend hỗ trợ, nhưng change window giúp tránh các thay đổi cấu hình hoặc pipeline khác chen vào giữa quy trình.

### Bước 6: cập nhật HCL

Chỉnh cấu hình để resource xuất hiện tại địa chỉ đích. Nếu dùng child module, module call và resource block đích phải tồn tại. Không chạy plan giữa thời điểm HCL đã đổi nhưng binding chưa được chuyển.

### Bước 7: chạy dry-run nếu hữu ích

```bash
terraform state mv -dry-run aws_instance.app aws_instance.application
```

Đọc danh sách đối tượng khớp nguồn. Với địa chỉ cụ thể, xác nhận source đúng; với resource collection, kiểm tra phạm vi tất cả instance.

### Bước 8: thực hiện state mv

```bash
terraform state mv -lock-timeout=5m aws_instance.app aws_instance.application
```

Giữ locking mặc định và chờ lock theo thời gian phù hợp. Nếu lệnh báo lock conflict, xác minh tiến trình đang chạy thay vì tắt lock.

### Bước 9: xác minh state mới

```bash
terraform state list
terraform state show aws_instance.application
```

Xác nhận địa chỉ cũ không còn binding, địa chỉ mới có binding và remote ID vẫn đúng. Với module hoặc nhiều instance, kiểm tra đầy đủ các địa chỉ con.

### Bước 10: tạo plan mới

```bash
terraform plan
```

Đọc từng resource trong plan. Nếu mục tiêu chỉ là đổi địa chỉ, không nên xuất hiện destroy/create ngoài dự kiến. Nếu có update hoặc replacement, xác định thuộc tính nào gây ra và tách khỏi refactor nếu có thể.

### Bước 11: lưu dấu vết thay đổi

Ghi lại người thực hiện, thời gian, backend/workspace, địa chỉ nguồn/đích, remote IDs, backup reference, plan kết quả và reviewer. Điều này giúp nhóm điều tra nếu state hoặc plan sau đó không như mong đợi.

## 11. Quoting địa chỉ trong shell

### 11.1. Địa chỉ có key dạng string

Địa chỉ `for_each` có dấu ngoặc vuông và dấu nháy. Trong Bash hoặc PowerShell, dùng single quotes để giữ nguyên chuỗi:

```bash
terraform state mv 'aws_instance.worker["api"]' 'aws_instance.worker["backend"]'
```

Trong PowerShell, single-quoted string cũng giữ nguyên dấu nháy kép bên trong. Tránh để shell diễn giải dấu ngoặc hoặc dấu nháy thành cú pháp của chính shell.

### 11.2. Địa chỉ có index số

```bash
terraform state mv 'aws_instance.worker[0]' 'aws_instance.worker[1]'
```

Chỉ dùng ví dụ chuyển index khi hai địa chỉ thật sự đại diện cho cùng các đối tượng cần đổi vị trí. Thường nên chuyển sang key ổn định bằng một mapping đã xác minh.

### 11.3. Kiểm tra lệnh trước khi chạy

Khi viết script hoặc pipeline, không tự nối chuỗi địa chỉ từ input không tin cậy. In hoặc review command đã dựng, bảo đảm quote đúng và xác nhận destination address. Với thao tác production, ưu tiên một lệnh được review rõ ràng thay vì lệnh tổng quát khó kiểm soát.

## 12. Phân biệt state mv với các cơ chế khác

| Cơ chế | Mục đích | Khi phù hợp |
|---|---|---|
| `terraform state mv` | Di chuyển binding trực tiếp trong state đang chọn | Migration một lần cần thao tác state có kiểm soát |
| `moved` block | Khai báo migration địa chỉ trong HCL | Refactor được quản lý qua Git hoặc module dùng chung |
| `terraform import` / import block | Gắn đối tượng có sẵn chưa được state quản lý vào địa chỉ | Tiếp nhận resource đã tồn tại |
| `terraform state rm` | Bỏ binding khỏi state mà không destroy object | Ngừng quản lý hoặc bước trong quy trình bàn giao |
| `terraform init -migrate-state` | Chuyển state khi đổi backend của root module | Di chuyển nơi lưu state của cùng cấu hình |

### 12.1. state mv và moved block

`moved` block lưu migration trong HCL, có thể được review, version control và áp dụng cho nhiều state cũ khi người dùng nâng cấp. `state mv` sửa binding trực tiếp trong state hiện tại, phù hợp cho thao tác một lần hoặc khi cần xử lý state có chủ đích.

Không cần dùng cả hai cho cùng một lần migration nếu điều đó tạo mapping trùng hoặc gây khó hiểu. Chọn một cơ chế và xác minh plan.

### 12.2. state mv và import

`state mv` giả định binding nguồn đã tồn tại và đang trỏ tới đúng đối tượng cần giữ. Import dùng khi đối tượng thật chưa được state đích quản lý.

Không import cùng remote ID vào địa chỉ đích khi binding cũ vẫn còn trong cùng hoặc một state khác có thẩm quyền. Điều đó có thể tạo duplicate ownership.

### 12.3. state mv và chuyển giữa hai state

`terraform state mv` thông thường thao tác trong state context đang được chọn; không xem nó như một transaction nguyên tử giữa hai backend/workspace độc lập.

Khi chuyển ownership giữa hai state, cần đóng băng apply ở cả hai bên, backup cả hai state, bỏ binding ở nguồn mà không destroy rồi import vào đích, sau đó xác minh hai plan. Lock của state nguồn không tự khóa state đích.

## 13. Lỗi thường gặp và cách xử lý

| Lỗi | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Source address không tồn tại | Sai workspace, sai module path hoặc sai key | Kiểm tra `workspace show` và `state list` |
| Destination address đã tồn tại | Có binding khác tại địa chỉ đích | Xác minh remote ID và xử lý xung đột trước khi di chuyển |
| Resource type không tương thích | Source và destination mô tả loại resource khác nhau | Kiểm tra provider type và migration plan; không ép chuyển |
| Plan đề xuất create/destroy sau state mv | HCL không khớp destination hoặc thuộc tính remote đã đổi | Đọc diff, sửa cấu hình hoặc phục hồi theo backup đã duyệt |
| Không lấy được state lock | Pipeline/apply khác đang giữ lock | Xác minh tiến trình, chờ hoặc điều phối change window |
| Sai instance được di chuyển | Nhầm index/key hoặc shell quote sai | Dùng state show và single quotes cho địa chỉ có key |
| Remote ID thay đổi ngoài dự kiến | Di chuyển nhầm binding hoặc có thay đổi state khác | Dừng apply, đối chiếu backup và remote object |
| Lệnh chạy ở sai workspace | Context CLI hoặc `TF_WORKSPACE` không đúng | Xác minh workspace và backend trước thao tác |
| Dùng state mv để chuyển backend | Nhầm refactor address với state migration | Dùng quy trình source/target hoặc backend migration phù hợp |

Nếu lệnh thất bại, không lặp lại một cách máy móc. Đọc thông báo, xác định state có thay đổi hay không bằng `state list` và `state show`, rồi mới quyết định bước tiếp theo. Nếu trạng thái không rõ, giữ nguyên hiện trường và yêu cầu người quản lý state xác minh.

## 14. Tình huống không nên dùng state mv

### 14.1. Muốn đổi thuộc tính buộc replacement

Nếu đổi `ami`, bucket name hoặc một thuộc tính khác mà provider đánh dấu replacement, `state mv` không làm thay đổi hành vi provider. Terraform vẫn có thể đề xuất thay thế object sau khi binding được chuyển.

### 14.2. Muốn nhận một resource chưa được quản lý

Nếu resource được tạo thủ công và chưa có binding trong state, dùng import block hoặc `terraform import`. `state mv` không thể chuyển một binding không tồn tại.

### 14.3. Muốn chuyển ownership giữa state

Không dùng state mv như một lệnh hai đầu để chuyển resource giữa hai backend độc lập. Lập migration source/target với freeze, backup, remove binding và import.

### 14.4. Chưa xác định remote identity

Không di chuyển chỉ vì tên resource cũ và mới giống nhau. Xác minh ID qua state và provider trước. Nếu destination thực ra là đối tượng khác, mapping sẽ khiến Terraform quản lý sai tài nguyên.

## 15. Ví dụ tổng hợp: refactor module có nhiều instance

Giả sử state hiện có:

```text
module.legacy.aws_instance.service["api"]
  -> i-0123456789abcdef0

module.legacy.aws_instance.service["worker"]
  -> i-0abcdef1234567890
```

Nhóm muốn đổi module call từ `legacy` thành `application` và đổi key `worker` thành `jobs`. Hai thay đổi tạo ra các địa chỉ mới:

```text
module.application.aws_instance.service["api"]
module.application.aws_instance.service["jobs"]
```

Trước khi chạy, lập mapping:

| Source | Destination | Remote ID |
|---|---|---|
| `module.legacy.aws_instance.service["api"]` | `module.application.aws_instance.service["api"]` | `i-0123456789abcdef0` |
| `module.legacy.aws_instance.service["worker"]` | `module.application.aws_instance.service["jobs"]` | `i-0abcdef1234567890` |

Có thể di chuyển cả module instance nếu toàn bộ resource bên trong đều chuyển cùng địa chỉ module và không có thay đổi khác. Nếu chỉ một số instance đổi key, dùng mapping chính xác cho từng địa chỉ. Sau thao tác, kiểm tra toàn bộ state list và plan; không chỉ xác minh một resource.

## 16. Checklist trước và sau khi chạy

### Trước thao tác

- [ ] Mục tiêu là đổi resource address nhưng giữ nguyên remote object.
- [ ] Đã xác nhận đúng root module, backend và workspace.
- [ ] Đã kiểm tra cloud account/project/region liên quan.
- [ ] Đã ghi địa chỉ nguồn và địa chỉ đích chính xác.
- [ ] Đã xác minh remote ID bằng `terraform state show`.
- [ ] Destination chưa có binding xung đột.
- [ ] HCL đã được cập nhật để có địa chỉ đích hợp lệ.
- [ ] Đã backup state theo quy trình backend.
- [ ] Các pipeline/apply khác đã được điều phối hoặc tạm dừng.
- [ ] Đã chọn đúng cơ chế: state mv, moved block, import hay state migration.

### Sau thao tác

- [ ] Lệnh hoàn tất và state lock được giải phóng.
- [ ] Địa chỉ cũ không còn binding cần di chuyển.
- [ ] Địa chỉ mới có binding đúng.
- [ ] Remote ID trước và sau vẫn giống nhau.
- [ ] Resource/module instances cần chuyển đều đã được xác minh.
- [ ] Plan mới không có destroy/create ngoài mục tiêu.
- [ ] Mọi update/replacement còn lại đã được giải thích.
- [ ] Backup và log migration được lưu an toàn.
- [ ] README hoặc migration note được cập nhật nếu cần.
- [ ] Pipeline được mở lại sau khi owner xác nhận.

## 17. Câu hỏi tự đánh giá

1. `terraform state mv` thay đổi state binding hay đối tượng thật trên cloud?
2. Khi nào đổi resource label là lý do phù hợp để dùng state mv?
3. Địa chỉ resource có `for_each` cần được quote như thế nào trong shell?
4. Khác biệt giữa di chuyển cả resource collection và một instance là gì?
5. `-dry-run` giúp kiểm tra điều gì và không thay thế bước nào?
6. Vì sao cần backup state và giữ locking trước thao tác?
7. Khi nào `moved` block phù hợp hơn state mv?
8. Vì sao state mv không phải cơ chế import hoặc chuyển giữa hai backend độc lập?
9. Sau lệnh state mv, cần xác minh những gì trong state và plan?
10. Nếu plan đề xuất destroy/create sau migration, cần làm gì trước khi apply?

Người học sẵn sàng dùng `terraform state mv` khi xác định được chính xác state context, địa chỉ nguồn/đích và remote ID, hiểu rằng lệnh chỉ di chuyển binding, đồng thời có backup, locking và plan review để chứng minh tài nguyên thật vẫn được giữ nguyên.
