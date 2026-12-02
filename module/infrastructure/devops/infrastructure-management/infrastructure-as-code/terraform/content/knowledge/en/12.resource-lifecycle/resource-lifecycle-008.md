# Yêu cầu thay thế có kiểm soát bằng tùy chọn -replace

## Khi nào cần chủ động thay thế một resource?

Terraform thường quyết định tạo, cập nhật hoặc thay thế tài nguyên dựa trên khác biệt giữa cấu hình, state và dữ liệu mà provider đọc được. Có trường hợp cấu hình không thay đổi và plan không tự đề xuất thay thế, nhưng người vận hành vẫn cần tạo lại một tài nguyên cụ thể. Ví dụ: máy ảo cần được thay mới sau sự cố, một instance cần được làm sạch để khôi phục trạng thái chuẩn, hoặc một tài nguyên cần được tái tạo theo yêu cầu bảo trì đã được phê duyệt.

Tùy chọn dòng lệnh **`-replace=ADDRESS`** cho phép yêu cầu Terraform thay thế một resource instance cụ thể trong kế hoạch hiện tại. Terraform đưa hành động thay thế vào plan để người vận hành xem xét trước khi apply. Đây là cách thể hiện ý định thay thế ngay trong thao tác lập kế hoạch, có thể review và lưu lại như các thay đổi hạ tầng khác.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, thay thế có kiểm soát cần đi cùng việc đọc đúng địa chỉ resource, hiểu thứ tự tạo/xóa, xem xét `lifecycle` và kiểm tra ảnh hưởng đến các tài nguyên phụ thuộc. `-replace` là một yêu cầu thay đổi có chủ đích; nó không thay thế quy trình review plan, quản lý state, khóa state hoặc kiểm thử sau triển khai.

## Cú pháp và ý nghĩa của -replace

Tùy chọn `-replace` nhận một địa chỉ resource instance mà bạn muốn thay thế. Cách dùng thông thường là truyền tùy chọn cho `terraform plan`:

```bash
terraform plan -replace='aws_instance.web'
```

Terraform lập kế hoạch thay thế instance `aws_instance.web` ngay cả khi không có thay đổi cấu hình nào buộc phải thay thế instance đó. Plan sẽ thể hiện thao tác destroy và create cho địa chỉ được chỉ định. Nếu chấp nhận kế hoạch, người vận hành có thể apply trực tiếp hoặc lưu plan để review và áp dụng sau.

Với quy trình có phê duyệt, nên tạo một plan file:

```bash
terraform plan -replace='aws_instance.web' -out=tfplan
```

Sau khi xem xét plan và phê duyệt, áp dụng đúng plan đã lưu:

```bash
terraform apply tfplan
```

Khi áp dụng một saved plan, không cần truyền lại `-replace`; yêu cầu thay thế đã được ghi trong kế hoạch. Việc dùng plan file giúp bước apply thực hiện kế hoạch cụ thể đã được review. Nếu state hoặc điều kiện nền tảng thay đổi khiến plan không còn hợp lệ, Terraform có thể từ chối áp dụng và cần tạo, review một plan mới.

`-replace` là tùy chọn của thao tác plan/apply, không phải một thuộc tính cần thêm vào khối `resource`. Nó cũng không tự sửa HCL, đổi tên resource hoặc thay đổi địa chỉ resource trong state.

## Xác định đúng địa chỉ cần thay thế

Đối số của `-replace` là địa chỉ Terraform, không phải ID do cloud cấp, ARN hay tên hiển thị trên giao diện nhà cung cấp.

Với resource đơn lẻ:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

Địa chỉ cần truyền là `aws_instance.web`:

```bash
terraform plan -replace='aws_instance.web'
```

Nếu resource dùng `count`, địa chỉ instance có chỉ số:

```hcl
resource "aws_instance" "worker" {
  count         = 3
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

Để thay thế riêng instance thứ hai, dùng chỉ số `1`:

```bash
terraform plan -replace='aws_instance.worker[1]'
```

Nếu resource dùng `for_each`, địa chỉ chứa khóa của map hoặc set:

```hcl
resource "aws_instance" "service" {
  for_each = {
    api    = "t3.small"
    worker = "t3.micro"
  }

  ami           = var.ami_id
  instance_type = each.value
}
```

Để thay thế riêng instance `api`:

```bash
terraform plan -replace='aws_instance.service["api"]'
```

Với resource trong child module, thêm đường dẫn module vào địa chỉ:

```bash
terraform plan -replace='module.application.aws_instance.web'
```

Nếu module hoặc resource có `count`/`for_each`, địa chỉ cần có đầy đủ chỉ số hoặc khóa ở đúng vị trí, ví dụ:

```bash
terraform plan -replace='module.application["blue"].aws_instance.web[0]'
```

Khi địa chỉ chứa dấu ngoặc vuông hoặc dấu nháy kép, hãy đặt toàn bộ địa chỉ trong dấu nháy phù hợp với shell để Terraform nhận đúng một đối số. Ví dụ dùng dấu nháy đơn ở trên phù hợp với Bash và PowerShell. Trước khi chạy plan, có thể dùng `terraform state list` để xác nhận địa chỉ đang tồn tại trong state:

```bash
terraform state list
```

Không dùng ID cloud như `i-0123456789abcdef0` làm đối số `-replace`. ID đó là giá trị thuộc tính của resource; Terraform cần địa chỉ như `aws_instance.web` để xác định binding trong state.

## Đọc hành động replacement trong plan

Khi yêu cầu thay thế một resource, Terraform hiển thị hành động hủy và tạo cho cùng địa chỉ. Tùy thứ tự được chọn, ký hiệu trong plan có thể cho biết:

| Ký hiệu trong plan | Ý nghĩa |
|---|---|
| `-/+` | Hủy instance cũ trước, sau đó tạo instance mới |
| `+/-` | Tạo instance mới trước, sau đó hủy instance cũ |

Ví dụ minh họa dạng destroy rồi create:

```text
# aws_instance.web must be replaced
-/+ resource "aws_instance" "web" {
      ~ id            = "i-0123456789abcdef0" -> (known after apply)
      ~ private_ip    = "10.20.1.10" -> (known after apply)
        ami           = "ami-0123456789abcdef0"
        instance_type = "t3.micro"
    }
```

Đây là minh họa rút gọn. Plan thực tế có thể hiển thị nhiều thuộc tính khác, bao gồm thuộc tính sẽ được giữ, thay đổi hoặc chỉ biết sau apply. Cần đọc toàn bộ phần resource và phần tổng kết để biết chính xác số lượng create, update, destroy và replace.

Địa chỉ resource thường vẫn giữ nguyên sau replacement. Terraform thay binding trong state để địa chỉ đó đại diện cho đối tượng mới sau khi apply thành công. ID cloud, địa chỉ IP, ARN hoặc thuộc tính do provider cấp có thể thay đổi theo tài nguyên mới.

## Tương tác với create_before_destroy

Mặc định, replacement thường hủy đối tượng cũ trước rồi mới tạo đối tượng mới. Có thể điều chỉnh thứ tự bằng meta-argument `create_before_destroy`:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  lifecycle {
    create_before_destroy = true
  }
}
```

Khi resource được thay thế, Terraform cố gắng tạo instance mới trước, rồi mới hủy instance cũ. Cách này có thể giảm thời gian gián đoạn, nhưng chỉ phù hợp khi nền tảng cho phép hai đối tượng cùng tồn tại trong thời gian chuyển tiếp.

Một số giới hạn cần kiểm tra:

- Nếu tên resource phải duy nhất, tài nguyên mới có thể không tạo được khi tài nguyên cũ vẫn đang tồn tại.
- Nếu quota hoặc giới hạn số lượng đã đạt, việc tạo thêm một instance tạm thời có thể thất bại.
- Nếu cần chuyển lưu lượng, cập nhật DNS hoặc thay đổi target group, phải xác định cơ chế chuyển đổi để tránh gián đoạn hoặc gửi lưu lượng đến instance chưa sẵn sàng.
- Provider và dịch vụ đích có thể có ràng buộc riêng về thứ tự tạo/xóa; không nên giả định `create_before_destroy` bảo đảm triển khai không downtime.

