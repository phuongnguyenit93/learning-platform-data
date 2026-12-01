# Thu thập thông tin tối thiểu trước khi chuyển cấp

Khi có cảnh báo hoặc người dùng báo dịch vụ gặp vấn đề, đội tiếp nhận thường phải chuyển thông tin cho on-call, technical lead hoặc Incident Commander (IC) trong thời gian ngắn. Một cuộc gọi chỉ nói “API đang lỗi” khiến người nhận phải hỏi lại từ đầu; một bản bàn giao dài nhưng không có thời điểm, phạm vi, impact hay bằng chứng cũng không giúp quyết định nhanh hơn. Ngược lại, nếu đội trực cố thu thập mọi chi tiết trước khi chuyển cấp, incident nghiêm trọng có thể tiếp tục gây hại trong lúc mọi người điền biểu mẫu.

**Thu thập thông tin tối thiểu trước khi chuyển cấp** là kỹ năng tạo một gói thông tin ngắn, đáng tin và có thể hành động được để người có trách nhiệm tiếp theo hiểu chuyện gì đang xảy ra, ai hoặc điều gì bị ảnh hưởng, mức độ khẩn cấp ra sao, bằng chứng nằm ở đâu và bước tiếp theo cần ai thực hiện. Mục tiêu là giảm vòng hỏi lại, giữ nguyên ngữ cảnh và chuyển quyền điều phối đúng lúc.

Thông tin tối thiểu không có nghĩa là thông tin hoàn hảo. Nó là **tập dữ kiện đủ để quyết định và tiếp tục điều tra**, có phân biệt facts, estimates, hypotheses và unknowns. Với dấu hiệu nghiêm trọng như mất an toàn, rò rỉ dữ liệu, giao dịch sai, dịch vụ cốt lõi ngừng hoạt động hoặc impact đang lan rộng, hãy chuyển cấp ngay theo policy và bổ sung dữ liệu song song.

Bài học thuộc chương **Tiếp nhận và đánh giá** của module `DEVOPS_INCIDENT_MANAGEMENT`. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Bài học này tập trung vào **minimum viable incident handoff trong intake/triage**, không thay thế chính sách SEV, quy trình Security/Privacy hay quyền quyết định của IC.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định bộ thông tin cốt lõi cần có khi chuyển một tín hiệu thành incident/escalation.
2. Thu thập service, môi trường, triệu chứng, user journey, onset, scope, impact và trạng thái hiện tại.
3. Ghi bằng chứng có nguồn, thời gian, query/link và giới hạn quan sát.
4. Phân biệt facts, estimates, hypotheses và unknowns; không biến suy đoán thành kết luận.
5. Nêu hành động đã thực hiện, kết quả, rủi ro và thao tác đang diễn ra.
6. Xác định owner, người liên hệ, mức hỗ trợ cần thiết và thời điểm cập nhật tiếp.
7. Chuyển cấp sớm khi có trigger nghiêm trọng, ngay cả khi dữ liệu chưa đầy đủ.
8. Thực hiện handoff có xác nhận, read-back và ownership rõ ràng.
9. Ghi nhận dữ liệu an toàn, tránh đưa secret hoặc thông tin nhạy cảm vào kênh không phù hợp.

## 1. Vì sao cần một gói thông tin tối thiểu?

Một incident thường đi qua nhiều người và nhiều đội: người phát hiện, service on-call, người triage, IC, technical lead, business owner, Support và các chuyên gia dependency. Mỗi lần chuyển giao có nguy cơ:

- Mất mốc thời gian hoặc nhầm detection time với impact onset.
- Nhầm request attempts với số người dùng/giao dịch.
- Không biết impact đang diễn ra hay đã giảm.
- Bỏ sót giao dịch pending, data integrity hoặc security risk.
- Lặp lại query hoặc thao tác đã thực hiện.
- Một hành động đang chạy bị người khác thay đổi hoặc hủy.
- Không có người chịu trách nhiệm cập nhật tiếp.
- Người nhận tưởng giả thuyết là nguyên nhân đã xác minh.

Gói handoff tốt giúp người nhận trả lời nhanh:

1. **What happened?** Triệu chứng và hành trình nào bị ảnh hưởng?
2. **Who/what is affected?** Scope, impact và độ nghiêm trọng?
3. **Since when?** Onset/detection và trạng thái hiện tại?
4. **What evidence supports it?** Nguồn, số liệu, link và giới hạn?
5. **What has been done?** Hành động, kết quả và rủi ro?
6. **What is needed next?** Quyết định, owner, escalation và next update?

Không cần mọi câu trả lời đều hoàn chỉnh. Cần ghi rõ câu nào chưa biết và ai đang xác minh.

## 2. Minimum viable handoff: bộ trường cốt lõi

Một handoff ban đầu thường cần các nhóm thông tin sau:

| Nhóm | Thông tin tối thiểu | Vì sao cần |
|---|---|---|
| Identity | Incident/reference ID nếu có; service/system; environment | Xác định đúng đối tượng và record |
| Signal | Alert/customer/operator report; triệu chứng cụ thể | Biết điều gì kích hoạt việc chuyển cấp |
| User/business impact | Journey, kết quả người dùng, hậu quả nghiệp vụ | Đánh giá ưu tiên theo impact |
| Time | First observed, onset estimate/interval, detected at, as-of | Dựng timeline và độ mới của thông tin |
| Scope | Region, tenant/cohort, client, operation hoặc nhóm chưa rõ | Xác định blast radius |
| Magnitude | Numerator/denominator/unit/window nếu có | Tránh con số không có ngữ nghĩa |
| State | Ongoing/degraded/intermittent/mitigated/monitoring/unknown | Biết tác động hiện tại |
| Evidence | Dashboard/query/log/trace/case ID và nguồn | Người nhận có thể kiểm chứng |
| Actions | Việc đã làm, người làm, thời gian, kết quả | Tránh lặp hoặc xung đột thao tác |
| Risks | Data/payment/security/privacy/safety/deadline | Kích hoạt đúng chuyên gia |
| Ownership | Reporter, current owner, requested role/decision | Không để incident vô chủ |
| Next update | Mốc cập nhật hoặc trigger; người chịu trách nhiệm | Duy trì nhịp điều phối |

