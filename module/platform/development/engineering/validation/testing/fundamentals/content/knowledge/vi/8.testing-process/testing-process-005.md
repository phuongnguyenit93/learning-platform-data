# Thiết kế ca kiểm thử và xác định kết quả mong đợi

Một test case chỉ có giá trị khi người thực hiện biết **điều kiện nào cần kiểm tra, dữ liệu nào phải dùng, thao tác nào cần thực hiện và kết quả nào được xem là đúng**. Nếu chỉ ghi “nhập mã giảm giá rồi kiểm tra”, mỗi người có thể thử một giỏ hàng khác nhau, hiểu kết quả khác nhau và không thể so sánh bằng chứng. Nếu expected result được lấy từ chính phần mềm đang kiểm thử, một sai sót trong sản phẩm có thể bị lặp lại trong test và làm cho ca thử báo đạt giả.

Thiết kế ca kiểm thử (test case design) là quá trình chuyển yêu cầu, rủi ro và điều kiện kiểm tra thành các ca có thể thực hiện, lặp lại và đánh giá. **Xác định kết quả mong đợi (expected result)** là việc xác định trước đầu ra, trạng thái và hành vi cần quan sát dựa trên nguồn đáng tin cậy như yêu cầu đã duyệt, quy tắc nghiệp vụ, hợp đồng API hoặc phép tính độc lập.

Bài học thuộc chương **Quy trình kiểm thử** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Người học sẽ đi từ phân tích test basis đến thiết kế dữ liệu, lựa chọn kỹ thuật, xác định oracle, viết test case, ghi nhận kết quả và đánh giá mức bao phủ theo rủi ro.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt test basis, test condition, test scenario, test case, test procedure, test data và test oracle.
2. Xác định các trường thông tin cần có trong một test case để người khác có thể thực hiện và tái hiện.
3. Chọn nguồn đáng tin cậy để xác định expected result, kể cả với đầu ra, trạng thái và tác động phụ.
4. Áp dụng phân lớp tương đương, phân tích giá trị biên, bảng quyết định, chuyển trạng thái, luồng sử dụng và kỹ thuật kết hợp.
5. Thiết kế dữ liệu đại diện, dữ liệu biên, dữ liệu không hợp lệ và trạng thái tiền điều kiện.
6. Phân biệt kết quả pass, fail, blocked và not run; ghi bằng chứng có thể điều tra.
7. Đánh giá test case theo tính rõ ràng, tính độc lập, khả năng lặp lại, truy vết và mức giảm rủi ro.

## 2. Các khái niệm nền tảng

Các thuật ngữ sau có liên quan nhưng không thể dùng thay thế cho nhau:

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Test basis** | Tài liệu/thông tin làm căn cứ thiết kế kiểm thử | Yêu cầu SAVE10, API contract, quy tắc nghiệp vụ |
| **Test condition** | Khía cạnh hoặc thuộc tính có thể kiểm tra | Không tính giảm giá trên phí vận chuyển |
| **Test scenario** | Tình huống hoặc luồng sử dụng ở mức tổng quát | Khách áp mã hợp lệ vào giỏ hàng rồi xem tổng tiền |
| **Test case** | Tập hợp tiền điều kiện, dữ liệu, thao tác và kết quả mong đợi cụ thể | Giỏ 800.000đ, phí 30.000đ, mã SAVE10 còn hạn; tổng mong đợi 750.000đ |
| **Test data** | Dữ liệu dùng để thiết lập và thực hiện ca thử | 800.000, 30.000, SAVE10 |
| **Test procedure/script** | Trình tự thực hiện một hoặc nhiều test case | Tạo giỏ, áp mã, gọi API báo giá, lưu response |
| **Test oracle** | Nguồn/cách xác định kết quả mong đợi | Công thức được duyệt, bảng tham chiếu độc lập |
| **Expected result** | Kết quả phải quan sát được nếu hệ thống đáp ứng tiêu chí | discount=80.000đ, total=750.000đ |
| **Actual result** | Kết quả thực tế khi thực thi | API trả discount=83.000đ, total=747.000đ |
| **Test result/status** | Kết luận của lần thực hiện | PASS, FAIL, BLOCKED, NOT RUN |

Một **test scenario** có thể được triển khai bằng nhiều test case. Ví dụ, scenario “áp dụng mã giảm giá” có các ca mã hợp lệ, hết hạn, sai điều kiện, sát mức trần, phí giao hàng bằng 0 và request lặp. Một test case có thể được thực hiện bằng tay hoặc qua script tự động; cách thực thi không làm thay đổi căn cứ expected.

### 2.1. Test basis đến từ đâu?

Test basis cần có nguồn và phiên bản có thể xác định. Tùy dự án, nó có thể gồm:

- Yêu cầu chức năng và phi chức năng đã được duyệt.
- Acceptance criteria, user story và quy tắc nghiệp vụ.
- Hợp đồng API, schema, giao thức tích hợp và tài liệu giao diện.
- Thiết kế, sơ đồ trạng thái, mô hình dữ liệu và kiến trúc.
- Tiêu chuẩn nội bộ, hợp đồng, chính sách bảo mật hoặc quy định pháp lý có áp dụng.
- Dữ liệu vận hành, sự cố trước đây, phản hồi người dùng và phân tích rủi ro.

Nếu test basis thiếu, mâu thuẫn hoặc chưa được phê duyệt, ghi nhận câu hỏi cần làm rõ. Không tự biến giả định của người kiểm thử thành chính sách sản phẩm.

### 2.2. Một test case trả lời được những gì?

Một ca thử tốt trả lời được:

1. **Vì sao chạy?** Yêu cầu hoặc rủi ro nào cần bằng chứng?
2. **Kiểm tra điều gì?** Hành vi/điều kiện cụ thể nào?
3. **Bắt đầu từ đâu?** Phiên bản, môi trường và trạng thái ban đầu?
4. **Dùng gì?** Dữ liệu, tài khoản, quyền và phụ thuộc?
5. **Làm thế nào?** Các bước hoặc request cụ thể?
6. **Mong đợi gì?** Đầu ra, trạng thái, tác động và thông báo nào?
7. **Bằng chứng nào được giữ?** Log, response, ảnh chụp, mã giao dịch hoặc số đo?

Nếu người khác không thể thực hiện lại mà không phải hỏi thêm những thông tin quan trọng, test case còn thiếu chi tiết.

## 3. Cấu trúc một test case

Không có mẫu duy nhất cho mọi tổ chức, nhưng một test case thường có các trường:

