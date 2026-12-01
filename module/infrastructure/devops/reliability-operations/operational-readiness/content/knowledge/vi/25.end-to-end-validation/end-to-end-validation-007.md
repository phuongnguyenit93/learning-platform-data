# Diễn tập triển khai, quay lui, khôi phục dữ liệu và chuyển đổi dự phòng

Một dịch vụ có pipeline triển khai tự động, bản backup mới và một region dự phòng vẫn chưa chắc sẵn sàng production. Pipeline có thể deploy được nhưng không thể quay lui khi schema đã thay đổi; backup có thể tồn tại nhưng không restore được trong thời gian mục tiêu; replica có thể được promote nhưng dữ liệu chưa nhất quán; traffic có thể chuyển sang region khác nhưng credential, queue hoặc capacity ở đó chưa sẵn sàng. Những khả năng này chỉ được chứng minh khi đội ngũ thực hiện diễn tập có kiểm soát và xác minh kết quả ở cấp hệ thống lẫn hành trình nghiệp vụ.

Diễn tập triển khai, quay lui, khôi phục dữ liệu và chuyển đổi dự phòng là hoạt động kiểm chứng end-to-end các đường thay đổi và phục hồi quan trọng trước khi dịch vụ được đưa vào production. Bài diễn tập phải xác định mục tiêu, phạm vi, điều kiện an toàn, người chịu trách nhiệm, tiêu chí thành công, bằng chứng cần thu thập và cách dừng khi có rủi ro. Nó cần bao gồm cả technical recovery như pod/database/region healthy và business recovery như người dùng hoàn tất giao dịch, dữ liệu đúng và các tác vụ tồn đọng được xử lý.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, đây là một phần trọng yếu của kiểm chứng tổng thể trước bàn giao. Module học đánh giá mức sẵn sàng vận hành từ ownership, SLI/SLO và năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố; do đó việc diễn tập phải chứng minh đội vận hành có thể triển khai thay đổi an toàn, nhận biết khi cần quay lui, khôi phục dữ liệu trong RTO/RPO và chuyển traffic sang failure domain khác mà vẫn bảo toàn hành trình nghiệp vụ. Operational Readiness Review (ORR) cần dựa trên kết quả diễn tập, timeline, metrics, data validation và action items có owner.

## 1. Mục tiêu và phạm vi của diễn tập end-to-end

### 1.1. Bốn năng lực cần kiểm chứng

| Năng lực | Câu hỏi cần trả lời | Bằng chứng điển hình |
|---|---|---|
| Deployment | Có thể đưa đúng phiên bản vào đúng môi trường theo quy trình được duyệt không? | Release record, artifact/version, rollout status, health và business SLI |
| Rollback/roll-forward | Có thể dừng rollout và trở về trạng thái an toàn khi thay đổi gây lỗi không? | Trigger, decision log, rollback result, compatibility và post-check |
| Data recovery | Có thể phục hồi dữ liệu tới recovery point phù hợp và xác minh tính toàn vẹn không? | Backup/PITR restore, RPO measurement, reconciliation và business invariants |
| Failover/failback | Có thể chuyển dịch vụ sang failure domain dự phòng rồi quay về an toàn không? | Traffic routing, fencing, replication, capacity, journey validation và failback evidence |

Các năng lực liên quan chặt chẽ nhưng không thay thế nhau. Một rollback ứng dụng không khôi phục dữ liệu đã bị thay đổi; restore database không tự động chuyển traffic; failover region không chứng minh có thể failback mà không ghi đè dữ liệu mới.

### 1.2. Phân biệt kiểm thử đơn lẻ và diễn tập end-to-end

Kiểm thử một script restore hoặc một lệnh rollback chỉ xác minh một phần. Diễn tập end-to-end kiểm tra chuỗi công việc thực tế: người trực nhận tín hiệu, mở incident/change record, xác định quyền, thực hiện thao tác theo runbook, quan sát telemetry, xác minh kết quả, cập nhật stakeholder và bàn giao ngoại lệ.

Một diễn tập có thể giới hạn trong môi trường staging hoặc sandbox nếu production exercise không phù hợp. Tuy nhiên, môi trường cần đủ tương đồng về kiến trúc, dữ liệu đại diện, quyền, tooling và failure mode để kết quả có ý nghĩa. Mọi khác biệt với production phải được ghi rõ.

### 1.3. Xác định mục tiêu đo được

Trước khi diễn tập, nêu mục tiêu cụ thể, ví dụ:

- Deploy phiên bản mới theo canary, dừng rollout khi error budget burn vượt ngưỡng và hoàn tất rollback trong thời gian mục tiêu.
- Restore database từ backup/PITR đạt RPO yêu cầu, kiểm tra schema, row count và invariant nghiệp vụ.
- Failover sang region dự phòng, phục vụ lại critical journey trong RTO, giữ dữ liệu nhất quán và tránh split-brain.
- Failback về region chính sau khi ổn định mà không mất write mới hoặc tạo duplicate side effect.

Không dùng mục tiêu chung chung như “xác nhận DR hoạt động”. Mục tiêu phải nêu điều kiện bắt đầu, kết thúc, số liệu và owner xác nhận.

### 1.4. Chọn scope và giới hạn blast radius

Xác định service, environment, region, tenant, data set, dependency và traffic class nằm trong scope. Đánh dấu rõ thành phần không được tác động. Với production drill, chọn phạm vi nhỏ, có guardrail, người giám sát và stop condition được phê duyệt. Không thử một thao tác phá hủy trên dữ liệu thật chỉ để chứng minh runbook.

## 2. Chuẩn bị kế hoạch và điều kiện an toàn

### 2.1. Xác định owner và vai trò

Một bài diễn tập cần có:

- **Exercise Lead:** điều phối mục tiêu, timeline, phạm vi và quyết định dừng.
- **Service Owner:** xác nhận hành trình nghiệp vụ, SLI/SLO và mức chấp nhận rủi ro.
- **Technical/Operations Lead:** dẫn dắt triển khai, rollback, restore hoặc failover.
- **Data Owner/DBA:** xác nhận recovery point, source of truth, consistency và reconciliation.
- **Platform/Network Owner:** điều phối infrastructure, routing, DNS, identity và capacity.
- **Incident Commander/Change Coordinator:** điều phối khi diễn tập gắn với incident hoặc change lớn.
- **Observer/Scribe:** ghi timeline, evidence, deviations và quyết định.
- **Communications Lead:** cập nhật người tham gia và stakeholder theo kế hoạch.

Một người có thể kiêm vai trò trong bài nhỏ, nhưng trách nhiệm và người thay thế phải được nêu rõ. Người quan sát không nên đồng thời là người duy nhất thực thi mọi thao tác.

### 2.2. Preconditions

Trước khi bắt đầu, xác nhận:

- Change/exercise record và approval còn hiệu lực.
- Runbook, artifact, script và configuration version đúng.
- Backup, snapshot, replication và recovery credential có thể truy cập.
- Monitoring, alert, log, trace và audit pipeline hoạt động.
- Người thực hiện có quyền đúng scope, có expiry và có approver dự phòng.
- Capacity, quota, network, certificate và dependency đã sẵn sàng.
- Có kênh liên lạc, escalation và stop authority.
- Không có incident/change xung đột làm thay đổi giả định.
- Có phương án khôi phục chính exercise environment nếu bài tập thất bại.

Nếu precondition quan trọng không đạt, hoãn hoặc thu hẹp bài tập. Không tiếp tục chỉ vì lịch diễn tập đã được đặt.

### 2.3. Guardrail và stop condition

Định nghĩa điều kiện dừng trước khi thực hiện, ví dụ:

- User-facing error rate hoặc latency vượt ngưỡng đã thống nhất.
- SLI/SLO burn rate vượt giới hạn.
- Replication lag hoặc data loss estimate vượt RPO.
- Có dấu hiệu split-brain, dual-writer hoặc traffic tới cả hai failure domain.
- Queue backlog, DLQ hoặc duplicate side effect tăng bất thường.
- Audit/monitoring mất khả năng quan sát thao tác.
- Scope thực tế vượt phạm vi được phê duyệt.
- Người chịu trách nhiệm không thể xác nhận trạng thái dữ liệu hoặc rollback.

Stop condition phải đo được và gắn với người có quyền dừng. Khi dừng, ghi rõ trạng thái hiện tại, hành động đã commit và bước an toàn tiếp theo.

### 2.4. Phân biệt game day, tabletop và live exercise

- **Tabletop:** mô phỏng tình huống bằng kịch bản và evidence được cung cấp theo từng bước; phù hợp kiểm tra vai trò, quyết định và thông tin.
- **Game day:** tạo lỗi hoặc thay đổi có kiểm soát trong môi trường đại diện để quan sát phản ứng.
- **Live recovery exercise:** thực hiện một phần hoặc toàn bộ quy trình restore/failover trong môi trường thực tế hoặc gần production, với guardrail chặt.

Chọn hình thức theo mức rủi ro và mục tiêu. Tabletop không chứng minh thời gian restore thực tế; live exercise không tự động chứng minh người tham gia hiểu vai trò và communication. Có thể kết hợp nhiều hình thức.

## 3. Xây dựng tiêu chí thành công và RTO/RPO

### 3.1. RTO ở cấp thành phần và hành trình

RTO (Recovery Time Objective) là thời gian mục tiêu để khôi phục dịch vụ hoặc chức năng tới trạng thái đã định nghĩa. Cần ghi rõ:

- Thời điểm bắt đầu tính: phát hiện, khai báo incident hay bắt đầu outage.
- Điều kiện kết thúc: component healthy, traffic phục vụ hay business journey hoàn tất.
- Phạm vi: một component, một region hay toàn bộ hành trình.
- Cửa sổ ổn định cần duy trì trước khi tuyên bố phục hồi.

Nên phân biệt technical restore time, traffic restore time, journey restore time và backlog/data recovery time. API healthy không có nghĩa backlog đã xử lý xong hoặc người dùng đã nhận kết quả đúng.

### 3.2. RPO và recovery point thực tế

RPO (Recovery Point Objective) xác định lượng dữ liệu có thể mất tối đa, thường biểu diễn bằng khoảng thời gian. Diễn tập cần đo recovery point thực tế: timestamp transaction/event cuối cùng có thể xác minh sau restore hoặc failover.

Đừng chỉ ghi “backup chạy thành công”. Cần xác minh backup có thể restore, dữ liệu có đủ, transaction log/PITR có áp dụng đúng và các event/side effect bên ngoài có được đối soát hay không.

### 3.3. Tiêu chí nghiệp vụ

Mỗi bài diễn tập cần có ít nhất một business journey đại diện với:

- Trigger và completion condition.
- Business key/correlation reference để theo dõi.
- Trạng thái hợp lệ tại các bước trung gian.
- Invariant dữ liệu cần giữ.
- Deadline hoặc thời gian hoàn tất mục tiêu.
- Điều kiện partial/degraded recovery nếu có.

Ví dụ, với journey đặt hàng, cần xác minh đơn hàng được tạo, tồn kho được giữ, payment state được xác định và fulfillment event được phát. HTTP 200 hoặc pod ready không phải tiêu chí hoàn tất.

### 3.4. Bảng tiêu chí đo lường

| Chỉ số | Cách đo | Tiêu chí ví dụ cần tùy biến |
|---|---|---|
| Deployment duration | Từ bắt đầu rollout đến hoàn tất validation | Trong cửa sổ change đã duyệt |
| Rollback duration | Từ quyết định rollback đến trạng thái an toàn | Không vượt mục tiêu rollback |
| RTO | Từ mốc outage/declaration đến completion condition | Đạt RTO đã thống nhất |
| RPO | Chênh lệch giữa recovery point và thời điểm sự cố | Không vượt RPO |
| Journey completion rate | Journey hoàn tất hợp lệ / journey đủ điều kiện | Trở lại SLO hoặc degraded target được duyệt |
| Data mismatch | Bản ghi/invariant không khớp sau restore/failover | Không có mismatch chưa được phân loại/owner |
| Backlog drain time | Từ khi mở xử lý tới khi backlog về ngưỡng | Đạt deadline và capacity mục tiêu |
| Failback stability | SLI sau khi quay về failure domain chính | Duy trì ổn định trong cửa sổ xác minh |

