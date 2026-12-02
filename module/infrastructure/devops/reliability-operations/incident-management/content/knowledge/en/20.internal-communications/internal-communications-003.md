# Tóm tắt hiện trạng bằng thông tin đã xác nhận

Trong một incident, nhiều người cần biết điều gì đang xảy ra: on-call cần hiểu triệu chứng để điều tra, Incident Commander (IC) cần biết impact và quyết định nào đang chờ, lãnh đạo cần hiểu rủi ro đối với hoạt động kinh doanh, Support cần biết khách hàng đang gặp vấn đề gì và đội nào đang xử lý. Nếu mỗi người nhận một phiên bản khác nhau, thông tin có thể nhanh chóng mất nhất quán. Nếu bản cập nhật dùng từ “đã khắc phục” khi mới chỉ gửi lệnh rollback, các đội khác có thể dừng theo dõi quá sớm.

**Tóm tắt hiện trạng bằng thông tin đã xác nhận** là kỹ năng chuyển dữ liệu trong incident thành một bản cập nhật ngắn, đúng thời điểm và có thể hành động. Một bản tóm tắt tốt cho người đọc biết trạng thái hiện tại tại thời điểm nào, tác động nào đã được xác nhận, biện pháp nào đã thực sự có hiệu lực, điều gì vẫn chưa rõ, ai đang phụ trách bước tiếp theo và khi nào sẽ có cập nhật mới.

Nguyên tắc cốt lõi là **độ chắc chắn của câu chữ phải khớp với độ chắc chắn của bằng chứng**. Không biến giả thuyết thành nguyên nhân, không biến ước tính thành số liệu đã xác minh, không biến một hành động đang chạy thành kết quả đã đạt. Khi thông tin chưa đầy đủ, hãy nói rõ phần đã biết, phần chưa biết và người đang xác minh.

Bài học **Tóm tắt hiện trạng bằng thông tin đã xác nhận** thuộc chương **Truyền thông nội bộ** của module `DEVOPS_INCIDENT_MANAGEMENT`. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Bài học này tập trung vào status update nội bộ trong suốt vòng đời incident.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Tạo một snapshot hiện trạng có mốc thời gian và nguồn dữ liệu rõ ràng.
2. Phân biệt confirmed facts, estimates, hypotheses và unknowns.
3. Tóm tắt impact theo journey, service, scope, magnitude và xu hướng.
4. Mô tả trạng thái incident và mitigation bằng các mốc thực tế: proposed, approved, applied, effective và verified.
5. Nêu quyết định đã được đưa ra, công việc đang diễn ra, owner và việc cần hỗ trợ.
6. Viết bản cập nhật phù hợp cho kỹ thuật, IC, lãnh đạo, Support và stakeholder nội bộ.
7. Duy trì cadence và kênh thông tin nhất quán, tránh các bản cập nhật mâu thuẫn.
8. Sửa thông tin sai hoặc lỗi thời có dấu vết và thông báo rõ điều gì đã thay đổi.
9. Không tiết lộ secret, PII hoặc dữ liệu nhạy cảm trong kênh không phù hợp.

## 1. Một status update cần trả lời điều gì?

Người đọc status update thường không có thời gian ghép nhiều dashboard và tin nhắn rời rạc. Bản cập nhật cần trả lời nhanh sáu câu hỏi:

1. **Trạng thái hiện tại là gì?** Incident đang điều tra, giảm thiểu, theo dõi hay đã được xác nhận kết thúc?
2. **Điều gì đang bị ảnh hưởng?** Service, journey, nhóm người dùng, region hoặc nghiệp vụ nào?
3. **Mức độ và xu hướng ra sao?** Impact đang tăng, ổn định hay giảm; số liệu nào đã được xác nhận?
4. **Đội đang làm gì?** Mitigation nào đã có hiệu lực, công việc nào còn đang chạy?
5. **Điều gì vẫn chưa biết?** Root cause, scope hoặc kết quả nào đang được xác minh?
6. **Tiếp theo là gì?** Ai đang phụ trách, cần quyết định gì và khi nào sẽ có bản cập nhật mới?

Một bản cập nhật có thể chỉ dài vài dòng nếu nó trả lời được các câu hỏi phù hợp. Không cần đưa toàn bộ log, mọi giả thuyết hoặc lịch sử điều tra vào status summary.

### 1.1. Cấu trúc tối thiểu

| Thành phần | Nội dung |
|---|---|
| Header | Incident ID, service, trạng thái, mức độ theo policy nếu đã xác định |
| Snapshot | Thời điểm cập nhật, timezone |
| Impact | Journey, scope, magnitude, trend và hậu quả |
| Current action | Mitigation đã có hiệu lực và công việc đang chạy |
| Confirmed facts | Những điều có nguồn kiểm chứng |
| Unknowns | Điều chưa thể kết luận và owner xác minh |
| Next step | Hành động, owner, decision needed |
| Next update | Thời điểm hoặc trigger cập nhật tiếp |

### 1.2. Câu đầu tiên phải có ích

Mở đầu bằng điều quan trọng nhất đối với người đọc:

> “Checkout production đang suy giảm tại region A; tỷ lệ tạo đơn thành công đã cải thiện sau khi dừng mở rộng canary, nhưng một số payment operation vẫn đang được đối soát.”

Câu này mô tả service, impact, thay đổi gần nhất và residual work. Người đọc biết incident chưa thể coi là hoàn tất.

Tránh mở đầu bằng:

> “Đội đang tiếp tục điều tra rất tích cực và có nhiều hướng xử lý.”

Câu này không cho biết tác động, kết quả hoặc nhu cầu quyết định.

## 2. Xác định snapshot time trước khi viết

