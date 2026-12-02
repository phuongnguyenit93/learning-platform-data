# Đánh giá một thay đổi buộc thay thế tài nguyên có dữ liệu

Một thay đổi IaC đôi khi không thể cập nhật tài nguyên tại chỗ. Provider có thể đánh dấu một thuộc tính là ForceNew, hoặc dịch vụ nền tảng không hỗ trợ sửa thuộc tính đó sau khi tạo. Khi thuộc tính này thay đổi, Terraform phải hủy resource cũ và tạo resource mới. Với tài nguyên không lưu dữ liệu, việc thay thế có thể tương đối đơn giản. Với database, volume, object storage hoặc hệ thống giữ trạng thái, replacement có thể gây mất dữ liệu, gián đoạn dịch vụ, đổi endpoint và làm đứt kết nối của nhiều consumer.

Bài thực hành này dùng tình huống một database production đang lưu dữ liệu chưa mã hóa và cần chuyển sang cấu hình mã hóa theo chính sách. Provider cho biết thay đổi đó buộc thay thế database. Người học sẽ đọc plan, xác định phạm vi ảnh hưởng, kiểm tra backup và khả năng phục hồi, so sánh các chiến lược migration, rồi lập tiêu chí go/no-go và cutover.

Mục tiêu là đánh giá và chuẩn bị thay đổi có kiểm soát. Bài lab dừng ở bước plan và review; không apply thao tác thay thế hoặc xóa database production.

## 1. Mục tiêu học tập

Sau bài thực hành, người học có thể:

- Nhận diện một thay đổi buộc Terraform thay thế resource.
- Phân biệt update in-place với destroy/create replacement.
- Đánh giá ảnh hưởng đến dữ liệu, tính sẵn sàng, endpoint, quyền và dependency.
- Xác định backup, snapshot và restore test cần có trước khi thay thế.
- So sánh snapshot/restore, replication, logical migration và blue/green.
- Hiểu giới hạn của create_before_destroy và prevent_destroy.
- Đọc plan, lưu bằng chứng và xác định điều kiện go/no-go.
- Lập trình tự cutover, xác minh dữ liệu và phương án rollback hoặc forward-fix.

## 2. Tình huống thực hành

Một ứng dụng thương mại điện tử đang dùng PostgreSQL trên Amazon RDS. Database production có dữ liệu đơn hàng và đang hoạt động. Cấu hình hiện tại chưa bật storage encryption. Chính sách bảo mật mới yêu cầu dữ liệu lưu trữ phải được mã hóa bằng KMS key do tổ chức quản lý.

Đội hạ tầng cập nhật cấu hình Terraform để bật mã hóa. Provider cho biết thuộc tính storage_encrypted không thể đổi tại chỗ đối với database hiện có. Plan dự kiến thay thế resource.

Các thông tin ban đầu:

| Thuộc tính | Hiện trạng |
|---|---|
| Dịch vụ | Orders API |
| Database | RDS PostgreSQL |
| Môi trường | Production |
| Dữ liệu | Đơn hàng và thông tin giao dịch |
| Kích thước | 450 GB |
| Mã hóa hiện tại | Chưa bật |
| Mục tiêu | Mã hóa bằng KMS key được phê duyệt |
| Yêu cầu sẵn sàng | Gián đoạn tối thiểu |
| RPO/RTO | Theo SLA của dịch vụ |
| Consumer | API, worker xử lý đơn và báo cáo |
| Thay đổi dự kiến | Provider yêu cầu replacement |

Các con số trên là dữ liệu giả lập để học. Khi xử lý hệ thống thật, phải lấy số liệu từ inventory, monitoring, backup catalog và owner dịch vụ.

### Câu hỏi cần trả lời trước khi triển khai

1. Thuộc tính nào làm resource phải replacement?
2. Plan sẽ hủy resource cũ trước hay tạo resource mới trước?
3. Dữ liệu được chuyển sang database mới bằng cách nào?
4. Endpoint hoặc secret kết nối có thay đổi không?
5. Ứng dụng và worker nào cần được chuyển sang database mới?
6. Có thể quay lại database cũ sau khi ứng dụng bắt đầu ghi vào database mới không?
7. Bằng chứng nào chứng minh snapshot có thể restore và dữ liệu đã đồng bộ?
8. Ai có quyền phê duyệt cutover và ai có quyền dừng thay đổi?

