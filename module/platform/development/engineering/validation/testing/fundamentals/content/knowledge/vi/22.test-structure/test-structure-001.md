# Arrange–Act–Assert và cách tách chuẩn bị, thực hiện, kiểm chứng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích cấu trúc Arrange–Act–Assert (AAA) và vai trò của từng phần trong một phép kiểm thử.
2. Phân biệt dữ liệu, tiền điều kiện, hành động cần kiểm tra và assertion xác minh kết quả.
3. Viết test có trình tự rõ ràng, mục tiêu tập trung và có thể đọc độc lập.
4. Tổ chức setup, fixture, helper và teardown mà không che giấu logic quan trọng.
5. Áp dụng AAA cho kiểm thử thành công, kiểm thử âm, ngoại lệ và xử lý bất đồng bộ.
6. Nhận diện test có quá nhiều mục tiêu, setup phức tạp, assertion yếu hoặc phụ thuộc thứ tự.
7. Chuyển một test case từ mô tả thủ công thành cấu trúc có thể tự động hóa và bảo trì.

## 1. Vì sao cần cấu trúc một phép kiểm thử?

Một test có thể thực hiện đúng chức năng nhưng vẫn khó đọc, khó sửa và khó điều tra khi thất bại. Ví dụ, test đặt hàng vừa tạo tài khoản, thêm sản phẩm, thay đổi tồn kho, áp dụng mã giảm giá, gọi thanh toán, gửi email rồi kiểm tra nhiều trạng thái trong cùng một đoạn mã dài. Khi test FAIL, người đọc phải lần ngược nhiều thao tác để hiểu điều kiện ban đầu và hành động nào gây ra kết quả sai.

Một phép kiểm thử rõ ràng cần trả lời ba câu hỏi theo thứ tự:

1. **Trước khi kiểm tra, hệ thống ở trạng thái nào?** Dữ liệu và điều kiện nào cần được chuẩn bị?
2. **Ta thực hiện hành động nào?** Đâu là thao tác chính đang được kiểm tra?
3. **Ta dựa vào đâu để kết luận?** Kết quả nào được kỳ vọng và quan sát ở đâu?

Mô hình **Arrange–Act–Assert (AAA)** tổ chức test theo đúng ba câu hỏi đó:

- **Arrange (chuẩn bị):** tạo dữ liệu, trạng thái và phụ thuộc cần thiết.
- **Act (thực hiện):** gọi hành vi hoặc thao tác chính cần kiểm tra.
- **Assert (kiểm chứng):** đối chiếu kết quả thực tế với expected result bằng các assertion có căn cứ.

AAA không phải một framework hay cú pháp bắt buộc. Đây là cách tổ chức tư duy và cấu trúc test, có thể dùng trong unit test, API test, integration test, UI test và cả kịch bản kiểm thử thủ công.

## 2. Ba phần của Arrange–Act–Assert

### 2.1. Arrange — chuẩn bị

Arrange tạo trạng thái ban đầu để hành động cần kiểm tra có thể diễn ra trong điều kiện đã xác định. Phần này có thể gồm:

- Tạo đối tượng hoặc bản ghi.
- Chuẩn bị tài khoản, quyền và trạng thái đăng nhập.
- Khởi tạo dữ liệu tham chiếu hoặc fixture.
- Cấu hình mock, stub hoặc test double cho phụ thuộc.
- Đặt đồng hồ giả lập, timezone hoặc feature flag nếu cần.
- Xác minh tiền điều kiện quan trọng.

Arrange nên làm rõ những điều kiện ảnh hưởng tới kết quả. Nếu test kiểm tra giữ hàng thành công, người đọc cần thấy sản phẩm đang ACTIVE và tồn kho đủ. Nếu test kiểm tra từ chối khách bị khóa, trạng thái tài khoản bị khóa phải được chuẩn bị rõ.

Không nên đưa hành động chính vào Arrange. Nếu mục tiêu là kiểm tra API tạo đơn, việc tạo đơn không được thực hiện trong setup rồi test chỉ kiểm tra bản ghi đã tồn tại. Làm như vậy sẽ bỏ qua hành vi đang cần kiểm tra.

