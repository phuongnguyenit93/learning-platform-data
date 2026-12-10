# Biên nhiều chiều khi các đầu vào có ràng buộc liên quan

Trong **VALIDATION_TESTING_TEST_DESIGN**, kiểm thử giá trị biên giúp phát hiện lỗi tại các giới hạn mà hệ thống chấp nhận hoặc từ chối dữ liệu. Với một trường đầu vào độc lập, việc kiểm tra sát dưới, đúng tại và sát trên giới hạn thường khá trực tiếp. Nhưng nhiều quy tắc nghiệp vụ phụ thuộc đồng thời vào hai hoặc nhiều trường. Khi đó, một giá trị có thể hợp lệ nếu đứng riêng nhưng trở thành không hợp lệ khi kết hợp với giá trị khác.

Ví dụ, một yêu cầu có thể được chấp nhận khi số lượng A không vượt 80, số lượng B không vượt 60 và tổng A cộng B không vượt 100. Chỉ kiểm tra biên riêng của A và B chưa đủ để xác minh giới hạn tổng. Nhóm cần kiểm tra cả từng biên riêng, biên của quan hệ kết hợp và những điểm giao nhau giữa các ràng buộc.

Sau bài học, người học có thể:

- Giải thích biên nhiều chiều và phân biệt nó với biên của một trường riêng lẻ.
- Mô hình hóa miền đầu vào hợp lệ bằng giới hạn từng biến và quan hệ giữa các biến.
- Xác định cạnh, mặt biên, điểm giao và tổ hợp đầu vào không khả thi.
- Chọn các trường hợp sát biên mà vẫn kiểm tra được từng ràng buộc.
- Thiết kế test cho biên riêng, biên kết hợp và giao điểm của nhiều ràng buộc.
- Giảm số lượng tổ hợp bằng cách chọn điểm đại diện theo quy tắc và rủi ro.
- Ghi expected result, dữ liệu và khả năng truy vết cho từng trường hợp.

## 1. Biên nhiều chiều là gì?

Một đầu vào nhiều chiều gồm nhiều biến cùng ảnh hưởng tới quyết định của hệ thống. Có thể biểu diễn đầu vào bằng một vector:

~~~text
X = (x1, x2, ..., xn)
~~~

Mỗi biến có thể có miền giá trị riêng, đồng thời các biến có thể chịu ràng buộc kết hợp. Tập hợp mọi tổ hợp được phép tạo thành **miền đầu vào hợp lệ**.

Với hai biến A và B, miền hợp lệ có thể được xác định bởi:

- Giới hạn riêng của A.
- Giới hạn riêng của B.
- Quan hệ giữa A và B, chẳng hạn A + B không vượt quá một ngưỡng.

Biên nhiều chiều là ranh giới của miền hợp lệ đó. Ranh giới có thể gồm các đoạn, cạnh, mặt hoặc điểm giao giữa nhiều điều kiện. Một test chỉ thay đổi A trong khi B cố định có thể kiểm tra biên riêng của A, nhưng chưa chắc kiểm tra được biên do quan hệ A và B tạo ra.

### Biên riêng và biên kết hợp

Giả sử hệ thống nhận hai số nguyên A và B với quy tắc:

- 0 ≤ A ≤ 80.
- 0 ≤ B ≤ 60.
- A + B ≤ 100.

Ba điều kiện tạo nên miền hợp lệ:

~~~text
0 <= A <= 80
0 <= B <= 60
A + B <= 100
~~~

Biên riêng gồm A = 0, A = 80, B = 0 và B = 60. Biên kết hợp gồm A + B = 100. Nếu chỉ kiểm tra A = 80 và B = 60 riêng lẻ, nhóm có thể bỏ sót lỗi ở giới hạn tổng.

Ví dụ, A = 70 và B = 30 đều nằm trong giới hạn riêng và tổng bằng 100, nên được chấp nhận. A = 71 và B = 30 vẫn nằm trong giới hạn riêng nhưng tổng bằng 101, nên phải bị từ chối.

### Biên nhiều chiều không chỉ là tổ hợp cực trị

Không phải cứ đặt mọi biến ở giá trị nhỏ nhất hoặc lớn nhất là đã kiểm tra đủ biên. Điểm cực trị của từng biến có thể không nằm trên cùng một biên kết hợp, hoặc có thể vi phạm nhiều điều kiện cùng lúc khiến khó xác định quy tắc nào được kiểm tra.

Người thiết kế cần hiểu hình dạng miền hợp lệ và chọn các điểm nằm:

- Bên trong miền, làm giá trị nền để so sánh.
- Sát một biên riêng trong khi các biến khác ở vùng an toàn.
- Sát biên do quan hệ giữa các biến tạo ra.
- Tại giao điểm của hai hoặc nhiều biên.
- Ngay ngoài miền hợp lệ, bằng cách vi phạm một ràng buộc có chủ đích.

## 2. Nhận diện các loại ràng buộc giữa đầu vào

Trước khi chọn giá trị kiểm thử, hãy phân loại các ràng buộc đang tác động tới dữ liệu.

### Giới hạn riêng của từng biến

Mỗi trường có giới hạn độc lập:

- Số lượng A nằm trong khoảng 0 đến 80.
- Số lượng B nằm trong khoảng 0 đến 60.
- Tuổi người đăng ký nằm trong khoảng được chính sách cho phép.
- Chiều rộng và chiều cao của tệp ảnh đều có giới hạn riêng.

Đây là các biên một chiều nằm trong bài toán nhiều chiều. Có thể kiểm tra từng biến bằng cách giữ các biến còn lại ở một điểm nền hợp lệ.

### Ràng buộc tổng hoặc ngân sách chung

Nhiều giá trị cùng tiêu thụ một nguồn lực:

- Tổng số người trong nhóm không vượt sức chứa.
- Tổng số lượng đặt mua không vượt hạn mức.
- Tổng các khoản phân bổ không vượt ngân sách.
- Tổng dung lượng tệp tải lên không vượt giới hạn yêu cầu.

Ví dụ: A + B + C ≤ 100. Biên không còn là giới hạn riêng của một biến; nó là tập hợp các tổ hợp có tổng đúng bằng 100.

### Ràng buộc phụ thuộc hoặc tỷ lệ

Một biến phụ thuộc vào biến khác:

- Số trẻ em không được vượt số người lớn đi kèm.
- Số tiền hoàn không vượt số tiền đã thanh toán.
- Số lượng được duyệt không vượt số lượng yêu cầu.
- Chiều cao tối thiểu phụ thuộc vào chiều rộng hoặc loại sản phẩm.

Với ràng buộc A ≤ B, biên kết hợp là A = B. Các trường hợp A = B, A = B - 1 và A = B + 1 giúp kiểm tra hai phía của ranh giới nếu dữ liệu rời rạc.

### Ràng buộc khoảng hoặc thứ tự thời gian

Hai hoặc nhiều thời điểm thường có quan hệ:

- Ngày kết thúc không trước ngày bắt đầu.
- Khoảng thời gian giữa ngày bắt đầu và ngày kết thúc không vượt giới hạn.
- Ngày giao hàng phải nằm trong thời hạn cho phép tính từ ngày đặt.
- Thời gian giữ chỗ không được dài hơn thời hạn chính sách.

Một cặp ngày có thể hợp lệ riêng lẻ nhưng không hợp lệ khi xét thứ tự hoặc độ dài khoảng. Vì vậy, cần kiểm tra cả từng mốc và quan hệ giữa chúng.

### Ràng buộc có điều kiện

Một giới hạn có thể chỉ áp dụng khi điều kiện khác thỏa mãn:

- Hạng Gold có hạn mức khác hạng Silver.
- Giao nhanh chỉ khả dụng trong một số khu vực.
- Hạn mức rút tiền thay đổi theo loại tài khoản.
- Tệp có định dạng nhất định được phép có kích thước lớn hơn.

Khi đó, biên phụ thuộc vào nhánh quyết định. Cần kiểm tra biên ở cả hai phía của điều kiện kích hoạt, không chỉ kiểm tra giá trị số.

## 3. Biểu diễn miền hợp lệ trước khi chọn test

Đừng bắt đầu bằng cách liệt kê các con số ngẫu nhiên. Hãy viết rõ điều kiện xác định miền hợp lệ.

### Mô hình bằng bất đẳng thức

Với đầu vào số, dùng các điều kiện toán học để mô tả:

~~~text
0 <= A <= 80
0 <= B <= 60
A + B <= 100
~~~

Điểm nằm trong miền hợp lệ phải thỏa mãn đồng thời tất cả điều kiện. Điểm nằm ngoài miền nếu vi phạm ít nhất một điều kiện.

### Mô hình bằng quan hệ thời gian

Ví dụ, thời gian bắt đầu S và kết thúc E phải thỏa mãn:

~~~text
E >= S
E - S <= 30 ngày
~~~

Hai điều kiện tạo hai biên khác nhau:

- E = S: khoảng thời gian bằng 0.
- E - S = 30 ngày: đúng thời lượng tối đa.

Test cần làm rõ liệu khoảng 0 ngày có hợp lệ không, 30 ngày có được bao gồm không và cách tính ngày theo thời gian thực hay ngày lịch.

### Mô hình bằng bảng điều kiện

Với lựa chọn phân loại kết hợp số liệu, bảng có thể dễ đọc hơn công thức:

| Loại tài khoản | Hạn mức mỗi ngày | Tổng sử dụng trong ngày |
|---|---:|---:|
| Cơ bản | 5.000.000 VND | Không vượt 5.000.000 VND |
| Nâng cao | 20.000.000 VND | Không vượt 20.000.000 VND |

Nếu có thêm giới hạn mỗi giao dịch, giới hạn tháng hoặc điều kiện xác minh danh tính, cần đưa tất cả vào mô hình trước khi chọn các điểm biên.

### Phân biệt miền hợp lệ và miền có thể nhập

Một giao diện có thể cho nhập số âm hoặc số lớn, nhưng nghiệp vụ chỉ cho phép một khoảng nhỏ hơn. Miền có thể nhập ở giao diện không nhất thiết trùng với miền hợp lệ theo nghiệp vụ. Test cần xác định đang kiểm tra:

- Khả năng nhập hoặc truyền dữ liệu.
- Kiểm tra hợp lệ ở giao diện.
- Kiểm tra hợp lệ tại API hoặc dịch vụ.
- Ràng buộc toàn vẹn ở nơi lưu trữ.

Nếu nhiều lớp cùng kiểm tra dữ liệu, có thể cần test để xác minh ràng buộc không bị bỏ qua khi gọi trực tiếp API hoặc khi giao diện bị vượt qua.

## 4. Cách chọn điểm kiểm thử trong không gian nhiều chiều

### Chọn điểm nền bên trong miền

Chọn một tổ hợp hợp lệ nằm đủ xa các biên để dùng làm điểm nền. Điểm nền giúp xác nhận luồng bình thường và làm mốc khi thay đổi một biến.

Với ví dụ A, B ở trên, có thể chọn (A = 40, B = 30). Điểm này thỏa mãn mọi giới hạn và còn khoảng cách tới các biên.

Không chọn điểm nền nằm ngay sát một biên khác nếu mục tiêu là cô lập ảnh hưởng của một điều kiện.

### Kiểm tra từng biên riêng

Khi kiểm tra biên của A, giữ B ở giá trị bên trong miền và chọn A ngay dưới, đúng tại, ngay trên giới hạn. Làm tương tự cho B.

Với số nguyên, mẫu thường dùng là:

~~~text
min - 1, min, min + 1
max - 1, max, max + 1
~~~

Với số liên tục, thay đổi theo độ chính xác nhỏ nhất được hỗ trợ. Với ngày giờ, dùng đơn vị thời gian mà yêu cầu quy định.

### Kiểm tra biên do quan hệ kết hợp tạo ra

Đối với A + B ≤ 100, giữ một biến ở giá trị hợp lệ và thay đổi biến còn lại để tổng nằm dưới, đúng tại và trên 100.

Ví dụ giữ B = 30:

- (A = 69, B = 30): tổng 99, hợp lệ.
- (A = 70, B = 30): tổng 100, đúng biên.
- (A = 71, B = 30): tổng 101, không hợp lệ.

Hai biến đều nằm trong giới hạn riêng ở cả ba trường hợp. Vì vậy, trường hợp trên biên thực sự kiểm tra ràng buộc tổng.

### Kiểm tra giao điểm của các biên

Giao điểm xảy ra khi hai hoặc nhiều điều kiện cùng đạt biên. Với A + B ≤ 100 và B ≤ 60, điểm (40, 60) nằm đồng thời trên hai biên:

- B = 60.
- A + B = 100.

Các điểm (39, 60), (40, 60) và (41, 60) lần lượt cho tổng 99, 100 và 101. Trường hợp cuối vẫn thỏa mãn giới hạn riêng của A và B nhưng vi phạm tổng.

Giao điểm quan trọng vì lỗi có thể chỉ xuất hiện khi nhiều điều kiện cùng chạm ngưỡng, chẳng hạn hệ thống kiểm tra từng trường đúng nhưng không kiểm tra tổng hoặc thứ tự xử lý các điều kiện bị sai.

### Kiểm tra ngay ngoài miền hợp lệ

Để kiểm tra từ chối, nên tạo trường hợp vi phạm một ràng buộc có chủ đích trong khi các ràng buộc khác vẫn hợp lệ. Cách này giúp xác định hệ thống có thực thi đúng điều kiện đó không.

