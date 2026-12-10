# Xác định biên bao gồm, biên loại trừ và khoảng trống giữa các miền

Nhiều lỗi xuất hiện tại điểm mà một giá trị chuyển từ hợp lệ sang không hợp lệ, hoặc từ một cách xử lý sang cách xử lý khác. Một hệ thống có thể chấp nhận đúng các giá trị thông thường nhưng vẫn sai ở giá trị bằng ngưỡng, ngay dưới ngưỡng hoặc ngay trên ngưỡng. Lỗi cũng có thể xuất hiện khi các miền giá trị liền kề được định nghĩa không chính xác: một giá trị bị bỏ sót, được nhận vào hai miền hoặc không thuộc miền nào.

**Phân tích giá trị biên (Boundary Value Analysis - BVA)** tập trung vào những điểm chuyển tiếp của miền dữ liệu và các giá trị lân cận. Để thiết kế test đúng, người kiểm thử cần biết biên nào được bao gồm, biên nào bị loại trừ, độ chính xác của dữ liệu là bao nhiêu và các miền liền kề có phủ kín toàn bộ phạm vi hay không.

Trong thiết kế test case, không chỉ ghi “kiểm tra min và max”. Cần diễn đạt miền bằng điều kiện rõ ràng, xác định giá trị ngay trước, tại và ngay sau từng biên theo độ phân giải của dữ liệu, rồi kiểm tra kết quả mong đợi cho từng giá trị. Với nhiều miền nghiệp vụ, cần kiểm tra cả khoảng trống và phần giao nhau giữa chúng.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Biểu diễn miền giá trị bằng biên bao gồm và biên loại trừ.
- Phân biệt khoảng đóng, khoảng mở và khoảng nửa mở.
- Xác định giá trị liền kề phù hợp với kiểu dữ liệu và độ chính xác.
- Phát hiện khoảng trống hoặc phần chồng lấn giữa các miền.
- Thiết kế test case ngay dưới, tại và ngay trên các biên quan trọng.
- Xử lý biên số, ngày giờ, độ dài, số lượng và các miền nhiều mức.
- Kết hợp phân tích giá trị biên với phân lớp tương đương và bảng quyết định.
- Ghi rõ giả định, oracle và truy vết cho từng kết quả tại biên.

## 1. Miền giá trị và điểm chuyển tiếp

**Miền giá trị (domain)** là tập hợp các giá trị mà một trường, tham số hoặc điều kiện có thể nhận. Miền có thể là một khoảng số, khoảng thời gian, tập chuỗi, số lượng phần tử, kích thước tệp hoặc tập giá trị rời rạc.

Ví dụ:

- Số lượng vé được phép từ 1 đến 4.
- Điểm đánh giá từ 0 đến 100.
- Mật khẩu có độ dài từ 8 đến 64 ký tự.
- Yêu cầu hoàn tiền được gửi trong vòng 168 giờ sau khi thanh toán.
- Dung lượng tệp không vượt quá giới hạn được cấu hình.

**Biên (boundary)** là điểm xác định nơi quy tắc hoặc cách xử lý thay đổi. Với miền số từ 1 đến 4, các điểm biên là 1 và 4. Giá trị 0 nằm ngay ngoài biên dưới; 5 nằm ngay ngoài biên trên nếu miền chỉ nhận số nguyên.

Một lỗi biên có thể xuất hiện do:

- Dùng toán tử lớn hơn thay cho lớn hơn hoặc bằng, hoặc ngược lại.
- So sánh nhầm giới hạn trên bao gồm với giới hạn trên loại trừ.
- Làm tròn trước khi so sánh.
- Dùng sai đơn vị hoặc độ chính xác.
- Tính sai giá trị ngay trước hoặc ngay sau mốc.
- Định nghĩa các miền liền kề bị hở hoặc chồng lấn.

### 1.1. Biên bao gồm và biên loại trừ

Một khoảng có thể bao gồm hoặc loại trừ từng đầu mút:

| Cách viết | Ý nghĩa | Ví dụ với số thực |
|---|---|---|
| [a, b] | Bao gồm cả a và b | 1 ≤ x ≤ 4 |
| (a, b) | Loại trừ cả a và b | 1 < x < 4 |
| [a, b) | Bao gồm a, loại trừ b | 1 ≤ x < 4 |
| (a, b] | Loại trừ a, bao gồm b | 1 < x ≤ 4 |

