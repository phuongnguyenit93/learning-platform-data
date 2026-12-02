# Xác định dữ liệu cần sao lưu ngoài mã cấu hình Terraform

Mã Terraform mô tả hạ tầng mong muốn, nhưng không chứa toàn bộ dữ liệu được tạo ra và sử dụng bởi hệ thống. Một repository có thể tạo lại VM, network, database instance hoặc bucket, nhưng không thể tự khôi phục các bản ghi giao dịch, file người dùng, object đã tải lên, khóa mã hóa, secret runtime hay lịch sử state nếu những dữ liệu đó không được sao lưu riêng.

Khi lập kế hoạch backup cho hệ thống được quản lý bằng Terraform, cần phân biệt mã cấu hình, Terraform state, dữ liệu ứng dụng, dữ liệu lưu trữ, secrets, artifacts và metadata vận hành. Mỗi nhóm có cơ chế sao lưu, yêu cầu nhất quán, thời gian lưu giữ và quy trình phục hồi khác nhau.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, bài học này giúp xác định dữ liệu cần bảo vệ ngoài mã cấu hình Terraform, xây dựng inventory backup, chọn phương án sao lưu theo RPO/RTO và thiết kế bài kiểm tra restore có thể đo lường.

## Mục tiêu

Sau bài học, người học có thể:

- Giải thích vì sao repository Terraform không phải bản backup đầy đủ của hệ thống.
- Phân biệt source code, state, dữ liệu ứng dụng, secrets và artifacts.
- Xác định những dữ liệu cần sao lưu cho VM, database, object storage và file system.
- Giải thích vai trò và giới hạn của remote state versioning.
- Phân biệt backup state với backup dữ liệu cloud.
- Chọn snapshot, database-native backup, point-in-time recovery và object versioning phù hợp.
- Xác định RPO, RTO, retention và yêu cầu consistency.
- Bảo vệ backup bằng encryption, access control, immutability và bản sao độc lập.
- Lập thứ tự restore dựa trên dependency giữa identity, network, storage và ứng dụng.
- Kiểm thử khả năng phục hồi và ghi nhận bằng chứng restore.

## 1. Vì sao Terraform code không phải là backup?

Terraform code mô tả tài nguyên cần có. Khi chạy plan/apply, provider dùng cấu hình, state và API của nền tảng để tạo hoặc cập nhật resource. Code thường chứa loại máy, network, database engine, dung lượng storage, policy và tham số cấu hình.

Code không tự chứa dữ liệu runtime của các tài nguyên đó. Ví dụ:

- Cấu hình tạo database không chứa các hàng dữ liệu đã được ứng dụng ghi vào database.
- Cấu hình tạo object storage không chứa các object người dùng đã upload.
- Cấu hình tạo VM không chứa các file được ghi vào disk sau khi máy khởi động.
- Cấu hình tạo encryption key không thay thế bản sao an toàn của key material hoặc quy trình phục hồi key.
- Cấu hình provider không chứa mọi credential runtime cần để truy cập cloud account.

Nếu một database bị xóa, chạy lại Terraform có thể tạo database instance mới nhưng không tự đưa dữ liệu cũ trở lại. Nếu một bucket bị tạo lại, các object đã mất cũng không tự xuất hiện.

Do đó, cần xem Terraform code là một phần của khả năng tái tạo hạ tầng. Backup phải bao gồm các dữ liệu có giá trị cần tồn tại qua sự cố, kể cả khi resource được tạo lại từ đầu.

## 2. Các nhóm dữ liệu cần xem xét

Một inventory backup nên phân loại tối thiểu các nhóm sau:

| Nhóm | Ví dụ | Cơ chế bảo vệ thường dùng |
| --- | --- | --- |
| Mã cấu hình | Terraform modules, HCL, policy, pipeline definitions | Git remote, repository mirror, branch protection |
| Dependency metadata | Provider lock file, module versions, image IDs, package manifests | Version control, artifact registry, release metadata |
| Terraform state | Resource addresses, IDs, attributes và metadata state | Remote backend versioning, state snapshots, backup được mã hóa |
| Dữ liệu ứng dụng | Database records, uploaded files, object, queue data | Database backup/PITR, object versioning, storage backup |
| Persistent storage | VM data disks, file systems, persistent volumes | Snapshot, replication, file-level backup |
| Secrets và keys | Password, API token, certificates, encryption keys | Secret manager, key backup/recovery process, controlled escrow |
| Artifacts | Machine images, application packages, container images | Artifact registry replication, immutable version retention |
| Metadata vận hành | DNS records, identity mappings, configuration inventory, runbooks | Export có version, documentation repository, CMDB backup |
| Audit và recovery evidence | Backup job result, restore test, access log | Log archive, immutable audit storage |

