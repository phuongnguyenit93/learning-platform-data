# Giới hạn của mutation testing so với chứng minh tính đúng

Một bộ test có thể chạy thành công qua hàng nghìn lần mà vẫn bỏ sót lỗi. Kết quả “tất cả test đều pass” chỉ cho biết chương trình đã cho kết quả được mong đợi với những lần chạy và dữ liệu mà bộ test thực sự kiểm tra. Nó chưa cho biết test có đủ nhạy để phát hiện những thay đổi sai trong logic hay chưa.

**Mutation testing (kiểm thử đột biến)** đánh giá chất lượng của bộ test bằng cách tạo các phiên bản chương trình đã bị thay đổi có chủ đích, gọi là *mutant*, rồi chạy test trên từng phiên bản. Nếu test phát hiện sự thay đổi sai và thất bại, mutant được xem là đã bị tiêu diệt (*killed*). Nếu test vẫn pass, mutant còn sống (*survived*) và có thể chỉ ra khoảng trống trong dữ liệu, đường thực thi hoặc expected result.

Mutation testing là một cách đánh giá độ nhạy của test suite theo một tập mô hình lỗi nhất định. Nó không chứng minh chương trình đúng với mọi đầu vào, không chứng minh đặc tả đầy đủ và cũng không thay thế chứng minh hình thức. Để hiểu đúng giới hạn này, cần phân biệt điều mutation testing đo được với điều một chứng minh tính đúng có thể khẳng định, đồng thời xem xét chất lượng mutant, oracle và phạm vi đặc tả.

## 1. Mutation testing là gì?

Mutation testing bắt đầu từ mã nguồn hoặc biểu diễn chương trình, áp dụng các phép biến đổi nhỏ để tạo phiên bản có khả năng chứa lỗi. Mỗi phiên bản được chạy qua cùng bộ test. Kết quả cho biết test suite có phát hiện được thay đổi đó hay không.

Ví dụ hàm kiểm tra quyền:

~~~python
def can_approve(user):
    return user.role == "manager"
~~~

Một mutant có thể đổi điều kiện:

~~~python
def can_approve(user):
    return user.role != "manager"
~~~

Nếu test có cả người quản lý và người không phải quản lý, mutant thường bị phát hiện vì ít nhất một kết quả khác expected result. Nếu test chỉ kiểm tra người quản lý và không xác minh người khác bị từ chối, khả năng một mutant khác vẫn sống có thể cao hơn.

Mutation testing đặt câu hỏi: **nếu một thay đổi nhỏ nhưng có khả năng tạo lỗi xuất hiện trong chương trình, bộ test hiện tại có nhận ra không?**

### 1.1. Các khái niệm cơ bản

| Thuật ngữ | Ý nghĩa |
|---|---|
| Original program | Chương trình gốc trước khi đột biến |
| Mutant | Phiên bản chương trình được tạo bằng một phép biến đổi |
| Mutation operator | Quy tắc tạo thay đổi, ví dụ đổi toán tử hoặc điều kiện |
| Mutation run | Lần chạy test suite trên một mutant |
| Killed mutant | Test suite phát hiện khác biệt và có ít nhất một test thất bại |
| Survived mutant | Test suite hoàn tất nhưng không phát hiện khác biệt |
| Equivalent mutant | Mutant không làm thay đổi hành vi quan sát được trong miền và điều kiện đang xét |
| Invalid mutant | Mutant không hợp lệ, chẳng hạn không biên dịch hoặc không thể chạy |
| Mutation score | Tỷ lệ mutant bị tiêu diệt trong tập mutant được tính theo quy ước |

Một mutant không nhất thiết là lỗi thực tế đã từng xảy ra. Nó là mô hình giả định của một kiểu sai sót để đánh giá khả năng phát hiện của test.

## 2. Mutation operator tạo ra những thay đổi nào?

Mutation operator là quy tắc biến đổi mã. Bộ operator phụ thuộc ngôn ngữ, framework và công cụ.

Các nhóm phổ biến:

| Nhóm | Thay đổi minh họa | Lỗi có thể mô phỏng |
|---|---|---|
| Toán tử số học | Cộng thành trừ, nhân thành chia | Tính toán sai |
| Toán tử so sánh | Lớn hơn thành lớn hơn hoặc bằng; bằng thành khác | Sai ranh giới hoặc điều kiện |
| Logic Boolean | AND thành OR, đảo true/false | Sai kết hợp điều kiện |
| Điều kiện | Bỏ điều kiện hoặc đổi nhánh | Cho phép hoặc từ chối sai |
| Giá trị trả về | Trả true thay vì false, đổi hằng số | Kết quả sai |
| Giá trị biên | n nhỏ hơn limit thành n nhỏ hơn hoặc bằng limit | Off-by-one |
| Collection | Bỏ phần tử, đổi chỉ số hoặc giới hạn vòng lặp | Thiếu hoặc thừa dữ liệu |
| Exception | Bỏ xử lý lỗi hoặc đổi loại exception | Xử lý lỗi sai |
| State update | Bỏ phép cập nhật hoặc đổi trạng thái đích | Trạng thái không được bảo toàn |
| Call | Bỏ lời gọi hoặc đổi tham số | Thiếu tác động phụ |

Ví dụ kiểm tra số lượng:

~~~python
def is_valid_quantity(quantity):
    return 1 <= quantity <= 8
~~~

Một mutant có thể đổi điều kiện thành:

~~~python
def is_valid_quantity(quantity):
    return 1 <= quantity < 8
~~~

Mutant này từ chối số lượng 8 dù giá trị 8 được phép. Test chỉ dùng số lượng 3 sẽ không phân biệt chương trình gốc với mutant. Test tại biên trên sẽ phát hiện khác biệt.

### 2.1. Mutant phải có ý nghĩa đối với miền đang kiểm tra

Không phải mọi thay đổi cú pháp đều tạo ra một lỗi có ý nghĩa. Một operator có thể tạo mutant không biên dịch, không thể đạt tới hoặc không thay đổi kết quả trong miền hợp lệ.

Ví dụ nếu biến luôn được xác nhận dương trước khi chia, một thay đổi ở nhánh xử lý số âm có thể không ảnh hưởng hành vi của chức năng theo contract. Mutant cần được đánh giá trong bối cảnh đặc tả và miền đầu vào, không chỉ dựa vào việc mã nguồn trông khác đi.

## 3. Mutation testing đo chất lượng test suite như thế nào?

Khi chạy mutation testing, chương trình gốc được kiểm tra trước để bảo đảm bộ test đang pass. Sau đó công cụ tạo các mutant và chạy lại các test liên quan.

Quy trình khái quát:

1. Chọn phạm vi mã và bộ test.
2. Chạy test trên chương trình gốc.
3. Sinh mutant theo các operator được cấu hình.
4. Chạy test trên từng mutant hoặc nhóm mutant.
5. Ghi nhận mutant bị kill, survived, invalid hoặc chưa kết luận.
6. Phân tích mutant còn sống và mutant tương đương.
7. Bổ sung hoặc điều chỉnh test khi phát hiện khoảng trống có ý nghĩa.
8. Chạy lại để xác nhận thay đổi và cập nhật báo cáo.

Mutation testing thường hữu ích ở cấp unit và component vì số mutant lớn có thể làm chi phí tăng nhanh. Có thể áp dụng ở cấp tích hợp cho các quy tắc quan trọng nếu công cụ và thời gian cho phép.

## 4. Mutation score và cách diễn giải

Một cách tính phổ biến:

\[
\text{Mutation score} =
\frac{\text{Số mutant bị kill}}
{\text{Tổng mutant có thể đánh giá}}
\times 100\%
\]

Trong đó, mẫu số thường loại mutant invalid và equivalent đã được xác định. Một số công cụ hoặc tổ chức dùng quy ước khác, vì vậy báo cáo phải nêu rõ cách tính.

Ví dụ:

| Trạng thái | Số lượng |
|---|---:|
| Mutant được sinh | 120 |
| Killed | 84 |
| Survived | 20 |
| Equivalent đã xác nhận | 10 |
| Invalid / không chạy được | 6 |
| Tổng mutant có thể đánh giá | 104 |

Theo quy ước trên:

\[
\text{Mutation score} = \frac{84}{84+20}\times 100\% \approx 80.8\%
\]

Con số này không có nghĩa chương trình đúng 80,8%. Nó có nghĩa 84 trong 104 mutant được tính đã bị bộ test phát hiện theo cấu hình và quy ước của lần chạy đó.

### 4.1. Không có ngưỡng điểm phù hợp cho mọi dự án

Một mutation score 80% không tự động tốt hay xấu. Cần xem:

- Operator nào được bật.
- Mã nào nằm trong phạm vi.
- Mutant nào bị loại và vì sao.
- Test nào được chạy.
- Có bao nhiêu mutant tương đương chưa phân loại.
- Các mutant sống có nằm trong logic rủi ro cao không.
- Chi phí và độ ổn định của lần chạy.

Không nên so sánh score giữa hai dự án hoặc hai công cụ nếu operator, phạm vi mã, cách loại mutant và bộ test khác nhau. Nếu đặt ngưỡng trong CI, cần xác định ngưỡng theo baseline, vùng mã và rủi ro; ngưỡng chỉ là tín hiệu quản lý chất lượng, không phải chứng chỉ tính đúng.

### 4.2. Score cao vẫn có thể che giấu khoảng trống

Một bộ test có thể kill nhiều mutant đơn giản nhưng bỏ sót một mutant liên quan đến phân quyền, giao dịch hoặc dữ liệu tài chính. Vì vậy, số điểm tổng hợp cần đi kèm phân tích theo:

- Module hoặc vùng mã.
- Loại operator.
- Requirement hoặc business rule.
- Mức rủi ro.
- Mutant sống và lý do sống.

Ưu tiên chất lượng kiểm tra ở logic có hậu quả cao hơn việc chỉ tối đa hóa một tỷ lệ tổng.

## 5. Killed, survived, equivalent và invalid khác nhau thế nào?

Phân loại đúng kết quả rất quan trọng. Nếu gộp tất cả mutant không bị kill thành một nhóm, báo cáo sẽ gây hiểu nhầm.

### 5.1. Killed mutant

Mutant bị kill khi test suite phát hiện khác biệt và có test thất bại. Thất bại cần xuất phát từ assertion hoặc tiêu chí kiểm tra có ý nghĩa.

Một test fail vì timeout hạ tầng, lỗi khởi động database hoặc thiếu dependency không nhất thiết chứng minh mutant đã bị phát hiện. Công cụ cần phân biệt test failure do hành vi mutant với lỗi môi trường.

### 5.2. Survived mutant

