# Tên phép kiểm thử thể hiện điều kiện và kết quả mong đợi

**Chương:** Cấu trúc phép kiểm thử  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao tên test là một phần của tài liệu kỹ thuật và bằng chứng kiểm thử.
2. Đặt tên thể hiện đối tượng hoặc hành vi, điều kiện quan trọng và kết quả mong đợi.
3. Phân biệt tên test, mã test case, tên suite và tên scenario.
4. Nhận diện tên mơ hồ, tên mô tả chi tiết triển khai và tên chứa quá nhiều điều kiện.
5. Chọn mức độ chi tiết phù hợp với unit test, API test, integration test và E2E test.
6. Đặt tên cho luồng thành công, ngoại lệ, giá trị biên, trạng thái và xử lý bất đồng bộ.
7. Dùng quy ước nhất quán cho parameterized test, data-driven test và property-based test.
8. Đánh giá tên test trong báo cáo CI, khi review code và khi điều tra defect.
9. Cải thiện tên test mà không làm thay đổi hành vi kiểm thử.

## 1. Vì sao tên phép kiểm thử quan trọng?

Hãy tưởng tượng báo cáo CI có ba dòng:

~~~text
test1 FAILED
testCheckout FAILED
shouldWork FAILED
~~~

Người đọc không biết test đang kiểm tra hành vi nào, điều kiện nào đã được chuẩn bị và kết quả nào bị sai. Họ phải mở code, tìm dữ liệu và lần theo từng bước mới hiểu được ý nghĩa của failure.

So sánh với các tên:

~~~text
Từ chối checkout khi sản phẩm không còn đủ tồn kho
Áp dụng mức giảm giá Gold khi đơn đạt giá trị tối thiểu
Không tạo session mới khi mật khẩu đăng nhập không hợp lệ
~~~

Tên rõ giúp người đọc hiểu mục đích ngay trong danh sách test. Khi một test thất bại, tên cũng gợi ý điều kiện cần tái hiện và kết quả cần kiểm tra.

**Tên phép kiểm thử (test name)** là nhãn ngắn mô tả hành vi hoặc quy tắc mà test xác minh. Một tên hữu ích thường cho biết:

- Đối tượng hoặc hành vi đang được kiểm tra.
- Điều kiện hoặc ngữ cảnh làm hành vi thay đổi.
- Kết quả mong đợi có thể quan sát.

Tên test không thay thế nội dung test case. Tiền điều kiện, dữ liệu, bước thực hiện, expected chi tiết và bằng chứng vẫn cần được ghi ở phần phù hợp. Tên chỉ tóm tắt ý định để con người nhanh chóng hiểu test đang bảo vệ quy tắc nào.

## 2. Cấu trúc tên: hành vi, điều kiện và kết quả

Một mẫu dễ áp dụng là:

**[Hành vi/đối tượng] + khi [điều kiện] + thì [kết quả mong đợi].**

Ví dụ:

- Tính phí giao hàng theo địa chỉ đích khi đơn thuộc khu vực ngoại thành.
- Từ chối đăng nhập khi mật khẩu không khớp.
- Giữ đơn ở trạng thái chờ khi gateway chưa xác nhận thanh toán.
- Không tạo refund lần hai khi callback hoàn tiền được gửi lặp.

Không phải tên nào cũng cần đủ ba cụm từ. Nếu hành vi đã rõ từ tên method hoặc suite, có thể rút gọn điều kiện hoặc kết quả. Điều quan trọng là người đọc vẫn nhận ra test xác minh điều gì.

### 2.1. Hành vi hoặc đối tượng

Hành vi là động từ nghiệp vụ hoặc kết quả quan sát được:

- Tạo đơn.
- Tính tổng tiền.
- Từ chối truy cập.
- Cập nhật trạng thái.
- Gửi thông báo.
- Giải phóng reservation.
- Tra cứu giao dịch.

Ưu tiên từ ngữ mô tả hành vi sản phẩm. Ví dụ “Từ chối hủy đơn đã giao” rõ hơn “Kiểm tra hàm validateCancel”.

### 2.2. Điều kiện

Điều kiện là yếu tố quan trọng làm thay đổi expected:

- Người dùng thuộc vai trò nào.
- Dữ liệu hợp lệ hay không hợp lệ.
- Đối tượng đang ở trạng thái nào.
- Dependency trả kết quả gì.
- Thời hạn đã hết hay chưa.
- Quyền hoặc quota có đủ hay không.

Không cần đưa mọi chi tiết fixture vào tên. Chỉ chọn điều kiện giúp phân biệt test này với các test khác trong cùng nhóm.

