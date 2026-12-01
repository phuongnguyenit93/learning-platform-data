# Xác định điều kiện trở lại môi trường chính an toàn

Sau khi dịch vụ chuyển sang môi trường dự phòng để duy trì hoạt động, việc đưa tải trở lại môi trường chính (failback) là một thay đổi có rủi ro riêng. Môi trường chính có thể đã mất đồng bộ dữ liệu, capacity chưa được khôi phục, dependency chưa ổn định hoặc nguyên nhân ban đầu vẫn còn. Nếu chuyển traffic chỉ vì môi trường chính đã “lên”, nhóm có thể tạo split-brain, mất các giao dịch phát sinh trong thời gian chạy dự phòng, lặp side effect hoặc gây thêm một lần gián đoạn.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, failback phải được xem như một hoạt động phục hồi có kế hoạch, có điều kiện vào/ra và có quyền quyết định rõ ràng. Nhóm cần chứng minh môi trường chính đã an toàn về hạ tầng, ứng dụng, dữ liệu, dependency, bảo mật và năng lực vận hành; dữ liệu đã được đồng bộ hoặc đối soát; đường chuyển traffic có thể kiểm soát; và có phương án dừng hoặc quay lại nếu kiểm tra sau chuyển đổi không đạt. Operational Readiness Review (ORR) cần kiểm tra bằng chứng của các điều kiện này trước khi dịch vụ phụ thuộc vào failback trong production.

## 1. Phân biệt failover, failback và recovery

Các khái niệm liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Kết quả mong muốn |
|---|---|---|
| Recovery | Khôi phục một thành phần hoặc dịch vụ sau lỗi | Thành phần đạt trạng thái hoạt động theo tiêu chí |
| Failover | Chuyển workload/traffic từ môi trường đang gặp sự cố sang môi trường dự phòng | Duy trì dịch vụ trong khi môi trường ban đầu không an toàn hoặc không khả dụng |
| Failback | Chuyển workload/traffic từ môi trường đang phục vụ dự phòng trở lại môi trường chính hoặc môi trường được chỉ định làm primary | Khôi phục mô hình vận hành mục tiêu mà không mất tính đúng đắn |
| Repatriation | Đưa workload/dữ liệu từ nền tảng hoặc vị trí tạm thời về vị trí đích theo kế hoạch | Hoàn tất thay đổi vị trí vận hành, có thể không phải sau một incident |
| Reconciliation | Đối chiếu trạng thái và giao dịch giữa các nguồn dữ liệu | Xác định thiếu, trùng, sai lệch và trạng thái cuối cùng |

Failback không chỉ là đổi DNS hoặc bật lại cluster. Nó bao gồm việc xác định nơi có dữ liệu mới nhất, chọn nguồn ghi có thẩm quyền, đồng bộ thay đổi, kiểm tra dependency, chuyển traffic theo giai đoạn và xác minh hành vi nghiệp vụ.

### Vì sao failback thường khó hơn failover?

Khi failover, môi trường dự phòng có thể được dựng từ bản sao dữ liệu hoặc replica đã đồng bộ gần nhất. Trong thời gian môi trường dự phòng phục vụ, nó có thể nhận các giao dịch mới. Môi trường chính phục hồi sau đó có thể chứa dữ liệu cũ hơn. Vì vậy, nhóm phải chuyển các thay đổi mới về môi trường chính hoặc chọn một chiến lược dữ liệu khác trước khi cho phép ghi trở lại.

Failback cũng có thể làm thay đổi hướng replication, route, identity, certificate, secret, queue consumer và lịch backup. Các bước này cần được lập kế hoạch như một change có rủi ro cao.

## 2. Xác định mục tiêu và điều kiện bắt đầu failback

Trước khi lên lịch, cần trả lời tại sao phải quay về môi trường chính và có thật sự cần thực hiện ngay hay không.

Các lý do thường gặp:

- Môi trường chính đã được sửa chữa và muốn khôi phục kiến trúc vận hành chuẩn.
- Môi trường dự phòng chỉ đủ capacity cho thời gian giới hạn.
- Có yêu cầu về dữ liệu, residency, network hoặc nghiệp vụ cần chạy tại vị trí chính.
- Chi phí hoặc giới hạn quota khiến việc chạy lâu dài ở môi trường dự phòng không phù hợp.
- Cần khôi phục replication, backup và quy trình vận hành chuẩn.
- Một thay đổi đã được lên kế hoạch yêu cầu đưa workload về môi trường chính.

Không failback chỉ để “đưa hệ thống về như cũ” nếu môi trường dự phòng đang ổn định và môi trường chính chưa đạt điều kiện. Quyết định trì hoãn có thể an toàn hơn, miễn là có owner, thời hạn xem xét, capacity plan và chấp nhận rủi ro rõ ràng.

### Các điều kiện khởi động ở mức cao

- Nguyên nhân khiến môi trường chính mất khả năng phục vụ đã được xác định hoặc có biện pháp containment đáng tin cậy.
- Môi trường chính đã được sửa và ổn định trong cửa sổ quan sát đủ dài.
- Không còn dấu hiệu lỗi hạ tầng, network, storage, security hoặc dependency liên quan.
- Dữ liệu và replication strategy đã được xác định.
- Có thể ngăn hai môi trường cùng nhận ghi ngoài ý muốn.
- Capacity và quota đủ để nhận traffic dự kiến.
- Có test plan, cutover plan, stop condition và rollback/contingency.
- Các owner và approver cần thiết sẵn sàng trong cửa sổ thay đổi.
- Support/internal/vendor contact và runbook có thể sử dụng.
- Business owner chấp nhận thời điểm, tác động và trạng thái dịch vụ.

