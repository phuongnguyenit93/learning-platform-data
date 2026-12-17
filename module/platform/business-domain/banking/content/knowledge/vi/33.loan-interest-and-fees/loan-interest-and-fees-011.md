# Thực hành kiểm tra bảng tính lãi bằng dòng biến động dư nợ

Bảng tính lãi khoản vay phải tái lập được số tiền lãi từ các biến động dư nợ, ngày giá trị, lãi suất và quy tắc tính lãi trong hợp đồng. Người kiểm tra cần lần ngược từ số lãi cuối kỳ về từng khoảng thời gian có cùng dư nợ chịu lãi, thay vì chỉ so sánh tổng lãi trên bảng với một con số trên lịch trả nợ.

Điểm quan trọng là **dư nợ tính lãi thay đổi theo ngày hiệu lực của giao dịch**. Giải ngân làm tăng gốc từ ngày giá trị giải ngân; phần gốc được phân bổ từ khoản trả nợ làm giảm gốc từ ngày giá trị thanh toán theo hợp đồng. Phần tiền trả vào lãi và phí không làm giảm dư nợ gốc. Một khoản chuyển tiền đang chờ xác nhận cũng chưa chắc làm giảm dư nợ.

Bảng tính cần phân biệt số dư gốc, lãi phải thu, phí phải thu, khoản thanh toán, khoản điều chỉnh và các giao dịch đang chờ. Nếu gộp tất cả vào một cột “số tiền giao dịch”, phép tính lãi rất dễ sai.

## 1. Các số liệu phải có trước khi kiểm tra

Trước khi tính lại lãi, xác định đúng phiên bản hợp đồng và quy tắc áp dụng cho kỳ đang kiểm tra:

- Số tiền gốc đã giải ngân và dư nợ gốc đầu kỳ.
- Ngày giải ngân, ngày trả nợ và ngày giá trị của từng giao dịch.
- Lãi suất áp dụng cho từng khoảng thời gian, gồm lãi suất cố định hoặc lãi suất thả nổi sau mỗi lần điều chỉnh.
- Cơ sở tính ngày trong năm: 365, 366, 360 hoặc quy ước khác được nêu trong hợp đồng.
- Phương pháp tính lãi: theo dư nợ thực tế từng ngày, dư nợ bình quân hay phương pháp đã thỏa thuận khác.
- Quy tắc tính ngày đầu/cuối kỳ và cách xử lý ngày nghỉ, ngày đến hạn.
- Thứ tự phân bổ khoản thanh toán vào phí, lãi, gốc và các khoản quá hạn.
- Quy tắc làm tròn: theo ngày, theo từng khoảng lãi suất hay chỉ làm tròn tổng kỳ.
- Quy định về lãi quá hạn, lãi chậm trả, lãi trong thời gian ân hạn và lãi khi cơ cấu nợ.
- Các điều chỉnh hồi tố, đảo giao dịch hoặc sửa ngày giá trị đã được phê duyệt.

Không mặc định mọi khoản vay đều dùng cơ sở 365 ngày hoặc cùng cách làm tròn. Bảng tính phải lấy quy tắc từ hợp đồng và cấu hình sản phẩm có hiệu lực tại thời điểm phát sinh.

## 2. Phân biệt dư nợ gốc, dư nợ tính lãi và các khoản phải thu

| Chỉ tiêu | Ý nghĩa | Có trực tiếp làm thay đổi gốc tính lãi không? |
|---|---|---|
| Dư nợ gốc đầu kỳ | Gốc còn phải trả tại đầu kỳ | Là số dư khởi đầu |
| Giải ngân gốc | Tiền vay thực tế đã cấp | Có, làm tăng gốc từ ngày giá trị |
| Gốc đã thu | Phần thanh toán được phân bổ vào gốc | Có, làm giảm gốc từ ngày giá trị |
| Lãi đã phát sinh | Lãi tính trên dư nợ và số ngày | Không, trừ khi hợp đồng cho phép vốn hóa lãi |
| Lãi đã thu | Khoản tiền được phân bổ để thanh toán lãi | Không làm giảm gốc |
| Phí | Phí dịch vụ, phí cam kết, phí trả nợ trước hạn hoặc phí khác | Không làm giảm gốc |
| Lãi quá hạn/chậm trả | Lãi tính trên phần nghĩa vụ quá hạn theo hợp đồng và quy định áp dụng | Không tự động nhập vào gốc |
| Khoản trả đang chờ | Tiền đang được xác minh/chờ clearing hoặc chưa phân bổ | Chưa làm giảm gốc cho đến khi đủ điều kiện ghi nhận |
| Điều chỉnh gốc | Bút toán sửa sai hoặc điều chỉnh được phê duyệt | Có, theo ngày hiệu lực và căn cứ điều chỉnh |

Một khoản thanh toán 12 triệu đồng có thể gồm 10 triệu đồng gốc, 1,5 triệu đồng lãi và 0,5 triệu đồng phí. Nếu bảng tính trừ toàn bộ 12 triệu khỏi dư nợ gốc, dư nợ sẽ thấp hơn thực tế 2 triệu đồng và lãi các ngày sau cũng bị tính thiếu.

## 3. Công thức lãi theo dư nợ thực tế từng ngày

Với phương pháp dư nợ thực tế từng ngày và lãi suất năm không đổi trong một khoảng:

\[
\text{Lãi khoảng}
= \text{Dư nợ tính lãi}
\times \text{Lãi suất năm}
\times \frac{\text{Số ngày}}{\text{Cơ sở ngày}}
\]

Nếu dư nợ hoặc lãi suất thay đổi trong kỳ, chia kỳ thành các khoảng mà trong mỗi khoảng dư nợ tính lãi và lãi suất không đổi:

\[
\text{Lãi kỳ}
= \sum_{i=1}^{n}
\left(
\text{Dư nợ}_i
\times \text{Lãi suất}_i
\times \frac{\text{Số ngày}_i}{\text{Cơ sở ngày}_i}
\right)
\]

Trong ví dụ dùng cơ sở 365 ngày, lãi suất 12%/năm, dư nợ 100 triệu đồng trong 9 ngày:

\[
100.000.000 \times 12\% \times \frac{9}{365}
= 295.890,41 \text{ đồng}
\]

Đây là lãi tính theo công thức minh họa. Số tiền ghi nhận cuối cùng phụ thuộc quy tắc làm tròn trong hợp đồng và hệ thống ngân hàng.

## 4. Dùng ngày giá trị để chia khoảng dư nợ

Ngày giao dịch, ngày hạch toán và ngày giá trị có thể khác nhau:

| Mốc ngày | Ý nghĩa |
|---|---|
| Ngày khách hàng khởi tạo lệnh | Thời điểm khách hàng gửi yêu cầu thanh toán/giải ngân |
| Ngày giao dịch | Ngày giao dịch được thực hiện theo kênh hoặc chứng từ |
| Ngày ngân hàng ghi sổ | Ngày bút toán được ghi vào sổ phụ/hệ thống kế toán |
| Ngày giá trị (value date) | Ngày giao dịch có hiệu lực để tính lãi hoặc xác định nghĩa vụ theo hợp đồng |
| Ngày đến hạn | Ngày khách hàng phải thanh toán theo lịch |

Không lấy ngày tạo lệnh làm ngày giảm dư nợ nếu tiền chưa được nhận và quy tắc hợp đồng không cho phép tính từ ngày đó. Cũng không lấy ngày ghi sổ thay cho ngày giá trị nếu hợp đồng quy định một ngày khác.

Ví dụ khách hàng chuyển tiền trả nợ vào cuối ngày 10, ngân hàng nguồn ghi Nợ ngày 10 nhưng ngân hàng cho vay nhận được tiền ngày 11. Nếu hợp đồng quy định khoản trả nợ chỉ có hiệu lực khi ngân hàng cho vay nhận được tiền, ngày giá trị là ngày 11. Nếu sản phẩm có điều khoản ghi nhận theo ngày khởi tạo tại một kênh nhất định, phải có bằng chứng đáp ứng điều kiện đó. Không tự chọn ngày có lợi hơn cho một bên.

Khi chia khoảng tính lãi, mỗi dòng biến động phải được sắp theo ngày giá trị và quy tắc xử lý giao dịch cùng ngày. Nếu nhiều giao dịch có cùng ngày giá trị, phải xác định thứ tự và cách tính số dư cuối ngày theo quy tắc sản phẩm.

## 5. Ví dụ thực hành: tính lãi từ các dòng biến động dư nợ

Giả sử khoản vay có dư nợ đầu ngày 01/06 là 100.000.000 đồng, lãi suất cố định 12%/năm trong kỳ tháng 6, cơ sở 365 ngày. Các giao dịch đã được xác minh có ngày giá trị như sau:

| Ngày giá trị | Giao dịch | Biến động gốc | Dư nợ gốc sau giao dịch |
|---|---|---:|---:|
| 01/06 | Dư nợ đầu kỳ | — | 100.000.000 |
| 10/06 | Thu gốc đã phân bổ | -20.000.000 | 80.000.000 |
| 20/06 | Giải ngân đợt tiếp theo | +30.000.000 | 110.000.000 |

Theo quy ước ví dụ, số dư mới có hiệu lực từ chính ngày giá trị. Vì vậy, kỳ tháng 6 được chia thành:

| Khoảng ngày | Dư nợ tính lãi | Số ngày | Lãi suất | Lãi chưa làm tròn |
|---|---:|---:|---:|---:|
| 01/06–09/06 | 100.000.000 | 9 | 12% | 295.890,41 |
| 10/06–19/06 | 80.000.000 | 10 | 12% | 263.013,70 |
| 20/06–30/06 | 110.000.000 | 11 | 12% | 397.808,22 |
| **Tổng** | | **30** | | **956.712,33** |

Tính tổng:

\[
\begin{aligned}
\text{Lãi tháng 6}={}&
100.000.000 \times 12\% \times \frac{9}{365}\\
&+80.000.000 \times 12\% \times \frac{10}{365}\\
&+110.000.000 \times 12\% \times \frac{11}{365}\\
={}&956.712,33 \text{ đồng}
\end{aligned}
\]

Nếu hợp đồng quy định làm tròn đến đồng ở cuối kỳ, lãi phải thu là 956.712 đồng. Nếu quy định làm tròn từng khoảng, kết quả phải được tính theo cách đó; bảng kiểm tra cần ghi rõ quy tắc đã dùng.

### 5.1. Kiểm tra số dư cuối kỳ

Phương trình đối chiếu gốc:

\[
\text{Gốc cuối kỳ}
= \text{Gốc đầu kỳ}
+ \text{Gốc giải ngân}
- \text{Gốc đã thu}
\pm \text{Điều chỉnh gốc hợp lệ}
\]

Trong ví dụ:

\[
100.000.000 + 30.000.000 - 20.000.000
= 110.000.000 \text{ đồng}
\]

Nếu bảng tính lãi dùng dư nợ cuối kỳ 110 triệu cho toàn bộ 30 ngày, lãi sẽ bị tính cao. Nếu dùng dư nợ đầu kỳ 100 triệu cho toàn bộ kỳ, lãi sẽ bị tính thiếu. Phải chia kỳ tại từng ngày giá trị làm thay đổi gốc.

### 5.2. Nếu khoản trả gốc có ngày giá trị muộn hơn

