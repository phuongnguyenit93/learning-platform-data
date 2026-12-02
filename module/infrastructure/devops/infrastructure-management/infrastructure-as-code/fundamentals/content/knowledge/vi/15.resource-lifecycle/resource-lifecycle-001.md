# Tạo mới, cập nhật tại chỗ, thay thế và xóa tài nguyên

Một khai báo Infrastructure as Code (IaC) mô tả tài nguyên và trạng thái mong muốn của tài nguyên đó. Khi cấu hình thay đổi hoặc trạng thái thực tế khác với mô tả, công cụ IaC phải quyết định cách đưa hệ thống đến trạng thái đích. Những hành động chính trong vòng đời tài nguyên là **tạo mới**, **cập nhật tại chỗ**, **thay thế** và **xóa**.

Các hành động này có mức ảnh hưởng khác nhau. Cập nhật một tag thường ít rủi ro hơn thay thế máy chủ; xóa một bucket có thể ảnh hưởng trực tiếp đến dữ liệu; thay thế một mạng có thể tác động đến nhiều tài nguyên phụ thuộc. Vì vậy, người vận hành cần hiểu vì sao công cụ chọn một hành động, tài nguyên nào bị ảnh hưởng và thứ tự thực hiện trước khi áp dụng kế hoạch.

## 1. Vòng đời tài nguyên trong IaC

Một tài nguyên thường đi qua các trạng thái:

1. **Chưa được quản lý:** tài nguyên chưa tồn tại hoặc chưa được đưa vào state của công cụ.
2. **Được tạo:** công cụ gọi API hoặc cơ chế quản lý để tạo tài nguyên theo cấu hình.
3. **Đang được quản lý:** state liên kết địa chỉ cấu hình với ID thực tế; công cụ có thể đọc và đối chiếu thuộc tính.
4. **Được cập nhật:** một số thuộc tính thay đổi mà tài nguyên vẫn giữ nguyên danh tính và ID.
5. **Được thay thế:** tài nguyên cũ bị hủy và một tài nguyên mới được tạo để đáp ứng yêu cầu.
6. **Được xóa:** tài nguyên bị loại bỏ khỏi hệ thống đích và ánh xạ quản lý được cập nhật.

Không phải mọi tài nguyên đều hỗ trợ mọi kiểu cập nhật. Khả năng cập nhật tại chỗ hay yêu cầu thay thế phụ thuộc vào API của nền tảng, loại tài nguyên, thuộc tính thay đổi và cách provider triển khai schema.

Với Terraform, resource block mô tả trạng thái mong muốn. Provider đọc trạng thái hiện tại, gửi yêu cầu tạo/cập nhật/xóa và trả thông tin tài nguyên để Terraform ghi vào state. State giúp công cụ nhận biết đối tượng nào đang được quản lý; hệ thống đích vẫn là nơi tài nguyên thực tế tồn tại.

## 2. Tạo mới tài nguyên

Tạo mới xảy ra khi cấu hình khai báo một tài nguyên nhưng công cụ chưa có ánh xạ đến một đối tượng đang được quản lý tương ứng. Công cụ xác định đầu vào, xử lý các quan hệ phụ thuộc rồi gọi provider để tạo tài nguyên trên nền tảng.

Ví dụ, Terraform khai báo một bucket lưu log:

~~~hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = "example-application-logs"

  tags = {
    Purpose   = "application-logs"
    ManagedBy = "terraform"
  }
}
~~~

Trong lần áp dụng đầu tiên, Terraform có thể đề xuất tạo bucket nếu tài nguyên chưa tồn tại và cấu hình hợp lệ. Khi tạo thành công, provider trả về các thuộc tính như tên hoặc ID tài nguyên; Terraform ghi nhận ánh xạ trong state.

Trước khi tạo mới, cần kiểm tra:

- Tên hoặc định danh có duy nhất trong phạm vi nền tảng yêu cầu không?
- Tài nguyên có phụ thuộc vào mạng, role, key mã hóa hoặc tài nguyên nền tảng nào không?
- Provider và danh tính thực thi có đủ quyền tạo tài nguyên không?
- Quota, giới hạn vùng và chính sách tổ chức có cho phép tạo không?
- Cấu hình mặc định có đáp ứng yêu cầu bảo mật và vận hành không?