Không phải mọi file đều cần cùng một chính sách. Hãy xác định giá trị dữ liệu, chủ sở hữu, yêu cầu pháp lý, thời gian lưu giữ và tác động nếu mất trước khi chọn cơ chế backup.

## 3. Source code và dependency metadata

Terraform code thường nằm trong Git. Để có thể tái tạo hạ tầng sau sự cố repository, cần bảo vệ:

- Repository chính và lịch sử commit.
- Branch/tag phát hành và release metadata.
- Module nội bộ hoặc source package cần thiết.
- File provider dependency lock.
- Pipeline definition và policy source.
- Image ID, artifact version và các manifest liên quan.

File `.terraform.lock.hcl` ghi nhận lựa chọn provider package và checksum để giúp các lần init dùng dependency đã được xác định. File này nên được version control cùng cấu hình. Nó không chứa Terraform state và cũng không thay thế bản sao provider binary hoặc private module artifact nếu registry gốc không còn khả dụng.

Nếu dùng private registry hoặc module source nội bộ, hãy bảo đảm registry có retention/replication phù hợp. Repository chỉ lưu tham chiếu tới module version sẽ không giúp khôi phục nếu artifact đó đã bị xóa khỏi registry.

Với image, package và container artifact, nên pin version hoặc digest thay vì phụ thuộc tag thay đổi. Backup cần bảo toàn artifact cụ thể đã được dùng trong lần triển khai quan trọng.

## 4. Terraform state là một dữ liệu cần bảo vệ riêng

Terraform state ánh xạ resource address trong cấu hình tới đối tượng thực tế do provider quản lý. State chứa các ID và thuộc tính cần thiết để Terraform refresh, lập plan và tiếp tục quản lý resource.

State có thể chứa dữ liệu nhạy cảm. Ví dụ, provider có thể lưu password, connection string, user data hoặc thuộc tính secret tùy resource và schema. Vì vậy:

- Bảo vệ state bằng encryption at rest và in transit.
- Giới hạn người và workload có quyền đọc state.
- Dùng backend hỗ trợ locking khi nhiều tiến trình cùng truy cập.
- Bật versioning hoặc cơ chế lưu phiên bản state phù hợp.
- Theo dõi thao tác đọc, ghi, xóa và phục hồi state.
- Không commit state vào Git hoặc gửi qua ticket/chat.

Remote backend có versioning giúp khôi phục một phiên bản state trước đó nếu state hiện tại bị ghi sai hoặc hỏng. Khả năng này bảo vệ metadata Terraform; nó không khôi phục database records, object hay file trên cloud.

## 5. Backup state khác backup tài nguyên cloud

Hai loại backup này giải quyết hai sự cố khác nhau:

| Backup | Bảo vệ | Không tự bảo vệ |
| --- | --- | --- |
| Terraform state backup | Quan hệ resource address, ID và metadata Terraform | Nội dung database, object, file trên disk |
| Database backup | Dữ liệu và cấu trúc database theo cơ chế DB | Terraform resource mapping |
| Disk snapshot | Block data tại thời điểm snapshot | State Terraform và secrets ngoài disk |
| Object versioning | Các phiên bản object được lưu trong bucket | Database transaction hoặc Terraform state |
| Git repository backup | Lịch sử mã cấu hình | Runtime data và credential đã bị thu hồi |

Nếu mất state nhưng cloud resources vẫn còn, cần phục hồi state hoặc import các resource hiện hữu theo quy trình kiểm soát. Không nên chạy apply ngay với state rỗng vì Terraform có thể đề xuất tạo trùng hoặc thay thế tài nguyên đang hoạt động.

Nếu mất dữ liệu cloud nhưng state vẫn còn, Terraform vẫn có thể hiển thị resource tồn tại theo metadata gần nhất; state không thể tái tạo nội dung dữ liệu đã mất. Phải phục hồi dữ liệu bằng backup của dịch vụ lưu trữ tương ứng.

## 6. Remote state versioning và state snapshots

Backend remote có thể hỗ trợ versioning, object history, snapshots hoặc cơ chế lưu bản state trước đó. Cấu hình cụ thể tùy backend:

- Object storage có thể bật versioning và lifecycle policy.
- HCP Terraform/Terraform Enterprise quản lý state versions trong workspace.
- Backend khác có thể cung cấp snapshot, history hoặc tính năng backup riêng.

Khi thiết kế, xác minh:

- Có thể xem danh sách phiên bản state và thời điểm tạo không?
- Ai được khôi phục một phiên bản cũ?
- Restore có tạo phiên bản mới hay ghi đè trực tiếp?
- Lock có được áp dụng trong quá trình thao tác không?
- Có thể lấy lại phiên bản khi backend object bị xóa nhầm không?
- Retention có giữ đủ số phiên bản theo yêu cầu không?
- Backup có nằm trong cùng account/region với backend chính không?

