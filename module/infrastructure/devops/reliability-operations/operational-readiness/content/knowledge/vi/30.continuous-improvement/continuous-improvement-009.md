# Tránh dùng tỷ lệ đánh dấu hoàn tất thay cho khả năng vận hành thực tế

Một checklist có thể đạt 100% hoàn tất trong khi dịch vụ vẫn chưa sẵn sàng vận hành. Runbook đã được viết nhưng chưa ai thực hiện; backup job báo thành công nhưng chưa từng restore; alert đã được cấu hình nhưng không gọi đúng on-call; nhóm đã tham gia buổi đào tạo nhưng không thể xử lý một tình huống thực tế. Những hoạt động này có thể được đánh dấu Done, nhưng chúng chưa chứng minh tổ chức có thể phát hiện, xử lý và phục hồi khi production gặp vấn đề.

Trong Operational Readiness, cần phân biệt **hoàn tất hoạt động** với **năng lực vận hành đã được chứng minh**. Completion rate cho biết bao nhiêu công việc được đánh dấu xong. Operational capability cho biết nhóm, quy trình và công cụ có thực hiện được nhiệm vụ cần thiết trong điều kiện xác định hay không. Operational outcome cho biết dịch vụ thực sự đạt kết quả gì khi hoạt động.

Tỷ lệ hoàn tất vẫn hữu ích để quản lý tiến độ. Vấn đề xuất hiện khi dùng nó làm đại diện cho readiness hoặc hiệu quả vận hành. Một quyết định production cần dựa trên bằng chứng về hành vi thực tế, tiêu chí kết quả, phạm vi kiểm chứng và rủi ro còn lại. Trong Operational Readiness Review (ORR), không nên cho qua một gate critical chỉ vì mọi ô trong checklist đã được đánh dấu.

## 1. Phân biệt completion, capability và outcome

Ba khái niệm trả lời ba câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Activity completion | Công việc được giao đã được thực hiện hoặc đánh dấu xong chưa? | Runbook đã được tạo và review |
| Demonstrated capability | Người, quy trình và công cụ có thực hiện thành công nhiệm vụ trong điều kiện xác định không? | On-call dùng runbook để xác định lỗi, giảm tác động và xác minh recovery trong diễn tập |
| Operational outcome | Dịch vụ và người dùng nhận được kết quả gì trong thực tế? | Sự cố được phát hiện sớm, giao dịch phục hồi đúng và không mất dữ liệu |

Completion là bằng chứng về tiến độ. Capability cần bằng chứng thực hành. Outcome cần dữ liệu phản ánh dịch vụ và business workflow. Không thể thay thế ba lớp này bằng một con số.

Ví dụ, “đã cấu hình backup” là completion; “restore rehearsal đạt RTO/RPO và kiểm tra tính toàn vẹn” là capability; “khi xảy ra sự cố, dịch vụ được phục hồi với mức mất dữ liệu trong giới hạn” là outcome.

## 2. Vì sao tỷ lệ hoàn tất dễ tạo cảm giác sẵn sàng giả

Tỷ lệ hoàn tất thường dễ thu thập hơn kết quả thực tế. Một task có thể được đánh dấu Done ngay khi tài liệu được tạo hoặc cấu hình được lưu, dù chưa kiểm tra:

- Người thực hiện có quyền truy cập và kỹ năng cần thiết không.
- Quy trình có hoạt động khi dependency lỗi không.
- Alert có phát hiện đúng tín hiệu và route tới đúng người không.
- Recovery có đạt thời gian và mức dữ liệu yêu cầu không.
- Runbook có thể được một người trực khác sử dụng không.
- Công cụ có hoạt động khi identity provider hoặc network chính gặp sự cố không.
- Kết quả có được xác nhận bằng evidence độc lập không.

Khi KPI chỉ thưởng cho số lượng task đóng, nhóm có động lực chia nhỏ công việc, đánh dấu sớm hoặc chọn việc dễ hoàn thành. Checklist có thể xanh lên trong khi các failure mode quan trọng vẫn chưa được thử.

Không cần loại bỏ completion metric. Cần đặt nó đúng vai trò: chỉ số tiến độ, đi kèm bằng chứng hiệu quả và guardrail readiness.

## 3. Không đồng nhất tài liệu tồn tại với khả năng sử dụng

Một tài liệu có thể đầy đủ về hình thức nhưng không hữu ích khi sự cố xảy ra:

- Runbook thiếu điều kiện dừng hoặc rollback boundary.
- Link dashboard hết hạn hoặc người trực không có quyền.
- Contact directory chứa lịch trực cũ.
- Recovery procedure phụ thuộc vào một cá nhân không có mặt.
- Hướng dẫn dùng lệnh hoặc tham số đã thay đổi.
- Tài liệu không nói cách xác minh kết quả sau thao tác.

Để chứng minh tài liệu có thể sử dụng, chọn người vận hành không phải tác giả và yêu cầu họ hoàn thành một tình huống đại diện trong môi trường an toàn. Quan sát xem họ có tìm đúng hướng dẫn, hiểu precondition, thực hiện bước được phép, nhận biết điểm cần escalation và xác minh kết quả hay không.

Tỷ lệ tài liệu được review là một metric tiến độ. Tỷ lệ runbook được thực hiện thành công theo kịch bản là một metric về capability. Số sự cố được xử lý đúng quy trình và thời gian phục hồi là các outcome cần theo dõi sau go-live.

## 4. Đo backup bằng khả năng restore

Backup job success rate không chứng minh dữ liệu có thể phục hồi. Một bản backup có thể bị lỗi, thiếu transaction log, thiếu encryption key hoặc không tương thích với phiên bản database hiện tại.

Đánh giá theo các lớp:

1. **Completion:** backup schedule và job đã được cấu hình.
2. **Execution:** job chạy thành công và tạo artifact theo lịch.
3. **Integrity:** artifact có thể đọc, checksum/metadata hợp lệ và dữ liệu nhất quán.
4. **Recovery capability:** nhóm có thể restore theo runbook trong môi trường phù hợp.
5. **Service recovery outcome:** ứng dụng và workflow nghiệp vụ hoạt động lại trong RTO/RPO.

Các bằng chứng nên gồm backup report, restore log, integrity check, timestamp dữ liệu phục hồi, thời gian từng bước và kết quả business validation. Không kết luận restore thành công chỉ vì database process đã khởi động.

## 5. Đo alert bằng khả năng phát hiện và gọi đúng người

Số lượng alert rule đã tạo không phản ánh khả năng phát hiện sự cố. Alert có thể không kích hoạt, tạo quá nhiều false positive, route sai rotation hoặc thiếu context để người trực hành động.

Đánh giá theo chuỗi:

- Tín hiệu cần phát hiện được xác định.
- Alert condition kích hoạt trong điều kiện test.
- Alert được gửi tới đúng primary on-call.
- Acknowledgement được ghi nhận trong mục tiêu.
- Secondary/escalation hoạt động khi primary không phản hồi.
- Người nhận xác định được service, impact và runbook.
- Hành động giảm tác động được thực hiện an toàn.

Page test chỉ xác minh một phần của chuỗi. Cần thêm scenario test để kiểm tra alert thực sự phát hiện symptom hoặc SLI breach. Sau go-live, theo dõi customer-detected incidents, MTTD, MTTA, actionable alert rate và alert noise.

## 6. Đo năng lực on-call bằng diễn tập và quan sát

Một người có tên trong rotation chưa chắc đã sẵn sàng trực. Họ có thể chưa được cấp quyền, không biết dependency owner hoặc không thể xác định khi nào cần dừng rollout.

Năng lực on-call có thể được xác minh qua:

- Kiểm tra page tới đúng người và backup.
- Yêu cầu người trực tìm dashboard và runbook.
- Diễn tập phân loại severity và đánh giá blast radius.
- Mô phỏng dependency timeout hoặc queue backlog.
- Quan sát escalation tới specialist và Incident Commander.
- Xác minh người trực biết giới hạn quyền và approval cần thiết.
- Kiểm tra handover khi ca trực thay đổi.

Đánh giá không chỉ xem người tham gia có nhớ câu trả lời. Cần quan sát quyết định, thứ tự hành động, cách dùng evidence và việc tránh thao tác nguy hiểm.

## 7. Đo runbook bằng khả năng hoàn thành nhiệm vụ

Runbook readiness nên được kiểm tra qua các tiêu chí:

- Người nhận nhiệm vụ có tìm được đúng runbook không?
- Preconditions và cảnh báo an toàn có rõ không?
- Các bước có thể thực hiện với quyền hiện có không?
- Có cách xác minh từng checkpoint không?
- Có stop condition và escalation path không?
- Có rollback/recovery path khi bước thất bại không?
- Một người khác có thể thực hiện mà không cần tác giả hướng dẫn trực tiếp không?
- Nội dung có được cập nhật sau khi hệ thống thay đổi không?