Nếu tài nguyên đã tồn tại nhưng chưa được state quản lý, công cụ có thể báo xung đột thay vì tự nhận quyền sở hữu. Trong trường hợp muốn chuyển tài nguyên hiện hữu vào quản lý IaC, cần khai báo cấu hình phù hợp rồi dùng quy trình import của công cụ. Không nên tạo một tài nguyên trùng chỉ vì state chưa có ánh xạ.

## 3. Cập nhật tại chỗ

Cập nhật tại chỗ (in-place update) xảy ra khi provider và nền tảng có thể thay đổi một hoặc nhiều thuộc tính mà không cần hủy tài nguyên hiện tại. Danh tính và mã định danh chính của tài nguyên thường được giữ nguyên.

Ví dụ, đổi tag của máy chủ hoặc cập nhật một số tham số có thể được nền tảng hỗ trợ trực tiếp:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name        = "application-web"
    Environment = var.environment
    Owner       = "platform-team"
  }
}
~~~

Nếu chỉ đổi một tag và provider xác định thuộc tính đó có thể cập nhật tại chỗ, kế hoạch có thể hiển thị một thay đổi cập nhật thay vì tạo lại máy chủ.

Một cập nhật tại chỗ vẫn có thể gây tác động vận hành. Thay đổi cấu hình database, security group hoặc dung lượng dịch vụ có thể làm gián đoạn kết nối, yêu cầu khởi động lại hoặc ảnh hưởng hiệu năng. Vì vậy, không nên xem ký hiệu update là bảo đảm không downtime.

Khi đánh giá cập nhật, hãy xem:

- Thuộc tính nào thay đổi và giá trị cũ/mới là gì?
- API có áp dụng ngay hay cần thời gian hội tụ?
- Dịch vụ có cần restart, failover hoặc tái cấu hình client không?
- Các workload đang sử dụng tài nguyên có bị ảnh hưởng không?
- Có thể cập nhật theo từng bước hoặc theo rolling strategy không?

## 4. Thay thế tài nguyên

Thay thế (replacement) là hành động hủy tài nguyên hiện tại và tạo một tài nguyên mới để đáp ứng cấu hình mong muốn. Việc thay thế thường xảy ra khi thuộc tính thay đổi không thể được cập nhật tại chỗ, hoặc khi một điều kiện khác yêu cầu provider tạo lại tài nguyên.

Một số nguyên nhân phổ biến:

- Thuộc tính được nền tảng xác định là bất biến sau khi tạo.
- Thay đổi image hoặc cấu hình khởi tạo yêu cầu tạo máy chủ mới.
- Thay đổi định danh hoặc quan hệ gắn kết không hỗ trợ cập nhật.
- Một tài nguyên được yêu cầu thay thế bởi thay đổi có chủ đích trong cấu hình.
- Meta-argument hoặc trigger trong IaC yêu cầu tạo lại khi một giá trị liên quan thay đổi.

Ví dụ, thay đổi AMI của một EC2 instance thường khiến Terraform đề xuất thay thế instance vì image được dùng khi khởi tạo máy. Kế hoạch cần được kiểm tra để biết instance mới sẽ được tạo trước hay sau khi instance cũ bị hủy.

Trong Terraform plan, một số ký hiệu thường gặp:

| Ký hiệu | Ý nghĩa |
|---|---|
| + | Tạo tài nguyên |
| ~ | Cập nhật tài nguyên tại chỗ |
| - | Xóa tài nguyên |
| -/+ | Thay thế: hủy tài nguyên cũ rồi tạo tài nguyên mới |
| +/- | Thay thế: tạo tài nguyên mới rồi hủy tài nguyên cũ |

Ký hiệu hiển thị giúp nhận biết loại hành động, nhưng người rà soát vẫn cần đọc chi tiết thuộc tính thay đổi, phụ thuộc và phần tóm tắt kế hoạch. Một kế hoạch có thể chứa nhiều hành động liên quan nhau, không chỉ một resource block.

