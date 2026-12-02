# Thay thế tài nguyên ảnh hưởng đến danh tính và các thành phần phụ thuộc

Trong Infrastructure as Code (IaC), thay đổi cấu hình không phải lúc nào cũng chỉ cập nhật một thuộc tính của tài nguyên đang chạy. Có những thuộc tính mà nền tảng hoặc provider không cho phép sửa tại chỗ. Khi các thuộc tính đó thay đổi, công cụ phải hủy tài nguyên cũ và tạo tài nguyên mới. Quá trình này được gọi là thay thế tài nguyên (resource replacement).

Thay thế có thể làm thay đổi định danh vật lý, địa chỉ mạng, endpoint, khóa tham chiếu hoặc trạng thái của các thành phần đang sử dụng tài nguyên đó. Nếu không xem xét quan hệ phụ thuộc, một thay đổi tưởng như nhỏ có thể gây gián đoạn dịch vụ, mất dữ liệu hoặc khiến các hệ thống bên ngoài tiếp tục gọi đến tài nguyên cũ.

Bài viết sử dụng Terraform để minh họa cách nhận diện replacement, hiểu tác động đến danh tính và dependency graph, lựa chọn thứ tự tạo/xóa, bảo vệ tài nguyên có dữ liệu và kiểm soát quá trình chuyển đổi.

## 1. Cập nhật tại chỗ và thay thế tài nguyên

Khi một thuộc tính thay đổi, provider quyết định có thể cập nhật tài nguyên hiện tại hay cần thay thế. Quyết định này phụ thuộc API của nền tảng và schema của provider.

Có ba tình huống thường gặp:

- **Cập nhật tại chỗ (in-place update):** tài nguyên giữ nguyên định danh vật lý; một hoặc nhiều thuộc tính được cập nhật.
- **Thay thế (replacement):** tài nguyên cũ bị hủy và một tài nguyên mới được tạo. Định danh vật lý thường thay đổi.
- **Không có thay đổi:** giá trị cấu hình và trạng thái thực tế đã khớp nhau.

Ví dụ, đổi một tag thường có thể cập nhật tại chỗ. Đổi thuộc tính image hoặc một thuộc tính mạng không thể sửa sau khi tạo có thể yêu cầu thay thế, tùy loại tài nguyên và provider.

Plan của Terraform thể hiện loại thao tác dự kiến:

| Ký hiệu thường thấy | Ý nghĩa |
|---|---|
| ~ update in-place | Cập nhật tài nguyên hiện tại |
| -/+ destroy and then create replacement | Hủy tài nguyên cũ trước, sau đó tạo tài nguyên mới |
| +/- create replacement and then destroy | Tạo tài nguyên mới trước, sau đó hủy tài nguyên cũ |
| + create | Tạo tài nguyên mới |
| - destroy | Hủy tài nguyên |

Không nên đoán thuộc tính nào gây replacement chỉ từ tên thuộc tính. Hãy đọc plan và tài liệu provider của resource đang dùng. Một thuộc tính có thể được cập nhật tại chỗ ở phiên bản provider hoặc loại tài nguyên này nhưng buộc thay thế ở trường hợp khác.

## 2. Địa chỉ logic và định danh vật lý

Terraform phân biệt địa chỉ resource trong cấu hình với định danh của đối tượng trên nền tảng.

Ví dụ, địa chỉ logic có thể là:

~~~text
aws_instance.application
~~~

Sau khi tạo, provider trả về một ID vật lý như instance ID. Khi tài nguyên bị thay thế, địa chỉ logic có thể vẫn giữ nguyên là aws_instance.application, nhưng ID vật lý sẽ chuyển sang giá trị mới.

Điều này có nghĩa:

- Mã nguồn vẫn tham chiếu cùng một địa chỉ Terraform.
- Đối tượng thực tế trên cloud đã đổi.
- Output như instance ID hoặc private IP có thể đổi.
- Các resource tham chiếu đến thuộc tính mới có thể cần cập nhật hoặc thay thế.
- Hệ thống bên ngoài Terraform có thể vẫn lưu ID hoặc endpoint cũ.

Có thể hình dung:

