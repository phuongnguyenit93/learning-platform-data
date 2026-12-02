# Khai báo replace_triggered_by cho điều kiện thay thế phù hợp

## 1. Khi nào cần ép thay thế một tài nguyên?

Terraform thường dựa vào schema của provider để quyết định một thay đổi có thể cập nhật tại chỗ hay phải thay thế resource. Có những thuộc tính được API cho phép sửa trực tiếp; có thuộc tính chỉ được xác định lúc tạo tài nguyên. Với thuộc tính thuộc nhóm thứ hai, kế hoạch có thể hiển thị thao tác hủy đối tượng cũ và tạo đối tượng mới.

Đôi khi yêu cầu vận hành còn rộng hơn schema của provider. Một resource có thể cần được tạo lại khi một resource khác thay đổi, dù bản thân các thuộc tính của nó không đổi. Ví dụ, một workload cần khởi động lại theo một phiên bản cấu hình bên ngoài, hoặc một tài nguyên phụ thuộc vào một cấu hình nền tảng cần được áp dụng đồng bộ bằng cách thay thế.

Terraform cung cấp meta-argument `replace_triggered_by` trong khối `lifecycle` để mô tả điều kiện này. Khi resource được tham chiếu có thay đổi được lập kế hoạch, Terraform sẽ lên kế hoạch thay thế resource chứa `replace_triggered_by`.

`replace_triggered_by` nên được dùng khi việc thay thế là một yêu cầu vòng đời có chủ đích. Nó có thể gây gián đoạn, tạo tài nguyên mới và phát sinh chi phí, vì vậy cần hiểu rõ quan hệ giữa hai resource trước khi khai báo.

## 2. Cú pháp và nguyên tắc hoạt động

`replace_triggered_by` nhận một danh sách tham chiếu đến resource được quản lý hoặc thuộc tính của resource đó:

```hcl
resource "example_service" "worker" {
  name = var.worker_name

  lifecycle {
    replace_triggered_by = [
      example_service.configuration
    ]
  }
}
```

Đây là ví dụ minh họa cú pháp với tên resource giả định. Trong một cấu hình thực tế, thay `example_service.configuration` bằng địa chỉ resource hoặc thuộc tính resource có thật trong module.

Quy tắc chính:

- Nếu tham chiếu **toàn bộ resource**, bất kỳ thay đổi nào được lập kế hoạch cho resource đó đều có thể kích hoạt thay thế resource phụ thuộc.
- Nếu tham chiếu **một thuộc tính**, thay đổi được lập kế hoạch đối với thuộc tính đó mới kích hoạt thay thế.
- Tham chiếu phải là resource được quản lý bởi Terraform. Data source chỉ đọc dữ liệu và không có hành động thay đổi được lập kế hoạch như managed resource, nên không thể dùng trực tiếp làm trigger.
- Một giá trị thuần như biến đầu vào, local hoặc biểu thức chuỗi không có hành động resource để theo dõi. Muốn dùng thay đổi của giá trị thuần làm trigger, hãy đặt giá trị đó vào `terraform_data`.

Terraform đánh giá điều kiện trong giai đoạn lập kế hoạch. `replace_triggered_by` không chạy một lệnh bên ngoài và cũng không tự sửa tài nguyên ngay khi giá trị thay đổi. Kết quả là một kế hoạch replacement cần được xem xét và apply theo quy trình thông thường.

## 3. Tham chiếu toàn bộ resource và tham chiếu thuộc tính

Hai dạng tham chiếu có phạm vi ảnh hưởng khác nhau.

### 3.1. Tham chiếu toàn bộ resource

Khi dùng địa chỉ resource mà không chọn thuộc tính, mọi thay đổi được lập kế hoạch cho resource đó có thể kích hoạt thay thế resource phụ thuộc:

```hcl
resource "example_service" "configuration" {
  version = var.configuration_version
  mode    = var.configuration_mode
}

resource "example_service" "worker" {
  name = "worker"

  lifecycle {
    replace_triggered_by = [
      example_service.configuration
    ]
  }
}
```

Trong ví dụ giả định, nếu resource `configuration` có thay đổi được lập kế hoạch, `worker` cũng được đánh dấu để thay thế. Cách này phù hợp khi mọi thay đổi của resource nguồn đều có ý nghĩa đối với vòng đời resource phụ thuộc.

### 3.2. Tham chiếu một thuộc tính

Nếu chỉ một thuộc tính có ý nghĩa kích hoạt replacement, hãy tham chiếu chính thuộc tính đó:

```hcl
resource "example_service" "configuration" {
  version = var.configuration_version
  mode    = var.configuration_mode
}

resource "example_service" "worker" {
  name = "worker"

  lifecycle {
    replace_triggered_by = [
      example_service.configuration.version
    ]
  }
}
```

Với cấu hình minh họa này, thay đổi của `version` là trigger. Thay đổi riêng `mode` không phải trigger theo tham chiếu thuộc tính đã chọn. Cách khai báo hẹp giúp tránh replacement khi resource nguồn có những thay đổi không ảnh hưởng đến resource phụ thuộc.

Khi chọn giữa hai dạng, hãy tự hỏi: resource phụ thuộc có cần tạo lại khi bất kỳ phần nào của resource nguồn thay đổi, hay chỉ khi một giá trị cụ thể thay đổi? Phạm vi tham chiếu nên phản ánh đúng yêu cầu vận hành.

## 4. Ví dụ: thay thế workload khi resource cấu hình thay đổi

Giả sử một workload được tạo theo một cấu hình dịch vụ riêng. Mỗi khi resource cấu hình được cập nhật, nhóm vận hành muốn tạo lại workload để quá trình khởi tạo đọc cấu hình mới từ đầu. Có thể biểu diễn mối quan hệ bằng `replace_triggered_by`:

```hcl
resource "example_service_configuration" "app" {
  version = var.configuration_version
  content = var.configuration_content
}

resource "example_service_worker" "app" {
  name = "catalog-worker"

  lifecycle {
    replace_triggered_by = [
      example_service_configuration.app
    ]
  }
}
```

Đây là ví dụ mô hình hóa; tên resource cần được thay bằng resource của provider mà hệ thống thực tế sử dụng. Khi cấu hình thay đổi, Terraform có thể cập nhật resource cấu hình tại chỗ nhưng đồng thời lên kế hoạch thay thế worker. Điều đó thể hiện ý định rằng worker cần được khởi tạo lại theo cấu hình mới.

Nếu worker có thể nạp lại cấu hình mà không cần thay thế, không nên dùng trigger này. Một thao tác cập nhật tại chỗ hoặc cơ chế triển khai ứng dụng có thể ít gián đoạn hơn.

## 5. Dùng terraform_data để theo dõi biến và giá trị thuần

`replace_triggered_by` cần một resource reference. Nếu điều kiện thay thế dựa trên biến đầu vào, local hoặc một giá trị tính toán, không thể tham chiếu trực tiếp giá trị đó trong `replace_triggered_by`.

Terraform cung cấp resource tích hợp `terraform_data` từ Terraform 1.4. Resource này có thể lưu một giá trị tùy ý trong state và dùng `triggers_replace` để yêu cầu chính resource `terraform_data` được thay thế khi giá trị trigger thay đổi.

Ví dụ, workload cần được tạo lại khi phiên bản bootstrap thay đổi:

```hcl
variable "bootstrap_revision" {
  description = "Phiên bản script khởi tạo workload"
  type        = string
}

resource "terraform_data" "bootstrap_revision" {
  input = var.bootstrap_revision

  triggers_replace = [
    var.bootstrap_revision
  ]
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [
      terraform_data.bootstrap_revision
    ]
  }
}
```

Khi `bootstrap_revision` đổi:

1. `triggers_replace` làm cho `terraform_data.bootstrap_revision` được thay thế.
2. Resource EC2 tham chiếu đến `terraform_data.bootstrap_revision` qua `replace_triggered_by`.
3. Terraform đánh dấu EC2 để thay thế trong cùng kế hoạch.

`input` lưu giá trị đầu vào của resource `terraform_data`; `triggers_replace` mới là thuộc tính yêu cầu thay thế khi giá trị thay đổi. Không nhầm hai thuộc tính này với nhau.

`terraform_data` không cần cài thêm provider bên ngoài. Nếu dự án dùng Terraform cũ hơn 1.4, cần chọn cách biểu diễn tương thích với phiên bản đang hỗ trợ; không thể dùng resource tích hợp này khi CLI chưa có nó. Các dự án cũ đôi khi dùng `null_resource` cùng `triggers`, nhưng nên cân nhắc việc duy trì provider phụ thuộc và kế hoạch nâng cấp.

## 6. Chọn giá trị trigger có ý nghĩa

Một trigger tốt đại diện cho một thay đổi thực sự làm cho resource phụ thuộc cần được tạo lại. Có thể là phiên bản bootstrap, mã băm nội dung cấu hình hoặc revision của một artifact.

Ví dụ dùng mã băm nội dung tệp cấu hình:

```hcl
locals {
  bootstrap_hash = filesha256("${path.module}/bootstrap.sh")
}

resource "terraform_data" "bootstrap" {
  triggers_replace = [local.bootstrap_hash]
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [terraform_data.bootstrap]
  }
}
```

Khi nội dung `bootstrap.sh` thay đổi, `filesha256` tạo ra hash mới; `terraform_data.bootstrap` được thay thế và EC2 được đánh dấu thay thế theo trigger. Cách này hữu ích khi thay đổi script cần được thực thi lại từ đầu trên máy mới.

Chỉ đưa vào trigger những giá trị có ảnh hưởng đến quá trình tạo tài nguyên. Không nên dùng timestamp luôn thay đổi, số ngẫu nhiên hoặc dữ liệu không liên quan vì sẽ khiến mỗi lần plan đều có thể đề xuất replacement và làm mất tính ổn định của hạ tầng.

## 7. Kết hợp replace_triggered_by với count và for_each

Khi resource dùng `count` hoặc `for_each`, trigger có thể được ghép theo từng instance tương ứng. Điều này giúp một instance chỉ bị thay thế khi đối tượng cấu hình cùng chỉ số hoặc cùng khóa thay đổi.

### 7.1. Ghép instance bằng count.index

```hcl
variable "services" {
  type = list(object({
    name     = string
    revision = string
  }))
}

resource "terraform_data" "revision" {
  count = length(var.services)

  input = var.services[count.index].revision
  triggers_replace = [
    var.services[count.index].revision
  ]
}

resource "example_service" "worker" {
  count = length(var.services)

  name = var.services[count.index].name

  lifecycle {
    replace_triggered_by = [
      terraform_data.revision[count.index]
    ]
  }
}
```

Mỗi worker instance tham chiếu đến `terraform_data` có cùng `count.index`. Khi revision của một vị trí thay đổi, instance tương ứng được đánh dấu thay thế. Cách ghép này vẫn phụ thuộc vào vị trí list; nếu danh sách có thể đảo hoặc chèn/xóa phần tử, cần cân nhắc `for_each` với khóa ổn định.

### 7.2. Ghép instance bằng each.key

```hcl
variable "services" {
  type = map(object({
    revision = string
  }))
}

resource "terraform_data" "revision" {
  for_each = var.services

  input = each.value.revision
  triggers_replace = [
    each.value.revision
  ]
}

resource "example_service" "worker" {
  for_each = var.services

  name = each.key

  lifecycle {
    replace_triggered_by = [
      terraform_data.revision[each.key]
    ]
  }
}
```