Con số cụ thể phải xuất phát từ business impact, SLO, capacity và policy của dịch vụ; không lấy ví dụ trong tài liệu làm cam kết mặc định.

## 4. Diễn tập triển khai an toàn

### 4.1. Kiểm tra artifact và release provenance

Trước rollout, xác minh artifact/version, source revision, build provenance, image digest, configuration, migration và approval. Đảm bảo đúng artifact đã qua kiểm thử và không bị thay đổi sau khi phê duyệt.

Ghi lại:

- Version hiện tại và version đích.
- Artifact digest hoặc immutable reference.
- Config/feature flag version.
- Database/schema compatibility requirement.
- Deployment window và người chịu trách nhiệm.
- Health, SLI và business validation trước rollout.

### 4.2. Chọn chiến lược triển khai

| Chiến lược | Cách hoạt động | Điểm cần diễn tập |
|---|---|---|
| Rolling | Thay instance theo từng nhóm | Capacity trong lúc mixed versions, readiness và rollback |
| Blue-green | Dựng môi trường mới rồi chuyển traffic | Data/schema compatibility, routing và giữ môi trường cũ |
| Canary | Mở traffic nhỏ trước khi mở rộng | Chọn cohort đại diện, threshold và tự động dừng |
| Feature flag | Deploy code nhưng bật chức năng theo nhóm | Flag ownership, dependency và trạng thái khi flag service lỗi |
| Region/zone rollout | Triển khai từng failure domain | Isolation, traffic distribution và capacity còn lại |

Không có một chiến lược phù hợp cho mọi service. Chọn dựa trên kiến trúc, statefulness, dữ liệu, khả năng tương thích và mức độ ảnh hưởng.

### 4.3. Kiểm tra trước và trong rollout

Trước khi deploy, xác nhận baseline SLI/SLO, error budget, capacity, dependency health, queue age và database replication. Trong rollout, theo dõi:

- Error rate và latency theo version/cohort.
- Readiness, restart, saturation và resource pressure.
- Database connection, lock, replication lag và migration status.
- Queue publish/consume rate, retry và DLQ.
- Business journey completion và invariant.
- Provider errors và external dependency latency.

Một release có thể healthy ở instance mới nhưng làm sai dữ liệu hoặc tăng lỗi ở downstream. Validation cần đi qua hành trình đại diện.

### 4.4. Mixed-version compatibility

Trong rolling hoặc blue-green deployment, version cũ và mới có thể cùng hoạt động. Kiểm tra schema, event, API và cache compatibility giữa các version. Ưu tiên expand-and-contract cho schema thay đổi có breaking risk:

1. Mở rộng schema để hỗ trợ cả format cũ và mới.
2. Deploy consumer/reader tương thích.
3. Chuyển producer/writer theo giai đoạn.
4. Xác minh dữ liệu và telemetry.
5. Chỉ loại bỏ format cũ sau khi không còn consumer phụ thuộc.

Nếu migration không tương thích, rollback application có thể không an toàn. Kế hoạch triển khai phải nói rõ điểm không thể quay lại (point of no return).

### 4.5. Go/no-go và mở rộng traffic

Đặt điều kiện go/no-go trước khi rollout. Canary chỉ mở rộng khi error/latency, saturation và business SLI nằm trong ngưỡng. Nếu metric thiếu hoặc monitoring không hoạt động, không coi “không thấy lỗi” là bằng chứng thành công.

## 5. Diễn tập quay lui và roll-forward

### 5.1. Khi nào rollback

Rollback phù hợp khi version mới gây regression và trạng thái trước vẫn tương thích với dữ liệu/cấu hình hiện tại. Trigger cần rõ, ví dụ:

- Error rate tăng vượt ngưỡng trong thời gian xác định.
- Critical journey completion giảm.
- Latency hoặc saturation vượt giới hạn.
- Có lỗi correctness hoặc security đã xác nhận.
- Canary không đạt tiêu chí sau số lần quan sát đã định.

Không chờ root cause đầy đủ nếu tác động đang tăng và rollback là hành động an toàn đã được phê duyệt.

### 5.2. Rollback không phải lúc nào cũng khả thi

Rollback có thể nguy hiểm nếu:

- Schema mới đã được ghi dữ liệu mà version cũ không hiểu.
- Event mới đã được publish tới consumer cũ.
- Data migration đã xóa hoặc biến đổi thông tin không thể đảo ngược.
- Credential/certificate cũ đã bị revoke.
- Side effect bên ngoài đã xảy ra.
- Config mới cần thiết cho version hiện tại hoặc đã thay đổi semantics.

Kế hoạch cần xác định điểm không thể quay lại và cách xử lý khi đã vượt điểm đó.

### 5.3. Roll-forward

Roll-forward triển khai một bản sửa mới để đưa hệ thống tới trạng thái an toàn khi rollback không khả thi hoặc rủi ro hơn. Nó cần review, test nhanh, approval phù hợp, canary và tiêu chí dừng. Không dùng roll-forward như lý do bỏ kiểm soát vì đang có incident.

### 5.4. Diễn tập rollback

Một bài tập rollback nên xác minh:

1. Alert hoặc tiêu chí phát hiện regression.
2. Người có quyền ra quyết định và người thực thi.
3. Artifact/config version trước đó có sẵn và xác định đúng.
4. Schema/event compatibility cho version quay lại.
5. Traffic được chuyển theo thứ tự an toàn.
6. Health, SLI và business journey được kiểm tra sau rollback.
7. Queue/backlog và side effect được xử lý.
8. Timeline, decision log và thông báo được ghi.