## 3. Xác định nguồn dữ liệu có thẩm quyền

Đây là một trong những quyết định quan trọng nhất của failback. Trong thời gian chạy dự phòng, môi trường dự phòng có thể đã nhận các thay đổi mà môi trường chính không có. Không được mặc định môi trường chính luôn là nguồn chuẩn chỉ vì nó có tên “primary”.

### Các câu hỏi cần trả lời

- Trong thời gian failover, môi trường nào đã nhận write?
- Có workload nào vẫn ghi vào môi trường chính không?
- Có writer thứ hai, batch job, admin tool hoặc integration ghi trực tiếp không?
- Replication là synchronous, asynchronous hay snapshot-based?
- Độ trễ replication cuối cùng là bao nhiêu?
- Có transaction chưa commit hoặc message đang in-flight không?
- Có thay đổi schema/config giữa hai môi trường không?
- Có thể xác định transaction cuối cùng được commit ở mỗi phía không?
- Nguồn dữ liệu nào có thể được xem là authoritative theo từng domain?

### Không giả định chỉ có một database

Một dịch vụ có thể lưu trạng thái ở nhiều nơi: relational database, object storage, cache, search index, event log, queue, analytics store và hệ thống bên thứ ba. Failback phải xác định nguồn chuẩn và cách tái tạo từng loại dữ liệu.

| Loại dữ liệu | Cách xử lý thường cần xem xét |
|---|---|
| Transactional database | Reverse replication, snapshot/delta sync, log shipping hoặc restore có kiểm soát |
| Object/file storage | Version inventory, replication status, checksum và conflict policy |
| Event stream | Offset/sequence, retention, replay và consumer checkpoint |
| Cache | Có thể rebuild từ nguồn chuẩn; xác minh không chứa state duy nhất |
| Search index/read model | Rebuild hoặc incremental sync từ event/database |
| Configuration/secret | So sánh version, owner, policy và nguồn quản lý chuẩn |
| External provider state | Query/settlement/reconciliation qua API hoặc report của provider |
| Backup catalog | Xác minh metadata, recovery point và khả năng restore |

### Quyết định theo từng domain

Nếu nhiều hệ thống có quyền ghi độc lập, cần chỉ định authoritative source theo domain hoặc aggregate. Một quyết định tổng quát “lấy dữ liệu từ DR” có thể không đúng cho tất cả bảng, bucket hoặc stream. Ghi lại owner dữ liệu, phương pháp đồng bộ và cách giải quyết conflict.

## 4. Ngăn split-brain và kiểm soát quyền ghi

Split-brain xảy ra khi hai môi trường cùng tin rằng mình là primary và cùng chấp nhận ghi. Hậu quả có thể là xung đột dữ liệu, giao dịch trùng, thứ tự sai và reconciliation phức tạp.

### Các biện pháp fencing

Fencing là cơ chế ngăn một node hoặc môi trường không còn quyền ghi tiếp tục thay đổi dữ liệu. Tùy kiến trúc, có thể dùng:

- Tắt writer hoặc application endpoint ở môi trường không có quyền ghi.
- Revoke database write role hoặc credential cũ.
- Chặn network route tới write endpoint.
- Dùng lease/epoch/generation number để chỉ writer có token mới được ghi.
- Dùng quorum/consensus hoặc control plane có thẩm quyền.
- Tắt consumer/job/scheduler trùng lặp.
- Dùng maintenance/read-only mode trong lúc đồng bộ.

Chỉ tắt traffic ở load balancer chưa đủ nếu batch job, admin script hoặc service khác vẫn có thể ghi trực tiếp.

### Writer epoch và fencing token

Với hệ thống hỗ trợ generation/epoch, mỗi lần đổi primary sẽ tăng epoch. Writer chỉ được chấp nhận khi token/epoch hiện tại hợp lệ. Một writer cũ dù còn chạy cũng bị từ chối khi epoch đã thay đổi.

~~~text
current_epoch = 42
new_primary_epoch = 43

accept_write(request) only if request.epoch == current_epoch
reject stale writer with epoch 42
~~~

Đây là pseudo-code mô tả ý tưởng, không phải implementation chung cho mọi database. Cần xác minh cơ chế fencing thực tế có bảo vệ tất cả đường ghi.

### Điều kiện fencing trước đồng bộ

- Xác định toàn bộ writer, consumer, scheduler và automation.
- Đóng hoặc chuyển writer trên môi trường không có quyền ghi.
- Chờ transaction in-flight hoàn tất hoặc xử lý theo policy.
- Xác minh write endpoint bị chặn từ các network path liên quan.
- Kiểm tra không còn job tự động khởi động lại writer cũ.
- Ghi bằng chứng và người xác nhận fencing.

Không bắt đầu đồng bộ hai chiều khi chưa biết phía nào là nguồn chuẩn. Replication hai chiều trong lúc hai phía cùng nhận ghi có thể tạo conflict khó giải quyết.

## 5. Kiểm tra nguyên nhân gốc đã được khắc phục

Môi trường chính có thể đã khởi động lại nhưng nguyên nhân incident vẫn còn. Failback trước khi khắc phục root cause có thể tái tạo cùng sự cố ngay sau cutover.

