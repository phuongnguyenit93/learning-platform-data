# Thiết kế vòng đời đĩa, snapshot và bảo vệ dữ liệu khi thay thế

## 1. Vì sao vòng đời đĩa cần được thiết kế riêng?

Đĩa lưu trữ có vòng đời dài hơn nhiều thành phần compute. Một máy ảo có thể được thay thế khi nâng image hoặc đổi instance type, trong khi dữ liệu ứng dụng, database, log và file người dùng cần tồn tại qua nhiều lần thay đổi máy chủ.

Nếu Terraform quản lý máy ảo và đĩa như một khối không phân biệt, một thay đổi tưởng như nhỏ có thể dẫn tới thay thế resource chứa dữ liệu. Khi đó, hệ thống có thể mất dữ liệu, mất khả năng khôi phục hoặc gián đoạn dịch vụ.

Thiết kế vòng đời đĩa cần trả lời các câu hỏi:

- Đĩa chứa hệ điều hành, dữ liệu ứng dụng hay dữ liệu tạm?
- Đĩa có cần tồn tại độc lập với instance không?
- Thuộc tính nào có thể cập nhật tại chỗ, thuộc tính nào buộc phải thay thế?
- Snapshot được tạo lúc nào và có nhất quán với ứng dụng không?
- Bản sao lưu được giữ trong bao lâu, ở đâu và ai có quyền xóa?
- Khi thay thế, dữ liệu được restore, đồng bộ và chuyển sang đĩa mới như thế nào?
- Làm sao giữ đĩa cũ cho đến khi xác minh dữ liệu mới?
- Kế hoạch rollback có đáp ứng RPO và RTO không?

Terraform mô tả desired state và điều phối resource lifecycle. Nó không tự hiểu ý nghĩa dữ liệu bên trong filesystem hoặc database. Muốn bảo vệ dữ liệu, cần kết hợp Terraform lifecycle, snapshot/backup service, quy trình ứng dụng và kiểm tra phục hồi.

## 2. Phân biệt boot disk, data disk và ephemeral storage

Trước khi thiết kế resource, hãy phân loại dữ liệu:

| Loại lưu trữ | Nội dung thường gặp | Yêu cầu vòng đời |
|---|---|---|
| Boot/root disk | OS, package và cấu hình máy | Có thể tạo lại từ image, nhưng cần giữ log hoặc dữ liệu đặc biệt nếu có |
| Persistent data disk | Database, file, upload, dữ liệu ứng dụng | Phải tồn tại qua thay thế compute; backup và restore có kiểm soát |
| Ephemeral/local disk | Cache, scratch, temporary data | Có thể mất khi instance dừng hoặc thay thế |
| Shared/network filesystem | Dữ liệu dùng bởi nhiều instance | Quản lý riêng availability, access, backup và consistency |
| Backup/snapshot | Điểm khôi phục của dữ liệu | Có retention, encryption, access control và restore test |

Không lưu dữ liệu duy nhất trên boot disk nếu quy trình thay thế máy có thể xóa nó. Tách data disk khỏi compute giúp thay instance độc lập với dữ liệu, nhưng vẫn cần kiểm soát detach, attachment, filesystem và ứng dụng.

Ephemeral storage phù hợp với cache hoặc dữ liệu có thể tái tạo. Không dùng nó cho dữ liệu cần phục hồi sau sự cố nếu chưa có cơ chế sao chép riêng.

## 3. Terraform quản lý resource disk như thế nào?

Một resource disk thường có các thuộc tính như:

- Kích thước và loại volume.
- IOPS và throughput.
- Availability zone hoặc vùng đặt dữ liệu.
- Encryption và KMS key.
- Snapshot nguồn khi tạo volume.
- Tags và metadata.
- Attachment tới compute.
- Chính sách xóa hoặc bảo vệ theo provider.

Một số thuộc tính có thể thay đổi tại chỗ. Một số thuộc tính khác có thể yêu cầu provider thay thế resource. Hành vi cụ thể phụ thuộc cloud provider, resource type và phiên bản provider.

Không giả định thay đổi size, type, availability zone, encryption hoặc IOPS luôn có cùng lifecycle trên mọi nền tảng. Hãy đọc schema/tài liệu của provider đang dùng và xem plan trước khi apply.

Ví dụ minh họa AWS EBS volume:

~~~hcl
resource "aws_ebs_volume" "data" {
  availability_zone = var.availability_zone
  size              = var.data_volume_size_gib
  type              = "gp3"
  encrypted         = true
  kms_key_id        = var.kms_key_arn

  tags = {
    Name        = "application-data"
    Environment = var.environment
    DataClass   = "persistent"
  }

  lifecycle {
    prevent_destroy = true
  }
}
~~~

Ví dụ này tạo một EBS volume được mã hóa và đặt guard ngăn Terraform destroy khi resource vẫn có prevent_destroy. Giá trị prevent_destroy không phải backup; cần snapshot hoặc backup độc lập.

## 4. Phân biệt Terraform state với bản sao lưu dữ liệu

