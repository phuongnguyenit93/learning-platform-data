# Property-based testing và khác biệt với ví dụ đầu vào cố định

Khi kiểm thử một chức năng, cách làm quen thuộc là chọn một số đầu vào cụ thể, chạy chương trình và so sánh kết quả với expected result đã viết trước. Cách này hữu ích khi nhóm biết chính xác những tình huống quan trọng cần kiểm tra. Tuy nhiên, một vài ví dụ cố định có thể bỏ sót nhiều giá trị khác trong cùng miền dữ liệu, đặc biệt khi đầu vào có cấu trúc phức tạp hoặc nhiều trường tương tác.

**Property-based testing (PBT)** kiểm tra một quy tắc tổng quát của hệ thống trên nhiều đầu vào được sinh tự động. Thay vì chỉ hỏi “với đầu vào này, kết quả có đúng không?”, PBT hỏi “đối với đầu vào thuộc miền đã xác định, thuộc tính nào phải luôn đúng?”. Bộ kiểm thử tạo nhiều trường hợp, chạy chương trình, đánh giá thuộc tính và thường thu nhỏ đầu vào khi tìm được lỗi để tạo một phản ví dụ dễ hiểu.

PBT phù hợp với mục tiêu của thiết kế kiểm thử: biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kết quả kỳ vọng và khả năng truy vết rõ ràng. Kỹ thuật này giúp mở rộng phạm vi dữ liệu, tìm tổ hợp ít được nghĩ đến và kiểm tra các bất biến của nghiệp vụ. Nó không thay thế hoàn toàn kiểm thử theo ví dụ cố định; hai cách bổ sung cho nhau và cần được lựa chọn theo mục tiêu, oracle và rủi ro.

## 1. Kiểm thử theo ví dụ cố định là gì?

Kiểm thử theo ví dụ (example-based testing) định nghĩa trước một số đầu vào cụ thể và kết quả mong đợi tương ứng. Mỗi test case thường có tiền điều kiện, dữ liệu, bước thực hiện và expected result.

Ví dụ kiểm tra hàm tính tổng:

~~~python
def test_add_two_numbers():
    assert add(2, 3) == 5
~~~

Test này xác minh một ví dụ rõ ràng: cộng 2 và 3 phải ra 5. Nó dễ đọc, dễ chẩn đoán và có kết quả cụ thể.

Với chức năng tính phí giao hàng, test theo ví dụ có thể gồm:

| Test ID | Khu vực giao hàng | Giá trị đơn | Expected |
|---|---|---:|---:|
| TC-SHIP-001 | Nội thành | 500.000 VND | 20.000 VND |
| TC-SHIP-002 | Ngoại thành | 500.000 VND | 35.000 VND |
| TC-SHIP-003 | Nội thành | 1.000.000 VND | 0 VND theo chính sách miễn phí |

Các test này hữu ích vì mỗi trường hợp đại diện cho một quy tắc hoặc tình huống đã biết.

### Điểm mạnh của ví dụ cố định

- Expected result cụ thể, dễ xem xét và phê duyệt.
- Mỗi test có thể gắn với một requirement hoặc business rule.
- Dễ tái hiện vì dữ liệu đã được xác định.
- Phù hợp với acceptance criteria, lỗi đã biết và các trường hợp nghiệp vụ quan trọng.
- Dễ giải thích cho người không chuyên về kỹ thuật.

### Giới hạn của ví dụ cố định

- Bộ test chỉ kiểm tra những đầu vào đã được chọn.
- Người viết có thể bỏ qua giá trị hiếm, tổ hợp bất thường hoặc dữ liệu sát biên.
- Khi miền đầu vào lớn, phải viết và bảo trì nhiều test để bao phủ đa dạng.
- Một số lỗi chỉ xuất hiện với cấu trúc dữ liệu hoặc chuỗi sự kiện mà nhóm chưa nghĩ tới.

Ví dụ test cộng 2 và 3 không chứng minh hàm cộng đúng với số âm, số rất lớn, số thập phân hoặc các kiểu dữ liệu khác. Nếu hàm có miền rộng, cần nhiều ví dụ hoặc một cách kiểm tra quy tắc tổng quát.

## 2. Property-based testing là gì?

PBT kiểm tra một hoặc nhiều **thuộc tính (property)** được kỳ vọng đúng với mọi đầu vào thuộc miền đã định nghĩa. Thư viện kiểm thử sinh dữ liệu để thử thuộc tính nhiều lần.

Một thuộc tính thường có:

- **Miền đầu vào:** những giá trị hoặc trạng thái được phép sinh.
- **Hành động:** hàm hoặc quy trình được thực hiện trên đầu vào.
- **Mệnh đề cần đúng:** quan hệ hoặc bất biến dùng để đánh giá kết quả.
- **Điều kiện áp dụng:** các giả định, tiền điều kiện hoặc ràng buộc của miền.

Ví dụ với phép cộng số nguyên:

~~~python
@given(integers(), integers())
def test_addition_is_commutative(a, b):
    assert add(a, b) == add(b, a)
~~~

Thuộc tính ở đây là tính giao hoán: đổi thứ tự hai toán hạng không làm thay đổi kết quả. Bộ sinh có thể thử nhiều cặp giá trị khác nhau, thay vì chỉ một cặp 2 và 3.

PBT không có nghĩa là sinh mọi đầu vào có thể. Miền dữ liệu thực tế thường vô hạn. Công cụ chọn một tập mẫu theo chiến lược sinh, giới hạn số lần chạy và cấu hình đã đặt. Vì vậy, kết quả là bằng chứng mạnh hơn cho tập đầu vào được khám phá, nhưng không tự chứng minh toán học rằng thuộc tính đúng với toàn bộ miền.

### 2.1. Property khác với một expected value đơn lẻ

Ví dụ cố định:

~~~python
assert normalize_phone("0901234567") == "+84901234567"
~~~

Thuộc tính tổng quát có thể là:

~~~python
@given(valid_local_phone_numbers())
def test_normalization_is_idempotent(phone):
    normalized = normalize_phone(phone)
    assert normalize_phone(normalized) == normalized
~~~

Thuộc tính idempotence nói rằng chuẩn hóa một giá trị đã chuẩn hóa thêm lần nữa không làm thay đổi kết quả. Nó kiểm tra một quy tắc rộng hơn một cặp input/output cụ thể.

