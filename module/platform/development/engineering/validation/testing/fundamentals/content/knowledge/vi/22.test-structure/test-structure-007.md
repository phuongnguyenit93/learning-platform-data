# Tham số hóa các trường hợp có cùng cấu trúc hành vi

> **Cấu trúc phép kiểm thử** — Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Khi nhiều trường hợp kiểm thử đi qua cùng một quy trình và được đánh giá theo cùng một quy tắc, ta có thể giữ cấu trúc test cố định rồi thay đổi dữ liệu đầu vào, trạng thái ban đầu hoặc kết quả mong đợi. Cách tổ chức này được gọi là **tham số hóa kiểm thử (parameterized testing)**. Bài học hướng dẫn nhận diện các trường hợp phù hợp để tham số hóa, thiết kế bộ dữ liệu, xác định expected result cho từng trường hợp, tổ chức kết quả thực thi và tránh biến một test lớn khó đọc thành danh sách dữ liệu không có ý nghĩa.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích parameterized test và lợi ích của việc tách cấu trúc kiểm thử khỏi dữ liệu.
2. Nhận diện các trường hợp có cùng cấu trúc hành vi và đủ điều kiện để tham số hóa.
3. Phân biệt parameterized test với vòng lặp tự viết, data-driven testing, test generator và property-based testing.
4. Xác định đầu vào, tiền điều kiện, expected result và định danh riêng cho từng trường hợp.
5. Thiết kế bộ dữ liệu bao gồm giá trị hợp lệ, không hợp lệ, biên và các trạng thái khác nhau.
6. Chọn cách biểu diễn dữ liệu bằng bảng, object, fixture hoặc data provider.
7. Tổ chức test để mỗi bộ dữ liệu tạo ra kết quả độc lập, có thể đọc và truy vết.
8. Áp dụng tham số hóa cho unit, API, component và UI test khi phù hợp.
9. Kiểm soát setup, cleanup, thứ tự và thực thi song song giữa các trường hợp.
10. Đánh giá ưu điểm, giới hạn và rủi ro của parameterized testing trong bảo trì test suite.

## 1. Tình huống mở đầu: nhiều đầu vào, cùng một quy tắc

Một chức năng tính phí giao hàng áp dụng quy tắc:

- Đơn có giá trị từ 500.000 đồng trở lên được miễn phí vận chuyển.
- Đơn dưới ngưỡng phải trả phí giao hàng 30.000 đồng.
- Giá trị đơn được tính sau khi áp dụng giảm giá.

Tester cần kiểm tra các trường hợp:

| Giá trị đơn sau giảm giá | Phí giao hàng mong đợi |
| ---: | ---: |
| 100.000 đồng | 30.000 đồng |
| 499.999 đồng | 30.000 đồng |
| 500.000 đồng | 0 đồng |
| 650.000 đồng | 0 đồng |

Nếu viết bốn test riêng, mỗi test có thể lặp lại cùng các bước: tạo đơn, truyền giá trị đơn, gọi hàm tính phí và so sánh kết quả. Khác biệt chính chỉ nằm ở dữ liệu đầu vào và expected result.

Ta có thể mô tả một cấu trúc test chung:

1. Chuẩn bị giá trị đơn hàng.
2. Gọi quy tắc tính phí giao hàng.
3. So sánh phí thực tế với phí mong đợi.

Sau đó cung cấp bốn bộ dữ liệu. Mỗi bộ dữ liệu tạo thành một trường hợp thực thi riêng trong cùng cấu trúc.

Đây là ý tưởng cốt lõi của parameterized testing: **một cấu trúc hành vi có thể được thực thi với nhiều bộ tham số độc lập**.

Tuy nhiên, không phải mọi test đều nên gom vào một cấu trúc chung. Nếu một trường hợp cần quy trình khác, quyền khác hoặc expected result dựa trên quy tắc khác, việc ép chúng vào cùng test có thể làm nội dung khó hiểu. Trước khi tham số hóa, cần xác định những gì thực sự giống nhau.

## 2. Parameterized testing là gì?

**Parameterized testing (kiểm thử tham số hóa)** là cách thiết kế test trong đó cấu trúc kiểm thử được viết một lần và thực thi nhiều lần với các bộ tham số khác nhau.

Một bộ tham số có thể chứa:

- Dữ liệu đầu vào.
- Tiền điều kiện.
- Trạng thái ban đầu.
- Cấu hình hoặc biến thể.
- Expected result.
- Mã định danh và nhãn mô tả trường hợp.

Ví dụ khái quát:

~~~text
test_calculate_shipping_fee(input_amount, expected_fee):
    actual_fee = calculate_shipping_fee(input_amount)
    assert actual_fee == expected_fee

data:
    (100000, 30000)
    (499999, 30000)
    (500000, 0)
    (650000, 0)
~~~

Đây là pseudocode mô tả ý tưởng, không phải cú pháp của một framework cụ thể.

### 2.1. Cấu trúc test và dữ liệu test

Một parameterized test có hai phần:

- **Test structure:** phần cố định mô tả Arrange, Act và Assert.
- **Parameter set:** bộ giá trị thay đổi giữa các lần thực thi.

Cấu trúc phải đủ rõ để áp dụng cho mọi bộ tham số trong tập dữ liệu. Nếu mỗi bộ tham số đòi hỏi một chuỗi thao tác khác nhau đáng kể, có thể cần tách thành các test khác nhau hoặc tạo các nhóm tham số riêng.

### 2.2. Mỗi bộ tham số là một trường hợp thực thi

Một test được tham số hóa không nên chỉ tạo ra một kết quả chung cho toàn bộ danh sách. Mỗi bộ dữ liệu cần có kết quả riêng:

- Có thể xác định trường hợp nào Pass.
- Có thể xác định trường hợp nào Fail.
- Có thể chạy lại riêng một trường hợp.
- Có thể gắn defect với bộ dữ liệu cụ thể.
- Có thể so sánh kết quả giữa các phiên bản.