~~~mermaid
flowchart LR
    ADDR["Địa chỉ logic: aws_instance.application"] --> OLD["ID cũ: i-old"]
    ADDR --> NEW["ID mới: i-new"]
    OLD -. "sau replacement" .-> NEW
    NEW --> DEP["Các thành phần tiêu thụ ID mới"]
~~~

Địa chỉ logic giúp Terraform duy trì ánh xạ trong state. Nó không bảo đảm đối tượng vật lý sẽ tồn tại mãi với cùng ID.

### Danh tính của resource trong for_each và count

Khi dùng for_each, key của mỗi instance là một phần của địa chỉ logic. Ví dụ:

~~~hcl
resource "aws_instance" "service" {
  for_each = var.services

  ami           = each.value.ami_id
  instance_type = each.value.instance_type
}
~~~

Một instance có địa chỉ dạng aws_instance.service["catalog"]. Nếu đổi key catalog thành catalog-api, Terraform có thể xem đó là một địa chỉ khác và đề xuất xóa instance cũ, tạo instance mới, trừ khi có mapping di chuyển địa chỉ phù hợp.

Với count, địa chỉ dùng chỉ số như aws_instance.service[0]. Khi danh sách thay đổi thứ tự, chỉ số có thể trỏ sang phần tử khác và dẫn đến thay đổi ngoài dự kiến. Với các đối tượng có tên hoặc danh tính ổn định, for_each với key ổn định thường dễ quản lý hơn.

Nếu chỉ đổi địa chỉ trong cấu hình mà vẫn muốn quản lý cùng một đối tượng vật lý, hãy xem xét moved block hoặc state move. Đó là thao tác đổi địa chỉ state, khác với replacement tạo đối tượng vật lý mới.

## 3. Nguyên nhân khiến Terraform phải thay thế

Replacement thường xuất hiện khi một thuộc tính không thể thay đổi sau khi tài nguyên được tạo hoặc khi thiết kế yêu cầu tạo một đối tượng mới.

Một số nguyên nhân:

- Image ID hoặc boot configuration thay đổi.
- Thuộc tính network chỉ được xác định lúc tạo.
- Tên định danh duy nhất phải đổi.
- Loại hoặc cấu trúc tài nguyên không hỗ trợ chuyển đổi tại chỗ.
- Một resource được tham chiếu làm trigger yêu cầu resource khác tạo lại.
- Người vận hành yêu cầu thay thế có chủ đích để khôi phục trạng thái sạch.

Ví dụ:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.approved_ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name = "application"
  }
}
~~~

Nếu provider xác định thay đổi approved_ami_id yêu cầu thay thế instance, plan sẽ chỉ ra thuộc tính gây replacement. Đổi instance_type có thể cập nhật tại chỗ hoặc thay thế tùy provider và loại instance. Cần dựa vào plan thực tế thay vì giả định.

Để yêu cầu thay thế có chủ đích, Terraform hỗ trợ:

~~~bash
terraform plan -replace="aws_instance.application"
~~~

Lệnh này yêu cầu plan thay thế resource được chỉ định. Nó không tự bảo đảm downtime thấp hoặc dữ liệu được giữ lại. Cần xem toàn bộ plan, các dependency và khả năng tạo song song trước khi apply.

## 4. Dependency graph và tác động dây chuyền

Resource có thể phụ thuộc vào nhau thông qua tham chiếu thuộc tính hoặc depends_on. Terraform dùng những quan hệ này để xây dựng dependency graph và xác định thứ tự tạo, cập nhật, thay thế và hủy.

Ví dụ:

~~~hcl
resource "aws_security_group" "application" {
  name   = "application"
  vpc_id = var.vpc_id
}

resource "aws_instance" "application" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.subnet_id
  vpc_security_group_ids = [aws_security_group.application.id]
}

resource "aws_lb_target_group_attachment" "application" {
  target_group_arn = aws_lb_target_group.application.arn
  target_id        = aws_instance.application.id
  port             = 8080
}
~~~

Instance phụ thuộc vào security group vì tham chiếu ID của security group. Target group attachment phụ thuộc vào instance ID. Nếu instance bị thay thế và ID mới khác ID cũ, attachment phải được cập nhật để trỏ đến instance mới. Provider có thể cập nhật attachment tại chỗ hoặc thay thế nó tùy schema.

