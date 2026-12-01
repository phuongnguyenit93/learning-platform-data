# Nhà cung cấp thông báo phục hồi nhưng người dùng vẫn bị ảnh hưởng

Một nhà cung cấp gửi thông báo “service restored” và dashboard phía họ đã xanh. Tuy nhiên, khách hàng của bạn vẫn gặp timeout, một số giao dịch ở trạng thái pending, queue tiếp tục tăng và tỷ lệ hoàn tất nghiệp vụ chưa trở lại bình thường. Support vẫn nhận ticket mới. Nếu đội ứng cứu đóng incident ngay theo thông báo của vendor, người dùng có thể tiếp tục chịu ảnh hưởng và các side effect chưa được xử lý. Nếu đội chỉ lặp lại yêu cầu “vendor kiểm tra lại” mà không đưa ra bằng chứng cụ thể, quá trình phối hợp sẽ kéo dài và không ai chịu trách nhiệm cho hành trình end-to-end.

**Nhà cung cấp thông báo phục hồi nhưng người dùng vẫn bị ảnh hưởng** là tình huống phối hợp trong đó trạng thái một thành phần bên ngoài đã phục hồi theo xác nhận của provider, nhưng service journey của tổ chức vẫn suy giảm. Người điều phối phải giữ incident ownership ở phía dịch vụ của mình, kiểm chứng tác động từ góc nhìn người dùng, xác định phần đường đi còn lỗi, phối hợp vendor bằng evidence có thể hành động và chỉ tuyên bố phục hồi khi recovery criteria end-to-end đạt.

Thông báo phục hồi từ vendor là một tín hiệu quan trọng, nhưng chỉ phản ánh phạm vi mà vendor đo và chịu trách nhiệm. Nó không tự chứng minh request từ khách hàng của bạn đã đi qua DNS, network, gateway, adapter, provider, callback, queue, ledger và downstream thành công. Có thể provider đã sửa lỗi gốc nhưng request cũ còn pending; có thể một region hoặc tenant vẫn dùng endpoint cũ; có thể webhook bị trễ; hoặc dữ liệu cần reconciliation. Nhiệm vụ của Incident Commander là điều phối việc xác minh những lớp này, duy trì thông tin nhất quán và tránh để giả định thay thế bằng chứng.

Bài học thuộc chương **Tình huống phối hợp** của module DEVOPS_INCIDENT_MANAGEMENT. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài học này tập trung vào phối hợp giữa đội nội bộ, vendor và các bên liên quan khi tuyên bố phục hồi chưa khớp với trải nghiệm thực tế của người dùng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt provider component recovery với end-to-end service recovery.
2. Duy trì incident ownership và Incident Command khi một dependency bên ngoài tuyên bố đã phục hồi.
3. Xác định user impact, affected journey, region, tenant và operation còn lỗi.
4. Thu thập evidence có timestamp, correlation ID, request outcome và phạm vi ảnh hưởng.
5. Phân tích các lớp có thể còn lỗi sau khi provider khôi phục.
6. Phối hợp vendor qua một liaison với yêu cầu kỹ thuật rõ ràng và escalation path.
7. Quản lý request timeout, retry, unknown outcome, callback, queue và reconciliation an toàn.
8. Truyền thông nội bộ/khách hàng chính xác khi trạng thái chưa được xác nhận.
9. Thiết lập recovery gates, stable observation window và tiêu chí đóng incident.
10. Ghi decision log, owner, next update time và residual risk.

## 1. Hiểu đúng thông báo “provider đã phục hồi”

Thông báo từ vendor thường được xây dựng dựa trên telemetry, service boundary và tiêu chí vận hành của chính provider. Tổ chức sử dụng dịch vụ cần hiểu rõ provider đã xác nhận điều gì.

### 1.1. Các trạng thái có thể bị gọi chung là recovered

| Provider statement | Có thể có nghĩa | Chưa chứng minh điều gì |
|---|---|---|
| Incident mitigated | Biện pháp đã giảm tác động trong phạm vi provider | Mọi customer request đã thành công |
| Core service healthy | Component chính đạt health check | Callback, data path và downstream đã phục hồi |
| Error rate returned to baseline | Metric tổng hợp của provider bình thường | Một region/tenant/operation cụ thể không còn lỗi |
| New requests succeed | Request mới đang được xử lý | Request cũ timeout/pending đã có kết quả cuối |
| Incident resolved | Provider đóng incident theo quy trình của họ | Consumer đã reconciliation và xác nhận business outcome |
| Monitoring green | Dashboard provider không còn alert | Telemetry phía khách hàng không có blind spot |

Không diễn giải một statement rộng hơn bằng chứng mà vendor cung cấp. Hãy hỏi metric, scope, time window, region, API/operation và điều kiện nào được dùng để xác nhận.

### 1.2. Provider health và customer outcome là hai lớp khác nhau

Provider có thể báo healthy ở control plane trong khi:

- Client của bạn vẫn dùng DNS record hoặc endpoint cũ.
- Một network path hoặc peering route còn lỗi.
- Connection pool giữ connection đã hỏng.
- Circuit breaker chưa half-open/reset.
- Retry queue đang replay request cũ.
- Webhook/callback delivery backlog chưa drain.
- Consumer chưa xử lý event mới.
- Payment/order state vẫn pending hoặc unknown.
- Cache chứa response hoặc configuration cũ.
- Chỉ một region, tenant, account tier hoặc API version còn lỗi.

