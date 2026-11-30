# Tách cấu hình tính toán khỏi dữ liệu cần lưu giữ lâu dài

**Chương: Máy chủ và lưu trữ**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Khi thiết kế hạ tầng, máy chủ hoặc workload tính toán thường có vòng đời ngắn hơn dữ liệu mà nó xử lý. Một virtual machine có thể được thay thế khi nâng cấp image, đổi instance type hoặc phục hồi sự cố, trong khi database, file upload và dữ liệu nghiệp vụ phải được giữ lại qua nhiều lần thay đổi compute.

Nếu cấu hình compute và dữ liệu lâu dài bị gắn chặt vào cùng một vòng đời, một thao tác thay thế hoặc destroy có thể gây mất dữ liệu ngoài ý muốn. Terraform quản lý resource theo state và dependency graph; vì vậy, người thiết kế cần biểu diễn rõ tài nguyên nào có thể tái tạo, tài nguyên nào cần giữ lại, và quan hệ nào chỉ tồn tại trong thời gian workload đang chạy.

Bài học này trình bày cách tách compute khỏi persistent data bằng Terraform, phân biệt resource và state boundary, quản lý volume attachment, filesystem mount, backup và encryption, đồng thời thiết kế module, dependency và quy trình thay thế compute an toàn.

## 1. Phân biệt compute và persistent data

**Compute** là tài nguyên cung cấp năng lực xử lý: virtual machine, instance, node, container host hoặc nhóm máy chạy ứng dụng. Compute thường có thể được tạo lại từ image, cấu hình và artifact đã kiểm soát.

**Persistent data** là dữ liệu cần tồn tại sau khi compute bị dừng, thay thế hoặc tạo lại. Ví dụ:

- Database files và transaction logs.
- File người dùng tải lên.
- Dữ liệu ứng dụng và hồ sơ nghiệp vụ.
- Queue hoặc event data cần được giữ qua lần triển khai.
- Nội dung cần phục hồi sau sự cố.

Một số tài nguyên nằm giữa hai nhóm. Boot disk có thể chứa hệ điều hành và cấu hình tạm thời; data disk chứa dữ liệu cần giữ. Một managed database có compute và storage được cung cấp như một dịch vụ thống nhất, nhưng dữ liệu vẫn có yêu cầu retention, backup và recovery riêng.

| Thành phần | Vai trò | Vòng đời thường gặp |
|---|---|---|
| VM/compute instance | Chạy hệ điều hành và ứng dụng | Có thể thay thế khi deploy hoặc scale |
| Boot volume | Chứa hệ điều hành | Thường gắn với instance |
| Data volume | Chứa dữ liệu ứng dụng | Tồn tại qua nhiều instance |
| Object storage | Lưu file, backup và artifact | Độc lập với compute |
| Managed database | Cung cấp database service và storage | Dữ liệu có vòng đời riêng, cần backup/retention |
| Volume attachment | Kết nối volume với compute | Thay đổi khi instance được thay thế |
| Filesystem mount | Làm dữ liệu volume khả dụng trong OS | Cần cấu hình lại trên compute mới |

Nguyên tắc thiết kế là có thể thay compute mà không xóa dữ liệu cần giữ, và có thể quản lý dữ liệu mà không phải tạo lại toàn bộ compute stack.

## 2. Vì sao phải tách vòng đời?

Giả sử một ứng dụng chạy trên một EC2 instance và ghi file nghiệp vụ vào ổ đĩa cục bộ. Khi instance bị thay thế để cập nhật AMI, dữ liệu có thể mất nếu ổ đĩa bị xóa cùng instance hoặc chỉ tồn tại trên instance store.

Khi tách data volume:

1. Terraform quản lý EC2 instance như compute có thể thay thế.
2. Terraform quản lý EBS volume như persistent data.
3. Terraform quản lý attachment kết nối volume với instance.
4. Cấu hình hệ điều hành mount volume theo UUID hoặc filesystem label.
5. Backup/snapshot bảo vệ dữ liệu độc lập với instance.

Khi instance cần thay thế, volume có thể được detach khỏi instance cũ và attach vào instance mới theo quy trình. Dữ liệu tiếp tục tồn tại trên volume trong khi compute được tạo lại.

