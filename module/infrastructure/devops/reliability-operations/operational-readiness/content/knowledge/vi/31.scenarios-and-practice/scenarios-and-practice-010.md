# Khôi phục bản sao lưu và đối chiếu kết quả với RTO, RPO

Khôi phục bản sao lưu là khả năng đưa dữ liệu và dịch vụ trở lại trạng thái có thể sử dụng sau khi dữ liệu bị mất, hỏng, xóa nhầm, mã hóa trái phép hoặc hệ thống lưu trữ gặp sự cố. Một job backup báo thành công chưa chứng minh tổ chức có thể phục hồi. Chỉ một lần restore có kiểm soát, kiểm tra được tính toàn vẹn của dữ liệu và đo được thời gian phục hồi mới cung cấp bằng chứng thực tế.

RTO (Recovery Time Objective) là khoảng thời gian gián đoạn tối đa mà tổ chức đặt mục tiêu chịu được trước khi dịch vụ hoặc capability được phục hồi đến mức chấp nhận được. RPO (Recovery Point Objective) là mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu có thể bị mất khi khôi phục về một recovery point. Hai mục tiêu này xuất phát từ phân tích tác động nghiệp vụ và cần được đo bằng các mốc thời gian, phạm vi dịch vụ và tiêu chí phục hồi rõ ràng.

Bài thực hành này hướng dẫn lập kịch bản, chuẩn bị backup, thực hiện restore trong môi trường kiểm soát, xác minh dữ liệu và tính RTO/RPO thực tế. Nội dung thuộc module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS: đánh giá khả năng vận hành trước production, bao gồm ownership, SLI/SLO, capacity, alerting, runbook và incident response. SERVICE_NAME_DESCRIBE nhấn mạnh Operational Readiness Review (ORR) dựa trên bằng chứng để quyết định triển khai và bàn giao an toàn. Vì vậy, kết quả restore cần gắn với dịch vụ, dữ liệu, môi trường, release, người thực hiện và quyết định readiness.

## Phân biệt RTO, RPO và các mốc phục hồi

RTO và RPO trả lời hai câu hỏi khác nhau:

- RTO: dịch vụ có thể ngừng bao lâu trước khi vượt mức gián đoạn chấp nhận được?
- RPO: dữ liệu có thể mất tối đa bao nhiêu trước khi vượt mức tổ chức chấp nhận?

RTO liên quan đến thời gian khôi phục capability. RPO liên quan đến điểm dữ liệu có thể phục hồi. Một hệ thống có thể khôi phục nhanh nhưng mất nhiều dữ liệu; ngược lại, hệ thống có thể giữ được dữ liệu gần thời điểm sự cố nhưng cần nhiều giờ để dựng lại dịch vụ.

### RTO

RTO cần gắn với capability tối thiểu mà business cần khôi phục. Với một số dịch vụ, capability có thể là đọc dữ liệu; với dịch vụ khác, cần cả ghi giao dịch, xác nhận thanh toán, xử lý queue và đồng bộ với hệ thống downstream.

Để đo nhất quán, tổ chức phải xác định:
- Mốc bắt đầu: thời điểm capability bị gián đoạn theo định nghĩa trong BIA/continuity plan.
- Mốc kết thúc: thời điểm capability được phục hồi và xác minh đạt tiêu chí đã thống nhất.
- Phạm vi: toàn dịch vụ, một region, một tenant, một business journey hay một capability.
- Trạng thái được coi là phục hồi: degraded mode có chấp nhận được hay phải trở lại hoạt động đầy đủ.
- Các khoảng thời gian loại trừ, nếu policy/hợp đồng cho phép, và người phê duyệt cách tính.

Không mặc định bắt đầu đồng hồ tại thời điểm incident được khai báo. Nếu outage bắt đầu lúc 10:00 nhưng được phát hiện lúc 10:07, cần giữ cả hai mốc. Khi BIA định nghĩa RTO từ lúc impact bắt đầu, thời gian phát hiện phải nằm trong RTO. Nếu tổ chức có cách đo khác theo hợp đồng, ghi riêng và không trộn lẫn.

RTO thực tế không chỉ là thời gian database restore. Nó có thể bao gồm:

1. Phát hiện và xác nhận sự cố.
2. Kích hoạt incident/DR process và chỉ định người điều phối.
3. Đánh giá blast radius và chọn recovery point.
4. Provision hoặc chuyển sang hạ tầng phục hồi.
5. Khôi phục dữ liệu, transaction log và cấu hình.
6. Khôi phục dependency và identity/access.
7. Chạy data validation và application smoke test.
8. Reconcile hoặc replay các giao dịch phù hợp.
9. Chuyển traffic và xác minh user journey.
10. Thông báo service đã phục hồi theo tiêu chí.

Cần ghi riêng các thành phần thời gian để biết phần nào chiếm nhiều nhất. Nếu chỉ ghi “restore mất 18 phút”, không thể kết luận RTO 60 phút đã đạt khi provision, validation và cutover mất thêm 50 phút.

### RPO

RPO biểu diễn khoảng dữ liệu có thể mất giữa thời điểm xảy ra gián đoạn và recovery point mới nhất có thể phục hồi nhất quán. Ví dụ, nếu sự cố xảy ra lúc 10:00 và recovery point nhất quán mới nhất là 09:52, khoảng mất dữ liệu tiềm năng là 8 phút.

Để xác định RPO thực tế, cần biết:
- Thời điểm bắt đầu impact hoặc thời điểm dữ liệu bị hỏng, theo định nghĩa của kịch bản.
- Timestamp của recovery point được chọn.
- Transaction/event cuối cùng đã commit nhất quán.
- Log shipping/replication lag và các khoảng trống.
- Giao dịch đã xác nhận với người dùng nhưng chưa nằm trong recovery point.
- Dữ liệu có thể tái tạo từ nguồn khác hay không.
- Kết quả reconciliation sau restore.

Không dùng tần suất backup làm RPO thực tế. Backup chạy mỗi 15 phút không chứng minh RPO 15 phút nếu job thất bại, log backup bị thiếu, snapshot không nhất quán hoặc backup chỉ hoàn tất sau khi dữ liệu đã hỏng. Ngược lại, point-in-time recovery với transaction log được lưu liên tục có thể đạt recovery point gần hơn lịch full backup.

RPO bằng 0 chỉ có ý nghĩa khi cơ chế ghi dữ liệu và failure model chứng minh không mất transaction đã xác nhận trong phạm vi được cam kết. Synchronous replication cũng không bảo vệ khỏi mọi trường hợp như logical deletion, corruption hoặc ransomware được replicate sang bản sao.

### Các mốc thời gian cần ghi

| Mốc | Ý nghĩa |
|---|---|
| T0 impact start | Thời điểm capability/dữ liệu bắt đầu bị ảnh hưởng |
| T_detect | Monitoring hoặc người dùng phát hiện |
| T_declared | Incident/DR được khai báo |
| T_decision | Người có thẩm quyền quyết định phương án và recovery point |
| T_provisioned | Môi trường đích sẵn sàng |
| T_restore_start/end | Bắt đầu và kết thúc restore dữ liệu |
| T_consistent | Dữ liệu đạt điểm nhất quán được xác nhận |
| T_service_ready | Capability đạt tiêu chí phục hồi |
| T_traffic | Traffic được chuyển hoặc mở lại |
| T_validated | User journey và business validation hoàn tất |
| T_closed | Incident/recovery exercise được đóng |

