# Điều chỉnh quy trình dựa trên bằng chứng và chi phí duy trì

Continuous inspection chỉ tạo ra giá trị bền vững khi nhóm dùng kết quả đo để điều chỉnh cách phát triển phần mềm. Việc thêm rule, nâng coverage threshold hoặc bật quality gate không tự động làm mã tốt hơn. Mỗi thay đổi quy trình đều tạo ra lợi ích tiềm năng và chi phí duy trì: thời gian chạy CI, thời gian developer xử lý finding, công sức tuning rule, quản trị exception, hỗ trợ nền tảng và độ phức tạp của workflow.

Một quy trình tốt cần trả lời được ba câu hỏi:

1. Bằng chứng nào cho thấy quy trình hiện tại chưa đạt mục tiêu?
2. Thay đổi nào có khả năng cải thiện kết quả mà không tạo chi phí hoặc rủi ro lớn hơn lợi ích?
3. Sau khi thay đổi, nhóm sẽ đo gì để biết cải thiện có thật và có thể duy trì không?

Bài học này trình bày cách điều chỉnh continuous inspection dựa trên bằng chứng và chi phí duy trì. Nội dung tập trung vào vòng lặp đo lường, hình thành giả thuyết, thử nghiệm, đánh giá và chuẩn hóa; cách chọn metric phù hợp; cách tính chi phí trực tiếp và chi phí ẩn; cách ưu tiên cải tiến rule, quality profile, quality gate và pipeline; cùng cách quyết định tiếp tục, điều chỉnh hoặc loại bỏ một biện pháp.

## 1. Mục tiêu của cải tiến quy trình

Cải tiến không có nghĩa là làm cho mọi chỉ số đều tăng hoặc giảm theo một hướng. Mục tiêu là tăng khả năng phát hiện và xử lý rủi ro với chi phí hợp lý, đồng thời giữ phản hồi đủ nhanh và đáng tin.

Trong continuous inspection, kết quả cần hướng tới có thể gồm:
- Phát hiện bug và lỗ hổng quan trọng sớm hơn.
- Giảm số finding mới có tác động cao đi vào nhánh chính.
- Tăng độ tin cậy của test và coverage report.
- Giảm thời gian từ lúc push đến khi developer nhận feedback.
- Giảm false positive và finding không có hướng xử lý.
- Kiểm soát duplication và complexity mới.
- Giảm thời gian xử lý finding đã được xác nhận.
- Giữ pipeline ổn định và dễ vận hành.
- Giảm chi phí bảo trì rule, profile, exception và CI integration.

Một quy trình có thể tăng số finding phát hiện trong giai đoạn đầu mà vẫn là cải thiện, vì scanner được cấu hình đầy đủ hơn. Ngược lại, số finding giảm có thể là dấu hiệu xấu nếu rule bị tắt hoặc phạm vi scan bị thu hẹp.

### 1.1. Phân biệt outcome và output

**Output** là thứ quy trình tạo ra:
- Số analysis đã chạy.
- Số finding được ghi nhận.
- Số PR có quality gate.
- Số report được tạo.
- Số rule được bật.
- Số test được thực thi.

**Outcome** là thay đổi có ý nghĩa:
- Rủi ro quan trọng được phát hiện trước merge.
- Thời gian remediation giảm.
- Ít regression hơn.
- Developer sửa vấn đề trong cùng vòng PR.
- Phạm vi phân tích đầy đủ và đáng tin.
- Chi phí vận hành trên mỗi repository giảm.

Không nên dùng output thay cho outcome. Bật thêm 100 rule không chứng minh chất lượng tăng nếu finding không chính xác hoặc không được xử lý.

## 2. Bắt đầu bằng vấn đề có bằng chứng

Trước khi thay đổi quy trình, hãy mô tả vấn đề quan sát được. Tránh bắt đầu từ giải pháp có sẵn như “nâng coverage lên 90%” hoặc “block mọi warning”.

Một mô tả vấn đề tốt cho biết:
- Điều gì đang xảy ra?
- Xảy ra ở repository, module hoặc workflow nào?
- Tần suất và mức độ ảnh hưởng?
- Bằng chứng đến từ đâu?
- Ai chịu ảnh hưởng?
- Chi phí hiện tại là bao nhiêu?
- Có yếu tố nào khiến dữ liệu chưa đáng tin?

### 2.1. Ví dụ mô tả vấn đề

Mô tả chưa đủ:
> Developer thường bỏ qua cảnh báo chất lượng.

Mô tả có thể kiểm chứng:
> Trong 6 tuần gần đây, 42% finding mới thuộc nhóm maintainability trong PR không có disposition sau khi merge. Review mẫu cho thấy nhiều finding không chỉ rõ tác động hoặc hướng sửa; thời gian xử lý trung vị là 3 ngày. Các PR có hơn 15 inline comments có tỷ lệ phản hồi thấp hơn nhóm còn lại.

Mô tả thứ hai giúp nhóm xác định giả thuyết cụ thể: giảm comment nhiễu, gom finding theo nhóm và cải thiện nội dung phản hồi có thể tăng tỷ lệ triage.

### 2.2. Phân biệt dữ liệu với diễn giải

Ví dụ:
- Dữ liệu: P95 PR feedback latency tăng từ 12 lên 24 phút.
- Diễn giải: scanner có thể là nguyên nhân.
- Cần xác minh: queue time, build duration, test duration, network và report upload.