### Kiểm tra theo nhóm nguyên nhân

| Nhóm | Điều cần xác minh |
|---|---|
| Compute/runtime | Host/node/cluster ổn định, không còn crash loop hoặc resource exhaustion |
| Storage | Disk, volume, filesystem, IOPS và durability bình thường |
| Database | Recovery hoàn tất, replication healthy, transaction/lock/connection ổn định |
| Network | DNS, routing, firewall, load balancer, TLS và connectivity được xác minh |
| Security/IAM | Credential, policy, certificate và trust relationship an toàn |
| Application | Bản sửa đã triển khai, config đúng, health check và business test đạt |
| Dependency | Shared service và external provider đã phục hồi hoặc có fallback |
| Capacity/quota | Quota, autoscaling, connection pool và throughput đủ |
| Operational tooling | Monitoring, alerting, paging, backup và deployment hoạt động |

### Cửa sổ ổn định

Đặt stability window dựa trên chu kỳ tải, batch, cron, backup, replication và hành vi thường gặp. Một dịch vụ chỉ chạy ổn định trong 10 phút có thể chưa đủ nếu batch quan trọng chạy mỗi giờ hoặc backup chạy mỗi đêm.

Trong stability window, theo dõi:

- Availability và request success.
- Latency và error rate.
- CPU, memory, disk, IOPS và network.
- Database connections, locks, replication lag.
- Queue depth, oldest message age và consumer progress.
- Dependency health và quota.
- Security alerts và audit events.
- Backup/restore job và monitoring pipeline.

Không chọn một thời gian cố định cho mọi service. Ghi lý do chọn cửa sổ và tín hiệu cần quan sát.

## 6. Xác minh replication và độ mới dữ liệu

Môi trường chính chỉ sẵn sàng nhận traffic ghi khi dữ liệu cần thiết đã đồng bộ đến một recovery point được chấp nhận và hướng replication được kiểm soát.

### Những chỉ số cần kiểm tra

- Replication lag theo thời gian và byte/record.
- Last applied/committed transaction hoặc log sequence.
- Replication queue/backlog và tốc độ drain.
- Missing sequence/offset hoặc gap.
- Error/retry trong quá trình replication.
- Schema compatibility và migration state.
- Checksum/control total giữa nguồn và đích.
- Object count/version và metadata consistency.
- Consumer checkpoint và event processing progress.

### Replication lag bằng 0 chưa đủ

Lag bằng 0 có thể chỉ cho biết replica đã nhận mọi log mà nó biết. Nếu producer hoặc replication agent đã dừng trước khi gửi một phần dữ liệu, lag vẫn có thể trông bằng 0. Cần xác nhận replication stream còn hoạt động, watermark tiến triển và nguồn dữ liệu đầy đủ.

### Đồng bộ ngược (reverse replication)

Nếu môi trường dự phòng đã nhận write, có thể cần đồng bộ thay đổi từ DR về môi trường chính. Quy trình thường gồm:

1. Xác định nguồn dữ liệu authoritative.
2. Fencing writer không có quyền ghi.
3. Chụp mốc/manifest và ghi checkpoint.
4. Khởi tạo reverse replication hoặc delta sync.
5. Theo dõi lag, lỗi và throughput.
6. Xử lý conflict theo policy đã định.
7. Đối chiếu record count, checksum và business totals.
8. Xác nhận môi trường chính đã đạt recovery point mục tiêu.
9. Chuyển hướng replication sang topology sau failback.

Không đảo chiều replication chỉ bằng cách đổi cấu hình endpoint. Cần xác minh replication mode, slot, log retention, schema và quyền.

### Dữ liệu không thể tự đồng bộ

Một số thay đổi phải được xử lý riêng:

- Giao dịch với provider ngoài.
- Email/SMS đã gửi.
- File được upload nhưng metadata chưa commit.
- Job đã tạo side effect nhưng chưa cập nhật trạng thái.
- Manual operation của operator.
- Dữ liệu được cập nhật qua hệ thống không nằm trong replication topology.

Lập reconciliation report cho các loại này và chỉ cho phép cutover khi trạng thái unknown nằm trong ngưỡng được owner có thẩm quyền chấp nhận.

## 7. Reconciliation và tính toàn vẹn nghiệp vụ

Đồng bộ kỹ thuật không chứng minh dữ liệu đúng về nghiệp vụ. Reconciliation cần so sánh trạng thái giữa các hệ thống và xác định missing, duplicate, conflict hoặc operation chưa rõ kết quả.

### Những kiểm tra cơ bản

- **Completeness:** Các record/operation trong phạm vi đều có mặt?
- **Uniqueness:** Có giao dịch hoặc side effect bị lặp?
- **Consistency:** Quan hệ giữa các bảng/domain/system có khớp?
- **Ordering:** Event được áp dụng theo trình tự hợp lệ?
- **Totals:** Tổng tiền, số lượng, số đơn hoặc control total có khớp?
- **Referential integrity:** Quan hệ giữa order/payment/shipment còn hợp lệ?
- **Freshness:** Dữ liệu đã cập nhật đến watermark được yêu cầu?
- **Exceptions:** Bản ghi lệch có owner và quyết định xử lý?

### Chọn nguồn đối chiếu có thẩm quyền

Ví dụ:

- Payment ledger/provider settlement cho trạng thái thanh toán.
- Order database cho vòng đời đơn hàng.
- Inventory ledger cho số lượng tồn kho.
- Object manifest/checksum cho file.
- Event log/sequence cho event-driven workflow.
- Audit log cho thay đổi quyền và cấu hình.

Không dùng dashboard tổng hợp hoặc cache làm nguồn chuẩn duy nhất cho dữ liệu giao dịch.

### Ngưỡng chấp nhận sai lệch

Không phải mọi domain đều cho phép sai lệch bằng 0 ngay lập tức. Một số hệ thống có eventual consistency và cần thời gian hội tụ. Tuy nhiên, phải xác định:

- Loại sai lệch được phép.
- Số lượng/giá trị tối đa.
- Thời gian tồn tại tối đa.
- Cách xử lý operation unknown.
- Người có quyền chấp nhận residual discrepancy.
- Điều kiện bắt buộc dừng failback.

Với tài chính, dữ liệu cá nhân, quyền truy cập hoặc giao dịch không thể đảo ngược, ngưỡng có thể yêu cầu zero unexplained discrepancy. Không tự đặt ngưỡng tùy tiện để cho phép cutover.

## 8. Kiểm tra capacity và khả năng nhận tải

Môi trường chính sau phục hồi có thể chưa có đủ capacity. Một số node có thể bị thay thế, autoscaling chưa hoạt động, quota bị giảm hoặc cache còn lạnh. Traffic tăng đột ngột sau cutover có thể làm môi trường chính suy giảm lần nữa.

### Kiểm tra capacity

- Compute: CPU, memory, replica count, node pool và scheduler capacity.
- Storage: free space, IOPS, throughput, latency và growth headroom.
- Database: connection limit, query capacity, lock và replication overhead.
- Network: bandwidth, route capacity, NAT/egress quota và connection tracking.
- Broker: partition, broker capacity, retention và consumer throughput.
- External provider: quota, rate limit, concurrent request và account status.
- Autoscaling: metric, min/max replica, cooldown và node provisioning.
- License/quota: entitlement và giới hạn tài nguyên.

### Dự báo tải sau cutover

Tính cả:

- Traffic production bình thường.
- Traffic tăng do backlog được xử lý.
- Retry từ client và consumer.
- Warm-up cache/index.
- Batch job chạy bù.
- Replication hoặc backup chạy song song.
- Traffic chuyển vùng theo từng giai đoạn.

Không dùng capacity của môi trường chính trước incident làm bằng chứng hiện tại. Đo lại sau khi sửa và tính headroom.

### Load test và canary

Nếu có thể, chạy test có giới hạn trên môi trường chính trước khi nhận traffic thật. Canary có thể dùng một tỷ lệ nhỏ request hoặc một nhóm tenant, nhưng cần bảo đảm test không tạo side effect không thể đảo ngược. Theo dõi latency, error, saturation và business success.

## 9. Xác minh dependency và topology sau failback

Failback có thể làm thay đổi hướng gọi giữa các service, DNS, route, identity, certificate, secret và queue consumer.

Kiểm tra:

- Service discovery và endpoint trỏ đúng môi trường.
- DNS record, TTL và resolver cache được hiểu rõ.
- Load balancer/ingress/backend pool healthy.
- Firewall/security group/network route đúng.
- TLS certificate, trust bundle và mTLS client identity hợp lệ.
- Secret reference và workload identity có quyền.
- Database endpoint và replication direction đúng.
- Broker/topic/queue consumer group và offset đúng.
- Webhook/callback và allowlist của provider được cập nhật.
- Monitoring, tracing, logging và paging route đang thu dữ liệu.

### Dependency ngoài môi trường

Một số provider có thể chỉ cho phép source IP hoặc certificate đã đăng ký. Khi chuyển traffic về môi trường chính, egress IP hoặc identity có thể khác. Xác minh allowlist, quota và callback trước cutover.

### Không để hai topology cùng hoạt động ngoài ý muốn

Nếu DR vẫn còn worker, scheduler hoặc consumer, cần tắt hoặc chuyển chúng sang standby đúng cách trước khi môi trường chính nhận quyền active. Kiểm tra cả cron job, data export, notification sender và integration webhook.

## 10. Bảo mật và quyền trước khi chuyển traffic

Trong incident, có thể đã dùng credential khẩn cấp, policy tạm hoặc network rule đặc biệt. Trước failback cần kiểm tra các thay đổi này.

- Credential của môi trường chính còn hợp lệ và không bị compromise?
- Secret được đồng bộ đúng version và lưu trong secret manager?
- Certificate còn hạn và trust chain đúng?
- IAM role, service account và policy đúng môi trường?
- Break-glass access đã được thu hồi hoặc chuyển về trạng thái kiểm soát?
- Firewall/WAF rule tạm thời có cần giữ, sửa hay gỡ?
- Logging/audit không bị tắt hoặc thay đổi retention?
- Data residency và encryption policy đáp ứng yêu cầu?
- Không còn tài khoản hoặc key được tạo trong incident mà chưa review?

Không khôi phục cấu hình cũ một cách mù quáng. Một số policy đã được thay đổi trong incident để giảm rủi ro và cần được giữ lại hoặc thay bằng control lâu dài.

## 11. Chuẩn bị cutover theo giai đoạn

Chuyển traffic theo giai đoạn giúp giới hạn blast radius và quan sát hành vi trước khi chuyển toàn bộ. Phương pháp cụ thể tùy kiến trúc và khả năng routing.

### Các cách chuyển