Nếu framework chỉ báo một test tổng hợp thất bại mà không cho biết bộ dữ liệu nào gây lỗi, cần cải thiện định danh hoặc cách tổ chức.

### 2.3. Parameterization không làm giảm yêu cầu về chất lượng test

Một test được viết một lần không có nghĩa mọi dữ liệu đều được kiểm tra đúng. Vẫn cần:

- Expected result có căn cứ.
- Dữ liệu đại diện cho điều kiện cần kiểm tra.
- Mỗi trường hợp có định danh rõ.
- Setup và cleanup phù hợp.
- Bằng chứng đủ để kết luận.

Tham số hóa giúp giảm lặp code và làm rõ tập trường hợp; nó không tự tạo ra độ bao phủ tốt.

## 3. Khi nào các trường hợp có cùng cấu trúc hành vi?

Trước khi đưa nhiều bộ dữ liệu vào một parameterized test, cần xác định chúng có cùng cấu trúc hay không.

### 3.1. Cùng hành động chính

Các trường hợp thường phù hợp khi chúng:

- Gọi cùng một chức năng hoặc endpoint.
- Thực hiện cùng trình tự thao tác.
- Có cùng kiểu tiền điều kiện.
- Được đánh giá theo cùng một quy tắc.
- Chỉ khác dữ liệu, trạng thái hoặc expected result.

Ví dụ kiểm tra API chuẩn hóa số điện thoại:
- Số có mã quốc gia.
- Số có khoảng trắng.
- Số có dấu gạch nối.
- Số đã ở định dạng chuẩn.

Nếu tất cả đều gọi cùng API và quy tắc đầu ra được xác định nhất quán, có thể tham số hóa.

### 3.2. Cùng loại expected result

Các trường hợp có thể trả kết quả khác nhau nhưng cần dùng chung một oracle hoặc cùng cách đánh giá.

Ví dụ:
- Dữ liệu hợp lệ phải được chấp nhận.
- Dữ liệu không hợp lệ phải bị từ chối với mã lỗi theo hợp đồng.

Có thể dùng tham số expected status và expected error code cho mỗi bộ dữ liệu, nhưng cần bảo đảm mọi case cùng kiểm tra một hợp đồng API.

Nếu một nhóm kiểm tra response HTTP, nhóm khác kiểm tra email, nhóm khác kiểm tra quy trình hoàn tiền, cấu trúc hành vi có thể đã khác nhau và nên tách.

### 3.3. Cùng ranh giới kiểm thử

Các test ở cùng ranh giới thường dễ tham số hóa hơn:

- Cùng hàm tính toán.
- Cùng API endpoint.
- Cùng component.
- Cùng trang và luồng UI.
- Cùng adapter hoặc service contract.

Không nên gom một unit test và một end-to-end test vào cùng cấu trúc chỉ vì chúng dùng chung vài giá trị đầu vào. Chi phí, setup, oracle và loại bằng chứng của chúng khác nhau.

### 3.4. Khi nào nên tách?

Nên tách nếu:
- Một trường hợp có thêm bước nghiệp vụ quan trọng.
- Tiền điều kiện khác hẳn các trường hợp còn lại.
- Một nhóm cần mock khác hoặc dependency khác.
- Expected result không thể diễn đạt rõ bằng cùng cấu trúc.
- Một trường hợp có side effect hoặc cleanup đặc biệt.
- Tên test trở nên chung chung và khó hiểu.
- Một lỗi làm cả nhóm trường hợp bị bỏ qua dù chúng độc lập.

Có thể tham số hóa trong từng nhóm nhỏ thay vì tạo một test duy nhất cho mọi tình huống.

## 4. Phân biệt parameterized test với các cách tiếp cận liên quan

| Cách tiếp cận | Đặc điểm | Ví dụ |
| --- | --- | --- |
| Parameterized test | Một cấu trúc test được chạy với nhiều bộ tham số tường minh | Cùng test tính phí giao hàng với bốn giá trị |
| Vòng lặp tự viết | Test tự lặp qua dữ liệu bên trong một lần thực thi | for qua danh sách số tiền rồi assert |
| Data-driven testing | Dữ liệu kiểm thử được quản lý tách khỏi logic, thường lấy từ bảng hoặc nguồn ngoài | Đọc case từ CSV hoặc JSON |
| Test generator | Tạo dữ liệu hoặc trường hợp theo quy tắc | Sinh các chuỗi ngẫu nhiên có độ dài xác định |
| Property-based testing | Sinh nhiều đầu vào để kiểm tra một thuộc tính tổng quát | Với mọi số lượng không âm, tổng tiền không âm |
| Combinatorial testing | Chọn tổ hợp tham số để bao phủ tương tác giữa các yếu tố | Pairwise giữa trình duyệt, OS và locale |

Các cách này có thể kết hợp. Một data provider có thể cấp dữ liệu cho parameterized test; một generator có thể tạo bộ tham số; một test property-based có thể dùng framework sinh dữ liệu tự động.

### 4.1. Parameterized test và vòng lặp

Vòng lặp tự viết:

~~~text
for each case in cases:
    actual = calculate(case.input)
    assert actual == case.expected
~~~

Parameterized test thường để framework nhận diện mỗi bộ tham số như một lần thực thi riêng. Điều này giúp:
- Báo cáo từng trường hợp.
- Chạy lại riêng case.
- Tích hợp với bộ lọc test.
- Hiển thị tên case.
- Thu thập thời gian và log theo từng case.

Vòng lặp vẫn có thể phù hợp với một phép kiểm tra tổng hợp, nhưng khi một giá trị thất bại, vòng lặp có thể dừng hoặc báo lỗi khó phân biệt nếu không xử lý riêng từng phần tử.

### 4.2. Parameterized test và data-driven testing

Data-driven testing nhấn mạnh việc tách dữ liệu khỏi logic. Nguồn dữ liệu có thể là:
- Bảng khai báo trong code.
- File CSV/JSON.
- Fixture.
- Database test.
- API quản lý dữ liệu.
- Data provider của framework.

