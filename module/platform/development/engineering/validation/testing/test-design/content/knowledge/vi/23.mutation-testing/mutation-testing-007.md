# Dùng mutant sống sót để cải thiện dữ liệu hoặc assertion

Mutation testing đánh giá khả năng phát hiện lỗi của bộ test bằng cách tạo các thay đổi nhỏ có chủ đích trong mã nguồn, gọi là mutant, rồi chạy test để xem thay đổi đó có bị phát hiện hay không. Một mutant sống sót (survived mutant) cho biết bộ test vẫn Pass dù mã đã bị thay đổi theo cách mà công cụ mutation testing có thể quan sát.

Mutant sống sót là tín hiệu cần điều tra, không phải chỉ thị tự động thêm assertion. Có thể test chưa tạo đúng dữ liệu để đi tới đoạn mã bị thay đổi; test đã đi qua đoạn mã nhưng không kiểm tra kết quả; expected result chưa đủ chính xác; hoặc mutant không làm thay đổi hành vi quan sát được trong miền đang kiểm tra. Mỗi nguyên nhân cần một cách xử lý khác nhau.

Bài học này tập trung vào cách đọc mutant sống sót và chuyển kết quả mutation testing thành cải tiến cụ thể cho test case. Trọng tâm là xác định test cần dữ liệu tốt hơn hay assertion mạnh hơn, xác minh oracle trước khi sửa, xử lý mutant tương đương và duy trì truy vết giữa yêu cầu, mutant, test và rủi ro.

## 1. Mutant sống sót cho biết điều gì?

Mutation testing tạo một phiên bản mã đã thay đổi. Thay đổi đó thường mô phỏng một lỗi lập trình nhỏ, chẳng hạn đổi toán tử, bỏ điều kiện, thay hằng số hoặc đổi giá trị trả về.

Ví dụ, hàm áp dụng giảm giá:

~~~python
def discount(amount):
    if amount >= 500000:
        return amount * 0.10
    return 0
~~~

Một mutant có thể đổi toán tử lớn hơn hoặc bằng thành lớn hơn. Nếu bộ test chỉ dùng 600.000 và 400.000, cả mã gốc lẫn mutant đều có thể cho kết quả giống nhau. Mutant sống sót vì dữ liệu chưa phân biệt được hai cách triển khai.

Nếu thêm test với đúng 500.000 và kỳ vọng giảm 50.000, mutant sẽ bị phát hiện. Test mới không chỉ làm tăng số lượng test; nó kiểm tra trực tiếp quy tắc “từ 500.000 trở lên”.

Một mutant sống sót có thể chỉ ra:

- Dữ liệu chưa kích hoạt điều kiện bị thay đổi.
- Test đã thực thi đoạn mã nhưng không kiểm tra tác động của nó.
- Assertion chỉ kiểm tra kết quả quá chung.
- Expected result không phản ánh đúng quy tắc nghiệp vụ.
- Một trạng thái, quyền hoặc tiền điều kiện cần thiết chưa được thiết lập.
- Test không chạy trong suite mutation đang được đánh giá.
- Mutant không làm thay đổi hành vi quan sát được trong phạm vi hợp lệ.
- Mutation operator tạo ra một thay đổi không phù hợp với mã hoặc cấu hình.

Vì vậy, câu hỏi đầu tiên không phải “cần thêm test nào?” mà là “mutant đã thay đổi điều gì, và bộ test hiện tại đã quan sát điều đó đến đâu?”.

## 2. Phân biệt các kết quả mutation testing

Công cụ mutation testing thường phân loại kết quả của từng mutant. Tên trạng thái có thể khác nhau giữa các công cụ, nhưng các khái niệm phổ biến gồm:

| Kết quả | Ý nghĩa khái quát | Cách xử lý |
|---|---|---|
| Killed | Có ít nhất một test thất bại do mutant | Xem xét test nào phát hiện và bằng chứng có đúng mục tiêu không |
| Survived | Test chạy xong nhưng không phát hiện mutant | Điều tra dữ liệu, assertion và oracle |
| No coverage / Not reached | Test không thực thi đoạn mã bị thay đổi | Xem lại tiền điều kiện, dữ liệu hoặc phạm vi test |
| Timeout | Mutant làm test hoặc chương trình vượt giới hạn thời gian | Tái hiện và phân tích riêng; không tự coi là killed |
| Compile error / Invalid mutant | Phiên bản mutant không biên dịch hoặc không thể chạy | Kiểm tra operator và mã nguồn |
| Equivalent | Thay đổi không làm thay đổi hành vi quan sát được trong miền đang xét | Ghi căn cứ và xử lý theo chính sách |

Không phải công cụ nào cũng có trạng thái No coverage hoặc Equivalent tự động. Có công cụ báo mutant là Survived dù thực tế không có test nào đi tới dòng bị thay đổi. Khi đó, cần đọc coverage hoặc trace chi tiết trước khi kết luận.

### 2.1. Survived không đồng nghĩa với không được thực thi

Một mutant có thể sống sót trong hai tình huống khác nhau:

1. Không test nào đi tới đoạn mã bị thay đổi.
2. Test đã đi tới đoạn mã nhưng kết quả sai không được assertion phát hiện.

Hai trường hợp cần sửa theo hướng khác nhau. Trường hợp đầu thường cần xem lại dữ liệu, tiền điều kiện, fixture hoặc phạm vi suite. Trường hợp sau thường cần xem lại oracle và assertion.

### 2.2. Killed không tự động chứng minh test tốt

Mutant có thể bị killed vì một test thất bại do lỗi setup, timeout hoặc một assertion không liên quan. Điều đó chưa chứng minh test phát hiện đúng hành vi bị thay đổi.

Hãy kiểm tra:

- Test thất bại ở assertion nào?
- Assertion đó có liên quan đến dòng hoặc điều kiện bị mutant thay đổi không?
- Test có chạy ổn định trên mã gốc không?
- Test có thất bại vì một nguyên nhân phụ thuộc môi trường không?
- Kết quả có tái hiện được không?

