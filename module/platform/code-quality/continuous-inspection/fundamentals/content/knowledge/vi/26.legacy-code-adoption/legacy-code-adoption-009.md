# Đánh giá lại sau giai đoạn thí điểm trước khi mở rộng

Khi đưa continuous inspection vào một hệ thống có nhiều mã cũ, nhóm không nên mở rộng chỉ vì pipeline thí điểm đã chạy được hoặc dashboard đã có dữ liệu. Một pilot cần được đánh giá bằng bằng chứng: công cụ có phân tích đúng phạm vi không, cảnh báo có hữu ích không, nhóm có xử lý được finding không, thời gian phản hồi có chấp nhận được không và chính sách có phù hợp với cách phát triển thực tế không.

Đánh giá cuối pilot là điểm ra quyết định. Nhóm có thể mở rộng, mở rộng có điều kiện, kéo dài thí điểm để thu thập thêm bằng chứng, điều chỉnh cách áp dụng hoặc dừng một phần triển khai. Quyết định phải dựa trên mục tiêu đã đặt ra trước pilot, dữ liệu quan sát được và rủi ro còn lại. Không nên thay đổi tiêu chí sau khi đã thấy kết quả chỉ để hợp thức hóa việc mở rộng.

Trong bối cảnh legacy code, cần tách chất lượng của mã hiện hữu khỏi chất lượng của thay đổi mới. Pilot không nhất thiết phải làm sạch toàn bộ backlog cũ. Một mục tiêu thực tế thường là tạo baseline đáng tin cậy, ngăn vấn đề mới tăng thêm, đưa finding quan trọng vào quy trình triage và chứng minh nhóm có thể vận hành chính sách mà không làm gián đoạn công việc.

## 1. Mục tiêu của lần đánh giá sau pilot

Đánh giá sau pilot trả lời bốn câu hỏi:

1. **Có đạt mục tiêu không?** Những giả thuyết và kết quả mong đợi ban đầu có được chứng minh bằng dữ liệu không?
2. **Có vận hành được không?** Developer, reviewer và platform team có thể duy trì quy trình với chi phí hợp lý không?
3. **Có an toàn để mở rộng không?** Phạm vi phân tích, rule, gate, ngoại lệ và quy trình khắc phục có đủ tin cậy không?
4. **Cần thay đổi gì trước bước tiếp theo?** Những vấn đề nào phải giải quyết trước khi thêm repository, module hoặc team?

Không dùng một chỉ số đơn lẻ như số finding giảm, coverage tăng hoặc pipeline pass rate để kết luận. Một chỉ số tốt có thể đi cùng source scope bị thu hẹp, rule bị tắt, test không chạy hoặc developer bỏ qua công cụ. Cần đọc các chỉ số trong bối cảnh và đối chiếu bằng chứng gốc.

### 1.1. Phân biệt ba lớp kết quả

| Lớp | Nội dung | Câu hỏi đánh giá |
| --- | --- | --- |
| Kết quả kỹ thuật | Scanner, rule, report, source scope, coverage và quality gate. | Hệ thống có tạo kết quả đúng, đủ và ổn định không? |
| Kết quả quy trình | Triage, owner, remediation, review, thời gian phản hồi và xử lý ngoại lệ. | Nhóm có biến finding thành hành động được không? |
| Kết quả tổ chức | Mức chấp nhận, năng lực vận hành, chi phí và khả năng nhân rộng. | Mô hình này có phù hợp để áp dụng cho các nhóm khác không? |

Một pilot có thể thành công về kỹ thuật nhưng chưa sẵn sàng mở rộng vì đội ngũ chưa có owner hoặc thời gian xử lý finding. Ngược lại, nhóm có thể hài lòng với quy trình nhưng dữ liệu scanner chưa đáng tin; khi đó cần sửa tích hợp trước khi dùng gate bắt buộc.

## 2. Quay lại giả thuyết và tiêu chí đã đặt trước pilot

Trước khi xem dashboard, mở lại kế hoạch pilot đã được phê duyệt. Xác nhận mục tiêu, phạm vi, thời gian, đối tượng, KPI, ngưỡng thành công và điều kiện dừng. Đây là cơ sở để đánh giá công bằng.

Một giả thuyết pilot có thể được diễn đạt như sau:

> Với các thay đổi mới trong một số module legacy được chọn, continuous inspection có thể phát hiện sớm vấn đề theo bộ rule đã thống nhất, cung cấp phản hồi đủ nhanh cho pull request và giúp nhóm xử lý finding có ưu tiên mà không làm thời gian CI tăng vượt giới hạn chấp nhận.

Giả thuyết này cần được chuyển thành tiêu chí có thể kiểm tra:

- Các module mục tiêu được phân tích đầy đủ và đúng revision.
- Rule bắt buộc được bật và có mapping đúng với ngôn ngữ/framework.
- Finding mới có owner và được triage trong thời hạn đã thống nhất.
- Tỷ lệ cảnh báo không hữu ích nằm trong mức chấp nhận.
- CI và scanner đáp ứng SLO đã đặt.
- Quality gate chỉ chặn khi có bằng chứng hợp lệ.
- Developer và reviewer hiểu cách xử lý finding.
- Chi phí vận hành phù hợp với năng lực của nhóm.

### 2.1. Không đổi mục tiêu giữa chừng mà không ghi nhận

