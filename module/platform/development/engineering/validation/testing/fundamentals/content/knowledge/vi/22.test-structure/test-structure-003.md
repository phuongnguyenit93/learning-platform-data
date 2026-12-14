# Một mục tiêu kiểm chứng với số assertion phù hợp

Một test tạo đơn hàng có thể cần kiểm tra mã phản hồi, trạng thái đơn, tổng tiền, giao dịch thanh toán và sự kiện được phát. Nếu chỉ kiểm tra HTTP 201, test có thể PASS dù đơn được lưu sai tổng tiền hoặc thanh toán bị tạo hai lần. Nhưng nếu gom mọi hành vi của toàn bộ hệ thống vào một test duy nhất, khi test FAIL sẽ khó biết condition nào sai, nguyên nhân nằm ở đâu và test đang bảo vệ yêu cầu nào.

Thiết kế test vì vậy cần cân bằng hai điều: **một mục tiêu kiểm chứng rõ ràng** và **số assertion đủ để chứng minh mục tiêu đó**. Một test có thể chứa nhiều assertion nếu chúng cùng xác minh các khía cạnh cần thiết của một hành vi hoặc một invariant. Ngược lại, nên tách test khi các assertion đại diện cho mục tiêu, quy tắc, trạng thái, rủi ro hoặc nguyên nhân thất bại khác nhau đến mức việc gom chung làm giảm khả năng hiểu và chẩn đoán.

Nguyên tắc này không phải công thức máy móc rằng mỗi test chỉ được có một assertion. Nó yêu cầu người thiết kế trả lời: test đang chứng minh điều gì, assertion nào cần thiết để chứng minh điều đó, assertion nào chỉ là chi tiết không liên quan, và khi một assertion thất bại thì kết quả của các assertion còn lại được diễn giải thế nào.

Bài học thuộc chương **Cấu trúc phép kiểm thử** của module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; người học thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này giúp biến một mục tiêu nghiệp vụ thành test có phạm vi hợp lý, expected rõ ràng, assertion có liên kết và verdict dễ giải thích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Diễn đạt mục tiêu kiểm chứng của một test bằng một hành vi, quy tắc hoặc invariant cụ thể.
2. Phân biệt test objective, test condition, expected result, assertion và test case.
3. Giải thích vì sao một test có thể cần nhiều assertion liên quan mà vẫn giữ một mục tiêu logic.
4. Chọn assertion tối thiểu nhưng đủ để phát hiện sai lệch quan trọng.
5. Nhận diện khi nào cần tách test do khác mục tiêu, trạng thái, quyền, rủi ro hoặc nguồn bằng chứng.
6. Thiết kế assertion cho kết quả chính, hậu trạng thái và side effect trong cùng một nghiệp vụ.
7. Tránh assertion dư thừa, phụ thuộc lẫn nhau hoặc chỉ lặp lại cùng một thông tin.
8. Dùng hard assertion, grouped/soft assertion và helper assertion đúng cách.
9. Viết tên test, dữ liệu và failure message để người khác hiểu test đang chứng minh điều gì.
10. Đánh giá cấu trúc test theo khả năng cô lập, tái hiện, bảo trì và chẩn đoán.

## 1. Các khái niệm cần phân biệt

### 1.1. Test objective – mục tiêu kiểm chứng

Test objective mô tả điều mà test cần xác minh. Nó thường gắn với một requirement, risk, business rule hoặc hành vi cụ thể.

Ví dụ:

> Khi thanh toán được chấp thuận, đơn hàng hợp lệ được chuyển sang CONFIRMED và liên kết với đúng giao dịch thanh toán.

Đây là một mục tiêu logic. Để chứng minh nó, có thể cần kiểm tra nhiều dữ kiện: trạng thái đơn, transaction reference, tổng tiền, và việc không có giao dịch trùng. Những dữ kiện này cùng phục vụ một kết luận nghiệp vụ.

Mục tiêu không nên viết quá rộng như “kiểm tra đặt hàng hoạt động đúng” vì không cho biết phạm vi. Cũng không nên viết thành một chi tiết implementation như “gọi method updateStatus đúng một lần” nếu yêu cầu cần xác minh hành vi bên ngoài.

### 1.2. Test condition – điều kiện kiểm thử

Test condition là khía cạnh hoặc tình huống có thể kiểm tra. Một objective có thể có nhiều condition.

Ví dụ objective “thanh toán được chấp thuận thì đơn được xác nhận” có thể gồm:

- Payment provider trả APPROVED.
- Đơn đang ở trạng thái chờ thanh toán.
- Tổng tiền và currency hợp lệ.
- Giao dịch được liên kết với đúng order.
- Không tạo thêm giao dịch hoặc event xác nhận ngoài quy tắc.

Condition giúp chia mục tiêu thành những phần có thể thiết kế, thực thi và truy vết.

### 1.3. Expected result – kết quả mong đợi