Parameterized test nhấn mạnh cách thực thi một cấu trúc test với các bộ dữ liệu. Vì vậy hai khái niệm thường đi cùng nhưng không hoàn toàn đồng nghĩa.

### 4.3. Parameterized test và property-based testing

Parameterized test thường dùng một tập case được người viết chọn trước. Property-based testing mô tả thuộc tính và để công cụ sinh nhiều đầu vào.

Ví dụ:
- Parameterized: kiểm tra phép cộng với 0, 1, 10 và -1.
- Property-based: với mọi số nguyên a và b trong miền an toàn, add(a,b) phải thỏa thuộc tính đã định.

Property-based testing có thể tìm ra trường hợp biên mà bộ dữ liệu tường minh chưa nghĩ tới. Khi tìm được lỗi, cần lưu seed hoặc ví dụ thu nhỏ để tái hiện.

## 5. Thiết kế bộ tham số (parameter set)

Một bộ tham số nên chứa mọi thông tin cần để chạy và đánh giá một trường hợp.

### 5.1. Các trường thường dùng

| Trường | Mục đích | Ví dụ |
| --- | --- | --- |
| Case ID | Định danh ổn định | SHIP-BOUNDARY-03 |
| Name/description | Giải thích ngắn tình huống | Đúng ngưỡng miễn phí |
| Input | Giá trị đưa vào | 500000 |
| Preconditions | Trạng thái cần có | Giỏ hợp lệ, sản phẩm còn hàng |
| Configuration | Cấu hình liên quan | Currency = VND |
| Expected result | Kết quả mong đợi | Shipping fee = 0 |
| Tags | Phân loại và lọc | boundary, checkout |
| Risk/priority | Mức ưu tiên | High |
| Evidence hint | Bằng chứng cần lưu | Response và tổng đơn |

Không phải bộ dữ liệu nào cũng cần tất cả trường. Nhưng với test có nhiều điều kiện hoặc rủi ro cao, việc ghi rõ metadata giúp quản lý và truy vết.

### 5.2. Mỗi hàng phải tự mô tả được

Tránh bộ dữ liệu chỉ gồm các giá trị khó hiểu:

~~~text
(1, 0)
(2, 30000)
(3, 30000)
~~~

Người đọc không biết 1, 2, 3 đại diện điều gì.

Nên dùng tên trường hoặc tên case:

~~~text
case_id: "SHIP-01"
description: "Đơn dưới ngưỡng"
order_total: 100000
expected_fee: 30000
~~~

Dữ liệu có tên giúp report dễ đọc và giảm nhầm lẫn khi thêm hoặc đổi thứ tự case.

### 5.3. Không giấu dữ liệu quan trọng trong helper

Một helper có thể tạo dữ liệu mặc định, nhưng các thuộc tính ảnh hưởng trực tiếp đến expected result nên được thể hiện rõ.

Ví dụ test miễn phí giao hàng cần biết:
- Tổng tiền được tính trước hay sau giảm giá.
- Tiền tệ.
- Khu vực giao hàng.
- Ngưỡng miễn phí.
- Phí cơ bản.

Nếu các giá trị này ẩn trong factory, người review khó biết vì sao case mong đợi được miễn phí.

### 5.4. Dùng kiểu dữ liệu và đơn vị rõ ràng

Không dùng cùng một trường cho giá trị có đơn vị khác nhau mà không ghi chú.

Ví dụ:
- amount_minor_units = 500000 có thể là đơn vị đồng hoặc đơn vị nhỏ nhất tùy hệ thống.
- timeout_ms = 3000 là mili giây.
- age_years = 18 là số năm.
- discount_rate = 0.1 là tỷ lệ 10%.

Tên trường và schema cần làm rõ đơn vị, nullability, kiểu số và định dạng.

## 6. Chọn dữ liệu có giá trị kiểm thử

### 6.1. Luồng hợp lệ

Bộ dữ liệu cần ít nhất một trường hợp đại diện cho hành vi được chấp nhận.

Ví dụ:
- Tài khoản đang hoạt động.
- Số lượng trong miền hợp lệ.
- Mã giảm giá còn hạn.
- API request có đủ trường bắt buộc.

### 6.2. Luồng không hợp lệ

Bổ sung trường hợp:
- Thiếu dữ liệu bắt buộc.
- Sai định dạng.
- Ngoài miền cho phép.
- Không đủ quyền.
- Trạng thái không cho phép thao tác.
- Giá trị tham chiếu không tồn tại.

Expected result cần theo hợp đồng, không mặc định mọi lỗi đều trả cùng một mã.

### 6.3. Giá trị biên

Với ngưỡng miễn phí giao hàng là 500.000 đồng, tập dữ liệu hữu ích gồm:
- 499.999: ngay dưới ngưỡng.
- 500.000: đúng ngưỡng.
- 500.001: ngay trên ngưỡng.

Có thể thêm 0, giá trị tối đa và giá trị âm nếu miền dữ liệu cho phép hoặc cần kiểm tra từ chối.

### 6.4. Phân vùng tương đương

Chia dữ liệu thành nhóm có hành vi dự kiến tương tự, sau đó chọn đại diện.

Ví dụ trường số lượng từ 1 đến 99:
- Nhỏ hơn 1.
- Từ 1 đến 99.
- Lớn hơn 99.
- Không phải số.
- Bị bỏ trống.

Parameterized test giúp chạy từng đại diện qua cùng một cấu trúc kiểm tra.

### 6.5. Bảng quyết định và nhiều điều kiện

Khi kết quả phụ thuộc nhiều điều kiện, bộ tham số có thể đại diện cho các hàng của decision table.

Ví dụ miễn phí giao hàng khi khu vực được hỗ trợ và đơn đạt ngưỡng:

| Case | Khu vực hỗ trợ | Đạt ngưỡng | Expected |
| --- | --- | --- | --- |
| SHIP-01 | Có | Có | Miễn phí |
| SHIP-02 | Có | Không | Tính phí |
| SHIP-03 | Không | Có | Tính phí |
| SHIP-04 | Không | Không | Tính phí |

