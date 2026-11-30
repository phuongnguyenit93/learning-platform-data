# Đánh giá ảnh hưởng thay thế tài nguyên tới dữ liệu, kết nối và thời gian gián đoạn

Trong Terraform, một thay đổi cấu hình có thể cập nhật tài nguyên tại chỗ hoặc buộc provider xóa đối tượng cũ rồi tạo đối tượng mới. Trường hợp thứ hai được gọi là thay thế tài nguyên (resource replacement). Replacement có thể đổi ID, địa chỉ mạng, endpoint, cấu hình gắn kèm và trạng thái lưu trữ; vì vậy nó có thể ảnh hưởng trực tiếp tới dữ liệu, kết nối của ứng dụng và thời gian dịch vụ ngừng hoạt động.

Khi quản lý hạ tầng bằng Terraform và HCL, người vận hành cần đọc execution plan để nhận biết replacement, tìm các tài nguyên phụ thuộc, xác định dữ liệu nằm ở đâu và chọn chiến lược triển khai phù hợp. Các meta-argument trong `lifecycle` có thể điều khiển thứ tự tạo/xóa hoặc ngăn một số thao tác phá hủy, nhưng chúng không tự bảo đảm không mất dữ liệu hay không gián đoạn dịch vụ.

## 1. Vì sao Terraform phải thay thế tài nguyên?

Mỗi resource type có schema và quy tắc cập nhật do provider định nghĩa. Một số thuộc tính có thể thay đổi khi đối tượng đang tồn tại; một số thuộc tính khác chỉ được xác định lúc tạo. Khi thay đổi thuộc tính thuộc nhóm cần tạo mới, Terraform lập kế hoạch replacement thay vì cập nhật tại chỗ.

Ví dụ, thay đổi loại máy chủ hoặc một thuộc tính định danh có thể buộc provider tạo máy ảo mới. Hành vi cụ thể tùy resource và phiên bản provider. Tài liệu provider thường ghi rõ thuộc tính nào yêu cầu thay thế; trong plan, Terraform thể hiện hành động thực tế sẽ thực hiện.

Các nguyên nhân thường gặp:

- Thay đổi thuộc tính bất biến sau khi tạo, chẳng hạn một số loại ID, vùng, loại thiết bị hoặc cấu hình khởi tạo.
- Thay đổi thuộc tính mà API của nền tảng không hỗ trợ cập nhật tại chỗ.
- Thay đổi cách Terraform quản lý hoặc định danh đối tượng dẫn đến cần tạo đối tượng mới.
- Chủ động yêu cầu thay thế để khôi phục một máy chủ lỗi, làm mới image hoặc áp dụng cấu hình khởi tạo mới.
- Thay đổi resource hoặc thuộc tính được khai báo trong `replace_triggered_by`.

Không nên suy luận rằng mọi thay đổi HCL đều tạo replacement. Hãy xem plan và tài liệu của đúng resource/provider để biết thao tác là update, replace hay destroy.

## 2. Nhận diện replacement trong execution plan

Khi xem `terraform plan`, ký hiệu trong phần hành động cho biết Terraform dự định làm gì:

| Ký hiệu trong plan | Ý nghĩa |
|---|---|
| `~` | Cập nhật đối tượng tại chỗ |
| `-` | Xóa đối tượng |
| `+` | Tạo đối tượng |
| `-/+` | Xóa đối tượng cũ rồi tạo đối tượng mới |
| `+/-` | Tạo đối tượng mới trước, sau đó xóa đối tượng cũ |

Hai dạng `-/+` và `+/-` đều là replacement. Thứ tự phụ thuộc vào lifecycle rule và khả năng tồn tại đồng thời của hai đối tượng. Mặc định, Terraform thường hủy đối tượng cũ trước khi tạo đối tượng mới nếu không thể tạo song song. Khi bật `create_before_destroy`, Terraform cố gắng tạo đối tượng mới trước rồi mới xóa đối tượng cũ.

