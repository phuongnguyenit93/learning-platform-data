# Lãi dự tính, lãi dự chi và lãi đã trả

Khi khách hàng gửi tiền, ngân hàng có thể hiển thị số lãi dự kiến nhận được, ghi nhận chi phí lãi phát sinh theo thời gian và đến kỳ mới thực tế trả hoặc nhập lãi vào tiền gửi. Ba trạng thái này liên quan cùng một khoản tiền gửi nhưng có ý nghĩa nghiệp vụ và kế toán khác nhau. Nhầm lẫn giữa chúng có thể khiến ngân hàng hiển thị sai quyền lợi khách hàng, ghi nhận chi phí hai lần, trả lãi trùng hoặc tính sai số dư tiền gửi sau ngày đáo hạn.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Lãi tiền gửi**. Nội dung tập trung vào cách phân biệt lãi dự tính, lãi dự chi và lãi đã trả; cách tính lãi theo số dư, lãi suất, ngày tính và điều khoản sản phẩm; cách ghi nhận bút toán và biến động số dư; cùng các trường hợp thay đổi lãi suất, gửi thêm/rút trước hạn, tái tục và đối soát. Kiến thức BA cơ bản không được nhắc lại. Các công thức và tài khoản kế toán trong ví dụ mang tính minh họa; khi triển khai phải áp dụng đúng hợp đồng tiền gửi, quy tắc ngày tính lãi, biểu lãi suất và chính sách kế toán của ngân hàng.

## 1. Phân biệt ba trạng thái lãi

Điểm phân biệt quan trọng nhất là **lãi dự tính là thông tin ước lượng**, **lãi dự chi là khoản chi phí đã phát sinh theo thời gian và được ghi nhận kế toán**, còn **lãi đã trả là khoản ngân hàng đã thực hiện nghĩa vụ trả cho khách hàng**.

| Trạng thái | Bản chất | Thời điểm hình thành | Tác động kế toán và số dư khách hàng |
|---|---|---|---|
| Lãi dự tính | Số tiền ước lượng khách hàng có thể nhận nếu giữ tiền theo các giả định | Khi tư vấn, mô phỏng, mở tiền gửi hoặc khách hàng xem trước ngày đáo hạn | Không tự tạo bút toán chi phí hoặc làm tăng số dư tài khoản |
| Lãi dự chi | Chi phí lãi ngân hàng đã tích lũy theo thời gian nhưng chưa thanh toán cho khách hàng | Theo ngày/kỳ tính lãi và quy tắc ghi nhận kế toán | Tăng chi phí lãi và khoản phải trả lãi; chưa nhất thiết làm tăng số dư tiền gửi hiển thị hoặc khả dụng của khách hàng |
| Lãi đã trả | Khoản lãi đã được thanh toán hoặc ghi Có cho khách hàng theo điều khoản | Đến kỳ trả, đáo hạn hoặc thời điểm trả lãi theo sản phẩm | Giảm khoản lãi phải trả; tăng tiền gửi của khách hàng hoặc chi tiền mặt/chuyển tiền ra ngoài |

### Lãi dự tính

Lãi dự tính thường được dùng để khách hàng so sánh kỳ hạn, số tiền gửi, lãi suất và phương thức nhận lãi. Con số này dựa trên giả định như:

- Khách hàng gửi đúng số tiền và ngày hiệu lực dự kiến.
- Tiền được duy trì trong toàn bộ kỳ hạn.
- Lãi suất áp dụng không thay đổi nếu sản phẩm có lãi suất thả nổi hoặc điều chỉnh.
- Không có rút trước hạn, tất toán sớm, thay đổi số dư hoặc thay đổi điều kiện hưởng lãi.
- Quy tắc ngày tính, số ngày trong kỳ và cách làm tròn đúng với hợp đồng.

Lãi dự tính có thể thay đổi khi ngày gửi thực tế, ngày giá trị, số tiền gốc hoặc lãi suất khác với dữ liệu mô phỏng. Đây không phải cam kết thanh toán độc lập nếu hợp đồng chưa được xác lập.

### Lãi dự chi

Lãi dự chi là phần chi phí lãi ngân hàng đã phát sinh do nhận và sử dụng nguồn vốn tiền gửi trong một khoảng thời gian. Ngân hàng ghi nhận chi phí theo thời gian dù khách hàng chỉ nhận tiền lãi vào cuối kỳ hoặc vào một ngày trả lãi định kỳ.

Ví dụ, khách hàng gửi 100.000.000 VND kỳ hạn 6 tháng, nhận lãi cuối kỳ. Sau 30 ngày, ngân hàng có thể đã ghi nhận lãi dự chi cho 30 ngày đã qua dù khách hàng chưa nhận đồng lãi nào. Khoản lãi dự chi thường được theo dõi trong tài khoản kế toán phải trả lãi/chi phí phải trả theo hệ thống tài khoản của ngân hàng. Nó không đồng nghĩa khách hàng đã có thể rút số lãi đó.

### Lãi đã trả

Lãi đã trả là phần lãi ngân hàng đã hoàn tất nghĩa vụ thanh toán theo cách thức được thỏa thuận:

- Ghi Có vào tài khoản thanh toán của khách hàng.
- Nhập vào gốc tiền gửi khi sản phẩm cho phép tái tục gốc và lãi.
- Trả bằng tiền mặt hoặc chuyển sang tài khoản khác theo quy trình.
- Trả định kỳ theo tháng/quý trong khi tiền gốc vẫn tiếp tục duy trì.

Sau khi trả lãi, cần có mã giao dịch, chứng từ, bút toán và thông tin người nhận. Một thông báo “lãi đã tính” hoặc “đến hạn trả lãi” chưa chứng minh tiền đã được thanh toán.

## 2. Vòng đời lãi của một khoản tiền gửi

Một khoản tiền gửi thường trải qua các giai đoạn: mô phỏng quyền lợi, xác lập hợp đồng, tích lũy lãi, chốt số lãi phải trả, thanh toán và tất toán/tái tục. Mỗi giai đoạn có dữ liệu và trạng thái riêng.

| Giai đoạn | Dữ liệu nghiệp vụ | Trạng thái lãi | Bằng chứng cần có |
|---|---|---|---|
| Tư vấn/mô phỏng | Số tiền, kỳ hạn dự kiến, lãi suất giả định, ngày gửi | Lãi dự tính | Kết quả mô phỏng và giả định |
| Mở tiền gửi | Hợp đồng, số tiền gốc, ngày hiệu lực, lãi suất, cách trả lãi | Lãi dự tính được xác lập theo điều khoản | Hợp đồng/chứng từ mở tiền gửi |
| Trong kỳ | Số dư gốc, ngày tính lãi, lãi suất hiệu lực, ngày giá trị | Lãi phát sinh và lãi dự chi | Bảng tính lãi, bút toán dự chi |
| Đến ngày trả lãi | Kỳ tính, điều kiện hưởng lãi, số lãi cuối cùng | Lãi phải trả được chốt | Bảng kê/phiếu tính lãi, kết quả kiểm tra |
| Thanh toán | Tài khoản nhận, phương thức trả, số tiền thực trả | Lãi đã trả | Mã giao dịch, chứng từ trả lãi, bút toán |
| Tái tục/tất toán | Quyết định khách hàng, gốc mới, lãi suất mới, kỳ hạn mới | Kết thúc lãi kỳ cũ; bắt đầu kỳ mới nếu tái tục | Chứng từ đáo hạn, tất toán hoặc tái tục |