### 2.3. Kết quả mong đợi

Kết quả nên mô tả điều hệ thống phải làm hoặc không được làm:

- Trả mã lỗi INVALID_QUANTITY.
- Giữ trạng thái đơn là PENDING_PAYMENT.
- Không tạo session.
- Chỉ tạo một giao dịch.
- Hiển thị hướng dẫn thử lại sau.

Tránh các từ không thể kiểm chứng như “đúng”, “tốt”, “hợp lý”, “thành công” nếu không nói rõ thành công có nghĩa gì.

### 2.4. Mẫu ngắn cho từng loại hành vi

| Loại test | Mẫu tên |
|---|---|
| Luồng thành công | Cho phép [hành động] khi [điều kiện hợp lệ] |
| Ngoại lệ | Từ chối [hành động] khi [điều kiện không hợp lệ] |
| Giá trị biên | Chấp nhận [giá trị biên] tại [ranh giới] |
| Phân quyền | Từ chối [vai trò] truy cập [tài nguyên không thuộc quyền] |
| Trạng thái | Giữ [trạng thái] khi [sự kiện/điều kiện] |
| Bất đồng bộ | Cập nhật [trạng thái] sau khi [sự kiện] được xử lý |
| Retry | Không lặp [tác dụng phụ] khi [request/event] được gửi lại |
| Hiệu năng | Hoàn tất [tác vụ] trong [ngưỡng] với [quy mô] |

## 3. Tên test phải phản ánh ý định, không kể lại toàn bộ thao tác

Tên test không phải bản sao của từng bước thực hiện.

Tên quá dài:

> Đăng nhập vào ứng dụng bằng tài khoản có trạng thái ACTIVE, nhập email đúng, nhập mật khẩu đúng, bấm nút Login, chờ trang Dashboard tải và kiểm tra người dùng đã được chuyển đến Dashboard.

Tên gọn hơn:

> Đăng nhập thành công khi tài khoản hoạt động và thông tin xác thực hợp lệ.

Các bước chi tiết vẫn nằm trong test hoặc mô tả case. Tên chỉ cần giúp người đọc nhận ra mục tiêu.

### 3.1. Không bỏ điều kiện phân biệt

Hai test có cùng hành vi nhưng điều kiện khác nhau cần tên đủ khác để người đọc phân biệt.

| Tên chưa rõ khác biệt | Tên thể hiện điều kiện |
|---|---|
| Đăng nhập thành công | Đăng nhập thành công với tài khoản đang hoạt động |
| Đăng nhập thành công | Từ chối đăng nhập với tài khoản đã bị khóa |
| Tính phí giao hàng | Tính phí giao hàng miễn phí khi đơn đạt ngưỡng ưu đãi |
| Tính phí giao hàng | Áp dụng phí khu vực xa khi địa chỉ thuộc vùng phụ thu |

### 3.2. Không đưa dữ liệu không liên quan vào tên

Nếu email, ID hoặc tên fixture không ảnh hưởng ý nghĩa quy tắc, không cần đưa chúng vào tên test. Dữ liệu có thể thay đổi theo từng lần chạy; tên nên giữ ổn định.

Ví dụ:

- Tốt: Từ chối tạo đơn khi tài khoản bị khóa.
- Kém: Từ chối tạo đơn cho user-2026-12-14-001.

## 4. Phân biệt tên test, ID test và tên suite

Ba loại tên có mục đích khác nhau.

| Thành phần | Mục đích | Ví dụ |
|---|---|---|
| Test ID | Định danh ổn định để truy vết với test management hoặc requirement | ORD-CANCEL-04 |
| Test name | Mô tả hành vi, điều kiện và expected | Từ chối hủy đơn khi đơn đã giao |
| Suite/group | Gom các test cùng phạm vi hoặc hành trình | Order Cancellation |
| Scenario title | Mô tả một tình huống theo ngôn ngữ nghiệp vụ | Người mua không thể hủy đơn đã bàn giao cho vận chuyển |
| Test method/function | Tên định danh trong mã nguồn theo ngôn ngữ và framework | rejectsCancellationForShippedOrder |

Test ID nên ổn định khi có hệ thống truy vết. Test name có thể được cải thiện để rõ nghĩa hơn. Không nên dùng số thứ tự trong tên làm thông tin duy nhất, vì test_01, test_02 không cho biết mục tiêu.

## 5. Viết tên theo cấp độ kiểm thử

Mỗi cấp độ có phạm vi quan sát khác nhau. Tên cần thể hiện hành vi ở đúng cấp độ đó.