Status update là ảnh chụp tại một thời điểm, không phải sự thật bất biến. Số liệu và trạng thái có thể thay đổi ngay sau khi viết.

Mỗi bản cập nhật nên ghi:

- Thời điểm snapshot (as of).
- Timezone, ưu tiên UTC khi nhiều region cùng tham gia.
- Time window của metric.
- Thời điểm cập nhật gần nhất trước đó nếu cần so sánh.
- Nguồn dữ liệu và độ trễ đã biết.

Ví dụ:

> **As of 2026-12-01 09:30 UTC.** Business SLI phản ánh cửa sổ 09:25–09:30 UTC; payment reconciliation snapshot hoàn tất lúc 09:28 UTC.

Không dùng “hiện tại”, “vừa rồi” hoặc “sáng nay” làm mốc thời gian duy nhất.

### 2.1. Phân biệt các mốc thời gian

| Mốc | Ý nghĩa |
|---|---|
| Impact onset | Thời điểm/khoảng tác động bắt đầu |
| Detection | Khi alert hoặc con người phát hiện |
| Incident declared | Khi incident được declare theo quy trình |
| Update published | Khi bản cập nhật được gửi |
| Action requested | Khi lệnh/hành động được yêu cầu |
| Action effective | Khi runtime/traffic/data path thực sự thay đổi |
| Recovery verified | Khi tiêu chí phục hồi đã được xác nhận |

Một status update lúc 09:30 không có nghĩa incident bắt đầu lúc 09:30. Một lệnh rollback được gửi lúc 09:20 cũng không có nghĩa traffic đã trở về revision cũ lúc đó.

### 2.2. Khi nguồn dữ liệu cập nhật chậm

Ghi rõ:

> “Dashboard business SLI trễ khoảng 3 phút; số liệu trong bản cập nhật là snapshot đến 09:25 UTC.”

Nếu chưa biết độ trễ, ghi nguồn và time window, tránh khẳng định dữ liệu phản ánh trạng thái tức thời.

## 3. Chỉ gọi là confirmed khi có bằng chứng phù hợp

Status update phải phân biệt bốn nhóm thông tin:

| Nhóm | Định nghĩa | Cách viết |
|---|---|---|
| **Confirmed fact** | Được nguồn đáng tin xác nhận trong phạm vi cụ thể | “Business SLI ghi nhận…” |
| **Estimate** | Ước lượng dựa trên mẫu hoặc dữ liệu chưa đầy đủ | “Ước tính khoảng…, confidence medium” |
| **Hypothesis** | Cách giải thích đang được kiểm tra | “Đang kiểm tra khả năng…” |
| **Unknown** | Chưa có bằng chứng để kết luận | “Chưa xác định được…” |

### 3.1. Ví dụ chuyển câu chữ

| Câu quá chắc chắn | Cách viết có căn cứ hơn |
|---|---|
| “Release v2 gây outage.” | “Impact bắt đầu trong cửa sổ rollout v2; mối liên hệ đang được kiểm tra.” |
| “Database là nguyên nhân.” | “Database connection wait tăng cùng thời điểm; Platform đang xác minh.” |
| “Đã rollback xong.” | “Controller đã nhận lệnh rollback; serving revision chưa được xác minh.” |
| “Không mất dữ liệu.” | “Chưa phát hiện mất dữ liệu trong phạm vi đã kiểm tra; reconciliation còn tiếp tục.” |
| “Tất cả khách hàng bị ảnh hưởng.” | “Đã xác nhận ảnh hưởng ở region A; scope các region khác đang được kiểm tra.” |
| “Hệ thống đã phục hồi.” | “Error rate đã về baseline trong cửa sổ 10 phút; business reconciliation vẫn đang chạy.” |

### 3.2. Evidence phải hỗ trợ đúng mệnh đề

Một dashboard latency tăng hỗ trợ nhận định “latency tăng”, không tự chứng minh:

- Có bao nhiêu người dùng duy nhất bị ảnh hưởng.
- Một change cụ thể là root cause.
- Dữ liệu đã mất.
- Mitigation đã giải quyết toàn bộ user journey.

Hãy ghi nguồn, time range, scope, unit và giới hạn. Nếu hai dashboard cùng đọc một metric, chúng không phải hai nguồn độc lập.

### 3.3. Mức độ xác nhận theo phạm vi

Tránh các từ tuyệt đối khi chỉ kiểm tra một phần:

- “Trong region A đã xác nhận…” tốt hơn “Toàn hệ thống đã…”.
- “Trong 15 phút gần nhất…” tốt hơn “Hiện không còn…”.
- “Chưa quan sát thấy…” tốt hơn “Không có…”.
- “Đã kiểm tra 3/5 partition…” tốt hơn “Data ổn”.

## 4. Tóm tắt impact rõ ràng và có đơn vị

Một status update phải nói được điều gì xảy ra với người dùng hoặc nghiệp vụ, không chỉ nêu trạng thái hạ tầng.

### 4.1. Impact statement gồm bốn phần

1. **Journey/operation:** người dùng đang làm gì?
2. **Outcome:** kết quả mong đợi và thực tế khác nhau thế nào?
3. **Scope:** service, region, tenant, client hoặc cohort nào?
4. **Magnitude/trend:** tỷ lệ, số lượng, thời gian và xu hướng?

Ví dụ:

> “Tại region A, logical checkout completion giảm còn 82% trong cửa sổ 09:25–09:30 UTC, so với baseline 99,5%. Web checkout bị ảnh hưởng; mobile scope chưa xác định. Completion đã tăng từ 68% ở snapshot trước.”

### 4.2. Dùng đúng mẫu số

Phân biệt:

- Request attempts.
- Logical operations.
- Unique users/accounts.
- Orders/payments.
- Tenants.
- Queue messages/jobs.