Một mutant chỉ được coi là bị phát hiện có ý nghĩa khi test thất bại vì hành vi mục tiêu khác với kỳ vọng có căn cứ.

## 3. Đọc mutant trước khi thay đổi test

Trước khi thêm dữ liệu hoặc sửa assertion, hãy hiểu chính xác mutation operator đã làm gì.

Một báo cáo mutation hữu ích thường cung cấp:

- File và vị trí mã bị thay đổi.
- Dạng operator.
- Mã gốc và mã mutant.
- Test đã chạy.
- Test nào làm mutant bị killed hoặc mutant sống sót.
- Coverage tại vị trí bị thay đổi nếu công cụ hỗ trợ.
- Log hoặc stack trace.
- Phiên bản mã nguồn và cấu hình chạy.

Ví dụ:

| Mã gốc | Mutant | Ý nghĩa thay đổi |
|---|---|---|
| amount lớn hơn hoặc bằng limit | amount lớn hơn limit | Loại bỏ trường hợp bằng ngưỡng |
| is_active AND has_role | is_active OR has_role | Thay điều kiện bắt buộc bằng điều kiện thay thế |
| return total trừ discount | return total cộng discount | Đổi phép tính tổng |
| if count bằng 0 | if count khác 0 | Đảo điều kiện kiểm tra rỗng |
| return true | return false | Đảo kết quả Boolean |
| items.length | items.length trừ 1 | Thay đổi giới hạn số phần tử |

Không nên đọc tên operator rồi đoán tác động. Hãy so sánh mã gốc với mutant trong ngữ cảnh hàm, kiểu dữ liệu, luồng gọi và yêu cầu liên quan.

### 3.1. Xác định hành vi bị ảnh hưởng

Với mỗi mutant, hãy ghi:

- Điều kiện hoặc phép tính nào bị thay đổi?
- Dữ liệu nào khiến kết quả gốc và mutant khác nhau?
- Trạng thái nào cần có để đoạn mã được thực thi?
- Đầu ra hoặc tác động nào có thể quan sát?
- Yêu cầu hoặc rủi ro nào quy định hành vi đúng?

Ví dụ, mutant đổi điều kiện amount lớn hơn hoặc bằng 500.000 thành amount lớn hơn 500.000 chỉ tạo khác biệt tại đúng ngưỡng. Nếu dữ liệu test không thể bằng ngưỡng do cách tạo fixture, việc thêm một giá trị ngẫu nhiên khác sẽ không giúp phát hiện mutant.

## 4. Chẩn đoán: dữ liệu chưa kích hoạt mutant

Dữ liệu test quyết định chương trình đi qua nhánh nào. Nếu dữ liệu không làm điều kiện thay đổi, mutant có thể không ảnh hưởng đến kết quả.

### 4.1. Ví dụ với giá trị biên

Mã gốc:

~~~python
def can_register(available_slots):
    return available_slots > 0
~~~

Mutant:

~~~python
def can_register(available_slots):
    return available_slots >= 0
~~~

Nếu test chỉ dùng 5 chỗ và -1 chỗ, cả hai phiên bản cho kết quả giống nhau:

| Input | Mã gốc | Mutant |
|---:|---|---|
| 5 | True | True |
| -1 | False | False |

Mutant sống sót vì dữ liệu không nằm ở điểm phân biệt. Test với 0 chỗ mới phát hiện:

| Input | Mã gốc | Mutant |
|---:|---|---|
| 0 | False | True |

Dữ liệu bổ sung có lý do rõ: nó kiểm tra ranh giới giữa còn chỗ và hết chỗ.

### 4.2. Ví dụ với lớp tương đương

Giả sử quyền truy cập yêu cầu người dùng có vai trò admin. Test hiện tại chỉ dùng tài khoản admin hợp lệ và tài khoản chưa đăng nhập. Mutant bỏ điều kiện kiểm tra vai trò có thể vẫn sống sót nếu request chưa đăng nhập bị chặn ở lớp xác thực trước khi tới đoạn kiểm tra quyền.

Cần tạo dữ liệu cho người dùng đã đăng nhập nhưng không có vai trò admin. Trường hợp này cô lập quy tắc phân quyền và đi tới điều kiện bị thay đổi.

### 4.3. Ví dụ với trạng thái

Một hàm chỉ cho phép hủy đơn khi đơn đang ở trạng thái Pending. Test hiện tại chỉ tạo đơn Pending. Mutant bỏ kiểm tra trạng thái sẽ không tạo khác biệt trên dữ liệu này.

Cần thêm đơn ở trạng thái Paid, Cancelled hoặc trạng thái khác mà hợp đồng quy định không được hủy. Mỗi trạng thái được chọn cần có lý do, đặc biệt nếu hành vi từ chối hoặc hoàn tiền khác nhau.

### 4.4. Dấu hiệu dữ liệu chưa đủ

- Test chỉ dùng giá trị thông thường, không dùng biên.
- Không có test cho lớp không hợp lệ hoặc trạng thái bị từ chối.
- Nhiều điều kiện cùng thay đổi khiến không biết điều kiện nào quyết định kết quả.
- Fixture luôn tạo cùng một trạng thái.
- Dữ liệu không thể đi tới đoạn mã mutant.
- Test không có dữ liệu đại diện cho trường hợp mutant làm thay đổi kết quả.

Cách cải thiện là chọn dữ liệu có khả năng phân biệt mã gốc và mutant, đồng thời bảo đảm nó đại diện cho một quy tắc hoặc rủi ro có thật.

## 5. Chẩn đoán: assertion chưa đủ mạnh

Nếu test đã thực thi đoạn mã bị thay đổi nhưng vẫn Pass, có thể test không quan sát hoặc không xác minh thuộc tính chịu ảnh hưởng.

### 5.1. Assertion chỉ kiểm tra kết quả quá chung

Mã gốc:

~~~python
def calculate_discount(amount):
    if amount >= 500000:
        return amount * 0.10
    return 0
