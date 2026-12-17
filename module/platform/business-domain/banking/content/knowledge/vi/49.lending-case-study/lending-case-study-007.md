# Cập nhật lịch trả nợ sau khi khách hàng trả trước một phần

## 1. Mục tiêu nghiệp vụ

Khách hàng vay vốn có thể trả trước một phần dư nợ gốc khi khoản vay chưa đến hạn tất toán. Ngân hàng phải xác định đúng số tiền được phân bổ vào gốc, lãi đã phát sinh đến ngày trả trước, phí trả nợ trước hạn và số dư gốc còn lại. Sau khi ghi nhận khoản trả trước, lịch trả nợ phải được cập nhật theo phương án đã thỏa thuận và được phê duyệt.

Một khoản tiền khách chuyển vào tài khoản thu nợ không tự động đồng nghĩa toàn bộ khoản đó được trừ vào gốc. Tiền có thể phải được phân bổ cho nợ quá hạn, lãi đến ngày thanh toán, phí, phạt và cuối cùng mới đến gốc theo hợp đồng. Nếu ngân hàng giảm gốc nhưng không tính lại lịch, các kỳ tiếp theo có thể thu thừa. Nếu tính lịch mới nhưng không cập nhật dư nợ hoặc không ghi nhận ngày hiệu lực, hệ thống có thể tính lãi trên gốc cũ hoặc áp dụng hai lịch song song.

Phân tích nghiệp vụ cần làm rõ:

- Khoản vay đang ở trạng thái nào và dư nợ gốc tại thời điểm trả trước là bao nhiêu?
- Khách hàng đã trả đủ kỳ gần nhất chưa, có nợ quá hạn hoặc phí còn treo không?
- Khoản tiền nhận được được phân bổ theo thứ tự nào?
- Lãi được tính đến ngày nào và theo cơ sở ngày nào?
- Phí trả nợ trước hạn tính trên số tiền gốc trả trước hay trên dư nợ còn lại?
- Ngày hiệu lực giảm gốc là ngày khách yêu cầu, ngày ngân hàng nhận đủ tiền hay ngày giá trị được phê duyệt?
- Lịch mới giữ nguyên ngày đáo hạn hay giữ nguyên mức gốc từng kỳ để rút ngắn thời hạn?
- Lãi, gốc, kỳ trả nợ và khoản thanh toán tiếp theo thay đổi thế nào?
- Ai được lập, kiểm tra và phê duyệt thay đổi lịch?
- Retry cùng một chỉ thị trả trước có làm giảm gốc hai lần không?
- Hai khoản trả trước độc lập có được ghi nhận riêng và không vượt dư nợ còn lại không?
- Khi giao dịch chưa rõ kết quả, ngân hàng giữ trạng thái, đối soát và xử lý lịch như thế nào?

Bài viết tập trung vào nghiệp vụ khoản vay, phân bổ tiền, dư nợ, lịch trả nợ, lãi, phí và quyền phê duyệt. Công thức, ngày và số tiền trong case là giả định minh họa; hợp đồng tín dụng và chính sách sản phẩm là căn cứ quyết định.

## 2. Đề bài thực hành

### 2.1. Hồ sơ khoản vay

Khách hàng cá nhân A có khoản vay trả góp với các điều kiện:

| Thuộc tính | Giá trị |
|---|---:|
| Số tiền giải ngân ban đầu | 600.000.000 VND |
| Ngày giải ngân | 15/01/2025 |
| Thời hạn ban đầu | 36 tháng |
| Ngày trả nợ định kỳ | Ngày 15 hằng tháng |
| Phương thức trả gốc | Gốc đều hằng tháng |
| Lãi suất minh họa | 12%/năm, cố định trong case |
| Cơ sở tính lãi | Actual/365, theo số ngày thực tế |
| Phí trả nợ trước hạn | 1% trên số gốc trả trước |
| Nợ quá hạn tại thời điểm yêu cầu | Không có |
| Phí/lãi quá hạn còn treo | Không có |

Khách hàng đã thanh toán đủ 12 kỳ, kỳ gần nhất vào ngày 15/01/2026. Ngân hàng xác nhận dư nợ gốc sau khi hạch toán kỳ này là 400.000.000 VND.

Ngày 20/01/2026, khách hàng yêu cầu trả trước 100.000.000 VND tiền gốc. Khách có đủ tiền để thanh toán:

- Gốc trả trước: 100.000.000 VND.
- Lãi phát sinh từ ngày 15/01/2026 đến ngày 20/01/2026: tính theo Actual/365 trên dư nợ 400.000.000 VND.
- Phí trả nợ trước hạn: 1% trên 100.000.000 VND.

Hợp đồng cho phép khách chọn một trong hai phương án cập nhật:

1. **Giữ nguyên ngày đáo hạn:** giảm số tiền gốc phải trả mỗi kỳ, giữ 24 kỳ còn lại.
2. **Giữ nguyên mức gốc mỗi kỳ:** rút ngắn thời hạn trả nợ, kỳ cuối được điều chỉnh để tất toán hết gốc.

Giả định khoản trả trước có hiệu lực ngày 20/01/2026 sau khi ngân hàng nhận đủ tiền và phê duyệt. Kỳ tiếp theo đến hạn ngày 15/02/2026. Lãi kỳ sau tính từ ngày 20/01/2026 trên dư nợ mới. Không có thay đổi lãi suất, không có khoản phạt khác, không có phí bảo hiểm hoặc khoản thu ngoài các mục đã nêu.

### 2.2. Yêu cầu người học

1. Xác định dư nợ gốc trước và sau khoản trả trước.
2. Tính lãi phát sinh từ kỳ trả nợ gần nhất đến ngày trả trước.
3. Tính phí trả nợ trước hạn và tổng số tiền khách phải nộp.
4. Lập lịch mới theo hai phương án được hợp đồng cho phép.
5. So sánh kỳ trả đầu tiên, ngày tất toán và tổng lãi tương lai của hai phương án.
6. Xác định bút toán ghi nhận tiền, lãi, phí và giảm dư nợ gốc.
7. Xác định điều kiện phê duyệt, thời điểm hiệu lực và hồ sơ phải lưu.
8. Nêu cách xử lý nếu chỉ nhận được một phần tiền, khách gửi lại yêu cầu hoặc kết quả ghi nợ chưa rõ.

