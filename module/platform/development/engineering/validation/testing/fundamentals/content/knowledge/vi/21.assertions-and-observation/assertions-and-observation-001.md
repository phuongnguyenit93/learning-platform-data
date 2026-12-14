# Assertion là gì và quan hệ với kết quả mong đợi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích assertion là gì và phân biệt assertion với test input, thao tác, actual result và expected result.
2. Giải thích vai trò của test oracle trong việc xác định kết quả mong đợi.
3. Chọn assertion phù hợp để kiểm tra giá trị, trạng thái, quan hệ dữ liệu, ngoại lệ và tác động phụ.
4. Viết assertion rõ ràng, có thông điệp hữu ích và tránh kiểm tra quá yếu hoặc quá chặt.
5. Quan sát kết quả đồng bộ, bất đồng bộ và trạng thái cuối cùng một cách đáng tin cậy.
6. Phân tích assertion thất bại, phân biệt lỗi sản phẩm với lỗi test, dữ liệu hoặc môi trường.
7. Thiết kế bằng chứng kiểm thử có thể đọc, tái hiện và hỗ trợ điều tra defect.

## 1. Assertion là gì?

Một ca kiểm thử cần làm nhiều việc: chuẩn bị dữ liệu, thực hiện thao tác, quan sát hệ thống và quyết định kết quả có đáp ứng kỳ vọng hay không. **Assertion** là phép kiểm tra một điều kiện được kỳ vọng là đúng tại một thời điểm trong test. Nếu điều kiện không đúng, assertion thất bại và test thường được đánh dấu FAIL.

Ví dụ, một khách hàng đặt hai sản phẩm. Test gửi yêu cầu đặt hàng, nhận mã đơn và cần xác minh:

- Phản hồi có mã trạng thái thành công theo hợp đồng.
- Mã đơn được trả về không rỗng.
- Đơn được lưu với đúng khách hàng và hai sản phẩm.
- Tổng tiền khớp với quy tắc giá.
- Tồn kho thay đổi đúng theo chính sách.

Mỗi điều kiện trên có thể được thể hiện bằng một hoặc nhiều assertion. Assertion giúp biến kỳ vọng thành phép kiểm tra có thể thực thi hoặc đánh giá rõ ràng.

Ví dụ đơn giản:

~~~python
expected_total = 200000
actual_total = order.total

assert actual_total == expected_total
~~~

Nếu tổng tiền thực tế bằng 200.000, assertion PASS. Nếu khác, assertion FAIL và test cung cấp tín hiệu rằng kết quả quan sát không khớp kỳ vọng.

Assertion không tự quyết định điều gì là đúng. Người viết test phải xác định kỳ vọng từ yêu cầu, quy tắc, hợp đồng hoặc oracle đáng tin cậy. Một assertion kiểm tra sai expected result vẫn có thể chạy xanh hoặc đỏ, nhưng không tạo ra kết luận chất lượng đáng tin cậy.

## 2. Phân biệt assertion với expected result và actual result

Ba khái niệm liên quan chặt chẽ nhưng không đồng nghĩa.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Expected result | Hành vi hoặc trạng thái được mong đợi theo test basis/oracle. | Đơn có tổng tiền 200.000 đồng. |
| Actual result | Hành vi hoặc trạng thái quan sát được sau khi thực thi. | API trả tổng tiền 220.000 đồng. |
| Assertion | Phép kiểm tra đối chiếu actual với expected hoặc thuộc tính đã định nghĩa. | Kiểm tra order.total bằng 200.000. |

### 2.1. Expected result phải có căn cứ

Expected result cần được suy ra từ:

- Yêu cầu hoặc acceptance criteria đã được xác nhận.
- Quy tắc nghiệp vụ và chính sách hiện hành.
- Hợp đồng API, schema hoặc giao thức.
- Phép tính độc lập hoặc mô hình tham chiếu.
- Bất biến và quan hệ được xác định rõ.
- Bộ dữ liệu chuẩn hoặc tiêu chí chuyên gia có cấu trúc.

Không lấy kết quả hiện tại của chính hệ thống làm nguồn duy nhất để định nghĩa expected result. Nếu implementation đang sai, cách đó có thể lặp lại cùng sai lệch trong test.

### 2.2. Actual result cần được quan sát từ nguồn phù hợp

Actual result có thể đến từ:

- Giá trị trả về của hàm.
- HTTP response hoặc message.
- Trạng thái trên giao diện.
- Bản ghi đã lưu trong cơ sở dữ liệu.
- Event được phát hoặc nhận.
- Log, metric, trace hoặc trạng thái của dịch vụ phụ thuộc.

Chọn điểm quan sát theo điều cần chứng minh. Nếu mục tiêu là xác minh đơn được lưu bền vững, chỉ nhìn thông báo “Đặt hàng thành công” trên giao diện có thể chưa đủ. Cần kiểm tra trạng thái đơn từ API truy vấn hoặc nguồn dữ liệu được phép.

### 2.3. Assertion nối kỳ vọng với bằng chứng

~~~mermaid
flowchart TD
    A["Yêu cầu / quy tắc / hợp đồng"] --> B["Test oracle"]
    B --> C["Expected result"]
    D["Thực hiện test"] --> E["Actual result"]
    C --> F["Assertion"]
    E --> F
    F --> G{"Điều kiện có đúng?"}
    G -->|"Có"| H["Assertion PASS"]
    G -->|"Không"| I["Assertion FAIL và lưu bằng chứng"]
~~~

Sơ đồ thể hiện vai trò của assertion: nó kiểm tra actual result theo kỳ vọng có căn cứ. Nếu oracle hoặc dữ liệu sai, assertion vẫn có thể đưa ra kết luận sai. Vì vậy, chất lượng assertion phụ thuộc cả chất lượng test basis, dữ liệu và điểm quan sát.

## 3. Tình huống xuyên suốt: kiểm tra đặt hàng trực tuyến

Ta dùng cửa hàng giả định với các quy tắc đã được xác nhận cho ví dụ:

| Mã | Quy tắc |
| --- | --- |
| BR-01 | Sản phẩm phải ở trạng thái ACTIVE mới được đặt. |
| BR-02 | Số lượng đặt là số nguyên từ 1 đến 5 và không vượt tồn kho khả dụng. |
| BR-03 | Tổng tiền hàng bằng tổng đơn giá nhân số lượng của từng dòng. |
| BR-04 | Khi đặt hàng thành công, hệ thống tạo một mã đơn duy nhất. |
| BR-05 | Một request được gửi lại với cùng idempotency key không tạo đơn trùng. |
| BR-06 | Tồn kho chỉ được giảm theo số lượng đã xác nhận giữ hoặc xuất kho theo quy trình đã định nghĩa. |

Giả sử test chuẩn bị:

- Khách C-101 đang ACTIVE và đã đăng nhập.
- SKU-100 đang ACTIVE.
- Đơn giá là 100.000 đồng.
- Tồn kho ban đầu là 5.
- Không áp dụng mã giảm giá và phí giao bằng 0.
- Khách đặt hai đơn vị.

Expected result:

- Hệ thống chấp nhận yêu cầu.
- Có một mã đơn.
- Đơn có đúng SKU-100 với số lượng 2.
- Tổng tiền hàng là 200.000 đồng.
- Tồn kho còn 3 theo quy tắc minh họa.

Actual result được lấy từ response và trạng thái đã lưu. Assertion sẽ đối chiếu từng điều kiện cần thiết.

## 4. Các loại assertion thường dùng

### 4.1. Assertion bằng nhau hoặc không bằng nhau

Kiểm tra một giá trị có bằng hoặc khác expected value:

~~~python
assert response.status_code == 201
assert order.total == 200000
assert order.customer_id != ""
~~~

Dùng khi kết quả xác định được chính xác, chẳng hạn mã trạng thái, số lượng, mã loại hoặc tổng tiền đã được tính độc lập.

Không dùng phép so sánh bằng tuyệt đối cho dữ liệu có sai số hoặc biến thiên hợp lệ, như số thực, thời gian xử lý hoặc mã định danh sinh ngẫu nhiên.

### 4.2. Assertion đúng/sai

Kiểm tra một điều kiện Boolean:

~~~python
assert order.is_confirmed
assert inventory.available_quantity >= 0
assert customer.is_active is True
~~~

Assertion nên diễn đạt điều kiện có ý nghĩa. Một assertion chung chung như kiểm tra biến tồn tại có thể quá yếu nếu mục tiêu là xác minh trạng thái nghiệp vụ.

### 4.3. Assertion về tập hợp