## 3. Phân biệt update in-place và replacement

Update in-place thay đổi một hoặc nhiều thuộc tính của resource hiện có mà không cần hủy và tạo lại resource. Replacement tạo một resource mới để thay thế resource cũ.

Trong Terraform plan, replacement thường được thể hiện bằng ký hiệu:

- -/+ : hủy resource cũ rồi tạo resource mới.
- +/- : tạo resource mới trước, sau đó hủy resource cũ, khi lifecycle và provider cho phép.

Plan cũng có thể ghi chú thuộc tính nào buộc thay thế. Cần đọc chi tiết resource change, không chỉ nhìn tổng số resource được thêm hoặc xóa.

| Dạng thay đổi | Ý nghĩa | Rủi ro cần đánh giá |
|---|---|---|
| ~ update in-place | Cập nhật thuộc tính trên resource hiện tại | Downtime, restart, thay đổi kết nối hoặc hiệu năng |
| -/+ destroy then create | Hủy resource cũ rồi tạo resource mới | Downtime, mất dữ liệu, mất endpoint hoặc resource ID |
| +/- create then destroy | Tạo resource mới trước khi hủy resource cũ | Trùng tên, quota, chi phí, migration và cutover |
| + create | Tạo resource mới độc lập | Dependency, quyền, network và chi phí |
| - destroy | Xóa resource | Dữ liệu, consumer và khả năng phục hồi |

Không phải mọi replacement đều gây mất dữ liệu, nhưng với resource có stateful data, phải giả định dữ liệu có nguy cơ cho đến khi đã chứng minh chiến lược bảo toàn và chuyển dữ liệu.

## 4. Đọc plan và xác định nguyên nhân replacement

Giả sử cấu hình database được quản lý bằng Terraform:

~~~hcl
resource "aws_db_instance" "orders" {
  identifier              = var.db_identifier
  engine                  = "postgres"
  engine_version          = var.engine_version
  instance_class          = var.instance_class
  allocated_storage       = 500
  storage_encrypted       = true
  kms_key_id              = var.database_kms_key_arn
  db_subnet_group_name    = var.db_subnet_group_name
  vpc_security_group_ids  = var.database_security_group_ids
  backup_retention_period = 14
  deletion_protection     = true
  skip_final_snapshot     = false
  final_snapshot_identifier = var.final_snapshot_identifier
}
~~~

Đây là ví dụ cấu hình minh họa, không phải cấu hình production hoàn chỉnh. Username, password, KMS key, subnet và các tham số khác cần được cung cấp theo cơ chế bảo mật và chuẩn của tổ chức.

Khi thay đổi storage_encrypted từ false sang true, provider có thể yêu cầu replacement vì dịch vụ không hỗ trợ bật mã hóa trực tiếp trên instance hiện hữu. Hành vi chính xác phụ thuộc resource type, phiên bản provider và khả năng của dịch vụ; cần xác nhận với tài liệu provider đang khóa trong dự án.

Chạy các bước chỉ đọc hoặc tạo plan:

~~~bash
terraform fmt -check
terraform validate
terraform plan -out=database-change.tfplan
~~~

Xem plan:

~~~bash
terraform show database-change.tfplan
~~~

Không áp dụng plan chỉ để xem điều gì sẽ xảy ra. Saved plan có thể chứa dữ liệu nhạy cảm; lưu trong artifact store có phân quyền và thời hạn phù hợp, không đính kèm plan thô vào log công khai.

### Nhận diện các dấu hiệu quan trọng

Khi đọc plan, ghi lại:

- Địa chỉ Terraform của resource.
- Resource ID và identifier hiện tại.
- Thuộc tính gây replacement.
- Hành động dự kiến theo thứ tự.
- Thuộc tính nào sẽ giữ nguyên và thuộc tính nào thay đổi.
- Snapshot, backup hoặc deletion protection liên quan.
- Resource phụ thuộc và output được consumer sử dụng.
- Thay đổi endpoint, DNS, security group hoặc KMS key.
- Có thao tác destroy nào ngoài database không.

Plan là bằng chứng về hành động Terraform dự kiến theo cấu hình, state và provider hiện tại. Nó không tự chứng minh dữ liệu đã được sao lưu hoặc database mới đã có thể phục vụ ứng dụng.

## 5. Xác định phạm vi ảnh hưởng

Thay thế database có thể ảnh hưởng đến nhiều thành phần ngoài resource database.

