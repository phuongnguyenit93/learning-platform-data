# Chọn chỉ số phản ánh chất lượng đánh giá và kết quả vận hành

Operational Readiness Review (ORR) chỉ tạo ra giá trị khi tổ chức có thể biết việc đánh giá đã đủ tin cậy hay chưa và dịch vụ thực sự vận hành ra sao sau khi go-live. Một checklist có nhiều ô được đánh dấu hoàn tất không chứng minh dịch vụ ổn định; ngược lại, một dịch vụ chưa phát sinh incident trong vài ngày đầu cũng chưa chắc đã sẵn sàng. Cần chọn các chỉ số phản ánh cả **chất lượng của quá trình đánh giá** lẫn **kết quả vận hành sau triển khai**.

Chỉ số tốt giúp trả lời những câu hỏi cụ thể: các yêu cầu quan trọng có bằng chứng không, rủi ro được phát hiện trước release hay lọt sang production, alert có gọi đúng người, sự cố được phát hiện và khôi phục trong mục tiêu không, thay đổi có gây suy giảm dịch vụ không, và các hành động cải tiến có làm giảm vấn đề lặp lại không. Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, owner, chu kỳ xem xét và hành động khi vượt ngưỡng.

Không nên dùng một điểm tổng hợp duy nhất để tuyên bố readiness. Cần một bộ chỉ số cân bằng, có thể phân tích theo service tier, workflow, release, dependency và thời gian. Các chỉ số hỗ trợ quyết định; chúng không thay thế bằng chứng định tính, tiêu chí bắt buộc hoặc quyền chấp nhận rủi ro của người có thẩm quyền.

## 1. Hai nhóm kết quả cần đo

Một chương trình readiness nên phân biệt hai nhóm:

| Nhóm | Câu hỏi chính | Ví dụ |
|---|---|---|
| Chất lượng đánh giá (assessment quality) | Quá trình đánh giá có đầy đủ, đúng trọng tâm, dựa trên bằng chứng và phát hiện vấn đề trước go-live không? | Tỷ lệ yêu cầu critical có evidence hợp lệ; tỷ lệ finding được phát hiện trước production |
| Kết quả vận hành (operational outcomes) | Dịch vụ có đáp ứng nhu cầu người dùng và được vận hành, hỗ trợ, phục hồi hiệu quả không? | SLO attainment; incident severity; MTTR; change failure rate; restore test success |

Hai nhóm có quan hệ nhưng không đồng nhất. Assessment quality tốt làm tăng khả năng phát hiện và xử lý gap trước release; nó không đảm bảo không có lỗi mới. Operational outcome tốt trong một tuần không chứng minh quá trình đánh giá đã đầy đủ nếu chưa có tải cao, chu kỳ batch hoặc tình huống phục hồi.

Nên theo dõi cả hai theo thời gian để biết chất lượng đánh giá có liên hệ với kết quả vận hành hay không.

## 2. Bắt đầu từ mục tiêu và quyết định cần hỗ trợ

Không chọn metric chỉ vì công cụ monitoring đã có sẵn. Trước tiên, xác định quyết định mà chỉ số cần hỗ trợ:

- Có đủ bằng chứng để qua readiness gate không?
- Có gap critical nào chưa được xử lý hoặc chấp nhận đúng thẩm quyền?
- Có cần hoãn go-live, giảm phạm vi hoặc bổ sung mitigation không?
- Alert và on-call có phát hiện được suy giảm trước khi khách hàng báo không?
- Thay đổi có làm tăng incident hoặc tiêu thụ error budget không?
- Năng lực hệ thống có đủ cho tải dự kiến và tăng trưởng không?
- Backup, restore và recovery có đạt mục tiêu đã duyệt không?
- Action sau ORR có thực sự giảm tái diễn?

Mỗi metric cần gắn với ít nhất một mục tiêu, một người sử dụng kết quả và một hành động có thể thực hiện. Nếu không biết ai sẽ làm gì khi chỉ số thay đổi, metric đó có thể chỉ tạo thêm báo cáo.

## 3. Xây dựng cây chỉ số từ mục tiêu dịch vụ

Có thể tổ chức metric theo các lớp:

1. **Business outcome:** người dùng hoàn tất được nghiệp vụ quan trọng, dữ liệu và giao dịch chính xác.
2. **Service reliability:** availability, latency, correctness và freshness đáp ứng SLI/SLO.
3. **Operational capability:** phát hiện, phản ứng, khôi phục, capacity và continuity hoạt động được.
4. **Assessment quality:** yêu cầu được bao phủ, evidence đáng tin cậy, finding được xử lý và risk được quyết định.
5. **Improvement effectiveness:** hành động đã hoàn tất và làm thay đổi kết quả đo được.

