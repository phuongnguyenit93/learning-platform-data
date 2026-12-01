# Bố trí kiểm tra chủ động và giám sát tăng cường khi mở dịch vụ

Khi một dịch vụ vừa được mở cho người dùng hoặc traffic production được tăng dần, việc chờ khách hàng báo lỗi là cách phát hiện quá muộn. Một deployment có thể báo thành công trong khi hành trình nghiệp vụ không hoàn tất, dependency bắt đầu chậm, queue tích tụ hoặc một nhóm tenant không thể truy cập. Nếu chỉ theo dõi CPU, memory và HTTP status, nhóm có thể bỏ lỡ các lỗi ảnh hưởng trực tiếp tới kết quả nghiệp vụ.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, kiểm tra chủ động và giám sát tăng cường giúp phát hiện sớm vấn đề trong giai đoạn go-live, xác nhận dịch vụ đang hoạt động theo kỳ vọng và cung cấp tín hiệu đủ tin cậy để quyết định tiếp tục, tạm dừng hoặc rollback rollout. Nhóm cần thiết kế synthetic check, business probe, health check, dashboard, alert, ownership và lịch trực tương ứng với phạm vi mở dịch vụ. Operational Readiness Review (ORR) cần kiểm tra cả chất lượng tín hiệu, tính an toàn của probe và khả năng hành động khi tín hiệu chuyển xấu.

Giám sát tăng cường không có nghĩa là tạo thật nhiều alert. Mỗi kiểm tra cần trả lời một câu hỏi vận hành, có ngưỡng và owner, tránh tạo tải hoặc side effect không mong muốn. Tín hiệu phải phản ánh cả sức khỏe kỹ thuật lẫn kết quả người dùng; người trực cần biết khi nào can thiệp và hành động nào được phép thực hiện.

## 1. Mục tiêu của kiểm tra chủ động khi go-live

Kiểm tra chủ động (proactive check) là hành động được lên lịch hoặc kích hoạt có chủ đích để xác minh một chức năng, dependency hoặc hành trình vẫn hoạt động. Nó có thể gửi request synthetic, đọc một record kiểm tra, xác minh queue progress hoặc gọi endpoint health.

Mục tiêu chính:

- Phát hiện lỗi trước khi người dùng hoặc support ticket phản ánh.
- Xác minh hành trình quan trọng hoạt động từ đầu đến cuối.
- Kiểm tra dependency và vùng triển khai mới.
- Xác nhận cấu hình, DNS, certificate, identity và route đúng.
- Đo latency và error theo góc nhìn người dùng.
- Xác minh alert, paging và runbook có thể được kích hoạt.
- Cung cấp bằng chứng cho từng wave rollout.
- Phát hiện regression sau khi tăng traffic hoặc bật feature.

### Chủ động khác với thụ động

| Cách kiểm tra | Nguồn tín hiệu | Ví dụ |
|---|---|---|
| Proactive/synthetic | Request hoặc thao tác kiểm tra được chủ động tạo | Đăng nhập bằng synthetic account, truy vấn trạng thái đơn kiểm tra |
| Passive/real-user | Traffic và hành vi người dùng thật | Real User Monitoring, request latency, customer error |
| Infrastructure monitoring | Metric từ compute/network/storage | CPU, memory, disk, node health |
| Application monitoring | Metric/log/trace từ ứng dụng | Exception rate, DB pool, dependency latency |
| Business monitoring | Kết quả nghiệp vụ và dữ liệu domain | Payment success, order completion, queue age |

Các loại tín hiệu bổ sung cho nhau. Synthetic check có thể phát hiện outage khi chưa có traffic thật, nhưng không đại diện cho mọi tenant, thiết bị, dữ liệu hoặc hành vi người dùng. Real-user telemetry phản ánh traffic thật nhưng có thể phát hiện muộn khi ít người dùng.

## 2. Xác định hành trình và phạm vi cần giám sát

Không nên bắt đầu bằng danh sách metric có sẵn. Hãy bắt đầu từ những hành trình mà người dùng và hệ thống phụ thuộc vào.

Với mỗi hành trình, ghi:

- Người dùng hoặc hệ thống khởi tạo.
- Điểm vào và endpoint chính.
- Các service và dependency đi qua.
- Trạng thái nghiệp vụ cần đạt.
- Thời gian hoàn tất kỳ vọng.
- Side effect cần xác minh.
- Failure mode và degraded behavior.
- Tenant, region hoặc cohort có thể bị ảnh hưởng.
- Owner kỹ thuật và owner nghiệp vụ.

### Ví dụ hành trình

**Đăng nhập:** identity provider xác thực principal, application tạo session/token đúng scope, user truy cập được trang cần thiết và không truy cập được dữ liệu ngoài quyền.

**Tạo đơn:** API nhận request, order được lưu, payment được xử lý hoặc chuyển pending đúng cách, event được phát và người dùng truy vấn được trạng thái cuối.

**Upload tài liệu:** file được lưu, malware scan hoàn tất, metadata khớp object và user đúng quyền có thể tải lại.

**Xử lý event:** message được nhận, consumer cập nhật domain state, retry không tạo duplicate và backlog được drain.

### Ưu tiên theo criticality

Ưu tiên các luồng:

- Tạo doanh thu hoặc hoàn thành giao dịch.
- Authentication và authorization.
- Ghi, xóa hoặc chuyển trạng thái dữ liệu quan trọng.
- Tích hợp payment, identity hoặc đối tác.
- Tác vụ bất đồng bộ có ảnh hưởng tới thời hạn nghiệp vụ.
- Luồng phục hồi, failover và support.

Một endpoint health có thể xanh trong khi hành trình thanh toán vẫn lỗi. Hãy chọn probe theo kết quả mà dịch vụ cần cung cấp.

## 3. Chọn loại kiểm tra chủ động

