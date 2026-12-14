# Phân biệt tiêu chí chấp nhận tính năng với tiêu chí kết thúc kiểm thử

Một tính năng nộp bài có thể đáp ứng mọi điều kiện nghiệp vụ đã viết: nhận đúng tệp, lưu bản nộp, trả mã xác nhận và không cho nộp quá hạn. Tuy nhiên, đội kiểm thử vẫn có thể chưa chạy xong các trường hợp quan trọng, còn một bài kiểm tra phân quyền đang bị chặn và chưa đánh giá được rủi ro mất dữ liệu khi dịch vụ lưu trữ timeout. Vậy tính năng đã **đạt yêu cầu chấp nhận** chưa? Và hoạt động kiểm thử đã **đủ điều kiện kết thúc** chưa? Đây là hai quyết định khác nhau, cần hai loại tiêu chí khác nhau.

**Tiêu chí chấp nhận tính năng** (*feature acceptance criteria*) mô tả những điều kiện mà một tính năng hoặc hạng mục sản phẩm phải thỏa để được xem là đáp ứng nhu cầu và yêu cầu đã thống nhất. **Tiêu chí kết thúc kiểm thử** (*test completion criteria*, thường được gọi là *exit criteria*) mô tả bằng chứng và điều kiện cần đạt để kết thúc một hoạt động, cấp độ, giai đoạn hoặc chu kỳ kiểm thử trong phạm vi xác định.

Bài học thuộc chương **Yêu cầu và tiêu chí** của module **VALIDATION_TESTING_FUNDAMENTALS**. Phân biệt hai loại tiêu chí giúp nhóm tránh hai kết luận sai thường gặp: “test đã xanh nên tính năng chắc chắn đáp ứng nhu cầu” và “tính năng đã có vẻ đúng nên có thể kết thúc kiểm thử”. Người học sẽ nối yêu cầu với oracle, test case, kết quả thực thi, defect, rủi ro còn lại và quyết định phát hành.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích mục đích, phạm vi, thời điểm sử dụng và người có thẩm quyền xác nhận của **tiêu chí chấp nhận tính năng** và **tiêu chí kết thúc kiểm thử**.
2. Phân biệt hai loại tiêu chí với **acceptance testing, entry criteria, Definition of Done, release criteria** và điều kiện đóng một defect.
3. Viết tiêu chí chấp nhận tính năng cụ thể, quan sát được và có thể chuyển thành test case/oracle.
4. Xây dựng tiêu chí kết thúc kiểm thử dựa trên mức bao phủ, kết quả chạy, defect, rủi ro, môi trường và chất lượng bằng chứng.
5. Áp dụng hai loại tiêu chí vào một tính năng xuyên suốt, biết xử lý trường hợp tiêu chí chấp nhận đã đạt nhưng kiểm thử chưa đủ hoặc kiểm thử đã kết thúc nhưng tính năng chưa được chấp nhận.
6. Báo cáo rõ phạm vi, ngoại lệ, rủi ro còn lại và người chịu trách nhiệm khi đưa ra quyết định.

## 1. Hai câu hỏi, hai mục đích

### 1.1. Tiêu chí chấp nhận tính năng trả lời: “Tính năng phải đáp ứng điều gì?”

**Tiêu chí chấp nhận (acceptance criteria)** là các điều kiện được thống nhất để xác định một tính năng, user story hoặc hạng mục sản phẩm có đáp ứng kỳ vọng của bên liên quan hay không. Chúng thường được diễn đạt theo ngôn ngữ nghiệp vụ/người dùng và có thể bao gồm cả chức năng lẫn thuộc tính chất lượng.

Ví dụ, với tính năng nộp bài:

- Học viên đủ quyền có thể nộp tệp PDF hợp lệ trước hạn.
- Hệ thống chỉ hiển thị “Đã nộp thành công” sau khi server lưu bản nộp.
- Học viên có thể xem thông tin bản nộp của chính mình.
- Tệp vượt giới hạn dung lượng bị từ chối theo quy tắc đã chốt.

Những điều này mô tả **hành vi và kết quả mà sản phẩm phải cung cấp**. Chúng trở thành căn cứ để thiết kế test condition, test case, review và đánh giá chấp nhận.

### 1.2. Tiêu chí kết thúc kiểm thử trả lời: “Đã có đủ bằng chứng để kết thúc hoạt động kiểm thử này chưa?”

**Tiêu chí kết thúc kiểm thử (test completion/exit criteria)** là tập điều kiện được dùng để quyết định một phạm vi kiểm thử đã đạt mức hoàn thành có thể chấp nhận hay chưa. Chúng có thể xét:

- Các điều kiện/rủi ro quan trọng đã có test case và được thực thi đến đâu.
- Kết quả PASS, FAIL, BLOCKED, INCONCLUSIVE và độ tin cậy của kết quả.
- Defect còn mở, mức nghiêm trọng, tác động và phương án xử lý.
- Các yêu cầu kiểm thử, môi trường, dữ liệu, công cụ và bằng chứng có đủ tin cậy không.
- Những rủi ro chưa được kiểm chứng có được công bố và chấp thuận đúng thẩm quyền không.

Ví dụ, trước khi kết thúc vòng system test của luồng nộp bài, nhóm quy định: các điều kiện ưu tiên cao phải có kết quả hợp lệ; các kịch bản mất dữ liệu, sai quyền và xác nhận thành công giả phải được kiểm chứng; không còn defect nghiêm trọng chưa có quyết định xử lý; mọi ca BLOCKED phải có lý do, chủ sở hữu và quyết định tiếp theo.

Các điều kiện này đánh giá **mức độ đầy đủ và đáng tin của hoạt động kiểm thử** trong phạm vi đã chọn. Chúng không tự thay thế yêu cầu mà tính năng phải đáp ứng.

### 1.3. Bảng so sánh trực tiếp

| Góc nhìn | Tiêu chí chấp nhận tính năng | Tiêu chí kết thúc kiểm thử |
| --- | --- | --- |
| Câu hỏi | Tính năng có đáp ứng yêu cầu và nhu cầu đã thống nhất không? | Hoạt động kiểm thử có đủ bằng chứng và điều kiện để kết thúc không? |
| Đối tượng đánh giá | Hành vi, kết quả và chất lượng của tính năng/sản phẩm | Mức hoàn thành, bao phủ và độ tin cậy của hoạt động kiểm thử |
| Phạm vi | Một feature, user story, yêu cầu hoặc hạng mục sản phẩm | Một test cycle, test level, test phase, release test hoặc phạm vi được xác định |
| Nội dung | Quy tắc nghiệp vụ, dữ liệu, quyền, kết quả, trải nghiệm, chất lượng | Test condition đã bao phủ, ca đã chạy, kết quả, defect, môi trường, rủi ro |
| Nguồn căn cứ | Nhu cầu người dùng, yêu cầu, hợp đồng, quy tắc nghiệp vụ, mục tiêu chất lượng | Test plan/strategy, risk assessment, yêu cầu chất lượng, nguồn lực và chính sách dự án |
| Thời điểm | Được làm rõ khi xác định và phát triển tính năng; dùng trong review và nghiệm thu | Được lập kế hoạch trước kiểm thử, rà soát trong quá trình và đánh giá khi kết thúc |
| Người đề xuất/chốt | Product owner, đại diện nghiệp vụ, người dùng liên quan và nhóm kỹ thuật theo cơ chế dự án | Test manager/QA lead và các bên liên quan theo kế hoạch, quyền quyết định và chính sách dự án |
| Kết quả | Tính năng đạt/chưa đạt tiêu chí chấp nhận | Phạm vi kiểm thử hoàn tất/chưa hoàn tất hoặc kết thúc có ngoại lệ được ghi nhận |
| Ví dụ | Không xác nhận nộp thành công nếu chưa lưu bản nộp | Các kịch bản lưu thất bại, retry và quyền đã được chạy, có evidence; defect còn lại được đánh giá |