Expected result mô tả trạng thái hoặc hành vi phải xảy ra nếu phần mềm hoạt động đúng trong điều kiện đã xác định. Expected có thể bao gồm:

- Response hoặc kết quả hiển thị.
- Trạng thái lưu trữ.
- Quan hệ giữa các bản ghi.
- Side effect như event, email hoặc giao dịch.
- Điều không được xảy ra.
- Ngưỡng thời gian hoặc tài nguyên.

Expected phải có oracle từ requirement, contract, rule hoặc dữ liệu tham chiếu độc lập.

### 1.4. Assertion – phép kiểm tra

Assertion là biểu thức hoặc thao tác kiểm tra một thuộc tính của actual result. Ví dụ:

- Response status bằng 201.
- Order status bằng CONFIRMED.
- Transaction reference trùng với giao dịch được trả về.
- Tổng tiền bằng giá trị tính độc lập.
- Số đơn được tạo bằng một.

Một expected result có thể cần nhiều assertion để kiểm tra các khía cạnh khác nhau. Ngược lại, một assertion có thể kiểm tra một invariant tổng hợp nếu biểu thức đó rõ ràng và failure message đủ tốt.

### 1.5. Test case – ca kiểm thử

Test case tổ chức mục tiêu, tiền điều kiện, dữ liệu, hành động, expected result và cách thu evidence. Assertion là một phần của test case, không phải toàn bộ test case.

| Thành phần | Câu hỏi |
| --- | --- |
| Objective | Test cần chứng minh điều gì? |
| Preconditions | Trạng thái ban đầu nào cần có? |
| Input/data | Dữ liệu và vai trò nào được sử dụng? |
| Action | Người dùng hoặc hệ thống thực hiện điều gì? |
| Expected | Điều gì phải xảy ra? |
| Assertions | Những điều kiện nào sẽ được kiểm tra? |
| Evidence | Actual lấy từ nguồn nào? |
| Verdict | Các condition đạt hay không đạt? |

## 2. Nguyên tắc một mục tiêu logic

Một test dễ hiểu thường có một mục tiêu chính. Điều đó giúp người đọc biết test tồn tại để bảo vệ điều gì và giúp nhóm chọn đúng assertion.

### 2.1. Một mục tiêu không có nghĩa một assertion

Ví dụ objective:

> Học viên chỉ có thể xem bài nộp thuộc lớp mà mình được phép truy cập.

Để chứng minh đầy đủ, test có thể cần:

1. Người học được phân công gọi API.
2. Response trả nội dung bài nộp theo contract.
3. Submission ID và owner đúng.
4. Không có dữ liệu của submission khác trong response.
5. Không tạo side effect ngoài quyền.

Các assertion này có liên hệ trực tiếp với một mục tiêu authorization. Nếu chỉ assert status 200, test chưa chứng minh dữ liệu trả về thuộc đúng người. Nếu assert thêm một chi tiết giao diện không liên quan, test có thể trở nên khó hiểu.

### 2.2. Một mục tiêu có thể có nhiều condition

Một mục tiêu nghiệp vụ thường gồm kết quả chính và các hậu điều kiện cần thiết. Ví dụ “hủy đơn thành công” có thể yêu cầu:

- Đơn chuyển sang CANCELLED.
- Hàng đã giữ được hoàn lại theo policy.
- Refund được yêu cầu hoặc không được yêu cầu tùy trạng thái thanh toán.
- Event hủy được ghi nhận.
- Không thể hủy lần hai theo cách tạo side effect trùng.

Nếu các hậu điều kiện là một phần của cùng transaction hoặc cùng business operation, có thể kiểm tra trong một test integration. Nhưng nếu từng condition có state machine, risk và setup khác nhau, nên có các test riêng bổ sung.

### 2.3. Test nên có một lý do chính để thất bại

Một test hữu ích thường thất bại vì một hành vi hoặc một nhóm điều kiện liên quan không đạt. Nếu test đồng thời kiểm tra đăng nhập, đăng ký lớp, gửi email, chấm điểm và xuất báo cáo, một lỗi bất kỳ cũng khiến cả test đỏ. Người điều tra phải phân tích một chuỗi dài trước khi biết mục tiêu nào hỏng.

Hãy giữ mỗi test trong phạm vi có thể giải thích bằng một câu. Nếu không thể mô tả mục tiêu mà không dùng một danh sách dài các chức năng độc lập, hãy xem xét tách.

## 3. Chọn số assertion: đủ, rõ và có căn cứ

### 3.1. Assertion tối thiểu nhưng đủ

“Tối thiểu” không có nghĩa là ít nhất về số lượng tuyệt đối. Nó có nghĩa không có assertion nào dư thừa so với mục tiêu, nhưng tất cả điều kiện quan trọng đều được kiểm tra.

Ví dụ test tính tổng đơn hàng:

- Assert subtotal.
- Assert discount.
- Assert shipping.
- Assert total.

Nếu mục tiêu là kiểm tra toàn bộ phép tính theo quy tắc, bốn assertion có thể cần thiết để định vị sai lệch. Nếu chỉ assert total, test có thể phát hiện kết quả cuối sai nhưng khó biết thành phần nào gây lỗi. Nếu assert thêm màu nút và nội dung footer, đó là assertion không liên quan.

### 3.2. Mỗi assertion phải trả lời một câu hỏi

Trước khi thêm assertion, hỏi:

- Nó kiểm tra requirement hoặc invariant nào?
- Nếu bỏ nó, defect nào có thể lọt qua?
- Nó có kiểm tra thông tin đã được assertion khác chứng minh không?
- Nó có phụ thuộc implementation không?
- Nếu nó FAIL, người đọc có biết cần điều tra ở đâu không?

Nếu không thể nêu câu trả lời, assertion có thể không cần thiết hoặc mục tiêu test chưa rõ.

### 3.3. Assertion độc lập về ý nghĩa

Các assertion trong một test có thể dùng cùng actual result nhưng nên kiểm tra các thuộc tính có ý nghĩa riêng. Ví dụ:

- Status là CONFIRMED.
- Total là 245.000 VND.
- Order ID liên kết đúng transaction.

Đây là ba thuộc tính khác nhau của cùng một hành vi đặt hàng. Nếu status sai, các assertion sau vẫn có thể cung cấp thông tin hữu ích nếu framework hỗ trợ thu thập nhiều failure.

### 3.4. Tránh assertion trùng lặp

Không cần kiểm tra cùng một thuộc tính nhiều lần ở các biểu diễn tương đương nếu không có lý do. Ví dụ:

- Assert response.status == CONFIRMED.
- Assert response JSON string chứa đúng chuỗi CONFIRMED.
- Assert parsed response.status == CONFIRMED.

Ba assertion trên có thể chỉ kiểm tra cùng một thông tin. Nếu mục tiêu là kiểm tra serialization, assertion chuỗi có thể có ý nghĩa riêng; nếu không, nó chỉ làm test dài và dễ gãy.

### 3.5. Assertion về hậu trạng thái và side effect

Với thao tác ghi dữ liệu, response thành công chưa chứng minh dữ liệu đã được lưu đúng. Tùy mục tiêu, cần kiểm tra:

- Bản ghi ở nguồn dữ liệu có thẩm quyền.
- Quan hệ giữa các entity.
- Event hoặc message được tạo.
- Notification hoặc payment side effect.
- Không tạo bản ghi trùng.

Không phải test nào cũng phải kiểm tra mọi side effect. Chọn những điều thuộc objective hoặc risk của test; phần còn lại có thể được xác minh trong test chuyên biệt.

## 4. Khi nào nên tách thành nhiều test?

Tách test khi các phần kiểm tra không còn cùng mục tiêu logic hoặc khi việc gom làm giảm khả năng chẩn đoán và tái sử dụng.

### 4.1. Khác hành vi hoặc quy tắc

Ví dụ cùng một màn hình đăng ký lớp có:

- Học viên ACTIVE đăng ký khi còn chỗ.
- Học viên SUSPENDED bị từ chối.
- Giảng viên xem danh sách lớp được phân công.
- Quản trị viên đóng lớp.

Đây là các hành vi và quyền khác nhau. Không nên gom tất cả vào một test chỉ vì chúng xuất hiện trên cùng màn hình.

### 4.2. Khác trạng thái hoặc nhánh quyết định

Nếu một test kiểm tra thanh toán APPROVED, một test khác kiểm tra DECLINED, đó là hai condition với expected và hậu trạng thái khác nhau. Nên tách để mỗi verdict chỉ ra đúng nhánh.

Có thể dùng cùng helper hoặc fixture, nhưng mỗi test nên có tên và dữ liệu thể hiện nhánh đang kiểm tra.

### 4.3. Khác rủi ro hoặc mức độ quan trọng

Kiểm tra quyền truy cập chéo tenant có thể là risk cao; kiểm tra nhãn giao diện là risk thấp hơn. Tách giúp:

- Chạy test risk cao như release gate.
- Gắn severity/priority khác nhau.
- Điều tra và báo cáo độc lập.
- Không để một lỗi giao diện che kết quả security.

### 4.4. Khác nguồn evidence hoặc cấp độ

Test API có thể kiểm tra contract và dữ liệu backend. Test UI có thể kiểm tra hành vi hiển thị và điều hướng. Nếu gom thành một E2E dài, khi thất bại khó biết lỗi nằm ở API hay UI. Tách test ở tầng phù hợp, rồi giữ một số E2E journey quan trọng để kiểm tra tích hợp toàn luồng.

### 4.5. Khác setup hoặc cleanup