Không giả định mọi backend có cùng tính năng versioning. Kiểm tra tài liệu và cấu hình thực tế của backend đang sử dụng.

## 7. Xuất state để tạo bản sao bảo vệ

Terraform CLI có lệnh đọc state hiện tại:

```bash
terraform state pull
```

Lệnh này xuất nội dung state ra stdout. Có thể chuyển output tới nơi lưu trữ được bảo vệ theo quy trình của tổ chức, nhưng phải coi file kết quả là dữ liệu nhạy cảm.

Trước khi lưu bản sao thủ công:

- Xác nhận workspace/backend đúng.
- Xác nhận không có thao tác state đang chạy cạnh tranh.
- Lưu trong vùng mã hóa, giới hạn quyền và có audit.
- Đặt tên kèm workspace, backend identity và thời điểm.
- Không ghi state vào thư mục repository hoặc artifact công khai.
- Xác minh bản sao đọc được mà không hiển thị secret ra log.

Xuất state thủ công không thay thế versioning tự động của backend. Nếu dùng quy trình thủ công, cần bảo đảm tần suất, tính nhất quán, quyền truy cập và khả năng restore được kiểm thử.

## 8. Khôi phục state cần thận trọng

Khôi phục state có thể làm Terraform tin rằng một resource address đang gắn với một remote object cụ thể. Nếu chọn nhầm phiên bản state, plan có thể đề xuất tạo, xóa hoặc thay thế tài nguyên không mong muốn.

Quy trình an toàn:

1. Dừng các pipeline có thể ghi vào state bị ảnh hưởng.
2. Xác định backend, workspace và state identity chính xác.
3. Lưu một bản sao read-only của state hiện tại để phục vụ điều tra.
4. Xem lịch sử state và xác định phiên bản cuối cùng được biết là tốt.
5. Xác minh remote resources vẫn tồn tại và không có thay đổi ngoài Terraform chưa được ghi nhận.
6. Thực hiện restore theo cơ chế backend đã được phê duyệt.
7. Chạy plan để kiểm tra chênh lệch; chưa apply khi chưa review.
8. Nếu resource mapping còn thiếu hoặc sai, đánh giá import/state repair theo quy trình riêng.

Lệnh `terraform state push` có thể ghi state vào backend và có rủi ro cao nếu dùng sai file hoặc sai workspace. Chỉ dùng khi đã hiểu serial/lineage, đúng backend và có kế hoạch recovery; ưu tiên cơ chế restore version của backend nếu phù hợp. Không sửa JSON state bằng tay như cách xử lý thông thường.

## 9. Dữ liệu database

Database thường chứa dữ liệu có giá trị cao và cần chính sách backup độc lập với Terraform.

Các thành phần cần xem xét:

- Database records và transaction log.
- Schema, stored procedure, extension và migration history.
- User/role/permission metadata.
- Encryption key hoặc key reference.
- Replication topology và recovery configuration.
- Backup catalog và restore metadata.

Các phương án phổ biến:

- Full backup theo lịch.
- Incremental hoặc differential backup.
- Transaction log/WAL/binlog backup.
- Point-in-time recovery (PITR).
- Read replica hoặc cross-region replica kết hợp backup.

Replica không thay thế backup. Lệnh xóa nhầm hoặc dữ liệu hỏng có thể được replicate sang replica. Backup có retention và khả năng khôi phục về thời điểm trước sự cố mới giúp xử lý các trường hợp đó.

## 10. Application-consistent và crash-consistent backup

Snapshot ở mức block storage có thể chỉ phản ánh trạng thái tại một thời điểm của disk. Nếu ứng dụng đang ghi dữ liệu, snapshot crash-consistent có thể giống tình huống máy bị mất điện đột ngột.

Application-consistent backup phối hợp với ứng dụng/database để flush dữ liệu, hoàn tất hoặc tạm dừng ghi theo cách được hỗ trợ trước khi tạo bản sao.

Ví dụ:

- Database-native backup dùng cơ chế backup của database engine.
- PITR dựa trên full backup kết hợp transaction log.
- File system backup có thể cần freeze/quiesce file system.
- Multi-volume database có thể cần snapshot đồng bộ hoặc quy trình nhất quán giữa các volume.

Không mặc định snapshot disk đơn lẻ là bản backup nhất quán của database. Hãy xác định yêu cầu consistency với owner ứng dụng và kiểm thử restore.

## 11. Persistent disks và file systems

VM có thể chứa nhiều loại dữ liệu:

- Boot volume chứa OS và cấu hình máy.
- Data volume chứa file ứng dụng hoặc database.
- Shared file system chứa dữ liệu dùng chung.
- Persistent volume được gắn vào container hoặc cluster.
- Temporary disk/cache có thể tái tạo và không cần backup.

Phân loại từng volume theo khả năng mất dữ liệu:

| Loại dữ liệu | Chính sách thường cân nhắc |
| --- | --- |
| OS boot disk từ immutable image | Có thể tái tạo từ image; backup theo nhu cầu forensic/config |
| Database data disk | Snapshot nhất quán hoặc database-native backup/PITR |
| User uploads | File-level backup, object storage versioning hoặc replication |
| Shared file system | Snapshot định kỳ và cross-region copy |
| Cache/temp disk | Thường tái tạo, không cần backup nếu đã xác minh |

Đừng chỉ dựa vào tên volume như “data” hoặc “cache”. Hãy hỏi owner ứng dụng dữ liệu nào thực sự nằm trên volume và hậu quả khi mất.

## 12. Object storage và dữ liệu phi cấu trúc

Bucket hoặc object storage thường chứa file người dùng, log, export, artifact hoặc bản sao dữ liệu.

Các cơ chế bảo vệ có thể gồm:

- Object versioning để giữ phiên bản cũ khi object bị ghi đè hoặc xóa.
- Replication sang bucket/account/region khác.
- Object lock hoặc retention mode để chống xóa trong thời hạn quy định.
- Lifecycle policy để chuyển lớp lưu trữ hoặc hết hạn phiên bản theo lịch.
- Inventory và checksum để phát hiện thiếu/hỏng object.

Versioning trong cùng bucket giúp phục hồi một số thao tác xóa/ghi đè, nhưng không bảo vệ trước mọi tình huống như xóa toàn bộ account, mất quyền truy cập, cấu hình lifecycle sai hoặc sự cố vùng. Cần bản sao độc lập nếu yêu cầu phục hồi đòi hỏi.

Khi bật object lock/immutability, kiểm tra retention mode, legal hold và quyền xóa. Cấu hình sai có thể khiến dữ liệu không thể xóa trong thời gian dài hoặc tạo chi phí lưu trữ không mong muốn.

## 13. Persistent volumes trong môi trường container

Trong nền tảng container, image và manifest thường có thể tái tạo từ registry/Git, nhưng dữ liệu trong persistent volume cần backup riêng.

Xác định:

- Persistent volume claim và volume class.
- Storage backend thực tế.
- Snapshot capability và snapshot class.
- Namespace/workload phụ thuộc volume.
- Database hoặc file system consistency hook.
- Mapping từ volume snapshot tới quy trình restore.

Backup một PersistentVolume không tự động bảo đảm ứng dụng nhất quán. Với database trong container, cần phối hợp database-native backup hoặc quiesce trước snapshot.

Khi restore, có thể cần tạo volume mới từ snapshot, tạo PVC mới, cập nhật workload hoặc chuyển dữ liệu. Không xóa volume cũ cho tới khi dữ liệu được xác minh và owner chấp thuận.

## 14. Secrets, certificates và encryption keys

Terraform variables và state có thể chứa secret, nhưng backup secret cần được quản lý qua hệ thống chuyên dụng.

Các dữ liệu cần kiểm kê:

- Database credentials và application passwords.
- API tokens và service account credentials.
- TLS certificates và private keys.
- SSH host/user keys nếu còn cần theo chính sách.
- KMS key references, key policies và recovery metadata.
- Secret manager version và replication settings.
- Identity federation/OIDC trust configuration.

Không lưu secret plaintext trong Git hoặc backup archive không mã hóa. Ưu tiên secret manager có versioning, audit, access control và replication phù hợp.

Với encryption key, backup dữ liệu được mã hóa sẽ vô dụng nếu không còn key hoặc quyền giải mã. Recovery plan phải bao gồm khả năng truy cập key, key policy, identity và quy trình break-glass. Không xuất hoặc sao chép key material nếu dịch vụ quản lý key không cho phép; tuân theo cơ chế backup/recovery được hỗ trợ.

## 15. Machine images và application artifacts

Một hệ thống có thể phụ thuộc vào image hoặc artifact cụ thể:

- Golden machine images.
- Container images.
- Package nội bộ.
- Helm charts hoặc deployment bundle.
- Binary release và application package.
- SBOM, signature và provenance.

Registry có thể dọn artifact cũ theo retention policy. Hãy bảo đảm các version đang chạy hoặc còn cần rollback được giữ lại ở registry có khả năng phục hồi.

Nên lưu metadata đi kèm:

- Immutable digest hoặc image ID.
- Build pipeline/run ID.
- Source commit.
- Version và thời điểm phát hành.
- Signature/provenance.
- Kết quả security scan.

Tag như `latest` không đủ để xác định chính xác artifact cần phục hồi.

## 16. Metadata và tài liệu vận hành

Một số dữ liệu không phải application payload nhưng cần thiết để phục hồi hệ thống:

- DNS zone và record quan trọng.
- IP allocation, CIDR và network mapping.
- IAM role/policy mapping.
- Workspace/backend identity.
- Secret references và owner.
- Database endpoint và replication topology.
- Backup policy, retention và encryption configuration.
- Runbook, contact và escalation path.

Một phần metadata được quản lý bằng Terraform code, một phần được lưu trong cloud control plane hoặc CMDB. Hãy xác định nơi có thể tái tạo từ Git và nơi cần export/backup riêng.

Runbook cần đủ thông tin để người trực sự cố biết thứ tự phục hồi, nơi lấy backup, ai phê duyệt và cách xác minh thành công. Tài liệu không nên chứa credential hoặc secret trực tiếp.

## 17. RPO và RTO quyết định chiến lược backup

Hai chỉ số cần xác định trước khi chọn tần suất và phương án backup:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường biểu diễn bằng thời gian.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ về mức hoạt động được yêu cầu.

Ví dụ:

| Workload | RPO minh họa | RTO minh họa | Cách tiếp cận có thể phù hợp |
| --- | --- | --- | --- |
| Database giao dịch | 5 phút | 1 giờ | PITR, transaction log backup, restore rehearsal |
| File chia sẻ nội bộ | 24 giờ | 8 giờ | Snapshot hàng ngày và bản sao độc lập |
| Artifact registry | 24 giờ | 4 giờ | Replication và immutable version retention |
| Terraform state | Theo mỗi state change quan trọng | 1 giờ | Backend versioning, locking và restore runbook |
| Cache tái tạo | Có thể không yêu cầu | 2 giờ | Recreate từ source data/config |

Các con số chỉ minh họa. Owner nghiệp vụ phải xác định mức chấp nhận được dựa trên tác động gián đoạn, chi phí và yêu cầu tuân thủ.

Tần suất backup cần đáp ứng RPO. Quy trình restore, dung lượng dữ liệu, network bandwidth và dependency cần được đo để xác nhận RTO khả thi.

## 18. Retention và lịch backup

Retention xác định thời gian giữ các bản sao. Một chính sách có thể kết hợp:

- Backup ngắn hạn thường xuyên để phục hồi lỗi vận hành gần đây.
- Backup hàng ngày/tuần để xử lý sự cố kéo dài.
- Backup hàng tháng hoặc theo mốc release để đáp ứng audit.
- Retention dài hạn theo yêu cầu pháp lý hoặc hợp đồng.

Ví dụ lịch minh họa:

| Loại | Tần suất | Retention minh họa |
| --- | --- | --- |
| Database log/PITR | Liên tục hoặc theo engine | 7–35 ngày |
| Database full backup | Hàng ngày | 30 ngày |
| File system snapshot | Hàng ngày | 30–90 ngày |
| State version | Theo lần ghi backend | Theo policy backend |
| Release artifact | Theo release | Giữ các version đang được hỗ trợ |

Retention cần tính cả chi phí, số lượng bản sao, legal hold và thời gian cần giữ cho điều tra. Lifecycle policy phải được kiểm tra để không xóa bản backup duy nhất còn đáp ứng yêu cầu.

## 19. Immutability và bản sao độc lập

Backup có thể bị xóa hoặc mã hóa bởi cùng identity đã gây ra sự cố ở hệ thống chính. Vì vậy, backup quan trọng nên có ranh giới bảo vệ độc lập.

Các biện pháp:

- Immutable/WORM retention.
- Backup account hoặc project tách khỏi production.
- Cross-region hoặc cross-account copy.
- Quyền xóa tách khỏi quyền tạo backup.
- MFA hoặc approval cho thao tác xóa/retention override.
- Audit log không thể sửa bởi workload backup.

Mô hình 3-2-1 là một nguyên tắc tham khảo: có nhiều bản sao, dùng hơn một loại phương tiện/lớp lưu trữ và giữ ít nhất một bản sao ở vị trí khác. Với cloud, cần điều chỉnh theo kiến trúc và khả năng độc lập thực tế; hai bucket trong cùng account không nhất thiết là hai miền sự cố độc lập.

## 20. Encryption và quyền truy cập backup

Backup thường chứa dữ liệu nhạy cảm như database records, state, certificate hoặc file người dùng. Bảo vệ cả lúc truyền và lúc lưu.

Checklist:

- Mã hóa khi truyền bằng TLS hoặc cơ chế được dịch vụ hỗ trợ.
- Mã hóa at rest bằng key phù hợp.
- Quản lý key policy và quyền decrypt riêng.
- Hạn chế ai được list, read, restore, copy và delete backup.
- Tách quyền vận hành backup khỏi quyền xóa backup.
- Theo dõi access log và restore event.
- Không đưa backup file vào log hoặc artifact công khai.
- Kiểm tra bản sao vẫn giải mã được trong môi trường recovery.