~~~mermaid
flowchart TD
    DBOLD["Database hiện tại"] --> API["Orders API"]
    DBOLD --> WORKER["Order workers"]
    DBOLD --> REPORT["Reporting jobs"]
    API --> SECRET["Connection secret"]
    WORKER --> SECRET
    REPORT --> SECRET
    API --> DNS["Database endpoint / DNS"]
    DBOLD --> BACKUP["Snapshots / automated backups"]
    DBOLD --> MON["Metrics / alerts"]
    DBNEW["Database mới đã mã hóa"] --> API
    DBNEW --> WORKER
    DBNEW --> REPORT
~~~

Sơ đồ mô tả dependency cần kiểm tra trong bài lab. Thực tế có thể có thêm replication, proxy, connection pool, ETL, read replica, monitoring agent và dịch vụ bên ngoài.

Lập danh sách consumer:

| Consumer | Cách kết nối | Điều cần kiểm tra |
|---|---|---|
| Orders API | Secret hoặc connection string | Endpoint, TLS, credential và connection pool |
| Order workers | Secret và runtime IAM | Kết nối, retry và xử lý message |
| Reporting jobs | Read endpoint hoặc replica | Read permission, lag và lịch chạy |
| Backup service | Snapshot policy | KMS permission, retention và restore |
| Monitoring | Metrics integration | Database identifier và alert target |
| Operator | Console, CLI hoặc bastion | Quyền truy cập và runbook |

Xác định owner cho database, ứng dụng, KMS key, network, backup và vận hành. Không bắt đầu cutover nếu chưa biết consumer nào còn sử dụng endpoint cũ.

## 6. Đánh giá dữ liệu và tính không thể đảo ngược

Với database, replacement có thể tạo ra một instance trống. Terraform không tự động sao chép dữ liệu nghiệp vụ từ resource cũ sang resource mới chỉ vì resource mới được tạo.

Các câu hỏi cần trả lời:

- Dữ liệu có được sao lưu đầy đủ không?
- Snapshot có nằm ở đúng account và region không?
- Snapshot có được mã hóa theo key mong muốn không?
- KMS key có policy cho phép restore và runtime access không?
- Có kiểm thử restore gần đây không?
- Dữ liệu thay đổi liên tục trong thời gian migration được đồng bộ thế nào?
- Có transaction đang mở khi cutover không?
- Có thể giữ database cũ trong thời gian rollback không?
- Khi database mới nhận write, làm sao đồng bộ dữ liệu ngược nếu phải quay lại?

### Snapshot không đồng nghĩa với restore đã được kiểm chứng

Một snapshot ở trạng thái available chỉ cho biết dịch vụ đã tạo snapshot. Nó không chứng minh:

- Snapshot có thể restore thành công.
- Ứng dụng có thể xác thực vào bản restore.
- Schema và extension cần thiết có đầy đủ.
- Dữ liệu quan trọng còn nguyên vẹn.
- Thời gian restore đáp ứng RTO.
- KMS key và quyền sử dụng key còn hợp lệ.

Cần có restore test trong môi trường cô lập và kiểm tra dữ liệu sau restore.

### Xác định RPO và RTO

- RPO (Recovery Point Objective) là mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng thời gian dữ liệu.
- RTO (Recovery Time Objective) là thời gian mục tiêu để khôi phục dịch vụ.

Nếu chỉ restore từ snapshot tạo trước migration vài giờ, các giao dịch phát sinh sau thời điểm snapshot có thể không xuất hiện trong database mới. RPO phải được đánh giá rõ và chấp nhận trước cutover.

## 7. Bảo vệ database cũ và mới

Trong quá trình migration, cần tránh việc Terraform hoặc người vận hành vô tình xóa database cũ trước khi xác minh database mới.

Một số lớp bảo vệ:

- Deletion protection ở cấp dịch vụ.
- Terraform lifecycle.prevent_destroy trong giai đoạn phù hợp.
- Backup và snapshot có retention.
- IAM policy hạn chế quyền delete.
- Approval riêng cho thao tác replacement hoặc destroy.
- Runbook cutover và rollback.
- Theo dõi audit log cho thao tác nhạy cảm.

Ví dụ lifecycle guard:

~~~hcl
lifecycle {
  prevent_destroy = true
}
~~~

