# Truy vết từ yêu cầu đến điều kiện kiểm thử và bằng chứng

## 1. Vì sao phải truy vết yêu cầu trong kiểm thử?

Một nhóm phát triển hệ thống bán hàng nhận yêu cầu: **“Khách có thể đặt hàng và thanh toán an toàn.”** Nhóm lập 40 test case cho giỏ hàng, thanh toán và trang xác nhận. Tất cả đều PASS. Sau khi phát hành, khách phản ánh có trường hợp bị trừ tiền nhưng đơn hàng vẫn ở trạng thái chờ thanh toán. Khi điều tra, nhóm phát hiện chưa có ca nào kiểm tra tình huống cổng thanh toán đã xử lý giao dịch nhưng phản hồi về hệ thống bị mất.

Vấn đề không chỉ là thiếu một test case. Nhóm chưa có cách rõ ràng để trả lời:

- Yêu cầu “thanh toán an toàn” được chia thành những quy tắc cụ thể nào?
- Mỗi quy tắc có điều kiện kiểm thử nào?
- Ca kiểm thử nào chứng minh từng điều kiện?
- Những ca nào đã chạy trên build nào, kết quả ra sao và bằng chứng nằm ở đâu?
- Có yêu cầu nào chưa được kiểm thử, hoặc test nào không liên kết với yêu cầu/rủi ro nào không?

**Truy vết (traceability)** giúp duy trì mối liên hệ có thể kiểm tra giữa các thành phần của công việc: yêu cầu, mục tiêu, rủi ro, điều kiện kiểm thử, ca kiểm thử, kết quả và bằng chứng. Nhờ đó, nhóm có thể biết vì sao một test tồn tại, test nào bảo vệ một yêu cầu, thay đổi nào có thể ảnh hưởng đến test và kết luận chất lượng dựa trên bằng chứng nào.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng về error, defect, failure, verification, validation, cấp độ/loại kiểm thử, thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công/tự động, ghi nhận lỗi và đánh giá coverage theo rủi ro. Bài học này thuộc chương **Yêu cầu và tiêu chí**, tập trung vào việc biến yêu cầu thành những điều kiện có thể kiểm thử và truy nguyên kết quả một cách minh bạch.

Sau bài học, bạn có thể:

- Giải thích **truy vết yêu cầu** và lý do cần truy vết hai chiều.
- Phân biệt yêu cầu, acceptance criteria, test condition, test case, test procedure, test result và evidence.
- Phân rã yêu cầu lớn thành các điều kiện kiểm thử rõ ràng, có thể quan sát và có oracle.
- Thiết kế ma trận truy vết yêu cầu – rủi ro – test – kết quả – bằng chứng.
- Nhận diện yêu cầu mồ côi, test mồ côi, liên kết thiếu hoặc liên kết không có ý nghĩa.
- Sử dụng truy vết để phân tích tác động khi yêu cầu thay đổi, ưu tiên regression và báo cáo coverage.
- Duy trì thông tin truy vết phù hợp với dự án mà không tạo thủ tục nặng nề hơn giá trị nó mang lại.

## 2. Truy vết là gì và giúp trả lời những câu hỏi nào?

**Truy vết yêu cầu (requirements traceability)** là khả năng xác định và theo dõi mối liên hệ giữa một yêu cầu với nguồn gốc, các yêu cầu liên quan, thiết kế/triển khai và các hoạt động kiểm thử tương ứng. Trong kiểm thử, truy vết thường được dùng để kết nối yêu cầu với điều kiện kiểm thử, ca kiểm thử, kết quả và bằng chứng.

Một chuỗi truy vết phổ biến:

~~~text
Nguồn / mục tiêu nghiệp vụ
          |
          v
Yêu cầu (Requirement)
          |
          v
Rủi ro và mục tiêu kiểm thử
          |
          v
Điều kiện kiểm thử (Test condition)
          |
          v
Ca kiểm thử (Test case)
          |
          v
Thủ tục / lần thực thi (Test procedure / execution)
          |
          v
Kết quả + bằng chứng (Result / evidence)
          |
          v
Defect, quyết định và rủi ro còn lại
~~~

Đây không phải chuỗi một-một. Một yêu cầu có thể tạo ra nhiều điều kiện và nhiều ca kiểm thử. Một ca có thể cung cấp bằng chứng cho nhiều yêu cầu. Một defect có thể ảnh hưởng nhiều yêu cầu hoặc điều kiện. Truy vết tốt thể hiện được quan hệ nhiều-nhiều và các điều kiện áp dụng của quan hệ đó.

### 2.1. Truy vết trả lời các câu hỏi thực tế

| Câu hỏi | Truy vết giúp tìm gì? |
| --- | --- |
| “Yêu cầu này đã được kiểm thử chưa?” | Các test condition và test case liên kết; trạng thái thiết kế và thực thi |
| “Tại sao test này tồn tại?” | Requirement, risk, mục tiêu và tiêu chí mà test bảo vệ |
| “Nếu yêu cầu thay đổi, test nào cần xem lại?” | Những test liên kết trực tiếp/gián tiếp và phụ thuộc liên quan |
| “Test nào đã chứng minh yêu cầu này trên bản phát hành?” | Lần thực thi, build, môi trường, kết quả và evidence |
| “Có test nào không còn căn cứ?” | Test không có liên kết hợp lệ hoặc liên kết tới yêu cầu đã bỏ |
| “Có yêu cầu nào chưa có bằng chứng?” | Yêu cầu không có test, test chưa chạy, bị chặn hoặc không có oracle |
| “Defect này ảnh hưởng gì?” | Yêu cầu, rủi ro, luồng người dùng và quyết định bị tác động |

### 2.2. Truy vết không chỉ là một bảng Excel

Ma trận truy vết (RTM – Requirements Traceability Matrix) là cách trình bày phổ biến, nhưng truy vết cũng có thể được quản lý bằng:

- Liên kết giữa requirement, issue, test case và defect trong công cụ quản lý dự án.
- ID và metadata trong repository test automation.
- Liên kết đến build, báo cáo CI, log và artifact.
- Sơ đồ phụ thuộc, bảng quan hệ hoặc báo cáo tự động.
- Tài liệu kiểm soát cho dự án cần phê duyệt và audit.

Điều quan trọng là **liên kết phải có ý nghĩa, có thể cập nhật và truy nguyên được**. Một bảng có đủ ô nhưng ID sai, test không liên quan hoặc kết quả không thuộc đúng build thì không tạo ra bằng chứng đáng tin.

## 3. Phân biệt các thành phần trong chuỗi truy vết