Giả sử khoản thu gốc 20 triệu được ghi sổ ngày 10/06 nhưng ngày giá trị theo hợp đồng là 11/06. Khi đó:

- Dư nợ 100 triệu được tính cho 10 ngày, từ 01/06 đến 10/06.
- Dư nợ 80 triệu được tính từ 11/06 đến 19/06, là 9 ngày.
- Dư nợ 110 triệu được tính từ 20/06 đến 30/06, là 11 ngày.

Lãi tăng thêm so với trường hợp ngày giá trị 10/06 là:

\[
20.000.000 \times 12\% \times \frac{1}{365}
= 6.575,34 \text{ đồng}
\]

Chênh lệch một ngày có thể nhỏ với khoản vay này nhưng đáng kể khi số tiền lớn, nhiều khoản vay hoặc nhiều kỳ. Bảng tính phải dùng đúng ngày giá trị, không tự động dùng ngày ghi sổ.

## 6. Xử lý lãi suất thay đổi trong kỳ

Với lãi suất thả nổi, mỗi lần điều chỉnh tạo mốc chia kỳ mới. Phải xác định ngày hiệu lực lãi suất mới, lãi suất tham chiếu, biên độ, sàn/trần nếu có và cách xử lý khi ngày điều chỉnh rơi vào ngày nghỉ.

Ví dụ dư nợ gốc không đổi ở mức 100 triệu đồng trong tháng 6:

| Khoảng ngày | Dư nợ | Lãi suất năm | Số ngày |
|---|---:|---:|---:|
| 01/06–14/06 | 100.000.000 | 12% | 14 |
| 15/06–30/06 | 100.000.000 | 13% | 16 |

\[
\begin{aligned}
\text{Lãi kỳ}={}&
100.000.000 \times 12\% \times \frac{14}{365}\\
&+100.000.000 \times 13\% \times \frac{16}{365}\\
={}&1.030.136,99 \text{ đồng}
\end{aligned}
\]

Không áp dụng lãi suất mới cho toàn bộ tháng nếu ngày hiệu lực chỉ bắt đầu từ 15/06. Không sửa ngược lãi suất các ngày trước khi chưa có căn cứ hợp đồng hoặc quyết định điều chỉnh hợp lệ.

## 7. Phân bổ khoản thanh toán trước khi cập nhật dư nợ gốc

Một khoản tiền khách hàng chuyển vào có thể phải thanh toán phí, lãi đến hạn, lãi quá hạn, gốc đến hạn hoặc khoản khác theo thứ tự đã thỏa thuận. Bảng tính lãi phải lấy **phần được phân bổ vào gốc**, không lấy toàn bộ tiền nhận được.

Ví dụ khách hàng thanh toán 12.000.000 đồng:

| Thành phần phân bổ | Số tiền |
|---|---:|
| Phí đến hạn | 500.000 |
| Lãi phải thu | 1.500.000 |
| Gốc được thu | 10.000.000 |
| **Tổng tiền nhận** | **12.000.000** |

Nếu dư nợ gốc trước thu là 100 triệu đồng, dư nợ sau thu là 90 triệu đồng. Bảng tính nào trừ toàn bộ 12 triệu khỏi gốc sẽ cho ra 88 triệu và tính thiếu lãi trong các ngày sau. Nếu hợp đồng quy định thứ tự phân bổ khác, phải áp dụng đúng thứ tự đó.

Các cột cần lưu riêng:

- Tổng tiền thực nhận.
- Phần phân bổ phí.
- Phần phân bổ lãi trong hạn.
- Phần phân bổ lãi quá hạn/chậm trả.
- Phần phân bổ gốc.
- Phần chưa phân bổ hoặc đang chờ tra soát.

Không cộng phí vào dư nợ gốc chỉ để đơn giản hóa bảng tính. Việc vốn hóa phí/lãi vào gốc chỉ thực hiện nếu hợp đồng, quy định và phê duyệt cho phép, đồng thời phải có bút toán riêng.

## 8. Lãi trong hạn, lãi quá hạn và lãi chậm trả

Các loại lãi có thể có cơ sở và mức lãi suất khác nhau. Không cộng tất cả thành một lãi suất duy nhất nếu hợp đồng tách riêng.

| Loại | Cơ sở tính thường gặp | Kiểm tra |
|---|---|---|
| Lãi trong hạn | Dư nợ gốc trong hạn theo ngày | Lãi suất trong hạn, ngày giá trị và cơ sở ngày |
| Lãi quá hạn | Phần gốc quá hạn theo thời gian quá hạn | Ngày bắt đầu quá hạn, số gốc quá hạn và tỷ lệ áp dụng |
| Lãi chậm trả trên lãi | Khoản lãi đến hạn chưa thanh toán | Cơ sở, mức lãi và giới hạn theo hợp đồng/quy định |
| Lãi trong thời gian ân hạn | Gốc có thể chưa đến hạn nhưng lãi vẫn phát sinh tùy sản phẩm | Điều khoản ân hạn và lịch thu lãi |
| Lãi sau cơ cấu | Dư nợ và lịch mới theo quyết định cơ cấu | Ngày hiệu lực, mức lãi mới và cách phân bổ kỳ |

Ví dụ một khoản vay có 50 triệu đồng gốc quá hạn và 70 triệu đồng gốc còn trong hạn. Bảng tính phải tách 50 triệu đồng để tính lãi quá hạn theo mức áp dụng và 70 triệu đồng để tính lãi trong hạn, nếu hợp đồng và quy định yêu cầu phân nhóm như vậy. Không áp dụng lãi quá hạn cho toàn bộ 120 triệu đồng chỉ vì một phần gốc bị quá hạn.