Trong pilot, nhóm có thể phải điều chỉnh ngưỡng, rule hoặc source scope. Mỗi thay đổi cần được ghi lại cùng lý do, người phê duyệt, thời điểm hiệu lực và tác động tới khả năng so sánh. Nếu một tiêu chí ban đầu không còn phù hợp, hãy ghi rõ tiêu chí thay thế và đánh giá riêng dữ liệu trước/sau thay đổi.

Không được lấy một ngưỡng mới dễ đạt hơn rồi áp ngược cho toàn bộ giai đoạn để báo cáo thành công. Nếu thay đổi là cần thiết, hãy công khai nó như một quyết định học được từ pilot.

## 3. Kiểm tra phạm vi và chất lượng dữ liệu trước khi đánh giá

Kết quả pilot chỉ có ý nghĩa nếu biết chính xác mã nào đã được kiểm tra và pipeline có tạo đủ bằng chứng hay không.

### 3.1. Xác nhận cohort thí điểm

Ghi lại:

- Repository và module tham gia.
- Branch và loại analysis: pull request, main hoặc scheduled scan.
- Ngôn ngữ, build system và framework.
- Số file production/test/generated trong scope.
- Commit đầu/cuối của giai đoạn.
- Số pull request và số lần phân tích.
- Nhóm developer, reviewer và owner tham gia.
- Những module hoặc loại mã bị loại khỏi pilot, cùng lý do.

Nếu repository hoặc module được thêm/bỏ giữa pilot, cần chia dữ liệu thành các cohort tương ứng. Không so sánh tổng số finding trước/sau khi phạm vi thay đổi mà không chuẩn hóa.

### 3.2. Kiểm tra tính đầy đủ của analysis

Trước khi đánh giá finding hoặc metrics, xác minh:

- Analysis task đã hoàn tất.
- Project, branch và commit SHA khớp với CI event.
- Source file/component counts phù hợp expected scope.
- Không có module quan trọng bị bỏ qua.
- Quality profile và rule version được ghi nhận.
- Exclusions có lý do và không vô tình loại cả source tree.
- Coverage report thuộc đúng revision và được import thành công.
- Test suites bắt buộc đã chạy, report hợp lệ.
- Không dùng kết quả stale hoặc dashboard snapshot cũ.

Một analysis rỗng không thể được tính là một lần scan thành công. Một pipeline màu xanh nhưng không chạy test cũng không phải bằng chứng pilot đạt. Tách rõ completed, failed, incomplete, stale và not applicable trong số liệu.

### 3.3. Đo độ bao phủ của pilot

Có thể tính:

\[
\text{Analysis coverage} =
\frac{\text{Số module mục tiêu có analysis hợp lệ}}
{\text{Tổng số module mục tiêu}} \times 100\%
\]

Đây là tỷ lệ module có kết quả hợp lệ, không phải code coverage từ test. Nếu cần đo tỷ lệ source được phân tích, dùng một metric riêng với mẫu số source files hoặc LOC theo định nghĩa đã thống nhất.

Không gộp analysis coverage, test coverage và rule coverage thành một tỷ lệ chung. Chúng đo ba khía cạnh khác nhau:

- Analysis coverage: phạm vi mã có được scanner phân tích không?
- Test coverage: mã executable được test thực thi bao phủ tới mức nào?
- Rule coverage: các control/rule bắt buộc có được bật và hỗ trợ trong scope không?

## 4. Đánh giá baseline và mục tiêu legacy code

Legacy code thường có backlog lớn được tích lũy qua nhiều năm. Nếu dùng tổng số issue toàn branch làm điều kiện duy nhất, pilot có thể bị đánh giá thất bại dù đã ngăn được vấn đề mới.

### 4.1. Tách new code và existing code

Đánh giá riêng:

| Phạm vi | Câu hỏi | Chỉ số phù hợp |
| --- | --- | --- |
| New code | Thay đổi mới có đưa thêm vấn đề vào hệ thống không? | New findings, new-code coverage, duplication trên mã mới, gate pass rate. |
| Existing code | Backlog cũ có được hiểu và kiểm soát tốt hơn không? | Baseline findings, finding đã triage, issue quan trọng được xử lý, tuổi backlog. |
| Changed legacy code | Phần mã cũ được sửa có cải thiện mà không phát sinh vấn đề mới không? | Finding trên diff, regression, test evidence và metrics tại khu vực thay đổi. |

Áp dụng nguyên tắc không làm xấu thêm có thể là bước đầu hợp lý: không yêu cầu xử lý mọi issue cũ ngay, nhưng yêu cầu thay đổi mới không tạo thêm issue nghiêm trọng và có bằng chứng kiểm thử phù hợp.

### 4.2. Xác nhận baseline ổn định

Baseline cần gắn với:

- Commit hoặc thời điểm snapshot.
- Branch và project identity.
- Scanner/analyzer version.
- Quality profile và rule parameters.
- Source scope và exclusions.
- New-code definition.
- Finding identity và trạng thái.

Nếu scanner hoặc profile thay đổi giữa pilot, số finding có thể đổi do cách phát hiện. Khi đó cần chạy lại trên cùng revision hoặc đánh dấu điểm chuyển đổi để không diễn giải nhầm là chất lượng mã thay đổi.

### 4.3. Không đặt mục tiêu xóa hết finding cũ trong pilot ngắn

Một pilot có thể chứng minh rằng nhóm:

- Nhận diện được issue nghiêm trọng trong legacy code.
- Phân loại và gán owner cho backlog.
- Chặn được issue mới trong PR.
- Ưu tiên sửa khu vực đang thay đổi.
- Có kế hoạch giảm backlog theo rủi ro.