Nếu cố tình vi phạm nhiều ràng buộc cùng lúc, hệ thống có thể trả về lỗi đầu tiên theo thứ tự kiểm tra. Trường hợp đó có thể hữu ích để kiểm tra ưu tiên thông báo lỗi, nhưng không thay thế test cô lập từng ràng buộc.

## 5. Ví dụ đầy đủ: giới hạn tổng của hai loại số lượng

Giả sử một biểu mẫu đặt chỗ nhận hai loại người tham gia:

- A là số người lớn, từ 0 đến 80.
- B là số trẻ em, từ 0 đến 60.
- Tổng A + B không vượt quá sức chứa 100 người.
- Các giá trị phải là số nguyên.

Đây là quy tắc minh họa. Trong sản phẩm thực tế, chính sách có thể có thêm giới hạn tối thiểu, tỷ lệ người lớn/trẻ em hoặc yêu cầu người giám hộ.

### Mô hình miền hợp lệ

~~~text
A, B là số nguyên
0 <= A <= 80
0 <= B <= 60
A + B <= 100
~~~

Điểm hợp lệ phải thỏa mãn cả ba bất đẳng thức và điều kiện số nguyên. Ví dụ (40, 30) hợp lệ vì 40 nằm trong 0–80, 30 nằm trong 0–60 và tổng bằng 70.

### Bộ test cho biên riêng và biên kết hợp

| Test ID | A | B | Điều kiện đang kiểm tra | Kết quả mong đợi |
|---|---:|---:|---|---|
| TC-MB-01 | 40 | 30 | Điểm nền bên trong miền | Chấp nhận |
| TC-MB-02 | -1 | 10 | A ngay dưới biên dưới | Từ chối do A nhỏ hơn 0 |
| TC-MB-03 | 0 | 10 | A đúng biên dưới | Chấp nhận |
| TC-MB-04 | 1 | 10 | A ngay trên biên dưới | Chấp nhận |
| TC-MB-05 | 79 | 10 | A ngay dưới biên trên | Chấp nhận |
| TC-MB-06 | 80 | 10 | A đúng biên trên | Chấp nhận |
| TC-MB-07 | 81 | 10 | A ngay trên biên trên | Từ chối do A vượt 80 |
| TC-MB-08 | 10 | 59 | B ngay dưới biên trên | Chấp nhận |
| TC-MB-09 | 10 | 60 | B đúng biên trên | Chấp nhận |
| TC-MB-10 | 10 | 61 | B ngay trên biên trên | Từ chối do B vượt 60 |
| TC-MB-11 | 69 | 30 | Tổng ngay dưới 100 | Chấp nhận |
| TC-MB-12 | 70 | 30 | Tổng đúng 100 | Chấp nhận |
| TC-MB-13 | 71 | 30 | Tổng ngay trên 100 | Từ chối do tổng vượt 100 |
| TC-MB-14 | 39 | 60 | Gần giao điểm, tổng 99 | Chấp nhận |
| TC-MB-15 | 40 | 60 | Giao điểm B = 60 và A + B = 100 | Chấp nhận |
| TC-MB-16 | 41 | 60 | Vượt tổng ngay sau giao điểm | Từ chối do tổng vượt 100 |
| TC-MB-20 | 10 | -1 | B ngay dưới biên dưới | Từ chối do B nhỏ hơn 0 |
| TC-MB-21 | 10 | 0 | B đúng biên dưới | Chấp nhận |
| TC-MB-22 | 10 | 1 | B ngay trên biên dưới | Chấp nhận |

Các trường hợp TC-MB-02 đến TC-MB-10 và TC-MB-20 đến TC-MB-22 kiểm tra giới hạn riêng của A và B. TC-MB-11 đến TC-MB-13 kiểm tra biên tổng với cả hai biến nằm trong miền riêng. TC-MB-14 đến TC-MB-16 kiểm tra tương tác tại giao điểm.

### Vì sao cần kiểm tra riêng từng ràng buộc?

Nếu chỉ chạy (81, 61), hệ thống có thể từ chối vì A vượt 80 mà không bao giờ đánh giá B hoặc tổng. Test này không cho biết hai điều kiện còn lại được xử lý đúng hay không.

Nếu mục tiêu là kiểm tra tổng A + B, hãy giữ A và B trong giới hạn riêng rồi chỉ vi phạm tổng, như (71, 30). Nếu mục tiêu là kiểm tra giới hạn B, giữ A đủ thấp để tổng không vượt 100, như (10, 61).