| Thành phần | Vai trò | Ví dụ hệ thống bán hàng |
| --- | --- | --- |
| **Nguồn yêu cầu** | Nơi phát sinh nhu cầu hoặc quyết định | Hợp đồng, mục tiêu kinh doanh, phỏng vấn người dùng, quyết định sản phẩm |
| **Requirement** | Phát biểu điều hệ thống phải làm hoặc thuộc tính phải đáp ứng | Một giao dịch đã được ghi nhận thành công không được xử lý thanh toán trùng |
| **Acceptance criteria** | Điều kiện cụ thể để đánh giá một yêu cầu/story có được chấp nhận | Gửi lại cùng mã sự kiện không tạo thêm bản ghi thanh toán |
| **Risk** | Hậu quả không mong muốn có thể xảy ra | Khách bị trừ tiền hai lần |
| **Test objective** | Điều cần thu thập bằng chứng để đánh giá | Xác minh retry cùng giao dịch không tạo tác dụng phụ trùng |
| **Test condition** | Một khía cạnh/hành vi cụ thể cần kiểm tra | Cùng callback đến hai lần; callback đến đồng thời |
| **Test case** | Tiền điều kiện, dữ liệu, bước thực hiện và expected result | Tạo giao dịch, gửi callback cùng ID hai lần, kiểm tra chỉ một ghi nhận |
| **Test procedure** | Trình tự thực thi một hoặc nhiều test case | Khởi tạo đơn, gọi sandbox, gửi callback, truy vấn trạng thái |
| **Test execution** | Một lần chạy test trên build/môi trường cụ thể | TC-PAY-04 chạy trên build 1.8.2 ở staging lúc 10:30 UTC |
| **Test result** | Kết quả của lần thực thi | PASS, FAIL, BLOCKED, NOT RUN hoặc INCONCLUSIVE |
| **Evidence** | Dữ liệu hỗ trợ kết luận | Request ID, response, truy vấn DB, log đã khử thông tin nhạy cảm |
| **Defect** | Khiếm khuyết được ghi nhận khi có bằng chứng về sai lệch | Callback lặp tạo hai bản ghi thanh toán |

### 3.1. Requirement khác test condition

Requirement nói **điều hệ thống cần đáp ứng**. Test condition nói **khía cạnh cụ thể cần được kiểm tra để đánh giá requirement đó**.

Ví dụ:

- Requirement: “Đơn hàng chỉ được ghi nhận thanh toán một lần cho mỗi giao dịch.”
- Test condition 1: nhận cùng callback thành công hai lần theo thứ tự.
- Test condition 2: nhận hai callback cùng lúc.
- Test condition 3: phản hồi bị mất sau khi đã ghi DB, sau đó đối tác retry.
- Test condition 4: callback đến sau khi đơn đã bị hủy, theo quy tắc nghiệp vụ đã chốt.

Một requirement rộng có thể cần nhiều test condition vì một ca duy nhất không đại diện cho mọi cơ chế failure.

### 3.2. Test condition khác test case

Test condition là ý định hoặc khía cạnh cần kiểm tra. Test case cụ thể hóa điều kiện đó bằng dữ liệu và bước thực hiện.

| Test condition | Test case có thể thiết kế |
| --- | --- |
| Callback lặp không tạo thanh toán trùng | TC-PAY-01: cùng callback ID gửi hai lần liên tiếp |
| Callback đồng thời không tạo thanh toán trùng | TC-PAY-02: hai request cùng ID được gửi gần như đồng thời |
| Retry sau timeout không tạo tác dụng phụ trùng | TC-PAY-03: server ghi DB, response mất, client/đối tác retry |

Nếu ghi test condition là “kiểm thử thanh toán”, nó chưa đủ cụ thể để đánh giá coverage. Cần mô tả hành vi, trạng thái hoặc rủi ro cụ thể.

### 3.3. Test case khác test execution và evidence

Một test case có thể được chạy nhiều lần trên nhiều build và môi trường. **Test case mô tả phép thử**, còn **test execution mô tả lần chạy cụ thể**. Evidence gắn với lần chạy đó.

Ví dụ TC-PAY-01:

- Execution E-101: build 1.8.1, staging, PASS.
- Execution E-115: build 1.8.2, staging, FAIL.
- Execution E-121: build 1.8.3, staging sau sửa, PASS.

Nếu chỉ ghi “TC-PAY-01 = PASS”, người đọc không biết đó là lần chạy nào, phiên bản nào và có liên quan đến bản phát hành đang xem xét không.

## 4. Yêu cầu cần đủ chất lượng để có thể truy vết và kiểm thử

Một yêu cầu không rõ ràng sẽ làm mọi liên kết phía sau yếu đi. Trước khi tạo test, hãy review chất lượng yêu cầu.

### 4.1. Đặc điểm của yêu cầu có thể kiểm thử

| Đặc điểm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Rõ nghĩa** | Tránh thuật ngữ mơ hồ hoặc có nhiều cách hiểu | “Phản hồi trong 2 giây” phải chỉ ra thao tác và điểm bắt đầu/kết thúc đo |
| **Có thể kiểm chứng** | Có cách quan sát/đo để đánh giá | “95% request tạo đơn có p95 không quá ngưỡng X trong tải Y” |
| **Nhất quán** | Không mâu thuẫn với yêu cầu khác | Chính sách hoàn tiền không vừa yêu cầu hoàn toàn bộ vừa yêu cầu giữ phí mà không có điều kiện |
| **Có thể truy nguyên** | Có ID, nguồn, owner, phiên bản và lịch sử | REQ-PAY-03, nguồn policy v2, owner nghiệp vụ |
| **Có phạm vi** | Nêu đối tượng, điều kiện và ngoại lệ | Chỉ áp dụng cho giao dịch thanh toán qua nhà cung cấp P |
| **Có ưu tiên / rủi ro** | Giúp lựa chọn phạm vi và mức độ kiểm thử | Bảo vệ dữ liệu thanh toán là rủi ro cao |
| **Có khả năng thay đổi có kiểm soát** | Có lịch sử và quy trình phê duyệt | Thay ngưỡng miễn phí cần change request và ngày hiệu lực |

### 4.2. Phân rã yêu cầu lớn thành các phát biểu nhỏ

Yêu cầu “Thanh toán an toàn và tin cậy” quá rộng. Có thể cần phân rã thành:

- REQ-PAY-01: Hệ thống xác minh tính hợp lệ của callback theo hợp đồng tích hợp.
- REQ-PAY-02: Mỗi giao dịch thành công chỉ được ghi nhận một lần.
- REQ-PAY-03: Retry cùng mã giao dịch không tạo tác dụng phụ nghiệp vụ trùng.
- REQ-PAY-04: Trạng thái đơn và trạng thái thanh toán không mâu thuẫn theo state model.
- REQ-PAY-05: Thông tin thanh toán nhạy cảm không xuất hiện trong log ứng dụng.
- REQ-PAY-06: Khi dịch vụ thanh toán không sẵn sàng, hệ thống hiển thị trạng thái có thể hiểu và cho phép xử lý tiếp theo theo chính sách.

