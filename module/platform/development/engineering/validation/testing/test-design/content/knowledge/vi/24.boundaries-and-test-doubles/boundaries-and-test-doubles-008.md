# Tách fixture khỏi kết quả mong đợi để tránh tự xác nhận

## Mục tiêu học tập

Sau bài học, bạn có thể phân biệt dữ liệu thiết lập (fixture) với kết quả mong đợi (expected result); nhận ra cách test tự xác nhận khi expected được lấy từ chính mã đang kiểm tra; thiết kế oracle độc lập với implementation; sử dụng factory, builder, stub, fake, mock và spy đúng vai trò; kiểm soát dữ liệu động và trạng thái dùng chung; và ghi rõ nguồn của expected result để test có thể truy vết về yêu cầu hoặc quy tắc nghiệp vụ.

## 1. Fixture và expected result giải quyết hai việc khác nhau

Một test đáng tin cậy cần có dữ liệu đầu vào, bối cảnh thực thi, hành động và cách xác định kết quả đúng. Trong đó, **fixture** và **expected result** có vai trò khác nhau.

- **Fixture** chuẩn bị bối cảnh để test có thể chạy: đối tượng, dữ liệu ban đầu, cấu hình, phụ thuộc, trạng thái database hoặc test double.
- **Expected result** mô tả điều phải xảy ra theo yêu cầu, hợp đồng, quy tắc nghiệp vụ hoặc invariant đã được xác nhận.
- **Actual result** là kết quả quan sát được sau khi gọi hệ thống đang kiểm tra.
- **Assertion** so sánh actual result với expected result hoặc kiểm tra một invariant có căn cứ.

Ví dụ, khi kiểm tra chức năng tính tổng đơn hàng, fixture có thể tạo giỏ hàng gồm hai sản phẩm, đơn giá 100, tỷ lệ giảm giá 10%. Expected result là 180 theo quy tắc tính giá. Test gọi chức năng tính tổng rồi so sánh kết quả với 180.

Fixture trả lời câu hỏi: **Test cần những dữ liệu và điều kiện ban đầu nào?**

Expected result trả lời câu hỏi: **Với dữ liệu và điều kiện đó, hành vi đúng phải là gì?**

Hai phần có thể nằm trong cùng một file hoặc cùng một bảng dữ liệu kiểm thử, nhưng nguồn gốc và trách nhiệm của chúng cần được phân biệt. Fixture không nên âm thầm dùng chính chức năng đang được kiểm tra để tính ra expected result.

## 2. Tự xác nhận là gì?

Một test tự xác nhận (self-confirming test) xảy ra khi test dùng chính implementation cần kiểm tra để tạo ra kết quả được xem là chuẩn. Khi implementation sai, expected cũng sai theo, vì vậy phép so sánh vẫn pass.

Ví dụ:

~~~python
def test_calculate_total(order):
    expected = order.calculate_total()
    actual = checkout_service.calculate_total(order)

    assert actual == expected
~~~

Nếu cả hai lời gọi dùng cùng một hàm hoặc cùng logic tính toán, test chỉ so sánh một kết quả với chính nó. Khi hàm tính sai, hai phía cùng sai và test vẫn pass.

Một dạng khác:

~~~python
def test_discounted_total(order):
    expected = pricing_service.calculate_total(order)
    actual = pricing_service.calculate_total(order)

    assert actual == expected
~~~

Assertion này không kiểm tra quy tắc giảm giá. Nó chỉ chứng minh cùng một lời gọi cho cùng kết quả trong cùng lần chạy.

Tự xác nhận cũng có thể xảy ra gián tiếp:
- Factory tạo fixture gọi hàm production để tính trường expected.
- Snapshot được sinh lại từ output hiện tại mỗi lần test chạy.
- Test đọc trạng thái sau hành động rồi dùng trạng thái đó làm expected.
- Test dùng cùng helper, cùng thuật toán hoặc cùng dữ liệu đã được biến đổi bởi implementation ở cả hai phía.
- Mock trả về một giá trị rồi test chỉ xác nhận hệ thống trả lại đúng object của mock, dù hợp đồng yêu cầu chuyển đổi hoặc cập nhật trạng thái khác.

Điểm chung là expected không có nguồn độc lập. Test không còn khả năng chỉ ra implementation đã vi phạm quy tắc nào.

## 3. Vì sao tách fixture khỏi expected result quan trọng?

### 3.1. Tránh lỗi bị lặp lại ở cả hai phía

Giả sử hàm production áp dụng giảm giá bằng phép cộng thay vì phép trừ. Nếu fixture dùng cùng hàm để tạo expected, test sẽ chấp nhận kết quả sai.

Khi expected được xác định độc lập từ yêu cầu, sai lệch mới lộ ra.

### 3.2. Làm rõ mục tiêu của test

Một fixture lớn có thể chứa hàng chục trường, nhưng test chỉ cần kiểm tra một hành vi. Nếu expected được tính rải rác trong fixture, người đọc khó biết assertion đang bảo vệ quy tắc nào.

Tách riêng giúp nhìn rõ:
- Dữ liệu nào tạo ra điều kiện kiểm thử.
- Quy tắc nào được kiểm tra.
- Giá trị nào là kết quả bắt buộc.
- Nguồn nào xác nhận giá trị đó.

