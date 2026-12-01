# Theo dõi trạng thái nhà cung cấp mà vẫn kiểm chứng tác động thực tế

> **Chương:** Sự cố phụ thuộc  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu.** Một nền tảng đặt lịch thấy tỷ lệ hoàn tất thanh toán đúng hạn giảm ở region A. Provider payment hiển thị tất cả component là Operational; support case mới nhất ghi “No known issue”. Dashboard nội bộ vẫn có 2xx, nhưng p99 tăng cao, callback đến muộn và một số giao dịch đang UNKNOWN. Một kỹ sư cho rằng incident đã kết thúc vì status page xanh; một kỹ sư khác muốn tiếp tục báo outage toàn provider. Cả hai kết luận đều vượt quá những gì dữ liệu hiện có chứng minh.

Trạng thái do vendor công bố là **một nguồn thông tin quan trọng**, nhưng chỉ mô tả phạm vi và định nghĩa mà vendor đang theo dõi. Nó không tự chứng minh mọi account, endpoint, region và hành trình của khách hàng đều khỏe. Ngược lại, một nhóm khách hàng bị ảnh hưởng không nhất thiết đồng nghĩa toàn bộ dịch vụ vendor đang outage.

Năng lực cần có là **theo dõi song song trạng thái vendor và tác động thực tế của hệ thống mình**, nối các tín hiệu ở đúng phạm vi và thời gian, quản lý những điểm chưa biết, rồi quyết định khi nào mitigated/recovered/closed. Đây là một phần của DEVOPS_INCIDENT_MANAGEMENT: phát hiện, phân cấp ảnh hưởng, Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông và postmortem không đổ lỗi.

**Kết quả học tập:** Sau bài này, người học có thể:

1. Phân biệt vendor status page, component status, support update, health API, maintenance notice và customer-facing SLI.
2. Xác định đúng product, endpoint, method, account, tenant, region, POP, environment và operation type.
3. Đánh giá timestamp, timezone, freshness, aggregation window, sampling và phạm vi dữ liệu.
4. Đối chiếu trạng thái vendor với RUM, synthetic, logs, metrics, traces, queue và business ledger.
5. Phân biệt availability, latency, timely valid completion, correctness và hậu quả dữ liệu.
6. Nhận diện trạng thái “xanh giả”, thiếu telemetry, partial degradation và account-specific issue.
7. Thiết kế dashboard, alert, polling cadence và incident timeline có owner.
8. Truyền thông facts/unknowns và next checkpoint mà không phóng đại hay hạ thấp tác động.
9. Xác minh mitigation/recovery theo từng cohort và hành trình nghiệp vụ.
10. Diễn tập, bàn giao và cải tiến cách theo dõi trạng thái vendor sau incident.

## 1. Hai câu hỏi khác nhau cần theo dõi

Trong incident phụ thuộc, luôn tách:

**Câu hỏi về vendor:** Nhà cung cấp công bố component/service nào đang gặp vấn đề, ở đâu, trong thời gian nào và trạng thái điều tra/mitigation ra sao?

**Câu hỏi về người dùng của mình:** Những hành trình nào đang bị ảnh hưởng, bao nhiêu logical operations không hoàn tất đúng hạn, trạng thái dữ liệu có an toàn không và khách hàng còn gặp hậu quả gì?

Hai câu hỏi có liên hệ nhưng không thay thế nhau. Vendor có thể báo Operational trong khi một merchant account bị throttling; consumer có thể báo timeout do DNS/egress nội bộ dù vendor hoàn toàn khỏe; một component có thể đã được mitigate nhưng queue/callback backlog vẫn còn.

### 1.1. Bốn lớp trạng thái

| Lớp | Ví dụ | Chủ yếu trả lời |
| --- | --- | --- |
| **Vendor component state** | Operational, Degraded, Partial outage, Major outage, Maintenance | Vendor đang công bố điều gì về component? |
| **Vendor support state** | Acknowledged, Investigating, Mitigating, Monitoring, Resolved | Case của mình đang được xử lý tới đâu? |
| **Technical path state** | DNS/connect/TLS, latency, 429/5xx, pool, queue | Đường request từ hệ thống mình có hoạt động? |
| **Business/user state** | Timely valid completion, pending, UNKNOWN, duplicate, backlog | Người dùng có hoàn tất công việc đúng và an toàn? |

Không gộp bốn lớp thành một đèn xanh/đỏ duy nhất. Có thể hiển thị chúng cạnh nhau, nhưng cần giữ định nghĩa và nguồn riêng.

### 1.2. Trạng thái không phải nguyên nhân

“Degraded” là nhãn trạng thái, không giải thích vì sao. “Operational” là nhãn theo tiêu chí vendor, không chứng minh không có lỗi theo account/region. “Investigating” không chứng minh vendor đã xác định root cause. Mọi kết luận nguyên nhân cần evidence cụ thể.

## 2. Các loại thông tin trạng thái vendor

| Nguồn | Nội dung thường có | Giới hạn |
| --- | --- | --- |
| **Public status page** | Component status, incident notice, maintenance | Có thể tổng hợp, cập nhật trễ hoặc không nêu account cụ thể |
| **Private/account status** | Tenant/account-specific health hoặc notice | Chỉ bao phủ account và feature được hỗ trợ |
| **Status API/feed** | Máy đọc trạng thái component và event | Cần hiểu schema, polling, caching và timestamp |
| **Support case** | Điều tra cho account/request IDs cụ thể | Chỉ phản ánh case và thông tin vendor cung cấp |
| **Email/notification** | Maintenance, incident, mitigation notice | Có thể đến trễ, forwarding hoặc timezone không rõ |
| **Vendor health endpoint** | Probe tới một endpoint/operation nhất định | Có thể không đi qua toàn bộ data path |
| **Service dashboard/portal** | Usage, quota, errors, account events | Metric definition và retention có thể giới hạn |
| **Post-incident report** | Timeline, cause, mitigation, follow-up | Thường có sau sự kiện; scope có thể khác impact nội bộ |

### 2.1. Status page công khai

Status page phù hợp để:

- Nhận biết vendor đã công bố sự kiện hay chưa;
- Xem component và region nào vendor cho là bị ảnh hưởng;
- Theo dõi timeline, maintenance và cập nhật mitigation;
- Có một nguồn tham chiếu chung cho support case và stakeholder.

Nó thường không thay thế telemetry theo merchant/account, endpoint, API method, POP hoặc customer cohort.

### 2.2. Support case riêng

Case riêng có thể có thông tin chính xác hơn về request IDs, account throttling hoặc tenant. Tuy vậy, thông tin case vẫn là **bằng chứng từ một nguồn**; cần đối chiếu với user outcome, logs và dữ liệu của mình.

### 2.3. Maintenance notice

Maintenance có thể là planned, emergency, rolling hoặc theo region. Kiểm tra:

- Thời gian bắt đầu/kết thúc và timezone;
- Component, endpoint, account/region bị ảnh hưởng;
- Tác động dự kiến: connection reset, latency, failover, read-only hay quota;
- Có hành động client nào cần làm không;
- Thông báo thay đổi lịch hoặc hoàn tất được gửi qua kênh nào.

Không mặc định mọi maintenance đều gây incident; cũng không bỏ qua notice chỉ vì chưa thấy impact ở một probe đơn lẻ.

## 3. Hiểu semantics của trạng thái

Tên trạng thái khác nhau giữa các vendor. Bảng dưới đây là cách diễn giải khái niệm, không phải taxonomy bắt buộc:

| Trạng thái | Diễn giải thường gặp | Điều cần xác minh |
| --- | --- | --- |
| **Operational/Available** | Vendor không ghi nhận sự cố theo tiêu chí công bố | Scope, account, endpoint, metric và freshness |
| **Degraded performance** | Một số request chậm/lỗi hoặc chất lượng giảm | Mức, region, operation và customer impact |
| **Partial outage** | Một phần component/region/feature không phục vụ | Phần nào vẫn hoạt động và phần nào không |
| **Major outage** | Suy giảm rộng theo định nghĩa vendor | Account của mình có nằm trong scope? |
| **Under maintenance** | Có hoạt động bảo trì | Planned window, impact, rollback và completion |
| **Investigating** | Vendor đang tìm hiểu | Họ đã xác nhận triệu chứng nào? |
| **Identified** | Vendor công bố một nguyên nhân/điều kiện | Đây là hypothesis, finding hay confirmed cause? |
| **Monitoring** | Đã triển khai mitigation và đang quan sát | Metric nào, scope nào, thời gian bao lâu? |
| **Resolved** | Vendor đánh dấu sự kiện đã kết thúc theo quy trình | Còn backlog, delayed effects hoặc account issue không? |

