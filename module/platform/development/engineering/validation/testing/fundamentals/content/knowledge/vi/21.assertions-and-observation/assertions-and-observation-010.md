# Tránh phép kiểm thử không có kết luận hoặc luôn thành công

Một test có thể chạy hết mà không báo lỗi nhưng vẫn không chứng minh được hành vi nào của phần mềm. Ví dụ, test gọi một hàm rồi kết thúc mà không kiểm tra kết quả; test chỉ xác minh một biến luôn tồn tại; test bắt mọi exception rồi bỏ qua; hoặc test chỉ kiểm tra một mock được gọi mà không xác minh trạng thái nghiệp vụ. Những test như vậy tạo ra màu xanh trong báo cáo nhưng có thể vẫn xanh khi chức năng bị hỏng.

Một phép kiểm thử có giá trị cần có **điều kiện cần xác minh, cách quan sát kết quả và kết luận có thể phân biệt đúng với sai**. Assertion (khẳng định) diễn đạt điều kiện phải đúng; test oracle cung cấp căn cứ xác định kết quả mong đợi; observation (quan sát) thu thập kết quả thực tế. Nếu thiếu một mắt xích, test có thể không kết luận được hoặc kết luận sai.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào thiết kế assertion và quan sát để test không trở thành phép chạy hình thức, luôn Pass hoặc không phát hiện được hành vi sai.

Sau bài học, người học có thể:

- Giải thích vai trò của assertion, oracle và observation trong một test có kết luận.
- Nhận diện test không có assertion, assertion yếu, assertion luôn đúng và lỗi bị nuốt.
- Thiết kế assertion kiểm tra kết quả, trạng thái, bất biến và side effect theo yêu cầu.
- Phân biệt kiểm tra kết quả nghiệp vụ với kiểm tra implementation detail.
- Kiểm tra cả trường hợp thành công, thất bại, dữ liệu biên và hành vi không được phép.
- Quan sát đúng hành vi đồng bộ, bất đồng bộ và side effect.
- Dùng negative control, mutation testing và review test để đánh giá khả năng phát hiện lỗi.
- Ghi nhận kết quả Pass, Fail, Error, Skipped hoặc Inconclusive đúng với bằng chứng.

## 1. Một test có kết luận cần những gì?

Một test có kết luận không chỉ thực hiện thao tác. Nó cần chứng minh một claim cụ thể bằng cách so sánh kết quả quan sát được với kết quả mong đợi.

Một cấu trúc cơ bản thường gồm:

1. **Arrange:** chuẩn bị dữ liệu, trạng thái và dependency cần thiết.
2. **Act:** thực hiện hành động hoặc gọi chức năng đang kiểm thử.
3. **Observe:** thu thập kết quả từ đúng nguồn có thẩm quyền.
4. **Assert:** so sánh kết quả với điều kiện mong đợi.
5. **Report:** ghi kết luận và bằng chứng khi test kết thúc.

Ví dụ, khi kiểm tra chức năng đăng ký khóa học:

- Arrange: tạo học viên đủ điều kiện và khóa học còn chỗ.
- Act: gửi yêu cầu đăng ký.
- Observe: đọc response và trạng thái đăng ký đã lưu.
- Assert: response báo thành công, đăng ký ở trạng thái CONFIRMED và số chỗ được giữ đúng một lần.
- Report: test Pass khi mọi điều kiện bắt buộc đều đúng.

Nếu test chỉ gửi request rồi không kiểm tra response hoặc trạng thái lưu, nó chưa chứng minh đăng ký thành công. Nếu test chỉ kiểm tra response thành công nhưng không kiểm tra dữ liệu được lưu, nó có thể bỏ sót lỗi persistence.

### 1.1. Assertion

**Assertion** là một khẳng định có thể đánh giá đúng hoặc sai tại một điểm trong test. Ví dụ:

- Tổng tiền đơn hàng bằng tổng các dòng hàng, thuế và phí theo quy tắc.
- Người dùng không đủ quyền nhận phản hồi từ chối.
- Số đăng ký xác nhận không vượt sức chứa.
- Khi thanh toán bị từ chối, đơn không chuyển sang trạng thái đã thanh toán.
- Một request logic được gửi lại không tạo giao dịch trùng.

Assertion phải gắn với yêu cầu hoặc rủi ro. Một biểu thức có thể đúng về cú pháp nhưng không có ý nghĩa kiểm thử nếu nó không kiểm tra hành vi cần bảo vệ.

### 1.2. Test oracle

**Test oracle** là căn cứ dùng để xác định kết quả nào được xem là đúng. Oracle có thể đến từ:

- Tiêu chí chấp nhận hoặc quy tắc nghiệp vụ đã được duyệt.
- Công thức hoặc đặc tả kỹ thuật độc lập.
- Một mô hình tham chiếu.
- Một bất biến phải luôn đúng.
- Một quan hệ giữa nhiều lần thực thi.
- Kết quả chuẩn được xác nhận bởi chuyên gia miền nghiệp vụ.

Không nên lấy chính kết quả của hàm đang kiểm thử làm kết quả mong đợi. Nếu cả implementation và oracle dùng cùng logic sai, test có thể Pass dù sản phẩm sai.

### 1.3. Observation

**Observation** là cách thu thập kết quả thực tế. Nguồn quan sát có thể là:

- Giá trị trả về.
- HTTP status, response body và headers.
- Trạng thái đối tượng sau thao tác.
- Bản ghi trong database.
- Event hoặc message.
- Log, trace và audit record.
- Nội dung giao diện hoặc trạng thái accessibility.
- Tác động tới tài nguyên bên ngoài.