### 3.3. Giảm phụ thuộc vào cách triển khai

Test nên bảo vệ hành vi được yêu cầu. Nếu expected lấy từ một helper nội bộ, khi helper thay đổi hoặc bị lỗi, test có thể cùng thay đổi theo implementation.

Expected độc lập giúp test tiếp tục kiểm tra hợp đồng khi code được refactor.

### 3.4. Tăng khả năng truy vết và xem xét

Reviewer có thể đối chiếu expected với yêu cầu, bảng quyết định, công thức nghiệp vụ hoặc ví dụ đã được chủ sở hữu xác nhận. Điều này giúp phân biệt test sai với sản phẩm sai.

### 3.5. Hỗ trợ mutation testing

Nếu một mutant thay đổi phép tính nhưng test vẫn pass, cần xem expected có được tạo từ cùng logic hay không. Tách fixture khỏi expected là một bước quan trọng để test có thể phát hiện các thay đổi có ý nghĩa.

## 4. Cấu trúc một test không tự xác nhận

Có thể dùng mẫu Arrange – Act – Assert:

1. **Arrange:** thiết lập fixture, dữ liệu ban đầu và test double.
2. **Act:** gọi đúng hành động cần kiểm tra.
3. **Assert:** so sánh kết quả quan sát với expected độc lập hoặc kiểm tra invariant đã xác định.

Ví dụ:

~~~python
from decimal import Decimal

def test_order_total_after_discount():
    # Arrange: dữ liệu đầu vào và điều kiện ban đầu
    order = {
        "unit_price": Decimal("100.00"),
        "quantity": 2,
        "discount_rate": Decimal("0.10"),
    }

    # Expected: xác định độc lập theo quy tắc nghiệp vụ
    expected_total = Decimal("180.00")

    # Act: gọi implementation cần kiểm tra
    actual_total = calculate_total(order)

    # Assert: đối chiếu kết quả thực tế với expected
    assert actual_total == expected_total
~~~

Expected được ghi rõ theo quy tắc: 100 × 2 × (1 − 0,10) = 180. Trong test thực tế, cần thống nhất quy tắc làm tròn và kiểu dữ liệu tiền tệ.

### 4.1. Có thể đặt input và expected trong cùng test case không?

Có. Tách biệt ở đây là tách biệt về **vai trò và nguồn gốc**, không bắt buộc phải đặt ở hai file khác nhau.

Ví dụ dùng tham số hóa:

~~~python
import pytest
from decimal import Decimal

@pytest.mark.parametrize(
    "unit_price, quantity, discount_rate, expected",
    [
        (Decimal("100.00"), 2, Decimal("0.10"), Decimal("180.00")),
        (Decimal("50.00"), 1, Decimal("0.00"), Decimal("50.00")),
        (Decimal("25.50"), 2, Decimal("0.20"), Decimal("40.80")),
    ],
)
def test_calculate_total(unit_price, quantity, discount_rate, expected):
    actual = calculate_total(unit_price, quantity, discount_rate)

    assert actual == expected
~~~

Các expected được viết từ ví dụ nghiệp vụ đã tính độc lập. Chúng không được sinh bằng cách gọi calculate_total trong quá trình chuẩn bị dữ liệu.

Với bộ test lớn, có thể lưu test vector trong file dữ liệu hoặc bảng riêng. Dù đặt ở đâu, cần biết ai xác nhận expected và dựa trên quy tắc nào.

## 5. Fixture nên làm gì và không nên làm gì?

Fixture tốt giúp chuẩn bị dữ liệu một cách dễ đọc, lặp lại và cô lập. Nó không nên che giấu hành vi cần kiểm tra hoặc tạo expected từ implementation.

### 5.1. Trách nhiệm phù hợp của fixture

Fixture có thể:
- Tạo đối tượng với giá trị ban đầu đã biết.
- Khởi tạo database test và seed dữ liệu.
- Cấu hình clock, timezone, locale hoặc environment.
- Tạo user có quyền cụ thể.
- Tạo repository hoặc client giả.
- Thiết lập trạng thái trước khi thực hiện hành động.
- Cung cấp dữ liệu đầu vào cố định.
- Dọn dẹp tài nguyên sau test.

### 5.2. Trách nhiệm không nên giao cho fixture

Không nên để fixture:
- Gọi chính hàm đang kiểm tra để tính expected.
- Chạy cùng thuật toán production để tạo dữ liệu chuẩn.
- Đọc kết quả sau hành động rồi lưu thành expected.
- Tự cập nhật snapshot từ output của test mà không có bước review.
- Che lỗi bằng cách bắt mọi exception.
- Thực hiện thêm hành động nghiệp vụ khiến test không rõ đang kiểm tra điều gì.

### 5.3. Factory và builder

Factory hoặc builder có thể tạo dữ liệu phức tạp với giá trị mặc định hợp lệ. Chúng hữu ích khi đối tượng có nhiều trường bắt buộc.

~~~python
def make_customer(customer_id="C-100", active=True):
    return Customer(
        customer_id=customer_id,
        active=active,
        email="customer@example.test",
    )