Property chỉ có giá trị khi tiền điều kiện đúng. Generator phải tạo số điện thoại thuộc tập định dạng mà hệ thống cam kết hỗ trợ; nếu sinh chuỗi ngẫu nhiên bất kỳ, test có thể thất bại vì dữ liệu ngoài miền chứ không phải vì thuộc tính sai.

## 3. Khác biệt giữa PBT và kiểm thử theo ví dụ cố định

| Tiêu chí | Example-based testing | Property-based testing |
|---|---|---|
| Cách mô tả | Đầu vào cụ thể và kết quả cụ thể | Quy tắc tổng quát phải đúng trên một miền |
| Dữ liệu | Do người viết chọn | Generator tạo nhiều trường hợp |
| Expected result | Thường là giá trị hoặc trạng thái cụ thể | Mệnh đề, bất biến hoặc quan hệ cần đúng |
| Phạm vi | Những ví dụ được định nghĩa | Nhiều giá trị được sinh trong miền |
| Tái hiện | Thường dễ vì đầu vào cố định | Cần seed, dữ liệu thu nhỏ và cấu hình sinh |
| Chẩn đoán | Thường chỉ ra ngay trường hợp sai | Có thể cần shrink để tìm phản ví dụ nhỏ |
| Phù hợp | Quy tắc cụ thể, acceptance, regression của defect | Bất biến, quan hệ tổng quát, cấu trúc dữ liệu và nhiều tổ hợp |
| Rủi ro chính | Bỏ sót giá trị chưa chọn | Property sai, generator lệch miền hoặc oracle yếu |

Hai phương pháp không đối lập. Một bộ test tốt thường dùng ví dụ cố định cho các trường hợp nghiệp vụ quan trọng và PBT để khám phá nhiều đầu vào trong cùng miền.

### Khi nên chọn ví dụ cố định?

- Expected result đã biết và cần được phê duyệt rõ.
- Một acceptance criterion yêu cầu đúng một hành vi cụ thể.
- Lỗi production đã được tái hiện bằng một đầu vào tối thiểu.
- Test cần minh họa một quy tắc cho người đọc.
- Hành vi phụ thuộc dữ liệu bên ngoài không dễ sinh hoặc mô phỏng.

### Khi PBT có lợi thế?

- Miền đầu vào lớn hoặc khó liệt kê hết.
- Có bất biến hoặc quan hệ toán học rõ ràng.
- Dữ liệu có cấu trúc lồng nhau, nhiều trường hoặc nhiều trạng thái.
- Có nhiều tổ hợp có thể tạo ra lỗi ngoài dự kiến.
- Muốn tìm counterexample mà người viết chưa nghĩ đến.
- Có thể xây dựng generator hợp lệ và oracle đáng tin cậy.

## 4. Viết thuộc tính tốt trước khi viết generator

Chất lượng PBT phụ thuộc trước hết vào thuộc tính. Generator có thể tạo hàng nghìn đầu vào, nhưng nếu property kiểm tra sai hoặc quá yếu thì kết quả vẫn không có giá trị.

Một property tốt nên:

1. Bắt nguồn từ requirement, business rule, invariant hoặc contract đã xác nhận.
2. Mô tả hành vi có thể quan sát và kiểm chứng.
3. Nêu rõ miền đầu vào và tiền điều kiện.
4. Không lặp lại chính logic triển khai theo cách khiến cùng một lỗi xuất hiện trong cả code và oracle.
5. Có khả năng phát hiện một lớp lỗi có ý nghĩa.

### 4.1. Thuộc tính theo ví dụ miền nghiệp vụ

Giả sử hệ thống áp dụng chiết khấu:

- Giá trị đơn không âm.
- Tỷ lệ chiết khấu nằm trong khoảng 0% đến 100%.
- Tiền phải trả không âm.
- Chiết khấu không được vượt subtotal.

Các thuộc tính có thể là:

~~~python
@given(subtotals(), discount_rates())
def test_payable_is_never_negative(subtotal, rate):
    result = calculate_discount(subtotal, rate)
    assert result.payable >= 0

@given(subtotals(), discount_rates())
def test_discount_does_not_exceed_subtotal(subtotal, rate):
    result = calculate_discount(subtotal, rate)
    assert 0 <= result.discount <= subtotal
~~~

Các ví dụ trên chỉ là phác thảo. Generator subtotal và discount rate phải phản ánh kiểu tiền, đơn vị nhỏ nhất, miền hợp lệ và chính sách làm tròn của sản phẩm.

### 4.2. Phân biệt property và điều kiện đầu vào

Không nên viết một property như “nếu đầu vào hợp lệ thì kết quả hợp lệ” mà không định nghĩa thế nào là đầu vào hợp lệ và kết quả hợp lệ.

Hãy ghi rõ:

- Input nào được sinh?
- Điều kiện nào phải thỏa trước khi gọi hàm?
- Kết quả nào được quan sát?
- Mệnh đề nào phải đúng?
- Nếu input không hợp lệ, hệ thống phải từ chối hay chuẩn hóa?

Nếu test chỉ sinh dữ liệu hợp lệ, cần có test riêng cho dữ liệu không hợp lệ hoặc generator riêng cho lớp âm. Không nên loại hết đầu vào sai rồi tuyên bố đã kiểm tra validation.

## 5. Xây dựng generator và chiến lược sinh dữ liệu

Generator (strategy) mô tả cách tạo dữ liệu đầu vào. Nó cần phản ánh miền nghiệp vụ, kiểu dữ liệu và các ràng buộc liên quan.

Các loại generator thường gặp:

- Số nguyên, số thập phân và khoảng giá trị.
- Chuỗi theo độ dài hoặc mẫu.
- Ngày, thời gian, múi giờ và khoảng ngày.
- Danh sách, tập hợp, dictionary hoặc object lồng nhau.
- Enum và trạng thái.
- Bản ghi liên kết như khách hàng, đơn hàng và giao dịch.
- Chuỗi sự kiện hoặc thao tác theo thời gian.

### 5.1. Generator theo miền hợp lệ

Ví dụ số lượng đặt hàng từ 1 đến 8:

~~~python
@given(quantity=integers(min_value=1, max_value=8))
def test_order_quantity_is_preserved(quantity):
    order = create_order(quantity=quantity)
    assert order.quantity == quantity
~~~

Generator này chỉ sinh giá trị hợp lệ theo miền số lượng. Nó không kiểm tra các giá trị 0, âm hoặc vượt 8. Những trường hợp đó cần generator âm hoặc test biên riêng.

### 5.2. Generator cho lớp không hợp lệ

