# Thiết kế quan sát trạng thái so với xác minh tương tác

Trong **VALIDATION_TESTING_TEST_DESIGN**, một test case cần chứng minh hệ thống thực hiện đúng hành vi theo yêu cầu. Khi kiểm thử một thành phần có cộng tác với dịch vụ, repository, hàng đợi hoặc cổng tích hợp, người thiết kế cần chọn cách quan sát phù hợp. Có thể kiểm tra trạng thái hoặc kết quả sau khi hành động xảy ra; cũng có thể kiểm tra thành phần đã gọi cộng tác viên đúng cách.

**Quan sát trạng thái (state verification)** xác minh kết quả có thể quan sát sau thao tác, chẳng hạn giá trị trả về, bản ghi được lưu, trạng thái đơn hàng hoặc số dư. **Xác minh tương tác (interaction verification)** xác minh một lời gọi tới cộng tác viên, chẳng hạn gửi thông điệp đúng nội dung, gọi cổng thanh toán với số tiền chính xác hoặc không gọi dịch vụ khi điều kiện chưa thỏa.

Hai cách kiểm tra trả lời hai câu hỏi khác nhau. Một thao tác có thể tạo ra trạng thái cuối đúng nhưng gọi dịch vụ ngoài sai số lần; ngược lại, một cộng tác viên có thể được gọi đúng tham số nhưng kết quả nghiệp vụ cuối vẫn sai. Thiết kế tốt xác định điều gì là hợp đồng cần bảo vệ và đặt assertion tại ranh giới có ý nghĩa.

Sau bài học, người học có thể:

- Phân biệt quan sát trạng thái với xác minh tương tác.
- Xác định hành vi cần kiểm tra ở ranh giới giữa thành phần và cộng tác viên.
- Chọn state assertion, interaction assertion hoặc kết hợp cả hai.
- Dùng stub, mock, spy và fake đúng mục đích.
- Xác định khi nào cần kiểm tra số lần gọi, tham số, thứ tự hoặc việc không gọi.
- Tránh test phụ thuộc vào chi tiết triển khai nội bộ.
- Thiết kế test cho side effect, xử lý bất đồng bộ và lỗi tích hợp.
- Kết hợp unit test với integration hoặc contract test để kiểm tra độ trung thực của test double.

## 1. Hai cách đặt câu hỏi khi kiểm thử

Khi một hành động được thực hiện, người kiểm thử có thể hỏi:

- **Kết quả nào đã xảy ra?** Đây là trọng tâm của state verification.
- **Thành phần đã cộng tác với bên ngoài như thế nào?** Đây là trọng tâm của interaction verification.

Ví dụ, khi xác nhận đơn hàng:

- Quan sát trạng thái: đơn chuyển sang CONFIRMED, tổng tiền được lưu đúng và tồn kho được giữ theo quy tắc.
- Xác minh tương tác: cổng thanh toán nhận đúng số tiền, kho nhận đúng yêu cầu giữ hàng và thông báo xác nhận được gửi tới đúng địa chỉ.

Nếu chỉ kiểm tra trạng thái CONFIRMED, test có thể bỏ sót việc hệ thống gửi yêu cầu thanh toán hai lần. Nếu chỉ kiểm tra cổng thanh toán được gọi, test có thể bỏ sót việc đơn không được lưu hoặc lưu sai trạng thái.

### State verification

State verification kiểm tra trạng thái quan sát được sau khi thực thi hành động:

- Giá trị trả về.
- Bản ghi hoặc dữ liệu đã lưu.
- Trạng thái của đối tượng.
- Số dư, tổng tiền hoặc số lượng.
- Nội dung được phát ra hoặc hiển thị nếu đó là kết quả đầu ra của thành phần.

Ví dụ:

~~~text
act: orderService.confirm(orderId)

assert:
    order.status == CONFIRMED
    order.confirmedAt is present
    order.total == expectedTotal
~~~

### Interaction verification

Interaction verification kiểm tra cách thành phần gọi một cộng tác viên:

- Có gọi hay không.
- Gọi đúng phương thức hoặc cổng nào.
- Tham số có đúng không.
- Gọi bao nhiêu lần.
- Thứ tự gọi có đúng khi thứ tự là một phần của hợp đồng.
- Có tránh gọi khi điều kiện không thỏa không.