Ví dụ, 3.000 request attempts có thể đến từ 1.000 logical operations do retry. Không viết “3.000 khách hàng bị ảnh hưởng”.

### 4.3. Nêu baseline và cửa sổ

Con số 95% thành công không có nghĩa tốt nếu baseline là 99,99%; 1% error có thể rất nghiêm trọng ở một giao dịch tài chính. Nếu có thể, ghi:

- Giá trị hiện tại.
- Baseline hoặc SLO target.
- Time window.
- Numerator/denominator.
- Xu hướng so với snapshot trước.

Nếu baseline chưa đáng tin, đừng tự tạo. Nêu metric và giới hạn quan sát.

### 4.4. Tách confirmed, likely, unknown

| Nhóm | Ví dụ |
|---|---|
| Confirmed affected | Web checkout region A, business completion giảm |
| Likely affected | Payment status, pending operations tăng |
| Checked unaffected | Order history read trong region B, theo synthetic và business metric của cửa sổ cụ thể |
| Unknown | Mobile legacy, tenant-level distribution |

Không chuyển “không có alert” thành “unaffected”.

## 5. Mô tả trạng thái incident chính xác

Trạng thái incident phụ thuộc lifecycle của tổ chức. Các nhãn dưới đây là ví dụ; dùng status chính thức của incident system.

| Trạng thái | Ý nghĩa trong bản cập nhật |
|---|---|
| Declared | Incident đã được mở/declare và đang được điều phối |
| Investigating | Đang xác minh impact, scope và failure domain |
| Mitigating | Đang áp dụng hoặc kiểm chứng biện pháp giảm thiểu |
| Monitoring | Impact đã giảm/mitigation có hiệu lực; đang theo dõi recovery gates |
| Resolved | Đạt điều kiện resolved theo policy và IC/authority xác nhận |
| Closed | Quy trình đóng incident đã hoàn tất nếu hệ thống tách bước này |

### 5.1. Trạng thái incident khác trạng thái dịch vụ

Một incident có thể đang Monitoring trong khi:

- API availability đã bình thường.
- Queue còn backlog.
- Payment operations còn pending.
- Data reconciliation chưa xong.
- Một số tenant chưa được xác minh.

Ghi riêng trạng thái dịch vụ và residual work. Đừng dùng một nhãn “green” để đại diện cho mọi business outcome.

### 5.2. Không tự suy ra SEV

Nêu severity chỉ khi IC hoặc role được ủy quyền đã xác định theo policy. Nếu chưa có, ghi “severity pending IC assessment” hoặc cách diễn đạt tương đương. Đừng gán mức SEV chỉ từ số lỗi kỹ thuật.

## 6. Mô tả mitigation theo trạng thái thực tế

Một trong những nguồn gây hiểu nhầm lớn nhất là dùng “đã làm” cho một hành động chưa có hiệu lực.

| Trạng thái hành động | Ý nghĩa | Ví dụ câu chữ |
|---|---|---|
| Proposed | Đang đề xuất | “Đề xuất giảm canary đang chờ IC quyết định.” |
| Approved | Đã được authority phê duyệt | “IC phê duyệt giảm canary về 5%.” |
| Requested/applied | Lệnh đã gửi hoặc controller đã nhận | “Controller đã nhận yêu cầu giảm traffic.” |
| Effective | Runtime/traffic thực tế đã thay đổi | “Traffic serving revision v2 giảm về 5% theo telemetry.” |
| Verified | Kết quả đạt tiêu chí đã định | “Completion phục hồi trong cohort sau mitigation; đang theo dõi thêm.” |

### 6.1. Nêu cả tác dụng và tác dụng phụ

Ví dụ:

> “Giảm concurrency của Reporting đã làm database connection wait giảm. Reporting freshness tạm thời chậm hơn; queue age đang được theo dõi.”

Một mitigation có thể cải thiện một SLI và làm một SLI khác xấu đi. Status update phải thể hiện trade-off quan trọng để IC và stakeholder hiểu residual impact.

### 6.2. Không tuyên bố hiệu quả chỉ từ lệnh

Nếu lệnh rollback thành công ở control plane nhưng runtime chưa reload, hãy ghi:

> “Rollback request đã được chấp nhận; chưa xác nhận toàn bộ instance và traffic đã chuyển về revision trước.”

Nếu mitigation đã có hiệu lực nhưng business outcome chưa xác nhận:

> “Traffic đã được chuyển khỏi revision lỗi; đối soát payment và completion vẫn đang tiếp tục.”

## 7. Nêu việc đang làm và quyết định cần hỗ trợ

Một bản cập nhật chỉ kể tình hình mà không nêu next step sẽ khó giúp người nhận hành động.

Mỗi action quan trọng nên có:

- Việc cần làm.
- Owner/role.
- Trạng thái.
- Kết quả mong đợi hoặc câu hỏi cần trả lời.
- Thời hạn/trigger cập nhật.
- Decision needed nếu đang chờ phê duyệt.

Ví dụ:

| Workstream | Owner | Trạng thái | Kết quả cần có |
|---|---|---|---|
| So sánh revision v1/v2 | Checkout Technical Lead | In progress | Xác định cohort và error signature |
| Đối soát payment pending | Payment Owner | In progress | Final state cho logical operations |
| Kiểm tra DB connection saturation | Platform DB Owner | In progress | Scope theo client/shard |
| Customer/support wording | Support Lead + IC | Draft | Message được duyệt theo facts |

Tránh ghi “Engineering đang điều tra” nếu có thể nêu rõ workstream và owner.

## 8. Nêu unknowns có chủ đích

Unknown không phải dấu hiệu của một bản cập nhật yếu. Che giấu unknown mới khiến người đọc hiểu sai.

Một unknown hữu ích cần:

- Câu hỏi cụ thể.
- Lý do chưa thể kết luận.
- Owner đang xác minh.
- Bằng chứng cần có.
- Khi nào sẽ cập nhật.

Ví dụ:

| Unknown | Owner | Bằng chứng cần có | Cập nhật |
|---|---|---|---|
| Có bao nhiêu unique users bị ảnh hưởng? | Product Analytics | Deduplicated user cohort | Snapshot kế tiếp |
| 70 payment operations đã capture chưa? | Payment Owner | Provider/ledger reconciliation | Khi đối soát xong |
| Mobile legacy có cùng lỗi không? | Mobile On-call | Client-version SLI | Bản cập nhật tiếp |
| DB quota change có liên quan? | Platform IC | Change audit và effective time | Sau khi xác minh |

Không ghi unknown chung chung như “root cause unknown” nếu có thể nêu phần cụ thể hơn.

## 9. Chọn mức chi tiết theo người đọc

Các nhóm có nhu cầu khác nhau, nhưng mọi bản cập nhật phải dựa trên cùng một tập facts đã xác nhận.

| Người đọc | Cần biết | Nên tránh |
|---|---|---|
| IC | Impact, scope, trend, risk, mitigation, decision, owner | Log dài không có kết luận |
| Technical responders | Error signature, dependency, revision, telemetry, test/next action | Tuyên bố business impact không có nguồn |
| Lãnh đạo | Business consequence, phạm vi, xu hướng, quyết định/nguồn lực cần thiết | Chi tiết stack trace và thuật ngữ không cần thiết |
| Support/Customer Operations | User symptom, scope đã xác nhận, workaround được duyệt, next update | Root cause suy đoán hoặc hứa thời gian chưa chắc |
| Product/Business owner | Journey, tenant/cohort, transaction state, deadline, trade-off | Chỉ số hạ tầng không liên hệ outcome |
| Security/Privacy/Data owner | Data class, actor/object/time, evidence location, containment | PII/secret trong kênh không phù hợp |

### 9.1. Một bộ facts, nhiều cách trình bày

Ví dụ cùng một snapshot:

- **Technical:** “Checkout v2 cohort region A có timeout tăng; serving share đã giảm về 5%; DB connection wait đang giảm; payment reconciliation còn 70 unknown.”
- **Leadership:** “Tạo đơn tại region A đã cải thiện sau khi giới hạn rollout. Một số giao dịch vẫn đang được đối soát; đội Payment và Platform đang xử lý.”
- **Support:** “Một số khách hàng tại region A có thể chưa thấy trạng thái đơn cuối cùng. Hãy dùng quy trình tra cứu đã duyệt và không hướng dẫn gửi lại giao dịch đang pending.”

Facts không thay đổi; độ sâu và cách diễn đạt thay đổi theo quyết định người đọc cần đưa ra.

## 10. Duy trì một nguồn thông tin chuẩn

Trong incident nhiều kênh, cần một canonical incident record hoặc channel được tổ chức chỉ định.

### 10.1. Source of truth nên chứa

- Incident ID, severity/status và IC.
- Latest status update cùng snapshot timestamp.
- Impact statement và scope đã xác nhận.
- Timeline và action/decision log.
- Evidence links và data limitations.
- Workstream owners và next update.
- Related incidents/changes.
- Recovery gates và residual risk.

Các kênh chat, bridge hoặc email có thể phân phối bản tóm tắt, nhưng cần dẫn về nguồn chuẩn.

### 10.2. Tránh nhiều phiên bản cạnh tranh

- Chỉ định người/role phát hành status update chính thức.
- IC hoặc delegate duyệt những thay đổi về severity, impact và mitigation.
- Scribe duy trì timeline/action log.
- Technical leads cung cấp facts và evidence.
- Các nhóm khác dẫn lại canonical update thay vì tự viết trạng thái khác.

Không phải mọi câu trả lời trong chat đều cần approval; nhưng một status statement được coi là chính thức phải có owner và nguồn chuẩn.

### 10.3. Khi kênh chính không hoạt động

Dùng fallback channel theo policy và ghi rõ:

- Vì sao chuyển kênh.
- Incident ID và link tới bản ghi thay thế.
- Ai đang điều phối.
- Cách đồng bộ lại khi kênh chính phục hồi.

Không để hai kênh tiếp tục phát status khác nhau mà không có chỉ dẫn canonical.

## 11. Chọn cadence và trigger cho lần cập nhật tiếp theo

Cadence cần phù hợp mức độ incident, tốc độ thay đổi impact và nhu cầu stakeholder. Không có một chu kỳ cố định đúng cho mọi tổ chức.

### 11.1. Cập nhật theo thời gian

Ví dụ, policy có thể quy định một nhịp ngắn cho incident nghiêm trọng và nhịp dài hơn cho incident ổn định. Hãy tuân thủ cadence chính thức của tổ chức; nếu chưa có, IC xác định nhịp phù hợp và thông báo rõ.

### 11.2. Cập nhật theo sự kiện

Không chờ đến giờ cập nhật kế tiếp khi có thay đổi quan trọng:

- Impact lan sang service, region hoặc tenant mới.
- Severity thay đổi.
- Mitigation được phê duyệt, có hiệu lực hoặc thất bại.
- Data/security/safety risk mới được phát hiện.
- Có quyết định cần stakeholder hỗ trợ.
- Một giả thuyết quan trọng được xác nhận hoặc bác bỏ.
- Recovery gate đạt hoặc không đạt.
- Kênh/owner/IC thay đổi.

### 11.3. Nêu trước thời điểm cập nhật tiếp

Ví dụ:

> “Cập nhật tiếp theo lúc 09:45 UTC, hoặc sớm hơn nếu payment reconciliation xác nhận duplicate capture.”

