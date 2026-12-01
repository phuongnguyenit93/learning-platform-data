# Chuẩn bị phương án hoàn tác cho thao tác có thể thay đổi hệ thống

Mọi thao tác có thể thay đổi trạng thái production đều cần một phương án xử lý khi kết quả không như dự kiến. Một lệnh triển khai có thể cập nhật nhầm cấu hình, một migration có thể làm ứng dụng cũ không tương thích, một thay đổi firewall có thể khóa đường quản trị hoặc một thao tác xóa có thể làm mất dữ liệu cần cho phục hồi. Nếu chỉ nghĩ đến rollback sau khi sự cố xảy ra, nhóm có thể phát hiện rằng bản cũ không còn deploy được, dữ liệu đã thay đổi không thể đảo ngược hoặc không ai có quyền thực hiện bước phục hồi.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, quy trình thao tác phải giúp người trực đánh giá readiness, kiểm soát thay đổi và phục hồi an toàn khi có lỗi. Bài học này hướng dẫn cách chuẩn bị phương án hoàn tác trước khi thực hiện thao tác có rủi ro: phân loại khả năng đảo ngược, xác định trạng thái an toàn, chọn rollback/restore/forward-fix/compensation, ghi baseline và checkpoint, xác định trigger và quyền dừng, sắp xếp thứ tự phục hồi, kiểm chứng dữ liệu và dịch vụ sau hoàn tác, rồi lưu bằng chứng cho Operational Readiness Review (ORR).

## 1. Hoàn tác là một phần của kế hoạch thao tác

Rollback không phải là một lệnh chung áp dụng cho mọi thay đổi. Nó là một phương án đã được thiết kế để đưa hệ thống về một trạng thái được xác định trước, trong giới hạn dữ liệu và tác động đã biết. Với một số thao tác, rollback có thể là đổi lại phiên bản artifact; với thao tác khác, cần khôi phục cấu hình, replay dữ liệu, chạy giao dịch bù hoặc tiến lên một bản sửa mới.

Trước khi bắt đầu, người thực hiện cần trả lời:

- Thao tác sẽ thay đổi thành phần, dữ liệu và dependency nào?
- Trạng thái hiện tại nào được xem là điểm an toàn?
- Thay đổi có thể đảo ngược hoàn toàn hay chỉ có thể bù về mặt nghiệp vụ?
- Có những giao dịch hoặc side effect mới nào phát sinh sau điểm backup?
- Điều kiện nào buộc nhóm dừng hoặc bắt đầu hoàn tác?
- Ai có quyền quyết định và ai có thể thực hiện từng bước?
- Cần bao lâu để hoàn tác, xác minh và mở lại traffic?
- Bằng chứng nào chứng minh hệ thống đã trở lại trạng thái chấp nhận được?

Một kế hoạch tốt phải đủ cụ thể để một người trực khác có thể thực hiện mà không cần suy đoán ý định của người tạo change.

### 1.1. Phân biệt các phương án phục hồi

| Phương án | Ý nghĩa | Khi phù hợp |
|---|---|---|
| **Rollback** | Đưa một thành phần hoặc cấu hình về phiên bản/trạng thái trước đó. | Thay đổi còn có đường đảo ngược đã được thử, ví dụ deploy artifact cũ hoặc revert config. |
| **Restore** | Khôi phục dữ liệu hoặc tài nguyên từ backup/snapshot/recovery point. | Dữ liệu bị xóa, hỏng hoặc cần quay về một điểm đã lưu. |
| **Point-in-time recovery (PITR)** | Khôi phục đến một mốc thời gian/transaction position bằng backup và log. | Cần chọn điểm trước khi lỗi xảy ra, đồng thời giữ giao dịch hợp lệ sau đó nếu có thể. |
| **Forward-fix** | Phát hành thay đổi mới để sửa trạng thái hiện tại. | Rollback không an toàn hoặc schema/data đã tiến đến trạng thái không tương thích ngược. |
| **Compensation** | Tạo thao tác nghiệp vụ bù cho side effect đã xảy ra. | Email, thanh toán, giao hàng hoặc giao dịch đã được hệ thống khác thực hiện. |
| **Rebuild/replay** | Tạo lại cache, projection hoặc read model từ nguồn chuẩn/event log. | Dữ liệu dẫn xuất có thể tái tạo và nguồn sự thật còn nguyên vẹn. |

Các phương án có thể được kết hợp. Ví dụ, rollback application, giữ schema mở rộng, replay event vào consumer cũ và compensation cho một số payment request. Không nên gọi tất cả các trường hợp đó là “rollback database”.

### 1.2. Rollback không đồng nghĩa với khôi phục hoàn toàn

Đổi image về bản cũ không tự đảo migration database, xóa message đã phát, thu hồi email đã gửi hoặc hoàn tác giao dịch ở đối tác. Cần xác định ranh giới mà thao tác rollback thực sự kiểm soát. Những thành phần nằm ngoài ranh giới cần có phương án riêng và owner tương ứng.

## 2. Phân loại thao tác theo khả năng đảo ngược

Trước khi chọn phương án, phân loại từng bước thay đổi. Một change lớn thường gồm nhiều thao tác với mức độ đảo ngược khác nhau.