Chọn nguồn quan sát phù hợp với claim. Nếu muốn chứng minh dữ liệu đã commit, chỉ quan sát thông báo trên giao diện là chưa đủ. Nếu muốn chứng minh API trả đúng lỗi, chỉ truy vấn database không đủ.

### 1.4. Kết luận kiểm thử

Một test cần kết thúc bằng một kết luận có ý nghĩa:

- **Pass:** mọi assertion bắt buộc đều được đánh giá và đạt.
- **Fail:** một hoặc nhiều assertion cho thấy hành vi khác mong đợi.
- **Error:** test không hoàn thành đúng quy trình vì lỗi ở test harness, môi trường hoặc lỗi không được xử lý như một kết quả nghiệp vụ.
- **Skipped:** test được chủ động bỏ qua theo điều kiện hoặc cấu hình đã biết.
- **Inconclusive:** không đủ bằng chứng để kết luận, ví dụ dependency không sẵn sàng hoặc trạng thái không thể quan sát được.

Không được đổi Error, Skipped hoặc Inconclusive thành Pass chỉ để làm báo cáo xanh. Một test không chạy được không phải bằng chứng chức năng đúng.

## 2. Nhận diện test không có kết luận

Một test có thể được thực thi và được framework đánh dấu Pass mà không kiểm tra điều gì có ý nghĩa. Những dấu hiệu sau cần được xem xét trong code review.

### 2.1. Không có assertion

~~~python
def test_create_order():
    order_service.create_order(valid_request())
~~~

Test trên chỉ chứng minh lời gọi không làm test kết thúc bằng exception chưa được xử lý. Nó không chứng minh:

- Đơn hàng được tạo.
- Trạng thái đơn đúng.
- Tổng tiền đúng.
- Dữ liệu được lưu.
- Sự kiện xác nhận được phát.

Nếu mục tiêu là xác minh hàm không ném exception, cần viết rõ đó là claim và xác định vì sao việc không có exception là đủ. Với hầu hết test nghiệp vụ, cần thêm assertion về kết quả.

### 2.2. Assertion quá yếu

~~~python
result = calculate_total(items)
assert result is not None
~~~

Assertion chỉ xác minh kết quả khác None. Nếu hàm trả về 0, số âm hoặc một tổng sai, test vẫn Pass.

Nếu yêu cầu là tổng tiền bằng 150.000, assertion cần so sánh với 150.000 theo quy tắc làm tròn và đơn vị tiền tệ. Nếu giá trị thay đổi theo dữ liệu, cần tính expected value từ oracle độc lập.

### 2.3. Assertion luôn đúng

~~~python
assert True
assert 1 == 1
assert result == result
~~~

Các biểu thức này luôn đúng hoặc so sánh một giá trị với chính nó. Chúng không phụ thuộc hành vi của sản phẩm và không thể phát hiện defect.

Một dạng tinh vi hơn là:

~~~python
expected = service.calculate_total(items)
actual = service.calculate_total(items)
assert actual == expected
~~~

Hai lần gọi cùng implementation có thể cùng trả một kết quả sai. Oracle phải độc lập hoặc dựa trên một quy tắc đã xác minh.

### 2.4. Chỉ kiểm tra kiểu hoặc sự tồn tại

~~~python
assert isinstance(response, dict)
assert response
assert len(response) > 0
~~~

Những assertion này đôi khi hữu ích như điều kiện phụ, nhưng thường chưa đủ. Một response dạng dictionary có thể chứa sai mã trạng thái, thiếu trường bắt buộc hoặc dữ liệu sai.

Hãy kiểm tra các thuộc tính quan trọng của hợp đồng:

- Mã kết quả hoặc trạng thái.
- Trường bắt buộc.
- Kiểu và miền giá trị.
- Quan hệ giữa các trường.
- Dữ liệu và side effect cần có hoặc không được có.

### 2.5. Bắt exception rồi bỏ qua

~~~python
try:
    service.confirm_order(order_id)
except Exception:
    pass
~~~

Test này có thể Pass ngay cả khi chức năng luôn ném lỗi. Việc bắt exception mà không xác minh loại lỗi và hậu quả làm mất tín hiệu quan trọng.

Nếu yêu cầu là thao tác phải thất bại, hãy xác minh đúng exception hoặc response được quy định, sau đó kiểm tra trạng thái không bị thay đổi sai. Nếu yêu cầu là thao tác thành công, exception phải làm test fail.

## 3. Assertion luôn thành công do điều kiện test sai

Không phải mọi assertion vô nghĩa đều hiển nhiên như assert True. Một số lỗi xuất phát từ cách viết điều kiện, chọn dữ liệu hoặc cấu hình test.

### 3.1. Assertion chỉ chạy trong nhánh không được thực thi

~~~python
if response.status_code == 500:
    assert response.json()["error"] == "INTERNAL_ERROR"
~~~

Nếu response là 200, khối assertion không chạy và test vẫn Pass. Trong khi đó, nếu mục tiêu là xác minh API trả lỗi 500, test cần assert status code trước:

~~~python
assert response.status_code == 500
assert response.json()["error"] == "INTERNAL_ERROR"
~~~

### 3.2. Điều kiện kiểm tra không liên quan đến dữ liệu thực tế

~~~python
assert expected_total >= 0
~~~

