# Khoảng thời gian tính lãi theo điều khoản khoản vay

Lãi vay được xác định theo dư nợ chịu lãi, lãi suất áp dụng và số ngày thuộc kỳ tính lãi. Để tính đúng, ngân hàng phải xác định ngày khoản tiền bắt đầu được coi là đã giải ngân, ngày khoản trả gốc có hiệu lực, khoảng ngày nào áp dụng từng mức lãi suất và quy ước đếm ngày nào được ghi trong hợp đồng. Ngày khách hàng gửi yêu cầu, ngày ngân hàng hạch toán và ngày giá trị có thể khác nhau; không được tự chọn một ngày thuận tiện để tính lãi.

Một khoản vay có thể thay đổi dư nợ giữa kỳ do giải ngân thêm, trả gốc một phần, thu hồi tiền, đảo giao dịch hoặc điều chỉnh hợp lệ. Lãi suất cũng có thể thay đổi theo kỳ điều chỉnh hoặc theo điều kiện hợp đồng. Mỗi khi dư nợ chịu lãi, lãi suất hoặc quy tắc tính ngày thay đổi, kỳ tính lãi cần được chia thành các đoạn tương ứng. Tổng lãi là tổng lãi của các đoạn, sau khi áp dụng quy tắc làm tròn và ghi nhận của sản phẩm.

Bài này tập trung vào khoảng thời gian tính lãi theo điều khoản khoản vay: ngày bắt đầu/kết thúc, ngày giá trị và ngày hạch toán, quy ước Actual/365, Actual/Actual, Actual/360 hoặc 30/360, ngày nghỉ và giờ cut-off, thay đổi dư nợ/lãi suất, trả nợ sớm, quá hạn, ân hạn, ghi nhận lãi dồn tích và đối soát. Các công thức và số liệu ví dụ là giả định học tập; điều khoản hợp đồng và chính sách sản phẩm quyết định cách áp dụng thực tế.

## 1. Các mốc thời gian phải phân biệt

Trong một khoản vay, nhiều mốc ngày có thể cùng xuất hiện nhưng mang ý nghĩa khác nhau:

| Mốc | Ý nghĩa nghiệp vụ | Tác động đến lãi |
|---|---|---|
| Ngày ký hợp đồng | Ngày các bên ký văn bản vay. | Không tự động là ngày bắt đầu tính lãi nếu tiền chưa được giải ngân. |
| Ngày phê duyệt | Ngày cấp có thẩm quyền chấp thuận khoản vay. | Chưa tạo dư nợ gốc đã giải ngân. |
| Ngày giải ngân | Ngày ngân hàng thực hiện cung cấp tiền theo hợp đồng. | Là căn cứ xác định ngày bắt đầu tính lãi cùng với ngày giá trị và điều khoản. |
| Ngày giá trị (value date) | Ngày giao dịch được tính có hiệu lực về giá trị tiền tệ theo quy tắc áp dụng. | Thường là mốc làm thay đổi dư nợ chịu lãi. |
| Ngày hạch toán (posting date) | Ngày bút toán được ghi vào sổ. | Có thể khác ngày giá trị; không tự động thay thế ngày giá trị trong tính lãi. |
| Ngày khách hàng gửi lệnh trả | Ngày khách hàng tạo/gửi chỉ thị thanh toán. | Chưa chắc là ngày khoản trả gốc có hiệu lực. |
| Ngày ngân hàng nhận tiền | Ngày tiền được ngân hàng nhận/ghi có hoặc được xác nhận. | Có thể là căn cứ xác định ngày giá trị khoản trả, tùy kênh và hợp đồng. |
| Ngày phân bổ khoản trả | Ngày khoản tiền được phân bổ vào phí, lãi, gốc hoặc nghĩa vụ cụ thể. | Phần được phân bổ vào gốc mới làm giảm dư nợ gốc chịu lãi theo quy tắc. |
| Ngày đến hạn | Ngày khách hàng phải thanh toán theo lịch. | Xác định nghĩa vụ đến hạn; cách tính lãi đến ngày này phụ thuộc quy ước hợp đồng. |
| Ngày đáo hạn cuối cùng | Ngày toàn bộ nghĩa vụ gốc/lãi phải được thanh toán. | Xác định thời điểm chuyển sang trạng thái quá hạn hoặc áp dụng điều khoản thu hồi nếu không trả. |
| Ngày điều chỉnh lãi suất | Ngày mức lãi mới bắt đầu có hiệu lực. | Chia kỳ tính lãi thành các đoạn theo mức lãi trước và sau ngày này. |

Ví dụ, khoản vay được ký ngày 02/01 nhưng giải ngân ngày 05/01. Nếu hợp đồng quy định lãi tính từ ngày giá trị giải ngân 05/01, không tính lãi cho các ngày trước khi tiền được cung cấp chỉ vì hợp đồng đã ký.

## 2. Kỳ tính lãi và nguyên tắc chia đoạn

Kỳ tính lãi là khoảng thời gian dùng để tính lãi cho một khoản dư nợ theo mức lãi suất và quy ước ngày nhất định. Các ví dụ trong bài dùng khoảng ngày bao gồm ngày bắt đầu và không bao gồm ngày kết thúc: \([Từ\ ngày, Đến\ ngày)\). Hai kỳ liền nhau vì vậy không tính trùng một ngày.