### 2.2. Act — thực hiện

Act chứa hành động chính của test. Ví dụ:

- Gọi một hàm.
- Gửi một HTTP request.
- Nhấn nút xác nhận.
- Phát một message.
- Gọi lệnh chuyển trạng thái.
- Thực hiện một thao tác người dùng qua giao diện.

Thông thường, một test nên có một hành động chính để quan hệ giữa nguyên nhân và kết quả dễ hiểu. Hành động có thể gồm nhiều thao tác kỹ thuật nếu chúng tạo thành một hành vi nghiệp vụ duy nhất, nhưng tránh gộp nhiều mục tiêu độc lập.

Ví dụ, “xác nhận đặt hàng” có thể bao gồm gọi API, gửi idempotency key và chờ phản hồi. Đây vẫn là một hành động chính nếu mục tiêu là xác minh quy trình xác nhận đơn.

### 2.3. Assert — kiểm chứng

Assert kiểm tra actual result so với expected result hoặc thuộc tính đã định nghĩa:

- Mã phản hồi hoặc giá trị trả về.
- Trạng thái nghiệp vụ.
- Dữ liệu đã lưu.
- Quan hệ giữa các trường.
- Side effect như tồn kho, event hoặc giao dịch.
- Việc không xảy ra tác động bị cấm.

Expected result phải có căn cứ từ yêu cầu, quy tắc, hợp đồng hoặc test oracle. Không nên lấy kết quả của chính implementation đang kiểm tra làm expected duy nhất.

Assertion cần đủ mạnh để phát hiện sai lệch có ý nghĩa, nhưng không quá chặt tới mức test thất bại vì chi tiết được phép thay đổi như mã định danh sinh tự động hoặc thứ tự không được cam kết.

## 3. Luồng AAA nhìn qua một test đơn giản

Giả sử một hàm tính tổng tiền hàng:

~~~python
def line_total(unit_price, quantity):
    return unit_price * quantity


def test_line_total_for_two_items():
    # Arrange
    unit_price = 100000
    quantity = 2
    expected_total = 200000

    # Act
    actual_total = line_total(unit_price, quantity)

    # Assert
    assert actual_total == expected_total
~~~

Đoạn test dễ đọc vì:

- Dữ liệu và expected result được xác định trước.
- Hành động chính chỉ là gọi hàm line_total.
- Assertion so sánh actual với expected.

Trong test thực tế, không nhất thiết phải viết comment Arrange, Act và Assert nếu cấu trúc đã rõ. Comment có ích khi test dài hoặc cần đánh dấu ranh giới; không nên thêm comment máy móc cho mọi dòng.

### 3.1. Sơ đồ AAA

~~~mermaid
flowchart TD
    A["Arrange: dữ liệu và trạng thái ban đầu"] --> B["Xác minh tiền điều kiện"]
    B --> C["Act: thực hiện hành động cần kiểm tra"]
    C --> D["Thu nhận actual result"]
    D --> E["Assert: đối chiếu với expected/oracle"]
    E --> F{"Các điều kiện cần kiểm tra đều đúng?"}
    F -->|"Có"| G["PASS"]
    F -->|"Không"| H["FAIL và lưu bằng chứng"]
    G --> I["Teardown / cleanup"]
    H --> I
~~~

Teardown thường diễn ra sau assertion và có thể được framework gọi tự động. Tuy nhiên, cleanup vẫn cần được thiết kế ngay từ lúc Arrange để biết tài nguyên nào phải được giải phóng.

## 4. Phân biệt Arrange với Act bằng mục tiêu của test

Một thao tác có thể thuộc Arrange trong test này nhưng lại là Act trong test khác. Ranh giới phụ thuộc vào hành vi mà test muốn chứng minh.

Ví dụ với chức năng đăng nhập:

- Test kiểm tra đặt hàng: đăng nhập có thể là bước Arrange để tạo phiên hợp lệ.
- Test kiểm tra xác thực: nhập thông tin đăng nhập là Act chính.
- Test kiểm tra khóa tài khoản: chuẩn bị tài khoản ở trạng thái bị khóa là Arrange; gửi thông tin đăng nhập là Act.

