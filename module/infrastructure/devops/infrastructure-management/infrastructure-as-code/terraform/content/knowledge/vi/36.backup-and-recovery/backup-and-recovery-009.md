# Diễn tập phục hồi và ghi rõ giới hạn thời gian cùng dữ liệu có thể mất

## 1. Vì sao cần diễn tập phục hồi?

Backup chỉ chứng minh hệ thống đã tạo ra một bản sao tại một thời điểm. Nó chưa chứng minh tổ chức có thể khôi phục dịch vụ, đọc được dữ liệu, định tuyến người dùng tới môi trường phục hồi hoặc hoàn thành công việc trong thời gian nghiệp vụ chấp nhận.

Một kế hoạch phục hồi đáng tin cậy phải được kiểm chứng bằng diễn tập. Diễn tập giúp nhóm trả lời những câu hỏi cụ thể:

- Có thể phát hiện sự cố và quyết định chuyển sang phục hồi nhanh đến mức nào?
- Bản backup gần nhất có đầy đủ, nhất quán và có thể truy cập không?
- Hạ tầng phụ thuộc có thể được dựng lại ở vùng hoặc tài khoản khác không?
- Dữ liệu phục hồi thiếu bao nhiêu phút hoặc giờ so với thời điểm sự cố?
- Ứng dụng có khởi động, xác thực, đọc và ghi dữ liệu được không?
- DNS, certificate, secret, IAM và kết nối mạng đã sẵn sàng chưa?
- Ai có quyền quyết định failover, ai xác minh dữ liệu và ai thông báo kết quả?
- Khi nào có thể chuyển ngược về môi trường chính?

Trong module Terraform, diễn tập còn kiểm tra khả năng tái tạo hạ tầng từ HCL, module, provider lock file và các dependency đã được quản lý. Terraform có thể dựng lại resource, nhưng không tự khôi phục nội dung database, file hoặc transaction log. Hai phần phải được phối hợp trong một runbook.

## 2. Hai giới hạn quan trọng: RTO và RPO

**RTO (Recovery Time Objective)** là khoảng thời gian tối đa mục tiêu để khôi phục dịch vụ về mức hoạt động đã thống nhất sau sự cố.

**RPO (Recovery Point Objective)** là khoảng thời gian dữ liệu tối đa mà nghiệp vụ chấp nhận mất, tính từ thời điểm sự cố về điểm dữ liệu mới nhất có thể phục hồi.

| Chỉ số | Câu hỏi cần trả lời | Đơn vị thường dùng |
|---|---|---|
| RTO | Dịch vụ được phép gián đoạn tối đa bao lâu? | Phút hoặc giờ |
| RPO | Có thể mất tối đa bao nhiêu thời gian dữ liệu? | Giây, phút hoặc giờ |
| MTPD/MAO | Dịch vụ có thể ngừng tối đa bao lâu trước khi hậu quả không thể chấp nhận? | Giờ hoặc ngày |
| WRT | Sau khi dịch vụ chạy lại, cần bao lâu để xác minh và xử lý công việc tồn đọng? | Phút hoặc giờ |

MTPD (Maximum Tolerable Period of Disruption), đôi khi được gọi là MAO (Maximum Acceptable Outage), là giới hạn gián đoạn nghiệp vụ có thể chịu đựng. RTO phải nhỏ hơn giới hạn này để còn thời gian kiểm tra và xử lý tồn đọng.

WRT (Work Recovery Time) là thời gian để hoàn tất các công việc cần thiết sau khi hệ thống kỹ thuật đã hoạt động, ví dụ đối soát giao dịch hoặc nhập lại dữ liệu phát sinh thủ công. Nếu chỉ đo đến lúc máy chủ khởi động, kế hoạch có thể tuyên bố phục hồi thành công quá sớm.

## 3. RTO phải bao gồm toàn bộ chuỗi phục hồi

RTO không chỉ là thời gian tạo máy ảo hoặc restore volume. Một mốc RTO thực tế cần tính các giai đoạn từ phát hiện sự cố tới khi dịch vụ đáp ứng được tiêu chí nghiệp vụ.

Có thể chia thành:

1. Phát hiện và xác nhận sự cố.
2. Kích hoạt incident/DR plan.
3. Quyết định phục hồi hoặc failover.
4. Cấp quyền và chuẩn bị recovery environment.
5. Dựng network, compute, storage và identity.
6. Restore dữ liệu và chạy recovery procedure.
7. Khởi động ứng dụng và dependency.
8. Kiểm tra dữ liệu, bảo mật và health.
9. Chuyển traffic hoặc mở quyền truy cập.
10. Xác nhận dịch vụ đạt mức chấp nhận được.

Ví dụ mục tiêu RTO là 90 phút. Nếu phát hiện và quyết định mất 20 phút, dựng hạ tầng mất 25 phút, restore dữ liệu mất 30 phút và kiểm tra/cutover mất 25 phút thì tổng đã là 100 phút. Từng công đoạn có vẻ gần mục tiêu nhưng tổng thể vẫn không đạt.

~~~mermaid
flowchart LR
    A["Sự cố bắt đầu"] --> B["Phát hiện và quyết định"]
    B --> C["Chuẩn bị recovery environment"]
    C --> D["Dựng hạ tầng"]
    D --> E["Restore dữ liệu"]
    E --> F["Khởi động và kiểm tra"]
    F --> G["Cutover / mở dịch vụ"]
    G --> H["Xác nhận RTO"]