Một đoạn tính lãi chỉ giữ nguyên khi các yếu tố sau không thay đổi:

- Dư nợ gốc chịu lãi.
- Lãi suất áp dụng.
- Cơ sở đếm ngày/mẫu số tính lãi.
- Loại lãi (trong hạn, quá hạn hoặc loại khác theo hợp đồng).
- Đồng tiền và quy tắc làm tròn.

Khi có sự kiện làm thay đổi một trong các yếu tố này, cần chốt đoạn trước và mở đoạn mới từ ngày hiệu lực của thay đổi. Các sự kiện thường gặp gồm giải ngân lần đầu/giải ngân thêm, thu gốc toàn bộ/một phần, điều chỉnh lãi suất, chuyển dư nợ sang quá hạn, cơ cấu/gia hạn, đảo giao dịch trả nợ hoặc điều chỉnh ngày giá trị.

Không cộng số ngày của hai đoạn có khoảng thời gian chồng lấn. Không để một ngày bị bỏ trống giữa hai đoạn nếu hợp đồng yêu cầu tính lãi liên tục.

## 3. Công thức tính lãi cơ bản

Với dư nợ và lãi suất không đổi trong một đoạn:

\[
\text{Lãi đoạn} =
\text{Dư nợ gốc chịu lãi}
\times \text{Lãi suất năm}
\times \frac{\text{Số ngày tính lãi}}{\text{Cơ sở ngày}}
\]

Trong đó:

- Dư nợ gốc chịu lãi là số gốc còn lại sau khi áp dụng các khoản giải ngân/trả gốc có hiệu lực.
- Lãi suất năm được đổi sang dạng thập phân khi tính, ví dụ 10% = 0,10.
- Số ngày tính lãi được xác định theo quy ước hợp đồng.
- Cơ sở ngày có thể là 365, 366, 360 hoặc quy tắc 30/360 tùy sản phẩm/hợp đồng.

Nếu dư nợ hoặc lãi suất thay đổi giữa kỳ:

\[
\text{Tổng lãi kỳ} = \sum_{i=1}^{n}\text{Lãi đoạn}_i
\]

Không lấy dư nợ cuối kỳ nhân với số ngày toàn kỳ nếu khoản vay có biến động trong kỳ. Cũng không lấy lãi suất hiện tại áp ngược cho những ngày trước ngày điều chỉnh nếu hợp đồng không quy định hồi tố.

## 4. Quy ước đếm ngày trong hợp đồng

Một mức lãi suất năm giống nhau có thể tạo số tiền lãi khác nhau nếu mẫu số hoặc quy tắc đếm ngày khác nhau.

| Quy ước | Cách hiểu khái quát | Điểm cần xác định trong hợp đồng |
|---|---|---|
| Actual/365 Fixed | Đếm số ngày lịch thực tế, chia cho 365 cố định. | Ngày đầu/cuối có được tính không; cách xử lý năm nhuận và ngày 29/02 theo đúng điều khoản sản phẩm. |
| Actual/Actual | Đếm ngày thực tế và dùng mẫu số theo số ngày của năm tương ứng (365 hoặc 366), tùy biến thể được quy định. | Dùng biến thể nào; kỳ bắc qua hai năm được chia như thế nào. |
| Actual/360 | Đếm ngày lịch thực tế nhưng chia cho 360. | Mẫu số 360 áp dụng cho toàn bộ kỳ hay có quy tắc riêng khác. |
| 30/360 | Quy đổi ngày trong tháng/năm theo quy ước 30 ngày/tháng, 360 ngày/năm. | Biến thể 30/360 cụ thể và cách xử lý ngày cuối tháng/ngày 31/ngày nhuận. |

Không được chỉ lưu nhãn “Actual/360” hoặc “30/360” mà thiếu quy tắc cụ thể khi có nhiều biến thể. Nếu hợp đồng ghi rõ cơ sở ngày, hệ thống và nhân viên nghiệp vụ phải dùng đúng cơ sở đó; không thay đổi mẫu số chỉ vì muốn số lãi khớp một bảng tính khác.

### Ví dụ so sánh mẫu số

Giả sử dư nợ 1.000.000.000 VND, lãi suất 10%/năm và kỳ tính có 30 ngày thực tế:

| Quy ước minh họa | Phép tính | Lãi |
|---|---|---:|
| Actual/365 | 1.000.000.000 × 10% × 30/365 | 8.219.178 VND |
| Actual/360 | 1.000.000.000 × 10% × 30/360 | 8.333.333 VND |

Chênh lệch là do mẫu số khác nhau, không phải do dư nợ hoặc lãi suất khác. Ví dụ không đại diện cho quy tắc bắt buộc của mọi ngân hàng.

## 5. Ngày bắt đầu tính lãi khi giải ngân

Ngân hàng cần xác định tiền đã được cung cấp cho khách hàng theo phương thức nào: ghi có vào tài khoản thanh toán, chuyển trực tiếp cho nhà cung cấp, giải ngân bằng tiền mặt hoặc thanh toán qua tài khoản thanh toán/clearing. Ngày bắt đầu tính lãi phải theo hợp đồng và sự kiện giải ngân thực tế.

