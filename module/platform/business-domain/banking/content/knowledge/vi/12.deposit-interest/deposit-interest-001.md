# Cơ sở tính lãi theo sản phẩm và thỏa thuận

Lãi tiền gửi là khoản ngân hàng trả cho khách hàng theo số tiền đủ điều kiện tính lãi, mức lãi suất, thời gian duy trì tiền gửi và phương pháp tính đã công bố hoặc thỏa thuận trong sản phẩm. Cùng một số tiền gốc nhưng tài khoản thanh toán, tiền gửi tiết kiệm không kỳ hạn và tiền gửi có kỳ hạn có thể có cách xác định số dư tính lãi, kỳ tính, thời điểm trả lãi và cách xử lý khi rút trước hạn khác nhau.

Khi phân tích nghiệp vụ, phải xác định được **số dư nào được tính lãi, lãi suất nào áp dụng, số ngày được tính, quy tắc làm tròn, thời điểm ghi nhận và nơi nhận tiền lãi**. Không lấy số dư khả dụng thay cho số dư tính lãi một cách mặc định; khoản giữ chỗ hoặc phong tỏa có thể hạn chế quyền rút tiền nhưng không nhất thiết làm dừng tích lũy lãi. Điều kiện cụ thể phải theo hợp đồng, điều khoản sản phẩm và chính sách có hiệu lực.

## 1. Các thành phần cấu thành tiền lãi

Một khoản tính lãi thường có các thành phần sau:

| Thành phần | Ý nghĩa nghiệp vụ | Điều cần xác định |
|---|---|---|
| Số dư gốc tính lãi | Số tiền được dùng làm cơ sở tính lãi trong từng ngày hoặc từng giai đoạn | Số dư đầu ngày, cuối ngày, số dư thực tế sau hạch toán hay số dư theo một quy tắc riêng của sản phẩm |
| Lãi suất | Tỷ lệ lãi áp dụng cho số dư tính lãi | Lãi suất năm, lãi suất cố định hay thả nổi, mức lãi theo bậc hoặc theo số tiền |
| Kỳ tính lãi | Khoảng thời gian dùng để xác định số ngày tích lũy | Ngày bắt đầu, ngày kết thúc, cách tính ngày đầu/cuối và quy tắc ngày nghỉ |
| Cơ sở ngày trong năm | Mẫu số dùng để quy đổi lãi suất năm thành lãi theo ngày | 365, 366, Actual/Actual, 360 hoặc quy tắc được thỏa thuận |
| Phương pháp tính | Cách cộng lãi theo ngày, theo kỳ hoặc trên số dư thay đổi | Lãi đơn, lãi nhập gốc, số dư cuối ngày, số dư bình quân hoặc bậc lãi suất |
| Cách trả lãi | Cách ngân hàng thanh toán khoản lãi đã phát sinh | Trả hàng tháng, hàng quý, cuối kỳ, đầu kỳ hoặc nhập gốc/tái tục |
| Quy tắc làm tròn | Cách xử lý phần lẻ của tiền lãi | Độ chính xác trung gian, thời điểm làm tròn và đơn vị tiền tệ |
| Thuế và khấu trừ (nếu áp dụng) | Khoản phải khấu trừ theo quy định hoặc thỏa thuận | Lãi trước thuế, khoản khấu trừ, lãi thực nhận và chứng từ |

Mỗi thành phần phải được xác định theo đúng sản phẩm và phiên bản điều khoản áp dụng cho khoản tiền gửi. Không được lấy một cách tính chung cho mọi loại tài khoản nếu hợp đồng quy định khác nhau.

## 2. Công thức tính lãi cơ bản

Với khoản tiền gửi có số dư gốc không đổi trong suốt kỳ tính và áp dụng lãi đơn, công thức tổng quát là:

\[
I = P \times r \times \frac{d}{D}
\]

Trong đó:

- \(I\): tiền lãi trước các khoản khấu trừ.
- \(P\): số dư gốc đủ điều kiện tính lãi.
- \(r\): lãi suất năm ở dạng số thập phân; ví dụ 5%/năm thì \(r=0{,}05\).
- \(d\): số ngày được tính lãi theo quy tắc của sản phẩm.
- \(D\): cơ sở số ngày trong năm theo thỏa thuận, ví dụ 365 hoặc 366 ngày.

Ví dụ, khách hàng gửi 100.000.000 đồng với lãi suất cố định 5%/năm trong 90 ngày, áp dụng Actual/365 và lãi đơn:

\[
I = 100.000.000 \times 0{,}05 \times \frac{90}{365}
= 1.232.876{,}71\ \text{đồng}
\]

Nếu sản phẩm quy định làm tròn đến đồng tại thời điểm trả lãi, số tiền thực trả có thể là 1.232.877 đồng. Nếu hợp đồng quy định cách làm tròn hoặc độ chính xác trung gian khác, kết quả phải theo quy tắc đó. Không tự làm tròn từng ngày nếu hợp đồng yêu cầu cộng dồn số lẻ rồi mới làm tròn cuối kỳ.

### 2.1. Số dư thay đổi trong kỳ

Với tài khoản thanh toán hoặc tiết kiệm không kỳ hạn, số dư có thể thay đổi nhiều lần trong kỳ. Khi sản phẩm tính lãi theo số dư từng ngày, có thể biểu diễn:

\[
I = \sum_{i=1}^{n} B_i \times r_i \times \frac{d_i}{D_i}
\]

Trong đó \(B_i\) là số dư đủ điều kiện tính lãi trong giai đoạn \(i\), \(r_i\) là lãi suất áp dụng trong giai đoạn đó, \(d_i\) là số ngày của giai đoạn và \(D_i\) là cơ sở ngày tương ứng.

Ví dụ:

| Giai đoạn | Số dư tính lãi | Lãi suất năm | Số ngày | Cơ sở ngày |
|---|---:|---:|---:|---:|
| Ngày 1–10 | 50.000.000 đồng | 0,5% | 10 | 365 |
| Ngày 11–20 | 70.000.000 đồng | 0,5% | 10 | 365 |
| Ngày 21–30 | 40.000.000 đồng | 0,5% | 10 | 365 |

Tiền lãi kỳ này được tính bằng tổng lãi của ba giai đoạn. Việc tăng/giảm số dư phải lấy theo ngày giá trị và quy tắc xác định số dư tính lãi của sản phẩm, không nhất thiết theo thời điểm khách hàng nhìn thấy thông báo giao dịch.

## 3. Cơ sở ngày và quy tắc xác định kỳ tính

Lãi suất thường được công bố theo năm, nhưng tiền lãi có thể được tích lũy theo ngày. Vì vậy, cách xác định số ngày và mẫu số của năm ảnh hưởng trực tiếp đến số tiền lãi.

| Quy ước | Cách hiểu | Lưu ý nghiệp vụ |
|---|---|---|
| Actual/365 | Đếm số ngày thực tế trong kỳ, chia cho 365 | Nếu hợp đồng quy định mẫu số cố định 365, năm nhuận vẫn có thể dùng 365. |
| Actual/366 | Đếm ngày thực tế, chia cho 366 trong năm nhuận theo quy tắc sản phẩm | Chỉ áp dụng khi điều khoản quy định rõ. |
| Actual/Actual | Đếm ngày thực tế và chia theo số ngày thực tế của năm tương ứng | Kỳ đi qua hai năm có thể phải tách thành các đoạn theo từng năm. |
| 30/360 | Quy đổi tháng và năm theo quy ước 30 ngày/tháng, 360 ngày/năm | Cần quy định cách xử lý ngày cuối tháng và ngày 29/30/31. |

Ngân hàng cần quy định rõ ngày bắt đầu và ngày kết thúc có được tính hay không. Ví dụ, khoản tiền gửi bắt đầu tính lãi từ ngày nhận tiền và kết thúc tại ngày đáo hạn có thể dùng quy tắc tính ngày đầu, không tính ngày cuối; sản phẩm khác có thể quy định cách khác. Không suy luận cách đếm ngày chỉ từ ngày ghi trên màn hình.

Các tình huống cần được định nghĩa cụ thể:

- Tiền gửi được ghi Có vào ngày làm việc, ngày nghỉ hoặc ngày lễ.
- Ngày đáo hạn rơi vào ngày nghỉ và việc chi trả được chuyển sang ngày làm việc kế tiếp.
- Khách hàng nộp thêm hoặc rút một phần trong ngày; số dư nào có hiệu lực cho ngày tính lãi.
- Lệnh chuyển tiền có ngày giao dịch, ngày hạch toán và ngày giá trị khác nhau.
- Khoản tiền bị trả lại, đảo hoặc điều chỉnh sau ngày chốt lãi.
- Kỳ tính đi qua năm nhuận hoặc thời điểm thay đổi lãi suất.

Ngày giao dịch, ngày hạch toán và ngày giá trị là các mốc khác nhau. Ngày giá trị có thể quyết định thời điểm bắt đầu hoặc kết thúc tính lãi theo sản phẩm; ngày hạch toán phản ánh thời điểm bút toán được ghi nhận. Nếu cần điều chỉnh lãi do ngày giá trị được xác định lại, phải tạo bút toán điều chỉnh có tham chiếu và lưu lý do, không sửa số dư gốc hoặc xóa lịch sử.

## 4. Xác định số dư gốc đủ điều kiện tính lãi

Số dư tính lãi phụ thuộc loại sản phẩm và thỏa thuận. Một số quy tắc thường gặp:

- **Số dư cuối ngày:** dùng số dư đủ điều kiện tại thời điểm chốt ngày theo quy định sản phẩm.
- **Số dư bình quân:** lấy tổng số dư theo ngày chia cho số ngày của kỳ, nếu sản phẩm quy định cách này.
- **Số tiền gốc cố định:** dùng số tiền gửi ban đầu trong toàn bộ kỳ hạn, trừ trường hợp rút trước hạn, rút một phần hoặc thay đổi gốc được phép.
- **Số dư theo từng khoản tiền gửi:** mỗi lần gửi hoặc mỗi chứng nhận tiền gửi có ngày bắt đầu, lãi suất và kỳ hạn riêng.