Ví dụ, mục tiêu “khách hàng có thể hoàn tất thanh toán” có thể liên kết tới business success rate, payment API availability, duplicate transaction rate, provider dependency health, alert detection time và test coverage của luồng lỗi. Không nên chỉ đo uptime của service nếu người dùng vẫn không thể hoàn tất giao dịch.

## 4. Phân biệt leading và lagging indicators

**Leading indicator** cho biết điều kiện hoặc năng lực có thể dự báo vấn đề trước khi hậu quả xảy ra. **Lagging indicator** ghi nhận kết quả sau khi sự kiện đã xảy ra.

| Loại | Ví dụ | Cách sử dụng |
|---|---|---|
| Leading | Tỷ lệ alert route được test; phần trăm backup restore rehearsal đạt; quota headroom; số action quá hạn | Phát hiện điểm yếu và can thiệp trước khi incident xảy ra |
| Lagging | Số incident khách hàng bị ảnh hưởng; SLO miss; data loss; thời gian khôi phục; change failure | Đánh giá kết quả thực tế và xác định vấn đề cần cải tiến |

Không dùng leading indicator thay cho outcome. Có đủ runbook chưa chứng minh người trực có thể xử lý; có page test thành công chưa chứng minh alert sẽ phát hiện đúng tình huống. Cũng không chỉ nhìn lagging indicator, vì chờ incident xảy ra mới nhận ra thiếu sót có thể quá muộn.

## 5. Nguyên tắc thiết kế metric

Một metric có ích nên đáp ứng:

- **Rõ nghĩa:** mọi người hiểu cùng một định nghĩa.
- **Liên quan:** phản ánh mục tiêu hoặc quyết định cụ thể.
- **Có thể hành động:** khi thay đổi có owner và phản ứng phù hợp.
- **Có nguồn tin cậy:** dữ liệu được thu thập nhất quán và có thể truy vết.
- **Có ngữ cảnh:** ghi rõ service, tier, workflow, release và time window.
- **Có thể so sánh:** định nghĩa và mẫu số ổn định qua các kỳ.
- **Đúng tần suất:** cập nhật đủ nhanh cho quyết định cần đưa ra.
- **Có guardrail:** tránh tối ưu một chỉ số làm hại chất lượng khác.

Không phải mọi chỉ số đều cần realtime. Readiness evidence có thể được review theo từng release; SLI cần cập nhật thường xuyên hơn; trend cải tiến có thể được xem theo tháng hoặc quý.

## 6. Viết metric definition trước khi tạo dashboard

Mỗi metric cần có một data contract hoặc dictionary entry:

| Trường | Câu hỏi cần ghi |
|---|---|
| Name/ID | Chỉ số có tên và định danh ổn định nào? |
| Purpose | Quyết định hoặc mục tiêu nào được hỗ trợ? |
| Definition | Tử số, mẫu số và điều kiện tính là gì? |
| Unit | Phần trăm, giây, request, incident hay ngày? |
| Scope | Service, endpoint, tenant, region hay release nào? |
| Window | Theo phút, giờ, ngày, rolling 28 ngày hay release? |
| Source | Metric, event, test report, ticket hay audit record nào? |
| Owner | Ai chịu trách nhiệm về định nghĩa và chất lượng dữ liệu? |
| Target/threshold | Mục tiêu, warning và critical threshold là gì? |
| Exclusions | Điều kiện nào được loại khỏi phép tính và vì sao? |
| Segmentation | Có cần phân tích theo tier, workflow hoặc dependency không? |
| Action | Khi vượt ngưỡng thì ai làm gì? |

Định nghĩa cần được version hóa. Nếu thay cách tính, ghi thời điểm hiệu lực và không so sánh trực tiếp chuỗi dữ liệu cũ/mới nếu hai định nghĩa không tương đương.

## 7. Chỉ số về độ bao phủ yêu cầu và readiness controls

Các chỉ số coverage giúp xác định phần nào của service đã được đánh giá:

- Tỷ lệ yêu cầu critical có test case hoặc control tương ứng.
- Tỷ lệ yêu cầu có evidence được review và chấp nhận.
- Tỷ lệ dependency critical có owner và health check.
- Tỷ lệ failure scenario quan trọng đã được kiểm thử.
- Tỷ lệ control bắt buộc có bằng chứng gần thời điểm go-live.
- Số gate bắt buộc chưa đạt.

Ví dụ:

\[
Evidence\ Coverage = \frac{\text{Số yêu cầu áp dụng có evidence hợp lệ}}{\text{Tổng số yêu cầu áp dụng}} \times 100\%
\]

Mẫu số phải chỉ bao gồm yêu cầu áp dụng theo scope đã được phê duyệt. Cần công bố số lượng Not Applicable và ai đã chấp nhận loại trừ.

Coverage 98% không tự động là Go nếu 2% còn thiếu liên quan tới restore, security hoặc một workflow critical. Báo cáo phải hiển thị riêng các gate bắt buộc và severity của gap.

