# Lãi suất cố định, bậc thang và theo số dư

Lãi tiền gửi được xác định từ số dư đủ điều kiện tính lãi, lãi suất có hiệu lực, số ngày tính lãi và quy ước của sản phẩm. Ba cách thiết kế thường gặp là lãi suất cố định trong một kỳ hạn, lãi suất bậc thang theo các ngưỡng số dư và lãi suất được xác định theo số dư thực tế của từng ngày hoặc từng kỳ. Chúng có thể cùng xuất hiện trong một sản phẩm: hợp đồng có thể cố định bảng lãi suất bậc thang trong suốt kỳ hạn, trong khi mức lãi áp dụng mỗi ngày phụ thuộc số dư của ngày đó.

Điểm cần làm rõ trong nghiệp vụ là lãi suất được chọn theo điều kiện nào và áp dụng lên phần gốc nào. Khi số dư thay đổi, ngân hàng phải xác định thay đổi đó có làm đổi bậc lãi suất hay không, có hiệu lực từ ngày nào và có áp dụng cho toàn bộ số dư hay chỉ phần nằm trong bậc tương ứng. Không thể suy ra cách tính chỉ từ tên “lãi suất bậc thang” hoặc “lãi suất theo số dư”; hợp đồng và phiên bản điều kiện sản phẩm phải quy định cụ thể.

## 1. Ba cách thiết kế lãi suất

| Cách thiết kế | Cách xác định lãi suất | Đặc điểm nghiệp vụ |
|---|---|---|
| Lãi suất cố định | Một mức lãi suất được xác định khi mở khoản tiền gửi và giữ nguyên trong khoảng thời gian đã cam kết, trừ trường hợp hợp đồng quy định khác. | Số dư gốc có thể thay đổi nhưng lãi suất không tự đổi; mỗi khoản gốc bổ sung có thể cần mức riêng nếu điều khoản quy định. |
| Lãi suất bậc thang | Bảng lãi suất có nhiều bậc, mỗi bậc gắn với một ngưỡng số dư hoặc điều kiện cụ thể. | Phải quy định áp dụng mức của bậc cho toàn bộ số dư hay áp dụng lũy tiến cho từng phần số dư. |
| Lãi suất theo số dư | Mức lãi được xác định dựa trên số dư đủ điều kiện tại một thời điểm hoặc trong một kỳ đánh giá. | Khi số dư thay đổi hoặc vượt ngưỡng, mức lãi có thể thay đổi từ ngày/kỳ hiệu lực theo quy tắc sản phẩm. |

“Lãi suất bậc thang” mô tả cấu trúc bảng lãi suất; “lãi suất theo số dư” mô tả căn cứ chọn mức lãi. Một bảng bậc thang có thể được áp dụng theo số dư cuối ngày, số dư bình quân tháng hoặc số dư tại ngày chốt. Vì vậy, tài liệu sản phẩm phải nêu cả bảng bậc, cơ sở số dư và cách áp dụng bậc.

## 2. Lãi suất cố định

### 2.1. Phạm vi cố định

Với tiền gửi có kỳ hạn, lãi suất cố định thường được chốt tại thời điểm khoản tiền gửi bắt đầu có hiệu lực và áp dụng trong kỳ hạn đã thỏa thuận. Việc khách hàng nộp tiền một lần, rút một phần (nếu được phép), tất toán trước hạn hoặc tái tục có thể làm phát sinh cách tính khác theo điều khoản, nhưng không tự động thay đổi lãi suất gốc của phần tiền gửi còn hiệu lực.

Hợp đồng cần xác định:

- Mức lãi suất năm và loại tiền áp dụng.
- Ngày bắt đầu và ngày kết thúc thời gian hưởng lãi suất cố định.
- Cơ sở số dư tính lãi và quy ước đếm ngày.
- Cách xử lý khoản bổ sung gốc, rút trước hạn và thay đổi kỳ hạn.
- Cách trả lãi: cuối kỳ, định kỳ, trả trước hoặc nhập gốc.
- Lãi suất áp dụng khi tái tục và thời điểm chốt mức lãi mới.

Nếu sản phẩm cho phép bổ sung gốc nhưng lãi suất của khoản bổ sung được xác định tại ngày nộp, ngân hàng phải theo dõi riêng phần gốc ban đầu và phần bổ sung. Không tự áp dụng mức lãi suất cố định ban đầu cho khoản bổ sung nếu điều khoản không quy định.

### 2.2. Ví dụ tính lãi cố định

Khách hàng gửi 100.000.000 đồng trong 6 tháng, lãi suất cố định 6%/năm. Giả sử hợp đồng dùng Actual/365, số ngày tính lãi là 180 ngày, gốc không thay đổi và không có thuế/phí:

```text
Lãi = 100.000.000 x 6% x 180 / 365
    = 2.958.904,11 VND (xấp xỉ, trước làm tròn)
```

Nếu khoản tiền gửi được mở vào ngày 01 và có hiệu lực tính lãi từ ngày 02 theo điều khoản, không được tự tính lãi từ ngày 01 chỉ vì đó là ngày khách hàng lập yêu cầu. Ngày giá trị bắt đầu tính lãi phải được lưu cùng hợp đồng.

### 2.3. Lãi suất cố định không có nghĩa số tiền lãi luôn cố định