Một backup đã mã hóa nhưng key bị xóa hoặc không còn quyền sử dụng có thể không phục hồi được. Kiểm thử phải xác minh cả dữ liệu lẫn khả năng truy cập encryption key.

## 21. Backup consistency và thứ tự snapshot

Khi nhiều thành phần phụ thuộc nhau, backup ở các thời điểm khác nhau có thể không tạo thành một bộ dữ liệu nhất quán.

Ví dụ ứng dụng gồm:

- Database lưu giao dịch.
- Object storage lưu file đính kèm.
- Queue lưu công việc chưa xử lý.
- VM chứa cấu hình ứng dụng.

Nếu database backup tại thời điểm T1 nhưng object storage chỉ có bản sao tại T0, bản restore có thể có record trỏ tới object chưa tồn tại hoặc object không còn được tham chiếu.

Để giảm rủi ro:

- Xác định consistency boundary của ứng dụng.
- Dùng application-level checkpoint hoặc quiesce nếu có.
- Ghi nhận timestamp/version của các bản backup liên quan.
- Dùng transaction ID hoặc manifest để đối chiếu.
- Thử restore cả nhóm thành phần thay vì chỉ restore từng dịch vụ riêng lẻ.

Không phải workload nào cũng cần snapshot đồng bộ toàn hệ thống. Nhưng nếu dữ liệu có quan hệ tham chiếu, cần xác định rõ cách đảm bảo tính nhất quán.

## 22. Inventory backup và ownership

Mỗi dữ liệu cần backup nên có một record inventory:

| Trường | Nội dung |
| --- | --- |
| Data set | Tên database, bucket, volume, state hoặc artifact |
| Owner | Nhóm chịu trách nhiệm dữ liệu |
| Source | Account/project, region, workspace hoặc backend |
| Classification | Public, internal, confidential hoặc restricted |
| Backup method | Snapshot, PITR, versioning, export hoặc replication |
| Frequency | Tần suất tạo backup |
| RPO/RTO | Mục tiêu phục hồi |
| Retention | Thời gian giữ |
| Encryption | Key/identity cần để giải mã |
| Restore procedure | Runbook và thứ tự phụ thuộc |
| Last restore test | Thời điểm và kết quả kiểm thử gần nhất |

Không nên chỉ có một lịch backup chung cho mọi resource. Database giao dịch, cache và Terraform state có đặc tính khác nhau và cần owner riêng.

## 23. Phân biệt backup, replication và high availability

Các khái niệm này thường bị nhầm:

- **Backup:** bản sao có thể dùng để phục hồi về một thời điểm hoặc phiên bản trước.
- **Replication:** sao chép dữ liệu sang hệ thống khác, thường nhằm tăng tính sẵn sàng hoặc giảm độ trễ.
- **High availability:** kiến trúc giảm thời gian gián đoạn khi một thành phần hỏng.

Replication có thể sao chép cả lỗi xóa hoặc dữ liệu hỏng. High availability có thể tiếp tục phục vụ nhưng không bảo vệ trước thao tác phá hủy logic. Backup có retention và point-in-time recovery giúp quay về trạng thái trước sự cố.

Một hệ thống quan trọng thường cần cả ba: HA để duy trì dịch vụ, replication để giảm thời gian chuyển đổi và backup để phục hồi dữ liệu lịch sử.

## 24. Terraform có thể quản lý backup resource, nhưng không thay thế backup service

Terraform có thể tạo:

- Backup vault hoặc backup plan.
- Snapshot schedule.
- Database backup retention configuration.
- Object versioning và lifecycle policy.
- Cross-region replication.
- IAM role cho backup service.
- KMS key policy và notification.

Nhưng việc Terraform quản lý cấu hình backup không chứng minh backup job đã chạy thành công hoặc bản sao có thể restore.

Cần theo dõi:

- Backup job status.
- Backup age và RPO compliance.
- Snapshot/object retention.
- Replication lag.
- Restore point availability.
- Restore test result.
- Key access và quyền restore.

Terraform quản lý cấu hình mong muốn của backup service; monitoring và recovery test xác nhận dữ liệu thực sự được bảo vệ.

## 25. Khôi phục theo dependency order

Khi phục hồi một hệ thống hoàn chỉnh, cần khôi phục các thành phần nền tảng trước khi ứng dụng có thể sử dụng dữ liệu.

Một thứ tự tham khảo:

1. Khôi phục quyền truy cập quản trị, identity và encryption key.
2. Khôi phục network, DNS, routing và private endpoints.
3. Khôi phục storage backend hoặc volume cần thiết.
4. Khôi phục database và dữ liệu object/file.
5. Khôi phục compute, container platform hoặc machine image.
6. Khôi phục secret references và application configuration.
7. Chạy migration hoặc reconciliation cần thiết.
8. Kiểm tra ứng dụng, dữ liệu và tích hợp phụ thuộc.
9. Chuyển traffic và giám sát sau phục hồi.

