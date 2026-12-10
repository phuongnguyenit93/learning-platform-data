# Diễn tập failback và kết thúc trạng thái khẩn cấp

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt failover, failback và việc kết thúc trạng thái khẩn cấp trong quy trình disaster recovery.
- Xác định điều kiện để đưa workload từ môi trường phục hồi trở lại môi trường chính.
- Lập kế hoạch đồng bộ dữ liệu ngược, fencing nguồn ghi và chuyển quyền sở hữu một cách có kiểm soát.
- Kiểm tra tính nhất quán, giao dịch phát sinh trong thời gian DR và các sai lệch cần reconciliation trước cutover.
- Thiết kế điểm dừng, tiêu chí rollback và phương án giữ dịch vụ ổn định nếu failback thất bại.
- Diễn tập chuyển traffic, xác minh SLI/SLO, RTO/RPO và thu thập bằng chứng kết thúc incident.
- Đóng trạng thái khẩn cấp khi dịch vụ, dữ liệu, vận hành và quyền kiểm soát đã trở lại trạng thái được phê duyệt.

## 1. Failover, failback và kết thúc trạng thái khẩn cấp

Trong một sự cố lớn, dịch vụ có thể được chuyển từ môi trường chính sang môi trường phục hồi (DR site, secondary region hoặc recovery cluster). Quá trình chuyển sang môi trường dự phòng được gọi là **failover**. Sau khi môi trường chính đã được sửa chữa và đủ điều kiện tiếp nhận workload, tổ chức có thể chuyển dịch vụ trở lại. Quá trình này được gọi là **failback**.

Failback không đơn giản là bật lại máy chủ cũ hoặc đổi DNS về địa chỉ ban đầu. Trong thời gian DR, người dùng và hệ thống phụ thuộc có thể đã tạo dữ liệu mới tại môi trường phục hồi. Môi trường chính có thể đã lỗi thời, còn thiếu transaction, cấu hình khác hoặc vẫn chứa tiến trình cũ có khả năng ghi. Nếu chuyển traffic quá sớm, dữ liệu mới có thể bị mất, bị ghi đè hoặc hai môi trường cùng nhận ghi dẫn tới split-brain.

Ba khái niệm cần tách biệt:

- **Failover:** chuyển dịch vụ khỏi môi trường bị lỗi sang môi trường có thể phục vụ.
- **Failback:** chuyển quyền phục vụ và ghi dữ liệu từ môi trường DR trở lại môi trường đích ban đầu hoặc môi trường chính đã được khôi phục.
- **Kết thúc trạng thái khẩn cấp:** xác nhận các điều kiện vận hành, dữ liệu, bảo mật, nhân sự và quy trình đã đủ ổn định để đóng chế độ incident/DR và quay lại quản trị thông thường.

Có thể failback kỹ thuật thành công nhưng vẫn chưa đủ điều kiện đóng trạng thái khẩn cấp. Ví dụ, traffic đã trở về môi trường chính nhưng reconciliation còn giao dịch chưa rõ kết quả, cảnh báo chưa được phục hồi hoặc quyền truy cập break-glass chưa được thu hồi. Ngược lại, tổ chức có thể tiếp tục chạy ổn định tại DR site trong một thời gian và đóng giai đoạn ứng phó khẩn cấp mà chưa failback ngay, nếu chính sách và kiến trúc cho phép.

## 2. Vì sao failback cần một kế hoạch riêng

Sau failover, môi trường DR thường trở thành nơi ghi dữ liệu có thẩm quyền trong một khoảng thời gian. Môi trường chính có thể đã được sửa nhưng dữ liệu tại đó thường cũ hơn. Một số hệ thống có thể đã bị tái tạo, nâng cấp hoặc thay đổi cấu hình trong lúc khôi phục.

Các rủi ro thường gặp khi failback:

- **Mất dữ liệu mới:** transaction phát sinh tại DR không được đồng bộ ngược trước khi chuyển về môi trường chính.
- **Split-brain:** môi trường chính cũ và DR cùng nhận ghi vì fencing hoặc routing chưa dứt khoát.
- **Replication sai chiều:** cấu hình replication vẫn theo hướng cũ hoặc hai chiều ngoài dự kiến.
- **Ghi đè dữ liệu:** bản sao cũ được promote hoặc đồng bộ theo hướng làm mất dữ liệu mới hơn.
- **Sai khác schema/config:** môi trường chính chạy phiên bản ứng dụng, database hoặc schema không tương thích.
- **Side effect trùng:** event, job, webhook, payment hoặc message bị replay khi cả hai môi trường cùng xử lý.
- **Traffic quay lại quá nhanh:** DNS, connection pool, client cache hoặc session vẫn trỏ tới endpoint cũ.
- **Khả năng rollback không rõ:** không có điểm quay lại nếu cutover thất bại sau khi bắt đầu ghi tại môi trường chính.

Vì vậy, failback cần được lập kế hoạch như một thay đổi có rủi ro cao, với owner, điều kiện tiên quyết, cửa sổ thực hiện, bước xác minh, quyết định go/no-go và phương án dừng rõ ràng.

## 3. Xác định mô hình failback và nguồn dữ liệu có thẩm quyền

Trước khi lên lịch, xác định kiến trúc đang sử dụng:

| Mô hình | Đặc điểm | Điểm cần chú ý khi failback |
| --- | --- | --- |
| Active-passive | Một site phục vụ ghi; site còn lại dự phòng. | Sau failover, DR thường là writer duy nhất. Phải đồng bộ dữ liệu mới ngược về site chính trước khi chuyển writer. |
| Pilot light / warm standby | Một phần hạ tầng DR luôn sẵn sàng, capacity được mở rộng khi cần. | Kiểm tra capacity, phiên bản và cấu hình trước khi đưa workload trở lại site chính. |
| Active-active | Nhiều site cùng phục vụ traffic hoặc ghi theo partition. | Cần semantics conflict resolution, ownership theo partition và quy tắc cutover rõ; không giả định có một nguồn ghi duy nhất. |
| Backup/restore site | Môi trường được dựng từ backup khi có sự cố. | Có thể cần restore/copy dữ liệu ngược, xác minh backup chain, key và thời điểm consistency. |

### 3.1 Ghi rõ writer hiện tại

Trong suốt thời gian DR, phải biết chính xác thành phần nào đang có quyền ghi:

- Database primary/leader hoặc shard owner.
- Object storage bucket/region nhận ghi.
- Message broker producer và consumer đang hoạt động.
- Scheduler, cron job, workflow worker và batch process.
- Dịch vụ ngoài có thể tạo side effect như payment, email hoặc webhook.

Một sơ đồ kiến trúc có thể ghi “DR site là writer” nhưng thực tế một worker cũ tại site chính vẫn chạy. Hãy xác minh bằng runtime state, network policy, database role, lease/fencing token và audit log, không chỉ dựa vào tài liệu.

### 3.2 Chọn đích failback

Đích failback không nhất thiết phải là phần cứng hoặc region ban đầu. Nếu môi trường cũ chưa ổn định hoặc đã lỗi thời, có thể chọn một môi trường chính mới được dựng lại. Quyết định cần dựa trên capacity, failure domain, khả năng vận hành và mục tiêu phục hồi.

Ghi rõ:

- Nguồn đang phục vụ và nhận ghi.
- Đích dự kiến nhận traffic và quyền ghi.
- Phiên bản ứng dụng, database và schema ở hai phía.
- Hướng replication trước, trong và sau cutover.
- Các thành phần cần chuyển riêng như object, broker, scheduler và secret.

## 4. Điều kiện tiên quyết trước khi bắt đầu failback

Không bắt đầu chỉ vì site chính đã “online”. Cần kiểm tra các nhóm điều kiện sau.

### 4.1 Sức khỏe và năng lực của môi trường đích

- Nguyên nhân sự cố ban đầu đã được xử lý hoặc được cô lập để không tái diễn.
- Compute, network, storage, DNS, KMS, IAM và monitoring hoạt động.
- Database/cluster ở trạng thái có thể nhận dữ liệu đồng bộ và có capacity phù hợp.
- Phiên bản ứng dụng, schema, migration và extension tương thích với nguồn đang phục vụ.
- Backup, snapshot và recovery path của cả hai phía có thể truy cập.
- Security policy, certificate, secret và service identity còn hợp lệ.
- Capacity đủ cho traffic dự kiến, bao gồm burst và background workload.

### 4.2 Dữ liệu và replication