~~~

Hãy ghi timestamp cho từng bước trong diễn tập. Nếu một bước chạy song song, ghi rõ thời điểm bắt đầu/kết thúc và cách tính tổng thời gian để không cộng trùng hoặc bỏ sót.

## 4. Xác định RPO từ điểm dữ liệu phục hồi

RPO cần dựa trên điểm dữ liệu mới nhất mà hệ thống thực sự có thể phục hồi, không phải lịch chạy backup được cấu hình.

Ví dụ:

- Sự cố xảy ra lúc 10:37.
- Snapshot hoàn tất gần nhất lúc 10:00.
- Không có transaction log hoặc replication point nào mới hơn.
- Dữ liệu sau 10:00 không thể phục hồi.

RPO thực tế trong lần diễn tập này là 37 phút. Nếu database có transaction log cho phép phục hồi tới 10:34, RPO thực tế còn 3 phút, dù snapshot gần nhất vẫn là 10:00.

Cần ghi rõ loại recovery point:

- Snapshot block storage.
- Database full/incremental backup.
- Transaction log hoặc write-ahead log.
- Replication checkpoint.
- Object version hoặc point-in-time recovery marker.
- Bản sao dữ liệu ứng dụng đã được xác minh.

Không lấy thời điểm bắt đầu backup làm recovery point nếu bản backup chỉ có thể sử dụng sau khi hoàn tất. Cần biết backup có nhất quán, đầy đủ và restore được hay không.

## 5. Phân biệt RPO mục tiêu và RPO đo được

RPO mục tiêu là yêu cầu nghiệp vụ. RPO đo được là kết quả thực tế của một sự cố hoặc diễn tập.

| Thuật ngữ | Ý nghĩa |
|---|---|
| Target RPO | Mức mất dữ liệu tối đa được chấp nhận |
| Actual RPO | Khoảng thời gian giữa sự cố giả lập và điểm dữ liệu phục hồi mới nhất |
| Backup interval | Khoảng cách lịch giữa các lần tạo backup |
| Backup completion time | Thời điểm bản backup hoàn tất |
| Recovery point timestamp | Thời điểm dữ liệu trong bản backup đại diện |
| Replication lag | Độ trễ dữ liệu giữa nguồn và bản sao |

Backup interval 15 phút không bảo đảm actual RPO luôn dưới 15 phút. Backup có thể thất bại, bị trễ, thiếu transaction log hoặc không thể restore do key/credential. Hãy đo recovery point thực tế trong diễn tập.

## 6. Xác định RTO/RPO theo mức độ quan trọng

Không phải mọi workload cần cùng một mức phục hồi. Phân loại theo tác động nghiệp vụ và dependency.

Ví dụ minh họa:

| Nhóm dịch vụ | RTO mục tiêu | RPO mục tiêu | Chiến lược tham khảo |
|---|---:|---:|---|
| Cache có thể tái tạo | 4 giờ | 24 giờ hoặc không yêu cầu | Rebuild từ nguồn chính |
| Ứng dụng nội bộ | 4 giờ | 1 giờ | Backup định kỳ và IaC |
| API giao dịch | 1 giờ | 5 phút | Database PITR/replication và warm environment |
| Hệ thống thanh toán trọng yếu | 15 phút | 1 phút hoặc thấp hơn | Kiến trúc HA/DR chuyên biệt, replication và failover đã diễn tập |
| Archive | 24 giờ | 24 giờ | Backup dài hạn, restore theo yêu cầu |

Các giá trị chỉ là ví dụ để minh họa cách phân tầng. Owner nghiệp vụ phải xác nhận mục tiêu, ngân sách và mức mất dữ liệu có thể chấp nhận. Một RTO/RPO thấp có thể đòi hỏi kiến trúc active-active, replication đồng bộ hoặc capacity dự phòng, không thể đạt chỉ bằng cách tăng tần suất snapshot.

## 7. Chọn chiến lược phục hồi phù hợp

Các chiến lược phổ biến có chi phí và thời gian phục hồi khác nhau:

| Chiến lược | Mô tả | RTO tương đối | Chi phí tương đối |
|---|---|---|---|
| Backup and restore | Dựng hạ tầng rồi restore dữ liệu khi có sự cố | Cao hơn | Thấp hơn |
| Pilot light | Duy trì một số thành phần nền tảng tối thiểu, mở rộng khi cần | Trung bình | Trung bình |
| Warm standby | Môi trường dự phòng luôn chạy ở công suất giảm | Thấp hơn | Cao hơn |
| Multi-site/active-active | Nhiều site cùng phục vụ hoặc sẵn sàng chuyển tải | Có thể rất thấp | Cao nhất và phức tạp |

Tên gọi không bảo đảm RTO. Một warm standby có thể vẫn mất nhiều giờ nếu database restore chậm hoặc DNS/identity chưa sẵn sàng. Hãy đo toàn bộ quy trình.

Terraform phù hợp để mô tả network, compute, storage, IAM, load balancer và các dependency. Việc duy trì capacity, đồng bộ dữ liệu và chuyển traffic cần dịch vụ hoặc quy trình vận hành tương ứng.

## 8. Phân biệt các loại diễn tập

Không phải mọi diễn tập đều phải gây gián đoạn production. Chọn cấp độ theo rủi ro và mục tiêu kiểm chứng.

