# Thông báo trạng thái phục hồi cùng giới hạn còn tồn tại

> **Chương:** Phục hồi dịch vụ  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu.** Một payment provider thông báo đã xử lý xong sự cố. Dashboard API của tổ chức trở lại màu xanh, tỷ lệ timeout giảm và một phần giao dịch mới đã thành công. Đội vận hành gửi thông báo “Dịch vụ đã khôi phục hoàn toàn”. Tuy nhiên, một số merchant vẫn bị giới hạn quota; giao dịch trong thời gian gián đoạn còn ở trạng thái UNKNOWN; queue callback còn backlog; một region đang chạy ở mức concurrency thấp; và telemetry của một nguồn chưa cập nhật. Khách hàng nhận thông báo đã khôi phục nhưng vẫn gặp lỗi hoặc chưa thấy kết quả giao dịch.

Một thông báo phục hồi có trách nhiệm phải trả lời được: **phần nào đã phục hồi, phạm vi nào đã được xác minh, điều gì vẫn bị giới hạn, công việc/dữ liệu nào còn tồn, người dùng cần làm gì và khi nào có cập nhật tiếp theo**. Trạng thái của vendor, màu sắc dashboard hoặc một phép health check đơn lẻ không đủ để tuyên bố toàn bộ hành trình đã bình thường.

Trong DEVOPS_INCIDENT_MANAGEMENT, phục hồi là quá trình xác minh từ kỹ thuật tới kết quả người dùng và dữ liệu. Thông báo cần theo kịp trạng thái thực tế trong suốt các giai đoạn mitigation, partial recovery, monitoring và closeout. Nội dung phải rõ ràng, trung thực, có timestamp, phạm vi và owner; không che giấu giới hạn hoặc hứa ETA chưa được xác nhận.

**Kết quả học tập:** Sau bài này, người học có thể:

1. Phân biệt mitigated, partially recovered, recovered, monitoring và closed.
2. Mô tả phục hồi theo service, region, tenant, operation và cohort.
3. Phân biệt technical recovery, user journey recovery, business/data recovery và backlog recovery.
4. Nêu rõ residual limitations, workaround, degraded mode và rủi ro còn tồn.
5. Dùng recovery gates và evidence để xác nhận trạng thái.
6. Truyền đạt pending/UNKNOWN, duplicate risk, callbacks và backlog.
7. Viết thông báo phù hợp cho kỹ thuật, quản lý, khách hàng và vendor.
8. Nêu hướng dẫn hành động cho người dùng mà không tạo thêm side effects.
9. Quản lý ETA, uncertainty, cadence và event-driven updates.
10. Phân biệt service restored với incident closed.
11. Cập nhật khi scope thay đổi hoặc sự cố tái diễn.
12. Duy trì ownership, decision log, handoff và follow-up sau incident.

## 1. “Đã phục hồi” cần có nghĩa cụ thể

Từ “recovered” thường bị dùng cho nhiều trạng thái khác nhau:

- Vendor đã thông báo component của họ hoạt động;
- Kết nối từ một service đã thành công;
- Request mới đã bắt đầu hoàn tất;
- Một cohort/region đã phục hồi;
- Tất cả user journeys đã trở lại SLO;
- Backlog và giao dịch tồn đã được xử lý;
- Các workaround đã được thu hồi;
- Incident đã được đóng theo policy.

Những trạng thái này không đồng nghĩa. Mỗi thông báo phải nói rõ đang mô tả lớp nào.

### 1.1. Các trạng thái nên phân biệt

| Trạng thái | Ý nghĩa | Điều có thể thông báo |
| --- | --- | --- |
| **Investigating** | Đang xác minh phạm vi/nguyên nhân | Tác động đã biết, điều đang kiểm tra |
| **Mitigated** | Biện pháp đã giảm tác động hoặc ngăn lỗi lan rộng | Phần tác động đã giảm và giới hạn do mitigation tạo ra |
| **Partially recovered** | Một phần service/cohort/operation đã hoạt động lại | Phạm vi đã phục hồi và phần còn suy giảm |
| **Recovered, monitoring** | Recovery gates đã đạt trong scope xác định; đang theo dõi ổn định | Phạm vi đã xác minh, thời gian monitoring và residual limitations |
| **Closed** | Tiêu chí đóng incident theo policy đã đạt | Kết quả cuối, công việc follow-up còn lại và kênh hỗ trợ |

### 1.2. Mitigated không đồng nghĩa recovered

Ví dụ, giảm retry đã làm giảm 5xx nhưng cũng giảm throughput. Đây là mitigation có ích; service vẫn có thể chưa đáp ứng nhu cầu bình thường.

### 1.3. Recovered không đồng nghĩa closed

User journey có thể đã phục hồi trong khi reconciliation, callback, backlog, customer support hoặc postmortem vẫn đang diễn ra. Incident có thể chuyển sang monitoring hoặc closed theo policy, nhưng residual work cần owner và deadline.

### 1.4. “Fully recovered” là một tuyên bố có điều kiện