| Loại thao tác | Ví dụ | Khả năng đảo ngược thường gặp | Điều cần chuẩn bị |
|---|---|---|---|
| Thay đổi artifact | Deploy image/package mới. | Có thể deploy lại artifact cũ nếu còn tương thích. | Giữ digest, manifest, registry access và compatibility range. |
| Thay đổi cấu hình | Đổi timeout, endpoint, feature flag. | Thường có thể khôi phục revision trước. | Lưu effective config, secret reference và thứ tự precedence. |
| Thay đổi hạ tầng | Sửa firewall, route, instance type, autoscaling. | Có thể revert IaC hoặc áp dụng cấu hình cũ. | Lưu plan/state, access path dự phòng và dependency. |
| Schema expansion | Thêm cột nullable, bảng hoặc index. | Thường có thể giữ lại mà không cần rollback. | Xác minh tương thích với code cũ và tác động lock/storage. |
| Schema contract | Xóa cột, đổi kiểu, bỏ index/constraint. | Có thể khó hoặc không đảo ngược. | Chỉ thực hiện sau compatibility gate; chuẩn bị forward-fix/restore. |
| Data update | Bulk update hoặc backfill. | Có thể đảo nếu lưu đủ giá trị cũ và mapping. | Snapshot, before-image, transaction boundary và reconciliation. |
| Data deletion | Xóa record/object. | Chỉ khôi phục được nếu backup/versioning còn. | Backup/PITR, retention, legal hold và kế hoạch replay giao dịch mới. |
| External side effect | Charge payment, gửi email, webhook. | Không thể thu hồi trực tiếp trong nhiều trường hợp. | Idempotency, provider reference và compensation. |
| Identity/security change | Rotate key, revoke credential, đổi policy. | Có thể không quay lại an toàn nếu secret cũ đã bị lộ. | Recovery credential, key lifecycle và quy trình break-glass. |
| Queue/stream change | Reset offset, replay event, đổi schema. | Có thể replay nếu retention và checkpoint đủ. | Offset, event ID, idempotency và kiểm soát duplicate. |

### 2.1. Ma trận reversibility

Với từng bước, ghi một trong các trạng thái:

- **Reversible:** có thể khôi phục chính xác trạng thái trước đó bằng thao tác đã thử.
- **Conditionally reversible:** có thể đảo ngược nếu thỏa điều kiện, ví dụ chưa có giao dịch mới hoặc còn log cần thiết.
- **Compensatable:** không thể đưa lịch sử về y nguyên nhưng có thể tạo giao dịch bù và đối soát.
- **Irreversible:** không có phương án đảo ngược an toàn; cần tránh, giảm phạm vi hoặc có quyết định chấp nhận rủi ro trước khi chạy.

Không đánh dấu một thao tác là reversible chỉ vì có nút “Undo” hoặc lệnh `revert`. Cần xác định chính xác dữ liệu và side effect mà lệnh đó không bao phủ.

### 2.2. Xác định điểm không thể quay lui

Một số bước tạo ra trạng thái không còn tương thích với phiên bản cũ. Ví dụ contract migration xóa field cũ, rotate key làm credential cũ mất hiệu lực, hoặc đối tác đã xử lý payment. Đánh dấu rõ điểm này trong change plan.

Nếu có bước irreversible, phải có gate riêng: xác minh backup/recovery, data owner approval, business owner acceptance, kiểm tra điều kiện trước chạy và phương án forward recovery. Không đưa bước đó vào cùng một batch không có điểm dừng với các thao tác reversible.

## 3. Xác định trạng thái mục tiêu khi hoàn tác

“Quay về trạng thái trước” cần được mô tả bằng những thuộc tính có thể kiểm tra. Nếu không, nhóm có thể hoàn tác artifact nhưng vẫn để cấu hình, dữ liệu hoặc dependency ở trạng thái mới.

### 3.1. Thành phần của trạng thái an toàn

Tùy change, trạng thái mục tiêu có thể bao gồm:

- Artifact/version/digest của application, worker và job.
- Configuration revision và effective values quan trọng.
- Feature flag và runtime switch.
- Infrastructure/IaC revision, network policy và scaling parameters.
- Database schema version và data checkpoint.
- Queue/stream offset, consumer group và backlog state.
- Secret/certificate/key version và quyền truy cập.
- DNS/service discovery/load balancer routing.
- Dependency version, endpoint và quota.
- SLI/SLO, business invariant và trạng thái giao dịch.

Không phải mọi thành phần đều cần quay về revision cũ. Có trường hợp giữ credential mới đã rotate hoặc giữ schema mở rộng là an toàn hơn. Hãy xác định target cho từng lớp thay vì khôi phục mù quáng toàn bộ snapshot.

### 3.2. Baseline trước thay đổi

Ghi nhận trạng thái trước change để so sánh:

| Nhóm | Baseline gợi ý |
|---|---|
| Release | Release ID, source commit, artifact digest, replica count. |
| Configuration | Config revision, feature flags, secret/key references, effective config. |
| Infrastructure | IaC commit, resource inventory, network/route policy, capacity. |
| Database | Schema version, migration history, row count/aggregate, backup ID, LSN/GTID nếu có. |
| Async processing | Queue depth/age, consumer offset, DLQ count, oldest event age. |
| Service health | Availability, latency, error rate, saturation, dependency health. |
| Business | Transaction count, state distribution, reconciliation totals, critical workflow outcome. |

Baseline phải có timestamp/timezone, environment, scope, source và người thu thập. Nếu hệ thống tiếp tục nhận traffic, baseline là mốc so sánh chứ không phải trạng thái cần khôi phục tuyệt đối; cần phân biệt thay đổi hợp lệ phát sinh sau đó.

### 3.3. Checkpoint và recovery point

