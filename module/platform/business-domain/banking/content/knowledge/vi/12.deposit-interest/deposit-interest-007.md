# Làm tròn tiền lãi và xử lý phần chênh lệch

Tiền lãi tiền gửi thường được tính từ số dư gốc, lãi suất, số ngày thực tế hoặc số ngày theo quy ước của sản phẩm. Kết quả phép tính có thể có nhiều chữ số thập phân, trong khi số tiền ghi Có cho khách hàng và bút toán kế toán phải tuân theo đơn vị tiền tệ và quy tắc làm tròn được áp dụng. Nếu ngân hàng làm tròn ở từng ngày nhưng hợp đồng quy định làm tròn ở cuối kỳ, tổng lãi có thể chênh lệch. Nếu chạy lại một kỳ tính lãi sau timeout mà không nhận diện lần chạy trước, ngân hàng còn có thể ghi nhận lãi hai lần.

Làm tròn tiền lãi là quy tắc chuyển kết quả tính toán có độ chính xác cao thành số tiền được ghi nhận hoặc thanh toán theo đơn vị tiền tệ. Phần chênh lệch là khoảng khác nhau giữa các kết quả do cách làm tròn, thời điểm làm tròn, cơ sở tính ngày, phân bổ lãi hoặc điều chỉnh nghiệp vụ. Không phải mọi chênh lệch đều là sai sót; nhưng mỗi khoản phải giải thích được từ hợp đồng, công thức, dữ liệu gốc và bút toán.

Bài học tập trung vào nghiệp vụ lãi tiền gửi: xác định độ chính xác, thời điểm làm tròn, trích trước và thanh toán lãi, xử lý phần dư, điều chỉnh và đối soát. Quy tắc cụ thể phải theo sản phẩm, đồng tiền, hợp đồng, quy định kế toán và pháp luật áp dụng; không có một phương pháp làm tròn duy nhất cho mọi ngân hàng.

## 1. Phân biệt số lãi tính toán, số lãi ghi nhận và số lãi trả khách hàng

Trong một kỳ tiền gửi, có thể tồn tại nhiều giá trị lãi khác nhau:

| Đại lượng | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Lãi tính toán chưa làm tròn | Kết quả từ gốc, lãi suất, số ngày và cơ sở tính lãi với độ chính xác đầy đủ | Dùng để kiểm tra và tính tiếp; không nhất thiết là số tiền có thể thanh toán |
| Lãi trích trước | Chi phí lãi và nghĩa vụ lãi được ghi nhận theo kỳ kế toán | Có thể được tích lũy theo ngày/tháng; phải đối chiếu với lãi cuối kỳ |
| Lãi đến hạn theo hợp đồng | Số lãi khách hàng được hưởng sau khi áp dụng công thức và quy tắc làm tròn của sản phẩm | Là căn cứ xác định nghĩa vụ phải trả |
| Thuế/khấu trừ (nếu có) | Khoản khấu trừ được tính trên cơ sở và theo quy tắc pháp luật áp dụng | Tách riêng khỏi lãi gộp; không coi là khoản làm tròn lãi |
| Lãi ròng trả khách hàng | Số tiền thực tế ghi Có sau các khoản khấu trừ hợp lệ | Là số tiền khách hàng nhận hoặc được nhập gốc |
| Phần chênh lệch làm tròn | Khoảng khác nhau giữa số trích trước, số tính lại và số đến hạn | Phải được xử lý theo chính sách kế toán, hợp đồng và quy trình điều chỉnh |

Ví dụ, hệ thống tính được lãi 410.958,9041 VND. Nếu sản phẩm quy định thanh toán đến đơn vị VND nguyên và làm tròn ở cuối kỳ theo quy tắc gần nhất, số lãi phải trả có thể là 410.959 VND. Số 410.958,9041 là giá trị tính toán; 410.959 mới là số tiền thanh toán theo giả định này. Nếu ngân hàng đã trích trước 410.970 VND do làm tròn từng ngày, phải xử lý chênh 11 VND trước hoặc tại thời điểm tất toán.

Không dùng số lãi hiển thị trên màn hình làm bằng chứng duy nhất. Hồ sơ phải lưu được giá trị gốc của phép tính, quy tắc làm tròn, số đã trích trước, số đến hạn, thuế/khấu trừ và số tiền thực trả.

## 2. Xác định quy tắc làm tròn áp dụng

Trước khi tính lãi, cần xác định rõ bốn nội dung: đơn vị tiền tệ và số chữ số thập phân được phép ghi nhận; phương pháp làm tròn; thời điểm thực hiện làm tròn; phạm vi cộng gộp trước khi làm tròn.

### 2.1. Đơn vị tiền tệ và độ chính xác