Nếu ngân hàng chỉ phê duyệt hoặc giữ chỗ hạn mức nhưng chưa cung cấp tiền, không được ghi nhận lãi trên dư nợ gốc như thể khách hàng đã nhận khoản vay. Phí cam kết trên phần chưa sử dụng, nếu có, là khoản phí riêng và có cơ sở tính riêng.

### Ví dụ giải ngân nhiều đợt

Khoản vay 3.000.000.000 VND được giải ngân:

| Đợt | Số tiền | Ngày giá trị giả định |
|---|---:|---|
| DD-001 | 1.200.000.000 VND | 05/01/2027 |
| DD-002 | 1.000.000.000 VND | 05/02/2027 |
| DD-003 | 800.000.000 VND | 05/03/2027 |

Nếu dùng lãi suất 9%/năm và Actual/365, dư nợ chịu lãi thay đổi theo từng ngày giá trị:

| Khoảng ngày minh họa | Dư nợ chịu lãi |
|---|---:|
| 05/01 đến trước 05/02 | 1.200.000.000 VND |
| 05/02 đến trước 05/03 | 2.200.000.000 VND |
| Từ 05/03 sau khi giải ngân đợt 3 | 3.000.000.000 VND |

Không tính lãi trên 3 tỷ VND từ ngày 05/01 vì hai đợt sau chưa được giải ngân. Mỗi đợt phải có ngày giá trị, mã khoản rút và bút toán tương ứng.

## 6. Ngày trả gốc có hiệu lực giảm dư nợ

Ngày khách hàng gửi lệnh trả nợ không nhất thiết là ngày gốc giảm. Cần xác định ngày gửi, thời điểm trước/sau cut-off, thời điểm ghi nợ tài khoản nguồn, ngày ngân hàng nhận tiền, ngày ghi có vào tài khoản thu nợ, ngày phân bổ vào phí/lãi/gốc và ngày giá trị theo hợp đồng.

Chỉ phần tiền được phân bổ vào gốc mới làm giảm dư nợ gốc chịu lãi. Nếu khoản trả 100.000.000 VND được phân bổ 5.000.000 VND vào phí, 15.000.000 VND vào lãi và 80.000.000 VND vào gốc, dư nợ gốc chỉ giảm 80.000.000 VND.

### Ví dụ ngày gửi lệnh và ngày giá trị khác nhau

Khách hàng gửi lệnh trả gốc ngày 20/01/2027 lúc 18:30, sau giờ cut-off của kênh. Tiền được ghi nợ tài khoản khách hàng ngày 21/01 và được phân bổ vào gốc cùng ngày giá trị 21/01 theo điều khoản giả định. Khi đó, dư nợ chịu lãi giảm từ 21/01, không phải từ thời điểm khách hàng bấm gửi lệnh ngày 20/01.

Nếu hợp đồng và quy tắc thanh toán xác định ngày giá trị là 20/01 dù bút toán được ghi sổ ngày 21/01, phải tính lãi theo ngày giá trị 20/01 và lưu posting date 21/01 riêng. Không tự lùi ngày giá trị chỉ vì khách hàng cho rằng đã gửi lệnh trước cut-off; cần bằng chứng về thời điểm tiếp nhận và quy tắc áp dụng.

## 7. Ngày bắt đầu và kết thúc của một đoạn tính lãi

Để tránh tính trùng hoặc thiếu ngày, quy tắc ngày phải được mô tả rõ. Ví dụ minh họa dùng khoảng \([Start, End)\):

| Đoạn | Ngày bắt đầu | Ngày kết thúc không bao gồm | Số ngày |
|---|---|---|---:|
| A | 05/01/2027 | 20/01/2027 | 15 |
| B | 20/01/2027 | 01/02/2027 | 12 |
| C | 01/02/2027 | 05/02/2027 | 4 |
| **Tổng** | **05/01/2027** | **05/02/2027** | **31** |

Đoạn A tính từ ngày 05/01 đến hết ngày 19/01; đoạn B tính từ ngày 20/01 đến hết ngày 31/01; đoạn C tính từ ngày 01/02 đến hết ngày 04/02. Ngày 20/01 thuộc đoạn B, không thuộc cả hai đoạn. Khi hợp đồng quy định quy ước khác, phải áp dụng quy ước đó và bảo đảm các khoảng ngày liên tục, không chồng lấn.

## 8. Ví dụ tính lãi khi dư nợ và lãi suất thay đổi giữa kỳ

Giả định:

- Ngân hàng giải ngân 1.000.000.000 VND ngày giá trị 05/01/2027.
- Lãi suất ban đầu 10%/năm.
- Khách hàng trả một khoản được phân bổ toàn bộ 200.000.000 VND vào gốc, ngày giá trị 20/01/2027.
- Lãi suất mới 11%/năm có hiệu lực từ 01/02/2027.
- Quy ước Actual/365 Fixed, tính theo khoảng \([Start, End)\).
- Không có phí, thuế, khoản trả lãi hoặc biến động khác trong ví dụ.

Chia kỳ thành ba đoạn:

| Đoạn | Khoảng ngày | Dư nợ | Lãi suất | Số ngày |
|---|---|---:|---:|---:|
| A | 05/01–20/01 | 1.000.000.000 VND | 10%/năm | 15 |
| B | 20/01–01/02 | 800.000.000 VND | 10%/năm | 12 |
| C | 01/02–05/02 | 800.000.000 VND | 11%/năm | 4 |

Tính từng đoạn:

\[
I_A = 1.000.000.000 \times 10\% \times \frac{15}{365}
\approx 4.109.589\text{ VND}
\]

\[
I_B = 800.000.000 \times 10\% \times \frac{12}{365}
\approx 2.630.137\text{ VND}
\]

\[
I_C = 800.000.000 \times 11\% \times \frac{4}{365}
\approx 964.384\text{ VND}
\]

Tổng lãi minh họa:

\[
I = I_A + I_B + I_C \approx 7.704.110\text{ VND}
\]

Số liệu trên làm tròn đến VND ở cuối mỗi đoạn để minh họa. Hệ thống thực tế phải áp dụng quy tắc độ chính xác và làm tròn được phê duyệt; nếu hệ thống giữ độ chính xác cao trong suốt kỳ rồi mới làm tròn khi ghi nhận, kết quả có thể lệch vài VND so với phép cộng các đoạn đã làm tròn riêng.

## 9. Lãi suất cố định, thả nổi và ngày điều chỉnh

Với lãi suất cố định, một mức lãi suất được áp dụng trong thời gian đã thỏa thuận, trừ khi hợp đồng cho phép thay đổi theo sự kiện. Với lãi suất thả nổi, cần xác định chỉ số tham chiếu, nguồn công bố, thời điểm lấy dữ liệu, biên độ cộng/trừ, ngày quan sát, ngày hiệu lực, tần suất điều chỉnh, mức sàn/trần và cách xử lý khi chỉ số ngừng công bố.

Ngày quan sát chỉ số không nhất thiết là ngày mức lãi mới có hiệu lực. Nếu lãi suất mới hiệu lực từ 01/02, lãi đến hết 31/01 dùng mức cũ và từ 01/02 dùng mức mới theo quy ước ví dụ. Không tính lại toàn bộ kỳ từ ngày giải ngân theo mức mới trừ khi hợp đồng quy định rõ.

Nếu thông báo điều chỉnh được gửi sau ngày hiệu lực theo quy trình, phải xác định điều khoản có cho phép hiệu lực từ ngày đã quy định hay không và lưu căn cứ. Không tự áp dụng lãi suất mới hồi tố nếu không có cơ sở.

## 10. Ngày nghỉ, ngày làm việc và giờ cut-off

Ngày đến hạn có thể rơi vào ngày nghỉ, ngày lễ hoặc ngày hệ thống không xử lý thanh toán. Hợp đồng cần quy định ngày thanh toán được chuyển sang ngày làm việc trước hay sau, và việc điều chỉnh có làm thay đổi số ngày tính lãi không.

| Quy ước | Ý nghĩa khái quát |
|---|---|
| Following | Chuyển ngày đến hạn sang ngày làm việc tiếp theo. |
| Modified Following | Chuyển sang ngày làm việc tiếp theo, nhưng nếu sang tháng khác thì có thể chuyển về ngày làm việc trước đó theo điều khoản. |
| Preceding | Chuyển sang ngày làm việc trước đó. |

Không tự chọn quy ước dựa trên cách hệ thống lịch hiển thị. Hợp đồng cần chỉ rõ lịch ngày làm việc, múi giờ và cut-off áp dụng.

Giờ cut-off ảnh hưởng thời điểm ngân hàng coi lệnh thanh toán được nhận trong ngày. Ví dụ lệnh gửi sau cut-off có thể được xử lý vào ngày làm việc kế tiếp. Tuy nhiên, ngày giảm dư nợ phải dựa trên ngày giá trị theo hợp đồng và quy tắc thanh toán, không chỉ dựa trên thời điểm khách hàng nhấn nút.

Nếu ngày đến hạn được dời vì ngày nghỉ, có thể có hai cách xử lý lãi: lãi tiếp tục tính đến ngày thanh toán thực tế hoặc kỳ tính lãi kết thúc theo ngày đến hạn gốc. Cách nào áp dụng phải theo điều khoản cụ thể; không mặc định ngày nghỉ luôn được miễn lãi.

## 11. Ngày đáo hạn và chuyển sang quá hạn

Khi đến hạn mà khách hàng chưa trả đủ, ngân hàng phải xác định số gốc đến hạn chưa trả, lãi trong hạn còn phải trả, ngày bắt đầu quá hạn, lãi suất quá hạn hoặc cơ chế tính lãi trên gốc quá hạn, lãi chậm trả trên khoản lãi nếu có căn cứ, các khoản phí hợp lệ và khoản đã trả nhưng đang chờ phân bổ hoặc bị trả về.

Không chuyển toàn bộ dư nợ sang quá hạn nếu chỉ một phần gốc đến hạn chưa trả và hợp đồng/quy định yêu cầu phân biệt phần đến hạn với phần chưa đến hạn. Tương tự, không tiếp tục tính toàn bộ khoản gốc đã quá hạn theo lãi suất trong hạn nếu điều khoản yêu cầu áp dụng mức quá hạn cho phần gốc quá hạn.