Không dùng một trạng thái chung như “đã tính lãi” cho toàn bộ vòng đời. Cần phân biệt lãi đang tích lũy, lãi đã dự chi, lãi đã chốt phải trả, lãi đang chờ thanh toán và lãi đã thanh toán thành công.

### Ví dụ vòng đời

Khách hàng mở khoản tiền gửi 100.000.000 VND, kỳ hạn 6 tháng, lãi suất cố định theo hợp đồng, trả lãi cuối kỳ. Khi mở:

- Kênh tư vấn hiển thị lãi dự tính theo ngày gửi và kỳ hạn dự kiến.
- Hợp đồng xác định số tiền gốc, ngày giá trị, lãi suất, phương thức trả lãi và điều kiện tất toán.
- Trong từng ngày của kỳ hạn, ngân hàng tính phần lãi phát sinh và ghi nhận lãi dự chi theo lịch kế toán.
- Đến ngày đáo hạn, ngân hàng tính lại tổng lãi phải trả theo dữ liệu thực tế và quy tắc hợp đồng.
- Khi trả lãi, khoản lãi phải trả giảm; tài khoản nhận lãi của khách hàng được ghi Có hoặc tiền được trả theo phương thức đã đăng ký.

Nếu khách hàng tái tục cả gốc và lãi, lãi đã trả có thể được nhập vào gốc của kỳ mới. Từ thời điểm kỳ mới bắt đầu, số tiền gốc mới là cơ sở tính lãi tiếp theo theo điều khoản. Không tiếp tục tính lãi kỳ cũ trên số gốc cũ sau ngày đáo hạn.

## 3. Dữ liệu cần có để tính lãi tiền gửi

Muốn xác định lãi đúng, cần đọc hồ sơ tiền gửi và lịch sử biến động của khoản gốc, không chỉ lấy số dư hiện tại nhân với lãi suất.

| Dữ liệu | Ý nghĩa | Điểm cần kiểm tra |
|---|---|---|
| Mã hợp đồng/khoản tiền gửi | Định danh khoản tiền gửi cụ thể | Tránh dùng nhầm hợp đồng khác của cùng CIF |
| Chủ sở hữu/CIF | Khách hàng có quyền nhận lãi | Phải khớp hồ sơ và quyền nhận tiền |
| Số tiền gốc | Cơ sở tính lãi | Có thay đổi do gửi thêm, rút một phần hoặc nhập lãi không? |
| Loại tiền | Đơn vị tính gốc và lãi | Không cộng lãi của các loại tiền khác nhau |
| Ngày mở/ngày giá trị | Mốc bắt đầu tính lãi | Có khác ngày giao dịch hoặc ngày ghi sổ không? |
| Ngày đáo hạn | Mốc kết thúc kỳ hạn | Ngày nghỉ, gia hạn hoặc tự động tái tục được xử lý thế nào? |
| Lãi suất | Mức áp dụng trong từng khoảng thời gian | Cố định, thả nổi, bậc thang hay ưu đãi? |
| Cơ sở ngày | Mẫu số và cách đếm ngày | Actual/365, Actual/360 hoặc quy tắc khác theo hợp đồng |
| Phương thức trả lãi | Cuối kỳ, định kỳ, đầu kỳ hoặc nhập gốc | Khi nào phát sinh nghĩa vụ thanh toán? |
| Điều kiện rút trước hạn | Mức lãi áp dụng khi tất toán sớm | Tính lại toàn bộ kỳ hay chỉ phần rút theo điều khoản? |
| Lịch sử thay đổi | Gửi thêm, rút một phần, đổi lãi suất, phong tỏa hoặc tái tục | Xác định hiệu lực của từng thay đổi |
| Quy tắc làm tròn/thuế | Số tiền cuối cùng khách hàng nhận | Làm tròn tại từng ngày hay tại lần trả; có khoản khấu trừ hợp lệ không? |

### Lãi suất cố định và lãi suất thay đổi

Với lãi suất cố định, mức lãi suất được áp dụng trong phạm vi thời gian đã thỏa thuận, trừ các trường hợp hợp đồng quy định điều chỉnh. Với lãi suất thả nổi hoặc điều chỉnh định kỳ, cần chia kỳ tính thành các khoảng có mức lãi suất riêng.

Ví dụ, khoản tiền gửi có lãi suất 5,5%/năm đến hết ngày 30/09 và 5,8%/năm từ ngày 01/10 theo điều khoản điều chỉnh. Lãi phải được tính riêng cho từng khoảng ngày. Không lấy lãi suất 5,8% áp ngược cho toàn bộ thời gian trước 01/10 nếu không có căn cứ.

### Ngày giao dịch, ngày hạch toán và ngày giá trị

Ba mốc này có thể khác nhau:

- Ngày giao dịch: khách hàng nộp tiền hoặc ký hợp đồng.
- Ngày hạch toán: ngày bút toán được ghi nhận vào sổ.
- Ngày giá trị: ngày bắt đầu có hiệu lực để tính lãi hoặc xác định quyền lợi theo hợp đồng.

Nếu khách hàng nộp tiền sau giờ chốt hoặc vào ngày nghỉ, sản phẩm có thể quy định ngày giá trị là ngày làm việc kế tiếp. Lãi phải tính từ ngày giá trị đúng, không mặc định từ lúc khách hàng bắt đầu nhập yêu cầu. Hồ sơ cần lưu cả thời điểm tiếp nhận, thời điểm ghi sổ và ngày giá trị để tra soát.

## 4. Công thức tính lãi và quy tắc ngày

Với tiền gửi tính lãi đơn theo số dư gốc không đổi trong một khoảng thời gian, công thức minh họa:

\[
\text{Lãi} = \text{Số tiền gốc} \times \text{Lãi suất năm}
\times \frac{\text{Số ngày tính lãi}}{\text{Cơ sở ngày trong năm}}
\]

Trong đó:

- Số tiền gốc là số tiền đủ điều kiện tính lãi trong khoảng ngày đó.
- Lãi suất năm được biểu diễn dưới dạng thập phân, ví dụ 6% = 0,06.
- Số ngày tính lãi được đếm theo quy tắc hợp đồng, bao gồm hoặc loại trừ ngày đầu/ngày cuối theo quy định sản phẩm.
- Cơ sở ngày có thể là 365, 360 hoặc cách tính khác được quy định; không tự chọn mẫu số.

Nếu gốc hoặc lãi suất thay đổi trong kỳ, chia thành các khoảng không chồng lấn:

\[
\text{Tổng lãi} = \sum_{i=1}^{n}
\left(P_i \times r_i \times \frac{d_i}{B_i}\right)
\]

Trong đó \(P_i\) là gốc tính lãi, \(r_i\) là lãi suất năm, \(d_i\) là số ngày và \(B_i\) là cơ sở ngày của khoảng thứ \(i\).

### Ví dụ lãi dự tính cho 30 ngày