Mỗi requirement nên mô tả một ý chính đủ độc lập để đánh giá. Tuy nhiên, không cần tách đến mức mỗi câu chỉ còn một chi tiết kỹ thuật rời rạc; các yêu cầu liên quan vẫn cần nhóm và truy vết với nhau.

### 4.3. Phân loại yêu cầu để tránh bỏ sót

| Loại yêu cầu | Ví dụ | Cách tiếp cận kiểm thử |
| --- | --- | --- |
| **Chức năng** | Tạo đơn, xác nhận thanh toán, hủy đơn | Luồng, điều kiện, trạng thái, dữ liệu và kết quả |
| **Phi chức năng** | Hiệu năng, độ tin cậy, khả năng sử dụng | Mô hình tải, ngưỡng, môi trường và phép đo |
| **Giao diện / tích hợp** | API, webhook, schema sự kiện | Contract, kiểu dữ liệu, mã lỗi, tương thích và retry |
| **Dữ liệu** | Chuẩn hóa, duy nhất, lưu trữ, migration | Biên dữ liệu, tính toàn vẹn, quyền và đối soát |
| **Bảo mật / quyền riêng tư** | Xác thực, phân quyền, bảo vệ dữ liệu | Ma trận quyền, truy cập trái phép, log và xử lý dữ liệu |
| **Vận hành** | Sao lưu, phục hồi, giám sát, cảnh báo | OAT, diễn tập lỗi, runbook và SLO |
| **Tuân thủ / hợp đồng** | Điều kiện pháp lý hoặc cam kết với khách hàng | Bằng chứng theo điều khoản, phạm vi và người phê duyệt |

Không nên chỉ truy vết yêu cầu chức năng. Một tính năng có thể hoạt động đúng nhưng không đạt yêu cầu hiệu năng, bảo mật hoặc vận hành.

## 5. Ví dụ xuyên suốt: truy vết quy trình đặt hàng và thanh toán

Giả sử hệ thống bán hàng có các thành phần: web/mobile, API checkout, dịch vụ tồn kho, dịch vụ thanh toán bên thứ ba, hàng đợi sự kiện và cơ sở dữ liệu đơn hàng.

Các yêu cầu dưới đây là **giả định minh họa đã được phê duyệt trong tình huống học tập**, không phải quy tắc chung cho mọi hệ thống:

| Requirement ID | Nội dung yêu cầu | Nguồn / owner minh họa | Rủi ro chính |
| --- | --- | --- | --- |
| REQ-ORD-01 | Chỉ tạo đơn khi giỏ hàng hợp lệ và giá được tính theo chính sách hiện hành | Product owner / pricing policy | Đặt đơn với giá sai |
| REQ-INV-02 | Không xác nhận số lượng bán vượt tồn kho khả dụng | Owner nghiệp vụ kho | Bán vượt hàng |
| REQ-PAY-03 | Một giao dịch thanh toán thành công chỉ được ghi nhận một lần | Payment owner / payment contract | Trừ tiền hoặc ghi nhận trùng |
| REQ-PAY-04 | Retry cùng idempotency key không tạo đơn hoặc tác dụng phụ trùng | API owner / thiết kế checkout | Đơn trùng sau timeout |
| REQ-SEC-05 | Người dùng chỉ được đọc đơn thuộc phạm vi quyền của mình | Security owner / access policy | Lộ dữ liệu đơn hàng |
| REQ-OPS-06 | Khi dịch vụ thanh toán tạm lỗi, trạng thái đơn phải có thể truy vấn và xử lý tiếp | Operations / service design | Đơn kẹt hoặc không thể đối soát |
| REQ-PERF-07 | Trong tải và môi trường đã định nghĩa, p95 của API checkout không vượt ngưỡng được phê duyệt | Product + performance owner | Người dùng bỏ cuộc do chậm |

### 5.1. Từ requirement đến test condition

| Requirement | Test condition ID | Điều kiện cần kiểm tra |
| --- | --- | --- |
| REQ-ORD-01 | COND-ORD-01 | Giỏ hàng hợp lệ với giá bình thường được tạo đơn |
| REQ-ORD-01 | COND-ORD-02 | Giá thay đổi giữa lúc báo giá và lúc xác nhận được xử lý theo chính sách |
| REQ-INV-02 | COND-INV-01 | Hai đơn cùng cạnh tranh sản phẩm cuối kho |
| REQ-INV-02 | COND-INV-02 | Rollback hoặc hủy đơn giải phóng tồn kho đúng một lần |
| REQ-PAY-03 | COND-PAY-01 | Callback thành công lặp theo thứ tự |
| REQ-PAY-03 | COND-PAY-02 | Callback cùng mã đến đồng thời |
| REQ-PAY-04 | COND-PAY-03 | Retry sau khi server đã ghi dữ liệu nhưng response bị mất |
| REQ-SEC-05 | COND-SEC-01 | Người dùng A truy cập chi tiết đơn của B |
| REQ-OPS-06 | COND-OPS-01 | Payment provider timeout, đơn vẫn có trạng thái tra cứu |
| REQ-PERF-07 | COND-PERF-01 | Đo p95 dưới mô hình tải và cấu hình đã phê duyệt |

Một requirement có thể liên kết nhiều condition. Điều kiện phải đủ cụ thể để từ đó thiết kế test case.

### 5.2. Từ test condition đến test case

| Test case ID | Condition | Tiền điều kiện / hành động | Expected result |
| --- | --- | --- | --- |
| TC-ORD-01 | COND-ORD-01 | Giỏ hợp lệ, giá được xác nhận, gửi yêu cầu tạo đơn | Đơn được tạo đúng một lần với tổng tiền theo policy |
| TC-ORD-02 | COND-ORD-02 | Báo giá, sau đó giá thay đổi trước bước xác nhận | Hệ thống áp dụng quy tắc hết hạn báo giá/đồng ý lại theo đặc tả |
| TC-INV-01 | COND-INV-01 | Tồn kho còn 1; hai request đặt 1 sản phẩm gần đồng thời | Không có hơn 1 đơn được xác nhận |
| TC-INV-02 | COND-INV-02 | Đơn giữ hàng rồi bị hủy/rollback | Tồn kho được giải phóng đúng một lần theo state model |
| TC-PAY-01 | COND-PAY-01 | Gửi cùng callback thành công hai lần | Một giao dịch được ghi nhận; tác dụng phụ không lặp |
| TC-PAY-02 | COND-PAY-02 | Gửi đồng thời hai callback có cùng ID | Trạng thái và số bản ghi vẫn nhất quán |
| TC-PAY-03 | COND-PAY-03 | Server đã ghi nhận nhưng phản hồi bị mất; gửi lại cùng key | Không tạo đơn/thanh toán trùng |
| TC-SEC-01 | COND-SEC-01 | Token của A yêu cầu chi tiết đơn B | Từ chối theo hợp đồng, không lộ dữ liệu B |
| TC-OPS-01 | COND-OPS-01 | Payment provider timeout | Đơn có trạng thái truy vấn được; quy trình retry/đối soát phù hợp |
| TC-PERF-01 | COND-PERF-01 | Chạy workload đã chốt trên môi trường performance | Ghi p95, throughput, error rate và so với ngưỡng |