Ký hiệu ngoặc vuông biểu thị biên bao gồm; ngoặc tròn biểu thị biên loại trừ. Cách viết này giúp tránh câu chữ mơ hồ như “từ 1 đến 4” khi chưa biết giá trị 1 và 4 có được chấp nhận hay không.

Ví dụ, nếu số lượng vé là số nguyên từ 1 đến 4 và cả hai đầu mút đều hợp lệ, miền được viết là [1, 4]. Nếu quy tắc quy định điểm đánh giá phải lớn hơn 0 và không vượt quá 100, miền là (0, 100].

Không suy ra biên bao gồm hay loại trừ chỉ từ cách diễn đạt tự nhiên. Cần căn cứ vào yêu cầu, đặc tả hoặc quyết định đã được chủ sở hữu nghiệp vụ xác nhận.

### 1.2. Khoảng đóng, khoảng mở và khoảng nửa mở

Khoảng đóng [a, b] nhận cả hai đầu mút. Khoảng mở (a, b) không nhận hai đầu mút. Khoảng nửa mở [a, b) hoặc (a, b] nhận một đầu mút và loại trừ đầu còn lại.

Khoảng nửa mở thường hữu ích khi chia một miền thành các mức liền kề. Ví dụ:

- Mức A: [0, 10)
- Mức B: [10, 20)
- Mức C: [20, 30]

Giá trị 10 chỉ thuộc mức B, giá trị 20 chỉ thuộc mức C. Các miền không chồng lấn và không có khoảng trống trong phạm vi từ 0 đến 30.

## 2. Xác định giá trị ngay dưới, tại và ngay trên biên

Để thiết kế test case, cần chọn giá trị liền kề với biên. Giá trị “ngay dưới” và “ngay trên” phụ thuộc vào kiểu dữ liệu và độ phân giải mà hệ thống hỗ trợ.

### 2.1. Miền số nguyên

Với số nguyên, giá trị liền kề thường là số nguyên kế tiếp hoặc trước đó:

- Ngay dưới biên b: b - 1.
- Tại biên: b.
- Ngay trên biên: b + 1.

Với miền hợp lệ từ 1 đến 4, bộ giá trị quanh hai biên là:

| Biên | Ngay dưới | Tại biên | Ngay trên |
|---|---:|---:|---:|
| Biên dưới 1 | 0 | 1 | 2 |
| Biên trên 4 | 3 | 4 | 5 |

Giá trị 2 và 3 có thể trùng với các giá trị lân cận của hai biên. Không cần lặp lại cùng một giá trị nếu nó kiểm tra cùng điều kiện và cùng kết quả.

### 2.2. Miền số thực hoặc số thập phân

Với số thực, không có một giá trị “kế tiếp” duy nhất nếu không xác định độ chính xác. Nếu hệ thống lưu tiền đến hai chữ số thập phân, đơn vị nhỏ nhất có thể là 0,01; nếu hệ thống lưu tỷ lệ đến bốn chữ số thập phân, đơn vị nhỏ nhất có thể là 0,0001.

Ví dụ, nếu số tiền hợp lệ nằm trong [10,00; 500,00] và được lưu đến hai chữ số thập phân:

| Biên | Ngay dưới | Tại biên | Ngay trên |
|---|---:|---:|---:|
| 10,00 | 9,99 | 10,00 | 10,01 |
| 500,00 | 499,99 | 500,00 | 500,01 |

Không tự chọn epsilon như 0,001 nếu kiểu dữ liệu chỉ hỗ trợ hai chữ số thập phân. Cần xác định hệ thống so sánh giá trị trước hay sau khi làm tròn, quy tắc làm tròn và độ chính xác được cam kết.

### 2.3. Miền ngày giờ

Với thời hạn, phải xác định mốc thời gian, múi giờ, độ chính xác và quy tắc bao gồm. Nếu yêu cầu được chấp nhận đến đúng thời điểm T, miền hợp lệ có thể là timestamp nhỏ hơn hoặc bằng T.

Nếu độ chính xác của hệ thống là một giây, các giá trị điển hình quanh mốc là:

- T - 1 giây: trước hạn.
- T: đúng mốc.
- T + 1 giây: sau hạn.

Nếu hệ thống lưu mili giây hoặc micro giây, phải chọn giá trị lân cận theo độ chính xác đó. Với ngày lịch, cần xác định mốc theo múi giờ nào và một ngày kết thúc tại thời điểm nào. Không mặc định “đến hết ngày” đồng nghĩa với 23:59:59 theo múi giờ của máy kiểm thử.