Tách vòng đời không có nghĩa mọi thao tác đều không gián đoạn. Một volume thường chỉ có thể được attach theo giới hạn của loại volume và dịch vụ. Ứng dụng cần được dừng hoặc chuyển sang chế độ an toàn trước khi detach, và phải kiểm tra filesystem consistency trước khi mount ở máy mới.

## 3. Stateless và stateful workload

Một workload **stateless** không lưu trạng thái nghiệp vụ duy nhất trên compute instance. Nếu instance bị thay thế, workload có thể khởi động lại và lấy dữ liệu từ dịch vụ bên ngoài.

Ví dụ:

- Web server phục vụ nội dung tĩnh từ object storage.
- API server lưu session ở cache hoặc database dùng chung.
- Worker xử lý message từ queue bền vững.
- Container được triển khai từ image bất biến và không lưu file nghiệp vụ trên writable layer.

Một workload **stateful** cần giữ dữ liệu qua restart, reschedule hoặc thay thế compute.

Ví dụ:

- Database tự quản lý trên VM.
- Hệ thống lưu file trên block volume.
- Workload xử lý dữ liệu cục bộ trước khi đồng bộ.
- Stateful service cần volume identity ổn định.

Stateless compute dễ scale và replace hơn vì dữ liệu không phụ thuộc vào instance cụ thể. Với stateful workload, phải thiết kế storage identity, backup, attachment, replication và recovery rõ ràng.

## 4. Chọn loại storage theo cách truy cập dữ liệu

Không phải mọi dữ liệu lâu dài đều nên đặt trên block volume.

| Loại storage | Cách truy cập | Trường hợp phù hợp |
|---|---|---|
| Block storage | Thiết bị block gắn với VM hoặc node | Database tự quản lý, filesystem, ứng dụng cần disk semantics |
| File storage | Filesystem chia sẻ qua network | Nhiều compute cần truy cập cùng file tree |
| Object storage | API/object key | Upload, media, backup, log, artifact |
| Managed database storage | Qua database endpoint/protocol | Dữ liệu quan hệ hoặc NoSQL cần dịch vụ quản lý |
| Ephemeral/local instance storage | Gắn với vòng đời host | Cache, scratch data, dữ liệu có thể tái tạo |

Chọn storage dựa trên access pattern, độ bền, latency, throughput, concurrency, retention, chi phí và khả năng phục hồi. Không dùng block volume chỉ vì compute có một ổ đĩa; object hoặc managed service có thể phù hợp hơn.

## 5. Tách resource trong Terraform

Trong Terraform, mỗi resource block đại diện cho một đối tượng được provider quản lý. Có thể quản lý compute, volume và attachment bằng các resource riêng.

Ví dụ AWS:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name        = "application"
    Environment = var.environment
    Role        = "compute"
  }
}

resource "aws_ebs_volume" "application_data" {
  availability_zone = var.availability_zone
  size              = var.data_volume_size_gib
  type              = "gp3"
  encrypted         = true

  tags = {
    Name        = "application-data"
    Environment = var.environment
    Role        = "persistent-data"
  }
}

resource "aws_volume_attachment" "application_data" {
  device_name = "/dev/sdf"
  volume_id   = aws_ebs_volume.application_data.id
  instance_id = aws_instance.application.id
}
~~~

Ở đây, instance và EBS volume là hai resource độc lập. Attachment tham chiếu ID của cả hai nên Terraform tự suy ra dependency. Thay instance có thể làm attachment thay đổi, nhưng volume không cần bị thay thế chỉ vì compute thay đổi.

Ví dụ cần được điều chỉnh theo provider version, Availability Zone, hệ điều hành và yêu cầu của workload. EBS volume phải nằm trong Availability Zone tương thích với instance được attach.

## 6. Attachment có vòng đời riêng

Attachment là quan hệ giữa compute và volume. Nó không phải bản thân dữ liệu.

Khi thay instance:

- Instance cũ có thể bị destroy hoặc stop theo plan.
- Attachment cũ cần được detach.
- Instance mới được tạo.
- Volume được attach vào instance mới.
- Guest OS nhận diện block device và mount filesystem.

