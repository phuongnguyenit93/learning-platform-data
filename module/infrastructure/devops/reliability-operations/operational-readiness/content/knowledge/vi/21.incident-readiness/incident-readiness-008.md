# Xác minh tiêu chí phục hồi và kết thúc sự cố

Một dashboard chuyển xanh hoặc một alert được resolve chưa đủ để kết luận sự cố đã kết thúc. Traffic có thể vẫn đang bị chặn, queue còn backlog, dữ liệu chưa được đối soát, một vùng vẫn lỗi hoặc người dùng chưa hoàn thành được hành trình quan trọng. Nếu đóng incident quá sớm, nhóm trực có thể mất đầu mối điều phối trong khi tác động vẫn tiếp diễn. Ngược lại, giữ incident mở vô thời hạn dù dịch vụ đã ổn định cũng làm mờ trách nhiệm và khiến báo cáo vận hành không phản ánh đúng trạng thái.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, xác minh phục hồi là bước cuối của ứng phó sự cố và là bằng chứng quan trọng khi bàn giao dịch vụ. Bài học này hướng dẫn cách định nghĩa recovery criteria trước khi sự cố xảy ra, phân biệt mitigation với service recovery và incident closure, xác minh hành trình người dùng, SLI/SLO, dữ liệu, queue và dependency, đánh giá rủi ro còn lại, thống nhất quyền quyết định đóng sự cố, truyền thông kết quả và theo dõi sau phục hồi. Mục tiêu là bảo đảm quyết định kết thúc sự cố dựa trên bằng chứng kỹ thuật và nghiệp vụ, có người chịu trách nhiệm và có điều kiện mở lại rõ ràng.

## 1. Phân biệt mitigation, recovery, resolution và closure

Các trạng thái này thường diễn ra liên tiếp nhưng không đồng nghĩa. Một incident có thể giảm tác động trước khi nguyên nhân gốc được xử lý; service có thể phục hồi trong khi công việc đối soát hoặc follow-up vẫn còn.

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| **Mitigation** | Giảm hoặc khoanh vùng tác động để ngăn sự cố lan rộng. | Tắt feature lỗi, chuyển traffic, giới hạn request hoặc pause consumer. |
| **Service recovery** | Dịch vụ đã đáp ứng các tiêu chí hoạt động và nghiệp vụ đã định nghĩa. | Người dùng checkout được, error/latency ổn định, backlog được xử lý theo mục tiêu. |
| **Technical resolution** | Nguyên nhân gây sự cố đã được loại bỏ hoặc sửa theo phạm vi kỹ thuật đã xác định. | Bản sửa đã triển khai, cấu hình sai được sửa và lỗi không còn tái diễn trong kiểm tra. |
| **Incident closure** | Incident commander/owner xác nhận incident đủ điều kiện đóng, evidence và trách nhiệm còn lại đã được ghi nhận. | Impact kết thúc, trạng thái được thông báo, residual risk có owner và follow-up được tạo. |
| **Post-incident follow-up** | Điều tra sâu, postmortem và cải tiến dài hạn sau khi incident được đóng. | Root cause analysis, corrective action và review runbook/alert. |

Không phải incident nào cũng cần biết root cause đầy đủ trước khi đóng. Nếu dịch vụ đã phục hồi, nguyên nhân còn điều tra được tách thành follow-up có owner và deadline. Ngược lại, không được tuyên bố service recovery chỉ vì đã áp dụng mitigation nếu hành trình người dùng hoặc dữ liệu vẫn chưa đạt.

### 1.1. Trạng thái degraded có thể được chấp nhận có điều kiện

Một số dịch vụ có thể hoạt động ở chế độ suy giảm có kiểm soát, ví dụ tắt chức năng phụ, giới hạn tải hoặc chuyển sang read-only. Đây có thể là trạng thái phục hồi tạm thời nếu service owner và incident commander chấp nhận, người dùng được thông báo và rủi ro còn lại có thời hạn. Incident record phải ghi rõ dịch vụ chưa trở lại đầy đủ, chức năng nào bị giới hạn và tiêu chí nào còn chưa đạt.

### 1.2. Định nghĩa recovery criteria trước incident

Recovery criteria nên được ghi trong runbook hoặc incident playbook, gồm:

- Hành trình người dùng và chức năng nào phải hoạt động.
- SLI/SLO, guardrail và khoảng quan sát cần đạt.
- Dữ liệu/invariant nào phải được xác minh.
- Queue, background job và replication lag phải ở trạng thái nào.
- Dependency và vùng triển khai nào cần kiểm tra.
- Điều kiện security/safety nào phải được khôi phục.
- Ai xác nhận từng phần và ai có quyền tuyên bố phục hồi.
- Khi nào được mở traffic, resume worker hoặc kết thúc maintenance mode.
- Điều kiện nào khiến incident phải mở lại.

Không đặt các ngưỡng minh họa trong runbook làm chuẩn chung. Ngưỡng thực tế phải theo SLO, RTO/RPO, deadline nghiệp vụ và risk policy của dịch vụ.

## 2. Xác định phạm vi ảnh hưởng trước khi kiểm tra phục hồi

Không thể xác minh recovery nếu chưa biết sự cố đã ảnh hưởng đến đâu. Phạm vi kiểm tra cần bao phủ các service, region, tenant, route, dữ liệu và dependency liên quan.

### 2.1. Lập impact map