### 2.4. Miền độ dài và số lượng

Với chuỗi có độ dài từ 8 đến 64 ký tự, các giá trị quanh biên là 7, 8, 9 và 63, 64, 65 ký tự. Với danh sách nhận từ 1 đến 10 phần tử, cần kiểm tra 0, 1, 2, 9, 10 và 11 phần tử.

Phải xác định cách đo độ dài:

- Số ký tự hiển thị hay số đơn vị mã?
- Byte UTF-8 hay số ký tự Unicode?
- Có tính khoảng trắng đầu/cuối không?
- Có chuẩn hóa Unicode trước khi đếm không?

Ví dụ, một ký tự có dấu có thể được biểu diễn bằng một code point hoặc một chuỗi code point kết hợp. Nếu đặc tả chỉ nói “64 ký tự” mà không xác định cách đo, nhóm cần làm rõ để tránh test không thống nhất giữa giao diện và API.

## 3. Xác định miền bao gồm và miền loại trừ trong yêu cầu

Trước khi sinh test, hãy chuyển câu chữ thành biểu thức hoặc bảng miền rõ ràng. Ví dụ:

| Câu yêu cầu | Cách diễn giải cần xác nhận | Biểu diễn |
|---|---|---|
| Số lượng từ 1 đến 4 | Có bao gồm 1 và 4 không? | [1, 4] nếu cả hai được nhận |
| Điểm trên 60 | 60 có đạt không? | (60, 100] nếu điểm tối đa là 100 |
| Không quá 168 giờ | Đúng 168 giờ có hợp lệ không? | [0, 168 giờ] tính từ mốc bắt đầu |
| Tối đa 10 tệp | Có cho phép 0 tệp không? | [0, 10] nếu thao tác có thể không đính kèm |
| Trước ngày khai giảng | Ngày khai giảng có được tính không? | Nhỏ hơn ngày khai giảng nếu đúng nghĩa loại trừ |

Các cụm từ như “ít nhất”, “tối thiểu”, “không quá”, “nhỏ hơn”, “lớn hơn” thường gợi ý toán tử, nhưng vẫn cần kiểm tra ngữ cảnh, đơn vị và cách xử lý giá trị thiếu.

Một yêu cầu có thể định nghĩa nhiều miền:

- Miền hợp lệ.
- Miền không hợp lệ phía dưới.
- Miền không hợp lệ phía trên.
- Miền không hợp lệ do sai kiểu hoặc định dạng.
- Miền không hợp lệ do thiếu hoặc null.

Không gộp giá trị thiếu, null, chuỗi rỗng và số 0 vào một lớp nếu hợp đồng xử lý chúng khác nhau.

## 4. Khoảng trống và phần chồng lấn giữa các miền

Khi một trường có nhiều mức hoặc nhiều quy tắc, các miền cần được kiểm tra như một tập hợp. Hai lỗi phổ biến là:

- **Khoảng trống (gap):** có giá trị thuộc phạm vi dự kiến nhưng không thuộc miền nào.
- **Chồng lấn (overlap):** có giá trị thuộc nhiều miền cùng lúc, khiến hệ thống có thể áp dụng nhiều quy tắc.

### 4.1. Ví dụ khoảng trống

Giả sử chính sách phí giao hàng được mô tả:

- Đơn hàng dưới 100.000 đồng: phí 20.000 đồng.
- Đơn hàng trên 100.000 đồng đến 500.000 đồng: phí 10.000 đồng.
- Đơn hàng trên 500.000 đồng: miễn phí.

Giá trị đúng 100.000 đồng không thuộc miền nào vì miền đầu dùng “dưới” và miền thứ hai dùng “trên”. Giá trị đúng 500.000 đồng thuộc miền thứ hai, nhưng điều này cần được xác nhận nếu câu chữ không nhất quán.

Một cách viết rõ, không có khoảng trống, có thể là:

| Miền | Khoảng giá trị | Phí |
|---|---|---:|
| D1 | [0; 100.000) | 20.000 đồng |
| D2 | [100.000; 500.000] | 10.000 đồng |
| D3 | (500.000; +∞) | 0 đồng |

Với cách phân miền này, 100.000 thuộc D2 và 500.000 cũng thuộc D2. Các miền phủ kín miền không âm và không chồng lấn. Nếu chính sách muốn miễn phí từ đúng 500.000 đồng, cần đổi D2 thành [100.000; 500.000) và D3 thành [500.000; +∞).