~~~

Factory trên tạo fixture. Nó không quyết định expected result của chức năng đang kiểm tra.

Một factory nguy hiểm hơn:

~~~python
def make_order_with_expected_total(items, discount):
    order = Order(items=items, discount=discount)
    expected = order.calculate_total()
    return order, expected
~~~

Nếu calculate_total là implementation đang được kiểm tra, expected đã bị phụ thuộc vào cùng logic. Test có thể pass khi hàm sai.

Cách tốt hơn là để factory chỉ tạo order, còn test vector cung cấp expected độc lập:

~~~python
def make_order(items, discount):
    return Order(items=items, discount=discount)

def test_order_total():
    order = make_order(
        items=[Item(price=Decimal("100.00"), quantity=2)],
        discount=Decimal("0.10"),
    )

    expected = Decimal("180.00")
    assert order.total() == expected
~~~

Nếu factory có tính toán hoặc chuẩn hóa dữ liệu, hãy xem xét liệu thao tác đó có làm thay đổi điều kiện mà test cần kiểm tra hay không. Với test validation, không để factory tự sửa dữ liệu sai thành dữ liệu hợp lệ trước khi gọi hệ thống.

## 6. Nguồn expected result độc lập

Expected result cần có căn cứ. Tùy loại hành vi, có thể dùng một hoặc kết hợp nhiều nguồn.

### 6.1. Yêu cầu và quy tắc nghiệp vụ

Đây là nguồn ưu tiên khi kiểm tra hành vi sản phẩm:
- Công thức tính tiền đã được xác nhận.
- Quy tắc giới hạn số lượng.
- Bảng quyết định quyền truy cập.
- Điều kiện chuyển trạng thái.
- Hợp đồng API.
- Quy tắc xử lý lỗi.
- Chính sách retry hoặc idempotency.

Ví dụ: yêu cầu nói tài khoản không hoạt động phải bị từ chối. Expected của test là trạng thái từ chối, bất kể implementation hiện tại đang trả gì.

### 6.2. Test vector đã được xác nhận

Một test vector là bộ input và expected result được xác định trước. Ví dụ:
- Đơn giá 100.
- Số lượng 2.
- Giảm giá 10%.
- Tổng mong đợi 180.

Test vector có thể được review và dùng lại ở unit test, integration test hoặc kiểm thử API.

### 6.3. Tính toán độc lập

Có thể tính expected bằng tay hoặc bằng cách khác với implementation. Cần tránh sao chép nguyên thuật toán production sang test.

Ví dụ, nếu implementation dùng thuật toán tối ưu để tính phân trang, expected có thể được xác định từ một tập dữ liệu nhỏ, cố định với thứ tự rõ ràng. Nếu expected dùng một hàm thư viện khác, cần xác nhận thư viện đó không chia sẻ cùng lỗi hoặc cùng giả định.

### 6.4. Reference model

Một reference model là mô hình đơn giản, độc lập, biểu diễn quy tắc cần đúng. Nó có thể dùng cho stateful testing hoặc property-based testing.

Ví dụ, kiểm tra ví điện tử có thể dùng một mô hình số dư đơn giản:
- Nạp 100 làm số dư tăng 100.
- Chuyển 30 làm số dư nguồn giảm 30 và đích tăng 30.
- Giao dịch bị từ chối không thay đổi số dư.

Model không nên gọi lại production service hoặc repository đang được kiểm tra. Cần giữ model đủ đơn giản để reviewer có thể kiểm tra tính đúng của nó.

### 6.5. Invariant và metamorphic relation

Khi không dễ biết chính xác output cho mọi input, có thể kiểm tra một invariant hoặc quan hệ giữa nhiều lần chạy.

Ví dụ:
- Tổng số dư của hai tài khoản được bảo toàn sau chuyển tiền không phí.
- Sắp xếp không làm thay đổi số phần tử.
- Thực hiện thao tác idempotent hai lần tạo cùng trạng thái như một lần.
- Parse rồi serialize giữ nguyên ý nghĩa dữ liệu.

Các quan hệ này cũng cần được xác định độc lập từ hợp đồng. Không được xây dựng invariant bằng cách gọi lại chính hàm cần kiểm tra ở cả hai phía.

### 6.6. Dữ liệu chuẩn đã được review

Golden file hoặc snapshot có thể làm expected result khi được tạo từ nguồn tin cậy và review. Cần biết:
- Ai tạo dữ liệu chuẩn.
- Tạo từ phiên bản hoặc quy tắc nào.
- Thay đổi nào được chấp nhận.
- Ai duyệt cập nhật.

Nếu test tự động ghi đè snapshot bằng output mới mỗi khi chạy, snapshot không còn là oracle độc lập.

## 7. Ví dụ: fixture tạo giỏ hàng và expected tổng tiền

Giả sử yêu cầu quy định:
- Mỗi sản phẩm có đơn giá và số lượng.
- Tổng trước giảm giá là tổng đơn giá nhân số lượng.
- Giảm giá 10% áp dụng trên tổng trước giảm giá.
- Không có thuế hoặc phí giao hàng trong ví dụ.

### 7.1. Cách viết tự xác nhận

