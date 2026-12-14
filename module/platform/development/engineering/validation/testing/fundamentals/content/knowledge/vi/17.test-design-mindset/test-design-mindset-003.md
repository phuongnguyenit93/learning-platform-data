# Giá trị biên và các điểm dễ sai ở ranh giới

## Mục tiêu học tập

Nhiều lỗi phần mềm không xuất hiện ở một giá trị thông thường mà tập trung tại nơi quy tắc thay đổi: ngay mức tối thiểu, đúng mức tối đa, thời điểm bắt đầu hiệu lực, điểm chuyển giữa hai trạng thái hoặc số lượng phần tử vừa đủ để hệ thống đổi cách xử lý. Một điều kiện dùng nhầm dấu lớn hơn thay cho lớn hơn hoặc bằng có thể khiến mọi trường hợp thông thường đều đúng nhưng trường hợp đúng ngưỡng lại sai.

Phân tích giá trị biên giúp chọn những dữ liệu gần ranh giới để phát hiện loại lỗi này. Kỹ thuật không chỉ áp dụng cho số; nó còn hữu ích với độ dài chuỗi, ngày giờ, số lượng phần tử, giới hạn dung lượng, phân trang, trạng thái và quy tắc nghiệp vụ.

Sau bài học, người học có thể:

- Giải thích giá trị biên, miền giá trị và điểm chuyển giữa các miền.
- Xác định biên dưới, biên trên, biên bao gồm và biên loại trừ từ yêu cầu.
- Thiết kế ca kiểm thử tại biên, ngay dưới biên và ngay trên biên.
- Phân biệt phân tích giá trị biên với phân vùng tương đương và kiểm thử tình huống đặc biệt.
- Áp dụng phân tích biên cho số, chuỗi, ngày giờ, tập hợp, phân trang, giới hạn và trạng thái.
- Nhận diện lỗi do so sánh, làm tròn, kiểu dữ liệu, đơn vị, múi giờ và xử lý giá trị rỗng.
- Chọn phạm vi kiểm thử biên theo rủi ro, xác định expected result và ghi nhận bằng chứng.

## 1. Giá trị biên là gì?

**Giá trị biên (boundary value)** là giá trị nằm tại ranh giới hoặc gần ranh giới giữa các miền mà hệ thống xử lý theo những quy tắc khác nhau. **Phân tích giá trị biên (boundary value analysis, BVA)** là kỹ thuật thiết kế kiểm thử tập trung vào các giá trị đó.

Ví dụ, một biểu mẫu chấp nhận tuổi từ 18 đến 60, bao gồm cả hai đầu mút. Miền hợp lệ là:

    18 <= age <= 60

Các điểm quan trọng là:

- 17: ngay dưới biên dưới, không hợp lệ.
- 18: đúng biên dưới, hợp lệ.
- 19: ngay trên biên dưới, hợp lệ.
- 59: ngay dưới biên trên, hợp lệ.
- 60: đúng biên trên, hợp lệ.
- 61: ngay trên biên trên, không hợp lệ.

Nếu lập trình viên viết điều kiện tuổi lớn hơn 18 thay vì lớn hơn hoặc bằng 18, giá trị 19 và các giá trị thông thường vẫn có thể được chấp nhận, nhưng tuổi 18 bị từ chối sai. Nếu điều kiện trên viết nhỏ hơn 60 thay vì nhỏ hơn hoặc bằng 60, tuổi 60 bị từ chối. Kiểm tra vài giá trị ở giữa miền sẽ không phát hiện các lỗi này.

### 1.1. Ranh giới tạo ra sự thay đổi trong hành vi

Một ranh giới có thể phân chia:

- Hợp lệ và không hợp lệ.
- Được phép và bị từ chối.
- Miễn phí và có tính phí.
- Mức thuế này và mức thuế khác.
- Trạng thái trước và sau một sự kiện.
- Trang dữ liệu trước và trang dữ liệu kế tiếp.
- Tệp được chấp nhận và tệp vượt giới hạn.
- Còn quota và hết quota.

Điểm cần kiểm tra không chỉ là con số tại biên. Cần xác minh cả cách hệ thống xử lý ngay trước và ngay sau biên, vì điều kiện so sánh, chuyển đổi kiểu, làm tròn hoặc thứ tự xử lý có thể gây sai lệch.

### 1.2. Biên không nhất thiết là một số nguyên

Biên có thể là:

- Một số tiền có phần thập phân.
- Một thời điểm chính xác đến mili giây.
- Độ dài chuỗi tính theo ký tự, byte hoặc grapheme.
- Kích thước tệp tính theo byte.
- Số bản ghi trong một trang.
- Một trạng thái như từ Chờ thanh toán sang Đã thanh toán.
- Một điều kiện nghiệp vụ như số lần thử còn lại chuyển từ 1 về 0.

Trước khi chọn dữ liệu, cần xác định đơn vị và cách biểu diễn chính xác của miền.

## 2. Xác định miền giá trị và loại biên

Trước khi viết test case, hãy chuyển yêu cầu thành một biểu thức hoặc quy tắc rõ ràng.

### 2.1. Biên bao gồm và biên loại trừ

Hai quy tắc sau khác nhau:

| Quy tắc | Biểu thức | Giá trị đúng tại biên |
| --- | --- | --- |
| Bao gồm hai đầu mút | min <= x và x <= max | min và max hợp lệ |
| Loại trừ hai đầu mút | min < x và x < max | min và max không hợp lệ |