Mutant sống khi các test được chạy vẫn pass dù mã đã bị thay đổi. Đây là tín hiệu để điều tra, nhưng không tự động chứng minh test thiếu assertion.

Nguyên nhân có thể:

- Không test nào đi qua đoạn mã bị thay đổi.
- Đã thực thi nhưng điều kiện đầu vào không làm khác kết quả.
- Khác biệt nội bộ không truyền đến output hoặc trạng thái quan sát được.
- Khác biệt đã truyền ra ngoài nhưng oracle không kiểm tra.
- Mutant tương đương với chương trình gốc trong miền đang xét.
- Mutant hoặc test harness không được chạy đúng.

### 5.3. Equivalent mutant

Equivalent mutant là phiên bản mã có thay đổi cú pháp nhưng không làm thay đổi hành vi quan sát được trong miền và giả định đã xác định.

Ví dụ:

~~~python
def is_positive(value):
    return value > 0

# Mutant
def is_positive(value):
    return value >= 0
~~~

Nếu hợp đồng đầu vào bảo đảm value luôn lớn hơn 0 trước khi gọi hàm, hai phiên bản cho cùng kết quả trong miền được phép. Chúng khác nhau tại value = 0, nhưng giá trị đó nằm ngoài tiền điều kiện. Vì vậy mutant có thể tương đương trong miền hợp lệ đã xác định, dù không tương đương trên toàn bộ số nguyên. Kết luận tương đương phải dựa trên contract và toàn bộ phạm vi liên quan, không chỉ một vài test.

Xác định equivalent mutant thường khó và có thể cần phân tích thủ công. Không nên đánh dấu mutant là equivalent chỉ vì chưa tìm được test để kill.

### 5.4. Invalid mutant

Mutant invalid có thể:

- Không biên dịch.
- Không vượt qua kiểm tra kiểu.
- Làm target không thể khởi động.
- Không thể được công cụ áp dụng đúng.

Invalid mutant không cung cấp bằng chứng rằng test suite có hoặc không có khả năng phát hiện lỗi. Cần báo cáo riêng và không âm thầm tính nó như killed.

### 5.5. Inconclusive hoặc lỗi hạ tầng

Một số lần chạy không thể phân loại vì:

- Worker bị dừng do tài nguyên.
- Dependency không sẵn sàng.
- Test timeout không ổn định.
- Công cụ mutation gặp lỗi.
- Test suite không hoàn tất.

Những trường hợp này cần được chạy lại hoặc điều tra. Không tính chúng thành killed chỉ vì pipeline có màu đỏ.

## 6. Chuỗi điều kiện để một mutant bị kill

Để một test phát hiện mutant, thường phải có một chuỗi điều kiện:

1. **Reach:** test phải đi đến đoạn mã bị thay đổi.
2. **Execute:** phép biến đổi phải được thực thi với dữ liệu cụ thể.
3. **Propagate:** khác biệt phải ảnh hưởng đến trạng thái hoặc kết quả có thể quan sát.
4. **Reveal:** oracle phải kiểm tra và phát hiện khác biệt đó.

Nếu thiếu bất kỳ bước nào, mutant có thể sống.

### 6.1. Reach: test có đến được đoạn mã không?

Ví dụ một nhánh chỉ chạy khi tài khoản có trạng thái Suspended. Nếu bộ test chỉ tạo tài khoản Active, mutant trong nhánh Suspended không được tiếp cận.

Hành động phù hợp là bổ sung test với trạng thái ban đầu và điều kiện để đi vào nhánh đó.

### 6.2. Execute: đầu vào có kích hoạt khác biệt không?

Với điều kiện:

~~~python
if quantity < 8:
    allow()
~~~

Mutant đổi dấu nhỏ hơn thành nhỏ hơn hoặc bằng. Test quantity = 3 thực thi điều kiện nhưng cả hai phiên bản đều cho phép. Đầu vào 8 mới làm kết quả khác nhau.

Đây là lý do cần kết hợp phân lớp tương đương với phân tích giá trị biên.

### 6.3. Propagate: khác biệt có truyền đến kết quả không?

Một mutant có thể làm một biến nội bộ khác đi nhưng giá trị đó bị ghi đè trước khi được dùng. Hoặc nhánh khác khiến kết quả cuối giống nhau.

Ví dụ:

~~~python
fee = 20
if special_customer:
    fee = 30
fee = 0
return fee
~~~

Thay đổi giá trị ở nhánh đầu có thể không ảnh hưởng output vì bị gán lại sau đó. Mutant có thể sống dù test đã đi qua đoạn mã.

### 6.4. Reveal: oracle có nhận ra khác biệt không?

Giả sử API trả danh sách đơn hàng đúng số lượng nhưng thứ tự bị đảo. Nếu yêu cầu chỉ quy định tập kết quả và thứ tự không có ý nghĩa, test không cần fail. Nếu contract yêu cầu sắp xếp theo thời gian, oracle phải kiểm tra thứ tự.

Test không nên thêm assertion tùy tiện chỉ để kill mutant. Assertion phải bắt nguồn từ yêu cầu, hợp đồng hoặc invariant được xác nhận.

## 7. Ví dụ: mutation testing phát hiện test thiếu kiểm tra biên

Giả sử quy tắc cho phép số lượng từ 1 đến 8:

~~~python
def is_valid_quantity(quantity):
    return 1 <= quantity <= 8
~~~

Bộ test hiện tại:

~~~python
def test_valid_quantity():
    assert is_valid_quantity(3) is True