Thứ tự cụ thể phụ thuộc dependency graph, provider behavior và các lifecycle rules. Với một volume chỉ hỗ trợ attach vào một instance tại một thời điểm, không thể giả định Terraform luôn attach vào instance mới trước khi detach instance cũ.

Nếu workload cần chuyển đổi không gián đoạn, cần thiết kế cơ chế replication, shared storage, database failover hoặc blue/green data handoff phù hợp. Một EBS volume thông thường không tự trở thành shared filesystem khi attach.

## 7. Bảo vệ volume khỏi destroy ngoài ý muốn

Terraform lifecycle meta-argument prevent_destroy có thể chặn một plan cố gắng destroy resource trong khi cấu hình resource vẫn còn quy tắc này.

~~~hcl
resource "aws_ebs_volume" "application_data" {
  availability_zone = var.availability_zone
  size              = var.data_volume_size_gib
  type              = "gp3"
  encrypted         = true

  lifecycle {
    prevent_destroy = true
  }
}
~~~

Nếu một thay đổi yêu cầu destroy volume, Terraform sẽ báo lỗi thay vì thực hiện thao tác đó. Đây là guardrail hữu ích cho dữ liệu quan trọng.

prevent_destroy không thay thế backup và không bảo vệ khỏi thao tác xóa ngoài Terraform. Nó cũng không phải khóa vĩnh viễn: nếu resource block bị xóa khỏi cấu hình, lifecycle rule đi cùng block đó không còn là biện pháp bảo vệ cho resource đã bị bỏ khỏi configuration. Vì vậy, cần review plan, quyền cloud và quy trình state/resource retirement.

Không thêm prevent_destroy một cách máy móc cho mọi resource. Nó có thể làm cản trở thay đổi hợp lệ và yêu cầu quy trình tháo bảo vệ có kiểm soát khi cần decommission.

## 8. Phân biệt delete-on-termination và volume riêng

Một số compute service có boot disk được tạo cùng instance. Khi instance bị terminate, boot disk có thể bị xóa theo thuộc tính delete-on-termination.

Với AWS EC2, root block device thường có hành vi xóa cùng instance theo cấu hình mặc định của dịch vụ/provider. Có thể cấu hình thuộc tính phù hợp để giữ root volume, nhưng việc quản lý dữ liệu nghiệp vụ trên root disk thường làm ranh giới vòng đời khó hiểu.

Với dữ liệu cần giữ lâu dài, một volume riêng được quản lý bằng resource riêng thường tạo ranh giới rõ hơn:

- Compute có thể thay thế.
- Data volume có thể giữ nguyên.
- Attachment có thể được tạo lại.
- Backup và snapshot có thể được quản lý riêng.

Không coi việc đặt delete_on_termination=false là đủ để có chiến lược persistent data. Vẫn cần kiểm soát volume identity, encryption, backup, retention, restore và quyền truy cập.

## 9. Không lưu dữ liệu duy nhất trên ephemeral disk

Ephemeral disk hoặc instance store thường gắn với vòng đời host. Nó phù hợp với dữ liệu có thể tái tạo:

- Cache.
- Temporary files.
- Scratch space cho batch job.
- Intermediate artifacts.
- Local buffer có thể phục hồi từ nguồn khác.

Không lưu dữ liệu duy nhất cần giữ lâu dài trên ephemeral storage nếu chưa có replication hoặc cơ chế đồng bộ độc lập. Khi instance bị stop, terminate, reschedule hoặc gặp lỗi host, dữ liệu có thể không còn khả dụng.

Với container, writable layer của container cũng không nên được xem là nơi lưu dữ liệu nghiệp vụ lâu dài. Hãy dùng volume, file/object storage hoặc managed data service theo kiến trúc.

## 10. Tách filesystem mount khỏi resource attachment

Terraform có thể tạo volume và attachment, nhưng việc mount filesystem thường cần cấu hình trong guest OS bằng cloud-init, configuration management hoặc bootstrap script.

Quy trình ở mức hệ điều hành:

1. Phát hiện block device mới.
2. Xác định volume bằng UUID, filesystem label hoặc metadata đáng tin cậy.
3. Kiểm tra filesystem đã tồn tại hay chưa.
4. Chỉ tạo filesystem khi volume thực sự mới và chưa được format.
5. Tạo mount point.
6. Cấu hình mount bền vững qua reboot bằng UUID hoặc label.
7. Kiểm tra quyền sở hữu và permission của thư mục.
8. Khởi động ứng dụng sau khi mount đã sẵn sàng.