Mỗi hàng là một bộ tham số. Nếu có thêm yếu tố như loại khách hàng, phương thức giao hoặc mã ưu đãi, số tổ hợp có thể tăng nhanh. Cần chọn phạm vi theo rủi ro hoặc dùng pairwise/combinatorial techniques.

## 7. Xác định expected result cho từng bộ tham số

Parameterized test chỉ đáng tin khi mỗi bộ dữ liệu có oracle phù hợp.

### 7.1. Expected result không nhất thiết giống nhau

Cùng một cấu trúc test có thể có expected result khác nhau.

Ví dụ:
- Input hợp lệ → status 200.
- Input sai định dạng → status 400 và error code cụ thể.
- Người dùng thiếu quyền → status 403.
- Tài nguyên không tồn tại → status 404.

Một test có thể nhận expected_status và expected_error_code làm tham số, nhưng cần bảo đảm mọi case cùng kiểm tra một hợp đồng API.

### 7.2. Không tính expected result bằng chính logic đang kiểm tra

Nếu test gọi cùng một hàm tính phí để tạo expected value, rồi gọi lại hàm đó để lấy actual value, test có thể luôn Pass dù logic sai.

Expected result nên đến từ:
- Quy tắc nghiệp vụ đã xác nhận.
- Bảng dữ liệu được review độc lập.
- Giá trị tính tay cho các case quan trọng.
- Oracle độc lập.
- Một mô hình tham chiếu khác đã được xác minh.

Ví dụ với ngưỡng 500.000 đồng, bảng expected fee cần được xác định từ đặc tả, không gọi lại hàm production để tự điền.

### 7.3. Kiểm tra nhiều khía cạnh nhưng không làm mờ mục tiêu

Một bộ tham số có thể chứa:
- Expected status.
- Expected body fields.
- Expected side effects.
- Expected error code.

Nếu các assertion cùng phục vụ một mục tiêu API, điều này hợp lý. Nếu test bắt đầu kiểm tra nhiều hành vi độc lập, hãy chia thành các test structure riêng.

### 7.4. Trường hợp expected result phụ thuộc dữ liệu

Ví dụ tổng tiền đơn:
- subtotal = unit_price × quantity
- discount tùy mã.
- shipping_fee tùy khu vực và ngưỡng.
- total = subtotal - discount + shipping_fee.

Có thể truyền từng thành phần và expected total tường minh. Với quy tắc làm tròn hoặc tiền tệ, cần dùng kiểu số và cách tính theo đặc tả, tránh số thực dấu phẩy động nếu không phù hợp.

## 8. Tổ chức dữ liệu trong code

Cú pháp cụ thể phụ thuộc framework, nhưng một số cách biểu diễn phổ biến có thể áp dụng rộng rãi.

### 8.1. Bảng dữ liệu inline

~~~text
cases = [
    { id: "SHIP-01", total: 100000, expected_fee: 30000 },
    { id: "SHIP-02", total: 499999, expected_fee: 30000 },
    { id: "SHIP-03", total: 500000, expected_fee: 0 },
    { id: "SHIP-04", total: 650000, expected_fee: 0 }
]

parameterized_test(cases):
    actual = calculate_shipping_fee(case.total)
    assert actual == case.expected_fee
~~~

Ưu điểm:
- Dữ liệu nằm cạnh test.
- Dễ review với bộ case nhỏ.
- Ít phụ thuộc file ngoài.

Giới hạn:
- Test file có thể dài nếu dữ liệu lớn.
- Cần tránh trộn logic dữ liệu với logic kiểm thử.

### 8.2. Data provider hoặc method source

Một data provider là hàm cung cấp bộ tham số cho test.

~~~text
shipping_fee_cases():
    return [
        case("below threshold", 499999, 30000),
        case("at threshold", 500000, 0),
        case("above threshold", 500001, 0)
    ]

test_shipping_fee(case):
    assert calculate_shipping_fee(case.total) == case.expected_fee
~~~

Ưu điểm:
- Tái sử dụng dữ liệu.
- Có thể tạo dữ liệu có cấu trúc.
- Tách phần chuẩn bị khỏi assertion.

Cần tránh provider tạo side effect hoặc phụ thuộc trạng thái toàn cục. Provider nên dễ đọc, ổn định và có thể xác định dữ liệu trước khi test chạy.

### 8.3. File CSV hoặc JSON

Nguồn ngoài phù hợp khi:
- Dữ liệu lớn.
- Người không viết code cần review.
- Cùng bộ dữ liệu được dùng cho nhiều công cụ.
- Dữ liệu thay đổi độc lập với test code.

Cần kiểm soát:
- Schema.
- Encoding.
- Kiểu dữ liệu.
- Phiên bản file.
- Quy tắc xử lý dòng trống.
- Định dạng ngày, số và locale.
- Bảo vệ dữ liệu nhạy cảm.

Không nên để file CSV chứa mật khẩu, token hoặc dữ liệu cá nhân thật nếu không có cơ chế bảo vệ và quyền truy cập phù hợp.

### 8.4. Fixture và factory

Khi mỗi case cần trạng thái phức tạp, có thể dùng fixture hoặc factory để tạo tiền điều kiện theo tham số.

Ví dụ:
- account_status là ACTIVE hoặc LOCKED.
- order_state là PENDING_PAYMENT hoặc DELIVERED.
- tenant_id khác nhau.
- inventory_quantity được thiết lập theo case.

Factory cần tạo dữ liệu hợp lệ và rõ quan hệ. Nếu một tham số làm thay đổi nhiều trạng thái liên quan, hãy ghi điều đó trong bộ dữ liệu hoặc helper có tên rõ.

## 9. Định danh và báo cáo từng trường hợp

### 9.1. Tên test cần hiển thị dữ liệu có ý nghĩa

Một report chỉ ghi test_calculate_shipping_fee[case3] không hữu ích bằng:

- shipping_fee_below_threshold
- shipping_fee_at_threshold
- shipping_fee_above_threshold