RTO thường được tính từ T0 đến mốc service restored đã định nghĩa, thường cần bao gồm validation. Nếu tổ chức dùng T_service_ready hoặc T_validated làm điểm kết thúc, phải nêu rõ. RPO được tính từ mốc sự cố phù hợp đến recovery point nhất quán, không chỉ đến timestamp của file backup.

## Xác định mục tiêu từ yêu cầu nghiệp vụ

RTO/RPO phải xuất phát từ mức chịu gián đoạn và mất dữ liệu của business. Không chọn con số chỉ vì công nghệ backup hiện tại có thể đáp ứng.

### Business Impact Analysis

BIA xác định:
- Business process và user journey phụ thuộc dịch vụ.
- Mức độ ảnh hưởng theo thời gian gián đoạn.
- Mức dữ liệu mất có thể chấp nhận.
- Thời điểm trong ngày/tuần có mức criticality khác nhau.
- Dependency nội bộ và bên ngoài.
- Nghĩa vụ pháp lý, hợp đồng, audit và customer commitment.
- Workaround/manual process có thể duy trì trong thời gian phục hồi.
- Người có thẩm quyền chấp nhận thời gian gián đoạn và data loss.

RTO/RPO có thể khác nhau theo capability. Ví dụ, trang báo cáo nội bộ có thể chấp nhận RTO dài hơn chức năng tạo đơn hoặc xử lý thanh toán. Một database có nhiều bảng cũng có thể chứa dữ liệu có mức criticality khác nhau, nhưng cần bảo đảm consistency giữa các bảng và hệ thống liên quan.

### Phân loại tier dịch vụ

Tổ chức có thể xây tier để định hướng đầu tư. Các giá trị dưới đây chỉ là ví dụ minh họa, không phải chuẩn mặc định.

| Tier tham khảo | Tác động khi gián đoạn | RTO/RPO minh họa | Cách bảo vệ thường gặp |
|---|---|---|---|
| Tier 0 / Critical | Dừng capability cốt lõi, tác động lớn hoặc nghĩa vụ nghiêm ngặt | RTO vài phút; RPO gần 0 nếu business yêu cầu | Multi-region, replication, automation và exercise thường xuyên |
| Tier 1 / High | Gián đoạn ảnh hưởng đáng kể đến hoạt động | RTO dưới vài giờ; RPO vài phút | Warm standby, PITR, log backup và recovery automation |
| Tier 2 / Standard | Có workaround hoặc chấp nhận gián đoạn dài hơn | RTO trong ngày; RPO theo giờ | Backup định kỳ, restore runbook và môi trường dự phòng |
| Tier 3 / Low | Ảnh hưởng giới hạn, có thể dựng lại | RTO/RPO theo nhu cầu nghiệp vụ | Backup/archive phù hợp, rebuild từ source of truth |

Tier chỉ giúp phân loại; RTO/RPO chính thức phải được owner và business approver xác nhận. Đừng gán tier thấp chỉ vì dịch vụ ít traffic nếu nó giữ dữ liệu quan trọng hoặc là dependency của dịch vụ critical.

### Dependency và recovery order

Một service có thể phụ thuộc:
- Database, object storage, cache và message broker.
- Identity provider, KMS, secret manager và certificate authority.
- DNS, network, load balancer và service mesh.
- Container registry, artifact repository và deployment pipeline.
- External API, payment provider, email/SMS hoặc SaaS.
- Monitoring, paging, ticketing và remote access.
- Data warehouse, reporting, batch scheduler và downstream consumer.

Recovery order phải xét dependency graph. Khôi phục application trước database hoặc identity có thể không tạo ra capability. Một service có thể báo health check thành công nhưng business journey vẫn lỗi vì vendor hoặc message broker chưa sẵn sàng.

## Chọn chiến lược backup và recovery

Backup là một phần của continuity strategy. Chiến lược phù hợp phụ thuộc RTO/RPO, quy mô dữ liệu, khả năng phục hồi, failure domain và chi phí.

### Các phương án thường gặp

| Phương án | Điểm mạnh | Giới hạn cần kiểm tra |
|---|---|---|
| Full backup | Có bản nền đầy đủ, dễ hiểu về chuỗi restore | Tốn thời gian, storage và network |
| Incremental backup | Chỉ lưu thay đổi kể từ backup trước | Restore cần full và toàn bộ incremental chain hợp lệ |
| Differential backup | Lưu thay đổi kể từ full backup | Bản differential tăng dần cho đến full kế tiếp |
| Transaction log/WAL backup | Hỗ trợ point-in-time recovery và RPO thấp | Phụ thuộc chuỗi log liên tục, thứ tự và khả năng replay |
| Snapshot | Tạo điểm phục hồi nhanh ở cấp storage/platform | Cần biết consistency và dependency với snapshot chain |
| Continuous data protection | Lưu thay đổi gần liên tục | Cần xác minh lag, retention và cách chọn point |
| Synchronous replication | Giảm mất dữ liệu khi failure domain được thiết kế phù hợp | Có thể replicate corruption/deletion; không thay backup |
| Asynchronous replication | Có thể phục hồi sang site/region khác | Có replication lag và có thể mất transaction mới |
| Warm standby | Môi trường dự phòng được chuẩn bị sẵn | Cần đồng bộ cấu hình, capacity và vận hành |
| Cold rebuild | Chi phí duy trì thấp hơn | Provision và restore lâu, RTO cao hơn |

Không coi replica là backup. Replica giúp sẵn sàng hoặc giảm thời gian chuyển đổi nhưng có thể sao chép cả thao tác xóa nhầm, corruption hoặc ransomware. Backup độc lập, có retention và quyền xóa riêng là lớp bảo vệ khác.

### Backup chain

Với backup incremental/log-based, phải xác minh chuỗi phụ thuộc. Một bản full backup thành công không đủ nếu các incremental hoặc transaction log cần thiết bị thiếu, hỏng hoặc không thể giải mã.

Catalog backup nên ghi:
- Backup ID và loại backup.
- Service/database/resource scope.
- Source environment và region.
- Start/end time và consistency marker.
- Encryption key reference và key version.
- Storage location và replication status.
- Retention/immutability status.
- Parent/base backup và log sequence range.
- Validation/hash/checksum result.
- Job status và error details.
- Recovery point có thể chọn.
- Restore test gần nhất và kết quả.

### Tính nhất quán của backup

Backup có thể được tạo ở nhiều mức:
- Crash-consistent: tương tự trạng thái sau khi máy dừng đột ngột; ứng dụng có thể cần recovery.
- Filesystem-consistent: file system được flush/freeze phù hợp.
- Application-consistent: ứng dụng/database đã quiesce hoặc dùng cơ chế hỗ trợ để snapshot nhất quán.
- Transaction-consistent: transaction boundary được bảo toàn theo semantics của database.

Cần hiểu guarantee của công nghệ đang dùng. Snapshot của volume đang ghi có thể không nhất quán với volume khác hoặc database transaction. Với hệ thống nhiều thành phần, cần orchestration hoặc checkpoint chung nếu business transaction trải qua nhiều store.

## Chuẩn bị một bài restore exercise an toàn

Restore exercise phải có mục tiêu, scope, owner, môi trường đích, dữ liệu, tiêu chí thành công và phương án dừng. Không thử restore đè lên production trong một bài thực hành thông thường.

### Xác định mục tiêu bài tập

Ví dụ mục tiêu:
- Chứng minh có thể khôi phục database từ full + log backup.
- Đo actual RTO và RPO.
- Kiểm tra người trực tìm được backup và key cần thiết.
- Xác minh data integrity và business invariant.
- Kiểm tra runbook và escalation.
- Xác minh service có thể chạy trong recovery environment.
- Kiểm tra khả năng chuyển traffic và quay lại primary khi an toàn.