Có thể đo tỷ lệ scenario hoàn thành đúng quy trình, số bước cần trợ giúp ngoài dự kiến, số lỗi thao tác và thời gian hoàn thành. Không chỉ đếm số runbook hoặc số lần tài liệu được mở.

## 8. Đo DR bằng kết quả phục hồi end-to-end

Một bài DR có thể hoàn tất các bước hạ tầng nhưng chưa phục hồi được dịch vụ. Ví dụ, database đã restore nhưng application không có secret, certificate, DNS hoặc quyền truy cập để xử lý giao dịch.

Năng lực DR cần được kiểm chứng theo toàn bộ workflow:

1. Kích hoạt recovery theo đúng quyền và quy trình.
2. Khôi phục infrastructure và data.
3. Khôi phục identity, secret, certificate và network dependency.
4. Khởi động service và consumer theo thứ tự.
5. Kiểm tra consistency và reconciliation.
6. Chạy business transaction đại diện.
7. Đo RTO/RPO theo tiêu chí đã duyệt.
8. Xác nhận monitoring và on-call hoạt động trong môi trường recovery.

Completion rate của DR checklist không thể thay thế bằng chứng end-to-end. Cần ghi rõ các bước hoàn tất, bước thất bại, thời gian thực tế và phần còn chưa được kiểm chứng.

## 9. Thiết kế bộ chỉ số theo ba lớp

Một scorecard hữu ích nên có ít nhất ba lớp:

| Lớp | Metric ví dụ | Ý nghĩa |
|---|---|---|
| Progress/completion | Tỷ lệ action hoàn tất; tài liệu đã review; control đã cấu hình | Theo dõi tiến độ chuẩn bị |
| Demonstrated capability | Tỷ lệ exercise đạt tiêu chí; runbook execution success; restore rehearsal pass; page/escalation test pass | Đo năng lực đã được thực hành |
| Operational outcome | SLO attainment; customer-impacting incident; recovery time; data integrity; change failure | Đo kết quả trong vận hành |

Không nên cộng ba lớp thành một tỷ lệ duy nhất nếu chưa có mô hình trọng số được phê duyệt và kiểm chứng. Các gate bắt buộc cần được hiển thị riêng.

## 10. Định nghĩa completion rate đúng cách

Completion rate vẫn hữu ích khi denominator được xác định rõ:

\[
Completion\ Rate =
\frac{\text{Số action đủ điều kiện đã hoàn tất}}
{\text{Tổng action đến hạn trong scope}}
\times 100\%
\]

Định nghĩa cần làm rõ:

- Action nào nằm trong scope và vì sao.
- Action bị hủy hoặc thay đổi scope được xử lý thế nào.
- Done có cần reviewer xác nhận không.
- Action quá hạn hoặc blocked có được hiển thị riêng không.
- Một action được reopen có quay lại denominator không.
- Ai phê duyệt việc loại action khỏi scope.

Không tính action chưa đến hạn vào cùng denominator nếu mục tiêu là đo đúng hạn. Cũng không loại action blocked khỏi báo cáo mà không giải thích nguyên nhân và mức ảnh hưởng.

## 11. Định nghĩa capability success rate

Capability success rate đo số lần thực hiện đạt tiêu chí trong một tập scenario đã định:

\[
Capability\ Success\ Rate =
\frac{\text{Lần thực hiện đạt toàn bộ acceptance criteria}}
{\text{Lần thực hiện hợp lệ đã đánh giá}}
\times 100\%
\]

Mỗi lần thực hiện cần có scenario, điều kiện bắt đầu, vai trò, build/config, expected result, observed result và evidence. Một lần diễn tập chỉ được tính là đạt khi tất cả tiêu chí bắt buộc đã đạt; không lấy trung bình các bước để che một bước critical thất bại.

Chỉ số này cũng có giới hạn. Một nhóm có thể đạt 100% trên hai scenario đơn giản nhưng chưa kiểm tra các tình huống quan trọng. Vì vậy, cần công bố số lượng, độ khó, phạm vi và coverage của scenario.

## 12. Định nghĩa outcome metric

Outcome metric phản ánh kết quả dịch vụ hoặc khách hàng nhận được. Ví dụ:

- Tỷ lệ workflow nghiệp vụ hoàn tất hợp lệ.
- SLO attainment theo cửa sổ đã định.
- Số incident có customer impact.
- MTTD, MTTA và MTTR với định nghĩa nhất quán.
- Tỷ lệ phục hồi đạt RTO/RPO.
- Tỷ lệ giao dịch trùng hoặc sai dữ liệu.
- Change failure rate.
- Tỷ lệ issue tái diễn sau remediation.

