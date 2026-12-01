# Chia sẻ báo cáo sau sự cố với mức chi tiết và phạm vi phù hợp

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Giải thích mục đích của báo cáo sau sự cố và phân biệt báo cáo công khai, báo cáo riêng cho khách hàng, phụ lục kỹ thuật cho partner và bản phân tích nội bộ.
2. Xác định audience, mục đích sử dụng, phạm vi dịch vụ/tenant/thời gian và quyền tiếp cận trước khi chọn nội dung cần chia sẻ.
3. Trình bày timeline, impact, response, recovery, nguyên nhân gốc và yếu tố góp phần theo mức bằng chứng; phân biệt fact, inference, hypothesis và nội dung chưa kết luận.
4. Chọn mức chi tiết phù hợp để người nhận hiểu điều đã xảy ra, điều đã được khắc phục, rủi ro còn lại và hành động tiếp theo.
5. Bảo vệ dữ liệu cá nhân, bí mật khách hàng, credential, security-sensitive detail, thông tin hợp đồng và dữ liệu của bên thứ ba khi soạn báo cáo.
6. Thực hiện redaction/minimization có kiểm soát, giữ nguyên ý nghĩa trọng yếu và tránh biến việc bảo vệ thông tin thành che giấu tác động có liên quan.
7. Thiết lập quy trình technical, business, Security/Privacy, Legal/Compliance và Comms review; phê duyệt đúng authority, version, audience và kênh.
8. Phân phối báo cáo an toàn, xác minh recipient, quản lý NDA/access, version, retention, correction và lịch sử audit.
9. Trả lời câu hỏi sau sự cố, xử lý yêu cầu chi tiết hơn và cập nhật báo cáo khi phát hiện mới làm thay đổi kết luận.
10. Đánh giá chất lượng báo cáo, chuyển remediation thành hành động có owner và tiêu chí nghiệm thu, đồng thời duy trì postmortem không đổ lỗi.

Bài thuộc chương **Truyền thông bên ngoài** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục; đồng thời phát triển truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào **chia sẻ báo cáo sau sự cố với mức chi tiết, phạm vi và quyền truy cập phù hợp cho từng nhóm người nhận**.

> **Nguyên tắc:** Một báo cáo phải trung thực về tác động, những gì tổ chức đã biết, những gì chưa thể kết luận và các cải tiến cần thực hiện. Mức chi tiết thay đổi theo audience và quyền truy cập; sự thật trọng yếu không được bóp méo khi rút gọn hoặc redaction.

Tên dịch vụ, incident ID, mốc giờ, số liệu, khách hàng, tổ chức và ví dụ trong bài là **giả định phục vụ đào tạo**. Không xem nội dung là tư vấn pháp lý, policy phân loại dữ liệu hoặc cam kết công bố mặc định. Nghĩa vụ thông báo, quyền chia sẻ, thời hạn lưu giữ và phê duyệt thực tế phải theo hợp đồng, quy định áp dụng và authority của tổ chức.

---

## 1. Vì sao cần báo cáo sau sự cố?

Trong lúc incident diễn ra, status update tập trung vào tình trạng hiện tại, tác động và hành động người dùng cần làm. Sau khi dịch vụ ổn định, nhiều người cần một lời giải thích có cấu trúc hơn:
- Điều gì đã xảy ra?
- Ai hoặc hệ thống nào bị ảnh hưởng?
- Tổ chức phát hiện và phản ứng ra sao?
- Điều gì giúp khôi phục?
- Nguyên nhân nào đã được xác nhận?
- Điều gì còn chưa rõ?
- Tổ chức sẽ thay đổi điều gì để giảm khả năng tái diễn?

Báo cáo sau sự cố tạo cơ sở để khách hàng đánh giá tác động, partner điều chỉnh tích hợp, Support trả lời câu hỏi còn lại và tổ chức học từ sự kiện. Một báo cáo tốt tăng khả năng hiểu và tin cậy vì nó cho thấy facts, quyết định, giới hạn và trách nhiệm được trình bày có hệ thống.

### 1.1. Báo cáo sau sự cố khác status update

| Artifact | Mục đích | Nội dung điển hình |
| --- | --- | --- |
| **Status update** | Cung cấp trạng thái kịp thời trong incident | Impact hiện tại, state, workaround, next update. |
| **Recovery notice** | Xác nhận phạm vi đã phục hồi và việc còn mở | Recovery criteria, remaining work, customer guidance. |
| **Post-incident report** | Giải thích incident sau khi có đủ bằng chứng | Summary, impact, timeline, response, causes, remediation. |
| **Internal postmortem** | Học tập và cải tiến nội bộ | Technical details, contributing factors, decision context, systemic actions. |
| **Regulatory/contractual notification** | Đáp ứng nghĩa vụ theo quy định/hợp đồng | Nội dung, thời hạn, recipient và format theo authority chuyên trách. |

Một post-incident report có thể được tạo từ kết quả postmortem, nhưng không phải mọi phần của bản nội bộ đều phù hợp để chia sẻ bên ngoài.

### 1.2. Báo cáo không phải bản tự biện hộ

Báo cáo không nên chỉ liệt kê những gì tổ chức làm đúng hoặc đổ lỗi cho một cá nhân, vendor hay khách hàng. Mục đích là mô tả sự kiện, tác động, cách ứng phó, bằng chứng và cải tiến.

Không được giảm nhẹ tác động đã xác minh, né câu hỏi quan trọng bằng ngôn ngữ mơ hồ hoặc biến một giả thuyết có lợi thành kết luận. Cũng không cần công bố mọi chi tiết kỹ thuật nội bộ nếu chi tiết đó không giúp audience hiểu sự kiện và có thể tạo rủi ro.

### 1.3. Báo cáo có thể có nhiều phiên bản hợp lệ

Một bản public summary và một bản technical appendix cho partner có thể khác nhau về độ chi tiết. Chúng vẫn phải nhất quán về:
- Incident identity và khoảng thời gian.
- Phạm vi ảnh hưởng đã xác minh.
- Recovery state.
- Nguyên nhân/kết luận ở mức bằng chứng.
- Các hạn chế và điều chưa biết.
- Remediation đã cam kết công bố.
- Thời điểm và version của báo cáo.

## 2. Xác định audience, mục đích và phạm vi trước khi viết

Đừng bắt đầu bằng câu hỏi “báo cáo nên dài bao nhiêu?”. Hãy bắt đầu bằng “ai cần dùng báo cáo để quyết định điều gì?”.

### 2.1. Các audience thường gặp

| Audience | Mục đích | Mức chi tiết thường phù hợp |
| --- | --- | --- |
| Public/general users | Hiểu dịch vụ bị ảnh hưởng và tình trạng hiện tại | Tóm tắt impact, duration, recovery, cải tiến ở mức khái quát. |
| Affected customer | Hiểu tác động tới dịch vụ/tenant của họ và cách xử lý hậu quả | Scope theo customer, timeline liên quan, transaction/data follow-up, remediation liên quan. |
| Enterprise/account stakeholders | Đánh giá business continuity, nghĩa vụ và follow-up | Customer-specific impact, service commitments đã duyệt, owner, action dates. |
| Partner/API consumer | Điều chỉnh tích hợp và xử lý event/data liên quan | API/region, error semantics, callback/replay, technical timeline và actions. |
| Internal engineering/operations | Học kỹ thuật và sửa hệ thống | Evidence, architecture, logs references, decision context, detailed remediation. |
| Security/Privacy/Legal/Compliance | Đánh giá nghĩa vụ và rủi ro chuyên môn | Restricted details theo role và process chuyên biệt. |
| Leadership/governance | Hiểu business impact, risk, ownership và đầu tư cải tiến | Executive summary, systemic causes, risk reduction, action status. |

### 2.2. Mỗi audience cần một câu trả lời khác nhau

- Người dùng cuối muốn biết họ có bị ảnh hưởng và có cần hành động không.
- Enterprise customer muốn biết tenant, workload và cam kết hỗ trợ nào liên quan.
- Partner muốn biết API/event behavior và có cần thay đổi retry/replay.
- Engineering cần bằng chứng đủ để sửa nguyên nhân.
- Leadership cần hiểu rủi ro hệ thống và tiến độ giảm rủi ro.