Giả sử khách hàng dự kiến gửi 100.000.000 VND trong 30 ngày, lãi suất 6%/năm, cơ sở ngày Actual/365 và không có thay đổi gốc/lãi suất:

\[
100.000.000 \times 6\% \times \frac{30}{365}
= 493.150,6849\text{ VND}
\]

Nếu quy tắc thanh toán làm tròn đến đồng tại thời điểm trả, số lãi dự tính hiển thị có thể là 493.151 VND. Đây chỉ là ước tính tại thời điểm mô phỏng. Nếu ngày giá trị thực tế khác, số ngày tính lãi thay đổi hoặc khách hàng tất toán sớm, số lãi thực tế sẽ khác.

### Ví dụ tính lãi khi gốc thay đổi

Giả sử tài khoản tiền gửi không kỳ hạn có số dư đủ điều kiện tính lãi:

| Khoảng ngày | Số dư tính lãi | Lãi suất năm | Số ngày | Cơ sở ngày |
|---|---:|---:|---:|---:|
| 01–10/08 | 50.000.000 VND | 0,2% | 10 | 365 |
| 11–31/08 | 70.000.000 VND | 0,2% | 21 | 365 |

Lãi theo công thức đơn:

\[
50.000.000 \times 0,2\% \times \frac{10}{365}
= 2.739,7260\text{ VND}
\]

\[
70.000.000 \times 0,2\% \times \frac{21}{365}
= 8.054,7945\text{ VND}
\]

Tổng lãi trước làm tròn là 10.794,5205 VND. Nếu làm tròn một lần khi trả, kết quả là 10.795 VND theo quy tắc làm tròn giả định. Nếu sản phẩm quy định làm tròn theo ngày, tổng có thể khác; quy tắc làm tròn phải được nêu rõ và áp dụng nhất quán.

### Quy tắc làm tròn

Phải phân biệt độ chính xác khi tính nội bộ với số tiền khách hàng nhận. Nếu làm tròn từng ngày rồi cộng, kết quả có thể khác so với giữ độ chính xác cao trong suốt kỳ rồi làm tròn một lần ở ngày trả. Hợp đồng và chính sách kế toán phải xác định:

- Số chữ số thập phân lưu trong phép tính.
- Làm tròn mỗi ngày, mỗi kỳ hay chỉ tại thời điểm thanh toán.
- Cách xử lý phần lẻ nhỏ hơn đơn vị tiền tệ.
- Cách xử lý chênh lệch giữa tổng lãi dự chi và lãi thực trả.

Không tự cộng hoặc bỏ phần lẻ để ép tổng lãi khớp với một con số dự tính trên giao diện.

## 5. Tính và ghi nhận lãi dự chi

Lãi dự chi được tính cho khoảng thời gian đã phát sinh nghĩa vụ lãi. Với khoản tiền gửi có gốc và lãi suất không đổi, có thể tính phần lãi tích lũy theo ngày hoặc theo kỳ kế toán tùy chính sách:

\[
\text{Lãi dự chi lũy kế đến T} =
P \times r \times \frac{d}{B}
\]

Nếu có nhiều khoảng gốc/lãi suất:

\[
\text{Lãi dự chi lũy kế} =
\sum_i P_i \times r_i \times \frac{d_i}{B_i}
\]

Phần dự chi kỳ hiện tại thường là lãi dự chi lũy kế đến cuối kỳ trừ số đã ghi nhận cho các kỳ trước, có điều chỉnh đảo/điều chỉnh nếu phát sinh. Cách xác định số dự chi kỳ phải theo quy tắc kế toán, không lấy tổng lãi cuối kỳ ghi lại mỗi ngày.

### Ví dụ dự chi theo ngày

Khoản tiền gửi 100.000.000 VND, lãi suất 6%/năm, Actual/365. Giả sử ngày đầu tiên của kỳ đã phát sinh đủ một ngày tính lãi:

\[
\text{Lãi một ngày} =
100.000.000 \times 6\% \times \frac{1}{365}
= 16.438,3562\text{ VND}
\]

Sau 30 ngày, lãi tích lũy là 493.150,6849 VND trước làm tròn. Nếu ngân hàng ghi nhận dự chi hằng ngày với độ chính xác nội bộ, tổng lãi dự chi sẽ xấp xỉ giá trị này. Khi đến ngày trả, số lãi cuối cùng được xác định theo hợp đồng và quy tắc làm tròn; chênh lệch giữa số đã dự chi và số phải trả được xử lý bằng bút toán điều chỉnh.

### Bút toán dự chi minh họa

Khi ghi nhận lãi phát sinh 16.438,3562 VND trong ngày (giá trị nội bộ trước khi áp dụng quy tắc làm tròn):

| Tài khoản kế toán minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Chi phí lãi tiền gửi | 16.438,3562 |  |
| Lãi phải trả khách hàng/lãi dự chi |  | 16.438,3562 |

Ý nghĩa:

- Chi phí lãi của ngân hàng tăng.
- Nghĩa vụ phải trả lãi cho khách hàng tăng.
- Số dư gốc tiền gửi của khách hàng chưa tự động tăng.
- Khách hàng chưa nhận được tiền lãi và không mặc nhiên được rút khoản lãi dự chi.

Tài khoản kế toán cụ thể phụ thuộc hệ thống tài khoản và cách tổ chức sổ của ngân hàng. Bảng trên thể hiện bản chất Nợ/Có và giá trị nội bộ trước làm tròn, không phải mã tài khoản hoặc số chữ số thập phân bắt buộc. Nếu sổ cái ghi theo đơn vị đồng nguyên, chênh lệch làm tròn phải được xử lý theo chính sách và đối chiếu với bảng tính chi tiết.

### Không ghi nhận trùng lãi dự chi

Nếu cuối ngày hệ thống tính lãi dự chi lũy kế khoảng 493.150,6849 VND nhưng trong 29 ngày trước đã ghi nhận khoảng 476.712,3288 VND, phần dự chi bổ sung ngày 30 chỉ khoảng 16.438,3562 VND trước làm tròn, không phải ghi thêm toàn bộ 493.150,6849 VND. Nếu ghi toàn bộ lãi lũy kế mỗi ngày mà không đảo số cũ, chi phí và khoản phải trả sẽ bị nhân lên.

Khi lãi suất, gốc hoặc ngày giá trị được điều chỉnh hồi tố theo căn cứ hợp lệ, ngân hàng cần tính lại lãi dự chi và ghi nhận phần chênh lệch có liên kết với kỳ/giao dịch điều chỉnh. Không xóa bút toán đã ghi; dùng bút toán điều chỉnh hoặc đảo theo chính sách.

## 6. Thanh toán lãi và tác động đến số dư

Khi lãi đến hạn, ngân hàng xác định số lãi thực trả, kiểm tra người nhận và phương thức thanh toán, sau đó ghi nhận bút toán. Lãi đã trả cần được phân biệt với lãi chỉ mới được chốt hoặc lệnh trả lãi đang chờ.

### Trả lãi vào tài khoản thanh toán

Giả sử lãi phải trả đã được dự chi đủ 493.151 VND và khách hàng nhận lãi vào tài khoản thanh toán:

| Tài khoản kế toán minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Lãi phải trả khách hàng/lãi dự chi | 493.151 |  |
| Tiền gửi thanh toán của khách hàng |  | 493.151 |