Không mặc định số dư khả dụng là số dư tính lãi. Ví dụ, tài khoản có số dư ghi sổ 20 triệu đồng và bị giữ chỗ 5 triệu đồng cho một lệnh chuyển tiền. Nếu điều khoản quy định tính lãi trên số dư ghi sổ đủ điều kiện, số dư tính lãi có thể vẫn là 20 triệu đồng trong ngày đó dù số dư có thể sử dụng chỉ còn 15 triệu đồng. Nếu sản phẩm quy định loại trừ khoản tiền bị phong tỏa hoặc khoản giữ chỗ khỏi cơ sở tính lãi, phải áp dụng đúng quy tắc đó.

Đối với tiền gửi có kỳ hạn, gốc tính lãi thường là số tiền được xác nhận đã nhận và ghi nhận theo hợp đồng. Một yêu cầu mở tiền gửi chưa được cấp vốn không tạo ra tiền gốc để tính lãi. Nếu tiền được trích từ tài khoản thanh toán nhưng giao dịch cấp vốn chưa hoàn tất, phải xác định trạng thái nguồn tiền và thời điểm hiệu lực trước khi tính lãi.

Đối với tài khoản có nhiều loại tiền, lãi được tính riêng theo từng đồng tiền và điều khoản tương ứng. Không cộng gộp VND và ngoại tệ để tính lãi theo một lãi suất hoặc một cơ sở ngày chung nếu sản phẩm không quy định như vậy.

## 5. Cơ sở tính lãi theo từng loại sản phẩm

### 5.1. Tài khoản thanh toán và tiền gửi không kỳ hạn

Lãi tiền gửi không kỳ hạn thường dựa trên số dư đủ điều kiện theo ngày và lãi suất không kỳ hạn đang có hiệu lực. Tùy sản phẩm, ngân hàng có thể tính trên số dư cuối ngày, số dư thấp nhất trong ngày hoặc một cơ sở khác được công bố.

Khi có biến động trong ngày, cần xác định:

- Giao dịch nào đã được hạch toán và có ngày giá trị trong ngày.
- Giao dịch ghi Nợ/Ghi Có nào bị đảo hoặc trả lại.
- Khoản giữ chỗ, phong tỏa có được loại khỏi số dư tính lãi không.
- Lãi được cộng dồn hàng ngày nhưng trả vào cuối tháng, cuối quý hay thời điểm khác.
- Tài khoản đóng giữa kỳ được tính và thanh toán lãi còn lại như thế nào.

Ví dụ, khách hàng có 50 triệu đồng đầu ngày, nộp thêm 20 triệu đồng được ghi Có với ngày giá trị trong ngày 15 và rút 10 triệu đồng với ngày giá trị ngày 25. Nếu sản phẩm tính lãi trên số dư cuối ngày, số dư tính lãi có thể được chia thành các giai đoạn 50 triệu, 70 triệu và 60 triệu theo ngày hiệu lực. Cách tính cụ thể phải căn cứ quy tắc ngày giá trị và thời điểm chốt số dư.

### 5.2. Tiền gửi tiết kiệm hoặc tiền gửi có kỳ hạn

Với khoản tiền gửi có kỳ hạn, số tiền gốc, kỳ hạn, lãi suất, ngày gửi, ngày đáo hạn và phương thức trả lãi phải được xác định khi khách hàng xác nhận giao dịch. Lãi suất có thể cố định trong toàn kỳ hoặc thay đổi theo điều khoản đặc thù được thỏa thuận.

Thông tin tối thiểu của một khoản tiền gửi:

| Trường thông tin | Ý nghĩa |
|---|---|
| Mã khoản tiền gửi/chứng nhận | Định danh duy nhất của khoản tiền gửi |
| Số tiền gốc | Số tiền đã được nhận và ghi nhận theo hợp đồng |
| Đồng tiền | Đồng tiền của khoản gốc và lãi |
| Ngày hiệu lực/ngày bắt đầu tính lãi | Mốc bắt đầu tích lũy lãi |
| Ngày đáo hạn | Mốc kết thúc kỳ hạn theo hợp đồng |
| Kỳ hạn | Số ngày/tháng hoặc kỳ hạn được thỏa thuận |
| Lãi suất và loại lãi suất | Cố định, thả nổi hoặc theo bậc |
| Cơ sở ngày và phương pháp | Actual/365, Actual/Actual, 30/360, lãi đơn hoặc quy tắc khác |
| Kỳ trả lãi | Định kỳ hay cuối kỳ |
| Chỉ thị đáo hạn | Tái tục gốc, tái tục cả gốc và lãi, hoặc chuyển gốc/lãi về tài khoản nhận |
| Điều kiện rút trước hạn | Cách tính lãi, phần gốc được rút và phí nếu có |

Nếu lãi trả định kỳ, phải xác định khoản lãi đã trả có được nhập vào gốc hay được chuyển ra tài khoản khác. Không tự cộng lãi đã trả vào gốc để tính lãi kép nếu hợp đồng không cho phép. Nếu lãi nhập gốc theo kỳ, số gốc tính lãi của kỳ sau tăng theo số lãi được vốn hóa và bút toán nhập gốc phải được ghi nhận.

### 5.3. Tiền gửi có lãi suất theo bậc

Sản phẩm có thể áp dụng lãi suất khác nhau theo số tiền gửi, kỳ hạn, phân khúc hoặc điều kiện duy trì. Cần phân biệt:

- **Lãi suất theo bậc lũy tiến:** mỗi phần số dư trong một khoảng được hưởng mức lãi suất tương ứng.
- **Lãi suất theo ngưỡng toàn bộ số dư:** khi số dư đạt một ngưỡng, toàn bộ số dư có thể được áp dụng mức lãi suất của ngưỡng đó.
- **Lãi suất theo gói hoặc điều kiện:** mức lãi suất chỉ áp dụng khi khách hàng đáp ứng điều kiện về số dư, kênh, gói dịch vụ hoặc thời gian duy trì.

Ví dụ minh họa: chính sách quy định 3%/năm cho 100 triệu đồng đầu tiên và 4%/năm cho phần vượt 100 triệu đồng. Nếu đây là bậc lũy tiến và số dư tính lãi là 150 triệu đồng, 100 triệu đầu được tính 3%, 50 triệu còn lại tính 4%. Nếu sản phẩm quy định mức 4% áp dụng cho toàn bộ số dư khi đạt ngưỡng 100 triệu, kết quả sẽ khác. Điều khoản phải nói rõ cách áp dụng; không suy luận từ bảng lãi suất chỉ có các mốc số tiền.

### 5.4. Lãi suất cố định và lãi suất thay đổi

Lãi suất cố định giữ nguyên trong khoảng thời gian được thỏa thuận. Lãi suất thay đổi có thể được điều chỉnh theo kỳ tham chiếu, thông báo của ngân hàng hoặc điều kiện hợp đồng. Với lãi suất thay đổi, kỳ tính phải được chia thành các giai đoạn có hiệu lực khác nhau.

Ví dụ khoản tiền gửi có gốc 200 triệu đồng, lãi suất 4,5%/năm trong 30 ngày đầu và 5%/năm trong 60 ngày tiếp theo. Nếu áp dụng Actual/365 và lãi đơn:

\[
I = 200.000.000 \times 0{,}045 \times \frac{30}{365}
+ 200.000.000 \times 0{,}05 \times \frac{60}{365}
\]

Không áp dụng lãi suất mới cho các ngày trước ngày hiệu lực nếu hợp đồng không cho phép hồi tố. Mỗi lần đổi lãi suất phải lưu mức cũ, mức mới, ngày hiệu lực, căn cứ, thông báo và người phê duyệt.

## 6. Lãi đơn, lãi nhập gốc và lãi trả định kỳ

Lãi đơn được tính trên số tiền gốc đủ điều kiện trong kỳ. Lãi nhập gốc (vốn hóa) xảy ra khi khoản lãi đã phát sinh được cộng vào gốc theo điều khoản, sau đó có thể tiếp tục sinh lãi trong kỳ tiếp theo.

| Cách trả lãi | Cách xử lý | Ảnh hưởng số dư |
|---|---|---|
| Trả lãi cuối kỳ | Lãi tích lũy trong kỳ và thanh toán tại ngày đáo hạn | Gốc không tăng trong kỳ nếu không có vốn hóa; khoản lãi phải trả tăng dần theo thời gian. |
| Trả lãi hàng tháng/quý | Lãi của từng kỳ được thanh toán vào tài khoản nhận hoặc theo cách đã thỏa thuận | Tài khoản nhận tăng khi ghi Có; gốc tiền gửi không thay đổi nếu lãi không nhập gốc. |
| Trả lãi đầu kỳ | Lãi được trả trước theo điều khoản | Cần xác định số tiền thực gửi, số tiền khách hàng nhận và cách tính khi tất toán trước hạn. |
| Nhập lãi vào gốc | Lãi được vốn hóa vào gốc vào thời điểm quy định | Gốc tính lãi kỳ tiếp theo tăng; phải có bút toán chuyển lãi phải trả thành tiền gửi gốc. |
| Tái tục cả gốc và lãi | Khi đáo hạn, gốc và lãi đủ điều kiện được mở thành khoản tiền gửi mới | Khoản mới có mã, kỳ hạn, lãi suất và ngày bắt đầu riêng; không sửa khoản cũ. |
| Tái tục gốc, trả lãi | Chỉ gốc được chuyển sang kỳ hạn mới; lãi được chuyển về tài khoản nhận | Gốc mới giữ theo số tiền gốc cũ; lãi được ghi Có riêng. |

Ví dụ, khách hàng gửi 100 triệu đồng trong 6 tháng, lãi suất 5%/năm, lãi đơn, Actual/365 và trả lãi cuối kỳ. Nếu kỳ tính có 180 ngày:

\[
I = 100.000.000 \times 0{,}05 \times \frac{180}{365}
= 2.465.753{,}42\ \text{đồng}
\]

Nếu khách hàng chọn tái tục cả gốc và lãi, khoản tiền gửi mới có thể bắt đầu với số tiền gốc bằng 102.465.753 đồng sau khi làm tròn theo điều khoản. Nếu chọn tái tục gốc, khoản mới bắt đầu với 100 triệu đồng và khoản lãi được chuyển vào tài khoản nhận. Hai cách này tạo số dư và cơ sở tính lãi kỳ tiếp theo khác nhau.

## 7. Ghi nhận lãi phải trả và bút toán thanh toán