| Loại diễn tập | Cách thực hiện | Điều được kiểm chứng |
|---|---|---|
| Tabletop | Nhóm đi qua kịch bản và quyết định giả lập | Vai trò, liên lạc, quyết định và runbook |
| Walkthrough kỹ thuật | Thực hiện từng bước trong môi trường test | Lệnh, quyền, dependency và hướng dẫn |
| Backup restore test | Restore bản backup vào môi trường cô lập | Khả năng đọc và tính toàn vẹn dữ liệu |
| Component recovery | Phục hồi một thành phần như database hoặc volume | Thời gian và tính đúng của một lớp |
| Functional DR test | Dựng stack dự phòng và chạy smoke/integration test | Hành vi ứng dụng sau phục hồi |
| Full failover exercise | Chuyển traffic theo kế hoạch đã phê duyệt | RTO/RPO end-to-end và khả năng vận hành |
| Failback exercise | Chuyển dịch vụ trở lại môi trường chính | Đồng bộ ngược và khôi phục ownership |

Bắt đầu từ tabletop và restore test trước khi tổ chức full failover. Chỉ tăng mức độ khi đã có phạm vi, điều kiện dừng và người có quyền quyết định.

## 9. Thiết kế mục tiêu và tiêu chí đạt trước khi diễn tập

Mỗi diễn tập cần có mục tiêu kiểm chứng được. Tránh mục tiêu chung chung như “kiểm tra DR hoạt động”.

Ví dụ mục tiêu cụ thể:

- Khôi phục database tới điểm dữ liệu không cũ hơn 5 phút so với thời điểm sự cố giả lập.
- API trả lời health check và một giao dịch test trong 60 phút.
- Dữ liệu sau restore có số lượng bản ghi và checksum phù hợp.
- Recovery environment dùng đúng account, region và KMS key.
- Không có traffic production bị chuyển nhầm.
- Mọi bước có timestamp, operator và evidence.
- Có thể quay về môi trường chính mà không mất dữ liệu mới phát sinh trong thời gian DR.

Tiêu chí đạt cần có ngưỡng định lượng, nguồn đo và người xác nhận. Nếu chỉ kiểm tra VM ở trạng thái running, chưa đủ để kết luận ứng dụng đã phục hồi.

## 10. Phạm vi và điều kiện an toàn

Trước khi diễn tập, ghi rõ:

- Workload, workspace và state liên quan.
- Account, subscription, project và region được phép sử dụng.
- Network segment và endpoint test.
- Dữ liệu thật hay dữ liệu đã ẩn danh.
- Có tạo/xóa resource thật hay không.
- Có tác động traffic hoặc DNS production không.
- Kho backup và KMS key được dùng.
- Người phê duyệt và người có quyền dừng.
- Giới hạn chi phí và thời gian.
- Kế hoạch cleanup và thời điểm kết thúc.

Ưu tiên restore vào tài khoản hoặc project cô lập, subnet riêng và hostname test. Không trỏ DNS production hoặc detach volume production trong diễn tập restore thông thường.

Nếu cần full failover production, phải có change window, stakeholder approval, health criteria, abort condition và một phương án phục hồi trạng thái ban đầu.

## 11. Phân vai trong diễn tập

Một diễn tập nên có các vai trò rõ ràng:

| Vai trò | Trách nhiệm |
|---|---|
| Incident/DR commander | Kích hoạt, điều phối và quyết định chuyển giai đoạn |
| Application owner | Xác nhận chức năng và dữ liệu nghiệp vụ |
| Infrastructure owner | Dựng network, compute, storage và Terraform |
| Database owner | Chọn recovery point, restore và kiểm tra transaction |
| Security/IAM owner | Cấp quyền tạm thời, xác minh identity và audit |
| Network/DNS owner | Route, firewall, private endpoint và traffic cutover |
| Observer/scribe | Ghi timestamp, bằng chứng, quyết định và vấn đề |
| Business representative | Xác nhận mức dịch vụ chấp nhận được |

Người thực hiện không nên tự đánh giá toàn bộ kết quả mà không có người quan sát độc lập. Điều này giúp phát hiện bước bị bỏ qua hoặc thời gian bị tính thiếu.

## 12. Chuẩn bị backup có thể phục hồi

Trước khi bắt đầu diễn tập, xác minh backup:

- Job backup đã hoàn tất và không có cảnh báo.
- Recovery point timestamp đúng.
- Backup thuộc đúng workload và môi trường.
- Snapshot/database backup có consistency phù hợp.
- Encryption key còn khả dụng.
- Backup vault/account còn truy cập được.
- Retention chưa hết hạn.
- Bản sao ngoài account/region nguồn có sẵn nếu kịch bản yêu cầu.
- Restore role không phụ thuộc vào credential đã bị giả định là xâm phạm.
- Backup không bị thay đổi hoặc xóa bởi identity của workload nguồn.

Không chỉ kiểm tra trạng thái “Completed”. Cần thực sự restore một bản vào môi trường test và đọc dữ liệu.

## 13. Bảo vệ backup khỏi cùng sự cố với hệ thống nguồn

Nếu workload và backup dùng cùng account, cùng quyền quản trị và cùng key, một sự cố compromise có thể ảnh hưởng cả hai.

Cân nhắc:

- Backup account riêng.
- Cross-region hoặc cross-account copy.
- Immutable retention/vault lock nếu nền tảng hỗ trợ.
- Quyền xóa backup tách khỏi quyền deploy ứng dụng.
- MFA hoặc approval cho thao tác phá hủy backup.
- Audit độc lập.
- Credential phục hồi riêng, không dùng credential của workload bị xâm phạm.
- Kiểm tra khả năng truy cập key trong kịch bản mất account nguồn.

Diễn tập ransomware hoặc account compromise cần kiểm tra cả khả năng lấy backup sạch. Không restore dữ liệu chưa xác minh vào mạng production vì có thể đưa mã độc hoặc dữ liệu bị phá hoại trở lại.

## 14. Xác định dependency và thứ tự phục hồi

Một ứng dụng thường phụ thuộc vào nhiều lớp:

- DNS và network routing.
- IAM, service identity và secret manager.
- KMS key và certificate.
- Database và persistent storage.
- Message queue hoặc cache.
- Compute, container platform và load balancer.
- Monitoring, logging và alerting.

Thứ tự phục hồi nên theo dependency graph, không chỉ theo thứ tự file Terraform.

~~~mermaid
flowchart TD
    A["Recovery account / IAM / KMS"] --> B["Network, DNS và private endpoints"]
    B --> C["Storage và database restore"]
    C --> D["Application compute / cluster"]
    D --> E["Secrets, certificates và configuration"]
    E --> F["Health checks và integration tests"]
    F --> G["Traffic cutover"]
~~~

Một số thành phần có thể triển khai song song nếu không phụ thuộc nhau. Hãy ghi rõ điều kiện bắt đầu của mỗi bước và điều kiện hoàn thành trước khi chuyển bước tiếp theo.

## 15. Dựng lại hạ tầng bằng Terraform

Terraform giúp tái tạo hạ tầng từ code đã được kiểm soát version. Để diễn tập có thể lặp lại, cần chuẩn bị:

- Repository và commit được phê duyệt.
- Terraform CLI version.
- .terraform.lock.hcl và provider source.
- Module version hoặc immutable Git reference.
- Variable values cho recovery region/account.
- Backend và workspace/state strategy.
- Identity có quyền trong recovery environment.
- Network access tới provider API và module registry.
- Các dependency ngoài Terraform như quota, key và DNS.

Không dùng nhánh main mutable làm bằng chứng duy nhất cho cấu hình đã kiểm thử. Ghi lại commit SHA, lock file checksum và module versions trong exercise record.

## 16. Terraform không khôi phục dữ liệu ứng dụng

Terraform tạo hoặc quản lý resource, ví dụ volume, database instance, bucket, network và compute. Nó không tự khôi phục nội dung dữ liệu trừ khi resource/provider tích hợp với snapshot/backup restore và được cấu hình đúng.

Phân chia trách nhiệm:

| Lớp | Cơ chế phục hồi |
|---|---|
| Infrastructure | Terraform, image, module và provider |
| Block storage | Snapshot hoặc backup volume |
| Database | Native backup, transaction log, PITR hoặc replica |
| Object storage | Versioning, replication và retention |
| Application state | Backup/restore theo logic ứng dụng |
| Terraform state | Backend versioning/backup và quy trình state recovery |
| DNS/traffic | DNS, load balancer, routing và cutover procedure |

Một lần terraform apply thành công chỉ chứng minh Terraform hoàn thành các thao tác resource theo provider. Nó không chứng minh dữ liệu đã được restore đúng hoặc người dùng đã truy cập được dịch vụ.

## 17. Chọn state strategy cho recovery

State là dữ liệu quan trọng để Terraform biết resource address nào ánh xạ tới remote object nào.

Trong diễn tập, cần xác định:

- Dùng state hiện tại của production hay state riêng cho recovery?
- Recovery stack là bản sao độc lập hay thay thế môi trường chính?
- Có resource nào được quản lý bởi hai state không?
- Ai có quyền đọc/ghi state?
- Backend có sẵn trong recovery region/account không?
- State version nào là mốc được chấp nhận?
- Làm sao tránh apply nhầm vào production?

Với môi trường DR riêng, thường cần state riêng hoặc workspace riêng với backend key rõ ràng. Không dùng chung một state cho hai stack độc lập nếu điều đó tạo hai owner cho cùng remote resource.

Nếu mục tiêu là chuyển quyền quản lý resource hiện có, hãy dùng quy trình import/move/state operation có review và backup state trước. Không copy state production sang workspace DR rồi apply mà chưa đánh giá mapping và remote identity.

## 18. Khôi phục Terraform state khi backend gặp sự cố

State backend có thể có version history, object versioning hoặc snapshot riêng. Quy trình state recovery cần:

1. Xác định state key/workspace và thời điểm hỏng.
2. Lấy state version gần nhất đã biết là hợp lệ.
3. Tạo bản sao an toàn của state hiện tại trước khi thay đổi.
4. So sánh lineage, serial và resource mapping.
5. Xác minh remote resource thực tế.
6. Khôi phục version hoặc import resource theo runbook.
7. Chạy plan trong môi trường kiểm soát.
8. Review mọi create/update/delete/replacement bất thường.
9. Chỉ apply sau approval.

