# Nhận diện test chạy qua mã nhưng không kiểm tra kết quả

## Mục tiêu học tập

Sau bài học, bạn có thể phân biệt việc một test thực thi được mã với việc test thực sự xác minh hành vi; nhận ra các dấu hiệu của test thiếu assertion hoặc assertion quá yếu; dùng kiểm thử đột biến (Mutation Testing) để đánh giá liệu bộ test có phát hiện những thay đổi nhỏ nhưng có ý nghĩa trong chương trình hay không; đọc và phân loại mutant bị kill, sống sót, tương đương hoặc chưa được thực thi; tăng chất lượng expected result; và chuyển các khoảng trống được phát hiện thành test case có dữ liệu, kết quả mong đợi và khả năng truy vết rõ ràng.

## 1. Chạy qua mã không đồng nghĩa với kiểm tra đúng

Một test có thể gọi đúng hàm, đi qua nhiều dòng lệnh và thậm chí làm tăng line coverage hoặc branch coverage, nhưng vẫn không phát hiện chương trình trả kết quả sai. Nguyên nhân thường là test không có assertion, assertion không liên quan tới yêu cầu hoặc assertion chỉ kiểm tra một dấu hiệu quá chung.

Ví dụ:

~~~python
def test_calculate_total():
    calculate_total(price=100, quantity=2, discount=0.10)
~~~

Test này gọi hàm nhưng không kiểm tra giá trị trả về. Nếu hàm trả 180, 200, 0 hoặc một giá trị sai khác mà không ném exception, test vẫn có thể pass.

Một ví dụ khác có assertion nhưng vẫn yếu:

~~~python
def test_calculate_total():
    result = calculate_total(price=100, quantity=2, discount=0.10)
    assert result is not None
~~~

Assertion chỉ chứng minh hàm trả về một giá trị khác None. Nó không chứng minh phép tính chiết khấu đúng.

Nếu hợp đồng quy định tổng tiền phải bằng 180, một kiểm tra có ý nghĩa hơn là:

~~~python
def test_calculate_total_applies_discount():
    result = calculate_total(price=100, quantity=2, discount=0.10)
    assert result == 180
~~~

Sự khác biệt nằm ở điều test chứng minh được. Test đầu chỉ chứng minh đường gọi đã chạy. Test thứ hai kiểm tra một kết quả quan sát được theo quy tắc nghiệp vụ.

Trong thiết kế test, cần tách hai câu hỏi:

- **Execution:** test đã thực thi phần mã cần kiểm tra chưa?
- **Verification:** test có phát hiện được khi hành vi của phần mã đó sai không?

Line coverage và branch coverage chủ yếu trả lời câu hỏi thứ nhất. Assertion, oracle và kỹ thuật như Mutation Testing giúp đánh giá câu hỏi thứ hai.

## 2. Dấu hiệu của test chạy nhưng không kiểm tra kết quả

Một test yếu không nhất thiết hoàn toàn không có assertion. Nhiều test có assertion nhưng vẫn bỏ qua lỗi quan trọng vì kiểm tra sai thuộc tính hoặc chỉ kiểm tra một phần kết quả.

### 2.1. Gọi hàm rồi kết thúc

~~~python
def test_create_invoice():
    create_invoice(customer_id="C-100", items=[{"sku": "A1", "qty": 2}])
~~~

Test có thể thực thi toàn bộ luồng tạo hóa đơn nhưng không xác minh hóa đơn có được tạo, tổng tiền có đúng hay dữ liệu có được lưu đúng hay không.

Cách cải thiện:
- Kiểm tra kết quả trả về.
- Truy vấn trạng thái đã lưu nếu đó là hành vi cần xác minh.
- Kiểm tra các tác động phụ được yêu cầu.
- Xác minh các bất biến sau thao tác.

Không phải test nào cũng cần kiểm tra mọi thứ. Nhưng mỗi test cần có ít nhất một kết quả có ý nghĩa tương ứng với mục tiêu đã nêu.

### 2.2. Chỉ kiểm tra không có exception

~~~python
def test_transfer_money():
    transfer(source="A", target="B", amount=50)
~~~

Nếu hàm không ném exception, test pass. Nhưng tiền có thể bị trừ khỏi tài khoản A mà không được cộng vào B; hoặc tiền có thể bị cộng hai lần vào B.

Không có exception chỉ chứng minh thao tác không kết thúc bằng một ngoại lệ được truyền ra ngoài. Nó không chứng minh giao dịch thành công đúng.

Với giao dịch chuyển tiền, các kết quả cần kiểm tra có thể gồm:
- Số dư tài khoản nguồn giảm đúng 50.
- Số dư tài khoản đích tăng đúng 50.
- Tổng số dư được bảo toàn nếu không có phí.
- Chỉ một giao dịch được ghi nhận.
- Mã giao dịch và trạng thái phản hồi phù hợp.

### 2.3. Assertion quá rộng

~~~python
assert result >= 0
~~~

Nếu kết quả mong đợi là 180, assertion trên vẫn pass với 200 hoặc 500. Test chỉ kiểm tra một giới hạn rất rộng, không kiểm tra quy tắc tính toán cụ thể.

Một assertion quá rộng có thể hữu ích khi đó đúng là invariant cần bảo vệ, nhưng không nên dùng nó thay cho expected result chi tiết khi yêu cầu quy định giá trị cụ thể.

### 2.4. Chỉ kiểm tra HTTP status hoặc thông báo chung

~~~python
response = client.post("/checkout", json=payload)
assert response.status_code == 200
~~~

Status 200 không bảo đảm response body có tổng tiền, mã đơn, số lượng hoặc trạng thái đúng. Backend có thể trả HTTP 200 với tổng tiền sai hoặc tạo hai đơn.

Hãy kiểm tra cả phần hợp đồng có ý nghĩa:
- Status code.
- Schema và trường bắt buộc.
- Giá trị nghiệp vụ quan trọng.
- Trạng thái dữ liệu sau request.
- Tác động phụ như giữ tồn kho hoặc phát sự kiện.

### 2.5. Kiểm tra một giá trị nhưng bỏ qua tác động phụ

