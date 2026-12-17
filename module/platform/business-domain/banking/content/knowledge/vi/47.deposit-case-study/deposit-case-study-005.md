# Tính lãi khoản gửi có thay đổi số tiền gốc giữa kỳ

Khi số tiền gốc của khoản gửi thay đổi giữa kỳ, tiền lãi phải được tính theo số dư gốc thực tế được hưởng lãi trong từng khoảng thời gian và theo đúng điều kiện của sản phẩm. Không lấy số dư cuối kỳ nhân với lãi suất cho toàn bộ thời gian, cũng không mặc định mọi khoản nộp thêm hoặc rút một phần đều được giữ nguyên lãi suất ban đầu.

Điểm quyết định là quy tắc sản phẩm: khoản gửi có cho phép rút gốc từng phần hay không; có cho phép nộp thêm hay không; phần rút trước hạn được hưởng lãi suất nào; phần gốc còn lại có tiếp tục hưởng lãi suất kỳ hạn cũ không; ngày hiệu lực của biến động gốc là ngày nào; và lãi được tính theo số ngày thực tế, số dư cuối ngày hay phương pháp khác được công bố.

Bài này tập trung vào tiền gửi ngân hàng và cách biến động gốc ảnh hưởng đến lãi, số dư tiền gửi, khoản lãi phải trả và đối soát. Kiến thức BA cơ bản đã có trong module BUSINESS_ANALYSIS; nội dung đi thẳng vào điều khoản tiền gửi, lịch sử số dư, bút toán và ngoại lệ. Ví dụ số liệu là giả định minh họa để người học tự tính và đối chiếu, không đại diện cho biểu lãi suất hoặc quy định pháp lý của mọi ngân hàng.

## 1. Vì sao phải chia kỳ tính lãi khi gốc thay đổi?

Tiền lãi phụ thuộc vào ít nhất bốn yếu tố:

1. Số tiền gốc thực tế được tính lãi trong từng khoảng.
2. Lãi suất áp dụng cho số tiền đó trong khoảng tương ứng.
3. Số ngày được hưởng lãi theo quy ước ngày của sản phẩm.
4. Phương pháp tính, làm tròn và thời điểm trả/nhập lãi.

Nếu gốc thay đổi tại ngày hiệu lực, cần tách khoảng tính lãi trước và sau ngày đó. Nếu lãi suất cũng thay đổi, phải tách tiếp theo mốc hiệu lực của lãi suất. Một khoản gửi có nhiều lần nộp thêm/rút gốc có thể tạo nhiều đoạn tính lãi hoặc nhiều tranche có ngày bắt đầu và lãi suất riêng.

Ví dụ, khách hàng gửi 600 triệu đồng, sau đó rút trước hạn 200 triệu đồng. Nếu sản phẩm cho phép rút một phần và quy định phần rút hưởng lãi suất không kỳ hạn, thì:

- 200 triệu đồng đã rút được tính theo quy tắc rút trước hạn của sản phẩm.
- 400 triệu đồng còn lại tiếp tục được tính theo điều kiện kỳ hạn nếu đáp ứng mức gốc tối thiểu và các điều kiện khác.
- Không thể lấy 400 triệu đồng làm gốc cho toàn bộ thời gian, vì trước ngày rút, khoản gửi thực tế là 600 triệu đồng.
- Cũng không thể tính 600 triệu đồng đến ngày đáo hạn, vì 200 triệu đồng đã được rút khỏi khoản gửi từ ngày hiệu lực.

## 2. Xác định đúng loại sản phẩm tiền gửi

Trước khi tính lãi, phải xác định khoản gửi thuộc loại sản phẩm nào. Cùng một hành động nộp thêm hoặc rút tiền có thể có cách xử lý khác nhau giữa tiền gửi có kỳ hạn, tiết kiệm linh hoạt, tiền gửi tích lũy và tiền gửi không kỳ hạn.

| Loại sản phẩm | Biến động gốc thường gặp | Cách xác định lãi cần chú ý |
|---|---|---|
| Tiền gửi có kỳ hạn gốc cố định | Thường không cho nộp thêm; rút trước hạn có thể tất toán toàn bộ hoặc theo điều kiện riêng | Gốc và lãi suất đã thỏa thuận cho kỳ hạn; xử lý rút trước hạn theo hợp đồng |
| Tiền gửi có kỳ hạn cho phép rút một phần | Gốc giảm tại ngày rút; phần còn lại có thể tiếp tục kỳ hạn | Tách phần rút và phần còn lại; xác định lãi suất riêng cho phần rút trước hạn |
| Tiết kiệm linh hoạt | Có thể cho nộp thêm/rút một phần theo điều kiện | Tính theo số dư hoặc từng tranche; áp dụng ngày hiệu lực và rate rule của sản phẩm |
| Tiền gửi tích lũy/góp định kỳ | Gốc tăng qua các lần nộp | Mỗi lần nộp có thể có ngày bắt đầu hưởng lãi riêng; không tính lãi cho khoản chưa nộp |
| Tiền gửi không kỳ hạn | Gốc thay đổi thường xuyên | Thường dựa trên số dư đủ điều kiện từng ngày hoặc số dư theo quy tắc sản phẩm |
| Tiền gửi có lãi suất bậc thang | Gốc thay đổi có thể làm thay đổi bậc lãi suất | Xác định bậc theo số dư nào, tại ngày nào và có tính lại cho toàn bộ kỳ hay chỉ từ ngày hiệu lực |
| Tiền gửi có lãi nhập gốc | Gốc tăng vào ngày nhập lãi | Từ ngày nhập lãi, phần lãi được nhập có thể trở thành gốc tính lãi theo điều khoản |

### 2.1. Không mặc định tiền gửi kỳ hạn cho phép nộp thêm

Với khoản tiền gửi kỳ hạn gốc cố định, khách hàng nộp thêm tiền giữa kỳ thường phải mở khoản gửi mới hoặc một tranche mới. Khoản mới có ngày bắt đầu, kỳ hạn, lãi suất và ngày đáo hạn riêng. Không tự cộng khoản nộp thêm vào principal ban đầu rồi áp lãi suất cũ cho toàn bộ.

Nếu sản phẩm cho phép top-up, hợp đồng phải nói rõ số tiền nộp thêm có cùng ngày đáo hạn hay có kỳ hạn riêng, rate nào áp dụng, có giới hạn số lần nộp và cách xử lý khi khoản nộp thêm đến sau cutoff.

### 2.2. Không mặc định rút một phần giữ nguyên lãi suất

Sản phẩm có thể cho phép rút một phần nhưng áp dụng lãi suất rút trước hạn cho phần rút. Phần gốc còn lại có thể tiếp tục hưởng lãi suất ban đầu nếu đạt mức tối thiểu và không vi phạm điều kiện. Một số sản phẩm yêu cầu tất toán toàn bộ nếu rút trước hạn. Phải đọc đúng điều khoản sản phẩm, không suy diễn từ cách xử lý của sản phẩm khác.

### 2.3. Gốc hợp đồng và gốc tính lãi

Hai giá trị này có thể khác nhau trong một số sản phẩm:

- Gốc hợp đồng là số tiền gốc theo hồ sơ khoản gửi.
- Gốc tính lãi là số tiền được dùng để tính lãi trong một khoảng sau khi áp dụng các điều chỉnh hợp lệ.
- Gốc đã rút là phần principal đã chi trả và không còn được tính lãi sau ngày hiệu lực rút.
- Gốc còn lại là phần tiếp tục nằm trong khoản gửi.
- Lãi chưa trả là nghĩa vụ lãi đã phát sinh nhưng chưa chi trả/nhập gốc.

Không dùng lãi chưa trả để tăng principal trừ khi sản phẩm có cơ chế nhập lãi vào gốc và đã đến ngày nhập lãi.

## 3. Các điều khoản phải chốt trước khi tính

