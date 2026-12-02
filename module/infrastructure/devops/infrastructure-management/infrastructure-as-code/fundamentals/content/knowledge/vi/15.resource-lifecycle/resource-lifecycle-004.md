# Phân biệt bảo vệ khỏi xóa với bảo đảm tính sẵn sàng

Trong Infrastructure as Code (IaC), một tài nguyên có thể cần được bảo vệ khỏi thao tác xóa nhầm, đồng thời hệ thống sử dụng tài nguyên đó phải tiếp tục phục vụ khi có lỗi. Hai mục tiêu này liên quan đến vòng đời hạ tầng nhưng giải quyết những rủi ro khác nhau.

**Bảo vệ khỏi xóa (deletion protection)** ngăn hoặc làm khó việc xóa một tài nguyên khi thao tác đó chưa được cho phép. **Tính sẵn sàng (availability)** thể hiện khả năng dịch vụ tiếp tục cung cấp chức năng trong khoảng thời gian và mức chất lượng đã cam kết. Một database được bật deletion protection vẫn có thể ngừng hoạt động do lỗi phần cứng, mất kết nối hoặc hết dung lượng. Ngược lại, một cụm ứng dụng có nhiều bản sao có thể tiếp tục phục vụ khi một máy chủ bị xóa, dù từng máy chủ riêng lẻ không được bảo vệ khỏi xóa.

Muốn thiết kế vòng đời an toàn, cần kết hợp cơ chế kiểm soát thao tác phá hủy, lưu giữ và phục hồi dữ liệu, dự phòng, chuyển đổi dự phòng, quan sát và quy trình vận hành.

## 1. Hai mục tiêu bảo vệ khác nhau

### Bảo vệ khỏi xóa

Bảo vệ khỏi xóa tập trung vào việc ngăn một tài nguyên bị loại bỏ ngoài ý muốn hoặc trước khi đáp ứng điều kiện kiểm soát. Các nguyên nhân thường gặp gồm:

- Người vận hành chọn nhầm resource khi thao tác trên giao diện quản trị.
- Một thay đổi IaC vô tình tạo kế hoạch destroy hoặc replace.
- Một pipeline chạy với biến môi trường hoặc workspace sai.
- Tài khoản có quyền quá rộng bị sử dụng nhầm hoặc bị xâm phạm.
- Một module bị xóa hoặc đổi địa chỉ khiến công cụ hiểu rằng resource không còn cần thiết.
- Một thao tác tự động dọn dẹp xóa nhầm dữ liệu hoặc tài nguyên còn được sử dụng.

Cơ chế bảo vệ có thể nằm ở công cụ IaC, API của nhà cung cấp, quyền IAM/RBAC, chính sách lưu giữ hoặc hệ thống lưu trữ. Mỗi cơ chế chặn một loại thao tác và có phạm vi khác nhau.

### Tính sẵn sàng

Tính sẵn sàng tập trung vào khả năng dịch vụ hoạt động khi một thành phần bị lỗi hoặc không thể truy cập. Một dịch vụ có thể mất tính sẵn sàng dù không có resource nào bị xóa, chẳng hạn:

- Máy chủ còn tồn tại nhưng tiến trình ứng dụng bị treo.
- Database không bị xóa nhưng không thể nhận kết nối.
- Một vùng triển khai mất điện hoặc mất mạng.
- DNS hoặc load balancer gặp sự cố.
- Dung lượng, kết nối hoặc quota cạn khiến yêu cầu mới bị từ chối.
- Một bản phát hành mới gây lỗi trên toàn bộ các bản sao.

Các biện pháp tăng tính sẵn sàng thường gồm nhiều bản sao, nhiều vùng lỗi, load balancing, health check, failover, autoscaling, giám sát và quy trình ứng phó sự cố.

## 2. Bảo vệ resource không đồng nghĩa với bảo vệ dịch vụ

Hãy xét một database production chỉ có một instance. Nhóm bật deletion protection và giới hạn quyền xóa. Điều đó giảm nguy cơ database bị xóa nhầm, nhưng instance vẫn có thể gặp lỗi lưu trữ, mất kết nối mạng hoặc không đủ năng lực xử lý truy vấn.