Kiểm tra số lượng phần tử, phần tử có mặt, không có phần tử ngoài mong đợi hoặc tập giá trị:

~~~python
assert len(order.items) == 1
assert order.items[0].sku == "SKU-100"
assert {item.sku for item in order.items} == {"SKU-100"}
~~~

Cần xác định thứ tự có ý nghĩa hay không. Nếu hợp đồng không cam kết thứ tự, so sánh danh sách theo vị trí có thể tạo FAIL giả. Khi chỉ quan tâm thành viên của tập, hãy so sánh theo tập hợp hoặc chuẩn hóa thứ tự.

### 4.4. Assertion về quan hệ

Đôi khi cần kiểm tra quan hệ giữa nhiều giá trị thay vì một giá trị cố định:

~~~python
assert order.total == order.subtotal + order.shipping_fee - order.discount
assert inventory_after == inventory_before - reserved_quantity
~~~

Các quan hệ phải xuất phát từ quy tắc. Ví dụ, tồn kho có thể giảm khi giữ hàng hoặc khi xuất kho tùy mô hình; không áp dụng công thức nếu nghiệp vụ chưa xác định thời điểm cập nhật.

### 4.5. Assertion về ngoại lệ và lỗi

Test có thể kỳ vọng hệ thống từ chối đầu vào hoặc phát sinh exception theo hợp đồng:

~~~python
with pytest.raises(ValueError):
    calculate_quantity(0)
~~~

Không chỉ kiểm tra “có exception” nếu loại lỗi và ngữ nghĩa quan trọng. Một lỗi kết nối ngoài dự kiến có thể làm test PASS giả nếu test chỉ cần thấy bất kỳ exception nào.

Có thể kiểm tra thêm:

- Loại exception.
- Error code hoặc mã lỗi.
- Trạng thái dữ liệu sau khi lỗi.
- Không tạo tác động phụ không mong muốn.
- Thông báo không làm lộ dữ liệu nhạy cảm.

### 4.6. Assertion về tác động phụ

Một thao tác có thể trả response đúng nhưng tạo tác động ngoài ý muốn. Ví dụ, API tạo đơn trả 201 nhưng lại tạo hai bản ghi hoặc phát hai event. Khi đó cần kiểm tra:

- Số bản ghi được tạo.
- Số lần phát event.
- Số lần gọi dịch vụ phụ thuộc.
- Tồn kho hoặc số dư sau thao tác.
- Không gửi thông báo hoặc giao dịch ngoài phạm vi.

Assertion về side effect đặc biệt quan trọng với thanh toán, đặt chỗ, tồn kho và các thao tác không được lặp.

## 5. Assertion ở các điểm quan sát khác nhau

Một test có thể kiểm tra nhiều lớp, nhưng cần hiểu mỗi assertion chứng minh điều gì.

| Điểm quan sát | Assertion ví dụ | Điều được chứng minh |
| --- | --- | --- |
| Giá trị hàm | Kết quả tính phí bằng 30.000 | Logic hàm trả giá trị mong đợi với input đã chọn. |
| HTTP response | Status 201 và body có orderId | API trả phản hồi theo hợp đồng. |
| Giao diện | Hiển thị mã đơn và tổng tiền | Người dùng nhìn thấy thông tin mong đợi. |
| Trạng thái đã lưu | Đơn có một dòng hàng đúng số lượng | Dữ liệu nghiệp vụ được ghi nhận theo nguồn quan sát. |
| Event/message | Có một event OrderCreated với orderId đúng | Sự kiện được phát theo hợp đồng. |
| Dịch vụ phụ thuộc | Inventory giữ đúng hai đơn vị | Tác động tới phụ thuộc được thực hiện đúng. |

Không phải test nào cũng cần truy cập mọi lớp. Hãy chọn điểm quan sát đủ tin cậy cho mục tiêu, tránh kiểm tra nội bộ không cần thiết làm test giòn hoặc phụ thuộc vào chi tiết triển khai.

### 5.1. Kiểm tra response chưa chắc chứng minh dữ liệu đã lưu

API có thể trả 201 và một orderId trước khi ghi dữ liệu bền vững hoàn tất. Nếu yêu cầu là đơn phải được lưu, cần truy vấn lại bằng API hoặc nguồn dữ liệu phù hợp sau khi giao dịch hoàn tất.

