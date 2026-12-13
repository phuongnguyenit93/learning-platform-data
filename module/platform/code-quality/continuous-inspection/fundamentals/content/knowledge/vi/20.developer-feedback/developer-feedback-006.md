# Phân biệt lỗi cần sửa ngay và thông tin để xem xét

Một công cụ continuous inspection có thể trả về nhiều loại kết quả: lỗi có khả năng làm chương trình chạy sai, lỗ hổng bảo mật, cảnh báo về cách viết mã, chỉ số chất lượng và gợi ý cải thiện. Không phải kết quả nào cũng cần chặn pull request (PR), và không phải cảnh báo nào cũng có cùng mức độ khẩn cấp.

Developer cần biết kết quả nào đòi hỏi hành động trước khi merge, kết quả nào cần xác minh thêm, và kết quả nào chỉ cung cấp thông tin để cân nhắc. Nếu mọi cảnh báo đều bị coi là lỗi nghiêm trọng, nhóm sẽ mất thời gian xử lý nhiễu và dần bỏ qua thông báo. Nếu mọi finding đều chỉ mang tính tham khảo, lỗi quan trọng có thể đi vào nhánh chính.

Trong continuous inspection, phản hồi có ích phải giúp người nhận hiểu vấn đề, mức độ ảnh hưởng, bằng chứng, hành động tiếp theo và điều kiện hoàn tất. Bài học này trình bày cách phân loại finding, phân biệt severity với priority, triage lỗi, xử lý false positive và accepted risk, thiết kế quality gate cũng như cải thiện phản hồi trong commit, PR và CI.

## 1. Hai nhóm kết quả: cần hành động và cần xem xét

Có thể bắt đầu bằng cách phân biệt hai nhóm lớn:

- **Actionable finding:** kết quả chỉ ra một vấn đề cụ thể cần được xử lý, xác minh hoặc có quyết định rõ ràng. Nó thường có vị trí, rule, bằng chứng và hành động tiếp theo.
- **Informational finding:** kết quả cung cấp tín hiệu, xu hướng hoặc khuyến nghị để developer hiểu và cân nhắc. Nó không nhất thiết yêu cầu sửa ngay hoặc chặn merge.

Đây là cách phân nhóm theo hành động. Nó không thay thế các loại issue do analyzer định nghĩa như bug, vulnerability hay code smell.

| Nhóm phản hồi | Ý nghĩa | Hành động thường gặp |
|---|---|---|
| Lỗi cần sửa | Có bằng chứng về hành vi sai hoặc vi phạm yêu cầu | Sửa và kiểm thử trước khi merge theo chính sách |
| Rủi ro bảo mật | Có khả năng gây khai thác hoặc lộ dữ liệu | Điều tra, khắc phục hoặc áp dụng quy trình chấp nhận rủi ro |
| Cần review | Có dấu hiệu rủi ro nhưng cần con người xác minh ngữ cảnh | Review luồng dữ liệu, quyền truy cập hoặc cách sử dụng API |
| Cảnh báo bảo trì | Mã có thể khó hiểu hoặc khó thay đổi | Đánh giá tác động, có thể đưa vào kế hoạch cải thiện |
| Thông tin đo lường | Báo cáo coverage, duplication, complexity hoặc xu hướng | Dùng làm dữ liệu để ra quyết định |
| Gợi ý | Đề xuất một cách viết hoặc tối ưu khác | Cân nhắc nếu có lợi ích rõ ràng |

Một finding có thể chuyển nhóm sau khi điều tra. Ví dụ, cảnh báo null access ban đầu có thể là bug thực sự, hoặc trở thành false positive nếu có kiểm soát null đáng tin cậy ở tầng trước. Một security hotspot có thể cần review trước khi kết luận có lỗ hổng hay không.

## 2. Phân loại theo bản chất của finding

Các công cụ thường dùng những nhóm finding khác nhau. Tên gọi và định nghĩa cụ thể tùy analyzer, vì vậy cần đọc rule description thay vì suy luận chỉ từ nhãn.

### 2.1. Bug hoặc correctness issue

Bug là vấn đề có thể làm chương trình hoạt động sai so với yêu cầu hoặc hợp đồng.

Ví dụ:
- Có thể dereference một giá trị null.
- Dùng sai toán tử ở điều kiện biên.
- Bỏ qua nhánh xử lý lỗi.
- Tính sai tiền hoặc trạng thái.
- Đọc/ghi dữ liệu không nhất quán.
- Tài nguyên không được đóng trong một đường thực thi.

Nếu bằng chứng cho thấy lỗi có thể xảy ra trong luồng thực tế và tác động đáng kể, đây thường là finding cần xử lý trước khi merge hoặc phát hành.