| Trường | Mục đích | Nội dung minh họa |
|---|---|---|
| **Test ID** | Định danh ổn định | TC-PRICE-001 |
| **Title** | Mô tả ngắn điều cần kiểm tra | Xác minh SAVE10 không giảm phí giao hàng |
| **Requirement/Risk ID** | Truy vết test basis | REQ-PRICE-01, RISK-PRICE-02 |
| **Objective** | Nêu mục tiêu | Phát hiện sai cơ sở tính giảm giá |
| **Priority** | Thứ tự ưu tiên theo rủi ro | High |
| **Preconditions** | Trạng thái phải có trước khi chạy | Giỏ hàng hợp lệ, mã còn hạn, chưa có ưu đãi khác |
| **Environment/build** | Điều kiện kỹ thuật | Build 2.4.1, staging, API contract v3 |
| **Test data** | Giá trị cụ thể | Tiền hàng 800.000đ, phí 30.000đ |
| **Steps/actions** | Thao tác hoặc request | Áp dụng SAVE10 và lấy báo giá |
| **Expected result** | Kết quả cần đạt | Giảm 80.000đ, tổng 750.000đ |
| **Postconditions/cleanup** | Trạng thái sau chạy và cách dọn dữ liệu | Không tạo giao dịch thanh toán; xóa giỏ thử nếu cần |
| **Evidence** | Bằng chứng cần lưu | Request/response, timestamp, log đã ẩn dữ liệu nhạy cảm |
| **Execution result** | Kết quả của lần chạy cụ thể | Actual, PASS/FAIL/BLOCKED, người chạy, thời điểm |

**Test case thiết kế** và **kết quả thực thi** nên được phân biệt. Một test case là tài sản kiểm thử có thể chạy nhiều lần; mỗi lần chạy có build, môi trường, actual result và trạng thái riêng. Không ghi đè kết quả của lần chạy trước nếu cần giữ lịch sử.

### 3.1. Tiền điều kiện và hậu điều kiện

**Precondition** mô tả trạng thái cần có trước khi thực hiện. Ví dụ: tài khoản đang hoạt động, giỏ hàng có đúng sản phẩm, mã khuyến mãi chưa hết hạn. Nếu tiền điều kiện không đúng, kết quả của test có thể không còn ý nghĩa.

**Postcondition** mô tả trạng thái sau thao tác. Ví dụ: đơn hàng ở trạng thái “chờ thanh toán”, số dư không bị trừ, mã giảm giá chưa bị đánh dấu đã sử dụng khi báo giá thất bại. Postcondition đặc biệt quan trọng với thao tác ghi dữ liệu, giao dịch, retry và kiểm thử phân quyền.

Không dùng tiền điều kiện để “đặt sẵn” kết quả mà test cần chứng minh. Ví dụ, nếu mục tiêu là xác minh hệ thống chỉ cho phép một tài khoản sử dụng mã một lần, không thể đặt tiền điều kiện rằng mã đã bị đánh dấu sử dụng trước khi test rồi kết luận hành vi từ chối là đúng. Phải thiết lập trạng thái theo đúng kịch bản.

### 3.2. Một bước có thể có nhiều expected result

Kết quả mong đợi không chỉ là dòng chữ trên giao diện. Một thao tác có thể cần kiểm tra:

- Response API và HTTP status.
- Các trường dữ liệu, kiểu, đơn vị và giá trị.
- Trạng thái bền vững trong cơ sở dữ liệu.
- Số lượng bản ghi/giao dịch được tạo.
- Thông báo hoặc nội dung hiển thị.
- Quyền truy cập sau thao tác.
- Log/audit event hoặc thông điệp được phát ra.
- Không xảy ra tác động không mong muốn (ví dụ không trừ tiền khi thanh toán bị từ chối).

Chỉ kiểm tra UI báo “Thành công” chưa đủ để chứng minh giao dịch thực sự được ghi nhận đúng. Ngược lại, kiểm tra trực tiếp database cũng không thay thế đánh giá trải nghiệm người dùng khi yêu cầu liên quan đến nội dung hiển thị.

## 4. Xác định expected result và test oracle

**Expected result** là kết quả dự kiến cho một điều kiện cụ thể. **Test oracle** là nguồn hoặc phương pháp giúp xác định kết quả đó. Đây là phần quan trọng nhất để test có thể kết luận khách quan.

### 4.1. Các nguồn oracle thường gặp

| Nguồn | Khi phù hợp | Lưu ý |
|---|---|---|
| Yêu cầu/acceptance criteria đã duyệt | Hành vi nghiệp vụ được mô tả rõ | Phải đúng phiên bản và phạm vi |
| API contract/schema | Cấu trúc, kiểu dữ liệu, status và lỗi API | Contract không luôn mô tả toàn bộ tác động nghiệp vụ |
| Quy tắc nghiệp vụ/công thức độc lập | Tính tiền, thuế, giới hạn, phân bổ | Kiểm tra đơn vị, làm tròn, thứ tự và giả định |
| Bảng tham chiếu/dữ liệu chuẩn | Đối chiếu danh mục hoặc kết quả chuẩn | Phải biết nguồn và thời điểm cập nhật |
| Bất biến (invariant) | Điều kiện luôn phải đúng trong miền áp dụng | Ví dụ số ghế đã bán không vượt số ghế khả dụng |
| Mô hình trạng thái | Kiểm tra chuyển trạng thái hợp lệ/không hợp lệ | Mô hình phải được xác nhận |
| Chuyên gia/người có thẩm quyền | Quy tắc phức tạp hoặc cần diễn giải miền nghiệp vụ | Ghi lại quyết định và người xác nhận |
| Hệ thống tham chiếu | So sánh hành vi với hệ thống chuẩn | Phải xác minh hệ thống tham chiếu thực sự đáng tin |

Không có oracle hoàn hảo cho mọi loại kiểm thử. Với usability, expected result có thể là tiêu chí tác vụ và quan sát người dùng; với hiệu năng, oracle là ngưỡng đo cùng điều kiện tải; với bảo mật, oracle có thể là ma trận quyền và hành vi từ chối.

### 4.2. Tính expected độc lập với sản phẩm

Giả sử đặc tả mã SAVE10:

- Giảm 10% trên tiền hàng, không tính phí giao.
- Mức giảm tối đa 100.000 đồng.
- Phần lẻ làm tròn xuống đến đồng nguyên.
- Phí giao hàng cộng sau khi giảm.

Oracle tính độc lập:

~~~text
discount = min(floor(item_amount * 10 / 100), 100000)
total    = item_amount - discount + shipping_fee
~~~