| Phương pháp | Cách dùng | Điều cần kiểm soát |
|---|---|---|
| DNS cutover | Thay record về endpoint chính | TTL, resolver cache, client caching và propagation |
| Load balancer weight | Tăng dần tỷ trọng traffic vào môi trường chính | Health check, session affinity và connection draining |
| Global traffic manager | Thay policy/weight theo region | Health signal, failover loop và routing cache |
| Tenant/canary routing | Chuyển nhóm tenant hoặc request có kiểm soát | Data isolation, cohort và side effect |
| Queue consumer switch | Dừng consumer ở DR và kích hoạt consumer chính | Offset, in-flight message, duplicate và ordering |
| Database writer switch | Chuyển writer sau fencing và sync | Single-writer guarantee, connection pool và epoch |

Không phải mọi service có thể canary write ở hai môi trường. Với hệ thống stateful, việc tăng dần traffic phải phối hợp với writer authority và replication; không cho cả hai môi trường ghi cùng domain chỉ để thử nghiệm.

### Các giai đoạn cutover tham khảo

1. **Pre-cutover:** Freeze thay đổi không thiết yếu, xác minh checklist, snapshot và approvals.
2. **Quiesce:** Dừng hoặc drain writer/consumer theo thứ tự đã định.
3. **Sync:** Hoàn tất delta replication và reconciliation.
4. **Fencing:** Xác nhận chỉ một môi trường có quyền ghi.
5. **Canary:** Chuyển traffic giới hạn hoặc test cohort an toàn.
6. **Ramp-up:** Tăng tỷ lệ theo các bước và cửa sổ quan sát.
7. **Primary confirmation:** Môi trường chính nhận tải theo mục tiêu.
8. **Topology restoration:** Thiết lập lại replication, backup, monitoring và standby DR.
9. **Closeout:** Đối soát, cập nhật status, thu hồi quyền tạm và ghi evidence.

Thứ tự chính xác phụ thuộc công nghệ. Với một số database, fencing và sync phải xảy ra theo trình tự cụ thể của engine; dùng runbook đã kiểm chứng của nền tảng.

## 12. Đặt stop condition và quyết định abort

Cutover cần có điều kiện dừng định lượng hoặc quan sát được. Không đợi dịch vụ sụp hoàn toàn mới dừng tăng traffic.

Stop condition có thể gồm:

- Error rate vượt ngưỡng trong cửa sổ quy định.
- Latency p95/p99 vượt SLO hoặc tăng bất thường.
- Database saturation, connection exhaustion hoặc replication error.
- Queue lag/oldest message age tăng liên tục.
- Business transaction success giảm.
- Data reconciliation phát hiện unexplained mismatch.
- Authentication/authorization failure tăng.
- Security alert hoặc dấu hiệu split-brain.
- Capacity/region health không đạt.
- Monitoring hoặc paging không còn đáng tin cậy.

### Abort khác rollback

- **Abort trước cutover:** Dừng kế hoạch và giữ môi trường DR tiếp tục phục vụ.
- **Rollback traffic:** Chuyển traffic trở lại môi trường DR nếu nó vẫn an toàn và có dữ liệu mới nhất.
- **Roll-forward:** Sửa lỗi tại môi trường chính và tiếp tục khi đạt điều kiện.
- **Re-failover:** Thực hiện failover mới nếu môi trường chính không an toàn và DR đã sẵn sàng nhận lại.

Không tự động “rollback” database hoặc dữ liệu chỉ vì cutover lỗi. Có thể đã có write mới ở môi trường chính; cần fencing, xác định authoritative source và reconciliation trước khi chuyển ngược.

### Quyền quyết định abort

Ghi rõ ai có quyền dừng cutover: incident commander, technical lead theo stop condition tự động, service owner hoặc change approver. Bất kỳ người trực nào phát hiện nguy cơ mất dữ liệu hoặc split-brain phải có quyền kích hoạt stop/pause khẩn cấp theo policy.

## 13. Truyền thông và quản lý thay đổi

Failback là một thay đổi production có thể ảnh hưởng khách hàng và nhiều nhóm. Cần thông báo thời gian, phạm vi, trạng thái và điều kiện dừng.

### Trước cutover

- Thông báo service owner, dependency owner, support, business và vendor nếu cần.
- Xác nhận change window và người trực.
- Nêu chức năng có thể bị gián đoạn hoặc ở degraded mode.
- Xác định freeze window và ngoại lệ.
- Công bố bridge/channel và status update cadence.
- Xác nhận customer communication theo policy.

### Trong cutover

- Ghi timestamp từng bước.
- Cập nhật traffic percentage và môi trường active.
- Nêu rõ trạng thái dữ liệu và replication.
- Ghi các stop condition đang theo dõi.
- Báo quyết định pause, resume hoặc abort.
- Cập nhật stakeholder theo nhịp đã thống nhất.

### Sau cutover

- Xác nhận môi trường chính đang active.
- Nêu chức năng đã phục hồi và hạn chế còn lại.
- Công bố trạng thái replication/standby DR.
- Thông báo các công việc reconciliation hoặc follow-up.
- Không tuyên bố phục hồi hoàn toàn khi data integrity hoặc backup chưa được xác minh.

## 14. Vai trò và quyền phê duyệt

Failback thường cần nhiều owner. Cần phân biệt người thực thi, người xác nhận kỹ thuật và người có quyền chấp thuận rủi ro nghiệp vụ.