Mỗi đồng tiền có đơn vị nhỏ nhất được sử dụng trong thanh toán/kế toán. VND thường được thể hiện đến đơn vị đồng nguyên; một số ngoại tệ có đơn vị nhỏ hơn như cent. Tuy nhiên, quy tắc hiển thị, hạch toán và thanh toán phải căn cứ chính sách sản phẩm và quy định áp dụng.

Không nên dùng cùng một số chữ số thập phân cho mọi đồng tiền. Hồ sơ tính lãi cần lưu đồng tiền gốc, đồng tiền trả lãi (nếu khác), độ chính xác trung gian và độ chính xác cuối cùng. Nếu lãi được trả bằng đồng tiền khác với tiền gốc, phải có quy tắc quy đổi và làm tròn ngoại tệ riêng.

### 2.2. Các phương pháp làm tròn

Các phương pháp có thể gặp:

| Phương pháp | Quy tắc khái quát | Ví dụ làm tròn đến số nguyên |
|---|---|---|
| Gần nhất, nửa làm tròn lên (half up) | Chọn số gần nhất; trường hợp đúng nửa đơn vị làm tròn ra xa 0 | 12,4 → 12; 12,5 → 13 |
| Gần nhất, nửa về số chẵn (half even) | Chọn số gần nhất; trường hợp đúng nửa đơn vị chọn kết quả có chữ số cuối chẵn | 12,5 → 12; 13,5 → 14 |
| Cắt bỏ phần lẻ (truncate) | Bỏ phần vượt độ chính xác quy định | 12,9 → 12 |
| Làm tròn lên (ceiling) | Đẩy về đơn vị kế tiếp theo quy tắc áp dụng | 12,1 → 13 |

Các ví dụ trên chỉ minh họa phương pháp. Ngân hàng không tự chọn cách làm tròn có lợi cho mình hoặc khách hàng; phải dùng đúng quy tắc được quy định trong hợp đồng, biểu lãi suất, chính sách sản phẩm và quy định kế toán/pháp luật. Với khoản điều chỉnh âm, cần áp dụng quy tắc dấu nhất quán để không tạo thiên lệch khi cộng nhiều kỳ.

### 2.3. Thời điểm làm tròn

Một kết quả lãi có thể được làm tròn:

- Mỗi ngày khi tính lãi phát sinh.
- Mỗi tháng hoặc mỗi kỳ trả lãi.
- Cuối kỳ hạn khi xác định lãi đến hạn.
- Tại từng khoản tiền gửi/hợp đồng.
- Sau khi cộng gộp các cấu phần lãi đủ điều kiện theo hợp đồng.

Làm tròn từng ngày rồi cộng các ngày có thể khác làm tròn một lần ở cuối kỳ. Làm tròn từng khoản tiền gửi rồi cộng có thể khác cộng lãi chưa làm tròn của nhiều khoản rồi làm tròn một lần. Vì vậy, quy tắc phải nêu rõ cấp làm tròn: theo ngày, theo kỳ, theo hợp đồng, theo khách hàng hay theo tài khoản.

### 2.4. Độ chính xác trung gian

Hệ thống có thể giữ nhiều chữ số thập phân trong quá trình tính toán để tránh mất độ chính xác sớm. Khi thanh toán hoặc hạch toán, chuyển về độ chính xác được phép theo quy tắc. Cần lưu đủ dữ liệu để tái tính, không cắt phần lẻ ở một bước trung gian nếu hợp đồng chỉ yêu cầu làm tròn ở cuối kỳ.

Độ chính xác trung gian phải được thống nhất giữa các kênh và tác vụ cuối ngày. Nếu kênh trực tuyến tính lãi với 2 chữ số trung gian còn batch tính 6 chữ số, kết quả có thể lệch dù cùng gốc, lãi suất và số ngày.

## 3. Công thức tính lãi và vị trí áp dụng làm tròn

Một công thức khái quát cho tiền gửi lãi suất đơn:

\[
I_{\text{chưa làm tròn}} =
P \times r \times \frac{d}{B}
\]

Trong đó:

- \(P\): số tiền gốc được hưởng lãi trong khoảng tính.
- \(r\): lãi suất năm ở dạng thập phân.
- \(d\): số ngày tính lãi theo quy tắc sản phẩm.
- \(B\): cơ sở ngày trong năm, ví dụ 365, 366 hoặc 360 theo hợp đồng.

Kết quả thanh toán:

\[
I_{\text{đến hạn}} =
\operatorname{Round}(I_{\text{chưa làm tròn}}, q, m, s)
\]

Trong đó \(q\) là độ chính xác theo đồng tiền, \(m\) là phương pháp làm tròn, \(s\) là phạm vi/thời điểm làm tròn. Công thức cụ thể có thể khác với lãi suất bậc thang, lãi suất thay đổi, trả lãi định kỳ hoặc lãi nhập gốc.