### 4.2. Ví dụ chồng lấn

Giả sử hai quy tắc được viết:

- Mức cơ bản: [0; 100].
- Mức nâng cao: [100; 200].

Giá trị 100 thuộc cả hai miền. Nếu mỗi miền áp dụng một mức phí hoặc quyền lợi khác nhau, hệ thống cần có quy tắc ưu tiên hoặc cách phân miền không chồng lấn.

Một cách phân chia có thể là:

- Mức cơ bản: [0; 100).
- Mức nâng cao: [100; 200].

Nhưng chỉ thay đổi như vậy sau khi chủ sở hữu nghiệp vụ xác nhận mức nào phải nhận giá trị 100. Người kiểm thử không tự chọn quy tắc kinh doanh để làm cho bảng đẹp hơn.

### 4.3. Kiểm tra tính đầy đủ và loại trừ lẫn nhau

Với các miền được dự định phủ kín một phạm vi, cần kiểm tra:

1. **Không có khoảng trống:** mọi giá trị hợp lệ trong phạm vi đều thuộc ít nhất một miền.
2. **Không có chồng lấn:** mỗi giá trị thuộc tối đa một miền nếu các miền phải loại trừ lẫn nhau.
3. **Biên được sở hữu rõ:** mỗi giá trị đúng tại ranh giới thuộc miền nào đã được xác định.
4. **Giá trị ngoài phạm vi được xử lý:** thấp hơn miền đầu hoặc cao hơn miền cuối có kết quả xác định.
5. **Kiểu và giá trị đặc biệt được quy định:** null, thiếu, NaN, vô cực, chuỗi rỗng hoặc giá trị không thể phân tích được không bị bỏ quên khi chúng có thể xuất hiện.

Nếu miền có thể chồng lấn theo thiết kế, ví dụ quy tắc ưu tiên hoặc chính sách nhiều tầng, cần mô tả rõ thứ tự ưu tiên và kết quả khi nhiều quy tắc cùng khớp.

## 5. Phân tích giá trị biên cho một khoảng đơn

Với một miền liên tục hoặc rời rạc có giới hạn dưới L và giới hạn trên U, hãy kiểm tra các điểm gần mỗi biên. Cách thực hành phổ biến là lấy giá trị ngay dưới, tại và ngay trên biên theo độ phân giải của miền.

Ví dụ, số lượng vé phải là số nguyên trong [1, 4]:

| Giá trị | Vị trí | Kết quả mong đợi |
|---:|---|---|
| 0 | Ngay dưới biên dưới | Từ chối |
| 1 | Tại biên dưới | Chấp nhận |
| 2 | Bên trong miền | Chấp nhận |
| 3 | Bên trong miền | Chấp nhận |
| 4 | Tại biên trên | Chấp nhận |
| 5 | Ngay trên biên trên | Từ chối |

Bộ giá trị này kiểm tra cả việc bao gồm hai đầu mút và việc từ chối các giá trị liền kề bên ngoài. Với miền lớn, không cần thử mọi giá trị bên trong; có thể chọn đại diện nội miền và tập trung vào các biên.

### 5.1. Biên dưới và biên trên độc lập

Không nên chỉ kiểm tra biên dưới hoặc biên trên rồi suy ra biên còn lại đúng. Lỗi có thể nằm ở một phép so sánh riêng, một nhánh riêng hoặc một phép chuyển đổi dữ liệu khác nhau.

Với điểm đánh giá từ 0 đến 100 bao gồm cả hai đầu:

| Giá trị | Kỳ vọng |
|---:|---|
| -1 | Không hợp lệ |
| 0 | Hợp lệ |
| 1 | Hợp lệ |
| 99 | Hợp lệ |
| 100 | Hợp lệ |
| 101 | Không hợp lệ |

Nếu có ngưỡng đạt là 60, cần thêm các giá trị 59, 60 và 61 để kiểm tra quy tắc quyết định. Biên của miền dữ liệu và biên của quy tắc nghiệp vụ có thể khác nhau.

### 5.2. Miền chỉ có một giá trị hoặc không có giá trị

Nếu L = U và cả hai biên được bao gồm, miền chỉ chứa một giá trị. Ví dụ, một trường cấu hình chỉ chấp nhận phiên bản 3. Cần kiểm tra giá trị 3 và các giá trị lân cận phù hợp kiểu dữ liệu, chẳng hạn 2 và 4.

