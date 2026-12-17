# Số dư theo ngày giá trị và cơ sở tính lãi

Trong ngân hàng, số dư dùng để tính lãi không phải lúc nào cũng bằng số dư khách hàng nhìn thấy tại thời điểm tra cứu. Lãi tiền gửi và lãi khoản vay phụ thuộc vào số tiền đủ điều kiện tính lãi trong từng ngày, ngày giá trị của từng bút toán, lãi suất có hiệu lực và quy ước đếm ngày trong hợp đồng. Vì vậy, khi kiểm tra một khoản lãi, cần lần từ bút toán gốc đến ngày giá trị, số dư tính lãi từng ngày và quy tắc sản phẩm đã thỏa thuận.

Ngày hạch toán cho biết bút toán được ghi nhận vào sổ tại thời điểm nào; ngày giá trị cho biết bút toán có hiệu lực về mặt tính lãi hoặc nghĩa vụ tài chính từ ngày nào theo quy tắc sản phẩm. Hai ngày có thể khác nhau. Một khoản ghi có được hạch toán hôm nay nhưng có ngày giá trị từ hôm trước có thể làm tăng số dư tính lãi của những ngày trước đó; một khoản ghi nợ có ngày giá trị lùi có thể làm giảm số dư tính lãi hồi tố. Việc thay đổi ngày giá trị phải có căn cứ và dấu vết phê duyệt.

## 1. Phân biệt các loại số dư và ngày nghiệp vụ

### 1.1. Các loại số dư

| Khái niệm | Ý nghĩa nghiệp vụ | Dùng trong trường hợp nào |
|---|---|---|
| Số dư sổ cái (ledger/book balance) | Số tiền được hình thành từ các bút toán đã ghi sổ trên tài khoản. | Đối chiếu kế toán, sao kê và xác định số dư theo sổ tại một thời điểm. |
| Số dư khả dụng (available balance) | Số tiền khách hàng có thể sử dụng sau khi tính khoản giữ chỗ, phong tỏa, hạn mức và quy tắc sản phẩm. | Kiểm tra khả năng rút/chuyển/chi tiêu. |
| Số dư cuối ngày | Số dư được xác định tại thời điểm chốt ngày nghiệp vụ theo quy tắc ngân hàng. | Cơ sở tính lãi nếu sản phẩm quy định dùng số dư cuối ngày. |
| Số dư tính lãi (interest-bearing balance) | Phần số dư đủ điều kiện được áp dụng lãi suất trong ngày hoặc kỳ. | Tính lãi tiền gửi, dư nợ hoặc lãi thấu chi. |
| Dư nợ gốc | Phần nghĩa vụ gốc còn phải trả theo hợp đồng tín dụng. | Tính lãi vay và theo dõi nghĩa vụ gốc. |
| Số dư bình quân | Trung bình số dư theo các ngày hoặc kỳ đo được quy định. | Tính lãi hoặc xét điều kiện duy trì/ưu đãi khi sản phẩm dùng số dư bình quân. |

Không mặc định số dư khả dụng là cơ sở tính lãi. Ví dụ, khoản tiền bị giữ chỗ cho giao dịch thẻ có thể làm giảm số dư khả dụng nhưng chưa làm giảm số dư sổ cái. Hợp đồng tiền gửi có thể tiếp tục tính lãi trên số dư sổ cái hoặc số dư đủ điều kiện cho đến khi bút toán rút tiền có hiệu lực theo ngày giá trị. Ngược lại, một khoản phong tỏa theo quyết định có thể có quy tắc riêng về quyền sử dụng và lãi; cần theo đúng sản phẩm và căn cứ phong tỏa.

### 1.2. Các mốc thời gian cần phân biệt

| Mốc thời gian | Ý nghĩa | Ví dụ |
|---|---|---|
| Ngày khách hàng lập lệnh | Ngày khách hàng tạo hoặc xác nhận yêu cầu. | Khách hàng lập lệnh chuyển tiền vào buổi tối. |
| Ngày tiếp nhận | Ngày/ngày giờ ngân hàng nhận lệnh hợp lệ vào kênh xử lý. | Lệnh được nhận sau giờ chốt của kênh. |
| Ngày hạch toán (posting/booking date) | Ngày bút toán được ghi vào sổ kế toán của ngân hàng. | Bút toán được ghi sổ vào ngày làm việc kế tiếp. |
| Ngày giá trị (value date) | Ngày bút toán có hiệu lực đối với việc tính lãi hoặc nghĩa vụ theo hợp đồng. | Bút toán ghi sổ ngày 17 nhưng có ngày giá trị ngày 15. |
| Ngày giao dịch/settlement date | Ngày giao dịch được thực hiện hoặc thanh toán theo luồng thanh toán liên quan; cách dùng thuật ngữ phụ thuộc nghiệp vụ. | Giao dịch liên ngân hàng được quyết toán theo lịch hệ thống thanh toán. |
| Ngày bắt đầu/kết thúc kỳ tính lãi | Ranh giới kỳ dùng để xác định số ngày tính lãi. | Kỳ tính lãi từ ngày 01 đến ngày 30 theo quy tắc loại trừ ngày kết thúc. |

Ngày lập lệnh không tự động là ngày giá trị. Ngày hạch toán cũng không tự động là ngày bắt đầu tính lãi. Ngân hàng phải xác định ngày giá trị theo loại giao dịch, giờ nhận lệnh, lịch làm việc, ngày nghỉ, hệ thống thanh toán và điều khoản sản phẩm.

## 2. Ngày giá trị và tác động đến số dư tính lãi

Ngày giá trị quyết định bút toán làm thay đổi số dư tính lãi từ ngày nào. Cần xét riêng chiều ghi có/ghi nợ và loại tài khoản.

