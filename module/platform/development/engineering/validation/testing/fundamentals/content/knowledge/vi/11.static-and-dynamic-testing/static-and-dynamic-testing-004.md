# Rà soát không chính thức, walkthrough, technical review và inspection

> **Kiểm thử tĩnh và động** — Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Rà soát (review) là một nhóm kỹ thuật kiểm thử tĩnh giúp đánh giá sản phẩm công việc mà không cần thực thi phần mềm. Bài học phân biệt bốn hình thức thường gặp — rà soát không chính thức, walkthrough, technical review và inspection — đồng thời trình bày mục tiêu, vai trò, quy trình, đầu ra và cách chọn mức độ phù hợp với rủi ro.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao review được xem là một hình thức kiểm thử tĩnh và phân biệt review với kiểm thử động.
2. Mô tả đặc điểm, mục tiêu và mức độ chính thức của **informal review, walkthrough, technical review và inspection**.
3. Phân biệt vai trò của tác giả, moderator/facilitator, reviewer, người ghi nhận và người quản lý quyết định.
4. Chuẩn bị sản phẩm công việc, căn cứ, checklist và điều kiện để một buổi review có hiệu quả.
5. Thực hiện các bước từ lập kế hoạch, chuẩn bị cá nhân, review, ghi nhận phát hiện đến sửa và theo dõi.
6. Viết nhận xét và ghi nhận defect rõ ràng, có bằng chứng, tập trung vào sản phẩm thay vì quy trách nhiệm cá nhân.
7. Chọn hình thức review theo mục tiêu, rủi ro, quy mô, độ phức tạp và yêu cầu kiểm soát.
8. Nhận diện giới hạn của review và biết khi nào cần kết hợp phân tích tĩnh hoặc kiểm thử động.

## 1. Tình huống mở đầu: lỗi được phát hiện trước khi chương trình chạy

Một nhóm phát triển tính năng tính phí vận chuyển. Trong tài liệu yêu cầu, quy tắc ghi:

> Đơn hàng từ 1.000.000 đồng trở lên được miễn phí vận chuyển.

Một reviewer đọc tài liệu và đặt câu hỏi: “Tổng tiền được xét trước hay sau giảm giá? Giá trị đúng 1.000.000 đồng có được miễn phí không? Có khu vực nào không áp dụng không?”

Sau khi trao đổi, nhóm nhận ra có hai tài liệu đang mô tả khác nhau: một tài liệu nói “lớn hơn 1.000.000 đồng”, tài liệu khác nói “từ 1.000.000 đồng trở lên”. Mâu thuẫn được phát hiện khi nhóm chỉ đọc tài liệu, chưa cần chạy chương trình.

Đây là một ví dụ về **review**. Nhóm xem xét sản phẩm công việc, phát hiện vấn đề và làm rõ căn cứ trước khi vấn đề lan sang thiết kế, mã nguồn, API và test case.

Hãy tưởng tượng nếu review chỉ được thực hiện qua một cuộc họp mà tác giả đọc lướt tài liệu, mọi người gật đầu và không ghi nhận gì. Cùng một hoạt động có tên “review” nhưng chất lượng có thể rất khác nhau. Vì vậy, cần hiểu các hình thức review, vai trò và cách tổ chức để chọn đúng phương pháp.

## 2. Review trong kiểm thử tĩnh là gì?

**Review (rà soát)** là hoạt động một hoặc nhiều người kiểm tra sản phẩm công việc để đánh giá chất lượng, phát hiện vấn đề, xác nhận tính phù hợp hoặc đưa ra đề xuất cải thiện. Sản phẩm được xem xét có thể là yêu cầu, thiết kế, mã nguồn, test case, kế hoạch, cấu hình hoặc tài liệu vận hành.

Review là một kỹ thuật của **kiểm thử tĩnh (static testing)** vì người tham gia đánh giá sản phẩm công việc mà không cần thực thi phần mềm đang xét.

### 2.1. Những sản phẩm công việc có thể review

| Sản phẩm công việc | Ví dụ điều cần xem xét |
| --- | --- |
| Yêu cầu nghiệp vụ / user story | Tính đúng, rõ ràng, đầy đủ, nhất quán và có thể kiểm chứng |
| Acceptance criteria | Điều kiện chấp nhận có quan sát được và bao quát ngoại lệ quan trọng không |
| Thiết kế kiến trúc | Ranh giới thành phần, luồng dữ liệu, phụ thuộc, khả năng phục hồi |
| Thiết kế giao diện | Hành trình người dùng, nhãn, trạng thái, khả năng truy cập |
| Mô hình dữ liệu | Kiểu, ràng buộc, quan hệ, tính toàn vẹn và quy tắc chuyển đổi |
| API contract | Schema, xác thực, mã phản hồi, phiên bản, timeout và retry |
| Mã nguồn | Logic, cấu trúc, quy ước, lỗi tiềm ẩn và khả năng bảo trì |
| Test plan / test case | Phạm vi, căn cứ, dữ liệu, expected result và truy vết |
| Cấu hình / script triển khai | Giá trị mặc định, quyền, secret, điều kiện môi trường |
| Tài liệu vận hành | Hướng dẫn triển khai, giám sát, khôi phục và xử lý sự cố |

Không phải mọi review đều có mục tiêu giống nhau. Review yêu cầu có thể tập trung vào tính rõ ràng và khả năng kiểm chứng; review mã nguồn có thể chú trọng logic, an toàn và khả năng bảo trì; review test case xem xét tính đầy đủ và tính đúng của phép kiểm tra.

### 2.2. Review khác với kiểm thử động

| Khía cạnh | Review / kiểm thử tĩnh | Kiểm thử động |
| --- | --- | --- |
| Đối tượng | Sản phẩm công việc như tài liệu, mô hình, mã, cấu hình | Thành phần hoặc hệ thống được thực thi |
| Cách thực hiện | Đọc, phân tích, thảo luận, dùng checklist hoặc công cụ phân tích tĩnh | Cung cấp đầu vào, chạy phần mềm và quan sát đầu ra |
| Thời điểm | Có thể bắt đầu trước khi có mã chạy | Cần đối tượng thực thi phù hợp |
| Phát hiện điển hình | Mâu thuẫn yêu cầu, thiếu điều kiện, sai logic trong mã, thiếu test case | Failure khi chạy, lỗi tích hợp, sai kết quả, timeout |
| Bằng chứng | Nhận xét, vị trí phát hiện, quyết định, báo cáo review | Actual result, log, trace, ảnh, video và trạng thái test |
| Giới hạn | Không xác nhận mọi hành vi thực thi hoặc điều kiện môi trường | Không thể kiểm tra mọi đường đi và tổ hợp đầu vào |