Vì vậy, trạng thái provider là một phần evidence. Service owner vẫn phải đo journey của chính mình.

### 1.3. Câu hỏi đầu tiên của Incident Commander

Không hỏi đơn giản “vendor nói đã xong chưa?”. Hãy hỏi:

- Người dùng nào vẫn bị ảnh hưởng?
- Hành trình nào chưa hoàn tất?
- Lỗi bắt đầu và tiếp tục trong khoảng thời gian nào?
- Request mới có khác request cũ không?
- Có region/tenant/API version nào khác biệt?
- Tín hiệu nào cho thấy provider đã phục hồi?
- Tín hiệu nào cho thấy dịch vụ của chúng ta vẫn chưa phục hồi?
- Có operation nào có unknown final outcome hoặc side effect chưa đối soát?

## 2. Giữ ownership end-to-end

Vendor chịu trách nhiệm cho dịch vụ và cam kết của họ. Đội của bạn chịu trách nhiệm điều phối incident ảnh hưởng tới dịch vụ và người dùng của mình. Hai trách nhiệm này bổ sung cho nhau.

### 2.1. Incident không tự kết thúc khi vendor đóng case

Giữ incident nội bộ ở trạng thái đang điều tra/mitigating cho tới khi:

- Customer impact đã được đo.
- Critical user journeys đạt recovery criteria.
- Residual operation được đối soát.
- Downstream và callback path ổn định.
- Monitoring đủ coverage.
- Service owner/IC xác nhận.

Vendor case có thể chuyển Resolved trong khi incident nội bộ vẫn mở. Ghi liên kết giữa hai record, nhưng không đồng bộ trạng thái một cách máy móc.

### 2.2. Vai trò của Incident Commander

IC chịu trách nhiệm:

- Duy trì incident objective và mức độ ưu tiên.
- Phân vai technical leads, vendor liaison, communications và scribe.
- Giữ một incident timeline/status source chuẩn.
- Yêu cầu evidence thay vì tranh luận theo giả định.
- Quản lý quyết định mitigation và approval.
- Xác định recovery gates và điều kiện escalation.
- Đảm bảo các đội không thực hiện thay đổi xung đột.
- Tuyên bố resolved theo authority và bằng chứng.

IC không cần tự điều tra mọi chi tiết kỹ thuật. IC điều phối các owner để mỗi câu hỏi có người chịu trách nhiệm và thời hạn cập nhật.

### 2.3. Vai trò Vendor Liaison

Chỉ định một đầu mối trao đổi với provider khi incident cần phối hợp kéo dài. Liaison:

- Mở/duy trì vendor support case theo quy trình.
- Gửi evidence đã được phép chia sẻ.
- Yêu cầu provider xác nhận scope, timestamps và affected components.
- Theo dõi action, owner và ETA của vendor.
- Đưa câu trả lời vào incident record.
- Escalate khi không có phản hồi hoặc câu trả lời chưa giải quyết được impact.

Liaison không tự thay IC quyết định trạng thái incident và không tự hứa ETA với khách hàng dựa trên dự đoán của vendor.

## 3. Xác định user impact còn tồn tại

Khi vendor thông báo phục hồi, nhóm cần xác minh impact bằng tín hiệu từ phía mình.

### 3.1. Xác định journey

Ví dụ với payment journey:

1. Client gửi yêu cầu thanh toán.
2. Checkout/API gateway nhận request.
3. Payment adapter gọi provider.
4. Provider trả kết quả đồng bộ hoặc xử lý bất đồng bộ.
5. Provider gửi callback/webhook.
6. Consumer cập nhật payment state.
7. Order service/ledger ghi nhận kết quả.
8. Customer nhận trạng thái cuối.

Provider có thể phục hồi ở bước 3–4 trong khi callback, consumer hoặc ledger vẫn chưa đồng bộ. Một transaction chỉ được coi là hoàn tất khi business state cuối đáp ứng định nghĩa.

### 3.2. Đo theo logical operation

Không dùng số lượng HTTP attempts làm số lượng giao dịch nghiệp vụ. Một logical operation có thể tạo nhiều attempts do retry. Cần theo dõi:

- Logical operation ID.
- Idempotency key/reference.
- Attempt count và retry reason.
- Provider request/reference ID.
- Final state: success, declined, failed, pending, unknown.
- Callback state và delivery attempts.
- Ledger/order reconciliation result.

Không ghi raw card data, token hoặc PII vào incident channel. Dùng ID đã được phê duyệt và kênh bảo mật.

### 3.3. Phân đoạn impact

Đánh giá theo:

- Region/availability zone.
- Tenant/customer cohort.
- API endpoint/version.
- Operation type.
- Provider account/merchant profile.
- Network route/egress path.
- Synchronous vs asynchronous processing.
- New request vs request đã phát sinh trước mitigation.

Tổng metric có thể xanh trong khi một cohort nhỏ nhưng quan trọng vẫn lỗi. Luôn kiểm tra các phân đoạn có ý nghĩa nghiệp vụ và cam kết dịch vụ.

### 3.4. Phân biệt symptom còn tồn tại

| Symptom | Cần xác minh |
|---|---|
| Timeout vẫn cao | Client-side timeout, network, pool wait, provider latency |
| New request thành công nhưng order cũ pending | Unknown outcome, callback và reconciliation |
| API success nhưng order chưa complete | Async consumer, event delivery, ledger |
| Một region vẫn lỗi | DNS, routing, egress, endpoint affinity |
| Chỉ một tenant lỗi | Provider account/config/rate limit/credential scope |
| Error giảm nhưng queue age tăng | Backlog và consumer progress |
| Dashboard xanh nhưng support vẫn báo lỗi | Telemetry coverage, delayed report, cohort gap |