## 8. Đo chất lượng evidence

Không phải evidence nào cũng có giá trị như nhau. Một link tồn tại không có nghĩa evidence đầy đủ, đúng phiên bản hoặc được review.

Có thể theo dõi:

- Tỷ lệ evidence có nguồn, timestamp và run/build ID.
- Tỷ lệ evidence còn hiệu lực tại thời điểm ORR.
- Tỷ lệ evidence được reviewer chấp nhận.
- Tỷ lệ kết luận có thể truy ngược tới test, log, trace hoặc record gốc.
- Số evidence bị từ chối do thiếu context hoặc không đại diện.
- Số control chỉ có self-attestation mà chưa được kiểm chứng.

Ví dụ:

\[
Evidence\ Validity\ Rate = \frac{\text{Evidence được review và chấp nhận}}{\text{Evidence đã được review}} \times 100\%
\]

Chỉ số này không thay thế đánh giá nội dung. Reviewer cần định nghĩa tiêu chí hợp lệ, ví dụ đúng scope, đúng version, đủ context, không hết hạn và hỗ trợ được kết luận.

## 9. Đo khả năng truy vết và tính tái lập

Một assessment đáng tin cậy phải cho phép người khác kiểm tra cách đi từ yêu cầu tới kết luận.

Các metric tham khảo:

- Tỷ lệ finding có liên kết tới requirement/risk/test/evidence.
- Tỷ lệ test run có build, config và environment metadata.
- Tỷ lệ test quan trọng có expected và observed result.
- Tỷ lệ defect có reproduction steps và correlation ID.
- Tỷ lệ kết quả quan trọng có thể tái chạy hoặc tái xác minh.
- Số kết luận bị thay đổi sau independent review vì thiếu bằng chứng.

Không coi mọi kiểm thử đều phải tái lập hoàn toàn; một số sự kiện bên ngoài hoặc dữ liệu production không thể tái tạo nguyên trạng. Trong trường hợp đó, lưu snapshot, query, timestamp và điều kiện đủ để kiểm tra kết luận.

## 10. Đo khả năng phát hiện gap trước production

Một mục tiêu quan trọng của ORR là phát hiện vấn đề trước khi người dùng production chịu tác động.

Có thể theo dõi:

- Số finding được phát hiện trong design/readiness/test trước go-live.
- Số issue cùng loại chỉ xuất hiện sau go-live.
- Tỷ lệ incident production có nguyên nhân thuộc một control/gap đã biết.
- Tỷ lệ defect critical được đóng và retest trước release.
- Số finding bị reopen sau khi được đánh dấu hoàn tất.
- Số risk acceptance hết hạn nhưng chưa review.

Không đánh giá nhóm tốt hơn chỉ vì phát hiện ít finding. Ít finding có thể phản ánh hệ thống tốt, nhưng cũng có thể do assessment hời hợt. Cần đối chiếu với coverage, evidence quality và các vấn đề lọt sang production.

Một chỉ số hữu ích là *readiness escape*: vấn đề đáng lẽ có thể được phát hiện trong scope đánh giá nhưng chỉ được phát hiện sau khi go-live. Cần định nghĩa tiêu chí attribution và review nguyên nhân, không tự động quy lỗi cho reviewer.

## 11. Đo thời gian và hiệu quả của quá trình assessment

Có thể đo:

- Thời gian từ khi yêu cầu ORR tới khi có quyết định.
- Thời gian chờ evidence từ các owner.
- Thời gian xử lý blocker theo severity.
- Tỷ lệ review hoàn tất đúng lịch.
- Tỷ lệ action đóng đúng hạn.
- Số vòng review lại do evidence thiếu hoặc scope thay đổi.

Tách thời gian làm việc thực tế khỏi thời gian chờ phụ thuộc. Một ORR kéo dài vì phát hiện blocker quan trọng có thể là kết quả tốt hơn một ORR nhanh nhưng bỏ qua vấn đề.

Không tối ưu thời gian review bằng cách giảm số reviewer, bỏ bước kiểm chứng hoặc hạ tiêu chí evidence. Tốc độ chỉ có ý nghĩa khi chất lượng quyết định được duy trì.

## 12. Theo dõi finding và remediation

Các chỉ số finding nên giúp biết vấn đề có được xử lý tận gốc không:

- Finding theo severity, category và service.
- Tỷ lệ finding có owner và due date.
- Tỷ lệ remediation hoàn tất đúng hạn.
- Median/percentile age của finding còn mở.
- Tỷ lệ finding bị reopen.
- Tỷ lệ action có acceptance evidence.
- Số risk acceptance quá hạn.
- Tỷ lệ corrective action làm giảm recurrence.

Ví dụ:

\[
On\text{-}time\ Closure = \frac{\text{Action đóng đúng hoặc trước due date}}{\text{Action đến hạn trong kỳ}} \times 100\%
\]

Phân biệt action được đánh dấu Done với action đã được reviewer xác minh. Một ticket đóng vì code đã merge chưa chứng minh alert, runbook hoặc recovery test đã đạt.

## 13. Chỉ số SLI/SLO và trải nghiệm nghiệp vụ

Operational outcome nên bắt đầu từ trải nghiệm mà người dùng cần:

- Availability của workflow quan trọng.
- Latency theo percentile, không chỉ average.
- Tỷ lệ request hoặc transaction thành công.
- Correctness và data integrity.
- Freshness của dữ liệu hoặc event.
- Tỷ lệ hoàn tất nghiệp vụ end-to-end.

Ví dụ, với checkout:

\[
Checkout\ Success\ Rate = \frac{\text{Số checkout hoàn tất hợp lệ}}{\text{Số checkout hợp lệ được bắt đầu}} \times 100\%
\]

Phải định nghĩa “hợp lệ”, cách xử lý người dùng hủy, bot, retry và dependency failure. Nếu denominator thay đổi, trend có thể bị hiểu sai.

SLI là cách đo một khía cạnh dịch vụ; SLO là mục tiêu cho SLI trong time window. Error budget thể hiện phần không đáp ứng SLO được phép theo chính sách. Cần phân tích theo workflow critical và customer segment thay vì chỉ nhìn uptime tổng thể.

## 14. Chỉ số incident và khả năng phản ứng

Các chỉ số thường dùng:

- Incident count theo severity và customer impact.
- MTTD (Mean Time to Detect).
- MTTA (Mean Time to Acknowledge).
- MTTR, cần định nghĩa rõ là Mean Time to Restore/Recover hay Resolve.
- Thời gian từ detection tới containment.
- Tỷ lệ incident có Incident Commander khi policy yêu cầu.
- Tỷ lệ incident có timeline, impact assessment và post-incident review.
- Tỷ lệ corrective action hoàn tất.

Định nghĩa thời điểm bắt đầu/kết thúc nhất quán. Ví dụ, MTTD có thể đo từ thời điểm impact bắt đầu được xác định tới thời điểm hệ thống phát hiện; nếu không có timestamp impact đáng tin cậy, cần ghi rõ cách ước lượng.

Không chỉ giảm MTTR bằng cách đóng incident sớm trong khi khách hàng vẫn bị ảnh hưởng. Cần dùng customer impact, service recovery và data integrity làm guardrail.

## 15. Chỉ số alert quality và on-call

Alert tốt phải phát hiện điều cần hành động, tới đúng người và đủ context để xử lý.

Theo dõi:

- Tỷ lệ alert actionable.
- Tỷ lệ page được acknowledge trong mục tiêu.
- Số false positive và duplicate page.
- Số incident khách hàng phát hiện trước monitoring.
- Tỷ lệ alert có runbook và owner.
- Tỷ lệ page test thành công.
- Tỷ lệ alert được route đúng rotation.
- Số alert không có hành động rõ hoặc không có owner.

Một định nghĩa tham khảo:

\[
Actionable\ Alert\ Rate = \frac{\text{Alert cần hành động và có xử lý được ghi nhận}}{\text{Tổng alert được đánh giá}} \times 100\%
\]

Mẫu số và quy tắc phân loại phải rõ. Không tối ưu tỷ lệ actionable bằng cách xóa alert nhạy cảm hoặc giảm threshold đến mức không phát hiện sự cố.

## 16. Chỉ số change và release outcome

Theo dõi cả tốc độ triển khai lẫn độ ổn định:

- Deployment/change frequency.
- Change failure rate.
- Tỷ lệ rollback hoặc roll-forward khẩn cấp.
- Incident liên quan change trong một khoảng thời gian đã định.
- Tỷ lệ change hoàn tất observation window.
- Tỷ lệ change có rollback plan được kiểm chứng.
- Tỷ lệ change phải reschedule hoặc vượt cửa sổ.
- Thời gian phục hồi sau change failure.

Ví dụ:

\[
Change\ Failure\ Rate = \frac{\text{Change gây degradation, incident hoặc rollback theo định nghĩa}}{\text{Tổng change thuộc scope}} \times 100\%
\]

Phải định nghĩa thế nào là failed change, time window attribution và cách xử lý emergency change. Không so sánh team có scope hoặc loại change khác nhau mà không phân đoạn.

Deployment frequency cao không tự nó là tốt; change failure thấp cũng có thể do team triển khai rất ít. Dùng các chỉ số này cùng SLO, customer impact và lead time.

## 17. Chỉ số capacity, performance và dependency

Đánh giá năng lực vận hành cần xem:

- Peak/average throughput và concurrency.
- p95/p99 latency của workflow quan trọng.
- CPU, memory, storage, connection pool và queue saturation.
- Capacity headroom theo service tier.
- Forecast thời điểm chạm ngưỡng.
- Quota remaining và throttling rate của provider.
- Dependency availability, latency và error rate.
- Queue age, backlog và drain time.

Một hệ thống có utilization thấp hôm nay vẫn có thể thiếu capacity khi batch chạy hoặc traffic tăng. Cần đo peak theo mùa vụ và kịch bản stress phù hợp.

Không cộng gộp các dependency thành một availability number nếu một dependency critical có thể làm hỏng toàn bộ workflow. Phân tích dependency theo đường đi nghiệp vụ và failure mode.

## 18. Chỉ số backup, restore và continuity

Backup job thành công chỉ chứng minh dữ liệu đã được ghi theo cơ chế backup; nó không chứng minh có thể phục hồi dịch vụ.

Theo dõi:

- Backup job success rate và backup freshness.
- Tỷ lệ restore rehearsal thành công.
- Thời gian restore thực tế so với RTO.
- Data loss window thực tế so với RPO.
- Tỷ lệ recovery test bao phủ dependency cần thiết.
- Tỷ lệ continuity action còn quá hạn.
- Tỷ lệ scenario quan trọng được diễn tập trong chu kỳ.

Nên đo RTO từ lúc kích hoạt recovery theo định nghĩa đã duyệt tới khi business service hoạt động đạt tiêu chí, không chỉ tới khi database online. RPO cần dựa trên điểm dữ liệu phục hồi và thời điểm dữ liệu cuối cùng có thể khôi phục.

## 19. Chỉ số toil và năng lực vận hành

Toil là công việc thủ công, lặp lại, có thể giảm bằng tự động hóa hoặc cải tiến quy trình. Có thể đo:

- Giờ công on-call dành cho thao tác lặp lại.
- Số thao tác thủ công trên mỗi incident/change.
- Tỷ lệ runbook step được tự động hóa.
- Số lần phải gọi chuyên gia cho cùng một tác vụ.
- Số lỗi do thao tác thủ công.
- Tỷ lệ task vận hành hoàn thành mà không cần escalation.

Không phải mọi thao tác thủ công đều xấu. Một số quyết định cần con người kiểm soát vì có rủi ro cao. Mục tiêu là giảm toil có thể tránh và tăng tính nhất quán, không tự động hóa thao tác phá hủy mà chưa có guardrail.

## 20. Đo kết quả cải tiến, không chỉ số lượng action

Một chương trình có thể đóng nhiều action item nhưng vấn đề vẫn tái diễn. Cần đo hiệu quả sau remediation:

- Tần suất incident cùng nguyên nhân trước và sau.
- Tỷ lệ false alert sau alert tuning.
- Thời gian khôi phục sau khi cải thiện runbook.
- Tỷ lệ backup restore đạt sau automation.
- Số lần quota throttling sau khi thêm rate limiter.
- Thời gian xử lý access request sau khi cải tiến workflow.
- Số lỗi lặp lại sau khi thay đổi quy trình release.

So sánh cần dùng cùng định nghĩa, scope và time window hoặc ghi rõ khác biệt. Nếu có nhiều thay đổi đồng thời, không khẳng định một action là nguyên nhân duy nhất của cải thiện.

## 21. Tránh metric vanity và hành vi làm sai lệch số liệu

Một metric có thể tạo hành vi không mong muốn nếu dùng làm KPI thưởng/phạt mà thiếu guardrail:

- Giảm incident count bằng cách hạ severity hoặc không mở incident.
- Giảm MTTR bằng cách đóng ticket trước khi service phục hồi.
- Tăng pass rate bằng cách skip test khó.
- Tăng coverage bằng cách đánh dấu Not Applicable không có review.
- Tăng action closure bằng cách đóng ticket thiếu evidence.
- Giảm alert noise bằng cách tắt cảnh báo quan trọng.
- Giảm change failure rate bằng cách không ghi nhận incident liên quan change.

Để hạn chế:

- Kết hợp metric định lượng với review mẫu evidence.
- Theo dõi cả kết quả và chất lượng dữ liệu.
- Giữ audit trail và định nghĩa versioned.
- Không dùng một metric đơn lẻ để xếp hạng team.
- Review các thay đổi bất thường của denominator hoặc severity.
- Tạo cơ chế challenge và independent review.

## 22. Phân đoạn dữ liệu để tránh so sánh sai

Metric tổng hợp có thể che giấu nhóm khách hàng hoặc workflow bị ảnh hưởng nặng.

Khi phù hợp, phân đoạn theo:

- Service tier và criticality.
- Business workflow/API endpoint.
- Region, availability zone và tenant.
- Customer segment hoặc transaction type.
- Release/build/config version.
- Dependency/provider.
- Giờ cao điểm, batch window và mùa vụ.
- Severity và loại incident.