Hai cách tiếp cận bổ sung cho nhau. Review yêu cầu có thể phát hiện điều kiện biên bị bỏ sót; kiểm thử động sau đó xác nhận implementation xử lý đúng các điều kiện đã thống nhất.

### 2.3. Review và phân tích tĩnh tự động

Review thường có sự tham gia của con người, còn **static analysis** có thể dùng công cụ để phân tích mã hoặc sản phẩm công việc theo quy tắc. Ví dụ:

- Linter kiểm tra quy ước và cấu trúc mã.
- Static analyzer tìm một số lỗi tiềm ẩn trong luồng dữ liệu.
- Công cụ kiểm tra dependency phát hiện phiên bản có cảnh báo bảo mật.
- Công cụ kiểm tra schema phát hiện hợp đồng API không hợp lệ.

Công cụ giúp mở rộng khả năng phát hiện nhưng không hiểu đầy đủ mục tiêu nghiệp vụ trong mọi trường hợp. Người có chuyên môn vẫn cần đánh giá kết quả, xác định false positive và xem xét những vấn đề công cụ không nhận ra.

## 3. Vì sao nên thực hiện review?

### 3.1. Phát hiện vấn đề sớm

Review có thể phát hiện sai sót khi sản phẩm công việc còn dễ sửa. Một câu yêu cầu mâu thuẫn có thể được làm rõ trước khi nhiều thành phần triển khai theo những cách khác nhau.

Ví dụ: tài liệu API quy định trường số tiền là số nguyên, trong khi thiết kế frontend gửi chuỗi có dấu phân cách hàng nghìn. Review contract trước tích hợp có thể làm rõ định dạng trước khi xuất hiện lỗi chuyển đổi.

### 3.2. Cải thiện chất lượng sản phẩm công việc

Review không chỉ tìm defect. Nó còn có thể cải thiện:

- Khả năng đọc và hiểu.
- Tính nhất quán giữa các tài liệu.
- Khả năng bảo trì và mở rộng.
- Khả năng kiểm thử.
- Tính tuân thủ tiêu chuẩn hoặc quy ước.
- Khả năng sử dụng và vận hành.

### 3.3. Chia sẻ kiến thức

Khi nhiều người cùng xem xét một sản phẩm, họ có thể chia sẻ kiến thức miền, kiến trúc, quy trình và kinh nghiệm xử lý tình huống. Review mã nguồn là cơ hội để thành viên hiểu phần mềm ngoài phạm vi họ trực tiếp viết; review test case giúp chia sẻ kỹ thuật thiết kế test.

### 3.4. Tạo sự thống nhất

Review giúp các vai trò thống nhất cách hiểu về yêu cầu, thiết kế, rủi ro và tiêu chí chấp nhận. Điều này đặc biệt quan trọng khi nhiều nhóm cùng xây dựng các thành phần có giao diện với nhau.

### 3.5. Tăng khả năng phát hiện defect mà không cần chạy hệ thống

Một số vấn đề có thể được phát hiện trực tiếp trong tài liệu hoặc mã:

- Yêu cầu không có kết quả mong đợi rõ.
- Điều kiện thiếu trường hợp biên.
- Mã có nhánh không thể đạt tới.
- Test case kiểm tra sai quy tắc.
- Tài liệu vận hành thiếu bước rollback.
- Cấu hình chứa giá trị mặc định không an toàn.

Review không đảm bảo tìm ra tất cả vấn đề, nhưng tạo thêm cơ hội phát hiện trước khi thực thi.

## 4. Bốn hình thức review thường gặp

Các hình thức dưới đây khác nhau về mục tiêu, cách tổ chức, vai trò và mức độ chính thức. Tên gọi có thể được điều chỉnh trong từng tổ chức; điều quan trọng là hiểu đặc điểm và kiểm soát chất lượng của hoạt động.

### 4.1. Rà soát không chính thức (Informal Review)

**Informal review** là hình thức review ít nghi thức, thường được thực hiện nhanh giữa tác giả và một hoặc vài đồng nghiệp. Nó có thể diễn ra qua trao đổi trực tiếp, pull request, comment trên tài liệu hoặc một cuộc xem xét ngắn.

**Mục tiêu thường gặp:**

- Tìm vấn đề rõ ràng trước khi tiếp tục công việc.
- Xin góc nhìn hoặc phản hồi từ đồng nghiệp.
- Chia sẻ kiến thức.
- Kiểm tra nhanh một thay đổi nhỏ.
- Làm rõ giả định hoặc cách diễn đạt.

**Cách thực hiện:**

1. Tác giả chia sẻ sản phẩm và câu hỏi cần góp ý.
2. Reviewer đọc hoặc xem phần thay đổi.
3. Reviewer ghi nhận nhận xét và đề xuất.
4. Tác giả phản hồi, sửa hoặc giải thích quyết định.
5. Nhóm xác nhận các điểm cần theo dõi.

Không nhất thiết phải có moderator riêng, cuộc họp chính thức hay biên bản chi tiết. Tuy nhiên, nếu phát hiện liên quan đến rủi ro cao, cần ghi nhận đủ thông tin và theo dõi đến khi được xử lý.

**Ví dụ:** Một developer nhờ đồng nghiệp xem pull request thay đổi hàm tính phí vận chuyển. Reviewer nhận ra điều kiện dùng dấu lớn hơn thay vì lớn hơn hoặc bằng. Hai người trao đổi và sửa trước khi merge.

**Ưu điểm:**

- Nhanh, linh hoạt và chi phí thấp.
- Phù hợp phản hồi liên tục.
- Khuyến khích chia sẻ kiến thức.
- Có thể tích hợp tự nhiên vào công việc hằng ngày.

**Giới hạn:**

- Chất lượng phụ thuộc kỹ năng và sự chú ý của reviewer.
- Có thể bỏ sót vấn đề nếu không có mục tiêu hoặc checklist.
- Phát hiện có thể không được lưu lại.
- Khó chứng minh đã review những gì nếu không có dấu vết.

**Khi phù hợp:** thay đổi nhỏ, review thường xuyên, sản phẩm ít rủi ro hoặc bước kiểm tra ban đầu. Với sản phẩm quan trọng, informal review có thể bổ sung nhưng không nhất thiết thay thế review chính thức được yêu cầu.

### 4.2. Walkthrough (Rà soát theo hướng dẫn của tác giả)

**Walkthrough** là hình thức review trong đó **tác giả dẫn dắt người tham gia đi qua sản phẩm công việc**, giải thích nội dung, mục đích, quyết định và các điểm cần xem xét. Người tham gia đặt câu hỏi, đưa phản hồi và có thể phát hiện vấn đề.

**Mục tiêu thường gặp:**

- Chia sẻ kiến thức và hiểu sản phẩm.
- Thu thập phản hồi từ nhiều góc nhìn.
- Đánh giá logic hoặc tính đầy đủ.
- Làm rõ yêu cầu, thiết kế hoặc test case.
- Tìm vấn đề trong các tình huống sử dụng.

