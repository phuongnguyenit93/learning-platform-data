# Phân biệt ignore_changes với cơ chế phát hiện drift

`ignore_changes` và phát hiện drift giải quyết hai vấn đề khác nhau trong Terraform. `ignore_changes` là quy tắc ở cấp resource để Terraform bỏ qua một số khác biệt thuộc tính khi lập kế hoạch cập nhật. Phát hiện drift là quá trình so sánh cấu hình và state với trạng thái thực tế mà provider đọc được trên nền tảng.

Khi một hệ thống bên ngoài được giao quản lý một thuộc tính, `ignore_changes` có thể ngăn Terraform liên tục ghi đè giá trị đó. Tuy nhiên, nó không phải công cụ phát hiện drift, không ngăn provider refresh và cũng không tạo ra cơ chế kiểm kê toàn bộ hạ tầng. Muốn quản lý thay đổi ngoài Terraform, nhóm cần xác định owner của từng thuộc tính, chọn chế độ plan phù hợp và có quy trình xử lý sai lệch.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích drift là gì và vì sao Terraform cần refresh trạng thái từ provider.
- Mô tả chính xác `lifecycle.ignore_changes` tác động đến quá trình lập kế hoạch như thế nào.
- Phân biệt bỏ qua thay đổi thuộc tính với phát hiện và đồng bộ drift.
- Sử dụng `terraform plan`, `terraform plan -refresh-only` và `terraform apply -refresh-only` đúng mục đích.
- Nhận biết giới hạn của drift detection đối với resource chưa nằm trong state.
- Chọn thuộc tính phù hợp để ignore khi có hệ thống bên ngoài được giao quyền quản lý.
- Phân biệt drift cần chấp nhận, drift cần khôi phục và drift cần điều tra.
- Thiết kế quy trình CI định kỳ phát hiện drift và thông báo an toàn.
- Tránh dùng `ignore_changes` để che lỗi cấu hình hoặc thay thế kiểm soát bảo mật.

## 2. Drift trong Terraform là gì?

### 2.1. Ba nguồn thông tin Terraform đối chiếu

Khi lập kế hoạch, Terraform kết hợp:

1. **Configuration:** trạng thái mong muốn được khai báo trong các file `.tf` và input variables.
2. **State:** binding và thuộc tính gần nhất Terraform đã ghi nhận cho các resource instance.
3. **Remote object:** trạng thái thực tế mà provider đọc được từ cloud API hoặc dịch vụ đích.

Drift xuất hiện khi trạng thái thực tế khác với trạng thái mà Terraform dự kiến dựa trên cấu hình và state, thường do thay đổi ngoài một lần apply Terraform.

Ví dụ, HCL khai báo security group chỉ cho phép HTTPS, nhưng một người dùng thêm rule mở cổng SSH trực tiếp trên cloud console. Khi provider refresh, Terraform có thể phát hiện rule thực tế khác cấu hình và plan đề xuất loại bỏ rule ngoài dự kiến.

### 2.2. Drift có thể đến từ đâu?

- Người vận hành sửa tài nguyên trực tiếp trên cloud console hoặc CLI.
- Một pipeline khác hoặc công cụ IaC khác thay đổi cùng đối tượng.
- Autoscaling controller điều chỉnh capacity theo tải.
- Kubernetes operator hoặc hệ thống tự động cập nhật một số thuộc tính.
- Dịch vụ nền tảng chuẩn hóa hoặc thay đổi thuộc tính qua API.
- Thay đổi khẩn cấp được thực hiện ngoài quy trình Terraform.

Không phải mọi thay đổi ngoài Terraform đều là sai. Có thay đổi được chủ động giao cho một controller hoặc nhóm khác quản lý; cũng có thay đổi ngoài ý muốn cần được điều tra và khôi phục.

### 2.3. Terraform phát hiện drift trong phạm vi nào?

Terraform chủ yếu refresh những resource instance đã được ghi nhận trong state hiện tại và có thể đọc qua provider. Nó không tự động quét toàn bộ tài khoản cloud để tìm mọi tài nguyên chưa được quản lý.

