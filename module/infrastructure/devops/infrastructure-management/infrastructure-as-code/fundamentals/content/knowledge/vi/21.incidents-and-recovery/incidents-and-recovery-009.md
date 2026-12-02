# Tái tạo hạ tầng không thay thế sao lưu dữ liệu ứng dụng

Infrastructure as Code (IaC) cho phép nhóm mô tả và tạo lại máy chủ, mạng, lưu trữ, quyền truy cập, dịch vụ nền tảng và các thành phần cần thiết để chạy ứng dụng. Khi một vùng triển khai gặp sự cố hoặc môi trường bị xóa nhầm, mã IaC đã được kiểm thử có thể giúp dựng lại những tài nguyên đó theo cấu hình đã khai báo.

Tuy nhiên, **tái tạo hạ tầng không đồng nghĩa với khôi phục dữ liệu ứng dụng**. Mã IaC mô tả cách tạo tài nguyên và cấu hình dịch vụ; nó không tự chứa các bản ghi giao dịch, tệp người dùng, nội dung database hoặc dữ liệu phát sinh trong quá trình vận hành. Nếu một database bị xóa, chạy lại Terraform có thể tạo database mới với cấu hình đúng nhưng không đưa dữ liệu cũ trở lại.

Để phục hồi đầy đủ, nhóm cần kết hợp mã IaC với hệ thống backup, snapshot, log giao dịch, replication và quy trình restore đã được kiểm thử. IaC giúp khôi phục nền tảng chạy ứng dụng; backup cung cấp dữ liệu cần nạp lại; runbook điều phối thứ tự và xác minh các bước để dịch vụ hoạt động trở lại.

## Phân biệt mã IaC, state và dữ liệu ứng dụng

Ba loại thông tin thường bị nhầm lẫn khi lập kế hoạch phục hồi:

| Thành phần | Chứa gì? | Giúp phục hồi điều gì? |
|---|---|---|
| Mã IaC | Khai báo resource, thuộc tính, dependency, policy và cấu hình môi trường | Tạo lại cấu trúc hạ tầng và cấu hình mong muốn |
| Terraform state | Ánh xạ địa chỉ resource với tài nguyên thực tế, định danh và thuộc tính mà provider ghi nhận | Giúp Terraform tiếp tục quản lý tài nguyên đã tạo; hỗ trợ đối chiếu và migration state |
| Dữ liệu ứng dụng | Bản ghi database, tệp, object, nội dung giao dịch, cấu hình nghiệp vụ và dữ liệu người dùng | Khôi phục nội dung mà ứng dụng cần để tiếp tục hoạt động |
| Backup catalog và metadata | Danh sách bản backup, thời điểm, retention, vị trí, encryption key và trạng thái job | Tìm đúng điểm khôi phục và xác định cách giải mã/restore dữ liệu |

Mã IaC có thể được lưu trong Git và tái tạo từ một commit. State thường được lưu trong backend riêng, có versioning hoặc backup riêng vì nó có thể chứa thông tin nhạy cảm và là cơ sở quản lý resource. Dữ liệu ứng dụng cần được bảo vệ bằng cơ chế backup phù hợp với loại dữ liệu và yêu cầu khôi phục.

Không nên coi Terraform state là bản backup của database hoặc volume. State thường lưu định danh và một số thuộc tính resource, không lưu toàn bộ nội dung dữ liệu bên trong. Ngược lại, một bản backup database cũng không chứa đầy đủ định nghĩa VPC, IAM, load balancer hoặc cấu hình máy chủ để dựng lại môi trường.

## Vì sao tái tạo hạ tầng không khôi phục dữ liệu?

IaC làm việc ở lớp quản lý tài nguyên. Ví dụ, một cấu hình có thể yêu cầu tạo một database instance với engine, kích thước, subnet, encryption và backup retention cụ thể. Khi chạy lại mã trong một môi trường trống, Terraform có thể tạo một instance mới theo những thông số đó.