Terraform state lưu mapping giữa resource address và đối tượng thật, cùng các thuộc tính Terraform cần để quản lý resource. State không phải bản sao dữ liệu bên trong volume.

| Thành phần | Bảo vệ điều gì? | Có thể khôi phục file/database không? |
|---|---|---|
| Terraform state backup | Mapping và metadata quản lý hạ tầng | Không |
| Volume snapshot | Nội dung block storage tại thời điểm snapshot | Có, bằng cách tạo volume từ snapshot hoặc quy trình restore |
| Database backup | Dữ liệu logic và metadata database | Có, theo công cụ database |
| Application backup | Dữ liệu và cấu hình theo logic ứng dụng | Có, nếu quy trình backup đầy đủ |
| Machine image | OS và cấu hình image | Không thay thế backup data disk |

Nếu mất state, có thể cần import resource hoặc phục hồi state version. Điều đó không khôi phục dữ liệu đã bị xóa khỏi volume.

Nếu mất volume, state còn nguyên cũng không thể tái tạo dữ liệu. Cần có snapshot/backup phù hợp và quy trình restore đã được thử nghiệm.

Bảo vệ state backend và bảo vệ dữ liệu lưu trữ là hai yêu cầu khác nhau. Cả hai đều cần encryption, access control, retention và audit.

## 5. Snapshot là gì?

Snapshot là điểm ghi nhận trạng thái dữ liệu của một volume tại một thời điểm theo cơ chế của storage provider. Snapshot thường được dùng để:

- Tạo volume mới từ dữ liệu đã chụp.
- Khôi phục sau thao tác sai hoặc hỏng dữ liệu.
- Sao chép dữ liệu sang region/account khác.
- Tạo môi trường test từ bản dữ liệu đã che thông tin.
- Lưu mốc trước một thay đổi có rủi ro.
- Hỗ trợ backup policy và disaster recovery.

Một số dịch vụ block storage triển khai snapshot theo cơ chế incremental sau lần đầu; một số dịch vụ có semantics và chi phí khác. Cần xem tài liệu provider để hiểu snapshot có bao gồm toàn bộ block, cách tính phí, giới hạn, thời gian hoàn tất và khả năng copy.

Snapshot không mặc nhiên là application-consistent. Nó chỉ bảo đảm mức nhất quán mà nền tảng storage và ứng dụng phối hợp được.

## 6. Crash-consistent và application-consistent snapshot

Có hai khái niệm quan trọng:

- **Crash-consistent:** snapshot giống trạng thái dữ liệu sau một sự cố mất điện đột ngột. Filesystem hoặc database có thể cần journal recovery khi khởi động.
- **Application-consistent:** ứng dụng đã được chuẩn bị để dữ liệu và transaction ở trạng thái nhất quán trước khi snapshot. Có thể cần flush buffer, checkpoint, freeze filesystem hoặc dùng công cụ backup riêng.

Ví dụ, snapshot một volume đang chứa database có thể chụp khi transaction chưa hoàn tất. Database có thể khôi phục bằng transaction log, nhưng không nên giả định mọi ứng dụng đều xử lý được như nhau.

Để tăng consistency:

1. Dùng native backup API của database nếu có.
2. Quiesce hoặc pause ghi trong khoảng thời gian cần thiết.
3. Flush dữ liệu và filesystem cache theo quy trình ứng dụng.
4. Tạo snapshot hoặc snapshot group theo hướng dẫn nền tảng.
5. Resume ứng dụng sau khi snapshot được khởi tạo thành công.
6. Ghi lại thời điểm, nguồn, application checkpoint và snapshot ID.

Không dùng depends_on trong Terraform như một cách làm database flush hoặc freeze filesystem. Dependency graph chỉ điều phối thứ tự resource operation; nó không tự gọi logic consistency của ứng dụng.

## 7. Snapshot đơn lẻ và snapshot nhất quán nhiều đĩa

Ứng dụng có thể sử dụng nhiều volume cùng lúc: một volume chứa database data, một volume chứa transaction log và một volume chứa file upload.

Nếu snapshot từng volume tại các thời điểm khác nhau, các thành phần có thể không tương ứng cùng một transaction boundary. Khi restore, dữ liệu giữa các volume có thể lệch nhau.

Với workload nhiều volume:

- Xác định nhóm volume phải được backup đồng thời.
- Dùng snapshot group hoặc cơ chế multi-volume backup do provider hỗ trợ.
- Quiesce ứng dụng trước khi chụp nếu cần application consistency.
- Ghi mapping volume, snapshot, mount point và thứ tự restore.
- Kiểm tra restore toàn bộ nhóm trong cùng một lần diễn tập.

Nếu provider không hỗ trợ snapshot group nhất quán, hãy thiết kế quy trình backup ở tầng ứng dụng/database hoặc dừng ghi trong cửa sổ snapshot theo yêu cầu.

## 8. Snapshot không thay thế backup strategy

Snapshot thường nằm trong cùng hệ sinh thái cloud và có thể chịu chung rủi ro với volume nguồn nếu account, key hoặc quyền quản trị bị xâm phạm.

Một backup strategy nên cân nhắc:

- Bản sao khác region hoặc failure domain.
- Account backup riêng với quyền xóa hạn chế.
- Immutable retention hoặc vault lock nếu nền tảng hỗ trợ.
- Encryption key và khả năng phục hồi key.
- Retention theo ngày/tuần/tháng.
- Backup database theo transaction log và recovery point.
- Kiểm tra restore định kỳ.
- Quy trình phục hồi khi account hoặc KMS key bị mất quyền truy cập.

Snapshot trước khi thay thế hữu ích cho rollback gần thời điểm thay đổi. Backup dài hạn cần đáp ứng yêu cầu lưu trữ và khôi phục của tổ chức.

## 9. RPO và RTO định hướng tần suất backup

Hai chỉ số giúp định nghĩa mục tiêu phục hồi:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, đo bằng thời gian.
- **RTO (Recovery Time Objective):** thời gian tối đa để khôi phục dịch vụ về trạng thái hoạt động chấp nhận được.

Ví dụ:

| Workload | RPO mục tiêu | RTO mục tiêu | Hướng thiết kế |
|---|---|---|---|
| Cache có thể tái tạo | Nhiều giờ hoặc không cần backup | Vài phút | Rebuild từ nguồn chính |
| File ứng dụng nội bộ | 1 giờ | 4 giờ | Snapshot định kỳ và kiểm tra restore |
| Database giao dịch | Vài phút hoặc thấp hơn | 1 giờ | Native backup, transaction log, snapshot nhất quán |
| Archive | 24 giờ | 1 ngày | Backup dài hạn, kiểm tra tính toàn vẹn |

Các con số chỉ minh họa. RPO/RTO phải được thống nhất với owner nghiệp vụ và xác minh bằng diễn tập. Snapshot mỗi giờ không bảo đảm RPO một giờ nếu thời gian tạo snapshot, replication và retention không đáp ứng.

## 10. Retention và lifecycle của snapshot

Snapshot cần có chính sách lưu trữ rõ ràng:

- Snapshot trước thay đổi giữ trong bao lâu?
- Backup hàng ngày/tuần/tháng giữ theo chu kỳ nào?
- Snapshot nào cần copy sang region hoặc account khác?
- Ai được phép xóa snapshot?
- Snapshot có bị khóa bởi legal hold hoặc retention lock không?
- Khi xóa volume, snapshot liên quan có được giữ không?
- KMS key dùng để mã hóa snapshot có còn tồn tại trong toàn bộ retention không?

Không giữ mọi snapshot vô thời hạn. Điều đó làm tăng chi phí và có thể tạo nhiều bản dữ liệu nhạy cảm. Ngược lại, không xóa snapshot quá sớm khi chưa xác nhận dữ liệu mới và khả năng rollback.

Retention nên được quản lý bằng backup service hoặc policy tập trung khi có thể. Terraform có thể tạo backup plan, vault, selection và resource liên quan, nhưng cần kiểm tra semantics của provider và quyền xóa.

## 11. Encryption và KMS key lifecycle

Volume và snapshot chứa dữ liệu nhạy cảm cần được mã hóa theo chính sách tổ chức.

Cần xác định:

- Encryption at rest có được bật mặc định không?
- Volume và snapshot dùng key nào?
- Role của Terraform có quyền sử dụng key khi tạo/restore không?
- Backup account hoặc region có thể truy cập key không?
- Key policy có cho phép các service cần thiết không?
- Key rotation có tương thích với backup retention không?
- Điều gì xảy ra nếu key bị disable hoặc scheduled for deletion?

Mất quyền truy cập KMS key có thể khiến snapshot còn tồn tại nhưng không thể restore. Vì vậy, key lifecycle phải dài ít nhất bằng vòng đời dữ liệu được mã hóa, hoặc có quy trình re-encryption/copy phù hợp.

Không xóa KMS key chỉ vì volume nguồn đã bị thay thế. Kiểm tra tất cả snapshot, backup và bản sao còn phụ thuộc vào key.

## 12. Terraform lifecycle meta-arguments

Terraform có một số lifecycle meta-arguments hữu ích khi quản lý disk:

| Meta-argument | Ý nghĩa | Giới hạn |
|---|---|---|
| prevent_destroy | Chặn Terraform plan destroy resource khi guard còn trong cấu hình | Không chặn thao tác xóa ngoài Terraform; không phải backup |
| create_before_destroy | Yêu cầu tạo replacement trước khi destroy bản cũ nếu khả thi | Có thể vướng quota, tên duy nhất, attachment hoặc giới hạn provider |
| ignore_changes | Bỏ qua thay đổi của thuộc tính được chỉ định trong diff | Có thể che drift; không bảo vệ dữ liệu |
| replace_triggered_by | Kích hoạt replacement khi resource/expression được chỉ định thay đổi | Cần review tác động replacement tới dữ liệu |
| precondition | Kiểm tra điều kiện trước khi thực hiện resource operation | Không thay thế kiểm tra runtime của ứng dụng |
| postcondition | Kiểm tra điều kiện sau khi provider đọc/tạo resource | Không phải kiểm thử backup restore |