Một resource được tạo thủ công nhưng chưa import vào state sẽ không tự xuất hiện trong plan của root module chỉ vì nó tồn tại trên cloud. Muốn phát hiện tài nguyên ngoài state, cần inventory, cloud asset discovery, policy scanner hoặc quy trình import/adoption riêng.

Khả năng phát hiện còn phụ thuộc provider có đọc được thuộc tính hay không, quyền API được cấp, schema của resource và cách dịch vụ trả dữ liệu.

## 3. `lifecycle.ignore_changes` là gì?

### 3.1. Quy tắc bỏ qua một số thuộc tính khi update

`ignore_changes` là lifecycle meta-argument được khai báo bên trong resource block. Nó yêu cầu Terraform bỏ qua thay đổi ở các thuộc tính được chỉ định khi lập kế hoạch cập nhật resource.

```hcl
variable "ami_id" {
  type = string
}

variable "instance_type" {
  type = string
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name          = "orders-api"
    Owner         = "platform-team"
    LastScannedAt = "not-scanned"
  }

  lifecycle {
    ignore_changes = [
      tags["LastScannedAt"],
    ]
  }
}
```

Ví dụ này cho phép hệ thống quét bảo mật cập nhật tag `LastScannedAt` mà Terraform không cố ghi lại giá trị cũ trong các lần update tiếp theo. Các thuộc tính khác như `instance_type` hoặc tag `Owner` vẫn được Terraform quản lý bình thường.

### 3.2. Ignore không có nghĩa là thuộc tính không được dùng khi tạo

Các giá trị trong cấu hình vẫn được dùng khi Terraform tạo resource lần đầu. `ignore_changes` chủ yếu điều chỉnh cách Terraform xử lý khác biệt trong các lần cập nhật sau đó.

Ví dụ, nếu `desired_capacity` được khai báo là `2` và resource được tạo mới, Terraform dùng giá trị đó. Sau khi autoscaling controller tăng capacity lên `5`, `ignore_changes = [desired_capacity]` có thể ngăn Terraform hạ nó về `2` trong một update plan.

### 3.3. Ignore không tắt refresh

`ignore_changes` không yêu cầu provider ngừng đọc resource và không tắt refresh. Terraform vẫn cần đọc trạng thái từ xa để làm việc với state và các thuộc tính khác.

Điểm khác biệt nằm ở bước xử lý diff: với thuộc tính được ignore, Terraform không đề xuất điều chỉnh nó về giá trị trong cấu hình theo cách thông thường. Vì vậy, một normal plan có thể không hiển thị hành động sửa thuộc tính đó dù remote value đã khác HCL.

Khi cần kiểm toán giá trị thực tế của thuộc tính đang ignore, không nên kết luận “không có drift” chỉ từ normal plan. Hãy xem refresh-only plan, state sau khi refresh, dữ liệu provider/API và audit log phù hợp.

### 3.4. Ignore không thay đổi quyền sở hữu hạ tầng

`ignore_changes` không cấp quyền cho controller bên ngoài, không kiểm tra danh tính người thay đổi và không ghi lại lý do thay đổi. Nhóm cần xác định rõ hệ thống nào được phép cập nhật thuộc tính đó và ai chịu trách nhiệm kiểm soát.

Nếu không có owner bên ngoài được xác định, ignore một thuộc tính có thể khiến thay đổi sai tồn tại lâu hơn mà không được cảnh báo.

## 4. Cú pháp ignore_changes

### 4.1. Ignore một thuộc tính

```hcl
lifecycle {
  ignore_changes = [desired_capacity]
}
```

Phù hợp khi một controller được giao quản lý capacity nhưng Terraform vẫn quản lý các thuộc tính khác của resource.

### 4.2. Ignore một phần thuộc tính dạng map

```hcl
lifecycle {
  ignore_changes = [
    tags["LastScannedAt"],
    tags["ExternalTicket"],
  ]
}
```

Khai báo theo key giúp giới hạn phạm vi bỏ qua. Cú pháp và khả năng cập nhật từng phần tử phụ thuộc cấu trúc thuộc tính của resource/provider; hãy xác nhận đường dẫn thuộc tính hợp lệ trong schema.

### 4.3. Ignore toàn bộ một thuộc tính

```hcl
lifecycle {
  ignore_changes = [tags]
}
```