Không chạy lệnh format mỗi lần instance khởi động. Format một volume đang chứa dữ liệu sẽ phá hủy nội dung filesystem.

Một ví dụ fstab minh họa:

~~~text
UUID=1111-2222  /srv/application-data  xfs  defaults,nofail  0  2
~~~

UUID ở trên chỉ là giá trị minh họa. Trong thực tế phải lấy UUID từ filesystem đã được xác minh. Tùy workload, cần cân nhắc mount options, fsck behavior, timeout và điều kiện khởi động ứng dụng.

## 11. Bootstrap phải idempotent

Bootstrap script có thể được chạy lại khi instance được tạo mới hoặc khi configuration management hội tụ. Vì vậy, các thao tác storage phải idempotent.

Một quy trình bootstrap tốt:

- Kiểm tra thiết bị đã tồn tại.
- Kiểm tra filesystem signature trước khi format.
- Chỉ format khi có bằng chứng volume là mới và việc format đã được cho phép.
- Mount theo UUID/label.
- Không xóa hoặc khởi tạo lại thư mục dữ liệu khi không cần.
- Không ghi đè dữ liệu cũ bằng seed data mỗi lần deploy.
- Chỉ khởi động ứng dụng khi mount đúng volume.

Terraform user_data có thể được dùng để khởi tạo instance, nhưng thay đổi user_data có thể khiến instance bị replace hoặc chạy lại script tùy cấu hình/provider. Hãy thiết kế script an toàn khi chạy nhiều lần và kiểm soát rõ cơ chế rerun.

## 12. Backup và snapshot độc lập với compute

Persistent data vẫn có thể mất do lỗi operator, lỗi ứng dụng, ransomware, hỏng filesystem hoặc sự cố vùng. Một volume tồn tại lâu hơn VM không có nghĩa dữ liệu được bảo vệ đầy đủ.

Chiến lược bảo vệ dữ liệu nên xác định:

- Tần suất snapshot hoặc backup.
- Retention theo loại dữ liệu.
- Điểm khôi phục mục tiêu (RPO).
- Thời gian khôi phục mục tiêu (RTO).
- Mã hóa backup.
- Quyền xóa và quyền restore.
- Bản sao ở account/region khác nếu cần.
- Kiểm tra restore định kỳ.

Với AWS EBS, snapshot có thể tạo bản sao dữ liệu volume tại một thời điểm. Snapshot cần được quản lý lifecycle và retention riêng; không giữ vô hạn nếu không có yêu cầu.

Backup phải được kiểm tra bằng restore test. Một snapshot thành công chỉ chứng minh thao tác snapshot hoàn tất, không chứng minh ứng dụng có thể phục hồi và chạy đúng.

## 13. Encryption và quản lý khóa

Data volume và backup thường cần encryption at rest. Khi dùng AWS EBS, có thể bật encryption và chọn KMS key theo yêu cầu tổ chức.

Ví dụ:

~~~hcl
resource "aws_ebs_volume" "application_data" {
  availability_zone = var.availability_zone
  size              = var.data_volume_size_gib
  type              = "gp3"
  encrypted         = true
  kms_key_id        = var.data_kms_key_arn

  tags = {
    Name        = "application-data"
    Environment = var.environment
  }
}
~~~

KMS key có vòng đời và policy riêng. Nếu key bị disable, schedule deletion hoặc quyền decrypt bị thu hồi, volume/snapshot có thể không phục hồi được theo cách mong muốn.

Hãy quản lý key ownership, rotation, grants, recovery và deletion protection theo chính sách. Không hardcode key material hoặc credential vào HCL.

## 14. Tăng dung lượng và thay đổi compute độc lập

Compute và data volume có thể thay đổi theo nhịp khác nhau:

- Tăng instance type không nhất thiết phải tạo volume mới.
- Thay AMI có thể yêu cầu thay instance nhưng giữ data volume.
- Tăng volume size thường có quy trình riêng và có thể cần mở rộng partition/filesystem trong guest OS.
- Tăng IOPS hoặc throughput có thể là thay đổi thuộc tính volume, tùy loại storage.
- Di chuyển volume sang Availability Zone khác thường cần snapshot và tạo volume mới ở zone đích.