Ví dụ dư nợ gốc 500.000.000 VND, đến hạn trả 100.000.000 VND nhưng khách hàng chỉ trả được 60.000.000 VND vào ngày có hiệu lực:

| Chỉ tiêu | Số tiền |
|---|---:|
| Gốc đến hạn | 100.000.000 VND |
| Gốc đã được phân bổ | 60.000.000 VND |
| Gốc còn thiếu đến hạn | 40.000.000 VND |
| Gốc chưa đến hạn | 400.000.000 VND |

Phần 40 triệu VND còn thiếu được xử lý theo quy tắc quá hạn; 400 triệu VND chưa đến hạn tiếp tục theo lịch trong hạn, trừ khi có điều khoản thu hồi trước hạn hoặc sự kiện vi phạm làm thay đổi toàn bộ nghĩa vụ.

## 12. Ân hạn gốc không đồng nghĩa miễn lãi

Ân hạn gốc là khoảng thời gian khách hàng chưa phải trả gốc theo lịch. Nếu hợp đồng không quy định miễn lãi hoặc ngân hàng không có chương trình hỗ trợ lãi hợp lệ, lãi vẫn phát sinh trên dư nợ thực tế trong thời gian ân hạn.

Phải phân biệt:

- Ân hạn gốc: chưa thu gốc, nhưng lãi vẫn có thể phải trả định kỳ hoặc được xử lý theo hợp đồng.
- Hoãn thu lãi: thời điểm thanh toán lãi được dời, nhưng lãi vẫn có thể dồn tích.
- Miễn lãi: ngân hàng không thu một phần/toàn bộ lãi theo quyết định hoặc chương trình hợp lệ.
- Vốn hóa lãi: lãi chưa trả được cộng vào gốc khi có căn cứ và thỏa thuận hợp lệ; sau đó có thể làm thay đổi dư nợ chịu lãi.

Không tự cộng lãi chưa thu vào dư nợ gốc chỉ vì khách hàng đang trong thời gian ân hạn. Nếu lãi được vốn hóa, phải có sự kiện, ngày giá trị, phê duyệt và bút toán riêng.

## 13. Trả nợ trước hạn và trả gốc một phần

Khi khách hàng trả gốc trước hạn, cần xác định có cần thông báo trước và được ngân hàng chấp thuận không, số tiền tối thiểu và ngày được phép trả trước, thứ tự phân bổ vào lãi/phí/gốc, ngày giá trị giảm gốc, phí trả nợ trước hạn, cách điều chỉnh lịch trả và tác động đến tài sản bảo đảm/hạn mức.

Ví dụ khách hàng chuyển 100.000.000 VND để trả trước hạn. Nếu theo thứ tự phân bổ, 4.000.000 VND dùng thanh toán lãi/phí đến ngày hiệu lực và 96.000.000 VND được phân bổ vào gốc, dư nợ gốc chỉ giảm 96.000.000 VND. Phí trả trước hạn (nếu có) phải tính riêng, không tự khấu trừ vào gốc nếu hợp đồng không quy định.

Nếu khách hàng gửi lệnh vào cuối ngày nhưng tiền chỉ được nhận và phân bổ vào ngày làm việc kế tiếp, lãi có thể tiếp tục phát sinh đến ngày giá trị mới. Nếu hợp đồng quy định ngày giá trị sớm hơn, phải có bằng chứng và áp dụng đúng điều khoản.

## 14. Cơ cấu/gia hạn khoản vay và hiệu lực lãi suất mới

Khi cơ cấu khoản vay, ngân hàng có thể thay đổi kỳ hạn, lịch trả, lãi suất, thời gian ân hạn hoặc cách phân bổ khoản nợ. Hồ sơ cần nêu dư nợ gốc/lãi/phí tại ngày cơ cấu, phần đến hạn/quá hạn/chưa đến hạn, ngày hiệu lực phương án, lịch cũ/mới, lãi suất trước/sau cơ cấu, việc vốn hóa lãi, khoản thanh toán pending và phê duyệt/thỏa thuận của các bên.

Không áp dụng lịch mới từ ngày phê duyệt nếu hợp đồng sửa đổi quy định ngày hiệu lực khác. Không xóa lãi đã dồn tích trước ngày cơ cấu nếu không có quyết định miễn/giảm hoặc điều chỉnh hợp lệ.

## 15. Lãi trong hạn, lãi quá hạn và lãi chậm trả

Các loại lãi có cơ sở tính khác nhau và phải được theo dõi riêng:

| Loại | Cơ sở thường gặp | Điểm cần xác định |
|---|---|---|
| Lãi trong hạn | Dư nợ gốc trong hạn. | Lãi suất, dư nợ, số ngày, cơ sở ngày và lịch trả. |
| Lãi trên gốc quá hạn | Phần gốc đến hạn chưa trả. | Ngày chuyển quá hạn, lãi suất quá hạn và cách tính theo quy định/hợp đồng. |
| Lãi chậm trả trên lãi | Khoản lãi đến hạn nhưng chưa thanh toán, nếu được phép áp dụng. | Cơ sở, mức lãi, thời gian và giới hạn theo quy định. |
| Lãi trên khoản cơ cấu | Dư nợ theo lịch và điều khoản sau cơ cấu. | Ngày hiệu lực, mức lãi mới và việc phân loại phần nợ. |

