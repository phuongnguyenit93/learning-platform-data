# Arrange, Act, Assert và phân tách mục đích từng phần

Trong **VALIDATION_TESTING_TEST_DESIGN**, một test case tốt cần cho người đọc biết trạng thái ban đầu là gì, hành động nào đang được kiểm tra và bằng chứng nào chứng minh kết quả đúng. Mẫu **Arrange, Act, Assert (AAA)** chia test thành ba phần có mục đích riêng: chuẩn bị điều kiện, thực hiện hành động và xác minh kết quả. Cách tổ chức này giúp test dễ đọc, dễ chẩn đoán khi thất bại và ít phụ thuộc vào chi tiết triển khai.

AAA không chỉ là ba nhãn đặt trong test. Mỗi phần cần có ranh giới rõ:

- **Arrange:** tạo dữ liệu, trạng thái, dependency và điều kiện ban đầu.
- **Act:** thực hiện hành động thuộc hành vi đang kiểm tra.
- **Assert:** xác minh kết quả, trạng thái và tương tác có ý nghĩa.

Khi trộn lẫn ba mục đích, test dễ có nhiều hành động không rõ trọng tâm, assertion kiểm tra trạng thái chưa được chuẩn bị hoặc dữ liệu bị thay đổi trong lúc xác minh. Tách phần giúp người đọc theo dõi quan hệ giữa điều kiện, hành động và expected result.

Sau bài học, người học có thể:

- Giải thích mục đích của Arrange, Act và Assert.
- Phân tách setup, hành động và xác minh trong một test case.
- Xác định một hành động chính và tránh nhiều Act không liên quan.
- Chuẩn bị fixture và dependency mà không che giấu điều kiện quan trọng.
- Viết assertion gắn với yêu cầu và kết quả quan sát được.
- Xử lý exception, async operation và side effect trong cấu trúc AAA.
- Nhận diện setup quá phức tạp, assertion yếu và test phụ thuộc thứ tự.
- Tổ chức helper, fixture và parameterized test mà vẫn giữ được ý nghĩa AAA.
- Duy trì truy vết từ requirement tới test và bằng chứng.

## 1. AAA là gì và vì sao cần phân tách?

AAA là một cấu trúc phổ biến để tổ chức test:

1. **Arrange:** đưa hệ thống về trạng thái đầu vào cần thiết.
2. **Act:** gọi hành vi cần kiểm tra.
3. **Assert:** đối chiếu kết quả thực tế với kết quả mong đợi.

Ví dụ kiểm tra tính phí vận chuyển:

~~~text
test calculates shipping fee for a standard order:
    // Arrange
    order = an order with subtotal 500000
    shippingPolicy = standard delivery fee 30000
    service = ShippingService(shippingPolicy)

    // Act
    fee = service.calculate(order)

    // Assert
    assert fee == 30000
~~~

Người đọc có thể thấy ngay:

- Đầu vào là đơn có subtotal 500.000.
- Hành động là tính phí vận chuyển.
- Kết quả mong đợi là 30.000.

### Tách mục đích giúp chẩn đoán lỗi

Khi test thất bại, cấu trúc rõ giúp xác định vấn đề thuộc nhóm nào:

- Arrange sai: fixture không tạo đúng trạng thái hoặc dependency chưa được cấu hình.
- Act sai: gọi nhầm hành động hoặc truyền sai dữ liệu.
- Assert sai: expected không đúng yêu cầu hoặc assertion quan sát sai kết quả.
- Product behavior sai: implementation không đáp ứng hợp đồng.

Không phải mọi test đều có đúng một dòng ở mỗi phần. Arrange có thể gồm nhiều bước và Assert có thể kiểm tra nhiều hậu điều kiện liên quan. Điều quan trọng là từng bước có đúng mục đích.

### AAA không phải một framework

AAA là quy ước tổ chức test, có thể áp dụng với nhiều ngôn ngữ, framework và loại test. Framework có thể cung cấp setup/teardown hook, fixture, matcher hoặc assertion library, nhưng người viết vẫn cần giữ được ba mục đích rõ ràng.

