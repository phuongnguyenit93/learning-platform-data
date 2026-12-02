# Tách vòng đời dữ liệu bền vững khỏi máy chủ hoặc thành phần tạm thời

Trong Infrastructure as Code (IaC), máy chủ ứng dụng, container, node của cluster hoặc nhóm compute thường có thể được thay thế khi nâng cấp, mở rộng hay khôi phục sau sự cố. Dữ liệu mà các thành phần đó sử dụng lại có vòng đời dài hơn: database, object storage, volume, file dùng chung, khóa mã hóa và bản sao lưu cần được bảo vệ qua nhiều lần triển khai.

Nếu quản lý compute và dữ liệu như một khối không phân biệt, thao tác thay thế máy chủ có thể vô tình xóa volume hoặc database; ngược lại, việc giữ lại mọi tài nguyên có thể khiến tài nguyên cũ, quyền truy cập và chi phí tích tụ. Thiết kế IaC cần tách rõ thành phần có thể thay thế khỏi dữ liệu cần duy trì, xác định chủ sở hữu và kiểm soát thao tác xóa theo từng loại tài nguyên.

Mục tiêu là có thể tạo mới hoặc thay thế compute mà dữ liệu vẫn được bảo toàn, đồng thời có quy trình riêng để sao lưu, di chuyển, khôi phục hoặc thu hồi dữ liệu khi thực sự cần.

## 1. Phân biệt dữ liệu bền vững và thành phần tạm thời

Một hệ thống thường có hai nhóm tài nguyên với yêu cầu vòng đời khác nhau.

**Thành phần tạm thời hoặc có thể thay thế (ephemeral/replaceable)** thường được tạo lại từ image, cấu hình và pipeline:

- Máy chủ ứng dụng hoặc worker node.
- Container và Pod.
- Instance trong Auto Scaling Group.
- Máy build, runner hoặc môi trường kiểm thử tạm.
- Cache có thể tái tạo.
- Thành phần frontend hoặc service stateless.

**Dữ liệu bền vững (persistent data)** cần tồn tại qua nhiều lần thay thế compute:

- Cơ sở dữ liệu và transaction log.
- Object storage chứa file nghiệp vụ.
- Block volume hoặc persistent disk chứa dữ liệu cần giữ.
- File system dùng chung.
- PersistentVolume trong Kubernetes.
- Backup, snapshot và bản sao phục hồi.
- Khóa mã hóa, cấu hình và metadata cần để đọc dữ liệu đã lưu.

Một số tài nguyên nằm giữa hai nhóm. Ví dụ, cache có thể được tái tạo nhưng nếu chứa dữ liệu session thì cần xem xét tác động khi xóa. Một volume có thể được gắn với máy chủ nhưng chứa dữ liệu quan trọng. Việc phân loại cần dựa trên yêu cầu khôi phục và mức độ chấp nhận mất dữ liệu, không chỉ dựa vào tên loại tài nguyên.

| Thành phần | Vòng đời thường gặp | Câu hỏi cần trả lời |
|---|---|---|
| App instance | Có thể thay thế | Có thể tạo instance mới từ image và cấu hình không? |
| Container/Pod | Ngắn, có thể được controller tạo lại | Dữ liệu nào được ghi ra ngoài container? |
| Database | Dài hạn | Backup, replication và restore được kiểm tra thế nào? |
| Object bucket | Dài hạn | Có versioning, retention và chính sách xóa phù hợp không? |
| Persistent volume | Theo dữ liệu hoặc workload | Khi compute bị xóa, volume có được giữ lại không? |
| Cache | Thường có thể tái tạo | Mất cache ảnh hưởng hiệu năng hay tính đúng đắn? |
| Encryption key | Dài hạn, phụ thuộc dữ liệu | Ai quản lý key và khôi phục khả năng giải mã? |
| Snapshot/backup | Theo chính sách lưu giữ | Có thể phục hồi trong RPO/RTO yêu cầu không? |

## 2. Vì sao cần tách vòng đời?