Tuy nhiên, không phải mọi bug finding đều có cùng mức độ khẩn cấp. Một lỗi trong mã chết không được gọi và một lỗi làm mất dữ liệu trong luồng thanh toán cần cách ưu tiên khác nhau. Cần xác minh khả năng xảy ra và phạm vi tác động.

### 2.2. Vulnerability

Vulnerability là điểm yếu có thể bị khai thác để ảnh hưởng đến tính bảo mật, chẳng hạn truy cập trái phép, thực thi mã, rò rỉ dữ liệu hoặc làm gián đoạn dịch vụ.

Ví dụ:
- SQL injection.
- Kiểm tra quyền không đầy đủ.
- Dùng secret theo cách không an toàn.
- Deserialization không an toàn.
- Path traversal.
- Mật khẩu hoặc token bị ghi vào log.

Finding bảo mật cần được xử lý theo chính sách security của tổ chức. Khi có bằng chứng khai thác được hoặc ảnh hưởng nghiêm trọng, cần ưu tiên cao và có thể chặn merge. Nếu chưa rõ, phải điều tra với owner bảo mật; không hạ thành thông tin chỉ vì chưa tái hiện được ngay.

### 2.3. Security hotspot hoặc điểm cần review bảo mật

Một số analyzer phân biệt vulnerability với security hotspot. Hotspot là vị trí cần con người xem xét để xác định cách dùng có an toàn hay không.

Ví dụ, gọi API tạo truy vấn động có thể hợp lệ nếu đầu vào được giới hạn và xử lý đúng, nhưng cũng có thể dẫn đến injection. Analyzer có thể đánh dấu vị trí để review thay vì kết luận chắc chắn có lỗ hổng.

Kết quả review nên được ghi rõ:
- Safe: có bằng chứng cho thấy cách dùng đáp ứng kiểm soát.
- Vulnerable: cần remediation.
- Needs investigation: chưa đủ thông tin để kết luận.

Tên trạng thái có thể khác theo công cụ. Không nên tự động coi hotspot là vulnerability đã xác nhận, nhưng cũng không được bỏ qua việc review.

### 2.4. Code smell hoặc maintainability finding

Code smell chỉ ra cấu trúc có thể làm mã khó hiểu, khó kiểm thử hoặc khó thay đổi. Ví dụ:
- Method quá dài hoặc có nhiều nhánh.
- Class có quá nhiều trách nhiệm.
- Logic bị lặp lại.
- Dependency giữa các module quá chặt.
- API hoặc thư viện sắp lỗi thời.
- Cấu trúc điều kiện khó đọc.

Code smell thường không chứng minh chương trình đang chạy sai. Nó có thể tạo chi phí bảo trì hoặc tăng khả năng phát sinh lỗi về sau. Nhóm nên ưu tiên theo tần suất thay đổi, tác động, lịch sử lỗi và chi phí xử lý.

### 2.5. Metric và thông tin đo lường

Coverage, duplication, complexity, số dòng mã hoặc xu hướng finding là các chỉ số mô tả trạng thái codebase.

Một metric không tự động là lỗi. Ví dụ:
- Coverage giảm có thể chỉ ra test chưa theo kịp thay đổi.
- Duplication tăng có thể cho thấy logic được sao chép.
- Complexity tăng có thể khiến test và review khó hơn.
- LOC tăng có thể phản ánh tính năng mới, không nhất thiết là vấn đề.

Metric cần được diễn giải theo phạm vi và bối cảnh. Không nên tạo một finding nghiêm trọng chỉ vì một con số thay đổi mà chưa có tác động hoặc ngưỡng chính sách rõ ràng.

### 2.6. Thông tin, gợi ý và cảnh báo tương thích

Một số kết quả chỉ thông báo:
- API sẽ bị deprecated trong phiên bản tương lai.
- Có phiên bản dependency mới.
- Một cách viết khác có thể dễ đọc hơn.
- Một cấu hình chưa tối ưu.
- Một test hoặc source set chưa được bao phủ bởi báo cáo.

Những thông tin này hữu ích cho kế hoạch kỹ thuật, nhưng thường không cần chặn PR nếu chưa tạo rủi ro hiện tại hoặc vi phạm chính sách bắt buộc.

## 3. Severity, priority và confidence là ba khái niệm khác nhau

Một lỗi nghiêm trọng về bản chất chưa chắc có xác suất xảy ra cao trong mọi môi trường. Một finding có severity trung bình có thể cần xử lý sớm nếu nằm trong luồng được sử dụng liên tục. Cần phân biệt ba chiều đánh giá.

- **Severity:** mức độ hậu quả nếu vấn đề xảy ra.
- **Priority:** mức độ cần xử lý trước trong bối cảnh hiện tại.
- **Confidence:** mức độ chắc chắn rằng finding đúng và mô tả đúng vấn đề.