Checkpoint cho biết tiến trình đã thay đổi đến đâu; recovery point cho biết dữ liệu có thể khôi phục về mốc nào. Hai khái niệm cần được liên kết.

Ví dụ checkpoint có thể gồm migration version, batch ID, last committed key, event offset hoặc transaction sequence. Recovery point có thể là backup ID, snapshot ID hoặc PITR timestamp. Khi phải dừng, người trực cần biết batch nào đã commit, batch nào chưa rõ trạng thái và recovery point nào bao phủ các thay đổi đó.

## 4. Chọn cơ chế bảo vệ trước khi thao tác

Phương án hoàn tác phải dựa trên một điểm phục hồi thực sự có thể dùng. Chỉ có file backup hoặc snapshot status `completed` chưa chứng minh restore thành công.

### 4.1. Cơ chế theo loại tài sản

| Tài sản | Cơ chế bảo vệ/hoàn tác | Kiểm tra cần có |
|---|---|---|
| Application artifact | Giữ artifact immutable, release manifest và deployment revision trước. | Pull/deploy được đúng digest và tương thích runtime. |
| Configuration | Versioned config, IaC commit, snapshot metadata hoặc export policy. | Có thể áp dụng revision cũ và kiểm tra effective state. |
| Infrastructure | IaC state/plan, resource snapshot, backup config và access path dự phòng. | Revert không xóa nhầm resource/stateful data. |
| Database | Native backup, snapshot, PITR, transaction log và schema/data export phù hợp. | Restore/decrypt, integrity, chain continuity và RPO/RTO. |
| Object/file storage | Versioning, immutable backup, manifest/checksum và retention. | Có thể khôi phục object/version và quyền truy cập. |
| Queue/stream | Retention, offset/checkpoint, archive hoặc replay source. | Replay không gây duplicate và giữ ordering cần thiết. |
| Secret/key | Key version, recovery access, rotation record và escrow theo policy. | Restore path có quyền decrypt; không khôi phục secret đã bị compromise. |
| External system | Provider reference, idempotency key, audit và compensation procedure. | Tra cứu trạng thái và thực hiện bù có kiểm soát. |

### 4.2. Backup phải có scope và consistency phù hợp

Chọn full backup, incremental, snapshot, database-native backup hoặc PITR theo loại dữ liệu và yêu cầu phục hồi. Xác minh snapshot có application-consistent hay chỉ crash-consistent. Với database phân tán hoặc nhiều volume, cần điểm chụp nhất quán hoặc quy trình reconcile sau restore.

### 4.3. Kiểm tra khả năng restore

Trước thao tác rủi ro cao:

1. Xác nhận backup ID, timestamp, location, retention và scope.
2. Kiểm tra backup catalog và transaction log chain nếu dùng PITR.
3. Xác nhận key/decrypt permission và restore identity.
4. Kiểm tra dung lượng, network và recovery environment.
5. Restore thử hoặc tham chiếu restore rehearsal còn phù hợp.
6. Chạy integrity, consistency và business invariant.
7. Đo thời gian phục hồi so với RTO và điểm dữ liệu so với RPO.
8. Ghi rõ giới hạn hoặc dependency chưa được thử.

Nếu không thể restore thử trước change, cần đánh giá mức rủi ro và quyết định có thẩm quyền. Với thao tác xóa, data migration không đảo ngược hoặc service critical, không nên dựa vào một backup chưa có bằng chứng khôi phục phù hợp.

### 4.4. Bảo vệ bản sao

Backup/recovery copy cần quyền truy cập, mã hóa, retention và isolation phù hợp. Credential dùng để thực hiện change không nên tự ý xóa hoặc thay retention của mọi bản backup. Kiểm tra backup writer, restore operator, vault administrator và key administrator theo separation of duties.

## 5. Thiết kế trigger và điều kiện dừng

Kế hoạch phải xác định trước khi nào tiếp tục, khi nào pause và khi nào bắt đầu rollback/recovery. Nếu đợi đến lúc toàn bộ hệ thống hỏng mới quyết định, nhóm có thể mất thời gian quý giá hoặc vượt qua điểm không thể quay lui.

### 5.1. Nhóm rollback trigger

- Health/readiness check thất bại hoặc replica liên tục crash.
- Error rate, latency hoặc availability vượt guardrail/SLO.
- Dependency timeout, quota hoặc circuit breaker tăng bất thường.
- Data integrity, checksum, invariant hoặc reconciliation sai ngoài tolerance.
- Migration/schema compatibility không đạt.
- Queue age, consumer lag, retry hoặc DLQ vượt ngưỡng.
- Capacity headroom không đủ hoặc disk/WAL/connection sắp cạn.
- Security control bị vô hiệu hóa, credential lộ hoặc policy thay đổi trái phép.
- Thao tác vượt thời gian tối đa hoặc không còn đủ recovery buffer.
- Mất telemetry/checkpoint khiến không thể xác định trạng thái thực.

### 5.2. Trigger phải đo được

Không ghi “rollback nếu hệ thống bất ổn”. Hãy định nghĩa:

- Metric/log/event và nguồn dữ liệu.
- Scope: service, route, region, database, tenant hoặc batch.
- Ngưỡng, thời gian duy trì và baseline.
- Severity và người có quyền quyết định.
- Hành động ngay: pause, stop, isolate, rollback hay incident escalation.
- Điều kiện cho phép resume hoặc mở traffic lại.