~~~

Mutant:

~~~python
def calculate_discount(amount):
    if amount >= 500000:
        return amount * 0.20
    return 0
~~~

Test yếu:

~~~python
def test_discount_is_calculated():
    result = calculate_discount(600000)
    assert result >= 0
~~~

Cả 60.000 và 120.000 đều thỏa điều kiện kết quả không âm, vì vậy mutant sống sót.

Test mạnh hơn:

~~~python
def test_discount_is_ten_percent_at_eligible_amount():
    assert calculate_discount(600000) == 60000
~~~

Assertion kiểm tra chính xác quy tắc tỷ lệ 10%. Nếu hệ thống có làm tròn, cần dùng expected value và cách so sánh phù hợp với hợp đồng tiền tệ.

### 5.2. Chỉ kiểm tra response mà bỏ qua tác động

Một API tạo đăng ký có thể trả HTTP 200 nhưng tạo hai bản ghi hoặc gán sai học viên. Nếu test chỉ kiểm tra mã phản hồi, mutant bỏ qua kiểm tra trùng có thể sống sót.

Có thể cần kiểm tra:

- Mã phản hồi và schema.
- ID đăng ký được trả về.
- Bản ghi được lưu đúng học viên và lớp.
- Số lượng đăng ký chỉ tăng một lần.
- Trạng thái lớp và số chỗ nhất quán.
- Không tạo sự kiện hoặc tác động phụ ngoài quy tắc.

Không cần đưa mọi assertion vào mọi test. Chọn các thuộc tính trực tiếp liên quan đến mục tiêu của test.

### 5.3. Chỉ kiểm tra trạng thái trước thao tác

Một test có thể xác nhận fixture đã tạo đúng trạng thái ban đầu nhưng không kiểm tra trạng thái sau hành động. Mutant thay đổi cập nhật dữ liệu có thể sống sót.

Hãy xác định rõ:

- Trạng thái trước thao tác.
- Hành động thực hiện.
- Trạng thái sau thao tác.
- Các bất biến phải giữ.
- Tác động phụ được phép hoặc bị cấm.

### 5.4. Assertion không phân biệt được kết quả gốc và mutant

Một assertion hữu ích phải có khả năng phân biệt hành vi mong đợi với hành vi do mutant tạo ra. Có thể đặt câu hỏi:

“Nếu chạy cùng dữ liệu trên mã gốc và mutant, assertion nào sẽ cho kết quả khác?”

Nếu không chỉ ra được assertion cụ thể, test có thể chưa đủ mạnh hoặc mutant chưa tạo khác biệt quan sát được.

## 6. Phân biệt lỗi dữ liệu và lỗi assertion

Có thể dùng ma trận sau để quyết định hướng điều tra:

| Đoạn mã mutant có được thực thi? | Kết quả mutant có được quan sát? | Hướng điều tra |
|---|---|---|
| Không | Không | Tiền điều kiện, dữ liệu, fixture, routing hoặc phạm vi suite |
| Có | Không | Test không đọc kết quả hoặc không quan sát tác động |
| Có | Có nhưng không so sánh đúng | Assertion yếu hoặc oracle chưa đầy đủ |
| Có | Có và kỳ vọng chưa rõ | Làm rõ yêu cầu hoặc quy tắc trước khi sửa test |
| Có | Có nhưng khác biệt không có ý nghĩa theo hợp đồng | Đánh giá mutant tương đương hoặc ngoài miền |
| Không rõ | Không rõ | Thu thập coverage/trace và tái chạy mutant có kiểm soát |

Cần xác minh dữ liệu và assertion theo thứ tự hợp lý. Nếu mã mutant chưa được thực thi, sửa assertion sẽ không giải quyết vấn đề. Nếu đoạn mã đã chạy nhưng test không quan sát kết quả, thay đổi dữ liệu có thể chỉ làm test phức tạp hơn mà không tăng khả năng phát hiện lỗi.

## 7. Dùng dữ liệu để phân biệt mutant

Một test data set tốt không chỉ chạy qua nhánh mà còn làm cho hành vi đúng và hành vi bị đột biến cho ra kết quả khác nhau.

### 7.1. Chọn dữ liệu phân biệt

Quy trình:

1. Đọc mã gốc và mutant.
2. Tìm điều kiện mà hai phiên bản có hành vi khác nhau.
3. Xác định miền đầu vào tạo khác biệt.
4. Kiểm tra dữ liệu có hợp lệ và đại diện cho quy tắc không.
5. Giữ các điều kiện không thuộc mục tiêu ở trạng thái ổn định.
6. Tạo test với expected result có căn cứ.
7. Chạy trên mã gốc và xác nhận Pass.
8. Chạy trên mutant và xác nhận test phát hiện khác biệt.

Ví dụ, với điều kiện amount lớn hơn hoặc bằng 500.000 và amount lớn hơn 500.000, miền phân biệt là đúng 500.000. Chọn 600.000 hoặc 499.999 sẽ không phân biệt được hai biểu thức.

### 7.2. Không dùng dữ liệu bất hợp lệ chỉ để giết mutant

Nếu mutant bỏ kiểm tra quyền nhưng test dùng token hỏng, request có thể bị chặn trước khi tới kiểm tra quyền. Nếu mục tiêu là phân quyền, token cần hợp lệ và người dùng cần đăng nhập nhưng thiếu quyền.

Dữ liệu phải kích hoạt đúng quy tắc đang kiểm tra. Dùng dữ liệu lỗi không liên quan có thể làm test thất bại ở một lớp khác và che mất hành vi mục tiêu.

### 7.3. Giữ dữ liệu có thể tái hiện

Dữ liệu nên được ghi rõ:

- Giá trị đầu vào.
- Kiểu dữ liệu.
- Trạng thái ban đầu.
- Quan hệ giữa các bản ghi.
- Quyền và vai trò.
- Thời gian hoặc múi giờ nếu có.
- Cấu hình ảnh hưởng đến kết quả.
- Seed ngẫu nhiên nếu có.

