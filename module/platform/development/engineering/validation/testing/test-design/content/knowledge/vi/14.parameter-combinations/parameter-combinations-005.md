# Ràng buộc loại bỏ tổ hợp không hợp lệ

Trong **VALIDATION_TESTING_TEST_DESIGN**, khi một test case có nhiều tham số, không phải mọi tổ hợp giá trị đều có ý nghĩa hoặc được phép theo nghiệp vụ. Một số tổ hợp vi phạm điều kiện phụ thuộc, vượt giới hạn chung hoặc kết hợp những lựa chọn loại trừ nhau. Nếu tạo dữ liệu kiểm thử mà không xét các ràng buộc này, nhóm có thể mất thời gian chạy những trường hợp không thể xảy ra, tạo expected result sai hoặc vô tình bỏ qua lỗi xác thực tổ hợp.

Ràng buộc (constraint) mô tả điều kiện mà một tổ hợp tham số phải thỏa mãn hoặc bị cấm. Khi thiết kế bộ test, cần dùng ràng buộc để xác định miền tổ hợp hợp lệ, loại các tổ hợp không thể xảy ra khỏi bộ dữ liệu kiểm thử thông thường và tạo các test âm có chủ đích để xác minh hệ thống từ chối dữ liệu vi phạm. Hai mục tiêu này khác nhau: bộ dữ liệu dùng để kiểm tra hành vi hợp lệ cần tuân thủ ràng buộc; còn test âm cần cố ý vi phạm đúng một hoặc một nhóm ràng buộc để kiểm tra cơ chế bảo vệ.

Sau bài học, người học có thể:

- Nhận diện các loại ràng buộc giữa tham số.
- Mô hình hóa miền tổ hợp hợp lệ bằng điều kiện rõ ràng.
- Phân biệt tổ hợp hợp lệ, tổ hợp không khả thi và tổ hợp không hợp lệ cần được từ chối.
- Loại tổ hợp vi phạm ràng buộc khỏi tập dữ liệu dùng cho kiểm thử luồng hợp lệ.
- Tạo test âm có chủ đích để xác minh hệ thống phát hiện vi phạm.
- Áp dụng ràng buộc khi chọn tổ hợp pairwise hoặc các kỹ thuật bao phủ tham số.
- Ghi expected result, lý do loại trừ và khả năng truy vết cho từng tổ hợp.

## 1. Tổ hợp tham số và miền hợp lệ

Một test case có thể nhận nhiều tham số như loại tài khoản, phương thức thanh toán, khu vực, số lượng, ngày bắt đầu và ngày kết thúc. Nếu mỗi tham số có nhiều giá trị, số tổ hợp tăng nhanh.

Giả sử một yêu cầu đặt dịch vụ có ba tham số:

- **accountType:** BASIC hoặc PREMIUM.
- **deliveryMethod:** STANDARD hoặc EXPRESS.
- **region:** CITY hoặc REMOTE.

Nếu coi các tham số độc lập, có \(2 \times 2 \times 2 = 8\) tổ hợp. Nhưng nếu EXPRESS chỉ được hỗ trợ trong CITY, một số tổ hợp phải bị loại khỏi miền hợp lệ.

### Tập tích và tập tổ hợp hợp lệ

Gọi mỗi tham số có một miền giá trị riêng:

~~~text
A = {BASIC, PREMIUM}
M = {STANDARD, EXPRESS}
R = {CITY, REMOTE}
~~~

Tập tích chứa tất cả tổ hợp có thể ghép từ các miền:

~~~text
P = A × M × R
~~~

Ràng buộc xác định tập con hợp lệ:

~~~text
Valid = {x thuộc P | Constraint(x) = true}
~~~

Với quy tắc EXPRESS chỉ được dùng ở CITY:

~~~text
deliveryMethod = EXPRESS => region = CITY
~~~

Các tổ hợp BASIC/EXPRESS/REMOTE và PREMIUM/EXPRESS/REMOTE không thuộc tập hợp lệ. Chúng không nên xuất hiện trong bộ test luồng đặt dịch vụ hợp lệ. Tuy nhiên, chúng có thể được dùng làm đầu vào cho test âm nếu API hoặc hệ thống có thể nhận các giá trị này và phải từ chối đúng cách.

### Vì sao phải phân biệt các loại tổ hợp?

- **Tổ hợp hợp lệ:** thỏa mãn mọi ràng buộc và có thể dùng để kiểm tra luồng nghiệp vụ bình thường.
- **Tổ hợp không khả thi:** không thể được tạo ra trong phạm vi hoặc tầng đang kiểm thử, ví dụ giao diện không cung cấp lựa chọn đó. Cần xác định liệu API hoặc dữ liệu nhập khác có thể tạo ra nó không.
- **Tổ hợp không hợp lệ:** có thể được gửi tới hệ thống nhưng vi phạm hợp đồng hoặc quy tắc; hệ thống cần từ chối hoặc xử lý theo chính sách.
- **Tổ hợp chưa xác định:** yêu cầu chưa nói rõ có được phép hay không; cần làm rõ trước khi kết luận hoặc dùng làm expected.

