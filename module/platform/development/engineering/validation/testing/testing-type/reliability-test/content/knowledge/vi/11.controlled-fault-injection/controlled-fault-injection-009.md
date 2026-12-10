# Kiểm tra môi trường sạch sau khi kết thúc thí nghiệm

## Mục tiêu

Một thí nghiệm gây lỗi có thể kết thúc đúng thời lượng nhưng vẫn để lại dấu vết trong môi trường: rule mạng chưa được gỡ, replica chưa đồng bộ, worker bị dừng, queue còn message thử, feature flag vẫn bật, dữ liệu kiểm thử chưa được đối soát hoặc tài nguyên tạm chưa được giải phóng. Những dấu vết này có thể làm sai kết quả của lần chạy tiếp theo và thậm chí tiếp tục ảnh hưởng tới dịch vụ sau khi người thực hiện đã rời phiên làm việc.

Kiểm tra môi trường sạch sau thí nghiệm là bước xác minh rằng mọi tác động do thí nghiệm tạo ra đã được gỡ bỏ hoặc được chuyển sang trạng thái có chủ đích, có owner và được theo dõi. Môi trường sạch không có nghĩa mọi metric phải trở về đúng con số tại thời điểm bắt đầu. CPU, traffic và cache có thể thay đổi tự nhiên. Điều cần chứng minh là cấu hình, tài nguyên, dữ liệu, kết nối và chức năng đã trở về trạng thái mong muốn; không còn fault ngoài kế hoạch; các tác vụ và giao dịch thử đã được xử lý; telemetry có thể quan sát trạng thái hiện tại.

Bài học này thuộc chương **Gây lỗi có kiểm soát** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung tập trung vào quy trình kiểm tra sau fault injection, chaos experiment, failover và các bài thử chạy dài hạn. Người học sẽ biết cách xác định baseline/desired state, lập inventory dấu vết thí nghiệm, dọn fault an toàn, đối soát dữ liệu, xác minh môi trường bằng bằng chứng và quyết định khi nào có thể đóng thí nghiệm.

## 1. Thế nào là môi trường sạch sau thí nghiệm?

Môi trường được xem là sạch khi trạng thái thực tế đáp ứng các điều kiện kết thúc đã xác định trước. Các điều kiện này thường bao gồm:

- Fault đã được gỡ hoặc hết hiệu lực; không còn rule, proxy, agent hay cấu hình thử tác động lên traffic.
- Instance, worker, replica, consumer và scheduler ở đúng desired state.
- Network route, policy, DNS override, firewall rule và connection behavior đã được khôi phục.
- Feature flag, fault toggle, mock response và tham số thử đã được trả về giá trị dự kiến.
- Queue, task, message, transaction và giao dịch chưa rõ kết quả đã được xử lý hoặc có owner theo dõi.
- Dữ liệu thử được giữ, cách ly hoặc xóa theo kế hoạch; dữ liệu thật không bị xóa để che giấu sai lệch.
- Tài nguyên tạm như file, volume, snapshot, container, namespace và test account được xử lý.
- Metric, log, trace, alert và collector tiếp tục hoạt động; không còn trạng thái no-data do công cụ thử để lại.
- Smoke test xác nhận các hành trình nghiệp vụ tối thiểu hoạt động.
- Các khác biệt chưa thể khôi phục được ghi rõ, có người chịu trách nhiệm và không bị nhầm là cleanup hoàn tất.

Cần phân biệt ba trạng thái:

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| Clean | Không còn tác động thử ngoài kế hoạch; các điều kiện cleanup đều được xác minh | Fault rule đã gỡ, queue bình thường, dữ liệu thử được đối soát |
| Restored with approved residue | Còn dấu vết được phép giữ lại, có lý do, owner và thời hạn | Log và trace của thí nghiệm được giữ theo retention |
| Not clean / cleanup incomplete | Còn tác động chưa xử lý hoặc chưa có bằng chứng | Worker vẫn dừng, rule mạng chưa xác minh, giao dịch chưa rõ |

Không nên dùng từ “clean” nếu chỉ mới tắt công cụ fault injection. Công cụ có thể đã dừng nhưng rule đã được đẩy xuống node, cấu hình đã được ghi vào hệ thống khác hoặc message thử vẫn còn trong queue.

## 2. Xác định baseline và desired state trước khi gây lỗi

Muốn biết môi trường đã sạch hay chưa, phải ghi lại trạng thái mong muốn trước khi thí nghiệm bắt đầu. Baseline là trạng thái tham chiếu được đo; desired state là trạng thái cấu hình và vận hành mà môi trường cần đạt sau cleanup.

Hai khái niệm này có liên quan nhưng không đồng nhất:

- Baseline mô tả metric và hành vi trước fault, chẳng hạn latency, queue age, số worker và replication lag.
- Desired state mô tả cấu hình cần có sau thí nghiệm, chẳng hạn đúng số replica, không có fault rule, consumer đang hoạt động và feature flag ở giá trị chuẩn.

Ví dụ, traffic sau thí nghiệm có thể khác baseline vì thời điểm trong ngày đã thay đổi. Không cần ép traffic về cùng một giá trị. Nhưng số worker, cấu hình retry, network policy và trạng thái fault injection phải đúng theo desired state.

### Những thông tin cần chụp trước thí nghiệm