Tránh phụ thuộc vào dữ liệu đang thay đổi, đồng hồ thực hoặc thứ tự chạy test nếu mục tiêu không yêu cầu các yếu tố đó.

## 8. Dùng assertion để phân biệt mutant

Khi đoạn mã đã được thực thi, hãy xem xét assertion theo hành vi công khai hoặc hợp đồng của thành phần.

### 8.1. Assertion giá trị

Dùng khi kết quả có thể xác định chính xác:

~~~python
assert calculate_discount(600000) == 60000
~~~

Với số tiền, cần xác định đơn vị nhỏ nhất, quy tắc làm tròn và kiểu biểu diễn. Không so sánh số thực theo phép bằng tuyệt đối nếu thuật toán hoặc hợp đồng cho phép sai số.

### 8.2. Assertion trạng thái

Dùng khi hành động làm thay đổi trạng thái:

~~~python
assert order.status == "Cancelled"
assert order.cancelled_at is not None
~~~

Chỉ kiểm tra trường trạng thái nếu đó là một phần của hợp đồng hoặc trách nhiệm cần xác minh. Nếu thời điểm được tạo động, kiểm tra miền hoặc quan hệ thay vì một timestamp cố định.

### 8.3. Assertion tác động phụ

Dùng khi cần xác minh giao dịch, sự kiện hoặc lời gọi phụ thuộc:

- Số bản ghi được tạo.
- Số sự kiện được phát.
- Một khoản tiền được ghi nhận đúng một lần.
- Một thông báo được gửi theo quy tắc.
- Không có thay đổi dữ liệu khi request bị từ chối.

Không nên chỉ kiểm tra mock được gọi nếu mục tiêu thực sự là tác động đã xảy ra trong hệ thống. Chọn đúng lớp test và nguồn bằng chứng.

### 8.4. Assertion phủ định

Nhiều quy tắc quan trọng yêu cầu chứng minh điều không được xảy ra:

- Không tạo bản ghi.
- Không trừ chỗ.
- Không ghi nhận thanh toán.
- Không gửi thông báo.
- Không tiết lộ dữ liệu.
- Không thay đổi trạng thái khi quyền bị từ chối.

Assertion phủ định cần kiểm tra nguồn dữ liệu hoặc tác động có thẩm quyền. Chỉ kiểm tra response lỗi có thể chưa đủ nếu hệ thống đã ghi dữ liệu trước khi trả lỗi.

### 8.5. Tránh assertion quá gắn với triển khai

Không nên thêm assertion chỉ để kiểm tra cách cài đặt nội bộ nếu hợp đồng không cam kết điều đó. Ví dụ:

- Số lần gọi private helper không ảnh hưởng hành vi.
- Tên biến hoặc thứ tự gọi nội bộ.
- Câu SQL chính xác khi yêu cầu chỉ cam kết kết quả dữ liệu.
- Log chứa timestamp hoặc ID ngẫu nhiên không ổn định.

Một mutant sống sót không phải lý do để khóa chặt chi tiết triển khai. Hãy xác minh hành vi có ý nghĩa qua API, trạng thái, kết quả và hợp đồng.

## 9. Ví dụ hoàn chỉnh: cải thiện dữ liệu tại giá trị biên

Giả sử quy tắc là người học được đăng ký nếu lớp còn ít nhất một chỗ.

Mã gốc:

~~~python
def can_register(available_slots):
    return available_slots > 0
~~~

Mutant:

~~~python
def can_register(available_slots):
    return available_slots >= 0
~~~

Bộ test hiện tại:

| Test ID | Input | Expected | Kết quả |
|---|---:|---|---|
| TC-REG-01 | 5 | Cho phép | Pass |
| TC-REG-02 | -1 | Từ chối | Pass |

Mutant sống sót vì cả hai đầu vào đều cho kết quả giống mã gốc.

**Phân tích:** Mutant thay đổi hành vi tại đúng 0 chỗ. Bộ test chưa có dữ liệu biên đại diện cho trạng thái hết chỗ.

Test bổ sung:

| Trường | Nội dung |
|---|---|
| Test ID | TC-REG-03 |
| Requirement | REQ-REG-CAPACITY-01 |
| Mục tiêu | Từ chối đăng ký khi số chỗ còn lại bằng 0 |
| Tiền điều kiện | Lớp đã đạt sức chứa; học viên đủ điều kiện; chưa đăng ký |
| Input | available_slots = 0 |
| Expected | Không cho phép đăng ký |
| Assertion | Không tạo đăng ký; số chỗ không âm; phản hồi thể hiện hết chỗ |
| Mutant cần phát hiện | M1: thay > 0 thành >= 0 |

Test này bổ sung giá trị biên có căn cứ. Nó không chỉ nhằm giết mutant mà còn bảo vệ quy tắc sức chứa.

## 10. Ví dụ hoàn chỉnh: cải thiện assertion cho phép tính

Giả sử quy tắc giảm giá là 10% khi giỏ hàng đạt ít nhất 500.000 VND.

Mã gốc:

~~~python
def calculate_discount(amount):
    if amount >= 500000:
        return amount * 0.10
    return 0
~~~

Mutant đổi tỷ lệ 10% thành 20%.

Test hiện tại:

~~~python
def test_discount():
    result = calculate_discount(600000)
    assert result > 0
~~~

Test đi qua nhánh giảm giá và quan sát giá trị trả về, nhưng assertion chỉ kiểm tra giá trị dương. Mã gốc trả 60.000 và mutant trả 120.000; cả hai đều Pass.

**Cải tiến:** Thay assertion yếu bằng kỳ vọng cụ thể theo quy tắc:

~~~python
def test_discount_is_ten_percent():
    assert calculate_discount(600000) == 60000
~~~

Nếu tiền được biểu diễn bằng số nguyên theo đơn vị nhỏ nhất hoặc có quy tắc làm tròn, test cần sử dụng chính sách đó.