Ví dụ TC-PAY-03:

~~~text
ID: TC-PAY-03
Requirement: REQ-PAY-04
Condition: COND-PAY-03
Risk: Đơn/thanh toán bị ghi nhận trùng sau timeout

Precondition:
  - Build và cấu hình đã ghi nhận
  - Đơn chưa thanh toán, idempotency key K-001 chưa được dùng
  - Payment sandbox trả kết quả thành công

Steps:
  1. Gửi yêu cầu checkout với key K-001
  2. Cho server ghi nhận kết quả nhưng làm mất response về client
  3. Gửi lại yêu cầu với cùng key K-001
  4. Kiểm tra trạng thái đơn, giao dịch và các sự kiện phát ra

Expected:
  - Một đơn và một giao dịch nghiệp vụ tương ứng
  - Retry trả kết quả phù hợp với hợp đồng
  - Không phát sinh tác dụng phụ thanh toán trùng

Evidence:
  - Request/correlation ID, response, DB snapshot, event ID đã khử dữ liệu nhạy cảm
~~~

### 5.3. Liên kết kết quả thực thi và bằng chứng

Một ma trận truy vết chỉ liệt kê TC-PAY-03 là chưa đủ để nói yêu cầu đã được kiểm chứng. Cần biết ca đó đã chạy trên build nào:

| Execution ID | Test case | Build / môi trường | Kết quả | Evidence |
| --- | --- | --- | --- | --- |
| EX-101 | TC-PAY-03 | Build 2.4.0 / staging | PASS | CI run 101, trace T-901, DB check D-901 |
| EX-128 | TC-PAY-03 | Build 2.4.1 / staging | FAIL | CI run 128, trace T-944, defect BUG-217 |
| EX-139 | TC-PAY-03 | Build 2.4.2 / staging | PASS | CI run 139, trace T-972, DB check D-972 |

Tên ID và đường dẫn là ví dụ. Trong dự án, phải trỏ đến artifact thực tế, có quyền truy cập phù hợp và không chứa secret hoặc dữ liệu cá nhân không cần thiết.

## 6. Ma trận truy vết yêu cầu (RTM)

RTM là bảng biểu diễn mối liên hệ giữa requirement và các đối tượng liên quan. Cấu trúc đơn giản có thể gồm:

| Cột | Nội dung |
| --- | --- |
| Requirement ID / version | Mã và phiên bản yêu cầu |
| Requirement description | Nội dung ngắn, đủ phân biệt |
| Source / owner | Nguồn và người chịu trách nhiệm |
| Risk ID / priority | Rủi ro liên quan và mức ưu tiên |
| Test condition IDs | Những điều kiện cần kiểm tra |
| Test case IDs | Các ca cụ thể |
| Test execution / build | Lần chạy và phiên bản |
| Result / status | PASS, FAIL, BLOCKED, NOT RUN, INCONCLUSIVE |
| Evidence link | Báo cáo, log, trace, ảnh, dữ liệu kiểm tra |
| Defect / decision | Defect, waiver hoặc quyết định chấp nhận rủi ro |

### 6.1. RTM mẫu rút gọn

| Requirement | Risk | Condition / Test case | Kết quả minh họa | Evidence / ghi chú |
| --- | --- | --- | --- | --- |
| REQ-ORD-01 | R-ORD-01 | COND-ORD-01 / TC-ORD-01 | PASS | EX-100, API + DB |
| REQ-ORD-01 | R-ORD-02 | COND-ORD-02 / TC-ORD-02 | NOT RUN | Chưa có môi trường giá biến động |
| REQ-INV-02 | R-INV-01 | COND-INV-01 / TC-INV-01 | PASS | EX-103, concurrent run |
| REQ-INV-02 | R-INV-01 | COND-INV-02 / TC-INV-02 | FAIL | BUG-215, tồn kho giải phóng hai lần |
| REQ-PAY-03 | R-PAY-01 | COND-PAY-01 / TC-PAY-01 | PASS | EX-110, DB + event |
| REQ-PAY-03 | R-PAY-01 | COND-PAY-02 / TC-PAY-02 | BLOCKED | Sandbox không hỗ trợ callback song song |
| REQ-PAY-04 | R-PAY-02 | COND-PAY-03 / TC-PAY-03 | PASS | EX-101 trên build cũ; cần kết quả build hiện tại |
| REQ-SEC-05 | R-SEC-01 | COND-SEC-01 / TC-SEC-01 | PASS | EX-112, response đã khử dữ liệu |
| REQ-OPS-06 | R-OPS-01 | COND-OPS-01 / TC-OPS-01 | INCONCLUSIVE | Chưa thống nhất oracle trạng thái sau timeout |
| REQ-PERF-07 | R-PERF-01 | COND-PERF-01 / TC-PERF-01 | NOT RUN | Môi trường tải chưa sẵn sàng |

Ma trận này cố ý cho thấy trạng thái hỗn hợp. Không được nhìn thấy mỗi REQ-PAY-03 có một ca PASS rồi tuyên bố toàn bộ yêu cầu đã đạt, trong khi condition đồng thời đang BLOCKED.

### 6.2. Truy vết một chiều và hai chiều

**Forward traceability (truy vết xuôi):** đi từ nguồn/yêu cầu đến điều kiện, test case, execution và evidence. Câu hỏi: “Yêu cầu này được kiểm tra bằng gì?”

**Backward traceability (truy vết ngược):** đi từ test, kết quả hoặc defect trở về yêu cầu/rủi ro có căn cứ. Câu hỏi: “Vì sao ca này tồn tại? Kết quả này có liên quan mục tiêu nào?”

~~~mermaid
flowchart LR
    A["Nguồn / Requirement"] --> B["Risk / Objective"]
    B --> C["Test condition"]
    C --> D["Test case"]
    D --> E["Execution"]
    E --> F["Result / Evidence"]
    F --> G["Defect / Decision"]
    G -. "Truy vết ngược" .-> A