| Nhóm | Thông tin baseline/desired state |
|---|---|
| Nhận diện | Experiment ID, owner, môi trường, thời gian bắt đầu/kết thúc dự kiến |
| Hạ tầng | Instance, container, node, zone, replica và resource limit |
| Cấu hình | Config version, feature flag, timeout, retry, pool size và fault toggle |
| Network | Route, policy, proxy, DNS override, latency/loss rule |
| Dữ liệu | Dataset ID, số bản ghi, version, checkpoint và trạng thái giao dịch |
| Queue | Depth, consumer, partition/offset, backlog age và dead-letter |
| Dependency | Endpoint, health, connection pool, circuit breaker và trạng thái fallback |
| Quan sát | Collector, exporter, alert rule, sampling và retention |
| Tài nguyên tạm | Namespace, volume, snapshot, file, test account, credential thử |
| SLI | Success ratio, latency, throughput, queue age và các chỉ số liên quan |

Lưu tham chiếu cấu hình hoặc snapshot có thể khôi phục. Không ghi secret, token hoặc dữ liệu cá nhân vào báo cáo. Với môi trường dùng chung, xác định rõ phần tài nguyên thuộc thí nghiệm để cleanup không tác động tới workload của nhóm khác.

### Inventory theo Experiment ID

Mọi tài nguyên được tạo hoặc thay đổi cần gắn với một định danh thí nghiệm. Inventory nên ghi:
- Resource ID và loại tài nguyên.
- Môi trường/namespace/tenant.
- Trạng thái trước khi thay đổi.
- Trạng thái do thí nghiệm tạo ra.
- Hành động cleanup dự kiến.
- Trạng thái cleanup và bằng chứng.
- Owner nếu cleanup thất bại.

Nếu công cụ không hỗ trợ tag tự động, ghi danh sách resource trước khi chạy và đối chiếu sau khi kết thúc. Tránh tìm/xóa theo tên chung có thể khớp tài nguyên của thí nghiệm khác.

## 3. Phân biệt fault đã tắt với fault đã được gỡ hoàn toàn

Một fault có thể được kích hoạt ở nhiều lớp. Tắt controller hoặc dừng lệnh tạo fault không đảm bảo mọi tác động đã biến mất.

Ví dụ:

- Proxy injection đã thêm rule vào một sidecar; controller dừng nhưng rule còn trong sidecar.
- Network policy đã được áp dụng ở control plane và cần thời gian đồng bộ tới node.
- Fault agent bị crash nên không nhận lệnh cleanup.
- Instance đã bị dừng; gỡ fault toggle không tự khởi động lại instance.
- Một dependency đã bị chuyển sang mock endpoint trong config; dừng mock server không tự trả endpoint về giá trị cũ.
- Một replica đã được promote; gỡ lệnh failover không tự đồng bộ và đưa primary cũ trở lại an toàn.

Vì vậy, cần kiểm tra cả control plane và data plane:
- Control plane cho biết cấu hình mong muốn và trạng thái điều phối.
- Data plane cho biết hành vi thực tế trên node, network, service và dữ liệu.

Khi hai nguồn không khớp, môi trường chưa được xác minh sạch. Ghi rõ nguồn nào báo trạng thái gì và cần bước nào để đồng bộ.

## 4. Dọn fault theo từng loại tác động

Cleanup phải tương ứng với fault đã tạo. Dùng inventory và runbook để xác định đúng rule hoặc resource cần gỡ.

| Loại fault | Hành động cleanup | Bằng chứng cần có |
|---|---|---|
| Latency injection | Tắt và xóa rule delay ở proxy/agent | Fault inventory rỗng; latency probe trở lại dải bình thường |
| Packet loss/corruption | Gỡ rule network impairment | Policy diff và kiểm tra truyền dữ liệu |
| Connection block/reset | Xóa rule chặn, khôi phục route | Kết nối mới thành công; không còn reset bất thường |
| Process/container stop | Khởi động hoặc thay thế theo desired state | Instance/worker ready và đủ capacity |
| CPU/memory stress | Dừng stressor và giải phóng tiến trình thử | Process list, resource metrics và headroom |
| Disk pressure | Dừng generator, xử lý file thử theo kế hoạch | Disk usage, inode và I/O trở về giới hạn |
| Database fault | Gỡ proxy/rule, khôi phục quyền truy cập và vai trò node | Query/transaction check, role và replication status |
| Broker/consumer fault | Khôi phục consumer/broker và xử lý redelivery | Consumer state, offsets, backlog và dead-letter |
| Response/data fault | Tắt mock hoặc response override | Response contract và invariant check |
| Feature flag/config change | Trả config về phiên bản/giá trị đã lưu | Config diff và effective config |
| Failover | Theo runbook đồng bộ, xác nhận leader/primary và quyết định failback | Role/epoch, replication và transaction reconciliation |

Không thực hiện một thao tác “reset all” nếu không biết nó sẽ ảnh hưởng tới những tài nguyên nào. Với database hoặc hệ thống lưu trữ, cleanup không được xóa dữ liệu thật chỉ để làm số liệu trông giống baseline.

### Kiểm tra các fault có TTL

