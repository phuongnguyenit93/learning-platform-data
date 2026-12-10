# Chọn giá trị ngay dưới, đúng biên và ngay trên biên

Phân tích giá trị biên (*Boundary Value Analysis – BVA*) tập trung vào những điểm mà hành vi của hệ thống có thể thay đổi khi đầu vào đi từ một miền sang miền khác. Thay vì chỉ chọn một giá trị bất kỳ trong lớp hợp lệ hoặc không hợp lệ, người kiểm thử chọn giá trị sát ranh giới: **ngay dưới biên, đúng tại biên và ngay trên biên**.

Lỗi thường xuất hiện ở các phép so sánh giới hạn, phép làm tròn, điều kiện bao gồm hoặc loại trừ đầu mút, giới hạn dung lượng và cách chuyển đổi đơn vị. Ví dụ, yêu cầu cho phép đặt từ 1 đến 10 vé có thể bị triển khai sai thành `quantity < 10`, khiến giá trị 10 bị từ chối; hoặc thành `quantity >= 0`, khiến giá trị 0 được chấp nhận. Các giá trị ở sát biên giúp phát hiện những sai lệch này.

Trong thiết kế test, BVA bổ sung cho phân lớp tương đương: phân lớp xác định các nhóm hành vi, còn BVA tập trung vào các điểm chuyển giữa những nhóm đó. Bài này hướng dẫn cách xác định biên, chọn dữ liệu ở ba vị trí, xử lý kiểu dữ liệu khác nhau và biến các giá trị đã chọn thành test case có kết quả mong đợi rõ ràng.

## 1. Biên là gì và vì sao cần kiểm tra?

Biên (*boundary*) là giá trị hoặc điểm chuyển tại đó quy tắc xử lý thay đổi. Biên có thể là:

- Giới hạn nhỏ nhất hoặc lớn nhất của một trường, ví dụ số lượng từ 1 đến 10.
- Ngưỡng nghiệp vụ, ví dụ đơn hàng từ 300.000 đồng được áp dụng ưu đãi.
- Điểm chuyển giữa các mức, ví dụ phí giao hàng thay đổi khi trọng lượng vượt 5 kg.
- Ranh giới thời gian, ví dụ mã giảm giá hết hiệu lực vào một ngày hoặc thời điểm xác định.
- Giới hạn cấu trúc, ví dụ chuỗi tối đa 40 ký tự hoặc danh sách tối đa 100 phần tử.
- Giới hạn tài nguyên, ví dụ dung lượng tệp, số kết nối hoặc số yêu cầu trong một cửa sổ thời gian.

Biên quan trọng vì mã xử lý thường dùng các phép so sánh như `<`, `<=`, `>`, `>=`, phép chuyển kiểu và phép làm tròn. Chỉ một khác biệt nhỏ trong toán tử có thể làm thay đổi kết quả đúng tại ranh giới.

Ví dụ yêu cầu: số người tham gia một phiên đặt chỗ phải là số nguyên từ 1 đến 8, bao gồm cả hai đầu mút. Miền hợp lệ là:

\[
1 \le guest\_count \le 8
\]

Với số nguyên, các giá trị sát hai đầu miền là:

| Vị trí | Giá trị | Kết quả mong đợi |
|---|---:|---|
| Ngay dưới biên dưới | 0 | Từ chối |
| Đúng biên dưới | 1 | Chấp nhận |
| Ngay trên biên dưới | 2 | Chấp nhận |
| Ngay dưới biên trên | 7 | Chấp nhận |
| Đúng biên trên | 8 | Chấp nhận |
| Ngay trên biên trên | 9 | Từ chối |

Sáu giá trị này kiểm tra cả hai phía của hai đầu miền. Một giá trị ở giữa như 4 có thể được thêm để đại diện cho lớp hợp lệ, nhưng không thay thế được các phép kiểm tra biên.

## 2. Xác định đúng ranh giới từ yêu cầu

Không nên chọn giá trị biên trước khi hiểu chính xác quy tắc. Cần xác định:

1. Trường hoặc đại lượng nào bị giới hạn?
2. Giới hạn dưới và trên là bao nhiêu?
3. Đầu mút có được chấp nhận không?
4. Đơn vị nhỏ nhất có ý nghĩa là gì?
5. Biên áp dụng cho trường riêng lẻ hay phụ thuộc vào dữ liệu khác?
6. Biên được tính theo thời điểm, múi giờ, cấu hình hoặc phiên bản nào?

### Phân biệt khoảng đóng và khoảng mở

Ký hiệu khoảng giúp thể hiện đầu mút có được bao gồm hay không:

| Ký hiệu | Điều kiện | Ý nghĩa |
|---|---|---|
| `[a, b]` | `a <= x <= b` | Bao gồm cả hai đầu |
| `(a, b)` | `a < x < b` | Loại cả hai đầu |
| `[a, b)` | `a <= x < b` | Bao gồm đầu dưới, loại đầu trên |
| `(a, b]` | `a < x <= b` | Loại đầu dưới, bao gồm đầu trên |

Ví dụ, yêu cầu “đơn hàng từ 300.000 đồng trở lên” mô tả khoảng có đầu dưới được bao gồm: `amount >= 300000`. Yêu cầu “đơn hàng lớn hơn 300.000 đồng” loại trừ đúng giá trị 300.000: `amount > 300000`. Hai câu gần giống nhau nhưng có kết quả khác nhau tại biên.

Nếu yêu cầu chỉ ghi “tối đa 10” hoặc “trong vòng 30 ngày”, hãy xác nhận đầu mút và cách tính trước khi viết expected result. Không nên tự quyết định `<=` hay `<` dựa vào cách diễn đạt mơ hồ.

### Phân biệt giới hạn kỹ thuật và ngưỡng nghiệp vụ

Một trường có thể có giới hạn kỹ thuật rộng hơn giới hạn nghiệp vụ. Ví dụ API nhận số nguyên từ 0 đến 2.147.483.647, nhưng quy tắc đặt chỗ chỉ cho phép từ 1 đến 8. Cần xác định mục tiêu đang kiểm tra:

- Giới hạn nghiệp vụ: 0, 1, 8, 9.
- Giới hạn kiểu số hoặc bộ phân tích dữ liệu: giá trị âm, giá trị vượt phạm vi kiểu, số thập phân hoặc biểu diễn không hợp lệ.

Không gộp hai loại biên nếu chúng thuộc các tầng validation khác nhau. Test có thể cần xác minh API từ chối đầu vào trước khi đi vào nghiệp vụ, đồng thời kiểm tra logic nghiệp vụ ở miền giá trị hợp lệ về mặt kỹ thuật.

## 3. Chọn ba giá trị: ngay dưới, đúng biên và ngay trên

Với một biên `b`, ba vị trí cơ bản là:

- **Ngay dưới biên:** giá trị hợp lệ gần nhất nhỏ hơn `b` theo độ phân giải của miền.
- **Đúng tại biên:** chính giá trị `b`.
- **Ngay trên biên:** giá trị hợp lệ gần nhất lớn hơn `b` theo độ phân giải của miền.

Có thể biểu diễn khái quát:

\[
b-\Delta,\quad b,\quad b+\Delta
\]

Trong đó `Δ` là bước nhỏ nhất có ý nghĩa đối với miền dữ liệu. Không phải lúc nào `Δ = 1`.

### Ví dụ số nguyên

Nếu số lượng phải từ 1 đến 10, `Δ = 1`:

| Biên | Ngay dưới | Đúng biên | Ngay trên |
|---|---:|---:|---:|
| Giới hạn dưới 1 | 0 | 1 | 2 |
| Giới hạn trên 10 | 9 | 10 | 11 |

### Ví dụ tiền tệ có hai chữ số thập phân

Nếu ngưỡng là 300.000,00 đồng và hệ thống nhận chính xác đến 0,01 đồng, `Δ = 0,01`:

| Vị trí | Giá trị |
|---|---:|
| Ngay dưới ngưỡng | 299.999,99 đồng |
| Đúng ngưỡng | 300.000,00 đồng |
| Ngay trên ngưỡng | 300.000,01 đồng |

Chọn 299.999 và 300.001 sẽ bỏ qua hai giá trị sát ngưỡng nếu đơn vị nhỏ nhất là một xu. Giá trị đại diện phải phù hợp với độ chính xác mà hệ thống thực sự chấp nhận.

### Ví dụ số thập phân theo bước đo

Nếu cảm biến ghi nhận nhiệt độ đến 0,1 độ C và ngưỡng cảnh báo là 38,0 độ C, các giá trị sát biên có thể là 37,9; 38,0; 38,1. Nếu hệ thống nhận nhiều chữ số thập phân hơn, cần dùng độ phân giải thực tế thay vì mặc định 0,1.

## 4. Kiểm tra cả biên dưới và biên trên của miền

Với một khoảng hợp lệ hữu hạn `[min, max]`, nên xem xét cả hai đầu mút. Nếu chỉ kiểm tra biên dưới, lỗi ở giới hạn trên có thể bị bỏ sót.

Ví dụ trường `file_count` cho phép từ 1 đến 5 tệp:

| Test ID | Giá trị | Vị trí | Kết quả mong đợi |
|---|---:|---|---|
| BVA-FILE-01 | 0 | Dưới biên dưới | Từ chối vì không có tệp |
| BVA-FILE-02 | 1 | Đúng biên dưới | Chấp nhận |
| BVA-FILE-03 | 2 | Trên biên dưới | Chấp nhận |
| BVA-FILE-04 | 4 | Dưới biên trên | Chấp nhận |
| BVA-FILE-05 | 5 | Đúng biên trên | Chấp nhận |
| BVA-FILE-06 | 6 | Trên biên trên | Từ chối |

Nếu yêu cầu cho phép 0 tệp, biên dưới và kết quả phải được điều chỉnh. Điều quan trọng là dùng đúng quy tắc đã xác nhận, không phải áp dụng một mẫu số cố định cho mọi trường.

### Khi miền chỉ có một giá trị hoặc không có giới hạn hữu hạn

Nếu miền hợp lệ chỉ có một giá trị, ví dụ `retry_count` phải bằng 0, hãy kiểm tra giá trị đó và các giá trị lân cận theo miền biểu diễn, như -1 và 1 nếu đầu vào có thể nhận chúng.

Nếu miền không có giới hạn trên hữu hạn, hãy tìm các ngưỡng nghiệp vụ hoặc giới hạn kỹ thuật thực sự có ý nghĩa. Không nên tự tạo một “biên trên” tùy ý. Có thể kiểm tra ngưỡng tài nguyên, kiểu số, giới hạn lưu trữ hoặc giới hạn được quy định bởi dịch vụ ngoài.

## 5. Phân biệt giá trị ngay trong miền và ngay ngoài miền

Khi một quy tắc cho phép khoảng đóng `[min, max]`, bộ ba ở mỗi đầu miền có vai trò khác nhau:

| Giá trị | Quan hệ với miền | Vai trò |
|---|---|---|
| `min - Δ` | Ngoài miền | Kiểm tra từ chối phía dưới |
| `min` | Trong miền, tại đầu mút | Kiểm tra đầu dưới có được bao gồm |
| `min + Δ` | Trong miền | Kiểm tra vùng hợp lệ sát đầu dưới |
| `max - Δ` | Trong miền | Kiểm tra vùng hợp lệ sát đầu trên |
| `max` | Trong miền, tại đầu mút | Kiểm tra đầu trên có được bao gồm |
| `max + Δ` | Ngoài miền | Kiểm tra từ chối phía trên |

Với khoảng mở `(min, max)`, kết quả tại đúng `min` và `max` phải là từ chối. Các giá trị ngay bên trong mới được chấp nhận. Vì vậy, không thể sao chép expected result của khoảng đóng sang khoảng mở.

### Biên của một điều kiện không nhất thiết là biên hợp lệ của toàn hệ thống

Giả sử `quantity` được phép từ 1 đến 10, nhưng tồn kho hiện tại chỉ còn 3. Giá trị 10 nằm trong miền riêng của trường `quantity` nhưng vi phạm quy tắc tồn kho. Cần phân biệt:

- Biên miền trường: `1 <= quantity <= 10`.
- Biên quan hệ: `quantity <= available_stock`.

Để kiểm tra riêng biên trường, đặt tồn kho đủ lớn. Để kiểm tra biên quan hệ, giữ `quantity` trong miền riêng và thay đổi tồn kho sát giá trị yêu cầu. Cách tách này giúp biết chính xác quy tắc nào đang được xác minh.

## 6. Xác định bước nhỏ nhất theo kiểu dữ liệu

Việc chọn `Δ` là phần quan trọng của BVA. Giá trị ngay dưới hoặc trên phải là giá trị kế cận theo miền được chấp nhận.

| Kiểu dữ liệu | Cách xác định bước `Δ` | Ví dụ |
|---|---|---|
| Số nguyên | 1 đơn vị nếu mọi số nguyên đều hợp lệ | 10 → 9 và 11 |
| Số thập phân cố định | Đơn vị nhỏ nhất được hỗ trợ | 10,00 → 9,99 và 10,01 |
| Tiền tệ | Đơn vị tiền nhỏ nhất mà hệ thống nhận | 300.000,00 → 299.999,99 và 300.000,01 |
| Phần trăm nguyên | 1 điểm phần trăm nếu chỉ nhận số nguyên | 20% → 19% và 21% |
| Ngày lịch | Một ngày | 12/06 → 11/06 và 13/06 |
| Timestamp | Độ chính xác được hỗ trợ, ví dụ 1 ms | 10:00:00.000 → 09:59:59.999 và 10:00:00.001 |
| Độ dài chuỗi | Một đơn vị đếm độ dài theo hợp đồng | 40 ký tự → 39 và 41 |
| Số phần tử | Một phần tử | 5 mục → 4 và 6 |