~~~

Truy vết hai chiều giúp phát hiện:

- **Requirement không có test:** có thể là thiếu coverage, hoặc requirement chưa cần kiểm thử theo phạm vi đã xác định nhưng phải có lý do.
- **Test không có requirement/risk:** có thể là test mồ côi, hoặc test kỹ thuật cần được liên kết với rủi ro/tiêu chí phù hợp.
- **Evidence không thuộc đúng build:** kết luận không chứng minh được chất lượng của phiên bản đang xem.
- **Defect không liên kết yêu cầu:** khó xác định tác động và phạm vi hồi quy.

### 6.3. Không ép mọi liên kết thành một-một

Một yêu cầu bảo mật có thể được kiểm tra bằng unit test, integration test, security test và acceptance test. Một ca kiểm tra quyền truy cập có thể bảo vệ nhiều requirement liên quan đến đọc, sửa và xuất dữ liệu. Hãy cho phép quan hệ nhiều-nhiều, nhưng mô tả **lý do liên kết** để tránh nối mọi thứ với mọi thứ.

## 7. Truy vết yêu cầu chức năng và phi chức năng

Một sai lầm phổ biến là RTM chỉ có user story và test chức năng. Yêu cầu phi chức năng cũng phải có điều kiện, cách đo và bằng chứng.

### 7.1. Ví dụ truy vết hiệu năng

Requirement minh họa:

> Với build checkout được chỉ định, trong môi trường hiệu năng đã định nghĩa, ở mức 300 request đồng thời và phân bố dữ liệu thử đã chốt, p95 thời gian phản hồi API checkout không vượt quá 2 giây; tỷ lệ lỗi không vượt ngưỡng được phê duyệt.

Truy vết:

| Thành phần | Ví dụ |
| --- | --- |
| Requirement | REQ-PERF-07 |
| Risk | R-PERF-01: checkout chậm làm người dùng bỏ cuộc hoặc timeout |
| Test condition | COND-PERF-01: tải đồng thời 300 request theo workload đã định |
| Test case/procedure | PERF-01: ramp-up, giữ tải, thu metrics và kết thúc an toàn |
| Oracle | p95 ≤ 2 giây; error rate ≤ ngưỡng cụ thể đã phê duyệt |
| Environment | Build, CPU/RAM, DB, network, cấu hình và dữ liệu đã ghi |
| Evidence | Báo cáo latency distribution, throughput, error rate, resource metrics |

Chỉ ghi “test performance = PASS” mà không lưu mô hình tải, thời lượng, dữ liệu và môi trường sẽ không đủ để so sánh giữa các build.

### 7.2. Ví dụ truy vết bảo mật

Requirement: người dùng chỉ được xem đơn thuộc phạm vi quyền của mình.

- Risk: lộ dữ liệu khách hàng do sửa ID trong URL hoặc gọi API trực tiếp.
- Condition: tài khoản A yêu cầu tài nguyên thuộc tài khoản B; vai trò nhân viên cửa hàng khác chi nhánh.
- Test case: thử GET/PUT/DELETE theo ma trận vai trò và đối tượng.
- Oracle: từ chối theo contract, không tiết lộ body dữ liệu nhạy cảm, DB không bị thay đổi.
- Evidence: request/response đã ẩn định danh, audit log và kết quả kiểm tra DB.

Nếu chỉ test nút trên UI bị ẩn, chưa chứng minh API bảo vệ dữ liệu. Truy vết cần chỉ ra **điểm kiểm soát thực sự**.

### 7.3. Ví dụ truy vết usability / validation

Requirement/goal: khách mới có thể hoàn tất checkout và hiểu tổng tiền trước khi xác nhận.

- Risk: khách không nhận ra phí vận chuyển hoặc voucher đã hết hạn.
- Condition: hiển thị tổng tiền khi có/không voucher, lỗi voucher, thay đổi phí.
- Test case: kiểm tra giá hiển thị và tổng tiền API; UAT giao nhiệm vụ cho người mới tự kiểm tra và giải thích khoản tiền.
- Evidence: ảnh/UI, response, tỷ lệ hoàn thành, số lần cần trợ giúp và quan sát.

Một ca API PASS không đủ thay thế bằng chứng người dùng hiểu đúng. Truy vết nên ghi rõ loại bằng chứng nào hỗ trợ verification và loại nào hỗ trợ validation.

## 8. Từ truy vết đến đánh giá độ bao phủ

Truy vết là nền tảng để tính và giải thích coverage, nhưng **có liên kết không đồng nghĩa đã kiểm thử đạt**.

### 8.1. Các mức coverage cần phân biệt

| Loại coverage | Câu hỏi | Ví dụ cách tính |
| --- | --- | --- |
| **Requirement coverage – thiết kế** | Có bao nhiêu yêu cầu được liên kết với ít nhất một test condition/test case? | 8/10 yêu cầu có test được thiết kế |
| **Requirement execution coverage** | Có bao nhiêu yêu cầu có ít nhất một test liên kết đã thực thi? | 7/10 yêu cầu có ca đã chạy |
| **Requirement pass coverage** | Có bao nhiêu yêu cầu thỏa quy tắc PASS đã định nghĩa? | 5/10 yêu cầu có tất cả ca bắt buộc đã chạy và đạt |
| **Risk coverage** | Rủi ro ưu tiên nào đã có test phù hợp và bằng chứng? | 4/5 rủi ro High có test đã chạy |
| **Condition coverage** | Bao nhiêu điều kiện kiểm thử đã được thực thi? | 12/15 condition đã chạy |
| **Code coverage** | Mã nào được thực thi theo thước đo statement/branch/... | 85% branch coverage |

Các mẫu số khác nhau, nên không cộng hoặc gọi chung thành một tỷ lệ “coverage” mà không giải thích.

### 8.2. Ví dụ tính coverage từ RTM

Giả sử có 10 requirement:

- 8 requirement có ít nhất một test condition: **80% requirement design coverage**.
- 7 requirement có test đã chạy: **70% requirement execution coverage**.
- 5 requirement có tất cả ca bắt buộc đã chạy và PASS: **50% requirement pass coverage**.

Ba số này mô tả ba trạng thái khác nhau. Một yêu cầu có thể đã có test nhưng chưa chạy; có thể chạy một ca PASS nhưng còn ca khác BLOCKED; hoặc có defect đang mở. Không được dùng 80% design coverage để nói “đã test đạt 80%”.

### 8.3. Coverage phải xét chất lượng liên kết

Một requirement gắn với một test tên “test checkout” nhưng không có assertion liên quan đến yêu cầu đó không nên được tính là có coverage thực chất. Cần kiểm tra:

- Test condition có trực tiếp đánh giá requirement không?
- Expected result có nguồn oracle hợp lệ không?
- Dữ liệu có kích hoạt đúng điều kiện cần thiết không?
- Điểm quan sát có chứng minh kết quả quan trọng không?
- Test đã chạy trên build/môi trường liên quan chưa?
- Có ca nào fail, blocked hoặc chưa chạy cần được báo riêng không?

Coverage là chỉ báo hỗ trợ quyết định, không phải chứng nhận chất lượng tuyệt đối.

## 9. Sử dụng truy vết để phân tích tác động khi yêu cầu thay đổi

Yêu cầu có thể thay đổi vì chính sách mới, phản hồi người dùng, lỗi đã phát hiện, thay đổi pháp lý, kiến trúc hoặc tích hợp. Khi requirement thay đổi, cần biết **liên kết nào chịu tác động**.

### 9.1. Quy trình phân tích tác động

1. Xác định requirement ID, phiên bản cũ/mới và nội dung khác biệt.
2. Tìm test condition, test case, procedure và evidence đang liên kết.
3. Tìm risk ID, thành phần, API, dữ liệu và yêu cầu liên quan.
4. Phân loại liên kết: trực tiếp bị đổi, gián tiếp có thể ảnh hưởng, không bị ảnh hưởng có căn cứ.
5. Xác định test cần sửa oracle, thêm dữ liệu, bổ sung condition, sửa fixture hoặc ngừng chạy.
6. Chọn targeted test và regression theo mức rủi ro.
7. Ghi kết quả trên build mới và cập nhật RTM.

### 9.2. Ví dụ thay đổi yêu cầu

REQ-PAY-03 trước đây chỉ nói “callback thành công cập nhật đơn”. Phiên bản mới bổ sung “callback có thể được gửi lại nhiều lần; mỗi giao dịch chỉ ghi nhận một lần”.

| Thành phần liên quan | Thay đổi cần xem xét |
| --- | --- |
| Requirement | Làm rõ idempotency và quy tắc tác dụng phụ |
| Risk | Bổ sung/đánh giá rủi ro ghi nhận trùng |
| Test condition | Thêm callback lặp, đồng thời, retry sau mất response |
| Test case | Bổ sung TC-PAY-01/02/03 |
| Test data | Mã giao dịch, event ID, trạng thái trước/sau, dữ liệu reset |
| Test environment | Hỗ trợ gửi callback song song và mô phỏng timeout |
| Oracle | Một giao dịch nghiệp vụ, trạng thái cuối và tác dụng phụ đúng |
| Evidence | DB, event log, request/correlation ID và build |

Nếu chỉ sửa nội dung requirement mà không rà test, ma trận có thể hiển thị yêu cầu mới đã tồn tại nhưng không có bằng chứng. Đây là lý do truy vết cần được cập nhật cùng change management.

### 9.3. Xác định phạm vi regression bằng liên kết

Không phải mọi thay đổi đều yêu cầu chạy toàn bộ test suite, nhưng cần có lý do cho phạm vi được chọn. Có thể ưu tiên:

- Test liên kết trực tiếp với requirement thay đổi.
- Test liên kết với cùng service, API, dữ liệu hoặc state model.
- Test bảo vệ yêu cầu khác dùng chung thành phần.
- Test rủi ro cao, lịch sử defect nhiều hoặc hậu quả nghiêm trọng.
- Test tích hợp và end-to-end kiểm tra tác dụng phụ.

Nếu không thể chạy một test quan trọng vì môi trường thiếu, ghi BLOCKED và rủi ro tồn dư; không giả định rằng test khác đã bao phủ nó.

## 10. Quản lý requirement/test mồ côi và liên kết yếu

### 10.1. Requirement mồ côi (orphan requirement)

Là requirement không có liên kết đến test condition/test case hoặc không có bằng chứng phù hợp trong phạm vi yêu cầu. Có thể do:

- Yêu cầu mới chưa được thiết kế test.
- Requirement phi chức năng bị bỏ qua.
- Test được viết nhưng không liên kết ID.
- Yêu cầu đã đổi mà RTM chưa cập nhật.
- Yêu cầu không cần test độc lập nhưng chưa có quyết định/giải thích.

Không phải mọi requirement không có test đều là lỗi tự động. Một số yêu cầu được xác minh qua review, phân tích, inspection hoặc hoạt động khác. Khi đó cần ghi **phương pháp và bằng chứng thay thế**, không để ô trống.

### 10.2. Test mồ côi (orphan test)

Test không có liên kết tới requirement, risk hoặc mục tiêu kiểm thử rõ ràng có thể:

- Là test kỹ thuật cần được liên kết tới risk/constraint.
- Là test cũ cho tính năng đã bỏ.
- Là test trùng lặp không còn giá trị.
- Là test được tạo từ defect/incident nhưng thiếu liên kết.

Không xóa test ngay khi thấy không có requirement ID. Hãy xác định mục đích, người sở hữu và bằng chứng cần bảo vệ; sau đó liên kết, gộp hoặc retire có review.

### 10.3. Liên kết sai hoặc quá rộng

Một test “đăng nhập thành công” không tự động bao phủ tất cả yêu cầu về bảo mật tài khoản. Một test “checkout end-to-end” có thể bao gồm nhiều bước nhưng nếu không kiểm tra số tiền, trạng thái và tác dụng phụ thì không chứng minh các requirement tương ứng.

Truy vết tốt cần **đủ cụ thể để người review hiểu ca kiểm tra phần nào của requirement**, không chỉ gắn ID cho đủ số lượng.

## 11. Gắn bằng chứng vào truy vết một cách đáng tin cậy

Một kết quả kiểm thử có giá trị khi người khác có thể hiểu và xác minh nó. Evidence cần đủ ngữ cảnh để trả lời: **ai chạy, cái gì chạy, trên phiên bản nào, trong điều kiện nào, quan sát điều gì và kết luận theo oracle nào?**

### 11.1. Metadata của một lần thực thi

| Trường | Ví dụ |
| --- | --- |
| Execution ID | EX-139 |
| Test case ID / version | TC-PAY-03 v2 |
| Build / commit | 2.4.2 / commit được ghi nhận |
| Environment | Staging, cấu hình payment sandbox |
| Thời gian | Timestamp có timezone |
| Người chạy / runner | QA hoặc pipeline CI cụ thể |
| Test data | Fixture ID, mã giao dịch giả, trạng thái ban đầu |
| Result | PASS / FAIL / BLOCKED / NOT RUN / INCONCLUSIVE |
| Actual / expected | Kết quả quan sát và oracle áp dụng |
| Artifact | Log, trace, screenshot, report, query output |
| Defect / issue | BUG-217 nếu có |