Có thể định nghĩa các nhóm đầu vào sai:

- Sai kiểu.
- Null hoặc thiếu trường.
- Giá trị dưới miền.
- Giá trị trên miền.
- Chuỗi sai mẫu.
- Quan hệ liên trường không hợp lệ.
- Trạng thái không cho phép hành động.

Ví dụ:

~~~python
@given(quantity=integers(max_value=0))
def test_order_rejects_non_positive_quantity(quantity):
    result = submit_order(quantity=quantity)
    assert result.is_validation_error
    assert result.order_was_not_created
~~~

Để test có ý nghĩa, cần xác nhận API thực sự nhận được các giá trị này và contract quy định cách từ chối. Nếu kiểu dữ liệu chặn giá trị trước khi vào hàm, cần đặt test ở đúng ranh giới nhận dữ liệu.

### 5.3. Generator có ràng buộc

Nhiều đối tượng chỉ hợp lệ khi các trường liên hệ với nhau. Ví dụ:

- start_date nhỏ hơn end_date.
- child_count không vượt party_size.
- discount không vượt subtotal.
- reserved_quantity không vượt available_stock.

Có thể tạo generator cho các đối tượng đã thỏa ràng buộc thay vì sinh mọi trường độc lập rồi loại phần lớn trường hợp.

~~~python
@composite
def valid_booking(draw):
    party_size = draw(integers(min_value=1, max_value=8))
    child_count = draw(integers(min_value=0, max_value=party_size))
    return {
        "party_size": party_size,
        "child_count": child_count,
    }
~~~

Generator này đảm bảo số trẻ không vượt tổng số khách. Để kiểm tra validation cho quan hệ đó, hãy tạo generator khác cố ý vi phạm ràng buộc, hoặc biến đổi một đối tượng hợp lệ thành một đối tượng sai.

### 5.4. Tránh generator quá thiên lệch

Một generator có thể sinh hàng nghìn giá trị nhưng hầu hết tập trung ở một vùng ít rủi ro. Ví dụ sinh số lượng từ 1 đến 1.000 nhưng gần như không bao giờ sinh 1.000, hoặc tạo chuỗi ngắn mà không bao giờ chạm độ dài tối đa.

Hãy cân nhắc:

- Tăng khả năng xuất hiện của giá trị biên.
- Sinh cả giá trị điển hình và giá trị hiếm nhưng hợp lệ.
- Đưa vào null, rỗng hoặc ký tự đặc biệt khi chúng thuộc phạm vi.
- Kiểm tra phân bố thực tế của dữ liệu được sinh.
- Dùng generator riêng cho các lớp có hành vi khác nhau.

PBT không thay thế BVA. Nếu một biên rất quan trọng, hãy viết test cố định cho đúng tại biên và bổ sung generator để khám phá vùng xung quanh.

## 6. Shrinking: thu nhỏ phản ví dụ khi phát hiện lỗi

Khi PBT tìm được đầu vào làm property thất bại, đầu vào ban đầu có thể rất lớn hoặc phức tạp. **Shrinking** là quá trình thử giảm độ phức tạp hoặc giá trị của đầu vào nhưng vẫn giữ lỗi, nhằm tìm phản ví dụ nhỏ hơn.

Ví dụ generator tạo một danh sách 200 giao dịch và property phát hiện tổng số dư sai. Shrinker có thể lần lượt:

- Giảm số phần tử trong danh sách.
- Giảm số tiền của từng giao dịch.
- Loại bỏ các thuộc tính không cần thiết.
- Rút ngắn chuỗi hoặc cấu trúc lồng nhau.
- Đưa giá trị gần 0 hoặc một biên đơn giản hơn.

Kết quả có thể thu nhỏ từ 200 giao dịch thành hai giao dịch đủ để tái hiện lost update.

### 6.1. Shrinking giúp ích như thế nào?

- Dễ hiểu điều kiện gây lỗi.
- Dễ chuyển phản ví dụ thành test hồi quy cố định.
- Giảm thời gian tái hiện và điều tra.
- Loại bỏ dữ liệu không liên quan.
- Tạo bằng chứng ngắn gọn cho defect report.

Shrinking không đảm bảo tìm được phản ví dụ nhỏ nhất tuyệt đối. Nó phụ thuộc cấu trúc generator, quy tắc thu nhỏ và việc property còn thất bại hay không sau mỗi lần thử.

### 6.2. Không phải lỗi nào cũng shrink được hoàn hảo

Với lỗi phụ thuộc thời gian, trạng thái ngoài hệ thống, đồng thời hoặc dữ liệu được tạo bởi nhiều dịch vụ, việc thu nhỏ có thể làm mất điều kiện kích hoạt. Ví dụ xóa một sự kiện khỏi chuỗi có thể khiến race condition biến mất.

Khi đó:

- Giữ lại thứ tự sự kiện và ràng buộc đồng bộ cần thiết.
- Thu nhỏ dữ liệu trong khi giữ cấu trúc thời gian.
- Lưu trace và seed ban đầu.
- Ghi rõ những yếu tố không thể loại bỏ.
- Chuyển kết quả thành một kịch bản tái hiện tối thiểu có kiểm soát.

## 7. Seed và khả năng tái hiện

Nhiều framework PBT dùng seed hoặc trạng thái bộ sinh để tạo dữ liệu. Khi test thất bại, cần lưu thông tin đủ để chạy lại cùng tình huống.

Thông tin nên lưu:

- Tên property và phiên bản test.
- Seed hoặc dữ liệu phản ví dụ được framework cung cấp.
- Cấu hình số lần chạy và kích thước dữ liệu.
- Phiên bản thư viện generator.
- Phiên bản ứng dụng và môi trường.
- Các biến môi trường hoặc cấu hình ảnh hưởng đến kết quả.
- Dữ liệu sau shrinking.

Không nên chỉ ghi “PBT fail ở lần chạy thứ 312”. Nếu không có seed hoặc phản ví dụ, nhóm có thể không tái hiện được lỗi.

### 7.1. Chuyển phản ví dụ thành regression test

Khi PBT tìm được lỗi:

1. Lưu seed và phản ví dụ đã shrink.
2. Xác nhận lỗi và expected behavior từ requirement.
3. Viết một test cố định dùng chính phản ví dụ tối thiểu.
4. Gắn test với defect, requirement và property liên quan.
5. Giữ property để tiếp tục khám phá những trường hợp khác.

Test cố định bảo vệ lỗi đã biết một cách nhanh và rõ. Property tiếp tục tìm lỗi mới trong miền dữ liệu rộng hơn.