| Thuộc tính | Câu hỏi nghiệp vụ | Tác động đến kết quả |
|---|---|---|
| Principal ban đầu | Khách hàng thực nộp bao nhiêu và ngày nào? | Xác định gốc bắt đầu tính lãi |
| Principal movement | Nộp thêm, rút một phần, tất toán hay điều chỉnh? | Xác định số tiền tăng/giảm |
| Effective/value date | Biến động gốc có hiệu lực từ ngày nào? | Xác định khoảng ngày trước/sau biến động |
| Interest rate | Cố định, thả nổi, bậc thang hay rate riêng cho tranche? | Xác định lãi suất từng đoạn |
| Early withdrawal rate | Phần rút trước hạn được hưởng rate nào? | Xác định lãi của phần đã rút |
| Day-count basis | Actual/365, Actual/360, 30/360 hay quy ước khác? | Xác định mẫu số và số ngày |
| Day boundary | Ngày gửi/rút/đáo hạn được tính như thế nào? | Tránh tính thừa hoặc thiếu một ngày |
| Interest method | Số dư cuối ngày, số dư bình quân, theo tranche hay cách khác? | Xác định gốc dùng trong công thức |
| Compounding | Lãi trả định kỳ hay nhập gốc? | Xác định khi nào lãi trở thành principal |
| Minimum residual principal | Phần gốc còn lại tối thiểu là bao nhiêu? | Xác định có được tiếp tục khoản gửi hay phải tất toán |
| Interest payment date | Trả lãi khi rút, hàng tháng hay khi đáo hạn? | Xác định thời điểm thanh toán nghĩa vụ lãi |
| Rounding | Làm tròn mỗi ngày, mỗi đoạn hay lúc trả lãi? | Ảnh hưởng số tiền cuối cùng |
| Tax/fee | Có khoản khấu trừ hoặc phí theo sản phẩm không? | Phân biệt lãi gộp và tiền thực nhận |
| Maturity/renewal | Phần còn lại đáo hạn ngày nào, có tự tái tục không? | Xác định kỳ tính lãi tiếp theo |

Nếu một điều khoản bắt buộc chưa có trong hồ sơ, không tự chọn cách tính có lợi hoặc bất lợi cho khách hàng. Ghi rõ dữ kiện còn thiếu và yêu cầu xác nhận từ điều khoản sản phẩm/biểu lãi suất được phê duyệt.

## 4. Công thức tính lãi theo từng khoảng

Với phương pháp lãi đơn theo số dư gốc trong từng khoảng, công thức minh họa:

\[
I_i = P_i \times r_i \times \frac{d_i}{B}
\]

Trong đó:

- \(I_i\): tiền lãi của khoảng thứ \(i\).
- \(P_i\): số tiền gốc được hưởng lãi trong khoảng đó.
- \(r_i\): lãi suất năm áp dụng cho khoảng đó, biểu diễn dạng thập phân.
- \(d_i\): số ngày tính lãi trong khoảng.
- \(B\): cơ sở số ngày của năm theo sản phẩm, ví dụ 365 hoặc 360.

Tổng lãi:

\[
I_{\text{total}} = \sum_{i=1}^{n} I_i
\]

Khi principal hoặc rate thay đổi, phải mở khoảng mới. Nếu cả principal và rate đều không đổi, có thể gộp các ngày liên tiếp thành một khoảng.

### 4.1. Ví dụ tách khoảng

Khách hàng có 600 triệu đồng từ ngày 01/04. Ngày 01/06 rút 200 triệu đồng. Khoản gửi đáo hạn ngày 01/10. Nếu khoảng trước biến động được tính từ 01/04 đến trước 01/06, và khoảng sau biến động tính từ 01/06 đến trước 01/10, số ngày lần lượt là 61 và 122 ngày theo giả định Actual/365.

Phần 400 triệu đồng còn lại được giữ trong toàn bộ 183 ngày. Phần 200 triệu đồng rút ra chỉ được tính lãi đến ngày rút theo rate rút trước hạn của sản phẩm.

### 4.2. Khi lãi suất thay đổi

Nếu rate thay đổi giữa kỳ, tách khoảng tại ngày rate mới có hiệu lực. Không áp dụng rate mới ngược về đầu kỳ trừ khi điều khoản quy định rõ việc điều chỉnh hồi tố.

### 4.3. Khi có nhiều lần thay đổi gốc

Nếu có nhiều lần nộp/rút, lập bảng biến động theo ngày hiệu lực rồi tính lãi trên từng đoạn. Không chỉ dùng gốc đầu kỳ và gốc cuối kỳ để nội suy nếu sản phẩm tính lãi theo số dư thực tế.

### 4.4. Khi có nhập lãi vào gốc

Nếu lãi được nhập gốc vào ngày trả lãi, từ ngày hiệu lực nhập gốc, principal mới có thể bằng gốc trước đó cộng phần lãi được nhập. Cần tách kỳ trước và sau ngày nhập gốc; không cộng lãi chưa đến ngày nhập vào principal sớm hơn.

## 5. Quy ước ngày và ngày hiệu lực biến động gốc

Số ngày là một đầu vào quan trọng. Cùng một khoản tiền và rate nhưng chênh một ngày có thể làm lãi khác nhau. Hệ thống phải dùng đúng quy tắc ngày của sản phẩm và lưu được ngày hiệu lực đã áp dụng.

### 5.1. Actual/365

Đếm số ngày lịch thực tế trong khoảng và chia cho 365. Nếu hợp đồng quy định mẫu số 365 cố định, cần dùng đúng quy tắc đó kể cả năm nhuận; nếu quy định mẫu số thay đổi theo năm nhuận, phải cấu hình rõ.

### 5.2. Actual/360

Đếm số ngày lịch thực tế nhưng chia cho 360. Không thay mẫu số 360 bằng 365 chỉ vì năm có 365 ngày. Phải theo điều khoản sản phẩm và quy tắc kế toán/kinh doanh được phê duyệt.

### 5.3. 30/360

Một số sản phẩm hoặc thị trường có thể dùng quy ước tháng 30 ngày/năm 360 ngày. Cách điều chỉnh ngày cuối tháng, ngày 28/29/30/31 và ngày bắt đầu/kết thúc phải được xác định cụ thể. Không dùng số ngày lịch thực tế thay thế khi hợp đồng đã chọn 30/360.

### 5.4. Quy tắc khoảng ngày

Trong ví dụ minh họa, khoảng tính lãi là nửa kín: tính từ ngày bắt đầu có hiệu lực và không tính ngày kết thúc khoảng. Do đó:

- Khoản mở ngày 01/04 và biến động hiệu lực ngày 01/06: đoạn đầu là [01/04, 01/06), gồm 61 ngày.
- Phần gốc còn lại từ 01/06 đến ngày đáo hạn 01/10: đoạn sau là [01/06, 01/10), gồm 122 ngày.
- Tổng kỳ từ 01/04 đến 01/10 là 183 ngày.

Đây là giả định của ví dụ; hệ thống thực tế phải tuân theo quy tắc tính ngày được ghi trong hợp đồng.

### 5.5. Ngày yêu cầu khác ngày hiệu lực

Khách hàng có thể gửi yêu cầu rút ngày 31/05 nhưng ngân hàng xử lý và ghi nhận ngày giá trị 01/06. Cần xác định điều khoản cutoff, ngày làm việc, thời điểm nhận lệnh và ngày hiệu lực. Không tự lấy timestamp nhận yêu cầu làm value date nếu sản phẩm có quy tắc khác.

### 5.6. Ngày nghỉ và cutoff

Nếu ngày rút/đáo hạn rơi vào ngày nghỉ, ngày hiệu lực có thể được xử lý theo điều khoản sản phẩm và lịch ngân hàng. Ngày trả tiền, ngày ghi sổ và ngày tính lãi có thể khác nhau. Cần lưu từng mốc riêng.

## 6. Case study: rút một phần gốc giữa kỳ

### 6.1. Dữ kiện

Khách hàng mở khoản tiền gửi có kỳ hạn cho phép rút gốc một phần. Sản phẩm quy định phần gốc rút trước hạn được hưởng lãi suất rút trước hạn; phần gốc còn lại tiếp tục hưởng lãi suất kỳ hạn ban đầu nếu vẫn đạt mức gốc tối thiểu.

| Thuộc tính | Dữ kiện |
|---|---|
| Mã khoản gửi | TD-260401-0088 |
| Ngày mở khoản gửi | 01/04/2026 |
| Ngày đáo hạn | 01/10/2026 |
| Gốc ban đầu | 600.000.000 VND |
| Lãi suất kỳ hạn | 5,20%/năm |
| Ngày rút một phần | 01/06/2026 |
| Số tiền rút | 200.000.000 VND |
| Gốc còn lại sau rút | 400.000.000 VND |
| Lãi suất phần rút trước hạn | 0,20%/năm |
| Cơ sở ngày | Actual/365 |
| Phương pháp | Lãi đơn theo số ngày thực tế |
| Quy tắc ngày | Tính ngày bắt đầu, không tính ngày kết thúc khoảng |
| Trả lãi phần rút | Trả cùng thời điểm rút gốc |
| Trả lãi phần còn lại | Trả tại ngày đáo hạn |
| Phí và thuế | Bỏ qua trong ví dụ |