## 3. Xác định dư nợ trước khi trả trước

Khoản vay trả gốc đều có số gốc mỗi kỳ:

~~~text
Gốc mỗi kỳ ban đầu
= 600.000.000 / 36
= 16.666.666,67 VND
~~~

Trong thực tế, ngân hàng phải quy định cách làm tròn đến đơn vị tiền và điều chỉnh kỳ cuối để tổng gốc thu đúng bằng số tiền giải ngân. Với case này, sau 12 kỳ đã thanh toán:

~~~text
Dư nợ gốc sau kỳ thứ 12
= 600.000.000 - (12 x 16.666.666,67)
≈ 400.000.000 VND
~~~

Con số 400 triệu đã được ngân hàng xác nhận trên sổ khoản vay. Khi xử lý trả trước, phải dùng dư nợ đã hạch toán và đối chiếu, không tính lại từ lịch dự kiến nếu có khoản trả thiếu, trả thừa hoặc điều chỉnh trước đó.

## 4. Tính lãi và phí tại ngày trả trước

### 4.1. Lãi phát sinh từ kỳ gần nhất

Theo giả định Actual/365:

~~~text
Lãi phát sinh
= Dư nợ gốc x Lãi suất năm x Số ngày / 365
= 400.000.000 x 12% x 5 / 365
≈ 657.534 VND
~~~

Số ngày tính lãi trong case là 5 ngày từ 15/01/2026 đến 20/01/2026 theo quy ước ngày của hợp đồng. Hệ thống thực tế phải xác định rõ ngày bắt đầu/ngày kết thúc được tính lãi, ngày giá trị và quy tắc ngày nghỉ.

### 4.2. Phí trả nợ trước hạn

~~~text
Phí trả trước
= 100.000.000 x 1%
= 1.000.000 VND
~~~

Phí được tính trên phần gốc trả trước theo giả định của hợp đồng, không tính trên toàn bộ dư nợ 400 triệu. Nếu hợp đồng quy định mức phí theo bậc thời gian, tỷ lệ khác nhau theo năm vay hoặc miễn phí một phần, phải áp dụng đúng điều khoản tương ứng.

### 4.3. Tổng số tiền cần thu

| Khoản mục | Số tiền |
|---|---:|
| Gốc trả trước | 100.000.000 |
| Lãi phát sinh đến ngày 20/01/2026 | 657.534 |
| Phí trả nợ trước hạn | 1.000.000 |
| **Tổng khách phải thanh toán** | **101.657.534** |

Lãi và phí không được cộng vào dư nợ gốc chỉ vì khách nộp cùng một lần. Sau khi phân bổ:

~~~text
Dư nợ gốc mới
= 400.000.000 - 100.000.000
= 300.000.000 VND
~~~

Phần 657.534 VND tất toán lãi đã phát sinh; 1.000.000 VND là phí theo hợp đồng. Cả hai không làm giảm thêm dư nợ gốc.

## 5. Phân bổ khoản tiền khách nộp

Thứ tự phân bổ phải theo hợp đồng và chính sách thu nợ. Một thứ tự thường gặp là:

1. Chi phí/phí đến hạn có quyền ưu tiên theo hợp đồng.
2. Nợ gốc/lãi quá hạn và lãi trong hạn đến ngày thanh toán.
3. Phạt chậm trả hoặc khoản thu khác nếu hợp đồng cho phép.
4. Phí trả nợ trước hạn nếu hợp đồng quy định thu trước khi phân bổ gốc trả trước.
5. Gốc trả trước theo chỉ thị đã được duyệt.

Thứ tự cụ thể có thể khác; không được tự áp một thứ tự chung cho mọi sản phẩm. Trong case, không có nợ quá hạn, không có khoản treo và hợp đồng quy định thu lãi đến ngày trả trước, phí trả trước rồi mới giảm gốc theo chỉ thị. Ngân hàng phân bổ 101.657.534 VND thành ba thành phần đã nêu.

Nếu khách chỉ nộp 100 triệu, ngân hàng phải xác định theo hợp đồng liệu:

- Có được dùng một phần tiền để trả lãi/phí trước rồi giảm gốc phần còn lại hay không?
- Có yêu cầu thu đủ cả phí và lãi mới chấp nhận trả trước không?
- Có cho phép ghi nhận khoản tiền chờ phân bổ trong tài khoản treo không?

Không được ghi giảm gốc 100 triệu nếu khoản tiền đó chưa đủ điều kiện và phần lãi/phí vẫn chưa được xử lý theo hợp đồng.

## 6. Xác định ngày hiệu lực giảm gốc

Ngày hiệu lực quyết định số ngày tính lãi trên dư nợ cũ và dư nợ mới. Cần phân biệt:

- Ngày khách gửi yêu cầu.
- Ngày ngân hàng nhận tiền.
- Ngày kiểm tra đủ điều kiện.
- Ngày phê duyệt trả trước.
- Ngày giá trị được chấp nhận.
- Ngày ghi sổ giảm gốc.

Trong case, ngày hiệu lực là 20/01/2026 vì ngân hàng đã nhận đủ tiền và phê duyệt trong ngày. Lãi 5 ngày tính trên 400 triệu; từ ngày hiệu lực tiếp theo, lãi được tính trên dư nợ 300 triệu.

Nếu khách yêu cầu ngày 20 nhưng tiền chỉ về ngày 21, không tự lấy ngày yêu cầu làm ngày giảm gốc. Phải dùng ngày giá trị theo hợp đồng và chính sách thu nợ. Nếu qua cutoff hoặc ngày nghỉ, xác định rõ ngày nhận tiền, ngày hạch toán và ngày giá trị; thông báo cho khách số lãi phát sinh thêm nếu có.

## 7. Phương án A: Giữ nguyên ngày đáo hạn, giảm gốc mỗi kỳ

