# Cập nhật mức nghiêm trọng, phạm vi ảnh hưởng và biện pháp đang áp dụng

Trong một incident, tình hình thay đổi liên tục: số người dùng bị ảnh hưởng có thể tăng hoặc giảm, severity có thể được nâng/hạ, một biện pháp giảm thiểu có thể được thử nghiệm nhưng chưa chứng minh hiệu quả, và dữ liệu mới có thể bác bỏ giả thuyết ban đầu. Người nhận cần biết chính xác điều gì đã được xác nhận tại thời điểm cập nhật, phần nào vẫn chưa rõ, đội đang làm gì, biện pháp đó có tác dụng đến đâu và khi nào sẽ có thông tin tiếp theo.

Bài thuộc chương **Truyền thông nội bộ** của module **DEVOPS_INCIDENT_MANAGEMENT**. Bài hướng dẫn cách xây dựng status update có cấu trúc, phản ánh đúng ba trục: **mức nghiêm trọng**, **phạm vi ảnh hưởng** và **biện pháp đang áp dụng**. Nội dung bao gồm phân biệt severity với impact và incident state; đo phạm vi theo service, journey, region, tenant và nhóm người dùng; mô tả tác động kỹ thuật/nghiệp vụ/dữ liệu; báo cáo mitigation cùng evidence; quản lý known facts, unknowns và confidence; đồng bộ thời gian/nguồn dữ liệu; chọn audience, cadence, approval và correction; cùng các mẫu cập nhật và bài tập thực hành.

> **Nguyên tắc:** Mỗi status update là ảnh chụp có thời điểm của những gì đội biết và đang làm. Nêu rõ mức nghiêm trọng hiện tại, phạm vi đã xác minh, biện pháp đã thực hiện/đang thử, kết quả quan sát, rủi ro còn lại, người phụ trách và mốc cập nhật tiếp theo. Không dùng một câu “đang xử lý” để thay cho thông tin có thể hành động.

Các mức severity, ngưỡng, thời gian và số liệu trong bài là ví dụ đào tạo. Chúng không thay thế severity matrix, SLO, policy truyền thông, nghĩa vụ khách hàng/pháp lý hay quyền phê duyệt của tổ chức. Dùng dữ liệu từ incident record, monitoring và owner có thẩm quyền; nếu chưa có bằng chứng, ghi rõ chưa xác minh.

## 1. Ba trục thông tin phải được cập nhật riêng

| Trục | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Severity** | Incident nghiêm trọng đến mức nào theo policy? | SEV2, đang được IC xác nhận |
| **Impact scope** | Ai/cái gì bị ảnh hưởng, ở đâu, trong khoảng nào? | Checkout tại một region, một phần traffic |
| **Mitigation/status** | Đội đang làm gì, kết quả ra sao, bước kế tiếp là gì? | Đã giới hạn traffic; error rate giảm nhưng chưa ổn định |

Ba trục liên quan nhưng không thay thế nhau. Severity cao không tự cho biết bao nhiêu khách hàng bị ảnh hưởng. Impact hẹp không tự chứng minh incident ít nghiêm trọng nếu liên quan payment, safety, security hoặc dữ liệu trọng yếu. Mitigation đã triển khai không đồng nghĩa dịch vụ đã phục hồi.

Mỗi bản cập nhật nên ghi cả ba trục, kể cả khi một trục chưa thay đổi. Nếu severity giữ nguyên, nói rõ “severity không đổi”; nếu scope đang được xác minh, nêu phần đã biết và phần chưa biết; nếu mitigation chưa có kết quả, nói rõ đang thử nghiệm.

## 2. Phân biệt severity, impact, priority và incident state

### 2.1. Severity

Severity là phân loại mức độ nghiêm trọng theo policy, thường xét mức gián đoạn, critical journey, số lượng/phạm vi người dùng, tác động tài chính, dữ liệu, bảo mật, an toàn và khả năng phục hồi. Incident Commander hoặc vai trò được ủy quyền xác nhận severity.

### 2.2. Impact

Impact là mô tả thực tế hoặc ước tính có nhãn về hậu quả: service nào, hành trình nào, region/tenant nào, người dùng nào, thời điểm nào và chức năng nào bị ảnh hưởng. Impact có thể thay đổi khi điều tra có thêm dữ liệu.

### 2.3. Priority

Priority thường giúp sắp xếp công việc hoặc backlog. Nó không thay thế severity. Một task khắc phục có thể được ưu tiên cao dù incident đã resolved; một incident severity cao không có nghĩa mọi task liên quan đều có cùng priority.