| Thuộc tính | Câu hỏi | Ví dụ |
|---|---|---|
| Severity | Nếu xảy ra, hậu quả nghiêm trọng đến đâu? | Lộ dữ liệu nhạy cảm có severity cao |
| Priority | Khi nào và có cần xử lý ngay không? | Finding trong endpoint công khai có thể được ưu tiên cao |
| Confidence | Bằng chứng có đủ chắc chắn không? | Analyzer xác định rõ source-to-sink có confidence cao |

Không nên lấy severity của analyzer làm priority tự động. Priority cần xem thêm:
- Khả năng khai thác hoặc xảy ra.
- Exposure của endpoint hoặc thành phần.
- Giá trị và độ nhạy của dữ liệu.
- Số người dùng hoặc dịch vụ bị ảnh hưởng.
- Có workaround an toàn không.
- Chi phí và thời gian khắc phục.
- Yêu cầu pháp lý hoặc chính sách nội bộ.
- Vị trí của finding trong mã mới hay mã cũ.

### 3.1. Ma trận minh họa

| Severity | Confidence | Cách xử lý thường cân nhắc |
|---|---|---|
| Cao | Cao | Xử lý khẩn cấp, thường chặn merge/release |
| Cao | Thấp/trung bình | Điều tra ngay, giữ trạng thái cần review; không bỏ qua chỉ vì chưa chắc |
| Trung bình | Cao | Ưu tiên theo exposure và tần suất thay đổi |
| Thấp | Cao | Lập kế hoạch hoặc sửa khi chạm vào vùng mã |
| Thấp | Thấp | Xác minh, điều chỉnh rule hoặc ghi nhận thông tin |

Đây là khung thảo luận, không phải chính sách severity chuẩn cho mọi tổ chức. Vulnerability, privacy, safety và tuân thủ có thể cần quy trình riêng.

## 4. Xác định finding có actionable hay không

Một finding actionable cần cung cấp đủ thông tin để developer hiểu và thực hiện bước tiếp theo.

Các yếu tố nên có:
1. **Vị trí:** file, dòng, method, class hoặc module.
2. **Rule:** tên và mô tả điều kiện bị vi phạm.
3. **Bằng chứng:** đoạn mã, đường dữ liệu, nhánh hoặc điều kiện liên quan.
4. **Tác động:** hành vi sai hoặc rủi ro có thể xảy ra.
5. **Hướng xử lý:** gợi ý sửa hoặc câu hỏi cần xác minh.
6. **Mức độ:** severity, priority hoặc trạng thái review.
7. **Liên kết:** tài liệu rule, issue hoặc report đầy đủ.

Ví dụ thông báo yếu:

~~~text
Code quality issue found.
~~~

Thông báo tốt hơn:

~~~text
Possible null dereference in OrderService.submit().
The customer returned by customerRepository.findById() may be null
when the identifier is unknown. Add an explicit not-found path or
use an API that returns an optional result. Add a test for an unknown ID.
~~~

Thông báo thứ hai cho biết vị trí, điều kiện, tác động và hành động cần xem xét. Developer có thể kiểm tra trực tiếp mà không phải tìm hiểu toàn bộ rule từ đầu.

### 4.1. Khi finding chưa đủ bằng chứng

Nếu analyzer chỉ đưa ra tín hiệu chung, hãy thể hiện trạng thái cần review thay vì trình bày như lỗi đã xác nhận.

Ví dụ:
- “Review whether this endpoint checks tenant ownership before returning the record.”
- “This method has several nested decisions; review whether the branches represent separate business rules.”
- “Coverage decreased in this package. Check whether new error paths need tests.”

Thông điệp nên phân biệt điều công cụ biết với điều developer cần xác minh.

## 5. Quy trình triage: từ finding đến hành động

Triage là quá trình phân loại và quyết định bước tiếp theo. Nó giúp developer không xử lý tất cả finding theo cùng một cách.

### 5.1. Các bước triage

1. **Đọc finding:** hiểu rule, vị trí và điều kiện.
2. **Xác minh ngữ cảnh:** xem caller, dữ liệu đầu vào, quyền, dependency và test.
3. **Đánh giá tính đúng:** finding là vấn đề thật, false positive hay chưa rõ?
4. **Đánh giá tác động:** hậu quả, exposure, tần suất và phạm vi.
5. **Xác định hành động:** sửa ngay, review, lập debt item, chấp nhận có thời hạn hoặc đóng false positive.
6. **Gán owner:** developer, reviewer, security owner hoặc maintainer phù hợp.
7. **Xác minh kết quả:** test, phân tích lại và cập nhật trạng thái.

### 5.2. Ma trận quyết định