Sau khi giảm dư nợ xuống 300 triệu, còn 24 kỳ từ 15/02/2026 đến 15/01/2028. Gốc mỗi kỳ mới:

~~~text
Gốc mỗi kỳ mới
= 300.000.000 / 24
= 12.500.000 VND
~~~

Lãi từng kỳ tính trên dư nợ đầu kỳ theo Actual/365. Kỳ đầu tiên từ 20/01 đến 15/02 có 26 ngày:

~~~text
Lãi kỳ 1
= 300.000.000 x 12% x 26 / 365
≈ 2.564.384 VND

Tiền kỳ 1
= 12.500.000 + 2.564.384
= 15.064.384 VND
~~~

Lịch minh họa sau cập nhật (làm tròn lãi đến VND; kỳ cuối điều chỉnh gốc nếu phát sinh sai số làm tròn):

| Kỳ | Ngày đến hạn | Số ngày tính lãi | Dư nợ đầu kỳ | Gốc phải trả | Lãi | Tổng kỳ | Dư nợ cuối kỳ |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | 15/02/2026 | 26 | 300.000.000 | 12.500.000 | 2.564.384 | 15.064.384 | 287.500.000 |
| 2 | 15/03/2026 | 28 | 287.500.000 | 12.500.000 | 2.646.575 | 15.146.575 | 275.000.000 |
| 3 | 15/04/2026 | 31 | 275.000.000 | 12.500.000 | 2.802.740 | 15.302.740 | 262.500.000 |
| 4 | 15/05/2026 | 30 | 262.500.000 | 12.500.000 | 2.589.041 | 15.089.041 | 250.000.000 |
| 5 | 15/06/2026 | 31 | 250.000.000 | 12.500.000 | 2.547.945 | 15.047.945 | 237.500.000 |
| 6 | 15/07/2026 | 30 | 237.500.000 | 12.500.000 | 2.342.466 | 14.842.466 | 225.000.000 |
| 7 | 15/08/2026 | 31 | 225.000.000 | 12.500.000 | 2.293.151 | 14.793.151 | 212.500.000 |
| 8 | 15/09/2026 | 31 | 212.500.000 | 12.500.000 | 2.165.753 | 14.665.753 | 200.000.000 |
| 9 | 15/10/2026 | 30 | 200.000.000 | 12.500.000 | 1.972.603 | 14.472.603 | 187.500.000 |
| 10 | 15/11/2026 | 31 | 187.500.000 | 12.500.000 | 1.910.959 | 14.410.959 | 175.000.000 |
| 11 | 15/12/2026 | 30 | 175.000.000 | 12.500.000 | 1.726.027 | 14.226.027 | 162.500.000 |
| 12 | 15/01/2027 | 31 | 162.500.000 | 12.500.000 | 1.656.164 | 14.156.164 | 150.000.000 |
| 13 | 15/02/2027 | 31 | 150.000.000 | 12.500.000 | 1.528.767 | 14.028.767 | 137.500.000 |
| 14 | 15/03/2027 | 28 | 137.500.000 | 12.500.000 | 1.265.753 | 13.765.753 | 125.000.000 |
| 15 | 15/04/2027 | 31 | 125.000.000 | 12.500.000 | 1.273.973 | 13.773.973 | 112.500.000 |
| 16 | 15/05/2027 | 30 | 112.500.000 | 12.500.000 | 1.109.589 | 13.609.589 | 100.000.000 |
| 17 | 15/06/2027 | 31 | 100.000.000 | 12.500.000 | 1.019.178 | 13.519.178 | 87.500.000 |
| 18 | 15/07/2027 | 30 | 87.500.000 | 12.500.000 | 863.014 | 13.363.014 | 75.000.000 |
| 19 | 15/08/2027 | 31 | 75.000.000 | 12.500.000 | 764.384 | 13.264.384 | 62.500.000 |
| 20 | 15/09/2027 | 31 | 62.500.000 | 12.500.000 | 636.986 | 13.136.986 | 50.000.000 |
| 21 | 15/10/2027 | 30 | 50.000.000 | 12.500.000 | 493.151 | 12.993.151 | 37.500.000 |
| 22 | 15/11/2027 | 31 | 37.500.000 | 12.500.000 | 382.192 | 12.882.192 | 25.000.000 |
| 23 | 15/12/2027 | 30 | 25.000.000 | 12.500.000 | 246.575 | 12.746.575 | 12.500.000 |
| 24 | 15/01/2028 | 31 | 12.500.000 | 12.500.000 | 127.397 | 12.627.397 | 0 |

Tổng lãi tương lai theo lịch minh họa: **36.928.767 VND**. Ngày đáo hạn giữ nguyên 15/01/2028; số tiền gốc mỗi kỳ giảm từ khoảng 16,67 triệu xuống 12,5 triệu.

## 8. Phương án B: Giữ nguyên gốc mỗi kỳ, rút ngắn thời hạn

Nếu giữ mức gốc mỗi kỳ xấp xỉ mức ban đầu 16.666.666,67 VND:

~~~text
Số kỳ còn lại
= 300.000.000 / 16.666.666,67
≈ 18 kỳ
~~~

Kỳ cuối được điều chỉnh theo dư nợ thực tế sau các lần làm tròn. Ngày tất toán dự kiến chuyển từ 15/01/2028 sang 15/07/2027.