Mỗi loại probe có phạm vi và rủi ro khác nhau. Dùng loại đơn giản nhất có thể chứng minh điều cần kiểm tra.

| Loại probe | Mục đích | Ví dụ |
|---|---|---|
| Liveness check | Xác nhận process còn hoạt động và không bị treo | Runtime endpoint hoặc process heartbeat |
| Readiness check | Xác nhận instance đủ điều kiện nhận traffic | Kiểm tra startup, config và dependency bắt buộc |
| Dependency check | Xác minh kết nối hoặc trạng thái dependency | DB ping, broker metadata, provider status |
| Synthetic transaction | Thực hiện một hành trình đại diện | Tạo giao dịch test và xác minh trạng thái |
| Business probe | Kiểm tra điều kiện nghiệp vụ có ý nghĩa | Order completion, payment settlement, queue age |
| External availability check | Kiểm tra từ bên ngoài vùng triển khai | Probe DNS, TLS và endpoint public |
| Security control probe | Xác minh policy hoặc quyền | Negative authorization test có kiểm soát |
| Recovery probe | Xác minh khả năng phục hồi sau lỗi | Kiểm tra replica, restore evidence hoặc failover status |

### Chọn probe theo câu hỏi

- Process có sống không? Dùng liveness.
- Instance có thể nhận request không? Dùng readiness.
- Một dependency có thể truy cập không? Dùng dependency probe.
- Người dùng có hoàn thành nghiệp vụ không? Dùng synthetic transaction hoặc business probe.
- Người dùng bên ngoài có truy cập được không? Dùng external probe từ vị trí phù hợp.
- Hệ thống có phục hồi sau lỗi không? Dùng recovery validation theo kế hoạch.

Không dùng một endpoint duy nhất để đại diện cho mọi thuộc tính readiness.

## 4. Thiết kế health check đúng ngữ nghĩa

Health check cần phân biệt process, instance và service. Một check quá nông có thể báo khỏe giả; một check quá sâu có thể làm instance bị loại khỏi load balancer khi dependency phụ gặp sự cố.

### Liveness

Liveness cho biết process có còn hoạt động đủ để tiếp tục hay cần restart. Nó thường không nên phụ thuộc vào mọi external dependency. Nếu DB tạm thời chậm, liveness không nên làm toàn bộ pod restart liên tục, gây restart storm.

### Readiness

Readiness cho biết instance có đủ điều kiện nhận traffic mới không. Có thể bao gồm:

- Startup đã hoàn tất.
- Config bắt buộc đã được nạp.
- Connection pool hoặc client cần thiết đã khởi tạo.
- Instance không ở trạng thái drain/maintenance.
- Dependency critical đạt điều kiện tối thiểu.

Readiness cần phản ánh thiết kế degraded mode. Nếu một dependency không critical bị lỗi nhưng service vẫn có thể phục vụ read-only, không nên tự động loại mọi instance khỏi traffic.

### Startup check

Với ứng dụng khởi động lâu, startup probe giúp tránh liveness/readiness đánh giá instance quá sớm. Timeout, period và failure threshold cần dựa trên thời gian startup thực tế.

### Health check không được tạo tải lớn

Không chạy query nặng, scan bảng lớn hoặc gọi chuỗi vendor API mỗi vài giây. Dùng lightweight check, cache trạng thái dependency có TTL hợp lý và tách probe nội bộ khỏi synthetic transaction end-to-end.

## 5. Thiết kế synthetic transaction an toàn

Synthetic transaction mô phỏng một hành trình nghiệp vụ bằng tài khoản, dữ liệu và endpoint được dành riêng cho kiểm tra. Đây là cách hữu ích để phát hiện lỗi mà health endpoint không thấy.

### Nguyên tắc

- Dùng synthetic tenant/account riêng.
- Dùng dữ liệu có namespace hoặc marker dễ nhận biết.
- Không dùng payment, email, SMS hoặc webhook thật nếu không có sandbox/sink.
- Mỗi thao tác có correlation ID riêng.
- Có idempotency key để tránh tạo duplicate.
- Có cleanup hoặc TTL rõ ràng.
- Giới hạn tần suất và concurrency.
- Không dùng quyền admin rộng nếu không cần.
- Không ghi secret hoặc PII vào log.
- Có owner và lịch bảo trì probe.

### Các bước của synthetic journey

1. Chuẩn bị principal và dữ liệu test.
2. Gọi endpoint đầu vào như người dùng.
3. Theo dõi response và correlation ID.
4. Kiểm tra trạng thái nghiệp vụ qua nguồn authoritative.
5. Xác minh event hoặc side effect cần thiết.
6. Đo thời gian hoàn tất.
7. Ghi kết quả và cleanup dữ liệu test.

### Tránh kiểm tra giả tạo

Một probe chỉ gọi GET /health không chứng minh user có thể đăng nhập hoặc tạo đơn. Một probe tạo đơn nhưng không kiểm tra payment/fulfillment có thể báo pass dù giao dịch chưa hoàn tất. Xác định rõ điểm kết thúc của journey và trạng thái cuối cần kiểm tra.

### Read-only và write probe

Read-only probe thường ít rủi ro hơn nhưng không xác minh được write path. Write probe có thể kiểm tra đầy đủ hơn nhưng tạo dữ liệu và side effect. Chỉ dùng write probe khi có sandbox, synthetic account, idempotency, cleanup và giới hạn được phê duyệt.

## 6. Xác định vị trí chạy probe

Vị trí chạy ảnh hưởng đến kết quả. Probe bên trong cluster có thể thành công dù người dùng bên ngoài không truy cập được; probe từ một region có thể không phát hiện lỗi chỉ xảy ra ở region khác.

Các điểm quan sát:

- Từ bên ngoài internet hoặc mạng khách hàng.
- Từ mỗi region/edge quan trọng.
- Từ cluster hoặc subnet của workload.
- Từ service account/identity thực tế.
- Từ network path của đối tác nếu có.
- Từ môi trường hỗ trợ hoặc service desk khi phù hợp.

### Multi-location probing

Với dịch vụ multi-region, chạy probe từ nhiều vị trí độc lập để phân biệt:

- Outage toàn cục.
- Lỗi DNS hoặc routing theo vùng.
- Lỗi một region.
- Lỗi identity hoặc policy theo tenant.
- Lỗi riêng của một network path.

Không kết luận service down toàn cầu chỉ vì một probe location lỗi. So sánh nhiều điểm và real-user telemetry.

### Probe independence

Probe cần độc lập đủ để phát hiện lỗi. Nếu synthetic runner chạy trong cùng cluster, dùng cùng DNS resolver và cùng identity dependency như service, một failure chung có thể khiến probe mất khả năng báo lỗi. Cân nhắc external vantage point cho hành trình quan trọng.

## 7. Xây dựng SLI và baseline trước go-live

SLI đo một thuộc tính có ý nghĩa của dịch vụ. Trong giai đoạn go-live, baseline giúp phân biệt hành vi bình thường với regression.

Các SLI thường dùng:

- Availability hoặc success ratio.
- End-to-end completion rate.
- Latency p50/p95/p99.
- Error rate theo endpoint và business outcome.
- Queue oldest message age và consumer lag.
- Payment/order success theo trạng thái domain.
- Data freshness và reconciliation mismatch.
- Dependency availability/latency.
- Authentication/authorization failure.

### Chọn denominator đúng

Success rate cần xác định mẫu số. Ví dụ, HTTP 2xx không nhất thiết bằng giao dịch thành công; request bị validation reject có thể là hành vi đúng. Định nghĩa rõ:

- Request nào được tính vào SLI?
- Các lỗi do client/input có loại trừ không?
- Pending/asynchronous operation được đánh giá khi nào?
- Timeout và cancellation được tính thế nào?
- Synthetic traffic có được tách khỏi real-user traffic không?

### Baseline

Baseline có thể đến từ production hiện tại, pilot, load test hoặc hệ thống tương tự. Ghi:

- Cửa sổ đo và thời điểm.
- Traffic mix và cohort.
- Phiên bản ứng dụng và dependency.
- Region/environment.
- Metric và cách tính.
- Khoảng biến thiên.
- Các giới hạn của dữ liệu.

Không so sánh p99 của một workload test nhỏ với p99 production peak mà không nêu khác biệt.

## 8. Xây dashboard go-live

Dashboard cần giúp người trực trả lời nhanh: service có phục vụ đúng không, vấn đề ở đâu, ai bị ảnh hưởng và hành động tiếp theo là gì.

### Các lớp dashboard

**Executive/service overview**

- Availability và business success.
- Traffic hiện tại và rollout percentage.
- Error/latency trend.
- Incident, ticket và customer impact.
- Release wave và trạng thái gate.

**Application/runtime**

- Request rate, error rate, latency.
- CPU/memory, thread/connection pool.
- Restart, crash loop và replica health.
- GC/runtime metric nếu phù hợp.
- Feature flag và config revision.

**Dependency**

- Database latency, connection, lock và error.
- Broker lag, oldest age và DLQ.
- Vendor API latency, quota và error.
- DNS/TLS/connectivity.
- Cache hit ratio và backend fallback.

**Business journey**

- Login success.
- Order/payment completion.
- Upload/processing completion.
- Workflow pending/failed.
- Reconciliation mismatch.

**Operations**

- Alert/page volume.
- Acknowledge và first action time.
- Open incident/ticket và backlog.
- Escalation và vendor case.
- Hypercare owner/shift.

### Dashboard design

- Dùng cùng time range và timezone rõ ràng.
- Có filter theo region, tenant/cohort, release và version.
- Link từ overview tới trace/log/runbook.
- Đánh dấu deployment và feature flag change.
- Hiển thị threshold và SLO target.
- Tránh trộn synthetic với real-user data mà không phân biệt.
- Không hiển thị secret, payload nhạy cảm hoặc PII không cần thiết.

### Dashboard không phải bằng chứng duy nhất

Dashboard snapshot cần được bổ sung query, metric definition, test run hoặc incident record để reviewer có thể kiểm tra. Một biểu đồ không có unit, denominator hoặc thời gian đo rõ ràng dễ dẫn tới kết luận sai.

## 9. Thiết kế alert có thể hành động

Alert tốt cần báo vấn đề có ý nghĩa, chỉ rõ mức độ, owner và bước xử lý đầu tiên.

Mỗi alert nên có:

- Tên và mô tả tác động.
- Metric/query và threshold.
- Evaluation window và severity.
- Service, environment, region và cohort.
- Owner/route và escalation policy.
- Runbook link.
- Hành động đầu tiên và điều kiện escalation.
- Điều kiện clear/resolution.
- Deduplication/grouping key.

### Alert theo symptom và cause

Ưu tiên alert theo symptom ảnh hưởng người dùng, như business success giảm hoặc latency vượt SLO. Alert theo cause như CPU cao, DB connection gần limit giúp chẩn đoán. Chỉ alert cause mà không liên kết impact có thể tạo noise; chỉ alert symptom có thể khiến điều tra chậm.

### Static threshold và dynamic baseline

Static threshold phù hợp với giới hạn kỹ thuật rõ ràng như disk gần đầy hoặc quota. Dynamic baseline hữu ích khi traffic thay đổi theo giờ/ngày. Dynamic alert cần được kiểm tra để tránh coi seasonality bình thường là incident.

### Không page cho mọi bất thường