| Kết luận sau triage | Hành động | Quality gate |
|---|---|---|
| Lỗi thật, tác động nghiêm trọng | Sửa và xác minh trước merge | Thường block |
| Rủi ro bảo mật chưa rõ | Chuyển review chuyên môn, không tự bỏ qua | Theo policy security |
| Lỗi thật nhưng tác động thấp | Tạo task và ưu tiên theo kế hoạch | Có thể non-blocking |
| Code smell không ảnh hưởng trực tiếp | Cân nhắc refactor hoặc theo dõi | Thường advisory |
| False positive có bằng chứng | Ghi lý do và đóng theo quy trình | Không block sau khi được xác minh |
| Accepted risk | Ghi owner, mitigation và ngày review | Theo quyết định phê duyệt |
| Chưa đủ thông tin | Giữ trạng thái cần điều tra | Không tự động Passed nếu là required check |

### 5.3. Ví dụ luồng triage

~~~mermaid
flowchart TD
    A[Nhận finding] --> B[Đọc rule và ngữ cảnh]
    B --> C{Finding có đáng tin?}
    C -- Không --> D[Thu thập bằng chứng false positive]
    C -- Chưa rõ --> E[Chuyển review hoặc điều tra]
    C -- Có --> F[Đánh giá severity và exposure]
    F --> G{Có rủi ro cần chặn?}
    G -- Có --> H[Sửa và kiểm thử]
    G -- Không --> I[Đưa vào kế hoạch hoặc advisory]
    H --> J[Chạy lại analyzer và test]
    J --> K[Review kết quả và đóng finding]
    D --> L[Ghi lý do và trạng thái]
    E --> M[Giữ trạng thái cần xác minh]
~~~

## 6. Lỗi cần sửa ngay: xác định điều kiện chặn

Không phải mọi lỗi đều phải chặn mọi PR. Tuy nhiên, một số nhóm vấn đề cần xử lý trước khi merge vì có thể gây hậu quả lớn hoặc vi phạm chính sách.

Ví dụ điều kiện có thể chặn:
- Test bắt buộc thất bại.
- Compilation hoặc type checking thất bại.
- Vulnerability nghiêm trọng có khả năng khai thác trong luồng được triển khai.
- Lỗi phân quyền có thể cho phép truy cập dữ liệu ngoài phạm vi.
- Finding mới vi phạm rule bắt buộc của quality gate.
- Secret mới bị commit vào repository.
- Coverage mã mới dưới ngưỡng đã thống nhất đối với module quan trọng.
- Dependency bị cấm theo chính sách bảo mật hoặc license.

Các điều kiện này cần được định nghĩa theo loại hệ thống và rủi ro. Không nên chặn mọi warning style hoặc mọi code smell, vì điều đó có thể làm pipeline mất tính hữu ích.

### 6.1. Lỗi test và lỗi analyzer khác nhau

Một test fail là bằng chứng test không đạt; cần xem assertion và stack trace. Một analyzer finding là kết quả kiểm tra rule; nó có thể là vấn đề thật hoặc false positive. Một tool error có nghĩa analyzer không thể hoàn tất; nó không chứng minh mã tốt hay xấu.

CI nên phân biệt:
- Test failure.
- Quality violation.
- Security review required.
- Analyzer/infrastructure error.
- Missing report.
- Passed.

Không được chuyển lỗi công cụ hoặc thiếu dữ liệu thành Passed. Nếu kiểm tra bắt buộc không chạy được, trạng thái phải thể hiện chưa có kết luận.

### 6.2. Sửa ngay không đồng nghĩa sửa vội

Với lỗi nghiêm trọng, cần ưu tiên nhanh nhưng vẫn phải:
- Xác định nguyên nhân.
- Viết test tái hiện hoặc kiểm tra tương đương.
- Sửa đúng hợp đồng.
- Review thay đổi.
- Chạy các test và scan liên quan.
- Xác minh không tạo hồi quy.

Một bản sửa nhanh không có test hoặc review có thể tạo lỗi thứ hai trong lúc khắc phục lỗi đầu tiên.

## 7. Thông tin để xem xét: không biến advisory thành việc bắt buộc

Một số phản hồi có giá trị khi cung cấp xu hướng và gợi ý, dù không yêu cầu sửa ngay.

Ví dụ:
- Complexity tăng nhẹ trong một hàm ít thay đổi.
- Duplication ở hai đoạn có thể thuộc hai chính sách khác nhau.
- Coverage giảm ở một package nhưng nhánh mới chưa thuộc luồng quan trọng.
- Dependency có bản mới nhưng phiên bản hiện tại vẫn được hỗ trợ.
- API bị deprecated nhưng chưa có deadline loại bỏ.
- Có thể thay một cấu trúc điều kiện bằng cách viết dễ đọc hơn.

Developer có thể:
- Chấp nhận và ghi nhận.
- Điều tra thêm.
- Tạo debt item.
- Sửa khi đang thay đổi vùng mã.
- Đề xuất điều chỉnh rule nếu finding không phù hợp.
- Theo dõi metric trong các lần phân tích tiếp theo.