Tên case có thể chứa ID ổn định và mô tả ngắn. Tránh nhét toàn bộ payload hoặc dữ liệu nhạy cảm vào tên test.

### 9.2. Case ID ổn định

ID nên:
- Duy nhất trong phạm vi suite hoặc domain.
- Không phụ thuộc thứ tự dòng trong file.
- Dễ liên kết với requirement và defect.
- Giữ ổn định khi thay đổi thứ tự dữ liệu.
- Không chứa thông tin cá nhân.

Ví dụ: SHIP-BOUNDARY-03.

### 9.3. Báo cáo từng case độc lập

Với mỗi bộ tham số, nên có:
- Case ID.
- Test name.
- Input hoặc reference tới fixture.
- Expected result.
- Actual result.
- Execution status.
- Build và environment.
- Log hoặc evidence.
- Defect link nếu Fail.

Nếu framework không cung cấp báo cáo độc lập mặc định, có thể tách thành test instance hoặc cấu hình tên hiển thị theo case.

### 9.4. Không làm mất lịch sử khi dữ liệu thay đổi

Khi bộ dữ liệu được cập nhật:
- Version hóa nguồn dữ liệu nếu cần.
- Ghi thay đổi case ID hoặc expected result.
- Giữ lịch sử test run.
- Liên kết kết quả với phiên bản dataset.
- Review tác động tới report và defect cũ.

## 10. Ví dụ hoàn chỉnh: tham số hóa API kiểm tra mật khẩu

### 10.1. Quy tắc giả định

Giả sử API đăng ký quy định:
- Mật khẩu phải có từ 12 đến 64 ký tự.
- Phải có ít nhất một chữ hoa, một chữ thường và một chữ số.
- Không chấp nhận chuỗi chỉ có khoảng trắng.
- API trả lỗi validation theo contract khi dữ liệu không hợp lệ.

Các quy tắc cụ thể phải được lấy từ đặc tả của sản phẩm. Ví dụ sau chỉ minh họa cách tổ chức tham số.

### 10.2. Bộ dữ liệu

| Case ID | Mật khẩu test | Kỳ vọng |
| --- | --- | --- |
| PWD-01 | Abcdefgh1234 | Hợp lệ |
| PWD-02 | Abc123 | Không hợp lệ: quá ngắn |
| PWD-03 | abcdefghijkl | Không hợp lệ: thiếu chữ hoa và chữ số |
| PWD-04 | ABCDEFGHIJKL | Không hợp lệ: thiếu chữ thường và chữ số |
| PWD-05 | Abcdefghijkl | Không hợp lệ: thiếu chữ số |
| PWD-06 | Chuỗi dài hơn 64 ký tự | Không hợp lệ nếu vượt giới hạn |
| PWD-07 | Chuỗi chỉ có khoảng trắng | Không hợp lệ: chỉ có khoảng trắng |

Trong test thực tế, không lưu mật khẩu thật. Dùng giá trị giả lập dành riêng cho test và tránh đưa secret vào log.

### 10.3. Cấu trúc test

~~~text
test_password_validation(case):
    response = register_api(
        username = unique_test_username(case.id),
        password = case.password
    )

    assert response.status == case.expected_http_status
    assert response.error_code == case.expected_error_code
~~~

Case hợp lệ cần expected status và body phù hợp; case không hợp lệ cần mã lỗi cụ thể theo API contract. Có thể chia hai nhóm nếu luồng thành công và thất bại có side effect hoặc cleanup khác nhau đáng kể.

### 10.4. Những điều cần kiểm soát

- Mỗi case dùng username duy nhất để không va chạm dữ liệu.
- Không để test tạo tài khoản trùng.
- Cleanup tài khoản nếu API tạo bản ghi trước khi trả lỗi.
- Không log mật khẩu.
- Xác định quy tắc độ dài theo ký tự Unicode hay byte.
- Xác định xử lý khoảng trắng đầu/cuối.
- Ghi rõ phiên bản contract.

Ví dụ cho thấy tham số hóa cần đi cùng quản lý dữ liệu và expected result; nếu chỉ thay mật khẩu mà dùng chung username, các case có thể ảnh hưởng nhau.

## 11. Tham số hóa cho API và response validation

Parameterized API test thường phù hợp với:
- Nhiều loại request hợp lệ.
- Nhiều trường hợp validation.
- Mã trạng thái và error code.
- Vai trò hoặc quyền truy cập.
- Query parameter.
- Phiên bản contract.
- Giá trị biên.

### 11.1. Ví dụ validation request

Một API tạo sản phẩm yêu cầu:
- name không rỗng.
- price lớn hơn 0.
- currency thuộc tập được hỗ trợ.
- quantity là số nguyên không âm.

Có thể tạo các case:

| Case | Name | Price | Currency | Quantity | Kỳ vọng |
| --- | --- | ---: | --- | ---: | --- |
| API-01 | Sản phẩm A | 100000 | VND | 1 | Chấp nhận |
| API-02 | Rỗng | 100000 | VND | 1 | Từ chối |
| API-03 | Sản phẩm B | 0 | VND | 1 | Từ chối |
| API-04 | Sản phẩm C | -10 | VND | 1 | Từ chối |
| API-05 | Sản phẩm D | 100000 | XYZ | 1 | Từ chối |
| API-06 | Sản phẩm E | 100000 | VND | -1 | Từ chối |

Nếu API trả lỗi khác nhau cho từng trường, bộ dữ liệu nên chứa expected_error_code và có thể cả expected_field.

### 11.2. Đừng chỉ kiểm tra status code

Một API có thể trả 400 cho mọi lỗi nhưng body chỉ rõ trường sai. Nếu contract yêu cầu error code, message hoặc field path, cần kiểm tra các trường đó.

Tuy nhiên, tránh so sánh nguyên văn message nếu nội dung có thể được bản địa hóa hoặc thay đổi mà không ảnh hưởng contract. Ưu tiên error code và field path ổn định.

### 11.3. Phân nhóm theo loại lỗi

Nếu dữ liệu hợp lệ và không hợp lệ có setup hoặc side effect khác nhau, có thể dùng hai parameterized test:
- create_product_accepts_valid_input
- create_product_rejects_invalid_input