Lãi tích lũy trong kỳ, lãi đã đến hạn và lãi đã trả là các trạng thái khác nhau. Ngân hàng cần quản lý khoản lãi phải trả để không chỉ ghi nhận chi phí tại ngày thanh toán, làm sai lệch kết quả theo kỳ.

Ví dụ về cách hạch toán khái quát:

### 7.1. Trích trước lãi phải trả

Khi ghi nhận chi phí lãi đã phát sinh nhưng chưa thanh toán:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Chi phí lãi tiền gửi | 500.000 | |
| Lãi phải trả khách hàng | | 500.000 |

Bút toán này ghi nhận chi phí lãi và nghĩa vụ phải trả của ngân hàng. Nó không nhất thiết làm tăng ngay số dư có thể sử dụng trong tài khoản thanh toán của khách hàng.

### 7.2. Thanh toán lãi vào tài khoản khách hàng

Khi đến kỳ trả lãi và chuyển 500.000 đồng vào tài khoản thanh toán:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Lãi phải trả khách hàng | 500.000 | |
| Tiền gửi thanh toán của khách hàng | | 500.000 |

Số dư tài khoản nhận tăng khi bút toán ghi Có hoàn tất. Nếu lãi được trả bằng tiền mặt hoặc chuyển sang ngân hàng khác, tài khoản đối ứng sẽ theo phương thức chi trả thực tế.

### 7.3. Nhập lãi vào gốc tiền gửi

Khi hợp đồng cho phép vốn hóa lãi vào gốc:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Lãi phải trả khách hàng | 500.000 | |
| Tiền gửi có kỳ hạn | | 500.000 |

Khoản tiền gửi gốc tăng 500.000 đồng kể từ thời điểm vốn hóa theo hợp đồng. Kỳ tính tiếp theo phải dùng số gốc mới từ ngày hiệu lực tương ứng.

Các tài khoản kế toán cụ thể có thể khác theo sơ đồ tài khoản và chính sách kế toán của từng ngân hàng. Bản chất cần bảo đảm là chi phí lãi, nghĩa vụ lãi phải trả, tiền gửi gốc và khoản thanh toán được phân biệt, bút toán cân đối và truy vết được đến hợp đồng.

## 8. Rút trước hạn và rút một phần

Rút trước hạn làm thay đổi thời gian duy trì tiền gửi và có thể làm thay đổi mức lãi suất được hưởng. Điều khoản sản phẩm phải quy định rõ khách hàng được rút toàn bộ hay một phần, số tiền tối thiểu còn lại, cách tính lãi trên phần rút và phần còn duy trì, cũng như phí hoặc điều kiện liên quan.

Các trường hợp thường gặp:

| Trường hợp | Cơ sở xử lý lãi | Tác động nghiệp vụ |
|---|---|---|
| Tất toán toàn bộ trước hạn | Tính lại lãi theo mức áp dụng cho rút trước hạn hoặc quy tắc hợp đồng | Đóng khoản tiền gửi, trả gốc và lãi được hưởng; điều chỉnh phần lãi đã trích trước nếu cần. |
| Rút một phần được phép | Tính lãi riêng cho phần rút và phần gốc còn lại theo điều khoản | Giảm gốc đúng phần rút; phần còn lại tiếp tục kỳ hạn hoặc được chuyển sang sản phẩm khác nếu thỏa thuận. |
| Rút một phần không được sản phẩm cho phép | Có thể phải tất toán toàn bộ hoặc chuyển sang cơ chế khác theo hợp đồng | Không tự tạo một khoản rút từng phần nếu điều khoản không cho phép. |
| Tất toán sau ngày đáo hạn | Áp dụng lãi suất trong hạn và cách xử lý giai đoạn sau đáo hạn theo điều khoản | Xác định khoản tiền đã tái tục hay đang chờ thanh toán; không tự dùng lãi suất cũ vô thời hạn. |

Ví dụ, khách hàng gửi 100 triệu đồng kỳ hạn 6 tháng với lãi suất 5%/năm. Sau 3 tháng, khách hàng tất toán trước hạn. Nếu điều khoản quy định phần rút trước hạn được hưởng lãi suất không kỳ hạn 0,2%/năm, ngân hàng phải tính lại lãi trên số ngày thực tế theo mức 0,2% hoặc quy tắc cụ thể của hợp đồng, sau đó đối chiếu với lãi đã trả/trích trước. Không được trả lãi 5% cho đủ 6 tháng khi khách hàng đã rút trước hạn.

Nếu lãi đã được trả định kỳ trước đó, phải xác định hợp đồng cho phép giữ nguyên khoản lãi đã trả hay phải thu hồi/khấu trừ khi tất toán trước hạn. Mọi khoản khấu trừ cần có căn cứ và hiển thị trên chứng từ tất toán; không tự ghi giảm gốc để thu hồi lãi nếu hợp đồng quy định xử lý bằng khoản phải thu hoặc phương thức khác.

## 9. Đáo hạn, tái tục và chuyển tiền lãi

Đến ngày đáo hạn, ngân hàng phải áp dụng đúng chỉ thị của khách hàng đã được xác nhận. Chỉ thị có thể là:

- Tái tục cả gốc và lãi.
- Tái tục gốc, chuyển lãi về tài khoản nhận.
- Tất toán cả gốc và lãi về tài khoản nhận.
- Chờ khách hàng chỉ thị, nếu sản phẩm cho phép.