Một bài tập nên giới hạn số mục tiêu đủ để có thể quan sát và kết luận. Nếu vừa đổi backup platform, vừa đổi schema, vừa đổi region và vừa thay runbook, rất khó xác định nguyên nhân khi exercise thất bại.

### Phạm vi và quyền hạn

Trước khi chạy:
- Chọn exercise ID và người điều phối.
- Xác định production data có được dùng hay cần dữ liệu đã mask.
- Chọn recovery environment cô lập.
- Xác nhận không có route/credential cho phép ghi nhầm vào production.
- Xác nhận vendor, quota, storage và KMS sẵn sàng.
- Thông báo các nhóm liên quan và xác định exercise window.
- Xác định người có quyền dừng bài tập.
- Chuẩn bị cleanup và retention cho dữ liệu restore.
- Xác định cách đo thời gian và thu thập evidence.

### Preconditions

| Điều kiện | Cách xác minh |
|---|---|
| Backup tồn tại | Catalog có backup ID, trạng thái hoàn tất và scope đúng |
| Backup chain đầy đủ | Full/incremental/log sequence liên tục và có thể đọc |
| Encryption key sẵn sàng | Key reference/version hợp lệ, quyền decrypt được kiểm thử |
| Recovery environment sẵn sàng | Network, storage, compute, identity và quota phù hợp |
| Data isolation | Không thể gửi email, payment, webhook hoặc event ra hệ thống thật |
| Application artifact sẵn sàng | Image/build/config tương thích với dữ liệu được restore |
| Runbook có owner | Người thực hiện và người phê duyệt đã xác nhận vai trò |
| Success criteria rõ | RTO/RPO, integrity và business validation đã được thống nhất |
| Evidence collection | Clock, log, event và nơi lưu record đã sẵn sàng |
| Stop/cleanup | Có kill switch, rollback exercise và quy trình xóa môi trường test |

Không bắt đầu nếu không xác định được backup nguồn, key giải mã hoặc môi trường đích. Nếu exercise cần production data, phải theo policy về masking, access và retention.

## Quy trình khôi phục từng bước

Một quy trình tổng quát có thể áp dụng cho database hoặc data service. Lệnh cụ thể phụ thuộc công nghệ; runbook production cần được kiểm chứng theo nền tảng thực tế.

### Bước 1: Kích hoạt và ghi nhận

- Ghi exercise/incident ID.
- Ghi T0 theo định nghĩa đã thống nhất.
- Xác nhận service, component, region và data scope.
- Chỉ định Incident Commander hoặc exercise lead.
- Ghi người thực hiện, người phê duyệt và người ghi timeline.
- Bắt đầu event log có timestamp và timezone.
- Xác định trạng thái ghi dữ liệu của source: đã dừng, cô lập hay vẫn hoạt động.

Trong recovery thực tế, phải ngăn hư hỏng tiếp diễn. Với corruption hoặc ransomware, giữ evidence và cô lập hệ thống theo incident/security process trước khi restore.

### Bước 2: Xác định recovery point

- Xác định thời điểm dữ liệu bị mất/hỏng hoặc impact bắt đầu.
- Kiểm tra backup catalog và log chain.
- Chọn recovery point trước khi corruption hoặc destructive event xảy ra.
- Kiểm tra backup có nằm trong retention và có thể giải mã.
- Ghi lý do chọn point và các point thay thế.
- Xác định dữ liệu sau point có thể replay/reconcile từ nguồn nào.

Với ransomware được phát hiện muộn, không nhất thiết chọn backup gần thời điểm phát hiện nhất. Cần tìm point trước thời điểm attacker thay đổi dữ liệu và xác minh backup không chứa persistence hoặc artifact độc hại.

### Bước 3: Chuẩn bị môi trường phục hồi

- Provision compute, storage, network, identity và runtime.
- Dùng environment ID riêng.
- Áp dụng security baseline và access control.
- Chặn egress hoặc route đến external side-effect systems.
- Chuẩn bị KMS/key, secrets và certificates theo quy trình an toàn.
- Cài đúng application/runtime version tương thích.
- Ghi environment manifest và cấu hình thực tế.

Môi trường phục hồi phải đủ năng lực cho mục tiêu exercise. Nếu chỉ dùng instance nhỏ hơn production, ghi rõ giới hạn khi đo RTO hoặc performance.

### Bước 4: Khôi phục dữ liệu

- Xác minh backup ID, chain và checksum.
- Restore full/base backup.
- Áp dụng incremental/differential theo thứ tự.
- Replay transaction log/WAL đến recovery point.
- Chạy database crash recovery hoặc consistency check theo công nghệ.
- Ghi restore start/end và recovery point timestamp.
- Giữ log lỗi, warning và retry.
- Không mở traffic hoặc consumer ghi trong khi data validation chưa đạt.

Nếu backup chain bị thiếu, dừng và ghi finding. Không âm thầm bỏ qua một log segment rồi tuyên bố RPO đạt.

### Bước 5: Khôi phục các dependency

Kiểm tra:
- Schema và migration compatibility.
- Identity/authorization và service account.
- KMS, secret reference và certificate.
- Object storage và file reference.
- Queue/topic, offset và consumer state.
- DNS/routing/load balancer.
- Vendor endpoint và sandbox/production mode.
- Cache rebuild hoặc warm-up.
- Scheduled job và background worker.
- Monitoring, alert và log pipeline.

Cache thường có thể rebuild; không phải dữ liệu cache nào cũng cần restore. Nhưng nếu cache chứa state không thể tái tạo hoặc session quan trọng, cần phân tích riêng.

### Bước 6: Kiểm tra dữ liệu và tính nhất quán

Trước khi mở traffic:
- Xác nhận database/system ở trạng thái healthy.
- Kiểm tra schema version và migration state.
- So sánh row/table/object count trong phạm vi có ý nghĩa.
- Kiểm tra checksum hoặc aggregate theo partition/time window.
- Kiểm tra foreign key, uniqueness và business invariant.
- Kiểm tra sequence, identity counter và timestamp.
- Kiểm tra transaction boundary và trạng thái workflow.
- Đối chiếu event/outbox/inbox với broker.
- Xác định transaction pending hoặc chưa xác định.
- Kiểm tra duplicate, missing và orphan record.
- Ghi exception và cách xử lý.

Không chỉ so sánh tổng row count. Hai hệ thống có cùng số row vẫn có thể sai giá trị hoặc trạng thái. Dùng business invariant như tổng tiền, số order theo trạng thái, số payment đã capture, số shipment đã tạo và quan hệ tham chiếu.

### Bước 7: Khởi động application và chạy smoke test

- Dùng artifact/config được phê duyệt cho recovery scenario.
- Khởi động dependency theo thứ tự.
- Chạy health/readiness check.
- Chạy smoke test cho critical journey.
- Kiểm tra read/write behavior trong môi trường cô lập.
- Xác minh background consumer không replay ngoài ý muốn.
- Xác minh alert, log, trace và dashboard hoạt động.
- Kiểm tra access và audit event.

Health endpoint xanh không đủ. Cần xác minh business outcome như đọc order, tạo transaction test, truy vấn trạng thái và xử lý event giả lập.

### Bước 8: Reconcile và replay có kiểm soát

Nếu có khoảng dữ liệu sau recovery point:
- Xác định nguồn sự thật cho từng loại transaction.
- Thu thập event/payment/partner confirmation từ nguồn có thẩm quyền.
- So sánh transaction đã commit với transaction đã được external system xác nhận.
- Dùng idempotency key và deduplication khi replay.
- Không replay event nếu không biết side effect đã xảy ra hay chưa.
- Ghi số record được khôi phục, replay, bỏ qua và đưa vào manual review.
- Đối chiếu lại business totals sau replay.