Nhưng instance mới không tự có dữ liệu của instance cũ. Các bản ghi đơn hàng, tài khoản người dùng, file đính kèm hoặc log giao dịch chỉ có thể được phục hồi nếu còn bản backup, snapshot hoặc bản sao dữ liệu có thể truy cập.

Một số tình huống minh họa:

- **Máy ảo bị xóa:** IaC có thể tạo máy ảo mới, nhưng dữ liệu trên ổ đĩa cục bộ cũ không tự xuất hiện trên máy mới.
- **Database bị mất:** IaC có thể tạo database trống; cần restore snapshot hoặc backup và log giao dịch để lấy lại dữ liệu.
- **Object storage bị xóa object:** mã có thể tạo lại bucket và policy, nhưng cần versioning, backup hoặc bản sao object để phục hồi nội dung.
- **Cluster Kubernetes bị hỏng:** IaC có thể dựng lại cluster, node pool và storage class; persistent volume và dữ liệu ứng dụng cần được phục hồi theo cơ chế riêng.
- **Region gặp sự cố:** IaC có thể tạo tài nguyên ở region dự phòng, nhưng dữ liệu phải có bản sao hoặc backup khả dụng tại đó.

Ngay cả khi dữ liệu nằm trên một dịch vụ storage bền vững, vòng đời của dữ liệu vẫn phụ thuộc vào cấu hình và thao tác cụ thể. Nếu resource có chính sách xóa dữ liệu khi destroy, chạy IaC để tái tạo có thể khiến dữ liệu cũ không còn khả dụng. Cần hiểu rõ semantics của từng dịch vụ và provider trước khi thực hiện thay đổi.

## Backup, snapshot và replication khác nhau thế nào?

Các cơ chế bảo vệ dữ liệu có mục tiêu khác nhau. Chúng có thể kết hợp nhưng không nên coi là thay thế lẫn nhau.

| Cơ chế | Cách hoạt động | Điểm mạnh | Giới hạn cần hiểu |
|---|---|---|---|
| Full backup | Sao lưu toàn bộ tập dữ liệu được chọn | Điểm khôi phục độc lập, dễ hiểu | Tốn thời gian và dung lượng hơn |
| Incremental backup | Lưu phần thay đổi kể từ lần backup trước theo cơ chế của sản phẩm | Tiết kiệm dung lượng và thời gian | Restore có thể cần chuỗi backup đầy đủ |
| Differential backup | Lưu thay đổi kể từ lần full backup gần nhất | Restore thường cần full và bản differential phù hợp | Bản sao tăng dần theo thời gian đến lần full tiếp theo |
| Snapshot | Ghi nhận trạng thái dữ liệu tại một thời điểm theo cơ chế của storage/database | Tạo điểm khôi phục nhanh, thường tích hợp với dịch vụ | Có thể chỉ crash-consistent; snapshot cùng vùng không bảo vệ trước mất vùng |
| Replication | Sao chép dữ liệu sang hệ thống hoặc vùng khác | Giảm độ trễ phục hồi, hỗ trợ tính sẵn sàng | Có thể sao chép cả xóa nhầm, mã hóa dữ liệu hoặc corruption |
| Transaction log/WAL | Lưu chuỗi thay đổi phát sinh giữa các điểm backup | Hỗ trợ khôi phục tới thời điểm gần hoặc chính xác hơn | Cần chuỗi log liên tục và quy trình replay hợp lệ |

Replication giúp duy trì bản sao gần thời gian thực nhưng không nhất thiết là backup. Nếu một ứng dụng xóa nhầm hàng loạt bản ghi, thay đổi có thể được replicate sang bản sao ngay lập tức. Backup có retention và khả năng khôi phục về thời điểm trước sự cố mới giúp quay lại trạng thái an toàn.

Snapshot cũng cần được đánh giá theo phạm vi và tính nhất quán. Một snapshot volume có thể ghi lại trạng thái block tại một thời điểm nhưng không bảo đảm ứng dụng đã flush dữ liệu hoặc database đã hoàn tất giao dịch. Với workload có yêu cầu nhất quán cao, cần dùng cơ chế application-consistent backup hoặc phối hợp với database để tạo điểm backup hợp lệ.