Nếu fault được thiết lập với TTL hoặc lease, vẫn phải xác nhận:
- TTL đã hết hoặc lease đã bị thu hồi.
- Agent và control plane đã nhận trạng thái mới.
- Rule thực tế không còn tác động.
- Không còn tài nguyên bị dừng hoặc cấu hình phụ thuộc vào fault.
- Hành vi dịch vụ đã được kiểm tra sau khi TTL hết.

TTL giảm nguy cơ fault tồn tại vô hạn nhưng không thay thế bước xác minh.

## 5. Khôi phục compute, worker và capacity

Sau khi fault được gỡ, kiểm tra các thành phần compute theo desired state.

### Instance và container

- Số instance đang chạy có đúng với cấu hình mong muốn?
- Instance mới đã qua readiness check và đăng ký vào load balancer?
- Instance cũ có còn ở trạng thái terminating hoặc bị cô lập?
- Autoscaler có đang giữ một cấu hình scale bất thường?
- Pod disruption, maintenance hoặc drain state có được kết thúc?
- CPU/memory limit có bị thay đổi trong lúc thử?

Một instance ở trạng thái Running chưa chắc sẵn sàng phục vụ. Kiểm tra readiness, dependency connection, traffic nhận được và một giao dịch hợp lệ.

### Worker và scheduler

- Số worker active đúng với desired state?
- Consumer group đã ổn định và partition được phân công?
- Scheduler không còn lịch thử lặp hoặc job tạm?
- Task bị hủy có trạng thái cuối rõ ràng?
- Task retry có thể được xử lý idempotent?
- Không còn worker thử chạy ngoài namespace hoặc process con bị bỏ lại?

Nếu worker bị dừng giữa giao dịch, xác minh trạng thái ghi và ACK. Không khởi động nhiều worker cùng lúc để drain backlog nếu điều đó có thể gây quá tải hoặc tác dụng nghiệp vụ trùng.

### Capacity sau failover

Khi một node hoặc vùng đã được thay thế, hệ thống có thể đang hoạt động với capacity khác baseline. Cần xác minh capacity hiện tại đủ cho tải được phép và autoscaling hoạt động đúng. Nếu topology vẫn khác baseline theo một quyết định vận hành được phê duyệt, ghi rõ trạng thái đó là approved residue và có kế hoạch hoàn tất sau.

## 6. Khôi phục network, routing và dependency

Network fault thường để lại nhiều dấu vết: route, firewall rule, proxy config, DNS override, service mesh policy hoặc connection pool ở trạng thái cũ.

Kiểm tra theo từng lớp:

1. Xóa rule fault injection được tạo cho Experiment ID.
2. Xác nhận policy đã được phân phối tới node/sidecar.
3. Kiểm tra route và endpoint phân giải đúng.
4. Kiểm tra DNS cache hoặc resolver nếu thí nghiệm đã thay đổi chúng.
5. Xác minh proxy/service mesh không còn delay, abort hoặc retry override.
6. Tạo kết nối mới và thực hiện request thử qua đường đi thực tế.
7. Kiểm tra dependency latency, error ratio và connection reset.

Không chỉ dùng ping hoặc TCP connect để xác nhận dependency đã phục hồi. Một kết nối TCP thành công không chứng minh API, query hoặc giao dịch nghiệp vụ hoạt động đúng. Dùng health check phù hợp và request có thể đối soát.

### Connection pool và circuit breaker

Sau một đợt timeout hoặc connection reset, pool có thể còn connection hỏng hoặc đang chờ; circuit breaker có thể vẫn mở. Cần xác minh:
- Connection lỗi đã bị loại theo chính sách.
- Pool tạo lại kết nối trong giới hạn.
- Pending acquisition giảm.
- Circuit breaker chuyển về trạng thái hoạt động theo quy tắc.
- Retry không còn bị tăng bất thường.
- Dependency không bị quá tải do nhiều client reconnect cùng lúc.

Không ép đóng toàn bộ connection nếu việc đó gây gián đoạn ngoài kế hoạch. Thực hiện theo cơ chế pool hoặc runbook của hệ thống.

## 7. Khôi phục database, replica và tính nhất quán dữ liệu

Failover hoặc fault ở database có thể làm thay đổi vai trò node, replication state, transaction và dữ liệu đã xác nhận. Đây là phần cleanup cần bằng chứng chặt chẽ.

### Kiểm tra vai trò và replication

- Xác định node nào hiện là primary/leader có quyền ghi.
- Xác minh node cũ không còn quyền ghi nếu đã có leader mới.
- Kiểm tra epoch, term, lease hoặc fencing token theo cơ chế hệ thống.
- Kiểm tra replica đã bắt kịp hoặc có trạng thái lag được chấp nhận.
- Kiểm tra không có split-brain hoặc hai writer cùng hoạt động.
- Xác nhận backup/checkpoint và log sequence theo kế hoạch.

Không tự động chuyển vai trò về topology ban đầu chỉ để cleanup. Sau failover, primary mới có thể đang sở hữu dữ liệu mới nhất. Failback phải theo runbook được phê duyệt và chỉ thực hiện sau khi đồng bộ, kiểm tra quyền ghi và đối soát.

### Đối soát giao dịch

Lập danh sách giao dịch thử có định danh:
- Transaction ID hoặc idempotency key.
- Thời điểm request được gửi.
- Trạng thái caller quan sát được.
- Trạng thái nguồn có thẩm quyền.
- Tham chiếu tác dụng phụ như payment, inventory hoặc ledger.
- Kết quả cuối: committed, rejected, compensated hoặc unresolved.

