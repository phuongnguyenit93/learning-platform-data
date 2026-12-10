# Giữ test có thể thực hiện và hiểu độc lập

Một test case tốt cần cho người khác biết phải chuẩn bị gì, thực hiện hành động nào, quan sát kết quả ở đâu và dựa vào tiêu chí nào để kết luận. Người thực hiện không nên phải hỏi lại người viết về dữ liệu, tài khoản, trạng thái ban đầu hoặc ý nghĩa của kết quả. Đồng thời, test cần có khả năng chạy độc lập để thứ tự chạy không làm thay đổi kết quả.

Tính độc lập và khả năng thực thi giúp bộ test đáng tin cậy hơn. Khi một test thất bại, nhóm có thể tái hiện lỗi bằng chính dữ liệu và điều kiện được ghi trong test case. Khi một test chạy riêng, chạy lại hoặc chạy song song, kết quả vẫn có thể giải thích được. Bài này trình bày cách cấu trúc test case để đạt các mục tiêu đó, từ tiền điều kiện đến dọn dẹp sau khi chạy.

## 1. Thế nào là một test case có thể thực hiện và hiểu độc lập?

Một test case có thể thực hiện (*executable*) khi người kiểm thử có đủ thông tin để chuẩn bị và chạy các bước. Test case dễ hiểu độc lập (*self-contained*) khi mục tiêu, bối cảnh và kết quả mong đợi không phụ thuộc vào trí nhớ hoặc ngữ cảnh bên ngoài chưa được ghi lại.

Một test case đạt yêu cầu cơ bản khi:

- Có ID và tiêu đề mô tả mục tiêu kiểm tra.
- Liên kết được với yêu cầu, điều kiện hoặc rủi ro cần kiểm tra.
- Nêu rõ tiền điều kiện và trạng thái dữ liệu ban đầu.
- Có dữ liệu đầu vào cụ thể, bao gồm đơn vị, định dạng và nguồn dữ liệu khi cần.
- Các bước được viết theo thứ tự, mỗi bước có hành động rõ ràng.
- Kết quả mong đợi có thể quan sát và đối chiếu.
- Môi trường, phiên bản và quyền cần thiết được xác định.
- Có cách xử lý dữ liệu sau khi chạy để test khác không bị ảnh hưởng.

Ví dụ, tiêu đề “Kiểm tra đặt chỗ” không cho biết cần kiểm tra hành vi nào. Tiêu đề “Khách hàng đặt chỗ khi còn đủ sức chứa” nêu được mục tiêu. Tuy nhiên, chỉ tiêu đề vẫn chưa đủ: test còn cần số chỗ ban đầu, số khách, điều kiện tài khoản, hành động gửi yêu cầu và trạng thái đặt chỗ mong đợi.

### Phân biệt test case, test procedure và test run

Ba khái niệm thường được dùng cùng nhau nhưng có vai trò khác nhau:

| Khái niệm | Mô tả | Ví dụ |
|---|---|---|
| Test case | Điều kiện, dữ liệu, bước và kết quả mong đợi để kiểm tra một mục tiêu | Đặt chỗ được chấp nhận khi còn đủ chỗ |
| Test procedure | Cách tổ chức hoặc chuỗi thao tác để thực hiện một hay nhiều test case | Hướng dẫn đăng nhập, tạo dữ liệu và mở môi trường đặt chỗ |
| Test run | Một lần thực thi cụ thể trên build và môi trường xác định | TC-BOOK-004 chạy trên build 2.8.1 tại staging lúc 10:30 |

Một test case có thể được thực thi nhiều lần và tạo nhiều test run. Kết quả của từng lần chạy phải gắn với phiên bản, môi trường và bằng chứng tương ứng.

## 2. Cấu trúc thông tin cốt lõi của test case

Các công cụ quản lý test có thể dùng tên trường khác nhau, nhưng nội dung nên đủ để trả lời những câu hỏi của người thực hiện.