Ví dụ:

~~~text
act: orderService.confirm(orderId)

verify:
    paymentGateway.capture(orderId, expectedAmount)
    called exactly once
~~~

Ở đây, test đang xác minh một tương tác tại ranh giới với cổng thanh toán. Nó không tự chứng minh giao dịch thực sự đã được nhà cung cấp thu tiền; điều đó cần test tích hợp hoặc bằng chứng khác.

## 2. Trạng thái và tương tác là hai loại bằng chứng khác nhau

State verification thường quan tâm hậu điều kiện. Interaction verification quan tâm hợp đồng cộng tác. Một loại không tự động thay thế loại còn lại.

| Khía cạnh | State verification | Interaction verification |
|---|---|---|
| Câu hỏi | Kết quả cuối có đúng không? | Cộng tác viên có được gọi đúng cách không? |
| Bằng chứng | Giá trị, bản ghi, trạng thái, đầu ra | Lời gọi, tham số, số lần, thứ tự |
| Assertion điển hình | status bằng CONFIRMED | capture được gọi một lần với amount đúng |
| Công cụ thường dùng | Assert trên object, repository hoặc response | Mock/spy và verify |
| Rủi ro khi dùng quá mức | Có thể bỏ sót side effect bắt buộc | Test dễ phụ thuộc cấu trúc triển khai |
| Phù hợp | Kết quả nghiệp vụ có thể quan sát | Hợp đồng cộng tác hoặc tác động ngoài cần kiểm soát |

### Trạng thái đúng nhưng tương tác sai

Ví dụ, một đơn có trạng thái CONFIRMED nhưng dịch vụ gửi hai lệnh capture. Nếu test chỉ kiểm tra trạng thái, lỗi thu tiền lặp có thể không bị phát hiện.

### Tương tác đúng nhưng trạng thái sai

Ví dụ, cổng thanh toán được gọi đúng một lần với số tiền đúng nhưng repository không lưu được trạng thái CONFIRMED. Nếu test chỉ verify lời gọi, nó vẫn pass dù kết quả nghiệp vụ không hoàn tất.

### Khi cần cả hai

Với thao tác có hậu quả tài chính hoặc dữ liệu quan trọng, thường cần kiểm tra cả:

- Hành vi cộng tác tại ranh giới.
- Kết quả và bất biến sau thao tác.

Không cần kiểm tra mọi lời gọi nội bộ. Chỉ xác minh tương tác có ý nghĩa với hợp đồng hoặc rủi ro.

## 3. Xác định ranh giới cần quan sát

Ranh giới (boundary) là nơi thành phần đang kiểm thử trao đổi dữ liệu hoặc quyền kiểm soát với một thành phần khác. Ví dụ:

- Service gọi repository.
- Ứng dụng gọi payment gateway.
- Consumer xử lý message từ queue.
- Bộ xử lý gọi dịch vụ gửi email.
- API gọi identity provider.
- Thành phần chuyển dữ liệu sang adapter hoặc client bên ngoài.

### Bắt đầu từ hành vi nghiệp vụ

Trước khi viết verify, hãy xác định:

1. Thành phần đang kiểm thử chịu trách nhiệm gì?
2. Thành phần nào nằm ngoài trách nhiệm đó?
3. Tương tác nào là bắt buộc theo hợp đồng?
4. Kết quả nào phải quan sát sau hành động?
5. Tác động nào không được xảy ra nếu điều kiện thất bại?

Ví dụ, OrderService chịu trách nhiệm kiểm tra điều kiện xác nhận và điều phối các bước. PaymentGateway chịu trách nhiệm giao tiếp với nhà cung cấp thanh toán. Test OrderService có thể xác minh gateway được gọi đúng theo hợp đồng, đồng thời kiểm tra trạng thái đơn được cập nhật theo kết quả gateway giả lập.

### Không nhầm ranh giới nghiệp vụ với chi tiết nội bộ

Gọi một private helper, gọi một method nội bộ hoặc kiểm tra thứ tự của các hàm nhỏ không nhất thiết là hợp đồng. Nếu refactor cấu trúc mà hành vi bên ngoài không đổi, test vẫn nên pass.