Cách đặt tên giúp report dễ hiểu hơn một test tổng quát như test_create_product_all_cases.

## 12. Tham số hóa cho UI và hành trình người dùng

Parameterized test có thể dùng cho UI khi nhiều trường hợp thực hiện cùng một chuỗi thao tác.

Ví dụ form đăng ký:
- Bỏ trống email.
- Email sai định dạng.
- Email hợp lệ.
- Tên quá dài.
- Thiếu đồng ý điều khoản.

### 12.1. Giữ cấu trúc thao tác rõ

Một test UI có thể:
1. Mở trang đăng ký.
2. Điền dữ liệu theo bộ tham số.
3. Gửi form.
4. Quan sát thông báo hoặc điều hướng.
5. Xác minh trạng thái.

Không nên tham số hóa mọi trường form trong một test duy nhất nếu mỗi trường có quy tắc và cách hiển thị lỗi khác nhau. Có thể chia theo nhóm validation có cùng cách phản hồi.

### 12.2. Cô lập dữ liệu UI

- Dùng email duy nhất theo case.
- Reset form trước mỗi lần thực thi.
- Không dùng chung session nếu test thay đổi trạng thái đăng nhập.
- Xóa tài khoản test nếu tạo thành công.
- Chờ điều kiện UI cụ thể thay vì sleep cố định.

### 12.3. Cẩn trọng với thứ tự và dữ liệu dùng chung

Parameterized test không nên phụ thuộc case trước đã tạo hoặc xóa dữ liệu. Mỗi case cần tự chuẩn bị trạng thái hoặc tham chiếu fixture bất biến. Nếu framework chạy song song, dữ liệu và tài khoản cần namespace riêng.

## 13. Nhiều tham số và tổ hợp dữ liệu

Một test có thể có nhiều tham số:
- Vai trò người dùng.
- Trạng thái tài khoản.
- Loại đơn hàng.
- Phương thức thanh toán.
- Nền tảng.
- Locale.

Nếu mỗi tham số có nhiều giá trị, số tổ hợp tăng nhanh.

Ví dụ:
- 3 vai trò.
- 4 trạng thái tài khoản.
- 3 phương thức thanh toán.
- 2 locale.

Tổng số tổ hợp đầy đủ là:

\[
3 \times 4 \times 3 \times 2 = 72
\]

72 trường hợp có thể tốn thời gian và khó duy trì.

### 13.1. Full Cartesian product

Chạy tất cả tổ hợp phù hợp khi:
- Miền dữ liệu nhỏ.
- Mỗi tổ hợp có ý nghĩa.
- Rủi ro cao cần kiểm tra đầy đủ.
- Thời gian và tài nguyên cho phép.

Không nên tạo tất cả tổ hợp chỉ vì framework có thể làm được. Một số tổ hợp có thể không hợp lệ hoặc không áp dụng.

### 13.2. Pairwise và combinatorial selection

Pairwise testing chọn tập case sao cho mỗi cặp giá trị giữa các tham số xuất hiện ít nhất một lần, giảm số lượng so với full Cartesian product.

Pairwise hữu ích khi nhiều lỗi phát sinh từ tương tác giữa hai yếu tố, nhưng không bảo đảm phát hiện mọi lỗi phụ thuộc ba hoặc nhiều yếu tố. Với rủi ro cao, có thể cần kiểm tra tổ hợp bậc cao hoặc các trường hợp được chọn theo phân tích rủi ro.

### 13.3. Loại trừ tổ hợp không hợp lệ

Ví dụ:
- Tài khoản LOCKED không thể có session mới hợp lệ.
- Phương thức COD không dùng payment gateway.
- Locale không được hỗ trợ không thuộc phạm vi.
- Trạng thái DELIVERED không thể đi cùng trạng thái vận chuyển PENDING trong mô hình dữ liệu chuẩn.

Cần ghi rõ constraint thay vì tạo tổ hợp vô nghĩa rồi bỏ qua ngầm.

### 13.4. Đặt tên tổ hợp

Tên case nên mô tả các yếu tố quan trọng, nhưng không quá dài.

Ví dụ:
- customer_active_card_vi
- customer_locked_card_vi
- admin_active_cod_en

Có thể dùng ID ngắn và metadata trong report để tránh tên quá dài.

## 14. Kiểm soát setup, cleanup và thực thi song song

### 14.1. Setup theo từng bộ tham số

Mỗi case cần được chuẩn bị độc lập khi dữ liệu có thể thay đổi.

Ví dụ:
- Tạo account theo case ID.
- Tạo đơn riêng.
- Gắn correlation ID.
- Nạp fixture phù hợp.
- Xác minh tiền điều kiện trước khi Act.

Không nên tạo một account duy nhất rồi để các case lần lượt thay đổi trạng thái nếu framework có thể chạy song song.

### 14.2. Cleanup theo từng case

Sau mỗi trường hợp:
- Thu hồi session.
- Xóa tài khoản hoặc đơn test.
- Dọn message và file theo owner ID.
- Reset mock/spy.
- Khôi phục fixture nếu test có side effect.
- Ghi nhận cleanup status.

Nếu cleanup chỉ chạy một lần sau cả suite, một case fail có thể làm trạng thái ảnh hưởng tất cả case còn lại.

### 14.3. Chạy song song

Parameterized test thường dễ được framework phân phối song song. Cần kiểm tra:
- Tên và ID dữ liệu duy nhất.
- Không dùng chung tài khoản có thể thay đổi.
- Không tiêu thụ cùng mã một lần.
- Không reset resource dùng chung.
- Không chia sẻ mock state.
- Không phụ thuộc thứ tự case.
- Không ghi vào cùng file hoặc mailbox nếu không có cô lập.

### 14.4. Test phụ thuộc thứ tự nên được thể hiện riêng

Nếu một trường hợp cần dữ liệu do trường hợp trước tạo, đó có thể là workflow test hoặc state transition test. Không nên giả vờ các case độc lập chỉ bằng cách đặt chúng trong một parameterized test.

