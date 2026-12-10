# Tránh viết test chỉ để tăng tỷ lệ bao phủ

Độ bao phủ mã nguồn (code coverage) cho biết những phần nào của chương trình đã được thực thi khi chạy một tập test. Đây là một tín hiệu hữu ích để tìm vùng mã chưa được kiểm tra, nhưng không phải thước đo trực tiếp cho chất lượng sản phẩm hoặc khả năng phát hiện lỗi của bộ test.

Một test có thể chạy qua nhiều dòng mã nhưng không xác minh kết quả nào có ý nghĩa. Ngược lại, một test tập trung vào một quy tắc nghiệp vụ quan trọng có thể chỉ thực thi một phần nhỏ mã nguồn nhưng cung cấp bằng chứng mạnh về hành vi cần bảo vệ. Vì vậy, mục tiêu thiết kế test là xác minh yêu cầu, quy tắc và rủi ro bằng kết quả có thể quan sát; tỷ lệ bao phủ được dùng để đánh giá phạm vi thực thi và tìm khoảng trống cần phân tích.

Bài học này giải thích cách đọc các chỉ số bao phủ cấu trúc, cách tìm hiểu mã chưa được bao phủ, cách đánh giá test có thực sự kiểm tra hành vi hay không và cách tránh thêm test chỉ để làm đẹp báo cáo. Trọng tâm là tạo test case có đầu vào, kỳ vọng, liên kết yêu cầu và lý do kiểm thử rõ ràng.

## 1. Độ bao phủ cấu trúc cho biết điều gì?

Độ bao phủ cấu trúc (structural coverage) đo mức độ các cấu trúc trong mã nguồn được thực thi bởi test. Tùy công cụ và ngôn ngữ, báo cáo có thể theo dõi dòng lệnh, câu lệnh, nhánh, điều kiện hoặc đường đi.

Các chỉ số thường gặp:

| Chỉ số | Câu hỏi được trả lời | Giới hạn cần hiểu |
|---|---|---|
| Line coverage | Những dòng có thể đo đã được thực thi? | Một dòng được chạy không chứng minh kết quả của nó đã được xác minh |
| Statement coverage | Những câu lệnh có thể đo đã được thực thi? | Một câu lệnh điều kiện có thể chạy nhưng chỉ một nhánh được chọn |
| Branch coverage | Những nhánh quyết định có được đi qua? | Không nhất thiết bao phủ mọi tổ hợp điều kiện con |
| Condition coverage | Mỗi điều kiện Boolean đã từng nhận cả true và false chưa? | Không nhất thiết bao phủ mọi kết hợp giữa các điều kiện |
| Condition/decision coverage | Điều kiện và quyết định tổng thể đã thể hiện các kết quả cần thiết chưa? | Phải hiểu chính xác định nghĩa của công cụ hoặc tiêu chuẩn đang dùng |
| Path coverage | Những đường đi thực thi nào đã được kiểm tra? | Số đường đi có thể tăng rất lớn hoặc vô hạn khi có vòng lặp |

Không phải công cụ nào cũng định nghĩa hoặc tính các chỉ số giống nhau. Hãy đọc tài liệu công cụ và ghi rõ đơn vị đo, phạm vi file, cách xử lý mã sinh tự động và các phần bị loại trừ.

### 1.1. Line coverage và statement coverage

Line coverage thường cho biết dòng mã được thực thi ít nhất một lần. Statement coverage tập trung vào câu lệnh có thể thực thi. Hai chỉ số có thể khác nhau khi một dòng chứa nhiều câu lệnh hoặc khi một câu lệnh trải qua nhiều dòng.

Ví dụ:

~~~python
if amount >= 500000:
    discount = amount * 0.10
    total = amount - discount
else:
    total = amount
~~~

Nếu test chỉ dùng amount bằng 600000, chương trình đã thực thi nhánh có giảm giá nhưng chưa thực thi nhánh else. Các dòng trong nhánh else có thể vẫn chưa được bao phủ. Nếu chỉ dùng một dòng lệnh để tính cả hai kết quả, line coverage có thể khiến người đọc đánh giá quá cao mức kiểm tra.

### 1.2. Branch coverage

Branch coverage xem xét các kết quả của điểm rẽ nhánh. Với một câu lệnh if, thường có ít nhất hai nhánh: điều kiện đúng và điều kiện sai. Với switch hoặc biểu thức nhiều nhánh, số nhánh phụ thuộc cấu trúc và cách công cụ đo.

Ví dụ, để kiểm tra nhánh của hàm tính giảm giá, có thể cần ít nhất:

- Giá trị đạt ngưỡng để đi vào nhánh giảm giá.
- Giá trị dưới ngưỡng để đi vào nhánh không giảm giá.

Hai test này giúp xác minh hai hướng xử lý, nhưng vẫn chưa chứng minh phép tính giảm giá, làm tròn, kiểu dữ liệu hoặc các quy tắc khác đều đúng.

### 1.3. Condition coverage

Một quyết định có thể gồm nhiều điều kiện con:

~~~python
if account_active and cart_total >= 500000:
    apply_discount()
~~~

Có hai điều kiện:

- account_active.
- cart_total >= 500000.

Condition coverage yêu cầu mỗi điều kiện con nhận cả true và false ít nhất một lần trong tập test. Điều này khác branch coverage: nhánh tổng thể có thể đã được đi qua cả đúng và sai nhưng một điều kiện con vẫn chưa từng nhận một trong hai giá trị.

Với logic phức tạp hoặc yêu cầu an toàn cao, tiêu chí như Modified Condition/Decision Coverage (MC/DC) có thể được áp dụng. MC/DC yêu cầu chứng minh mỗi điều kiện con có thể tác động độc lập đến kết quả quyết định trong khi các điều kiện khác được kiểm soát phù hợp. Chỉ dùng MC/DC khi tiêu chuẩn, hợp đồng hoặc mức rủi ro yêu cầu; không đồng nhất nó với condition coverage thông thường.

## 2. Vì sao tỷ lệ bao phủ cao không đồng nghĩa test tốt?

Một báo cáo có 95% hoặc 100% line coverage không chứng minh hệ thống đúng. Tỷ lệ này chỉ phản ánh những phần mã đã được thực thi theo cách công cụ đo.

Một test có thể gọi hàm, chạy qua nhánh và kết thúc mà không kiểm tra kết quả:

~~~python
def calculate_discount(amount):
    if amount >= 500000:
        return amount * 0.10
    return 0

def test_discount():
    calculate_discount(600000)
~~~

Test trên có thể làm cho các dòng trong nhánh đạt ngưỡng được thực thi, nhưng không có assertion xác minh kết quả. Nếu hàm trả về amount nhân 0.20, test vẫn có thể Pass vì không kiểm tra giá trị trả về.

Một test có ý nghĩa cần kiểm tra hành vi quan sát được:

~~~python
def test_discount_at_eligible_amount():
    assert calculate_discount(600000) == 60000
~~~

Ví dụ này vẫn chỉ là một trường hợp. Cần thêm trường hợp dưới ngưỡng, đúng ngưỡng và các giá trị biên theo yêu cầu.

### 2.1. Thực thi mã không giống xác minh hành vi

Có thể phân biệt ba mức:

1. **Được thực thi:** mã đã chạy khi test thực hiện.
2. **Được quan sát:** test đã đọc hoặc nhận được kết quả từ phần mã đó.
3. **Được xác minh:** test so sánh kết quả với kỳ vọng có căn cứ và sẽ thất bại nếu hành vi sai.

Coverage chủ yếu phản ánh mức thứ nhất. Test tốt cần đi đến mức thứ ba cho các hành vi nằm trong mục tiêu.

Ví dụ, một test gọi API và nhận mã HTTP 200 nhưng không kiểm tra dữ liệu trả về, trạng thái lưu hoặc tác động phụ có thể không phát hiện lỗi quan trọng. Mã 200 chỉ là một phần của kết quả.

### 2.2. Test có thể bao phủ mã nhưng không có mục tiêu nghiệp vụ

Một test chỉ khởi tạo đối tượng, gọi mọi phương thức rồi kết thúc có thể tăng coverage. Tuy nhiên, nếu không có yêu cầu, quy tắc hoặc rủi ro nào được xác minh, test đó khó giải thích giá trị và khó bảo trì.

Mỗi test case nên trả lời:

- Yêu cầu hoặc rủi ro nào cần kiểm tra?
- Điều kiện ban đầu là gì?
- Dữ liệu đầu vào cụ thể nào được sử dụng?
- Hành động nào được thực hiện?
- Kết quả mong đợi là gì?
- Bằng chứng nào cho thấy hành vi đúng?

Nếu không thể trả lời những câu hỏi này, cần xem lại mục tiêu của test trước khi thêm nó vào bộ kiểm thử.

## 3. Dùng coverage để tìm khoảng trống cần phân tích

Coverage có giá trị nhất khi dùng để phát hiện vùng mã chưa được thực thi rồi tìm hiểu vì sao. Một vùng chưa bao phủ có thể là:

- Một nhánh nghiệp vụ hợp lệ chưa có test.
- Một trường hợp lỗi chưa được kiểm tra.
- Một trạng thái hoặc chuyển tiếp ít gặp.
- Một điều kiện cấu hình hoặc quyền chưa được thiết lập.
- Mã dự phòng, mã tương thích hoặc xử lý lỗi khó kích hoạt.
- Mã không thể chạy tới do điều kiện không còn khả thi.
- Mã thừa hoặc đường đi không còn được sử dụng.

Không nên tự động tạo test cho mọi dòng chưa được bao phủ. Trước hết cần hiểu ý nghĩa của mã và xác định nó có thuộc phạm vi kiểm thử hay không.

### 3.1. Quy trình điều tra vùng chưa bao phủ

Khi báo cáo chỉ ra một dòng hoặc nhánh chưa được thực thi:

1. Xác định chức năng và yêu cầu liên quan đến đoạn mã.
2. Đọc điều kiện, dữ liệu và trạng thái có thể dẫn tới đoạn mã.
3. Xác định nhánh đó có thể xảy ra trong nghiệp vụ không.
4. Kiểm tra đã có test nào đại diện cho hành vi đó chưa.
5. Nếu có thể xảy ra và có ý nghĩa, thiết kế test với dữ liệu tái hiện được.
6. Nếu không thể xảy ra, xác minh căn cứ và ghi nhận cách xử lý.
7. Nếu mã không còn cần thiết, đề xuất xử lý qua quy trình thay đổi mã phù hợp.
8. Chạy lại test và xem coverage cùng kết quả assertion.

Ví dụ, một nhánh xử lý “tài khoản bị khóa” chưa được bao phủ. Đây có thể là một nhánh nghiệp vụ quan trọng cần test. Ngược lại, một nhánh bảo vệ cho trạng thái dữ liệu không thể xuất hiện theo schema hiện tại có thể cần được phân tích thêm trước khi tạo test.

### 3.2. Phân biệt nhánh khó kích hoạt và nhánh bất khả thi

Một nhánh khó kích hoạt không đồng nghĩa bất khả thi. Nó có thể yêu cầu:

- Quyền đặc biệt.
- Thời điểm hết hạn cụ thể.
- Dịch vụ phụ thuộc trả lỗi.
- Trạng thái dữ liệu hiếm.
- Một chuỗi thao tác nhiều bước.
- Cấu hình hoặc fixture chuyên biệt.

Chỉ kết luận nhánh bất khả thi khi có căn cứ từ mô hình, hợp đồng hoặc quy tắc nghiệp vụ. Nếu chưa biết cách tạo dữ liệu, ghi nhận là chưa có phương pháp kích hoạt và tiếp tục điều tra.

## 4. Thiết kế test theo hành vi trước, coverage sau

Một quy trình thiết kế test có thể bắt đầu từ yêu cầu, phân tích điều kiện và rủi ro. Coverage được xem xét sau khi có test để phát hiện khoảng trống.

Cách làm khuyến nghị:

1. Đọc yêu cầu và xác định hành vi cần bảo vệ.
2. Xác định lớp tương đương, giá trị biên, điều kiện, trạng thái và rủi ro.
3. Viết test case với đầu vào và kết quả mong đợi rõ ràng.
4. Chạy test và xác minh assertion.
5. Đọc báo cáo coverage để tìm vùng chưa được thực thi.
6. Điều tra vùng chưa bao phủ và xác định có cần test bổ sung không.
7. Bổ sung test chỉ khi có mục tiêu kiểm tra có ý nghĩa.
8. Chạy lại bộ test và đánh giá cả coverage lẫn chất lượng assertion.

Cách này giúp coverage phục vụ phân tích thay vì trở thành lý do duy nhất để viết test.

### 4.1. Ví dụ từ yêu cầu nghiệp vụ

Giả sử quy tắc áp dụng giảm giá như sau:

- Giỏ hàng từ 500.000 VND trở lên được giảm 10%.
- Giỏ hàng thấp hơn ngưỡng không được giảm.
- Tài khoản phải đang hoạt động.
- Giá trị giảm không được vượt quá giá trị hàng hóa.

Các mục tiêu kiểm thử có thể gồm:

| ID | Điều kiện | Dữ liệu đại diện | Kết quả mong đợi |
|---|---|---|---|
| TC-DISC-01 | Tài khoản hoạt động, giỏ đạt ngưỡng | 600.000 VND | Giảm 60.000 VND |
| TC-DISC-02 | Giỏ dưới ngưỡng | 499.999 VND | Không giảm |
| TC-DISC-03 | Giỏ đúng ngưỡng | 500.000 VND | Giảm 50.000 VND |
| TC-DISC-04 | Tài khoản bị khóa | 600.000 VND | Từ chối áp dụng mã |
| TC-DISC-05 | Giá trị giảm được kiểm tra với tổng hàng | Dữ liệu phù hợp quy tắc | Không tạo tổng tiền âm hoặc giảm vượt giá trị hàng |

Mỗi test có một mục tiêu nghiệp vụ cụ thể. Khi chạy, coverage có thể cho thấy một nhánh vẫn chưa được thực thi. Nhóm cần tìm hiểu xem nhánh đó tương ứng với quy tắc nào, thay vì thêm một test gọi hàm với dữ liệu tùy ý.

## 5. Đánh giá assertion và chất lượng test

Assertion là điều kiện xác minh kết quả thực tế so với kết quả mong đợi. Assertion tốt phải kiểm tra một thuộc tính có ý nghĩa của hành vi.

Ví dụ, với API tạo đăng ký, các assertion có thể gồm:

- Mã phản hồi phù hợp hợp đồng.
- ID đăng ký được tạo.
- Đăng ký liên kết với đúng học viên và lớp.
- Trạng thái ban đầu đúng.
- Số chỗ còn lại thay đổi đúng một lần.
- Không có bản ghi trùng.
- Lịch sử ghi nhận đúng sự kiện.

Không phải test nào cũng cần kiểm tra mọi thuộc tính. Hãy chọn assertion liên quan đến mục tiêu của test và tránh kiểm tra những chi tiết triển khai không thuộc hợp đồng.

### 5.1. Assertion quá yếu

Các ví dụ sau thường không đủ:

- Chỉ kiểm tra response không null.
- Chỉ kiểm tra mã HTTP là 2xx.
- Chỉ kiểm tra hàm không ném exception.
- Chỉ kiểm tra danh sách có ít nhất một phần tử.
- Chỉ kiểm tra trạng thái không rỗng.
- Chỉ gọi phương thức rồi không xác minh kết quả.

Một assertion yếu có thể cho phép lỗi lọt qua. Ví dụ, kiểm tra danh sách có phần tử không chứng minh phần tử đúng thứ tự, đúng nội dung hoặc đúng số lượng.

### 5.2. Assertion quá gắn với chi tiết triển khai

Test cũng có thể quá mong manh nếu kiểm tra chi tiết nội bộ không được cam kết. Ví dụ:

- So sánh chính xác thứ tự gọi private method dù thứ tự đó không ảnh hưởng hành vi.
- Kiểm tra tên biến nội bộ hoặc cấu trúc lớp.
- Khẳng định một câu SQL cụ thể khi hợp đồng chỉ yêu cầu kết quả dữ liệu.
- So sánh toàn bộ log chứa timestamp hoặc mã ngẫu nhiên không ổn định.

Hãy ưu tiên kết quả quan sát qua giao diện công khai, API, trạng thái dữ liệu và các hợp đồng đã xác nhận. Kiểm thử đơn vị vẫn có thể kiểm tra thành phần nội bộ khi đó là mục tiêu phù hợp, nhưng assertion nên phản ánh trách nhiệm của thành phần.

### 5.3. Test phải thất bại khi hành vi sai

Một câu hỏi hữu ích khi rà soát test là: “Nếu phần mềm trả kết quả sai ở điểm này, test có thất bại không?”

Nếu câu trả lời là không, test chưa chứng minh hành vi đó. Có thể kiểm tra bằng cách:

- Xem assertion có so sánh với giá trị cụ thể không.
- Xem test có kiểm tra trạng thái sau thao tác không.
- Xem dữ liệu đầu vào có thực sự kích hoạt nhánh mục tiêu không.
- Xem test có thể Pass khi bỏ hẳn lời gọi cần kiểm tra không.
- Xem một thay đổi sai có thể vẫn qua test không.

## 6. Dùng mutation testing để đánh giá khả năng phát hiện lỗi

Mutation testing tạo ra những thay đổi nhỏ có chủ đích trong mã, gọi là mutant, rồi kiểm tra xem bộ test có phát hiện chúng không. Ví dụ:

- Đổi toán tử lớn hơn hoặc bằng thành lớn hơn.
- Đổi phép AND thành OR.
- Thay tỷ lệ giảm 10% bằng 5%.
- Bỏ một điều kiện xác thực.
- Thay giá trị trả về.
- Bỏ một lệnh cập nhật trạng thái.

Nếu test thất bại khi mutant được áp dụng, mutant được xem là bị tiêu diệt (killed). Nếu test vẫn Pass, mutant còn sống (survived), cho thấy bộ test có thể chưa kiểm tra thuộc tính bị thay đổi.

Ví dụ:

~~~python
def calculate_discount(amount):
    if amount >= 500000:
        return amount * 0.10
    return 0
~~~

Một mutant có thể thay điều kiện amount lớn hơn hoặc bằng 500000 thành amount lớn hơn 500000. Nếu bộ test chỉ dùng 600000 và 400000, cả hai phiên bản vẫn có thể cho kết quả giống nhau. Test tại đúng 500000 sẽ phát hiện sự khác biệt.

### 6.1. Mutation score

Một cách tính phổ biến:

\[
\text{Mutation score} =
\frac{\text{Mutant bị tiêu diệt}}
{\text{Mutant có thể đánh giá}}
\times 100\%
\]

Cần xử lý riêng mutant tương đương (equivalent mutant), tức thay đổi mã nhưng không làm thay đổi hành vi quan sát được trong phạm vi. Các mutant không chạy được hoặc bị loại theo quy tắc công cụ cũng cần được ghi rõ, không âm thầm đưa vào hoặc loại khỏi mẫu số.

Mutation score cung cấp một góc nhìn về khả năng phát hiện một nhóm lỗi giả lập. Nó không chứng minh mọi loại lỗi thực tế sẽ được phát hiện và không thay thế đánh giá yêu cầu, rủi ro hoặc coverage.

### 6.2. Dùng mutant sống để cải thiện test

Khi mutant còn sống:

1. Xác định thay đổi mà mutant tạo ra.
2. Xác định điều kiện đầu vào khiến hành vi thay đổi.
3. Kiểm tra yêu cầu có quy định hành vi đó không.
4. Nếu có, bổ sung test với assertion kiểm tra hành vi.
5. Nếu không có yêu cầu rõ, làm rõ quy tắc trước khi đặt kỳ vọng.
6. Nếu mutant tương đương, ghi căn cứ và loại theo quy trình.
7. Chạy lại test và xác nhận mutant bị phát hiện.

Không thêm assertion chỉ để giết mutant nếu assertion đó áp đặt một chi tiết không thuộc yêu cầu hoặc hợp đồng.

## 7. Những cách tăng coverage nhưng không tăng giá trị