def test_zero_quantity_is_invalid():
    assert is_valid_quantity(0) is False
~~~

Một mutation operator thay điều kiện trên thành điều kiện chỉ chấp nhận giá trị nhỏ hơn 8:

~~~python
def is_valid_quantity(quantity):
    return 1 <= quantity < 8
~~~

Hai test hiện tại vẫn pass. Mutant sống vì chưa có test tại biên trên.

Bổ sung:

~~~python
def test_maximum_quantity_is_valid():
    assert is_valid_quantity(8) is True
~~~

Test mới sẽ fail trên mutant và pass trên chương trình gốc. Nó bổ sung bằng chứng cho quy tắc giới hạn trên.

Ví dụ này cho thấy mutation testing có thể phát hiện một khoảng trống cụ thể trong test. Nó không chứng minh mọi giá trị từ 1 đến 8 đều được xử lý đúng; vẫn cần xem xét các kiểu dữ liệu, overflow, validation tại API và những quy tắc khác.

## 8. Ví dụ: mutant sống vì oracle quá yếu

Giả sử hàm tính tổng hóa đơn:

~~~python
def total(price, quantity):
    return price * quantity
~~~

Một mutant đổi phép nhân thành phép cộng:

~~~python
def total(price, quantity):
    return price + quantity
~~~

Test yếu:

~~~python
def test_total_is_not_negative():
    assert total(100, 2) >= 0
~~~

Cả chương trình gốc và mutant đều cho kết quả không âm. Test pass nhưng không xác minh quy tắc tính tổng.

Test có oracle cụ thể:

~~~python
def test_total_is_price_times_quantity():
    assert total(100, 2) == 200
~~~

Test mới phát hiện mutant. Trong dự án thực tế, expected result nên được xác nhận từ quy tắc giá, đơn vị tiền và cách làm tròn.

## 9. Mutation testing không chứng minh chương trình đúng

Đây là giới hạn cốt lõi cần hiểu. Mutation testing đánh giá khả năng của test suite phát hiện một tập thay đổi nhân tạo. Chứng minh tính đúng yêu cầu lập luận rằng chương trình thỏa đặc tả trong một mô hình và phạm vi được xác định.

Hai câu hỏi khác nhau:

- Mutation testing: “Bộ test có phát hiện các thay đổi được tạo bởi những mutation operator này không?”
- Chứng minh tính đúng: “Với mọi trạng thái và đầu vào thuộc tiền điều kiện đã nêu, chương trình có thỏa hậu điều kiện và bất biến của đặc tả không?”

Mutation testing không thể biến kết quả test pass thành một chứng minh tổng quát.

### 9.1. Mutant chỉ đại diện cho một tập lỗi giả định

Mutation operator tạo các thay đổi nhỏ đã biết. Lỗi thực tế có thể nằm ngoài tập đó:

- Một yêu cầu nghiệp vụ bị hiểu sai.
- Một thuật toán sai nhưng không tương ứng với operator hiện có.
- Một lỗi chỉ xuất hiện khi nhiều thành phần tương tác.
- Một race condition phụ thuộc lịch thực thi.
- Một cấu hình production khác môi trường test.
- Một sai lệch dữ liệu hoặc giả định ngoài phạm vi mã được đột biến.

Kill toàn bộ mutant được sinh không đồng nghĩa đã bao phủ mọi lỗi có thể xảy ra.

### 9.2. Mutation score không phải xác suất chương trình đúng

Không thể diễn giải mutation score 95% thành “chương trình có 95% khả năng đúng”. Tỷ lệ này phụ thuộc tập mutant, operator, mã được chọn, cách tính equivalent mutant và bộ test.

Một chương trình có thể có mutation score cao nhưng vẫn sai vì đặc tả sai hoặc có lỗi mà operator không mô phỏng. Ngược lại, score thấp có thể do nhiều mutant tương đương hoặc test ở vùng ít rủi ro chưa được ưu tiên.

### 9.3. Mutation testing không xác minh đặc tả đúng

Nếu requirement nói “khách hàng VIP được giảm 10%” nhưng chính sách thực tế là 5%, test có thể kiểm tra rất tốt con số 10% và kill nhiều mutant. Bộ test vẫn bảo vệ một quy tắc sai.

Chất lượng test và tính đúng của đặc tả là hai vấn đề liên quan nhưng khác nhau. Cần review requirement, xác nhận với chủ sở hữu nghiệp vụ và kiểm tra tính nhất quán của các quy tắc.

### 9.4. Mutation testing không chứng minh mọi đường đi đã được kiểm tra

Một mutant có thể sống do không có test đi tới đoạn mã. Ngược lại, một mutant bị kill không chứng minh toàn bộ đường đi liên quan đã được bao phủ.

Coverage, phân tích luồng điều khiển, phân tích luồng dữ liệu và review test vẫn có vai trò riêng. Mutation testing bổ sung một góc nhìn về độ nhạy của oracle.

## 10. Chứng minh tính đúng bằng phương pháp hình thức

Chứng minh hình thức (formal verification) sử dụng logic, mô hình toán học và phương pháp kiểm chứng để lập luận rằng chương trình thỏa một đặc tả đã định nghĩa.

Một cách mô tả phổ biến là Hoare triple:

\[
\{P\}\ C\ \{Q\}
\]

Trong đó:

- \(P\) là tiền điều kiện (precondition).
- \(C\) là chương trình hoặc thao tác.
- \(Q\) là hậu điều kiện (postcondition).