## 4. Thu thập evidence có thể hành động

Thông điệp “vẫn lỗi” quá chung để vendor điều tra. Evidence cần cho thấy request nào, ở đâu, khi nào, kết quả gì và tác động ra sao.

### 4.1. Evidence packet tối thiểu

Chuẩn bị:

- Incident ID nội bộ và vendor case ID.
- UTC timestamps và time window.
- Service, environment, region và API version.
- Logical operation/request correlation ID đã được phép chia sẻ.
- Provider reference ID nếu có.
- Error code/category và sanitized response.
- Attempt/retry count.
- Latency/timeout distribution.
- New vs existing request distinction.
- Callback/webhook delivery status.
- Customer/business impact summary theo cohort.
- Dashboard/query hoặc log/trace evidence có access phù hợp.
- Các mitigation đã thử và kết quả.

### 4.2. Evidence quality

Với mỗi evidence, ghi:

- Nguồn tạo dữ liệu.
- Thời điểm event và thời điểm quan sát.
- Timezone.
- Confidence (confirmed/estimated/unknown).
- Query/filter.
- Scope.
- Người thu thập.

Không gửi screenshot không có time window hoặc log excerpt không có correlation context nếu có thể cung cấp thông tin tốt hơn.

### 4.3. Không chia sẻ dữ liệu nhạy cảm vượt quyền

Trước khi gửi provider:

- Loại bỏ secret, access token và private key.
- Mask PII theo policy.
- Không gửi raw payment credential.
- Dùng secure support channel đã được phê duyệt.
- Chia sẻ tối thiểu dữ liệu cần để điều tra.
- Ghi lại nội dung/ID evidence đã gửi và thời điểm.

Nếu vendor yêu cầu dữ liệu nhạy cảm, chuyển qua Security/Privacy/Data owner để xác định kênh và phạm vi được phép.

## 5. Phân tích các lớp còn có thể lỗi sau provider recovery

Không giả định provider là nguyên nhân duy nhất chỉ vì sự cố bắt đầu tại dependency đó. Hãy kiểm tra toàn bộ path theo hypothesis.

### 5.1. DNS và endpoint discovery

Khả năng:

- Resolver cache vẫn giữ IP cũ.
- TTL chưa hết trên một số client.
- Một region dùng private endpoint khác.
- Service discovery cache chưa refresh.
- Failover endpoint chưa được propagate.

Evidence:

- DNS answer theo region/host.
- Resolver/cache TTL.
- Connection destination từ client side.
- Endpoint configured vs endpoint effective.

### 5.2. Network và connection lifecycle

Khả năng:

- Egress route/peering còn lỗi.
- Firewall/security group chưa đồng bộ.
- TLS handshake hoặc certificate path lỗi.
- Connection pool giữ socket stale.
- NAT/connection tracking cạn.
- Proxy/service mesh còn áp dụng fault policy.

Evidence:

- Connect/handshake/TTFB/response latency tách riêng.
- TCP reset, retransmission, packet loss.
- Pool acquisition wait và active connection.
- Destination IP/region.
- Error distribution theo network path.

### 5.3. Client retry và circuit breaker

Khả năng:

- Retry storm vẫn tiếp tục sau provider recovery.
- Backoff quá dài làm request cũ bị trì hoãn.
- Circuit breaker chưa half-open hoặc chưa reset.
- Retry budget bị cạn.
- Idempotency key không được giữ nhất quán.
- Timeout phía client thấp hơn latency mới của provider.

Evidence:

- Attempts/logical operation ratio.
- Retry reason và delay.
- Circuit breaker state.
- Request age và deadline.
- Idempotency/replay behavior.

Không tăng timeout hoặc retry vô hạn để “bắt cho được” response. Thay đổi policy phải theo owner, budget và risk.

### 5.4. Callback/webhook và asynchronous delivery

Khả năng:

- Provider gửi callback nhưng endpoint nội bộ từ chối.
- Webhook subscription vẫn trỏ URL cũ.
- Signature verification hoặc certificate lỗi.
- Callback delivery backlog.
- Consumer paused hoặc lag cao.
- DLQ còn event cần xử lý.

Evidence:

- Provider callback delivery logs.
- Internal ingress logs.
- Signature verification result.
- Consumer lag/oldest event age.
- Retry/DLQ count.
- Event correlation ID và final state.

### 5.5. Cache và state propagation

Khả năng:

- Cache giữ trạng thái lỗi hoặc pending.
- Configuration/feature flag chưa propagate.
- Read replica hoặc projection cập nhật chậm.
- Session affinity giữ user ở endpoint lỗi.
- Local negative cache chưa hết TTL.

Evidence:

- Cache hit/miss và age.
- Config version trên runtime.
- Read/write path.
- Projection freshness.
- Cohort-specific result.

Không flush cache rộng hoặc reset state tùy tiện; xác định key/scope, side effect và owner trước.

### 5.6. Provider account, quota và tenant-specific configuration

Khả năng:

- Provider khôi phục core API nhưng một merchant/account vẫn bị hold.
- Rate limit hoặc quota chưa được reset.
- Credential/API version khác nhau.
- Một product/operation type còn degraded.
- Regional account routing chưa trở lại.

Evidence:

- Account/merchant reference đã mask.
- Endpoint và API version.
- Quota/rate-limit response headers.
- Operation type.
- Provider case confirmation theo account/scope.

### 5.7. Data reconciliation và unknown outcome

Timeout có thể xảy ra sau khi provider đã commit side effect. Khi provider phục hồi, request mới có thể thành công nhưng request cũ vẫn không rõ kết quả.

Cần:

- Tách logical operation khỏi attempt.
- Đối soát provider reference với ledger/order.
- Xác định final state authoritative.
- Không retry mù operation có unknown outcome.
- Xử lý duplicate/missing side effect theo owner.
- Ghi residual scope cho tới khi reconciliation hoàn tất.

## 6. Xây dựng hypothesis tree

Một hypothesis tree giúp nhóm điều tra có hệ thống và phân công được owner.

| Nhánh | Hypothesis | Evidence cần | Owner gợi ý |
|---|---|---|---|
| Provider | Một API/region/account vẫn degraded | Provider status, case response, request refs | Vendor liaison |
| DNS/endpoint | Client còn tới endpoint cũ | DNS answers, effective destination | Network/platform |
| Network | Egress/TLS/connection path còn lỗi | Trace, handshake, reset, packet loss | Network |
| Client | Retry/circuit breaker/pool chưa phục hồi | Attempt ratio, breaker state, pool metrics | Service owner |
| Callback | Webhook delivery hoặc signature lỗi | Provider/internal delivery logs | Integration owner |
| Queue | Consumer lag/DLQ | Oldest age, lag, DLQ, processing rate | Messaging owner |
| Data | Unknown/pending operation chưa reconcile | Provider refs, ledger, invariants | Data/payment owner |
| Cohort | Một tenant/region/API version còn lỗi | Segmented SLI and config | Product/service owner |
| Observability | Dashboard thiếu coverage hoặc stale | Last sample, ingestion lag, query scope | Observability owner |

Không coi hypothesis là kết luận. Ghi trạng thái: untested, supported, rejected hoặc confirmed, kèm evidence và người chịu trách nhiệm.

## 7. Phối hợp với vendor có cấu trúc

Vendor support thường làm việc theo queue, severity và escalation policy. Một yêu cầu có cấu trúc giúp họ xử lý nhanh hơn và tránh trao đổi vòng lặp.

### 7.1. Một đầu mối, một case, một timeline

- Chỉ định Vendor Liaison.
- Dùng một vendor case chính hoặc liên kết case con.
- Ghi mọi update vào incident record nội bộ.
- Đưa câu trả lời của vendor vào timeline cùng timestamp.
- Phân biệt vendor confirmed fact với internal hypothesis.
- Theo dõi next update time và escalation trigger.

Tránh nhiều đội gửi yêu cầu rời rạc với correlation IDs và mô tả khác nhau.

### 7.2. Các câu hỏi cụ thể cần gửi

1. Thành phần/API/region nào được xác nhận phục hồi?
2. Metric và time window nào được dùng để xác nhận?
3. Có account, tenant, merchant hoặc operation type nào còn degraded?
4. Request mới đã thành công ổn định chưa? Từ thời điểm nào?
5. Request cũ timeout/pending có cần replay hoặc reconciliation không?
6. Callback/webhook backlog đã drain chưa?
7. Có quota, rate limit, cache, DNS hoặc routing state cần refresh?
8. Có known issue hoặc residual degradation nào chưa đóng?
9. Provider có thể xác nhận các request references cụ thể không?
10. Ai là escalation owner và thời điểm update tiếp theo?

### 7.3. Không chỉ hỏi ETA

ETA không thay thế evidence. Nếu vendor chưa có ETA, yêu cầu next diagnostic action, owner và update time. Nếu vendor nói “monitoring green”, hỏi metric nào, ở scope nào và có bao gồm request class/region/account của bạn không.

### 7.4. Escalation path

Escalate theo:

- Business impact/severity.
- SLA/support tier.
- Thời gian không có update.
- Evidence cho thấy impact còn tiếp diễn.
- Risk data/security/financial.
- Provider case owner không thể xử lý scope cụ thể.

Có thể cần chuyển từ support queue sang incident manager, service owner, account escalation hoặc executive escalation theo hợp đồng và policy. Không đe dọa hoặc đưa ra cam kết pháp lý ngoài thẩm quyền.

## 8. Phân vai phối hợp nội bộ và bên ngoài

| Vai trò | Trách nhiệm trong tình huống |
|---|---|
| Incident Commander | Giữ ownership, ưu tiên, quyết định và recovery gates |
| Technical Lead | Điều phối hypothesis tree và các nhánh điều tra |
| Vendor Liaison | Một đầu mối làm việc với provider |
| Service Owner | Xác nhận end-to-end service behavior và mitigation |
| Network/Platform Owner | Kiểm tra DNS, route, connection và runtime |
| Integration Owner | Kiểm tra adapter, callback, webhook và retry |
| Data/Payment Owner | Xác nhận logical operation, ledger và reconciliation |
| Communications Lead | Soạn internal/customer/stakeholder updates |
| Scribe | Ghi timeline, evidence, decision và owner |
| Support Lead | Tổng hợp customer reports và cohort impact |

### 8.1. RACI minh họa

| Hoạt động | IC | Technical Lead | Vendor Liaison | Domain Owner | Comms |
|---|---|---|---|---|---|
| Xác định incident scope | A | R | C | R | I |
| Mở vendor case/escalate | A | C | R | C | I |
| Gửi evidence kỹ thuật | A | R | R | C | I |
| Chọn mitigation nội bộ | A | R | C | R | I |
| Xác nhận business recovery | A | C | I | R | I |
| Phát hành status update | A | C | C | C | R |
| Declare resolved | A/R | C | I | R | I |