Chỉ dùng khi scope được xác định, các recovery gates liên quan đều đạt, telemetry đủ tin cậy và các giới hạn quan trọng đã được xử lý hoặc được công bố. Nếu còn một cohort, operation hoặc data path chưa xác minh, hãy nói rõ.

~~~mermaid
flowchart TD
    A["Investigating"] --> B["Mitigated"]
    B --> C["Partially recovered"]
    C --> D{"Recovery gates pass for stated scope?"}
    D -->|"No"| E["Hold safe mode / investigate"]
    E --> C
    D -->|"Yes"| F["Recovered, monitoring"]
    F --> G{"Stable through required window?"}
    G -->|"No"| E
    G -->|"Yes"| H["Close when incident criteria pass"]
    H --> I["Residual work tracked separately"]
~~~

Sơ đồ mô tả một luồng phổ biến. Incident có thể chuyển thẳng từ mitigation sang monitoring nếu gates đã đạt; trạng thái và quyền chuyển phải theo incident policy.

## 2. Phục hồi có nhiều chiều

Một dịch vụ có thể khỏe ở tầng hạ tầng nhưng chưa hoàn tất hành trình người dùng. Dùng các chiều sau để đánh giá:

| Chiều phục hồi | Câu hỏi cần xác minh | Ví dụ evidence |
| --- | --- | --- |
| **Dependency/provider** | Nhà cung cấp đã phục hồi đúng account/region/endpoint chưa? | Vendor status, case update, quota, provider references |
| **Connectivity** | DNS, route, TLS, connection pool có ổn định? | Resolve/connect/handshake metrics |
| **Application** | Service xử lý request mới đúng? | Error rate, latency, saturation, synthetic |
| **User journey** | Người dùng hoàn thành tác vụ đúng hạn? | RUM, timely completion, customer reports |
| **Business/data** | Trạng thái giao dịch/dữ liệu nhất quán? | Ledger, status query, reconciliation |
| **Backlog/work queue** | Công việc tồn có được xử lý theo policy? | Queue age, throughput, DLQ, expiry |
| **Operations** | On-call, alerting, capacity và support đã bình thường? | Alert state, staffing, vendor support |
| **Observability** | Dữ liệu đủ mới và đại diện? | Freshness, coverage, sample count |

### 2.1. Không dùng một health check thay cho toàn bộ recovery

HTTP 200, SELECT 1, circuit closed hoặc vendor status xanh chỉ xác minh một phần. Chọn bằng chứng tương ứng với hành trình và failure mode.

### 2.2. Theo dõi logical operation

Một logical payment/booking operation có thể tạo nhiều attempts. Cập nhật business outcome theo logical operation, không lấy số attempt thành công để tuyên bố tỷ lệ hoàn tất.

### 2.3. Đánh giá theo cohort

Phân đoạn theo region, tenant/merchant, operation type, app/client version hoặc dependency endpoint nếu cần. Một cohort phục hồi không chứng minh mọi cohort đã phục hồi.

## 3. Nêu rõ phạm vi đã phục hồi

Mỗi thông báo phục hồi cần có scope cụ thể:

- Service/component;
- Environment;
- Region/zone/POP;
- Tenant/merchant/account cohort;
- Operation/endpoint;
- Khoảng thời gian đã quan sát;
- Những nhóm chưa được xác minh.

### 3.1. Ví dụ mô tả scope tốt

“Payment authorization mới đã phục hồi cho merchant cohort M1 tại region A trong cửa sổ theo dõi 30 phút. Refund và capture chưa nằm trong phép xác minh này. Merchant cohort M2 vẫn bị giới hạn quota và tiếp tục ở degraded mode.”

### 3.2. Tránh tuyên bố toàn cục từ mẫu nhỏ

Không viết “toàn bộ thanh toán đã bình thường” nếu chỉ thử một merchant, một region hoặc vài synthetic requests.

### 3.3. Nêu phần chưa quan sát

Nếu telemetry region B stale, hãy nói region B chưa đủ dữ liệu xác nhận. Không xem dữ liệu thiếu là bằng chứng không có lỗi.

## 4. Residual limitations là gì?

Residual limitations là các giới hạn còn tồn tại sau khi đã áp dụng mitigation hoặc khôi phục một phần. Chúng có thể ảnh hưởng khả năng phục vụ, trải nghiệm, dữ liệu hoặc vận hành.

### 4.1. Các nhóm giới hạn thường gặp

- **Reduced capacity:** concurrency, QPS hoặc throughput còn bị giới hạn;
- **Partial functionality:** một operation/feature chưa mở lại;
- **Restricted cohort:** một region, tenant hoặc merchant vẫn ở degraded mode;
- **Workaround active:** fallback, routing override hoặc manual processing còn hiệu lực;
- **Backlog pending:** queue/job/callback còn chờ xử lý;
- **Data reconciliation:** operation UNKNOWN hoặc dữ liệu cần đối soát;
- **Vendor dependency:** quota/support/capacity upstream chưa ổn định;
- **Observability gap:** một nguồn telemetry chưa fresh hoặc thiếu coverage;
- **Operational constraint:** cần theo dõi thủ công, on-call bổ sung hoặc change freeze;
- **Customer action:** người dùng cần kiểm tra trạng thái hoặc liên hệ hỗ trợ.