Đây là các kết quả có giá trị ngay cả khi tổng số code smell hoặc duplication chưa giảm đáng kể. Mục tiêu remediation toàn bộ legacy backlog cần một kế hoạch riêng, có nguồn lực và lộ trình.

## 5. Bộ chỉ số đánh giá sau pilot

Nên dùng một bộ KPI cân bằng giữa chất lượng kỹ thuật, hiệu quả quy trình và trải nghiệm developer. Mỗi KPI cần định nghĩa, nguồn dữ liệu, mẫu số, kỳ đo và owner.

### 5.1. KPI về độ tin cậy của công cụ

| KPI | Cách đo | Điều cần chú ý |
| --- | --- | --- |
| Analysis success rate | Analysis completed hợp lệ / tổng analysis dự kiến. | Loại incomplete, stale và duplicate khỏi mẫu số theo quy tắc công khai. |
| Scope completeness | Module/source scope được phân tích / scope dự kiến. | Dùng manifest hoặc expected inventory. |
| Report import success | Report được import hợp lệ / report bắt buộc. | Không chỉ kiểm tra file tồn tại. |
| Test evidence availability | Test suites có report hợp lệ / test suites bắt buộc. | Tách suite skipped và zero-test. |
| Gate result freshness | Gate thuộc đúng commit hiện tại / gate được yêu cầu. | Không dùng kết quả của revision cũ. |

Nếu các KPI này thấp, không nên dùng finding count để đánh giá hiệu quả pilot vì công cụ chưa quan sát đủ phạm vi.

### 5.2. KPI về chất lượng mã

- Số finding mới theo loại và severity.
- Số finding nghiêm trọng mới trên mỗi PR.
- New-code coverage và thay đổi so với baseline.
- Duplication trên mã mới.
- Complexity của function hoặc file thay đổi.
- Số regression hoặc issue bị mở lại.
- Số lỗi được phát hiện sau merge có liên quan tới phạm vi pilot.

Khi so sánh module khác quy mô, cần xem tỷ lệ trên KLOC hoặc số file cùng với số tuyệt đối. Không dùng density để che các issue có impact cao.

### 5.3. KPI về triage và remediation

| KPI | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Triage coverage | Finding được xác nhận/phân loại / finding cần triage. | Nhóm có hiểu backlog không? |
| Time to triage | Thời gian từ first seen tới quyết định triage. | Cảnh báo có được xử lý kịp không? |
| Owner assignment rate | Finding có owner / finding cần xử lý. | Trách nhiệm có rõ không? |
| Remediation rate | Finding được xác minh đã sửa / finding được đưa vào kế hoạch. | Nhóm có biến kết quả scan thành cải tiến không? |
| Reopen rate | Finding đã đóng nhưng xuất hiện lại / finding đã đóng. | Việc sửa có bền vững không? |
| Aging by priority | Tuổi finding theo P0/P1/P2/P3. | Rủi ro có bị để tồn đọng không? |

Không tính finding được đánh dấu false positive hoặc accepted risk như finding đã sửa. Báo cáo các trạng thái này riêng.

### 5.4. KPI về trải nghiệm và hiệu năng CI

- Thời gian PR analysis p50/p95.
- Queue wait và processing time.
- Thời gian CI tăng thêm do inspection.
- Tỷ lệ pipeline timeout/failure do scanner.
- Số lần retry và task trùng.
- Tỷ lệ PR bị block bởi finding xác nhận là hợp lệ.
- Tỷ lệ cảnh báo không hữu ích.
- Thời gian developer dành cho triage và remediation.

Nếu thời gian CI tăng nhưng tỷ lệ finding hữu ích thấp, cần điều chỉnh scope hoặc rule trước khi mở rộng. Nếu gate block thường xuyên vì lỗi hạ tầng, cần sửa độ tin cậy pipeline.

### 5.5. KPI về adoption

- Tỷ lệ PR trong cohort có analysis hợp lệ.
- Tỷ lệ developer/reviewer sử dụng finding trong review.
- Tỷ lệ finding có owner.
- Tỷ lệ nhóm hoàn tất onboarding.
- Tỷ lệ ngoại lệ có lý do, approver và ngày review.
- Mức độ hài lòng hoặc phản hồi về độ rõ của cảnh báo.

Adoption không chỉ là số lần scanner được gọi. Nếu developer bỏ qua report, tắt check hoặc chuyển mọi finding thành ngoại lệ, quy trình chưa được chấp nhận dù pipeline có nhiều lượt chạy.

## 6. Đánh giá chất lượng cảnh báo

Số finding lớn không đồng nghĩa công cụ hữu ích. Cần xác minh cảnh báo có đúng, có thể hành động và có đủ ngữ cảnh cho developer hay không.

### 6.1. Phân loại finding sau triage

Có thể dùng các nhóm:

- Confirmed: finding đúng và có thể tái hiện hoặc xác minh từ code.
- False positive: rule báo nhưng điều kiện thực tế không tạo vấn đề.
- Not applicable: rule không phù hợp với code/path hoặc framework trong trường hợp cụ thể.
- Accepted risk: vấn đề có thật nhưng được chấp nhận tạm thời theo quy trình.
- Duplicate: finding trùng với một issue đã được theo dõi.
- Needs investigation: chưa đủ bằng chứng để kết luận.

Không gộp false positive, not applicable và accepted risk thành một trạng thái “ignored”. Chúng có ý nghĩa và yêu cầu phê duyệt khác nhau.