Hãy ưu tiên ranh giới có ý nghĩa:

- Cổng thanh toán.
- Repository hoặc transaction boundary khi cần xác minh lưu trữ.
- Publisher/consumer message.
- Dịch vụ xác thực hoặc phân quyền.
- Adapter với hệ thống bên ngoài.

### Ranh giới có thể có nhiều lớp

Một API tạo đơn có thể đi qua controller, application service, domain service, repository và message publisher. Unit test thường cô lập một lớp; integration test kiểm tra một nhóm thành phần thật. Chọn lớp theo câu hỏi cần trả lời, không cố kiểm tra mọi thứ trong một test.

## 4. Test double và vai trò của chúng

Test double là đối tượng thay thế một cộng tác viên thật trong test. Mỗi loại phục vụ một mục đích khác nhau.

| Loại | Vai trò chính | Ví dụ |
|---|---|---|
| Dummy | Được truyền vào nhưng không được dùng | Một tham số bắt buộc trong constructor |
| Stub | Trả về dữ liệu đã cấu hình | Gateway trả về CAPTURED |
| Fake | Triển khai đơn giản nhưng có hành vi thực | Repository lưu dữ liệu trong bộ nhớ |
| Spy | Ghi nhận lời gọi để kiểm tra sau | Publisher ghi lại các message đã gửi |
| Mock | Được cấu hình kỳ vọng tương tác và xác minh | Gateway phải nhận capture đúng tham số |

Một thư viện có thể dùng từ “mock” cho nhiều loại test double. Quan trọng là phân biệt vai trò trong thiết kế test.

### Stub

Stub cung cấp phản hồi định trước để kiểm soát đường đi:

~~~text
paymentGateway.capture(...)
    returns CAPTURED
~~~

Test có thể dùng stub để kiểm tra OrderService xử lý kết quả thành công. Stub không nhất thiết xác minh lời gọi có đúng số lần hay không.

### Mock

Mock cho phép khai báo kỳ vọng:

~~~text
expect paymentGateway.capture(
    orderId = "ORD-100",
    amount = 195000
).once()
~~~

Khi kỳ vọng không được thỏa, test thất bại. Mock phù hợp khi chính lời gọi là điều cần kiểm tra.

### Spy

Spy ghi lại lời gọi nhưng vẫn có thể ủy quyền cho hành vi thật hoặc hành vi cấu hình:

~~~text
publisherSpy.publish(message)

assert publisherSpy.messages.count == 1
~~~

Spy hữu ích khi muốn kiểm tra thông điệp được phát ra mà không cần ép mọi tương tác thành kỳ vọng chặt chẽ.

### Fake

Fake có hành vi đơn giản nhưng thực sự hoạt động, ví dụ repository trong bộ nhớ. Fake giúp test đọc và ghi dữ liệu theo giao diện gần giống thành phần thật, nhưng không nhất thiết mô phỏng đầy đủ transaction, locking hoặc constraint của cơ sở dữ liệu.

Fake phù hợp cho test nhanh, nhưng các thuộc tính phụ thuộc database thật vẫn cần integration test.

### Dummy

Dummy chỉ được cung cấp để đáp ứng chữ ký gọi hàm. Nếu test bắt đầu phải kiểm tra hành vi của dummy, có thể đối tượng đó không còn là dummy nữa.

## 5. Chọn state verification hay interaction verification?

Chọn dựa trên ý nghĩa của hành vi cần bảo vệ.

### Ưu tiên state verification khi

- Kết quả nghiệp vụ có thể quan sát trực tiếp.
- Có thể dùng fake hoặc repository kiểm thử để kiểm tra dữ liệu.
- Chi tiết cộng tác không quan trọng nếu kết quả đúng.
- Muốn test bền vững qua refactor.
- Hành vi có thể được kiểm tra bằng hậu điều kiện hoặc bất biến.

Ví dụ: sau khi áp dụng mã ưu đãi, tổng đơn và trạng thái mã phải đúng. Không nhất thiết verify từng helper nội bộ đã được gọi.

### Ưu tiên interaction verification khi

