# Hiểu các hành động tạo mới, cập nhật, thay thế và hủy trong plan

`terraform plan` cho biết Terraform dự định thay đổi hạ tầng như thế nào để đưa trạng thái thực tế về gần với cấu hình mong muốn. Với mỗi resource, plan có thể đề xuất tạo mới, cập nhật tại chỗ, thay thế hoặc hủy. Đọc đúng các hành động này giúp người vận hành nhận ra thay đổi nào có thể gây gián đoạn, mất dữ liệu hoặc làm thay đổi định danh tài nguyên trước khi chạy `apply`.

Trong Terraform, một thay đổi nhỏ trong HCL không nhất thiết tương ứng với một thao tác nhỏ trên nền tảng. Provider quyết định thuộc tính nào có thể cập nhật tại chỗ và thuộc tính nào buộc phải tạo lại resource. Vì vậy, cần đọc hành động trong plan, hiểu nguyên nhân và đánh giá thứ tự thực hiện thay vì chỉ nhìn dòng cấu hình vừa sửa.

Bài học này trình bày bốn hành động chính của resource, ký hiệu plan, nguyên nhân dẫn đến replacement, các lifecycle meta-arguments và quy trình review trước khi áp dụng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích sự khác nhau giữa create, update in-place, replace và destroy.
- Đọc ký hiệu hành động trong plan và nhận biết thứ tự thay thế.
- Giải thích vì sao một thuộc tính thay đổi có thể buộc resource được tạo lại.
- Nhận biết tác động của `count`, `for_each`, resource address và dependency đến hành động trong plan.
- Sử dụng `create_before_destroy`, `prevent_destroy`, `ignore_changes` và `replace_triggered_by` đúng mục đích.
- Chủ động yêu cầu replacement bằng `-replace` khi có lý do vận hành.
- Review plan đã lưu và áp dụng đúng kế hoạch được phê duyệt.
- Đánh giá rủi ro, downtime, dữ liệu và phương án khôi phục trước khi apply.

## 2. Bốn hành động chính trong vòng đời resource

### 2.1. Tạo mới (create)

Terraform đề xuất tạo mới khi resource có trong cấu hình nhưng chưa có binding tương ứng trong state, hoặc khi một địa chỉ resource mới xuất hiện. Ký hiệu thường thấy trong plan là dấu `+` ở đầu dòng resource:

```text
# aws_s3_bucket.logs will be created
+ resource "aws_s3_bucket" "logs" {
    + bucket = "example-app-logs"
    + id     = (known after apply)
  }
```

Các thuộc tính được đánh dấu `(known after apply)` chưa có giá trị trước khi provider tạo resource. Sau apply, provider trả về ID và các thuộc tính được tính từ nền tảng; Terraform lưu binding cùng metadata vào state.

Create có thể phát sinh khi:

- Thêm một resource block mới.
- Tăng `count` làm xuất hiện thêm instance.
- Thêm key mới vào map hoặc set dùng cho `for_each`.
- Thêm một module call hoặc resource con khiến các đối tượng mới được quản lý.
- Một resource bị thay thế và plan cần tạo instance mới.

Trước khi tạo, kiểm tra tên, vùng, tài khoản, quyền truy cập, chi phí và các giới hạn duy nhất của nền tảng. Một resource có tên đã tồn tại có thể khiến apply thất bại dù plan hợp lệ về mặt cấu trúc.

### 2.2. Cập nhật tại chỗ (update in-place)

Khi provider hỗ trợ thay đổi thuộc tính mà không cần thay resource, Terraform đề xuất update in-place. Ký hiệu thường là `~`:

```text
# aws_s3_bucket.logs will be updated in-place
~ resource "aws_s3_bucket" "logs" {
      id     = "example-app-logs"
    ~ tags   = {
        "Environment" = "dev"
      + "Owner"       = "platform"
      }
  }
```

Update in-place giữ nguyên identity của resource theo góc nhìn Terraform. Provider gọi API cập nhật các thuộc tính được hỗ trợ và state được làm mới sau khi thao tác thành công.