## Tính nhất quán của bản backup

Một bản backup chỉ hữu ích khi dữ liệu có thể được phục hồi về trạng thái hợp lệ. Các khái niệm sau giúp đánh giá chất lượng bản sao:

- **Crash-consistent:** dữ liệu tương tự trạng thái sau khi hệ thống dừng đột ngột. Filesystem hoặc ứng dụng có thể cần replay journal/log khi khởi động.
- **Application-consistent:** ứng dụng được đưa về trạng thái phù hợp để backup, chẳng hạn flush dữ liệu, tạm dừng ghi hoặc dùng cơ chế backup native.
- **Database-consistent:** backup tuân theo cơ chế nhất quán của database, có thể kết hợp full backup, snapshot và transaction log/WAL.
- **Point-in-time recovery (PITR):** khôi phục dữ liệu tới một thời điểm trong khoảng lưu giữ, thường cần full backup cùng chuỗi log liên tục.

Với database giao dịch, chỉ sao chép file dữ liệu khi database đang hoạt động có thể tạo ra bản sao không nhất quán. Hãy dùng công cụ backup native hoặc dịch vụ managed backup được hỗ trợ, kiểm tra tính toàn vẹn và thực hiện restore thử.

Đối với ứng dụng phân tán, cần xác định ranh giới nhất quán giữa nhiều nguồn dữ liệu. Nếu database và object storage được backup ở các thời điểm khác nhau, sau khi restore có thể tồn tại bản ghi trỏ tới file không còn hoặc file không có bản ghi tương ứng. Runbook cần quy định cách tạo checkpoint phối hợp hoặc cách reconcile sau phục hồi.

## RPO và RTO: đặt mục tiêu phục hồi có thể đo lường

Backup và disaster recovery cần gắn với yêu cầu nghiệp vụ. Hai chỉ số cơ bản là RPO và RTO:

- **Recovery Point Objective (RPO):** lượng dữ liệu tối đa tổ chức chấp nhận mất, thường được diễn đạt bằng khoảng thời gian. RPO 15 phút nghĩa là trong tình huống xấu nhất, tổ chức chấp nhận mất tối đa khoảng 15 phút dữ liệu theo mục tiêu đã định.
- **Recovery Time Objective (RTO):** thời gian tối đa mục tiêu để khôi phục dịch vụ về mức hoạt động được chấp nhận sau sự cố.

Ví dụ, một hệ thống đơn hàng có RPO 5 phút và RTO 1 giờ. Để đạt RPO, có thể cần backup thường xuyên, transaction log shipping hoặc replication phù hợp. Để đạt RTO, nhóm cần chuẩn bị hạ tầng dự phòng, automation, runbook và quy trình restore có thời gian đo được.

RPO/RTO phải được xác định theo từng dịch vụ hoặc loại dữ liệu. Một hệ thống báo cáo nội bộ có thể chấp nhận RPO 24 giờ và RTO 1 ngày; một hệ thống thanh toán có thể cần mục tiêu chặt hơn nhiều. Không nên đặt mục tiêu thấp hơn khả năng kỹ thuật hoặc ngân sách mà chưa thử nghiệm.

RTO thực tế bao gồm nhiều công đoạn:

1. Phát hiện và tuyên bố sự cố.
2. Xác định phạm vi và chọn môi trường phục hồi.
3. Dựng mạng, IAM, compute, storage và dịch vụ nền tảng.
4. Khôi phục database, file hoặc object.
5. Khởi động ứng dụng và chạy kiểm tra tính toàn vẹn.
6. Chuyển DNS, load balancer hoặc traffic sang môi trường phục hồi.
7. Xác minh hoạt động và theo dõi sau chuyển đổi.

Thời gian tạo máy bằng IaC chỉ là một phần của RTO. Nếu restore database mất ba giờ trong khi mục tiêu RTO là một giờ, việc dựng hạ tầng trong mười phút không giúp đạt mục tiêu tổng thể.

## Dùng IaC để quản lý hạ tầng backup

