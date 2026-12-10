# Chuyển bất biến hoặc quy luật miền thành thuộc tính

Trong **VALIDATION_TESTING_TEST_DESIGN**, test case cần biến yêu cầu và quy tắc nghiệp vụ thành đầu vào, kết quả mong đợi và bằng chứng có thể truy vết. Với những miền dữ liệu có rất nhiều giá trị, chỉ viết từng ví dụ cụ thể có thể bỏ sót lỗi ở các tổ hợp chưa được nghĩ tới. Kiểm thử dựa trên thuộc tính (property-based testing) giải quyết vấn đề này bằng cách mô tả một quy luật phải đúng với mọi đầu vào thuộc miền hợp lệ, sau đó sinh nhiều đầu vào để tìm trường hợp làm quy luật bị vi phạm.

Điểm quan trọng nhất là xác định đúng thuộc tính. Thuộc tính không phải một kết quả tùy ý mà bộ kiểm thử mong muốn; nó phải diễn đạt được bất biến hoặc quy luật miền đã có căn cứ. Một thuộc tính tốt có thể kiểm tra bằng dữ liệu được sinh, có phạm vi áp dụng rõ và có oracle độc lập đủ tin cậy.

Sau bài học, người học có thể:

- Phân biệt ví dụ kiểm thử với thuộc tính tổng quát.
- Nhận diện bất biến và quy luật trong miền nghiệp vụ.
- Chuyển câu chữ nghiệp vụ thành mệnh đề có điều kiện và kết quả kiểm tra được.
- Xác định miền đầu vào hợp lệ, tiền điều kiện và các trường hợp ngoại lệ.
- Thiết kế generator sinh dữ liệu phù hợp với quy tắc miền.
- Chọn các dạng thuộc tính như bảo toàn, tính bất biến, tính lũy đẳng, tính đảo, tính đơn điệu và tính nhất quán.
- Dùng shrinking, seed và dữ liệu tái lập để phân tích phản ví dụ.
- Kết hợp property-based testing với test ví dụ, giá trị biên và kiểm thử trạng thái.
- Liên kết thuộc tính với yêu cầu, quy tắc và test case.

## 1. Từ một ví dụ sang một quy luật tổng quát

Test dựa trên ví dụ kiểm tra một đầu vào cụ thể:

~~~text
Đầu vào:
subtotal = 200000
discount = 20000
shipping = 15000

Expected:
total = 195000
~~~

Ví dụ này hữu ích nhưng chỉ kiểm tra một bộ số. Một lỗi tính toán có thể chỉ xuất hiện khi giảm giá bằng 0, phí giao hàng bằng 0, số tiền lớn, nhiều dòng hàng hoặc khi làm tròn.

Property-based testing diễn đạt quy luật chung:

~~~text
Với mọi giỏ hàng hợp lệ:
total = subtotal - discount + shipping
~~~

Sau đó bộ sinh tạo nhiều giỏ hàng hợp lệ với các giá trị khác nhau. Mỗi đầu vào được kiểm tra theo cùng một thuộc tính.

### Định nghĩa thuộc tính

Một thuộc tính (property) là mệnh đề có thể đánh giá đúng hoặc sai trên một đầu vào hoặc một chuỗi thao tác. Có thể mô tả tổng quát:

~~~text
Với mọi x thuộc miền D:
    nếu Precondition(x) đúng
    thì Property(x) phải đúng
~~~

Trong ký hiệu logic:

\[
\forall x \in D,\quad Precondition(x) \Rightarrow Property(x)
\]

Trong đó:

- **D** là miền dữ liệu hoặc trạng thái được xét.
- **Precondition** là điều kiện để quy luật áp dụng.
- **Property** là điều phải luôn đúng trong phạm vi đó.

Không phải mọi dữ liệu có thể biểu diễn đều thuộc miền hợp lệ. Ví dụ, thuộc tính tổng tiền của giỏ hàng chỉ áp dụng khi số lượng, đơn giá, tiền tệ và quy tắc giảm giá đáp ứng hợp đồng. Nếu generator sinh dữ liệu vi phạm tiền điều kiện, test có thể báo lỗi sai hoặc kiểm tra một hành vi chưa được đặc tả.

### Thuộc tính không thay thế ví dụ cụ thể

Ví dụ cụ thể vẫn cần thiết để:

- Kiểm tra các trường hợp quan trọng đã biết.
- Xác minh một lỗi lịch sử đã được sửa.
- Kiểm tra đúng tại giá trị biên hoặc mốc nghiệp vụ đặc biệt.
- Làm rõ một quy tắc khó biểu diễn tổng quát.

Thuộc tính mở rộng phạm vi bằng nhiều đầu vào; test ví dụ giữ lại các trường hợp trọng yếu và dễ đọc. Hai cách bổ sung cho nhau.

## 2. Bất biến và quy luật miền nghiệp vụ

Bất biến (invariant) là điều kiện phải luôn đúng trong phạm vi và thời điểm đã xác định. Quy luật miền (domain law) mô tả quan hệ có ý nghĩa giữa dữ liệu, phép biến đổi hoặc hành vi nghiệp vụ.

### Bất biến của dữ liệu

Ví dụ:

- Số dư tài khoản không âm nếu sản phẩm không hỗ trợ thấu chi.
- Tổng số lượng đã phân bổ không vượt số lượng yêu cầu.
- Mỗi dòng đơn hàng tham chiếu một sản phẩm hợp lệ.
- Tổng tiền hoàn không vượt tổng tiền đã thu.
- Một định danh giao dịch chỉ có tối đa một kết quả thu tiền thành công.

Các quy tắc này có thể kiểm tra sau khi tạo hoặc cập nhật dữ liệu, và đôi khi cần kiểm tra sau một chuỗi thao tác.

### Quy luật của phép biến đổi

Ví dụ:

- Chuẩn hóa dữ liệu hai lần cho kết quả như chuẩn hóa một lần.
- Sắp xếp danh sách không làm thay đổi tập phần tử.
- Mã hóa rồi giải mã trả lại dữ liệu gốc trong miền dữ liệu được hỗ trợ.
- Chuyển đổi đơn vị qua lại giữ nguyên đại lượng trong sai số cho phép.
- Tính tổng một tập số không phụ thuộc cách chia nhóm nếu phép cộng và quy tắc làm tròn cho phép.

### Quy luật của hành vi nghiệp vụ

Ví dụ:

- Gửi lại cùng một lệnh có idempotency key không tạo thêm tác động nghiệp vụ.
- Một yêu cầu đã bị từ chối không làm thay đổi trạng thái hoặc số dư.
- Khi một đơn đã hoàn tất, thao tác không được phép không thể đưa đơn về trạng thái trung gian.
- Nếu quyền truy cập bị thu hồi và chính sách yêu cầu hiệu lực ngay, yêu cầu tiếp theo không được tiếp tục cấp quyền.

Với các quy luật hành vi, thuộc tính có thể cần một chuỗi thao tác hoặc mô hình trạng thái thay vì một đầu vào độc lập.

### Bất biến cần xác định thời điểm

Một quy tắc có thể luôn đúng tại mọi thời điểm hoặc chỉ đúng sau khi giao dịch hoàn tất:

- **Bất biến tức thời:** không có hai khoản thu thành công cho cùng một mã giao dịch.
- **Bất biến sau hội tụ:** sau khi các dịch vụ xử lý xong sự kiện, trạng thái đơn, thanh toán và kho phải nhất quán.
- **Bất biến trong một giai đoạn:** khi đơn đang ở trạng thái Chờ thanh toán, chưa được tạo vận đơn giao hàng.

Không kiểm tra một bất biến sau hội tụ ngay giữa lúc xử lý bất đồng bộ nếu hợp đồng cho phép trạng thái trung gian. Hãy ghi rõ thời điểm và điều kiện quan sát.

## 3. Quy trình chuyển quy tắc thành thuộc tính

### Bước 1: Tìm quy tắc có thể áp dụng cho nhiều đầu vào

Đọc yêu cầu, tiêu chí chấp nhận, quy tắc nghiệp vụ, hợp đồng API và mô hình dữ liệu. Tìm các câu có ý nghĩa tổng quát như:

- “Luôn luôn...”
- “Không bao giờ...”
- “Tổng phải bằng...”
- “Mỗi ... phải có...”
- “Gửi lại cùng yêu cầu không được...”
- “Sau khi chuẩn hóa, dữ liệu phải...”
- “Nếu điều kiện X đúng thì Y phải...”

Những câu này thường là nguồn tốt để xác định bất biến hoặc quy luật.

### Bước 2: Xác định đối tượng và miền dữ liệu

Làm rõ thuộc tính áp dụng cho:

- Một giá trị đơn.
- Một bản ghi.
- Một tập hợp hoặc danh sách.
- Nhiều thực thể liên kết.
- Một trạng thái hoặc chuỗi sự kiện.
- Một phép biến đổi từ đầu vào sang đầu ra.

Ví dụ, “tổng số lượng không vượt sức chứa” cần tập các dòng đăng ký và sức chứa; không thể kiểm tra chỉ từ một trường số lượng riêng lẻ.

### Bước 3: Viết tiền điều kiện

Tiền điều kiện xác định trường hợp nào quy luật có hiệu lực. Ví dụ:

~~~text
Precondition:
- Tất cả dòng hàng có quantity là số nguyên dương.
- Đơn giá không âm.
- Các dòng hàng dùng cùng một loại tiền tệ.
- Mã giảm giá đã được xác thực và được phép áp dụng.
~~~

Không bỏ tiền điều kiện chỉ để generator dễ viết. Nếu một đầu vào ngoài miền cần được kiểm tra, hãy tạo thuộc tính riêng cho hành vi từ chối.

### Bước 4: Viết thuộc tính thành mệnh đề có thể đánh giá

Ví dụ:

~~~text
Property:
Tổng thanh toán bằng tổng giá trị hàng hóa
trừ giảm giá hợp lệ cộng phí giao hàng.
~~~

Chuyển thành biểu thức:

~~~text
total = sum(line.quantity * line.unitPrice)
        - discountAmount
        + shippingFee
~~~

Nếu quy tắc có thuế, làm tròn hoặc nhiều loại phí, phải đưa chúng vào biểu thức đúng thứ tự theo đặc tả.

### Bước 5: Xác định oracle

Oracle là cách xác định thuộc tính có đúng không. Ví dụ:

- Tính lại kết quả bằng một mô hình tham chiếu độc lập.
- Kiểm tra quan hệ giữa đầu vào và đầu ra.
- So sánh trước và sau một phép biến đổi.
- Kiểm tra bất biến trên bản ghi hoặc sự kiện.
- Kiểm tra trạng thái của hệ thống sau một chuỗi thao tác.