Cách viết này cho người đọc biết lúc nào nên chờ thông tin mới và sự kiện nào sẽ kích hoạt update sớm.

## 12. So sánh với bản cập nhật trước

Status update nên tập trung vào **điều gì mới hoặc thay đổi** để người đọc không phải đọc lại toàn bộ lịch sử.

Nêu rõ:

- Impact tăng/giảm/không đổi.
- Scope được mở rộng/thu hẹp/đã xác nhận.
- Mitigation mới và trạng thái thực tế.
- Hypothesis được củng cố/bác bỏ.
- Owner hoặc decision thay đổi.
- Unknown nào đã được giải đáp.
- Residual risk còn lại.

Ví dụ:

> “So với 09:15 UTC: completion tăng từ 68% lên 91% tại region A sau khi canary giảm về 5%. Payment pending giảm từ 70 xuống 24 logical operations; 24 trường hợp còn lại đang đối soát. Mobile scope vẫn chưa xác nhận.”

Nếu không có thay đổi:

> “Impact và scope không thay đổi so với snapshot 09:30 UTC. Không có mitigation mới; Payment reconciliation vẫn đang chạy. Bản cập nhật tiếp theo lúc 10:00 UTC.”

Không tạo cảm giác có tiến triển bằng cách thay đổi câu chữ nhưng không có dữ liệu mới.

## 13. Viết ngắn nhưng không làm mất ý nghĩa

Một status update thường có thể gói trong 5–8 dòng:

1. Incident/status/as-of.
2. Impact và scope.
3. Trend hoặc so sánh với snapshot trước.
4. Mitigation và kết quả thực tế.
5. Unknown/risk.
6. Next action/owner.
7. Next update.

### 13.1. Ưu tiên động từ cụ thể

| Mơ hồ | Cụ thể |
|---|---|
| “Đang xử lý” | “Payment Owner đang đối soát 24 logical operations pending.” |
| “Đã triển khai giải pháp” | “Traffic serving revision v2 đã giảm về 5%.” |
| “Tình hình tốt hơn” | “Completion tăng từ 68% lên 91% trong hai cửa sổ 5 phút liên tiếp.” |
| “Sắp xong” | “Còn bước đối soát ledger và kiểm tra freshness của report; chưa xác nhận thời điểm kết thúc.” |
| “Không có vấn đề khác” | “Chưa phát hiện impact khác trong các dashboard đã kiểm tra đến 09:30 UTC.” |

### 13.2. Dùng thuật ngữ nhất quán

Nếu metric là logical operations, luôn gọi như vậy. Không lúc gọi là request, lúc gọi là user. Nếu trạng thái là pending/unknown, đừng đổi thành failed trong bản dành cho lãnh đạo.

### 13.3. Tránh chữ viết tắt không cần thiết

Người đọc không thuộc đội kỹ thuật có thể không hiểu p95, DLQ, LSN hoặc canary. Khi cần dùng, giải thích ngắn:

> “Queue age (tuổi của message lâu nhất chưa xử lý) đang ở mức 18 phút.”

## 14. Mẫu status update tiêu chuẩn

Mẫu dưới đây có thể sao chép vào incident record. Bỏ trường không áp dụng và ghi unknown thay vì để người đọc tự đoán.

```text
INCIDENT STATUS — [INCIDENT ID]
Status / Severity: [official status] / [policy severity or pending]
As of: [YYYY-MM-DD HH:MM UTC]
Incident Commander: [role/name per approved channel]

SUMMARY
[One or two sentences describing current state and most important change.]

CONFIRMED IMPACT
- Service / journey:
- Confirmed scope:
- Magnitude + unit + time window:
- Trend vs previous update:
- Likely / unknown scope:

MITIGATION AND RESPONSE
- Effective mitigation:
- Result verified so far:
- Work in progress (owner):
- Decision/support needed:

RISKS AND UNKNOWNS
- [Risk or unknown] — [owner / evidence needed]

NEXT UPDATE
[Time or event trigger] — [responsible role]

CANONICAL RECORD
[Approved incident record/channel reference]
```

## 15. Ví dụ status update theo các giai đoạn

Các ví dụ dưới đây dùng dữ liệu giả định để minh họa cách diễn đạt. Không sao chép số liệu hoặc incident ID vào môi trường thật.

### 15.1. Giai đoạn vừa declare

> **INC-EXAMPLE-003 — Investigating — As of 09:15 UTC**
>
> Checkout production đang suy giảm ở region A. Business SLI ghi nhận logical checkout completion giảm từ baseline 99,5% xuống 68% trong cửa sổ 09:10–09:15 UTC. Web cohort đã xác nhận bị ảnh hưởng; mobile scope chưa rõ. IC đã nhận điều phối; Checkout và Platform đang kiểm tra revision rollout cùng database dependency. Chưa xác định root cause. Cập nhật tiếp theo lúc 09:30 UTC hoặc sớm hơn nếu scope thay đổi.

Điểm tốt:

- Có trạng thái, snapshot và impact.
- Có metric, baseline, window và scope.
- Nêu owner/workstream.
- Không suy đoán root cause.

### 15.2. Giai đoạn đang mitigating

> **INC-EXAMPLE-003 — Mitigating — As of 09:30 UTC**
>
> Checkout completion tại region A tăng từ 68% lên 91% sau khi traffic serving revision v2 được giảm về 5%; hiệu lực được xác nhận qua routing telemetry. 24 payment operations vẫn pending/unknown và đang được Payment Owner đối soát. Database connection wait đang giảm; chưa đủ bằng chứng kết luận database là nguyên nhân duy nhất. IC tiếp tục theo dõi completion, ledger reconciliation và queue age. Cập nhật tiếp theo lúc 09:45 UTC.

