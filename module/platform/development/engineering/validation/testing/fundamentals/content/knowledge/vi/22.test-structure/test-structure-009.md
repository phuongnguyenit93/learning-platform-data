# Tránh logic điều kiện phức tạp che khuất điều đang kiểm chứng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện logic điều kiện trong test làm người đọc khó thấy mục tiêu và kết quả mong đợi.
2. Phân biệt logic nghiệp vụ của sản phẩm với logic điều khiển test.
3. Chuyển các nhánh test phức tạp thành test case riêng, dữ liệu tham số hóa hoặc bảng quyết định dễ đọc.
4. Viết expected result độc lập, tránh để kết quả thực tế quyết định assertion nào sẽ chạy.
5. Tổ chức helper, fixture, vòng lặp và xử lý ngoại lệ sao cho không che giấu hành vi đang kiểm tra.
6. Xác định khi nào điều kiện trong test là cần thiết và cách giới hạn độ phức tạp của nó.
7. Rà soát test để cải thiện khả năng đọc, chẩn đoán và bảo trì mà vẫn giữ độ bao phủ cần thiết.

## 1. Vì sao logic điều kiện trong test có thể che khuất mục tiêu?

Test là tài liệu thực thi mô tả một hành vi cần xác minh. Khi đọc test, người khác nên hiểu nhanh:

- Tình huống nào đang được kiểm tra?
- Dữ liệu và trạng thái ban đầu là gì?
- Hành động nào được thực hiện?
- Kết quả nào được mong đợi?
- Nếu test thất bại, điều kiện nào đã sai?

Nếu test chứa nhiều nhánh **if/else**, vòng lặp có điều kiện, biểu thức lồng nhau hoặc helper tự chọn expected result theo actual result, người đọc phải phân tích logic của test trước khi hiểu hành vi sản phẩm. Test dần trở thành một chương trình thứ hai có quy tắc riêng, thay vì một mô tả rõ ràng về tình huống cần kiểm tra.

Ví dụ, một test đặt hàng có thể tự tính giảm giá bằng nhiều nhánh:

~~~python
if customer.is_member:
    if cart.subtotal >= 200000:
        expected_discount = cart.subtotal * 0.10
    else:
        expected_discount = 0
else:
    if cart.has_coupon:
        expected_discount = calculate_coupon_discount(cart)
    else:
        expected_discount = 0
~~~

Đoạn code có thể chạy được, nhưng người đọc phải tự giải mã bốn tổ hợp điều kiện. Nếu logic này sao chép quy tắc từ sản phẩm, test có nguy cơ lặp lại cùng sai sót. Khi expected result được tính sai, assertion vẫn có thể PASS vì test và implementation cùng dùng một cách hiểu sai.

Một test rõ ràng nên làm lộ tình huống cụ thể và kết quả kỳ vọng. Các trường hợp khác nhau nên được thể hiện thành các test case có tên hoặc dữ liệu tham số hóa, thay vì ẩn trong một nhánh dài.

## 2. Những dạng logic điều kiện thường gây khó đọc

Không phải mọi câu lệnh điều kiện đều xấu. Một điều kiện đơn giản có thể cần thiết để kiểm tra ngoại lệ, dữ liệu tùy chọn hoặc một thuộc tính của tập kết quả. Vấn đề xuất hiện khi logic điều khiển test trở nên khó hiểu hơn hành vi đang được kiểm tra.

### 2.1. Nhiều nhánh lồng nhau

~~~python
if customer.active:
    if customer.verified:
        if product.available:
            if payment_method.enabled:
                result = place_order()
~~~

Người đọc phải lần theo nhiều tiền điều kiện mới thấy được hành động. Nếu các tổ hợp này là những tình huống nghiệp vụ khác nhau, hãy tạo test riêng cho từng tình huống quan trọng. Nếu chúng chỉ là tiền điều kiện chung, đưa vào fixture hoặc hàm chuẩn bị có tên mô tả.

### 2.2. Expected result được chọn bằng actual result

~~~python
actual = calculate_fee(order)
if actual == 0:
    assert actual >= 0
else:
    assert actual > 0
~~~

Assertion ở đây gần như luôn chấp nhận chính kết quả mà implementation vừa tạo ra. Test không có expected result độc lập nên khó phát hiện lỗi tính phí.