Tuy nhiên, “in-place” không đồng nghĩa với “không gián đoạn”. Nền tảng có thể khởi động lại máy ảo, thay đổi cấu hình mạng, làm gián đoạn kết nối hoặc áp dụng thay đổi theo cơ chế riêng. Cần xem tài liệu provider và dịch vụ đích để biết tác động thực tế.

### 2.3. Thay thế (replace)

Replacement xảy ra khi một thay đổi không thể thực hiện bằng cập nhật tại chỗ, hoặc khi người vận hành chủ động yêu cầu tạo lại resource. Terraform sẽ hủy instance cũ và tạo instance mới, hoặc tạo instance mới trước rồi mới hủy instance cũ nếu lifecycle cho phép.

Ký hiệu mặc định thường gặp là `-/+`, nghĩa là destroy trước rồi create sau:

```text
# aws_instance.app must be replaced
-/+ resource "aws_instance" "app" {
      ~ ami           = "ami-old" -> "ami-new" # forces replacement
      ~ id            = "i-0123456789abcdef0" -> (known after apply)
        instance_type = "t3.small"
  }
```

Ký hiệu `+/-` biểu thị create trước rồi destroy sau. Cách sắp thứ tự này thường xuất hiện khi dùng `create_before_destroy` và provider có thể tạo hai instance cùng lúc:

```text
# aws_instance.app must be replaced
+/- resource "aws_instance" "app" {
      ~ ami = "ami-old" -> "ami-new" # forces replacement
  }
```

Replacement có thể làm thay đổi ID, địa chỉ IP, hostname hoặc các thuộc tính do nền tảng cấp. Nó cũng có thể gây downtime, mất dữ liệu cục bộ hoặc cần cập nhật các resource phụ thuộc. Không xem replacement như một update thông thường.

### 2.4. Hủy (destroy)

Destroy xảy ra khi resource đang được quản lý không còn được cấu hình yêu cầu, hoặc khi người vận hành lập kế hoạch hủy toàn bộ hay một phần hạ tầng. Ký hiệu thường là dấu `-`:

```text
# aws_instance.worker will be destroyed
- resource "aws_instance" "worker" {
    - id            = "i-0123456789abcdef0" -> null
    - instance_type = "t3.small" -> null
  }
```

Các tình huống thường tạo destroy:

- Xóa resource block khỏi cấu hình.
- Giảm `count` khiến một hoặc nhiều instance không còn được khai báo.
- Xóa key khỏi map hoặc set dùng cho `for_each`.
- Thay đổi resource address mà không có hướng dẫn di chuyển state phù hợp.
- Chạy plan ở chế độ destroy.
- Hủy instance cũ trong một replacement.

Destroy có thể xóa dữ liệu hoặc làm mất dịch vụ. Trước khi áp dụng, xác định rõ resource nào sẽ bị xóa, dữ liệu có được backup không, có chính sách retention hay snapshot không và các thành phần phụ thuộc sẽ bị ảnh hưởng như thế nào.

### 2.5. Đọc nhanh ký hiệu plan

| Ký hiệu | Hành động | Ý nghĩa |
|---|---|---|
| `+` | Create | Tạo resource mới |
| `~` | Update in-place | Cập nhật thuộc tính mà không thay resource |
| `-` | Destroy | Hủy resource |
| `-/+` | Replace | Hủy resource cũ rồi tạo resource mới |
| `+/-` | Replace | Tạo resource mới rồi hủy resource cũ |
| `<=` | Read | Đọc data source, không phải thao tác tạo resource |
| Không có thay đổi | No-op | Resource không cần thay đổi theo plan hiện tại |

Plan có thể hiển thị nhiều hành động trong cùng một resource hoặc nhiều resource trong một dependency graph. Hãy đọc cả dòng mô tả hành động lẫn thuộc tính có thay đổi để hiểu nguyên nhân.

## 3. Vì sao một resource bị thay thế?

### 3.1. Thuộc tính không thể cập nhật tại chỗ

Mỗi provider định nghĩa cách quản lý từng resource. Một số thuộc tính có thể cập nhật qua API; một số thuộc tính được nền tảng cố định sau khi tạo. Khi thuộc tính thuộc nhóm phải tạo lại thay đổi, plan thường ghi chú `forces replacement` hoặc tương đương.