### 2.1. Thông tin bắt buộc và thông tin bổ sung

Không phải mọi trường đều có thể biết ngay. Hãy phân loại:

**Cần có nếu biết được tại thời điểm handoff:**

- Service/system và môi trường.
- Triệu chứng quan sát được, nguồn phát hiện và thời điểm.
- Impact hoặc lý do nghi ngờ impact; ghi “chưa xác minh” nếu chưa biết.
- Trạng thái hiện tại: còn tiếp diễn, gián đoạn, đã giảm hay chưa rõ.
- Rủi ro rõ ràng và hành động đang chạy.
- Người/đội đang giữ việc và yêu cầu chuyển cấp.

**Cần bổ sung sớm khi phù hợp:**

- Scope theo region/tenant/client/journey.
- Số liệu có mẫu số, baseline và cửa sổ.
- Onset interval và confidence.
- Change/dependency/active incident liên quan.
- Trace IDs, correlation IDs, error signature.
- Workaround, mitigation options và recovery criteria.
- Business deadline, SLA hoặc stakeholder cần thông báo.

**Không được trì hoãn chuyển cấp chỉ vì thiếu:**

- Root cause.
- Số user chính xác.
- Toàn bộ tenant list.
- Một dashboard hoàn chỉnh.
- Kết quả điều tra mọi dependency.
- Postmortem hoặc giải pháp khắc phục lâu dài.

### 2.2. Nguyên tắc “known, unknown, owner”

Mỗi thông tin quan trọng nên rơi vào một trong ba trạng thái:

- **Known:** đã có bằng chứng hoặc nguồn đáng tin.
- **Unknown:** chưa có dữ liệu hoặc chưa thể kết luận.
- **Owner:** ai đang chịu trách nhiệm biến unknown thành known, và khi nào cập nhật.

Một dòng ghi rõ “scope chưa xác định” hữu ích hơn một con số đoán. Một dòng “payment pending — Payment on-call đang đối soát ledger — cập nhật sau khi có kết quả” hữu ích hơn câu “đang kiểm tra”.

## 3. Mô tả triệu chứng có thể hành động được

Tránh mô tả chung như “dịch vụ lỗi”, “hệ thống chậm” hoặc “khách hàng phàn nàn”. Mô tả nên cho biết:

- Thành phần/hành trình nào?
- Người dùng đang làm gì?
- Kết quả mong đợi và kết quả thực tế khác nhau ra sao?
- Lỗi xảy ra liên tục hay gián đoạn?
- Thông báo/mã lỗi nào xuất hiện?
- Có nhóm nào vẫn hoạt động bình thường?

### 3.1. Mẫu symptom statement

> **[Service/journey]** tại **[environment/scope]** đang **[triệu chứng quan sát được]** khi người dùng **[thao tác]**. Kết quả thực tế là **[outcome]** thay vì **[expected outcome]**. Tín hiệu được phát hiện bởi **[source]** lúc **[timestamp/timezone]**; trạng thái hiện tại **[ongoing/intermittent/mitigated/unknown]**.

Ví dụ tốt:

> Checkout production tại region A có tỷ lệ tạo đơn timeout tăng từ khoảng 09:02 UTC. Người dùng có thể không biết đơn đã được tạo hay chưa; 70 logical payment operations đang pending/unknown trong snapshot 09:15. Alert gateway firing lúc 09:12. Chưa xác định số user duy nhất; Payment Owner đang đối soát ledger.

Ví dụ chưa tốt:

> Checkout down từ 9 giờ, khoảng 70 khách hàng bị lỗi do database.

Ví dụ chưa tốt trộn onset không rõ, số khách hàng không có nguồn và root cause chưa được xác minh.

### 3.2. Dùng ngôn ngữ trung tính

Ghi điều quan sát được, không gán lỗi cho cá nhân hoặc đội:

- “Connection acquisition timeout tăng” thay vì “DB team làm hỏng hệ thống”.
- “Revision v2 có scope overlap với cohort lỗi” thay vì “Release v2 gây outage”.
- “Payment status chưa có kết quả cuối” thay vì “Payment bị mất”.
- “Chưa quan sát được mobile legacy” thay vì “Mobile không bị ảnh hưởng”.

## 4. Ghi thời gian đủ để người nhận dựng timeline

Một handoff nên phân biệt các mốc:

| Trường | Ý nghĩa |
|---|---|
| First observed | Lần đầu reporter hoặc nguồn cụ thể quan sát thấy triệu chứng |
| Impact onset | Khoảng ước tính tác động bắt đầu |
| Detected at | Alert/đội phát hiện |
| Declared at | Incident được declare nếu đã có |
| Last known good | Cửa sổ cuối được xác nhận bình thường |
| Current as-of | Thời điểm snapshot đang mô tả |
| Mitigation applied/effective | Lệnh và lúc hành vi thực tế đổi |

Ví dụ:

> Last known good: 09:00–09:05 UTC. Impact onset: sau 09:05 và không muộn hơn 09:10 UTC, confidence medium. Alert firing: 09:12 UTC. Snapshot as-of: 09:15 UTC.

Không ghi “bắt đầu 09:12” nếu 09:12 chỉ là alert firing. Nếu không biết onset, ghi “chưa xác định” và giao owner kiểm tra.

### 4.1. Timestamp có timezone

Ưu tiên ISO 8601, ví dụ `2026-12-01T09:15:00Z`. Nếu dùng giờ địa phương, ghi offset, ví dụ `2026-12-01T16:15:00+07:00`. Đối với nhiều region, UTC giúp đối chiếu các nguồn.

### 4.2. Ghi độ mới của số liệu

Một số liệu cần có as-of và time window. Snapshot payment lúc 09:15 có thể khác snapshot lúc 09:25 do callback tới muộn. Đừng đưa số liệu cũ vào handoff mới mà không ghi thời điểm.

## 5. Scope và magnitude: ghi đúng đơn vị

Scope có thể theo:

- Service, component, endpoint hoặc user journey.
- Region, zone, cluster hoặc tenant.
- Client/platform/app version.
- Operation: create/read/update/payment/callback/report.
- Data class, queue/partition hoặc dependency.

Magnitude cần ghi đơn vị:

- Requests/attempts.
- Logical operations.
- Unique users/accounts nếu có nguồn phù hợp.
- Tenants/customers.
- Transactions/orders/jobs/records.
- Queue backlog và oldest age.

Ví dụ:

> 180/1.000 logical checkout operations failed definitive trong 09:10–09:15 UTC tại region A; 70/1.000 pending/unknown. Không thể suy ra số user duy nhất từ nguồn này.

Không ghi “18% người dùng bị ảnh hưởng” nếu mẫu số thực tế là logical operations.

### 5.1. Khi chưa có số liệu

Ghi phạm vi định tính có giới hạn:

> Đã xác nhận ảnh hưởng trên web checkout tại region A qua business SLI và 3 Support cases đã khử trùng lặp. Tenant-level scope chưa có; mobile telemetry đang thiếu. Chưa có ước tính user count đáng tin.

Đây là handoff hợp lệ nếu impact có thể đáng kể. Người nhận biết phải tiếp tục việc gì.

### 5.2. Tách affected và unknown

| Nhóm | Trạng thái | Cơ sở |
|---|---|---|
| Web checkout / region A | Confirmed affected | Business completion giảm |
| Payment status | Likely affected | Pending tăng |
| Mobile / region B | Unknown | Chưa có telemetry đủ |
| Order history read | Checked unaffected trong cửa sổ đo | Synthetic + business metric |

Không chuyển unknown thành unaffected chỉ vì không có alert.

## 6. Evidence: đưa nguồn, không chỉ đưa kết luận

Một handoff tốt giúp người nhận kiểm tra lại kết luận mà không phải hỏi “bằng chứng ở đâu?”.

### 6.1. Evidence record tối thiểu

Mỗi evidence nên ghi:

- Source type: alert, dashboard, metric, trace, log, ledger, Support, vendor.
- Link/ID hoặc query reference có quyền truy cập.
- Timestamp và timezone.
- Time range.
- Service, region, tenant/cohort và operation.
- Numerator/denominator/unit nếu là metric.
- Sampling, retention, ingestion delay hoặc giới hạn.
- Điều evidence hỗ trợ hoặc phản đối.

### 6.2. Evidence và interpretation

Tách riêng:

- **Fact:** 180/1.000 logical operations failed definitive.
- **Observation:** Support nhận 3 case về trạng thái đơn không rõ.
- **Hypothesis:** Checkout v2 hoặc shared DB path có thể liên quan.
- **Unknown:** Chưa biết 70 pending đã commit hay chưa.
- **Action:** Payment Owner kiểm tra ledger/provider.

Không viết “database gây lỗi” nếu evidence chỉ cho thấy connection wait tăng cùng thời gian.

### 6.3. Tránh link không thể mở

Nếu người nhận không có quyền dashboard hoặc log:

- Ghi tên query và workspace phù hợp.
- Yêu cầu quyền qua kênh đã phê duyệt.
- Đưa số liệu tổng hợp an toàn trong handoff.
- Không copy dữ liệu nhạy cảm vào kênh rộng hơn.

Không đưa token, password, private key, raw secret, PII hoặc payment data vào nội dung handoff. Dùng evidence store có phân quyền và tham chiếu ID.

## 7. Rủi ro đặc biệt phải nêu ngay

Một số rủi ro không thể chờ hoàn tất scope hoặc root-cause analysis.

### 7.1. Data integrity và giao dịch

- Giao dịch/đơn hàng trùng hoặc thiếu.
- Timeout nhưng side effect có thể đã commit.
- Payment/order ở trạng thái pending/unknown.
- Dữ liệu bị ghi sai, stale hoặc không nhất quán.
- Queue message bị drop, DLQ hoặc sắp hết TTL.
- Replication/failover có nguy cơ mất consistency.

Handoff cần nêu domain owner và biện pháp tránh retry/replay mù quáng.

### 7.2. Security và privacy

- Unauthorized access hoặc access control sai.
- Token/session/key/certificate bị lộ hoặc bị sử dụng sai.
- Dữ liệu cá nhân/nhạy cảm xuất hiện sai nơi.
- Audit/monitoring không đáng tin hoặc bị vô hiệu.
- Nghi ngờ exfiltration hoặc privilege escalation.

Kích hoạt quy trình Security/Privacy theo policy ngay khi trigger xuất hiện. Không đợi xác định chính xác số record hay user mới chuyển cấp. Hạn chế người nhận và nội dung evidence theo nguyên tắc cần biết.

### 7.3. Safety, availability và disaster recovery

- Hệ thống điều khiển có thể gây tác động vật lý/an toàn.
- Mất cả primary và dự phòng.
- Failover có nguy cơ split-brain.
- Backup/restore không đáp ứng mục tiêu.
- Không còn headroom hoặc có nguy cơ outage lan rộng.

Nêu rõ chuyên gia/owner cần tham gia và thao tác nguy hiểm cần tránh.

### 7.4. Business deadline và nghĩa vụ

- Payment cutoff, settlement hoặc reconciliation.
- SLA/contract deadline.
- Batch báo cáo/regulatory.
- Fulfillment, booking hoặc quyền lợi khách hàng.
- Đối tác phụ thuộc callback hoặc file delivery.

Không tự đưa ra kết luận pháp lý hoặc ước lượng thiệt hại tài chính thiếu nguồn. Nêu trigger và owner chuyên môn cần xác minh.

## 8. Những gì đã làm và đang làm

Người nhận cần biết các thao tác đã thực hiện để tránh lặp, đảo ngược hoặc xung đột.

### 8.1. Ghi action log ngắn