**Đặc điểm tổ chức:**

- Tác giả thường chuẩn bị và trình bày nội dung.
- Có thể có moderator/facilitator hỗ trợ điều phối.
- Người tham gia có thể là developer, tester, product, UX hoặc chuyên gia miền.
- Mức hình thức linh hoạt; có thể dùng kịch bản, ví dụ hoặc dữ liệu minh họa.
- Phát hiện và câu hỏi nên được ghi lại nếu cần theo dõi.

**Ví dụ:** Business analyst dẫn nhóm đi qua use case “hủy đơn hàng”. Tại bước thanh toán thành công, tester hỏi: “Nếu khách hủy sau khi cổng đã thu tiền nhưng trước khi hệ thống nhận callback thì sao?” Câu hỏi giúp nhóm phát hiện trạng thái trung gian chưa được mô tả.

**Ưu điểm:**

- Tác giả có thể truyền đạt ngữ cảnh và lý do thiết kế.
- Người tham gia dễ đặt câu hỏi ngay khi chưa hiểu.
- Tốt cho chia sẻ kiến thức và phát hiện thiếu sót về nghiệp vụ.
- Có thể sử dụng để đào tạo thành viên mới.

**Giới hạn:**

- Người tham gia có thể bị ảnh hưởng bởi cách tác giả trình bày.
- Nếu chỉ nghe trình bày, reviewer ít có thời gian tự phân tích.
- Cuộc họp có thể lan man nếu không có mục tiêu và giới hạn thời gian.
- Phát hiện có thể bị bỏ sót nếu không ghi nhận có hệ thống.

**Khi phù hợp:** yêu cầu phức tạp, use case, thiết kế, tài liệu cần chia sẻ kiến thức hoặc khi nhóm muốn thảo luận các luồng và ví dụ cụ thể.

### 4.3. Technical Review (Rà soát kỹ thuật)

**Technical review** là hình thức review có sự tham gia của những người có chuyên môn phù hợp nhằm đánh giá sản phẩm công việc về tính đúng kỹ thuật, phù hợp với tiêu chuẩn, thiết kế, yêu cầu và mục tiêu đã xác định.

Mục tiêu thường gặp:

- Đánh giá tính đúng và chất lượng kỹ thuật.
- Xác nhận giải pháp đáp ứng yêu cầu và quy ước.
- Phát hiện rủi ro kiến trúc, hiệu năng, bảo mật, tích hợp hoặc khả năng bảo trì.
- So sánh các lựa chọn và làm rõ trade-off.
- Đưa ra khuyến nghị hoặc kết luận kỹ thuật.

**Đặc điểm tổ chức:**

- Có reviewer am hiểu lĩnh vực liên quan.
- Có thể có moderator điều phối và tác giả giải thích.
- Sử dụng căn cứ, tiêu chí hoặc checklist.
- Có thể có chuẩn bị cá nhân trước buổi review.
- Phát hiện, quyết định và hành động thường được ghi lại rõ hơn informal review.
- Không nhất thiết phải có mọi đặc điểm của inspection.

**Ví dụ:** Một kiến trúc sư, developer, tester tích hợp và chuyên gia bảo mật review thiết kế xử lý callback thanh toán. Họ đánh giá xác thực callback, idempotency, timeout, retry, lưu trạng thái và khả năng đối soát.

**Ưu điểm:**

- Có chiều sâu chuyên môn.
- Có thể đánh giá những trade-off kỹ thuật phức tạp.
- Tạo cơ sở cho quyết định kiến trúc.
- Phát hiện rủi ro giữa nhiều thành phần.

**Giới hạn:**

- Cần chuyên gia phù hợp và thời gian chuẩn bị.
- Có thể tập trung quá sâu vào kỹ thuật mà quên nhu cầu người dùng.
- Bất đồng về lựa chọn kỹ thuật cần cơ chế quyết định.
- Nếu tiêu chí không rõ, review dễ trở thành tranh luận sở thích.

**Khi phù hợp:** kiến trúc, API, mô hình dữ liệu, bảo mật, hiệu năng, tích hợp, migration hoặc thay đổi có ảnh hưởng rộng.

### 4.4. Inspection (Thanh tra / rà soát chính thức)

**Inspection** là hình thức review có mức chính thức cao, quy trình và vai trò được xác định rõ, nhằm phát hiện defect và đánh giá sản phẩm công việc theo tiêu chí. Inspection thường có kế hoạch, chuẩn bị cá nhân, cuộc họp review, ghi nhận phát hiện và theo dõi xử lý.

**Mục tiêu thường gặp:**

- Phát hiện defect một cách có hệ thống.
- Đánh giá sản phẩm theo căn cứ và tiêu chí đã thống nhất.
- Tạo hồ sơ review có thể truy vết.
- Đo lường chất lượng sản phẩm công việc và cải thiện quy trình.
- Đáp ứng nhu cầu kiểm soát hoặc bằng chứng trong bối cảnh phù hợp.

**Đặc điểm:**

- Có moderator được chỉ định để quản lý quy trình.
- Người tham gia có vai trò rõ.
- Sản phẩm, phạm vi và tiêu chí được xác định trước.
- Reviewer chuẩn bị cá nhân trước cuộc họp.
- Phát hiện được ghi lại, phân loại và theo dõi.
- Tác giả xử lý defect; việc xác minh sửa chữa có thể được thực hiện theo quy trình.
- Có thể ghi nhận số liệu và kết quả chính thức.

Inspection không phải buổi họp tranh luận để chứng minh tác giả đúng hay sai. Mục tiêu là tìm vấn đề trong sản phẩm công việc và cải thiện chất lượng.

**Ví dụ:** Trước khi phát hành hệ thống tính toán lương, nhóm tổ chức inspection đối với đặc tả quy tắc tính lương và test case. Reviewer kiểm tra công thức, điều kiện biên, làm tròn, vai trò, dữ liệu và truy vết. Phát hiện được ghi nhận với vị trí, mô tả và mức độ để tác giả xử lý.

**Ưu điểm:**

- Quy trình rõ và có thể truy vết.
- Chuẩn bị cá nhân giúp reviewer phân tích sâu.
- Phát hiện được ghi nhận nhất quán.
- Phù hợp sản phẩm hoặc bối cảnh có rủi ro và yêu cầu kiểm soát cao.

**Giới hạn:**

- Tốn thời gian chuẩn bị, điều phối và theo dõi.
- Cần người tham gia có kỹ năng và hiểu tiêu chí.
- Có thể trở nên nặng nề nếu áp dụng cho mọi thay đổi nhỏ.
- Không phù hợp khi sản phẩm chưa đủ ổn định hoặc phạm vi quá lớn cho một lần review.