### 3.1. “Resolved” không phải “mọi hậu quả đã hết”

Vendor có thể đóng incident sau khi component khỏe lại. Các request đã nhận trước đó vẫn có thể:

- Đang ở queue hoặc retry;
- Có kết quả chưa được gửi về client;
- Chờ webhook/callback;
- Cần đối soát transaction;
- Bị xử lý chậm ở downstream;
- Để lại message trong DLQ hoặc job quá hạn.

Tổ chức cần quản lý các tác vụ này theo owner và business deadline, ngay cả khi vendor status đã chuyển Resolved.

### 3.2. “Identified” không luôn là RCA cuối

Vendor có thể đã xác định một yếu tố liên quan nhưng chưa chứng minh toàn bộ nguyên nhân. Ghi đúng mức chắc chắn và thời điểm. RCA cuối có thể được cập nhật sau incident.

## 4. Phạm vi trạng thái: component, account, region và operation

Một status xanh ở cấp sản phẩm tổng thể có thể che một lỗi nhỏ hơn nhưng vẫn nghiêm trọng với hành trình của mình.

| Chiều phạm vi | Ví dụ | Câu hỏi |
| --- | --- | --- |
| Product/service | Payment API, Identity, Messaging | Sản phẩm nào được nói tới? |
| Component | Authorize, token issuance, webhook, DNS | Phần cụ thể nào? |
| API version | v1/v2, SDK version | Có một phiên bản bị ảnh hưởng? |
| Operation type | authorize, capture, refund, query | Operation nào lỗi/chậm? |
| Account/merchant | Một merchant account hoặc project | Có throttling/account issue riêng? |
| Tenant/customer | Một nhóm tenant | Phạm vi có giới hạn theo tenant? |
| Region/zone/POP | Region A, edge POP B | Lỗi có cục bộ theo vị trí? |
| Network path | Egress/NAT/resolver/ISP | Đường đi nào được dùng? |
| Environment | Production/sandbox | Có trộn dữ liệu test và thật? |
| Time window | Một khoảng 5 phút hoặc một maintenance window | Trạng thái có còn mới? |

### 4.1. Ghi scope đã biết và chưa biết

Ví dụ:

- **Confirmed affected:** production, merchant alias M1, authorize endpoint, egress region A.
- **Not observed:** COD flow và subscription renewal.
- **Unknown:** provider processing region, các merchant account khác.

Không suy rằng toàn bộ sản phẩm vendor bị ảnh hưởng chỉ vì một account bị lỗi. Cũng không suy rằng account khác khỏe nếu chưa có traffic hoặc phép đo.

### 4.2. Region người dùng không phải region xử lý

Phân biệt:

- User origin/edge region;
- Consumer workload region;
- DNS resolver/egress region;
- Vendor endpoint/POP;
- Provider processing region nếu vendor công bố.

Đừng suy provider region từ hostname, IP hoặc vị trí người dùng nếu chưa có nguồn đáng tin.

## 5. Đường dữ liệu để đối chiếu trạng thái

~~~mermaid
flowchart LR
    U["User journey"] --> C["Consumer service"]
    C --> A["SDK / Adapter"]
    A --> N["DNS / Egress / TLS"]
    N --> V["Vendor endpoint"]
    V --> P["Provider processing"]
    P --> W["Webhook / callback"]
    W --> D["Business ledger / state"]
    C -.-> M["Internal metrics / logs / traces"]
    A -.-> M
    N -.-> M
    V -.-> S["Vendor status / support / portal"]
    P -.-> S
    D -.-> B["Business outcome"]
    M -.-> X["Incident evidence"]
    S -.-> X
    B -.-> X
~~~

Sơ đồ cho thấy status vendor là một nhánh bằng chứng; internal telemetry và business outcome là các nhánh khác. Cần nối chúng bằng timestamp, scope và identifiers phù hợp.

### 5.1. Nguồn dữ liệu nội bộ

- **RUM:** trải nghiệm thực từ browser/mobile, theo cohort và phiên bản;
- **Synthetic:** probe được kiểm soát, đo các bước đã chọn;
- **Metrics:** rate, errors, duration, histogram, queue, saturation;
- **Logs:** lỗi, response metadata, config version và operation state;
- **Traces:** thời gian từng hop, parent/child, retry attempt và error origin;
- **Business ledger:** payment/booking/order state, pending và reconciliation;
- **Support/CS:** phản ánh khách hàng, số case, nội dung tác động;
- **Deployment/change records:** release, config, secret, cert, routing.

### 5.2. Nguồn vendor

- Public/private status;
- Status API/webhook/email;
- Support case comments;
- Provider request lookup;
- Quota/usage/account dashboard;
- Maintenance/change notices;
- Post-incident report.

Mỗi nguồn cần có **owner, cách truy cập, định nghĩa, freshness và giới hạn**.

## 6. Availability không đủ để mô tả sức khỏe

Một component có thể trả 2xx nhưng vẫn không đáp ứng hành trình:

- Response tới sau user deadline;
- API thành công nhưng business commit lỗi;
- Provider accepted nhưng delivery chưa hoàn tất;
- Request được queue nhưng oldest age vượt hạn;
- Một số tenant/region bị ảnh hưởng trong khi tổng thể tốt;
- Tỷ lệ lỗi thấp nhưng giao dịch có giá trị cao đang UNKNOWN.

### 6.1. Các chiều sức khỏe

| Chiều | Câu hỏi | Metric minh họa |
| --- | --- | --- |
| Availability | Có phản hồi hợp lệ không? | Success/error rate theo contract |
| Latency | Có đủ nhanh không? | p50/p95/p99, threshold exceedance |
| Timeliness | Có hoàn tất trước deadline không? | Timely valid completion |
| Correctness | Kết quả có đúng và duy nhất không? | Duplicate/conflict/data mismatch |
| Completeness | Tác vụ downstream đã xong chưa? | Callback/delivery/queue completion |
| Capacity | Còn xử lý được tải không? | QPS, concurrency, quota, saturation |
| Freshness | Dữ liệu đo có mới không? | Last ingest/last successful poll |
| Scope coverage | Có quan sát đủ nhóm quan trọng không? | Cohort/region/tenant sample coverage |

### 6.2. SLI theo hành trình

Định nghĩa riêng cho login, payment authorization, booking, notification và các luồng quan trọng. Ví dụ:

**Timely valid payment completion** = số logical payment operations được xác nhận đúng trạng thái và hoàn tất trong deadline / số logical operations đủ điều kiện trong cùng cửa sổ.

Mẫu số phải bao gồm đúng tập operation đủ điều kiện, xử lý cancelled/abandoned/duplicate theo định nghĩa được phê duyệt. Không thay logical operations bằng HTTP attempts.

### 6.3. Vendor API success và user success

Vendor có thể đo request response 2xx; consumer cần đo kết quả cuối. Hai metric trả lời hai câu hỏi khác nhau. Nếu không tương quan được, nêu rõ khoảng trống thay vì lấy một metric thay thế metric kia.

## 7. Status page xanh nhưng user impact đỏ

Đây là tình huống cần kỹ năng phân tích, không phải lý do để bỏ một trong hai nguồn.

### 7.1. Những giả thuyết cần kiểm tra

1. **Account-specific:** quota, merchant setting, project, tenant hoặc credential.
2. **Endpoint/method-specific:** chỉ authorize, capture hoặc webhook bị chậm.
3. **Regional/POP-specific:** một POP/region/network path suy giảm.
4. **Latency degradation:** availability cao nhưng tail latency vượt deadline.
5. **Partial failure:** một phần request/tenant/version lỗi.
6. **Local path:** DNS, egress, NAT, TLS, pool hoặc SDK phía consumer.
7. **Data-plane/control-plane mismatch:** API hoạt động nhưng callback, status query hoặc dashboard trễ.
8. **Observability gap:** status page tổng hợp hoặc telemetry nội bộ thiếu mẫu.

### 7.2. Cách điều tra