Đảm bảo cardinality và quyền riêng tư. Không đưa customer identifier hoặc secret vào metric label nếu có thể tạo rủi ro hoặc số lượng series không kiểm soát.

Khi so sánh hai nhóm, cần kiểm tra traffic mix, tải, mức độ phức tạp và scope. Team xử lý service có nhiều dependency không thể được so sánh công bằng với service nhỏ chỉ bằng số incident thô.

## 23. Chọn baseline, target và threshold

Ba khái niệm cần phân biệt:

- **Baseline:** trạng thái đo được trong một giai đoạn tham chiếu.
- **Target:** mức mong muốn hoặc cam kết cần đạt.
- **Threshold:** ngưỡng kích hoạt cảnh báo hoặc hành động.

Baseline phải đủ đại diện cho chu kỳ vận hành, tải và mùa vụ. Target nên xuất phát từ business need, SLO, service tier và năng lực thực tế. Threshold cần đủ sớm để nhóm còn thời gian hành động.

Không chọn target chỉ vì metric hiện tại dễ đạt. Nếu baseline đã kém, cần xác định khoảng cách và kế hoạch cải thiện thay vì hạ mục tiêu để tạo báo cáo xanh.

## 24. Xác định chu kỳ đo và thời gian quan sát

Các metric có tốc độ thay đổi khác nhau:

| Chu kỳ | Ví dụ | Mục đích |
|---|---|---|
| Realtime/minute | Error rate, latency, queue lag, page status | Phát hiện và ứng phó sự cố |
| Daily | Incident, change outcome, quota consumption | Theo dõi vận hành và trend ngắn |
| Per release | Evidence coverage, gate status, escaped findings | Đánh giá readiness của một phiên bản |
| Weekly | Open action age, on-call load, alert quality | Điều phối cải tiến |
| Monthly/quarterly | SLO trend, recurring incident, capacity forecast, continuity exercise | Đánh giá xu hướng và đầu tư dài hạn |

Không kết luận hiệu quả SLO từ một cửa sổ quá ngắn. Cũng không đợi hết quý mới xử lý một alert critical đang lỗi hôm nay.

## 25. Kiểm tra chất lượng và độ đầy đủ của dữ liệu metric

Trước khi dùng metric cho ORR hoặc management review, xác minh:

- Event được phát sinh ở đúng thời điểm và đúng thành phần.
- Timestamp đồng bộ và timezone rõ.
- Denominator không thiếu traffic hoặc bị đếm trùng.
- Retry và duplicate event được xử lý đúng.
- Telemetry pipeline không drop dữ liệu đáng kể.
- Metric có label và scope nhất quán.
- Dashboard query đúng service/environment.
- Retention đủ cho time window cần so sánh.
- Thay đổi instrumentation có được ghi nhận.
- Quyền truy cập và data handling tuân thủ policy.

Nếu dữ liệu thiếu, ghi rõ độ tin cậy và không trình bày số liệu như sự thật tuyệt đối. Một dashboard có biểu đồ đẹp không bảo đảm dữ liệu đầu vào chính xác.

## 26. Xây dựng balanced scorecard

Một scorecard có thể nhóm chỉ số thành bốn góc nhìn:

| Góc nhìn | Chỉ số chính | Câu hỏi |
|---|---|---|
| Assessment quality | Evidence coverage/validity, critical gap, traceability, escaped finding | Đánh giá có phát hiện đúng vấn đề không? |
| Reliability/customer | SLO attainment, workflow success, customer-impacting incidents | Dịch vụ có đáp ứng nhu cầu không? |
| Response/recovery | MTTD, MTTA, restore time, RTO/RPO test | Nhóm có phát hiện và phục hồi hiệu quả không? |
| Improvement/change | Change failure, action closure with evidence, recurrence, toil | Cải tiến có giảm vấn đề lặp lại không? |

Không nên cộng tất cả thành một điểm tổng nếu chưa có mô hình trọng số được phê duyệt và kiểm chứng. Hiển thị các critical gate riêng để một chỉ số tốt không bù cho một failure bắt buộc.

## 27. Ví dụ scorecard cho một dịch vụ mới

| Metric | Baseline | Target/guardrail | Kết quả kỳ này | Hành động |
|---|---:|---:|---:|---|
| Evidence validity | Chưa có | 100% evidence critical được review | 96%; còn thiếu restore evidence | Hold readiness gate |
| Critical dependency owner coverage | 80% | 100% | 100% | Duy trì review contact |
| Checkout success SLI | 99.3% | SLO 99.9% | 99.92% | Theo dõi theo provider |
| Page acknowledgement | 92% trong mục tiêu | >= 98% | 99% | Tiếp tục kiểm thử rotation |
| Restore rehearsal | Chưa đo | RTO/RPO đạt | RTO vượt 18 phút | Tối ưu recovery workflow |
| Change failure rate | 8% | Theo mục tiêu service tier | 5% | Tiếp tục canary |
| Overdue critical actions | 2 | 0 | 0 | Theo dõi action mới |