Các quy tắc hỗn hợp cũng thường gặp:

- min <= x < max: bao gồm biên dưới, loại trừ biên trên.
- min < x <= max: loại trừ biên dưới, bao gồm biên trên.

Không suy đoán dấu so sánh từ cách diễn đạt tự nhiên như “trên”, “từ”, “đến”, “không quá” nếu chính sách chưa định nghĩa rõ. Ví dụ, “từ 18 tuổi” thường hàm ý bao gồm 18, nhưng nếu yêu cầu pháp lý hoặc nghiệp vụ có cách tính tuổi theo ngày sinh thì cần xác nhận cách xác định tuổi chính xác.

### 2.2. Biên dưới, biên trên và biên nội bộ

- **Biên dưới (lower boundary):** điểm thấp nhất mà một miền bắt đầu.
- **Biên trên (upper boundary):** điểm cao nhất mà một miền kết thúc.
- **Biên nội bộ:** điểm chuyển giữa hai miền hoặc hai quy tắc nằm trong toàn bộ miền dữ liệu.

Ví dụ bảng phí giao hàng:

| Giá trị đơn hàng | Phí giao hàng |
| --- | ---: |
| Dưới 500.000 VND | 30.000 VND |
| Từ 500.000 đến dưới 1.000.000 VND | 15.000 VND |
| Từ 1.000.000 VND trở lên | 0 VND |

Ở đây có hai biên nội bộ: 500.000 và 1.000.000 VND. Cả hai đều cần được kiểm tra từ hai phía, không chỉ kiểm tra mức tối thiểu và tối đa của toàn bộ miền.

### 2.3. Miền liên tục và miền rời rạc

Với miền rời rạc như số lượng sản phẩm nguyên, giá trị liền kề thường là n-1, n và n+1. Với miền liên tục như số tiền có phần thập phân hoặc thời gian, “ngay dưới” và “ngay trên” cần dựa trên độ chính xác mà hệ thống chấp nhận.

Ví dụ:

- Số lượng nguyên: 0, 1, 2.
- Số tiền chính xác đến 0,01: 99,99; 100,00; 100,01.
- Thời gian chính xác đến giây: 09:59:59; 10:00:00; 10:00:01.

Nếu hệ thống lưu số tiền theo đơn vị đồng nguyên, không nên tự tạo giá trị 99,99 VND nếu dữ liệu đó không thể được biểu diễn hoặc không hợp lệ theo hợp đồng.

## 3. Chọn các giá trị cần kiểm tra

Một cách phổ biến là chọn giá trị ngay dưới biên, đúng tại biên và ngay trên biên. Với một biên ở mức B và độ phân giải nhỏ nhất hợp lệ là delta:

    B - delta, B, B + delta

Delta không phải lúc nào cũng bằng 1. Nó phụ thuộc kiểu dữ liệu, đơn vị và quy tắc làm tròn.

### 3.1. BVA hai giá trị

Một số cách tiếp cận cơ bản chọn hai giá trị ở hai phía của biên:

- Một giá trị ngay phía trong miền hợp lệ.
- Một giá trị ngay phía ngoài miền hợp lệ.

Ví dụ miền hợp lệ từ 1 đến 100:

| Biên | Giá trị trong miền | Giá trị ngoài miền |
| --- | ---: | ---: |
| Biên dưới | 1 | 0 |
| Biên trên | 100 | 101 |

Cách chọn này hữu ích khi cần tập trung vào ranh giới hợp lệ/không hợp lệ với số ca ít.

### 3.2. BVA ba giá trị

Với mỗi biên, kiểm tra cả hai phía và chính điểm biên:

| Biên | Ngay dưới | Tại biên | Ngay trên |
| --- | ---: | ---: | ---: |
| Biên dưới 1 | 0 | 1 | 2 |
| Biên trên 100 | 99 | 100 | 101 |

Cách này giúp phát hiện lỗi lệch một đơn vị và lỗi xử lý riêng tại đúng điểm chuyển. Khi rủi ro cao, dữ liệu không nguyên hoặc có nhiều điều kiện tương tác, ba giá trị thường cung cấp bằng chứng tốt hơn.

### 3.3. Ví dụ: độ dài tên hiển thị

Yêu cầu: tên hiển thị phải dài từ 2 đến 30 ký tự, bao gồm cả hai đầu mút.

| Dữ liệu | Độ dài | Mục đích | Kỳ vọng |
| --- | ---: | --- | --- |
| A | 1 | Ngay dưới biên dưới | Từ chối |
| AB | 2 | Đúng biên dưới | Chấp nhận |
| ABC | 3 | Ngay trên biên dưới | Chấp nhận |
| 29 ký tự | 29 | Ngay dưới biên trên | Chấp nhận |
| 30 ký tự | 30 | Đúng biên trên | Chấp nhận |
| 31 ký tự | 31 | Ngay trên biên trên | Từ chối |

Với Unicode, cần xác định “ký tự” được tính như thế nào. Một chữ có dấu có thể gồm nhiều code point; emoji có thể gồm nhiều code point hoặc chuỗi ghép. Nếu sản phẩm đếm byte, code point hay grapheme cluster khác nhau, expected result phải phản ánh định nghĩa đã được xác nhận.

### 3.4. Không chỉ chọn giá trị đẹp