Ví dụ minh họa: “Dừng wave tiếp theo nếu tỷ lệ lỗi checkout vượt 2% trong 5 phút hoặc p95 latency vượt 900 ms liên tục 5 phút; incident commander quyết định rollback application sau khi xác nhận trạng thái migration.” Các con số này không phải ngưỡng mặc định cho dịch vụ khác.

### 5.3. Phân biệt pause, abort và rollback

| Hành động | Mục đích | Ví dụ |
|---|---|---|
| Pause | Tạm ngừng mở rộng thay đổi để quan sát hoặc xử lý điều kiện. | Dừng rollout ở canary; không tạo batch mới. |
| Abort | Kết thúc thao tác hiện tại theo cơ chế an toàn. | Hủy job chưa commit hoặc dừng scheduler. |
| Rollback | Đưa thành phần về target trước đó. | Deploy artifact cũ hoặc áp dụng config revision cũ. |
| Restore/recovery | Khôi phục dữ liệu/tài nguyên hoặc tiến đến trạng thái nhất quán. | PITR database và replay giao dịch hợp lệ. |
| Forward-fix | Tiếp tục bằng bản sửa mới khi rollback không an toàn. | Sửa code tương thích schema hiện tại. |

Không terminate process hoặc kill query tùy tiện nếu chưa biết transaction/commit state. Runbook cần nói rõ cách pause scheduler, drain worker, cancel query, rollback transaction và xác nhận trạng thái.

## 6. Lập trình tự hoàn tác và dependency

Thứ tự phục hồi rất quan trọng. Nếu database schema không tương thích với application cũ, deploy application cũ trước có thể gây lỗi ghi dữ liệu. Nếu mở traffic trước khi queue consumer hoặc dependency ổn định, backlog có thể tăng trở lại.

### 6.1. Lập bản đồ dependency

Xác định:

- Producer/consumer và event schema.
- Application/API với database schema và stored procedure.
- Service với secret, certificate, identity provider và KMS.
- DNS, load balancer, ingress, firewall và service discovery.
- Cache, search index, read model và data pipeline.
- External provider: payment, email, identity, fulfillment.
- Scheduler, cron, worker và workflow engine.

### 6.2. Xác định thứ tự rollback

Tạo bảng từng bước, điều kiện trước/sau và dependency. Ví dụ với release ứng dụng có migration mở rộng:

1. Giữ traffic ở mức an toàn hoặc tạm dừng phần workflow bị lỗi.
2. Pause background job/consumer có thể tạo thêm dữ liệu không tương thích.
3. Xác minh schema hiện tại vẫn backward-compatible với artifact cũ.
4. Deploy artifact cũ bằng digest đã phê duyệt.
5. Áp dụng config/flag tương thích, giữ credential hợp lệ.
6. Kiểm tra database, queue, cache và dependency.
7. Chạy smoke test và đối soát nghiệp vụ.
8. Resume worker/consumer theo thứ tự dependency.
9. Mở traffic từng bước và theo dõi SLI/SLO.

Đây là ví dụ. Một thay đổi network có thể cần mở đường quản trị trước khi rollback firewall; một thay đổi database có thể cần PITR và replay trước khi deploy application. Thứ tự phải theo dependency thật của hệ thống.

### 6.3. Tránh rollback theo thứ tự ngược một cách máy móc

Đảo ngược danh sách deploy không đảm bảo khôi phục đúng. Có bước không thể đảo, bước phụ thuộc một bước khác và bước cần giữ lại. Với mỗi bước, ghi rõ `undo`, `retain`, `compensate` hoặc `forward-fix`, cùng điều kiện chuyển sang bước tiếp theo.

## 7. Xử lý dữ liệu và giao dịch phát sinh sau recovery point

Restore dữ liệu về thời điểm trước change có thể làm mất giao dịch hợp lệ phát sinh sau đó. Đây là một trong những rủi ro quan trọng nhất của phương án hoàn tác.

### 7.1. Ví dụ về mất dữ liệu mới

Giả sử database backup lúc 01:00. Change bắt đầu lúc 02:00, khách hàng tiếp tục tạo đơn đến 02:30 và nhóm phát hiện corruption lúc 02:35. Restore toàn bộ backup 01:00 sẽ xóa các đơn hợp lệ được tạo sau 01:00 nếu không có capture/replay.

Trước khi restore, xác định:

- Recovery point chính xác và transaction position.
- Các giao dịch hợp lệ sau recovery point.
- Có thể replay từ transaction log, event log hoặc nguồn chuẩn không.
- Có thể chọn lọc dữ liệu thay vì restore toàn bộ không.
- Side effect bên ngoài đã xảy ra và cần compensation nào.
- Data owner nào xác nhận reconciliation sau phục hồi.

### 7.2. Chiến lược bảo toàn dữ liệu mới

- **PITR đến thời điểm phù hợp:** chọn mốc trước lỗi, sau đó replay phần giao dịch hợp lệ nếu có thể.
- **Capture/replay:** lưu event/transaction sau recovery point và phát lại theo thứ tự, có idempotency.
- **Selective restore:** khôi phục bảng/partition/record cụ thể nếu engine và ứng dụng hỗ trợ an toàn.
- **Forward-fix:** giữ trạng thái hiện tại và sửa dữ liệu sai bằng migration/correction có kiểm soát.
- **Compensation:** tạo giao dịch bù cho side effect không thể xóa khỏi hệ thống ngoài.

Không phải mọi database đều hỗ trợ selective restore hoặc replay đơn giản. Phải thử phương án với schema và volume tương đương trước khi dựa vào nó.