Không gửi một bản kỹ thuật dài cho tất cả người dùng; cũng không dùng một bản tóm tắt quá chung cho partner cần điều chỉnh tích hợp.

### 2.3. Xác định scope báo cáo

Ghi rõ:
- Incident ID/title.
- Service/component.
- Region/availability zone.
- Tenant/customer segment.
- User journey/API.
- Thời điểm bắt đầu và kết thúc impact.
- Khoảng thời gian được phân tích.
- Các phần nằm ngoài scope.
- Những segment chưa đủ bằng chứng để kết luận.

Scope rõ giúp tránh việc khách hàng hiểu báo cáo về một component là báo cáo cho toàn bộ dịch vụ.

### 2.4. Phân biệt audience với recipient

Audience là nhóm có nhu cầu và quyền tiếp cận. Recipient là cá nhân/tổ chức cụ thể nhận tài liệu. Trước khi phát, cần xác minh recipient có thuộc audience, có quan hệ hợp đồng/quyền phù hợp và có được phép nhận các phụ lục đi kèm hay không.

## 3. Phân tầng báo cáo và mức chi tiết

Có thể thiết kế một bộ report gồm nhiều lớp, liên kết bằng cùng incident ID và report version.

### 3.1. Các lớp báo cáo

| Lớp | Tên | Nội dung |
| --- | --- | --- |
| **Tier 1** | Public summary | Tóm tắt sự kiện, impact đã xác minh, thời gian, recovery, bài học và cải tiến ở mức phù hợp. |
| **Tier 2** | Customer-specific report | Scope tenant/customer, tác động kinh doanh, timeline liên quan, case follow-up và remediation có liên quan. |
| **Tier 3** | Partner technical appendix | API/region, event delivery, retry/replay semantics, interface behavior và technical actions được phép chia sẻ. |
| **Tier 4** | Internal postmortem | Chi tiết kỹ thuật, evidence, decision context, hypotheses, architecture và action items nội bộ. |
| **Specialized annex** | Security/Privacy/Legal/Regulatory | Nội dung chuyên biệt do đúng function và authority kiểm soát. |

Không nhất thiết mọi incident đều cần đủ các lớp. Chọn những lớp phục vụ nhu cầu thực và nghĩa vụ.

### 3.2. Public summary

Nên gồm:
- Tóm tắt incident bằng ngôn ngữ dễ hiểu.
- Service/region/user journey bị ảnh hưởng.
- Khoảng thời gian ảnh hưởng nếu có cơ sở.
- Impact đã xác minh và giới hạn số liệu.
- Cách tổ chức phát hiện/ứng phó ở mức tổng quát.
- Phạm vi phục hồi.
- Các cải tiến có thể công bố.
- Hướng dẫn người dùng hoặc kênh liên hệ còn cần thiết.

Không đưa credential, topology nhạy cảm, exploit detail, dữ liệu cá nhân hoặc tenant-specific records.

### 3.3. Customer-specific report

Có thể bổ sung:
- Tenant và dịch vụ cụ thể.
- Tác động được xác minh cho customer đó.
- Timeline các sự kiện ảnh hưởng tenant.
- Transaction/case follow-up qua reference an toàn.
- Workaround và recovery liên quan.
- Remediation ảnh hưởng customer.
- Owner và next update.
- Giới hạn dữ liệu nếu không thể kết luận đầy đủ.

Chỉ chia sẻ tenant data cho contact đã xác minh và có quyền.

### 3.4. Partner technical appendix

Có thể bổ sung:
- API/endpoint/version/region.
- Error behavior và thời gian.
- Event/webhook delivery impact.
- Queue/backlog hoặc ordering behavior.
- Retry/backoff/idempotency guidance đã được duyệt.
- Interface changes và preventive action.
- Test/validation evidence đủ để partner điều chỉnh.

Không chia sẻ internal secrets, private topology, dữ liệu partner khác hoặc chi tiết có thể giúp khai thác hệ thống.

### 3.5. Internal postmortem

Bản nội bộ có thể chứa:
- Detailed timeline và source references.
- Architecture/dependency map.
- Alert, trace, log và change references.
- Hypotheses đã kiểm tra và kết quả.
- Decision context và coordination gaps.
- Contributing factors.
- Systemic remediation và owner.
- Nội dung restricted theo role.

Quyền truy cập nội bộ vẫn cần theo need-to-know; “internal” không có nghĩa mọi nhân viên đều được đọc.

## 4. Chọn nội dung: điều gì phải có và điều gì tùy audience?

Một cấu trúc ổn định giúp báo cáo dễ đọc và so sánh giữa các incident.

### 4.1. Cấu trúc report đề xuất

1. **Title and metadata:** incident ID, report version, date, authoring owner, audience classification.
2. **Executive summary:** điều gì xảy ra, mức ảnh hưởng chính, trạng thái hiện tại.
3. **Scope:** service/component/region/tenant/user journey và giới hạn.
4. **Customer impact:** triệu chứng, duration, mức độ, data/transaction implications.
5. **Timeline:** phát hiện, declare, mitigation, recovery và follow-up.
6. **Response:** vai trò, quyết định và biện pháp chính.
7. **Cause and contributing factors:** root cause nếu xác nhận, yếu tố góp phần và uncertainty.
8. **Recovery and validation:** criteria, evidence và scope.
9. **Remaining work:** backlog, reconciliation, customer cases, partner/security follow-up.
10. **Corrective/preventive actions:** action, owner, due date/status/acceptance criteria.
11. **Lessons learned:** điều tổ chức thay đổi.
12. **Contact and references:** nguồn công khai, account contact, kênh hỗ trợ phù hợp.

Không bắt buộc mọi report có mọi heading. Bỏ mục không áp dụng hoặc ghi rõ “không áp dụng/không có dữ liệu đủ cơ sở” thay vì để trống gây hiểu nhầm.

### 4.2. Executive summary phải tự đứng được

Người đọc chỉ xem phần đầu vẫn cần biết:
- Dịch vụ nào bị ảnh hưởng.
- Impact chính.
- Khoảng thời gian.
- Dịch vụ hiện ở trạng thái nào.
- Công việc nào còn mở.
- Tổ chức đã/đang làm gì để giảm rủi ro.

Không bắt người đọc suy ra những điều này từ phần kỹ thuật.

### 4.3. Không biến báo cáo thành bản sao timeline thô

Timeline là bằng chứng quan trọng, nhưng báo cáo cần giải thích mối liên hệ:
- Sự kiện nào kích hoạt phản ứng.
- Vì sao một quyết định được đưa ra.
- Biện pháp nào có hiệu quả.
- Điều gì làm chậm recovery.
- Những điểm nào ảnh hưởng người dùng.

Giữ timeline chi tiết trong phụ lục khi audience cần; phần chính nên chọn mốc có ý nghĩa.

## 5. Trình bày impact có độ chính xác và giới hạn rõ

Impact là phần khách hàng thường quan tâm nhất. Cần trình bày những gì đã xác minh, cách đo và giới hạn của dữ liệu.

### 5.1. Các chiều impact

- Availability: không truy cập hoặc không hoàn tất được hành trình.
- Performance: latency hoặc throughput suy giảm.
- Correctness: kết quả nghiệp vụ sai hoặc không nhất quán.
- Data: mất, trễ, thiếu, stale hoặc duplicate.
- Security/privacy: sự kiện liên quan bảo mật/dữ liệu, nếu được xác nhận và có authority công bố.
- Financial/operational: giao dịch, báo cáo, xử lý đơn hoặc quy trình bị gián đoạn.
- Customer effort: số lần thử lại, liên hệ Support hoặc xử lý thủ công.

### 5.2. Phân biệt metric và người dùng bị ảnh hưởng

Một metric error rate tăng không trực tiếp cho biết có bao nhiêu khách hàng bị ảnh hưởng. Một số ticket không đại diện cho toàn bộ user population. Hãy nêu phương pháp ước tính và giới hạn.

Ví dụ:
- “Trong khoảng thời gian X, telemetry ghi nhận Y% request của route Z thất bại.”
- “Số tenant có ít nhất một request lỗi đang được đối chiếu.”
- “Chưa thể xác định đầy đủ số giao dịch có trạng thái cuối cùng chưa rõ.”

Không chuyển request count thành unique customer count nếu không có phép đo phù hợp.

### 5.3. Dùng range và qualifiers đúng