Ngày chuyển một phần gốc sang quá hạn phải căn cứ lịch trả nợ, số tiền đã nhận và ngày giá trị. Nếu khách hàng trả một phần, chỉ phần nghĩa vụ còn thiếu được xử lý theo trạng thái quá hạn tương ứng.

## 9. Lãi phát sinh, lãi phải thu và lãi đã thu

Ba trạng thái này không đồng nghĩa:

- **Lãi phát sinh:** số lãi đã tính theo dư nợ và số ngày đến thời điểm tính.
- **Lãi phải thu:** số tiền lãi đã được ghi nhận là khoản phải thu theo chính sách kế toán.
- **Lãi đã thu:** phần tiền thực nhận và được phân bổ để thanh toán lãi.

Bảng tính có thể tính lãi hàng ngày nhưng ngân hàng chỉ ghi nhận bút toán dồn tích theo chu kỳ. Ngược lại, lãi có thể đã ghi nhận phải thu nhưng khách hàng chưa thanh toán. Không coi lãi phải thu là tiền đã nhận và không giảm dư nợ gốc khi thu lãi.

Ví dụ lãi phát sinh trong kỳ là 956.712 đồng. Nếu chưa đến ngày thu, dư nợ gốc vẫn 110 triệu đồng và lãi phải thu có thể tăng 956.712 đồng theo quy tắc kế toán. Khi khách hàng thanh toán lãi, khoản phải thu lãi giảm; gốc không đổi trừ khi khoản thanh toán còn có phần được phân bổ vào gốc.

## 10. Kiểm tra ngày nghỉ, cut-off và ngày giá trị

Ngày đến hạn rơi vào ngày nghỉ, ngày lễ hoặc thời điểm hệ thống thanh toán đã qua cut-off có thể ảnh hưởng ngày ngân hàng ghi nhận tiền. Bảng tính cần sử dụng quy tắc đã công bố:

- Ngày đến hạn có được chuyển sang ngày làm việc tiếp theo không?
- Khoản tiền được tính đúng hạn theo ngày khởi tạo hay ngày ngân hàng nhận?
- Ngày giá trị của thanh toán liên ngân hàng là ngày nào?
- Có tính lãi cho ngày đến hạn hay không, theo quy ước đầu/cuối kỳ nào?
- Nếu tiền về sau cut-off, ngày hiệu lực được xác định thế nào?
- Khi ngày giá trị được điều chỉnh, lãi của các ngày liên quan được tính lại ra sao?

Không tự dịch ngày đến hạn sang ngày làm việc tiếp theo nếu hợp đồng/quy định không cho phép. Không dùng thời điểm khách hàng chụp màn hình chuyển tiền làm căn cứ giảm gốc.

## 11. Kiểm tra giải ngân nhiều lần

Với khoản vay giải ngân theo nhiều đợt, mỗi đợt làm tăng dư nợ từ ngày giá trị tương ứng. Không tính lãi trên toàn bộ hạn mức đã phê duyệt khi khách hàng chưa rút vốn, trừ phí cam kết hoặc khoản phí khác có quy tắc riêng.

| Ngày giá trị | Sự kiện | Biến động gốc | Dư nợ sau sự kiện |
|---|---|---:|---:|
| 01/07 | Giải ngân đợt 1 | +500 triệu | 500 triệu |
| 08/07 | Giải ngân đợt 2 | +300 triệu | 800 triệu |
| 20/07 | Giải ngân đợt 3 | +200 triệu | 1 tỷ |

Nếu lãi suất và cơ sở ngày không đổi, bảng tính chia thành ba khoảng:

- 01/07–07/07: 500 triệu đồng trong 7 ngày.
- 08/07–19/07: 800 triệu đồng trong 12 ngày.
- 20/07 đến ngày cuối kỳ: 1 tỷ đồng.

Tổng lãi là tổng lãi từng khoảng. Nếu khoản giải ngân được phê duyệt nhưng chưa chuyển tiền, không đưa số tiền đó vào dư nợ tính lãi.

## 12. Trả nợ trước hạn và phí trả trước hạn

Trả nợ trước hạn có thể làm giảm dư nợ gốc từ ngày giá trị thực nhận và được phân bổ. Phí trả trước hạn là khoản riêng, không phải tiền gốc và không làm giảm gốc.

Hồ sơ cần kiểm tra:

- Số tiền khách hàng đề nghị trả trước.
- Phần gốc thực được chấp nhận trả trước.
- Lãi phát sinh đến ngày thanh toán.
- Phí trả trước hạn và cơ sở tính.
- Ngày giá trị khoản thanh toán.
- Lịch trả nợ mới sau khi trả trước: giảm kỳ hạn hay giảm số tiền mỗi kỳ.
- Quy tắc tính lãi từ ngày sau khi giảm gốc.

Ví dụ khách hàng trả trước 100 triệu đồng gốc và phải trả phí 1 triệu đồng. Nếu tổng tiền nhận là 101 triệu đồng, chỉ 100 triệu đồng làm giảm dư nợ gốc; 1 triệu đồng được ghi nhận là phí theo biểu phí/hợp đồng. Không trừ 101 triệu khỏi gốc.

## 13. Điều chỉnh hồi tố, đảo giao dịch và sửa ngày giá trị

Một giao dịch có thể được sửa hoặc đảo sau khi đã ghi sổ. Khi điều chỉnh ảnh hưởng đến dư nợ trong quá khứ, lãi từ ngày hiệu lực có thể phải tính lại.