Một test có thể xác minh response thành công nhưng không kiểm tra dữ liệu đã lưu hoặc event đã phát. Ví dụ, API trả tổng tiền đúng nhưng không giữ tồn kho; hoặc gửi email hai lần.

Hãy xác định tác động phụ nào thuộc hợp đồng của thao tác và kiểm tra chúng tại ranh giới phù hợp. Không cần kiểm tra chi tiết nội bộ không thuộc hợp đồng, nhưng phải xác minh các hậu quả mà người dùng hoặc hệ thống khác quan sát được.

### 2.6. Assertion không liên quan tới yêu cầu

Tên test là “từ chối số lượng bằng 0”, nhưng assertion chỉ kiểm tra response không rỗng. Test có thể pass dù API chấp nhận số lượng 0.

Tên test, dữ liệu và assertion cần nhất quán:
- Tên test nói hành vi nào.
- Dữ liệu kích hoạt hành vi đó.
- Expected result mô tả điều phải xảy ra.
- Assertion kiểm tra đúng expected result.

### 2.7. Bắt exception quá rộng

~~~python
def test_parse_invalid_input():
    try:
        parse_payload("bad")
    except Exception:
        pass
~~~

Test này pass khi bất kỳ exception nào xảy ra, kể cả lỗi lập trình như AttributeError hoặc lỗi kết nối không liên quan. Nó có thể che lỗi mà test cần phát hiện.

Nếu hợp đồng yêu cầu dữ liệu sai phải bị từ chối bằng một loại lỗi cụ thể, hãy kiểm tra chính xác loại lỗi hoặc mã lỗi đó. Những exception bất ngờ phải làm test thất bại.

### 2.8. Assertion chỉ xác minh mock đã được gọi

~~~python
def test_send_notification():
    service.send_notification(user_id="U-1", message="Paid")
    notifier.send.assert_called()
~~~

Mock được gọi không chứng minh thông báo đúng nội dung, đúng người nhận hoặc đúng số lần. Hãy xác minh các tham số và số lần gọi nếu chúng là hợp đồng, đồng thời kiểm tra kết quả nghiệp vụ nếu có thể quan sát.

Không nên dùng mock để thay thế mọi assertion về trạng thái thực tế. Mock phù hợp để kiểm tra tương tác với phụ thuộc; kết quả cuối vẫn cần được xác minh ở mức phù hợp.

## 3. Coverage và chất lượng assertion trả lời hai câu hỏi khác nhau

Coverage đo phần mã hoặc cấu trúc điều khiển đã được thực thi trong một lần chạy. Nó hữu ích để tìm vùng chưa được test chạm tới, nhưng không tự đánh giá assertion có đủ mạnh hay không.

| Tín hiệu | Điều nó cho biết | Điều nó không chứng minh |
|---|---|---|
| Line coverage | Dòng mã đã được thực thi | Giá trị trả về hoặc trạng thái là đúng |
| Branch coverage | Các hướng nhánh đã được thực thi | Từng điều kiện thành phần đã được kiểm tra độc lập |
| Test pass | Các kiểm tra hiện tại không phát hiện lỗi | Bộ test có thể phát hiện mọi sai lệch có ý nghĩa |
| Assertion count | Có một số assertion được chạy | Assertion kiểm tra đúng yêu cầu |
| Mutation result | Bộ test phát hiện hay bỏ sót các thay đổi được tạo | Không còn lỗi thực tế trong chương trình |

Ví dụ, một bộ test gọi hàm tính giá và đi qua cả hai hướng của các nhánh. Line coverage và branch coverage có thể đạt 100%. Nhưng nếu assertion chỉ kiểm tra kết quả không phải None, thay đổi phép trừ giảm giá thành phép cộng vẫn có thể không làm test thất bại.

Do đó, coverage cao có thể đi cùng với bộ test yếu. Cần kiểm tra cả việc test đã đi đến đâu và test sẽ phản ứng ra sao nếu hành vi bị thay đổi.

## 4. Mutation Testing là gì?

**Mutation Testing (kiểm thử đột biến)** là kỹ thuật đánh giá sức phát hiện lỗi của bộ test bằng cách tạo các phiên bản chương trình đã bị thay đổi nhỏ, có chủ đích. Mỗi phiên bản thay đổi được gọi là một **mutant (bản đột biến)**.

Một mutant thường mô phỏng một lỗi lập trình đơn giản nhưng có ý nghĩa, ví dụ:
- Thay phép cộng bằng phép trừ.
- Thay điều kiện lớn hơn bằng lớn hơn hoặc bằng.
- Đảo điều kiện true/false.
- Thay một hằng số.
- Bỏ một câu lệnh.
- Thay giá trị trả về.
- Thay toán tử logic AND bằng OR.

Sau khi tạo mutant, công cụ chạy bộ test. Nếu test phát hiện sự thay đổi và thất bại, mutant được xem là **killed (bị tiêu diệt)**. Nếu toàn bộ test vẫn pass, mutant được xem là **survived (sống sót)** theo kết quả chạy đó.

Mutant sống sót là tín hiệu cần điều tra. Có thể test chưa kiểm tra hành vi bị thay đổi, dữ liệu test chưa đi tới đoạn mã đó, assertion quá yếu hoặc mutant tương đương với chương trình gốc trong miền hành vi đang xét.

Mutation Testing đặt ra một câu hỏi thực tế:

**Nếu một lỗi nhỏ được đưa vào đoạn mã này, bộ test hiện tại có phát hiện ra không?**

Kỹ thuật này đặc biệt hữu ích khi test đã đạt coverage cao nhưng nhóm chưa chắc các assertion có kiểm tra đúng kết quả.

## 5. Mutation Testing hoạt động như thế nào?

Một quy trình mutation testing thường có các bước:

1. Chạy bộ test trên mã gốc để xác nhận baseline pass.
2. Chọn phạm vi mã cần đánh giá.
3. Công cụ tạo mutant bằng các mutation operator.
4. Chạy bộ test với từng mutant.
5. Ghi nhận mutant bị kill, sống sót, không biên dịch hoặc không thể đánh giá.
6. Phân tích mutant sống sót và xác định test gap.
7. Bổ sung assertion hoặc test case có expected result phù hợp.
8. Chạy lại test gốc và mutation testing để xác nhận cải thiện.