Có thể tạo fixture cho trạng thái đầu vào hoặc tách test kiểm tra chuỗi chuyển đổi thành một cấu trúc riêng.

## 15. Đánh giá và bảo trì parameterized test

### 15.1. Khi thêm một bộ dữ liệu

Trước khi thêm case, hỏi:
- Case đại diện cho điều kiện hoặc rủi ro nào?
- Có khác biệt hành vi nào cần xác minh?
- Expected result có căn cứ không?
- Có trùng case hiện có không?
- Có cần setup hoặc cleanup riêng không?
- Tên và ID có giúp truy vết không?

Không thêm dữ liệu chỉ để tăng số lượng test.

### 15.2. Khi yêu cầu thay đổi

Nếu ngưỡng miễn phí giao hàng đổi từ 500.000 lên 600.000:
- Cập nhật các case biên.
- Kiểm tra expected result.
- Review case ngay dưới, tại và trên ngưỡng mới.
- Kiểm tra requirement traceability.
- Cập nhật fixture hoặc nguồn dữ liệu.
- Giữ lịch sử các lần chạy trước.

### 15.3. Khi một case thất bại

- Xác định Case ID và dữ liệu cụ thể.
- Lưu actual/expected.
- Xác minh setup và môi trường.
- Chạy lại riêng case nếu có thể và an toàn.
- Kiểm tra defect có phụ thuộc một giá trị hay một tổ hợp.
- Không chạy lại toàn bộ danh sách nếu chỉ một case cần điều tra.

### 15.4. Khi test trở nên khó đọc

Dấu hiệu:
- Bộ dữ liệu có quá nhiều trường tùy chọn.
- Nhiều nhánh if trong test body.
- Expected result được tạo bằng nhiều điều kiện khó hiểu.
- Một số case bỏ qua phần lớn cấu trúc.
- Test name không mô tả tình huống.
- Setup/cleanup có nhiều ngoại lệ.

Cách cải thiện:
- Chia thành nhóm test theo hành vi.
- Tạo kiểu dữ liệu riêng cho từng nhóm.
- Tách logic tạo expected result.
- Dùng helper có tên theo nghiệp vụ.
- Giữ mỗi test structure có một mục tiêu rõ.

## 16. Những lỗi thường gặp khi tham số hóa

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Gom các hành vi khác nhau vào một test | Test body nhiều nhánh, khó hiểu | Chia nhóm theo cấu trúc và oracle |
| Dùng dữ liệu không có tên | Report khó đọc và truy vết | Thêm Case ID và description |
| Expected result lấy từ chính logic đang test | Test có thể luôn Pass | Dùng oracle độc lập |
| Chỉ báo kết quả tổng của cả danh sách | Khó xác định case lỗi | Mỗi bộ tham số có kết quả riêng |
| Dùng chung dữ liệu có thể thay đổi | Case ảnh hưởng lẫn nhau | Tạo fixture riêng theo case |
| Không xét giá trị biên | Bỏ sót lỗi tại ngưỡng | Bổ sung dưới/tại/trên biên |
| Tạo mọi tổ hợp một cách máy móc | Suite lớn và nhiều case vô nghĩa | Chọn tổ hợp theo rủi ro |
| Bỏ qua constraint | Tạo trạng thái không thể xảy ra | Ghi và áp dụng điều kiện loại trừ |
| Dùng vòng lặp che giấu failure | Một lỗi làm dừng hoặc khó phân biệt các case | Dùng parameterized execution/report |
| Chạy song song với resource chung | Race condition và flaky | Namespace, ID và cleanup riêng |
| Không version hóa dataset | Không tái hiện được lịch sử | Gắn dataset version hoặc commit |
| Thêm case chỉ để tăng coverage count | Nhiều test trùng lặp nhưng ít giá trị | Liên kết mỗi case với condition/risk |

## 17. Bài thực hành: tham số hóa kiểm thử giới hạn chuyển khoản

### Bối cảnh

Một API chuyển khoản nội bộ có quy tắc giả định:

- Số tiền phải lớn hơn 0.
- Mỗi giao dịch không vượt quá 100.000.000 đồng.
- Tài khoản nguồn phải ACTIVE.
- Tài khoản nguồn phải có đủ số dư.
- Tài khoản đích phải tồn tại và được phép nhận tiền.
- Khi request được chấp nhận, hệ thống tạo một transaction reference.
- Request không hợp lệ không được làm thay đổi số dư.

Các quy tắc cụ thể trong dự án thật phải lấy từ đặc tả đã được phê duyệt.

### Nhiệm vụ

1. Xác định những trường hợp có cùng cấu trúc hành vi để tham số hóa.
2. Tạo bộ dữ liệu cho số tiền 0, 1, 100.000.000 và 100.000.001 đồng.
3. Thêm trường hợp số dư không đủ và tài khoản nguồn bị khóa.
4. Xác định expected status và error code theo một API contract giả định rõ ràng.
5. Thiết kế cách tạo tài khoản và số dư riêng cho từng case.
6. Xác định assertion trạng thái số dư trước/sau.
7. Nêu cách cô lập khi framework chạy các case song song.
8. Xác định trường hợp nào nên tách thành test structure riêng.

### Gợi ý phân tích

**1. Nhóm theo cấu trúc**

Có thể có một nhóm test validation số tiền:
- Gọi cùng endpoint.
- Cùng kiểu request.
- Expected result là chấp nhận hoặc từ chối theo amount.

Có thể có nhóm riêng cho trạng thái tài khoản và số dư nếu tiền điều kiện hoặc cách tạo dữ liệu khác đáng kể.

**2. Bộ dữ liệu amount**

| Case ID | Amount | Expected |
| --- | ---: | --- |
| TRF-01 | 0 | Từ chối |
| TRF-02 | 1 | Chấp nhận nếu các điều kiện khác đạt |
| TRF-03 | 100.000.000 | Chấp nhận nếu các điều kiện khác đạt |
| TRF-04 | 100.000.001 | Từ chối |

