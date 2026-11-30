# Nhận diện rủi ro che khuất sai lệch khi bỏ qua quá nhiều thuộc tính

## Mục tiêu

Terraform dùng cấu hình để mô tả trạng thái mong muốn của tài nguyên. Khi trạng thái thực tế khác cấu hình, `terraform plan` thường cho biết thuộc tính nào bị thay đổi và Terraform định cập nhật, thay thế hay xóa tài nguyên. Tuy nhiên, `lifecycle.ignore_changes` có thể yêu cầu Terraform bỏ qua khác biệt ở một số thuộc tính khi lập kế hoạch cập nhật. Nếu phạm vi bỏ qua quá rộng, plan có thể không còn cho thấy những sai lệch mà nhóm cần phát hiện.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong bài này, bạn học cách giới hạn `ignore_changes` đúng thuộc tính, nhận diện rủi ro của `ignore_changes = all`, và thiết kế quy trình kiểm tra drift khi một phần trạng thái được công cụ khác điều khiển.

Sau khi hoàn thành, bạn có thể:

- Giải thích `lifecycle.ignore_changes` ảnh hưởng đến kế hoạch cập nhật như thế nào.
- Phân biệt bỏ qua một thuộc tính cụ thể, bỏ qua cả nhóm thuộc tính và bỏ qua toàn bộ thay đổi.
- Nhận diện những sai lệch có thể bị che khuất khi dùng `ignore_changes` quá rộng.
- Xác định trường hợp hợp lý để một công cụ bên ngoài quản lý một thuộc tính.
- Dùng `terraform plan -refresh-only` để xem các thay đổi bên ngoài ảnh hưởng đến state.
- Thiết kế phạm vi bỏ qua nhỏ, có chủ sở hữu, lý do và thời hạn xem xét.
- Review plan để xác nhận các thuộc tính Terraform vẫn chịu trách nhiệm được kiểm soát.

## `ignore_changes` thay đổi cách Terraform lập kế hoạch ra sao?

`ignore_changes` là một lifecycle meta-argument đặt trong khối `lifecycle` của resource. Nó chỉ định các thuộc tính mà Terraform không dùng để đề xuất cập nhật trong các lần plan sau khi resource đã được tạo. Terraform vẫn dùng giá trị trong cấu hình khi tạo resource lần đầu.

Ví dụ, một nhóm vận hành cho phép hệ thống autoscaling thay đổi số lượng instance mong muốn của Auto Scaling Group. Terraform vẫn tạo nhóm và quản lý các giới hạn dung lượng, nhưng không cố đưa `desired_capacity` về con số khai báo mỗi khi autoscaler điều chỉnh:

```hcl
resource "aws_autoscaling_group" "app" {
  name                = "orders-api"
  min_size            = 2
  max_size            = 8
  desired_capacity    = 3
  vpc_zone_identifier = var.private_subnet_ids

  launch_template {
    id      = aws_launch_template.app.id
    version = "$Latest"
  }

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

Trong ví dụ, Terraform khởi tạo `desired_capacity` bằng `3`. Sau đó, một cơ chế autoscaling có thể tăng hoặc giảm số instance dựa trên tải. Khi thuộc tính này nằm trong `ignore_changes`, Terraform không liên tục ghi đè số lượng do autoscaler điều chỉnh trong các lần cập nhật thông thường. Terraform vẫn quản lý `min_size`, `max_size`, launch template, subnet và vòng đời của Auto Scaling Group.

`ignore_changes` không ngăn công cụ khác thay đổi tài nguyên. Nó cũng không trao quyền sở hữu toàn bộ resource cho công cụ bên ngoài. Nó chỉ điều chỉnh cách Terraform xử lý các khác biệt ở thuộc tính được chỉ định trong quá trình lập kế hoạch cập nhật.

## Phân biệt phạm vi bỏ qua

Phạm vi `ignore_changes` quyết định Terraform còn kiểm tra được bao nhiêu phần cấu hình:

| Cách khai báo | Phạm vi | Rủi ro cần cân nhắc |
|---|---|---|
| `ignore_changes = [desired_capacity]` | Một thuộc tính cụ thể | Có thể bỏ qua thay đổi ngoài dự kiến của thuộc tính đó |
| `ignore_changes = [tags]` | Toàn bộ thuộc tính `tags` | Có thể che cả tag do Terraform cần duy trì như Owner, Environment hoặc ManagedBy |
| `ignore_changes = all` | Mọi thuộc tính có thể cập nhật | Hầu hết drift thuộc tính không còn tạo đề xuất cập nhật; plan mất nhiều tín hiệu kiểm soát |

Ví dụ, nếu một hệ thống kiểm kê chỉ thêm tag `LastScannedAt`, bỏ qua toàn bộ `tags` có thể che cả việc ai đó sửa `Environment` từ `prod` thành `dev` hoặc xóa tag `OwnerTeam`. Nếu provider và schema hỗ trợ quản lý phần tử map cụ thể, hãy cân nhắc giới hạn đường dẫn thuộc tính ở đúng phần tử được ủy quyền. Cú pháp và khả năng bỏ qua đường dẫn lồng nhau phụ thuộc schema của resource; hãy xác minh với tài liệu provider và `terraform validate` trước khi áp dụng.

Không nên dùng `ignore_changes = all` chỉ để làm cho plan hiển thị `No changes`. Kết quả ít thay đổi trong plan không chứng minh hạ tầng đúng; nó có thể chỉ cho thấy Terraform đã được cấu hình để không báo những khác biệt cần được review.

## Điều gì vẫn được Terraform quản lý?

Khi một thuộc tính nằm trong `ignore_changes`, Terraform vẫn quản lý resource như một đối tượng. Các hành vi sau vẫn cần được hiểu rõ:

- Khi tạo resource, Terraform vẫn dùng giá trị cấu hình của thuộc tính bị ignore.
- Khi cập nhật resource, Terraform bỏ qua khác biệt ở thuộc tính đã liệt kê.
- Các thuộc tính không bị ignore vẫn được so sánh và có thể tạo đề xuất thay đổi.
- Terraform vẫn quản lý việc tạo và xóa resource theo cấu hình và state.
- `ignore_changes` không xóa thuộc tính khỏi state và không ngăn provider đọc trạng thái thực tế.

Đặc biệt, `ignore_changes = all` không phải là `prevent_destroy`. Nó không cấm Terraform xóa resource nếu resource bị loại khỏi cấu hình hoặc một thao tác destroy được yêu cầu. Nếu cần ngăn xóa nhầm, hãy đánh giá `lifecycle.prevent_destroy` như một biện pháp riêng; hai lifecycle rule giải quyết hai mục tiêu khác nhau.

## Rủi ro khi bỏ qua quá nhiều thuộc tính

### Che khuất drift cấu hình

Giả sử Terraform quản lý một database instance với thuộc tính `instance_class`, `storage_encrypted`, `backup_retention_period` và `maintenance_window`. Nếu dùng `ignore_changes = all`, một thay đổi ngoài ý muốn như tắt mã hóa lưu trữ hoặc giảm thời gian lưu backup có thể không tạo ra đề xuất sửa trong plan thông thường. Nhóm review có thể bỏ lỡ một sai lệch ảnh hưởng tới bảo mật, khả năng phục hồi hoặc chi phí.

### Che khuất thay đổi có tác động lớn

Một thuộc tính có thể ảnh hưởng đến tính sẵn sàng, kết nối mạng, quyền truy cập hoặc hiệu năng. Nếu thuộc tính đó nằm trong phạm vi bỏ qua, plan không còn là tín hiệu đầy đủ để phát hiện thay đổi. Người vận hành có thể tưởng rằng cấu hình vẫn được thực thi trong khi giá trị thực tế đã do một công cụ khác điều chỉnh.

### Làm mờ trách nhiệm giữa các công cụ

Nếu Terraform và một controller cùng có khả năng ghi vào một nhóm thuộc tính nhưng không có quy tắc rõ ràng, `ignore_changes` có thể biến xung đột thành sai lệch âm thầm. Khi xảy ra sự cố, nhóm khó xác định công cụ nào là nguồn sự thật và ai chịu trách nhiệm khôi phục giá trị.

### Khiến thay đổi cấu hình không có hiệu lực

Một kỹ sư có thể sửa thuộc tính trong HCL, chạy plan và không thấy thay đổi vì thuộc tính đó đang bị ignore. Người review không nhận ra cấu hình mới sẽ không được áp dụng. Nếu không ghi chú lý do, việc sửa HCL có thể tạo cảm giác sai rằng tài nguyên đã được cập nhật.

### Tạo cảm giác an toàn giả

Plan ít thay đổi không đồng nghĩa hệ thống ít drift. Khi phạm vi ignore lớn, Terraform có thể không báo nhiều sai lệch. Các kiểm soát khác như audit log, policy check, kiểm tra drift độc lập và giám sát runtime vẫn cần thiết.

## Chọn thuộc tính nào được phép thay đổi bên ngoài?

Trước khi thêm một thuộc tính vào `ignore_changes`, hãy xác định rõ:

1. **Công cụ ghi:** Công cụ hoặc controller nào được phép thay đổi thuộc tính?
2. **Lý do vận hành:** Vì sao giá trị phải được thay đổi ngoài Terraform? Ví dụ autoscaler điều chỉnh dung lượng theo tải.
3. **Phạm vi:** Chính xác thuộc tính nào cần được bỏ qua? Tránh bỏ qua cả object hoặc map nếu chỉ một trường được điều khiển bên ngoài.
4. **Giới hạn:** Giá trị có min/max, policy hoặc guardrail nào cần được kiểm tra độc lập?
5. **Quan sát:** Nhóm sẽ phát hiện thay đổi bất thường bằng metric, audit log hay một quy trình drift review nào?
6. **Thời hạn:** Khi nào cần xem xét lại quy tắc ignore và liệu quyền điều khiển bên ngoài còn cần thiết không?

Một quy tắc ignore tốt mô tả một ngoại lệ hẹp có chủ sở hữu. Nếu không thể trả lời ai được quyền ghi và cách phát hiện giá trị bất thường, chưa nên thêm thuộc tính vào danh sách bỏ qua.

## So sánh cấu hình, state và trạng thái thực tế

Để hiểu tác động của `ignore_changes`, cần phân biệt ba nguồn thông tin:

| Nguồn | Nội dung | Vai trò khi kiểm tra drift |
|---|---|---|
| Cấu hình HCL | Trạng thái mong muốn do nhóm khai báo | Cho biết Terraform dự kiến quản lý điều gì |
| Terraform state | Ánh xạ resource và các thuộc tính Terraform đã ghi nhận | Là dữ liệu theo dõi giữa các lần chạy |
| Trạng thái thực tế | Giá trị provider đọc được từ hệ thống đích | Cho biết tài nguyên đang ở trạng thái nào |

Trong một lần plan thông thường, Terraform refresh thông tin từ provider rồi so sánh với cấu hình và state. Với thuộc tính bị ignore, khác biệt vẫn có thể được provider đọc và state cập nhật trong quá trình refresh, nhưng Terraform không dùng khác biệt đó để đề xuất cập nhật thuộc tính theo cấu hình. Vì vậy, “không có đề xuất sửa” không có nghĩa “không có drift”.

Để kiểm tra riêng các thay đổi bên ngoài và cách chúng ảnh hưởng đến state, có thể dùng chế độ refresh-only:

```shell
terraform plan -refresh-only
```

Refresh-only plan cho biết Terraform sẽ cập nhật state như thế nào để phản ánh thông tin mới đọc từ provider mà không đề xuất thay đổi tài nguyên từ cấu hình. Sau khi review, `terraform apply -refresh-only` có thể ghi nhận các thay đổi quan sát được vào state. Lệnh này không khôi phục tài nguyên về cấu hình mong muốn và cũng không thay thế một quy trình xử lý drift.

Nếu cần đưa tài nguyên trở lại trạng thái mong muốn, hãy xem xét plan thông thường, xác định thuộc tính nào đang bị ignore và thống nhất công cụ có quyền ghi trước khi thay đổi rule. Không dùng `-refresh=false` như một cách xử lý drift; tùy chọn đó bỏ qua bước refresh và có thể khiến plan dựa trên state cũ.

## Ví dụ: autoscaler quản lý desired capacity

Một Auto Scaling Group có các giới hạn dung lượng do đội nền tảng quy định, nhưng autoscaler được phép thay đổi số lượng instance đang chạy:

```hcl
variable "min_capacity" {
  type    = number
  default = 2
}