## 8. Các nhóm thuộc tính thường dùng

Không phải mọi property đều là một expected value. Nhiều thuộc tính mô tả quan hệ giữa các lần gọi, đầu vào hoặc trạng thái.

### 8.1. Invariant (bất biến)

Bất biến là điều kiện phải luôn đúng ở mọi trạng thái hợp lệ hoặc sau mỗi thao tác.

Ví dụ:

- Số chỗ đã xác nhận không vượt tổng sức chứa.
- Số dư không âm nếu nghiệp vụ cấm số dư âm.
- Một transaction ID chỉ được áp dụng thanh toán một lần.
- Tổng phân bổ bằng tổng nguồn theo quy tắc làm tròn đã định.
- Một đơn đã hủy không được chuyển sang trạng thái đã giao nếu state model cấm.

~~~python
@given(valid_booking_requests())
def test_confirmed_capacity_never_exceeds_limit(requests):
    system = create_booking_system(capacity=requests.capacity)
    apply_requests(system, requests.items)
    assert system.confirmed_seats <= system.capacity
~~~

Test này cần mô hình hóa chính xác request thành công, bị từ chối và hủy. Nếu chỉ kiểm tra một trường tổng mà bỏ qua đặt chỗ chờ hoặc giữ chỗ tạm thời, invariant có thể chưa phản ánh đầy đủ quy tắc.

### 8.2. Metamorphic property (thuộc tính biến đổi)

Metamorphic testing dùng một quan hệ giữa kết quả của nhiều lần chạy khi đầu vào được biến đổi theo một cách xác định. Kỹ thuật này hữu ích khi khó biết output chính xác cho từng input.

Ví dụ:

- Sắp xếp danh sách rồi sắp xếp lại không làm thay đổi kết quả đã sắp thứ tự.
- Chuẩn hóa một giá trị đã chuẩn hóa không làm đổi giá trị.
- Chia một phép tính cộng dồn thành các nhóm rồi cộng kết quả nhóm phải bằng tổng trực tiếp, trong cùng quy tắc làm tròn.
- Thêm một phần tử có giá trị 0 vào tổng không làm thay đổi tổng.

~~~python
@given(valid_phone_numbers())
def test_phone_normalization_is_idempotent(phone):
    once = normalize_phone(phone)
    twice = normalize_phone(once)
    assert twice == once
~~~

Quan hệ metamorphic phải đúng theo nghiệp vụ. Ví dụ sắp xếp có thể không bảo toàn thứ tự nếu hệ thống áp dụng ưu tiên, phân trang hoặc tie-breaker. Hãy xác định điều kiện và phạm vi trước khi dùng property.

### 8.3. Round-trip property

Round-trip kiểm tra dữ liệu sau khi mã hóa rồi giải mã hoặc ghi rồi đọc lại.

~~~python
@given(valid_customer_records())
def test_customer_record_round_trip(record):
    encoded = serialize(record)
    decoded = deserialize(encoded)
    assert decoded == record
~~~

Trong hệ thống thực tế, phép so sánh có thể cần bỏ qua trường sinh tự động hoặc áp dụng quy tắc chuẩn hóa đã công bố. Ví dụ timestamp có thể được đổi về UTC, chuỗi có thể chuẩn hóa NFC và thứ tự thuộc tính JSON có thể không có ý nghĩa.

### 8.4. Idempotence property

Một thao tác idempotent khi thực hiện lặp lại không làm thay đổi kết quả nghiệp vụ sau lần đầu, theo định nghĩa của contract.

Ví dụ gửi lại cùng callback thanh toán với cùng idempotency key không được ghi nhận thanh toán lần thứ hai.

~~~python
@given(valid_payment_callbacks())
def test_repeated_callback_is_idempotent(callback):
    first = process_callback(callback)
    state_after_first = read_payment_state(callback.transaction_id)
    second = process_callback(callback)
    state_after_second = read_payment_state(callback.transaction_id)
    assert state_after_second == state_after_first
    assert payment_effect_count(callback.transaction_id) == 1
~~~

Nếu contract cho phép response lần hai khác lần đầu, property nên kiểm tra trạng thái và tác động nghiệp vụ thay vì yêu cầu hai response giống hệt.

### 8.5. Monotonicity property (tính đơn điệu)

Một kết quả có thể phải tăng hoặc không giảm khi đầu vào tăng, trong một miền và các điều kiện cố định.

Ví dụ tổng tiền trước giảm giá không giảm khi số lượng sản phẩm tăng, nếu đơn giá cố định và không có chiết khấu theo bậc.

~~~python
@given(
    quantity=integers(min_value=1, max_value=99),
    extra=integers(min_value=0, max_value=99),
)
def test_subtotal_is_monotonic(quantity, extra):
    first = subtotal(unit_price=1000, quantity=quantity)
    second = subtotal(unit_price=1000, quantity=quantity + extra)
    assert second >= first
~~~

Nếu có giới hạn số lượng, cần giới hạn generator để không vượt miền. Nếu giá theo bậc hoặc có khuyến mại, phải sửa property theo quy tắc thực tế.

### 8.6. Commutativity và associativity

Một số phép toán có thuộc tính giao hoán hoặc kết hợp:

- Giao hoán: đổi thứ tự hai đầu vào không đổi kết quả.
- Kết hợp: nhóm các phép toán theo cách khác không đổi kết quả.

Các thuộc tính này hữu ích với phép cộng, hợp tập hoặc một số phép tổng hợp. Chúng không đúng cho mọi nghiệp vụ. Ví dụ áp dụng chiết khấu trước thuế và sau thuế có thể cho kết quả khác nhau; thứ tự xử lý phải theo quy tắc tài chính.

## 9. Stateful property-based testing

Một số lỗi chỉ xuất hiện sau một chuỗi hành động, không thể kiểm tra bằng cách gọi một hàm độc lập. Stateful PBT sinh các chuỗi thao tác trên một mô hình trạng thái và so sánh hành vi hệ thống với mô hình tham chiếu.

Ví dụ giỏ hàng:

- Thêm sản phẩm.
- Thay đổi số lượng.
- Xóa sản phẩm.
- Áp dụng mã giảm giá.
- Bỏ mã giảm giá.
- Thanh toán.

Một model đơn giản có thể giữ số lượng và tổng tiền kỳ vọng. Generator sinh chuỗi thao tác; sau mỗi thao tác, test so sánh hệ thống thật với model.