RACI cần điều chỉnh theo incident policy thực tế. Vendor không thay thế IC nội bộ.

## 9. Decision log và quản lý thay đổi đồng thời

Khi nhiều đội cùng điều tra, các thay đổi có thể xung đột. Decision log giúp mọi người hiểu trạng thái và lý do.

Mỗi quyết định nên có:

- Timestamp UTC.
- Decision ID.
- Vấn đề cần quyết định.
- Evidence/assumptions.
- Options đã cân nhắc.
- Người có authority.
- Quyết định và lý do.
- Owner thực hiện.
- Expected outcome.
- Rollback/stop condition.
- Verification result.

Ví dụ: “Không tăng retry concurrency cho tới khi xác định unknown payment outcome và queue age; Payment Owner chịu trách nhiệm reconciliation; IC review lại sau 10 phút.”

### 9.1. Kiểm soát thay đổi

Trước khi chạy mitigation:

- Kiểm tra thay đổi khác đang chạy.
- Xác định scope/region/tenant.
- Ghi current state.
- Xác định blast radius.
- Xác nhận approval.
- Chuẩn bị rollback/stop condition.
- Thông báo các workstream liên quan.

Không để vendor thay đổi endpoint hoặc quota trong khi đội nội bộ đồng thời đổi DNS/traffic mà không ghi nhận và phối hợp.

## 10. Mitigation trong khi vendor đang phục hồi

Mitigation nội bộ cần giảm impact mà không làm tình hình phức tạp hơn.

Các lựa chọn có thể cân nhắc tùy kiến trúc và authority:

- Chuyển traffic sang endpoint/region đã được xác minh.
- Giảm concurrency hoặc rate để tránh retry amplification.
- Tạm dừng retry với operation có unknown outcome.
- Dùng queue/buffer có giới hạn nếu business flow cho phép.
- Circuit-break dependency và cung cấp degraded mode.
- Tạm ẩn hoặc giới hạn một operation type.
- Tách cohort/tenant bị ảnh hưởng.
- Dùng fallback provider chỉ khi đã có idempotency, reconciliation và approval.

### 10.1. Đánh giá trade-off

| Mitigation | Lợi ích | Rủi ro cần kiểm soát |
|---|---|---|
| Traffic shift | Tránh endpoint/region lỗi | Region đích thiếu capacity hoặc có dependency khác |
| Reduce retry/concurrency | Giảm load và amplification | Request hoàn tất chậm hơn |
| Pause retry | Tránh duplicate side effect | Backlog/pending state tăng |
| Circuit breaker | Bảo vệ caller và dependency | Có thể từ chối request hợp lệ |
| Queue/buffer | Giữ công việc chờ xử lý | Freshness breach và backlog |
| Fallback provider | Duy trì một phần journey | Double charge, inconsistent state, reconciliation phức tạp |
| Disable operation | Ngăn lỗi lan rộng | Business capability bị giảm |

### 10.2. Không retry mù

Với timeout sau khi gửi request, không biết provider đã commit hay chưa. Retry phải dựa trên idempotency contract, final-state lookup hoặc reconciliation. Nếu không xác định được outcome, giữ trạng thái unknown và giao owner xử lý.

### 10.3. Mitigation phải có hiệu lực đo được

Ghi command applied và effective state riêng. Theo dõi:

- Business success/latency.
- Provider error/latency.
- Attempts per logical operation.
- Pending/unknown count.
- Callback delivery.
- Queue oldest age/lag.
- Data reconciliation.

## 11. Quản lý thông tin và truyền thông

Trong tình huống vendor tuyên bố phục hồi nhưng impact còn lại, ngôn ngữ phải phân biệt rõ hai nguồn trạng thái.

### 11.1. Internal update

Một status update nên gồm:

- Incident severity và thời điểm.
- User/business impact đã xác nhận.
- Vendor statement và phạm vi vendor xác nhận.
- Tín hiệu nội bộ còn bất thường.
- Các hypothesis đang kiểm tra.
- Mitigation đang chạy và kết quả.
- Residual risk/unknowns.
- Owner của từng workstream.
- Next update time.

### 11.2. Customer-facing update

Chỉ thông báo điều đã được xác nhận:

- Một số chức năng vẫn có thể bị ảnh hưởng.
- Đội đang phối hợp với provider và kiểm tra end-to-end.
- Tác động cụ thể đã biết.
- Workaround đã được xác nhận (nếu có).
- Thời điểm cập nhật tiếp theo.

Không nói “đã khôi phục hoàn toàn” chỉ vì provider đã đóng incident. Không công bố chi tiết nội bộ, dữ liệu nhạy cảm hoặc suy đoán nguyên nhân chưa được xác minh.

### 11.3. Stakeholder hỏi ETA

Nếu chưa có ETA đáng tin:

> “Provider đã thông báo component của họ phục hồi. Kiểm tra end-to-end của chúng tôi vẫn ghi nhận một phần giao dịch chưa hoàn tất. Nhóm đang đối chiếu request references, callback và trạng thái dữ liệu; chúng tôi sẽ cập nhật lại vào [thời điểm]. Hiện chưa có ETA phục hồi đầy đủ đã được xác nhận.”