Ví dụ, payment provider có thể đã capture tiền nhưng database local chưa ghi nhận kết quả do outage. Tạo lại payment request có thể thu tiền hai lần. Cần query/settlement reference và quy trình reconciliation trước khi replay.

### Bước 9: Chuyển traffic và xác minh phục hồi

Trong exercise, có thể dùng test traffic hoặc một cohort cô lập. Trong DR thực tế, cutover cần approval và runbook riêng:
- Xác nhận recovery environment đã đạt readiness.
- Xác nhận primary đã được fence để tránh split-brain.
- Kiểm tra write ownership và replication direction.
- Chuyển routing/DNS/load balancer theo kế hoạch.
- Mở traffic theo từng bước nếu có thể.
- Theo dõi SLI/SLO, error, latency, queue và business outcome.
- Xác minh không có duplicate writer hoặc stale endpoint.
- Ghi T_service_ready và T_validated.
- Thông báo trạng thái và điều kiện còn lại.

Không chuyển traffic khi chưa xác định được hệ thống nào là writer chính. Split-brain có thể tạo hai nguồn ghi và gây data divergence.

### Bước 10: Đóng exercise và phục hồi môi trường

- Ghi kết quả RTO/RPO.
- Xác nhận data integrity và các exception.
- Lưu evidence package.
- Thu thập runbook gap, tool failure và manual toil.
- Ghi action, owner và deadline.
- Cleanup dữ liệu/môi trường test theo policy.
- Thu hồi access tạm thời.
- Xác nhận không còn route, credential hoặc worker test có thể tác động production.
- Cập nhật backup/restore status và readiness record.

## Đối chiếu kết quả với RTO

Công thức cơ bản:

    Actual RTO = T_service_restored - T0_impact_start

Nếu policy yêu cầu validation trước khi coi dịch vụ phục hồi:

    Validated RTO = T_validated - T0_impact_start

Ví dụ:
- Impact bắt đầu lúc 10:00.
- Monitoring phát hiện lúc 10:03.
- Incident được khai báo lúc 10:08.
- Recovery environment sẵn sàng lúc 10:20.
- Restore dữ liệu hoàn tất lúc 10:35.
- Application smoke test hoàn tất lúc 10:42.
- Critical journey được xác minh lúc 10:47.

Nếu tiêu chí phục hồi là critical journey đã được xác minh, actual validated RTO là 47 phút. Không báo 27 phút bằng cách lấy 10:47 trừ 10:20 (chỉ tính từ khi environment sẵn sàng), và cũng không báo 15 phút bằng cách chỉ lấy thời gian restore database.

### Phân rã RTO

| Giai đoạn | Khoảng thời gian | Cách cải thiện có thể xem xét |
|---|---|---|
| Detect and declare | T0 đến T_declared | Alert quality, ownership, incident trigger |
| Decide and select point | T_declared đến T_decision | Runbook, authority, backup catalog clarity |
| Provision | T_decision đến T_provisioned | IaC, warm standby, quota readiness |
| Restore | T_restore_start đến T_restore_end | Backup chain, throughput, parallel restore |
| Validate/reconcile | T_restore_end đến T_validated | Automated integrity checks, known invariants |
| Cutover | T_service_ready đến traffic validation | DNS/routing, fencing, tested procedure |

Các mốc có thể chồng lấp nếu các workstream chạy song song. Không cộng thời lượng từng nhánh một cách máy móc; tính elapsed time theo timeline thực tế và ghi quan hệ song song.

### So sánh với target

| Kết quả | Diễn giải |
|---|---|
| Actual RTO nhỏ hơn hoặc bằng target | Đạt mục tiêu trong scope và điều kiện exercise |
| Actual RTO lớn hơn target | Không đạt; cần phân tích giai đoạn gây trễ và risk |
| Không đo được T0 hoặc T_validated | Không đủ bằng chứng để kết luận |
| Chỉ đo thời gian restore data | Chưa phải RTO end-to-end |
| Service lên nhưng business journey chưa đạt | Chưa coi là phục hồi nếu criteria yêu cầu journey |

Nếu RTO không đạt, không điều chỉnh lại mốc thời gian để tạo kết quả đạt. Ghi actual, nguyên nhân, impact và kế hoạch cải thiện. Một exercise không đạt vẫn có giá trị vì nó phát hiện gap trước khi sự cố production xảy ra.

## Đối chiếu kết quả với RPO

Công thức minh họa:

    Actual RPO = T0_data_loss_or_impact - T_recovery_point_consistent

Trong đó T_recovery_point_consistent là timestamp của điểm dữ liệu mới nhất có thể phục hồi nhất quán và được xác minh. Tùy kịch bản, mốc bắt đầu có thể là thời điểm corruption, deletion hoặc service disruption; phải dùng định nghĩa đã được BIA/DR plan thống nhất.

Ví dụ:
- Data impact bắt đầu lúc 10:00.
- Backup full gần nhất lúc 01:00.
- Transaction log được lưu liên tục.
- Recovery point được chọn và xác minh là 09:52.
- Dữ liệu nhất quán sau restore đến 09:52.

Actual RPO là 8 phút. Nếu target RPO là 15 phút thì đạt trong kịch bản này. Việc full backup từ 01:00 không có nghĩa RPO là 9 giờ; transaction log cho phép recovery point mới hơn. Ngược lại, nếu log chain có gap và point nhất quán cuối cùng chỉ đến 09:30, actual RPO là 30 phút và không đạt target 15 phút.

### RPO và transaction thực tế

Timestamp của recovery point cần được đối chiếu với giao dịch đã được xác nhận:
- Transaction commit cuối cùng trong database.
- Event cuối cùng đã publish/consume.
- Payment hoặc external side effect đã được provider xác nhận.
- Object/file upload đã hoàn tất.
- Transaction pending hoặc in-flight tại thời điểm sự cố.
- Outbox/inbox offset và deduplication state.

Một giao dịch có timestamp 09:59 trong log ứng dụng không chứng minh nó đã commit bền vững. Một payment đã capture ở provider nhưng chưa ghi vào local database là trạng thái cần reconciliation. Ghi riêng:
- Recovery point timestamp.
- Last confirmed durable transaction.
- Last externally confirmed side effect.
- Potentially lost transactions.
- Replayed/reconciled transactions.
- Unresolved transactions.

### So sánh với target

| Kết quả | Diễn giải |
|---|---|
| Actual RPO nhỏ hơn hoặc bằng target | Mức mất dữ liệu trong scope đạt mục tiêu |
| Actual RPO lớn hơn target | Không đạt; cần backup/log frequency hoặc recovery design khác |
| Recovery point không nhất quán | Không thể dùng làm cơ sở RPO |
| Không xác định được last durable transaction | RPO chưa được chứng minh |
| Có external side effect chưa reconcile | Data recovery chưa hoàn tất về mặt nghiệp vụ |

Không dùng backup job interval thay cho actual RPO. Cần kiểm tra chuỗi backup, log, consistency marker và transaction evidence.

## Xác minh tính toàn vẹn và tính đúng của dữ liệu

Restore thành công về mặt kỹ thuật chưa chứng minh dữ liệu có thể dùng an toàn. Data validation cần kiểm tra cả cấu trúc, tính toàn vẹn tham chiếu và quy tắc nghiệp vụ.

### Các lớp validation