- Xác định dữ liệu nào đã thay đổi trong thời gian DR.
- Kiểm tra replication direction, lag, error và khả năng resume.
- Xác định consistency point hoặc watermark tại từng nguồn.
- Có kế hoạch đồng bộ database, object storage, message/event và metadata.
- Có cơ chế đối chiếu transaction đã xác nhận và giao dịch unknown.
- Có quy tắc xử lý dữ liệu phát sinh đồng thời hoặc conflict trong mô hình multi-writer.

### 4.3 Vận hành và quyền kiểm soát

- Có incident/recovery commander hoặc người có thẩm quyền ra quyết định go/no-go.
- Owner cho database, application, network, security và business validation đã sẵn sàng.
- Runbook, communication channel và escalation path được cập nhật.
- Thời gian maintenance/cutover được thông báo theo quy trình.
- Break-glass access và quyền ghi được quản lý, audit và thu hồi đúng lúc.
- Có tiêu chí rollback và người có quyền kích hoạt.

## 5. Fencing: bảo đảm chỉ có writer được phép

Fencing là biện pháp ngăn một môi trường hoặc tiến trình cũ tiếp tục ghi sau khi quyền sở hữu đã chuyển đi. Đây là điều kiện quan trọng để tránh split-brain.

Các cách fencing có thể gồm:

- Tắt hoặc revoke quyền ghi của database primary cũ.
- Network policy/firewall chặn writer cũ tới storage hoặc database.
- Thu hồi lease và cấp fencing token/generation mới.
- Dừng scheduler, consumer và background worker tại site không còn là writer.
- Dùng cơ chế cluster quorum/leader election có epoch hoặc term tăng đơn điệu.
- Đổi credential hoặc role ghi theo quy trình kiểm soát.

Không chỉ dựa vào DNS để fencing. Client có thể cache DNS, giữ connection pool lâu hoặc truy cập endpoint trực tiếp. Fencing cần được thực thi tại lớp có thể từ chối write thực tế, ví dụ database role, storage policy hoặc fencing token được kiểm tra ở nơi nhận thao tác.

### 5.1 Kiểm tra fencing trước và sau cutover

Trước khi chuyển writer:

1. Xác định tất cả nguồn có khả năng ghi ở DR và site chính.
2. Dừng hoặc drain worker không còn được phép ghi.
3. Thu hồi quyền writer cũ hoặc làm cho fencing token cũ không còn hợp lệ.
4. Gửi một phép thử write có kiểm soát tới nguồn không còn là writer và xác nhận bị từ chối.
5. Xác nhận writer hiện tại duy nhất bằng database role/epoch và audit.

Sau khi chuyển writer, lặp lại phép kiểm tra với phía cũ. Một node cũ vừa khởi động lại không được tự nhận quyền writer dựa trên trạng thái lưu cục bộ.

## 6. Đồng bộ dữ liệu ngược về môi trường chính

### 6.1 Reverse replication

Trong failover active-passive, replication thường chạy từ site chính sang DR trước sự cố. Sau failover, hướng dữ liệu cần được đảo: DR là nguồn mới, site chính là đích cần bắt kịp.

Quy trình tổng quát:

1. Xác nhận DR là nguồn dữ liệu có thẩm quyền hiện tại.
2. Chuẩn bị site chính làm replica/target, không cho nhận ghi nghiệp vụ.
3. Kiểm tra schema, database version, replication slot/log retention và network.
4. Thiết lập replication từ DR về site chính theo quy trình được hỗ trợ.
5. Theo dõi lag, throughput, error và log retention.
6. Đưa dữ liệu tới consistency point đã chọn.
7. Tạm dừng hoặc giới hạn ghi trong cửa sổ cutover nếu cần để đạt final sync.
8. Xác minh watermark và đối chiếu dữ liệu trước khi chuyển writer.

Không khởi động replication ngược bằng cách sao chép thư mục dữ liệu đang hoạt động hoặc tự đảo chiều cấu hình mà chưa hiểu semantics của database. Dùng công cụ và quy trình được hỗ trợ cho engine/version cụ thể.

### 6.2 Dữ liệu không nằm trong database

Failback thường cần nhiều hơn database replication:

- Object storage và file version.
- Message broker, topic, partition offset và consumer checkpoint.
- Search index hoặc materialized view.
- Workflow state, scheduler, job cursor và outbox.
- Secret, certificate, key reference và policy.
- Cấu hình runtime, feature flag và service discovery.