Thông tin advisory nên có hướng dẫn rõ để tránh tạo backlog tự động cho mọi tín hiệu.

### 7.1. Advisory vẫn cần ngữ cảnh

Một gợi ý không nên chỉ nói “complexity high”. Nó nên nêu:
- Metric và phạm vi đo.
- Giá trị hiện tại và ngưỡng tham chiếu.
- Xu hướng so với baseline.
- Method/class/module liên quan.
- Lý do cần review.
- Gợi ý câu hỏi hoặc bước tiếp theo.

Ví dụ:

~~~text
Cognitive complexity increased from 8 to 14 in OrderPolicy.evaluate().
Review whether the new branches represent independent business rules.
This is advisory and does not block the PR under the current profile.
~~~

Thông báo như vậy giúp developer hiểu mức độ và mục đích mà không tạo cảm giác đây là lỗi runtime đã xác nhận.

## 8. Ví dụ phân loại các finding thường gặp

| Finding | Phân loại ban đầu | Hành động phù hợp |
|---|---|---|
| Null dereference có thể xảy ra trong endpoint đang dùng | Bug candidate | Xác minh đường dữ liệu, test và sửa nếu có thể xảy ra |
| SQL injection trên dữ liệu đầu vào không tin cậy | Security vulnerability candidate | Điều tra ngay, ưu tiên cao, sửa truy vấn an toàn |
| Security hotspot ở lời gọi API nhạy cảm | Needs security review | Xác minh source, sink và kiểm soát |
| Method complexity vượt ngưỡng | Maintainability/code smell | Review cấu trúc, test và tần suất thay đổi |
| Duplication trong hai module | Maintainability signal | Kiểm tra cùng ý nghĩa và lý do thay đổi |
| Coverage giảm ở mã mới | Measurement/policy finding | Xem report, test quan trọng và ngưỡng |
| Dependency có phiên bản mới | Informational | Kiểm tra security, compatibility và lịch nâng cấp |
| API deprecated với thời hạn loại bỏ gần | Compatibility risk | Lập kế hoạch migration theo deadline |
| Biến không dùng trong mã sinh tự động | Có thể là noise | Xác minh scope và cấu hình analyzer |
| Build scan không kết nối được service | Tool/infrastructure error | Sửa pipeline hoặc chạy lại; không coi là quality pass |

Phân loại ban đầu có thể thay đổi sau khi đọc ngữ cảnh. Bảng này không thay thế quy trình triage hoặc policy của tổ chức.

## 9. False positive, accepted risk và suppression

Ba quyết định này thường bị nhầm lẫn, dẫn đến dữ liệu chất lượng không đáng tin.

### 9.1. False positive

False positive là finding không phản ánh vấn đề thật trong ngữ cảnh được phân tích.

Ví dụ, analyzer cảnh báo một giá trị có thể null nhưng không theo dõi được annotation hoặc contract bảo đảm giá trị luôn tồn tại. Developer cần đưa ra bằng chứng như:
- API contract.
- Validation ở tầng trước.
- Type invariant.
- Test chứng minh điều kiện.
- Tài liệu framework hoặc wrapper.

Không nên đánh dấu false positive chỉ vì chưa biết cách sửa hoặc không muốn làm gate đỏ.

### 9.2. Accepted risk

Accepted risk là vấn đề có thật nhưng nhóm quyết định tiếp tục chịu rủi ro trong phạm vi nhất định. Quyết định cần:
- Mô tả rủi ro.
- Ghi tác động và lý do chưa sửa.
- Có owner và người phê duyệt.
- Có mitigation nếu phù hợp.
- Có thời hạn hoặc điều kiện review lại.
- Được kiểm tra khi code path hoặc bối cảnh thay đổi.

Accepted risk không có nghĩa finding đã được sửa.

### 9.3. Suppression

Suppression làm analyzer không báo finding ở một phạm vi. Chỉ dùng khi chính sách cho phép và lý do đủ rõ.

Một suppression nên:
- Giới hạn ở vị trí nhỏ nhất.
- Tham chiếu finding hoặc rule.
- Ghi lý do cụ thể.
- Có owner hoặc reviewer.
- Có thời điểm review lại nếu vấn đề có thật.
- Không che những finding khác cùng rule ở vị trí khác.

Tắt rule toàn dự án để loại bỏ một cảnh báo riêng lẻ làm giảm khả năng phát hiện ở mọi nơi.

## 10. Thiết kế phản hồi để developer hiểu và hành động

Một feedback loop tốt cần trả lời nhanh và chính xác các câu hỏi: vấn đề ở đâu, vì sao quan trọng, cần làm gì và làm sao xác minh.

### 10.1. Phản hồi tại đúng nơi làm việc