Với tiền hàng 800.000đ, phí giao 30.000đ:

- Giảm giá = 80.000đ.
- Tổng phải trả = 800.000 − 80.000 + 30.000 = **750.000đ**.

Nếu phần mềm trả 747.000đ, không được dùng 747.000đ làm expected chỉ vì “đó là kết quả hiện tại”. Cần đối chiếu với quy tắc đã duyệt và xác minh dữ liệu, môi trường, phiên bản.

### 4.3. Tránh oracle yếu hoặc tự tham chiếu

Các tình huống thường gây kết luận sai:

- **Lấy actual làm expected:** test chỉ lặp lại hành vi đang kiểm tra, không phát hiện sai.
- **Sao chép cùng logic vào test:** code sản phẩm và test có thể cùng mắc một lỗi về công thức.
- **Dựa vào cảm giác:** “giao diện nhìn ổn” không phải tiêu chí đủ rõ nếu yêu cầu cần đo khả dụng.
- **So sánh với dữ liệu cũ không xác minh:** bảng tham chiếu có thể đã lỗi thời.
- **Không xác định tolerance:** kết quả đo hiệu năng hoặc tính toán số thực có thể dao động; tiêu chí cần quy định dung sai và cách làm tròn.
- **Bỏ qua trạng thái:** một response đúng nhưng lưu sai trạng thái hoặc phát sinh giao dịch ngoài mong muốn vẫn là sai lệch.

Nếu không thể biết chính xác một giá trị đơn lẻ, có thể dùng **bất biến, quan hệ giữa các đầu ra, metamorphic relation hoặc tolerance đã được duyệt**. Phải mô tả rõ điều gì được chấp nhận và vì sao.

### 4.4. Kết quả không xác định duy nhất

Một số chức năng có tính ngẫu nhiên, thời gian thực, dữ liệu bên ngoài hoặc thuật toán gần đúng. Khi đó, expected result có thể là:

- Một khoảng giá trị được chấp nhận.
- Một điều kiện/bất biến phải luôn đúng.
- Một phân phối hoặc ngưỡng thống kê trên số lần chạy đủ lớn.
- Một trạng thái cuối được cho phép trong các nhánh đã định nghĩa.
- Một kết quả phụ thuộc dịch vụ bên ngoài được kiểm soát bằng stub/sandbox và contract.

Ví dụ, gợi ý tìm kiếm có thể thay đổi thứ tự giữa các kết quả có điểm tương đương; yêu cầu có thể chỉ quy định nhóm kết quả phù hợp phải nằm trong top N. Không nên ép một thứ tự cố định nếu đặc tả không yêu cầu.

## 5. Quy trình thiết kế test case

Một quy trình có thể áp dụng theo tám bước:

### Bước 1 – Xác định test basis và phiên bản

Thu thập yêu cầu, acceptance criteria, contract, thiết kế, quy tắc nghiệp vụ và thông tin rủi ro. Ghi ID, phiên bản, trạng thái phê duyệt và câu hỏi chưa rõ. Không thiết kế expected từ tài liệu đã lỗi thời.

### Bước 2 – Xác định mục tiêu và test condition

Hỏi cần chứng minh điều gì và hậu quả nào cần ngăn ngừa/phát hiện. Tách yêu cầu rộng thành các condition như “không giảm phí giao”, “không vượt mức trần”, “mã hết hạn không được áp dụng”.

### Bước 3 – Phân tích điều kiện, trạng thái và dữ liệu

Xác định lớp tương đương, ranh giới, tổ hợp điều kiện, trạng thái trước/sau, vai trò và phụ thuộc. Với yêu cầu phức tạp, dùng decision table hoặc state transition model.

### Bước 4 – Chọn kỹ thuật và cấp độ

Chọn kỹ thuật có khả năng bộc lộ defect mục tiêu; quyết định test ở cấp unit/component, integration, system hay acceptance. Cân nhắc kiểm thử tĩnh/động và chức năng/phi chức năng.

### Bước 5 – Xác định oracle và expected result

Gắn expected với nguồn có thẩm quyền hoặc phép tính độc lập. Nêu rõ đơn vị, tolerance, trạng thái, thông báo và tác động phụ. Nếu chưa rõ, ghi open question.

### Bước 6 – Chuẩn bị test data và môi trường

Tạo dữ liệu đại diện và dữ liệu biên, tài khoản/quyền, cấu hình, phiên bản dịch vụ phụ thuộc và trạng thái ban đầu. Bảo đảm dữ liệu có thể reset hoặc cô lập.

### Bước 7 – Viết test case và review

Viết ID, mục tiêu, tiền điều kiện, bước, dữ liệu, expected, hậu điều kiện, bằng chứng và liên kết requirement/risk. Review tính rõ ràng, khả năng lặp lại, tính độc lập và mức bao phủ.

### Bước 8 – Thực thi, ghi kết quả và cải tiến

Ghi actual, PASS/FAIL/BLOCKED/NOT RUN, defect và bằng chứng. Khi phát hiện sai lệch hoặc yêu cầu thay đổi, cập nhật test case, dữ liệu, oracle và truy vết.

## 6. Kỹ thuật thiết kế test case

Không phải kỹ thuật nào cũng phù hợp mọi bài toán. Có thể kết hợp các kỹ thuật dưới đây theo cấu trúc yêu cầu và rủi ro.

### 6.1. Phân lớp tương đương (equivalence partitioning)

Chia đầu vào thành các nhóm mà các giá trị trong cùng nhóm được kỳ vọng xử lý tương tự. Chọn một hoặc một số đại diện trong mỗi nhóm.

Ví dụ, hệ thống chấp nhận số lượng sản phẩm là số nguyên từ **1 đến 99**:

| Lớp | Ví dụ đại diện | Expected |
|---|---:|---|
| Nhỏ hơn giới hạn | 0 | Từ chối |
| Trong miền hợp lệ | 10 | Chấp nhận |
| Lớn hơn giới hạn | 100 | Từ chối |
| Sai kiểu | "mười" | Từ chối theo contract |
| Thiếu/null | null hoặc không có trường | Xử lý theo quy tắc bắt buộc/tùy chọn đã duyệt |

Phân lớp giúp giảm số lượng test mà vẫn kiểm tra các nhóm hành vi khác nhau. Nhưng không nên cho rằng mọi giá trị trong một lớp chắc chắn tương đương nếu có quy tắc khác (ví dụ quyền, trạng thái, mã đặc biệt) làm thay đổi hành vi.

### 6.2. Phân tích giá trị biên (boundary value analysis)