| Lớp | Câu hỏi | Ví dụ kiểm tra |
|---|---|---|
| Physical/storage | File/block có đọc được không? | Checksum, storage health |
| Database structural | Database có mở và recovery hoàn tất không? | Integrity check, catalog/schema |
| Referential | Quan hệ dữ liệu có hợp lệ không? | Foreign key, orphan reference |
| Transactional | Transaction boundary có nhất quán không? | Commit log, transaction status |
| Application | Ứng dụng có đọc/ghi đúng không? | Smoke/integration test |
| Business | Kết quả nghiệp vụ có đúng không? | Order/payment totals, state transition |
| Cross-system | Dữ liệu có khớp hệ thống liên quan không? | Reconciliation với provider, broker, warehouse |

### Business invariants

Chọn invariant theo domain, ví dụ:
- Tổng số order theo trạng thái không có biến động ngoài dự kiến.
- Tổng tiền order bằng tổng các line item, discount, tax và fee theo rule.
- Payment captured/refunded khớp settlement record.
- Inventory không âm ngoài quy tắc cho phép.
- Mỗi shipment tham chiếu đến order hợp lệ.
- Event đã xử lý không bị xử lý lại gây side effect.
- Foreign key và uniqueness constraint được bảo toàn.
- Sequence/identity counter lớn hơn giá trị đã sử dụng.
- Timestamp và timezone được giữ đúng.

Không nhất thiết kiểm tra toàn bộ dataset thủ công. Có thể dùng checksum/aggregate theo partition, sample có chiến lược và truy vấn invariant toàn cục. Ghi phạm vi kiểm tra, sample size, cách chọn và giới hạn.

### Data reconciliation

Reconciliation so sánh hai hoặc nhiều nguồn có thẩm quyền để xác định thiếu, trùng, sai trạng thái hoặc chưa xác định. Ví dụ:
- Database orders với payment settlement.
- Outbox table với broker event.
- Warehouse với transactional store.
- Object inventory với metadata database.
- Source account với restored account.

Kết quả cần phân loại:
- Matched.
- Missing in restored system.
- Missing in source/external system.
- Duplicate.
- State mismatch.
- Pending/in-flight.
- Unresolved/manual review.

Không tự động sửa mọi mismatch bằng cách chọn một phía. Xác định source of truth và business rule trước.

## Khôi phục dữ liệu có nhiều thành phần

Một ứng dụng có thể lưu dữ liệu trong database, object storage, queue và hệ thống bên ngoài. Nếu các thành phần được restore tại các thời điểm khác nhau, business transaction có thể bị chia cắt.

### Transaction consistency xuyên hệ thống

Ví dụ một đơn hàng gồm:
1. Ghi order trong database.
2. Ghi outbox event.
3. Publish event lên broker.
4. Gọi payment provider.
5. Cập nhật payment status.
6. Tạo shipment request.

Nếu database được restore đến 09:52 nhưng payment provider đã xử lý đến 09:59, hệ thống có thể có payment mà không có order tương ứng. Cần reconciliation dựa trên provider reference và idempotency key. Không replay toàn bộ queue từ đầu nếu không kiểm soát duplicate side effect.

### Event replay

Trước khi replay:
- Xác định event source và retention.
- Xác định offset/sequence đã được xử lý.
- Xác định idempotency key và deduplication store.
- Xác minh consumer version và schema compatibility.
- Chạy dry-run hoặc replay vào sandbox nếu có.
- Giới hạn tốc độ và phạm vi replay.
- Theo dõi DLQ, duplicate và business invariant.
- Có stop condition và người phê duyệt.

Nếu deduplication state không được restore cùng database, replay có thể tạo duplicate. Nếu event schema thay đổi, consumer cũ có thể đọc sai payload.

### Cache và derived data

Cache, search index hoặc analytics aggregate có thể rebuild từ source of truth. Trước khi bỏ qua restore, xác minh:
- Có thể tái tạo đầy đủ không?
- Thời gian rebuild có nằm trong RTO không?
- Rebuild có gây tải lớn lên primary không?
- Có consistency gap trong thời gian rebuild không?
- Có dữ liệu nào chỉ tồn tại trong derived store không?

## Bảo mật trong backup và restore

Backup chứa dữ liệu production và có thể là mục tiêu hấp dẫn khi có ransomware hoặc xâm nhập. Recovery process cần giữ được khả năng khôi phục mà không đưa mã độc hoặc credential bị lộ trở lại môi trường sạch.

### Bảo vệ backup

- Mã hóa khi truyền và khi lưu.
- Quản lý key riêng, có backup/escrow theo policy.
- Tách quyền tạo backup, xóa backup và restore.
- Immutable/WORM hoặc offline copy phù hợp.
- Retention lock và audit cho hành động xóa.
- Kiểm tra checksum/signature và catalog integrity.
- Theo dõi backup job failure và missing recovery point.
- Bảo vệ credential backup khỏi production compromise.
- Kiểm tra khả năng truy cập backup khi identity provider chính bị lỗi.

### Clean recovery environment

Với ransomware hoặc compromise:
- Cô lập môi trường restore.
- Dùng image/runtime đã xác minh.
- Kiểm tra backup và artifact trước khi đưa vào mạng.
- Rotate/revoke credential nghi ngờ bị lộ.
- Dùng KMS/key và identity path đáng tin cậy.
- Kiểm tra persistence, scheduled task, startup script và unauthorized account.
- Chỉ mở egress cần thiết.
- Giữ forensic evidence theo incident/security policy.
- Không kết nối lại primary đã bị compromise khi chưa được security owner chấp thuận.

### Quyền và dual control

Restore có thể yêu cầu quyền đọc backup, decrypt key, tạo hạ tầng và thay đổi routing. Dùng least privilege, JIT access, MFA và audit. Với thao tác phá hủy hoặc cutover production, áp dụng approval/dual control theo policy. Runbook phải nêu người được quyền quyết định và cách xử lý khi họ không sẵn sàng.

## Các kịch bản thực hành

Mỗi kịch bản cần có inject, vai trò, dữ liệu đầu vào, hành động mong đợi, tiêu chí đạt và evidence. Có thể bắt đầu bằng tabletop rồi chuyển sang restore thực tế trong môi trường cô lập.

### Kịch bản 1: Xóa nhầm dữ liệu

**Bối cảnh:** Một thao tác quản trị xóa nhầm một tập order trong production. Backup full và transaction log còn khả dụng. Hệ thống vẫn chạy nhưng dữ liệu nghiệp vụ bị thiếu.

**Mục tiêu thực hành:**
- Phân biệt service outage với data integrity incident.
- Chọn point-in-time trước thao tác xóa.
- Restore vào môi trường riêng.
- So sánh record bị xóa với source of truth.
- Reconcile các transaction phát sinh sau recovery point.
- Xác định cách merge dữ liệu an toàn hoặc phục hồi toàn bộ capability.

**Inject:**
- 10:00 phát hiện số order giảm bất thường.
- 10:04 xác nhận batch delete được chạy lúc 09:56.
- 10:10 xác định target RPO là 15 phút và RTO cho read-only order lookup là 60 phút.
- 10:20 backup catalog cho thấy log backup đến 09:54.
- 10:35 restore point 09:54 hoàn tất.
- 10:45 validation tìm thấy một số order mới sau 09:54 cần đối chiếu.

**Tiêu chí đánh giá:**
- Recovery point trước destructive event.
- Actual RPO được tính từ mốc data loss theo policy.
- Không ghi đè dữ liệu production trong exercise.
- Có reconciliation và xử lý transaction sau point.
- RTO được đo đến khi capability đã xác minh.