~~~python
@pytest.fixture
def cart():
    return Cart(
        items=[
            Item(price=Decimal("100.00"), quantity=2),
        ],
        discount_rate=Decimal("0.10"),
    )

def test_cart_total(cart):
    expected = cart.total()
    actual = checkout_service.calculate_total(cart)

    assert actual == expected
~~~

Nếu cart.total() và checkout_service.calculate_total() dùng chung logic hoặc một trong hai gọi hàm còn lại, test không thể phát hiện sai công thức.

### 7.2. Cách tách fixture và expected

~~~python
@pytest.fixture
def cart():
    return Cart(
        items=[
            Item(price=Decimal("100.00"), quantity=2),
        ],
        discount_rate=Decimal("0.10"),
    )

def test_cart_total(cart):
    expected = Decimal("180.00")

    actual = checkout_service.calculate_total(cart)

    assert actual == expected
~~~

Fixture chỉ thiết lập giỏ hàng. Expected được xác định từ yêu cầu và phép tính độc lập.

### 7.3. Khi nào expected nên là bảng dữ liệu?

Nếu có nhiều trường hợp, dùng bảng test vector để thể hiện rõ quan hệ input và expected:

| Mã ca | Đơn giá | Số lượng | Giảm giá | Expected total |
|---|---:|---:|---:|---:|
| PRICE-01 | 100.00 | 2 | 10% | 180.00 |
| PRICE-02 | 50.00 | 1 | 0% | 50.00 |
| PRICE-03 | 25.50 | 2 | 20% | 40.80 |
| PRICE-04 | 100.00 | 1 | 100% | 0.00 |

Bảng này có thể trở thành nguồn cho parameterized test. Các giá trị expected phải được xác nhận theo chính sách tính giá, thuế và làm tròn đang áp dụng. Không sao chép output từ chương trình hiện tại rồi coi đó là chuẩn.

## 8. Fixture cho trạng thái ban đầu và expected trạng thái cuối

Với test thay đổi trạng thái, fixture thường tạo dữ liệu ban đầu. Expected mô tả trạng thái phải có sau hành động.

Ví dụ, chuyển 40 từ tài khoản A sang B:
- Ban đầu A có 200.
- Ban đầu B có 50.
- Không có phí.
- Kết quả đúng: A còn 160, B có 90.

### 8.1. Fixture chỉ tạo trạng thái đầu

~~~python
@pytest.fixture
def accounts(repository):
    source = repository.create_account("A", balance=Decimal("200.00"))
    target = repository.create_account("B", balance=Decimal("50.00"))

    return source.id, target.id
~~~

### 8.2. Test xác minh trạng thái cuối

~~~python
def test_transfer_updates_both_accounts(accounts, repository, transfer_service):
    source_id, target_id = accounts

    transfer_service.transfer(source_id, target_id, Decimal("40.00"))

    assert repository.get_balance(source_id) == Decimal("160.00")
    assert repository.get_balance(target_id) == Decimal("90.00")
~~~

Fixture không truy vấn kết quả sau giao dịch để tạo expected. Các số 160 và 90 đến từ trạng thái ban đầu đã biết cùng quy tắc chuyển tiền.

### 8.3. Khi trạng thái ban đầu là động

Đôi khi fixture tạo ID hoặc dữ liệu theo từng lần chạy. Có thể đọc trạng thái trước hành động để ghi nhận baseline, nhưng không dùng trạng thái sau hành động làm expected.

~~~python
def test_transfer_preserves_total(accounts, repository, transfer_service):
    source_id, target_id = accounts

    source_before = repository.get_balance(source_id)
    target_before = repository.get_balance(target_id)

    transfer_service.transfer(source_id, target_id, Decimal("40.00"))

    source_after = repository.get_balance(source_id)
    target_after = repository.get_balance(target_id)

    assert source_after == source_before - Decimal("40.00")
    assert target_after == target_before + Decimal("40.00")
    assert source_after + target_after == source_before + target_before
~~~

Cách này phù hợp khi baseline được đọc trước hành động từ dữ liệu setup độc lập. Cần xác nhận các giá trị trước hành động không bị thay đổi bởi một thao tác khác hoặc test chạy song song.

## 9. Tách test double khỏi expected result

Test double là đối tượng thay thế một phụ thuộc trong test. Các dạng thường gặp gồm:
- **Dummy:** đối tượng được truyền vào nhưng không dùng tới.
- **Stub:** trả về dữ liệu được cấu hình sẵn.
- **Fake:** triển khai đơn giản có hành vi thật ở mức phù hợp, ví dụ repository lưu dữ liệu trong bộ nhớ.
- **Mock:** cho phép xác minh tương tác hoặc lời gọi.
- **Spy:** ghi nhận tương tác trong khi có thể chuyển tiếp hành vi.

Test double giúp cô lập ranh giới. Nó không tự động trở thành nguồn expected result cho hành vi của hệ thống đang kiểm tra.

### 9.1. Stub mô phỏng phản hồi của phụ thuộc

Ví dụ, checkout service gọi payment gateway. Stub có thể trả về kết quả thanh toán đã được cấu hình:

~~~python
@pytest.fixture
def payment_gateway():
    gateway = Mock()
    gateway.charge.return_value = PaymentResult(
        approved=True,
        transaction_id="TX-100",
    )
    return gateway
~~~

Test cần kiểm tra hành vi của checkout service theo hợp đồng:

~~~python
def test_approved_payment_marks_order_paid(payment_gateway, order_repository):
    service = CheckoutService(payment_gateway, order_repository)

    result = service.checkout(order_id="O-100")

    assert result.status == "PAID"
    assert order_repository.get("O-100").status == "PAID"
    payment_gateway.charge.assert_called_once()
~~~

Stub quy định điều kiện từ phụ thuộc: payment gateway chấp thuận thanh toán. Expected của checkout service là đơn chuyển sang PAID theo quy tắc nghiệp vụ. Không chỉ so sánh result với object do stub trả về.

### 9.2. Mock xác minh tương tác, không thay thế expected nghiệp vụ

Nếu hợp đồng quy định gateway phải được gọi đúng một lần với số tiền và currency cụ thể, có thể kiểm tra:

~~~python
payment_gateway.charge.assert_called_once_with(
    amount=Decimal("180.00"),
    currency="VND",
)
~~~

Assertion này kiểm tra tương tác ở ranh giới. Nó không thay thế kiểm tra trạng thái đơn, mã giao dịch hoặc kết quả xử lý sau khi gateway phản hồi.

Không nên thêm assertion về mọi lời gọi nội bộ. Chỉ xác minh tương tác có ý nghĩa với hợp đồng hoặc ranh giới đang kiểm tra.

### 9.3. Fake repository cần có oracle độc lập

Một fake repository có thể lưu account trong dictionary để test service. Test có thể truy vấn fake sau hành động và so sánh với số dư mong đợi đã biết.

Tuy nhiên:
- Fake phải tuân thủ hợp đồng repository ở mức cần thiết.
- Fake không nên gọi production repository để tạo expected.
- Nếu đang kiểm tra tính đúng của SQL hoặc transaction trong repository, fake không đủ; cần integration test với database phù hợp.
- Kết quả truy vấn fake là actual state, không tự động là expected.

### 9.4. Phân biệt stub output và expected output

Giả sử stub trả về trạng thái APPROVED. Hệ thống cần:
- Lưu transaction ID.
- Chuyển đơn sang PAID.
- Phát đúng một event OrderPaid.

Expected của test là các hậu quả đó. Stub chỉ cung cấp một điều kiện đầu vào từ biên tích hợp. Nếu test chỉ assert result.payment == stub_result, có thể bỏ sót lỗi không cập nhật đơn hoặc phát event.

## 10. Dữ liệu động và tính xác định của test

Fixture thường tạo dữ liệu có ID, thời gian hoặc giá trị ngẫu nhiên. Dữ liệu động không xấu, nhưng expected cần được xác định theo cách không phụ thuộc vào output sai.

### 10.1. Thời gian

Không dùng thời gian hiện tại ở nhiều nơi trong test nếu chức năng phụ thuộc vào deadline hoặc ngày hết hạn.

Cách tốt hơn là tiêm clock hoặc đóng băng thời gian:

~~~python
@pytest.fixture
def fixed_clock():
    return FrozenClock("2026-12-10T09:00:00Z")

def test_token_expires_after_ttl(fixed_clock):
    token = create_token(clock=fixed_clock, ttl_seconds=300)

    assert token.expires_at == "2026-12-10T09:05:00Z"
~~~

Expected được tính từ thời điểm cố định và TTL theo hợp đồng. Không đọc token.expires_at rồi cộng thêm 300 để tạo expected cho chính trường đó.

### 10.2. ID ngẫu nhiên

Nếu ID được tạo ngẫu nhiên:
- Tiêm ID generator giả để có giá trị xác định khi cần kiểm tra ID cụ thể.
- Nếu ID không phải nội dung hợp đồng, kiểm tra định dạng, tính duy nhất hoặc quan hệ tham chiếu.
- Không lấy ID actual làm expected cho một assertion đang cần xác minh cách sinh ID.

Ví dụ, nếu yêu cầu chỉ cần ID không rỗng và duy nhất, hãy kiểm tra đúng các thuộc tính đó. Nếu yêu cầu có prefix hoặc định dạng, dùng giá trị cụ thể theo hợp đồng.

### 10.3. Dữ liệu ngẫu nhiên

Nếu generator tạo dữ liệu ngẫu nhiên:
- Lưu seed hoặc dữ liệu thực tế gây lỗi.
- Tách dữ liệu đầu vào khỏi expected.
- Dùng property hoặc invariant độc lập khi không thể liệt kê expected cho mọi giá trị.
- Giới hạn miền và kiểm soát phân phối.
- Khi lỗi xuất hiện, lưu một test vector cố định để tái hiện.

Không dùng generator production để tạo expected của chính test đang kiểm tra generator đó.

### 10.4. Số thực và tiền tệ

Số thực dấu phẩy động có sai số biểu diễn. Expected cần theo chính sách độ chính xác đã định.

Với tiền:
- Ưu tiên Decimal hoặc số nguyên theo đơn vị nhỏ nhất.
- Quy định rõ thời điểm làm tròn.
- Ghi rõ scale và currency.
- Không dùng tolerance quá rộng để che sai lệch.
- Expected phải được tính theo quy tắc đã xác nhận, không theo kết quả hiện tại.