Khai báo này rộng hơn ignore một key cụ thể: các thay đổi trong map `tags` đều bị bỏ qua khi lập kế hoạch update. Nếu Terraform còn cần quản lý các tag khác, dùng đường dẫn cụ thể để tránh bỏ qua ngoài ý muốn.

### 4.4. `ignore_changes = all`

```hcl
lifecycle {
  ignore_changes = all
}
```

`all` yêu cầu Terraform bỏ qua mọi thay đổi thuộc tính khi update resource. Terraform vẫn có thể tạo hoặc destroy resource theo cấu hình và state, nhưng sẽ không đề xuất update thuộc tính của resource đó.

Đây là lựa chọn rất rộng và thường làm suy yếu mục đích quản lý cấu hình bằng Terraform. Chỉ dùng khi có lý do đặc biệt, owner bên ngoài rõ ràng và quy trình kiểm soát riêng.

### 4.5. Ignore chỉ áp dụng trong resource có lifecycle

`ignore_changes` là lifecycle meta-argument của managed resource. Nó không phải cờ toàn cục, không áp dụng trực tiếp cho data source và không thay thế validation, policy hoặc quyền IAM.

## 5. Ví dụ: autoscaling controller quản lý desired capacity

### 5.1. Vấn đề nếu không ignore

Giả sử Terraform tạo Auto Scaling Group với capacity ban đầu là `2`. Autoscaling policy tăng số instance lên `5` khi tải cao. Nếu HCL vẫn khai báo `desired_capacity = 2` và Terraform tiếp tục quản lý thuộc tính đó, normal plan có thể đề xuất hạ capacity về `2`.

Điều này tạo ra cuộc tranh chấp giữa Terraform và autoscaling controller: một bên điều chỉnh theo cấu hình, bên kia điều chỉnh theo tải thực tế.

### 5.2. Giao ownership của một thuộc tính cho controller

```hcl
resource "aws_autoscaling_group" "application" {
  name                = "orders-api"
  min_size            = 2
  max_size            = 10
  desired_capacity    = 2
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

Trong mô hình này:

- Terraform quản lý tên nhóm, min/max size, subnet và các thuộc tính khác.
- Autoscaling controller được giao quyền điều chỉnh desired capacity.
- Giá trị `2` vẫn được dùng khi tạo resource lần đầu.
- Sau khi controller thay đổi capacity, Terraform không cố ép nó về `2` trong normal update plan.

Trước khi áp dụng, cần xác nhận controller thật sự quản lý capacity và policy của nó không vượt qua giới hạn an toàn. Nếu nhóm muốn Terraform kiểm soát capacity trở lại, cần bỏ ignore theo kế hoạch và review plan trước khi apply.

## 6. Ví dụ: controller cập nhật một số tag

### 6.1. Chỉ bỏ qua tag được giao cho hệ thống ngoài

```hcl
variable "application_name" {
  type = string
}

variable "owner" {
  type = string
}