Nếu hai condition cần trạng thái ban đầu rất khác nhau, tài khoản khác nhau hoặc cleanup riêng, tách test thường làm fixture rõ hơn. Tránh một test thay đổi nhiều state rồi dùng chính state đó để kiểm tra hành vi tiếp theo nếu quan hệ này không phải mục tiêu.

### 4.6. Khác khả năng chạy độc lập

Một test không nên phụ thuộc test trước đã chạy hoặc tạo dữ liệu. Nếu phải chạy theo thứ tự, cần xác định đây có phải một scenario sequence có chủ đích hay là phụ thuộc vô tình.

Nếu kiểm tra một workflow nhiều bước là mục tiêu, giữ chuỗi trong một scenario có thể hợp lý. Nhưng các test cho từng trạng thái quan trọng vẫn nên có khả năng khởi tạo fixture trực tiếp để chạy độc lập.

## 5. Khi nào nên giữ nhiều assertion trong cùng một test?

### 5.1. Các assertion cùng chứng minh một business operation

Ví dụ objective “tạo đơn thành công” có thể bao gồm:

- Response chứa order ID.
- Order được lưu ở trạng thái CONFIRMED.
- Total đúng theo rule.
- Payment reference được liên kết.
- Event OrderConfirmed được ghi nhận đúng một lần.

Đây là các hậu điều kiện của cùng thao tác. Nếu test được thiết kế ở integration level để kiểm tra transaction và side effect, nhóm assertion này có thể hợp lý.

### 5.2. Các assertion là một invariant tổng hợp

Ví dụ sau khi hủy đơn:

- Số lượng hàng được hoàn lại đúng.
- Số tiền refund không vượt số đã thanh toán.
- Đơn không còn ở trạng thái có thể giao.

Các điều kiện có thể cùng xác minh invariant “hủy đơn không làm sai lệch dữ liệu và nghĩa vụ tài chính”. Giữ chúng cùng test có thể giúp chứng minh trạng thái nhất quán sau thao tác.

### 5.3. Các assertion cần cùng một lần thực thi

Một số defect chỉ thấy được khi kiểm tra nhiều nguồn ở cùng run:

- Response trả order ID.
- Database có đúng order ID đó.
- Event mang cùng correlation ID.

Nếu chạy ba test độc lập với ba fixture khác nhau, có thể không chứng minh được ba dữ kiện thuộc cùng một operation. Một test tích hợp với nhiều assertion liên kết bằng ID có thể phù hợp hơn.

### 5.4. Dùng nhóm assertion có nhãn

Khi framework hỗ trợ soft assertions hoặc assertion grouping, có thể gom các hậu điều kiện liên quan và báo tất cả failure trong một lần chạy.

Ví dụ nhóm:

- Response contract.
- Persisted order state.
- Payment linkage.
- Event side effect.

Các nhóm này vẫn phải cùng phục vụ một objective. Nếu nhóm assertion thất bại, report cần cho biết nhóm nào và field nào sai.

## 6. Hard assertion, soft assertion và thứ tự kiểm tra

### 6.1. Hard assertion

Hard assertion dừng test ngay khi điều kiện thất bại. Phù hợp khi:

- Điều kiện sau phụ thuộc vào điều kiện trước.
- Không thể tiếp tục an toàn.
- Dữ liệu hoặc state không còn đáng tin.
- Tiếp tục sẽ tạo side effect không mong muốn.

Ví dụ nếu response không có order ID, test không thể truy vấn order record bằng ID đó. Nên fail ngay với thông báo rõ.

### 6.2. Soft assertion

Soft assertion ghi nhận failure nhưng cho phép các assertion tiếp theo chạy, sau đó tổng hợp kết quả. Phù hợp khi:

- Các assertion độc lập về mặt quan sát.
- Việc tiếp tục an toàn.
- Người kiểm thử muốn thấy nhiều sai lệch của cùng một response hoặc entity.

Ví dụ kiểm tra nhiều field của một profile có thể báo đồng thời tên hiển thị sai và locale sai.

### 6.3. Không tiếp tục khi tiền đề đã hỏng

Không dùng soft assertion để tiếp tục thao tác khi state không hợp lệ. Ví dụ:

- Login thất bại nhưng vẫn tiếp tục submit form.
- Không tạo được order ID nhưng vẫn gọi API refund.
- User không có quyền nhưng vẫn thực hiện thao tác ghi.

Các bước sau có thể tạo noise hoặc side effect. Hãy dùng hard assertion cho prerequisite, rồi dùng soft assertions cho các thuộc tính độc lập sau khi state hợp lệ.

### 6.4. Nhóm assertion không làm thay đổi mục tiêu

Soft assertion không phải lý do để gom nhiều test độc lập. Nếu test đang kiểm tra đăng nhập, thay đổi quyền, upload file và gửi email, việc gom chúng vào một nhóm assertion không làm chúng trở thành một mục tiêu logic.

## 7. Thiết kế test theo Arrange – Act – Assert