Kết quả:

- Khoản lãi phải trả giảm 493.151 VND.
- Số dư tài khoản thanh toán của khách hàng tăng 493.151 VND khi bút toán ghi sổ.
- Số dư gốc của khoản tiền gửi có kỳ hạn không thay đổi nếu khách hàng nhận lãi vào tài khoản khác.
- Chi phí lãi không ghi nhận lần thứ hai tại thời điểm thanh toán nếu đã được dự chi đầy đủ.

### Trả lãi bằng tiền mặt hoặc chuyển ra ngoài

Nếu khách hàng nhận tiền mặt, tài khoản Có có thể là tiền mặt tại quỹ theo quy trình. Nếu chuyển đến tài khoản tại ngân hàng khác, việc thanh toán cần có giao dịch chuyển tiền và trạng thái quyết toán tương ứng. Không đánh dấu lãi đã trả chỉ vì lệnh chuyển đã được tạo.

### Nhập lãi vào gốc khi tái tục

Nếu khách hàng chọn tái tục cả gốc và lãi, ví dụ gốc 100.000.000 VND và lãi 493.151 VND, gốc kỳ mới có thể là 100.493.151 VND nếu sản phẩm và chỉ thị cho phép. Bút toán thanh toán lãi vào khoản tiền gửi mới cần liên kết với khoản cũ và hợp đồng tái tục.

Từ ngày giá trị của kỳ mới, số gốc 100.493.151 VND được dùng để tính lãi theo điều khoản kỳ mới. Không được vừa giữ gốc cũ 100 triệu để tính lãi kỳ mới, vừa cộng lãi vào gốc mà không có quy tắc rõ ràng.

### Lãi trả định kỳ

Với sản phẩm trả lãi hàng tháng/quý, lãi đã trả ở kỳ trước không tiếp tục nằm trong khoản lãi phải trả của kỳ sau. Mỗi kỳ cần có ngày bắt đầu, ngày kết thúc, số ngày, lãi suất, số lãi dự chi, số lãi chốt và mã thanh toán riêng.

Nếu khách hàng rút trước hạn sau khi đã nhận lãi định kỳ, cách xử lý lãi đã trả phụ thuộc hợp đồng. Có thể phải tính lại lãi cho toàn bộ thời gian, khấu trừ phần đã trả vào số tiền tất toán hoặc xử lý một khoản điều chỉnh. Không tự coi lãi đã trả là không thể điều chỉnh; cũng không tự động thu hồi nếu hợp đồng và quy định không cho phép.

## 7. Đối chiếu lãi dự tính, dự chi và đã trả

Ba số liệu có thể khác nhau mà không nhất thiết là sai. Cần so sánh trên cùng một hợp đồng, cùng loại tiền, cùng khoảng ngày và cùng giả định.

| So sánh | Vì sao có thể khác | Cách kiểm tra |
|---|---|---|
| Lãi dự tính với lãi dự chi | Dự tính dùng giả định tương lai; dự chi dựa trên thời gian thực tế đã qua | So sánh ngày giá trị, gốc, lãi suất và số ngày |
| Lãi dự chi với lãi phải trả khi đáo hạn | Có thể có thay đổi gốc/lãi suất, rút trước hạn, làm tròn hoặc điều chỉnh | Tính lại toàn bộ kỳ theo hợp đồng và đối chiếu lũy kế đã ghi |
| Lãi dự chi với lãi đã trả | Lãi dự chi chưa được thanh toán; lãi đã trả là dòng tiền/bút toán hoàn tất | Kiểm tra bút toán giảm khoản phải trả và chứng từ thanh toán |
| Lãi dự tính với lãi đã trả | Dự tính có thể được tạo trước ngày mở hoặc theo giả định khác | Kiểm tra phiên bản mô phỏng, hợp đồng cuối cùng và kết quả thực trả |

### Bảng đối chiếu theo thời gian

Ví dụ khoản tiền gửi có lãi cuối kỳ:

| Mốc | Lãi dự tính ban đầu | Lãi dự chi lũy kế đã ghi nhận | Lãi đã trả lũy kế | Lãi phải trả còn lại của kỳ |
|---|---:|---:|---:|---:|
| Khi mở khoản tiền gửi | 493.151 VND | 0 VND | 0 VND | 0 VND |
| Sau 10 ngày | 493.151 VND (ước tính toàn kỳ) | Khoảng 164.384 VND | 0 VND | Khoảng 164.384 VND |
| Sau 20 ngày | 493.151 VND (ước tính toàn kỳ) | Khoảng 328.767 VND | 0 VND | Khoảng 328.767 VND |
| Sau 30 ngày, trước khi trả | 493.151 VND (ước tính ban đầu) | Khoảng 493.151 VND | 0 VND | Khoảng 493.151 VND |
| Sau khi trả lãi thành công | Tham chiếu ban đầu | Khoảng 493.151 VND chi phí lãi lũy kế đã ghi nhận | 493.151 VND | 0 VND |

Lãi dự tính có thể được giữ lại như dữ liệu lịch sử để giải thích số tiền đã tư vấn. Lãi dự chi lũy kế là chi phí đã ghi nhận; khoản lãi phải trả còn lại là nghĩa vụ chưa thanh toán và giảm về 0 khi kỳ lãi được trả đủ. Lãi đã trả là số thanh toán thực tế. Không ghi đè lãi dự tính ban đầu bằng số đã trả vì các số này có mục đích khác nhau.

## 8. Rút trước hạn và tất toán trước ngày đáo hạn

Rút trước hạn có thể làm thay đổi mức lãi được hưởng. Cần xác định hợp đồng quy định tính lại toàn bộ thời gian theo mức lãi không kỳ hạn, áp dụng mức khác cho phần rút trước hạn hay có cách xử lý riêng. Không lấy lãi dự tính ban đầu để trả khi khách hàng tất toán sớm.

Quy trình nghiệp vụ cần xác định:

1. Ngày khách hàng yêu cầu rút và ngày giá trị tất toán.
2. Số tiền gốc rút toàn bộ hay một phần.
3. Lãi suất áp dụng cho thời gian thực gửi.
4. Cách tính số lãi cuối cùng theo điều khoản rút trước hạn.
5. Tổng lãi dự chi đã ghi nhận đến thời điểm tất toán.
6. Lãi đã trả trước đó (nếu có).
7. Chênh lệch cần điều chỉnh giữa lãi dự chi, lãi phải trả và lãi đã trả.
8. Số tiền gốc và lãi khách hàng thực nhận.
9. Bút toán tất toán và giải phóng phong tỏa/khoản giữ nếu có.

### Ví dụ tất toán sớm

Khách hàng gửi 100.000.000 VND kỳ hạn 6 tháng, lãi suất hợp đồng 6%/năm. Sau 2 tháng, khách hàng tất toán trước hạn. Giả sử điều khoản quy định toàn bộ thời gian thực gửi được tính lại theo lãi suất không kỳ hạn 0,2%/năm, cơ sở Actual/365 và có 60 ngày thực gửi:

\[
100.000.000 \times 0,2\% \times \frac{60}{365}
= 32.876,7123\text{ VND}
\]