**Khi phù hợp:** yêu cầu quan trọng, sản phẩm chịu quy định, thay đổi rủi ro cao, tài liệu nền tảng hoặc khi cần bằng chứng review chính thức.

### 4.5. So sánh bốn hình thức

| Tiêu chí | Informal review | Walkthrough | Technical review | Inspection |
| --- | --- | --- | --- | --- |
| Mức chính thức | Thấp | Thấp đến trung bình | Trung bình | Cao |
| Người dẫn dắt | Có thể không cần | Thường là tác giả | Moderator hoặc chuyên gia | Moderator được chỉ định |
| Chuẩn bị cá nhân | Có thể có, không bắt buộc | Tác giả chuẩn bị trình bày; người khác tùy cách tổ chức | Thường có | Có, theo quy trình |
| Mục tiêu nổi bật | Phản hồi nhanh | Hiểu và chia sẻ kiến thức | Đánh giá chuyên môn | Phát hiện defect có hệ thống |
| Tiêu chí/checklist | Có thể dùng | Có thể dùng | Thường dùng | Thường xác định trước |
| Ghi nhận phát hiện | Tùy nhu cầu | Nên ghi nếu cần theo dõi | Thường có | Có hệ thống |
| Vai trò rõ ràng | Linh hoạt | Linh hoạt hơn | Rõ hơn | Rất rõ |
| Phù hợp | Thay đổi nhỏ, phản hồi hằng ngày | Yêu cầu, use case, chia sẻ kiến thức | Kiến trúc, kỹ thuật chuyên sâu | Sản phẩm rủi ro cao, cần hồ sơ |

Bảng là mô tả định hướng. Mỗi tổ chức có thể định nghĩa chi tiết khác nhau. Một walkthrough có thể được tổ chức khá chính thức; một technical review có thể có quy trình nhẹ. Hãy mô tả các hoạt động thực tế thay vì chỉ dựa vào tên gọi.

## 5. Vai trò trong một hoạt động review

Vai trò cụ thể tùy hình thức và quy mô. Một người có thể đảm nhận nhiều vai trò trong review ít chính thức; với inspection, việc phân định thường rõ hơn.

### 5.1. Tác giả (Author)

Tác giả là người tạo ra sản phẩm công việc được review.

Trách nhiệm thường gồm:

- Chọn phiên bản sản phẩm cần review.
- Cung cấp mục tiêu, ngữ cảnh và căn cứ.
- Xác định phần thay đổi hoặc câu hỏi cần chú ý.
- Chuẩn bị tài liệu dễ đọc, đủ thông tin.
- Trả lời câu hỏi về ý định và thiết kế.
- Xem xét và xử lý phát hiện.
- Cập nhật trạng thái và thông báo kết quả sửa.

Tác giả không nên xem phát hiện là đánh giá cá nhân. Reviewer đánh giá sản phẩm công việc tại một thời điểm và theo căn cứ xác định.

### 5.2. Moderator / Facilitator

Moderator điều phối hoạt động review, đặc biệt khi có nhiều người tham gia hoặc quy trình chính thức.

Trách nhiệm có thể gồm:

- Xác định mục tiêu, phạm vi và thời gian.
- Chọn người tham gia phù hợp.
- Gửi tài liệu và hướng dẫn chuẩn bị.
- Điều phối cuộc họp, giữ thảo luận tập trung.
- Ngăn việc quy trách nhiệm cá nhân.
- Bảo đảm phát hiện được ghi nhận.
- Theo dõi các bước tiếp theo và trạng thái hoàn tất.

Trong informal review, vai trò này có thể không cần chỉ định riêng. Trong inspection, moderator thường có trách nhiệm rõ ràng và không nên để tác giả tự điều khiển toàn bộ cuộc review.

### 5.3. Reviewer

Reviewer là người xem xét sản phẩm công việc để tìm vấn đề hoặc đánh giá theo mục tiêu.

Reviewer nên:

- Có kiến thức phù hợp với nội dung.
- Đọc tài liệu trước khi tham gia khi cần.
- Dùng căn cứ và checklist thay vì chỉ dựa vào sở thích.
- Tìm vấn đề về nội dung, logic, tính nhất quán và rủi ro.
- Ghi nhận vị trí và bằng chứng cụ thể.
- Đặt câu hỏi khi chưa đủ thông tin.
- Phân biệt defect với đề xuất cải thiện hoặc câu hỏi mở.

Reviewer không cần tìm lỗi bằng mọi giá. Một review có chất lượng có thể xác nhận sản phẩm đáp ứng tiêu chí trong phạm vi xem xét, đồng thời ghi rõ giới hạn.

### 5.4. Người ghi nhận (Scribe / Recorder)

Người ghi nhận lưu các phát hiện, câu hỏi, quyết định và hành động.

Thông tin có thể gồm:

- ID hoặc vị trí phát hiện.
- Mô tả ngắn gọn.
- Loại phát hiện và căn cứ.
- Người chịu trách nhiệm xử lý.
- Quyết định và thời hạn.
- Trạng thái theo dõi.

Người ghi nhận không nên tự diễn giải lại ý kiến theo cách thay đổi ý nghĩa. Nếu nội dung chưa rõ, cần hỏi lại để xác nhận.

### 5.5. Quản lý / chủ sở hữu sản phẩm công việc

Người quản lý hoặc người có trách nhiệm có thể:

- Quyết định sản phẩm đã đủ điều kiện chuyển bước chưa.
- Ưu tiên xử lý phát hiện.
- Cấp nguồn lực và thời gian.
- Chấp nhận hoặc chuyển cấp rủi ro còn lại theo quyền hạn.
- Bảo đảm các hành động sau review được hoàn tất.

Reviewer có thể khuyến nghị; quyền quyết định phụ thuộc cơ chế quản trị của tổ chức.

## 6. Quy trình review tổng quát

Một quy trình review có thể gồm các hoạt động sau. Mức chi tiết tùy hình thức, nhưng các câu hỏi nền tảng vẫn hữu ích.

~~~mermaid
flowchart TD
    A["Lập kế hoạch<br/>Mục tiêu, phạm vi, người tham gia"] --> B["Khởi động<br/>Tài liệu, căn cứ, hướng dẫn"]
    B --> C["Chuẩn bị cá nhân<br/>Đọc, kiểm tra, ghi phát hiện"]
    C --> D["Review / thảo luận<br/>Làm rõ và phân loại"]
    D --> E["Sửa chữa<br/>Tác giả xử lý phát hiện"]
    E --> F["Theo dõi và kết thúc<br/>Xác nhận, lưu kết quả"]
    D -. "Cần làm rõ thêm" .-> B
~~~

### 6.1. Lập kế hoạch

Xác định:

- Sản phẩm và phiên bản cần review.
- Mục tiêu và loại review.
- Phạm vi, phần loại trừ và căn cứ.
- Người tham gia và vai trò.
- Tiêu chí/checklist.
- Thời gian, hình thức và công cụ.
- Kết quả cần có và cách theo dõi phát hiện.

Không nên review một tài liệu dài mà không biết mục tiêu là kiểm tra tính đúng nghiệp vụ, khả năng kiểm thử hay tuân thủ định dạng. Mục tiêu rõ giúp reviewer tập trung.

### 6.2. Khởi động và chuẩn bị tài liệu

Tác giả hoặc người điều phối cung cấp:

- Phiên bản chính xác và vị trí sản phẩm.
- Mục tiêu, phạm vi và bối cảnh.
- Căn cứ như yêu cầu, thiết kế hoặc tiêu chuẩn.
- Checklist và hướng dẫn ghi nhận.
- Những thay đổi so với phiên bản trước.
- Thời hạn và kênh phản hồi.

Tài liệu cần đủ ổn định để review. Nếu đang thay đổi liên tục, hãy xác định bản snapshot hoặc commit để tránh reviewer xem các phiên bản khác nhau.

### 6.3. Chuẩn bị cá nhân

Reviewer đọc sản phẩm độc lập, so sánh với căn cứ và ghi nhận phát hiện.

Một số cách làm:

- Đọc toàn bộ để hiểu cấu trúc.
- Xem kỹ phần thay đổi hoặc rủi ro cao.
- Dùng checklist phù hợp.
- Tự đi qua ví dụ hoặc luồng nghiệp vụ.
- Kiểm tra tính nhất quán giữa các phần.
- Ghi vị trí, điều kiện và lý do nhận định.

Chuẩn bị cá nhân đặc biệt quan trọng trong technical review và inspection. Nếu tất cả reviewer chỉ nhìn tài liệu lần đầu trong cuộc họp, thời gian dễ bị tiêu tốn cho việc đọc thay vì phân tích.

### 6.4. Review và trao đổi

Tùy hình thức, nhóm có thể:

- Trao đổi không chính thức qua comment.
- Để tác giả trình bày walkthrough.
- Thảo luận chuyên môn trong technical review.
- Thực hiện inspection theo vai trò và quy tắc đã thống nhất.

Mọi phát hiện cần được mô tả rõ. Nếu có bất đồng, quay lại căn cứ, vị trí và điều kiện cụ thể. Không biến cuộc họp thành tranh luận cá nhân.

### 6.5. Phân loại và ghi nhận phát hiện

Phát hiện có thể được phân loại thành:

- **Defect:** nội dung sai hoặc không đáp ứng căn cứ.
- **Câu hỏi / cần làm rõ:** thiếu thông tin để đánh giá.
- **Đề xuất cải thiện:** có thể tăng tính dễ đọc, bảo trì hoặc sử dụng nhưng chưa chắc là lỗi.
- **Rủi ro:** khả năng gây vấn đề cần đánh giá thêm.
- **Điểm tốt / quyết định được xác nhận:** thông tin hữu ích để tránh làm lại.

Không phải mọi comment đều là defect. Phân loại rõ giúp tác giả biết việc nào phải sửa, việc nào cần quyết định và việc nào chỉ là gợi ý.

### 6.6. Sửa chữa và theo dõi

Tác giả xem xét phát hiện, sửa sản phẩm hoặc giải thích quyết định. Người có trách nhiệm theo dõi xác nhận:

- Phát hiện đã được xử lý hay chưa.
- Thay đổi có ảnh hưởng phần khác không.
- Cần review lại phần đã sửa không.
- Cần kiểm thử động hoặc regression không.
- Có rủi ro nào được chấp nhận hoặc chuyển sang hành động khác không.

Một phát hiện không nên được đóng chỉ vì đã có comment trả lời. Cần có quyết định và bằng chứng phù hợp.

### 6.7. Kết thúc review

Kết thúc khi mục tiêu và điều kiện review đã đạt theo quy định. Có thể lưu:

- Sản phẩm và phiên bản đã review.
- Người tham gia và vai trò.
- Căn cứ, checklist và phạm vi.
- Danh sách phát hiện và quyết định.
- Hành động, người phụ trách và trạng thái.
- Kết luận hoặc giới hạn.
- Bài học cho lần review sau.

Với review nhẹ, một pull request đã được phê duyệt và các comment được xử lý có thể là dấu vết đủ dùng. Với inspection chính thức, hồ sơ thường cần đầy đủ hơn.

## 7. Checklist để review có chất lượng

Checklist nên được thiết kế theo sản phẩm công việc và rủi ro. Không nên dùng một danh sách chung cho mọi loại tài liệu.

### 7.1. Review yêu cầu

- Yêu cầu có phản ánh đúng nhu cầu và quy tắc đã xác nhận không?
- Có từ ngữ mơ hồ hoặc nhiều cách hiểu không?
- Có điều kiện trước, sau, ngoại lệ và trạng thái không?
- Có vai trò và quyền liên quan không?
- Có mâu thuẫn với yêu cầu khác không?
- Có tiêu chí chấp nhận quan sát được không?
- Có thể truy vết về mục tiêu hoặc nguồn căn cứ không?
- Có yêu cầu phi chức năng và rủi ro quan trọng không?

### 7.2. Review thiết kế

- Thành phần và trách nhiệm có rõ không?
- Luồng dữ liệu có nhất quán không?
- Trạng thái và chuyển trạng thái có được định nghĩa không?
- Timeout, retry, lỗi và phục hồi có được xem xét không?
- Có điểm lỗi đơn hoặc phụ thuộc không được kiểm soát không?
- Quyền truy cập và ranh giới tin cậy có phù hợp không?
- Có khả năng ghi log, trace và chẩn đoán không?
- Thiết kế có thể kiểm thử ở các cấp độ phù hợp không?

### 7.3. Review mã nguồn

- Logic có phù hợp yêu cầu và thiết kế không?
- Có điều kiện biên, null, lỗi và ngoại lệ không được xử lý không?
- Có nguy cơ race condition hoặc xử lý lặp không?
- Có xác thực đầu vào và kiểm tra quyền ở phía phù hợp không?
- Có lộ secret hoặc dữ liệu nhạy cảm trong log không?
- Có xử lý lỗi rõ và không nuốt exception không?
- Có test phù hợp cho thay đổi không?
- Mã có dễ hiểu, dễ bảo trì và tuân theo quy ước không?

### 7.4. Review test case

- Test case có liên kết với yêu cầu/điều kiện không?
- Tiền điều kiện và dữ liệu có rõ không?
- Bước thực hiện có thể tái hiện không?
- Expected result có căn cứ và cụ thể không?
- Có trường hợp biên, ngoại lệ và trạng thái không?
- Có nguy cơ test trùng lặp hoặc bỏ sót không?
- Bằng chứng cần thu thập có được xác định không?
- Có thể tự động hóa hoặc tái sử dụng không?