Đo thời gian từ quyết định đến trạng thái an toàn, không chỉ thời gian pipeline chạy xong.

### 5.5. Feature flag và kill switch

Feature flag có thể giảm blast radius nhanh nếu chức năng mới gây lỗi. Diễn tập việc tắt flag, xác minh trạng thái cache/propagation và kiểm tra hành trình cũ. Kill switch phải có owner, quyền, audit và điều kiện bật lại; không nên tạo một công tắc không ai chịu trách nhiệm.

## 6. Diễn tập backup và khôi phục dữ liệu

### 6.1. Phân biệt backup, snapshot, replication và archive

- **Backup:** bản sao dữ liệu phục vụ phục hồi tại một thời điểm hoặc theo chuỗi.
- **Snapshot:** trạng thái storage/database tại thời điểm nhất định, tùy nền tảng có thể crash-consistent hoặc application-consistent.
- **Replication:** sao chép thay đổi sang hệ thống khác; có thể sao chép cả lỗi hoặc xóa nhầm.
- **Archive:** lưu trữ dài hạn, thường có mục tiêu retention/compliance khác với recovery nhanh.

Replication không thay thế backup. Snapshot không chứng minh restore được. Archive có thể không đáp ứng RTO nếu thời gian lấy dữ liệu dài.

### 6.2. Xác định recovery point

Chọn backup/snapshot/PITR point phù hợp và ghi:

- Timestamp, timezone và consistency boundary.
- Database/schema version và encryption key dependency.
- Transaction log/binlog/WAL range cần áp dụng.
- Dữ liệu nằm ngoài database như object, queue hoặc provider reference.
- RPO dự kiến và cách đo thực tế.

Nếu restore nhiều data store, cần xác định một recovery point nhất quán giữa chúng hoặc có quy trình reconciliation để xử lý chênh lệch.

### 6.3. Restore trong môi trường cô lập

Restore test nên bắt đầu trong môi trường cô lập với access, network và credential phù hợp. Xác minh:

1. Backup có thể đọc và giải mã.
2. Restore hoàn tất và database/service khởi động.
3. Schema/version tương thích với ứng dụng.
4. Row count, key range, checksum hoặc aggregate phù hợp.
5. Referential integrity và business invariants đạt.
6. Ứng dụng có thể đọc/ghi trong test scope.
7. Event/outbox/queue có thể tiếp tục theo kế hoạch.

Không kết nối restore environment tới provider production hoặc gửi notification/charge thật. Dùng credential và endpoint test đã được phê duyệt.

### 6.4. Point-in-time recovery (PITR)

PITR cho phép phục hồi tới thời điểm trước lỗi nếu log/transaction history còn đủ. Diễn tập cần xác định timestamp mục tiêu, cách xử lý timezone, transaction cuối cùng được bao gồm và dữ liệu phát sinh sau recovery point.

Sau PITR, các giao dịch sau mốc phục hồi có thể cần replay hoặc đối soát. Không tự động phát lại toàn bộ event nếu side effect bên ngoài có thể đã xảy ra.

### 6.5. Data validation sau restore

Kiểm tra ở nhiều cấp:

- **Storage/technical:** database mở, index và replication state hợp lệ.
- **Structural:** schema, constraints, foreign key và partition đầy đủ.
- **Record-level:** business key, timestamp, version và trạng thái.
- **Aggregate:** count, sum, checksum và phân bố theo trạng thái.
- **Business:** invariant như tổng tiền, inventory balance, payment/order relationship.
- **Downstream:** outbox, event, search index, cache và provider state được đối chiếu.

Không chỉ kiểm tra số lượng tổng. Hai tập dữ liệu có cùng count vẫn có thể chứa các bản ghi khác nhau hoặc trạng thái sai.

### 6.6. Đo restore time và RPO thực tế

Ghi thời điểm bắt đầu, các bước chờ, thời gian restore, validation, mở service và hoàn tất business journey. Tính RPO từ dữ liệu cuối cùng có thể xác minh, không phải timestamp của file backup. So sánh với mục tiêu và ghi gap.

## 7. Diễn tập chuyển đổi dự phòng (failover)

### 7.1. Xác định failure domain

Failover có thể xảy ra giữa instance, zone, region, cluster, account hoặc provider. Xác định failure domain nào được giả định đã mất và những thành phần dùng chung vẫn có thể là điểm lỗi: identity, DNS, network, control plane, secrets, artifact registry, broker hoặc provider.

Một region dự phòng không độc lập nếu cả hai region phụ thuộc vào cùng một control plane hoặc credential service đang lỗi.

### 7.2. Active-passive và active-active

| Mô hình | Đặc điểm | Rủi ro cần kiểm tra |
|---|---|---|
| Active-passive | Một site phục vụ chính, site khác chờ nhận tải | Promotion, replication lag, warm-up và capacity |
| Active-active | Nhiều site cùng phục vụ traffic | Conflict, consistency, routing, duplicate và split-brain |
| Pilot light | Một phần nền tảng được giữ sẵn, scale khi cần | Provisioning time, quota và dependency startup |
| Warm standby | Site dự phòng chạy ở mức capacity thấp | Scale-up, cache warm-up và traffic ramp |

Không có mô hình nào tự động tốt hơn. Chọn theo RTO/RPO, chi phí, semantics dữ liệu và khả năng vận hành.

### 7.3. Fencing và ngăn split-brain

Trước khi chuyển quyền ghi, cần bảo đảm primary cũ không tiếp tục nhận write ngoài dự kiến. Fencing có thể dựa trên lease, epoch/term, quorum, network isolation hoặc cơ chế nền tảng. Chỉ đổi DNS hoặc load balancer không ngăn được writer cũ tiếp tục sửa dữ liệu.

Diễn tập phải xác minh chỉ writer hợp lệ có thể commit. Nếu không chứng minh được fencing, dừng failover hoặc giữ hệ thống ở chế độ read-only theo policy.

### 7.4. Capacity và dependency ở site dự phòng

Kiểm tra:

- Compute, memory, storage và network capacity.
- Quota cloud/provider và autoscaling limit.
- Database replica, replication lag và connection limit.
- Secrets, certificates, workload identity và access policy.
- DNS, routing, load balancer và health probes.
- Queue/broker, consumer concurrency và retention.
- Observability, paging và incident tooling.
- External provider allowlist, callback URL và region restriction.

Site dự phòng cần đủ capacity cho tải được cam kết. Nếu chỉ có thể phục vụ một phần, xác định thứ tự ưu tiên và degraded mode.

### 7.5. Chuyển traffic có kiểm soát

Failover nên theo các bước đã thử: xác nhận điều kiện kích hoạt, fencing/stop writer cũ, promote data service, xác minh dependency/config, mở một phần traffic, chạy synthetic/business journey, sau đó tăng traffic. Theo dõi error, latency, saturation, data consistency và queue.

DNS TTL và client cache có thể làm traffic chuyển không đồng thời. Cần đo traffic thực tế ở cả hai site, không chỉ nhìn cấu hình DNS đã cập nhật.

## 8. Diễn tập failback

### 8.1. Vì sao failback là một bài tập riêng

Sau failover, site dự phòng có thể đã nhận write mới. Site chính cũ có thể bị tụt dữ liệu, cấu hình khác hoặc đã được sửa trong lúc incident. Chuyển traffic về site cũ mà không đồng bộ và fencing đúng có thể làm mất write hoặc tạo hai nguồn dữ liệu cạnh tranh.

Failback cần được lập kế hoạch như một migration có kiểm soát, không phải thao tác đảo ngược DNS đơn giản.

### 8.2. Điều kiện trước failback

- Failure cause ở site chính đã được xử lý và ổn định.
- Site chính được kiểm tra security, configuration và capacity.
- Data source of truth hiện tại được xác định.
- Write mới ở site đang active đã replicate hoặc có kế hoạch chuyển.
- Replication direction và lag được đo.
- Fencing/leadership chuyển đổi đã được kiểm chứng.
- Traffic routing và cache/DNS propagation được tính đến.
- Rollback plan cho chính quá trình failback có sẵn.

### 8.3. Quy trình failback mẫu

1. Tuyên bố failback window và chỉ định owner/approver.
2. Xác minh site chính sẵn sàng và failure domain đã ổn định.
3. Đồng bộ dữ liệu từ site active sang site chính theo hướng được duyệt.
4. Đợi replication lag đạt ngưỡng và kiểm tra consistency.
5. Chuẩn bị fencing/leadership transfer để chỉ một writer active.
6. Chuyển một phần traffic và chạy synthetic/business validation.
7. Tăng traffic theo từng bước, theo dõi SLI/SLO và data state.
8. Xác nhận queue, scheduled jobs và consumer chỉ chạy đúng nơi.
9. Giữ site dự phòng ở trạng thái có thể phục hồi theo policy.
10. Đóng change, ghi evidence và cập nhật runbook.

### 8.4. Kiểm tra sau failback

Kiểm tra không có write bị mất hoặc duplicate, queue không bị xử lý hai lần, scheduled job không chạy đồng thời ở hai site, callback/webhook trỏ đúng endpoint và người dùng hoàn tất journey. Không giải phóng site dự phòng hoặc xóa recovery state ngay sau khi traffic đã chuyển.

## 9. Khôi phục queue, event và side effect

### 9.1. Xác định trạng thái message

Sau restore/failover, phân loại message theo trạng thái: chưa publish, đã publish chưa consume, đang xử lý, đã commit, retry, DLQ hoặc unknown outcome. Offset/checkpoint của broker và transaction state của consumer có thể không đồng bộ.

### 9.2. Idempotency và duplicate protection

Replay có thể phát lại side effect. Consumer cần stable event ID/idempotency key và trạng thái processed/inbox phù hợp. Với provider ngoài, tra operation reference trước khi gửi lại nếu kết quả lần trước không rõ.

### 9.3. Ordering và partition

Kiểm tra ordering key, sequence/version và partition ownership. Sau failover, consumer mới không được xử lý event cũ sau event mới theo cách làm lùi business state. Nếu không thể bảo đảm ordering, buffer hoặc reconciliation theo business key.

### 9.4. Backlog drain

Đo queue depth, oldest message age, publish/consume rate, retry và DLQ. Tăng concurrency có thể làm quá tải database/provider vừa phục hồi. Tăng tốc drain theo từng bước và theo dõi saturation, downstream rate limit và business completion.

### 9.5. Expired work và deadline

Không replay mọi message một cách mù quáng. Một task có thể đã quá deadline hoặc không còn hợp lệ sau khi trạng thái nghiệp vụ thay đổi. Xác định expiry policy, compensation và manual review trước khi redrive.

## 10. Xác minh hành trình nghiệp vụ đầu-cuối

### 10.1. Chọn synthetic transaction an toàn

Thiết kế test account/tenant và dữ liệu riêng để kiểm tra hành trình thật mà không tạo side effect lên khách hàng. Xác định cách cleanup hoặc đánh dấu dữ liệu test. Nếu không thể chạy synthetic end-to-end an toàn, dùng business validation có kiểm soát và ghi rõ giới hạn.

### 10.2. Kiểm tra completion condition

Với mỗi journey, xác minh:

- Trigger được tiếp nhận đúng.
- Trạng thái trung gian hợp lệ.
- Side effect quan trọng xảy ra đúng một lần hoặc theo semantics đã định.
- Dữ liệu giữa source và downstream nhất quán.
- Event/webhook được phát và xử lý.
- Người dùng hoặc consumer nhận kết quả cuối.
- Completion time nằm trong mục tiêu.

### 10.3. Business invariants

Ví dụ invariant:

- Tổng payment capture không vượt tổng số tiền đơn hàng được phép thu.
- Một reservation không được giải phóng hai lần.
- Mỗi order có tối đa một fulfillment action cho cùng version/intent.
- Event sequence không làm trạng thái nghiệp vụ lùi về version cũ.
- Tất cả transaction có trạng thái `UNKNOWN` đều được phân loại/đối soát.
- Số lượng tồn kho và số reservation phù hợp với quy tắc nghiệp vụ.

