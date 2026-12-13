# Phân biệt cảnh báo tham khảo và điều kiện chặn tích hợp

Một công cụ phân tích có thể tìm thấy nhiều vấn đề trong một pull request (PR), nhưng không phải vấn đề nào cũng cần chặn việc merge. Một hàm hơi dài có thể là lời nhắc để reviewer xem lại thiết kế. Một lỗ hổng nghiêm trọng có thể cho phép truy cập trái phép cần được xử lý trước khi tích hợp. Nếu chặn mọi cảnh báo, pipeline sẽ tạo nhiều ma sát và nhóm dễ tìm cách bỏ qua. Nếu chỉ hiển thị mọi thứ dưới dạng tham khảo, những rủi ro quan trọng có thể đi vào nhánh chính.

Quality gate giúp chuyển chính sách chất lượng thành điều kiện đạt hoặc không đạt có thể kiểm tra tự động. Muốn gate có ích, nhóm cần phân biệt phát hiện (finding), mức độ nghiêm trọng (severity), độ tin cậy (confidence), cảnh báo tham khảo (advisory) và điều kiện chặn (blocking). Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, hướng dẫn thiết kế các mức phản hồi cho commit, PR và CI dựa trên rủi ro, bằng chứng và khả năng xử lý.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt finding, severity, confidence, advisory warning và blocking condition.
- Giải thích vai trò của quality profile, quality gate, CI status và branch protection.
- Chọn điều kiện chặn dựa trên tác động, độ tin cậy, phạm vi và khả năng khắc phục.
- Đưa coverage, duplication, complexity và issue vào gate theo cách phù hợp.
- Thiết kế gate tập trung vào mã mới và giữ cách xác định baseline nhất quán.
- Xử lý cảnh báo tham khảo, gate thất bại, lỗi phân tích và ngoại lệ có kiểm soát.
- Theo dõi hiệu quả của gate để giảm rủi ro mà không tạo ra quá nhiều cảnh báo vô ích.

## 2. Phân biệt các khái niệm

Các khái niệm sau liên quan với nhau nhưng trả lời những câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Rule** | Mẫu vấn đề nào cần được phát hiện? | Phát hiện truy vấn SQL nối chuỗi với dữ liệu không tin cậy. |
| **Finding / issue** | Công cụ đã phát hiện điều gì ở đâu? | Một vị trí trong `CustomerRepository` có nguy cơ SQL injection. |
| **Severity** | Nếu phát hiện đúng, mức độ nghiêm trọng kỹ thuật là bao nhiêu? | Critical, high, medium hoặc low theo thang của công cụ. |
| **Confidence** | Công cụ có chắc điều kiện rule thực sự xảy ra không? | Finding có confidence cao hoặc cần xác minh thêm. |
| **Advisory warning** | Người phát triển/reviewer nên chú ý điều gì? | Hàm có complexity cao cần được xem xét. |
| **Blocking condition** | Điều kiện nào làm kiểm tra không đạt và ngăn merge theo chính sách? | Có vulnerability nghiêm trọng mới đã được xác minh. |
| **Quality gate** | Tập điều kiện pass/fail được đánh giá trên kết quả phân tích là gì? | Coverage mã mới đạt ngưỡng, không có issue mới thuộc nhóm bị cấm. |
| **CI status / branch protection** | Kết quả kiểm tra có được hệ thống repository dùng để cho phép merge không? | Check bắt buộc phải pass trước khi merge. |

Một rule có thể tạo ra finding với severity cao, nhưng nếu confidence thấp thì nhóm có thể cần review trước khi quyết định chặn. Ngược lại, một điều kiện như test bắt buộc thất bại có thể chặn merge dù không phải finding từ static analysis. Quality gate là chính sách đánh giá; CI và branch protection là cơ chế thực thi chính sách đó trong quy trình tích hợp.

## 3. Advisory warning là gì?