### 7.5. Review tài liệu vận hành

- Điều kiện triển khai và rollback có rõ không?
- Có bước kiểm tra sau triển khai không?
- Log, metric, alert và health check có được nêu không?
- Có hướng dẫn xử lý lỗi và escalation không?
- Có người chịu trách nhiệm và kênh liên hệ không?
- Có yêu cầu backup, restore hoặc bảo vệ dữ liệu không?

Checklist cần được cải tiến từ lỗi thực tế và bài học dự án. Nếu checklist quá dài, reviewer có thể đánh dấu máy móc mà không thực sự phân tích.

## 8. Ghi nhận phát hiện như thế nào?

Một phát hiện tốt phải giúp tác giả xác định vấn đề và hành động tiếp theo.

### 8.1. Cấu trúc phát hiện

Có thể ghi:

| Trường | Ý nghĩa |
| --- | --- |
| ID | Mã định danh phát hiện |
| Sản phẩm / phiên bản | Tài liệu, mã hoặc thiết kế được xem xét |
| Vị trí | Trang, dòng, section, hàm hoặc đoạn cụ thể |
| Loại | Defect, câu hỏi, đề xuất, rủi ro |
| Mô tả | Điều gì đang được quan sát |
| Căn cứ | Yêu cầu, tiêu chuẩn, quy tắc hoặc lý do |
| Ảnh hưởng | Hậu quả nếu không xử lý |
| Đề xuất | Hướng xử lý nếu có |
| Người phụ trách | Ai cần xem xét hoặc sửa |
| Trạng thái | Mở, cần làm rõ, đã sửa, đã xác nhận, chấp nhận |

### 8.2. Ví dụ phát hiện tốt

> **ID:** REV-PAY-04  
> **Vị trí:** Đặc tả thanh toán, mục “Xử lý timeout”.  
> **Loại:** Thiếu quy tắc / cần làm rõ.  
> **Quan sát:** Tài liệu mô tả timeout là thanh toán thất bại, nhưng chưa nói cách xử lý khi cổng đã thu tiền và phản hồi thành công bị mất.  
> **Căn cứ:** Yêu cầu về tính nhất quán giao dịch và quy tắc đối soát.  
> **Ảnh hưởng:** Đơn có thể ở trạng thái chưa thanh toán trong khi khách đã bị trừ tiền, hoặc lần thử lại tạo giao dịch trùng.  
> **Câu hỏi:** Hệ thống có trạng thái “Chưa xác định/Đang đối soát” không? Cơ chế kiểm tra lại giao dịch là gì?  
> **Hành động:** Chủ sản phẩm và kiến trúc sư thống nhất quy tắc; cập nhật đặc tả và test case liên quan.

Phát hiện này mô tả rõ vị trí, khoảng trống, rủi ro và câu hỏi. Nó không quy kết lỗi cho một cá nhân.

### 8.3. Ví dụ nhận xét chưa tốt và cách cải thiện

| Nhận xét chưa tốt | Vấn đề | Cách viết tốt hơn |
| --- | --- | --- |
| “Phần này sai.” | Không nói sai ở đâu và theo căn cứ nào | “Điều kiện tại mục 3 dùng ‘lớn hơn’ trong khi yêu cầu PAY-01 quy định ‘lớn hơn hoặc bằng’; cần thống nhất điểm biên.” |
| “Code xấu.” | Chủ quan, không có tiêu chí | “Hàm đang xử lý cả xác thực quyền và tính tổng tiền; đề xuất tách trách nhiệm để dễ kiểm thử và bảo trì.” |
| “Phải làm nhanh hơn.” | Không có ngưỡng hoặc điều kiện | “Yêu cầu PERF-02 đặt mục tiêu phản hồi p95 dưới 2 giây ở tải đã định; thiết kế chưa nêu cách đo và thành phần cần theo dõi.” |
| “Tester không hiểu nghiệp vụ.” | Công kích cá nhân | “Expected result hiện chưa có căn cứ cho trạng thái timeout; cần chủ nghiệp vụ xác nhận quy tắc trước khi kết luận.” |

### 8.4. Phân biệt defect với đề xuất cải thiện

Không phải mọi điều reviewer không thích đều là defect.

- Nếu nội dung vi phạm yêu cầu hoặc tiêu chuẩn đã xác định, đó có thể là defect.
- Nếu yêu cầu chưa rõ, đó là câu hỏi hoặc khoảng trống cần làm rõ.
- Nếu cách viết có thể tốt hơn nhưng vẫn đáp ứng tiêu chí, đó có thể là đề xuất.
- Nếu có khả năng gây hậu quả nhưng chưa đủ bằng chứng, đó có thể là rủi ro cần điều tra.

Việc phân loại giúp nhóm tránh biến sở thích cá nhân thành tiêu chí bắt buộc.

## 9. Khi nào chọn hình thức review nào?

Không có một loại review tốt nhất cho mọi tình huống. Hãy bắt đầu từ mục tiêu và rủi ro.

| Tình huống | Hình thức có thể phù hợp | Lý do |
| --- | --- | --- |
| Thay đổi nhỏ trong pull request | Informal review | Phản hồi nhanh, tích hợp với công việc |
| Yêu cầu mới có nhiều luồng nghiệp vụ | Walkthrough | Tác giả dẫn dắt ví dụ, nhóm cùng làm rõ |
| Thiết kế API hoặc kiến trúc nhiều phụ thuộc | Technical review | Cần chuyên gia đánh giá trade-off và rủi ro |
| Đặc tả tính lương hoặc sản phẩm chịu kiểm soát cao | Inspection | Cần quy trình, vai trò, hồ sơ và theo dõi chính thức |
| Test case cho luồng thanh toán quan trọng | Technical review hoặc inspection tùy rủi ro | Cần đánh giá căn cứ, biên và tính đầy đủ |
| Hướng dẫn vận hành nội bộ đơn giản | Informal review hoặc walkthrough | Có thể ưu tiên tính dễ hiểu và phản hồi nhanh |

### 9.1. Các yếu tố cần cân nhắc

- **Mức độ rủi ro:** failure có thể gây hậu quả gì?
- **Độ phức tạp:** sản phẩm có nhiều quy tắc, trạng thái hoặc phụ thuộc không?
- **Mức độ chính thức:** có cần bằng chứng, phê duyệt hoặc hồ sơ truy vết không?
- **Chuyên môn:** cần reviewer có kiến thức nào?
- **Thời gian:** cần phản hồi nhanh hay có thể chuẩn bị kỹ?
- **Quy mô sản phẩm:** một thay đổi nhỏ hay một đặc tả lớn?
- **Mục tiêu:** tìm defect, chia sẻ kiến thức, đánh giá kỹ thuật hay xác nhận tuân thủ?