Không khôi phục state cũ một cách mù quáng nếu cloud resource đã thay đổi sau thời điểm đó. State cũ có thể khiến Terraform nghĩ resource không tồn tại hoặc có thuộc tính cũ, dẫn tới tạo trùng hay phá hủy nhầm.

Terraform state recovery là một bài toán khác với application data recovery. Ghi nhận hai RPO riêng nếu cả hai đều quan trọng.

## 19. Phục hồi theo từng giai đoạn

Một runbook recovery có thể chia thành các giai đoạn:

**Giai đoạn A — Declare**

- Xác nhận sự cố và phạm vi.
- Kích hoạt incident commander.
- Chọn recovery region/site.
- Ghi thời điểm bắt đầu RTO.
- Xác định RPO yêu cầu và recovery point khả dụng.

**Giai đoạn B — Prepare**

- Xác minh quyền, account và KMS.
- Chuẩn bị network, DNS, quota và secrets.
- Kiểm tra backup catalog và recovery point.
- Chọn commit/module/provider version.

**Giai đoạn C — Build**

- Dựng hạ tầng nền bằng Terraform.
- Kiểm tra route, firewall và private endpoint.
- Tạo storage/database target.
- Chuẩn bị compute/platform.

**Giai đoạn D — Restore**

- Restore database/volume/object data.
- Áp dụng transaction log hoặc PITR.
- Kiểm tra consistency và integrity.
- Khởi động ứng dụng theo dependency.

**Giai đoạn E — Validate and cutover**

- Chạy smoke/integration test.
- Kiểm tra security và observability.
- Xác nhận RTO/RPO.
- Chuyển traffic theo approval.
- Theo dõi error rate và dữ liệu mới.

**Giai đoạn F — Stabilize**

- Đối soát dữ liệu và giao dịch.
- Ghi nhận công việc tồn đọng.
- Giữ môi trường cũ theo rollback window.
- Lập kế hoạch failback hoặc tái đồng bộ.

## 20. Kiểm tra tính toàn vẹn dữ liệu sau restore

Kiểm tra kỹ thuật cần đi xa hơn việc database process đang chạy.

Các phép kiểm tra có thể gồm:

- Checksum hoặc hash của file mẫu.
- Số lượng record và phân vùng.
- Database integrity check.
- Transaction sequence/LSN hoặc recovery timestamp.
- Quan hệ khóa ngoại và constraint.
- Đọc/ghi một giao dịch test.
- Đối soát tổng tiền hoặc số lượng nghiệp vụ.
- Kiểm tra object metadata và version.
- Kiểm tra quyền truy cập và encryption.
- So sánh dữ liệu với nguồn độc lập nếu có.

Với dữ liệu lớn, không phải lúc nào cũng hash toàn bộ trong RTO. Có thể dùng sample, manifest, checksum theo partition và kiểm tra logic ứng dụng, nhưng phải ghi rõ phạm vi xác minh và rủi ro còn lại.

Không đánh dấu phục hồi thành công khi chỉ kiểm tra port mở hoặc health endpoint trả 200 nếu dữ liệu nghiệp vụ chưa được xác nhận.

## 21. Kiểm tra service readiness và traffic

Sau khi dữ liệu phục hồi, kiểm tra:

- Application process và dependency healthy.
- Authentication/authorization hoạt động.
- Secret và certificate còn hiệu lực.
- DNS resolve tới endpoint recovery.
- Load balancer health check đạt.
- Network policy và firewall đúng.
- Monitoring, logging và alerting nhận telemetry.
- Background worker không xử lý trùng job.
- Queue consumer không bỏ sót hoặc nhân đôi message.
- Client có thể kết nối qua đường truy cập thực tế.

Nếu dùng DNS cutover, TTL thấp trước diễn tập không bảo đảm mọi client đổi endpoint ngay lập tức. Resolver, browser, connection pool và client cache có thể giữ địa chỉ cũ. Đo thời gian propagation thực tế và có cách xác nhận traffic đang tới site nào.

## 22. Failover và failback là hai bài toán khác nhau

**Failover** chuyển dịch vụ từ môi trường chính sang môi trường phục hồi.

**Failback** chuyển dịch vụ từ môi trường phục hồi trở lại môi trường chính hoặc một môi trường mới được chọn làm primary.

Failback thường phức tạp hơn vì dữ liệu đã phát sinh ở recovery site sau khi failover. Trước khi chuyển ngược, cần:

- Xác định nguồn dữ liệu authoritative hiện tại.
- Đồng bộ các thay đổi mới.
- Dừng hoặc kiểm soát write trong cutover window.
- Xác minh replication lag bằng 0 hoặc trong ngưỡng được chấp nhận.
- Kiểm tra identity, endpoint và secret.
- Chuẩn bị rollback nếu failback thất bại.
- Xác định thời điểm đổi primary và mở ghi.

Không đơn giản attach lại volume hoặc đổi DNS về site cũ. Nếu hai site cùng nhận write, có thể tạo split-brain và dữ liệu xung đột.

## 23. Ví dụ diễn tập mất một region

Giả sử một API và database chạy ở region A. Backup database và volume được copy sang region B; Terraform có module tạo network, security, compute và load balancer ở cả hai region.

Mục tiêu minh họa:

- RTO: 90 phút.
- RPO: 10 phút.
- Recovery environment: region B.
- Dữ liệu: backup gần nhất cộng transaction log.
- Cutover: DNS hoặc global load balancer theo change procedure.