Giá trị như 10, 20 hoặc 50 thường dễ thử nhưng không nhất thiết nằm gần ranh giới. Nếu yêu cầu có ngưỡng 10.000, hãy kiểm tra quanh 10.000 thay vì chỉ thử 1.000 và 20.000. Dữ liệu cần được chọn để phân biệt được hai phía của quy tắc.

## 4. Quy trình thiết kế kiểm thử giá trị biên

Có thể áp dụng quy trình sau cho mỗi yêu cầu:

1. **Đọc căn cứ:** xác định yêu cầu, quy tắc hoặc hợp đồng quy định miền.
2. **Làm rõ đơn vị:** số nguyên, số thập phân, byte, ký tự, ngày, thời gian hay số lượng phần tử.
3. **Xác định các miền:** miền hợp lệ, không hợp lệ và các miền có hành vi khác nhau.
4. **Liệt kê ranh giới:** biên dưới, biên trên và mọi điểm chuyển nội bộ.
5. **Xác định delta:** giá trị nhỏ nhất có thể biểu diễn hợp lệ ở hai phía.
6. **Chọn bộ giá trị:** dưới biên, tại biên, trên biên; thêm trường hợp xa biên nếu rủi ro yêu cầu.
7. **Xác định oracle:** kết quả mong đợi độc lập cho từng giá trị.
8. **Chuẩn bị dữ liệu và trạng thái:** bảo đảm có thể thiết lập chính xác giá trị biên.
9. **Thực thi và ghi bằng chứng:** lưu đầu vào, phiên bản, kết quả, trạng thái và dữ liệu quan sát.
10. **Đánh giá khoảng trống:** xem còn biên, miền hoặc tương tác nào chưa được kiểm tra.

~~~mermaid
flowchart TD
    R[Yêu cầu / quy tắc] --> U[Làm rõ đơn vị và độ chính xác]
    U --> P[Chia miền và xác định biên]
    P --> D[Chọn dưới biên, tại biên, trên biên]
    D --> O[Xác định expected result]
    O --> T[Chuẩn bị dữ liệu và môi trường]
    T --> E[Thực thi và thu bằng chứng]
    E --> A[Đánh giá kết quả và khoảng trống]
    A -->|Thiếu biên hoặc phát hiện rủi ro| P
    A -->|Đủ trong phạm vi| C[Kết luận có giới hạn]
~~~

## 5. Ví dụ xuyên suốt: ngưỡng miễn phí giao hàng

Giả sử yêu cầu đã được xác nhận:

- Đơn thuộc vùng giao tiêu chuẩn có giá trị hàng hóa dưới 500.000 VND phải trả phí 30.000 VND.
- Đơn có giá trị từ 500.000 VND trở lên được miễn phí giao hàng.
- Giá trị xét ngưỡng là tổng hàng hóa sau khi áp dụng giảm giá sản phẩm, trước phí giao hàng.
- Đơn bị hủy không phát sinh phí giao hàng.

### 5.1. Xác định miền và biên

Miền thứ nhất: giá trị hàng hóa nhỏ hơn 500.000 VND.

Miền thứ hai: giá trị hàng hóa lớn hơn hoặc bằng 500.000 VND.

Biên chuyển là 500.000 VND. Nếu đơn vị nhỏ nhất được chấp nhận là 1 VND, các giá trị cần kiểm tra là 499.999, 500.000 và 500.001 VND.

### 5.2. Ca kiểm thử cụ thể

| Test ID | Giá trị hàng hóa | Điều kiện | Phí mong đợi |
| --- | ---: | --- | ---: |
| SHIP-BVA-01 | 499.999 VND | Vùng tiêu chuẩn, đơn hợp lệ | 30.000 VND |
| SHIP-BVA-02 | 500.000 VND | Vùng tiêu chuẩn, đơn hợp lệ | 0 VND |
| SHIP-BVA-03 | 500.001 VND | Vùng tiêu chuẩn, đơn hợp lệ | 0 VND |

Các ca cần dùng dữ liệu độc lập hoặc được reset để kết quả không phụ thuộc lần chạy trước. Xác minh cả phí hiển thị, phí trong dữ liệu đơn và tổng tiền cuối cùng.

### 5.3. Kiểm tra các giả định có thể làm sai kết quả

Trước khi chạy, làm rõ:

- Giá trị xét ngưỡng có bao gồm thuế không?
- Giảm giá sản phẩm có được trừ trước khi xét ngưỡng không?
- Mã giảm giá trên toàn đơn có ảnh hưởng ngưỡng không?
- Vùng giao khác có quy tắc riêng không?
- Phí có được tính lại khi thay đổi số lượng hoặc mã giảm giá không?
- Đơn hủy hoặc đơn hoàn có cần đảo ngược phí không?

Những câu hỏi này có thể tạo thêm ranh giới nghiệp vụ. BVA chỉ hiệu quả khi miền và quy tắc được xác định đúng.

## 6. Nhiều biên và nhiều miền

Một chức năng có thể có nhiều hơn một ranh giới. Nếu chỉ kiểm tra biên nhỏ nhất và lớn nhất của toàn bộ dữ liệu, nhóm có thể bỏ qua các điểm chuyển nội bộ.

### 6.1. Nhiều mức giá

Giả sử phí dịch vụ được tính theo ba mức:

| Khoảng giá trị | Phí |
| --- | ---: |
| 0 đến dưới 1.000.000 VND | 20.000 VND |
| 1.000.000 đến dưới 5.000.000 VND | 10.000 VND |
| Từ 5.000.000 VND trở lên | 0 VND |