Không nên gộp “không khả thi” và “không hợp lệ”. Một tổ hợp không thể chọn qua giao diện vẫn có thể được gửi trực tiếp tới API. Nếu API là ranh giới tin cậy, nó phải xác thực lại ràng buộc.

## 2. Các loại ràng buộc thường gặp

Ràng buộc có thể áp dụng cho một tham số hoặc kết hợp nhiều tham số.

### Ràng buộc miền giá trị

Giới hạn một tham số trong tập hoặc khoảng cho phép:

~~~text
1 <= quantity <= 100
accountType in {BASIC, PREMIUM}
~~~

Ràng buộc này loại các giá trị ngoài miền. Với số hoặc ngày, cần xác định rõ biên có được bao gồm hay không.

### Ràng buộc phụ thuộc

Giá trị của một tham số phụ thuộc vào tham số khác:

~~~text
deliveryMethod = EXPRESS => region = CITY
customerType = BUSINESS => taxId is present
~~~

Khi điều kiện bên trái đúng, điều kiện bên phải phải thỏa mãn. Nếu điều kiện bên trái sai, ràng buộc không nhất thiết áp đặt điều kiện bên phải.

### Ràng buộc loại trừ lẫn nhau

Hai lựa chọn không thể cùng xuất hiện. Ví dụ, không cho phép đồng thời áp dụng hai mã ưu đãi thuộc cùng nhóm loại trừ. Với một trường chỉ nhận một giá trị, việc chọn cả CASH và CARD thường không biểu diễn được trong dữ liệu chuẩn. Nhưng nếu hệ thống nhận danh sách phương thức hoặc nhiều nguồn thanh toán, cần kiểm tra rõ liệu phối hợp có được phép không.

### Ràng buộc tổng hoặc giới hạn tài nguyên

Nhiều tham số cùng tiêu thụ một giới hạn:

~~~text
adultCount + childCount <= capacity
itemA + itemB + itemC <= 100
refundAmount <= capturedAmount
~~~

Mỗi giá trị có thể hợp lệ riêng lẻ nhưng tổng có thể vượt giới hạn. Vì vậy, chỉ kiểm tra miền của từng tham số là chưa đủ.

### Ràng buộc tỷ lệ hoặc quan hệ số học

Một tham số phải phù hợp với tham số khác theo tỷ lệ hoặc công thức:

~~~text
childCount <= adultCount * 2
discountAmount <= subtotal
endTime - startTime <= 30 days
~~~

Các quan hệ này thường tạo biên kết hợp. Test cần kiểm tra phía dưới, đúng tại và phía trên ranh giới theo độ chính xác và đơn vị của dữ liệu.

### Ràng buộc điều kiện

Một tham số chỉ bắt buộc hoặc chỉ có ý nghĩa khi điều kiện khác đúng:

~~~text
deliveryMethod = HOME_DELIVERY => deliveryAddress is present
refundAmount > 1000000 => approvalId is present
accountType = BUSINESS => taxId is present
~~~

Nếu điều kiện không được kích hoạt, trường phụ thuộc có thể được bỏ qua hoặc phải vắng mặt theo hợp đồng. Cần ghi rõ hành vi cho cả hai nhánh.

### Ràng buộc loại trừ theo trạng thái

Một số tổ hợp chỉ hợp lệ ở trạng thái nhất định:

~~~text
orderStatus = CANCELLED => deliveryStatus != IN_TRANSIT
paymentStatus = REFUNDED => refundAmount <= capturedAmount
~~~

Ràng buộc này thường gắn với mô hình chuyển trạng thái. Cần xác định nó là bất biến tức thời hay chỉ phải đúng sau khi quy trình bất đồng bộ hoàn tất.

## 3. Viết ràng buộc rõ ràng và có thể kiểm tra

Một ràng buộc tốt cần mô tả:

1. Tham số nào liên quan.
2. Điều kiện hoặc biểu thức phải đúng.
3. Phạm vi áp dụng.
4. Giá trị biên và cách xử lý tại biên.
5. Hành vi khi vi phạm.
6. Nguồn yêu cầu hoặc quy tắc.

Ví dụ chưa rõ:

“Giao nhanh chỉ áp dụng ở khu vực phù hợp.”

Ví dụ rõ:

“Khi deliveryMethod = EXPRESS, region phải bằng CITY. Nếu yêu cầu EXPRESS có region khác CITY, API từ chối với mã lỗi theo hợp đồng và không tạo đơn giao hàng.”

### Dùng biểu thức có thể đọc

Có thể biểu diễn ràng buộc bằng ngôn ngữ tự nhiên, bảng, biểu thức logic hoặc mã giả. Dù chọn cách nào, người làm nghiệp vụ và kỹ thuật cần hiểu cùng một ý nghĩa.