Các giao dịch unresolved phải được điều tra. Không xóa bản ghi hoặc gửi lại thao tác ghi chỉ vì response bị mất. Nếu có giao dịch thử tạo tác dụng thật trong sandbox của nhà cung cấp, xử lý theo quy tắc riêng của sandbox.

### Kiểm tra bất biến dữ liệu

Ví dụ:
- Không có đơn được xác nhận mà thiếu tham chiếu thanh toán hợp lệ.
- Không có giao dịch bị ghi hai lần cho cùng idempotency key.
- Tổng số dư hoặc số lượng tồn kho tuân thủ bất biến.
- Event version cũ không ghi đè trạng thái mới.
- Dữ liệu thuộc đúng tenant và đúng đối tượng.
- Bản ghi được xác nhận trước sự cố không mất vượt RPO đã định.

Nếu dữ liệu sai lệch được phát hiện, môi trường chưa sạch. Giữ bằng chứng, cách ly dữ liệu nếu cần và chuyển sang quy trình reconciliation/data repair có owner.

## 8. Dọn queue, task, message và tác vụ nền

Queue có thể vẫn chứa message được tạo trong thí nghiệm hoặc message được redeliver khi consumer dừng. Cleanup cần xác định mỗi message được xử lý, giữ lại hay cách ly theo đúng semantics.

### Những gì cần kiểm tra

- Queue depth và oldest message age.
- Enqueue rate và completion rate sau khi fault gỡ.
- Message đang in-flight hoặc chưa ACK.
- Retry count, visibility timeout và dead-letter queue.
- Consumer offset và partition assignment.
- Task bị hủy hoặc hết deadline.
- Message trùng, sai thứ tự hoặc không có handler.
- Scheduler job hoặc delayed task do thí nghiệm tạo.

Không xóa toàn bộ queue để làm môi trường sạch. Message có thể chứa công việc hợp lệ của nhóm khác hoặc giao dịch đã được chấp nhận. Chỉ xử lý message có thể nhận diện thuộc thí nghiệm và theo chính sách của queue.

### Drain backlog an toàn

Sau fault, backlog có thể lớn hơn bình thường. Tăng worker hoặc concurrency quá nhanh có thể gây quá tải cho database và dependency. Drain theo từng bước:
1. Xác minh dependency đã khỏe.
2. Chọn giới hạn consumer/concurrency an toàn.
3. Theo dõi completion rate, queue age, error ratio và tài nguyên.
4. Tăng capacity dần nếu cần.
5. Đối soát task đã hoàn tất và dead-letter.
6. Dừng drain khi backlog và tuổi task về ngưỡng chấp nhận.

Queue depth bằng zero không phải lúc nào cũng là yêu cầu; một hệ thống có traffic nền liên tục sẽ luôn có message. Tiêu chí nên là backlog thuộc thí nghiệm đã được xử lý và queue age nằm trong giới hạn.

## 9. Dọn dữ liệu và tài nguyên tạm do thí nghiệm tạo

Thí nghiệm có thể tạo namespace, container, volume, snapshot, file, test account, credential, object storage prefix, database schema hoặc dataset riêng.

### Phân loại trước khi xóa

| Loại | Cách xử lý |
|---|---|
| Tài nguyên tạm chỉ thuộc thí nghiệm | Xóa theo inventory sau khi xác minh không còn phụ thuộc |
| Dữ liệu thử cần giữ làm bằng chứng | Giữ theo retention và quyền truy cập đã định |
| Dữ liệu thử cần reset | Dùng quy trình reset đã kiểm chứng và chỉ trong phạm vi dataset thử |
| Dữ liệu thật bị ảnh hưởng | Không xóa; bảo toàn và xử lý theo incident/data repair |
| Tài nguyên dùng chung | Chỉ thay đổi theo owner và quy trình quản lý tài nguyên |
| Secret/credential thử | Thu hồi hoặc rotate theo kế hoạch; xác minh không còn được sử dụng |

Trước khi xóa resource:
- Xác minh Experiment ID và owner.
- Kiểm tra resource không còn được workload khác tham chiếu.
- Kiểm tra snapshot hoặc bằng chứng cần giữ đã được lưu.
- Dùng thao tác có phạm vi hẹp và có thể kiểm tra kết quả.
- Ghi lại resource ID đã xóa và thời điểm.

Không xóa theo wildcard hoặc tên gần đúng khi chưa xác nhận danh sách tài nguyên thực tế. Cleanup có thể phá hủy dữ liệu nếu phạm vi lựa chọn quá rộng.

### Temporary file và volume

Kiểm tra file tạm, dump, trace buffer, log bundle, volume thử, snapshot và mount. Một số artifact như heap dump hoặc packet capture có thể chứa thông tin nhạy cảm; giữ hoặc xóa theo retention và quyền truy cập đã phê duyệt.

## 10. Khôi phục cấu hình, feature flag và quyền truy cập

Thí nghiệm có thể thay đổi:
- Feature flag và fault toggle.
- Timeout, retry, circuit breaker và rate limit.
- Pool size, worker concurrency và autoscaling target.
- Endpoint, DNS, proxy và service mesh policy.
- Database role, replication mode hoặc read/write routing.
- Credential, token, certificate và secret reference.
- Sampling, alert silence và maintenance window.