Terraform chỉ quản lý phần hạ tầng mà provider mô hình hóa. Sau khi tăng dung lượng block device, filesystem trong OS có thể vẫn giữ kích thước cũ cho đến khi được mở rộng bằng công cụ phù hợp.

Plan cần được đọc để xác định thay đổi nào in-place, thay đổi nào replacement. Không suy luận rằng một thay đổi dung lượng luôn an toàn chỉ vì Terraform hiển thị update in-place.

## 15. Tách module compute và module storage

Với hệ thống lớn, có thể tách module theo trách nhiệm:

- Module storage tạo volume, encryption, tags, backup policy và outputs.
- Module compute tạo instance, network, IAM và bootstrap.
- Root module kết nối outputs của storage với inputs của compute.

Ví dụ giao diện module:

~~~hcl
module "application_storage" {
  source = "./modules/storage"

  availability_zone = var.availability_zone
  size_gib          = var.data_volume_size_gib
  kms_key_arn       = var.data_kms_key_arn
}

module "application_compute" {
  source = "./modules/compute"

  ami_id       = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
  data_volume_id = module.application_storage.volume_id
}
~~~

Root module điều phối dependency giữa hai module. Module storage không cần biết chi tiết image hoặc instance type; module compute không nên sở hữu policy retention của dữ liệu nếu trách nhiệm đó thuộc platform/data team.

Tên input/output cần thể hiện contract rõ. Tránh để module compute tự tạo một volume không thể quản lý độc lập nếu dữ liệu cần sống qua nhiều lần thay thế compute.

## 16. Module không đồng nghĩa với state riêng

Một điểm cần phân biệt: module chỉ là ranh giới tổ chức và tái sử dụng cấu hình. Các module được gọi từ cùng một root module vẫn nằm trong cùng Terraform state.

Chia file thành compute.tf và storage.tf cũng không tạo state riêng. Tạo module con cũng không tự tách state.

Muốn tách state, cần các root configuration/backend/workspace độc lập và quy trình giao tiếp giữa chúng. Khi đó:

- Storage state có thể sở hữu volume và backup policy.
- Compute state có thể tham chiếu output của storage.
- Quyền truy cập state cần được kiểm soát.
- Thứ tự triển khai và decommission phải được xác định.
- Việc chia sẻ output cần giới hạn dữ liệu được công bố.

Tách state làm giảm phạm vi tác động của một số thay đổi nhưng tăng độ phức tạp vận hành, dependency và phối hợp. Không tách state chỉ vì muốn có nhiều folder.

## 17. Khi nào dùng remote state hoặc data source?

Nếu storage và compute nằm trong hai root configuration khác nhau, compute có thể cần volume ID từ storage.

Một cách là đọc output từ remote state:

~~~hcl
data "terraform_remote_state" "storage" {
  backend = "s3"

  config = {
    bucket = var.state_bucket
    key    = "application-storage/terraform.tfstate"
    region = var.state_region
  }
}

module "application_compute" {
  source = "./modules/compute"

  ami_id         = var.ami_id
  instance_type  = var.instance_type
  subnet_id      = var.subnet_id
  data_volume_id = data.terraform_remote_state.storage.outputs.volume_id
}
~~~

Remote state có thể làm lộ nhiều thông tin trong state hơn một output riêng. Chỉ cấp quyền đọc state khi consumer thực sự cần và cân nhắc công bố thông tin qua API hoặc data store chuyên dụng với phạm vi nhỏ hơn.

Nếu storage được tạo bởi một hệ thống khác, có thể dùng data source của provider để tra cứu volume theo ID hoặc tag. Data source đọc tài nguyên có sẵn; nó không nhận ownership và không thay thế resource quản lý volume.

## 18. Tránh destroy data khi decommission compute

Khi decommission một ứng dụng, cần phân biệt:

1. Dừng hoặc xóa compute.
2. Detach volume.
3. Giữ volume, snapshot hoặc chuyển giao cho owner khác.
4. Xóa dữ liệu sau khi có phê duyệt và đáp ứng retention.