Giả định khoản gửi không có khoản nộp thêm, không có lãi nhập gốc, không có phong tỏa và khách hàng đáp ứng điều kiện rút một phần. Chính sách lãi suất 0,20% cho phần rút và 5,20% cho phần còn lại là dữ kiện riêng của case, không phải quy tắc mặc định cho mọi sản phẩm.

### 6.2. Dựng các khoảng tính lãi

| Phần gốc | Khoảng ngày | Số ngày | Lãi suất năm | Cách tính |
|---|---|---:|---:|---|
| 400 triệu còn lại | 01/04 đến trước 01/10 | 183 | 5,20% | Tiếp tục hưởng lãi suất kỳ hạn ban đầu |
| 200 triệu đã rút | 01/04 đến trước 01/06 | 61 | 0,20% | Tính lãi rút trước hạn cho phần principal đã rút |

Trong 61 ngày đầu, principal thực tế của khoản gửi là 600 triệu. Khi tính kết quả cuối theo điều khoản partial withdrawal, tách phần 400 triệu tiếp tục đủ điều kiện hưởng rate kỳ hạn và phần 200 triệu được tính lại theo rate rút trước hạn. Để tránh cộng lãi hai lần, không cộng đồng thời lãi kỳ hạn 5,20% cho 200 triệu trong 61 ngày và lãi rút trước hạn 0,20% cho cùng phần gốc.

### 6.3. Tính lãi phần gốc đã rút

Phần 200.000.000 VND rút trước hạn được hưởng 0,20%/năm trong 61 ngày:

\[
I_{\text{withdrawn}} =
200.000.000 \times 0,002 \times \frac{61}{365}
\]

\[
I_{\text{withdrawn}} \approx 66.849,32\ \text{VND}
\]

Nếu sản phẩm làm tròn đến đồng tại thời điểm chi trả, tiền lãi trả là 66.849 VND theo giả định làm tròn gần nhất.

### 6.4. Tính lãi phần gốc còn lại

Phần 400.000.000 VND tiếp tục hưởng 5,20%/năm trong toàn bộ 183 ngày:

\[
I_{\text{remaining}} =
400.000.000 \times 0,052 \times \frac{183}{365}
\]

\[
I_{\text{remaining}} \approx 10.428.493,15\ \text{VND}
\]

Tiền lãi trả tại đáo hạn là 10.428.493 VND theo giả định làm tròn gần nhất.

### 6.5. Tổng lãi và dòng tiền khách hàng nhận

| Thời điểm | Principal trả | Interest trả | Tổng tiền chi |
|---|---:|---:|---:|
| 01/06/2026 – rút trước hạn | 200.000.000 | 66.849 | 200.066.849 |
| 01/10/2026 – đáo hạn phần còn lại | 400.000.000 | 10.428.493 | 410.428.493 |
| **Tổng** | **600.000.000** | **10.495.342** | **610.495.342** |

Tổng lãi trước thuế/phí là khoảng 10.495.342 VND. Kết quả có thể khác nếu ngân hàng làm tròn lãi theo ngày, áp dụng mẫu số khác, tính ngày cuối theo quy tắc khác hoặc điều khoản rút trước hạn quy định rate khác.

### 6.6. Kiểm tra số dư principal

| Mốc | Principal khoản gửi | Biến động |
|---|---:|---:|
| Trước mở khoản | 0 | — |
| 01/04 sau khi mở | 600.000.000 | +600.000.000 |
| 01/06 sau khi rút | 400.000.000 | -200.000.000 |
| 01/10 trước khi tất toán | 400.000.000 | Không đổi |
| 01/10 sau khi tất toán | 0 | -400.000.000 |

Lãi được theo dõi riêng với principal cho đến khi trả hoặc nhập gốc. Không cộng 66.849 VND đã trả vào principal còn lại 400 triệu. Cũng không giữ 200 triệu đã rút trong số dư principal sau ngày 01/06.

## 7. Tính lãi theo số dư thực tế từng ngày

Với sản phẩm tiền gửi linh hoạt hoặc không kỳ hạn, gốc có thể thay đổi nhiều lần. Một cách tính thường gặp là cộng lãi từng ngày dựa trên số dư đủ điều kiện của ngày đó:

\[
I = \sum_{d=1}^{N} B_d \times \frac{r_d}{Y_d}
\]

Trong đó \(B_d\) là số dư tính lãi của ngày d, \(r_d\) là lãi suất năm có hiệu lực trong ngày đó và \(Y_d\) là mẫu số theo quy ước. Phương pháp cụ thể có thể dùng số dư cuối ngày, số dư đầu ngày hoặc số dư theo thời điểm ghi nhận; phải theo điều khoản sản phẩm.

### 7.1. Ví dụ khoản gửi linh hoạt có nộp thêm và rút một phần

Giả sử sản phẩm cho phép nộp thêm và rút một phần; tính lãi Actual/365 theo số dư cuối ngày, lãi đơn, rate 4,80%/năm cố định trong khoảng minh họa. Khách hàng có:

| Ngày hiệu lực | Sự kiện | Biến động | Principal sau sự kiện |
|---|---|---:|---:|
| 01/07 | Mở khoản gửi | +100.000.000 | 100.000.000 |
| 11/07 | Nộp thêm | +50.000.000 | 150.000.000 |
| 21/07 | Rút một phần | -30.000.000 | 120.000.000 |
| 01/08 | Ngày chốt minh họa | Không đổi | 120.000.000 |

Nếu ngày hiệu lực biến động được tính vào số dư cuối ngày mới, số ngày theo từng mức gốc trong khoảng [01/07, 01/08) là:

| Principal tính lãi | Khoảng ngày | Số ngày |
|---:|---|---:|
| 100.000.000 | 01/07 đến trước 11/07 | 10 |
| 150.000.000 | 11/07 đến trước 21/07 | 10 |
| 120.000.000 | 21/07 đến trước 01/08 | 11 |

Lãi minh họa:

\[
I = 100.000.000 \times 0,048 \times \frac{10}{365}
 + 150.000.000 \times 0,048 \times \frac{10}{365}
 + 120.000.000 \times 0,048 \times \frac{11}{365}
\]

\[
I \approx 502.356,16\ \text{VND}
\]

Kết quả minh họa được làm tròn gần nhất là 502.356 VND. Nếu sản phẩm áp dụng rate riêng cho từng lần nộp, hoặc ngày hiệu lực được tính từ ngày kế tiếp, kết quả phải được tính lại theo các điều khoản đó.

### 7.2. Không tính lãi cho khoản nộp thêm trước ngày nộp

Khoản 50 triệu nộp ngày 11/07 chỉ bắt đầu được tính lãi từ ngày hiệu lực theo sản phẩm. Không được lấy số dư 150 triệu nhân với toàn bộ 31 ngày của tháng.

### 7.3. Không tính lãi cho khoản đã rút sau ngày hiệu lực

Khoản 30 triệu rút ngày 21/07 không còn nằm trong principal tính lãi từ ngày hiệu lực rút nếu sản phẩm dùng quy ước ngày như ví dụ. Nếu giao dịch chỉ được yêu cầu nhưng chưa có hiệu lực, phải tiếp tục theo dõi theo trạng thái thực tế; không giảm principal chỉ vì khách hàng đã tạo yêu cầu.

### 7.4. Rate có thể khác nhau theo tranche

Một số sản phẩm giữ rate riêng cho từng khoản nộp thêm. Khi đó không thể chỉ cộng principal thành một số dư rồi nhân một rate chung. Phải tính theo từng tranche hoặc theo bảng rate áp dụng được quy định trong hợp đồng.

## 8. Nộp thêm giữa kỳ: xử lý theo tranche

Nộp thêm tiền không tự động làm thay đổi gốc của khoản gửi đang tồn tại. Trước khi tính lãi, xác định sản phẩm có cho phép top-up và khoản nộp thêm là:

- Một tranche mới trong cùng hợp đồng.
- Một khoản tiền gửi mới có mã hợp đồng riêng.
- Một lần tăng principal của khoản gửi linh hoạt theo điều khoản.

### 8.1. Ví dụ tranche mới

Giả sử khách hàng có khoản gửi ban đầu 300 triệu đồng từ 01/04, rate 5,00%/năm, đáo hạn 01/10. Ngày 01/06 khách hàng nộp thêm 100 triệu. Điều khoản quy định khoản nộp thêm là tranche mới, rate 4,80%/năm và cùng ngày đáo hạn 01/10.