**Cách nhớ:** tiêu chí chấp nhận nói về **đích đến của sản phẩm**; tiêu chí kết thúc nói về **mức độ sẵn sàng kết luận sau kiểm thử**. Hai loại có liên hệ chặt chẽ nhưng không thể thay thế cho nhau.

## 2. Vì sao không nên dùng một loại tiêu chí thay cho loại kia?

Có bốn tình huống dễ gây nhầm:

| Tình huống | Tiêu chí chấp nhận tính năng | Tiêu chí kết thúc kiểm thử | Ý nghĩa |
| --- | --- | --- | --- |
| **A. Tính năng đạt, kiểm thử chưa đủ** | Các ca đã chạy đều phù hợp; chưa thấy sai lệch theo các tiêu chí được kiểm tra | Còn ca rủi ro cao chưa chạy hoặc bị BLOCKED | Chưa thể kết thúc kiểm thử nếu thiếu bằng chứng bắt buộc |
| **B. Kiểm thử đã kết thúc, tính năng chưa đạt** | Có một hay nhiều tiêu chí không thỏa, defect được xác minh | Phạm vi test đã chạy đủ, defect được phân loại và báo cáo; chu kỳ kết thúc theo kế hoạch | Kết thúc kiểm thử không đồng nghĩa chấp nhận tính năng |
| **C. Cả hai cùng đạt** | Có bằng chứng phù hợp cho các tiêu chí chấp nhận | Đạt điều kiện bao phủ, kết quả, defect và báo cáo theo kế hoạch | Có cơ sở tốt hơn để đưa ra quyết định tiếp theo |
| **D. Cả hai đều chưa đạt** | Tính năng còn sai lệch hoặc thiếu yêu cầu | Chưa chạy đủ, môi trường không ổn định hoặc evidence chưa đáng tin | Cần tiếp tục làm rõ, sửa hoặc khôi phục điều kiện kiểm thử |

Ví dụ tình huống A: hệ thống nộp bài đúng tệp, đúng hạn trong các ca đã chạy, nhưng chưa thử quyền truy cập giữa hai học viên. Không thể dùng việc các ca chức năng PASS để kết luận phạm vi kiểm thử đã hoàn tất nếu quyền riêng tư là rủi ro trọng yếu trong kế hoạch.

Ví dụ tình huống B: nhóm đã chạy đầy đủ bộ test, phát hiện lỗi server báo “Đã nộp” dù không lưu dữ liệu, ghi nhận defect, báo cáo rủi ro và kết thúc vòng test theo kế hoạch. **Hoạt động kiểm thử có thể đã kết thúc**, nhưng tính năng vẫn chưa đạt tiêu chí chấp nhận và chưa nên được coi là sẵn sàng phát hành.

## 3. Tiêu chí chấp nhận tính năng: viết từ nhu cầu đến oracle

Một tiêu chí tốt cần giúp các bên hiểu giống nhau về **hành vi đúng**, có thể đánh giá bằng bằng chứng và đủ rõ để thiết kế kiểm thử.

### 3.1. Những đặc điểm của tiêu chí chấp nhận hữu ích

1. **Cụ thể:** nêu đối tượng, trạng thái, điều kiện và kết quả, tránh từ chung chung như “nhanh”, “dễ dùng”, “an toàn” nếu không có định nghĩa đi kèm.
2. **Có thể quan sát/kiểm chứng:** xác định bằng chứng nào cho thấy tiêu chí đạt; không chỉ diễn đạt ý định.
3. **Phù hợp nhu cầu:** gắn với nhiệm vụ và giá trị người dùng cần đạt, không chỉ mô tả nút hoặc cách triển khai.
4. **Không mâu thuẫn:** nhất quán với các yêu cầu, quy tắc và hợp đồng khác; nếu có ngoại lệ, phải chỉ rõ.
5. **Đủ ranh giới:** nói rõ phạm vi, quyền, dữ liệu, trạng thái, điều kiện biên hoặc phụ thuộc có ảnh hưởng.
6. **Có nguồn và người xác nhận:** biết ai phê duyệt, phiên bản nào là căn cứ hiện hành.
7. **Có thể chia thành phép thử:** từ tiêu chí có thể xác định test condition, ca, expected và điểm quan sát.

### 3.2. Từ câu mơ hồ sang tiêu chí kiểm chứng được

| Cách viết yếu | Vấn đề | Ví dụ cải thiện (khi nghiệp vụ đã phê duyệt) |
| --- | --- | --- |
| “Upload phải nhanh” | Không có tải, ngưỡng, thời điểm đo | “Ở cấu hình môi trường X và tải Y, P95 thời gian từ lúc server nhận request đến lúc trả phản hồi hoàn tất không vượt T giây.” |
| “Người dùng không được xem bài người khác” | Chưa nêu ranh giới và hành vi khi trái quyền | “Tài khoản A không sở hữu submission của B không được nhận nội dung tệp hoặc metadata bị bảo vệ khi gọi API truy xuất ID của B.” |
| “Báo thành công khi nộp xong” | “Xong” chưa được định nghĩa | “Chỉ trả trạng thái SUBMITTED và submissionId sau khi bản nộp đã được lưu bền vững theo cơ chế đã thống nhất.” |
| “Chấp nhận PDF 20 MB” | Đơn vị MB/MiB và biên không rõ | “Chấp nhận PDF có kích thước không vượt quá 20 MiB (20 × 1.024 × 1.024 byte); từ chối tệp vượt ngưỡng.” |
| “Nộp đúng hạn” | Múi giờ, mốc nhận, dấu bằng chưa rõ | “Dùng timestamp máy chủ ghi nhận bản nộp; chấp nhận nếu thời điểm không muộn hơn deadline UTC+07:00 đã lưu cho bài.” |

Các câu cải thiện là ví dụ. Ngưỡng T, tải Y, cách lưu bền vững, chính sách quyền và cách xác định PDF phải được chủ sở hữu yêu cầu xác nhận; không tự điền giá trị chưa được thống nhất.

### 3.3. Dùng Given–When–Then để làm rõ hành vi

Một cấu trúc thường dùng:

- **Given:** bối cảnh, dữ liệu, quyền và trạng thái ban đầu.
- **When:** hành động hoặc sự kiện xảy ra.
- **Then:** kết quả có thể quan sát và những bất biến phải được giữ.

Ví dụ:

~~~gherkin
Feature: Nộp bài tập

Scenario: Học viên nộp PDF hợp lệ trước hạn
  Given học viên đang ACTIVE và có quyền nộp bài
  And bài tập còn hạn nhận bài
  And tệp PDF hợp lệ không vượt giới hạn đã cấu hình
  When học viên gửi tệp và server lưu bản nộp thành công
  Then hệ thống trả trạng thái SUBMITTED cùng submissionId
  And học viên có thể xem thông tin bản nộp của chính mình

Scenario: Không xác nhận thành công khi lưu thất bại
  Given học viên có quyền nộp bài và tệp hợp lệ
  When dịch vụ lưu trữ không thể lưu bản nộp
  Then hệ thống không trả trạng thái SUBMITTED cho bản ghi chưa lưu
  And phản hồi cho biết thao tác chưa hoàn tất theo hợp đồng lỗi
~~~

Scenario thứ hai vẫn cần định nghĩa mã lỗi hoặc trạng thái phục hồi nếu dự án yêu cầu. Nhưng quy tắc cốt lõi **không xác nhận thành công khi chưa lưu** đã đủ để phát hiện một failure nghiêm trọng.

### 3.4. Tiêu chí chấp nhận không phải danh sách mọi test case

Một tiêu chí có thể được kiểm tra bằng nhiều ca: trường hợp bình thường, biên, trường hợp âm, quyền, retry và lỗi phụ thuộc. Ngược lại, một ca tích hợp có thể cung cấp bằng chứng cho nhiều tiêu chí. Vì vậy:

- Tiêu chí mô tả **kết quả/hành vi phải đạt**.
- Test condition phân rã **khía cạnh cần kiểm tra**.
- Test case cụ thể hóa **dữ liệu, trạng thái, hành động và expected**.
- Test procedure tổ chức **cách thực thi, thu bằng chứng và dọn dẹp**.

Không nên nhồi hàng chục bước thao tác vào acceptance criteria. Khi tiêu chí quá chi tiết theo cách triển khai, nhóm có thể bỏ lỡ giải pháp tốt hơn nhưng vẫn đáp ứng mục tiêu. Hãy giữ tiêu chí tập trung vào **hành vi và kết quả**, còn cách thực thi nằm trong thiết kế và tài liệu kiểm thử.

## 4. Tiêu chí kết thúc kiểm thử: định nghĩa đủ bằng chứng trong một phạm vi

Tiêu chí kết thúc cần được thiết kế dựa trên **mục tiêu test level/cycle**, độ rủi ro, nguồn lực và mức độ bằng chứng cần thiết. Không có một bộ phần trăm hoặc số defect áp dụng đúng cho mọi dự án.

### 4.1. Các nhóm tiêu chí kết thúc thường gặp

| Nhóm | Câu hỏi | Ví dụ tiêu chí |
| --- | --- | --- |
| **Bao phủ yêu cầu/điều kiện/rủi ro** | Những điều quan trọng nào đã được kiểm tra? | Tất cả test condition ưu tiên cao có ít nhất một ca hợp lệ và kết quả được ghi |
| **Thực thi** | Các ca bắt buộc đã chạy chưa? | Các ca bắt buộc trong phạm vi release đã thực thi; ca bị chặn được xử lý theo quy tắc |
| **Kết quả** | Có bao nhiêu PASS/FAIL/BLOCKED/INCONCLUSIVE? | Không còn ca critical chưa có kết luận; tỷ lệ thực thi tối thiểu theo kế hoạch |
| **Defect** | Lỗi còn mở có mức nào, tác động gì? | Không còn defect severity tới hạn chưa có quyết định; defect còn lại có owner và phương án |
| **Môi trường và dữ liệu** | Kết quả có đáng tin và tái hiện được không? | Build, cấu hình, dữ liệu, phụ thuộc phù hợp; lỗi môi trường không làm vô hiệu kết quả |
| **Bằng chứng/báo cáo** | Có thể kiểm tra lại kết luận không? | Log, test run, trace, liên kết yêu cầu/defect và báo cáo được lưu |
| **Rủi ro còn lại** | Những gì chưa được kiểm chứng có được công khai không? | Rủi ro ưu tiên cao chưa thử được có đánh giá và quyết định chấp nhận/escalate |
| **Điều kiện vận hành/chuyển giao** | Bên tiếp nhận có thể vận hành và hỗ trợ không? | Cảnh báo, rollback, hướng dẫn hỗ trợ và quyền vận hành đã sẵn sàng nếu thuộc phạm vi |

Không phải mọi test cycle đều cần mọi nhóm. Ví dụ unit test kết thúc không cần tiêu chí UAT người dùng; security test chuyên biệt cần cách đánh giá lỗ hổng và bằng chứng riêng. Tiêu chí phải **phù hợp với mục tiêu và phạm vi được công bố**.

### 4.2. Viết tiêu chí kết thúc theo cách đo được

Yếu:

> “Test phải chạy đủ và không còn lỗi nghiêm trọng.”

Điểm chưa rõ:

- “Đủ” là toàn bộ ca hay các ca ưu tiên cao?
- “Lỗi nghiêm trọng” theo thang severity nào, ai phân loại?
- Defect đã biết nhưng có biện pháp giảm thiểu thì xử lý ra sao?
- Ca BLOCKED có được tính là đã thực thi?
- Rủi ro chưa kiểm tra có ai chấp thuận không?

Ví dụ cụ thể hơn cho **vòng system test release R**:

1. Tất cả test condition có mức ưu tiên **Critical/High** theo risk register đã được ánh xạ tới ca kiểm thử; mỗi ca bắt buộc có kết quả hợp lệ trên build được chỉ định.
2. Các ca liên quan **mất bản nộp, xác nhận thành công giả và truy cập trái quyền** đã được chạy trong môi trường phù hợp; không có kết quả BLOCKED/INCONCLUSIVE chưa có quyết định xử lý.
3. Không còn defect mức **Critical** mở. Defect High còn lại phải có phân tích tác động, biện pháp giảm thiểu, owner và quyết định chấp thuận của người có thẩm quyền trước khi kết thúc.
4. Tất cả test FAIL đã có issue hoặc quyết định phân loại kèm bằng chứng; không tự đổi expected để làm xanh kết quả.
5. Build, cấu hình, dữ liệu và môi trường đã được ghi nhận; những ca chạy trên môi trường mô phỏng được đánh dấu rõ.
6. Báo cáo tổng hợp nêu tỷ lệ thực thi, kết quả theo condition/risk, ca bị chặn, defect mở và rủi ro còn lại.

Các mức Critical/High là **ví dụ về thang phân loại của một tổ chức giả định**. Dự án thực phải định nghĩa thang severity/priority và quyền chấp thuận; tiêu chí không nên dùng từ chung chung mà không có quy tắc.

### 4.3. Phạm vi của test completion criteria phải được ghi rõ

“Đã kết thúc kiểm thử” là câu chưa đủ thông tin nếu không biết:

- Kết thúc **unit test**, **integration test**, **system test**, **UAT**, một sprint test hay toàn bộ release test?
- Trên build, cấu hình và môi trường nào?
- Bao gồm các nhóm người dùng/thiết bị/tải nào?
- Những condition nào nằm ngoài phạm vi?
- Có ngoại lệ hoặc chấp nhận rủi ro nào?

Ví dụ “Unit test của mô-đun upload đã kết thúc trên commit C” không đồng nghĩa “toàn bộ tính năng nộp bài đã đủ điều kiện phát hành”. Báo cáo phải giữ nguyên ranh giới này.

## 5. Phân biệt các khái niệm thường bị gọi chung là “tiêu chí”

Ngoài hai loại chính, có những khái niệm liên quan nhưng có vai trò riêng.

| Khái niệm | Mục đích | Ví dụ |
| --- | --- | --- |
| **Acceptance criteria** | Định nghĩa điều kiện để feature/story được xem là đáp ứng mong đợi | Tệp hợp lệ được lưu và trả ID |
| **Acceptance testing** | Hoạt động kiểm thử nhằm đánh giá khả năng chấp nhận của hệ thống/giải pháp | Đại diện nghiệp vụ chạy kịch bản nộp bài và xem kết quả |
| **Test completion/exit criteria** | Quy định khi nào một test activity/cycle có đủ điều kiện kết thúc | Rủi ro High đã kiểm tra, defect còn lại được xử lý theo chính sách |
| **Entry criteria** | Điều kiện cần có trước khi bắt đầu một test activity | Build triển khai được, môi trường hoạt động, dữ liệu và oracle sẵn sàng |
| **Definition of Done (DoD)** | Thỏa thuận chung về những việc phải hoàn thành để một increment/hạng mục được coi là Done trong nhóm | Code review, test, tài liệu và tiêu chí chất lượng chung đã hoàn tất |
| **Release criteria** | Điều kiện để ra quyết định phát hành một bản sản phẩm | Kết quả test, rủi ro, vận hành, hỗ trợ và phê duyệt release |
| **Defect closure criteria** | Điều kiện để đóng một defect cụ thể | Bản sửa đã được xác minh, regression liên quan đạt và trạng thái issue được cập nhật |

### 5.1. Acceptance criteria không phải acceptance testing