### Số thực và sai số biểu diễn

Số thực nhị phân có thể không biểu diễn chính xác một số thập phân như 0,1. Nếu nghiệp vụ yêu cầu tiền tệ chính xác, nên xác định cách hệ thống biểu diễn và làm tròn, thường bằng số nguyên theo đơn vị nhỏ nhất hoặc kiểu decimal phù hợp.

Khi kiểm thử số thực, hãy dùng giá trị đầu vào có thể biểu diễn theo hợp đồng và xác định rõ cách so sánh. Nếu expected result là gần đúng, phải có dung sai được phê duyệt. Không nên để sai số máy tính làm mờ đi biên nghiệp vụ.

### Chuỗi và Unicode

Với chuỗi tối đa 40 ký tự, giá trị ngay dưới, đúng và trên có thể là độ dài 39, 40 và 41. Tuy nhiên, cần xác định “ký tự” được đếm theo byte, code point hay ký tự hiển thị. Một ký tự tiếng Việt có dấu hoặc emoji có thể chiếm nhiều byte hoặc nhiều code point.

Nếu giới hạn áp dụng theo byte UTF-8, hãy tạo dữ liệu có độ dài byte sát biên. Nếu giới hạn áp dụng theo code point, hãy chọn chuỗi có số code point đúng biên. Đây là hai mục tiêu khác nhau và có thể cần test riêng.

## 7. Kiểm tra biên của ngày và thời điểm

Ngày và thời điểm có nhiều yếu tố làm thay đổi giá trị kế cận: múi giờ, định dạng, độ chính xác và quy tắc ngày lịch.

Ví dụ mã giảm giá có hiệu lực trong khoảng từ ngày 1 đến hết ngày 30 tháng 6 theo múi giờ nghiệp vụ. Cần làm rõ:

- Ngày kết thúc có bao gồm toàn bộ ngày 30/6 không?
- Hệ thống lưu ngày lịch hay timestamp?
- Múi giờ nào quyết định thời điểm hết hạn?
- Nếu API nhận timestamp, độ chính xác nhỏ nhất là giây hay mili giây?

Nếu chính sách kết thúc vào đúng thời điểm `2027-06-30T23:59:59+07:00`, các giá trị sát biên theo độ chính xác mili giây có thể là:

| Vị trí | Timestamp |
|---|---|
| Ngay trước thời điểm kết thúc | `2027-06-30T23:59:58.999+07:00` |
| Đúng thời điểm kết thúc | `2027-06-30T23:59:59.000+07:00` |
| Ngay sau thời điểm kết thúc | `2027-06-30T23:59:59.001+07:00` |

Kết quả tại đúng thời điểm kết thúc phụ thuộc chính sách có bao gồm đầu mút hay không. Nếu quy tắc là hết hiệu lực tại thời điểm `T`, thường cần xác định rõ hệ thống chấp nhận khi `now < T` hay `now <= T`.

### Ngày nhuận, chuyển ngày và múi giờ

Với ngày lịch, có thể cần kiểm tra ngày cuối tháng, ngày nhuận và chuyển năm. Với timestamp, cần xét offset và múi giờ. Hai chuỗi timestamp khác nhau có thể biểu diễn cùng một thời điểm tuyệt đối.

Không nên giả định một ngày có đúng 24 giờ ở mọi múi giờ. Ở vùng có chuyển đổi giờ mùa hè, một ngày địa phương có thể có thời lượng khác 24 giờ. Hãy thiết kế test theo múi giờ và quy tắc lịch mà sản phẩm hỗ trợ.

## 8. Kiểm tra biên của độ dài, số phần tử và dung lượng

Nhiều yêu cầu không giới hạn một số đo đơn giản mà giới hạn kích thước của một cấu trúc.

### Độ dài chuỗi

Giả sử trường `display_name` cho phép từ 2 đến 40 ký tự:

| Độ dài | Vị trí | Kết quả |
|---:|---|---|
| 1 | Ngay dưới biên dưới | Từ chối |
| 2 | Đúng biên dưới | Chấp nhận |
| 3 | Ngay trên biên dưới | Chấp nhận |
| 39 | Ngay dưới biên trên | Chấp nhận |
| 40 | Đúng biên trên | Chấp nhận |
| 41 | Ngay trên biên trên | Từ chối |

Nên kiểm tra riêng chuỗi rỗng, chỉ có khoảng trắng và ký tự Unicode nếu chúng thuộc các lớp có quy tắc riêng.

### Số phần tử trong danh sách