### 5.1. Unit test

Unit test thường kiểm tra một quy tắc nhỏ, hàm hoặc đối tượng:

- Tính tổng tiền khi giỏ có nhiều dòng hàng.
- Từ chối số lượng bằng không.
- Chuẩn hóa mã tiền tệ thành chữ hoa.
- Không cho chuyển trạng thái từ CANCELLED sang SHIPPED.

Tránh đặt tên theo private method hoặc tên biến nội bộ nếu mục tiêu là quy tắc nghiệp vụ.

### 5.2. Component test

Component test xác minh hành vi của một thành phần với các collaborator được kiểm soát:

- Order component phát OrderPaid khi payment được xác nhận.
- Checkout component không gọi gateway khi giỏ hàng không hợp lệ.
- Notification component chọn đúng template theo loại sự kiện.

### 5.3. API và integration test

Tên nên thể hiện contract hoặc tương tác qua ranh giới:

- Trả 422 và mã INVALID_QUANTITY khi request có số lượng bằng không.
- Không tạo payment record khi gateway từ chối giao dịch.
- Chỉ xử lý một lần khi nhận lại webhook có cùng event ID.
- Từ chối token có audience không khớp API.

### 5.4. System và E2E test

Tên tập trung vào hành trình người dùng và kết quả xuyên hệ thống:

- Hoàn tất checkout bằng phương thức thanh toán được hỗ trợ.
- Người mua tra cứu được trạng thái đơn sau khi thanh toán chờ xác nhận.
- Không tạo đơn trùng khi người dùng gửi lại yêu cầu sau timeout.
- Quản trị viên không thể xem dữ liệu thuộc tenant khác.

### 5.5. Acceptance test

Tên nên gần với ngôn ngữ của người dùng và tiêu chí chấp nhận:

- Người học nhận được xác nhận ghi danh sau khi thanh toán được duyệt.
- Người mua được thông báo khi sản phẩm không còn đủ số lượng.
- Chủ đơn có thể hủy đơn trong thời hạn chính sách cho phép.

## 6. Đặt tên cho luồng thành công và ngoại lệ

Tên phải làm rõ kết quả mong đợi, kể cả khi kết quả đó là từ chối.

### 6.1. Luồng thành công

Ví dụ:

- Tạo tài khoản khi email chưa được sử dụng.
- Cho phép đăng ký khóa học khi còn chỗ.
- Áp dụng mã giảm giá khi mã còn hiệu lực và đơn đạt giá trị tối thiểu.

### 6.2. Luồng từ chối dự kiến

Ví dụ:

- Từ chối đăng ký khi khóa học đã đủ chỗ.
- Từ chối đăng nhập khi mật khẩu không hợp lệ.
- Không cho hủy đơn khi đơn đã được bàn giao cho vận chuyển.

Đừng đặt tên như loginFails nếu test đang xác minh hành vi bảo mật cụ thể. “Không tạo session khi mật khẩu sai” cho biết expected quan trọng hơn.

### 6.3. Ngoại lệ kỹ thuật

Ví dụ:

- Giữ đơn ở trạng thái chờ khi payment gateway timeout.
- Trả lỗi phụ thuộc có thể thử lại khi dịch vụ định danh không sẵn sàng.
- Không phát event OrderPaid khi transaction chưa được xác nhận.

Tên nên thể hiện hệ thống cần làm gì khi gặp ngoại lệ, không chỉ ghi “xử lý lỗi”.

### 6.4. Kết quả âm cần nêu rõ đối tượng

“Không thay đổi dữ liệu” có thể quá rộng. Nếu mục tiêu là không tạo giao dịch, hãy ghi:

- Không tạo payment transaction khi request thiếu currency.
- Không phát OrderCancelled khi yêu cầu hủy bị từ chối.
- Không tạo session mới khi token hết hạn.

## 7. Đặt tên cho giá trị biên, trạng thái và thời gian

Những test này thường khác nhau chỉ ở một giá trị hoặc thời điểm. Tên phải cho thấy ranh giới nào đang được kiểm tra.

### 7.1. Giá trị biên

Ví dụ giới hạn số lượng từ 1 đến 100:

- Chấp nhận số lượng tối thiểu là 1.
- Chấp nhận số lượng tối đa là 100.
- Từ chối số lượng thấp hơn giới hạn tối thiểu.
- Từ chối số lượng vượt giới hạn tối đa.

Không nên đặt tên chung testBoundary1, vì không biết biên nào hoặc phía nào của biên.