Trước khi quy chênh lệch cho làm tròn, phải xác minh gốc, lãi suất, số ngày, ngày bắt đầu/kết thúc và mẫu số năm. Chênh lệch do dùng Actual/365 thay cho Actual/360, do sai ngày giá trị hoặc do áp dụng nhầm lãi suất là sai lệch nghiệp vụ, không phải sai số làm tròn.

## 4. Ví dụ: làm tròn mỗi ngày và làm tròn cuối kỳ

Giả sử khách hàng gửi 100.000.000 VND, lãi suất cố định 5%/năm, tính lãi cho 30 ngày theo Actual/365 Fixed. Bỏ qua thuế và các khoản khấu trừ để tập trung vào quy tắc làm tròn.

Lãi tính toán cho một ngày:

\[
100.000.000 \times 5\% \div 365
= 13.698,6301369\ldots\ \text{VND}
\]

Lãi chưa làm tròn cho 30 ngày:

\[
13.698,6301369\ldots \times 30
= 410.958,9041096\ldots\ \text{VND}
\]

Nếu làm tròn một lần ở cuối kỳ theo phương pháp gần nhất, nửa làm tròn lên đến đồng nguyên:

\[
I_{\text{cuối kỳ}} = 410.959\ \text{VND}
\]

Nếu làm tròn từng ngày trước khi cộng:

\[
13.699 \times 30 = 410.970\ \text{VND}
\]

Chênh lệch giữa hai phương pháp:

\[
410.970 - 410.959 = 11\ \text{VND}
\]

Chênh lệch 11 VND phát sinh do vị trí làm tròn khác nhau. Nếu hợp đồng quy định làm tròn cuối kỳ, ngân hàng phải trả 410.959 VND. Nếu ngân hàng đã trích trước 410.970 VND do làm tròn hằng ngày, phải điều chỉnh phần trích thừa 11 VND; không được tự tăng số lãi phải trả chỉ vì số đã trích trước cao hơn.

Nếu hợp đồng quy định làm tròn từng ngày, số lãi theo quy tắc đó có thể là 410.970 VND. Khi đó, không được dùng kết quả làm tròn cuối kỳ 410.959 VND để thay thế. Quy tắc hợp đồng quyết định kết quả.

## 5. Phạm vi làm tròn: từng khoản, từng kỳ hay gộp nhiều khoản

### 5.1. Làm tròn theo từng hợp đồng tiền gửi

Mỗi hợp đồng có gốc, kỳ hạn, lãi suất, ngày bắt đầu và ngày đến hạn riêng. Nếu điều khoản quy định tính lãi và làm tròn theo từng hợp đồng, ngân hàng phải tính riêng từng khoản, sau đó cộng các số tiền đã làm tròn khi khách hàng nhận nhiều khoản cùng lúc.

Ví dụ, khách hàng có hai khoản tiền gửi độc lập cùng gốc, lãi suất và kỳ hạn. Mỗi khoản có mã hợp đồng và nghĩa vụ lãi riêng. Không gộp chúng thành một khoản duy nhất chỉ vì cùng chủ tài khoản; việc gộp có thể làm thay đổi kết quả làm tròn và che khuất lịch sử hợp đồng.

### 5.2. Làm tròn sau khi cộng gộp

Một số sản phẩm có thể quy định tính tổng lãi từ nhiều cấu phần rồi mới làm tròn, ví dụ các phần lãi trong cùng một hợp đồng được tính theo từng khoảng lãi suất. Khi đó, ngân hàng phải lưu từng cấu phần và tổng trước làm tròn, đồng thời chứng minh điều khoản cho phép cộng gộp.

Không tự chọn cách cộng gộp chỉ để giảm chênh lệch. Nếu mỗi khoản tiền gửi là một hợp đồng độc lập, mặc định nghiệp vụ nên giữ riêng kết quả theo từng hợp đồng cho đến khi xác định được quy tắc khác trong điều khoản.

### 5.3. Lãi trả định kỳ và nhiều lần trong một kỳ hạn

Nếu lãi được trả hàng tháng, mỗi kỳ trả có thể có số ngày và số lãi riêng. Tổng lãi đã trả trong năm có thể khác với phép tính làm tròn một lần cho cả năm. Phải dùng đúng lịch trả lãi, số ngày từng kỳ và quy tắc làm tròn tại từng kỳ.

Khi đến hạn cuối cùng, chỉ trả phần lãi còn phải trả theo hợp đồng. Không tính lại toàn bộ lãi rồi trả thêm lần nữa nếu một phần lãi đã được thanh toán định kỳ.