- Tương tác là một phần của hợp đồng.
- Cần bảo đảm side effect xảy ra hoặc không xảy ra.
- Cần xác minh tham số gửi tới hệ thống ngoài.
- Kết quả thật không thể quan sát trực tiếp trong unit test.
- Cần xác minh idempotency, số lần gọi hoặc thứ tự tại ranh giới.

Ví dụ: nếu thanh toán bị từ chối, không được gửi yêu cầu capture lần nữa hoặc phát thông điệp giao hàng.

### Dùng cả hai khi

- Một hành động vừa cập nhật trạng thái vừa gọi dịch vụ ngoài.
- Một side effect có hậu quả lớn.
- Kết quả có thể đúng tình cờ dù tương tác sai.
- Tương tác đúng chưa bảo đảm dữ liệu đã được lưu đúng.

Ví dụ: xác minh một khoản hoàn được tạo đúng và payment gateway chỉ nhận một lệnh refund với số tiền đã được tính.

### Khi không nên verify tương tác

Không nên kiểm tra một lời gọi chỉ vì nó dễ mock. Nếu lời gọi đó là chi tiết nội bộ và không ảnh hưởng hợp đồng, verify có thể khiến test gắn chặt với cách triển khai.

Ví dụ, nếu OrderService được refactor từ gọi hai helper thành một helper mà trạng thái cuối và các tương tác ngoài vẫn đúng, test không nên thất bại chỉ vì số lần gọi helper nội bộ thay đổi.

## 6. Xác minh số lần, tham số và thứ tự gọi

Interaction verification có thể kiểm tra nhiều khía cạnh. Mỗi assertion cần có căn cứ từ yêu cầu hoặc hợp đồng tích hợp.

### Có gọi hay không gọi

Kiểm tra lời gọi bắt buộc:

~~~text
verify notificationPublisher.publish(confirmation).once()
~~~

Kiểm tra lời gọi bị cấm:

~~~text
verify shipmentGateway.create(any()).never()
~~~

Ví dụ, đơn thanh toán thất bại không được tạo vận đơn. Đây là kiểm tra tương tác có ý nghĩa vì nó bảo vệ một side effect bên ngoài.

### Tham số

Kiểm tra tham số phải phản ánh dữ liệu nghiệp vụ:

- Mã đơn đúng.
- Số tiền đúng và đơn vị tiền đúng.
- Định danh khách hàng đúng.
- Idempotency key được giữ nguyên.
- Message chứa version và correlation ID phù hợp.

Không chỉ verify “có gọi capture”. Nếu amount sai, lời gọi vẫn có thể xảy ra nhưng nghiệp vụ bị hỏng.

### Số lần gọi

Kiểm tra số lần khi hợp đồng quy định:

- Chỉ một lệnh capture cho một thao tác.
- Không gửi trùng message theo cùng idempotency key.
- Retry tối đa số lần được phép.
- Không gọi gateway khi validation thất bại.

Không mặc định mọi phương thức chỉ được gọi đúng một lần. Một adapter có thể retry theo chính sách. Nếu số lần retry là chi tiết nội bộ không thuộc hợp đồng, kiểm tra tác động cuối thay vì số lần helper.

### Thứ tự gọi

Kiểm tra thứ tự khi thứ tự ảnh hưởng tính đúng:

- Xác thực quyền trước khi đọc dữ liệu nhạy cảm.
- Kiểm tra tồn kho trước khi giữ hàng.
- Xác nhận thanh toán trước khi bàn giao.
- Ghi nhận kết quả trước khi phát sự kiện nếu hợp đồng yêu cầu transactional outbox.

Nếu hai lời gọi độc lập có thể chạy song song, không nên ép test một thứ tự không được bảo đảm.

### Không kiểm tra thứ tự chỉ vì test chạy theo thứ tự đó

Một test có thể thấy A được gọi trước B trong một lần chạy, nhưng kiến trúc không cam kết thứ tự này. Assertion quá chặt sẽ tạo flaky test hoặc cản trở tối ưu hóa hợp lệ.

## 7. Ví dụ: xác nhận đơn hàng với cổng thanh toán

Giả sử quy tắc:

- Đơn phải hợp lệ trước khi thanh toán.
- Gateway được gọi với đúng order ID, amount và idempotency key.
- Khi gateway trả CAPTURED, đơn chuyển CONFIRMED.
- Khi gateway từ chối, đơn không chuyển CONFIRMED và không tạo vận đơn.