**Acceptance criteria** là **điều kiện**. **Acceptance testing** là **hoạt động thực hiện phép kiểm tra** dựa trên những điều kiện ấy và các mục tiêu chấp nhận liên quan. Có acceptance criteria mà chưa chạy acceptance test thì chưa có bằng chứng thực thi; đã chạy acceptance test cũng có thể không đạt.

Ví dụ:

- Tiêu chí: học viên không thể xem bản nộp của người khác.
- Hoạt động acceptance test: đại diện nghiệp vụ/QA dùng hai tài khoản thử, gọi giao diện và API, xác minh nội dung không bị lộ.
- Kết quả: nếu dữ liệu của người khác vẫn hiển thị, acceptance test **không đạt**; đây không phải lý do sửa tiêu chí thành “được xem nếu biết ID”.

### 5.2. Entry criteria khác exit criteria

**Entry criteria** trả lời: *đã có đủ điều kiện để bắt đầu hoạt động kiểm thử chưa?* Ví dụ:

- Build được triển khai và xác định phiên bản.
- Môi trường, quyền truy cập và dữ liệu thử sẵn sàng.
- Căn cứ kiểm thử và oracle đã được duyệt.
- Các phụ thuộc cần thiết có trạng thái phù hợp.

**Exit criteria** trả lời: *hoạt động đã có đủ kết quả và bằng chứng để kết thúc chưa?* Ví dụ:

- Các ca bắt buộc đã chạy và có kết quả.
- Rủi ro/defect còn lại đã được đánh giá.
- Báo cáo và bằng chứng hoàn tất.

Nếu entry criteria không đạt, việc bắt đầu có thể bị hoãn hoặc thực hiện một phần với phạm vi giới hạn được công bố. Không nên ghi toàn bộ test là FAIL khi môi trường chưa sẵn sàng; cần phân biệt **BLOCKED** với failure của sản phẩm.

### 5.3. Definition of Done không tự động thay thế exit criteria

DoD thường là thỏa thuận chung của nhóm về chất lượng và công việc cần hoàn tất để một increment được xem là Done. Nó có thể chứa yêu cầu review, unit test, tích hợp, tài liệu, bảo mật hoặc khả năng vận hành.

Exit criteria cụ thể hơn cho **một hoạt động kiểm thử**. Một story có thể đạt DoD theo quy trình của nhóm nhưng release vẫn cần system test hoặc UAT. Ngược lại, test cycle có thể hoàn tất và báo cáo rủi ro, nhưng feature vẫn chưa đạt acceptance criteria nên chưa được chấp nhận.

### 5.4. Release criteria là quyết định rộng hơn

Quyết định phát hành có thể cần xem xét kết quả kiểm thử, mức rủi ro còn lại, khả năng hỗ trợ, giám sát, phương án rollback, cam kết kinh doanh và phê duyệt. Vì vậy:

> **Test completion criteria đạt** không tự động có nghĩa **release được phép**.

Đơn vị chịu trách nhiệm phát hành cần quyết định dựa trên chính sách và thẩm quyền đã thống nhất, không giao ngầm quyết định chấp nhận rủi ro cho người thực thi test.

## 6. Ví dụ xuyên suốt: tính năng nộp bài trực tuyến

Giả sử nền tảng học trực tuyến bổ sung luồng nộp PDF. Nhóm thống nhất những yêu cầu **minh họa** sau:

**REQ-SUB-01:** Học viên ACTIVE có quyền nộp tệp PDF hợp lệ có kích thước không vượt quá **20 MiB (20 × 1.024 × 1.024 byte)** khi bài tập còn hạn.

**REQ-SUB-02:** Hệ thống chỉ hiển thị trạng thái **SUBMITTED** và trả submissionId sau khi bản nộp được lưu thành công theo cơ chế đã thiết kế.

**REQ-SUB-03:** Học viên chỉ xem được bản nộp của chính mình; người có vai trò giảng viên phù hợp có thể xem bài thuộc lớp được phân công.

**REQ-SUB-04:** Nếu client gửi lại cùng yêu cầu theo khóa idempotency hợp lệ sau khi không nhận được phản hồi, hệ thống không tạo bản nộp trùng.

**REQ-SUB-05:** Thời điểm ghi nhận trên server không muộn hơn deadline theo múi giờ đã xác định thì bài được xem là nộp đúng hạn.

Những yêu cầu này là **căn cứ của ví dụ học tập**, không phải hợp đồng chung cho mọi hệ thống. Các chi tiết như mã lỗi upload, quy tắc làm tròn thời gian dưới giây, xử lý cùng khóa nhưng khác nội dung cần được quy định riêng nếu thuộc phạm vi.

### 6.1. Tiêu chí chấp nhận tính năng

| ID | Tiêu chí chấp nhận minh họa | Bằng chứng phù hợp |
| --- | --- | --- |
| **AC-SUB-01** | Học viên ACTIVE có quyền nộp PDF hợp lệ không vượt 20 MiB khi bài còn hạn; sau khi lưu thành công, có submissionId và trạng thái SUBMITTED | Response, ID, timestamp và bản ghi lưu; UI hiển thị trạng thái tương ứng |
| **AC-SUB-02** | Không hiển thị SUBMITTED khi bản nộp chưa được lưu thành công | Mô phỏng lỗi lưu; so response/UI với dữ liệu lưu |
| **AC-SUB-03** | Học viên A không đọc được nội dung bản nộp của B; giảng viên chỉ xem được bài thuộc phạm vi quyền | API/UI test với hai học viên và vai trò giảng viên |
| **AC-SUB-04** | Gửi lại cùng yêu cầu với khóa idempotency hợp lệ không tạo thêm bản ghi | Hai response và số bản ghi/ID cuối |
| **AC-SUB-05** | Bài được ghi nhận không muộn hơn deadline hợp lệ được chấp nhận theo quy tắc thời gian đã chốt | Unit/API test có đồng hồ kiểm soát và timestamp server |

Đây là **tiêu chí cho tính năng**, không phải tiêu chí kết thúc system test. AC-SUB-03 nêu hành vi quyền cần đạt; nó chưa quy định cần chạy bao nhiêu ca, trên bao nhiêu build hoặc cần bao phủ những vai trò khác nào trong toàn hệ thống.

### 6.2. Chuyển acceptance criteria thành test condition và test case

| AC | Test condition | Test case minh họa |
| --- | --- | --- |
| AC-SUB-01 | Kích thước, loại tệp, quyền, lưu và xác nhận | TC: PDF ngay dưới/đúng/trên 20 MiB; tài khoản ACTIVE; kiểm ID và bản ghi |
| AC-SUB-02 | Trạng thái sau lưu thất bại/timeout | TC: storage trả timeout; không trả SUBMITTED khi chưa có bản ghi |
| AC-SUB-03 | Phân quyền theo chủ sở hữu/vai trò | TC: A truy cập ID của B; giảng viên lớp khác truy cập; đối chiếu dữ liệu |
| AC-SUB-04 | Retry sau khi server đã lưu nhưng response thất lạc | TC: gửi lại cùng khóa; kiểm cùng ID, không sinh bản ghi thứ hai |
| AC-SUB-05 | Mốc deadline và múi giờ | TC: ngay trước, đúng mốc, ngay sau; đối chiếu timestamp server |

Mỗi AC có thể tạo nhiều condition và nhiều ca. Nếu test case PASS ở một điều kiện, điều đó chỉ chứng minh **tình huống đã chạy** trong phạm vi bằng chứng; không có nghĩa mọi tình huống của AC đã được bao phủ.

### 6.3. Ví dụ tiêu chí kết thúc system test cho release R

Giả sử nhóm QA lập kế hoạch system test cho release R. Sau khi đánh giá rủi ro, nhóm thống nhất **tiêu chí kết thúc minh họa**:

1. **Bao phủ rủi ro:** tất cả test condition Critical/High trong risk register đã được liên kết tới test case và có kết quả hợp lệ trên build R; các condition về mất dữ liệu, xác nhận thành công giả, truy cập trái quyền và retry trùng được chạy.
2. **Thực thi:** 100% test case được đánh dấu bắt buộc cho release đã được thực thi; ca bị BLOCKED hoặc INCONCLUSIVE không được tính là PASS và phải có quyết định bằng văn bản về việc bổ sung điều kiện, giảm phạm vi hoặc chấp nhận rủi ro theo thẩm quyền.
3. **Kết quả:** không còn test FAIL Critical chưa xử lý; các test FAIL còn lại đã được liên kết defect hoặc được xác định là vấn đề test/requirement với lý do và bằng chứng.
4. **Defect:** không còn defect Critical mở; defect High mở phải có phân tích ảnh hưởng, workaround nếu có, người phụ trách, thời hạn và phê duyệt ngoại lệ.
5. **Môi trường:** build, cấu hình, dữ liệu, phiên bản phụ thuộc và môi trường thực thi đã được ghi lại; những bài chạy với mock/stub được phân biệt với bài chạy phụ thuộc thật.
6. **Bằng chứng:** mọi kết quả quan trọng có expected/actual, test run ID, liên kết requirement/AC, log/trace hoặc bằng chứng tương ứng.
7. **Báo cáo rủi ro:** các rủi ro High chưa kiểm chứng, hạn chế mẫu thiết bị/mạng và những ngoại lệ được nêu rõ; người có thẩm quyền đã xem xét.

Các con số 100%, phân loại Critical/High và cách xử lý defect ở trên là **quy ước giả định của ví dụ**, không phải ngưỡng bắt buộc của ngành. Dự án cần định nghĩa rõ thang rủi ro, cách đánh dấu bắt buộc, ai được chấp nhận ngoại lệ và bằng chứng nào đủ.

### 6.4. Đánh giá cùng lúc hai loại tiêu chí

Giả sử kết quả sau vòng system test:

| Nội dung | Kết quả | Đánh giá theo acceptance criteria | Đánh giá theo test completion criteria |
| --- | --- | --- | --- |
| PDF hợp lệ được lưu và trả ID | PASS | AC-SUB-01 có bằng chứng trong các ca đã chạy | Đã thực thi một phần condition tương ứng |
| Storage timeout nhưng UI báo SUBMITTED | FAIL, có defect | AC-SUB-02 **chưa đạt** | Có test FAIL; cần xử lý theo quy tắc defect/exit |
| A đọc được bài của B | FAIL, có defect nghiêm trọng | AC-SUB-03 **chưa đạt** | Rủi ro quyền ưu tiên cao chưa được xử lý |
| Retry cùng khóa không tạo trùng | PASS trên một tình huống | Có bằng chứng cho ca cụ thể | Cần xem xét liệu các trường hợp retry bắt buộc đã chạy đủ |
| Deadline đúng mốc | PASS ở unit, chưa có API/E2E | Có bằng chứng logic hẹp, chưa chứng minh tích hợp đầy đủ | Condition liên quan vẫn chưa đủ bằng chứng theo kế hoạch |

**Kết luận:** tính năng **chưa đạt tiêu chí chấp nhận** vì AC-SUB-02 và AC-SUB-03 có failure đã xác minh. Đồng thời, **test completion criteria chưa đạt** nếu các condition bắt buộc về quyền, trạng thái lưu và deadline tích hợp còn thiếu bằng chứng hoặc defect Critical/High chưa có quyết định. Không được ghi “hoàn tất kiểm thử” chỉ vì đã chạy hết số ca ban đầu nếu những ca đó không bao phủ rủi ro đã nhận diện.

### 6.5. Trường hợp kiểm thử đã kết thúc nhưng feature vẫn không được chấp nhận

Sau khi nhóm hoàn thành toàn bộ test case theo kế hoạch, báo cáo đầy đủ các failure, phân loại defect, đánh giá rủi ro còn lại và bàn giao kết quả, **vòng system test có thể được kết thúc** theo tiêu chí đã thống nhất. Tuy nhiên, nếu lỗi lộ dữ liệu vẫn tồn tại và AC-SUB-03 chưa đạt, feature **không được coi là đã chấp nhận**.

Việc đóng test cycle giúp báo cáo rõ trạng thái thực tế và chuyển trách nhiệm quyết định tiếp theo; nó không xóa defect, không biến FAIL thành PASS và không tự cấp phép phát hành. Một vòng test mới có thể được mở sau khi sửa lỗi để kiểm chứng lại.

## 7. Xây dựng tiêu chí kết thúc phù hợp từng cấp độ và loại kiểm thử

Tiêu chí kết thúc phải phản ánh **mục tiêu của hoạt động**. Không nên dùng cùng một checklist cho unit test, performance test, UAT và security test.

| Hoạt động | Ví dụ tiêu chí kết thúc phù hợp | Những điều không thể suy ra |
| --- | --- | --- |
| **Unit/component test** | Các ca bắt buộc cho logic thay đổi đã chạy; kết quả và coverage liên quan được ghi; test thất bại được xử lý | Không chứng minh tích hợp, cấu hình hay nhu cầu người dùng |
| **Integration/API test** | Hợp đồng, trạng thái dữ liệu, lỗi phụ thuộc và quyền ở ranh giới đã kiểm tra theo phạm vi | Không chứng minh toàn bộ luồng UI hoặc khả năng sử dụng |
| **System/E2E test** | Các hành trình và rủi ro ưu tiên cao có kết quả hợp lệ trên build/môi trường xác định | Không chứng minh mọi tổ hợp thiết bị, dữ liệu, tải |
| **Security test** | Phạm vi tài sản/đường tấn công đã đánh giá; phát hiện được phân loại, báo cáo và có quyết định xử lý | Không chứng minh không tồn tại lỗ hổng ngoài phạm vi/kỹ thuật đã dùng |
| **Performance test** | Tải, thời lượng, môi trường và ngưỡng đã thống nhất; kết quả, phân vị và bottleneck được báo cáo | Không chứng minh mọi mô hình tải hoặc production luôn giống thử nghiệm |
| **Usability/validation** | Nhóm người dùng/bối cảnh xác định đã thực hiện nhiệm vụ; phát hiện, giới hạn mẫu và mục tiêu đã được báo cáo | Không tự suy rộng cho nhóm chưa tham gia |
| **UAT/acceptance test** | Kịch bản nghiệp vụ, tiêu chí chấp nhận và các vấn đề mở được đại diện có thẩm quyền đánh giá | Không tự động thay toàn bộ test kỹ thuật hoặc quyết định release |

Ví dụ với performance test, tiêu chí kết thúc có thể yêu cầu đã chạy tải đại diện, ghi P95/P99, tỷ lệ lỗi và tài nguyên; nhưng **ngưỡng chấp nhận** phải nằm trong căn cứ đã thống nhất. Nếu ngưỡng không được chốt, nhóm có thể kết thúc một đợt đo khám phá với báo cáo dữ liệu, nhưng không thể kết luận “đạt hiệu năng mục tiêu” chưa tồn tại.

## 8. Tiêu chí vào kiểm thử, kết thúc kiểm thử và quyết định phát hành

### 8.1. Ví dụ chuỗi cổng chất lượng

~~~mermaid
flowchart TD
    A["Yêu cầu và acceptance criteria được thống nhất"] --> B["Entry criteria: build, môi trường, dữ liệu, oracle sẵn sàng"]
    B --> C["Thực thi test theo condition và risk"]
    C --> D["Đánh giá exit / test completion criteria"]
    D --> E{"Đã đủ bằng chứng để kết thúc test cycle?"}
    E -- "Chưa" --> C
    E -- "Đã đạt hoặc ngoại lệ được ghi nhận" --> F["Báo cáo test, defect và rủi ro còn lại"]
    F --> G["Quyết định chấp nhận / release theo thẩm quyền"]
    G --> H["Theo dõi sau phát hành và phản hồi"]
~~~