| Khía cạnh | Trước | Sau |
|---|---|---|
| Dữ liệu | 600.000 | 600.000 |
| Đoạn mã được thực thi | Nhánh giảm giá | Nhánh giảm giá |
| Assertion | Kết quả lớn hơn 0 | Kết quả đúng 60.000 |
| Mutant | Sống sót | Bị phát hiện |
| Ý nghĩa | Chỉ xác minh có kết quả dương | Xác minh đúng tỷ lệ giảm |

Trong trường hợp này, dữ liệu đã đủ để phân biệt hai phiên bản. Vấn đề nằm ở assertion.

## 11. Ví dụ: mutant bỏ kiểm tra quyền

Mã gốc:

~~~python
def can_edit_fee(user, course):
    return user.active and user.has_role("admin") and course.is_open
~~~

Mutant:

~~~python
def can_edit_fee(user, course):
    return user.active and course.is_open
~~~

Bộ test hiện tại có:

- Admin đang hoạt động, khóa học đang mở: được sửa.
- Người chưa đăng nhập: bị từ chối.

Mutant có thể sống sót vì người chưa đăng nhập bị chặn trước khi hàm can_edit_fee được gọi. Test không đi tới điểm kiểm tra vai trò với một người dùng đã xác thực.

Test cần bổ sung:

- Người dùng đã đăng nhập và đang hoạt động.
- Người dùng không có vai trò admin.
- Khóa học đang mở.
- Thực hiện thao tác sửa học phí.

Expected result:

- Từ chối thao tác.
- Học phí không thay đổi.
- Không tạo audit event thành công.
- Phản hồi theo hợp đồng phân quyền.

Test này chứng minh điều kiện vai trò là bắt buộc. Nó cũng kiểm tra rằng dữ liệu không bị thay đổi khi người dùng thiếu quyền.

## 12. Khi mutant sống sót vì oracle chưa rõ

Không phải lúc nào cũng có thể cải thiện test ngay. Có thể mã mutant làm thay đổi hành vi nhưng yêu cầu không nói rõ hành vi nào đúng.

Ví dụ, một mutant thay đổi thứ tự hai phần tử có cùng điểm trong kết quả tìm kiếm. Nếu đặc tả chỉ yêu cầu sắp xếp theo điểm, không có tie-breaker, cả hai thứ tự có thể hợp lệ.

Trong trường hợp đó:

1. Ghi lại khác biệt giữa mã gốc và mutant.
2. Xác định thuộc tính nào đã được yêu cầu cam kết.
3. Kiểm tra API hoặc hợp đồng có quy định thứ tự phụ không.
4. Nếu chưa có, làm rõ với chủ sở hữu yêu cầu.
5. Không thêm assertion cho thứ tự chưa được cam kết.
6. Phân loại mutant theo chính sách dự án nếu thay đổi không tạo khác biệt quan sát được trong miền hợp lệ.

Không nên tự đặt expected result để làm mutant bị killed. Assertion không có căn cứ có thể khiến test từ chối một hành vi hợp lệ và làm bộ test mong manh.

### 12.1. Tách giả định khỏi yêu cầu

Trong lúc điều tra, có thể ghi:

- **Yêu cầu đã xác nhận:** kết quả được sắp xếp theo điểm giảm dần.
- **Giả định chưa xác nhận:** các phần tử bằng điểm phải sắp xếp theo ID tăng dần.
- **Mutant:** thay đổi thứ tự phần tử đồng điểm.
- **Câu hỏi cần làm rõ:** có cam kết tie-breaker không?
- **Quyết định tạm thời:** không dùng thứ tự ID làm oracle cho đến khi có xác nhận.

Việc ghi rõ giả định giúp người khác không nhầm quyết định thiết kế test với quy tắc sản phẩm.

## 13. Mutant tương đương và mutant không thể phân biệt

Mutant tương đương (equivalent mutant) là mutant không làm thay đổi hành vi quan sát được trong miền đầu vào và môi trường đang xét. Một số mutant chỉ tương đương trong phạm vi test hoặc miền được phân tích; không thể kết luận tương đương toàn cục chỉ vì chưa tìm được dữ liệu phân biệt.

Ví dụ:

~~~python
def is_valid_age(age):
    if age < 0:
        return False
    return True
~~~

Một mutant có thể thay return True bằng return age >= 0. Nếu nhánh này chỉ được gọi sau khi đã bảo đảm age không âm, hai phiên bản có thể tương đương trong miền hợp lệ của hàm ở lớp gọi đó. Nhưng nếu hàm có thể nhận số âm trực tiếp, chúng không tương đương.

### 13.1. Cách đánh giá mutant tương đương

- Xác định miền đầu vào của thành phần.
- Kiểm tra tiền điều kiện và các lớp gọi.
- Xác định mọi đầu ra và tác động quan sát được.
- Tìm trường hợp phân biệt nếu có.
- Kiểm tra mutant có thay đổi exception, hiệu năng hoặc trạng thái không thuộc phạm vi không.
- Ghi căn cứ và phạm vi kết luận.
- Xin review theo quy trình nếu dự án yêu cầu phê duyệt loại trừ.

Nếu không thể chứng minh tương đương, nên ghi là unresolved hoặc trạng thái tương ứng thay vì tự loại. Công cụ thường không thể tự xác định mọi mutant tương đương.

### 13.2. Không dùng equivalent làm nhãn cho test yếu

Một mutant không bị test phát hiện không có nghĩa nó tương đương. Nếu chưa xem xét dữ liệu, assertion và miền đầu vào, việc gắn nhãn equivalent sẽ che giấu khoảng trống thực sự.

## 14. Dùng mutant sống sót để tìm test bị thiếu

Một mutant có thể cho thấy một lớp tương đương, giá trị biên, điều kiện hoặc trạng thái chưa được đại diện.