Quan hệ tham chiếu giúp Terraform biết dữ liệu cần truyền và thứ tự thực hiện. Tuy nhiên, dependency ordering không đồng nghĩa mọi dependent resource luôn bị thay thế.

### depends_on chỉ thiết lập thứ tự

depends_on khai báo phụ thuộc rõ ràng khi Terraform không thể suy ra quan hệ qua tham chiếu thuộc tính:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  depends_on = [
    aws_iam_role_policy_attachment.application
  ]
}
~~~

Quan hệ này yêu cầu Terraform xử lý policy attachment trước khi hoàn tất thao tác phụ thuộc theo graph. Bản thân depends_on không nói rằng instance phải thay thế khi policy attachment thay đổi. Nếu cần buộc replacement khi một resource khác thay đổi, hãy dùng replace_triggered_by phù hợp.

Khi hủy tài nguyên, thứ tự phụ thuộc thường được đảo ngược: thành phần tiêu thụ được xử lý trước tài nguyên mà nó phụ thuộc. Điều này giúp tránh xóa một mạng hoặc security group trong khi tài nguyên còn cần nó.

## 5. Khi nào replacement lan sang resource phụ thuộc?

Một replacement có thể tác động đến các resource khác theo một số cách:

**Thuộc tính tham chiếu thay đổi.** Resource B sử dụng ID của resource A. Khi A được thay thế, ID mới có thể làm cấu hình của B thay đổi. Provider quyết định B có thể cập nhật tại chỗ hay phải thay thế.

**Có replace_triggered_by.** Resource B được cấu hình để thay thế khi resource A hoặc thuộc tính được tham chiếu có hành động thay đổi theo điều kiện của lifecycle.

**Phụ thuộc theo thứ tự nhưng không phụ thuộc danh tính.** B chỉ cần A tồn tại trước khi tạo, nhưng không lưu ID hoặc thuộc tính của A. Replacement của A có thể yêu cầu Terraform sắp xếp thứ tự thao tác mà không nhất thiết thay thế B.

**Phụ thuộc ngoài Terraform.** Một ứng dụng, DNS record, secret, monitoring agent hoặc hệ thống thủ công lưu ID cũ có thể không được Terraform biết đến. Dependency graph không thể tự cập nhật những tham chiếu nằm ngoài cấu hình.

Bảng ví dụ:

| Quan hệ | Tác động có thể xảy ra |
|---|---|
| Instance dùng security group ID | Thay đổi ID có thể làm instance cập nhật hoặc thay thế theo schema |
| Load balancer attachment dùng instance ID | Attachment cần trỏ đến instance mới |
| DNS record dùng IP mới | Record cần cập nhật và có thể chịu ảnh hưởng bởi DNS cache |
| Ứng dụng lưu endpoint trong cấu hình | Cần cập nhật cấu hình hoặc secret/parameter |
| depends_on nhưng không dùng thuộc tính của resource | Chủ yếu kiểm soát thứ tự; không tự động buộc replacement |
| replace_triggered_by tham chiếu resource | Có thể buộc resource được khai báo thay thế khi trigger có thay đổi |

Trước khi apply, hãy tìm cả dependency trong mã lẫn dependency bên ngoài như DNS, firewall, secret store, monitoring, backup, consumer API và quy trình vận hành.

## 6. Kiểm soát thứ tự bằng create_before_destroy

Mặc định, khi replacement cần hủy rồi tạo, Terraform có thể thực hiện destroy trước create. Điều này phù hợp khi hai đối tượng không thể cùng tồn tại hoặc khi cần giải phóng tên, địa chỉ hay giới hạn quota trước khi tạo đối tượng mới.

Nếu có thể tạo đối tượng mới song song với đối tượng cũ, có thể dùng create_before_destroy:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.approved_ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    create_before_destroy = true
  }
}
~~~

Khi replacement xảy ra, Terraform cố gắng tạo instance mới trước rồi mới hủy instance cũ. Điều này có thể giảm thời gian gián đoạn, nhưng không bảo đảm dịch vụ không downtime.

Cần kiểm tra:

- Hai instance có thể cùng tồn tại trong cùng subnet và quota không?
- Tên tài nguyên có bắt buộc duy nhất không?
- IP hoặc endpoint có được cấp động không?
- Có thể đăng ký instance mới vào load balancer trước khi gỡ instance cũ không?
- Dịch vụ có health check để xác nhận instance mới sẵn sàng không?
- Dữ liệu có được đồng bộ hoặc lưu bên ngoài vòng đời instance không?

Terraform có thể truyền hành vi create_before_destroy qua các dependency khi cần duy trì thứ tự của graph. Vì vậy, việc bật lifecycle này ở một resource có thể ảnh hưởng cách xử lý các dependency của nó. Hãy đọc plan để hiểu phạm vi tác động.

### Giới hạn của create_before_destroy

Không phải resource nào cũng có thể tạo song song. Ví dụ, một dịch vụ có tên duy nhất hoặc database có identifier cố định có thể không cho phép tạo bản thứ hai cùng tên. Khi đó, create_before_destroy có thể thất bại.

Ngay cả khi resource mới được tạo trước, consumer vẫn có thể tiếp tục dùng endpoint cũ cho đến khi cấu hình chuyển đổi hoàn tất. Cần có bước cutover, kiểm tra health và xử lý kết nối đang mở.

## 7. Các lifecycle meta-arguments quan trọng

Terraform cung cấp lifecycle block để điều chỉnh hành vi quản lý resource.

### create_before_destroy

Tạo resource mới trước khi hủy resource cũ trong replacement nếu graph và provider cho phép. Phù hợp với resource có thể tồn tại song song và có chiến lược chuyển traffic rõ ràng.

### prevent_destroy

Ngăn plan thực hiện destroy resource khi lifecycle rule còn được áp dụng:

~~~hcl
resource "aws_db_instance" "application" {
  identifier = "application-db"

  lifecycle {
    prevent_destroy = true
  }
}
~~~

Đây là hàng rào bảo vệ hữu ích cho resource quan trọng, nhưng không thay thế backup, deletion protection của nền tảng hoặc quy trình review. Nếu resource block bị xóa khỏi cấu hình, lifecycle rule cũng không còn ở đó để ngăn thao tác theo cách người vận hành mong muốn. Vì vậy, không xem prevent_destroy là cơ chế bảo vệ dữ liệu tuyệt đối.

### ignore_changes

Bỏ qua khác biệt ở một số thuộc tính trong các lần plan sau khi tạo:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    ignore_changes = [
      tags["LastPatched"]
    ]
  }
}
~~~

Dùng khi một thuộc tính được hệ thống khác quản lý có chủ đích. Không dùng ignore_changes để che giấu drift quan trọng hoặc tránh xử lý một plan khó hiểu. Nó không ngăn resource bị thay thế do thuộc tính khác và không bảo vệ resource khỏi destroy.

### replace_triggered_by

Buộc resource được thay thế khi resource hoặc thuộc tính được tham chiếu có hành động thay đổi phù hợp:

~~~hcl
resource "aws_launch_template" "application" {
  name_prefix   = "application-"
  image_id      = var.ami_id
  instance_type = var.instance_type
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [
      aws_launch_template.application
    ]
  }
}
~~~

Ví dụ này minh họa ý tưởng: thay đổi launch template có thể yêu cầu tạo lại instance. Trong triển khai thực tế, cần kiểm tra resource reference và hành vi của provider để tránh replacement không cần thiết.

replace_triggered_by nhận tham chiếu resource hoặc thuộc tính resource. Nếu cần kích hoạt replacement từ một giá trị đầu vào thuần như release version, có thể dùng terraform_data để biểu diễn giá trị đó thành resource có vòng đời.

~~~hcl
resource "terraform_data" "release" {
  triggers_replace = var.release_version
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [
      terraform_data.release
    ]
  }
}
~~~

terraform_data có sẵn trong Terraform từ phiên bản 1.4. Hãy xác nhận phiên bản CLI của dự án trước khi dùng.

Các lifecycle meta-arguments được xử lý sớm trong quá trình xây dựng graph và thường cần giá trị khai báo tĩnh. Không thiết kế chúng như công tắc tùy ý có thể bật/tắt bằng biến runtime.

## 8. Replacement và tài nguyên có trạng thái

Với máy chủ stateless, có thể tạo instance mới rồi chuyển traffic. Với database, volume, queue hoặc hệ thống lưu dữ liệu, replacement cần kế hoạch bảo vệ dữ liệu riêng.