| Trường | Nội dung cần ghi | Lý do |
|---|---|---|
| Test case ID | Mã duy nhất, ổn định | Truy vết, trao đổi và liên kết kết quả |
| Title | Hành vi hoặc điều kiện cần kiểm tra | Giúp nhận diện mục tiêu nhanh |
| Requirement / Condition / Risk ID | Yêu cầu, điều kiện và rủi ro liên quan | Giải thích vì sao test tồn tại |
| Priority | Mức ưu tiên thực hiện | Hỗ trợ chọn phạm vi kiểm thử |
| Preconditions | Trạng thái cần có trước khi chạy | Tránh giả định ngầm |
| Test data | Giá trị đầu vào cụ thể | Cho phép tái hiện |
| Environment | Build, cấu hình, nền tảng và phụ thuộc | Xác định điều kiện chạy |
| Steps | Hành động theo thứ tự | Cho phép người khác thực hiện |
| Expected result | Kết quả cần quan sát sau bước hoặc nhóm bước | Là cơ sở kết luận |
| Postconditions | Trạng thái cần có sau khi chạy | Xác minh tác động và chuẩn bị dọn dẹp |
| Cleanup / Reset | Cách thu hồi hoặc khôi phục dữ liệu | Giữ môi trường sạch cho lần chạy sau |
| Evidence | Log, ảnh, phản hồi, mã giao dịch hoặc liên kết lỗi | Hỗ trợ xác minh và điều tra |

Không phải test case nào cũng cần mọi trường ở mức chi tiết như nhau. Với một kiểm tra thuần hàm, môi trường có thể chỉ là phiên bản runtime. Với luồng thanh toán, cần ghi sandbox, tài khoản merchant, tiền tệ, dữ liệu giao dịch và cách xác minh tác động. Hãy bổ sung trường khi nó ảnh hưởng đến khả năng chạy hoặc diễn giải kết quả.

## 3. Viết tiền điều kiện rõ ràng

Tiền điều kiện (*preconditions*) là trạng thái phải tồn tại trước khi thực hiện test. Tiền điều kiện nên mô tả trạng thái nghiệp vụ cần thiết, không chỉ ghi “đã chuẩn bị dữ liệu”.

Ví dụ tiền điều kiện cụ thể cho test đặt chỗ:

- Dịch vụ đặt chỗ đang hoạt động trên môi trường staging.
- Khách hàng `CUST-TEST-021` đã được tạo và có quyền đặt chỗ.
- Phòng `ROOM-TEST-03` đang mở bán và còn đúng 2 chỗ.
- Không có đặt chỗ nào khác sử dụng hai chỗ còn lại trong khoảng thời gian kiểm thử.
- Thời gian đặt chỗ nằm trong khung giờ được phép theo múi giờ của môi trường.

Tiền điều kiện cần được kiểm chứng trước khi chạy hoặc được tạo bởi bước setup có thể lặp lại. Nếu một điều kiện không đúng, test nên được đánh dấu Blocked hoặc setup failure; không tiếp tục chạy rồi kết luận sản phẩm không đạt.

### Tránh tiền điều kiện mơ hồ

| Cách ghi chưa đủ | Cách ghi có thể kiểm chứng |
|---|---|
| Người dùng hợp lệ | Tài khoản `CUST-TEST-021` tồn tại, đang hoạt động và có quyền `BOOKING_CREATE` |
| Còn chỗ | `available_capacity = 2` trước khi gửi yêu cầu |
| Mã còn hạn | Thời điểm chạy nằm trong khoảng hiệu lực đã cấu hình của mã |
| Đơn đã thanh toán | Có giao dịch thành công gắn với mã đơn, số tiền và tiền tệ được chỉ rõ |
| Dữ liệu đã sẵn sàng | Fixture `booking-capacity-2` được tạo thành công và trả về ID cụ thể |

Tiền điều kiện không nên lặp lại toàn bộ các bước của một test khác. Nếu cần trạng thái phức tạp, dùng fixture hoặc API setup được đặt tên rõ ràng, rồi mô tả chính xác trạng thái mà fixture phải tạo.

## 4. Ghi dữ liệu kiểm thử đủ cụ thể

Không nên chỉ ghi “nhập dữ liệu hợp lệ”. Hãy ghi giá trị thực tế hoặc tham chiếu đến fixture được quản lý phiên bản.

Một mô tả dữ liệu có thể gồm:

- Giá trị từng trường, kiểu, đơn vị và định dạng.
- Mã định danh bản ghi liên quan.
- Trạng thái trước khi chạy.
- Quy tắc tạo dữ liệu và seed nếu dữ liệu được sinh tự động.
- Nguồn dữ liệu: nhập trực tiếp, fixture, API setup hay mock.
- Thời hạn hiệu lực nếu dữ liệu phụ thuộc thời gian.

Ví dụ:

| Trường | Giá trị |
|---|---|
| Customer ID | `CUST-TEST-021` |
| Room ID | `ROOM-TEST-03` |
| Available capacity trước khi chạy | 2 chỗ |
| Số khách yêu cầu | 2 |
| Ngày đặt | `2027-02-12` |
| Khung giờ | 09:00–11:00, múi giờ `Asia/Ho_Chi_Minh` |

Các giá trị là dữ liệu giả lập. Dự án cần dùng ID, thời gian và múi giờ được hỗ trợ bởi môi trường thực tế.

### Dữ liệu độc lập cho từng test

Nếu nhiều test cùng cập nhật một bản ghi, kết quả có thể phụ thuộc thứ tự chạy. Hãy ưu tiên dữ liệu riêng cho từng test hoặc tạo dữ liệu mới theo từng test run.

Ví dụ, thay vì để mọi test dùng chung một mã đặt chỗ `BOOK-001`, hãy tạo ID duy nhất như `BOOK-{run_id}-{test_id}`. Cách tạo ID phải bảo đảm không trùng và không chứa dữ liệu nhạy cảm.

Nếu cần kiểm tra dữ liệu dùng chung hoặc tranh chấp tài nguyên, đó phải là mục tiêu có chủ đích của test. Khi đó, hãy ghi rõ cách đồng bộ, thứ tự khởi chạy và cách xác định kết quả cuối.

## 5. Viết bước thực hiện theo thứ tự và một mục tiêu rõ ràng

Các bước nên được đánh số hoặc tách thành từng dòng, dùng động từ cụ thể và chỉ rõ đối tượng thao tác.

Ví dụ:

1. Đăng nhập bằng tài khoản `CUST-TEST-021`.
2. Mở chức năng đặt chỗ cho phòng `ROOM-TEST-03`.
3. Chọn ngày `2027-02-12` và khung giờ 09:00–11:00.
4. Nhập số khách là 2.
5. Gửi yêu cầu đặt chỗ.
6. Mở chi tiết đặt chỗ vừa tạo bằng ID trả về.

Tránh các bước như “thực hiện quy trình đặt chỗ” hoặc “kiểm tra dữ liệu”. Người thực hiện cần biết thao tác cụ thể và điểm kết thúc của bước.

### Một bước nên có kết quả quan sát tương ứng

Không nhất thiết mỗi thao tác giao diện cần một assertion riêng, nhưng các điểm quyết định của test phải có kết quả mong đợi.

| Bước | Kết quả mong đợi |
|---|---|
| Chọn phòng và khung giờ | Phòng được hiển thị còn 2 chỗ tại thời điểm chuẩn bị |
| Nhập số khách là 2 | Biểu mẫu chấp nhận giá trị trong miền hợp lệ |
| Gửi yêu cầu | Hệ thống trả xác nhận đặt chỗ và mã định danh |
| Mở chi tiết | Đặt chỗ tồn tại với đúng khách, phòng, thời gian và số khách |
| Kiểm tra sức chứa | Số chỗ còn lại bằng 0 sau khi xác nhận, theo quy tắc giữ chỗ của ví dụ |

Nếu hệ thống dùng trạng thái trung gian, hãy ghi điều kiện chờ và deadline. Không coi trạng thái `PENDING` là lỗi ngay lập tức nếu hợp đồng cho phép xử lý bất đồng bộ.

## 6. Viết kết quả mong đợi cụ thể và gắn với bước

Kết quả mong đợi (*expected result*) phải mô tả điều quan sát được. Tránh câu “hoạt động đúng”, “hiển thị phù hợp” hoặc “dữ liệu chính xác” nếu không có tiêu chí cụ thể.

Kết quả có thể bao gồm:

- Trạng thái nghiệp vụ.
- Giá trị trường hoặc tổng số.
- Mã phản hồi và cấu trúc dữ liệu.
- Nội dung thông báo nếu thông báo là một phần của yêu cầu.
- Tác động lên bản ghi hoặc tài nguyên liên quan.
- Tác động phụ như gửi thông báo, ghi giao dịch hoặc cập nhật audit log.
- Thời gian hoàn tất và giới hạn chờ.

Ví dụ:

| Mô tả mơ hồ | Kết quả quan sát được |
|---|---|
| Đặt chỗ thành công | Trạng thái đặt chỗ là `CONFIRMED`, có `booking_id` và liên kết đúng với khách hàng |
| Hệ thống báo lỗi | Trả mã lỗi nghiệp vụ `CAPACITY_EXCEEDED`; không tạo đặt chỗ mới |
| Tiền được tính đúng | `discount_amount = 40000 VND`, `shipping_fee = 20000 VND`, `payable_total = 380000 VND` |
| Quyền được kiểm tra | Tài khoản không có `BOOKING_APPROVE` nhận phản hồi từ chối và trạng thái đặt chỗ không đổi |

Nếu một test có nhiều điều kiện kỳ vọng, hãy liệt kê từng điều kiện. Khi thất bại, người thực hiện có thể biết điều kiện nào không đạt thay vì chỉ thấy một kết luận chung.

## 7. Giữ test case độc lập với thứ tự chạy

Test độc lập (*independent test*) có thể chạy riêng mà không cần một test khác đã chạy trước để tạo trạng thái hoặc dữ liệu. Test cũng không được làm hỏng điều kiện của test tiếp theo.

Các phụ thuộc ngầm thường gặp:

- Test B dùng ID do test A tạo nhưng không tự chuẩn bị hoặc tham chiếu fixture.
- Test trước để người dùng đăng nhập, test sau giả định phiên đăng nhập còn tồn tại.
- Một test đổi cấu hình chung và không khôi phục sau khi chạy.
- Test xóa bản ghi mà test khác đang dùng.
- Test dựa vào số thứ tự dữ liệu trả về thay vì định danh ổn định.
- Test phụ thuộc thời gian chạy hoặc ngày hiện tại mà không cố định clock.

### Dấu hiệu của test phụ thuộc ngầm

Nếu một test chỉ đạt khi chạy sau một test cụ thể, hãy kiểm tra xem test đó có đang dùng trạng thái hoặc dữ liệu còn sót hay không. Thử chạy riêng test, chạy lại nhiều lần và đổi thứ tự thực thi để phát hiện phụ thuộc.

Ví dụ không độc lập:

```text
TC-BOOK-001: Tạo đặt chỗ
  - Tạo đặt chỗ BOOK-001

TC-BOOK-002: Hủy đặt chỗ
  - Mở BOOK-001
  - Hủy đặt chỗ
```

TC-BOOK-002 không tự tạo hoặc xác định trạng thái của `BOOK-001`. Nó sẽ thất bại nếu TC-BOOK-001 chưa chạy, đã chạy nhiều lần hoặc dữ liệu bị xóa.

Phiên bản độc lập:

```text
TC-BOOK-002: Khách hàng hủy đặt chỗ đang chờ xác nhận
  Tiền điều kiện:
    - Tạo một đặt chỗ mới ở trạng thái PENDING cho test run hiện tại.
    - Lưu booking_id được trả về.

  Bước:
    1. Mở đặt chỗ theo booking_id vừa tạo.
    2. Chọn Hủy đặt chỗ.
    3. Xác nhận thao tác.

  Kết quả:
    - Trạng thái đặt chỗ là CANCELLED.
    - Không còn giữ chỗ theo quy tắc nghiệp vụ.
```

TC-BOOK-001 vẫn có thể kiểm tra riêng hành vi tạo đặt chỗ. TC-BOOK-002 tự chuẩn bị trạng thái cần thiết để kiểm tra hành vi hủy.

## 8. Tách setup, hành động kiểm thử và cleanup

Một test thường có ba phần:

```text
Setup → Execute → Verify → Cleanup
```

- **Setup:** tạo trạng thái ban đầu và dữ liệu cần thiết.
- **Execute:** thực hiện hành động đang được kiểm tra.
- **Verify:** so sánh kết quả thực tế với kết quả mong đợi.
- **Cleanup:** xóa dữ liệu tạm, thu hồi tài nguyên hoặc khôi phục cấu hình.