| Thời điểm | Hành động | Người/role | Kết quả | Trạng thái |
|---|---|---|---|---|
| 09:14 UTC | Kiểm tra business SLI | On-call | Completion giảm ở region A | Done |
| 09:16 UTC | Đối chiếu revision | Service owner | Cohort v2 trùng scope một phần | Done; chưa kết luận |
| 09:18 UTC | Gọi Payment Owner | On-call | Đang đối soát pending | In progress |
| 09:20 UTC | Đề xuất giảm canary | Technical Lead | Chờ IC quyết định | Proposed |

### 8.2. Phân biệt proposed, approved, applied và effective

- **Proposed:** đã nêu phương án.
- **Approved:** đúng authority đã đồng ý.
- **Applied/requested:** lệnh đã gửi hoặc controller nhận.
- **Effective:** runtime/traffic thực sự thay đổi.
- **Verified:** user/business outcome đạt tiêu chí đã định.

Không viết “đã rollback” nếu mới chỉ có lệnh được chấp nhận. Không coi một action in progress là việc đã hoàn tất.

### 8.3. Rủi ro của action đang chạy

Ghi:

- Ai đang thực hiện?
- Tác động dự kiến?
- Stop condition?
- Có thể đảo ngược không?
- Ai đang quan sát?
- Có incident/IC khác điều phối shared resource không?

Nếu action chưa rõ owner hoặc trạng thái, hãy xác minh trước khi người khác thực hiện lại.

## 9. Xác định đúng nơi và mức chuyển cấp

Không phải mọi tín hiệu đều cần cùng một nhóm. Chuyển đúng vai trò giúp xử lý nhanh hơn.

| Trigger | Nơi/role cần chuyển cấp theo policy |
|---|---|
| Critical user journey gián đoạn hoặc impact lan rộng | Service on-call, IC/incident manager |
| Nhiều service cùng lỗi hoặc shared resource bão hòa | Platform/dependency owner và IC liên quan |
| Payment/data state unknown, duplicate hoặc corruption | Payment/Data owner; IC |
| Nghi ngờ unauthorized access/PII exposure | Security/Privacy incident process ngay |
| Vendor/provider outage | Dependency owner/vendor liaison; IC nếu impact đạt trigger |
| Một tenant/customer trọng yếu bị chặn | Service owner, account/business owner và IC theo policy |
| Capacity headroom cạn, outage có thể lan rộng | SRE/platform/on-call và IC |
| Chỉ có technical alert, user impact chưa xác minh | Service on-call/triage owner để xác minh; nâng cấp nếu risk tăng |

### 9.1. SEV theo policy, không tự tạo thang mới

Handoff nên cung cấp:

- User/business impact và criticality.
- Scope, magnitude, duration và trend.
- Data/security/safety risk.
- Workaround và recoverability.
- Shared dependency/blast radius.
- Confidence và unknowns.

IC hoặc role được ủy quyền phân cấp theo SEV policy của tổ chức. Không tự đổi severity chỉ dựa trên một bảng điểm tự tạo trong bài học.

### 9.2. Escalate song song khi có nhiều loại rủi ro

Một incident payment có thể cần IC và Payment Owner; nếu có nghi ngờ PII, Security/Privacy cần được gọi theo quy trình chuyên biệt ngay. Không chờ nhóm này trả lời xong mới gọi nhóm kia khi các rủi ro cùng đang diễn ra.

## 10. Khi nào chuyển cấp ngay dù thông tin chưa đủ?

**Completeness không được đứng trước safety và containment.** Chuyển cấp ngay khi có trigger theo policy, ví dụ:

- Có dấu hiệu mất an toàn hoặc tác động vật lý.
- Nghi ngờ truy cập trái phép, lộ dữ liệu hoặc credential compromise.
- Giao dịch có side effect không rõ, duplicate hoặc data corruption đang tiếp diễn.
- Critical journey bị chặn diện rộng hoặc impact lan nhanh.
- Nhiều service/region cùng suy giảm, shared dependency có thể đang sụp.
- Primary và failover path cùng không sẵn sàng.
- Có nguy cơ vượt deadline/SLA nghiêm trọng hoặc mất khả năng phục hồi.
- Không xác định được owner trong khi impact đang tăng.

Trong trường hợp này, gửi gói handoff ngắn:

1. Service/system và trigger nghiêm trọng.
2. Triệu chứng/impact đã xác nhận.
3. Mốc phát hiện và onset ước tính nếu có.
4. Scope đã biết và unknown quan trọng.
5. Rủi ro đang diễn ra.
6. Hành động đang chạy và người thực hiện.
7. Vai trò cần tham gia ngay.

Phần còn thiếu được giao owner sau khi escalation đã bắt đầu.

## 11. Handoff có xác nhận: chuyển thông tin và chuyển ownership

Gửi tin nhắn không đồng nghĩa người nhận đã nhận trách nhiệm. Một handoff cần có xác nhận.

### 11.1. Các bước handoff

1. **Prepare:** tạo tóm tắt theo mẫu, đính kèm evidence và ghi unknowns.
2. **Route:** gửi đúng kênh/role theo policy, nêu rõ yêu cầu.
3. **Acknowledge:** người nhận xác nhận đã nhận và nắm mức ưu tiên.
4. **Read-back:** người nhận nhắc lại impact, rủi ro, action đang chạy và next step.
5. **Assign:** ghi rõ ai là owner tiếp theo, ai giữ các workstream khác.
6. **Close the loop:** reporter biết handoff đã hoàn tất, incident record/canonical channel ở đâu.

### 11.2. Khi chưa có người nhận

- Dùng escalation path/on-call fallback theo policy.
- Giữ ownership hiện tại cho tới khi có acknowledgement hoặc chuyển giao được xác nhận.
- Cập nhật IC/manager nếu quá thời hạn phản hồi của quy trình.
- Không bỏ incident ở trạng thái “đã gửi” mà không có người tiếp nhận.

### 11.3. Read-back mẫu

Người nhận xác nhận:

> “Tôi nhận handoff cho INC-[ID]. Impact hiện được xác nhận trên [scope/journey], onset [interval], snapshot [as-of]. Rủi ro chưa rõ là [unknown]. Action đang chạy là [action/owner]. Tôi nhận vai trò [role] và sẽ kiểm tra [next action], cập nhật lúc [time/trigger].”