### 6.2. Đo tỷ lệ cảnh báo hữu ích

Một chỉ số đơn giản có thể là:

\[
\text{Confirmed ratio} =
\frac{\text{Confirmed findings}}
{\text{Findings đã triage}} \times 100\%
\]

Có thể đo thêm tỷ lệ false positive, tỷ lệ not applicable và tỷ lệ chưa triage. Mẫu số phải chỉ gồm finding đã có quyết định; nếu đưa finding chưa xem vào mẫu số, tỷ lệ sẽ bị sai lệch.

Không nên dùng confirmed ratio để xếp hạng cá nhân hoặc nhóm. Chỉ số này dùng để đánh giá rule/profile và chất lượng tín hiệu, không phải năng lực developer.

### 6.3. Phân tích theo rule

Với từng rule quan trọng, xem:

- Số finding phát sinh.
- Tỷ lệ confirmed/false positive.
- Ngôn ngữ và framework được hỗ trợ.
- Thời gian triage trung vị.
- Số finding được sửa.
- Số finding bị mở lại.
- Chi phí runtime.
- Các tình huống rule bỏ sót đã biết.

Rule có false positive cao có thể cần điều chỉnh parameter, model framework, source scope hoặc hướng dẫn. Không tắt rule chỉ vì một vài finding khó xử lý nếu nó vẫn phát hiện rủi ro quan trọng.

### 6.4. Kiểm tra false negative bằng fixture

Không thể suy ra scanner không bỏ sót chỉ từ finding đã thấy. Dùng fixture có positive và negative cases cho các control quan trọng:

- Positive case phải tạo finding dự kiến.
- Negative case không nên tạo finding sai.
- Boundary case kiểm tra điều kiện ranh giới.
- Framework-specific case kiểm tra API thực tế của dự án.

Nếu công cụ không phát hiện một positive fixture, ghi nhận gap trước khi mở rộng enforcement.

## 7. Đánh giá hiệu quả xử lý legacy backlog

Pilot nên chứng minh backlog có thể được quản lý theo rủi ro và thay đổi đang diễn ra, không chỉ tạo thêm một danh sách cảnh báo.

### 7.1. Đánh giá theo priority

Kiểm tra:

- Finding P0/P1 đã được xác minh và gán owner chưa?
- Issue có ảnh hưởng tới luồng critical hoặc dữ liệu nhạy cảm đã có kế hoạch chưa?
- Finding P2/P3 có được đưa vào backlog có thứ tự không?
- Ngoại lệ accepted risk có mitigation và expiry không?
- Finding quá hạn có escalation đúng không?

### 7.2. Đánh giá theo khu vực đang thay đổi

Legacy code thường được cải thiện dần khi developer sửa feature hoặc bug. Xem các PR chạm tới khu vực có finding cũ:

- Finding nào được sửa trong quá trình thay đổi?
- Có test bảo vệ hành vi cũ không?
- Complexity hoặc duplication có giảm không?
- Có tạo finding mới trong cùng module không?
- Thay đổi có mở rộng scope ngoài dự kiến không?

Đây là cách đánh giá “boy scout rule” có bằng chứng: mỗi lần thay đổi có thể cải thiện khu vực liên quan mà không yêu cầu refactor toàn hệ thống.

### 7.3. Đo backlog aging và flow

Theo dõi số finding ở từng trạng thái:

~~~text
New
  |
  v
Needs triage
  |
  v
Confirmed / Accepted risk / False positive
  |
  +------> Planned
  |          |
  |          v
  |       In progress
  |          |
  |          v
  +------> Resolved
             |
             v
        Verified by scan
~~~

Một finding chỉ nên được coi là resolved khi thay đổi đã được kiểm tra lại bằng analysis phù hợp. Đóng ticket mà scanner vẫn báo issue có thể là dấu hiệu trạng thái không đồng bộ.

## 8. Đánh giá hiệu năng và tác động tới quy trình phát triển

Continuous inspection có ích khi phản hồi đủ nhanh để developer xử lý trong ngữ cảnh thay đổi. Nếu kết quả tới quá muộn, finding trở thành công việc tách rời và dễ bị bỏ qua.

### 8.1. Đo thời gian đầu-cuối

Đo riêng:

- Thời gian build/test.
- Thời gian upload report.
- Queue wait.
- Scanner processing.
- Gate evaluation.
- Thời gian developer nhận và xử lý finding.

Không chỉ nhìn tổng CI duration. Nếu queue wait chiếm phần lớn, tăng worker hoặc điều tiết concurrency có thể hữu ích hơn việc giảm rule. Nếu processing time tăng do source scope hoặc analyzer, cần xem profile và dữ liệu đầu vào.

### 8.2. Đo tác động lên PR

So sánh trước/sau pilot:

- PR lead time.
- Thời gian chờ required checks.
- Số lần rerun CI.
- Tỷ lệ PR bị block và lý do block.
- Số finding được sửa trước merge.
- Số issue mới phát hiện sau merge.

Khi diễn giải, chú ý các yếu tố khác như kỳ nghỉ, release peak, thay đổi team, build migration hoặc sự cố CI. Không quy mọi thay đổi lead time cho scanner nếu không có thiết kế so sánh phù hợp.

### 8.3. Tính chi phí vận hành

Ghi nhận:

- Phút runner tăng thêm.
- Tài nguyên scanner/server.
- License hoặc chi phí hạ tầng.
- Thời gian platform team bảo trì.
- Thời gian developer triage.
- Thời gian security/quality owner xem xét ngoại lệ.
- Chi phí đào tạo và onboarding.