Sơ đồ là một mô hình tham khảo. Một số nhóm thực hiện UAT song song system test; một số cổng kiểm thử có thể lặp qua từng sprint. Tuy vậy, cần giữ rõ **điều kiện bắt đầu**, **điều kiện kết thúc hoạt động kiểm thử** và **quyết định chấp nhận/phát hành**.

### 8.2. Khi entry criteria không đạt

Ví dụ:

- Build không khởi động được.
- Tài khoản thử thiếu quyền cần thiết.
- Cơ sở dữ liệu test không thể tạo fixture đúng.
- Hợp đồng yêu cầu còn mâu thuẫn, chưa có oracle.
- Môi trường không kết nối được phụ thuộc cần kiểm tra.

Trong những trường hợp này, test có thể **BLOCKED** hoặc chưa bắt đầu. Không nên tính ca chưa chạy là PASS; cũng không nên quy lỗi sản phẩm nếu chưa có bằng chứng thực thi hợp lệ. Nếu vẫn phải thực hiện một phần kiểm thử, cần công bố rõ phần nào khả thi và phần nào bị giới hạn.

### 8.3. Exit criteria đạt không đồng nghĩa release criteria đạt

Sau khi kết thúc system test, tổ chức có thể còn phải xem:

- Defect và rủi ro còn lại có nằm trong ngưỡng được chấp nhận không?
- Hỗ trợ, giám sát, backup/restore và rollback đã sẵn sàng chưa?
- Có nghĩa vụ bảo mật, quyền riêng tư hoặc tuân thủ nào cần phê duyệt riêng?
- Chủ sở hữu sản phẩm và người có thẩm quyền có chấp thuận bản release không?

Những điều này có thể nằm trong release criteria hoặc governance khác. Test team cung cấp **bằng chứng và đánh giá**, không tự nhận quyền chấp thuận rủi ro thay cho người chịu trách nhiệm.

## 9. Xử lý khi tiêu chí chưa rõ, xung đột hoặc thay đổi

### 9.1. Khi acceptance criteria mơ hồ

Ví dụ: “Hệ thống phải xử lý upload nhanh và ổn định.” Chưa có ngưỡng thời gian, tải, tỉ lệ lỗi hay môi trường. Người kiểm thử có thể:

1. Ghi nhận khoảng trống và hỏi người chịu trách nhiệm yêu cầu.
2. Thu số đo thăm dò để hỗ trợ thảo luận, đánh dấu rõ **exploratory**, chưa dùng như oracle chấp nhận.
3. Đề xuất tiêu chí có ngưỡng, mẫu tải, thời lượng và phương pháp đo.
4. Chỉ sau khi được thống nhất, chuyển tiêu chí thành test condition, ca và kết quả PASS/FAIL.

Không nên tự đặt P95 dưới hai giây rồi báo FAIL khi product chưa chấp thuận ngưỡng ấy.

### 9.2. Khi acceptance criteria xung đột

Giả sử một tiêu chí yêu cầu “chỉ lưu một bản nộp cuối cùng” nhưng tiêu chí khác cho phép “lưu mọi lần gửi để học viên khôi phục”. Hai quy tắc có thể mâu thuẫn nếu không phân biệt **bản hiện hành** với **lịch sử phiên bản**.

Hãy ghi rõ hai cách hiểu, hậu quả dữ liệu và câu hỏi cần quyết định. Product/BA và các bên liên quan phải thống nhất quy tắc, cập nhật nguồn căn cứ và phiên bản. Không chọn cách hiểu thuận tiện cho test để biến một yêu cầu mâu thuẫn thành PASS.

### 9.3. Khi yêu cầu thay đổi giữa vòng test

Nếu giới hạn tệp thay đổi từ 20 MiB lên 25 MiB:

- Cập nhật acceptance criteria và phiên bản căn cứ.
- Phân tích condition, ca, dữ liệu fixture và script bị ảnh hưởng.
- Kiểm tra các giá trị biên mới; không chỉ sửa con số trong assertion.
- Xác định các test run cũ thuộc baseline nào; không sửa lịch sử để trông như đã chạy theo yêu cầu mới.
- Đánh giá lại exit criteria: thay đổi có tạo rủi ro mới hoặc yêu cầu kiểm tra lại phạm vi nào?

### 9.4. Khi cần ngoại lệ với exit criteria

Đôi khi có ca không thể chạy do phụ thuộc bên thứ ba, hoặc còn defect chưa thể sửa trước mốc phát hành. Ngoại lệ cần:

- Mô tả tiêu chí nào chưa đạt và bằng chứng hiện có.
- Đánh giá hậu quả, khả năng xảy ra và phạm vi người dùng bị ảnh hưởng.
- Nêu biện pháp giảm thiểu, workaround, giám sát và kế hoạch khắc phục.
- Chỉ rõ người/nhóm có thẩm quyền chấp thuận, thời hạn và điều kiện rà soát.
- Không đổi trạng thái ca BLOCKED thành PASS hoặc xóa defect để đạt tỷ lệ.

**Chấp nhận rủi ro** là một quyết định có trách nhiệm; nó không có nghĩa rủi ro đã được loại bỏ. Nếu tiêu chí liên quan an toàn, bảo mật, pháp lý hoặc nghĩa vụ bắt buộc, quy trình ngoại lệ phải tuân theo cơ chế phù hợp, không được dùng một phép tính tỷ lệ để bỏ qua.

## 10. Đo mức hoàn thành kiểm thử: đọc số liệu đúng cách

Các con số giúp theo dõi tiến độ nhưng phải định nghĩa mẫu số và trạng thái rõ ràng.

### 10.1. Phân biệt trạng thái thực thi

| Trạng thái | Ý nghĩa | Có được tính là PASS? |
| --- | --- | --- |
| **PASS** | Actual đáp ứng tất cả expected bắt buộc trong điều kiện hợp lệ | Có |
| **FAIL** | Actual không đáp ứng oracle đáng tin trong điều kiện hợp lệ | Không |
| **BLOCKED** | Không thể thực hiện/kết thúc do thiếu điều kiện hoặc phụ thuộc | Không |
| **INCONCLUSIVE** | Có quan sát nhưng oracle hoặc bằng chứng chưa đủ kết luận | Không |
| **NOT RUN** | Chưa thực thi | Không |
| **SKIPPED/DEFERRED** | Được bỏ qua/hoãn theo quyết định có ghi nhận | Không; phải nêu lý do và người quyết định |

Tên trạng thái có thể khác theo công cụ, nhưng ý nghĩa cần nhất quán. **Không tính BLOCKED, INCONCLUSIVE hoặc NOT RUN vào số PASS.**

### 10.2. Ví dụ tính tỷ lệ thực thi và tỷ lệ PASS

Giả sử release R có **100 test case bắt buộc**:

- 80 PASS
- 5 FAIL
- 5 BLOCKED
- 3 INCONCLUSIVE
- 7 NOT RUN

Khi đó:

**Tỷ lệ đã thực thi** (theo quy ước tính các ca có kết quả PASS/FAIL/BLOCKED/INCONCLUSIVE):

\[
\frac{80+5+5+3}{100} \times 100\% = 93\%
\]

**Tỷ lệ PASS trên tổng số ca bắt buộc:**

\[
\frac{80}{100} \times 100\% = 80\%
\]

**Tỷ lệ PASS trên các ca đã thực thi** theo định nghĩa trên:

\[
\frac{80}{80+5+5+3} \times 100\% \approx 86{,}0\%
\]

Ba con số trả lời ba câu hỏi khác nhau. Tỷ lệ PASS trên số đã thực thi **không được che giấu** 7 ca chưa chạy hoặc 5 ca BLOCKED. Nếu các ca chưa chạy chính là những condition về quyền và mất dữ liệu có tác động cao, release vẫn có thể không đủ điều kiện dù tỷ lệ tổng trông cao.

### 10.3. Đo bao phủ theo condition và rủi ro