Điểm tốt:

- Mô tả hành động và hiệu lực.
- Có kết quả đo.
- Nêu residual work.
- Không tuyên bố incident đã resolved.

### 15.3. Giai đoạn monitoring

> **INC-EXAMPLE-003 — Monitoring — As of 10:00 UTC**
>
> Checkout completion đã trở lại 99,4% trong ba cửa sổ 5 phút liên tiếp tại region A, gần baseline 99,5%. Payment Owner đã đối soát 24/24 logical operations pending; mỗi operation có final state phù hợp giữa provider và ledger. Queue age đang trở về ngưỡng vận hành. Mobile scope vẫn chưa có đủ telemetry để xác nhận hoàn toàn unaffected. IC đang theo dõi các recovery gates trước khi chuyển trạng thái theo policy. Cập nhật tiếp theo lúc 10:15 UTC.

Điểm tốt:

- Có bằng chứng business và data integrity.
- Scope unknown vẫn được giữ rõ.
- Trạng thái monitoring không bị gọi nhầm là closed.

### 15.4. Giai đoạn resolved

> **INC-EXAMPLE-003 — Resolved — As of 10:30 UTC**
>
> Theo xác nhận của IC, Checkout đã đạt recovery criteria tại các cohort nằm trong phạm vi incident. Completion duy trì trong baseline qua cửa sổ theo dõi đã quy định; payment reconciliation hoàn tất và queue backlog đã xử lý. Không còn operation pending trong tập đã kiểm tra. Phần mobile region B được ghi nhận là chưa quan sát thấy impact trong telemetry có sẵn, với giới hạn coverage đã nêu trong incident record. Các follow-up về retry budget và rollout guardrail đã được giao owner trong record. Incident được chuyển Resolved theo policy.

Chỉ dùng trạng thái Resolved khi IC/authority xác nhận và các recovery gates cần thiết đã đạt.

## 16. Ví dụ theo nhóm người đọc

### 16.1. Cập nhật cho technical responders

> Checkout v2 cohort tại region A vẫn có timeout cao hơn v1. Serving share v2 đã giảm về 5% và được xác nhận qua routing telemetry. Database connection wait giảm nhưng chưa về baseline. Payment reconciliation còn 24 logical operations pending. Checkout TL đang so sánh trace theo revision; Platform DB Owner kiểm tra pool/shard saturation. Chưa có root cause được xác nhận.

### 16.2. Cập nhật cho lãnh đạo

> Tạo đơn tại region A đã cải thiện đáng kể sau khi giới hạn rollout. Một số giao dịch vẫn cần đối soát để xác nhận trạng thái cuối cùng. Đội Checkout, Payment và Platform đang phối hợp; IC tiếp tục theo dõi tiêu chí phục hồi. Chưa có xác nhận về nguyên nhân cuối cùng hoặc thời điểm kết thúc.

### 16.3. Cập nhật cho Support/Customer Operations

> Một số khách hàng sử dụng web checkout tại region A có thể gặp timeout hoặc chưa thấy trạng thái đơn cuối cùng. Hãy tra cứu theo quy trình đã duyệt trước khi hướng dẫn khách gửi lại giao dịch. Payment Operations đang đối soát các trường hợp pending. Dùng nội dung hỗ trợ đã được IC/Support Lead phê duyệt; bản cập nhật tiếp theo dự kiến lúc 09:45 UTC.

### 16.4. Cập nhật cho Product/Business owner

> Web checkout region A đang phục hồi; completion đạt 91% trong snapshot 09:25–09:30 UTC, so với 68% ở snapshot trước. 24 logical payment operations còn pending/unknown. Chưa xác định tenant-level distribution; Product Analytics đang kiểm tra cohort. Cần xác nhận ưu tiên business nếu queue reconciliation kéo dài tới cutoff.

### 16.5. Cập nhật cho Security/Data owner

> Có dấu hiệu state mismatch giữa order và provider response trong một tập payment operations. Hiện chưa có bằng chứng xác nhận unauthorized mutation; 24 operation còn pending reconciliation. Evidence references được lưu trong restricted store. Payment Owner xác minh final state; Security/Data Owner được đề nghị đánh giá access/audit scope nếu xuất hiện thêm evidence.

## 17. Những điều không nên đưa vào status summary

Status summary là bản tóm tắt có chọn lọc. Không đưa vào nếu không phục vụ quyết định người đọc:

- Stack trace dài hoặc log thô.
- Toàn bộ danh sách giả thuyết chưa được xếp hạng.
- PII, token, credential, private key hoặc raw payment data.
- Tên cá nhân bị quy trách nhiệm.
- Số liệu không có đơn vị, mẫu số hoặc cửa sổ.
- Thời gian phục hồi dự đoán khi chưa có cơ sở.
- Cam kết khách hàng/pháp lý chưa được duyệt.
- Chi tiết điều tra có quyền truy cập hạn chế.

Nếu người đọc cần bằng chứng sâu hơn, cung cấp link/ID tới canonical record hoặc restricted evidence store.

## 18. Sửa thông tin sai hoặc đã lỗi thời

Một status update có thể cần sửa khi:

- Số liệu được tính lại hoặc phát hiện sai mẫu số.
- Scope thay đổi sau khi có telemetry mới.
- Mitigation không có hiệu lực như thông báo trước.
- Một giả thuyết bị bác bỏ.
- Thời điểm hoặc trạng thái action được xác minh khác.
- Người đọc hiểu nhầm từ ngữ gây ra quyết định sai.

### 18.1. Nguyên tắc correction