### 7.3. Checkpoint và idempotency khi replay

Replay cần giữ event ID/idempotency key, offset/sequence và checkpoint đã commit. Consumer phải chống duplicate. Nếu không xác định một batch đã commit hay chưa, đối soát trước khi replay; không phát lại mù quáng.

### 7.4. Nguồn chuẩn và reconciliation

Sau restore/rollback, so sánh với system of record và các nguồn đối soát. Với giao dịch tiền tệ, so sánh theo currency và trạng thái; không cộng các đơn vị khác nhau. Với order/inventory, kiểm tra state transition, reservation và shipment. Với identity, xác minh account, permission và audit history.

## 8. Phương án hoàn tác theo nhóm thao tác

### 8.1. Application release

Chuẩn bị artifact cũ, immutable digest, deployment manifest, config revision và schema compatibility range. Sau khi deploy lại, xác minh toàn bộ replica/worker, smoke test, SLI/SLO và queue. Không giả định application rollback tự đảo migration.

### 8.2. Configuration/IaC change

Lưu revision trước, effective state, plan/diff và resource dependencies. Revert theo nguồn cấu hình có thẩm quyền; kiểm tra runtime đã reload và không có override từ environment/secret manager. Với network/identity change, duy trì break-glass path để tránh tự khóa quyền truy cập.

### 8.3. Database/schema migration

Xác định migration có transactional không, schema compatibility, data backfill state và point of no return. Với expand-and-contract, thường có thể rollback application trong giai đoạn expand nhưng không nên xóa schema mở rộng nếu code cũ vẫn hoạt động. Contract step cần forward recovery hoặc restore plan được phê duyệt.

### 8.4. Bulk data update/deletion

Lưu before-image, backup/PITR, predicate, affected row count, batch ID và checkpoint. Nếu update có thể đảo ngược, giữ giá trị cũ đủ để phục hồi. Với delete, xác minh retention/versioning và cách bảo toàn giao dịch mới. Chạy validation và reconciliation sau hoàn tác.

### 8.5. Network/security policy

Lưu policy hiện tại, rule order, dependency và đường quản trị dự phòng. Kiểm tra rollback không mở rộng quyền hoặc tái kích hoạt credential đã bị compromise. Với security patch rollback do regression, phải có compensating control và thời hạn thay thế.

### 8.6. Secret/certificate/key rotation

Không khôi phục secret cũ nếu secret đó bị lộ hoặc đã bị revoke. Xác định version hợp lệ, overlap window, client reload và trust chain. Key cần giữ khả năng decrypt dữ liệu cũ trong suốt backup retention; không xóa key cũ trước khi kiểm tra dependency.

### 8.7. Queue/stream/consumer change

Lưu consumer group offset, schema version, retention và DLQ state. Pause consumer khi cần; xác định event nào đã xử lý và side effect nào đã xảy ra. Replay theo batch có checkpoint, idempotency và rate limit.

### 8.8. Managed service/provider change

Kiểm tra provider rollback capability, maintenance window, snapshot/backup, API version, region dependency và SLA. Một số managed service không cho downgrade major version; trong trường hợp đó cần migration sang instance mới hoặc restore/rebuild.

## 9. Chuẩn bị người thực hiện, quyền và kênh điều phối

Phương án chỉ hữu ích nếu có người đủ quyền và biết cách thực hiện khi sự cố xảy ra.

### 9.1. Phân công vai trò

| Vai trò | Trách nhiệm trong hoàn tác |
|---|---|
| Change owner | Chuẩn bị kế hoạch, scope, target và bằng chứng trước change. |
| Operator | Thực hiện các bước đã phê duyệt và ghi lại kết quả. |
| Service owner | Chịu trách nhiệm về readiness và trạng thái dịch vụ. |
| Incident commander/change decision owner | Quyết định pause, rollback, restore hoặc forward-fix theo quyền hạn. |
| Data owner | Quyết định về dữ liệu, nguồn chuẩn, replay và reconciliation. |
| Security owner | Đánh giá rủi ro bảo mật, credential, key và compensating control. |
| Dependency owner | Hỗ trợ khôi phục hệ thống upstream/downstream. |
| Communications lead | Thông báo nội bộ/người dùng theo kế hoạch được duyệt. |

Một người có thể kiêm nhiều vai trò ở hệ thống nhỏ, nhưng quyền phê duyệt thao tác phá hủy hoặc chấp nhận residual risk cần tuân thủ separation of duties.

### 9.2. Kiểm tra quyền truy cập trước change

- Deployment identity có thể pull artifact target và cập nhật workload không?
- Restore identity có quyền đọc backup và decrypt bằng key phù hợp không?
- Operator có quyền truy cập console/cluster/database trong trường hợp SSO hoặc network chính gặp sự cố không?
- Có break-glass credential được bảo vệ và kiểm tra không?
- Quyền tạm thời có thời hạn và audit không?
- Có người thứ hai phê duyệt thao tác delete/restore/credential change khi policy yêu cầu không?

Không lưu password, private key hoặc token trong runbook. Chỉ tham chiếu secret manager và quy trình lấy quyền an toàn.

### 9.3. Kênh điều phối và thông báo

Change plan cần nêu incident bridge/channel, người cập nhật trạng thái, tần suất báo cáo, escalation và mẫu thông báo. Nếu thay đổi ảnh hưởng người dùng hoặc đối tác, xác định trước ai có quyền phát thông báo và nội dung nào đã được phê duyệt.