Không được kết luận scanner chậm chỉ từ tổng thời gian pipeline. Phải phân rã các thành phần.

## 3. Thiết lập baseline trước khi điều chỉnh

Baseline là mốc so sánh trước khi thực hiện thay đổi. Nếu không có baseline, nhóm không biết kết quả sau đó tốt lên, xấu đi hay chỉ dao động tự nhiên.

### 3.1. Baseline về chất lượng mã

Có thể thu thập:
- Finding mới theo loại và severity.
- Vulnerability đã xác nhận.
- Security hotspot đang chờ review.
- New-code coverage.
- Duplication trên mã mới.
- Complexity theo method/module.
- Test failure và flaky test.
- Finding tái xuất hiện.
- Thời gian từ phát hiện đến remediation.

### 3.2. Baseline về hệ thống inspection

Cần đo song song:
- Scan completion rate.
- Scope completeness.
- Report freshness.
- Analyzer error rate.
- Queue time.
- Analysis duration.
- Feedback latency.
- Tỷ lệ report thiếu.
- Tỷ lệ false positive trong mẫu được review.
- Tỷ lệ job retry hoặc flaky.

Nếu scan chỉ bao phủ một phần module hoặc report stale, các metric chất lượng mã có thể gây kết luận sai.

### 3.3. Baseline về chi phí

Ghi nhận effort cho:
- Thời gian developer triage finding.
- Thời gian reviewer xác minh cảnh báo.
- Thời gian platform team xử lý pipeline.
- Thời gian quality owner tune rule/profile.
- Thời gian xử lý exception.
- Compute và storage.
- Chi phí license hoặc usage.
- Thời gian chờ do CI.
- Công sức đào tạo và hỗ trợ.

Không cần đo mọi thứ với độ chính xác tuyệt đối ngay từ đầu. Có thể dùng time sampling hoặc ước lượng có ghi rõ phương pháp, miễn là so sánh trước/sau nhất quán.

## 4. Chọn metric để trả lời một câu hỏi cụ thể

Một metric chỉ hữu ích khi gắn với quyết định. Trước khi đưa metric vào dashboard, hãy hỏi: “Nếu chỉ số này thay đổi, nhóm sẽ làm gì?”

### 4.1. Nhóm metric về chất lượng mã

| Metric | Câu hỏi có thể trả lời | Giới hạn |
|---|---|---|
| New critical findings | Có thêm rủi ro nghiêm trọng mới không? | Cần review tính đúng và exposure |
| Confirmed vulnerability | Rủi ro bảo mật đã xác nhận còn bao nhiêu? | Không đại diện mọi rủi ro chưa phát hiện |
| New-code coverage | Test có thực thi phần mã mới không? | Không chứng minh assertion tốt |
| Duplication on new code | PR có thêm clone đáng kể không? | Clone không luôn là abstraction nên tạo |
| Complexity trend | Logic mới có khó hiểu/kiểm thử hơn không? | Ngưỡng phụ thuộc metric và bối cảnh |
| Reopened findings | Vấn đề đã xử lý có tái xuất hiện không? | Cần identity/fingerprint ổn định |
| Time to remediation | Finding được xử lý nhanh đến đâu? | Phụ thuộc severity và thời điểm xác nhận |

### 4.2. Nhóm metric về hiệu quả quy trình

- PR feedback latency.
- Tỷ lệ finding được triage.
- Tỷ lệ finding có disposition hợp lệ.
- Tỷ lệ finding được xác nhận là actionable.
- Thời gian review finding.
- Tỷ lệ gate failure được xử lý trong cùng PR.
- Tỷ lệ exception còn hiệu lực sau ngày review.
- Tỷ lệ developer phải chạy lại pipeline do lỗi hạ tầng.

### 4.3. Nhóm metric về độ tin cậy

- Scan completion rate.
- Scope coverage.
- Report SHA match rate.
- Missing evidence rate.
- Tool error rate.
- False-positive rate trên mẫu đã review.
- Tỷ lệ analysis có đủ metadata rule/profile/gate/scope revision.
- Tỷ lệ report có thể tái lập.

### 4.4. Nhóm metric về chi phí duy trì

- Cost per analysis.
- CI compute minutes per PR.
- Developer minutes spent on findings.
- Platform support hours per month.
- Rule maintenance hours.
- Exception review hours.
- Storage growth.
- License/usage cost per repository.
- Chi phí downtime hoặc gate blockage.

Không nên tạo một dashboard có hàng chục chỉ số mà không có owner hoặc hành động tương ứng. Chọn một số metric chính và dùng metric chẩn đoán khi cần điều tra.

## 5. Leading indicator và lagging indicator

Hai loại chỉ số giúp nhìn cả tín hiệu sớm và kết quả dài hạn.

**Leading indicators** cho biết quy trình có đang vận hành đúng:
- Tỷ lệ scan hoàn tất.
- Tỷ lệ report mới và đúng SHA.
- Tỷ lệ finding được triage.
- Tỷ lệ test task thực sự chạy.
- Tỷ lệ PR nhận feedback trong thời gian mục tiêu.
- Tỷ lệ exception được review đúng hạn.

**Lagging indicators** phản ánh kết quả đã xảy ra:
- Defect production.
- Security incident.
- Regression sau release.
- Thời gian khắc phục vấn đề nghiêm trọng.
- Chi phí bảo trì hoặc sự cố.
- Số finding tái xuất hiện.