Lãi cuối cùng trước làm tròn khoảng 32.877 VND. Nếu ngân hàng đã dự chi theo mức 6% cho 60 ngày, số lãi dự chi lũy kế theo giả định là:

\[
100.000.000 \times 6\% \times \frac{60}{365}
= 986.301,3699\text{ VND}
\]

Chênh lệch dự chi và lãi thực phải trả cần được điều chỉnh theo chính sách kế toán. Khách hàng nhận gốc 100.000.000 VND cộng lãi thực được hưởng, sau khi xử lý các khoản khấu trừ hợp lệ nếu có. Không trả 986.301 VND chỉ vì số này đã được dự chi trước đó.

Nếu lãi đã được trả định kỳ trước khi tất toán, ngân hàng phải áp dụng điều khoản xử lý khoản lãi đã trả. Cần phân biệt khoản lãi đã thực trả với khoản lãi dự chi còn phải trả; không điều chỉnh cùng một khoản hai lần.

### Rút một phần

Nếu sản phẩm cho phép rút một phần gốc, cần xác định:

- Số tiền rút và thời điểm hiệu lực giảm gốc.
- Phần gốc còn lại có tiếp tục hưởng lãi suất cũ hay được áp dụng mức mới.
- Phần rút ra được tính lãi theo quy tắc rút trước hạn nào.
- Lãi dự chi trước thời điểm rút được phân bổ thế nào giữa phần rút và phần còn lại.
- Có phải tạo hợp đồng/tiểu khoản mới cho phần gốc còn lại không.

Không lấy số dư gốc cuối kỳ nhân cho toàn bộ số ngày nếu gốc đã thay đổi giữa kỳ.

## 9. Tái tục và thay đổi điều kiện khoản tiền gửi

Đến ngày đáo hạn, khách hàng có thể nhận gốc và lãi, tái tục gốc, hoặc tái tục cả gốc và lãi. Mỗi lựa chọn tạo ra cách xử lý số dư và lãi khác nhau.

| Lựa chọn | Xử lý gốc | Xử lý lãi | Kỳ tiếp theo |
|---|---|---|---|
| Tất toán cả gốc và lãi | Trả gốc cho khách hàng | Trả lãi cuối kỳ | Khoản tiền gửi kết thúc |
| Tái tục gốc, nhận lãi | Gốc cũ chuyển thành gốc kỳ mới | Trả lãi vào tài khoản/tiền mặt | Tính lãi trên gốc cũ theo kỳ mới |
| Tái tục cả gốc và lãi | Gốc kỳ mới bằng gốc cũ cộng lãi được nhập gốc nếu được phép | Lãi kỳ cũ được thanh toán bằng cách nhập vào gốc mới | Tính lãi trên gốc mới |
| Không có chỉ thị hoặc không đủ điều kiện tái tục | Xử lý theo điều khoản mặc định | Trả/ghi nhận theo điều khoản | Có thể chuyển sang tiền gửi không kỳ hạn hoặc trạng thái chờ theo sản phẩm |

Khi tái tục, cần xác định lãi suất mới, kỳ hạn mới, ngày giá trị bắt đầu, phương thức trả lãi và điều kiện rút trước hạn. Không dùng lãi suất cũ cho kỳ mới nếu hợp đồng quy định áp dụng lãi suất tại ngày tái tục.

Nếu hệ thống không nhận được chỉ thị tái tục do gián đoạn, không tự giả định khách hàng đã chọn tái tục cả gốc và lãi. Cần áp dụng điều khoản mặc định đã thỏa thuận, lưu dấu vết thông báo và cho phép tra soát quyết định xử lý đáo hạn.

## 10. Bút toán kế toán và biến động số dư

Các bút toán dưới đây chỉ minh họa bản chất nghiệp vụ. Tài khoản chi tiết phụ thuộc hệ thống tài khoản kế toán của ngân hàng.

### Ghi nhận lãi dự chi

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Chi phí lãi tiền gửi | Tăng |  |
| Lãi phải trả/lãi dự chi |  | Tăng |

Số dư gốc tiền gửi khách hàng chưa tăng chỉ vì ngân hàng ghi nhận chi phí lãi.

### Trả lãi vào tài khoản thanh toán

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Lãi phải trả/lãi dự chi | Giảm |  |
| Tiền gửi thanh toán của khách hàng |  | Tăng |

Số dư tài khoản thanh toán tăng khi bút toán ghi sổ. Khoản lãi phải trả giảm tương ứng.

### Trả lãi bằng tiền mặt

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Lãi phải trả/lãi dự chi | Giảm |  |
| Tiền mặt tại quỹ |  | Giảm |

### Nhập lãi vào gốc tiền gửi mới

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Lãi phải trả/lãi dự chi | Giảm |  |
| Tiền gửi có kỳ hạn/khoản tiền gửi mới |  | Tăng |

Việc nhập lãi vào gốc cần được khách hàng chỉ thị hoặc thuộc điều khoản tái tục đã được chấp thuận. Khi gốc mới tăng, số tiền dùng tính lãi kỳ tiếp theo cũng thay đổi từ ngày giá trị mới.

### Điều chỉnh lãi dự chi

Nếu số lãi dự chi lớn hơn lãi thực phải trả do tất toán trước hạn, ngân hàng ghi nhận bút toán điều chỉnh/hoàn nhập theo chính sách để giảm chi phí hoặc giảm khoản phải trả đã ghi nhận thừa. Nếu lãi thực phải trả cao hơn dự chi, ngân hàng ghi bổ sung phần thiếu. Mọi điều chỉnh phải liên kết với hợp đồng, kỳ tính, nguyên nhân và người/cấp phê duyệt.

### Bảng tác động đến số dư khách hàng

| Sự kiện | Số dư gốc tiền gửi | Khoản lãi phải trả | Số dư tài khoản nhận lãi |
|---|---|---|---|
| Mô phỏng lãi | Không đổi | Không đổi | Không đổi |
| Ghi nhận lãi dự chi | Không đổi | Tăng | Không đổi |
| Chốt lãi phải trả | Không đổi | Có thể điều chỉnh đến số cuối cùng | Không đổi |
| Trả lãi vào tài khoản khác | Không đổi | Giảm | Tăng |
| Nhập lãi vào gốc kỳ mới | Tăng theo số lãi nhập | Giảm | Không đổi nếu không trả ra tài khoản khác |
| Tất toán trước hạn | Giảm hoặc đóng khoản gốc | Điều chỉnh về số lãi thực phải trả | Tăng theo số tiền thực trả |

## 11. Giao dịch gửi lại, thanh toán lãi trùng và các lần trả lãi độc lập

Khi đến kỳ trả lãi, khách hàng hoặc kênh có thể gửi lại yêu cầu do không nhận được phản hồi. Phải phân biệt một yêu cầu thanh toán lãi được gửi lại với hai yêu cầu trả lãi hợp lệ độc lập.

### Một yêu cầu trả lãi bị gửi lại

Khoản tiền gửi TD-1001 đến hạn trả lãi 493.151 VND vào tài khoản thanh toán của khách hàng. Ngân hàng đã ghi Có nhưng phản hồi về kênh bị mất. Khách hàng tra cứu hoặc gửi lại cùng mã yêu cầu và khóa chống trùng:

| Dấu vết | Lần gửi đầu | Lần gửi lại |
|---|---|---|
| Mã kỳ lãi | INT-1001-01 | INT-1001-01 |
| Mã yêu cầu thanh toán | PAY-1001 | PAY-1001 |
| Khóa chống gửi trùng | IDEM-INT-1001 | IDEM-INT-1001 |
| Mã lần gửi | REQ-01 | REQ-02 |
| Mã giao dịch trả lãi | TX-INT-1001 | Trả lại kết quả TX-INT-1001 |
| Bút toán giảm lãi phải trả | JRN-INT-1001 | Không tạo bộ mới |
| Ghi Có tài khoản khách hàng | +493.151 VND | 0 VND bổ sung |

Lần gửi lại phải trả về trạng thái của giao dịch gốc. Không ghi Có thêm một lần, không giảm khoản lãi phải trả lần thứ hai và không tạo chứng từ trả lãi mới chỉ vì request ID khác.

### Hai lần trả lãi độc lập

Nếu hợp đồng quy định trả lãi theo tháng và khách hàng có hai kỳ lãi độc lập, mỗi kỳ có mã kỳ, số ngày, số tiền và chứng từ riêng. Khi đó hai khoản thanh toán là hai nghĩa vụ khác nhau và đều phải được trả đúng kỳ.

Ví dụ kỳ tháng 1 phải trả 100.000 VND và kỳ tháng 2 phải trả 110.000 VND. Hai khoản phải có hai mã thanh toán và hai bút toán giảm lãi phải trả tương ứng. Không gộp hai kỳ thành một khoản nếu cần tra soát từng kỳ; cũng không coi lần gửi lại của kỳ tháng 1 là một kỳ trả lãi thứ hai.

### Giao dịch trả lãi chưa rõ kết quả

Nếu lệnh trả lãi đã được gửi nhưng kênh không nhận phản hồi:

1. Giữ mã kỳ lãi và mã yêu cầu thanh toán gốc.
2. Kiểm tra trạng thái giao dịch lõi, bút toán ghi Có và khoản lãi phải trả.
3. Nếu đã ghi Có, trả lại kết quả giao dịch gốc.
4. Nếu chưa ghi Có và có bằng chứng chưa thực hiện, tiếp tục theo quy trình với mã gốc.
5. Nếu chưa xác định, giữ trạng thái chờ, đưa vào danh sách đối soát và không trả lần hai.

## 12. Đối soát lãi và xử lý chênh lệch

Đối soát phải nối hợp đồng tiền gửi, dữ liệu tính lãi, lãi dự chi, khoản phải trả, giao dịch thanh toán và số dư tài khoản khách hàng.

### Các lớp dữ liệu cần đối chiếu

1. **Hồ sơ tiền gửi**: mã hợp đồng, CIF, gốc, loại tiền, kỳ hạn, ngày giá trị, ngày đáo hạn, lãi suất và phương thức trả lãi.
2. **Dữ liệu tính lãi**: số dư gốc từng ngày/khoảng, lãi suất hiệu lực, số ngày, cơ sở ngày, quy tắc làm tròn.
3. **Lãi dự chi**: số lãi lũy kế, phần ghi nhận kỳ hiện tại, bút toán đã ghi và điều chỉnh.
4. **Lãi phải trả**: số lãi đã chốt đến ngày trả và số còn phải thanh toán.
5. **Giao dịch thanh toán**: mã yêu cầu, mã giao dịch, tài khoản nhận, số tiền và trạng thái.
6. **Bút toán**: chi phí lãi, khoản phải trả, ghi Có tiền gửi hoặc chi tiền mặt.
7. **Thông tin khách hàng**: sao kê, thông báo đáo hạn, chứng từ nhận lãi và phản hồi/khiếu nại.

### Các sai lệch thường gặp

| Sai lệch | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Lãi dự tính khác lãi thực trả | Ngày gửi, số ngày, lãi suất hoặc số gốc thực tế khác giả định | So sánh mô phỏng với hợp đồng và lịch sử biến động |
| Lãi dự chi cao hơn lãi phải trả | Rút trước hạn, giảm gốc, đổi lãi suất hoặc dự chi trùng | Tính lại theo kỳ và kiểm tra bút toán điều chỉnh |
| Lãi dự chi thấp hơn lãi phải trả | Thiếu ngày tính, sai lãi suất hoặc bỏ sót biến động gốc | Đối chiếu lịch sử ngày, biểu lãi suất và công thức |
| Chi phí lãi bị ghi nhận hai lần | Ghi tổng lãi lũy kế mỗi ngày thay vì phần phát sinh kỳ | Đối chiếu lũy kế và bút toán theo ngày |
| Lãi đã trả nhưng khoản phải trả chưa giảm | Thiếu bút toán thanh toán hoặc liên kết sai journal | Kiểm tra mã giao dịch trả lãi và bút toán đối ứng |
| Khách hàng nhận lãi hai lần | Yêu cầu gửi lại tạo giao dịch thanh toán mới | So sánh mã kỳ, mã yêu cầu, khóa chống trùng và bút toán |
| Lãi nhập gốc nhưng số gốc kỳ mới sai | Cộng lãi sai hoặc dùng sai ngày hiệu lực | Đối chiếu chỉ thị tái tục, số lãi thực trả và hợp đồng mới |
| Sai lệch do ngày giá trị | Dùng ngày giao dịch hoặc ngày hạch toán thay cho ngày giá trị | Tái lập theo đúng quy tắc của sản phẩm |
| Sai số do làm tròn | Làm tròn theo ngày thay vì cuối kỳ hoặc ngược lại | Kiểm tra chính sách độ chính xác và cách làm tròn |
| Lãi suất đổi nhưng áp dụng sai khoảng | Ngày hiệu lực lãi suất không được phân đoạn đúng | So sánh phiên bản lãi suất và số ngày từng khoảng |
| Lãi trả định kỳ thiếu một kỳ | Kỳ thanh toán bị bỏ sót hoặc trạng thái sai | Đối chiếu lịch kỳ, số lãi phải trả và danh sách thanh toán |
| Tất toán trước hạn nhưng không điều chỉnh dự chi | Giữ nguyên lãi dự chi theo lãi suất kỳ hạn | Tính lại theo điều khoản tất toán và lập bút toán chênh lệch |

Mỗi sai lệch cần có mã hợp đồng, mã kỳ lãi, loại tiền, khoảng ngày, số tiền chênh, mã bút toán/giao dịch, nguyên nhân, người xử lý và thời hạn. Không sửa trực tiếp số dư lãi phải trả hoặc số dư tiền gửi để làm báo cáo khớp; điều chỉnh phải có căn cứ và chứng từ.

### Đối soát cuối ngày/cuối kỳ

Cuối ngày, ngân hàng cần đối chiếu tổng lãi dự chi phát sinh với bút toán chi phí lãi và khoản phải trả. Cuối kỳ hoặc ngày đáo hạn, cần đối chiếu lãi phải trả với tổng dự chi lũy kế, phần điều chỉnh, số lãi đã thanh toán và số còn phải trả.

Một bảng kiểm tra tổng quát:

| Chỉ tiêu | Cách xác định |
|---|---|
| Lãi dự chi đầu kỳ | Số dư khoản phải trả lãi đầu kỳ |
| Dự chi phát sinh trong kỳ | Phần lãi phát sinh thêm theo dữ liệu tính lãi |
| Điều chỉnh tăng/giảm | Chênh lệch do thay đổi gốc, lãi suất, ngày hoặc tất toán |
| Lãi đã trả trong kỳ | Tổng thanh toán thành công, không tính lệnh đang chờ |
| Lãi phải trả cuối kỳ | Dự chi đầu kỳ + phát sinh + điều chỉnh − đã trả, theo cấu trúc tài khoản áp dụng |

Nếu có khoản lãi đã trả trước, khoản nhập gốc hoặc khoản lãi trả định kỳ, phải phân loại riêng để tránh vừa tính là đã trả vừa để nguyên trong khoản phải trả cuối kỳ.

## 13. Yêu cầu khi tải cao và xử lý kết quả chưa rõ

Vào cuối tháng, cuối quý hoặc mùa đáo hạn, số lượng khoản tiền gửi cần tính lãi và thanh toán có thể tăng mạnh. Nghiệp vụ phải bảo đảm kết quả chính xác, không trả trùng và không bỏ sót kỳ lãi.

### Yêu cầu tính lãi

- Mỗi hợp đồng/khoản tiền gửi/ngày tính lãi chỉ có một kết quả dự chi có hiệu lực, có thể truy vết và điều chỉnh.
- Một ngày tính lãi không bị ghi nhận lặp khi chạy lại batch sau lỗi.
- Gốc, lãi suất, ngày giá trị và quy tắc ngày được lấy đúng phiên bản có hiệu lực.
- Khi gốc thay đổi giữa ngày hoặc giữa kỳ, phải áp dụng mốc hiệu lực đã quy định; không tính toàn bộ kỳ theo số dư cuối kỳ.
- Khi lãi suất đổi, các khoảng tính lãi không chồng lấn và không bỏ trống ngày.
- Làm tròn nhất quán; tổng lãi dự chi phải đối chiếu được với lãi cuối kỳ.
- Khi tất toán sớm, lãi phải được tính lại theo điều khoản và dự chi thừa/thiếu được điều chỉnh.

### Yêu cầu thanh toán

- Một kỳ lãi chỉ được thanh toán thành công một lần cho cùng nghĩa vụ.
- Gửi lại cùng yêu cầu phải trả về kết quả gốc; không tạo bút toán ghi Có hoặc giảm khoản phải trả lần hai.
- Hai kỳ trả lãi độc lập phải có mã kỳ và chứng từ riêng.
- Khi tài khoản nhận lãi bị đóng, phong tỏa hoặc không hợp lệ, xử lý theo quy tắc thanh toán thay thế; không tự đánh dấu đã trả.
- Nếu hệ thống thanh toán ngoài ngân hàng chưa xác nhận, giữ trạng thái chưa rõ và tra cứu trước khi gửi lại.

### Độ trễ và SLA

Cần đo riêng:

1. Thời gian tính lãi dự chi cho một hợp đồng và toàn bộ danh mục.
2. Thời gian hoàn tất batch dự chi theo ngày/kỳ trước giờ khóa sổ.
3. Thời gian tính lãi cuối kỳ và chốt số lãi phải trả.
4. Thời gian ghi bút toán thanh toán lãi và cập nhật số dư khách hàng.
5. Thời gian tra cứu trạng thái thanh toán chưa rõ.
6. Thời gian đối soát chênh lệch giữa sổ lãi và giao dịch thanh toán.

SLA nên quy định ngưỡng P95/P99 theo khối lượng hợp đồng, kênh và thời điểm cao điểm. Ví dụ minh họa, tính lãi dự chi cho một hợp đồng có thể đặt mục tiêu P95 không quá 1 giây và P99 không quá 3 giây; batch danh mục phải hoàn tất trước giờ khóa sổ đã cam kết. Các ngưỡng chính thức cần do ngân hàng chốt theo năng lực và yêu cầu sản phẩm, không phải chuẩn chung.

Tốc độ không thể đánh đổi tính đúng: tính nhanh nhưng bỏ sót ngày, dùng sai lãi suất, dự chi trùng hoặc trả lãi hai lần là không đạt.

### Giao dịch chưa rõ kết quả

Khi kết quả trả lãi hoặc tái tục chưa rõ:

- Giữ mã hợp đồng, mã kỳ lãi và mã yêu cầu thanh toán/tái tục gốc.
- Tra cứu trạng thái giao dịch lõi, bút toán, số dư khoản phải trả và số dư tài khoản nhận.
- Kiểm tra dữ liệu thanh toán bên ngoài nếu lãi được chuyển ra ngân hàng khác.
- Nếu đã ghi Có hoặc đã nhập gốc, trả lại kết quả gốc và không thực hiện lần nữa.
- Nếu chưa thực hiện và có bằng chứng xác nhận, tiếp tục theo quy trình bằng mã gốc.
- Nếu chưa thể kết luận, đưa vào danh sách ngoại lệ có người phụ trách và thời hạn; không vừa trả lại lãi vừa giữ trạng thái khoản phải trả như chưa thanh toán.

Nếu batch dự chi bị chạy lại sau sự cố, hệ thống phải phân biệt kỳ đã ghi nhận với kỳ chưa ghi nhận. Không ghi toàn bộ lãi lũy kế thêm lần nữa. Sau khi khôi phục, đối chiếu số dư tài khoản lãi phải trả, chi phí lãi và bảng tính theo từng hợp đồng.