Số tiền lãi còn phụ thuộc số dư và số ngày thực tế. Nếu khách hàng rút một phần vào giữa kỳ theo sản phẩm cho phép, gốc đủ điều kiện tính lãi có thể giảm từ ngày giá trị rút. Nếu khách hàng bổ sung gốc, phần bổ sung có thể được tính lãi theo điều kiện riêng. Nếu tất toán trước hạn, lãi suất áp dụng có thể chuyển sang mức rút trước hạn được quy định trong hợp đồng.

## 3. Lãi suất bậc thang theo số dư

### 3.1. Cấu trúc bậc

Một bảng bậc thang thường có các ngưỡng số dư và mức lãi suất tương ứng. Cần xác định ngưỡng dưới/ngưỡng trên, cách xử lý số dư đúng bằng ngưỡng, loại tiền, cơ sở số dư và thời điểm đánh giá.

Ví dụ minh họa một bảng lãi suất theo số dư:

| Bậc | Số dư đủ điều kiện | Lãi suất năm |
|---|---:|---:|
| 1 | Đến 50.000.000 VND | 2,0% |
| 2 | Trên 50.000.000 đến 100.000.000 VND | 3,0% |
| 3 | Trên 100.000.000 VND | 4,0% |

Chỉ có bảng bậc chưa đủ để tính lãi. Ngân hàng phải xác định phương pháp áp dụng bậc.

### 3.2. Áp dụng mức của bậc cho toàn bộ số dư

Theo phương pháp này, ngân hàng xác định bậc mà tổng số dư đạt được rồi áp dụng lãi suất của bậc đó lên toàn bộ số dư đủ điều kiện. Đây là cách tính có thể tạo chênh lệch lãi đáng kể khi số dư vừa vượt ngưỡng.

Với bảng ví dụ trên, nếu số dư là 120.000.000 đồng và mức bậc 3 áp dụng cho toàn bộ số dư:

```text
Lãi suất áp dụng cho toàn bộ số dư = 4,0%/năm
Lãi năm quy đổi trước làm tròn = 120.000.000 x 4,0%
                               = 4.800.000 VND
```

Nếu số dư giảm xuống 99.000.000 đồng và bậc 2 áp dụng cho toàn bộ số dư, lãi năm quy đổi là 2.970.000 đồng. Việc số dư giảm qua ngưỡng có thể làm mức lãi áp dụng cho toàn bộ số dư thay đổi. Điều khoản phải nói rõ cách xác định bậc và thời điểm có hiệu lực để khách hàng hiểu tác động này.

### 3.3. Áp dụng lũy tiến từng phần số dư

Theo phương pháp lũy tiến, mỗi phần số dư được hưởng lãi suất của bậc tương ứng. Phần nằm trong bậc 1 không đổi lãi suất khi tổng số dư vượt lên bậc 2 hoặc bậc 3.

Với số dư 120.000.000 đồng và bảng ví dụ trên:

```text
50.000.000 x 2,0% = 1.000.000 VND/năm
50.000.000 x 3,0% = 1.500.000 VND/năm
20.000.000 x 4,0% =   800.000 VND/năm
Tổng lãi năm quy đổi = 3.300.000 VND
```

Phương pháp này không làm toàn bộ số dư chuyển sang lãi suất thấp hơn khi số dư giảm nhẹ qua một ngưỡng; chỉ phần nằm trong từng bậc thay đổi. Tuy nhiên, không được mặc định đây là phương pháp của mọi sản phẩm bậc thang. Cần căn cứ điều khoản cụ thể.

### 3.4. So sánh hai phương pháp

| Nội dung | Bậc áp dụng cho toàn bộ số dư | Bậc lũy tiến từng phần |
|---|---|---|
| Cách xác định lãi | Chọn một bậc theo tổng số dư rồi áp dụng cho toàn bộ. | Chia số dư thành các phần theo ngưỡng; mỗi phần có mức riêng. |
| Tác động khi vừa vượt ngưỡng | Có thể làm lãi suất của toàn bộ số dư đổi ngay. | Chỉ phần vượt ngưỡng được hưởng mức của bậc cao hơn. |
| Tác động khi số dư giảm qua ngưỡng | Có thể làm mức áp dụng cho toàn bộ số dư giảm. | Phần số dư trong bậc thấp hơn được tính theo mức tương ứng. |
| Thông tin phải công bố | Ngưỡng, cách xác định bậc, thời điểm đo và mức áp dụng toàn bộ. | Ngưỡng, mức từng bậc, cách phân bổ số dư và cách làm tròn từng phần. |

## 4. Lãi suất theo số dư và kỳ đánh giá

“Theo số dư” chỉ có ý nghĩa khi biết số dư nào được dùng và được đo vào thời điểm nào. Một sản phẩm có thể chọn một trong các cơ sở sau:

| Cơ sở số dư | Cách đánh giá | Tác động khi số dư thay đổi |
|---|---|---|
| Số dư cuối ngày | Chọn số dư đủ điều kiện tại thời điểm chốt ngày. | Bậc lãi của ngày được xác định theo số dư cuối ngày; ngày sau có thể đổi bậc. |
| Số dư thực tế trong ngày | Tính theo các khoảng thời gian mà từng mức số dư có hiệu lực nếu sản phẩm quy định. | Một ngày có thể được chia thành nhiều đoạn với các mức số dư/lãi suất khác nhau. |
| Số dư bình quân ngày trong tháng | Cộng số dư tính lãi từng ngày rồi chia số ngày của kỳ. | Một ngày số dư tăng cao có thể chỉ tác động một phần đến bình quân tháng. |
| Số dư bình quân tối thiểu | Đánh giá theo mức bình quân hoặc ngưỡng duy trì được quy định. | Có thể quyết định điều kiện ưu đãi hoặc bậc lãi cho kỳ tiếp theo. |
| Số dư tại ngày chốt | Chụp số dư ở một ngày xác định trong kỳ. | Số dư ngày chốt quyết định mức lãi cho kỳ sau hoặc quyền lợi của kỳ. |