Advisory warning là phản hồi để người viết hoặc reviewer xem xét. Nó không tự làm CI thất bại và không ngăn merge theo cấu hình hiện tại. Cảnh báo vẫn có giá trị: nó có thể giúp phát hiện xu hướng, cải thiện khả năng bảo trì hoặc nhắc nhóm kiểm tra một quyết định thiết kế.

Advisory thường phù hợp khi:

- Vấn đề phụ thuộc nhiều vào ngữ cảnh và cần con người đánh giá.
- Tác động thấp hoặc chưa đủ bằng chứng để kết luận.
- Rule còn mới, chưa được kiểm chứng đủ trên repository.
- Vi phạm là nợ kỹ thuật cũ và nhóm đang xử lý theo kế hoạch.
- Chỉ số có tính định hướng, chẳng hạn complexity tăng nhẹ hoặc duplication ở một đoạn nhỏ.
- Nhóm muốn quan sát trước khi đưa điều kiện vào quality gate.

Ví dụ: một hàm mới có cognitive complexity cao hơn ngưỡng khuyến nghị. Công cụ hiển thị cảnh báo và đường dẫn đến hàm. Reviewer xem xét số nhánh, trách nhiệm và khả năng kiểm thử. Nếu hàm vẫn rõ ràng và có lý do hợp lý, nhóm có thể giữ nguyên. Nếu logic khó hiểu, người viết refactor hoặc bổ sung test. Cảnh báo giúp tạo cuộc trao đổi; nó không nhất thiết phải chặn merge.

Advisory không có nghĩa là bỏ qua. Cảnh báo cần có nội dung dễ hiểu, vị trí cụ thể và gợi ý hành động. Nếu một advisory lặp lại qua nhiều PR mà không ai xem xét, nhóm nên kiểm tra lại owner, mức ưu tiên và cách hiển thị.

## 4. Blocking condition là gì?

Blocking condition là điều kiện bắt buộc phải đạt trước khi tích hợp. Khi điều kiện không đạt, quality gate trả kết quả fail; CI đánh dấu check tương ứng thất bại và branch protection có thể ngăn merge.

Điều kiện chặn phù hợp khi:

- Rủi ro có tác động cao đến bảo mật, dữ liệu, tính đúng đắn hoặc khả năng vận hành.
- Rule hoặc phép đo đủ tin cậy và có thể giải thích.
- Phạm vi bị ảnh hưởng được xác định rõ, tốt nhất gắn với mã mới của PR.
- Người viết có thể hiểu nguyên nhân và có hành động cụ thể để khắc phục.
- Chính sách áp dụng nhất quán cho các repository và thành viên liên quan.
- Ngoại lệ, nếu có, được phê duyệt và ghi lại theo quy trình.

Ví dụ về điều kiện có thể chặn:

- Build hoặc test bắt buộc thất bại.
- Có vulnerability mới thuộc mức nghiêm trọng mà chính sách tổ chức không chấp nhận.
- Có secret mới bị phát hiện trong source hoặc cấu hình được commit.
- Architecture test bắt buộc phát hiện phụ thuộc bị cấm ở ranh giới quan trọng.
- Coverage của mã mới thấp hơn ngưỡng đã thống nhất, nếu report đầy đủ và phạm vi đo đáng tin cậy.
- Một điều kiện tương thích hoặc kiểm tra bắt buộc khác không đạt.

Không phải mọi finding có severity cao đều tự động nên chặn. Cần xác minh confidence, khả năng khai thác, phạm vi và độ chính xác của rule. Tương tự, không phải mọi metric đều phù hợp để chặn merge. Một ngưỡng complexity chung có thể tạo ra nhiều trường hợp khó xử lý nếu không tính đến loại hàm và bối cảnh.

## 5. Tiêu chí quyết định advisory hay blocking

Nên đánh giá từng rule hoặc điều kiện bằng một số tiêu chí thống nhất:

| Tiêu chí | Câu hỏi cần đặt ra | Tác động đến quyết định |
|---|---|---|
| **Impact** | Nếu vấn đề có thật, hậu quả là gì? | Tác động rất cao có thể cần chặn. |
| **Confidence** | Rule có đủ chính xác trong ngữ cảnh repository này không? | Confidence thấp thường cần review hoặc advisory trước. |
| **Exploitability / likelihood** | Vấn đề có thể xảy ra hoặc bị khai thác trong điều kiện thực tế không? | Khả năng xảy ra cao làm tăng mức ưu tiên. |
| **Scope** | Vấn đề thuộc mã mới, mã cũ hay vùng được kiểm soát khác? | Gate PR nên tập trung vào tác động do thay đổi tạo ra; rủi ro cũ vẫn cần quy trình riêng. |
| **Actionability** | Người viết có thể xác định cách xử lý từ báo cáo không? | Điều kiện chặn cần có thông tin đủ để sửa hoặc yêu cầu review. |
| **Measurement quality** | Báo cáo có đúng commit, đủ dữ liệu và dùng baseline chính xác không? | Dữ liệu thiếu hoặc sai không nên được xem như một kết quả pass đáng tin cậy. |
| **Cost of delay** | Việc chặn có hợp lý với mức rủi ro và thời gian khắc phục không? | Cần cân bằng rủi ro với tác động của việc trì hoãn tích hợp. |

Một cách phân loại tham khảo:

| Mức áp dụng | Tác động | Độ tin cậy | Hành động |
|---|---|---|---|
| **Blocking** | Cao hoặc vi phạm chính sách bắt buộc. | Cao, có bằng chứng và phạm vi rõ. | Sửa trước merge hoặc xin ngoại lệ đúng thẩm quyền. |
| **Review required** | Trung bình đến cao. | Chưa đủ để tự động kết luận hoặc cần ngữ cảnh nghiệp vụ. | Reviewer xác minh và ghi quyết định trước merge. |
| **Advisory** | Thấp, mang tính cải tiến hoặc xu hướng. | Có thể hữu ích nhưng không đủ căn cứ chặn. | Hiển thị để cân nhắc, theo dõi hoặc tạo backlog. |
| **Informational** | Không trực tiếp biểu thị vi phạm. | Là dữ liệu bối cảnh. | Hiển thị phiên bản analyzer, thay đổi metric hoặc thông tin phân tích. |

Đây là mô hình quản trị gợi ý. Nhóm cần điều chỉnh theo rủi ro sản phẩm, chính sách bảo mật và khả năng của công cụ. Không nên biến severity do scanner gán thành quyết định blocking duy nhất.

## 6. Quality profile và quality gate có vai trò khác nhau

Quality profile xác định rule nào được chạy và cách rule được cấu hình. Quality gate xác định kết quả nào được chấp nhận. Hai thành phần phải phối hợp nhưng không thay thế nhau.

| Thành phần | Cấu hình | Ví dụ |
|---|---|---|
| **Quality profile** | Rule và tham số phân tích. | Bật rule SQL injection, null dereference, secret detection và complexity. |
| **Quality gate** | Điều kiện pass/fail dựa trên findings và metric. | Không có vulnerability critical mới; coverage mã mới đạt mục tiêu. |
| **CI required check** | Check nào phải hoàn thành thành công trước merge. | Job `code-quality` phải nhận kết quả gate đạt. |
| **Branch protection** | Chính sách repository dùng CI status để cho phép hoặc ngăn merge. | Chỉ merge khi các required checks đều pass. |

Một profile có thể tạo ra nhiều advisory warning mà quality gate vẫn đạt. Ngược lại, một finding duy nhất có thể làm gate fail nếu nó vi phạm điều kiện bắt buộc. Việc rule được bật không đồng nghĩa mọi finding từ rule đó đều chặn merge.

## 7. Thiết kế gate cho mã mới