### 7.2. Thời hạn

Ví dụ token hết hạn lúc 10:00:

- Chấp nhận token ngay trước thời điểm hết hạn.
- Xử lý token tại đúng thời điểm hết hạn theo chính sách.
- Từ chối token sau thời điểm hết hạn.

Nếu hệ thống có quy tắc về độ lệch đồng hồ hoặc grace period, tên nên phản ánh điều kiện đó.

### 7.3. Trạng thái

Ví dụ với đơn hàng:

- Cho phép hủy đơn ở trạng thái CONFIRMED khi còn trong thời hạn.
- Từ chối hủy đơn ở trạng thái SHIPPED.
- Không chuyển đơn CANCELLED trở lại PAID khi nhận callback cũ.

### 7.4. Bất đồng bộ

Tên nên chỉ ra sự kiện và trạng thái cuối:

- Chuyển ghi danh sang CONFIRMED sau khi callback thanh toán hợp lệ được xử lý.
- Giữ trạng thái PENDING khi callback chưa đến.
- Không gửi thông báo lần hai khi event được giao lặp.

Tránh tên waitForEvent vì nó mô tả kỹ thuật chờ thay vì hành vi nghiệp vụ.

## 8. Tên cho parameterized và data-driven test

Một test có thể chạy nhiều lần với bộ dữ liệu khác nhau. Tên hiển thị cần giúp nhận ra giá trị hoặc phân vùng đang được kiểm tra.

### 8.1. Mẫu tên có tham số

~~~text
<hành vi> khi <điều kiện> = <giá trị>
~~~

Ví dụ:

~~~text
Từ chối số lượng khi quantity = 0
Từ chối số lượng khi quantity = -1
Chấp nhận số lượng khi quantity = 1
Chấp nhận số lượng khi quantity = 100
Từ chối số lượng khi quantity = 101
~~~

Nếu framework hỗ trợ tên động, có thể dùng template:

~~~typescript
it.each([
  [0, false],
  [-1, false],
  [1, true],
  [100, true],
  [101, false]
])("xử lý số lượng %i theo miền hợp lệ", (quantity, expected) => {
  expect(isQuantityValid(quantity)).toBe(expected);
});
~~~

Tên động nên đưa giá trị hoặc nhãn scenario vào báo cáo. Nếu chỉ hiển thị cùng một tên cho mọi dòng dữ liệu, một trường hợp thất bại sẽ khó nhận biết.

### 8.2. Đặt tên theo phân vùng

Khi có nhiều giá trị trong cùng phân vùng, không nhất thiết đưa tất cả vào tên. Có thể đặt tên:

- Chấp nhận số lượng trong miền hợp lệ.
- Từ chối số lượng thấp hơn miền hợp lệ.
- Từ chối số lượng cao hơn miền hợp lệ.

Báo cáo cần hiển thị input cụ thể khi test thất bại.

### 8.3. Property-based test

Property-based test sinh nhiều đầu vào. Tên nên mô tả thuộc tính được kiểm tra, không phải số lần sinh:

- Tổng tiền không âm với mọi giỏ hàng hợp lệ.
- Chuẩn hóa email giữ nguyên phần định danh theo quy tắc.
- Gửi lặp cùng idempotency key không tạo giao dịch mới.

Seed, input đã shrink và số lần sinh nên nằm trong thông tin báo cáo hoặc artifact, không nhồi vào tên test cố định.

## 9. Tên trong BDD và Given–When–Then

Với BDD, tên scenario thường mô tả tình huống bằng ngôn ngữ nghiệp vụ. Given–When–Then giúp tách điều kiện, hành động và kết quả.

Ví dụ:

~~~gherkin
Feature: Hủy đơn hàng

  Scenario: Từ chối hủy đơn đã được bàn giao cho vận chuyển
    Given đơn hàng đang ở trạng thái SHIPPED
      And người yêu cầu là chủ đơn
    When người mua gửi yêu cầu hủy đơn
    Then hệ thống từ chối yêu cầu hủy
      And trạng thái đơn vẫn là SHIPPED
      And không tạo yêu cầu hoàn tiền
~~~

Tên scenario là phần tóm tắt. Các bước Given, When và Then cung cấp điều kiện, hành động và expected chi tiết.

### 9.1. Một scenario nên có một mục tiêu chính

Tránh tên scenario liệt kê nhiều hành vi độc lập:

> Người dùng đăng nhập, đổi mật khẩu, cập nhật địa chỉ, đặt hàng, thanh toán và hủy đơn thành công.