~~~python
class CartModel:
    def __init__(self):
        self.items = {}

    def add(self, sku, quantity):
        self.items[sku] = self.items.get(sku, 0) + quantity

    def remove(self, sku):
        self.items.pop(sku, None)

    def total_quantity(self):
        return sum(self.items.values())
~~~

Model này chỉ minh họa số lượng, chưa mô tả giá, tồn kho, chiết khấu hoặc trạng thái thanh toán. Trong test thật, model cần đủ chính xác với quy tắc đang kiểm tra và không nên sao chép nguyên implementation của hệ thống.

### 9.1. Chọn lệnh và tiền điều kiện

Với mỗi command, cần xác định:

- Khi nào lệnh được phép chạy?
- Đầu vào được sinh thế nào?
- Model state thay đổi ra sao?
- System under test được gọi bằng API hoặc giao diện nào?
- Sau lệnh, property nào phải đúng?

Ví dụ remove item có thể được gọi khi SKU tồn tại hoặc không tồn tại. Hai trường hợp có thể có hành vi khác nhau. Generator cần bao phủ cả hai nếu contract quy định.

### 9.2. So sánh model với hệ thống thật

Model là oracle tham chiếu. Sau mỗi command, test có thể so sánh:

- Số lượng item.
- Tổng tiền.
- Trạng thái giỏ hàng.
- Mã giảm giá đang áp dụng.
- Các bản ghi hoặc event được tạo.

Model không phải lúc nào cũng biết mọi chi tiết hệ thống. Hãy chọn một phạm vi nhỏ, rõ và có quy tắc đã xác nhận. Nếu model dùng cùng thuật toán lỗi với implementation, hai bên có thể cùng sai mà test vẫn pass.

### 9.3. Thu nhỏ chuỗi thao tác

Khi lỗi xảy ra sau 30 command, stateful shrinker có thể thử loại bỏ command hoặc rút gọn tham số nhưng vẫn giữ lỗi. Phản ví dụ có thể trở thành:

1. Thêm SKU A với số lượng 1.
2. Áp dụng mã giảm giá X.
3. Xóa SKU A.
4. Xác minh giỏ hàng không còn áp dụng chiết khấu.

Chuỗi ngắn hơn giúp nhìn rõ trạng thái cũ chưa được làm mới sau khi xóa item.

## 10. Oracle khi không biết chính xác kết quả

Một thách thức của PBT là nhiều đầu vào được sinh tự động nên người viết không thể chuẩn bị trước output chính xác cho từng trường hợp. Property giải quyết bằng cách kiểm tra quan hệ hoặc bất biến thay vì một hằng số.

Các oracle có thể dùng:

- Invariant đã được xác nhận.
- Metamorphic relation.
- Model tham chiếu độc lập.
- Round-trip hoặc serialization contract.
- Bất biến dữ liệu trong cơ sở dữ liệu.
- Quan hệ giữa hai phiên bản hoặc hai cách tính độc lập.
- Hợp đồng của dịch vụ ngoài trong môi trường sandbox.

### 10.1. Tránh oracle yếu

Property như “kết quả không null” thường quá yếu. Hàm có thể trả một object không null nhưng mọi trường đều sai.

Property như “hàm không ném exception với mọi đầu vào” cũng không đúng nếu miền có đầu vào không hợp lệ cần bị từ chối. Phải xác định đầu vào nào được chấp nhận và exception hoặc lỗi nào là expected.

### 10.2. Tránh oracle trùng implementation

Nếu test tính expected bằng cách gọi lại chính hàm production hoặc sao chép nguyên thuật toán, lỗi có thể xuất hiện ở cả hai nơi.

Hãy dùng:

- Một công thức độc lập đã được xác nhận.
- Một model đơn giản theo business rule.
- Một thư viện tham chiếu khác khi phù hợp.
- Một invariant không phụ thuộc thuật toán cụ thể.
- Một số ví dụ cố định được tính và review độc lập.

Ví dụ với tính tiền, có thể kiểm tra bất biến discount không vượt subtotal và payable bằng subtotal trừ discount theo đơn vị nhỏ nhất, đồng thời giữ một số test cố định cho các quy tắc làm tròn.

## 11. Kết hợp PBT với phân lớp tương đương và giá trị biên

PBT không tự biết lớp tương đương hoặc biên nào quan trọng. Người thiết kế cần đưa kiến thức miền vào generator.

Một cách kết hợp:

1. Phân chia miền thành lớp hợp lệ và không hợp lệ.
2. Xác định các biên và độ phân giải.
3. Tạo generator cho từng lớp hoặc từng nhóm có hành vi riêng.
4. Tăng xác suất sinh các giá trị gần biên nếu framework hỗ trợ.
5. Giữ test cố định cho các điểm biên bắt buộc.
6. Viết property cho các quy tắc tổng quát trong từng lớp.

Ví dụ số lượng từ 1 đến 99:

| Nhóm | Giá trị sinh | Mục tiêu |
|---|---|---|
| Giá trị điển hình | 2–98 | Khám phá miền trong |
| Biên dưới | 1 | Xác minh giá trị nhỏ nhất hợp lệ |
| Ngay dưới biên | 0 | Xác minh từ chối |
| Biên trên | 99 | Xác minh giá trị lớn nhất hợp lệ |
| Ngay trên biên | 100 | Xác minh từ chối |

PBT có thể sinh giá trị trong tất cả nhóm, nhưng test cố định cho 0, 1, 99 và 100 giúp bảo đảm các biên quan trọng luôn được chạy, kể cả khi cấu hình generator thay đổi.

## 12. Kết hợp PBT với decision table và state transition

Decision table mô tả kết quả theo tổ hợp điều kiện; state transition mô tả hành vi theo trạng thái và sự kiện. PBT có thể sinh nhiều tổ hợp điều kiện hoặc chuỗi sự kiện để kiểm tra các quy tắc đó.

### 12.1. Property cho bảng quyết định

Giả sử quy tắc áp dụng mã giảm giá:

- Mã còn hiệu lực.
- Khách đủ điều kiện.
- Đơn đạt ngưỡng.

Property có thể là: chỉ khi cả ba điều kiện đúng thì mã được chấp nhận; trong các trường hợp khác, mã bị từ chối.

~~~python
@given(
    active=booleans(),
    eligible=booleans(),
    minimum_met=booleans(),
)
def test_coupon_requires_all_conditions(active, eligible, minimum_met):
    result = apply_coupon(active, eligible, minimum_met)
    assert result.accepted == (active and eligible and minimum_met)