Kịch bản:

1. Observer công bố thời điểm giả lập region A mất kết nối.
2. Commander xác nhận kích hoạt DR.
3. Infrastructure owner dùng commit đã duyệt để dựng resource ở region B.
4. Database owner restore backup và replay log tới recovery point gần nhất.
5. Application owner triển khai ứng dụng và chạy test.
6. Network owner xác minh health check và chuyển traffic test.
7. Business owner xác nhận giao dịch mẫu và dữ liệu.
8. Observer ghi thời gian phục hồi và recovery point.

Kết quả phải đo, không được mặc định đạt vì các bước đã hoàn thành. Nếu restore mất 55 phút và dựng hạ tầng mất 35 phút nhưng hai bước chạy song song, tổng RTO phụ thuộc critical path cộng thời gian kiểm tra/cutover. Ghi thời gian thực tế theo timeline.

## 24. Ví dụ diễn tập lỗi xóa nhầm hoặc corruption

Kịch bản này kiểm tra khả năng chọn recovery point trước thời điểm dữ liệu bị hỏng.

Ví dụ:

- Người vận hành xóa nhầm một bảng lúc 14:20.
- Backup snapshot gần nhất lúc 14:00.
- Transaction log cho phép PITR tới 14:18.
- Mục tiêu là khôi phục dữ liệu sạch mà không ghi đè giao dịch hợp lệ phát sinh sau đó.

Quy trình:

1. Cô lập nguồn dữ liệu bị lỗi nếu cần.
2. Xác định thời điểm corruption và phạm vi ảnh hưởng.
3. Chọn recovery point ngay trước sự cố.
4. Restore vào database/volume cô lập.
5. Kiểm tra dữ liệu và trích xuất phần cần phục hồi.
6. Xác định cách merge dữ liệu hợp lệ sau recovery point.
7. Chỉ cutover sau khi owner nghiệp vụ xác nhận.

Không luôn luôn restore toàn bộ database về thời điểm trước lỗi. Với lỗi logic, có thể cần point-in-time restore sang instance mới rồi trích xuất bảng/record bị ảnh hưởng để tránh làm mất giao dịch hợp lệ khác.

## 25. Diễn tập mất credential hoặc account compromise

Kịch bản compromise kiểm tra liệu tổ chức có thể phục hồi khi credential của workload hoặc account nguồn không còn đáng tin.

Các bước cần thử trong môi trường kiểm soát:

- Thu hồi hoặc vô hiệu hóa identity bị compromise.
- Dùng recovery identity độc lập để truy cập backup vault.
- Xác minh backup không bị sửa/xóa.
- Kiểm tra KMS key và quyền decrypt.
- Dựng recovery environment bằng pipeline được bảo vệ.
- Cấp credential mới theo least privilege.
- Xoay secret và certificate có nguy cơ bị lộ.
- Kiểm tra audit trail và điều tra phạm vi ảnh hưởng.

Không dùng credential của account bị giả định là xâm phạm để chứng minh backup account độc lập. Kịch bản chỉ có giá trị nếu quyền phục hồi thật sự tách biệt.

## 26. Diễn tập Terraform và state trong kịch bản DR

Đối với hạ tầng được quản lý bằng Terraform, cần xác minh:

- Repository và commit còn truy cập được.
- Provider lock file và module versions tái tạo được.
- Backend/state có backup hoặc version history.
- Recovery workspace không trỏ nhầm production state.
- Variable và secret được cấp lại an toàn.
- Provider alias nhắm đúng account/region.
- Quota và service availability ở recovery region.
- Plan không chứa destroy ngoài dự kiến.
- Resource được import hoặc adopt có ownership rõ.

Một cách kiểm tra là dựng stack phục hồi từ state riêng trong account test, sau đó so sánh plan với expected inventory. Không dùng terraform destroy hoặc apply phá hủy trên production để giả lập mất region.

Nếu recovery stack được tạo mới, state của nó phải phản ánh resource thực tế tại recovery site. Không ép state production quản lý đồng thời hai stack độc lập.

## 27. Đo thời gian và ghi nhận evidence

Mỗi bước nên ghi:

- Step ID và tên công việc.
- Người thực hiện.
- Thời điểm bắt đầu/kết thúc.
- Hệ thống hoặc công cụ.
- Kết quả và lỗi.
- Recovery point ID/timestamp.
- Evidence link hoặc log reference.
- Quyết định và người phê duyệt.

Ví dụ bảng timeline:

| Mốc | Thời điểm | Thời lượng | Bằng chứng |
|---|---|---:|---|
| Sự cố giả lập | 09:00 | — | Exercise event |
| Kích hoạt DR | 09:08 | 8 phút | Incident record |
| Hạ tầng sẵn sàng | 09:32 | 24 phút sau quyết định | Terraform run |
| Database restore xong | 09:51 | 43 phút sau sự cố | Backup job/DB log |
| Smoke test đạt | 10:02 | 53 phút sau sự cố | Test report |
| Traffic test chuyển | 10:10 | 61 phút sau sự cố | DNS/LB evidence |
| Owner xác nhận | 10:15 | 66 phút sau sự cố | Approval record |

Trong ví dụ này, RTO được đo đến 10:15 nếu tiêu chí thành công yêu cầu owner xác nhận. Không lấy 09:51 là thời điểm phục hồi hoàn tất chỉ vì database đã restore.

