# Mô hình tham chiếu hoặc phép tính độc lập với mã đang kiểm thử

## 1. Vì sao expected result không nên được tạo bằng chính mã cần kiểm tra?

Một ứng dụng bán hàng tính tổng tiền đơn hàng từ giá sản phẩm, voucher, thuế và phí giao hàng. Developer viết hàm \`calculate_total()\`, sau đó viết test:

~~~python
expected = calculate_total(order)
actual = calculate_total(order)
assert actual == expected
~~~

Test luôn PASS nếu hàm trả về cùng kết quả ở hai lần gọi. Nhưng nếu hàm đang tính thuế sai, cả \`expected\` và \`actual\` đều sai giống nhau. Test không phát hiện được defect vì nó dùng chính đối tượng đang kiểm tra làm căn cứ phán định.

Một cách khác là viết expected bằng một mô hình tham chiếu đơn giản, bảng kết quả đã được xác nhận hoặc phép tính độc lập:

~~~text
Tiền hàng: 380.000 VND
Giảm giá theo voucher: 30.000 VND
Tiền hàng sau giảm giá: 350.000 VND
Thuế theo chính sách ví dụ: 35.000 VND
Phí giao hàng: 20.000 VND
Tổng cần thanh toán: 405.000 VND
~~~

Nếu các quy tắc, đơn vị, thứ tự áp dụng và cách làm tròn đã được xác nhận, phép tính độc lập cung cấp một oracle có thể phát hiện lỗi trong mã production.

**Mô hình tham chiếu (reference model)** là một cách biểu diễn độc lập, thường đơn giản hơn, của quy tắc hoặc hành vi mong đợi. **Phép tính độc lập** là cách xác định expected result bằng nguồn hoặc phương pháp khác với mã đang được kiểm thử. Cả hai giúp giảm nguy cơ test và implementation cùng mắc một lỗi.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng kiểm thử từ error, defect và failure đến verification, validation, cấp độ/loại kiểm thử; biết thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá coverage theo rủi ro. Bài học thuộc chương **Căn cứ đánh giá**, tập trung vào việc xây dựng oracle độc lập để kết luận test dựa trên bằng chứng thay vì lặp lại logic của mã đang kiểm tra.

Sau bài học, bạn có thể:

- Giải thích vì sao expected result cần độc lập với implementation được kiểm thử.
- Phân biệt test oracle, reference model, golden data và phép tính thủ công.
- Xác định mức độ độc lập cần thiết theo rủi ro và độ phức tạp của quy tắc.
- Xây dựng mô hình tham chiếu đơn giản từ requirement, policy và ví dụ đã phê duyệt.
- Đối chiếu kết quả production với bảng chuẩn, phép tính độc lập hoặc implementation thứ hai.
- Kiểm soát đơn vị, độ chính xác, rounding, thời gian và phiên bản chính sách trong oracle.
- Sử dụng differential testing, metamorphic testing và invariant khi không thể biết trước mọi kết quả.
- Nhận diện oracle sai, common-mode failure và giới hạn của bằng chứng.

## 2. Test oracle và mô hình tham chiếu

**Test oracle** là căn cứ hoặc cơ chế giúp xác định kết quả thực tế có đúng hay không. Oracle có thể đến từ:

- Requirement và acceptance criteria đã được xác nhận.
- Quy định nghiệp vụ, hợp đồng hoặc bảng chính sách có thẩm quyền.
- Phép tính độc lập đã được review.
- Mô hình tham chiếu được xây dựng riêng.
- Bộ dữ liệu chuẩn (golden data) có kết quả đã được xác minh.
- Một hệ thống độc lập có kết quả đáng tin cậy.
- Chuyên gia hoặc người dùng có thẩm quyền đánh giá trong bối cảnh cần phán đoán.

Mô hình tham chiếu là một dạng oracle. Nó mô tả hành vi đúng theo một cách khác để so sánh với hệ thống được kiểm thử.

### 2.1. Các thành phần của một oracle tốt

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Nguồn quy tắc** | Expected result dựa vào đâu? | Pricing policy V2 đã được Product Owner phê duyệt |
| **Phạm vi áp dụng** | Quy tắc đúng cho sản phẩm/phiên bản/khách hàng nào? | Chỉ áp dụng checkout nội địa từ ngày hiệu lực |
| **Input** | Dữ liệu nào được đưa vào? | Số lượng, đơn giá, voucher, hạng thành viên |
| **Điều kiện** | Điều kiện trước khi tính là gì? | Voucher còn hiệu lực và áp dụng cho mặt hàng trong giỏ |
| **Cách đánh giá** | Công thức, bảng tra cứu hoặc phép đo nào được dùng? | Giảm giá tối đa 30.000 VND; làm tròn đến đồng |
| **Expected result** | Kết quả đúng là gì? | Tổng tiền 405.000 VND |
| **Độ tin cậy** | Ai xác minh oracle và bằng chứng nào hỗ trợ? | Nghiệp vụ review bảng ví dụ và phép tính độc lập |

Một oracle không rõ phạm vi có thể đúng trong tình huống này nhưng sai ở tình huống khác. Ví dụ, bảng giá của tháng trước không tự động là oracle cho phiên bản chính sách mới.

### 2.2. Vì sao cùng một logic có thể khiến test không phát hiện lỗi?

Nếu mã production và test oracle:

- Dùng cùng một hàm tính.
- Sao chép cùng công thức và cùng lỗi dấu so sánh.
- Dùng chung một bảng dữ liệu sai.
- Cùng hiểu sai một câu requirement mơ hồ.
- Cùng bỏ qua một điều kiện biên.

thì hai bên có thể đồng ý với nhau nhưng vẫn sai so với nhu cầu thật. Hiện tượng này thường được gọi là **common-mode failure** hoặc lỗi chung nguồn: các cơ chế tưởng như độc lập lại cùng mắc một sai sót vì dùng chung giả định, logic hoặc dữ liệu.

Mục tiêu không phải làm oracle phức tạp hơn production. Mục tiêu là làm cho căn cứ phán định có nguồn gốc và cách xác minh đủ độc lập để có khả năng phát hiện sai lệch.

## 3. Các cách tạo expected result độc lập

Không có một phương pháp phù hợp cho mọi loại phần mềm. Có thể chọn theo mức rủi ro, độ phức tạp và khả năng có nguồn chuẩn.

| Phương pháp | Cách làm | Khi hữu ích | Giới hạn |
| --- | --- | --- | --- |
| **Tính thủ công** | Chuyên gia hoặc tester tính kết quả bằng công thức/giấy/bảng tính độc lập | Quy tắc nhỏ, ví dụ cần kiểm tra, số học có thể kiểm tra lại | Dễ nhầm khi nhiều bước hoặc dữ liệu lớn |
| **Bảng kết quả đã xác minh** | Dùng input-output đã được owner xác nhận | Quy tắc ổn định, dữ liệu chuẩn hoặc ví dụ nghiệm thu | Cần quản lý phiên bản và phạm vi |
| **Reference implementation** | Viết mô hình đơn giản riêng để tính expected | Thuật toán phức tạp, cần tạo nhiều dữ liệu | Có thể cùng mắc lỗi nếu sao chép thiết kế |
| **Independent system** | Đối chiếu với hệ thống khác có thẩm quyền | Đối soát, migration hoặc thay thế hệ thống | Hai hệ thống có thể khác policy, version hoặc dữ liệu |
| **Differential testing** | Chạy cùng input qua nhiều implementation rồi so sánh | Có nhiều implementation hoặc phiên bản độc lập | Không biết bên nào đúng nếu không có oracle chuẩn |
| **Metamorphic testing** | Kiểm tra quan hệ phải giữ giữa nhiều lần chạy | Khó biết output chính xác cho mọi input | Quan hệ cũng phải đúng với nghiệp vụ |
| **Invariant/property** | Kiểm tra thuộc tính luôn phải đúng | Bất biến dữ liệu, trạng thái, tính duy nhất | Một invariant đơn lẻ không chứng minh toàn bộ yêu cầu |
| **Đánh giá chuyên gia/người dùng** | Người có thẩm quyền xem xét kết quả theo tiêu chí | Usability, nội dung, quy trình nghiệp vụ phức tạp | Cần tiêu chí, bối cảnh và cách ghi nhận nhất quán |

### 3.1. Phép tính thủ công

Phù hợp khi:

- Công thức ngắn và dễ kiểm tra.
- Số lượng test case nhỏ nhưng rủi ro cao.
- Cần xác minh độc lập một vài giá trị biên.
- Có thể cho người thứ hai kiểm tra phép tính.

Không nên dùng phép tính thủ công làm cách duy nhất cho hàng triệu trường hợp hoặc thuật toán có nhiều trạng thái. Khi đó, cần mô hình tham chiếu, bộ dữ liệu chuẩn hoặc thuộc tính tổng quát.

### 3.2. Golden data / known-answer tests

Golden data là tập input và expected output đã được xác minh và lưu lại. Ví dụ:

| Input ID | Input | Expected |
| --- | --- | --- |
| PRICE-001 | Gold, net 399.999 VND | Phí giao hàng 30.000 VND |
| PRICE-002 | Gold, net 400.000 VND | Phí giao hàng 0 VND |
| PRICE-003 | Standard, net 500.000 VND | Phí giao hàng 0 VND |

Golden data hữu ích khi quy tắc có các trường hợp chuẩn hoặc khi thay implementation nhưng muốn giữ nguyên hành vi đã được phê duyệt. Tuy nhiên, dữ liệu chuẩn phải có owner, nguồn, ngày hiệu lực và quy trình cập nhật. Một bảng sai được lưu lâu năm không trở thành đúng chỉ vì nhiều test dùng nó.

### 3.3. Reference implementation

Reference implementation là phiên bản độc lập, thường đơn giản và dễ đọc hơn implementation tối ưu. Ví dụ, production dùng SQL, cache và vectorization; reference model có thể tính tuần tự trên một danh sách nhỏ.

Reference model nên:

- Được xây từ requirement/policy đã xác nhận.
- Có code và cấu trúc đủ khác để giảm nguy cơ sao chép lỗi.
- Dùng các ví dụ tính tay để xác minh chính nó.
- Được review độc lập.
- Không gọi lại function đang kiểm thử để tạo expected.
- Có phiên bản và phạm vi áp dụng.

Không nhất thiết phải có hai đội hoặc hai ngôn ngữ lập trình. Sự độc lập quan trọng nằm ở cách suy ra kết quả, nguồn quy tắc và cách kiểm chứng.

## 4. Ví dụ xuyên suốt: mô hình tham chiếu tính tổng tiền đơn hàng

Để minh họa, giả sử một chính sách nội bộ đã được phê duyệt cho bài toán học tập:

1. Tổng tiền hàng trước giảm giá là tổng của đơn giá nhân số lượng.
2. Voucher giảm 10% trên tiền hàng, nhưng mức giảm tối đa là 30.000 VND.
3. Thuế minh họa là 10% trên tiền hàng sau giảm giá.
4. Phí giao hàng là 0 VND nếu tiền hàng sau giảm giá từ 400.000 VND trở lên; nếu thấp hơn thì phí là 20.000 VND.
5. Phí giao hàng không chịu thuế trong ví dụ này.
6. Mọi khoản tiền được biểu diễn bằng VND nguyên; kết quả thuế được làm tròn đến đồng theo quy tắc half-up.

Các quy tắc và thuế suất ở đây chỉ là dữ liệu giả định của bài học, không phải tư vấn thuế hoặc chính sách mặc định cho sản phẩm thực tế. Khi kiểm thử hệ thống thật, phải dùng policy được phê duyệt và có hiệu lực.

### 4.1. Tính một ví dụ bằng tay

Giỏ hàng:

| Sản phẩm | Đơn giá | Số lượng | Thành tiền |
| --- | ---: | ---: | ---: |
| A | 150.000 | 2 | 300.000 |
| B | 80.000 | 1 | 80.000 |
| **Tổng tiền hàng** | | | **380.000** |

Phép tính độc lập:

1. Tiền hàng trước giảm giá: \(150.000 \times 2 + 80.000 = 380.000\) VND.
2. Voucher theo tỷ lệ: \(380.000 \times 10\% = 38.000\) VND.
3. Mức giảm tối đa là 30.000 VND, nên giảm giá thực tế: \(\min(38.000, 30.000) = 30.000\) VND.
4. Tiền hàng sau giảm giá: \(380.000 - 30.000 = 350.000\) VND.
5. Thuế: \(350.000 \times 10\% = 35.000\) VND.
6. Vì 350.000 nhỏ hơn ngưỡng 400.000, phí giao hàng là 20.000 VND.
7. Tổng thanh toán: \(350.000 + 35.000 + 20.000 = 405.000\) VND.

<badge color="success">Expected result: 405.000 VND</badge>

### 4.2. Bảng expected result độc lập

| Case | Hạng mục | Input | Expected |
| --- | --- | --- | ---: |
| PRICE-101 | Tiền hàng | 2 × 150.000 + 1 × 80.000 | 380.000 |
| PRICE-101 | Voucher | 10%, cap 30.000 | 30.000 |
| PRICE-101 | Net merchandise | 380.000 − 30.000 | 350.000 |
| PRICE-101 | Thuế | 10% × 350.000 | 35.000 |
| PRICE-101 | Giao hàng | Net < 400.000 | 20.000 |
| PRICE-101 | Tổng thanh toán | 350.000 + 35.000 + 20.000 | **405.000** |

Bảng này được tính độc lập từ chính sách ví dụ. Nó có thể dùng để review kết quả của hàm production, API quote hoặc component pricing.

### 4.3. Test case có oracle rõ

~~~text
Test ID: PRICE-101
Mục tiêu: Xác minh tổng thanh toán theo chính sách voucher, thuế và giao hàng
Preconditions:
  - Pricing policy example-v1 được bật.
  - Voucher V-10 hợp lệ và có mức giảm 10%, cap 30.000 VND.
Input:
  - 2 sản phẩm A, đơn giá 150.000 VND
  - 1 sản phẩm B, đơn giá 80.000 VND
Action:
  - Gọi hàm/API báo giá đơn hàng
Expected:
  - Subtotal = 380.000 VND
  - Discount = 30.000 VND
  - Net merchandise = 350.000 VND
  - Tax = 35.000 VND
  - Shipping = 20.000 VND
  - Total = 405.000 VND
Oracle:
  - Pricing policy example-v1
  - Phép tính độc lập đã review
~~~

Test không nên chỉ assert tổng cuối là 405.000 nếu breakdown là một phần contract. Nếu tổng cuối đúng do hai lỗi bù trừ nhau, assertion theo từng thành phần sẽ giúp phát hiện sai lệch.

## 5. Viết reference model mà không sao chép implementation

Một reference model nên ưu tiên tính rõ ràng, dễ review và dễ đối chiếu. Nó không cần tối ưu hiệu năng. Điều quan trọng là logic và dữ liệu được suy ra độc lập.

### 5.1. Ví dụ reference model đơn giản

~~~python
from decimal import Decimal, ROUND_HALF_UP

def reference_quote(lines):
    # Chính sách example-v1, không gọi production calculator.
    subtotal = sum(
        Decimal(str(line["unit_price"])) * int(line["quantity"])
        for line in lines
    )

    raw_discount = subtotal * Decimal("0.10")
    discount = min(
        raw_discount.quantize(Decimal("1"), rounding=ROUND_HALF_UP),
        Decimal("30000"),
    )

    net_merchandise = subtotal - discount
    tax = (net_merchandise * Decimal("0.10")).quantize(
        Decimal("1"),
        rounding=ROUND_HALF_UP,
    )
    shipping = (
        Decimal("0")
        if net_merchandise >= Decimal("400000")
        else Decimal("20000")
    )
    total = net_merchandise + tax + shipping

    return {
        "subtotal": int(subtotal),
        "discount": int(discount),
        "net_merchandise": int(net_merchandise),
        "tax": int(tax),
        "shipping": int(shipping),
        "total": int(total),
    }
~~~

Đây là mã minh họa cho chính sách giả định, không phải implementation production. Khi dùng thật, cần bổ sung kiểm tra kiểu dữ liệu, số lượng, giá âm, currency, voucher validity, giới hạn và các quy tắc đã phê duyệt.

### 5.2. Vì sao mô hình này có thể độc lập hơn?

- Production có thể lấy giá qua database, áp dụng discount qua service và tính thuế trong module riêng.
- Reference model dùng danh sách input nhỏ và công thức tuần tự.
- Expected được tính từ policy được ghi rõ, không gọi lại production function.
- Ví dụ tính tay PRICE-101 cung cấp một điểm đối chiếu cho chính reference model.

Tuy vậy, nếu người viết reference model sao chép nguyên công thức sai từ production hoặc cả hai cùng dựa vào policy bị hiểu sai, hai bên vẫn có thể cho kết quả giống nhau nhưng sai. Vì vậy, cần review nguồn quy tắc và kiểm chứng mô hình bằng ví dụ độc lập.

### 5.3. Không dùng cùng dữ liệu sai ở hai phía

Nếu production và reference model cùng đọc một bảng tỷ lệ thuế sai, kết quả sẽ khớp. Với dữ liệu quan trọng:

- Xác định owner và nguồn chuẩn.
- Ghi phiên bản/ngày hiệu lực.
- Có kiểm tra dữ liệu nhập và migration.
- Dùng một số ví dụ được xác minh từ nguồn độc lập.
- Khi policy đổi, cập nhật expected data có kiểm soát và lưu lịch sử.

## 6. Độc lập đến mức nào là đủ?

Không phải mọi test đều cần một implementation thứ hai. Mức độ độc lập cần tương xứng với hậu quả nếu kết luận sai.

### 6.1. Các chiều độc lập

| Chiều độc lập | Câu hỏi | Ví dụ tăng tính độc lập |
| --- | --- | --- |
| **Nguồn quy tắc** | Production và oracle có cùng dựa vào một giả định chưa xác minh không? | Expected lấy từ policy được phê duyệt |
| **Logic** | Hai bên có cùng công thức/nhánh code không? | Một bên dùng bảng quyết định, bên kia dùng thuật toán |
| **Implementation** | Oracle có gọi lại mã production không? | Reference model độc lập trong test package |
| **Dữ liệu** | Hai bên có cùng dùng một dataset chưa kiểm chứng không? | Golden cases được review từ nguồn riêng |
| **Người review** | Có ai độc lập kiểm tra phép tính và phạm vi không? | Nghiệp vụ hoặc tester thứ hai review expected |
| **Cách thực thi** | Oracle và production có cùng lỗi do môi trường/cấu hình không? | So sánh trên dữ liệu chuẩn và một môi trường độc lập |

### 6.2. Mức độ theo rủi ro

| Rủi ro | Mức oracle có thể phù hợp |
| --- | --- |
| Định dạng nhãn hiển thị ít ảnh hưởng | Expected string từ requirement và một số ví dụ |
| Tính phí, chiết khấu, thuế hoặc hoàn tiền | Bảng quyết định, phép tính độc lập, review nghiệp vụ và test biên |
| Phân quyền và truy cập dữ liệu | Policy độc lập, ma trận role-resource và negative test |
| Tính toàn vẹn giao dịch/concurrency | Invariant, reference model trạng thái và kiểm tra persistence độc lập |
| Tính toán khoa học hoặc thuật toán phức tạp | Reference implementation, dữ liệu chuẩn đã xác minh, property/differential test và review chuyên gia |

Với rủi ro cao, không nên chỉ dựa vào một expected value được một người nhập thủ công mà không review. Có thể dùng nhiều nguồn bổ trợ, ví dụ policy được phê duyệt, phép tính độc lập và đối soát hệ thống thứ hai.

### 6.3. Tính độc lập không đồng nghĩa với khác biệt ngôn ngữ

Viết production bằng Java và oracle bằng Python không tự động làm oracle độc lập. Nếu hai bên sao chép cùng thuật toán, cùng thứ tự làm tròn và cùng bảng sai thì vẫn có common-mode failure.

Ngược lại, hai mô hình cùng ngôn ngữ vẫn có thể độc lập nếu:

- Một bên thực thi thuật toán tối ưu, bên kia mô hình hóa trực tiếp từ quy tắc.
- Expected values được tính tay và review riêng.
- Data fixtures có nguồn chuẩn độc lập.
- Các bất biến được xác định từ requirement, không sao chép từ implementation.

## 7. Kiểm soát đơn vị, độ chính xác và rounding

Nhiều test tính toán sai vì oracle và production không thống nhất đơn vị hoặc thời điểm làm tròn.

### 7.1. Xác định đơn vị

Ví dụ:

- VND nguyên hay đơn vị nhỏ hơn?
- Giá lưu dưới dạng integer hay decimal?
- Tỷ lệ phần trăm biểu diễn là 10 hay 0,10?
- Thời gian dùng giây, millisecond hay timestamp?
- Dung lượng dùng MB hay MiB?
- Nhiệt độ là Celsius hay Fahrenheit?

Expected result phải ghi rõ đơn vị. Giá trị \`100\` không có nghĩa nếu không biết là 100 VND, 100.000 VND hay 100 phần trăm.

### 7.2. Chọn kiểu số phù hợp

Với tiền, thường tránh dùng binary floating point trực tiếp cho phép tính tài chính vì nhiều số thập phân không biểu diễn chính xác trong dạng nhị phân. Có thể dùng:

- Số nguyên theo đơn vị nhỏ nhất phù hợp.
- Decimal/fixed-point với scale và rounding được định nghĩa.

Không nên chỉ đổi float thành Decimal ở cuối phép tính rồi cho rằng đã khắc phục sai số. Cần kiểm soát cách tạo giá trị, phép nhân/chia và thời điểm quantize.

### 7.3. Thời điểm làm tròn là một phần của policy

Giả sử có hai dòng hàng, mỗi dòng có thuế 10% và kết quả mỗi dòng là 0,5 đơn vị. Nếu làm tròn từng dòng rồi cộng, kết quả có thể khác với cộng giá trị chưa làm tròn rồi làm tròn một lần.

| Cách tính | Dòng 1 | Dòng 2 | Tổng |
| --- | ---: | ---: | ---: |
| Làm tròn từng dòng half-up | 1 | 1 | 2 |
| Cộng trước rồi làm tròn | 0,5 | 0,5 | 1 |

Ví dụ dùng đơn vị giả định để minh họa sự khác nhau. Oracle cần xác định làm tròn theo dòng, theo hóa đơn hay ở từng bước. Không được tự chọn phương pháp chỉ vì implementation hiện tại đang làm như vậy.

### 7.4. Test các điểm nhạy cảm

- Ngay dưới, đúng và ngay trên ngưỡng.
- Kết quả có phần thập phân đúng nửa đơn vị.
- Giá trị rất lớn hoặc gần giới hạn kiểu số.
- Giá trị âm hoặc số lượng bằng 0 nếu contract có thể nhận.
- Nhiều dòng với rounding khác nhau.
- Discount cap, thuế suất thay đổi và phí không chịu thuế.

## 8. Differential testing: so sánh nhiều implementation

**Differential testing** chạy cùng input qua hai hoặc nhiều implementation rồi so sánh kết quả. Phương pháp này hữu ích khi có:

- Phiên bản cũ và mới của cùng một chức năng.
- Hai thư viện/engine độc lập thực hiện cùng phép tính.
- Production implementation và reference model.
- Hệ thống cũ và hệ thống mới trong giai đoạn migration.

### 8.1. Ví dụ đối chiếu

~~~python
def test_production_matches_reference(order, production_calculator):
    expected = reference_quote(order["lines"])
    actual = production_calculator.quote(order)

    assert actual["subtotal"] == expected["subtotal"]
    assert actual["discount"] == expected["discount"]
    assert actual["net_merchandise"] == expected["net_merchandise"]
    assert actual["tax"] == expected["tax"]
    assert actual["shipping"] == expected["shipping"]
    assert actual["total"] == expected["total"]
~~~

Ví dụ chỉ kiểm tra các trường liên quan tới chính sách đã định nghĩa. Trong thực tế, cần chuẩn hóa format, currency, timezone và thứ tự dữ liệu trước khi so sánh.

### 8.2. Khác biệt không tự động có nghĩa production sai

Nếu hai implementation khác kết quả, cần điều tra:

1. Hai bên có cùng input và policy version không?
2. Có khác đơn vị, timezone, precision hoặc rounding không?
3. Một bên có hành vi chưa được định nghĩa trong requirement không?
4. Reference model có defect hoặc giả định sai không?
5. Production có defect không?
6. Có thay đổi được phê duyệt nhưng một bên chưa cập nhật không?

Không nên tự động lấy reference model làm chân lý tuyệt đối nếu nó chưa được xác minh.

### 8.3. So sánh với hệ thống cũ trong migration

Khi thay hệ thống pricing, có thể chạy một tập dữ liệu đại diện qua cả hệ thống cũ và mới. Nhưng hệ thống cũ không phải lúc nào cũng là oracle:

- Nó có thể chứa defect đã biết.
- Chính sách mới có thể cố ý thay đổi hành vi.
- Dữ liệu hoặc cấu hình giữa hai hệ thống có thể khác.

Hãy phân loại khác biệt:

- Hành vi cần giữ nguyên.
- Hành vi thay đổi có chủ đích.
- Sai lệch không mong muốn.
- Khác biệt chưa rõ cần owner quyết định.

## 9. Metamorphic testing khi không biết chính xác mọi expected output

Với một số bài toán phức tạp, không thể dễ dàng biết output chính xác cho mọi input. **Metamorphic testing** kiểm tra quan hệ giữa kết quả của nhiều lần chạy khi input thay đổi theo một phép biến đổi đã biết.

### 9.1. Ví dụ quan hệ metamorphic

Với chính sách phí giao hàng minh họa:

- Nếu hạng Gold và net amount tăng từ 400.000 lên 450.000 VND, phí vẫn là 0.
- Nếu tăng số lượng một sản phẩm mà không thay đổi đơn giá hoặc voucher, subtotal không được giảm.
- Nếu cùng một request idempotency key được gửi lại, số đơn được tạo không tăng.
- Nếu input không đổi và policy version không đổi, kết quả báo giá phải ổn định trong điều kiện không có dữ liệu phụ thuộc biến động.

Các quan hệ này không nhất thiết cung cấp tổng tiền chính xác cho mọi input, nhưng có thể phát hiện hành vi mâu thuẫn.

### 9.2. Ví dụ pseudocode

~~~python
def test_shipping_fee_remains_zero_above_gold_threshold():
    at_threshold = shipping_fee("Gold", 400_000)
    above_threshold = shipping_fee("Gold", 450_000)

    assert at_threshold == 0
    assert above_threshold == 0
~~~

Ví dụ này vẫn có expected cụ thể ở ngưỡng. Một metamorphic relation tổng quát hơn có thể sinh nhiều giá trị \`x >= 400000\` và kiểm tra phí bằng 0, nhưng cần bảo đảm không vượt miền input hợp lệ.

### 9.3. Quan hệ metamorphic phải được xác nhận

Không phải mọi quan hệ có vẻ hợp lý đều đúng nghiệp vụ:

- Tăng số lượng không nhất thiết làm tổng tiền tăng nếu có chương trình mua nhiều giảm giá.
- Thêm một mặt hàng có thể làm phí giao hàng giảm nếu đạt ngưỡng miễn phí.
- Retry cùng request có thể trả response khác về metadata nhưng không được tạo thêm tác dụng phụ.

Vì vậy, phải mô tả điều kiện áp dụng của quan hệ và xác nhận với requirement/policy.

## 10. Invariant và property làm căn cứ đánh giá

**Invariant** là điều kiện phải luôn đúng trong phạm vi xác định. **Property** là thuộc tính tổng quát có thể kiểm tra trên nhiều input.

Ví dụ:

- Tổng tiền không âm nếu tất cả input hợp lệ và policy không cho phép credit âm.
- Số lượng đã giữ không vượt capacity.
- Một idempotency key không tạo hai giao dịch nghiệp vụ.
- Booking CANCELLED không còn chiếm suất theo chính sách.
- Một user không đọc được resource ngoài phạm vi quyền.

### 10.1. Invariant có thể kiểm tra độc lập với output cụ thể

Ví dụ:

~~~python
def assert_booking_capacity_invariant(slot):
    assert slot.confirmed_count <= slot.capacity
    assert slot.available_count == slot.capacity - slot.confirmed_count
~~~

Đây là minh họa cho một mô hình đơn giản. Nếu hệ thống có reservation tạm thời, pending hold hoặc capacity theo tài nguyên, invariant phải phản ánh đúng mô hình thực.

### 10.2. Invariant không thay thế expected result

Một đơn hàng có tổng tiền sai vẫn có thể thỏa invariant “tổng tiền không âm”. Một người dùng không truy cập được dữ liệu trái phép vẫn có thể bị từ chối nhầm dữ liệu của chính mình. Do đó, cần kết hợp:

- Invariant tổng quát.
- Expected result cho các case cụ thể.
- Requirement coverage.
- Negative test và boundary test.

## 11. Kiểm tra chính mô hình tham chiếu

Reference model cũng là phần mềm hoặc tài liệu có thể mắc lỗi. Không được coi nó là đúng chỉ vì nó không phải production.

### 11.1. Review nguồn và công thức

- Mỗi quy tắc có requirement/policy source.
- Đơn vị, scale, rounding và thứ tự áp dụng được nêu rõ.
- Ngoại lệ và phạm vi áp dụng được ghi.
- Người có thẩm quyền review các quyết định nghiệp vụ.
- Các ví dụ tính tay độc lập với code.

### 11.2. Kiểm tra reference model bằng known-answer cases

Trước khi dùng reference model tạo hàng nghìn expected values:

1. Chọn một số case đơn giản có thể tính tay.
2. Chọn giá trị ngay dưới, đúng và ngay trên ngưỡng.
3. Chọn case có rounding và cap.
4. Nhờ người khác kiểm tra công thức và kết quả.
5. So sánh model với bảng kết quả được phê duyệt.
6. Ghi version và commit của model.

### 11.3. Tránh dùng chung lỗi dữ liệu

Nếu model và production cùng dùng một fixture generator có lỗi, mọi phép so sánh có thể pass. Hãy kiểm tra nguồn dữ liệu, một số mẫu bằng tay và các invariant độc lập.

### 11.4. Cập nhật khi requirement thay đổi

Khi policy thay đổi:

- Ghi phiên bản mới và ngày hiệu lực.
- Xác định test nào dùng policy cũ.
- Cập nhật golden data có review.
- Giữ lịch sử kết quả cũ để giải thích báo cáo trước đây.
- Không sửa expected một cách âm thầm chỉ để test pass.

## 12. Quản lý bộ dữ liệu chuẩn và expected values

Một bộ dữ liệu oracle nên có metadata đủ để truy nguyên:

| Trường | Ý nghĩa |
| --- | --- |
| Case ID | ID ổn định của tình huống |
| Input | Dữ liệu đầu vào |
| Expected output | Kết quả chuẩn hoặc invariant cần kiểm tra |
| Source | Requirement, policy, hợp đồng hoặc phép tính được xác nhận |
| Policy/version | Phiên bản quy tắc áp dụng |
| Effective date | Ngày hiệu lực nếu có |
| Units/precision | Đơn vị, scale, rounding |
| Reviewer/owner | Người xác minh nguồn và expected |
| Last verified | Thời điểm kiểm tra lại |
| Notes | Ngoại lệ, giới hạn hoặc giả định đã được chấp nhận |

### 12.1. Không hard-code expected tùy tiện

Hard-code expected values có thể hữu ích cho golden tests nếu:

- Giá trị có nguồn rõ.
- Không được tạo từ function đang test.
- Được review và quản lý version.
- Thay đổi có lý do và lịch sử.

Hard-code trở thành vấn đề khi các con số được nhập tùy ý, không có nguồn, không ai chịu trách nhiệm hoặc cập nhật để làm test xanh mà không review nghiệp vụ.

### 12.2. Không tạo expected động từ dữ liệu thực tế chưa xác minh

Ví dụ không nên:

~~~python
expected = database.query("SELECT current_total FROM orders WHERE id = ?", order_id)
actual = order_service.calculate_total(order_id)
assert actual == expected
~~~

Nếu DB được ghi bởi cùng logic sai hoặc dữ liệu hiện tại không phải chuẩn, so sánh có thể che defect. Trường hợp này có thể kiểm tra consistency giữa hai nơi, nhưng chưa chứng minh tổng tiền đúng theo policy.

## 13. Phân tích sai lệch giữa production và oracle

Khi actual khác expected, đừng sửa expected ngay. Hãy phân loại nguyên nhân có thể:

| Khả năng | Dấu hiệu | Cách xác minh |
| --- | --- | --- |
| Defect production | Mã tính sai, nhánh sai hoặc state transition sai | Tái hiện, trace, review code và test độc lập |
| Oracle sai | Công thức, policy hoặc expected value không chính xác | Kiểm tra nguồn, tính lại độc lập, nhờ owner review |
| Version mismatch | Test dùng policy cũ hoặc build khác | Kiểm tra effective date, config và artifact |
| Input mismatch | Đơn vị, dữ liệu hoặc trạng thái không giống nhau | So sánh input đã chuẩn hóa |
| Rounding/precision mismatch | Chênh một đơn vị hoặc khác tại điểm nửa | Kiểm tra scale, kiểu số và thời điểm quantize |
| Environment/dependency | Kết quả phụ thuộc exchange rate, clock hoặc service ngoài | Kiểm soát dependency và ghi cấu hình |
| Nondeterminism | Kết quả thay đổi theo thứ tự hoặc concurrency | Lặp lại có kiểm soát, lưu seed và trace |

### 13.1. Quy trình điều tra

1. Lưu input thực tế, build, môi trường và policy version.
2. Chạy lại oracle độc lập với cùng input.
3. Kiểm tra oracle bằng known-answer case hoặc phép tính thủ công.
4. So sánh từng bước trung gian, không chỉ output cuối.
5. Xác định khác biệt thuộc production, oracle, dữ liệu hay môi trường.
6. Ghi defect hoặc issue làm rõ căn cứ.
7. Chỉ cập nhật expected sau khi có quyết định và bằng chứng.

Nếu chưa đủ bằng chứng để biết bên nào sai, kết quả nên là INCONCLUSIVE hoặc BLOCKED theo quy ước, không tự chọn output của production làm expected.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Gọi lại production function để tính expected | Test so sánh cùng một logic với chính nó | Dùng oracle độc lập hoặc known-answer value |
| Copy nguyên công thức production sang reference model | Common-mode failure | Suy ra từ policy và chọn cách biểu diễn khác |
| Coi hệ thống cũ luôn đúng | Giữ lại defect trong migration | Phân loại hành vi giữ nguyên và thay đổi có chủ đích |
| Dùng bảng expected không có nguồn | Test có thể xác nhận quy tắc sai | Gắn source, version, owner và reviewer |
| Bỏ qua đơn vị/rounding | Sai lệch ở biên hoặc số tiền | Ghi đơn vị, precision, rounding và thời điểm áp dụng |
| Chỉ so sánh tổng cuối | Lỗi bù trừ có thể bị che | So sánh các thành phần quan trọng |
| Dùng invariant quá yếu | Hành vi sai vẫn thỏa invariant | Kết hợp invariant và expected cụ thể |
| Tin reference model tuyệt đối | Oracle có thể mắc lỗi | Xác minh bằng known-answer cases và review độc lập |
| Sửa expected để làm test xanh | Che defect hoặc thay đổi không có căn cứ | Yêu cầu phê duyệt và lưu lịch sử |
| Dùng ngôn ngữ khác nhưng chung logic | Tưởng độc lập nhưng vẫn cùng lỗi | Tăng độc lập ở nguồn, logic, dữ liệu và review |

## 15. Bài tập thực hành

### Bài 1 — Phát hiện oracle không độc lập

Một test gọi \`calculate_tax(order)\` để lấy expected, sau đó gọi lại \`calculate_tax(order)\` để lấy actual.

**Câu hỏi:** Vì sao test không có giá trị phán định? Hãy đề xuất hai oracle thay thế.

**Gợi ý:** Cả expected và actual dùng cùng function. Có thể dùng phép tính tay từ policy đã xác nhận hoặc bảng known-answer values được review độc lập.

### Bài 2 — Tính expected result

Theo chính sách ví dụ ở mục 4, giỏ hàng có:

- 1 sản phẩm giá 200.000 VND.
- 2 sản phẩm giá 100.000 VND.
- Voucher giảm 10%, tối đa 30.000 VND.
- Thuế 10% trên tiền hàng sau giảm.
- Giao hàng miễn phí nếu net merchandise từ 400.000 VND; nếu thấp hơn phí 20.000 VND.

Hãy tính subtotal, discount, net, tax, shipping và total.

**Gợi ý:** Subtotal = 400.000; giảm 10% = 40.000 nhưng cap 30.000; net = 370.000; tax = 37.000; shipping = 20.000; total = 427.000 VND. Dùng đúng policy và rounding đã nêu.

### Bài 3 — Tìm common-mode failure

Production và reference model đều dùng một file JSON chứa tỷ lệ thuế. File bị nhập sai 10% thay vì 8% theo policy có hiệu lực.

**Câu hỏi:** Vì sao differential test vẫn PASS? Cần bổ sung kiểm soát nào?

**Gợi ý:** Hai implementation cùng dùng dữ liệu sai nên kết quả giống nhau. Cần xác minh nguồn/version của tax table, owner phê duyệt và known-answer case độc lập.

### Bài 4 — Chọn phương pháp oracle

Chọn phương pháp phù hợp cho từng tình huống:

1. Hàm tính phí có 3 ngưỡng đơn giản.
2. Engine xử lý hàng triệu bản ghi và nhiều quy tắc phức tạp.
3. Migration dữ liệu từ hệ thống cũ sang mới.
4. Giao diện có nội dung và trải nghiệm cần người dùng đánh giá.

**Gợi ý:** (1) tính tay + bảng expected; (2) reference model, differential/property testing và review chuyên gia; (3) đối soát với nguồn chuẩn và phân loại khác biệt; (4) tiêu chí usability, UAT/quan sát người dùng và review chuyên môn.

### Bài 5 — Xác định rounding oracle

Hai dòng thuế có kết quả thô mỗi dòng là 0,5 đơn vị. Một implementation làm tròn từng dòng; implementation khác cộng trước rồi làm tròn.

**Câu hỏi:** Bạn cần làm rõ điều gì trước khi kết luận một bên sai?

**Gợi ý:** Policy quy định làm tròn ở cấp dòng hay cấp hóa đơn, quy tắc tie-breaking, đơn vị tiền và cách lưu dữ liệu. Không chọn implementation làm oracle chỉ vì nó đang chạy.

### Bài 6 — Thiết kế reference model

Chọn một quy tắc trong sản phẩm bạn biết, ví dụ tính phí, quyền truy cập, thời hạn hoặc trạng thái đơn. Hãy:

1. Ghi nguồn requirement/policy.
2. Xác định input và phạm vi.
3. Viết công thức/bảng quyết định/mô hình đơn giản.
4. Tạo ít nhất ba known-answer cases.
5. Nhờ người khác review expected.
6. So sánh implementation với model và ghi giới hạn.

**Gợi ý:** Reference model nên dễ đọc và độc lập. Không gọi lại function production; không dùng dữ liệu chưa xác minh làm nguồn chuẩn.

## 16. Checklist xây dựng căn cứ đánh giá độc lập

- [ ] Expected result có nguồn và phiên bản rõ ràng.
- [ ] Oracle không gọi lại mã đang được kiểm thử để tạo expected.
- [ ] Reference model được xây từ requirement/policy, không sao chép nguyên implementation.
- [ ] Đơn vị, precision, rounding và thời điểm làm tròn được định nghĩa.
- [ ] Dữ liệu chuẩn có owner, reviewer và ngày hiệu lực.
- [ ] Có known-answer cases được tính hoặc xác minh độc lập.
- [ ] Các thành phần trung gian quan trọng được đối chiếu khi cần.
- [ ] Differential/metamorphic/property tests có điều kiện áp dụng rõ.
- [ ] Invariant đủ mạnh và không bị dùng thay cho mọi expected result.
- [ ] Mô hình tham chiếu được kiểm tra và version hóa.
- [ ] Sai lệch được điều tra trước khi sửa expected.
- [ ] Rủi ro và giới hạn của oracle được ghi nhận.

## 17. Ghi nhớ

**Một test chỉ có thể kết luận đáng tin khi có căn cứ độc lập để phân biệt kết quả đúng và sai.** Nếu expected được tính bằng chính mã đang kiểm thử, test có thể lặp lại cùng defect và vẫn PASS. Mô hình tham chiếu, phép tính thủ công, golden data, differential testing, metamorphic relation và invariant là các cách tạo thêm góc nhìn độc lập.

Tính độc lập cần được xem xét ở nguồn quy tắc, logic, dữ liệu, người review và cách thực thi. Hãy xác minh chính reference model, quản lý phiên bản policy, kiểm soát đơn vị và rounding, rồi điều tra mọi sai lệch trước khi thay expected. Mục tiêu là tạo ra **một căn cứ phán định có thể truy nguyên, được xác minh và đủ độc lập để phát hiện lỗi của implementation**.