1. Giữ lại bản cũ hoặc lịch sử chỉnh sửa theo cơ chế incident record.
2. Ghi rõ phần nào sai hoặc đã lỗi thời.
3. Nêu giá trị đúng, nguồn và snapshot time mới.
4. Giải thích tác động đến quyết định đã đưa ra nếu có.
5. Gửi correction tới cùng nhóm người đã nhận thông tin sai nếu thông tin đó quan trọng.
6. Cập nhật canonical source và dẫn lại từ các kênh phân phối.

Ví dụ:

> **Correction — 09:42 UTC:** Bản cập nhật 09:30 ghi 24 payment operations pending. Sau khi loại 6 retry attempts trùng logical IDs, số đúng là 18 logical operations pending/unknown. Đây là số logical operations, không phải số khách hàng. Payment Owner đang đối soát 18 trường hợp; impact statement và action plan được cập nhật trong incident record.

Không âm thầm sửa số liệu quan trọng mà không thông báo người đã nhận bản cũ.

### 18.2. Phân biệt correction với update mới

- **Correction:** thông tin cũ sai hoặc gây hiểu nhầm.
- **New update:** thông tin cũ đúng tại snapshot đó, nhưng trạng thái đã thay đổi sau đó.

Nêu rõ loại thay đổi để người đọc hiểu lịch sử.

## 19. Quản lý thông tin chưa chắc chắn và thời gian phục hồi

Một câu hỏi thường gặp là “bao giờ xong?”. Nếu chưa có cơ sở, không đưa ra ETA giả.

Có thể trả lời:

> “Chưa có ETA đáng tin cậy. Đội đang hoàn tất đối soát payment và kiểm tra recovery gates; bản cập nhật tiếp theo lúc 10:00 UTC.”

Nếu có khoảng dự kiến từ owner:

> “Payment Owner ước tính cần thêm 20–30 phút để hoàn tất reconciliation; đây là estimate, không phải cam kết thời điểm đóng incident.”

### 19.1. Nêu điều kiện thay vì đoán giờ

Ví dụ:

- Khi completion duy trì trên ngưỡng SLO qua cửa sổ theo dõi.
- Khi toàn bộ logical operations trong phạm vi được đối soát.
- Khi queue backlog trở lại ngưỡng và oldest age đạt mục tiêu.
- Khi Security/Data Owner hoàn tất kiểm tra phạm vi bắt buộc.

Recovery gate giúp người đọc hiểu “còn thiếu gì” thay vì chỉ chờ một mốc giờ.

## 20. Tránh mâu thuẫn giữa các kênh

Một incident có thể có bridge call, chat channel, ticket, dashboard và status page nội bộ. Dùng cùng một cấu trúc dữ kiện:

- Incident ID và snapshot time.
- Current status và severity do IC xác nhận.
- Impact statement đã thống nhất.
- Mitigation state và residual risk.
- Unknowns, owner và next update.
- Canonical record link.

### 20.1. Quy trình phát hành

```mermaid
flowchart TD
    A["Technical/service owners cung cấp facts"] --> B["Scribe cập nhật timeline, impact và action log"]
    B --> C["IC xác nhận status, priority và decision"]
    C --> D["Comms/incident update owner viết bản tóm tắt"]
    D --> E["Kiểm tra evidence, scope, timestamp và wording"]
    E --> F["Publish vào canonical incident record/channel"]
    F --> G["Phân phối bản phù hợp tới stakeholder nội bộ"]
    G --> H["Ghi next update time hoặc event trigger"]
    H --> I["Đối chiếu thay đổi ở snapshot tiếp theo"]
```

Quy trình cụ thể phụ thuộc tổ chức; trong incident nhỏ, một người có thể kiêm nhiều vai trò. Dù vậy, nguồn facts, quyền xác nhận status và người phát hành phải rõ.

### 20.2. Khi có bất đồng về facts

- Không bỏ phiếu để quyết định số liệu đúng.
- Xác định nguồn gốc, query, time window và sampling.
- Ghi rõ hai quan sát khác nhau và lý do có thể khác.
- Giao owner phân xử theo system of record hoặc metric owner.
- Dùng câu chữ thận trọng cho tới khi giải quyết.

Ví dụ:

> “Gateway error rate là 4,2%; business completion giảm 18%. Hai metric có mẫu số và cửa sổ khác nhau, vì vậy chưa thể so sánh trực tiếp. Service owner đang đối chiếu logical operations.”

## 21. Những lỗi thường gặp khi tóm tắt hiện trạng

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Dùng hypothesis làm root cause | Điều tra và quyết định bị dẫn sai | Gắn nhãn suspected/under investigation |
| Thiếu as-of timestamp | Người đọc không biết số liệu còn mới không | Ghi snapshot và time window |
| Gọi request là user | Sai magnitude | Ghi đúng logical operation/request/user |
| Nói “đã rollback” khi mới gửi lệnh | Người đọc tưởng mitigation đã có hiệu lực | Tách requested, effective và verified |
| Chỉ báo API xanh | Bỏ sót payment/data/queue residual | Báo business và integrity recovery gates |
| Dùng “không ảnh hưởng” khi thiếu telemetry | Che giấu unknown scope | Dùng checked unaffected hoặc unknown |
| Không so với snapshot trước | Khó biết tình hình tăng hay giảm | Nêu delta có nguồn |
| Nói “đang xử lý” không có owner | Không ai chịu trách nhiệm rõ | Gắn workstream, owner và next update |
| Đưa quá nhiều log | Người đọc bỏ lỡ điều quan trọng | Đưa summary và evidence link |
| Nhiều nhóm tự phát hành status khác nhau | Mất niềm tin và gây quyết định xung đột | Dùng canonical source và update owner |
| Không sửa bản tin sai | Thông tin cũ tiếp tục được sử dụng | Correction có dấu vết và phân phối lại |
| ETA không có cơ sở | Tạo kỳ vọng sai | Nêu recovery gates và next update |
| Dùng thuật ngữ không giải thích | Stakeholder hiểu sai | Dùng từ đơn giản hoặc giải thích |
| Không nêu residual risk | Đóng incident quá sớm | Ghi unknowns và monitoring criteria |
| Dùng số liệu không độc lập như xác nhận chéo | Confidence bị thổi phồng | Ghi data lineage và nguồn |
| Không cập nhật khi severity đổi | Stakeholder dùng priority cũ | Đồng bộ status theo IC/policy |