variable "max_capacity" {
  type    = number
  default = 10
}

resource "aws_autoscaling_group" "api" {
  name                = "orders-api"
  min_size            = var.min_capacity
  max_size            = var.max_capacity
  desired_capacity    = 3
  vpc_zone_identifier = var.private_subnet_ids

  launch_template {
    id      = aws_launch_template.api.id
    version = "$Latest"
  }

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

Trong cách phân công này:

- Terraform sở hữu Auto Scaling Group, giới hạn min/max, subnet và launch template.
- Cơ chế autoscaling điều chỉnh `desired_capacity` theo metric và policy đã cấu hình.
- Nhóm nền tảng vẫn giám sát số instance thực tế và bảo đảm autoscaling policy nằm trong giới hạn được duyệt.
- Khi cần thay đổi min/max, nhóm sửa HCL và review plan như bình thường.

Nếu ai đó thay đổi `max_size` ngoài Terraform, thuộc tính này không bị ignore nên plan có thể đề xuất đưa nó về cấu hình. Nếu ai đó thay đổi `desired_capacity`, Terraform không đề xuất ghi đè giá trị đó trong plan cập nhật thông thường. Đây là hành vi có chủ đích, miễn là autoscaler thực sự là chủ thể được ủy quyền.

## Ví dụ: vì sao bỏ qua cả nhóm tags có thể nguy hiểm?

Giả sử một resource có các tag:

```hcl
tags = {
  Environment = "prod"
  OwnerTeam   = "platform"
  CostCenter  = "CC-204"
}
```

Một công cụ bảo mật chỉ cần thêm tag `LastScannedAt`. Nếu cấu hình dùng:

```hcl
lifecycle {
  ignore_changes = [tags]
}
```

Terraform có thể bỏ qua cả thay đổi ở `Environment`, `OwnerTeam` và `CostCenter`, mặc dù những tag đó vẫn thuộc trách nhiệm quản lý của Terraform. Khi một tag quan trọng bị xóa hoặc sửa sai, plan thông thường có thể không đề xuất khôi phục.

Hãy cân nhắc lại thiết kế tag: nếu provider hỗ trợ đường dẫn thuộc tính cụ thể, giới hạn ignore đúng phần tử ngoài được ủy quyền. Nếu không thể tách đường dẫn, hãy chọn một cơ chế phối hợp tag rõ ràng hơn, ví dụ dùng một nguồn cấu hình tag thống nhất hoặc tách metadata do từng công cụ sở hữu theo khả năng provider hỗ trợ. Đừng mặc định bỏ qua toàn bộ map chỉ để tránh xung đột một trường.

## Quy trình review trước khi chấp nhận ignore_changes

Khi review một thay đổi HCL có thêm hoặc mở rộng `ignore_changes`, thực hiện các bước sau:

1. Đọc resource và xác định thuộc tính được bỏ qua.
2. Tìm công cụ hoặc controller được phép cập nhật thuộc tính đó.
3. Kiểm tra quyền ghi của các pipeline và người vận hành để bảo đảm chỉ đúng chủ thể được ủy quyền.
4. Xác định cách giám sát giá trị thực tế và cảnh báo khi vượt giới hạn.
5. Chạy `terraform fmt` và `terraform validate` để kiểm tra cấu hình.
6. Chạy `terraform plan` và so sánh với plan trước đó; kiểm tra các thuộc tính còn được quản lý vẫn tạo diff khi cần.
7. Thử một thay đổi có kiểm soát ở môi trường không production để xác nhận hành vi ignore đúng như mong đợi.
8. Ghi lại lý do, người sở hữu thuộc tính và ngày xem xét lại.

Một thay đổi mở rộng từ `[desired_capacity]` thành `[all]` phải được coi là thay đổi lớn về kiểm soát, vì nó làm giảm đáng kể những sai lệch mà plan có thể phát hiện. Cần đánh giá tác động trên từng resource và môi trường trước khi chấp nhận.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Plan không sửa một thuộc tính đã đổi trong HCL | Thuộc tính nằm trong `ignore_changes` | Kiểm tra lifecycle block và xác định có cần giữ ngoại lệ đó không |
| Drift không xuất hiện trong plan thông thường | Thuộc tính bị ignore hoặc refresh không quan sát được giá trị mới | Kiểm tra phạm vi ignore, quyền đọc provider và dùng refresh-only plan khi phù hợp |
| Terraform ghi đè autoscaler | `desired_capacity` chưa được ignore dù autoscaler được giao quyền điều khiển | Thống nhất ownership và chỉ ignore thuộc tính dung lượng thực sự do autoscaler quản lý |
| Tag quan trọng không được khôi phục | Toàn bộ `tags` bị ignore | Thu hẹp phạm vi, tách nguồn quản lý tag hoặc thiết kế lại cơ chế đồng bộ |
| Plan báo `No changes` nhưng cấu hình thực tế sai | Phạm vi ignore quá rộng hoặc state không được refresh | Review lifecycle, kiểm tra trạng thái thực tế và audit log; không coi plan sạch là bằng chứng duy nhất |
| Resource vẫn bị xóa dù dùng `ignore_changes = all` | Ignore changes không ngăn hành động destroy | Dùng quy trình bảo vệ xóa riêng; xem xét `prevent_destroy` khi phù hợp |

## Bài tự kiểm tra

1. `ignore_changes` ảnh hưởng đến quá trình tạo resource và cập nhật resource khác nhau như thế nào?
2. Vì sao `ignore_changes = [tags]` có thể che khuất thay đổi quan trọng dù chỉ một tag được công cụ ngoài cập nhật?
3. `ignore_changes = all` có ngăn Terraform destroy resource không?
4. Khi nào `terraform plan -refresh-only` hữu ích và nó có tự khôi phục cấu hình mong muốn không?
5. Những thông tin nào cần được ghi lại khi một thuộc tính được giao cho autoscaler hoặc controller khác quản lý?
6. Vì sao plan hiển thị `No changes` không đủ để kết luận tài nguyên không có drift?

Bạn hoàn thành bài khi có thể đọc một lifecycle block, xác định phần drift nào Terraform sẽ bỏ qua, giải thích rủi ro của phạm vi ignore rộng và đề xuất một cách kiểm soát thuộc tính được công cụ khác quản lý. Bạn cũng cần phân biệt refresh-only với việc sửa tài nguyên về trạng thái cấu hình.

Trong module Terraform, `ignore_changes` nên phản ánh một quyết định ownership cụ thể và có thể kiểm tra lại. Hãy giữ phạm vi nhỏ nhất, theo dõi giá trị thực tế bằng cơ chế độc lập, và review mọi thay đổi lifecycle như một thay đổi đối với khả năng phát hiện drift của hệ thống.