Không tạo một ETA giả chỉ để trả lời câu hỏi.

### 11.4. Duy trì một nguồn status chuẩn

Comms Lead lấy status từ incident record/IC. Vendor Liaison không tự phát hành status cho khách hàng. Support dùng nội dung đã được phê duyệt, tránh diễn giải “vendor fixed” thành “customer service restored”.

## 12. Recovery gates và xác nhận end-to-end

Trước khi declare restored/resolved, cần các gate phù hợp với journey.

### 12.1. Gate 1 — Provider evidence

- Provider xác nhận component/API/region/account scope.
- Có timestamp và metric/time window.
- Known residual degradation được nêu.
- Request class của tổ chức được bao phủ.

### 12.2. Gate 2 — Internal path

- DNS/endpoint đúng.
- Network/TLS/connectivity ổn định.
- Connection pool/circuit breaker/config đã phục hồi.
- Client retry không amplification.
- New request path hoạt động.

### 12.3. Gate 3 — Asynchronous path

- Callback/webhook được giao.
- Consumer hoạt động và tiến triển.
- Queue age/lag trở về target.
- DLQ/retry được xử lý.
- Downstream state được cập nhật.

### 12.4. Gate 4 — Business/data outcome

- Logical operations có final state.
- Pending/unknown được reconciliation.
- Không có duplicate/missing side effect ngoài ngưỡng.
- Ledger/order/customer state nhất quán.
- Customer journey hoàn tất.

### 12.5. Gate 5 — Stability và monitoring

- SLI đạt target trong stable window phù hợp.
- Region/tenant/cohort bị ảnh hưởng đã được kiểm tra.
- Alert và synthetic checks hoạt động.
- Telemetry fresh và coverage đầy đủ.
- Không có recurrence hoặc backlog tăng trở lại.

Không phải mọi incident cần tất cả gate giống nhau. IC và domain owner phải định nghĩa gate trước khi tuyên bố recovery, theo loại dữ liệu và business risk.

## 13. Ví dụ timeline phối hợp

Tình huống giả định: provider gửi notice recovered lúc 10:00 UTC, nhưng checkout vẫn có 8% timeout và 120 logical operations pending.

| Thời điểm | Sự kiện | Hành động/ý nghĩa |
|---|---|---|
| 09:20 | Provider incident bắt đầu | Internal service bắt đầu thấy timeout |
| 09:24 | Internal alert firing | On-call xác minh checkout impact |
| 09:30 | Incident declared | IC, Scribe, Integration Lead được chỉ định |
| 09:36 | Vendor case mở | Liaison gửi evidence và request references |
| 10:00 | Provider thông báo core API recovered | Chưa đóng incident nội bộ |
| 10:04 | New request test cải thiện, old operations vẫn pending | Tách new traffic khỏi in-flight operations |
| 10:10 | DNS/connection path kiểm tra đạt | Loại trừ một số hypothesis |
| 10:15 | Callback delivery backlog phát hiện | Messaging/Integration owner xử lý |
| 10:25 | Callback flow ổn định, queue còn lag | Theo dõi oldest age và DLQ |
| 10:40 | Reconciliation xác nhận 116/120 | 4 operation còn unknown; giữ incident active |
| 10:55 | Provider xác nhận 4 reference cuối | Payment Owner đối chiếu ledger |
| 11:10 | Business SLI ổn định, toàn bộ operation có final state | Recovery gates đạt |
| 11:20 | IC declare resolved | Tiếp tục post-incident follow-up |

Timeline minh họa cho thấy provider recovery chỉ là một mốc trong chuỗi. Đội nội bộ cần tiếp tục xử lý callback, queue và final business state.

## 14. Sơ đồ điều phối

```mermaid
flowchart TD
    A["Vendor thông báo component recovered"] --> B["IC giữ incident active và xác minh customer impact"]
    B --> C["Phân đoạn journey, region, tenant và operation"]
    C --> D["Thu thập internal telemetry và request evidence"]
    D --> E["Vendor Liaison gửi evidence, yêu cầu scope và residual status"]
    D --> F["Technical workstreams kiểm tra DNS, network, client, callback, queue và data"]
    E --> G["Hợp nhất confirmed facts và hypothesis"]
    F --> G
    G --> H{"End-to-end recovery gates đạt?"}
    H -->|Chưa| I["Mitigate, reconcile, escalate và cập nhật stakeholder"]
    I --> D
    H -->|Đạt| J["Stable observation window và owner verification"]
    J --> K{"Không còn residual impact?"}
    K -->|Chưa| I
    K -->|Có| L["IC declare resolved và lưu evidence"]
```

## 15. Mẫu vendor escalation message

Mẫu sau dùng trong support channel đã được phê duyệt. Thay placeholder bằng dữ liệu đã được kiểm duyệt.

```text
Subject: Customer impact persists after provider recovery notice - [case/reference]

Your recovery notice at [UTC timestamp] indicates that [component/API/region]
has returned to service. Our end-to-end checks still show customer impact:

- Service/journey: [name]
- Affected region/cohort: [scope]
- Time window: [UTC start - end]
- Current symptom: [timeout/error/pending/callback delay]
- Impact metric: [value, baseline and threshold]
- New requests vs in-flight requests: [observed difference]
- Sanitized request/provider references: [approved IDs]
- Mitigations already applied: [actions and effective timestamps]

Please confirm:
1. Exact component, region, account and API scope covered by the recovery notice.
2. Metrics and observation window used to declare recovery.
3. Whether any residual degradation, quota or callback backlog remains.
4. Status of the supplied request references, where supported.
5. Whether in-flight requests require reconciliation or replay.
6. Named escalation owner and next update time.

Our incident remains active while end-to-end recovery is being verified.
Next internal update: [UTC timestamp].
```