## 2. Arrange: chuẩn bị trạng thái ban đầu

Arrange chuẩn bị mọi điều kiện cần thiết để hành động có thể được kiểm tra một cách xác định.

### Dữ liệu đầu vào

Chuẩn bị:

- Input hợp lệ hoặc không hợp lệ theo scenario.
- Entity, object hoặc record cần thiết.
- Quan hệ giữa các đối tượng.
- Giá trị biên hoặc trạng thái đặc biệt.
- ID, version hoặc timestamp nếu có ý nghĩa.

Fixture nên tối thiểu nhưng đủ để biểu diễn điều kiện của yêu cầu. Nếu test kiểm tra đơn hàng đã thanh toán, chỉ tạo các trường liên quan đến trạng thái thanh toán và tổng tiền cần thiết; tránh dựng một hệ thống dữ liệu lớn không liên quan.

### Dependency và test double

Arrange cũng có thể cấu hình:

- Stub trả về kết quả thành công hoặc lỗi.
- Mock kỳ vọng tương tác.
- Fake repository hoặc clock.
- Spy ghi nhận message hoặc lời gọi.
- Scheduler giả lập thời gian.

Ví dụ:

~~~text
// Arrange
paymentGateway = stub returning CAPTURED
orderRepository = fake containing a pending order
service = OrderService(orderRepository, paymentGateway)
~~~

Việc cấu hình dependency thuộc Arrange. Xác minh lời gọi mock thuộc Assert vì đó là bằng chứng sau khi hành động chạy.

### Trạng thái và tiền điều kiện

Ghi rõ trạng thái trước Act:

- Tài khoản đang hoạt động hay bị khóa.
- Đơn hàng ở PENDING hay CONFIRMED.
- Số dư trước giao dịch.
- Người dùng thuộc tenant nào.
- Cache có dữ liệu hay không.
- Message đã được xử lý hay chưa.

Một test khó đọc khi trạng thái ban đầu được giấu trong helper có tên chung chung. Helper nên thể hiện điều kiện nghiệp vụ hoặc cho phép người đọc xem fixture được tạo ra.

### Arrange không nên thực hiện hành vi đang kiểm tra

Nếu mục tiêu là kiểm tra service xác nhận đơn, Arrange không nên gọi service đó để tạo trạng thái CONFIRMED. Hãy tạo trạng thái ban đầu trực tiếp qua fixture hoặc repository test setup. Nếu setup đã thực hiện hành vi cần kiểm tra, test có thể không còn kiểm tra đúng điều mình định kiểm tra.

### Tránh setup dư thừa

Không tạo dữ liệu, mock hoặc cấu hình không ảnh hưởng tới Act và Assert. Setup dư làm tăng độ phức tạp và khiến test khó xác định điều kiện nào thực sự quan trọng.

## 3. Act: thực hiện hành động cần kiểm tra

Act là điểm kích hoạt hành vi mà test muốn đánh giá. Thường nên có một hành động chính để quan hệ nhân quả rõ ràng.

### Một hành động chính

Ví dụ:

~~~text
// Act
result = refundService.requestRefund(orderId, amount)
~~~

Act có thể là:

- Gọi một method.
- Gửi một API request.
- Publish một message.
- Chạy một job.
- Gửi một command tới hệ thống.
- Kích hoạt một sự kiện hoặc thao tác UI.

### Vì sao nên giữ Act tập trung?

Nếu test gọi nhiều hành động nghiệp vụ trước khi Assert, khó biết hành động nào tạo ra kết quả sai. Một test tạo đơn, thanh toán, hủy đơn và hoàn tiền rồi mới kiểm tra có thể đang kiểm tra nhiều hành vi cùng lúc.

Tách thành các test riêng giúp:

- Mỗi test có một mục tiêu rõ.
- Khi fail, dễ xác định hành động liên quan.
- Expected result không bị trộn giữa nhiều trạng thái.
- Test có thể tái sử dụng fixture mà không phụ thuộc thứ tự.