Có thể cung cấp feedback qua:
- IDE hoặc pre-commit: lỗi dễ phát hiện và sửa nhanh.
- Commit status: kết quả kiểm tra revision cụ thể.
- PR inline comment: finding gắn với dòng mã.
- PR summary: tổng hợp test, coverage, quality gate và finding.
- CI log/artifact: bằng chứng chi tiết để điều tra.
- Dashboard: xu hướng và nợ kỹ thuật dài hạn.

Không phải mọi finding đều cần tạo comment riêng. Một PR có hàng trăm advisory comments sẽ khó review. Có thể gom finding theo rule, file hoặc nhóm tác động và hiển thị phần quan trọng trước.

### 10.2. Nội dung phản hồi tốt

Một thông báo hữu ích thường có:

- Tiêu đề ngắn mô tả vấn đề.
- Vị trí chính xác.
- Rule và lý do phát hiện.
- Điều kiện hoặc bằng chứng.
- Tác động nếu không xử lý.
- Hướng dẫn sửa hoặc câu hỏi cần review.
- Trạng thái block/advisory.
- Liên kết đến tài liệu hoặc report.

Tránh:
- Chỉ hiển thị mã rule khó hiểu.
- Dùng câu chung chung như “bad code”.
- Khẳng định lỗi chắc chắn khi analyzer chỉ phát hiện khả năng.
- Đưa ra gợi ý sửa không phù hợp với framework.
- Lặp cùng finding ở inline comment, summary và log mà không có phân cấp.

### 10.3. Phản hồi không mang tính đổ lỗi

Thông báo nên mô tả hành vi và rủi ro của mã, không đánh giá người viết.

Nên dùng:
- “Nhánh này có thể trả về null khi bản ghi không tồn tại.”
- “Request cần kiểm tra tenant ownership trước khi trả dữ liệu.”
- “Coverage của nhánh xử lý lỗi mới chưa có trong report.”

Tránh:
- “Bạn viết code sai.”
- “Developer không biết kiểm thử.”
- “Đây là code tệ.”

Mục tiêu là giúp người viết sửa nhanh và hiểu lý do, không làm giảm chất lượng trao đổi trong review.

## 11. Quality gate: điều gì block và điều gì chỉ cảnh báo?

Quality gate biến một số điều kiện thành chính sách cho phép hoặc từ chối bước tiếp theo. Gate cần được thiết kế sao cho mức chặn tương xứng với rủi ro.

### 11.1. Blocking condition

Một điều kiện nên block khi:
- Rủi ro nghiêm trọng và đã đủ bằng chứng.
- Vi phạm yêu cầu bắt buộc của tổ chức.
- Test hoặc build không đạt.
- Mã mới tạo finding không được phép.
- Required review chưa hoàn tất.
- Báo cáo bắt buộc bị thiếu hoặc chưa có kết luận.

### 11.2. Advisory condition

Một điều kiện có thể chỉ cảnh báo khi:
- Đây là khuyến nghị bảo trì.
- Metric thay đổi nhưng chưa có ngưỡng bắt buộc.
- Finding có confidence thấp và cần review.
- Nợ cũ ngoài phạm vi PR đang được theo dõi.
- Dependency update chưa đến hạn và chưa có rủi ro đã xác nhận.

### 11.3. Bảng chính sách minh họa

| Điều kiện | Phản hồi | Chặn merge? |
|---|---|---|
| Unit test bắt buộc fail | Failed | Có |
| Build/compile fail | Failed | Có |
| Vulnerability nghiêm trọng được xác nhận | Blocker/security review | Theo policy, thường có |
| Security hotspot chưa review | Review required | Có thể có |
| New-code coverage dưới ngưỡng bắt buộc | Failed | Có nếu policy áp dụng |
| Method complexity tăng nhưng chưa vượt gate | Advisory | Không |
| Duplication tăng nhẹ ở mã mới | Advisory | Không, trừ khi policy quy định |
| Finding false positive đã được duyệt | Suppressed/accepted disposition | Không |
| Analyzer service lỗi | Error/incomplete | Không được coi là Passed |
| Report coverage thiếu | Missing evidence | Theo policy, thường chưa thể pass |

### 11.4. Gate phải giải thích được

Khi gate thất bại, developer cần biết chính xác:
- Điều kiện nào không đạt.
- Giá trị thực tế và ngưỡng.
- Phạm vi mã được đo.
- Finding liên quan.
- Cách khắc phục hoặc người cần review.

Một dấu đỏ đơn lẻ không giúp developer hành động. Gate nên dẫn tới report có thể điều tra.

## 12. Phản hồi nhanh nhưng không tạo nhiễu

Feedback quá chậm khiến developer phải quay lại ngữ cảnh cũ. Feedback quá nhiều hoặc sai khiến họ mất niềm tin.

