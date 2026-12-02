# Giới hạn của quy tắc bỏ qua thay đổi thuộc tính

Trong một hệ thống thực tế, không phải mọi thuộc tính của tài nguyên đều do Terraform kiểm soát độc quyền. Một nhóm có thể dùng Terraform để tạo Auto Scaling Group, trong khi bộ autoscaler tự điều chỉnh số lượng máy theo tải. Một công cụ khác có thể bổ sung nhãn vận hành, hoặc một bộ điều khiển chuyên dụng quản lý một phần cấu hình sau khi tài nguyên được tạo.

Nếu Terraform liên tục cố đưa những thuộc tính đó về giá trị trong mã, các lần plan có thể đề xuất thay đổi ngược lại với quyết định của bộ điều khiển bên ngoài. Terraform cung cấp quy tắc `lifecycle.ignore_changes` để bỏ qua khác biệt của những thuộc tính được chỉ định khi lập kế hoạch cập nhật tài nguyên hiện có.

**`ignore_changes` là một ngoại lệ có phạm vi trong quá trình đối chiếu cấu hình: Terraform vẫn tạo tài nguyên theo cấu hình ban đầu, nhưng không cố cập nhật các thuộc tính được chỉ định khi những thuộc tính đó thay đổi sau khi tạo.** Quy tắc này hữu ích khi một hệ thống khác được giao quyền quản lý một thuộc tính cụ thể. Nó cũng có giới hạn quan trọng: có thể che khuất sai lệch, không ngăn tài nguyên bị thay thế vì nguyên nhân khác và không bảo toàn giá trị bên ngoài khi tài nguyên phải được tạo lại.

## `ignore_changes` nằm ở đâu trong vòng đời tài nguyên?

Terraform quản lý tài nguyên bằng cách so sánh cấu hình mong muốn, state và thông tin đọc được từ provider. Khi phát hiện khác biệt, Terraform quyết định có cần tạo, cập nhật, thay thế hoặc xóa tài nguyên hay không.

`ignore_changes` là một meta-argument nằm trong khối `lifecycle` của resource. Nó điều chỉnh cách Terraform xử lý khác biệt ở một số thuộc tính trong quá trình lập kế hoạch cập nhật.