Defect thường xuất hiện ở ranh giới vì điều kiện >, >=, <=, làm tròn hoặc giới hạn bị viết sai. Với miền 1–99, các giá trị hữu ích gồm **0, 1, 2, 98, 99, 100**.

Với trần giảm giá 100.000đ và tỷ lệ 10%, ngưỡng tiền hàng là 1.000.000đ:

| Tiền hàng | 10% trước trần | Khoản giảm mong đợi |
|---:|---:|---:|
| 999.999đ | 99.999,9đ | 99.999đ nếu làm tròn xuống |
| 1.000.000đ | 100.000đ | 100.000đ |
| 1.000.001đ | 100.000,1đ | 100.000đ do áp trần |

Tùy phương pháp, có thể chọn hai giá trị sát biên (boundary values) hoặc thêm giá trị ngay bên trong/ngoài biên. Đặc tả phải nói rõ cách làm tròn và đơn vị trước khi chốt expected.

### 6.3. Bảng quyết định (decision table testing)

Khi kết quả phụ thuộc nhiều điều kiện kết hợp, lập bảng điều kiện–hành động để tránh bỏ sót tổ hợp.

Ví dụ mã giảm giá chỉ được áp dụng khi mã hợp lệ, giỏ đủ điều kiện và mã còn lượt:

| Quy tắc | Mã hợp lệ | Giỏ đủ điều kiện | Còn lượt | Hành động |
|---|---|---|---|---|
| D1 | Có | Có | Có | Áp dụng mã |
| D2 | Không | Có | Có | Từ chối mã |
| D3 | Có | Không | Có | Không áp dụng cho giỏ |
| D4 | Có | Có | Không | Từ chối do hết lượt |

Bảng trên là một tập quy tắc minh họa. Nếu nhiều điều kiện cùng sai, cần xác định thứ tự ưu tiên thông báo hoặc cách xử lý trong đặc tả. Với nhiều điều kiện nhị phân, số tổ hợp tăng nhanh; chọn tổ hợp theo rủi ro hoặc dùng kỹ thuật giảm tổ hợp phù hợp, không bỏ qua điều kiện bắt buộc.

### 6.4. Kiểm thử chuyển trạng thái (state transition testing)

Khi hành vi phụ thuộc trạng thái hiện tại và lịch sử, cần kiểm tra trạng thái hợp lệ, chuyển đổi hợp lệ và chuyển đổi bị cấm.

Ví dụ đơn hàng:

~~~text
NEW -> PENDING_PAYMENT -> PAID -> FULFILLING -> SHIPPED -> COMPLETED
  |             |
  +-> CANCELLED +-> CANCELLED (nếu chính sách cho phép)
~~~

Các test condition:

- Đơn mới có thể chuyển sang chờ thanh toán.
- Thanh toán thành công chuyển sang PAID.
- Đơn đã giao không thể quay về NEW.
- Callback thanh toán lặp không tạo thêm lần ghi nhận.
- Hủy đơn chỉ được phép ở trạng thái và thời điểm được quy định.

Nên kiểm tra cả chuyển trạng thái hợp lệ và bất hợp lệ. Sơ đồ phải được xác nhận với chủ sở hữu nghiệp vụ; không tự suy ra mọi chuyển đổi từ tên trạng thái.

### 6.5. Kiểm thử dựa trên use case/scenario

Kỹ thuật này kiểm tra luồng tương tác có ý nghĩa với người dùng, bao gồm luồng chính, nhánh thay thế và ngoại lệ.

Ví dụ “Mua hàng”:

1. Khách đăng nhập và có giỏ hàng hợp lệ.
2. Chọn địa chỉ giao hàng.
3. Áp mã khuyến mãi.
4. Chọn phương thức thanh toán.
5. Xác nhận đơn và nhận kết quả.

Các nhánh cần xem xét: mã hết hạn, địa chỉ không phục vụ, thanh toán bị từ chối, timeout sau khi cổng thanh toán đã xử lý, khách nhấn nút nhiều lần. Test scenario giúp giữ bối cảnh người dùng, còn test case cụ thể hóa dữ liệu và expected từng nhánh.

### 6.6. Kiểm thử kết hợp (pairwise/combinatorial)

Khi nhiều tham số có thể kết hợp (trình duyệt, hệ điều hành, phương thức thanh toán, loại tài khoản, ngôn ngữ), thử toàn bộ tổ hợp có thể quá tốn kém. Pairwise chọn tập hợp sao cho mỗi cặp giá trị của hai tham số xuất hiện ít nhất một lần trong tập test.

Ví dụ tham số:

- Trình duyệt: Chrome, Firefox, Safari.
- Hệ điều hành: Windows, macOS, iOS.
- Thanh toán: thẻ, ví.

Pairwise có thể giảm số tổ hợp cần chạy, nhưng **không bảo đảm** phát hiện lỗi chỉ xuất hiện khi ba hoặc nhiều điều kiện tương tác cùng lúc. Với rủi ro cao, cần test tổ hợp cụ thể hoặc mức kết hợp sâu hơn.

### 6.7. Dựa trên kinh nghiệm và kiểm thử khám phá

Người kiểm thử sử dụng kiến thức miền, defect lịch sử và hành vi bất thường để đặt giả thuyết:

- Bấm nút hai lần hoặc refresh trong lúc thanh toán.
- Mất mạng ngay sau khi gửi request.
- Dùng ký tự Unicode, khoảng trắng, dữ liệu rất dài.
- Thay đổi quyền hoặc trạng thái giữa hai bước.
- Mở hai tab cùng chỉnh một bản ghi.

Exploratory testing không có nghĩa làm tùy tiện. Có thể đặt **session charter** (mục tiêu, phạm vi, thời gian), ghi bước đã thử, dữ liệu, quan sát, giả thuyết và phát hiện để có thể tái hiện.

### 6.8. Metamorphic testing khi khó có oracle đơn lẻ

Một số bài toán khó xác định chính xác output cho mọi đầu vào. Khi đó, có thể kiểm tra quan hệ giữa các lần chạy (metamorphic relation).

Ví dụ, nếu đặc tả nói thêm một sản phẩm không áp mã vào giỏ không được làm giảm tổng tiền hiện tại, có thể kiểm tra quan hệ giữa hai báo giá trước/sau thay đổi. Hoặc khi sắp xếp danh sách theo thứ tự tăng dần, mọi phần tử sau phải không nhỏ hơn phần tử trước.

Quan hệ này phải được suy ra từ yêu cầu hoặc tính chất miền đã xác nhận. Không tự coi một trực giác là bất biến.