### 10.5. Locale và timezone

Fixture nên cấu hình locale/timezone rõ ràng khi chức năng phụ thuộc vào chúng. Expected cần ghi rõ định dạng, múi giờ và quy tắc chuyển đổi. Không để máy chạy test tự quyết định định dạng ngày hoặc số mà test không kiểm soát.

## 11. Fixture database và tính cô lập

Fixture database thường tạo dữ liệu trước test và rollback hoặc xóa dữ liệu sau test. Cần bảo đảm expected không được đọc từ trạng thái đã bị hành động cần kiểm tra thay đổi.

### 11.1. Tạo trạng thái ban đầu có thể biết

Ví dụ:
- Tạo khách hàng C-100.
- Tạo sản phẩm A-1 với tồn kho 10.
- Tạo đơn ở trạng thái PENDING.
- Không có giao dịch thanh toán trước đó.

Expected sau hành động cần đến từ quy tắc:
- Khi giữ 2 sản phẩm, tồn kho còn 8.
- Khi thanh toán thành công, đơn chuyển sang PAID.
- Khi thanh toán thất bại, đơn vẫn PENDING và tồn kho được khôi phục nếu hợp đồng quy định.

### 11.2. Không lấy trạng thái sau thao tác làm expected

Mẫu sai:

~~~python
def test_reserve_inventory(inventory_fixture, inventory_service):
    inventory_service.reserve("A-1", 2)
    expected = inventory_fixture.get_stock("A-1")

    assert inventory_fixture.get_stock("A-1") == expected
~~~

Test chỉ so sánh trạng thái với chính nó. Nó không kiểm tra tồn kho đã giảm đúng hay chưa.

Mẫu tốt:

~~~python
def test_reserve_inventory(inventory_fixture, inventory_service):
    inventory_service.reserve("A-1", 2)

    assert inventory_fixture.get_stock("A-1") == 8
~~~

Fixture đã tạo tồn kho ban đầu là 10. Expected 8 đến từ quy tắc giữ 2 đơn vị.

### 11.3. Cô lập giữa các test

Nếu test dùng chung database hoặc fixture có scope quá rộng, một test có thể làm thay đổi dữ liệu mà test khác dựa vào. Điều này tạo ra test phụ thuộc thứ tự và expected khó tin cậy.

Nên:
- Reset dữ liệu hoặc rollback transaction theo chiến lược phù hợp.
- Dùng ID riêng cho từng test.
- Tránh fixture mutable dùng chung ngoài chủ đích.
- Dọn queue, cache, file và tài nguyên phụ thuộc.
- Không dùng dữ liệu production có thể thay đổi.
- Kiểm tra test chạy độc lập và chạy theo thứ tự khác nhau.

## 12. Golden file và snapshot testing

Golden file hoặc snapshot lưu output chuẩn để so sánh trong các lần chạy sau. Chúng hữu ích khi output lớn, có cấu trúc hoặc khó viết assertion từng trường.

Tuy nhiên, snapshot có thể trở thành self-confirming nếu công cụ tự cập nhật nó theo output mới mà không có review.

Quy trình an toàn hơn:
1. Tạo snapshot từ nguồn hoặc phiên bản đã được xác nhận.
2. Review nội dung ban đầu.
3. Test so sánh output hiện tại với snapshot đã lưu.
4. Khi snapshot thay đổi, xem diff và xác định thay đổi có đúng theo yêu cầu không.
5. Chỉ cập nhật snapshot sau khi người chịu trách nhiệm duyệt.
6. Ghi liên kết tới yêu cầu hoặc thay đổi giải thích vì sao expected mới hợp lệ.

Không chấp nhận snapshot update chỉ vì test đang đỏ. Test đỏ có thể là bằng chứng regression.

Với snapshot lớn, nên bổ sung assertion trọng điểm cho các trường nghiệp vụ quan trọng để reviewer không phải dựa vào một diff dài.

## 13. Tránh sao chép implementation trong expected

Một expected được tính bằng code không tự động là sai. Vấn đề là mức độ độc lập của cách tính.

### 13.1. Sao chép cùng thuật toán

Nếu production và test cùng dùng một công thức, cùng thứ tự phép toán và cùng cách làm tròn, cùng một lỗi có thể xuất hiện ở cả hai.

Ví dụ, production dùng hàm helper calculate_discount để tạo tổng. Test cũng gọi calculate_discount để tạo expected. Đây là vòng phụ thuộc.

### 13.2. Dùng cách tính độc lập

Có thể:
- Dùng test vector đã được xác nhận.
- Tính thủ công với dữ liệu nhỏ.
- Dùng reference model đơn giản.
- Kiểm tra invariant bổ sung.
- Dùng implementation tham chiếu độc lập đã được review.
- Đối chiếu với ví dụ chính thức hoặc kết quả đã được chủ sở hữu nghiệp vụ xác nhận.

Cần kiểm tra oracle độc lập có cùng đơn vị, độ chính xác, quy tắc làm tròn và miền áp dụng với hợp đồng hay không.