Ví dụ:

| Condition/rủi ro | Ca liên quan | Kết quả | Đánh giá |
| --- | --- | --- | --- |
| AC-SUB-01: lưu PDF hợp lệ | TC-01, TC-02 | PASS, PASS | Có bằng chứng cho biên đã chọn |
| AC-SUB-02: không xác nhận giả | TC-03 | FAIL | Tiêu chí chấp nhận chưa đạt |
| AC-SUB-03: quyền truy cập | TC-04, TC-05 | BLOCKED, NOT RUN | Rủi ro quyền chưa được kiểm chứng |
| AC-SUB-04: retry không trùng | TC-06 | PASS | Chỉ trong tình huống khóa và response đã mô tả |
| AC-SUB-05: deadline | TC-07, TC-08 | PASS, INCONCLUSIVE | Thiếu bằng chứng cho mốc tích hợp |

Báo cáo này chỉ ra **cần làm gì tiếp theo**. Không nên chỉ nói “5/5 AC có test case” vì có test case không đồng nghĩa đã chạy, và đã chạy không đồng nghĩa PASS.

### 10.4. Chỉ số bao phủ không tự quyết định chất lượng

Code coverage 90%, requirement coverage 100% hoặc test execution 100% đều không tự chứng minh sản phẩm không còn lỗi. Một test case có thể kiểm tra sai oracle; một requirement có thể được liên kết với test yếu; một test chạy trên mock không kiểm chứng phụ thuộc thật.

Hãy kết hợp:

- Bao phủ **yêu cầu và condition**.
- Bao phủ **rủi ro và dữ liệu biên**.
- Kết quả test và **độ tin cậy môi trường/oracle**.
- Defect mở, lịch sử lỗi và sự cố.
- Mức độ đại diện của validation với người dùng/bối cảnh.
- Những gì chưa kiểm tra và người chấp nhận rủi ro.

## 11. Ai xây dựng và ai phê duyệt từng loại tiêu chí?

Quyền hạn tùy mô hình tổ chức, nhưng cần phân định trách nhiệm:

| Vai trò | Đóng góp với acceptance criteria | Đóng góp với test completion criteria |
| --- | --- | --- |
| **Product owner/đại diện nghiệp vụ** | Chịu trách nhiệm làm rõ giá trị, quy tắc và chấp nhận nghiệp vụ | Tham gia thống nhất phạm vi và quyết định rủi ro còn lại theo thẩm quyền |
| **Business analyst** | Phân tích yêu cầu, ngoại lệ, ví dụ và tính nhất quán | Hỗ trợ truy vết condition/test và các khoảng trống yêu cầu |
| **QA/test lead** | Phản biện khả năng kiểm chứng, đề xuất ví dụ và oracle | Đề xuất mức bao phủ, kết quả, defect, môi trường và điều kiện kết thúc |
| **Developer/tech lead** | Đánh giá tính khả thi, hợp đồng và ràng buộc kỹ thuật | Cung cấp bằng chứng kỹ thuật, xử lý defect và đánh giá rủi ro triển khai |
| **UX/nghiên cứu người dùng** | Đóng góp nhu cầu, khả năng sử dụng và tiêu chí trải nghiệm | Cung cấp bằng chứng validation, nhóm người dùng và giới hạn mẫu |
| **Security/operations** | Đưa vào yêu cầu quyền, an toàn, quan sát và khả năng vận hành | Xác nhận kiểm tra chuyên biệt, ngoại lệ và điều kiện vận hành |
| **Release owner/người có thẩm quyền** | Không tự ý thay đổi tiêu chí nghiệp vụ đã duyệt | Quyết định release/rủi ro theo chính sách sau khi xem báo cáo |

Một người có thể kiêm nhiều vai trò trong nhóm nhỏ. Dù vậy, cần tránh tình huống người thực thi tự sửa acceptance criteria hoặc tự chấp thuận ngoại lệ rủi ro mà không có quyền tương ứng.

## 12. Mẫu tài liệu ngắn để nhóm áp dụng

### 12.1. Mẫu tiêu chí chấp nhận cho một feature

~~~text
Feature ID / tên:
Mục đích sử dụng:
Nhóm người dùng:
Nguồn yêu cầu và phiên bản:
Người xác nhận:

AC-01:
  Given:
  When:
  Then:
  Dữ liệu/biên quan trọng:
  Điểm quan sát/oracle:

AC-02:
  Given:
  When:
  Then:
  Dữ liệu/biên quan trọng:
  Điểm quan sát/oracle:

Ngoại lệ/câu hỏi còn mở:
Ràng buộc phi chức năng:
Liên kết risk/condition:
~~~

### 12.2. Mẫu tiêu chí kết thúc cho một test cycle

~~~text
Test cycle / phạm vi:
Build và môi trường:
Ngày bắt đầu/kết thúc:
Test basis và risk register:

1. Bao phủ:
   - Condition Critical/High bắt buộc:
   - Yêu cầu/thiết bị/tải/phụ thuộc trong phạm vi:

2. Thực thi và kết quả:
   - Tổng số ca bắt buộc:
   - PASS / FAIL / BLOCKED / INCONCLUSIVE / NOT RUN:
   - Cách tính tỷ lệ:

3. Defect:
   - Defect Critical/High còn mở:
   - Owner, workaround, hạn xử lý, phê duyệt:

4. Môi trường và bằng chứng:
   - Build/config/data/dependency:
   - Log, trace, test run và liên kết:

5. Rủi ro còn lại và ngoại lệ:
   - Điều chưa được kiểm chứng:
   - Tác động và biện pháp giảm thiểu:
   - Người chấp thuận:

Kết luận:
  Đạt / Chưa đạt / Kết thúc có ngoại lệ được chấp thuận
Người lập và người phê duyệt:
~~~

Đây là mẫu làm việc, không phải biểu mẫu bắt buộc. Điều quan trọng là **các điều kiện phải được định nghĩa trước khi cần quyết định**, không sửa chúng sau khi nhìn thấy kết quả chỉ để hợp thức hóa một kết luận mong muốn.

## 13. Bài tập thực hành: quyết định cho tính năng đăng ký lớp

Một nền tảng học tập bổ sung tính năng đăng ký lớp học. Quy tắc nghiệp vụ giả định:

- Mỗi lớp có tối đa **30 học viên ở trạng thái CONFIRMED**.
- Học viên ACTIVE đủ quyền có thể đăng ký khi còn chỗ và chưa đăng ký lớp đó.
- Khi lớp đã có 30 CONFIRMED, yêu cầu mới bị từ chối; không có waitlist trong phạm vi bài tập.
- Sau khi lưu thành công, API trả registrationId; không được trả success nếu bản ghi chưa được lưu.

Nhóm thống nhất các acceptance criteria:

**AC-01:** Học viên ACTIVE đủ quyền đăng ký thành công khi lớp còn chỗ; số CONFIRMED tăng đúng một và có registrationId.  
**AC-02:** Khi lớp đã đủ 30 CONFIRMED, yêu cầu mới bị từ chối và số lượng không đổi.  
**AC-03:** Tài khoản INACTIVE không thể tạo đăng ký.  
**AC-04:** Hai yêu cầu hợp lệ tranh chỗ cuối không thể cùng làm số CONFIRMED vượt 30.  
**AC-05:** API không trả success khi thao tác lưu bản ghi thất bại.

Sau vòng system test, báo cáo có:

- 20 test case bắt buộc: 14 PASS, 2 FAIL, 2 BLOCKED, 1 INCONCLUSIVE, 1 NOT RUN.
- Một FAIL liên quan AC-05: API trả success dù database không có bản ghi.
- Một FAIL liên quan AC-04: thử đồng thời tạo 31 CONFIRMED.
- Hai ca BLOCKED liên quan quyền INACTIVE do môi trường chưa tạo được tài khoản đúng trạng thái.
- Ca INCONCLUSIVE liên quan lưu dữ liệu sau timeout, vì không truy vấn được nguồn trạng thái cuối.
- Một ca NOT RUN về retry cùng yêu cầu.
- Báo cáo chưa nêu người chấp thuận ngoại lệ cho những ca chưa chạy.