### Thay thế compute không nên làm mất dữ liệu

Giả sử một máy chủ chạy ứng dụng và lưu file tải lên trực tiếp trên ổ đĩa gắn với máy. Khi cần thay máy để nâng cấp hệ điều hành, pipeline tạo máy mới rồi xóa máy cũ. Nếu volume bị xóa cùng máy, file nghiệp vụ có thể mất.

Thiết kế tốt hơn là lưu dữ liệu trên dịch vụ hoặc volume có vòng đời riêng, còn máy chủ ứng dụng chỉ gắn và sử dụng dữ liệu đó. Máy có thể được thay thế mà dữ liệu vẫn còn nguyên.

### Giảm phạm vi tác động của thay đổi

Thay đổi image, loại instance hoặc cấu hình autoscaling thường xuyên hơn thay đổi database hoặc storage. Nếu hai nhóm tài nguyên có ranh giới quản lý rõ, một lần triển khai compute ít có khả năng tác động tới dữ liệu.

### Cho phép mở rộng và triển khai độc lập

Nhiều instance ứng dụng có thể cùng sử dụng một database hoặc object storage. Việc tách tài nguyên dữ liệu khỏi từng instance giúp mở rộng compute mà không tạo bản sao dữ liệu riêng cho mỗi máy.

### Kiểm soát quyền và phê duyệt

Nhóm triển khai ứng dụng có thể cần quyền thay thế compute nhưng không cần quyền xóa database hoặc backup. Ranh giới state, module và IAM có thể giúp giới hạn ai được thay đổi từng nhóm tài nguyên.

### Hỗ trợ khôi phục và nâng cấp

Database có thể cần nâng cấp riêng, backup trước khi thay đổi và kiểm tra khả năng restore. Chu kỳ đó khác với chu kỳ phát hành ứng dụng. Tách vòng đời giúp nhóm thực hiện migration hoặc khôi phục dữ liệu mà không buộc phải triển khai lại toàn bộ compute.

## 3. Thiết kế ranh giới quản lý trong IaC

Có thể tổ chức tài nguyên thành các lớp theo vòng đời:

1. **Data foundation:** database, bucket, volume, file system, encryption key, backup vault và các chính sách lưu giữ.
2. **Shared platform:** mạng, subnet, security group, private endpoint, DNS và các dịch vụ nền tảng dùng chung.
3. **Compute/workload:** máy chủ, node pool, instance group, container service và cấu hình triển khai ứng dụng.
4. **Application release:** phiên bản ứng dụng, migration schema, cấu hình runtime và kiểm tra sau triển khai.

Không bắt buộc mọi dự án phải có bốn state riêng. Điều quan trọng là mỗi tài nguyên có một chủ sở hữu và ranh giới thay đổi phù hợp. Có thể dùng nhiều module trong một root configuration hoặc tách thành các root/state độc lập nếu cần phân quyền và vận hành riêng.

~~~mermaid
flowchart TD
    A["Data foundation"] --> B["Database / object storage / volumes"]
    C["Shared platform"] --> D["Network / security / private endpoints"]
    E["Compute layer"] --> F["Replaceable instances / containers"]
    B --> E
    D --> E
    G["Application release"] --> H["App version and schema migration"]
    E --> G
~~~

Data foundation và shared platform thường tồn tại lâu hơn compute. Compute có thể được thay thế nhiều lần; ứng dụng có thể phát hành thường xuyên hơn nữa. Các phụ thuộc phải được thể hiện qua input/output rõ ràng.

### Module boundary và state boundary không giống nhau

Đặt database trong module riêng giúp mã dễ tổ chức, nhưng nếu module đó vẫn được gọi từ cùng một root configuration thì database và compute vẫn có thể nằm trong cùng state. Module là ranh giới tổ chức mã; backend/state là ranh giới lưu trạng thái và phối hợp thực thi.