## 28. Mẫu ghi kết quả diễn tập

Có thể dùng cấu trúc sau cho mỗi exercise:

~~~yaml
exercise:
  id: dr-region-a-2026-01
  service: payments-api
  scenario: primary-region-unavailable
  environment: recovery-test
  owner: platform-team

targets:
  rto: 90m
  rpo: 10m
  mtpd: 4h

observed:
  incident_start: "2026-01-15T09:00:00Z"
  service_available: "2026-01-15T10:15:00Z"
  recovery_point: "2026-01-15T08:54:00Z"
  actual_rto: 75m
  actual_rpo: 6m

result:
  service_validation: passed
  data_validation: passed
  traffic_cutover: passed
  target_rto_met: true
  target_rpo_met: true

evidence:
  terraform_run: "run-reference"
  backup_job: "backup-reference"
  test_report: "report-reference"

follow_up:
  - action: "Rút ngắn thời gian cấp quyền recovery"
    owner: "platform-team"
    due: "2026-02-15"
~~~

Đây là mẫu minh họa, không phải schema bắt buộc của Terraform hay HCP Terraform. Trong record thực tế, dùng timestamp có timezone thống nhất, ID có thể truy vết và không đưa credential hoặc secret vào evidence.

## 29. Tính RTO/RPO từ kết quả đo

Cần thống nhất cách tính trước diễn tập:

- incident_start: thời điểm sự cố bắt đầu theo kịch bản.
- service_available: thời điểm mọi tiêu chí phục vụ đã đạt.
- recovery_point: timestamp mới nhất của dữ liệu đã phục hồi và xác minh.

Khi đó:

- Actual RTO = service_available - incident_start.
- Actual RPO = incident_start - recovery_point.

Nếu service có nhiều chức năng, cần định nghĩa “available” là mức tối thiểu nào: chỉ đọc, đọc/ghi, một phần traffic hay toàn bộ nghiệp vụ. Nếu phục hồi chỉ đọc, không báo RTO full service đã đạt trừ khi yêu cầu cho phép read-only mode.

Nếu recovery point nằm sau thời điểm sự cố do clock skew hoặc replication timestamp semantics, cần điều tra thay vì ghi RPO âm. Đồng bộ thời gian và timezone là điều kiện của phép đo.

## 30. Những giới hạn thường bị bỏ sót

Kế hoạch DR có thể thất bại dù backup và Terraform code đều còn:

- Recovery region hết quota hoặc loại instance không khả dụng.
- KMS key không được copy hoặc không có quyền decrypt.
- Secret manager nằm trong region/account bị sự cố.
- DNS zone hoặc registrar không truy cập được.
- Certificate không có trong recovery environment.
- Identity provider hoặc federation dependency không hoạt động.
- Private registry/module source không thể truy cập.
- Provider API bị rate limit.
- Network route tới dependency bên ngoài chưa được dựng.
- Backup retention đã hết hoặc snapshot chưa hoàn tất.
- Restore throughput thấp hơn dự kiến.
- Dữ liệu có consistency issue.
- Người có quyền phê duyệt không sẵn sàng.
- Runbook chứa lệnh hoặc endpoint đã lỗi thời.

Diễn tập phải ghi lại những dependency này. Một hệ thống chỉ phục hồi được khi các dependency tối thiểu để vận hành cũng phục hồi được.

## 31. Điều kiện dừng và rollback trong diễn tập

Trước khi chạy, định nghĩa điều kiện dừng:

- Phát hiện traffic production bị ảnh hưởng ngoài phạm vi.
- Backup hoặc recovery point không xác minh được.
- Có nguy cơ ghi đè dữ liệu nguồn.
- Credential hoặc quyền vượt phạm vi được phê duyệt.
- Chi phí hoặc thời gian vượt giới hạn.
- Dữ liệu phục hồi không nhất quán.
- Không thể bảo đảm rollback.
- Người chỉ huy yêu cầu dừng.

Cần xác định ai có quyền dừng ngay mà không cần chờ cuộc họp. Nếu diễn tập đang tác động production, ưu tiên bảo vệ dữ liệu và tính sẵn sàng thực tế.

Sau khi dừng, ghi rõ resource nào đã tạo, dữ liệu nào đã restore, traffic đang ở đâu và bước cleanup nào an toàn. Không xóa recovery environment trước khi lưu evidence và xác nhận không còn dữ liệu cần giữ.

## 32. Tần suất diễn tập và trigger

Tần suất phụ thuộc mức quan trọng và tốc độ thay đổi kiến trúc. Một lịch tham khảo:

| Hoạt động | Nhịp tham khảo |
|---|---|
| Kiểm tra backup job và alert | Hàng ngày hoặc liên tục |
| Restore test một thành phần | Hàng tháng |
| Tabletop theo kịch bản | Mỗi quý |
| Functional DR test | Mỗi 6 tháng |
| Full failover/failback | Hàng năm hoặc theo yêu cầu nghiệp vụ |
| Kiểm tra sau thay đổi lớn | Sau đổi backend, KMS, network, database hoặc identity |

Ngoài lịch, cần diễn tập lại khi:

- Thay đổi region hoặc cloud account.
- Chuyển database engine hoặc storage class.
- Thay backup policy hoặc encryption key.
- Thay đổi network, DNS, identity hoặc secret manager.
- Thay đổi Terraform module/provider lớn.
- Có incident thật hoặc backup failure.
- Thay đổi RTO/RPO theo nghiệp vụ.