Tránh dùng cùng một hàm triển khai để tính cả kết quả thực tế và expected. Nếu hai phía cùng dùng chung logic sai, test có thể luôn pass.

### Bước 6: Thiết kế generator và vùng giá trị

Generator cần tạo dữ liệu trong miền quy tắc áp dụng, đồng thời có chủ đích sinh giá trị biên và các trường hợp có rủi ro:

- Giá trị nhỏ nhất và lớn nhất.
- 0, 1, giá trị âm nếu có thể xuất hiện.
- Danh sách rỗng, một phần tử và nhiều phần tử.
- Chuỗi rỗng, ký tự Unicode hoặc độ dài sát giới hạn.
- Các trạng thái và tổ hợp điều kiện khác nhau.

### Bước 7: Phân tích phản ví dụ và bổ sung regression

Khi thuộc tính thất bại, lưu đầu vào, seed, phiên bản và bước thao tác. Rút gọn phản ví dụ nếu công cụ hỗ trợ, tìm nguyên nhân và thêm test hồi quy cho lỗi đã xác nhận.

## 4. Các dạng thuộc tính thường dùng

Không có một dạng thuộc tính phù hợp cho mọi miền. Hãy chọn dạng diễn tả trực tiếp quy tắc cần bảo vệ.

### Tính bảo toàn (conservation)

Một đại lượng không bị mất hoặc tự sinh ra khi phân bổ hay chuyển đổi:

~~~text
sum(allocatedAmounts) = sourceAmount
~~~

Ví dụ, khi chia một khoản tiền thành nhiều phần, tổng các phần phải bằng khoản ban đầu nếu quy trình yêu cầu phân bổ đầy đủ.

Nếu cho phép phần chưa phân bổ, quy tắc có thể là:

~~~text
sum(allocatedAmounts) + remainingAmount = sourceAmount
~~~

Phải nêu rõ cách xử lý phí, làm tròn và phần dư.

### Tính bất biến qua phép biến đổi (invariance)

Một đặc tính không thay đổi sau một phép biến đổi:

~~~text
sort(items) preserves the multiset of items
~~~

Ví dụ, sắp xếp danh sách không làm mất, thêm hoặc nhân đôi phần tử. Thứ tự có thể đổi nhưng số lượng và nội dung phần tử phải được bảo toàn.

### Tính lũy đẳng (idempotence)

Thực hiện cùng một phép biến đổi nhiều lần cho kết quả tương đương với một lần:

~~~text
normalize(normalize(x)) = normalize(x)
~~~

Ví dụ, chuẩn hóa mã định danh hoặc định dạng địa chỉ có thể cần lũy đẳng. Với thao tác nghiệp vụ, gửi lại cùng lệnh theo cùng khóa idempotency có thể không tạo thêm khoản thu hoặc đơn mới.

Không áp dụng idempotence cho mọi thao tác. Ví dụ, “tăng số lượng thêm một” không lũy đẳng; gọi hai lần phải tăng hai đơn vị nếu đó là hợp đồng.

### Tính đảo (round-trip / inverse)

Một phép biến đổi và phép nghịch đảo đưa dữ liệu về giá trị tương đương ban đầu:

~~~text
decode(encode(x)) = x
~~~

Ví dụ, tuần tự hóa rồi phân tích lại một đối tượng JSON có thể bảo toàn ý nghĩa dữ liệu. So sánh nên dựa trên cấu trúc hoặc giá trị ngữ nghĩa, không nhất thiết so sánh chuỗi byte vì khoảng trắng và thứ tự thuộc tính có thể khác.

Thuộc tính này chỉ áp dụng trong miền giá trị mà định dạng hỗ trợ. Nếu định dạng không biểu diễn được một kiểu dữ liệu hoặc độ chính xác, cần giới hạn miền hoặc quy định phép chuyển đổi có mất mát.

### Tính đơn điệu (monotonicity)

Khi một đầu vào thay đổi theo một chiều, đầu ra không được thay đổi ngược chiều nếu quy tắc miền yêu cầu:

~~~text
Nếu quantity tăng và các yếu tố khác giữ nguyên,
subtotal không được giảm.
~~~

Ví dụ, tăng số lượng hàng với đơn giá không âm không được làm subtotal giảm. Tuy nhiên, tổng phải trả có thể không tăng trong một số chương trình khuyến mãi theo ngưỡng; khi đó cần phát biểu thuộc tính cho đúng đại lượng và điều kiện.

### Tính giao hoán hoặc kết hợp

Một phép toán có thể không phụ thuộc thứ tự hoặc cách nhóm:

~~~text
combine(a, b) = combine(b, a)
combine(combine(a, b), c) = combine(a, combine(b, c))
~~~

Ví dụ, cộng số nguyên không tràn có tính giao hoán và kết hợp. Nhưng xử lý tiền có làm tròn ở từng bước, phép ghép chuỗi hoặc cập nhật trạng thái có thể không có các tính chất này.

Không áp dụng luật đại số chỉ vì phép toán có tên giống nhau. Cần xem kiểu dữ liệu, độ chính xác, thứ tự làm tròn và tác động phụ.

### Tính nhất quán giữa các biểu diễn

Hai cách biểu diễn cùng một thông tin phải nhất quán:

- Tổng trên màn hình và tổng trong hóa đơn phải bằng nhau theo quy tắc làm tròn.
- Trạng thái tổng thể của đơn phải phù hợp với trạng thái thành phần.
- Báo cáo tổng hợp phải khớp với dữ liệu chi tiết trong cùng phạm vi lọc.
- Giá trị trong thông điệp gửi đi phải tương ứng với bản ghi nguồn.

Đây là dạng thuộc tính hữu ích cho hệ thống có nhiều dịch vụ hoặc nhiều cách trình bày dữ liệu.

## 5. Ví dụ chính: thuộc tính cho tổng tiền đơn hàng

Giả sử quy tắc nghiệp vụ đã được xác nhận:

- Mỗi dòng hàng có số lượng nguyên dương và đơn giá không âm.
- Các dòng dùng cùng một loại tiền tệ.
- Giảm giá hợp lệ không vượt subtotal.
- Phí giao hàng không âm.
- Tổng thanh toán bằng subtotal trừ giảm giá cộng phí giao hàng.
- Các giá trị tiền được lưu theo đơn vị nhỏ nhất của tiền tệ, chẳng hạn số nguyên đồng hoặc cent.

### Chuyển quy tắc thành thuộc tính

Gọi:

- L là danh sách dòng hàng.
- q_i là số lượng của dòng i.
- p_i là đơn giá của dòng i.
- d là mức giảm giá.
- s là phí giao hàng.
- t là tổng thanh toán.

Thuộc tính:

\[
t = \sum_{i=1}^{n}(q_i \times p_i) - d + s
\]

Tiền điều kiện:

\[
q_i \ge 1,\quad p_i \ge 0,\quad 0 \le d \le subtotal,\quad s \ge 0
\]

Các điều kiện này xác định miền hợp lệ để kiểm tra công thức. Nếu có thuế, hoàn tiền, phí xử lý hoặc quy tắc làm tròn riêng, cần mở rộng mô hình.

### Pseudocode cho property

~~~text
property "tổng thanh toán được tính đúng":
    input cart from generator validCart

    subtotal = sum(item.quantity * item.unitPrice
                   for item in cart.items)

    expected = subtotal - cart.discount + cart.shippingFee
    actual = calculateTotal(cart)

    assert actual == expected
~~~

Trong ví dụ này, expected được tính bằng công thức tham chiếu. Để tránh cùng một lỗi xuất hiện ở hai phía, phép tính tham chiếu không nên gọi lại hàm calculateTotal hoặc dùng chung đoạn code tính tổng với sản phẩm.

### Các thuộc tính bổ sung

Ngoài công thức tổng, có thể kiểm tra:

~~~text
discount <= subtotal
shippingFee >= 0
total >= 0
~~~

Nếu thêm một dòng hàng có số lượng và đơn giá không âm, subtotal mới không được nhỏ hơn subtotal cũ, khi các yếu tố khác giữ nguyên.

Nếu sắp xếp lại các dòng hàng, tổng tiền phải giữ nguyên:

~~~text
calculateTotal(cart.items)
    = calculateTotal(permutation(cart.items))
~~~

Thuộc tính hoán vị này chỉ hợp lệ nếu thứ tự dòng hàng không ảnh hưởng chính sách giảm giá, giới hạn theo vị trí hoặc quy tắc làm tròn. Nếu hệ thống có ưu đãi “dòng đầu tiên” hoặc phân bổ giảm giá theo thứ tự, phải điều chỉnh thuộc tính theo chính sách.

### Dữ liệu generator nên bao phủ

- Giỏ có một dòng và nhiều dòng.
- Số lượng bằng 1 và ở giới hạn tối đa.
- Đơn giá bằng 0 và giá trị lớn trong miền hỗ trợ.
- Giảm giá bằng 0, bằng subtotal và ở giữa hai giá trị.
- Phí giao hàng bằng 0 và mức phí cao.
- Nhiều dòng có giá trị tạo ra trường hợp làm tròn.

Không chỉ sinh số ngẫu nhiên đồng đều. Hãy tăng xác suất cho giá trị biên và các tổ hợp từng gây lỗi.

## 6. Ví dụ: thuộc tính bảo toàn khi phân bổ tiền

Giả sử một khoản thanh toán đã thu là 1.000.000 đơn vị tiền nhỏ nhất và được phân bổ cho các hóa đơn. Quy tắc yêu cầu tổng phần đã phân bổ cộng phần còn lại phải bằng số tiền nguồn.

### Thuộc tính

~~~text
sum(allocations) + remaining = capturedAmount
all allocations >= 0
remaining >= 0
~~~

Nếu chính sách cho phép phân bổ toàn bộ:

~~~text
remaining = 0
sum(allocations) = capturedAmount
~~~

### Test với dữ liệu được sinh

Generator tạo:

- Số tiền nguồn trong miền cho phép.
- Số hóa đơn cần phân bổ.
- Các phần phân bổ không âm.
- Phần còn lại theo quy tắc phân bổ.

Property xác minh tổng sau phân bổ không mất hoặc tự sinh tiền.

### Kiểm tra phần dư do chia không đều

Ví dụ chia 100 đơn vị cho ba hóa đơn. Nếu quy tắc phân bổ là 34, 33 và 33, tổng vẫn bằng 100. Nếu dùng phép chia số thực rồi làm tròn mỗi phần không theo quy tắc, tổng có thể thành 99 hoặc 101.