Hãy hỏi: **Nếu bỏ thao tác này, test còn thực hiện được hành vi mục tiêu không?** Nếu không, và thao tác đó chính là hành vi đang được đánh giá, nó có thể thuộc Act. Nếu thao tác chỉ tạo điều kiện để hành vi mục tiêu chạy, nó thường thuộc Arrange.

### 4.1. Ví dụ phân loại

| Thao tác | Test kiểm tra đăng nhập | Test kiểm tra đặt hàng |
| --- | --- | --- |
| Tạo tài khoản | Arrange | Arrange |
| Đặt tài khoản thành ACTIVE | Arrange | Arrange |
| Nhập email và mật khẩu | Act | Có thể là Arrange nếu dùng để đăng nhập trước |
| Nhấn Đăng nhập | Act | Có thể là Arrange |
| Thêm sản phẩm vào giỏ | Có thể không liên quan | Act nếu mục tiêu là thêm giỏ; Arrange nếu mục tiêu là xác nhận đơn |
| Xác nhận đặt hàng | Không liên quan | Act nếu mục tiêu là đặt hàng |
| Kiểm tra mã đơn | Không liên quan | Assert |

Không có cách phân loại cứng cho mọi test. Mục tiêu và phạm vi quyết định ranh giới.

## 5. Thiết kế Arrange rõ ràng và có thể tái lập

Arrange cần tạo trạng thái xác định, tránh phụ thuộc dữ liệu còn sót từ test trước.

### 5.1. Chuẩn bị đúng những gì test cần

Test kiểm tra đặt hai sản phẩm khi tồn kho đủ có thể cần:

- Khách hàng ACTIVE.
- Sản phẩm ACTIVE.
- Đơn giá đã xác định.
- Tồn kho ban đầu là 5.
- Giỏ hàng ban đầu trống.
- Không áp dụng mã giảm giá nếu test không kiểm tra mã giảm.

Nếu test không kiểm tra mã giảm, hãy chuẩn bị rõ trạng thái không có mã giảm. Nếu để trạng thái tùy thuộc dữ liệu cũ, tổng tiền có thể khác nhau giữa các lần chạy.

### 5.2. Không chuẩn bị thừa

Arrange quá nhiều có thể làm test chậm và khó hiểu. Ví dụ, test kiểm tra hàm tính tổng dòng hàng không cần tạo tài khoản, gọi API đăng nhập, tạo đơn và kết nối message broker.

Chỉ chuẩn bị dữ liệu và phụ thuộc có liên quan tới hành vi đang kiểm tra. Với test tích hợp hoặc end-to-end, có thể cần nhiều thành phần hơn, nhưng vẫn phải nêu rõ vì sao chúng cần thiết.

### 5.3. Fixture và factory

Fixture hoặc factory giúp tái sử dụng setup:

~~~python
@pytest.fixture
def active_customer():
    customer = create_customer(status="ACTIVE")
    yield customer
    delete_customer(customer.id)


@pytest.fixture
def available_product():
    product = create_product(
        status="ACTIVE",
        unit_price=100000,
        stock=5,
    )
    yield product
    delete_product(product.id)
~~~

Đây là mã minh họa theo phong cách pytest. Trong dự án thật, cleanup cần giới hạn theo owner/run ID và giữ lại dữ liệu nếu test thất bại cần điều tra.

Fixture giúp giảm lặp nhưng không nên che giấu trạng thái quan trọng. Khi đọc test, người đọc phải biết khách đang ACTIVE, sản phẩm có tồn kho 5 và giá là bao nhiêu. Có thể thể hiện thông tin qua tên fixture, tham số hoặc một phần setup ngắn ngay trong test.

### 5.4. Kiểm tra tiền điều kiện

Nếu setup có nhiều bước hoặc dùng dịch vụ ngoài, hãy xác minh điều kiện quan trọng trước Act:

~~~python
assert customer.status == "ACTIVE"
assert product.status == "ACTIVE"
assert product.stock == 5
~~~