### 4.2. Mỗi giới hạn cần có owner

Ghi rõ:

- Mô tả giới hạn;
- Phạm vi và tác động;
- Workaround đang áp dụng;
- Owner;
- Cách xác minh đã hết giới hạn;
- Next checkpoint/deadline;
- Điều kiện escalation.

Không ghi “còn một vài vấn đề” mà không nêu ai xử lý và điều gì còn bị ảnh hưởng.

### 4.3. Phân biệt limitation với known risk

Limitation mô tả điều kiện hiện tại; risk mô tả điều gì có thể xảy ra nếu điều kiện tiếp tục. Ví dụ: “Concurrency vẫn giới hạn ở mức X” là limitation; “nếu demand tăng, queue age có thể vượt deadline” là risk.

## 5. Recovery gates và bằng chứng

Recovery gates là điều kiện cần đạt trước khi chuyển traffic, mở tính năng, kết thúc degraded mode hoặc tuyên bố phục hồi ở một scope.

### 5.1. Các nhóm gate

1. Provider/dependency readiness;
2. Network/DNS/TLS/auth;
3. Application health và capacity;
4. User/business SLI;
5. Data integrity và operation state;
6. Backlog/queue/callback;
7. Observability freshness/coverage;
8. Operational readiness và rollback.

### 5.2. Evidence cần ghi

- Metric và source;
- Time window/timezone;
- Sample/denominator;
- Scope/cohort;
- Baseline/SLO;
- Expected vs actual;
- Freshness và coverage;
- Owner/approver;
- Decision và checkpoint.

### 5.3. Gate không đạt hoặc chưa đủ dữ liệu

Ghi FAIL, UNKNOWN hoặc INSUFFICIENT DATA theo quy ước của tổ chức. Không đánh dấu PASS chỉ vì không thấy alert.

### 5.4. Không có một cửa sổ monitoring phù hợp cho mọi service

Thời gian theo dõi phải dựa trên traffic cycle, business pattern, queue latency, token/session lifetime và SLO. Nêu căn cứ; không dùng một khoảng cố định cho tất cả incident.

## 6. Trạng thái phục hồi và decision ownership

| Quyết định | Vai trò thường chịu trách nhiệm |
| --- | --- |
| Xác minh technical health | Technical Lead/workstream owner |
| Xác minh user/business outcome | Service Owner/Business Owner |
| Xác minh data integrity/reconciliation | Data/Business Owner |
| Đề xuất kết thúc mitigation | Technical Lead và Service Owner |
| Chấp thuận mở lại traffic/tính năng | Approver theo policy; IC điều phối |
| Chuyển sang monitoring | IC theo recovery gates |
| Đóng incident | IC/role được quy định trong incident policy |
| Công bố customer status | Communications/authorized owner |

IC điều phối và ghi decision; quyền phê duyệt kỹ thuật, dữ liệu, bảo mật hoặc kinh doanh vẫn theo authority matrix của tổ chức.

## 7. Nói rõ service đã phục hồi phần nào

Thông báo cần tránh hai cực: tuyên bố toàn bộ đã bình thường khi chỉ một phần phục hồi, hoặc tiếp tục nói “dịch vụ đang lỗi” dù phần lớn user journey đã hoạt động lại.

### 7.1. Mẫu scope matrix

| Service/operation | Cohort | Trạng thái | Giới hạn còn lại | Owner |
| --- | --- | --- | --- | --- |
| Authorization | Region A / M1 | Recovered, monitoring | Concurrency cap còn hiệu lực | Payments |
| Authorization | Region A / M2 | Degraded | Provider quota đang bị giới hạn | Vendor Liaison |
| Refund | All | Not verified | Chưa nằm trong recovery test | Refund Owner |
| Callback processing | Region A | Recovering | Backlog còn tồn | Messaging |
| Ledger reconciliation | Affected operations | In progress | UNKNOWN cần đối soát | Data Owner |

### 7.2. Nêu phần nào không bị ảnh hưởng nếu đã xác minh

Điều này giúp người dùng và quản lý hiểu chính xác phạm vi. Ví dụ: “Login và browsing không bị ảnh hưởng theo telemetry hiện có.” Chỉ nói khi có bằng chứng.

### 7.3. Không suy diễn phần không được kiểm tra

Nếu refund chưa được kiểm tra, ghi “chưa xác minh” thay vì “refund bình thường” hoặc “refund bị lỗi”.

## 8. Truyền thông về degraded mode và workaround

Degraded mode có thể là trạng thái phục hồi có chủ đích để bảo vệ hệ thống.

### 8.1. Cần công bố điều gì?