## 7. Ví dụ xuyên suốt: thiết kế test case cho mã SAVE10

Giả sử test basis đã được chủ sở hữu phê duyệt:

**REQ-PRICE-01:** Mã SAVE10 hợp lệ giảm 10% trên tiền hàng, không tính phí giao hàng; khoản giảm tối đa 100.000đ; phần lẻ làm tròn xuống đến đồng nguyên; phí giao hàng được cộng sau khi giảm. Nếu mã hết hạn hoặc không hợp lệ, khoản giảm bằng 0.

### 7.1. Tách test condition

| Condition ID | Điều cần kiểm tra | Kỹ thuật gợi ý |
|---|---|---|
| C-01 | Mã hợp lệ áp dụng 10% trên tiền hàng | Luồng chính/phân lớp |
| C-02 | Phí giao hàng không bị giảm | Phân lớp và dữ liệu phân biệt |
| C-03 | Khoản giảm không vượt 100.000đ | Giá trị biên |
| C-04 | Phần lẻ được làm tròn xuống | Giá trị biên |
| C-05 | Mã hết hạn không được áp dụng | Chuyển trạng thái/thời gian |
| C-06 | Mã không hợp lệ có khoản giảm bằng 0 | Phân lớp tương đương |

### 7.2. Tính expected result độc lập

~~~text
discount = min(floor(item_amount * 10 / 100), 100000)
total    = item_amount - discount + shipping_fee
~~~

Ví dụ:

| Test data | Expected discount | Expected total |
|---|---:|---:|
| Tiền hàng 800.000đ, phí 30.000đ, mã hợp lệ | 80.000đ | **750.000đ** |
| Tiền hàng 1.500.000đ, phí 30.000đ, mã hợp lệ | 100.000đ | **1.430.000đ** |
| Tiền hàng 999.999đ, phí 1đ, mã hợp lệ | 99.999đ | **900.001đ** |
| Tiền hàng 800.000đ, phí 30.000đ, mã hết hạn | 0đ | **830.000đ** |
| Tiền hàng 800.000đ, phí 0đ, mã hợp lệ | 80.000đ | **720.000đ** |

Lưu ý: dữ liệu phí vận chuyển **dương** ở trường hợp chưa chạm trần là quan trọng để phát hiện defect tính giảm cả phí. Nếu chỉ thử phí bằng 0, cách tính sai và đúng có thể cho cùng kết quả.

### 7.3. Test case chi tiết

| Trường | Nội dung |
|---|---|
| Test ID | TC-PRICE-001 |
| Title | Xác minh SAVE10 không giảm phí giao hàng |
| Requirement | REQ-PRICE-01 |
| Condition | C-01, C-02 |
| Priority | High |
| Preconditions | Giỏ hàng tồn tại; mã SAVE10 đang hoạt động; không có mã/ưu đãi khác; tiền tệ VND |
| Environment | Build được chỉ định trên staging; API báo giá khả dụng |
| Data | item_amount=800000; shipping_fee=30000; code=SAVE10 |
| Steps | 1. Tạo/chuẩn bị giỏ hàng. 2. Gửi yêu cầu áp dụng SAVE10. 3. Đọc response báo giá và trạng thái giỏ |
| Expected | discount=80000; shipping_fee=30000; total=750000; không tạo giao dịch thanh toán |
| Cleanup | Xóa giỏ thử hoặc đưa về trạng thái ban đầu |
| Evidence | Request/response, build ID, timestamp, log liên quan đã ẩn dữ liệu nhạy cảm |

### 7.4. Danh sách test case bổ sung

| Test ID | Dữ liệu/điều kiện | Expected | Condition |
|---|---|---|---|
| TC-PRICE-002 | 1.500.000đ, phí 30.000đ, mã hợp lệ | Giảm 100.000đ; tổng 1.430.000đ | C-03 |
| TC-PRICE-003 | 999.999đ, phí 1đ, mã hợp lệ | Giảm 99.999đ; tổng 900.001đ | C-04 |
| TC-PRICE-004 | 800.000đ, phí 30.000đ, mã hết hạn | Giảm 0đ; tổng 830.000đ; phản hồi mã theo contract | C-05 |
| TC-PRICE-005 | 800.000đ, phí 0đ, mã hợp lệ | Giảm 80.000đ; tổng 720.000đ | C-01 |
| TC-PRICE-006 | 800.000đ, phí 30.000đ, mã không tồn tại | Giảm 0đ; lỗi nghiệp vụ theo contract; không thay đổi trạng thái không mong muốn | C-06 |

Các test case trên chỉ bao phủ quy tắc đã nêu. Nếu yêu cầu còn thuế, nhiều mã, số tiền âm, hoàn tiền, dùng mã đồng thời hoặc giới hạn lượt sử dụng, cần bổ sung test condition tương ứng.

## 8. Thiết kế test case cho API và giao diện

Cùng một yêu cầu có thể cần expected ở nhiều lớp:

| Lớp | Ví dụ kiểm tra | Expected |
|---|---|---|
| Unit/component | Hàm tính khoản giảm | Trả đúng discount và total với dữ liệu đã chọn |
| API | Gửi request báo giá | Status/schema/field và giá trị theo contract |
| Integration | API gọi dịch vụ khuyến mãi và đơn hàng | Dữ liệu giữa các thành phần nhất quán |
| Database/state | Đọc trạng thái đơn và khuyến mãi | Không tạo thanh toán khi mới báo giá; mã được tiêu thụ đúng thời điểm theo quy tắc |
| UI | Hiển thị thành phần giá | Tiền hàng, giảm, phí và tổng rõ ràng, không lệch response |
| End-to-end | Khách hoàn tất mua hàng | Trạng thái đơn, giao dịch, vé/biên nhận phù hợp toàn luồng |

Không phải test case nào cũng cần kiểm tra tất cả lớp. Chọn điểm quan sát phù hợp với mục tiêu và chi phí. Ví dụ, unit test không cần kiểm tra giao diện; test end-to-end không nên cố xác nhận mọi nhánh số học vì chẩn đoán sẽ khó và chạy chậm.

### 8.1. Kiểm tra trạng thái và tác động phụ

Với thao tác “áp mã”, expected result có thể bao gồm:

- Báo giá trả đúng số tiền.
- Giỏ hàng vẫn giữ sản phẩm và số lượng.
- Mã không bị đánh dấu đã dùng nếu quy tắc chỉ tiêu thụ mã sau thanh toán.
- Không phát sinh giao dịch thanh toán.
- Gửi sự kiện/audit theo yêu cầu, nếu có.