Hãy xác định expected từ quy tắc đã phê duyệt, dữ liệu chuẩn hoặc phép tính độc lập rồi so sánh actual với expected.

### 2.3. Điều kiện làm thay đổi assertion

~~~python
if response.status_code >= 400:
    assert "error" in response.body
else:
    assert response.body.get("orderId")
~~~

Đoạn này có thể hợp lý nếu test đang xác minh nhiều loại response. Nhưng nếu mục tiêu là “đặt hàng thành công”, nhánh lỗi làm test có thể PASS dù sản phẩm trả lỗi. Tên test và điều kiện mong đợi không còn khớp nhau.

Tách test thành “đặt hàng thành công” và “từ chối yêu cầu không hợp lệ”, mỗi test có expected result rõ ràng.

### 2.4. Vòng lặp có điều kiện bỏ qua dữ liệu

~~~python
for item in response.items:
    if item.status != "ACTIVE":
        continue
    assert item.price > 0
~~~

Nếu mục tiêu là mọi sản phẩm trong kết quả phải ACTIVE, lệnh continue đã bỏ qua chính những phần tử vi phạm. Test có thể PASS dù response chứa sản phẩm không hợp lệ.

Hãy kiểm tra điều kiện trước, sau đó assert trực tiếp cho mọi phần tử. Chỉ bỏ qua phần tử khi yêu cầu nói rõ nó nằm ngoài phạm vi và lý do được thể hiện trong tên hoặc dữ liệu test.

### 2.5. Helper có nhiều nhánh ẩn

Một helper tên create_order() có thể tự đăng nhập, chọn phương thức thanh toán, áp dụng mã giảm, tạo đơn và retry nếu lỗi. Khi test gọi helper, người đọc không biết những hành vi nào đã xảy ra.

Helper nên có trách nhiệm rõ và tên mô tả. Những lựa chọn ảnh hưởng tới hành vi cần được truyền thành tham số tường minh hoặc thể hiện trong test case riêng.

## 3. Phân biệt logic của sản phẩm với logic của test

Sản phẩm cần logic điều kiện để thực hiện nghiệp vụ. Test cần dữ liệu và assertion để xác minh logic đó. Không nên sao chép toàn bộ thuật toán của sản phẩm vào phần test.

| Logic sản phẩm | Vai trò trong test |
| --- | --- |
| Quyết định khách có đủ điều kiện giảm giá | Chọn dữ liệu đại diện cho từng trường hợp và xác định expected result từ quy tắc độc lập. |
| Chọn phí giao theo khu vực | Dùng bảng phí đã phê duyệt để tính expected. |
| Chuyển trạng thái đơn hàng | Chuẩn bị trạng thái ban đầu, thực hiện một chuyển trạng thái và kiểm tra trạng thái cuối. |
| Phân quyền truy cập | Chuẩn bị vai trò cụ thể và xác minh cho phép hoặc từ chối theo ma trận quyền. |
| Retry khi phụ thuộc timeout | Tạo điều kiện timeout có kiểm soát và kiểm tra số lần thử cùng kết quả cuối. |

### 3.1. Không tái triển khai thuật toán trong test

Nếu test cần kiểm tra thuật toán tính phí, không nên chép nguyên thuật toán tính phí vào một hàm helper rồi dùng helper đó làm expected. Hai phần có thể mắc cùng một lỗi.

Thay vào đó:

- Dùng một tập dữ liệu đầu vào và kết quả chuẩn đã được xác nhận.
- Tính expected bằng công thức độc lập, đơn giản và có căn cứ.
- Kiểm tra các bất biến hoặc quan hệ đã được phê duyệt.
- Dùng chuyên gia hoặc nguồn tham chiếu khi không thể tính kết quả duy nhất.

Với test cần xác minh một tổ hợp lớn, bảng quyết định hoặc dữ liệu tham số hóa thường dễ kiểm tra hơn một thuật toán expected phức tạp.

### 3.2. Test cũng là code cần được bảo trì

Test code có thể chứa defect: nhánh sai, điều kiện đảo, dữ liệu thiếu hoặc assertion bị bỏ qua. Hãy review test như review code sản phẩm:

- Đọc tên test và mục tiêu.
- Xác minh điều kiện ban đầu.
- Kiểm tra expected result có độc lập.
- Tìm nhánh và vòng lặp không cần thiết.
- Xem helper có side effect ẩn không.
- Kiểm tra test có thể chạy độc lập và tái lập không.