Một số cách làm có thể tăng tỷ lệ nhưng khiến bộ test kém tin cậy hoặc khó bảo trì.

### 7.1. Gọi mã mà không xác minh kết quả

Test chỉ gọi hàm hoặc endpoint để chạy qua mã. Không có assertion kiểm tra kết quả. Đây là dạng coverage padding điển hình.

Cách xử lý: xác định hành vi cần kiểm tra và thêm assertion có căn cứ; nếu không có mục tiêu, xem xét bỏ test.

### 7.2. Thêm test với dữ liệu tùy ý

Test mới dùng giá trị bất kỳ chỉ để đi vào nhánh chưa bao phủ. Dữ liệu có thể không đại diện cho lớp nghiệp vụ hoặc không tái hiện được.

Cách xử lý: dùng phân lớp tương đương, giá trị biên, bảng quyết định và trạng thái để chọn dữ liệu. Ghi rõ lớp hoặc quy tắc mà test đại diện.

### 7.3. Gộp nhiều mục tiêu không liên quan vào một test

Một test dài có thể đi qua nhiều nhánh nhưng khó xác định bước nào gây lỗi. Khi một assertion thất bại, việc chẩn đoán tốn thời gian.

Cách xử lý: tách test theo hành vi hoặc mục tiêu độc lập. Giữ test end-to-end cho luồng tích hợp có giá trị, đồng thời có test nhỏ hơn để cô lập quy tắc quan trọng.

### 7.4. Kiểm tra chi tiết nội bộ không ổn định

Test xác minh cách triển khai thay vì hành vi. Khi refactor mà hành vi không đổi, test vẫn thất bại.

Cách xử lý: kiểm tra hợp đồng và kết quả quan sát; chỉ kiểm tra chi tiết nội bộ khi đó là trách nhiệm cần xác minh ở cấp test tương ứng.

### 7.5. Bỏ qua dữ liệu và trạng thái ban đầu

Test có thể đạt coverage trong một lần chạy nhưng phụ thuộc vào dữ liệu còn sót từ lần chạy trước. Khi chạy riêng hoặc chạy song song, test thất bại.

Cách xử lý: thiết lập tiền điều kiện rõ, dùng fixture có thể tái tạo, cô lập dữ liệu và dọn dẹp theo quy tắc.

### 7.6. Loại mã khỏi báo cáo để làm đẹp tỷ lệ

Loại file hoặc nhánh khỏi phép đo có thể hợp lý khi có lý do kỹ thuật rõ ràng, ví dụ mã sinh tự động hoặc mã ngoài phạm vi. Nhưng loại mã chỉ vì khó kiểm thử sẽ che khuất khoảng trống.

Cách xử lý: ghi phạm vi loại trừ, lý do, người xác nhận và ảnh hưởng đến mẫu số. Không thay đổi cấu hình coverage chỉ để đạt một ngưỡng báo cáo.

## 8. Xử lý mã chưa được bao phủ một cách có trách nhiệm

Không phải mọi dòng mã đều cần một test trực tiếp. Có thể gặp các trường hợp:

- Mã sinh tự động hoặc mã framework.
- Adapter rất mỏng chỉ chuyển tiếp dữ liệu.
- Nhánh phòng vệ cho trạng thái không thể xảy ra theo hợp đồng.
- Mã nền tảng phụ thuộc môi trường hoặc phần cứng.
- Mã tương thích với phiên bản cũ.
- Mã chết không còn đường gọi.
- Nhánh lỗi cần môi trường đặc biệt mới kích hoạt.

Cần đánh giá từng trường hợp, thay vì áp dụng một quy tắc chung.

| Trường hợp | Câu hỏi cần đặt ra | Hướng xử lý |
|---|---|---|
| Mã nghiệp vụ chưa bao phủ | Có quy tắc hoặc rủi ro chưa có test không? | Thiết kế test theo hành vi |
| Nhánh lỗi khó kích hoạt | Có thể giả lập phụ thuộc hoặc lỗi có kiểm soát không? | Tạo test với stub, mock hoặc fault injection phù hợp |
| Mã không thể tới | Có bằng chứng từ mô hình hoặc phân tích luồng không? | Ghi nhận, đánh giá mã thừa hoặc điều chỉnh phạm vi |
| Mã sinh tự động | Công cụ có chính sách loại trừ không? | Áp dụng cấu hình nhất quán và ghi rõ |
| Mã ngoài phạm vi | Có lý do dự án được xác nhận không? | Ghi nhận exclusion và không che giấu |
| Mã chưa rõ trách nhiệm | Ai sở hữu hành vi và yêu cầu? | Làm rõ với chủ sở hữu trước khi kết luận |

### 8.1. Không bao phủ vì nhánh không thể xảy ra

Ví dụ, một hàm kiểm tra giá trị enum có nhánh default. Schema và kiểu dữ liệu có thể bảo đảm chỉ các giá trị đã định nghĩa đi vào hàm. Tuy nhiên, dữ liệu lỗi vẫn có thể xuất hiện qua tích hợp, dữ liệu cũ hoặc deserialization.