### 2.4. Incident state

State mô tả giai đoạn ứng cứu, ví dụ investigating, mitigating, monitoring, resolved hoặc reopened. State không phải thước đo severity. Incident có thể vẫn SEV1 trong giai đoạn monitoring nếu còn rủi ro lớn hoặc xác nhận khôi phục chưa hoàn tất theo policy.

### 2.5. Cách viết để tránh nhầm

| Cách viết dễ gây hiểu nhầm | Cách viết rõ hơn |
|---|---|
| “SEV2 vì có 2 service lỗi” | “SEV2 theo impact lên checkout journey; hiện ghi nhận hai service có triệu chứng” |
| “Đã giảm severity vì traffic ít” | “Scope hiện nhỏ hơn; IC đang đánh giá lại severity theo policy” |
| “Mitigation xong nên incident resolved” | “Mitigation đã triển khai; đang theo dõi SLI và xác minh hành trình trước khi chuyển state” |
| “Priority cao nên đây là SEV1” | “Work item priority là high; severity incident được đánh giá riêng” |

## 3. Xác định phạm vi ảnh hưởng theo nhiều chiều

Một con số tổng không mô tả đủ blast radius. Hãy phân tích ít nhất các chiều sau:

| Chiều | Câu hỏi | Bằng chứng |
|---|---|---|
| **Service/component** | Thành phần nào lỗi hoặc suy giảm? | Service map, alert, logs, traces |
| **User journey** | Người dùng không hoàn thành được hành động nào? | Synthetic test, funnel, support |
| **Region/zone** | Khu vực nào bị ảnh hưởng? | Regional SLI, routing, provider status |
| **Tenant/customer segment** | Nhóm khách hàng nào chịu tác động? | Tenant metrics, entitlement, account signals |
| **Traffic share** | Bao nhiêu request hoặc phiên bị lỗi? | Request denominator, error ratio |
| **Time window** | Từ lúc nào, kéo dài bao lâu? | Source timestamps, timeline |
| **Data domain** | Order, payment, identity, file hay analytics bị ảnh hưởng? | Reconciliation, ledger, audit |
| **Functionality** | Read, write, search, login hay payment? | End-to-end journey tests |

Phạm vi nên được biểu diễn theo từng chiều thay vì chỉ nêu “một phần người dùng”. Ví dụ: “Checkout write bị lỗi ở region A; login và lịch sử đơn vẫn hoạt động; chưa xác định đầy đủ số tenant.”

## 4. Đo phạm vi bằng mẫu số có ý nghĩa

### 4.1. Luôn nêu numerator và denominator

“5.000 request lỗi” chưa cho biết mức ảnh hưởng nếu không biết tổng request. “10% traffic lỗi” cần nêu time window, journey và region. Dùng tỷ lệ cùng số tuyệt đối khi có thể.

Ví dụ:

- 1.200 request checkout thất bại trên 20.000 request trong 10 phút;
- 6% request bị ảnh hưởng trong region A;
- 2 trên 5 region có symptom;
- 34 tenant đã xác minh có lỗi; danh sách tenant còn tiếp tục đối soát.

Không cộng các mẫu số khác nhau hoặc so tỷ lệ giữa các journey có volume khác nhau mà không giải thích.

### 4.2. Phân biệt request với người dùng

Một người dùng có thể tạo nhiều request; retry có thể làm số request lỗi cao hơn số phiên hoặc số người bị ảnh hưởng. Không gọi request count là customer count. Nếu chưa có identity-level aggregation an toàn và hợp lệ, dùng “request/transaction” thay vì “khách hàng”.

### 4.3. Phân biệt affected, degraded và potentially affected

- **Affected:** có bằng chứng hành trình hoặc giao dịch thất bại;
- **Degraded:** hành trình vẫn dùng được nhưng latency/error/feature bị giới hạn;
- **Potentially affected:** nằm trong blast radius có thể liên quan, chưa xác minh;
- **Not observed affected:** trong phạm vi đã kiểm tra chưa thấy tác động, không có nghĩa chắc chắn không bị ảnh hưởng.

Nêu định nghĩa trong status update khi các nhóm dễ bị hiểu lẫn.

## 5. Mô tả tác động kỹ thuật và nghiệp vụ

### 5.1. Tác động kỹ thuật

Có thể gồm availability, latency, error rate, saturation, queue age, replication lag, dependency failure, data mismatch và degraded mode. Chọn metric trực tiếp phản ánh symptom và journey; tránh đưa hàng chục chỉ số không giúp người đọc hiểu tình hình.