### 5.1. Baseline phải pass trước

Nếu bộ test đã thất bại trên mã gốc, không thể kết luận kết quả của mutant một cách đáng tin cậy. Một lỗi fixture, cấu hình hoặc test flaky có thể làm mutant bị kill giả.

Trước khi chạy mutation testing:
- Chạy toàn bộ test liên quan trên mã gốc.
- Xác nhận môi trường và dữ liệu khởi tạo ổn định.
- Ghi lại phiên bản mã, cấu hình và phạm vi test.
- Xử lý các test không ổn định.
- Đảm bảo kết quả baseline có thể tái hiện.

### 5.2. Tạo mutant

Công cụ áp dụng các thay đổi nhỏ tại những vị trí phù hợp. Ví dụ, mã gốc:

~~~python
if quantity <= 0:
    raise ValueError("quantity must be positive")
~~~

Mutant có thể thay điều kiện:

~~~python
if quantity < 0:
    raise ValueError("quantity must be positive")
~~~

Thay đổi này làm quantity bằng 0 được chấp nhận thay vì bị từ chối. Nếu hợp đồng yêu cầu quantity phải lớn hơn 0, một test kiểm tra giá trị 0 phải phát hiện được mutant.

### 5.3. Chạy test và phân loại

| Kết quả | Ý nghĩa | Việc cần làm |
|---|---|---|
| Killed | Ít nhất một test phát hiện thay đổi | Xem test nào kill và assertion nào chứng minh hành vi |
| Survived | Bộ test vẫn pass | Tìm assertion thiếu, dữ liệu chưa kích hoạt hoặc mutant tương đương |
| No coverage / not reached | Test không thực thi vị trí mutant | Bổ sung test kích hoạt đường đi nếu hành vi thuộc phạm vi |
| Compile error / invalid mutant | Bản thay đổi không chạy được | Phân loại riêng theo công cụ; không coi là bằng chứng test tốt |
| Timeout / inconclusive | Không xác định được kết quả đáng tin cậy | Điều tra hạ tầng, giới hạn hoặc test không ổn định |

Một số công cụ gộp các trường hợp vào nhóm survived hoặc bỏ qua mutant không hợp lệ. Khi báo cáo, cần giữ cách phân loại cụ thể mà công cụ cung cấp để tránh diễn giải sai.

## 6. Ví dụ xuyên suốt: test tính tổng tiền nhưng bỏ sót lỗi giảm giá

Giả sử chức năng tính giá cuối cùng có hợp đồng:

- Đơn giá phải không âm.
- Số lượng phải lớn hơn 0.
- Tỷ lệ giảm giá nằm trong khoảng từ 0 đến 1.
- Tổng trước giảm giá bằng đơn giá nhân số lượng.
- Tổng sau giảm giá bằng tổng trước giảm giá nhân với phần còn lại sau chiết khấu.
- Kết quả được làm tròn đến hai chữ số thập phân.

Mã minh họa:

~~~python
def calculate_total(price, quantity, discount_rate):
    if price < 0:
        raise ValueError("price must be non-negative")

    if quantity <= 0:
        raise ValueError("quantity must be positive")

    if not 0 <= discount_rate <= 1:
        raise ValueError("invalid discount rate")

    subtotal = price * quantity
    total = subtotal * (1 - discount_rate)
    return round(total, 2)
~~~

Với price = 100, quantity = 2 và discount_rate = 0.10, kết quả mong đợi là 180.00.

Đây là mã minh họa để giải thích mutation. Với tiền tệ trong sản phẩm thực tế, nên dùng kiểu thập phân chính xác như Decimal hoặc lưu số tiền theo đơn vị nhỏ nhất (ví dụ đồng hoặc cent), đồng thời xác định rõ quy tắc làm tròn.

### 6.1. Test yếu vẫn pass

~~~python
def test_calculate_total():
    result = calculate_total(100, 2, 0.10)
    assert result >= 0
~~~

Test này có thực thi:
- Kiểm tra price.
- Kiểm tra quantity.
- Kiểm tra discount_rate.
- Tính subtotal.
- Tính total.
- Trả về kết quả.

Nhưng assertion chỉ kiểm tra kết quả không âm. Nếu dòng tính giảm giá bị xóa:

~~~python
total = subtotal
~~~

Kết quả mutant là 200.00. Test yếu vẫn pass vì 200 lớn hơn hoặc bằng 0.

Nếu công cụ tạo mutant thay phép nhân bằng phép cộng:

~~~python
total = subtotal + (1 - discount_rate)
~~~

Test yếu cũng có thể pass vì kết quả vẫn không âm. Như vậy, test chạy qua logic giảm giá nhưng không kiểm tra kết quả giảm giá.

### 6.2. Assertion kiểm tra đúng quy tắc

~~~python
def test_calculate_total_applies_discount():
    result = calculate_total(100, 2, 0.10)
    assert result == 180.00
~~~

Mutant bỏ giảm giá trả 200.00 và làm test thất bại. Mutant thay phép toán cũng làm kết quả khác 180.00. Test đã phát hiện được thay đổi có ý nghĩa.

Có thể bổ sung các ca độc lập:

~~~python
def test_calculate_total_without_discount():
    assert calculate_total(100, 2, 0) == 200.00

def test_calculate_total_keeps_two_decimal_places():
    assert calculate_total(10.25, 1, 0) == 10.25

def test_calculate_total_rejects_zero_quantity():
    with pytest.raises(ValueError):
        calculate_total(100, 0, 0.10)

def test_calculate_total_rejects_discount_above_one():
    with pytest.raises(ValueError):
        calculate_total(100, 2, 1.10)
~~~

Các test này kiểm tra:
- Trường hợp không giảm giá.
- Biên quantity bằng 0.
- Biên discount_rate vượt giới hạn.
- Kết quả số học cụ thể.

### 6.3. Từ mutant tới test gap