Nếu cần giới hạn quyền triển khai, tách blast radius hoặc cho phép data foundation được quản lý theo lịch riêng, có thể tách root configuration và state. Khi đó cần định nghĩa giao diện chia sẻ dữ liệu giữa các state, chẳng hạn output được công bố có kiểm soát hoặc parameter/configuration store.

Không nên tách state chỉ để tạo nhiều thư mục. Việc tách làm tăng số pipeline, backend, quyền, quy trình locking và quan hệ phụ thuộc liên state. Chỉ tách khi lợi ích về quyền sở hữu, vòng đời hoặc khôi phục lớn hơn chi phí vận hành.

## 4. Ví dụ Terraform: tách database khỏi compute

Một cấu hình đơn giản có thể đặt database và máy chủ trong cùng root:

~~~hcl
resource "aws_db_instance" "app" {
  identifier               = "payments-prod"
  engine                   = "postgres"
  instance_class           = var.db_instance_class
  allocated_storage        = 100
  username                 = var.db_username
  password                 = var.db_password
  db_subnet_group_name     = aws_db_subnet_group.app.name
  vpc_security_group_ids   = [aws_security_group.database.id]
  deletion_protection      = true
  skip_final_snapshot      = false
  final_snapshot_identifier = var.final_snapshot_identifier
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.app.id
}
~~~

Ví dụ thể hiện database và compute có các thuộc tính vòng đời khác nhau. Tuy nhiên, nếu cả hai nằm trong cùng state, một lần apply vẫn có thể tác động tới cả hai nếu cấu hình thay đổi. Cần xem plan trước khi áp dụng.

Trong môi trường thật, không ghi mật khẩu trực tiếp vào mã hoặc file biến được commit. Cấp giá trị qua secrets manager hoặc cơ chế secret injection của pipeline; đánh dấu input nhạy cảm để hạn chế hiển thị và vẫn bảo vệ state/backend vì giá trị có thể được lưu trong state.

Đối với hệ thống cần ranh giới rõ hơn, có thể đặt database trong root configuration data-foundation và compute trong root configuration workload. Root workload nhận endpoint hoặc thông tin kết nối qua giao diện được kiểm soát. Database state có thể được giới hạn quyền ghi cho nhóm nền tảng, trong khi pipeline ứng dụng chỉ có quyền triển khai compute.

Ví dụ giao diện output của data foundation:

~~~hcl
output "database_endpoint" {
  description = "Endpoint kết nối database"
  value       = aws_db_instance.app.address
}

output "database_security_group_id" {
  description = "Security group của database"
  value       = aws_security_group.database.id
}
~~~

Root workload nhận các giá trị cần thiết qua input:

~~~hcl
variable "database_endpoint" {
  type        = string
  description = "Endpoint do data foundation cung cấp"
}

variable "database_security_group_id" {
  type        = string
  description = "Security group của database"
}
~~~

Pipeline hoặc hệ thống cấu hình sẽ cung cấp các output này theo cách có kiểm soát. Tránh cấp quyền đọc toàn bộ state nhạy cảm của data foundation cho mọi pipeline workload chỉ để lấy một endpoint. Có thể công bố các giá trị cần thiết qua parameter store hoặc một interface hẹp hơn.

### Lưu ý về ví dụ database

Các tên resource và thuộc tính trong ví dụ cần được điều chỉnh theo provider, phiên bản và môi trường thực tế. Với RDS, bật deletion protection giúp dịch vụ từ chối xóa DB instance khi bảo vệ còn hiệu lực. Việc tắt bảo vệ và xóa database phải là một thay đổi có chủ đích, được review và có phương án backup/restore.

Final snapshot cần có tên duy nhất theo yêu cầu của dịch vụ và phải được lưu giữ theo chính sách. Không nên dùng một tên snapshot cố định cho nhiều lần xóa nếu dịch vụ không cho phép trùng tên.

## 5. Bảo vệ tài nguyên dữ liệu khỏi thao tác xóa ngoài ý muốn

Có nhiều lớp bảo vệ, và mỗi lớp giải quyết một loại rủi ro khác nhau.

### Terraform lifecycle prevent_destroy

Có thể khai báo:

~~~hcl
resource "aws_db_instance" "app" {
  # Các thuộc tính database được lược bỏ

  lifecycle {
    prevent_destroy = true
  }
}
~~~

Khi resource vẫn còn trong cấu hình, Terraform sẽ từ chối plan có hành động destroy đối với resource đó. Đây là một hàng rào ở lớp cấu hình Terraform.

Cần hiểu giới hạn: prevent_destroy không phải cơ chế bảo vệ độc lập ở phía cloud. Nếu resource block bị xóa khỏi cấu hình, quy tắc lifecycle cũng không còn trong cấu hình để ngăn việc destroy. Vì vậy, với dữ liệu quan trọng, hãy kết hợp bảo vệ ở provider/cloud như deletion protection, IAM deny hoặc policy, backup và phê duyệt.

Không nên xem prevent_destroy là lý do để bỏ qua việc review plan. Khi cần xóa tài nguyên có chủ đích, quy trình phải nêu rõ cách gỡ bảo vệ, người phê duyệt, backup và bước xác minh.

### Bảo vệ ở phía nền tảng

Tùy dịch vụ, có thể sử dụng:

- Deletion protection cho database hoặc load balancer.
- Bucket versioning và object lock/retention khi phù hợp.
- IAM policy hoặc organization policy hạn chế thao tác xóa.
- Backup vault lock hoặc chính sách bảo vệ backup.
- Snapshot và retention policy.
- Quyền tách biệt giữa người triển khai ứng dụng và người quản trị dữ liệu.

Các cơ chế này cần được cấu hình cẩn thận. Ví dụ, retention hoặc object lock có thể khiến dữ liệu không thể xóa trong một khoảng thời gian; điều đó hữu ích cho tuân thủ nhưng cũng ảnh hưởng tới quy trình dọn dẹp và chi phí.

### Quy trình phê duyệt xóa

Xóa tài nguyên dữ liệu cần có quy trình rõ ràng:

1. Xác nhận chủ sở hữu dữ liệu và mục đích xóa.
2. Kiểm tra phụ thuộc từ ứng dụng, job, người dùng và hệ thống khác.
3. Xác nhận backup/snapshot mới nhất và khả năng restore.
4. Kiểm tra retention, legal hold và yêu cầu tuân thủ.
5. Review plan hoặc change set để xác nhận đúng tài nguyên bị xóa.
6. Yêu cầu phê duyệt độc lập với người tạo thay đổi khi mức rủi ro yêu cầu.
7. Thực hiện trong cửa sổ thay đổi phù hợp.
8. Xác minh kết quả và lưu bằng chứng.

## 6. Volume và máy chủ: tách ổ dữ liệu khỏi vòng đời instance

Một ứng dụng có thể cần block storage gắn với máy chủ. Nếu dữ liệu trên volume cần tồn tại qua các lần thay thế máy, volume nên được quản lý độc lập hoặc có chính sách giữ lại phù hợp.

Ví dụ minh họa:

~~~hcl
resource "aws_ebs_volume" "data" {
  availability_zone = var.availability_zone
  size              = 100
  type              = "gp3"

  tags = {
    Name = "payments-data"
  }

  lifecycle {
    prevent_destroy = true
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
~~~

Khi thay instance, volume có thể được detach rồi attach vào máy mới theo quy trình phù hợp. Tuy nhiên, cần kiểm tra giới hạn của loại volume, vùng khả dụng, hệ điều hành, filesystem, cách mount và khả năng ghi đồng thời. Một số loại volume chỉ có thể gắn vào instance trong cùng Availability Zone; không phải mọi filesystem đều an toàn khi nhiều máy cùng truy cập.

Việc tách volume khỏi instance không tự động bảo đảm dữ liệu nhất quán. Trước khi detach cần dừng ghi hoặc flush filesystem theo đúng quy trình. Nếu volume được gắn lại khi hệ thống cũ vẫn ghi dữ liệu, có thể gây hỏng filesystem hoặc mất cập nhật.

### Delete behavior của volume

Provider có thể có thuộc tính điều khiển việc xóa volume khi instance bị xóa, chẳng hạn cấu hình delete-on-termination trong block device mapping. Cần kiểm tra đúng resource schema và hành vi mặc định của provider. Không dựa vào mặc định không được xác nhận.

Đối với volume dữ liệu, nên thể hiện rõ chính sách giữ/xóa trong mã, đồng thời dùng backup/snapshot trước thay đổi phá hủy. Boot volume có thể có vòng đời khác data volume; không nên áp dụng cùng một quy tắc cho cả hai mà không xem xét yêu cầu khôi phục.

## 7. Object storage và database có vòng đời riêng

### Object storage

Object bucket thường sống lâu hơn các instance ứng dụng. Ứng dụng nên truy cập bucket qua IAM role, service account hoặc identity phù hợp, thay vì lưu file nghiệp vụ trên local disk của từng instance.

Các chính sách cần xem xét:

- Versioning để phục hồi object bị ghi đè hoặc xóa.
- Lifecycle policy để chuyển lớp lưu trữ hoặc hết hạn dữ liệu theo quy định.
- Retention hoặc object lock khi có yêu cầu lưu giữ bất biến.
- Replication nếu cần khả năng phục hồi theo vùng hoặc tài khoản.
- Encryption và quản lý khóa.
- Quyền truy cập theo prefix, bucket hoặc workload identity.

Versioning không thay thế backup toàn diện; object có thể bị xóa logic hoặc lifecycle có thể hết hạn các phiên bản theo chính sách. Hãy kiểm tra khả năng khôi phục và thời gian lưu giữ thực tế.

### Database

Database có vòng đời dài hơn compute nhưng vẫn cần nâng cấp, migration, backup và có thể thay thế khi cần. Không nên để mỗi instance ứng dụng tự tạo một database độc lập nếu dữ liệu phải dùng chung.

Các hoạt động cần quản lý riêng:

- Tạo và nâng cấp engine/database instance.
- Thay đổi storage, encryption, subnet và security group.
- Schema migration và thay đổi tương thích ứng dụng.
- Backup tự động, snapshot thủ công và retention.
- Replication, failover và phục hồi thảm họa.
- Thay đổi credential và luân chuyển secret.
- Xóa database và xử lý snapshot cuối cùng.

Schema migration cần được phối hợp với phiên bản ứng dụng. Một chiến lược thường dùng là expand-and-contract: trước tiên thêm cấu trúc mới tương thích với cả phiên bản cũ và mới, triển khai ứng dụng dùng cấu trúc mới, di chuyển dữ liệu, rồi mới loại bỏ cấu trúc cũ sau khi xác minh.

## 8. Backup, snapshot và khả năng phục hồi

Giữ tài nguyên không đồng nghĩa dữ liệu đã an toàn. Một database có thể còn nguyên nhưng bị hỏng logic, mã độc mã hóa, lỗi người dùng hoặc lỗi vùng. Backup và restore là một phần của vòng đời dữ liệu.

Hai chỉ số quan trọng:

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường tính bằng thời gian.
- **RTO (Recovery Time Objective):** thời gian tối đa có thể chấp nhận để khôi phục dịch vụ.

Ví dụ, RPO 15 phút nghĩa là tổ chức đặt mục tiêu có thể khôi phục dữ liệu về thời điểm không cũ hơn khoảng 15 phút trước sự cố. RTO 2 giờ nghĩa là dịch vụ cần phục hồi trong vòng 2 giờ. Đây là mục tiêu cần được kiểm chứng bằng kiến trúc backup, replication và thử nghiệm, không chỉ ghi trong tài liệu.

Một chiến lược backup nên xác định:

- Tần suất và loại backup.
- Retention theo yêu cầu nghiệp vụ và tuân thủ.
- Mã hóa và quyền truy cập.
- Bản sao ở tài khoản hoặc vùng độc lập khi cần.
- Bảo vệ backup khỏi thao tác xóa hoặc sửa trái phép.
- Quy trình restore và thứ tự phục hồi phụ thuộc.
- Kiểm thử restore định kỳ và đo thời gian thực tế.

Snapshot không phải lúc nào cũng là backup ứng dụng nhất quán. Với database hoặc hệ thống có nhiều volume, cần dùng cơ chế snapshot nhất quán hoặc công cụ backup của ứng dụng. Kiểm tra tính toàn vẹn dữ liệu sau restore.

### Kiểm thử restore

Một quy trình restore test nên:

1. Chọn bản backup theo chính sách và xác nhận có thể truy cập.
2. Khôi phục vào môi trường cách ly.
3. Kiểm tra engine, schema, dữ liệu và quyền.
4. Chạy kiểm tra tính toàn vẹn và truy vấn đại diện.
5. Đo thời gian khôi phục để đối chiếu RTO.
6. Xác định thời điểm dữ liệu phục hồi để đối chiếu RPO.
7. Ghi lại lỗi, thời lượng và hành động cải thiện.
8. Dọn môi trường thử nghiệm theo quy trình, tránh xóa nhầm bản backup gốc.

## 9. Thay thế compute mà không thay thế dữ liệu

Các chiến lược triển khai như immutable infrastructure, rolling update và blue-green thường thay compute trong khi giữ database hoặc storage ổn định.

### Immutable infrastructure

Thay vì sửa máy chủ đang chạy, pipeline tạo image hoặc instance mới từ cấu hình đã kiểm tra. Khi máy mới sẵn sàng, traffic được chuyển sang; máy cũ được thu hồi sau khi xác minh. Dữ liệu nghiệp vụ được lưu ở database hoặc storage riêng.

Lợi ích là môi trường compute có thể tái tạo và rollback bằng phiên bản trước. Điều kiện là ứng dụng không phụ thuộc vào dữ liệu chỉ tồn tại trên local disk của instance.

### Blue-green deployment

Môi trường blue đang phục vụ người dùng; môi trường green được tạo với phiên bản mới. Sau khi kiểm tra, traffic chuyển sang green. Database có thể được dùng chung nếu phiên bản ứng dụng tương thích với schema trong giai đoạn chuyển đổi.

Nếu phiên bản mới yêu cầu schema không tương thích, cần migration theo giai đoạn hoặc chiến lược đồng bộ dữ liệu. Chỉ chuyển traffic khi các kiểm tra đã đạt và có kế hoạch rollback.

### Rolling update

Thay thế từng phần compute theo đợt. Database và object storage vẫn giữ nguyên, nhưng cần bảo đảm phiên bản cũ và mới có thể cùng hoạt động trong thời gian rollout. Nếu ứng dụng ghi dữ liệu theo định dạng mới mà phiên bản cũ không đọc được, rollback compute có thể thất bại dù database vẫn còn.

## 10. Migration dữ liệu là thay đổi vòng đời có rủi ro cao

Di chuyển database, volume hoặc object storage sang dịch vụ mới không đơn giản là thay đổi một thuộc tính IaC. Quá trình có thể cần sao chép dữ liệu, đồng bộ thay đổi, xác minh tính toàn vẹn và chuyển hướng ứng dụng.

Một quy trình migration điển hình:

1. Xác định nguồn, đích, dung lượng và phụ thuộc.
2. Xác định downtime cho phép và mục tiêu RPO/RTO.
3. Chọn phương pháp: snapshot/restore, replication, export/import hoặc công cụ migration.
4. Thử migration trong môi trường đại diện.
5. Backup nguồn và xác minh khả năng restore.
6. Thực hiện initial copy và đồng bộ các thay đổi phát sinh.
7. Tạm dừng hoặc điều tiết ghi theo chiến lược cutover.
8. Kiểm tra dữ liệu, schema, quyền và hiệu năng tại đích.
9. Chuyển ứng dụng sang đích.
10. Theo dõi sau cutover và giữ phương án rollback trong khoảng thời gian đã định.
11. Chỉ thu hồi nguồn sau khi chủ sở hữu xác nhận và retention cho phép.

Không xóa nguồn ngay sau khi pipeline migration báo thành công. Cần xác nhận dữ liệu đã đầy đủ, ứng dụng hoạt động ổn định và các bản backup cần giữ vẫn tồn tại.

## 11. Kubernetes: workload tạm thời và persistent storage

Trong Kubernetes, Pod thường có thể bị xóa và tạo lại. Dữ liệu cần tồn tại qua vòng đời Pod phải được lưu trên PersistentVolume (PV) hoặc dịch vụ dữ liệu bên ngoài.

PersistentVolumeClaim (PVC) biểu diễn yêu cầu lưu trữ của workload. StorageClass có thể cấp phát PV động. Chính sách reclaim của PV ảnh hưởng điều gì xảy ra khi claim được giải phóng:

- **Retain:** giữ PV và dữ liệu để quản trị viên xử lý hoặc tái sử dụng theo quy trình.
- **Delete:** xóa tài nguyên lưu trữ được cấp phát cùng PV khi claim được giải phóng, tùy provisioner và cấu hình.
- **Recycle:** cơ chế cũ, không nên dùng cho thiết kế mới nếu nền tảng không còn hỗ trợ.

Cần kiểm tra StorageClass, reclaim policy và hành vi của CSI driver. Không mặc định mọi PVC bị xóa đều giữ lại dữ liệu.

Ví dụ PVC:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: durable-storage
  resources:
    requests:
      storage: 50Gi
~~~

Deployment có thể mount claim vào container. Khi Pod được thay thế, claim vẫn có thể được giữ lại và mount vào Pod mới theo các điều kiện của storage backend. Với workload có trạng thái, cần xem xét cách shutdown sạch, flush dữ liệu, attach/detach và khả năng chạy nhiều replica.

## 12. Quyền sở hữu, state và quyền truy cập

Tách vòng đời cần đi kèm phân quyền. Nếu pipeline compute có quyền xóa database hoặc bucket, ranh giới module/state chưa đủ để bảo vệ dữ liệu.

Có thể phân chia quyền theo trách nhiệm:

| Chủ thể | Quyền thường cần | Quyền cần hạn chế |
|---|---|---|
| Pipeline compute | Tạo/thay thế instance, node group, service | Xóa database, bucket, backup |
| Pipeline data foundation | Tạo/cập nhật database, storage, backup policy | Sửa workload ngoài phạm vi |
| Ứng dụng runtime | Đọc/ghi dữ liệu theo vai trò | Tạo/xóa hạ tầng hoặc thay đổi retention |
| Backup operator | Tạo và kiểm tra backup/restore | Thay đổi ứng dụng không liên quan |
| Người phê duyệt dữ liệu | Review thao tác migration/xóa | Dùng credential triển khai hằng ngày |

State backend cũng cần quyền riêng. Pipeline workload chỉ nên đọc những giá trị cần thiết từ data foundation, không nên có quyền ghi state của data foundation nếu không cần.

Secrets và encryption keys cần được quản lý độc lập. Nếu database được giữ lại nhưng khóa mã hóa bị xóa, dữ liệu có thể không còn giải mã được. Key lifecycle vì vậy cũng phải được thiết kế cùng data lifecycle.

## 13. Quy trình thay đổi và thu hồi an toàn

Trước khi thay thế hoặc xóa compute:

1. Xác định compute có lưu dữ liệu cục bộ hay không.
2. Xác nhận dữ liệu đã được chuyển tới storage bền vững hoặc backup.
3. Kiểm tra traffic, session, job và kết nối đang hoạt động.
4. Thực hiện drain hoặc shutdown sạch nếu cần.
5. Review plan để xác nhận volume/database/bucket không bị xóa.
6. Tạo compute mới và kiểm tra khả năng truy cập dữ liệu.
7. Chuyển traffic hoặc workload.
8. Xác minh health và dữ liệu.
9. Thu hồi compute cũ theo chính sách.

Trước khi xóa dữ liệu:

1. Xác nhận yêu cầu xóa và chủ sở hữu.
2. Kiểm tra retention, legal hold và các phụ thuộc.
3. Tạo hoặc xác minh backup/snapshot.
4. Thử restore nếu rủi ro hoặc yêu cầu yêu cầu.
5. Review plan/change set và xác nhận đúng resource.
6. Tháo bảo vệ xóa theo quy trình phê duyệt.
7. Thực hiện xóa và kiểm tra kết quả.
8. Lưu bằng chứng, thời điểm và thông tin backup còn lại.

Không nên để một pipeline phát hành ứng dụng tự động xóa dữ liệu chỉ vì resource block biến mất khỏi cấu hình compute.

## 14. Những lỗi thường gặp

**Lưu dữ liệu nghiệp vụ trên boot disk của instance.** Thay instance có thể làm mất dữ liệu. Hãy chuyển dữ liệu sang database, object storage hoặc volume có vòng đời riêng.

**Đặt database cùng vòng đời với app instance.** Việc thay máy chủ có thể kéo theo thay database. Tách resource, module, state hoặc quyền theo mức cần thiết.

**Nghĩ rằng module riêng đồng nghĩa state riêng.** Module trong cùng root configuration vẫn thường dùng chung state. Cần phân biệt ranh giới mã với ranh giới state/backend.

**Chỉ dùng prevent_destroy để bảo vệ dữ liệu.** Quy tắc này có giới hạn và không thay thế deletion protection, IAM policy, backup hoặc phê duyệt ở nền tảng.

**Cho rằng snapshot là đủ.** Snapshot có thể không nhất quán với ứng dụng hoặc không đáp ứng RPO/RTO. Cần restore test và kiểm tra dữ liệu.

**Xóa volume cùng instance theo mặc định.** Boot volume và data volume có mục đích khác nhau. Xác định delete behavior rõ ràng và kiểm tra provider schema.

**Không tính tới encryption key.** Giữ database nhưng xóa key có thể làm dữ liệu không thể giải mã. Key cần có quyền sở hữu, backup và retention tương ứng.

**Migration xong là xóa nguồn ngay.** Cần xác minh dữ liệu, ứng dụng, backup và khoảng thời gian rollback trước khi thu hồi nguồn.

**Dùng shared database nhưng không kiểm soát schema compatibility.** Blue-green hoặc rolling update có thể chạy nhiều phiên bản ứng dụng đồng thời. Dùng migration tương thích theo giai đoạn và kiểm thử rollback.

**Xóa PVC mà không kiểm tra reclaim policy.** Provisioner có thể xóa storage thật. Xác minh StorageClass, PV policy và backup trước thao tác.

**Cấp quyền xóa dữ liệu cho pipeline compute.** Một lỗi cấu hình hoặc plan ngoài ý muốn có thể gây mất dữ liệu. Tách IAM role và quyền backend theo trách nhiệm.

## 15. Ghi nhớ

Compute thường cần thay thế nhanh để vá lỗi, mở rộng hoặc phát hành phiên bản mới; dữ liệu cần tồn tại lâu hơn và có quy trình bảo vệ riêng. Thiết kế IaC nên phân loại tài nguyên theo vòng đời, xác định chủ sở hữu, ranh giới state và quyền thao tác. Máy chủ hoặc Pod chỉ nên giữ dữ liệu có thể tái tạo; dữ liệu nghiệp vụ cần nằm trên database, object storage hoặc persistent storage có backup và quy trình phục hồi.

Kết hợp các lớp bảo vệ như deletion protection, lifecycle prevent_destroy, IAM policy, versioning, snapshot, retention và restore test. Khi thay compute, xác nhận dữ liệu vẫn còn và workload mới truy cập được; khi migration hoặc xóa dữ liệu, yêu cầu review, backup, xác minh và phê duyệt theo mức rủi ro. Nhờ vậy, pipeline có thể thay thế compute thường xuyên mà không vô tình phá hủy dữ liệu cần duy trì.