Các assertion này xác nhận setup đã tạo đúng trạng thái. Nếu chúng thất bại, test chưa nên tiếp tục đánh giá hành vi đặt hàng. Nên phân loại là setup failure hoặc BLOCKED theo quy ước thay vì gán defect cho chức năng đặt hàng.

## 6. Act nên tập trung vào một hành vi

Một test tốt thường có một Act chính. Ví dụ:

~~~python
response = order_api.create_order(
    customer_id=customer.id,
    items=[{"sku": product.sku, "quantity": 2}],
    idempotency_key=request_id,
)
~~~

Hành động này thể hiện mục tiêu: tạo đơn với một yêu cầu xác định.

### 6.1. Khi nào một Act gồm nhiều dòng?

Act có thể gồm nhiều dòng nếu các dòng cùng tạo thành một hành vi không thể tách rời ở góc nhìn test:

- Mở một phiên giao dịch rồi commit.
- Điền form và nhấn gửi.
- Gửi request rồi chờ response tương ứng.
- Phát một message và đợi consumer hoàn tất trong deadline.

Điều quan trọng là người đọc vẫn nhận ra hành vi đang được kiểm tra.

### 6.2. Tránh nhiều hành vi độc lập trong một test

Ví dụ test làm đồng thời:

1. Tạo tài khoản.
2. Đổi mật khẩu.
3. Thêm sản phẩm.
4. Đặt hàng.
5. Hủy đơn.

Nếu test thất bại ở bước 5, không rõ lỗi nằm ở đổi mật khẩu, thêm giỏ, đặt hàng hay hủy đơn. Nên tách thành các test theo hành vi, hoặc tạo một scenario end-to-end có mục tiêu xuyên suốt và các điểm kiểm chứng rõ ràng nếu đó là yêu cầu kiểm thử luồng tích hợp.

### 6.3. Act không nên chứa assertion ngầm

Một helper tên create_order_and_verify_success vừa thực hiện thao tác vừa tự kiểm tra thành công. Khi dùng trong test khác, ranh giới Act/Assert bị ẩn. Có thể tách:

- create_order(...) chỉ thực hiện hành động và trả response.
- assert_order_created(...) kiểm tra trạng thái và dữ liệu.

Không phải mọi helper đều cần tách cứng, nhưng tên và trách nhiệm phải cho người đọc biết nó đang làm gì.

## 7. Assert theo nhiều mức kết quả

Assertion nên tập trung vào các cam kết cần thiết của test. Với test tạo đơn thành công, có thể chia:

### 7.1. Kết quả trực tiếp

~~~python
assert response.status_code == 201
assert response.body["orderId"]
~~~

Xác minh API chấp nhận yêu cầu và trả mã đơn.

### 7.2. Trạng thái nghiệp vụ

~~~python
order = order_api.get_order(response.body["orderId"])

assert order.status == "PENDING_PAYMENT"
assert order.customer_id == customer.id
assert len(order.items) == 1
assert order.items[0].sku == product.sku
assert order.items[0].quantity == 2
~~~

Xác minh đơn có trạng thái và nội dung mong đợi.

### 7.3. Quan hệ và side effect

~~~python
assert order.total == 200000
assert inventory_api.get_stock(product.sku) == 3
assert order_api.count_by_request_id(request_id) == 1
~~~

Xác minh tổng tiền, tồn kho và tính duy nhất theo request ID.

Các assertion cần có nguồn expected rõ. Nếu hệ thống dùng trạng thái giữ hàng thay vì trừ tồn kho ngay, assertion tồn kho phải phản ánh đúng quy tắc đó.

### 7.4. Không kiểm tra quá nhiều chi tiết nội bộ

Test có thể trở nên giòn nếu kiểm tra:

- Tên biến nội bộ.
- Thứ tự gọi private method không thuộc hợp đồng.
- Cấu trúc object trung gian không có ý nghĩa với người dùng hoặc caller.
- Chuỗi log thay đổi thường xuyên.