### Câu hỏi

1. Viết hai acceptance criteria khác có thể cần thiết để làm rõ hành vi người dùng nhưng không tự thêm quy tắc chưa được phê duyệt.
2. Tính tỷ lệ PASS trên tổng ca và trên số ca đã thực thi, với quy ước PASS/FAIL/BLOCKED/INCONCLUSIVE được xem là đã thực thi.
3. Tính tỷ lệ thực thi trên tổng ca.
4. Tính năng đã đạt acceptance criteria chưa? Nêu bằng chứng.
5. Test cycle có đạt test completion criteria không nếu kế hoạch yêu cầu tất cả ca bắt buộc chạy và không còn FAIL Critical?
6. Nếu một người có thẩm quyền chấp nhận rủi ro cho một ca BLOCKED, có được đổi trạng thái ca thành PASS không? Giải thích.

### Lời giải định hướng

**1. Hai tiêu chí cần làm rõ:** có thể hỏi liệu học viên có được xem trạng thái và thông tin đăng ký sau khi tạo hay không; hoặc có được xem thông báo rõ ràng khi lớp đã đầy hay không. Đây là **câu hỏi cần product/nghiệp vụ xác nhận** trước khi viết AC chính thức, không tự mặc định rằng hệ thống phải có waitlist hay một thông điệp cụ thể.

**2. Tỷ lệ PASS trên tổng:** \(14/20 \times 100\% = 70\%\). Số ca đã thực thi theo quy ước là 14 + 2 + 2 + 1 = **19**. Tỷ lệ PASS trên số đã thực thi: \(14/19 \times 100\% \approx 73{,}7\%\).

**3. Tỷ lệ thực thi:** \(19/20 \times 100\% = 95\%\). Ca NOT RUN còn lại chưa thực thi. BLOCKED và INCONCLUSIVE được đưa vào mẫu số “đã có lần thử/đánh giá” theo quy ước ở đây nhưng không được xem là PASS.

**4. Tính năng chưa đạt acceptance criteria:** AC-04 và AC-05 có failure xác minh được theo giả định bài tập; vượt sức chứa và báo success khi không lưu đều vi phạm quy tắc. Các ca chưa có kết quả còn làm giảm mức tin cậy.

**5. Test cycle chưa đạt tiêu chí kết thúc đã nêu:** còn 2 FAIL; một ca NOT RUN; hai ca BLOCKED và một ca INCONCLUSIVE chưa có quyết định xử lý. Đặc biệt, các lỗi liên quan bất biến sức chứa và lưu dữ liệu là vấn đề trọng yếu. Không thể chỉ dựa vào 95% đã thực thi hoặc 70% PASS để kết thúc theo tiêu chí giả định.

**6. Không đổi BLOCKED thành PASS:** việc chấp nhận rủi ro là một quyết định riêng có thẩm quyền và phải giữ đúng trạng thái bằng chứng. Ca vẫn là BLOCKED; báo cáo ghi ngoại lệ được chấp thuận, tác động, biện pháp giảm thiểu, owner và hạn xử lý. Điều đó có thể cho phép một quyết định quản lý tiếp theo theo chính sách, nhưng không biến một phép thử chưa thực hiện thành phép thử đạt.

## 14. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Dùng acceptance criteria làm exit criteria | Mô tả hành vi tính năng nhưng không nói kiểm thử đã bao phủ/chạy đủ chưa | Xây thêm tiêu chí test completion theo phạm vi và bằng chứng |
| Dùng exit criteria để kết luận tính năng được chấp nhận | Hoạt động kiểm thử có thể kết thúc khi vẫn có defect hoặc failure | Đánh giá riêng acceptance criteria và quyền chấp nhận |
| “100% test PASS là đủ phát hành” | Có thể thiếu test condition quan trọng, oracle yếu hoặc môi trường không đại diện | Kết hợp risk coverage, defect, giới hạn và release criteria |
| “Có test case cho AC nghĩa là AC đã được kiểm chứng” | Test case có thể chưa chạy hoặc bị BLOCKED | Kiểm tra test run và evidence |
| “UAT PASS nghĩa là không cần security test” | UAT thường không bao phủ toàn bộ rủi ro kỹ thuật | Giữ các cấp độ/loại kiểm thử cần thiết |
| “Chấp nhận ngoại lệ thì đánh PASS” | Quyết định chấp nhận rủi ro không thay đổi actual | Giữ trạng thái thật, ghi ngoại lệ và người phê duyệt |
| “Đổi yêu cầu sau test không cần chạy lại” | Oracle và ca cũ có thể không còn phù hợp | Phân tích tác động và regression theo thay đổi |
| “Defect không còn mở nghĩa là mọi AC đạt” | Có thể chưa phát hiện được vấn đề hoặc thiếu tiêu chí | Đối chiếu từng AC với bằng chứng thực tế và validation |
| “Exit criteria giống nhau cho mọi test level” | Mục tiêu, rủi ro và cách đo khác nhau | Xác định riêng cho unit, integration, system, UAT, performance, security... |

## 15. Checklist trước khi công bố kết quả

### Kiểm tra tiêu chí chấp nhận tính năng

- [ ] Mỗi tiêu chí gắn với mục đích/người dùng hoặc quy tắc nghiệp vụ cụ thể?
- [ ] Có điều kiện, dữ liệu, kết quả và ranh giới đủ rõ để kiểm chứng?
- [ ] Có nguồn yêu cầu, phiên bản và người xác nhận?
- [ ] Có xem xét trường hợp biên, trường hợp âm, quyền, trạng thái và phụ thuộc liên quan?
- [ ] Oracle đủ tin cậy, không suy từ kết quả hiện tại của sản phẩm?
- [ ] Các tiêu chí có thể truy vết tới test condition, test case và evidence?

### Kiểm tra tiêu chí kết thúc kiểm thử

- [ ] Phạm vi test cycle, build, môi trường và test level được ghi rõ?
- [ ] Các condition/rủi ro ưu tiên cao có kết quả hợp lệ?
- [ ] PASS/FAIL/BLOCKED/INCONCLUSIVE/NOT RUN được phân biệt đúng?
- [ ] Tỷ lệ có mẫu số và định nghĩa rõ, không tính ca bị chặn thành PASS?
- [ ] Defect mở có mức tác động, owner, workaround và quyết định?
- [ ] Môi trường, cấu hình, dữ liệu và bằng chứng có thể truy vết?
- [ ] Rủi ro chưa kiểm chứng và ngoại lệ được công khai, đúng thẩm quyền?
- [ ] Báo cáo đủ để người khác hiểu vì sao hoạt động được kết thúc?

### Trước quyết định phát hành

- [ ] Tính năng đã được đánh giá theo acceptance criteria?
- [ ] Các hoạt động kiểm thử liên quan đã kết thúc theo exit criteria?
- [ ] Các rủi ro còn lại và điều kiện vận hành đã được xem xét?
- [ ] Người có thẩm quyền phát hành/chấp nhận rủi ro đã quyết định?

**Ghi nhớ:** tiêu chí chấp nhận tính năng mô tả **sản phẩm cần đáp ứng điều gì**; tiêu chí kết thúc kiểm thử mô tả **nhóm cần có bằng chứng gì để kết thúc hoạt động kiểm thử trong một phạm vi xác định**. Một tính năng có thể chưa đạt dù test cycle đã kết thúc, và một tính năng có thể đạt các ca đã chạy trong khi test cycle vẫn chưa đủ bằng chứng. Hãy báo cáo riêng **hành vi sản phẩm, trạng thái kiểm thử và rủi ro còn lại** để quyết định có căn cứ.