Thứ tự cụ thể phụ thuộc kiến trúc. Ví dụ, database có thể cần network và KMS key trước; workload có thể cần identity trước khi đọc secret; DNS chỉ nên chuyển traffic sau khi endpoint mới đã sẵn sàng.

## 26. Phục hồi Terraform state khi resource vẫn còn

Một tình huống thường gặp là state bị xóa hoặc backend gặp sự cố trong khi cloud resources vẫn đang hoạt động.

Quy trình:

1. Dừng pipeline apply cho workspace bị ảnh hưởng.
2. Xác định backend và workspace chính xác.
3. Tìm phiên bản state cuối cùng được biết là tốt trong backend history/backup.
4. Xác minh resource IDs và remote resources vẫn tồn tại.
5. Restore state theo quy trình backend.
6. Chạy plan để xem Terraform có nhận diện đúng các resource không.
7. Nếu mapping thiếu, đánh giá import block hoặc import command cho từng resource.
8. Review plan kỹ trước khi apply bất kỳ thay đổi nào.

Không tạo state mới rồi apply toàn bộ cấu hình trong khi resources cũ vẫn tồn tại. Điều đó có thể dẫn đến duplicate resources, xung đột tên hoặc thay đổi ngoài dự kiến.

## 27. Phục hồi dữ liệu cloud khi state còn nguyên

Nếu state còn nhưng database hoặc disk data bị mất:

1. Dừng các writer hoặc chuyển workload sang maintenance mode nếu cần.
2. Chọn recovery point đáp ứng RPO và yêu cầu consistency.
3. Restore vào resource mới hoặc vùng recovery được chỉ định nếu có thể.
4. Xác minh encryption key, network và identity.
5. Kiểm tra schema, record count, checksum và dữ liệu tham chiếu.
6. Cập nhật endpoint hoặc resource mapping theo kế hoạch cutover.
7. Chạy application-level validation.
8. Chuyển traffic sau khi owner xác nhận.

State Terraform có thể cần cập nhật nếu restore tạo resource mới với ID khác. Hãy để Terraform quản lý mapping sau khi đã xác minh dữ liệu; không coi state cũ là bằng chứng dữ liệu đã được khôi phục.

## 28. Kiểm thử restore

Backup job thành công không chứng minh dữ liệu có thể phục hồi. Một quy trình backup trưởng thành cần restore test định kỳ.

Restore test nên xác minh:

- Có thể tìm đúng recovery point.
- Identity có quyền đọc backup và decrypt key.
- Dữ liệu restore có thể mở và đọc.
- Database vượt qua integrity/application checks.
- Object/file có checksum hoặc metadata phù hợp.
- Terraform state có thể được khôi phục vào đúng workspace/backend.
- Các dependency được dựng đúng thứ tự.
- Thời gian phục hồi đạt RTO mục tiêu.
- Lượng dữ liệu mất nằm trong RPO cho phép.

Ưu tiên restore vào môi trường cô lập hoặc account recovery. Không thử restore đè lên production chỉ để kiểm tra.

## 29. Đo lường và bằng chứng

Mỗi lần backup/restore cần có bằng chứng có thể kiểm tra:

- Backup job/run ID.
- Source resource và recovery point timestamp.
- Backup size/checksum hoặc database metadata.
- Encryption key reference.
- Retention expiration.
- Destination account/region.
- Restore job ID và kết quả.
- Thời gian bắt đầu/kết thúc.
- RPO/RTO thực tế.
- Người thực hiện và người xác nhận.

Không ghi nội dung secret hoặc dữ liệu nhạy cảm vào audit record. Lưu ID và metadata đủ để truy vết tới bản backup trong hệ thống có quyền kiểm soát.

## 30. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Terraform code còn nhưng database rỗng | Code chỉ tạo database resource, không chứa records | Restore database từ backup/PITR. |
| State khôi phục được nhưng file trên volume mất | State và persistent data là hai loại backup | Restore volume/file backup riêng. |
| Backup object bị xóa cùng bucket | Không có bản sao độc lập hoặc retention/immutability | Dùng versioning, object lock và cross-account copy. |
| Snapshot database không nhất quán | Snapshot khi ứng dụng đang ghi | Dùng database-native backup hoặc quiesce/checkpoint. |
| Không giải mã được backup | Encryption key hoặc quyền decrypt bị mất | Khôi phục key access theo recovery process đã kiểm thử. |
| Restore tạo resource ID mới | Restore vào resource mới hoặc region khác | Cập nhật mapping/import có kiểm soát và review plan. |
| Replica cũng chứa dữ liệu bị xóa | Delete được replicate | Phục hồi từ backup có point-in-time retention. |
| Không đạt RTO | Dữ liệu lớn, thiếu network bandwidth hoặc dependency chưa sẵn sàng | Đo restore rehearsal, chuẩn bị capacity và thứ tự dependency. |
| Backup job xanh nhưng file không mở được | Chỉ kiểm tra job status, chưa test restore/integrity | Thêm checksum, application validation và restore test. |
| State versioning bị tắt hoặc hết retention | Backend policy chưa đáp ứng yêu cầu | Bật versioning/backup và kiểm tra lifecycle. |