Một cấu trúc phổ biến là:

1. **Arrange:** chuẩn bị trạng thái, dữ liệu, dependency và môi trường.
2. **Act:** thực hiện một hành động hoặc một chuỗi hành động thuộc mục tiêu.
3. **Assert:** kiểm tra actual so với expected.

### 7.1. Arrange phải phục vụ objective

Setup không nên làm quá nhiều việc ngoài mục tiêu. Ví dụ test xác nhận đơn sau thanh toán chỉ cần:

- Một user ACTIVE.
- Một giỏ hàng hợp lệ.
- Một payment stub trả APPROVED.
- Một repository hoặc database fixture.

Không cần tạo thêm khóa học, email template, dashboard và báo cáo nếu chúng không liên quan.

### 7.2. Act nên rõ ràng

Một test thường có một hành động chính. Có thể có nhiều bước để tạo ra hành động đó, ví dụ đăng nhập rồi gửi request, nhưng tránh xen kẽ nhiều thao tác độc lập không thuộc mục tiêu.

### 7.3. Assert phải kiểm tra hậu điều kiện

Sau hành động, kiểm tra các hậu điều kiện cần thiết. Đừng chỉ assert giá trị trả về nếu mục tiêu bao gồm trạng thái lưu hoặc side effect.

### 7.4. Ví dụ cấu trúc

~~~python
def test_approved_payment_confirms_order():
    # Arrange
    payment = PaymentStub.approved(
        transaction_id="TX-TEST-01",
        amount=245000,
        currency="VND",
    )
    repository = InMemoryOrderRepository()
    service = OrderService(payment, repository)
    order = valid_order(total=245000)

    # Act
    result = service.place_order(order)

    # Assert: các điều kiện cùng chứng minh việc xác nhận đơn
    assert result.status == "CONFIRMED"
    assert result.order_id is not None
    saved = repository.get(result.order_id)
    assert saved.status == "CONFIRMED"
    assert saved.total == 245000
    assert saved.payment_reference == "TX-TEST-01"
~~~

Ví dụ này có nhiều assertion nhưng một objective: đơn hợp lệ được xác nhận với đúng payment reference và total. Nếu mục tiêu là kiểm tra event publishing, có thể có một test riêng hoặc thêm assertion khi event là hậu điều kiện bắt buộc của cùng operation.

## 8. Tên test và khả năng đọc

Tên test nên diễn đạt điều kiện và expected chính. Một mẫu hữu ích:

~~~text
test_<behavior>_when_<condition>_then_<expected>
~~~

Ví dụ:

- test_order_is_confirmed_when_payment_is_approved
- test_duplicate_registration_is_rejected_for_same_student_and_class
- test_submission_is_not_created_when_assignment_is_closed

Tránh tên chung như test_order_works hoặc test_all. Tên tốt giúp người đọc hiểu mục tiêu trước khi xem code.

### 8.1. Một test không nên chứa nhiều tiêu đề nghiệp vụ

Nếu tên test cần liệt kê “đăng nhập, tạo đơn, thanh toán, gửi email và xuất báo cáo”, đó là tín hiệu test có thể quá rộng.

### 8.2. Dữ liệu đặt tên theo mục đích

Fixture nên mô tả tình huống:

- active_student_with_open_class
- order_with_approved_payment
- expired_session
- class_with_one_seat_left

Tên dữ liệu rõ giúp tránh phải suy luận từ ID ngẫu nhiên.

## 9. Ví dụ: một mục tiêu với nhiều assertion phù hợp

### 9.1. Objective

> Khi học viên ACTIVE nộp bài đúng hạn, hệ thống tạo một submission cho đúng học viên và bài tập, lưu nội dung, chuyển trạng thái sang SUBMITTED và trả về ID có thể truy vấn.

### 9.2. Preconditions

- Học viên A ACTIVE và thuộc lớp L1.
- Assignment AS-10 OPEN.
- Deadline chưa tới.
- File PDF F-01 hợp lệ.
- Chưa có submission cho A và AS-10.

### 9.3. Hành động

Học viên gửi file F-01 tới endpoint nộp bài.

### 9.4. Assertions

| Assertion | Expected | Vì sao thuộc cùng objective |
| --- | --- | --- |
| Response status | Theo contract, ví dụ 201 | Xác nhận request được chấp nhận |
| Submission ID | Có giá trị và đúng định dạng | Xác định entity được tạo |
| Owner | student_id là A | Đảm bảo liên kết đúng học viên |
| Assignment | assignment_id là AS-10 | Đảm bảo liên kết đúng bài tập |
| State | SUBMITTED | Xác nhận chuyển trạng thái |
| File metadata | Tên/size/checksum theo fixture | Xác nhận nội dung được ghi nhận |
| Uniqueness | Đúng một submission cho A và AS-10 | Không tạo bản ghi trùng |