Ngược lại, truy cập trực tiếp database trong mọi test có thể làm test phụ thuộc schema nội bộ. Ưu tiên giao diện quan sát được hỗ trợ và chỉ dùng truy vấn nội bộ khi mục tiêu hoặc phạm vi kiểm thử cần nó.

### 5.2. Kiểm tra giao diện chưa chắc chứng minh trạng thái nghiệp vụ

Giao diện có thể hiển thị thông báo thành công từ response cục bộ dù backend chưa hoàn tất xử lý. Nếu test chỉ kiểm tra text, nó có thể bỏ qua trạng thái lưu và side effect. Hãy xác định assertion nào đủ cho mục tiêu trải nghiệm và assertion nào cần cho tính đúng đắn nghiệp vụ.

## 6. Viết assertion tốt: rõ, có ý nghĩa và đủ mạnh

Một assertion tốt nên:

- Kiểm tra một kỳ vọng cụ thể.
- Dùng expected result có căn cứ.
- Quan sát đúng đối tượng và đúng thời điểm.
- Có thông điệp giúp hiểu điều kiện thất bại.
- Không phụ thuộc chi tiết triển khai không cần thiết.
- Không chấp nhận quá rộng những kết quả sai.
- Không khóa cứng những giá trị được phép thay đổi.

### 6.1. Assertion quá yếu

~~~python
assert response is not None
~~~

Nếu mục tiêu là tạo đơn thành công, response khác None chưa đủ. Response có thể là lỗi, body rỗng hoặc dữ liệu sai. Cần kiểm tra status, mã đơn và các trường nghiệp vụ liên quan.

### 6.2. Assertion quá chặt

~~~python
assert response.json()["orderId"] == "ORD-000001"
~~~

Nếu mã đơn được sinh duy nhất, giá trị cụ thể có thể khác ở mỗi lần chạy. Assertion nên kiểm tra mã có mặt, đúng kiểu/định dạng và có thể truy vấn được, trừ khi test fixture có chủ đích cố định ID.

### 6.3. Assertion có thông điệp hữu ích

~~~python
assert order.total == expected_total, (
    f"Total mismatch for order {order.id}: "
    f"expected {expected_total}, got {order.total}"
)
~~~

Thông điệp nên chứa định danh test/run và expected/actual cần thiết, nhưng không ghi mật khẩu, token, thông tin thẻ hoặc dữ liệu cá nhân không cần thiết.

### 6.4. Một assertion hay nhiều assertion?

Không có quy tắc cứng rằng mỗi test chỉ được có một assertion. Một test có thể kiểm tra nhiều khía cạnh của cùng một mục tiêu. Ví dụ, test đặt hàng thành công có thể xác minh mã đơn, dòng hàng, tổng tiền và tồn kho.

Tuy nhiên:

- Nhóm assertion nên có quan hệ logic với mục tiêu của test.
- Nếu một assertion thất bại, thông tin lỗi cần chỉ ra điều kiện nào sai.
- Không gom nhiều mục tiêu độc lập vào một test dài khiến việc điều tra khó khăn.
- Nếu framework dừng ở assertion đầu tiên, cân nhắc tách test hoặc dùng soft assertion có kiểm soát.

## 7. Hard assertion và soft assertion

**Hard assertion** dừng test tại assertion thất bại. Cách này phù hợp khi các bước sau phụ thuộc vào điều kiện hiện tại hoặc tiếp tục sẽ gây lỗi dây chuyền.

**Soft assertion** ghi nhận nhiều assertion thất bại rồi tổng hợp sau khi test hoàn thành. Cách này hữu ích khi muốn kiểm tra một nhóm trường độc lập trên cùng một response hoặc trang.

Ví dụ, một trang hồ sơ có thể kiểm tra tên, email hiển thị và trạng thái tài khoản. Nếu tên sai, vẫn có thể kiểm tra hai trường còn lại.

Không nên dùng soft assertion khi:

- Bước sau phụ thuộc vào dữ liệu mà assertion trước đã xác nhận.
- Tiếp tục có thể gây tác động nguy hiểm hoặc side effect.
- Test đang ở trạng thái không an toàn.
- Một lỗi ban đầu khiến mọi kết quả sau không còn ý nghĩa.

Dù dùng loại nào, báo cáo cuối phải chỉ rõ assertion nào PASS/FAIL. Không được nuốt exception hoặc chỉ ghi một thông báo chung rằng test thất bại.