Assertion chỉ kiểm tra biến expected, không kiểm tra kết quả sản phẩm. Cần so sánh actual với expected:

~~~python
assert response["total"] == expected_total
~~~

Đồng thời phải bảo đảm expected_total được tính độc lập và có căn cứ.

### 3.3. So sánh sai do ép kiểu hoặc làm tròn

Ví dụ, chuyển mọi giá trị thành chuỗi trước khi so sánh có thể che khác biệt kiểu hoặc định dạng. So sánh số thực bằng sai số quá lớn có thể chấp nhận kết quả sai.

Với tiền tệ:

- Xác định đơn vị nhỏ nhất và kiểu số được dùng.
- Áp dụng đúng quy tắc làm tròn.
- So sánh theo độ chính xác đã được đặc tả.
- Không dùng tolerance lớn chỉ để test Pass.

Với số thực trong khoa học hoặc đo lường, dùng tolerance có căn cứ theo miền giá trị và sai số cho phép.

### 3.4. Test data không kích hoạt nhánh cần kiểm tra

Một test có thể mang tên “từ chối đăng ký khi hết chỗ” nhưng dữ liệu lại tạo khóa học còn chỗ. Nếu assertion chỉ kiểm tra response có tồn tại, test vẫn Pass mà không kiểm tra điều kiện hết chỗ.

Để tránh lỗi này:

- Assert trạng thái ban đầu của fixture.
- Kiểm tra dữ liệu test thật sự thỏa tiền điều kiện.
- Thực hiện thao tác.
- Assert kết quả và trạng thái cuối.
- Nếu cần, kiểm tra nhánh được thực thi bằng observable behavior thay vì phụ thuộc vào chi tiết nội bộ.

### 3.5. Test bị bỏ qua nhưng báo cáo như đã Pass

Test có thể không chạy do tag, filter, điều kiện môi trường hoặc annotation. Báo cáo cần phân biệt test đã chạy với test bị skip.

Nếu một test bắt buộc cho release bị skip, phải đánh giá khoảng trống và lý do. Không được cộng test skip vào số test Pass.

## 4. Thiết kế assertion từ yêu cầu

Assertion tốt bắt đầu từ một claim cụ thể, không bắt đầu từ những gì framework cung cấp dễ dàng.

### 4.1. Chuyển yêu cầu thành điều kiện quan sát được

Giả sử yêu cầu: “Người dùng không đủ điều kiện không thể đăng ký khóa học đã đủ sức chứa.”

Có thể tách thành các điều kiện:

1. Request bị từ chối theo hợp đồng.
2. Không tạo đăng ký ở trạng thái CONFIRMED.
3. Số chỗ còn lại không giảm.
4. Không phát event đăng ký thành công.
5. Lý do từ chối được trả về hoặc ghi nhận theo chính sách.

Mỗi điều kiện tương ứng với một assertion và nguồn quan sát.

### 4.2. Kiểm tra kết quả nghiệp vụ

Ưu tiên kết quả mà caller hoặc người dùng quan tâm:

- Trạng thái đơn.
- Số tiền cuối.
- Quyền truy cập.
- Số lượng tài nguyên.
- Trạng thái đăng ký.
- Kết quả xử lý yêu cầu.

Không chỉ kiểm tra phương thức private được gọi hoặc một biến nội bộ được gán.

### 4.3. Kiểm tra bất biến

Bất biến là quy tắc phải luôn đúng trong phạm vi đã xác định. Ví dụ:

- Số dư không âm nếu không cho phép thấu chi.
- Số đăng ký xác nhận không vượt sức chứa.
- Số tiền hoàn không vượt số tiền đã thu.
- Mỗi cặp học viên và khóa học chỉ có một đăng ký hiệu lực.
- Một request logic không tạo side effect trùng khi retry.

Test có thể kiểm tra bất biến sau từng thao tác hoặc sau khi một quy trình hoàn tất.

### 4.4. Kiểm tra cả điều cần có và điều không được có

Một test thường cần hai nhóm assertion:

- **Positive assertion:** xác minh điều phải xảy ra.
- **Negative assertion:** xác minh điều không được xảy ra.

Ví dụ khi thanh toán bị từ chối:

- Đơn chuyển sang PAYMENT_FAILED hoặc trạng thái đã quy định.
- Không phát OrderConfirmed.
- Không tạo reservation giao hàng.
- Không ghi nhận số tiền đã thu như một giao dịch thành công.

Chỉ assert trạng thái PAYMENT_FAILED có thể chưa đủ nếu một side effect sai vẫn xảy ra.

### 4.5. Không kiểm tra quá nhiều điều không liên quan

Một test nên có mục tiêu chính rõ. Có thể có nhiều assertion nếu chúng cùng xác minh một quy tắc hoặc một chuyển đổi. Nhưng nếu test kiểm tra quá nhiều hành vi độc lập, khi fail sẽ khó xác định nguyên nhân và có thể trở nên mong manh.

Tách test khi:

- Các assertion thuộc các yêu cầu độc lập.
- Các điều kiện tiền đề khác nhau.
- Một phần hành vi có thể được kiểm tra riêng với chi phí thấp.
- Failure ở một phần không nên che khuất kết quả phần khác.

Giữ chung khi các assertion cùng bảo vệ một bất biến hoặc một giao dịch phải nguyên tử.

## 5. Chọn observation đúng nguồn

Assertion chỉ đáng tin khi quan sát đúng đối tượng và đúng thời điểm.

### 5.1. Giá trị trả về