| Tranche | Principal | Ngày bắt đầu | Ngày kết thúc | Rate | Số ngày theo giả định |
|---|---:|---|---|---:|---:|
| T1 | 300.000.000 | 01/04 | 01/10 | 5,00% | 183 |
| T2 | 100.000.000 | 01/06 | 01/10 | 4,80% | 122 |

Lãi T1:

\[
I_1 = 300.000.000 \times 0,05 \times \frac{183}{365}
\]

Lãi T2:

\[
I_2 = 100.000.000 \times 0,048 \times \frac{122}{365}
\]

Tổng lãi là \(I_1 + I_2\). Không áp rate 5,00% cho tranche T2 nếu hợp đồng đã quy định 4,80%.

### 8.2. Nộp thêm không được backdate tùy ý

Nếu tiền vào tài khoản ngày 03/06 nhưng khách hàng yêu cầu tính lãi từ 01/06, chỉ áp dụng ngày 01/06 nếu điều khoản và bằng chứng giá trị tiền cho phép. Không dùng ngày khách hàng tạo yêu cầu thay cho ngày tiền thực sự đủ điều kiện tính lãi.

### 8.3. Mỗi tranche cần theo dõi riêng

Một tranche nên có principal, currency, start date, value date, maturity date, rate, rate type, interest method, payment instruction và trạng thái riêng. Khi rút một phần, phải xác định rút từ tranche nào theo quy tắc allocation của sản phẩm.

### 8.4. Rút tiền từ nhiều tranche

Nếu khách hàng yêu cầu rút 120 triệu trong khi có hai tranche 100 triệu và 200 triệu, hệ thống phải áp dụng quy tắc chọn tranche được công bố: khách hàng chỉ định tranche, FIFO, LIFO hoặc cách khác. Không tự chọn tranche có lãi suất thấp nhất/cao nhất để tối ưu cho ngân hàng hoặc khách hàng nếu không có quy tắc.

## 9. Rút một phần và rút trước hạn

Rút một phần làm giảm principal còn lại; rút trước hạn có thể làm thay đổi rate trên phần được rút. Hai khái niệm liên quan nhưng không đồng nhất: rút một phần có thể xảy ra đúng ngày cho phép; rút trước hạn là rút trước maturity.

### 9.1. Điều kiện cho phép rút một phần

Kiểm tra:

- Sản phẩm có cho phép partial withdrawal không.
- Số tiền tối thiểu mỗi lần rút.
- Principal còn lại tối thiểu sau rút.
- Số lần rút tối đa trong kỳ.
- Có cần giữ lại một tranche hoặc số tiền tối thiểu không.
- Phần rút được tính lãi suất nào và từ mốc nào.
- Phần còn lại có giữ maturity/rate cũ không.
- Có phí, điều kiện xác thực hoặc phê duyệt đặc biệt không.

### 9.2. Phần rút trước hạn

Tùy sản phẩm, phần rút có thể được tính lại lãi từ ngày gửi đến ngày rút theo rate không kỳ hạn hoặc rate rút trước hạn được công bố. Không lấy lãi kỳ hạn đã tạm tính cho phần đó nếu điều khoản yêu cầu tính lại.

### 9.3. Phần gốc còn lại

Phần còn lại có thể tiếp tục hưởng rate kỳ hạn ban đầu nếu:

- Sản phẩm cho phép partial withdrawal.
- Principal còn lại đạt mức tối thiểu.
- Khoản gửi chưa vi phạm điều kiện khác.
- Không có thay đổi hợp đồng làm thay đổi rate/maturity.

Nếu principal còn lại dưới mức tối thiểu, sản phẩm có thể yêu cầu tất toán toàn bộ hoặc chuyển phần còn lại sang loại tiền gửi khác theo thỏa thuận. Phải xử lý đúng rule; không tự giữ rate kỳ hạn cho phần không đủ điều kiện.

### 9.4. Rút toàn bộ trước hạn

Nếu khách hàng tất toán toàn bộ, không còn principal tiếp tục hưởng rate kỳ hạn đến maturity. Tính lãi theo điều khoản tất toán trước hạn cho toàn bộ gốc và chốt số tiền thanh toán. Cần xác định lãi đã trả định kỳ trước đó có phải thu hồi/đối trừ không.

### 9.5. Rút sau ngày đáo hạn

Nếu khách hàng không tất toán đúng ngày maturity, khoản tiền có thể được tự tái tục hoặc chuyển sang tiền gửi không kỳ hạn theo điều khoản. Xác định trạng thái sau maturity và rate áp dụng cho thời gian chờ; không kéo dài rate cũ vô thời hạn nếu hợp đồng không quy định.

## 10. Thay đổi lãi suất giữa kỳ

Rate có thể cố định cho toàn kỳ, thả nổi theo chỉ số, điều chỉnh theo bậc số dư hoặc được cập nhật khi tái tục. Cách tính phải theo loại rate và ngày hiệu lực.

### 10.1. Rate cố định

Nếu rate được cố định cho toàn kỳ, thay đổi bảng lãi suất niêm yết sau ngày mở không tự động làm thay đổi rate của khoản gửi đang chạy. Chỉ thay đổi nếu hợp đồng có điều khoản cho phép và sự kiện kích hoạt đã xảy ra.

### 10.2. Rate thả nổi

Nếu rate được điều chỉnh theo chỉ số hoặc lịch định kỳ, lưu rate cũ, rate mới, nguồn tham chiếu, ngày xác định và ngày hiệu lực. Tính lãi thành các đoạn trước/sau ngày hiệu lực.

### 10.3. Rate bậc thang theo principal

Nếu rate phụ thuộc số dư, phải xác định số dư dùng để chọn bậc:

- Principal đầu ngày.
- Principal cuối ngày.
- Số dư bình quân.
- Tổng principal của hợp đồng hoặc từng tranche.

Nếu một khoản rút làm principal xuống bậc thấp hơn, phải xác định rate mới áp dụng từ ngày nào. Không tự áp rate thấp hơn hồi tố cho những ngày trước biến động nếu điều khoản không quy định.

### 10.4. Rate ưu đãi theo điều kiện

Nếu rate ưu đãi phụ thuộc duy trì số dư tối thiểu hoặc điều kiện khách hàng, cần xác định ngày điều kiện được kiểm tra và hậu quả khi không còn đáp ứng. Không thu hồi lãi đã phát sinh nếu điều khoản không cho phép.

## 11. Lãi trả định kỳ, lãi nhập gốc và lãi cuối kỳ

Thời điểm trả lãi ảnh hưởng đến nghĩa vụ phải trả và principal tính lãi tiếp theo.

| Cách trả lãi | Xử lý principal | Điểm cần kiểm tra |
|---|---|---|
| Trả lãi cuối kỳ | Principal giữ nguyên đến maturity | Tính tổng lãi cho từng khoảng và chi trả khi đáo hạn |
| Trả lãi hàng tháng/quý | Lãi được chi trả ra tài khoản nhận; không tự nhập gốc | Ngày trả, số lãi, tài khoản nhận và việc điều chỉnh khi rút trước hạn |
| Lãi nhập gốc | Lãi đến kỳ được cộng vào principal | Ngày nhập gốc, rate từ ngày đó và tránh cộng lãi hai lần |
| Lãi trả trước | Một phần lãi được chi trước theo sản phẩm | Cách xử lý khi rút trước hạn/tất toán và khoản lãi phải thu hồi |

### 11.1. Lãi nhập gốc

Nếu 400 triệu được nhập lãi 5 triệu vào ngày 01/07, principal mới có thể là 405 triệu từ ngày hiệu lực nhập gốc. Phải xác định 5 triệu đã được ghi Có vào principal chưa; nếu đã nhập gốc, không đồng thời giữ nguyên khoản phải trả lãi 5 triệu như chưa thanh toán.

### 11.2. Rút gốc sau khi đã trả lãi định kỳ

Nếu khách hàng rút một phần gốc giữa kỳ nhưng đã nhận lãi tháng trước, xác định khoản lãi đã trả thuộc khoảng nào và có phải điều chỉnh lại cho phần rút hay không. Không tự thu hồi lãi đã trả nếu điều khoản không quy định.

### 11.3. Lãi phải trả và lãi đã trả

Phân biệt:

- Interest accrued: lãi đã phát sinh đến ngày báo cáo.
- Interest payable: lãi đã được ghi nhận là nghĩa vụ phải trả.
- Interest paid: lãi đã chuyển cho khách hàng.
- Interest capitalized: lãi đã nhập vào principal.
- Interest reversed/adjusted: lãi được đảo hoặc điều chỉnh có reference.

Các trạng thái này không được cộng trùng trong tổng nghĩa vụ.

## 12. Hạch toán tiền gửi khi principal thay đổi