Ví dụ bảo vệ volume khỏi thao tác destroy qua Terraform:

~~~hcl
resource "aws_ebs_volume" "database" {
  availability_zone = var.availability_zone
  size              = var.database_volume_size
  type              = "gp3"
  encrypted         = true

  lifecycle {
    prevent_destroy = true
  }
}
~~~

Nếu một thay đổi yêu cầu thay thế volume, Terraform sẽ báo lỗi do prevent_destroy. Đây là một guardrail hữu ích để buộc nhóm xử lý kế hoạch bảo vệ dữ liệu trước khi thay đổi.

## 13. Giới hạn của prevent_destroy

prevent_destroy chỉ là một quy tắc trong cấu hình Terraform:

- Nó chặn Terraform thực hiện destroy khi lifecycle guard vẫn áp dụng.
- Nó không ngăn người có quyền cloud xóa volume qua console hoặc API.
- Nó không ngăn mất dữ liệu do lỗi ứng dụng, filesystem hoặc provider.
- Nó không tạo snapshot.
- Nó không bảo đảm backup còn restore được.
- Nếu resource block bị xóa khỏi cấu hình, lifecycle rule đi kèm cũng không còn ở đó để chặn thao tác như trước.

Do đó, không dùng prevent_destroy như biện pháp bảo vệ duy nhất cho database disk. Kết hợp backup policy, IAM/RBAC, deletion protection của nền tảng nếu có, review plan và restore testing.

Khi cần bỏ guard, phải có thay đổi được review, snapshot/backup phù hợp và approval đúng cấp. Không xóa lifecycle rule chỉ để làm plan hết lỗi.

## 14. Khi nào dùng create_before_destroy?

create_before_destroy hữu ích khi replacement có thể tạo resource mới trong lúc resource cũ vẫn hoạt động:

~~~hcl
resource "aws_ebs_volume" "cache" {
  availability_zone = var.availability_zone
  size              = var.cache_volume_size
  type              = "gp3"

  lifecycle {
    create_before_destroy = true
  }
}
~~~

Tuy nhiên, volume mới không thể tự động thay thế vai trò của volume cũ chỉ vì nó được tạo trước. Cần xử lý dữ liệu, attachment, mount và ứng dụng.

Các giới hạn thường gặp:

- Quota hoặc capacity không đủ để giữ cả hai volume.
- Resource name hoặc địa chỉ cần duy nhất.
- Hai volume không thể cùng attach theo cách workload mong muốn.
- Volume mới ở AZ khác không thể attach vào instance cũ.
- Attachment resource có thể bị thay đổi hoặc detach theo dependency.
- Database cần đồng bộ dữ liệu trước cutover.

Với data disk, thường an toàn hơn khi tạo snapshot, tạo volume mới từ snapshot, xác minh dữ liệu, chuyển workload và giữ volume cũ trong thời gian rollback. create_before_destroy có thể hỗ trợ một phần lifecycle nhưng không thay thế quy trình migration.

## 15. Vì sao không dùng ignore_changes để “bảo vệ” disk?

Ví dụ:

~~~hcl
lifecycle {
  ignore_changes = [size]
}
~~~

Cấu hình này yêu cầu Terraform bỏ qua thay đổi của thuộc tính size khi lập kế hoạch update. Nó không ngăn volume bị xóa, không tạo snapshot và không bảo vệ dữ liệu.

Nếu người vận hành thay đổi kích thước ngoài Terraform, ignore_changes có thể làm Terraform không báo drift ở thuộc tính đó. Điều này làm giảm khả năng quan sát và có thể khiến nhóm bỏ lỡ thay đổi quan trọng.

Chỉ dùng ignore_changes khi có ownership rõ ràng: thuộc tính nào do hệ thống khác quản lý, vì sao Terraform không được điều chỉnh và cách audit drift ra sao. Không thêm nó chỉ để plan “xanh”.

## 16. Hiểu replacement trong Terraform plan

Khi provider đánh dấu một thuộc tính là ForceNew hoặc resource không hỗ trợ update tại chỗ, Terraform có thể đề xuất replacement.

Trong plan, replacement thường được thể hiện bằng ký hiệu tương tự:

~~~text
-/+ resource will be replaced
~~~

Ý nghĩa là resource cũ sẽ bị destroy và resource mới được tạo theo thứ tự được chọn bởi lifecycle. Với disk chứa dữ liệu, cần dừng lại và hỏi:

- Volume cũ có dữ liệu duy nhất không?
- Snapshot đã hoàn tất và được xác minh chưa?
- Volume mới được tạo từ image trống hay snapshot?
- Có cần copy dữ liệu cuối cùng sau snapshot không?
- Attachment và mount point có thay đổi không?
- Ứng dụng có thể chạy song song với hai volume không?
- Rollback có cần giữ volume cũ không?

Không approval một replacement chỉ dựa vào việc plan không có lỗi. Thay đổi disk phải được review theo tác động dữ liệu và khả năng phục hồi.

## 17. Snapshot trước replacement nên là một giai đoạn riêng