~~~

Nếu có ưu tiên lỗi hoặc nhiều hành động phụ, property cần kiểm tra cả reason code và side effect. Chỉ assert accepted có thể bỏ sót việc hệ thống trả sai lý do.

### 12.2. Property cho chuyển trạng thái

Với đơn hàng, có thể định nghĩa:

- Đơn chỉ được giao khi đã thanh toán và đã được xác nhận.
- Đơn đã hủy không thể được giao.
- Chuyển trạng thái không hợp lệ phải bị từ chối và không làm thay đổi trạng thái.

Stateful generator tạo các chuỗi sự kiện như PAY, CONFIRM, CANCEL, SHIP. Sau mỗi sự kiện, kiểm tra state machine invariant và phản hồi của hệ thống.

Không nên sinh chuỗi sự kiện hoàn toàn tùy ý rồi mặc định tất cả đều phải thành công. Generator cần tạo cả sự kiện hợp lệ và không hợp lệ, cùng expected behavior tương ứng.

## 13. Property-based testing cho API và dữ liệu có cấu trúc

PBT có thể kiểm tra API bằng cách sinh payload có cấu trúc:

- JSON object với trường bắt buộc và tùy chọn.
- Mảng có độ dài khác nhau.
- Enum, null và giá trị biên.
- Quan hệ giữa các trường.
- Header, query parameter hoặc path parameter.

Các property thường hữu ích:

- Payload hợp lệ được chấp nhận và lưu đúng ngữ nghĩa.
- Payload không hợp lệ bị từ chối theo schema.
- Đọc lại bản ghi đã tạo giữ nguyên dữ liệu theo contract.
- Request lặp có hành vi idempotent nếu API cam kết.
- Một actor không thể truy cập tài nguyên ngoài phạm vi.
- Thay đổi thứ tự thuộc tính JSON không làm thay đổi ý nghĩa payload.

### 13.1. Kiểm tra schema không thay thế business rule

Một payload có thể đúng schema nhưng sai nghiệp vụ. Ví dụ start_date và end_date đều là chuỗi ngày hợp lệ, nhưng ngày kết thúc lại trước ngày bắt đầu.

Hãy có property cho:

- Schema và kiểu dữ liệu.
- Miền từng trường.
- Ràng buộc liên trường.
- Quyền và phạm vi dữ liệu.
- Trạng thái và side effect.

Không gộp mọi lỗi vào một property duy nhất nếu expected error khác nhau hoặc cần truy vết riêng.

## 14. Kiểm soát dữ liệu sinh và chi phí chạy

PBT có thể tạo rất nhiều trường hợp. Số lần chạy không tự quyết định chất lượng; cần cân bằng phạm vi khám phá, thời gian và khả năng tái hiện.

Những yếu tố cần kiểm soát:

- Số lượng ví dụ hoặc vòng lặp.
- Độ sâu cấu trúc lồng nhau.
- Kích thước danh sách hoặc chuỗi.
- Phân bố giá trị và trọng số.
- Timeout cho mỗi lần chạy.
- Giới hạn tài nguyên.
- Seed và cấu hình thu nhỏ.
- Cách xử lý exception và lỗi môi trường.

Một property chạy 100 trường hợp có generator tốt và oracle mạnh có thể hữu ích hơn property chạy 10.000 trường hợp nhưng hầu hết đầu vào vô nghĩa.

### 14.1. Tách test nhanh và test mở rộng

| Nhóm | Cấu hình gợi ý | Mục tiêu |
|---|---|---|
| Pull request / CI nhanh | Ít vòng lặp, cấu trúc nhỏ, seed xác định khi cần | Phản hồi nhanh và ổn định |
| Regression định kỳ | Nhiều vòng lặp hơn, thêm lớp dữ liệu và biên | Khám phá rộng hơn |
| Nightly / extended | Dữ liệu lớn, stateful sequence, concurrency hoặc nhiều seed | Tìm lỗi hiếm và lỗi phụ thuộc chuỗi |
| Defect regression | Phản ví dụ cố định đã thu nhỏ | Bảo vệ lỗi đã biết ở mọi lần chạy |

Đây là cách tổ chức tham khảo. Dự án cần đặt số vòng lặp và timeout theo thời gian pipeline, tài nguyên và rủi ro.

### 14.2. Quản lý ngẫu nhiên có kiểm soát

Ngẫu nhiên có thể làm test khó tái hiện nếu không lưu seed. Cần:

- Ghi seed khi test fail.
- Có cách chạy lại seed cụ thể.
- Không dùng dữ liệu bên ngoài không ổn định mà không kiểm soát.
- Giữ phản ví dụ đã shrink trong defect hoặc regression.
- Phân biệt lỗi sản phẩm với lỗi generator, timeout hoặc môi trường.

Không nên cố định một seed duy nhất cho toàn bộ vòng đời PBT vì điều đó làm giảm khả năng khám phá. Có thể dùng seed ổn định cho một số lần chạy nhanh, đồng thời dùng seed thay đổi có lưu vết cho các đợt mở rộng.

## 15. Giới hạn và rủi ro khi dùng PBT

PBT là kỹ thuật mạnh nhưng không tự động tạo ra test tốt. Những giới hạn cần nhận biết:

- **Property sai:** test có thể pass dù hành vi nghiệp vụ sai vì mệnh đề không đúng.
- **Generator lệch:** dữ liệu không đại diện miền thực tế hoặc không sinh được lớp quan trọng.
- **Oracle yếu:** chỉ kiểm tra một điều kiện quá chung.
- **Shrinking làm mất ngữ cảnh:** phản ví dụ nhỏ hơn nhưng không còn đại diện cho lỗi thực tế.
- **Tái hiện khó:** thiếu seed, version hoặc cấu hình.
- **Chi phí cao:** sinh dữ liệu lớn, gọi nhiều dịch vụ hoặc tạo nhiều trạng thái.
- **Tương tác bên ngoài:** hệ thống thanh toán, email hoặc dịch vụ production không phù hợp để nhận dữ liệu ngẫu nhiên không kiểm soát.
- **Không thay thế review nghiệp vụ:** generator không tự xác định quy tắc nào là đúng.

### 15.1. Không dùng PBT để gửi dữ liệu ngẫu nhiên vào production

Property test nên chạy trong môi trường kiểm thử, sandbox hoặc hệ thống cô lập với dữ liệu giả lập. Không gửi request ngẫu nhiên tới production nếu chưa có quy trình và quyền kiểm soát rõ ràng. Dữ liệu sinh có thể tạo giao dịch, gửi thông báo, tiêu thụ tài nguyên hoặc thay đổi trạng thái thật.