### Act có thể gồm các bước kỹ thuật

Không phải mọi Act đều chỉ có một câu lệnh. Một request API có thể cần gửi request và chờ response; một test async có thể kích hoạt job rồi chờ trạng thái hoàn tất. Các bước đó cùng phục vụ một hành động nghiệp vụ chính.

Ví dụ:

~~~text
// Act
operationId = api.startExport(request)
result = await exportMonitor.waitForCompletion(operationId)
~~~

Điều cần tránh là ghép nhiều hành vi nghiệp vụ độc lập vào cùng một Act mà không có mục tiêu chung.

### Lưu kết quả từ Act

Giữ kết quả trả về trong biến có tên ý nghĩa:

~~~text
result = service.calculate(...)
response = client.post(...)
operationId = scheduler.enqueue(...)
~~~

Điều này giúp Assert tập trung vào kết quả, không gọi lại hành động chỉ để lấy dữ liệu kiểm tra.

## 4. Assert: xác minh kết quả mong đợi

Assert xác minh hành vi thực tế đáp ứng yêu cầu. Assertion phải cụ thể, có ý nghĩa và độc lập với chi tiết triển khai không thuộc hợp đồng.

### Kiểm tra kết quả trả về

~~~text
assert result.total == 195000
assert result.status == "APPROVED"
~~~

### Kiểm tra trạng thái sau hành động

~~~text
savedOrder = repository.findById(orderId)
assert savedOrder.status == "CONFIRMED"
~~~

Nếu mục tiêu là xác minh dữ liệu đã commit, đọc qua context hoặc đường đọc mới phù hợp. Không chỉ đọc lại object đã được thay đổi trong cùng bộ nhớ.

### Kiểm tra tương tác

~~~text
verify paymentGateway.capture(
    orderId,
    expectedAmount,
    idempotencyKey
).once()
~~~

Chỉ verify tương tác có ý nghĩa với hợp đồng hoặc rủi ro. Không xác minh từng helper nội bộ chỉ vì framework mock cho phép.

### Kiểm tra không xảy ra điều gì

Assertion có thể xác minh hành vi bị cấm:

~~~text
assert shipmentRepository.findByOrder(orderId) is empty
verify shipmentGateway.create(any()).never()
~~~

Ví dụ, thanh toán bị từ chối thì không được tạo vận đơn.

### Assertion phải có expected rõ

Tránh:

~~~text
assert result is not null
assert response is successful
~~~

nếu yêu cầu cần kiểm tra số tiền, trạng thái hoặc dữ liệu cụ thể. Assertion quá yếu có thể pass dù hành vi sai.

### Không kiểm tra chi tiết ngẫu nhiên

Không nên so sánh toàn bộ object nếu nhiều trường như generatedAt, internalId hoặc debugMetadata không thuộc yêu cầu. Chỉ kiểm tra trường có ý nghĩa, hoặc dùng matcher có chủ đích.

## 5. Giữ ranh giới giữa Arrange, Act và Assert

Một cách thực tế để giữ AAA rõ là phân loại từng dòng theo mục đích.

| Hành động | Phần phù hợp | Lý do |
|---|---|---|
| Tạo customer fixture | Arrange | Chuẩn bị trạng thái |
| Cấu hình gateway trả DECLINED | Arrange | Đặt phản hồi dependency |
| Gọi service xác nhận đơn | Act | Kích hoạt hành vi |
| Đọc order sau thao tác | Assert | Thu thập trạng thái để xác minh |
| Kiểm tra order là CONFIRMED | Assert | Đối chiếu expected |
| Verify gateway được gọi một lần | Assert | Kiểm tra tương tác sau Act |
| Xóa fixture do test tạo | Teardown/cleanup | Thu hồi tài nguyên sau test |

### Đọc test theo ba khối

Người review nên có thể nhìn vào test và trả lời:

1. Trước hành động, hệ thống ở trạng thái nào?
2. Hành động duy nhất đang được kiểm tra là gì?
3. Điều gì chứng minh kết quả đúng hoặc sai?