prevent_destroy khiến Terraform từ chối plan có thao tác destroy khi resource block vẫn còn trong cấu hình với lifecycle rule đó. Nó không thay thế backup, deletion protection hoặc IAM guardrail. Nếu resource block bị xóa khỏi cấu hình, rule này không còn bảo vệ resource theo cách người vận hành có thể mong đợi.

Deletion protection của dịch vụ cũng có thể khiến thao tác xóa thất bại. Đây là lớp bảo vệ bổ sung, không phải kế hoạch migration. Khi cần xóa resource cũ sau cutover, phải có phê duyệt riêng và kiểm tra snapshot/retention trước.

## 8. Hiểu giới hạn của create_before_destroy

Terraform lifecycle.create_before_destroy có thể yêu cầu tạo resource mới trước khi hủy resource cũ:

~~~hcl
lifecycle {
  create_before_destroy = true
}
~~~

Cơ chế này có thể giảm khoảng thời gian resource không tồn tại nếu hai resource có thể cùng tồn tại. Tuy nhiên, nó không tự giải quyết các vấn đề sau:

- Không tự sao chép dữ liệu database.
- Không tự chuyển transaction hoặc replication stream.
- Không tự cập nhật ứng dụng sang endpoint mới.
- Không tự kiểm tra dữ liệu sau migration.
- Không bảo đảm tên hoặc identifier có thể trùng trong lúc hai resource cùng tồn tại.
- Không bảo đảm quota, IP, storage hoặc giới hạn dịch vụ đủ cho hai resource.
- Không tạo phương án rollback sau khi database mới đã nhận write.

Với database, tạo resource mới trước thường cần identifier riêng, ví dụ orders-prod-v2. Sau khi restore hoặc replication, nhóm cần kiểm tra dữ liệu và chuyển consumer sang endpoint mới.

Nếu resource mới dùng cùng identifier mà dịch vụ yêu cầu tính duy nhất, create-before-destroy có thể không khả thi. Cần thiết kế identifier và cutover rõ ràng thay vì bật lifecycle flag với kỳ vọng nó tự xử lý migration.

## 9. So sánh các chiến lược chuyển dữ liệu

Có nhiều cách chuyển dữ liệu sang resource mới. Lựa chọn phụ thuộc kích thước dữ liệu, tốc độ ghi, downtime cho phép, RPO/RTO và khả năng của database.

| Chiến lược | Cách hoạt động | Phù hợp khi | Điểm cần lưu ý |
|---|---|---|---|
| Snapshot and restore | Tạo snapshot rồi restore thành database mới | Dữ liệu vừa phải, chấp nhận maintenance window | Có thể mất các write sau snapshot nếu không có delta sync |
| Native replication | Đồng bộ thay đổi từ database cũ sang database mới | Cần giảm downtime | Cần theo dõi replication lag và consistency |
| Logical export/import | Dump dữ liệu và import vào database mới | Cần thay đổi schema hoặc engine | Thời gian phụ thuộc dữ liệu, index và constraint |
| Database migration service | Đồng bộ full load và change data capture | Dữ liệu lớn, yêu cầu downtime thấp | Cần kiểm thử mapping, lag và cutover |
| Blue/green database | Dựng môi trường mới, đồng bộ rồi chuyển traffic | Dịch vụ hỗ trợ quy trình tương ứng | Cần kiểm tra tương thích và chi phí chạy song song |

Không có chiến lược nào luôn tốt nhất. Một snapshot restore đơn giản có thể phù hợp với database ít ghi; hệ thống giao dịch liên tục có thể cần replication hoặc change data capture để giảm mất dữ liệu.

## 10. Thực hành lập phương án snapshot/restore

Trong bài lab, chọn chiến lược snapshot/restore để minh họa. Đây là kế hoạch mô phỏng, không chạy lệnh tạo hoặc xóa database production.

Với Amazon RDS, nếu snapshot nguồn chưa được mã hóa, không giả định có thể restore trực tiếp thành database đã mã hóa. Quy trình cần copy snapshot sang một snapshot mới có bật mã hóa bằng KMS key đích, sau đó restore database từ snapshot copy đã mã hóa. Vì vậy, biến approved_encrypted_snapshot_identifier trong ví dụ Terraform phải tham chiếu đúng snapshot copy đã được xác minh.

### Trước migration