Một số toán tử thường gặp:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| = | Bằng | region = CITY |
| != | Khác | status != CANCELLED |
| in | Thuộc tập | role in {ADMIN, REVIEWER} |
| and | Đồng thời đúng | A > 0 and B > 0 |
| or | Ít nhất một điều kiện đúng | CARD or BANK_TRANSFER |
| => | Kéo theo | EXPRESS => CITY |
| <=, >= | Giới hạn bao gồm biên | quantity <= 100 |
| xor | Chính xác một điều kiện đúng | Chọn một trong hai nguồn theo chính sách |

Không dùng ký hiệu mơ hồ nếu đội dự án chưa thống nhất cách hiểu. Ví dụ, “A/B” có thể mang nghĩa lựa chọn một trong hai hoặc cả hai; hãy viết rõ.

### Ràng buộc phải có phạm vi

Một quy tắc có thể chỉ áp dụng cho loại đơn, phiên bản API hoặc vai trò nhất định. Ví dụ, “EXPRESS chỉ hỗ trợ ở CITY” có thể chỉ đúng với đơn hàng tiêu chuẩn, không đúng với đơn hàng nội bộ hoặc phiên bản dịch vụ khác.

Ghi rõ phạm vi để tránh áp dụng quá rộng và loại nhầm các tổ hợp hợp lệ.

## 4. Quy trình loại bỏ tổ hợp không hợp lệ

### Bước 1: Liệt kê tham số và miền giá trị

Với mỗi tham số, ghi tên, kiểu, giá trị hoặc khoảng hợp lệ, đơn vị và nguồn. Phân biệt giá trị người dùng nhập với giá trị hệ thống tính hoặc suy ra.

### Bước 2: Liệt kê tất cả ràng buộc

Ghi ràng buộc miền, phụ thuộc, loại trừ, tổng, tỷ lệ, điều kiện và trạng thái. Nếu có thứ tự ưu tiên giữa các quy tắc, ghi rõ.

### Bước 3: Tạo tập tổ hợp ứng viên

Liệt kê toàn bộ tổ hợp nếu quy mô nhỏ. Nếu quy mô lớn, dùng công cụ tạo tổ hợp hoặc kỹ thuật bao phủ để tạo tập ứng viên. Chưa vội coi các tổ hợp này là test hợp lệ.

### Bước 4: Đánh giá từng tổ hợp theo ràng buộc

Với mỗi tổ hợp:

- Nếu thỏa tất cả ràng buộc, giữ trong tập hợp lệ.
- Nếu vi phạm ràng buộc, phân loại lý do và quyết định có cần test âm không.
- Nếu không thể xuất hiện trong tầng đang kiểm thử, ghi rõ lý do và ranh giới.
- Nếu yêu cầu chưa xác định, đánh dấu cần làm rõ thay vì tự chọn kết quả.

### Bước 5: Tạo bộ test luồng hợp lệ

Chỉ dùng các tổ hợp thỏa mọi ràng buộc để kiểm tra hành vi bình thường, bao phủ tham số và luồng nghiệp vụ hợp lệ.

### Bước 6: Tạo test âm riêng

Chọn các tổ hợp vi phạm ràng buộc quan trọng để xác minh hệ thống từ chối an toàn. Ưu tiên vi phạm một ràng buộc mỗi lần để biết hệ thống đã phát hiện đúng nguyên nhân. Có thể thêm test vi phạm nhiều ràng buộc nếu cần kiểm tra thứ tự hoặc tổng hợp lỗi.

### Bước 7: Rà soát biên và tương tác

Với ràng buộc số học hoặc thời gian, kiểm tra sát dưới, đúng tại và sát trên. Với ràng buộc phụ thuộc, kiểm tra cả hai nhánh điều kiện. Với nhiều ràng buộc cùng tác động, kiểm tra giao điểm có rủi ro cao.

### Bước 8: Gắn truy vết

Mỗi ràng buộc có mã định danh và liên kết tới test case. Ghi rõ tổ hợp nào được giữ, tổ hợp nào bị loại và lý do. Điều này giúp cập nhật bộ test khi quy tắc thay đổi.

## 5. Ví dụ: ràng buộc giữa loại tài khoản, khu vực và phương thức giao

Giả sử dịch vụ có các tham số:

- accountType: BASIC hoặc PREMIUM.
- region: CITY hoặc REMOTE.
- deliveryMethod: STANDARD hoặc EXPRESS.

Chính sách minh họa:

- STANDARD được hỗ trợ ở cả CITY và REMOTE.
- EXPRESS chỉ được hỗ trợ ở CITY.
- Tài khoản BASIC không được chọn EXPRESS.
- Tài khoản PREMIUM được chọn EXPRESS nếu khu vực là CITY.

### Biểu diễn ràng buộc

~~~text
C1: deliveryMethod = STANDARD
    OR (deliveryMethod = EXPRESS AND region = CITY AND accountType = PREMIUM)
~~~

Có thể tách thành các điều kiện dễ đọc:

~~~text
deliveryMethod = EXPRESS => region = CITY
deliveryMethod = EXPRESS => accountType = PREMIUM
~~~

### Tập tổ hợp ứng viên

Có 2 × 2 × 2 = 8 tổ hợp lý thuyết:

| Rule | accountType | region | deliveryMethod | Hợp lệ? | Lý do |
|---|---|---|---|---|---|
| CMB-01 | BASIC | CITY | STANDARD | Có | STANDARD được hỗ trợ ở CITY |
| CMB-02 | BASIC | REMOTE | STANDARD | Có | STANDARD được hỗ trợ ở REMOTE |
| CMB-03 | PREMIUM | CITY | STANDARD | Có | STANDARD được hỗ trợ ở CITY |
| CMB-04 | PREMIUM | REMOTE | STANDARD | Có | STANDARD được hỗ trợ ở REMOTE |
| CMB-05 | BASIC | CITY | EXPRESS | Không | BASIC không được dùng EXPRESS |
| CMB-06 | BASIC | REMOTE | EXPRESS | Không | BASIC không được dùng EXPRESS và REMOTE không hỗ trợ EXPRESS |
| CMB-07 | PREMIUM | CITY | EXPRESS | Có | Thỏa cả hai điều kiện EXPRESS |
| CMB-08 | PREMIUM | REMOTE | EXPRESS | Không | REMOTE không hỗ trợ EXPRESS |

Tập hợp lệ gồm CMB-01, CMB-02, CMB-03, CMB-04 và CMB-07. Các tổ hợp còn lại được loại khỏi bộ test luồng hợp lệ.

### Bộ test cho tổ hợp hợp lệ

| Test ID | Rule | Đầu vào | Expected result |
|---|---|---|---|
| TC-CMB-01 | CMB-01 | BASIC, CITY, STANDARD | Chấp nhận yêu cầu và tính phí STANDARD |
| TC-CMB-02 | CMB-02 | BASIC, REMOTE, STANDARD | Chấp nhận nếu các điều kiện giao tiêu chuẩn khác hợp lệ |
| TC-CMB-03 | CMB-03 | PREMIUM, CITY, STANDARD | Chấp nhận yêu cầu giao tiêu chuẩn |
| TC-CMB-04 | CMB-04 | PREMIUM, REMOTE, STANDARD | Chấp nhận yêu cầu giao tiêu chuẩn |
| TC-CMB-05 | CMB-07 | PREMIUM, CITY, EXPRESS | Chấp nhận yêu cầu giao nhanh |

Các expected về mức phí và thời gian cần lấy từ bảng giá hoặc hợp đồng đã được xác nhận. Không suy ra mức phí chỉ từ tên phương thức giao.

### Test âm cho tổ hợp vi phạm

| Test ID | Tổ hợp | Ràng buộc vi phạm | Expected result |
|---|---|---|---|
| TC-CMB-NEG-01 | BASIC, CITY, EXPRESS | BASIC không được dùng EXPRESS | Từ chối phương thức giao; không tạo yêu cầu giao nhanh |
| TC-CMB-NEG-02 | PREMIUM, REMOTE, EXPRESS | EXPRESS chỉ hỗ trợ ở CITY | Từ chối do khu vực không hỗ trợ |

Với BASIC/REMOTE/EXPRESS, hai ràng buộc cùng bị vi phạm. Nếu mục tiêu là kiểm tra từng lý do riêng, TC-CMB-NEG-01 và một test PREMIUM/REMOTE/EXPRESS đã giúp cô lập hai điều kiện. Nếu hợp đồng yêu cầu trả tất cả lỗi, bổ sung một test xác minh cả hai vi phạm được báo cáo.

## 6. Ví dụ: giới hạn tổng và phụ thuộc giữa các số lượng

Giả sử một sự kiện cho phép đăng ký người lớn và trẻ em:

- adultCount là số nguyên từ 1 đến 80.
- childCount là số nguyên từ 0 đến 60.
- Tổng số người không vượt quá 100.
- Số trẻ em không vượt quá hai lần số người lớn.

Các ràng buộc:

~~~text
1 <= adultCount <= 80
0 <= childCount <= 60
adultCount + childCount <= 100
childCount <= 2 * adultCount
~~~

Một số tổ hợp:

| Test ID | adultCount | childCount | Kiểm tra | Expected |
|---|---:|---:|---|---|
| TC-CAP-01 | 40 | 30 | Điểm hợp lệ bên trong miền | Chấp nhận |
| TC-CAP-02 | 50 | 51 | Tổng 101 vượt sức chứa, các giới hạn riêng vẫn hợp lệ | Từ chối do vượt tổng |
| TC-CAP-03 | 20 | 41 | Vượt tỷ lệ trẻ em tối đa 40 | Từ chối do vi phạm tỷ lệ |
| TC-CAP-04 | 80 | 20 | adultCount đúng biên 80 và tổng đúng 100 | Chấp nhận |
| TC-CAP-05 | 31 | 61 | childCount vượt giới hạn riêng 60, tổng và tỷ lệ vẫn hợp lệ | Từ chối do vượt miền childCount |
| TC-CAP-06 | 1 | 0 | adultCount và childCount đúng biên dưới | Chấp nhận |