Tách các phần giúp xác định lỗi ở đâu. Nếu setup không tạo được dữ liệu, đó là lỗi chuẩn bị hoặc blocker. Nếu execute trả lỗi sai, đó có thể là lỗi sản phẩm. Nếu cleanup thất bại, môi trường có thể bị ảnh hưởng đến các test sau.

### Setup cần có thể lặp lại

Setup nên tạo dữ liệu theo một quy tắc xác định, có thể chạy nhiều lần mà không tạo xung đột. Một số cách thường dùng:

- Tạo bản ghi mới với ID duy nhất cho mỗi test run.
- Dùng fixture được gắn phiên bản và có tên mô tả trạng thái.
- Gọi API quản trị hoặc endpoint setup dành riêng cho môi trường test.
- Dùng transaction hoặc database reset ở cấp test nếu kiến trúc hỗ trợ.
- Tạo dữ liệu bằng script có kiểm tra kết quả và lưu ID đầu ra.

Không nên phụ thuộc vào dữ liệu thủ công tồn tại từ trước nếu không có quy trình xác minh và khôi phục. Dữ liệu dùng chung có thể bị thay đổi bởi người khác hoặc test khác.

### Cleanup phải an toàn

Cleanup không được xóa dữ liệu ngoài phạm vi test. Hãy dùng ID do setup tạo và giới hạn thao tác vào những tài nguyên đó. Nếu cleanup không thể hoàn tất, cần ghi lại ID còn sót và trạng thái môi trường để xử lý.

Với dữ liệu cần giữ làm bằng chứng, không xóa ngay sau khi test. Có thể đánh dấu dữ liệu hết hiệu lực hoặc lưu bản chụp cần thiết trước khi dọn dẹp. Chính sách lưu giữ phải phù hợp với yêu cầu audit và quyền riêng tư.

## 9. Kiểm soát trạng thái và tài nguyên dùng chung

Một số test cần sử dụng tài nguyên dùng chung như tài khoản, phòng, kho hàng, mã khuyến mại, thiết bị hoặc sandbox. Những tài nguyên này có thể gây xung đột khi chạy song song.

Hãy xác định:

- Tài nguyên nào độc quyền hoặc có giới hạn số lượng?
- Test có thay đổi trạng thái của tài nguyên không?
- Tài nguyên có thể được cấp riêng theo test run không?
- Có cần khóa hoặc xếp lịch tuần tự không?
- Cách khôi phục tài nguyên sau khi test kết thúc là gì?

Ví dụ hai test cùng đặt chỗ cho hai chỗ cuối cùng của một phòng sẽ ảnh hưởng lẫn nhau. Nếu mục tiêu là kiểm tra đặt chỗ đồng thời, cần đồng bộ khởi chạy và xác minh bất biến tổng sức chứa. Nếu mục tiêu là kiểm tra hai luồng đặt chỗ độc lập, hãy cấp phòng hoặc khung giờ riêng.

### Không dùng thứ tự ngẫu nhiên làm định danh

Không nên chọn “dòng đầu tiên” hoặc “bản ghi mới nhất” nếu nhiều test có thể tạo dữ liệu cùng lúc. Hãy lưu ID trả về từ thao tác tạo và dùng chính ID đó cho các bước tiếp theo.

## 10. Giữ test đủ nhỏ để chẩn đoán nhưng đủ lớn để có ý nghĩa

Test case quá lớn thường kiểm tra nhiều quy tắc không liên quan. Khi thất bại, nhóm khó xác định nguyên nhân. Test quá nhỏ có thể chỉ kiểm tra một chi tiết kỹ thuật và không chứng minh hành vi nghiệp vụ.

Một test có phạm vi phù hợp thường:

- Có một mục tiêu chính.
- Có một hành động nghiệp vụ chính hoặc một chuỗi ngắn cần thiết để đạt mục tiêu.
- Có một tập kết quả liên quan trực tiếp đến mục tiêu.
- Không chứa các bước chỉ để kiểm tra chức năng khác.
- Có thể chạy lại và chẩn đoán riêng.