| Loại tài khoản/giao dịch | Tác động của ngày giá trị | Hệ quả tính lãi thường gặp |
|---|---|---|
| Tiền gửi – ghi có | Tăng số dư đủ điều kiện tính lãi từ ngày giá trị theo hợp đồng. | Có thể làm tăng lãi khách hàng được hưởng từ ngày đó. |
| Tiền gửi – ghi nợ | Giảm số dư đủ điều kiện tính lãi từ ngày giá trị theo hợp đồng. | Có thể làm giảm lãi từ ngày đó; cần xử lý đúng nếu ngày giá trị được điều chỉnh lùi. |
| Khoản vay – giải ngân | Tăng dư nợ gốc tính lãi từ ngày giá trị giải ngân theo hợp đồng. | Lãi vay bắt đầu tính từ ngày hiệu lực nghĩa vụ, không nhất thiết là ngày nhân viên nhập lệnh. |
| Khoản vay – thu nợ gốc | Giảm dư nợ gốc từ ngày giá trị thu nợ theo quy tắc phân bổ. | Lãi trên phần gốc đã trả được dừng hoặc điều chỉnh từ ngày có hiệu lực. |
| Thấu chi | Số dư nợ thấu chi được xác định theo các bút toán và ngày giá trị. | Lãi tính trên phần sử dụng thực tế theo quy tắc sản phẩm, không phải toàn bộ hạn mức được cấp. |
| Phí | Phí được ghi nhận theo sự kiện và ngày hiệu lực quy định. | Không mặc định mọi khoản phí đều làm thay đổi số dư tính lãi; cần xem hợp đồng có tính lãi trên khoản phí chưa trả hay không. |

Ví dụ, khách hàng gửi thêm 20.000.000 đồng vào tài khoản tiền gửi. Bút toán được ghi sổ ngày 17 nhưng ngày giá trị hợp lệ là ngày 15. Nếu hợp đồng tính lãi theo số dư cuối ngày và ngày 15 được tính vào kỳ, số dư tính lãi tăng thêm từ ngày 15. Ngân hàng không được chỉ bắt đầu tính lãi từ ngày 17 vì đó là ngày ghi sổ, đồng thời không được tự lùi ngày giá trị nếu không có căn cứ.

Với khoản vay, nếu khách hàng trả 10.000.000 đồng tiền gốc và khoản thu có ngày giá trị ngày 15 nhưng được hạch toán ngày 16, dư nợ tính lãi cần giảm từ ngày 15 nếu hợp đồng và quy tắc thanh toán xác nhận ngày đó là ngày có hiệu lực. Việc phân bổ tiền thu vào gốc, lãi, phí và khoản quá hạn phải theo thứ tự đã thỏa thuận; không được giảm dư nợ gốc bằng toàn bộ số tiền thu nếu một phần phải dùng để thanh toán lãi hoặc phí trước.

## 3. Xác định cơ sở số dư tính lãi

Sản phẩm quy định số dư nào được dùng làm cơ sở tính lãi. Các cơ sở thường gặp gồm:

| Cơ sở | Cách xác định | Sản phẩm/tình huống thường gặp |
|---|---|---|
| Số dư cuối ngày | Lấy số dư đủ điều kiện tại thời điểm chốt ngày cho từng ngày tính lãi. | Tài khoản thanh toán có trả lãi, tiền gửi không kỳ hạn, dư nợ vay. |
| Số dư thực tế theo ngày | Theo dõi số dư có hiệu lực trong từng khoảng thời gian trong ngày; có thể cần chia ngày nếu sản phẩm quy định. | Một số sản phẩm tính lãi theo thời điểm hoặc giao dịch nội ngày. |
| Số dư bình quân ngày | Tổng số dư được tính cho từng ngày chia cho số ngày trong kỳ. | Tính lãi hoặc đánh giá điều kiện duy trì gói tài khoản. |
| Số dư tối thiểu trong kỳ | Lấy số dư thấp nhất theo ngày hoặc theo kỳ đo đã quy định. | Điều kiện ưu đãi hoặc sản phẩm có cơ sở tính theo số dư tối thiểu. |
| Dư nợ gốc thực tế | Lấy dư nợ gốc còn lại sau các lần giải ngân và thu nợ có hiệu lực. | Khoản vay trả lãi định kỳ trên dư nợ giảm dần. |
| Số tiền cố định theo hợp đồng | Dùng số tiền gốc đã thỏa thuận trong kỳ, trừ khi có sự kiện làm thay đổi hợp đồng. | Tiền gửi có kỳ hạn hoặc khoản vay trả góp theo dư nợ ban đầu nếu điều khoản quy định. |

Không suy ra cơ sở tính lãi từ tên tài khoản. Hai sản phẩm cùng là “tài khoản thanh toán” có thể khác nhau: một sản phẩm trả lãi trên số dư cuối ngày, sản phẩm khác không trả lãi hoặc chỉ trả lãi khi đạt điều kiện số dư. Hợp đồng và phiên bản điều kiện đã chấp thuận là căn cứ quyết định.

### 3.1. Số dư cuối ngày

Với cơ sở số dư cuối ngày, ngân hàng xác định số dư đủ điều kiện tại thời điểm chốt ngày sau khi áp dụng các bút toán có ngày giá trị trong ngày đó. Mỗi ngày có thể có một số dư tính lãi khác nhau. Nếu có bút toán giá trị lùi, các ngày bị ảnh hưởng phải được tính lại theo quy tắc điều chỉnh.

Ví dụ, tài khoản có số dư tính lãi đầu ngày là 50.000.000 đồng. Ngày giá trị 10, khách hàng nộp 10.000.000 đồng; ngày giá trị 12, khách hàng rút 15.000.000 đồng. Nếu các giao dịch có hiệu lực từ ngày giá trị và không có khoản khác, số dư cuối ngày để tính lãi là:

| Khoảng ngày | Số dư tính lãi cuối ngày |
|---|---:|
| Trước ngày 10 | 50.000.000 VND |
| Ngày 10 đến ngày 11 | 60.000.000 VND |
| Từ ngày 12 trở đi | 45.000.000 VND |

Số dư bình quân của kỳ không thể tính chính xác chỉ từ số dư đầu và cuối kỳ; phải biết số ngày mỗi mức số dư có hiệu lực.

### 3.2. Số dư bình quân ngày

Nếu sản phẩm dùng số dư bình quân ngày, công thức khái quát là:

\[
\text{Số dư bình quân} = \frac{\sum_{d=1}^{N} B_d}{N}
\]

Trong đó (B_d) là số dư đủ điều kiện của ngày (d), còn (N) là số ngày của kỳ tính. Nếu số dư thay đổi trong kỳ, phải tính số dư từng ngày theo ngày giá trị. Không lấy trung bình cộng của số dư đầu kỳ và cuối kỳ trừ khi hợp đồng quy định phương pháp đó.

Ví dụ, một kỳ có 30 ngày: 10 ngày đầu số dư tính lãi là 50.000.000 đồng, 10 ngày tiếp theo là 60.000.000 đồng, 10 ngày cuối là 45.000.000 đồng. Số dư bình quân là:

\[
\frac{10\times50.000.000 + 10\times60.000.000 + 10\times45.000.000}{30}
= 51.666.666{,}67\text{ VND}
\]

Nếu dùng số dư bình quân để xét miễn phí hoặc phân hạng khách hàng, cần quy định ngày nào được tính, cách xử lý ngày không hoạt động, tài khoản ngoại tệ và các khoản phong tỏa.

## 4. Quy ước đếm ngày và công thức tính lãi

Lãi đơn theo dư nợ/số dư đủ điều kiện thường được biểu diễn khái quát như sau:

\[
\text{Lãi} = \text{Số dư tính lãi} \times \text{Lãi suất năm} \times \frac{\text{Số ngày tính lãi}}{\text{Mẫu số ngày trong năm}}
\]

Nếu số dư hoặc lãi suất thay đổi trong kỳ, phải chia kỳ thành các đoạn có cùng số dư và lãi suất, sau đó cộng lãi của từng đoạn. Với cơ sở số dư cuối ngày, công thức tổng quát là:

\[
\text{Lãi kỳ} = \sum_{d=1}^{N} B_d \times r_d \times \frac{1}{D_d}
\]

Trong đó (B_d) là số dư tính lãi của ngày (d), (r_d) là lãi suất năm có hiệu lực ngày đó và (D_d) là mẫu số ngày theo quy ước sản phẩm. Nếu sản phẩm dùng một mẫu số cố định cho toàn kỳ, áp dụng đúng mẫu số đó thay vì tự đổi theo lịch.

### 4.1. Các quy ước ngày thường gặp

| Quy ước | Cách hiểu khái quát | Điểm cần xác nhận trong hợp đồng |
|---|---|---|
| Actual/365 Fixed | Số ngày thực tế chia 365, kể cả năm nhuận nếu điều khoản cố định mẫu số 365. | Có dùng mẫu số 365 trong năm nhuận không; ngày đầu/cuối kỳ được tính thế nào. |
| Actual/360 | Số ngày thực tế chia 360. | Phạm vi sản phẩm và cách công bố lãi suất; số ngày thực tế của kỳ. |
| Actual/Actual | Số ngày thực tế chia theo số ngày của năm tương ứng (365 hoặc 366), theo định nghĩa của quy ước được chọn. | Quy tắc áp dụng khi kỳ đi qua hai năm hoặc năm nhuận. |
| 30/360 | Quy đổi ngày theo tháng 30 ngày và năm 360 ngày, theo biến thể được quy định. | Biến thể 30/360 nào được dùng và cách xử lý ngày cuối tháng/tháng Hai. |

Tên quy ước có thể có các biến thể thị trường. Không tự thay thế Actual/365 bằng Actual/360 hoặc tự giả định 30/360 theo một biến thể cụ thể. Điều khoản sản phẩm phải ghi rõ quy ước và cách xử lý ngày đầu, ngày cuối, ngày nghỉ và năm nhuận.

### 4.2. Ví dụ tính lãi

Giả sử số dư tính lãi ổn định 36.500.000 đồng, lãi suất năm 10% và quy ước Actual/365. Trong 10 ngày được tính lãi:

\[
36.500.000 \times 10\% \times \frac{10}{365} = 100.000\text{ VND}
\]

Nếu ngày giá trị làm cho khoản tiền chỉ đủ điều kiện tính lãi 8 ngày thay vì 10 ngày, tiền lãi là 80.000 đồng. Chênh lệch 20.000 đồng phát sinh từ hai ngày tính lãi. Ví dụ này giả định số dư và lãi suất không đổi, lãi đơn, không xét thuế, phí hoặc quy tắc làm tròn.

## 5. Lãi suất, bậc số dư và thay đổi trong kỳ

Lãi suất có thể cố định cho toàn bộ kỳ, thay đổi theo từng giai đoạn hoặc phân bậc theo số dư. Khi lãi suất thay đổi, ngân hàng phải xác định ngày hiệu lực và chia kỳ tính lãi tại ranh giới đó.

### 5.1. Lãi suất cố định và thả nổi