## 6. Xử lý phần chênh lệch giữa lãi trích trước và lãi đến hạn

### 6.1. Xác định nguồn chênh lệch

Trước khi điều chỉnh, cần phân loại nguyên nhân:

- Làm tròn từng ngày so với làm tròn cuối kỳ.
- Làm tròn theo từng hợp đồng so với làm tròn sau khi cộng gộp.
- Khác biệt độ chính xác trung gian giữa các kênh/batch.
- Sai số do cập nhật gốc, lãi suất hoặc số ngày chưa đồng bộ.
- Điều chỉnh ngày giá trị, rút trước hạn, thay đổi lãi suất hoặc thay đổi phương thức trả lãi.
- Khoản lãi đã trả định kỳ, thuế/khấu trừ hoặc phần lãi nhập gốc.
- Giao dịch trích trước hoặc thanh toán bị gửi lại và ghi nhận lặp.

Chỉ nhóm đầu và các trường hợp quy tắc làm tròn được xác nhận mới được phân loại là chênh lệch làm tròn. Nếu sai gốc, lãi suất hoặc ngày, phải sửa nguyên nhân nghiệp vụ và tính lại lãi, không hạch toán chênh lệch vào tài khoản làm tròn để che sai sót.

### 6.2. Nguyên tắc xử lý

1. Tái tính lãi từ dữ liệu hợp đồng và lịch sử giao dịch gốc.
2. Xác định quy tắc làm tròn và thời điểm làm tròn có hiệu lực.
3. Đối chiếu số đã trích trước, số lãi đến hạn, số đã trả và số còn phải trả.
4. Xác định chênh lệch tăng hay giảm và tài khoản kế toán chịu tác động.
5. Lập bút toán điều chỉnh có tham chiếu hợp đồng/kỳ tính lãi, lý do, người lập và người phê duyệt.
6. Cập nhật số lãi phải trả và số dư khách hàng đúng một lần; lưu lịch sử trước/sau.

Không tự ghi phần chênh lệch vào thu nhập phí hoặc lợi nhuận khác chỉ để cân sổ. Việc xử lý phải tuân thủ sơ đồ tài khoản và chính sách kế toán của ngân hàng.

### 6.3. Ví dụ điều chỉnh trích trước thừa

Theo ví dụ 30 ngày ở trên, giả sử ngân hàng trích trước mỗi ngày 13.699 VND, tổng lãi phải trả theo hợp đồng làm tròn cuối kỳ là 410.959 VND. Tổng đã trích trước là 410.970 VND, cao hơn nghĩa vụ phải trả 11 VND.

Nếu bút toán trích trước đã ghi mỗi ngày:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Chi phí lãi tiền gửi | 410.970 | |
| Lãi phải trả khách hàng | | 410.970 |

Điều chỉnh giảm phần trích thừa:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Lãi phải trả khách hàng | 11 | |
| Chi phí lãi tiền gửi (giảm chi phí) | | 11 |

Thanh toán lãi đến hạn:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Lãi phải trả khách hàng | 410.959 | |
| Tiền gửi thanh toán của khách hàng | | 410.959 |

Sau ba bước, chi phí lãi ròng là 410.959 VND, nghĩa vụ lãi phải trả của kỳ được tất toán và khách hàng nhận đúng số tiền theo giả định hợp đồng. Tên tài khoản và thời điểm ghi nhận cụ thể phụ thuộc sơ đồ kế toán; ví dụ chỉ minh họa quan hệ Nợ/Có.

### 6.4. Trích trước thiếu

Nếu số đã trích trước thấp hơn số lãi đến hạn, ngân hàng ghi nhận phần thiếu bổ sung theo chính sách kế toán trước hoặc tại thời điểm thanh toán. Ví dụ, đã trích 410.950 VND nhưng số đến hạn là 410.959 VND thì còn thiếu 9 VND. Phần bổ sung phải có căn cứ tính toán và được ghi nhận vào chi phí lãi/ nghĩa vụ lãi phù hợp; không được tự sửa số đã trích trước trong lịch sử.

## 7. Thuế, khấu trừ và số tiền ròng

Nếu pháp luật áp dụng yêu cầu khấu trừ thuế hoặc khoản khác trên lãi, ngân hàng cần tính theo đúng thứ tự và cơ sở quy định. Không giả định mọi khách hàng hoặc mọi loại tiền gửi đều chịu cùng một loại thuế.

Trình tự kiểm tra có thể gồm:

1. Tính lãi gộp chưa làm tròn theo hợp đồng.
2. Áp dụng quy tắc làm tròn lãi gộp tại cấp được quy định.
3. Xác định cơ sở tính thuế/khấu trừ và cách làm tròn khoản khấu trừ.
4. Tính lãi ròng phải trả.
5. Đối chiếu tổng nghĩa vụ với bút toán lãi phải trả, khoản thuế phải nộp và số tiền ghi Có khách hàng.