| Kỳ | Ngày đến hạn | Số ngày tính lãi | Dư nợ đầu kỳ | Gốc phải trả | Lãi | Tổng kỳ | Dư nợ cuối kỳ |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | 15/02/2026 | 26 | 300.000.000 | 16.666.667 | 2.564.384 | 19.231.051 | 283.333.333 |
| 2 | 15/03/2026 | 28 | 283.333.333 | 16.666.667 | 2.608.219 | 19.274.886 | 266.666.666 |
| 3 | 15/04/2026 | 31 | 266.666.666 | 16.666.667 | 2.717.808 | 19.384.475 | 249.999.999 |
| 4 | 15/05/2026 | 30 | 249.999.999 | 16.666.667 | 2.465.753 | 19.132.420 | 233.333.332 |
| 5 | 15/06/2026 | 31 | 233.333.332 | 16.666.667 | 2.378.082 | 19.044.749 | 216.666.665 |
| 6 | 15/07/2026 | 30 | 216.666.665 | 16.666.667 | 2.136.986 | 18.803.653 | 199.999.998 |
| 7 | 15/08/2026 | 31 | 199.999.998 | 16.666.667 | 2.038.356 | 18.705.023 | 183.333.331 |
| 8 | 15/09/2026 | 31 | 183.333.331 | 16.666.667 | 1.868.493 | 18.535.160 | 166.666.664 |
| 9 | 15/10/2026 | 30 | 166.666.664 | 16.666.667 | 1.643.836 | 18.310.503 | 149.999.997 |
| 10 | 15/11/2026 | 31 | 149.999.997 | 16.666.667 | 1.528.767 | 18.195.434 | 133.333.330 |
| 11 | 15/12/2026 | 30 | 133.333.330 | 16.666.667 | 1.315.068 | 17.981.735 | 116.666.663 |
| 12 | 15/01/2027 | 31 | 116.666.663 | 16.666.667 | 1.189.041 | 17.855.708 | 99.999.996 |
| 13 | 15/02/2027 | 31 | 99.999.996 | 16.666.667 | 1.019.178 | 17.685.845 | 83.333.329 |
| 14 | 15/03/2027 | 28 | 83.333.329 | 16.666.667 | 767.123 | 17.433.790 | 66.666.662 |
| 15 | 15/04/2027 | 31 | 66.666.662 | 16.666.667 | 679.452 | 17.346.119 | 49.999.995 |
| 16 | 15/05/2027 | 30 | 49.999.995 | 16.666.667 | 493.151 | 17.159.818 | 33.333.328 |
| 17 | 15/06/2027 | 31 | 33.333.328 | 16.666.667 | 339.726 | 17.006.393 | 16.666.661 |
| 18 | 15/07/2027 | 30 | 16.666.661 | 16.666.661 | 164.384 | 16.831.045 | 0 |

Tổng lãi tương lai theo lịch minh họa: **27.917.807 VND**. Khách trả gốc mỗi kỳ cao hơn phương án A, nhưng kết thúc khoản vay sớm hơn 6 tháng.

## 9. So sánh hai phương án

| Chỉ tiêu | Phương án A: giảm kỳ trả | Phương án B: rút ngắn kỳ hạn |
|---|---:|---:|
| Dư nợ sau trả trước | 300.000.000 | 300.000.000 |
| Gốc kỳ tiếp theo | 12.500.000 | 16.666.667 |
| Lãi kỳ đầu | 2.564.384 | 2.564.384 |
| Tổng kỳ đầu | 15.064.384 | 19.231.051 |
| Số kỳ còn lại | 24 | 18 |
| Ngày đáo hạn dự kiến | 15/01/2028 | 15/07/2027 |
| Tổng lãi tương lai | 36.928.767 | 27.917.807 |

Theo giả định lãi suất và phương pháp tính trong case, phương án B có tổng lãi tương lai thấp hơn khoảng **9.010.960 VND**, nhưng số tiền gốc khách phải trả mỗi kỳ cao hơn. Phương án A giảm áp lực thanh toán định kỳ và giữ ngày đáo hạn ban đầu. Ngân hàng phải lưu phương án khách chọn và căn cứ lựa chọn; không tự chuyển sang phương án có tổng lãi thấp hơn nếu khách chưa đồng ý.

Hai tổng lãi là kết quả của lịch minh họa dùng Actual/365, ngày trả cố định ngày 15 và làm tròn lãi từng kỳ đến VND. Lịch chính thức phải được hệ thống tính lại theo quy tắc làm tròn, lịch ngày nghỉ, thay đổi lãi suất và điều khoản hợp đồng.

## 10. Bút toán ghi nhận khoản trả trước

### 10.1. Ghi nhận lãi phát sinh

Nếu ngân hàng đã trích trước lãi hằng ngày:

~~~text
Nợ  Lãi phải thu khoản vay                 657.534
Có  Thu nhập lãi cho vay                   657.534
~~~

Khi khách thanh toán, khoản lãi phải thu được tất toán. Nếu ngân hàng chưa trích trước theo cơ chế kế toán, ghi nhận lãi theo tài khoản phù hợp tại thời điểm thu; không ghi nhận lãi hai lần.

### 10.2. Thu tiền trả trước

Giả định khách thanh toán qua tài khoản tiền gửi:

~~~text
Nợ  Tiền gửi khách hàng A                101.657.534
Có  Dư nợ gốc khoản vay                  100.000.000
Có  Lãi phải thu khoản vay                   657.534
Có  Thu nhập phí trả nợ trước hạn          1.000.000
~~~

Nếu phí đã được ghi nhận phải thu trước đó, Có tài khoản phí phải thu thay cho thu nhập phí trực tiếp. Sơ đồ tài khoản cụ thể theo hệ thống tài khoản và chính sách kế toán của ngân hàng.

### 10.3. Trạng thái sau ghi sổ

- Dư nợ gốc giảm từ 400 triệu xuống 300 triệu.
- Lãi phát sinh đến ngày trả trước được tất toán.
- Phí trả trước được ghi nhận riêng.
- Lịch cũ được đóng phiên bản hoặc đánh dấu superseded.
- Lịch mới có mã phiên bản, ngày hiệu lực và lựa chọn của khách.

Không ghi giảm gốc trước khi khoản thu đã được xác nhận và phân bổ thành công. Không cập nhật lịch mới nếu bút toán giảm gốc thất bại.

## 11. Quy trình cập nhật lịch trả nợ