`create_before_destroy` là chính sách vòng đời trong cấu hình, còn `-replace` là yêu cầu thay thế cho một lần lập kế hoạch cụ thể. Hai cơ chế có thể kết hợp: `-replace` yêu cầu replacement, `create_before_destroy` ảnh hưởng thứ tự tạo và hủy.

## Tương tác với prevent_destroy và ignore_changes

### prevent_destroy

`prevent_destroy = true` khiến Terraform từ chối kế hoạch có hành động hủy resource khi lifecycle rule này còn hiện diện trong cấu hình:

```hcl
resource "aws_db_instance" "primary" {
  identifier = var.database_identifier
  engine     = "postgres"

  lifecycle {
    prevent_destroy = true
  }
}
```

Vì replacement bao gồm việc hủy instance hiện tại, yêu cầu `-replace` có thể bị chặn bởi `prevent_destroy`. Đây là hàng rào bảo vệ có chủ ý đối với tài nguyên quan trọng. Không nên xóa hoặc vô hiệu hóa hàng rào này chỉ để làm cho lệnh replacement chạy được; trước hết cần xác định lý do phải thay thế, chính sách sao lưu, khả năng phục hồi và quy trình phê duyệt phù hợp.

`prevent_destroy` không phải cơ chế bảo vệ vĩnh viễn độc lập với cấu hình. Nếu khối resource bị xóa khỏi cấu hình, lifecycle rule đó cũng không còn để chặn việc destroy. Vì vậy, cần kết hợp với kiểm soát phiên bản, quyền apply và quy trình phê duyệt.

### ignore_changes