Invariant phải được business/data owner xác nhận. Không dùng một con số tổng hợp đơn giản thay cho kiểm tra quan hệ dữ liệu.

### 10.4. Partial và degraded recovery

Nếu chỉ một phần chức năng/region hoạt động, ghi rõ phạm vi, nhóm người dùng, hạn chế, thời hạn và điều kiện quay lại full mode. Không gọi là full recovery khi backlog, data mismatch hoặc critical journey còn chưa hoàn tất.

## 11. Observability trong suốt diễn tập

### 11.1. Timeline và evidence

Ghi mốc thời gian thống nhất cho:

- Exercise start, change/incident declaration.
- Deployment/rollback/restore/failover/failback decisions.
- Bắt đầu và kết thúc từng bước.
- Recovery point và replication state.
- Traffic shift và synthetic journey result.
- SLI/SLO recovery, backlog drain và reconciliation.
- Stop/resume, deviation và final decision.

Mỗi evidence cần nguồn, timestamp/timezone, phạm vi, người thu thập và link/reference. Không ghi secret hoặc payload nhạy cảm vào exercise log.

### 11.2. Dashboard tối thiểu

Dashboard nên hiển thị:

- Deployment version/cohort và rollout progress.
- Availability, error rate, latency và saturation.
- Database health, replication lag, recovery point và lock.
- Queue depth, oldest age, consumer lag, retry và DLQ.
- Traffic theo region/site và routing state.
- Dependency/provider latency, quota và error rate.
- Business journey completion, pending age và mismatch.
- RTO/RPO elapsed/actual so với mục tiêu.
- Backup/restore job status và validation result.

### 11.3. Alert và escalation

Kiểm tra alert có tới đúng primary/secondary, severity đúng và runbook link hoạt động. Diễn tập cần xác minh người trực acknowledge, chỉ định IC và gọi đúng owner. Nếu alert không được nhận hoặc dashboard stale, ghi là finding; không bỏ qua vì bài tập vẫn hoàn thành bằng tay.

### 11.4. Đo thời gian thực tế

Đo từng bước thay vì chỉ ghi tổng thời gian: phát hiện, quyết định, approval, thao tác, validation, traffic restore, journey recovery và backlog/data completion. Điều này giúp tìm bottleneck thực tế trong quy trình.

## 12. Kịch bản diễn tập tổng hợp

### 12.1. Kịch bản A – deployment gây regression và rollback

**Setup:** một release mới làm tăng lỗi ở một route hoặc cohort giới hạn.

**Thử nghiệm:** deploy canary, quan sát SLI, phát hiện threshold breach, chỉ định IC/Technical Lead, dừng rollout, quyết định rollback hoặc tắt feature flag, thực hiện và xác minh business journey.

**Bằng chứng:** version/cohort, alert, decision log, rollback duration, SLI trước/sau, data/queue state và communication.

### 12.2. Kịch bản B – database corruption hoặc thao tác xóa nhầm

**Setup:** một tập dữ liệu đại diện bị sai hoặc mất trong môi trường cô lập.

**Thử nghiệm:** xác định recovery point, restore backup/PITR, kiểm tra schema, key, invariant, replay transaction/event hợp lệ và reconcile downstream.

**Bằng chứng:** backup reference, restore duration, recovery timestamp, RPO thực tế, mismatch report và business validation.

### 12.3. Kịch bản C – region outage và failover

**Setup:** giả lập mất region chính hoặc một failure domain thiết yếu.

**Thử nghiệm:** xác nhận incident, fencing writer cũ, promote replica, xác minh identity/secrets/network, chuyển traffic theo giai đoạn, chạy synthetic journey và xử lý backlog.

**Bằng chứng:** failover timeline, replication lag, fencing proof, traffic split, RTO, journey SLI và data consistency.

### 12.4. Kịch bản D – failback sau khi site chính phục hồi

**Setup:** site chính hoạt động lại nhưng dữ liệu mới nhất đang nằm ở site dự phòng.

**Thử nghiệm:** đồng bộ dữ liệu, xác minh replication, chuẩn bị fencing/leadership transfer, chuyển traffic canary, kiểm tra event/cron ownership và hoàn tất failback.

**Bằng chứng:** replication direction/lag, writer identity, traffic timeline, duplicate/loss check và SLI sau failback.

### 12.5. Kịch bản E – dependency phục hồi nhưng backlog còn tồn

**Setup:** provider hoặc broker đã khỏe nhưng queue backlog và giao dịch unknown vẫn còn.

**Thử nghiệm:** phân loại message, kiểm tra idempotency/ordering/deadline, replay theo giới hạn, reconciliation side effect và xác minh journey completion.

**Bằng chứng:** queue age, retry/DLQ, replay rate, mismatch, completion rate và thời gian drain.

### 12.6. Kết hợp kịch bản

Sau khi từng đường cơ bản được chứng minh, tổ chức có thể kết hợp deployment regression với region degradation hoặc restore sau migration. Chỉ kết hợp khi các guardrail và người tham gia đã sẵn sàng; không làm bài tập phức tạp tới mức không thể xác định nguyên nhân của một failure trong chính exercise.

## 13. Quy trình điều phối một bài diễn tập

### Trước diễn tập

1. Xác định mục tiêu, scope, scenario và success criteria.
2. Đánh giá risk, blast radius, data sensitivity và approval.
3. Chỉ định Exercise Lead, owners, executors, observers và stop authority.
4. Kiểm tra runbook, access, artifact, backup, monitoring và communications.
5. Chụp baseline SLI/SLO, data state, queue và capacity.
6. Thông báo stakeholder và xác định lịch/rollback window.

### Trong diễn tập