Trước khi thực hiện, kiểm tra khoản tiền gửi có bị phong tỏa, cầm cố, tranh chấp hoặc có chỉ thị thay đổi hợp lệ không; tài khoản nhận còn hoạt động và được phép ghi Có không; chỉ thị tái tục có còn hiệu lực không; lãi đã được tính đến đúng ngày đáo hạn chưa.

Ví dụ, khoản tiền gửi có gốc 100 triệu đồng và lãi đến hạn 2,5 triệu đồng. Nếu tái tục cả gốc và lãi, khoản tiền gửi mới có gốc 102,5 triệu đồng theo quy tắc làm tròn. Nếu tái tục gốc, 100 triệu đồng được chuyển sang khoản mới và 2,5 triệu đồng được ghi Có vào tài khoản nhận. Nếu tài khoản nhận bị chặn ghi Có, ngân hàng xử lý khoản lãi theo quy trình chờ phù hợp; không tự đổi chỉ thị thành tái tục cả gốc và lãi.

Khi tái tục, cần tạo quan hệ giữa hợp đồng cũ và hợp đồng mới, lưu kỳ hạn, lãi suất, phương thức trả lãi và ngày hiệu lực mới. Không sửa ngày đáo hạn của khoản cũ để che mất lịch sử tái tục.

## 10. Phong tỏa, cầm cố và hạn chế có ảnh hưởng đến lãi

Phong tỏa hoặc cầm cố tiền gửi có thể hạn chế quyền rút tiền nhưng không mặc nhiên dừng tính lãi. Ngân hàng phải phân biệt quyền sử dụng tiền, quyền định đoạt và nghĩa vụ trả lãi theo hợp đồng.

| Tình huống | Cách xác định lãi |
|---|---|
| Tài khoản thanh toán bị giữ chỗ một phần | Xác định sản phẩm tính lãi trên số dư ghi sổ hay số dư sau giữ chỗ; không tự lấy số dư khả dụng làm cơ sở. |
| Tiền gửi bị phong tỏa | Tiếp tục hoặc điều chỉnh tích lũy lãi theo điều khoản và căn cứ phong tỏa; không suy ra phong tỏa đồng nghĩa ngừng trả lãi. |
| Tiền gửi có kỳ hạn được cầm cố bảo đảm khoản vay | Lãi tiền gửi tiếp tục theo hợp đồng tiền gửi nếu không có điều khoản thay đổi; nghĩa vụ trả nợ và quyền xử lý tài sản bảo đảm được quản lý riêng. |
| Một phần gốc bị xử lý để thu hồi nghĩa vụ | Xác định ngày và số tiền gốc được xử lý, lãi tích lũy đến thời điểm đó và cách xử lý phần còn lại theo hợp đồng/quyết định. |
| Tài khoản nhận lãi bị hạn chế | Tính lãi theo khoản tiền gửi; xử lý khoản lãi đến hạn theo quy trình nhận tiền bị hạn chế, không tự chuyển sang tài khoản khác. |

Nếu tiền gửi được dùng làm tài sản bảo đảm, ngân hàng cần lưu mã hợp đồng bảo đảm, số tiền gốc bị ràng buộc, phạm vi quyền xử lý và điều kiện giải tỏa. Khi xử lý tài sản để thu nợ, phải tách số tiền gốc, lãi tiền gửi, dư nợ vay, lãi vay, phí và các khoản được phép khấu trừ. Không lấy toàn bộ lãi tiền gửi để bù nợ nếu căn cứ chỉ cho phép xử lý một phần.

## 11. Điều chỉnh lãi và xử lý sai lệch

Sai lệch lãi có thể do sai số dư tính lãi, ngày giá trị, lãi suất, cơ sở ngày, quy tắc làm tròn, chỉ thị trả lãi hoặc trạng thái giao dịch. Khi phát hiện sai, ngân hàng cần xác định kỳ bị ảnh hưởng, số tiền đúng, số tiền đã ghi nhận và số tiền chênh lệch.

| Nguyên nhân | Kiểm tra | Cách xử lý |
|---|---|---|
| Sai số dư gốc | Đối chiếu bút toán gốc, ngày giá trị và khoản tiền bị giữ/phong tỏa | Tính lại lãi trên cơ sở đúng; lập điều chỉnh có tham chiếu. |
| Sai lãi suất | Đối chiếu biểu lãi suất, phiên bản, ngày hiệu lực và phê duyệt | Chia kỳ theo từng mức lãi đúng; điều chỉnh phần chênh lệch. |
| Sai số ngày | Kiểm tra quy tắc ngày đầu/cuối, ngày nghỉ, ngày đáo hạn và năm nhuận | Tính lại theo quy ước hợp đồng; lưu ngày và số ngày đã dùng. |
| Sai quy tắc làm tròn | Kiểm tra làm tròn từng ngày hay cuối kỳ, số chữ số trung gian | Tính lại theo quy tắc đã thỏa thuận; không sửa thủ công số tiền cuối mà thiếu căn cứ. |
| Trả lãi trùng | Tra cứu mã kỳ trả lãi, mã bút toán và chỉ thị thanh toán | Không thanh toán lần hai; nếu đã trả trùng, xử lý khoản thu hồi theo căn cứ và phê duyệt. |
| Trả lãi thiếu hoặc thất bại | Kiểm tra bút toán phải trả, tài khoản nhận và trạng thái chuyển tiền | Tiếp tục thanh toán hoặc tra soát theo mã gốc; không tạo khoản trả mới nếu khoản cũ đã thành công. |
| Tái tục sai chỉ thị | Đối chiếu xác nhận của khách hàng và điều khoản tại ngày đáo hạn | Sửa theo quy trình có phê duyệt, bảo toàn hợp đồng cũ và lịch sử phát sinh. |