| Mutant | Kết quả của mã gốc | Test yếu | Test cải thiện |
|---|---:|---|---|
| Bỏ phép tính giảm giá | 200.00 thay vì 180.00 | Sống sót | Bị kill bởi assertion bằng 180.00 |
| Đổi quantity <= 0 thành quantity < 0 | quantity = 0 được chấp nhận | Sống sót nếu chỉ dùng dữ liệu hợp lệ | Bị kill bởi test quantity = 0 |
| Chấp nhận discount_rate > 1 | Không đúng hợp đồng | Sống sót nếu không có dữ liệu vượt ngưỡng | Bị kill bởi test discount_rate = 1.10 |
| Thay round(..., 2) thành round(..., 0) | Mất độ chính xác hai chữ số | Có thể sống sót với dữ liệu cho kết quả nguyên | Bị kill bởi test có kết quả thập phân |

Bảng này cho thấy mutant không chỉ báo “thiếu test”. Nó gợi ý dạng dữ liệu và expected result cần bổ sung.

## 7. Các mutation operator thường gặp

Mutation operator là quy tắc tạo thay đổi nhỏ trong mã nguồn. Các operator cụ thể phụ thuộc ngôn ngữ và công cụ.

### 7.1. Toán tử số học

- Cộng thành trừ.
- Nhân thành chia.
- Chia thành nhân.
- Thay phép modulo.
- Xóa phép toán hoặc thay bằng một toán hạng.

Ví dụ:

~~~python
total = price * quantity
~~~

Mutant:

~~~python
total = price + quantity
~~~

Test cần chọn dữ liệu mà hai biểu thức cho kết quả khác nhau và kiểm tra expected total.

### 7.2. Toán tử so sánh

- Lớn hơn thành lớn hơn hoặc bằng.
- Nhỏ hơn thành nhỏ hơn hoặc bằng.
- Bằng thành khác.
- Thay một phía của điều kiện biên.

Ví dụ:

~~~python
if age >= 18:
    allow_access()
~~~

Mutant:

~~~python
if age > 18:
    allow_access()
~~~

Một test chỉ dùng age = 25 không phát hiện khác biệt. Cần test age = 18 để kiểm tra ranh giới.

### 7.3. Toán tử logic

- AND thành OR.
- OR thành AND.
- Đảo điều kiện.
- Bỏ một điều kiện thành phần.

Ví dụ:

~~~python
if is_active and has_permission:
    grant_access()
~~~

Mutant:

~~~python
if is_active or has_permission:
    grant_access()
~~~

Cần thiết kế dữ liệu để phân biệt các tổ hợp điều kiện, đặc biệt các trường hợp chỉ một điều kiện đúng.

### 7.4. Hằng số và giá trị biên

- Thay 0 thành 1.
- Thay giới hạn 100 thành 99 hoặc 101.
- Thay hệ số chiết khấu.
- Thay số chữ số làm tròn.
- Thay thời gian timeout.

Ví dụ:

~~~python
if retry_count < 3:
    retry()
~~~

Mutant:

~~~python
if retry_count < 4:
    retry()
~~~

Test cần kiểm tra số lần retry tại ranh giới để phân biệt.

### 7.5. Giá trị trả về và câu lệnh

- Thay true bằng false.
- Thay giá trị trả về bằng null hoặc giá trị mặc định.
- Xóa câu lệnh.
- Bỏ cập nhật trạng thái.
- Bỏ lời gọi phát sự kiện.
- Thay thứ tự xử lý nếu công cụ hỗ trợ loại mutation đó.

Ví dụ:

~~~python
account.balance -= amount
~~~

Mutant bỏ câu lệnh trên. Test chỉ kiểm tra response SUCCESS có thể vẫn pass. Test phải xác minh số dư sau giao dịch.

### 7.6. Mutation trong cấu trúc điều khiển

Công cụ có thể thay điều kiện vòng lặp, xóa nhánh, thay lệnh break hoặc thay thứ tự biểu thức. Các mutant này có thể phát hiện test thiếu ca lặp 0 lần, một lần, nhiều lần hoặc test không kiểm tra trạng thái cuối.

Không phải công cụ nào cũng hỗ trợ cùng operator. Khi đọc báo cáo, hãy xem danh sách operator và vị trí mutation thực tế.

## 8. Mutant bị kill, sống sót và tương đương

### 8.1. Killed mutant

Mutant bị kill khi bộ test tạo ra kết quả thất bại do sự thay đổi đó. Ví dụ, test mong đợi 180 nhưng mutant trả 200.

Cần xem:
- Test nào đã kill mutant.
- Assertion nào thất bại.
- Failure có liên quan tới hành vi mutant thay đổi không.
- Test có thất bại vì lỗi môi trường hoặc timeout ngẫu nhiên không.

Một mutant bị kill là bằng chứng test phát hiện được thay đổi cụ thể đó. Nó không tự chứng minh test bao phủ mọi biến thể liên quan.

### 8.2. Survived mutant

Mutant sống sót khi bộ test hoàn thành mà không phát hiện thay đổi. Đây là điểm cần điều tra kỹ.

Các nguyên nhân thường gặp:
- Không có test đi qua vị trí mutant.
- Test đi qua nhưng không kiểm tra kết quả bị thay đổi.
- Assertion quá rộng.
- Dữ liệu không kích hoạt điều kiện khác biệt.
- Test chỉ kiểm tra response chung mà bỏ qua trạng thái hoặc tác động phụ.
- Mutant không làm thay đổi hành vi quan sát được trong miền đang xét.

Không nên tự động thêm một test cho mỗi mutant sống sót. Trước hết hãy xác định thay đổi có ý nghĩa theo hợp đồng và có thể quan sát được không.

### 8.3. Equivalent mutant

**Equivalent mutant (mutant tương đương)** là mutant có thay đổi mã nguồn nhưng không làm thay đổi hành vi quan sát được trong phạm vi đầu vào và hợp đồng đang xét.

Ví dụ, nếu một biến luôn được xác nhận là dương trước một biểu thức, thay đổi một điều kiện kiểm tra dấu ở đoạn sau có thể không làm thay đổi hành vi nào có thể đạt tới. Mutant đó có thể tương đương trong miền chương trình thực tế.