Phù hợp khi claim liên quan trực tiếp tới kết quả của hàm hoặc API. Ví dụ, hàm tính thuế trả số tiền theo công thức đã xác định.

Giới hạn: giá trị trả về có thể đúng nhưng side effect lưu trữ hoặc phát event sai.

### 5.2. Trạng thái đã lưu

Phù hợp khi claim liên quan persistence, workflow hoặc dữ liệu sau thao tác. Hãy đọc từ nguồn có thẩm quyền và đảm bảo truy vấn quan sát không dùng cùng cache hoặc mock đang kiểm thử nếu mục tiêu là database thật.

Giới hạn: dữ liệu lưu đúng không chứng minh notification, event hoặc tích hợp khác đã thành công.

### 5.3. Event, message và side effect

Nếu cần xác minh event:

- Kiểm tra event có được tạo theo schema.
- Kiểm tra đúng aggregate ID và correlation ID.
- Kiểm tra event chỉ phát khi điều kiện thành công.
- Kiểm tra không phát event trùng ngoài hợp đồng.
- Nếu cần chứng minh broker nhận hoặc consumer xử lý, quan sát ở broker hoặc phía consumer.

Một spy publisher chỉ chứng minh lời gọi tới spy; nó không chứng minh broker thật đã nhận message.

### 5.4. Giao diện

UI observation có thể kiểm tra:

- Nội dung hiển thị.
- Trạng thái nút hoặc trường.
- Thông báo validation.
- Điều hướng sau thao tác.
- Khả năng truy cập và trạng thái focus.

UI observation không thay thế xác minh dữ liệu phía server nếu claim liên quan persistence hoặc bảo mật.

### 5.5. Log và trace

Log hữu ích cho chẩn đoán và một số yêu cầu audit. Tuy nhiên, tránh assert nguyên văn toàn bộ log nếu nội dung thay đổi không ảnh hưởng hành vi. Ưu tiên trường cấu trúc có ý nghĩa như event type, entity ID, severity hoặc correlation ID.

Không ghi hoặc hiển thị bí mật, token, dữ liệu cá nhân hay thông tin thanh toán nhạy cảm trong bằng chứng test.

## 6. Kiểm tra exception và lỗi theo đúng hợp đồng

Một test âm tính cần xác minh đúng loại lỗi, vị trí lỗi và trạng thái sau lỗi.

### 6.1. Chỉ xác minh có exception là chưa đủ

~~~python
with pytest.raises(Exception):
    service.register(student_id, course_id)
~~~

Test trên có thể Pass với bất kỳ exception nào, kể cả lỗi database không mong đợi hoặc lỗi lập trình. Nếu hợp đồng quy định một lỗi nghiệp vụ cụ thể, hãy xác minh đúng loại và thông tin cần thiết.

~~~python
with pytest.raises(RegistrationClosedError):
    service.register(student_id, course_id)
~~~

Nếu API trả response lỗi thay vì exception, kiểm tra status, error code và cấu trúc lỗi theo hợp đồng.

### 6.2. Xác minh trạng thái sau lỗi

Ví dụ, khi đăng ký bị từ chối vì khóa học đóng:

- Không tạo đăng ký xác nhận.
- Không giảm sức chứa.
- Không tạo bản ghi thanh toán.
- Không phát event đăng ký thành công.

Lỗi phải được xử lý an toàn, không để lại dữ liệu một phần.

### 6.3. Phân biệt lỗi nghiệp vụ với lỗi hệ thống

Lỗi nghiệp vụ có thể là hết chỗ, không đủ điều kiện hoặc không có quyền. Lỗi hệ thống có thể là database unavailable, timeout hoặc serialization failure. Test cần xác định loại lỗi theo yêu cầu, không bắt một exception chung rồi xem mọi failure là kết quả mong đợi.

## 7. Assertion trong xử lý bất đồng bộ

Một nguồn phổ biến của test không có kết luận là quan sát quá sớm hoặc không chờ đúng điều kiện.

Ví dụ, service gửi event rồi worker cập nhật trạng thái sau một khoảng thời gian. Test gọi API và lập tức đọc trạng thái cuối. Nếu chưa chờ worker xử lý, test có thể fail giả. Ngược lại, nếu chỉ sleep lâu rồi assert response tồn tại, test có thể không xác minh worker thực sự đã chạy.

### 7.1. Chờ theo điều kiện, không chỉ chờ một khoảng cố định

Ưu tiên polling hoặc wait helper có timeout:

~~~python
eventually(
    lambda: repository.get(order_id).status == "CONFIRMED",
    timeout_seconds=5
)
~~~

Đây là pseudocode minh họa. Wait helper cần:

- Kiểm tra điều kiện thực tế.
- Có timeout hữu hạn.
- Báo rõ giá trị cuối khi hết thời gian.
- Không nuốt exception bất ngờ.
- Dùng interval phù hợp để tránh tạo tải không cần thiết.

Sleep cố định có thể vừa quá ngắn gây flaky vừa quá dài làm suite chậm.

### 7.2. Phân biệt eventual consistency với lỗi

Nếu hệ thống cam kết nhất quán cuối cùng, test cần xác định điều kiện hội tụ và thời hạn chấp nhận được. Không nên yêu cầu dữ liệu cập nhật tức thì nếu hợp đồng không hứa điều đó.

Tuy nhiên, timeout của wait helper phải làm test fail hoặc Inconclusive theo cách framework hỗ trợ. Không được để hết thời gian rồi bỏ qua assertion.

### 7.3. Đợi đúng sự kiện