Nếu API cho phép `page_size` từ 1 đến 100, các giá trị 0, 1, 2, 99, 100 và 101 giúp kiểm tra hai đầu miền. Cần xác minh cả số phần tử thực trả về, metadata phân trang và hành vi khi yêu cầu vượt giới hạn: từ chối, giới hạn về 100 hay dùng giá trị mặc định phải theo hợp đồng.

### Kích thước tệp

Nếu tệp tối đa 10 MiB, phải xác định MiB theo 1.048.576 byte và kiểm tra kích thước byte thực tế:

| Kích thước | Vị trí |
|---:|---|
| 10 MiB - 1 byte | Ngay dưới giới hạn |
| 10 MiB | Đúng giới hạn |
| 10 MiB + 1 byte | Ngay trên giới hạn |

Chỉ nhìn tên tệp hoặc dung lượng hiển thị đã làm tròn không đủ để xác nhận biên. Hãy dùng kích thước byte chính xác và kiểm tra cả kết quả upload, lưu trữ và phản hồi API.

## 9. Biên nội bộ và nhiều ngưỡng trong cùng một miền

Không phải chỉ giới hạn nhỏ nhất và lớn nhất mới là biên. Một quy tắc có thể có nhiều ngưỡng nội bộ làm thay đổi kết quả.

Ví dụ phí giao hàng theo trọng lượng:

| Trọng lượng | Phí |
|---|---:|
| Từ 0 đến 5 kg | 20.000 đồng |
| Trên 5 đến 10 kg | 35.000 đồng |
| Trên 10 kg | 50.000 đồng |

Các điểm chuyển là 5 kg và 10 kg. Nếu hệ thống nhận chính xác đến 0,1 kg, cần chọn:

| Biên | Ngay dưới | Đúng biên | Ngay trên |
|---|---:|---:|---:|
| 5 kg | 4,9 kg | 5,0 kg | 5,1 kg |
| 10 kg | 9,9 kg | 10,0 kg | 10,1 kg |

Expected result phải theo đúng cách diễn đạt của các khoảng. “Trên 5 đến 10 kg” có nghĩa 5,0 thuộc mức trước, còn 5,1 thuộc mức tiếp theo; 10,0 vẫn thuộc mức thứ hai, 10,1 thuộc mức thứ ba.

### Ngưỡng tính lũy tiến

Nếu phí hoặc thuế được tính theo từng phần của miền thay vì áp một mức cho toàn bộ giá trị, cần hiểu công thức trước khi chọn expected result. Ví dụ tính phí theo từng bậc có thể khác với việc chọn một mức phí duy nhất dựa trên tổng trọng lượng. BVA vẫn chọn quanh các điểm chuyển, nhưng kết quả phải tính theo công thức nghiệp vụ đã xác nhận.

## 10. Chọn biên cho điều kiện phụ thuộc nhiều trường

Một trường có thể bị giới hạn bởi trường khác. Khi đó, biên không phải hằng số mà thay đổi theo dữ liệu liên quan.

Ví dụ số trẻ không được vượt tổng số khách:

\[
0 \le child\_count \le party\_size
\]

Nếu `party_size = 4`, biên trên của `child_count` là 4. Ba giá trị cần chọn quanh biên này là 3, 4 và 5. Trong đó 3 và 4 hợp lệ, 5 không hợp lệ.

| `party_size` | `child_count` | Vị trí so với biên quan hệ | Kết quả |
|---:|---:|---|---|
| 4 | 3 | Ngay dưới biên trên | Chấp nhận |
| 4 | 4 | Đúng biên trên | Chấp nhận |
| 4 | 5 | Ngay trên biên trên | Từ chối |

Để kiểm tra biên dưới, dùng `child_count` bằng -1, 0 và 1 nếu miền biểu diễn cho phép đầu vào đó. Cần giữ `party_size` hợp lệ để không tạo thêm lỗi không liên quan.

### Biên có điều kiện

Ví dụ số lượng đặt mua không được vượt tồn kho:

\[
1 \le quantity \le available\_stock
\]

Với tồn kho là 3, bộ ba quanh biên quan hệ là 2, 3 và 4. Khi tồn kho thay đổi, biên cũng thay đổi. Test nên chuẩn bị tồn kho cụ thể và xác minh trạng thái trước khi gửi yêu cầu.

Nếu tồn kho có thể thay đổi đồng thời, một test tuần tự với số lượng cố định không đủ để kiểm tra tranh chấp. Cần một test đồng thời riêng, đồng bộ các yêu cầu và xác minh bất biến tồn kho không âm.

## 11. Chọn biên cho nhiều đầu vào mà không tạo tổ hợp quá lớn