### 5.2. Tác động nghiệp vụ

Nêu hành động người dùng không thể hoàn thành, giao dịch chậm hoặc uncertain, đơn hàng bị pending, thanh toán cần đối soát, báo cáo stale hoặc quy trình thủ công đang được sử dụng. Không tự quy đổi thành doanh thu mất đi nếu chưa có phương pháp và nguồn đáng tin cậy.

### 5.3. Tác động dữ liệu

Phân biệt data unavailable, stale, missing, duplicate, inconsistent và unknown. Nếu service hoạt động trở lại nhưng data reconciliation còn mở, status phải nói rõ hai trạng thái. Không dùng health check xanh làm bằng chứng dữ liệu đầy đủ.

### 5.4. Tác động bảo mật/riêng tư

Nếu có khả năng data exposure, unauthorized access hoặc tenant isolation issue, truyền thông theo security/privacy incident policy. Giới hạn nội dung chi tiết theo audience; không đưa indicator nhạy cảm hoặc dữ liệu cá nhân vào kênh rộng.

## 6. Mức độ chắc chắn của thông tin

### 6.1. Phân loại facts

| Nhãn | Ý nghĩa | Cách dùng |
|---|---|---|
| **Confirmed** | Có evidence và owner/source xác nhận | Có thể nêu như sự thật |
| **Observed** | Telemetry ghi nhận, chưa xác định nguyên nhân/độ bao phủ | Mô tả đúng nguồn và thời điểm |
| **Estimated** | Ước tính có phương pháp và khoảng sai số | Nêu rõ là estimate |
| **Suspected** | Giả thuyết đang kiểm tra | Không viết như kết luận |
| **Unknown** | Chưa có đủ dữ liệu | Nêu cách và người đang xác minh |
| **Rejected** | Giả thuyết đã bị evidence bác bỏ | Ghi để tránh lặp lại điều tra |

### 6.2. Confidence không phải severity

Confidence thấp không tự động làm severity cao hơn hoặc thấp hơn. Nhưng uncertainty về data loss, security exposure hoặc blast radius có thể là yếu tố severity theo policy. Nêu điều chưa biết và cách giảm uncertainty.

### 6.3. Câu chữ mẫu

- “Đã xác nhận…” chỉ dùng khi có nguồn và người xác minh;
- “Monitoring ghi nhận…” khi đang báo cáo observation;
- “Ước tính…” khi có phương pháp;
- “Đang kiểm tra giả thuyết…” khi chưa kết luận;
- “Chưa xác định…” khi thiếu bằng chứng;
- “Trong phạm vi đã kiểm tra, chưa ghi nhận…” thay cho “không có ảnh hưởng”.

## 7. Cập nhật severity có giải trình

### 7.1. Khi nào cần đánh giá lại?

Đánh giá lại khi blast radius mở rộng, critical journey bị ảnh hưởng, data/security impact xuất hiện, workaround không còn hiệu quả, service recovery chậm hơn dự kiến, hoặc evidence mới làm thay đổi mức rủi ro.

### 7.2. Nâng severity

Status update cần nêu:

- Severity trước và sau;
- Thời điểm thay đổi;
- Evidence hoặc impact mới;
- Người/role xác nhận;
- Hệ quả đối với response staffing, bridge và cadence;
- Quyết định hoặc nguồn lực cần bổ sung.

Không chỉ đổi nhãn từ SEV2 sang SEV1 mà không giải thích lý do.

### 7.3. Hạ severity

Hạ severity cần bằng chứng rằng impact giảm bền vững, critical journey được xác minh, rủi ro residual được đánh giá và người có thẩm quyền chấp thuận theo policy. Một khoảng ngắn có error rate thấp hoặc một mitigation vừa chạy không đủ để kết luận.

### 7.4. Không viết lại lịch sử

Giữ severity history trong timeline: giá trị, thời điểm, actor, reason và evidence. Status hiện tại có thể nói “hiện SEV2, trước đó SEV1 từ 10:14 đến 10:42 UTC” để người đọc hiểu diễn biến.

## 8. Báo cáo biện pháp đang áp dụng

### 8.1. Mỗi mitigation cần có trạng thái

| Trạng thái | Ý nghĩa |
|---|---|
| **Proposed** | Đang cân nhắc, chưa được duyệt/thực hiện |
| **Approved** | Đã được phép thực hiện |
| **In progress** | Đang triển khai |
| **Applied** | Thao tác đã thực hiện |
| **Validating** | Đang đo kết quả và rủi ro |
| **Effective** | Có evidence cho thấy mục tiêu đạt trong phạm vi xác định |
| **Ineffective** | Không đạt hoặc làm symptom xấu hơn |
| **Rolled back** | Đã hoàn tác |
| **Superseded** | Được thay thế bằng biện pháp khác |