IaC có thể tạo và duy trì các thành phần hỗ trợ backup, ví dụ:

- Backup vault, repository hoặc storage account.
- Backup plan, lịch chạy, retention và lifecycle policy.
- Snapshot policy cho volume hoặc database.
- Quyền của backup service, role và policy truy cập.
- Mã hóa, KMS key, key policy và audit logging.
- Cross-account hoặc cross-region copy configuration.
- Network endpoint, private connectivity và monitoring cho backup service.
- Alert khi backup job thất bại hoặc dung lượng/retention bất thường.

Như vậy, IaC giúp cấu hình backup nhất quán và review được thay đổi chính sách. Nhưng mã khai báo một backup plan không chứng minh backup job đã chạy thành công, dữ liệu đã được ghi đầy đủ hoặc bản backup có thể restore. Cần theo dõi kết quả thực thi của dịch vụ backup và kiểm thử restore độc lập.

Ví dụ Terraform rút gọn cho một database managed:

```hcl
resource "aws_db_instance" "orders" {
  identifier              = "orders-production"
  engine                  = "postgres"
  instance_class          = "db.t4g.medium"
  allocated_storage       = 100
  storage_encrypted       = true
  backup_retention_period = 14
  deletion_protection     = true
  skip_final_snapshot     = false
  copy_tags_to_snapshot   = true
}
```

Ví dụ minh họa một số thuộc tính liên quan bảo vệ database; cấu hình thực tế cần thêm network, credential, maintenance window, parameter group, KMS key, snapshot identifier phù hợp và các thuộc tính bắt buộc của provider/engine. `backup_retention_period` yêu cầu dịch vụ giữ automated backups trong khoảng thời gian được cấu hình. `deletion_protection` giúp ngăn xóa database qua một số thao tác API, nhưng không thay thế backup. `skip_final_snapshot = false` yêu cầu xử lý final snapshot khi xóa theo quy tắc provider; cần cung cấp identifier hợp lệ theo điều kiện của dịch vụ.

Ngay cả khi Terraform tạo đúng database và backup retention, nhóm vẫn cần kiểm tra job backup, thời điểm bản backup sẵn sàng, quyền đọc snapshot và khả năng restore sang một instance mới.

## Bảo vệ backup khỏi sự cố và tấn công

Backup có thể trở thành mục tiêu của ransomware, xóa nhầm hoặc chiếm quyền quản trị. Nếu cùng một danh tính có thể xóa cả workload và mọi bản backup, một sự cố tài khoản có thể phá hủy cả hệ thống lẫn khả năng phục hồi.

Các biện pháp thường dùng:

- **Tách quyền:** danh tính workload không có quyền xóa backup; thao tác xóa hoặc thay đổi retention cần quyền riêng.
- **Immutable/WORM:** dùng cơ chế khóa bản backup hoặc object retention để ngăn sửa/xóa trong thời hạn bảo vệ.
- **Tách account/project:** lưu bản sao ở tài khoản hoặc ranh giới quản trị khác với workload chính.
- **Cross-region copy:** sao chép bản backup sang vùng khác để giảm rủi ro mất vùng; cần kiểm tra latency và chi phí.
- **Encryption:** mã hóa dữ liệu khi lưu và khi truyền, quản lý key policy và quyền giải mã.
- **Versioning và retention:** giữ nhiều điểm khôi phục, tránh chỉ có một bản mới nhất.
- **Audit log:** ghi nhận ai tạo, đọc, copy, xóa hoặc thay đổi policy backup.
- **Network isolation:** giới hạn đường truy cập backup repository và endpoint quản trị.
- **Kiểm thử phục hồi:** xác minh bản backup có thể đọc, giải mã và restore.

Mã hóa chỉ hữu ích nếu key vẫn còn và có thể truy cập khi khôi phục. Nếu KMS key bị xóa hoặc key policy không cho phép recovery role giải mã, backup có thể tồn tại nhưng không sử dụng được. Runbook cần mô tả cách bảo vệ key, quyền break-glass và thứ tự khôi phục dịch vụ mã hóa.