Không dùng lẫn cơ sở tính lãi với cơ sở xét điều kiện ưu đãi. Ví dụ, hợp đồng có thể tính lãi hằng ngày theo số dư cuối ngày nhưng xác định bậc lãi suất của tháng sau theo số dư bình quân tháng trước. Khi đó phải tách hai quy tắc: quy tắc xác định mức lãi và quy tắc tính số tiền lãi.

### 4.1. Số dư cuối ngày

Nếu bậc lãi được chọn theo số dư cuối ngày, ngân hàng xác định số dư đủ điều kiện sau khi áp dụng các bút toán có ngày giá trị trong ngày đó. Mức lãi suất tương ứng có thể được dùng để tính lãi cho ngày đó, nếu hợp đồng quy định như vậy.

Ví dụ, số dư tính lãi cuối ngày thay đổi như sau:

| Ngày | Số dư cuối ngày | Bậc theo bảng ví dụ | Lãi suất được chọn nếu áp dụng toàn bộ |
|---|---:|---|---:|
| 01 | 45.000.000 VND | Bậc 1 | 2,0% |
| 02 | 75.000.000 VND | Bậc 2 | 3,0% |
| 03 | 110.000.000 VND | Bậc 3 | 4,0% |
| 04 | 95.000.000 VND | Bậc 2 | 3,0% |

Với cách áp dụng toàn bộ số dư, mỗi ngày dùng mức của bậc tương ứng. Với cách lũy tiến, mỗi ngày vẫn chia số dư theo các bậc. Không lấy bậc cao nhất trong tháng áp dụng cho toàn bộ các ngày nếu điều khoản quy định đánh giá hằng ngày.

### 4.2. Số dư bình quân ngày

Nếu sản phẩm chọn bậc theo số dư bình quân tháng, trước hết phải tính số dư bình quân theo đúng số dư từng ngày:

```text
Số dư bình quân kỳ = Tổng số dư đủ điều kiện của từng ngày / Số ngày trong kỳ
```

Ví dụ, kỳ 30 ngày có 10 ngày số dư 40 triệu đồng, 10 ngày số dư 70 triệu đồng và 10 ngày số dư 110 triệu đồng:

```text
Số dư bình quân = (10 x 40.000.000 + 10 x 70.000.000
                  + 10 x 110.000.000) / 30
                = 73.333.333,33 VND
```

Theo bảng bậc ví dụ, số dư bình quân thuộc bậc 2. Nếu điều khoản dùng số dư bình quân để chọn lãi suất cho kỳ sau, mức 3% có thể áp dụng trong kỳ sau theo toàn bộ/lũy tiến tùy quy tắc riêng. Không lấy số dư cuối ngày cuối tháng thay cho số dư bình quân.

## 5. Xác định số dư đủ điều kiện tính lãi

Số dư tính lãi có thể khác số dư sổ cái và số dư khả dụng. Trước khi chọn bậc, cần xác định những khoản nào được tính vào cơ sở số dư.

| Thành phần | Cách xem xét khi xác định số dư tính lãi |
|---|---|
| Tiền gốc đã ghi có và có ngày giá trị hiệu lực | Thường được tính từ ngày giá trị theo hợp đồng. |
| Khoản tiền mới chỉ được tiếp nhận, chưa ghi có | Chưa mặc nhiên được tính là gốc sinh lãi. |
| Khoản giữ chỗ cho giao dịch | Có thể làm giảm số dư khả dụng nhưng không nhất thiết làm giảm số dư tính lãi; cần theo sản phẩm. |
| Khoản phong tỏa | Việc có được tính lãi hay không phụ thuộc căn cứ phong tỏa và điều khoản sản phẩm. |
| Khoản ghi nợ có ngày giá trị hiệu lực | Làm giảm số dư tính lãi từ ngày giá trị theo quy tắc. |
| Phí đã ghi nợ | Làm giảm số dư nếu bút toán có hiệu lực; không tính phí chưa phát sinh như khoản ghi nợ đã hoàn tất. |
| Lãi đã nhập gốc | Chỉ tăng gốc tính lãi từ ngày nhập gốc theo điều khoản cho phép. |
| Khoản tiền đang tra soát/chưa rõ kết quả | Không tự đưa vào hoặc loại khỏi cơ sở theo phỏng đoán; phải dựa trên trạng thái và ngày giá trị có thẩm quyền. |

Nếu tài khoản có thấu chi, cần xác định sản phẩm có trả lãi trên số dư dương, tính lãi thấu chi trên dư nợ âm hay áp dụng quy tắc khác. Không cộng hạn mức thấu chi chưa sử dụng vào số dư tiền gửi để chọn bậc lãi suất.

## 6. Biến động số dư và thời điểm đổi bậc

Một giao dịch làm thay đổi số dư có thể làm đổi bậc lãi suất. Tác động phụ thuộc ngày giá trị, thời điểm chốt và quy tắc đánh giá.