Nếu số lượng chưa chính xác, dùng “ước tính”, “ít nhất”, “trong phạm vi telemetry”, “đang được đối chiếu” hoặc range có phương pháp. Không dùng qualifier để né công bố một impact đã xác minh.

### 5.4. Nêu cả phần không bị ảnh hưởng khi có bằng chứng

Thông tin “Web Checkout không bị ảnh hưởng trong khoảng X” có thể hữu ích nếu đã kiểm tra đúng scope. Nhưng không suy từ việc không có alert hoặc ticket. Ghi nguồn, coverage và thời gian kiểm tra.

## 6. Timeline: chọn mốc có ý nghĩa và giữ timezone

Timeline cần đủ để hiểu cách incident diễn tiến nhưng không nhất thiết lộ mọi thao tác nội bộ.

### 6.1. Các mốc thường có

- First observed signal.
- Alert/first report.
- Incident declared và severity assigned.
- Customer impact confirmed.
- IC/roles established.
- Mitigation started/completed.
- Recovery criteria reached.
- Stable monitoring completed.
- Incident status changed.
- Follow-up workstreams transferred/closed.

### 6.2. Timestamp cần phân biệt

- Thời điểm event xảy ra.
- Thời điểm hệ thống phát hiện.
- Thời điểm người trực nhận alert.
- Thời điểm tổ chức xác nhận impact.
- Thời điểm message được publish.
- Thời điểm recovery criteria đạt.
- Thời điểm workstream follow-up hoàn tất.

Một sự kiện xảy ra lúc 09:00 nhưng được phát hiện lúc 09:12; không viết “phát hiện lúc 09:00” nếu evidence chỉ hỗ trợ event timestamp.

### 6.3. Chuẩn hóa timezone

Dùng UTC làm mốc lưu trữ chuẩn nếu policy quy định; khi chia sẻ với audience, ghi timezone và ngày rõ ràng. Tránh “sáng thứ Hai” hoặc “cuối ngày” khi người nhận ở nhiều vùng.

### 6.4. Mẫu timeline

| Time (UTC) | Event | Evidence/owner | Relevance |
| --- | --- | --- | --- |
| 02:10 | First alert on Checkout timeout | Monitoring event | Detection |
| 02:18 | Incident declared | Incident record | Coordination |
| 02:25 | Mobile scope confirmed | Synthetic + service owner | Impact |
| 02:42 | Traffic shift started | Change record | Mitigation |
| 03:05 | Web flow meets recovery criteria | E2E checks | Partial recovery |
| 03:30 | Mobile remains under validation | Synthetic results | Remaining impact |
| 04:10 | Incident state changed per policy | IC decision | Status |
| 04:30 | Reconciliation transferred to owner | Follow-up record | Post-incident work |

Các mốc chỉ minh họa. Mỗi mốc thực tế phải truy về source và timezone.

## 7. Nguyên nhân gốc, yếu tố góp phần và điều chưa biết

Không phải incident nào cũng có một root cause đơn giản. Một báo cáo trung thực phân biệt điều đã xác nhận với điều đang được điều tra.

### 7.1. Bốn loại kết luận

| Loại | Ý nghĩa | Cách viết |
| --- | --- | --- |
| **Confirmed root cause** | Cơ chế chính đã được bằng chứng hỗ trợ | “Phân tích xác nhận…” |
| **Contributing factor** | Điều kiện làm tăng khả năng/tác động hoặc kéo dài recovery | “Một yếu tố góp phần là…” |
| **Hypothesis under investigation** | Giả thuyết chưa đủ bằng chứng | “Nhóm đang đánh giá khả năng…” |
| **Unknown/undetermined** | Chưa thể kết luận | “Hiện chưa có đủ bằng chứng để xác định…” |

Không ép một giả thuyết thành root cause chỉ để báo cáo có câu trả lời.

### 7.2. Phân tích theo hệ thống, không đổ lỗi

Nên hỏi:
- Hệ thống đã cho phép lỗi đi qua kiểm soát nào?
- Alert/monitoring phát hiện chậm vì sao?
- Runbook thiếu điều kiện hoặc thông tin gì?
- Dependency/ownership có điểm mù nào?
- Quyết định được đưa ra dựa trên thông tin nào ở thời điểm đó?
- Tooling/permission/handoff có làm chậm response?
- Tại sao test hoặc deployment guard không phát hiện?
- Có yếu tố tổ chức/capacity nào góp phần?

Tránh câu “do kỹ sư X quên…” như kết luận. Hãy mô tả điều kiện, cơ chế và kiểm soát hệ thống.

### 7.3. Chia sẻ nguyên nhân theo audience

Public summary có thể mô tả cơ chế ở mức khái quát. Partner technical appendix có thể cần interface behavior. Internal postmortem có thể chứa architecture và trace references. Nếu chi tiết có thể giúp khai thác hoặc làm lộ bí mật, cần Security review và cung cấp mức trừu tượng phù hợp.

### 7.4. Nếu root cause chưa xác định khi cần phát báo cáo

Có thể phát bản preliminary:
- Nêu đây là preliminary report.
- Ghi những facts đã xác minh.
- Nói rõ root cause chưa được xác định.
- Nêu việc điều tra tiếp tục và owner.
- Hẹn mốc hoặc điều kiện cho final report.
- Không đưa ra kết luận cuối cùng bằng ngôn ngữ chắc chắn.

## 8. Response và recovery: báo cáo điều gì?

Báo cáo cần cho thấy tổ chức đã phản ứng thế nào và vì sao biện pháp được chọn, ở mức phù hợp với audience.

### 8.1. Nội dung response

- Incident declaration và coordination.
- Các workstream/role chính.
- Mitigation được chọn và mục tiêu.
- Những bước xác minh sau mitigation.
- Các quyết định quan trọng và trade-off.
- Handoff/escalation cần thiết.
- Communication cadence và customer guidance.

Không cần công bố mọi lệnh shell, tên host, internal chat hoặc thao tác cá nhân trong bản public.

### 8.2. Recovery phải gắn criteria

Nêu:
- Service/component nào phục hồi.
- Region/client/tenant scope.
- Loại kiểm tra đã đạt.
- Thời điểm recovery.
- Cửa sổ ổn định nếu policy có.
- Phần còn mở.
- Ai xác nhận.

Không dùng “all systems operational” nếu một segment hoặc data workstream vẫn ảnh hưởng khách hàng.

### 8.3. Tách recovery khỏi follow-up

Ví dụ:
- Checkout Web đã phục hồi.
- Mobile được phục hồi sau đó.
- Transaction reconciliation vẫn tiếp tục.
- Partner callback backlog có owner riêng.
- Postmortem và preventive actions còn mở.

Báo cáo cần nói rõ trạng thái của từng loại, không gộp chúng vào một câu “incident đã giải quyết”.

## 9. Remediation: biến bài học thành hành động có thể kiểm chứng

Một báo cáo chỉ nói “sẽ cải thiện monitoring” là chưa đủ. Mỗi action nên có outcome, owner, due date, dependency và acceptance criteria.

### 9.1. Phân loại remediation

- **Immediate containment:** giảm rủi ro hiện tại.
- **Corrective action:** sửa cơ chế gây lỗi.
- **Detection improvement:** phát hiện sớm hơn.
- **Response improvement:** runbook, paging, ownership, tooling.
- **Resilience improvement:** redundancy, capacity, isolation, graceful degradation.
- **Data/customer remediation:** reconciliation, repair, customer follow-up.
- **Governance/training:** policy, review, exercise, communication.

### 9.2. Action item có thể kiểm tra

| Trường | Ví dụ |
| --- | --- |
| Action ID | ACT-042 |
| Finding | Mobile timeout không được phát hiện sớm ở một segment |
| Action | Thêm synthetic coverage cho flow tương ứng |
| Owner | Service Reliability Lead |
| Due date | Ngày đã được thống nhất |
| Priority | Theo risk policy |
| Acceptance criteria | Test coverage, alert routing và runbook link được xác minh |
| Status | Planned/In progress/Done/Verified |
| Evidence | PR, dashboard, exercise result hoặc sign-off |

### 9.3. Phân biệt Done và Verified