Equivalent mutant không thể bị kill bằng một test hợp lệ nếu nó thực sự không tạo khác biệt quan sát được. Cần ghi lý do phân loại và không coi nó là bằng chứng test yếu.

Việc xác định tương đương có thể khó. Nếu chưa chứng minh được, hãy ghi là chưa phân loại thay vì tùy tiện bỏ qua.

### 8.4. Mutant không được thực thi

Một mutant có thể nằm trong đoạn mã mà bộ test không bao giờ chạy tới. Một số công cụ đánh dấu là survived; một số công cụ cung cấp trạng thái riêng như no coverage hoặc not reached.

Đây là vấn đề về khả năng tiếp cận:
- Test thiếu dữ liệu kích hoạt.
- Tiền điều kiện hoặc fixture không đúng.
- Đường đi không thể đạt theo yêu cầu.
- Phạm vi test chọn chưa bao gồm chức năng đó.

Nếu đoạn mã thuộc phạm vi cần kiểm tra, bổ sung test kích hoạt hành vi trước khi đánh giá assertion.

## 9. Mutation score và cách đọc đúng

Mutation score là một chỉ số tóm tắt tỷ lệ mutant có ý nghĩa đã bị bộ test phát hiện.

Một cách tính phổ biến:

\[
Mutation\ Score = \frac{Killed\ Mutants}{Non\text{-}Equivalent\ Mutants} \times 100\%
\]

Trong đó mẫu số thường gồm mutant bị kill và mutant sống sót, sau khi loại những mutant được xác nhận là equivalent hoặc không hợp lệ theo quy ước của công cụ.

Ví dụ:
- Tổng mutant được tạo: 100.
- Mutant equivalent đã xác nhận: 10.
- Mutant không hợp lệ hoặc không thể đánh giá: 5.
- Mutant bị kill: 68.
- Mutant sống sót: 17.

Số mutant không equivalent có thể đánh giá là 85. Mutation score là:

\[
\frac{68}{85} \times 100\% = 80\%
\]

### 9.1. Không diễn giải score như tỷ lệ lỗi thật

Mutation score 80% không có nghĩa 20% lỗi thực tế còn tồn tại hoặc phần mềm đạt chất lượng 80%. Chỉ số này đo khả năng bộ test phát hiện một tập thay đổi được công cụ sinh ra.

Score phụ thuộc:
- Bộ mutation operator.
- Vị trí mã được chọn.
- Phạm vi test chạy.
- Chất lượng và tính đại diện của mutant.
- Cách phân loại equivalent mutant.
- Cấu hình công cụ và ngôn ngữ.

Hai dự án có cùng score có thể có mức rủi ro và chất lượng test khác nhau.

### 9.2. So sánh theo cùng điều kiện

Khi theo dõi xu hướng, hãy giữ nhất quán:
- Phạm vi mã.
- Bộ mutation operator.
- Phiên bản công cụ.
- Cấu hình.
- Bộ test.
- Cách phân loại mutant.
- Quy tắc loại mutant không hợp lệ.

Nếu thay đổi cấu hình hoặc phạm vi, ghi chú rõ để tránh so sánh sai.

### 9.3. Dùng score để tìm vùng cần cải thiện

Mutation score hữu ích nhất khi kết hợp với danh sách mutant sống sót. Hãy ưu tiên các mutant:
- Ảnh hưởng quy tắc nghiệp vụ quan trọng.
- Nằm ở logic tính tiền, phân quyền hoặc cập nhật trạng thái.
- Có khả năng tạo tác động phụ lớn.
- Tương ứng với defect từng xảy ra.
- Cho thấy test chỉ kiểm tra response mà không kiểm tra dữ liệu.

Một mutant ở mã tiện ích ít rủi ro không nhất thiết cần ưu tiên hơn mutant ở logic tài chính chỉ vì cả hai cùng sống sót.

## 10. Chuyển mutant sống sót thành test có assertion tốt hơn

Để cải thiện bộ test, cần chuyển mutant sống sót thành câu hỏi kiểm thử cụ thể.

### Bước 1: Đọc thay đổi của mutant

Xác định chính xác biểu thức, câu lệnh hoặc hằng số đã bị thay đổi. Không chỉ nhìn tên operator.

### Bước 2: Xác định hành vi có thể thay đổi

Hỏi:
- Output có thể khác không?
- Trạng thái lưu trữ có thể khác không?
- Có tác động phụ nào bị bỏ hoặc lặp không?
- Có nhánh nào thay đổi ở giá trị biên?
- Có lỗi hoặc mã phản hồi nào thay đổi không?

### Bước 3: Tìm test đã thực thi vị trí đó

Xem coverage hoặc trace để biết test nào đã đi qua đoạn mã. Nếu chưa có test, thiết kế dữ liệu để đi tới vị trí đó.

### Bước 4: Kiểm tra assertion hiện tại

Nếu test đã đi qua nhưng mutant sống sót, xem assertion có kiểm tra đúng hậu quả của mutation không. Có thể test chỉ kiểm tra:
- Không ném exception.
- Response không rỗng.
- Status code chung.
- Giá trị không âm.
- Mock đã được gọi.

### Bước 5: Chọn dữ liệu phân biệt mã gốc và mutant

Dữ liệu phải khiến hai phiên bản cho kết quả khác nhau. Ví dụ:
- Để phân biệt > với >=, dùng đúng giá trị biên.
- Để phân biệt AND với OR, dùng trường hợp chỉ một điều kiện đúng.
- Để phát hiện bỏ giảm giá, dùng tỷ lệ giảm giá khác 0.
- Để phát hiện bỏ cập nhật số dư, kiểm tra trạng thái sau giao dịch.
- Để phát hiện sai số lần retry, kiểm tra số lần thực hiện tại giới hạn.

### Bước 6: Viết expected result rõ ràng

Expected result phải đến từ yêu cầu hoặc hợp đồng. Không viết expected chỉ để kill mutant nếu hành vi đó không được yêu cầu.

### Bước 7: Chạy test trên mã gốc và mutant