**3. Expected result**

Ví dụ contract giả định:
- Input amount không hợp lệ: HTTP 400, INVALID_AMOUNT.
- Vượt giới hạn: HTTP 422, TRANSFER_LIMIT_EXCEEDED.
- Nguồn bị khóa: HTTP 403, ACCOUNT_NOT_ACTIVE.
- Số dư không đủ: HTTP 409, INSUFFICIENT_FUNDS.
- Thành công: HTTP 201 và transaction reference.

Không dùng các mã ví dụ này nếu API thực tế quy định khác.

**4. Setup**

Mỗi case tạo:
- Source account riêng.
- Destination account riêng.
- Số dư theo điều kiện.
- Tenant/owner phù hợp.
- Correlation ID và idempotency key riêng.

**5. Assertion**

- Với case hợp lệ: số dư nguồn giảm đúng, số dư đích tăng đúng, có một transaction reference.
- Với case không hợp lệ: số dư hai bên không đổi, không có giao dịch thành công.
- Kiểm tra audit/event theo hợp đồng nếu thuộc phạm vi.

**6. Chạy song song**

Dùng account và key riêng cho từng Case ID; không dùng chung nguồn tiền. Cleanup theo test run ID, tránh reset toàn bộ tài khoản test dùng chung.

**7. Tách test**

Nếu test tài khoản LOCKED cần một chuỗi khóa tài khoản hoặc quyền đặc biệt, hãy cân nhắc test riêng. Nếu chỉ kiểm tra endpoint từ chối khi nguồn đã LOCKED, có thể dùng fixture và parameterize theo trạng thái nếu cùng cấu trúc.

## 18. Tự kiểm tra kiến thức

**Câu 1.** Parameterized testing là gì?

**Đáp án:** Là cách thực thi cùng một cấu trúc test với nhiều bộ tham số, trong đó mỗi bộ dữ liệu tạo thành một trường hợp thực thi có kết quả riêng.

**Câu 2.** Khi nào hai trường hợp phù hợp để tham số hóa?

**Đáp án:** Khi chúng có cùng hành động chính, cùng kiểu tiền điều kiện, cùng ranh giới kiểm thử và cùng cách đánh giá; khác biệt chủ yếu nằm ở dữ liệu hoặc expected result có thể biểu diễn rõ bằng tham số.

**Câu 3.** Parameterized test khác data-driven testing thế nào?

**Đáp án:** Parameterized test tập trung vào thực thi một test structure với nhiều bộ tham số; data-driven testing nhấn mạnh tách dữ liệu khỏi logic và có thể dùng nhiều cơ chế cung cấp dữ liệu.

**Câu 4.** Vì sao mỗi bộ tham số cần Case ID?

**Đáp án:** Để report, chạy lại, truy vết defect và liên kết requirement không phụ thuộc thứ tự dòng hoặc vị trí trong danh sách.

**Câu 5.** Có nên tạo expected result bằng chính hàm production đang kiểm tra không?

**Đáp án:** Không. Điều đó có thể khiến test lặp lại cùng lỗi của implementation. Expected result cần dựa trên oracle độc lập hoặc dữ liệu đã được xác minh.

**Câu 6.** Khi nào nên tách parameterized test thành nhiều nhóm?

**Đáp án:** Khi các trường hợp có cấu trúc hành vi, tiền điều kiện, dependency, side effect hoặc cách đánh giá khác nhau đáng kể.

**Câu 7.** Pairwise có bảo đảm mọi lỗi tổ hợp đều được phát hiện không?

**Đáp án:** Không. Pairwise bảo đảm độ phủ từng cặp giá trị theo thiết kế, nhưng lỗi phụ thuộc ba hoặc nhiều yếu tố có thể cần tổ hợp bậc cao hoặc test theo rủi ro.

**Câu 8.** Vì sao cần dữ liệu riêng khi chạy parameterized test song song?

**Đáp án:** Để tránh race condition, thay đổi trạng thái lẫn nhau, trùng ID và cleanup nhầm tài nguyên của case khác.

## 19. Tổng kết

Tham số hóa giúp tổ chức các trường hợp có cùng cấu trúc hành vi thành một test có thể thực thi với nhiều bộ dữ liệu:

- **Test structure** mô tả hành động và cách đánh giá; **parameter set** cung cấp input, precondition và expected result cho từng lần chạy.
- Mỗi bộ tham số nên có Case ID, tên dễ hiểu, dữ liệu rõ kiểu/đơn vị và kết quả mong đợi có căn cứ.
- Chỉ gom các trường hợp có cùng cấu trúc, cùng ranh giới và cách đánh giá tương thích; tách nhóm khi hành vi hoặc setup khác nhau đáng kể.
- Parameterized test có thể kết hợp với data provider, CSV/JSON, fixture, factory hoặc generator.
- Bộ dữ liệu nên bao gồm luồng hợp lệ, không hợp lệ, giá trị biên, phân vùng tương đương và tổ hợp điều kiện theo rủi ro.
- Expected result phải đến từ oracle độc lập, không lấy trực tiếp từ logic đang kiểm tra.
- Báo cáo cần tách kết quả từng case để có thể chạy lại và truy vết defect.
- Setup, cleanup, ID duy nhất và namespace riêng giúp các case độc lập, đặc biệt khi chạy song song.
- Pairwise giúp giảm số tổ hợp nhưng không thay thế phân tích rủi ro hoặc kiểm tra tổ hợp bậc cao khi cần.
- Tham số hóa không phải mục tiêu tự thân; một test dễ đọc, có giá trị và bảo trì được quan trọng hơn số lượng case được gom vào cùng một cấu trúc.

**Nguyên tắc thực hành:** trước khi tham số hóa, hãy chứng minh các trường hợp thực sự chia sẻ cùng một cấu trúc hành vi và một cách đánh giá rõ ràng. Sau đó, đặt tên từng bộ dữ liệu, xác định expected result độc lập và bảo đảm mỗi lần thực thi có thể được báo cáo, chạy lại và truy vết riêng.