Outcome cần phân đoạn theo service tier, workflow, region và dependency. Một chỉ số tổng hợp tốt có thể che giấu một luồng critical đang thất bại.

## 13. Kết hợp leading và lagging indicators

Leading indicators cho thấy năng lực hoặc điều kiện trước khi xảy ra hậu quả:

- Tỷ lệ restore rehearsal đạt.
- Tỷ lệ page/escalation test thành công.
- Tỷ lệ dependency critical có backup contact.
- Tỷ lệ runbook scenario được người khác tác giả thực hiện đạt.
- Số action critical quá hạn.
- Capacity/quota headroom và forecast.

Lagging indicators phản ánh điều đã xảy ra:

- Incident và customer impact.
- SLO miss.
- Thời gian phục hồi thực tế.
- Change-related incident.
- Data loss hoặc reconciliation failure.
- Tái diễn cùng nguyên nhân.

Không dùng leading indicator như cam kết outcome. Có diễn tập tốt không đảm bảo không có incident mới; có ít incident cũng không chứng minh năng lực đã được kiểm tra.

## 14. Đánh giá độ khó và tính đại diện của exercise

Kết quả exercise chỉ có ý nghĩa khi scenario đại diện cho rủi ro cần kiểm chứng.

Một scenario nên nêu:

- Failure mode hoặc capability cần xác minh.
- Service, dependency và workflow nằm trong scope.
- Tải, dữ liệu và trạng thái ban đầu.
- Vai trò tham gia và mức độ hỗ trợ được phép.
- Tín hiệu để phát hiện.
- Quyết định và hành động cần thực hiện.
- Expected outcome và giới hạn thời gian.
- Tiêu chí dừng để bảo vệ môi trường.

Nên bao phủ happy path, failure path, degraded mode, recovery và tình huống nhiều dependency cùng bị ảnh hưởng. Không dùng một bài tabletop đơn giản để thay cho restore rehearsal hoặc test quyền production nếu những năng lực đó cần được thực hành trực tiếp.

## 15. Dùng mức độ hỗ trợ để đánh giá tính tự chủ

Khi đánh giá exercise, ghi nhận nhóm cần bao nhiêu trợ giúp:

| Mức | Mô tả |
|---|---|
| 0 | Tự thực hiện đúng quy trình, không cần trợ giúp ngoài tài liệu và công cụ đã bàn giao |
| 1 | Cần nhắc nhẹ hoặc làm rõ một điểm không ảnh hưởng quyết định critical |
| 2 | Cần specialist hướng dẫn hoặc can thiệp ở một bước quan trọng |
| 3 | Không thể tiếp tục nếu không có tác giả/chuyên gia trực tiếp thực hiện |

Thang này là ví dụ để theo dõi mức tự chủ, không phải thang chuẩn chung. Với nhiệm vụ critical, mức hỗ trợ 2 hoặc 3 có thể cho thấy nhóm nhận chưa đủ năng lực độc lập, dù cuối cùng exercise hoàn tất.

Không đánh giá người tham gia dựa trên việc họ nhớ hết lệnh. Khả năng tìm tài liệu đúng, nhận biết giới hạn, yêu cầu trợ giúp đúng lúc và không vượt quyền cũng là năng lực vận hành tốt.

## 16. Đánh giá freshness của bằng chứng

Một exercise đạt từ sáu tháng trước có thể không còn phản ánh trạng thái hiện tại nếu service, dependency, quyền truy cập hoặc roster đã thay đổi.

Mỗi evidence nên có:

- Ngày và thời gian kiểm tra.
- Build/config/environment.
- Scenario và acceptance criteria.
- Người thực hiện và người review.
- Kết quả cùng reference log/trace/report.
- Thay đổi hệ thống kể từ lần kiểm tra.
- Ngày cần kiểm tra lại hoặc trigger kiểm tra lại.

Xác định freshness theo risk và tốc độ thay đổi. Alert routing có thể cần xác minh sau khi đổi rotation; restore procedure cần chạy lại sau thay đổi engine, encryption key hoặc backup architecture.

Không dùng nhãn “đã test” nếu không biết test khi nào và với phiên bản nào.

## 17. Kiểm tra evidence độc lập

Người thực hiện không nên là người duy nhất tự xác nhận mọi kết quả critical. Independent review có thể gồm:

- Reviewer quan sát exercise.
- Người nhận bàn giao thực hiện runbook.
- Service Owner xác nhận business acceptance.
- Data Owner xác nhận integrity/reconciliation.
- Security xác nhận control/access evidence.
- Incident manager review timeline và escalation.

Độc lập không nhất thiết có nghĩa là một bộ phận audit riêng. Điều quan trọng là người xác nhận có đủ hiểu biết, không chỉ dựa vào lời tự báo cáo của người thực hiện và có thể kiểm tra evidence.

## 18. Đo hiệu quả remediation bằng kết quả sau hành động

Action item đóng không có nghĩa risk đã giảm. Sau remediation, cần kiểm tra lại:

- Control mới có hoạt động trong điều kiện mục tiêu không?
- Capability test có đạt hơn trước không?
- Outcome metric có cải thiện không?
- Vấn đề có tái diễn không?
- Có phát sinh tác động phụ hoặc toil mới không?
- Có cần cập nhật runbook, dashboard và training không?

Ví dụ, thêm alert route là action completion. Page test thành công là capability evidence. MTTD giảm và số incident do phát hiện muộn giảm là outcome cần theo dõi.

Nếu outcome chưa thay đổi, không nhất thiết action vô ích; có thể thời gian quan sát chưa đủ hoặc yếu tố khác đang chi phối. Ghi nhận giả thuyết, thời gian đo và giới hạn attribution.

## 19. Tránh dùng một điểm readiness tổng hợp

Một điểm tổng có thể che khuất failure critical. Ví dụ:

- 98% task hoàn tất nhưng chưa có restore evidence.
- 100% alert rule được tạo nhưng page routing chưa được thử.
- 95% training hoàn thành nhưng người trực chưa có production access.
- 100% deployment checklist hoàn tất nhưng rollback không khả thi sau migration.

Nên hiển thị:

- Gate bắt buộc: Pass/Fail/Not verified.
- Completion progress.
- Demonstrated capability.
- Operational outcome baseline hoặc kết quả sau go-live.
- Open defect, limitation và residual risk.
- Điều kiện và người phê duyệt cho ngoại lệ.

Nếu tổ chức vẫn dùng composite score, phải công khai cách tính, trọng số, mẫu số và quy tắc override. Không cho phép điểm cao ở hạng mục ít quan trọng bù cho một gate critical chưa đạt.

## 20. Xây dựng readiness gate theo năng lực

Một gate nên nêu capability cần có, cách chứng minh và ngưỡng chấp nhận:

| Capability | Bằng chứng cần có | Ví dụ tiêu chí |
|---|---|---|
| Detect incident | Alert scenario và page routing test | Tín hiệu critical được phát hiện và tới đúng rotation |
| Triage | Tabletop hoặc incident simulation | Người trực xác định severity, scope và escalation đúng |
| Mitigate | Runbook execution/rehearsal | Hành động an toàn và đạt checkpoint |
| Recover data | Restore rehearsal | Integrity đạt, RTO/RPO trong mục tiêu |
| Release safely | Canary/rollback exercise | Stop condition và rollback boundary được chứng minh |
| Coordinate | Bridge/contact test | Đúng vai trò, kênh và dependency owner tham gia |
| Support customer | Support handover scenario | Support biết trạng thái, workaround và escalation |

Tiêu chí phải phù hợp service tier. Nếu một capability không áp dụng, ghi lý do và người chấp nhận thay vì tự động đánh dấu Pass.

## 21. Phân biệt Not tested, Failed và Not applicable

Các trạng thái cần rõ:

- **Passed:** đã thực hiện và đạt đầy đủ tiêu chí.
- **Failed:** đã thực hiện nhưng không đạt.
- **Not tested:** chưa có lần kiểm chứng hợp lệ.
- **Blocked:** không thể thực hiện do prerequisite hoặc môi trường.
- **Not applicable:** capability không thuộc scope theo quyết định có thẩm quyền.
- **Inconclusive:** có thực hiện nhưng evidence không đủ để kết luận.

Not tested không phải Pass. Blocked cũng không phải Not applicable. Not applicable cần có rationale và approval, nhất là khi capability thường được yêu cầu cho service tier tương tự.

Khi tổng hợp coverage, hiển thị riêng từng trạng thái và denominator. Không loại Not tested khỏi báo cáo chỉ để tỷ lệ Pass cao hơn.

## 22. Quản lý action và exception

Mỗi gap cần được chuyển thành một trong các quyết định:

- Khắc phục và kiểm tra lại trước go-live.
- Giảm phạm vi hoặc thay đổi cách triển khai.
- Bổ sung mitigation có thể kiểm chứng.
- Chấp nhận residual risk đúng thẩm quyền, có thời hạn.
- Hoãn quyết định để thu thập thêm evidence.
- No-go nếu vi phạm gate bắt buộc hoặc vượt risk appetite.

Action cần có owner, due date, acceptance criteria, evidence cần cung cấp và reviewer. Exception cần có phạm vi, người chấp nhận, expiry, trigger review và điều kiện mất hiệu lực.

Không dùng trạng thái “in progress” vô thời hạn để che một blocker. Nếu deadline trễ, phải đánh giá lại readiness và escalation.

## 23. Theo dõi trend thay vì một snapshot

Một lần exercise pass là một snapshot. Theo dõi theo thời gian giúp biết năng lực có duy trì hay suy giảm:

- Restore success và RTO trend theo lần rehearsal.
- Page acknowledgement và escalation success theo rotation.
- Runbook execution success theo phiên bản tài liệu.
- Incident recurrence sau remediation.
- Số finding critical được phát hiện sau go-live.
- Tỷ lệ action được xác minh thay vì chỉ đóng.
- Số lần cần gọi tác giả để hoàn thành nhiệm vụ.
- Coverage theo service tier và dependency.

So sánh cần giữ định nghĩa, scenario và điều kiện tương đương. Nếu scenario khó hơn hoặc scope rộng hơn, ghi rõ thay đổi; không diễn giải điểm giảm là năng lực kém đi nếu bài test mới khắt khe hơn.

## 24. Tránh hành vi thao túng chỉ số

Khi completion rate trở thành KPI duy nhất, có thể xuất hiện:

- Chia nhỏ task để tăng số lượng Done.
- Đóng task khi tài liệu được tạo nhưng chưa được thử.
- Đánh dấu Not applicable để loại gate khó.
- Chạy lại exercise tới khi có một lần Pass và bỏ lần Fail.
- Chọn scenario dễ thay cho failure mode quan trọng.
- Để tác giả runbook tự thực hiện và tự xác nhận.
- Đóng action ngay sau khi merge code.
- Giảm severity hoặc thay đổi denominator để báo cáo đẹp hơn.

Guardrail nên gồm:

- Review độc lập các gate critical.
- Lưu toàn bộ lần chạy, kể cả fail và blocked.
- Version hóa metric definition và scenario.
- Công bố denominator, exclusions và Not applicable.
- Lấy mẫu evidence và kiểm tra freshness.
- Đo capability và outcome song song với completion.
- Không xếp hạng team bằng một metric đơn lẻ.
- Ghi nhận dissent và risk acceptance.

Mục tiêu của đo lường là cải thiện năng lực và kết quả, không tạo áp lực làm đẹp dashboard.

## 25. Ví dụ scorecard ba lớp

| Hạng mục | Completion | Capability evidence | Operational outcome |
|---|---|---|---|
| Backup/restore | Backup policy được phê duyệt | Restore rehearsal và integrity check đạt | RTO/RPO thực tế đáp ứng mục tiêu |
| Alert/on-call | Alert rule và roster được cấu hình | Page, acknowledgement và escalation test đạt | MTTD/MTTA và customer impact theo dõi được |
| Runbook | Runbook được review | Người không phải tác giả thực hiện scenario đạt | MTTR và lỗi thao tác giảm |
| Release | Checklist và rollback plan được ghi | Canary/rollback rehearsal đạt | Change failure và rollback incident được kiểm soát |
| Dependency | Contact matrix hoàn tất | Contact test và provider escalation được xác minh | Dependency incident được xử lý trong mục tiêu |
| Security access | Access policy được ban hành | Access review và break-glass exercise đạt | Unauthorized access và access delay được kiểm soát |

Một dòng chỉ được đánh giá đầy đủ khi cả ba lớp được xem xét. Nếu capability chưa được kiểm tra, ghi Not tested; không suy ra từ completion.

## 26. Ví dụ: checklist DR đạt 100% nhưng restore thất bại

Một nhóm đánh dấu hoàn tất mọi mục trong checklist DR: backup schedule, storage, tài liệu và danh sách người liên hệ. Trong buổi restore rehearsal, nhóm phát hiện encryption key không có trong recovery environment và application không thể đọc dữ liệu.

Phân tích:

- Completion: 100% theo checklist đã định.
- Capability: Failed vì restore workflow không hoàn tất.
- Outcome: RTO không đạt và business transaction chưa phục hồi.
- Finding: key recovery và dependency readiness chưa được kiểm chứng.
- Decision: No-go hoặc Hold theo service tier và risk policy.
- Action: hoàn thiện key recovery, kiểm tra quyền break-glass, chạy lại restore end-to-end và xác nhận dữ liệu.