Nếu một khoảng mở có cùng hai đầu mút, chẳng hạn (3, 3), miền rỗng. Đây có thể là lỗi cấu hình hoặc một miền không có giá trị hợp lệ. Cần xác minh ý định nghiệp vụ và cách hệ thống xử lý cấu hình này.

### 5.3. Miền không có giới hạn trên hoặc dưới

Với miền như [100, +∞), chỉ có biên dưới hữu hạn. Hãy kiểm tra ngay dưới, tại và ngay trên 100; đồng thời kiểm tra các giá trị lớn đại diện hoặc giới hạn kỹ thuật nếu có. Không tự tạo một biên trên giả khi nguồn không quy định.

## 6. Phân tích biên giữa nhiều miền liền kề

Khi một quy tắc chia miền thành nhiều mức, mỗi ranh giới giữa hai miền cần được kiểm tra từ cả hai phía. Ví dụ:

- Hạng Đồng: [0, 100)
- Hạng Bạc: [100, 500)
- Hạng Vàng: [500, 1000]

Với dữ liệu số nguyên, các giá trị quan trọng là:

| Ranh giới | Giá trị bên trái | Giá trị đúng biên | Giá trị bên phải | Miền kỳ vọng |
|---:|---:|---:|---:|---|
| 100 | 99 | 100 | 101 | Đồng, Bạc, Bạc |
| 500 | 499 | 500 | 501 | Bạc, Vàng, Vàng |

Nếu miền sử dụng số thập phân, hãy chọn giá trị liền kề theo độ chính xác. Nếu sử dụng ngày giờ, hãy chọn theo độ phân giải thời gian.

### 6.1. Ma trận kiểm tra khoảng trống và chồng lấn

Với mỗi cặp miền liền kề, có thể dùng bảng rà soát:

| Kiểm tra | Câu hỏi | Kết quả mong muốn |
|---|---|---|
| Ngay dưới ranh giới | Giá trị thuộc miền bên trái nào? | Thuộc đúng một miền theo chính sách |
| Đúng ranh giới | Giá trị có được bao gồm không? | Có một miền sở hữu rõ ràng |
| Ngay trên ranh giới | Giá trị thuộc miền bên phải nào? | Thuộc đúng một miền theo chính sách |
| Phạm vi không có miền | Có giá trị nào lọt giữa hai miền không? | Không có gap nếu phạm vi được yêu cầu phủ kín |
| Nhiều miền cùng khớp | Có giá trị nào thỏa hai điều kiện không? | Không overlap nếu miền loại trừ lẫn nhau; nếu có, phải có ưu tiên rõ |

Việc kiểm tra các điểm lân cận thường phát hiện lỗi so sánh. Tuy nhiên, với miền phức tạp hoặc có điều kiện nhiều chiều, cần kết hợp bảng quyết định hoặc phân tích logic để chứng minh toàn bộ phạm vi được phân hoạch đúng.

## 7. Ví dụ xuyên suốt: ngưỡng điều kiện hoàn thành khóa học

Giả sử một nền tảng học trực tuyến quy định:

- Điểm cuối khóa nằm trong [0, 100].
- Người học đạt yêu cầu nếu điểm từ 60 trở lên.
- Người học phải hoàn thành tất cả bài học bắt buộc.
- Chỉ khi cả điều kiện điểm và điều kiện hoàn thành đều đạt thì hệ thống mới cho phép cấp chứng chỉ.

Các quy tắc này tạo ra hai loại biên:

1. Biên miền dữ liệu điểm: 0 và 100.
2. Biên quyết định đạt: 60.

### 7.1. Xác định miền và điều kiện

| Thành phần | Miền hoặc điều kiện | Bao gồm biên |
|---|---|---|
| Điểm hợp lệ | [0, 100] | Bao gồm 0 và 100 |
| Điểm không đạt | [0, 60) | Bao gồm 0, loại trừ 60 |
| Điểm đạt | [60, 100] | Bao gồm 60 và 100 |
| Hoàn thành bài bắt buộc | Tất cả bài bắt buộc đã hoàn thành | Chỉ trạng thái hoàn tất mới đạt |
| Quyết định cấp chứng chỉ | Điểm đạt AND hoàn thành đầy đủ | Cả hai điều kiện phải đúng |

Hai miền điểm không đạt và đạt liền kề nhau, không có khoảng trống và không chồng lấn. Giá trị 60 thuộc miền đạt.

### 7.2. Sinh test case quanh các biên

Giả sử điểm được lưu với độ chính xác hai chữ số thập phân:

| Mã test | Điểm | Bài bắt buộc | Kết quả mong đợi |
|---|---:|---|---|
| TC-CERT-01 | 59,99 | Đã hoàn thành tất cả | Không đủ điểm; không cấp chứng chỉ |
| TC-CERT-02 | 60,00 | Đã hoàn thành tất cả | Đủ điểm; cho phép cấp chứng chỉ |
| TC-CERT-03 | 60,01 | Đã hoàn thành tất cả | Đủ điểm; cho phép cấp chứng chỉ |
| TC-CERT-04 | 0,00 | Đã hoàn thành tất cả | Điểm hợp lệ nhưng không đạt; không cấp chứng chỉ |
| TC-CERT-05 | 100,00 | Đã hoàn thành tất cả | Điểm hợp lệ và đạt; cho phép cấp chứng chỉ |
| TC-CERT-06 | 100,01 | Đã hoàn thành tất cả | Điểm ngoài miền; từ chối dữ liệu |
| TC-CERT-07 | 60,00 | Còn một bài bắt buộc chưa hoàn thành | Đủ điểm nhưng chưa đủ điều kiện; không cấp chứng chỉ |

TC-CERT-07 xác minh rằng điểm đúng biên không thể bỏ qua điều kiện còn lại. Các test này không chỉ kiểm tra phép so sánh điểm mà còn kiểm tra quyết định kết hợp.

### 7.3. Kiểm tra khoảng trống và chồng lấn

Từ hai miền điểm:

- Không đạt: [0, 60)
- Đạt: [60, 100]

Ta có:

- 59,99 thuộc miền không đạt.
- 60,00 thuộc miền đạt.
- 60,01 thuộc miền đạt.
- Không có giá trị nằm giữa hai miền mà không được phân loại.
- Không có giá trị nào thuộc cả hai miền.

Nếu nhóm sửa miền không đạt thành [0, 60] mà giữ miền đạt là [60, 100], giá trị 60 sẽ thuộc cả hai. Nếu sửa thành [0, 60) và (60, 100], giá trị 60 sẽ không thuộc miền nào. Đây là hai lỗi phân hoạch điển hình.

## 8. Kết hợp giá trị biên với phân lớp tương đương

Phân lớp tương đương chia đầu vào thành các nhóm được kỳ vọng xử lý giống nhau. Phân tích giá trị biên chọn các giá trị tại ranh giới và lân cận của những nhóm đó.

Ví dụ với số lượng vé [1, 4]:

| Lớp tương đương | Miền | Đại diện hoặc giá trị biên |
|---|---|---|
| Hợp lệ | [1, 4] | 1, 2, 3, 4 |
| Không hợp lệ dưới | (-∞, 1) | 0 nếu số nguyên |
| Không hợp lệ trên | (4, +∞) | 5 nếu số nguyên |
| Sai kiểu | Không phải số nguyên | 1,5; chuỗi; giá trị boolean nếu API có thể nhận |
| Thiếu dữ liệu | Trường không được gửi | Bỏ trường khỏi request |
| Null | Trường có giá trị null | Gửi null nếu schema cho phép biểu diễn |

BVA không thay thế kiểm tra lớp sai kiểu hoặc thiếu dữ liệu. Một giá trị có thể ở ngoài miền vì vượt biên, nhưng cũng có thể không hợp lệ vì sai kiểu hoặc sai định dạng. Các nguyên nhân này có thể tạo mã lỗi khác nhau và cần lớp riêng.

## 9. Giá trị biên trong các loại dữ liệu thường gặp

### 9.1. Số tiền và đơn vị

Với số tiền, cần xác định đơn vị nhỏ nhất, đơn vị tiền tệ và quy tắc làm tròn. Ví dụ, mức miễn phí giao hàng từ 500.000 đồng có thể được định nghĩa là subtotal lớn hơn hoặc bằng 500000. Các test quanh biên là 499.999, 500.000 và 500.001 đồng nếu đơn vị nhỏ nhất là một đồng.

Nếu giá trị được lưu theo đơn vị nhỏ nhất của tiền tệ hoặc dưới dạng số thập phân, cần kiểm tra đúng độ chính xác và cách chuyển đổi. Tránh dùng số thực nhị phân cho các phép so sánh tiền nếu hệ thống quy định kiểu decimal hoặc số nguyên theo đơn vị nhỏ nhất.

### 9.2. Ngày, thời hạn và múi giờ