## 10. Rehearsal và kiểm tra phương án hoàn tác

Một phương án chưa từng được thực hiện có thể chứa bước thiếu, quyền không đủ hoặc thời gian ước lượng sai. Rehearsal giúp kiểm tra cả nội dung kỹ thuật lẫn khả năng phối hợp.

### 10.1. Các mức rehearsal

- **Tabletop:** đi qua từng bước và quyết định bằng kịch bản; phù hợp kiểm tra ownership, trigger và escalation.
- **Dry-run:** chạy validation, plan hoặc lệnh không ghi thay đổi nếu công cụ hỗ trợ.
- **Restore rehearsal:** khôi phục backup vào môi trường cô lập, xác minh integrity và application behavior.
- **Staging rollback:** thực hiện deploy/rollback với cấu hình gần production.
- **Game day/fault injection:** chủ động tạo lỗi có kiểm soát để kiểm tra trigger, stop và recovery.

### 10.2. Kịch bản nên thử

- Artifact target không pull được hoặc digest không khớp.
- Config rollback không áp dụng lên một số replica.
- Migration hoàn tất một phần và application cũ không tương thích.
- Restore cần key version cũ hoặc KMS endpoint khác region.
- Backup thiếu transaction log hoặc restore vượt RTO.
- Queue có event version mới và consumer cũ không parse được.
- Rollback firewall làm mất đường quản trị chính.
- Side effect payment đã xảy ra nhưng request bị timeout.
- Operator chính không khả dụng và cần dùng break-glass.
- Telemetry mất trong lúc change nên không xác định được trạng thái.

### 10.3. Đo thời gian phục hồi

Đo riêng:

- Time to detect: từ lúc điều kiện xảy ra đến lúc nhận biết.
- Time to decide: từ lúc nhận biết đến quyết định rollback/recovery.
- Time to execute: thời gian chạy các bước kỹ thuật.
- Time to validate: thời gian xác minh runtime, dữ liệu và nghiệp vụ.
- Time to restore traffic: thời gian mở lại traffic an toàn.

Tổng thời gian cần được so sánh với RTO/change window. Nếu restore mất 90 phút nhưng change plan chỉ dành 30 phút, phương án không đáp ứng mục tiêu. Cần giảm thời gian, thay chiến lược hoặc chấp nhận rõ ràng rủi ro còn lại.

### 10.4. Tiêu chí rehearsal đạt

- Người tham gia tìm được target và đúng runbook.
- Trigger và quyền quyết định được hiểu thống nhất.
- Artifact/config/data có thể khôi phục trong thời gian mục tiêu.
- Không có bước phá hủy ngoài dự kiến.
- Checkpoint và evidence đủ để biết trạng thái sau mỗi bước.
- Smoke test và business reconciliation đạt.
- Các gap được ghi owner và thời hạn xử lý.

## 11. Ví dụ phương án hoàn tác cho một release có migration

Giả sử Order Service chuẩn bị release mới. Release thêm cột `fulfillment_state`, backfill dữ liệu từ trạng thái cũ và chuyển một số worker sang event schema version 4. Kế hoạch cần giữ khả năng quay về application version trước trong giai đoạn đầu.

### 11.1. Phân loại các bước

| Bước | Thay đổi | Reversibility | Phương án |
|---|---|---|---|
| 1 | Thêm cột nullable và index mới. | Reversible/conditionally reversible. | Có thể giữ schema mở rộng; chỉ drop sau gate riêng. |
| 2 | Deploy application mới có thể đọc field cũ/mới. | Reversible. | Deploy artifact cũ nếu schema vẫn backward-compatible. |
| 3 | Backfill `fulfillment_state`. | Có điều kiện. | Checkpoint theo key range; giữ mapping/old value hoặc forward-fix. |
| 4 | Worker phát event version 4. | Compensatable/conditionally reversible. | Pause worker; consumer cũ chỉ resume khi event compatibility được xác nhận. |
| 5 | Contract field cũ. | Khó/irreversible. | Không chạy trong cùng change window; cần approval và recovery plan riêng. |

### 11.2. Trigger và gate

- Dừng rollout nếu error rate của workflow tăng vượt guardrail.
- Pause backfill nếu affected row count hoặc invariant không khớp.
- Dừng worker nếu DLQ/consumer lag tăng do schema version 4.
- Không rollback application nếu schema đã contract mà code cũ cần field bị xóa.
- Không mở traffic toàn phần khi reconciliation hoặc smoke test chưa đạt.

### 11.3. Trình tự hoàn tác

1. Incident commander xác nhận rollback trigger và mở incident record.
2. Giữ traffic hoặc tạm dừng workflow có lỗi; pause backfill/worker liên quan.
3. Ghi batch ID, last committed key, consumer offset và schema version.
4. Kiểm tra migration history và schema thực tế; xác nhận cột cũ vẫn tồn tại.
5. Deploy artifact cũ theo immutable digest.
6. Áp dụng config/feature flag tương thích; giữ secret hợp lệ.
7. Xác minh database read/write, queue schema và consumer compatibility.
8. Reconcile các record đã backfill; không xóa field mới nếu chưa cần.
9. Chạy smoke test và workflow test trên môi trường/traffic có kiểm soát.
10. Resume worker, mở traffic theo bước và theo dõi SLI/SLO.

### 11.4. Nếu contract step đã chạy