Nếu không trả lời được nhanh, có thể setup đang bị ẩn, Act quá rộng hoặc Assert thiếu cụ thể.

### Arrange và Assert không nên bị trộn

Ví dụ khó đọc:

~~~text
order = repository.find(orderId)
assert order.status == "PENDING"
order.status = "CONFIRMED"
service.save(order)
assert repository.find(orderId).status == "CONFIRMED"
~~~

Đoạn trên vừa chuẩn bị, vừa xác minh, vừa thực hiện hành vi lưu trong cùng một chuỗi không có ranh giới. Nếu mục tiêu là kiểm tra save, hãy tách fixture ban đầu, lời gọi save và xác minh trạng thái sau.

## 6. Ví dụ đầy đủ: xác nhận đơn hàng

Yêu cầu: đơn PENDING_PAYMENT được xác nhận khi cổng thanh toán trả CAPTURED. Gateway chỉ được gọi một lần với đúng số tiền và key.

~~~text
test confirms order after successful capture:
    // Arrange
    order = Order(
        id = "ORD-100",
        status = PENDING_PAYMENT,
        total = 195000,
        idempotencyKey = "PAY-ORD-100"
    )
    repository = fakeRepository(order)
    gateway = mockGateway(returning = CAPTURED)
    service = OrderService(repository, gateway)

    // Act
    result = service.confirm(order.id)

    // Assert
    assert result.status == CONFIRMED
    assert repository.find(order.id).status == CONFIRMED
    verify gateway.capture(
        order.id,
        195000,
        "PAY-ORD-100"
    ).once()
~~~

### Vì sao test này rõ?

- Arrange tạo đơn ở trạng thái cụ thể và cấu hình gateway.
- Act chỉ gọi một hành động nghiệp vụ là confirm.
- Assert kiểm tra kết quả, trạng thái và tương tác quan trọng.

Nếu cần chứng minh database commit thật, thay fake repository bằng integration test với database kiểm thử và đọc lại qua context mới. Unit test trên chỉ xác minh logic với fake.

## 7. Ví dụ nhánh lỗi: thanh toán bị từ chối

Yêu cầu: khi gateway trả DECLINED, đơn không được xác nhận và không được tạo vận đơn.

~~~text
test does not ship an order when payment is declined:
    // Arrange
    order = pendingPaymentOrder()
    repository = fakeRepository(order)
    gateway = stub returning DECLINED
    shipmentGateway = mock()
    service = OrderService(repository, gateway, shipmentGateway)

    // Act
    result = service.confirm(order.id)

    // Assert
    assert result.status == PAYMENT_DECLINED
    assert repository.find(order.id).status == PENDING_PAYMENT
    verify shipmentGateway.create(any()).never()
~~~

Test kiểm tra cả kết quả từ chối và side effect bị cấm. Nếu chính sách yêu cầu ghi nhận payment attempt, có thể thêm assertion cho bản ghi đó; không nên khẳng định không có bất kỳ thay đổi nào nếu hợp đồng cho phép lưu lịch sử thất bại.

## 8. Ví dụ API test theo AAA

AAA áp dụng cho API test dù Act là một HTTP request.

~~~text
test customer cannot read another customer's order:
    // Arrange
    customerA = createCustomer()
    customerB = createCustomer()
    orderB = createOrder(owner = customerB)
    tokenA = issueToken(customerA)

    // Act
    response = api.get(
        "/orders/" + orderB.id,
        authorization = tokenA
    )

    // Assert
    assert response.status == 403
    assert response.body does not contain orderB.privateData
    assert orderB is unchanged
~~~

Trong một số API, hợp đồng có thể dùng 404 để che giấu sự tồn tại của tài nguyên. Expected status phải lấy từ contract thực tế. Điều quan trọng là xác minh không lộ dữ liệu và không có side effect.

## 9. Exception test vẫn tuân theo AAA

Khi kiểm tra exception, Arrange chuẩn bị điều kiện gây lỗi, Act kích hoạt hành vi và Assert xác minh exception cùng trạng thái sau lỗi.