Nếu một bước thất bại, khó xác định mục tiêu nào không đạt. Hãy tách thành các scenario riêng, trừ khi toàn bộ chuỗi đó là hành trình tích hợp được chủ ý kiểm tra.

### 9.2. Tên scenario không thay thế bước Then

Tên “Từ chối hủy đơn đã giao” chưa nói rõ đơn phải giữ trạng thái nào hoặc refund có được tạo không. Các expected quan trọng cần nằm trong Then.

## 10. Quy ước đặt tên theo ngôn ngữ và framework

Tên hiển thị cho người đọc và định danh trong code có thể theo quy ước khác nhau.

### 10.1. Tên hiển thị

Có thể dùng tiếng Việt hoặc tiếng Anh tùy ngôn ngữ dự án. Với tài liệu học tập tiếng Việt, ví dụ nên dùng tiếng Việt để người học tập trung vào ý nghĩa. Trong repository thực tế, cần theo quy ước đã thống nhất của nhóm.

Điều quan trọng:

- Dùng một ngôn ngữ nhất quán trong cùng suite.
- Giữ thuật ngữ nghiệp vụ chuẩn.
- Không trộn tiếng Việt và tiếng Anh tùy tiện trong cùng tên.
- Dùng từ có nghĩa ổn định, tránh viết tắt khó hiểu.

### 10.2. Tên method trong code

Một số quy ước phổ biến:

| Ngôn ngữ/framework | Kiểu tên thường gặp | Ví dụ |
|---|---|---|
| Java/JUnit | camelCase | rejectsCancellationForShippedOrder |
| JavaScript/Jest | camelCase hoặc chuỗi mô tả | rejectsCancellationForShippedOrder |
| Python/pytest | snake_case | test_rejects_cancellation_for_shipped_order |
| C# / xUnit | PascalCase hoặc tên mô tả | RejectsCancellationForShippedOrder |
| BDD | Câu mô tả tự nhiên | Từ chối hủy đơn đã giao |

Đây là ví dụ quy ước, không phải yêu cầu bắt buộc cho mọi repository. Hãy ưu tiên convention của ngôn ngữ và dự án.

### 10.3. Không lặp từ “test” không cần thiết

Trong file hoặc suite đã rõ mọi hàm đều là test, tên testUserCanLogin có thể dư từ test. Có thể dùng userCanLoginWithValidCredentials. Tuy nhiên, nếu framework yêu cầu prefix test_, hãy tuân thủ quy ước kỹ thuật.

### 10.4. Dùng thuật ngữ nghiệp vụ nhất quán

Nếu sản phẩm dùng trạng thái PENDING_PAYMENT, tên test không nên lúc gọi là “chờ thanh toán”, lúc gọi là “chưa trả tiền”, lúc gọi là “đang xử lý” nếu ba khái niệm có ý nghĩa khác nhau. Chọn thuật ngữ chuẩn và dùng nhất quán.

## 11. Tên test trong báo cáo CI và khi điều tra defect

Tên test thường là phần đầu tiên người đọc thấy trong báo cáo. Nó cần hữu ích cả khi người đọc không mở source code.

### 11.1. Một tên tốt giúp trả lời nhanh

- Hành vi nào được kiểm tra?
- Điều kiện nào làm test thất bại?
- Expected nào có thể đã không đạt?
- Nhóm nghiệp vụ nào cần xem xét?
- Có cần xem dữ liệu, dependency hay môi trường nào?

Ví dụ:

~~~text
FAIL: Không tạo payment transaction khi tài khoản bị khóa
Expected: Không có payment record
Actual: Payment record được tạo trước khi authorization hoàn tất
~~~

Tên test định hướng điều tra; expected và actual cung cấp bằng chứng cụ thể.

### 11.2. Tên test không nên mang kết luận defect

Tránh đặt tên như:

- Bug123Fixed.
- PaymentServiceIsBroken.
- ShouldNeverFailAgain.

Tên test nên mô tả quy tắc được bảo vệ. Lịch sử defect và liên kết ticket có thể được ghi ở metadata hoặc test management.

### 11.3. Tránh phụ thuộc tên vào phiên bản tạm thời

Không nên đặt tên worksOnVersion2 nếu mục tiêu thực là một quy tắc nghiệp vụ dài hạn. Phiên bản, build và môi trường nên nằm trong báo cáo chạy. Nếu test thực sự kiểm tra tương thích phiên bản, hãy nêu rõ phiên bản trong tên hoặc scenario.

## 12. Các lỗi thường gặp khi đặt tên