1. Xác nhận database owner và change approver.
2. Kiểm tra backup retention và snapshot hiện có.
3. Tạo snapshot theo runbook.
4. Xác minh snapshot hoàn tất và có thể truy cập.
5. Xác định KMS key đích và quyền restore.
6. Restore thử vào môi trường cô lập.
7. Chạy kiểm tra schema, extension và dữ liệu quan trọng.
8. Đo thời gian restore để so sánh với RTO.
9. Xác định thời điểm freeze write hoặc cơ chế đồng bộ delta.

### Khi restore

1. Tạo database mới với identifier riêng.
2. Chọn snapshot nguồn và KMS key đích.
3. Cấu hình subnet, security group, parameter group và monitoring.
4. Chờ trạng thái available.
5. Xác minh encryption và KMS key.
6. Chạy kết nối TLS và truy vấn read-only.
7. So sánh số lượng bản ghi, checksum hoặc business invariant.
8. Xác minh quyền runtime và backup policy.

### Sau restore

1. Đồng bộ các thay đổi phát sinh sau snapshot nếu chiến lược yêu cầu.
2. Xác nhận replication lag bằng 0 hoặc đạt ngưỡng cutover.
3. Dừng ghi trong thời gian chuyển đổi nếu cần.
4. Chuyển connection secret hoặc endpoint.
5. Khởi động lại hoặc reload connection pool theo runbook.
6. Chạy smoke test nghiệp vụ.
7. Theo dõi error rate, latency và database metrics.
8. Giữ database cũ trong khoảng rollback đã phê duyệt.

## 11. Thiết kế cutover và kiểm tra dữ liệu

Cutover là thời điểm consumer chuyển từ database cũ sang database mới. Đây là bước có rủi ro cao vì hai database có thể bắt đầu nhận các luồng ghi khác nhau.

Một kế hoạch cutover nên xác định:

- Thời điểm bắt đầu maintenance window.
- Cách ngăn write mới vào database cũ.
- Cách chờ transaction đang chạy hoàn tất.
- Cách xác nhận replication hoặc delta sync đã bắt kịp.
- Nguồn connection string hoặc secret cần cập nhật.
- Thứ tự chuyển API, worker và reporting consumer.
- Cách xác minh kết nối và quyền.
- Điều kiện quay lại endpoint cũ.
- Người có quyền tuyên bố cutover thành công.

### Kiểm tra dữ liệu

Không chỉ kiểm tra database mới có thể kết nối. Cần kiểm tra tính toàn vẹn theo đặc thù nghiệp vụ:

- Số lượng record trong các bảng quan trọng.
- Tổng số đơn hàng theo khoảng thời gian.
- Tổng giá trị hoặc checksum được tính từ dữ liệu đã chọn.
- Foreign key và constraint.
- Index và extension.
- Sequence hoặc identity counter.
- Transaction gần thời điểm cutover.
- Job và consumer đã kết nối đến đúng endpoint.

Dùng truy vấn read-only hoặc bản sao dữ liệu kiểm thử. Không chạy truy vấn nặng làm ảnh hưởng database production trong giờ cao điểm.

## 12. Xác định rollback và forward-fix

Rollback database phức tạp hơn rollback một VM không lưu dữ liệu. Nếu database mới đã nhận write, database cũ có thể không còn chứa các giao dịch mới. Chuyển endpoint ngược lại có thể làm mất hoặc phân nhánh dữ liệu.

Trước cutover, phải trả lời:

- Database cũ được giữ bao lâu?
- Có tiếp tục replication ngược từ mới về cũ không?
- Có thể dừng write và chuyển ngược an toàn không?
- Nếu không thể rollback, forward-fix nào được chuẩn bị?
- Snapshot nào là điểm phục hồi?
- Ai phê duyệt hành động phục hồi dữ liệu?

| Thời điểm | Hướng xử lý có thể phù hợp |
|---|---|
| Trước khi database mới nhận write | Có thể chuyển endpoint về database cũ nếu chưa có thay đổi dữ liệu cần giữ |
| Trong lúc cutover, chưa xác nhận consistency | Dừng chuyển đổi, giữ write theo runbook và điều tra |
| Sau khi database mới đã nhận write | Cần replication ngược, reconcile dữ liệu hoặc forward-fix; không tự ý trỏ về database cũ |
| Database mới có lỗi dữ liệu | Dừng write theo incident plan, xác định điểm phục hồi và đánh giá mất dữ liệu |
| Database cũ đã bị xóa | Phục hồi từ snapshot/backup theo RPO và runbook |