### 9.2. Ví dụ lựa chọn theo rủi ro

**Một thay đổi màu nút:** informal review có thể đủ nếu không ảnh hưởng khả năng truy cập hoặc hành vi.

**Một API tính tiền:** technical review có thể cần thiết để kiểm tra kiểu dữ liệu, làm tròn, biên, bảo mật và tính nhất quán.

**Quy tắc tính lương:** inspection chính thức có thể phù hợp vì sai sót có tác động trực tiếp và cần truy vết quyết định.

Mức hình thức cần tương xứng với giá trị và rủi ro. Review quá nặng cho thay đổi nhỏ làm chậm nhóm; review quá nhẹ cho sản phẩm quan trọng có thể bỏ sót vấn đề.

## 10. Đo lường và cải thiện hoạt động review

Số liệu review có thể giúp nhóm cải thiện quy trình, nhưng không nên biến thành chỉ tiêu tạo áp lực hoặc khuyến khích phát hiện lỗi giả.

### 10.1. Một số chỉ báo có thể theo dõi

- Số sản phẩm công việc được review theo phạm vi.
- Tỷ lệ phát hiện được xử lý hoặc cần làm rõ.
- Thời gian từ khi phát hiện đến khi quyết định.
- Loại vấn đề thường xuất hiện: thiếu yêu cầu, mâu thuẫn, logic, bảo mật, testability.
- Số vấn đề được phát hiện trước khi triển khai hoặc trước khi chạy test.
- Tỷ lệ vấn đề tương tự tái diễn ở các vòng sau.
- Thời gian chuẩn bị và thực hiện review.
- Mức độ hữu ích của checklist và phản hồi người tham gia.

### 10.2. Diễn giải số liệu cẩn trọng

Nhiều defect được tìm thấy trong inspection không nhất thiết có nghĩa sản phẩm kém hơn; có thể vì review được tổ chức tốt và phạm vi rộng hơn.

Ít defect được tìm thấy không chứng minh sản phẩm tốt; có thể reviewer thiếu thời gian, thiếu chuyên môn hoặc checklist không phù hợp.

Không nên so sánh năng suất reviewer bằng số lỗi/người nếu không xét độ phức tạp, loại sản phẩm, thời gian và chất lượng phát hiện. Mục tiêu là cải thiện khả năng phát hiện và phòng ngừa, không phải tối đa hóa số lượng comment.

## 11. Lỗi thường gặp khi tổ chức review

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Không nêu mục tiêu review | Reviewer tập trung vào các vấn đề khác nhau | Xác định câu hỏi và tiêu chí trước |
| Gửi tài liệu quá muộn | Không đủ thời gian chuẩn bị | Cấp bản review và thời hạn hợp lý |
| Reviewer không hiểu căn cứ | Nhận xét chủ quan hoặc sai | Cung cấp yêu cầu, tiêu chuẩn và ngữ cảnh |
| Tác giả trình bày toàn bộ, người khác không tự đọc | Dễ bỏ sót vấn đề | Yêu cầu chuẩn bị cá nhân khi phù hợp |
| Cuộc họp biến thành tranh luận cá nhân | Mất thời gian, giảm hợp tác | Tập trung vào vị trí, căn cứ và ảnh hưởng |
| Không ghi nhận phát hiện | Vấn đề bị quên hoặc không theo dõi | Dùng mẫu ghi nhận phù hợp |
| Gộp mọi comment thành defect | Tạo quá nhiều lỗi giả | Phân loại defect, câu hỏi và đề xuất |
| Không có người chịu trách nhiệm xử lý | Phát hiện tồn tại kéo dài | Giao người phụ trách và thời hạn |
| Review mọi thay đổi bằng inspection | Tăng chi phí không cần thiết | Chọn mức chính thức theo rủi ro |
| Dựa hoàn toàn vào checklist | Reviewer đánh dấu máy móc | Kết hợp checklist với hiểu biết và phân tích |
| Xem review là thay thế kiểm thử động | Bỏ sót failure khi chạy | Kết hợp review với test thực thi và kiểm thử phù hợp |

## 12. Bài thực hành: review yêu cầu tính năng hoàn tiền

### Bối cảnh

Một cửa hàng trực tuyến mô tả yêu cầu:

> “Khách hàng có thể yêu cầu hoàn tiền khi đơn hàng bị hủy. Hệ thống sẽ xử lý hoàn tiền nhanh chóng và gửi thông báo cho khách.”

Nhóm chuẩn bị phát triển tính năng. Bạn được mời tham gia review yêu cầu.

### Nhiệm vụ

1. Chỉ ra ít nhất sáu điểm mơ hồ hoặc thiếu trong yêu cầu.
2. Chọn hình thức review phù hợp nếu mục tiêu là chia sẻ hiểu biết nghiệp vụ với nhiều bên.
3. Chọn hình thức review phù hợp nếu mục tiêu là đánh giá kỹ thuật luồng hoàn tiền và đối soát.
4. Viết hai phát hiện theo cấu trúc vị trí, quan sát, căn cứ, ảnh hưởng và câu hỏi.
5. Đề xuất checklist ngắn để review lại phiên bản yêu cầu sau chỉnh sửa.
6. Nêu những kiểm thử động vẫn cần thực hiện sau khi tính năng được triển khai.

### Gợi ý phân tích

**1. Điểm cần làm rõ**

- Những trạng thái đơn nào cho phép hủy?
- Ai có quyền yêu cầu hoàn tiền?
- Hoàn toàn bộ hay một phần?
- Hoàn về phương thức ban đầu hay phương thức khác?
- “Nhanh chóng” là bao lâu và tính từ thời điểm nào?
- Nếu cổng thanh toán timeout hoặc từ chối hoàn tiền thì sao?
- Đơn đã giao một phần xử lý thế nào?
- Thông báo được gửi khi yêu cầu hoàn tiền hay khi tiền thực sự được hoàn?
- Nếu yêu cầu hoàn tiền gửi lặp thì sao?
- Có giới hạn số lần hoặc thời gian yêu cầu không?

**2. Walkthrough phù hợp để chia sẻ hiểu biết nghiệp vụ**

Đại diện nghiệp vụ dẫn nhóm qua các tình huống: đơn chưa thanh toán, đã thanh toán, đã giao một phần, bị hủy và yêu cầu hoàn tiền. Người tham gia đặt câu hỏi và cùng thống nhất luồng.

**3. Technical review phù hợp để đánh giá thiết kế**

Chuyên gia thanh toán, kiến trúc sư, developer, tester và vận hành xem xét trạng thái giao dịch, idempotency, timeout, callback, đối soát và audit trail. Nếu cần hồ sơ chính thức hoặc sản phẩm có rủi ro/tuân thủ cao, có thể tăng mức hình thức.