- **Lãi suất cố định:** dùng một mức lãi suất trong kỳ theo hợp đồng. Nếu có sửa đổi được chấp thuận, áp dụng mức mới từ ngày hiệu lực đã thỏa thuận.
- **Lãi suất thả nổi:** mức lãi suất được xác định lại theo chỉ số tham chiếu, biên độ, kỳ điều chỉnh và giới hạn (nếu có). Cần lưu giá trị tham chiếu, ngày xác định, ngày hiệu lực và thông báo áp dụng.
- **Lãi suất ưu đãi:** chỉ áp dụng cho khoảng thời gian và điều kiện cụ thể; sau thời gian ưu đãi phải chuyển sang mức đã thỏa thuận.

Không tính lại toàn bộ kỳ theo lãi suất mới nếu hợp đồng chỉ cho phép thay đổi từ một ngày hiệu lực về sau. Với điều chỉnh hồi tố do sửa sai, phải có căn cứ, người phê duyệt và cách xử lý phần lãi đã thu/trả.

### 5.2. Lãi suất theo bậc số dư

Sản phẩm có thể áp dụng các mức lãi suất khác nhau theo ngưỡng số dư. Cần xác định lãi suất áp dụng cho toàn bộ số dư khi chạm ngưỡng hay chỉ phần số dư nằm trong từng bậc.

Ví dụ minh họa cho phương pháp lũy tiến từng phần:

| Phần số dư | Lãi suất năm |
|---|---:|
| Đến 50.000.000 VND | 2% |
| Trên 50.000.000 đến 100.000.000 VND | 3% |
| Trên 100.000.000 VND | 4% |

Nếu số dư tính lãi là 120.000.000 đồng, lãi suất theo bậc áp dụng cho 50 triệu đầu, 50 triệu tiếp theo và 20 triệu vượt ngưỡng. Nếu sản phẩm quy định mức lãi suất của bậc đạt được áp dụng cho toàn bộ số dư, kết quả sẽ khác. Mô tả sản phẩm và hợp đồng phải nói rõ cách áp dụng, tránh chỉ liệt kê các ngưỡng.

## 6. Cơ sở tính lãi theo loại sản phẩm

### 6.1. Tài khoản thanh toán và tiền gửi không kỳ hạn

Sản phẩm có thể tính lãi trên số dư cuối ngày, số dư bình quân ngày hoặc không trả lãi. Nếu trả lãi theo số dư cuối ngày, từng khoản ghi có/ghi nợ có ngày giá trị khác nhau sẽ làm thay đổi số dư tính lãi từ ngày tương ứng. Lãi thường được tích lũy theo ngày và trả vào một kỳ xác định, nhưng thời điểm trả lãi không nhất thiết là thời điểm lãi bắt đầu phát sinh.

Ngân hàng cần làm rõ số dư tối thiểu để được hưởng lãi, ngưỡng số dư theo bậc, số dư bị phong tỏa có được tính lãi hay không, cách xử lý tài khoản âm và ngày chốt kỳ. Không mặc định khoản giữ chỗ giao dịch thẻ làm giảm cơ sở tính lãi nếu bút toán chưa ghi sổ và điều khoản không quy định khác.

### 6.2. Tiền gửi có kỳ hạn

Tiền gửi có kỳ hạn thường dựa trên số tiền gốc, kỳ hạn, lãi suất và quy tắc ngày được xác định khi mở tiền gửi. Cần phân biệt ngày nhận tiền, ngày bắt đầu tính lãi, ngày đáo hạn và ngày trả lãi. Nếu tái tục, xác định ngày kết thúc hợp đồng cũ, ngày bắt đầu kỳ mới, số tiền gốc tái tục và lãi nhập gốc hay trả riêng.

Khi rút trước hạn một phần hoặc toàn bộ, ngân hàng phải áp dụng đúng điều khoản về số tiền được rút, mức lãi suất rút trước hạn, cách tính lãi cho phần còn lại và phí nếu có. Không dùng ngày khách hàng gửi yêu cầu làm ngày giảm gốc nếu giao dịch rút tiền chỉ có hiệu lực vào ngày giá trị khác.

### 6.3. Khoản vay trả lãi trên dư nợ giảm dần

Với khoản vay tính lãi trên dư nợ gốc thực tế, cơ sở tính lãi mỗi ngày là dư nợ còn lại sau các lần giải ngân và thu nợ có hiệu lực. Khi giải ngân, dư nợ tăng từ ngày giá trị; khi thu nợ, tiền được phân bổ theo thứ tự trong hợp đồng. Chỉ phần tiền được phân bổ vào gốc mới làm giảm dư nợ gốc tính lãi.

Ví dụ, dư nợ gốc là 100.000.000 đồng. Khách hàng thanh toán 12.000.000 đồng, trong đó 2.000.000 đồng là lãi và 10.000.000 đồng được phân bổ vào gốc. Dư nợ gốc còn 90.000.000 đồng từ ngày giá trị thu nợ theo hợp đồng. Không giảm dư nợ gốc xuống 88.000.000 đồng vì đã tính cả phần lãi vào tiền gốc.

### 6.4. Khoản vay theo dư nợ ban đầu và thấu chi

Một số sản phẩm quy định lãi trên dư nợ ban đầu hoặc số tiền gốc cố định theo lịch, dù khách hàng trả góp dần. Khi đó, công thức không giống khoản vay dư nợ giảm dần. Phải theo đúng bảng trả nợ và phương pháp đã công bố; không suy luận từ số dư khoản vay đang hiển thị.

Đối với thấu chi, lãi thường tính trên số tiền thực tế sử dụng vượt số dư tiền gửi theo từng ngày, không phải toàn bộ hạn mức thấu chi được cấp. Nếu tài khoản vừa có tiền gửi vừa sử dụng thấu chi trong các khoảng thời gian khác nhau, cần xác định số dư nợ ròng và cách tính lãi theo điều khoản. Phần hạn mức chưa sử dụng không phải dư nợ tính lãi.