Test cần kiểm tra chính sách phân bổ phần dư: phần dư thuộc hóa đơn nào, được phân bổ theo thứ tự nào hoặc được giữ lại. Không tự chọn cách chia nếu yêu cầu chưa xác định.

## 7. Ví dụ: thuộc tính cho chuẩn hóa và chuyển đổi dữ liệu

Một số quy luật có thể áp dụng cho nhiều loại dữ liệu mà không cần biết trước kết quả chính xác của từng đầu vào.

### Chuẩn hóa phải lũy đẳng

Nếu hàm chuẩn hóa loại bỏ khoảng trắng thừa và chuẩn hóa chữ hoa/thường theo chính sách:

~~~text
normalize(normalize(value)) = normalize(value)
~~~

Generator nên tạo:

- Chuỗi có khoảng trắng đầu và cuối.
- Nhiều khoảng trắng liên tiếp.
- Chuỗi rỗng nếu được hỗ trợ.
- Ký tự Unicode.
- Ký tự phân cách và dấu câu trong miền cho phép.

Thuộc tính này không xác định kết quả chuẩn hóa cụ thể. Cần có test ví dụ cho quy tắc trim, chữ hoa/thường và Unicode. Property chỉ bảo đảm việc chuẩn hóa lặp không tiếp tục làm thay đổi kết quả.

### Tuần tự hóa và phân tích lại

Với dữ liệu thuộc miền biểu diễn của JSON:

~~~text
parse(serialize(value)) = value
~~~

So sánh theo ý nghĩa cấu trúc. Không yêu cầu chuỗi JSON sau serialize phải giống hệt đầu vào nếu serializer thay đổi khoảng trắng hoặc thứ tự thuộc tính.

Generator cần giới hạn dữ liệu trong các kiểu được hỗ trợ, hoặc định nghĩa quy tắc chuyển đổi cho ngày, số thập phân và giá trị đặc biệt.

### Sắp xếp phải bảo toàn phần tử

Với một danh sách có thể sắp xếp:

~~~text
length(sort(items)) = length(items)
multiset(sort(items)) = multiset(items)
sort(items) is nondecreasing
~~~

Ba thuộc tính kiểm tra:

- Không mất hoặc thêm phần tử.
- Không thay đổi số lần xuất hiện của phần tử trùng.
- Kết quả được sắp xếp theo thứ tự quy định.

Nếu comparator không xác định thứ tự giữa hai phần tử bằng nhau, không kiểm tra thứ tự tương đối của chúng trừ khi hợp đồng yêu cầu stable sort.

## 8. Generator: tạo dữ liệu đúng miền và có giá trị kiểm thử

Generator quyết định loại đầu vào mà property sẽ được thử. Generator kém có thể chỉ tạo dữ liệu đơn giản, bỏ qua biên hoặc tạo quá nhiều dữ liệu không hợp lệ.

### Generator theo kiểu và miền

Ví dụ:

- Số nguyên trong khoảng.
- Chuỗi theo độ dài và tập ký tự.
- Ngày giờ trong một khoảng và múi giờ xác định.
- Danh sách với kích thước từ 0 đến N.
- Object có các trường bắt buộc và tùy chọn.
- Đơn hàng có dòng hàng, giảm giá và phí giao hàng hợp lệ.

### Generator có ràng buộc

Khi nhiều tham số phụ thuộc nhau, generator nên tạo tổ hợp hợp lệ thay vì sinh mọi giá trị rồi loại bỏ phần lớn.

Ví dụ:

~~~text
generateValidRefund:
    capturedAmount >= 0
    refundAmount between 0 and capturedAmount
    currency matches captured transaction
~~~

Nếu cần test âm, tạo generator riêng cố ý vi phạm từng ràng buộc. Không dùng generator dữ liệu hợp lệ để kết luận hệ thống từ chối đúng đầu vào sai.

### Generator có trọng số cho giá trị biên

Phân phối ngẫu nhiên đồng đều thường ít sinh đúng các giá trị có rủi ro:

- 0 hoặc 1.
- Giá trị tối thiểu và tối đa.
- Ngay dưới hoặc trên giới hạn.
- Danh sách rỗng hoặc rất dài.
- Chuỗi có độ dài sát giới hạn.
- Ngày cuối tháng, ngày nhuận hoặc thời điểm sát mốc hết hạn.

Có thể thiết kế generator trộn dữ liệu phổ biến với dữ liệu biên. Ghi lại tỷ lệ hoặc chiến lược để biết bộ test thực sự đã khám phá những vùng nào.

### Tránh lọc dữ liệu quá mức

Một cách tạo dữ liệu là sinh mọi giá trị rồi dùng điều kiện loại bỏ những trường hợp không hợp lệ. Nếu phần lớn dữ liệu bị loại, số lần thử hữu ích giảm mạnh và test chạy chậm.

Ưu tiên generator tạo dữ liệu hợp lệ ngay từ đầu. Chỉ dùng điều kiện lọc khi ràng buộc khó biểu diễn trực tiếp và tỷ lệ loại bỏ vẫn chấp nhận được.

### Generator phải phản ánh miền thật

Không sinh các tổ hợp không thể tồn tại nếu mục tiêu là kiểm tra quy luật trên miền hợp lệ. Ngược lại, nếu mục tiêu là xác minh hệ thống từ chối dữ liệu sai, phải có generator âm rõ ràng. Ghi nguồn ràng buộc để generator không trở thành một bản sao giả định của sản phẩm.