- Chức năng nào vẫn dùng được;
- Chức năng nào bị giới hạn/tạm dừng;
- Nhóm người dùng/region bị ảnh hưởng;
- Hạn chế về tốc độ/công suất;
- Workaround và điều kiện sử dụng;
- Tác động phụ có thể xảy ra;
- Khi nào sẽ xem xét gỡ giới hạn;
- Owner và next update.

### 8.2. Phân biệt workaround với permanent fix

Workaround có thể giảm tác động nhưng để lại rủi ro hoặc thao tác thủ công. Không mô tả workaround là bản sửa triệt để. Ghi rõ nó tạm thời hay lâu dài, expiry/review time và cách rollback.

### 8.3. Tránh khuyến nghị người dùng lặp thao tác có side effect

Với payment, booking, order hoặc inventory, không nói “hãy thử lại” khi operation cũ còn UNKNOWN. Hướng dẫn người dùng kiểm tra trạng thái qua kênh được duyệt trước khi gửi lại.

## 9. Backlog, UNKNOWN và data reconciliation

Dịch vụ nhận request mới thành công không đồng nghĩa các operation trong thời gian gián đoạn đã có kết quả cuối.

### 9.1. Những trạng thái cần truyền đạt

- Pending;
- UNKNOWN;
- Accepted but not completed;
- Callback delayed;
- Duplicate/conflicting result;
- Expired;
- Dead-letter/quarantined;
- Reconciliation in progress;
- Final state confirmed.

### 9.2. Nội dung cần nêu

- Loại operation và khoảng thời gian phát sinh;
- Số lượng hoặc phạm vi nếu đã đo;
- Trạng thái đang biết và chưa biết;
- Có cần khách hàng thao tác hay không;
- Ai chịu trách nhiệm đối soát;
- Cách kiểm tra trạng thái;
- Thời điểm cập nhật tiếp.

### 9.3. Không hứa backlog tự hết

Queue depth giảm có thể do message hết hạn, bị drop hoặc chuyển DLQ. Cần kiểm tra delivery outcome, ordering, deduplication, expiry và business result.

### 9.4. Bảo toàn idempotency và evidence

Không xóa pending record, callback hoặc provider reference để làm sạch dashboard. Không replay UNKNOWN bằng idempotency key mới nếu chưa xác minh semantics.

## 10. Capacity và giới hạn của dependency

Provider có thể đã khôi phục nhưng chưa có đủ capacity cho toàn bộ traffic.

### 10.1. Nêu giới hạn đo được

- QPS/admission cap;
- Connection/concurrency cap;
- Retry budget;
- Queue dispatch rate;
- Tenant/account quota;
- Region/endpoint đang bị hạn chế;
- Cache/warm-up đang được kiểm soát.

### 10.2. Nêu tác động người dùng

“Concurrency bị giới hạn” cần được diễn giải: “Một phần yêu cầu có thể phải chờ lâu hơn trong giờ cao điểm; các giao dịch đã nhận vẫn được theo dõi theo trạng thái riêng.”

### 10.3. Khi nào được gỡ giới hạn?

Chỉ gỡ khi provider headroom, internal capacity, user SLI, data integrity và telemetry gates đạt theo recovery plan. Nêu ai phê duyệt và thời điểm review.

## 11. Thông báo về observability còn thiếu

Không thể tuyên bố phục hồi toàn diện nếu một nguồn dữ liệu quan trọng chưa hoạt động hoặc không đủ mẫu.

### 11.1. Cách diễn đạt

“Các chỉ số payment authorization ở region A đã ổn định trong cửa sổ theo dõi. Telemetry của callback processor tại region B vẫn chưa đủ mới để xác nhận backlog đã được xử lý; workstream Messaging đang kiểm tra và sẽ cập nhật lúc 05:00 UTC.”

### 11.2. Nêu rõ confidence

Phân biệt:

- Confirmed by internal telemetry;
- Confirmed by business ledger;
- Vendor-reported;
- Synthetic-only;
- Partially observed;
- Unknown due to stale/missing data.

### 11.3. Không dùng status page làm nguồn duy nhất

Vendor status page là một nguồn. Kết hợp internal metrics, user reports, business outcomes và provider references. Status xanh không xác minh account-specific quota hoặc một endpoint riêng.

## 12. ETA, dự báo và cam kết

### 12.1. Phân biệt các mốc

- **Next update time:** thời điểm dự kiến cập nhật tiếp;
- **Mitigation ETA:** ước tính áp dụng biện pháp giảm tác động;
- **Service recovery estimate:** ước tính khôi phục service;
- **Backlog completion estimate:** ước tính xử lý công việc tồn;
- **Business reconciliation estimate:** ước tính hoàn tất đối soát;
- **Commitment:** cam kết đã được owner có thẩm quyền chấp nhận.

Không gộp tất cả thành “ETA phục hồi”.

### 12.2. Khi chưa có ETA

Viết: “Chưa có ETA đáng tin cậy cho việc xử lý hết backlog. Đội đang xác minh throughput bền vững và sẽ cập nhật tiến độ lúc 06:00 UTC.”