Không gọi việc đổi endpoint về database cũ là rollback an toàn nếu chưa chứng minh dữ liệu hai bên đồng bộ.

## 13. Tạo kế hoạch Terraform an toàn

Trong cấu hình thực tế, nên tách các bước migration khỏi một lần apply không kiểm soát.

Một cách tiếp cận là khai báo database mới như một resource riêng với identifier riêng, sau đó chuyển consumer và cuối cùng mới loại bỏ database cũ trong một change riêng.

Ví dụ cấu trúc minh họa:

~~~hcl
resource "aws_db_instance" "orders_v2" {
  identifier              = "orders-prod-v2"
  engine                  = "postgres"
  engine_version          = var.engine_version
  instance_class          = var.instance_class
  storage_encrypted       = true
  kms_key_id              = var.database_kms_key_arn
  snapshot_identifier     = var.approved_encrypted_snapshot_identifier
  db_subnet_group_name    = var.db_subnet_group_name
  vpc_security_group_ids  = var.database_security_group_ids
  backup_retention_period = 14
  deletion_protection     = true
  skip_final_snapshot     = false
  final_snapshot_identifier = var.final_snapshot_identifier_v2
}
~~~

Đây là ví dụ minh họa. Các tham số restore từ snapshot và các thuộc tính tương thích cần được kiểm tra theo phiên bản AWS provider và loại snapshot. Khi restore từ snapshot, một số thuộc tính có thể bị kế thừa hoặc có quy tắc riêng.

Final snapshot identifier cần duy nhất và chưa được sử dụng trong phạm vi dịch vụ. Cần kiểm tra tên snapshot, retention và quyền KMS trước khi phê duyệt thao tác xóa database cũ.

Điểm quan trọng là database mới có định danh riêng và được quản lý như một resource độc lập trong giai đoạn chuyển tiếp. Sau khi dữ liệu đã được chuyển và consumer cutover, việc gỡ database cũ là một thay đổi riêng cần review.

### Tách các thay đổi thành nhiều pull request hoặc change

- Change A: tạo database mới và các phụ thuộc cần thiết.
- Change B: restore/replicate và xác minh dữ liệu.
- Change C: chuyển endpoint hoặc secret cho consumer.
- Change D: theo dõi sau cutover và xác nhận rollback window.
- Change E: phê duyệt riêng để retire database cũ.

Không nhất thiết mỗi bước phải là một pull request riêng nếu hệ thống có quy trình change khác, nhưng bằng chứng và approval của từng giai đoạn phải tách bạch.

## 14. Dùng plan JSON để kiểm tra hành động replacement

Terraform có thể xuất plan sang JSON để pipeline kiểm tra resource action. Ví dụ chỉ in địa chỉ và hành động của resource có delete action:

~~~bash
terraform show -json database-change.tfplan \
  | jq -r '.resource_changes[]
    | select(.change.actions | index("delete"))
    | [.address, (.change.actions | join(","))]
    | @tsv'
~~~

Kết quả giúp phát hiện resource có hành động delete hoặc replacement. Tuy nhiên, không nên chỉ dựa vào script này để tự động phê duyệt. Pipeline cần kết hợp policy theo loại resource và mức độ nhạy cảm.

Ví dụ policy:

- Chặn destroy database production nếu chưa có approval riêng.
- Chặn replacement của storage chứa dữ liệu quan trọng nếu thiếu backup evidence.
- Yêu cầu owner xác nhận khi thay đổi KMS key.
- Chặn thay đổi network hoặc IAM vượt phạm vi đã khai báo.
- Cho phép replacement trong môi trường test khi resource được tạo riêng cho test.

Plan JSON có thể chứa giá trị nhạy cảm. Không lưu toàn bộ JSON trong log công khai. Bộ kiểm tra chỉ nên xuất trường cần thiết như resource address, actions và metadata không nhạy cảm.

## 15. Các lifecycle guardrail và giới hạn

Terraform có một số cơ chế giúp kiểm soát hành động nhưng không thay thế quy trình migration.