## 31. Checklist xác định dữ liệu cần sao lưu

Trước khi đưa workload vào production, xác nhận:

- Repository và dependency metadata có bản sao độc lập.
- Terraform state có backend protection, versioning và access control.
- Database có backup/PITR phù hợp RPO.
- Persistent disks và file systems được phân loại theo giá trị dữ liệu.
- Object storage có versioning/replication/retention phù hợp.
- Secrets, certificates và encryption key có recovery process.
- Image và application artifacts có immutable version.
- DNS, identity và metadata vận hành có thể tái tạo hoặc phục hồi.
- Backup được mã hóa và có quyền truy cập tối thiểu.
- Có bản sao độc lập với account/region production khi cần.
- Retention đáp ứng yêu cầu nghiệp vụ và compliance.
- Có restore runbook và dependency order.
- Restore test được thực hiện định kỳ và đo RPO/RTO.
- Owner dữ liệu và người phê duyệt recovery được xác định.

## 32. Bài thực hành

Giả sử một ứng dụng gồm:

- Terraform quản lý VPC, VM, database instance, object bucket và IAM.
- Database lưu đơn hàng.
- Object bucket lưu hóa đơn PDF.
- VM có disk riêng chứa file log cần giữ trong 30 ngày.
- Secret manager lưu database password và API credentials.
- Terraform state được lưu trong remote backend.

Thiết kế inventory backup:

| Data set | Backup method | RPO mục tiêu | RTO mục tiêu | Owner |
| --- | --- | --- | --- | --- |
| Terraform state | Backend versioning và protected copy | Theo lần ghi state | 1 giờ | Platform |
| Database orders | Full backup + PITR | 5 phút | 1 giờ | Database team |
| Invoice objects | Versioning + cross-account replication | 1 giờ | 4 giờ | Application team |
| VM logs | Snapshot/file backup theo retention | 24 giờ | 8 giờ | Operations |
| Secrets | Secret manager versioning/replication | Theo rotation | 1 giờ | Security |
| Terraform repository | Git remote mirror và release tags | Theo commit | 2 giờ | Platform |

Thực hiện:

1. Xác định dữ liệu nào có thể tái tạo từ code và dữ liệu nào không.
2. Bổ sung retention và encryption cho từng data set.
3. Xác định bản sao nào phải nằm ở account hoặc region độc lập.
4. Vẽ dependency order để khôi phục ứng dụng.
5. Mô tả cách restore state nếu backend bị ghi sai nhưng cloud resources vẫn còn.
6. Mô tả cách restore database và invoice objects về một recovery point tương thích.
7. Thiết kế kiểm tra checksum, record count và application validation.
8. Đặt lịch restore rehearsal và xác định bằng chứng cần lưu.
9. Giải thích điều gì xảy ra nếu backup còn nhưng KMS key không thể truy cập.
10. Cập nhật inventory với owner, runbook và lần restore test gần nhất.

Các con số trong bảng là giả định cho bài tập. Khi triển khai thực tế, owner nghiệp vụ cần xác nhận RPO/RTO và retention theo mức độ quan trọng của dữ liệu.

## Tự kiểm tra

- Vì sao Terraform repository không phải backup của database hoặc object storage?
- Terraform state chứa những loại thông tin nào và vì sao cần bảo vệ?
- Remote state versioning khác cloud data backup như thế nào?
- Khi nào cần database-native backup hoặc PITR thay vì chỉ snapshot disk?
- Application-consistent backup khác crash-consistent backup ra sao?
- Vì sao replica không thay thế backup?
- Secrets và encryption keys cần được đưa vào recovery plan thế nào?
- RPO và RTO ảnh hưởng tần suất backup và quy trình restore ra sao?
- Vì sao cần bản sao immutable hoặc độc lập account/region?
- Thứ tự phục hồi identity, network, storage và ứng dụng nên được xác định thế nào?
- Làm thế nào phục hồi state khi cloud resources vẫn tồn tại?
- Restore test cần đo và xác minh những gì?

## Tài liệu tham khảo

- Terraform state: https://developer.hashicorp.com/terraform/language/state
- Terraform state commands: https://developer.hashicorp.com/terraform/cli/commands/state
- AWS Backup documentation: https://docs.aws.amazon.com/aws-backup/
- AWS database backup and restore: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_CommonTasks.BackupRestore.html
- AWS S3 Versioning: https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html
- NIST contingency planning guide: https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final