## 5. Thứ tự khi thay thế: hủy trước hay tạo trước

Mặc định, nhiều tình huống thay thế trong Terraform sử dụng thứ tự hủy tài nguyên cũ rồi mới tạo tài nguyên mới. Cách này tránh tồn tại đồng thời hai tài nguyên, nhưng có thể tạo khoảng gián đoạn hoặc làm dịch vụ không sẵn sàng trong lúc chuyển đổi.

Terraform hỗ trợ lifecycle rule create_before_destroy để yêu cầu tạo tài nguyên thay thế trước khi hủy tài nguyên cũ:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    create_before_destroy = true
  }
}
~~~

Với tùy chọn này, công cụ cố gắng tạo instance mới trước, sau đó mới xóa instance cũ. Cách làm có thể giảm thời gian gián đoạn, nhưng chỉ phù hợp khi nền tảng cho phép hai tài nguyên cùng tồn tại trong giai đoạn chuyển đổi.

Các điều kiện cần kiểm tra:

- Tên hoặc địa chỉ tài nguyên có yêu cầu duy nhất khiến hai phiên bản không thể cùng tồn tại không?
- Quota có đủ để giữ đồng thời tài nguyên cũ và mới không?
- Tài nguyên phụ thuộc có thể chuyển sang ID mới như thế nào?
- Load balancer hoặc cơ chế định tuyến có thể đưa lưu lượng sang tài nguyên mới trước khi xóa cũ không?
- Dữ liệu có cần đồng bộ hoặc migration giữa hai tài nguyên không?

create_before_destroy không tự xây dựng chiến lược zero-downtime hoàn chỉnh. Nó điều khiển thứ tự vòng đời trong đồ thị Terraform; việc chuyển lưu lượng, kiểm tra health, đồng bộ dữ liệu và rollback vẫn cần được thiết kế.

Tùy chọn này có thể lan truyền qua các phụ thuộc. Khi tài nguyên phụ thuộc cũng cần được tạo trước để hỗ trợ tài nguyên mới, Terraform có thể áp dụng hành vi tương ứng cho các phụ thuộc theo quy tắc lifecycle. Vì vậy, cần đọc toàn bộ plan thay vì chỉ xem resource được khai báo create_before_destroy.

## 6. Xóa tài nguyên

Xóa xảy ra khi tài nguyên được yêu cầu loại bỏ khỏi hệ thống đích. Trong mô hình khai báo, điều này thường xuất hiện khi resource block bị xóa khỏi cấu hình hoặc khi người vận hành yêu cầu hủy tài nguyên trong phạm vi quản lý.

Ví dụ, nếu bucket không còn được khai báo và đang được Terraform quản lý, kế hoạch có thể đề xuất xóa bucket tương ứng. Tác động phụ thuộc vào loại tài nguyên và chính sách nền tảng:

- Máy ảo có thể bị dừng và xóa; dữ liệu trên đĩa tạm có thể mất.
- Volume có thể bị xóa hoặc giữ lại tùy cấu hình và nền tảng.
- Database có thể mất dữ liệu nếu không có backup hoặc retention phù hợp.
- Bucket có thể không xóa được khi còn object hoặc có thể xóa dữ liệu nếu provider và API thực hiện thao tác đó.
- DNS record bị xóa có thể làm client không phân giải được tên dịch vụ.

Trước khi xóa, cần xác định chủ sở hữu, dữ liệu, tài nguyên phụ thuộc, chính sách lưu giữ và khả năng khôi phục. Với tài nguyên quan trọng, nên có backup đã kiểm chứng và quy trình phê duyệt riêng.

### Bảo vệ tài nguyên khỏi thao tác xóa ngoài ý muốn

Terraform có lifecycle rule prevent_destroy:

~~~hcl
resource "aws_db_instance" "primary" {
  identifier        = "application-primary"
  allocated_storage = 100
  engine            = "postgres"
  instance_class    = "db.t3.medium"

  lifecycle {
    prevent_destroy = true
  }
}
~~~