Với dữ liệu có thể tái tạo, xác định nguồn và thời gian rebuild. Với dữ liệu không thể tái tạo, phải có copy/reconciliation. Không giả định database và object storage được đồng bộ nguyên tử nếu kiến trúc không cung cấp cơ chế đó.

### 6.3 Kiểm soát replication lag

Replication lag cần được đo theo đúng semantics của hệ thống: bytes, transaction count, log position, thời gian hoặc offset. Một con số “lag = 0” ở metric có thể chỉ là metric chưa cập nhật hoặc chỉ phản ánh một partition.

Trước cutover, xác định:

- Watermark cuối cùng đã gửi và đã apply.
- Lỗi/gap trong transaction log hoặc replication stream.
- Số transaction đang in-flight.
- Event và object chưa được đồng bộ.
- Tác động tới RPO nếu cần dừng ghi để final sync.

Nếu không thể đạt consistency point trong thời gian dự kiến, dừng cutover và đánh giá lại. Không chuyển writer chỉ để bám lịch nếu dữ liệu chưa được chứng minh đầy đủ.

## 7. Reconciliation và xử lý conflict

### 7.1 Đối chiếu giao dịch trong thời gian DR

Trước failback, tạo danh sách giao dịch đã được xác nhận tại DR và so sánh với dữ liệu tại đích. Có thể dùng:

- Transaction ID, idempotency key và business key.
- Database LSN/WAL/binlog position.
- Event ID, partition/offset và outbox sequence.
- Object key/version/checksum.
- Payment reference hoặc định danh hệ thống bên ngoài.
- Checkpoint của workflow và consumer.

Phân loại bản ghi present once, missing, duplicate, state mismatch và unknown/in-flight. Những giao dịch unknown phải được đối soát với nguồn có thẩm quyền trước khi retry hoặc replay.

### 7.2 Conflict trong môi trường multi-writer

Nếu hai site cùng nhận ghi trong một khoảng thời gian, không nên chọn bản ghi có timestamp lớn nhất một cách máy móc. Clock skew, network delay và thứ tự commit có thể làm timestamp không phản ánh quan hệ nhân quả.

Quy tắc conflict phải dựa trên semantics nghiệp vụ:

- Version/sequence có thẩm quyền.
- Fencing token hoặc epoch của writer.
- Transaction log/commit order trong nguồn dữ liệu.
- Idempotency key và deduplication.
- Quy trình merge hoặc compensation đã được định nghĩa.

Nếu không thể xác định kết quả đúng, giữ bản ghi trong trạng thái cần điều tra và không tự động ghi đè. Với dữ liệu thanh toán, tồn kho, quyền truy cập hoặc đơn hàng, cần đối soát theo hệ thống có thẩm quyền và kiểm tra side effect.

### 7.3 Xác minh bất biến nghiệp vụ

Ví dụ với dịch vụ thương mại:

- Không có đơn hàng `CONFIRMED` nhưng thanh toán không tồn tại.
- Không có payment charge trùng cho cùng idempotency key.
- Tồn kho không bị trừ hai lần khi event replay.
- Mỗi order reference tới object hóa đơn hợp lệ.
- Outbox event đã được phát hoặc còn pending với trạng thái có thể tiếp tục.

Chỉ kiểm tra row count hoặc checksum tổng thể là chưa đủ. Cần đối chiếu ID, trạng thái, quan hệ và các bất biến quan trọng.

## 8. Kế hoạch chuyển traffic về môi trường chính

### 8.1 Chuẩn bị cutover

Trước khi chuyển traffic:

1. Chốt cửa sổ cutover và người ra quyết định.
2. Ghi baseline SLI/SLO, traffic, queue, replication lag và lỗi ở DR.
3. Kiểm tra site chính đã nhận đủ dữ liệu và vượt qua reconciliation.
4. Xác nhận fencing và quyền writer hiện tại.
5. Kiểm tra DNS, load balancer, service discovery, certificate và routing.
6. Xác định cách drain connection, session và request đang chạy.
7. Chuẩn bị canary/traffic ramp và ngưỡng dừng.
8. Chụp snapshot hoặc ghi watermark trước thời điểm chuyển nếu runbook yêu cầu.

### 8.2 Quiesce và final sync

Để có điểm đồng bộ rõ ràng, có thể cần:

- Tạm dừng nhận write mới hoặc chuyển write sang queue có durability.
- Drain request và transaction đang chạy.
- Chờ commit/rollback của transaction đang mở.
- Chờ outbox, message và replication tới watermark đã chọn.
- Ghi final consistency marker.
- Xác nhận không còn writer cũ hoặc job nền có thể ghi.

Thời gian quiesce phải được tính vào RTO/cutover window theo định nghĩa đã thống nhất. Nếu không thể dừng ghi, kiến trúc cần cung cấp cơ chế replication/consistency đủ mạnh để chuyển đổi mà không mất transaction.

### 8.3 Chuyển quyền writer và traffic

Một trình tự tham khảo cho active-passive:

1. Quiesce write ở DR hoặc chuyển sang chế độ read-only/maintenance.
2. Chờ final replication và xác nhận watermark.
3. Fence writer DR.
4. Promote database tại site chính và cấp epoch/fencing token mới.
5. Xác minh chỉ site chính có quyền ghi.
6. Chạy smoke test và synthetic transaction trong phạm vi cô lập.
7. Chuyển một phần traffic về site chính.
8. Theo dõi SLI/SLO, data correctness và dependency.
9. Tăng traffic theo từng nấc nếu các guardrail đạt.
10. Chỉ sau khi ổn định mới chuyển toàn bộ traffic và mở lại worker/scheduler theo thứ tự.

Thứ tự cụ thể phụ thuộc database, broker và routing architecture. Không mở lại tất cả consumer, scheduler và webhook cùng lúc nếu điều đó có thể tạo burst hoặc side effect trùng.

### 8.4 DNS và connection draining

DNS TTL thấp không bảo đảm mọi client chuyển endpoint ngay. Resolver, JVM DNS cache, proxy và connection pool có thể giữ địa chỉ hoặc socket cũ lâu hơn. Cần:

- Cập nhật routing/load balancer theo kế hoạch.
- Drain connection hiện hữu hoặc recycle pool có kiểm soát.
- Theo dõi request còn tới endpoint DR.
- Xác minh certificate/SAN và trust chain cho endpoint mới.
- Giữ endpoint DR ở chế độ không nhận write sau cutover.

Không tắt DR ngay khi traffic đã chuyển. Giữ khả năng quan sát và rollback theo thời gian ổn định đã định, nhưng không để hai phía cùng ghi.

## 9. Tiêu chí go/no-go và rollback

### 9.1 Go criteria

Chỉ tiếp tục khi các điều kiện quan trọng đều đạt:

- Site đích đã được sửa chữa, kiểm tra sức khỏe và có capacity.
- Replication/recovery đạt consistency point đã thống nhất.
- Transaction ledger và reconciliation không còn sai lệch chưa xử lý trong luồng quan trọng.
- Fencing bảo đảm chỉ một writer được phép.
- Backup/rollback point và recovery path sẵn sàng.
- Synthetic transaction và business validation thành công.
- SLI/SLO nằm trong guardrail khi chạy canary.
- Owner kỹ thuật, business và incident commander đã xác nhận.

### 9.2 No-go criteria

Dừng hoặc hoãn failback nếu:

- Replication lag/gap không giải thích được.
- Không xác định được nguồn dữ liệu có thẩm quyền.
- Có writer cũ chưa được fence.
- Giao dịch confirmed bị thiếu, duplicate hoặc state mismatch chưa được xử lý.
- Site đích không đủ capacity hoặc còn lỗi gốc chưa được khắc phục.
- KMS, credential, certificate hoặc backup catalog chưa truy cập được.
- Canary vượt ngưỡng error rate, latency, queue age hoặc business correctness.
- Không có người có thẩm quyền hoặc phương án rollback.

### 9.3 Rollback sau khi bắt đầu cutover

Rollback không đơn giản là chuyển traffic về DR. Sau khi site chính đã nhận write mới, dữ liệu có thể lại khác nhau. Nếu phải quay về DR:

1. Dừng hoặc quiesce write ở site chính.
2. Ghi watermark và xác định transaction phát sinh sau cutover.
3. Fence writer site chính.
4. Đồng bộ các transaction mới về DR hoặc xử lý theo recovery plan.
5. Xác minh consistency và quyền writer duy nhất tại DR.
6. Chuyển traffic có kiểm soát.
7. Đối soát dữ liệu và ghi nhận ảnh hưởng.