### 12.3. Khi có estimate

Nêu căn cứ, assumptions, confidence, dependency và thời điểm review. Nếu điều kiện thay đổi, cập nhật estimate và giải thích phần thay đổi.

### 12.4. Không hứa thời điểm chỉ vì vendor đưa ra dự báo

Ghi nguồn estimate và phân biệt vendor estimate với internal commitment. Tổ chức cần xác minh internal readiness và business state trước khi cam kết với khách hàng.

## 13. Audience và nội dung thông báo phục hồi

| Audience | Cần biết | Không cần nhận mặc định |
| --- | --- | --- |
| On-call/technical team | Recovery gates, metrics, limits, actions, stop conditions | Bản tóm tắt executive không có evidence |
| Service Owner/management | Scope, customer impact, residual risk, resource/decision | Raw logs, full trace payload |
| Customer Support | Tính năng đã dùng được, hạn chế, hướng dẫn khách | Giả thuyết kỹ thuật chưa xác minh |
| End customer | Chức năng, tác động, việc cần làm, kênh hỗ trợ | Internal vendor debate |
| Vendor | Component/scope, references, required action, checkpoint | Dữ liệu khách hàng ngoài phạm vi được phép |
| Security/Privacy/Legal | Data/security implications, evidence, notification trigger | Bản tin đã lược mất chi tiết cần thiết cho review |

### 13.1. Một nguồn facts, nhiều bản diễn đạt

Giữ cùng status, scope, timestamp và residual limitations. Thay đổi cách giải thích và mức chi tiết theo audience; không thay đổi mức độ chắc chắn.

## 14. Mẫu cập nhật kỹ thuật về phục hồi

~~~text
SERVICE RECOVERY — TECHNICAL UPDATE
Incident ID: <INC-ID>
As of: <timestamp + timezone>
Current phase: <MITIGATING / PARTIAL RECOVERY / MONITORING>
IC: <role>

VERIFIED SCOPE:
- Service/component:
- Region/tenant/operation:
- Observation window:
- SLI / sample / source freshness:

RECOVERY GATES:
- Provider/dependency:
- Network/DNS/TLS:
- Application/capacity:
- User journey:
- Data integrity:
- Backlog/callback:
- Observability:

RESTORED:
- <scope, evidence, time window>

RESIDUAL LIMITATIONS:
- <limit, impact, owner, next checkpoint>

PENDING / UNKNOWN:
- <count/scope/state, reconciliation owner>

DECISIONS / CHANGES:
- <decision ID, approver, stage, rollback>

STOP CONDITIONS:
- <guardrail>

NEXT CHECKPOINT:
- <time + timezone, owner, expected evidence>
~~~

## 15. Mẫu cập nhật cho quản lý

~~~text
SERVICE RECOVERY — MANAGEMENT UPDATE
Incident: <INC-ID>
As of: <timestamp + timezone>
Status: <PARTIALLY RECOVERED / RECOVERED, MONITORING / CLOSED>

SUMMARY:
<What has recovered, where and what remains limited>

CUSTOMER / BUSINESS IMPACT:
- Restored journeys/cohorts:
- Remaining affected journeys/cohorts:
- Pending / UNKNOWN / backlog:

CURRENT LIMITATIONS:
- <degraded feature/capacity/workaround>
- <risk and owner>

RESPONSE:
- <mitigation/recovery step and verified result>

DECISIONS / SUPPORT:
- <decision needed or none>

ETA / NEXT CHECKPOINT:
- <estimate with confidence, or no reliable ETA>
- Next update: <timestamp + timezone>
~~~

## 16. Mẫu thông báo khách hàng

~~~text
CẬP NHẬT DỊCH VỤ — <NGÀY/GIỜ, MÚI GIỜ>

Chức năng <tên chức năng> đã hoạt động trở lại đối với
<phạm vi đã xác minh>. Một số chức năng hoặc nhóm giao dịch
vẫn có thể bị chậm/giới hạn tại <phạm vi còn ảnh hưởng>.

Nếu bạn đã thực hiện <loại thao tác> trong khoảng thời gian
<cửa sổ thời gian>, vui lòng kiểm tra trạng thái qua <kênh chính thức>
trước khi gửi lại thao tác có thể tạo giao dịch.

Chúng tôi vẫn đang xử lý/đối soát <công việc còn tồn nếu có>.
Bạn có thể liên hệ <kênh hỗ trợ> nếu cần trợ giúp.

Chúng tôi sẽ cập nhật tiếp vào <thời điểm dự kiến>.
~~~

Thông báo phải được Communications/authorized owner duyệt. Chỉ đưa hướng dẫn người dùng đã được xác minh, đặc biệt với thao tác có side effect.

## 17. Mẫu FAQ cho Customer Support

~~~text
Q: Dịch vụ đã hoạt động lại chưa?
A: <Phần đã phục hồi + phạm vi + phần còn giới hạn>.