Trước khi loại nhánh, hãy xem xét tất cả đường dữ liệu có thể gọi hàm. Nếu có thể nhận giá trị không hợp lệ, nhánh đó có thể là một cơ chế bảo vệ cần test. Nếu không thể xảy ra theo hợp đồng và các lớp trước đã xác minh, ghi lại căn cứ và xử lý theo chính sách dự án.

## 9. Kết hợp coverage với truy vết yêu cầu và rủi ro

Coverage cấu trúc nói về mã được thực thi. Truy vết yêu cầu nói về hành vi cần xác minh. Hai góc nhìn bổ sung cho nhau.

Một ma trận truy vết có thể kết hợp:

| Requirement ID | Hành vi cần xác minh | Test case | Rủi ro | Coverage liên quan |
|---|---|---|---|---|
| REQ-DISC-01 | Giỏ đạt ngưỡng được giảm 10% | TC-DISC-01, TC-DISC-03 | Cao | Nhánh đủ ngưỡng |
| REQ-DISC-02 | Giỏ dưới ngưỡng không được giảm | TC-DISC-02 | Trung bình | Nhánh dưới ngưỡng |
| REQ-ACC-03 | Tài khoản bị khóa không áp dụng mã | TC-DISC-04 | Cao | Nhánh kiểm tra tài khoản |
| REQ-DISC-04 | Mức giảm không vượt giá trị hàng | TC-DISC-05 | Cao | Nhánh giới hạn kết quả |

Coverage có thể giúp tìm đoạn mã chưa được test, còn ma trận yêu cầu giúp kiểm tra test có đúng mục tiêu nghiệp vụ không. Một vùng mã đã được bao phủ vẫn có thể thiếu test cho một yêu cầu; một yêu cầu có test nhưng test không kích hoạt đúng nhánh cũng là khoảng trống.

### 9.1. Ưu tiên khoảng trống theo rủi ro

Không phải mọi dòng chưa bao phủ đều có mức quan trọng như nhau. Khi chọn việc cần làm tiếp, xem xét:

- Tác động nếu hành vi sai.
- Khả năng lỗi xảy ra.
- Số người dùng hoặc quy trình bị ảnh hưởng.
- Dữ liệu hoặc giao dịch có thể bị mất.
- Mức độ nhạy cảm về bảo mật và quyền.
- Khả năng phát hiện lỗi ở môi trường sau đó.
- Lịch sử sự cố hoặc thay đổi gần đây.

Ví dụ, một nhánh xử lý thanh toán lỗi có thể quan trọng hơn một nhánh định dạng thông báo phụ. Tuy vậy, nhánh thông báo vẫn cần test nếu yêu cầu hoặc rủi ro yêu cầu.

## 10. Chọn mức coverage phù hợp

Không có một tỷ lệ duy nhất phù hợp cho mọi dự án. Mục tiêu coverage nên phản ánh loại hệ thống, mức rủi ro, quy định, độ trưởng thành của bộ test và chi phí bảo trì.

Khi thiết lập mục tiêu, cần làm rõ:

- Chỉ số nào được theo dõi: line, statement, branch, condition hay tiêu chí khác.
- Phạm vi mã nào được tính.
- Mục tiêu áp dụng cho toàn bộ dự án hay từng thành phần.
- Mã mới có ngưỡng riêng không.
- Các loại mã được loại trừ và lý do.
- Điều gì xảy ra khi chưa đạt ngưỡng.
- Ai xem xét ngoại lệ.
- Cách xử lý khi coverage giảm do thay đổi hợp lệ hoặc refactor.

Một số nhóm dùng ngưỡng để làm tín hiệu cảnh báo trong CI. Ngưỡng không nên trở thành lý do để thêm test vô nghĩa hoặc loại mã khó kiểm thử. Nếu một thành phần rủi ro cao cần mức kiểm tra sâu hơn, hãy quy định tiêu chí phù hợp cho thành phần đó thay vì chỉ dựa vào một tỷ lệ toàn cục.

### 10.1. Coverage của mã mới và mã hiện hữu

Có thể theo dõi riêng phần mã thay đổi trong pull request. Điều này giúp tập trung vào hành vi mới và tránh việc một khu vực cũ có coverage thấp làm che khuất chất lượng thay đổi hiện tại.

Tuy nhiên, coverage của mã mới vẫn cần được đọc cùng test và yêu cầu. Một dòng mới có thể được thực thi nhưng chưa được xác minh. Khi thay đổi làm ảnh hưởng luồng cũ, cần chạy regression test và đánh giá phạm vi liên quan.

### 10.2. Xu hướng quan trọng hơn một con số đơn lẻ

Theo dõi coverage theo thời gian có thể giúp nhận diện:

- Thành phần mới có được bổ sung test tương ứng không.
- Coverage giảm sau refactor hoặc thay đổi phạm vi đo.
- Một số khu vực liên tục có nhánh chưa được kiểm tra.
- Test bị xóa hoặc vô hiệu hóa làm mất phạm vi.
- Tỷ lệ tăng nhưng mutation score hoặc chất lượng assertion không cải thiện.

Hãy xem xét xu hướng cùng bối cảnh thay đổi. Một lần giảm coverage có thể do bổ sung mã mới có ý nghĩa; cần điều tra thay vì tự động kết luận chất lượng giảm.