Test mới phải:
- Pass trên mã gốc.
- Fail trên mutant mục tiêu.
- Không phụ thuộc vào thứ tự hoặc trạng thái còn sót lại.
- Có tên và mục tiêu mô tả đúng hành vi.

### Bước 8: Giữ test trong regression suite

Sau khi xác nhận, lưu test cùng yêu cầu, dữ liệu, expected result và bằng chứng. Chạy lại toàn bộ test liên quan để bảo đảm thay đổi không làm hỏng hành vi khác.

## 11. Thiết kế assertion theo đầu ra và tác động

Assertion tốt kiểm tra hành vi mà người dùng hoặc thành phần phụ thuộc có thể quan sát. Tùy loại chức năng, expected result có thể nằm ở nhiều nơi.

| Loại hành vi | Assertion nên xem xét |
|---|---|
| Hàm tính toán | Giá trị, độ chính xác, quy tắc làm tròn và đơn vị |
| API | Status, schema, trường dữ liệu và mã lỗi |
| Cập nhật dữ liệu | Giá trị trước/sau, số bản ghi, tính nhất quán |
| Giao dịch | Số dư, trạng thái, tính duy nhất và tính nguyên tử |
| Event/notification | Nội dung, người nhận, số lần phát và correlation |
| Phân quyền | Cho phép/từ chối và không rò rỉ dữ liệu |
| Retry/idempotency | Số tác động thực tế sau nhiều lần gửi |
| Parser/validator | Kết quả parse, vị trí lỗi và từ chối theo hợp đồng |

### 11.1. Kiểm tra trạng thái trước và sau

Ví dụ chuyển tiền:

~~~python
def test_transfer_moves_exact_amount():
    source = account(balance=200)
    target = account(balance=50)

    transfer(source, target, 40)

    assert source.balance == 160
    assert target.balance == 90
~~~

Chỉ kiểm tra response thành công là chưa đủ. Hai assertion xác minh cả hai phía của giao dịch.

Nếu hợp đồng yêu cầu bảo toàn tổng tiền khi không có phí, có thể kiểm tra thêm:

~~~python
assert source.balance + target.balance == 250
~~~

Assertion tổng có ích nhưng không thay thế kiểm tra số dư từng tài khoản. Ví dụ source có thể còn 170 và target 80, tổng vẫn là 250 nhưng phân bổ sai.

### 11.2. Kiểm tra số lần và tác động phụ

Ví dụ tạo đơn với idempotency key:

~~~python
def test_retry_with_same_key_creates_one_order():
    first = submit_order(payload, key="K-1")
    second = submit_order(payload, key="K-1")

    assert first.order_id == second.order_id
    assert repository.count_orders(key="K-1") == 1
    assert inventory.reservation_count(key="K-1") == 1
~~~

Assertion kiểm tra danh tính đơn và số tác động tồn kho. Chỉ kiểm tra cả hai response đều thành công có thể bỏ sót việc tạo trùng.

### 11.3. Kiểm tra lỗi đúng loại

~~~python
def test_rejects_zero_quantity():
    with pytest.raises(InvalidQuantityError):
        create_order(quantity=0)
~~~

Nếu hợp đồng yêu cầu mã lỗi API cụ thể, hãy kiểm tra response code hoặc error code. Không nên chỉ kiểm tra có bất kỳ exception nào.

### 11.4. Tránh assertion quá chi tiết vào nội bộ

Assertion mạnh không có nghĩa là kiểm tra mọi biến nội bộ hoặc thứ tự gọi private method. Test nên tập trung vào hành vi được yêu cầu. Nếu triển khai được refactor nhưng hành vi vẫn đúng, test không nên thất bại chỉ vì chi tiết nội bộ đổi.

Mock call order, tên hàm nội bộ hoặc cấu trúc object có thể làm test giòn nếu chúng không thuộc hợp đồng. Hãy ưu tiên output, trạng thái và tác động quan sát được.

## 12. Mutation Testing và các kỹ thuật khác

Mutation Testing bổ sung cho coverage, phân tích giá trị biên, bảng quyết định và kiểm thử theo rủi ro.

| Kỹ thuật | Vai trò | Cách kết hợp |
|---|---|---|
| Line/branch coverage | Tìm đoạn mã hoặc nhánh chưa được chạy | Xác định mutant chưa được thực thi |
| Phân lớp tương đương | Chọn đại diện cho các nhóm đầu vào | Chọn dữ liệu kích hoạt mutant trong từng lớp |
| Giá trị biên | Kiểm tra sát giới hạn | Kill mutant thay đổi toán tử so sánh hoặc hằng số |
| Bảng quyết định | Bao phủ tổ hợp điều kiện và hành động | Kill mutant thay đổi AND/OR hoặc điều kiện |
| Kiểm thử chuyển trạng thái | Kiểm tra trạng thái và thứ tự sự kiện | Phát hiện mutant bỏ cập nhật hoặc chuyển trạng thái |
| Kiểm thử theo rủi ro | Ưu tiên hành vi theo hậu quả | Tập trung mutation testing vào logic có tác động cao |
| Property-Based Testing | Kiểm tra invariant trên nhiều đầu vào | Dùng property làm oracle và đánh giá mutant |
| Regression testing | Bảo vệ lỗi đã biết | Giữ test mới sau khi mutant được phát hiện |

Không cần chạy mutation testing trên toàn bộ mã mỗi lần thay đổi. Có thể bắt đầu từ module quan trọng hoặc file vừa sửa, sau đó mở rộng theo năng lực pipeline và rủi ro.

## 13. Giới hạn và chi phí của Mutation Testing

Mutation testing là kỹ thuật chẩn đoán, không phải bằng chứng tuyệt đối rằng bộ test hoàn hảo.

### 13.1. Mutant không đại diện cho mọi lỗi thật

Mutation operator mô phỏng một tập thay đổi nhỏ. Lỗi thực tế có thể liên quan đến nhiều dòng, trạng thái phân tán, concurrency, cấu hình hoặc tích hợp mà mutant đơn giản không mô phỏng.

Score cao không chứng minh đã kiểm tra mọi loại lỗi.

### 13.2. Equivalent mutant khó xử lý