### State verification cho nhánh thành công

~~~text
given:
    order.status = PENDING_PAYMENT
    order.total = 195000
    paymentGateway returns CAPTURED

when:
    orderService.confirm(order.id)

then:
    order.status == CONFIRMED
    order.paymentStatus == CAPTURED
~~~

### Interaction verification cho cùng nhánh

~~~text
verify paymentGateway.capture(
    order.id,
    195000,
    order.idempotencyKey
).once()
~~~

### State verification cho nhánh từ chối

~~~text
given:
    order.status = PENDING_PAYMENT
    paymentGateway returns DECLINED

when:
    orderService.confirm(order.id)

then:
    order.paymentStatus == DECLINED
    order.status != CONFIRMED
    shipmentRepository contains no shipment for order.id
~~~

### Interaction verification cho nhánh từ chối

~~~text
verify paymentGateway.capture(...).once()
verify shipmentGateway.create(any()).never()
~~~

Test kết hợp cho biết:

- Gateway được gọi đúng dữ liệu.
- Kết quả gateway được xử lý đúng.
- Trạng thái đơn phản ánh kết quả.
- Không tạo side effect giao hàng khi thanh toán thất bại.

Nếu test dùng mock cho repository, nó chưa chứng minh transaction và constraint của database thật. Cần integration test ở lớp lưu trữ phù hợp.

## 8. Ví dụ: gửi thông báo và kiểm tra message

Giả sử khi đơn được xác nhận, hệ thống phát một sự kiện OrderConfirmed. Một notification consumer sẽ gửi email sau đó.

### Hai ranh giới khác nhau

- OrderService chịu trách nhiệm phát sự kiện xác nhận.
- NotificationService chịu trách nhiệm chuyển sự kiện thành email.

Test OrderService có thể kiểm tra:

~~~text
verify eventPublisher.publish(
    OrderConfirmed(orderId, customerId, total)
).once()
~~~

Test NotificationService có thể cung cấp một sự kiện mẫu và kiểm tra trạng thái hoặc lời gọi email gateway:

~~~text
given:
    event = OrderConfirmed(...)

when:
    notificationService.handle(event)

then:
    verify emailGateway.send(
        expectedRecipient,
        expectedTemplate,
        expectedVariables
    ).once()
~~~

Nếu email gateway có thể được thay bằng fake, test có thể kiểm tra email được ghi vào outbox giả lập. Nếu cần bảo đảm giao thức hoặc template thật tương thích, bổ sung integration hoặc contract test.

### Không kiểm tra nội dung nội bộ không thuộc hợp đồng

Nếu event contract chỉ cam kết orderId, customerId và total, không nên verify các trường debug hoặc thứ tự thuộc tính nội bộ không được công bố. Kiểm tra đúng schema và dữ liệu nghiệp vụ cần thiết.

## 9. Side effect, transaction và tính nguyên tử

Một hành động có thể cập nhật dữ liệu và gọi nhiều cộng tác viên. Khi một bước thất bại, hệ thống phải bảo đảm kết quả theo quy tắc: rollback, retry, bù trừ hoặc chuyển trạng thái chờ xử lý.

### State verification

Kiểm tra trạng thái sau thành công và thất bại:

- Dữ liệu được commit đầy đủ.
- Không có bản ghi một phần trái hợp đồng.
- Số dư hoặc tồn kho không bị thay đổi ngoài dự kiến.
- Trạng thái phản ánh đúng kết quả tích hợp.

### Interaction verification

Kiểm tra:

- Cổng ngoài nhận lệnh nào.
- Có gọi bước tiếp theo sau lỗi không.
- Có phát sự kiện trước khi commit trái hợp đồng không.
- Retry hoặc compensation có được kích hoạt khi cần không.

### Không thể chứng minh transaction thật chỉ bằng mock

Một unit test có thể xác minh service yêu cầu repository lưu dữ liệu và không gọi bước tiếp theo khi repository trả lỗi. Nhưng nó không chứng minh database rollback đúng khi transaction thật thất bại giữa nhiều câu lệnh.

Để kiểm tra tính nguyên tử, cần integration test với transaction manager và kho dữ liệu phù hợp, hoặc một kiểm thử ở ranh giới có khả năng quan sát trạng thái commit/rollback thực.