Nếu chỉ dùng lagging indicator, nhóm có thể biết vấn đề quá muộn. Nếu chỉ dùng leading indicator, nhóm có thể tối ưu pipeline mà không cải thiện kết quả sản phẩm.

### 5.1. Kết hợp hai loại chỉ số

Ví dụ, tỷ lệ scan completion tăng từ 90% lên 99% là tín hiệu tốt về hệ thống inspection. Nhưng để biết điều đó có cải thiện chất lượng, cần theo dõi thêm finding quan trọng được xử lý trước merge và regression sau release.

Không nên tuyên bố scan completion tăng đồng nghĩa số bug production sẽ giảm nếu chưa có bằng chứng liên hệ.

## 6. Đánh giá tính hợp lệ của metric

Metric dễ bị diễn giải sai khi định nghĩa, phạm vi hoặc nguồn dữ liệu thay đổi.

Trước khi so sánh, kiểm tra:
- Công thức có giữ nguyên không?
- Scope/module có giống nhau không?
- Analyzer version có thay đổi không?
- Rule/profile có revision mới không?
- Baseline có bị reset không?
- Có report thiếu hoặc stale không?
- Mẫu dữ liệu có đủ lớn không?
- Có thay đổi về team, workload hoặc release cadence không?

### 6.1. Ví dụ coverage tăng nhưng chất lượng test không tăng

Coverage tăng từ 70% lên 82% có thể do:
- Test mới thực sự bao phủ nhánh quan trọng.
- Generated code bị loại khỏi denominator.
- Source scope bị thu hẹp.
- Test chạy nhưng assertion không kiểm tra kết quả.
- Report mới dùng công thức khác.

Cần review test và scope trước khi xem đây là cải thiện.

### 6.2. Ví dụ finding giảm nhưng khả năng phát hiện cũng giảm

Finding giảm sau khi nâng analyzer có thể do:
- False positive được giảm.
- Rule bị deprecated.
- Profile bị tắt một số rule.
- Exclusion mở rộng.
- Scanner bỏ sót module.
- Baseline thay đổi.

Hãy kiểm tra rule/profile revision và scope completeness trước khi kết luận codebase tốt lên.

## 7. Vòng lặp cải tiến dựa trên bằng chứng

Một vòng lặp có thể gồm sáu bước:

1. Đo và xác nhận baseline.
2. Xác định vấn đề có tác động.
3. Hình thành giả thuyết có thể kiểm chứng.
4. Chọn thay đổi nhỏ và thử nghiệm.
5. Đánh giá outcome cùng chi phí.
6. Chuẩn hóa, điều chỉnh hoặc rollback.

~~~mermaid
flowchart TD
    A[Thu thập baseline] --> B[Phát hiện vấn đề]
    B --> C[Hình thành giả thuyết]
    C --> D[Chọn can thiệp nhỏ]
    D --> E[Thí điểm và đo]
    E --> F{Outcome tốt hơn và chi phí chấp nhận được?}
    F -- Có --> G[Chuẩn hóa và mở rộng]
    F -- Chưa rõ --> H[Thu thập thêm bằng chứng]
    F -- Không --> I[Điều chỉnh hoặc rollback]
    H --> C
    I --> C
    G --> J[Theo dõi liên tục]
    J --> A
~~~

### 7.1. Không thay nhiều yếu tố cùng lúc

Nếu đồng thời đổi analyzer, quality profile, threshold, CI runner và cách hiển thị comment, rất khó biết yếu tố nào tạo ra kết quả.

Khi có thể, thay đổi một nhóm nhỏ và giữ các điều kiện khác ổn định. Nếu phải thay nhiều thành phần do phụ thuộc kỹ thuật, ghi rõ các thay đổi và dùng một kế hoạch đo đủ để phân biệt tác động.

### 7.2. Đặt thời gian quan sát phù hợp

Một tuần có thể đủ để đánh giá queue time nhưng chưa đủ để kết luận defect production giảm. Thời gian đo cần phù hợp với:
- Tần suất PR.
- Số finding.
- Release cadence.
- Tần suất incident.
- Độ trễ từ thay đổi đến hậu quả.

Không kết luận quá sớm từ một vài PR hoặc một lần pipeline.

## 8. Hình thành giả thuyết cải tiến

Một giả thuyết tốt nêu rõ thay đổi, đối tượng, kết quả dự kiến và cách đo.

Mẫu:
> Nếu chúng ta thay đổi [can thiệp] cho [phạm vi], thì [outcome] sẽ cải thiện vì [cơ chế]. Chúng ta sẽ đo [metric chính] và theo dõi [guardrail] trong [khoảng quan sát].

Ví dụ:
> Nếu gom các finding maintainability trùng lặp thành nhóm theo file/rule trong PR summary, developer sẽ triage nhanh hơn vì ít phải đọc các comment lặp. Đo thời gian triage và tỷ lệ finding có disposition; theo dõi tỷ lệ finding bị bỏ sót và reviewer satisfaction.

### 8.1. Giả thuyết phải có cơ chế

Không chỉ nói “thêm rule sẽ tăng chất lượng”. Hãy giải thích:
- Rule phát hiện rủi ro nào?
- Rủi ro đó đang xuất hiện ở đâu?
- Ai sẽ nhận feedback?
- Họ có thể sửa trong workflow hiện tại không?
- Gate có chặn đúng lúc không?
- Chi phí phát sinh ở đâu?