Khi test message processing:

- Subscribe hoặc chuẩn bị observer trước khi gửi event.
- Dùng correlation ID hoặc message key để phân biệt message của test.
- Chờ đúng message hoặc trạng thái đích.
- Assert payload và side effect.
- Cleanup subscription và dữ liệu.

Không dùng một message bất kỳ trong queue làm bằng chứng nếu queue dùng chung với test khác.

### 7.4. Tránh race trong chính test

Test có thể tạo race do:

- Dùng chung object mutable giữa các thread.
- Đọc state trước khi worker commit.
- Không chờ tác vụ hoàn tất.
- Dùng biến cờ không có cơ chế đồng bộ.
- Chia sẻ queue hoặc dữ liệu giữa nhiều test.

Thiết kế observer có đồng bộ rõ ràng và dữ liệu cô lập.

## 8. Kiểm tra hành vi không xảy ra

Assertion phủ định thường khó hơn assertion khẳng định vì “không thấy gì” trong một khoảng quan sát không chứng minh điều đó sẽ không xảy ra sau này.

### 8.1. Xác định phạm vi và khoảng thời gian

Ví dụ, yêu cầu “không gửi email khi thanh toán bị từ chối” cần xác định:

- Email nào không được gửi?
- Trong khoảng thời gian nào?
- Có event nào có thể tạo email trễ không?
- Có retry hoặc worker bất đồng bộ không?
- Nguồn quan sát nào đáng tin cậy?

Một test có thể xác minh không có email event được tạo trong luồng xử lý và không có email delivery được ghi nhận trong khoảng thời gian theo hợp đồng.

### 8.2. Kiểm tra số lần side effect

Khi yêu cầu một thao tác chỉ xảy ra một lần, hãy quan sát số lần tại boundary có ý nghĩa. Ví dụ, một lệnh thu tiền không được gửi hai lần với cùng idempotency key.

Kiểm tra một mock được gọi đúng một lần hữu ích cho logic service. Nếu claim liên quan giao dịch thật, cần thêm integration test hoặc đối soát sandbox.

### 8.3. Kiểm tra không thay đổi trạng thái

Với thao tác bị từ chối, chụp trạng thái ban đầu và so sánh các trường có liên quan sau thao tác. Không nhất thiết mọi timestamp hoặc audit record phải giữ nguyên; có thể chính sách yêu cầu ghi nhận lần từ chối. Hãy phân biệt dữ liệu nghiệp vụ không được thay đổi với audit được phép phát sinh.

## 9. Đánh giá sức mạnh của assertion

Một assertion mạnh có khả năng phân biệt hành vi đúng với những sai lệch quan trọng. Có thể đánh giá bằng cách hỏi: nếu implementation có một defect cụ thể, assertion này có fail không?

### 9.1. So sánh assertion yếu và assertion có mục tiêu

| Mục tiêu | Assertion yếu | Assertion có mục tiêu |
| --- | --- | --- |
| API từ chối request không hợp lệ | Response tồn tại | Status và error code đúng; dữ liệu không bị tạo |
| Tính tổng đơn hàng | Kết quả khác null | Tổng bằng oracle độc lập theo quy tắc thuế và làm tròn |
| Đăng ký khóa học | Có response | Trạng thái xác nhận, một chỗ được giữ và không có đăng ký trùng |
| Thanh toán thất bại | Không có exception | Trạng thái thất bại đúng; không có giao dịch thu tiền hoặc event giao hàng |
| Phân quyền | Response là JSON | Request bị từ chối và không lộ dữ liệu ngoài quyền |
| Xử lý event | Publisher được gọi | Payload đúng, được ghi theo hợp đồng và consumer tạo side effect mong đợi |

### 9.2. Assertion phải có độ nhạy với defect

Hãy xem xét các lỗi có thể xảy ra:

- Toán tử biên sai.
- Đảo điều kiện true/false.
- Bỏ qua validation.
- Dùng nhầm ID.
- Nhân đôi side effect.
- Không rollback.
- Chấp nhận người dùng sai quyền.
- Xử lý nhầm trạng thái cũ.

Nếu test vẫn Pass khi một lỗi quan trọng xuất hiện, assertion hoặc dữ liệu chưa đủ mạnh.

### 9.3. Tránh kiểm tra implementation detail

Không phải assertion càng nhiều càng tốt. Assertion vào thứ tự gọi private helper, biến nội bộ hoặc số lần gọi một hàm không có ý nghĩa bên ngoài có thể làm test vỡ khi refactor.

Hãy kiểm tra hợp đồng công khai và kết quả có ý nghĩa. Kiểm tra tương tác nội bộ khi nó phản ánh một yêu cầu thực, ví dụ không được gọi cổng thanh toán khi validation thất bại.

## 10. Negative control và mutation testing

Một cách đánh giá test có thực sự phát hiện lỗi là chủ động đưa vào một thay đổi sai có kiểm soát rồi xem test có phát hiện hay không.

### 10.1. Negative control

Negative control là trường hợp được thiết kế để chứng minh phép đo hoặc assertion có thể phát hiện điều kiện không đạt.

Ví dụ, nếu test kiểm tra chức năng từ chối đăng ký khi hết chỗ, hãy xác minh fixture thật sự có sức chứa bằng số đăng ký hiện tại trước khi gửi yêu cầu mới. Có thể có một ca kiểm soát với khóa học còn chỗ để xác nhận nhánh hợp lệ, và một ca hết chỗ để xác nhận nhánh từ chối.