| Vai trò | Trách nhiệm |
|---|---|
| Incident commander | Điều phối timeline, readiness gate, go/no-go và escalation |
| Service owner | Chịu trách nhiệm hành vi dịch vụ và tiêu chí vận hành |
| Database/data owner | Xác nhận authoritative source, replication, reconciliation và integrity |
| Platform/infrastructure owner | Xác nhận compute, storage, network, capacity và topology |
| Security/IAM owner | Xác nhận credential, policy, access và audit |
| Dependency owner | Xác nhận các thành phần dùng chung hoặc tích hợp đã sẵn sàng |
| Change approver | Phê duyệt thay đổi production theo thẩm quyền |
| Business owner | Chấp nhận tác động, degraded mode và residual risk nghiệp vụ |
| Operations/on-call | Thực thi runbook, quan sát và ghi evidence |
| Vendor liaison | Điều phối support case và xác nhận phần trách nhiệm của provider |

Với failback rủi ro cao, yêu cầu hai người độc lập xác nhận các gate quan trọng như data consistency, writer fencing và go/no-go. Người trực thực thi không nên tự phê duyệt mọi rủi ro mà không có reviewer theo policy.

## 15. Điều kiện phục hồi mô hình DR sau failback

Sau khi môi trường chính nhận traffic, công việc chưa kết thúc. Cần khôi phục khả năng dự phòng để dịch vụ không ở trạng thái không có DR.

Kiểm tra:

- Replication từ môi trường chính sang DR đã hoạt động theo hướng mới.
- DR replica đạt lag objective.
- Backup schedule và retention được khôi phục.
- Restore point mới đã được tạo và xác minh.
- Monitoring/alerting bao phủ cả primary và DR.
- Failover automation hoặc runbook được cập nhật topology.
- DNS/traffic policy và health check phản ánh primary mới.
- Secrets, certificates, IAM và network policy đồng nhất theo nguyên tắc an toàn.
- Queue consumer/worker tại DR ở trạng thái standby đúng thiết kế.
- Capacity DR đủ cho mục tiêu RTO khi cần failover lần nữa.

Không tuyên bố service continuity readiness đã phục hồi đầy đủ nếu primary hoạt động nhưng DR vẫn không thể nhận tải. Ghi trạng thái degraded resilience, owner và thời hạn khôi phục.

## 16. Runbook xác định readiness trước failback

### Giai đoạn A: đánh giá và lập kế hoạch

1. Mở failback change/incident task và xác định mục tiêu.
2. Xác nhận root cause và remediation của môi trường chính.
3. Đánh giá stability window và bằng chứng health.
4. Lập inventory writer, consumer, scheduler và dependency.
5. Chọn authoritative source cho từng data domain.
6. Xác định replication/reconciliation strategy.
7. Đặt capacity target, cutover method và stop condition.
8. Chỉ định owner, approver và communications lead.

### Giai đoạn B: preflight

1. Xác minh compute, storage, network, database và application health.
2. Kiểm tra dependency, quota, identity, certificate và secret.
3. Xác minh backup/restore và recovery point.
4. Freeze thay đổi không thiết yếu.
5. Thử pause/abort và xác minh môi trường DR còn phục vụ được.
6. Xác nhận dashboard, alert, paging và bridge hoạt động.
7. Kiểm tra support contact và vendor case nếu cần.
8. Thu thập go/no-go approvals.

### Giai đoạn C: data readiness

1. Dừng writer không có quyền ghi và xác nhận fencing.
2. Chụp checkpoint/manifest và ghi watermark.
3. Hoàn tất reverse replication hoặc delta sync.
4. Theo dõi lag, error và missing sequence.
5. Chạy reconciliation theo từng data domain.
6. Xử lý duplicate, conflict và operation unknown.
7. Nhận xác nhận từ data owner về integrity.

### Giai đoạn D: cutover

1. Thực hiện switch writer/epoch theo runbook công nghệ.
2. Chuyển canary traffic hoặc cohort đã định.
3. Kiểm tra health, business transaction và dependency.
4. Tăng traffic theo bước đã phê duyệt.
5. Dừng tăng hoặc abort nếu stop condition xuất hiện.
6. Xác nhận primary active và DR standby.

### Giai đoạn E: ổn định và đóng

1. Theo dõi stability window sau cutover.
2. Đối soát backlog và dữ liệu phát sinh trong quá trình chuyển.
3. Khôi phục replication, backup và monitoring về topology chuẩn.
4. Xác minh DR có thể nhận failover.
5. Thu hồi credential/quyền tạm và gỡ maintenance control theo phê duyệt.
6. Ghi timeline, evidence, residual risk và owner sign-off.
7. Chuyển follow-up còn lại sang action có deadline.

## 17. Ví dụ: đưa order service từ DR region về primary region

Một sự cố network tại primary region khiến order service failover sang DR region. DR tiếp nhận traffic trong nhiều giờ và tạo các order/payment event mới. Sau khi network được sửa, nhóm đề xuất đưa service trở lại primary.

**Đánh giá:** Platform owner xác minh routing, DNS, load balancer và network path ở primary. Service owner kiểm tra application health, dependency và capacity. Database owner xác nhận DR đã nhận write trong thời gian failover; primary chứa dữ liệu cũ hơn và không được phép nhận ghi ngay.

**Fencing:** Nhóm dừng writer và consumer tại primary, kiểm tra batch job và integration không còn ghi trực tiếp. DR tiếp tục là writer duy nhất. Writer epoch được tăng theo cơ chế của hệ thống để từ chối writer cũ.