Các con số là ví dụ minh họa, không phải ngưỡng chuẩn. Một dịch vụ chỉ được đánh giá theo target đã được tổ chức phê duyệt. Trong ví dụ, SLO và page acknowledgement đạt không thể bù cho restore evidence chưa đủ hoặc RTO không đạt.

## 28. Ví dụ metric dictionary

~~~yaml
metrics:
  - id: readiness.evidence_validity
    name: Evidence validity rate
    purpose: "Đánh giá chất lượng bằng chứng ORR"
    numerator: "Evidence items reviewed and accepted"
    denominator: "Evidence items reviewed"
    unit: percent
    scope: "service and release"
    window: "per ORR"
    source: "ORR evidence register"
    owner: "readiness-review-lead"
    target: 100
    action: "Review rejected or missing evidence before gate decision"

  - id: service.checkout_success
    name: Checkout success rate
    purpose: "Đo khả năng hoàn tất nghiệp vụ checkout"
    numerator: "Valid checkout transactions completed"
    denominator: "Valid checkout attempts"
    unit: percent
    scope: "production workflow"
    window: "rolling 28 days"
    source: "business transaction telemetry"
    owner: "checkout-service-owner"
    target: 99.9
    action: "Investigate SLO burn and customer-impacting failure"
~~~

Đây là ví dụ cấu trúc. Trước khi sử dụng, cần xác định rõ cách lọc transaction hợp lệ, xử lý retry, loại trừ traffic test và xác minh nguồn dữ liệu. Target phải lấy từ SLO/policy đã duyệt, không sao chép máy móc từ ví dụ.

## 29. Tổ chức review metric định kỳ

Một buổi review metric nên đi theo trình tự:

1. Xác nhận data quality và thay đổi định nghĩa.
2. Xem các critical gate và metric vượt threshold.
3. Phân tích trend theo service, workflow và release.
4. Liên kết outcome với incident, change và dependency.
5. Kiểm tra finding/action cũ có thực sự giảm recurrence.
6. Xác định gap mới và giả thuyết nguyên nhân.
7. Chọn action có owner, due date và expected outcome.
8. Ghi quyết định, risk acceptance và thời điểm review lại.

Nên có Service Owner, SRE/Operations, Engineering, Product/Business và dependency owner phù hợp. Không biến cuộc họp thành đọc dashboard; cần quyết định thay đổi gì dựa trên dữ liệu.

## 30. Thiết lập vòng lặp cải tiến liên tục

Một vòng lặp có thể thực hiện theo chu trình:

~~~mermaid
flowchart TD
    A[Định nghĩa mục tiêu và metric] --> B[Thu thập evidence và telemetry]
    B --> C[Kiểm tra chất lượng dữ liệu]
    C --> D[Phân tích trend, gap và outcome]
    D --> E[Ưu tiên risk và action]
    E --> F[Thực hiện remediation]
    F --> G[Retest và đo lại]
    G --> H{Kết quả đạt?}
    H -->|Có| I[Chuẩn hóa và cập nhật baseline]
    H -->|Chưa| D
    I --> A
~~~

Mỗi action nên có giả thuyết: “Nếu thực hiện X, metric Y sẽ thay đổi theo hướng Z trong khoảng thời gian T”. Sau đó đo lại để biết cải tiến có hiệu quả hay không. Nếu không đạt, xem lại giả thuyết, dữ liệu và nguyên nhân.

## 31. Quản lý metric ownership và governance

Với từng metric, xác định:

- Metric owner chịu trách nhiệm định nghĩa và giải thích.
- Data owner chịu trách nhiệm nguồn và chất lượng dữ liệu.
- Dashboard/platform owner chịu trách nhiệm pipeline và hiển thị.
- Service Owner sử dụng kết quả để quyết định.
- Reviewer/auditor có quyền kiểm tra nguồn và logic tính.

Thay đổi metric cần review khi đổi instrumentation, SLO, service boundary, traffic classification hoặc cách tính incident. Lưu version, ngày hiệu lực và migration note.

Không để mỗi team tự định nghĩa MTTR, change failure hoặc alert actionable theo cách khác nhau rồi so sánh trực tiếp.

## 32. Những lỗi thường gặp khi chọn chỉ số