### Bổ sung kiểm tra kiểu dữ liệu

Điều kiện số nguyên tạo thêm lớp đầu vào cần kiểm tra:

| Test ID | A | B | Kết quả mong đợi |
|---|---|---|---|
| TC-MB-17 | 10,5 | 20 | Từ chối vì A không phải số nguyên |
| TC-MB-18 | 10 | "hai mươi" | Từ chối vì B sai kiểu dữ liệu |
| TC-MB-19 | Thiếu | 20 | Xử lý theo quy tắc trường bắt buộc đã xác nhận |

Nếu hệ thống chuyển đổi số thập phân hoặc chuỗi sang số nguyên, expected cần phản ánh đúng hợp đồng chuyển đổi. Không tự giả định hệ thống sẽ làm tròn hoặc cắt phần thập phân.

## 6. Ví dụ: biên phụ thuộc giữa ngày bắt đầu và ngày kết thúc

Giả sử một yêu cầu đặt lịch có quy tắc:

- Ngày kết thúc không được trước ngày bắt đầu.
- Khoảng thời gian đặt lịch không vượt quá 30 ngày.
- Ngày bắt đầu và kết thúc được tính theo ngày lịch trong cùng một múi giờ nghiệp vụ.

Gọi S là ngày bắt đầu và E là ngày kết thúc:

~~~text
E >= S
E - S <= 30 ngày
~~~

Hai biên cần kiểm tra là E = S và E - S = 30 ngày. Cần xác nhận thêm liệu lịch có thời lượng bằng 0 ngày được phép hay không; ví dụ này giả định quy tắc chỉ yêu cầu E không trước S.

| Test ID | Ngày bắt đầu | Ngày kết thúc | Quan hệ | Kết quả mong đợi |
|---|---|---|---|---|
| TC-DATE-01 | 10/12 | 10/12 | Khoảng 0 ngày | Chấp nhận theo giả định đã nêu |
| TC-DATE-02 | 10/12 | 09/12 | E trước S | Từ chối |
| TC-DATE-03 | 10/12 | 09/01 | Khoảng 30 ngày | Chấp nhận |
| TC-DATE-04 | 10/12 | 10/01 | Khoảng 31 ngày | Từ chối |
| TC-DATE-05 | 11/12 | 10/01 | Khoảng 30 ngày | Chấp nhận |

Ví dụ giả định ngày tháng nằm trong cùng một năm không nhuận và dùng định dạng ngày lịch. Khi thiết kế test thực tế, phải ghi năm, múi giờ, quy tắc tính ngày bao gồm hay không bao gồm ngày bắt đầu và cách xử lý tháng có số ngày khác nhau.

Một test chỉ kiểm tra E sau S không đủ để xác minh giới hạn 30 ngày. Ngược lại, một test chỉ kiểm tra khoảng 30 ngày cũng có thể bỏ qua trường hợp E trước S.

## 7. Biên có điều kiện và nhiều lớp quyết định

Trong nhiều hệ thống, miền hợp lệ thay đổi theo một thuộc tính phân loại. Ví dụ hạn mức chuyển tiền khác nhau theo loại tài khoản hoặc trạng thái xác minh.

Giả sử:

- Tài khoản cơ bản được chuyển tối đa 5.000.000 VND mỗi giao dịch.
- Tài khoản nâng cao được chuyển tối đa 20.000.000 VND mỗi giao dịch.
- Mọi tài khoản phải có số dư khả dụng ít nhất bằng số tiền chuyển.

Miền hợp lệ phụ thuộc đồng thời vào loại tài khoản và số dư:

~~~text
amount > 0
amount <= limit(accountType)
amount <= availableBalance
~~~

Các biên cần xem xét:

- Ngay dưới, đúng tại và ngay trên hạn mức của từng loại tài khoản.
- Ngay dưới, đúng tại và ngay trên số dư khả dụng.
- Điểm giao khi số dư khả dụng đúng bằng hạn mức tài khoản.
- Trường hợp loại tài khoản không xác định hoặc chưa xác minh.

Ví dụ, tài khoản cơ bản có số dư 8.000.000 VND:

| Số tiền chuyển | Hạn mức tài khoản | Số dư | Kết quả mong đợi |
|---:|---:|---:|---|
| 4.999.999 | 5.000.000 | 8.000.000 | Chấp nhận |
| 5.000.000 | 5.000.000 | 8.000.000 | Chấp nhận đúng hạn mức |
| 5.000.001 | 5.000.000 | 8.000.000 | Từ chối do vượt hạn mức |