Một chức năng có thể có nhiều trường đều có biên. Nếu mỗi trường có sáu giá trị quanh hai đầu miền, số tổ hợp đầy đủ tăng rất nhanh.

Ví dụ biểu mẫu có `age`, `income` và `loan_term`, mỗi trường có hai biên. Kiểm tra mọi tổ hợp có thể tốn nhiều test và khó xác định nguyên nhân nếu nhiều trường cùng sai.

Một cách tiếp cận thực tế:

1. Kiểm tra biên từng trường, giữ các trường còn lại ở giá trị hợp lệ ổn định.
2. Kiểm tra các biên liên trường khi có ràng buộc phụ thuộc.
3. Dùng bảng quyết định cho tổ hợp điều kiện nghiệp vụ quan trọng.
4. Dùng pairwise hoặc kỹ thuật tổ hợp khi nhiều yếu tố có tương tác và giả định phù hợp.
5. Ưu tiên các tổ hợp có rủi ro cao hoặc từng gây lỗi.

Không nên áp dụng pairwise để thay thế các tổ hợp đã biết là bắt buộc. Nếu lỗi chỉ xuất hiện khi ba điều kiện cùng ở biên, cần có test cho tổ hợp đó.

### Kỹ thuật thay đổi một yếu tố mỗi lần

Khi kiểm tra một biên cụ thể, giữ các đầu vào khác ở giá trị hợp lệ và cố định. Cách này giúp cô lập nguyên nhân:

| Test | `quantity` | `available_stock` | Mục tiêu |
|---|---:|---:|---|
| BVA-STOCK-01 | 2 | 3 | Ngay dưới biên quan hệ |
| BVA-STOCK-02 | 3 | 3 | Đúng biên quan hệ |
| BVA-STOCK-03 | 4 | 3 | Ngay trên biên quan hệ |

Sau khi xác minh riêng từng biên, có thể bổ sung test kết hợp khi rủi ro cho thấy nhiều trường tương tác.

## 12. Lựa chọn số điểm kiểm tra: hai giá trị và ba giá trị

Trong tài liệu kiểm thử có các cách gọi như BVA hai giá trị và BVA ba giá trị. Cách triển khai cụ thể có thể khác nhau giữa giáo trình hoặc quy ước dự án, vì vậy cần ghi rõ tập giá trị được chọn thay vì chỉ ghi tên kỹ thuật.

- **Cách chọn hai giá trị:** chọn hai giá trị kề nhau ở hai phía của một biên để xác minh điểm chuyển hành vi. Với biên của khoảng đóng, có thể chọn giá trị biên và giá trị gần nhất ở phía bên kia.
- **Cách chọn ba giá trị:** chọn giá trị ngay dưới, đúng tại và ngay trên biên để kiểm tra cả hai phía cùng cách xử lý chính xác tại đầu mút.

Ví dụ ngưỡng tối thiểu 300.000 đồng, đơn vị 1 đồng:

| Cách chọn | Giá trị | Mục tiêu |
|---|---|---|
| Hai điểm | 299.999 và 300.000 | Kiểm tra chuyển từ chưa đạt sang đạt tại ngưỡng |
| Ba điểm | 299.999, 300.000 và 300.001 | Kiểm tra cả phía dưới, đúng ngưỡng và phía trên |

Với rủi ro cao hoặc logic so sánh dễ sai, ba điểm thường cung cấp bằng chứng rõ hơn. Với nhiều biên và giới hạn thời gian, nhóm có thể chọn hai điểm cho một số biên theo chiến lược đã thống nhất. Hãy ghi lý do và tránh tuyên bố đã kiểm tra ba phía nếu thực tế chỉ chạy hai giá trị.

## 13. Tạo test case có truy vết từ giá trị biên

Mỗi giá trị được chọn nên liên kết với biên, yêu cầu và kết quả kỳ vọng. Một bảng thiết kế ban đầu có thể gồm:

| Requirement ID | Field / rule | Boundary ID | Position | Test data | Expected result | Test case ID |
|---|---|---|---|---:|---|---|
| REQ-BOOK-01 | `guest_count` từ 1 đến 8 | BND-GUEST-MIN | Dưới | 0 | Từ chối | TC-BVA-001 |
| REQ-BOOK-01 | `guest_count` từ 1 đến 8 | BND-GUEST-MIN | Tại | 1 | Chấp nhận | TC-BVA-002 |
| REQ-BOOK-01 | `guest_count` từ 1 đến 8 | BND-GUEST-MIN | Trên | 2 | Chấp nhận | TC-BVA-003 |
| REQ-BOOK-01 | `guest_count` từ 1 đến 8 | BND-GUEST-MAX | Dưới | 7 | Chấp nhận | TC-BVA-004 |
| REQ-BOOK-01 | `guest_count` từ 1 đến 8 | BND-GUEST-MAX | Tại | 8 | Chấp nhận | TC-BVA-005 |
| REQ-BOOK-01 | `guest_count` từ 1 đến 8 | BND-GUEST-MAX | Trên | 9 | Từ chối | TC-BVA-006 |