1. Nhận yêu cầu trả trước và lựa chọn phương án của khách hàng.
2. Xác thực người yêu cầu có quyền trên hợp đồng vay.
3. Tra cứu dư nợ gốc đã hạch toán, khoản quá hạn, lãi và phí còn treo.
4. Kiểm tra điều khoản trả trước, thời gian báo trước, số tiền tối thiểu và phí.
5. Tính lãi đến ngày giá trị dự kiến.
6. Tính tổng số tiền cần thu và thông báo cho khách.
7. Nhận tiền và xác nhận tiền đã vào tài khoản thu nợ.
8. Phân bổ tiền theo thứ tự hợp đồng.
9. Ghi nhận giảm gốc, tất toán lãi và phí.
10. Tính lịch mới theo phương án khách chọn.
11. Trình kiểm tra/phê duyệt theo thẩm quyền.
12. Kích hoạt phiên bản lịch mới từ ngày hiệu lực.
13. Đối chiếu dư nợ với tổng gốc còn lại trên lịch.
14. Thông báo lịch mới và số tiền kỳ tiếp theo cho khách.
15. Lưu lịch cũ, lịch mới, phép tính và người phê duyệt.

Nếu quy trình sản phẩm yêu cầu phê duyệt trước khi thu tiền, bước phê duyệt phải diễn ra trước bước thu. Nếu phê duyệt cuối cùng chỉ diễn ra sau khi nhận đủ tiền, phải xác định cách giữ tiền hoặc tài khoản chờ trong thời gian chờ duyệt.

## 12. Trạng thái nghiệp vụ của yêu cầu trả trước

| Trạng thái | Ý nghĩa | Tác động |
|---|---|---|
| Requested | Khách gửi yêu cầu | Chưa giảm dư nợ |
| Validating | Đang kiểm tra hợp đồng, dư nợ, phí | Chưa thay đổi lịch |
| Quoted | Đã tính số tiền cần thu và phương án | Báo giá có thời hạn nếu có |
| Awaiting Customer Confirmation | Chờ khách chọn/xác nhận phương án | Chưa giảm gốc |
| Awaiting Funds | Chờ nhận đủ tiền | Dư nợ chưa đổi |
| Funds Received | Tiền đã nhận, chờ phân bổ/duyệt | Không tự coi đã giảm gốc nếu chưa posting |
| Pending Approval | Chờ cấp có thẩm quyền | Giữ hồ sơ và kết quả tính |
| Posted | Đã ghi nhận phân bổ tiền và giảm gốc | Dư nợ thay đổi |
| Schedule Updated | Lịch mới đã được kích hoạt | Các kỳ tương lai dùng phiên bản mới |
| Rejected/Cancelled | Yêu cầu bị từ chối/hủy | Không thay đổi gốc nếu chưa posting |
| Unknown Outcome | Chưa rõ tiền hoặc bút toán đã commit chưa | Tra cứu trước khi gửi lại |
| Reversed/Adjusted | Bút toán đã được đảo/điều chỉnh | Lịch và dư nợ được cập nhật theo sự kiện mới |

Trạng thái yêu cầu, trạng thái thu tiền và trạng thái lịch là các chiều riêng. Ví dụ tiền đã nhận nhưng lịch mới chưa kích hoạt là một ngoại lệ cần theo dõi, không được báo khách rằng lịch mới đã có hiệu lực.

## 13. Quyền phê duyệt và kiểm soát thay đổi

Thẩm quyền có thể phụ thuộc:

- Số tiền gốc trả trước.
- Tỷ lệ trả trước so với dư nợ.
- Mức phí được miễn/giảm.
- Khoản vay có tài sản bảo đảm hay không.
- Khách hàng cá nhân/doanh nghiệp.
- Tình trạng quá hạn hoặc cơ cấu nợ.
- Việc thay đổi lãi suất, kỳ hạn hoặc điều khoản.

Maker lập yêu cầu và dữ liệu tính; checker đối chiếu hợp đồng, dư nợ, lãi, phí và lịch mới; approver quyết định theo ma trận; operations thực hiện ghi sổ/kích hoạt nếu được phân quyền. Người lập không tự phê duyệt thay đổi của mình khi quy chế yêu cầu độc lập.

Nếu miễn/giảm phí, phải lưu tỷ lệ theo hợp đồng, chính sách ưu đãi, lý do, người phê duyệt và số phí chênh lệch. Không tự thay đổi biểu phí gốc hoặc xóa khoản phí đã thu.

## 14. Sửa lịch trước và sau khi đã ghi nhận trả trước

### 14.1. Trước posting

Nếu khách đổi phương án từ giữ kỳ hạn sang rút ngắn kỳ hạn khi tiền chưa được phân bổ:

- Hủy báo giá/phương án cũ theo trạng thái.
- Tính lại lịch và tổng nghĩa vụ.
- Xác nhận lại với khách.
- Trình duyệt lại nếu điều kiện thay đổi.
- Không ghi nhận giảm gốc theo phương án cũ.

### 14.2. Sau posting nhưng lịch chưa cập nhật

Nếu gốc đã giảm nhưng lịch mới chưa kích hoạt:

- Giữ giao dịch ở trạng thái cần hoàn tất cập nhật lịch.
- Không thu kỳ tiếp theo theo lịch cũ nếu sẽ thu vượt nghĩa vụ.
- Tạo case có chủ sở hữu và thời hạn.
- Tính lại lịch từ dư nợ đã hạch toán.
- Lưu lý do chậm và thông báo khách nếu ảnh hưởng kỳ đến hạn.

### 14.3. Sau khi lịch mới đã có hiệu lực

Nếu phát hiện tính sai ngày, gốc hoặc lãi, không xóa lịch đã áp dụng. Tạo phiên bản điều chỉnh mới, liên kết phiên bản sai, nêu lý do và phê duyệt. Nếu đã thu thừa/thiếu kỳ trả, phải tạo bút toán điều chỉnh và cập nhật khoản phải thu/phải trả theo quy định.

## 15. Retry và hai khoản trả trước độc lập

### 15.1. Retry cùng chỉ thị

Khách tạo yêu cầu trả trước PREPAY-901 số gốc 100 triệu. Ngân hàng đã ghi nhận yêu cầu và bút toán giảm gốc, nhưng ứng dụng timeout rồi gửi lại cùng chỉ thị.

Kết quả đúng:

- Tra cứu mã yêu cầu gốc.
- Trả trạng thái và kết quả đã ghi nhận.
- Không giảm dư nợ thêm 100 triệu.
- Không thu phí trả trước lần hai.
- Không tạo phiên bản lịch thứ hai cho cùng sự kiện.
- Không ghi nhận cùng khoản lãi dồn tích hai lần.

### 15.2. Hai khoản trả trước hợp lệ

Khách có thể gửi hai chỉ thị riêng, ví dụ PREPAY-902 trả 50 triệu và PREPAY-903 trả 30 triệu vào hai ngày khác nhau. Nếu mỗi chỉ thị được xác thực, có tiền, đủ điều kiện và được phê duyệt, ngân hàng ghi nhận hai lần giảm gốc riêng. Mỗi lần có ngày hiệu lực, lãi, phí, journal và phiên bản lịch riêng.

### 15.3. Hai yêu cầu đồng thời trên cùng khoản vay

Nếu hai chỉ thị độc lập cùng yêu cầu trả 250 triệu trong khi dư nợ chỉ còn 300 triệu, không để cả hai cùng kiểm tra số dư gốc cũ rồi cùng được chấp nhận. Khi một khoản được ghi nhận, khoản còn lại phải kiểm tra dư nợ mới nhất, số tiền đã giữ và tổng số tiền trả trước đang chờ.

Không dùng riêng số tiền hoặc thời điểm gửi để xác định retry. Cần đối chiếu Request ID/idempotency key, bằng chứng khách xác nhận, Loan Account ID, ngày giá trị, journal và phiên bản lịch.

## 16. Tác động đến dư nợ, lãi và lịch

### 16.1. Dư nợ gốc

Dư nợ gốc giảm đúng phần tiền được phân bổ vào gốc. Tiền dùng để trả lãi hoặc phí không làm giảm gốc.

### 16.2. Lãi tương lai

Sau khi giảm gốc, lãi tương lai được tính trên dư nợ mới kể từ ngày hiệu lực. Nếu lịch mới giữ nguyên ngày đáo hạn, tổng gốc từng kỳ giảm. Nếu giữ mức gốc kỳ, thời hạn rút ngắn và tổng lãi thường giảm do dư nợ được trả nhanh hơn.

### 16.3. Kỳ đến hạn tiếp theo

Phải xác định kỳ tiếp theo có:

- Gốc mới.
- Lãi từ ngày hiệu lực đến ngày đến hạn.
- Phí định kỳ nếu có.
- Khoản đến hạn cũ chưa thu.
- Ngày đến hạn được giữ nguyên hay thay đổi.

Không lấy tiền khách trả trước để tự động thay thế kỳ kế tiếp nếu hợp đồng yêu cầu vẫn thu kỳ theo lịch.

### 16.4. Lịch trả nợ và lịch thu

Lịch trả nợ là nghĩa vụ dự kiến theo hợp đồng; lịch thu là các khoản thực tế đã nhận và phân bổ. Cần giữ cả hai để xác định khách đã trả trước bao nhiêu và còn phải trả gì. Không sửa lịch dự kiến để xóa lịch sử thu nợ thực tế.

## 17. Khoản trả trước không đủ, vượt mức hoặc có nợ quá hạn

### 17.1. Tiền nhận thiếu

Nếu khách nộp thiếu lãi hoặc phí cần thiết:

- Xác định có được phép ghi nhận trả trước một phần nhỏ hơn yêu cầu không.
- Tính lại phần gốc thực tế có thể phân bổ.
- Xin khách xác nhận số tiền gốc mới nếu thay đổi.
- Không dùng phí/lãi chưa thu để giảm gốc.

### 17.2. Tiền nhận thừa

Nếu tiền nhận vượt số tiền được duyệt, phần thừa phải được hoàn, giữ chờ hoặc phân bổ theo chỉ thị/hợp đồng. Không tự động giảm gốc vượt mức khách đã yêu cầu và phê duyệt.

### 17.3. Có nợ quá hạn

Nếu khoản vay có gốc/lãi quá hạn, phân bổ theo thứ tự ưu tiên trong hợp đồng và chính sách. Số tiền còn lại sau khi xử lý nợ quá hạn mới được xét là trả trước gốc. Phải tính lại lãi và phí dựa trên số tiền thực tế còn được phân bổ vào gốc.

### 17.4. Trả trước dưới mức tối thiểu

Nếu hợp đồng quy định số tiền trả trước tối thiểu, yêu cầu thấp hơn ngưỡng phải được từ chối hoặc xử lý ngoại lệ theo thẩm quyền. Không tự nâng số tiền trả trước bằng cách lấy thêm tiền ngoài chỉ thị.

## 18. Thay đổi lãi suất và phương pháp tính

Case sử dụng lãi suất cố định 12%/năm và Actual/365 để người học tập trung vào tác động của trả trước. Trong sản phẩm thực tế:

- Lãi suất có thể thả nổi và thay đổi theo kỳ điều chỉnh.
- Cơ sở tính ngày có thể Actual/365, Actual/360 hoặc quy ước khác.
- Lãi có thể tính trên dư nợ thực tế từng ngày.
- Phương thức trả có thể gốc đều, niên kim hoặc lịch đặc biệt.
- Ngày trả nợ có thể dịch chuyển khi trùng ngày nghỉ.
- Lãi có thể được làm tròn theo kỳ hoặc theo từng ngày.

Khi cập nhật lịch, phải dùng đúng phương pháp trong hợp đồng. Không thay phương pháp tính lãi để đơn giản hóa phép tính. Nếu lãi suất thay đổi trong thời gian còn lại, lịch mới phải thể hiện kỳ cố định, kỳ thả nổi hoặc giả định lãi suất được dùng khi lập lịch.

## 19. Đối soát sau khi cập nhật lịch

Đối soát tối thiểu:

| Đối tượng | Nội dung đối chiếu |
|---|---|
| Hồ sơ khoản vay | Hợp đồng, dư nợ, điều khoản trả trước |
| Chỉ thị khách hàng | Số tiền, ngày hiệu lực, phương án chọn |
| Thu tiền | Số tiền thực nhận và ngày giá trị |
| Phân bổ | Gốc, lãi, phí, phạt và khoản treo |
| Sổ khoản vay | Dư nợ gốc trước/sau |
| Lịch trả nợ | Phiên bản cũ/mới, kỳ còn lại, ngày đáo hạn |
| Journal | Bút toán giảm gốc, thu lãi và phí |
| Tài khoản khách | Số tiền đã ghi Nợ |
| Hạn mức tín dụng | Phần hạn mức đã sử dụng/còn khả dụng nếu khoản vay thuộc hạn mức |
| Thông báo | Số tiền khách đã trả, dư nợ mới và kỳ tiếp theo |

Tổng gốc còn lại trên lịch mới phải bằng dư nợ gốc trên sổ khoản vay tại cùng thời điểm. Tổng gốc đã trả trong quá khứ, gốc trả trước và gốc còn lại phải khớp với số tiền giải ngân, sau khi tính các điều chỉnh hợp lệ.

## 20. Tải cao, xử lý đồng thời và giao dịch chưa rõ kết quả

Trong ngày thu nợ hàng loạt, cuối tháng hoặc thời điểm nhiều khách trả trước, ngân hàng phải bảo đảm một khoản thanh toán không được phân bổ hai lần và hai khoản trả trước hợp lệ không bị gộp nhầm.

### 20.1. Kiểm soát đồng thời

- Kiểm tra dư nợ gốc mới nhất trước khi ghi giảm.
- Tính cả khoản trả trước đã được giữ/chờ phân bổ nếu chính sách yêu cầu.
- Không để hai lệnh cùng sử dụng một dư nợ gốc cũ.
- Không cho tổng gốc trả trước vượt dư nợ được phép trả.
- Tính lại lãi theo ngày hiệu lực của từng khoản.
- Mỗi lần giảm gốc phải tạo một sự kiện và journal riêng.

### 20.2. Retry không làm giảm gốc hai lần

Khi cùng Request ID/idempotency key được gửi lại:

- Tra cứu giao dịch gốc.
- Trả trạng thái và số tiền đã phân bổ.
- Không thu phí/lãi lần hai.
- Không giảm gốc lần hai.
- Không tạo thêm lịch mới nếu không có sự kiện trả trước mới.

### 20.3. Unknown Outcome

Nếu kênh timeout sau khi khách nộp tiền hoặc sau khi ngân hàng gửi yêu cầu ghi sổ:

- Tra cứu mã giao dịch thu nợ.
- Kiểm tra tài khoản tiền gửi khách hàng.
- Kiểm tra journal giảm gốc, lãi và phí.
- Kiểm tra Loan Account ID và dư nợ hiện tại.
- Kiểm tra phiên bản lịch mới đã kích hoạt chưa.
- Không gửi lại lệnh mới cho đến khi xác định trạng thái gốc.

Nếu tiền đã ghi Nợ khách nhưng journal khoản vay chưa hoàn tất, mở ngoại lệ có người phụ trách và thời hạn. Không tự ghi giảm gốc bằng tay hoặc báo khoản vay đã cập nhật xong.

### 20.4. Chỉ số độ trễ

Theo dõi p50, p95, p99 cho:

- Tiếp nhận yêu cầu trả trước.
- Tính lãi và phí.
- Xác nhận tiền nhận.
- Phân bổ gốc/lãi/phí.
- Ghi journal khoản vay.
- Tạo và kích hoạt lịch mới.
- Đồng bộ lịch sang kênh khách hàng.
- Đối soát và đóng ngoại lệ.

Ngân hàng xác định SLA theo sản phẩm và kênh. Ví dụ mục tiêu minh họa: p95 tính lại lịch trong 5 giây sau khi posting giảm gốc; p95 cập nhật lịch trên kênh số trong 30 giây sau khi lịch được kích hoạt. Đây không phải chuẩn chung.

## 21. Mẫu dữ liệu khoản trả trước

| Trường | Nội dung |
|---|---|
| Prepayment Request ID | Mã yêu cầu trả trước |
| Idempotency Key | Khóa nhận diện retry |
| Loan Account ID | Mã khoản vay |
| Contract ID | Mã hợp đồng |
| Customer ID | Mã khách hàng |
| Original Principal | Dư nợ gốc trước trả trước |
| Requested Prepayment | Số gốc khách yêu cầu trả trước |
| Effective Date | Ngày hiệu lực giảm gốc |
| Accrued Interest | Lãi phát sinh đến ngày hiệu lực |
| Prepayment Fee | Phí trả trước |
| Other Due Amounts | Nợ quá hạn/phí khác nếu có |
| Received Amount | Tổng tiền thực nhận |
| Allocated Principal | Phần thực tế phân bổ vào gốc |
| Allocated Interest | Phần phân bổ vào lãi |
| Allocated Fee | Phần phân bổ vào phí |
| Balance Before/After | Dư nợ trước/sau |
| Schedule Option | Giảm kỳ trả hoặc rút ngắn kỳ hạn |
| Schedule Version Before/After | Phiên bản lịch cũ/mới |
| Next Due Date | Ngày đến hạn kế tiếp |
| New Maturity Date | Ngày đáo hạn mới |
| Approval Reference | Mã phê duyệt |
| Journal Reference | Mã bút toán |
| Status | Trạng thái xử lý |
| Reconciliation Status | Trạng thái đối soát |

Các trường tiền phải lưu số tiền và đồng tiền; ngày hiệu lực phải phân biệt với ngày nhận tiền và ngày ghi sổ. Không chỉ lưu một trường “paid amount” cho cả gốc, lãi và phí.

## 22. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây dùng để kiểm tra việc trả trước một phần và cập nhật lịch trả nợ. Quy tắc tính lãi, phí, ngày giá trị và làm tròn phải được cấu hình theo hợp đồng.

### 22.1. Điều kiện và tính toán