TC-CAP-02 chỉ vi phạm giới hạn tổng: cả adultCount và childCount đều nằm trong miền riêng, đồng thời tỷ lệ trẻ em vẫn hợp lệ. TC-CAP-03 chỉ vi phạm tỷ lệ; tổng và giới hạn riêng vẫn hợp lệ. TC-CAP-05 chỉ vi phạm giới hạn riêng của childCount; tổng và tỷ lệ vẫn hợp lệ. Việc cô lập ràng buộc giúp xác định hệ thống từ chối đúng nguyên nhân.

Nếu một test gửi adultCount = 81 và childCount = 61, nó vi phạm nhiều ràng buộc cùng lúc. Test đó có thể dùng để kiểm tra tổng hợp lỗi, nhưng không thể thay thế các test cô lập từng điều kiện.

### Kiểm tra biên kết hợp

Với adultCount + childCount <= 100, giữ adultCount = 40:

| Test ID | adultCount | childCount | Tổng | Expected |
|---|---:|---:|---:|---|
| TC-CAP-BOUND-01 | 39 | 60 | 99 | Chấp nhận |
| TC-CAP-BOUND-02 | 40 | 60 | 100 | Chấp nhận đúng biên |
| TC-CAP-BOUND-03 | 41 | 60 | 101 | Từ chối do vượt sức chứa |

Với childCount <= 2 * adultCount, giữ adultCount = 20:

| Test ID | adultCount | childCount | Quan hệ | Expected |
|---|---:|---:|---|---|
| TC-CAP-BOUND-04 | 20 | 39 | 39 < 40 | Chấp nhận nếu các điều kiện khác đúng |
| TC-CAP-BOUND-05 | 20 | 40 | 40 = 2 × 20 | Chấp nhận đúng biên |
| TC-CAP-03 | 20 | 41 | 41 > 40 | Từ chối do vượt tỷ lệ |

Những test này kiểm tra các ràng buộc kết hợp, không chỉ miền riêng của từng trường.

## 7. Ràng buộc điều kiện và trường bắt buộc có điều kiện

Một trường có thể chỉ bắt buộc khi tham số khác mang một giá trị nhất định. Đây là dạng ràng buộc thường gặp trong JSON, XML, API và biểu mẫu.

Ví dụ:

~~~text
deliveryMethod = HOME_DELIVERY => deliveryAddress is present
deliveryMethod = PICKUP => deliveryAddress may be absent
~~~

Các trường hợp cần kiểm tra:

| Test ID | deliveryMethod | deliveryAddress | Expected |
|---|---|---|---|
| TC-DEP-01 | HOME_DELIVERY | Địa chỉ hợp lệ | Chấp nhận |
| TC-DEP-02 | HOME_DELIVERY | Thiếu | Từ chối vì thiếu trường bắt buộc có điều kiện |
| TC-DEP-03 | HOME_DELIVERY | Rỗng | Từ chối nếu địa chỉ phải có nội dung |
| TC-DEP-04 | PICKUP | Thiếu | Chấp nhận nếu địa chỉ không áp dụng |
| TC-DEP-05 | PICKUP | Có địa chỉ | Xử lý theo hợp đồng: bỏ qua, lưu tham khảo hoặc từ chối |

TC-DEP-05 cần được đặc tả rõ. Có hệ thống bỏ qua địa chỉ khi nhận tại điểm lấy hàng; hệ thống khác vẫn lưu địa chỉ phụ. Không tự đặt expected khi yêu cầu chưa nói.

### Ràng buộc hai chiều

Một số quy tắc cần cả hai chiều:

~~~text
deliveryMethod = HOME_DELIVERY => address is present
deliveryMethod = PICKUP => pickupLocation is present
~~~

Nếu chọn HOME_DELIVERY mà gửi pickupLocation, hoặc chọn PICKUP mà gửi address, hợp đồng cần quy định trường không liên quan được phép xuất hiện hay không. Chỉ yêu cầu trường đúng xuất hiện chưa đủ để xác định hành vi với trường dư.

### Trường phụ thuộc nhiều điều kiện

Ví dụ, approvalId bắt buộc khi:

- số tiền hoàn vượt 1.000.000 VND; hoặc
- tài khoản thuộc nhóm cần kiểm soát bổ sung.

Có thể biểu diễn:

~~~text
(refundAmount > 1000000 OR accountType = HIGH_CONTROL)
    => approvalId is present
~~~

Test cần bao phủ cả nhánh số tiền vượt ngưỡng, nhánh loại tài khoản đặc biệt và trường hợp không nhánh nào kích hoạt. Bổ sung giá trị ngay dưới, đúng tại và ngay trên ngưỡng nếu toán tử được quy định.

## 8. Ràng buộc khi tạo bộ test pairwise hoặc tổ hợp

Pairwise là kỹ thuật chọn các tổ hợp sao cho mọi cặp giá trị giữa các tham số được xuất hiện ít nhất một lần. Khi có ràng buộc, không phải mọi cặp hoặc tổ hợp đều hợp lệ.

### Vì sao không thể dùng pairwise không ràng buộc?