### 15.2. Không nhầm số lần chạy với mức bao phủ

Chạy nhiều lần không chứng minh mọi lớp tương đương hoặc mọi biên đã được kiểm tra. Hãy theo dõi:

- Các lớp dữ liệu đã xuất hiện.
- Các biên đã được chạm tới.
- Các nhánh hoặc trạng thái đã được kích hoạt.
- Tỷ lệ dữ liệu bị loại do precondition.
- Các tổ hợp hoặc command đã được sinh.
- Property nào chưa có oracle đủ mạnh.

Coverage của PBT nên được đánh giá theo miền và quy tắc, không chỉ theo số lượng mẫu.

## 16. Từ property failure đến test hồi quy cố định

Khi một property thất bại, cần biến kết quả thành bằng chứng có thể quản lý.

Quy trình:

1. Ghi lại property ID, seed, phiên bản và cấu hình.
2. Lấy counterexample sau shrinking.
3. Tái hiện lỗi độc lập với lần chạy ban đầu.
4. Xác nhận expected behavior từ requirement hoặc contract.
5. Tạo defect nếu hành vi vi phạm quy tắc.
6. Viết test cố định với counterexample tối thiểu.
7. Liên kết test cố định với property và defect.
8. Giữ property trong suite để tiếp tục khám phá các đầu vào khác.

Ví dụ PBT phát hiện hàm tính phí trả số âm khi subtotal rất nhỏ và tỷ lệ giảm giá ở mức cao. Sau shrinking, phản ví dụ còn:

~~~text
subtotal = 1 đơn vị tiền nhỏ nhất
discount_rate = 100%
~~~

Nếu chính sách cho phép giảm 100%, payable phải bằng 0, không được âm. Có thể tạo test cố định:

~~~python
def test_full_discount_never_creates_negative_payable():
    result = calculate_payable(subtotal=1, discount_rate=100)
    assert result.payable == 0
~~~

Property tổng quát vẫn tiếp tục kiểm tra nhiều subtotal và discount rate trong miền.

## 17. Mẫu đặc tả property có truy vết

Trước khi triển khai bằng framework, hãy mô tả property bằng ngôn ngữ kiểm thử:

| Trường | Nội dung |
|---|---|
| Property ID | Mã duy nhất của thuộc tính |
| Requirement / Rule | Yêu cầu hoặc quy tắc nguồn |
| Business invariant | Điều kiện phải luôn đúng |
| Input domain | Miền và kiểu dữ liệu |
| Preconditions | Ràng buộc trước khi thực hiện |
| Generator | Cách sinh dữ liệu hoặc chuỗi hành động |
| Action | Hàm, API hoặc workflow được gọi |
| Oracle | Mệnh đề hoặc quan hệ dùng để đánh giá |
| Shrinking | Cách thu nhỏ hoặc điều kiện cần giữ |
| Reproducibility | Seed, counterexample và cấu hình |
| Risk | Mức rủi ro và lý do |
| Regression link | Test cố định hoặc defect liên quan |

Ví dụ:

| Thuộc tính | Giá trị |
|---|---|
| Property ID | PROP-ORDER-QTY-001 |
| Requirement | REQ-ORDER-QTY-01 |
| Invariant | Số lượng đơn đã xác nhận nằm trong miền 1–8 |
| Input domain | Số nguyên từ 1 đến 8 |
| Generator | Sinh quantity trong miền; sản phẩm Active và đủ tồn kho |
| Action | Tạo đơn hàng |
| Oracle | Đơn được tạo với đúng quantity đầu vào |
| Shrinking | Giảm quantity về giá trị nhỏ hơn nhưng vẫn tái hiện lỗi |
| Risk | Sai số lượng có thể ảnh hưởng tồn kho và thanh toán |
| Regression link | Test cố định cho defect nếu PBT tìm được counterexample |

## 18. Ví dụ hoàn chỉnh: property cho giỏ hàng

Giả sử quy tắc nghiệp vụ:

- Mỗi SKU có đơn giá không âm.
- Số lượng của mỗi SKU là số nguyên dương.
- Tổng trước chiết khấu bằng tổng thành tiền của các dòng.
- Xóa một SKU khỏi giỏ thì SKU đó không còn đóng góp vào tổng.
- Áp dụng cùng một mã giảm giá hai lần không được nhân đôi mức giảm nếu contract quy định thao tác idempotent.

### 18.1. Các property có thể kiểm tra

| Property | Mệnh đề |
|---|---|
| PROP-CART-001 | Tổng trước chiết khấu bằng tổng các dòng |
| PROP-CART-002 | Xóa một SKU làm SKU đó biến mất khỏi giỏ |
| PROP-CART-003 | Số lượng mỗi dòng luôn là số nguyên dương |
| PROP-CART-004 | Giá trị tổng không âm |
| PROP-CART-005 | Áp dụng lại cùng mã không nhân đôi chiết khấu nếu contract quy định idempotent |
| PROP-CART-006 | Serialize rồi deserialize giữ nguyên ngữ nghĩa giỏ hàng |

### 18.2. Ví dụ property tổng tiền

~~~python
@given(cart=valid_carts())
def test_cart_subtotal_equals_sum_of_lines(cart):
    expected = sum(
        item.unit_price * item.quantity
        for item in cart.items
    )
    actual = calculate_subtotal(cart)
    assert actual == expected
~~~

Để oracle độc lập, calculate_subtotal trong test không nên gọi lại chính helper production dùng để tính từng dòng. Cần kiểm tra đơn vị tiền nhỏ nhất và quy tắc làm tròn nếu có.

### 18.3. Ví dụ property xóa SKU

~~~python
@given(cart=non_empty_carts(), sku=existing_skus())
def test_removed_sku_does_not_contribute(cart, sku):
    updated = remove_item(cart, sku)
    assert sku not in updated.items
    assert updated.subtotal == sum(
        item.unit_price * item.quantity
        for item in updated.items.values()
    )
~~~

Generator cần bảo đảm SKU thuộc giỏ. Nếu muốn kiểm tra xóa SKU không tồn tại, hãy tạo property riêng với expected result tương ứng.

## 19. Kết hợp ví dụ cố định và property trong chiến lược test

Một bộ kiểm thử cân bằng có thể được tổ chức như sau:

| Loại test | Vai trò | Ví dụ |
|---|---|---|
| Example-based | Bảo vệ tình huống và expected result cụ thể | Đơn 2 sản phẩm có tổng 200.000 VND |
| Boundary tests | Bảo vệ các điểm chuyển quan trọng | Số lượng 0, 1, 8, 9 |
| Property-based | Khám phá nhiều giá trị và kiểm tra bất biến | Tổng giỏ bằng tổng các dòng |
| Stateful property | Kiểm tra chuỗi thao tác và trạng thái | Thêm, xóa, áp dụng mã, bỏ mã |
| Regression example | Bảo vệ counterexample đã phát hiện | Đầu vào nhỏ nhất làm payable âm |
| Exploratory testing | Tìm rủi ro và giả thuyết mới | Thử luồng hiếm hoặc tương tác bất thường |

Không cần đưa mọi property vào cùng pipeline. Hãy phân loại theo thời gian chạy, độ ổn định và rủi ro.

### 19.1. Một ví dụ có thể hỗ trợ nhiều mục tiêu

Một counterexample do PBT tìm ra có thể được giữ thành regression example, đồng thời làm cơ sở để cải thiện generator hoặc property. Điều đó không tạo ra hai test trùng lặp nếu:

- Regression example kiểm tra lỗi cụ thể nhanh chóng.
- Property kiểm tra quy tắc tổng quát trên miền rộng.

Nếu cả hai chỉ chạy cùng một đầu vào và cùng một assertion, cần xem lại giá trị bổ sung của test.

## 20. Những sai lầm thường gặp

- **Viết property quá chung:** chỉ kiểm tra kết quả không null hoặc không exception.
- **Generator không phản ánh miền:** sinh dữ liệu vô nghĩa hoặc bỏ sót lớp quan trọng.
- **Chỉ sinh dữ liệu hợp lệ:** không kiểm tra validation và từ chối dữ liệu sai.
- **Bỏ qua biên:** giá trị ngẫu nhiên ít chạm đúng giới hạn.
- **Property lặp lại implementation:** oracle và code cùng chứa một lỗi.
- **Không ghi seed:** không tái hiện được lần thất bại.
- **Bỏ counterexample sau khi sửa:** mất bằng chứng cho regression đã biết.
- **Tin shrinking tuyệt đối:** phản ví dụ nhỏ có thể không còn giữ ngữ cảnh lỗi.
- **Dùng model không độc lập:** model tham chiếu có thể lặp lại lỗi production.
- **Sinh chuỗi trạng thái không có quy tắc:** test thất bại vì command không hợp lệ ngoài mục tiêu.
- **Chạy quá nhiều vòng lặp mà không đo coverage:** tăng thời gian nhưng không tăng giá trị khám phá.
- **Dùng dữ liệu ngẫu nhiên trên production:** có thể tạo giao dịch hoặc side effect thật.
- **Thay thế toàn bộ ví dụ cố định bằng PBT:** mất các acceptance case và regression quan trọng, dễ đọc.

## 21. Checklist thiết kế property-based test

| Nhóm | Câu hỏi rà soát |
|---|---|
| Requirement | Property bắt nguồn từ yêu cầu hoặc quy tắc đã xác nhận chưa? |
| Miền | Kiểu dữ liệu, miền hợp lệ và điều kiện áp dụng đã rõ chưa? |
| Generator | Generator có tạo dữ liệu đại diện cho từng lớp quan trọng không? |
| Constraints | Quan hệ liên trường và trạng thái hợp lệ có được mô hình hóa không? |
| Dữ liệu âm | Có generator hoặc test riêng cho đầu vào không hợp lệ không? |
| Biên | Giá trị ngay dưới, tại và trên biên có được bảo đảm xuất hiện không? |
| Property | Mệnh đề có đủ mạnh để phát hiện lỗi có ý nghĩa không? |
| Oracle | Có độc lập với implementation và dựa trên contract không? |
| Shrinking | Phản ví dụ có thể thu nhỏ mà giữ điều kiện lỗi không? |
| Seed | Có lưu và chạy lại được seed hoặc counterexample không? |
| Stateful | Command, precondition và model state có rõ không? |
| Metamorphic | Quan hệ giữa các lần chạy có đúng theo nghiệp vụ không? |
| Side effects | Test có chạy trong môi trường cô lập và kiểm soát side effect không? |
| Chi phí | Số vòng lặp, kích thước dữ liệu và timeout có phù hợp không? |
| Regression | Counterexample đã xác nhận có test cố định và liên kết defect không? |
| Truy vết | Property ID, requirement, risk và test run có liên kết không? |

## 22. Quy trình thực hành

Khi áp dụng property-based testing cho một chức năng:

1. Xác định requirement, business rule hoặc invariant cần kiểm tra.
2. Viết property bằng ngôn ngữ rõ ràng trước khi chọn framework.
3. Định nghĩa miền đầu vào, lớp hợp lệ, lớp không hợp lệ và ràng buộc.
4. Xây generator đại diện cho miền, có chú ý đến biên và dữ liệu hiếm.
5. Chọn oracle độc lập như invariant, metamorphic relation hoặc model tham chiếu.
6. Bổ sung ví dụ cố định cho acceptance case và biên bắt buộc.
7. Chạy property với số lần lặp và kích thước dữ liệu phù hợp.
8. Khi thất bại, lưu seed, counterexample, version và cấu hình.
9. Dùng shrinking để thu nhỏ tình huống nhưng giữ điều kiện kích hoạt.
10. Xác nhận lỗi với requirement và tạo regression test cố định.
11. Giữ property trong suite để tiếp tục khám phá các đầu vào khác.
12. Đo độ bao phủ theo lớp, biên, trạng thái và property; điều chỉnh generator khi cần.
13. Đưa test vào CI, regression định kỳ hoặc suite mở rộng theo chi phí và rủi ro.
14. Rà soát lại property, generator và oracle khi nghiệp vụ thay đổi.

Property-based testing mở rộng khả năng khám phá bằng cách kiểm tra các quy tắc tổng quát trên nhiều đầu vào được sinh tự động. Kiểm thử theo ví dụ cố định vẫn cần thiết để bảo vệ acceptance case, biên và lỗi đã biết. Khi kết hợp generator đúng miền, property có ý nghĩa, shrinking có kiểm soát và khả năng tái hiện bằng seed, nhóm có thể tìm được phản ví dụ mới, chuyển chúng thành test hồi quy và duy trì bộ test có đầu vào, expected result cùng khả năng truy vết rõ ràng.