## 9. Shrinking và phản ví dụ nhỏ nhất

Khi một thuộc tính thất bại, dữ liệu được sinh có thể rất lớn: nhiều dòng hàng, chuỗi dài, nhiều sự kiện hoặc nhiều tham số. Shrinking là quá trình rút gọn phản ví dụ để tìm trường hợp nhỏ hơn nhưng vẫn làm thuộc tính thất bại.

Ví dụ, một test tìm thấy tổng tiền sai với giỏ gồm 18 dòng hàng. Shrinker có thể lần lượt:

- Giảm số dòng hàng.
- Giảm số lượng.
- Giảm giá trị đơn giá.
- Bỏ trường tùy chọn.
- Rút ngắn chuỗi hoặc danh sách.

Cuối cùng, phản ví dụ có thể chỉ còn hai dòng hàng với một giá trị đặc biệt. Trường hợp nhỏ giúp hiểu nguyên nhân và tạo regression dễ đọc.

### Shrinking không phải sửa dữ liệu cho hợp lệ bằng mọi giá

Shrink phải giữ các tiền điều kiện cần thiết để thuộc tính có ý nghĩa. Nếu rút gọn làm dữ liệu rời khỏi miền hợp lệ, kết quả thất bại có thể không còn liên quan.

Ví dụ, khi kiểm tra phân bổ tiền với tổng các phần bằng số tiền nguồn, shrinker cần giữ quan hệ đó nếu đây là tiền điều kiện. Với test âm, shrinker có thể cần giữ đúng ràng buộc đang bị vi phạm.

### Lưu phản ví dụ

Khi test thất bại, lưu:

- Giá trị đầu vào sau khi shrink.
- Seed hoặc mã tái lập của lần chạy.
- Phiên bản mã và thư viện generator.
- Cấu hình và môi trường.
- Chuỗi sự kiện nếu là property có trạng thái.
- Thông báo assertion và bằng chứng liên quan.

Không chỉ lưu seed nếu generator có thể thay đổi theo phiên bản. Với lỗi quan trọng, lưu cả dữ liệu cụ thể đã gây lỗi.

## 10. Property-based testing cho hành vi có trạng thái

Không phải mọi thuộc tính đều kiểm tra một đầu vào độc lập. Một số quy tắc chỉ có ý nghĩa sau chuỗi lệnh hoặc sự kiện.

### Thuộc tính trên chuỗi thao tác

Ví dụ với giỏ hàng:

- Thêm một sản phẩm làm số lượng hoặc tổng tăng theo quy tắc.
- Xóa sản phẩm không liên quan không làm thay đổi các dòng còn lại.
- Thêm rồi xóa cùng một dòng mới tạo phải đưa giỏ về trạng thái tương đương ban đầu nếu không có tác động phụ.
- Tải lại dữ liệu không làm nhân đôi dòng hàng.

Các thuộc tính này cần generator tạo chuỗi lệnh hợp lệ và một mô hình tham chiếu để so sánh trạng thái.

### Mô hình tham chiếu

Một model đơn giản có thể lưu trạng thái kỳ vọng và cập nhật theo từng lệnh:

~~~text
model = emptyCart()
system = createCart()

for command in generatedCommands:
    apply(command, model)
    apply(command, system)
    assert observe(system) == model
~~~

Mô hình tham chiếu cần độc lập đủ mức với implementation. Nếu cả model và hệ thống cùng dùng một hàm tính toán sai, test có thể không phát hiện lỗi.

### Thuộc tính trạng thái sau chuỗi sự kiện

Với thanh toán:

- Không có hai giao dịch thu tiền cho cùng một idempotency key.
- Giao dịch đã hoàn tiền không được ghi nhận hoàn tiền lần hai vượt số tiền đã thu.
- Sự kiện retry không làm mất trạng thái đã xác nhận.
- Đơn bị hủy không được tự chuyển sang giao hàng nếu chính sách cấm.

Generator có thể tạo chuỗi sự kiện gồm yêu cầu, callback thành công, callback lặp, timeout, hủy và đối soát. Chỉ sinh chuỗi hợp lệ nếu đang kiểm tra hành vi bình thường; tạo chuỗi bất thường riêng cho test âm.

### Thời gian và bất đồng bộ

Với property có timeout hoặc thời hạn hội tụ, cần kiểm soát đồng hồ và điều kiện chờ. Tránh dùng sleep tùy ý khiến test không ổn định. Dùng đồng hồ giả lập hoặc cơ chế chờ điều kiện có giới hạn nếu kiến trúc hỗ trợ.

## 11. Oracle: kiểm tra thuộc tính mà không lặp lại lỗi triển khai

Một property chỉ có giá trị nếu cách xác minh độc lập đủ để phát hiện lỗi.

### Oracle bằng công thức miền

Ví dụ, tổng tiền được tính bằng công thức tham chiếu được viết độc lập với hàm tính tổng của sản phẩm.

### Oracle bằng mô hình đơn giản

Ví dụ, mô hình giỏ hàng nhỏ dùng cấu trúc dữ liệu đơn giản để đối chiếu với hệ thống thật.

### Oracle bằng quan hệ biến đổi

Ví dụ, sắp xếp lại dòng hàng không thay đổi tổng tiền nếu thứ tự không có ý nghĩa nghiệp vụ.