Ví dụ, đổi AMI của một EC2 instance thường dẫn đến replacement vì instance không thể đổi image gốc theo cách cập nhật tại chỗ:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name = "application"
  }
}
```

Nếu `var.ami_id` đổi sang AMI khác, provider có thể yêu cầu tạo instance mới. Thay đổi `instance_type` có thể có hành vi khác tùy thuộc provider, loại instance và API dịch vụ. Không suy luận rằng mọi thuộc tính của một resource đều có cùng hành vi.

### 3.2. Thay đổi định danh hoặc địa chỉ resource

Terraform dùng resource address để ánh xạ cấu hình với đối tượng trong state. Với `count`, địa chỉ instance có chỉ số như `aws_instance.app[0]`. Với `for_each`, địa chỉ có key như `aws_instance.app["api"]`.

```hcl
resource "aws_instance" "app" {
  for_each = var.applications

  ami           = each.value.ami
  instance_type = each.value.instance_type
}
```

Nếu key `"api"` bị đổi thành `"backend"`, Terraform có thể xem đó là một instance bị xóa và một instance mới được tạo, vì địa chỉ state đã thay đổi. Nếu chỉ đổi tên resource block hoặc module label trong khi đối tượng thực tế vẫn là cùng một tài nguyên, `moved` block có thể hướng dẫn Terraform di chuyển địa chỉ state mà không tạo/xóa đối tượng.

Ví dụ di chuyển địa chỉ:

```hcl
moved {
  from = aws_instance.old_app
  to   = aws_instance.app
}
```

`moved` block dành cho thay đổi địa chỉ Terraform, không phải cách tránh replacement khi một thuộc tính của nền tảng thực sự buộc phải tạo lại resource. Sau khi refactor, luôn chạy plan để xác nhận Terraform nhận đúng đối tượng.

### 3.3. Thay đổi số lượng hoặc key collection

Với `count`, Terraform theo dõi instance bằng chỉ số. Xóa phần tử ở giữa danh sách có thể làm các chỉ số phía sau thay đổi và khiến nhiều instance bị thay thế hoặc cập nhật ngoài ý muốn.

```hcl
variable "worker_names" {
  type = list(string)
}

resource "aws_instance" "worker" {
  count = length(var.worker_names)

  ami           = var.ami_id
  instance_type = "t3.small"
  tags = {
    Name = var.worker_names[count.index]
  }
}
```

Khi mỗi instance có định danh riêng ổn định, `for_each` với map thường giúp địa chỉ dễ hiểu hơn:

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

Key ổn định giúp thêm hoặc xóa một worker mà không làm đổi địa chỉ của các worker khác. Tuy vậy, thay key vẫn là thay đổi địa chỉ và có thể tạo destroy/create nếu không có hướng dẫn `moved` phù hợp.

### 3.4. Replacement được yêu cầu rõ ràng

Người vận hành có thể yêu cầu Terraform thay thế một resource cụ thể bằng tùy chọn `-replace` khi cần tái tạo có chủ đích:

```bash
terraform plan -replace="aws_instance.app"
```

Tùy chọn này khiến plan đề xuất replacement ngay cả khi không có thuộc tính nào buộc provider phải thay resource. Dùng nó khi có lý do vận hành rõ ràng, chẳng hạn instance cần được tái tạo để xử lý một sự cố hoặc kiểm chứng quy trình khôi phục.

Không dùng `-replace` chỉ để làm sạch state hoặc thử nghiệm trên production. Review plan, xác định tác động đến IP, storage, dữ liệu cục bộ, health check và các kết nối phụ thuộc trước khi apply.

## 4. Thứ tự thực hiện khi replacement

### 4.1. Destroy rồi create: `-/+`

Đây là thứ tự mặc định khi Terraform cần thay thế resource mà không có cấu hình yêu cầu tạo trước. Terraform hủy đối tượng cũ rồi mới tạo đối tượng mới.

Ưu điểm là không cần hai bản cùng tồn tại trong lúc thay thế và phù hợp với tài nguyên có tên duy nhất hoặc giới hạn số lượng. Nhược điểm là có thể có khoảng thời gian không tồn tại resource, gây downtime hoặc mất khả năng phục vụ.

### 4.2. Create rồi destroy: `+/-`

Với `create_before_destroy = true`, Terraform cố gắng tạo resource mới trước rồi mới hủy resource cũ:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    create_before_destroy = true
  }
}
```