Có thể cải thiện bằng cách:
- Chạy kiểm tra nhanh trước, kiểm tra sâu sau.
- Hiển thị finding mới nổi bật hơn finding lịch sử.
- Gộp thông báo trùng lặp.
- Chỉ tạo inline comment cho finding gắn với dòng mã và có thể hành động.
- Dùng summary cho metric và advisory.
- Lưu report đầy đủ để người cần điều tra mở rộng.
- Cho phép phản hồi false positive có quy trình.
- Theo dõi finding bị bỏ qua hoặc suppress quá lâu.

### 12.1. Ưu tiên theo thời điểm

| Thời điểm | Phản hồi phù hợp |
|---|---|
| Khi viết code | Lint, type error, rule dễ sửa ngay |
| Khi commit | Unit test và phân tích nhanh |
| Khi mở/cập nhật PR | Finding mới, coverage, duplication, complexity và quality gate |
| Trước merge | Required checks, integration test và merge result |
| Theo lịch | Full scan, dependency review và xu hướng debt |

Một số lỗi bảo mật hoặc test quan trọng cần chạy ngay trong PR dù thời gian lâu hơn. Phân tầng không được làm mất kiểm tra bắt buộc.

## 13. Đo chất lượng của chính hệ thống feedback

Không chỉ đo số finding; nhóm cần biết phản hồi có giúp developer xử lý vấn đề hiệu quả hay không.

Có thể theo dõi:

- **Actionability:** tỷ lệ finding có hướng xử lý rõ.
- **Precision:** tỷ lệ finding được xác minh là vấn đề thật trong mẫu đã review.
- **False-positive rate:** tỷ lệ finding bị xác nhận là false positive.
- **Time to feedback:** thời gian từ commit/push đến khi developer nhận kết quả.
- **Time to resolution:** thời gian từ lúc finding được xác nhận đến lúc có remediation.
- **Reopen/recurrence rate:** tỷ lệ vấn đề xuất hiện lại sau khi đóng.
- **Suppression age:** tuổi của ngoại lệ đang tồn tại.
- **Gate failure distribution:** finding hoặc điều kiện nào thường làm gate thất bại.
- **Developer response:** tỷ lệ finding được sửa, review, chấp nhận hoặc bỏ qua.

Các chỉ số cần có mẫu số và phạm vi rõ. Ví dụ precision chỉ có ý nghĩa khi nhóm định nghĩa mẫu finding được review và cách phân loại. Không nên dùng số lượng finding được đóng để đánh giá năng suất cá nhân.

### 13.1. Tìm nguyên nhân của feedback kém

Nếu false positive tăng:
- Kiểm tra rule và analyzer version.
- Xem framework hoặc wrapper nội bộ.
- Điều chỉnh model hoặc scope.
- Cải thiện tài liệu rule.
- Thêm review trước khi block.

Nếu developer thường bỏ qua advisory:
- Xem thông báo có đủ ngữ cảnh không.
- Xác định advisory có thực sự liên quan.
- Giảm trùng lặp.
- Gắn finding với tác động và hướng xử lý.
- Chỉ hiển thị nội dung cần hành động trong PR.

Nếu feedback chậm:
- Xem task nào chiếm thời gian.
- Cache dependency và build output đúng cách.
- Chia fast checks và deep checks.
- Chạy song song khi an toàn.
- Không bỏ kiểm tra bắt buộc chỉ để làm pipeline xanh nhanh hơn.

## 14. Ví dụ xuyên suốt: một PR có nhiều loại phản hồi

Giả sử PR thêm endpoint xem lịch sử đơn hàng. Analyzer và CI trả về:

1. Unit test cho service pass.
2. Có finding về khả năng truy cập dữ liệu khác tenant.
3. Method mới có cognitive complexity tăng.
4. Coverage của nhánh xử lý không tìm thấy đơn hàng còn thấp.
5. Dependency có phiên bản mới nhưng phiên bản hiện tại vẫn được hỗ trợ.

Không nên xử lý cả năm kết quả như một nhóm đồng nhất.

| Kết quả | Phân loại | Hành động |
|---|---|---|
| Unit test pass | Bằng chứng đạt | Giữ report |
| Tenant ownership chưa được kiểm tra | Security/correctness issue | Điều tra và sửa trước merge nếu rủi ro được xác nhận |
| Complexity tăng | Advisory maintainability | Review nhánh, cân nhắc tách trách nhiệm |
| Coverage thiếu ở not-found path | Test gap | Bổ sung test nếu nhánh thuộc hợp đồng quan trọng |
| Có dependency version mới | Informational | Đưa vào lịch dependency review nếu phù hợp |

### 14.1. Xử lý finding quyền truy cập

Developer kiểm tra endpoint và phát hiện truy vấn chỉ lọc theo order ID, không lọc tenant. Test hiện tại dùng user thuộc cùng tenant nên không phát hiện.