- Xác định chính xác component/endpoint/account/region.
- Lấy provider references đại diện và cửa sổ có timezone.
- So sánh client phase timings với provider-side duration nếu có.
- Kiểm tra cohort khác, region khác hoặc operation khác chỉ khi có traffic/measurement hợp lệ.
- Kiểm tra DNS/connect/TLS/pool/queue và các thay đổi nội bộ.
- Hỏi support vendor về scope, request receipt, quota và account-specific status.
- Ghi facts/hypotheses/unknowns và phép kiểm tra tiếp theo.

### 7.3. Không ép hai nguồn thành một kết luận

Có thể ghi:

“Vendor public status hiện báo Operational. Internal measurement vẫn ghi nhận payment authorization p99 vượt deadline ở production account M1, egress region A. Chúng tôi chưa xác định đây là account-specific provider issue hay client/network path; vendor đang kiểm tra các request references đính kèm.”

Đây là một báo cáo chính xác: status vendor và user impact cùng tồn tại, nguyên nhân vẫn đang điều tra.

## 8. Vendor báo đỏ nhưng hệ thống mình chưa thấy tác động

Vendor có thể báo incident ở một region/component mà tổ chức chưa sử dụng hoặc chưa có traffic tới đó.

### 8.1. Điều cần làm

- Xác định component/region/account scope;
- Kiểm tra kiến trúc và dependency map xem dịch vụ mình có dùng thành phần đó không;
- Xác định traffic hiện tại, route dự phòng và cohort có thể bị ảnh hưởng;
- Kiểm tra synthetic/read-only probe có giới hạn ở các đường liên quan;
- Theo dõi user SLI, queue và data state;
- Đánh giá nguy cơ lan rộng và chuẩn bị phương án theo runbook.

### 8.2. Không tuyên bố “không ảnh hưởng” nếu chưa có traffic

Không có request trong region bị ảnh hưởng có thể chỉ có nghĩa **chưa quan sát được**. Nếu hệ thống đang failover hoặc traffic thấp, hãy ghi trạng thái là “no impact observed in current scope; coverage limited” thay vì “unaffected”.

### 8.3. Chuẩn bị theo blast radius

Một component chưa ảnh hưởng trực tiếp vẫn có thể làm tăng rủi ro nếu là dependency của failover, backup, auth, telemetry hoặc control plane. Phân tích **criticality và transitive dependency**, không chỉ traffic hiện tại.

## 9. Timestamp, freshness và độ trễ cập nhật

Một trạng thái chỉ hữu ích khi biết **nó được quan sát lúc nào và được cập nhật lúc nào**.

### 9.1. Các timestamp khác nhau

| Timestamp | Ý nghĩa |
| --- | --- |
| Event occurred at | Khi vendor nói sự kiện bắt đầu/xảy ra |
| Vendor published at | Khi status page đăng cập nhật |
| Vendor updated at | Lần cuối nội dung trạng thái thay đổi |
| Retrieved at | Khi hệ thống mình lấy dữ liệu |
| Observed at | Khi internal telemetry ghi nhận tín hiệu |
| Ingested at | Khi dữ liệu tới hệ thống monitoring |
| Business completed at | Khi nghiệp vụ được xác nhận hoàn tất |

Không dùng retrieved_at thay cho event time. Nếu status API được cache, thời điểm lấy thành công không nhất thiết là thời điểm vendor cập nhật nội dung.

### 9.2. Chuẩn thời gian

Ưu tiên ISO 8601 UTC hoặc timestamp kèm offset, ví dụ:

~~~text
event_started_at: 2026-12-01T03:00:00Z
vendor_published_at: 2026-12-01T03:07:00Z
retrieved_at: 2026-12-01T03:08:12Z
internal_observed_at: 2026-12-01T03:02:31Z
~~~

Các mốc trên chỉ minh họa. Cần ghi timezone/clock source và xem xét clock skew khi so sánh các hệ thống.

### 9.3. Freshness age

Có thể tính tuổi dữ liệu ở thời điểm hiện tại:

**Freshness age = now − source_updated_at**.

Nếu không có source_updated_at, có thể theo dõi thời điểm retrieve thành công nhưng phải ghi rõ đó là **retrieval freshness**, không phải event freshness. Không tự suy status mới chỉ vì API trả 200.

### 9.4. Hai loại stale

- **Stale status:** Nội dung vendor không được cập nhật trong thời gian dài hoặc feed không hoạt động.
- **Stale internal telemetry:** Metrics/logs không được ingest mới, dashboard đang hiển thị dữ liệu cũ.

Một bên stale không thể dùng để phủ định bên còn lại. Dashboard cần thể hiện freshness riêng cho từng nguồn.

## 10. Polling status API và notification feed

Nếu vendor cung cấp API/feed, việc lấy dữ liệu cũng phải có giới hạn và theo contract.

### 10.1. Thiết kế polling

- Dùng polling interval phù hợp với contract và mục đích, không gọi dồn dập.
- Tôn trọng rate limit, cache headers, ETag/Last-Modified hoặc cursor nếu được hỗ trợ.
- Dùng backoff/jitter khi status endpoint lỗi.
- Có timeout và retry budget riêng cho status polling.
- Phân biệt API poll thất bại với vendor component status.
- Lưu source timestamp, retrieved timestamp, response code và data version.
- Có cảnh báo khi poll stale/missing; không tự đổi component state thành Operational.

### 10.2. Notification webhook/feed

Nếu vendor gửi event:

- Xác thực chữ ký/nguồn theo contract;
- Lưu event bền vững trước khi ACK nếu cần;
- Deduplicate theo event ID;
- Xử lý out-of-order và update trùng;
- Giữ raw event trong retention đã duyệt, có redaction nếu cần;
- Đối chiếu định kỳ với status API/page để phát hiện mất event.

### 10.3. Không dùng polling thay monitoring dịch vụ

Status API thường không phản ánh user-facing journey hoặc account-specific behavior. Cần kết hợp status feed với **RUM, synthetic, internal SLI, logs/traces và business data**.

## 11. Polling failure không phải vendor outage

Nếu status endpoint trả 5xx, DNS fail hoặc auth error, có thể là:

- Status service của vendor bị lỗi;
- Mạng/egress nội bộ không tới được status host;
- Credential/token của status API hết hạn;
- Rate limit hoặc proxy chặn;
- Feed schema thay đổi;
- Client parser lỗi sau update.

Ghi riêng **status source availability** và **vendor product health**. Không chuyển mọi component thành Major Outage chỉ vì polling agent không truy cập được status page.

## 12. Sampling, sample count và giới hạn thống kê

Một status “Operational” hoặc metric “0 errors” có thể dựa trên sample không đại diện. Khi theo dõi trạng thái, luôn hỏi:

- Bao nhiêu logical operations/requests được đo?
- Sample lấy từ account/region/cohort nào?
- Có sampling ở client, gateway, tracing hay vendor không?
- Có bỏ request timeout, cancelled hoặc abandoned?
- Có missing data/collector outage?
- Window aggregation là 1 phút, 5 phút hay dài hơn?
- Metric là average, percentile hay threshold exceedance?

### 12.1. Không dùng p99 từ mẫu quá nhỏ như kết luận chắc chắn

Khi chỉ có vài request trong cửa sổ, percentile có thể không ổn định. Báo sample count và dùng histogram/threshold exceedance, request examples hoặc cửa sổ dài hơn theo policy. Không kéo dài cửa sổ đến mức che mất thời điểm bắt đầu sự cố.

### 12.2. Aggregation có thể che partial outage

Một region lớn có thể làm trung bình toàn cầu trông tốt dù một POP/tenant nhỏ bị lỗi hoàn toàn. Dashboard cần phân đoạn theo **region, account/tenant, endpoint/method, client version và operation type** khi có đủ dữ liệu và policy cho phép.

### 12.3. Không cộng percentiles

Không cộng p99 các hop để suy p99 hành trình; không lấy trung bình p99 của các region để suy p99 toàn hệ thống. Dùng end-to-end trace/SLI hoặc histogram đúng phạm vi.

## 13. Phát hiện telemetry stale hoặc mất mẫu

Một dashboard có thể hiển thị số liệu đẹp vì **không còn nhận dữ liệu mới**. Trong incident, freshness cần được xem như một tín hiệu sức khỏe độc lập.