Nếu quy định yêu cầu tính thuế trên giá trị chưa làm tròn, không được lấy số lãi đã làm tròn làm cơ sở. Nếu quy định yêu cầu tính trên số lãi được trả, phải dùng đúng số đó. Thứ tự này có thể tạo chênh lệch nhỏ, nên hồ sơ phải lưu rõ căn cứ và phép tính.

Ví dụ minh họa không gắn với một mức thuế cụ thể: lãi gộp đến hạn là 410.959 VND; khoản khấu trừ được xác định theo quy định là 2.000 VND; số tiền ròng ghi Có khách hàng là 408.959 VND. Bút toán cần tách phần trả khách hàng và phần phải nộp/đối ứng khoản khấu trừ, không ghi toàn bộ 410.959 VND vào tài khoản khách hàng.

## 8. Lãi nhập gốc và rút trước hạn

### 8.1. Lãi nhập gốc khi tái tục

Khi khách hàng chọn tái tục cả gốc và lãi, chỉ số lãi đủ điều kiện nhập gốc theo hợp đồng mới được cộng vào tiền gốc của chu kỳ tiếp theo. Cần xác định lãi gộp hay lãi ròng được nhập gốc, xử lý thuế/khấu trừ nếu có và quy tắc làm tròn trước khi tính gốc mới.

Ví dụ, gốc cũ 100.000.000 VND, lãi gộp đến hạn 410.959 VND và khoản khấu trừ hợp lệ 2.000 VND. Nếu hợp đồng quy định chỉ nhập lãi ròng, gốc mới là 100.408.959 VND. Nếu quy tắc khác cho phép nhập một giá trị khác, phải nêu rõ căn cứ. Không cộng cả lãi gộp và lãi ròng vào gốc mới.

### 8.2. Rút trước hạn hoặc rút một phần

Rút trước hạn có thể làm thay đổi lãi suất được hưởng, số ngày tính lãi hoặc cách phân bổ lãi giữa phần rút và phần còn lại. Khi rút một phần, ngân hàng cần xác định số gốc còn lại, thời gian thực tế của từng phần, lãi suất áp dụng và cấp làm tròn.

Không tính lãi cho phần rút và phần còn lại độc lập rồi cộng nếu hợp đồng quy định một phép tính chung; cũng không gộp hai phần nếu hợp đồng quy định tách riêng. Khi điều chỉnh, lưu số lãi trước rút, số lãi đã trả, số lãi phải tính lại và phần chênh được hoàn/thu theo điều khoản.

## 9. Tác động đến số dư và bút toán

### 9.1. Trích trước lãi

Khi ngân hàng trích trước lãi theo ngày hoặc kỳ kế toán, bút toán tổng quát:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Chi phí lãi tiền gửi | Số lãi trích trước | |
| Lãi phải trả khách hàng | | Số lãi trích trước |

Trích trước làm tăng nghĩa vụ lãi phải trả, nhưng không nhất thiết làm tăng số dư gốc tiền gửi có kỳ hạn. Nếu lãi được trả định kỳ, số lãi đã thanh toán phải được giảm khỏi phần lãi còn phải trả.

### 9.2. Thanh toán lãi vào tài khoản khách hàng

Khi lãi đến hạn và được ghi Có vào tài khoản thanh toán:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Lãi phải trả khách hàng | Tổng lãi gộp phải trả | |
| Tiền gửi thanh toán của khách hàng | | Số tiền ròng khách hàng nhận |
| Thuế/khoản khấu trừ phải nộp (nếu có) | | Số tiền khấu trừ |

Tổng Nợ phải bằng tổng Có. Nếu khoản lãi chưa được trích trước đầy đủ, phần thiếu phải được ghi nhận bổ sung theo quy định kế toán. Nếu đã trích thừa, phần thừa phải được điều chỉnh trước hoặc đồng thời với thanh toán.

### 9.3. Nhập lãi vào gốc

Khi lãi được nhập gốc, ngân hàng ghi giảm nghĩa vụ lãi phải trả và tăng nghĩa vụ tiền gửi có kỳ hạn theo số tiền đủ điều kiện nhập gốc. Nếu khoản tiền gửi cũ được tất toán và khoản mới được mở, bút toán phải liên kết hai mã hợp đồng và không để cùng một phần gốc tồn tại hai lần.

### 9.4. Số dư và sao kê khách hàng