Read-back giúp phát hiện nhầm lẫn sớm, nhất là với giao dịch pending, rollback đang chạy hoặc nhiều incident liên quan.

## 12. Mẫu handoff ngắn có thể dùng trong incident channel

```text
INCIDENT HANDOFF — [ID hoặc NEW INTAKE]
As of: [ISO 8601 timestamp + timezone]

SERVICE / ENVIRONMENT
- Service/system:
- Environment:
- Region / tenant / client / journey:

WHAT HAPPENED
- Signal/source:
- Symptom and expected vs actual outcome:
- Current state: ongoing / intermittent / degraded / mitigated / unknown

USER / BUSINESS IMPACT
- Confirmed affected:
- Likely affected:
- Checked unaffected:
- Unknown:
- Magnitude (numerator / denominator / unit / window):
- Data, payment, security, privacy, safety or deadline risk:

TIME
- First observed:
- Impact onset interval / confidence:
- Detected at:
- Snapshot as of:

EVIDENCE
- Dashboard/query/trace/log/case IDs:
- Key facts:
- Sampling, gaps or limitations:

CHANGES / RELATED INCIDENTS
- Recent change IDs:
- Active/related incident IDs and IC:
- Relationship: confirmed / suspected / unknown

ACTIONS
- Completed:
- In progress (owner / status):
- Proposed (approval needed):
- Result and side effects:

HANDOFF REQUEST
- Requested role / decision:
- Current owner:
- Receiving owner:
- Next update (time or trigger):
- Canonical incident channel / record:
```

Mẫu này có thể rút gọn tùy kênh, nhưng phải giữ các trường liên quan đến impact, risk, action và ownership.

## 13. Mẫu YAML cho minimum viable handoff

Đây là **khung tham khảo minh họa**, không phải schema production. Ánh xạ field và enum theo incident system của tổ chức; bỏ trường không áp dụng nhưng giữ rõ unknown.

```yaml
handoff:
  incident_id: "INC-EXAMPLE-007"
  record_status: "NEW_INTAKE"
  created_at: "2026-12-01T09:20:00Z"
  snapshot_as_of: "2026-12-01T09:20:00Z"
  service:
    name: "checkout"
    environment: "production"
    region: "region-a"
  signal:
    type: "BUSINESS_SLI_AND_ALERT"
    source: "Approved dashboard/query reference"
    symptom: "Checkout logical operations timeout"
    expected_outcome: "Order created with a verifiable final state"
    observed_outcome: "Some operations are failed or pending/unknown"
    current_state: "ONGOING"

  impact:
    journeys:
      - "create-order"
      - "payment-status"
    confirmed_scope:
      - "region-a / web cohort"
    likely_scope:
      - "payment operations in the same window"
    checked_unaffected:
      - "Not established"
    unknown:
      - "Unique user count"
      - "Final state of pending payment operations"
    magnitude:
      unit: "logical operations"
      window: "2026-12-01T09:10:00Z..09:15:00Z"
      started: 1000
      failed_definitive: 180
      pending_unknown: 70
      completed_correctly: 750
    business_consequence:
      - "Users may not know whether an order/payment completed"

  timeline:
    first_observed_at: "2026-12-01T09:06:00Z"
    impact_onset:
      earliest_plausible: "2026-12-01T09:02:00Z"
      latest_confirmed: "2026-12-01T09:05:00Z"
      confidence: "MEDIUM"
    detected_at: "2026-12-01T09:12:00Z"

  evidence:
    - id: "EVD-BIZ-01"
      type: "BUSINESS_METRIC"
      reference: "Restricted dashboard/query link"
      time_range: "Absolute UTC range"
      supports: "Logical completion decline"
      limitations:
        - "Does not identify unique users"
    - id: "EVD-PAY-01"
      type: "LEDGER"
      reference: "Restricted reconciliation reference"
      supports: "Pending/unknown operation state"

  risks:
    data_integrity: "PENDING_RECONCILIATION"
    payment: "PENDING_OPERATIONS_EXIST"
    security_privacy: "NO_TRIGGER_OBSERVED_OR_NOT_ASSESSED"
    safety: "NOT_ASSESSED"
    deadline_sla: "CHECK_WITH_BUSINESS_OWNER"

  actions:
    completed:
      - action: "Checked business SLI"
        owner: "Service on-call"
        at: "2026-12-01T09:14:00Z"
        result: "Completion decline confirmed"
    in_progress:
      - action: "Reconcile pending payment state"
        owner: "Payment on-call"
        since: "2026-12-01T09:18:00Z"
    proposed:
      - action: "Reduce canary"
        approval: "PENDING_IC_DECISION"

  handoff:
    requested_role: "Incident Commander"
    requested_decision: "Confirm incident coordination and mitigation priority"
    current_owner: "Service on-call"
    receiving_owner: "PENDING_ACKNOWLEDGEMENT"
    next_update: "Next IC update or ledger result"
    canonical_channel: "Approved incident channel"

  audit:
    prepared_by: "Triage responder"
    reviewed_by: "PENDING"
    version: 1
```

Không dùng ví dụ ID, timestamp hoặc số liệu làm dữ liệu thật. Không lưu thông tin khách hàng/PII/secret trong YAML nếu kho incident không được phân quyền phù hợp.

## 14. Cấu trúc handoff theo mức độ khẩn cấp

Có thể dùng ba độ dài khác nhau, nhưng cùng một nguyên tắc: rủi ro cao được chuyển cấp ngay.

### 14.1. Handoff khẩn cấp (30–60 giây)

Dùng khi có safety/security/data risk, critical journey outage hoặc impact lan nhanh:

> “Cần IC/Security ngay cho [service/environment]. [Journey] đang [symptom] tại [confirmed scope] từ khoảng [onset/first observed]. [Business/security/data risk] đang diễn ra. Bằng chứng đầu tiên: [source]. Action đang chạy: [action/owner]. Unknown quan trọng: [unknown]. Tôi cần [role/decision] ngay; chi tiết sẽ cập nhật trong incident record.”

### 14.2. Handoff tiêu chuẩn