Với map, `each.key` liên kết worker với `terraform_data` cùng khóa. Nếu revision của `api` thay đổi, trigger của `api` thay đổi và chỉ worker `api` được đánh dấu thay thế; các khóa khác không bị ảnh hưởng nếu dữ liệu của chúng giữ nguyên.

## 8. Phân biệt replace_triggered_by với depends_on

Hai meta-argument này đều thể hiện quan hệ giữa các tài nguyên nhưng có mục đích khác nhau:

| Cơ chế | Mục đích | Hành vi chính |
| --- | --- | --- |
| `depends_on` | Bảo đảm thứ tự thao tác | Resource phụ thuộc chờ resource được chỉ định hoàn tất các thao tác cần thiết |
| `replace_triggered_by` | Buộc thay thế khi resource tham chiếu thay đổi | Resource chứa lifecycle trigger được lên kế hoạch thay thế khi trigger có thay đổi được lập kế hoạch |
| Tham chiếu thuộc tính thông thường | Truyền dữ liệu và tạo phụ thuộc ngầm định | Terraform biết thứ tự cần thiết và cập nhật theo thay đổi thuộc tính; replacement phụ thuộc schema provider |

Ví dụ, nếu máy ảo chỉ cần chờ subnet được tạo, tham chiếu `subnet_id = aws_subnet.app.id` đã thể hiện phụ thuộc dữ liệu. Nếu cần chờ một thao tác khác không được biểu diễn bằng giá trị, có thể dùng `depends_on`. Chỉ dùng `replace_triggered_by` nếu máy ảo thực sự phải được tạo lại khi resource hoặc thuộc tính nguồn thay đổi.

Không dùng `replace_triggered_by` chỉ để bảo đảm thứ tự. Việc thay thế tài nguyên mạnh hơn nhiều so với việc chờ một thao tác và có thể gây gián đoạn hoặc mất dữ liệu.

## 9. Tương tác với các lifecycle rule khác

`replace_triggered_by` hoạt động cùng các meta-argument khác trong khối `lifecycle`, nhưng mỗi quy tắc có trách nhiệm riêng.

### 9.1. create_before_destroy