Các biên quan trọng là 1.000.000 và 5.000.000 VND. Với độ phân giải 1 VND, cần xem xét:

- 999.999; 1.000.000; 1.000.001.
- 4.999.999; 5.000.000; 5.000.001.

Nếu có giới hạn tổng thể tối thiểu hoặc tối đa, các biên đó cũng cần được kiểm tra.

### 6.2. Khoảng không liên tục

Một số quy tắc có khoảng bị loại trừ. Ví dụ, hệ thống chấp nhận giờ đặt lịch từ 08:00 đến 11:30 và từ 13:00 đến 17:00, không nhận lịch trong giờ nghỉ. Các điểm chuyển gồm:

- 07:59:59 / 08:00:00.
- 11:30:00 / 11:30:01.
- 12:59:59 / 13:00:00.
- 17:00:00 / 17:00:01.

Không thể mô hình hóa quy tắc này bằng một khoảng liên tục duy nhất. Cần liệt kê từng miền và biên của từng miền.

### 6.3. Biên giao nhau giữa các quy tắc

Một đơn hàng có thể đồng thời chạm ngưỡng miễn phí giao hàng và ngưỡng giảm giá. Ví dụ, giảm giá khiến tổng hàng hóa từ 510.000 xuống 499.999 VND. Khi đó, thứ tự áp dụng giảm giá và tính phí có thể thay đổi kết quả. Thiết kế ca cần làm rõ quy tắc nào được áp dụng trước và kiểm tra các giá trị nằm hai phía của cả hai ngưỡng.

Nếu hai điều kiện có thể tương tác, ngoài BVA riêng cho từng biến, cân nhắc bảng quyết định hoặc kiểm thử tổ hợp để kiểm tra giao điểm.

## 7. Giá trị biên với số, tiền và phép tính

Các lỗi thường gặp gồm sai dấu so sánh, tràn số, chia nguyên, làm tròn sớm, sai đơn vị và độ chính xác không nhất quán.

### 7.1. Số nguyên và giới hạn

Với số lượng cho phép từ 1 đến 100:

| Giá trị | Kỳ vọng |
| ---: | --- |
| 0 | Từ chối |
| 1 | Chấp nhận |
| 2 | Chấp nhận |
| 99 | Chấp nhận |
| 100 | Chấp nhận |
| 101 | Từ chối |

Ngoài miền nghiệp vụ, cần xem giới hạn kiểu dữ liệu hoặc giới hạn lưu trữ. Nếu API nhận số nguyên 32-bit, giá trị vượt miền biểu diễn có thể gây lỗi khác với giá trị vượt giới hạn nghiệp vụ. Không nên trộn hai loại biên này vào một expected result.

### 7.2. Số tiền và độ chính xác

Với tiền tệ, cần biết:

- Đơn vị nhỏ nhất được chấp nhận.
- Có hỗ trợ phần thập phân không.
- Làm tròn ở từng dòng hay sau khi cộng tổng.
- Làm tròn half-up, half-even hay quy tắc khác.
- Giới hạn tối đa và tối thiểu.
- Có chuyển đổi tiền tệ hoặc tỷ giá tại thời điểm giao dịch không.

Ví dụ, nếu giá trị được lưu đến 2 chữ số thập phân và ngưỡng là 100,00, có thể kiểm tra 99,99; 100,00; 100,01. Nhưng nếu hệ thống chỉ chấp nhận đồng nguyên, phải chọn 99; 100; 101 theo đơn vị hợp lệ.

### 7.3. Phép tính ở gần biên

Một phép tính có thể đưa kết quả qua biên dù đầu vào từng trường riêng lẻ nằm trong miền. Ví dụ:

- Số lượng × đơn giá vượt giới hạn tổng tiền.
- Thuế và phí làm tổng vượt giới hạn giao dịch.
- Cộng nhiều khoản có thể gây tràn số.
- Chia tỷ lệ tạo ra kết quả ngay dưới hoặc trên ngưỡng.

Hãy kiểm tra cả đầu vào lẫn kết quả sau tính toán. Expected result nên được tính độc lập với cùng quy tắc độ chính xác.

## 8. Biên của chuỗi, tệp và tập hợp

### 8.1. Độ dài chuỗi

Nếu tên đăng nhập cho phép từ 3 đến 20 ký tự, chọn 2, 3, 4, 19, 20 và 21 ký tự. Cần làm rõ hệ thống đếm:

- Byte trong encoding.
- Code point Unicode.
- Grapheme cluster mà người dùng nhìn thấy như một ký tự.
- Đơn vị ký tự của nền tảng hoặc cơ sở dữ liệu.

Chuỗi có dấu kết hợp và emoji là dữ liệu hữu ích nếu sản phẩm hỗ trợ Unicode. Một chuỗi có 20 ký tự nhìn thấy được có thể có số code point hoặc byte lớn hơn 20.

### 8.2. Kích thước tệp

Nếu tải lên tệp tối đa 10 MB, phải làm rõ MB là 10.000.000 byte hay MiB là 10.485.760 byte. Sau đó chọn:

- Một đơn vị nhỏ hơn giới hạn.
- Đúng giới hạn.
- Một đơn vị lớn hơn giới hạn.