So sánh chi phí với lợi ích và rủi ro được kiểm soát. Một pilot nhỏ có thể dùng nhiều hỗ trợ thủ công; khi mở rộng, phần công việc thủ công đó có thể tăng nhanh hơn tuyến tính.

## 9. Thu thập phản hồi từ người tham gia

Dashboard không thể giải thích hết trải nghiệm. Cần lấy phản hồi từ developer, reviewer, module owner, platform team và security/quality owner.

### 9.1. Câu hỏi phỏng vấn

- Finding có mô tả đủ rõ để hiểu và sửa không?
- Thời điểm nhận cảnh báo có phù hợp với quy trình PR không?
- Rule nào tạo nhiều cảnh báo không hữu ích?
- Có finding quan trọng nào bị bỏ sót hoặc tới quá muộn không?
- Quy trình xin ngoại lệ có rõ và mất bao lâu?
- Quality gate có chặn đúng trường hợp không?
- Developer có biết ai hỗ trợ khi không hiểu finding không?
- Việc sửa finding có làm tăng đáng kể thời gian hoàn thành PR không?
- Tài liệu/onboarding còn thiếu phần nào?

### 9.2. Phân biệt ý kiến và bằng chứng

Phản hồi như “scanner quá chậm” cần được đối chiếu với queue wait, processing time và CI duration. “Có quá nhiều false positive” cần được đối chiếu với kết quả triage theo rule. “Gate chặn không hợp lý” cần xem gate condition và finding cụ thể.

Không bỏ qua cảm nhận của người dùng chỉ vì metric hệ thống tốt. Cảm nhận có thể chỉ ra vấn đề về cách giải thích, vị trí hiển thị hoặc quy trình hỗ trợ mà số liệu kỹ thuật chưa đo.

### 9.3. Ghi nhận nhóm ít tham gia

Nếu chỉ một vài developer tích cực phản hồi, dữ liệu adoption có thể thiên lệch. Ghi rõ số người được hỏi, vai trò, module và tỷ lệ phản hồi. Không suy rộng trải nghiệm của một nhóm nhỏ cho toàn tổ chức.

## 10. Ma trận quyết định: mở rộng, giữ lại, điều chỉnh hay dừng

Quyết định nên dựa trên nhiều điều kiện. Không cần mọi KPI đều hoàn hảo, nhưng các điều kiện bắt buộc về tính đúng đắn và an toàn phải đạt.

| Quyết định | Khi nào phù hợp | Hành động |
| --- | --- | --- |
| Go – Mở rộng | Bằng chứng tin cậy, mục tiêu chính đạt, chi phí chấp nhận được, owner và hỗ trợ sẵn sàng. | Mở rộng theo cohort tiếp theo, giữ giám sát và review định kỳ. |
| Conditional go – Mở rộng có điều kiện | Phần lớn tiêu chí đạt, còn gap có phạm vi rõ và có kiểm soát bù trừ. | Mở rộng giới hạn, gắn điều kiện, owner và hạn hoàn thành gap. |
| Hold – Kéo dài pilot | Dữ liệu chưa đủ, cohort chưa đại diện hoặc có KPI biến động cần thêm quan sát. | Giữ nguyên phạm vi, thu thập thêm evidence, không mở rộng gate. |
| Adjust – Điều chỉnh rồi đánh giá lại | Policy, scope, rule hoặc quy trình chưa phù hợp nhưng có thể sửa. | Thay đổi có kiểm soát, chạy lại trên cohort phù hợp và so sánh. |
| Stop – Dừng | Có rủi ro nghiêm trọng, kết quả không đáng tin hoặc chi phí/ảnh hưởng không thể chấp nhận. | Tắt enforcement liên quan theo kế hoạch, giữ evidence, xử lý nguyên nhân và quyết định hướng khác. |

### 10.1. Điều kiện bắt buộc trước khi Go

Ví dụ các điều kiện tối thiểu:

- Analysis đúng project, branch và revision.
- Source scope và test evidence đủ tin cậy.
- Rule/control bắt buộc đã được kiểm chứng trên fixture.
- Không có lỗi nghiêm trọng về dữ liệu, credentials hoặc gate state.
- Finding có thể triage và gán owner.
- Có quy trình xử lý false positive và accepted risk.
- Thời gian CI nằm trong budget được phê duyệt.
- Có owner vận hành, hỗ trợ và xử lý sự cố.

Nếu một điều kiện bắt buộc chưa đạt, không nên bù bằng điểm KPI tốt ở chiều khác. Ví dụ, adoption cao không bù được việc scanner bỏ sót toàn bộ một source module quan trọng.

### 10.2. Conditional go cần điều kiện cụ thể

Không ghi “mở rộng nhưng theo dõi thêm” chung chung. Mỗi điều kiện cần có:

- Gap hoặc rủi ro.
- Phạm vi ảnh hưởng.
- Biện pháp tạm thời.
- Owner.
- Hạn hoàn thành.
- Metric xác nhận đã xử lý.
- Điều kiện rollback hoặc dừng mở rộng.

## 11. Ví dụ bảng đánh giá cuối pilot

Giả sử pilot chạy trong 6 tuần trên ba module legacy. Dữ liệu sau chỉ minh họa cách trình bày, không phải ngưỡng chuẩn.