| Sự kiện | Tác động đến bảng tính lãi |
|---|---|
| Giải ngân ghi trùng | Loại phần ghi trùng bằng bút toán đảo có tham chiếu; tính lại lãi từ ngày hiệu lực sai |
| Thu gốc ghi trùng | Khôi phục phần gốc bị giảm sai và tính lại lãi từ ngày hiệu lực; không xóa lịch sử |
| Thanh toán đã ghi Nợ nhưng khoản vay chưa ghi Có | Giữ trạng thái chưa rõ; tra soát trước khi giảm gốc |
| Sửa ngày giá trị | Chia lại các khoảng ngày và tính lại lãi có ảnh hưởng |
| Reversal khoản thanh toán | Khôi phục nghĩa vụ theo ngày giá trị đảo có hiệu lực và tính lãi lại theo quy tắc |
| Miễn/giảm lãi được duyệt | Ghi nhận điều chỉnh lãi riêng, có lý do, người duyệt và phạm vi ngày |

Không sửa trực tiếp số lãi cuối kỳ để khớp số mong muốn. Phải xác định dòng biến động gây sai, ngày hiệu lực, số tiền và bút toán điều chỉnh. Bảng tính cần lưu phiên bản trước/sau và người phê duyệt.

## 14. Retry cùng lệnh và hai khoản thanh toán độc lập

Đây là điểm kiểm tra bắt buộc khi đối chiếu dòng biến động dư nợ. Cùng một lệnh thanh toán bị gửi lại do timeout chỉ được ghi nhận một lần. Hai lệnh riêng được khách hàng xác nhận độc lập phải được ghi nhận cả hai, kể cả khi cùng tài khoản nguồn, cùng số tiền và cùng ngày.

| Trường hợp | Dấu hiệu | Cách xử lý trong bảng tính |
|---|---|---|
| Retry cùng lệnh | Cùng mã yêu cầu/khóa chống gửi trùng, cùng khoản vay và nội dung | Chỉ giữ một dòng biến động gốc; các lần gửi lại chỉ là log/trạng thái |
| Hai lệnh thanh toán độc lập | Hai mã lệnh riêng, hai chỉ thị hợp lệ | Có hai dòng tiền nhận và phân bổ riêng |
| Cùng mã nhưng khác số tiền/khoản vay | Nội dung không khớp lệnh gốc | Đưa vào ngoại lệ, không sửa dòng gốc |
| Đã ghi Nợ nguồn nhưng khoản vay chưa ghi Có | Kết quả chưa rõ | Chưa tạo dòng giảm gốc cho đến khi xác định tiền và ngày giá trị |
| Phản hồi timeout sau khi đã ghi Có | Giao dịch có thể đã hoàn tất | Tra cứu mã gốc và dùng kết quả đã ghi nhận; không tạo khoản thu lần hai |

Ví dụ dư nợ gốc là 300 triệu đồng. Khách hàng tạo lệnh PAY-501 trả 50 triệu đồng; ứng dụng timeout và gửi lại PAY-501. Ngân hàng chỉ ghi nhận một khoản trả gốc theo phần đã phân bổ. Sau đó khách hàng chủ động tạo PAY-502 trả thêm 50 triệu đồng. Nếu hai lệnh đều được nhận hợp lệ, có hai dòng thanh toán riêng, tổng tiền thực nhận là 100 triệu đồng. Nếu cả hai khoản đều được phân bổ toàn bộ vào gốc, dư nợ giảm còn 200 triệu đồng.

Không xác định giao dịch trùng chỉ dựa trên số tiền, tài khoản nguồn hoặc ngày. Cũng không bỏ qua lệnh thứ hai chỉ vì cùng số tiền với lệnh thứ nhất.

## 15. Kiểm tra phí khoản vay tách biệt với lãi

Các khoản phí phải được kiểm tra theo biểu phí, hợp đồng và sự kiện phát sinh. Phí không tự động được cộng vào dư nợ gốc hoặc đưa vào công thức lãi trên gốc.

| Loại phí | Cơ sở tính thường gặp | Kiểm tra |
|---|---|---|
| Phí thu xếp/cấp tín dụng | Số tiền được phê duyệt hoặc cam kết | Thời điểm thu, miễn giảm và hoàn phí |
| Phí cam kết | Phần cam kết chưa giải ngân theo thời gian | Số dư tính phí, tỷ lệ, cơ sở ngày và ngày hiệu lực |
| Phí giải ngân | Số tiền mỗi lần giải ngân | Mức tối thiểu/tối đa và thời điểm thu |
| Phí trả nợ trước hạn | Phần gốc trả trước | Tỷ lệ, khoảng thời gian và trường hợp miễn |
| Phí quản lý tài khoản/khoản vay | Theo kỳ hoặc theo hợp đồng | Kỳ thu, số tiền và điều kiện |
| Phí xử lý tài sản bảo đảm | Dịch vụ định giá, đăng ký hoặc giải chấp | Chứng từ, biểu phí và bên chịu phí |
| Phí chậm trả | Nghĩa vụ thanh toán chậm theo điều khoản | Cơ sở tính, ngày phát sinh và giới hạn áp dụng |

Nếu phí được thu bằng cách trích tài khoản khách hàng, phải ghi nhận khoản tiền và tài khoản kế toán phù hợp. Không ghi giảm dư nợ gốc trừ khi khoản thu được phân bổ vào gốc.

## 16. Kiểm tra bảng tính lãi bằng bảng biến động

Một bảng kiểm tra có thể tổ chức thành ba vùng: dữ liệu giao dịch gốc, bảng chia khoảng tính lãi và bảng đối chiếu kết quả.

### 16.1. Bảng dữ liệu giao dịch