## Phân biệt backup dữ liệu với backup Terraform state

State cũng cần được bảo vệ, nhưng mục tiêu của nó khác với backup ứng dụng.

State có thể cần:

- Remote backend với access control và encryption.
- Versioning hoặc backup tự động để khôi phục phiên bản state trước.
- State locking để ngăn nhiều tiến trình ghi đồng thời.
- Quy trình sao lưu trước migration hoặc thao tác state nhạy cảm.
- Hạn chế quyền đọc vì state có thể chứa dữ liệu nhạy cảm.
- Quy trình phục hồi hoặc import resource khi state bị mất hay hỏng.

Nếu state bị mất nhưng hạ tầng vẫn tồn tại, nhóm có thể phải khôi phục bản state phù hợp hoặc import các resource hiện có vào state mới. Không nên chạy apply từ một state trống mà chưa xác định resource nào đang tồn tại, vì công cụ có thể đề xuất tạo trùng hoặc thao tác sai lên tài nguyên.

Khôi phục state không phục hồi nội dung database, file hoặc object. Khôi phục database backup cũng không tự khôi phục state Terraform. Runbook cần coi đây là hai luồng riêng, có thể phối hợp trong cùng một kế hoạch phục hồi.

## Thứ tự phục hồi: dựng hạ tầng rồi nạp dữ liệu

Thứ tự phục hồi phụ thuộc kiến trúc và dependency. Một trình tự tham khảo:

```mermaid
flowchart TD
    A[Tuyên bố sự cố và chọn điểm phục hồi] --> B[Khôi phục danh tính, quyền và key]
    B --> C[Dựng network, DNS và security boundary]
    C --> D[Dựng storage, database và backup target]
    D --> E[Khôi phục dữ liệu từ snapshot/backup/log]
    E --> F[Dựng compute, cluster và runtime]
    F --> G[Triển khai ứng dụng và cấu hình]
    G --> H[Kiểm tra tính toàn vẹn và health check]
    H --> I[Chuyển traffic và theo dõi]
```

Thứ tự thực tế có thể khác. Ví dụ, database có thể cần được tạo trước application cluster; KMS key và secret manager cần sẵn sàng trước khi restore dữ liệu mã hóa; private DNS và network route phải hoạt động trước khi workload kết nối database.

Các bước phục hồi nên có dependency rõ ràng và được thử nghiệm. Không nên bắt đầu bằng việc chạy toàn bộ mã IaC một cách mù quáng trên tài khoản mới. Hãy xác minh đúng account, region, backend, biến, quota và các tài nguyên nền tảng cần có.

### Các bước trong runbook phục hồi

1. **Tuyên bố sự cố:** xác định incident commander, phạm vi, mức độ và kênh liên lạc.
2. **Chọn recovery point:** chọn snapshot/backup phù hợp với RPO, kiểm tra timestamp, trạng thái và tính toàn vẹn.
3. **Chuẩn bị recovery environment:** xác nhận account/project, region, quota, mạng, danh tính và quyền.
4. **Khôi phục control plane:** bảo đảm backend Terraform, state backup, KMS key, secret manager và registry/module source sẵn sàng.
5. **Tái tạo hạ tầng:** chạy IaC từ commit đã phê duyệt, review plan và apply theo thứ tự dependency.
6. **Khôi phục dữ liệu:** restore database, volume, object và transaction log theo hướng dẫn của dịch vụ.
7. **Triển khai ứng dụng:** cài runtime, image, cấu hình, service account và endpoint.
8. **Kiểm tra:** xác minh schema, số lượng bản ghi, checksum, quyền truy cập, health check và các luồng nghiệp vụ quan trọng.
9. **Chuyển traffic:** cập nhật DNS, routing hoặc load balancer khi recovery environment đã sẵn sàng.
10. **Theo dõi và đóng sự cố:** giám sát lỗi, latency, dữ liệu phát sinh, ghi lại thời gian và quyết định phục hồi.