| Tiêu chí | Kết quả | Mục tiêu pilot | Đánh giá |
| --- | ---: | ---: | --- |
| Module có analysis hợp lệ | 3/3 | 3/3 | Đạt |
| PR có analysis hợp lệ | 96% | >= 95% | Đạt |
| Analysis p95 | 8,5 phút | <= 10 phút | Đạt |
| Test suite bắt buộc có report | 100% | 100% | Đạt |
| Finding đã triage | 88% | >= 90% | Chưa đạt |
| Confirmed ratio | 72% | >= 70% | Đạt |
| Finding P1 có owner | 100% | 100% | Đạt |
| New-code coverage | 83% | >= 80% | Đạt |
| PR rerun do scanner failure | 4% | <= 2% | Chưa đạt |

Kết quả không dẫn tới một kết luận tự động. Ví dụ, nhóm có thể chọn conditional go nếu hai gap có kế hoạch khắc phục rõ và không ảnh hưởng tới điều kiện bắt buộc. Nếu scanner failure làm mất gate evidence hoặc một module chưa được phân tích đúng, cần hold dù các KPI khác tốt.

### 11.1. Cách viết nhận định có bằng chứng

Nhận định tốt:

> Ba module trong cohort đều có analysis hợp lệ; 96% PR nhận kết quả đúng revision. Thời gian p95 đạt mục tiêu. Tuy nhiên, triage coverage còn thấp hơn mục tiêu và tỷ lệ rerun do scanner failure cao hơn giới hạn. Đề xuất mở rộng có điều kiện sau khi hoàn tất hướng dẫn triage và ổn định tích hợp scanner.

Nhận định yếu:

> Pilot thành công vì hầu hết pipeline xanh và developer thấy ổn.

Nhận định tốt chỉ ra mẫu số, mục tiêu, gap và hành động tiếp theo. Nhận định yếu không cho biết pipeline xanh do chất lượng mã hay do thiếu kiểm tra.

## 12. Điều chỉnh policy sau pilot

Pilot thường phát hiện rule quá rộng, threshold không hợp lý hoặc quy trình ngoại lệ chưa rõ. Điều chỉnh là bình thường, nhưng cần giữ khả năng truy vết.

### 12.1. Phân loại loại thay đổi

- Rule tuning: thay parameter hoặc model để giảm noise.
- Scope correction: sửa source roots, exclusions hoặc module mapping.
- Gate adjustment: thay điều kiện chặn/cảnh báo sau đánh giá rủi ro.
- Workflow change: thay thời điểm scan, owner hoặc triage process.
- Documentation/training: cải thiện mô tả finding và hướng dẫn.
- Capacity change: thay worker, concurrency hoặc timeout budget.

### 12.2. Không hạ policy chỉ để cải thiện KPI

Nếu false positive cao, kiểm tra rule và framework model trước. Nếu CI chậm, kiểm tra queue và processing trước. Nếu backlog lớn, tách new code khỏi existing code và lập kế hoạch remediation. Không tắt rule quan trọng hoặc hạ threshold mà không đánh giá rủi ro.

Mỗi thay đổi gate cần có người phê duyệt, lý do, ngày hiệu lực và phạm vi áp dụng. Lưu lại kết quả trước/sau để biết thay đổi có thực sự cải thiện tín hiệu hay chỉ làm số liệu đẹp hơn.

### 12.3. Cập nhật tài liệu và hỗ trợ

Nếu developer thường xuyên hiểu sai finding, cải thiện:

- Mô tả rule bằng ngôn ngữ dễ hiểu.
- Ví dụ code trước/sau nếu phù hợp.
- Hướng dẫn triage và cách xin ngoại lệ.
- Kênh hỏi đáp và owner hỗ trợ.
- Checklist cho reviewer.

Đào tạo nên tập trung vào các finding thực tế trong pilot thay vì chỉ giới thiệu giao diện scanner.

## 13. Lập kế hoạch mở rộng theo cohort

Khi quyết định Go, không nên bật đồng loạt toàn tổ chức nếu năng lực vận hành chưa được kiểm chứng. Mở rộng theo cohort giúp phát hiện vấn đề trước khi chúng lan rộng.

### 13.1. Chọn cohort tiếp theo

Chọn nhóm có tính đại diện và có khả năng hỗ trợ lẫn nhau:

- Một module cùng ngôn ngữ/framework với pilot để xác nhận khả năng lặp lại.
- Một module có đặc điểm khác để kiểm tra giới hạn của rule.
- Một team có mức trưởng thành CI khác để đánh giá onboarding.
- Một module có mức criticality cao hơn nhưng có owner và kế hoạch hỗ trợ phù hợp.

Không chọn toàn module dễ nhất rồi kết luận mô hình phù hợp cho mọi hệ thống. Cũng không bắt đầu mở rộng ở phạm vi rủi ro cao nhất nếu chưa có bằng chứng và năng lực hỗ trợ.

### 13.2. Các wave triển khai

~~~text
Pilot cohort
     |
     v
Đánh giá và quyết định
     |
     v
Wave 1: module tương đồng
     |
     v
Review KPI, gap và support load
     |
     v
Wave 2: module có đặc điểm khác
     |
     v
Review policy và khả năng vận hành
     |
     v
Wave 3: mở rộng phạm vi tổ chức
     |
     v
Chuyển sang vận hành thường xuyên
~~~

Mỗi wave cần có:

- Cohort và owner.
- Ngày bắt đầu/kết thúc.
- Source scope và rule/profile version.
- Điều kiện vào wave.
- KPI và ngưỡng.
- Kênh hỗ trợ.
- Điều kiện pause/rollback.
- Người ra quyết định tiếp tục.