Remediation:
- Bổ sung kiểm tra ownership ở tầng phù hợp.
- Thêm test cho user khác tenant.
- Xác minh không trả dữ liệu khi bị từ chối.
- Chạy lại security analysis.
- Review contract và log để không lộ dữ liệu nhạy cảm.

Đây là finding cần hành động vì có thể ảnh hưởng quyền truy cập.

### 14.2. Xử lý complexity advisory

Developer xem các nhánh và thấy phần phân loại trạng thái có thể được tách thành policy nhỏ. Tuy nhiên, PR hiện tại chỉ thêm một nhánh có tên rõ và test đầy đủ.

Reviewer có thể chấp nhận thay đổi hiện tại và tạo debt item nếu cấu trúc dự kiến tiếp tục mở rộng. Không nhất thiết block PR chỉ vì metric tăng nhẹ nếu chưa vi phạm gate và không làm giảm khả năng hiểu.

### 14.3. Xử lý coverage gap

Nhánh not-found là hành vi API cần bảo vệ. Developer thêm test xác minh status code, response body và không ghi dữ liệu. Coverage tăng nhưng giá trị chính là test bảo vệ hợp đồng.

### 14.4. Xử lý dependency advisory

Nhóm kiểm tra release note, security status và compatibility. Nếu không có rủi ro khẩn cấp, ghi nhận vào dependency review thay vì nâng cấp ngoài phạm vi PR.

Ví dụ cho thấy một PR có thể có cả lỗi cần sửa, thông tin cần xem xét và bằng chứng đạt. Phản hồi phải giúp developer ưu tiên đúng.

## 15. Các lỗi thường gặp khi phân loại phản hồi

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Coi mọi warning là blocker | Pipeline quá nhiễu, developer bỏ qua | Phân loại theo bản chất và policy |
| Coi mọi code smell là lỗi runtime | Tạo áp lực sửa không cần thiết | Diễn giải là maintainability finding |
| Coi security hotspot là vulnerability đã xác nhận | Đánh giá sai rủi ro | Yêu cầu review theo luồng dữ liệu |
| Coi severity là priority | Bỏ qua exposure và tần suất | Đánh giá context và impact |
| Coi confidence thấp là false positive | Bỏ qua rủi ro chưa rõ | Giữ trạng thái cần điều tra |
| Coi finding biến mất là fixed | Có thể do rule/scope đổi | Xác minh đúng commit và report |
| Tắt rule để PR xanh | Mất khả năng phát hiện | Sửa nguyên nhân hoặc exception hẹp |
| Đưa mọi advisory thành inline comment | PR khó đọc | Gom nhóm và dùng summary |
| Không có hướng xử lý | Developer không biết phải làm gì | Bổ sung evidence và next step |
| Dùng số finding đóng làm KPI cá nhân | Khuyến khích xử lý hình thức | Đo chất lượng và kết quả ở cấp nhóm |

## 16. Checklist đọc và xử lý phản hồi

- [ ] Xác định finding là bug, vulnerability, hotspot, code smell, metric hay thông tin.
- [ ] Đọc rule description và điều kiện phát hiện.
- [ ] Kiểm tra file, symbol, commit và phạm vi.
- [ ] Phân biệt severity, priority và confidence.
- [ ] Xác minh finding có xảy ra trong luồng thực tế không.
- [ ] Đánh giá tác động đến người dùng, dữ liệu, bảo mật và vận hành.
- [ ] Quyết định sửa ngay, review, advisory, false positive hoặc accepted risk.
- [ ] Finding cần sửa có test hoặc bằng chứng xác minh phù hợp.
- [ ] Security hotspot được review bởi vai trò có trách nhiệm.
- [ ] False positive có lý do và bằng chứng.
- [ ] Accepted risk có owner, mitigation và ngày xem xét.
- [ ] Suppression có phạm vi hẹp và được review.
- [ ] Quality gate phân biệt violation, tool error và missing evidence.
- [ ] Advisory có ngữ cảnh, tác động và bước tiếp theo.
- [ ] Feedback gắn với đúng commit và report.
- [ ] Finding mới được phân biệt với nợ cũ.
- [ ] Kết quả remediation được xác minh bằng lần phân tích mới.
- [ ] Nhóm theo dõi false positive, thời gian feedback và finding tái xuất hiện.

Phân biệt lỗi cần sửa ngay và thông tin để xem xét giúp developer dành công sức cho vấn đề có tác động thực sự. Bug, vulnerability và vi phạm chính sách có thể cần chặn merge; security hotspot cần review; code smell và metric thường là tín hiệu để cân nhắc; false positive và accepted risk phải được ghi nhận đúng bản chất. Khi phản hồi nêu rõ vị trí, bằng chứng, mức độ, hành động tiếp theo và trạng thái quality gate, continuous inspection trở thành công cụ hỗ trợ quyết định và cải thiện chất lượng, thay vì một luồng cảnh báo khó sử dụng.