Nếu field cũ đã bị xóa, không cố deploy artifact cũ ngay. Giữ traffic ở trạng thái an toàn, đánh giá forward-fix để hỗ trợ schema hiện tại hoặc restore/PITR kèm replay giao dịch hợp lệ. Data owner quyết định cách xử lý dữ liệu; service owner xác nhận tương thích runtime; incident commander điều phối quyết định.

## 12. Mẫu kế hoạch hoàn tác

Một rollback plan nên là phần của change record và đủ chi tiết để người khác thực hiện. Mẫu sau minh họa các trường chính:

```yaml
change:
  id: CHG-OPS-006
  service: order-service
  environment: production
  owner: order-service-owner
  operator: release-oncall
  decision_owner: incident-commander
  scope:
    components:
      - application
      - configuration
      - database-schema
      - async-worker
    expected_duration_minutes: 45

baseline:
  release_id: order-2026.12.01.4
  artifact_digest: sha256:current-approved-digest
  config_revision: order-prod-config-83
  schema_version: 52
  backup_id: order-db-before-change
  recovery_point: "2026-12-01T01:00:00Z"
  consumer_offset_reference: order-events-checkpoint-981

rollback_target:
  release_id: order-2026.11.28.2
  artifact_digest: sha256:previous-approved-digest
  config_revision: order-prod-config-81
  schema_compatibility: "52 is backward-compatible with target release"
  feature_flags:
    new_fulfillment_flow: false

triggers:
  - signal: order_error_ratio
    condition: "> 2% for 5m"
    action: pause_and_assess
  - signal: data_invariant_failures
    condition: "> 0 critical violations"
    action: stop_and_escalate

steps:
  - order: 1
    action: pause_backfill_and_worker
    owner: data-platform-oncall
    verification: no_new_batch_or_event_is_started
  - order: 2
    action: verify_schema_compatibility
    owner: database-oncall
    verification: old_application_read_write_test
  - order: 3
    action: deploy_previous_artifact
    owner: release-oncall
    verification: all_replicas_match_target_digest
  - order: 4
    action: validate_data_and_business_flow
    owner: service-owner
    verification: reconciliation_and_smoke_test_pass

recovery:
  strategy: application_rollback_keep_expanded_schema
  restore_required: false
  forward_fix_fallback: true
  rto_minutes: 60
  rpo: "no committed order event loss"

approval:
  change_approved: true
  data_owner: approved
  service_owner: approved
  reviewed_at: "2026-12-01"
```

Đây là ví dụ cấu trúc, không phải lệnh thực thi. Digest, schema compatibility, threshold, owner, backup reference và RTO/RPO phải lấy từ hệ thống thực tế. Không ghi secret value, token hoặc dữ liệu cá nhân vào change record.

## 13. Evidence cần có cho ORR và change approval

| Nhóm | Bằng chứng | Reviewer cần xác minh |
|---|---|---|
| Change scope | Change record, thành phần, dependency và blast radius. | Phạm vi thay đổi được hiểu và phê duyệt. |
| Reversibility | Ma trận reversible/conditional/compensatable/irreversible. | Không giả định thao tác không thể đảo ngược là rollback được. |
| Baseline | Artifact, config, schema, data, queue và SLI trước change. | Có trạng thái trước để đối chiếu. |
| Recovery copy | Backup/snapshot/PITR ID, timestamp, key và retention. | Điểm phục hồi tồn tại và phù hợp. |
| Restore readiness | Restore test, integrity, consistency và RTO/RPO. | Có thể phục hồi thực tế. |
| Rollback target | Immutable digest, config revision và compatibility matrix. | Target có thể triển khai và tương thích. |
| Trigger/stop | Metric, threshold, hold duration, owner và action. | Biết khi nào pause/rollback. |
| Step sequence | Runbook, dependency order, operator và verification. | Thứ tự thao tác an toàn và có thể thực hiện. |
| Data recovery | Checkpoint, transaction position, replay/compensation. | Giao dịch hợp lệ sau recovery point được xử lý. |
| Access | IAM/RBAC, break-glass, restore identity và approval. | Người trực có quyền cần thiết và có audit. |
| Rehearsal | Tabletop/dry-run/restore/game day record. | Phương án đã được diễn tập. |
| Validation | Smoke test, SLI/SLO, data invariant và reconciliation. | Trạng thái sau hoàn tác đạt yêu cầu. |
| Handover | Residual risk, owner, finding và communication record. | Công việc còn lại có người chịu trách nhiệm. |

Evidence cần có nguồn, timestamp/timezone, environment, change ID, asset/digest, người thực hiện, reviewer và giới hạn. Không đính kèm secret hoặc bản dump dữ liệu nhạy cảm; dùng metadata, aggregate hoặc sample đã masking.

## 14. Điều kiện nghiệm thu cho phương án hoàn tác

| ID | Điều kiện nghiệm thu | Bằng chứng |
|---|---|---|
| RBP-REV-01 | Mỗi bước thay đổi được phân loại theo khả năng đảo ngược và có phương án tương ứng. | Reversibility matrix và change plan. |
| RBP-BASE-02 | Baseline và checkpoint trước change có thể truy xuất. | Release/config/schema/data/queue baseline record. |
| RBP-TGT-03 | Rollback target được định danh và còn khả dụng. | Artifact digest, config revision và registry/reference check. |
| RBP-DATA-04 | Backup/recovery point phù hợp, có key và restore path đã xác minh. | Backup inventory, restore rehearsal và integrity evidence. |
| RBP-TRG-05 | Trigger và stop criteria đo được, có owner và escalation. | Alert/query, threshold rationale và runbook. |
| RBP-SEQ-06 | Trình tự rollback xét đến dependency và compatibility. | Dependency map và step-by-step procedure. |
| RBP-ASYNC-07 | Queue, event, replay và external side effect có cách xử lý. | Offset/checkpoint, idempotency và compensation plan. |
| RBP-ACCESS-08 | Operator có quyền phù hợp, break-glass và approval hoạt động. | Access review, test và audit record. |
| RBP-TEST-09 | Phương án được rehearsal ở mức phù hợp với rủi ro. | Tabletop/dry-run/restore/game day result. |
| RBP-VAL-10 | Có smoke test, SLI/SLO và data reconciliation sau hoàn tác. | Validation report và owner sign-off. |
| RBP-OPS-11 | Owner, communication, residual risk và handover được xác định. | Change record, incident contact và follow-up list. |