Ngược lại, một dịch vụ web có ba máy chủ phía sau load balancer có thể tiếp tục phục vụ khi một máy chủ bị lỗi hoặc bị thay thế. Mỗi máy chủ có thể được tạo lại từ image đã kiểm thử. Khả năng phục vụ đến từ việc có bản sao thay thế và cơ chế chuyển lưu lượng, không phải từ việc ngăn xóa từng máy.

| Câu hỏi | Bảo vệ khỏi xóa | Bảo đảm tính sẵn sàng |
|---|---|---|
| Rủi ro chính | Resource bị xóa ngoài ý muốn | Dịch vụ ngừng hoặc suy giảm khả năng phục vụ |
| Đối tượng tập trung | Resource, dữ liệu, bản sao lưu | Dịch vụ và luồng yêu cầu của người dùng |
| Biện pháp thường dùng | Deletion protection, prevent_destroy, IAM deny, retention | Redundancy, health check, load balancing, failover |
| Khi resource bị lỗi | Có thể giữ resource để điều tra hoặc phục hồi | Chuyển tải sang bản sao khỏe mạnh hoặc phục hồi dịch vụ |
| Điều kiện thành công | Thao tác xóa cần được kiểm soát | Dịch vụ đáp ứng SLI/SLO đã xác định |
| Điều không tự bảo đảm | Resource vẫn hoạt động tốt | Dữ liệu không bị xóa hoặc hỏng |

Một thiết kế tốt có thể cần cả hai. Database quan trọng cần được bảo vệ khỏi thao tác xóa nhầm, có bản sao lưu có thể phục hồi và kiến trúc dự phòng phù hợp với yêu cầu sẵn sàng.

## 3. Các lớp bảo vệ khỏi xóa trong IaC

Không nên dựa vào một cơ chế duy nhất. Có thể kết hợp các lớp kiểm soát sau.

### Lifecycle guard trong Terraform

Terraform hỗ trợ prevent_destroy trong khối lifecycle để từ chối kế hoạch có hành động phá hủy resource khi quy tắc này còn được áp dụng.

~~~hcl
resource "aws_db_instance" "primary" {
  identifier          = "orders-production"
  deletion_protection = true

  lifecycle {
    prevent_destroy = true
  }
}
~~~

Trong ví dụ:

- **prevent_destroy = true** là guard ở cấp cấu hình Terraform. Nó chặn một plan yêu cầu Terraform destroy resource khi block cấu hình vẫn còn áp dụng lifecycle rule.
- **deletion_protection = true** là thuộc tính của dịch vụ RDS do AWS cung cấp. Nó yêu cầu dịch vụ từ chối thao tác xóa khi cơ chế bảo vệ đang bật.

Hai cơ chế nằm ở hai lớp khác nhau và bổ sung cho nhau. prevent_destroy không ngăn người có quyền gọi API hoặc xóa resource trực tiếp ngoài Terraform. Deletion protection của nền tảng có thể chặn thao tác xóa từ nhiều đường quản trị, tùy dịch vụ và quyền hạn.

Có một giới hạn quan trọng: prevent_destroy không phải khóa vĩnh viễn gắn vào resource trong cloud. Nếu xóa hẳn resource block khỏi cấu hình, lifecycle rule cũng không còn trong cấu hình để bảo vệ thao tác destroy phát sinh từ việc bỏ block đó. Vì vậy, cần review diff và plan khi xóa hoặc di chuyển resource, đồng thời kết hợp với cơ chế bảo vệ ở nền tảng và quyền truy cập.

### Deletion protection do nền tảng cung cấp

Nhiều dịch vụ cloud có thuộc tính hoặc cờ bảo vệ xóa. Ví dụ, một dịch vụ database có thể yêu cầu tắt deletion protection trước khi API cho phép xóa instance. Một số dịch vụ lưu trữ hỗ trợ versioning, soft delete hoặc Object Lock để giữ lại dữ liệu theo chính sách.