Cách này có thể giảm downtime nếu nền tảng cho phép hai instance cùng tồn tại và các thành phần phụ thuộc có thể chuyển sang instance mới.

Trước khi dùng, kiểm tra:

- Tên resource có bắt buộc duy nhất không?
- Giới hạn quota hoặc capacity có đủ cho hai bản cùng tồn tại không?
- Có địa chỉ IP, volume, attachment hoặc reservation chỉ gắn được với một instance không?
- Load balancer, DNS, service discovery và health check chuyển sang instance mới theo cách nào?
- Dữ liệu nào phải đồng bộ trước khi hủy instance cũ?

`create_before_destroy` không tự tạo cơ chế chuyển traffic, sao chép dữ liệu hoặc xác nhận ứng dụng khỏe. Các bước đó cần được thiết kế trong kiến trúc triển khai.

### 4.3. Dependency ảnh hưởng thứ tự hủy và tạo

Terraform xây dựng dependency graph từ các tham chiếu giữa resource. Khi tạo, resource phụ thuộc thường được xử lý sau resource nền tảng. Khi hủy, thứ tự được đảo ngược để đối tượng phụ thuộc được xử lý trước.

Ví dụ, subnet tham chiếu VPC ID:

```hcl
resource "aws_vpc" "app" {
  cidr_block = "10.60.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.app.id
  cidr_block = "10.60.1.0/24"
}
```

Khi hủy cả hai, Terraform thường hủy subnet trước rồi mới hủy VPC. Với replacement, các dependency có thể làm thứ tự thao tác phức tạp hơn; đọc plan cho toàn bộ nhóm resource thay vì chỉ một resource bị thay thế.

## 5. Các lifecycle meta-arguments

Khối `lifecycle` điều chỉnh cách Terraform xử lý vòng đời của một resource. Các thiết lập này có thể thay đổi hành động hoặc thứ tự trong plan, nên cần dùng đúng mục tiêu và hiểu giới hạn.

### 5.1. `create_before_destroy`

`create_before_destroy = true` yêu cầu Terraform tạo bản thay thế trước khi hủy bản cũ khi có thể. Thiết lập này hữu ích với resource stateless có thể chạy song song trong thời gian chuyển đổi.

```hcl
resource "aws_launch_template" "app" {
  name_prefix   = "application-"
  image_id      = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    create_before_destroy = true
  }
}
```

Với tài nguyên có tên duy nhất, có thể cần `name_prefix` hoặc một cơ chế định danh khác để tạo bản mới mà không xung đột với bản cũ. Không bật tùy chọn này hàng loạt nếu chưa kiểm tra quota, dependency và khả năng cùng tồn tại.

### 5.2. `prevent_destroy`

`prevent_destroy = true` khiến Terraform báo lỗi nếu plan cần hủy resource trong khi block và thiết lập lifecycle vẫn còn trong cấu hình:

```hcl
resource "aws_db_instance" "production" {
  identifier        = "orders-production"
  allocated_storage = 100
  engine            = "postgres"
  instance_class    = "db.t3.medium"

  lifecycle {
    prevent_destroy = true
  }
}
```

Đây là ví dụ rút gọn để minh họa `prevent_destroy`; cấu hình thực tế cần bổ sung các thuộc tính bắt buộc theo engine, provider và chính sách database của môi trường.

Đây là lớp bảo vệ giúp phát hiện thao tác destroy ngoài dự kiến. Nó không phải backup, không ngăn người có quyền xóa trực tiếp trên nền tảng và không bảo vệ resource nếu block bị xóa khỏi cấu hình. Khi resource block bị loại bỏ, quy tắc lifecycle trong block đó cũng không còn để ngăn plan destroy.