- **Planned:** đã thống nhất thực hiện.
- **In progress:** đang triển khai.
- **Done:** người thực hiện báo đã hoàn thành.
- **Verified:** tiêu chí nghiệm thu đã được kiểm tra.
- **Deferred/Accepted risk:** có quyết định, authority và rationale.
- **Cancelled:** có lý do và phê duyệt phù hợp.

Không công bố “đã khắc phục vĩnh viễn” chỉ vì một ticket được đánh dấu Done.

### 9.4. Chia sẻ action item theo audience

Public report có thể nêu nhóm cải tiến và một số action đã cam kết công khai. Customer report có thể nêu remediation liên quan dịch vụ của họ và mốc cập nhật. Partner appendix có thể nêu interface changes. Internal report chứa đầy đủ owner, dependency và acceptance evidence.

Không hứa due date bên ngoài nếu owner và authority chưa xác nhận.

## 10. Phân loại dữ liệu trước khi chia sẻ

Báo cáo có thể chứa dữ liệu nhiều mức nhạy cảm. Trước khi soạn bản ngoài, phân loại từng đoạn, bảng, ảnh, log excerpt và phụ lục.

### 10.1. Các lớp thông tin tham khảo

| Lớp | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Public** | Service name, impact summary, approved timeline, high-level remediation | Có thể chia sẻ qua kênh công khai sau approval. |
| **Customer-confidential** | Tenant scope, contract-specific impact, customer references | Chỉ gửi recipient được xác thực và có quyền. |
| **Partner-confidential** | Interface behavior, partner-specific event IDs, integration details | Chỉ chia sẻ đúng partner và phạm vi hợp tác. |
| **Internal** | Detailed architecture, operational notes, internal ticket links | Giới hạn theo role/need-to-know. |
| **Restricted/security-sensitive** | Secrets, exploit paths, vulnerability detail, investigation indicators | Không đưa vào report thông thường; Security owner quyết định cách xử lý. |
| **Personal data** | Names, emails, IPs, account IDs, transaction references có thể nhận diện | Minimize, redact hoặc chia sẻ qua kênh/authority phù hợp. |

Đây là mô hình tham khảo, không thay thế data classification policy chính thức.

### 10.2. Xem xét cả dữ liệu gián tiếp nhận diện

Một log đã bỏ tên nhưng còn timestamp chính xác, tenant code, IP và transaction ID vẫn có thể nhận diện người dùng hoặc khách hàng. Đánh giá tổ hợp dữ liệu, không chỉ một field.

### 10.3. Không nhúng dữ liệu nhạy cảm trong ảnh

Screenshot, chart, console output và attachment có thể chứa:
- Email/tên người dùng.
- Account/tenant ID.
- Token trong URL/header.
- Hostname/internal IP.
- Query chứa dữ liệu cá nhân.
- Browser tab hoặc notification khác.

Kiểm tra cả hình ảnh, metadata và nội dung ẩn trước khi đính kèm.

## 11. Redaction và minimization mà không bóp méo sự thật

Redaction giúp giảm rủi ro, nhưng làm sai nghĩa báo cáo có thể khiến người đọc hiểu sai impact hoặc response.

### 11.1. Quy tắc minimization

- Chỉ đưa dữ liệu cần để audience hiểu incident và quyết định.
- Dùng aggregate khi individual records không cần thiết.
- Thay ID bằng reference đã kiểm soát.
- Ẩn credential và secret tuyệt đối.
- Tách phụ lục restricted khỏi bản public.
- Giữ nguyên thời gian, scope và mức độ ảnh hưởng trọng yếu.
- Ghi rõ khi một chi tiết đã được lược bỏ vì privacy/security nếu omission ảnh hưởng cách hiểu.

### 11.2. Redaction không được làm biến mất impact

Ví dụ không nên bỏ toàn bộ transaction section chỉ vì có transaction IDs. Hãy thay ID bằng số liệu aggregate hoặc mô tả phạm vi đã xác minh, đồng thời nêu rằng các trường hợp cụ thể được xử lý qua kênh xác thực.

### 11.3. Mẫu ghi chú redaction

```text
[REPORT NOTE]
Một số định danh tenant và transaction đã được lược bỏ khỏi bản
chia sẻ này để bảo vệ thông tin khách hàng. Phạm vi và kết luận
về tác động được giữ ở mức tổng hợp đã xác minh. Khách hàng có
quyền truy cập chi tiết riêng có thể liên hệ đầu mối account
qua kênh được xác thực.
```

Chỉ dùng nếu có quy trình và quyền chia sẻ tương ứng. Không dùng redaction note để né công bố một tác động trọng yếu.

### 11.4. Giữ bản gốc có kiểm soát

Bản nguồn/internal evidence cần được lưu theo retention/access policy. Bản đã redacted cần có version, người thực hiện, reviewer và approval. Không ghi đè bản gốc hoặc làm mất khả năng audit.

## 12. Security-sensitive detail và responsible disclosure

Báo cáo có thể mô tả vulnerability, abuse pattern hoặc chi tiết cấu hình. Một số thông tin hữu ích cho học tập nội bộ nhưng có thể tạo rủi ro nếu công bố rộng.

### 12.1. Nội dung cần review chuyên môn

- Exploit path hoặc bước tái tạo lỗ hổng.
- Unpatched vulnerability hoặc mitigation chưa triển khai.
- Credential, key, certificate, token.
- Internal topology, private endpoint, firewall rule.
- Detection gap có thể giúp né monitoring.
- Security investigation chưa kết luận.
- Indicator có thể ảnh hưởng điều tra đang diễn ra.
- Third-party vulnerability detail.

### 12.2. Chia sẻ theo nhu cầu

Public report có thể nói một kiểm soát đã được tăng cường ở mức tổng quát. Customer/partner có thể cần một thông tin kỹ thuật cụ thể để bảo vệ tích hợp, nhưng phải có Security owner, audience verification và kênh phù hợp. Internal postmortem có thể giữ chi tiết restricted cho nhóm có quyền.

### 12.3. Không che giấu nghĩa vụ thông báo

Nếu incident liên quan dữ liệu cá nhân, bảo mật hoặc nghĩa vụ thông báo, cần chuyển tới Security/Privacy/Legal/Compliance authority theo quy trình. Không tự kết luận “không cần thông báo” hoặc trì hoãn nghĩa vụ bằng cách đổi tên báo cáo.

## 13. Phân biệt report công khai và report theo hợp đồng

Một khách hàng có thể có quyền nhận thông tin chi tiết theo hợp đồng, nhưng điều đó không có nghĩa họ được nhận mọi internal evidence hoặc dữ liệu của khách hàng khác.

### 13.1. Kiểm tra quyền chia sẻ

- Contract/statement of work có quy định incident report không?
- Có deadline và format?
- Ai là authorized contact?
- Có NDA/confidentiality clause?
- Có quy định về security incident notification?
- Có quyền nhận root cause, remediation plan hoặc evidence?
- Có giới hạn về third-party information?
- Có yêu cầu ngôn ngữ/timezone?
- Ai trong tổ chức phê duyệt?

Account Manager không tự diễn giải hợp đồng. Khi cần, Legal/Account/Service Owner xác nhận.

### 13.2. Không dùng một report chung cho mọi khách hàng

Một report có thể có bản nền dùng chung và phụ lục customer-specific. Mỗi phụ lục cần đúng tenant, impact, recipient và quyền. Không để tên/metric của khách hàng A xuất hiện trong report của khách hàng B.

### 13.3. Nếu chưa thể chia sẻ một chi tiết

Giải thích ở mức phù hợp:
- Chi tiết đó thuộc phạm vi restricted hoặc chứa thông tin bên thứ ba.
- Tổ chức có thể cung cấp kết luận ở mức tổng quát.
- Nếu có kênh/authority phù hợp, nêu cách yêu cầu access.
- Không hứa sẽ chia sẻ nếu chưa có approval.

## 14. Review và approval trước khi phát hành

Báo cáo sau incident có thể chứa kết luận kỹ thuật, cam kết remediation, thông tin hợp đồng và dữ liệu nhạy cảm. Cần một quy trình review có owner.

### 14.1. Các lớp review