Nếu lãi đã được ghi Có và cần giảm do tính sai, không xóa bút toán gốc. Phải tạo bút toán điều chỉnh/thu hồi có căn cứ, xác định rõ số tiền khách hàng phải hoàn trả hoặc khoản ngân hàng phải trả thêm. Nếu chưa thể thu hồi ngay, theo dõi khoản phải thu hoặc khoản chờ theo chính sách kế toán được duyệt.

## 12. Tải cao, độ trễ và tính đúng của tiền lãi

Các thời điểm cuối tháng, cuối quý, cuối năm và ngày đáo hạn thường có nhiều khoản tính lãi hoặc tái tục cùng lúc. Ngân hàng cần quy định chỉ tiêu thời gian cho việc tính lãi, phê duyệt ngoại lệ, ghi sổ và trả lãi; theo dõi p95 và p99 theo loại sản phẩm và kênh.

Các yêu cầu nghiệp vụ quan trọng:

- Mỗi khoản tiền gửi chỉ có một kết quả tính lãi cho cùng một kỳ và phiên bản điều khoản.
- Thay đổi số dư hoặc lãi suất phải được áp dụng theo ngày giá trị/ngày hiệu lực, không áp dụng lặp hoặc hồi tố ngoài căn cứ.
- Tái gửi yêu cầu trả lãi hoặc tái tục cùng mã chỉ trả kết quả của yêu cầu gốc; không ghi Có lãi hoặc tạo hợp đồng mới lần hai.
- Hai khoản tiền gửi độc lập cùng khách hàng phải tính lãi riêng theo từng gốc, kỳ hạn, lãi suất và thỏa thuận.
- Số lãi phải trả, số lãi đã trả, số lãi vốn hóa và số lãi còn chờ phải đối chiếu được.
- Nếu giao dịch ghi Có tiền lãi hoặc tái tục chưa rõ kết quả, không tạo khoản thanh toán/tái tục mới trước khi tra cứu trạng thái gốc.
- Số dư tiền gửi sau vốn hóa hoặc tái tục phải khớp bút toán và trở thành cơ sở tính lãi mới từ đúng thời điểm hiệu lực.

Phản hồi “đã nhận yêu cầu tính lãi” không đồng nghĩa lãi đã được ghi Có. Nếu hệ thống chậm hoặc gián đoạn sau khi đã tạo bút toán, nhân viên phải tra cứu theo mã kỳ tính hoặc mã thanh toán gốc, kiểm tra sổ cái và trạng thái tài khoản nhận. Không ghi Có lần hai để khắc phục việc thiếu phản hồi.

## 13. Đối soát lãi tiền gửi cuối kỳ

Đối soát cần kiểm tra cả phép tính, nghĩa vụ lãi và dòng tiền thực trả. Các nội dung tối thiểu:

1. Danh sách khoản tiền gửi đủ điều kiện tính lãi trong kỳ, theo mã khoản gửi và đồng tiền.
2. Số dư gốc tính lãi từng ngày hoặc từng giai đoạn, bao gồm các biến động có ngày giá trị.
3. Lãi suất, phiên bản biểu lãi, ngày bắt đầu và ngày kết thúc hiệu lực.
4. Cơ sở ngày, số ngày thực tế, quy tắc ngày đầu/cuối và cách xử lý năm nhuận.
5. Tiền lãi tính được, quy tắc làm tròn, thuế/khấu trừ nếu áp dụng và số tiền thực nhận.
6. Lãi đã trích trước, lãi đã thanh toán, lãi nhập gốc và lãi còn phải trả.
7. Bút toán chi phí lãi, lãi phải trả, tiền gửi khách hàng và tài khoản thanh toán đối ứng.
8. Các khoản rút trước hạn, tất toán, tái tục, phong tỏa, cầm cố và ngoại lệ đang chờ.
9. Các yêu cầu tính lãi hoặc thanh toán chưa rõ kết quả, mã tham chiếu và người phụ trách.

Nếu tổng lãi trong hệ thống sản phẩm khác với sổ cái, phải xác định chênh lệch đến từng khoản tiền gửi và từng bút toán. Nếu lãi đã được tính nhưng chưa ghi Có, khoản đó phải nằm trong nghĩa vụ lãi phải trả hoặc trạng thái chờ theo sơ đồ kế toán. Nếu ghi Có đã thành công nhưng phản hồi bị mất, trả trạng thái giao dịch gốc và không ghi Có thêm.

Mọi điều chỉnh phải có số tiền trước/sau, kỳ tính bị ảnh hưởng, lý do, công thức hoặc quy tắc dùng lại, người lập, người duyệt và bút toán tham chiếu. Không sửa số dư gốc hoặc tổng chi phí lãi thủ công để ép báo cáo khớp.