Với dữ liệu quan trọng, cần thêm backup, snapshot, retention, kiểm soát quyền và quy trình phê duyệt độc lập.

### 5.3. `ignore_changes`

`ignore_changes` yêu cầu Terraform bỏ qua thay đổi của một số thuộc tính khi lập kế hoạch cập nhật sau khi resource đã được tạo. Tùy chọn này hữu ích khi một hệ thống khác được giao quản lý một thuộc tính cụ thể:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name = "application"
  }

  lifecycle {
    ignore_changes = [tags]
  }
}
```

Trong ví dụ, Terraform không đề xuất cập nhật resource chỉ vì map tags khác với cấu hình, sau khi tạo. Tuy nhiên, bỏ qua toàn bộ `tags` cũng có nghĩa Terraform không còn chủ động sửa drift của các tag đó.

`ignore_changes` không ngăn resource bị tạo hoặc hủy và không phải cách chung để che mọi khác biệt trong plan. Chỉ liệt kê thuộc tính thực sự do hệ thống khác quản lý; ghi rõ chủ sở hữu và lý do để người review hiểu vì sao Terraform bỏ qua.

### 5.4. `replace_triggered_by`

`replace_triggered_by` yêu cầu resource được thay thế khi một resource hoặc thuộc tính resource được tham chiếu có thay đổi theo điều kiện tương ứng:

```hcl
resource "terraform_data" "application_config" {
  triggers_replace = var.application_config_version
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [terraform_data.application_config]
  }
}
```

`terraform_data` là resource tích hợp trong Terraform 1.4 trở lên, có thể dùng để gắn một giá trị đầu vào vào vòng đời resource. Khi `application_config_version` thay đổi, `terraform_data.application_config` bị thay thế và có thể kích hoạt replacement của instance phụ thuộc. Module dùng cách này cần đặt `required_version` tương ứng.

Chỉ dùng khi thay đổi đó thực sự đòi hỏi tạo lại resource. Nếu chỉ cần cập nhật một thuộc tính tại chỗ, hãy để provider xử lý cập nhật bình thường.

### 5.5. Chọn lifecycle theo yêu cầu thực tế

| Meta-argument | Tác động | Câu hỏi cần trả lời |
|---|---|---|
| `create_before_destroy` | Đổi thứ tự replacement | Hai bản có thể tồn tại đồng thời không? |
| `prevent_destroy` | Chặn plan destroy khi block còn tồn tại | Resource có cần thêm lớp bảo vệ chống xóa nhầm không? |
| `ignore_changes` | Bỏ qua thay đổi của thuộc tính chỉ định khi update | Hệ thống nào đang là chủ sở hữu thuộc tính đó? |
| `replace_triggered_by` | Kích hoạt replacement khi dependency thay đổi | Thay đổi dependency có thật sự yêu cầu tạo lại resource không? |

Lifecycle là một phần của hành vi cấu hình. Khi thêm hoặc sửa lifecycle, hãy review plan để xác nhận hành động thực tế khớp với mục tiêu.

## 6. Hủy có chủ đích và các chế độ plan

### 6.1. Tạo destroy plan

`terraform plan -destroy` tạo một kế hoạch đề xuất hủy các resource được quản lý trong cấu hình/state hiện tại:

```bash
terraform plan -destroy
```

Có thể lưu kế hoạch hủy để review:

```bash
terraform plan -destroy -out=destroy.tfplan
terraform show destroy.tfplan
```

Chỉ áp dụng sau khi xác nhận đúng workspace, backend, tài khoản và phạm vi tài nguyên:

```bash
terraform apply destroy.tfplan
```

`terraform destroy` là lệnh tiện ích tương đương việc chạy apply ở chế độ destroy. Nó vẫn cần được xem xét như một thay đổi có rủi ro cao vì có thể xóa toàn bộ tài nguyên được state quản lý.

### 6.2. Destroy do xóa block khỏi cấu hình

Khi một resource block bị xóa khỏi file `.tf`, Terraform thường đề xuất destroy đối tượng tương ứng vì cấu hình không còn yêu cầu quản lý nó. Nếu mục đích chỉ là ngừng quản lý mà vẫn giữ đối tượng trên nền tảng, cần xem xét quy trình `terraform state rm` hoặc cơ chế chuyển giao phù hợp; không đơn giản xóa block rồi apply.

`terraform state rm` loại bỏ binding khỏi state nhưng không xóa đối tượng từ provider. Sau đó, nếu cấu hình vẫn khai báo resource, lần plan tiếp theo có thể đề xuất tạo đối tượng mới. Chỉ dùng thao tác này khi đã xác định rõ bên sở hữu tiếp theo và cách tránh quản lý trùng.

### 6.3. Refresh-only và drift

Khi muốn xem hoặc cập nhật state theo trạng thái thực tế mà không yêu cầu Terraform thay đổi hạ tầng, có thể dùng chế độ refresh-only:

```bash
terraform plan -refresh-only
```

Plan này đề xuất cập nhật state và output theo những thay đổi được phát hiện ngoài Terraform. Nó không đề xuất cập nhật resource từ cấu hình để sửa drift. Nếu chấp thuận, `terraform apply -refresh-only` ghi nhận trạng thái mới vào state.

Phân biệt refresh-only với plan thông thường: plan thông thường có thể đề xuất sửa drift để đưa hạ tầng về cấu hình; refresh-only ghi nhận trạng thái thực tế để người vận hành quyết định bước tiếp theo.

## 7. Đọc plan một cách có hệ thống

### 7.1. Kiểm tra môi trường trước

Trước khi phân tích từng hành động, xác nhận:

- Đang chạy ở đúng thư mục root module.
- Backend và workspace đúng với môi trường mục tiêu.
- Provider đang dùng đúng tài khoản, subscription/project và region.
- Phiên bản Terraform và provider phù hợp với lock file.
- Input variables và file `.tfvars` đúng môi trường.
- Không có một pipeline hoặc người khác đang thay đổi cùng state.

Plan hợp lệ về cú pháp vẫn có thể nhắm nhầm tài khoản hoặc workspace. Xác nhận môi trường là bước đầu tiên của review.

### 7.2. Đọc tổng quan số lượng hành động

Cuối plan thường có phần tổng hợp số lượng resource sẽ thêm, thay đổi và hủy, ví dụ:

```text
Plan: 2 to add, 1 to change, 1 to destroy.
```

Đây là tín hiệu để xác định mức độ thay đổi, nhưng không đủ để phê duyệt. Một resource bị destroy có thể quan trọng hơn nhiều resource được tạo. Một replacement có thể được tính vào cả hành động thêm và hủy.

### 7.3. Đọc từng resource và thuộc tính

Với mỗi resource có thay đổi, kiểm tra:

1. Địa chỉ resource và module chứa nó.
2. Hành động dự kiến: create, update, replace hay destroy.
3. Thuộc tính nào thay đổi và giá trị cũ/mới.
4. Plan có ghi `forces replacement` hay không.
5. Giá trị nào chưa biết cho đến apply.
6. Các resource phụ thuộc có bị thay đổi theo không.
7. Tác động đến dữ liệu, kết nối, bảo mật, chi phí và downtime.

Đừng chỉ đọc tổng số thay đổi. Đọc toàn bộ resource bị tác động và kiểm tra những thao tác có dấu `-` hoặc replacement.

### 7.4. Lưu và áp dụng đúng plan đã review

Với thay đổi cần phê duyệt, tạo file plan:

```bash
terraform plan -out=reviewed.tfplan
terraform show reviewed.tfplan
```

Sau khi review và phê duyệt, áp dụng đúng file plan:

```bash
terraform apply reviewed.tfplan
```

Plan file là artifact nhạy cảm vì có thể chứa giá trị đầu vào hoặc dữ liệu nhạy cảm. Hạn chế quyền truy cập, thời gian lưu và nơi lưu trữ. Không commit file plan vào repository.

Nếu state hoặc cấu hình thay đổi sau khi tạo plan, Terraform có thể từ chối áp dụng plan cũ. Khi đó, tạo plan mới và review lại; không cố áp dụng một kế hoạch đã lỗi thời.

## 8. Ví dụ tổng hợp: từ thay đổi AMI đến replacement

Giả sử module quản lý một máy ứng dụng:

```hcl
variable "ami_id" {
  type        = string
  description = "AMI dùng để tạo máy ứng dụng"
}