Các assertion trên cùng chứng minh một hành vi nộp bài thành công. Nếu test cũng kiểm tra giảng viên chấm điểm, gửi email, xuất báo cáo và quyền xem dashboard, đó là các objective khác nên được tách hoặc kiểm tra ở suite khác.

### 9.5. Evidence

- Response và request ID.
- Submission record.
- File metadata/checksum.
- Correlation ID hoặc event nếu cần.
- Build và environment.

Assertion về file metadata không nhất thiết phải tải lại toàn bộ file nếu checksum từ nguồn lưu trữ có thẩm quyền đủ cho mục tiêu. Chọn evidence theo risk và contract.

## 10. Ví dụ: khi cần tách test

Với cùng luồng nộp bài, các test sau nên tách:

| Test | Objective | Lý do tách |
| --- | --- | --- |
| SUB-01 | Nộp bài hợp lệ đúng hạn | Luồng thành công |
| SUB-02 | Từ chối khi assignment CLOSED | Nhánh business rule khác |
| SUB-03 | Từ chối người không thuộc lớp | Authorization khác |
| SUB-04 | Retry không tạo submission trùng | Idempotency và failure recovery |
| SUB-05 | File vượt giới hạn bị từ chối | Validation và resource boundary |
| SUB-06 | Giảng viên được phân công xem bài | Quyền đọc và actor khác |

Các test có thể dùng chung helper, fixture builder và test data factory. Tách objective không có nghĩa phải sao chép setup hoặc viết code trùng lặp.

## 11. Assertion cho response, persisted state và side effect

### 11.1. Response

Kiểm tra response theo contract:

- Status.
- Schema.
- Required fields.
- Business values.
- Error code và message nếu thuộc mục tiêu.

### 11.2. Persisted state

Với thao tác ghi, xác minh dữ liệu ở nguồn có thẩm quyền:

- Bản ghi được tạo/cập nhật đúng.
- Quan hệ và owner đúng.
- Trạng thái cuối đúng.
- Không có dữ liệu thừa hoặc duplicate.

### 11.3. Side effect

Side effect có thể gồm:

- Event hoặc message.
- Notification.
- Payment/refund.
- Audit record.
- Job nền.

Chỉ assert side effect thuộc objective hoặc risk. Nếu event được xử lý bất đồng bộ, dùng điều kiện chờ và timeout đã xác định; không dùng sleep cố định rồi giả định hoàn tất.

### 11.4. Không dùng một assertion thay thế mọi bằng chứng

HTTP 201 không chứng minh database đúng. Database record không chứng minh người dùng nhìn thấy đúng. Event được publish không chứng minh consumer xử lý thành công. Chọn nguồn actual theo điều cần chứng minh.

## 12. Test quá lớn, test quá nhỏ và tầng kiểm thử

### 12.1. Test quá lớn

Dấu hiệu:

- Nhiều actor và mục tiêu độc lập.
- Quá nhiều bước qua nhiều module.
- Một failure khiến toàn bộ scenario dừng và không rõ nguyên nhân.
- Fixture phức tạp và cleanup khó.
- Chạy lâu, phụ thuộc nhiều dịch vụ.
- Thường xuyên fail do yếu tố ngoài mục tiêu.

Giải pháp: tách test theo behavior hoặc risk, giữ một số end-to-end journey đại diện cho hành trình quan trọng.

### 12.2. Test quá nhỏ

Dấu hiệu:

- Mỗi field của cùng một object tạo thành một test riêng dù setup giống hệt.
- Test không có tên nghiệp vụ rõ.
- Quá nhiều fixture trùng nhau.
- Failure chỉ ra một chi tiết nhưng không cho biết hành vi tổng thể.
- Test suite tăng số lượng nhưng không tăng phạm vi rủi ro.

Giải pháp: gom các assertion liên quan thành một test có objective rõ, hoặc dùng helper để giảm setup lặp.

### 12.3. Tầng kiểm thử ảnh hưởng cách gom assertion

| Cấp độ | Cách tổ chức thường phù hợp |
| --- | --- |
| Unit | Một behavior của function/class, nhiều assertion cho kết quả và invariant của behavior đó |
| Component | Một contract của component, có thể kiểm tra response và state nội bộ thuộc boundary |
| Integration | Một tương tác giữa các thành phần, có thể xác minh cả hai phía và side effect liên quan |
| System/E2E | Một hành trình người dùng có mục tiêu, tránh gom nhiều hành trình không liên quan |
| Acceptance | Một tiêu chí chấp nhận hoặc nhiệm vụ người dùng, có bằng chứng phù hợp |

Đây là hướng dẫn, không phải giới hạn cứng. Chọn phạm vi dựa trên mục tiêu, rủi ro, tốc độ phản hồi và khả năng chẩn đoán.

## 13. Assertion trong kiểm thử dữ liệu và invariant

### 13.1. Một objective có thể cần kiểm tra nhiều quan hệ