## 8. Assertion cho dữ liệu có sai số và biến thiên

### 8.1. Số thực và sai số làm tròn

Phép tính số thực có thể có sai số biểu diễn. Thay vì so sánh tuyệt đối, dùng tolerance khi yêu cầu cho phép:

~~~python
assert abs(actual_ratio - expected_ratio) <= 0.000001
~~~

Ngưỡng tolerance phải dựa trên độ chính xác được yêu cầu. Không tự chọn ngưỡng quá rộng chỉ để test PASS. Với tiền tệ, ưu tiên kiểu số nguyên theo đơn vị nhỏ nhất hoặc decimal có quy tắc làm tròn rõ ràng thay vì float.

### 8.2. Thời gian

Thời gian phản hồi hoặc timestamp có thể thay đổi. Assertion nên kiểm tra miền chấp nhận:

~~~python
assert started_at <= completed_at
assert elapsed_seconds <= allowed_deadline
~~~

Nếu yêu cầu chỉ định thời gian tối đa, expected result là deadline chứ không phải một thời gian phản hồi cố định. Cần dùng đồng hồ phù hợp, đồng nhất múi giờ và kiểm soát clock skew nếu hệ thống phân tán.

### 8.3. Kết quả không xác định thứ tự

Nếu API không cam kết thứ tự phần tử, hãy kiểm tra tập phần tử hoặc các thuộc tính từng phần tử thay vì so sánh nguyên danh sách theo vị trí.

Nếu thứ tự có ý nghĩa nghiệp vụ như xếp hạng tìm kiếm, phải có oracle về thứ hạng hoặc quy tắc sắp xếp. Không tự bỏ qua thứ tự nếu đó là một phần hợp đồng.

### 8.4. Kết quả xác suất

Với hệ thống gợi ý hoặc mô hình học máy, một lần chạy có thể không có đáp án duy nhất. Assertion có thể kiểm tra:

- Kết quả thuộc miền hợp lệ.
- Không chứa mục bị cấm.
- Điểm số nằm trong khoảng xác định.
- Chỉ số trên tập đánh giá đạt ngưỡng đã phê duyệt.
- Quan hệ hoặc bất biến giữa nhiều lần chạy được duy trì.

Ngưỡng cần được xác định trước. Không chọn ngưỡng sau khi đã nhìn thấy kết quả để làm test xanh.

## 9. Assertion trong hệ thống bất đồng bộ

Với queue, event, webhook hoặc xử lý nền, kết quả có thể chưa xuất hiện ngay sau thao tác. Assertion tức thời có thể FAIL giả nếu kiểm tra quá sớm.

### 9.1. Chờ điều kiện với deadline

Thay vì chờ một khoảng thời gian cố định rồi kiểm tra một lần, hãy chờ điều kiện mong đợi với giới hạn:

~~~python
deadline = monotonic() + 30
actual_status = None

while monotonic() < deadline:
    actual_status = get_order_status(order_id)
    if actual_status == "PAID":
        break
    sleep(0.5)

assert actual_status == "PAID", (
    f"Order {order_id} did not reach PAID before deadline"
)
~~~

Đây là mã minh họa. Trong dự án, dùng cơ chế wait/poll của framework nếu có. Deadline phải xuất phát từ SLA hoặc thời gian xử lý được chấp nhận; không đặt quá dài để che giấu chậm trễ và không đặt quá ngắn gây flaky test.

### 9.2. Phân biệt trạng thái trung gian và trạng thái cuối

Một đơn có thể đi qua PENDING_PAYMENT trước khi thành PAID. Nếu test kỳ vọng PAID ngay lập tức nhưng hợp đồng cho phép xử lý bất đồng bộ, assertion cần chờ trạng thái cuối trong deadline.

Tuy nhiên, nếu trạng thái trung gian vượt quá thời gian cam kết, test cần ghi nhận timeout. Không tiếp tục chờ vô hạn chỉ vì hệ thống cuối cùng có thể hoàn tất.

### 9.3. Assertion về sự kiện và tác động trùng

Với event, có thể kiểm tra:

- Event có được phát trong thời hạn không?
- Event type và schema đúng không?
- Correlation ID và entity ID có khớp không?
- Có đúng một tác động nghiệp vụ khi message được gửi lại không?
- Consumer có xử lý idempotent không?