Có thể lưu plan để review và áp dụng đúng nội dung đã được duyệt:

```bash
terraform plan -out=replace.tfplan
terraform show replace.tfplan
```

Đọc kỹ từng resource có dấu `-/+` hoặc `+/-`, thuộc tính gây replacement và các resource downstream có thể thay đổi theo. Đừng chỉ nhìn tổng số tài nguyên sẽ tạo, cập nhật hoặc xóa. Một replacement đơn lẻ có thể làm thay đổi endpoint mà nhiều ứng dụng đang sử dụng.

Sau khi plan được review và phê duyệt, áp dụng đúng file plan:

```bash
terraform apply replace.tfplan
```

Nếu state hoặc cấu hình thay đổi sau khi tạo plan, Terraform có thể từ chối áp dụng plan cũ. Khi đó cần tạo plan mới, review lại phạm vi tác động và xin phê duyệt theo quy trình của môi trường.

## 3. Đánh giá dữ liệu có thể mất hoặc bị thay đổi

Rủi ro dữ liệu phụ thuộc vào nơi dữ liệu được lưu và cách tài nguyên mới tiếp nhận dữ liệu. Không phải mọi replacement đều làm mất dữ liệu, nhưng cũng không thể giả định dữ liệu sẽ được giữ nguyên chỉ vì Terraform tạo thành công đối tượng mới.

Hãy xác định dữ liệu nằm trong thành phần nào:

| Vị trí dữ liệu | Rủi ro khi thay thế resource | Việc cần xác minh |
|---|---|---|
| Root disk hoặc ổ đĩa gắn trực tiếp với máy chủ | Ổ đĩa có thể bị xóa cùng máy chủ hoặc không được gắn vào máy mới | Chính sách xóa, lifecycle của volume, snapshot và quy trình attach lại |
| Database managed service | Instance mới có thể không chứa dữ liệu mới nhất | Backup, snapshot, replication, restore point và đồng bộ ghi trong thời gian chuyển đổi |
| Object storage | Dữ liệu thường có vòng đời độc lập với compute, nhưng có thể bị ảnh hưởng nếu bucket/key bị thay thế hoặc xóa | Resource nào quản lý bucket, retention, versioning và thao tác destroy |
| File system hoặc volume dùng chung | Dữ liệu có thể tồn tại độc lập nhưng kết nối tới client bị ngắt | Attachment, mount, access point, quyền và khả năng reconnect |
| Dữ liệu tạm trong memory/cache/local ephemeral disk | Có thể mất khi instance bị thay thế | Khả năng tái tạo, warm-up và nguồn dữ liệu chuẩn |

Trước khi thay thế resource có dữ liệu quan trọng, hãy kiểm tra:

1. Resource có quản lý dữ liệu trực tiếp hay chỉ cung cấp compute/network để truy cập dữ liệu ở nơi khác?
2. Volume, database, bucket hoặc file system có resource address và lifecycle độc lập không?
3. Khi xóa resource cha, provider có tự xóa tài nguyên phụ thuộc hoặc ổ đĩa gắn kèm không?
4. Backup/snapshot gần nhất có thể restore và đã được kiểm tra chưa?
5. Có thể đồng bộ dữ liệu thay đổi trong lúc tạo đối tượng mới không?
6. Có kế hoạch quay lại bản cũ nếu kiểm tra sau chuyển đổi thất bại không?

Backup chỉ hữu ích khi biết rõ phạm vi, thời điểm, tính nhất quán và cách khôi phục. Với database, snapshot ở thời điểm không nhất quán với giao dịch đang chạy có thể không đủ để phục hồi ứng dụng. Cần chọn quy trình backup phù hợp với engine và yêu cầu RPO/RTO.

## 4. Phân biệt vòng đời compute và vòng đời dữ liệu