| Cột | Nội dung | Quy tắc |
|---|---|---|
| Mã giao dịch | Mã duy nhất của giải ngân/thu nợ/điều chỉnh | Dùng để truy vết và nhận diện retry |
| Ngày giao dịch | Ngày thực hiện theo chứng từ/kênh | Không tự dùng làm ngày tính lãi |
| Ngày ghi sổ | Ngày bút toán được ghi nhận | Có thể khác ngày giá trị |
| Ngày giá trị | Ngày làm thay đổi dư nợ tính lãi | Là căn cứ chia khoảng theo hợp đồng |
| Loại giao dịch | Giải ngân, thu gốc, thu lãi, phí, đảo, điều chỉnh | Xác định tác động đúng cột |
| Tổng tiền | Số tiền thực nhận/chi | Không dùng trực tiếp để thay đổi gốc nếu gồm lãi/phí |
| Phần gốc | Số tiền được phân bổ vào gốc | Làm thay đổi dư nợ gốc |
| Phần lãi | Số tiền được phân bổ vào lãi | Giảm lãi phải thu, không giảm gốc |
| Phần phí | Số tiền được phân bổ vào phí | Giảm phí phải thu/ghi nhận thu phí |
| Mã lệnh gốc | Mã chống gửi trùng hoặc mã tham chiếu | Dùng để xác định retry và tra soát |
| Trạng thái | Đã ghi nhận, chờ, hủy, đảo, tra soát | Chỉ giao dịch đủ điều kiện mới đưa vào biến động gốc |

### 16.2. Bảng chia khoảng tính lãi

| Cột | Nội dung |
|---|---|
| Ngày bắt đầu | Ngày đầu khoảng có cùng dư nợ và lãi suất |
| Ngày kết thúc | Ngày cuối khoảng trước biến động tiếp theo |
| Số ngày | Số ngày thực tế theo quy ước tính |
| Dư nợ đầu khoảng | Gốc tính lãi sau khi áp dụng các biến động có hiệu lực |
| Lãi suất năm | Lãi suất có hiệu lực trong khoảng |
| Cơ sở ngày | 365/366/360 hoặc quy ước hợp đồng |
| Lãi chưa làm tròn | Dư nợ × lãi suất × số ngày / cơ sở ngày |
| Lãi ghi nhận | Kết quả sau quy tắc làm tròn |

### 16.3. Công thức kiểm tra trong bảng tính

Nếu bảng khoảng tính lãi có các cột:

- B: Dư nợ tính lãi.
- C: Lãi suất năm ở dạng phần trăm.
- D: Số ngày trong khoảng.
- E: Cơ sở ngày.
- F: Lãi chưa làm tròn.

Công thức cho dòng đầu tiên:

~~~excel
=B2*C2*D2/E2
~~~

Nếu hợp đồng quy định làm tròn tổng kỳ, tổng lãi có thể được tính:

~~~excel
=ROUND(SUM(F2:F20),0)
~~~

Nếu hợp đồng quy định làm tròn từng ngày hoặc từng khoảng, phải làm tròn tại đúng bước đó; không dùng công thức làm tròn tổng kỳ thay cho quy tắc làm tròn từng dòng.

Với bảng giao dịch, dư nợ sau mỗi biến động có thể được kiểm tra theo:

~~~text
Dư nợ sau giao dịch
= Dư nợ trước giao dịch
+ Phần gốc giải ngân
- Phần gốc được thu
+/- Điều chỉnh gốc đã được duyệt
~~~

Chỉ đưa giao dịch đã xác minh và có ngày giá trị hợp lệ vào chuỗi biến động. Giao dịch đang chờ hoặc retry cùng mã không tạo thêm một dòng giảm gốc.

## 17. Các phép đối chiếu bắt buộc

Khi kiểm tra bảng tính lãi, thực hiện các phép đối chiếu sau:

1. Tổng giải ngân gốc trên bảng tính khớp sổ phụ khoản vay và chứng từ chuyển tiền.
2. Tổng gốc thu khớp phần phân bổ gốc, không phải tổng tiền khách hàng chuyển.
3. Dư nợ đầu kỳ cộng giải ngân trừ gốc thu và điều chỉnh bằng dư nợ cuối kỳ.
4. Mỗi biến động được áp dụng từ đúng ngày giá trị.
5. Các khoảng tính lãi không bị chồng ngày hoặc bỏ sót ngày.
6. Lãi suất từng khoảng khớp quyết định điều chỉnh/hợp đồng.
7. Cơ sở ngày và quy tắc làm tròn đúng sản phẩm.
8. Lãi trong hạn, lãi quá hạn và lãi chậm trả được tách theo cơ sở.
9. Lãi đã thu khớp khoản thanh toán được phân bổ; lãi phải thu còn lại không bị xóa nhầm.
10. Phí được hạch toán riêng và không làm giảm gốc nếu không được phân bổ vào gốc.
11. Giao dịch retry cùng mã chỉ xuất hiện một lần trong chuỗi biến động.
12. Hai giao dịch độc lập có mã riêng được giữ cả hai, dù cùng số tiền/tài khoản/ngày.
13. Các giao dịch đảo/điều chỉnh có tham chiếu đến giao dịch gốc và người phê duyệt.
14. Tổng lãi trên bảng tính khớp tài khoản lãi phải thu/thu nhập lãi theo chính sách kế toán.
15. Chênh lệch được giải thích theo từng mã giao dịch, khoảng ngày và phép tính, không chỉ bằng một bút toán tổng.

## 18. Bút toán liên quan đến lãi và thu nợ

Bút toán thực tế phụ thuộc sơ đồ tài khoản của ngân hàng. Các ví dụ dưới đây minh họa quan hệ giữa dư nợ gốc, lãi phải thu, thu lãi và phí.

### 18.1. Giải ngân khoản vay

Ngân hàng giải ngân 100 triệu đồng:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Cho vay khách hàng - gốc | 100.000.000 | |
| Tiền gửi thanh toán/tiền thanh toán | | 100.000.000 |

Dư nợ gốc tăng từ ngày giá trị giải ngân.

### 18.2. Dồn tích lãi