Nếu cả hai ca đều Pass dù trạng thái ban đầu không khác nhau, có thể test chưa kiểm tra đúng điều kiện.

### 10.2. Mutation testing

Mutation testing tạo các thay đổi nhỏ có chủ đích trong code, gọi là mutation, để kiểm tra suite có phát hiện không. Ví dụ:

- Đổi toán tử lớn hơn thành lớn hơn hoặc bằng.
- Bỏ một điều kiện validation.
- Thay trạng thái PAYMENT_FAILED thành PAID.
- Bỏ thao tác rollback.
- Thay số tiền thực tế bằng 0.

Nếu test vẫn Pass sau mutation, test có thể thiếu assertion, dữ liệu không kích hoạt nhánh hoặc oracle yếu.

### 10.3. Mutation score và giới hạn

Mutation score thường được tính dựa trên số mutation bị test phát hiện so với số mutation có thể đánh giá, theo quy tắc của công cụ. Mutation score cao không chứng minh hệ thống không có defect; nó chỉ là một tín hiệu về khả năng suite phát hiện một nhóm thay đổi sai được tạo ra.

Một số mutation có thể tương đương về hành vi trong phạm vi test hoặc không thể kích hoạt. Cần phân loại mutation survived, killed, equivalent và timeout theo công cụ.

### 10.4. Dùng mutation để cải thiện assertion

Khi mutation sống sót:

1. Xác định mutation đã thay đổi hành vi nào.
2. Xác định test nào lẽ ra phải fail.
3. Kiểm tra dữ liệu có đi qua nhánh bị thay đổi không.
4. Kiểm tra oracle có độc lập và đúng không.
5. Bổ sung assertion hoặc test case gắn với yêu cầu.
6. Chạy lại test để xác nhận mutation bị phát hiện.

Không nên thêm assertion chỉ để giết mutation nếu nó kiểm tra chi tiết không thuộc hợp đồng.

## 11. Test isolation, setup và cleanup

Test có thể cho kết quả Pass giả khi dữ liệu từ test trước làm điều kiện kiểm tra trở nên dễ dàng hoặc che giấu lỗi.

### 11.1. Fixture phải được xác minh

Trước khi Act, xác minh fixture ở trạng thái mong đợi. Ví dụ:

- Khóa học thật sự còn 0 chỗ trong test hết chỗ.
- Tài khoản có đúng vai trò cần kiểm tra.
- Đơn hàng ở trạng thái NEW.
- Chưa tồn tại bản ghi trùng.

Không dựa vào tên fixture hoặc tên test để suy ra dữ liệu thực tế.

### 11.2. Cleanup không được che failure

Cleanup có thể xóa dữ liệu trước khi assertion hoặc log được thu thập. Hãy giữ lại bằng chứng cần thiết trước khi cleanup, hoặc dùng transaction rollback trong môi trường test nếu phù hợp.

Nếu cleanup thất bại, báo riêng lỗi cleanup. Không được ghi test Pass chỉ vì assertion chính đã chạy qua trong khi trạng thái môi trường bị bỏ lại gây ảnh hưởng các test sau.

### 11.3. Không dùng trạng thái dùng chung không kiểm soát

Các test chạy song song cần:

- ID và dữ liệu riêng.
- Queue hoặc topic được cô lập khi có thể.
- Database schema hoặc namespace phù hợp.
- Không dùng một user hoặc một resource có thể bị test khác sửa.
- Cleanup an toàn và có thể lặp.

## 12. Assertion cho dữ liệu và API

Với API, một assertion có kết luận nên kiểm tra hợp đồng ở nhiều chiều phù hợp với claim.

### 12.1. Status và response body

~~~python
response = client.post("/registrations", json=payload)

assert response.status_code == 201
body = response.json()
assert body["status"] == "CONFIRMED"
assert body["studentId"] == payload["studentId"]
assert body["courseId"] == payload["courseId"]
~~~

Ví dụ này kiểm tra status và các trường cốt lõi. Test có thể cần thêm assertion về ID, timestamp, links hoặc schema tùy hợp đồng.

### 12.2. Lỗi validation

~~~python
response = client.post("/bookings", json=invalid_payload)

assert response.status_code == 422
assert response.json()["errorCode"] == "INVALID_DATE_RANGE"
assert repository.count_bookings() == 0
~~~

Status và error code phải theo hợp đồng thực tế. Assertion cuối kiểm tra không có booking được lưu nếu yêu cầu từ chối toàn bộ request.

### 12.3. Không chỉ kiểm tra trường có mặt

Response có thể chứa đủ trường nhưng giá trị sai. Hãy kiểm tra:

- ID đúng đối tượng.
- Enum nằm trong tập được phép và đúng trạng thái mong đợi.
- Số tiền, số lượng và ngày đúng.
- Quan hệ giữa các trường hợp lệ.
- Dữ liệu nhạy cảm không bị trả về ngoài quyền.
- Không có trường nội bộ không được công khai nếu đó là yêu cầu bảo mật.

## 13. Assertion cho UI và trải nghiệm người dùng

UI test cũng cần assertion có ý nghĩa. Việc tìm thấy một element không đủ chứng minh người dùng có thể hoàn thành tác vụ.

Ví dụ với form đăng ký:

- Trường bắt buộc được đánh dấu đúng.
- Khi thiếu email, thông báo lỗi liên kết đúng trường.
- Sau khi sửa email, lỗi được gỡ.
- Khi gửi thành công, giao diện hiển thị trạng thái xác nhận và mã đăng ký.
- Khi API từ chối, dữ liệu đã nhập không bị mất ngoài quy tắc.