Trước khi thay thế resource stateful, cần trả lời:

- Dữ liệu đang nằm trên resource hay được lưu ở dịch vụ khác?
- Có backup hoặc snapshot nhất quán không?
- Có thể tạo replica hoặc bản thay thế để đồng bộ dữ liệu không?
- Có cần migration schema hoặc format dữ liệu không?
- Consumer có thể kết nối đồng thời đến cũ và mới không?
- Thời gian chuyển đổi và khả năng rollback là bao lâu?
- Khi nào được phép xóa bản cũ?

Không dựa vào create_before_destroy để bảo vệ dữ liệu. Lifecycle này chỉ kiểm soát thứ tự resource trong graph; nó không sao chép dữ liệu, không xác minh backup và không đảm bảo ứng dụng có thể chuyển kết nối.

### Ví dụ chiến lược database

Một quy trình thay thế database có thể gồm:

1. Tạo snapshot hoặc backup và kiểm tra khả năng phục hồi.
2. Tạo database mới với cấu hình và phiên bản mong muốn.
3. Khôi phục dữ liệu hoặc thiết lập replication.
4. Đồng bộ thay đổi phát sinh trong thời gian chuẩn bị.
5. Kiểm tra schema, dữ liệu, quyền và hiệu năng.
6. Chuyển ứng dụng sang endpoint mới trong một cửa sổ kiểm soát.
7. Theo dõi lỗi và độ trễ.
8. Giữ database cũ trong thời hạn rollback đã xác định.
9. Chỉ xóa database cũ sau khi xác nhận không còn consumer.

Tùy nền tảng, có thể dùng snapshot restore, replica promotion, database migration service hoặc quy trình blue-green database. Chi tiết phải tuân theo khả năng và giới hạn của dịch vụ đang sử dụng.

## 9. Blue-green và cutover để giảm downtime

Khi replacement có ảnh hưởng đến dịch vụ, một chiến lược thường dùng là blue-green. Thay vì thay thế ngay tài nguyên đang phục vụ, nhóm tạo một phiên bản mới song song, xác minh rồi chuyển traffic.

~~~mermaid
flowchart TD
    BLUE["Blue: phiên bản đang phục vụ"] --> LB["Load balancer / DNS"]
    GREEN["Green: phiên bản mới"] --> CHECK["Health check và smoke test"]
    CHECK --> CUT["Chuyển traffic sang Green"]
    CUT --> LB
    LB --> VERIFY["Theo dõi lỗi và latency"]
    VERIFY --> KEEP["Giữ Blue trong thời hạn rollback"]
    KEEP --> CLEAN["Gỡ Blue sau khi ổn định"]
~~~

Một quy trình blue-green thường gồm:

- Tạo green với cấu hình và artifact mới.
- Cấp quyền, network và secret cần thiết.
- Đăng ký green vào load balancer ở trạng thái chưa nhận traffic hoặc nhận một phần traffic.
- Chạy health check, smoke test và kiểm tra khả năng kết nối dependency.
- Chuyển traffic theo tỷ lệ hoặc một lần cutover.
- Theo dõi error rate, latency, saturation và log.
- Rollback sang blue nếu tiêu chí chấp nhận không đạt.
- Gỡ blue sau khi hết thời gian giữ lại.

DNS cutover có thể chịu ảnh hưởng bởi TTL và cache resolver. Load balancer hoặc service discovery thường cho phép kiểm soát chuyển đổi tốt hơn, nhưng vẫn cần xử lý connection draining và session affinity nếu ứng dụng yêu cầu.

## 10. Các dependency bên ngoài dependency graph

Terraform chỉ có thể xây dựng dependency graph từ những quan hệ được thể hiện trong cấu hình và provider. Một số phụ thuộc nằm ngoài graph:

- Người dùng hoặc ứng dụng lưu IP hoặc endpoint cũ.
- DNS resolver đang cache record.
- Secret manager lưu connection string cũ.
- Firewall bên ngoài hoặc allowlist dùng ID/địa chỉ cũ.
- Monitoring và alert gắn với resource ID cũ.
- Backup policy, snapshot schedule hoặc CMDB tham chiếu tài nguyên cũ.
- Job thủ công hoặc hệ thống đối tác gọi endpoint cũ.