Q: Giao dịch tôi thực hiện trong thời gian gián đoạn có thành công không?
A: <Cách kiểm tra trạng thái chính thức; không suy đoán từ timeout>.

Q: Tôi có nên thử lại không?
A: <Hướng dẫn theo operation state; kiểm tra trước nếu thao tác có thể tạo giao dịch>.

Q: Khi nào backlog/giao dịch pending được xử lý xong?
A: <Estimate nếu có căn cứ; nếu chưa có, nói rõ và nêu next update>.

Q: Tôi cần liên hệ ai?
A: <Support channel và thông tin cần cung cấp an toàn>.
~~~

## 18. Cadence và event-driven updates

### 18.1. Cập nhật theo giai đoạn

| Giai đoạn | Nội dung chính |
| --- | --- |
| Mitigating | Biện pháp đang giữ, tác động còn lại, risk |
| Partial recovery | Scope đã phục hồi, scope còn lỗi, gate chưa đạt |
| Monitoring | Cửa sổ theo dõi, trend, guardrails, regression |
| Backlog recovery | Throughput, oldest age, expiry, UNKNOWN, owner |
| Closeout | Kết quả cuối, residual work, follow-up |

### 18.2. Cập nhật ngay khi có thay đổi quan trọng

- Mở rộng/thu hẹp scope;
- Gỡ/bật lại degraded mode;
- Tăng/giảm traffic hoặc concurrency;
- Recovery gate pass/fail;
- Backlog hoặc UNKNOWN thay đổi đáng kể;
- Provider quota/capacity thay đổi;
- Telemetry trở nên stale;
- Regression hoặc lỗi quay lại;
- ETA/next checkpoint thay đổi;
- Incident chuyển sang monitoring/closed.

### 18.3. Nếu chưa có thay đổi

Gửi update ngắn theo cadence policy: trạng thái giữ nguyên, lý do chưa chuyển giai đoạn, owner đang xử lý và next checkpoint. Không gửi “no update” mà không nêu điều đang chờ.

### 18.4. Ghi as-of time

Mỗi bản tin cần timestamp và timezone. Nếu bản tin được chuyển tiếp, người đọc phải biết nó phản ánh trạng thái tại thời điểm nào.

## 19. Khi nào được thông báo recovered?

Một tuyên bố recovered nên có các điều kiện:

1. Scope được xác định;
2. Critical recovery gates đạt;
3. User journey hoặc service SLI đạt ngưỡng theo policy trong cửa sổ đủ đại diện;
4. Capacity/quota đủ cho tải được mở;
5. Data integrity và stateful operations được xác minh hoặc có residual owner rõ;
6. Backlog/callback có kế hoạch xử lý và không tạo rủi ro không kiểm soát;
7. Telemetry đủ fresh/coverage;
8. Workaround và degraded limits được công bố;
9. Approver/IC xác nhận trạng thái theo authority.

Nếu một gate quan trọng chưa đạt, dùng “partially recovered”, “recovered for [scope]” hoặc “monitoring with limitations” thay vì “fully recovered”.

## 20. Khi nào incident có thể đóng?

Incident closeout có thể khác thời điểm service recovered.

### 20.1. Close criteria

Theo policy của tổ chức, thường cần:

- User/business impact đã hết hoặc residual impact được chấp nhận và owner rõ;
- Recovery gates và monitoring criteria đạt;
- Pending/UNKNOWN/backlog có final state hoặc follow-up được quản lý;
- Customer/stakeholder communications hoàn tất;
- Workaround/temporary changes có expiry/owner;
- Incident record, timeline và decisions đầy đủ;
- Follow-up actions/postmortem được giao;
- IC/authorized role xác nhận close.

### 20.2. Không giữ incident mở chỉ vì mọi action hậu kiểm chưa xong

Có thể đóng operational incident khi tiêu chí đã đạt và chuyển các action còn lại sang problem/follow-up records. Nhưng không được làm mất owner, deadline hoặc residual risk.

### 20.3. Không đóng chỉ vì vendor đóng ticket

Vendor ticket resolved là một sự kiện upstream. Internal user outcome, data state và backlog vẫn phải được xác minh.

## 21. Regression và mở lại incident

Nếu lỗi quay lại sau khi thông báo phục hồi:

1. Ghi thời điểm regression và signal;
2. Xác định scope/cohort và so sánh với incident trước;
3. Kiểm tra thay đổi gần nhất, recovery stage và residual limitations;
4. Reopen/escalate theo incident policy;
5. Phát hành correction/update sớm;
6. Thu hồi tuyên bố recovered nếu không còn đúng;
7. Ghi rõ quyết định và next checkpoint.

Không xóa hoặc âm thầm thay bản tin đã phát hành. Nêu rõ trạng thái cũ và trạng thái mới.

## 22. Handoff và follow-up cho giới hạn còn tồn tại

Mỗi residual item cần:

| Field | Nội dung |
| --- | --- |
| Item ID | ID liên kết incident |
| Limitation | Điều kiện còn tồn |
| Impact/scope | Ai/chức năng nào còn ảnh hưởng |
| Owner | Role/team chịu trách nhiệm |
| Workaround | Biện pháp đang dùng |
| Exit criteria | Điều kiện để gỡ giới hạn |
| Next checkpoint | Thời gian và bằng chứng cần có |
| Escalation | Điều kiện cần nâng cấp xử lý |
| Expiry/review | Thời điểm đánh giá lại workaround |

Handoff phải chỉ rõ ai tiếp tục theo dõi, kênh cập nhật và nơi lưu evidence. Không giao “theo dõi thêm” mà không có owner.

## 23. Ví dụ A — Provider hồi phục nhưng quota còn giới hạn

### 23.1. Tình huống

Provider status chuyển Operational. Synthetic test thành công; merchant M1 vẫn nhận 429 và quota headroom chưa được xác nhận.

### 23.2. Thông báo phù hợp

“Payment authorization đã hoạt động trở lại ở mức giới hạn cho các merchant đã vượt qua recovery checks. Merchant M1 vẫn chịu giới hạn quota từ nhà cung cấp; traffic đang được kiểm soát và đội Payments/Vendor Liaison đang xác minh capacity. Chưa thể tuyên bố toàn bộ merchant đã phục hồi.”

### 23.3. Bài học

Tách vendor global status khỏi account-specific readiness. Nêu rõ cohort và capacity limitation.

## 24. Ví dụ B — API khỏe nhưng giao dịch UNKNOWN còn tồn

### 24.1. Tình huống

API trả 2xx ổn định trong 30 phút. Có 120 logical payment operations trong cửa sổ incident chưa xác định final state.

### 24.2. Thông báo phù hợp

“Yêu cầu thanh toán mới đã hoạt động ổn định trong phạm vi được theo dõi. Một nhóm giao dịch phát sinh từ 01:00–01:20 UTC vẫn đang được đối soát; khách hàng nên kiểm tra trạng thái trên trang giao dịch trước khi gửi lại. Đội Data/Payments chịu trách nhiệm xác minh các trạng thái này.”

### 24.3. Bài học

Service recovery và business reconciliation là hai trạng thái khác nhau. Không hứa giao dịch đã thành công/thất bại trước khi có kết quả.

## 25. Ví dụ C — Queue drain còn backlog

### 25.1. Tình huống

Consumer đã hoạt động lại, queue depth giảm nhưng oldest message age vẫn cao. Một phần message đã hết hạn hoặc vào DLQ.

### 25.2. Thông báo phù hợp

“Xử lý notification mới đã hoạt động trở lại. Một số notification cũ vẫn đang được xử lý/đối soát; các message hết hạn hoặc không xử lý được sẽ theo policy hiện hành. Đội Messaging theo dõi oldest age, delivery receipts và DLQ trước khi kết thúc recovery.”

### 25.3. Bài học

Queue depth giảm không chứng minh delivery hoàn tất. Nêu outcome, expiry và DLQ.

## 26. Ví dụ D — Một region đã phục hồi, region khác vẫn monitoring

### 26.1. Tình huống

Region A đạt SLI; region B có connection pool ổn định nhưng telemetry chưa đủ mới.

### 26.2. Thông báo phù hợp

“Checkout đã phục hồi tại region A theo các chỉ số và user journey được xác minh. Region B vẫn ở trạng thái monitoring vì dữ liệu telemetry chưa đủ mới để xác nhận ổn định; traffic tại region này tiếp tục bị giới hạn.”

### 26.3. Bài học

Không dùng trạng thái region A để đại diện region B. Ghi rõ monitoring limitation.

## 27. Ví dụ E — Workaround đã khôi phục service nhưng giảm chức năng

### 27.1. Tình huống

Fallback cho phép checkout tiếp tục nhưng tạm tắt một phương thức thanh toán và giảm concurrency.

### 27.2. Thông báo phù hợp

“Checkout đã hoạt động lại với các phương thức thanh toán được liệt kê trên trang trạng thái. Phương thức X vẫn tạm dừng và công suất xử lý đang được giới hạn để bảo vệ hệ thống. Đội sẽ đánh giá gỡ giới hạn sau khi provider và capacity gates đạt.”

### 27.3. Bài học

Phải nêu chức năng bị tắt và điều kiện gỡ. Không dùng “đã khôi phục” mà bỏ qua degraded mode.

## 28. Ví dụ F — Telemetry thiếu nên chưa thể xác nhận phục hồi

### 28.1. Tình huống

Metrics application bình thường nhưng business ledger export bị trễ và callback dashboard không cập nhật.

### 28.2. Thông báo phù hợp

“Các chỉ số application đã ổn định, nhưng dữ liệu ledger/callback chưa đủ mới để xác nhận toàn bộ giao dịch và thông báo đã hoàn tất. Incident vẫn ở trạng thái monitoring; Data và Messaging đang khôi phục visibility và đối soát.”

### 28.3. Bài học