## 7. Ngày nghỉ, giờ chốt và giao dịch qua ngày

Ngày giá trị có thể chịu ảnh hưởng bởi giờ chốt nhận lệnh, lịch làm việc, ngày nghỉ và lịch thanh toán của hệ thống liên quan. Quy tắc cần phân biệt ngày khách hàng lập lệnh, ngày ngân hàng tiếp nhận hợp lệ, ngày thanh toán và ngày giá trị.

| Tình huống | Vấn đề nghiệp vụ | Điều cần quy định |
|---|---|---|
| Lệnh nhận trước giờ chốt | Có thể được xử lý trong ngày. | Giờ chốt theo kênh, loại giao dịch và ngày làm việc. |
| Lệnh nhận sau giờ chốt | Có thể chuyển sang ngày làm việc tiếp theo. | Ngày tiếp nhận, ngày hạch toán và ngày giá trị tương ứng. |
| Lệnh vào ngày nghỉ/cuối tuần | Có thể được nhận nhưng thanh toán vào ngày làm việc kế tiếp. | Quy tắc ngày giá trị, ngày giao dịch và thông báo trạng thái. |
| Giao dịch liên ngân hàng | Phụ thuộc thời điểm quyết toán và xác nhận của hệ thống/đối tác. | Ngày giá trị theo quy tắc thanh toán; cách xử lý nếu đối tác xác nhận muộn. |
| Giao dịch ngoại tệ | Có thể phụ thuộc lịch làm việc của đồng tiền và thị trường liên quan. | Lịch ngày làm việc của từng đồng tiền, ngày giá trị và quy tắc ngày nghỉ. |
| Bút toán điều chỉnh lùi ngày | Làm thay đổi số dư tính lãi của các ngày đã qua. | Căn cứ sửa, thẩm quyền, kỳ tính lại và cách điều chỉnh lãi đã trả/đã thu. |

Ví dụ, khách hàng lập lệnh chuyển tiền vào tối thứ Sáu sau giờ chốt. Ngân hàng tiếp nhận lệnh ngay nhưng chỉ thanh toán vào ngày làm việc tiếp theo. Ngày giá trị không thể được suy ra chỉ từ dấu thời gian khách hàng bấm xác nhận; phải theo quy tắc sản phẩm và thanh toán đã công bố.

Khi hệ thống sử dụng múi giờ hoặc lịch ngày làm việc khác nhau, cần xác định thời điểm chốt ngày cho từng loại tài khoản và đồng tiền. Một giao dịch được ghi nhận gần nửa đêm không được tùy tiện chuyển sang ngày khác do máy chủ ở múi giờ khác. Dấu thời gian, múi giờ, ngày hạch toán và ngày giá trị phải nhất quán khi giải thích số dư và lãi.

## 8. Điều chỉnh ngày giá trị và tính lại lãi

Ngày giá trị có thể được điều chỉnh khi có sai sót vận hành, xác nhận thanh toán muộn theo quy tắc, tra soát thành công hoặc quyết định sửa sai. Vì điều chỉnh có thể tác động đến lãi đã tích lũy, đã trả hoặc đã thu, đây là nghiệp vụ có kiểm soát.

Trước khi sửa ngày giá trị, cần xác định:

- Bút toán gốc, tài khoản, số tiền, loại tiền và ngày hạch toán.
- Ngày giá trị cũ, ngày giá trị đề nghị và lý do điều chỉnh.
- Chứng từ hoặc xác nhận thanh toán làm căn cứ.
- Các ngày và kỳ tính lãi bị ảnh hưởng.
- Lãi đã tích lũy, đã trả cho khách hàng hoặc đã thu từ khách hàng.
- Thẩm quyền phê duyệt và thông báo cho khách hàng nếu cần.

Nếu ghi có tiền gửi được lùi ngày giá trị, ngân hàng có thể phải trả thêm lãi cho các ngày được tính bổ sung. Nếu ghi nợ tiền gửi được lùi ngày giá trị, lãi khách hàng được hưởng có thể giảm; ngân hàng phải xử lý phần lãi đã trả thừa theo hợp đồng và quy định. Với khoản vay, nếu ngày giá trị thu nợ gốc được lùi về trước, lãi phải tính trên dư nợ thấp hơn từ ngày đó; nếu ngày thu nợ bị đẩy về sau, lãi có thể tăng. Không sửa số lãi mà không lưu mối liên hệ với bút toán và thay đổi ngày giá trị.

Điều chỉnh lãi nên được ghi nhận bằng bút toán điều chỉnh/đảo và ghi nhận lại theo quy trình kế toán được phê duyệt. Không xóa bút toán gốc hoặc ghi đè lịch sử để làm cho kết quả cuối cùng khớp. Báo cáo cần cho phép xem số lãi ban đầu, số lãi sau điều chỉnh, chênh lệch và căn cứ.

## 9. Tích lũy, làm tròn và trả/thu lãi

Lãi có thể được tính và tích lũy hàng ngày nhưng chỉ ghi có/ghi nợ vào tài khoản theo kỳ. Cần phân biệt:

- **Lãi tích lũy (accrued interest):** lãi đã phát sinh theo ngày nhưng chưa nhất thiết được thanh toán hoặc ghi vào tài khoản khách hàng.
- **Lãi phải trả/phải thu:** nghĩa vụ lãi được xác định theo hợp đồng tại thời điểm tính toán.
- **Lãi đã hạch toán:** khoản lãi đã được ghi bút toán vào tài khoản hoặc tài khoản kế toán tương ứng.
- **Lãi nhập gốc:** lãi được cộng vào gốc để tiếp tục tính lãi trong kỳ sau nếu hợp đồng cho phép.