## 4. Chuyển nhánh phức tạp thành test case riêng

Một cách đơn giản để làm rõ test là tách mỗi hành vi nghiệp vụ quan trọng thành test có tên mô tả.

Giả sử quy tắc giảm giá của cửa hàng minh họa:

- Thành viên được giảm 10% nếu giỏ hàng đạt ít nhất 200.000 đồng.
- Khách không phải thành viên không được giảm theo chương trình thành viên.
- Mã coupon hợp lệ có thể áp dụng theo một quy tắc riêng.

### 4.1. Cách viết khó đọc

~~~python
def test_discount():
    customer = create_customer()
    cart = create_cart()

    if customer.is_member and cart.subtotal >= 200000:
        expected = cart.subtotal * 0.10
    elif customer.is_member:
        expected = 0
    elif cart.coupon:
        expected = coupon_discount(cart)
    else:
        expected = 0

    actual = checkout(cart, customer).discount
    assert actual == expected
~~~

Test này có nhiều vấn đề:

- Không biết customer và cart được tạo với giá trị nào.
- Quy tắc giảm giá bị triển khai lại trong test.
- Coupon và membership bị trộn trong một mục tiêu.
- Tên test không nói trường hợp nào đang được xác minh.
- Expected result phụ thuộc logic nhiều nhánh, khó review.

### 4.2. Tách theo hành vi

~~~python
def test_member_gets_ten_percent_when_cart_reaches_threshold():
    customer = member_customer()
    cart = cart_with_subtotal(200000)

    result = checkout(cart, customer)

    assert result.discount == 20000


def test_member_gets_no_discount_below_threshold():
    customer = member_customer()
    cart = cart_with_subtotal(199999)

    result = checkout(cart, customer)

    assert result.discount == 0


def test_non_member_does_not_get_member_discount():
    customer = regular_customer()
    cart = cart_with_subtotal(250000)

    result = checkout(cart, customer)

    assert result.discount == 0
~~~

Mỗi test cho biết điều kiện nào đang được kiểm tra. Expected result là giá trị cụ thể theo quy tắc đã xác nhận, không được suy ra từ actual result.

Nếu coupon là một hành vi độc lập, viết test riêng cho coupon. Nếu cần kiểm tra tương tác giữa membership và coupon, tạo test riêng cho quy tắc tương tác đó thay vì thêm nhiều nhánh vào test cơ bản.

## 5. Dùng kiểm thử tham số hóa khi hành vi giống nhau

Không phải lúc nào cũng cần viết nhiều hàm test giống hệt nhau. Nếu các test thực hiện cùng một hành động và cùng kiểu assertion, có thể dùng **parameterized test** hoặc bảng dữ liệu.

### 5.1. Ví dụ giá trị biên

Quy tắc số lượng hợp lệ là số nguyên từ 1 đến 5:

| Test ID | Quantity | Expected |
| --- | ---: | --- |
| QTY-01 | 0 | INVALID_QUANTITY |
| QTY-02 | 1 | ACCEPTED nếu đủ hàng |
| QTY-03 | 3 | ACCEPTED nếu đủ hàng |
| QTY-04 | 5 | ACCEPTED nếu đủ hàng |
| QTY-05 | 6 | INVALID_QUANTITY |

Code có thể biểu diễn:

~~~python
import pytest

@pytest.mark.parametrize(
    "quantity, expected_code",
    [
        (0, "INVALID_QUANTITY"),
        (1, "ACCEPTED"),
        (3, "ACCEPTED"),
        (5, "ACCEPTED"),
        (6, "INVALID_QUANTITY"),
    ],
)
def test_quantity_validation(quantity, expected_code):
    result = validate_quantity(quantity)
    assert result.code == expected_code
~~~

Đây là ví dụ minh họa theo phong cách pytest. Nếu test gọi chức năng đặt hàng đầy đủ, fixture phải chuẩn bị tồn kho đủ cho các giá trị hợp lệ. Nếu không, quantity=5 có thể bị từ chối do hết hàng và test đang kiểm tra nhầm quy tắc.

### 5.2. Mỗi dòng dữ liệu cần có ý nghĩa