| Tên chưa tốt | Vấn đề | Tên gợi ý |
|---|---|---|
| test1 | Không có ý nghĩa | Từ chối tạo đơn khi giỏ hàng rỗng |
| testLogin | Không rõ điều kiện hoặc kết quả | Không tạo session khi mật khẩu sai |
| shouldWork | Không thể biết “work” là gì | Cho phép đăng nhập khi tài khoản hoạt động |
| testError | Không chỉ ra lỗi nào | Trả INVALID_QUANTITY khi quantity bằng 0 |
| testDatabaseCall | Tập trung vào chi tiết triển khai | Lưu đơn ở trạng thái PENDING_PAYMENT khi chờ xác nhận |
| testButton | Chỉ mô tả thành phần UI | Vô hiệu hóa nút thanh toán khi giỏ không hợp lệ |
| testAllCheckoutCases | Bao gồm quá nhiều mục tiêu | Tách test theo từng nhánh checkout |
| testTimeout | Không rõ timeout ở đâu và expected gì | Giữ đơn ở trạng thái chờ khi gateway timeout |
| testBoundary1 | Không rõ biên nào | Chấp nhận số lượng tại giới hạn tối đa |
| testUser123 | Tên phụ thuộc fixture | Từ chối xem đơn khi người dùng không phải chủ đơn |
| testRetry | Không rõ retry có kết quả gì | Không tạo charge trùng khi retry cùng idempotency key |
| testShouldReturnTrue | Tên gắn với kiểu assertion | Cho phép hủy đơn khi còn trong thời hạn |

### 12.1. Tên quá dài

Tên dài có thể chứa toàn bộ bước và dữ liệu, khiến báo cáo khó đọc. Chuyển chi tiết sang phần mô tả hoặc dữ liệu test.

### 12.2. Tên quá ngắn

Tên như cancel, invalid, success thiếu điều kiện và expected. Bổ sung hành vi và kết quả phân biệt.

### 12.3. Tên nói expected nhưng code kiểm tra điều khác

Tên “Không tạo session khi mật khẩu sai” nhưng code chỉ assertion status 401. Nếu ứng dụng vẫn tạo session, test không phát hiện được. Tên và assertion phải khớp mục tiêu.

### 12.4. Tên không còn đúng sau khi test thay đổi

Khi sửa test, hãy xem lại tên. Nếu test từ “từ chối mã hết hạn” chuyển sang kiểm tra cả mã hết quota, tên cũ có thể không còn phản ánh nội dung.

## 13. Quy trình đặt và review tên test

Có thể dùng quy trình ngắn sau:

1. Xác định requirement hoặc quy tắc cần bảo vệ.
2. Chọn hành vi quan sát được.
3. Xác định điều kiện phân biệt của test.
4. Viết kết quả mong đợi bằng động từ rõ.
5. Kiểm tra tên có thể hiểu khi đứng riêng trong báo cáo CI không.
6. So sánh với tên các test cùng suite để tránh trùng hoặc mơ hồ.
7. Đối chiếu tên với assertion thực tế.
8. Cập nhật tên khi mục tiêu test thay đổi.

### 13.1. Câu hỏi review

- Người đọc có biết test đang bảo vệ quy tắc nào không?
- Có điều kiện nào làm test này khác test bên cạnh không?
- Kết quả mong đợi có thể quan sát và kiểm chứng không?
- Tên có chứa chi tiết fixture không cần thiết không?
- Tên có mô tả implementation thay vì hành vi không?
- Nếu test thất bại, tên có giúp định hướng điều tra không?

### 13.2. Dùng tên để kiểm tra độ rõ của requirement

Nếu không thể đặt tên test mà không dùng từ “đúng”, “tốt”, “bình thường” hoặc “như mong đợi”, có thể requirement chưa đủ cụ thể. Hãy làm rõ điều kiện và expected trước khi hoàn thiện test.

Ví dụ, yêu cầu “hệ thống xử lý nhanh” chưa tạo được tên test rõ. Cần xác định thao tác, tải, percentile và ngưỡng thời gian:

> Hoàn tất truy vấn danh sách đơn trong p95 không quá 800 ms với 500 request đồng thời.

Con số chỉ là ví dụ; ngưỡng thực tế phải được xác nhận theo SLO hoặc yêu cầu.

## 14. Ví dụ thực hành: đặt tên cho một bộ kiểm thử checkout

Giả sử bộ test checkout có các quy tắc:

- Giỏ hàng hợp lệ và còn hàng có thể tạo đơn.
- Mã giảm giá chỉ áp dụng khi còn hiệu lực và đủ giá trị tối thiểu.
- Người không có quyền không thể đặt hàng thay tài khoản khác.
- Gateway từ chối thì đơn không được chuyển PAID.
- Timeout không được tạo charge trùng khi retry.

### 14.1. Bộ tên gợi ý

| ID | Tên phép kiểm thử | Nhóm |
|---|---|---|
| CHK-01 | Tạo đơn khi giỏ hợp lệ và sản phẩm còn đủ hàng | Normal |
| CHK-02 | Áp dụng mã giảm giá khi mã còn hiệu lực và đơn đạt giá trị tối thiểu | Alternate |
| CHK-03 | Từ chối mã giảm giá khi đơn thấp hơn giá trị tối thiểu | Exception |
| CHK-04 | Từ chối checkout khi sản phẩm không còn đủ tồn kho | Exception |
| CHK-05 | Từ chối đặt hàng khi người dùng không có quyền trên tài khoản | Authorization |
| CHK-06 | Giữ đơn ở trạng thái chờ khi gateway trả PENDING | Async |
| CHK-07 | Không chuyển đơn sang PAID khi gateway từ chối thanh toán | Exception |
| CHK-08 | Không tạo charge trùng khi retry cùng idempotency key | Recovery |
| CHK-09 | Không phát OrderPaid khi callback có chữ ký không hợp lệ | Security |
| CHK-10 | Cập nhật đơn sang PAID sau khi callback hợp lệ được xử lý | Async |

### 14.2. Kiểm tra tên với expected

Với CHK-08, tên nói rõ:

- Hành vi: không tạo charge trùng.
- Điều kiện: retry cùng idempotency key.
- Expected: chỉ một charge được tạo.

Assertion cần xác minh số giao dịch thực tế, trạng thái đơn và kết quả của lần retry. Nếu test chỉ kiểm tra response HTTP 200, tên và nội dung test không khớp.

### 14.3. Tách test khi có nhiều expected độc lập

Nếu một test có tên “Tạo đơn, áp mã, thanh toán và gửi email đúng” nhưng có bốn assertion độc lập, failure có thể khó chẩn đoán. Có thể giữ một E2E smoke kiểm tra hành trình tổng thể, đồng thời có test riêng cho phép tính giảm giá, payment mapping và notification contract.

## 15. Checklist chất lượng tên test

### Trước khi hoàn tất tên

- [ ] Tên nêu hành vi hoặc đối tượng được kiểm tra.
- [ ] Điều kiện quan trọng được thể hiện.
- [ ] Kết quả mong đợi đủ cụ thể.
- [ ] Tên phù hợp với cấp độ test.
- [ ] Không phụ thuộc ID fixture hoặc dữ liệu ngẫu nhiên.
- [ ] Không kể lại toàn bộ bước thao tác.
- [ ] Không dùng từ mơ hồ như “work”, “good”, “correct” mà thiếu tiêu chí.
- [ ] Không chứa nhiều mục tiêu độc lập.
- [ ] Dùng thuật ngữ và ngôn ngữ nhất quán.
- [ ] Tên khớp với assertion thực tế.

### Khi review suite

- [ ] Các test cùng nhóm có convention nhất quán.
- [ ] Không có tên trùng nhưng kiểm tra hành vi khác.
- [ ] Không có test tên chung chung khó đọc trong CI.
- [ ] Test parameterized hiển thị giá trị hoặc nhãn scenario.
- [ ] Tên không bị lỗi thời sau khi thay đổi test.
- [ ] Test ID và liên kết requirement được quản lý riêng khi cần.

## 16. Bài tập vận dụng

### Bài tập 1 — Cải thiện tên mơ hồ

Hãy viết lại các tên sau để thể hiện điều kiện và expected:

1. testPayment
2. testError
3. shouldWork
4. testBoundary
5. testRetry

**Gợi ý đáp án:**

1. Chuyển đơn sang PAID khi gateway xác nhận APPROVED.
2. Trả INVALID_QUANTITY khi số lượng bằng 0.
3. Cho phép tạo đơn khi giỏ hợp lệ và còn đủ tồn kho.
4. Từ chối số lượng vượt giới hạn tối đa.
5. Không tạo charge trùng khi retry cùng idempotency key.

Có thể có nhiều đáp án đúng nếu tên phản ánh đúng requirement và assertion.

### Bài tập 2 — Tên có khớp assertion không?

**Tình huống:** Tên test là “Không tạo session khi mật khẩu sai”. Code chỉ kiểm tra API trả 401.