Nếu không có cơ chế rõ, thay đổi có thể chỉ tăng số cảnh báo.

### 8.2. Chọn metric chính và guardrail

Metric chính đo outcome muốn cải thiện. Guardrail bảo vệ những điều không được làm xấu đi.

Ví dụ:
- Metric chính: tỷ lệ finding nghiêm trọng được xử lý trước merge.
- Guardrail: P95 feedback latency không vượt mục tiêu.
- Guardrail: scan completion và scope completeness không giảm.
- Guardrail: developer triage effort không tăng quá mức.

Một cải tiến không nên được coi là thành công nếu đạt metric chính bằng cách làm hỏng guardrail.

## 9. Ưu tiên cải tiến theo tác động và chi phí

Không phải mọi vấn đề đều cần xử lý ngay. Có thể xếp ưu tiên theo:
- Mức rủi ro hoặc thiệt hại nếu không xử lý.
- Tần suất xảy ra.
- Số nhóm/repository bị ảnh hưởng.
- Khả năng giải quyết.
- Chi phí triển khai.
- Chi phí duy trì.
- Độ tin cậy của bằng chứng.
- Tính cấp thiết do deadline hoặc compliance.

### 9.1. Ma trận ưu tiên

| Tác động dự kiến | Chi phí thấp | Chi phí cao |
|---|---|---|
| Cao | Ưu tiên thử sớm | Lập business case và chia giai đoạn |
| Thấp | Làm khi thuận tiện nếu không tạo nợ | Trì hoãn hoặc không triển khai |

Đây là ma trận sàng lọc, không thay thế đánh giá security hoặc compliance. Một yêu cầu bắt buộc có thể phải thực hiện dù chi phí cao.

### 9.2. Ước lượng effort và uncertainty

Ước lượng nên có:
- Effort triển khai ban đầu.
- Effort vận hành định kỳ.
- Effort hỗ trợ developer.
- Effort migration.
- Chi phí hạ tầng/license.
- Mức độ bất định của ước lượng.

Dùng khoảng thấp/trung bình/cao khi chưa đủ dữ liệu. Không trình bày ước lượng thô như con số chính xác.

## 10. Tính chi phí duy trì toàn vòng đời

Một thay đổi quy trình có thể rẻ lúc triển khai nhưng đắt khi duy trì.

### 10.1. Chi phí ban đầu

- Tích hợp scanner vào CI.
- Chuẩn hóa build/test.
- Tạo quality profile và gate.
- Thiết lập baseline.
- Viết tài liệu.
- Đào tạo developer.
- Tạo dashboard và alert.
- Migration từ công cụ hoặc workflow cũ.

### 10.2. Chi phí định kỳ

- Compute, runner và storage.
- License/subscription.
- Nâng cấp analyzer/plugin.
- Điều chỉnh rule và threshold.
- Review false positive.
- Quản lý exception.
- Hỗ trợ pipeline lỗi.
- Xử lý finding.
- Review policy và audit.
- Bảo trì integration.

### 10.3. Chi phí gián tiếp

- Developer chờ CI.
- Reviewer phải đọc cảnh báo nhiễu.
- PR bị block do cấu hình sai.
- Team phải hiểu nhiều policy khác nhau.
- Release bị trì hoãn.
- Công sức chuyển đổi khi vendor hoặc analyzer thay đổi.
- Rủi ro mất niềm tin vào quality gate.

Chi phí gián tiếp thường không xuất hiện trên hóa đơn nhưng ảnh hưởng năng suất và khả năng áp dụng.

### 10.4. Mô hình TCO đơn giản

\[
TCO_{period} =
C_{license} + C_{compute} + C_{people} +
C_{integration} + C_{support} + C_{disruption}
\]

Trong đó:
- \(C_{license}\): license hoặc subscription.
- \(C_{compute}\): runner, storage, network và dịch vụ.
- \(C_{people}\): thời gian developer, platform, quality và security.
- \(C_{integration}\): phát triển và duy trì kết nối.
- \(C_{support}\): nâng cấp, tuning, audit và hỗ trợ.
- \(C_{disruption}\): chi phí chờ, lỗi pipeline và gián đoạn workflow.

Tính trên một khoảng thời gian cố định, chẳng hạn theo quý hoặc năm. Cần ghi rõ giả định và tránh đếm trùng effort giữa các nhóm chi phí.

## 11. Đo chi phí vận hành của quality gate

Quality gate bảo vệ tiêu chuẩn nhưng cũng có thể tạo chi phí nếu quá chậm, quá nhạy hoặc thiếu ổn định.

Có thể theo dõi:
- Số PR bị block.
- Tỷ lệ gate fail do finding thật.
- Tỷ lệ gate fail do false positive.
- Tỷ lệ gate fail do tool/infrastructure error.
- Thời gian từ fail đến pass.
- Số lần rerun.
- Số lần bypass.
- Số exception được tạo.
- P95 thời gian feedback.

### 11.1. Phân loại nguyên nhân gate failure

| Nguyên nhân | Cách xử lý |
|---|---|
| Vi phạm chất lượng thật | Sửa mã, test và xác minh |
| False positive | Xác minh và xử lý rule/exception |
| Report thiếu hoặc stale | Sửa pipeline/provenance |
| Analyzer error | Sửa hạ tầng hoặc integration |
| Threshold không phù hợp | Review policy dựa trên baseline |
| Scope sai | Sửa inventory/exclusion |
| Policy change ngoài dự kiến | Kiểm tra revision và rollout |