**Đồng bộ dữ liệu:** Database owner thiết lập reverse replication từ DR về primary. Nhóm theo dõi transaction watermark, lag và error. Event store, object storage và payment provider state được đối chiếu riêng. Operation không rõ kết quả được giữ trong danh sách reconciliation.

**Readiness gate:** Primary vượt stability window, capacity test đạt, dependency và provider allowlist hợp lệ. Reconciliation xác nhận order/payment totals khớp; không còn unexplained mismatch vượt ngưỡng đã phê duyệt. Security owner xác minh credential, certificate và policy sau incident.

**Cutover:** Change approver và incident commander xác nhận go. Nhóm chuyển writer authority sang primary, xác minh chỉ primary nhận write, sau đó chuyển một cohort traffic nhỏ. Business transaction success, latency, error rate, database lag và queue progress được theo dõi. Traffic được tăng theo các bước đã định.

**Sau cutover:** DR chuyển sang standby, replication primary-to-DR được khôi phục. Backup và restore point mới được xác minh. Nhóm đối soát các order còn pending, thông báo trạng thái cho support và đóng change khi stability window đạt.

Ví dụ nhấn mạnh rằng primary region phục hồi network chưa đủ để nhận traffic. Dữ liệu mới, writer authority, capacity, dependency và khả năng failover lần tiếp theo đều phải đạt.

## 18. Mẫu failback readiness plan

Mẫu YAML dưới đây giúp ghi điều kiện, owner, data gate, cutover và stop condition. Các ngưỡng phải được xác định theo service và được phê duyệt.

~~~yaml
failback_plan:
  id: "FB-2026-009"
  service: "order-service"
  incident_id: "[original incident]"
  source_environment: "dr-region"
  target_environment: "primary-region"
  owners:
    incident_commander: "[role/reference]"
    service_owner: "[role/reference]"
    data_owner: "[role/reference]"
    platform_owner: "[role/reference]"
    security_owner: "[role/reference]"
    change_approver: "[role/reference]"
  entry_gates:
    root_cause_remediated: false
    stability_window_minutes: "[approved duration]"
    application_health_verified: false
    dependency_health_verified: false
    capacity_test_passed: false
    backup_restore_verified: false
    monitoring_and_paging_ready: false
  data:
    authoritative_source: "dr-region"
    writer_fencing_verified: false
    replication_direction: "dr-to-primary"
    target_watermark: "[transaction/offset reference]"
    replication_lag_within_objective: false
    reconciliation_report: "[restricted evidence reference]"
    unexplained_mismatch_count: "[measured count]"
    data_owner_approval: false
  cutover:
    method: "[traffic manager / dns / controlled routing]"
    canary_percentage: "[approved percentage]"
    ramp_steps: "[approved stages]"
    stop_conditions:
      - "business success below objective"
      - "latency or error threshold breached"
      - "data mismatch or split-brain signal"
    abort_owner: "[role/reference]"
  post_cutover:
    primary_write_verified: false
    dr_standby_verified: false
    replication_restored: false
    backup_schedule_restored: false
    stability_window_passed: false
  approvals:
    technical_go: false
    data_integrity_go: false
    business_go: false
    change_go: false
  status: "planned"
~~~

Đây là mẫu cấu trúc, không phải schema chung cho mọi công cụ. Không lưu secret hoặc payload nhạy cảm trong plan; dùng reference có kiểm soát quyền.

## 19. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác minh nhóm có thể quyết định khi nào môi trường chính đủ an toàn để nhận lại workload và có thể dừng chuyển đổi nếu điều kiện không còn đạt.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Failover history | Incident timeline, active environment và thay đổi đã thực hiện | Nhóm có biết workload đang chạy ở đâu và vì sao không? |
| Root cause | RCA/remediation record và stability evidence | Nguyên nhân ban đầu đã được xử lý chưa? |
| Environment health | Compute, storage, network, database và application metrics | Primary có ổn định đủ lâu không? |
| Data authority | Writer inventory, transaction watermark và owner decision | Nguồn dữ liệu nào có thẩm quyền trong thời gian failover? |
| Fencing | Writer/consumer inventory, epoch/lease hoặc access evidence | Có ngăn được split-brain và dual-write không? |
| Replication | Direction, lag, checkpoint, sequence và error metrics | Dữ liệu đã đồng bộ đến recovery point yêu cầu chưa? |
| Reconciliation | Control totals, checksum, exception report và owner approval | Có missing/duplicate/conflict chưa được giải quyết không? |
| Capacity | Load test, quota, headroom và dependency capacity | Primary có nhận tải dự kiến và backlog không? |
| Dependency | Contact, endpoint, allowlist, provider status và fallback | Mọi dependency cần thiết đã sẵn sàng chưa? |
| Security | IAM, secret, certificate, audit và break-glass review | Quyền và trust relationship sau incident có an toàn không? |
| Cutover plan | Change record, stages, traffic weight và freeze window | Chuyển đổi có thể kiểm soát theo giai đoạn không? |
| Stop/abort | Threshold, pause/abort test và decision authority | Nhóm biết khi nào phải dừng và ai quyết định không? |
| Communications | Stakeholder/customer notice và update cadence | Người liên quan có biết thời gian và tác động không? |
| Post-cutover | Stability window, DR standby, replication và backup evidence | Khả năng dự phòng đã được khôi phục chưa? |
| Exercise | Failback tabletop/game day và kết quả | Quy trình đã được diễn tập trong điều kiện an toàn chưa? |