Cơ chế cụ thể khác nhau theo loại resource. Cần đọc tài liệu của đúng dịch vụ và provider, xác minh thuộc tính có tác dụng với thao tác nào, ai có thể tắt và có ngoại lệ nào hay không.

### IAM, RBAC và quyền hạn tối thiểu

Quyền truy cập có thể giới hạn ai được phép xóa resource hoặc tắt cơ chế bảo vệ. Ví dụ:

- Pipeline plan chỉ có quyền đọc resource và đọc state.
- Pipeline apply chỉ được thay đổi các resource thuộc môi trường được giao.
- Quyền xóa database production chỉ cấp cho vai trò vận hành được phê duyệt.
- Việc tắt deletion protection cần quyền riêng hoặc bước approval bổ sung.
- Tài khoản break-glass được bảo vệ, ghi log và chỉ dùng khi có sự cố.

Quyền hạn tối thiểu giúp giảm phạm vi ảnh hưởng khi credential bị lộ hoặc pipeline bị cấu hình sai. Tuy nhiên, policy cần được kiểm tra để tránh chặn cả thao tác phục hồi hợp lệ.

### Retention và soft delete

Retention policy quy định dữ liệu hoặc tài nguyên được giữ lại trong một khoảng thời gian. Soft delete giữ đối tượng ở trạng thái có thể khôi phục trong thời hạn nhất định trước khi xóa vĩnh viễn. Versioning giữ các phiên bản cũ để có thể khôi phục nội dung.

Các cơ chế này hữu ích với object storage, bản sao lưu và một số dịch vụ dữ liệu. Chúng không tự động giữ cho ứng dụng hoạt động liên tục; chúng tăng cơ hội khôi phục khi dữ liệu bị xóa hoặc ghi đè.

### Backup bất biến và Object Lock

Backup bất biến (immutable backup) được bảo vệ khỏi sửa hoặc xóa trong thời hạn đã đặt. Object Lock hoặc cơ chế WORM tương đương có thể hỗ trợ yêu cầu này. Đây là lớp phòng vệ quan trọng trước thao tác nhầm, mã độc tống tiền hoặc tài khoản bị xâm phạm.

Cần chọn thời hạn lưu giữ phù hợp, bảo vệ quyền quản trị chính sách và kiểm tra khả năng phục hồi từ bản sao lưu. Bản sao bất biến nhưng không thể đọc, không đầy đủ hoặc không có quy trình restore vẫn không giúp khôi phục dịch vụ đúng hạn.

## 4. Những cơ chế thường bị nhầm lẫn

Một số thuộc tính IaC nghe có vẻ liên quan đến bảo vệ nhưng thực tế giải quyết các vấn đề khác nhau.

| Cơ chế | Mục đích | Không bảo đảm |
|---|---|---|
| prevent_destroy | Chặn plan destroy qua Terraform khi lifecycle rule còn áp dụng | Không chặn xóa trực tiếp qua API hoặc console |
| Deletion protection | Yêu cầu dịch vụ từ chối thao tác xóa theo cơ chế của nền tảng | Không ngăn lỗi vận hành, mất kết nối hoặc hỏng dữ liệu |
| IAM/RBAC deny delete | Giới hạn danh tính được phép xóa | Không bảo vệ trước mọi tài khoản quản trị hoặc lỗi ngoài phạm vi policy |
| Backup/snapshot | Khôi phục dữ liệu hoặc trạng thái đã lưu | Không giữ dịch vụ hoạt động liên tục khi resource hỏng |
| Retention/Object Lock | Giữ dữ liệu hoặc phiên bản trong thời hạn | Không tự cung cấp compute, network hoặc failover |
| create_before_destroy | Tạo resource mới trước khi thu hồi resource cũ trong một số thay đổi | Không phải cơ chế chặn xóa và không tự chuyển lưu lượng |
| ignore_changes | Bỏ qua một số khác biệt thuộc tính khi lập kế hoạch | Không bảo vệ resource khỏi destroy |
| State locking | Ngăn nhiều tiến trình ghi state đồng thời theo cơ chế backend | Không ngăn resource bị xóa trực tiếp trên cloud |