Ví dụ objective “hủy đơn không làm sai lệch tài chính” có thể yêu cầu:

- Order status là CANCELLED.
- Refund amount đúng theo policy.
- Tổng refund không vượt payment amount.
- Inventory được hoàn theo số lượng đã giữ.
- Không phát hai refund cho cùng một request.

Đây là nhiều assertion nhưng cùng phục vụ một invariant nghiệp vụ rộng. Nếu quy trình refund có state machine và rủi ro riêng, nên có thêm test chuyên biệt cho refund.

### 13.2. Property-based assertions

Với nhiều input, có thể kiểm tra một property thay vì liệt kê một assertion riêng cho mỗi ví dụ:

~~~python
for quantity in generated_positive_quantities:
    order = create_order(quantity=quantity)
    assert order.total >= 0
    assert order.item_count == quantity
~~~

Property phải có căn cứ nghiệp vụ. Lưu seed và input khi failure để tái hiện. Một test property có thể bao phủ nhiều giá trị nhưng vẫn có một mục tiêu logic, ví dụ tổng không âm cho mọi quantity hợp lệ.

### 13.3. Metamorphic assertion

Nếu không biết trước kết quả tuyệt đối, có thể kiểm tra quan hệ giữa các lần chạy:

- Cùng request và cùng idempotency key không tạo kết quả thứ hai.
- Thay đổi thứ tự item không làm đổi tổng nếu thứ tự không mang ý nghĩa.
- Người không có quyền không làm thay đổi trạng thái resource.

Các quan hệ phải được xác định từ rule độc lập, không dựa trên giả định tùy ý.

## 14. Failure diagnostics và báo cáo

### 14.1. Khi một assertion FAIL

Failure message nên cho biết:

- Objective/test ID.
- Assertion hoặc condition bị fail.
- Expected và actual.
- Field/path hoặc entity ID.
- Fixture và trạng thái ban đầu.
- Build/environment.
- Evidence reference hoặc correlation ID.

Ví dụ:

~~~text
Test: SUB-01 - Nộp bài hợp lệ đúng hạn
Failed condition: persisted submission state
Expected: SUBMITTED
Actual: PENDING
Submission ID: SUB-TEST-104
Request ID: REQ-TEST-77
Environment: integration-qa-01
~~~

### 14.2. Nhiều assertion thất bại có thể cùng một nguyên nhân

Nếu response status sai, submission ID thiếu và record không tồn tại, ba failure có thể là hậu quả của cùng một lỗi tạo submission. Report nên nhóm các symptom theo objective và evidence, không tạo ba defect độc lập nếu chưa có bằng chứng ba nguyên nhân khác nhau.

Ngược lại, nếu status đúng nhưng owner sai, đó có thể là một defect riêng về liên kết dữ liệu hoặc authorization.

### 14.3. Không kết luận nguyên nhân từ assertion

Assertion cho biết expected và actual khác nhau. Nó không tự chứng minh root cause. Người kiểm thử cần thu trace, log, record và điều kiện môi trường để điều tra. Giữ nguyên failure ban đầu, không sửa expected chỉ để test xanh.

## 15. Những anti-pattern thường gặp

| Anti-pattern | Vấn đề | Cách khắc phục |
| --- | --- | --- |
| Một assertion cho mọi test | Có thể bỏ sót hậu điều kiện quan trọng | Thêm assertion cần thiết cho objective |
| Quá nhiều objective trong một test | Failure khó chẩn đoán, test phụ thuộc dài | Tách theo behavior/risk |
| Assert mọi field của object | Test gãy vì thay đổi không thuộc contract | Assert field có ý nghĩa và schema phù hợp |
| Chỉ assert status code | Bỏ sót dữ liệu và side effect sai | Kiểm tra response, state và invariant liên quan |
| Assertion lặp cùng thông tin | Tăng noise và bảo trì | Loại assertion dư thừa |
| Soft assert sau khi prerequisite fail | Tiếp tục với state không đáng tin | Dùng hard assertion cho prerequisite |
| Test phụ thuộc thứ tự chạy | Flaky và khó chạy riêng | Fixture độc lập hoặc scenario sequence rõ |
| Test dùng chung dữ liệu mutable | Kết quả ảnh hưởng lẫn nhau | Namespace và cleanup riêng |
| Test name chung chung | Không rõ mục tiêu | Đặt tên theo behavior và condition |
| Assertion phụ thuộc private implementation | Refactor gây fail giả | Ưu tiên contract hoặc boundary phù hợp |
| Bỏ qua side effect quan trọng | Test PASS giả | Xác minh event/payment/notification khi thuộc objective |

## 16. Bài tập thực hành: chọn số assertion phù hợp

Một API xác nhận đăng ký lớp. Quy tắc:

- Chỉ học viên ACTIVE được đăng ký.
- Lớp phải OPEN và còn chỗ.
- Mỗi học viên chỉ có một registration CONFIRMED cho mỗi lớp.
- Khi đăng ký thành công, API trả registration ID.
- Database lưu đúng student ID, class ID và trạng thái CONFIRMED.
- Event RegistrationConfirmed được phát một lần.

### Câu hỏi

1. Viết một test objective cho luồng đăng ký thành công.
2. Đề xuất các assertion cần thiết để chứng minh objective.
3. Assertion nào có thể được xem là dư thừa nếu đã có assertion khác?
4. Test từ chối học viên SUSPENDED nên nằm trong cùng test hay test riêng?
5. Test kiểm tra event được phát một lần nên được tổ chức thế nào?
6. Nếu API trả 201 nhưng database không có registration, verdict là gì?

### Lời giải định hướng

**1. Objective:** khi học viên ACTIVE đăng ký lớp OPEN còn chỗ, hệ thống tạo một registration CONFIRMED cho đúng học viên/lớp và phát một event xác nhận theo contract.

**2. Assertion cần thiết:**

- Response status theo contract.
- Registration ID có giá trị.
- Record tồn tại ở nguồn dữ liệu có thẩm quyền.
- Student ID và class ID đúng.
- Status là CONFIRMED.
- Không có registration CONFIRMED trùng cho cùng học viên/lớp.
- Có đúng một event RegistrationConfirmed liên kết với registration.

Các assertion cùng chứng minh một thao tác đăng ký thành công và các hậu điều kiện của nó.

**3. Assertion có thể dư thừa:** kiểm tra status CONFIRMED nhiều lần ở response, log và object đã parse nếu các lần kiểm tra chỉ lặp cùng một nguồn và không chứng minh thêm điều gì. Tuy nhiên, kiểm tra response status và persisted status là hai nguồn khác nhau, có thể đều cần.

**4. Test SUSPENDED:** tách riêng vì đây là nhánh từ chối, expected khác và mục tiêu là kiểm tra eligibility. Có thể dùng chung fixture builder.

**5. Event:** nếu event phát đúng một lần là hậu điều kiện bắt buộc của thao tác đăng ký, có thể assertion trong integration test cùng objective; đồng thời có thể có test chuyên biệt cho delivery/retry của event nếu đó là risk riêng.

**6. Verdict:** FAIL. Response 201 không đủ chứng minh thao tác hoàn tất; persisted state bắt buộc đã không đạt. Thu request ID, trace và database evidence để điều tra.

## 17. Checklist cấu trúc test và assertion

### Objective và phạm vi

- [ ] Mục tiêu có thể diễn đạt bằng một hành vi, rule hoặc invariant?
- [ ] Test basis và risk được xác định?
- [ ] Preconditions và dữ liệu chỉ phục vụ objective?
- [ ] Không gom các hành vi độc lập chỉ vì chúng dùng cùng màn hình/API?

### Assertion

- [ ] Mỗi assertion trả lời một câu hỏi có ý nghĩa?
- [ ] Tổng số assertion đủ kiểm tra kết quả chính và hậu điều kiện quan trọng?
- [ ] Không có assertion trùng lặp hoặc phụ thuộc implementation không cần thiết?
- [ ] Expected có oracle độc lập?
- [ ] Assertion kiểm tra đúng nguồn actual?
- [ ] Hard/soft assertion được chọn theo quan hệ phụ thuộc và khả năng tiếp tục an toàn?

### Cấu trúc và chẩn đoán

- [ ] Arrange, Act, Assert dễ nhận biết?
- [ ] Tên test mô tả behavior và condition?
- [ ] Fixture và cleanup độc lập?
- [ ] Failure message có expected, actual, path và run context?
- [ ] Các failure có thể cùng nguyên nhân được nhóm và điều tra?
- [ ] Test có thể chạy độc lập khi mục tiêu không phải sequence?

### Coverage và bảo trì

- [ ] Requirement/risk được truy vết tới test?
- [ ] Side effect quan trọng được kiểm tra ở ít nhất một tầng phù hợp?
- [ ] Có test chuyên biệt cho nhánh và rủi ro khác?
- [ ] Test suite không quá lớn hoặc bị chia vụn không cần thiết?
- [ ] Giới hạn bằng chứng và phạm vi chưa kiểm tra được ghi rõ?

**Ghi nhớ:** một test nên có một mục tiêu logic rõ ràng, nhưng mục tiêu đó có thể cần nhiều assertion để kiểm tra response, trạng thái lưu, quan hệ dữ liệu và side effect. Chọn assertion theo requirement và risk; tách test khi hành vi, nhánh, quyền, nguồn bằng chứng hoặc nguyên nhân thất bại khác nhau. Dùng hard assertion cho prerequisite, soft assertion cho các điều kiện độc lập có thể tiếp tục an toàn, và luôn giữ test đủ nhỏ để người đọc hiểu nó chứng minh điều gì.