Khi thay thế, cần lập danh sách consumer ngoài Terraform. Có thể cần cập nhật DNS, secret, config map, firewall, monitoring, inventory hoặc tài liệu vận hành.

Một output Terraform thay đổi không tự động cập nhật mọi hệ thống đã từng đọc output đó. Pipeline cần có bước truyền output mới đến các consumer, hoặc consumer cần dùng một endpoint ổn định được quản lý riêng.

## 11. Kế hoạch thay thế có kiểm soát

Trước khi apply replacement, nên có kế hoạch rõ cho cả thao tác kỹ thuật và hành vi dịch vụ.

### Trước khi tạo plan

- Xác nhận thay đổi nào buộc replacement và vì sao.
- Xác định resource bị thay thế và mọi dependent resource.
- Xác định ID, IP, endpoint hoặc output có thể đổi.
- Kiểm tra quota, tên duy nhất và khả năng tạo song song.
- Kiểm tra backup, snapshot và dữ liệu nếu resource stateful.
- Xác định consumer nằm ngoài Terraform.
- Chọn chiến lược destroy-create, create-destroy, rolling hoặc blue-green.

### Khi review plan

Có thể lưu plan để review:

~~~bash
terraform plan -out=tfplan
terraform show tfplan
~~~

Trong plan, kiểm tra:

- Resource nào có dấu -/+ hoặc +/-.
- Thuộc tính nào buộc replacement.
- Resource phụ thuộc nào sẽ cập nhật hoặc thay thế.
- Thứ tự tạo và hủy.
- Output nào sẽ đổi.
- Có thao tác destroy nào vượt quá phạm vi dự kiến không.

File plan có thể chứa dữ liệu nhạy cảm. Hạn chế quyền truy cập và không đính kèm vào nơi công khai. Khi được phê duyệt, apply đúng file plan đã review:

~~~bash
terraform apply tfplan
~~~

Nếu state hoặc đầu vào thay đổi khiến plan cũ không còn hợp lệ, hãy tạo plan mới và review lại.

### Sau khi apply

- Xác minh resource mới ở trạng thái healthy.
- Kiểm tra ID và output mới.
- Xác minh dependent resource đang tham chiếu đúng ID mới.
- Kiểm tra ứng dụng và endpoint từ góc nhìn consumer.
- Theo dõi log, metrics và alert.
- Xác nhận resource cũ đã được gỡ đúng thời điểm.
- Kiểm tra plan tiếp theo để phát hiện drift hoặc thay đổi còn sót.

## 12. Rollback và phục hồi

Rollback không phải lúc nào cũng là “đổi lại biến cũ”. Nếu resource cũ đã bị hủy hoặc dữ liệu đã được chuyển một chiều, khôi phục có thể cần tạo lại từ backup hoặc snapshot.

Một kế hoạch rollback cần xác định:

- Phiên bản cấu hình và artifact trước thay đổi.
- Resource cũ còn được giữ hay đã bị xóa.
- Backup/snapshot có thể phục hồi và thời điểm nhất quán.
- Endpoint hoặc DNS có thể chuyển ngược trong bao lâu.
- Có migration dữ liệu nào không thể đảo ngược không?
- Ai quyết định rollback và tiêu chí nào kích hoạt nó?

Với blue-green, giữ blue trong thời hạn đủ để xác nhận green ổn định sẽ giúp rollback đơn giản hơn. Với database migration, cần kiểm tra khả năng tương thích ngược của schema và dữ liệu; có những migration không thể đảo ngược bằng cách chỉ trỏ ứng dụng về database cũ.

Không nên xóa resource cũ ngay sau khi resource mới vừa tạo xong nếu chưa hoàn tất kiểm tra consumer và rollback window.

## 13. Các lệnh và công cụ hỗ trợ điều tra

Một số lệnh Terraform hữu ích:

~~~bash
terraform plan
terraform plan -replace="aws_instance.application"
terraform show tfplan
terraform state list
terraform state show aws_instance.application
terraform graph
~~~