### 13.3. Không tăng đồng thời mọi biến số

Nếu cùng lúc thêm repository, bật nhiều rule, đổi scanner version và chuyển gate sang blocking, sẽ khó biết nguyên nhân khi pipeline hoặc adoption suy giảm. Nên thay đổi theo từng nhóm có thể quan sát, ghi version và đánh giá tác động trước khi thay đổi tiếp.

## 14. Chuẩn bị năng lực vận hành trước khi mở rộng

Mở rộng không chỉ là thêm project key vào scanner. Cần xác định ai chịu trách nhiệm cho các phần việc phát sinh.

| Vai trò | Trách nhiệm |
| --- | --- |
| Program/policy owner | Giữ mục tiêu, tiêu chí và quyết định thay đổi policy. |
| Platform/DevEx owner | Duy trì scanner integration, CI templates, credentials và capacity. |
| Module owner | Xác nhận scope, nhận finding và lập kế hoạch remediation. |
| Security/quality specialist | Review finding chuyên môn, rule gap và ngoại lệ. |
| Developer/reviewer | Xử lý finding trong thay đổi và cung cấp feedback. |
| Support/on-call | Xử lý scanner outage, queue backlog và lỗi tích hợp. |

Trước mỗi wave, xác nhận:

- Owner đã được chỉ định và có thời gian.
- Tài liệu onboarding cập nhật.
- Dashboard và alert hoạt động.
- Quy trình escalation rõ.
- Quota/capacity đủ cho tải dự kiến.
- Exception approval có người thay thế khi owner vắng mặt.
- Có cách rollback cấu hình nếu phát hiện lỗi diện rộng.

## 15. Quản lý rủi ro và điều kiện dừng

Đánh giá sau pilot cần xác định các rủi ro có thể làm việc mở rộng gây hại.

### 15.1. Rủi ro kỹ thuật

- Scanner bỏ sót source hoặc phân tích nhầm branch.
- Rule không hỗ trợ framework quan trọng.
- Coverage report sai revision.
- Quality gate dùng kết quả stale.
- Scanner outage hoặc queue dài làm block PR.
- Credentials hoặc token bị lộ qua log.

### 15.2. Rủi ro quy trình

- Finding không có owner.
- Developer tạo suppression quá rộng.
- Accepted risk không có expiry.
- Gate block nhưng không có escalation path.
- Backlog tăng nhanh hơn năng lực remediation.
- Nhóm xem dashboard nhưng không có hành động.

### 15.3. Rủi ro tổ chức

- Platform team trở thành bottleneck hỗ trợ.
- Các nhóm không đồng ý với taxonomy hoặc priority.
- Chi phí license/hạ tầng tăng vượt ngân sách.
- Thay đổi policy không có governance.
- Mở rộng quá nhanh khiến developer mất niềm tin vào cảnh báo.

### 15.4. Điều kiện pause hoặc rollback

Ví dụ:

- Analysis không còn xác minh được revision hoặc scope.
- Gate pass khi thiếu evidence bắt buộc.
- False positive tăng vượt ngưỡng trong nhiều kỳ.
- CI latency vượt SLO và ảnh hưởng merge flow.
- Scanner outage kéo dài mà không có chế độ xử lý thay thế được phê duyệt.
- Finding P0/P1 không có owner hoặc không được xử lý theo policy.
- Có dấu hiệu suppression/exclusion làm mất kiểm soát.

Rollback cần được định nghĩa trước: ai có quyền kích hoạt, phần nào được tắt, cách giữ evidence, cách tiếp tục kiểm tra thủ công và điều kiện bật lại. Không xóa lịch sử hoặc baseline khi rollback.

## 16. Ghi nhận quyết định sau pilot

Một decision record ngắn giúp các nhóm sau hiểu vì sao mở rộng hoặc chưa mở rộng.

Mẫu:

~~~yaml
pilot_review:
  cohort:
    repositories:
      - service-a
      - service-b
    modules:
      - billing
      - identity
  period:
    start: YYYY-MM-DD
    end: YYYY-MM-DD
  policy_version: 2
  scanner_version: X.Y
  decision: conditional-go
  evidence:
    analysis_completeness: 98
    triage_coverage: 88
    pr_analysis_p95_minutes: 8.5
    new_code_coverage_percent: 83
  conditions:
    - issue: "Triage coverage below target"
      owner: "team-quality"
      due: YYYY-MM-DD
      verification: "Triage coverage >= agreed target"
  approvers:
    - engineering-owner
    - platform-owner
  review_date: YYYY-MM-DD
~~~

Đây là ví dụ cấu trúc, không phải schema bắt buộc. Không ghi token, secret hoặc dữ liệu nhạy cảm. Số liệu phải dẫn tới dashboard/report hoặc snapshot cụ thể để người đọc kiểm chứng.

Decision record nên trả lời:

- Phạm vi nào đã được đánh giá?
- Tiêu chí nào đạt, chưa đạt hoặc không đo được?
- Những thay đổi policy nào diễn ra trong pilot?
- Rủi ro nào còn tồn tại?
- Quyết định và lý do?
- Điều kiện mở rộng hoặc dừng?
- Ai phê duyệt và khi nào review lại?

## 17. Ví dụ quyết định: mở rộng có điều kiện