Với dữ liệu quan trọng, không nên giả định một depends_on đơn giản sẽ tạo ra snapshot application-consistent ngay trước khi volume bị destroy.

Một quy trình an toàn hơn tách thành các giai đoạn:

1. Xác nhận workload và volume cần thay.
2. Tạm dừng hoặc quiesce ghi theo runbook.
3. Tạo snapshot hoặc backup nhất quán.
4. Chờ trạng thái snapshot hoàn tất.
5. Ghi snapshot ID và metadata vào change record.
6. Kiểm tra encryption, region, account và retention.
7. Tạo volume mới từ snapshot.
8. Đồng bộ phần dữ liệu phát sinh sau snapshot nếu cần.
9. Chuyển attachment/mount và xác minh ứng dụng.
10. Chỉ xóa volume cũ sau khi owner chấp thuận và thời gian rollback kết thúc.

Việc tách snapshot thành một bước được xác nhận giúp tránh trường hợp replacement chạy trước khi snapshot đã hoàn tất hoặc snapshot chụp sai thời điểm.

## 18. Ví dụ tạo snapshot của EBS volume

Với AWS provider, có thể mô tả một EBS snapshot:

~~~hcl
resource "aws_ebs_snapshot" "prechange" {
  volume_id   = aws_ebs_volume.data.id
  description = "Snapshot before data volume migration"

  tags = {
    Name        = "data-prechange"
    Environment = var.environment
    Purpose     = "pre-replacement"
  }
}
~~~

Resource này tạo snapshot từ volume đang được Terraform quản lý. Trong vận hành, hãy xác minh trạng thái snapshot và các thuộc tính encryption/ownership trước khi dùng nó làm nguồn restore.

Không nên dựa vào việc Terraform biết dependency giữa snapshot và volume để kết luận snapshot luôn application-consistent. Nếu cần consistency, phải quiesce workload hoặc dùng native backup workflow trước khi tạo snapshot.

Đối với backup dài hạn, cân nhắc dịch vụ backup policy tập trung thay vì chỉ tạo snapshot thủ công trong một root module.

## 19. Tạo volume mới từ snapshot

Khi snapshot đã hoàn tất, có thể tạo EBS volume mới từ snapshot đó:

~~~hcl
resource "aws_ebs_volume" "replacement" {
  availability_zone = var.target_availability_zone
  snapshot_id       = aws_ebs_snapshot.prechange.id
  size              = var.replacement_size_gib
  type              = "gp3"
  encrypted         = true

  lifecycle {
    prevent_destroy = true
  }
}
~~~

Kích thước volume mới không được nhỏ hơn kích thước nguồn theo yêu cầu của EBS. Cần kiểm tra giới hạn provider, loại volume, IOPS/throughput và encryption key phù hợp.

Nếu snapshot được mã hóa bằng KMS key, quyền sử dụng key và khả năng tạo volume từ snapshot phải được kiểm tra. Không giả định chỉ cần có quyền đọc snapshot là đủ để restore.

Resource mới có địa chỉ Terraform riêng. Điều này giúp giữ volume cũ và mới cùng tồn tại trong giai đoạn migration. Sau khi xác minh, nhóm có thể chuyển attachment và cập nhật cấu hình theo một thay đổi được review riêng.

## 20. Attachment và mount point cũng có lifecycle

Tạo volume mới chưa đủ để ứng dụng sử dụng được. Cần quản lý attachment, thiết bị trong hệ điều hành và mount point.

Ví dụ attachment EBS:

~~~hcl
resource "aws_volume_attachment" "replacement" {
  device_name = var.replacement_device_name
  volume_id   = aws_ebs_volume.replacement.id
  instance_id = aws_instance.application.id
}
~~~

Trong giai đoạn migration, dùng device name phù hợp và không giả định tên thiết bị trong guest OS luôn giống tên API. Hệ điều hành có thể ánh xạ device theo thứ tự khác.

Các bước hệ điều hành có thể gồm:

- Xác định volume bằng UUID hoặc metadata ổn định.
- Kiểm tra filesystem và partition.
- Mount vào đường dẫn thử nghiệm.
- Xác minh owner, permission và dung lượng.
- Đồng bộ dữ liệu cuối cùng.
- Cập nhật mount configuration theo UUID.
- Chuyển ứng dụng sang đường dẫn mới.

Không format volume mới nếu nó được tạo từ snapshot chứa filesystem cần phục hồi. Thao tác format có thể phá hủy dữ liệu vừa restore.

## 21. Quy trình migration data disk

Một quy trình migration điển hình:

~~~mermaid
flowchart TD
    A["Xác định volume và mục tiêu thay thế"] --> B["Kiểm tra backup, RPO/RTO và owner"]
    B --> C["Quiesce ứng dụng hoặc dùng backup API"]
    C --> D["Tạo snapshot / backup"]
    D --> E["Xác minh snapshot hoàn tất"]
    E --> F["Tạo volume mới từ snapshot"]
    F --> G["Attach vào môi trường kiểm tra"]
    G --> H["Kiểm tra filesystem và dữ liệu"]
    H --> I["Đồng bộ phần thay đổi cuối"]
    I --> J["Cutover mount / application"]
    J --> K{"Smoke test đạt?"}
    K -->|Không| L["Rollback về volume cũ"]
    K -->|Có| M["Giữ volume cũ theo retention"]
    M --> N["Xóa sau approval và hết rollback window"]