### 13.1. Tránh selector làm test luôn tìm thấy nhầm element

Selector quá rộng có thể khớp một element ẩn, element trong modal cũ hoặc một dòng dữ liệu khác. Hãy xác định đúng vùng, vai trò accessibility, tên hiển thị và trạng thái element.

### 13.2. Assert trạng thái người dùng có thể nhận biết

Ưu tiên text, role, accessible name, trạng thái disabled/enabled, điều hướng và nội dung thực tế. Chỉ kiểm tra class CSS hoặc cấu trúc DOM khi đó là yêu cầu kỹ thuật cụ thể.

### 13.3. Đợi UI ổn định

Đợi element xuất hiện hoặc trạng thái thay đổi theo điều kiện. Tránh sleep cố định dài và tránh assert trước khi request hoàn tất. Timeout phải tạo failure rõ ràng.

## 14. Assertion cho số liệu, thời gian và dữ liệu ngẫu nhiên

### 14.1. Số thực

So sánh số thực cần tolerance có căn cứ. Ví dụ, nếu sai số cho phép là 0,001 thì không dùng tolerance 1,0 chỉ để tránh test fail.

### 14.2. Thời gian

Test thời gian nên kiểm soát clock hoặc dùng thời điểm cố định khi có thể. Xác định múi giờ, độ chính xác, inclusive/exclusive boundary và cách xử lý daylight saving nếu hệ thống có liên quan.

Không so sánh timestamp chính xác đến mili giây nếu hợp đồng chỉ bảo đảm độ chính xác đến giây.

### 14.3. Dữ liệu ngẫu nhiên

Khi test sinh dữ liệu ngẫu nhiên:

- Lưu seed khi có failure.
- Kiểm tra property có thể đánh giá đúng/sai.
- Đảm bảo generator tạo miền dữ liệu có ý nghĩa.
- Thu nhỏ input khi công cụ hỗ trợ.
- Không dùng randomness khiến test không thể tái lập mà không lưu bằng chứng.

### 14.4. So sánh cấu trúc

Khi so sánh object hoặc JSON, xác định trường nào có ý nghĩa, trường nào biến động như timestamp hoặc generated ID. Không loại bỏ quá nhiều trường khiến assertion bỏ sót defect; cũng không assert mọi trường kỹ thuật không ổn định nếu chúng không thuộc hợp đồng.

## 15. Quy trình review một test có nguy cơ luôn Pass

Có thể dùng quy trình sau trong code review hoặc khi điều tra một test đáng ngờ.

### Bước 1: Viết lại claim

Nêu rõ test muốn chứng minh hành vi gì, trong điều kiện nào.

### Bước 2: Tìm observation

Xác định dữ liệu nào từ sản phẩm được quan sát và nguồn nào cung cấp nó.

### Bước 3: Tìm assertion

Xác định điều kiện nào có thể làm test fail. Nếu không có điều kiện phụ thuộc kết quả sản phẩm, test chưa có kết luận.

### Bước 4: Kiểm tra tính độc lập của oracle

Expected có được lấy từ yêu cầu hoặc mô hình độc lập không? Có dùng lại chính hàm đang kiểm thử để tính expected không?

### Bước 5: Thử tình huống sai

Đổi dữ liệu để tạo failure có chủ đích hoặc dùng mutation phù hợp. Test có fail như dự kiến không?

### Bước 6: Kiểm tra trạng thái sau thao tác

Assertion có kiểm tra side effect, persistence, event hoặc bất biến cần thiết không?

### Bước 7: Kiểm tra async và isolation

Test có chờ đúng điều kiện, có timeout, có dữ liệu riêng và có cleanup an toàn không?

### Bước 8: Ghi giới hạn

Nêu điều test chứng minh, điều chưa chứng minh và loại test bổ sung nếu cần.

## 16. Ví dụ tổng hợp: test đăng ký khóa học

Yêu cầu: học viên chỉ được đăng ký nếu tài khoản hoạt động, đủ tiên quyết và khóa học còn chỗ. Khi đăng ký thành công, hệ thống tạo một đăng ký xác nhận và giữ đúng một chỗ.

### 16.1. Test không có kết luận

~~~python
def test_register():
    service.register(student_id, course_id)
~~~

Không có assertion. Test không chứng minh điều kiện đầu vào, kết quả hoặc side effect.

### 16.2. Test có assertion yếu

~~~python
def test_register():
    result = service.register(student_id, course_id)
    assert result is not None
~~~

Kết quả có thể là một object sai trạng thái hoặc chứa dữ liệu sai nhưng test vẫn Pass.

### 16.3. Test có kết luận rõ

~~~python
def test_eligible_student_is_confirmed():
    student = given_active_student_with_prerequisites()
    course = given_course_with_one_available_seat()

    result = service.register(student.id, course.id)

    assert result.status == "CONFIRMED"
    assert result.student_id == student.id
    assert result.course_id == course.id
    assert repository.count_active(student.id, course.id) == 1
    assert course_repository.available_seats(course.id) == 0
~~~

Ví dụ trên minh họa các assertion về kết quả và trạng thái. Nếu repository trong test là fake, bằng chứng persistence database thật vẫn cần integration test riêng.

### 16.4. Test nhánh từ chối