Chỉ gửi reference và telemetry được phép chia sẻ. Không đính kèm secret, raw payment data hoặc PII.

## 16. Mẫu internal incident update

```text
INCIDENT UPDATE - [UTC timestamp]

Status: Investigating / Mitigating / Monitoring
Severity: [per internal policy]

Customer impact:
- [journey, region/cohort and observed symptom]
- [confirmed magnitude and time window]

Provider status:
- Provider reported [component/scope] recovered at [UTC time].
- Provider evidence received: [metric/window/reference].

Internal verification:
- [signals that have recovered]
- [signals still outside target]
- [pending/unknown operations or residual backlog]

Actions:
- [workstream, owner, action and effective time]
- Vendor Liaison: [case status and next update]

Risks/unknowns:
- [specific unresolved question]

Next update: [UTC time]
```

## 17. Mẫu decision log

```yaml
decision:
  id: "DEC-INC-004-07"
  incident_id: "INC-EXAMPLE-006"
  timestamp: "2026-12-01T10:15:00Z"
  question: "Can the incident be marked recovered after provider notice?"
  evidence:
    - "Provider core API recovery notice at 10:00Z"
    - "Checkout timeout ratio remains above objective"
    - "Callback queue oldest age exceeds freshness target"
    - "Four logical operations remain unknown"
  options:
    - "Close incident based on provider notice"
    - "Keep incident active and verify internal async/data path"
  decision: "Keep incident active"
  rationale: "End-to-end recovery gates are not met"
  authority: "Incident Commander"
  owners:
    - "Integration Lead: callback delivery"
    - "Messaging Owner: queue recovery"
    - "Payment Owner: reconcile unknown operations"
    - "Vendor Liaison: provider request status"
  review_at: "2026-12-01T10:30:00Z"
```

## 18. Mẫu recovery checklist

```yaml
recovery_gates:
  incident_id: "INC-EXAMPLE-006"
  provider:
    component_scope_confirmed: true
    recovery_window_documented: true
    residual_degradation_known: true
  internal_request_path:
    dns_endpoint_verified: true
    network_tls_verified: true
    new_request_success_within_target: true
    retry_rate_within_budget: true
  asynchronous_path:
    callback_delivery_healthy: false
    consumer_progress_healthy: false
    queue_oldest_age_within_target: false
    dlq_review_complete: false
  business_data:
    pending_unknown_operations: 4
    reconciliation_complete: false
    duplicate_side_effect_check: "pending"
    customer_journey_verified: false
  stability:
    stable_window_started: false
    monitoring_coverage_confirmed: true
  decision:
    recovery_status: "not_recovered"
    incident_may_be_resolved: false
    owner: "Incident Commander"
```

Boolean values and counts in this example are illustrative; a real checklist must use observed evidence and owner sign-off.

## 19. Những lỗi thường gặp trong tình huống phối hợp với vendor

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Đóng incident theo vendor status | Bỏ sót user impact nội bộ | Giữ ownership tới khi end-to-end gates đạt |
| Chỉ hỏi vendor “đã fix chưa?” | Không có evidence cụ thể | Hỏi scope, metric, time window và residual issue |
| Không phân biệt new và in-flight request | Bỏ sót unknown outcome | Theo dõi logical operation và final state |
| Nhiều đội gửi case rời rạc | Thông tin mâu thuẫn | Một Vendor Liaison và một timeline chuẩn |
| Retry mù sau recovery notice | Duplicate side effect | Kiểm tra idempotency và reconciliation |
| Chỉ xem provider dashboard | Mù callback/queue/data path | Đo end-to-end journey |
| Chỉ xem aggregate SLI | Bỏ sót region/tenant nhỏ | Segment theo cohort và operation |
| Tin vào command/notice time | Đánh giá recovery quá sớm | Xác minh effective runtime và business outcome |
| Vendor không có ETA nên nội bộ im lặng | Stakeholder thiếu thông tin | Cung cấp known facts, unknowns và next update time |
| Không ghi request references | Vendor không thể tra cứu | Gửi sanitized correlation/provider IDs |
| Không quản lý simultaneous changes | Thay đổi xung đột | Decision log, owner và change coordination |
| Declare resolved trước reconciliation | Residual financial/data risk | Recovery gate cho logical operations |
| Không kiểm tra monitoring freshness | Dashboard xanh giả | Xác minh telemetry và no-data handling |
| Escalate cảm tính | Quan hệ phối hợp xấu, thiếu hiệu quả | Dùng impact, SLA, evidence và update deadline |
| Hứa ETA chưa xác nhận | Mất niềm tin | Chỉ đưa ETA có owner và evidence |
| Không lưu vendor confirmation | Khó postmortem/contract review | Lưu case ID, timestamp và statement |

## 20. Tình huống thực hành

**Tình huống A — Provider core API xanh, một merchant vẫn lỗi.** Tổng error rate đã về baseline nhưng một merchant account vẫn nhận quota error.

*Yêu cầu:* Phân đoạn theo account/operation type, yêu cầu provider xác nhận scope và kiểm tra local credential/quota configuration.

**Tình huống B — Request mới thành công, request cũ vẫn pending.**

*Yêu cầu:* Tách new/in-flight operations, kiểm tra provider reference và reconciliation; không retry mù.