## 22. Bài tập tình huống

**Tình huống A — Rollback request đã được nhận.** Controller báo nhận lệnh, nhưng serving revision chưa thay đổi.

*Yêu cầu:* Viết status update phân biệt requested và effective; nêu owner xác minh traffic.

**Tình huống B — API phục hồi, payment còn pending.** Error rate về baseline nhưng 18 logical operations chưa có final state.

*Yêu cầu:* Nêu technical recovery và residual payment risk; không ghi Resolved.

**Tình huống C — Scope chỉ xác nhận ở một region.** Region A lỗi, region B không có telemetry.

*Yêu cầu:* Tách confirmed affected và unknown; tránh câu “toàn cầu” hoặc “region B không bị ảnh hưởng”.

**Tình huống D — Root cause còn tranh luận.** Checkout v2 và shared DB đều có evidence tương quan.

*Yêu cầu:* Tóm tắt facts và hypotheses; không chọn một nguyên nhân khi chưa đủ bằng chứng.

**Tình huống E — Metric thay đổi sau khi khử trùng lặp.** Bản trước ghi 24 pending; sau dedupe còn 18 logical operations.

*Yêu cầu:* Viết correction, nói rõ metric cũ sai ở đâu, giá trị mới và quyết định nào cần cập nhật.

**Tình huống F — Lãnh đạo hỏi ETA.** Technical team chưa biết thời gian phục hồi.

*Yêu cầu:* Trả lời trung thực, nêu recovery gates và mốc cập nhật tiếp.

**Tình huống G — Support cần hướng dẫn.** Một số khách hàng không rõ order đã tạo chưa.

*Yêu cầu:* Viết bản dành cho Support với hành động đã duyệt; không khuyến khích retry khi trạng thái pending.

**Tình huống H — Mitigation giảm tải nhưng làm report chậm.**

*Yêu cầu:* Nêu tác dụng chính và side effect; chỉ rõ owner và cách theo dõi freshness.

**Tình huống I — Incident chuyển Monitoring.** Completion đạt baseline nhưng mobile cohort chưa xác minh.

*Yêu cầu:* Nêu điều đã phục hồi, unknown còn lại và recovery gate trước khi Resolved.

**Tình huống J — Hai dashboard không khớp.** Gateway error rate 4,2%, business completion giảm 18%.

*Yêu cầu:* Nêu hai nguồn, khác biệt mẫu số/time window và owner đối chiếu.

**Tình huống K — Security trigger mới xuất hiện.** Audit phát hiện một actor sửa record ngoài tenant.

*Yêu cầu:* Cập nhật risk và escalation theo kênh hạn chế; không đưa PII/secret vào bản chung.

**Tình huống L — Không có thay đổi giữa hai snapshot.**

*Yêu cầu:* Viết update ngắn nói rõ impact không đổi, workstream vẫn chạy và next update.

## 23. Checklist trước khi phát hành status update

**Snapshot và impact**

- [ ] Có incident ID, status/severity chính thức nếu đã được xác nhận.
- [ ] Có as-of timestamp và timezone.
- [ ] Có service/journey, scope và business consequence.
- [ ] Số liệu có unit, numerator/denominator, time window và baseline nếu có.
- [ ] Trend so với snapshot trước được hỗ trợ bằng dữ liệu.

**Độ tin cậy**

- [ ] Facts, estimates, hypotheses và unknowns được phân biệt.
- [ ] Mỗi mệnh đề quan trọng có nguồn phù hợp.
- [ ] Không gọi correlation là root cause.
- [ ] Không biến missing telemetry thành unaffected.
- [ ] Giới hạn sampling, ingestion delay và scope được nêu khi có ảnh hưởng.

**Response state**

- [ ] Mitigation được phân biệt proposed/approved/applied/effective/verified.
- [ ] Kết quả và side effects quan trọng được ghi.
- [ ] Residual risk và unknown có owner.
- [ ] Decision/support cần thiết được nêu rõ.
- [ ] Next update có thời gian hoặc event trigger.

**Consistency và an toàn**

- [ ] Dùng canonical incident record/channel.
- [ ] Nội dung phù hợp audience nhưng facts nhất quán.
- [ ] Status/impact/mitigation đã được đúng owner/IC xác nhận.
- [ ] Correction quan trọng được phát hành có dấu vết.
- [ ] Không có secret, token, private key, PII hoặc raw payment data trong kênh không phù hợp.

## Ghi nhớ

**Status update tốt là snapshot trung thực về impact, hành động và điều còn chưa biết tại một thời điểm cụ thể.** Ghi as-of và time window; mô tả impact bằng journey, scope và đơn vị đúng; phân biệt confirmed facts với estimates, hypotheses và unknowns; nói rõ mitigation đã có hiệu lực hay mới được đề xuất; gắn next action với owner và next update.

Giữ một nguồn thông tin chuẩn, điều chỉnh mức chi tiết theo người đọc nhưng không thay đổi facts, cập nhật khi có sự kiện quan trọng và sửa sai có dấu vết. Không tuyên bố root cause, recovery, data safety hoặc ETA vượt quá bằng chứng. Khi người đọc hiểu đúng hiện trạng và biết bước tiếp theo, status update đã thực hiện đúng vai trò của nó trong Incident Command.