Không nên nới gate chỉ vì tỷ lệ fail cao. Trước hết cần biết gate fail vì chất lượng, dữ liệu hay hạ tầng.

### 11.2. Cost of waiting

Một PR bị chờ 20 phút không nhất thiết làm mất 20 phút lao động liên tục, nhưng có thể làm developer đổi ngữ cảnh và kéo dài cycle time. Có thể dùng khảo sát hoặc time study để ước tính tác động thay vì nhân thời gian chờ với lương theo cách máy móc.

## 12. Đánh giá giá trị của một rule

Mỗi rule cần được đánh giá theo lợi ích phát hiện và chi phí tạo ra.

### 12.1. Giá trị rule

Xem xét:
- Mức độ nghiêm trọng của vấn đề rule phát hiện.
- Tần suất vấn đề trong codebase.
- Khả năng phát hiện sớm.
- Precision của finding.
- Tỷ lệ finding được remediation.
- Khả năng tự động sửa hoặc hướng dẫn.
- Phạm vi ngôn ngữ/framework.
- Chi phí chạy và bảo trì.

### 12.2. Chi phí rule

Có thể gồm:
- Thời gian scan.
- Thời gian triage.
- False positive review.
- Tuning và suppression.
- Tài liệu và đào tạo.
- Ảnh hưởng đến PR gate.
- Compatibility khi nâng analyzer.

### 12.3. Không dùng số finding làm thước đo giá trị

Rule tạo nhiều finding không nhất thiết hữu ích hơn rule hiếm khi kích hoạt. Một rule bảo mật quan trọng có thể chỉ phát hiện vài vấn đề trong năm nhưng giá trị phòng ngừa cao.

Ngược lại, rule style tạo hàng nghìn finding nhỏ nhưng không giúp developer hành động có thể gây nhiễu lớn.

## 13. Điều chỉnh quality profile có kiểm soát

Quality profile cần phản ánh rủi ro và stack của dự án, nhưng không nên phân mảnh đến mức mỗi repository có một chuẩn hoàn toàn khác.

Có thể:
- Duy trì core profile cho rule bắt buộc.
- Thêm profile theo ngôn ngữ/framework.
- Dùng overlay cho yêu cầu đặc thù.
- Chạy advisory trước khi bật blocking.
- Version hóa từng thay đổi.
- Theo dõi false positive và rule usage.
- Review rule ít giá trị hoặc quá tốn kém.

### 13.1. Khi nên thêm rule

Thêm khi:
- Có vấn đề thực tế hoặc rủi ro cần kiểm soát.
- Analyzer hỗ trợ tốt construct của codebase.
- Finding có thể được giải thích.
- Có owner xử lý.
- Chi phí scan/triage chấp nhận được.
- Có cách đo hiệu quả.

### 13.2. Khi nên điều chỉnh hoặc bỏ rule

Cân nhắc khi:
- Rule không còn được hỗ trợ.
- False positive cao và không thể cải thiện.
- Rule trùng với kiểm tra khác.
- Rule không liên quan stack hiện tại.
- Chi phí vận hành vượt giá trị.
- Rule khuyến khích workaround làm mã khó hiểu hơn.

Nếu bỏ rule, ghi lý do, phạm vi, revision và rủi ro còn lại. Không xóa lịch sử.

## 14. Điều chỉnh threshold theo baseline và năng lực nhóm

Threshold nên tăng hoặc giảm theo bằng chứng, không theo mong muốn làm dashboard xanh.

Ví dụ:
- New-code coverage đang 62%, test report ổn định.
- Nhóm xác định một số module quan trọng có thể đạt 70% trong giai đoạn đầu.
- Sau vài chu kỳ, test quality và branch coverage được cải thiện.
- Nhóm xem xét nâng ngưỡng lên 75% nếu chi phí viết test và feedback latency vẫn chấp nhận được.

Ngưỡng không nên tăng chỉ vì thời gian đã trôi qua. Cần xem chất lượng test, risk profile và khả năng duy trì.

### 14.1. Threshold có thể khác theo risk class

Một module xử lý quyền truy cập hoặc tính toán tài chính có thể cần yêu cầu test mạnh hơn module chuyển đổi dữ liệu ít rủi ro. Nếu có nhiều ngưỡng, phải quản lý rõ:
- Vì sao khác nhau?
- Ai phê duyệt?
- Scope nào áp dụng?
- Khi nào review?
- Có gây khó so sánh portfolio không?

Không dùng khác biệt threshold để che giấu kết quả yếu của một team.

## 15. Cải thiện quy trình triage và phản hồi developer

Nếu finding được tạo ra nhưng không được xử lý, vấn đề có thể nằm ở cách phản hồi chứ không phải số lượng rule.

### 15.1. Tối ưu thông báo

Một finding nên có:
- Vị trí.
- Rule và lý do.
- Bằng chứng.
- Tác động.
- Hướng sửa hoặc câu hỏi cần review.
- Severity và trạng thái block/advisory.
- Link đến tài liệu.

### 15.2. Gom nhóm và ưu tiên

Có thể:
- Gom finding theo rule/file.
- Hiển thị blocker trước advisory.
- Phân biệt finding mới và debt cũ.
- Tránh comment trùng giữa analyzer và CI.
- Đưa metric tổng hợp vào PR summary.
- Giữ report chi tiết trong artifact/dashboard.