Không dùng “đã áp dụng” thay cho “đã hiệu quả”. Việc chạy xong command hoặc deploy xong chỉ chứng minh thao tác đã thực hiện.

### 8.2. Mô tả mitigation theo cấu trúc

Một mục mitigation nên có:

- **Mục tiêu:** giảm symptom hoặc chặn tác động nào;
- **Phạm vi:** service/region/tenant/journey nào;
- **Thao tác:** điều gì đã hoặc đang được thực hiện;
- **Owner:** ai chịu trách nhiệm;
- **Thời điểm:** bắt đầu/hoàn tất lúc nào;
- **Kết quả:** metric/journey nào thay đổi;
- **Rủi ro:** side effect hoặc giới hạn;
- **Next step:** giữ, mở rộng, rollback hay thử phương án khác.

### 8.3. Phân biệt containment, mitigation, remediation và recovery

- **Containment:** giới hạn blast radius hoặc ngăn tác động lan rộng;
- **Mitigation:** giảm tác động trong khi nguyên nhân có thể chưa được xử lý;
- **Remediation:** sửa nguyên nhân hoặc điểm yếu hệ thống;
- **Recovery:** xác nhận hành trình/dữ liệu trở lại tiêu chí đã định.

Một workaround có thể giúp service hoạt động mà chưa loại bỏ nguyên nhân. Status update nên nói rõ đang ở bước nào.

## 9. Báo cáo kết quả bằng evidence

Không viết “tình hình tốt hơn” nếu có thể nêu số liệu và phạm vi:

- Error rate từ 18% xuống 3% trong 10 phút tại region A;
- Checkout synthetic pass ở canary nhưng chưa mở toàn bộ traffic;
- Queue age giảm từ 22 phút xuống 8 phút, backlog vẫn còn;
- Payment uncertain còn 7 giao dịch cần đối soát;
- Latency p95 trở lại ngưỡng nhưng p99 vẫn cao;
- Support contacts giảm trong cửa sổ quan sát, nhưng dữ liệu đến trễ.

Luôn ghi thời điểm đo, dashboard/query reference, phạm vi, mẫu số và giới hạn sampling. Nếu telemetry bị stale hoặc thiếu coverage, nêu rõ.

## 10. Trạng thái service và data cần báo riêng

Một dịch vụ có thể phục hồi trong khi data recovery tiếp tục. Ví dụ:

| Service state | Data state | Cách diễn đạt |
|---|---|---|
| Degraded | Recovering | Hành trình hoạt động có giới hạn; đối soát dữ liệu đang tiếp tục |
| Restored with guardrails | Partially verified | Service đã mở theo canary; một số domain đã xác minh |
| Stable | Residual reconciliation | SLI ổn định; còn giao dịch/tenant cần xử lý |
| Restored | Verified for defined scope | Service và phạm vi dữ liệu đã đạt tiêu chí xác định |
| Restored | Unknown/accepted risk | Service hoạt động; phần dữ liệu chưa rõ được quản lý riêng |

Không nói “đã khôi phục hoàn toàn” khi data state vẫn unknown hoặc residual chưa có owner/acceptance.

## 11. Xác định audience nội bộ

Các nhóm nội bộ cần mức chi tiết khác nhau:

| Audience | Cần biết | Tránh |
|---|---|---|
| Responders | Metrics, hypothesis, actions, owner, evidence, next decision | Status chung chung |
| Incident leadership | Severity, impact, business risk, resource/decision needs | Log thô và chi tiết không cần thiết |
| Service/business owner | Journey, tenant/region scope, workaround, residual risk | Suy đoán chưa được xác nhận |
| Support/customer operations | Người dùng gặp gì, hướng dẫn đã duyệt, escalation path | Internal speculation |
| Security/privacy/legal | Data exposure, access scope, evidence preservation, notification trigger | Chi tiết lan truyền sai audience |
| Executives | Business impact, status, mitigation, risk, decision requested | Technical dump |

Cùng một fact có thể được diễn đạt khác nhau nhưng không được thay đổi ý nghĩa. Ví dụ responders cần error rate và trace; leadership cần số journey bị ảnh hưởng và quyết định cần hỗ trợ.

## 12. Cấu trúc status update ngắn, dễ quét