- Page khi cần người hành động ngay.
- Ticket khi cần điều tra nhưng chưa cần thức người trực.
- Dashboard annotation khi chỉ cần theo dõi.
- SLO/error budget alert khi có nguy cơ mất reliability budget.

Alert phải được tuning trong hypercare dựa trên false positive, missed detection và hành động thực tế.

## 10. Đặt ngưỡng và cửa sổ quan sát

Threshold phải phản ánh SLO, baseline, criticality và thời gian cần để can thiệp. Một spike ngắn có thể không cần page; một lỗi nhỏ kéo dài có thể gây nhiều tác động.

### Các yếu tố xác định threshold

- SLI/SLO và error budget.
- Baseline và biến động tự nhiên.
- Business impact.
- Thời gian phát hiện và khắc phục.
- Queue/backlog tolerance.
- Dependency quota và contract.
- Khả năng tự phục hồi.
- Tốc độ lan rộng/blast radius.

### Multi-window alert

Có thể kết hợp cửa sổ ngắn để phát hiện burn nhanh và cửa sổ dài để phát hiện suy giảm kéo dài. Ghi rõ query, rate, denominator và cách xử lý missing data.

### Missing telemetry

Không có dữ liệu không đồng nghĩa hệ thống khỏe. Nếu probe hoặc telemetry pipeline ngừng gửi, cần alert riêng cho monitoring gap. Dashboard cần hiển thị "no data" thay vì mặc định 0 hoặc xanh.

### Threshold theo cohort

Một release mới có thể chỉ ảnh hưởng cohort nhỏ. Metric tổng hợp toàn hệ thống có thể che lấp lỗi. Theo dõi SLI theo release, tenant/cohort, region và version để so sánh với control group khi phù hợp.

## 11. Canary và progressive monitoring

Canary cho phép quan sát release trên phạm vi nhỏ trước khi mở rộng. Giám sát phải so sánh cohort mới với baseline/control và có tiêu chí rõ cho từng wave.

### Trước khi mở canary

- Synthetic check baseline đạt.
- Dashboard và alert hoạt động.
- Traffic routing và cohort được xác minh.
- Owner/approver và on-call có mặt.
- Stop condition và kill switch đã thử.
- Test data/side effect được kiểm soát.

### Trong canary

- Theo dõi traffic và success theo cohort.
- So sánh latency/error với control.
- Theo dõi dependency và queue.
- Xác minh business state và data integrity.
- Theo dõi ticket/page và customer feedback.
- Ghi timestamp và rollout percentage.

### Quyết định tăng wave

Chỉ tăng khi:

- SLI đạt trong cửa sổ quan sát.
- Synthetic journey pass.
- Không có blocker security/data.
- Dependency và capacity còn headroom.
- Support backlog và alert volume trong ngưỡng.
- Không có incident chưa được owner nhận.

Không tăng wave tự động chỉ vì thời gian canary đã hết. Nếu traffic chưa đủ đại diện, kéo dài cửa sổ hoặc dùng test bổ sung.

### So sánh cohort

Khi có thể, giữ control cohort trên phiên bản cũ. So sánh cùng thời điểm, region và request mix. Tránh kết luận từ hai nhóm khác nhau về kích thước hoặc loại giao dịch mà không điều chỉnh.

## 12. Giám sát theo từng giai đoạn go-live

Mức giám sát có thể thay đổi theo giai đoạn, nhưng tiêu chí và owner phải nhất quán.

| Giai đoạn | Kiểm tra chính | Cường độ theo dõi |
|---|---|---|
| Pre-launch | Config, dependency, synthetic baseline, alert delivery, access | Xác minh đầy đủ trước mở traffic |
| Internal pilot | Critical journey, log/trace, feature flag, support workflow | Theo dõi liên tục trong pilot |
| Canary | Cohort SLI, business success, dependency và ticket | Cập nhật ngắn theo rollout gate |
| Progressive rollout | Metric theo wave, capacity, alert noise, data integrity | Tăng cường ở mỗi wave |
| Full launch | SLO, real-user signals, incident/ticket và dependency | Hypercare theo criticality |
| Stabilization | Trend, backlog, error budget, recovery readiness | Theo dõi tới khi đạt exit criteria |
| Normal operations | SLI/SLO và alert policy thường trực | Theo operating model đã bàn giao |

### Pre-launch verification

- Synthetic runner có thể kết nối tới đúng endpoint.
- Test account và data marker đúng.
- Dashboard có dữ liệu mới.
- Alert test route tới đúng primary/secondary.
- Runbook link truy cập được.
- Probe failure có thể được phân biệt với service failure.
- Probe không gây side effect ngoài phạm vi.

## 13. Giám sát dependency và third-party integration

Dependency có thể khỏe theo status page nhưng lỗi trên account, region hoặc endpoint mà service đang sử dụng. Cần đo từ góc nhìn tích hợp thực tế.

Theo dõi:

- Connection success và handshake latency.
- Request latency/error theo provider/operation.
- Quota, rate limit và retry-after.
- Timeout, retry count và circuit breaker state.
- Webhook delivery/verification.
- Queue backlog hoặc callback age.
- Provider status và maintenance notice.
- Account-specific error hoặc credential expiry.

### Tránh probe gây quota

Probe gọi provider liên tục có thể tiêu thụ quota hoặc bị coi là traffic bất thường. Dùng endpoint nhẹ, sandbox hoặc status API được provider cho phép. Ghi tần suất và giới hạn. Không tạo payment hoặc side effect thật để kiểm tra availability.

### Dependency health và service health

Một provider có thể degraded nhưng service vẫn phục vụ bằng queue hoặc fallback. Dashboard cần thể hiện cả dependency state và business outcome; không tự động coi dependency warning là service outage nếu degraded mode đang hoạt động đúng.

## 14. Kiểm tra bảo mật và quyền trong monitoring