Cách an toàn là khôi phục desired state hoặc phiên bản cấu hình đã lưu, sau đó kiểm tra effective config tại runtime. Không chỉ kiểm tra file cấu hình trong repository vì hệ thống có thể dùng giá trị override từ environment, control plane hoặc secret store.

### Feature flag và maintenance window

- Tắt flag chỉ dành cho thí nghiệm.
- Khôi phục giá trị flag trước thí nghiệm nếu đã thay đổi.
- Xác minh rollout đã áp dụng trên mọi instance.
- Gỡ silence/maintenance window có thời hạn.
- Kiểm tra alert route và notification được bật lại.
- Xác minh không có rule thử bị giữ lại trong config store.

Một cảnh báo bị silence có thể khiến môi trường trông yên tĩnh dù sự cố vẫn xảy ra. Cleanup phải xác minh hệ thống quan sát đã hoạt động trở lại, không chỉ xóa dấu hiệu trên dashboard.

### Credential và quyền

Thu hồi credential thử hoặc quyền tạm đã cấp. Kiểm tra quyền truy cập đã trở về chính sách mong muốn và không còn principal thử có quyền vượt phạm vi. Nếu credential dùng chung hoặc không thể thu hồi ngay, ghi rõ owner, hạn xử lý và biện pháp hạn chế.

## 11. Khôi phục observability và xác minh cảnh báo

Trong thí nghiệm, nhóm có thể thay đổi sampling, tạm silence alert, dừng exporter hoặc làm nghẽn log pipeline. Nếu không khôi phục, lần vận hành tiếp theo có thể thiếu bằng chứng.

Kiểm tra:
- Exporter/agent/collector hoạt động và gửi mẫu mới.
- Scrape target hoặc event source không còn bị bỏ sót.
- Log pipeline không còn buffer backlog ngoài giới hạn.
- Trace sampling được trả về cấu hình mong muốn.
- Metric label/cardinality không tăng do ID thí nghiệm.
- Alert rule và route đã được bật lại.
- Silence và maintenance window đã hết hoặc được gỡ.
- Notification test tới đúng owner nếu quy trình yêu cầu.

### No-data không phải là healthy

Nếu dashboard không có lỗi vì collector đã dừng, điều đó không chứng minh dịch vụ khỏe. Kiểm tra timestamp của mẫu mới nhất, scrape status và số target đang được quan sát. Với các tín hiệu quan trọng, cần có cảnh báo riêng khi telemetry mất hoặc stale.

### Giữ bằng chứng nhưng tránh giữ tác động

Có thể giữ log, trace, metric và fault timeline của thí nghiệm làm bằng chứng. Việc giữ artifact không đồng nghĩa giữ fault. Phân biệt:
- Artifact phục vụ phân tích: được lưu theo retention.
- Cấu hình hoặc rule tạo fault: phải gỡ.
- Dữ liệu thử: giữ hoặc xóa theo chính sách.
- Alert silence: phải gỡ hoặc hết hạn đúng thời điểm.

## 12. Quy trình cleanup theo thứ tự phụ thuộc

Cleanup cần được thực hiện theo thứ tự giúp ngăn phát sinh tác động mới và không phụ thuộc vào thành phần đang bị lỗi.

Một trình tự tham khảo:

~~~text
Kết thúc hoặc abort thí nghiệm
             |
             v
Ngừng tạo workload/fault mới
             |
             v
Chụp bằng chứng cần thiết nếu an toàn
             |
             v
Gỡ fault và khôi phục đường kết nối
             |
             v
Khôi phục compute, worker và dependency
             |
             v
Xử lý request/task/message đang dở
             |
             v
Đối soát dữ liệu và tác dụng nghiệp vụ
             |
             v
Khôi phục config, quyền và observability
             |
             v
Chạy smoke test và kiểm tra SLI
             |
             v
Xác nhận clean hoặc ghi cleanup incomplete
~~~

Trình tự thực tế phụ thuộc fault. Ví dụ, nếu network rule đang chặn database, cần gỡ rule trước khi yêu cầu ứng dụng chạy query xác minh. Nếu failover đã chuyển quyền ghi, không được khôi phục primary cũ trước khi đồng bộ dữ liệu và xác nhận fencing.

### Mỗi bước cần có điều kiện vào và ra

Một bước cleanup nên ghi:
- Trạng thái trước khi thực hiện.
- Tài nguyên và phạm vi bị tác động.
- Hành động chính xác.
- Kết quả mong đợi.
- Cách xác minh độc lập.
- Cách xử lý khi bước thất bại.
- Bước tiếp theo được phép thực hiện.

Không đánh dấu một bước thành công chỉ vì lệnh cleanup trả exit code 0. Kiểm tra trạng thái thực tế ở lớp phù hợp.

## 13. Làm cleanup idempotent và có thể tiếp tục sau gián đoạn

Cleanup có thể bị ngắt do mất kết nối, controller restart hoặc người vận hành kết thúc phiên. Runbook và automation nên cho phép tiếp tục mà không tạo thêm tác dụng phụ.

### Cleanup idempotent