~~~text
test rejects a negative refund amount:
    // Arrange
    order = paidOrder()
    refundService = RefundService(repository)
    invalidAmount = -1000

    // Act
    error = captureException(
        () => refundService.requestRefund(order.id, invalidAmount)
    )

    // Assert
    assert error.type == ValidationError
    assert repository.findRefunds(order.id).isEmpty()
~~~

Không chỉ kiểm tra có exception. Cần xác minh đúng loại lỗi hoặc error code theo contract và không có dữ liệu hoặc side effect không mong đợi.

### Assert exception đúng vị trí

Chỉ bọc đúng lời gọi dự kiến ném exception. Nếu bọc cả Arrange và Assert trong cùng một capture block, test có thể pass do một lỗi ở setup hoặc assertion khác.

## 10. AAA với thao tác bất đồng bộ

Act có thể khởi chạy một tác vụ bất đồng bộ. Assert cần chờ điều kiện có giới hạn và xác minh kết quả cuối theo hợp đồng.

~~~text
test processes an order confirmation event:
    // Arrange
    order = pendingOrder()
    event = OrderConfirmed(order.id)
    consumer = configuredConsumer(orderRepository)

    // Act
    consumer.handleAsync(event)

    // Assert
    await waitUntil(
        () => repository.find(order.id).status == CONFIRMED,
        timeout = 3 seconds
    )
    assert repository.find(order.id).status == CONFIRMED
~~~

### Chờ trong Assert hay Act?

Ranh giới phụ thuộc cách mô hình hóa hành động:

- Nếu API trả operation ID và test chờ operation hoàn tất, phần chờ có thể thuộc Act vì nó là một phần của thao tác được gọi.
- Nếu Act chỉ gửi message, Assert có thể chờ trạng thái được tạo bởi consumer.

Dù đặt ở đâu, cần giữ ý nghĩa rõ: không để thời gian chờ hoặc polling che khuất hành động chính.

### Không dùng sleep cố định

Chờ điều kiện với timeout rõ ràng giúp test nhanh hơn và ít flaky hơn. Khi timeout, assertion nên cung cấp trạng thái cuối quan sát được để hỗ trợ điều tra.

## 11. AAA và dữ liệu kiểm thử theo tham số

Parameterized test chạy cùng một hành vi với nhiều bộ đầu vào. AAA vẫn giữ nguyên: mỗi trường hợp có Arrange riêng, cùng một Act và expected tương ứng.

Ví dụ kiểm tra mức chiết khấu:

~~~text
cases = [
    (subtotal = 0, expected = 0),
    (subtotal = 100000, expected = 0),
    (subtotal = 200000, expected = 10000),
    (subtotal = 500000, expected = 25000)
]

for each case:
    // Arrange
    order = orderWithSubtotal(case.subtotal)
    service = DiscountService()

    // Act
    discount = service.calculate(order)

    // Assert
    assert discount == case.expected
~~~

### Tên test phải cho biết dữ liệu và expected

Nên hiển thị tên hoặc tham số để khi một hàng thất bại có thể biết:

- Input nào được dùng.
- Expected là gì.
- Bộ dữ liệu nào tái hiện lỗi.

Không gom nhiều trường hợp có expected khác nhau vào một test mà báo lỗi không cho biết trường hợp cụ thể.

### Dữ liệu biên

Với miền 100.000 đến 500.000, hãy chọn các giá trị dưới, đúng tại và trên biên. Arrange tạo từng giá trị; Act gọi cùng hành vi; Assert xác minh kết quả tương ứng. AAA làm cho mỗi trường hợp biên dễ đọc và có thể truy vết.

## 12. Helper, fixture và setup hook mà không làm mờ AAA

Helper giúp giảm lặp nhưng có thể che giấu hành vi nếu tên quá chung hoặc thực hiện quá nhiều việc.

### Helper tốt

Tên thể hiện trạng thái nghiệp vụ:

~~~text
pendingPaymentOrder()
activeCustomerInTenant(tenantId)
gatewayReturningDeclined()
~~~