Không nên chuyển traffic chỉ vì máy chủ và database đã khởi động. Cần xác minh dữ liệu nhất quán, quyền truy cập đúng, background job không chạy trùng và ứng dụng có thể xử lý giao dịch an toàn.

## Lựa chọn chiến lược Disaster Recovery

Chiến lược phục hồi phụ thuộc vào RTO, RPO, chi phí và độ phức tạp vận hành.

| Chiến lược | Mô tả | Đặc điểm |
|---|---|---|
| Backup and restore | Khi sự cố xảy ra, dựng hạ tầng và restore dữ liệu từ backup | Chi phí thường thấp hơn, RTO có thể dài hơn |
| Pilot light | Duy trì một số thành phần nền tảng tối thiểu ở vùng dự phòng; mở rộng khi cần | Giảm thời gian bootstrap nhưng vẫn cần scale và restore |
| Warm standby | Môi trường dự phòng chạy ở quy mô nhỏ hoặc gần sẵn sàng | RTO thấp hơn nhưng tốn chi phí duy trì |
| Multi-site/active-active | Nhiều site cùng phục vụ hoặc có khả năng tiếp nhận tải | Có thể đạt RTO thấp, nhưng phức tạp về dữ liệu, đồng bộ và vận hành |

IaC hỗ trợ cả bốn chiến lược bằng cách mô tả tài nguyên và cấu hình. Nó không tự quyết định chiến lược dữ liệu, không bảo đảm replication nhất quán và không thay thế việc thử chuyển đổi hoặc failback.

### Failover và failback

Failover là chuyển dịch vụ sang môi trường dự phòng khi môi trường chính không còn đáp ứng. Failback là đưa dịch vụ trở lại môi trường chính hoặc một môi trường chuẩn sau khi đã phục hồi.

Failback có thể khó hơn failover vì dữ liệu đã tiếp tục phát sinh ở site dự phòng. Cần xác định cách đồng bộ dữ liệu ngược, thời điểm đóng ghi, xử lý xung đột và điều kiện chuyển traffic trở lại. Không nên chỉ chạy lại IaC ở site chính rồi bật traffic mà chưa xử lý dữ liệu phát sinh trong thời gian DR.

## Kiểm thử phục hồi là điều bắt buộc

Một job backup thành công chỉ chứng minh dữ liệu đã được ghi theo cơ chế của dịch vụ. Nó không chứng minh nhóm có thể phục hồi trong RTO, bản backup giải mã được hoặc ứng dụng hoạt động đúng sau restore.

Các loại kiểm thử:

- **Backup verification:** kiểm tra job thành công, kích thước, checksum, catalog và retention.
- **Restore test:** phục hồi một bản backup vào môi trường cô lập và xác minh dữ liệu.
- **Application recovery test:** khởi động ứng dụng với dữ liệu đã restore và chạy các giao dịch/luồng nghiệp vụ mẫu.
- **Infrastructure recreation test:** dựng lại môi trường bằng IaC từ repository và dependency đã khóa.
- **Disaster recovery exercise:** diễn tập quy trình chuyển vùng, quyền, DNS, dữ liệu, truyền thông và failback.
- **Tabletop exercise:** mô phỏng quyết định, vai trò và thứ tự hành động khi chưa thực hiện thao tác phá hủy hoặc chuyển traffic thật.

Trong mỗi lần thử, ghi lại:

- Backup point được chọn và tuổi dữ liệu.
- Thời gian dựng hạ tầng.
- Thời gian restore dữ liệu và xác minh.
- Thời gian tới khi ứng dụng phục vụ lại.
- Số lượng hoặc tỷ lệ dữ liệu thiếu, checksum/schema validation.
- Lỗi về quyền, key, network, dependency hoặc capacity.
- Những bước runbook không rõ hoặc cần thao tác thủ công.

Nếu restore test không đạt, không nên coi backup là phương án phục hồi đã được xác minh. Cần sửa quy trình và thử lại tới khi đạt mục tiêu.

## Bảo vệ môi trường phục hồi khỏi tái nhiễm hoặc hư hỏng