### 11.2. Bằng chứng cần an toàn và vừa đủ

Không nên đính kèm mật khẩu, token, số thẻ, OTP, dữ liệu cá nhân hoặc bí mật môi trường vào RTM và báo cáo test. Hãy che/khử định danh, giới hạn quyền truy cập và lưu artifact tại nơi được kiểm soát. Với bằng chứng DB, chỉ truy vấn các trường cần thiết để xác minh yêu cầu.

Evidence không nhất thiết là ảnh chụp màn hình. Tùy mục tiêu, có thể là:

- Kết quả assertion và báo cáo runner.
- API request/response đã che dữ liệu.
- Trạng thái DB, transaction ID, event ID.
- Log/trace và metrics.
- Kết quả đo hiệu năng hoặc bảo mật.
- Biên bản UAT, quan sát nhiệm vụ và xác nhận của người có thẩm quyền.
- Review record hoặc quyết định chấp nhận nếu phương pháp là kiểm thử tĩnh/đánh giá.

### 11.3. Không nhầm bằng chứng với kết luận

Ảnh màn hình “Thanh toán thành công” chỉ chứng minh giao diện hiển thị dòng chữ đó tại thời điểm chụp. Nó chưa chứng minh tiền đã được ghi nhận đúng, đơn chỉ tạo một lần hoặc đối tác thanh toán đã xác nhận. Hãy chọn evidence theo chính xác điều requirement cần chứng minh.

## 12. Dùng truy vết trong các cấp độ và loại kiểm thử

Một requirement có thể cần nhiều cấp độ/loại kiểm thử để có bằng chứng đầy đủ:

| Requirement | Unit | Integration | System / E2E | Acceptance / UAT |
| --- | --- | --- | --- | --- |
| Tính đúng tổng tiền | Quy tắc tính độc lập | Pricing + voucher + tax | Checkout hoàn chỉnh | Người mua xác nhận tổng tiền dễ hiểu |
| Không thanh toán trùng | Hàm idempotency | DB/queue/consumer | Luồng retry toàn hệ thống | Nghiệp vụ đối soát giao dịch |
| Phân quyền đơn hàng | Policy function | API + identity store | Luồng người dùng | Xác nhận vai trò vận hành phù hợp |
| Hiệu năng checkout | Ít phù hợp để kết luận toàn hệ thống | Đo thành phần liên quan | Load/performance test | Đánh giá trải nghiệm trong bối cảnh thực |

Truy vết không yêu cầu mọi requirement phải có test ở mọi cấp độ. Cần chọn cấp độ có thể phát hiện failure của requirement với chi phí hợp lý và đủ bằng chứng cho rủi ro. Một unit test tốt không thay thế kiểm tra tích hợp nếu failure nằm ở transaction giữa các service.

## 13. Công cụ và cách tổ chức truy vết

### 13.1. Chọn mức độ quản lý phù hợp

| Quy mô / bối cảnh | Cách quản lý có thể phù hợp |
| --- | --- |
| Nhóm nhỏ, phạm vi gọn | Bảng RTM có ID, owner, test, result và evidence link |
| Nhiều nhóm, nhiều phiên bản | Công cụ quản lý requirement/test/defect với liên kết có kiểm soát |
| Test automation trong repository | Annotation/tag ID, file metadata, báo cáo CI và liên kết issue |
| Dự án có audit/tuân thủ | Baseline yêu cầu, lịch sử thay đổi, phê duyệt, bằng chứng có kiểm soát truy cập |
| Sản phẩm phát hành liên tục | Tự động tổng hợp link từ issue, test runner, build và defect tracker |

Không nên chọn công cụ chỉ vì có nhiều tính năng. Cần xác định ai cập nhật, lúc nào, dữ liệu nào là nguồn chuẩn, cách xử lý phiên bản và cách kiểm tra liên kết bị hỏng.

### 13.2. Quy tắc ID và phiên bản

Một quy ước ID hữu ích:

~~~text
REQ-PAY-03      Requirement
R-PAY-01        Risk
COND-PAY-02     Test condition
TC-PAY-02       Test case
EX-128          Test execution
BUG-217         Defect
EVID-128-01     Evidence artifact
~~~

ID nên ổn định và không phụ thuộc số dòng hoặc tên file dễ thay đổi. Nếu nội dung requirement đổi đáng kể, lưu version/baseline để biết test được thiết kế dựa trên phiên bản nào. Không tái sử dụng ID cũ cho một yêu cầu hoàn toàn khác.

### 13.3. Quy trình cập nhật RTM

1. Khi tạo requirement, cấp ID, owner, nguồn, phiên bản và trạng thái.
2. Khi phân tích yêu cầu, liên kết risk, objective và test condition.
3. Khi thiết kế test, liên kết test case/procedure và oracle.
4. Khi chạy test, gắn execution ID, build, môi trường, kết quả và evidence.
5. Khi phát hiện defect, liên kết defect với test, requirement và risk bị ảnh hưởng.
6. Khi yêu cầu thay đổi, review toàn bộ liên kết xuôi/ngược.
7. Trước phát hành, tạo báo cáo coverage và liệt kê khoảng trống/rủi ro chưa giải quyết.

## 14. Sai lầm thường gặp khi truy vết

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Chỉ gắn test ID vào requirement mà không có condition | Không biết test đang kiểm tra khía cạnh nào | Tách requirement thành condition cụ thể |
| Một test chung được gắn vào quá nhiều requirement | Coverage bị thổi phồng | Xác định assertion/evidence nào chứng minh từng requirement |
| Chỉ truy vết một chiều từ requirement đến test | Không phát hiện test mồ côi hoặc evidence sai build | Duy trì truy vết hai chiều |
| Chỉ truy vết requirement chức năng | Bỏ sót performance, security, operations, usability | Phân loại và truy vết cả yêu cầu phi chức năng |
| Có test nhưng không có oracle | Không thể kết luận đúng/sai đáng tin | Xác nhận acceptance criteria và nguồn expected |
| Có PASS nhưng không ghi build/environment | Kết quả không chứng minh phiên bản đang phát hành | Gắn execution ID và metadata |
| Không cập nhật RTM khi requirement đổi | Test chạy theo chính sách cũ | Kết hợp change management với impact analysis |
| Coi requirement có liên kết là đã PASS | Nhầm design coverage với execution/pass coverage | Báo riêng thiết kế, thực thi, kết quả và defect |
| Xóa test mồ côi ngay lập tức | Có thể mất kiểm tra cho risk hoặc defect lịch sử | Xác minh mục đích, owner và test thay thế |
| Duy trì RTM thủ công quá chi tiết nhưng không dùng | Tốn công, dữ liệu nhanh lỗi thời | Tập trung vào liên kết có giá trị quyết định và tự động hóa nơi hợp lý |