Ngưỡng, RTO/RPO và mức rehearsal phải dựa trên criticality, SLO, data sensitivity và chính sách tổ chức. Không lấy giá trị minh họa trong bài làm cấu hình chung. Change chỉ sẵn sàng khi phương án phù hợp với đúng artifact, dữ liệu, dependency và môi trường production.

## 15. Những lỗi thường gặp

**Chỉ ghi “rollback bằng cách deploy bản trước”.** Có thể bỏ sót config, schema, worker, queue và side effect. Liệt kê toàn bộ thành phần thay đổi.

**Không phân biệt rollback với restore.** Deploy lại code không khôi phục dữ liệu đã xóa. Chọn đúng cơ chế theo từng tài sản.

**Dựa vào backup chưa từng restore.** Backup có thể thiếu log, key hoặc catalog. Xác minh restore path và integrity.

**Không lưu artifact/config revision trước change.** Không biết target chính xác hoặc cấu hình cũ đã thay đổi. Lưu immutable reference và effective state.

**Đảo ngược mọi bước theo thứ tự ngược.** Dependency và điểm không thể quay lui có thể yêu cầu trình tự khác. Lập dependency map và gate.

**Rollback application sau khi schema đã contract.** Code cũ có thể không đọc/ghi được. Xác định compatibility và point of no return.

**Restore toàn bộ database mà không bảo toàn giao dịch mới.** Có thể mất đơn hàng/thanh toán hợp lệ. Dùng PITR, capture/replay hoặc forward-fix có kiểm soát.

**Bỏ qua side effect ngoài hệ thống.** Payment, email hoặc webhook không tự biến mất khi rollback. Dùng provider reference và compensation.

**Không kiểm tra quyền phục hồi.** Khi incident xảy ra, operator không có quyền decrypt hoặc deploy target. Test access trước change.

**Trigger mơ hồ hoặc không có người quyết định.** Nhóm tranh luận trong lúc outage. Ghi threshold, owner và escalation trước.

**Không dành thời gian recovery buffer.** Change window hết trước khi xác minh. Ước lượng và diễn tập toàn bộ thời gian phục hồi.

**Không thử phương án.** Runbook có thể thiếu bước hoặc dùng lệnh đã lỗi thời. Rehearsal và cập nhật sau mỗi lần thử.

## 16. Checklist thực hành trước khi thực hiện thao tác

- [ ] Change record nêu rõ mục tiêu, phạm vi, owner, operator và decision owner.
- [ ] Dependency và blast radius đã được lập bản đồ.
- [ ] Mỗi bước được phân loại reversible, conditionally reversible, compensatable hoặc irreversible.
- [ ] Điểm không thể quay lui được đánh dấu và có approval riêng.
- [ ] Baseline artifact, config, infrastructure, schema, data, queue và business state đã được ghi.
- [ ] Rollback target có immutable reference và còn khả dụng.
- [ ] Backup/snapshot/PITR phù hợp, có key, retention và restore path được xác minh.
- [ ] Checkpoint, transaction boundary và cách xác định trạng thái commit đã rõ.
- [ ] Trigger/stop criteria có metric, threshold, duration, owner và action.
- [ ] Trình tự rollback xét dependency, schema compatibility và side effect.
- [ ] Có chiến lược bảo toàn giao dịch hợp lệ sau recovery point.
- [ ] Queue/event replay có offset, idempotency, rate limit và checkpoint.
- [ ] External side effect có provider reference và compensation procedure.
- [ ] Operator có quyền deploy/restore/decrypt; break-glass được kiểm tra.
- [ ] Communication channel, escalation và người cập nhật trạng thái được xác định.
- [ ] Rehearsal phù hợp với criticality đã hoàn tất hoặc gap được chấp nhận có thẩm quyền.
- [ ] Ước lượng rollback, validation và traffic recovery nằm trong mục tiêu thời gian.
- [ ] Có smoke test, SLI/SLO, integrity check và business reconciliation sau hoàn tác.
- [ ] Evidence, residual risk và handover owner được định nghĩa.

Một phương án hoàn tác sẵn sàng khi nhóm biết chính xác thay đổi nào có thể đảo ngược, target nào cần khôi phục, dữ liệu và side effect nào cần giữ hoặc bù, điều kiện nào buộc phải dừng và ai có quyền quyết định. Kế hoạch phải được kiểm tra bằng rehearsal phù hợp, gắn với baseline/checkpoint có thể truy xuất và kết thúc bằng xác minh kỹ thuật lẫn nghiệp vụ. Nhờ đó, người trực có thể phục hồi có kiểm soát và bàn giao trạng thái rõ ràng khi thao tác làm thay đổi hệ thống gặp sự cố.