Trong repository có nợ kỹ thuật cũ, yêu cầu mọi issue trên toàn codebase phải biến mất trước mỗi lần merge thường không thực tế. Một cách tiếp cận hữu ích là áp dụng gate nghiêm với mã mới, đồng thời theo dõi nợ cũ bằng full scan và backlog.

Gate mã mới có thể bao gồm:

- Không phát sinh vulnerability mới thuộc nhóm bị cấm.
- Không thêm bug mới ở mức độ mà chính sách quy định phải chặn.
- Coverage trên mã mới đạt ngưỡng đã thống nhất.
- Duplication mới không vượt giới hạn hợp lý.
- Architecture test bắt buộc không phát hiện vi phạm mới.
- Các kiểm tra build, test và compatibility bắt buộc đều đạt.

### Xác định baseline

Để biết finding nào là mới, công cụ cần một baseline rõ ràng: nhánh đích của PR, điểm chung giữa hai nhánh, mốc phát hành hoặc khoảng thời gian được cấu hình. Nếu CI lấy thiếu lịch sử Git hoặc chọn sai nhánh tham chiếu, issue cũ có thể bị tính nhầm là mới và ngược lại.

Trước khi dùng gate mã mới, hãy xác minh:

- Nhánh đích và merge base của PR có đúng không?
- CI có đủ dữ liệu SCM để xác định thay đổi không?
- Report thuộc đúng commit hiện tại không?
- Định nghĩa “new code” có nhất quán giữa PR và nhánh chính không?
- File generated, test và file loại trừ có được xử lý theo chính sách rõ ràng không?

Baseline không được dùng để che giấu rủi ro cũ có tác động nghiêm trọng. Các vấn đề bảo mật hoặc lỗi dữ liệu quan trọng vẫn cần được xử lý qua quy trình riêng, ngay cả khi không thuộc diff của PR.

## 8. Đưa coverage, duplication và complexity vào gate

Các metric này có thể tạo điều kiện chặn, nhưng cần hiểu giới hạn của từng phép đo.

| Metric | Có thể dùng làm blocking khi | Nên để advisory khi |
|---|---|---|
| **Coverage** | Report đầy đủ, đúng commit; ngưỡng mã mới được thống nhất và có ý nghĩa với module. | Test report thiếu, mẫu số không ổn định hoặc phần mã khó kiểm thử cần đánh giá theo rủi ro. |
| **Duplication** | Mức lặp mới vượt giới hạn rõ ràng và gây chi phí bảo trì đáng kể. | Đoạn lặp nhỏ, mã sinh tự động hoặc việc trừu tượng hóa có thể làm thiết kế xấu hơn. |
| **Complexity** | Có quy tắc hẹp cho cấu trúc nguy hiểm hoặc hàm vượt giới hạn đã được nhóm xác minh là rủi ro cao. | Complexity tăng nhẹ, phụ thuộc loại thuật toán hoặc cần reviewer xem xét thiết kế. |
| **Issues** | Finding có impact cao, confidence phù hợp và rule đã được kiểm chứng. | Finding cần ngữ cảnh, severity thấp hoặc chưa đủ bằng chứng để kết luận. |

### Coverage

Coverage cao không chứng minh test kiểm tra đúng kết quả. Nếu dùng coverage làm điều kiện chặn, nên áp dụng trên mã mới và kết hợp review assertion, trường hợp biên cùng các nhánh quan trọng. Ngưỡng cụ thể phải dựa trên loại ứng dụng và khả năng đo; ví dụ 80% có thể là mục tiêu khởi đầu của một nhóm nhưng không phải chuẩn chung cho mọi dự án.

### Duplication

Duplication là tín hiệu để xem xét mã lặp, không phải bằng chứng rằng mọi đoạn lặp đều cần gộp. Trước khi chặn, cần xem thuật toán nhận diện, mẫu số, loại file và mức độ ảnh hưởng. Tránh gate khiến nhóm tạo abstraction khó hiểu chỉ để giảm tỷ lệ.