variable "ami_id" {
  type = string
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Name          = var.application_name
    Owner         = var.owner
    LastScannedAt = "not-scanned"
  }

  lifecycle {
    ignore_changes = [
      tags["LastScannedAt"],
    ]
  }
}
```

Hệ thống scan có thể cập nhật `LastScannedAt`; Terraform tiếp tục quản lý `Name` và `Owner`. Nếu dùng `ignore_changes = [tags]`, Terraform sẽ bỏ qua thay đổi của cả map, kể cả các tag mà nhóm muốn quản lý.

### 6.2. Quy định ownership theo từng key

Với tags dùng chung, nên lập bảng ai quản lý từng key:

| Tag key | Owner | Cách xử lý trong Terraform |
|---|---|---|
| `Name` | Platform team | Terraform quản lý |
| `Owner` | Platform team | Terraform quản lý |
| `CostCenter` | Finance/platform | Terraform quản lý theo input đã duyệt |
| `LastScannedAt` | Security scanner | Có thể ignore key này |
| `PatchWindow` | Operations controller | Chỉ ignore nếu controller được giao quyền rõ ràng |

Không ignore một key chỉ vì nó thường xuyên thay đổi. Trước hết xác định nguồn thay đổi có hợp lệ và có audit trail hay không.

## 7. Cơ chế phát hiện drift bằng Terraform plan

### 7.1. Normal plan mặc định refresh state

```bash
terraform plan
```

Normal plan mặc định refresh các resource đã được quản lý trước khi so sánh với cấu hình. Terraform dùng dữ liệu provider đọc được để tính hành động cần thiết nhằm đưa hệ thống về trạng thái mong muốn.

Nếu có drift ở thuộc tính Terraform quản lý, plan có thể hiển thị update hoặc replacement. Ví dụ một security group rule bị mở rộng ngoài Terraform có thể được plan đề xuất thu hẹp lại theo HCL.

### 7.2. Normal plan với saved plan

```bash
terraform plan -out=review.tfplan
terraform show review.tfplan
```

Saved plan giúp reviewer xem lại kế hoạch cụ thể trước khi apply. Plan file có thể chứa dữ liệu nhạy cảm; lưu trong artifact có giới hạn quyền truy cập và thời gian lưu, không commit vào Git hoặc đính kèm công khai.

### 7.3. `-refresh=false` không phù hợp cho drift detection

```bash
terraform plan -refresh=false
```

Tùy chọn này bỏ qua bước refresh từ provider. Plan dựa trên state hiện có và có thể không nhận ra thay đổi ngoài Terraform kể từ lần state được cập nhật gần nhất.

Không dùng `-refresh=false` trong job định kỳ phát hiện drift. Nó có thể hữu ích trong một số tình huống chẩn đoán hoặc giảm truy vấn API có chủ đích, nhưng kết quả không đại diện cho trạng thái remote mới nhất.

## 8. Refresh-only mode để xem thay đổi remote

### 8.1. Tạo refresh-only plan

```bash
terraform plan -refresh-only
```

Refresh-only mode tập trung vào việc cập nhật state theo trạng thái thực tế mà provider đọc được. Plan mô tả các thay đổi state dự kiến, không đề xuất chỉnh sửa tài nguyên remote để khớp HCL.

Chế độ này hữu ích khi nhóm muốn xem drift đã xảy ra và quyết định có chấp nhận trạng thái remote mới làm baseline state hay không.

### 8.2. Refresh-only plan không sửa cloud resource

`terraform plan -refresh-only` chỉ lập kế hoạch. Nó không tự thay đổi hạ tầng và cũng không tự ghi state mới lên backend.

Đọc plan trước khi chấp thuận. Một thay đổi remote có thể là hotfix hợp lệ, nhưng cũng có thể là mở rộng quyền truy cập hoặc xóa thuộc tính bảo vệ.

### 8.3. Áp dụng refresh-only để cập nhật state

```bash
terraform apply -refresh-only
```

Khi được phê duyệt, lệnh này ghi nhận trạng thái remote đã refresh vào state mà không thay đổi resource trên nền tảng. Nó cập nhật baseline mà Terraform sẽ dùng cho các lần plan tiếp theo.

Không dùng refresh-only apply chỉ để làm biến mất diff. Trước hết phải phân loại drift và quyết định có chấp nhận thay đổi ngoài Terraform hay không.

### 8.4. Sau khi refresh state

```bash
terraform state show aws_instance.application
terraform plan
```

`state show` giúp kiểm tra các thuộc tính đã được ghi nhận. Normal plan tiếp theo cho biết cấu hình hiện tại còn khác state/remote ở những điểm Terraform đang quản lý hay không.

Nếu cấu hình HCL vẫn khai báo một giá trị khác với remote, normal plan có thể đề xuất đưa tài nguyên về HCL. Nếu thuộc tính đang được ignore, normal plan có thể tiếp tục bỏ qua diff đó theo lifecycle rule.

### 8.5. Phân biệt refresh-only với apply thông thường

| Lệnh | Mục đích | Có sửa remote resource? | Có ghi state khi apply? |
|---|---|---|---|
| `terraform plan` | Tính thay đổi để khớp HCL | Không trong bước plan | Không |
| `terraform apply` | Thực hiện kế hoạch thay đổi hạ tầng | Có thể có | Có |
| `terraform plan -refresh-only` | Xem thay đổi remote sẽ cập nhật vào state | Không | Không, vì chỉ plan |
| `terraform apply -refresh-only` | Chấp nhận refresh và cập nhật state | Không | Có |

## 9. Mối quan hệ giữa ignore_changes và drift detection

### 9.1. Hai cơ chế giải quyết hai mục tiêu khác nhau

| Cơ chế | Mục tiêu | Kết quả chính |
|---|---|---|
| `ignore_changes` | Không để Terraform ghi đè các thuộc tính được giao cho owner khác | Bỏ qua một số diff khi lập kế hoạch update |
| Normal `terraform plan` | Tính hành động để đưa resource về cấu hình | Có thể đề xuất sửa drift ở thuộc tính Terraform quản lý |
| `terraform plan -refresh-only` | Quan sát thay đổi remote và tác động lên state | Đề xuất cập nhật state theo remote |
| Cloud audit/inventory | Theo dõi hoạt động và tài nguyên trong phạm vi nền tảng | Có thể phát hiện cả thay đổi hoặc resource ngoài Terraform |

`ignore_changes` không thay thế drift detection. Drift detection cũng không tự quyết định thuộc tính nào nên được Terraform hay controller khác sở hữu.

### 9.2. Thuộc tính bị ignore có thể không xuất hiện như update trong normal plan

Giả sử `desired_capacity` được ignore và controller thay đổi từ `2` lên `5`. Normal plan có thể không đề xuất hạ về `2`, vì Terraform đã được cấu hình bỏ qua thuộc tính đó.

Điều này là hành vi được yêu cầu, không phải bằng chứng remote value vẫn bằng `2`. Khi cần audit capacity thực tế, xem thông tin provider/API, refresh-only plan/state và metric của autoscaling controller.

### 9.3. Không dùng refresh-only như cơ chế tự chấp thuận mọi drift

Refresh-only apply cập nhật baseline state theo remote. Nếu thay đổi ngoài Terraform là trái phép hoặc sai cấu hình, chấp nhận nó vào state có thể khiến Terraform ngừng đề xuất khôi phục về giá trị cũ trong một số trường hợp.

Trước khi apply refresh-only, xác định ai thay đổi, thay đổi có được duyệt không, thuộc tính nào bị ảnh hưởng và HCL có cần cập nhật hay không.

### 9.4. Ignore không làm mất trách nhiệm audit

Khi dùng ignore, nhóm vẫn cần biết controller đã thay đổi thuộc tính nào, vào thời điểm nào và có nằm trong giới hạn cho phép không. Có thể dùng audit logs, metrics, policy engine hoặc inventory report để quan sát những giá trị mà normal plan không đưa thành update.

## 10. Quy trình phân loại và xử lý drift

### 10.1. Phân loại theo quyền sở hữu

| Loại drift | Ví dụ | Hướng xử lý |
|---|---|---|
| Thay đổi hợp lệ do owner ngoài quản lý | Autoscaler tăng desired capacity | Xác nhận owner, giữ ignore có phạm vi hẹp và audit giá trị |
| Thay đổi hợp lệ cần Terraform tiếp nhận | Nhóm vận hành thay đổi retention đã được phê duyệt | Cập nhật HCL/input, review plan rồi triển khai theo quy trình |
| Thay đổi ngoài ý muốn | Security group mở cổng trái policy | Điều tra, sửa HCL nếu cần và apply để khôi phục |
| Thay đổi chưa rõ nguồn | Tag hoặc IAM policy đổi không có ticket | Giữ nguyên hiện trạng, kiểm tra audit log và owner trước khi đồng bộ |
| Resource không có trong state | Một VM được tạo thủ công | Đánh giá inventory, import hoặc decommission theo ownership |

### 10.2. Nếu cấu hình Terraform vẫn là nguồn chuẩn

Khi remote value thay đổi ngoài ý muốn, normal plan thường đề xuất đưa resource về cấu hình HCL. Review hành động, đánh giá tác động rồi apply theo phê duyệt.

Không chạy apply tự động cho mọi drift nếu thay đổi có thể xóa dữ liệu, thay network route, mở rộng IAM hoặc gây downtime.

### 10.3. Nếu thay đổi ngoài Terraform là hợp lệ

Nếu nhóm quyết định giữ remote value mới, có thể cập nhật HCL để phản ánh giá trị đó rồi review plan. Khi mục tiêu là ghi nhận remote state mới mà chưa muốn thay đổi resource, refresh-only plan/apply có thể là một phần của quy trình chấp nhận drift.

Không dùng `ignore_changes` như cách nhanh nhất để chấp nhận một thay đổi chưa rõ owner. Nếu Terraform vẫn là owner của thuộc tính, cập nhật cấu hình thường giữ được source of truth rõ ràng hơn.

### 10.4. Nếu controller ngoài được giao quyền

Khai báo ignore chính xác thuộc tính do controller quản lý, ghi rõ tên controller và trách nhiệm của nó trong README/runbook. Giữ Terraform quản lý các thuộc tính còn lại.

Theo dõi controller bằng metric, event hoặc audit log. Khi controller ngừng hoạt động hoặc quyền ownership thay đổi, rà soát và bỏ ignore theo một pull request có plan review.

### 10.5. Nếu thay đổi là sự cố bảo mật

Drift liên quan IAM, network exposure, encryption, public access hoặc logging có thể là dấu hiệu sự cố. Thực hiện quy trình incident response và thu thập audit evidence trước khi thay đổi lại tài nguyên.

Không refresh-only apply hoặc thêm ignore chỉ để làm sạch plan trong khi chưa xác định được nguyên nhân.

## 11. Thiết kế ignore_changes có trách nhiệm

### 11.1. Ghi rõ owner và lý do

Mỗi ignore rule nên có thể trả lời:

- Hệ thống hoặc nhóm nào được phép thay đổi thuộc tính?
- Vì sao Terraform không nên ghi đè giá trị đó?
- Controller có giới hạn và audit log nào?
- Nhóm nào chịu trách nhiệm kiểm tra giá trị thực tế?
- Khi nào cần bỏ ignore và chuyển ownership về Terraform?

Có thể ghi chú ngay trong HCL:

```hcl
lifecycle {
  # Capacity được Application Auto Scaling điều chỉnh theo metric.
  # Terraform vẫn quản lý min_size và max_size.
  ignore_changes = [desired_capacity]
}
```

### 11.2. Giữ phạm vi ignore nhỏ nhất

Ưu tiên ignore một thuộc tính hoặc một key cụ thể thay vì toàn bộ map hay `all`. Phạm vi càng rộng thì càng nhiều thay đổi có thể bị ẩn khỏi normal plan.

Ví dụ, nếu security scanner chỉ thay `LastScannedAt`, đừng ignore toàn bộ `tags`. Nếu autoscaler chỉ thay desired capacity, vẫn giữ Terraform quản lý min/max size và các thuộc tính khác.

### 11.3. Không ignore thuộc tính quan trọng chỉ để tránh diff

Không thêm ignore cho các thuộc tính như IAM policy, security group ingress, encryption, public access, backup retention hoặc deletion protection chỉ vì chúng thường xuyên tạo plan diff.

Với thuộc tính quan trọng, xác định nguyên nhân drift và owner. Ignore có thể khiến thay đổi trái phép hoặc suy giảm bảo mật không được sửa trong normal plan.

### 11.4. Không xem ignore là cơ chế đồng bộ

`ignore_changes` không đẩy giá trị Terraform sang controller và cũng không đồng bộ controller về Terraform. Nó chỉ thay đổi cách Terraform xử lý các diff được chỉ định.

Nếu hai hệ thống cùng ghi một thuộc tính mà không có ownership rõ, sẽ có nguy cơ ghi đè lẫn nhau hoặc tạo trạng thái khó dự đoán.

## 12. Drift detection định kỳ trong CI

### 12.1. Scheduled normal plan

Một job định kỳ có thể chạy normal plan để phát hiện những thay đổi Terraform cần sửa theo HCL:

```bash
terraform init -lockfile=readonly
terraform plan -detailed-exitcode
```

Với `-detailed-exitcode`, kết quả thường là:

| Exit code | Ý nghĩa |
|---|---|
| `0` | Plan thành công và không có thay đổi được đề xuất |
| `1` | Lỗi khi tạo plan |
| `2` | Plan thành công và có thay đổi được đề xuất |

Exit code `2` cần được xử lý theo policy của pipeline, không nhất thiết là job lỗi kỹ thuật. CI có thể gửi thông báo cho owner và lưu plan artifact an toàn.

### 12.2. Scheduled refresh-only plan

Để audit thay đổi remote được provider đọc và tác động dự kiến lên state, có thể chạy:

```bash
terraform init -lockfile=readonly
terraform plan -refresh-only -detailed-exitcode
```

Job này chỉ tạo plan. Không tự động apply refresh-only hoặc normal plan trừ khi tổ chức có quy trình chấp thuận rõ ràng cho từng loại drift.

### 12.3. Quyền của CI

Job drift detection cần quyền đọc state và đọc resource từ provider. Không cấp quyền ghi cloud API nếu job chỉ lập plan và không cần apply.

Backend có thể cần quyền tạo/giải phóng lock hoặc đọc metadata theo cơ chế riêng. Cấp quyền tối thiểu theo root module/workspace và không dùng một credential toàn quyền cho mọi môi trường.

### 12.4. Bảo vệ plan và log

Plan file, `terraform show -json` và state output có thể chứa giá trị nhạy cảm. CI cần:

- Hạn chế người được tải artifact.
- Giới hạn thời gian lưu.
- Không in secret hoặc toàn bộ state vào log.
- Không commit plan/state vào repository.
- Gắn artifact với commit, root module, backend/workspace và thời điểm tạo.
- Tạo plan mới nếu state hoặc cấu hình thay đổi trước khi apply.

### 12.5. Không tự động sửa mọi drift

Phát hiện drift và remediation là hai bước riêng. Một job có thể phát hiện plan khác rỗng rồi tạo ticket hoặc thông báo owner. Người chịu trách nhiệm cần phân loại trước khi quyết định sửa HCL, apply, refresh-only apply hoặc điều tra incident.

## 13. Những giới hạn và bẫy thường gặp

| Hiểu nhầm hoặc lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Nghĩ ignore_changes phát hiện drift | Normal plan có thể bỏ qua update ở thuộc tính được ignore | Dùng refresh-only và nguồn audit/provider để kiểm tra |
| Nghĩ ignore_changes ngăn provider refresh | Bỏ qua khả năng quan sát trạng thái remote | Phân biệt refresh với xử lý diff |
| Dùng `ignore_changes = all` cho tiện | Terraform không còn đề xuất update thuộc tính resource | Chỉ dùng khi có mô hình ownership đặc biệt và guardrail riêng |
| Ignore toàn bộ tags | Bỏ qua cả tag Terraform cần quản lý | Ignore từng key được giao cho controller |
| Dùng `-refresh=false` trong drift job | Không đọc thay đổi remote mới | Bật refresh mặc định hoặc dùng refresh-only |
| Apply refresh-only không review | Chấp nhận thay đổi ngoài ý muốn vào state | Phân loại owner và tác động trước khi cập nhật state |
| Nghĩ plan quét toàn bộ cloud account | Bỏ sót resource chưa nằm trong state | Kết hợp inventory/discovery và quy trình import |
| Ignore IAM hoặc network diff chưa rõ nguyên nhân | Có thể che thay đổi trái phép | Điều tra audit logs và policy trước khi quyết định |
| Dùng sensitive để bảo vệ state | Giá trị vẫn có thể nằm trong state/plan | Bảo vệ backend, artifact và quyền truy cập |
| Cho rằng exit code 2 là lỗi plan | CI báo lỗi sai hoặc bỏ qua drift | Xử lý `-detailed-exitcode` theo từng mã |

## 14. Quy trình vận hành phát hiện và xử lý drift

1. Xác định đúng root module, backend và workspace.
2. Xác nhận provider identity và quyền đọc resource.
3. Chạy normal plan để xem thay đổi Terraform muốn thực hiện theo HCL.
4. Chạy refresh-only plan khi cần xem trạng thái remote và thay đổi state dự kiến.
5. Đối chiếu resource address, thuộc tính, remote ID và nguồn thay đổi.
6. Xác định owner của từng thuộc tính: Terraform, controller hay nhóm vận hành.
7. Phân loại drift là hợp lệ, cần adopt, cần revert, chưa rõ nguồn hoặc sự cố bảo mật.
8. Chọn remediation: cập nhật HCL, apply plan, refresh-only apply, ignore có phạm vi hẹp hoặc quy trình import/ownership.
9. Review plan mới và xác minh tác động trước khi ghi state hoặc thay đổi hạ tầng.
10. Cập nhật tài liệu ownership, audit trail và CI alert để tránh lặp lại.

## 15. Ví dụ tổng hợp: thuộc tính được controller quản lý và drift khác

Giả sử một Auto Scaling Group có desired capacity do autoscaler quản lý, còn min/max size do Terraform quản lý:

```hcl
variable "private_subnet_ids" {
  type = set(string)
}