Một thao tác idempotent có thể chạy nhiều lần mà trạng thái cuối không thay đổi sau lần thành công đầu tiên. Ví dụ:
- Xóa một fault rule nếu nó còn tồn tại; nếu đã xóa thì xác nhận không còn.
- Đưa config về giá trị baseline đã lưu thay vì cộng/trừ tương đối.
- Đảm bảo worker count bằng desired count thay vì tăng thêm một worker mỗi lần chạy.
- Kiểm tra resource đã được giải phóng trước khi yêu cầu giải phóng lần nữa.
- Đánh dấu task thử đã được đối soát bằng ID duy nhất.

Tránh thao tác cleanup dựa trên giả định rằng lần chạy trước chưa làm gì. Lưu trạng thái từng bước và kết quả để có thể tiếp tục từ điểm an toàn.

### Trạng thái cleanup

Có thể quản lý bằng state machine:

~~~text
PLANNED
   |
   v
RUNNING
   |
   +----> COMPLETED
   |
   +----> ABORTED
              |
              v
        CLEANUP_PENDING
              |
              v
        CLEANUP_RUNNING
              |
       +------+------+
       |             |
       v             v
   VERIFIED      NEEDS_ACTION
       |
       v
     CLOSED
~~~

COMPLETED hoặc ABORTED mô tả kết quả thí nghiệm. VERIFIED cho biết các điều kiện cleanup đã được kiểm tra. CLOSED chỉ nên dùng khi mọi việc bắt buộc đã hoàn tất hoặc phần còn lại đã được chấp nhận theo quy trình có thẩm quyền.

Nếu cần giữ lại một khác biệt có phê duyệt, ghi rõ nó là approved residue, có owner và hạn xem xét. Không dùng trạng thái VERIFIED nếu còn một fault ngoài kế hoạch hoặc dữ liệu chưa rõ.

### Lease và TTL

TTL có thể tự hết hiệu lực cho fault tạm thời, nhưng vẫn cần kiểm tra:
- Rule thực tế đã hết hiệu lực.
- Resource bị dừng đã được khởi động lại nếu cần.
- Dữ liệu và queue đã được xử lý.
- Không còn controller hoặc agent giữ trạng thái cũ.
- Dịch vụ đã được kiểm tra sau khi fault hết hạn.

TTL không tự khôi phục giao dịch, dữ liệu hoặc topology.

## 14. Xác minh môi trường sạch bằng nhiều lớp bằng chứng

Không có một tín hiệu duy nhất đủ để chứng minh môi trường sạch. Cần kết hợp desired state, control plane, data plane, telemetry và kiểm tra nghiệp vụ.

| Lớp | Kiểm tra | Bằng chứng |
|---|---|---|
| Fault inventory | Không còn fault rule hoặc agent tác động | Danh sách fault ID, trạng thái controller/agent |
| Compute | Instance/worker/replica đúng desired state | Orchestrator state, readiness và capacity |
| Network | Route/policy/proxy/DNS đúng cấu hình | Config diff, probe và request thực tế |
| Dependency | API/query/kết nối hoạt động đúng | Health check chuyên biệt, latency và error ratio |
| Database | Role, replication và transaction nhất quán | Role/epoch, lag, transaction reconciliation |
| Queue | Consumer hoạt động và backlog trong giới hạn | Depth, age, offset, dead-letter và task state |
| Data | Không có mất/trùng/sai lệch chưa giải thích | Invariant check, audit và đối soát |
| Config/security | Flag, secret, quyền và endpoint đúng | Effective config, access audit |
| Observability | Metric/log/trace/alert hoạt động | Fresh sample, target health, notification test |
| Business journey | Hành trình tối thiểu hoàn tất | Smoke transaction có ID và kết quả cuối |

### Kiểm tra SLI sau cleanup

Dưới workload xác minh nhỏ và an toàn, đo:
- Request success ratio.
- Task completion và oldest task age.
- Journey success.
- p95/p99 latency.
- Dependency timeout/error.
- Queue backlog và drain rate.
- Replication lag và data invariant.
- Resource saturation.

So sánh với dải baseline khi điều kiện tương đương. Nếu traffic hoặc workload hiện tại khác, dùng ngưỡng SLO và desired state thay vì yêu cầu metric khớp tuyệt đối với số đo cũ.

### Smoke test có thể đối soát

Smoke test nên thực hiện một số thao tác nhỏ:
1. Request đọc tới dependency trọng yếu.
2. Request ghi vào dataset thử có định danh riêng.
3. Task nền đi từ enqueue tới trạng thái cuối.
4. Một hành trình nghiệp vụ tối thiểu.
5. Đọc lại kết quả từ nguồn có thẩm quyền.
6. Kiểm tra không có tác dụng phụ trùng.
7. Xác minh log/metric/trace của smoke test xuất hiện.

Không dùng dữ liệu thật hoặc thao tác tài chính thật nếu môi trường và quy trình không cho phép. Smoke test phải có cleanup riêng và không để lại dữ liệu không được nhận diện.

## 15. Tiêu chí kết luận clean, approved residue hoặc cleanup incomplete

Một báo cáo nên phân loại trạng thái thay vì chỉ ghi “cleanup done”.

### Clean