Ý nghĩa: nếu tiền điều kiện \(P\) đúng và chương trình \(C\) kết thúc theo giả định của phép chứng minh, thì hậu điều kiện \(Q\) phải đúng.

Ví dụ hàm tăng số dư:

~~~text
Precondition: balance >= 0 and amount >= 0
Operation: balance_after = balance + amount
Postcondition: balance_after >= balance
~~~

Một chứng minh có thể lập luận tính chất này đúng với mọi số thuộc miền đã mô hình hóa, thay vì thử một số giá trị được sinh.

### 10.1. Các cách tiếp cận hình thức

| Phương pháp | Mục tiêu |
|---|---|
| Hoare logic | Lập luận tiền điều kiện, chương trình và hậu điều kiện |
| Model checking | Kiểm tra mô hình trạng thái hữu hạn có vi phạm property không |
| Theorem proving | Dùng logic và trợ giúp của công cụ để chứng minh định lý |
| SMT solving | Kiểm tra tính thỏa được của ràng buộc logic và số học |
| Type systems nâng cao | Loại bỏ một số lớp trạng thái hoặc giá trị không hợp lệ ngay khi biên dịch |
| Refinement / design by contract | Ràng buộc implementation với đặc tả và điều kiện |

Các phương pháp có giả định và giới hạn riêng. Model checking có thể gặp bùng nổ trạng thái; theorem proving có thể đòi hỏi đặc tả và proof obligation chi tiết; type system không tự chứng minh mọi yêu cầu nghiệp vụ.

### 10.2. Chứng minh cũng phụ thuộc đặc tả

Một chứng minh đúng về mặt logic vẫn có thể không đáp ứng nhu cầu thực tế nếu đặc tả không đầy đủ hoặc mô hình hóa sai. Ví dụ chứng minh hàm tính phí tuân theo công thức đã viết không chứng minh công thức đó là chính sách kinh doanh đúng.

Vì vậy, formal verification tăng độ tin cậy của lập luận trong phạm vi mô hình, nhưng không loại bỏ nhu cầu xác nhận yêu cầu, kiểm thử tích hợp và đánh giá môi trường thực thi.

## 11. So sánh mutation testing, testing thông thường và formal verification

| Tiêu chí | Example / automated testing | Mutation testing | Formal verification |
|---|---|---|---|
| Đối tượng đánh giá | Hành vi chương trình trên các test input | Khả năng test suite phát hiện mutant | Mệnh đề đúng của chương trình theo mô hình |
| Bằng chứng | Test result cho các lần chạy | Mutant killed/survived theo operator | Proof, counterexample hoặc kết quả model checking |
| Phạm vi đầu vào | Tập test đã chọn | Tập mutant chạy qua tập test đã chọn | Theo miền và giả định trong đặc tả/mô hình |
| Oracle | Expected result, assertion, invariant | Vẫn dùng oracle của test suite | Logic và proof obligation |
| Lỗi có thể tìm | Sai kết quả trên input đã chọn | Khoảng trống về reach, execute, propagate hoặc reveal | Vi phạm mệnh đề trong mô hình |
| Giới hạn | Có thể bỏ sót input chưa thử | Không đại diện mọi lỗi; phụ thuộc operator và mutant | Phụ thuộc tính đúng, đầy đủ của mô hình và giả định |
| Chi phí | Thấp đến cao tùy test | Có thể cao vì chạy test nhiều lần | Có thể cao về mô hình hóa và chứng minh |
| Kết luận hợp lệ | Các lần chạy đã kiểm tra pass/fail | Độ nhạy test với tập mutant được xét | Mệnh đề đã được chứng minh trong phạm vi đã nêu |

Không có một kỹ thuật duy nhất thay thế các kỹ thuật còn lại. Có thể dùng kiểm thử thông thường để xác minh hành vi, mutation testing để đánh giá test suite có nhạy không, và formal methods cho các quy tắc quan trọng cần lập luận mạnh hơn.

## 12. Mutant sống: cách điều tra trước khi thêm test

Mutant sống là điểm bắt đầu cho phân tích, không phải chỉ thị tự động viết thêm assertion.

Một quy trình điều tra:

1. Xem dòng hoặc biểu thức đã bị đột biến.
2. Đọc requirement và business rule liên quan.
3. Xác định test nào có thể đi đến đoạn mã.
4. Kiểm tra điều kiện đầu vào cần để mutant tạo khác biệt.
5. Xem khác biệt có truyền đến output hoặc trạng thái không.
6. Kiểm tra oracle hiện tại có xác minh hành vi đó không.
7. Xác định mutant tương đương, invalid hay có thể bị kill bằng test hợp lệ.
8. Nếu có khoảng trống thật, bổ sung test ở cấp phù hợp.
9. Chạy lại test trên chương trình gốc và mutant để xác nhận.

### 12.1. Khi nào cần thêm test?

Thêm test khi:

- Có requirement chưa được kiểm tra.
- Một lớp tương đương hoặc biên quan trọng chưa có đại diện.
- Một nhánh có rủi ro chưa được thực thi.
- Expected result chưa được assert.
- Side effect hoặc trạng thái sau thao tác chưa được kiểm tra.

Không thêm test chỉ để đạt score nếu không có căn cứ rằng hành vi cần kiểm tra thuộc contract.

### 12.2. Khi nào không cần thêm test?