Một status update nội bộ thường nên có các phần theo thứ tự:

1. **Header:** incident ID, severity, state, timestamp/timezone;
2. **Impact:** confirmed scope, estimate và unknown;
3. **Mitigation:** applied/in progress/validating và outcome;
4. **Risk:** residual impact, data/security concern, workaround limit;
5. **Next actions:** action, owner, due/next checkpoint;
6. **Next update:** thời điểm dự kiến và kênh.

Đặt thay đổi mới nhất ở đầu. Nếu người đọc cần timeline đầy đủ, liên kết incident record thay vì chép toàn bộ lịch sử vào mỗi lần update.

## 13. Mẫu status update nội bộ

```text
[10:45 UTC] INC-2026-042 | SEV2 | MITIGATING

Severity:
- Current: SEV2, unchanged since 10:32 UTC.
- IC review: no severity change at this update.

Impact:
- Confirmed: checkout requests in ap-southeast are degraded.
- Observed: 1,200 failures from 20,000 requests in the last 10 minutes.
- Not yet confirmed: exact affected tenant and customer count.
- Login and order history remain available in the tested scope.

Mitigation:
- Applied: traffic limited to the stable pool at 10:38 UTC.
- Validating: canary synthetic checkout and p95/p99 latency.
- Outcome: error ratio decreased from 18% to 3%; stability window is still running.

Risks / unknowns:
- Seven payment intents remain uncertain and are being reconciled.
- The latest deployment is a hypothesis, not a confirmed cause.

Next actions:
- Service lead: complete canary validation.
- Payments owner: reconcile uncertain intents.
- IC: reassess severity and scope at 11:00 UTC.

Next update: 11:00 UTC in the incident channel.
```

Số liệu và mốc thời gian trong mẫu là giả lập. Trong incident thật, thay bằng evidence reference và nguồn đã xác minh.

## 14. Mẫu leadership update

```text
INC-2026-042 | SEV2 | 10:45 UTC

Business impact:
Checkout is degraded for a subset of traffic in one region. Other tested journeys remain available. The exact affected customer count is still being confirmed.

Response:
The team has limited traffic to a stable pool. Error ratio has decreased, and canary validation is ongoing.

Residual risk:
Seven payment intents remain under reconciliation. No conclusion about final payment outcomes has been made.

Decision needed:
No additional executive decision is requested at this time.

Next update: 11:00 UTC.
```

Leadership update nên nêu rõ khi cần quyết định, nguồn lực hoặc chấp nhận rủi ro. Nếu không cần hỗ trợ, nói rõ để tránh tạo cảm giác đang chờ phê duyệt.

## 15. Mẫu update cho support/customer operations

```text
[10:45 UTC] Checkout service update

Some checkout attempts in one region may fail or take longer than usual. Login and order history are currently available.

If a payment attempt timed out, please check its transaction status using the approved support procedure before asking the customer to retry.

The response team is applying a traffic mitigation and validating payment outcomes. The next internal update is scheduled for 11:00 UTC.
```

Support-facing text cần hướng dẫn thao tác an toàn đã được duyệt. Không yêu cầu khách hàng retry payment, submit form hoặc thực hiện thao tác có side effect khi trạng thái giao dịch chưa rõ.

## 16. Cadence và event-driven update

### 16.1. Cadence theo severity và audience

Tổ chức nên định nghĩa cadence riêng theo severity, loại incident và audience. Ví dụ minh họa: incident nghiêm trọng có nhịp cập nhật ngắn hơn incident giới hạn; leadership có thể nhận summary theo mốc; support/customer notice theo trigger đã duyệt.

Không đặt một chu kỳ chung cho mọi incident. Cân nhắc tốc độ thay đổi, độ chắc chắn của telemetry, mức ảnh hưởng và khả năng tạo thông tin có ích.

### 16.2. Trigger cập nhật ngay

Tạo update khi:

- Severity tăng/giảm;
- Blast radius mở rộng/thu hẹp đáng kể;
- Critical journey mất hoặc phục hồi;
- Mitigation được áp dụng, thất bại hoặc rollback;
- Data/security impact được xác nhận;
- Residual risk hoặc workaround thay đổi;
- Leadership decision/resource cần thiết;
- Incident chuyển monitoring, resolved hoặc reopened.

### 16.3. Khi chưa có thay đổi

Nếu đến mốc update nhưng chưa có thay đổi quan trọng, vẫn xác nhận trạng thái, phần đang kiểm tra, owner và thời điểm tiếp theo. Tránh gửi lại nguyên văn bản cũ; nói rõ điều gì đã được xác minh thêm.