Người đọc có thể hiểu fixture mà không cần mở ngay helper.

### Helper khó hiểu

Tên như setupData(), prepare(), init() không cho biết dữ liệu hoặc trạng thái được tạo. Nếu helper thay đổi nhiều bảng, gọi service thật hoặc phát event, nó có thể che mất Act.

### Setup hook

beforeEach có thể chuẩn bị fixture dùng chung cho nhóm test. Tuy nhiên, test vẫn cần thể hiện rõ điều kiện quan trọng:

~~~text
beforeEach:
    customer = activeCustomer()

test rejects a locked customer:
    // Arrange
    customer.status = LOCKED

    // Act
    result = service.access(customer.id)

    // Assert
    assert result == ACCESS_DENIED
~~~

Nếu setup hook làm thay đổi trạng thái mà test không nêu ra, người đọc có thể không hiểu vì sao kết quả xảy ra. Cân nhắc tạo helper theo trạng thái cuối để giảm thao tác ẩn.

### Teardown không phải Assert

Teardown thu hồi tài nguyên sau test. Nó không nên chứa assertion nghiệp vụ chính. Nếu cần xác minh cleanup hoặc không còn tài nguyên, hãy viết assertion rõ ràng trước hoặc trong một test riêng cho cơ chế cleanup.

## 13. Nhiều assertion và một mục tiêu test

Một test có thể có nhiều assertion nếu chúng cùng xác minh một hành vi hoặc bất biến.

Ví dụ sau khi hoàn tiền:

- Refund record có trạng thái SUCCEEDED.
- Số tiền hoàn đúng.
- Tổng tiền đã hoàn không vượt số đã thu.
- Event RefundCompleted được phát một lần.

Các assertion này cùng thuộc hành vi hoàn tiền. Nhưng nếu test đồng thời kiểm tra gửi email, cập nhật hồ sơ, tính điểm thưởng và tạo báo cáo, mục tiêu có thể đã quá rộng.

### Assertion liên quan

Nhóm assertion theo một hậu điều kiện:

~~~text
assert refund.status == SUCCEEDED
assert refund.amount == expectedAmount
assert order.refundedTotal == expectedRefundedTotal
~~~

### Assertion không liên quan

Nếu một assertion thất bại vì email gateway, người đọc khó biết test hoàn tiền có còn đúng không. Tách test gửi email hoặc kiểm tra integration workflow nếu mục tiêu là toàn bộ quy trình.

### Assertion độc lập và thông báo lỗi

Thông báo nên cho biết trường, expected và actual. Tránh assertion chung như “result is valid” nếu không nói điều kiện nào đã được kiểm tra.

## 14. Các anti-pattern làm mất ranh giới AAA

### Arrange có side effect khó thấy

Helper chuẩn bị fixture nhưng thực tế gọi API thật, gửi email hoặc phát message. Khi test fail, không rõ side effect đến từ setup hay Act.

**Cải thiện:** dùng factory/repository fixture hoặc đặt tên rõ nếu setup phải đi qua API; ghi nhận tài nguyên tạo ra để cleanup.

### Nhiều Act trong một test

Test thực hiện nhiều hành động nghiệp vụ độc lập rồi chỉ Assert ở cuối.

**Cải thiện:** tách test hoặc đặt từng chuỗi thành scenario có mục tiêu chung và kiểm tra các trạng thái trung gian cần thiết.

### Assert làm thay đổi hệ thống

Helper assertion gọi API cập nhật, acknowledge message hoặc refresh trạng thái theo cách có side effect. Khi đó phần xác minh không còn chỉ quan sát.

**Cải thiện:** dùng đường đọc hoặc probe không làm thay đổi trạng thái; nếu việc quan sát bắt buộc có side effect, ghi rõ và cô lập nó.

### Act gọi lại để lấy kết quả

Test gọi service một lần để thực hiện, rồi gọi lần nữa trong assertion. Điều này có thể tạo duplicate side effect.

**Cải thiện:** lưu kết quả của Act hoặc đọc trạng thái bằng đường quan sát độc lập.