### 13.1. Kiểm tra freshness

- Last successful scrape/poll;
- Last event/log ingest;
- Age của sample mới nhất;
- Collector/agent health và queue backlog;
- Expected vs received series/partitions;
- Missing region/tenant/endpoint;
- Clock synchronization và timestamp parse errors;
- Dashboard query/cache refresh time.

### 13.2. Phân biệt zero với missing

**Zero errors** là có quan sát và không ghi nhận lỗi trong phạm vi đo. **No data** là không có dữ liệu để kết luận. Không hiển thị missing thành 0; dùng trạng thái UNKNOWN/STALE và alert cho telemetry pipeline.

### 13.3. Nguồn độc lập

Khi một collector lỗi, đối chiếu với nguồn độc lập phù hợp: gateway counters, application logs, provider request lookup, synthetic probe hoặc business ledger. Hai dashboard dùng chung collector không phải hai nguồn độc lập.

### 13.4. Coordinated omission

Một probe chỉ gửi request mới sau khi request trước hoàn tất có thể bỏ qua khoảng thời gian hệ thống bị treo. Histogram/latency vì vậy có thể đánh giá thấp tail. Dùng workload/measurement model phù hợp, nêu rõ cách phát sinh sample và không so sánh benchmark khác phương pháp như thể tương đương.

## 14. RUM, synthetic và business telemetry

Ba nguồn này bổ sung cho nhau:

| Nguồn | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| **RUM** | Trải nghiệm thực, cohort, browser/device/network | Có sampling, ad blocker, client clock và privacy constraints |
| **Synthetic** | Probe có kiểm soát, so sánh endpoint/region theo lịch | Không đại diện toàn bộ traffic, account hoặc dữ liệu thật |
| **Business telemetry** | Kết quả cuối, logical operations, pending/duplicate | Có thể đến trễ và cần định nghĩa nghiệp vụ |

### 14.1. Thiết kế synthetic probe

Probe nên:

- Kiểm tra đúng endpoint/operation cần theo dõi;
- Dùng read-only hoặc test account/sandbox khi có side effect;
- Có rate, timeout, deadline và budget riêng;
- Phân biệt probe health với production user traffic;
- Chạy từ những vùng có ý nghĩa nhưng không tạo tải quá mức;
- Có correlation ID riêng và không lẫn với giao dịch thật;
- Ghi sample count, last success và last failure;
- Có owner, lịch, expiry và hướng xử lý khi probe lỗi.

### 14.2. Probe thành công không chứng minh mọi khách hàng thành công

Một synthetic transaction có thể đi qua account test hoặc POP khác với merchant production. Báo cáo rõ **probe scope**. Không lấy một probe thành công làm lý do phủ định RUM/SLI đang đỏ.

### 14.3. Probe thất bại cũng chưa chứng minh vendor lỗi

Probe có thể lỗi do runner, DNS resolver, credential test, test data hoặc network riêng. Kiểm tra runner health, route và các bước trước/sau dependency. Phân loại lỗi theo phase.

## 15. Correlation giữa vendor status và internal telemetry

Để kết hợp nguồn, cần mapping các trường:

| Trường | Vendor source | Internal source | Dùng để |
| --- | --- | --- | --- |
| Event time | Incident start/update timestamp | First observed / SLI breach | So sánh cửa sổ |
| Component | Component name | Dependency/endpoint mapping | Nối đúng dịch vụ |
| Region/POP | Vendor region/POP | Egress/client/workload region | Xem partial scope |
| Account | Merchant/project/tenant alias | Internal account mapping | Tìm account-specific issue |
| Request reference | Provider request ID | Operation/attempt/trace mapping | Tra request cụ thể |
| State | Operational/degraded/monitoring | User SLI/technical health | Đối chiếu kết quả |
| Change | Vendor maintenance/deploy notice | Internal release/config event | Kiểm tra tương quan |

### 15.1. Correlation không phải causation

Hai sự kiện xảy ra cùng lúc chưa chứng minh sự kiện này gây ra sự kiện kia. Ví dụ vendor maintenance bắt đầu 10:00 và latency nội bộ tăng 10:01 là một tương quan đáng điều tra; vẫn cần xem endpoint, region, request path và thay đổi nội bộ.

### 15.2. So sánh trước–trong–sau

Chọn baseline cùng loại traffic và cohort. So sánh:

- Trước incident;
- Cửa sổ bắt đầu;
- Peak impact;
- Sau vendor mitigation;
- Sau internal mitigation;
- Recovery window.

Giữ nguyên metric definition, timezone và sample scope. Nếu traffic mix thay đổi mạnh, nêu rõ vì sao so sánh có thể không trực tiếp.

## 16. Dashboard theo dõi vendor và user impact

Dashboard nên hiển thị **hai nhóm tín hiệu song song**, không ép thành một health score khó giải thích.

### 16.1. Bố cục gợi ý

| Khu vực | Nội dung |
| --- | --- |
| **Vendor status** | Component, incident ID, vendor state, source updated, retrieved at, status age |
| **Vendor scope** | Product, endpoint, account alias, region/POP, maintenance |
| **Customer impact** | Timely valid completion, affected logical operations, cohort/region |
| **Technical path** | DNS/connect/TLS, pool wait, upstream duration, 429/5xx/timeouts |
| **Tail latency** | p50/p95/p99, threshold exceedance, sample count/window |
| **Data state** | UNKNOWN, pending, duplicate, callback and reconciliation age |
| **Capacity** | QPS, concurrency, quota/headroom, queue depth/oldest age |
| **Telemetry health** | Last ingest, scrape/poll success, missing series, source freshness |
| **Incident operations** | IC, Liaison, support case ID, last update, next checkpoint |

### 16.2. Bộ lọc quan trọng

- Environment;
- Product/dependency;
- API version, endpoint và method;
- Account/tenant alias;
- Client egress region và provider region/POP;
- Operation type;
- SDK/client version;
- Time window và source.

Không thêm raw customer IDs hoặc provider secrets làm dashboard labels. Dùng alias/pseudonymous dimensions theo policy.

### 16.3. Hiển thị trạng thái từng nguồn

Ví dụ:

| Nguồn | Trạng thái | Freshness | Ghi chú |
| --- | --- | --- | --- |
| Vendor public status | Operational | Updated 3 phút trước | Scope công khai, không theo account |
| Vendor support case | Investigating | Update 2 phút trước | Đang tra 8 provider references |
| Internal payment SLI | Degraded | 30 giây | Region A, prepaid authorization |
| Internal traces | Elevated latency | 20 giây | Pool wait bình thường, upstream span chậm |
| Payment ledger | Pending/UNKNOWN | 45 giây | 24 operations đang reconciliation |

Các giá trị chỉ minh họa. Bố cục này giúp người xem không nhầm trạng thái vendor với tác động của mình.

## 17. Cảnh báo dựa trên nhiều tín hiệu

Một alert hữu ích kết hợp **impact, technical symptoms, scope và telemetry freshness**.

| Alert | Điều kiện kết hợp khái niệm | Hành động |
| --- | --- | --- |
| User journey degraded | Timely completion giảm trong cửa sổ đủ mẫu | On-call/IC đánh giá severity |
| Vendor incident overlaps | Vendor component incident cùng scope/time window | Mở/đính evidence support case |
| Account-specific issue | Một account/tenant lỗi, cohort khác bình thường | Vendor Liaison kiểm tra quota/account |
| Partial region failure | Một region/POP xấu, nguồn khác khỏe | Network/vendor investigation theo vùng |
| Status feed stale | Source update age/poll failure vượt policy | Báo telemetry owner; không suy Operational |
| Business state risk | UNKNOWN/duplicate/queue age vượt guardrail | Gọi Data/Business Owner |
| False recovery risk | HTTP errors giảm cùng traffic/user completion giảm | Kiểm tra circuit, drop, sample coverage |
| Vendor mitigation unverified | Vendor báo resolved nhưng internal SLI chưa đạt | Giữ incident/monitoring, yêu cầu scope |

### 17.1. Tránh alert storm

Gộp các tín hiệu cùng dependency/incident vào một alert group, dùng suppression có điều kiện và escalation rõ. Nhưng không suppress hard alerts về duplicate/data integrity hoặc mất telemetry critical chỉ vì vendor đã công bố incident.

### 17.2. Alert cần có hành động