Ngoài kích thước, cần kiểm tra loại tệp, nội dung thực, tệp rỗng, tệp hỏng và phần mở rộng không khớp nội dung. Một tệp đúng kích thước vẫn có thể không hợp lệ vì định dạng.

### 8.3. Số lượng phần tử

Nếu một danh sách cho phép tối đa 50 mục, kiểm tra 49, 50 và 51 mục. Quan sát:

- API có chấp nhận đúng 50 mục không?
- Giao diện có hiển thị đầy đủ không?
- Hệ thống có cắt bớt hoặc loại bỏ mục nào không?
- Khi thêm mục thứ 51, có thông báo rõ không?
- Dữ liệu đã lưu có bị thay đổi một phần khi yêu cầu bị từ chối không?

Với danh sách có giới hạn tối thiểu, kiểm tra rỗng, đúng số tối thiểu và ngay trên tối thiểu.

## 9. Biên thời gian và ngày tháng

Ranh giới thời gian dễ gây lỗi vì có múi giờ, độ chính xác, lịch, giờ mùa hè ở một số vùng và cách diễn đạt “đến hết ngày”.

### 9.1. Thời điểm bắt đầu và kết thúc hiệu lực

Giả sử mã giảm giá có hiệu lực từ 00:00 ngày 1/6 đến hết ngày 30/6 theo múi giờ Việt Nam. Cần xác định hệ thống lưu thời điểm theo UTC hay giờ địa phương và “hết ngày” được biểu diễn như thế nào.

Các điểm cần kiểm tra:

- Ngay trước thời điểm bắt đầu.
- Đúng thời điểm bắt đầu.
- Ngay sau thời điểm bắt đầu.
- Ngay trước thời điểm kết thúc.
- Đúng thời điểm kết thúc theo định nghĩa.
- Ngay sau thời điểm kết thúc.

Nếu hệ thống lưu đến mili giây, các ca cần dùng độ phân giải đó. Nếu chỉ lưu ngày, không tạo kỳ vọng theo giây khi hệ thống không hỗ trợ.

### 9.2. Khoảng ngày

Với bộ lọc báo cáo từ ngày A đến ngày B, cần xác định hai đầu mút có bao gồm hay không. Ví dụ, báo cáo từ ngày 01/06 đến 30/06 có bao gồm giao dịch trong toàn bộ ngày 30/06 không? Nếu backend dùng khoảng thời gian nửa mở [start, end), có thể cần chuyển end thành đầu ngày kế tiếp.

Test nên có giao dịch:

- Ngay trước đầu khoảng.
- Đúng thời điểm bắt đầu.
- Trong khoảng.
- Ngay trước cuối khoảng.
- Đúng thời điểm kết thúc theo hợp đồng.
- Ngay sau khoảng.

### 9.3. Múi giờ và chuyển ngày

Một sự kiện xảy ra gần nửa đêm có thể thuộc ngày khác tùy múi giờ. Cần kiểm tra:

- Múi giờ của người dùng và máy chủ.
- Cách lưu timestamp.
- Cách hiển thị ngày.
- Bộ lọc theo ngày và thống kê theo ngày.
- Thời điểm hết hạn hoặc reset quota.

Không dùng đồng hồ máy cá nhân làm oracle nếu hệ thống quy định một nguồn thời gian khác. Nên kiểm soát clock hoặc dùng dữ liệu thời gian có thể tái lập khi kiến trúc hỗ trợ.

## 10. Biên phân trang, quota và giới hạn dịch vụ

### 10.1. Phân trang

Nếu API trả tối đa 20 bản ghi mỗi trang, kiểm tra tập dữ liệu có 0, 1, 19, 20, 21 và 40 bản ghi. Xác minh:

- Số bản ghi mỗi trang.
- Tổng số trang và chỉ số trang cuối.
- Bản ghi đầu/cuối có bị lặp hoặc bỏ sót không.
- Trang rỗng và trang vượt quá số trang cuối.
- Thứ tự ổn định khi có bản ghi cùng giá trị sắp xếp.

### 10.2. Quota và số lần thử

Nếu tài khoản được thử sai tối đa 5 lần:

- Trước lần thử thứ 5, tài khoản còn được phép thử theo chính sách.
- Lần thử thứ 5 có thể là điểm chuyển sang khóa, tùy yêu cầu.
- Lần thứ 6 phải được xử lý theo trạng thái đã khóa.

Phải làm rõ bộ đếm tăng khi nào: chỉ khi xác thực thất bại, khi request đến máy chủ hay cả khi request lỗi mạng. Cần xác minh bộ đếm được reset theo điều kiện nào.

### 10.3. Rate limit

Nếu API cho phép 100 request trong một cửa sổ thời gian, kiểm tra:

- Request thứ 99.
- Request thứ 100.
- Request thứ 101.
- Thời điểm cửa sổ reset.
- Request ngay trước và sau reset.

Expected result phụ thuộc thuật toán giới hạn: fixed window, sliding window, token bucket hoặc chính sách khác. Cần biết cách hệ thống định nghĩa cửa sổ và đơn vị thời gian trước khi thiết kế ca.

## 11. Biên trạng thái và chuyển trạng thái

Không phải mọi ranh giới đều là một con số. Trạng thái nghiệp vụ có thể tạo điểm chuyển khi một sự kiện xảy ra.

Ví dụ đơn hàng:

| Trạng thái hiện tại | Sự kiện | Kết quả mong đợi |
| --- | --- | --- |
| Chờ thanh toán | Thanh toán thành công được xác minh | Chuyển sang Đã thanh toán |
| Chờ thanh toán | Thanh toán bị từ chối | Không chuyển sang Đã thanh toán |
| Chờ thanh toán | Hết hạn thanh toán | Chuyển theo quy tắc hết hạn |
| Đã bàn giao vận chuyển | Yêu cầu hủy | Bị từ chối hoặc chuyển quy trình trả hàng |
| Đã hủy | Gửi lại yêu cầu hủy | Không tạo tác động trùng |

Các điểm dễ sai:

- Sự kiện đến trễ sau khi trạng thái đã thay đổi.
- Hai sự kiện cạnh tranh cập nhật cùng bản ghi.
- Retry gửi lại sự kiện đã xử lý.
- Hành động hợp lệ ngay trước chuyển trạng thái nhưng bị cấm ngay sau đó.
- Hệ thống hiển thị trạng thái mới nhưng dữ liệu phụ thuộc chưa cập nhật.

Thiết kế ca cần kiểm tra trạng thái ngay trước, tại và sau điểm chuyển nếu hệ thống có khái niệm thời điểm hoặc thứ tự sự kiện. Với chuyển trạng thái, kiểm tra cả hành động được phép và hành động không được phép.

## 12. Biên nhiều chiều và tổ hợp điều kiện

Một yêu cầu có thể có nhiều đầu vào cùng ảnh hưởng quyết định. Ví dụ, phí giao hàng phụ thuộc giá trị đơn, vùng giao và loại khách hàng. Mỗi biến có thể có biên riêng:

- Giá trị đơn: dưới và trên ngưỡng miễn phí.
- Vùng giao: vùng tiêu chuẩn và vùng đặc biệt.
- Loại khách: khách thường và thành viên.

Không nhất thiết phải thử mọi tổ hợp nếu số lượng lớn. Có thể:

1. Kiểm tra biên của từng biến khi các biến khác ở giá trị ổn định.
2. Kiểm tra các giao điểm có rủi ro cao.
3. Dùng bảng quyết định để liệt kê các điều kiện và kết quả.
4. Dùng pairwise hoặc kỹ thuật tổ hợp phù hợp nếu tương tác giữa nhiều biến đáng kể.
5. Bổ sung các ca dựa trên lịch sử lỗi hoặc thay đổi gần đây.

Ví dụ, nếu khách thành viên được miễn phí giao hàng bất kể giá trị đơn, cần kiểm tra cả khách thành viên với đơn dưới ngưỡng và khách thường tại đúng ngưỡng. Chỉ kiểm tra biên giá trị với một loại khách có thể bỏ sót ưu tiên giữa các quy tắc.

## 13. Các điểm dễ sai khi triển khai điều kiện biên

### 13.1. Sai toán tử so sánh

Nhầm > với >= hoặc < với <= thường tạo lỗi đúng một đơn vị tại biên. Review mã và ca kiểm thử biên bổ sung cho nhau.

### 13.2. Off-by-one

Lỗi lệch một vị trí thường xuất hiện ở vòng lặp, chỉ số mảng, phân trang và giới hạn số phần tử. Ví dụ, vòng lặp dùng điều kiện i < length nhưng bắt đầu từ 1 có thể bỏ phần tử đầu hoặc cuối tùy cách đánh chỉ số.

### 13.3. Làm tròn và độ chính xác

Tính toán số thực có thể tạo sai số biểu diễn. Với tiền tệ, nên dùng kiểu dữ liệu và quy tắc làm tròn phù hợp. Test ở giá trị khiến kết quả nằm đúng nửa đơn vị làm tròn và hai phía của điểm đó.

### 13.4. Đơn vị không nhất quán

Một thành phần nhận byte, thành phần khác hiểu kilobyte; một nơi dùng giây, nơi khác dùng mili giây; một API dùng VND nhưng giao diện hiển thị nghìn VND. Giá trị biên sẽ sai nếu đơn vị không thống nhất.

### 13.5. Chuyển đổi kiểu và giá trị rỗng

Chuỗi rỗng, null, số 0 và trường không được gửi có thể bị xử lý khác nhau. Không mặc định chúng tương đương. Nếu yêu cầu phân biệt, hãy tạo ca riêng.

### 13.6. Chuẩn hóa dữ liệu

Trim khoảng trắng, chuẩn hóa Unicode, chữ hoa/chữ thường hoặc định dạng số có thể làm thay đổi độ dài và giá trị. Cần xác định chuẩn hóa diễn ra trước hay sau khi kiểm tra giới hạn.

### 13.7. Điều kiện đồng thời

Hai request cùng đọc quota còn 1 rồi cùng thực hiện có thể đều được chấp nhận nếu kiểm tra và cập nhật không nguyên tử. Biên quota cần được kiểm tra cả trong điều kiện đồng thời khi rủi ro phù hợp.

### 13.8. Sai lệch giữa giao diện và máy chủ

Giao diện có thể chặn giá trị ngoài biên nhưng API không kiểm tra lại. Cần kiểm tra quy tắc ở ranh giới tin cậy phù hợp, đặc biệt với phân quyền, số tiền, số lượng và giới hạn tài nguyên.

## 14. Phân biệt BVA với các kỹ thuật liên quan