### Complexity

Complexity có nhiều cách đo như cyclomatic hoặc cognitive complexity. Phải biết công cụ đang đo loại nào và ngưỡng được áp dụng cho hàm, class hay module. Có thể dùng advisory để reviewer tập trung vào các điểm nóng trước khi quyết định có cần refactor.

## 9. Quy trình xử lý trong PR và CI

Một luồng xử lý rõ ràng giúp người viết hiểu chính xác điều gì đang chặn merge:

```mermaid
flowchart TD
    A[Developer tạo PR] --> B[CI build, test và phân tích mã]
    B --> C[Phân loại findings và tính metric]
    C --> D[Hiển thị advisory warnings]
    C --> E[Đánh giá blocking conditions]
    E --> F{Quality gate đạt?}
    F -- Có --> G[Required check pass]
    G --> H[Review và merge theo branch protection]
    F -- Không --> I[Required check fail]
    I --> J[Đọc điều kiện thất bại và sửa mã]
    J --> B
```

PR nên hiển thị riêng:

- Trạng thái tổng thể của required check.
- Điều kiện cụ thể làm gate fail.
- Advisory warnings và vị trí mã liên quan.
- Metric và phạm vi đo, đặc biệt là mã mới.
- Link đến report đầy đủ, commit SHA và phiên bản analyzer/profile.
- Hướng dẫn cách xử lý hoặc người chịu trách nhiệm nếu cần review.

Không nên chỉ hiển thị một thông báo chung như “Quality gate failed”. Người viết cần biết điều kiện nào không đạt, giá trị hiện tại, ngưỡng áp dụng và nơi mở bằng chứng.

## 10. Phân biệt fail, pass và error/unknown

Kết quả phân tích không phải lúc nào cũng là pass hoặc fail. Scanner có thể không chạy được, report có thể thiếu hoặc dịch vụ phân tích có thể không trả kết quả.

| Trạng thái | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| **Pass** | Phân tích hoàn tất và tất cả điều kiện bắt buộc đạt. | Required check có thể pass. |
| **Fail** | Phân tích hoàn tất và ít nhất một điều kiện bắt buộc không đạt. | Sửa nguyên nhân hoặc dùng quy trình ngoại lệ được phê duyệt. |
| **Error** | Không thể hoàn tất phân tích do lỗi scanner, CI, kết nối hoặc dịch vụ. | Điều tra và chạy lại; không diễn giải lỗi kỹ thuật thành chất lượng đạt. |
| **Unknown / Pending** | Chưa có kết quả đáng tin cậy hoặc report chưa đầy đủ. | Chờ kết quả hoặc xử lý dữ liệu thiếu theo chính sách đã định nghĩa. |
| **Skipped / Not applicable** | Kiểm tra không áp dụng theo cấu hình được công bố. | Xác nhận lý do và phạm vi miễn kiểm tra. |

Đối với check bắt buộc, lỗi phân tích không nên tự động biến thành pass. Tổ chức cần quy định cách xử lý khi dịch vụ không sẵn sàng: retry, chuyển sang runner dự phòng, tạm dừng merge hoặc dùng ngoại lệ khẩn cấp có audit. Cách xử lý phải phù hợp mức rủi ro; không để trạng thái “không có dữ liệu” bị hiểu nhầm là “không có vấn đề”.

## 11. Ngoại lệ và quy trình override

Đôi khi có lý do chính đáng để tích hợp dù một điều kiện chưa đạt, ví dụ cần khôi phục dịch vụ khẩn cấp hoặc một finding đã được xác minh là false positive nhưng rule chưa kịp điều chỉnh. Ngoại lệ cần được quản lý minh bạch.

Một yêu cầu override nên ghi:

- Required check hoặc điều kiện gate chưa đạt.
- PR, commit và phạm vi mã liên quan.
- Lý do cần ngoại lệ và bằng chứng hỗ trợ.
- Rủi ro còn lại và biện pháp giảm thiểu tạm thời.
- Người có thẩm quyền phê duyệt.
- Người chịu trách nhiệm khắc phục và thời hạn.
- Ngày hết hiệu lực hoặc thời điểm xem xét lại.

Không nên dùng override như cách thông thường để duy trì tốc độ merge. Nếu một rule liên tục cần miễn trừ, hãy xem lại độ chính xác, cấu hình hoặc việc phân loại advisory/blocking. Ngoại lệ cho một finding cũng không nên vô tình tắt toàn bộ rule hoặc toàn bộ quality gate.

## 12. Ví dụ: một PR có cả advisory và blocking

Giả sử một PR thêm endpoint tra cứu đơn hàng. CI chạy build, unit test, static analysis, coverage và architecture test.

Kết quả:

| Phát hiện | Mức áp dụng | Lý do |
|---|---|---|
| Build và unit test đều đạt. | Bắt buộc – pass | Kiểm tra cơ bản hoàn tất thành công. |
| Coverage mã mới đạt 86%, mục tiêu của module là 80%. | Blocking condition – pass | Report đầy đủ và ngưỡng đã được nhóm thống nhất. |
| Một hàm có cognitive complexity cao hơn khuyến nghị. | Advisory | Reviewer cần đánh giá tính dễ hiểu và trách nhiệm của hàm. |
| Có finding SQL injection mới với đường dữ liệu từ request đến query chưa được parameterize. | Blocking condition – fail | Tác động bảo mật cao, vị trí và đường dữ liệu được xác minh. |
| Có một đoạn duplication nhỏ trong test fixture. | Advisory | Chưa tạo rủi ro bảo trì đủ lớn để chặn merge. |

Quality gate fail vì finding SQL injection. Người viết sửa bằng parameter binding, bổ sung test với đầu vào đặc biệt và chạy lại CI. Khi gate pass, reviewer vẫn xem advisory về complexity và quyết định có refactor trong PR hay tạo backlog. Như vậy, điều kiện chặn tập trung vào rủi ro không thể chấp nhận; các cải tiến còn lại vẫn được hiển thị và theo dõi.

## 13. Theo dõi hiệu quả của quality gate

Sau khi triển khai, nhóm nên đánh giá gate có giúp cải thiện chất lượng và phản hồi hay không. Có thể theo dõi:

| Chỉ số vận hành | Câu hỏi cần trả lời |
|---|---|
| **Tỷ lệ PR bị chặn** | Gate có đang chặn quá nhiều PR vì điều kiện ít giá trị hoặc cấu hình sai không? |
| **Tỷ lệ override** | Có điều kiện nào thường xuyên bị bỏ qua? Vì sao? |
| **False-positive rate của blocking rules** | Bao nhiêu cảnh báo chặn được xác minh là báo sai? |
| **Thời gian từ fail đến pass** | Người viết có thể hiểu và khắc phục điều kiện thất bại nhanh không? |
| **Vấn đề phát hiện sau merge** | Có rủi ro quan trọng nào lọt qua gate và cần điều tra khả năng bỏ sót không? |
| **Xu hướng mã mới** | Coverage, duplication, complexity và issue mới đang cải thiện hay suy giảm? |
| **Độ ổn định của pipeline** | Scanner, report và dịch vụ phân tích có thường xuyên lỗi hoặc thiếu dữ liệu không? |

Không nên tối ưu gate chỉ để giảm tỷ lệ PR bị chặn. Một gate có thể chặn ít nhưng vẫn hữu ích nếu ngăn được rủi ro nghiêm trọng. Ngược lại, tỷ lệ fail cao do rule báo sai có thể làm nhóm mất niềm tin và tạo nhiều override. Hãy đọc các chỉ số cùng loại finding, tác động và kết quả sau merge.