~~~

Nếu dữ liệu tiếp tục thay đổi sau snapshot, cần một bước đồng bộ cuối. Với database, nên dùng native replication/log shipping hoặc quy trình backup/restore phù hợp thay vì chỉ copy filesystem đang ghi.

Trong thời gian rollback, volume cũ cần được giữ nguyên và không được ghi đồng thời từ hai nơi nếu filesystem hoặc database không hỗ trợ multi-writer.

## 22. Cutover và rollback

Cutover là thời điểm workload chuyển từ volume cũ sang volume mới. Cần xác định trước:

- Thời gian dừng ghi.
- Cách flush dữ liệu.
- Cách detach volume cũ.
- Cách attach volume mới.
- Mount point và filesystem UUID.
- Cách cập nhật application configuration.
- Smoke test và health check.
- Điều kiện rollback và người có quyền quyết định.

Rollback không chỉ là attach lại volume cũ. Nếu ứng dụng đã ghi dữ liệu mới vào volume mới, volume cũ có thể bị thiếu transaction. Cần xác định liệu rollback chấp nhận mất phần ghi sau cutover hay phải đồng bộ ngược.

Đối với database, hãy dùng replication hoặc recovery log để bảo đảm dữ liệu sau cutover có thể được xử lý. Không mount cùng một filesystem read-write trên hai instance đồng thời trừ khi hệ thống filesystem được thiết kế hỗ trợ điều đó.

## 23. Snapshot và backup tự động bằng policy

Với nhiều volume, backup policy giúp tránh phụ thuộc vào thao tác thủ công. Một policy có thể định nghĩa:

- Resource được chọn bằng tag hoặc selection rule.
- Tần suất backup.
- Retention theo ngày/tuần/tháng.
- Backup vault.
- Copy sang region/account khác.
- Encryption.
- Lifecycle transition hoặc archive nếu dịch vụ hỗ trợ.
- Quyền restore và quyền xóa.

Ví dụ một kế hoạch AWS Backup ở mức khái niệm:

~~~hcl
resource "aws_backup_vault" "infrastructure" {
  name = "infrastructure-backups"
}

resource "aws_backup_plan" "daily" {
  name = "daily-volume-backup"

  rule {
    rule_name         = "daily"
    target_vault_name = aws_backup_vault.infrastructure.name
    schedule          = "cron(0 2 * * ? *)"

    lifecycle {
      delete_after = 35
    }
  }
}
~~~

Đây là ví dụ tối giản để minh họa backup vault, schedule và retention. Trong triển khai thật, cần thêm selection/assignment để chỉ định resource được backup, IAM role cho AWS Backup, encryption policy, copy actions và kiểm tra các giới hạn của dịch vụ.

Không áp dụng retention 35 ngày cho mọi dữ liệu mà chưa xác định RPO/RTO, chi phí và yêu cầu pháp lý.

## 24. Bảo vệ snapshot khỏi xóa nhầm

Một snapshot có thể là bản sao duy nhất còn lại của dữ liệu. Cần kiểm soát quyền xóa:

- Tách quyền backup administration khỏi quyền triển khai workload.
- Dùng vault lock hoặc immutable retention nếu dịch vụ hỗ trợ.
- Hạn chế xóa snapshot bằng IAM policy.
- Ghi audit mọi thao tác delete và change retention.
- Không cho pipeline ứng dụng xóa backup ngoài phạm vi.
- Giữ backup ở account riêng nếu mô hình tổ chức yêu cầu.
- Xác minh key và quyền restore trước khi cần phục hồi.

Terraform prevent_destroy trên resource snapshot có thể ngăn một số thao tác destroy qua Terraform, nhưng không chặn xóa qua console/API. Ngược lại, policy cloud có thể ngăn xóa ngoài Terraform nhưng cũng làm Terraform destroy thất bại. Cần thiết kế hai lớp quyền nhất quán.

## 25. Data retention và xóa volume

Khi xóa instance hoặc thay đổi module, cần xác định volume sẽ được giữ, detach hay xóa. Không dựa vào default behavior mà chưa kiểm tra provider.

Các câu hỏi:

- Volume có được quản lý như resource độc lập không?
- Attachment bị xóa có detach volume hay xóa luôn volume?
- Instance termination có giữ data volume không?
- Root volume và data volume có cùng deletion policy không?
- Snapshot có được giữ sau khi volume bị xóa không?
- Resource nào chịu trách nhiệm cleanup sau migration?
- Dữ liệu có yêu cầu secure deletion hoặc retention hold không?

Với AWS EBS, volume là resource riêng và có thể có vòng đời độc lập với instance. Tuy nhiên, root block device và data volume có các cấu hình gắn với instance khác nhau. Hãy đọc provider schema và cloud API semantics cho resource cụ thể.