### Expected được tính bằng cùng logic implementation

Test dùng cùng hàm tính expected và actual. Nếu hàm có lỗi, cả hai cùng sai và test vẫn pass.

**Cải thiện:** expected đến từ ví dụ yêu cầu, dữ liệu đã xác định hoặc phép tính độc lập, đơn giản.

### Assertion quá yếu

Chỉ kiểm tra response không null hoặc status 200 trong khi yêu cầu còn có trạng thái, dữ liệu và side effect.

**Cải thiện:** xác định observable result và invariant có ý nghĩa.

## 15. AAA cho test trạng thái và tương tác

AAA có thể kết hợp với state verification và interaction verification.

### State-based

~~~text
// Arrange
account = accountWithBalance(500000)
repository = fakeRepository(account)
service = TransferService(repository)

// Act
service.withdraw(account.id, 100000)

// Assert
assert repository.find(account.id).balance == 400000
~~~

### Interaction-based

~~~text
// Arrange
gateway = mockPaymentGateway()
service = PaymentService(gateway)

// Act
service.capture(orderId, 195000)

// Assert
verify gateway.capture(orderId, 195000).once()
~~~

### Kết hợp

~~~text
// Arrange
order = pendingOrder(total = 195000)
repository = fakeRepository(order)
gateway = mockReturning(CAPTURED)
service = OrderService(repository, gateway)

// Act
service.confirm(order.id)

// Assert
assert repository.find(order.id).status == CONFIRMED
verify gateway.capture(order.id, 195000).once()
~~~

Kết hợp khi cả kết quả và tương tác đều thuộc hợp đồng. Không cần verify mọi lời gọi nội bộ.

## 16. Từ AAA tới test case có khả năng truy vết

Một test case nên liên kết mỗi phần với yêu cầu nguồn.

### Mapping

| Phần AAA | Thông tin cần ghi |
|---|---|
| Arrange | Preconditions, dữ liệu, vai trò, trạng thái và dependency |
| Act | Hành động hoặc request kích hoạt |
| Assert | Expected output, state, interaction và forbidden effects |
| Metadata | Test ID, Requirement ID, Rule ID và Risk ID |

### Mẫu test case

~~~text
Test ID:
Tên:
Requirement / Rule / Risk ID:

Arrange:
- Preconditions:
- Fixture:
- Input:
- Dependency configuration:

Act:
- Hành động chính:
- Tham số:

Assert:
- Expected response/result:
- Expected state:
- Expected interactions:
- Forbidden side effects:
- Invariants:

Evidence:
Cleanup:
~~~

### Ma trận truy vết ví dụ

| Requirement / Rule | Arrange | Act | Assert | Test ID |
|---|---|---|---|---|
| RULE-ORDER-01: Đơn xác nhận sau capture | Đơn PENDING, gateway CAPTURED | confirm(orderId) | Đơn CONFIRMED, capture đúng một lần | TC-AAA-ORDER-01 |
| RULE-ORDER-02: Không giao khi thanh toán bị từ chối | Đơn PENDING, gateway DECLINED | confirm(orderId) | Không CONFIRMED, không tạo shipment | TC-AAA-ORDER-02 |
| RULE-REFUND-01: Không nhận số tiền âm | Đơn đã thanh toán, amount âm | requestRefund | ValidationError, không có refund record | TC-AAA-REFUND-01 |
| RULE-AUTH-01: Không đọc đơn ngoài quyền | User A, đơn của B | GET order B | Deny theo contract, không lộ dữ liệu | TC-AAA-AUTH-01 |

Các ID là ví dụ minh họa. Trong dự án thực tế, dùng mã requirement và test đang được quản lý.

## 17. Quy trình review cấu trúc AAA