| Dạng mutant | Câu hỏi cần đặt | Kỹ thuật có thể dùng |
|---|---|---|
| Đổi >= thành > | Có test đúng tại ngưỡng chưa? | Boundary Value Analysis |
| Đổi AND thành OR | Từng điều kiện bắt buộc có được cô lập? | Decision Table, MC/DC |
| Bỏ kiểm tra trạng thái | Có test ở trạng thái không được phép? | State Transition Testing |
| Bỏ kiểm tra quyền | Có người dùng đã đăng nhập nhưng thiếu quyền? | Role/Permission Matrix |
| Đổi giới hạn vòng lặp | Có test số phần tử 0, 1, giới hạn và vượt giới hạn? | Boundary và Equivalence Partitioning |
| Bỏ lọc bản ghi | Có dữ liệu thuộc và không thuộc điều kiện lọc? | Equivalence Partitioning |
| Đổi phép tính tiền | Có assertion kiểm tra giá trị chính xác và làm tròn? | Calculation test, Boundary Analysis |
| Bỏ kiểm tra trùng | Có test gửi lặp hoặc dữ liệu trùng? | State, Idempotency, Data Combination |

Bảng này là hướng dẫn điều tra, không phải ánh xạ cứng. Một mutant có thể liên quan nhiều kỹ thuật; cần chọn theo quy tắc và dữ liệu thực tế.

### 14.1. Điều kiện logic và MC/DC

Với biểu thức:

\[
Decision = A \land B \land C
\]

một mutant đổi AND thành OR có thể sống sót nếu test chỉ dùng trường hợp tất cả điều kiện đúng và tất cả điều kiện sai. Hãy xem xét các trường hợp giữ hai điều kiện ổn định và thay đổi điều kiện còn lại để chứng minh tác động độc lập khi tiêu chí yêu cầu.

| Test | A | B | C | Decision gốc |
|---|---|---|---|---|
| TC-01 | True | True | True | True |
| TC-02 | False | True | True | False |
| TC-03 | True | False | True | False |
| TC-04 | True | True | False | False |

Bộ test này minh họa cách cô lập từng điều kiện so với trường hợp cơ sở. Trong biểu thức phức tạp, cần tuân theo định nghĩa MC/DC mà dự án áp dụng, đặc biệt khi có short-circuit, masking hoặc điều kiện phụ thuộc.

## 15. Dùng mutant sống sót để cải thiện assertion theo lớp

Assertion có thể được xem xét theo lớp kết quả:

1. **Phản hồi:** mã trạng thái, schema và thông báo.
2. **Giá trị:** kết quả tính toán hoặc dữ liệu trả về.
3. **Trạng thái:** trạng thái trước và sau hành động.
4. **Tác động phụ:** bản ghi, sự kiện, giao dịch hoặc thông báo.
5. **Bất biến:** điều kiện luôn phải giữ, như số chỗ không âm.
6. **Quyền và dữ liệu:** người dùng chỉ truy cập phạm vi được phép.
7. **Tính nhất quán:** nhiều nguồn dữ liệu phản ánh cùng một kết quả.

Không phải mọi test đều cần assertion ở tất cả lớp. Hãy chọn lớp trực tiếp liên quan đến mutant và mục tiêu nghiệp vụ.

### 15.1. Tránh assertion chỉ xác minh “không lỗi”

Một test chỉ xác minh hàm không ném exception có thể hữu ích khi mục tiêu là khả năng xử lý một đầu vào cụ thể. Nhưng nó không chứng minh phép tính hoặc trạng thái đúng.

Nếu mutant thay đổi giá trị trả về nhưng không gây exception, test đó có thể sống sót. Hãy bổ sung assertion về thuộc tính cần bảo vệ nếu có oracle.

### 15.2. Assertion theo bất biến

Khi expected output chính xác khó tính, có thể dùng invariant có căn cứ:

- Số chỗ không âm.
- Không có đăng ký trùng theo khóa nghiệp vụ.
- Tổng phân bổ bằng tổng nguồn trong phạm vi quy định.
- Không có khoản thanh toán thứ hai cho cùng giao dịch idempotent.
- Bản ghi bị từ chối không làm thay đổi trạng thái.
- Tất cả ID kết quả đều thuộc phạm vi người dùng được phép xem.

Invariant cần đủ mạnh và đúng với hợp đồng. Một invariant quá chung như “tổng lớn hơn hoặc bằng 0” có thể không phát hiện nhiều mutant.

## 16. Quy trình điều tra mutant sống sót

Có thể áp dụng quy trình sau cho từng mutant:

1. **Xác nhận mã gốc:** chạy test suite trên mã gốc và bảo đảm baseline Pass.
2. **Đọc mutation diff:** xác định chính xác thay đổi và vị trí.
3. **Xác định phạm vi:** tìm yêu cầu, quy tắc, điều kiện hoặc rủi ro liên quan.
4. **Kiểm tra reachability:** xem test có thực thi đoạn mã bị thay đổi không.
5. **Kiểm tra dữ liệu:** xác định đầu vào hiện tại có làm mã gốc và mutant khác nhau không.
6. **Kiểm tra quan sát:** xác định test có đọc kết quả hoặc tác động bị thay đổi không.
7. **Kiểm tra assertion:** xem assertion có phân biệt đúng và sai không.
8. **Kiểm tra oracle:** xác nhận expected result có căn cứ.
9. **Chọn hành động:** cải thiện dữ liệu, assertion, tiền điều kiện, harness hoặc phân loại mutant.
10. **Tạo test hoặc cập nhật test:** ghi mục tiêu và rationale.
11. **Chạy mã gốc:** xác nhận test mới Pass ổn định.
12. **Chạy mutant:** xác nhận test phát hiện đúng thay đổi.
13. **Chạy regression suite:** kiểm tra tác động tới các test liên quan.
14. **Cập nhật truy vết:** liên kết mutant, test, yêu cầu và rủi ro.

### 16.1. Câu hỏi chẩn đoán nhanh