## 14. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| INT-01 | Khách hàng xem lãi dự tính trước khi mở tiền gửi | Hiển thị giả định về gốc, lãi suất, kỳ hạn, ngày và quy tắc tính; không tạo bút toán |
| INT-02 | Hợp đồng tiền gửi được mở | Lưu đúng gốc, ngày giá trị, lãi suất, kỳ hạn và phương thức trả lãi |
| INT-03 | Tính lãi theo Actual/365 | Số ngày và mẫu số được áp dụng đúng hợp đồng; kết quả tính có thể tái lập |
| INT-04 | Sản phẩm dùng cơ sở ngày khác | Không mặc định 365; dùng đúng cơ sở ngày được cấu hình và công bố |
| INT-05 | Gốc thay đổi giữa kỳ | Chia kỳ theo ngày hiệu lực; không dùng số dư cuối kỳ cho toàn bộ khoảng |
| INT-06 | Lãi suất thay đổi giữa kỳ | Tách các khoảng lãi suất; không áp dụng sai ngày hiệu lực |
| INT-07 | Ghi nhận lãi dự chi theo ngày | Tăng chi phí lãi và khoản phải trả; không tự tăng số dư gốc khách hàng |
| INT-08 | Batch dự chi chạy lại | Không ghi nhận trùng phần lãi đã dự chi; chỉ ghi phần phát sinh hoặc điều chỉnh hợp lệ |
| INT-09 | Lãi dự chi lũy kế đến ngày trả | Khớp dữ liệu gốc, lãi suất, số ngày và quy tắc làm tròn |
| INT-10 | Chốt lãi tại ngày đáo hạn | Xác định số lãi cuối cùng theo hợp đồng và lịch sử thực tế |
| INT-11 | Trả lãi vào tài khoản thanh toán | Giảm lãi phải trả và ghi Có tài khoản nhận đúng số tiền một lần |
| INT-12 | Trả lãi bằng tiền mặt/chuyển ra ngoài | Có chứng từ, mã giao dịch và trạng thái thanh toán tương ứng |
| INT-13 | Nhập lãi vào gốc khi tái tục | Gốc kỳ mới bằng gốc cũ cộng lãi được nhập theo chỉ thị/điều khoản |
| INT-14 | Khách hàng rút trước hạn | Tính lại lãi theo điều khoản; điều chỉnh dự chi thừa/thiếu và trả đúng số thực hưởng |
| INT-15 | Khách hàng rút một phần nếu sản phẩm cho phép | Tách phần gốc rút và phần còn lại; tính lãi theo mốc hiệu lực và điều khoản |
| INT-16 | Lãi đã trả định kỳ trước tất toán | Xử lý khoản đã trả theo hợp đồng; không tính lại hoặc thu hồi hai lần |
| INT-17 | Gửi lại cùng yêu cầu thanh toán lãi | Trả kết quả gốc; không ghi Có hoặc giảm khoản phải trả lần hai |
| INT-18 | Hai kỳ trả lãi độc lập | Mỗi kỳ có mã, số tiền, chứng từ và bút toán riêng |
| INT-19 | Tài khoản nhận lãi không hợp lệ/bị hạn chế | Không đánh dấu đã trả khi chưa thanh toán; xử lý theo phương thức thay thế được phép |
| INT-20 | Đối soát cuối ngày/cuối kỳ | Lãi dự chi, chi phí, khoản phải trả, lãi đã trả và số dư khách hàng khớp hoặc có ngoại lệ |
| INT-21 | Chạy tính lãi trong tải cao | P95/P99 đáp ứng SLA; không bỏ ngày, tính sai lãi suất hoặc ghi nhận trùng |
| INT-22 | Thanh toán lãi chưa rõ kết quả | Tra cứu mã kỳ và mã yêu cầu gốc; không thanh toán lại khi chưa xác định trạng thái |
| INT-23 | Có điều chỉnh ngày giá trị/lãi suất hợp lệ | Tính lại đúng khoảng ảnh hưởng, lưu bút toán điều chỉnh và căn cứ |
| INT-24 | Làm tròn lãi | Áp dụng đúng quy tắc làm tròn; kết quả hiển thị, sổ kế toán và số trả thống nhất |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — lãi dự tính và lãi dự chi**

- Khách hàng dự kiến gửi 100.000.000 VND trong 30 ngày, lãi suất 6%/năm, Actual/365.
- Sau khi mở, hợp đồng có cùng điều kiện và khoản tiền duy trì đủ 30 ngày.
- Kết quả đạt: lãi dự tính ban đầu khoảng 493.151 VND; lãi dự chi lũy kế sau 30 ngày xấp xỉ cùng giá trị trước làm tròn; khi trả lãi, khoản phải trả giảm và khách hàng nhận lãi một lần.

**Tình huống 2 — lãi suất thay đổi giữa kỳ**

- Gốc 100.000.000 VND; lãi suất 5,5% đến hết 30/09 và 5,8% từ 01/10.
- Kết quả đạt: lãi được chia theo hai khoảng ngày và đúng ngày hiệu lực; không áp dụng 5,8% cho toàn bộ kỳ.

**Tình huống 3 — tất toán trước hạn**

- Gốc 100.000.000 VND, lãi suất kỳ hạn 6%/năm; tất toán sau 60 ngày; điều khoản giả định áp dụng 0,2%/năm cho toàn bộ thời gian thực gửi.
- Kết quả đạt: lãi thực hưởng khoảng 32.877 VND theo Actual/365; phần dự chi theo 6% được điều chỉnh về số phải trả; khách hàng nhận gốc và lãi đúng điều khoản.

**Tình huống 4 — trả lãi bị gửi lại**

- Kỳ lãi INT-1001-01 đã ghi Có 493.151 VND nhưng phản hồi bị mất; khách hàng gửi lại cùng mã yêu cầu/khóa.
- Kết quả đạt: trả lại trạng thái giao dịch gốc; chỉ có một bút toán ghi Có và một lần giảm khoản lãi phải trả.

**Tình huống 5 — tái tục cả gốc và lãi**

- Gốc đáo hạn 100.000.000 VND, lãi được chốt 493.151 VND; khách hàng có chỉ thị tái tục cả gốc và lãi.
- Kết quả đạt: gốc kỳ mới là 100.493.151 VND nếu sản phẩm cho phép; lãi kỳ cũ được thanh toán bằng cách nhập gốc; kỳ mới bắt đầu theo ngày giá trị và lãi suất mới.

**Tình huống 6 — batch dự chi chạy lại sau lỗi**

- Batch đã ghi dự chi lũy kế đến ngày D nhưng báo cáo hoàn tất bị mất; vận hành chạy lại batch cùng ngày.
- Kết quả đạt: hệ thống xác định phần đã ghi nhận, không ghi thêm toàn bộ lũy kế; chi phí và khoản phải trả không bị nhân đôi; có log đối soát theo hợp đồng/ngày.

## 15. Checklist rà soát lãi tiền gửi

Khi kiểm tra một khoản lãi, cần xác nhận:

1. Đúng hợp đồng, CIF, loại tiền và sản phẩm chưa?
2. Gốc tính lãi và lịch sử gửi/rút/nhập gốc có đầy đủ không?
3. Ngày giao dịch, ngày hạch toán và ngày giá trị có được phân biệt không?
4. Lãi suất nào có hiệu lực trong từng khoảng ngày?
5. Cơ sở ngày, số ngày tính lãi và quy tắc làm tròn là gì?
6. Con số đang xem là lãi dự tính, lãi dự chi, lãi phải trả hay lãi đã trả?
7. Lãi dự chi đã được ghi nhận đến ngày nào; có nguy cơ ghi trùng khi chạy lại không?
8. Lãi cuối kỳ có được tính lại theo điều khoản và biến động thực tế không?
9. Có rút trước hạn, rút một phần, đổi lãi suất hoặc tái tục không?
10. Lãi đã trả có mã giao dịch và chứng từ thành công không?
11. Khoản lãi phải trả có giảm đúng khi thanh toán hoặc nhập gốc không?
12. Nếu yêu cầu bị gửi lại, có giữ nguyên mã kỳ và khóa chống trùng không?
13. Nếu giao dịch chưa rõ kết quả, đã tra cứu bút toán và tài khoản nhận trước khi trả lại chưa?
14. Tổng dự chi, chi phí lãi, khoản phải trả, lãi đã trả và số dư khách hàng có đối soát được không?

Một khoản lãi tiền gửi được xử lý đúng khi ngân hàng giải thích được **số lãi nào chỉ là ước tính, số nào đã phát sinh và được dự chi, số nào đã thực trả, cách tính dựa trên gốc/lãi suất/ngày nào và bút toán nào làm thay đổi nghĩa vụ hoặc số dư khách hàng**. Việc tách rõ ba trạng thái giúp ngân hàng tư vấn đúng, ghi nhận chi phí đúng kỳ, thanh toán đúng một lần và xử lý nhất quán các trường hợp rút trước hạn, tái tục hoặc giao dịch chưa rõ kết quả.