Alert nên nói:

- Tín hiệu và metric;
- Scope và time window;
- Sample count/freshness;
- Runbook/action owner;
- Vendor case nếu đã có;
- Câu hỏi cần trả lời.

Alert chỉ nói “vendor status changed” mà không nêu component/scope/impact thường không đủ để trực ca quyết định.

## 18. Theo dõi thay đổi trạng thái qua lifecycle

Một incident vendor thường trải qua các mốc:

~~~mermaid
stateDiagram-v2
    [*] --> NoPublishedIncident
    NoPublishedIncident --> Investigating: Vendor publishes investigation
    Investigating --> Identified: Vendor states finding
    Identified --> Mitigating: Mitigation starts
    Mitigating --> Monitoring: Vendor monitors change
    Monitoring --> Resolved: Vendor closes incident
    Monitoring --> Investigating: Impact returns / new scope
    Resolved --> Investigating: Recurrence / reopened event
~~~

Đây là trạng thái vendor công bố, không phải state machine recovery của consumer. Nội bộ có thể vẫn ở **Investigating** khi vendor đã Resolved, hoặc đang Monitoring khi vendor chưa công bố incident.

### 18.1. Ghi transition, không chỉ snapshot cuối

Mỗi lần trạng thái đổi, lưu:

- Source và component;
- Old/new state;
- Source event time và retrieved time;
- Incident/update ID;
- Scope text;
- Nội dung thay đổi;
- Người ghi nhận;
- Impact nội bộ tại thời điểm đó;
- Quyết định/next action.

Snapshot cuối không đủ để dựng timeline, phân tích độ trễ thông báo hoặc hiểu vì sao đội đã quyết định mitigation.

## 19. Nhịp theo dõi và checkpoint trong incident

Cadence phụ thuộc severity, độ biến động và support tier. Không có một tần suất polling/update phù hợp cho mọi incident.

### 19.1. Hai nhịp khác nhau

- **Telemetry cadence:** scrape/poll/event ingest theo thiết kế monitoring và vendor contract.
- **Human update cadence:** thời điểm IC/Vendor Liaison cập nhật bridge, stakeholder, support case và khách hàng.

Không cần đợi status page thay đổi mới cập nhật nội bộ nếu user impact đang tăng. Ngược lại, không gửi một bản tin khách hàng mỗi lần vendor đổi câu chữ nhỏ mà không có tác động mới.

### 19.2. Mỗi checkpoint cần câu trả lời

1. User impact tăng, giảm hay không đổi?
2. Vendor status/source có mới và đúng scope không?
3. Có request references hoặc finding mới?
4. Internal technical path và business state ra sao?
5. Mitigation nào đang chạy, owner và rủi ro?
6. Có cần escalation/đổi severity?
7. Next checkpoint và người chịu trách nhiệm?

### 19.3. Nếu không có cập nhật mới

Ghi rõ “no material change observed” cùng cửa sổ và nguồn. Nêu điều gì vẫn UNKNOWN và ai đang kiểm tra. Không tự điền ETA hoặc nguyên nhân chỉ để bản tin có nội dung.

## 20. Theo dõi nhiều dependency cùng lúc

Một dịch vụ có thể phụ thuộc cloud, DNS, identity, payment, messaging, database và observability. Cần theo dõi **đồ thị phụ thuộc**, không chỉ một status page.

### 20.1. Dependency matrix

| Dependency | Critical journey | Vendor source | Internal SLI | Shared failure domain | Owner |
| --- | --- | --- | --- | --- | --- |
| Identity | Login/session | Status + support | Login success/latency | DNS, KMS, SSO control plane | IAM |
| Payment | Checkout | Status + merchant portal | Timely payment completion | Egress, DNS, ledger | Payments |
| Messaging | Booking confirmation | Status + delivery API | Delivery/oldest age | Event bus, DNS | Messaging |
| Database | Booking/order | Cloud health + DB metrics | Commit success/latency | Region, network, storage | Data |
| CDN/edge | Web/API access | POP status | RUM/TTFB | DNS, ISP, origin | Edge |
| Observability | Incident response | Monitoring vendor status | Freshness/coverage | SSO, network, collector | SRE |

### 20.2. Shared dependencies

Hai vendor khác nhau có thể dùng chung DNS, cloud region, certificate authority, network egress hoặc identity. Nếu nhiều thành phần cùng suy giảm, hãy kiểm tra **common failure domain** trước khi mở nhiều incident không liên quan. Tuy nhiên, tương quan vẫn cần được kiểm chứng bằng timing và đường đi.

### 20.3. Tránh một health score che mất rủi ro

Nếu một dependency quan trọng bị đỏ nhưng các dependency khác xanh, điểm trung bình có thể vẫn đẹp. Dùng trạng thái theo dependency và journey, nêu rõ **criticality/impact**, không gộp bằng trung bình số học.

## 21. Quy trình theo dõi vendor trong một incident

### 21.1. Khi phát hiện

1. Mở incident nội bộ theo user impact.
2. Xác định dependency, product, endpoint, operation, account, region và environment.
3. Kiểm tra status page/feed và ghi source timestamp/retrieved timestamp.
4. Thu thập internal SLI, phase timings, request references và business state.
5. Phân biệt facts, hypotheses, unknowns; đánh giá telemetry freshness.
6. Chỉ định Vendor Liaison và mở/update case theo support tier.
7. Đặt checkpoint cho IC, vendor và stakeholder.

### 21.2. Trong điều tra

- Theo dõi vendor status transitions và support case updates;
- Theo dõi user SLI/technical path/data state riêng;
- Cập nhật evidence theo version và request references;
- So sánh từng region/account/cohort;
- Kiểm tra maintenance/change notices;
- Escalate khi impact tăng hoặc response target bị trễ;
- Đánh giá mitigation đề xuất theo quyền nội bộ.

### 21.3. Khi vendor báo mitigation

1. Ghi scope và thời điểm vendor áp dụng;
2. Kiểm tra internal technical path;
3. Xác minh business completion và state consistency;
4. Theo dõi backlog, callbacks, queue và pending transactions;
5. Duy trì monitoring trong thời gian ổn định theo SLO/runbook;
6. Cập nhật stakeholder với phạm vi đã xác minh;
7. Chỉ chuyển incident state khi tiêu chí nội bộ đạt.

### 21.4. Khi vendor đóng incident

Ghi vendor incident/case ID và trạng thái cuối, nhưng tiếp tục theo dõi:

- Operation pending/UNKNOWN;
- Webhook/callback và settlement;
- DLQ/backlog/oldest age;
- Tenant/region không có đủ sample;
- Customer support cases;
- Workaround tạm và config cần hoàn tác;
- Follow-up RCA/vendor report.

## 22. Decision matrix khi hai nguồn không đồng thuận

| Vendor status | Internal user SLI | Cách diễn giải | Hành động |
| --- | --- | --- | --- |
| Operational | Healthy | Chưa thấy impact trong scope quan sát | Tiếp tục monitoring theo cadence |
| Operational | Degraded | Account/endpoint/local path/latency/partial issue có thể tồn tại | Mở/duy trì investigation, gửi evidence |
| Degraded | Healthy | Vendor issue có thể nằm ngoài traffic/scope của mình | Đánh giá blast radius, chuẩn bị và theo dõi |
| Degraded | Degraded | Hai nguồn phù hợp nhau ở một mức nào đó | Incident coordination, scope and mitigation |
| Resolved | Degraded | Recovery chưa hoàn tất ở consumer hoặc scope khác | Giữ incident/monitoring, tìm backlog/local issue |
| Stale/Unavailable | Healthy | Thiếu nguồn vendor; internal hiện chưa thấy impact | Ghi UNKNOWN vendor state, tiếp tục internal monitoring |
| Stale/Unavailable | Degraded | Mất status source cùng lúc có impact | Tăng quan sát độc lập, mở support case |
| Maintenance | Degraded | Có thể liên quan nhưng cần đối chiếu window/scope | Xác minh change, request path và impact |

### 22.1. Quy tắc quyết định

- **Không hạ severity chỉ vì vendor xanh.**
- **Không nâng severity toàn vendor chỉ vì một cohort nội bộ đỏ.**
- Không coi thiếu dữ liệu là không có impact.
- Không chờ vendor xác nhận root cause mới bắt đầu mitigation nội bộ.
- Ghi rõ phần nào được xác nhận và phần nào còn chưa rõ.