Khi sự cố là ransomware, chiếm quyền hoặc xâm nhập, không nên phục hồi ngay vào môi trường chưa được làm sạch. Nếu attacker vẫn giữ quyền truy cập, họ có thể xóa backup, mã hóa lại dữ liệu hoặc sửa cấu hình vừa dựng.

Trước khi restore:

- Xác định phạm vi xâm nhập và danh tính có thể bị lộ.
- Thu hồi hoặc xoay vòng credential, token và key bị ảnh hưởng.
- Tạo recovery account/role từ control plane đáng tin cậy.
- Kiểm tra IaC repository, module và pipeline có bị sửa độc hại không.
- Chọn backup trước thời điểm xâm nhập nếu có thể xác định.
- Quét dữ liệu, image và artifact trước khi đưa vào production.
- Cô lập recovery environment cho tới khi xác minh đủ an toàn.

Mã IaC cũng cần được bảo vệ như một phần của recovery chain. Nếu repository hoặc pipeline bị xâm nhập, chạy lại mã độc có thể tái tạo cấu hình nguy hiểm hoặc cấp quyền cho attacker.

## Ví dụ: khôi phục ứng dụng đơn hàng sau khi mất database

Một ứng dụng đơn hàng chạy trên cloud gồm VPC, private subnet, load balancer, compute service, database PostgreSQL và object storage chứa hóa đơn. IaC quản lý VPC, subnet, IAM, compute, database instance, bucket và monitoring. Dịch vụ database thực hiện automated backup và lưu transaction log; object storage có versioning và bản sao backup riêng.

Sau khi database production bị xóa nhầm, quy trình phục hồi có thể là:

1. Incident commander xác nhận sự cố, ngăn các pipeline hoặc thao tác tiếp tục xóa tài nguyên và xác định thời điểm cuối cùng dữ liệu còn hợp lệ.
2. Nhóm database chọn snapshot và transaction log phù hợp để đáp ứng RPO.
3. Nhóm platform xác nhận recovery account/region, KMS key, IAM, backend Terraform và state backup.
4. IaC dựng lại network, security group, private endpoint, database instance và compute cần thiết trong recovery environment.
5. Nhóm database restore snapshot rồi replay transaction log tới recovery point đã chọn.
6. Nhóm ứng dụng xác minh schema, số lượng đơn hàng, tính nhất quán giữa đơn hàng và hóa đơn trong object storage.
7. Pipeline triển khai ứng dụng và cấu hình runtime; secret được cấp qua secret manager.
8. Chạy health check, kiểm tra quyền, đọc/ghi thử trong môi trường kiểm soát và xác nhận background jobs không tạo giao dịch trùng.
9. Khi service owner chấp thuận, chuyển traffic qua load balancer/DNS và theo dõi lỗi.
10. Ghi lại RPO/RTO thực tế, dữ liệu bị mất nếu có và hành động cải thiện backup/restore.

Trong tình huống này, IaC giúp dựng lại network, compute, database và quyền truy cập. Snapshot và transaction log mới cung cấp nội dung đơn hàng. Bản backup object storage cung cấp hóa đơn. Terraform state giúp tiếp tục quản lý các resource được dựng lại, nhưng không chứa dữ liệu đơn hàng hoặc file hóa đơn.

## Những lỗi thường gặp