### Outbox và message delivery

Với transactional outbox, điều cần bảo vệ thường là:

- Thay đổi nghiệp vụ và outbox record được commit cùng transaction.
- Publisher chỉ gửi event từ outbox đã commit.
- Retry không làm mất event.
- Consumer xử lý lặp theo chính sách idempotency.

Unit test có thể kiểm tra lời gọi và trạng thái mô hình. Integration test cần xác minh transaction và database thật.

## 10. Xử lý bất đồng bộ và retry

Với queue, callback và tác vụ nền, tương tác có thể xảy ra muộn hoặc lặp. Không nên áp dụng assertion đồng bộ đơn giản cho hành vi eventual.

### State verification sau hội tụ

Thay vì chờ một khoảng thời gian cố định rồi đọc trạng thái, hãy chờ điều kiện có giới hạn:

~~~text
wait until:
    order.status == CONFIRMED

assert:
    order.paymentStatus == CAPTURED
~~~

Giới hạn chờ phải phù hợp môi trường test và hợp đồng. Nếu hết hạn, báo lỗi có thông tin trạng thái quan sát được.

### Interaction verification cho retry

Nếu chính sách quy định tối đa ba lần gửi:

~~~text
verify outboundClient.send(...)
    called at most 3 times
~~~

Nếu retry là chi tiết nội bộ và hợp đồng chỉ yêu cầu cuối cùng có một tác động nghiệp vụ, có thể ưu tiên kiểm tra kết quả idempotent thay vì số lần gọi transport.

### Sự kiện lặp và thứ tự

Test cần xác định:

- Consumer nhận cùng message hai lần có tạo tác động trùng không?
- Message đến sai thứ tự có bị từ chối, lưu chờ hoặc xử lý lại không?
- Retry có giữ correlation ID và idempotency key không?
- Sau khi xử lý xong, trạng thái cuối có đúng không?

Interaction verification kiểm tra message và lời gọi tại boundary; state verification kiểm tra tác động sau xử lý.

## 11. Tránh over-mocking và test dễ vỡ

Over-mocking xảy ra khi test thay thế quá nhiều cộng tác viên hoặc xác minh quá nhiều lời gọi nội bộ. Test có thể pass dù hành vi thực tế sai, hoặc fail chỉ vì refactor không đổi hợp đồng.

### Dấu hiệu over-mocking

- Mọi lớp đều bị mock, kể cả logic miền đơn giản.
- Test phải khai báo một chuỗi dài kỳ vọng nội bộ.
- Chỉ cần đổi tên helper hoặc sắp xếp lại lời gọi là test thất bại.
- Test xác minh method private hoặc số lần gọi hàm nội bộ.
- Không có test nào chạy qua adapter hoặc repository thật.
- Kết quả được kiểm tra chủ yếu bằng mock expectations, không có hậu điều kiện nghiệp vụ.

### Cách giảm

- Giữ logic miền thật trong unit test khi nó nhẹ và xác định.
- Dùng fake cho repository hoặc clock khi phù hợp.
- Mock tại ranh giới với hệ thống ngoài hoặc side effect cần kiểm soát.
- Assert kết quả nghiệp vụ trước, chỉ verify tương tác quan trọng.
- Bổ sung integration test cho các ranh giới mà fake không mô phỏng được.
- Không verify thứ tự hoặc số lần gọi nếu hợp đồng không yêu cầu.

### Test phải chịu được refactor

Nếu implementation thay đổi từ hai lần đọc repository thành một lần đọc cache nhưng kết quả và hợp đồng tích hợp không đổi, test state-based nên tiếp tục pass. Chỉ test tương tác với repository nếu số lần đọc hoặc tính nhất quán đó thực sự là yêu cầu.

## 12. Kiểm tra độ trung thực của test double

Test double giúp cô lập, nhưng nó có thể không mô phỏng đúng thành phần thật.

### Rủi ro của stub

Stub có thể luôn trả thành công dù dịch vụ thật có lỗi, timeout hoặc phản hồi sai định dạng. Test cần thêm các nhánh lỗi và integration test.

### Rủi ro của fake

Fake repository có thể không thực hiện:

- Constraint duy nhất.
- Foreign key.
- Transaction isolation.
- Locking và concurrency.
- Quy tắc collation hoặc kiểu dữ liệu của database.

Không dùng fake để kết luận những hành vi này đã được kiểm chứng.

### Rủi ro của mock

Mock thường kiểm tra lời gọi theo cách test đã cấu hình. Nó có thể xác minh code gửi đúng tham số theo kỳ vọng nhưng không chứng minh hệ thống ngoài hiểu payload đó.

### Contract test

Contract test xác minh consumer và provider thống nhất về giao diện:

- Tên và kiểu trường.
- Giá trị enum.
- Quy tắc bắt buộc/tùy chọn.
- Mã lỗi và cấu trúc response.
- Ý nghĩa idempotency hoặc version nếu thuộc hợp đồng.

Contract test bổ sung cho interaction verification, nhất là khi adapter giao tiếp với dịch vụ do nhóm khác quản lý.

### Ma trận lựa chọn kiểm thử

| Câu hỏi | Kiểm thử phù hợp |
|---|---|
| Service có cập nhật trạng thái đúng không? | Unit test với state assertion |
| Service có gọi gateway đúng tham số không? | Unit test với mock/spy |
| Repository thật có rollback transaction không? | Integration test |
| Payload có tương thích provider không? | Contract test |
| Queue xử lý message lặp ra sao? | Integration hoặc stateful test với queue phù hợp |
| Hệ thống có hội tụ đúng sau sự kiện bất đồng bộ không? | Integration test với state assertion và điều kiện chờ |

## 13. Quy trình thiết kế assertion tại boundary

1. **Xác định hành vi nghiệp vụ:** viết điều kiện, hành động và hậu điều kiện.
2. **Vẽ boundary:** xác định thành phần đang kiểm thử và các cộng tác viên.
3. **Phân loại bằng chứng:** trạng thái, output, lời gọi, số lần, tham số hoặc thứ tự.
4. **Chọn test double:** stub, fake, spy hoặc mock theo mục tiêu.
5. **Viết state assertion:** kiểm tra kết quả và bất biến có ý nghĩa.
6. **Viết interaction assertion:** chỉ kiểm tra lời gọi thuộc hợp đồng hoặc rủi ro.
7. **Bao phủ nhánh lỗi:** xác minh side effect không xảy ra khi điều kiện thất bại.
8. **Xem xét async và transaction:** xác định thời điểm quan sát, retry và rollback.
9. **Bổ sung integration/contract test:** kiểm tra độ trung thực của các boundary quan trọng.
10. **Review khả năng bảo trì:** bảo đảm test không phụ thuộc chi tiết nội bộ không cần thiết.

## 14. Mẫu test case cho state và interaction

### Mẫu đặc tả hành vi

| Trường | Nội dung |
|---|---|
| Requirement / Rule ID | Yêu cầu hoặc quy tắc nguồn |
| Component under test | Thành phần đang kiểm thử |
| Boundary | Cộng tác viên hoặc cổng tích hợp |
| Preconditions | Trạng thái và dữ liệu ban đầu |
| Action | Hành động kích hoạt |
| State assertions | Trạng thái hoặc kết quả phải đúng |
| Interaction assertions | Lời gọi, tham số, số lần hoặc thứ tự |
| Forbidden effects | Tác động không được xảy ra |
| Test double | Stub, fake, spy hoặc mock |
| Evidence | Response, bản ghi, lời gọi hoặc event |

### Mẫu test case

~~~text
Test ID:
Tên:
Requirement / Rule / Risk ID:
Component under test:
Boundary:

Test double:
- Loại:
- Cấu hình phản hồi:

Preconditions:
Input:
Action:
1.
2.

State verification:
- Giá trị trả về:
- Trạng thái:
- Dữ liệu:
- Bất biến:

Interaction verification:
- Collaborator:
- Method/port:
- Arguments:
- Call count:
- Order (nếu thuộc hợp đồng):
- Forbidden call:

Expected result:
Bằng chứng:
~~~

### Ma trận truy vết