Khi resource block còn tồn tại với prevent_destroy = true, Terraform từ chối kế hoạch phá hủy tài nguyên đó. Cơ chế này giúp phát hiện một số thao tác xóa ngoài ý muốn.

Đây không phải là cơ chế bảo vệ dữ liệu độc lập. Nếu xóa hẳn resource block khỏi cấu hình, quy tắc prevent_destroy cũng không còn trong cấu hình để ngăn hành động xóa được đề xuất. Nền tảng có thể có thêm deletion protection, policy hoặc quyền IAM ngăn xóa; với tài nguyên quan trọng nên kết hợp các lớp bảo vệ và backup.

## 7. Các lifecycle meta-arguments thường gặp trong Terraform

Terraform cung cấp khối lifecycle để điều chỉnh một số hành vi quản lý tài nguyên:

| Meta-argument | Tác dụng | Lưu ý |
|---|---|---|
| create_before_destroy | Tạo tài nguyên thay thế trước khi hủy tài nguyên cũ | Cần quota, tên và thiết kế chuyển đổi cho phép tồn tại đồng thời |
| prevent_destroy | Chặn kế hoạch phá hủy khi quy tắc còn áp dụng cho resource | Không thay thế deletion protection và backup của nền tảng |
| ignore_changes | Bỏ qua thay đổi của thuộc tính được chỉ định khi lập kế hoạch cập nhật | Có thể che giấu drift nếu dùng quá rộng |
| replace_triggered_by | Yêu cầu thay thế resource khi tài nguyên hoặc thuộc tính được chỉ định thay đổi | Cần bảo đảm việc thay thế thực sự cần thiết |
| precondition | Kiểm tra điều kiện trước khi thực hiện thao tác liên quan | Nên dùng để phát hiện giả định không hợp lệ sớm |
| postcondition | Kiểm tra điều kiện sau khi đọc hoặc tạo tài nguyên | Không thay thế kiểm tra vận hành đầu cuối |

Ví dụ dùng replace_triggered_by:

~~~hcl
resource "terraform_data" "application_release" {
  triggers_replace = var.release_id
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [
      terraform_data.application_release
    ]
  }
}
~~~

Khi giá trị release thay đổi, triggers_replace làm terraform_data.application_release được thay thế; replace_triggered_by sau đó yêu cầu thay thế instance. Đây là cơ chế cần dùng có chủ đích vì nó có thể tạo ra thay đổi lớn ngay cả khi các thuộc tính cấu hình khác không đổi.

ignore_changes cần được dùng thận trọng. Ví dụ, nếu một hệ thống ngoài IaC thường xuyên ghi tag lên tài nguyên, có thể bỏ qua một thuộc tính tag cụ thể theo schema phù hợp. Nếu bỏ qua toàn bộ thuộc tính rộng, công cụ có thể không còn phát hiện thay đổi mà nhóm thực sự cần quản lý.

## 8. Quan hệ phụ thuộc quyết định thứ tự tạo và xóa

Các tài nguyên thường phụ thuộc nhau. Máy chủ cần subnet; subnet cần VPC; instance có thể cần role và security group. Công cụ IaC xây dựng đồ thị phụ thuộc để xác định thứ tự thao tác.

~~~mermaid
flowchart TD
    A["VPC"] --> B["Subnet"]
    B --> C["Máy chủ"]
    D["Security group"] --> C
    E["IAM role"] --> C
    C --> F["Target group / health check"]
    F --> G["Load balancer routing"]
~~~

Khi tạo, công cụ thường tạo các thành phần nền tảng trước rồi mới tạo thành phần phụ thuộc. Khi xóa, thứ tự thường đảo ngược để không xóa tài nguyên mà thành phần khác vẫn cần.

Ví dụ, máy chủ cần subnet nên subnet phải tồn tại trước khi máy chủ được tạo. Khi hủy môi trường, máy chủ cần được gỡ trước subnet. Các tham chiếu thuộc tính thường giúp Terraform suy ra phụ thuộc ngầm; depends_on có thể dùng khi có quan hệ phụ thuộc thực tế nhưng không thể hiện qua tham chiếu trực tiếp.