Không gộp bốn bước thành một thao tác destroy không review.

Một quy trình decommission an toàn:

- Xác nhận owner dữ liệu và retention policy.
- Dừng ghi dữ liệu hoặc đưa ứng dụng vào maintenance mode.
- Tạo backup/snapshot và xác minh.
- Detach volume theo quy trình.
- Xác nhận dữ liệu có thể đọc/restore.
- Xóa compute.
- Chuyển volume sang state/owner phù hợp hoặc giữ lại theo policy.
- Chỉ xóa volume khi có phê duyệt và bằng chứng retention đã hoàn tất.

Nếu storage resource nằm trong state khác, compute team không nên có quyền destroy storage chỉ vì cần thay máy chủ.

## 19. Lifecycle và create_before_destroy

Terraform lifecycle meta-argument create_before_destroy có thể giúp giảm downtime khi thay resource bằng cách tạo resource mới trước khi xóa resource cũ, nếu provider và dịch vụ hỗ trợ.

Tuy nhiên, không thể áp dụng máy móc cho compute gắn với một data volume duy nhất. Một volume có thể không cho phép attach đồng thời vào hai instance; việc tạo instance mới trước có thể không đồng nghĩa attachment có thể chuyển trước khi instance cũ được tháo.

Hãy xem xét:

- Resource có thể tồn tại song song không?
- Tên hoặc địa chỉ IP có bị xung đột không?
- Storage có hỗ trợ multi-attach và filesystem có hỗ trợ đồng thời không?
- Ứng dụng có thể chạy đồng thời trên hai instance mà không ghi xung đột không?
- Có cơ chế replication hoặc cutover không?
- Provider có thể thực hiện thứ tự cần thiết không?

Với workload stateful, rolling replacement thường cần một quy trình cutover ở tầng ứng dụng hoặc database. Lifecycle rule chỉ điều khiển hành động Terraform; nó không thay thế thiết kế consistency của dữ liệu.

## 20. Shared storage và multi-attach

Một số loại block storage hỗ trợ multi-attach trong điều kiện cụ thể, nhưng không nên suy ra rằng nhiều VM có thể mount một filesystem thông thường và ghi đồng thời an toàn.

Nếu nhiều compute cần truy cập cùng dữ liệu, hãy đánh giá:

- Shared file storage như NFS hoặc managed file service.
- Object storage qua API.
- Database/service quản lý concurrency.
- Cluster filesystem được hỗ trợ.
- Block multi-attach với filesystem và ứng dụng có khả năng phối hợp.

Multi-attach có thể yêu cầu volume type, instance family, operating system và vùng hỗ trợ cụ thể. Cần xem tài liệu cloud/provider trước khi thiết kế.

## 21. Managed database là một ranh giới khác

Với managed database, compute engine và storage thường được cung cấp như một dịch vụ thống nhất. Terraform có thể quản lý một resource database instance/cluster, nhưng vẫn cần phân biệt:

- Database instance hoặc cluster configuration.
- Allocated storage và autoscaling storage.
- Backup retention và automated snapshots.
- Final snapshot khi destroy.
- Encryption key.
- Deletion protection.
- Parameter group và maintenance window.

Ví dụ AWS RDS:

~~~hcl
resource "aws_db_instance" "application" {
  identifier              = "application-production"
  engine                  = "postgres"
  instance_class          = var.db_instance_class
  allocated_storage       = 100
  storage_encrypted       = true
  backup_retention_period = 14
  deletion_protection     = true
  skip_final_snapshot     = false
  final_snapshot_identifier = "application-production-final"
}
~~~

Ví dụ cần bổ sung các thuộc tính bắt buộc theo engine, provider version và chính sách tổ chức. Deletion protection chặn một số thao tác xóa ở dịch vụ; final snapshot tạo điểm phục hồi khi decommission nếu được cấu hình và quyền cho phép.

Thay đổi DB instance class có thể không ảnh hưởng dữ liệu theo cùng cách với destroy database. Nhưng thay thế hoặc xóa database cần được xem xét riêng vì dữ liệu và compute của dịch vụ có thể có quan hệ lifecycle phức tạp.

## 22. Backup không thay thế replication và availability