Một mutant tương đương có thể tốn thời gian phân tích. Công cụ không luôn tự nhận biết được. Nếu nhóm coi mọi mutant sống sót là test gap, có thể tạo test vô nghĩa hoặc kiểm tra chi tiết triển khai không thuộc hợp đồng.

Hãy ghi rõ lý do equivalent và dùng quy trình xem xét nhất quán.

### 13.3. Chi phí chạy lớn

Mỗi mutant có thể yêu cầu chạy lại một phần hoặc toàn bộ test suite. Nếu có hàng nghìn mutant và bộ test chậm, thời gian tăng đáng kể.

Có thể tối ưu bằng:
- Chạy test liên quan tới vị trí mutant trước.
- Dùng coverage để chọn test có khả năng thực thi mutant.
- Giới hạn phạm vi thay đổi.
- Chạy song song khi môi trường cho phép.
- Ưu tiên file hoặc module rủi ro cao.
- Lưu kết quả và tránh chạy lại những mutant không thay đổi khi phù hợp với công cụ.

Không nên đánh đổi tính đúng đắn của baseline hoặc tính tái lập chỉ để giảm thời gian.

### 13.4. Test flaky làm sai kết quả

Một test thất bại ngẫu nhiên có thể kill mutant dù mutation không phải nguyên nhân. Một test có thể pass tình cờ trên mutant đã thay đổi hành vi nếu oracle phụ thuộc thời gian hoặc dữ liệu dùng chung.

Hãy kiểm tra baseline, chạy lại các failure nghi ngờ và cô lập môi trường.

### 13.5. Mutation score có thể bị tối ưu hình thức

Nếu nhóm chỉ đặt mục tiêu tăng score, có thể thêm assertion vào chi tiết không thuộc hợp đồng hoặc loại mutant khó mà không có căn cứ. Điều này làm test giòn và báo cáo mất ý nghĩa.

Mục tiêu là cải thiện khả năng phát hiện sai lệch quan trọng, không phải đạt một con số bằng mọi giá.

## 14. Tổ chức báo cáo mutation testing

Một báo cáo có thể ghi:

| Trường | Nội dung cần lưu |
|---|---|
| Run ID | Mã lần chạy |
| Commit/build | Phiên bản mã được đánh giá |
| Scope | Module, file hoặc hàm |
| Tool/config | Công cụ, phiên bản và operator |
| Test baseline | Kết quả chạy trên mã gốc |
| Total mutants | Số mutant được tạo |
| Killed | Số mutant bị test phát hiện |
| Survived | Số mutant vẫn pass |
| Equivalent | Số mutant được xác nhận tương đương |
| Invalid/inconclusive | Mutant không biên dịch hoặc không đánh giá được |
| Mutation score | Công thức và mẫu số sử dụng |
| Surviving mutant details | Vị trí, thay đổi, test liên quan và kết luận |
| Follow-up | Test gap, owner, defect hoặc lý do chấp nhận |

### 14.1. Ví dụ báo cáo rút gọn

| ID | Thay đổi | Test liên quan | Kết quả | Hành động |
|---|---|---|---|---|
| M-01 | Bỏ phép trừ giảm giá | TC-PRICE-01 | Survived | Thêm assertion tổng tiền |
| M-02 | Đổi quantity <= 0 thành quantity < 0 | TC-PRICE-02 | Killed | Giữ test biên quantity = 0 |
| M-03 | Bỏ cập nhật số dư | TC-TRANSFER-01 | Survived | Kiểm tra số dư sau giao dịch |
| M-04 | Đảo điều kiện quyền truy cập | TC-AUTH-03 | Killed | Giữ test từ chối quyền |
| M-05 | Thay đổi biểu thức không ảnh hưởng đầu ra trong miền hợp lệ | Không có | Equivalent, đã xem xét | Ghi lý do loại khỏi mẫu số |

Báo cáo nên gắn mỗi mutant sống sót với một quyết định: bổ sung test, bổ sung assertion, mở rộng dữ liệu, xác minh equivalent, ghi nhận không thể đạt hoặc điều tra test infrastructure.

## 15. Quy trình thực hành để nhận diện test yếu

Có thể áp dụng quy trình sau cho một chức năng có nhiều test nhưng chưa rõ chất lượng assertion.

### Bước 1: Đọc yêu cầu và xác định hành vi quan sát được

Ghi rõ input, điều kiện, output, trạng thái sau xử lý, tác động phụ và các trường hợp từ chối. Không suy ra expected result từ cách code hiện tại hoạt động nếu chưa đối chiếu yêu cầu.

### Bước 2: Đọc test hiện có

Với mỗi test, xác định:
- Test gọi thành phần nào.
- Dữ liệu nào được dùng.
- Đường đi hoặc lớp tương đương nào được kích hoạt.
- Assertion đang kiểm tra điều gì.
- Assertion có liên hệ trực tiếp tới mục tiêu không.

### Bước 3: Tìm test không có assertion hữu ích

Đánh dấu:
- Test chỉ gọi hàm.
- Test chỉ kiểm tra không exception.
- Test chỉ kiểm tra status chung.
- Test chỉ kiểm tra giá trị khác None hoặc không rỗng.
- Test chỉ xác minh mock được gọi.
- Test bắt mọi exception.
- Test không kiểm tra trạng thái hoặc tác động phụ quan trọng.

### Bước 4: Chạy coverage để tìm vùng chưa tới

Dùng line/branch coverage để phát hiện đoạn mã hoặc nhánh chưa được thực thi. Bổ sung dữ liệu nếu hành vi thuộc phạm vi nhưng chưa được kích hoạt.

### Bước 5: Chạy mutation testing trên phạm vi phù hợp

Tạo mutant cho logic quan trọng. Quan sát mutant nào sống sót và test nào đã đi qua vị trí thay đổi.

### Bước 6: Phân loại nguyên nhân

Với từng mutant sống sót, xác định:
- Chưa có test tới vị trí.
- Đã tới nhưng thiếu assertion.
- Assertion quá rộng.
- Dữ liệu không phân biệt được mã gốc và mutant.
- Mutant equivalent.
- Mutant không hợp lệ hoặc kết quả chưa rõ.