Dùng khi có đủ vài phút để tổng hợp impact, scope, timeline, evidence, actions và owner. Dùng mẫu ở mục 12.

### 14.3. Handoff bổ sung sau chuyển cấp

Khi đã có IC, bổ sung:

- Scope theo cohort/tenant/region.
- Onset interval thu hẹp.
- Change/dependency correlation.
- Business/data reconciliation.
- Mitigation results và side effects.
- Recovery criteria và residual risk.

Đừng gửi lại toàn bộ bản đầu mỗi lần. Nêu điều gì mới, điều gì đã đổi và snapshot time.

## 15. Phân công việc cần làm sau handoff

Một handoff hữu ích gắn unknown với người phụ trách:

| Câu hỏi | Owner phù hợp | Evidence cần có |
|---|---|---|
| Impact bao phủ tenant nào? | Service/Product analyst | Business SLI theo tenant |
| Payment pending đã commit chưa? | Payment owner | Ledger/provider reconciliation |
| Shared DB có ảnh hưởng nhiều caller? | Platform/DB owner | Connection, lock, shard và caller metrics |
| Release/config nào có liên quan? | Change owner/Technical Lead | Audit, effective state, cohort |
| Có security/privacy trigger? | Security/Privacy | Quy trình điều tra và evidence được bảo vệ |
| Khách hàng cần thông báo gì? | Comms/Support + IC | Scope đã xác minh, approved message |
| Khi nào có thể xác nhận recovery? | Service owner/SRE | Business SLI và recovery gate |

Không giao “điều tra thêm” cho một nhóm chung chung. Ghi tên role/owner, kết quả cần có và trigger cập nhật.

## 16. Thực hành: chuyển cấp một incident Checkout

**Tình huống giả định:** Alert gateway firing lúc 09:12 UTC. Business SLI cho thấy logical checkout completion giảm ở region A từ khoảng 09:04. Support có ba case đã khử trùng lặp. Có 70 payment operations pending/unknown. Checkout v2 đang canary 20%; shared DB incident cũng đang Mitigating.

### 16.1. Gói thông tin ban đầu

| Trường | Nội dung |
|---|---|
| Service/environment | Checkout / production |
| Signal | Gateway alert + business SLI + Support |
| Journey | Create order / payment status |
| Onset | Ước tính 09:02–09:05 UTC; confidence medium |
| Detected | 09:12 UTC |
| Scope | Region A, web cohort; tenant-level scope đang kiểm tra |
| Magnitude | 180/1.000 failed definitive; 70 pending/unknown trong ví dụ window |
| Business risk | Người dùng không rõ trạng thái order/payment |
| Change | Checkout v2 canary 20%; scope overlap cần xác minh |
| Related incident | Shared DB incident đang Mitigating; cần liên hệ Platform IC |
| Action | Payment reconciliation in progress; chưa có rollback được phê duyệt |
| Requested | IC tiếp nhận, đánh giá SEV theo policy, điều phối Platform/Payment |

### 16.2. Handoff 30 giây

> “Cần IC cho Checkout production. Create-order tại region A đang suy giảm từ khoảng 09:02–09:05 UTC; alert firing 09:12. Trong cửa sổ 09:10–09:15 có 180/1.000 logical operations failed definitive và 70 pending/unknown. Checkout v2 canary và một shared DB incident đang được kiểm tra; chưa kết luận nguyên nhân. Payment Owner đang đối soát. Đề nghị IC nhận điều phối và kết nối Platform IC.”

### 16.3. Những việc không nên chờ

- Không chờ biết chính xác unique user count.
- Không chờ xác định Checkout v2 hay database là root cause.
- Không chờ tenant list đầy đủ nếu impact đang diễn ra.
- Không khuyên khách hàng retry giao dịch pending.
- Không tự rollback hoặc tăng quota shared DB trước khi xác định authority và safety.

## 17. Các tình huống handoff khác

### Tình huống A — Chỉ có alert kỹ thuật

CPU một pod tăng 95%, chưa thấy business impact và các replica khác bình thường.

*Handoff:* Ghi technical signal, service/environment, pod/region, onset/detection, user impact chưa xác minh, evidence và owner tiếp tục kiểm tra. Không gọi là user outage nếu chưa có bằng chứng.

### Tình huống B — Nghi ngờ data corruption

Một report API trả 200 nhưng dữ liệu sai; chưa biết có bao nhiêu tenant đã tải.

*Handoff:* Chuyển Data owner và IC theo policy; nêu data class, time range, report/version, nguồn phát hiện, scope unknown và biện pháp ngăn phát hành thêm nếu đã được phê duyệt. Không chờ đếm đủ mọi người đã tải.

### Tình huống C — Security alert

Một account có thể truy cập dữ liệu ngoài tenant.

*Handoff:* Kích hoạt Security/Privacy process ngay; ghi account/reference theo kênh được phép, resource/data class, thời điểm, access evidence ID, hành động containment đã phê duyệt và người nhận. Không gửi raw PII/token vào kênh chung.

### Tình huống D — Vendor outage

Payment provider báo degradation; nội bộ có callback backlog nhưng API request vẫn trả 200.

*Handoff:* Ghi provider event/source, affected operation, region/account scope nếu biết, pending transactions, queue age, reconciliation owner và next update. Không tuyên bố payment thành công chỉ từ HTTP 200.

### Tình huống E — Chưa biết service owner

Alert đến từ một shared endpoint, service catalog không xác định owner.

*Handoff:* Ghi endpoint/route, consumer nếu có, impact, evidence và owner lookup đang thực hiện. Escalate theo platform/on-call fallback; giữ một người điều phối intake cho tới khi có acknowledgement.

### Tình huống F — Incident đang được team khác xử lý

Một nhóm báo database incident đang Mitigating; Checkout vừa thấy timeout.

*Handoff:* Ghi incident ID, IC hiện tại, mitigation, scope và câu hỏi về shared resource. Liên hệ IC/liaison; không tạo một workstream thay đổi quota độc lập.

### Tình huống G — Không có số lượng đáng tin

Khách hàng báo “nhiều người” không đăng nhập được; telemetry bị thiếu.