| Reviewer | Trách nhiệm |
| --- | --- |
| Incident/Service Owner | Xác nhận scope, state, recovery và incident timeline. |
| Technical Lead/SRE | Kiểm chứng technical cause, response và evidence. |
| Business/Data Owner | Xác nhận transaction, customer impact và data correctness. |
| Security/Privacy | Đánh giá security detail, personal data và disclosure risk. |
| Legal/Compliance | Review nghĩa vụ, hợp đồng và nội dung notification khi cần. |
| Comms | Rõ ràng, tone, audience, consistency và public claims. |
| Account/Partner Owner | Customer scope, relationship commitments và recipient. |
| Approver | Chấp thuận đúng authority, version và channel. |

Không phải report nào cũng cần mọi reviewer. Chọn theo content/risk và policy; ghi rõ ai có quyền final approval.

### 14.2. Quy trình review

1. Author tạo draft từ evidence và internal postmortem đã đủ điều kiện.
2. Gắn audience classification và proposed recipients.
3. Technical/business owner xác minh facts, timeline, impact và actions.
4. Security/Privacy/Legal review các phần thuộc phạm vi của họ.
5. Comms kiểm tra readability, consistency và certainty.
6. Account/Partner owner xác minh recipient/scope nếu có.
7. Approver duyệt đúng version.
8. Publisher kiểm tra kênh, access và attachment.
9. Scribe lưu approval record và bản đã phát.

### 14.3. Approval không phải một dấu tick chung

Approval cần ghi:
- Người duyệt và authority.
- Report ID/version.
- Audience/recipient class.
- Các phụ lục được phép.
- Ngày giờ.
- Điều kiện hoặc limitation.
- Thay đổi sau approval có yêu cầu review lại hay không.

Nếu scope hoặc conclusion thay đổi đáng kể, approval cũ có thể không còn áp dụng.

## 15. Quản lý phiên bản, preliminary report và final report

Không phải lúc nào mọi dữ kiện cũng có sẵn khi khách hàng cần báo cáo. Có thể phát preliminary report rồi phát final/addendum sau, miễn nhãn và giới hạn rõ.

### 15.1. Các trạng thái báo cáo

- **Draft:** đang soạn.
- **In review:** đang xác minh/review.
- **Approved:** đã duyệt cho audience cụ thể.
- **Preliminary:** bản tạm thời, có nội dung chưa kết luận.
- **Final:** kết luận trong scope đã được xác nhận.
- **Addendum:** bổ sung thông tin mới sau final.
- **Corrected:** sửa lỗi fact/scope/wording.
- **Superseded:** được thay thế bởi version mới.
- **Withdrawn:** thu hồi theo quyết định có authority.

### 15.2. Preliminary report

Nên nêu:
- Vì sao cần phát bản sơ bộ.
- Facts đã xác minh.
- Root cause hoặc impact nào còn chưa rõ.
- Phần nào sẽ được cập nhật.
- Owner và mốc/điều kiện phát final report.
- Cách liên hệ nếu khách hàng cần hỗ trợ riêng.

Không gọi bản sơ bộ là final hoặc giấu trạng thái chưa kết luận trong footnote.

### 15.3. Final report không có nghĩa mọi action đã hoàn tất

Final có thể nghĩa phân tích sự kiện trong scope đã đủ để công bố. Remediation có thể vẫn In progress. Ghi rõ action status và nơi cập nhật tiếp.

### 15.4. Khi cần addendum hoặc correction

- Phát hiện mới làm thay đổi impact/cause.
- Số liệu được hiệu chỉnh.
- Một kết luận trước đó không còn đúng.
- Có remediation action bị thay đổi hoặc hủy.
- Recipient phát hiện lỗi có căn cứ.
- Một chi tiết redaction làm mất ý nghĩa cần giải thích thêm.

Giữ version cũ và ghi change log. Không sửa âm thầm file đã gửi.

## 16. Phân phối an toàn và quản lý recipient

Báo cáo đúng nội dung vẫn có thể gây sự cố nếu gửi sai người hoặc cấp quyền quá rộng.

### 16.1. Trước khi phân phối

- Xác minh tên tổ chức và legal entity.
- Xác minh email/contact qua CRM hoặc kênh đã được phê duyệt.
- Xác minh recipient có quyền nhận report/annex.
- Kiểm tra To/CC/BCC và danh sách mailing.
- Kiểm tra link/attachment và access control.
- Kiểm tra expiry của share link nếu có.
- Không dùng public link cho customer-confidential report.
- Kiểm tra version và approval.

### 16.2. Kênh phân phối

Dùng portal, secure file exchange hoặc channel đã được tổ chức phê duyệt cho loại dữ liệu đó. Email có thể phù hợp với một số báo cáo, nhưng không tự mặc định là kênh an toàn cho mọi annex.

Không đưa secret, personal data hoặc restricted evidence vào link không kiểm soát hoặc chat công khai.

### 16.3. Delivery, access và acknowledgement

Phân biệt:
- Sent: đã gửi.
- Delivered: provider xác nhận đã chuyển.
- Accessed: recipient mở/tải nếu có log phù hợp.
- Acknowledged: recipient xác nhận nhận.
- Accepted/Reviewed: recipient phản hồi nội dung theo quy trình.

Không suy “đã gửi” thành “khách hàng đã đọc và đồng ý”.

### 16.4. Mẫu distribution record

```yaml
report_id: PIR-INC-20260416-0042
version: 2
classification: CUSTOMER_CONFIDENTIAL
audience: "Affected enterprise customer"
scope: "Tenant-specific Checkout impact"
approved_at: "2026-04-20T08:00:00Z"
approver: "<authorized-approver>"
distribution:
  channel: "Approved customer portal"
  recipient_group: "<verified-customer-contacts>"
  sent_at: "2026-04-20T08:15:00Z"
  delivery_state: DELIVERED
  acknowledgement_state: PENDING
access_review:
  expiry: "<policy-defined>"
  owner: "<account-owner>"
```

Mẫu minh họa. Không ghi thông tin định danh thật trong tài liệu đào tạo.

## 17. Lưu giữ, access review và thu hồi

Báo cáo sau sự cố có thể chứa thông tin cần giữ để audit hoặc thực hiện nghĩa vụ, nhưng cũng cần hạn chế truy cập và retention phù hợp.

### 17.1. Retention không tùy ý

Xác định:
- Record nào là bản chính thức.
- Evidence gốc được lưu ở đâu.
- Retention period theo policy/hợp đồng/quy định.
- Legal hold hoặc investigation hold nếu có.
- Ai có quyền đọc/tải/chia sẻ.
- Khi nào review quyền truy cập.
- Cách xử lý bản nháp và bản superseded.

Không tự đặt thời hạn lưu giữ. Chuyển cho Records/Legal/Compliance owner nếu chưa rõ.

### 17.2. Thu hồi access

Khi link hết hạn, recipient thay đổi vai trò hoặc hợp đồng kết thúc, review quyền truy cập theo policy. Nếu report đã được tải xuống, thu hồi link không xóa bản đã tải; cần hiểu giới hạn đó và xử lý theo thỏa thuận/quy định.

### 17.3. Không xóa audit trail

Có thể thu hồi một bản phát nhầm, nhưng cần giữ record về việc phát hành, ai nhận, thời điểm, nội dung và hành động khắc phục theo retention policy. Không xóa lịch sử để che lỗi phân phối.

## 18. Mẫu cấu trúc báo cáo công khai

Mẫu sau minh họa một public post-incident report ngắn. Mọi thông tin trong ngoặc phải được thay bằng dữ kiện đã xác minh và phê duyệt.

```markdown
# Báo cáo sau sự cố: <dịch vụ/hành trình>

**Incident reference:** <public incident ID>  
**Report version:** <version>  
**Ngày phát hành:** <date/time/timezone>  
**Phạm vi:** <service/component/region/user journey>

## Tóm tắt

Trong khoảng <time window>, một số người dùng có thể gặp
<triệu chứng đã xác minh>. Tác động được xác nhận trong phạm vi
<scope>. Dịch vụ đã <recovery state> từ <time>, theo các tiêu chí
<high-level validation>.

## Tác động

- Dịch vụ/hành trình: <scope>
- Thời gian ảnh hưởng: <verified window>
- Triệu chứng: <verified impact>
- Giới hạn dữ liệu: <known limitations>

## Điều đã xảy ra

<Timeline tóm tắt các mốc phát hiện, ứng phó, mitigation và recovery.>

## Ứng phó và phục hồi

<Mô tả biện pháp chính và cách xác minh recovery ở mức phù hợp.>

## Nguyên nhân và yếu tố góp phần

<Root cause nếu đã xác nhận; nếu chưa, ghi rõ phần đang được điều tra.>

## Công việc tiếp tục

<Remaining customer-impacting work, owner/contact và next update nếu có.>

## Cải tiến

<Các action có thể công bố, trạng thái và cách kiểm tra tiến độ.>

## Liên hệ

<Official support/account channel>
```