Nếu công cụ tạo pairwise sinh ra BASIC/REMOTE/EXPRESS trong ví dụ giao hàng, bộ test sẽ chứa một tổ hợp vi phạm chính sách. Chạy nó như test luồng hợp lệ sẽ dẫn đến expected không nhất quán hoặc thất bại giả.

Quy trình đúng:

1. Xác định miền giá trị của từng tham số.
2. Mô hình hóa ràng buộc.
3. Chỉ sinh các tổ hợp thỏa ràng buộc cho bộ test hợp lệ.
4. Kiểm tra các cặp giá trị có thể xuất hiện trong miền hợp lệ.
5. Ghi các cặp bị loại vì không thể cùng xuất hiện.
6. Bổ sung test âm riêng để xác minh các ràng buộc quan trọng được thực thi.

### Pairwise có ràng buộc

Trong constrained pairwise, bộ tạo test chỉ chọn các tổ hợp thỏa mọi constraint. Mục tiêu là bao phủ các cặp khả thi, không phải ép tạo ra các cặp không thể xảy ra.

Ví dụ, nếu EXPRESS luôn đòi hỏi PREMIUM và CITY, cặp BASIC/EXPRESS không phải cặp hợp lệ cần xuất hiện trong bộ luồng bình thường. Nhưng nó vẫn có thể là test âm cho API.

### Pairwise không bảo đảm mọi lỗi tương tác

Ràng buộc tổng, tỷ lệ, điều kiện ba tham số hoặc chính sách có thứ tự ưu tiên có thể tạo lỗi chỉ xuất hiện ở tổ hợp ba hoặc nhiều giá trị. Pairwise không bảo đảm phát hiện chúng.

Với rủi ro cao, cần bổ sung:

- Tổ hợp ba chiều hoặc toàn bộ tổ hợp trong phạm vi nhỏ.
- Biên của các quan hệ giữa nhiều tham số.
- Giao điểm giữa ràng buộc.
- Tổ hợp sự kiện hoặc trạng thái có hậu quả lớn.
- Test âm vi phạm từng constraint.

### Không dùng constraint để che giấu lỗi hệ thống

Constraint trong bộ tạo dữ liệu chỉ kiểm soát dữ liệu test được sinh. Nó không chứng minh hệ thống thực thi constraint đúng. Nếu mọi dữ liệu test đều bị lọc trước khi gửi, hệ thống có thể chưa từng được thử với đầu vào sai.

Vì vậy, cần hai bộ mục tiêu riêng:

- Bộ test hợp lệ: chỉ dùng tổ hợp thỏa ràng buộc để xác minh hành vi bình thường.
- Bộ test âm: cố ý gửi tổ hợp vi phạm để xác minh hệ thống từ chối an toàn.

## 9. Ràng buộc trong dữ liệu kiểm thử được tạo tự động

Khi dùng data generator, property-based testing hoặc công cụ tạo tổ hợp, constraint có thể giúp sinh dữ liệu hợp lệ một cách có kiểm soát.

### Bộ sinh dữ liệu hợp lệ

Một bộ sinh có thể:

1. Chọn accountType.
2. Chọn region.
3. Nếu accountType = BASIC, chỉ chọn STANDARD.
4. Nếu accountType = PREMIUM và region = CITY, có thể chọn STANDARD hoặc EXPRESS.
5. Nếu accountType = PREMIUM và region = REMOTE, chỉ chọn STANDARD.

Cách sinh theo điều kiện tránh tạo tổ hợp không hợp lệ trong test luồng bình thường.

### Bộ sinh dữ liệu âm

Một bộ sinh khác có thể tạo đầu vào vi phạm có chủ đích:

- Chọn BASIC + EXPRESS.
- Chọn PREMIUM + REMOTE + EXPRESS.
- Gửi giá trị enum không hỗ trợ.
- Bỏ trường bắt buộc có điều kiện.

Sau khi gửi, kiểm tra hệ thống từ chối với lỗi phù hợp và không tạo dữ liệu một phần.

### Giữ lại seed và dữ liệu tái lập

Nếu dữ liệu được tạo ngẫu nhiên, lưu seed hoặc toàn bộ đầu vào đã sinh khi test thất bại. Nhờ đó có thể tái lập lỗi. Chỉ lưu seed có thể chưa đủ nếu thuật toán sinh, phiên bản thư viện hoặc cấu hình thay đổi; với lỗi quan trọng, lưu cả payload thực tế.

### Không để bộ sinh tự xác định expected

Bộ sinh chỉ tạo đầu vào theo constraint. Expected result vẫn phải dựa trên quy tắc hoặc oracle độc lập. Không lấy việc “bộ sinh chấp nhận dữ liệu” làm bằng chứng rằng sản phẩm phải chấp nhận dữ liệu đó.

## 10. Xác định hành vi khi vi phạm ràng buộc

Một tổ hợp vi phạm constraint có thể được hệ thống xử lý theo nhiều cách:

- Từ chối toàn bộ yêu cầu.
- Trả lỗi chỉ rõ tham số và ràng buộc.
- Bỏ qua một tùy chọn không bắt buộc nếu hợp đồng cho phép.
- Điều chỉnh hoặc chuẩn hóa dữ liệu nếu quy tắc cho phép.
- Đưa yêu cầu vào trạng thái chờ xác minh.

Test phải dựa trên hành vi đã được xác nhận. Không tự giả định hệ thống sẽ tự sửa đầu vào.

### Từ chối an toàn

Với yêu cầu bị từ chối, expected có thể gồm:

- Mã lỗi hoặc loại lỗi đúng theo hợp đồng.
- Đường dẫn trường hoặc mã constraint bị vi phạm.
- Không tạo đơn, giao dịch hoặc bản ghi nghiệp vụ.
- Không thay đổi số dư, tồn kho hoặc trạng thái hiện có.
- Ghi log hoặc audit event theo chính sách.

Không phải hệ thống nào cũng trả chi tiết constraint cho người dùng. Nếu thông tin có thể nhạy cảm, phản hồi công khai có thể tổng quát trong khi log nội bộ ghi nguyên nhân chi tiết. Test cần kiểm tra đúng ranh giới thông tin.

### Khi nhiều constraint cùng vi phạm

Nếu một tổ hợp vi phạm nhiều ràng buộc, hệ thống có thể:

- Trả lỗi đầu tiên theo thứ tự ưu tiên.
- Trả danh sách tất cả lỗi.
- Trả một lỗi tổng quát.

Đây là hành vi hợp đồng. Hãy có test riêng để xác minh nếu thứ tự hoặc tập lỗi là quan trọng. Để kiểm tra từng constraint, ưu tiên các test chỉ vi phạm một điều kiện mỗi lần.

## 11. Quản lý constraint thay đổi theo phiên bản

Ràng buộc có thể thay đổi theo phiên bản API, chính sách, thị trường hoặc loại khách hàng. Khi constraint đổi, bộ test hợp lệ và bộ test âm đều có thể bị ảnh hưởng.

Ví dụ, phiên bản 1 chỉ cho EXPRESS ở CITY; phiên bản 2 bổ sung PREMIUM ở SUBURB. Khi đó:

- Tổ hợp PREMIUM/SUBURB/EXPRESS chuyển từ không hợp lệ sang hợp lệ.
- Bộ sinh dữ liệu cần cập nhật.
- Test âm cũ phải được sửa hoặc gắn rõ với phiên bản 1.
- Bộ test hợp lệ phiên bản 2 cần bổ sung tổ hợp mới.
- Các consumer cũ cần được kiểm tra tương thích nếu còn hỗ trợ.

Mỗi constraint nên có nguồn, phiên bản áp dụng, ngày hiệu lực và chủ sở hữu. Không dùng một bộ ràng buộc chung cho nhiều phiên bản nếu chính sách khác nhau.

## 12. Mẫu ghi nhận ràng buộc và tổ hợp

Có thể dùng bảng sau để quản lý:

| Trường | Nội dung |
|---|---|
| Constraint ID | Mã định danh duy nhất |
| Tên | Mô tả ngắn ràng buộc |
| Tham số liên quan | Các trường hoặc lựa chọn tham gia |
| Biểu thức | Điều kiện logic hoặc toán học |
| Phạm vi | Loại giao dịch, phiên bản, vai trò hoặc trạng thái |
| Nguồn | Requirement ID, Rule ID và phiên bản |
| Hành vi khi vi phạm | Từ chối, chuẩn hóa, chờ xác minh hoặc xử lý khác |
| Test hợp lệ | Các test sử dụng tổ hợp thỏa constraint |
| Test âm | Các test cố ý vi phạm constraint |
| Lý do loại trừ | Tổ hợp không khả thi hoặc ngoài phạm vi |

Mẫu test case:

~~~text
Test ID:
Tên:
Mục tiêu:
Constraint ID:
Requirement / Rule / Risk ID:
Phiên bản hợp đồng:

Tham số:
- Parameter A:
- Parameter B:
- Parameter C:

Tổ hợp:
- Giá trị:
- Hợp lệ hay vi phạm:
- Constraint được kiểm tra:

Tiền điều kiện:
Thao tác:
1.
2.

Expected result:
- Chấp nhận hoặc từ chối:
- Mã lỗi / lý do:
- Trạng thái dữ liệu:
- Tác động không được xảy ra:

Ghi chú về seed hoặc nguồn dữ liệu:
~~~

### Ma trận truy vết

| Constraint ID | Tổ hợp hợp lệ | Test hợp lệ | Tổ hợp vi phạm | Test âm |
|---|---|---|---|---|
| C-DEL-01: EXPRESS cần CITY | PREMIUM/CITY/EXPRESS | TC-CMB-05 | PREMIUM/REMOTE/EXPRESS | TC-CMB-NEG-02 |
| C-DEL-02: BASIC không dùng EXPRESS | BASIC/CITY/STANDARD | TC-CMB-01 | BASIC/CITY/EXPRESS | TC-CMB-NEG-01 |
| C-CAP-01: Tổng không quá 100 | 40 + 60 | TC-CAP-BOUND-02 | 41 + 60 | TC-CAP-BOUND-03 |
| C-CAP-02: Trẻ em không quá 2 lần người lớn | 20 + 40 | TC-CAP-BOUND-05 | 20 + 41 | TC-CAP-03 |