Một nhóm thí điểm trên ba module Java legacy trong sáu tuần. Analysis chạy đúng revision và scope ở hầu hết PR; new-code gate hoạt động ổn định; các finding security nghiêm trọng đều được gán owner. Tuy nhiên, một số rule về framework nội bộ có false positive cao và triage coverage chưa đạt mục tiêu.

Đánh giá:

1. Tính đúng đắn của analysis và gate đạt điều kiện bắt buộc.
2. Các rule có false positive cao được xác định cụ thể, không phải toàn bộ profile.
3. Module owner có thể xử lý finding P1 nhưng chưa có đủ thời gian triage toàn bộ backlog P2/P3.
4. CI p95 nằm trong budget.
5. Platform team có khả năng hỗ trợ thêm một wave nếu giới hạn số module.

Quyết định hợp lý có thể là conditional go:

- Mở rộng sang hai module tương đồng.
- Tinh chỉnh rule framework nội bộ và chạy fixture trước khi bật blocking.
- Giữ các rule còn tranh cãi ở chế độ cảnh báo trong wave tiếp theo.
- Đặt mục tiêu triage coverage và thời hạn cho owner.
- Review sau hai tuần trước khi thêm cohort mới.

Quyết định này giữ được kiểm soát quan trọng, đồng thời giới hạn quy mô trong lúc xử lý gap. Nó cũng đặt ra điều kiện đo được để chuyển sang wave tiếp theo.

## 18. Những sai lầm thường gặp khi kết thúc pilot

**Mở rộng chỉ vì pipeline chạy được:** thành công kỹ thuật chưa chứng minh cảnh báo hữu ích hoặc quy trình vận hành bền vững. Đánh giá đủ ba lớp kỹ thuật, quy trình và tổ chức.

**Chỉ nhìn tổng finding giảm:** số finding có thể giảm do scope hoặc rule thay đổi. Kiểm tra source counts, profile và baseline.

**Dùng backlog legacy để kết luận pilot thất bại:** mục tiêu pilot có thể là kiểm soát new code và tạo baseline. Tách new code, existing code và changed legacy code.

**Không ghi nhận thay đổi tiêu chí:** số liệu trước/sau mất khả năng so sánh. Version hóa policy và đánh dấu thời điểm hiệu lực.

**Coi mọi finding là đúng:** false positive làm giảm niềm tin. Triage theo rule và dùng fixture kiểm tra.

**Coi finding được ignore là đã sửa:** false positive, accepted risk và resolved có ý nghĩa khác nhau. Báo cáo riêng trạng thái.

**Không hỏi developer/reviewer:** dashboard không cho thấy đầy đủ chi phí và khó khăn trong công việc. Kết hợp phỏng vấn với telemetry.

**Mở rộng đồng loạt:** một gap nhỏ trong pilot có thể ảnh hưởng hàng chục team. Chia wave và review giữa các wave.

**Không có owner cho điều kiện còn lại:** conditional go trở thành mở rộng vô thời hạn. Gán owner, deadline và verification.

**Không định nghĩa rollback:** nhóm không biết phải làm gì khi scanner hoặc gate gây sự cố. Xác định quyền, phạm vi và điều kiện bật lại trước wave.

## 19. Checklist đánh giá lại sau pilot

- [ ] Mục tiêu, giả thuyết và tiêu chí thành công ban đầu được xem lại.
- [ ] Mọi thay đổi scope, rule, threshold và baseline trong pilot được ghi nhận.
- [ ] Cohort, repository, module, commit và thời gian đo được xác định rõ.
- [ ] Analysis completed, project/branch/revision và source scope được xác minh.
- [ ] Test và coverage evidence thuộc đúng revision.
- [ ] Analysis coverage, test coverage và rule coverage được báo cáo riêng.
- [ ] New code, existing code và changed legacy code được đánh giá riêng.
- [ ] KPI có định nghĩa, mẫu số, nguồn dữ liệu, kỳ đo và owner.
- [ ] Finding được triage thành confirmed, false positive, not applicable, accepted risk hoặc needs investigation.
- [ ] Rule quan trọng được kiểm tra bằng positive/negative/boundary fixtures.
- [ ] Triage coverage, owner assignment, remediation và aging được đánh giá.
- [ ] CI latency, queue wait, failure và retry được đối chiếu với SLO.
- [ ] Chi phí runner, scanner, developer và support được ước lượng.
- [ ] Developer, reviewer, module owner và platform team đã được lấy phản hồi.
- [ ] Rủi ro kỹ thuật, quy trình và tổ chức được ghi nhận.
- [ ] Quyết định Go, Conditional go, Hold, Adjust hoặc Stop có lý do và bằng chứng.
- [ ] Điều kiện còn lại có owner, deadline và cách xác minh.
- [ ] Cohort tiếp theo có phạm vi, KPI, hỗ trợ và rollback plan.
- [ ] Policy, adapter, profile và baseline được version hóa.
- [ ] Decision record được phê duyệt và có ngày review tiếp theo.

Đánh giá sau pilot giúp nhóm quyết định dựa trên bằng chứng thay vì cảm giác rằng công cụ đã chạy ổn. Khi kiểm tra độ tin cậy của dữ liệu, chất lượng cảnh báo, khả năng xử lý backlog, tác động tới CI và mức sẵn sàng của đội ngũ, nhóm có thể mở rộng theo từng cohort với điều kiện rõ ràng. Với legacy code, thành công thường bắt đầu từ việc kiểm soát thay đổi mới, hiểu backlog hiện hữu và xây được quy trình cải tiến có thể duy trì lâu dài.