Tiền gửi khách hàng thường là khoản nợ phải trả của ngân hàng. Bút toán cụ thể phụ thuộc chart of accounts và chính sách kế toán, nhưng phải giữ được principal, lãi phải trả, tiền đã chi và các lần điều chỉnh.

### 12.1. Nhận tiền gửi ban đầu

Khách hàng nộp 600 triệu vào khoản tiền gửi:

| Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền mặt/tiền thanh toán nhận vào | 600.000.000 | |
| Tiền gửi có kỳ hạn khách hàng | | 600.000.000 |
| **Tổng** | **600.000.000** | **600.000.000** |

### 12.2. Rút một phần principal

Ngày 01/06, khách hàng rút 200 triệu:

| Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi có kỳ hạn khách hàng | 200.000.000 | |
| Tiền mặt/tiền thanh toán chi ra | | 200.000.000 |
| **Tổng** | **200.000.000** | **200.000.000** |

Principal khoản gửi còn 400 triệu. Nếu sản phẩm yêu cầu chuyển phần còn lại sang tài khoản/tranche mới, cần có journal và liên kết hợp đồng tương ứng.

### 12.3. Ghi nhận lãi phần rút

Theo ví dụ, lãi phần rút là 66.849 VND. Khi ghi nhận nghĩa vụ lãi:

| Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Chi phí lãi tiền gửi | 66.849 | |
| Lãi phải trả khách hàng | | 66.849 |

Khi chi trả lãi:

| Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Lãi phải trả khách hàng | 66.849 | |
| Tiền mặt/tiền thanh toán chi ra | | 66.849 |

### 12.4. Ghi nhận lãi phần còn lại

Lãi 10.428.493 VND của phần 400 triệu được ghi nhận theo lịch accrual của ngân hàng. Bảng dưới minh họa bút toán tổng hợp tại ngày đáo hạn; thực tế có thể đã ghi nhận dồn tích hàng ngày/tháng:

| Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Chi phí lãi tiền gửi | 10.428.493 | |
| Lãi phải trả khách hàng | | 10.428.493 |

Khi đáo hạn và chi principal cùng lãi:

| Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi có kỳ hạn khách hàng | 400.000.000 | |
| Lãi phải trả khách hàng | 10.428.493 | |
| Tiền mặt/tiền thanh toán chi ra | | 410.428.493 |
| **Tổng** | **410.428.493** | **410.428.493** |

### 12.5. Đối chiếu sổ phụ và GL

Sổ phụ khoản gửi phải phản ánh principal 600 triệu sau khi mở, 400 triệu sau rút và 0 sau tất toán. Lãi đã trả 66.849 ở ngày rút và 10.428.493 ở ngày đáo hạn phải được theo dõi riêng. Tổng chi tiền thực tế trong ví dụ là 610.495.342 VND.

Các tài khoản GL minh họa không thay thế chart of accounts thực tế. Nếu ngân hàng dùng tài khoản trung gian, tài khoản lãi dồn tích hoặc quy trình posting khác, phải đối chiếu đủ các dòng tương ứng.

## 13. Lãi gộp, khấu trừ và tiền khách hàng thực nhận

Tiền lãi tính theo công thức là lãi gộp. Tiền khách hàng thực nhận có thể khác nếu sản phẩm có khoản khấu trừ hợp lệ như thuế, phí hoặc bù trừ khoản phải thu.

\[
Net\ Interest = Gross\ Interest - Tax - Fee - Other\ Authorized\ Deductions
\]

Chỉ áp dụng thành phần khấu trừ khi có căn cứ trong quy định, hợp đồng hoặc chính sách được phê duyệt. Không tự đặt tỷ lệ thuế/phí trong bài toán nếu đề bài không cung cấp.

### 13.1. Phân biệt principal và interest

Khi khách hàng rút 200 triệu gốc và 66.849 đồng lãi, hai thành phần phải được thể hiện riêng trên xác nhận giao dịch và sổ phụ. Không ghi toàn bộ 200.066.849 đồng là principal đã rút.

### 13.2. Phí rút trước hạn

Nếu sản phẩm có phí rút trước hạn, phí phải được tính riêng với lãi suất rút trước hạn. Không giảm principal để bù phí nếu không có rule phân loại. Xác định phí thu từ tài khoản thanh toán hay khấu trừ vào tiền chi.

### 13.3. Thuế trên tiền lãi

Nếu có nghĩa vụ khấu trừ thuế, xác định cơ sở tính, thời điểm khấu trừ, đồng tiền và chứng từ. Không trộn thuế vào rate hoặc thay đổi gross interest để che khoản khấu trừ.

## 14. Tất toán, tái tục và kỳ tiếp theo

Ngày đáo hạn là mốc kết thúc kỳ gửi và chốt nghĩa vụ theo điều khoản. Sau đó khoản gửi có thể được tất toán, tự tái tục principal hoặc tái tục cả principal và lãi.

### 14.1. Tất toán principal và lãi

Nếu khách hàng tất toán, principal còn lại và lãi chưa trả được thanh toán theo chỉ thị. Kiểm tra các khoản rút trước đó đã được trừ khỏi principal; không trả lại số tiền gốc đã rút giữa kỳ.

### 14.2. Tái tục principal

Nếu chỉ tái tục principal, lãi kỳ trước được chuyển vào tài khoản nhận hoặc giữ ở trạng thái phải trả theo điều khoản. Kỳ mới bắt đầu với principal còn lại và rate áp dụng tại ngày tái tục.

### 14.3. Tái tục principal cộng lãi

Nếu tái tục cả gốc và lãi, xác định lãi nào đủ điều kiện nhập gốc, ngày hiệu lực, kỳ hạn và rate mới. Không dùng rate kỳ cũ cho kỳ mới trừ khi điều khoản có quy định.

### 14.4. Phần gốc còn lại sau rút một phần

Nếu partial withdrawal được phép và phần còn lại giữ maturity cũ, không tự đặt lại ngày đáo hạn từ ngày rút. Nếu sản phẩm yêu cầu tạo tranche mới, maturity có thể khác; phải theo điều khoản.

### 14.5. Không tái tục khi khoản gửi còn tranh chấp

Nếu có lệnh rút/tất toán đang UNKNOWN hoặc correction case chưa hoàn tất, không tự tái tục hoặc chi trả lần nữa trước khi xác định trạng thái. Giữ nguyên reference và xử lý theo quyền/phê duyệt.

## 15. Sai lệch thường gặp khi principal thay đổi

| Sai lệch | Dấu hiệu | Tác động | Cách rà soát |
|---|---|---|---|
| Dùng principal cuối kỳ cho toàn kỳ | Lãi tính thấp khi đã nộp thêm hoặc sai khi đã rút | Lãi khách hàng không đúng | Dựng lại principal theo từng ngày/đoạn |
| Dùng principal đầu kỳ cho toàn kỳ | Không phản ánh các lần rút | Có thể trả thừa lãi | Đối chiếu value date và withdrawal event |
| Top-up bị áp rate cũ | Khoản nộp thêm có rate riêng nhưng bị gộp | Lãi sai tranche | Kiểm tra deal/tranche ID và rate snapshot |
| Rút một phần bị coi là tất toán toàn bộ | Phần còn lại bị đóng hoặc mất rate | Sai quyền lợi khách hàng | Kiểm tra product rule và residual principal |
| Rút trước hạn nhưng vẫn hưởng full term rate | Không áp early withdrawal rate cho phần rút | Trả lãi vượt điều khoản | Tính lại phần rút theo rate đúng |
| Phần còn lại bị áp early rate | Rate rút trước hạn áp nhầm cho toàn bộ principal | Trả thiếu lãi | Tách principal đã rút và principal còn lại |
| Sai ngày hiệu lực | Dùng ngày tạo yêu cầu thay ngày value date | Lãi lệch một hoặc nhiều ngày | Kiểm tra cutoff, holiday và event timeline |
| Tính trùng ngày | Ngày kết thúc đoạn trước cũng tính vào đoạn sau | Lãi thừa | Dùng quy tắc khoảng ngày thống nhất |
| Bỏ sót ngày | Cả hai đoạn đều loại một ngày | Lãi thiếu | Kiểm tra boundary của từng đoạn |
| Sai mẫu số | Actual/360 bị tính Actual/365 | Lãi sai | Đối chiếu day-count basis của sản phẩm |
| Rate mới áp hồi tố | Rate điều chỉnh từ ngày sau nhưng dùng từ đầu kỳ | Sai lãi | Kiểm tra effective date và rate history |
| Lãi nhập gốc hai lần | Lãi vừa payable vừa cộng principal | Nghĩa vụ bị ghi trùng | Đối chiếu interest capitalization event |
| Rút gốc nhưng không giảm principal | Sổ phụ vẫn giữ gốc cũ | Có thể trả gốc hai lần | Đối chiếu debit principal và payout |
| Rút gốc nhưng không tính lại lãi | Lãi tiếp tục trên số tiền đã rút | Trả thừa lãi | Rebuild interest segments |
| Reversal không đảo đúng interest | Principal được đảo nhưng lãi cũ còn hiệu lực | Số dư lãi sai | Đối chiếu journal principal/interest liên quan |
| Hai lần rút bị xử lý trùng | Cùng withdrawal ID tạo hai payout | Ghi Nợ principal hai lần | Tra cứu idempotency key và payout reference |
| Hai lần rút độc lập bị gộp | Hai request riêng cùng amount bị coi là retry | Bỏ sót giao dịch hợp lệ | Kiểm tra instruction ID, mandate và approval |