Ví dụ một test “Đơn hàng được thanh toán thành công” có thể kiểm tra trạng thái đơn, giao dịch và số tiền vì chúng là các phần của cùng một kết quả thanh toán. Nhưng việc kiểm tra email marketing, cập nhật hồ sơ và báo cáo doanh thu có thể thuộc các test riêng nếu chúng là mục tiêu độc lập.

### Khi nào nên tách test?

- Test có nhiều hành động mà mỗi hành động có thể thất bại độc lập.
- Kết quả mong đợi thuộc các quy tắc khác nhau.
- Test cần nhiều tiền điều kiện không liên quan.
- Một lỗi làm dừng test và che mất các kiểm tra còn lại.
- Test mất quá nhiều thời gian hoặc khó chạy lại một phần.

### Khi nào có thể giữ chung?

- Các bước tạo thành một luồng nghiệp vụ không thể tách rời.
- Các kết quả là bất biến hoặc tác động trực tiếp của cùng một hành động.
- Tách nhỏ sẽ làm mất ngữ cảnh cần thiết để xác minh tính nhất quán.

## 11. Dùng dữ liệu và helper dùng chung mà không làm mất tính tự chứa

Tái sử dụng dữ liệu hoặc thao tác chuẩn bị giúp giảm trùng lặp, nhưng test case vẫn phải mô tả trạng thái mà nó cần.

Ví dụ, có thể dùng fixture `customer-eligible-for-coupon` để tạo khách hàng đủ điều kiện. Trong test case, hãy nêu rõ fixture tạo khách hàng nào, trạng thái gì và có quyền sử dụng mã nào. Tên fixture không thay thế hoàn toàn mô tả nghiệp vụ.

Một helper dùng chung nên:

- Có một trách nhiệm rõ ràng.
- Nhận tham số có ý nghĩa và được kiểm tra.
- Trả về ID hoặc dữ liệu đầu ra cần thiết cho test.
- Báo lỗi rõ nếu không thể chuẩn bị trạng thái mong đợi.
- Không âm thầm thay đổi dữ liệu ngoài phạm vi.

Ví dụ helper `create_booking(status, capacity, customer_id)` có thể tạo đặt chỗ. Test case cần nêu các tham số thực tế và trạng thái đầu ra mong đợi, thay vì chỉ ghi “gọi helper tạo đặt chỗ”.

## 12. Đặt tên và tổ chức test case để dễ tìm

ID và tiêu đề nên ổn định, duy nhất và có ý nghĩa. Một quy ước có thể gồm mã miền, hành vi và số thứ tự:

```text
TC-BOOK-CREATE-001
TC-BOOK-CANCEL-002
TC-PAY-CALLBACK-003
TC-USER-PERMISSION-004
```

Không nên nhúng quá nhiều thông tin thay đổi vào ID như tên người thực hiện, ngày chạy hoặc số build. Những thông tin đó thuộc test run. ID nên tiếp tục nhận diện cùng một mục tiêu qua nhiều lần chạy.

Tiêu đề nên mô tả điều kiện và kết quả:

| Tiêu đề yếu | Tiêu đề tốt hơn |
|---|---|
| Test tạo đặt chỗ | Khách hàng tạo đặt chỗ khi còn đủ sức chứa |
| Test cancel | Khách hàng hủy đặt chỗ đang chờ xác nhận |
| Test permission | Nhân viên không có quyền không thể xác nhận đặt chỗ |
| Test API 400 | API từ chối số khách vượt sức chứa tối đa |

Có thể tổ chức test theo tính năng, quy tắc, rủi ro hoặc tầng kiểm thử. Dù tổ chức theo cách nào, cần duy trì liên kết truy vết đến yêu cầu và tiêu chí bao phủ.

## 13. Ví dụ test case hoàn chỉnh

Giả sử dịch vụ đặt chỗ cho phép khách hàng đặt tối đa số chỗ còn trống. Test dưới đây kiểm tra luồng đặt chỗ khi còn đúng hai chỗ.