## 11. Ví dụ: coverage cao nhưng lỗi vẫn lọt

Xét hàm tính phí giao hàng:

~~~python
def shipping_fee(weight, express):
    if weight <= 2:
        fee = 20000
    else:
        fee = 35000

    if express:
        fee += 15000

    return fee
~~~

Một bộ test có thể chạy cả hai nhánh trọng lượng và cả hai kết quả của express, đạt branch coverage cho hai quyết định. Nhưng nếu chỉ kiểm tra rằng hàm trả về một số dương, lỗi cộng nhầm 10.000 VND vẫn có thể lọt.

Test có assertion cụ thể hơn:

~~~python
def test_standard_fee_for_light_package():
    assert shipping_fee(2, False) == 20000

def test_express_fee_for_heavy_package():
    assert shipping_fee(3, True) == 50000
~~~

Hai test này kiểm tra hai tổ hợp cụ thể và xác minh giá trị. Tuy nhiên, vẫn cần cân nhắc các trường hợp:

- Trọng lượng bằng 0 hoặc âm nếu đầu vào có thể nhận.
- Trọng lượng đúng 2 kg và ngay trên 2 kg.
- express bị thiếu hoặc sai kiểu nếu hợp đồng có xử lý.
- Giá trị phí sau khi áp dụng chính sách khác.
- Làm tròn hoặc đơn vị trọng lượng nếu có.

Coverage cho biết nhánh nào đã chạy; phân lớp tương đương và giá trị biên xác định dữ liệu; assertion xác minh kết quả. Ba phần cần kết hợp để có bộ test có ý nghĩa.

## 12. Rà soát test hiện có trước khi thêm test mới

Khi coverage còn thiếu, đừng vội thêm một test mới. Trước tiên, kiểm tra xem test hiện có đã có thể bao phủ hành vi đó nhưng cấu hình hoặc dữ liệu chưa kích hoạt đúng hay chưa.

Các bước rà soát:

1. Tìm test gọi thành phần liên quan.
2. Đọc dữ liệu đầu vào và tiền điều kiện.
3. Kiểm tra nhánh hoặc điều kiện chưa được kích hoạt.
4. Xem assertion có kiểm tra hành vi cần thiết không.
5. Xem test có bị bỏ qua, lọc khỏi suite hoặc không chạy trong CI không.
6. Kiểm tra fixture có tạo đúng trạng thái không.
7. Xác định có cần mở rộng test hiện có hay tạo test riêng.

Có thể mở rộng một test nếu mục tiêu và dữ liệu liên quan chặt chẽ. Nên tạo test riêng khi đó là hành vi độc lập, cần tiền điều kiện khác hoặc cần chẩn đoán lỗi rõ ràng hơn.

## 13. Đánh giá tính ổn định và khả năng bảo trì

Test chỉ có giá trị khi chạy ổn định và có thể hiểu được. Việc tăng coverage bằng test flaky, phụ thuộc thứ tự hoặc dữ liệu dùng chung làm giảm độ tin cậy của toàn bộ suite.

Cần xem xét:

- Test có tự thiết lập trạng thái ban đầu không?
- Có phụ thuộc thời gian thực hoặc mạng không kiểm soát không?
- Có dữ liệu ngẫu nhiên mà không cố định seed không?
- Có thể chạy riêng lẻ và chạy song song không?
- Có cleanup hoặc rollback phù hợp không?
- Assertion có chỉ rõ điều gì sai không?
- Test có trùng lặp mục tiêu với test khác không?
- Khi yêu cầu thay đổi, có thể xác định test nào bị ảnh hưởng không?

Nếu test chỉ Pass khi chạy sau một test khác, nó có thể đang dựa vào trạng thái còn sót. Hãy sửa tính cô lập trước khi coi test đó là bằng chứng coverage đáng tin cậy.

## 14. Mẫu đánh giá một test case

Dùng mẫu sau để rà soát xem test có giá trị hay chỉ nhằm tăng số liệu:

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Test bảo vệ yêu cầu nào? | Requirement ID hoặc rủi ro được ghi nhận |
| Đầu vào có chủ đích gì? | Giá trị đại diện, biên hoặc trạng thái cụ thể |
| Nhánh nào cần được thực thi? | Điều kiện hoặc Transition ID liên quan |
| Kết quả mong đợi là gì? | Giá trị, trạng thái, phản hồi hoặc tác động cụ thể |
| Assertion có phát hiện hành vi sai không? | Test thất bại khi kết quả lệch kỳ vọng |
| Dữ liệu có tái hiện được không? | Fixture và tiền điều kiện rõ ràng |
| Test có ổn định không? | Có thể chạy lặp, độc lập và không phụ thuộc thứ tự |
| Coverage đóng góp điều gì? | Dòng, nhánh hoặc điều kiện được thực thi |
| Có lý do giữ test không? | Giá trị kiểm thử và chi phí bảo trì được cân nhắc |