Chỉ kết luận clean khi:
- Fault inventory đã được kiểm tra và không còn tác động.
- Desired state của hạ tầng và cấu hình được xác minh.
- Dữ liệu, task, message và giao dịch thử đã được xử lý.
- SLI và smoke test đáp ứng tiêu chí sau cleanup.
- Telemetry và cảnh báo hoạt động.
- Không còn việc cleanup bắt buộc đang chờ.

### Restored with approved residue

Dùng khi còn dấu vết được phép giữ:
- Log/trace/metric cần lưu làm bằng chứng.
- Dataset thử được giữ trong namespace cô lập theo retention.
- Topology sau failover được giữ tạm theo quyết định vận hành.
- Snapshot cần giữ tới khi hoàn tất phân tích.

Mỗi residue cần owner, lý do, phạm vi, thời hạn và điều kiện xóa/hoàn tất. Nó không được tạo ra fault hoặc rủi ro ngoài kiểm soát.

### Cleanup incomplete / not clean

Dùng khi:
- Fault chưa được xác nhận đã gỡ.
- Instance, worker hoặc replica sai trạng thái.
- Queue/task/giao dịch chưa rõ kết quả.
- Dữ liệu có sai lệch chưa được đối soát.
- Cảnh báo hoặc telemetry bị tắt/mất.
- Smoke test thất bại.
- Có resource tạm chưa xác định owner.
- Bằng chứng không đủ để xác minh trạng thái.

Mỗi mục chưa hoàn tất cần ghi mức ảnh hưởng, người chịu trách nhiệm, bước tiếp theo và thời hạn. Nếu có nguy cơ ảnh hưởng người dùng hoặc dữ liệu, xử lý theo quy trình incident thay vì tiếp tục đóng thí nghiệm.

## 16. Ví dụ thực hành: kiểm tra sạch sau network fault và worker failover

Giả sử thí nghiệm làm chậm kết nối tới database và dừng một worker để kiểm tra retry cùng khả năng xử lý lại task.

### Trước khi chạy

Nhóm lưu:
- Experiment ID và danh sách instance/worker được phép tác động.
- Network rule ID và cấu hình delay ban đầu.
- Worker desired count và consumer assignment.
- Queue depth, oldest message age và task ID thuộc dataset thử.
- Database role, replication lag và số transaction đã xác nhận.
- SLI baseline và trạng thái telemetry.

### Kết thúc fault

Sau khi kết thúc:
1. Ngừng workload generator.
2. Gỡ network delay rule và xác minh rule không còn ở proxy/agent.
3. Khởi động worker thay thế theo desired state.
4. Kiểm tra consumer group và partition assignment ổn định.
5. Theo dõi redelivery và drain task backlog có giới hạn.
6. Đối soát task ID, transaction ID và các tác dụng phụ.
7. Kiểm tra connection pool và circuit breaker của ứng dụng.
8. Xác minh metric/log/trace tiếp tục được thu thập.
9. Chạy smoke test đọc/ghi trên dataset thử.

### Kết quả giả định

- Network rule đã gỡ ở controller nhưng một sidecar vẫn giữ delay policy.
- Worker count đã đủ nhưng một partition chưa có consumer.
- Một task đã được xử lý nghiệp vụ nhưng ACK bị mất nên được giao lại.
- Idempotency ngăn tác dụng phụ trùng; task cuối cùng chuyển sang trạng thái hoàn tất.
- Sau khi sidecar đồng bộ policy và consumer assignment ổn định, latency và queue age trở về dải chấp nhận.

Trong trường hợp này, môi trường chưa thể được đánh dấu clean ở lần kiểm tra đầu. Chỉ sau khi policy thực tế được gỡ, partition có consumer, task được đối soát và smoke test đạt, nhóm mới có đủ bằng chứng để kết luận cleanup verified.

Ví dụ cho thấy kiểm tra cả control plane và data plane là cần thiết. Một lệnh báo thành công hoặc số worker đúng không chứng minh mọi thành phần đã trở lại trạng thái mong muốn.

## 17. Bằng chứng và mẫu báo cáo cleanup

Báo cáo nên liên kết mọi bằng chứng với Experiment ID để người khác có thể truy nguyên.

### Bằng chứng cần lưu

- Experiment ID, owner, môi trường và thời gian.
- Baseline/desired state trước thí nghiệm.
- Danh sách resource và fault ID đã tạo.
- Thời điểm ngừng workload, gỡ fault và khôi phục từng thành phần.
- Kết quả config diff và fault inventory.
- Trạng thái compute, network, dependency, database và queue.
- Danh sách task/giao dịch đã đối soát.
- Kết quả invariant check và smoke test.
- Metric trước/sau, SLI, latency, backlog và replication lag.
- Trạng thái telemetry, alert và notification.
- Resource hoặc residue được giữ lại, owner và thời hạn.
- Mục cleanup chưa hoàn tất và kế hoạch xử lý.

### Mẫu báo cáo

~~~text
Experiment ID:
Environment:
Owner:
Experiment result: COMPLETED / ABORTED
Cleanup state: CLEAN / APPROVED_RESIDUE / INCOMPLETE

Baseline reference:
Desired state reference:
Fault IDs:
Resources created or changed:

Fault removal:
- Fault rule inventory:
- Controller/agent verification:
- Data-plane verification:

Environment restoration:
- Compute and workers:
- Network and dependencies:
- Database and replication:
- Queue and tasks:
- Config and access:
- Observability:

Data reconciliation:
- Transactions checked:
- Duplicate/lost/unknown effects:
- Invariant check:

Smoke test:
- Read:
- Write:
- Background task:
- Business journey:

SLI after cleanup:
- Success ratio:
- Latency:
- Queue age:
- Replication lag:

Approved residue:
- Resource:
- Owner:
- Expiry/review date:

Outstanding actions:
- Action:
- Owner:
- Due date:

Evidence links:
Final verification:
~~~

Không điền “PASS” nếu trường chưa được kiểm tra. Ghi NOT_VERIFIED hoặc NOT_APPLICABLE kèm lý do để người đọc phân biệt khoảng trống bằng chứng với kết quả đạt.

## 18. Những sai lầm thường gặp

**Chỉ dừng fault controller.** Rule có thể còn trên node hoặc sidecar. Xác minh trạng thái ở data plane.

**Coi Running là Ready.** Instance có thể chưa kết nối dependency hoặc chưa nhận traffic đúng. Kiểm tra readiness và giao dịch nghiệp vụ.

**Reset toàn bộ queue.** Có thể xóa công việc hợp lệ hoặc che giấu message đã được chấp nhận. Phân loại theo ID và xử lý theo semantics.

**Xóa dữ liệu chưa rõ kết quả.** Có thể che mất giao dịch đã commit hoặc sai lệch dữ liệu. Đối soát trước khi xóa.

**Tự động failback về primary cũ.** Primary mới có thể chứa dữ liệu mới nhất. Failback phải theo runbook và có fencing/replication verification.

**Chỉ kiểm tra control plane.** Config đã cập nhật chưa chắc mọi node đã nhận. Kiểm tra hành vi thực tế và trạng thái agent.

**Chỉ kiểm tra metric trở về baseline.** Metric có thể bình thường trong khi task cũ, dữ liệu sai hoặc alert silence còn tồn tại. Kiểm tra nhiều lớp.

**Gọi môi trường clean dù còn việc pending.** Việc chưa hoàn tất phải có trạng thái, owner và hạn xử lý; không được ẩn trong ghi chú.

**Xóa artifact bằng wildcard.** Có thể xóa dữ liệu của thí nghiệm hoặc nhóm khác. Dùng inventory có định danh và xác nhận phạm vi.

**Không kiểm tra telemetry sau thí nghiệm.** Collector hoặc alert có thể vẫn bị tắt, làm môi trường mất khả năng phát hiện sự cố tiếp theo.

**Nhầm cleanup với RTO/RPO.** Dịch vụ phục hồi không có nghĩa cleanup hoàn tất; cleanup hoàn tất cũng không chứng minh RTO/RPO đạt. Đo và báo cáo hai mục tiêu riêng.

## 19. Checklist kiểm tra môi trường sạch

### Trước khi kết thúc thí nghiệm

- [ ] Experiment ID, owner và phạm vi resource được ghi nhận.
- [ ] Baseline và desired state có thể truy xuất.
- [ ] Fault ID, config diff và resource inventory đầy đủ.
- [ ] Dữ liệu, task và giao dịch thử có định danh đối soát.
- [ ] Runbook cleanup và điều kiện dừng đã được xác định.

### Sau khi gỡ fault

- [ ] Fault rule đã được gỡ ở controller và data plane.
- [ ] Không còn delay, packet loss, block, response override hoặc stressor.
- [ ] Instance, worker, replica và consumer ở đúng desired state.
- [ ] Network, DNS, proxy, route và policy đã được xác minh.
- [ ] Connection pool và circuit breaker hoạt động đúng.
- [ ] Database role, replication và quyền ghi được xác minh.
- [ ] Queue, task, message và dead-letter được xử lý theo quy tắc.
- [ ] Giao dịch unresolved được đối soát trước khi retry hoặc xóa.
- [ ] Dữ liệu thử và resource tạm được giữ/xóa theo inventory.
- [ ] Feature flag, config, secret và quyền tạm đã được khôi phục.
- [ ] Telemetry, alert, route và notification hoạt động trở lại.
- [ ] Smoke test đọc/ghi/task/journey đạt.
- [ ] SLI và trạng thái dữ liệu nằm trong ngưỡng chấp nhận.
- [ ] Residue được phê duyệt có owner và thời hạn.
- [ ] Không còn cleanup action bắt buộc chưa có owner.

### Khi đóng thí nghiệm

- [ ] Trạng thái được ghi là CLEAN, APPROVED_RESIDUE hoặc INCOMPLETE.
- [ ] Mọi bằng chứng gắn với Experiment ID.
- [ ] Các giới hạn và sai lệch chưa xử lý được công khai.
- [ ] Người xác minh và thời điểm xác minh được ghi nhận.
- [ ] Báo cáo không nhầm cleanup với kết quả SLO hoặc RTO/RPO.

Kiểm tra môi trường sạch sau khi kết thúc thí nghiệm bảo đảm fault injection không để lại tác động ngoài dự kiến và lần kiểm thử tiếp theo bắt đầu từ một trạng thái có thể hiểu, đo và lặp lại. Khi baseline, inventory, cleanup và bằng chứng được quản lý theo Experiment ID, nhóm có thể xác nhận môi trường thực sự an toàn, xử lý rõ phần residue được phép giữ và chuyển các khoảng trống chưa khắc phục thành hành động có owner.