| Cơ chế | Tác dụng | Giới hạn |
|---|---|---|
| prevent_destroy | Chặn plan destroy khi resource block còn lifecycle rule | Không bảo vệ nếu cấu hình resource bị xóa; không thay thế backup |
| create_before_destroy | Tạo resource mới trước khi xóa cũ khi khả thi | Không copy dữ liệu hoặc tự cutover; có thể xung đột tên/quota |
| deletion protection | Dịch vụ từ chối xóa resource khi đang bật | Có thể khiến destroy thất bại; cần quy trình tắt có phê duyệt |
| Final snapshot | Tạo snapshot cuối trước khi xóa nếu cấu hình đúng | Không chứng minh snapshot restore được |
| Backup retention | Giữ các bản backup theo chính sách | Cần xác minh restore và quyền/KMS |
| IAM guardrail | Hạn chế principal được phép xóa hoặc thay đổi | Cần kiểm tra cả role, policy và break-glass path |

Không nên bật hoặc tắt các guardrail một cách tùy tiện chỉ để làm cho plan thành công. Thay đổi guardrail phải là một phần của kế hoạch được review.

## 16. Đặt tiêu chí go/no-go

Trước khi bắt đầu migration, định nghĩa tiêu chí cho phép tiếp tục và điều kiện phải dừng.

| Nhóm | GO khi | NO-GO khi |
|---|---|---|
| Plan | Replacement đúng resource và đã review | Có destroy/replace ngoài phạm vi |
| Backup | Snapshot hoàn tất, restore test đạt | Không có backup hoặc restore chưa xác minh |
| Encryption | KMS key, policy và quyền đã xác nhận | Key hoặc quyền restore không sẵn sàng |
| Data | Có phương án đồng bộ và validation | Không xác định được write phát sinh sau snapshot |
| Network | Database mới truy cập từ nguồn cần thiết | Route, firewall hoặc TLS test thất bại |
| Application | Consumer tương thích endpoint mới | Chưa xác định đầy đủ consumer |
| Operations | Monitoring, alert và runbook sẵn sàng | Không có owner trực và phương án phục hồi |
| Approval | Owner và change approver chấp thuận | Thiếu phê duyệt bắt buộc |

Nếu một điều kiện bắt buộc không đạt, dừng migration. Không hạ tiêu chí chỉ để hoàn thành change window.

## 17. Bài tập đọc plan và đưa ra quyết định

Dùng tình huống giả lập sau:

~~~text
# aws_db_instance.orders must be replaced
-/+ resource "aws_db_instance" "orders" {
      identifier        = "orders-prod"
      storage_encrypted = false -> true # forces replacement
      kms_key_id        = null -> "arn:aws:kms:region:account:key/example"
      ...
  }

Plan: 1 to add, 0 to change, 1 to destroy.
~~~

Trả lời các câu hỏi:

1. Vì sao Terraform đề xuất replacement?
2. Hành động -/+ cho biết thứ tự nào?
3. Nếu apply trực tiếp, điều gì có thể xảy ra với dữ liệu?
4. Có thể bật create_before_destroy để giải quyết toàn bộ rủi ro không? Vì sao?
5. Cần xác minh snapshot, KMS key và restore test như thế nào?
6. Những consumer nào phải chuyển endpoint?
7. Làm sao bảo đảm write phát sinh trong lúc migration không bị mất?
8. Điều kiện nào cho phép cutover?
9. Sau khi database mới nhận write, rollback có còn đơn giản không?
10. Khi nào mới được retire database cũ?

### Gợi ý phân tích

- Replacement là do thuộc tính mã hóa không thể thay đổi tại chỗ theo schema/provider trong tình huống này.
- -/+ thể hiện destroy cũ rồi create mới trong plan đó.
- Database mới có thể không có dữ liệu nếu không có snapshot restore hoặc replication.
- create_before_destroy chỉ ảnh hưởng thứ tự vòng đời; nó không sao chép dữ liệu hay chuyển traffic.
- Cần xác minh restore, encryption, quyền KMS, network, schema và business invariant.
- Phải xác định toàn bộ consumer, secret, DNS, connection pool và worker.
- Cần freeze write hoặc cơ chế replication/delta sync và kiểm tra lag.
- Cutover chỉ khi data validation, network, permission, readiness và owner approval đạt.
- Sau khi database mới nhận write, quay lại database cũ có nguy cơ mất các giao dịch mới nếu không có đồng bộ ngược.
- Chỉ retire database cũ sau rollback window, backup verification và phê duyệt riêng.

## 18. Ghi nhận quyết định và bằng chứng

Một change record cần lưu:

- Commit SHA, pull request và pipeline run ID.
- Terraform version, provider version và lock file.
- Backend, workspace và resource address.
- Plan artifact đã review.
- Thuộc tính gây replacement.
- Resource ID cũ và mới.
- Backup/snapshot identifier và thời điểm tạo.
- Restore test result.
- KMS key reference và permission validation.
- Data validation result.
- Consumer đã cutover.
- Thời điểm bắt đầu và kết thúc maintenance window.
- Go/no-go decision và người phê duyệt.
- Rollback/forward-fix decision.
- Thời điểm database cũ được phép retire.

Không ghi password, token, private key, raw state hoặc dữ liệu nghiệp vụ vào change record. Dùng link đến artifact store có phân quyền và thời hạn lưu giữ phù hợp.

## 19. Những lỗi thường gặp khi đánh giá replacement

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ nhìn dòng summary của plan | Bỏ sót thuộc tính buộc replacement | Đọc chi tiết resource change |
| Apply ngay khi thấy replacement | Có thể mất dữ liệu hoặc gây downtime | Dừng, đánh giá data migration và approval |
| Nghĩ create_before_destroy tự chuyển dữ liệu | Database mới có thể rỗng | Thiết kế snapshot/replication riêng |
| Không kiểm thử restore | Snapshot có thể không dùng được khi cần | Restore thử và kiểm tra dữ liệu |
| Chỉ đổi DNS mà quên consumer khác | Worker hoặc reporting tiếp tục ghi database cũ | Lập inventory consumer và cutover sequence |
| Không theo dõi replication lag | Mất các write cuối cùng | Chờ đồng bộ và xác minh trước cutover |
| Quay lại database cũ sau khi DB mới nhận write | Mất hoặc phân nhánh dữ liệu | Có reverse replication hoặc forward recovery |
| Tắt deletion protection quá sớm | Database cũ bị xóa trước khi xác minh | Approval riêng và giữ rollback window |
| Tin rằng prevent_destroy là backup | Không có bản phục hồi dữ liệu | Dùng backup và restore test |
| Gộp tạo mới, cutover và xóa cũ trong một apply | Khó dừng ở trạng thái an toàn | Chia migration thành các giai đoạn |
| Không kiểm tra KMS policy | Restore hoặc runtime access thất bại | Test quyền sử dụng key bằng đúng role |
| Dùng plan cũ sau khi state thay đổi | Hành động không còn khớp trạng thái hiện tại | Tạo plan mới và review lại |

## Danh sách kiểm tra trước khi phê duyệt replacement resource có dữ liệu

- [ ] Xác định chính xác resource và thuộc tính buộc replacement.
- [ ] Xác nhận hành động -/+ hoặc +/- trong plan.
- [ ] Xác định resource ID, endpoint và toàn bộ consumer hiện tại.
- [ ] Đánh giá tác động dữ liệu, downtime, chi phí và quota.
- [ ] Xác nhận backup/snapshot đã hoàn tất.
- [ ] Restore test đã được thực hiện và dữ liệu được kiểm tra.
- [ ] KMS key và quyền sử dụng key đã được xác minh.
- [ ] Chọn chiến lược snapshot/restore, replication hoặc logical migration.
- [ ] Xác định cách đồng bộ write phát sinh trong thời gian migration.
- [ ] Có maintenance window và cutover sequence.
- [ ] Network, TLS, IAM và readiness test cho resource mới đã đạt.
- [ ] Có tiêu chí go/no-go và người có quyền dừng.
- [ ] Có rollback hoặc forward-fix phù hợp với trạng thái dữ liệu.
- [ ] Không dùng create_before_destroy như một thay thế cho data migration.
- [ ] Database cũ được bảo vệ trong rollback window.
- [ ] Việc retire resource cũ là một quyết định và change riêng.
- [ ] Plan, test evidence, approvals và quyết định được lưu có kiểm soát.

Khi một thay đổi buộc thay thế resource có dữ liệu, plan chỉ là điểm bắt đầu của đánh giá. Nhóm cần hiểu vì sao replacement xảy ra, dữ liệu được bảo toàn và chuyển đi như thế nào, consumer được cutover ra sao và có thể phục hồi trong giới hạn RPO/RTO hay không. Chỉ khi backup, restore, data validation, network, quyền, readiness và approval đều đạt, replacement mới đủ điều kiện được triển khai.