Với thời hạn đăng ký, cần xác định:

- Mốc bắt đầu và mốc kết thúc có bao gồm không.
- Dùng thời gian máy chủ, thời gian người dùng hay thời gian theo sự kiện nghiệp vụ.
- Múi giờ được áp dụng.
- Độ chính xác là ngày, giây hay mili giây.
- Cách xử lý khi đồng hồ lệch hoặc sự kiện đến trễ.

Ví dụ, nếu đăng ký mở từ 2026-06-01T00:00:00+07:00 đến 2026-06-30T23:59:59+07:00, cần kiểm tra trước mốc mở, đúng mốc mở, ngay sau mốc mở, trước mốc đóng, đúng mốc đóng và ngay sau mốc đóng theo độ chính xác hệ thống. Định dạng này minh họa một khoảng thời gian cụ thể; dự án cần dùng mốc và múi giờ thật từ đặc tả.

### 9.3. Độ dài chuỗi và tệp

Với trường tên tối đa 100 ký tự, hãy kiểm tra 99, 100 và 101 theo cách đếm được xác nhận. Với tệp tối đa 10 MB, cần làm rõ MB là 10^6 byte hay MiB là 2^20 byte. Kiểm tra kích thước ngay dưới, bằng và ngay trên giới hạn theo đơn vị thực tế.

Ngoài kích thước, cần xem các điều kiện khác như phần mở rộng, MIME type, nội dung thực, tên tệp và quyền truy cập. Một tệp đúng kích thước nhưng sai định dạng thuộc một lớp khác.

### 9.4. Số lượng phần tử và giới hạn phân trang

Với API phân trang có kích thước trang từ 1 đến 100:

- page_size = 0: dưới biên.
- page_size = 1: tại biên dưới.
- page_size = 100: tại biên trên.
- page_size = 101: trên biên.

Nếu page_size không được gửi, cần xác định giá trị mặc định. Nếu gửi null, chuỗi hoặc số thập phân, cần kiểm tra schema và hợp đồng lỗi. Với tổng số bản ghi đúng bằng kích thước trang, cần kiểm tra trang tiếp theo và metadata tổng số trang.

## 10. Biên trong nhiều điều kiện và quyết định kết hợp

Một chức năng có thể có nhiều trường đều có biên. Không nên tự động tạo mọi tổ hợp của tất cả giá trị biên vì số test tăng nhanh và nhiều tổ hợp không có ý nghĩa.

Hãy:

1. Xác định biên nào làm thay đổi quyết định.
2. Kiểm tra từng biên độc lập khi có thể để cô lập lỗi.
3. Kết hợp các biên có tương tác nghiệp vụ hoặc rủi ro cao.
4. Dùng bảng quyết định để liệt kê các điều kiện và hành động.
5. Dùng kiểm thử theo rủi ro để chọn tổ hợp cần kiểm tra sâu.

Ví dụ, điều kiện cấp chứng chỉ có điểm từ 60 trở lên và hoàn thành tất cả bài bắt buộc. Cần kiểm tra điểm 59,99, 60 và 60,01 với trạng thái hoàn thành đạt; đồng thời kiểm tra điểm 60 khi còn một bài chưa hoàn thành. Không cần thử mọi điểm từ 0 đến 100 với mọi tổ hợp bài học nếu các lớp tương đương và rủi ro không yêu cầu.

Nếu có hai ngưỡng gần nhau hoặc phụ thuộc nhau, ví dụ giảm giá theo tổng đơn hàng và hạng thành viên, cần kiểm tra cả biên riêng lẫn một số giao điểm nơi hai quy tắc có thể cùng thay đổi kết quả.

## 11. Các sai lầm thường gặp khi kiểm tra biên

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ thử giá trị ở giữa miền | Không phát hiện lỗi so sánh biên | Thử ngay dưới, tại và ngay trên biên |
| Không xác định biên có bao gồm | Kỳ vọng khác nhau giữa người viết test và người phát triển | Viết miền bằng ký hiệu hoặc điều kiện chính xác |
| Dùng epsilon tùy ý | Giá trị thử không tương ứng độ chính xác hệ thống | Dùng đơn vị nhỏ nhất hoặc bước biểu diễn thực tế |
| Chỉ kiểm tra biên dưới | Lỗi tại biên trên bị bỏ sót | Đánh giá từng biên độc lập |
| Không kiểm tra miền liền kề | Có thể xuất hiện khoảng trống hoặc chồng lấn | Kiểm tra giá trị hai phía và đúng ranh giới |
| Gộp null, rỗng và thiếu trường | Bỏ qua hành vi xác thực khác nhau | Tách lớp nếu hợp đồng xử lý khác |
| Bỏ qua làm tròn hoặc chuyển đổi đơn vị | Kết quả sai tại ngưỡng | Xác định độ chính xác, đơn vị và thứ tự chuyển đổi |
| Tạo mọi tổ hợp biên một cách máy móc | Bộ test lớn nhưng ít giá trị | Kết hợp phân lớp, bảng quyết định và rủi ro |
| Giả định giá trị ngoài miền luôn bị từ chối giống nhau | Bỏ sót hành vi giới hạn, giá trị mặc định hoặc chuyển đổi | Lấy kết quả từ hợp đồng đã xác nhận |