Không thêm force_detach hoặc cơ chế xóa cưỡng bức chỉ để pipeline hoàn tất. Detach khi workload còn ghi có thể gây filesystem corruption hoặc mất dữ liệu.

## 26. Terraform dependency graph không thay thế runbook

Terraform tự xây dựng dependency graph từ tham chiếu resource. depends_on có thể thêm quan hệ thứ tự khi phụ thuộc không thể suy ra từ biểu thức.

Ví dụ:

~~~hcl
resource "aws_ebs_snapshot" "before_change" {
  volume_id = aws_ebs_volume.data.id
}
~~~

Tham chiếu volume ID tạo dependency tự nhiên: Terraform phải biết volume nguồn trước khi tạo snapshot. Có thể dùng depends_on khi thực sự cần thêm quan hệ thứ tự với resource khác, nhưng dependency đó chỉ điều phối resource operation. Nó không bảo đảm:

- Database đã flush transaction.
- Filesystem đã freeze.
- Ứng dụng đã ngừng ghi.
- Snapshot là application-consistent.
- Backup đã được restore thử.
- Người vận hành đã phê duyệt cutover.

Các bước cần tương tác với ứng dụng hoặc hệ điều hành nên được thực hiện qua quy trình vận hành được kiểm soát. Không dùng local-exec tùy tiện để giả lập một backup workflow nếu chưa có idempotency, error handling và credential boundary rõ ràng.

## 27. Snapshot restore và kiểm tra dữ liệu

Một snapshot chỉ có giá trị phục hồi khi có thể tạo volume và đọc dữ liệu cần thiết.

Restore test nên xác minh:

- Snapshot tồn tại và ở trạng thái hoàn tất.
- Snapshot có đúng volume, region và thời điểm.
- KMS key còn dùng được.
- Volume mới tạo được ở AZ mục tiêu.
- Filesystem nhận diện được.
- Dữ liệu và quyền truy cập đúng.
- Database recovery hoàn tất.
- Ứng dụng đọc/ghi dữ liệu thành công.
- RTO thực tế nằm trong mục tiêu.
- Quy trình cleanup môi trường test không xóa nhầm nguồn backup.

Nên thực hiện restore test định kỳ và sau thay đổi quan trọng trong backup policy, encryption key hoặc quy trình migration.

Không đánh giá backup chỉ bằng số lượng snapshot thành công. Một snapshot có thể hoàn tất nhưng không đáp ứng consistency, thiếu key hoặc không thể restore do quyền bị thay đổi.

## 28. Kế hoạch phục hồi khi thay thế thất bại

Nếu volume mới không hoạt động sau cutover:

1. Dừng hoặc hạn chế ghi để tránh làm lệch dữ liệu.
2. Thu thập log ứng dụng, hệ điều hành và provider.
3. Xác định volume nào chứa bản dữ liệu mới nhất.
4. Kiểm tra snapshot và thời điểm recovery point.
5. Xác định có thể rollback sang volume cũ hay cần restore lại.
6. Kiểm tra filesystem/database consistency.
7. Thực hiện rollback theo runbook.
8. Xác minh ứng dụng và dữ liệu sau phục hồi.
9. Ghi nhận RPO/RTO thực tế và nguyên nhân.
10. Chỉ cleanup volume/snapshot sau khi incident owner chấp thuận.

Không xóa volume cũ ngay sau khi attachment mới hoạt động. Cần một khoảng quan sát và xác nhận dữ liệu trước khi kết thúc rollback window.

## 29. CI/CD và approval cho disk replacement

Thay đổi disk có thể gây mất dữ liệu hoặc downtime. Pipeline nên nhận diện các resource có dữ liệu quan trọng và áp dụng review phù hợp.

Các kiểm soát nên có:

- Plan hiển thị rõ create/update/replace/delete.
- Policy chặn destroy volume quan trọng nếu thiếu approval.
- Yêu cầu snapshot/backup evidence trước replacement.
- Approval từ storage/database owner.
- Apply dùng saved plan đã duyệt.
- Giới hạn credential và workspace.
- Không chạy apply đồng thời trên cùng state.
- Giữ artifact plan và audit record theo policy.
- Theo dõi trạng thái backup và restore test.

Không thể suy ra snapshot đã sẵn sàng chỉ từ một dòng depends_on trong plan. Evidence có thể là snapshot ID, trạng thái hoàn tất, timestamp, encryption key và backup job record từ hệ thống backup.

Nếu plan thay đổi sau khi snapshot hoặc approval, cần xem lại liệu snapshot vẫn đại diện cho dữ liệu cần bảo vệ không.

## 30. Anti-pattern thường gặp