| Sự kiện | Tác động đến số dư tính lãi | Điều cần kiểm tra |
|---|---|---|
| Nộp tiền | Tăng từ ngày giá trị khi khoản tiền được ghi có hợp lệ. | Ngày giá trị, trạng thái ghi có và bậc mới. |
| Rút/chuyển tiền | Giảm từ ngày giá trị ghi nợ. | Số dư sau giao dịch, giữ chỗ và việc vượt xuống ngưỡng bậc. |
| Thu phí | Giảm nếu phí đã ghi nợ và thuộc cơ sở số dư. | Thời điểm thu, biểu phí và cách xác định bậc sau thu. |
| Hoàn phí | Tăng khi khoản hoàn được ghi có với ngày giá trị hợp lệ. | Bút toán hoàn có tham chiếu khoản thu; không ghi có trùng. |
| Trả lãi/nhập lãi vào gốc | Tăng gốc khi lãi được nhập gốc theo điều khoản. | Ngày nhập gốc và việc lãi nhập gốc có được tính lãi tiếp hay không. |
| Phong tỏa/giữ tiền | Có thể giảm số dư khả dụng nhưng không nhất thiết đổi số dư tính lãi. | Loại hạn chế và quy tắc tính lãi của sản phẩm. |
| Điều chỉnh ngày giá trị | Có thể làm thay đổi số dư của các ngày đã qua. | Căn cứ, phê duyệt và tính lại lãi cho các ngày bị ảnh hưởng. |

Ví dụ, tài khoản có số dư tính lãi 48 triệu đồng, bậc 1 đến 50 triệu. Khách hàng nộp thêm 5 triệu có ngày giá trị ngày 10. Nếu sản phẩm dùng số dư cuối ngày, số dư ngày 10 là 53 triệu và có thể chuyển sang bậc 2 từ ngày 10. Nếu sản phẩm dùng số dư bình quân tháng trước để chọn bậc cho tháng hiện tại, khoản nộp ngày 10 không nhất thiết làm đổi mức lãi của tháng hiện tại; nó có thể chỉ tác động đến bình quân của kỳ sau.

## 7. Cách tính lãi theo từng ngày và từng bậc

Với lãi đơn theo số dư từng ngày, công thức khái quát là:

```text
Lãi kỳ = Tổng theo từng ngày [Số dư tính lãi ngày đó
                              x Lãi suất năm ngày đó
                              x Số ngày / Mẫu số ngày]
```

Nếu mỗi ngày chỉ có một mức lãi suất áp dụng cho toàn bộ số dư:

```text
Lãi kỳ = SUM(Balance_d x Rate_d x Days_d / Day_Basis_d)
```

Nếu lãi suất bậc thang lũy tiến, mỗi ngày phải chia số dư thành các phần:

```text
Lãi ngày = SUM(Phần số dư trong bậc_i x Lãi suất bậc_i / Mẫu số ngày)
```

Nếu bậc được xác định theo số dư bình quân tháng nhưng lãi vẫn tích lũy theo ngày, phải tuân thủ thứ tự mà hợp đồng quy định: xác định bậc trước hay sau khi kết thúc kỳ, mức lãi được áp dụng cho kỳ hiện tại hay kỳ kế tiếp, và cách xử lý điều chỉnh khi bình quân được xác định muộn.

Quy ước đếm ngày có thể là Actual/365, Actual/360, Actual/Actual hoặc quy ước khác được nêu trong hợp đồng. Không tự chọn mẫu số ngày dựa trên thói quen. Nếu số dư hoặc lãi suất thay đổi giữa kỳ, chia kỳ theo ngày giá trị và ngày hiệu lực của mức lãi suất.

## 8. Ví dụ so sánh lãi suất cố định, bậc thang và theo số dư

Giả sử khoản tiền gửi có số dư tính lãi 120.000.000 đồng trong 30 ngày, lãi suất năm và mẫu số 365. Bảng bậc ở mục 3 được dùng làm ví dụ; bỏ qua thuế, phí, làm tròn và giả định số dư không đổi.

| Phương pháp | Cách tính | Lãi 30 ngày (xấp xỉ) |
|---|---|---:|
| Cố định 3%/năm | 120.000.000 x 3% x 30/365 | 295.890 VND |
| Bậc 3 áp dụng toàn bộ 4% | 120.000.000 x 4% x 30/365 | 394.521 VND |
| Bậc lũy tiến 2%/3%/4% | (50tr x 2% + 50tr x 3% + 20tr x 4%) x 30/365 | 271.233 VND |

Ví dụ này cho thấy cùng số dư 120 triệu đồng có thể tạo kết quả khác nhau tùy cách áp dụng bậc. Nếu mức lãi suất cố định là 3%, lãi không đổi theo ngưỡng số dư trong kỳ. Nếu sản phẩm chọn bậc hằng ngày, số dư thay đổi từng ngày có thể làm lãi từng ngày thay đổi. Nếu sản phẩm chọn bậc theo bình quân tháng, phải tính số dư bình quân trước khi chọn mức áp dụng.

## 9. Lãi suất ưu đãi, thay đổi bảng lãi và tái tục

Lãi suất ưu đãi có thể áp dụng cho một khoảng thời gian, phân khúc khách hàng, kênh mở hoặc số tiền nhất định. Cần ghi rõ ngày bắt đầu/kết thúc, điều kiện duy trì và mức lãi sau ưu đãi. Nếu ưu đãi chỉ áp dụng cho phần gốc mới, không áp dụng sang toàn bộ số dư cũ.