Sao kê cần phân biệt tiền gốc, lãi phát sinh, lãi đã trả, khoản khấu trừ, điều chỉnh làm tròn và số tiền ròng. Nếu chỉ hiển thị một dòng “lãi” mà không thể giải thích chênh lệch giữa số tính toán và số trả, khách hàng và bộ phận tra soát khó xác minh.

Điều chỉnh làm tròn không được làm thay đổi gốc nếu không có nghiệp vụ nhập gốc hợp lệ. Không ghi phần chênh lệch vào tài khoản khách hàng như một khoản phí hoặc khoản lãi mới mà không có mô tả và căn cứ.

## 10. Phân biệt retry một lần tính lãi với hai khoản tiền gửi hợp lệ

Khi hệ thống tính lãi theo lịch hoặc chạy batch cuối ngày, cùng một sự kiện có thể được gửi lại do timeout, mất kết nối hoặc chưa nhận được phản hồi. Cần phân biệt việc chạy lại cùng một kỳ tính lãi với việc tính lãi cho hai khoản tiền gửi độc lập.

**Retry cùng sự kiện tính lãi:** cùng mã khoản tiền gửi, kỳ tính lãi, ngày hạch toán và mã sự kiện/batch gốc. Hệ thống phải truy vấn kết quả lần chạy trước hoặc tiếp tục phần chưa hoàn tất; không tạo thêm bút toán chi phí lãi, lãi phải trả hoặc ghi Có khách hàng lần thứ hai.

**Hai khoản tiền gửi hợp lệ:** hai hợp đồng có mã khoản gửi riêng, mỗi hợp đồng có gốc, ngày bắt đầu, kỳ hạn và điều kiện lãi riêng. Dù cùng khách hàng, cùng số tiền, cùng lãi suất và cùng ngày đến hạn, mỗi hợp đồng vẫn phải tính lãi và làm tròn theo quy tắc được áp dụng cho hợp đồng đó. Không gộp chúng thành một hợp đồng hoặc coi khoản lãi thứ hai là retry.

| Dấu hiệu | Retry cùng sự kiện tính lãi | Hai khoản tiền gửi hợp lệ |
|---|---|---|
| Mã khoản tiền gửi | Cùng mã | Hai mã hợp đồng riêng |
| Kỳ tính lãi | Cùng kỳ/ngày tính lãi | Có kỳ tính lãi riêng cho từng hợp đồng |
| Mã sự kiện/batch | Cùng mã gốc | Mỗi hợp đồng/sự kiện có định danh riêng |
| Bút toán lãi | Một lần cho sự kiện gốc | Mỗi hợp đồng ghi nhận nghĩa vụ lãi riêng |
| Làm tròn | Không tính/ghi nhận lại kết quả đã hoàn tất | Áp dụng đúng cấp làm tròn cho từng hợp đồng |
| Đối soát | Truy vấn trạng thái batch/sự kiện gốc | Đối chiếu từng hợp đồng và số lãi tương ứng |

Với hai lệnh mở tiền gửi độc lập, mỗi khoản gốc có thể được ghi Nợ tài khoản nguồn riêng và phát sinh nghĩa vụ lãi riêng. Với một lệnh mở tiền gửi bị gửi lại, ngân hàng không được ghi Nợ tài khoản nguồn hoặc tạo nghĩa vụ lãi lần hai. Tương tự, hai lần gửi thông điệp tính lãi cho cùng hợp đồng/ngày không tạo hai lần hạch toán.

## 11. Xử lý giao dịch chưa rõ kết quả và đối soát

Khi batch tính lãi hoặc thanh toán lãi bị timeout, không được kết luận toàn bộ kỳ tính đã thất bại. Một số hợp đồng có thể đã được tính và ghi sổ, số khác có thể chưa xử lý. Cần đối chiếu theo từng mã hợp đồng và mã sự kiện.

Quy trình đối soát cần kiểm tra:

1. Danh sách khoản tiền gửi đến kỳ tính lãi/đến hạn và trạng thái của từng hợp đồng.
2. Gốc, lãi suất, ngày bắt đầu/kết thúc, số ngày, cơ sở ngày và phiên bản quy tắc tính lãi.
3. Giá trị lãi chưa làm tròn, phương pháp/độ chính xác làm tròn và số lãi đến hạn.
4. Số lãi đã trích trước, số đã trả định kỳ, số lãi còn phải trả và phần chênh lệch.
5. Thuế/khấu trừ, số tiền ròng, số tiền nhập gốc hoặc ghi Có tài khoản khách hàng.
6. Bút toán Nợ/Có, mã batch, mã sự kiện, mã giao dịch và trạng thái ghi sổ.
7. Các lần retry, bản ghi trùng, khoản đã điều chỉnh và người phê duyệt.