Một assertion “đã thấy event” chưa đủ nếu mục tiêu là bảo đảm không tạo tác động trùng. Cần kiểm tra số lượng bản ghi hoặc trạng thái cuối tương ứng.

## 10. Assertion cho lỗi và trạng thái không thành công

Test âm (negative test) cần kiểm tra không chỉ việc hệ thống từ chối mà còn cách từ chối.

Ví dụ, khách đặt số lượng 0:

~~~python
response = place_order(quantity=0)

assert response.status_code == 400
assert response.json()["errorCode"] == "INVALID_QUANTITY"
assert count_orders_for_request(request_id) == 0
~~~

Ba assertion kiểm tra:

1. Mã phản hồi theo hợp đồng.
2. Mã lỗi có ý nghĩa ổn định.
3. Không có đơn được tạo như một side effect sai.

Nếu chỉ kiểm tra status 400, hệ thống có thể trả lỗi không liên quan mà test vẫn PASS. Nếu chỉ kiểm tra error message, nội dung có thể thay đổi theo ngôn ngữ và làm test giòn. Ưu tiên mã lỗi hoặc trường có hợp đồng ổn định.

### 10.1. Không chỉ kiểm tra exception bất kỳ

~~~python
with pytest.raises(Exception):
    place_order(quantity=0)
~~~

Assertion này quá rộng. Test có thể PASS vì lỗi database, lỗi mạng hoặc lỗi lập trình thay vì vì hệ thống từ chối số lượng không hợp lệ.

Nên kiểm tra loại exception hoặc error code cụ thể và xác minh trạng thái sau thao tác không bị thay đổi sai.

## 11. Phân tích khi assertion thất bại

Assertion FAIL là một tín hiệu cần điều tra. Trước khi tạo defect, xác minh:

1. Expected result có đúng nguồn và phiên bản không?
2. Input và tiền điều kiện có được chuẩn bị đúng không?
3. Actual result được lấy từ đúng nguồn và đúng thời điểm không?
4. Môi trường và build có đúng phạm vi không?
5. Assertion có kiểm tra đúng ý nghĩa, đơn vị và trạng thái không?
6. Có biến thiên hợp lệ, xử lý bất đồng bộ hoặc sai lệch đồng hồ không?
7. Lỗi thuộc sản phẩm, test harness, dữ liệu hay phụ thuộc ngoài?

### 11.1. Các nguyên nhân phổ biến

| Biểu hiện | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Expected 200.000, actual 220.000 | Logic tính tiền hoặc expected sai | Tính độc lập theo chính sách, kiểm tra phí/giảm giá và input. |
| Không tìm thấy order ngay sau response | Xử lý bất đồng bộ hoặc ghi dữ liệu thất bại | Chờ theo deadline, kiểm tra trace và trạng thái lưu. |
| API trả 400 thay vì 409 | Hợp đồng hoặc dữ liệu test không khớp | Kiểm tra đặc tả phiên bản và request. |
| Danh sách khác thứ tự | Thứ tự không được cam kết | Kiểm tra contract và so sánh theo tập nếu phù hợp. |
| Test thỉnh thoảng timeout | Tải, race condition, mạng hoặc sản phẩm chậm | So sánh log, metric, trace và các lần chạy. |
| Assertion về chuỗi thất bại | Locale hoặc thông báo thay đổi | Kiểm tra mã lỗi và semantics ổn định. |

### 11.2. Ghi actual result trước khi diễn giải

Nên ghi:

- Expected value hoặc điều kiện.
- Actual value hoặc trạng thái quan sát.
- Test ID và run ID.
- Request/correlation ID.
- Build và cấu hình.
- Thời điểm, nguồn quan sát và bằng chứng.

Tránh chỉ ghi “expected không đúng” hoặc “API lỗi”. Người điều tra cần dữ liệu cụ thể để tái hiện và xác định nguyên nhân.

## 12. Assertion và chất lượng test

Một bộ test có thể đạt code coverage cao nhưng assertion yếu. Ví dụ, test gọi mọi nhánh của hàm nhưng chỉ kiểm tra hàm không ném exception. Nếu kết quả sai mà không có assertion phù hợp, test vẫn PASS.

### 12.1. Assertion strength

Có thể xem xét chất lượng assertion qua câu hỏi:

- Nếu implementation trả kết quả sai, test có phát hiện không?
- Nếu một trường quan trọng bị thiếu, test có thất bại không?
- Nếu side effect xảy ra hai lần, test có phát hiện không?
- Nếu lỗi bị xử lý sai nhưng status code vẫn thành công, test có phát hiện không?
- Nếu dữ liệu đầu vào không được áp dụng, test có phát hiện không?

### 12.2. Mutation testing

Mutation testing tạo những thay đổi nhỏ có chủ đích trong mã, ví dụ:

- Đảo điều kiện lớn hơn thành lớn hơn hoặc bằng.
- Thay phép cộng thành phép trừ.
- Bỏ một nhánh xử lý lỗi.
- Thay giá trị trả về.

Nếu test vẫn PASS khi mutation làm thay đổi hành vi quan trọng, có thể assertion hoặc dữ liệu chưa đủ mạnh. Mutation testing không chứng minh mọi defect sẽ được phát hiện, nhưng cung cấp tín hiệu về khả năng phân biệt mã đúng và mã sai của bộ test.

### 12.3. Coverage và assertion đo hai điều khác nhau

| Chỉ số/góc nhìn | Điều nó cho biết |
| --- | --- |
| Statement/branch coverage | Cấu trúc mã nào đã được thực thi. |
| Assertion | Điều kiện kết quả nào đã được kiểm tra. |
| Mutation score | Tỷ lệ mutation bị test phát hiện trong phạm vi đo. |
| Requirement coverage | Yêu cầu nào đã có test hoặc bằng chứng tương ứng. |

Không dùng một chỉ số thay cho các chỉ số còn lại. Mục tiêu là test vừa đi tới logic quan trọng, vừa kiểm tra kết quả bằng oracle đáng tin cậy.

## 13. Những anti-pattern khi viết assertion

| Anti-pattern | Vấn đề | Cách cải thiện |
| --- | --- | --- |
| Chỉ kiểm tra response khác null | Không xác minh nội dung hoặc trạng thái đúng | Kiểm tra status, trường quan trọng và semantics. |
| Expected lấy từ chính implementation | Oracle có thể lặp lại cùng defect | Dùng nguồn hoặc phép tính độc lập. |
| So sánh chuỗi thông báo dễ thay đổi | Test giòn theo locale hoặc nội dung | Dùng error code/field ổn định. |
| So sánh ID sinh động với giá trị cố định | Test FAIL dù hệ thống đúng | Kiểm tra định dạng, tính duy nhất và khả năng truy vấn. |
| So sánh float tuyệt đối | Sai số biểu diễn gây FAIL giả | Dùng tolerance dựa trên yêu cầu hoặc kiểu decimal. |
| Kiểm tra quá sớm với event | Flaky do bất đồng bộ | Chờ điều kiện với deadline. |
| Chỉ kiểm tra response, bỏ qua side effect | Có thể tạo dữ liệu hoặc giao dịch trùng | Kiểm tra trạng thái và tác động liên quan. |
| Bắt mọi exception | Test có thể PASS vì lỗi không liên quan | Kiểm tra loại lỗi và error code cụ thể. |
| Assertion không có thông điệp | Khó biết giá trị nào sai | Ghi expected, actual và ID cần thiết. |
| Soft assertion sau lỗi nền tảng | Các kết quả sau không còn ý nghĩa | Dừng khi tiền điều kiện quan trọng thất bại. |
| Không kiểm tra dữ liệu sau negative test | Hệ thống có thể tạo side effect dù báo lỗi | Xác minh trạng thái không thay đổi sai. |

## 14. Checklist viết assertion và quan sát

### Trước khi viết assertion

- [ ] Đã xác định mục tiêu và test basis.
- [ ] Expected result có oracle và phiên bản rõ ràng.
- [ ] Đã xác định nguồn actual result phù hợp.
- [ ] Đã phân biệt giá trị, trạng thái và side effect cần kiểm tra.

### Khi viết assertion

- [ ] Assertion diễn đạt một điều kiện cụ thể, có ý nghĩa.
- [ ] Expected và actual cùng đơn vị, kiểu dữ liệu và phạm vi.
- [ ] Giá trị động được kiểm tra theo định dạng hoặc quan hệ phù hợp.
- [ ] Thứ tự chỉ được kiểm tra khi có cam kết.
- [ ] Negative test kiểm tra cả lỗi và trạng thái sau lỗi.
- [ ] Assertion có thông điệp hữu ích nhưng không lộ dữ liệu nhạy cảm.
- [ ] Hard/soft assertion được chọn theo khả năng tiếp tục an toàn.