Trước cutover, phải định nghĩa rõ rollback window và điểm mà sau đó việc quay lại cần một recovery procedure mới. Không tự động rollback theo DNS nếu điều đó có thể làm mất các write đã xác nhận.

## 10. Kết thúc trạng thái khẩn cấp

Đóng incident hoặc DR emergency là một quyết định vận hành, không chỉ là một trạng thái kỹ thuật. Trước khi đóng, cần xác nhận:

### 10.1 Dịch vụ và dữ liệu

- Critical user journeys hoạt động đúng và ổn định qua cửa sổ quan sát.
- SLI/SLO trở lại ngưỡng hoặc có kế hoạch xử lý error budget được phê duyệt.
- Database, cache, object, broker và workflow đã hội tụ.
- Queue/backlog, retry và dead-letter được xử lý hoặc có owner và kế hoạch rõ.
- Giao dịch unknown, missing, duplicate và state mismatch đã được đối soát.
- Backup mới và recovery point sau failback đã được xác nhận.

### 10.2 Hạ tầng và bảo mật

- Monitoring, alert, log, trace và dashboard hoạt động tại site đang phục vụ.
- DNS, certificate, secret, KMS và IAM policy đúng với môi trường hiện tại.
- Writer cũ bị fence; không còn scheduler hoặc consumer ngoài phạm vi.
- Quyền break-glass được thu hồi hoặc hạ về mức vận hành thông thường theo quy trình.
- Snapshot, artifact và dữ liệu tạm trong diễn tập được xử lý theo retention policy.
- Capacity, autoscaling và redundancy được phục hồi theo mục tiêu.

### 10.3 Vận hành và quản trị

- Incident timeline và quyết định go/no-go được lưu.
- Owner của action item và thời hạn hoàn thành được xác định.
- Nhà cung cấp hoặc đội phụ thuộc đã xác nhận trạng thái nếu cần.
- Runbook, sơ đồ topology và recovery contact được cập nhật.
- Trạng thái emergency được chuyển về chế độ vận hành thường lệ theo phê duyệt.
- Bài học sau sự cố và kế hoạch diễn tập tiếp theo được lên lịch.

Nếu một điều kiện chưa đạt nhưng dịch vụ vẫn có thể phục vụ an toàn, có thể chuyển sang trạng thái monitoring/heightened watch với owner, guardrail và thời hạn xem xét. Không nên đóng hoàn toàn incident mà không ghi nhận rủi ro còn lại.

## 11. Thiết kế diễn tập failback

### 11.1 Phạm vi và giả thuyết

Ví dụ giả thuyết:

> Sau khi site chính được khôi phục, dữ liệu phát sinh tại DR có thể được đồng bộ ngược đầy đủ; writer DR được fence; site chính nhận quyền ghi duy nhất; traffic được chuyển về mà không mất giao dịch đã xác nhận hoặc tạo side effect trùng; SLI/SLO đạt lại trong thời gian mục tiêu.

Ghi rõ:

- Môi trường và failure domain.
- Phiên bản ứng dụng/database và schema.
- Dữ liệu/transaction ledger và watermark.
- Mô hình replication và consistency.
- Thời lượng, tải và phạm vi người dùng thử nghiệm.
- Ngưỡng dừng và điều kiện rollback.
- RTO/RPO hoặc mục tiêu cutover liên quan.

### 11.2 Các kịch bản cần thử

| Kịch bản | Mục đích | Bằng chứng cần có |
| --- | --- | --- |
| Planned failback khi DR khỏe | Xác minh runbook cơ bản và chuyển writer. | Timeline, final watermark, fencing, synthetic transaction. |
| Replication lag cao | Kiểm tra no-go khi dữ liệu chưa bắt kịp. | Lag metric, ngưỡng dừng và quyết định hoãn. |
| Cache/broker chưa hội tụ | Kiểm tra dependency ngoài database. | Version/offset, queue age và reconciliation. |
| Worker cũ còn chạy | Kiểm tra fencing scheduler/consumer. | Worker state, write rejection và audit. |
| DNS/client còn trỏ DR | Kiểm tra connection draining và endpoint migration. | Traffic theo endpoint, stale connection và error rate. |
| Lỗi sau canary | Xác minh rollback không làm mất write mới. | Watermark trước rollback, transaction ledger và writer epoch. |
| Giao dịch unknown | Kiểm tra reconciliation trước retry. | Transaction ID, idempotency key và trạng thái từ nguồn có thẩm quyền. |
| Break-glass còn quyền | Xác minh đóng emergency đúng quy trình. | IAM audit và trạng thái quyền sau incident. |