Với tài khoản nâng cao, phải kiểm tra lại theo ngưỡng 20.000.000 VND. Không dùng một giá trị biên chung cho mọi loại tài khoản.

Nếu số dư chỉ còn 4.000.000 VND, dù hạn mức tài khoản là 5.000.000 VND, yêu cầu 4.000.001 VND phải bị từ chối do thiếu số dư. Đây là một biên phụ thuộc vào dữ liệu tài khoản.

## 8. Phân biệt điểm khả thi và tổ hợp không khả thi

Trong không gian nhiều chiều, không phải mọi tổ hợp giá trị đều có thể hoặc được phép xuất hiện. Một số tổ hợp vi phạm tiền điều kiện hoặc không thể tạo ra qua quy trình nghiệp vụ.

Ví dụ, hệ thống chỉ cho phép chọn giao nhanh ở nội thành. Tổ hợp “vùng xa + giao nhanh” có thể là đầu vào không hợp lệ cần kiểm tra nếu API nhận được dữ liệu này, nhưng có thể không thể chọn qua giao diện. Cần xác định tầng kiểm thử và ranh giới trách nhiệm.

Phân loại rõ:

- **Điểm hợp lệ:** thỏa mãn mọi ràng buộc và có thể được xử lý.
- **Điểm ngoài miền:** vi phạm ít nhất một ràng buộc cần kiểm tra.
- **Điểm không thể tạo ở giao diện:** người dùng không thể chọn, nhưng API hoặc dữ liệu nhập có thể vẫn nhận.
- **Điểm không có ý nghĩa nghiệp vụ:** không đại diện cho tình huống thực tế; chỉ kiểm tra nếu hợp đồng kỹ thuật yêu cầu từ chối rõ.

Không nên bỏ qua một đầu vào ngoài miền chỉ vì giao diện không tạo ra được. Nếu ranh giới API phải bảo vệ dữ liệu, cần kiểm tra trực tiếp tại API hoặc dịch vụ.

Ngược lại, không cần tạo test cho tổ hợp bất khả thi nếu không có yêu cầu xử lý, không thể truyền tới thành phần đang kiểm thử và không mang rủi ro có ý nghĩa. Ghi rõ phạm vi và lý do.

## 9. Giảm số lượng test mà vẫn bao phủ giao điểm quan trọng

Với n biến, mỗi biến có nhiều lớp và nhiều giá trị biên, số tổ hợp có thể tăng rất nhanh. Không nhất thiết kiểm tra mọi tổ hợp. Chọn test theo cấu trúc ràng buộc và hậu quả của lỗi.

### Giữ một biến thay đổi khi cô lập biên riêng

Để kiểm tra giới hạn A, giữ các biến khác ở điểm nền hợp lệ. Cách này giúp kết luận lỗi thuộc giới hạn A.

### Chọn cặp điểm cho biên kết hợp

Với A + B ≤ 100, chọn các cặp có tổng sát dưới, đúng tại và sát trên ngưỡng. Không chỉ kiểm tra A và B riêng rẽ.

### Bao phủ các giao điểm có ý nghĩa

Ưu tiên giao điểm mà:

- Nhiều ràng buộc cùng đạt ngưỡng.
- Quy tắc ưu tiên hoặc thứ tự kiểm tra có thể làm thay đổi kết quả.
- Lỗi có hậu quả tài chính, quyền truy cập hoặc dữ liệu lớn.
- Lịch sử lỗi cho thấy tương tác giữa các điều kiện.

Không cần kiểm tra mọi giao điểm toán học nếu chúng không thể xảy ra hoặc không có ý nghĩa trong nghiệp vụ.

### Dùng pairwise có chọn lọc

Pairwise giúp bảo đảm các cặp giá trị xuất hiện trong ít nhất một tổ hợp, nhưng không đảm bảo bao phủ mọi quan hệ nhiều biến. Với ràng buộc tổng, tỷ lệ, thứ tự ngày hoặc điều kiện ba biến, phải thiết kế test chuyên biệt cho biên kết hợp.

Ví dụ, một lỗi chỉ xảy ra khi A ở gần giới hạn trên, B ở đúng giới hạn trên và tổng vượt ngưỡng có thể không xuất hiện trong một bộ pairwise thông thường. Các ràng buộc được biết trước cần được thể hiện trực tiếp trong test.

### Ưu tiên theo rủi ro

Độ sâu kiểm thử nên tăng với rủi ro:

- Rủi ro thấp: kiểm tra điểm đại diện và các biên chính.
- Rủi ro trung bình: bổ sung các giao điểm quan trọng và dữ liệu sai định dạng.
- Rủi ro cao: kiểm tra mọi ràng buộc độc lập, giao điểm có ý nghĩa, thứ tự ưu tiên, xử lý đồng thời và tác động dữ liệu.

Nếu hệ thống xử lý tiền, tồn kho, hạn mức hoặc phân quyền, không nên giảm kiểm thử giao điểm chỉ vì số lượng test tăng.

## 10. Quy trình thiết kế test biên nhiều chiều

### Bước 1: Liệt kê biến đầu vào

Ghi tên biến, kiểu, đơn vị, độ chính xác, giá trị tối thiểu/tối đa và nguồn dữ liệu. Phân biệt trường bắt buộc, tùy chọn và trường được tính từ trường khác.

### Bước 2: Ghi tất cả ràng buộc

Viết rõ giới hạn riêng, tổng, tỷ lệ, quan hệ thứ tự, điều kiện vai trò và điều kiện thời gian. Xác định toán tử bao gồm hay loại trừ biên.

### Bước 3: Mô hình hóa miền hợp lệ

Dùng bất đẳng thức, bảng quyết định hoặc sơ đồ để xác định tổ hợp nào hợp lệ. Kiểm tra các điều kiện có mâu thuẫn hoặc tạo khoảng trống không.

### Bước 4: Chọn điểm nền

Chọn ít nhất một tổ hợp hợp lệ nằm trong miền và cách xa các biên chính. Dùng điểm này làm mốc khi thay đổi từng biến.

### Bước 5: Kiểm tra biên riêng

Với từng biến, chọn sát dưới, đúng tại và sát trên giới hạn trong khi giữ các biến còn lại hợp lệ. Cố gắng chỉ vi phạm một điều kiện ở mỗi trường hợp âm.

### Bước 6: Kiểm tra biên kết hợp

Với mỗi quan hệ giữa các biến, chọn các tổ hợp có giá trị quan hệ nằm sát dưới, đúng tại và sát trên biên. Giữ các giới hạn riêng không bị vi phạm nếu mục tiêu là cô lập quan hệ kết hợp.

### Bước 7: Kiểm tra giao điểm

Xác định giao điểm giữa các ràng buộc quan trọng. Chọn điểm ngay trong miền, đúng tại giao điểm và ngay ngoài miền nếu có ý nghĩa.

### Bước 8: Kiểm tra điều kiện và ưu tiên

Nếu biên thay đổi theo vai trò, loại tài khoản, khu vực hoặc trạng thái, lặp lại các biên quan trọng theo từng nhánh điều kiện. Xác minh quy tắc nào được ưu tiên khi nhiều điều kiện cùng thất bại.

### Bước 9: Ghi expected và truy vết

Mỗi test cần ghi đầu vào cụ thể, điều kiện được kiểm tra, kết quả mong đợi và nguồn quy tắc. Với trường hợp bị từ chối, nêu lỗi mong đợi và xác minh không có tác động dữ liệu ngoài ý muốn.

### Bước 10: Rà soát tính khả thi và phạm vi

Loại bỏ tổ hợp không thể xảy ra nếu không thuộc hợp đồng cần kiểm tra. Bổ sung test API hoặc tích hợp nếu giao diện ngăn không cho tạo dữ liệu nhưng thành phần phía sau vẫn phải bảo vệ ràng buộc.

## 11. Mẫu ghi nhận biên nhiều chiều

Có thể dùng bảng sau để quản lý ràng buộc và test:

| Trường | Nội dung |
|---|---|
| Constraint ID | Mã ràng buộc duy nhất |
| Biến liên quan | Danh sách đầu vào tham gia |
| Biểu thức hoặc điều kiện | Ví dụ A + B ≤ 100 hoặc E - S ≤ 30 ngày |
| Biên dưới/trên | Giá trị và toán tử bao gồm/loại trừ |
| Điều kiện áp dụng | Vai trò, loại tài khoản, trạng thái hoặc cấu hình |
| Điểm nền | Tổ hợp hợp lệ dùng làm mốc |
| Điểm sát dưới | Tổ hợp ngay trong hoặc ngoài biên theo mục tiêu |
| Điểm tại biên | Tổ hợp nằm đúng ranh giới |
| Điểm sát trên | Tổ hợp ở phía đối diện của ranh giới |
| Test ID | Các test bao phủ ràng buộc và giao điểm |
| Expected result | Chấp nhận/từ chối, trạng thái và tác động |
| Nguồn | Requirement ID, Rule ID, phiên bản và Risk ID |