## 14. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| DI-01 | Tiền gửi 100 triệu đồng, lãi suất 5%/năm, 90 ngày, Actual/365, lãi đơn | Tiền lãi trước làm tròn là 1.232.876,71 đồng; kết quả cuối theo quy tắc làm tròn sản phẩm. |
| DI-02 | Khoản tiền gửi có ngày hiệu lực và ngày đáo hạn được xác định | Số ngày tính lãi tuân thủ quy tắc bao gồm/loại trừ ngày đầu và ngày cuối đã thỏa thuận. |
| DI-03 | Kỳ tính lãi đi qua năm nhuận | Mẫu số 365, 366 hoặc Actual/Actual được áp dụng đúng theo điều khoản; không tự đổi cơ sở ngày. |
| DI-04 | Tài khoản không kỳ hạn thay đổi số dư giữa kỳ | Lãi được tính theo số dư và ngày giá trị của từng giai đoạn, không dùng một số dư cuối kỳ cho toàn kỳ nếu sản phẩm không quy định. |
| DI-05 | Tài khoản có khoản giữ chỗ hoặc phong tỏa | Cơ sở tính lãi được xác định theo điều khoản; không tự động thay số dư tính lãi bằng số dư khả dụng. |
| DI-06 | Lãi suất thay đổi giữa kỳ | Kỳ được chia theo ngày hiệu lực; mỗi giai đoạn dùng đúng mức lãi suất đã được phê duyệt. |
| DI-07 | Sản phẩm áp dụng lãi suất bậc | Phân biệt bậc lũy tiến và lãi suất áp dụng cho toàn bộ số dư theo ngưỡng; kết quả khớp điều khoản. |
| DI-08 | Khách hàng chọn trả lãi định kỳ vào tài khoản thanh toán | Lãi được ghi Có đúng kỳ, đúng tài khoản nhận; gốc tiền gửi không tăng nếu không có vốn hóa. |
| DI-09 | Khách hàng chọn nhập lãi vào gốc | Bút toán chuyển lãi phải trả vào tiền gửi gốc được ghi nhận; gốc mới là cơ sở tính lãi từ ngày hiệu lực. |
| DI-10 | Khách hàng tất toán trước hạn | Lãi được tính lại theo quy tắc rút trước hạn; phần lãi đã trích/trả được đối chiếu và xử lý có căn cứ. |
| DI-11 | Khách hàng rút một phần nếu sản phẩm cho phép | Gốc giảm đúng phần rút; phần còn lại và lãi được tính theo quy tắc riêng của hợp đồng. |
| DI-12 | Đến đáo hạn, khách hàng chọn tái tục cả gốc và lãi | Khoản mới có gốc bằng gốc và lãi đủ điều kiện sau làm tròn; có mã hợp đồng mới và liên kết hợp đồng cũ. |
| DI-13 | Đến đáo hạn, khách hàng chọn tái tục gốc và nhận lãi | Gốc mới bằng gốc cũ; lãi được ghi Có đúng tài khoản nhận, không nhập gốc. |
| DI-14 | Tài khoản nhận lãi bị chặn ghi Có | Không tự đổi chỉ thị hoặc ghi Có sang tài khoản khác; khoản lãi được quản lý theo quy trình chờ phù hợp. |
| DI-15 | Tiền gửi bị cầm cố hoặc phong tỏa | Việc tính lãi tiếp tục hoặc thay đổi theo điều khoản và căn cứ; không mặc định phong tỏa làm dừng lãi. |
| DI-16 | Lãi được trích trước nhưng chưa đến kỳ trả | Chi phí lãi và lãi phải trả được ghi nhận; số dư khả dụng khách hàng chưa tăng trước khi thanh toán/ghi Có. |
| DI-17 | Lãi được thanh toán vào tài khoản khách hàng | Lãi phải trả giảm, tài khoản nhận ghi Có đúng một lần và bút toán cân đối. |
| DI-18 | Cùng mã yêu cầu trả lãi được gửi lại sau timeout | Tra cứu và trả trạng thái yêu cầu gốc; không thanh toán hoặc ghi Có lần hai. |
| DI-19 | Hai khoản tiền gửi độc lập của cùng khách hàng cùng đến hạn | Tính và thanh toán riêng theo từng mã khoản gửi, gốc, kỳ hạn và chỉ thị; không gộp sai điều kiện. |
| DI-20 | Đối soát cuối kỳ phát hiện chênh lệch lãi giữa hệ thống sản phẩm và sổ cái | Lập ngoại lệ theo khoản gửi, kỳ, số dư, lãi suất và bút toán; điều chỉnh có phê duyệt và tham chiếu, không sửa tay tổng số dư. |

Tính lãi tiền gửi đạt yêu cầu khi số dư gốc, lãi suất, ngày tính, cơ sở ngày, cách làm tròn và phương thức trả lãi đúng với thỏa thuận; lãi đã trích, đã trả, nhập gốc và còn phải trả được phân biệt; mọi biến động gốc và lãi truy vết được đến bút toán; và giao dịch tính lãi, thanh toán hoặc tái tục chưa rõ kết quả được đối soát theo mã gốc đến khi có kết luận.