Probes và monitoring agent là workload có quyền và có thể truy cập dữ liệu. Cần bảo vệ chúng như thành phần production.

- Dùng service identity riêng cho từng probe.
- Chỉ cấp quyền tối thiểu.
- Lưu secret trong secret manager.
- Rotate credential theo policy.
- Hạn chế truy cập dashboard và log.
- Redact token, password, PII và payload nhạy cảm.
- Kiểm tra synthetic account không có quyền vượt mức cần thiết.
- Ghi audit khi probe thực hiện write hoặc privileged action.
- Bảo vệ endpoint health nội bộ khỏi public exposure nếu không cần.
- Xác minh TLS/certificate và nguồn probe.

### Không để monitoring trở thành đường bypass

Một endpoint health không nên trả dữ liệu nội bộ hoặc bỏ qua authentication chỉ vì được gọi bởi probe. Nếu cần endpoint nội bộ, giới hạn network/identity và trả thông tin tối thiểu.

## 15. Kiểm tra khả năng quan sát của chính hệ thống giám sát

Monitoring pipeline cũng có thể lỗi. Nếu metrics bị drop, alert evaluator ngừng hoặc paging integration hỏng, nhóm có thể tưởng dịch vụ khỏe.

Kiểm tra:

- Probe runner heartbeat.
- Metric ingestion delay/drop.
- Log/trace pipeline availability.
- Alert evaluator và rule deployment.
- Notification/paging delivery.
- Dashboard refresh và data freshness.
- Clock synchronization và timestamp.
- Storage/retention cho telemetry.
- Permission của người trực.
- Fallback khi monitoring provider lỗi.

### Synthetic monitoring của monitoring

Có thể tạo một test alert hoặc heartbeat có nhãn exercise để xác minh end-to-end path từ probe tới alert manager và paging. Cần tránh gửi page giả cho on-call ngoài kế hoạch; dùng test route hoặc cửa sổ diễn tập được thông báo.

### Monitoring gap là rủi ro

Nếu không thể xác nhận telemetry đang hoạt động, trạng thái readiness là chưa đủ bằng chứng. Ghi monitoring gap, owner, thời gian bắt đầu và phương án quan sát thay thế.

## 16. Runbook phản ứng với tín hiệu go-live

Runbook cần giúp người trực chuyển từ alert sang hành động có kiểm soát.

Mỗi runbook nên nêu:

- Alert/symptom và phạm vi ảnh hưởng.
- Dashboard/query và cách xác minh.
- Bước triage ban đầu.
- Dependency cần kiểm tra.
- Điều kiện pause rollout/disable feature.
- Hành động giảm tải hoặc workaround được phê duyệt.
- Điều kiện gọi specialist/vendor.
- Stop condition và rollback boundary.
- Cách xác minh phục hồi.
- Customer communication và escalation.
- Owner và người cập nhật runbook.

### Ví dụ: synthetic create-order thất bại

1. Kiểm tra probe runner và test account.
2. Xác minh endpoint, DNS và TLS.
3. Dùng correlation ID tra request/trace.
4. Kiểm tra API error, DB state và payment sandbox.
5. Xác minh event/consumer và business state.
6. So sánh cohort mới với control.
7. Pause rollout nếu lỗi có khả năng ảnh hưởng user.
8. Gọi service/dependency owner theo runbook.
9. Chỉ resume khi probe và real-user SLI đạt.

### Không tự động rollback chỉ dựa vào một probe

Probe có thể lỗi do runner, network hoặc test data. Cần xác minh độc lập trước khi thực hiện hành động lớn, trừ khi policy quy định automatic stop cho một điều kiện rõ ràng. Với tín hiệu nghiêm trọng, pause rollout thường ít rủi ro hơn tiếp tục tăng traffic trong khi điều tra.

## 17. Phối hợp alert, paging và người trực

Một tín hiệu chỉ có giá trị khi tới đúng người và người đó có thể hành động.

Xác minh:

- Service owner và primary/secondary on-call.
- Specialist cho database, platform, security và dependency.
- Incident commander hoặc launch lead.
- Support desk/customer communication.
- Vendor escalation contact.
- Paging policy, schedule và fallback route.
- Acknowledge timeout và escalation.
- Access vào dashboard, logs, traces và runbook.

### Phân biệt cảnh báo theo mức

- Page ngay khi có tác động nghiêm trọng hoặc cần hành động ngoài giờ.
- Ticket cho bất thường cần xử lý trong giờ làm việc.
- Dashboard annotation cho thay đổi hoặc sự kiện cần theo dõi.
- SLO alert cho nguy cơ burn error budget.

Tuning theo signal/noise trong hypercare. Không giảm severity chỉ để giảm số page nếu impact vẫn nghiêm trọng.

### Handoff giữa ca

Ghi rõ trạng thái rollout, cohort, metric bất thường, incident mở, ticket backlog, vendor case, hành động tiếp theo và người chịu trách nhiệm. Người nhận phải xác nhận đã tiếp quản.

## 18. An toàn và giới hạn của proactive check

Probe có thể tạo tải, ghi dữ liệu hoặc kích hoạt workflow. Cần có guardrail như với bất kỳ production client nào.

### Guardrail

- Rate và concurrency limit.
- Timeout và retry budget.
- Synthetic tenant/account riêng.
- Namespace và marker cho test data.
- Không gửi side effect tới người dùng thật.
- Cleanup hoặc TTL tự động.
- Kill switch cho probe.
- Credential scope tối thiểu.
- Tách test traffic khỏi business metric khi cần.
- Alert khi probe runner hoặc telemetry mất kết nối.

### Khi probe gây vấn đề

Nếu probe tạo tải bất thường, làm cạn quota hoặc ảnh hưởng dữ liệu:

1. Dừng probe bằng kill switch.
2. Xác định request và side effect phát sinh.
3. Khôi phục dữ liệu/test fixture theo runbook.
4. Kiểm tra traffic thật có bị ảnh hưởng không.
5. Ghi incident/defect và thông báo owner.
6. Sửa rate, logic hoặc quyền trước khi bật lại.

### Test probe trước khi production

Chạy probe trong staging hoặc sandbox để xác minh:

- Expected result và failure result.
- Tần suất và tải.
- Authentication/authorization.
- Timeout/retry.
- Data cleanup.
- Alert routing và deduplication.
- Hành vi khi runner hoặc dependency lỗi.

## 19. Đánh giá false positive, false negative và alert noise

Probe không chính xác có thể làm người trực mất niềm tin hoặc bỏ sót incident.

- **False positive:** Probe báo lỗi nhưng service vẫn khỏe, ví dụ runner bị mất mạng.
- **False negative:** Probe pass nhưng user journey thực tế lỗi, ví dụ probe chỉ kiểm tra endpoint nhẹ.
- **Flapping:** Probe luân phiên pass/fail gần ngưỡng.
- **Alert storm:** Nhiều alert lặp lại từ cùng một nguyên nhân.
- **Coverage gap:** Không có probe cho một tenant, region hoặc business path quan trọng.

### Cách giảm false positive

- Dùng nhiều probe location hoặc xác minh độc lập.
- Phân biệt runner health và service health.
- Chọn timeout dựa trên baseline.
- Dùng consecutive failure hoặc multi-window logic phù hợp.
- Deduplicate theo service/dependency/incident.
- Kiểm tra data freshness và clock.

### Cách giảm false negative

- Thêm business assertion, không chỉ health endpoint.
- Đo theo cohort và tenant.
- Xác minh state cuối của async workflow.
- So sánh synthetic với real-user telemetry.
- Thử failure mode trong rehearsal.
- Kiểm tra probe có cùng dependency/path với người dùng không.

### Theo dõi chất lượng probe

Metric hữu ích:

- Probe success/failure rate.
- Probe execution latency.
- Runner availability.
- Time to detect trong exercise.
- False positive rate.
- Missed detection trong game day.
- Alert-to-acknowledge time.
- Probe coverage theo journey/region/cohort.

## 20. Kết thúc giai đoạn giám sát tăng cường

Hypercare hoặc enhanced monitoring cần có thời điểm đánh giá lại và tiêu chí kết thúc. Không kết thúc chỉ vì đã hết lịch trực tăng cường.

### Exit criteria

- Critical synthetic journeys pass ổn định trong cửa sổ đã định.
- Real-user SLI/SLO đạt hoặc có residual risk được chấp nhận.
- Không có incident blocker hoặc data integrity issue chưa xử lý.
- Alert noise và false positive trong ngưỡng.
- Probe runner và telemetry pipeline hoạt động.
- Dependency và quota ổn định.
- Ticket/incident backlog có owner và trong ngưỡng.
- Runbook, dashboard và paging đã được bàn giao.
- Service owner/on-call thường trực chấp nhận ownership.
- Các action còn lại có owner, deadline và review trigger.

### Khi cần kéo dài hypercare

- Chưa quan sát đủ peak/batch/settlement cycle.
- Có lỗi intermittent chưa rõ nguyên nhân.
- Một region/cohort chưa có dữ liệu đại diện.
- Alert hoặc monitoring pipeline chưa ổn định.
- Dependency/vendor còn incident mở.
- Ticket hoặc reconciliation backlog tăng.

### Giảm cường độ theo giai đoạn

Có thể chuyển từ theo dõi liên tục sang kiểm tra định kỳ khi metric ổn định. Ghi rõ ai phê duyệt giảm cường độ và cách quay lại enhanced monitoring nếu có trigger.

## 21. Quy trình bố trí proactive checks trước go-live

### Giai đoạn A: chọn journey và câu hỏi

1. Xác định release scope, cohort và region.
2. Chọn critical business journey.
3. Xác định expected final state và side effect.
4. Chọn health, dependency, synthetic và business probe phù hợp.
5. Xác định vantage point và identity.

### Giai đoạn B: thiết kế và kiểm thử probe

1. Tạo synthetic account/data và namespace.
2. Định nghĩa request, assertion, timeout và frequency.
3. Thiết kế idempotency và cleanup.
4. Kiểm tra quyền, secret và audit.
5. Chạy staging/sandbox và fault test.
6. Xác minh probe runner, telemetry và alert path.

### Giai đoạn C: chuẩn bị dashboard/alert

1. Xác định SLI/SLO và baseline.
2. Tạo dashboard theo service, cohort và dependency.
3. Định nghĩa threshold, window và severity.
4. Link runbook và owner.
5. Test paging, deduplication và escalation.
6. Ghi monitoring gap và limitation.

### Giai đoạn D: vận hành trong rollout

1. Chạy pre-launch probe và ghi baseline.
2. Bật canary trong scope đã duyệt.
3. Theo dõi synthetic, real-user và business signals.
4. So sánh cohort/control và dependency.
5. Pause, resume hoặc rollback theo gate.
6. Ghi quyết định và timestamp mỗi wave.

### Giai đoạn E: hypercare và handoff

1. Duy trì enhanced monitoring qua các chu kỳ nghiệp vụ cần thiết.
2. Triage alert/ticket và tuning noise.
3. Xác minh exit criteria.
4. Bàn giao dashboard, probe owner, runbook và alert route.
5. Giảm cường độ theo approval.
6. Theo dõi trigger tái kích hoạt enhanced monitoring.

## 22. Ví dụ: go-live cho dịch vụ checkout

Một dịch vụ checkout mới được mở dần cho các tenant. Hành trình gồm login, tạo order, payment authorization, phát event và cập nhật fulfillment.