## 14. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chặn merge với mọi warning. | Pipeline nhiều nhiễu, reviewer khó tập trung và override tăng. | Phân loại advisory, review-required và blocking theo rủi ro. |
| Dùng severity làm tiêu chí duy nhất. | Finding confidence thấp hoặc không áp dụng vẫn chặn; rủi ro đặc thù có thể bị đánh giá thấp. | Kết hợp impact, confidence, scope và actionability. |
| Dùng điểm tổng hợp duy nhất làm gate. | Chỉ số tốt bù trừ vấn đề nghiêm trọng. | Tách điều kiện không thể bù trừ thành blocking checks. |
| Chặn dựa trên metric toàn codebase cho mọi PR. | Nợ cũ làm PR mới bị chặn dù không tạo ra vấn đề. | Dùng điều kiện mã mới và quản lý nợ cũ riêng. |
| Không kiểm tra baseline. | Finding cũ/mới bị phân loại sai. | Xác minh nhánh đích, merge base và dữ liệu SCM. |
| Coi scanner error là pass. | PR có thể merge khi chưa có kết quả kiểm tra. | Phân biệt pass, fail, error và unknown. |
| Cho phép override không ghi lý do. | Ngoại lệ trở thành lối đi mặc định và không thể audit. | Yêu cầu người phê duyệt, phạm vi, lý do và thời hạn. |
| Không xem lại gate sau rollout. | Rule lỗi thời và điều kiện ít giá trị tồn tại lâu. | Theo dõi false positive, override, thời gian xử lý và vấn đề sau merge. |

## 15. Checklist thiết kế quality gate

### Chính sách và điều kiện

- [ ] Mỗi blocking condition gắn với rủi ro hoặc chính sách bắt buộc rõ ràng.
- [ ] Đã xem xét impact, confidence, scope và actionability.
- [ ] Advisory warnings được hiển thị riêng và có hướng xử lý.
- [ ] Quality profile và quality gate được quản lý như hai cấu hình khác nhau.
- [ ] Không dùng điểm tổng hợp để bù trừ các rủi ro không thể chấp nhận.

### Dữ liệu và phạm vi

- [ ] Baseline, branch đích và commit được xác định chính xác.
- [ ] Điều kiện mã mới có phạm vi và mẫu số rõ ràng.
- [ ] Coverage, duplication và complexity dùng đúng loại metric và ngưỡng.
- [ ] Report đầy đủ; lỗi hoặc dữ liệu thiếu không bị xem như pass.
- [ ] Nợ kỹ thuật cũ có quy trình theo dõi riêng.

### CI và merge

- [ ] Required checks được cấu hình trong branch protection.
- [ ] PR hiển thị điều kiện fail, metric hiện tại, ngưỡng và link report.
- [ ] Pass, fail, error, unknown và skipped được phân biệt.
- [ ] Có quy trình retry và xử lý khi scanner/dịch vụ không sẵn sàng.
- [ ] Override cần lý do, người phê duyệt, phạm vi và thời hạn.

### Cải tiến liên tục

- [ ] Theo dõi tỷ lệ PR bị chặn, override và false positive.
- [ ] Điều tra vấn đề nghiêm trọng bị phát hiện sau merge.
- [ ] Rà soát rule và gate khi ngôn ngữ, framework hoặc rủi ro thay đổi.
- [ ] Thu nhận phản hồi từ developer và reviewer.
- [ ] Mọi thay đổi chính sách đều có owner và lịch sử.

Quality gate tốt làm rõ những điều kiện thực sự cần đạt trước khi tích hợp, còn advisory warning giúp nhóm nhận ra cơ hội cải tiến mà không làm mọi cảnh báo trở thành vật cản. Khi điều kiện chặn có tác động rõ, bằng chứng đáng tin cậy và quy trình ngoại lệ minh bạch, continuous inspection có thể bảo vệ nhánh chính đồng thời giữ phản hồi hữu ích cho người phát triển.