### Ví dụ test case đầy đủ

| Thuộc tính | Giá trị |
|---|---|
| Test case ID | TC-BVA-002 |
| Tiêu đề | Hệ thống chấp nhận số khách đúng giới hạn dưới |
| Requirement | REQ-BOOK-01 |
| Boundary ID | BND-GUEST-MIN |
| Vị trí | Đúng tại biên dưới |
| Kỹ thuật | Boundary Value Analysis, ba giá trị |
| Tiền điều kiện | Phòng còn đủ chỗ; khách hàng có quyền đặt; khung giờ hợp lệ |
| Dữ liệu | `guest_count = 1`; miền được phép từ 1 đến 8 |
| Bước 1 | Gửi yêu cầu đặt chỗ với một khách |
| Kết quả bước 1 | Hệ thống tiếp nhận yêu cầu theo luồng hợp lệ |
| Kết quả cuối | Đặt chỗ được tạo hoặc chuyển sang trạng thái hợp lệ theo workflow; số khách lưu là 1 |
| Bằng chứng | Request/response, mã đặt chỗ và dữ liệu chi tiết |

Kết quả cuối phải theo workflow đã được xác nhận. Nếu hệ thống cần xác nhận thủ công, không nên kỳ vọng trạng thái `CONFIRMED` ngay sau khi gửi yêu cầu.

## 14. Dùng giá trị biên để kiểm tra nhiều lớp quan sát

Một đầu vào tại biên có thể được xử lý qua nhiều tầng. Ví dụ upload tệp tối đa 10 MiB có thể đi qua trình duyệt, API gateway, dịch vụ upload và kho lưu trữ.

Khi thiết kế test, hãy xác định nơi cần quan sát:

- Giao diện có cho chọn tệp đúng giới hạn không?
- API có chấp nhận hoặc từ chối đúng kích thước không?
- Dịch vụ có lưu đúng số byte không?
- Metadata có phản ánh kích thước thực tế không?
- Tệp vượt giới hạn có bị lưu một phần hoặc tạo bản ghi mồ côi không?
- Lỗi có được trả về nhất quán giữa các tầng không?

Nếu chỉ kiểm tra thông báo trên giao diện, test có thể bỏ sót việc API vẫn nhận tệp vượt giới hạn. Ngược lại, nếu chỉ kiểm tra API, có thể bỏ sót giao diện cắt hoặc làm tròn kích thước trước khi gửi.

## 15. Ưu tiên giá trị biên theo rủi ro

Không phải mọi biên đều có mức rủi ro giống nhau. Khi thời gian hạn chế, hãy ưu tiên biên có hậu quả lỗi lớn hoặc có khả năng chứa lỗi cao.

Các dấu hiệu cần ưu tiên:

- Biên ảnh hưởng đến tiền, số dư, hạn mức hoặc dữ liệu tài chính.
- Biên điều khiển quyền, giới hạn truy cập hoặc điều kiện an toàn.
- Biên vừa thay đổi trong phiên bản hiện tại.
- Biên có lịch sử lỗi do toán tử so sánh hoặc làm tròn.
- Biên nằm ở ranh giới giữa hai dịch vụ hoặc hai kiểu dữ liệu.
- Biên có thể gây mất dữ liệu, tạo giao dịch trùng hoặc vượt tài nguyên.

Ví dụ:

| Biên | Hậu quả nếu sai | Mức ưu tiên gợi ý |
|---|---|---|
| Số tiền tối thiểu để thanh toán | Giao dịch sai hoặc thất thu | Rất cao |
| Số lần thử đăng nhập | Khóa tài khoản sai hoặc cho phép dò mật khẩu | Rất cao |
| Số ký tự của mô tả phụ | Cắt nội dung hiển thị | Thấp hơn |
| Số kết nối tối đa | Từ chối dịch vụ hoặc quá tải | Cao |

Mức ưu tiên cần căn cứ vào rủi ro sản phẩm, không chỉ dựa vào kiểu dữ liệu. Một trường số nhỏ có thể quan trọng hơn một tệp dung lượng lớn nếu nó quyết định quyền hoặc số tiền.

## 16. Những lỗi thường gặp khi chọn giá trị biên