Với tiền gửi có kỳ hạn, bảng lãi suất được chốt theo ngày mở hoặc ngày hiệu lực theo hợp đồng. Nếu ngân hàng thay đổi bảng lãi suất cho khách hàng mới, không tự áp dụng mức mới cho khoản tiền gửi đang hoạt động nếu hợp đồng quy định cố định. Khi tái tục, lãi suất kỳ mới thường được xác định theo bảng có hiệu lực tại ngày tái tục hoặc theo điều khoản đã thỏa thuận; cần thông báo đúng mức và ngày hiệu lực.

Với tài khoản có lãi suất theo số dư, việc thay đổi bảng bậc cần có ngày hiệu lực và quy tắc chuyển tiếp. Ví dụ, bảng mới có hiệu lực ngày 01/07: lãi của các ngày trước đó vẫn tính theo bảng cũ; ngày từ 01/07 trở đi dùng bảng mới nếu sản phẩm cho phép thay đổi. Không tính lại lãi các ngày trước 01/07 theo bảng mới nếu không có căn cứ điều chỉnh hợp lệ.

## 10. Bút toán lãi và biến động tài khoản

Lãi có thể được tích lũy theo ngày nhưng ghi có cho khách hàng theo kỳ. Cần phân biệt lãi tích lũy, lãi phải trả và lãi đã hạch toán.

| Sự kiện | Tác động số dư gốc | Tác động lãi/bút toán |
|---|---|---|
| Ghi có tiền gửi | Tăng gốc từ ngày giá trị. | Bắt đầu tính lãi trên phần đủ điều kiện. |
| Rút tiền | Giảm gốc từ ngày giá trị ghi nợ. | Giảm cơ sở tính lãi từ ngày đó; có thể tính lại lãi nếu rút trước hạn. |
| Tích lũy lãi | Không nhất thiết thay đổi số dư khách hàng hiển thị. | Ghi nhận lãi phải trả/lãi tích lũy theo quy tắc kế toán. |
| Trả lãi ra tài khoản thanh toán | Không đổi gốc tiền gửi nếu không nhập lãi. | Ghi nợ lãi phải trả và ghi có tài khoản nhận lãi. |
| Nhập lãi vào gốc | Tăng gốc từ ngày nhập lãi. | Lãi sau đó có thể tính trên gốc mới nếu hợp đồng cho phép. |
| Thuế khấu trừ trên lãi | Không đổi gốc tiền gửi. | Phân biệt lãi gộp, thuế và lãi thực nhận bằng bút toán phù hợp. |
| Hoàn/điều chỉnh lãi | Không tự đổi gốc trừ khi lãi được nhập gốc. | Ghi bút toán điều chỉnh có tham chiếu khoản lãi ban đầu. |

Khi tính lãi theo bậc, bảng tính cần lưu số dư dùng để chọn bậc, bậc được chọn, cách áp dụng toàn bộ/lũy tiến, mức lãi, số ngày và số tiền lãi. Nếu chỉ lưu kết quả cuối cùng mà không lưu các thành phần này, ngân hàng khó giải thích vì sao khách hàng được hưởng mức lãi cụ thể.

## 11. Gửi lại một lệnh và hai giao dịch hợp lệ

Trong tải cao hoặc khi phản hồi bị mất, một lệnh nộp tiền có thể được gửi lại. Cần phân biệt gửi lại cùng một ý định với hai giao dịch độc lập, vì chúng có thể làm thay đổi số dư và bậc lãi.

| Tình huống | Dấu hiệu | Xử lý và tác động lãi |
|---|---|---|
| Gửi lại cùng lệnh nộp tiền | Cùng mã tham chiếu, cùng tài khoản nguồn, khoản tiền gửi và số tiền; khách hàng chưa nhận kết quả. | Tra cứu lệnh gốc; chỉ một lần ghi nợ/ghi có và một lần thay đổi số dư tính lãi. |
| Hai lần nộp độc lập | Hai mã lệnh riêng, khách hàng xác nhận hai ý định riêng. | Xử lý riêng nếu hợp lệ; cả hai làm thay đổi số dư từ ngày giá trị tương ứng và có thể làm đổi bậc. |
| Cùng số tiền và cùng ngày nhưng mã khác | Không đủ căn cứ kết luận trùng. | Xác minh ý định; không tự gộp hai giao dịch hợp lệ. |
| Phản hồi mất sau khi đã ghi có | Bút toán gốc đã tồn tại và có trạng thái hoàn tất. | Lần gửi lại trả kết quả cũ; không ghi có lần hai hoặc tính lãi trùng. |

Ví dụ, tài khoản có số dư tính lãi 48 triệu đồng, ngưỡng bậc tiếp theo là 50 triệu. Khách hàng tạo một lệnh nộp 5 triệu với mã `INT-501`. Giao dịch đã ghi có nhưng phản hồi bị timeout. Khi khách hàng gửi lại cùng mã `INT-501`, ngân hàng chỉ trả kết quả lệnh gốc; số dư tính lãi là 53 triệu, không phải 58 triệu. Nếu khách hàng chủ động tạo lệnh thứ hai `INT-502` với số tiền 5 triệu, đây là giao dịch riêng và có thể làm số dư tăng lên 58 triệu khi được ghi có hợp lệ.