- **Cho rằng chạy lại Terraform sẽ khôi phục dữ liệu:** Terraform tạo resource theo cấu hình, thường là resource mới hoặc trống. Phải có backup dữ liệu riêng.
- **Coi Terraform state là database backup:** state lưu metadata và mapping resource, không lưu toàn bộ nội dung ứng dụng. Bảo vệ state theo mục tiêu riêng.
- **Coi replication là backup:** xóa nhầm hoặc corruption có thể được replicate. Giữ backup có version và retention độc lập.
- **Chỉ kiểm tra backup job thành công:** job có thể tạo bản sao không nhất quán hoặc không thể giải mã. Thực hiện restore test.
- **Không xác định RPO/RTO:** tần suất backup và chiến lược DR không gắn với yêu cầu nghiệp vụ. Xác định mục tiêu theo dịch vụ/dữ liệu.
- **Không bảo vệ encryption key:** backup tồn tại nhưng không thể giải mã khi key mất hoặc quyền bị thu hồi. Bảo vệ key và kiểm tra recovery identity.
- **Để workload có quyền xóa backup:** một tài khoản bị xâm nhập có thể phá hủy cả nguồn dữ liệu và bản sao. Tách quyền và dùng immutable retention.
- **Chỉ có backup cùng region:** sự cố vùng có thể làm mất cả workload và bản sao. Cân nhắc copy sang account/region khác.
- **Restore dữ liệu nhưng không kiểm tra tính nhất quán ứng dụng:** database và object storage có thể lệch thời điểm. Dùng checkpoint và kiểm tra nghiệp vụ.
- **Chỉ diễn tập trên môi trường đã chạy sẵn:** không kiểm chứng khả năng dựng lại từ đầu. Thử clean-room recovery bằng IaC.
- **Chuyển traffic quá sớm:** ứng dụng có thể chưa sẵn sàng hoặc background jobs chạy trùng. Xác minh trước khi cutover.
- **Không thử failback:** đưa dịch vụ về site chính có thể gây xung đột dữ liệu mới. Thiết kế và diễn tập đồng bộ ngược.
- **Không cập nhật runbook sau diễn tập:** lỗi đã phát hiện sẽ lặp lại. Ghi nhận kết quả và sửa tài liệu/quyền/dependency.

## Checklist phục hồi hạ tầng và dữ liệu

Trước khi tuyên bố một dịch vụ có thể phục hồi, hãy xác nhận:

**Mã và hạ tầng**

- Mã IaC, module, provider và phiên bản toolchain được lưu trong repository tin cậy.
- Có thể dựng lại network, IAM, compute, storage, database và dịch vụ nền tảng theo thứ tự dependency.
- Backend Terraform và state có backup, quyền phục hồi và quy trình import/migration rõ ràng.
- Recovery account, region, quota, DNS, network và secret manager sẵn sàng.

**Dữ liệu và backup**

- Mỗi loại dữ liệu có cơ chế backup phù hợp và retention được xác định.
- RPO/RTO đã được owner nghiệp vụ phê duyệt.
- Snapshot, backup, log và bản sao cross-region được kiểm tra trạng thái.
- Backup được mã hóa, immutable hoặc tách quyền khi cần.
- KMS key và quyền giải mã có thể sử dụng trong recovery environment.
- Có quy trình point-in-time restore và kiểm tra tính nhất quán.

**Diễn tập và vận hành**

- Restore test được thực hiện định kỳ và có bằng chứng.
- Có runbook, incident roles, liên hệ và điều kiện kích hoạt.
- Đã đo thời gian dựng hạ tầng, restore dữ liệu và chuyển traffic.
- Có kiểm tra nghiệp vụ, checksum, schema, health check và monitoring.
- Có quy trình failover, failback và xử lý dữ liệu phát sinh trong thời gian DR.
- Các phát hiện từ diễn tập được giao owner và theo dõi tới khi khắc phục.

## Kết luận

IaC và backup giải quyết hai phần khác nhau của khả năng phục hồi. IaC giúp tái tạo cấu trúc hạ tầng và cấu hình mong muốn; backup, snapshot, transaction log và replication cung cấp những cơ chế bảo vệ và khôi phục dữ liệu ứng dụng. Terraform state lại là một loại dữ liệu quản lý riêng, cần được bảo vệ để tiếp tục kiểm soát resource.

Một kế hoạch phục hồi đáng tin cậy phải kết hợp mã đã kiểm soát phiên bản, backend/state có thể phục hồi, backup dữ liệu nhất quán, encryption key còn sử dụng được, quyền truy cập phù hợp và runbook theo thứ tự dependency. Chỉ khi nhóm thường xuyên thử dựng hạ tầng từ đầu, restore dữ liệu, xác minh ứng dụng và đo RPO/RTO thực tế, tổ chức mới có bằng chứng rằng môi trường có thể được phục hồi khi sự cố xảy ra.