### 11.3 Trình tự diễn tập

1. Xác nhận DR site đang là writer duy nhất và service đang phục vụ.
2. Chuẩn bị site chính, kiểm tra nguyên nhân sự cố cũ đã được xử lý.
3. Bật reverse replication và theo dõi tới watermark.
4. Thực hiện reconciliation dữ liệu và kiểm tra consistency.
5. Chốt go/no-go với người có thẩm quyền.
6. Quiesce write, final sync và fence DR writer.
7. Promote site chính, cấp epoch/token mới và xác minh writer duy nhất.
8. Chạy synthetic transaction, canary và tăng traffic theo nấc.
9. Theo dõi SLI/SLO, queue, data correctness và request còn tới DR.
10. Xác nhận backup/recovery path mới, thu hồi quyền khẩn cấp và đóng trạng thái emergency khi đủ điều kiện.
11. Lưu timeline, log, metric, reconciliation và action item.

## 12. Ví dụ: failback dịch vụ đơn hàng từ DR region

Giả sử database primary tại region A gặp sự cố. Dịch vụ failover sang region B và tiếp tục nhận đơn hàng. Sau khi region A được sửa, đội vận hành muốn đưa dịch vụ về A.

**Trạng thái trước failback:**

- Region B đang là writer.
- Region A đã được dựng lại nhưng dữ liệu cũ hơn.
- Order DB, object storage và broker có các watermark riêng.
- Một số payment request trong thời gian sự cố có trạng thái unknown cần đối soát.

**Kế hoạch:**

1. Kiểm tra A về network, storage, KMS, database version và capacity.
2. Giữ A ở chế độ không nhận write nghiệp vụ.
3. Đồng bộ database từ B về A; theo dõi WAL/LSN tới gần watermark hiện tại.
4. Đồng bộ object version và broker/event theo quy trình tương ứng.
5. Đối chiếu order, payment, inventory, event và attachment bằng transaction ID.
6. Xử lý payment unknown qua provider reference; không gửi charge mới chỉ vì response cũ bị timeout.
7. Chốt cửa sổ cutover, quiesce write tại B và chờ final sync.
8. Fence writer B, promote A và xác minh B không còn quyền ghi.
9. Chạy synthetic order trong chế độ an toàn, xác minh không tạo side effect thật ngoài dự kiến.
10. Chuyển canary traffic về A, theo dõi error rate, p99, queue age và consistency.
11. Tăng traffic dần; giữ B ở chế độ standby không ghi.
12. Xác minh backup mới tại A, kiểm tra recovery path và kết thúc emergency theo phê duyệt.

Nếu A không bắt kịp dữ liệu hoặc xuất hiện payment/order mismatch chưa giải thích, hoãn failback và tiếp tục phục vụ ở B. Mục tiêu là giữ dữ liệu và dịch vụ đúng; lịch chuyển về site chính không quan trọng hơn tính toàn vẹn.

## 13. Metric và bằng chứng cần lưu

| Nhóm | Metric/bằng chứng | Ý nghĩa |
| --- | --- | --- |
| Replication | Lag, applied position, log gap, throughput, error | Site đích đã nhận đủ dữ liệu chưa? |
| Writer/fencing | Database role, epoch, fencing token, write rejection | Có đúng một writer không? |
| Data integrity | Missing/duplicate/state mismatch, checksum, reconciliation | Dữ liệu có nhất quán sau đồng bộ không? |
| Traffic | Request theo region/endpoint, DNS, connection pool, drain status | Traffic đã chuyển đúng chưa? |
| Service health | Error rate, p95/p99, availability, dependency latency | Dịch vụ có ổn định sau cutover không? |
| Queue/workers | Backlog, oldest age, consumer offset, scheduler state | Worker và job có hoạt động đúng một lần không? |
| Security | IAM change, KMS access, certificate, break-glass audit | Quyền khẩn cấp đã được kiểm soát chưa? |
| Recovery readiness | Backup ID, restore test, replication direction, runbook | Hệ thống có thể phục hồi sau sự cố tiếp theo không? |
| Incident closure | Timeline, decision log, owner/action item | Có đủ căn cứ đóng trạng thái emergency không? |