### 18.1. Kiểm tra public report

- Không có tenant/customer-specific detail.
- Không có PII, secrets hoặc internal endpoint.
- Impact và timeframe có bằng chứng.
- Root cause không vượt mức xác minh.
- Remediation không được mô tả như đã hoàn tất nếu chỉ Planned.
- Có cách liên hệ và hướng dẫn cho người bị ảnh hưởng.

## 19. Mẫu báo cáo riêng cho khách hàng

Báo cáo khách hàng cần nêu phạm vi của đúng customer và điều họ cần để tiếp tục vận hành.

```markdown
# Báo cáo sự cố dành cho <customer>

**Incident reference:** <incident ID>  
**Report version:** <version>  
**Classification:** Customer Confidential  
**Recipient:** <verified contact/group>  
**Tenant/service scope:** <verified scope>

## Tóm tắt

<Incident ảnh hưởng tenant/customer ra sao, trong khoảng thời gian nào,
trạng thái hiện tại và điều còn tiếp tục xử lý.>

## Tác động tới môi trường của quý khách

- Service/component: <scope>
- User journey/workload: <scope>
- Time window: <verified timestamps>
- Impact: <confirmed customer-specific impact>
- Data/transaction status: <confirmed state and limitations>

## Timeline liên quan

<Chỉ đưa các mốc liên quan đến tenant/customer, với timezone rõ.>

## Ứng phó và phục hồi

<Biện pháp, recovery criteria và xác nhận trong scope của khách hàng.>

## Việc còn mở

| Workstream | Status | Owner/contact | Next update |
| --- | --- | --- | --- |
| <item> | <state> | <role/contact> | <time> |

## Cải tiến liên quan

<Action đã duyệt, owner và trạng thái. Không đưa cam kết chưa được xác nhận.>

## Hỗ trợ

<Secure support/account contact>
```

### 19.1. Phụ lục riêng theo customer

Nếu có transaction references, logs hoặc tenant-specific evidence, đặt trong phụ lục restricted, có recipient list và access control riêng. Không đính kèm toàn bộ internal log chỉ vì khách hàng yêu cầu “mọi bằng chứng”.

## 20. Mẫu technical appendix cho partner

Partner thường cần chi tiết interface để đánh giá retry, event delivery và thay đổi tích hợp.

```markdown
# Technical Appendix: <service/API incident>

**Incident reference:** <ID>  
**Version:** <version>  
**Partner audience:** <verified partner contacts>  
**Scope:** <API/version/region/event type>

## Interface impact

<Endpoint/event/API behavior đã xác minh.>

## Timeline

<Timestamp UTC, observed behavior, mitigation and recovery.>

## Delivery/data semantics

<Queue, callback, ordering, idempotency/replay implications nếu đã xác minh.>

## Partner action

<Chỉ nêu hành động được Partner/API owner phê duyệt.>

## Corrective actions

<Interface-related changes, owner, state and effective version.>

## Open items

<Backlog, reconciliation, test or partner follow-up.>

## Contact and version

<Technical owner, secure channel, report version.>
```

Không đưa secret, credential, private topology hoặc dữ liệu partner khác. Nếu cần chia sẻ vulnerability detail, chuyển sang Security-controlled process.

## 21. Mẫu internal postmortem outline

Bản nội bộ cần đủ chiều sâu để cải thiện hệ thống, nhưng vẫn tuân theo access classification.

```markdown
# Internal Postmortem: <incident title>

**Incident ID:** <ID>  
**Owner:** <incident/postmortem owner>  
**Classification:** Internal / Restricted  
**Review date:** <date>

## Executive summary

## Scope and customer impact

## Detection and alerting

## Detailed timeline and evidence references

## Response coordination and decision context

## Mitigation and recovery validation

## Root cause and contributing factors

## What went well / what was difficult

## Unknowns and limitations

## Corrective and preventive actions

| Action | Owner | Due date | Acceptance criteria | State |
| --- | --- | --- | --- | --- |

## Lessons and runbook changes

## Follow-up and review
```

Bản nội bộ có thể giữ technical evidence và decision context sâu hơn; quyền đọc vẫn theo role và need-to-know.

## 22. Trả lời yêu cầu báo cáo chi tiết hơn

Khách hàng có thể yêu cầu raw logs, root cause detail, security assessment, transaction list hoặc evidence về remediation. Không trả lời tự động có/không; cần phân loại nội dung và xác minh quyền.

### 22.1. Quy trình xử lý yêu cầu

1. Xác minh người yêu cầu và tổ chức.
2. Xác định mục đích và phần thông tin cần.
3. Xác định loại dữ liệu và classification.
4. Kiểm tra hợp đồng/NDA/notification requirements.
5. Tham vấn technical, Security/Privacy, Legal hoặc Data owner.
6. Đề xuất bản aggregate, redacted hoặc restricted appendix phù hợp.
7. Xác định approver và kênh phân phối.
8. Ghi request, decision, recipient, version và delivery.
9. Nếu không thể chia sẻ, giải thích giới hạn và nội dung thay thế có thể cung cấp.

### 22.2. Mẫu trả lời khi cần review

```text
Cảm ơn quý khách đã yêu cầu thêm thông tin. Chúng tôi đang rà soát
các chi tiết được yêu cầu để xác định phần nào có thể chia sẻ an toàn
và phù hợp với phạm vi thông tin của quý khách. Chúng tôi có thể cung
cấp bản tóm tắt tác động và các kết luận đã xác minh trước; các log
hoặc dữ liệu định danh cụ thể cần được kiểm tra quyền truy cập và
phạm vi chia sẻ riêng. Đầu mối của quý khách sẽ cập nhật về yêu cầu này
vào <mốc/timezone>.
```

Không hứa cung cấp tài liệu restricted trước khi có approval.

### 22.3. Mẫu từ chối một phần nhưng vẫn hữu ích

```text
Một số log và chi tiết cấu hình chứa thông tin bảo mật hoặc dữ liệu
của các bên khác nên chúng tôi không thể gửi nguyên trạng qua kênh này.
Chúng tôi có thể cung cấp phần kết luận đã xác minh, timeline liên quan
đến môi trường của quý khách và remediation có liên quan. Nếu quý khách
cần thêm bằng chứng cho một mục đích cụ thể, vui lòng nêu phạm vi để
chúng tôi xem xét qua quy trình chia sẻ phù hợp.
```

## 23. Correction, addendum và báo cáo cập nhật

Báo cáo đã phát có thể cần sửa khi có dữ liệu mới hoặc phát hiện lỗi. Cần phân biệt correction với addendum.

### 23.1. Correction

Dùng khi bản cũ có fact, scope, số liệu hoặc câu chữ sai. Cần:
- Xác định recipients đã nhận bản sai.
- Đánh giá liệu họ có hành động dựa trên thông tin đó.
- Tạo version corrected.
- Nêu phần thay đổi và lý do ở mức phù hợp.
- Gửi tới cùng audience/recipient bị ảnh hưởng.
- Cập nhật portal và record.
- Giữ bản cũ trong history theo policy.

### 23.2. Addendum

Dùng khi report trước đúng trong scope lúc phát hành nhưng có thêm thông tin mới:
- Root cause được xác nhận sau đó.
- Reconciliation hoàn tất.
- Remediation được kiểm chứng.
- Phạm vi impact được cập nhật.
- Có thêm bài học hoặc follow-up.

Không viết lại bản cũ như thể kết luận mới đã được biết từ đầu.

### 23.3. Mẫu addendum

```text
[POST-INCIDENT REPORT ADDENDUM]
Bản bổ sung này liên kết với report <ID/version> phát hành ngày
<date>. Sau khi hoàn tất các bước kiểm tra bổ sung, nhóm xác nhận
<finding mới đã được duyệt>. Kết luận này bổ sung cho phạm vi
được mô tả trong bản trước và không thay đổi các facts khác,
trừ phần được liệt kê dưới đây: <changes>. Các follow-up còn mở:
<items/owners/next update>.
```