| Thuộc tính | Giá trị |
|---|---|
| Test case ID | TC-BOOK-CREATE-004 |
| Tiêu đề | Khách hàng đặt đúng số chỗ còn trống |
| Liên kết | REQ-BOOK-01, COND-CAPACITY-02, RISK-BOOK-01 |
| Kỹ thuật | Phân lớp tương đương và giá trị biên |
| Ưu tiên | Cao |
| Môi trường | Staging, build được chỉ định trong test run |
| Tiền điều kiện | Khách hàng đang hoạt động; phòng mở bán; còn đúng 2 chỗ; khung giờ hợp lệ |
| Dữ liệu | Customer `CUST-TEST-021`; room `ROOM-TEST-03`; ngày `2027-02-12`; số khách `2` |
| Bước 1 | Đăng nhập bằng `CUST-TEST-021` |
| Kết quả bước 1 | Phiên đăng nhập hợp lệ và tài khoản có quyền tạo đặt chỗ |
| Bước 2 | Mở phòng `ROOM-TEST-03` và chọn ngày, khung giờ đã chuẩn bị |
| Kết quả bước 2 | Hệ thống hiển thị phòng còn đúng 2 chỗ |
| Bước 3 | Nhập số khách là 2 và gửi yêu cầu |
| Kết quả bước 3 | Yêu cầu được tiếp nhận; phản hồi có `booking_id` |
| Bước 4 | Mở chi tiết bằng `booking_id` vừa nhận |
| Kết quả bước 4 | Đặt chỗ thuộc đúng khách hàng, phòng, ngày, giờ và có 2 khách |
| Kết quả cuối | Trạng thái là `CONFIRMED` nếu chính sách xác nhận tức thời; sức chứa còn lại bằng 0 |
| Cleanup | Hủy đặt chỗ do test tạo hoặc khôi phục fixture theo quy trình môi trường |
| Bằng chứng | Request/response, `booking_id`, trạng thái đặt chỗ và sức chứa trước/sau |

Ví dụ giả định hệ thống xác nhận ngay khi còn đủ chỗ. Nếu sản phẩm dùng trạng thái chờ hoặc giữ chỗ tạm thời, kết quả cuối cần được điều chỉnh theo mô hình trạng thái thực tế. Test không được tự đặt ra chính sách xác nhận thay cho yêu cầu.

### Test âm độc lập cho sức chứa vượt giới hạn

| Thuộc tính | Giá trị |
|---|---|
| Test case ID | TC-BOOK-CREATE-005 |
| Tiêu đề | Hệ thống từ chối đặt nhiều chỗ hơn sức chứa còn lại |
| Tiền điều kiện | Dữ liệu riêng cho test run; phòng còn đúng 2 chỗ |
| Dữ liệu | Số khách yêu cầu là 3 |
| Bước 1 | Gửi yêu cầu đặt 3 chỗ cho phòng đã chuẩn bị |
| Kết quả bước 1 | Hệ thống trả lỗi `CAPACITY_EXCEEDED` theo hợp đồng |
| Bước 2 | Truy vấn trạng thái đặt chỗ và sức chứa |
| Kết quả bước 2 | Không có đặt chỗ mới được xác nhận; sức chứa vẫn là 2 |
| Cleanup | Xóa fixture hoặc dữ liệu do test tạo nếu có |

Hai test dùng dữ liệu riêng và có thể chạy theo thứ tự bất kỳ. Test thứ hai không dựa vào việc test thứ nhất đã chạy hay chưa.

## 14. Ghi nhận kết quả thực thi và bằng chứng

Test case mô tả kết quả mong đợi; test run ghi kết quả thực tế. Không ghi kết quả thực tế đè lên nội dung test case dùng chung.

Một bản ghi test run nên có:

- Test case ID và phiên bản test case.
- Build, môi trường, cấu hình và thời điểm chạy.
- Người hoặc hệ thống thực hiện.
- Dữ liệu thực tế đã dùng và ID bản ghi được tạo.
- Kết quả thực tế của từng điểm xác minh.
- Trạng thái Pass, Fail, Blocked hoặc Not run.
- Bằng chứng và defect liên quan.
- Tình trạng cleanup và tài nguyên còn sót.

Nếu test thất bại, bằng chứng cần đủ để tái hiện: đầu vào, trạng thái trước, hành động, phản hồi, log tương quan và trạng thái sau. Không đưa mật khẩu, token hoặc dữ liệu cá nhân không cần thiết vào test report.

## 15. Rà soát tính độc lập và khả năng thực thi

Trước khi đưa test case vào bộ test chính thức, hãy rà soát theo các câu hỏi sau:

| Tiêu chí | Câu hỏi rà soát |
|---|---|
| Mục tiêu | Người đọc có hiểu test đang kiểm tra điều gì không? |
| Truy vết | Có yêu cầu, điều kiện hoặc rủi ro nguồn không? |
| Tiền điều kiện | Trạng thái ban đầu có thể xác minh được không? |
| Dữ liệu | Giá trị và ID có cụ thể, hợp lệ và có thể tạo lại không? |
| Bước | Người khác có thể làm theo mà không đoán không? |
| Kết quả | Mỗi kết quả quan trọng có thể quan sát và kết luận không? |
| Độc lập | Test có thể chạy riêng và theo thứ tự khác nhau không? |
| Cô lập | Test có dùng dữ liệu hoặc tài nguyên riêng khi cần không? |
| Cleanup | Dữ liệu và cấu hình có được khôi phục an toàn không? |
| Chẩn đoán | Khi thất bại, có thể xác định bước và điều kiện không đạt không? |
| Tái hiện | Có đủ build, môi trường, dữ liệu và bằng chứng để chạy lại không? |

Một phép kiểm tra thực tế hữu ích là chạy test riêng trên môi trường sạch, chạy lại nhiều lần và thử đổi thứ tự với các test liên quan. Nếu kết quả thay đổi ngoài dự kiến, hãy tìm trạng thái dùng chung, dữ liệu cũ, đồng hồ hệ thống hoặc phụ thuộc không được ghi nhận.

## 16. Những lỗi cấu trúc thường gặp

- **Tiền điều kiện mơ hồ:** ghi “tài khoản hợp lệ” nhưng không nêu trạng thái hoặc quyền cần thiết.
- **Dữ liệu không cụ thể:** dùng “một giá trị hợp lệ” mà không chỉ ra giá trị thực tế.
- **Bước gộp quá nhiều thao tác:** người thực hiện không biết lỗi xảy ra ở bước nào.
- **Kết quả chung chung:** không có giá trị, trạng thái hoặc vị trí quan sát rõ ràng.
- **Phụ thuộc thứ tự:** test sau dùng dữ liệu do test trước tạo ra mà không tự chuẩn bị.
- **Dùng chung tài nguyên:** nhiều test cập nhật cùng một tài khoản hoặc bản ghi, tạo kết quả không ổn định.
- **Không cleanup:** dữ liệu còn sót làm thay đổi điều kiện của lần chạy tiếp theo.
- **ID không ổn định:** ID thay đổi theo từng lần chạy hoặc không duy nhất.
- **Trộn test case với test run:** ghi build, kết quả thực tế và trạng thái chạy vào nội dung test case dùng chung.
- **Test quá lớn:** nhiều mục tiêu độc lập trong một kịch bản làm khó chẩn đoán.

## 17. Quy trình thực hành

Khi tạo hoặc sửa một test case, hãy làm theo trình tự:

1. Xác định mục tiêu và liên kết yêu cầu, điều kiện hoặc rủi ro.
2. Đặt ID ổn định và tiêu đề mô tả hành vi.
3. Xác định tiền điều kiện và cách xác minh trạng thái ban đầu.
4. Chuẩn bị dữ liệu cụ thể, ưu tiên dữ liệu riêng cho test run.
5. Ghi môi trường, phiên bản, cấu hình và phụ thuộc cần thiết.
6. Viết các bước theo thứ tự với động từ và đối tượng rõ ràng.
7. Gắn kết quả mong đợi với từng điểm xác minh quan trọng.
8. Xác định trạng thái sau test, cách cleanup và cách xử lý khi cleanup thất bại.
9. Rà soát phụ thuộc ngầm, tranh chấp tài nguyên và khả năng chạy độc lập.
10. Chạy thử riêng, lưu bằng chứng và cập nhật test run mà không làm mất định nghĩa test case.

Một test case có thể được giao cho người khác thực hiện mà vẫn giữ nguyên ý nghĩa khi người đó không tham gia buổi viết test. Khi mục tiêu, trạng thái ban đầu, dữ liệu, bước, kết quả và cách khôi phục đều rõ ràng, test trở thành một đơn vị kiểm tra có thể lặp lại, chẩn đoán và bảo trì.