Quy tắc làm tròn phải được công bố và áp dụng nhất quán: làm tròn lãi mỗi ngày hay cộng số chính xác rồi làm tròn cuối kỳ; số chữ số thập phân; quy tắc làm tròn; loại tiền và cách xử lý phần lẻ. Hai cách làm tròn có thể tạo kết quả khác nhau. Không tự cộng lãi đã làm tròn mỗi ngày nếu hợp đồng quy định chỉ làm tròn ở cuối kỳ.

Khi trả lãi tiền gửi, bút toán ghi có tài khoản nhận lãi hoặc nhập gốc theo lựa chọn đã thỏa thuận; nếu có thuế khấu trừ, cần phân biệt lãi gộp, thuế và lãi thực nhận. Khi thu lãi vay, bút toán ghi nhận khoản khách hàng thanh toán và phân bổ theo thứ tự nghĩa vụ. Việc ghi nhận lãi phải tham chiếu kỳ tính, số dư tính lãi, lãi suất, số ngày và quy ước đếm ngày.

## 10. Phân biệt gửi lại một lệnh với hai giao dịch hợp lệ

Trong tải cao hoặc khi kênh bị timeout, một lệnh có thể được gửi lại. Ngân hàng phải phân biệt lần gửi lại cùng ý định với hai giao dịch độc lập vì chúng có thể làm thay đổi số dư tính lãi khác nhau.

| Tình huống | Cách nhận diện | Tác động số dư và lãi |
|---|---|---|
| Gửi lại cùng lệnh nộp/rút tiền | Cùng mã tham chiếu nghiệp vụ, cùng nội dung và cùng ý định giao dịch. | Chỉ có một bút toán; số dư tính lãi chỉ thay đổi một lần từ ngày giá trị của giao dịch gốc. |
| Hai lệnh hợp lệ riêng biệt | Hai mã lệnh riêng, mỗi lệnh được khách hàng xác nhận độc lập. | Cả hai có thể làm thay đổi số dư tính lãi nếu đủ số dư, hạn mức và quyền; ngày giá trị của từng lệnh được áp dụng riêng. |
| Cùng số tiền, cùng tài khoản, cùng người nhận nhưng mã khác | Chưa đủ căn cứ kết luận trùng; cần xác định ý định và xác nhận của khách hàng. | Nếu là hai ý định độc lập, cả hai được xử lý theo quy tắc; không tự gộp để bỏ một giao dịch hợp lệ. |
| Phản hồi mất sau khi bút toán đã ghi sổ | Tra cứu thấy mã lệnh và bút toán gốc đã hoàn tất. | Lần gửi lại trả kết quả cũ; không tạo bút toán thứ hai hoặc làm thay đổi ngày giá trị/lãi thêm lần nữa. |

Ví dụ, khách hàng gửi một lệnh nộp 10.000.000 đồng có ngày giá trị ngày 10. Kênh timeout và gửi lại cùng mã lệnh ngày 11. Ngân hàng chỉ ghi có 10.000.000 đồng một lần; số dư tính lãi tăng từ ngày 10 theo quy tắc. Nếu khách hàng thực sự tạo hai lệnh nộp riêng, mỗi lệnh 10.000.000 đồng với mã riêng và cả hai được thanh toán, tổng số dư tăng 20.000.000 đồng theo ngày giá trị của từng lệnh.

Với hai lệnh ghi nợ độc lập trên cùng tài khoản, phải kiểm tra số dư khả dụng và giữ chỗ theo thứ tự xử lý để không cho cả hai cùng sử dụng một phần số dư. Khi tính lãi, mỗi bút toán chỉ ảnh hưởng từ ngày giá trị hợp lệ của chính nó. Không dùng ngày gửi lại để thay đổi ngày giá trị của lệnh gốc.

## 11. Tải cao, độ trễ và tính đúng của số dư tính lãi

Trong giờ cao điểm, hệ thống có thể nhận nhiều giao dịch cùng tài khoản, phản hồi chậm hoặc cập nhật trạng thái giữa kênh và sổ cái không đồng thời. Yêu cầu nghiệp vụ phải xác định mục tiêu độ trễ tiếp nhận, hoàn tất ghi sổ và cập nhật số dư; các mục tiêu p95/p99 cần được ngân hàng thống nhất theo kênh và loại giao dịch.

Tính đúng của số dư và lãi cần được bảo đảm bằng các nguyên tắc:

- Mỗi lệnh hợp lệ có mã tham chiếu duy nhất; gửi lại cùng mã không tạo thêm bút toán.
- Hai lệnh độc lập được xử lý riêng và đều ảnh hưởng đến số dư nếu đáp ứng điều kiện.
- Số dư tính lãi trong mỗi ngày phải phản ánh đúng tất cả bút toán có ngày giá trị hiệu lực trong ngày đó.
- Không tính lãi trên khoản giữ chỗ hoặc khoản chưa đủ điều kiện nếu hợp đồng không quy định; không bỏ qua bút toán đã có hiệu lực chỉ vì kênh hiển thị chậm.
- Việc chốt ngày phải dùng cùng quy tắc ngày giá trị, múi giờ và lịch ngày làm việc cho các giao dịch liên quan.
- Nếu lãi suất hoặc số dư thay đổi trong kỳ, phải chia đúng các khoảng thời gian hiệu lực.
- Nếu dữ liệu chưa đồng bộ hoặc kết quả giao dịch chưa rõ, hiển thị trạng thái chờ và thời điểm dữ liệu; không công bố số dư tính lãi cuối cùng khi chưa đủ căn cứ.