Metric cần có nhãn theo site/region, service và instance phù hợp. Log và trace nên dùng correlation ID, transaction ID và timestamp UTC; không dùng timestamp đơn thuần để suy ra thứ tự commit giữa nhiều máy.

## 14. Những lỗi thường gặp khi failback

| Lỗi | Hệ quả | Cách phòng ngừa |
| --- | --- | --- |
| Failback ngay khi site chính online | Dữ liệu và dependency chưa sẵn sàng. | Dùng go/no-go checklist và xác minh consistency trước cutover. |
| Không xác định writer có thẩm quyền | Split-brain hoặc ghi đè dữ liệu. | Ghi rõ writer, fencing và epoch ở từng giai đoạn. |
| Đảo replication khi chưa kiểm tra | Đồng bộ sai chiều hoặc phá hủy dữ liệu mới. | Xác nhận topology, log lineage và quy trình được hỗ trợ. |
| Chỉ đồng bộ database | Object, event, payment hoặc checkpoint không khớp. | Lập inventory tất cả nguồn dữ liệu và reconciliation cross-system. |
| Dùng timestamp để giải quyết conflict | Clock skew làm chọn sai bản ghi. | Dùng transaction ID, version, sequence và quy tắc nghiệp vụ. |
| Dùng DNS làm fencing duy nhất | Client/connection cũ vẫn ghi vào site cũ. | Fence ở database/storage và dừng worker cũ. |
| Chuyển toàn bộ traffic cùng lúc | Lỗi hoặc quá tải khó khoanh vùng. | Canary, traffic ramp và guardrail. |
| Mở scheduler/consumer đồng loạt | Job hoặc event bị xử lý trùng, tạo burst. | Mở từng nhóm theo dependency và watermark. |
| Rollback chỉ bằng đổi routing | Mất write phát sinh sau cutover. | Đồng bộ/fence và đối soát trước khi quay lại. |
| Đóng incident ngay sau cutover | Bỏ sót backlog, quyền khẩn cấp hoặc backup chưa sẵn sàng. | Có tiêu chí exit emergency độc lập với traffic switch. |

## 15. Checklist trước khi kết thúc trạng thái khẩn cấp

- [ ] Site đích đã được kiểm tra nguyên nhân sự cố và capacity.
- [ ] Môi trường DR và site chính có phiên bản/config/schema tương thích.
- [ ] Nguồn dữ liệu có thẩm quyền và hướng replication được xác định.
- [ ] Reverse replication đạt watermark và không có log gap chưa giải thích.
- [ ] Database, object, broker, workflow và side effect đã được reconciliation.
- [ ] Giao dịch unknown/in-flight được xử lý theo idempotency và nguồn có thẩm quyền.
- [ ] Writer cũ đã bị fence; chỉ một writer được phép nhận ghi.
- [ ] Final sync và cutover có timeline, owner và go/no-go approval.
- [ ] Canary và traffic ramp đạt SLI/SLO, không có sai lệch dữ liệu.
- [ ] DNS, connection pool, worker, scheduler và consumer trỏ tới đúng site.
- [ ] Backup mới và recovery path sau failback đã được xác minh.
- [ ] Monitoring, alert, log, trace và runbook hoạt động.
- [ ] Break-glass access và quyền khẩn cấp được thu hồi hoặc điều chỉnh.
- [ ] Action item, incident timeline và bài học sau sự cố có owner.
- [ ] Người có thẩm quyền xác nhận đóng emergency hoặc chuyển sang heightened watch.

## Kết luận

Failback là quá trình chuyển quyền phục vụ và ghi dữ liệu từ môi trường DR về môi trường đích sau khi đã chứng minh dữ liệu, hạ tầng và vận hành sẵn sàng. Cần xác định writer có thẩm quyền, đồng bộ ngược tới consistency point, đối soát giao dịch, fence nguồn cũ, chuyển traffic theo từng nấc và giữ phương án rollback có kiểm soát. Kết thúc trạng thái khẩn cấp còn yêu cầu SLI/SLO ổn định, dữ liệu hội tụ, backup/recovery sẵn sàng, quyền khẩn cấp được xử lý và action item có owner. Chỉ đóng emergency khi các điều kiện này có bằng chứng và được người có thẩm quyền chấp thuận.