**4. Ví dụ phát hiện**

> **REV-REF-01 — Thiếu định nghĩa thời hạn hoàn tiền.**  
> Vị trí: Yêu cầu, câu “xử lý hoàn tiền nhanh chóng”.  
> Quan sát: Không có ngưỡng thời gian, điều kiện bắt đầu tính và điều kiện dừng.  
> Căn cứ: Mục tiêu trải nghiệm và yêu cầu vận hành cần có tiêu chí kiểm chứng.  
> Ảnh hưởng: Nhóm không thể thiết kế expected result hoặc đánh giá SLA.  
> Câu hỏi: Thời gian được tính từ lúc yêu cầu được chấp nhận hay từ lúc cổng thanh toán xác nhận? Có khác nhau theo phương thức không?

> **REV-REF-02 — Chưa mô tả xử lý yêu cầu hoàn tiền lặp.**  
> Vị trí: Luồng xử lý hoàn tiền.  
> Quan sát: Không có quy tắc khi khách nhấn gửi nhiều lần hoặc callback được gửi lại.  
> Căn cứ: Cần bảo đảm không hoàn trùng cho một giao dịch.  
> Ảnh hưởng: Có thể hoàn tiền nhiều lần hoặc trạng thái đơn không nhất quán.  
> Câu hỏi: Hệ thống dùng mã yêu cầu duy nhất và cơ chế idempotency nào?

**5. Checklist review lại**

- Trạng thái đơn và điều kiện hủy đã rõ chưa?
- Vai trò và quyền yêu cầu đã xác định chưa?
- Quy tắc hoàn toàn bộ/một phần đã rõ chưa?
- Thời hạn và trạng thái hoàn tiền có thể kiểm chứng không?
- Timeout, retry, callback và hoàn trùng đã được mô tả chưa?
- Thông báo có phản ánh đúng trạng thái thực tế không?
- Có truy vết giao dịch và audit log không?
- Các tiêu chí có liên kết với test condition không?

**6. Kiểm thử động sau triển khai**

- Hoàn tiền thành công và thất bại.
- Hoàn tiền một phần/toàn bộ theo quy tắc.
- Timeout và callback đến trễ.
- Gửi yêu cầu lặp và xử lý đồng thời.
- Kiểm tra quyền và dữ liệu giao dịch.
- Đối soát trạng thái giữa đơn, cổng thanh toán và hệ thống nội bộ.
- Kiểm tra email/thông báo và hành vi người dùng.
- Regression các luồng thanh toán, hủy đơn và báo cáo.

Review giúp làm rõ căn cứ và rủi ro, nhưng không chứng minh hệ thống thật thực hiện đúng mọi luồng.

## 13. Tự kiểm tra kiến thức

**Câu 1.** Review có cần chạy phần mềm không?

**Đáp án:** Không. Review đánh giá sản phẩm công việc mà không cần thực thi phần mềm đang xét; đó là một hình thức kiểm thử tĩnh.

**Câu 2.** Ai thường dẫn dắt walkthrough?

**Đáp án:** Tác giả thường trình bày và dẫn người tham gia đi qua sản phẩm. Moderator có thể hỗ trợ điều phối.

**Câu 3.** Technical review tập trung vào điều gì?

**Đáp án:** Đánh giá chuyên môn về tính đúng kỹ thuật, thiết kế, tiêu chuẩn, rủi ro và các lựa chọn giải pháp theo mục tiêu.

**Câu 4.** Đặc điểm nổi bật của inspection là gì?

**Đáp án:** Quy trình chính thức, vai trò rõ, chuẩn bị cá nhân, ghi nhận phát hiện và theo dõi xử lý có hệ thống.

**Câu 5.** Một reviewer không thích cách đặt tên biến nhưng mã vẫn đáp ứng quy ước và không gây khó hiểu. Đây có chắc là defect không?

**Đáp án:** Không. Có thể là đề xuất cải thiện. Cần có căn cứ hoặc tiêu chí để phân loại thành defect.

**Câu 6.** Nếu tác giả không đồng ý một phát hiện thì xử lý thế nào?

**Đáp án:** Đối chiếu căn cứ, vị trí và bằng chứng; làm rõ bất đồng; ghi quyết định và người có thẩm quyền. Không đóng phát hiện chỉ vì bất đồng chưa được giải quyết.

**Câu 7.** Inspection có phải luôn tốt hơn informal review?

**Đáp án:** Không. Inspection phù hợp khi cần quy trình và bằng chứng chính thức; informal review có thể hiệu quả hơn cho thay đổi nhỏ và phản hồi nhanh. Chọn theo rủi ro và mục tiêu.

**Câu 8.** Review test case có thay thế chạy test case không?

**Đáp án:** Không. Review có thể phát hiện test thiếu hoặc sai thiết kế; thực thi vẫn cần để quan sát hành vi của phần mềm.

## 14. Tổng kết

Review là một kỹ thuật kiểm thử tĩnh quan trọng, giúp phát hiện vấn đề và cải thiện sản phẩm công việc trước hoặc trong quá trình phát triển:

- **Informal review** linh hoạt, nhanh, phù hợp phản hồi thường xuyên.
- **Walkthrough** do tác giả dẫn dắt, hữu ích để giải thích, chia sẻ kiến thức và làm rõ luồng.
- **Technical review** sử dụng chuyên môn để đánh giá tính đúng kỹ thuật, thiết kế, tiêu chuẩn và rủi ro.
- **Inspection** có mức chính thức cao, vai trò và quy trình rõ, phát hiện được ghi nhận và theo dõi có hệ thống.
- Vai trò thường gồm tác giả, moderator/facilitator, reviewer, người ghi nhận và người quản lý quyết định; cách phân công tùy hình thức.
- Một quy trình review hiệu quả cần mục tiêu, phạm vi, căn cứ, chuẩn bị cá nhân phù hợp, ghi nhận rõ và theo dõi xử lý.
- Phát hiện cần phân biệt defect, câu hỏi, rủi ro và đề xuất; mô tả dựa trên vị trí, căn cứ và ảnh hưởng, không quy trách nhiệm cá nhân.
- Chọn mức review theo rủi ro, độ phức tạp, chuyên môn và nhu cầu truy vết. Review bổ sung cho kiểm thử động, không thay thế việc chạy phần mềm khi cần xác nhận hành vi.

**Nguyên tắc thực hành:** review tốt không phải là cuộc họp có nhiều người hoặc nhiều comment. Đó là hoạt động có mục tiêu rõ, người tham gia phù hợp, nhận xét dựa trên căn cứ và phát hiện được xử lý. Khi kết hợp review tĩnh với kiểm thử động, nhóm có thêm bằng chứng để đánh giá chất lượng phần mềm một cách toàn diện hơn.