~~~python
def test_course_without_seats_rejects_registration():
    student = given_eligible_student()
    course = given_course_with_zero_seats()

    result = service.register(student.id, course.id)

    assert result.status == "REJECTED"
    assert repository.count_active(student.id, course.id) == 0
    assert course_repository.available_seats(course.id) == 0
~~~

Test cần bảo đảm fixture thật sự có 0 chỗ trước khi gọi service. Nếu hệ thống dùng exception hoặc response lỗi, hãy kiểm tra đúng hợp đồng thay vì ép mọi cách triển khai vào cùng một kiểu kết quả.

### 16.5. Test mutation

Giả sử implementation bị sửa sai và bỏ kiểm tra sức chứa. Test nhánh từ chối phải fail. Nếu test vẫn Pass, cần xem lại assertion hoặc fake course repository có thực sự phản ánh số chỗ hay không.

## 17. Báo cáo kết quả và bằng chứng

Một báo cáo tốt giúp người đọc hiểu test đã kiểm tra gì và kết quả có ý nghĩa ra sao.

Thông tin nên có:

- Test ID và claim.
- Tiền điều kiện và dữ liệu.
- Hành động đã thực hiện.
- Nguồn observation.
- Assertion chính.
- Kết quả thực tế và mong đợi.
- Test level và dependency thật hoặc thay thế.
- Môi trường, build và cấu hình.
- Trạng thái Pass/Fail/Error/Skipped/Inconclusive.
- Bằng chứng bổ sung như response, log, trace hoặc bản ghi đã che dữ liệu nhạy cảm.
- Giới hạn và rủi ro tồn dư.

Không ghi test Pass nếu assertion chưa chạy, test bị skip hoặc observation không thu được. Nếu test bị timeout, báo rõ điều kiện chờ và giá trị cuối thay vì biến timeout thành thành công.

## 18. Những sai lầm thường gặp

- **Gọi hàm mà không assert:** test chỉ chứng minh lời gọi không làm tiến trình dừng.
- **Assert luôn đúng:** biểu thức không phụ thuộc kết quả thực tế.
- **Assert quá yếu:** chỉ kiểm tra non-null, truthy hoặc response có mặt.
- **Nuốt exception:** lỗi bất ngờ bị bỏ qua.
- **Expected không độc lập:** oracle dùng cùng logic sai với implementation.
- **Điều kiện không chạy:** assertion nằm trong nhánh không được kích hoạt.
- **Fixture sai:** dữ liệu ban đầu không thỏa tiền điều kiện mà tên test mô tả.
- **Không kiểm tra side effect:** response đúng nhưng dữ liệu hoặc event sai.
- **Quan sát sai nguồn:** UI được dùng làm bằng chứng cho persistence hoặc bảo mật.
- **Chờ không đúng cách:** sleep cố định, timeout bị bỏ qua hoặc đọc state quá sớm.
- **Assertion phủ định mơ hồ:** không xác định phạm vi và khoảng thời gian quan sát.
- **Mock quá mức:** test kiểm tra implementation detail thay vì hợp đồng.
- **Không thử negative control:** không biết test có fail khi hành vi sai hay không.
- **Báo cáo skip như pass:** số liệu chất lượng bị thổi phồng.

## 19. Checklist thiết kế assertion và observation

### Mục tiêu và oracle

- [ ] Test có claim rõ ràng và liên kết với yêu cầu hoặc rủi ro.
- [ ] Expected result có căn cứ độc lập.
- [ ] Tiền điều kiện và test data được xác minh trước khi Act.
- [ ] Assertion có thể phân biệt hành vi đúng với các sai lệch quan trọng.

### Observation và assertion

- [ ] Quan sát từ nguồn phù hợp với claim.
- [ ] Kiểm tra kết quả nghiệp vụ, không chỉ việc hàm được gọi.
- [ ] Kiểm tra side effect và bất biến cần thiết.
- [ ] Kiểm tra điều không được xảy ra khi có yêu cầu.
- [ ] Exception và lỗi được xác minh đúng loại, đúng hợp đồng.
- [ ] Assertion không luôn đúng, không phụ thuộc nhánh không chạy và không bị nuốt.

### Độ ổn định và bằng chứng

- [ ] Test bất đồng bộ chờ theo điều kiện và có timeout hữu hạn.
- [ ] Test được cô lập và cleanup không che giấu failure.
- [ ] Seed, dữ liệu và môi trường được lưu khi cần tái lập.
- [ ] Có negative control hoặc mutation review phù hợp với rủi ro.
- [ ] Pass, Fail, Error, Skipped và Inconclusive được phân biệt rõ.
- [ ] Giới hạn bằng chứng và rủi ro tồn dư được ghi nhận.

## Kết luận

Một test có giá trị phải tạo ra kết luận dựa trên claim rõ, oracle có căn cứ, observation phù hợp và assertion có khả năng phát hiện hành vi sai. Test không có assertion, assertion luôn đúng, assertion quá yếu, exception bị nuốt hoặc điều kiện kiểm tra không chạy có thể tạo ra kết quả Pass giả. Hãy kiểm tra kết quả nghiệp vụ, trạng thái, bất biến và side effect cần thiết; chờ đúng điều kiện với timeout; cô lập dữ liệu; và thử negative control hoặc mutation khi phù hợp. Báo cáo phải phân biệt Pass với Fail, Error, Skipped và Inconclusive, đồng thời nêu đúng giới hạn bằng chứng. Như vậy, kết quả xanh phản ánh hành vi đã được kiểm chứng thay vì chỉ phản ánh việc test đã chạy hết.