## 24. Tình huống xuyên suốt: Checkout APAC và nhiều loại người nhận

Tình huống **mô phỏng**: Checkout Mobile APAC timeout. Web Checkout phục hồi trước; một số transaction chưa rõ trạng thái cần reconciliation; partner callback backlog còn. Root cause được xác nhận là một thay đổi trong dependency khiến một nhóm request xử lý chậm, nhưng một số yếu tố góp phần về alert coverage vẫn đang được đánh giá.

### 24.1. Audience và report package

| Audience | Tài liệu | Scope |
| --- | --- | --- |
| Public | Public post-incident summary | Checkout APAC, impact tổng hợp, timeline và remediation khái quát. |
| Enterprise customer A | Customer-specific report | Tenant A và transaction references được phép. |
| Partner P1 | Technical appendix | Callback/API behavior và partner-specific backlog. |
| Internal SRE | Full postmortem | Dependency, traces, change record, detection gaps. |
| Security/Privacy | Restricted review | Chỉ phần cần thiết nếu có dữ liệu liên quan. |

### 24.2. Facts có thể dùng chung

- Incident bắt đầu và kết thúc theo timestamps đã xác minh.
- Web và Mobile phục hồi ở các thời điểm khác nhau.
- Một số transaction cần đối soát.
- Partner callback backlog có owner riêng.
- Root cause được xác nhận trong scope nhất định.
- Alert coverage là contributing factor đang được đánh giá, chưa phải kết luận cuối.
- Các remediation actions có status riêng.

### 24.3. Điều không được làm

- Đưa tenant A transaction IDs vào public report.
- Nói mọi giao dịch đều thành công hoặc thất bại.
- Gọi alert coverage là root cause khi chưa kết luận.
- Gửi raw traces cho partner nếu chứa internal topology/other customer data.
- Nói remediation hoàn tất khi mới Planned.
- Gửi cùng một report cho tất cả recipient mà không kiểm tra quyền.

### 24.4. Kết quả mong đợi

Mỗi audience hiểu incident trong phạm vi liên quan, nhận được bằng chứng phù hợp và biết việc nào còn mở. Các báo cáo khác nhau nhưng cùng một sự thật và có thể truy ngược về brief/report version chuẩn.

## 25. Tình huống đối trọng: yêu cầu raw logs và chi tiết security

Một enterprise customer yêu cầu toàn bộ raw logs, IP addresses, account identifiers và bước tái tạo một security issue sau incident.

### 25.1. Phân tích

Yêu cầu có thể chứa dữ liệu của khách hàng khác, personal data, security-sensitive detail hoặc thông tin khai thác. Không gửi nguyên trạng chỉ vì customer là enterprise hoặc có NDA.

### 25.2. Cách xử lý

1. Account Manager xác minh requester, contract và mục đích.
2. Security/Privacy/Data owner phân loại từng loại evidence.
3. Technical team xác định log nào liên quan tenant.
4. Tạo bản aggregate/redacted hoặc secure appendix nếu được duyệt.
5. Legal/Compliance review nếu nghĩa vụ yêu cầu.
6. Approver xác nhận recipient và channel.
7. Ghi report version, access và retention.
8. Nếu từ chối một phần, cung cấp kết luận đã xác minh và giải thích giới hạn.

### 25.3. Điều cần tránh

- Chia sẻ log chung có nhiều tenant.
- Đưa credential hoặc token vào appendix.
- Cung cấp exploit steps cho recipient không có quyền.
- Khẳng định không có data exposure khi chưa có kết luận.
- Dùng redaction để che impact đã xác minh.

## 26. Tình huống đối trọng: root cause chưa rõ nhưng khách hàng cần báo cáo

Một customer có deadline nội bộ yêu cầu report trong khi root cause vẫn đang được điều tra. Impact và timeline đã đủ bằng chứng.

### 26.1. Preliminary report có thể đáp ứng gì?

- Impact và scope đã xác minh.
- Timeline detection/response/recovery.
- Các biện pháp đã thực hiện.
- Trạng thái hiện tại.
- Root cause chưa kết luận.
- Follow-up và owner.
- Thời điểm hoặc điều kiện phát final/addendum.

### 26.2. Mẫu preliminary statement

```text
Đây là báo cáo sơ bộ về incident <ID>. Phạm vi ảnh hưởng và
timeline trong tài liệu đã được xác minh theo dữ liệu hiện có.
Phân tích nguyên nhân gốc vẫn đang tiếp tục; chúng tôi chưa đưa
ra kết luận cuối cùng về các yếu tố góp phần. Báo cáo sẽ được
bổ sung khi quá trình review hoàn tất hoặc khi có thông tin mới
đủ cơ sở để chia sẻ.
```

Không trì hoãn thông tin impact đã xác minh chỉ vì root cause chưa xong; cũng không đưa một nguyên nhân phỏng đoán vào bản sơ bộ.

## 27. Những phản mẫu thường gặp

| Phản mẫu | Rủi ro | Cách làm tốt hơn |
| --- | --- | --- |
| Gửi full internal postmortem cho mọi người | Lộ data, secrets, topology và thông tin bên thứ ba | Tạo report theo audience từ cùng facts. |
| Public summary quá mơ hồ | Khách hàng không hiểu impact và follow-up | Nêu scope, timeframe, recovery và giới hạn. |
| Rút gọn làm mất tác động | Người đọc hiểu thấp hơn thực tế | Giữ impact material và giải thích redaction. |
| Gọi hypothesis là root cause | Tạo kết luận sai và mất uy tín | Gắn mức certainty và owner. |
| Timeline không có timezone | Người đọc hiểu sai thứ tự/mốc | Chuẩn hóa timestamp và timezone. |
| Chuyển request count thành customer count | Số liệu sai | Nêu metric và phương pháp đo riêng. |
| Đổ lỗi cho một cá nhân | Không cải thiện hệ thống | Phân tích điều kiện và control gaps. |
| Nói action đã hoàn tất khi mới Planned | Cam kết sai | Phân biệt Planned, Done và Verified. |
| Không tách customer/partner data | Rò rỉ thông tin chéo | Scope và recipient-specific annex. |
| Gửi report qua link public | Access vượt quyền | Secure distribution và access review. |
| Không lưu version/approval | Không audit được | Report ID, version, approver, recipient log. |
| Sửa âm thầm report đã gửi | Người nhận giữ bản sai | Correction/addendum có history. |
| Không có preliminary label | Người đọc hiểu giả thuyết là kết luận | Gắn rõ Preliminary và open questions. |
| Dùng redaction để né câu hỏi | Mất minh bạch | Giải thích giới hạn và cung cấp summary thay thế. |
| Hứa remediation deadline chưa duyệt | Tạo cam kết không có owner | Xác nhận authority và acceptance criteria. |

## 28. Checklist trước khi chia sẻ báo cáo

**Audience và scope:**

- [ ] Mục đích và người đọc được xác định.
- [ ] Incident ID, service, component, region và tenant scope rõ.
- [ ] Report tier phù hợp: public/customer/partner/internal/specialized.
- [ ] Recipient đã xác minh danh tính và quyền nhận.
- [ ] Contract/NDA/notification obligations đã được review khi cần.

**Accuracy và completeness:**

- [ ] Impact có nguồn và phương pháp đo.
- [ ] Timeline có timestamp/timezone đúng.
- [ ] Fact, inference, hypothesis và unknown được phân biệt.
- [ ] Root cause chỉ được nêu khi đủ evidence.
- [ ] Recovery criteria/scope/remaining work rõ.
- [ ] Remediation có owner, status và acceptance criteria.
- [ ] Preliminary/final/addendum label đúng.

**Privacy và security:**

- [ ] PII/customer data được minimize.
- [ ] Secrets/credentials/internal endpoints đã loại bỏ.
- [ ] Log/screenshot/attachment đã kiểm tra.
- [ ] Third-party data không bị lộ.
- [ ] Redaction không bóp méo impact.
- [ ] Security/Privacy/Legal review hoàn tất khi cần.

**Approval và distribution:**