| Anti-pattern | Rủi ro | Cách cải thiện |
|---|---|---|
| Lưu dữ liệu duy nhất trên boot disk | Thay instance có thể làm mất dữ liệu | Tách persistent data volume |
| Nghĩ Terraform state là backup dữ liệu | State không chứa nội dung filesystem | Dùng snapshot và backup chuyên dụng |
| Chỉ bật prevent_destroy | Không chặn xóa ngoài Terraform, không tạo bản sao | Kết hợp backup, IAM và restore test |
| Dùng create_before_destroy mà không kiểm tra attachment | Hai volume có thể không cùng attach được | Thiết kế migration và cutover riêng |
| Snapshot database đang ghi mà không quiesce | Snapshot có thể chỉ crash-consistent | Dùng native backup hoặc quiesce |
| Dùng depends_on để giả định app đã flush | Dependency graph không điều khiển transaction | Tích hợp runbook/application hook |
| Xóa snapshot sau khi apply thành công | Mất điểm rollback trước khi xác minh | Giữ theo retention và rollback window |
| Dùng ignore_changes để che replacement | Drift quan trọng không được review | Xác định owner và policy cho thuộc tính |
| Xóa KMS key khi volume cũ bị xóa | Snapshot còn nhưng không restore được | Quản lý key theo vòng đời backup |
| Attach hai volume cùng mount/ghi đồng thời | Corruption hoặc dữ liệu lệch | Dùng migration và single-writer cutover |
| Retry apply cũ sau lỗi một phần | State và dữ liệu có thể đã thay đổi | Tạo plan mới và xác minh thực tế |
| Chỉ kiểm tra snapshot status | Không chứng minh restore được | Thực hiện restore test định kỳ |

## 31. Quy trình review trước khi thay thế disk

**Bước 1 — Xác định phạm vi**

- Resource disk nào bị thay đổi?
- Dữ liệu gì đang nằm trên volume?
- Ai là owner ứng dụng/database?
- Thuộc tính nào gây replacement?

**Bước 2 — Xác nhận khả năng phục hồi**

- Snapshot/backup mới nhất là gì?
- Snapshot có application consistency cần thiết không?
- Encryption key còn khả dụng không?
- Retention có bao phủ rollback window không?
- Restore test gần nhất có đạt không?

**Bước 3 — Lập kế hoạch migration**

- Tạo volume mới từ snapshot hay tạo volume trống?
- Có cần đồng bộ dữ liệu cuối?
- Cách attach/mount và cutover?
- Thời gian dừng ghi?
- Điều kiện smoke test?
- Điều kiện rollback?

**Bước 4 — Review Terraform plan**

- Plan có destroy/replace volume không?
- Attachment và instance có thay đổi không?
- Snapshot resource có bị xóa/recreate không?
- Có thay đổi KMS, backup vault hoặc retention không?
- Có resource ngoài phạm vi bị tác động không?

**Bước 5 — Apply theo giai đoạn**

- Snapshot/backup trước.
- Tạo volume mới.
- Restore và xác minh.
- Cutover.
- Giữ volume cũ trong rollback window.
- Cleanup sau approval.

## 32. Checklist bảo vệ dữ liệu khi thay thế

**Vòng đời và Terraform**

- Đã phân biệt boot, persistent và ephemeral storage chưa?
- Provider có thuộc tính ForceNew nào trong thay đổi này?
- prevent_destroy có được dùng đúng mục đích không?
- create_before_destroy có khả thi về quota và attachment không?
- Có tránh dùng ignore_changes để che drift không?

**Snapshot và backup**

- Snapshot được tạo ở thời điểm phù hợp chưa?
- Database/filesystem đã được quiesce hoặc backup native chưa?
- Multi-volume consistency đã được xem xét chưa?
- Retention và cross-region/account copy có đáp ứng yêu cầu không?
- KMS key có thể dùng trong toàn bộ thời gian retention không?

**Migration và rollback**

- Volume mới được tạo từ đúng snapshot chưa?
- Filesystem và dữ liệu đã được xác minh chưa?
- Có đồng bộ phần ghi phát sinh sau snapshot không?
- Mount point và attachment đã được kiểm tra chưa?
- Rollback window và người quyết định đã rõ chưa?
- Volume cũ được giữ đến khi owner xác nhận chưa?

**Vận hành**

- Có restore test định kỳ không?
- CI/CD có approval và artifact đúng plan không?
- Có audit snapshot, restore, attach và delete không?
- Có giám sát backup failure và dung lượng không?
- Cleanup có được thực hiện sau retention và approval không?

## 33. Ghi nhớ

Đĩa persistent phải có vòng đời độc lập với compute và được bảo vệ bằng backup có thể phục hồi. Terraform có thể điều phối volume, snapshot, attachment và lifecycle guard, nhưng prevent_destroy không phải backup, create_before_destroy không tự migration dữ liệu và depends_on không làm ứng dụng flush transaction.

Trước replacement, xác định thuộc tính buộc thay thế, tạo snapshot/backup phù hợp với consistency yêu cầu, kiểm tra encryption key và retention, tạo volume mới từ recovery point, xác minh filesystem/database rồi mới cutover. Giữ volume cũ trong rollback window và chỉ cleanup sau khi owner xác nhận.

Một quy trình đáng tin cậy cần kiểm tra plan, approval, state locking, quyền truy cập, snapshot status và restore test. Hãy đánh giá RPO/RTO bằng diễn tập thực tế; backup chỉ đáng tin khi dữ liệu có thể được phục hồi trong thời gian và mức mất dữ liệu mà nghiệp vụ chấp nhận.