### Kịch bản 2: Mất database region

**Bối cảnh:** Region chính không thể truy cập. Database standby ở region khác có replication lag. Backup độc lập vẫn có sẵn.

**Mục tiêu thực hành:**
- Đánh giá failover hay restore backup phù hợp hơn.
- Xác minh replication lag và last durable commit.
- Fencing primary để tránh split-brain.
- Kiểm tra DNS, secrets, identity, network và vendor dependencies.
- Đo thời gian đến khi critical journey hoạt động.

**Inject:**
- Monitoring phát hiện database unavailable.
- Replication lag tăng trong 6 phút cuối.
- Một số transaction đang in-flight.
- Secondary region có capacity thấp hơn production.
- DNS TTL và certificate cần kiểm tra trước cutover.

**Tiêu chí đánh giá:**
- Chọn phương án dựa trên data consistency và RTO/RPO.
- Không promote standby khi chưa xác minh writer/fencing.
- Ghi transaction có thể mất và kế hoạch reconcile.
- Đo RTO end-to-end, không chỉ thời gian promote database.
- Ghi giới hạn capacity và degraded mode.

### Kịch bản 3: Ransomware và backup compromise

**Bối cảnh:** Một số host và storage bị mã hóa. Backup gần nhất có dấu hiệu bất thường; security team nghi ngờ attacker đã truy cập backup credentials.

**Mục tiêu thực hành:**
- Cô lập hệ thống và bảo toàn evidence.
- Chọn immutable/offline backup đáng tin.
- Xác minh backup point trước thời điểm compromise.
- Khôi phục trong clean room.
- Rotate credential và kiểm tra persistence.
- Chỉ cutover khi security owner xác nhận môi trường sạch.

**Inject:**
- Backup gần nhất báo success nhưng checksum mismatch.
- Key decrypt nằm trong cùng security boundary bị compromise.
- Offline copy cũ hơn và cần key recovery process.
- Một scheduled task đáng ngờ xuất hiện trong image nguồn.

**Tiêu chí đánh giá:**
- Không sử dụng backup không đáng tin.
- Có đường truy cập key độc lập và được audit.
- Restore environment không kết nối sớm với mạng bị compromise.
- Có security validation và approval trước cutover.
- RTO/RPO ghi nhận cùng các giới hạn do security containment.

### Kịch bản 4: Backup chain bị thiếu

**Bối cảnh:** Full backup thành công nhưng một incremental hoặc log segment bị thiếu. Catalog vẫn hiển thị backup job gần nhất là completed.

**Mục tiêu thực hành:**
- Xác minh backup chain thay vì chỉ nhìn job status.
- Tìm recovery point thay thế.
- Đánh giá RPO thực tế và impact.
- Tạo finding cho catalog/backup monitoring.
- Xác định alert cần phát hiện chain gap sớm.

**Tiêu chí đánh giá:**
- Không bỏ qua segment bị thiếu.
- Không tuyên bố RPO đạt khi recovery point chưa được chứng minh.
- Có alternate restore point và business impact.
- Backup monitoring kiểm tra khả năng phục hồi, không chỉ job completion.

### Kịch bản 5: Khôi phục ứng dụng nhưng external side effect chưa rõ

**Bối cảnh:** Order database được restore nhưng payment provider có thể đã capture các giao dịch trong khoảng dữ liệu bị mất.

**Mục tiêu thực hành:**
- Đối chiếu provider settlement và local payment state.
- Xác định giao dịch pending/confirmed/unknown.
- Dùng idempotency và reconciliation trước replay.
- Tránh duplicate charge hoặc refund.
- Ghi unresolved transaction và owner.

**Tiêu chí đánh giá:**
- Không replay mù toàn bộ payment request.
- Mỗi giao dịch có trạng thái được phân loại.
- Có evidence từ external source of truth.
- Business owner xác nhận cách xử lý ngoại lệ.

## Ví dụ tính RTO/RPO end-to-end

Giả sử một service quản lý đơn hàng có mục tiêu đã được business owner duyệt:
- RTO: 60 phút cho critical order lookup và order creation ở degraded mode.
- RPO: tối đa 15 phút dữ liệu giao dịch.
- Scope: production region A, database orders và các dependency cần thiết cho critical journey.

Kịch bản exercise dùng thời điểm giả định:
- 10:00:00: database primary mất khả năng phục vụ và critical journey bị gián đoạn.
- 10:03:00: monitoring phát hiện.
- 10:08:00: incident được khai báo, recovery lead được chỉ định.
- 10:12:00: chọn recovery point nhất quán 09:52:00.
- 10:20:00: recovery environment sẵn sàng.
- 10:35:00: restore database và log replay hoàn tất.
- 10:42:00: schema, integrity và application smoke test đạt.
- 10:47:00: critical journey được xác minh trong môi trường recovery.

**RTO:** từ 10:00 đến 10:47 = 47 phút. So với target 60 phút, exercise đạt trong scope và điều kiện đã nêu.

**RPO:** từ 10:00 đến recovery point 09:52 = 8 phút. So với target 15 phút, exercise đạt nếu 09:52 là điểm nhất quán cuối cùng và transaction evidence xác nhận không có durable commit mới hơn bị bỏ sót.

Tuy nhiên, kết luận phải kèm giới hạn:
- Exercise chạy trong môi trường cô lập, không có traffic production thật.
- Capacity recovery có thể thấp hơn hoặc khác production.
- Payment provider và external side effect được mô phỏng.
- Một số transaction sau 09:52 cần reconciliation.
- Thời gian provisioning có thể thay đổi theo quota và region availability.

Do đó, kết luận đúng là “RTO/RPO đạt trong kịch bản, scope và environment đã thử”. Không khái quát thành “dịch vụ luôn phục hồi trong 47 phút” nếu chưa có nhiều exercise đại diện và điều kiện tương đương.

## Phân tích khi không đạt RTO hoặc RPO

### Khi RTO vượt mục tiêu

Phân tích giai đoạn chiếm thời gian:
- Detect/declare lâu: alert, ownership hoặc escalation chưa tốt.
- Chọn recovery point lâu: backup catalog, retention hoặc decision authority không rõ.
- Provision lâu: thiếu quota, IaC, image hoặc network dependency.
- Restore lâu: throughput, backup chain, parallelism hoặc data volume.
- Validation lâu: thiếu automated check, business invariant hoặc owner.
- Cutover lâu: DNS, certificate, routing, fencing hoặc approval.

Chọn cải tiến theo nguyên nhân:
- Tự động provision môi trường recovery.
- Chuẩn hóa backup catalog và recovery point selection.
- Kiểm thử restore thường xuyên với data volume đại diện.
- Tối ưu parallel restore hoặc storage throughput.
- Viết script validation có kiểm soát.
- Diễn tập decision/approval và cutover.
- Duy trì warm standby cho tier cần RTO thấp.

### Khi RPO vượt mục tiêu

Kiểm tra:
- Backup/log frequency và completion lag.
- Missing/corrupt log segment.
- Replication lag và acknowledgement semantics.
- Retention không đủ dài.
- Backup snapshot không application-consistent.
- Data store không nằm trong cùng recovery design.
- Transaction được xác nhận trước khi durable commit.
- Catalog không phản ánh latest recoverable point.

Biện pháp có thể gồm tăng tần suất log backup, continuous protection, synchronous replication trong failure model phù hợp, giám sát lag, kiểm tra chain tự động và lưu event ở nguồn độc lập. Cần đánh giá chi phí, latency, consistency và blast radius.