### 15.3. Đo hiệu quả feedback

Theo dõi:
- Tỷ lệ finding được mở/xem nếu hệ thống hỗ trợ.
- Tỷ lệ finding có disposition.
- Thời gian triage.
- Tỷ lệ false positive.
- Tỷ lệ finding được sửa trong cùng PR.
- Developer survey hoặc phản hồi định tính.

Không dùng số comment hoặc số finding đóng để đánh giá cá nhân.

## 16. Tối ưu pipeline mà vẫn giữ độ tin cậy

Giảm thời gian CI là một mục tiêu hợp lý nếu không làm mất required checks.

Có thể:
- Chạy task độc lập song song.
- Cache dependency đúng cách.
- Dùng incremental analysis khi semantics được bảo đảm.
- Tách fast checks và deep checks.
- Chỉ upload artifact cần thiết.
- Giảm job trùng lặp.
- Tối ưu test setup.
- Dùng runner phù hợp với workload.
- Phân tích P95 để tìm bottleneck.

Không nên:
- Bỏ scan bảo mật bắt buộc để pipeline nhanh hơn.
- Dùng report cũ để tránh chạy lại.
- Cho phép lỗi analyzer chuyển thành pass.
- Thu hẹp scope mà không ghi nhận.
- Hạ threshold không có bằng chứng.

### 16.1. Đo trước và sau tối ưu

Ghi:
- Queue time.
- Build/test duration.
- Analyzer duration.
- Upload/download time.
- Total feedback latency.
- Cache hit rate cùng correctness.
- Scan completion và scope completeness.

Một tối ưu chỉ thành công nếu thời gian giảm mà report vẫn mới, đủ scope và đúng commit.

## 17. Thử nghiệm thay đổi nhỏ

Trước khi áp dụng rộng, thử trên một nhóm repository hoặc một khoảng thời gian xác định.

### 17.1. Thiết kế thử nghiệm

- Chọn một vấn đề.
- Định nghĩa metric chính.
- Định nghĩa guardrail.
- Chọn nhóm hoặc repository pilot.
- Giữ cách đo nhất quán.
- Xác định thời gian quan sát.
- Ghi thay đổi đồng thời.
- Quy định điều kiện dừng.

### 17.2. So sánh trước/sau

So sánh cần xét:
- Workload PR có tương đương không?
- Số developer có thay đổi không?
- Có release lớn hoặc incident không?
- Analyzer/profile có thay đổi không?
- Scope có giống nhau không?
- Có seasonality hoặc lịch nghỉ không?

Nếu có nhóm đối chứng phù hợp, có thể so sánh xu hướng giữa nhóm pilot và nhóm chưa thay đổi. Tuy nhiên, không nên trì hoãn một kiểm soát bảo mật bắt buộc chỉ để tạo đối chứng.

### 17.3. Khi kết quả chưa rõ

Nếu số liệu dao động hoặc mẫu nhỏ:
- Kéo dài thời gian đo.
- Tăng số repository/PR đại diện.
- Phân tích theo module hoặc loại finding.
- Thu thập thêm qualitative feedback.
- Không kết luận hiệu quả chỉ từ một vài trường hợp.

## 18. Ví dụ: giảm false positive nhưng không làm mất phát hiện

Một nhóm nhận nhiều finding từ rule kiểm tra null handling. Developer dành nhiều thời gian triage; một phần đáng kể finding là false positive do framework annotation nội bộ.

Giả thuyết:
> Nếu bổ sung model/annotation nội bộ vào analyzer configuration và chỉ tạo exception cho trường hợp đã xác minh, false positive sẽ giảm trong khi các null bug thực tế vẫn được phát hiện.

Metric chính:
- False-positive rate trên mẫu review.
- Thời gian triage.
- Tỷ lệ finding actionable.

Guardrail:
- Không giảm số bug null đã biết được phát hiện trong regression corpus.
- Scope completeness giữ nguyên.
- Scan duration không tăng vượt giới hạn.

Thử nghiệm:
1. Lấy mẫu finding trước thay đổi.
2. Xác nhận true/false positive với reviewer.
3. Cập nhật cấu hình trong môi trường thử.
4. Chạy trên cùng commit và regression corpus.
5. So sánh finding và thời gian.
6. Rollout cho một số repository.
7. Theo dõi trong các chu kỳ PR tiếp theo.

Nếu false positive giảm nhưng regression corpus không còn phát hiện bug đã biết, thay đổi không đạt guardrail và cần điều chỉnh.

## 19. Ví dụ: tăng coverage nhưng chi phí duy trì quá cao

Một team đặt gate new-code coverage ở mức cao ngay khi bắt đầu. PR thường bị block vì test cho nhánh phụ thuộc hệ thống ngoài rất khó chạy. Developer viết nhiều test mock chỉ để tăng số coverage, trong khi assertion yếu.

Dữ liệu cho thấy:
- Coverage tăng.
- Thời gian PR feedback tăng.
- Số test flaky tăng.
- Developer dành nhiều thời gian sửa test setup.
- Một số defect vẫn lọt do test không kiểm tra business outcome.

Điều chỉnh:
- Phân loại test theo unit, integration và contract.
- Giữ gate coverage cho logic thuần có thể kiểm tra ổn định.
- Yêu cầu test cho nhánh rủi ro quan trọng.
- Đánh giá assertion và test quality.
- Chạy integration test ở stage phù hợp.
- Giữ guardrail cho feedback latency và flaky rate.