Nếu chỉ assert tổng tiền, một lỗi phụ như tiêu thụ mã quá sớm có thể bị bỏ sót. Hãy đọc test basis để quyết định trạng thái nào thuộc phạm vi ca thử.

## 9. Thiết kế test data và môi trường

### 9.1. Nguyên tắc chuẩn bị dữ liệu

Test data nên:

- **Đại diện:** phản ánh lớp dữ liệu và cách sử dụng thực tế.
- **Có chủ đích:** mỗi giá trị giúp kiểm tra một condition hoặc rủi ro.
- **Có thể tái lập:** biết nguồn tạo, trạng thái ban đầu và cách reset.
- **Cô lập:** tránh test khác làm thay đổi dữ liệu đang dùng.
- **An toàn:** không lộ dữ liệu cá nhân, bí mật hoặc thông tin thanh toán thật.
- **Đủ biên và ngoại lệ:** bao gồm dữ liệu nhỏ/lớn, rỗng, sai kiểu, hết hạn và trạng thái bất thường.

Không nên dùng một tài khoản dùng chung cho nhiều ca kiểm thử đồng thời nếu trạng thái của tài khoản có thể bị thay đổi. Với test idempotency hoặc tranh chấp, cần định danh giao dịch và dữ liệu riêng cho từng lần chạy.

### 9.2. Dữ liệu thử và test environment

Ghi nhận:

1. Build/commit, cấu hình và feature flags.
2. Môi trường (local, CI, integration, staging, production monitoring).
3. Tài khoản, vai trò và quyền cần thiết.
4. Dữ liệu gốc, dữ liệu sinh ra, cách làm sạch/reset.
5. Phiên bản dịch vụ phụ thuộc, mock/stub/sandbox hay endpoint thật.
6. Đồng hồ, múi giờ, thiết bị, trình duyệt, mạng khi có liên quan.
7. Log/trace/metric và cách lưu bằng chứng.

Test case chạy ở môi trường khác nhau có thể cho kết quả khác vì cấu hình, dữ liệu, quyền và phụ thuộc. Không kết luận hệ thống sai nếu môi trường không thỏa tiền điều kiện; ghi BLOCKED và điều tra nguyên nhân.

### 9.3. Dùng dữ liệu giả lập và dữ liệu thật

Mock/stub hữu ích để kiểm tra thành phần độc lập, mô phỏng timeout hoặc phản hồi hiếm. Tuy nhiên, mock không chứng minh tích hợp với đối tác thật hoạt động đúng. Nên phối hợp:

- Unit/component test với dependency giả lập.
- Integration test trên dịch vụ sandbox hoặc môi trường tích hợp.
- System/acceptance test trên môi trường đại diện.
- Kiểm tra vận hành sau phát hành theo quy trình được phép.

Khi dùng dữ liệu thật hoặc gần thật, cần tuân thủ chính sách bảo vệ dữ liệu, ẩn danh và quyền truy cập. Không đưa token, mật khẩu, số thẻ hoặc dữ liệu cá nhân thô vào test report.

## 10. Review chất lượng test case

Trước khi thực thi, review test case theo các câu hỏi:

| Tiêu chí | Câu hỏi review |
|---|---|
| Truy vết | Có requirement/risk ID và test basis đúng phiên bản không? |
| Rõ ràng | Người khác có thể hiểu và chạy không cần đoán không? |
| Expected độc lập | Kết quả mong đợi có nguồn đáng tin, không sao chép actual không? |
| Tập trung | Ca thử có mục tiêu rõ hay đang trộn quá nhiều điều kiện? |
| Dữ liệu | Dữ liệu có thực sự phân biệt hành vi đúng/sai không? |
| Tiền điều kiện | Có thể thiết lập và xác minh trạng thái ban đầu không? |
| Hậu điều kiện | Có kiểm tra tác động phụ và dọn dữ liệu phù hợp không? |
| Lặp lại | Có kiểm soát thời gian, ngẫu nhiên, trạng thái và phụ thuộc không? |
| Bằng chứng | Có lưu actual, log, response và môi trường cần thiết không? |
| Rủi ro | Mức ưu tiên phản ánh hậu quả nếu defect bị bỏ sót không? |

### 10.1. Tránh test case quá lớn hoặc quá nhỏ

- **Quá lớn:** một ca vừa tạo tài khoản, đặt hàng, thanh toán, hoàn tiền, đổi mật khẩu và hủy đơn. Khi fail khó xác định bước gây sai, setup dài và dễ phụ thuộc.
- **Quá nhỏ:** mỗi assertion đơn giản bị tách thành test case độc lập nhưng không kiểm tra được hành vi có ý nghĩa, làm bộ test phình to và khó quản lý.

Chọn ranh giới theo **mục tiêu kiểm thử, mức cô lập, khả năng tái sử dụng và khả năng chẩn đoán**. Một test case nên kiểm tra một mục tiêu chính; có thể có nhiều assertion liên quan đến cùng mục tiêu.

### 10.2. Tính độc lập và thứ tự thực thi

Test case nên độc lập khi có thể: một test không dựa vào dữ liệu còn sót từ test trước. Nếu phụ thuộc trạng thái là bản chất của kịch bản, hãy ghi rõ chuỗi và cách khôi phục.

Ví dụ, test “mã chỉ dùng một lần” cần hai lần áp mã hoặc hai giao dịch theo thứ tự. Có thể viết thành một scenario gồm các bước liên tiếp, hoặc hai test có fixture chung được kiểm soát. Không để kết quả phụ thuộc vào test chạy ngẫu nhiên trước đó.

## 11. Thực thi và phân loại kết quả

Sau khi chạy, so sánh **actual result** với expected trong đúng điều kiện:

- **PASS:** actual phù hợp expected và các bằng chứng cần thiết đã được xác nhận.
- **FAIL:** actual khác expected, có sai lệch được xác nhận; cần ghi defect hoặc liên kết vấn đề hiện có.
- **BLOCKED:** chưa thể chạy hoặc kết luận do môi trường, quyền, dữ liệu, phụ thuộc hoặc test basis chưa sẵn sàng.
- **NOT RUN:** chưa thực hiện.
- **SKIPPED/NOT APPLICABLE:** bỏ qua có lý do được ghi nhận theo quy trình nhóm.

Một framework báo test failed không tự động chứng minh sản phẩm có defect. Nguyên nhân có thể nằm ở test script, expected, dữ liệu hoặc môi trường. Phân loại trước khi tạo defect.