Ưu tiên kiểm tra hành vi quan sát được ở ranh giới phù hợp. Có thể kiểm tra nội bộ khi đó là mục tiêu của unit test hoặc khi thuộc tính nội bộ trực tiếp liên quan tới rủi ro.

## 8. AAA cho kiểm thử âm và ngoại lệ

Kiểm thử âm xác minh hệ thống từ chối đầu vào hoặc trạng thái không hợp lệ theo đúng cách.

Ví dụ khách đặt số lượng bằng 0:

~~~python
def test_order_rejects_zero_quantity(active_customer, available_product):
    # Arrange
    request_id = unique_request_id()
    initial_stock = available_product.stock

    # Act
    response = order_api.create_order(
        customer_id=active_customer.id,
        items=[{"sku": available_product.sku, "quantity": 0}],
        idempotency_key=request_id,
    )

    # Assert
    assert response.status_code == 400
    assert response.body["errorCode"] == "INVALID_QUANTITY"
    assert order_api.count_by_request_id(request_id) == 0
    assert inventory_api.get_stock(available_product.sku) == initial_stock
~~~

Test có ba phần:

- Arrange: chuẩn bị khách, sản phẩm và tồn kho ban đầu.
- Act: gửi request có quantity=0.
- Assert: xác minh lỗi đúng, không tạo đơn và không thay đổi tồn kho.

### 8.1. Kiểm tra exception trong unit test

~~~python
def test_quantity_validator_rejects_zero():
    # Arrange
    quantity = 0

    # Act + Assert
    with pytest.raises(ValueError, match="quantity must be positive"):
        validate_quantity(quantity)
~~~

Với một số framework, Act và Assert được viết cùng trong context manager vì exception là kết quả cần kiểm tra. Về tư duy, vẫn có thể phân biệt đầu vào được chuẩn bị, lời gọi gây hành vi và điều kiện xác minh ngoại lệ.

Không bắt mọi exception một cách quá rộng. Nếu test chỉ yêu cầu “có exception”, lỗi database hoặc lỗi lập trình ngoài dự kiến có thể làm test PASS giả. Hãy kiểm tra loại lỗi hoặc mã lỗi đúng theo hợp đồng.

## 9. AAA cho xử lý bất đồng bộ

Với event hoặc tác vụ nền, Act có thể hoàn tất trước khi trạng thái cuối xuất hiện. Assertion cần chờ điều kiện với deadline.

~~~python
def test_order_becomes_paid_after_payment_event():
    # Arrange
    order = create_order(status="PENDING_PAYMENT")
    payment_event = approved_payment_event(order.id)

    # Act
    event_bus.publish(payment_event)

    # Assert
    final_order = wait_until(
        lambda: order_api.get_order(order.id),
        predicate=lambda item: item.status == "PAID",
        timeout_seconds=30,
    )
    assert final_order.status == "PAID"
~~~

Đây là mã giả minh họa. Trong thực tế, cần xác định:

- Event đã được nhận hay chỉ mới publish?
- Correlation ID có khớp đơn không?
- Deadline 30 giây có căn cứ từ hợp đồng hoặc SLO không?
- Nếu quá deadline, test lưu trace và trạng thái trung gian nào?
- Cleanup có chờ consumer hoàn tất hoặc xử lý event còn tồn không?

Không dùng sleep(30) rồi kiểm tra một lần nếu có thể chờ theo điều kiện. Sleep cố định thường làm test chậm và không ổn định.

## 10. Given–When–Then và quan hệ với AAA

Given–When–Then (GWT) là cách mô tả kịch bản theo ngôn ngữ nghiệp vụ:

- **Given:** bối cảnh và điều kiện ban đầu.
- **When:** hành động.
- **Then:** kết quả mong đợi.

GWT gần tương ứng với AAA:

| GWT | AAA | Ý nghĩa |
| --- | --- | --- |
| Given | Arrange | Chuẩn bị trạng thái và dữ liệu. |
| When | Act | Thực hiện hành động cần kiểm tra. |
| Then | Assert | Xác minh kết quả. |

Ví dụ:

~~~gherkin
Scenario: Khách đặt hai sản phẩm khi tồn kho đủ
  Given khách hàng C-101 đang hoạt động
  And SKU-100 đang bán với tồn kho 5
  When khách đặt 2 đơn vị SKU-100
  Then hệ thống tạo một đơn hàng
  And đơn có tổng tiền 200000
  And tồn kho còn 3
~~~

GWT phù hợp để trao đổi với người nghiệp vụ và mô tả acceptance criteria. AAA thường được dùng để tổ chức mã test. Hai cách có thể bổ trợ: GWT diễn đạt kịch bản dễ hiểu, AAA giúp cấu trúc triển khai.

## 11. Tổ chức helper mà không che giấu AAA

Helper giúp giảm lặp, nhưng nếu tên quá chung hoặc ẩn nhiều hành vi, test sẽ khó đọc.

### 11.1. Helper có tên mô tả

Tên như an_active_customer_with_empty_cart() cho biết trạng thái được chuẩn bị. Tên setup_data() không cho biết dữ liệu nào được tạo.

Tương tự:

- submit_order(...) thể hiện Act.
- assert_order_contains_items(...) thể hiện Assert.
- create_customer(...) thể hiện setup.

### 11.2. Tránh helper làm quá nhiều việc

Helper như prepare_and_place_order_and_assert_success() gộp cả Arrange, Act và Assert. Điều này có thể tiện trong một số scenario, nhưng khó tái sử dụng cho test cần kiểm tra kết quả khác.

Ưu tiên helper có một trách nhiệm rõ. Nếu helper gộp nhiều phần vì đó là một thao tác nghiệp vụ dùng chung, hãy ghi tên và tài liệu đủ rõ để người đọc biết side effect.

### 11.3. Không biến test thành một danh sách helper vô nghĩa

Test sau khó hiểu:

~~~python
def test_order():
    a()
    b()
    c()
    d()
    e()
~~~

Nếu không biết helper làm gì, người đọc không thể nhận ra đâu là Arrange, Act và Assert. Có thể đổi tên:

~~~python
def test_order():
    customer = create_active_customer()
    product = create_available_product(stock=5)

    result = submit_order(customer, product, quantity=2)

    assert_order_was_created(result)
    assert_stock_is(product, 3)
~~~

Tên rõ làm lộ cấu trúc mà không cần nhiều comment.

## 12. Một test nên kiểm tra một hành vi hay một assertion?

“Một test kiểm tra một điều” là nguyên tắc hữu ích nhưng không nên hiểu máy móc thành “một test chỉ có đúng một assertion”.

Một test tạo đơn thành công có thể có nhiều assertion:

- Response thành công.
- Mã đơn tồn tại.
- Dòng hàng đúng.
- Tổng tiền đúng.
- Tồn kho thay đổi đúng.

Các assertion này cùng xác minh một hành vi nghiệp vụ là đặt hàng thành công.

Ngược lại, một test vừa xác minh đặt hàng, vừa xác minh đổi mật khẩu, vừa xác minh hoàn tiền có nhiều mục tiêu độc lập. Khi một phần thất bại, kết quả tổng khó diễn giải.

### 12.1. Dấu hiệu nên tách test

- Các assertion kiểm tra các hành vi không liên quan.
- Test có nhiều Act độc lập.
- Test cần nhiều tiền điều kiện khác nhau.
- Một assertion thất bại khiến phần còn lại không còn ý nghĩa.
- Test dài và khó xác định mục tiêu qua tên.
- Test khó chạy riêng hoặc khó tái hiện.

### 12.2. Dấu hiệu có thể giữ chung

- Nhiều assertion cùng xác minh một kết quả nghiệp vụ.
- Các bước tạo thành một scenario xuyên suốt cần được kiểm tra đầu-cuối.
- Việc tách làm mất điều kiện tương tác quan trọng.
- Test có thể đọc và chẩn đoán rõ ràng.

Hãy tối ưu khả năng hiểu và chẩn đoán, không tối ưu số lượng assertion.

## 13. Teardown và cleanup nằm ở đâu?

Teardown là phần giải phóng tài nguyên hoặc khôi phục trạng thái sau test. Trong cách viết AAA, teardown thường được quản lý bởi fixture, hook hoặc khối finally, không nhất thiết là phần thứ tư của test.