`create_before_destroy = true` yêu cầu Terraform ưu tiên tạo resource thay thế trước khi xóa resource cũ, nếu provider và nền tảng cho phép:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [terraform_data.bootstrap]
    create_before_destroy = true
  }
}
```

Khi trigger thay đổi, Terraform vẫn thay thế instance, nhưng sẽ cố tạo instance mới trước khi xóa instance cũ. Cách này có thể giảm thời gian gián đoạn nhưng có thể cần đủ quota, địa chỉ IP hoặc khả năng chạy đồng thời hai phiên bản. Nếu tài nguyên có tên duy nhất hoặc không thể tồn tại song song, việc tạo trước có thể thất bại.

### 9.2. prevent_destroy

`prevent_destroy = true` chặn kế hoạch hủy resource khi khối resource vẫn còn trong cấu hình:

```hcl
resource "aws_instance" "critical" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    prevent_destroy = true
    replace_triggered_by = [terraform_data.bootstrap]
  }
}
```

Nếu trigger yêu cầu thay thế, Terraform cần hủy instance cũ. `prevent_destroy` sẽ ngăn thao tác đó và plan thất bại. Đây là hàng rào bảo vệ có chủ đích; cần xem xét chính sách và quy trình phê duyệt trước khi thay đổi cấu hình bảo vệ.

### 9.3. ignore_changes

`ignore_changes` yêu cầu Terraform bỏ qua một số thuộc tính trong quá trình lập kế hoạch cập nhật. Nếu một thuộc tính bị bỏ qua không tạo ra thay đổi được lập kế hoạch cho resource nguồn, nó không thể tạo ra hành động thay đổi để kích hoạt `replace_triggered_by` thông qua tham chiếu thuộc tính đó.

Không nên kết hợp các lifecycle rule mà không hiểu thứ tự đánh giá. Hãy chạy plan và xác nhận trigger có được nhận diện như mong muốn, đồng thời bảo đảm `ignore_changes` không vô tình che thay đổi cần kiểm soát.

## 10. Điều kiện và giới hạn cần nhớ

- `replace_triggered_by` được hỗ trợ từ Terraform 1.2.0. Cần đặt `required_version` phù hợp với phiên bản CLI mà dự án sử dụng.
- Chỉ tham chiếu managed resource hoặc thuộc tính của managed resource; không dùng trực tiếp data source, biến, local hoặc biểu thức thuần.
- Khi trigger dựa trên giá trị thuần, dùng `terraform_data` (Terraform 1.4+) để biến thay đổi đó thành một hành động resource có thể theo dõi.
- Trigger phản ứng với thay đổi được lập kế hoạch của resource tham chiếu; nó không phải một hệ thống giám sát liên tục những thay đổi ngoài Terraform.
- Thay đổi ngoài Terraform có thể tạo drift. Terraform chỉ đánh giá trigger khi chạy plan/apply và provider có thể đọc được trạng thái liên quan.
- Replacement có thể kéo theo xóa tài nguyên cũ, tạo tài nguyên mới, thay đổi địa chỉ hoặc phát sinh chi phí. Cần kiểm tra dữ liệu và các tài nguyên phụ thuộc.
- Không dùng trigger chỉ để sắp xếp thứ tự; dùng tham chiếu dữ liệu hoặc `depends_on` khi mục tiêu chỉ là thứ tự thao tác.

## 11. Đọc kế hoạch replacement

Sau khi khai báo trigger, chạy:

```bash
terraform fmt -check
terraform init
terraform validate
terraform plan -out=tfplan
terraform show tfplan
```

Trong kết quả plan, chú ý các dấu hiệu:

- `~` thường biểu thị cập nhật tại chỗ.
- `-/+` biểu thị hủy rồi tạo lại.
- `+/-` biểu thị tạo trước rồi hủy sau khi `create_before_destroy` được áp dụng.
- Thông báo `must be replaced` hoặc ghi chú replacement cho biết resource cần được tạo lại.

Khi trigger thay đổi, kiểm tra cả resource nguồn và resource bị kích hoạt. Xác nhận resource nguồn có đúng thay đổi dự kiến, resource phụ thuộc bị thay thế đúng phạm vi, các tài nguyên không liên quan không bị ảnh hưởng và thứ tự create/destroy phù hợp.

Không apply nếu plan cho thấy replacement ngoài dự kiến. Kiểm tra giá trị trigger, địa chỉ resource, cấu hình `for_each`/`count`, các lifecycle rule và state đang chọn. Tệp saved plan có thể chứa thông tin nhạy cảm; bảo vệ nó như một artifact triển khai.

## 12. Ví dụ thực hành: thay thế instance theo revision bootstrap

Giả sử một nhóm vận hành muốn mọi thay đổi của script bootstrap đều tạo một máy ảo mới, để máy luôn khởi động từ trạng thái sạch. Khai báo revision hoặc hash của script làm trigger:

```hcl
variable "ami_id" {
  type = string
}

variable "instance_type" {
  type    = string
  default = "t3.small"
}

locals {
  bootstrap_hash = filesha256("${path.module}/bootstrap.sh")
}