- Mutant tương đương trong miền được bảo đảm.
- Khác biệt chỉ nằm ở hành vi ngoài contract và không ảnh hưởng an toàn hoặc robustness đã cam kết.
- Mutant invalid hoặc lỗi tạo mutant.
- Test cần thêm sẽ lặp assertion hiện có mà không tạo bằng chứng mới.
- Việc kiểm tra thuộc một lớp khác đã được bao phủ bằng phương pháp phù hợp hơn và rủi ro được chấp nhận có ghi nhận.

Quyết định loại mutant cần có lý do và người review nếu ảnh hưởng đến chỉ số báo cáo.

## 13. Equivalent mutant và vấn đề tương đương

Equivalent mutant là một trong những giới hạn khó nhất của mutation testing. Xác định hai chương trình có cùng hành vi trên mọi đầu vào thuộc miền có thể tương đương với một bài toán khó về mặt tính toán trong trường hợp tổng quát.

### 13.1. Vì sao khó xác định?

- Miền đầu vào có thể rất lớn hoặc vô hạn.
- Hành vi phụ thuộc trạng thái và lịch thực thi.
- Một thay đổi có thể ảnh hưởng đến side effect không dễ quan sát.
- Contract có thể chỉ mô tả một phần hành vi.
- Tính tương đương có thể đúng dưới một tiền điều kiện nhưng sai ngoài tiền điều kiện đó.

### 13.2. Cách xử lý thực tế

- Ghi rõ tiền điều kiện và miền dữ liệu dùng để lập luận tương đương.
- Dùng phân tích tĩnh hoặc review mã để hỗ trợ.
- Tìm test có khả năng phân biệt nếu chưa chắc tương đương.
- Không loại mutant chỉ vì khó kill.
- Lưu lý do loại và người xác nhận.
- Theo dõi số mutant tương đương chưa được giải quyết.

Nếu chưa đủ bằng chứng, giữ trạng thái unresolved hoặc inconclusive thay vì gán equivalent.

## 14. Mutation testing có thể khuyến khích test sai như thế nào?

Nếu chỉ tối ưu mutation score, nhóm có thể tạo assertion nhằm kill mutant mà không phản ánh yêu cầu.

Ví dụ:

- Assert thứ tự của một danh sách dù contract không quy định thứ tự.
- Assert một thông báo nội bộ không ổn định.
- Assert implementation detail chỉ để bắt một mutation operator.
- Tạo test cho dữ liệu không thể xuất hiện qua ranh giới được hỗ trợ.
- Thêm nhiều assertion trùng lặp làm suite khó bảo trì.

Đây là hiện tượng tối ưu chỉ số thay vì cải thiện khả năng phát hiện lỗi có ý nghĩa.

### 14.1. Dùng requirement làm chuẩn cho assertion

Trước khi thêm assertion để kill mutant, hãy hỏi:

- Hành vi này có được yêu cầu hoặc cam kết không?
- Có người dùng, hệ thống tích hợp hoặc dữ liệu nào phụ thuộc không?
- Khác biệt có tạo hậu quả quan sát được không?
- Có thể viết test ở ranh giới ổn định hơn không?
- Assertion có còn đúng sau refactor không?

Nếu không có căn cứ, ghi nhận mutant và lý do thay vì ép test phải kill.

## 15. Giới hạn về phạm vi và chi phí

Mutation testing có thể rất tốn thời gian vì mỗi mutant cần được biên dịch hoặc chạy qua một phần test suite. Một thay đổi nhỏ có thể tạo hàng trăm hoặc hàng nghìn mutant.

Các yếu tố ảnh hưởng:

- Số dòng mã và số operator được bật.
- Số mutant sinh ra.
- Thời gian chạy test suite.
- Khả năng chạy song song.
- Dependency và thời gian khởi tạo môi trường.
- Mutant equivalent hoặc invalid cần triage.
- Test flaky hoặc không độc lập.

### 15.1. Chọn phạm vi có mục tiêu

Có thể bắt đầu với:

- Module mới hoặc vừa thay đổi.
- Logic có rủi ro cao.
- Hàm tính toán, validation hoặc phân quyền.
- Vùng mã có lịch sử defect.
- Test suite cần đánh giá trước mốc phát hành.

Không nhất thiết đột biến toàn bộ repository trong mỗi pull request. Có thể chạy phạm vi thay đổi trong CI nhanh và chạy phạm vi rộng theo lịch.

### 15.2. Dùng test selection cẩn thận

Một số công cụ chỉ chạy những test có khả năng liên quan đến vị trí mutant dựa trên coverage. Điều này giúp giảm thời gian, nhưng cần bảo đảm dữ liệu coverage và mapping test-code chính xác.

Nếu test bị bỏ khỏi lần chạy mutation do cấu hình sai, kết quả survived hoặc killed có thể không đáng tin. Báo cáo nên nêu test selection và các giới hạn của nó.

### 15.3. Kiểm soát flaky test

Test không ổn định có thể làm mutant bị kill giả do lỗi môi trường, hoặc khiến kết quả không nhất quán giữa các lần chạy.

Trước khi dùng mutation score:

- Chạy test suite gốc nhiều lần khi cần.
- Xác định test flaky và nguyên nhân.
- Kiểm soát dữ liệu, thời gian và thứ tự.
- Tách lỗi môi trường khỏi lỗi do mutant.
- Không tính một lần timeout hạ tầng là bằng chứng kill.

## 16. Kết hợp mutation testing với các kỹ thuật thiết kế test