- **Chọn bước sai:** dùng `b - 1` cho trường tiền có độ chính xác 0,01 hoặc cho timestamp có độ chính xác mili giây.
- **Bỏ qua đúng tại biên:** chỉ kiểm tra giá trị dưới và trên, không xác minh đầu mút có được bao gồm.
- **Chỉ kiểm tra một đầu miền:** bỏ sót giới hạn trên hoặc dưới còn lại.
- **Nhầm khoảng đóng và khoảng mở:** expected result tại biên không khớp quy tắc.
- **Dùng giá trị đại diện ở giữa thay cho giá trị sát biên:** không phát hiện lỗi toán tử so sánh.
- **Bỏ qua biên nội bộ:** chỉ kiểm tra min/max dù có nhiều ngưỡng phân loại hoặc tính phí.
- **Không cố định trường phụ thuộc:** test biên bị ảnh hưởng bởi tồn kho, quyền, trạng thái hoặc cấu hình khác.
- **Nhầm đơn vị:** byte với KiB/MiB, phần trăm với tỷ lệ, ngày lịch với timestamp.
- **Không xét múi giờ và độ chính xác:** kết quả hết hạn thay đổi theo môi trường.
- **Chọn quá nhiều tổ hợp:** số test tăng mạnh mà không có ưu tiên rủi ro hoặc mục tiêu rõ.
- **Bỏ qua tác động sau từ chối:** đầu vào vượt biên bị từ chối nhưng hệ thống vẫn tạo bản ghi hoặc giữ tài nguyên.

## 17. Checklist rà soát bộ giá trị biên

Trước khi hoàn tất thiết kế, hãy kiểm tra:

| Tiêu chí | Câu hỏi |
|---|---|
| Nguồn biên | Biên có được suy ra từ yêu cầu hoặc hợp đồng đã xác nhận không? |
| Đầu mút | Biên có được bao gồm hay loại trừ? |
| Hai phía | Đã chọn giá trị ngay dưới, tại và ngay trên chưa? |
| Bước `Δ` | Đơn vị nhỏ nhất có ý nghĩa đã được xác định chưa? |
| Hai đầu miền | Cả biên dưới và biên trên đã được xem xét chưa? |
| Biên nội bộ | Có ngưỡng chuyển mức hoặc nhánh khác bên trong miền không? |
| Kiểu dữ liệu | Có vấn đề độ chính xác, làm tròn, Unicode hoặc múi giờ không? |
| Phụ thuộc | Các trường khác đã được cố định hoặc chọn có chủ đích chưa? |
| Expected result | Kết quả tại từng vị trí có rõ và nhất quán với quy tắc không? |
| Tác động phụ | Trường hợp bị từ chối có tránh tạo dữ liệu hoặc giữ tài nguyên không? |
| Truy vết | Mỗi test liên kết với yêu cầu, biên và rủi ro chưa? |
| Ưu tiên | Các biên rủi ro cao đã được chọn trước chưa? |

Nếu chưa xác định được đầu mút hoặc độ phân giải, hãy ghi điểm cần làm rõ. Không nên tự chọn giá trị sát biên rồi gán kết quả kỳ vọng khi quy tắc vẫn còn mơ hồ.

## 18. Quy trình thực hành

Khi thiết kế test giá trị biên cho một yêu cầu, hãy làm theo trình tự:

1. Xác định trường, đại lượng hoặc quy tắc có giới hạn.
2. Xác nhận giới hạn dưới, giới hạn trên, các ngưỡng nội bộ và tính bao gồm đầu mút.
3. Xác định đơn vị nhỏ nhất hoặc độ phân giải `Δ` theo hợp đồng dữ liệu.
4. Chọn giá trị ngay dưới, đúng tại và ngay trên từng biên cần kiểm tra.
5. Với miền hữu hạn, xem xét cả biên dưới và biên trên; với nhiều mức, xem xét từng điểm chuyển.
6. Cố định các trường khác ở trạng thái hợp lệ để cô lập biên đang kiểm tra.
7. Bổ sung test cho quan hệ liên trường và tổ hợp rủi ro cao.
8. Ghi test case với dữ liệu, tiền điều kiện, bước, kết quả mong đợi và bằng chứng.
9. Ưu tiên các biên có ảnh hưởng lớn và liên kết test với yêu cầu, rủi ro.
10. Rà soát lại khi giới hạn, đơn vị, độ chính xác hoặc chính sách thay đổi.

Một bộ test giá trị biên tốt cho thấy rõ mỗi ranh giới được kiểm tra ở phía dưới, tại chính điểm chuyển và phía trên theo độ phân giải phù hợp. Khi expected result được gắn với quy tắc đã xác nhận và các điều kiện khác được kiểm soát, BVA giúp phát hiện lỗi giới hạn với số test vừa phải và tạo bằng chứng dễ truy vết.