Mẫu test case:

~~~text
Test ID:
Tên:
Mục tiêu:
Constraint ID:
Yêu cầu / Rule ID / Risk ID:

Tiền điều kiện:

Dữ liệu đầu vào:
- A:
- B:
- Các biến liên quan khác:

Ràng buộc được kiểm tra:

Thao tác:
1.
2.

Kết quả mong đợi:
- Kết quả chấp nhận hoặc từ chối:
- Giá trị/trạng thái:
- Dữ liệu phải giữ nguyên hoặc được cập nhật:
- Tác động không được xảy ra:

Hậu điều kiện:
Ghi chú về điểm giao hoặc giới hạn:
~~~

## 12. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra biên từng trường | Bỏ sót giới hạn tổng hoặc quan hệ giữa trường | Mô hình hóa và kiểm tra biên kết hợp |
| Chỉ dùng tổ hợp cực đại của mọi biến | Nhiều ràng buộc cùng vi phạm, khó biết điều kiện nào được kiểm tra | Cô lập từng ràng buộc rồi kiểm tra giao điểm riêng |
| Không có điểm nền bên trong miền | Thiếu mốc so sánh và khó phát hiện sai lệch luồng hợp lệ | Chọn tổ hợp hợp lệ cách xa các biên |
| Không xác định toán tử biên | Sai kết luận tại giá trị đúng ngưỡng | Ghi rõ nhỏ hơn, nhỏ hơn hoặc bằng, lớn hơn hay lớn hơn hoặc bằng |
| Chỉ dùng pairwise cho quan hệ nhiều biến | Bỏ sót lỗi tại giao điểm hoặc điều kiện kết hợp | Thiết kế test trực tiếp theo từng ràng buộc |
| Không xét đơn vị hoặc độ chính xác | Chọn sai giá trị sát biên | Ghi đơn vị nhỏ nhất và quy tắc làm tròn |
| Kiểm tra tổ hợp không khả thi mà không có mục tiêu | Tốn công và tạo expected không có căn cứ | Xác định tầng kiểm thử và hợp đồng đầu vào |
| Bỏ qua trạng thái sau khi từ chối | Có thể dữ liệu vẫn bị cập nhật sai | Kiểm tra trạng thái và tác động phụ |
| Không truy vết ràng buộc | Khó biết test nào bảo vệ điều kiện nào | Gắn Constraint ID, Rule ID và Test ID |

## 13. Checklist trước khi hoàn tất thiết kế biên nhiều chiều

- [ ] Đã liệt kê mọi biến đầu vào và kiểu dữ liệu.
- [ ] Đã xác định giới hạn riêng của từng biến.
- [ ] Đã ghi các quan hệ tổng, tỷ lệ, thứ tự và phụ thuộc.
- [ ] Đã làm rõ toán tử và việc có bao gồm giá trị tại biên hay không.
- [ ] Miền hợp lệ được mô hình hóa rõ bằng điều kiện hoặc bảng.
- [ ] Có điểm nền hợp lệ nằm bên trong miền.
- [ ] Mỗi biên riêng có trường hợp sát dưới, tại và sát trên phù hợp.
- [ ] Mỗi biên kết hợp có tổ hợp kiểm tra riêng.
- [ ] Các giao điểm quan trọng được kiểm tra.
- [ ] Trường hợp ngoài miền được thiết kế để cô lập ràng buộc cần xác minh.
- [ ] Các điều kiện phân loại làm thay đổi biên đã được xem xét.
- [ ] Tổ hợp không khả thi được phân loại theo tầng kiểm thử và phạm vi.
- [ ] Expected result có căn cứ và kiểm tra cả tác động phụ quan trọng.
- [ ] Mỗi test liên kết với Constraint ID, yêu cầu và rủi ro.
- [ ] Số lượng test được chọn theo độ phức tạp và hậu quả nếu lỗi.

## Kết luận

Biên nhiều chiều xuất hiện khi nhiều đầu vào cùng quyết định một kết quả và có các ràng buộc riêng hoặc ràng buộc kết hợp. Thiết kế tốt cần mô hình hóa miền hợp lệ, kiểm tra từng biên riêng, biên do quan hệ tạo ra và giao điểm có ý nghĩa. Khi chọn điểm nền, cô lập điều kiện, ghi expected rõ và ưu tiên theo rủi ro, nhóm có thể phát hiện lỗi tương tác mà kiểm thử từng trường riêng lẻ dễ bỏ sót.