1. Mở exercise/incident record và ghi timestamp bắt đầu.
2. Xác nhận preconditions và go/no-go.
3. Thực hiện từng bước theo runbook và checkpoint.
4. Ghi evidence, quyết định, deviation và thời gian.
5. Theo dõi guardrail; dừng nếu stop condition xảy ra.
6. Chạy business validation và data reconciliation.
7. Xác nhận trạng thái full/degraded/partial recovery.

### Sau diễn tập

1. Khôi phục exercise environment và thu hồi quyền tạm.
2. Xác minh không còn traffic, job hoặc credential thử nghiệm.
3. Tổng hợp RTO/RPO và các mốc thời gian.
4. Đối chiếu mục tiêu, evidence và gaps.
5. Tổ chức debrief theo hướng blameless.
6. Tạo action items có owner, priority, due date và acceptance criteria.
7. Cập nhật runbook, dashboard, alert và ORR evidence.
8. Diễn tập lại phần quan trọng sau khi khắc phục.

## 14. Runbook và mẫu kế hoạch diễn tập

### 14.1. Mẫu exercise plan

```yaml
recovery_exercise:
  id: <exercise-id>
  service: <service-name>
  scenario: <deployment-rollback-data-restore-failover-failback>
  environment: <isolated-staging-or-approved-production-scope>
  exercise_lead: <person-or-role>
  service_owner: <owner>
  technical_lead: <owner>
  data_owner: <owner>
  observer: <person-or-role>
  objectives:
    - <measurable-objective>
  scope:
    components: <component-list>
    regions: <region-list>
    journeys: <critical-journey-list>
    exclusions: <explicitly-excluded-scope>
  targets:
    rto: <duration>
    rpo: <duration>
    journey_completion: <target>
  preconditions:
    - <backup-access-monitoring-approval>
  guardrails:
    stop_conditions:
      - <measurable-condition>
  steps:
    - id: S1
      action: <action>
      owner: <person-or-role>
      expected_result: <result>
      evidence: <evidence-reference>
  recovery_validation:
    data_integrity: <validation-reference>
    business_journey: <synthetic-or-business-check>
  communications: <channel-and-cadence>
  findings: <action-tracker-reference>
```

### 14.2. Mẫu kết quả diễn tập

| Trường | Nội dung cần ghi |
|---|---|
| Exercise ID | Mã diễn tập và scenario |
| Scope | Service, environment, region, data và journey |
| Actual timeline | Timestamp từng bước và decision |
| RTO target/actual | Mốc bắt đầu, completion condition và thời gian thực tế |
| RPO target/actual | Recovery point và data gap đo được |
| Deployment/rollback | Version, artifact, trigger và kết quả |
| Failover/failback | Traffic, writer/fencing, replication và stability |
| Data validation | Count, key, checksum, invariant, reconciliation |
| Business validation | Journey completion, latency và trạng thái người dùng |
| Deviations | Khác biệt so với runbook và nguyên nhân |
| Findings | Mức độ, owner, deadline và acceptance criteria |
| Decision | Pass, conditional pass hoặc fail theo tiêu chí đã định nghĩa |

## 15. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| Deployment | Release artifact, version, canary policy, go/no-go và validation | Diễn tập deploy và dừng rollout khi threshold breach |
| Rollback | Trigger, previous artifact, compatibility, timing và post-check | Thực hiện rollback/roll-forward trong môi trường đại diện |
| Backup/restore | Backup inventory, retention, encryption, restore log và recovery point | Restore thật và kiểm tra data integrity |
| RTO/RPO | Target, cách đo và actual từ exercise | So sánh timestamp/recovery point với mục tiêu |
| Failover | Failure domain, fencing, replication, traffic shift và capacity | Diễn tập failover có business journey validation |
| Failback | Data sync, writer transfer, traffic ramp và fallback | Diễn tập quay về site chính, kiểm tra loss/duplicate |
| Data integrity | Source of truth, invariant, reconciliation và unknown outcomes | Đối chiếu business key, aggregate và downstream state |
| Queue recovery | Offset/checkpoint, idempotency, ordering, DLQ và replay | Replay có giới hạn và xác minh side effect |
| Observability | Dashboard, alert, logs, traces, audit và paging | Xác nhận alert route và evidence đầy đủ |
| Roles/runbooks | Owner, IC, executor, verifier, escalation và runbook | Người trực khác thực hiện tabletop |
| Communications | Internal/customer update, cadence và approver | Mô phỏng outage và thông báo trạng thái |
| Exercise governance | Plan, approvals, observer notes, results và action tracker | Review kết quả với service/platform/business owners |

### 15.1. Tiêu chí sẵn sàng

Khả năng triển khai và phục hồi có thể được xem là sẵn sàng khi:

- Có kế hoạch triển khai, go/no-go, canary và tiêu chí dừng rõ.
- Artifact/version trước và sau có thể xác định; compatibility và point of no return được hiểu.
- Rollback hoặc roll-forward đã được diễn tập, có owner và validation.
- Backup/PITR có thể restore; RPO thực tế được đo và data integrity được xác minh.
- Failover có fencing, replication, capacity, routing và business validation.
- Failback có data sync, writer transfer và kiểm tra không mất/duplicate dữ liệu.
- Queue/event replay có idempotency, ordering, deadline và reconciliation.
- RTO/RPO và journey completion đạt mục tiêu hoặc gaps được chấp nhận chính thức.
- Dashboard/alert/paging hoạt động trong exercise và evidence được lưu.
- Runbook có thể được người trực khác thực hiện; role/approval/escalation rõ.
- Findings có owner, deadline, priority và acceptance criteria.
- Các hành động tạm, credential, traffic và test data được dọn/thu hồi sau diễn tập.

Nếu backup chưa từng được restore, failover chưa kiểm tra fencing hoặc rollback chưa xác minh compatibility, không nên kết luận năng lực phục hồi đã sẵn sàng chỉ từ tài liệu thiết kế.

## 16. Checklist trước production

### Kế hoạch và an toàn

- [ ] Có mục tiêu đo được, scope và explicit exclusions.
- [ ] Có Exercise Lead, owners, approvers, executors, verifiers và stop authority.
- [ ] Có approval/change record, communications và escalation.
- [ ] Preconditions, baseline, monitoring và recovery environment đã sẵn sàng.
- [ ] Stop conditions định lượng và người có quyền dừng đã xác định.