Đặc biệt, create_before_destroy điều khiển thứ tự thay thế, còn prevent_destroy chặn một số kế hoạch phá hủy. Hai lifecycle rule này không thay thế cho nhau. ignore_changes cũng không nên được dùng như một cách bảo vệ resource quan trọng khỏi mọi thay đổi.

## 5. Những lớp kiến trúc giúp tăng tính sẵn sàng

Tính sẵn sàng thường cần nhiều lớp phối hợp. Một thành phần dự phòng chỉ hữu ích khi có thể nhận trách nhiệm thay thế và các dependency của nó vẫn hoạt động.

### Dự phòng (redundancy)

Chạy nhiều bản sao của một thành phần giúp hệ thống tiếp tục hoạt động khi một bản sao gặp lỗi. Ví dụ, ứng dụng có ba instance thay vì chỉ một instance.

Dự phòng cần được đặt trong các failure domain độc lập. Ba máy chủ cùng nằm trên một host vật lý hoặc cùng phụ thuộc vào một vùng mạng duy nhất vẫn có thể cùng bị ảnh hưởng bởi một sự cố chung.

### Nhiều vùng sẵn sàng (multi-AZ)

Triển khai các bản sao ở nhiều Availability Zone giúp giảm phụ thuộc vào một vùng lỗi. Nếu một zone gặp sự cố, lưu lượng có thể được chuyển sang zone còn lại khi ứng dụng, mạng, database và cơ chế định tuyến được thiết kế phù hợp.

Multi-AZ không có nghĩa mọi sự cố đều được chuyển đổi tức thời hoặc không mất dữ liệu. Hành vi phụ thuộc dịch vụ, kiểu replication, thời gian phát hiện lỗi và khả năng failover.

### Load balancing và health check

Load balancer phân phối yêu cầu tới các instance đủ điều kiện nhận tải. Health check giúp loại bỏ instance không khỏe khỏi nhóm phục vụ. Health check cần kiểm tra đúng tín hiệu sức khỏe: một tiến trình còn mở cổng chưa chắc đã xử lý được yêu cầu nghiệp vụ.

Nếu health check quá nhạy, hệ thống có thể liên tục loại bỏ và thêm lại instance khỏe mạnh. Nếu quá lỏng, lưu lượng vẫn được gửi tới instance đã lỗi. Cần chọn ngưỡng, chu kỳ và đường kiểm tra phù hợp.

### Failover

Failover là chuyển vai trò hoặc lưu lượng từ thành phần đang lỗi sang thành phần dự phòng. Failover có thể tự động hoặc do người vận hành kích hoạt.

Một quy trình failover cần xác định:

- Điều kiện nào được coi là lỗi?
- Thành phần nào có quyền quyết định chuyển đổi?
- Mất bao lâu để phát hiện và chuyển vai trò?
- Làm sao tránh hai instance cùng nhận vai trò primary?
- Dữ liệu được đồng bộ tới mức nào?
- Khi nào và bằng cách nào chuyển trở lại?

### Autoscaling và năng lực dự phòng

Autoscaling điều chỉnh số lượng tài nguyên theo tải hoặc chính sách. Nó giúp duy trì năng lực phục vụ khi lưu lượng tăng hoặc instance bị mất. Tuy nhiên, autoscaling không thay thế quota, capacity planning, kiểm soát chi phí và giới hạn tốc độ khởi tạo.

Một hệ thống có thể không scale được nếu vùng triển khai hết quota hoặc image khởi động quá chậm. Cần có capacity buffer hoặc phương án thay thế khi nhu cầu tăng đột biến.

## 6. Backup, replication, high availability và disaster recovery

Các thuật ngữ này thường xuất hiện cùng nhau nhưng không có cùng mục tiêu.

**Backup** là bản sao dữ liệu hoặc trạng thái được lưu để phục hồi sau xóa nhầm, hỏng dữ liệu hoặc sự cố. Backup thường được tạo theo lịch hoặc sự kiện và cần quy trình restore.