## 16. Đối soát hồ sơ khoản gửi có biến động gốc

Đối soát cần nối hợp đồng, lịch sử biến động principal, engine tính lãi, sổ phụ, GL và dòng tiền chi trả.

| Nguồn | Dữ liệu cần kiểm tra |
|---|---|
| Deposit contract | Product code, principal ban đầu, term, rate, day-count, withdrawal/top-up rules |
| Deposit account/subledger | Principal hiện tại, tranche, value date, maturity, status |
| Principal movement | Deposit/top-up/partial withdrawal/full closure, amount, effective date |
| Rate history | Rate type, rate value, source, effective date, approval/version |
| Interest calculation | Period segments, principal, rate, days, basis, gross interest, rounding |
| Interest payable | Accrued, paid, capitalized, reversed/adjusted amount |
| Customer instruction | Withdrawal/top-up/renewal request, ID, payload, channel and timestamp |
| Approval | Maker/checker, authority, limit, approval version and result |
| Journal/GL | Principal debit/credit, interest expense/payable, payout, reversal and adjustment |
| Payment/cash | Cash or transfer payout, payment ID, settlement status, receipt |
| Statement/advice | Principal movement, interest gross/net, fee/tax and value date |
| Exception/case | Difference, owner, age, evidence and resolution |

### 16.1. Đối chiếu principal

Với từng khoản gửi/tranche:

\[
Closing\ Principal = Opening\ Principal + Deposits - Withdrawals + Authorized\ Principal\ Adjustments
\]

Không đưa lãi chưa nhập gốc vào principal. Nếu lãi đã capitalized, phải có event/journal tương ứng và ngày hiệu lực.

### 16.2. Đối chiếu interest

Tính lại lãi độc lập từ lịch sử principal/rate/day-count. So sánh gross interest tính lại với engine result, interest payable, interest paid và capitalized interest. Sai lệch phải được phân loại theo principal, rate, day count, rounding, tax/fee hoặc trạng thái payment.

### 16.3. Đối chiếu tiền chi trả

Principal payout và interest payout phải được phân tách. Nếu khách hàng rút 200 triệu và nhận lãi 66.849, payment/cash record cần cho thấy tổng chi 200.066.849 nhưng principal giảm đúng 200 triệu và interest payable giảm đúng 66.849.

### 16.4. Đối chiếu theo ngày

Mỗi principal movement phải có transaction date, posting date và value date nếu khác nhau. Rebuild số dư theo ngày hiệu lực; không dùng thứ tự file đến hệ thống thay cho ngày hiệu lực nghiệp vụ.

### 16.5. Đối chiếu cuối ngày

Cuối ngày cần đối chiếu số dư principal theo tranche, lãi dồn tích, lãi đã trả, lãi nhập gốc, các khoản rút pending/UNKNOWN và tiền chi ra. Các yêu cầu chưa hoàn tất phải có trạng thái, owner và deadline; không được tính như đã rút hoặc đã trả nếu chưa có sự kiện hiệu lực.

## 17. Retry, giao dịch độc lập và chống chi trả trùng

Với khoản gửi, các hành động nộp thêm/rút một phần/tất toán có thể làm thay đổi principal và phát sinh dòng tiền. Cần phân biệt retry cùng yêu cầu với hai yêu cầu hợp lệ riêng biệt.

| Tình huống | Dấu hiệu | Cách xử lý |
|---|---|---|
| Retry cùng yêu cầu rút | Cùng withdrawal instruction ID/idempotency key và payload | Tra cứu yêu cầu gốc; không giảm principal/chi tiền lần hai |
| Retry cùng yêu cầu nộp thêm | Cùng deposit/top-up ID và amount/currency | Chỉ ghi nhận một lần tăng principal |
| Cùng ID nhưng amount khác | Payload xung đột | Từ chối conflict; không ghi đè |
| Hai yêu cầu rút độc lập | Hai instruction ID riêng, có thể cùng amount | Kiểm tra tổng principal khả dụng và điều kiện sản phẩm; xử lý riêng |
| Hai lần nộp độc lập | Hai deposit/top-up reference riêng | Tính ngày bắt đầu và rate đúng cho từng tranche |
| Một yêu cầu rút chia nhiều lần chi | Một instruction, nhiều payout installment được phép | Theo dõi amount đã chi và còn phải chi; không coi installment là request mới |
| Một yêu cầu rút đã UNKNOWN | Chưa rõ payout đã đi hay chưa | Tra cứu payment/cash reference trước khi retry |
| Tất toán rồi gửi lại lệnh rút | Khoản gửi đã đóng | Trả trạng thái đã tất toán; không chi lần nữa |

### 17.1. Ví dụ retry cùng lệnh rút

Khách hàng yêu cầu rút 200 triệu từ khoản gửi TD-260401-0088 bằng instruction WD-1001. Hệ thống đã ghi giảm principal và tạo payout, nhưng kênh bị timeout trước khi hiển thị biên nhận. Khi khách hàng gửi lại cùng WD-1001, hệ thống phải trả trạng thái hiện có. Không được giảm principal thêm 200 triệu hoặc chi thêm một lần.

### 17.2. Ví dụ hai lệnh rút độc lập

Khách hàng có principal 400 triệu còn lại và tạo hai lệnh riêng: WD-1002 rút 50 triệu, WD-1003 rút 70 triệu. Nếu sản phẩm cho phép, số dư đủ và hai lệnh được phê duyệt, tổng principal giảm 120 triệu; còn lại 280 triệu. Hai lệnh có cùng tài khoản tiền gửi nhưng ID riêng, phải được xử lý và đối soát riêng.

### 17.3. Cùng số tiền không chứng minh retry

Hai lệnh rút 50 triệu có thể là hai nhu cầu độc lập. Không gộp theo amount, tài khoản và thời gian gần nhau. Cần kiểm tra instruction ID, payload, phiên bản, approval, tranche và payout reference.

### 17.4. Retry hành động ghi lãi

Nếu batch tính lãi hoặc action trả lãi bị chạy lại, cùng kỳ/tranche không được tạo hai khoản interest payable hoặc hai payout. Mỗi interest accrual/payment cần kỳ tính, tranche, calculation run ID và idempotency reference riêng.

## 18. Giao dịch UNKNOWN và xử lý ngoại lệ

UNKNOWN xảy ra khi ngân hàng chưa xác định được yêu cầu nộp/rút/tất toán đã tạo tác động tài chính cuối cùng hay chưa. Timeout ở kênh không chứng minh lệnh thất bại; trạng thái đã ghi sổ cũng không tự chứng minh tiền đã được chi.

### 18.1. Các tình huống

- Yêu cầu rút đã gửi nhưng chưa có phản hồi cuối.
- Principal đã giảm nhưng payout chưa có xác nhận.
- Payout đã thực hiện nhưng subledger chưa cập nhật.
- Yêu cầu top-up đã nhận tiền nhưng tranche chưa được tạo.
- Lãi đã ghi phải trả nhưng chưa rõ payout đã đi hay chưa.
- Batch tính lãi chạy lại sau timeout.
- Lệnh rút bị gửi lại với ID khác trong khi lệnh gốc đang UNKNOWN.

### 18.2. Quy tắc xử lý

1. Giữ nguyên instruction ID, deposit account ID, tranche ID và payout reference.
2. Tra cứu event log, principal movement, journal, cash/payment status và statement.
3. Xác định principal đã tăng/giảm chưa; lãi đã accrued/paid/capitalized chưa.
4. Không giảm principal hoặc chi tiền lần hai khi chưa xác định kết quả lệnh gốc.
5. Không ghi tăng principal lần hai khi tiền nộp thêm đã được nhận và hạch toán.
6. Nếu giao dịch thành công, cập nhật trạng thái lệnh gốc và hoàn tất các bước còn thiếu theo quy trình.
7. Nếu thất bại cuối, giữ nguyên principal hoặc khôi phục theo bút toán có tham chiếu.
8. Nếu chưa rõ, giữ UNKNOWN, gán owner, tuổi ngoại lệ và deadline tra soát.