Một thiết kế giảm rủi ro là tách tài nguyên compute khỏi tài nguyên lưu trữ có dữ liệu cần giữ. Ví dụ, máy chủ ứng dụng có thể được thay thế trong khi volume dữ liệu được quản lý như resource riêng.

```hcl
resource "aws_ebs_volume" "data" {
  availability_zone = var.availability_zone
  size              = 100
  type              = "gp3"

  tags = {
    Name = "application-data"
  }
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
}

resource "aws_volume_attachment" "data" {
  device_name = "/dev/sdf"
  volume_id   = aws_ebs_volume.data.id
  instance_id = aws_instance.app.id
}
```

Trong cấu hình này, EBS volume và EC2 instance có resource address riêng. Nếu instance cần replacement, volume không nhất thiết phải bị xóa theo, vì nó là một resource riêng. Attachment có thể cần thay đổi để gắn volume vào instance mới; thao tác này có thể làm gián đoạn truy cập dữ liệu trong khoảng thời gian detach/attach và mount lại.

Việc tách resource không tự bảo đảm an toàn dữ liệu. Cần xem tài liệu provider về `delete_on_termination`, chính sách xóa của volume, quy tắc detach, filesystem consistency và khả năng volume được gắn vào instance mới. Với volume chỉ có thể attach trong cùng Availability Zone, instance thay thế cũng phải đáp ứng điều kiện vùng phù hợp.

Với database, nên cân nhắc tách tầng compute khỏi storage hoặc dùng dịch vụ có cơ chế snapshot/replication và endpoint ổn định. Cách thiết kế phụ thuộc vào engine, mô hình HA và yêu cầu khôi phục.

## 5. Ảnh hưởng tới kết nối và định danh

Replacement có thể cấp ID, IP, DNS name, endpoint hoặc certificate mới. Các ứng dụng và hệ thống khác có thể đang lưu những giá trị cũ trong cấu hình, cache, firewall rule hoặc connection pool.

Các thành phần cần kiểm tra:

- **Địa chỉ mạng:** public/private IP, Elastic IP, subnet, route, security group và network interface.
- **Tên và endpoint:** DNS record, load balancer target, database endpoint, service discovery và URL được client cấu hình.
- **Xác thực và danh tính:** IAM role/profile, service account, certificate, secret và policy gắn với resource ID cũ.
- **Kết nối đang mở:** TCP session, database connection pool, websocket, job đang chạy và phiên làm việc lưu trong memory.
- **Tài nguyên phụ thuộc:** resource tham chiếu ID/ARN, data source truy vấn endpoint và module output được tiêu thụ ở nơi khác.

Ngay cả khi DNS giữ nguyên tên, kết nối hiện tại có thể bị đóng khi backend cũ bị xóa. Client cần có retry, timeout hợp lý và khả năng resolve lại địa chỉ. Nếu ứng dụng cache IP lâu hơn TTL hoặc không tái tạo connection pool, dịch vụ có thể tiếp tục lỗi sau khi resource mới đã sẵn sàng.

Hãy kiểm tra dependency graph và output được dùng ở các module khác để xác định tác động lan truyền. Tham chiếu trực tiếp giúp Terraform cập nhật các đối số phụ thuộc, nhưng không tự sửa cấu hình bên ngoài Terraform hoặc bảo đảm client reconnect thành công.

## 6. Ước lượng thời gian gián đoạn

Thời gian gián đoạn phụ thuộc vào thứ tự replacement, thời gian tạo resource mới, dữ liệu cần khôi phục, thao tác chuyển traffic và khả năng phục hồi của ứng dụng. Terraform plan cho biết thứ tự hành động dự kiến, nhưng không phải công cụ dự báo đầy đủ thời gian downtime.

Có thể chia thời gian thay thế thành các giai đoạn:

1. **Chuẩn bị:** tạo backup, snapshot, kiểm tra quota và xác nhận phương án rollback.
2. **Tạo mới:** khởi tạo resource, cài đặt phần mềm, gắn volume, đồng bộ dữ liệu và cấu hình kết nối.
3. **Kiểm tra:** health check, kiểm tra quyền, dữ liệu, endpoint và khả năng phục vụ request.
4. **Chuyển traffic:** cập nhật target group, DNS, route hoặc service discovery; drain kết nối cũ nếu cần.
5. **Dọn dẹp:** chỉ xóa resource cũ sau khi xác nhận resource mới ổn định và không còn client phụ thuộc.

Nếu hệ thống chỉ có một instance và cần dừng instance cũ trước khi tạo instance mới, downtime có thể bao gồm toàn bộ thời gian tạo, khởi động và kiểm tra máy mới. Nếu có thể tạo song song, đồng bộ dữ liệu và chuyển traffic sau health check, thời gian gián đoạn có thể giảm đáng kể.

Để ước lượng thực tế, hãy dùng thời gian triển khai đã đo trong môi trường tương tự, cộng thời gian restore/sync dữ liệu và thời gian chuyển kết nối. Kiểm tra cả trường hợp xấu như quota hết, health check thất bại hoặc restore chậm; đừng coi tốc độ tạo resource trung bình là cam kết downtime.

## 7. `create_before_destroy`: tạo mới trước khi xóa cũ

Lifecycle meta-argument `create_before_destroy` yêu cầu Terraform tạo replacement trước khi hủy đối tượng cũ:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    create_before_destroy = true
  }
}
```

Trong plan, replacement có thể được biểu diễn bằng `+/-`: tạo instance mới rồi mới xóa instance cũ. Cách này hữu ích khi hai đối tượng có thể cùng tồn tại và hệ thống cần duy trì năng lực phục vụ trong lúc chuẩn bị bản mới.

Tuy nhiên, `create_before_destroy` chỉ thay đổi thứ tự tạo/xóa. Nó không tự đồng bộ dữ liệu, kiểm tra health, chuyển traffic hay giữ nguyên kết nối. Nếu ứng dụng vẫn trỏ vào instance cũ, việc tạo instance mới chưa làm traffic chuyển sang bản mới.

Các điều kiện cần xem xét:

- Nền tảng có cho phép hai đối tượng cùng tên hoặc cùng định danh không?
- Có đủ quota, IP, địa chỉ mạng, license và dung lượng để chạy song song không?
- Tài nguyên mới có thể dùng chung dữ liệu hoặc cần bản sao riêng?
- Có load balancer, target registration hoặc cơ chế traffic switching không?
- Resource phụ thuộc có chấp nhận tồn tại đồng thời hai phiên bản không?

Một số nền tảng yêu cầu tên resource duy nhất hoặc không cho hai đối tượng cùng giữ một IP/endpoint. Trong trường hợp đó, `create_before_destroy` có thể thất bại khi tạo resource mới. Có thể cần đổi naming strategy, dùng blue-green với hai bộ resource riêng hoặc chấp nhận maintenance window.

Terraform có thể lan truyền `create_before_destroy` sang các dependency cần thiết để tránh thứ tự không hợp lệ. Điều này ảnh hưởng tới dependency graph và có thể khiến nhiều resource khác cũng cần hỗ trợ tồn tại đồng thời. Hãy xem toàn bộ plan thay vì chỉ xem resource có lifecycle block.

## 8. `prevent_destroy`: chặn thao tác phá hủy ngoài dự kiến

`prevent_destroy` yêu cầu Terraform báo lỗi nếu plan cần destroy resource trong khi lifecycle rule này còn hiện diện trong cấu hình:

```hcl
resource "aws_db_instance" "primary" {
  identifier = var.database_identifier
  # Các đối số cấu hình database khác

  lifecycle {
    prevent_destroy = true
  }
}
```

Rule này có thể bảo vệ database hoặc resource quan trọng khỏi một plan vô tình xóa chúng. Tuy nhiên, nó cũng chặn replacement vì replacement bao gồm hành động destroy đối tượng cũ. Nếu thuộc tính buộc thay thế, plan sẽ báo lỗi cho tới khi người vận hành xử lý lifecycle rule theo quy trình có kiểm soát.

`prevent_destroy` không phải cơ chế backup và không bảo đảm dữ liệu không thể bị xóa từ console/API bên ngoài Terraform. Ngoài ra, nếu resource block bị xóa khỏi cấu hình, lifecycle rule cũng không còn để bảo vệ resource; vì vậy không thể xem `prevent_destroy` là khóa xóa vĩnh viễn.

Khi cần thay thế database hoặc tài nguyên quan trọng, phải có phê duyệt rõ ràng, backup đã xác minh, phương án migration/restore và cửa sổ bảo trì. Chỉ gỡ hoặc điều chỉnh `prevent_destroy` trong thay đổi đã review, sau đó kiểm tra plan trước khi apply.

## 9. `replace_triggered_by` và chủ động yêu cầu replacement

Lifecycle rule `replace_triggered_by` yêu cầu Terraform thay thế resource khi resource hoặc thuộc tính được tham chiếu có hành động thay đổi trong plan. Nó hữu ích khi một thành phần cần được tạo lại để đồng bộ với thay đổi ở thành phần khác.

`replace_triggered_by` nhận tham chiếu tới resource hoặc thuộc tính resource; không thể trực tiếp đặt một biểu thức biến thuần làm trigger. Khi cần biến một giá trị đầu vào thành tín hiệu replacement, có thể dùng resource `terraform_data`:

```hcl
variable "config_revision" {
  type        = string
  description = "Phiên bản cấu hình cần đồng bộ với máy chủ"
}