Backup giúp phục hồi dữ liệu tại một thời điểm; replication giúp duy trì bản sao hoặc khả năng phục vụ khi một thành phần lỗi. Hai cơ chế giải quyết mục tiêu khác nhau.

| Cơ chế | Mục tiêu | Câu hỏi cần kiểm tra |
|---|---|---|
| Snapshot/backup | Phục hồi dữ liệu về thời điểm trước | Có restore test và retention phù hợp không? |
| Replication | Duy trì bản sao hoặc khả năng chuyển đổi | Replica có nhất quán và failover được không? |
| High availability | Giảm gián đoạn dịch vụ | Có health check, quorum và failover không? |
| Archive | Giữ dữ liệu dài hạn với chi phí phù hợp | Có thể truy xuất trong thời gian yêu cầu không? |

Một volume độc lập với VM vẫn có thể là single point of failure. Hãy xác định RPO/RTO và kiến trúc bảo vệ phù hợp với mức quan trọng của dữ liệu.

## 23. Quản lý ownership và tag cho compute/storage

Compute và storage có thể thuộc các team khác nhau hoặc có vòng đời khác nhau. Tag/label giúp nhận diện owner, workload và mục đích.

Ví dụ:

~~~hcl
locals {
  common_tags = {
    Environment = var.environment
    Application = var.application_name
    CostCenter  = var.cost_center
    ManagedBy   = "Terraform"
  }
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = merge(local.common_tags, {
    Role  = "compute"
    Owner = var.compute_owner
  })
}

resource "aws_ebs_volume" "application_data" {
  availability_zone = var.availability_zone
  size              = var.data_volume_size_gib
  encrypted         = true

  tags = merge(local.common_tags, {
    Role  = "persistent-data"
    Owner = var.data_owner
  })
}
~~~

Tách owner tag có thể giúp nhóm vận hành biết ai phê duyệt resize, snapshot, retention hoặc xóa dữ liệu. Tag không thay thế IAM/RBAC, nhưng hỗ trợ inventory, cost allocation và quy trình ownership.

## 24. Lập kế hoạch thay compute mà giữ data

Một quy trình thay instance có data volume riêng:

1. Review plan để xác định instance sẽ bị replace.
2. Xác nhận volume resource không bị destroy hoặc replace.
3. Kiểm tra attachment change và thứ tự detach/attach.
4. Xác nhận backup gần nhất và khả năng restore.
5. Dừng ứng dụng hoặc bảo đảm dữ liệu đã flush.
6. Apply theo quy trình được duyệt.
7. Xác minh instance mới nhận đúng volume.
8. Mount filesystem theo UUID/label.
9. Kiểm tra permission, filesystem health và dữ liệu.
10. Khởi động ứng dụng và xác minh health.

Không chỉ dựa vào việc plan không hiển thị destroy volume. Cần kiểm tra resource address, volume ID, Availability Zone và attachment để chắc chắn đúng volume đang được giữ.

## 25. Di chuyển dữ liệu sang storage mới

Thay volume hoặc chuyển vùng có thể cần tạo volume mới từ snapshot, sao chép dữ liệu và chuyển ứng dụng sang đích mới.

Một kế hoạch migration nên xác định:

- Nguồn và đích.
- Dung lượng, IOPS, throughput và encryption.
- Phương thức copy/replication.
- Thời gian đồng bộ cuối.
- Cách dừng ghi và cutover.
- Kiểm tra checksum hoặc tính toàn vẹn dữ liệu.
- Rollback path.
- Thời điểm retire nguồn cũ.

Không xóa volume nguồn ngay sau khi copy thành công. Giữ nguồn trong khoảng rollback đã được phê duyệt và chỉ decommission sau khi consumer xác nhận dữ liệu đích.