1. **Hợp đồng:** Xác định đúng điều khoản cho phép trả trước một phần.
2. **Dư nợ:** Dùng dư nợ gốc đã hạch toán tại thời điểm xử lý.
3. **Nợ quá hạn:** Kiểm tra gốc/lãi/phí quá hạn trước khi phân bổ trả trước.
4. **Ngày hiệu lực:** Phân biệt ngày yêu cầu, ngày nhận tiền, ngày phê duyệt và ngày giá trị.
5. **Lãi dồn tích:** Tính lãi đến đúng ngày hiệu lực theo cơ sở ngày trong hợp đồng.
6. **Phí trả trước:** Tính trên đúng cơ sở và tỷ lệ được quy định.
7. **Tổng tiền thu:** Tách gốc, lãi, phí và khoản khác.
8. **Tiền nhận thiếu/thừa:** Có quy tắc xử lý trước khi giảm gốc.

### 22.2. Phân bổ và dư nợ

9. **Thứ tự phân bổ:** Tuân thủ thứ tự trong hợp đồng/chính sách.
10. **Gốc giảm:** Chỉ giảm theo số tiền thực tế được phân bổ vào gốc.
11. **Lãi:** Không cộng lãi đã phát sinh vào gốc nếu không có căn cứ.
12. **Phí:** Không trừ phí trả trước vào gốc.
13. **Dư nợ sau:** Sổ khoản vay và số dư sau trả trước khớp.
14. **Không vượt gốc:** Tổng trả trước không vượt dư nợ được phép trả.
15. **Khoản treo:** Tiền chưa phân bổ được theo dõi riêng.
16. **Bút toán:** Journal gốc/lãi/phí cân bằng và có tham chiếu.

### 22.3. Cập nhật lịch

17. **Phương án:** Khách chọn giữ kỳ hạn hoặc rút ngắn kỳ hạn theo sản phẩm.
18. **Giữ kỳ hạn:** Gốc kỳ mới được tính trên dư nợ mới và số kỳ còn lại.
19. **Rút ngắn:** Mức gốc kỳ được giữ theo thỏa thuận, kỳ cuối điều chỉnh.
20. **Lãi tương lai:** Tính trên dư nợ mới từ ngày hiệu lực.
21. **Kỳ tiếp theo:** Gốc/lãi/ngày đến hạn được tính đúng.
22. **Ngày đáo hạn:** Giữ hoặc thay đổi đúng phương án đã chọn.
23. **Làm tròn:** Tổng gốc các kỳ bằng chính xác dư nợ còn lại.
24. **Phiên bản:** Lịch cũ được lưu, lịch mới có mã phiên bản và ngày hiệu lực.

### 22.4. Quyền, retry và ngoại lệ

25. **Xác thực:** Người yêu cầu có quyền trên khoản vay.
26. **Phê duyệt:** Người duyệt đúng thẩm quyền và độc lập theo quy chế.
27. **Miễn/giảm phí:** Có căn cứ và người phê duyệt.
28. **Retry:** Gửi lại cùng chỉ thị không giảm gốc/thu phí hai lần.
29. **Hai khoản trả trước:** Hai chỉ thị độc lập được ghi nhận riêng.
30. **Đồng thời:** Nhiều khoản trả trước không vượt dư nợ mới nhất.
31. **Unknown Outcome:** Timeout không được coi là thất bại hoặc thành công khi chưa tra cứu.
32. **Điều chỉnh:** Sửa sai sau posting bằng journal điều chỉnh/reversal có tham chiếu.

### 22.5. Đối soát và hiệu năng

33. **Sổ khoản vay:** Dư nợ khớp tổng gốc còn lại trên lịch.
34. **Sổ tiền gửi:** Số tiền ghi Nợ khách khớp khoản đã thu và phân bổ.
35. **Lãi/phí:** Journal lãi và phí khớp phép tính, biểu phí và chứng từ.
36. **Thông báo:** Khách nhận lịch mới, số dư gốc và kỳ đến hạn tiếp theo.
37. **EOD:** Yêu cầu đang chờ, tiền đã nhận và lịch chưa cập nhật có báo cáo riêng.
38. **Độ trễ:** Có p50, p95, p99 cho thu tiền, posting và cập nhật lịch.
39. **Ngoại lệ:** Có mã case, người phụ trách và thời hạn xử lý.
40. **Truy vết:** Tái dựng được yêu cầu, phân bổ, phê duyệt, bút toán và phiên bản lịch.

## 23. Nguyên tắc vận hành xuyên suốt

Trả trước một phần làm giảm dư nợ gốc đúng số tiền được phân bổ vào gốc. Lãi phát sinh đến ngày hiệu lực và phí trả trước được tính riêng; không cộng chúng vào gốc nếu hợp đồng không quy định. Ngày hiệu lực phải được xác định từ điều khoản, ngày nhận tiền, phê duyệt và ngày giá trị. Sau khi giảm gốc, ngân hàng lập lịch mới theo phương án khách đã chọn: giữ ngày đáo hạn để giảm kỳ trả hoặc giữ mức gốc kỳ để rút ngắn thời hạn.

Lịch mới chỉ được kích hoạt khi khoản thu và bút toán giảm gốc đã được xác nhận. Lịch cũ phải còn khả năng truy vết; mọi điều chỉnh sau posting dùng phiên bản mới và journal điều chỉnh/reversal có tham chiếu. Retry cùng chỉ thị chỉ trả kết quả gốc, không giảm gốc hoặc thu phí hai lần. Hai khoản trả trước độc lập phải được xử lý riêng và kiểm tra trên dư nợ mới nhất.

Trong tải cao, cần kiểm soát các khoản trả trước đồng thời, theo dõi p50/p95/p99 từ tiếp nhận đến kích hoạt lịch, đối soát tiền khách nộp với gốc/lãi/phí, và giữ Unknown Outcome khi chưa rõ journal hoặc lịch đã commit. Cuối ngày, dư nợ trên sổ khoản vay phải khớp tổng gốc còn lại của lịch mới; mọi khoản tiền đã nhận nhưng chưa phân bổ hoặc đã giảm gốc nhưng chưa cập nhật lịch phải có người phụ trách và thời hạn xử lý.