Bài học là coverage cần được đặt trong bối cảnh testability và chi phí duy trì. Một threshold cao nhưng tạo test yếu không phải cải thiện bền vững.

## 20. Ví dụ: duplication giảm nhưng maintenance cost tăng

Một nhóm refactor nhiều đoạn code giống nhau vào shared utility. Duplication metric giảm, nhưng sau đó:
- Utility có nhiều flag.
- Nhiều module phụ thuộc vào cùng package.
- Một thay đổi nhỏ cần release library.
- Các team phải đồng bộ version.
- Regression ở một caller ảnh hưởng nhiều domain.

Metric duplication cải thiện nhưng chi phí thay đổi tăng. Nhóm cần đánh giá lại abstraction boundary, có thể tách policy theo domain và chỉ giữ primitive thực sự dùng chung.

Không nên giữ một abstraction sai chỉ vì đã đầu tư refactor. Hãy dùng change history, coupling và chi phí release để quyết định.

## 21. Tính lợi ích so với chi phí

Một ước lượng đơn giản có thể giúp thảo luận:

\[
NetBenefit = AvoidedCost + RiskReductionValue - TCO
\]

Trong đó:
- AvoidedCost: thời gian hoặc chi phí được tiết kiệm nhờ phát hiện sớm, giảm rework và giảm sự cố.
- RiskReductionValue: giá trị giảm rủi ro, có thể định tính hoặc định lượng theo mô hình tổ chức.
- TCO: tổng chi phí triển khai và duy trì.

Không phải mọi lợi ích đều quy đổi chính xác thành tiền. Với rủi ro bảo mật hoặc compliance, quyết định có thể dựa trên mức rủi ro chấp nhận được thay vì ROI thuần túy.

### 21.1. Ví dụ effort tiết kiệm

Giả sử:
- Trước cải tiến, nhóm mất 18 giờ mỗi tháng để triage finding nhiễu.
- Sau cải tiến, effort còn 8 giờ.
- Nhóm tiết kiệm 10 giờ mỗi tháng.
- Việc tuning rule và review định kỳ tốn thêm 3 giờ mỗi tháng.

Effort ròng tiết kiệm là 7 giờ mỗi tháng, chưa tính chi phí triển khai ban đầu và lợi ích giảm rủi ro. Đây là một ước lượng vận hành, không phải ROI đầy đủ.

### 21.2. Không bỏ qua chi phí chuyển đổi

Nếu cải tiến cần migration analyzer hoặc viết lại CI template, tính:
- Effort pilot.
- Effort rollout.
- Thời gian chạy song song.
- Đào tạo.
- Mapping finding/baseline.
- Rủi ro trong giai đoạn chuyển tiếp.
- Chi phí exit nếu giải pháp không phù hợp.

## 22. Quyết định tiếp tục, điều chỉnh hay dừng

Sau thử nghiệm, có ba hướng chính.

### 22.1. Tiếp tục và chuẩn hóa

Khi:
- Outcome chính cải thiện.
- Guardrail không bị vi phạm.
- Chi phí duy trì chấp nhận được.
- Kết quả lặp lại ở nhiều chu kỳ hoặc repository.
- Có owner và quy trình vận hành.

Chuẩn hóa cấu hình, tài liệu, dashboard và ownership rồi rollout theo giai đoạn.

### 22.2. Điều chỉnh và thử lại

Khi:
- Có cải thiện nhưng chưa đạt mục tiêu.
- Metric chính tốt lên nhưng guardrail suy giảm.
- Một số module hưởng lợi, module khác không.
- False positive hoặc chi phí hỗ trợ vẫn cao.
- Bằng chứng chưa đủ chắc.

Thu hẹp phạm vi, thay đổi giả thuyết hoặc điều chỉnh cách triển khai.

### 22.3. Dừng hoặc loại bỏ

Khi:
- Không có outcome có ý nghĩa.
- Chi phí duy trì vượt lợi ích.
- Rule không đủ chính xác.
- Công cụ không hỗ trợ stack cần thiết.
- Workflow gây gián đoạn không thể chấp nhận.
- Có giải pháp đơn giản hơn đáp ứng cùng mục tiêu.

Dừng một biện pháp không có nghĩa từ bỏ mục tiêu chất lượng. Có thể thay bằng cách khác ít tốn kém hơn.

## 23. Chuẩn hóa quyết định và giữ lịch sử

Mỗi cải tiến đáng kể nên có decision record:
- Vấn đề và bằng chứng.
- Baseline.
- Giả thuyết.
- Phạm vi thử nghiệm.
- Thay đổi cấu hình/pipeline.
- Metric chính và guardrail.
- Kết quả trước/sau.
- Chi phí phát sinh.
- Giới hạn của dữ liệu.
- Quyết định và người chịu trách nhiệm.
- Ngày review lại.

Cấu hình rule/profile/gate cần revision riêng. Mỗi analysis cần lưu revision được dùng để tránh nhầm lẫn khi metric thay đổi.

### 23.1. Lưu cả kết quả không thành công

Thử nghiệm không đạt vẫn có giá trị nếu ghi lại:
- Điều gì không hiệu quả?
- Guardrail nào bị vi phạm?
- Giả thuyết nào sai?
- Có chi phí nào bị đánh giá thiếu?
- Điều kiện nào cần thay đổi trước khi thử lại?