## 17. Approval, corrections và version history

### 17.1. Quyền phê duyệt

Incident Commander xác nhận severity/state theo quyền được giao. Technical/service/data owner xác nhận evidence thuộc phạm vi của họ. Communications, support, legal, security hoặc business approver duyệt nội dung theo audience và policy.

Không phải mọi internal responder update đều cần approval cấp cao; không phải mọi external statement đều được tự động publish.

### 17.2. Sửa sai phải minh bạch

Nếu status update trước đó sai số liệu, scope hoặc mitigation status:

1. Phát correction rõ ràng;
2. Nêu phần thông tin cũ cần thay thế;
3. Cung cấp giá trị đã xác minh và nguồn;
4. Ghi thời điểm, người xác nhận và ảnh hưởng đến quyết định trước đó;
5. Cập nhật incident record/timeline.

Không sửa âm thầm bản đã gửi nếu người nhận có thể đã dựa vào nội dung cũ.

### 17.3. Versioning

Mỗi update nên có sequence/version, as-of time, author/automation identity, audience, approval state và reference tới facts snapshot. Giữ lịch sử để postmortem có thể dựng lại đội đã biết gì ở từng thời điểm.

## 18. Ngôn ngữ và cách trình bày

- Viết câu ngắn, dùng động từ cụ thể;
- Đưa impact và trạng thái lên đầu;
- Dùng con số có đơn vị, mẫu số và time window;
- Phân biệt confirmed, estimated, suspected và unknown;
- Dùng UTC hoặc timezone ghi rõ;
- Tránh “đã xử lý xong” khi chỉ mới áp dụng workaround;
- Tránh “không có ảnh hưởng” nếu coverage chưa đủ;
- Tránh blame, suy đoán nguyên nhân hoặc hứa thời gian phục hồi không có căn cứ;
- Giải thích acronym khi audience không chuyên;
- Liên kết dashboard/runbook/evidence thay vì chép log nhạy cảm vào chat.

## 19. Những lỗi truyền thông thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ báo severity, không báo impact | Người đọc không hiểu ai bị ảnh hưởng | Thêm service/journey/region/tenant và time window |
| Chỉ báo impact, không báo uncertainty | Estimate bị hiểu thành fact | Gắn nhãn confirmed/estimated/unknown |
| Báo mitigation như đã recovery | Tạo kỳ vọng sai và đóng incident sớm | Tách applied, validating và effective |
| Dùng số request làm số customer | Phóng đại/đánh giá sai impact | Nêu đúng đơn vị và mẫu số |
| Không cập nhật khi severity đổi | Leadership và responders dùng hai mức khác nhau | Ghi severity history và actor |
| Dùng dashboard stale | Báo recovery giả | Nêu last sample và telemetry freshness |
| Chỉ gửi raw technical detail | Audience không biết cần làm gì | Chuyển thành impact, risk, decision và next step |
| Không có next update time | Người nhận liên tục hỏi trạng thái | Nêu mốc cập nhật kế tiếp |
| Sửa status cũ âm thầm | Mất audit và niềm tin | Gửi correction có version |
| Không nêu owner | Không ai chịu trách nhiệm xác minh | Gắn role/team và checkpoint |

## 20. Quản lý thông tin liên phòng ban

### 20.1. Một nguồn sự thật

Incident record là nguồn có thẩm quyền cho severity history, state, timeline và decision log. Dashboard/telemetry là nguồn cho metrics; business/data owner xác nhận nghiệp vụ; work management system giữ remediation progress. Status update tổng hợp các nguồn nhưng không thay thế chúng.

### 20.2. Handoff giữa ca trực

Khi đổi ca, tóm tắt:

- Severity/state và lý do;
- Impact đã xác minh và phần chưa biết;
- Mitigation đang chạy, kết quả và stop conditions;
- Quyết định đã được phê duyệt;
- Action, owner, deadline;
- Next update due;
- Evidence links và dashboard freshness;
- Điều kiện escalation/reopen.

Người nhận bàn giao cần xác nhận ownership. Không chỉ gửi link channel và coi như đã bàn giao.

### 20.3. Khi thông tin các nhóm khác nhau

Nếu dashboard, support và business owner đưa số liệu khác nhau, ghi rõ nguồn, time window, phương pháp và mức tin cậy. Chỉ hợp nhất khi cùng định nghĩa. Escalate data discrepancy có ảnh hưởng quyết định; không lấy số lớn nhất hoặc mới nhất một cách máy móc.