- Mutant thay đổi toán tử, điều kiện, hằng số hay tác động nào?
- Có test nào gọi tới hàm hoặc dòng đó không?
- Dữ liệu hiện tại có nằm trong miền tạo khác biệt không?
- Các điều kiện khác có đang chặn trước khi tới đoạn mã không?
- Test có kiểm tra kết quả bị thay đổi không?
- Assertion có đủ cụ thể không?
- Expected result có được yêu cầu xác nhận không?
- Mutant có thể tương đương trong miền hợp lệ không?
- Có test khác đã bảo vệ cùng hành vi ở lớp phù hợp không?

## 17. Tránh sửa test chỉ để đạt mutation score

Mutation score là một chỉ số về khả năng phát hiện các thay đổi do mutation tool tạo ra. Nó hữu ích để tìm điểm yếu, nhưng không phải mục tiêu độc lập của thiết kế test.

Không nên:

- Thêm assertion cho chi tiết triển khai không thuộc hợp đồng.
- Tạo test với dữ liệu không hợp lệ chỉ để làm mutant thất bại ở lớp khác.
- Loại mutant khó xử lý mà không có căn cứ.
- Đếm timeout hoặc compile error như mutant bị killed nếu công cụ không định nghĩa như vậy.
- Làm giảm độ ổn định của test để đạt score.
- Tăng số test trùng lặp mà không tăng bằng chứng.
- Thay đổi expected result theo đầu ra mutant thay vì theo yêu cầu.

Hãy xem mutation score cùng với yêu cầu được truy vết, chất lượng assertion, phạm vi dữ liệu, rủi ro và chi phí bảo trì.

### 17.1. Ưu tiên theo rủi ro

Không phải mutant nào cũng có mức quan trọng như nhau. Có thể ưu tiên:

- Mutant ảnh hưởng thanh toán, số dư hoặc giao dịch.
- Mutant bỏ kiểm tra quyền hoặc phạm vi dữ liệu.
- Mutant thay đổi trạng thái nghiệp vụ quan trọng.
- Mutant ảnh hưởng tính toàn vẹn hoặc mất dữ liệu.
- Mutant trong logic có lịch sử lỗi.
- Mutant tại giá trị biên hoặc điều kiện hiếm nhưng có tác động lớn.

Mutant ở mã hiển thị phụ hoặc nhánh không thuộc phạm vi có thể có mức ưu tiên khác. Tuy nhiên, việc bỏ qua phải được ghi nhận và có căn cứ.

## 18. Tổ chức kết quả và truy vết

Một bảng theo dõi mutant giúp nhóm biết mỗi mutant được xử lý ra sao và test nào bảo vệ hành vi tương ứng.

| Mutant ID | Vị trí / operator | Nguyên nhân sống sót | Hành động | Test liên quan | Trạng thái |
|---|---|---|---|---|---|
| M-001 | Điều kiện >= thành > | Thiếu dữ liệu đúng ngưỡng | Thêm test biên | TC-REG-03 | Killed |
| M-002 | 10% thành 20% | Assertion chỉ kiểm tra dương | Kiểm tra giá trị chính xác | TC-DISC-04 | Killed |
| M-003 | Bỏ kiểm tra vai trò | Không có user đã đăng nhập thiếu quyền | Thêm lớp dữ liệu quyền | TC-SEC-08 | Killed |
| M-004 | Đổi thứ tự tie-breaker | Hợp đồng chưa quy định thứ tự phụ | Làm rõ oracle | Chưa kết luận | Unresolved |
| M-005 | Thay biểu thức tương đương trong miền hợp lệ | Không tìm thấy khác biệt quan sát được | Review phạm vi tương đương | — | Equivalent candidate |

Các mã trong bảng chỉ minh họa. Dự án thực tế cần dùng ID mutant và test thật từ công cụ.

### 18.1. Truy vết hai chiều

Từ yêu cầu, nhóm cần tìm được:

- Điều kiện hoặc quy tắc.
- Test case xác minh.
- Mutant liên quan.
- Kết quả mutation.
- Bằng chứng và trạng thái xử lý.

Từ mutant, nhóm cần truy ngược được:

- Dòng mã hoặc operator.
- Hành vi bị ảnh hưởng.
- Yêu cầu hoặc rủi ro.
- Test được bổ sung hoặc sửa.
- Lý do giữ, loại hoặc chờ làm rõ.

Truy vết giúp tránh việc một mutant bị đánh dấu resolved mà không ai biết test nào bảo vệ hành vi sau này.

## 19. Mẫu ghi nhận cải tiến từ mutant

Có thể dùng mẫu sau trong ticket hoặc báo cáo mutation review:

| Trường | Nội dung |
|---|---|
| Mutant ID | Mã mutant từ công cụ |
| Mutation diff | Mã gốc và mã bị thay đổi |
| Requirement / Rule ID | Quy tắc liên quan |
| Risk | Tác động nếu lỗi lọt |
| Existing tests | Test hiện tại đã chạy |
| Reachability | Đoạn mã có được thực thi không |
| Distinguishing input | Dữ liệu làm mã gốc và mutant khác nhau |
| Observed output | Kết quả trên mã gốc và mutant |
| Missing assertion | Thuộc tính chưa được kiểm tra |
| Oracle source | Căn cứ expected result |
| Proposed change | Thêm dữ liệu, sửa assertion, setup hoặc phân loại |
| New / updated test ID | Test bảo vệ sau cải tiến |
| Validation | Kết quả trên baseline và mutant |
| Decision | Killed, equivalent, unresolved hoặc trạng thái công cụ |

Ví dụ ghi nhận ngắn:

**M-001 — Điều kiện số chỗ còn lại**

- **Mutation diff:** điều kiện available_slots lớn hơn 0 thành lớn hơn hoặc bằng 0.
- **Requirement:** REQ-REG-CAPACITY-01.
- **Reachability:** Có, test hiện tại đã gọi hàm.
- **Dữ liệu hiện tại:** 5 và -1; không phân biệt hai phiên bản.
- **Dữ liệu bổ sung:** 0.
- **Expected:** từ chối đăng ký.
- **Assertion:** không tạo bản ghi và không giảm số chỗ.
- **Kết quả:** test mới Pass trên mã gốc và Killed M-001.
- **Lý do:** kiểm tra đúng biên hết chỗ.