### Oracle bằng bất biến lưu trữ

Ví dụ, sau một chuỗi lệnh thanh toán, chỉ có một bản ghi thu tiền thành công cho một idempotency key.

### Tránh thuộc tính vòng tròn

Thuộc tính yếu hoặc vòng tròn có thể luôn đúng mà không chứng minh hành vi:

- Gọi cùng hàm sản phẩm hai lần rồi so sánh kết quả, trong khi hàm sai nhưng ổn định.
- So sánh một giá trị với chính nó.
- Dùng generator chỉ tạo dữ liệu đã thỏa kết quả mà không kiểm tra sản phẩm.
- Viết model tham chiếu bằng cách gọi cùng service hoặc cùng helper với implementation.

Hãy đặt câu hỏi: nếu implementation sai theo một cách cụ thể, thuộc tính này có thất bại không? Nếu câu trả lời là không, cần một oracle hoặc thuộc tính khác.

## 12. Kết hợp thuộc tính với test ví dụ và giá trị biên

Property-based testing không tự động thay thế mọi test thủ công. Một bộ test tốt thường có nhiều lớp:

| Lớp test | Mục tiêu | Ví dụ |
|---|---|---|
| Test ví dụ | Bảo vệ trường hợp nghiệp vụ quan trọng và dễ đọc | Đơn 200.000, giảm 20.000, phí 15.000 |
| Test giá trị biên | Kiểm tra ngưỡng đã biết | Giảm giá bằng subtotal, số lượng bằng giới hạn tối đa |
| Property-based | Kiểm tra quy luật trên nhiều dữ liệu sinh | Tổng tiền luôn theo công thức |
| Test âm | Xác minh dữ liệu vi phạm bị từ chối | RefundAmount lớn hơn capturedAmount |
| Stateful property | Kiểm tra bất biến sau chuỗi thao tác | Retry thanh toán không tạo khoản thu trùng |

### Giữ lại lỗi đã biết dưới dạng ví dụ

Khi property tìm ra một phản ví dụ, hãy thêm test cụ thể cho phản ví dụ đó nếu nó đại diện cho một lỗi đã xác nhận. Điều này giúp:

- Tái hiện lỗi nhanh.
- Bảo vệ hành vi sau khi sửa.
- Giúp người đọc hiểu trường hợp đặc biệt.
- Tránh phụ thuộc hoàn toàn vào việc generator tình cờ tạo lại đúng đầu vào.

### Property không thay thế phân tích yêu cầu

Một thuộc tính tổng quát vẫn có thể sai nếu người thiết kế hiểu sai quy tắc. Ví dụ, giả định tổng tiền không phụ thuộc thứ tự dòng hàng có thể sai nếu chính sách áp dụng ưu đãi cho dòng đầu tiên. Cần xác nhận phạm vi trước khi biến một trực giác thành thuộc tính.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Viết thuộc tính không có nguồn quy tắc | Kiểm thử một giả định chưa được xác nhận | Truy vết tới yêu cầu hoặc bất biến đã duyệt |
| Không xác định miền hợp lệ | Generator tạo dữ liệu ngoài phạm vi | Ghi tiền điều kiện và ràng buộc rõ |
| Generator chỉ tạo dữ liệu đơn giản | Bỏ qua biên và trường hợp hiếm | Ưu tiên biên, cấu trúc lớn/nhỏ và dữ liệu từng gây lỗi |
| Dùng quá nhiều giả định để lọc dữ liệu | Ít đầu vào thực sự được kiểm tra | Tạo generator theo ràng buộc |
| Dùng cùng implementation làm oracle | Lỗi có thể xuất hiện ở cả hai phía | Dùng công thức hoặc model tham chiếu độc lập |
| Áp dụng luật đại số sai miền | Property báo lỗi giả hoặc bỏ sót lỗi | Kiểm tra kiểu, làm tròn, overflow và điều kiện áp dụng |
| Bỏ qua trạng thái trung gian | Bất biến bị kiểm tra sai thời điểm | Ghi rõ bất biến tức thời hay sau hội tụ |
| Không lưu seed và phản ví dụ | Không tái lập được lỗi | Lưu seed, dữ liệu shrink và phiên bản |
| Shrink làm mất tiền điều kiện | Phản ví dụ không còn có ý nghĩa | Bảo toàn miền và constraint cần thiết |
| Chỉ chạy property mà không có test ví dụ | Khó giải thích các quy tắc trọng yếu | Giữ test ví dụ cho trường hợp nghiệp vụ then chốt |
| Tăng số lần sinh nhưng không tăng chất lượng dữ liệu | Chạy lâu mà ít khám phá vùng mới | Cải thiện generator và đo phân bố dữ liệu |

## 14. Mẫu chuyển bất biến thành thuộc tính

### Mẫu đặc tả property

| Trường | Nội dung |
|---|---|
| Property ID | Mã định danh thuộc tính |
| Tên | Quy luật cần bảo vệ |
| Nguồn | Requirement ID, Rule ID hoặc Invariant ID |
| Đối tượng | Giá trị, bản ghi, tập dữ liệu hoặc chuỗi thao tác |
| Miền áp dụng | Điều kiện và phạm vi dữ liệu |
| Tiền điều kiện | Điều phải đúng trước khi đánh giá |
| Mệnh đề | Biểu thức hoặc quan hệ cần kiểm tra |
| Oracle | Cách tính hoặc quan sát kết quả |
| Generator | Cách tạo đầu vào |
| Shrinker | Cách rút gọn phản ví dụ |
| Mức rủi ro | Tác động nếu quy luật bị vi phạm |
| Regression | Test ví dụ được giữ lại sau lỗi đã xác nhận |