variable "instance_type" {
  type        = string
  description = "Loại máy ứng dụng"
  default     = "t3.small"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name        = "orders-api"
    Environment = "staging"
  }
}
```

Ban đầu, instance chạy với `ami-old`. Nhóm cập nhật biến `ami_id` thành `ami-new` và chạy:

```bash
terraform plan -out=app-update.tfplan
terraform show app-update.tfplan
```

Plan báo `ami` buộc replacement. Trước khi apply, nhóm cần xác định:

- Instance có lưu dữ liệu cục bộ hay không.
- Dữ liệu cần chuyển sang volume hoặc dịch vụ lưu trữ bền vững nào.
- IP hoặc DNS có thay đổi không.
- Load balancer có health check và đủ capacity để chuyển traffic không.
- Có thể dùng `create_before_destroy` mà không vi phạm tên duy nhất hoặc quota không.
- Có cần backup/snapshot và phương án quay lại AMI cũ không.

Nếu ứng dụng stateless và có thể chạy song song, nhóm có thể cân nhắc `create_before_destroy`. Nếu instance giữ dữ liệu cục bộ hoặc tên/địa chỉ bị ràng buộc duy nhất, cần quy trình migration riêng. Không bật lifecycle meta-argument chỉ để làm plan trông ít gián đoạn hơn.

## 9. Những lỗi thường gặp khi đọc và xử lý plan

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Xem `-/+` như update thông thường | Không nhận ra resource sẽ bị hủy và tạo lại | Kiểm tra nguyên nhân `forces replacement` và tác động downtime |
| Nghĩ `~` luôn không gián đoạn | Dịch vụ có thể restart hoặc mất kết nối dù resource giữ identity | Kiểm tra hành vi API của provider và dịch vụ đích |
| Dùng `create_before_destroy` mà không kiểm tra tên duy nhất | Tạo resource mới thất bại vì xung đột tên | Thiết kế tên/version mới hoặc chọn chiến lược thay thế khác |
| Dùng `prevent_destroy` như backup | Dữ liệu vẫn có thể mất do thao tác ngoài Terraform hoặc xóa block | Bổ sung backup, retention, quyền và approval |
| Dùng `ignore_changes = [all]` để che drift | Terraform mất khả năng quản lý nhiều thuộc tính | Chỉ ignore thuộc tính có chủ sở hữu ngoài đã xác định |
| Đổi key `for_each` mà không dự kiến destroy/create | Resource address thay đổi và có thể thay thế đối tượng | Duy trì key ổn định hoặc dùng `moved` block khi refactor |
| Xóa resource block để ngừng quản lý | Terraform có thể đề xuất destroy | Xác định quy trình chuyển giao/state rm trước khi sửa cấu hình |
| Apply mà không review plan đã lưu | Có thể thực hiện thao tác ngoài dự kiến | Review artifact plan và áp dụng đúng bản đã duyệt |
| Dùng `-replace` như thao tác khắc phục chung | Tạo downtime hoặc thay đổi ID không cần thiết | Chỉ yêu cầu replacement khi có mục tiêu rõ ràng |

## 10. Quy trình review trước khi apply

Có thể dùng trình tự sau cho mỗi thay đổi:

1. Xác nhận root module, backend, workspace, tài khoản và region.
2. Kiểm tra thay đổi trong HCL, input variables và provider version.
3. Chạy `terraform fmt -check`, `terraform validate` và tạo plan.
4. Xem tổng số resource thêm, thay đổi và hủy.
5. Đọc từng resource có `+`, `~`, `-`, `-/+` hoặc `+/-`.
6. Xác định nguyên nhân replacement và kiểm tra thuộc tính `forces replacement`.
7. Đánh giá downtime, dữ liệu, IP/DNS, quota, bảo mật và dependency.
8. Kiểm tra lifecycle meta-arguments có phù hợp với mục tiêu không.
9. Yêu cầu backup, approval hoặc kế hoạch migration nếu tác động yêu cầu.
10. Lưu plan được review, bảo vệ artifact và apply đúng plan sau phê duyệt.
11. Xác minh hạ tầng và ứng dụng sau apply; theo dõi lỗi và drift.

## 11. Lộ trình thực hành

Có thể luyện tập trong sandbox bằng các bài tập sau:

| Bài tập | Thay đổi | Hành động cần quan sát |
|---|---|---|
| 1. Tạo resource | Thêm một resource block | `+` create |
| 2. Cập nhật tại chỗ | Đổi tags hoặc thuộc tính provider hỗ trợ update | `~` update in-place |
| 3. Thay đổi bắt buộc tạo lại | Đổi một thuộc tính ForceNew của resource thử nghiệm | `-/+` replace |
| 4. Đổi thứ tự replacement | Bật `create_before_destroy` | `+/-` nếu provider và nền tảng cho phép |
| 5. Hủy resource | Xóa block khỏi cấu hình sandbox | `-` destroy |
| 6. Bảo vệ chống xóa | Bật `prevent_destroy` rồi tạo plan có destroy | Plan báo lỗi bảo vệ |
| 7. Bỏ qua thuộc tính ngoài quản lý | Thử `ignore_changes` với một thuộc tính được giao cho công cụ khác | Plan không sửa thuộc tính được ignore |
| 8. Chủ động replacement | Dùng `-replace` trên resource thử nghiệm | Plan hiển thị replacement |

Không thực hiện các bài tập destroy hoặc replacement trên production. Dùng tài nguyên có thể tái tạo, không chứa dữ liệu quan trọng và có ngân sách rõ ràng.

## 12. Checklist trước khi chấp thuận plan

- [ ] Đúng thư mục, backend, workspace, tài khoản và region.
- [ ] Input variables và file `.tfvars` thuộc đúng môi trường.
- [ ] Đã hiểu tổng số resource tạo, cập nhật và hủy.
- [ ] Đã đọc từng resource bị thay thế hoặc hủy.
- [ ] Đã xác định thuộc tính nào buộc replacement.
- [ ] Đã đánh giá downtime, dữ liệu, IP/DNS và resource phụ thuộc.
- [ ] `create_before_destroy` phù hợp với giới hạn tên, quota và capacity.
- [ ] `prevent_destroy` không bị hiểu nhầm là cơ chế backup.
- [ ] `ignore_changes` chỉ áp dụng cho thuộc tính có chủ sở hữu khác.
- [ ] `replace_triggered_by` phản ánh yêu cầu tạo lại thực sự.
- [ ] Plan được lưu và bảo vệ; người có thẩm quyền đã review.
- [ ] Apply đúng file plan đã được phê duyệt.
- [ ] Có bước xác minh sau triển khai và phương án xử lý khi thất bại.

## 13. Câu hỏi tự đánh giá

1. Ký hiệu `+`, `~`, `-`, `-/+` và `+/-` trong plan có nghĩa gì?
2. Vì sao update in-place vẫn có thể gây gián đoạn dịch vụ?
3. Những nguyên nhân nào có thể khiến Terraform buộc replacement?
4. Thay đổi key của `for_each` ảnh hưởng resource address như thế nào?
5. `create_before_destroy` giúp giảm rủi ro nào và tạo ra giới hạn nào?
6. `prevent_destroy` có bảo vệ resource nếu block bị xóa khỏi cấu hình không?
7. Vì sao `ignore_changes` có thể làm drift khó phát hiện?
8. Khi nào nên dùng `replace_triggered_by` hoặc `-replace`?
9. Khác biệt giữa `terraform plan -destroy` và plan thông thường là gì?
10. Vì sao cần apply đúng plan đã review và tạo lại plan khi state thay đổi?

Người học sẵn sàng cho bài thực hành tiếp theo khi có thể đọc một plan, phân loại từng hành động, giải thích nguyên nhân replacement và trình bày được các bước kiểm tra an toàn trước khi hủy hoặc thay thế tài nguyên.