1. **Đọc tên test:** xác định hành vi hoặc quy tắc được kiểm tra.
2. **Kiểm tra Arrange:** trạng thái ban đầu, fixture và dependency có rõ, tối thiểu và xác định không?
3. **Tìm Act:** hành động chính có dễ nhận ra không?
4. **Kiểm tra Assert:** expected có cụ thể và gắn với yêu cầu không?
5. **Tìm side effect:** setup hoặc assertion có vô tình thay đổi hệ thống không?
6. **Kiểm tra độc lập:** test có chạy riêng, chạy lại và không phụ thuộc thứ tự không?
7. **Kiểm tra async:** có chờ điều kiện với giới hạn và quan sát trạng thái đúng không?
8. **Kiểm tra test double:** stub/mock/fake có được dùng đúng vai trò không?
9. **Kiểm tra truy vết:** có Requirement ID, Rule ID, Risk ID và Test ID không?
10. **Đánh giá khả năng bảo trì:** helper và fixture có làm mờ mục đích AAA không?

## 18. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Không tách Arrange, Act, Assert | Khó biết test đang chuẩn bị, thực thi hay xác minh điều gì | Dùng ba khối có mục đích rõ |
| Arrange gọi luôn hành vi cần kiểm tra | Test có thể không kiểm tra đúng hành vi | Chuẩn bị trạng thái trực tiếp hoặc qua fixture |
| Có nhiều Act độc lập | Failure khó định vị và test quá rộng | Tách test theo hành vi |
| Assert chỉ kiểm tra not null | Test pass dù kết quả sai | Kiểm tra expected cụ thể |
| Assert gọi lại service | Có thể tạo side effect lần hai | Lưu kết quả Act hoặc đọc trạng thái |
| Helper che giấu nhiều thao tác | Người đọc không biết fixture đến từ đâu | Dùng tên theo trạng thái và giữ helper nhỏ |
| Expected dùng cùng logic với actual | Lỗi có thể bị lặp ở cả hai phía | Tạo expected độc lập |
| Verify mọi method nội bộ | Test dễ vỡ khi refactor | Chỉ verify boundary thuộc hợp đồng |
| Chờ async bằng sleep cố định | Chậm và flaky | Chờ điều kiện với timeout rõ |
| Teardown chứa assertion nghiệp vụ | Lỗi bị báo muộn và khó chẩn đoán | Đặt assertion trong phần Assert |
| Không ghi Test ID/Requirement ID | Mất khả năng truy vết | Liên kết metadata với test |

## 19. Checklist trước khi hoàn tất test AAA

- [ ] Tên test mô tả hành vi cần kiểm tra.
- [ ] Arrange tạo trạng thái ban đầu rõ ràng.
- [ ] Fixture chỉ chứa dữ liệu cần thiết.
- [ ] Dependency được cấu hình trước Act.
- [ ] Arrange không thực hiện thay hành vi đang kiểm tra.
- [ ] Act có một hành động nghiệp vụ chính dễ nhận ra.
- [ ] Kết quả Act được lưu để không gọi lại ngoài ý muốn.
- [ ] Assert kiểm tra expected cụ thể.
- [ ] State và interaction assertion chỉ bao gồm bằng chứng thuộc hợp đồng.
- [ ] Forbidden side effect được kiểm tra khi có liên quan.
- [ ] Exception được bắt ở đúng lời gọi.
- [ ] Async được chờ bằng điều kiện có giới hạn.
- [ ] Helper không che giấu side effect hoặc trạng thái quan trọng.
- [ ] Cleanup tách khỏi assertion nghiệp vụ.
- [ ] Test chạy độc lập và không phụ thuộc thứ tự.
- [ ] Test có Requirement ID, Rule ID, Risk ID và Test ID.

## Kết luận

Arrange, Act, Assert giúp test thể hiện rõ trạng thái ban đầu, hành động được kiểm tra và bằng chứng của kết quả. Arrange chuẩn bị fixture và dependency; Act kích hoạt một hành vi chính; Assert xác minh output, state, interaction và side effect theo yêu cầu. Khi giữ ranh giới giữa ba phần, dùng helper có ý nghĩa và tránh assertion yếu hoặc có side effect, test case sẽ dễ đọc, dễ chẩn đoán và bền vững hơn khi implementation thay đổi.