### 18.3. Principal đã giảm nhưng payout UNKNOWN

Không tự ghi tăng principal trở lại chỉ vì payout chưa có ACK. Tiền có thể đã được chi qua kênh nhưng phản hồi chậm. Tra cứu payout/cash journal và xác nhận dòng tiền trước khi quyết định reversal.

### 18.4. Tiền đã nhận nhưng tranche UNKNOWN

Nếu tiền nộp thêm đã vào tài khoản ngân hàng nhưng tranche chưa được tạo, cần giữ khoản tiền ở trạng thái chờ phân bổ theo quy trình. Không tạo top-up mới bằng ID khác và không tính lãi từ ngày sớm hơn ngày giá trị được xác nhận.

### 18.5. Lãi UNKNOWN

Nếu chưa rõ lãi đã được trả hay chưa, đối chiếu interest payable, payment reference và tài khoản nhận. Không tạo payout thứ hai chỉ vì kênh chưa nhận được thông báo thành công.

## 19. Tải cao, độ trễ và tính đúng của principal/lãi

Trong các đợt đáo hạn, ngày trả lãi hoặc chiến dịch nộp/rút, nhiều yêu cầu có thể tác động đồng thời đến cùng một khoản gửi. Hệ thống phải giữ đúng thứ tự hiệu lực, principal còn lại, rate, số ngày, lãi phải trả và trạng thái payout.

### 19.1. Độ trễ cần theo dõi

- Thời gian nhận yêu cầu nộp thêm/rút/tất toán.
- Thời gian xác định value date và điều kiện sản phẩm.
- Thời gian kiểm tra principal tối thiểu và số dư có thể rút.
- Thời gian ghi principal movement vào subledger/GL.
- Thời gian tính lại lãi sau biến động principal.
- Thời gian ghi nhận interest payable và tạo payout.
- Thời gian đồng bộ statement/biên nhận.
- Thời gian đối soát các yêu cầu pending/UNKNOWN.

Chỉ tiêu p95/p99 cần được xác định theo kênh, loại sản phẩm và tải tại ngày đáo hạn. Trạng thái hiển thị có thể chậm trong giới hạn SLA, nhưng principal và lãi không được thay đổi hai lần hoặc áp dụng sai ngày hiệu lực để cải thiện tốc độ phản hồi.

### 19.2. Nhiều lệnh cùng khoản gửi

- Hai lệnh rút độc lập phải kiểm tra principal khả dụng lũy kế.
- Retry cùng withdrawal ID chỉ có một principal movement và một payout effect.
- Hai lệnh top-up độc lập phải có hai reference/tranche hoặc hai movement riêng.
- Không cho hai lệnh cùng đọc principal cũ rồi cùng rút vượt số dư.
- Reservation rút tiền phải được chuyển thành principal debit hoặc giải phóng đúng một lần.
- Principal đã giảm không được tiếp tục tính lãi sau ngày hiệu lực rút.
- Principal đã nộp thêm chỉ được tính lãi từ ngày hiệu lực hợp lệ.
- Lãi nhập gốc không được vừa giữ payable vừa cộng vào principal.
- Một calculation run retry không được tạo accrual/payout trùng.
- Một tranche không được bị tất toán hai lần.

### 19.3. Kiểm tra số dư trước khi rút

Trước khi chấp nhận nhiều lệnh rút, xác định principal đã bị giữ cho các lệnh pending và principal đã rút. Số tiền có thể rút phải tính lũy kế theo quy tắc sản phẩm và trạng thái từng lệnh. Nếu tổng yêu cầu vượt phần có thể rút hoặc làm principal còn lại dưới mức tối thiểu, xử lý theo thứ tự/ưu tiên được công bố; không tự chọn lệnh để từ chối mà không có quy tắc.

### 19.4. Tính lại lãi sau biến động

Khi principal movement được xác nhận, calculation engine phải sử dụng đúng ngày hiệu lực và chia lại các khoảng tính lãi. Một movement đến muộn có thể làm thay đổi lãi đã tạm tính; cần tạo adjustment/recalculation có reference, không ghi đè kết quả cũ mà mất dấu vết.

### 19.5. Batch chạy lại và idempotency

Chạy lại batch accrual hoặc batch payout không được tạo thêm interest payable, principal movement hay payout cho cùng kỳ/tranche. Mỗi calculation run phải xác định dữ liệu đầu vào, ngày cutoff, rate version và các event đã xử lý. Nếu dữ liệu thay đổi sau lần chạy, tạo lần tính lại có version và adjustment rõ ràng.

## 20. Quy trình rà soát một khoản gửi có biến động gốc

1. Xác định product code, hợp đồng, khoản gửi/tranche và kỳ hạn.
2. Lấy principal ban đầu, ngày mở, maturity, currency và rate đã chấp nhận.
3. Lấy toàn bộ event nộp thêm, rút một phần, tất toán, nhập lãi và điều chỉnh.
4. Xác định transaction date, posting date và value date của từng event.
5. Kiểm tra event nào đã có hiệu lực, event nào còn pending/UNKNOWN.
6. Dựng principal theo từng khoảng ngày và tranche.
7. Lấy rate history và day-count basis theo từng khoảng.
8. Tính lại số ngày theo boundary của sản phẩm.
9. Tính lại gross interest từng đoạn; áp dụng rounding đúng quy tắc.
10. Đối chiếu early withdrawal interest, residual principal và interest payable.
11. Kiểm tra lãi đã trả, lãi nhập gốc, phí/thuế và khoản khấu trừ.
12. Đối chiếu journal principal, interest expense/payable và payout.
13. Tính số dư principal cuối và tiền khách hàng thực nhận.
14. Phân loại mismatch theo principal, rate, day count, date, rounding hoặc duplicate.
15. Xác định hành động sửa, thẩm quyền và reference; chạy lại đối soát sau xử lý.

### 20.1. Bảng làm việc cho reviewer

| Khoản/tranche | Từ ngày | Đến trước ngày | Principal | Rate | Basis | Số ngày | Lãi tính lại |
|---|---|---|---:|---:|---|---:|---:|
| Phần còn lại | 01/04 | 01/10 | 400.000.000 | 5,20% | Actual/365 | 183 | 10.428.493,15 |
| Phần đã rút | 01/04 | 01/06 | 200.000.000 | 0,20% | Actual/365 | 61 | 66.849,32 |

Reviewer cần bổ sung rate source, product rule, value date, calculation run ID, rounding mode, journal ID và trạng thái payout lấy từ hệ thống thực tế. Bảng trên chỉ là phép tính theo giả định case study.