### 13.3. Cẩn trọng với thư viện tham chiếu

Dùng thư viện khác để tạo expected có thể tốt nếu implementation độc lập. Nhưng nếu cả hai thư viện có cùng giả định hoặc cùng lỗi trong trường hợp đặc biệt, test vẫn có thể bỏ sót.

Với chức năng rủi ro cao, kết hợp nhiều nguồn:
- Test vector đã được xác nhận.
- Invariant.
- Boundary cases.
- Kết quả từ reference model.
- Review của chuyên gia nghiệp vụ.

## 14. Thiết kế test case có truy vết

Một test case nên giúp reviewer trả lời được: test đang kiểm tra yêu cầu nào, fixture tạo điều kiện gì, expected đến từ đâu và assertion xác minh điều gì.

Có thể dùng cấu trúc:

| Trường | Nội dung |
|---|---|
| Test ID | Mã test duy nhất |
| Requirement ID | Yêu cầu hoặc quy tắc được bảo vệ |
| Preconditions | Trạng thái ban đầu |
| Fixture | Dữ liệu và phụ thuộc được chuẩn bị |
| Input | Tham số hoặc hành động |
| Expected result | Kết quả theo hợp đồng |
| Expected source | Nguồn xác nhận expected |
| Assertion | Cách so sánh actual với expected |
| Evidence | Log, report hoặc liên kết defect nếu có |

Ví dụ:

| Trường | Giá trị |
|---|---|
| Test ID | TC-PRICE-01 |
| Requirement ID | REQ-PRICE-04 |
| Preconditions | Giỏ hàng có một mặt hàng, giá 100, số lượng 2 |
| Fixture | Giỏ hàng và discount rate 10% |
| Input | Tính tổng đơn hàng |
| Expected result | 180.00 |
| Expected source | Quy tắc tổng = giá × số lượng × (1 − discount), đã xác nhận |
| Assertion | Tổng actual bằng Decimal("180.00") |
| Evidence | Báo cáo test và commit |

Nếu test được sinh từ test vector, nên giữ ID của vector hoặc nguồn dữ liệu để truy ngược khi expected thay đổi.

## 15. Ví dụ: test double ở biên thanh toán

Giả sử checkout service có trách nhiệm:
- Gửi yêu cầu thanh toán tới gateway.
- Nếu gateway chấp thuận, chuyển đơn sang PAID.
- Lưu transaction ID.
- Phát đúng một event OrderPaid.
- Nếu gateway từ chối, đơn không chuyển sang PAID.

Fixture chuẩn bị:
- Một đơn PENDING có tổng tiền 180.00.
- Một payment gateway stub.
- Một repository và event recorder phù hợp.

### 15.1. Trường hợp gateway chấp thuận

~~~python
def test_approved_payment_marks_order_paid(
    pending_order,
    payment_gateway,
    order_repository,
    event_recorder,
):
    payment_gateway.charge.return_value = PaymentResult(
        approved=True,
        transaction_id="TX-100",
    )

    service = CheckoutService(
        payment_gateway,
        order_repository,
        event_recorder,
    )

    result = service.pay(pending_order.id)

    assert result.status == "PAID"
    assert order_repository.get(pending_order.id).status == "PAID"
    assert order_repository.get(pending_order.id).transaction_id == "TX-100"
    assert event_recorder.count("OrderPaid") == 1
~~~

Stub thiết lập phản hồi của gateway. Expected trạng thái PAID, transaction ID và một event được xác định từ hợp đồng checkout.

### 15.2. Trường hợp gateway từ chối

~~~python
def test_declined_payment_keeps_order_pending(
    pending_order,
    payment_gateway,
    order_repository,
    event_recorder,
):
    payment_gateway.charge.return_value = PaymentResult(
        approved=False,
        transaction_id=None,
    )

    service = CheckoutService(
        payment_gateway,
        order_repository,
        event_recorder,
    )

    result = service.pay(pending_order.id)

    assert result.status == "PAYMENT_DECLINED"
    assert order_repository.get(pending_order.id).status == "PENDING"
    assert event_recorder.count("OrderPaid") == 0
~~~

Test này kiểm tra một hậu quả quan trọng: gateway từ chối thì đơn không được đánh dấu PAID và không phát event thành công.

Nếu fixture tự tạo expected bằng cách gọi service.pay hoặc đọc trạng thái sau hành động để xác định expected, test sẽ tự xác nhận và mất khả năng phát hiện lỗi.

## 16. Checklist rà soát test có nguy cơ tự xác nhận

Với mỗi test, hãy kiểm tra:

### Fixture
- Fixture chỉ thiết lập dữ liệu, trạng thái và phụ thuộc cần thiết.
- Factory/builder không gọi implementation đang được kiểm tra để tạo expected.
- Dữ liệu đầu vào không bị tự động sửa thành hợp lệ ngoài mục tiêu test.
- Fixture có tên và phạm vi rõ ràng.
- Trạng thái được reset giữa các test.

### Expected result
- Expected có nguồn từ yêu cầu, hợp đồng, invariant hoặc test vector đã review.
- Expected không được lấy từ output actual.
- Expected không dùng cùng helper hoặc cùng thuật toán production nếu có nguy cơ lặp lỗi.
- Quy tắc làm tròn, đơn vị, timezone và định dạng được nêu rõ.
- Expected động có cách xác định độc lập và có thể tái lập.