Không dùng thời điểm gửi lại làm ngày giá trị mới cho lệnh gốc. Hai giao dịch độc lập có thể có ngày giá trị khác nhau; mỗi giao dịch phải tác động đến cơ sở tính lãi từ đúng ngày hiệu lực.

## 12. Tải cao, độ trễ và tính đúng của lãi

Khi nhiều giao dịch đồng thời làm số dư vượt qua các ngưỡng lãi suất, ngân hàng phải bảo đảm thứ tự hiệu lực và cơ sở số dư được xác định nhất quán. Mục tiêu độ trễ cần tách thời gian tiếp nhận lệnh, ghi sổ, cập nhật số dư và hiển thị bậc lãi; các ngưỡng p95/p99 phải được quy định theo kênh và loại sản phẩm.

Các nguyên tắc nghiệp vụ:

- Một lệnh chỉ làm thay đổi số dư và cơ sở tính lãi một lần; gửi lại cùng mã không tạo thêm gốc.
- Hai lệnh độc lập được xử lý riêng; nếu cả hai hợp lệ, số dư và bậc lãi phản ánh cả hai theo ngày giá trị.
- Khi hai lệnh ghi nợ cạnh tranh trên cùng tài khoản, kiểm tra số dư khả dụng và giữ chỗ theo thứ tự để không tiêu dùng trùng một phần tiền.
- Bậc lãi phải được xác định theo cơ sở số dư và thời điểm đo đã thỏa thuận; không dùng số dư hiển thị cũ khi sổ cái đã có bút toán hiệu lực.
- Nếu số dư biến động trong ngày nhưng sản phẩm dùng số dư cuối ngày, không chốt bậc trước thời điểm chốt ngày.
- Nếu sản phẩm dùng số dư bình quân tháng, phải tính đủ các ngày của kỳ trước khi kết luận bậc; không dùng số dư tức thời thay thế.
- Nếu bảng lãi suất thay đổi, dùng đúng phiên bản có hiệu lực tại từng ngày/kỳ.
- Khi kết quả giao dịch chưa rõ, không tự giả định giao dịch thất bại để bỏ qua hoặc thành công để tính lãi; tra cứu theo mã tham chiếu và đối soát trước khi chốt.

Giao dịch chưa rõ kết quả cần được đối chiếu giữa lệnh, tài khoản nguồn, bút toán ghi có khoản tiền gửi, ngày giá trị và xác nhận của hệ thống thanh toán. Nếu đã ghi có, trả kết quả cũ; nếu chưa có bút toán nhưng chưa có xác nhận cuối, giữ trạng thái chờ; nếu đã bị từ chối/đảo hợp lệ, áp dụng đúng bút toán đảo và ngày giá trị. Không gửi một lệnh mới với mã khác chỉ để thử lại.

## 13. Đối soát cuối ngày và kiểm tra lãi

Đối soát cuối ngày phải chứng minh được mối liên hệ giữa số dư, bậc lãi suất và số lãi đã tích lũy. Tối thiểu cần kiểm tra:

1. Các lệnh nộp/rút có mã tham chiếu, trạng thái cuối và bút toán tương ứng.
2. Số dư sổ cái sau bút toán khớp số dư đầu kỳ cộng/trừ biến động.
3. Số dư tính lãi từng ngày được xác định theo ngày giá trị và quy tắc sản phẩm.
4. Cơ sở chọn bậc (cuối ngày, bình quân hoặc ngày chốt) đúng điều khoản.
5. Bảng ngưỡng, mức lãi, cách áp dụng toàn bộ/lũy tiến và phiên bản có hiệu lực đúng.
6. Lãi suất cố định không bị thay đổi ngoài căn cứ hợp đồng; lãi suất theo số dư đổi đúng thời điểm.
7. Số ngày tính lãi, mẫu số ngày, quy tắc ngày nghỉ và làm tròn đúng.
8. Lãi tích lũy, lãi phải trả, lãi đã ghi có và thuế khấu trừ khớp nhau.
9. Giao dịch gửi lại cùng mã không tạo bút toán hoặc lãi trùng.
10. Giao dịch chưa rõ kết quả được đưa vào danh sách chờ và không bị chốt sai vào cơ sở tính lãi.

Các sai lệch thường gặp gồm: chọn bậc theo số dư khả dụng thay vì số dư hợp đồng quy định; dùng số dư cuối tháng thay số dư bình quân; áp dụng mức bậc cao cho toàn bộ số dư trong khi hợp đồng quy định lũy tiến; áp dụng mức lũy tiến trong khi hợp đồng quy định bậc toàn phần; đổi lãi suất ngay khi số dư thay đổi dù bậc chỉ được chốt theo tháng; và tính lãi trùng do gửi lại lệnh.

Khi sai lệch ảnh hưởng lãi đã trả hoặc đã thu, phải tính lại theo từng ngày/kỳ và tạo bút toán điều chỉnh được phê duyệt, có tham chiếu kết quả cũ. Không sửa trực tiếp số dư gốc hoặc xóa bút toán ban đầu để che chênh lệch.

## 14. Ngoại lệ nghiệp vụ