Tên tham số chỉ là một phần. Khi framework hỗ trợ, hãy đặt ID cho từng trường hợp:

~~~python
@pytest.mark.parametrize(
    "quantity, expected_code",
    [
        pytest.param(0, "INVALID_QUANTITY", id="below-minimum"),
        pytest.param(1, "ACCEPTED", id="minimum-valid"),
        pytest.param(5, "ACCEPTED", id="maximum-valid"),
        pytest.param(6, "INVALID_QUANTITY", id="above-maximum"),
    ],
)
def test_quantity_boundaries(quantity, expected_code):
    result = validate_quantity(quantity)
    assert result.code == expected_code
~~~

Khi một dòng FAIL, tên trường hợp giúp nhận ra đó là giá trị dưới ngưỡng, biên hợp lệ hay vượt ngưỡng.

### 5.3. Khi nào không nên tham số hóa?

Tách thành test riêng khi:

- Các trường hợp có hành động khác nhau.
- Tiền điều kiện khác nhau đáng kể.
- Assertion hoặc điểm quan sát khác nhau.
- Một trường hợp cần mô phỏng lỗi đặc biệt.
- Tên tham số hóa trở nên khó hiểu hơn tên test riêng.

Parameterized testing giảm lặp cú pháp, không phải cách ép mọi kịch bản vào cùng một test.

## 6. Dùng bảng quyết định thay cho chuỗi if/else trong test

Khi kết quả phụ thuộc nhiều điều kiện, bảng quyết định giúp review tổ hợp một cách trực quan.

Ví dụ, hệ thống cho phép đặt hàng khi:

- Tài khoản ACTIVE.
- Sản phẩm ACTIVE.
- Tồn kho đủ.

| Trường hợp | Tài khoản ACTIVE | Sản phẩm ACTIVE | Tồn kho đủ | Expected |
| --- | --- | --- | --- | --- |
| ORD-01 | Có | Có | Có | ACCEPTED |
| ORD-02 | Không | Có | Có | CUSTOMER_INACTIVE |
| ORD-03 | Có | Không | Có | PRODUCT_UNAVAILABLE |
| ORD-04 | Có | Có | Không | OUT_OF_STOCK |

Từ bảng có thể tạo các test riêng hoặc một bộ test tham số hóa. Bảng cũng giúp phát hiện tổ hợp chưa được quy định, ví dụ tài khoản không hoạt động đồng thời sản phẩm ngừng bán. Khi có nhiều điều kiện lỗi cùng lúc, cần biết thứ tự ưu tiên lỗi theo hợp đồng trước khi viết expected.

### 6.1. Không tự chọn thứ tự ưu tiên trong test

Nếu tài khoản bị khóa và sản phẩm hết hàng, hệ thống nên trả CUSTOMER_INACTIVE hay OUT_OF_STOCK? Câu trả lời cần đến từ yêu cầu hoặc quyết định của chủ sở hữu sản phẩm. Test không nên tự đặt thứ tự dựa trên cách code hiện tại đang chạy.

Nếu quy tắc chưa rõ, ghi nhận khoảng trống test basis và yêu cầu làm rõ. Không viết assertion theo một giả định chưa được phê duyệt.

## 7. Giữ Arrange–Act–Assert rõ ràng khi giảm logic điều kiện

Một test dễ đọc vẫn cần thể hiện ba phần:

- Arrange: dữ liệu và tiền điều kiện.
- Act: hành động chính.
- Assert: expected result và actual result.

Ví dụ:

~~~python
def test_inactive_customer_cannot_place_order():
    # Arrange
    customer = customer_with_status("INACTIVE")
    product = active_product(stock=5)
    request = order_request(customer, product, quantity=2)

    # Act
    response = submit_order(request)

    # Assert
    assert response.error_code == "CUSTOMER_INACTIVE"
    assert count_orders_for(customer.id) == 0
~~~

Test không cần nhánh if để quyết định assertion nào sẽ chạy. Tình huống được thể hiện bằng tên test và trạng thái chuẩn bị.

### 7.1. Đưa lựa chọn vào dữ liệu thay vì điều khiển luồng test

Nếu cần kiểm tra nhiều vai trò, hãy truyền role vào test case:

~~~python
@pytest.mark.parametrize(
    "role, expected_access",
    [
        ("ADMIN", True),
        ("EDITOR", True),
        ("VIEWER", False),
    ],
)
def test_report_access_by_role(role, expected_access):
    user = user_with_role(role)

    result = request_report(user)

    assert result.allowed is expected_access
~~~

Mỗi lần chạy có một role cụ thể và expected result tương ứng. Không cần viết if/else trong test để tự chọn expected.

Tuy nhiên, expected_access trong bảng vẫn phải dựa trên ma trận quyền được phê duyệt. Nếu bảng dữ liệu chỉ sao chép cấu hình hiện tại của ứng dụng, test có thể phản ánh sai chính sách.

## 8. Vòng lặp trong assertion: dùng đúng mục đích

Vòng lặp có thể giúp kiểm tra mọi phần tử trong một kết quả. Vấn đề không nằm ở việc có vòng lặp, mà ở việc vòng lặp bỏ qua hoặc thay đổi tiêu chí kiểm tra mà người đọc không nhận ra.

### 8.1. Kiểm tra mọi phần tử

~~~python
for item in response.items:
    assert item.status == "ACTIVE"
    assert item.price > 0
~~~

Nếu yêu cầu nói mọi sản phẩm trả về phải ACTIVE và có giá dương, vòng lặp trên diễn đạt đúng mục tiêu.

### 8.2. Tránh continue che giấu vi phạm

~~~python
for item in response.items:
    if item.status != "ACTIVE":
        continue
    assert item.price > 0
~~~

Nếu test đang xác minh tất cả phần tử đều ACTIVE, continue làm mất chính bằng chứng về phần tử không hợp lệ. Thay vào đó, assert trạng thái trước rồi kiểm tra giá.

### 8.3. Kiểm tra tập hợp với thông điệp rõ

Nếu thứ tự không quan trọng:

~~~python
actual_skus = {item.sku for item in response.items}
expected_skus = {"SKU-100", "SKU-200"}

assert actual_skus == expected_skus
~~~

Cách này thường rõ hơn nhiều điều kiện lồng nhau để kiểm tra từng SKU. Nếu cần xác minh số lần xuất hiện, hãy kiểm tra cả số lượng phần tử vì set loại bỏ phần tử trùng.

## 9. Khi điều kiện trong test là cần thiết

Có những tình huống test cần logic điều kiện. Không nên loại bỏ mọi if/else bằng mọi giá.

Ví dụ:

- Một test helper dùng chung cho nhiều nền tảng cần chọn thao tác theo capability.
- Test kiểm tra dữ liệu tùy chọn chỉ assert trường khi yêu cầu cho phép trường đó vắng mặt.
- Cleanup chỉ xóa tài nguyên nếu setup đã tạo thành công.
- Một test resilience cần xử lý các trạng thái phục hồi khác nhau.
- Test property-based cần kiểm tra quan hệ theo loại dữ liệu sinh ra.

### 9.1. Giới hạn điều kiện vào đúng trách nhiệm

Nếu cần điều kiện, hãy:

1. Đặt tên biến thể hoặc trạng thái rõ ràng.
2. Giữ điều kiện đơn giản và gần nơi nó có ý nghĩa.
3. Tách nhánh thành helper nhỏ có tên mô tả nếu thực sự tái sử dụng.
4. Không chọn expected result dựa trên actual result.
5. Không nuốt exception hoặc bỏ qua nhánh không hiểu.
6. Viết test riêng cho mỗi nhánh quan trọng của chính logic điều khiển test.

Ví dụ cleanup:

~~~python
resource = None
try:
    resource = create_test_resource()
    perform_test_action(resource)
finally:
    if resource is not None:
        delete_test_resource(resource.id)
~~~

Điều kiện resource is not None là hợp lý: chỉ cleanup tài nguyên đã được tạo. Nó không làm mờ mục tiêu test và bảo vệ teardown khi setup thất bại giữa chừng.

### 9.2. Điều kiện theo capability

Nếu một tính năng chỉ có trên một nền tảng, không nên dùng một nhánh im lặng để bỏ qua assertion:

~~~python
if platform.supports_biometric:
    assert biometric_login_is_available()
~~~

Nếu test đang được chạy trên nền tảng không hỗ trợ, nên dùng cơ chế skip có lý do rõ ràng và báo cáo trạng thái SKIPPED. Nếu nền tảng được cho là hỗ trợ nhưng capability lại False, đó có thể là failure cần kiểm tra. Không để test xanh chỉ vì điều kiện skip được viết quá rộng.