**Replication** sao chép dữ liệu hoặc trạng thái sang một bản sao khác. Replication có thể đồng bộ hoặc bất đồng bộ. Nó hỗ trợ failover và giảm mất dữ liệu, nhưng lỗi logic hoặc thao tác xóa nhầm có thể được sao chép sang bản phụ.

**High Availability (HA)** là thiết kế giúp dịch vụ tiếp tục hoạt động khi một hoặc một số thành phần gặp lỗi trong phạm vi giả định. HA thường dùng redundancy, health check, failover và loại bỏ điểm lỗi đơn.

**Disaster Recovery (DR)** là khả năng khôi phục hệ thống sau sự cố lớn như mất cả vùng, hỏng dữ liệu diện rộng hoặc sự cố bảo mật. DR thường bao gồm bản sao lưu ngoài failure domain chính, hạ tầng dự phòng, runbook và diễn tập phục hồi.

| Biện pháp | Giải quyết vấn đề | Câu hỏi kiểm tra |
|---|---|---|
| Backup | Dữ liệu bị mất hoặc hỏng | Có thể restore được không và mất bao lâu? |
| Replication | Duy trì bản sao dữ liệu, hỗ trợ chuyển đổi | Độ trễ replication và nguy cơ sao chép lỗi là gì? |
| HA | Thành phần lỗi nhưng dịch vụ vẫn cần phục vụ | Failover có đáp ứng mục tiêu không? |
| DR | Sự cố lớn làm mất môi trường chính | Có thể dựng lại ở nơi khác trong thời gian yêu cầu không? |
| Deletion protection | Ngăn thao tác xóa ngoài ý muốn | Ai có thể tắt bảo vệ và quy trình phê duyệt là gì? |

Một bản sao database ở vùng khác không tự động là backup độc lập. Nếu tài khoản hoặc quyền quản trị bị xâm phạm, kẻ tấn công có thể xóa cả bản chính lẫn bản sao nếu chúng cùng miền quyền hạn. Backup cần có ranh giới bảo vệ và chính sách lưu giữ riêng.

## 7. RPO và RTO: đo khả năng phục hồi

Hai chỉ số thường dùng khi thiết kế backup và DR là:

- **Recovery Point Objective (RPO):** lượng dữ liệu tối đa có thể chấp nhận mất, thường đo bằng thời gian giữa thời điểm sự cố và điểm dữ liệu có thể khôi phục.
- **Recovery Time Objective (RTO):** khoảng thời gian mục tiêu để khôi phục dịch vụ sau sự cố.

Ví dụ, nếu RPO là 15 phút, thiết kế backup hoặc replication cần giới hạn lượng dữ liệu mất tối đa trong khoảng tương ứng. Nếu RTO là 2 giờ, quy trình phải khôi phục dịch vụ trong thời gian đó, bao gồm phát hiện sự cố, quyết định, cấp phát tài nguyên, restore và kiểm tra.

RPO/RTO là mục tiêu cần được xác nhận bằng thử nghiệm. Tần suất backup không tự chứng minh RPO thực tế; thời gian tạo snapshot cũng không bằng thời gian restore. Phải đo cả thời gian phục hồi dữ liệu và đưa ứng dụng trở lại trạng thái phục vụ.

## 8. Kết hợp bảo vệ xóa và tính sẵn sàng trong IaC

IaC có thể mô tả nhiều lớp của thiết kế:

- Guard ngăn Terraform tạo kế hoạch destroy ngoài dự kiến.
- Thuộc tính deletion protection của dịch vụ đích.
- IAM/RBAC và policy giới hạn thao tác xóa.
- Backup, snapshot và retention.
- Nhiều instance, subnet hoặc zone.
- Load balancer, health check và autoscaling.
- Cấu hình replication và failover.
- Log, metrics, cảnh báo và thông tin vận hành.

Ví dụ khái quát cho một database quan trọng:

~~~hcl
resource "aws_db_instance" "primary" {
  identifier                = "orders-production"
  engine                    = "postgres"
  instance_class            = var.database_instance_class
  allocated_storage         = 100
  deletion_protection       = true
  backup_retention_period   = 14
  skip_final_snapshot       = false
  final_snapshot_identifier = var.final_snapshot_identifier

  lifecycle {
    prevent_destroy = true
  }
}
~~~

Ví dụ minh họa một số thuộc tính của RDS. Giá trị engine, phiên bản, kích thước, mã hóa, subnet group, security group và các tham số khác cần được khai báo phù hợp với môi trường thực tế. backup_retention_period cấu hình thời gian lưu backup tự động; nó không chứng minh backup có thể restore. deletion_protection và prevent_destroy bảo vệ ở hai lớp khác nhau.

Với ứng dụng, có thể triển khai nhiều instance qua nhiều zone phía sau load balancer. Mỗi instance có thể được thay thế khi lỗi. Database cần cơ chế HA hoặc failover riêng, vì nhiều máy chủ ứng dụng không giúp database đơn lẻ tránh trở thành điểm lỗi đơn.

## 9. Quy trình xóa một resource quan trọng có kiểm soát

Bảo vệ khỏi xóa không có nghĩa resource không bao giờ được xóa. Tài nguyên có thể cần ngừng sử dụng, thay thế hoặc loại bỏ khi hết vòng đời. Việc xóa phải có quy trình để tránh mất dữ liệu hoặc gây gián đoạn ngoài dự kiến.

Một quy trình có thể gồm:

1. **Xác định chủ sở hữu và mục đích:** resource thuộc môi trường nào, ai chịu trách nhiệm và hệ thống nào đang phụ thuộc?
2. **Kiểm tra mức sử dụng:** xác minh traffic, kết nối, volume attachment, DNS, job và consumer còn hoạt động không.
3. **Đánh giá dữ liệu:** xác định dữ liệu cần giữ, backup cần tạo và thời hạn retention.
4. **Kiểm tra khả năng phục hồi:** xác minh snapshot hoặc backup có thể đọc và restore trong môi trường thử nghiệm.
5. **Tạo kế hoạch thay đổi:** xem plan để phát hiện destroy, replace và thay đổi dependency.
6. **Phê duyệt:** người có thẩm quyền xác nhận tác động, thời điểm và phương án quay lui.
7. **Mở khóa theo quy trình:** nếu cần, thay đổi deletion protection hoặc lifecycle guard trong một thay đổi được review riêng.
8. **Thực hiện xóa:** apply kế hoạch đã được chấp thuận, theo dõi log và trạng thái API.
9. **Xác minh:** kiểm tra resource đã được xử lý đúng, dữ liệu cần giữ còn tồn tại và dependency không bị bỏ lại.
10. **Cập nhật tài liệu:** ghi nhận người phê duyệt, thời điểm, snapshot, kết quả và thời hạn lưu giữ.

Với Terraform, không nên xóa resource block khỏi mã rồi mới tìm cách bảo vệ. Khi block biến mất, prevent_destroy trong block đó cũng không còn được áp dụng. Có thể tách quá trình thành các thay đổi được review: trước tiên điều chỉnh guard và thuộc tính bảo vệ theo kế hoạch; sau đó lập plan destroy riêng, kiểm tra final snapshot và mới thực hiện xóa.

## 10. Quy trình ứng phó khi resource quan trọng bị lỗi

Khi một database hoặc máy chủ quan trọng gặp lỗi, mục tiêu đầu tiên thường là khôi phục dịch vụ theo runbook đã xác định. Việc xóa hoặc giữ nguyên resource cần dựa trên loại sự cố.

1. Phát hiện và phân loại lỗi qua metrics, log, health check và cảnh báo.
2. Xác định phạm vi ảnh hưởng và resource còn khỏe.
3. Nếu có bản sao sẵn sàng, chuyển tải hoặc failover theo chính sách.
4. Bảo toàn log, snapshot và bằng chứng cần cho điều tra.
5. Đánh giá dữ liệu và replication lag trước khi chọn bản phục hồi.
6. Khôi phục hoặc thay thế thành phần lỗi.
7. Kiểm tra tính toàn vẹn dữ liệu và luồng nghiệp vụ.
8. Theo dõi sau phục hồi và cập nhật trạng thái sự cố.