### 11.1. Ví dụ ghi nhận actual

| Trường | Nội dung |
|---|---|
| Test ID | TC-PRICE-001 |
| Build/environment | Build 2.4.1 / staging |
| Expected | discount=80.000đ; total=750.000đ |
| Actual | discount=83.000đ; total=747.000đ |
| Result | FAIL |
| Evidence | Request/response, timestamp, dữ liệu giỏ hàng, log đã che thông tin nhạy cảm |
| Issue | Có thể liên quan việc tính giảm trên phí giao; cần xác minh nguyên nhân |

Tách **điều đã quan sát** (“API trả 747.000đ”) khỏi **giả thuyết** (“có thể công thức cộng phí giao vào cơ sở tính”). Không khẳng định nguyên nhân nếu chưa kiểm tra mã/luồng dữ liệu.

### 11.2. Confirmation testing và regression testing

Sau khi sửa defect:

- **Confirmation testing/re-testing:** chạy lại ca đã phát hiện sai lệch để xác nhận lỗi cụ thể đã được sửa.
- **Regression testing:** chạy các ca liên quan để tìm lỗi phát sinh do thay đổi hoặc tác động ngoài dự kiến.

Ví dụ sửa công thức giảm giá cần chạy lại TC-PRICE-001, đồng thời chạy ca trần giảm, làm tròn, mã hết hạn, phí bằng 0 và các tích hợp tổng tiền liên quan. Chỉ chạy lại một ca fail chưa đủ nếu thay đổi có thể ảnh hưởng các nhánh khác.

## 12. Bao phủ yêu cầu và rủi ro

### 12.1. Truy vết hai chiều

Ma trận truy vết (RTM) liên kết yêu cầu với test condition, test case, kết quả và defect:

| Requirement | Condition | Test ID | Trạng thái ví dụ |
|---|---|---|---|
| REQ-PRICE-01 | Không giảm phí giao | TC-PRICE-001 | Chưa chạy |
| REQ-PRICE-01 | Không vượt trần | TC-PRICE-002 | Chưa chạy |
| REQ-PRICE-01 | Làm tròn xuống | TC-PRICE-003 | Chưa chạy |
| REQ-PRICE-01 | Mã hết hạn | TC-PRICE-004 | Chưa chạy |

Truy vết xuôi cho biết yêu cầu được kiểm tra bằng ca nào; truy vết ngược cho biết test hoặc defect phục vụ yêu cầu/rủi ro nào. Các trạng thái trong bảng là ví dụ thiết kế, không phải kết quả thực thi.

### 12.2. Không chỉ đếm số test case

Một chỉ số bao phủ yêu cầu có thể được định nghĩa:

~~~text
Requirement coverage =
  số yêu cầu có ít nhất một bằng chứng kiểm tra hợp lệ
  / tổng số yêu cầu trong phạm vi * 100%
~~~

Nhưng liên kết test ID chưa chứng minh test đã chạy hoặc đạt. Cần xem thêm:

- Bao phủ điều kiện/nhánh/trạng thái và giá trị biên.
- Bao phủ rủi ro có hậu quả lớn.
- Tỷ lệ test thực thi và trạng thái pass/fail/blocked/not run.
- Defect còn mở và sự cố đã biết.
- Phần chưa có oracle hoặc chưa có môi trường đại diện.

Code coverage có thể hữu ích để tìm mã chưa được thực thi, nhưng không chứng minh assertion đúng hoặc yêu cầu nghiệp vụ đã được bao phủ. **200 test pass** cũng không có ý nghĩa đầy đủ nếu chúng không kiểm tra rủi ro chính.

### 12.3. Ưu tiên theo hậu quả

Với thanh toán, sai số tiền, thu tiền trùng, lộ dữ liệu và mất đơn thường có tác động lớn hơn lỗi trình bày nhỏ. Khi thời gian hạn chế, nhóm cần ưu tiên các test có khả năng giảm rủi ro cao, nhưng vẫn phải đáp ứng nghĩa vụ hợp đồng/pháp lý và tiêu chí bắt buộc.

Không có tỷ lệ bao phủ hoặc số lượng test case chung cho mọi dự án. Báo cáo nên trả lời **đã kiểm tra gì, trong điều kiện nào, kết quả gì, còn rủi ro nào và ai chấp nhận rủi ro đó**.

## 13. Tự động hóa và thủ công trong thiết kế test case

### 13.1. Khi nào nên tự động hóa?

Phù hợp khi:

- Test lặp lại thường xuyên (mỗi commit, build, release).
- Expected result rõ, ổn định và có thể assert.
- Dữ liệu/môi trường có thể thiết lập và reset.
- Phép kiểm tra quan trọng với hồi quy hoặc có nhiều tổ hợp dữ liệu.
- Lợi ích dài hạn lớn hơn chi phí xây dựng và bảo trì.

Ví dụ: unit test công thức giá, API schema, quyền truy cập theo ma trận, kiểm tra trạng thái giao dịch với fixture được kiểm soát.

### 13.2. Khi nào cần kiểm thử thủ công/khám phá?

Phù hợp khi:

- Chức năng mới và chưa biết hết các tình huống.
- Cần quan sát trải nghiệm, khả năng hiểu thông báo và luồng thao tác.
- Expected result cần đánh giá bởi người dùng/chuyên gia.
- Dữ liệu, môi trường hoặc phụ thuộc khó ổn định hóa.
- Người kiểm thử cần đặt giả thuyết và điều chỉnh trong lúc khám phá.

Ví dụ: người dùng mới có hiểu số tiền giảm không, khách có biết thanh toán đang chờ hay đã hoàn tất, luồng checkout có gây nhầm lẫn khi mạng chập chờn không.

### 13.3. Tự động hóa không sửa được test basis yếu