### Mẫu test property

~~~text
Property ID:
Tên:
Requirement / Rule / Invariant ID:

Mệnh đề:
Với mọi input thuộc miền D,
Precondition(input) => Property(input)

Miền dữ liệu:
Tiền điều kiện:
Generator:
- Kiểu và miền giá trị:
- Ràng buộc giữa các trường:
- Giá trị biên được ưu tiên:

Oracle:
Expected relation:
Thao tác:
Kết quả quan sát:

Số lần chạy / seed:
Shrinking:
Phản ví dụ:
Regression Test ID:
~~~

### Ma trận truy vết ví dụ

| Requirement / Rule | Property ID | Thuộc tính | Bằng chứng |
|---|---|---|---|
| RULE-CART-01 | PROP-CART-01 | Tổng thanh toán theo subtotal - discount + shipping | Giá trị tổng từ hệ thống và công thức tham chiếu |
| INV-PAY-02 | PROP-PAY-02 | Retry cùng idempotency key không tạo thêm khoản thu | Số giao dịch và trạng thái thanh toán |
| RULE-NORM-01 | PROP-NORM-01 | Chuẩn hóa lặp lại không đổi kết quả | So sánh kết quả sau một và hai lần chuẩn hóa |
| INV-ALLOC-01 | PROP-ALLOC-01 | Tổng phân bổ cộng phần còn lại bằng số tiền nguồn | Tổng các khoản phân bổ và số dư còn lại |

Một yêu cầu có thể tạo nhiều thuộc tính. Một thuộc tính cũng có thể hỗ trợ nhiều test với các generator và cấu hình khác nhau.

## 15. Quy trình thực hành

1. **Đọc quy tắc nguồn:** tìm bất biến, quan hệ hoặc luật áp dụng cho nhiều đầu vào.
2. **Chọn đối tượng:** xác định giá trị, bản ghi, tập dữ liệu hoặc chuỗi thao tác cần kiểm tra.
3. **Xác định miền và tiền điều kiện:** ghi rõ dữ liệu hợp lệ, ngoại lệ và thời điểm bất biến phải đúng.
4. **Viết mệnh đề:** dùng biểu thức có thể đánh giá, không dùng câu mô tả mơ hồ.
5. **Chọn dạng thuộc tính:** bảo toàn, bất biến, lũy đẳng, đảo, đơn điệu, giao hoán, nhất quán hoặc stateful.
6. **Xây generator:** tạo dữ liệu hợp lệ, có trọng số cho biên và có generator âm riêng nếu cần.
7. **Chọn oracle độc lập:** công thức tham chiếu, model, quan hệ biến đổi hoặc bằng chứng lưu trữ.
8. **Chạy và phân tích:** lưu seed, shrink phản ví dụ, xác định nguyên nhân và xác nhận quy tắc.
9. **Tạo regression:** giữ lại ví dụ nhỏ tái hiện lỗi đã xác nhận.
10. **Truy vết:** liên kết Property ID, Requirement ID, Rule ID, Test ID và Risk ID.

## 16. Checklist trước khi duyệt thuộc tính

- [ ] Thuộc tính có nguồn từ yêu cầu, quy tắc hoặc bất biến đã xác nhận.
- [ ] Đối tượng và miền áp dụng được xác định.
- [ ] Tiền điều kiện và ngoại lệ được ghi rõ.
- [ ] Mệnh đề có thể đánh giá đúng/sai.
- [ ] Thuộc tính đúng với kiểu dữ liệu, độ chính xác và quy tắc làm tròn.
- [ ] Thời điểm kiểm tra bất biến được xác định.
- [ ] Generator tạo dữ liệu hợp lệ theo constraint.
- [ ] Giá trị biên và dữ liệu từng gây lỗi được ưu tiên.
- [ ] Test âm có generator hoặc chiến lược riêng nếu cần.
- [ ] Oracle độc lập đủ để phát hiện lỗi của implementation.
- [ ] Shrinker giữ các tiền điều kiện cần thiết.
- [ ] Seed và phản ví dụ được lưu để tái lập.
- [ ] Lỗi đã xác nhận có test hồi quy cụ thể.
- [ ] Property được kết hợp với test ví dụ và giá trị biên khi phù hợp.
- [ ] Property ID liên kết với yêu cầu, quy tắc và rủi ro.

## Kết luận

Chuyển bất biến hoặc quy luật miền thành thuộc tính bắt đầu bằng việc xác định đúng quy tắc, đối tượng, miền dữ liệu và thời điểm áp dụng. Mệnh đề phải có thể kiểm tra, generator phải tạo đầu vào có ý nghĩa và oracle phải đủ độc lập để phát hiện lỗi. Khi kết hợp các thuộc tính bảo toàn, lũy đẳng, đảo, đơn điệu hoặc nhất quán với shrinking, dữ liệu tái lập, test ví dụ và truy vết, nhóm có thể kiểm tra nhiều trường hợp hơn mà vẫn giữ expected result dựa trên quy tắc nghiệp vụ.