Ghi nhận:

- Service, component, cluster, region hoặc zone bị ảnh hưởng.
- Hành trình người dùng, API, job hoặc giao dịch không hoạt động.
- Nhóm khách hàng/tenant hoặc loại tài khoản bị ảnh hưởng.
- Khoảng thời gian bắt đầu, thời gian phát hiện và thời gian kết thúc tác động.
- Request, transaction, message hoặc record có thể bị lỗi, mất, trùng hoặc xử lý trễ.
- Upstream/downstream dependency bị ảnh hưởng dây chuyền.
- Traffic đã bị chuyển hướng, chặn, shed hoặc giới hạn trong thời gian mitigation.
- Chức năng còn ở degraded mode hoặc feature flag vẫn bị tắt.

### 2.2. Phân biệt phạm vi đã kiểm tra và chưa kiểm tra

Một phép thử thành công ở một region không chứng minh các region khác đã phục hồi. Một synthetic check trên tài khoản test không chứng minh mọi tenant đã có thể sử dụng. Ghi rõ coverage của từng kiểm tra, các nhóm chưa có dữ liệu và lý do.

### 2.3. Kiểm tra traffic và mẫu quan sát

Metric có thể trông tốt vì traffic bị chuyển sang nơi khác hoặc bị chặn. Khi xem success rate, latency và error count, cần kiểm tra đồng thời:

- Request volume có trở lại mức kỳ vọng không?
- Traffic distribution theo region/route/tenant có bình thường không?
- Có route hoặc nhóm người dùng bị loại khỏi phép đo không?
- Synthetic traffic có đang chiếm phần lớn sample không?
- Có retry tăng cao khiến request thành công cuối cùng che đi lỗi ban đầu không?
- Traffic bị shed hoặc rate-limit có được tính đúng vào impact không?

Không tuyên bố availability phục hồi chỉ từ tỷ lệ thành công nếu denominator đã giảm bất thường.

## 3. Xác minh sức khỏe kỹ thuật của service

Health check là một lớp bằng chứng, nhưng mỗi loại probe có ý nghĩa riêng. Cần kiểm tra runtime thực tế và xác nhận mọi workload liên quan đã hội tụ về trạng thái dự kiến.

### 3.1. Runtime và deployment state

Kiểm tra:

- Replica/pod/instance mong muốn, ready, available và đang phục vụ traffic.
- Artifact/version/digest đúng target sau deploy hoặc rollback.
- Không còn process cũ, replica lỗi hoặc endpoint stale ngoài kế hoạch.
- Worker, scheduler, cron, consumer và background job đã hoạt động đúng.
- Restart/crash loop, OOM, thread/connection pool và resource pressure ổn định.
- Autoscaling, failover và service discovery hoạt động như dự kiến.
- Config revision, secret/certificate và feature flag phù hợp với runtime.

### 3.2. Readiness, liveness và startup probe

- **Startup probe** cho biết ứng dụng đã hoàn tất khởi tạo.
- **Readiness probe** cho biết instance có thể nhận traffic.
- **Liveness probe** cho biết process cần được restart hay không theo semantics của nền tảng.

Một probe trả success không thay thế smoke test nghiệp vụ. Kiểm tra endpoint health có phản ánh đúng dependency thiết yếu và không bị cấu hình quá dễ để luôn trả thành công khi service không thể phục vụ request.

### 3.3. Dependency health

Kiểm tra các dependency trong service map:

- Database primary/replica, connection, lock, query latency và replication lag.
- Cache availability, hit rate, eviction và dữ liệu stale.
- Message broker, queue depth, oldest age, consumer lag và DLQ.
- Identity provider, payment, email, search, object storage và API đối tác.
- DNS, TLS, certificate chain, load balancer, firewall và network route.
- Secret manager, KMS, configuration service và telemetry pipeline.

Không cần mọi dependency phải hoàn hảo mới được phục hồi nếu một số chức năng phụ không nằm trong recovery objective. Tuy nhiên, mọi degraded dependency phải được ghi rõ tác động và owner.

## 4. Xác minh hành trình người dùng và kết quả nghiệp vụ

Service recovery cần được chứng minh bằng những hành động đại diện mà người dùng thực hiện. Health endpoint, deployment status hoặc một API đơn lẻ có thể không phát hiện lỗi xuyên nhiều thành phần.

### 4.1. Chọn hành trình trọng yếu

Từ service purpose và SLO, chọn các luồng cần xác minh, ví dụ:

- Đăng nhập, xác thực và kiểm tra quyền.
- Tạo/đọc/cập nhật đối tượng quan trọng.
- Checkout, payment authorization và xác nhận đơn.
- Gửi/nhận message hoặc hoàn tất workflow bất đồng bộ.
- Tải/lưu file và truy cập object storage.
- Tìm kiếm hoặc đọc dữ liệu đã cập nhật.
- Hoàn tất tác vụ batch theo deadline.

### 4.2. Smoke test và synthetic journey

Smoke test nên có expected result, môi trường, dữ liệu test và người chịu trách nhiệm. Synthetic journey có thể chạy từ điểm vào gần giống người dùng để kiểm tra nhiều dependency cùng lúc.

Khi kiểm tra:

- Dùng tài khoản test/sandbox hoặc giao dịch được kiểm soát.
- Xác minh response, trạng thái lưu trữ và side effect cần thiết.
- Kiểm tra authorization và tenant boundary.
- Kiểm tra retry/timeout không tạo duplicate transaction.
- Kiểm tra hành trình thành công từ đầu đến cuối, không chỉ từng API riêng.
- Ghi lại thời điểm, build/config revision và kết quả.

Không thực hiện giao dịch thật có thể thu tiền, gửi thông báo hoặc tạo nghĩa vụ pháp lý nếu chưa có approval và cơ chế bù phù hợp.

### 4.3. Kiểm tra nghiệp vụ theo nguồn chuẩn

Với dữ liệu quan trọng, đối chiếu với system of record:

- Order/payment: số lượng, trạng thái, amount theo currency, transaction reference và duplicate.
- Inventory: reservation, release, shipment và quantity.
- Identity: account state, role/permission và access audit.
- File/document: object count, checksum, version và access policy.
- Event workflow: event ID, sequence, consumer result và completion state.

Không chỉ dựa vào log “success” của ứng dụng nếu chưa xác minh kết quả đã commit ở nguồn dữ liệu chuẩn.

## 5. Xác minh SLI/SLO và thời gian ổn định

Một service có thể hồi phục trong vài phút nhưng tái phát khi traffic tăng. Recovery criteria cần có khoảng quan sát đủ đại diện để xác nhận trạng thái ổn định.

### 5.1. Chọn SLI cần theo dõi

| Nhóm SLI/metric | Điều cần xác minh |
|---|---|
| Availability/success rate | Request đủ điều kiện thành công theo định nghĩa SLI. |
| Latency | Percentile và timeout đáp ứng mục tiêu của hành trình. |
| Traffic | Volume và phân bố trở lại vùng kỳ vọng; không bị chặn ngoài ý muốn. |
| Error rate | Lỗi ứng dụng và dependency giảm về mức chấp nhận. |
| Saturation | CPU, memory, connection, disk và thread pool còn headroom. |
| Queue/freshness | Oldest age, consumer lag và processing deadline đạt mục tiêu. |
| Data integrity | Invariant, reconciliation và replication consistency đạt. |
| Business outcome | Giao dịch, đơn hàng, thanh toán hoặc workflow hoàn tất đúng. |

### 5.2. Xác định recovery observation window

Khoảng quan sát cần phản ánh:

- Chu kỳ traffic cao/thấp và seasonality liên quan.
- Thời gian queue drain hoặc batch hoàn tất.
- Độ trễ metric và thời gian alert evaluation.
- Thời gian dependency có thể tái phát lỗi.
- SLO window và mức độ nghiêm trọng của incident.
- Khả năng quan sát đủ traffic/sample để đưa ra kết luận.

Không dùng một khoảng thời gian cố định cho mọi service. Một API có traffic liên tục có thể cần quan sát nhiều cửa sổ liên tiếp; một batch service cần chờ hết chu kỳ batch; một hệ thống có traffic theo mùa có thể cần theo dõi thêm sau khi đóng incident.

### 5.3. So sánh với baseline và SLO

Đối chiếu metric hiện tại với baseline trước incident, SLO target và guardrail. Baseline không phải lúc nào cũng là trạng thái tốt; nếu trước incident service đã có vấn đề, phải dùng mục tiêu đã duyệt làm chuẩn.

Kiểm tra:

- SLI nằm trong SLO hoặc recovery threshold đã định nghĩa.
- Error budget burn không còn ở mức yêu cầu incident response.
- Latency và throughput ổn định khi traffic trở lại.
- Không có saturation tăng dần hoặc retry storm.
- Không có alert critical đang firing hoặc bị silence ngoài dự kiến.
- Metric không bị thiếu hoặc sai do telemetry pipeline hỏng.

### 5.4. Tránh kết luận sai từ metric tổng hợp

Metric tổng có thể che một route, region hoặc tenant bị lỗi. Phân rã theo những dimension có ý nghĩa và kiểm tra nhóm người dùng chịu ảnh hưởng. Tránh tạo cardinality không giới hạn; dùng route template, region, service tier hoặc tenant class đã được kiểm soát.

## 6. Xác minh dữ liệu, queue và tác vụ đang dở

Sau incident, trạng thái kỹ thuật có thể đã xanh nhưng dữ liệu chưa nhất quán hoặc công việc bất đồng bộ chưa hoàn tất. Đây là lý do cần kiểm tra cả trạng thái đang chạy và hậu quả tích lũy trong thời gian sự cố.

### 6.1. Data integrity và reconciliation

Kiểm tra theo domain:

- Constraint, unique key, foreign key và orphan record.
- State transition hợp lệ, sequence/version và duplicate detection.
- Row count/aggregate theo partition hoặc khoảng thời gian.
- Checksum/hash khi phù hợp.
- Tổng tiền theo currency, trạng thái thanh toán và provider reference.
- Replication lag, transaction log và data freshness.
- Record đã commit nhưng client nhận timeout hoặc kết quả không xác định.

So sánh với baseline và system of record. Giải thích delta hợp lệ phát sinh sau checkpoint; không yêu cầu số liệu phải bằng baseline nếu hệ thống vẫn tiếp tục nhận giao dịch.

### 6.2. Queue, event và consumer

Xác minh:

- Oldest message age và queue depth đang giảm hoặc nằm trong mục tiêu.
- Consumer lag, retry rate và DLQ không tăng ngoài dự kiến.
- Event schema tương thích với consumer đang chạy.
- Offset/sequence và checkpoint không bị lùi hoặc bỏ qua.
- Replay/redrive đã giữ idempotency key và không tạo side effect trùng.
- Message hết hạn hoặc poison message có kết quả/owner rõ.

Không tuyên bố phục hồi chỉ vì consumer process đã chạy. Cần chứng minh backlog đã được xử lý hoặc có kế hoạch còn lại với deadline và owner.

### 6.3. Background job và workflow

Kiểm tra job đang chạy dở, scheduler, lock/lease, retry queue, workflow timeout và catch-up policy. Xác nhận job nào cần resume, hủy, chạy lại hoặc compensation. Không chạy lại toàn bộ batch nếu không biết batch nào đã commit.

### 6.4. Side effect với hệ thống bên ngoài

Payment, email, SMS, webhook, fulfillment và API đối tác không tự được đảo khi service phục hồi. Tra cứu trạng thái bằng provider reference/idempotency key; xác định thao tác đã hoàn tất, thất bại hay không rõ. Tạo compensation theo quy trình nghiệp vụ và ghi nhận các trường hợp cần follow-up.

## 7. Xác minh security và safety sau incident

Nếu incident liên quan đến bảo mật, credential, quyền truy cập hoặc dữ liệu, service recovery còn phải chứng minh trạng thái an toàn đã được khôi phục.

Kiểm tra phù hợp với incident:

- Principal, session, API key hoặc certificate bị ảnh hưởng đã được revoke/rotate đúng cách.
- Quyền tạm thời và break-glass đã được thu hồi hoặc có expiry/owner.
- Network rule, WAF policy và security control đã trở lại trạng thái được duyệt.
- Không còn workload hoặc artifact bị compromise tiếp tục phục vụ traffic.
- Log/audit/evidence đã được bảo toàn theo incident process.
- Dữ liệu bị truy cập/thay đổi trái phép đã được đánh giá và thông báo theo policy.
- Monitoring cho indicator of compromise hoặc hành vi bất thường vẫn hoạt động.

Không xóa log, snapshot hoặc artifact nghi bị compromise chỉ để làm sạch môi trường trước khi security owner xác nhận evidence đã được bảo toàn. Nếu chưa thể chứng minh an toàn, ghi rõ hạn chế và không tuyên bố incident security đã được giải quyết hoàn toàn.

## 8. Quyết định mở lại traffic và bỏ mitigation

Mitigation như rate limit, feature disable, maintenance mode, traffic shift hoặc consumer pause có thể cần duy trì trong lúc xác minh. Chỉ gỡ khi điều kiện phục hồi đã đạt và owner liên quan đồng ý.

### 8.1. Mở traffic theo bước

Nếu kiến trúc hỗ trợ:

1. Mở một phần traffic hoặc canary.
2. Kiểm tra health, SLI, dependency và business outcome.
3. Tăng traffic theo từng wave.
4. Theo dõi error, latency, saturation, retry và queue age.
5. Dừng tăng nếu bất kỳ guardrail nào vi phạm.
6. Mở toàn bộ khi evidence đủ và decision owner xác nhận.

### 8.2. Gỡ mitigation có thứ tự

Với từng mitigation, ghi:

- Lý do đã áp dụng và rủi ro mà nó giảm.
- Điều kiện cần đạt trước khi gỡ.
- Người phê duyệt và người thực hiện.
- Tác động nếu gỡ quá sớm.
- Cách xác minh sau khi gỡ.
- Phương án bật lại nếu metric xấu đi.

Không gỡ nhiều mitigation cùng lúc nếu không thể phân biệt thay đổi nào gây tái phát. Với một số biện pháp bảo mật, mitigation cần được giữ cho đến khi bản vá hoặc kiểm soát thay thế được xác minh.

### 8.3. Kiểm tra trạng thái sau khi resume

Sau khi mở traffic hoặc resume worker, kiểm tra lại các chỉ số trong khoảng quan sát đã định. Tăng tải có thể làm lộ lỗi connection pool, capacity hoặc dependency mà smoke test tải thấp không phát hiện.

## 9. Tiêu chí đóng incident

Closure criteria phải được ghi trong incident process và điều chỉnh theo severity, loại sự cố và yêu cầu nghiệp vụ. Một incident có thể đóng khi các điều kiện liên quan đã được xác minh hoặc residual risk được chấp nhận đúng thẩm quyền.

### 9.1. Nhóm điều kiện đóng

| Nhóm | Điều kiện cần xác minh |
|---|---|
| Impact | Tác động đang diễn ra đã chấm dứt hoặc còn lại được mô tả rõ trong degraded mode được chấp nhận. |
| Service health | Workload và dependency thiết yếu ổn định trong observation window. |
| User journey | Hành trình trọng yếu chạy thành công qua smoke/synthetic hoặc kiểm tra thực tế phù hợp. |
| SLI/SLO | SLI nằm trong recovery threshold; traffic và denominator có ý nghĩa. |
| Data | Data invariant, reconciliation và giao dịch không rõ trạng thái đã được xử lý hoặc có owner/deadline. |
| Async work | Queue/job/backlog đã drain theo mục tiêu hoặc có kế hoạch được duyệt. |
| Security | Control và credential đã được khôi phục; residual security risk được xử lý theo policy. |
| Mitigation | Mitigation đã được gỡ an toàn hoặc được giữ lại có owner, lý do và expiry. |
| Communication | Stakeholder và nhóm hỗ trợ đã nhận thông tin trạng thái cuối. |
| Ownership | Follow-up, residual risk và việc còn lại có owner cùng thời hạn. |
| Evidence | Timeline, decision, validation result và approver được ghi trong incident record. |