Nếu yêu cầu mơ hồ hoặc oracle sai, tự động hóa chỉ lặp lại sự mơ hồ/sai lệch nhanh hơn. Trước khi viết script, cần review test case, expected, dữ liệu và điều kiện. Một test tự động ổn định nhưng không kiểm tra rủi ro quan trọng vẫn có giá trị hạn chế.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ ghi thao tác, không ghi expected | Không biết kết quả nào đúng | Xác định oracle và expected trước khi chạy |
| Expected lấy từ actual hiện tại | Lỗi sản phẩm bị coi là đúng | Tính độc lập từ yêu cầu/nguồn chuẩn |
| Chỉ test giá trị bình thường | Bỏ sót lỗi biên và trạng thái | Dùng phân lớp, giá trị biên, bảng quyết định, chuyển trạng thái |
| Test case không có tiền điều kiện | Kết quả khó lặp, không rõ dữ liệu ban đầu | Ghi trạng thái và cách thiết lập |
| Gộp nhiều mục tiêu không liên quan | Khó chẩn đoán khi fail | Tách theo mục tiêu, giữ các assertion liên quan |
| Dùng dữ liệu dùng chung | Test phụ thuộc thứ tự, tranh chấp dữ liệu | Fixture riêng, reset và cô lập |
| Chỉ kiểm tra UI | Bỏ sót trạng thái lưu, API và tác động phụ | Chọn điểm quan sát theo mục tiêu |
| Coi framework fail là defect sản phẩm | Tạo bug report sai | Kiểm tra oracle, script, data và môi trường |
| Không chạy regression sau sửa | Defect mới có thể lọt | Phân tích tác động và chọn test hồi quy |
| Đếm test thay cho đánh giá rủi ro | Bao phủ bề mặt nhưng bỏ sót hậu quả lớn | Truy vết test tới requirement/risk và báo phần chưa kiểm tra |

## 15. Bài tập thực hành

### Bài 1 – Hoàn thiện test case

Yêu cầu: “Người dùng chỉ được đổi mật khẩu khi nhập đúng mật khẩu hiện tại.”

Hãy viết một test case cho trường hợp mật khẩu hiện tại sai, gồm tiền điều kiện, dữ liệu, bước, expected và postcondition.

**Gợi ý đáp án:** Tài khoản hoạt động và người dùng đã xác thực; gửi mật khẩu hiện tại sai cùng mật khẩu mới hợp lệ; expected là API/UI từ chối theo contract, credential không thay đổi, phiên/nhật ký xử lý đúng chính sách. Không ghi mật khẩu thật vào test report.

### Bài 2 – Phân lớp tương đương và giá trị biên

Một trường số lượng chỉ nhận số nguyên từ 1 đến 99. Hãy nêu các lớp và bộ giá trị biên.

**Đáp án tham khảo:** Lớp hợp lệ 1–99; lớp dưới 1; lớp trên 99; lớp sai kiểu; lớp thiếu/null. Bộ giá trị biên có thể là 0, 1, 2, 98, 99, 100. Bổ sung chuỗi số, số thực, boolean nếu API có thể nhận các kiểu đó.

### Bài 3 – Xác định expected result độc lập

Mã giảm 10% tối đa 100.000đ trên tiền hàng; phí giao 30.000đ cộng sau giảm; làm tròn xuống. Tính expected cho tiền hàng 999.999đ.

**Đáp án:** 10% = 99.999,9đ; làm tròn xuống là 99.999đ; tổng = 999.999 − 99.999 + 30.000 = **930.000đ**.

### Bài 4 – Bảng quyết định

Mã giảm chỉ áp dụng khi mã hợp lệ, giỏ đủ điều kiện và còn lượt. Viết các tổ hợp quan trọng và hành động mong đợi.

**Gợi ý:** Một hàng tất cả điều kiện đúng thì áp dụng; mỗi hàng còn lại có một điều kiện sai thì từ chối theo lý do tương ứng. Nếu có nhiều điều kiện cùng sai, hỏi chủ sở hữu về ưu tiên thông báo.

### Bài 5 – Test case hay test scenario?

“Khách mua vé tàu từ tìm chuyến đến nhận vé” là test case hay test scenario? Cần thêm thông tin gì để có thể thực thi?

**Đáp án:** Đây là scenario ở mức luồng tổng quát. Cần phiên bản/môi trường, tài khoản, chuyến tàu, ghế, giá, phương thức thanh toán, tiền điều kiện, bước chi tiết và expected ở từng trạng thái, gồm cả timeout/ngoại lệ nếu thuộc phạm vi.

### Bài 6 – Phân loại kết quả

Một test kỳ vọng API trả 422 cho dữ liệu sai, actual cũng là 422 nhưng test framework báo fail do script đọc nhầm trường status.

**Đáp án:** Chưa có bằng chứng sản phẩm failure; cần điều tra test script. Khi xác nhận actual đáp ứng contract và sửa assertion, chạy lại. Ghi nhận defect của test artifact nếu quy trình yêu cầu.

## 16. Checklist thiết kế test case

- [ ] Test basis đúng phiên bản, nguồn và trạng thái phê duyệt.
- [ ] Mục tiêu, requirement/risk ID và test condition rõ.
- [ ] Tiền điều kiện, môi trường, tài khoản/quyền và dữ liệu cụ thể.
- [ ] Các bước có thể thực hiện lại, không dựa vào giả định ẩn.
- [ ] Expected result có oracle đáng tin, độc lập với actual và ghi rõ đơn vị/tolerance.
- [ ] Kiểm tra đầu ra, trạng thái lưu, thông báo và tác động phụ liên quan.
- [ ] Có dữ liệu đại diện, lớp tương đương, giá trị biên, trạng thái và ngoại lệ theo rủi ro.
- [ ] Có cleanup/reset để tránh test phụ thuộc thứ tự.
- [ ] Có bằng chứng và cách ghi actual/result.
- [ ] Có truy vết hai chiều đến yêu cầu, rủi ro, defect và thay đổi.
- [ ] Review độ rõ ràng, tính độc lập, khả năng lặp lại và chi phí duy trì.
- [ ] Phân biệt PASS, FAIL, BLOCKED, NOT RUN; không tính ca chưa chạy là đạt.

## 17. Ghi nhớ

Thiết kế test case bắt đầu từ **test basis và rủi ro**, chuyển thành **test condition**, chọn kỹ thuật và dữ liệu, xác định **expected result bằng oracle đáng tin**, rồi viết các bước và bằng chứng đủ để tái hiện. Một test case tốt không nhất thiết dài; nó cần rõ mục tiêu, tiền điều kiện, dữ liệu, thao tác, kết quả và truy vết.

Các kỹ thuật như phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái, use case và pairwise giúp chọn tình huống có chủ đích. Không kỹ thuật nào tự bảo đảm không còn defect. Hãy phối hợp kiểm thử tĩnh/động, cấp độ phù hợp, thủ công/tự động và kiểm tra theo rủi ro.

**Expected result phải được xác định trước và có căn cứ độc lập.** Khi thực thi, ghi actual và bằng chứng; phân biệt lỗi sản phẩm với lỗi test/môi trường; sau sửa thực hiện confirmation và regression testing. Kết quả kiểm thử chỉ có ý nghĩa trong phạm vi, điều kiện và dữ liệu đã ghi nhận.