`ignore_changes` chỉ định thuộc tính mà Terraform bỏ qua khi so sánh một số thay đổi cấu hình với trạng thái thực tế:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  lifecycle {
    ignore_changes = [tags["LastPatchedBy"]]
  }
}
```

`ignore_changes` không phải công cụ thay thế resource. Khi dùng `-replace`, Terraform vẫn nhận yêu cầu thay thế instance được chỉ định; việc bỏ qua một số thuộc tính không hủy bỏ yêu cầu replacement tường minh. Cần xem kỹ plan vì resource mới vẫn được tạo từ cấu hình hiện tại và các giá trị provider áp dụng.

## Ảnh hưởng đến resource phụ thuộc

Khi resource được thay thế, các resource khác tham chiếu thuộc tính của nó có thể cần cập nhật để dùng ID hoặc endpoint mới. Terraform dùng đồ thị phụ thuộc để xác định thao tác cần thực hiện. Ví dụ, nếu một attachment hoặc cấu hình khác tham chiếu ID của instance, kế hoạch có thể bao gồm cập nhật hoặc thay thế đối tượng phụ thuộc tùy schema và hành vi provider.

Không nên giả định `-replace` chỉ tạo ra đúng hai thao tác cho resource được chỉ định. Hãy đọc toàn bộ plan, đặc biệt các resource có quan hệ phụ thuộc, data source bị trì hoãn và output sẽ đổi sau khi instance mới được tạo. Nếu resource có `create_before_destroy`, Terraform có thể truyền quy tắc thứ tự đó qua các phụ thuộc theo yêu cầu của đồ thị.

Một số tài nguyên phụ thuộc có thể gây gián đoạn nếu chúng bị thay thế hoặc cập nhật theo. Trước khi apply, cần xem xét:

- Load balancer, target group hoặc service discovery có nhận được địa chỉ mới không?
- DNS, firewall rule hoặc policy có cần cập nhật theo ID mới không?
- Ứng dụng có giữ được dữ liệu hay cần backup/restore trước replacement?
- Resource có stateful data như database hoặc volume có được bảo vệ khỏi việc xóa ngoài ý muốn không?
- Có cần cập nhật output, secret reference hoặc cấu hình ứng dụng sau khi thay thế không?

`-replace` không tự sao lưu dữ liệu ứng dụng, không bảo đảm chuyển lưu lượng và không tự xác minh dịch vụ khỏe sau khi tạo tài nguyên mới. Những việc đó cần thuộc quy trình vận hành tương ứng.

## Phân biệt -replace với taint và -target

Các tùy chọn này có mục đích khác nhau:

| Cơ chế | Mục đích | Tác động chính |
|---|---|---|
| `-replace=ADDRESS` | Yêu cầu thay thế một resource instance trong plan hiện tại | Thể hiện replacement trong kế hoạch để review và apply |
| `terraform taint ADDRESS` | Cơ chế cũ đánh dấu resource là tainted trong state | Lần plan/apply sau sẽ xử lý resource như cần thay thế; lệnh này đã bị khuyến nghị thay bằng `-replace` |
| `-target=ADDRESS` | Giới hạn một phần cấu hình được đưa vào kế hoạch | Tập trung thao tác vào một phần đồ thị, có thể bỏ sót thay đổi liên quan nếu lạm dụng |

Ví dụ `-target` không tương đương `-replace`:

```bash
terraform plan -target='aws_instance.web'
```

Lệnh trên yêu cầu Terraform tập trung kế hoạch vào resource được target và các phụ thuộc cần thiết. Nó không mặc định buộc resource đó bị hủy và tạo lại. Ngược lại, `-replace` yêu cầu replacement của địa chỉ được chỉ định trong kế hoạch.

Lệnh `terraform taint` thay đổi trạng thái tainted trong state trước khi apply, nên khó review ý định thay thế trong cùng một plan đã được phê duyệt. Tùy chọn `-replace` là cách được ưu tiên vì yêu cầu thay thế được thể hiện ngay trong kế hoạch. Không nên dùng `taint` trong quy trình mới nếu có thể dùng `-replace`.

`-target` được thiết kế cho một số tình huống vận hành đặc biệt, chẳng hạn phục hồi sau lỗi hoặc xử lý cấu hình lớn theo giai đoạn; không nên dùng thường xuyên để né một plan đầy đủ. Với thay thế có kiểm soát, hãy ưu tiên plan đầy đủ cùng `-replace` để review cả tác động liên quan.

## Quy trình thay thế an toàn trong CI/CD

Một quy trình thực tế nên chia thành các bước có thể kiểm tra:

1. **Xác định lý do thay thế:** ghi nhận sự cố, yêu cầu bảo trì hoặc mục tiêu tái tạo tài nguyên; xác nhận resource có thể thay thế mà không mất dữ liệu quan trọng.
2. **Xác minh địa chỉ:** dùng `terraform state list` và kiểm tra module path, chỉ số `count` hoặc khóa `for_each`.
3. **Kiểm tra trạng thái nền:** xác nhận đúng workspace, backend và quyền truy cập; bảo đảm state không bị một tiến trình khác thay đổi đồng thời.
4. **Lập kế hoạch:** chạy `terraform plan -replace='<address>' -out=tfplan`.
5. **Review:** kiểm tra hành động destroy/create, thứ tự replacement, phụ thuộc, output, dữ liệu và ảnh hưởng đến dịch vụ.
6. **Phê duyệt:** người có trách nhiệm xác nhận kế hoạch cụ thể trước khi apply.
7. **Áp dụng:** chạy `terraform apply tfplan` trên đúng workspace/backend đã tạo plan.
8. **Xác minh sau apply:** kiểm tra state, output, health check, kết nối và log của ứng dụng; cập nhật các hệ thống phụ thuộc nếu cần.

Ví dụ chuỗi lệnh:

```bash
terraform init
terraform state list
terraform plan -replace='aws_instance.web' -out=tfplan
# Review và phê duyệt tfplan theo quy trình của nhóm
terraform apply tfplan
terraform state show 'aws_instance.web'
```

Plan file có thể chứa dữ liệu nhạy cảm và có quyền thực thi thay đổi đã được lập kế hoạch. Cần lưu nó trong artifact hoặc vùng làm việc được bảo vệ, giới hạn quyền truy cập và xóa theo chính sách lưu trữ. Không commit `tfplan` vào Git hoặc gửi qua kênh trao đổi công khai.

Remote backend có khóa state giúp ngăn nhiều thao tác ghi state đồng thời trong lúc plan/apply, nếu backend được chọn hỗ trợ locking. Khóa state không thay thế phê duyệt và cũng không bảo đảm mọi dữ liệu ngoài Terraform đều không đổi. Khi apply saved plan, Terraform vẫn kiểm tra tính hợp lệ của state và có thể từ chối nếu trạng thái đã thay đổi kể từ lúc tạo plan.

## Những trường hợp cần cân nhắc trước khi dùng -replace

**Resource chứa dữ liệu bền vững.** Database, disk, volume hoặc bucket có thể chứa dữ liệu cần giữ. Replacement có thể dẫn đến mất dữ liệu hoặc tạo tài nguyên trống; cần xác định snapshot, backup, restore và cách chuyển dữ liệu trước khi yêu cầu thay thế.

**Tên hoặc định danh phải duy nhất.** Với `create_before_destroy`, nền tảng có thể không cho tạo đối tượng mới cùng tên khi đối tượng cũ còn tồn tại. Cần xem xét đổi tên tạm thời, dùng cơ chế chuyển đổi hoặc chọn thứ tự destroy/create phù hợp với mức downtime chấp nhận được.

**Resource đang bị lifecycle bảo vệ.** `prevent_destroy` có thể chặn kế hoạch replacement. Xử lý theo quy trình quản trị tài nguyên quan trọng, không bỏ qua bảo vệ chỉ để vượt lỗi.

**Địa chỉ đã thay đổi hoặc không có trong state.** Nếu resource đã được đổi tên, di chuyển module hoặc thay khóa `for_each`, địa chỉ cũ có thể không còn hợp lệ. Xác định địa chỉ hiện tại bằng state list trước khi lập plan.

**Provider không thể tạo lại tài nguyên.** API có thể từ chối vì quota, giới hạn tên, quyền, phụ thuộc bên ngoài hoặc trạng thái dịch vụ. Plan thành công không bảo đảm thao tác apply sẽ thành công; cần kiểm tra điều kiện nền tảng và theo dõi kết quả apply.

## Lỗi thường gặp và cách xử lý

**Terraform báo không tìm thấy địa chỉ.** Kiểm tra loại resource, tên cục bộ, module path và khóa instance. Dùng `terraform state list` để lấy địa chỉ hiện có; không thay địa chỉ bằng ID cloud.

**Plan không hiển thị replacement như mong đợi.** Xác nhận `-replace` được truyền cho đúng lệnh `terraform plan`, địa chỉ đúng và plan đang được đọc là plan mới. Nếu dùng saved plan, kiểm tra file đó được tạo sau khi thêm tùy chọn.

**Apply bị chặn bởi prevent_destroy.** Đây là hàng rào lifecycle. Xem xét lý do bảo vệ, yêu cầu nghiệp vụ và quy trình phê duyệt; không xóa bảo vệ tùy tiện.

**Create-before-destroy thất bại do trùng tên hoặc quota.** Xem lại khả năng tồn tại đồng thời của hai đối tượng, giới hạn nền tảng và chiến lược chuyển đổi. Có thể cần dùng thứ tự destroy/create hoặc thiết kế định danh cho phép tạo song song.

**Các resource khác cũng thay đổi.** Đọc toàn bộ plan và lần theo thuộc tính phụ thuộc vào resource bị thay thế. Các thay đổi này có thể cần thiết để cập nhật ID hoặc endpoint mới; không phê duyệt chỉ dựa vào dòng replacement ban đầu.

**Plan file không còn áp dụng được.** State có thể đã thay đổi sau khi plan được tạo hoặc plan không còn phù hợp với workspace/backend hiện tại. Tạo plan mới, review lại và phê duyệt lại thay vì cố áp dụng một kế hoạch cũ.

## Kết luận

`-replace=ADDRESS` cho phép yêu cầu Terraform thay thế một resource instance cụ thể ngay trong kế hoạch. Hãy dùng địa chỉ đầy đủ của resource, bao gồm module path và chỉ số hoặc khóa instance khi có. Review dấu hiệu destroy/create, cân nhắc `create_before_destroy`, `prevent_destroy`, tác động đến phụ thuộc và dữ liệu, rồi lưu plan để phê duyệt trước khi apply. `-replace` thể hiện ý định rõ ràng trong plan và được ưu tiên hơn thao tác `taint` cũ; nó khác với `-target`, vốn chỉ giới hạn phạm vi lập kế hoạch. Kết hợp xác minh state, khóa backend, bảo vệ plan file và kiểm tra sau triển khai giúp thay thế tài nguyên có chủ đích, dễ kiểm toán và giảm rủi ro vận hành.