## 20. Rà soát chất lượng sau khi cải tiến

Sau khi thêm dữ liệu hoặc assertion, cần kiểm tra test mới không tạo vấn đề khác.

### 20.1. Test phải Pass trên mã gốc

Nếu test mới thất bại trên mã gốc, có thể:

- Expected result sai.
- Fixture không đúng.
- Môi trường hoặc dependency không ổn định.
- Quy tắc chưa được xác nhận.
- Test đang kiểm tra chi tiết ngoài hợp đồng.

Không chấp nhận một test chỉ vì nó giết được mutant. Test phải thể hiện hành vi đúng của mã gốc theo oracle đã xác nhận.

### 20.2. Test phải Killed mutant vì đúng lý do

Khi mutant bị killed, kiểm tra test thất bại ở assertion mục tiêu. Nếu test thất bại do timeout, lỗi setup hoặc một test không liên quan, cần phân tích riêng.

### 20.3. Test phải ổn định và có thể tái hiện

Chạy test mới:

- Riêng lẻ.
- Cùng nhóm test liên quan.
- Trong suite đầy đủ nếu phù hợp.
- Lặp lại khi có yếu tố ngẫu nhiên hoặc bất đồng bộ.

Nếu test flaky, cần sửa nguồn không ổn định trước khi dùng kết quả mutation làm bằng chứng.

### 20.4. Đánh giá chi phí bảo trì

Một test mới nên có mục tiêu rõ và dữ liệu đủ nhỏ. Tránh thêm nhiều test chỉ khác nhau ở giá trị không tạo ra hành vi khác. Nếu một test parameterized có thể diễn đạt rõ các giá trị biên và expected result riêng, có thể dùng cách đó để giảm lặp.

## 21. Checklist trước khi đóng mutant sống sót

- Đã đọc mutation diff và hiểu tác động chưa?
- Đã xác định yêu cầu hoặc rủi ro liên quan chưa?
- Đã kiểm tra đoạn mã có được thực thi chưa?
- Đã xác định dữ liệu nào phân biệt mã gốc và mutant chưa?
- Đã kiểm tra assertion có quan sát đúng thuộc tính chưa?
- Expected result có oracle rõ ràng chưa?
- Có xem xét trạng thái, quyền, fixture và dữ liệu phụ thuộc chưa?
- Mutant có thể tương đương trong miền hợp lệ không?
- Test mới Pass trên mã gốc không?
- Test mới Killed mutant vì assertion mục tiêu không?
- Test có chạy ổn định và tái hiện được không?
- Đã cập nhật liên kết mutant, test, yêu cầu và rủi ro chưa?
- Có ghi rõ mutant unresolved hoặc được loại cùng lý do không?

## 22. Những sai sót thường gặp

**Thêm test ngẫu nhiên để giết mutant:** Dữ liệu không có liên hệ với yêu cầu có thể tạo test khó hiểu. Hãy chọn input phân biệt dựa trên mutation diff và quy tắc.

**Sửa assertion trước khi kiểm tra reachability:** Nếu đoạn mã chưa được thực thi, assertion mới không giải quyết nguyên nhân. Hãy xác minh luồng và dữ liệu trước.

**Chỉ kiểm tra mã phản hồi:** Response thành công không chứng minh dữ liệu hoặc tác động đúng. Hãy kiểm tra thuộc tính nghiệp vụ liên quan.

**Dùng assertion quá chung:** Kiểm tra giá trị dương hoặc response không null có thể để nhiều mutant sống sót. Hãy xác minh kết quả cụ thể theo oracle.

**Cố giết mutant tương đương:** Assertion áp đặt hành vi không được cam kết sẽ làm test sai. Hãy xác minh miền và ghi căn cứ tương đương.

**Coi timeout là killed:** Timeout có thể do môi trường hoặc giới hạn chạy. Hãy phân loại theo kết quả và quy tắc công cụ.

**Đồng nhất mutant sống sót với lỗi sản phẩm:** Mutant là thay đổi giả lập. Nó cho biết test chưa phát hiện thay đổi đó, nhưng cần phân tích tính hợp lệ và mức ảnh hưởng.

**Đồng nhất killed với chất lượng cao:** Test có thể thất bại vì lý do không liên quan. Hãy xác minh assertion nào đã phát hiện thay đổi.

**Bỏ qua baseline:** Test mới có thể thất bại trên mã gốc. Hãy xác nhận baseline Pass trước khi đánh giá mutant.

**Không ghi lý do loại mutant:** Mutant bị loại khỏi score mà không có bằng chứng sẽ làm kết quả khó tin cậy. Hãy ghi trạng thái và căn cứ.

**Tăng mutation score bằng cách khóa triển khai:** Assertion nội bộ có thể khiến refactor hợp lệ làm test thất bại. Hãy kiểm tra hợp đồng và hành vi công khai.

**Không giữ test hồi quy:** Sau khi mutant được phát hiện, test mới cần ở lại suite để bảo vệ hành vi khỏi lỗi tái xuất hiện.

## Kết luận

Mutant sống sót là một đầu mối giúp tìm khoảng trống trong dữ liệu, tiền điều kiện, khả năng quan sát và assertion. Người thiết kế cần đọc mutation diff, xác định đoạn mã có được thực thi không, tìm đầu vào phân biệt mã gốc với mutant và kiểm tra assertion có xác minh đúng thuộc tính theo oracle hay không. Nếu hành vi chưa được quy định hoặc mutant tương đương, cần làm rõ và ghi căn cứ thay vì ép test phải thất bại. Khi test mới Pass trên mã gốc, phát hiện mutant vì đúng lý do, chạy ổn định và được liên kết với yêu cầu, nhóm có thể dùng mutation testing để cải thiện chất lượng test một cách có ý nghĩa thay vì chỉ theo đuổi một điểm số.