Không xóa lịch sử hoặc chỉ báo cáo các thử nghiệm thành công. Điều đó làm nhóm lặp lại sai lầm và đánh giá sai chi phí thực.

## 24. Lịch review và ownership liên tục

Quy trình inspection cần được xem xét định kỳ vì codebase, toolchain và team thay đổi.

Có thể phân công:
- Developer team: triage finding và phản hồi về chất lượng.
- Repository maintainer: build/test scope và workflow.
- Quality owner: rule/profile/gate và baseline.
- Platform team: reliability, performance và integration.
- Security owner: security rule và risk exception.
- Engineering lead: ưu tiên đầu tư và quyết định trade-off.

Lịch review có thể theo quý hoặc theo sự kiện như nâng analyzer, đổi build tool, thêm module hoặc thay đổi release policy. Tần suất cần phù hợp mức biến động và rủi ro.

### 24.1. Các câu hỏi trong review định kỳ

- Rule nào tạo giá trị rõ?
- Rule nào gây nhiễu?
- Có finding mới nghiêm trọng nào bị bỏ qua?
- Scope có đủ và mới không?
- Gate có chặn đúng lý do không?
- Feedback latency có phù hợp không?
- Exception nào đã quá hạn?
- Chi phí support và tuning đang tăng hay giảm?
- Có thay đổi toolchain hoặc analyzer cần rehearsal?
- Có thể đơn giản hóa pipeline mà vẫn giữ guardrail không?

## 25. Những lỗi thường gặp khi cải tiến dựa trên metric

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Tối ưu số finding thấp | Có thể tắt rule hoặc thu hẹp scope | Kiểm tra detection coverage và scope health |
| Chọn metric không gắn với quyết định | Dashboard nhiều số nhưng không có hành động | Mỗi metric cần owner và câu hỏi |
| Không có baseline | Không biết thay đổi có hiệu quả | Đo trước và giữ định nghĩa nhất quán |
| Thay nhiều yếu tố cùng lúc | Không biết nguyên nhân outcome | Thử nghiệm nhỏ và ghi confounders |
| Dùng coverage làm thước đo duy nhất | Test có thể chạy nhưng assertion yếu | Kết hợp test quality và risk coverage |
| Ép giảm duplication | Tạo abstraction sai và coupling | Review semantics và change vector |
| Gate mọi warning | Pipeline nhiễu, developer mất niềm tin | Phân loại blocker/advisory |
| Nới gate vì PR bị block | Che giấu vấn đề thật | Phân loại nguyên nhân fail |
| Chỉ đo thời gian CI trung bình | Che giấu các lần chạy chậm | Theo dõi P50/P95 và thành phần |
| Bỏ qua chi phí support | TCO bị đánh giá thấp | Tính effort định kỳ và chi phí ẩn |
| Kết luận từ mẫu nhỏ | Quyết định sai | Tăng thời gian hoặc số quan sát |
| Không theo dõi guardrail | Cải thiện một metric nhưng gây hại nơi khác | Định nghĩa guardrail trước thử nghiệm |
| Không lưu decision record | Lặp lại thử nghiệm và mất ngữ cảnh | Ghi bằng chứng, chi phí và quyết định |

## 26. Checklist điều chỉnh quy trình dựa trên bằng chứng và chi phí duy trì

- [ ] Vấn đề được mô tả bằng dữ liệu và phạm vi cụ thể.
- [ ] Phân biệt output với outcome.
- [ ] Baseline code quality và inspection health được thu thập.
- [ ] Định nghĩa metric và scope được ghi rõ.
- [ ] Có metric chính và guardrail.
- [ ] Có giả thuyết và cơ chế giải thích.
- [ ] Thay đổi được giới hạn trong phạm vi thử nghiệm.
- [ ] Các yếu tố đồng thời được ghi nhận.
- [ ] Thời gian quan sát phù hợp với độ trễ outcome.
- [ ] Chi phí ban đầu và định kỳ được tính.
- [ ] Chi phí developer, reviewer và platform được xem xét.
- [ ] Gate failure được phân loại theo nguyên nhân.
- [ ] Rule/profile/gate có revision và approval.
- [ ] Report mới, đúng commit và đủ scope.
- [ ] Kết quả được so sánh trên định nghĩa metric nhất quán.
- [ ] False positive và finding bị bỏ sót được xem xét.
- [ ] Có decision record cho tiếp tục, điều chỉnh hoặc dừng.
- [ ] Kết quả thử nghiệm không thành công cũng được lưu.
- [ ] Có owner và lịch review định kỳ.
- [ ] Rollback hoặc phương án thay thế đã được xác định.

Điều chỉnh continuous inspection dựa trên bằng chứng đòi hỏi nhóm hiểu rõ vấn đề trước khi chọn giải pháp, đo baseline, hình thành giả thuyết có thể kiểm chứng và đánh giá cả outcome lẫn chi phí duy trì. Coverage, duplication, complexity, finding và quality gate chỉ có ý nghĩa khi scope, rule/profile và độ tin cậy report được giữ nhất quán. Một thay đổi đáng giữ là thay đổi cải thiện rủi ro hoặc hiệu quả workflow mà không tạo chi phí vận hành vượt quá giá trị nhận được. Khi có metric chính, guardrail, thử nghiệm nhỏ, TCO, decision record và ownership rõ ràng, continuous inspection có thể phát triển theo nhu cầu thực tế thay vì chạy theo các con số trên dashboard.