Deletion protection có thể ngăn một người xóa nhầm database đang điều tra. Nhưng nếu instance bị lỗi nghiêm trọng, nhóm vẫn có thể cần failover hoặc thay thế. Cơ chế bảo vệ phải hỗ trợ quy trình phục hồi hợp lệ, không biến việc khôi phục thành thao tác không thể thực hiện.

## 11. Ví dụ tổng hợp: ứng dụng web dùng database production

Giả sử một ứng dụng web có ba lớp:

- Load balancer tiếp nhận HTTPS.
- Nhiều instance ứng dụng chạy ở hai Availability Zone.
- Database lưu dữ liệu đơn hàng.

Thiết kế bảo vệ và sẵn sàng có thể gồm:

| Lớp | Bảo vệ khỏi xóa | Biện pháp sẵn sàng |
|---|---|---|
| Load balancer | Giới hạn quyền xóa, review plan | Triển khai qua dịch vụ quản lý có health check và endpoint ổn định |
| Application instances | Quản lý bằng IaC và quyền theo môi trường | Nhiều instance, autoscaling, rolling replacement |
| Database | Deletion protection, prevent_destroy, IAM, backup retention | Multi-AZ/failover theo dịch vụ, monitoring và kiểm tra phục hồi |
| Backup | Retention, quyền xóa riêng, bản sao bất biến | Quy trình restore và DR được diễn tập |
| DNS và network | Review thay đổi phá hủy, quyền quản trị giới hạn | Endpoint ổn định, định tuyến và phương án chuyển vùng |

Khi một application instance bị lỗi, autoscaling hoặc controller có thể tạo instance thay thế. Dịch vụ vẫn hoạt động nếu số instance khỏe mạnh còn đủ và load balancer loại bỏ instance lỗi.

Khi database primary gặp sự cố, cơ chế HA có thể chuyển sang standby nếu dịch vụ và cấu hình hỗ trợ. Việc bật deletion protection không thực hiện failover; nó chỉ bảo vệ thao tác xóa. Backup giúp phục hồi khi dữ liệu hỏng hoặc bị xóa, nhưng thời gian restore có thể dài hơn failover.

Nếu nhóm cần xóa database khi kết thúc môi trường, họ phải kiểm tra retention, final snapshot, các consumer và phê duyệt trước khi tắt guard. Nếu database bị lỗi và cần thay thế, cần xác định liệu failover, restore hay migration là lựa chọn phù hợp trước khi xóa resource cũ.

## 12. Kiểm thử bảo vệ và khả năng sẵn sàng

Không thể xác nhận thiết kế chỉ bằng cách bật các thuộc tính trong mã. Cần thử nghiệm có kiểm soát.

### Kiểm tra deletion protection

- Tạo plan có ý định destroy trong môi trường thử nghiệm và xác minh prevent_destroy chặn đúng trường hợp.
- Xác minh deletion protection của nền tảng từ chối thao tác xóa khi được bật.
- Kiểm tra vai trò thông thường không thể tắt guard hoặc xóa resource production.
- Xác minh log ghi nhận ai thay đổi chính sách bảo vệ.
- Kiểm tra quy trình được phép tắt guard và xóa resource khi có phê duyệt.

Không thực hiện thử xóa trên resource production thật chỉ để kiểm tra cơ chế bảo vệ. Dùng môi trường kiểm thử hoặc resource không chứa dữ liệu quan trọng.

### Kiểm tra backup và restore

- Xác minh backup được tạo đúng lịch.
- Kiểm tra thời hạn retention và quyền xóa.
- Restore vào môi trường riêng.
- Đối chiếu số bản ghi, schema và tính toàn vẹn dữ liệu.
- Đo thời gian restore thực tế.
- Xác nhận ứng dụng có thể kết nối và hoạt động sau phục hồi.

### Kiểm tra HA và failover