| Kỹ thuật | Trọng tâm | Câu hỏi |
| --- | --- | --- |
| Phân vùng tương đương | Chia dữ liệu thành nhóm có cách xử lý tương tự | Mỗi miền cần ít nhất đại diện nào? |
| Phân tích giá trị biên | Giá trị tại và gần điểm chuyển | Hệ thống xử lý ngay dưới, tại và trên ngưỡng ra sao? |
| Bảng quyết định | Tổ hợp điều kiện và hành động | Những kết hợp điều kiện nào tạo ra quyết định khác nhau? |
| Chuyển trạng thái | Trạng thái và sự kiện | Hành động nào hợp lệ trước và sau khi chuyển? |
| Kiểm thử thăm dò | Khám phá hành vi bằng học hỏi liên tục | Còn tình huống bất ngờ nào chưa được mô hình hóa? |

BVA thường kết hợp với phân vùng tương đương. Phân vùng xác định miền hợp lệ/không hợp lệ; BVA chọn các giá trị sát ranh giới giữa chúng. Bảng quyết định hoặc kiểm thử trạng thái bổ sung khi kết quả còn phụ thuộc các điều kiện khác.

## 15. Thiết kế test case và expected result

Một ca kiểm thử biên nên ghi rõ:

- ID và yêu cầu liên quan.
- Biên đang kiểm tra và quy tắc xác định biên.
- Đơn vị và độ phân giải.
- Giá trị cụ thể.
- Các điều kiện khác được giữ cố định.
- Tiền điều kiện và dữ liệu.
- Hành động.
- Expected result.
- Trạng thái hoặc tác động cần quan sát.
- Môi trường, phiên bản và bằng chứng.

### 15.1. Ví dụ ca kiểm thử biên

~~~text
Test ID: BVA-SHIP-002
Mục tiêu: Kiểm tra phí giao hàng tại ngưỡng miễn phí
Yêu cầu: REQ-SHIP-04
Biên: 500.000 VND, bao gồm ngưỡng
Độ phân giải: 1 VND
Giá trị: 500.000 VND
Tiền điều kiện:
- Đơn hợp lệ, vùng giao tiêu chuẩn
- Không có mã giảm giá
- Tổng giá trị hàng hóa trước phí là 500.000 VND
Bước:
1. Mở giỏ hàng.
2. Chọn địa chỉ vùng tiêu chuẩn.
3. Xem phí giao hàng và tổng tiền.
Mong đợi:
- Phí giao hàng bằng 0 VND.
- Tổng tiền không cộng thêm 30.000 VND phí giao hàng.
Bằng chứng:
- Mã giỏ hàng thử nghiệm
- Response tính phí và dữ liệu đơn đã lưu
~~~

### 15.2. Giữ cố định các biến khác

Khi kiểm tra một biên, nên giữ các điều kiện khác ổn định để biết sai lệch có liên quan đến biên đó hay không. Nếu đồng thời đổi vùng giao, mã giảm giá và loại khách, kết quả thất bại có thể khó xác định nguyên nhân.

Sau khi kiểm tra riêng từng biến, có thể bổ sung ca giao điểm cho các tương tác có rủi ro cao.

### 15.3. Expected result không chỉ là thông báo

Với một ca kiểm tra ngưỡng tiền, cần xác minh:

- Giá trị phí được tính.
- Tổng tiền cuối cùng.
- Dữ liệu được lưu.
- Hóa đơn hoặc sự kiện liên quan nếu thuộc phạm vi.
- Không có tác động phụ hoặc giao dịch trùng.

Thông báo trên giao diện có thể đúng nhưng dữ liệu lưu vẫn sai. Chọn điểm quan sát theo mục tiêu của yêu cầu.

## 16. Đánh giá bao phủ giá trị biên

Không chỉ đếm số ca. Cần xác định những ranh giới nào đã được kiểm tra và bằng chứng nào tương ứng.

### 16.1. Ma trận biên

| Yêu cầu | Biên | Dưới biên | Tại biên | Trên biên | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| Miễn phí giao hàng từ 500.000 VND | 500.000 | 499.999 | 500.000 | 500.001 | Đã chạy |
| Tên dài 2–30 ký tự | 2 và 30 | 1, 29 | 2, 30 | 3, 31 | Cần ghi kết quả từng ca |
| Tối đa 50 mục | 50 | 49 | 50 | 51 | Chưa chạy 51 |

### 16.2. Bao phủ các biên nội bộ

Nếu có ba mức phí, cần theo dõi cả hai biên nội bộ. Nếu chỉ báo cáo “đã kiểm tra biên dưới và biên trên”, người đọc có thể không biết các điểm chuyển giữa mức đã được kiểm tra hay chưa.

### 16.3. Bao phủ theo rủi ro

Ưu tiên các biên có hậu quả lớn:

- Tiền, thuế, phí, hạn mức giao dịch.
- Quyền truy cập và số lần xác thực.
- Giới hạn dữ liệu, dung lượng và quota.
- Ngày hết hạn, thời hạn hợp đồng và cửa sổ xử lý.
- Trạng thái thanh toán, đơn hàng và hoàn tiền.