### 9.2. Những việc không nhất thiết phải xong trước closure

Một số công việc có thể tiếp tục sau khi incident được đóng nếu service đã phục hồi và rủi ro còn lại được quản lý:

- Root cause analysis cần thêm thời gian.
- Refactor hoặc cải tiến kiến trúc dài hạn.
- Tối ưu capacity không ảnh hưởng đến recovery criteria hiện tại.
- Cập nhật tài liệu và automation sau khi đã tạo action item có owner.
- Review contract/vendor hoặc phân tích dữ liệu lịch sử.

Không dùng danh sách này để trì hoãn xử lý một điều kiện phục hồi critical. Nếu còn data integrity issue, security exposure hoặc user impact chưa kiểm soát, cần tiếp tục incident hoặc mở incident riêng có liên kết và approval phù hợp.

### 9.3. Degraded service closure

Nếu service chỉ phục hồi một phần, incident record phải ghi:

- Chức năng/region/tenant còn bị giới hạn.
- SLI/SLO nào chưa đạt và tác động dự kiến.
- Mitigation nào vẫn còn bật.
- Rủi ro được chấp nhận bởi ai và đến thời điểm nào.
- Kế hoạch phục hồi đầy đủ và mốc cập nhật tiếp theo.
- Điều kiện mở lại incident nếu tình trạng xấu đi.

Không gắn nhãn “fully recovered” khi còn degraded mode. Dùng trạng thái phù hợp với incident taxonomy của tổ chức.

## 10. Quyền quyết định và vai trò trong closure

Người thực hiện bước kỹ thuật không mặc nhiên là người duy nhất quyết định incident đã kết thúc. Closure cần sự xác nhận của những owner chịu trách nhiệm cho tác động tương ứng.

| Vai trò | Trách nhiệm khi xác minh/đóng sự cố |
|---|---|
| Incident commander | Điều phối checklist, tổng hợp evidence và đưa ra đề xuất closure theo policy. |
| Service owner | Xác nhận service health, user journey, residual risk và trạng thái bàn giao. |
| Technical lead/SME | Xác nhận artifact, dependency, runtime và kỹ thuật phục hồi. |
| Data owner | Xác nhận integrity, reconciliation, replay và giao dịch chưa rõ. |
| Security owner | Xác nhận containment, credential/control recovery và evidence khi có security impact. |
| Business owner | Xác nhận kết quả nghiệp vụ và tác động khách hàng quan trọng. |
| Communications lead/support | Gửi thông báo cuối và hướng dẫn hỗ trợ còn hiệu lực. |
| Problem/change owner | Nhận follow-up, root cause work và corrective action sau closure. |

Incident commander có thể tuyên bố closure theo quy trình, nhưng phải thu thập các xác nhận bắt buộc. Với sự cố lớn, security/data incident hoặc impact pháp lý, có thể cần approval của cấp quản lý hoặc risk authority.

## 11. Truyền thông khi phục hồi và đóng sự cố

Thông báo phục hồi cần chính xác, không nói quá phạm vi đã kiểm tra. Nêu rõ thời điểm, service, tác động đã kết thúc hay còn hạn chế, việc người dùng cần làm và nơi liên hệ nếu gặp vấn đề.

### 11.1. Các mốc thông tin

- **Mitigated:** tác động đã giảm; có thể còn chức năng bị giới hạn.
- **Recovering:** đang mở traffic hoặc xử lý backlog; tiếp tục theo dõi.
- **Recovered:** recovery criteria đã đạt trong phạm vi được xác minh.
- **Closed:** incident record đã được đóng theo quy trình; follow-up vẫn có thể tiếp tục.

Không gộp các mốc này thành một thông báo “đã xử lý xong” nếu trạng thái thực tế khác nhau.

### 11.2. Nội dung thông báo cuối

Một thông báo cuối thường gồm:

- Incident ID và service bị ảnh hưởng.
- Khoảng thời gian impact và phạm vi đã xác minh.
- Thời điểm mitigation và recovery.
- Chức năng nào đã phục hồi; giới hạn nào còn tồn tại.
- Tác động dữ liệu/giao dịch nếu có và hướng dẫn người dùng.
- Trạng thái hiện tại và cách báo cáo vấn đề tái diễn.
- Kênh hỗ trợ hoặc thời điểm cập nhật tiếp theo nếu follow-up còn mở.

### 11.3. Mẫu thông báo

```text
Incident: INC-XXXX
Service: <service>
Status: Recovered / Recovered with limitations

Impact window: <start> to <end> (timezone)
Affected scope: <routes, regions, tenants or user journeys>

Recovery:
- Mitigation applied:
- Recovery verified at:
- Checks completed: <SLI, synthetic journey, data/queue checks>
- Remaining limitations or risk:

User action:
- <none / retry safely / contact support / other approved instruction>

Follow-up:
- Incident record / support channel:
- Next update (if applicable):
```

Chỉ điền thông tin đã được xác minh và phê duyệt. Không công bố suy đoán nguyên nhân hoặc thông tin security nhạy cảm khi chưa qua kênh review phù hợp.