Lãi trong kỳ được tính là 956.712 đồng:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Lãi phải thu | 956.712 | |
| Thu nhập lãi cho vay | | 956.712 |

Bút toán dồn tích không có nghĩa khách hàng đã thanh toán lãi.

### 18.3. Thu khoản thanh toán gồm gốc, lãi và phí

Giả sử ngân hàng nhận 12 triệu đồng và phân bổ 10 triệu gốc, 1,5 triệu lãi, 0,5 triệu phí:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng/tiền thanh toán nhận về | 12.000.000 | |
| Cho vay khách hàng - gốc | | 10.000.000 |
| Lãi phải thu | | 1.500.000 |
| Phí phải thu/thu nhập phí theo chính sách | | 500.000 |

Sau bút toán, gốc chỉ giảm 10 triệu đồng. Lãi phải thu giảm 1,5 triệu và phí phải thu/thu nhập phí được xử lý riêng.

## 19. Xử lý sai lệch thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Lãi cao hơn bảng kiểm tra | Ngày trả gốc bị lùi, dư nợ bị giữ ở mức cao, lãi suất hoặc cơ sở ngày sai | So ngày giá trị, chuỗi dư nợ và lãi suất từng khoảng |
| Lãi thấp hơn bảng kiểm tra | Dùng ngày khởi tạo lệnh thay ngày nhận tiền, trừ toàn bộ khoản thanh toán khỏi gốc | Kiểm tra clearing, phân bổ thanh toán và ngày giá trị |
| Dư nợ cuối kỳ không khớp | Bỏ sót giải ngân, thu gốc hoặc điều chỉnh | Đối chiếu sổ phụ theo mã giao dịch |
| Lãi tăng đột biến một ngày | Giao dịch cùng ngày áp dụng sai thứ tự, ngày bị tính hai lần hoặc bỏ sót | Kiểm tra ranh giới khoảng và quy tắc ngày giá trị |
| Lãi quá hạn áp dụng trên toàn bộ dư nợ | Không tách phần gốc quá hạn | Đối chiếu lịch trả nợ và phần gốc còn thiếu |
| Lãi bị tính trên phí | Phí bị cộng vào gốc tính lãi không đúng điều khoản | Tách tài khoản gốc, lãi và phí |
| Hai khoản thu cùng số tiền bị gộp | Dùng số tiền/ngày/tài khoản làm tiêu chí nhận diện trùng | Kiểm tra mã lệnh, chỉ thị và xác nhận của khách hàng |
| Retry bị ghi nhận hai lần | Không tra cứu trạng thái lệnh gốc | Đối chiếu khóa chống gửi trùng, bút toán và clearing |
| Lãi không thay đổi sau điều chỉnh lãi suất | Thiếu mốc chia kỳ hoặc dùng lãi suất mới cho sai khoảng | Kiểm tra ngày hiệu lực và quyết định điều chỉnh |
| Số lãi đúng nhưng tài khoản kế toán lệch | Bút toán dồn tích/thu lãi sai kỳ hoặc sai tài khoản | Đối chiếu bảng tính, sổ phụ và sổ cái |

## 20. Tải cao, độ trễ và tính đúng của bảng lãi

Cuối tháng, ngày đến hạn hoặc thời điểm chạy batch tính lãi có thể có nhiều giao dịch giải ngân và trả nợ đồng thời. Ngân hàng phải bảo đảm bảng lãi được tính trên tập biến động đã xác định trạng thái và ngày giá trị.

Các yêu cầu nghiệp vụ:

- Đo p95/p99 từ khi giao dịch được xác nhận đến khi biến động dư nợ được phản ánh trong bảng tính lãi.
- Xác định SLA cho cập nhật dư nợ, tính lãi cuối ngày/cuối kỳ và phát hành thông báo lãi.
- Không đưa lệnh đang chờ vào phần gốc đã thu nếu tiền chưa được xác nhận theo quy tắc.
- Retry cùng mã giao dịch chỉ tạo một biến động; hai lệnh độc lập tạo hai biến động riêng.
- Các giao dịch cùng ngày được xử lý theo thứ tự/ngày giá trị đã quy định.
- Khi có điều chỉnh hồi tố, tính lại đúng khoảng ngày bị ảnh hưởng và lưu phiên bản trước/sau.
- Lãi và dư nợ phải đối chiếu được với sổ phụ, tài khoản lãi phải thu và sổ cái.
- Nếu kết quả thanh toán chưa rõ, giữ trạng thái chờ và mã tham chiếu; không tự giảm gốc hoặc tính lãi trên dư nợ giả định.
- Không làm tròn hoặc gom nhóm quá sớm khiến tổng lãi lệch so với quy tắc hợp đồng.

Tốc độ chạy batch không được làm thay đổi kết quả tính lãi. Nếu một khoản trả nợ được ghi nhận trong khi batch đang chạy, phải có quy tắc chốt dữ liệu và xử lý giao dịch đến muộn để không bỏ sót hoặc tính hai lần.