| Ngoại lệ | Kiểm tra cần thực hiện | Kết quả cần bảo đảm |
|---|---|---|
| Số dư đúng bằng ngưỡng bậc | Quy tắc đóng/mở khoảng và cách xử lý bằng ngưỡng. | Chọn đúng một bậc, không có khoảng trống hoặc chồng lấn. |
| Số dư dao động quanh ngưỡng trong ngày | Cơ sở số dư cuối ngày, nội ngày hay bình quân. | Chỉ đổi bậc theo đúng thời điểm đo; không thay đổi theo số dư hiển thị tức thời nếu không quy định. |
| Số dư bình quân tháng chưa chốt | Kỳ đánh giá và ngày xác định bậc. | Không chốt mức lãi của kỳ dựa trên dữ liệu chưa đủ. |
| Khoản giữ làm giảm số dư khả dụng | Điều khoản xác định số dư tính lãi và loại khoản giữ. | Không mặc định khoản giữ làm giảm gốc tính lãi. |
| Giao dịch ghi có có ngày giá trị lùi | Căn cứ, phê duyệt và các ngày bị ảnh hưởng. | Tính lại số dư/bậc/lãi cho đúng phạm vi; giữ lịch sử điều chỉnh. |
| Lãi suất cố định nhưng sản phẩm thay đổi bảng lãi | Phiên bản hợp đồng và ngày hiệu lực. | Giữ mức đã cam kết cho khoản đang hoạt động, trừ điều khoản cho phép thay đổi. |
| Lãi suất ưu đãi hết hạn | Thời gian ưu đãi, mức sau ưu đãi và thông báo. | Chuyển đúng mức từ ngày hiệu lực; không áp dụng hồi tố. |
| Khoản bổ sung có lãi suất khác gốc ban đầu | Ngày bổ sung, mức lãi và mô hình quản lý phần gốc. | Tính riêng phần gốc hoặc áp dụng quy tắc đã thỏa thuận; không đổi nhầm mức gốc cũ. |
| Rút tiền làm số dư xuống bậc thấp | Ngày giá trị ghi nợ và phương pháp áp dụng bậc. | Chỉ áp dụng mức mới từ thời điểm/kỳ theo hợp đồng. |
| Số dư vượt nhiều bậc | Ngưỡng và phương pháp toàn phần/lũy tiến. | Tính đúng tất cả phần hoặc mức lãi, không bỏ phần vượt. |
| Năm nhuận hoặc kỳ qua năm | Quy ước ngày và mẫu số ngày. | Dùng đúng Actual/365, Actual/360, Actual/Actual hoặc quy ước hợp đồng. |
| Gửi lại lệnh nộp tiền | Mã tham chiếu và bút toán nguồn/đích. | Không tăng gốc, đổi bậc hoặc tính lãi lần thứ hai. |
| Hai lệnh nộp độc lập cùng số tiền | Mã lệnh và xác nhận riêng. | Ghi nhận riêng nếu hợp lệ; có thể làm đổi bậc theo tổng số dư. |
| Giao dịch chưa rõ kết quả lúc chốt ngày | Trạng thái lệnh, bút toán và xác nhận thanh toán. | Đưa vào đối soát; không tự tính lãi theo kết quả chưa xác định. |

## 15. Ví dụ nghiệp vụ tổng hợp

### Ví dụ A: Lãi suất cố định trên khoản tiền gửi có kỳ hạn

Khách hàng gửi 200.000.000 đồng trong 12 tháng với lãi suất cố định 6%/năm, trả lãi cuối kỳ. Sau 4 tháng, ngân hàng thay bảng lãi suất dành cho khoản tiền gửi mở mới lên 6,5%/năm.

Khoản tiền gửi hiện hữu tiếp tục dùng 6%/năm nếu hợp đồng đã chốt cố định và không có điều khoản thay đổi. Bảng mới chỉ áp dụng cho khoản mở mới hoặc kỳ tái tục theo điều kiện. Không tính lại 4 tháng đã qua theo mức 6,5%.

### Ví dụ B: Bậc lãi áp dụng cho toàn bộ số dư

Sản phẩm quy định số dư cuối ngày đến 50 triệu hưởng 2%; trên 50 đến 100 triệu hưởng 3%; trên 100 triệu hưởng 4%, mức của bậc đạt được áp dụng cho toàn bộ số dư. Khách hàng có số dư tính lãi 49 triệu, sau đó nộp thêm 3 triệu có ngày giá trị hôm nay.

Nếu sản phẩm đánh giá cuối ngày, số dư 52 triệu thuộc bậc 2 và mức 3% áp dụng cho toàn bộ 52 triệu từ ngày đủ điều kiện. Ngày trước khi khoản nộp có hiệu lực vẫn dùng bậc 1. Không áp dụng mức 3% hồi tố cho ngày trước đó.

### Ví dụ C: Bậc lũy tiến từng phần

Với cùng ngưỡng nhưng phương pháp lũy tiến, số dư 120 triệu được chia thành 50 triệu ở 2%, 50 triệu ở 3% và 20 triệu ở 4%. Khi khách hàng rút 30 triệu làm số dư còn 90 triệu, phần gốc còn lại được phân bổ 50 triệu ở 2% và 40 triệu ở 3%; không áp dụng 3% cho toàn bộ 90 triệu nếu điều khoản quy định lũy tiến.

### Ví dụ D: Lệnh gửi tiền bị gửi lại

Khách hàng có số dư tính lãi 48 triệu và tạo lệnh nộp 5 triệu với mã `INT-501`. Bút toán ghi có đã hoàn tất nhưng ứng dụng không nhận phản hồi. Khách hàng gửi lại cùng mã. Ngân hàng trả kết quả lệnh gốc, số dư vẫn là 53 triệu và không tạo thêm phần gốc 5 triệu. Nếu khách hàng tạo lệnh mới `INT-502` và xác nhận riêng, đây là lần nộp thứ hai, số dư có thể thành 58 triệu sau khi giao dịch mới hoàn tất.