Một test không cần phải làm tăng coverage để có giá trị. Ví dụ, một test hồi quy có thể xác minh hành vi đã được bao phủ nhưng bảo vệ một lỗi nghiêm trọng từng xảy ra. Ngược lại, một test làm tăng coverage nhưng không có assertion hữu ích có thể không đáng giữ.

## 15. Quy trình sử dụng coverage trong vòng đời kiểm thử

Có thể áp dụng quy trình sau:

1. **Thiết lập mục tiêu kiểm thử:** xác định yêu cầu, rủi ro và hành vi cần xác minh.
2. **Thiết kế test:** dùng phân lớp, giá trị biên, bảng quyết định, chuyển trạng thái hoặc kỹ thuật phù hợp.
3. **Viết assertion:** xác định kết quả cụ thể mà test phải kiểm tra.
4. **Thực thi suite:** chạy test trong môi trường có thể tái hiện.
5. **Thu thập coverage:** ghi rõ công cụ, phiên bản, phạm vi và chỉ số.
6. **Điều tra khoảng trống:** xác định mã chưa bao phủ tương ứng với hành vi nào.
7. **Quyết định hành động:** bổ sung test, sửa test, làm rõ yêu cầu, xử lý mã thừa hoặc ghi nhận exclusion có căn cứ.
8. **Đánh giá chất lượng:** xem assertion, độ ổn định, mutation hoặc khả năng phát hiện lỗi nếu phù hợp.
9. **Cập nhật truy vết:** liên kết test với yêu cầu và rủi ro.
10. **Báo cáo:** tách coverage, kết quả Pass/Fail, test bị Blocked và các vùng chưa được kiểm tra.

### 15.1. Checklist trước khi chốt bộ test

- Mỗi test có mục tiêu hoặc yêu cầu liên quan không?
- Dữ liệu có đại diện cho lớp hoặc điều kiện cụ thể không?
- Assertion có kiểm tra kết quả có ý nghĩa không?
- Test có thất bại nếu hành vi sai không?
- Các nhánh quan trọng đã được xem xét chưa?
- Vùng chưa bao phủ đã được điều tra theo nghiệp vụ chưa?
- Nhánh bị loại có căn cứ và được ghi nhận không?
- Có test trùng lặp hoặc chỉ gọi mã mà không xác minh không?
- Test có ổn định và chạy độc lập không?
- Báo cáo có phân biệt coverage với tỷ lệ Pass không?

## 16. Những sai sót thường gặp

**Đặt mục tiêu 100% cho mọi mã mà không xem xét rủi ro:** Điều này có thể thúc đẩy test vô nghĩa cho mã không thuộc phạm vi hoặc không thể kích hoạt. Hãy xác định chỉ số, phạm vi và lý do của mục tiêu.

**Coi line coverage là bằng chứng hành vi đúng:** Một dòng được chạy không có nghĩa kết quả đã được kiểm tra. Hãy dùng assertion cụ thể.

**Chỉ thêm test cho nhánh chưa bao phủ:** Nhánh đó có thể không liên quan, không thể xảy ra hoặc cần làm rõ yêu cầu trước. Hãy điều tra trước khi viết test.

**Gọi hàm nhưng không kiểm tra kết quả:** Test có thể tăng coverage mà không phát hiện lỗi. Hãy kiểm tra giá trị, trạng thái hoặc tác động phù hợp.

**Tạo assertion quá yếu:** Kiểm tra response không null hoặc mã 2xx có thể bỏ sót dữ liệu sai. Hãy xác minh thuộc tính quan trọng theo hợp đồng.

**Kiểm tra chi tiết triển khai không ổn định:** Test dễ gãy khi refactor dù hành vi không đổi. Hãy ưu tiên hợp đồng và kết quả quan sát.

**Loại trừ mã để đạt ngưỡng:** Việc này che khuất rủi ro. Hãy ghi rõ lý do, phạm vi và người xác nhận exclusion.

**Đồng nhất coverage với mutation score:** Hai chỉ số đo những khía cạnh khác nhau. Hãy dùng chúng bổ sung cho nhau khi phù hợp.

**Bỏ qua độ ổn định:** Test phụ thuộc thứ tự hoặc dữ liệu dùng chung có thể tạo báo cáo không đáng tin. Hãy cô lập và tái hiện test.

**Không liên kết test với yêu cầu:** Nhóm có thể đạt tỷ lệ cao nhưng không chứng minh các quy tắc nghiệp vụ quan trọng đã được xác minh. Hãy duy trì truy vết.

## Kết luận

Độ bao phủ cấu trúc là công cụ giúp nhìn thấy mã đã được thực thi và tìm vùng cần điều tra, nhưng không đo trực tiếp mức độ đúng của hành vi. Người thiết kế cần bắt đầu từ yêu cầu và rủi ro, viết test có đầu vào và assertion cụ thể, rồi dùng line, branch hoặc condition coverage để tìm khoảng trống. Chỉ bổ sung test khi có hành vi cần xác minh; đánh giá nhánh bất khả thi và mã bị loại bằng căn cứ rõ ràng; kết hợp truy vết, tính ổn định và mutation testing khi phù hợp. Nhờ vậy, bộ test bảo vệ được hành vi thực tế thay vì chỉ làm tăng một con số trong báo cáo.