## 21. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| INT-01 | Khoản vay có dư nợ không đổi trong cả kỳ | Lãi tính đúng theo dư nợ, lãi suất, số ngày và cơ sở ngày trong hợp đồng. |
| INT-02 | Có một khoản thu gốc giữa kỳ | Chia kỳ tại ngày giá trị; dư nợ mới được áp dụng đúng từ ngày hiệu lực. |
| INT-03 | Có nhiều lần giải ngân trong kỳ | Mỗi lần giải ngân làm tăng gốc từ ngày giá trị riêng; không tính lãi trên hạn mức chưa rút. |
| INT-04 | Khoản trả gồm gốc, lãi và phí | Chỉ phần phân bổ gốc làm giảm dư nợ gốc; lãi và phí được theo dõi riêng. |
| INT-05 | Ngày ghi sổ khác ngày giá trị | Bảng tính dùng ngày giá trị theo hợp đồng; lưu cả ngày ghi sổ để truy vết. |
| INT-06 | Lệnh thanh toán được khởi tạo trước hạn nhưng tiền về sau cut-off | Xác định ngày thanh toán hợp lệ theo kênh và điều khoản; không tự lấy ngày khởi tạo làm ngày giảm gốc. |
| INT-07 | Lãi suất thay đổi giữa kỳ | Chia khoảng tại ngày hiệu lực lãi suất mới; mỗi khoảng dùng đúng lãi suất. |
| INT-08 | Khoản vay dùng cơ sở 366 ngày trong năm nhuận | Số ngày và mẫu số 366 được áp dụng đúng theo hợp đồng. |
| INT-09 | Hợp đồng dùng cơ sở 360 ngày | Bảng tính dùng 360; không thay bằng 365 theo mặc định. |
| INT-10 | Giao dịch có ngày giá trị trùng nhau | Thứ tự và số dư áp dụng trong ngày theo quy tắc sản phẩm; không bỏ sót hoặc tính trùng ngày. |
| INT-11 | Một kỳ có nhiều khoảng dư nợ khác nhau | Tổng lãi bằng tổng lãi từng khoảng; số ngày không chồng lấn và bao phủ đủ kỳ. |
| INT-12 | Khoản vay có phần gốc quá hạn và phần còn trong hạn | Tách đúng cơ sở tính lãi trong hạn/quá hạn theo hợp đồng và quy định. |
| INT-13 | Khách hàng trả một phần nghĩa vụ đến hạn | Phân bổ theo thứ tự hợp đồng; chỉ phần gốc được thu làm giảm gốc, phần thiếu tiếp tục được theo dõi. |
| INT-14 | Khoản thanh toán chưa rõ kết quả | Không giảm gốc hoặc dừng tính lãi trên giả định; giữ trạng thái chờ và tra soát mã lệnh. |
| INT-15 | Cùng mã lệnh trả nợ được gửi lại nhiều lần | Chỉ một khoản thu và một biến động gốc; các lần gửi lại trả trạng thái gốc. |
| INT-16 | Hai lệnh thanh toán độc lập cùng tài khoản và cùng số tiền | Ghi nhận hai giao dịch nếu có hai mã/chỉ thị hợp lệ; không gộp chỉ vì số tiền giống nhau. |
| INT-17 | Cùng mã lệnh nhưng thay đổi số tiền hoặc khoản vay | Báo xung đột, không ghi nhận nội dung mới dưới mã cũ. |
| INT-18 | Giải ngân bị gửi lại cùng mã sau timeout | Chỉ một biến động tăng gốc; không tính lãi hai lần trên khoản giải ngân trùng. |
| INT-19 | Giải ngân hai đợt độc lập cùng số tiền | Ghi nhận hai lần tăng gốc theo hai ngày giá trị và mã giao dịch riêng. |
| INT-20 | Trả nợ trước hạn có phí | Gốc giảm theo phần trả gốc thực tế; phí được hạch toán riêng và không làm giảm gốc. |
| INT-21 | Phí cam kết trên phần chưa giải ngân | Tính phí theo số dư cam kết và ngày theo hợp đồng; không đưa phí vào gốc tính lãi nếu không có căn cứ. |
| INT-22 | Lãi được dồn tích nhưng chưa thu | Lãi phải thu tăng; dư nợ gốc không giảm và trạng thái không hiển thị đã thanh toán. |
| INT-23 | Thu lãi nhưng không thu gốc | Giảm lãi phải thu; dư nợ gốc giữ nguyên. |
| INT-24 | Giao dịch thu gốc bị đảo sau khi đã ghi nhận | Khôi phục gốc theo ngày hiệu lực đảo và tính lại lãi cho khoảng bị ảnh hưởng; giữ dấu vết. |
| INT-25 | Sửa ngày giá trị của khoản trả nợ | Chia lại khoảng ngày và tính lại chênh lệch lãi; có phê duyệt và lý do. |
| INT-26 | Lãi suất thả nổi được cập nhật hồi tố theo quyết định hợp lệ | Chỉ điều chỉnh khoảng thuộc phạm vi hiệu lực; lưu phiên bản lãi suất và người duyệt. |
| INT-27 | Làm tròn lãi theo từng ngày/từng khoảng/cuối kỳ | Kết quả theo đúng phương pháp làm tròn được quy định; không tự đổi cách làm tròn. |
| INT-28 | Tổng lãi trên bảng tính so với lãi phải thu/sổ cái | Khớp hoặc có chênh lệch được truy đến mã giao dịch, khoảng ngày và bút toán. |
| INT-29 | Batch tính lãi chạy trong lúc giao dịch thanh toán đến | Có quy tắc chốt dữ liệu; giao dịch được tính đúng một lần theo ngày giá trị và không bị bỏ sót. |
| INT-30 | Đối soát cuối kỳ có giao dịch chưa rõ kết quả | Có mã tham chiếu, số tiền, ngày giá trị dự kiến, tài khoản nguồn/nhận, trạng thái, người xử lý và hạn xử lý; không đóng ngoại lệ khi chưa có bằng chứng. |

Thực hành kiểm tra bảng tính lãi bằng dòng biến động dư nợ đạt yêu cầu khi người kiểm tra có thể tái lập từng khoảng lãi từ dư nợ và lãi suất có hiệu lực, xác minh ngày giá trị của mọi biến động, đối chiếu phần gốc được phân bổ với sổ phụ, tách lãi và phí khỏi gốc, nhận diện chính xác retry và hai khoản thanh toán độc lập, và giải thích được mọi chênh lệch đến từng giao dịch/bút toán.