- terraform plan giúp xem thay đổi dự kiến.
- terraform plan -replace yêu cầu thay thế một resource cụ thể.
- terraform show hiển thị nội dung plan đã lưu.
- terraform state list và state show giúp xác nhận địa chỉ cùng thuộc tính đang được state quản lý.
- terraform graph xuất dependency graph để có thể xem bằng công cụ hỗ trợ Graphviz.

Khi plan có replacement dây chuyền, nên kết hợp xem plan chi tiết, dependency graph và schema/tài liệu provider. Không chỉ dựa vào sơ đồ graph để kết luận resource nào sẽ bị thay thế; graph thể hiện quan hệ thứ tự, còn hành vi replacement phụ thuộc thay đổi thuộc tính và lifecycle.

## 14. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Xem địa chỉ Terraform là ID vật lý | Không cập nhật consumer khi ID mới thay đổi | Phân biệt resource address và provider ID |
| Không đọc lý do replacement trong plan | Thay thế ngoài dự kiến | Xác định thuộc tính buộc replacement |
| Cho rằng depends_on tự buộc dependent thay thế | Thiết kế sai hành vi khi resource upstream đổi | Dùng tham chiếu thuộc tính hoặc replace_triggered_by khi đúng yêu cầu |
| Bật create_before_destroy cho resource có tên duy nhất | Tạo mới thất bại vì trùng tên | Kiểm tra khả năng tồn tại song song và dùng cutover khác |
| Cho rằng create_before_destroy bảo đảm zero downtime | Dịch vụ vẫn có thể gián đoạn khi chuyển traffic | Dùng health check, load balancer và rollout strategy |
| Dùng prevent_destroy như backup | Dữ liệu vẫn có thể mất do thao tác ngoài cấu hình hoặc xóa block | Dùng backup, snapshot và deletion protection |
| Dùng ignore_changes để che mọi drift | Sai lệch quan trọng không được phát hiện | Chỉ bỏ qua thuộc tính do hệ thống khác quản lý |
| Thay thế database mà chưa có kế hoạch dữ liệu | Mất dữ liệu hoặc downtime dài | Backup, replica, migration và rollback plan |
| Bỏ qua DNS, secret và consumer ngoài Terraform | Hệ thống tiếp tục gọi endpoint cũ | Lập inventory dependency và cập nhật consumer |
| Đổi key for_each hoặc thứ tự count không kiểm soát | Địa chỉ resource thay đổi và có thể gây destroy/create | Dùng key ổn định và moved block khi đổi địa chỉ |
| Apply plan cũ sau khi state thay đổi | Thao tác không còn phù hợp với trạng thái hiện tại | Tạo plan mới khi state hoặc input thay đổi |

## Danh sách kiểm tra trước khi thay thế tài nguyên

- [ ] Đã xác định thuộc tính và lý do provider yêu cầu replacement.
- [ ] Đã phân biệt địa chỉ logic trong Terraform với ID vật lý trên nền tảng.
- [ ] Đã liệt kê resource phụ thuộc trực tiếp và gián tiếp.
- [ ] Đã phân biệt dependency ordering với replacement trigger.
- [ ] Đã kiểm tra các consumer nằm ngoài Terraform như DNS, secret, firewall và ứng dụng.
- [ ] Đã đánh giá khả năng tạo resource mới song song.
- [ ] Đã chọn lifecycle phù hợp và hiểu giới hạn của nó.
- [ ] Với resource stateful, đã có backup, snapshot và kế hoạch dữ liệu.
- [ ] Đã chọn chiến lược cutover, health check và rollback.
- [ ] Plan đã được review đầy đủ, gồm mọi create, update, replace và destroy.
- [ ] Apply dùng đúng plan được phê duyệt.
- [ ] Sau apply đã xác minh ID mới, dependency, endpoint và health.
- [ ] Resource cũ chỉ được xóa sau khi hoàn tất kiểm tra và rollback window.

Thay thế tài nguyên là thay đổi về danh tính vật lý và có thể ảnh hưởng đến toàn bộ chuỗi phụ thuộc. Khi đọc đúng plan, phân biệt địa chỉ logic với ID thực tế, hiểu rõ vai trò của dependency graph và chọn chiến lược cutover phù hợp, nhóm có thể thay thế hạ tầng có kiểm soát mà vẫn bảo vệ dữ liệu và tính liên tục của dịch vụ.