Ví dụ:

~~~python
resource = None
try:
    # Arrange
    resource = create_test_resource()

    # Act
    result = perform_action(resource)

    # Assert
    assert result.status == "COMPLETED"
finally:
    # Teardown
    if resource is not None:
        delete_test_resource(resource.id)
~~~

Cleanup phải:

- Chỉ tác động tài nguyên thuộc test/run.
- Được gọi cả khi assertion hoặc Act thất bại.
- Có thể chạy lặp an toàn khi phù hợp.
- Không xóa bằng chứng cần giữ để điều tra defect.
- Báo riêng lỗi cleanup, không che mất lỗi chính.

Với hệ thống bất đồng bộ hoặc nhiều dịch vụ, teardown có thể cần chờ xử lý xong hoặc thực hiện hành động bù trừ. Rollback một transaction không tự động hoàn tác side effect ở message broker hoặc dịch vụ ngoài.

## 14. Những anti-pattern trong cấu trúc test

| Anti-pattern | Vấn đề | Cách cải thiện |
| --- | --- | --- |
| Không phân biệt setup và hành động chính | Không rõ test đang kiểm tra thao tác nào | Tách Arrange và Act bằng dữ liệu/biến rõ. |
| Setup thực hiện luôn hành vi cần kiểm tra | Test chỉ kiểm tra trạng thái sau khi hành vi đã xảy ra | Chuyển hành động mục tiêu sang Act. |
| Arrange quá dài và tạo nhiều dữ liệu thừa | Test chậm, khó hiểu, nhiều phụ thuộc | Chỉ chuẩn bị dữ liệu cần thiết; dùng fixture có tên rõ. |
| Act gồm nhiều hành vi độc lập | Khó xác định nguyên nhân khi FAIL | Tách test hoặc xác định scenario xuyên suốt. |
| Assert chỉ kiểm tra response khác null | Bỏ sót dữ liệu hoặc trạng thái sai | Kiểm tra mã, nội dung, trạng thái và side effect quan trọng. |
| Expected lấy từ actual | Assertion không độc lập | Dùng oracle hoặc phép tính tham chiếu. |
| Helper ẩn toàn bộ AAA | Người đọc không biết helper tạo hoặc thay đổi gì | Đặt tên theo trách nhiệm, trả về dữ liệu rõ ràng. |
| Test phụ thuộc test trước | Kết quả thay đổi theo thứ tự chạy | Tự setup tiền điều kiện hoặc dùng fixture quản lý. |
| Không cleanup | Dữ liệu tích tụ và ảnh hưởng test sau | Thiết kế teardown cùng setup. |
| Cleanup chạy trước khi lưu evidence | Mất khả năng tái hiện | Capture evidence hoặc retain trước cleanup. |
| Assertion sau lỗi nền tảng vẫn tiếp tục | Kết quả dây chuyền không đáng tin | Dừng khi tiền điều kiện quan trọng không đạt. |
| Test bất đồng bộ dùng sleep cố định | Chậm hoặc flaky | Chờ điều kiện với deadline. |

## 15. Checklist rà soát một test theo AAA

### Arrange

- [ ] Dữ liệu và trạng thái ban đầu được xác định rõ.
- [ ] Tiền điều kiện quan trọng được xác minh.
- [ ] Không dùng dữ liệu còn sót từ test khác.
- [ ] Fixture/helper có tên mô tả và side effect rõ.
- [ ] Phụ thuộc được cấu hình theo đúng mục tiêu test.

### Act

- [ ] Hành động chính dễ nhận ra.
- [ ] Hành động đúng với mục tiêu và test basis.
- [ ] Không gộp nhiều hành vi độc lập nếu không cần thiết.
- [ ] Có ID hoặc correlation cần thiết để truy vết.

### Assert

- [ ] Expected result có oracle đáng tin cậy.
- [ ] Actual result được lấy từ điểm quan sát phù hợp.
- [ ] Assertion kiểm tra đủ mạnh nhưng không quá chặt.
- [ ] Có kiểm tra side effect hoặc trạng thái sau thao tác khi cần.
- [ ] Thông điệp lỗi giúp xác định expected và actual.