## 15. Bài tập thực hành

### Bài 1 — Phân rã một yêu cầu lớn

Yêu cầu: **“Khách có thể hoàn tiền cho đơn hàng đã thanh toán theo chính sách.”**

Hãy phân rã thành ít nhất bốn requirement/condition có thể kiểm thử. Mỗi condition cần có một test case và expected result.

**Gợi ý:**

- Đơn chưa thanh toán không được hoàn tiền.
- Đơn đã thanh toán và còn trong thời hạn được yêu cầu hoàn.
- Đơn đã hoàn toàn bộ không được hoàn lần thứ hai.
- Yêu cầu hoàn tiền bị từ chối từ nhà cung cấp phải giữ trạng thái và dữ liệu phù hợp.
- Retry cùng yêu cầu hoàn tiền không tạo hoàn tiền trùng.

Phải làm rõ “theo chính sách” gồm thời hạn, vai trò, loại hàng, phí giữ lại và cách xử lý một phần/toàn bộ; không tự suy ra oracle.

### Bài 2 — Tìm requirement mồ côi và test mồ côi

Một RTM có:

| Requirement | Test liên kết |
| --- | --- |
| REQ-01 Tạo đơn | TC-01, TC-02 |
| REQ-02 Phân quyền xem đơn | Không có |
| REQ-03 p95 checkout ≤ 2 giây | TC-03 (chỉ assert HTTP 200) |

Ngoài ra TC-99 kiểm tra retry nhưng không có requirement hoặc risk liên kết.

Hãy nêu vấn đề và hành động.

**Gợi ý:** REQ-02 là requirement chưa có bằng chứng kiểm thử/phương pháp khác. TC-03 có liên kết nhưng assertion chưa chứng minh p95; cần workload và phép đo. TC-99 là test mồ côi về truy vết, cần tìm risk/requirement về retry và idempotency hoặc xác định mục tiêu kỹ thuật hợp lệ.

### Bài 3 — Tính coverage đúng cách

Có 8 requirement:

- 7 có ít nhất một test condition.
- 6 có test case được thiết kế.
- 5 có ít nhất một test đã chạy.
- 3 có tất cả test bắt buộc PASS.

Tính bốn tỷ lệ tương ứng và giải thích vì sao không thể gọi tất cả là “coverage 87,5%”.

**Gợi ý:**

- Requirement design coverage: 7/8 = 87,5%.
- Requirement có test case: 6/8 = 75%.
- Requirement execution coverage: 5/8 = 62,5%.
- Requirement pass coverage theo tiêu chí “tất cả test bắt buộc PASS”: 3/8 = 37,5%.

Mỗi tỷ lệ dùng định nghĩa và mẫu số khác nhau. Báo cáo phải nêu rõ điều kiện tính.

### Bài 4 — Phân tích tác động khi requirement đổi

REQ-INV-02 thay từ “không bán vượt tồn kho” thành “đơn PENDING chưa giữ kho; chỉ khi CONFIRMED mới giữ kho”. Hãy xác định các liên kết cần review.

**Gợi ý:** State model, test condition về PENDING/CONFIRMED, dữ liệu tồn kho, hai request đồng thời, hủy/timeout, retry, DB transaction, API hiển thị số lượng còn và luồng nhân viên xác nhận. Kiểm tra các test cũ từng giả định PENDING đã giữ hàng.

### Bài 5 — Gắn evidence đúng yêu cầu

Một test bảo mật PASS vì UI không hiển thị nút “Xem đơn của người khác”. Bạn cần thêm bằng chứng gì để kết luận API không làm lộ dữ liệu?

**Gợi ý:** Dùng token của A gọi trực tiếp endpoint của B, kiểm tra mã phản hồi và body, xác nhận không có dữ liệu nhạy cảm, không thay đổi DB nếu thử ghi, lưu request/response đã khử định danh và liên kết với build.

### Bài 6 — Thiết kế một RTM nhỏ

Chọn một chức năng trong sản phẩm bạn biết. Tạo tối thiểu ba requirement, mỗi requirement có risk, test condition, test case, expected result, execution status và evidence cần lưu. Cố ý đưa vào một ca BLOCKED để luyện báo cáo rủi ro tồn dư.

**Gợi ý:** Không cần chọn nhiều chức năng. Ưu tiên requirement rõ, có ít nhất một biên, một trạng thái lỗi hoặc một quyền truy cập. Đảm bảo mỗi test có căn cứ và không dùng một kết quả PASS để đại diện cho mọi condition.

## 16. Checklist áp dụng trong dự án

- [ ] Mỗi requirement có ID, nguồn, owner, phiên bản và phạm vi áp dụng.
- [ ] Yêu cầu đã được review về độ rõ, nhất quán, kiểm chứng được và có tiêu chí chấp nhận.
- [ ] Requirement lớn đã được phân rã thành điều kiện kiểm thử đủ cụ thể.
- [ ] Các rủi ro và mục tiêu kiểm thử quan trọng được liên kết với requirement.
- [ ] Mỗi test condition/test case có oracle và nguồn expected result.
- [ ] Test case có tiền điều kiện, dữ liệu, bước, điểm quan sát và trạng thái.
- [ ] Execution được gắn với build, môi trường, thời điểm và người/runner thực hiện.
- [ ] Evidence đủ để người khác kiểm tra lại kết luận, được lưu an toàn.
- [ ] Truy vết hai chiều được duy trì; yêu cầu mồ côi và test mồ côi có lý do xử lý.
- [ ] Coverage phân biệt thiết kế, thực thi, PASS và risk coverage.
- [ ] Thay đổi requirement có impact analysis tới test, dữ liệu, môi trường và regression.
- [ ] FAIL, BLOCKED, NOT RUN, INCONCLUSIVE và rủi ro còn lại được báo riêng.
- [ ] RTM được cập nhật cùng vòng đời thay đổi, không chỉ hoàn thiện vào cuối dự án.

## 17. Ghi nhớ

**Truy vết nối điều cần xây dựng với điều cần kiểm tra và bằng chứng cho thấy điều đó đã được kiểm tra như thế nào.** Requirement không tự biến thành test; nó cần được phân rã thành condition, cụ thể hóa bằng test case có oracle, thực thi trên build/môi trường xác định và gắn với kết quả/evidence.

Truy vết hai chiều giúp biết một yêu cầu có được bảo vệ chưa, một test có còn căn cứ không, thay đổi tác động đến đâu và kết luận coverage có ý nghĩa gì. Khi được duy trì vừa đủ, nó biến kiểm thử từ một danh sách ca rời rạc thành **một chuỗi bằng chứng có thể giải thích, kiểm tra và dùng để ra quyết định**.