Một constraint có thể cần nhiều test cho các giá trị biên hoặc nhánh điều kiện. Ma trận này là điểm bắt đầu để kiểm tra tính bao phủ, không phải giới hạn số test.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Tạo mọi tổ hợp mà không xét constraint | Có nhiều test vô nghĩa hoặc expected sai | Lọc theo miền hợp lệ trước khi tạo bộ test luồng bình thường |
| Loại tổ hợp vi phạm khỏi mọi bộ test | Không kiểm tra hệ thống có từ chối đúng không | Tạo test âm riêng cho constraint quan trọng |
| Coi tổ hợp không thể chọn qua UI là không thể gửi tới API | Bỏ sót lỗ hổng ở ranh giới dịch vụ | Kiểm tra constraint ở tầng nhận dữ liệu |
| Viết constraint bằng câu mơ hồ | Người tạo dữ liệu và người review hiểu khác nhau | Dùng biểu thức hoặc điều kiện có thể đánh giá |
| Không ghi phạm vi áp dụng | Loại nhầm tổ hợp hợp lệ ở phiên bản hoặc loại giao dịch khác | Gắn constraint với phiên bản và ngữ cảnh |
| Chỉ kiểm tra từng tham số riêng | Bỏ sót tổng, tỷ lệ hoặc phụ thuộc | Kiểm tra quan hệ kết hợp và giao điểm |
| Dùng pairwise không ràng buộc | Bộ test chứa tổ hợp không hợp lệ | Sinh constrained pairwise trên miền hợp lệ |
| Xem constrained pairwise là đủ | Bỏ sót lỗi tương tác ba chiều hoặc lỗi rủi ro cao | Bổ sung test chuyên biệt cho constraint và giao điểm |
| Vi phạm nhiều điều kiện trong một test cô lập | Không biết hệ thống phát hiện đúng điều kiện nào | Tạo test vi phạm từng constraint riêng |
| Không lưu dữ liệu sinh khi test fail | Không tái lập được lỗi | Lưu seed và payload thực tế |
| Lấy expected từ bộ sinh dữ liệu | Bộ sinh và sản phẩm có thể cùng sai | Dùng oracle độc lập từ yêu cầu |
| Không cập nhật test khi constraint đổi | Test cũ báo lỗi giả hoặc bỏ sót nhánh mới | Quản lý phiên bản và truy vết hai chiều |

## 14. Checklist trước khi hoàn tất thiết kế tổ hợp

- [ ] Đã liệt kê tham số, miền giá trị, kiểu và đơn vị.
- [ ] Đã xác định các ràng buộc miền, phụ thuộc, loại trừ, tổng, tỷ lệ và điều kiện.
- [ ] Mỗi constraint có biểu thức rõ và phạm vi áp dụng.
- [ ] Tổ hợp hợp lệ được tách khỏi tổ hợp không hợp lệ và không khả thi.
- [ ] Tổ hợp chưa xác định được chuyển thành câu hỏi cần xác nhận.
- [ ] Bộ test luồng hợp lệ chỉ dùng tổ hợp thỏa mọi constraint.
- [ ] Các constraint quan trọng có test âm cố ý vi phạm.
- [ ] Test âm ưu tiên cô lập một constraint mỗi lần.
- [ ] Biên và giao điểm của ràng buộc nhiều tham số được kiểm tra.
- [ ] Constrained pairwise chỉ bao phủ các cặp khả thi trong miền hợp lệ.
- [ ] Các rủi ro nhiều chiều không bị bỏ qua chỉ vì pairwise pass.
- [ ] Expected xác minh từ chối an toàn và không có tác động dữ liệu ngoài ý muốn.
- [ ] Seed hoặc payload thực tế được lưu khi dữ liệu sinh tự động gây lỗi.
- [ ] Constraint và test được liên kết với yêu cầu, phiên bản và Risk ID.
- [ ] Bộ test được rà soát khi quy tắc hoặc phiên bản hợp đồng thay đổi.

## Kết luận

Ràng buộc giúp xác định tổ hợp tham số nào hợp lệ, tổ hợp nào cần bị từ chối và tổ hợp nào không thuộc phạm vi kiểm thử. Loại tổ hợp vi phạm khỏi bộ test luồng bình thường giúp dữ liệu kiểm thử có ý nghĩa; tạo test âm riêng giúp xác minh hệ thống thực thi đúng các ràng buộc. Khi mô hình hóa rõ miền giá trị, điều kiện phụ thuộc, giới hạn kết hợp và phạm vi phiên bản, nhóm có thể dùng constrained pairwise và các kỹ thuật bao phủ khác mà vẫn bảo vệ được những tương tác quan trọng.