- **Chỉ đếm uptime:** bỏ qua tính đúng đắn và hoàn tất workflow.
- **Chỉ đo pass rate:** che khuất coverage gap và defect nghiêm trọng.
- **Dùng số finding thấp làm thành tích:** có thể khuyến khích đánh giá hời hợt.
- **Không định nghĩa denominator:** tỷ lệ không thể so sánh.
- **Không ghi time window:** trend và target bị hiểu sai.
- **Dùng average thay percentile:** che giấu tail latency.
- **Cộng gộp dependency:** che giấu một điểm lỗi critical.
- **Không phân biệt leading/lagging:** chỉ phát hiện vấn đề sau incident.
- **Dùng metric vanity làm KPI:** tạo hành vi thao túng số liệu.
- **Không kiểm tra telemetry quality:** dashboard sai nhưng vẫn được dùng ra quyết định.
- **Đóng action không có evidence:** số lượng action hoàn tất tăng nhưng outcome không đổi.
- **Không phân đoạn:** nhóm khách hàng hoặc workflow bị ảnh hưởng bị che khuất.
- **Không cập nhật định nghĩa:** so sánh các kỳ dùng logic khác nhau.

## 33. Đưa metric vào Operational Readiness Review

ORR cần xác nhận bộ chỉ số đủ phản ánh chất lượng đánh giá và khả năng vận hành sau go-live.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Metric purpose | Metric hỗ trợ mục tiêu/quyết định nào? | Metric dictionary và service objectives |
| Assessment quality | Coverage, evidence validity và traceability được đo ra sao? | ORR evidence register và test matrix |
| Finding effectiveness | Finding/action có owner, deadline và outcome không? | Risk/action tracker và closure evidence |
| Business/service SLI | Workflow critical có SLI/SLO phù hợp không? | SLI definition, dashboard và SLO report |
| Incident response | Detection, acknowledgement và restore được đo thế nào? | Incident timeline và paging report |
| Alert quality | Alert có actionable, owner và route đúng không? | Alert inventory và page test |
| Change outcome | Change failure và rollback được ghi nhận nhất quán không? | Change record và incident linkage |
| Capacity/dependency | Headroom, quota và dependency risk có được theo dõi không? | Capacity dashboard và provider usage |
| Continuity | Backup/restore và recovery có kết quả đo được không? | Restore report, RTO/RPO evidence |
| Improvement | Action có làm giảm recurrence hoặc toil không? | Before/after trend và review record |
| Data quality | Nguồn, denominator, window và retention có đáng tin không? | Metric definition, pipeline health và audit |
| Governance | Metric owner, target và threshold có được phê duyệt không? | Ownership matrix và decision log |

Trước buổi review, Service Owner nên chuẩn bị metric dictionary, baseline, target, dashboard, SLO report, assessment scorecard, incident/change trend, action effectiveness và các ngoại lệ dữ liệu. Người review cần xem cả các chỉ số không đạt và những metric có dấu hiệu bất thường về denominator hoặc chất lượng nguồn.

Nếu metric critical chưa có nguồn đáng tin cậy, ghi nhận limitation và cách đo thay thế. Không kết luận một control hiệu quả chỉ vì chưa có alert hoặc incident được ghi nhận.

## 34. Checklist chọn và vận hành metric

1. Mỗi metric gắn với mục tiêu hoặc quyết định cụ thể.
2. Assessment quality và operational outcome được theo dõi riêng.
3. Có leading indicator và lagging indicator cân bằng.
4. Metric có định nghĩa, unit, numerator, denominator và time window.
5. Scope, segmentation, exclusion và source được ghi rõ.
6. Metric owner và data owner được chỉ định.
7. Baseline, target và threshold có căn cứ và phê duyệt.
8. Readiness coverage không che khuất critical gate.
9. Evidence validity và traceability được kiểm tra.
10. Finding/action được theo dõi tới khi có evidence đóng.
11. SLI phản ánh workflow và business outcome quan trọng.
12. Incident, alert, change và recovery metrics có timestamp/semantics nhất quán.
13. Capacity và dependency metrics phản ánh peak, quota và headroom.
14. Restore/recovery metrics đo kết quả business, không chỉ bước kỹ thuật.
15. Improvement được đánh giá bằng before/after outcome và recurrence.
16. Metric có guardrail để hạn chế hành vi thao túng.
17. Dữ liệu được phân đoạn hợp lý và bảo vệ quyền riêng tư.
18. Data quality, retention và instrumentation change được kiểm tra.
19. Metric được review theo chu kỳ phù hợp với tốc độ thay đổi.
20. Action phát sinh từ review có owner, deadline và expected outcome.
21. Metric dictionary và target được version hóa.
22. ORR lưu dashboard, report và quyết định có thể truy vết.

Chọn đúng chỉ số giúp tổ chức nhìn thấy cả chất lượng của quyết định readiness và kết quả vận hành sau go-live. Khi metric có định nghĩa rõ, dữ liệu đáng tin, owner chịu trách nhiệm và được xem cùng các guardrail, nhóm có thể phát hiện gap sớm, đánh giá cải tiến thực chất và điều chỉnh cách vận hành dựa trên bằng chứng.