Giao dịch chưa rõ kết quả phải được tra cứu theo mã tham chiếu trên nguồn dữ liệu có thẩm quyền, đối chiếu trạng thái tiếp nhận, bút toán, ngày giá trị, xác nhận thanh toán và tài khoản đối ứng. Nếu đã ghi sổ, trả kết quả cũ và không ghi lại. Nếu chưa ghi sổ nhưng đối tác chưa xác nhận, giữ trạng thái chờ đối soát theo luồng; không tạo lệnh mới với mã khác để thử lại. Nếu phải đảo giao dịch, bút toán đảo cần tham chiếu bút toán gốc và ngày giá trị điều chỉnh phải được xác định theo quy tắc, không mặc định là ngày chạy thao tác đảo.

## 12. Đối soát cuối ngày và kiểm tra lãi

Đối soát cuối ngày cần bảo đảm bốn lớp dữ liệu nhất quán: lệnh giao dịch, bút toán sổ cái, ngày giá trị và bảng tính lãi. Tối thiểu cần kiểm tra:

1. Giao dịch có bút toán tương ứng và mã tham chiếu duy nhất.
2. Số tiền, loại tiền, tài khoản ghi nợ/ghi có và chiều bút toán khớp lệnh.
3. Ngày hạch toán và ngày giá trị nằm trong phạm vi cho phép, phù hợp giờ chốt/lịch thanh toán.
4. Số dư đầu ngày, biến động theo ngày giá trị và số dư cuối ngày khớp với sổ cái.
5. Cơ sở tính lãi dùng đúng số dư đủ điều kiện, không nhầm số dư khả dụng với số dư tính lãi.
6. Lãi suất, bậc số dư, ngày hiệu lực và quy ước đếm ngày khớp phiên bản sản phẩm/hợp đồng.
7. Số ngày tính lãi, mẫu số ngày, quy tắc làm tròn và kỳ trả/thu lãi đúng.
8. Bút toán điều chỉnh ngày giá trị hoặc lãi có căn cứ, phê duyệt và tham chiếu gốc.
9. Lãi đã tích lũy, đã trả/thu và lãi điều chỉnh được đối chiếu theo từng tài khoản/kỳ.
10. Giao dịch chưa rõ kết quả được đưa vào danh sách chờ xử lý, không bị coi mặc nhiên là thất bại hoặc thành công.

Các sai lệch thường gặp gồm: bút toán ghi sổ đúng nhưng ngày giá trị sai; tính lãi theo ngày hạch toán thay vì ngày giá trị; dùng mẫu số 365 trong khi hợp đồng quy định 360; tính lãi cả ngày không thuộc kỳ; áp dụng lãi suất mới trước ngày hiệu lực; giảm dư nợ gốc bằng cả phần lãi thu; làm tròn hàng ngày trong khi phải làm tròn cuối kỳ; và ghi nhận trùng do gửi lại cùng lệnh.

Khi phát hiện sai, phải xác định ngày và số dư bị ảnh hưởng, tính lại lãi theo điều khoản, tạo bút toán điều chỉnh được phê duyệt và lưu chênh lệch. Không sửa trực tiếp số dư tổng để che nguyên nhân. Với khoản lãi đã trả thừa hoặc thu thiếu, cần xác định cách thu hồi/hoàn trả theo hợp đồng và quy định áp dụng.

## 13. Ngoại lệ nghiệp vụ

| Ngoại lệ | Kiểm tra cần thực hiện | Kết quả cần bảo đảm |
|---|---|---|
| Ngày hạch toán khác ngày giá trị | Loại giao dịch, giờ chốt, lịch thanh toán và căn cứ ngày giá trị. | Sổ cái phản ánh ngày hạch toán; tính lãi dùng ngày giá trị đúng hợp đồng. |
| Bút toán giá trị lùi | Lý do, chứng từ, người phê duyệt và kỳ lãi bị ảnh hưởng. | Tính lại lãi đúng phạm vi; giữ lịch sử trước/sau và bút toán điều chỉnh. |
| Bút toán giá trị tương lai | Điều kiện chấp nhận, ngày hiệu lực và khả năng hủy trước ngày giá trị. | Không đưa vào cơ sở tính lãi trước ngày có hiệu lực. |
| Lệnh nhận sau giờ chốt | Kênh, thời điểm nhận và ngày làm việc kế tiếp. | Xác định đúng ngày hạch toán/ngày giá trị; thông báo trạng thái phù hợp. |
| Ngày nghỉ hoặc khác lịch tiền tệ | Lịch ngân hàng, lịch hệ thống thanh toán và lịch đồng tiền. | Áp dụng đúng ngày giá trị và số ngày tính lãi. |
| Năm nhuận | Quy ước Actual/365 Fixed, Actual/Actual hoặc mẫu số hợp đồng. | Dùng đúng 365/366 hoặc mẫu số cố định theo điều khoản. |
| Lãi suất thay đổi giữa kỳ | Ngày xác định, ngày hiệu lực và kỳ điều chỉnh. | Chia kỳ tại đúng ranh giới; không áp dụng hồi tố trái hợp đồng. |
| Số dư vượt ngưỡng lãi suất | Cách áp dụng bậc toàn phần hay lũy tiến từng phần. | Tính đúng từng bậc theo phiên bản sản phẩm. |
| Tiền gửi rút trước hạn | Ngày giá trị rút, phần gốc rút, lãi suất rút trước hạn và phần còn lại. | Tính lại lãi theo điều khoản; không thay đổi phần gốc không được rút. |
| Khoản vay thu một phần | Thứ tự phân bổ gốc/lãi/phí/quá hạn. | Chỉ giảm dư nợ gốc theo phần thực tế được phân bổ vào gốc. |
| Phong tỏa/giữ chỗ | Căn cứ, loại giữ chỗ và điều khoản tính lãi. | Không tự suy luận số dư tính lãi từ số dư khả dụng. |
| Giao dịch chưa rõ kết quả | Mã tham chiếu, bút toán, xác nhận đối tác và ngày giá trị. | Giữ trạng thái chờ; không ghi lặp hoặc tính lãi trên bút toán chưa có căn cứ. |
| Lệnh gửi lại cùng mã | Tra cứu lệnh và bút toán gốc. | Chỉ một lần ghi sổ và một tác động đến số dư tính lãi. |
| Hai lệnh độc lập cùng số tiền | Mã lệnh và xác nhận riêng của khách hàng. | Xử lý cả hai nếu hợp lệ; không gộp thành retry. |