## 21. Mã giả tạo status update có kiểm soát

```text
incident = load_authoritative_incident(incident_id)

severity = read_confirmed_severity_and_history(incident)
impact = collect_scoped_impact_by_service_region_journey(incident)
mitigation = collect_actions_and_validation_results(incident)

facts = attach_source_timestamp_and_confidence(
    severity,
    impact,
    mitigation
)

unknowns = identify_unverified_scope_and_outcomes(facts)
audience = resolve_audience_policy(incident.classification)

draft = render_status_template(
    incident,
    facts,
    unknowns,
    audience
)

validate_no_unsupported_claims(draft)
validate_redaction_and_audience(draft)
validate_next_update_and_owners(draft)

if audience.requires_approval:
    save_as_pending_approval(draft)
else:
    publish_under_authorized_role(draft)

append_update_version_and_evidence_reference(incident, draft)
```

Mã giả mô tả logic, không phải code production. Cần timeout, retry, idempotency, approval enforcement, audit và xử lý khi nguồn facts unavailable.

## 22. Metrics đánh giá chất lượng status communication

| Metric | Ý nghĩa | Cách diễn giải |
|---|---|---|
| **Update timeliness** | Tỷ lệ cập nhật đúng cadence | Phân biệt update hữu ích và spam |
| **Impact coverage** | Tỷ lệ update có scope theo chiều bắt buộc | Theo service tier/journey |
| **Evidence traceability** | Tỷ lệ facts có source/time/reference | Không tính link chung không đúng scope |
| **Severity change latency** | Thời gian phản ánh severity change đã được xác nhận | Đo từ decision tới thông báo |
| **Mitigation outcome coverage** | Tỷ lệ mitigation có status và kết quả | Phân biệt applied/effective |
| **Unknown ownership coverage** | Tỷ lệ unknown có owner và next checkpoint | Giảm khoảng trống điều tra |
| **Correction rate** | Tỷ lệ update cần sửa do sai facts | Phân loại nguyên nhân |
| **Audience appropriateness** | Tỷ lệ thông tin đúng audience/classification | Theo dõi oversharing |
| **Next-update adherence** | Tỷ lệ đạt next update due | Không khuyến khích hứa thời gian không thực tế |
| **Reader actionability** | Người nhận có hiểu decision/action cần thiết | Thu thập phản hồi sau incident |

Không tối ưu bằng cách gửi nhiều update hơn. Mục tiêu là thông tin đúng, kịp thời, phù hợp audience và giúp người nhận hành động.

## 23. Tám tình huống luyện tập

### Tình huống A — Severity giữ nguyên nhưng impact mở rộng

**Quan sát:** SEV2 chưa đổi, nhưng thêm một region có checkout degradation.

**Cập nhật:** Giữ severity hiện tại cho tới khi IC đánh giá; nêu region mới, traffic share, thời điểm và owner xác minh. Không tự suy diễn severity từ số region.

### Tình huống B — Severity được nâng

**Quan sát:** Payment intent uncertain tăng và có nguy cơ duplicate capture.

**Cập nhật:** Ghi severity trước/sau, evidence, IC approver, tác động tài chính/dữ liệu, role được gọi bổ sung và cadence mới.

### Tình huống C — Mitigation đã apply nhưng chưa effective

**Quan sát:** Traffic đã chuyển sang stable pool; error ratio giảm nhưng synthetic journey vẫn fail.

**Cập nhật:** Trạng thái mitigation là validating; nêu metric cải thiện và journey chưa đạt; không nói service recovered.

### Tình huống D — Số request lỗi bị hiểu thành số khách hàng

**Quan sát:** Dashboard có 8.000 failed requests, leadership draft ghi 8.000 khách hàng.

**Cập nhật:** Sửa correction, nêu request count và mẫu số; customer count vẫn unknown tới khi có aggregation hợp lệ.

### Tình huống E — Data recovery chưa hoàn tất

**Quan sát:** API xanh, nhưng 12 payment transaction cần reconciliation.

**Cập nhật:** Tách service state và data state; nêu transaction count, owner, next checkpoint và hướng dẫn support đã duyệt.

### Tình huống F — Dashboard không cập nhật

**Quan sát:** Error graph phẳng nhưng last sample đã cũ.

**Cập nhật:** Đánh dấu telemetry stale, dùng nguồn khác để xác minh; không dùng graph phẳng làm bằng chứng recovery.

### Tình huống G — Giả thuyết deployment bị bác bỏ

**Quan sát:** Rollout gần thời điểm incident nhưng trace cho thấy dependency DNS mới là symptom path.