## 10. Helper, fixture và tên test giúp giảm nhánh

### 10.1. Tên test mô tả điều kiện và kết quả

Tên như test_order() không cho biết test kiểm tra gì. Tên như test_inactive_customer_cannot_place_order() cho biết điều kiện và kỳ vọng ngay khi đọc danh sách test.

Một mẫu tên hữu ích:

**test_[điều kiện hoặc hành động]_[kết quả mong đợi]**

Ví dụ:

- test_member_gets_discount_at_threshold
- test_order_is_rejected_when_stock_is_insufficient
- test_duplicate_request_does_not_create_second_order
- test_viewer_cannot_access_admin_report

Không cần ép mọi ngôn ngữ hoặc framework theo một quy tắc tên duy nhất. Điều quan trọng là tên không gây hiểu nhầm và có thể tìm kiếm.

### 10.2. Helper chuẩn bị có tên theo trạng thái

Các helper như active_customer(), inactive_customer(), product_with_stock(5) làm rõ dữ liệu hơn một helper chung chung configure_test_data().

Helper nên:

- Có một trách nhiệm dễ giải thích.
- Nhận tham số ảnh hưởng tới trạng thái.
- Không tự chọn expected result.
- Nêu rõ side effect và tài nguyên được tạo.
- Không che giấu nhiều hành động nghiệp vụ.

### 10.3. Không tạo một framework nhỏ trong test suite

Một lớp helper có quá nhiều cờ Boolean như:

~~~python
create_order(
    active=True,
    verified=False,
    with_coupon=True,
    remote=False,
    should_pay=True,
    expect_error=False,
)
~~~

buộc người đọc phải ghi nhớ ý nghĩa và tương tác của nhiều cờ. Nếu số tổ hợp tăng, helper trở thành một bộ điều khiển test khó hiểu.

Có thể thay bằng các factory có tên cụ thể hoặc các đối tượng cấu hình có trường được đặt tên rõ. Với các tình huống nghiệp vụ khác nhau, test riêng thường dễ đọc hơn một helper nhận nhiều Boolean.

## 11. Độ phức tạp của test và cách review

Test code cũng có thể có độ phức tạp chu trình cao. Mỗi nhánh thêm vào test làm tăng số đường thực thi cần hiểu và có thể tạo thêm trường hợp test không bao giờ được kiểm tra.

Không nhất thiết phải đặt một ngưỡng cyclomatic complexity cứng cho mọi test. Hãy dùng các dấu hiệu sau để review:

- Có nhiều hơn một hoặc hai tầng điều kiện lồng nhau không?
- Có nhiều Act độc lập trong cùng test không?
- Có nhánh nào chọn expected theo actual không?
- Có vòng lặp bỏ qua phần tử không?
- Có exception bị bắt rồi bỏ qua không?
- Helper có nhiều cờ Boolean hoặc side effect ẩn không?
- Tên test có mô tả được tình huống không?
- Có thể tách dữ liệu thành bảng test case dễ đọc hơn không?

Nếu test khó hiểu, hãy viết lại theo tình huống và dữ liệu cụ thể trước khi tối ưu số dòng code. Ít dòng hơn không luôn đồng nghĩa dễ bảo trì hơn.

## 12. Assertion phải làm lộ sai khác

Giảm nhánh trong test không có nghĩa làm assertion yếu đi. Test vẫn cần chứng minh expected result.

Ví dụ không tốt:

~~~python
result = submit_order(request)
assert result is not None
~~~

Ví dụ rõ hơn:

~~~python
result = submit_order(request)

assert result.status_code == 201
assert result.body["orderId"]
assert result.body["total"] == 200000
~~~

Nếu cần xác minh dữ liệu bền vững hoặc side effect:

~~~python
order = get_order(result.body["orderId"])

assert order.customer_id == customer.id
assert order.total == 200000
assert count_orders_by_request(request.id) == 1
~~~

Expected result trong ví dụ là theo quy tắc đã xác nhận và dữ liệu đã chuẩn bị. Không được thay các giá trị cụ thể bằng một nhánh “nếu actual là X thì expected cũng là X”.

### 12.1. Dùng assertion theo miền chấp nhận khi cần