## 23. Cách công bố trạng thái nội bộ

Một bản cập nhật nội bộ nên cho người đọc thấy **vendor đang nói gì, hệ thống mình đang thấy gì và bước tiếp theo là gì**.

~~~text
DEPENDENCY STATUS UPDATE — INTERNAL
Incident ID: <INC-ID>
As of: <ISO 8601 timestamp + timezone>
Service/journey: <affected journey>

VENDOR VIEW:
- Provider/component: <name>
- Published status: <state>
- Source updated at: <timestamp>
- Retrieved at: <timestamp>
- Scope stated by vendor: <region/component/account if known>
- Support case: <case ID, owner, latest update>

OUR OBSERVATIONS:
- User SLI: <current vs baseline, window, sample count>
- Technical path: <latency/errors/phase>
- Affected scope: <account/tenant/region/operation>
- Data state: <pending/UNKNOWN/duplicate/backlog>
- Telemetry freshness: <last ingest and coverage>

FACTS / UNKNOWNS:
- Confirmed: <facts and source>
- Unknown: <questions and owner>
- Hypotheses: <clearly labeled>

ACTION:
- <internal mitigation and vendor request>
- Owner: <role>
- Next checkpoint: <timestamp + timezone>
~~~

## 24. Thông báo khách hàng khi vendor status và tác động khác nhau

Khách hàng cần biết **dịch vụ họ dùng đang hoạt động ra sao**, không cần suy đoán về nội bộ vendor.

### 24.1. Khi vendor status xanh nhưng một hành trình bị ảnh hưởng

~~~text
Chúng tôi đang ghi nhận sự chậm trễ ở một phần thao tác <chức năng>
đối với <phạm vi đã xác minh>.
Một số yêu cầu có thể chưa hoàn tất trong thời gian dự kiến.
Đội ứng phó đang kiểm tra đường xử lý và trạng thái các yêu cầu đang chờ.
Nếu thao tác của bạn đang ở trạng thái chờ, vui lòng <hướng dẫn tra cứu đã duyệt>
trước khi gửi lại để tránh thao tác trùng.
Chúng tôi sẽ cập nhật vào <thời điểm/kênh>.
~~~

Không nói vendor “không có lỗi” hoặc “đã xác nhận khỏe” nếu khách hàng vẫn chịu impact. Cũng không đổ lỗi vendor khi nguyên nhân chưa được xác minh.

### 24.2. Khi vendor báo incident nhưng nội bộ chưa thấy impact

~~~text
Nhà cung cấp một thành phần mà chúng tôi sử dụng đang thông báo
về sự cố ở <phạm vi vendor đã công bố>.
Hiện tại, chúng tôi chưa quan sát thấy ảnh hưởng tới <hành trình/phạm vi đã kiểm tra>.
Đội vận hành đang theo dõi các luồng liên quan và sẽ cập nhật nếu có thay đổi.
~~~

Nêu “chưa quan sát thấy” và phạm vi đã kiểm tra; không hứa chắc không bị ảnh hưởng về sau.

### 24.3. Khi vendor báo resolved nhưng backlog còn tồn

~~~text
Nhà cung cấp đã thông báo khắc phục thành phần liên quan.
Các thao tác mới đang được kiểm chứng; một số yêu cầu phát sinh trong thời gian trước
vẫn đang được xử lý/đối soát.
Chúng tôi sẽ cập nhật khi trạng thái của các yêu cầu tồn được xác nhận.
~~~

## 25. Theo dõi mitigation và recovery theo từng lớp

### 25.1. Mitigated

Impact đã giảm đủ để người dùng có thể tiếp tục một phần hoặc phần lớn hành trình. Có thể vẫn còn:

- Chế độ degraded/fallback;
- Một số account/region chưa phục hồi;
- Pending transactions;
- Queue/callback backlog;
- Giới hạn quota hoặc latency tail;
- Hạn chế tính năng cần thông báo.

### 25.2. Recovered

Các hành trình quan trọng đạt tiêu chí phục hồi đã định; data integrity, latency, capacity và coverage đủ tin cậy. Nếu còn backlog, cần có định nghĩa riêng về mức ảnh hưởng và owner, không giấu trong chữ “recovered”.

### 25.3. Closed

Incident được đóng khi:

- Severity/impact đã được cập nhật và phê duyệt;
- User-facing state và communications đã xử lý;
- Pending/UNKNOWN/backlog có kết quả hoặc owner/plan rõ;
- Workaround tạm có quyết định cleanup/expiry;
- Vendor case/report được liên kết;
- Timeline, decisions, action items và postmortem được lên lịch;
- Quyền khẩn cấp/alert suppression được thu hồi đúng quy trình.

### 25.4. Recovery checklist

- [ ] Vendor status/source được cập nhật và đúng component/scope.
- [ ] Client/adapter path latency, timeout, 429/5xx ổn định.
- [ ] User SLI đúng hạn cải thiện với sample đại diện.
- [ ] Account/tenant/region/method bị ảnh hưởng đã được kiểm tra.
- [ ] UNKNOWN/pending transactions có kết quả hoặc reconciliation owner.
- [ ] Callback, queue, DLQ, settlement và delivery receipts được kiểm tra.
- [ ] Không có duplicate/data mismatch mới.
- [ ] Telemetry freshness và coverage đủ; missing data không bị coi là zero.
- [ ] Synthetic probes và RUM phù hợp với production scope.
- [ ] Workaround/fallback được review, tắt hoặc giữ với owner/expiry.
- [ ] Khách hàng/stakeholder nhận cập nhật chính xác.
- [ ] Vendor case ID, status, follow-up report và escalation history được lưu.

## 26. Mẫu YAML theo dõi trạng thái dependency

Mẫu dưới đây mô tả một **record giám sát khái niệm**, không phải schema bắt buộc của vendor:

~~~yaml
dependency_status_record:
  version: "example-1.0"
  dependency_id: payment-provider-primary
  service_owner: payments-oncall
  vendor_liaison: vendor-duty

  vendor_source:
    type: status-api
    source_name: provider-status
    product: payment-authorization
    component: authorize-api
    environment: production
    account_alias: "<approved-account-alias>"
    region_scope:
      - region-a
    published_state: OPERATIONAL
    incident_reference: null
    source_updated_at: "2026-12-01T03:07:00Z"
    retrieved_at: "2026-12-01T03:08:12Z"
    retrieval_state: SUCCESS
    freshness_state: FRESH

  internal_observation:
    user_journey: prepaid-checkout
    state: DEGRADED
    timely_valid_completion: "<measured percentage and baseline>"
    p95_p99: "<metric references and window>"
    sample_count: "<count>"
    affected_scope:
      - production
      - region-a
      - prepaid-authorize
    unknown_operations: "<count and age>"
    telemetry_freshness: VERIFIED

  correlation:
    time_window_start: "2026-12-01T03:00:00Z"
    time_window_end: "2026-12-01T03:15:00Z"
    provider_request_map: "<secure evidence reference>"
    internal_trace_map: "<approved evidence reference>"
    clock_source: ntp-synchronized-gateway

  support_case:
    case_id: "<vendor-case-id>"
    priority: "<vendor-priority>"
    state: INVESTIGATING
    support_owner: "<vendor-role/reference>"
    last_update_at: "<timestamp>"
    next_checkpoint_at: "<timestamp>"

  incident:
    incident_id: "<internal-incident-id>"
    severity: "<internal-severity>"
    ic: "<role>"
    next_internal_checkpoint: "<timestamp>"
    facts:
      - "<observed fact with source>"
    hypotheses:
      - "<clearly labeled hypothesis>"
    unknowns:
      - "<question and owner>"

  governance:
    data_classification: "<approved classification>"
    evidence_channel: "<approved secure channel>"
    review_owner: "<role>"
    retention_policy: "<policy reference>"
~~~

Các trạng thái OPERATIONAL/DEGRADED/FRESH là nhãn ví dụ; cần định nghĩa riêng trong hệ thống. Không đặt secret, PII hoặc payload thật trong record chung. Timestamp minh họa không đại diện incident thực.

## 27. Quy tắc tự động hóa status ingestion

Tự động lấy vendor status giúp giảm thao tác thủ công, nhưng parser/poller có thể tạo ra **false green, false red hoặc stale state** nếu thiết kế sai.