Nếu một thay đổi thay thế tài nguyên nền tảng, các tài nguyên phụ thuộc có thể cần cập nhật hoặc thay thế theo. Vì vậy, một thay đổi nhỏ ở resource gốc đôi khi tạo ra một plan lớn. Người rà soát cần xem toàn bộ đồ thị hành động và các resource bị ảnh hưởng gián tiếp.

## 9. Đọc và rà soát kế hoạch thay đổi

Kế hoạch (plan) cho biết công cụ dự kiến làm gì trước khi thay đổi hệ thống đích. Với Terraform, quy trình cơ bản:

~~~bash
terraform validate
terraform plan -out=tfplan
terraform show tfplan
~~~

Sau khi rà soát và được phê duyệt, có thể áp dụng đúng plan đã lưu:

~~~bash
terraform apply tfplan
~~~

Trong pipeline thực tế, cần bảo vệ plan artifact và gắn nó với commit, môi trường, workspace/backend và danh tính đã dùng để tạo plan. Không nên áp dụng một plan cũ sau khi cấu hình hoặc trạng thái thực tế đã thay đổi đáng kể.

Khi đọc plan, hãy kiểm tra:

1. Có bao nhiêu tài nguyên được tạo, cập nhật, thay thế và xóa?
2. Tài nguyên nào bị thay thế và thuộc tính nào khiến provider yêu cầu thay thế?
3. Thứ tự thay thế là hủy trước hay tạo trước?
4. Có tài nguyên chứa dữ liệu hoặc dùng chung nào bị tác động không?
5. Có phụ thuộc nào khiến hành động lan sang các tài nguyên khác không?
6. Có giá trị nhạy cảm hoặc thay đổi quyền truy cập nào cần rà soát riêng không?
7. Plan có đúng môi trường, backend và danh tính thực thi không?

Nếu plan chứa thao tác xóa hoặc thay thế ngoài dự kiến, hãy dừng và tìm nguyên nhân. Không nên apply chỉ vì lệnh plan kết thúc thành công.

## 10. Drift và hành động vòng đời

Drift (sai lệch cấu hình) xảy ra khi trạng thái thực tế khác với trạng thái được mô tả hoặc theo dõi. Drift có thể xuất hiện do thao tác thủ công, công cụ khác, chính sách tự động của nền tảng hoặc thay đổi ngoài quy trình IaC.

Khi đọc lại trạng thái, công cụ có thể phát hiện:

- Thuộc tính bị sửa ngoài mã nguồn và cần cập nhật tại chỗ.
- Tài nguyên bị xóa ngoài nền tảng và cần tạo lại nếu vẫn được khai báo.
- Tài nguyên bị thay đổi theo cách khiến provider yêu cầu thay thế.
- Tài nguyên mới được tạo bên ngoài và chưa được quản lý trong state.

Không phải mọi khác biệt đều cần tự động ghi đè. Nhóm cần xác định thay đổi thủ công có hợp lệ không, có cần cập nhật mã nguồn để phản ánh ý định mới hay cần khôi phục trạng thái cũ. Nếu tài nguyên được thay đổi có chủ đích, hãy cập nhật cấu hình và kiểm thử kế hoạch trước khi áp dụng.

## 11. Thay đổi an toàn cho tài nguyên có trạng thái hoặc dữ liệu

Tài nguyên có dữ liệu bền vững như database, volume và bucket cần quy trình chặt chẽ hơn máy chủ có thể thay thế dễ dàng.

Trước khi thay thế hoặc xóa:

- Xác định dữ liệu nào nằm trong tài nguyên và ai chịu trách nhiệm.
- Kiểm tra backup mới nhất và thực hiện thử khôi phục khi cần.
- Xem retention, versioning, deletion protection và chính sách lưu trữ.
- Xác định thời gian gián đoạn cho phép và phương án chuyển đổi.
- Kiểm tra các client, workload và hệ thống khác đang phụ thuộc.
- Lập kế hoạch migration, đồng bộ dữ liệu và chuyển endpoint.
- Chuẩn bị phương án quay lui hoặc khôi phục nếu tài nguyên mới không hoạt động.