Đối soát phải so cả số lượng hợp đồng và tổng giá trị lãi. Tổng giá trị có thể khớp dù một hợp đồng bị ghi thiếu và một hợp đồng khác bị ghi thừa cùng số tiền. Ngược lại, số lượng hợp đồng có thể khớp nhưng từng khoản lãi bị làm tròn sai.

Mỗi chênh lệch cần có mã hợp đồng, mã sự kiện, kỳ tính lãi, số tiền trước/sau, đồng tiền, nguyên nhân, trạng thái, đơn vị xử lý và thời hạn. Không tự động ghi phần chênh lệch vào doanh thu hoặc chi phí khác để đóng đối soát.

## 12. Yêu cầu khi tải cao

Vào cuối ngày, cuối tháng, cuối năm hoặc ngày đáo hạn tập trung, số lượng khoản tiền gửi cần trích lãi, tính lãi đến hạn và thanh toán có thể tăng nhanh. Yêu cầu nghiệp vụ cần xác định:

- **Độ trễ:** đo thời gian từ khi bắt đầu kỳ tính/batch đến khi tính xong, ghi nhận bút toán, cập nhật số dư và thông báo khách hàng. Theo dõi SLA, p95/p99, tỷ lệ hợp đồng chờ và số batch timeout; ngưỡng cụ thể theo sản phẩm và cam kết ngân hàng.
- **Tính nhất quán của phép tính:** mọi kênh và batch dùng cùng gốc, lãi suất, ngày, cơ sở ngày, độ chính xác trung gian và quy tắc làm tròn. Cùng một hợp đồng/kỳ phải cho cùng kết quả.
- **Tính đúng của số dư:** chi phí lãi, lãi phải trả, số tiền khách hàng nhận và số lãi nhập gốc phải khớp; không ghi Có lãi hoặc tăng nghĩa vụ hai lần do retry.
- **Xử lý đồng thời:** nếu khách hàng rút trước hạn, thay đổi chỉ thị hoặc tất toán trong lúc batch đang tính lãi, cần xác định mốc chốt dữ liệu và thứ tự sự kiện. Không vừa tính lãi đủ kỳ vừa tính lại lãi rút trước hạn cho cùng một phần gốc.
- **Retry an toàn:** gửi lại cùng mã batch/sự kiện không tạo bút toán mới; hai hợp đồng độc lập vẫn được tính riêng.
- **Kết quả chưa rõ:** timeout không đồng nghĩa lãi đã hoặc chưa được ghi sổ. Truy vấn theo mã batch và mã hợp đồng, đối chiếu sổ cái, lãi phải trả và tài khoản nhận trước khi chạy lại.
- **Đối soát:** so số hợp đồng, tổng lãi tính toán, tổng lãi làm tròn, tổng trích trước, tổng đã trả, thuế/khấu trừ, số nhập gốc và bút toán theo đồng tiền/kỳ.

Không đặt một ngưỡng độ trễ chung cho mọi sản phẩm. SLA cần nêu rõ điểm bắt đầu/kết thúc, tải dự kiến, phân vị, tỷ lệ hợp đồng chờ và thời hạn xử lý ngoại lệ. Dù tải cao, số lãi của từng hợp đồng và số dư khách hàng phải chính xác, có thể tái dựng từ dữ liệu gốc.

## 13. Ví dụ tổng hợp đối chiếu lãi

Một khoản tiền gửi có gốc 100.000.000 VND, lãi suất 5%/năm, thời gian tính lãi 30 ngày theo Actual/365 Fixed. Sản phẩm quy định làm tròn một lần ở cuối kỳ đến VND nguyên bằng phương pháp gần nhất, nửa làm tròn lên. Hệ thống trích trước hằng ngày và làm tròn từng ngày.

| Chỉ tiêu | Số tiền |
|---|---:|
| Lãi chưa làm tròn cho 30 ngày | 410.958,9041 VND |
| Lãi trích trước mỗi ngày sau làm tròn | 13.699 VND |
| Tổng lãi trích trước 30 ngày | 410.970 VND |
| Lãi đến hạn theo hợp đồng | 410.959 VND |
| Chênh lệch trích trước thừa | 11 VND |

Ngân hàng phải điều chỉnh giảm lãi phải trả và chi phí lãi 11 VND, sau đó thanh toán 410.959 VND theo hợp đồng. Nếu có khoản khấu trừ, tính và hạch toán riêng theo quy định. Khi tra soát, hồ sơ phải chỉ ra chênh lệch 11 VND đến từ việc làm tròn từng ngày trong quá trình trích trước, không phải do thiếu ngày hoặc sai lãi suất.

Nếu khách hàng có một khoản tiền gửi thứ hai với mã hợp đồng riêng, cùng số tiền và kỳ hạn, ngân hàng tính lãi riêng cho khoản đó. Nếu cùng batch bị gửi lại do timeout, chỉ kết quả của hợp đồng/kỳ đã xử lý mới được trả lại; không phát sinh thêm chi phí lãi hoặc bút toán thanh toán.