### Deployment và rollback

- [ ] Artifact/version/config đúng và có provenance.
- [ ] Chiến lược rolling/blue-green/canary phù hợp kiến trúc.
- [ ] Mixed-version/schema/event compatibility đã kiểm tra.
- [ ] Trigger rollback, point of no return và roll-forward plan rõ.
- [ ] Rollback/feature flag đã diễn tập và có business validation.

### Data recovery

- [ ] Backup/PITR được kiểm tra về access, encryption, retention và restore.
- [ ] Recovery point và RPO thực tế được đo.
- [ ] Schema, key, aggregate và business invariant được xác minh.
- [ ] Event/queue/provider side effect có replay/reconciliation policy.
- [ ] Có xử lý unknown outcome, duplicate và partial restore.

### Failover/failback

- [ ] Failure domain và dependency dùng chung đã được xác định.
- [ ] Fencing ngăn writer cũ và split-brain đã được thử.
- [ ] Region/site dự phòng có capacity, secrets, identity, network và observability.
- [ ] Traffic shift có canary/ramp và stop condition.
- [ ] Failback có data sync, writer transfer và post-check.

### Xác minh và đóng diễn tập

- [ ] Critical business journey hoàn tất trong tiêu chí.
- [ ] SLI/SLO, RTO/RPO, backlog và reconciliation được xác minh.
- [ ] Timeline, decision log và evidence có nguồn/timestamp.
- [ ] Quyền tạm, traffic thử, job và test data được xử lý sau diễn tập.
- [ ] Findings có owner/deadline và có quyết định readiness rõ.

## 17. Những sai lầm thường gặp

**Chỉ kiểm tra pipeline deploy xanh.** Pipeline thành công không chứng minh business journey, dữ liệu hoặc downstream hoạt động. Kiểm tra SLI và hành trình đại diện.

**Giả định rollback luôn khả thi.** Schema/data/side effect có thể đã vượt point of no return. Diễn tập compatibility và roll-forward.

**Coi backup job thành công là restore sẵn sàng.** Backup có thể hỏng, thiếu key hoặc không đáp ứng RTO. Thực hiện restore và validation định kỳ.

**Đo RPO bằng timestamp backup.** RPO là recovery point dữ liệu có thể xác minh, có thể cần transaction log và đối soát. Đo actual data point.

**Failover chỉ đổi DNS.** Writer cũ có thể tiếp tục nhận ghi và DNS cache có thể giữ traffic. Kiểm tra fencing, routing và traffic thực tế.

**Không diễn tập failback.** Site chính quay lại không có nghĩa dữ liệu mới đã được đồng bộ. Kiểm tra replication direction, writer transfer và duplicate/loss.

**Mở consumer ngay sau restore.** Message cũ có thể tạo side effect lặp hoặc sai thứ tự. Kiểm tra idempotency, ordering, deadline và replay rate.

**Chỉ xác minh component health.** Pod/database/broker healthy chưa chứng minh hành trình nghiệp vụ hoàn tất. Chạy synthetic/business validation.

**Không có stop condition.** Bài tập có thể gây tác động vượt scope. Định lượng guardrail và trao quyền dừng cho người được chỉ định.

**Không ghi lại thời gian và evidence.** Không thể so sánh RTO/RPO hoặc chứng minh cải thiện. Ghi timeline và nguồn dữ liệu xuyên suốt.

**Kết thúc drill mà không thu hồi quyền/test artifact.** Temporary access, traffic route hoặc test data có thể còn tồn tại. Có bước cleanup và verifier.

## 18. Duy trì năng lực kiểm chứng tổng thể

Khả năng triển khai và phục hồi thay đổi khi kiến trúc, dữ liệu, schema, cloud platform, provider, region hoặc SLO thay đổi. Mỗi thay đổi đáng kể cần đánh giá lại deployment strategy, rollback compatibility, backup/restore, failover/failback và business validation. Không dựa mãi vào kết quả diễn tập cũ nếu failure domain hoặc dependency đã thay đổi.

Thiết lập lịch diễn tập theo criticality và rủi ro. Các hành trình quan trọng nên được kiểm chứng thường xuyên hơn; diễn tập sau thay đổi lớn, sau incident nghiêm trọng hoặc khi phát hiện backup/replication/alerting có gap. Luân phiên người thực hiện để bảo đảm runbook không chỉ hoạt động với tác giả.

Theo dõi xu hướng RTO/RPO thực tế, rollback duration, failover time, journey recovery time, backlog drain time, data mismatch và action item closure. Dùng kết quả để điều chỉnh capacity, automation, quyền, runbook và thiết kế hệ thống. Nếu mục tiêu không đạt, quyết định rõ cần giảm scope, bổ sung kiểm soát hay chấp nhận rủi ro ở cấp có thẩm quyền trước khi production.

Service owner chịu trách nhiệm readiness đầu-cuối; release owner quản lý deployment; data owner chịu trách nhiệm recovery point và integrity; platform/network owner quản lý failover/failback; operations/on-call team thực hiện runbook; security/IAM owner kiểm soát quyền và audit; business owner xác nhận completion condition và degraded mode; Exercise Lead tổng hợp bằng chứng và action items. Hồ sơ dịch vụ cần nêu owner, người thay thế, lịch diễn tập và nơi lưu kết quả.

Một dịch vụ chỉ có bằng chứng phục hồi đáng tin khi đội ngũ đã thực hiện các đường triển khai, quay lui, khôi phục dữ liệu và chuyển đổi dự phòng trong phạm vi được kiểm soát, đo được thời gian thực tế, xác minh được dữ liệu và hành trình nghiệp vụ, đồng thời xử lý các gap phát hiện. Diễn tập end-to-end biến kế hoạch phục hồi thành năng lực vận hành có thể kiểm tra và là cơ sở để quyết định bàn giao production an toàn.