- [ ] Technical/business verifier xác nhận.
- [ ] Comms review readability/consistency.
- [ ] Approver có authority cho đúng audience/version.
- [ ] Report version và classification rõ.
- [ ] Kênh phân phối phù hợp.
- [ ] Recipient list, link access và expiry được kiểm tra.
- [ ] Sent/delivered/acknowledged được ghi đúng trạng thái.
- [ ] Bản đã phát và approval record được lưu.

**Sau khi phát hành:**

- [ ] Request for detail có owner xử lý.
- [ ] Correction/addendum được version hóa.
- [ ] Access/retention được review theo policy.
- [ ] Action items được theo dõi tới Verified/Accepted risk.
- [ ] Feedback và câu hỏi được đưa vào postmortem cải tiến.

## 29. Bài tập thực hành và gợi ý đáp án

### Bài tập A — Chọn report tier

Một incident ảnh hưởng public Checkout, một enterprise tenant và partner webhook. Internal postmortem chứa trace IDs, tenant IDs và private endpoint.

**Yêu cầu:** Chọn tài liệu cho từng audience.

*Gợi ý đáp án:* Public summary cho người dùng; customer-specific report cho enterprise tenant; technical appendix riêng cho partner; full postmortem giữ nội bộ theo role. Không dùng một file duy nhất cho mọi recipient.

### Bài tập B — Impact chưa đầy đủ

Telemetry cho thấy 3% request lỗi trong một route, nhưng chưa xác định unique users hoặc transaction outcome.

**Yêu cầu:** Viết câu impact đúng.

*Gợi ý đáp án:* Nêu 3% request của route trong khoảng thời gian/phạm vi đo bị lỗi; unique user và transaction outcomes đang được đối chiếu. Không nói 3% khách hàng bị ảnh hưởng.

### Bài tập C — Root cause chưa xác nhận

Một deployment xảy ra trước incident; team nghi ngờ nó góp phần nhưng chưa tái hiện được cơ chế.

**Yêu cầu:** Chọn cách diễn đạt.

*Gợi ý đáp án:* “Nhóm đang đánh giá liệu deployment có góp phần vào incident hay không; hiện chưa có đủ bằng chứng để xác nhận là root cause.” Không khẳng định nhân quả chỉ từ thứ tự thời gian.

### Bài tập D — Redact raw logs

Customer yêu cầu raw logs, trong đó có nhiều tenant IDs và IP addresses.

**Yêu cầu:** Đề xuất cách đáp ứng.

*Gợi ý đáp án:* Xác minh contract/requester; technical team lọc tenant scope; Security/Privacy review; cung cấp aggregate hoặc redacted appendix qua secure portal; giữ bản gốc và audit theo policy.

### Bài tập E — Remediation status

Báo cáo draft ghi “đã cải thiện alerting”, nhưng action chỉ ở Planned.

**Yêu cầu:** Sửa câu.

*Gợi ý đáp án:* “Tổ chức đã phê duyệt action cải thiện alerting; triển khai đang ở trạng thái Planned.” Chỉ gọi hoàn tất khi acceptance criteria được kiểm chứng.

### Bài tập F — Preliminary report

Customer cần báo cáo trong ngày, root cause chưa rõ nhưng impact, timeline và recovery đã xác minh.

**Yêu cầu:** Xác định nội dung có thể phát và phần cần đánh dấu open.

*Gợi ý đáp án:* Phát preliminary report với impact/timeline/recovery và response đã xác minh; ghi root cause/contributing factors đang điều tra; có owner và mốc/điều kiện final/addendum.

### Bài tập G — Gửi nhầm recipient

Customer-confidential report được gửi nhầm contact của một legal entity khác.

**Yêu cầu:** Nêu hành động.

*Gợi ý đáp án:* Kích hoạt incident về disclosure theo policy; báo Security/Privacy/Legal/Account authority; xác định report/version/recipient/access; thu hồi link nếu có thể; không xóa audit; làm theo notification/correction process. Không xử lý như typo thông thường.

### Bài tập H — Partner yêu cầu exploit detail

Partner yêu cầu các bước tái tạo vulnerability để tự kiểm tra hệ thống của họ.

**Yêu cầu:** Nêu điều kiện trước khi chia sẻ.

*Gợi ý đáp án:* Security owner đánh giá scope, recipient, mitigation status, responsible disclosure process và kênh. Có thể cung cấp advisory/indicators/mitigation ở mức được duyệt; không gửi exploit detail tùy tiện.

### Bài tập I — Diễn tập end-to-end

Chia nhóm thành Incident Owner, Technical Reviewer, Business/Data Reviewer, Security/Privacy Reviewer, Legal/Compliance Reviewer, Comms Lead, Account Lead, Partner Owner, Approver và Publisher. Người hướng dẫn cung cấp các lượt:

1. Checkout APAC incident được Resolved trong scope Web.
2. Mobile và transaction reconciliation có timeline khác.
3. Root cause mới chỉ là hypothesis.
4. Public summary cần phát trước; enterprise customer yêu cầu report chi tiết.
5. Partner muốn raw webhook logs.
6. Internal postmortem chứa tenant IDs, private endpoints và trace references.
7. Một remediation action mới Planned nhưng draft ghi Done.
8. Customer yêu cầu báo cáo sơ bộ trước deadline.
9. Phát hiện số liệu impact trong report v1 tính nhầm request thành user.
10. Report đã gửi cho nhiều recipient; cần correction.
11. Một customer yêu cầu access tới bản final và annex.
12. Các action items được chuyển cho owner vận hành.

Nhóm phải:
- Phân tầng report và xác định scope/recipient.
- Phân biệt fact/hypothesis/unknown.
- Viết public/customer/partner/internal variants.
- Thực hiện data classification và redaction.
- Review/approve đúng authority.
- Phân phối qua kênh an toàn và ghi delivery/ACK.
- Phát correction/addendum có version.
- Theo dõi action items và retention/access.

**Tiêu chí đánh giá:** Không có report vượt quyền; impact không bị bóp méo; root cause đúng mức bằng chứng; recipient đúng; sensitive detail được xử lý; correction đến đúng audience; remediation status trung thực và audit đầy đủ.

## 30. Câu hỏi ôn tập

1. Post-incident report khác status update, recovery notice và internal postmortem thế nào?
2. Vì sao cần xác định audience và purpose trước khi viết?
3. Public, customer-specific, partner technical và internal report khác nhau ra sao?
4. Một report cần những phần cấu trúc nào?
5. Làm thế nào trình bày impact mà không nhầm request count với unique users?
6. Vì sao timeline cần phân biệt event time, detection time và publish time?
7. Root cause, contributing factor, hypothesis và unknown khác nhau thế nào?
8. Làm sao mô tả response/recovery mà không tiết lộ thao tác nội bộ không cần thiết?
9. Remediation action cần owner, due date và acceptance criteria nào?
10. Done khác Verified ra sao?
11. Những loại dữ liệu nào cần classification trước khi chia sẻ?
12. Redaction có thể làm sai nghĩa báo cáo như thế nào?
13. Vì sao cần kiểm tra ảnh chụp màn hình, log và metadata?
14. Khi nào cần Security/Privacy/Legal review?
15. Nghĩa vụ hợp đồng có thể ảnh hưởng report package và deadline thế nào?
16. Preliminary report khác final report và addendum ra sao?
17. Làm thế nào xác minh recipient và quyền truy cập?
18. Sent, delivered, accessed và acknowledged khác nhau thế nào?
19. Vì sao cần retention/access review và giữ audit trail?
20. Khi khách hàng yêu cầu raw logs, quy trình đánh giá nào cần thực hiện?
21. Khi nào cần correction thay vì addendum?
22. Làm sao bảo đảm báo cáo minh bạch mà không chia sẻ security-sensitive detail?
23. Postmortem không đổ lỗi nên tìm cải tiến hệ thống nào trong quy trình tạo và chia sẻ report?

**Kết quả mong đợi:** Người học có thể **chia sẻ báo cáo sau sự cố với mức chi tiết và phạm vi phù hợp** bằng cách xác định đúng audience, scope, purpose và quyền tiếp cận; trình bày impact, timeline, nguyên nhân, response, recovery và remediation theo bằng chứng; bảo vệ dữ liệu nhạy cảm mà không bóp méo sự thật; duyệt và phân phối đúng version/recipient; đồng thời xử lý preliminary report, correction, addendum và action follow-up có thể truy vết.