resource "terraform_data" "bootstrap" {
  input = local.bootstrap_hash

  triggers_replace = [
    local.bootstrap_hash
  ]
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [terraform_data.bootstrap]
  }
}
```

Thực hiện thử nghiệm:

1. Chạy `terraform init`, `terraform validate` và `terraform plan`.
2. Apply trong một môi trường thực hành được phép để tạo state ban đầu.
3. Thay đổi nội dung `bootstrap.sh` rồi chạy `terraform plan`.
4. Quan sát `terraform_data.bootstrap` được thay thế và `aws_instance.app` được đánh dấu thay thế theo trigger.
5. Thử thay đổi một tệp không liên quan; nếu hash không đổi, trigger không nên yêu cầu replacement.
6. Kiểm tra kế hoạch, đánh giá gián đoạn và chi phí trước khi apply.

Ví dụ này minh họa việc biến thay đổi nội dung tệp thành một giá trị có thể theo dõi. Trong môi trường thật, cần cân nhắc việc lưu dữ liệu trên instance, IP, DNS, health check và khả năng chạy song song trước khi áp dụng chiến lược thay thế.

## 13. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Terraform báo tham chiếu không hợp lệ trong `replace_triggered_by` | Dùng biến, local hoặc data source trực tiếp | Dùng managed resource hoặc `terraform_data` để theo dõi giá trị thuần |
| Resource bị thay thế quá thường xuyên | Trigger thay đổi mỗi lần plan, ví dụ timestamp hoặc giá trị ngẫu nhiên | Chọn revision/hash ổn định và chỉ đổi khi có thay đổi cần replacement |
| Một thay đổi nhỏ làm nhiều resource bị thay thế | Tham chiếu toàn bộ resource nguồn hoặc khai báo trigger quá rộng | Chỉ tham chiếu thuộc tính thực sự liên quan |
| Trigger không kích hoạt | Resource nguồn không có thay đổi được lập kế hoạch hoặc tham chiếu sai instance | Kiểm tra plan, địa chỉ và giá trị thuộc tính được tham chiếu |
| Plan thất bại dù trigger đã đổi | Resource phụ thuộc có `prevent_destroy = true` | Xem xét chính sách bảo vệ và quy trình thay đổi có phê duyệt |
| Data source không thể dùng làm trigger | Data source không có planned action như managed resource | Dùng resource quản lý hoặc `terraform_data` nếu cần theo dõi giá trị |
| Replacement gây gián đoạn ngoài dự kiến | Chưa xem xét `create_before_destroy`, dữ liệu hoặc phụ thuộc | Đọc plan, đánh giá khả năng tồn tại song song và chuẩn bị khôi phục |

## 14. Nguyên tắc sử dụng an toàn

- Chỉ khai báo `replace_triggered_by` khi có lý do vận hành rõ ràng để tạo lại resource.
- Chọn tham chiếu thuộc tính hẹp nếu chỉ một phần thay đổi có ý nghĩa.
- Dùng `terraform_data.triggers_replace` để theo dõi biến, hash hoặc giá trị thuần.
- Tránh trigger dựa trên timestamp hoặc dữ liệu thay đổi liên tục.
- Dùng `for_each` và khóa ổn định khi ghép trigger theo từng đối tượng; tránh nhầm lẫn do chỉ số list thay đổi.
- Xem xét tác động của `create_before_destroy`, `prevent_destroy` và `ignore_changes`.
- Luôn đọc `terraform plan` và xác nhận phạm vi replacement trước khi apply.
- Bảo vệ state và saved plan vì chúng có thể chứa dữ liệu nhạy cảm.

## 15. Kết luận

`replace_triggered_by` cho phép Terraform thay thế một resource khi resource được tham chiếu hoặc thuộc tính được chọn có thay đổi được lập kế hoạch. Tham chiếu toàn bộ resource tạo trigger rộng; tham chiếu thuộc tính giúp giới hạn điều kiện thay thế. Cơ chế này phù hợp khi vòng đời của một resource phụ thuộc vào thay đổi của resource khác.

Khi điều kiện xuất phát từ biến hoặc giá trị thuần, dùng `terraform_data` với `triggers_replace` để tạo một resource trigger có thể theo dõi. Hãy phân biệt replacement với phụ thuộc thứ tự, hiểu tương tác với các lifecycle rule khác và kiểm tra kỹ plan trước khi apply. Dùng đúng phạm vi giúp quá trình thay thế có chủ đích, giảm gián đoạn và giữ hạ tầng dễ dự đoán hơn.