Tên và assertion đã đủ khớp chưa? Cần bổ sung gì?

**Gợi ý đáp án:**

Chưa đủ. Cần kiểm tra không có session/access token mới và không thay đổi trạng thái xác thực. Nếu có audit hoặc rate limit trong phạm vi yêu cầu, kiểm tra thêm các hậu điều kiện đó. Status 401 một mình chưa chứng minh không tạo session.

### Bài tập 3 — Đặt tên cho test bất đồng bộ

**Tình huống:** Payment gateway trả PENDING; callback hợp lệ đến sau; đơn chỉ chuyển PAID sau khi callback được xử lý.

Hãy đặt tên cho ba test: trạng thái chờ, callback hợp lệ và callback lặp.

**Gợi ý đáp án:**

- Giữ đơn ở trạng thái PENDING_PAYMENT khi gateway trả PENDING.
- Chuyển đơn sang PAID sau khi callback thanh toán hợp lệ được xử lý.
- Không xử lý thanh toán lần hai khi callback có cùng event ID được gửi lặp.

### Bài tập 4 — Tách test có quá nhiều mục tiêu

**Tên hiện tại:** “Người dùng đăng nhập, cập nhật hồ sơ, tạo đơn, thanh toán và nhận email thành công”.

Hãy đề xuất cách tách.

**Gợi ý đáp án:**

- Đăng nhập thành công khi tài khoản hoạt động và thông tin xác thực hợp lệ.
- Cập nhật địa chỉ khi dữ liệu hồ sơ hợp lệ.
- Tạo đơn khi giỏ hàng hợp lệ và sản phẩm còn đủ hàng.
- Chuyển đơn sang PAID khi gateway xác nhận APPROVED.
- Gửi email xác nhận sau khi đơn được tạo thành công.

Nếu cần kiểm tra toàn bộ hành trình như một E2E scenario, giữ một test riêng với tên thể hiện mục tiêu tổng thể và vẫn có test chi tiết ở các cấp thấp hơn.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Một tên test tốt thường cho biết những gì?  
**Đáp án:** Hành vi hoặc đối tượng, điều kiện quan trọng và kết quả mong đợi.

**Câu 2.** Vì sao testError là tên yếu?  
**Đáp án:** Không nói lỗi nào, điều kiện nào kích hoạt và hệ thống phải phản ứng ra sao.

**Câu 3.** Tên test có thay thế tiền điều kiện và expected chi tiết không?  
**Đáp án:** Không. Tên chỉ tóm tắt ý định; test case vẫn cần dữ liệu, bước, expected và bằng chứng.

**Câu 4.** Vì sao không nên đưa ID fixture ngẫu nhiên vào tên cố định?  
**Đáp án:** ID có thể thay đổi mỗi lần chạy và không giúp hiểu quy tắc đang kiểm tra.

**Câu 5.** Tên “Từ chối đăng nhập khi mật khẩu sai” đã đủ cho mọi assertion chưa?  
**Đáp án:** Chưa chắc. Cần xác định thêm status/error code, không tạo session, thông báo và các hậu điều kiện theo yêu cầu.

**Câu 6.** Parameterized test cần thể hiện gì trong báo cáo?  
**Đáp án:** Tên hoặc nhãn scenario cần phân biệt giá trị/phân vùng; báo cáo phải hiển thị input cụ thể khi thất bại.

**Câu 7.** Khi nào cần đổi tên test?  
**Đáp án:** Khi mục tiêu, điều kiện hoặc expected thay đổi khiến tên hiện tại không còn phản ánh chính xác nội dung test.

## Ghi nhớ

Tên phép kiểm thử là bản tóm tắt ý định của test. Một tên hữu ích cho biết **hành vi nào được kiểm tra, trong điều kiện nào và kết quả nào được mong đợi**. Tên phải ngắn đủ để đọc trong báo cáo, nhưng cụ thể đủ để phân biệt với test bên cạnh.

Hãy đặt tên theo quy tắc nghiệp vụ và hành vi quan sát được, không chỉ theo method, button, fixture hoặc chi tiết triển khai. Với luồng ngoại lệ, nêu rõ điều bị từ chối hoặc tác dụng phụ không được xảy ra. Với test dữ liệu, trạng thái và bất đồng bộ, thể hiện giá trị hoặc điều kiện phân biệt. Cuối cùng, đối chiếu tên với assertion thực tế: tên nói điều gì thì test phải có bằng chứng kiểm tra điều đó. Tên rõ giúp review, đọc CI, điều tra lỗi và bảo trì bộ kiểm thử dễ dàng hơn.