## 12. Theo dõi sau phục hồi và điều kiện mở lại incident

Đóng incident không có nghĩa ngừng quan sát. Một giai đoạn heightened monitoring hoặc hypercare giúp phát hiện tái phát khi traffic tăng, backlog tiếp tục drain hoặc mitigation được gỡ.

### 12.1. Xác định thời gian heightened monitoring

Thời gian theo dõi phụ thuộc:

- Severity và mức độ ảnh hưởng.
- Khả năng tái phát của nguyên nhân.
- Chu kỳ traffic/batch/settlement.
- Thời gian drain queue và hoàn tất workflow.
- Mức độ tin cậy của mitigation hoặc patch.
- RTO/SLO và yêu cầu business.

Ghi người chịu trách nhiệm theo dõi, dashboard, metric, alert threshold và thời điểm kết thúc heightened monitoring. Không kéo dài vô hạn mà không có tiêu chí; nếu rủi ro vẫn còn, chuyển thành operational watch có owner.

### 12.2. Reopen criteria

Incident cần được mở lại hoặc tạo incident liên kết khi:

- Cùng symptom tái diễn trong khoảng theo dõi đã định.
- SLI/SLO lại vi phạm recovery guardrail.
- Data reconciliation phát hiện sai lệch mới hoặc giao dịch chưa được xử lý.
- Queue age, retry, DLQ hoặc background job tăng trở lại.
- Security monitoring phát hiện dấu hiệu compromise tiếp diễn.
- Mitigation bị gỡ gây regression hoặc dependency lại lỗi.
- Phạm vi impact được phát hiện lớn hơn đánh giá ban đầu.
- Điều kiện degraded mode vượt giới hạn đã được chấp nhận.

Incident record cần liên kết incident cũ, giữ timeline và ghi rõ vì sao reopen. Nếu đây là một sự kiện mới, tạo incident mới và liên kết để báo cáo không gộp sai các khoảng tác động.

### 12.3. Theo dõi action item sau closure

Follow-up cần có owner, priority, due date, trạng thái và cách xác minh. Các action critical có thể chặn việc bỏ degraded mode hoặc chặn release tiếp theo dù incident đã được đóng. Service owner cần review action quá hạn và escalation khi residual risk tăng.

## 13. Quy trình xác minh recovery và đóng incident

### Bước 1: Xác nhận mitigation và scope

Ghi lại mitigation đang hoạt động, impact hiện tại, thành phần/region/tenant đã kiểm tra và phần còn chưa rõ. Xác định có thể bắt đầu recovery validation hay cần giữ containment.

### Bước 2: Kiểm tra runtime và dependency

Đối chiếu deployment, artifact, config, replica, health probe, database, network và dependency. Xác nhận không còn workload lỗi ngoài phạm vi được chấp nhận.

### Bước 3: Chạy user journey và smoke test

Thực hiện các hành trình trọng yếu bằng tài khoản/dữ liệu test phù hợp. Ghi expected result, actual result, timestamp và phạm vi.

### Bước 4: Xác minh SLI/SLO

Kiểm tra success, latency, traffic, error, saturation và observation window. Phân rã metric theo route/region/tenant class khi cần; xác minh telemetry đầy đủ.

### Bước 5: Đối soát dữ liệu và công việc bất đồng bộ

Kiểm tra data invariant, transaction không rõ trạng thái, queue, offset, backlog, DLQ, batch và side effect bên ngoài. Ghi việc còn lại cùng owner/deadline.

### Bước 6: Xác minh security và safety

Nếu incident có security impact, xác nhận credential, access, control, evidence và containment. Kiểm tra quyền tạm thời và mitigation còn lại.

### Bước 7: Mở traffic/gỡ mitigation có kiểm soát

Chỉ thực hiện khi precondition đạt. Mở theo wave nếu phù hợp, theo dõi guardrail và giữ khả năng dừng hoặc bật lại mitigation.

### Bước 8: Đánh giá residual risk và degraded mode

Ghi rõ chức năng chưa phục hồi, rủi ro được chấp nhận, decision owner, expiry và điều kiện mở lại. Nếu còn tác động chưa kiểm soát, tiếp tục incident response.

### Bước 9: Thu thập xác nhận và truyền thông

Lấy xác nhận từ service/data/security/business owner theo phạm vi. Gửi thông báo trạng thái cuối đúng đối tượng và lưu bản ghi.

### Bước 10: Đóng incident và chuyển follow-up

Incident commander xác nhận closure theo policy, bảo đảm timeline/evidence/owner đầy đủ, tạo problem/action record và đặt heightened monitoring/reopen criteria.

## 14. Ví dụ xuyên suốt: Checkout Service phục hồi sau lỗi Payment Provider

Giả sử Checkout Service gặp sự cố do Payment Provider rate-limit. Nhóm đã bật circuit breaker, giảm retry và chuyển một phần giao dịch sang trạng thái pending. Sau mitigation, error rate giảm nhưng chưa thể đóng incident ngay.

### 14.1. Xác minh service và traffic

Nhóm kiểm tra tất cả replica chạy artifact đúng, readiness ổn định, payment route đã phục hồi và traffic được mở lại theo wave. Success rate được xem cùng request volume để bảo đảm tỷ lệ tốt không phải do traffic bị chặn.

### 14.2. Xác minh nghiệp vụ