resource "aws_autoscaling_group" "application" {
  name                = "orders-api"
  min_size            = 2
  max_size            = 10
  desired_capacity    = 2
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

Autoscaler tăng desired capacity lên `5`. Đây là thay đổi được giao cho controller; normal plan không nên hạ capacity về `2` chỉ vì HCL còn giá trị ban đầu. Nhóm vẫn cần theo dõi capacity thực tế qua metrics và refresh/audit.

Trong khi đó, một người dùng sửa `max_size` từ `10` xuống `50` trực tiếp trên cloud. Vì `max_size` không được ignore, normal plan có thể đề xuất đưa nó về `10`. Nhóm cần điều tra thay đổi và quyết định khôi phục hoặc cập nhật HCL nếu thay đổi được phê duyệt.

Ví dụ cho thấy cùng một resource có thể có thuộc tính được giao cho controller và thuộc tính vẫn do Terraform sở hữu. Quy tắc ignore cần phản ánh chính xác ranh giới đó.

## 16. Checklist review ignore_changes và drift process

- [ ] Đã xác định thuộc tính nào có thể thay đổi ngoài Terraform.
- [ ] Có owner cụ thể cho mỗi thuộc tính được ignore.
- [ ] Lý do ignore được ghi chú trong HCL hoặc tài liệu module.
- [ ] Ignore chỉ bao phủ thuộc tính/key cần thiết.
- [ ] Không dùng `all` nếu không có lý do và guardrail đặc biệt.
- [ ] Các thuộc tính bảo mật quan trọng vẫn được Terraform hoặc policy owner kiểm soát.
- [ ] Nhóm hiểu ignore không tắt refresh và không phải drift detector.
- [ ] Drift job dùng refresh, không dùng `-refresh=false`.
- [ ] Refresh-only plan được review trước khi apply.
- [ ] CI xử lý đúng exit code 0, 1 và 2.
- [ ] Plan/state artifact và log được bảo vệ.
- [ ] Drift được phân loại theo owner trước remediation.
- [ ] Resource ngoài state được phát hiện bằng inventory/discovery phù hợp.
- [ ] Có audit log hoặc metric cho controller bên ngoài.
- [ ] Có kế hoạch bỏ ignore khi ownership quay về Terraform.

## 17. Câu hỏi tự đánh giá

1. Drift là gì và Terraform đối chiếu những nguồn thông tin nào?
2. `ignore_changes` tác động ở giai đoạn nào của quá trình lập kế hoạch?
3. Vì sao giá trị trong ignore_changes vẫn được dùng khi tạo resource lần đầu?
4. Ignore một key của map khác gì ignore toàn bộ map?
5. `ignore_changes = all` có ngăn Terraform tạo hoặc destroy resource không?
6. Vì sao ignore_changes không phải cơ chế phát hiện drift?
7. Normal plan và refresh-only plan khác nhau như thế nào?
8. `terraform apply -refresh-only` thay đổi state hay remote resource?
9. Vì sao `-refresh=false` không phù hợp cho drift detection định kỳ?
10. Terraform có tự phát hiện resource chưa được import vào state không?
11. Khi nào nên chấp nhận drift, cập nhật HCL, khôi phục cấu hình hoặc dùng ignore?
12. Vì sao CI drift detection không nên tự động apply mọi thay đổi?

Người học sẵn sàng quản lý drift khi có thể phân biệt thuộc tính Terraform sở hữu với thuộc tính được giao cho controller, dùng normal/refresh-only plan đúng mục đích và xử lý từng sai lệch theo owner, mức độ rủi ro và bằng chứng vận hành.