## 26. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Lưu dữ liệu duy nhất trên boot/ephemeral disk | Mất dữ liệu khi instance bị thay thế | Dùng persistent storage độc lập |
| Gộp compute và data vào cùng vòng đời | Destroy/replace compute có thể xóa dữ liệu | Tách resource và ownership |
| Nghĩ module con có state riêng | Hiểu sai phạm vi destroy và quyền | Phân biệt module với root state |
| Chỉ dùng prevent_destroy làm backup | Không có khả năng phục hồi khi dữ liệu hỏng | Có snapshot và restore test |
| Format volume mỗi lần boot | Phá filesystem và dữ liệu | Kiểm tra signature, chỉ format volume mới |
| Attach volume khác Availability Zone | API từ chối hoặc cần migration | Tạo volume trong zone tương thích |
| Cho nhiều instance mount block filesystem cùng ghi | Corruption hoặc inconsistency | Dùng shared storage/cluster filesystem phù hợp |
| Dùng create_before_destroy không kiểm tra attachment | Hai instance không thể dùng chung volume | Thiết kế detach/cutover rõ |
| Tăng volume size nhưng không mở rộng filesystem | OS vẫn thấy dung lượng cũ | Mở rộng partition/filesystem theo hệ điều hành |
| Xóa compute và volume cùng một lần | Mất dữ liệu nghiệp vụ | Decommission theo từng bước |
| Không kiểm tra KMS key lifecycle | Snapshot/volume có thể không decrypt được | Quản lý key policy và recovery |
| Tin snapshot mà chưa restore test | Không phát hiện backup không dùng được | Thử phục hồi định kỳ |

## 27. Checklist thiết kế compute và persistent data

- [ ] Đã phân loại workload stateless hay stateful.
- [ ] Đã xác định dữ liệu nào cần tồn tại sau khi compute bị thay thế.
- [ ] Storage phù hợp với access pattern và concurrency.
- [ ] Compute và persistent data có resource ownership rõ.
- [ ] Attachment có vòng đời riêng và dependency rõ ràng.
- [ ] Volume nằm đúng Availability Zone/region.
- [ ] Guest OS mount theo UUID hoặc filesystem label.
- [ ] Bootstrap idempotent và không format dữ liệu đã tồn tại.
- [ ] Encryption và KMS key lifecycle được quản lý.
- [ ] Backup, retention, RPO/RTO và restore test đã xác định.
- [ ] prevent_destroy hoặc deletion protection được dùng đúng phạm vi.
- [ ] Plan replacement không destroy volume ngoài ý muốn.
- [ ] Có quy trình detach, reattach và xác minh filesystem.
- [ ] Shared access dùng storage/filesystem hỗ trợ concurrency.
- [ ] State/module boundary phản ánh ownership và vòng đời thực tế.

## 28. Checklist review plan khi thay compute

- [ ] Đúng workspace, backend và resource address.
- [ ] Instance nào sẽ create/update/replace/destroy đã được xác định.
- [ ] Data volume ID và volume resource không bị thay đổi ngoài ý muốn.
- [ ] Attachment thay đổi theo thứ tự có thể thực hiện.
- [ ] Có backup/snapshot phù hợp trước thao tác rủi ro.
- [ ] Ứng dụng đã flush dữ liệu hoặc vào maintenance mode.
- [ ] Instance mới có quyền và network cần thiết để attach volume.
- [ ] Mount configuration dùng đúng UUID/label.
- [ ] Không có script bootstrap format nhầm volume cũ.
- [ ] Có kiểm tra filesystem, dữ liệu và ứng dụng sau cutover.
- [ ] Có rollback plan và người chịu trách nhiệm.

## 29. Kết luận

Tách cấu hình tính toán khỏi dữ liệu cần lưu giữ lâu dài giúp hệ thống có thể thay thế compute mà vẫn giữ dữ liệu qua các lần triển khai, nâng cấp và phục hồi. Trong Terraform, có thể biểu diễn compute, persistent volume và attachment thành các resource riêng, với dependency graph thể hiện đúng quan hệ giữa chúng.

Một data volume độc lập với VM vẫn cần encryption, backup, retention, ownership và quy trình restore. Attachment và filesystem mount có vòng đời riêng; bootstrap phải idempotent và không được format dữ liệu đã tồn tại. Module con không tự tạo state riêng, vì vậy cần thiết kế root state boundary theo ownership và phạm vi tác động thực tế.

Trước khi thay compute hoặc decommission workload, hãy review plan, xác minh volume identity, backup, detach/attach order, mount và ứng dụng sau cutover. Khi ranh giới lifecycle được mô hình hóa rõ, Terraform có thể quản lý compute linh hoạt mà không đặt dữ liệu nghiệp vụ vào nguy cơ bị xóa cùng máy chủ.