Nhóm đối chiếu order với provider transaction reference. Các request timeout được truy vấn bằng idempotency key để xác định payment đã được charge hay chưa. Giao dịch không rõ trạng thái được đưa vào reconciliation queue; không gửi charge mới với key khác.

### 14.3. Xác minh queue và SLO

Consumer xử lý pending result, oldest message age giảm theo mục tiêu và DLQ không tăng. p95 latency, error ratio, retry rate và database connection pool ổn định qua khoảng quan sát đã định. Synthetic checkout dùng payment sandbox hoàn tất thành công.

### 14.4. Quyết định closure

Service owner xác nhận hành trình checkout đã phục hồi. Data/payment owner xác nhận các giao dịch quan trọng đã được đối soát hoặc có danh sách ngoại lệ với owner/deadline. Incident commander ghi rõ circuit breaker/mitigation nào đã gỡ, residual risk còn lại và thời gian heightened monitoring. Sau đó incident được đóng theo policy; reconciliation task và post-incident review tiếp tục theo dõi riêng.

## 15. Bằng chứng cần có trong incident record và ORR

| Nhóm | Bằng chứng | Reviewer cần xác minh |
|---|---|---|
| Impact scope | Timeline, route/region/tenant, user journey và affected transaction. | Phạm vi ảnh hưởng được xác định rõ. |
| Mitigation | Action, owner, timestamp và kết quả. | Biết điều gì đã giảm tác động và giới hạn còn lại. |
| Runtime | Artifact/config, replica inventory, health và dependency status. | Workload thực tế ổn định và đúng target. |
| Functional recovery | Smoke/synthetic journey và expected/actual result. | Người dùng thực hiện được chức năng trọng yếu. |
| SLI/SLO | Dashboard/query, traffic volume, error/latency và observation window. | Metric phục hồi có sample và scope phù hợp. |
| Data integrity | Reconciliation, invariant, transaction status và exception list. | Dữ liệu/giao dịch không bị bỏ sót hoặc nhân đôi. |
| Async processing | Queue age, lag, DLQ, job/checkpoint và replay record. | Backlog/công việc còn lại có trạng thái rõ. |
| Security | Credential/control verification, audit/evidence preservation. | Containment và trạng thái an toàn được xác nhận. |
| Mitigation removal | Approval, rollout steps và post-change validation. | Gỡ mitigation không gây tái phát. |
| Closure decision | Incident commander/service owner approvals và closure timestamp. | Quyết định đúng thẩm quyền. |
| Communication | Internal/customer/support status update. | Thông tin chính xác và đúng phạm vi. |
| Follow-up | Residual risk, action item, owner, due date, reopen criteria. | Việc còn lại không bị mất sau closure. |

Evidence nên ghi nguồn, timestamp/timezone, environment, incident ID, service/release/config revision, người thu thập, reviewer và giới hạn. Không đưa secret, token, private key hoặc dữ liệu cá nhân không cần thiết vào incident record.

### 15.1. Mẫu recovery verification record

```yaml
recovery_verification:
  incident_id: INC-2026-1201-07
  service: checkout
  environment: production
  impact:
    started_at: "2026-12-01T08:15:00Z"
    mitigated_at: "2026-12-01T08:42:00Z"
    recovered_at: "2026-12-01T09:20:00Z"
    affected_regions: [region-a]
  runtime:
    target_release_verified: true
    ready_replicas: 12
    unexpected_old_replicas: 0
  functional_checks:
    checkout_smoke: passed
    payment_sandbox: passed
  service_levels:
    error_rate_within_recovery_threshold: true
    latency_within_slo: true
    traffic_sample_sufficient: true
    observation_window: "30m"
  data:
    payment_reconciliation: passed_with_exceptions
    unresolved_transactions: 3
    exception_owner: payment-operations
    due_at: "2026-12-01T12:00:00Z"
  async:
    oldest_message_age_within_target: true
    dlq_reviewed: true
  security:
    controls_verified: true
  residual_risk:
    degraded_mode: false
    items:
      - pending_payment_reconciliation
  decision:
    service_owner: approved
    incident_commander: closed
    closed_at: "2026-12-01T09:35:00Z"
  heightened_monitoring_until: "2026-12-01T13:35:00Z"
```

Đây là mẫu minh họa. Timestamp, observation window, số lượng replica, ngưỡng và approval phải lấy từ incident thực tế. Nếu có giao dịch chưa đối soát, phải ghi rõ tại sao closure vẫn được phép theo policy và ai chịu trách nhiệm.

## 16. Điều kiện nghiệm thu cho recovery và closure