### Test double
- Stub chỉ cung cấp phản hồi đầu vào từ biên phụ thuộc.
- Mock chỉ xác minh tương tác thuộc hợp đồng.
- Fake không được nhầm với implementation thật nếu repository đang là đối tượng cần kiểm tra.
- Assertion kiểm tra kết quả nghiệp vụ ngoài việc mock đã được gọi.
- Test double không tự tạo expected từ actual.

### Assertion và truy vết
- Test có mục tiêu và assertion liên quan trực tiếp.
- Actual được lấy sau hành động.
- Expected được xác định độc lập.
- Test có thể phát hiện một mutant có ý nghĩa.
- Test ID liên kết tới requirement ID và nguồn expected.
- Snapshot hoặc golden file có review khi cập nhật.

## 17. Những sai lầm thường gặp

- **Fixture tính expected bằng hàm production:** cùng một lỗi có thể xuất hiện ở hai phía. Hãy giữ fixture làm nhiệm vụ setup và xác định expected độc lập.
- **Đọc trạng thái sau hành động rồi coi là expected:** test chỉ xác nhận chính output của nó. Hãy so với giá trị hoặc invariant đã xác định.
- **Dùng cùng helper trong production và test:** test có thể lặp lại bug của helper. Hãy dùng test vector hoặc reference model độc lập.
- **Snapshot tự cập nhật không review:** regression có thể được ghi đè thành chuẩn mới. Hãy review diff và nguồn thay đổi.
- **Factory sửa dữ liệu đầu vào:** test validation có thể không còn kiểm tra dữ liệu sai. Hãy tạo raw input khi cần.
- **Mock trả kết quả rồi test so sánh nguyên object:** có thể bỏ qua logic chuyển trạng thái hoặc tác động phụ của service. Hãy assert hậu điều kiện theo hợp đồng.
- **Mock mọi phụ thuộc:** test có thể chỉ kiểm tra một hệ thống giả lập. Chọn đúng ranh giới và bổ sung integration test khi cần.
- **Dùng expected quá chung:** test vẫn pass với sai lệch quan trọng. Hãy xác định giá trị, trạng thái hoặc quan hệ cụ thể.
- **Expected không có nguồn:** reviewer không biết căn cứ nào xác nhận. Hãy liên kết requirement hoặc quy tắc.
- **Dữ liệu động không kiểm soát:** thời gian, ID, locale hoặc seed làm test không ổn định. Hãy tiêm clock, generator và cấu hình cố định.
- **Dùng float cho tiền mà không xác định độ chính xác:** sai số có thể làm expected mơ hồ. Hãy dùng Decimal hoặc đơn vị nhỏ nhất và quy tắc làm tròn.
- **Fixture dùng chung bị thay đổi:** test phụ thuộc thứ tự. Hãy cô lập và reset trạng thái.

## 18. Quy trình thực hành khi sửa một test tự xác nhận

1. Đọc yêu cầu và xác định hành vi cần kiểm tra.
2. Tìm fixture, factory, builder và test double được sử dụng.
3. Theo dấu cách expected result được tạo.
4. Kiểm tra expected có gọi hoặc phụ thuộc implementation đang test không.
5. Xác định nguồn expected độc lập.
6. Chỉnh fixture để chỉ thiết lập dữ liệu và bối cảnh.
7. Viết expected rõ ràng hoặc reference model độc lập.
8. Giữ test double ở đúng ranh giới.
9. Chạy test trên mã gốc và kiểm tra assertion có thất bại khi tạo sai lệch mục tiêu.
10. Chạy mutation testing khi phù hợp để kiểm tra sức phát hiện.
11. Kiểm tra test độc lập, reset dữ liệu và tính tái lập.
12. Ghi requirement ID, test ID và nguồn expected.

Không cần tạo một expected phức tạp cho mọi test. Với ví dụ nhỏ, một literal được xác nhận thường dễ review hơn một công thức dài. Với miền dữ liệu rộng, invariant hoặc reference model có thể phù hợp hơn, miễn là oracle độc lập và được kiểm chứng.

## 19. Nguyên tắc thực hành

Fixture tạo điều kiện để hành động được kiểm tra có thể chạy. Expected result mô tả điều đúng phải xảy ra theo yêu cầu. Khi một phần vừa tạo dữ liệu, vừa gọi implementation, vừa tự tính expected, test có nguy cơ xác nhận chính kết quả của nó.

Hãy làm rõ nguồn của từng phần: fixture đến từ trạng thái ban đầu nào, test double mô phỏng phụ thuộc nào, expected được xác nhận theo quy tắc nào và assertion quan sát hành vi ở đâu. Dùng test vector rõ ràng cho trường hợp cụ thể, reference model hoặc invariant độc lập cho miền rộng, và mutation testing để tìm những thay đổi mà bộ test chưa phát hiện. Cách tổ chức này giúp test dễ đọc, dễ review, ít phụ thuộc vào implementation và truy vết được tới yêu cầu nghiệp vụ.