Một số hệ thống có quy tắc tự giới hạn giá trị, ví dụ yêu cầu trang 500 được chuyển về trang tối đa. Nếu đó là hành vi được đặc tả, test cần xác minh việc giới hạn thay vì kỳ vọng từ chối. Không áp đặt một cách xử lý chung cho mọi miền.

## 12. Ghi test case và truy vết biên

Mỗi test case biên nên ghi:

- Mã yêu cầu hoặc quy tắc xác định miền.
- Biểu diễn miền và trạng thái bao gồm/loại trừ của từng đầu mút.
- Kiểu dữ liệu, đơn vị và độ chính xác.
- Giá trị thử và vị trí của nó so với biên.
- Tiền điều kiện và hành động.
- Kết quả mong đợi cụ thể.
- Oracle, bằng chứng và trạng thái thực thi.

Ví dụ ma trận truy vết:

| Mã nguồn | Miền / biên | Test case | Mục tiêu |
|---|---|---|---|
| REQ-TICKET-01 | Số vé [1, 4] | TC-TICKET-01 đến TC-TICKET-06 | Kiểm tra hai biên và giá trị ngoài miền |
| REQ-CERT-02 | Điểm đạt [60, 100] | TC-CERT-01 đến TC-CERT-07 | Xác minh biên đạt và điều kiện kết hợp |
| REQ-SHIP-03 | Các mức phí liền kề | TC-SHIP-01 đến TC-SHIP-06 | Phát hiện khoảng trống hoặc chồng lấn tại ngưỡng |

Khi ngưỡng thay đổi, ví dụ điểm đạt từ 60 thành 65, cần xác định lại miền, cập nhật giá trị lân cận, các ví dụ quyết định và test case liên quan. Không chỉ thay con số trong một test vì những miền liền kề hoặc quy tắc khác có thể cũng bị ảnh hưởng.

## 13. Checklist trước khi hoàn tất thiết kế giá trị biên

- [ ] Miền giá trị được mô tả rõ bằng điều kiện hoặc khoảng.
- [ ] Đã xác định biên dưới và biên trên có bao gồm hay loại trừ.
- [ ] Đã biết kiểu dữ liệu, đơn vị và độ chính xác.
- [ ] Đã chọn giá trị ngay dưới, tại và ngay trên từng biên quan trọng.
- [ ] Các miền liền kề không có gap ngoài ý muốn.
- [ ] Các miền không overlap ngoài ý muốn.
- [ ] Giá trị thiếu, null, sai kiểu và sai định dạng được xem xét riêng.
- [ ] Đã kiểm tra ngưỡng quyết định nằm bên trong miền dữ liệu nếu có.
- [ ] Các biên tương tác được kết hợp theo quy tắc và rủi ro.
- [ ] Mỗi test case có kết quả mong đợi và oracle cụ thể.
- [ ] Test case có liên kết với nguồn và có thể cập nhật khi ngưỡng thay đổi.

## Kết luận

Phân tích giá trị biên giúp tập trung kiểm thử vào nơi hành vi có thể đổi từ hợp lệ sang không hợp lệ hoặc từ một quy tắc sang quy tắc khác. Muốn kiểm tra chính xác, cần biểu diễn rõ biên bao gồm và biên loại trừ, chọn giá trị lân cận theo kiểu dữ liệu và độ chính xác, đồng thời kiểm tra các miền liền kề có khoảng trống hay chồng lấn không. Khi kết hợp các giá trị biên với phân lớp tương đương, bảng quyết định và đánh giá rủi ro, bộ test sẽ phát hiện được nhiều lỗi điều kiện và phân miền mà các giá trị thông thường khó bộc lộ.