```hcl
resource "aws_autoscaling_group" "web" {
  name                = "web-production"
  min_size            = 2
  max_size            = 10
  desired_capacity    = 3
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

Trong ví dụ, Terraform vẫn quản lý `min_size`, `max_size`, subnet và các thuộc tính khác. `desired_capacity` được khởi tạo bằng giá trị `3`, nhưng sau khi Auto Scaling điều chỉnh số máy theo tải, Terraform không cố đưa thuộc tính này trở lại `3` ở các lần plan cập nhật thông thường.

Điều đó chỉ hợp lý nếu nhóm đã xác định autoscaler là chủ sở hữu của `desired_capacity`. Nếu không có bộ điều khiển nào chịu trách nhiệm cập nhật thuộc tính, `ignore_changes` có thể khiến số lượng máy thay đổi ngoài ý muốn mà Terraform không sửa lại.

## Quy tắc này thực sự bỏ qua điều gì?

Điểm quan trọng nhất là `ignore_changes` chỉ áp dụng cho việc lập kế hoạch cập nhật tài nguyên đã tồn tại. Nó không loại bỏ thuộc tính khỏi resource và không làm thuộc tính đó biến mất khỏi cấu hình.

| Tình huống | Hành vi của `ignore_changes` |
|---|---|
| Tạo tài nguyên lần đầu | Terraform vẫn dùng giá trị cấu hình cho thuộc tính bị ignore |
| Tài nguyên đã tồn tại, thuộc tính bị ignore đổi bên ngoài | Terraform không đề xuất cập nhật thuộc tính đó chỉ để khôi phục giá trị trong mã |
| Thuộc tính không bị ignore thay đổi | Terraform vẫn lập kế hoạch cập nhật hoặc thay thế theo schema và hành vi provider |
| Tài nguyên bị xóa khỏi cấu hình | Terraform vẫn có thể đề xuất destroy tài nguyên đang được quản lý |
| Tài nguyên bị thay thế vì thuộc tính khác | Tài nguyên mới được tạo theo cấu hình; giá trị thuộc tính bị ignore có thể trở về giá trị khai báo |
| Có yêu cầu thay thế tường minh | `ignore_changes` không phải cơ chế chặn mọi yêu cầu thay thế |

Vì vậy, `ignore_changes` không phải một khóa bảo vệ tài nguyên, không phải cơ chế phân quyền và cũng không phải cách tắt refresh toàn bộ. Nó chỉ điều chỉnh việc đối chiếu một số thuộc tính trong kế hoạch cập nhật.

## Phân biệt hành vi khi tạo và khi cập nhật

### Khi tạo mới

Khi Terraform tạo một resource, tất cả thuộc tính được xử lý theo cấu hình bình thường, kể cả những thuộc tính nằm trong `ignore_changes`.

Với ví dụ Auto Scaling Group, lần tạo đầu tiên vẫn đặt `desired_capacity = 3`. Nếu bỏ qua thuộc tính này ngay từ đầu với suy nghĩ rằng Terraform sẽ không đặt giá trị, kết quả sẽ không đúng: Terraform vẫn cần một giá trị để tạo nhóm máy.

### Khi cập nhật tài nguyên đã tồn tại

Sau khi resource tồn tại, nếu bộ autoscaler thay đổi `desired_capacity` từ `3` lên `6`, Terraform có thể đọc giá trị thực tế qua provider. Tuy nhiên, do thuộc tính được liệt kê trong `ignore_changes`, Terraform không đề xuất cập nhật nó về `3` chỉ vì cấu hình vẫn ghi `3`.

Các thuộc tính khác vẫn được đối chiếu bình thường. Nếu `max_size` được đổi từ `10` xuống `8`, Terraform vẫn có thể đề xuất cập nhật giới hạn đó. Việc bỏ qua một thuộc tính không làm toàn bộ resource ngừng được quản lý.

### Khi tài nguyên bị thay thế

Giả sử sau khi autoscaler tăng số máy lên `6`, nhóm đổi một thuộc tính khác khiến provider yêu cầu thay thế Auto Scaling Group. Terraform sẽ tạo resource mới. Trong quá trình tạo, giá trị `desired_capacity` lấy từ cấu hình, tức là `3` trong ví dụ.

Do đó, giá trị do hệ thống ngoài quản lý có thể không được giữ lại sau một lần thay thế. Nếu cần duy trì hành vi mở rộng tự động, phải xem xét lại trình tự khởi tạo và quyền sở hữu sau khi resource mới được tạo. Không nên giả định `ignore_changes` sẽ sao chép giá trị hiện tại từ resource cũ sang resource mới.

## Bỏ qua một thuộc tính cụ thể

Thông thường, nên liệt kê chính xác thuộc tính mà hệ thống khác được phép quản lý:

```hcl
resource "aws_autoscaling_group" "workers" {
  name             = "application-workers"
  min_size         = 2
  max_size         = 20
  desired_capacity = 4

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

Ở đây, Terraform tiếp tục kiểm soát giới hạn tối thiểu và tối đa. Bộ autoscaler có thể thay đổi số lượng mong muốn trong giới hạn đó. Cách phân chia này tạo ra hợp đồng tương đối rõ: Terraform quản lý biên và cấu trúc nhóm; autoscaler quản lý số lượng hiện tại cần chạy.

Với thuộc tính dạng map như `tags`, có thể bỏ qua toàn bộ map:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Application = "payments"
    Environment = var.environment
  }

  lifecycle {
    ignore_changes = [tags]
  }
}
```

Khi bỏ qua cả `tags`, Terraform không cố đồng bộ các thay đổi trong map nhãn sau khi resource đã được tạo. Điều này cũng có nghĩa các nhãn quan trọng như `Environment` hoặc `Application` có thể bị thay đổi hoặc xóa bên ngoài mà Terraform không khôi phục. Nếu chỉ một nhãn do hệ thống khác quản lý, hãy xem xét cách chỉ định đường dẫn thuộc tính cụ thể theo schema của provider và kiểm thử plan để bảo đảm phạm vi ignore đúng như mong đợi.

`ignore_changes` nhận danh sách tham chiếu thuộc tính được khai báo tĩnh. Đây không phải nơi để truyền một danh sách biến tùy ý hoặc tạo đường dẫn thuộc tính động bằng biểu thức. Các quy tắc `lifecycle` được Terraform xử lý sớm trong quá trình xây dựng cấu hình, nên cần khai báo trực tiếp những thuộc tính cần bỏ qua.

## `ignore_changes = all` có ý nghĩa gì?

Terraform hỗ trợ giá trị đặc biệt `all`:

```hcl
resource "aws_instance" "externally_managed" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    ignore_changes = all
  }
}
```

Với `all`, Terraform không đề xuất cập nhật các thuộc tính của resource sau khi tạo. Tuy vậy, Terraform vẫn có thể tạo hoặc xóa resource theo vòng đời khai báo. Khi tạo lần đầu, các giá trị trong cấu hình vẫn được sử dụng.

`all` có phạm vi rất rộng. Nó khiến Terraform không còn là công cụ hội tụ các thuộc tính của resource sau lần tạo đầu. Nếu một người thay đổi subnet, image, cấu hình mã hóa hoặc thuộc tính bảo mật bên ngoài, Terraform sẽ không cố sửa những khác biệt đó trong kế hoạch cập nhật thông thường.

Chỉ cân nhắc `all` khi một hệ thống khác thực sự sở hữu toàn bộ cấu hình sau khi Terraform cấp phát resource, và nhóm có cơ chế giám sát cùng quản lý thay đổi riêng. Nếu chỉ một vài thuộc tính cần được điều khiển bên ngoài, hãy liệt kê đúng những thuộc tính đó.

## Những hành động mà `ignore_changes` không ngăn được

### Không ngăn xóa tài nguyên

Nếu resource bị loại khỏi cấu hình, Terraform vẫn có thể lập kế hoạch destroy. `ignore_changes` không có nghĩa là giữ tài nguyên mãi mãi.

Muốn bảo vệ khỏi thao tác destroy ngoài ý muốn, cần xem xét `prevent_destroy` và các biện pháp bảo vệ ở nền tảng. `prevent_destroy` là quy tắc lifecycle riêng, có mục đích khác với `ignore_changes`.

```hcl
resource "aws_db_instance" "primary" {
  identifier = "payments-primary"
  # Các thuộc tính database khác được khai báo tại đây.

  lifecycle {
    prevent_destroy = true
  }
}
```

`prevent_destroy` chặn một kế hoạch phá hủy khi quy tắc này còn hiện diện trong cấu hình. Nó không thay thế backup, snapshot hoặc quy trình phục hồi dữ liệu. Nếu xóa hẳn block resource khỏi mã, quy tắc lifecycle trong block đó cũng không còn để bảo vệ thao tác xóa; cần quản lý việc loại bỏ resource theo quy trình riêng.

### Không ngăn thay thế do thuộc tính khác

Nếu một thuộc tính không bị ignore thay đổi và provider yêu cầu thay thế resource, Terraform vẫn có thể đề xuất replace. Ví dụ, `desired_capacity` được ignore nhưng đổi một thuộc tính định danh hoặc thuộc tính bắt buộc thay thế vẫn có thể khiến resource được tạo lại.

Các lifecycle rule khác như `replace_triggered_by` cũng có thể yêu cầu thay thế khi tài nguyên hoặc thuộc tính được tham chiếu có hành động phù hợp. `ignore_changes` không vô hiệu hóa các quy tắc vòng đời khác.

### Không ngăn thay đổi từ bên ngoài

`ignore_changes` không chặn API, console, autoscaler hoặc người vận hành sửa tài nguyên. Nó chỉ quyết định Terraform phản ứng thế nào với một phần khác biệt khi lập kế hoạch. Nếu một hệ thống ngoài thay đổi thuộc tính bị ignore, thay đổi đó vẫn có thể ảnh hưởng đến dịch vụ đang chạy.

### Không tắt refresh toàn bộ

Terraform vẫn có thể đọc trạng thái thực tế qua provider trong quá trình refresh. `ignore_changes` không tương đương với `-refresh=false`, cũng không làm cho state luôn giữ nguyên giá trị cũ. Tuy nhiên, vì khác biệt thuộc tính bị bỏ qua trong kế hoạch cập nhật, plan có thể không đề xuất hành động để sửa sai lệch đó.

## Ảnh hưởng tới phát hiện configuration drift

Configuration drift là sự khác nhau giữa cấu hình mong muốn và hạ tầng thực tế. Một trong những mục tiêu của IaC là phát hiện và xử lý sai lệch này. Khi dùng `ignore_changes`, nhóm chủ động chấp nhận rằng một số thuộc tính có thể khác mã mà Terraform không cố hội tụ chúng.

Điều đó có thể là quyết định kiến trúc hợp lý nếu một bộ điều khiển khác là nguồn sự thật cho thuộc tính. Ví dụ, autoscaler quyết định số lượng node theo tải, còn Terraform chỉ định giới hạn tối thiểu và tối đa. Tuy nhiên, nếu thuộc tính bị ignore thay đổi do thao tác sai hoặc tấn công, Terraform cũng sẽ không tự khôi phục nó.

Ví dụ với nhãn tài nguyên:

- Terraform tạo máy chủ với `Environment = production`.
- Một quy trình bên ngoài quản lý toàn bộ map `tags` và xóa nhãn `Environment`.
- Nếu Terraform bỏ qua cả `tags`, plan có thể không đề xuất khôi phục nhãn.
- Hệ thống kiểm soát chi phí, policy hoặc kiểm kê dựa trên nhãn có thể phân loại sai tài nguyên.

Vì vậy, bỏ qua thuộc tính phải đi kèm một cách khác để quan sát nó. Có thể dùng policy engine, cloud configuration monitoring, audit log, metric, cảnh báo hoặc báo cáo định kỳ. Không nên coi một plan không có thay đổi là bằng chứng rằng các thuộc tính bị ignore vẫn đúng.

## Khi nào nên dùng `ignore_changes`?

Quy tắc này phù hợp khi có một chủ sở hữu bên ngoài rõ ràng cho một thuộc tính và Terraform không nên tranh quyền quản lý thuộc tính đó sau khi tạo.

Một số trường hợp:

| Trường hợp | Thuộc tính có thể được giao cho bên ngoài | Điều kiện cần có |
|---|---|---|
| Autoscaler quản lý số máy | `desired_capacity` hoặc thuộc tính số replica tương ứng | Terraform vẫn quản lý giới hạn; autoscaler có policy và metric phù hợp |
| Bộ điều khiển gắn nhãn | Một phần hoặc toàn bộ `tags` | Có tiêu chuẩn nhãn và hệ thống kiểm tra nhãn độc lập |
| Nền tảng vận hành cập nhật một tham số | Thuộc tính được quy định rõ trong hợp đồng vận hành | Có chủ sở hữu, audit log và cách phát hiện giá trị bất thường |
| Dịch vụ ngoài điều chỉnh giá trị runtime | Thuộc tính động được provider hỗ trợ | Giá trị được kiểm soát bởi controller đáng tin cậy và không ảnh hưởng các thuộc tính Terraform cần quản lý |

Trước khi dùng, cần trả lời:

1. Hệ thống hoặc nhóm nào sẽ thay đổi thuộc tính này?
2. Vì sao Terraform không nên hội tụ thuộc tính về giá trị trong mã?
3. Bên ngoài có quyền thay đổi đến phạm vi nào?
4. Ai kiểm tra giá trị thực tế có nằm trong giới hạn an toàn không?
5. Điều gì xảy ra khi resource được tạo lại?
6. Nếu bộ điều khiển bên ngoài ngừng hoạt động, ai chịu trách nhiệm khôi phục?

Nếu không trả lời được những câu hỏi này, chưa nên thêm `ignore_changes`. Việc bỏ qua chỉ để làm plan sạch hoặc tránh điều tra drift sẽ làm giảm khả năng kiểm soát hạ tầng.

## Khi nào không nên dùng?

Tránh sử dụng `ignore_changes` trong các tình huống sau:

- **Để che lỗi cấu hình:** plan liên tục đề xuất thay đổi vì mã sai không phải lý do hợp lệ để bỏ qua thuộc tính.
- **Để tránh sửa drift:** thay đổi thủ công chưa rõ nguồn gốc cần được điều tra, không nên tự động miễn kiểm soát.
- **Với thuộc tính bảo mật quan trọng:** bỏ qua firewall, encryption, IAM hoặc public access có thể che giấu thay đổi nguy hiểm.
- **Khi không có chủ sở hữu bên ngoài:** thuộc tính có thể trôi dạt mà không hệ thống nào chịu trách nhiệm.
- **Để thay thế quy trình nhập tài nguyên:** nếu tài nguyên đã tồn tại, cần đánh giá import và quyền sở hữu thay vì ignore hàng loạt thuộc tính.
- **Để giữ mọi thay đổi ngoài mã:** `ignore_changes = all` làm giảm đáng kể khả năng Terraform quản lý và phát hiện thay đổi.
- **Khi mong muốn bảo vệ khỏi destroy:** dùng lifecycle rule và biện pháp bảo vệ phù hợp; `ignore_changes` không có tác dụng đó.

## Ví dụ: autoscaler quản lý desired capacity

Giả sử một nhóm máy web cần từ hai đến mười node. Terraform tạo Auto Scaling Group và thiết lập giới hạn. Một policy theo dõi CPU hoặc request rate sẽ tăng/giảm số node.

```hcl
resource "aws_autoscaling_group" "web" {
  name                = "web-production"
  min_size            = 2
  max_size            = 10
  desired_capacity    = 3
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

Khi tạo lần đầu, nhóm có ba node theo cấu hình. Sau đó, autoscaler có thể tăng lên sáu node khi tải cao hoặc giảm xuống hai node khi tải thấp. Các lần plan tiếp theo không cố đưa `desired_capacity` trở về ba, nhưng Terraform vẫn quản lý giới hạn `min_size`, `max_size` và các thuộc tính khác.

Nếu nhóm muốn đổi giới hạn tối đa từ mười xuống tám, plan vẫn phải thể hiện thay đổi đó. Nếu muốn thay đổi subnet, Terraform vẫn đánh giá theo schema provider. Nếu một thay đổi khác buộc thay thế Auto Scaling Group, resource mới được tạo từ cấu hình, trong đó `desired_capacity` ban đầu vẫn là ba. Nhóm cần bảo đảm autoscaler được gắn lại và có thể điều chỉnh nhóm mới sau khi tạo.

Khi review, cần xác minh:

- Autoscaling policy đã tồn tại và gắn đúng Auto Scaling Group.
- Metric, ngưỡng và cooldown phù hợp với ứng dụng.
- `min_size` và `max_size` bảo đảm giới hạn chi phí và năng lực.
- Thay thế resource không làm mất liên kết policy hoặc gây thiếu capacity.
- Hệ thống giám sát theo dõi số node thực tế và cảnh báo khi nằm ngoài ngưỡng.

## Ví dụ: bỏ qua nhãn do hệ thống bên ngoài quản lý

Một tổ chức có thể dùng Terraform tạo máy chủ và để một hệ thống quản lý tài sản bổ sung nhãn như `CostCenter`, `Owner` hoặc `PatchGroup`. Nếu hệ thống bên ngoài chịu trách nhiệm cho toàn bộ map tags, Terraform có thể bỏ qua `tags`:

```hcl
resource "aws_instance" "service" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name        = "billing-service"
    Environment = var.environment
  }

  lifecycle {
    ignore_changes = [tags]
  }
}
```

Khi đó, Terraform vẫn dùng hai nhãn trên lúc tạo instance. Sau khi hệ thống quản lý tài sản thay đổi hoặc bổ sung nhãn, Terraform không cố đồng bộ lại toàn bộ map trong các lần cập nhật thông thường.

Rủi ro là hệ thống bên ngoài có thể xóa nhãn `Environment` hoặc thay đổi nhãn `Name`. Nếu những nhãn đó được dùng để phân quyền, phân bổ chi phí hoặc tìm tài nguyên, cần có policy kiểm tra độc lập. Nếu chỉ một khóa do bên ngoài sở hữu, nên cân nhắc bỏ qua đúng khóa đó thay vì toàn bộ map.

## Cách kiểm tra hành vi trước khi áp dụng

Không nên thêm `ignore_changes` rồi giả định rằng hành vi sẽ đúng. Hãy kiểm thử trên môi trường không sản xuất hoặc một resource thử nghiệm có thể phục hồi.

Quy trình tham khảo:

1. Tạo resource bằng Terraform với giá trị thuộc tính ban đầu.
2. Thay đổi thuộc tính đó bằng hệ thống bên ngoài hoặc thao tác thử nghiệm được phê duyệt.
3. Chạy `terraform plan` và xác nhận Terraform không đề xuất đưa thuộc tính bị ignore về giá trị cấu hình.
4. Thay đổi một thuộc tính khác không bị ignore và xác nhận Terraform vẫn phát hiện thay đổi.
5. Kiểm tra kế hoạch khi resource cần thay thế vì một thuộc tính khác; xác nhận giá trị lúc tạo mới và hành vi của controller bên ngoài.
6. Kiểm tra trường hợp resource bị loại khỏi cấu hình để xác nhận nhóm hiểu rõ hành vi destroy.
7. Bổ sung giám sát cho thuộc tính bị ignore và ghi lại chủ sở hữu.

Các lệnh cơ bản:

```bash
terraform fmt -check
terraform validate
terraform plan
```

Nếu thay đổi lifecycle rule, plan trước và sau khi thêm quy tắc cần được so sánh. Trong CI, lưu kết quả plan an toàn và yêu cầu review khi phạm vi ignore thay đổi. Việc thêm `all`, mở rộng từ một thuộc tính sang cả map hoặc bỏ ignore khỏi một thuộc tính động đều có thể làm thay đổi hành vi quản lý tài nguyên đáng kể.

## Quy trình quản trị thay đổi `ignore_changes`

Vì quy tắc này thay đổi cách Terraform phản ứng với drift, nó cần được xem như một quyết định về quyền sở hữu cấu hình:

1. **Xác định thuộc tính:** ghi rõ tên resource và thuộc tính cần giao cho hệ thống khác.
2. **Xác định chủ sở hữu:** nêu tên controller, nhóm hoặc dịch vụ chịu trách nhiệm thay đổi thuộc tính.
3. **Giới hạn phạm vi:** chỉ bỏ qua thuộc tính cần thiết; tránh `all` nếu còn thuộc tính Terraform cần quản lý.
4. **Đánh giá khi tạo và thay thế:** xác nhận giá trị ban đầu và cách controller tiếp quản sau khi resource được tạo lại.
5. **Đánh giá bảo mật và vận hành:** xác định ảnh hưởng nếu giá trị bị thay đổi sai hoặc controller ngừng hoạt động.
6. **Kiểm thử plan:** chứng minh thuộc tính được bỏ qua đúng cách và các thuộc tính còn lại vẫn được quản lý.
7. **Thiết lập quan sát:** dùng log, metric, policy hoặc audit để phát hiện giá trị ngoài giới hạn.
8. **Review định kỳ:** bỏ quy tắc khi hệ thống ngoài không còn sở hữu thuộc tính hoặc khi kiến trúc thay đổi.

Trong pull request, mô tả nên giải thích lý do thêm hoặc sửa `ignore_changes`, hệ thống nào sẽ quản lý thuộc tính, kết quả plan trước/sau và cách phát hiện drift. Reviewer cần chú ý mọi thay đổi mở rộng phạm vi ignore, đặc biệt với IAM, network, encryption, backup và tags phục vụ policy.

## Phân biệt các lifecycle rule thường gặp

Các meta-argument trong `lifecycle` có mục đích khác nhau:

| Quy tắc | Mục đích | Không thay thế cho |
|---|---|---|
| `ignore_changes` | Bỏ qua khác biệt ở thuộc tính chỉ định khi lập kế hoạch cập nhật | Phân quyền, bảo vệ xóa hoặc giám sát drift |
| `prevent_destroy` | Chặn kế hoạch destroy khi quy tắc còn trong cấu hình | Backup và phục hồi dữ liệu |
| `create_before_destroy` | Yêu cầu tạo resource thay thế trước khi xóa resource cũ khi có thể | Bảo đảm zero downtime hoặc chuyển dữ liệu |
| `replace_triggered_by` | Yêu cầu thay thế resource khi resource/thuộc tính được tham chiếu có hành động thay đổi phù hợp | Bỏ qua khác biệt thuộc tính |
| `precondition` / `postcondition` | Kiểm tra điều kiện trước hoặc sau khi tạo/cập nhật resource | Cơ chế ownership cho thuộc tính động |

Không nên ghép nhiều lifecycle rule mà không hiểu tương tác giữa chúng. Ví dụ, `ignore_changes` có thể bỏ qua khác biệt của một thuộc tính, trong khi `replace_triggered_by` vẫn yêu cầu thay thế do một resource khác thay đổi. Khi resource mới được tạo, giá trị cấu hình vẫn được sử dụng cho các thuộc tính bị ignore.

## Những sai lầm thường gặp

- **Nghĩ rằng thuộc tính bị ignore không được đặt khi tạo:** Terraform vẫn dùng giá trị cấu hình trong lần tạo đầu.
- **Dùng `ignore_changes = all` để làm plan sạch:** điều này giao gần như toàn bộ quyền cập nhật thuộc tính cho hệ thống bên ngoài và có thể che giấu drift quan trọng.
- **Bỏ qua cả map tags dù chỉ một khóa thay đổi:** các nhãn phục vụ bảo mật, chi phí và kiểm kê có thể bị sửa mà Terraform không khôi phục.
- **Cho rằng ignore ngăn destroy hoặc replace:** tài nguyên vẫn có thể bị xóa hoặc thay thế vì các nguyên nhân khác.
- **Không xét hành vi khi thay thế:** resource mới được tạo theo cấu hình, nên giá trị động bên ngoài có thể bị đặt lại.
- **Không xác định chủ sở hữu bên ngoài:** không có hệ thống nào chịu trách nhiệm duy trì giá trị bị ignore.
- **Dùng ignore để che thay đổi khẩn cấp:** cần điều tra và cập nhật nguồn sự thật sau sự cố.
- **Không giám sát thuộc tính bị bỏ qua:** plan không còn là cơ chế đủ để phát hiện các thay đổi đó.
- **Nghĩ rằng refresh bị tắt:** Terraform vẫn có thể đọc trạng thái thực tế; quy tắc chỉ ảnh hưởng tới việc lập kế hoạch cập nhật thuộc tính được chọn.
- **Không kiểm thử các thuộc tính còn lại:** bỏ qua một thuộc tính không có nghĩa các thuộc tính khác ngừng được quản lý.

## Checklist trước khi chấp thuận `ignore_changes`

Trước khi merge một thay đổi lifecycle, hãy xác nhận:

- Có lý do vận hành rõ ràng cho việc bỏ qua thuộc tính.
- Đã chỉ định hệ thống hoặc nhóm sở hữu thuộc tính sau khi tạo.
- Phạm vi ignore nhỏ nhất có thể và đúng với schema provider.
- Giá trị cấu hình vẫn phù hợp cho lần tạo mới.
- Đã hiểu hành vi khi resource bị thay thế hoặc bị xóa.
- Các thuộc tính không bị ignore vẫn được Terraform quản lý.
- Không vô tình bỏ qua thuộc tính nhạy cảm liên quan tới IAM, network, encryption hoặc backup.
- Có cơ chế quan sát và cảnh báo cho giá trị thực tế của thuộc tính bị ignore.
- Plan đã được kiểm tra trên môi trường phù hợp.
- Pull request ghi rõ quyền sở hữu, rủi ro và lý do lifecycle rule cần tồn tại.

## Kết luận

`lifecycle.ignore_changes` giải quyết một tình huống cụ thể: một số thuộc tính được một hệ thống khác quản lý sau khi Terraform tạo tài nguyên. Terraform vẫn sử dụng cấu hình khi tạo mới và vẫn quản lý những thuộc tính không bị ignore. Khi resource đã tồn tại, khác biệt ở thuộc tính được chỉ định sẽ không được dùng để đề xuất cập nhật thông thường.

Quy tắc này không ngăn resource bị xóa hoặc thay thế, không chặn thay đổi bên ngoài và không bảo đảm giá trị động được giữ lại sau khi tạo resource mới. Vì vậy, cần xác định chủ sở hữu thuộc tính, giới hạn phạm vi ignore, kiểm thử hành vi create/update/replace/destroy và giám sát drift bằng cơ chế phù hợp. Khi được dùng có chủ đích, `ignore_changes` giúp nhiều hệ thống phối hợp quản lý cùng một tài nguyên mà không tranh quyền cập nhật thuộc tính; khi dùng để che sai lệch, nó làm suy yếu khả năng kiểm soát hạ tầng.