*Handoff:* Ghi nguồn customer report, thời điểm, nhóm/tenant đã xác minh, login journey, telemetry gap và owner kiểm tra. Không bịa user count.

### Tình huống H — Impact đã giảm nhưng residual work còn

API phục hồi nhưng queue callback còn backlog và payment status chưa cập nhật.

*Handoff:* Ghi current API state, residual business impact, queue age/oldest message, payment owner, replay/reconciliation state và recovery criteria. Không gọi resolved chỉ vì endpoint xanh.

### Tình huống I — Change đang rollout

Canary vẫn tiếp tục mở rộng trong lúc lỗi xuất hiện.

*Handoff:* Nêu change ID, cohort, rollout/effective state, onset và scope overlap; yêu cầu IC/change authority quyết định hold/stop theo policy. Không tự thay đổi rollout nếu không có quyền.

### Tình huống J — Nhiều region cùng suy giảm

Latency tăng ở ba region nhưng một region không có telemetry.

*Handoff:* Tách confirmed regions và unknown region; ghi mẫu số/time window và nguồn; nêu khả năng shared dependency và owner kiểm tra. Không báo toàn cầu bị ảnh hưởng nếu chưa có dữ liệu.

### Tình huống K — Không rõ pending hay failed

Request timeout sau khi gọi provider, không có response cuối.

*Handoff:* Ghi trạng thái pending/unknown, logical operation reference trong kho có quyền, không hướng dẫn retry mù, giao domain owner đối soát.

### Tình huống L — Không liên hệ được on-call

Impact nghiêm trọng nhưng primary on-call không phản hồi.

*Handoff:* Dùng escalation fallback/manager/IC path theo policy, ghi timestamp lần liên hệ và trạng thái acknowledgement. Giữ ownership cho tới khi có người nhận xác nhận.

## 18. Các lỗi thường gặp khi thu thập thông tin

| Sai lầm | Vì sao gây hại | Cách cải thiện |
|---|---|---|
| Chờ root cause rồi mới chuyển cấp | Trì hoãn containment | Chuyển với facts và hypotheses rõ ràng |
| Chỉ gửi “service down” | Người nhận không biết journey/scope | Mô tả expected vs actual outcome |
| Gửi số liệu không có mẫu số | Dễ hiểu sai magnitude | Ghi numerator/denominator/unit/window |
| Gọi request là user | Phóng đại hoặc giảm impact | Dùng logical operations hoặc unique user có nguồn |
| Dùng detection time làm onset | Timeline và duration sai | Tách onset interval và detected_at |
| Không ghi snapshot time | Số liệu nhanh lỗi thời | Có as-of và time range |
| Ghi hypothesis như fact | Dẫn dắt sai quyết định | Tách facts/estimates/hypotheses/unknowns |
| Bỏ qua data/security risk | Escalate sai hoặc quá muộn | Có risk trigger riêng |
| Không ghi action đã làm | Lặp thao tác hoặc phá trạng thái | Action log có owner/time/result |
| Không phân biệt proposed và effective | Tưởng hệ thống đã đổi | Ghi lifecycle của action |
| Chuyển tin nhắn nhưng không có ack | Incident có thể vô chủ | Read-back và owner acceptance |
| Gửi toàn bộ log vào kênh chung | Lộ secret/PII, gây nhiễu | Link evidence có phân quyền |
| Mẫu quá dài trong phút đầu | Người nhận bỏ lỡ trigger | Handoff ngắn, bổ sung sau |
| Mẫu quá ngắn không có next action | Không ai biết phải làm gì | Nêu requested role/decision/owner |
| Gộp nhiều incident không rõ quan hệ | Mất ownership và scope | Ghi IDs và relationship theo evidence |
| Không cập nhật khi scope đổi | Người ra quyết định dùng snapshot cũ | Version/update và nêu delta |
| Ghi “đã gửi” là “đã bàn giao” | Không có người nhận trách nhiệm | Acknowledgement/read-back |
| Không nói rõ phần chưa biết | Người nhận hiểu nhầm là không có impact | Dùng unknown và giao owner |

## 19. Cách viết một handoff tốt trong ba độ dài

### 19.1. Một câu mở đầu

> “Cần [role] tiếp nhận [service/incident] vì [impact/risk] đang diễn ra tại [scope], được xác nhận bởi [source] lúc [time]; hiện cần quyết định/hỗ trợ [next action].”

### 19.2. Bản tóm tắt năm dòng

1. **Service/journey:** điều gì đang lỗi?
2. **Impact/scope:** ai hoặc hoạt động nào bị ảnh hưởng?
3. **Time/state:** onset/detection/as-of và trạng thái hiện tại?
4. **Evidence/risk:** nguồn nào hỗ trợ, rủi ro đặc biệt nào?
5. **Owner/ask:** ai đang làm gì, cần người nhận quyết định gì, cập nhật khi nào?

### 19.3. Bản đầy đủ

Dùng mẫu mục 12 hoặc YAML mục 13, đính kèm evidence register và action log. Không sao chép dữ liệu nhạy cảm vào nơi không được phép.

## 20. Đo chất lượng handoff

Handoff có thể đánh giá bằng khả năng giúp người nhận bắt đầu hành động mà không cần vòng hỏi lại cơ bản.

### 20.1. Các tiêu chí chất lượng

| Tiêu chí | Câu hỏi kiểm tra |
|---|---|
| Clarity | Có hiểu symptom và user outcome không? |
| Impact | Có biết ai/điều gì bị ảnh hưởng và mức độ không? |
| Time | Có onset/detection/as-of và timezone không? |
| Evidence | Có nguồn/link/query có thể kiểm chứng không? |
| Uncertainty | Facts, estimates, hypotheses và unknowns có tách biệt không? |
| Risk | Data/security/safety/payment/deadline có được nêu không? |
| Actions | Biết việc đã làm, đang làm và kết quả không? |
| Ownership | Có người nhận, acknowledgement và next update không? |
| Safety | Không lộ secret/PII và không đề xuất hành động vượt quyền không? |

### 20.2. Các chỉ số cải tiến quy trình