### Khi test chạy

- [ ] Quan sát đúng thời điểm và deadline.
- [ ] Với xử lý bất đồng bộ, chờ điều kiện thay vì sleep cố định.
- [ ] Lưu actual result, run ID và bằng chứng.
- [ ] Không bỏ qua hoặc xóa kết quả FAIL khi rerun.
- [ ] Khi assertion thất bại, kiểm tra cả oracle, dữ liệu, môi trường và test harness.

## 15. Bài tập thực hành

### Bài tập 1 — Phân biệt expected, actual và assertion

Chính sách quy định đơn hàng có hai sản phẩm giá 100.000 đồng mỗi sản phẩm, không có phí hoặc giảm giá. API trả tổng tiền 220.000 đồng. Hãy xác định expected result, actual result và assertion.

**Gợi ý tự đối chiếu:** Expected là 200.000 đồng theo phép tính độc lập; actual là 220.000 đồng từ API/đơn đã lưu; assertion kiểm tra actual bằng expected. Nếu dữ liệu và chính sách đúng, assertion FAIL.

### Bài tập 2 — Chọn assertion đủ mạnh

Test tạo đơn chỉ kiểm tra response không rỗng. Hãy nêu ít nhất ba assertion bổ sung để xác minh đặt hàng thành công.

**Gợi ý tự đối chiếu:** Kiểm tra status theo hợp đồng; orderId có định dạng và truy vấn được; đơn có đúng customer và dòng hàng; tổng tiền đúng; tồn kho thay đổi đúng; chỉ có một đơn được tạo.

### Bài tập 3 — Assertion cho negative test

Khách gửi quantity=0. Ngoài việc kiểm tra HTTP 400, cần xác minh điều gì?

**Gợi ý tự đối chiếu:** Error code phải là INVALID_QUANTITY theo hợp đồng; không có đơn được tạo; tồn kho không đổi; không phát event OrderCreated hoặc giao dịch thanh toán; phản hồi không làm lộ thông tin nhạy cảm.

### Bài tập 4 — Xử lý assertion bất đồng bộ

Sau khi gửi yêu cầu thanh toán, đơn chưa chuyển sang PAID ngay. Test thất bại sau khi chờ cố định 1 giây. Nên cải thiện thế nào?

**Gợi ý tự đối chiếu:** Xác định deadline theo hợp đồng/SLA; polling trạng thái với khoảng chờ hợp lý; lưu trace/correlation ID; nếu quá deadline thì FAIL hoặc INCONCLUSIVE theo khả năng quan sát và mục tiêu, không chờ vô hạn. Kiểm tra event và trạng thái cuối.

### Bài tập 5 — Phân tích assertion quá chặt

Test yêu cầu orderId đúng bằng ORD-000001. Mỗi lần chạy hệ thống sinh ID khác nhau. Test liên tục FAIL dù đơn được tạo đúng. Hãy sửa assertion.

**Gợi ý tự đối chiếu:** Kiểm tra orderId không rỗng, đúng định dạng, duy nhất trong phạm vi cần thiết và có thể dùng để truy vấn đúng đơn. Chỉ kiểm tra ID cố định nếu fixture hoặc hợp đồng thực sự cam kết giá trị đó.

## Ghi nhớ để áp dụng

Assertion biến kỳ vọng thành phép kiểm tra có thể thực thi. Expected result phải dựa trên oracle đáng tin cậy; actual result phải được lấy từ điểm quan sát phù hợp; assertion phải so sánh đúng điều cần chứng minh. Hãy kiểm tra giá trị, trạng thái, quan hệ và side effect theo mục tiêu, dùng tolerance hoặc deadline khi dữ liệu có biến thiên hợp lệ.

Một test chạy qua mã nhưng không kiểm tra kết quả có thể tạo coverage mà không tạo bằng chứng chất lượng. Viết assertion rõ, đủ mạnh và có thông điệp hữu ích; khi thất bại, lưu expected, actual, dữ liệu và bối cảnh để phân biệt lỗi sản phẩm với lỗi test hoặc môi trường.