Không tính chồng hai loại lãi trên cùng một cơ sở và cùng một khoảng ngày nếu điều khoản/quy định không cho phép. Lãi trên lãi, lãi trên phí hoặc việc nhập lãi vào gốc phải có căn cứ cụ thể, không tự suy ra từ công thức tính lãi thông thường.

## 16. Ghi nhận lãi dồn tích, hạch toán và thu lãi

Lãi có thể được tính/dồn tích hàng ngày nhưng chỉ thu theo kỳ tháng, quý hoặc ngày đến hạn. Cần phân biệt lãi dồn tích, lãi phải thu, lãi đến hạn, lãi đã thu và lãi được miễn/giảm.

Bút toán khái quát khi ghi nhận lãi phải thu:

| Sự kiện | Nợ | Có |
|---|---|---|
| Dồn tích lãi | Lãi phải thu | Thu nhập lãi cho vay |

Khi khách hàng thanh toán lãi:

| Sự kiện | Nợ | Có |
|---|---|---|
| Thu lãi qua tài khoản thanh toán | Tiền gửi khách hàng/tiền nhận thanh toán | Lãi phải thu |

Nếu ngân hàng ghi nhận lãi trực tiếp khi thu theo mô hình kế toán áp dụng, tài khoản và thời điểm hạch toán sẽ khác. Sơ đồ trên chỉ minh họa nguyên tắc không ghi nhận/thu lãi hai lần. Lãi dồn tích không làm giảm dư nợ gốc; chỉ khoản thu gốc được phân bổ mới giảm gốc.

## 17. Làm tròn, độ chính xác và phân bổ theo ngày

Hệ thống phải quy định độ chính xác nội bộ khi tính lãi, làm tròn ở cấp ngày/đoạn/kỳ hay khi ghi sổ, quy tắc làm tròn cho từng đồng tiền, cách xử lý số lẻ khi cộng lãi của nhiều drawdown và cách phân bổ chênh lệch do làm tròn.

Nếu làm tròn từng ngày rồi cộng lại, kết quả có thể khác với tính đủ độ chính xác cho cả kỳ rồi làm tròn một lần. Cả hai chỉ được chấp nhận nếu đúng chính sách và nhất quán với sao kê/hợp đồng. Không sửa một vài đồng bằng bút toán không có mã lý do để ép tổng số khớp.

## 18. Tình huống tổng hợp: một khoản vay thay đổi dư nợ giữa kỳ

Ngân hàng A cho Công ty Minh Phát vay 1.000.000.000 VND. Hợp đồng giả định quy định Actual/365 Fixed, khoảng tính lãi bao gồm ngày đầu và không bao gồm ngày cuối, lãi suất 10%/năm đến hết 31/01/2027 và 11%/năm từ 01/02/2027. Khách hàng trả 200.000.000 VND gốc ngày giá trị 20/01/2027.

| Sự kiện | Ngày | Dư nợ sau sự kiện | Lãi suất |
|---|---|---:|---:|
| Giải ngân | 05/01/2027 | 1.000.000.000 VND | 10% |
| Trả gốc được phân bổ | 20/01/2027 | 800.000.000 VND | 10% |
| Điều chỉnh lãi suất | 01/02/2027 | 800.000.000 VND | 11% |
| Ngày chốt kỳ minh họa | 05/02/2027 | 800.000.000 VND | 11% |

Kỳ 05/01–05/02 được chia thành 3 đoạn: 15 ngày trên 1 tỷ VND ở mức 10%; 12 ngày trên 800 triệu VND ở mức 10%; 4 ngày trên 800 triệu VND ở mức 11%. Tổng lãi trước làm tròn theo đoạn là khoảng 7.704.110 VND. Không tính 31 ngày trên 1 tỷ VND hoặc 31 ngày theo mức 11%.

### Đề bài để người học tự xử lý

1. Nếu khách hàng gửi lệnh trả gốc 200.000.000 VND ngày 20/01 sau cut-off và ngày giá trị theo hợp đồng là 21/01, phải chia lại các đoạn tính lãi như thế nào?
2. Nếu 200.000.000 VND thanh toán gồm 5.000.000 VND phí, 15.000.000 VND lãi và phần còn lại trả gốc, dư nợ gốc giảm bao nhiêu?
3. Nếu ngày 01/02 là ngày lãi suất mới có hiệu lực, mức nào áp dụng cho ngày 31/01 và ngày 01/02 theo quy ước trong bài?
4. Nếu khoản trả gốc bị trả về ngày 22/01, phải khôi phục dư nợ chịu lãi từ ngày nào theo hợp đồng và bút toán điều chỉnh nào cần đối chiếu?
5. Nếu ngày đến hạn rơi vào ngày nghỉ và hợp đồng dùng Modified Following, cần xác định ngày thanh toán điều chỉnh và ảnh hưởng số ngày tính lãi ra sao?

## 19. Đối chiếu kết quả bài tập

Theo dữ kiện chính của tình huống:

- Đoạn A: 05/01 đến trước 20/01, 15 ngày, dư nợ 1 tỷ VND, lãi suất 10%.
- Đoạn B: 20/01 đến trước 01/02, 12 ngày, dư nợ 800 triệu VND, lãi suất 10%.
- Đoạn C: 01/02 đến trước 05/02, 4 ngày, dư nợ 800 triệu VND, lãi suất 11%.
- Tổng số ngày là 31 ngày; các đoạn nối tiếp, không trùng ngày và không bỏ trống ngày.
- Tổng lãi minh họa khoảng 7.704.110 VND trước khi áp dụng chính sách làm tròn cuối cùng.

Nếu ngày giá trị trả gốc là 21/01 thay vì 20/01, đoạn dư nợ 1 tỷ VND kéo dài thêm một ngày; đoạn 800 triệu VND bắt đầu từ 21/01. Nếu 200 triệu VND gồm phí và lãi như câu hỏi, phần giảm gốc là 180 triệu VND, không phải 200 triệu VND. Nếu lệnh trả bị trả về và bút toán gốc bị đảo hợp lệ, phải xác định ngày giá trị điều chỉnh theo hợp đồng, khôi phục dư nợ chịu lãi từ ngày có hiệu lực và tính lại lãi cho đoạn bị ảnh hưởng.

## 20. Đối soát cuối ngày và xử lý giao dịch chưa rõ kết quả

Đối soát lãi cần liên kết hợp đồng/khế ước và quy ước tính lãi; ngày giải ngân, ngày giá trị và số tiền từng đợt; dư nợ đầu/cuối ngày và mọi biến động; lệnh trả nợ, ngày nhận tiền, ngày giá trị và số tiền phân bổ vào gốc/lãi/phí; lãi suất theo từng khoảng ngày; số ngày, mẫu số, quy tắc ngày đầu/cuối; lãi dồn tích, lãi phải thu, lãi đến hạn và lãi đã thu; khoản miễn/giảm, điều chỉnh, đảo hoặc hoàn tiền.

Nếu lệnh trả nợ timeout:

1. Tra cứu mã lệnh gốc và tài khoản nguồn.
2. Kiểm tra tiền đã bị ghi nợ hay chưa.
3. Kiểm tra ngân hàng đã nhận tiền và đã phân bổ vào khoản vay chưa.
4. Kiểm tra ngày giá trị và posting date của khoản thu.
5. Nếu đã phân bổ gốc, cập nhật dư nợ và lãi theo ngày giá trị gốc; không thu lại lần hai.
6. Nếu chưa nhận tiền, giữ nguyên dư nợ chịu lãi cho đến khi có căn cứ khoản trả có hiệu lực.
7. Nếu tiền bị trả về/đảo, khôi phục dư nợ và tính lại lãi từ ngày hiệu lực của bút toán đảo theo hợp đồng.

Không coi timeout là thanh toán thành công hoặc thất bại. Không giảm dư nợ chỉ vì khách hàng đã gửi lệnh. Cũng không thu lại tiền nếu giao dịch gốc đã thành công nhưng thông báo bị mất.

## 21. Tải cao, độ trễ và tính đúng của lãi

Trong các kỳ thu nợ hàng loạt hoặc ngày điều chỉnh lãi suất, số lượng khoản vay và sự kiện biến động có thể tăng mạnh. Ngân hàng cần xác định mục tiêu độ trễ p95/p99 riêng cho tính lãi ngày, chốt kỳ, điều chỉnh lãi suất, phân bổ trả nợ, lập sao kê và đối soát.

Các yêu cầu nghiệp vụ cần bảo đảm:

- Mỗi khoản vay có đúng quy ước tính lãi và phiên bản điều khoản đang hiệu lực.
- Mỗi thay đổi dư nợ/lãi suất có ngày giá trị, không chỉ có posting date.
- Một ngày chỉ thuộc một đoạn tính lãi cho cùng dư nợ/lãi suất; không tính trùng hoặc bỏ ngày.
- Lãi được tính trên dư nợ chịu lãi thực tế; phần hạn mức chưa giải ngân không bị tính như dư nợ.
- Khoản trả pending chưa làm giảm gốc trước ngày giá trị có hiệu lực.
- Một khoản trả bị gửi lại không giảm gốc hoặc lãi hai lần; hai khoản trả độc lập được ghi nhận riêng.
- Đợt giải ngân độc lập bắt đầu tính lãi từ ngày giá trị riêng.
- Thay đổi lãi suất chỉ áp dụng từ ngày hiệu lực theo hợp đồng.
- Quy tắc ngày nghỉ, cut-off và múi giờ nhất quán trên các kênh.
- Kết quả làm tròn nhất quán giữa tính dồn tích, sao kê, thu lãi và sổ kế toán.
- Giao dịch timeout được giữ trạng thái chưa rõ và đối soát theo mã gốc trước khi gửi lại.

## 22. Ngoại lệ nghiệp vụ