Tổ chức có thể theo dõi:

- Tỷ lệ handoff có đầy đủ service, impact, time, evidence và owner.
- Số vòng hỏi lại để làm rõ thông tin cơ bản.
- Thời gian từ first signal tới đúng owner acknowledgement.
- Tỷ lệ handoff không có receiving owner.
- Tỷ lệ action log phân biệt proposed/applied/effective.
- Số incident phải sửa lại scope/onset vì handoff ban đầu không rõ.
- Số trường hợp escalation trễ do chờ đủ dữ liệu.

Các chỉ số này dùng để cải thiện template, telemetry và training; không dùng để đổ lỗi cho responder. Một incident phức tạp có thể có dữ liệu chưa biết dù người trực làm đúng quy trình.

## 21. Bài tập thực hành: hoàn thiện handoff

**Bài tập 1 — Alert và Support không khớp.** Alert báo 5xx ở gateway; Support nói người dùng không tạo được đơn; business SLI chưa có dữ liệu.

*Yêu cầu:* Viết symptom statement; tách facts và unknowns; nêu owner kiểm tra business outcome; quyết định có trigger chuyển cấp theo policy không.

**Bài tập 2 — Số request tăng gấp ba do retry.** Có 3.000 attempts, 1.000 logical operations, 100 failed và 50 pending.

*Yêu cầu:* Ghi magnitude đúng đơn vị, time window và giới hạn; không suy ra unique user.

**Bài tập 3 — Payment unknown.** 20 request timeout sau khi gửi provider; chưa rõ provider đã capture.

*Yêu cầu:* Nêu data/payment risk, không khuyên retry mù, giao Payment Owner và chỉ rõ evidence cần có.

**Bài tập 4 — Một tenant bị chặn.** Tenant lớn không checkout được; global error rate chỉ 0,5%.

*Yêu cầu:* Ghi tenant scope, criticality/deadline và lý do cần escalation theo policy.

**Bài tập 5 — Nghi ngờ security.** Một user có thể đọc record ngoài tenant.

*Yêu cầu:* Viết handoff khẩn cấp cho Security/Privacy và IC; tránh đưa PII/token vào kênh chung.

**Bài tập 6 — Active incident đã có IC.** Platform đang xử lý shared DB; service team muốn tăng quota.

*Yêu cầu:* Viết yêu cầu phối hợp, impact evidence và trade-off; không tự thay đổi shared mitigation.

**Bài tập 7 — Onset không rõ.** Alert 10:15, dữ liệu business chỉ có bucket 10:00–10:10 và 10:15–10:20.

*Yêu cầu:* Ghi onset interval hoặc unknown phù hợp; không gán 10:15 làm onset.

**Bài tập 8 — Action đang chạy.** Một engineer đã gửi rollback command, controller chưa xác nhận traffic.

*Yêu cầu:* Ghi proposed/requested/applied/effective state; chỉ rõ owner và verification.

**Bài tập 9 — Không có owner.** Một endpoint dùng chung báo lỗi, catalog không xác định team.

*Yêu cầu:* Ghi technical scope, escalation fallback và cách giữ ownership tới khi acknowledgement.

**Bài tập 10 — Impact giảm nhưng backlog còn.** API xanh trở lại, queue age 40 phút và report stale.

*Yêu cầu:* Ghi current state và residual impact; không tuyên bố resolved chỉ theo endpoint.

## 22. Checklist trước khi bấm chuyển cấp

**Nhận diện và triệu chứng**

- [ ] Có service/system, environment và incident/reference ID nếu đã có.
- [ ] Mô tả được expected vs actual outcome và user journey.
- [ ] Nêu nguồn phát hiện và thời điểm quan sát.
- [ ] Trạng thái hiện tại rõ: ongoing/intermittent/degraded/mitigated/unknown.

**Impact và thời gian**

- [ ] Có impact đã xác nhận hoặc nói rõ chưa xác minh.
- [ ] Scope phân biệt confirmed/likely/unaffected/unknown.
- [ ] Số liệu có numerator/denominator/unit/window hoặc ghi chưa có số đáng tin.
- [ ] Onset/detection/as-of được tách; timestamp có timezone.
- [ ] Nêu data/payment/security/privacy/safety/deadline risk nếu có.

**Evidence và actions**

- [ ] Có source/link/query/ID và giới hạn sampling/telemetry.
- [ ] Facts, estimates, hypotheses và unknowns tách biệt.
- [ ] Có change/active incident liên quan nếu đã biết.
- [ ] Action log có owner, time, result và trạng thái proposed/applied/effective.
- [ ] Không gửi secret, token, private key, PII hoặc raw payment data vào kênh không phù hợp.

**Ownership và handoff**

- [ ] Gửi đúng role/kênh theo policy và nêu rõ requested decision.
- [ ] Có current owner và receiving owner.
- [ ] Người nhận acknowledgement/read-back.
- [ ] Unknown quan trọng có DRI và next update.
- [ ] Canonical incident record/channel được chỉ rõ.
- [ ] Không trì hoãn escalation vì thiếu root cause hoặc số liệu hoàn hảo.

## Ghi nhớ

**Một handoff tốt giúp người nhận hành động đúng ngay từ lần đầu: hiểu triệu chứng, impact, thời gian, bằng chứng, rủi ro, hành động đã làm và việc cần tiếp theo.** Thu thập thông tin tối thiểu theo service/journey, scope, onset/detection/as-of, magnitude có đơn vị, evidence và ownership. Tách facts khỏi hypotheses, nêu unknowns cùng người chịu trách nhiệm xác minh.

Khi có dấu hiệu security, privacy, safety, data integrity, payment hoặc critical journey outage, chuyển cấp ngay theo policy rồi bổ sung thông tin song song. Handoff chỉ hoàn tất khi người nhận xác nhận, read-back đúng trọng điểm và ownership tiếp theo rõ ràng. Cách làm này giúp Incident Command nhận đúng bối cảnh, giảm vòng hỏi lại, tránh thao tác xung đột và duy trì lịch sử đáng tin cho quá trình ứng cứu.