### Teardown và khả năng bảo trì

- [ ] Cleanup chỉ tác động tài nguyên của test/run.
- [ ] Cleanup chạy cả khi test thất bại.
- [ ] Bằng chứng cần điều tra được lưu trước khi dọn.
- [ ] Test chạy độc lập và không phụ thuộc thứ tự.
- [ ] Người khác có thể hiểu mục tiêu và tái hiện test.

## 16. Bài tập thực hành

### Bài tập 1 — Phân loại AAA

Một test có các bước: tạo tài khoản ACTIVE, tạo sản phẩm có tồn kho 5, gửi request đặt 2 sản phẩm, kiểm tra response 201, kiểm tra đơn có hai sản phẩm và tồn kho còn 3. Hãy phân loại từng bước.

**Gợi ý tự đối chiếu:** Tạo tài khoản và sản phẩm thuộc Arrange; gửi request là Act; kiểm tra response, nội dung đơn và tồn kho là Assert. Nếu có cleanup, đó là teardown sau test.

### Bài tập 2 — Tìm lỗi cấu trúc

Test gọi helper create_order_and_assert_success() trong phần Arrange, sau đó chỉ kiểm tra order.status == "PENDING_PAYMENT". Vì sao cấu trúc này có vấn đề?

**Gợi ý tự đối chiếu:** Helper đã thực hiện và có thể đã kiểm chứng hành vi tạo đơn trước Act. Test không thể hiện rõ thao tác mục tiêu. Tách helper tạo dữ liệu tiền điều kiện khỏi hàm submit order; hành động tạo đơn đặt ở Act và assertion ở Assert.

### Bài tập 3 — Một hay nhiều test?

Một test tạo đơn, hủy đơn, đổi mật khẩu và đăng nhập lại. Hãy đề xuất cách tách.

**Gợi ý tự đối chiếu:** Tạo các test riêng cho đặt đơn, hủy đơn, đổi mật khẩu và đăng nhập; mỗi test tự chuẩn bị trạng thái. Nếu mục tiêu là kiểm tra toàn bộ hành trình người dùng, giữ một scenario end-to-end riêng với tên, mục tiêu và điểm kiểm chứng xuyên suốt.

### Bài tập 4 — Assertion cho negative test

Khách gửi quantity=0. Hãy đề xuất các assertion để xác minh hệ thống từ chối đúng.

**Gợi ý tự đối chiếu:** Kiểm tra status/error code theo hợp đồng; không tạo đơn; tồn kho không đổi; không phát event tạo đơn hoặc giao dịch; thông báo lỗi phù hợp và không lộ dữ liệu nhạy cảm.

### Bài tập 5 — AAA cho xử lý bất đồng bộ

Sau khi phát event thanh toán, đơn chuyển từ PENDING_PAYMENT sang PAID trong tối đa 30 giây. Hãy mô tả Arrange, Act, Assert.

**Gợi ý tự đối chiếu:** Arrange tạo đơn PENDING_PAYMENT và event có correlation ID; Act publish event; Assert chờ trạng thái PAID với deadline 30 giây, xác minh event/transaction tương ứng và không tạo tác động trùng. Cleanup sau khi lưu bằng chứng.

## Ghi nhớ để áp dụng

Arrange tạo đúng điều kiện ban đầu; Act thực hiện hành vi cần kiểm tra; Assert đối chiếu actual result với expected result có căn cứ. Teardown giải phóng tài nguyên sau khi test kết thúc và phải được thiết kế cùng setup.

Một test tốt giúp người đọc nhìn thấy dữ liệu, hành động và bằng chứng theo trình tự tự nhiên. Giữ mục tiêu tập trung, đặt tên helper rõ, xác minh tiền điều kiện, kiểm tra side effect cần thiết và không che giấu lỗi bằng retry hoặc cleanup. Khi AAA được áp dụng nhất quán, test dễ đọc, dễ tái hiện và dễ chẩn đoán hơn.