### 27.1. Các nguyên tắc

- Lưu nguyên source event/reference theo retention policy;
- Lưu source timestamp và retrieval timestamp riêng;
- Kiểm tra schema/version và unknown enum;
- Xử lý duplicate/out-of-order event;
- Có timeout, retry budget và jitter cho polling;
- Không đổi status thành Operational khi poll thất bại;
- Dùng UNKNOWN/STALE khi feed quá hạn hoặc parser không hiểu payload;
- Ghi source URL/identifier nội bộ theo policy, không để lộ credential;
- Alert riêng cho ingestion pipeline;
- Có cách đối chiếu thủ công khi feed/API hỏng.

### 27.2. Unknown enum

Nếu vendor thêm trạng thái mới, parser không nên mặc định coi là Operational. Ghi **UNRECOGNIZED/UNKNOWN**, giữ raw event được kiểm soát và alert owner cập nhật mapping. Đây là fail-safe cho dữ liệu trạng thái.

### 27.3. Out-of-order updates

Một event Monitoring có thể tới sau Resolved do delay hoặc retry. Dùng vendor event ID/version/updated timestamp theo contract; không để event cũ ghi đè trạng thái mới. Nếu không có ordering guarantee, cần reconciliation bằng fetch latest state.

### 27.4. Status feed là input, không phải action tự động

Vendor status có thể kích hoạt alert hoặc mở incident draft. Không tự động failover, tắt chức năng, thay routing hay gửi thông báo khách hàng chỉ dựa vào một nhãn status, trừ khi đã có policy, kiểm chứng, thẩm quyền và stop conditions được phê duyệt.

## 28. Quy trình runbook theo dõi trạng thái vendor

### 28.1. Khi có vendor incident notice

1. Lưu source, event ID, published time và retrieved time.
2. Xác định component, product, region, account/tenant và environment.
3. Tra dependency map để biết các hành trình nội bộ sử dụng component.
4. Kiểm tra internal SLI, RUM, synthetic, traces, queue và business state.
5. Đánh giá impact và mở/đính kèm incident nếu đạt tiêu chí nội bộ.
6. Chỉ định Vendor Liaison; mở case nếu cần account-specific investigation.
7. Đặt checkpoint, người cập nhật và thông điệp phù hợp.

### 28.2. Khi user impact xảy ra nhưng vendor status xanh

1. Không hạ severity chỉ vì status xanh.
2. Xác minh internal telemetry freshness/sample count.
3. Thu hẹp account, endpoint, operation, region và time window.
4. Kiểm tra local path trước vendor: pool, DNS, TLS, egress, client SDK.
5. Lấy provider references và yêu cầu vendor xác nhận request receipt/process state.
6. Ghi hypothesis/unknown, không quy nguyên nhân sớm.
7. Tiếp tục mitigation nội bộ theo runbook và quyền.

### 28.3. Khi vendor chuyển Resolved

1. Ghi source timestamp và scope resolved.
2. So sánh vendor mitigation window với internal metrics.
3. Kiểm tra user SLI và business outcomes.
4. Kiểm tra pending/UNKNOWN, webhook, queue, DLQ và settlement.
5. Theo dõi đủ cửa sổ ổn định theo SLO.
6. Cập nhật status nội bộ: Monitoring, Recovered hoặc vẫn Degraded tùy evidence.
7. Đóng incident theo policy khi hậu quả tồn có owner/plan rõ.

### 28.4. Khi status feed stale hoặc unavailable

1. Ghi retrieval failure và last known source update.
2. Đánh dấu vendor state UNKNOWN/STALE, không tự chuyển xanh.
3. Kiểm tra status qua kênh khác đã được xác minh nếu cần.
4. Dựa vào internal signals và support case để tiếp tục đánh giá impact.
5. Mở incident cho monitoring pipeline nếu ảnh hưởng response capability.
6. Gán owner sửa ingestion và thời điểm kiểm tra lại.

## 29. Mẫu polling/alert policy

Mẫu YAML sau chỉ minh họa cách mô tả chính sách:

~~~yaml
vendor_status_monitor:
  id: payment-provider-status
  version: "example-1.0"
  owner: reliability-oncall
  source:
    type: vendor-status-api
    component: payment-authorize
    environment: production
    account_alias: "<approved-alias>"

  polling:
    interval: "<contract-approved-interval>"
    timeout: "<bounded-timeout>"
    retry_budget: "<bounded-poll-retries>"
    backoff: exponential
    jitter: full
    respect_rate_limit: true
    use_etag_or_cursor_if_supported: true

  freshness:
    max_source_age: "<policy-threshold>"
    max_retrieval_age: "<policy-threshold>"
    on_stale: UNKNOWN
    on_poll_failure: UNKNOWN
    on_unknown_enum: UNRECOGNIZED

  internal_signals:
    - timely_valid_completion
    - client_p95_p99
    - timeout_429_5xx
    - account_region_scope
    - queue_oldest_age
    - pending_unknown_business_operations
    - telemetry_ingest_freshness

  alert_rules:
    - id: vendor-status-changed
      action: notify_dependency_owner
    - id: user-impact-with-vendor-green
      action: open_internal_investigation
    - id: vendor-feed-stale
      action: alert_monitoring_owner
    - id: business-state-risk
      action: page_data_business_owner

  automation_guardrails:
    status_change_can_open_incident: true
    status_change_can_failover_automatically: false
    status_change_can_close_internal_incident: false
    require_human_review_for_customer_notice: true
~~~

Các giá trị dạng placeholder phải được xác định theo contract, SLO, capacity và policy. Không sao chép nguyên cấu hình minh họa vào production.

## 30. Mẫu bản tin khi chưa đủ dữ liệu

Khi nguồn vendor và nội bộ chưa thống nhất, cần nói rõ điều gì đã biết và chưa biết.

~~~text
STATUS: INVESTIGATING
As of: <timestamp + timezone>

VENDOR SOURCE:
<Provider status currently reports ...>
Source updated at: <timestamp>
Scope stated: <component/region if available>

INTERNAL OBSERVATION:
<We observe ... in journey/account/region>
Measurement window: <start/end>
Sample count: <count>
User impact: <measured impact>

WHAT IS CONFIRMED:
- <fact and source>

WHAT IS NOT YET CONFIRMED:
- <unknown and owner>

CURRENT ACTION:
- <internal mitigation / vendor request>

NEXT UPDATE:
<time + timezone + owner/channel>
~~~

### 30.1. Vì sao bản tin này hữu ích?

Người đọc biết vendor status đang nói gì, tổ chức đang thấy gì, hai nguồn chưa khớp ở đâu và ai đang giải quyết. Không cần gán root cause hoặc ETA khi chưa có dữ liệu.

## 31. Tình huống A — Vendor Operational nhưng một merchant account bị throttling

### 31.1. Bối cảnh

Payment status page báo Operational. Một merchant account của tổ chức bắt đầu nhận 429 và latency tăng; các account test khác vẫn bình thường. Checkout timely completion giảm trong prepaid card flow; COD không bị ảnh hưởng.

### 31.2. Phân tích

- Status page có thể phản ánh service-level health tổng hợp.
- Rate limit có thể áp theo merchant/API key/endpoint.
- Account test không đại diện production merchant.
- 429 phải được phân loại theo response headers, Retry-After và contract.
- Cần so logical operations, attempts và user outcomes.

### 31.3. Hành động

1. Kiểm tra account alias, endpoint, method, API version và quota scope.
2. Lấy request references cho 429 và các request thành công cùng cửa sổ.
3. Yêu cầu vendor xác nhận rate-limit scope, quota và account event.
4. Giảm retry/concurrency theo policy; không đổi key để né limit.
5. Theo dõi timely completion và UNKNOWN transaction.
6. Chỉ kết luận scope sau khi vendor/internal evidence khớp.

## 32. Tình huống B — Vendor báo Major Outage nhưng một số hành trình vẫn hoạt động

### 32.1. Bối cảnh

Vendor công bố Major Outage ở một product component. Hệ thống mình dùng hai API methods; authorize bị ảnh hưởng ở region A, query status vẫn hoạt động và region B chưa có đủ traffic.

### 32.2. Phân tích

Không mô tả “mọi payment đều down”. Cần phân biệt:

- Operation nào bị ảnh hưởng;
- Operation nào còn hoạt động;
- Region nào có sample;
- Query status có thể dùng để reconciliation không;
- Có giao dịch pending cần giữ nguyên trạng thái không;
- Failover sang B có readiness/capacity và data safety không.

### 32.3. Hành động

Giới hạn traffic/operation theo runbook, duy trì status query nếu contract cho phép, theo dõi account/region và pending state. Truyền thông rằng **một phần chức năng thanh toán bị ảnh hưởng** với phạm vi đã xác minh; không hứa toàn bộ flow vẫn bình thường.

## 33. Tình huống C — Vendor Resolved nhưng callback backlog vẫn tồn

### 33.1. Bối cảnh

Provider thông báo incident Resolved. Authorize request mới đã trở lại bình thường, nhưng webhook queue nội bộ còn 3.000 event, oldest age 18 phút. Một số đơn đang pending dù provider có thể đã chấp thuận.

### 33.2. Phân tích

Vendor status nói về component incident theo định nghĩa của họ; callback backlog là trạng thái xử lý còn tồn trong đường dữ liệu của tổ chức. Cần xác minh:

- Provider đã gửi event hay chưa;
- Webhook receiver có nhận và persist không;
- Event ID nào bị duplicate/out-of-order;
- Consumer có retry/DLQ không;
- Ledger/order state đã được cập nhật chưa;
- Có operation UNKNOWN cần query status không.

### 33.3. Hành động

Giữ incident ở Monitoring/Recovery workstream; xử lý backlog theo rate có giới hạn, deduplicate và reconciliation. Không ACK/drop event để làm queue depth giảm. Chỉ đóng khi user/data state được xác minh hoặc phần tồn có owner/plan rõ theo policy.

## 34. Tình huống D — Status feed không cập nhật nhưng service có thể vẫn khỏe

### 34.1. Bối cảnh

Status API trả 401 vì token monitor hết hạn; public page vẫn truy cập được. Dashboard nội bộ chuyển toàn bộ component sang Unknown. Synthetic và user SLI chưa thấy impact.

### 34.2. Hành động

1. Ghi polling failure là vấn đề ingestion/auth của monitor.
2. Không gán provider outage từ 401 status API.
3. Kiểm tra credential rotation và permission theo quy trình secret management.
4. Dùng public status/support source như một nguồn thay thế có giới hạn.
5. Tiếp tục theo dõi internal SLI và synthetic.
6. Khôi phục polling, xác minh freshness và ghi khoảng trống dữ liệu.

Đây có thể là **monitoring incident** ảnh hưởng khả năng quan sát, nhưng không tự động là service outage.

## 35. Tình huống E — Vendor status đỏ ở region chưa có traffic

### 35.1. Bối cảnh

Vendor báo degradation ở region B. Consumer hiện chỉ route traffic production tới region A; region B là standby và chưa có synthetic probe gần đây.

### 35.2. Hành động

- Ghi vendor scope và xác nhận dependency map;
- Đánh giá liệu failover path có dùng component B không;
- Kiểm tra readiness/capacity và probe an toàn nếu được duyệt;
- Không kết luận “không ảnh hưởng” khi chưa thử đường dự phòng;
- Không chuyển traffic sang region đang báo degradation;
- Cập nhật risk/contingency cho IC và owner.

Không có traffic hiện tại chỉ cho biết chưa có user impact quan sát được; không chứng minh standby path an toàn.

## 36. Hậu kiểm chất lượng theo dõi trạng thái

Postmortem cần hỏi:

- Status page/feed có được lấy và ghi timestamp đúng?
- Có nhầm vendor state với internal service health?
- Scope product/account/region/endpoint có chính xác?
- Có freshness/coverage và sample count?
- RUM/synthetic/business telemetry có bổ sung đúng?
- Dashboard có phân biệt zero với missing?
- Có alert cho status feed stale và business impact?
- Có update nào bị hiểu nhầm là RCA hoặc recovery?
- Incident timeline có ghi vendor status transitions và internal impact song song?
- Vendor case, request references và follow-up report có được liên kết?
- Có customer update quá sớm hoặc quá muộn?
- Có hành động nào tự động failover/close incident chỉ từ vendor status?

### 36.1. Action items có thể kiểm chứng

| Action | Owner | Tiêu chí nghiệm thu |
| --- | --- | --- |
| Thêm freshness age cho từng vendor status source | Observability owner | Feed stale chuyển UNKNOWN, không hiện xanh |
| Xây dashboard vendor vs user SLI | SRE/service owner | Tabletop đọc được scope, source time và business impact |
| Thêm cohort segmentation | Product analytics owner | Phát hiện partial region/account issue trong test |
| Tự động nối provider refs với operation/trace | Integration owner | Drill tìm được request sample hai chiều |
| Chuẩn hóa recovery checklist | Incident management owner | Diễn tập vendor Resolved nhưng backlog tồn |
| Rà soát support/status contacts | Vendor manager | Primary/alternate route được xác nhận |

Action item phải có owner, hạn, bằng chứng hoàn thành và retest. Không chỉ ghi “cần xem status page thường xuyên hơn”.

## 37. Checklist nghiệm thu năng lực theo dõi trạng thái vendor

- [ ] Phân biệt vendor component status, support case state, technical path và business/user state.
- [ ] Hiểu giới hạn của public status page, private account status, status API, support update và maintenance notice.
- [ ] Xác định đúng product, component, endpoint/method, API version, account, tenant, region/POP, environment và operation type.
- [ ] Ghi source event time, published/updated time, retrieved time, observed time và timezone.
- [ ] Có freshness age riêng cho vendor feed và internal telemetry.
- [ ] Phân biệt zero errors với no data/missing samples.
- [ ] Báo cáo p50/p95/p99, sample count, aggregation window, cohort và limitations.
- [ ] Không cộng percentiles các hop hoặc lấy trung bình percentile region để suy hành trình.
- [ ] Đo availability, latency, timely completion, correctness, completeness, capacity và freshness.
- [ ] Có RUM, synthetic và business telemetry với scope/giới hạn rõ.
- [ ] Synthetic probe có rate/deadline/budget, không tạo side effect ngoài ý muốn.
- [ ] Nối business operation → attempt → trace/span → provider reference → final business state.
- [ ] Không nhầm trace ID nội bộ với provider request ID hoặc support case ID.
- [ ] Đối chiếu vendor status với account/endpoint/region-specific internal observations.
- [ ] Ghi facts/hypotheses/unknowns riêng; không suy root cause từ status label.
- [ ] Dashboard hiển thị vendor state và internal impact song song, không gộp thành một health score.
- [ ] Alert có scope, sample, freshness, owner, runbook và action cụ thể.
- [ ] Polling/feed tôn trọng rate limit, backoff, event dedup, schema version và out-of-order updates.
- [ ] Status feed lỗi/stale/unknown enum không tự chuyển component sang Operational.
- [ ] Vendor status change không tự động failover hoặc đóng internal incident nếu chưa có policy được duyệt.
- [ ] Incident timeline ghi vendor transitions và internal impact riêng.
- [ ] Có nhịp update/checkpoint và owner cho Vendor Liaison, IC, Technical Lead, Data Owner, Communications.
- [ ] Vendor mitigation được xác minh bằng user SLI, data integrity, callback/queue và coverage.
- [ ] Phân biệt vendor mitigated, consumer recovered, support case resolved và internal incident closed.
- [ ] Handoff có source timestamps, status scope, case ID, evidence, unknowns, next checkpoint và owner.
- [ ] Postmortem có action owner, deadline, evidence và retest; không đổ lỗi cá nhân.

**Ghi nhớ:** Trạng thái vendor cho biết nhà cung cấp đang công bố điều gì về phạm vi họ theo dõi. Trạng thái nội bộ cho biết request path và người dùng của mình đang trải qua điều gì. Hãy giữ hai nguồn cạnh nhau, kiểm tra **scope, timestamp, freshness, sample và business outcome**, rồi nối bằng request references và timeline. Status page xanh không xóa impact đã đo; status page đỏ không tự chứng minh mọi khách hàng đều bị ảnh hưởng. Chỉ xác nhận recovery khi **hành trình hoàn tất đúng hạn, dữ liệu nhất quán, backlog được xử lý hoặc có owner rõ và telemetry đủ tin cậy**.