**Cập nhật:** Ghi deployment hypothesis là rejected với evidence; tiếp tục kiểm tra dependency; không quy lỗi cho team release.

### Tình huống H — Đến cadence nhưng chưa có thay đổi

**Quan sát:** 15 phút trôi qua, mitigation vẫn đang chạy và chưa có kết quả mới.

**Cập nhật:** Nêu trạng thái hiện tại, điều gì đang được xác minh, owner, lý do chưa có kết quả và next update time. Không tái sử dụng nội dung cũ mà không cập nhật as-of time.

## 24. Diễn tập và postmortem

### 24.1. Sáu bài tabletop

**Bài tập A — Scope mở rộng theo region.** Nhóm cập nhật impact dimensions và quyết định có cần severity review.

**Bài tập B — Mitigation không hiệu quả.** Nhóm phân biệt applied với effective, nêu stop condition và phương án tiếp theo.

**Bài tập C — Unknown payment outcome.** Nhóm báo cáo data risk, owner và hướng dẫn an toàn cho support.

**Bài tập D — Severity downgrade.** Nhóm xác định evidence, stability window, approver và cách giữ severity history.

**Bài tập E — Leadership và responders cần mức chi tiết khác nhau.** Nhóm viết hai update từ cùng facts mà không làm thay đổi ý nghĩa.

**Bài tập F — Dashboard stale.** Nhóm sửa status, nêu telemetry gap và chọn evidence thay thế.

### 24.2. Câu hỏi postmortem

- Severity có được xác nhận theo policy và có history không?
- Impact có numerator/denominator, time window và scope dimensions?
- Request, transaction, session và customer có bị nhầm?
- Known facts, estimates, hypotheses và unknowns có được phân biệt?
- Mitigation có trạng thái applied/validating/effective và evidence?
- Service recovery có bị nhầm với data recovery?
- Status update có next action, owner và next update time?
- Audience và approval có phù hợp classification?
- Correction có minh bạch và giữ version?
- Dashboard freshness và telemetry gaps có được công bố?
- Handoff có người nhận xác nhận?
- Có metric về update quality, traceability và actionability?

Hành động cải tiến nên có owner, deadline và tiêu chí nghiệm thu: severity communication policy, impact taxonomy, metric definitions, status templates, source-of-truth mapping, mitigation state model, approval workflow, correction process và tabletop định kỳ. Tập trung cải thiện hệ thống truyền thông và dữ liệu, không quy lỗi cho cá nhân.

## 25. Checklist cho mỗi status update

- [ ] Có incident ID, severity, state và as-of timestamp/timezone.
- [ ] Severity hiện tại được xác nhận; thay đổi có reason, actor và evidence.
- [ ] Impact nêu service, journey, region, tenant/segment và time window phù hợp.
- [ ] Số liệu có numerator/denominator, đơn vị và nguồn.
- [ ] Phân biệt request, transaction, session và customer.
- [ ] Confirmed, observed, estimated, suspected và unknown được gắn nhãn.
- [ ] Unknown có owner và checkpoint.
- [ ] Mitigation nêu mục tiêu, phạm vi, owner và trạng thái.
- [ ] Applied được phân biệt với validating và effective.
- [ ] Kết quả có metric/journey evidence và freshness.
- [ ] Service state và data state được báo riêng khi cần.
- [ ] Residual risk, workaround limit và stop condition được nêu.
- [ ] Next action có owner và due/checkpoint.
- [ ] Next update time được ghi.
- [ ] Audience/classification và approval phù hợp.
- [ ] Không có claim recovery/root cause/customer impact chưa được xác minh.
- [ ] Dashboard/evidence links đúng scope và quyền truy cập.
- [ ] Correction được gửi khi thông tin cũ sai hoặc thay đổi trọng yếu.
- [ ] Timeline và severity history được lưu trong incident record.
- [ ] Handoff có người nhận và ownership rõ.

**Ghi nhớ:** Một status update tốt trả lời ba câu hỏi theo cùng một mốc thời gian: **incident nghiêm trọng đến đâu, phạm vi nào đã bị ảnh hưởng và đội đang áp dụng biện pháp gì với kết quả ra sao**. Hãy nêu bằng chứng, phân biệt fact với unknown, gắn owner và bước tiếp theo, rồi điều chỉnh mức chi tiết theo audience. Truyền thông chính xác giúp tổ chức phối hợp và ra quyết định mà không phóng đại, che giấu hoặc biến giả thuyết thành sự thật.