resource "terraform_data" "config_revision" {
  triggers_replace = var.config_revision
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [terraform_data.config_revision]
  }
}
```

Khi `var.config_revision` thay đổi, `terraform_data.config_revision` được thay thế; `aws_instance.app` cũng được lên kế hoạch thay thế theo. Resource `terraform_data` là resource tích hợp của Terraform và cần phiên bản Terraform hỗ trợ nó. Chỉ dùng trigger khi thay đổi đó thực sự yêu cầu tái tạo đối tượng; nếu không, replacement có thể làm tăng downtime và chi phí không cần thiết.

Nếu instance được quản lý bởi Auto Scaling Group, nên đánh giá cơ chế rolling instance refresh của nhóm thay vì tạo một EC2 độc lập không đồng bộ với controller.

## 10. Chủ động yêu cầu thay thế bằng `-replace`

Đôi khi cấu hình không đổi nhưng người vận hành muốn thay thế một resource, ví dụ máy chủ có trạng thái hệ điều hành không còn đáng tin cậy hoặc cần tái tạo để khôi phục. Có thể yêu cầu replacement khi lập plan:

```bash
terraform plan -replace="aws_instance.app" -out=replace-app.tfplan
terraform show replace-app.tfplan
```

Sau khi review, áp dụng đúng plan:

```bash
terraform apply replace-app.tfplan
```

`-replace` làm rõ ý định thay thế trong plan và có thể được dùng thay cho quy trình `terraform taint` cũ. Không dùng lệnh này như thao tác khắc phục mặc định khi plan có drift; trước tiên cần hiểu nguyên nhân, dữ liệu và tác động của việc thay thế.

Nếu resource có `prevent_destroy = true`, replacement vẫn bị chặn. Nếu có `create_before_destroy`, Terraform sẽ cố tạo resource mới trước theo lifecycle rule đó, nhưng vẫn cần bảo đảm hai resource có thể tồn tại đồng thời.

## 11. Chiến lược blue-green và chuyển traffic

Blue-green là một chiến lược triển khai trong đó hai bộ môi trường cùng tồn tại trong một khoảng thời gian: bộ hiện tại (blue) tiếp tục phục vụ, bộ mới (green) được tạo và kiểm tra trước khi chuyển traffic. Sau khi xác nhận green hoạt động, traffic được chuyển sang green và blue được giữ lại trong thời gian rollback.

Terraform có thể quản lý các bộ resource, load balancer, target group, listener rule và cấu hình DNS tham gia quy trình. Tuy nhiên, chỉ bật `create_before_destroy` trên một resource không tự tạo ra blue-green hoàn chỉnh. Cần thiết kế hai tập tài nguyên có định danh riêng, cơ chế kiểm tra, chuyển traffic và bước dọn dẹp sau khi ổn định.

Một luồng chuyển đổi có kiểm soát:

1. Tạo bộ green với tên, target hoặc endpoint riêng.
2. Khôi phục hoặc đồng bộ dữ liệu theo chiến lược nhất quán của ứng dụng.
3. Chạy health check, smoke test và xác minh quyền/kết nối.
4. Chuyển một phần hoặc toàn bộ traffic qua listener, target group, DNS hoặc gateway.
5. Theo dõi lỗi, độ trễ và chỉ số nghiệp vụ sau chuyển đổi.
6. Giữ blue trong khoảng rollback đã định; chỉ xóa khi không còn kết nối hoặc yêu cầu quay lại.

Với database, blue-green cần xử lý ghi đồng thời, replication lag, schema compatibility và thứ tự chuyển writer. Một lần chuyển endpoint đơn giản có thể không đủ nếu hai phiên bản ứng dụng dùng schema không tương thích. Hãy thiết kế migration theo hướng expand-contract: thêm cấu trúc tương thích trước, triển khai ứng dụng mới, chuyển traffic, rồi mới loại bỏ cấu trúc cũ sau khi xác nhận.

## 12. Đánh giá ảnh hưởng tới resource phụ thuộc

Replacement của một resource có thể làm thay đổi các giá trị mà resource khác đang sử dụng. Ví dụ, thay VPC có thể làm subnet, route table, security group, network interface và máy chủ phụ thuộc phải thay đổi hoặc được tạo lại.

Trước khi apply, hãy lần theo dependency graph:

```bash
terraform graph
```

Kiểm tra các tham chiếu ID/ARN, output của module, data source và `depends_on`. Những resource phụ thuộc trực tiếp có thể được cập nhật theo giá trị mới; một số resource có thể cần replacement nếu thuộc tính nhận giá trị mới là bất biến.

Không phải mọi resource downstream đều tự động bị thay thế. Terraform sẽ đánh giá schema provider và quan hệ phụ thuộc để quyết định hành động cho từng resource. Hãy đọc plan đầy đủ, đặc biệt các hành động destroy/create lan truyền, thay đổi endpoint và data source bị trì hoãn.

Nếu resource được hệ thống bên ngoài Terraform sử dụng, dependency graph có thể không thể hiện đầy đủ quan hệ đó. Ví dụ client lưu IP tĩnh trong cấu hình hoặc một đối tác dùng endpoint trực tiếp. Cần bổ sung kiểm tra vận hành và kế hoạch thông báo/chuyển đổi cho các bên liên quan.

## 13. Quy trình review replacement trước khi apply

Trước khi phê duyệt một plan có replacement, hãy trả lời các câu hỏi sau:

| Nhóm đánh giá | Câu hỏi cần xác nhận |
|---|---|
| Lý do | Thuộc tính hoặc trigger nào buộc replacement? Có thể update tại chỗ không? |
| Dữ liệu | Dữ liệu nằm trên resource nào? Backup/snapshot đã hoàn tất và restore test chưa? |
| Lưu trữ | Volume/database/bucket có bị xóa cùng resource cha không? Chính sách retain/delete là gì? |
| Kết nối | IP, DNS, endpoint, certificate, firewall và client connection pool có thay đổi không? |
| Phụ thuộc | Resource/module nào dùng ID hoặc output của resource đang thay thế? |
| Downtime | Thời gian tạo mới, restore, health check, chuyển traffic và rollback là bao lâu? |
| Thứ tự | Có thể dùng `create_before_destroy` không? Có quota và định danh cho hai bản cùng tồn tại không? |
| Bảo vệ | `prevent_destroy`, quyền apply và phê duyệt có phù hợp với mức độ quan trọng không? |
| Rollback | Có thể quay lại resource cũ, restore backup hoặc chuyển traffic về phiên bản trước không? |

Trong production, nên lưu plan artifact có kiểm soát quyền truy cập, yêu cầu người review hiểu hành động thay thế và ghi nhận thời điểm thực hiện. File plan và state có thể chứa dữ liệu nhạy cảm, vì vậy cần bảo vệ chúng như dữ liệu vận hành quan trọng.

## 14. Lỗi thường gặp và cách xử lý

| Tình huống | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Plan đề xuất `-/+` | Thuộc tính thay đổi yêu cầu tạo mới và xóa cũ | Xác định thuộc tính gây replacement, đánh giá dữ liệu và downtime |
| `create_before_destroy` thất bại | Hai đối tượng không thể cùng tồn tại do tên, IP, quota hoặc giới hạn API | Dùng tên/định danh riêng, blue-green hoặc maintenance window phù hợp |
| Replacement làm mất dữ liệu | Dữ liệu nằm trên ổ đĩa hoặc resource bị xóa cùng compute | Tách storage, cấu hình retention, backup và kiểm thử restore |
| Client mất kết nối sau replacement | IP/endpoint đổi hoặc session cũ bị đóng | Dùng endpoint ổn định, load balancer, DNS TTL phù hợp và retry/reconnect |
| `prevent_destroy` chặn plan | Replacement hoặc destroy bị lifecycle rule ngăn | Xem lại phê duyệt và quy trình bảo vệ; không gỡ rule nếu chưa có phương án dữ liệu |
| `replace_triggered_by` gây nhiều replacement | Trigger tham chiếu resource/attribute thay đổi thường xuyên | Thu hẹp trigger tới thay đổi thực sự yêu cầu tái tạo |
| Plan replacement downstream ngoài dự kiến | Resource phụ thuộc thuộc tính bất biến nhận giá trị mới | Lần theo dependency graph và đánh giá từng resource downstream |
| Apply plan cũ bị từ chối | State hoặc điều kiện thực tế đã thay đổi sau khi plan được tạo | Tạo plan mới, review lại và phê duyệt lại |

## 15. Thực hành tốt khi quản lý replacement

Hãy coi replacement là một thay đổi vận hành có rủi ro, không chỉ là một dòng trong plan. Đọc thuộc tính gây thay thế, phân biệt dữ liệu với compute, xác minh backup/restore, lần theo resource phụ thuộc và đánh giá endpoint/kết nối. Dùng `create_before_destroy` khi hai đối tượng có thể cùng tồn tại và có cơ chế chuyển traffic; dùng `prevent_destroy` như một lớp chặn bổ sung cho tài nguyên quan trọng; dùng `replace_triggered_by` hoặc `-replace` khi có lý do tái tạo rõ ràng.

Không có lifecycle meta-argument nào tự bảo đảm zero downtime hoặc bảo toàn dữ liệu. Kết quả phụ thuộc vào kiến trúc lưu trữ, khả năng chạy song song, cơ chế đồng bộ dữ liệu, cách chuyển traffic và khả năng phục hồi của ứng dụng. Một quy trình replacement tốt kết hợp plan được review, backup có thể khôi phục, dependency graph được hiểu rõ, chuyển đổi có kiểm tra và phương án rollback đã diễn tập. Điều đó giúp Terraform thay thế tài nguyên có kiểm soát, giảm nguy cơ mất dữ liệu và giới hạn thời gian gián đoạn dịch vụ.