| Requirement / Rule | State assertion | Interaction assertion | Test ID |
|---|---|---|---|
| RULE-ORDER-01: Đơn xác nhận sau thanh toán | order.status = CONFIRMED | capture đúng order, amount và key | TC-BOUND-ORDER-01 |
| RULE-ORDER-02: Không giao khi thanh toán lỗi | Không có shipment; đơn không CONFIRMED | shipmentGateway.create không được gọi | TC-BOUND-ORDER-02 |
| RULE-EVENT-01: Phát sự kiện xác nhận | Outbox có OrderConfirmed đã commit | publisher phát đúng event theo hợp đồng | TC-BOUND-EVENT-01 |
| RULE-REFUND-01: Không hoàn vượt số đã thu | refund total không vượt captured amount | gateway nhận đúng refund amount | TC-BOUND-REFUND-01 |

Một yêu cầu có thể cần nhiều test cho nhánh thành công, lỗi và retry. Không bắt buộc mỗi test phải có cả state và interaction assertion nếu chỉ một loại bằng chứng là đủ cho mục tiêu.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra trạng thái cuối | Bỏ sót side effect trùng hoặc sai tham số | Bổ sung interaction assertion ở boundary quan trọng |
| Chỉ verify mock | Không chứng minh kết quả nghiệp vụ đúng | Kiểm tra state và bất biến sau hành động |
| Mock mọi lớp | Test phụ thuộc cấu trúc và ít kiểm tra tích hợp | Giữ logic miền thật, thay thế ở boundary cần thiết |
| Verify method nội bộ | Refactor làm test fail dù hành vi không đổi | Verify hợp đồng quan sát được |
| Kiểm tra số lần gọi không có căn cứ | Test quá chặt và cản retry hợp lệ | Chỉ kiểm tra số lần khi yêu cầu quy định |
| Ép thứ tự gọi không được bảo đảm | Flaky test hoặc giới hạn triển khai hợp lệ | Chỉ verify thứ tự có ý nghĩa nghiệp vụ |
| Dùng fake thay database thật cho transaction | Bỏ sót lỗi constraint và rollback | Bổ sung integration test |
| Dùng stub chỉ trả thành công | Không kiểm tra timeout, lỗi và từ chối | Cấu hình nhiều phản hồi và nhánh lỗi |
| Xem mock là bằng chứng provider tương thích | Payload có thể sai hợp đồng thật | Thêm contract test |
| Không kiểm tra tác động khi từ chối | Có thể tạo dữ liệu một phần | Assert không có side effect ngoài dự kiến |
| Chờ async bằng sleep cố định | Test chậm và không ổn định | Chờ điều kiện có giới hạn |

## 16. Checklist trước khi hoàn tất

- [ ] Thành phần đang kiểm thử và boundary được xác định.
- [ ] Hành vi nghiệp vụ và hậu điều kiện được mô tả rõ.
- [ ] Đã chọn state verification, interaction verification hoặc cả hai theo mục tiêu.
- [ ] State assertion kiểm tra kết quả có ý nghĩa với người dùng hoặc hợp đồng.
- [ ] Interaction assertion chỉ kiểm tra cộng tác viên và lời gọi thuộc hợp đồng.
- [ ] Test double được chọn đúng vai trò.
- [ ] Tham số, số lần và thứ tự chỉ được verify khi có căn cứ.
- [ ] Nhánh lỗi kiểm tra cả trạng thái và side effect không được xảy ra.
- [ ] Async có điều kiện chờ và giới hạn rõ.
- [ ] Transaction và database behavior được kiểm tra ở lớp phù hợp.
- [ ] Test double không bị xem là bằng chứng thay thế integration/contract test.
- [ ] Test không phụ thuộc chi tiết triển khai nội bộ không cần thiết.
- [ ] Requirement ID, Rule ID, Risk ID và Test ID được liên kết.

## Kết luận

Quan sát trạng thái xác minh kết quả của hành động; xác minh tương tác kiểm tra cách thành phần cộng tác qua các ranh giới. Dùng state assertion khi hậu điều kiện có thể quan sát, interaction assertion khi lời gọi hoặc side effect là một phần của hợp đồng, và kết hợp cả hai khi cần bảo vệ toàn bộ hành vi. Chọn test double đúng vai trò, tránh mock quá mức và bổ sung integration hoặc contract test để xác minh những gì test cô lập không thể chứng minh.