- Mô phỏng mất một instance hoặc một thành phần trong môi trường thử nghiệm.
- Xác minh health check loại bỏ đúng thành phần lỗi.
- Đo thời gian chuyển tải hoặc failover.
- Kiểm tra số lượng và năng lực còn lại có đáp ứng tải không.
- Đánh giá dữ liệu có bị mất hoặc chậm đồng bộ không.
- Diễn tập quay lại trạng thái bình thường sau sự cố.

Một hệ thống chỉ có thể được xem là đáp ứng mục tiêu sẵn sàng khi kết quả đo trong thử nghiệm phù hợp với SLO và giả định lỗi đã đặt ra.

## 13. Những hiểu lầm thường gặp

**“Bật deletion protection là dịch vụ luôn sẵn sàng.”** Cơ chế này chỉ kiểm soát thao tác xóa. Resource vẫn có thể lỗi, mất mạng hoặc không đáp ứng tải.

**“Có backup là không cần HA.”** Backup giúp phục hồi dữ liệu; HA giúp duy trì phục vụ khi thành phần lỗi. Restore từ backup có thể mất nhiều thời gian và gây gián đoạn.

**“Replication thay thế backup.”** Replication có thể sao chép cả dữ liệu bị xóa hoặc hỏng. Cần bản sao lưu có retention và ranh giới bảo vệ phù hợp.

**“prevent_destroy chặn mọi cách xóa resource.”** Nó chặn kế hoạch destroy qua Terraform khi lifecycle rule còn được áp dụng. Nó không chặn thao tác xóa trực tiếp ngoài Terraform và không phải guard tồn tại độc lập trên cloud.

**“create_before_destroy bảo vệ resource quan trọng.”** Nó điều khiển thứ tự thay thế trong một số trường hợp; resource cũ vẫn được dự kiến thu hồi sau khi tạo mới.

**“Nhiều instance luôn tạo thành HA.”** Nếu tất cả instance phụ thuộc cùng một database, zone hoặc mạng duy nhất, điểm lỗi chung vẫn có thể làm dịch vụ ngừng.

**“Snapshot đã tạo là có thể khôi phục.”** Chỉ thử restore mới xác minh được backup có đầy đủ và dùng được trong thời gian yêu cầu.

**“Không bao giờ xóa resource production là an toàn.”** Resource lỗi thời, cấu hình sai hoặc bị xâm phạm có thể cần được thay thế hoặc thu hồi. Cần quy trình xóa an toàn và có phê duyệt.

## 14. Checklist thiết kế vòng đời tài nguyên

Khi thiết kế hoặc review một resource quan trọng, hãy trả lời:

- Resource có dữ liệu hoặc vai trò nghiệp vụ quan trọng không?
- Ai sở hữu resource và ai có quyền xóa?
- Có prevent_destroy hoặc deletion protection của nền tảng không?
- Nếu resource block bị bỏ khỏi mã, guard Terraform còn tác dụng không?
- IAM/RBAC có tách quyền đọc, cập nhật, tắt bảo vệ và xóa không?
- Có retention, versioning, snapshot hoặc backup bất biến không?
- Backup có được restore thử và đo thời gian không?
- Resource có phải điểm lỗi đơn của dịch vụ không?
- Có redundancy ở các failure domain độc lập không?
- Health check và failover có hoạt động đúng không?
- RPO và RTO đã được thống nhất và kiểm chứng chưa?
- Plan có hành động replace hoặc destroy ngoài dự kiến không?
- Quy trình tắt guard và xóa resource có phê duyệt, snapshot và xác minh không?
- Log, metrics và runbook có đủ để ứng phó sự cố không?

Bảo vệ khỏi xóa giúp kiểm soát vòng đời và giảm nguy cơ mất resource ngoài ý muốn. Tính sẵn sàng đòi hỏi kiến trúc có khả năng chịu lỗi, chuyển đổi, phục hồi và được kiểm chứng. Khi kết hợp guard, quyền hạn, retention, backup, redundancy, failover và quy trình vận hành, nhóm có thể bảo vệ dữ liệu quan trọng đồng thời duy trì dịch vụ theo mục tiêu đã cam kết.