## 14. Tiêu chí nghiệm thu nghiệp vụ

Chức năng tính, làm tròn và xử lý chênh lệch lãi tiền gửi được nghiệm thu khi đáp ứng các điều kiện sau:

1. **Lưu đúng dữ liệu đầu vào:** gốc, đồng tiền, lãi suất, ngày bắt đầu/kết thúc, số ngày, cơ sở ngày, phương thức trả lãi và mã hợp đồng được lưu đầy đủ.
2. **Xác định đúng độ chính xác:** số chữ số trung gian và độ chính xác cuối cùng được xác định theo đồng tiền, sản phẩm và quy định áp dụng.
3. **Áp dụng đúng phương pháp làm tròn:** half up, half even, truncate hoặc phương pháp được phê duyệt được thực hiện nhất quán; quy tắc dấu và trường hợp đúng nửa đơn vị được kiểm tra.
4. **Áp dụng đúng thời điểm làm tròn:** làm tròn theo ngày/kỳ/hợp đồng/phạm vi cộng gộp đúng điều khoản; không tự đổi từ làm tròn cuối kỳ sang từng ngày.
5. **Tái tính được lãi:** từ dữ liệu gốc có thể tái lập số lãi chưa làm tròn, số lãi đến hạn và số tiền ròng; khác biệt do cơ sở ngày/lãi suất được phân biệt với chênh lệch làm tròn.
6. **Đối chiếu được trích trước:** số lãi đã trích, số đã trả và số đến hạn được so sánh; phần thiếu/thừa có nguyên nhân và bút toán điều chỉnh đúng.
7. **Bút toán cân bằng:** điều chỉnh chi phí lãi/lãi phải trả, thanh toán lãi và khấu trừ (nếu có) có tổng Nợ bằng tổng Có; không sửa/xóa lịch sử trích trước.
8. **Số tiền khách hàng nhận đúng:** lãi gộp, thuế/khấu trừ và lãi ròng được thể hiện riêng; số ghi Có hoặc nhập gốc khớp hợp đồng.
9. **Làm tròn đúng theo từng hợp đồng:** nhiều khoản gửi độc lập được tính và làm tròn theo đúng phạm vi; không gộp hoặc tách tùy tiện làm thay đổi nghĩa vụ.
10. **Xử lý lãi nhập gốc/rút trước hạn:** số lãi đủ điều kiện nhập gốc, phần đã trả, phần điều chỉnh và lãi cho phần gốc còn lại được tính đúng.
11. **Phân biệt retry với hai khoản gửi:** retry cùng hợp đồng/kỳ/batch không tạo bút toán lặp; hai hợp đồng riêng có nghĩa vụ lãi và kết quả làm tròn riêng.
12. **Xử lý timeout và đối soát:** có thể truy vấn theo mã batch, mã sự kiện và mã hợp đồng; không ghi Có lãi hai lần hoặc bỏ sót hợp đồng; chênh lệch có người xử lý và thời hạn.
13. **Đáp ứng SLA khi tải cao:** đo được độ trễ tính/trích/chi trả lãi theo phân vị đã thống nhất; dưới tải kiểm thử không có sai số dư, bút toán trùng, kết quả tính không nhất quán hoặc mất dấu vết.
14. **Có lịch sử kiểm toán:** lưu phiên bản quy tắc, giá trị trước/sau làm tròn, lý do điều chỉnh, người phê duyệt, bút toán và lịch sử thanh toán; có thể tái dựng kết quả tại từng kỳ.

## 15. Kết luận

Làm tròn tiền lãi là một phần của điều khoản sản phẩm và quy trình ghi nhận nghĩa vụ lãi. Ngân hàng phải xác định rõ độ chính xác, phương pháp, thời điểm và phạm vi làm tròn; phân biệt số lãi tính toán, số trích trước, số đến hạn và số ròng trả khách hàng. Chênh lệch chỉ được coi là chênh lệch làm tròn khi gốc, lãi suất, số ngày và cơ sở tính đã đúng.

Khi trích trước khác số lãi đến hạn, cần tái tính từ hồ sơ hợp đồng, điều chỉnh bằng bút toán có liên kết và lưu dấu vết. Khi retry hoặc batch timeout, phải truy vấn mã sự kiện/hợp đồng gốc và đối chiếu sổ cái trước khi ghi nhận lại. Cách kiểm soát này giúp khách hàng nhận đúng tiền lãi, ngân hàng không ghi nhận nghĩa vụ hai lần và mọi phần chênh lệch đều giải thích được.