Mutation testing hữu ích nhất khi được dùng sau khi đã xây dựng bộ test có căn cứ.

### 16.1. Với phân lớp tương đương

Mutant có thể cho thấy một lớp tương đương chưa được đại diện. Ví dụ hàm xử lý vai trò chỉ được test với Admin và User nhưng chưa test Guest.

Hãy xác định Guest là lớp hợp lệ hay không hợp lệ theo contract rồi bổ sung test phù hợp.

### 16.2. Với giá trị biên

Mutation đổi dấu nhỏ hơn thành nhỏ hơn hoặc bằng, hoặc lớn hơn thành lớn hơn hoặc bằng, thường gợi ý thiếu test ngay tại ranh giới. Dùng BVA để chọn giá trị ngay dưới, tại và ngay trên biên.

### 16.3. Với bảng quyết định

Mutant đảo điều kiện có thể chỉ ra tổ hợp điều kiện chưa được kiểm tra. Dùng decision table để xác định các tổ hợp và expected action trước khi thêm test.

### 16.4. Với state transition

Mutant bỏ hoặc đổi trạng thái đích có thể cho thấy thiếu test cho một chuyển trạng thái hoặc sự kiện. Dùng state model để kiểm tra cả trạng thái ban đầu, sự kiện, trạng thái kế tiếp và side effect.

### 16.5. Với kiểm thử dựa trên rủi ro

Không phải mutant nào cũng có mức quan trọng như nhau. Ưu tiên điều tra mutant sống ở:

- Phân quyền và ranh giới tenant.
- Tính tiền, thuế, chiết khấu và số dư.
- Tồn kho, đặt chỗ và giao dịch đồng thời.
- Idempotency và xử lý message lặp.
- Xóa, lưu và phục hồi dữ liệu.
- Các nhánh vừa thay đổi hoặc từng gây sự cố.

Mutation score tổng thể cần được xem cùng risk coverage để tránh bỏ sót logic quan trọng.

## 17. Ví dụ đầy đủ: đánh giá test cho quy tắc miễn phí giao hàng

Giả sử quy tắc đã được xác nhận:

- Đơn nội thành có phí 20.000 VND.
- Đơn ngoại thành có phí 35.000 VND.
- Đơn nội thành có subtotal từ 1.000.000 VND trở lên được miễn phí.
- Đơn ngoại thành không thuộc chính sách miễn phí này.

Hàm tham chiếu:

~~~python
def shipping_fee(zone, subtotal):
    if zone == "urban" and subtotal >= 1_000_000:
        return 0
    if zone == "urban":
        return 20_000
    if zone == "suburban":
        return 35_000
    raise ValueError("unsupported zone")
~~~

### 17.1. Bộ test theo ví dụ

| Test ID | Zone | Subtotal | Expected fee |
|---|---|---:|---:|
| TC-SHIP-001 | urban | 500.000 | 20.000 |
| TC-SHIP-002 | urban | 1.000.000 | 0 |
| TC-SHIP-003 | suburban | 1.000.000 | 35.000 |

### 17.2. Mutant đổi biên

Mutant:

~~~python
if zone == "urban" and subtotal > 1_000_000:
    return 0
~~~

Nếu test không có subtotal đúng 1.000.000, mutant có thể sống. TC-SHIP-002 sẽ kill mutant.

### 17.3. Mutant bỏ điều kiện vùng

Mutant:

~~~python
if subtotal >= 1_000_000:
    return 0
~~~

Nếu test không có đơn ngoại thành đạt ngưỡng, mutant có thể sống. TC-SHIP-003 sẽ kill mutant.

### 17.4. Bài học từ kết quả

Hai mutant chỉ ra hai khía cạnh khác nhau:

- Biên ngưỡng subtotal.
- Tương tác giữa zone và subtotal.

Test theo ví dụ có thể bổ sung thêm giá trị ngay dưới ngưỡng và các vùng khác. Decision table có thể kiểm tra đầy đủ tổ hợp điều kiện. Mutation testing giúp xem test hiện tại có đủ nhạy để phát hiện những thay đổi logic minh họa hay không.

Điều đó vẫn không chứng minh chính sách phí là đúng, cũng không kiểm tra mọi loại vùng, tiền tệ, thuế hoặc trạng thái giao hàng. Các phần đó cần đặc tả và test riêng.

## 18. Quy trình vận hành mutation testing

Một quy trình có thể áp dụng trong nhóm:

1. Xác định requirement, module và test suite cần đánh giá.
2. Chạy test suite trên chương trình gốc và xác nhận kết quả ổn định.
3. Chọn mutation operator phù hợp với ngôn ngữ và loại logic.
4. Chọn phạm vi mã theo thay đổi hoặc rủi ro.
5. Sinh mutant và chạy test có liên quan.
6. Phân loại killed, survived, equivalent, invalid và inconclusive.
7. Điều tra mutant sống theo chuỗi reach, execute, propagate và reveal.
8. Bổ sung test chỉ khi có khoảng trống hành vi được xác nhận.
9. Ghi lý do loại mutant tương đương hoặc invalid.
10. Chạy lại trên chương trình gốc và mutant để xác minh.
11. Báo cáo score cùng phạm vi, operator và quy ước tính.
12. Theo dõi xu hướng và các vùng rủi ro còn yếu.

## 19. Cách báo cáo kết quả có trách nhiệm

Một báo cáo mutation testing nên có:

- Commit hoặc build được đánh giá.
- Phạm vi mã.
- Bộ test và cấu hình test selection.
- Công cụ và phiên bản.
- Operator được bật.
- Số mutant theo từng trạng thái.
- Công thức mutation score.
- Danh sách hoặc nhóm mutant sống quan trọng.
- Mutant equivalent đã xác nhận và lý do.
- Mutant invalid và lỗi công cụ nếu có.
- Test được thêm hoặc thay đổi.
- Các giới hạn và rủi ro còn lại.

Ví dụ báo cáo:

| Chỉ số | Kết quả |
|---|---|
| Build | Commit được kiểm tra |
| Scope | Module pricing |
| Mutants generated | 120 |
| Killed | 84 |
| Survived | 20 |
| Equivalent confirmed | 10 |
| Invalid | 6 |
| Score theo quy ước | 80,8% |
| Mutant sống rủi ro cao | 3 |
| Hành động | Bổ sung test biên và tổ hợp vùng/giá |

Kèm theo score phải có giải thích rằng kết quả chỉ áp dụng cho mutant, phạm vi, operator và test suite đã chạy. Không dùng score làm tuyên bố chương trình đã được chứng minh đúng.

## 20. Checklist review mutation testing

| Nhóm | Câu hỏi |
|---|---|
| Đặc tả | Hành vi cần bảo vệ có nguồn requirement hoặc business rule rõ không? |
| Chương trình gốc | Test suite gốc có pass ổn định trước khi sinh mutant không? |
| Phạm vi | Vùng mã được đột biến có liên quan mục tiêu và rủi ro không? |
| Operator | Operator có mô phỏng lỗi có ý nghĩa trong ngôn ngữ và miền này không? |
| Killed | Test fail có thực sự do khác biệt của mutant không? |
| Survived | Đã phân tích reach, execute, propagate và reveal chưa? |
| Equivalent | Có bằng chứng và tiền điều kiện rõ trước khi loại mutant không? |
| Invalid | Mutant không chạy được có được báo riêng không? |
| Oracle | Assertion có bắt nguồn từ contract thay vì chi tiết triển khai không? |
| Biên | Các mutant đổi điều kiện có được xem xét bằng BVA không? |
| Decision table | Các tổ hợp điều kiện quan trọng có được bao phủ không? |
| Risk | Mutant sống ở logic rủi ro cao đã được ưu tiên chưa? |
| Flakiness | Timeout và lỗi môi trường có bị nhầm thành kill không? |
| Score | Mẫu số và quy ước tính có được công bố không? |
| Formal proof | Báo cáo có tránh diễn giải mutation score thành chứng minh tính đúng không? |
| Truy vết | Mutant, test, requirement, risk và finding có liên kết không? |

## 21. Những sai lầm thường gặp

- **Coi mutation score là tỷ lệ đúng của chương trình:** score chỉ phản ánh khả năng kill tập mutant được xét.
- **Đặt ngưỡng score chung cho mọi module:** bỏ qua operator, rủi ro và phạm vi.
- **Kill mutant bằng assertion tùy tiện:** làm test phụ thuộc chi tiết không thuộc contract.
- **Đánh dấu mutant sống là equivalent khi chưa chứng minh:** che giấu khoảng trống test.
- **Coi mọi test failure là kill:** có thể chỉ là lỗi hạ tầng hoặc flaky test.
- **Không chạy test trên chương trình gốc trước:** không biết suite ban đầu có đáng tin không.
- **Không kiểm tra mutant invalid:** làm sai mẫu số và báo cáo.
- **Chỉ xem score tổng:** bỏ qua mutant sống trong logic rủi ro cao.
- **Không dùng BVA hoặc decision table để điều tra:** thêm test theo cảm tính.
- **Bỏ qua đặc tả:** test có thể bảo vệ một quy tắc sai.
- **Nhầm mutation testing với formal verification:** hai kỹ thuật tạo ra loại bằng chứng khác nhau.
- **Không giới hạn phạm vi:** thời gian chạy tăng nhưng ít giá trị mới.

## 22. Kết luận thực hành

Mutation testing là kỹ thuật đánh giá độ nhạy của test suite bằng cách tạo các thay đổi có chủ đích trong chương trình và quan sát test có phát hiện được hay không. Kết quả giúp tìm khoảng trống ở đường thực thi, dữ liệu kích hoạt, khả năng lan truyền khác biệt và oracle.

Giới hạn của kỹ thuật nằm ở chính tập mutant và giả định được dùng. Mutant không đại diện mọi lỗi có thể xảy ra; equivalent mutant khó phân loại; mutation score không phải xác suất đúng; test có thể kill mutant nhưng vẫn bảo vệ một đặc tả sai. Vì vậy, score phải được diễn giải cùng phạm vi, operator, risk và chất lượng đặc tả.

Chứng minh tính đúng hình thức đưa ra loại bằng chứng khác: chương trình thỏa một mệnh đề trong mô hình và các giả định đã nêu. Phương pháp này cũng phụ thuộc đặc tả và không tự xác nhận yêu cầu nghiệp vụ. Trong thực tế, nên kết hợp test theo ví dụ, phân lớp tương đương, giá trị biên, bảng quyết định, kiểm thử trạng thái, mutation testing và phương pháp hình thức ở những nơi phù hợp. Mục tiêu là tạo bằng chứng đa dạng, có thể giải thích và truy vết, thay vì biến một chỉ số đơn lẻ thành lời khẳng định tuyệt đối về tính đúng.