| ID | Điều kiện nghiệm thu | Bằng chứng |
|---|---|---|
| IRV-IMP-01 | Impact scope, thời gian và hành trình bị ảnh hưởng được xác định. | Incident timeline và impact map. |
| IRV-RUN-02 | Runtime, artifact/config và dependency thiết yếu ổn định. | Runtime inventory, health và dependency check. |
| IRV-FUNC-03 | Hành trình người dùng trọng yếu đạt expected result. | Smoke/synthetic test và business result. |
| IRV-SLO-04 | SLI đạt recovery threshold trong observation window có sample phù hợp. | Dashboard/query, traffic và SLO comparison. |
| IRV-DATA-05 | Data invariant và reconciliation đạt hoặc exception có owner/approval. | Data validation và unresolved transaction register. |
| IRV-ASYNC-06 | Queue, job, replay và side effect có trạng thái rõ. | Queue/offset/DLQ/checkpoint và external reference. |
| IRV-SEC-07 | Security control, credential và containment được xác minh khi liên quan. | Security owner confirmation và audit evidence. |
| IRV-MIT-08 | Mitigation được gỡ an toàn hoặc giữ lại có lý do/expiry. | Change/approval và post-removal validation. |
| IRV-OWN-09 | Các owner bắt buộc xác nhận và incident commander có quyền đóng. | Approval/decision log. |
| IRV-COM-10 | Stakeholder nhận thông báo trạng thái chính xác. | Communication record. |
| IRV-FUP-11 | Residual risk, action item, owner và reopen criteria được ghi. | Follow-up register và monitoring plan. |
| IRV-EVD-12 | Evidence đủ để truy vết quyết định recovery/closure. | Incident record hoàn chỉnh. |

Ngưỡng SLI/SLO, thời gian quan sát và mức chấp nhận residual risk phải theo service policy, severity và business impact. Không lấy ví dụ trong bài làm SLA mặc định. Nếu một điều kiện critical chưa đạt, incident phải tiếp tục mở hoặc chuyển sang trạng thái degraded được phê duyệt theo quy trình.

## 17. Những lỗi thường gặp

**Đóng incident khi alert đã resolve.** Alert chỉ phản ánh một rule; user journey hoặc data có thể chưa phục hồi. Chạy recovery checklist.

**Chỉ nhìn health endpoint.** Probe xanh không chứng minh workflow xuyên dependency hoạt động. Chạy smoke/synthetic journey.

**Không xem traffic volume.** Tỷ lệ lỗi giảm vì traffic bị chặn. Đối chiếu volume, distribution và user scope.

**Quan sát quá ngắn.** Lỗi tái phát khi traffic hoặc batch tăng. Chọn observation window theo service dynamics.

**Bỏ qua queue và tác vụ đang dở.** API đã khỏe nhưng backlog vẫn vi phạm deadline. Kiểm tra oldest age, lag, DLQ và job state.

**Không đối soát giao dịch timeout.** Payment có thể đã thành công ở provider. Tra cứu bằng idempotency key/reference trước khi retry.

**Gỡ mọi mitigation cùng lúc.** Không biết thay đổi nào làm lỗi tái phát. Gỡ theo bước và xác minh từng lần.

**Coi degraded mode là fully recovered.** Người dùng vẫn bị giới hạn. Ghi trạng thái degraded và residual risk rõ.

**Đợi root cause hoàn tất mới đóng incident.** Có thể kéo dài incident dù service đã phục hồi. Tách post-incident follow-up có owner khi policy cho phép.

**Đóng khi còn data/security risk chưa có owner.** Rủi ro bị bỏ quên sau khi incident channel đóng. Chỉ đóng khi có acceptance và follow-up đúng thẩm quyền.

**Không có reopen criteria.** Tái phát không được liên kết với incident trước. Định nghĩa trigger và liên kết record.

**Thông báo “đã khắc phục hoàn toàn” quá sớm.** Stakeholder hiểu sai trạng thái. Phân biệt mitigated, recovering, recovered và closed.

## 18. Checklist trước khi kết thúc sự cố

- [ ] Impact scope, affected journey, region/tenant và thời gian đã được xác định.
- [ ] Mitigation và trạng thái degraded còn lại được ghi rõ.
- [ ] Runtime, artifact/config, replica và dependency thiết yếu đã được xác minh.
- [ ] Health/readiness và smoke/synthetic journey trọng yếu đạt.
- [ ] Traffic volume và distribution đủ để đánh giá; không bị chặn hoặc thiếu sample ngoài dự kiến.
- [ ] SLI/SLO và guardrail ổn định trong observation window phù hợp.
- [ ] Data invariant, transaction không rõ trạng thái và reconciliation đã được kiểm tra.
- [ ] Queue, backlog, consumer lag, DLQ, batch và background job có trạng thái rõ.
- [ ] External side effect được tra cứu/compensate theo policy.
- [ ] Security control, credential, access và evidence được xác minh nếu liên quan.
- [ ] Mitigation đã được gỡ an toàn hoặc có owner, lý do và expiry.
- [ ] Residual risk/degraded mode được chấp nhận đúng thẩm quyền.
- [ ] Service owner, data/security/business owner đã xác nhận theo phạm vi.
- [ ] Incident commander ghi quyết định và timestamp closure.
- [ ] Stakeholder/support nhận thông báo chính xác về trạng thái và giới hạn.
- [ ] Follow-up có owner, due date và cách xác minh.
- [ ] Heightened monitoring có dashboard, duration và người chịu trách nhiệm.
- [ ] Reopen criteria và cách liên kết incident mới đã được xác định.
- [ ] Incident record có timeline, evidence, decision và communication history.

Một incident chỉ nên kết thúc khi recovery criteria đã được xác minh trên đúng phạm vi, bằng chứng bao gồm cả hành trình người dùng, SLI/SLO, dữ liệu và công việc bất đồng bộ; rủi ro còn lại có người chấp nhận và theo dõi; các bên cần thiết đã xác nhận; và trạng thái cuối đã được truyền đạt rõ. Theo dõi sau phục hồi cùng điều kiện mở lại giúp phát hiện tái phát mà không làm mất lịch sử quyết định và trách nhiệm.