Ví dụ cho thấy checklist có thể không bao gồm đúng điều kiện quyết định khả năng phục hồi. Cần cập nhật scenario và acceptance criteria sau khi xử lý.

## 27. Ví dụ: đào tạo hoàn tất nhưng on-call chưa tự chủ

100% thành viên on-call đã tham dự buổi training. Trong simulation, người trực nhận page nhưng không biết dashboard nào phản ánh business impact, gọi nhầm dependency team và không xác định được khi nào cần Incident Commander.

Phân tích:

- Completion: training attendance đạt.
- Capability: triage/escalation chưa đạt.
- Outcome risk: incident có thể kéo dài do chậm xác định owner.
- Action: cập nhật runbook và contact tree, thực hiện simulation lại với người trực khác.
- Acceptance: chỉ xác nhận năng lực sau khi người nhận thực hiện đúng scenario và reviewer kiểm tra evidence.

Attendance là bằng chứng tham gia, không phải bằng chứng thành thạo.

## 28. Ví dụ: tất cả alert đã cấu hình nhưng không phát hiện sự cố

Monitoring dashboard có đầy đủ biểu đồ và alert rule. Trong production, một lỗi business transaction tăng nhưng không có alert vì rule chỉ theo CPU và HTTP 5xx; API vẫn trả 200.

Phân tích:

- Completion: cấu hình dashboard/alert đạt.
- Capability: detection coverage không đạt cho business failure mode.
- Outcome: khách hàng phát hiện vấn đề trước đội vận hành.
- Action: bổ sung business SLI, synthetic transaction và alert route; kiểm tra bằng failure injection an toàn.
- Validation: xác nhận tín hiệu được phát hiện, page tới đúng người và runbook hỗ trợ triage.

Không dùng số lượng dashboard hoặc alert rule làm đại diện cho observability readiness.

## 29. Mẫu báo cáo năng lực vận hành

Một báo cáo có thể tổ chức như sau:

~~~yaml
operational_capability:
  service: orders-service
  release: "2026.12.1"
  assessment_window: "2026-12-01"
  capabilities:
    - id: data.restore
      completion:
        status: done
        evidence: "backup-policy-review"
      exercise:
        status: failed
        scenario: "restore-primary-database"
        evidence: "restore-run-044"
        acceptance: "RTO <= approved target; integrity checks pass"
      outcome:
        status: not-demonstrated
        measured_rto: null
      gap: "Recovery key unavailable in target environment"
      owner: "database-platform"
      decision: hold
    - id: incident.detection
      completion:
        status: done
        evidence: "alert-rule-review"
      exercise:
        status: passed
        scenario: "business-error-rate-increase"
        evidence: "alert-exercise-018"
      outcome:
        status: monitoring
      owner: "sre-operations"
      decision: accepted
~~~

Đây là ví dụ cấu trúc, không phải schema bắt buộc. Reference phải trỏ tới evidence thực. Trạng thái chưa chứng minh không được coi là kết quả đạt; cần có quyết định và owner cho phần chưa xác minh.

## 30. Xác định tiêu chí kết thúc exercise

Một exercise chỉ được tính là đạt khi:

- Scenario và scope đã được phê duyệt.
- Điều kiện bắt đầu đúng và được ghi nhận.
- Vai trò tham gia phù hợp với vận hành thực tế.
- Hành động tuân thủ quyền và quy trình.
- Expected outcome đạt.
- Thời gian và dữ liệu nằm trong mục tiêu nếu có.
- Không có tác động ngoài ý muốn chưa xử lý.
- Evidence đủ để reviewer kiểm tra.
- Finding phát sinh được ghi nhận.

Nếu exercise bị dừng vì an toàn, ghi là Aborted/Blocked hoặc trạng thái tương ứng; không coi là Failed của sản phẩm nếu nguyên nhân là điều kiện dừng được kích hoạt đúng. Tuy nhiên, năng lực chưa được chứng minh và cần có kế hoạch tiếp theo.

## 31. Thiết kế review sau exercise

Sau mỗi exercise hoặc rehearsal, tổ chức debrief:

1. Mục tiêu và acceptance criteria có phù hợp không?
2. Người tham gia có tìm đúng thông tin và công cụ không?
3. Có bước nào phụ thuộc vào kiến thức ngầm của tác giả không?
4. Quyết định và escalation có đúng thời điểm không?
5. Công cụ, quyền và dependency có hoạt động không?
6. Kết quả có đạt RTO/RPO/SLO hoặc business criteria không?
7. Evidence có đầy đủ và có thể truy vết không?
8. Gap nào cần sửa trước lần kiểm tra tiếp theo?
9. Ai sở hữu action và khi nào cần retest?

Debrief tập trung vào hệ thống, quy trình và điều kiện làm việc. Không dùng simulation để quy lỗi cá nhân; mục tiêu là tìm ra vì sao tổ chức khó thực hiện nhiệm vụ trong điều kiện đã mô phỏng.

## 32. Đưa capability metrics vào Operational Readiness Review

ORR cần kiểm tra liệu các hoạt động được đánh dấu hoàn tất có chuyển thành năng lực vận hành đã được chứng minh hay chưa.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Completion semantics | Done được định nghĩa thế nào và ai xác nhận? | Action policy và closure evidence |
| Capability coverage | Năng lực critical nào đã được thực hành? | Scenario matrix và exercise report |
| Runbook usability | Người không phải tác giả có thực hiện được không? | Observed runbook execution |
| Alert/on-call | Detection, page, acknowledgement và escalation có hoạt động không? | Alert exercise và paging record |
| Recovery | Restore và business recovery có đạt RTO/RPO không? | Restore rehearsal, integrity check và timeline |
| Release safety | Canary, stop condition và rollback đã được chứng minh chưa? | Release rehearsal và rollback evidence |
| Coordination | Dependency owner và bridge có phản hồi đúng không? | Contact/bridge test và incident simulation |
| Evidence quality | Kết quả có scope, timestamp, version và reviewer không? | Evidence index và review record |
| Outcome | Dịch vụ có đạt SLI/SLO và business objective không? | Production telemetry và service report |
| Exceptions | Not tested, blocked và risk acceptance có owner không? | Limitation/risk register |
| Improvement | Action đã làm capability/outcome thay đổi chưa? | Before/after exercise và outcome trend |
| Governance | Gate critical có được giữ riêng khỏi completion score không? | ORR decision log và approval |

Trước buổi review, Service Owner nên chuẩn bị completion report, capability matrix, exercise evidence, outcome baseline, open gap, risk acceptance và remediation plan. Reviewer cần kiểm tra ít nhất các capability critical và lấy mẫu evidence thay vì chỉ xem tổng phần trăm.

Nếu completion cao nhưng capability chưa được chứng minh, ORR phải phản ánh đúng trạng thái chưa xác minh. Có thể yêu cầu exercise bổ sung, giảm phạm vi go-live hoặc Hold/No-go theo service tier và risk policy.

## 33. Checklist tránh dùng completion thay cho capability

1. Completion, demonstrated capability và operational outcome được báo cáo riêng.
2. Định nghĩa Done và denominator của completion rate được công khai.
3. Task critical chỉ đóng khi acceptance criteria và evidence đạt.
4. Runbook được người không phải tác giả thực hiện thử.
5. Alert được kiểm tra từ detection tới đúng on-call và escalation.
6. On-call chứng minh được triage, access và phối hợp dependency.
7. Backup được restore thử và kiểm tra integrity.
8. DR test đi tới business transaction, không dừng ở infrastructure.
9. Release stop condition, rollback boundary và recovery được diễn tập.
10. Exercise có scenario, điều kiện, vai trò và tiêu chí rõ.
11. Kết quả Failed, Blocked, Not tested và Not applicable được phân biệt.
12. Mọi lần chạy, kể cả thất bại, được lưu lại.
13. Evidence có timestamp, version, scope và reviewer.
14. Mức hỗ trợ cần thiết trong exercise được ghi nhận.
15. Capability coverage phản ánh độ khó và mức độ critical của scenario.
16. Outcome metric được theo dõi sau go-live.
17. Remediation được xác minh bằng retest và before/after outcome.
18. Gate bắt buộc không bị bù trừ bởi điểm completion ở hạng mục khác.
19. Exception có owner, expiry và trigger review.
20. ORR decision dựa trên capability evidence, outcome và residual risk.

Tỷ lệ hoàn tất giúp biết công việc chuẩn bị đã tiến tới đâu; nó không chứng minh dịch vụ có thể được vận hành an toàn. Khi tổ chức kiểm tra người, quy trình và công cụ qua scenario đại diện, đo kết quả thực tế và giữ riêng các gate critical, quyết định readiness sẽ phản ánh năng lực thực sự thay vì trạng thái của checklist.