### Khi cả RTO và RPO đạt nhưng business vẫn không phục hồi

Có thể dữ liệu và hạ tầng đã phục hồi nhưng capability vẫn thiếu:
- Identity hoặc authorization chưa hoạt động.
- Vendor API chưa sẵn sàng.
- Queue consumer chưa được khôi phục.
- Cache/index chưa rebuild.
- External side effect chưa reconcile.
- User chưa được route đến endpoint mới.
- Support/on-call chưa biết trạng thái.
- Dashboard/alert chưa theo dõi recovery environment.

Điều này cho thấy RTO/RPO chỉ là một phần của continuity outcome. Cần kiểm tra business journey và operational handover.

## Ghi nhận kết quả và evidence package

Một restore exercise cần để lại evidence có thể review và tái lập. Không chỉ lưu screenshot của một dashboard.

### Evidence tối thiểu

- Exercise ID, scenario, scope và objective.
- RTO/RPO target và nguồn phê duyệt.
- T0, detection, declaration, decision, restore và validation timestamps.
- Backup ID, type, chain, retention và integrity result.
- Recovery point timestamp và lý do lựa chọn.
- Encryption key reference/version và access audit.
- Source/target environment manifest.
- Restore logs, tool version, parameters và error.
- Database/schema/application validation.
- Business reconciliation và unresolved transaction.
- Traffic/cutover evidence nếu có.
- Actual RTO/RPO calculation và cách tính.
- Deviations, assumptions và limitations.
- Owner, reviewer, approver và action items.
- Runbook version và change record.

### Evidence phải có provenance

Mỗi artifact nên gắn:
- Service/component/environment/region.
- Release/build/schema/config version.
- Event time, captured time, timezone.
- Source system và method.
- Collector/reviewer.
- Hash hoặc integrity reference khi cần.
- Classification, access và retention.
- Link đến requirement/control và decision.

Không đưa secret, private key hoặc raw customer payload vào evidence package. Dùng reference có kiểm soát và redaction. Bản gốc và bản đã redact cần có provenance riêng.

## Mẫu restore exercise record

Mẫu YAML dưới đây minh họa cách ghi một lần thực hành. Các giá trị thời gian, ID và kết quả là dữ liệu giả lập; khi dùng thật phải lấy từ log và hệ thống được xác minh.

    restore_exercise:
      id: RST-2026-0042
      service: orders-api
      scenario: database-region-loss
      scope:
        environment: recovery-region-b
        component: orders-database
        data_domain: orders-and-payments
      objectives:
        rto_target_minutes: 60
        rpo_target_minutes: 15
        service_restore_criteria: critical-order-journey-validated
      timeline:
        impact_started_at: 2026-12-01T10:00:00Z
        detected_at: 2026-12-01T10:03:00Z
        declared_at: 2026-12-01T10:08:00Z
        recovery_point_at: 2026-12-01T09:52:00Z
        environment_ready_at: 2026-12-01T10:20:00Z
        restore_started_at: 2026-12-01T10:20:00Z
        restore_completed_at: 2026-12-01T10:35:00Z
        data_validated_at: 2026-12-01T10:42:00Z
        service_validated_at: 2026-12-01T10:47:00Z
        timezone: UTC
      backup:
        backup_id: backup-reference
        base_backup: full-backup-reference
        log_range: verified-log-range
        integrity: verified
        encryption_key_reference: kms-key-reference
      result:
        actual_rto_minutes: 47
        actual_rpo_minutes: 8
        rto_result: pass
        rpo_result: pass
        data_integrity: pass-with-reconciliation
      limitations:
        - external-payment-provider-simulated
        - isolated-recovery-environment
      evidence:
        - backup-catalog-reference
        - restore-log-reference
        - validation-report-reference
        - timeline-reference
      actions:
        - id: ACT-RESTORE-01
          owner: database-platform
          due_at: 2026-12-08
          status: open
          completion_criteria: automate-cross-store-reconciliation
      reviewed_by: service-owner
      approved_by: continuity-owner

Không sao chép kết quả giả vào hồ sơ production. Nếu timestamp, recovery point hoặc validation chưa được xác minh, ghi pending/unknown và không đánh dấu pass.

## Mẫu data reconciliation record

    reconciliation:
      id: REC-2026-0021
      exercise_id: RST-2026-0042
      domain: orders-and-payments
      source_of_truth:
        orders: restored-transaction-database
        payment_status: payment-provider-settlement
      comparison_window:
        start: 2026-12-01T09:52:00Z
        end: 2026-12-01T10:00:00Z
      counts:
        matched: measured-count
        missing: measured-count
        duplicate: measured-count
        state_mismatch: measured-count
        pending: measured-count
      handling:
        replayed: measured-count
        manually_reviewed: measured-count
        unresolved: measured-count
      controls:
        idempotency_key_verified: true
        duplicate_side_effect_check: passed
        business_totals_check: passed
      evidence:
        - provider-settlement-reference
        - restored-db-query-reference
        - reconciliation-report
      owner: data-owner
      reviewed_at: 2026-12-01T12:00:00Z

Reconciliation phải chỉ rõ source of truth theo từng loại dữ liệu. Không giả định database restore là nguồn đúng duy nhất cho payment, shipment hoặc external workflow.

## Runbook rút gọn cho người trực

Runbook thực tế phải được điều chỉnh theo công nghệ và quyền của tổ chức. Khung sau giúp người trực không bỏ qua bước quan trọng.

1. Xác nhận impact và kích hoạt incident/DR theo trigger.
2. Ghi T0, T_detect, T_declared và service scope.
3. Chỉ định recovery lead, data owner, platform owner và scribe.
4. Ngăn ghi dữ liệu tiếp tục gây hỏng; fence primary nếu cần.
5. Chọn recovery strategy và point dựa trên backup/log evidence.
6. Xác minh backup chain, key, integrity và retention.
7. Provision môi trường đích an toàn, đúng region/network/access.
8. Restore data và dependency theo thứ tự.
9. Chạy integrity check, schema check và business invariant.
10. Reconcile external side effect và replay có kiểm soát.
11. Chạy smoke test và critical user journey.
12. Xác minh monitoring, alert, paging và support handover.
13. Cutover theo approval và xác nhận single writer.
14. Ghi actual RTO/RPO, unresolved data và residual risk.
15. Thông báo trạng thái, giữ evidence và tạo follow-up action.
16. Cleanup/secure recovery environment theo policy.

### Stop conditions

Dừng hoặc chuyển cấp khi:
- Backup chain không đầy đủ hoặc checksum/signature không hợp lệ.
- Không giải mã được backup do key thiếu hoặc quyền không phù hợp.
- Không xác định được recovery point an toàn.
- Restore environment có nguy cơ ghi vào production hoặc gửi external side effect.
- Có dấu hiệu backup chứa malware/persistence.
- Data validation phát hiện corruption hoặc invariant quan trọng thất bại.
- Có nguy cơ split-brain hoặc hai writer cùng hoạt động.
- Reconciliation có duplicate payment/order chưa được kiểm soát.
- RTO/RPO có nguy cơ vượt target và cần quyết định business.
- Người có thẩm quyền hoặc owner cần thiết chưa tham gia.

Không bỏ qua stop condition để đạt deadline. Ghi trạng thái, evidence và escalation.

## Đưa kết quả vào Operational Readiness Review

ORR cần kiểm tra tổ chức có thể khôi phục dữ liệu và capability theo mục tiêu business, đồng thời có bằng chứng đáng tin cậy. Người đánh giá nên hỏi:

1. RTO/RPO có nguồn từ BIA và được business/service owner phê duyệt không?
2. RTO start/end và RPO recovery point được định nghĩa rõ không?
3. Backup có được bảo vệ độc lập với production failure domain không?
4. Backup chain, encryption key và catalog có thể truy cập khi primary environment gặp sự cố không?
5. Có restore exercise trên dữ liệu và volume đại diện không?
6. Có bằng chứng restore thực tế, không chỉ backup job success không?
7. Recovery environment có identity, network, capacity, DNS và dependency phù hợp không?
8. Có runbook, owner, escalation và stop authority không?
9. Có kiểm tra schema, transaction consistency và business invariant không?
10. Có quy trình reconcile payment, event, object và external side effect không?
11. Có idempotency/deduplication trước khi replay không?
12. Actual RTO/RPO được tính từ timestamp có timezone và evidence không?
13. Deviations giữa exercise và production có được ghi rõ không?
14. Kết quả không đạt có action, owner, deadline và retest không?
15. Security owner xác nhận clean recovery khi có ransomware/compromise không?
16. Monitoring, alert và support handover hoạt động sau cutover không?
17. Backup/restore được diễn tập lại theo criticality và trigger thay đổi không?
18. Evidence package có thể truy xuất đến service, data scope, environment, backup ID và người phê duyệt không?

Bằng chứng có thể gồm BIA, approved RTO/RPO, backup policy, backup catalog, restore exercise report, integrity/reconciliation report, environment manifest, runbook, access audit, incident timeline, actual RTO/RPO calculation và action tracker. Mỗi kết luận phải nêu scope và giới hạn.

Nếu chỉ có backup job success mà chưa restore, khả năng phục hồi chưa được chứng minh. Nếu database đã mở nhưng business invariant chưa đạt, dữ liệu chưa được xác minh. Nếu restore đạt RTO nhưng mất dữ liệu vượt RPO, mục tiêu continuity vẫn không đạt. Nếu exercise dùng environment nhỏ hoặc dependency mô phỏng, kết luận phải giới hạn theo những điều kiện đã thử.

## Checklist thực hành khôi phục và đo RTO/RPO

### Trước exercise

- [ ] Business/service owner đã xác nhận RTO, RPO và critical capability.
- [ ] Kịch bản, scope, data domain và success criteria được duyệt.
- [ ] Exercise lead, technical owner, data owner, security và scribe được chỉ định.
- [ ] Backup ID, full/incremental/log chain và recovery point được xác minh.
- [ ] Encryption key, credential và access path sẵn sàng.
- [ ] Recovery environment cô lập và đủ capacity cho mục tiêu.
- [ ] Application artifact, config, schema và dependency version tương thích.
- [ ] External side effect được chặn hoặc mô phỏng.
- [ ] Timeline/evidence collection và timezone được chuẩn bị.
- [ ] Stop condition, cleanup và escalation được xác định.

### Trong exercise

- [ ] Ghi T0, detection, declaration và decision.
- [ ] Ghi lý do chọn recovery point và backup chain.
- [ ] Ghi provision, restore start/end và tool output.
- [ ] Xác minh checksum, key và data consistency.
- [ ] Kiểm tra schema, referential integrity và business invariant.
- [ ] Kiểm tra queue, offset, outbox/inbox và transaction state.
- [ ] Reconcile external side effect trước replay.
- [ ] Chạy application smoke test và critical journey.
- [ ] Xác minh alert, monitoring, routing và access.
- [ ] Ghi service restored/validated timestamp.
- [ ] Không mở traffic khi chưa đạt validation và approval.

### Sau exercise

- [ ] Actual RTO được tính theo mốc đã định nghĩa.
- [ ] Actual RPO dựa trên recovery point nhất quán và transaction evidence.
- [ ] Kết quả được so sánh với target và scope.
- [ ] Unresolved/missing/duplicate transaction có owner.
- [ ] Deviations và giới hạn exercise được ghi.
- [ ] Runbook/automation/backup policy gap được chuyển thành action.
- [ ] Action có owner, deadline, success criteria và retest.
- [ ] Evidence được lưu với ID, source, timestamp, version và retention.
- [ ] Recovery environment và temporary access được cleanup.
- [ ] Service owner/continuity owner review và sign-off.

Mục không áp dụng cần ghi lý do. Mục đạt phải có log, report, query, test result hoặc approval có thể truy xuất. Không đánh dấu pass chỉ vì restore command kết thúc thành công; phải chứng minh dữ liệu nhất quán, capability hoạt động và RTO/RPO được tính đúng.

## Những sai lầm thường gặp

- **Chỉ kiểm tra backup job success:** backup có thể không restore được. Thực hiện restore exercise và integrity check.
- **Coi replica là backup:** corruption hoặc deletion có thể replicate. Duy trì backup độc lập và immutable/offline copy phù hợp.
- **Lấy backup interval làm RPO:** bỏ qua log gap, lag và consistency. Đo recovery point thực tế.
- **Chỉ tính thời gian database restore làm RTO:** bỏ qua detection, provision, validation và cutover. Dùng timeline end-to-end.
- **Bắt đầu RTO ở thời điểm khai báo incident:** có thể bỏ mất thời gian impact trước đó. Dùng định nghĩa BIA và ghi cả detection/declaration.
- **Chọn backup mới nhất mà không xem corruption time:** có thể restore dữ liệu đã hỏng hoặc bị mã hóa. Chọn point trước destructive event.
- **Restore trực tiếp đè production trong exercise:** tạo nguy cơ mất dữ liệu và side effect. Dùng recovery environment cô lập.
- **Không kiểm tra encryption key:** backup tồn tại nhưng không giải mã được. Diễn tập key recovery và quyền truy cập.
- **Chỉ so sánh row count:** bỏ sót dữ liệu sai trạng thái hoặc giá trị. Kiểm tra business invariant và reconciliation.
- **Replay event mù:** tạo duplicate payment/order hoặc side effect. Kiểm tra idempotency, offset và external state.
- **Không fence primary trước failover:** tạo split-brain và data divergence. Xác minh single writer.
- **Coi health check là business recovery:** API có thể xanh nhưng journey vẫn lỗi. Chạy critical user journey.
- **Bỏ qua capacity recovery environment:** restore đạt trong test nhỏ nhưng không đạt production scale. Dùng data volume và capacity đại diện.
- **Không ghi giới hạn exercise:** kết quả bị diễn giải rộng hơn thực tế. Ghi scope, simulation và deviation.
- **Không có owner cho unresolved transaction:** dữ liệu pending bị bỏ quên. Giao data owner và deadline.
- **Không cleanup dữ liệu test:** lộ production data hoặc tạo external side effect sau exercise. Có cleanup và access revocation.
- **Không diễn tập khi kiến trúc thay đổi:** runbook/backup chain có thể lỗi thời. Đặt trigger review sau schema, region, storage hoặc identity change.
- **Điều chỉnh timestamp để đạt mục tiêu:** làm sai evidence và mất khả năng audit. Giữ timestamp gốc và giải thích phép tính.

Khôi phục bản sao lưu chỉ được chứng minh khi tổ chức có thể chọn một recovery point hợp lệ, dựng lại dữ liệu trong môi trường an toàn, xác minh tính toàn vẹn và phục hồi capability theo tiêu chí nghiệp vụ. Đối chiếu actual RTO/RPO với mục tiêu cần dựa trên timeline và transaction evidence có thể truy xuất. Mỗi lần exercise, kể cả khi không đạt, phải tạo ra finding và hành động cải tiến để runbook, backup design, ownership và ORR phản ánh đúng khả năng phục hồi thực tế.