Ghi rõ biên nào chưa kiểm tra, vì sao và tác động tiềm ẩn. Không kết luận “bao phủ đầy đủ” nếu còn biên quan trọng chưa có bằng chứng.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ kiểm tra giá trị ở giữa miền | Bỏ sót lỗi sai dấu so sánh | Kiểm tra dưới, tại và trên biên |
| Không làm rõ biên có bao gồm không | Expected result có thể sai | Xác nhận chính sách và biểu thức miền |
| Dùng delta không phù hợp | Giá trị chọn không phải liền kề hợp lệ | Xác định đơn vị và độ phân giải |
| Chỉ kiểm tra biên ngoài cùng | Bỏ sót điểm chuyển nội bộ | Liệt kê mọi miền và mọi ranh giới |
| Bỏ qua đơn vị | So sánh nhầm byte/MB, giây/mili giây hoặc tiền tệ | Ghi rõ đơn vị ở yêu cầu, dữ liệu và oracle |
| Dùng số thực không kiểm soát | Sai số hoặc làm tròn gây kết quả không ổn định | Xác định kiểu dữ liệu và quy tắc làm tròn |
| Chỉ kiểm tra giao diện | API hoặc thành phần phía máy chủ vẫn nhận dữ liệu sai | Kiểm tra ranh giới tin cậy phù hợp |
| Thay nhiều điều kiện cùng lúc | Khó xác định nguyên nhân failure | Cô lập biến khi kiểm tra từng biên, rồi thử tương tác |
| Chỉ kiểm tra đầu vào | Bỏ sót tổng tiền hoặc trạng thái lưu sai | Kiểm tra cả đầu ra và tác động nghiệp vụ |
| Coi null, rỗng và 0 là một | Bỏ sót cách xử lý khác nhau | Tạo ca riêng theo hợp đồng dữ liệu |

## 18. Checklist trước khi hoàn tất thiết kế BVA

1. **Căn cứ:** Yêu cầu hoặc quy tắc xác định miền đã rõ chưa?
2. **Đơn vị:** Đã xác định đơn vị và độ phân giải nhỏ nhất chưa?
3. **Biên:** Đã liệt kê biên dưới, biên trên và biên nội bộ chưa?
4. **Bao gồm:** Đã xác nhận đầu mút được bao gồm hay loại trừ chưa?
5. **Dữ liệu:** Đã chọn giá trị ngay dưới, tại và trên mỗi biên quan trọng chưa?
6. **Miền:** Đã xem xét miền rời rạc, liên tục hoặc khoảng không liên tục chưa?
7. **Tương tác:** Có điều kiện khác làm thay đổi kết quả tại biên không?
8. **Oracle:** Expected result có căn cứ và độc lập không?
9. **Trạng thái:** Đã kiểm tra tác động sau thao tác và trạng thái lưu chưa?
10. **Môi trường:** Dữ liệu, múi giờ, cấu hình và phiên bản có thể tái lập không?
11. **Bằng chứng:** Kết quả từng giá trị có được ghi riêng không?
12. **Rủi ro:** Biên nào chưa chạy và giới hạn kết luận là gì?

## 19. Bài tập tự kiểm tra

Một hệ thống đặt lịch khám có các quy tắc giả định:

- Người dùng chỉ được đặt lịch trước ít nhất 2 giờ.
- Lịch có thể đặt trong giờ làm việc từ 08:00 đến 17:00, bao gồm thời điểm bắt đầu và kết thúc.
- Mỗi bác sĩ nhận tối đa 20 lịch trong một ngày.
- Họ tên người đặt phải dài từ 2 đến 60 ký tự.

Hãy xác định các biên và thiết kế bộ ca tối thiểu có giá trị cho từng quy tắc. Nêu rõ đơn vị và điều kiện cần giữ cố định.

<details>
<summary>Gợi ý đáp án</summary>

- **Thời gian đặt trước:** làm rõ độ phân giải của hệ thống. Nếu kiểm tra đến phút, chọn thời điểm hiện tại cộng 1 giờ 59 phút, đúng 2 giờ và 2 giờ 1 phút. Xác minh múi giờ và thời điểm máy chủ.
- **Giờ làm việc:** kiểm tra 07:59, 08:00, 08:01, 16:59, 17:00 và 17:01 nếu độ phân giải là phút. Xác minh cả ngày làm việc và ngày nghỉ.
- **Số lịch tối đa:** kiểm tra khi bác sĩ có 19, 20 và 21 lịch; trường hợp tạo lịch thứ 20 phải được chấp nhận, lịch thứ 21 bị từ chối nếu giới hạn bao gồm 20.
- **Độ dài họ tên:** kiểm tra 1, 2, 3, 59, 60 và 61 ký tự. Làm rõ cách đếm Unicode, khoảng trắng đầu/cuối và chuẩn hóa trước khi đếm.

Với mỗi ca, dùng bác sĩ, ngày, tài khoản và dữ liệu riêng hoặc reset trạng thái. Không để các ca chạy song song cùng tiêu thụ quota của một bác sĩ nếu không có cơ chế cô lập.

</details>

## Ghi nhớ

Giá trị biên là nơi hành vi hoặc quy tắc chuyển từ miền này sang miền khác, vì vậy đây là vùng dễ xuất hiện lỗi sai dấu so sánh, lệch một đơn vị, làm tròn, chuyển đổi kiểu và xử lý thời gian. Hãy xác định chính xác miền, đơn vị, độ phân giải và tính bao gồm của từng đầu mút; chọn dữ liệu ngay dưới, tại và ngay trên các biên quan trọng; đồng thời kiểm tra cả các điểm chuyển nội bộ và tương tác có rủi ro. Một bộ BVA tốt liên kết từng biên với yêu cầu, dữ liệu cụ thể, expected result, lần chạy và bằng chứng, đồng thời nêu rõ những ranh giới chưa được kiểm tra.