## 21. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Mở khoản tiền gửi có kỳ hạn gốc 600 triệu | Lưu principal, currency, start date, maturity, rate và product code |
| AC-02 | Sản phẩm không cho phép top-up giữa kỳ | Từ chối cộng trực tiếp vào principal; hướng dẫn mở khoản/tranche mới theo rule |
| AC-03 | Sản phẩm cho phép top-up | Ghi nhận movement/tranche, amount và value date theo hợp đồng |
| AC-04 | Nộp thêm 100 triệu vào tranche có rate riêng | Tính lãi từ ngày hiệu lực và áp rate của tranche đó |
| AC-05 | Nộp thêm tiền sau cutoff | Áp dụng value date theo cutoff; không tự backdate |
| AC-06 | Rút một phần trên sản phẩm cho phép | Principal giảm đúng amount từ ngày hiệu lực; phần còn lại được kiểm tra điều kiện tối thiểu |
| AC-07 | Rút một phần trên sản phẩm không cho phép | Không tự thực hiện partial withdrawal; áp dụng quy tắc tất toán/sản phẩm |
| AC-08 | Rút làm principal còn lại thấp hơn mức tối thiểu | Áp dụng đúng quy tắc tất toán hoặc chuyển loại sản phẩm |
| AC-09 | Phần rút trước hạn có rate 0,20% | Tính lãi phần rút theo rate và số ngày đã quy định trong case |
| AC-10 | Phần còn lại giữ rate kỳ hạn 5,20% | Tính lãi phần còn lại theo rate kỳ hạn nếu đủ điều kiện |
| AC-11 | Tính lãi phần 200 triệu rút ngày 01/06 | Kết quả xấp xỉ 66.849,32 VND trước làm tròn theo Actual/365 |
| AC-12 | Tính lãi phần 400 triệu còn lại từ 01/04 đến 01/10 | Kết quả xấp xỉ 10.428.493,15 VND trước làm tròn theo Actual/365 |
| AC-13 | Tổng lãi case study trước thuế/phí | Xấp xỉ 10.495.342,47 VND trước làm tròn tổng |
| AC-14 | Chi trả phần rút ngày 01/06 | Principal 200 triệu và interest được thể hiện thành hai thành phần riêng |
| AC-15 | Đáo hạn phần còn lại | Chi principal 400 triệu và lãi còn lại; khoản gửi đóng đúng một lần |
| AC-16 | Ngày hiệu lực rút là 01/06 | Principal mới được áp dụng theo boundary của sản phẩm từ ngày đó |
| AC-17 | Yêu cầu rút tạo ngày 31/05 nhưng value date 01/06 | Tính lãi theo value date hợp lệ, lưu cả request time và effective date |
| AC-18 | Khoảng [01/04, 01/06) theo Actual/365 | Đếm 61 ngày theo giả định case |
| AC-19 | Khoảng [01/06, 01/10) theo Actual/365 | Đếm 122 ngày theo giả định case |
| AC-20 | Toàn kỳ [01/04, 01/10) | Đếm 183 ngày theo giả định case; không tính trùng ngày biên |
| AC-21 | Sản phẩm dùng Actual/360 | Chia cho 360, không tự thay bằng 365 |
| AC-22 | Sản phẩm dùng 30/360 | Áp dụng quy tắc điều chỉnh ngày cuối tháng đã cấu hình |
| AC-23 | Rate thay đổi giữa kỳ | Tách đoạn tại effective date của rate mới |
| AC-24 | Rate cố định nhưng bảng lãi suất niêm yết thay đổi | Không tự đổi rate khoản gửi đang chạy nếu hợp đồng không cho phép |
| AC-25 | Rate bậc thang theo principal | Chọn bậc theo số dư và thời điểm được quy định; không hồi tố trái điều khoản |
| AC-26 | Có nhiều tranche khác ngày mở | Tính lãi riêng theo start date, rate và maturity từng tranche |
| AC-27 | Rút từ nhiều tranche | Áp dụng đúng allocation rule như chỉ định tranche/FIFO/LIFO đã công bố |
| AC-28 | Lãi được trả hàng tháng | Ghi interest paid riêng; không tự cộng vào principal |
| AC-29 | Lãi được nhập gốc | Tăng principal từ ngày capitalization có hiệu lực; không giữ trùng interest payable |
| AC-30 | Rút gốc sau khi đã trả lãi định kỳ | Điều chỉnh lãi đã trả theo đúng điều khoản; không tự thu hồi |
| AC-31 | Phí rút trước hạn được áp dụng | Ghi phí riêng, không trộn vào principal hoặc gross interest |
| AC-32 | Có thuế/khấu trừ hợp lệ | Thể hiện gross interest, tax/fee và net payout riêng |
| AC-33 | Principal movement được ghi sổ | Sổ phụ và GL phản ánh đúng amount, account, currency và value date |
| AC-34 | Rút 200 triệu trong case study | Principal còn lại đúng 400 triệu |
| AC-35 | Đáo hạn case study | Principal sau tất toán bằng 0; không trả lại phần 200 triệu đã rút |
| AC-36 | Retry cùng withdrawal ID sau timeout | Trả trạng thái yêu cầu gốc; không giảm principal/chi tiền lần hai |
| AC-37 | Cùng withdrawal ID nhưng amount thay đổi | Từ chối payload conflict; không ghi đè lệnh gốc |
| AC-38 | Hai withdrawal ID riêng cùng khoản gửi | Kiểm tra principal khả dụng lũy kế và xử lý riêng nếu hợp lệ |
| AC-39 | Hai lệnh rút độc lập tổng vượt principal có thể rút | Chặn/điều phối theo rule; không chi vượt số dư |
| AC-40 | Retry cùng top-up ID | Chỉ ghi tăng principal/tranche một lần |
| AC-41 | Hai top-up ID riêng | Ghi nhận hai movement/tranche riêng theo ngày hiệu lực |
| AC-42 | Principal đã giảm nhưng payout UNKNOWN | Tra cứu payout; không tăng lại principal hoặc chi lần hai khi chưa có kết quả |
| AC-43 | Tiền top-up đã nhận nhưng tranche chưa tạo | Giữ trạng thái chờ phân bổ; không tạo top-up trùng |
| AC-44 | Batch tính lãi được retry | Không tạo duplicate accrual, interest payable hoặc payout |
| AC-45 | Calculation run được chạy lại sau thay đổi dữ liệu | Tạo version/adjustment có reference; giữ kết quả cũ để truy vết |
| AC-46 | Reversal principal withdrawal | Tham chiếu movement gốc; principal và lãi được tính lại theo ngày hiệu lực |
| AC-47 | Reversal interest payout | Đảo đúng interest payable/payment; không đảo principal nếu không liên quan |
| AC-48 | Ngày đáo hạn rơi vào ngày nghỉ | Áp dụng lịch và điều khoản; lưu maturity, posting và payout date riêng |
| AC-49 | Khoản gửi tự tái tục principal | Kỳ mới dùng principal đủ điều kiện và rate tại ngày tái tục |
| AC-50 | Khoản gửi tái tục principal cộng lãi | Chỉ nhập gốc phần lãi được phép; kỳ mới có rate/maturity đúng |
| AC-51 | Khoản gửi có tranh chấp/UNKNOWN tại maturity | Không tự chi/tái tục lần hai; giữ case và tra soát |
| AC-52 | Đối chiếu principal cuối ngày | Opening + deposits - withdrawals + authorized adjustments = closing principal |
| AC-53 | Đối chiếu interest | Tính lại theo principal/rate/day-count; phân biệt accrued, payable, paid và capitalized |
| AC-54 | Đối chiếu payout | Principal và interest tách riêng; payment/cash total khớp với hai thành phần |
| AC-55 | Nhiều lệnh cùng khoản gửi trong tải cao | Principal và available-to-withdraw được kiểm tra lũy kế; không vượt gốc |
| AC-56 | Nhiều yêu cầu có cùng amount nhưng ID riêng | Không gộp tự động; kiểm tra tính độc lập và approval |
| AC-57 | Dữ liệu principal movement đến muộn | Tính lại lãi theo value date và tạo adjustment có lineage |
| AC-58 | Rate source/version thay đổi | Lưu rate version và effective date dùng cho từng khoảng |
| AC-59 | Rounding theo ngày khác rounding cuối kỳ | Áp dụng đúng cấu hình sản phẩm; lưu precision và rounding mode |
| AC-60 | Đóng case đối soát khoản gửi | Principal, interest, journal, payout và exception khớp; mọi UNKNOWN còn lại có owner/deadline |

### Checklist dữ liệu cho khoản gửi có thay đổi principal

- Deposit account ID, contract ID, product code và currency.
- Principal ban đầu, principal hiện tại, principal tối thiểu và maturity.
- Tranche ID, start date, value date, maturity date và principal từng tranche.
- Mọi top-up, partial withdrawal, full withdrawal và principal adjustment.
- Instruction ID, idempotency key, payload version và trạng thái từng yêu cầu.
- Transaction date, posting date, effective/value date, cutoff và timezone.
- Rate type, rate value, rate source, rate version và effective date.
- Early withdrawal rate và rule áp dụng cho phần rút.
- Day-count basis, day boundary, interest method và compounding rule.
- Số ngày, principal tính lãi, rate, gross interest và phép tính từng đoạn.
- Rounding mode, currency precision và thời điểm làm tròn.
- Interest accrued, payable, paid, capitalized, reversed/adjusted.
- Phí, thuế, gross payout và net payout nếu có.
- Journal ID/line ID, principal debit/credit, interest expense/payable.
- Cash/payment ID, payout status, statement reference và receipt.
- Exception ID, UNKNOWN age, owner, SLA, next action và resolution.

Khi principal thay đổi giữa kỳ, phép tính lãi phải phản ánh đúng số tiền thực tế được hưởng lãi trong từng khoảng, đúng rate, đúng số ngày và đúng quy tắc sản phẩm. Mỗi lần nộp thêm/rút gốc phải có ngày hiệu lực và reference riêng; retry cùng yêu cầu chỉ tạo một tác động tài chính, còn hai yêu cầu độc lập phải được kiểm tra lũy kế theo principal, điều kiện rút và quyền phê duyệt.