### Bước 7: Thiết kế test và assertion

Viết test có tiền điều kiện, dữ liệu, hành động, expected result và assertion. Chọn giá trị khiến hành vi gốc và mutant khác nhau.

### Bước 8: Xác nhận

Test mới phải pass trên mã gốc và kill mutant mục tiêu. Chạy lại suite liên quan, kiểm tra tính ổn định và cập nhật truy vết.

## 16. Ví dụ thiết kế test case từ mutant

Giả sử yêu cầu:

**Tài khoản chỉ được truy cập tài nguyên khi đang hoạt động và có quyền đọc.**

Mã:

~~~python
def can_read(is_active, has_read_permission):
    return is_active and has_read_permission
~~~

Một test yếu:

~~~python
def test_can_read():
    assert can_read(True, True) is True
~~~

Test này xác minh trường hợp được phép. Nếu mutant đổi AND thành OR, đầu vào True/True vẫn trả True. Mutant sống sót.

Cần thêm trường hợp phân biệt:

~~~python
def test_inactive_account_cannot_read():
    assert can_read(False, True) is False

def test_account_without_permission_cannot_read():
    assert can_read(True, False) is False
~~~

Mutant OR trả True trong cả hai trường hợp mới và bị kill.

Bảng quyết định:

| Tài khoản hoạt động | Có quyền đọc | Kết quả mong đợi |
|---|---|---|
| True | True | Cho phép |
| True | False | Từ chối |
| False | True | Từ chối |
| False | False | Từ chối |

Bộ test chỉ có trường hợp True/True không đủ kiểm tra điều kiện AND. Mutation testing cho thấy khoảng trống và bảng quyết định giúp chọn các tổ hợp còn thiếu.

## 17. Những lỗi thường gặp khi cải thiện test bằng mutation

- **Coi mutant sống sót luôn là lỗi test:** có thể mutant tương đương hoặc không hợp lệ. Hãy phân loại trước khi thêm test.
- **Thêm assertion chỉ để kill mutant:** expected result phải bắt nguồn từ yêu cầu. Không kiểm tra hành vi không thuộc hợp đồng.
- **Chỉ kiểm tra output mà quên trạng thái:** một API có thể trả đúng response nhưng cập nhật dữ liệu sai. Hãy xác minh hậu điều kiện cần thiết.
- **Chỉ kiểm tra mock:** mock được gọi không chứng minh tác động cuối đúng. Hãy kiểm tra tham số và kết quả quan sát được.
- **Chỉ dùng dữ liệu điển hình:** mutant thay đổi ranh giới có thể sống sót. Hãy thêm giá trị ngay dưới, tại và ngay trên ngưỡng.
- **Bỏ qua mutant không được thực thi:** có thể tồn tại nhánh chưa được test. Hãy phân biệt chưa tới code với đã tới nhưng assertion yếu.
- **Đếm compile error là killed:** mutant không chạy không chứng minh test phát hiện sai lệch. Hãy theo quy ước công cụ và báo riêng.
- **Chạy mutation trước khi baseline pass:** kết quả không đáng tin cậy. Hãy xác nhận bộ test gốc trước.
- **Chỉ chạy mutation trên toàn bộ repository:** chi phí có thể quá cao và khó xác định test gap. Hãy chọn phạm vi theo rủi ro và thay đổi.
- **Dùng mutation score để xếp hạng chất lượng tuyệt đối:** score phụ thuộc operator và phạm vi. Hãy đọc cả mutant sống sót và rủi ro nghiệp vụ.
- **Viết test phụ thuộc chi tiết nội bộ:** test có thể kill mutant nhưng trở nên giòn khi refactor. Hãy kiểm tra hành vi quan sát được.
- **Không lưu kết quả và phiên bản:** không thể so sánh hoặc tái hiện. Hãy lưu commit, cấu hình, mutant và test liên quan.

## 18. Checklist trước khi bàn giao bộ test

- Mỗi test có mục tiêu gắn với yêu cầu hoặc quy tắc nghiệp vụ.
- Tiền điều kiện và dữ liệu đầu vào được xác định.
- Expected result có giá trị hoặc trạng thái cụ thể khi phù hợp.
- Assertion kiểm tra hành vi có ý nghĩa.
- Test không chỉ gọi hàm rồi kết thúc.
- Test không chỉ kiểm tra không exception nếu hợp đồng đòi hỏi kết quả cụ thể.
- Test không bắt exception quá rộng.
- Output, trạng thái và tác động phụ quan trọng được kiểm tra.
- Giá trị biên và tổ hợp điều kiện được đại diện.
- Coverage được dùng để nhận diện vùng chưa thực thi.
- Baseline test pass trước mutation run.
- Mutant sống sót được phân loại và điều tra.
- Equivalent mutant có căn cứ và được ghi nhận.
- Test mới pass trên mã gốc và kill mutant mục tiêu.
- Mutation score được tính theo quy ước đã nêu.
- Seed, cấu hình, phiên bản và báo cáo được lưu.
- Regression test được liên kết với mutant hoặc defect đã xác nhận.

## 19. Nguyên tắc thực hành

Một test có giá trị cần làm nhiều hơn việc thực thi mã. Nó phải có dữ liệu phù hợp, expected result bắt nguồn từ yêu cầu và assertion đủ mạnh để phát hiện sai lệch quan trọng. Coverage cho biết mã đã được chạm tới; Mutation Testing giúp đặt một thay đổi có chủ đích vào mã để xem bộ test có nhận ra hay không.

Khi mutant sống sót, hãy xem vị trí thay đổi, đường đi thực tế, dữ liệu và assertion. Nếu test chưa tới đoạn mã, bổ sung dữ liệu kích hoạt. Nếu test đã tới nhưng vẫn pass, xác định kết quả hoặc tác động phụ cần kiểm tra. Nếu mutant tương đương, ghi bằng chứng và xử lý theo quy ước. Kết hợp mutation testing với phân lớp tương đương, giá trị biên, bảng quyết định, kiểm thử trạng thái và đánh giá rủi ro giúp bộ test kiểm tra đúng hành vi và tạo bằng chứng đáng tin cậy hơn.