**Tình huống C — Provider báo callback service healthy nhưng queue nội bộ vẫn tăng.**

*Yêu cầu:* So sánh provider delivery logs với ingress/consumer metrics, kiểm tra signature, endpoint và DLQ.

**Tình huống D — Một region còn dùng endpoint cũ.**

*Yêu cầu:* Kiểm tra DNS cache, service discovery, connection pool và effective destination theo region.

**Tình huống E — Vendor yêu cầu gửi raw request payload chứa PII.**

*Yêu cầu:* Chuyển qua Security/Privacy owner, mask data và dùng secure support channel.

**Tình huống F — Vendor không có ETA nhưng impact vẫn tiếp diễn.**

*Yêu cầu:* Yêu cầu next diagnostic action, named owner và update time; duy trì internal mitigation.

**Tình huống G — Provider đã phục hồi nhưng retry storm tiếp tục.**

*Yêu cầu:* Kiểm tra attempts/logical operation, retry budget, breaker state và backlog trước khi tăng traffic.

**Tình huống H — Một tenant nhỏ vẫn lỗi nhưng aggregate dashboard xanh.**

*Yêu cầu:* Segment theo tenant/region/API version và đánh giá criticality theo business impact.

**Tình huống I — Traffic shift sang region khác làm latency tăng ở region đích.**

*Yêu cầu:* Đánh giá capacity, dependency quota, blast radius và rollback criteria.

**Tình huống J — Provider case được đóng nhưng chưa có final state cho giao dịch.**

*Yêu cầu:* Giữ incident nội bộ active, mở/tiếp tục reconciliation và yêu cầu case reopen/escalation khi cần.

**Tình huống K — Dashboard nội bộ không có sample sau khi vendor báo recovered.**

*Yêu cầu:* Kiểm tra telemetry freshness, exporter và no-data handling trước khi kết luận healthy.

**Tình huống L — Vendor và đội nội bộ có timestamp lệch timezone.**

*Yêu cầu:* Chuẩn hóa UTC, phân biệt event/observed time và xác minh clock source.

**Tình huống M — Vendor đề nghị retry toàn bộ pending operations.**

*Yêu cầu:* Xác minh idempotency contract, final-state lookup và approval của Payment/Data Owner.

**Tình huống N — Provider nói lỗi chỉ còn ở API version cũ.**

*Yêu cầu:* Segment traffic theo API version, đánh giá migration/fallback và thông báo owner.

**Tình huống O — Business SLI đã phục hồi nhưng queue reconciliation chưa xong.**

*Yêu cầu:* Phân biệt service restored với recovery verified; quyết định status theo residual risk và policy.

**Tình huống P — Một incident mới xuất hiện trong lúc đang theo dõi vendor recovery.**

*Yêu cầu:* Đánh giá có cùng failure domain hay incident riêng; phân công IC/workstream và tránh mất theo dõi incident ban đầu.

## 21. Checklist điều phối khi vendor báo phục hồi

**Ownership và scope**

- [ ] Incident nội bộ vẫn có IC và owner.
- [ ] Vendor Liaison được chỉ định.
- [ ] Vendor case ID liên kết với incident record.
- [ ] User journey, region, tenant và operation scope được xác định.
- [ ] New request và in-flight request được phân biệt.

**Evidence**

- [ ] Vendor recovery statement có timestamp, scope và metric.
- [ ] Internal SLI/telemetry được kiểm tra theo cohort.
- [ ] Correlation/provider references được thu thập và sanitize.
- [ ] Callback, queue, retry và data state được kiểm tra.
- [ ] Event time, timezone và evidence source được ghi.
- [ ] Hypothesis có owner và trạng thái kiểm chứng.

**Coordination**

- [ ] Một Vendor Liaison điều phối trao đổi.
- [ ] Vendor được hỏi về residual degradation, backlog và request-specific status.
- [ ] Escalation path/next update time rõ.
- [ ] Decision log ghi authority, evidence và rollback criteria.
- [ ] Internal/customer updates phân biệt provider status với customer outcome.

**Recovery**

- [ ] Provider scope phù hợp với request class của tổ chức.
- [ ] DNS/network/client path hoạt động.
- [ ] Retry/circuit breaker/connection pool ở trạng thái phù hợp.
- [ ] Callback/webhook và consumer tiến triển.
- [ ] Queue/DLQ/backlog trong ngưỡng.
- [ ] Pending/unknown operations được reconciliation.
- [ ] Business journey và data invariants đạt.
- [ ] Stable window và monitoring coverage đạt.
- [ ] IC/domain owner xác nhận trước khi resolved.

## Ghi nhớ

**Vendor thông báo phục hồi không đồng nghĩa người dùng của bạn đã phục hồi.** Hãy giữ incident ownership end-to-end, đo impact theo journey/region/tenant/operation, yêu cầu vendor cung cấp scope và evidence cụ thể, đồng thời kiểm tra DNS, network, client retry, callback, queue, cache và data reconciliation.

Một Vendor Liaison thống nhất, một timeline có nguồn, decision log rõ và status update phân biệt confirmed facts với unknowns sẽ giúp các đội phối hợp hiệu quả. Chỉ declare recovery khi provider path, internal path, asynchronous processing, business/data outcome và monitoring đều đạt recovery gates đã định. Nếu còn pending operation hoặc residual impact, ghi rõ owner và tiếp tục xử lý thay vì đóng incident theo trạng thái của nhà cung cấp.