Một số kết quả hợp lệ có thể thay đổi như thời gian phản hồi, điểm số hoặc thứ tự không được cam kết. Khi đó, xác định miền chấp nhận hoặc bất biến:

- Thời gian phản hồi không vượt deadline.
- Điểm số nằm trong khoảng được định nghĩa.
- Tập kết quả chứa đủ phần tử bắt buộc.
- Tổng phân bổ bằng tổng nguồn theo quy tắc.

Miền chấp nhận phải được xác định trước từ yêu cầu hoặc oracle, không điều chỉnh sau khi thấy actual để test PASS.

## 13. Những anti-pattern thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Nhiều if/else lồng nhau trong một test | Khó hiểu tình huống và khó chẩn đoán | Tách test theo hành vi hoặc tham số hóa. |
| Expected result phụ thuộc actual | Assertion vòng tròn, không phát hiện lỗi | Dùng oracle độc lập. |
| Một test kiểm tra nhiều quy tắc không liên quan | FAIL khó xác định nguyên nhân | Mỗi test tập trung một mục tiêu. |
| Continue bỏ qua dữ liệu bất thường | Che giấu phần tử vi phạm | Assert trực tiếp hoặc lọc theo quy tắc đã định nghĩa. |
| Helper có nhiều Boolean flag | Nhiều tổ hợp ẩn và khó review | Factory có tên hoặc test riêng. |
| Bắt mọi exception rồi PASS | Lỗi không liên quan bị coi là kết quả đúng | Kiểm tra exception cụ thể và trạng thái sau lỗi. |
| Tính lại toàn bộ thuật toán trong test | Test có thể lặp lại defect implementation | Dùng dữ liệu chuẩn hoặc phép tính độc lập. |
| Skip theo điều kiện quá rộng | Test quan trọng bị bỏ qua âm thầm | Skip có lý do, kiểm tra capability và báo cáo rõ. |
| Một test có nhiều vòng lặp và nhánh | Test trở thành chương trình khó bảo trì | Dùng dữ liệu tham số hóa và helper đơn nhiệm. |
| Tên test chung chung | Khó tìm mục tiêu khi đọc báo cáo | Đặt tên theo điều kiện và expected behavior. |

## 14. Quy trình đơn giản hóa một test phức tạp

Khi gặp test có nhiều điều kiện, có thể thực hiện theo các bước:

1. **Viết lại mục tiêu bằng một câu:** test cần chứng minh hành vi nào?
2. **Liệt kê các tình huống:** mỗi nhánh đang đại diện cho điều kiện nghiệp vụ nào?
3. **Xác minh test basis:** expected result của từng tình huống đến từ đâu?
4. **Tách test:** tạo test riêng cho các hành vi độc lập.
5. **Tham số hóa:** dùng bảng dữ liệu khi hành động và assertion giống nhau.
6. **Đơn giản hóa setup:** chuyển trạng thái lặp lại vào fixture có tên rõ.
7. **Tách helper:** một helper một trách nhiệm, không chọn expected theo actual.
8. **Rà soát assertion:** bảo đảm test phát hiện sai khác có ý nghĩa.
9. **Chạy lại và so sánh:** xác minh test mới giữ được phạm vi bao phủ và khả năng tái hiện.

Không xóa một nhánh chỉ vì nó làm test khó đọc. Trước tiên phải hiểu nhánh đang bảo vệ quy tắc nào và chuyển nó sang cấu trúc dễ hiểu hơn.

## 15. Checklist rà soát logic điều kiện trong test

### Mục tiêu và dữ liệu

- [ ] Tên test mô tả tình huống và kết quả mong đợi.
- [ ] Một test tập trung vào một hành vi nghiệp vụ.
- [ ] Tiền điều kiện được thể hiện rõ trong Arrange hoặc fixture.
- [ ] Dữ liệu đại diện và giá trị biên được chọn có chủ đích.
- [ ] Expected result có oracle độc lập.

### Logic điều khiển

- [ ] Không có nhánh lồng nhau không cần thiết.
- [ ] Không chọn assertion dựa trên actual result.
- [ ] Không có vòng lặp hoặc continue âm thầm bỏ qua vi phạm.
- [ ] Helper không có nhiều cờ Boolean hoặc side effect ẩn.
- [ ] Exception được xử lý cụ thể, không bị nuốt.
- [ ] Skip có lý do và không che giấu failure.