## 14. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận việc xác định số dư tính lãi và tính lãi theo ngày giá trị. Lãi suất, giờ chốt, quy ước ngày, mẫu số, ngưỡng số dư và quy tắc làm tròn cụ thể phải lấy từ hợp đồng/phiên bản sản phẩm có hiệu lực.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Một khoản ghi có có ngày hạch toán và ngày giá trị khác nhau. | Sổ cái ghi đúng ngày hạch toán; số dư tính lãi thay đổi từ ngày giá trị theo hợp đồng. |
| AC-02 | Một khoản ghi nợ có ngày giá trị lùi được phê duyệt. | Tính lại số dư tính lãi từ ngày giá trị mới; lãi chênh lệch có căn cứ và dấu vết. |
| AC-03 | Giao dịch được nhận sau giờ chốt hoặc vào ngày nghỉ. | Ngày hạch toán/ngày giá trị theo đúng lịch và quy tắc của kênh, sản phẩm và hệ thống thanh toán. |
| AC-04 | Sản phẩm tính lãi theo số dư cuối ngày. | Mỗi ngày dùng đúng số dư đủ điều kiện sau các bút toán có ngày giá trị trong ngày. |
| AC-05 | Sản phẩm tính lãi theo số dư bình quân ngày. | Số dư bình quân bằng tổng số dư từng ngày chia số ngày của kỳ; không lấy trung bình đầu/cuối kỳ thay thế. |
| AC-06 | Tài khoản có khoản giữ chỗ làm số dư khả dụng khác số dư sổ cái. | Cơ sở tính lãi tuân theo hợp đồng; không mặc định dùng số dư khả dụng. |
| AC-07 | Lãi suất thay đổi giữa kỳ. | Kỳ được chia theo ngày hiệu lực; mỗi đoạn dùng đúng lãi suất và số ngày. |
| AC-08 | Lãi suất theo bậc số dư. | Tính theo đúng phương pháp bậc toàn phần hoặc lũy tiến từng phần đã công bố. |
| AC-09 | Kỳ tính lãi đi qua năm nhuận. | Mẫu số ngày và số ngày tính lãi theo đúng quy ước đã thỏa thuận. |
| AC-10 | Tính lãi theo Actual/365, Actual/360, Actual/Actual hoặc 30/360. | Kết quả dùng đúng quy ước và biến thể được ghi trong hợp đồng. |
| AC-11 | Tiền gửi có kỳ hạn rút trước hạn. | Lãi phần rút và phần còn lại được tính theo điều khoản; ngày giá trị rút được áp dụng đúng. |
| AC-12 | Khoản vay trả một phần, trong đó có gốc, lãi và phí. | Chỉ phần được phân bổ vào gốc làm giảm dư nợ gốc tính lãi. |
| AC-13 | Giao dịch được gửi lại cùng mã tham chiếu. | Chỉ một bút toán; số dư và lãi chỉ chịu một lần tác động từ ngày giá trị gốc. |
| AC-14 | Hai giao dịch độc lập cùng số tiền trên một tài khoản. | Đánh giá và ghi nhận riêng nếu cả hai hợp lệ; số dư từng ngày phản ánh cả hai. |
| AC-15 | Bút toán điều chỉnh ngày giá trị sau khi lãi đã trả/thu. | Có phê duyệt, tính lại lãi, bút toán điều chỉnh tham chiếu gốc và báo cáo chênh lệch. |
| AC-16 | Quy tắc làm tròn lãi theo ngày hoặc cuối kỳ. | Kết quả đúng cách làm tròn, số chữ số và loại tiền theo sản phẩm. |
| AC-17 | Phí được thu hoặc hoàn trong kỳ tính lãi. | Phí chỉ ảnh hưởng cơ sở tính lãi khi điều khoản quy định; bút toán phí tham chiếu sự kiện gốc. |
| AC-18 | Giao dịch chưa rõ kết quả tại thời điểm chốt ngày. | Được đưa vào danh sách chờ đối soát; không tự coi là hoàn tất hoặc thất bại để tính lãi sai. |
| AC-19 | Tải cao làm trạng thái kênh và sổ cái cập nhật lệch thời điểm. | Độ trễ p95/p99 đạt mục tiêu; số dư tính lãi cuối cùng nhất quán với bút toán và ngày giá trị có hiệu lực. |
| AC-20 | Đối soát cuối ngày số dư và lãi theo tài khoản. | Khớp lệnh, bút toán, ngày giá trị, số dư từng ngày, lãi suất, số ngày và lãi đã hạch toán; sai lệch có mã xử lý. |

Một kết quả tính lãi chỉ được coi là đúng khi có thể giải thích được số dư nào được dùng, bút toán nào làm thay đổi số dư, ngày giá trị nào có hiệu lực, lãi suất và quy ước đếm ngày nào được áp dụng, cùng cách làm tròn và thời điểm trả/thu lãi. Việc đối soát phải truy ngược được từ số lãi đến từng ngày và từng bút toán, kể cả khi có điều chỉnh hồi tố hoặc giao dịch chưa rõ kết quả.