**Probe design:** Nhóm tạo synthetic tenant và payment sandbox. Probe đăng nhập, tạo một đơn có marker, chờ payment sandbox trả trạng thái, xác minh order state và event consumer. Mỗi lần chạy có correlation ID/idempotency key và dữ liệu được cleanup theo TTL.

**Monitoring:** Dashboard tách canary cohort khỏi control, hiển thị checkout completion, payment pending/failed, p95/p99 latency, provider error, queue oldest age và support ticket rate. External probe chạy từ hai vị trí để kiểm tra DNS/TLS và endpoint public.

**Alert:** Business success giảm kéo dài tạo page cho checkout on-call; provider latency tăng tạo cảnh báo dependency; probe runner mất heartbeat tạo alert monitoring riêng. Mỗi alert có runbook và owner.

**Canary:** Nhóm bắt đầu với cohort nhỏ đủ đại diện. Chỉ tăng wave khi synthetic journey pass, business SLI ổn định, payment quota còn headroom, queue drain bình thường và support backlog trong ngưỡng.

**Failure scenario:** Trong rehearsal, provider nhận payment nhưng response bị mất. Probe xác minh operation chuyển pending/unknown, retry không tạo charge trùng và reconciliation có thể tra cứu bằng operation ID. Khi broker tạm dừng, service không báo fulfillment hoàn tất giả.

**Hypercare:** Launch lead theo dõi qua peak window và settlement cycle. Khi alert noise được tuning, ticket có owner, dashboard/runbook bàn giao và SLI ổn định, service owner phê duyệt kết thúc enhanced monitoring.

Ví dụ cho thấy synthetic journey cần xác minh trạng thái cuối và side effect. Một API response thành công chưa chứng minh checkout hoàn tất.

## 23. Mẫu proactive check plan

Mẫu YAML mô tả journey, probe, identity, frequency, assertion và guardrail. Các giá trị trong ngoặc vuông cần được xác định theo dịch vụ.

~~~yaml
proactive_check_plan:
  service: "checkout-service"
  release_id: "[release ID]"
  owner: "[probe owner]"
  scope:
    environment: "production"
    regions:
      - "[region-a]"
      - "[region-b]"
    cohort: "[synthetic tenant/cohort]"
  journeys:
    - name: "checkout-completion"
      type: "synthetic-transaction"
      entrypoint: "[approved endpoint]"
      identity_reference: "[synthetic identity]"
      data_namespace: "[test data marker]"
      frequency_seconds: "[approved interval]"
      timeout_seconds: "[approved timeout]"
      assertions:
        - "order state reaches expected terminal state"
        - "payment state matches sandbox result"
        - "event is processed without duplicate side effect"
      cleanup:
        method: "[cleanup job or TTL]"
        owner: "[data/probe owner]"
  guardrails:
    max_concurrency: "[approved limit]"
    retry_budget: "[approved retry policy]"
    kill_switch: "[control reference]"
    external_side_effects: "disabled"
  telemetry:
    correlation_id: "required"
    dashboard: "[dashboard reference]"
    alert_policy: "[alert policy reference]"
  validation:
    staging_test: "pending"
    permission_review: "pending"
    cleanup_test: "pending"
    alert_route_test: "pending"
~~~

## 24. Mẫu enhanced monitoring và go-live gate

~~~yaml
go_live_monitoring:
  release_id: "[release ID]"
  launch_lead: "[role/reference]"
  observation:
    start: "[timestamp]"
    planned_end: "[timestamp]"
    timezone: "[timezone]"
    stability_window: "[approved duration]"
  signals:
    business_success:
      source: "[SLI query]"
      threshold: "[approved threshold]"
      window: "[evaluation window]"
    latency_p95:
      source: "[metric query]"
      threshold: "[approved threshold]"
    error_rate:
      source: "[metric query]"
      threshold: "[approved threshold]"
    dependency_health:
      source: "[dependency dashboard]"
      threshold: "[approved condition]"
    support_demand:
      source: "[ticket/page dashboard]"
      threshold: "[approved threshold]"
  alerting:
    primary_oncall: "[schedule reference]"
    secondary_oncall: "[schedule reference]"
    runbook: "[runbook reference]"
    escalation_policy: "[policy reference]"
  rollout:
    current_wave: "[wave]"
    traffic_share: "[approved percentage]"
    next_wave_gate: "[gate reference]"
    stop_conditions: "[approved stop conditions]"
  hypercare:
    exit_criteria: "[criteria reference]"
    handoff_owner: "[operations owner]"
  decision:
    status: "pending"
    approver: "[decision authority]"
~~~

Hai mẫu chỉ là cấu trúc minh họa. Không đưa token, password, private key hoặc dữ liệu production vào YAML. Ngưỡng và lịch chạy phải dựa trên SLI/SLO, baseline và phê duyệt của service owner.

## 25. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác minh các kiểm tra chủ động và monitoring có thể phát hiện lỗi quan trọng, cung cấp ngữ cảnh đủ để xử lý và không gây rủi ro mới.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Journey coverage | Journey map, criticality và probe mapping | Các hành trình quan trọng có được kiểm tra không? |
| Health semantics | Liveness/readiness/startup definition | Probe có phân biệt process, instance và service không? |
| Synthetic transaction | Script, identity, data marker, assertion và cleanup | Có kiểm tra trạng thái cuối và side effect không? |
| Probe location | Vantage point, region và network path | Có phát hiện lỗi theo vùng hoặc từ góc nhìn người dùng không? |
| SLI/SLO baseline | Metric definition, denominator, baseline và threshold | Ngưỡng có cơ sở và đo đúng business outcome không? |
| Dashboard | Service, dependency, business và support dashboard | Người trực có thể xác định impact và nguyên nhân không? |
| Alert | Rule, severity, route, runbook và test delivery | Alert có actionable và tới đúng owner không? |
| Canary | Cohort, control, gate và wave evidence | Có đủ tín hiệu để tăng hoặc dừng rollout không? |
| Dependency | Provider latency, quota, health và fallback | Dependency được quan sát từ integration thực tế không? |
| Security | Probe identity, least privilege, secret và audit | Probe có an toàn và không bypass policy không? |
| Monitoring health | Runner heartbeat, ingestion, evaluator và paging | Có phát hiện khi chính monitoring bị lỗi không? |
| Safety | Rate limit, timeout, retry, kill switch và cleanup | Probe có thể gây tải hoặc side effect ngoài ý muốn không? |
| Operations | Roster, escalation, runbook và handoff | Người trực có thể hành động khi alert xảy ra không? |
| Hypercare | Observation window, exit criteria và owner | Có điều kiện rõ để giảm giám sát tăng cường không? |
| Evidence | Test run, dashboard query, timestamp và decision record | Có thể truy vết bằng chứng theo release/wave không? |