Không đợi tới lịch định kỳ nếu một dependency quan trọng vừa thay đổi.

## 33. Theo dõi tiến độ khắc phục sau diễn tập

Mỗi phát hiện cần có:

- Mô tả vấn đề và bằng chứng.
- Tác động tới RTO/RPO.
- Root cause hoặc giả thuyết cần xác minh.
- Hành động khắc phục.
- Owner.
- Deadline.
- Mức ưu tiên.
- Cách retest và tiêu chí đóng.

Ví dụ: “Restore database mất 52 phút, vượt ngân sách 35 phút” cần dẫn tới hành động cụ thể như kiểm tra throughput, backup format, parallel restore, pre-provisioned capacity hoặc chiến lược replica. Sau khi thay đổi, phải diễn tập lại để chứng minh cải thiện.

Không đóng finding chỉ vì runbook đã được cập nhật. Cần có evidence cho thấy bước đó hoạt động.

## 34. Anti-pattern thường gặp

| Anti-pattern | Rủi ro | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra backup job thành công | Không chứng minh restore được | Restore test thực tế |
| Đo RTO tới lúc VM running | Bỏ qua data, app và traffic validation | Đo tới tiêu chí dịch vụ đã thống nhất |
| Lấy backup interval làm RPO | Backup có thể trễ hoặc không restore được | Tính từ recovery point đã xác minh |
| Không ghi timestamp | Không tính được thời gian và điểm dữ liệu | Ghi timeline thống nhất |
| Dùng production credential trong kịch bản compromise | Không kiểm tra được độc lập | Recovery identity riêng |
| Dùng chung state cho primary và DR stack | Hai môi trường có thể cùng quản lý một resource | State/workspace và ownership rõ |
| Apply Terraform trước khi xác minh account | Có thể dựng nhầm môi trường | Preflight identity/account/region |
| Chỉ diễn tập tabletop | Không biết restore thực tế mất bao lâu | Kết hợp technical restore test |
| Không thử failback | Không biết cách đồng bộ dữ liệu về primary | Diễn tập failback riêng |
| Xóa môi trường test quá sớm | Mất evidence hoặc dữ liệu điều tra | Cleanup sau sign-off |
| Chỉ báo đạt/không đạt | Không thấy bottleneck | Ghi thời lượng từng bước và follow-up |

## 35. Checklist trước, trong và sau diễn tập

**Trước diễn tập**

- Owner nghiệp vụ đã xác nhận RTO, RPO và MTPD chưa?
- Kịch bản, phạm vi và tiêu chí đạt có rõ không?
- Backup/recovery point đã được xác minh chưa?
- KMS, secret, identity, DNS và quota có sẵn không?
- Terraform commit, provider lock và module version đã cố định chưa?
- State/backend recovery strategy đã được xác định chưa?
- Người chỉ huy, observer và người có quyền dừng đã được chỉ định chưa?
- Có change window, cost limit và cleanup plan không?

**Trong diễn tập**

- Đã ghi incident start và mọi timestamp chưa?
- Đúng account, region, workspace và provider alias chưa?
- Recovery environment có tách khỏi production theo kế hoạch không?
- Backup được restore từ nguồn đã xác minh chưa?
- Data integrity và application health đã được kiểm tra chưa?
- DNS/traffic chỉ chuyển sau approval chưa?
- Có ghi actual RTO/RPO và evidence không?
- Có dừng khi gặp điều kiện an toàn không?

**Sau diễn tập**

- Actual RTO có đạt target không?
- Actual RPO có đạt target không?
- RTO đã tính tới validation/cutover chưa?
- Dữ liệu và chức năng đã được owner xác nhận chưa?
- Failback và cleanup đã được kiểm soát chưa?
- Finding có owner, deadline và retest criteria không?
- Runbook, IaC và backup policy đã được cập nhật chưa?
- Có lịch diễn tập lại cho các điểm chưa đạt không?

## 36. Ghi nhớ

Diễn tập phục hồi phải chứng minh hai điều bằng số liệu: dịch vụ trở lại trong bao lâu và dữ liệu có thể mất tối đa bao nhiêu. RTO đo từ mốc sự cố đã thống nhất tới khi dịch vụ đạt tiêu chí hoạt động; RPO đo khoảng cách từ thời điểm sự cố tới recovery point mới nhất đã restore và xác minh. Đừng dùng thời gian backup schedule hoặc thời điểm VM running thay cho hai phép đo này.

Một bài diễn tập tốt bao gồm backup integrity, quyền truy cập độc lập, dựng hạ tầng bằng Terraform, restore dữ liệu, kiểm tra ứng dụng, traffic cutover và khả năng failback. Ghi timestamp, recovery point, người thực hiện, evidence và mọi giới hạn gặp phải. Terraform tái tạo resource nhưng không tự phục hồi dữ liệu nghiệp vụ; state recovery cũng khác application data recovery.

Hãy bắt đầu bằng restore test và tabletop, sau đó tăng dần tới functional DR và full failover theo mức rủi ro. Mỗi finding phải có owner, deadline và lần retest. Chỉ tuyên bố đạt khi actual RTO/RPO, tính toàn vẹn dữ liệu và tiêu chí nghiệp vụ đều được xác nhận.