| Tình huống | Cách xử lý |
|---|---|
| Ngày ký hợp đồng trước ngày giải ngân | Bắt đầu tính lãi theo ngày giá trị giải ngân, không mặc định từ ngày ký. |
| Ngày posting khác ngày value | Dùng ngày giá trị theo điều khoản cho tính lãi; giữ posting date để kiểm toán. |
| Lệnh trả sau cut-off | Xác định ngày nhận/giá trị theo hợp đồng; không mặc định giảm gốc tại thời điểm gửi. |
| Tiền trả được phân bổ một phần vào phí/lãi | Chỉ phần phân bổ vào gốc làm giảm dư nợ gốc chịu lãi. |
| Lãi suất thay đổi giữa kỳ | Chia kỳ tại ngày hiệu lực; áp dụng mức cũ/mới đúng khoảng ngày. |
| Kỳ tính đi qua năm nhuận | Áp dụng Actual/365, Actual/Actual hoặc cơ sở khác đúng hợp đồng; không tự đổi mẫu số. |
| Ngày đến hạn là ngày nghỉ | Áp dụng quy ước ngày làm việc và cách tính lãi đã thỏa thuận. |
| Khoản trả bị trả về | Đảo/điều chỉnh đúng khoản đã ghi nhận; khôi phục dư nợ và tính lãi theo ngày hiệu lực. |
| Khoản vay đang ân hạn gốc | Tiếp tục tính lãi nếu hợp đồng không miễn; không tự vốn hóa lãi. |
| Cơ cấu khoản vay | Áp dụng lịch và lãi suất mới từ ngày hiệu lực; giữ lãi đã phát sinh trước đó trừ khi được điều chỉnh. |
| Một phần gốc đến hạn không được trả | Tách phần quá hạn và phần chưa đến hạn theo hợp đồng/quy định. |
| Sai số do làm tròn | Đối chiếu độ chính xác và quy tắc làm tròn; điều chỉnh có mã lý do và dấu vết. |
| Lệnh thu lãi gửi lại | Tra cứu mã gốc; không thu hoặc ghi giảm lãi hai lần. |
| Hai khoản trả độc lập cùng ngày | Phân bổ riêng vào nghĩa vụ tương ứng, tính lại dư nợ theo ngày giá trị của từng khoản. |

## 23. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Hợp đồng ký ngày 02/01, giải ngân có ngày giá trị 05/01 | Không tính lãi trước ngày bắt đầu theo hợp đồng; bắt đầu theo ngày giá trị 05/01. |
| Khoản vay 1 tỷ VND, lãi 10%, Actual/365, 15 ngày | Lãi minh họa khoảng 4.109.589 VND trước quy tắc làm tròn cuối kỳ. |
| Cùng dư nợ/lãi suất 10%, 30 ngày nhưng Actual/360 và Actual/365 | Kết quả lần lượt khoảng 8.333.333 và 8.219.178 VND; mẫu số phải đúng hợp đồng. |
| Dư nợ 1 tỷ giảm 200 triệu theo ngày giá trị 20/01 | Tính 1 tỷ đến trước ngày 20/01 và 800 triệu từ ngày 20/01 theo quy ước minh họa. |
| Ngày posting là 21/01 nhưng value date hợp lệ là 20/01 | Tính lãi theo ngày giá trị; lưu posting date riêng. |
| Lãi suất mới 11% có hiệu lực từ 01/02 | Áp dụng mức cũ đến hết 31/01 và mức mới từ 01/02 theo quy ước ví dụ. |
| Khoản trả 200 triệu gồm 5 triệu phí, 15 triệu lãi, 180 triệu gốc | Dư nợ gốc giảm 180 triệu, không giảm 200 triệu. |
| Khoản trả được gửi sau cut-off và có ngày giá trị hôm sau | Dư nợ chịu lãi giảm từ ngày giá trị hôm sau theo điều khoản. |
| Một đợt giải ngân sau đợt đầu | Chỉ phần đã giải ngân chịu lãi từ ngày giá trị của từng đợt. |
| Ngày đến hạn rơi vào ngày nghỉ | Ngày điều chỉnh và số ngày lãi tuân theo quy ước hợp đồng, không tự chọn. |
| Khoản trả bị trả về sau timeout | Tra cứu mã gốc, đảo khoản phân bổ nếu đã ghi nhận và tính lại lãi đúng ngày hiệu lực; không thu trùng. |
| Ân hạn gốc nhưng không miễn lãi | Gốc chưa đến hạn theo lịch; lãi vẫn dồn tích trên dư nợ thực tế. |
| Một phần gốc đến hạn không trả | Chỉ phần gốc thiếu được phân loại quá hạn theo quy định; phần chưa đến hạn vẫn theo lịch nếu không có điều khoản khác. |
| Đối soát cuối ngày | Dư nợ, ngày giá trị, lãi suất, số ngày, lãi dồn tích, khoản thu và sao kê khớp hoặc có chênh lệch được truy nguyên. |

Khoảng thời gian tính lãi được xác định đúng khi mỗi khoản dư nợ có ngày bắt đầu và kết thúc rõ, ngày giá trị phản ánh đúng thời điểm nghĩa vụ tiền có hiệu lực, số ngày và mẫu số tuân thủ hợp đồng, các thay đổi dư nợ/lãi suất chia kỳ chính xác, và khoản trả chỉ làm giảm gốc sau khi được xác nhận/phân bổ. Lãi dồn tích, lãi phải thu, lãi đến hạn và lãi đã thu phải được phân biệt. Retry cùng lệnh không tạo khoản thu hoặc điều chỉnh lãi lần hai; hai khoản thanh toán độc lập phải được phân bổ và tính lãi riêng.