## 16. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận lãi suất cố định, bậc thang và theo số dư được áp dụng đúng. Mức lãi, ngưỡng, cơ sở số dư, ngày chốt và quy ước ngày cụ thể phải lấy từ phiên bản sản phẩm/hợp đồng có hiệu lực.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Mở khoản tiền gửi có lãi suất cố định. | Lưu đúng mức lãi, loại tiền, ngày bắt đầu/kết thúc hiệu lực, cơ sở số dư và quy ước ngày. |
| AC-02 | Ngân hàng thay bảng lãi suất cho khách hàng mới khi khoản cũ còn hiệu lực. | Khoản cũ tiếp tục dùng mức đã cam kết nếu hợp đồng không cho phép thay đổi. |
| AC-03 | Khoản tiền gửi tái tục. | Mức lãi kỳ mới được xác định theo điều khoản và bảng có hiệu lực tại đúng thời điểm. |
| AC-04 | Sản phẩm có bảng lãi suất bậc thang. | Ngưỡng, khoảng số dư, mức lãi và cách xử lý đúng bằng ngưỡng được xác định rõ, không chồng lấn/bỏ trống. |
| AC-05 | Bậc lãi áp dụng cho toàn bộ số dư. | Khi số dư đạt bậc, mức của bậc được áp dụng lên toàn bộ số dư đúng theo hợp đồng. |
| AC-06 | Bậc lãi áp dụng lũy tiến từng phần. | Mỗi phần số dư được tính theo mức của bậc tương ứng; tổng lãi bằng tổng lãi các phần. |
| AC-07 | Sản phẩm chọn bậc theo số dư cuối ngày. | Bậc được xác định từ số dư đủ điều kiện cuối ngày sau bút toán có ngày giá trị trong ngày. |
| AC-08 | Sản phẩm chọn bậc theo số dư bình quân tháng. | Số dư bình quân tính từ dữ liệu từng ngày; không thay bằng số dư cuối tháng. |
| AC-09 | Sản phẩm dùng số dư ngày chốt để chọn bậc kỳ sau. | Mức kỳ sau dựa trên số dư tại đúng ngày chốt và có ngày hiệu lực rõ ràng. |
| AC-10 | Số dư vượt hoặc giảm qua ngưỡng trong kỳ. | Bậc thay đổi đúng theo cơ sở đo và thời điểm hiệu lực; không áp dụng hồi tố trái điều khoản. |
| AC-11 | Tài khoản có khoản giữ làm số dư khả dụng khác số dư sổ cái. | Cơ sở tính lãi dùng đúng định nghĩa số dư đủ điều kiện; không mặc định dùng số dư khả dụng. |
| AC-12 | Khoản nộp có ngày hạch toán khác ngày giá trị. | Số dư tính lãi và bậc lãi thay đổi từ ngày giá trị theo hợp đồng. |
| AC-13 | Lãi suất ưu đãi kết thúc. | Mức sau ưu đãi áp dụng từ ngày đã công bố; lãi kỳ trước không bị thay đổi hồi tố. |
| AC-14 | Khoản bổ sung gốc có mức lãi khác gốc ban đầu. | Phần gốc và lãi suất được theo dõi đúng; không thay đổi nhầm mức lãi của gốc cũ. |
| AC-15 | Tính lãi trong năm nhuận hoặc kỳ qua năm. | Số ngày và mẫu số ngày theo đúng quy ước trong hợp đồng. |
| AC-16 | Gửi lại cùng mã lệnh nộp tiền sau timeout. | Chỉ một lần ghi nợ/ghi có; số dư và bậc lãi không bị tác động hai lần. |
| AC-17 | Hai lệnh nộp tiền độc lập cùng số tiền. | Cả hai được ghi nhận riêng nếu hợp lệ; số dư và bậc phản ánh cả hai theo ngày giá trị. |
| AC-18 | Tải cao có nhiều giao dịch cùng làm số dư qua ngưỡng. | Độ trễ p95/p99 đáp ứng mục tiêu; thứ tự bút toán, số dư và bậc lãi nhất quán. |
| AC-19 | Giao dịch chưa rõ kết quả tại thời điểm tính lãi/chốt ngày. | Được tra cứu và đưa vào đối soát; không giả định thành công/thất bại để tính lãi sai. |
| AC-20 | Đối soát cuối ngày lãi tiền gửi. | Khớp lệnh, bút toán, số dư từng ngày, cơ sở chọn bậc, mức lãi, số ngày và lãi đã tích lũy/ghi có. |

Một kết quả tính lãi chỉ được coi là đúng khi ngân hàng giải thích được mức lãi suất được chọn, căn cứ số dư và thời điểm đo, cách áp dụng toàn bộ hay lũy tiến, ngày giá trị của từng biến động, số ngày tính lãi và phiên bản điều khoản. Với lãi suất cố định, phải bảo toàn cam kết trong kỳ; với lãi suất bậc thang/theo số dư, phải áp dụng đúng ngưỡng và kỳ đánh giá. Mỗi lệnh nộp chỉ làm tăng gốc một lần, còn hai giao dịch độc lập hợp lệ phải được tính riêng theo ngày giá trị của chúng.