Với database, chiến lược thay thế có thể là tạo database mới, sao chép hoặc phục hồi dữ liệu, kiểm tra ứng dụng, chuyển kết nối rồi mới ngừng database cũ. create_before_destroy chỉ hỗ trợ thứ tự tạo/hủy ở tầng tài nguyên; nó không tự thực hiện migration dữ liệu hoặc bảo đảm tính nhất quán giao dịch.

## 12. Phục hồi khi thao tác vòng đời thất bại

Một lần apply có thể dừng giữa chừng do timeout, quota, lỗi API hoặc mất kết nối. Khi đó, một số tài nguyên có thể đã được tạo hoặc cập nhật trong khi các bước khác chưa hoàn tất.

Quy trình phục hồi nên:

1. Đọc lỗi và xác định hành động cuối cùng đã hoàn tất.
2. Đọc lại state và trạng thái thực tế trên nền tảng.
3. Kiểm tra tài nguyên nào đã được tạo, cập nhật hoặc xóa.
4. Không chạy lại lệnh tạo thủ công nếu chưa xác định tài nguyên đã tồn tại hay chưa.
5. Tạo plan mới để đối chiếu trạng thái hiện tại với cấu hình mong muốn.
6. Rà soát các hành động còn lại rồi mới tiếp tục.

Không nên chỉnh sửa trực tiếp state để làm cho plan trông có vẻ sạch nếu chưa hiểu ánh xạ tài nguyên. Nếu cần import, move hoặc thao tác state, hãy dùng lệnh được công cụ hỗ trợ, sao lưu state và tuân theo cơ chế khóa.

## 13. Ví dụ đọc một thay đổi có thể gây thay thế

Giả sử một máy chủ ứng dụng đang chạy với AMI cũ. Nhóm cập nhật biến ami_id sang image mới. Plan cho thấy instance sẽ bị thay thế:

~~~hcl
variable "ami_id" {
  type = string
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Name = "application-web"
  }
}
~~~

Người rà soát cần xác định:

- AMI mới có chứa đúng phiên bản hệ điều hành và ứng dụng không?
- Máy chủ có lưu dữ liệu cục bộ cần giữ lại không?
- Địa chỉ IP hoặc DNS có thay đổi không?
- Load balancer có thể tiếp tục phục vụ từ instance cũ trong lúc instance mới khởi tạo không?
- Health check có xác nhận instance mới sẵn sàng trước khi chuyển lưu lượng không?
- Có đủ quota để hai instance cùng tồn tại nếu dùng create-before-destroy không?

Nếu ứng dụng không lưu dữ liệu cục bộ và nằm sau load balancer, có thể thiết kế triển khai thay thế theo từng đợt. Nếu instance giữ dữ liệu quan trọng hoặc có endpoint cố định, cần chiến lược migration và chuyển đổi riêng.

## 14. Nguyên tắc quản lý vòng đời tài nguyên

- Hiểu rõ provider hỗ trợ thuộc tính nào cập nhật tại chỗ và thuộc tính nào yêu cầu thay thế.
- Rà soát plan để phân biệt create, update, replace và delete.
- Kiểm tra thứ tự tạo/hủy cùng các tài nguyên phụ thuộc.
- Dùng create_before_destroy khi có thể chạy song song và có kế hoạch chuyển đổi hoàn chỉnh.
- Dùng prevent_destroy như một lớp bảo vệ trong cấu hình, kết hợp deletion protection và backup ở nền tảng.
- Hạn chế ignore_changes để không che giấu drift cần quản lý.
- Xem xét dữ liệu, downtime, quota, định danh và endpoint trước khi thay thế hoặc xóa.
- Xác minh trạng thái thực tế và state sau khi apply hoặc sau sự cố.
- Lưu plan, phê duyệt và lịch sử thay đổi để truy vết vòng đời tài nguyên.

Tạo mới, cập nhật tại chỗ, thay thế và xóa là những hành động cơ bản quyết định cách hạ tầng thay đổi theo thời gian. Khi hiểu nguyên nhân và tác động của từng hành động, người vận hành có thể đọc plan chính xác hơn, bảo vệ tài nguyên có dữ liệu và triển khai thay đổi có kiểm soát.