### Tiêu chí sẵn sàng tối thiểu

Trước khi phê duyệt failback, cần chứng minh:

- Root cause đã được xử lý và primary vượt stability window.
- Application, infrastructure, dependency và operational tooling khỏe.
- Capacity/quota đủ cho traffic, backlog và replication.
- Authoritative source được xác định theo từng data domain.
- Mọi writer/consumer được inventory và fencing được xác minh.
- Replication direction, checkpoint và watermark được xác định.
- Reconciliation đạt ngưỡng đã phê duyệt; operation unknown có owner.
- Schema, config, secret, certificate và IAM tương thích.
- Có cutover stages, change approval, freeze và communication plan.
- Stop condition, abort owner và contingency đã được thử hoặc xác minh.
- Primary nhận write một cách duy nhất sau switch.
- DR standby, replication, backup và restore readiness được khôi phục sau cutover.
- Data owner, service owner, platform/security owner và business approver xác nhận các gate tương ứng.
- Evidence, residual risk và action sau incident được lưu.

Nếu chưa chứng minh được writer fencing hoặc data consistency, không cho môi trường chính nhận write. Ghi nhận đây là blocker readiness và tiếp tục duy trì môi trường đang phục vụ nếu nó còn an toàn.

## 20. Những sai lầm thường gặp

**Failback ngay khi primary health check xanh.** Health check không chứng minh dữ liệu, capacity và dependency đã sẵn sàng. Dùng nhiều gate độc lập.

**Cho rằng primary luôn là nguồn dữ liệu chuẩn.** Trong failover, DR có thể nhận các giao dịch mới. Xác định authoritative source theo domain.

**Đổi DNS rồi xem như hoàn tất.** DNS cache, worker, scheduler, database writer và integration có thể vẫn trỏ hoặc ghi vào môi trường cũ. Kiểm tra mọi đường traffic và write.

**Đồng bộ hai chiều khi cả hai phía đang ghi.** Có thể tạo conflict hoặc split-brain. Fencing và chọn writer authority trước.

**Chỉ nhìn replication lag.** Lag bằng 0 không chứng minh stream đầy đủ hoặc business data nhất quán. Kiểm tra watermark, checksum và reconciliation.

**Bỏ qua external side effect.** Payment, email hoặc webhook có thể đã hoàn tất dù trạng thái nội bộ chưa ghi. Đối soát với provider/ledger.

**Không tính backlog và retry vào capacity.** Sau cutover, traffic bình thường cộng backlog có thể làm primary quá tải. Đặt rate và ramp-up.

**Không kiểm tra credential và policy tạm.** Secret, allowlist hoặc break-glass có thể đã thay đổi trong incident. Review trước khi mở traffic.

**Không có stop condition.** Nhóm tiếp tục tăng traffic dù latency, error hoặc mismatch xấu đi. Định nghĩa abort trước khi bắt đầu.

**Rollback dữ liệu như rollback ứng dụng.** Dữ liệu mới có thể đã được ghi ở primary. Xác định writer và reconciliation trước khi chuyển ngược.

**Quên khôi phục DR sau failback.** Primary hoạt động nhưng không còn khả năng dự phòng. Khôi phục replication, backup và standby như một phần của closeout.

**Đóng incident khi chưa đối soát.** SLI có thể phục hồi nhưng giao dịch còn pending hoặc duplicate. Theo dõi ngoại lệ đến khi có owner và kết quả.

## 21. Checklist kết thúc đánh giá

Trước khi ORR xác nhận điều kiện trở lại môi trường chính đã sẵn sàng, hãy kiểm tra:

- Mục tiêu failback, owner và change window được xác định.
- Root cause đã được xử lý và primary có stability evidence.
- Compute, storage, network, database, application và dependency đạt.
- Operational monitoring, alerting, paging và runbook hoạt động.
- Authoritative source được xác định cho từng data domain.
- Writer, consumer, scheduler và integration được inventory.
- Fencing bảo đảm chỉ một môi trường có quyền ghi.
- Replication direction, checkpoint, watermark và lag được xác minh.
- Reconciliation kiểm tra completeness, uniqueness, consistency và operation unknown.
- Capacity tính cả traffic, backlog, retry, warm-up và replication.
- IAM, secret, certificate, network allowlist và policy đã được review.
- Cutover method và stages giới hạn blast radius.
- Stop condition, abort authority và contingency rõ ràng.
- Change approval, communication và stakeholder coverage sẵn sàng.
- Post-cutover validation và stability window được xác định.
- DR standby, backup, restore và replication được khôi phục.
- Evidence, residual risk, exception và follow-up có owner/deadline.

Trở lại môi trường chính an toàn là một quyết định dựa trên bằng chứng về dữ liệu, quyền ghi, capacity, dependency và khả năng phục hồi tiếp theo. Khi nhóm xác định đúng nguồn dữ liệu có thẩm quyền, ngăn split-brain, đồng bộ và đối soát đầy đủ, chuyển traffic theo giai đoạn và đặt stop condition rõ ràng, failback có thể khôi phục mô hình vận hành mục tiêu mà không tạo thêm một incident. Dịch vụ chỉ thực sự trở lại trạng thái liên tục khi cả primary lẫn khả năng dự phòng đều được xác minh.