### Assertion và bảo trì

- [ ] Assertion đủ mạnh để phát hiện sai khác.
- [ ] Miền chấp nhận được xác định trước khi chạy.
- [ ] Test có thể chạy độc lập và tái lập.
- [ ] Báo cáo chỉ rõ trường hợp tham số hóa nào thất bại.
- [ ] Việc đơn giản hóa không làm mất trường hợp rủi ro quan trọng.

## 16. Bài tập thực hành

### Bài tập 1 — Nhận diện expected result vòng tròn

Một test gọi hàm tính phí. Nếu actual bằng 0, test kiểm tra actual không âm; nếu actual lớn hơn 0, test kiểm tra actual dương. Vì sao test này không chứng minh công thức đúng?

**Gợi ý tự đối chiếu:** Test dùng actual để chọn điều kiện assertion và không có expected độc lập. Hầu hết mọi kết quả không âm đều có thể PASS. Cần xác định expected theo bảng phí hoặc công thức đã được phê duyệt rồi so sánh trực tiếp.

### Bài tập 2 — Tách test theo hành vi

Một test có bốn nhánh: thành viên đủ ngưỡng, thành viên dưới ngưỡng, khách thường có coupon và khách thường không có coupon. Hãy đề xuất cấu trúc test dễ đọc hơn.

**Gợi ý tự đối chiếu:** Tạo test riêng cho từng hành vi hoặc dùng bảng tham số hóa nếu cùng một thao tác checkout và cùng dạng assertion. Nếu coupon có quy tắc riêng, tách test coupon khỏi membership. Expected result cần lấy từ chính sách đã xác nhận.

### Bài tập 3 — Phát hiện vòng lặp che lỗi

Test lặp qua danh sách sản phẩm, bỏ qua mọi sản phẩm không ACTIVE rồi kiểm tra giá của phần còn lại. Nếu yêu cầu là mọi sản phẩm trả về phải ACTIVE, test có đúng không?

**Gợi ý tự đối chiếu:** Không. Continue đã bỏ qua sản phẩm không ACTIVE. Cần assert mỗi sản phẩm có trạng thái ACTIVE rồi mới kiểm tra giá.

### Bài tập 4 — Chọn tham số hóa hay test riêng

Bốn trường hợp nhập số lượng 0, 1, 5 và 6 đều gọi cùng hàm validate_quantity và kiểm tra cùng kiểu error code. Nên tổ chức thế nào? Nếu trường hợp 6 cần tạo tồn kho và gọi API đặt hàng thì sao?

**Gợi ý tự đối chiếu:** Bốn giá trị của cùng validator phù hợp với parameterized test có ID rõ. Trường hợp gọi API với setup và assertion khác có thể cần test riêng hoặc nhóm test API riêng; không ép vào bảng tham số hóa nếu làm mờ mục tiêu.

### Bài tập 5 — Review helper nhiều cờ

Một helper tạo đơn nhận sáu Boolean flag để chọn khách, coupon, khu vực giao, phương thức thanh toán và expected error. Hãy nêu cách giảm độ phức tạp.

**Gợi ý tự đối chiếu:** Tách factory theo trạng thái hoặc dùng đối tượng cấu hình có trường tên rõ; để test mô tả tình huống cụ thể; tách hành vi khác nhau thành test riêng; không để helper tự tính expected hoặc tự quyết định kết quả PASS.

## Ghi nhớ để áp dụng

Test nên mô tả tình huống và bằng chứng, không nên trở thành một bản sao phức tạp của logic sản phẩm. Khi có nhiều nhánh, hãy xác định mỗi nhánh đại diện cho hành vi nào rồi thể hiện bằng test riêng, bảng quyết định hoặc dữ liệu tham số hóa. Giữ expected result độc lập với actual result, đặt tên rõ cho fixture/helper và không bỏ qua dữ liệu vi phạm bằng điều kiện ẩn.

Điều kiện trong test vẫn cần thiết khi bảo vệ setup, cleanup hoặc khác biệt capability, nhưng phải có mục đích rõ và không che khuất assertion. Một bộ test dễ đọc giúp người review hiểu ngay điều đang được kiểm chứng, tìm nguyên nhân khi FAIL và mở rộng phạm vi mà không làm logic test ngày càng rối.