### Tiêu chí sẵn sàng tối thiểu

Trước khi mở dịch vụ hoặc tăng traffic, cần chứng minh:

- Critical journey và trạng thái cuối cần xác minh đã được xác định.
- Health/readiness check có ngữ nghĩa đúng và không gây restart storm.
- Synthetic probe dùng identity/data riêng, có idempotency và cleanup.
- Probe location phù hợp với region và network path cần kiểm tra.
- SLI/SLO, denominator, baseline và threshold được ghi.
- Dashboard bao phủ system, dependency, business và support signals.
- Alert có severity, owner, runbook, paging và escalation.
- Canary có cohort, control, stability window và stop condition.
- Monitoring pipeline và probe runner có health signal riêng.
- Probe có rate limit, timeout, retry budget và kill switch.
- Security review xác nhận least privilege và không lộ secret/PII.
- Hypercare có roster, exit criteria và handoff.
- Evidence gắn với release ID, wave và thời điểm.

Nếu synthetic probe chỉ kiểm tra endpoint nhưng không xác minh kết quả nghiệp vụ, hoặc alert không có owner và hành động, chưa đủ bằng chứng để coi proactive monitoring đã sẵn sàng.

## 26. Những sai lầm thường gặp

**Chỉ dựa vào health endpoint.** Endpoint có thể trả healthy trong khi business journey lỗi. Thêm synthetic/business probe có assertion trạng thái cuối.

**Dùng liveness để kiểm tra mọi dependency.** Dependency chậm có thể làm pod restart hàng loạt. Tách liveness và readiness theo ngữ nghĩa.

**Probe tạo giao dịch thật.** Có thể gửi email, charge payment hoặc tạo dữ liệu khách hàng. Dùng sandbox, synthetic tenant và cleanup.

**Không kiểm tra side effect.** API trả thành công nhưng event hoặc workflow chưa hoàn tất. Kiểm tra state cuối và correlation.

**Probe từ một vị trí duy nhất.** Có thể bỏ sót DNS, region hoặc network-specific failure. Dùng nhiều vantage point cho luồng quan trọng.

**Không phân biệt runner lỗi với service lỗi.** Tạo false positive và alert noise. Theo dõi runner heartbeat và xác minh độc lập.

**Dashboard chỉ có infrastructure metrics.** CPU xanh không chứng minh giao dịch thành công. Bổ sung business SLI và dependency signals.

**Alert không có runbook hoặc owner.** Người trực mất thời gian tìm cách xử lý. Gắn route, owner và hành động đầu tiên.

**Không theo dõi cohort.** Lỗi release mới có thể bị metric tổng hợp che lấp. Tách theo version, tenant, region và wave.

**Tăng wave theo thời gian.** Hết thời gian canary không chứng minh gate đạt. Yêu cầu metric và support signal.

**Không giám sát monitoring pipeline.** Probe hoặc paging có thể ngừng mà không ai biết. Tạo heartbeat và alert cho monitoring gap.

**Kết thúc hypercare quá sớm.** Batch, peak hoặc settlement chưa diễn ra. Dùng stability window theo chu kỳ nghiệp vụ.

## 27. Checklist kết thúc đánh giá

Trước khi ORR xác nhận kiểm tra chủ động và giám sát tăng cường đã sẵn sàng, hãy kiểm tra:

- Journey quan trọng, cohort và region được xác định.
- Probes phù hợp với câu hỏi liveness, readiness, dependency hoặc business.
- Synthetic transaction xác minh state cuối và side effect.
- Synthetic identity/data có namespace, idempotency và cleanup.
- Probe location đại diện cho network path và region quan trọng.
- SLI/SLO, baseline, denominator và threshold rõ ràng.
- Dashboard có system, dependency, business và support view.
- Alert có severity, owner, route, runbook và escalation.
- Canary gate có control, stability window và stop condition.
- Probe runner, telemetry ingestion và paging có monitoring riêng.
- Probe có rate limit, timeout, retry budget và kill switch.
- Secret, PII và quyền của monitoring được bảo vệ.
- Hypercare có roster, duration, exit criteria và handoff.
- False positive, false negative và monitoring gap được xem xét.
- Evidence được liên kết với release ID, wave và timestamp.
- Residual risk và action có owner/deadline.

Bố trí kiểm tra chủ động và giám sát tăng cường giúp nhóm phát hiện vấn đề trước khi phạm vi ảnh hưởng lan rộng và có căn cứ để điều khiển từng bước go-live. Khi probe xác minh đúng hành trình, dashboard kết nối tín hiệu kỹ thuật với kết quả nghiệp vụ, alert tới đúng người và rollout có gate rõ ràng, nhóm có thể tiếp tục hoặc dừng dựa trên bằng chứng. Dịch vụ chỉ nên rời hypercare khi các tín hiệu quan trọng ổn định và đội vận hành thường trực đã nhận đầy đủ ownership.