Thiếu telemetry là một giới hạn thực sự. Không chuyển UNKNOWN thành healthy.

## 29. Diễn tập truyền thông trạng thái phục hồi

### 29.1. Mục tiêu

Tabletop kiểm tra người học có thể:

1. Phân biệt mitigated/partial recovery/recovered/monitoring/closed;
2. Nêu đúng scope/cohort đã phục hồi;
3. Công bố residual limitations và workaround;
4. Phân biệt service recovery với backlog/data reconciliation;
5. Dùng evidence và recovery gates;
6. Truyền đạt ETA và uncertainty;
7. Hướng dẫn khách hàng tránh duplicate side effects;
8. Cập nhật khi regression hoặc telemetry stale;
9. Giao owner/next checkpoint cho residual work.

### 29.2. Kịch bản tabletop 45 phút

| Mốc | Inject | Kỳ vọng |
| --- | --- | --- |
| 00:00 | Vendor status chuyển Operational | Không tuyên bố service recovered ngay |
| 00:05 | Synthetic test pass ở region A | Nêu scope của probe |
| 00:10 | Merchant M1 vẫn bị 429 | Công bố quota limitation |
| 00:15 | API mới ổn định, 120 payment UNKNOWN | Tách business reconciliation |
| 00:20 | Queue depth giảm nhưng oldest age cao | Kiểm tra delivery/expiry/DLQ |
| 00:25 | Region B telemetry stale | Đánh dấu UNKNOWN, giữ monitoring |
| 00:30 | Quản lý hỏi ETA full recovery | Nêu estimate hoặc chưa có ETA |
| 00:35 | Một cohort lại tăng timeout | Phát hành regression update |
| 00:40 | Ca trực đổi người | Handoff residual owners và next checkpoints |

Các số liệu chỉ phục vụ đào tạo; ngưỡng và thời gian thực tế phải theo SLO/policy.

### 29.3. Tiêu chí PASS

- Status label phản ánh đúng bằng chứng;
- Scope và cohort được nêu rõ;
- Residual limitations có impact và owner;
- Pending/UNKNOWN/backlog không bị bỏ qua;
- Không có ETA không căn cứ;
- Customer guidance không gây duplicate side effects;
- Có as-of time và next update;
- Regression được cập nhật kịp thời;
- Handoff đủ owner, evidence và checkpoint.

## 30. Checklist nghiệm thu thông báo phục hồi

- [ ] Phân biệt mitigated, partially recovered, recovered/monitoring và closed.
- [ ] Nêu rõ service/component/region/tenant/operation/cohort đã phục hồi.
- [ ] Nêu phạm vi chưa được xác minh hoặc vẫn bị ảnh hưởng.
- [ ] Technical recovery được tách khỏi user journey/business recovery.
- [ ] Có evidence, source, time window, sample và freshness cho recovery claims.
- [ ] Recovery gates quan trọng đã đạt hoặc được ghi rõ là UNKNOWN/FAIL.
- [ ] Residual limitations, degraded mode và workaround được công bố.
- [ ] Mỗi residual item có impact, owner, exit criteria và checkpoint.
- [ ] Backlog, UNKNOWN, duplicate, callbacks, DLQ và expiry được xử lý/định owner.
- [ ] Không tuyên bố recovered chỉ từ vendor status, HTTP 200 hoặc health check đơn lẻ.
- [ ] Không hứa backlog tự hết hoặc giao dịch tự hoàn tất khi chưa xác minh.
- [ ] Hướng dẫn khách hàng tránh retry có side effect khi operation còn UNKNOWN.
- [ ] ETA phân biệt mitigation, service recovery, backlog và reconciliation.
- [ ] Estimate có căn cứ, assumptions và confidence; nếu chưa có thì nói rõ.
- [ ] Cadence và event-driven update triggers được xác định.
- [ ] Customer, management, technical và vendor updates nhất quán về facts/scope/time.
- [ ] Có owner soạn/duyệt/phát hành.
- [ ] Regression/correction có dấu vết và cập nhật kịp thời.
- [ ] Handoff residual work có owner, deadline và evidence.
- [ ] Incident closeout tuân policy và không làm mất follow-up.
- [ ] Tabletop đã kiểm tra partial recovery, UNKNOWN, backlog, telemetry gap và regression.

**Ghi nhớ:** Thông báo phục hồi phải mô tả **điều gì đã hoạt động lại, ở phạm vi nào, dựa trên bằng chứng nào và giới hạn nào còn tồn tại**. Tách technical health khỏi user journey, business/data state và backlog. Nêu rõ degraded mode, quota/capacity, UNKNOWN, callbacks, telemetry gap, owner và next checkpoint. Chỉ tuyên bố recovered trong phạm vi đã vượt recovery gates; chỉ tuyên bố closed khi tiêu chí incident closeout đạt. Trung thực về giới hạn và hướng dẫn người dùng đúng cách giúp tránh tạo thêm giao dịch trùng, kỳ vọng sai hoặc một đợt incident mới.
