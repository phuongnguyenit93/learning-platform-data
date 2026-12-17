# Xử lý đáo hạn trùng ngày nghỉ và lệnh nhận tiền đang chờ

Case study này đặt người học vào vai BA nghiệp vụ tiền gửi tại ngân hàng. Một khoản tiền gửi có ngày đáo hạn rơi vào Chủ nhật; khách hàng đã gửi chỉ thị tái tục trước giờ chốt. Cùng thời điểm, một lệnh chuyển tiền đến tài khoản thanh toán liên kết đang ở trạng thái chờ. Khách hàng muốn dùng khoản tiền nhận dự kiến để mở thêm một khoản tiền gửi mới.

Người phân tích phải xác định ngày xử lý đáo hạn, số lãi phải trả, số tiền được tái tục, số dư thực sự khả dụng, điều kiện ghi Có tiền nhận và thời điểm được phép mở khoản tiền gửi mới. Mọi kết luận phải dựa trên điều khoản sản phẩm, lịch ngày làm việc, chỉ thị đã được ngân hàng tiếp nhận và bằng chứng thanh toán.

Các quy ước ngày đáo hạn, cách tính lãi và thời điểm ghi sổ dưới đây là quy tắc giả định của sản phẩm trong case study. Khi áp dụng vào ngân hàng thực tế, phải đối chiếu hợp đồng tiền gửi, biểu lãi suất, quy tắc ngày nghỉ và quy trình vận hành của chính ngân hàng.

## 1. Hồ sơ khách hàng và khoản tiền gửi

Khách hàng doanh nghiệp An Phúc có:

| Thuộc tính | Giá trị |
|---|---|
| Mã khách hàng | C-047 |
| Tài khoản thanh toán liên kết | CASA-047-01 |
| Số dư CASA đầu ngày 01/06/2026 | 30.000.000 VND |
| Hold/phong tỏa hoặc lệnh chi khác trên CASA trong case | Không có |
| Phí tài khoản/tiền gửi phát sinh trong case | Không có |
| Khoản tiền gửi có kỳ hạn | TD-47001 |
| Số tiền gốc | 1.000.000.000 VND |
| Ngày bắt đầu/ngày giá trị | 02/03/2026 |
| Kỳ hạn | 90 ngày |
| Ngày đáo hạn ghi trên hợp đồng | 31/05/2026 |
| Lãi suất trong kỳ cũ | 5,40%/năm, cố định |
| Cơ sở tính lãi | Actual/365, lãi đơn |
| Cách trả lãi | Trả vào CASA-047-01 khi đáo hạn |
| Phương thức tái tục mặc định | Tái tục gốc, lãi trả về CASA |
| Kỳ hạn tái tục | 3 tháng |
| Lãi suất tái tục áp dụng trong case | 5,10%/năm tại ngày xử lý tái tục |

Điều khoản ngày nghỉ của sản phẩm quy định:

- Nếu ngày đáo hạn rơi vào ngày ngân hàng không làm việc, ngân hàng xử lý vào ngày làm việc kế tiếp.
- Trong case này, lãi tiếp tục tính theo lãi suất hợp đồng cũ đến ngày xử lý kế tiếp, theo quy ước ngày tính lãi Actual/365 của sản phẩm.
- Ngày giá trị đáo hạn điều chỉnh và ngày ghi nhận tái tục là ngày làm việc kế tiếp; không ghi sổ vào ngày nghỉ.
- Chỉ thị thay đổi phương thức đáo hạn phải được ngân hàng nhận trước 16:00 của ngày làm việc liền trước ngày đáo hạn theo lịch hợp đồng.
- Nếu khách hàng không có chỉ thị hợp lệ khác, áp dụng phương thức tái tục mặc định đã đăng ký.

Ngày 31/05/2026 là Chủ nhật. Ngày làm việc kế tiếp trong lịch của case là thứ Hai 01/06/2026.

## 2. Chỉ thị đáo hạn của khách hàng

Ngày thứ Sáu 29/05/2026, khách hàng gửi yêu cầu qua kênh ngân hàng số dành cho doanh nghiệp:

| Thời điểm | Nội dung |
|---|---|
| 15:55 | Ngân hàng nhận yêu cầu xác nhận tái tục gốc 1 tỷ đồng trong 3 tháng; toàn bộ lãi kỳ cũ trả vào CASA-047-01. |
| 15:56 | Hệ thống kiểm tra chữ ký số và quyền của người lập/người duyệt theo hồ sơ tài khoản. |
| 15:58 | Chỉ thị được phê duyệt hợp lệ và chuyển sang trạng thái Accepted. |
| 16:00 | Hết giờ chốt nhận chỉ thị đáo hạn cho kỳ này. |

Chỉ thị được nhận và phê duyệt trước giờ chốt. Vì vậy, vào ngày xử lý đáo hạn, ngân hàng phải tái tục phần gốc 1 tỷ đồng và trả lãi kỳ cũ vào CASA.

Một nhân viên chăm sóc khách hàng ghi chú rằng khách hàng đã gọi điện lúc 16:10 cùng ngày để hỏi khả năng tất toán toàn bộ. Cuộc gọi chỉ là yêu cầu hỏi thông tin, không có xác thực và phê duyệt chỉ thị thay đổi. Ghi chú cuộc gọi không thay thế chỉ thị đáo hạn hợp lệ; chỉ thị đã được chấp nhận lúc 15:58 vẫn có hiệu lực trong case này.

## 3. Lệnh nhận tiền đang chờ

Khách hàng đang chờ một khoản chuyển tiền từ đối tác Minh Hải để mở thêm một khoản tiền gửi mới.

| Thuộc tính | Giá trị |
|---|---|
| Mã tham chiếu nhận tiền | IN-88001 |
| Tài khoản thụ hưởng | CASA-047-01 |
| Người chuyển | Công ty Minh Hải |
| Số tiền | 200.000.000 VND |
| Ngân hàng gửi | Ngân hàng X |
| Mục đích | Thanh toán hợp đồng MH-2026-051 |
| Thời điểm ngân hàng gửi tạo lệnh | 29/05/2026, 16:45 |
| Thời điểm ngân hàng nhận nhận thông điệp | 29/05/2026, 16:52 |
| Trạng thái thông điệp | Accepted by receiving rail |
| Trạng thái nội bộ tại ngân hàng nhận | Pending settlement |
| Bằng chứng statement tại thời điểm 16:52 | Chưa có |

Giờ cut-off nhận và quyết toán của tuyến chuyển tiền trong case là 16:30 ngày làm việc. Lệnh IN-88001 được gửi sau cut-off. Thông điệp Accepted chỉ xác nhận hệ thống thanh toán đã tiếp nhận thông điệp để xử lý; chưa chứng minh tiền đã quyết toán vào tài khoản settlement của ngân hàng nhận và chưa phải căn cứ ghi Có CASA-047-01.

Ngày thứ Hai 01/06/2026:

- 09:05: khách hàng yêu cầu mở thêm một khoản tiền gửi 3 tháng trị giá 200.000.000 VND từ tiền IN-88001 khi tiền về.
- 09:05: giao dịch nhận tiền vẫn ở Pending settlement; chưa có statement và CASA chưa được ghi Có khoản 200 triệu.
- 09:20: ngân hàng nhận statement/settlement confirmation cho IN-88001, xác nhận đã nhận đủ 200.000.000 VND, ngày giá trị 01/06/2026.
- 09:22: ngân hàng ghi Có 200.000.000 VND vào CASA-047-01.
- 09:30: ngân hàng thực hiện chỉ thị mở khoản tiền gửi mới sau khi kiểm tra số dư khả dụng và điều kiện sản phẩm.

Lãi suất tiền gửi mới trong case là 5,00%/năm cho kỳ hạn 3 tháng, áp dụng tại thời điểm ngân hàng thực sự mở khoản tiền gửi mới lúc 09:30 ngày 01/06/2026. Không có thỏa thuận khóa lãi suất từ ngày khách hàng gửi lệnh nhận tiền.

## 4. Quy tắc xử lý lệnh nhận tiền trong case

Ngân hàng áp dụng các trạng thái nghiệp vụ:

| Trạng thái | Ý nghĩa | Tác động đến CASA |
|---|---|---|
| Received | Đã nhận được thông điệp từ tuyến. | Chưa tự động ghi Có. |
| Accepted | Tuyến đã tiếp nhận thông điệp để xử lý. | Chưa tự động ghi Có. |
| Pending settlement | Chưa có bằng chứng quyết toán cuối cùng. | Không cộng vào số dư ghi sổ hoặc khả dụng. |
| Settled | Có bằng chứng tiền đã quyết toán về tài khoản settlement của ngân hàng. | Đủ điều kiện chuyển sang bước ghi Có người thụ hưởng theo quy tắc sản phẩm. |
| Credited | CASA của khách hàng đã được ghi Có. | Số dư ghi sổ tăng; số dư khả dụng tăng theo quy tắc tài khoản. |
| Rejected/Returned | Lệnh bị từ chối hoặc tiền bị trả lại. | Không ghi Có; nếu đã ghi Có trước đó thì xử lý theo quy trình điều chỉnh/thu hồi có liên kết. |

Trong case, chỉ khi có settlement confirmation/statement phù hợp và hoàn tất kiểm tra tài khoản thụ hưởng, ngân hàng mới ghi Có 200 triệu vào CASA. Không dùng trạng thái Accepted làm bằng chứng tiền đã đến.

## 5. Quy ước tính lãi tiền gửi đáo hạn ngày nghỉ

Đối với TD-47001, dữ liệu tính lãi:

- Gốc: 1.000.000.000 VND.
- Lãi suất: 5,40%/năm.
- Ngày bắt đầu tính lãi: 02/03/2026.
- Ngày xử lý đáo hạn điều chỉnh: 01/06/2026.
- Số ngày tính lãi theo quy ước của case: 91 ngày.
- Cơ sở: Actual/365, lãi đơn.

Công thức:

\[
I = P \times r \times \frac{d}{365}
\]

Trong đó:

- \(P\): số tiền gốc.
- \(r\): lãi suất năm dạng thập phân.
- \(d\): số ngày tính lãi theo hợp đồng.

Thay số:

\[
I = 1.000.000.000 \times 5,40\% \times \frac{91}{365}
\]

Lãi trước làm tròn:

\[
I = 13.463.013,6986\ldots \text{ VND}
\]

Theo quy tắc làm tròn đến đồng của case, lãi trả vào CASA là **13.463.014 VND**.

Không dùng số ngày đến ngày đáo hạn Chủ nhật rồi bỏ ngày điều chỉnh nếu điều khoản sản phẩm quy định lãi tiếp tục tính đến ngày làm việc kế tiếp. Ngược lại, cũng không tự cộng thêm ngày lãi nếu hợp đồng sản phẩm thực tế quy định ngày nghỉ chỉ dời ngày thanh toán mà không kéo dài thời gian hưởng lãi. Quy tắc trong hợp đồng là căn cứ quyết định.

## 6. Yêu cầu người học

Hãy phân tích hồ sơ và đưa ra quyết định nghiệp vụ cho ngày 01/06/2026. Cần trả lời đầy đủ các câu hỏi sau:

1. Xác định ngày đáo hạn theo hợp đồng, ngày xử lý thực tế và ngày giá trị của TD-47001. Giải thích vì sao ngày ghi trên hợp đồng và ngày xử lý có thể khác nhau.
2. Xác định chỉ thị đáo hạn nào có hiệu lực. Đánh giá yêu cầu gọi điện lúc 16:10 ngày 29/05 có đủ điều kiện thay thế chỉ thị đã được phê duyệt lúc 15:58 không.
3. Tính lãi kỳ cũ theo quy ước Actual/365 của case. Nêu rõ số ngày, công thức, số lãi trước làm tròn và số lãi ghi Có.
4. Xác định số tiền gốc được tái tục, lãi được trả vào đâu, lãi suất nào áp dụng cho kỳ tái tục và ngày bắt đầu kỳ mới.
5. Tại 09:05 ngày 01/06, lệnh IN-88001 đang Pending settlement. Xác định số dư CASA ghi sổ và số dư khả dụng từ dữ liệu đã biết. Có được dùng 200 triệu đang chờ để mở tiền gửi mới không?
6. Sau khi statement xác nhận settlement lúc 09:20 và ngân hàng ghi Có CASA lúc 09:22, tính lại số dư CASA. Xác định thời điểm sớm nhất có thể ghi Nợ CASA để mở khoản tiền gửi mới 200 triệu.
7. Xác định số tiền còn lại trên CASA sau khi mở khoản tiền gửi mới. Nêu số dư ghi sổ của CASA và số dư tiền gửi có kỳ hạn sau giao dịch.
8. Liệt kê bút toán minh họa cho: tái tục gốc; trả lãi kỳ cũ vào CASA; nhận tiền chuyển đến; mở khoản tiền gửi mới 200 triệu.
9. Nếu IN-88001 bị từ chối lúc 10:00 thay vì settled, ngân hàng phải xử lý yêu cầu mở tiền gửi mới thế nào? Có được tạo khoản tiền gửi 200 triệu rồi chờ tiền về không?
10. Nếu thông điệp IN-88001 được gửi lại ba lần với cùng tham chiếu nghiệp vụ và cùng số tiền, ngân hàng cần ghi nhận thế nào? Nếu khách hàng nhận thêm một lệnh IN-88002 có tham chiếu và hóa đơn riêng, cùng 200 triệu, có được coi là retry không?
11. Nếu khách hàng gửi yêu cầu thay đổi chỉ thị đáo hạn lúc 16:10 ngày 29/05 nhưng lần này đã xác thực đầy đủ, ngân hàng có được tự áp dụng cho kỳ đáo hạn này không? Nêu cách xử lý theo giờ chốt và quy trình ngoại lệ.
12. Xác định dữ liệu và bằng chứng tối thiểu cần lưu để đối soát tiền gửi đáo hạn, tiền nhận và khoản tiền gửi mới.

## 7. Dữ kiện để tự đối chiếu

Không gộp các thời điểm dưới đây thành một giao dịch duy nhất. Mỗi mốc là một trạng thái hoặc một lần ghi sổ khác nhau.

| Thời điểm | TD-47001 | CASA-047-01 | IN-88001 | Yêu cầu mở tiền gửi mới |
|---|---|---|---|---|
| 29/05 15:58 | Chỉ thị tái tục gốc, trả lãi CASA đã được duyệt. | Chưa có biến động từ lệnh nhận tiền. | Chưa được gửi. | Chưa phát sinh. |
| 29/05 16:52 | Chờ ngày xử lý đáo hạn. | Chưa được ghi Có 200 triệu. | Accepted/Pending settlement. | Khách hàng dự kiến dùng tiền nhận. |
| 01/06 09:00 | Tái tục gốc 1 tỷ; trả lãi kỳ cũ vào CASA. | Nhận lãi kỳ cũ. | Vẫn Pending settlement. | Chưa đủ tiền từ IN-88001. |
| 01/06 09:05 | Kỳ tái tục đã mở theo chỉ thị hợp lệ. | Chưa có 200 triệu từ IN-88001. | Pending settlement. | Ghi nhận yêu cầu chờ đủ tiền, chưa mở khoản tiền gửi. |
| 01/06 09:20 | Không đổi. | Statement xác nhận tiền nhận về. | Settled. | Đủ điều kiện chuyển sang bước kiểm tra ghi Có. |
| 01/06 09:22 | Không đổi. | Được ghi Có 200 triệu. | Credited. | Đủ số dư để thực hiện nếu các kiểm tra khác đạt. |
| 01/06 09:30 | Không đổi. | Bị ghi Nợ 200 triệu để mở tiền gửi mới. | Đã ghi Có. | Khoản tiền gửi mới được mở. |

## 8. Kết quả tính toán và trạng thái mong đợi

### 8.1. Lãi kỳ cũ

Lãi kỳ cũ được tính 91 ngày theo quy ước của case:

\[
1.000.000.000 \times 0,054 \times \frac{91}{365}
= 13.463.013,6986\ldots
\]

Làm tròn: **13.463.014 VND**.

### 8.2. Tái tục khoản gốc

Ngày 01/06/2026:

- Đóng kỳ cũ TD-47001 theo sự kiện đáo hạn.
- Mở kỳ tái tục mới với gốc 1.000.000.000 VND.
- Kỳ hạn 3 tháng.
- Lãi suất kỳ mới 5,10%/năm theo biểu lãi suất áp dụng tại ngày tái tục trong case.
- Ngày bắt đầu/ngày giá trị kỳ mới: 01/06/2026.
- Ngày đáo hạn dự kiến: 01/09/2026.
- Lãi kỳ cũ 13.463.014 VND được ghi Có CASA-047-01.

Gốc 1 tỷ không đi qua CASA trong quy trình tái tục gốc. Không ghi Có CASA 1 tỷ rồi ghi Nợ CASA 1 tỷ nếu sản phẩm hạch toán tái tục nội bộ; phải dùng bút toán chuyển giữa nghĩa vụ tiền gửi kỳ cũ và nghĩa vụ tiền gửi kỳ mới.

### 8.3. Số dư CASA trước khi tiền nhận về

Số dư CASA đầu ngày: 30.000.000 VND.

Sau khi ghi Có lãi kỳ cũ:

\[
30.000.000 + 13.463.014 = 43.463.014 \text{ VND}
\]

Tại 09:05, IN-88001 vẫn Pending settlement và chưa ghi Có. Vì vậy, số dư ghi sổ và số dư khả dụng từ các dữ kiện của case đều là **43.463.014 VND**. Khoản 200 triệu không được tính vào số dư hoặc nguồn tiền để mở tiền gửi mới.

### 8.4. Sau khi nhận và ghi Có tiền chuyển đến

Sau khi có settlement confirmation lúc 09:20 và ghi Có CASA lúc 09:22:

\[
43.463.014 + 200.000.000 = 243.463.014 \text{ VND}
\]

Số dư CASA trước khi mở khoản tiền gửi mới là **243.463.014 VND**.

### 8.5. Sau khi mở khoản tiền gửi mới

Ngân hàng ghi Nợ CASA 200 triệu để mở tiền gửi mới:

\[
243.463.014 - 200.000.000 = 43.463.014 \text{ VND}
\]

Kết quả sau 09:30:

| Thành phần | Số tiền |
|---|---:|
| Tiền gửi có kỳ hạn tái tục từ TD-47001 | 1.000.000.000 VND |
| Tiền gửi có kỳ hạn mới từ IN-88001 | 200.000.000 VND |
| Tổng tiền gửi có kỳ hạn sau xử lý | 1.200.000.000 VND |
| Lãi kỳ cũ đã trả vào CASA | 13.463.014 VND |
| Số dư CASA cuối các giao dịch trong case | 43.463.014 VND |

Không cộng lãi kỳ cũ vào gốc tái tục vì chỉ thị hợp lệ yêu cầu tái tục gốc, trả lãi vào CASA. Khoản 200 triệu được mở thành một hợp đồng tiền gửi mới, có mã hợp đồng, ngày giá trị và kỳ hạn riêng.

## 9. Bút toán minh họa

Các tài khoản dưới đây là tên tài khoản minh họa theo bản chất nghiệp vụ. Số hiệu tài khoản và cách hạch toán cụ thể phải theo hệ thống tài khoản, chính sách kế toán và cấu hình Core Banking của ngân hàng.

### 9.1. Tái tục gốc 1 tỷ đồng

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi có kỳ hạn TD-47001 kỳ cũ | 1.000.000.000 |  |
| Tiền gửi có kỳ hạn TD-47001-R kỳ mới |  | 1.000.000.000 |

Đây là chuyển đổi nghĩa vụ tiền gửi từ hợp đồng cũ sang hợp đồng tái tục mới. Tổng nghĩa vụ tiền gửi gốc vẫn là 1 tỷ đồng; không làm tăng CASA.

### 9.2. Trả lãi kỳ cũ vào CASA

Nếu lãi đã được trích trước vào tài khoản lãi phải trả:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Lãi phải trả tiền gửi có kỳ hạn | 13.463.014 |  |
| Tiền gửi thanh toán CASA-047-01 |  | 13.463.014 |

Nếu ngân hàng chưa trích trước lãi, bút toán ghi nhận chi phí lãi và nghĩa vụ trả lãi phải theo quy trình kế toán tương ứng; không ghi nhận chi phí hai lần.

### 9.3. Nhận tiền chuyển đến

Khi settlement đã được xác nhận và ngân hàng ghi Có người thụ hưởng:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi tại NHNN/Nostro/tài khoản settlement | 200.000.000 |  |
| Tiền gửi thanh toán CASA-047-01 |  | 200.000.000 |

Ở trạng thái Accepted/Pending settlement, chưa ghi bút toán ghi Có CASA. Nếu ngân hàng có tài khoản theo dõi thông điệp hoặc khoản đang chuyển, phải tuân thủ quy trình riêng và không trình bày khoản đó là số dư khả dụng của khách hàng.

### 9.4. Mở tiền gửi mới 200 triệu

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán CASA-047-01 | 200.000.000 |  |
| Tiền gửi có kỳ hạn TD-47002 |  | 200.000.000 |

Sau bút toán này, CASA còn 43.463.014 VND; nghĩa vụ tiền gửi có kỳ hạn tăng thêm 200 triệu.

## 10. Xử lý các nhánh ngoại lệ

### 10.1. IN-88001 bị từ chối

Nếu lúc 10:00 ngân hàng nhận kết quả Rejected cuối cùng:

- Không ghi Có 200 triệu vào CASA.
- Không mở TD-47002.
- Giữ lại bằng chứng từ chối, mã lý do và tham chiếu IN-88001.
- Thông báo khách hàng rằng nguồn tiền chưa được nhận.
- Nếu khách hàng vẫn muốn mở tiền gửi, yêu cầu chỉ thị mới với nguồn tiền đã có sẵn hoặc chờ lệnh nhận tiền mới.
- Không tự động lấy 200 triệu từ nguồn khác của khách hàng nếu chưa có chỉ thị và đủ số dư.

### 10.2. IN-88001 vẫn pending sau cut-off ngày 01/06

Nếu statement chưa xác nhận tiền về trước giờ chốt mở tiền gửi:

- Giữ yêu cầu mở tiền gửi ở trạng thái Waiting for funds/Conditional request.
- Không ghi Nợ CASA và không ghi Có nghĩa vụ tiền gửi mới.
- Không backdate ngày mở tiền gửi về 29/05 hoặc 31/05.
- Khi tiền được ghi Có vào ngày làm việc sau, kiểm tra lại số dư khả dụng và lãi suất tại thời điểm thực hiện.
- Nếu lãi suất hoặc điều kiện sản phẩm thay đổi, lấy xác nhận của khách hàng theo quy tắc báo giá/khóa lãi suất.

### 10.3. Chỉ thị thay đổi đáo hạn sau giờ chốt

Nếu khách hàng gửi chỉ thị thay đổi lúc 16:10 ngày 29/05, dù đã xác thực đầy đủ:

- Ghi nhận thời điểm nhận và kết quả xác thực.
- Không tự áp dụng chỉ thị muộn cho kỳ đáo hạn đã qua giờ chốt nếu quy tắc sản phẩm không cho phép.
- Giữ chỉ thị đã được chấp nhận lúc 15:58 là chỉ thị áp dụng cho kỳ này.
- Chuyển yêu cầu muộn vào quy trình ngoại lệ hoặc áp dụng cho kỳ tiếp theo nếu khách hàng đồng ý và sản phẩm cho phép.
- Nếu có cơ chế override, phải có căn cứ, quyền phê duyệt và dấu vết trước khi xử lý; không sửa timestamp để làm như chỉ thị đến trước giờ chốt.

### 10.4. Thông điệp IN-88001 được gửi lại

Nếu cùng một lệnh IN-88001 được gửi lại ba lần với cùng end-to-end reference, cùng chỉ thị và cùng số tiền:

- Nhận diện là các lần truyền lại của một lệnh nhận tiền.
- Lưu từng lần nhận thông điệp để truy vết nhưng chỉ tạo một hiệu lực ghi Có.
- Không cộng 200 triệu ba lần và không tạo ba khoản tiền gửi mới.
- Nếu cùng mã tham chiếu nhưng số tiền hoặc đồng tiền khác, mở exception mâu thuẫn dữ liệu.

### 10.5. Hai lệnh nhận tiền hợp lệ

Nếu ngân hàng nhận thêm IN-88002 trị giá 200 triệu, có end-to-end reference khác, hóa đơn MH-2026-052 riêng và chỉ thị thanh toán riêng:

- IN-88002 là một lệnh nhận tiền độc lập nếu được xác minh hợp lệ.
- Không coi IN-88002 là retry của IN-88001 chỉ vì cùng người chuyển, cùng người nhận và cùng số tiền.
- Mỗi lệnh có settlement reference, bút toán ghi Có và đối soát riêng.
- Chỉ mở tiền gửi mới từ tổng số tiền đã thực sự được ghi Có và theo đúng chỉ thị của khách hàng.

## 11. Hồ sơ và dữ liệu phải lưu

Để giải thích được vì sao khoản tiền gửi được tái tục và vì sao khoản tiền nhận chưa được sử dụng ở một thời điểm nhất định, hồ sơ phải lưu tối thiểu:

| Nhóm dữ liệu | Trường cần lưu |
|---|---|
| Hợp đồng tiền gửi cũ | deposit_id, customer_id, principal, currency, start_date, contractual_maturity_date, tenor, rate, day_count_basis, payout_instruction. |
| Lịch ngày làm việc | contractual_maturity_date, holiday_calendar_id, adjusted_processing_date, value_date, rule_version. |
| Chỉ thị đáo hạn | instruction_id, instruction_type, received_time, authenticated_user, approval_user, approval_time, cutoff_time, status. |
| Tính lãi | principal, rate, start_date, end_date, day_count, formula, unrounded_interest, rounded_interest, rounding_rule. |
| Hợp đồng tái tục | new_deposit_id, principal, rate, tenor, start_date, maturity_date, renewal_instruction_id. |
| Lệnh nhận tiền | inbound_transaction_id, end_to_end_reference, sender, beneficiary_account, amount, currency, received_time, status, event_id. |
| Settlement | settlement_reference, statement_id, settlement_amount, value_date, settlement_time, counterparty. |
| Ghi Có CASA | posting_id, account_id, amount, currency, posting_time, value_date, available_time. |
| Khoản tiền gửi mới | new_deposit_id, funding_account, amount, rate, tenor, booking_time, value_date, instruction_id. |
| Audit trail | old_status, new_status, actor, timestamp, reason, approval_reference, source_evidence. |

Phải lưu được ảnh chụp hoặc phiên bản điều khoản sản phẩm áp dụng tại thời điểm giao kết, lịch ngày nghỉ đã dùng, biểu lãi suất tại ngày tái tục và bằng chứng statement/settlement. Không chỉ lưu trạng thái cuối cùng.

## 12. Điểm kiểm soát số dư và đối soát

Đối soát phải tách riêng bốn nhóm:

1. Tiền gửi có kỳ hạn cũ TD-47001: gốc 1 tỷ, lãi kỳ cũ và trạng thái đóng do đáo hạn.
2. Tiền gửi có kỳ hạn tái tục: gốc 1 tỷ, lãi suất mới, kỳ hạn mới và ngày giá trị 01/06.
3. Tiền nhận IN-88001: thông điệp accepted/pending, settlement 200 triệu, ghi Có CASA và tham chiếu statement.
4. Tiền gửi mới TD-47002: nguồn tiền CASA, số tiền 200 triệu, thời điểm mở 09:30 và ngày giá trị 01/06.

Các kiểm tra số dư:

- Tổng ghi Nợ/Có của từng bút toán phải cân bằng.
- Gốc TD-47001 cũ được chuyển sang TD tái tục đúng một lần.
- Lãi 13.463.014 VND chỉ được ghi Có CASA một lần.
- IN-88001 chỉ làm tăng CASA một lần sau settlement và posting.
- TD-47002 chỉ được mở sau khi CASA có đủ số dư khả dụng.
- Số dư CASA sau khi mở TD-47002 là 43.463.014 VND.
- Không ghi nhận 200 triệu khi còn Pending settlement.
- Không cộng khoản pending vào số dư khả dụng hoặc dùng làm nguồn tiền gửi.
- Mọi điều chỉnh do duplicate, return hoặc sai số tiền phải liên kết với posting và event gốc.

## 13. Các câu hỏi mở rộng để kiểm tra ngoại lệ

1. Nếu lịch ngày nghỉ của ngân hàng bị cập nhật và 01/06 cũng trở thành ngày nghỉ, ngày xử lý đáo hạn và số ngày tính lãi được xác định thế nào theo hợp đồng?
2. Nếu khách hàng gửi chỉ thị thay đổi lúc 15:59 nhưng hệ thống chỉ hoàn tất xác thực lúc 16:02 do lỗi kênh, cần căn cứ nào để xác định thời điểm chỉ thị được ngân hàng nhận hợp lệ?
3. Nếu lãi suất tái tục thay đổi trong ngày 01/06, ngân hàng áp dụng mức lãi suất nào và phải chứng minh việc công bố/khóa lãi suất ra sao?
4. Nếu statement xác nhận settlement 200 triệu nhưng thông tin người thụ hưởng không khớp, ngân hàng có được ghi Có CASA ngay không? Cần kiểm tra gì trước khi phân bổ?
5. Nếu ngân hàng ghi Có CASA 200 triệu nhưng sau đó nhận return, xử lý khoản ghi Có và TD-47002 đã mở thế nào? Cần kiểm tra quyền thu hồi, số dư và trạng thái tiền gửi mới trước khi điều chỉnh.
6. Nếu khách hàng đã mở TD-47002 bằng 200 triệu rồi IN-88001 bị xác định là giao dịch duplicate/settlement sai, ngân hàng cần phân biệt lỗi của tuyến và nghĩa vụ của khách hàng ra sao?
7. Nếu IN-88001 và IN-88002 cùng số tiền, cùng người chuyển nhưng khác hóa đơn và reference, bằng chứng nào đủ để xác định hai nghĩa vụ riêng?
8. Nếu batch đáo hạn chạy lặp do retry, làm sao bảo đảm TD tái tục và khoản trả lãi không bị ghi nhận hai lần?

## 14. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| DP-007-01 | TD-47001 có ngày đáo hạn 31/05/2026 là Chủ nhật, ngày làm việc kế tiếp là 01/06/2026. | Ngày xử lý và ngày giá trị được xác định theo điều khoản ngày nghỉ của case; không ghi sổ vào Chủ nhật. |
| DP-007-02 | Chỉ thị tái tục gốc, trả lãi CASA được nhận/phê duyệt lúc 15:58 ngày 29/05, trước cut-off 16:00. | Chỉ thị hợp lệ được áp dụng cho kỳ đáo hạn này. |
| DP-007-03 | Khách hàng gọi lúc 16:10 nhưng không có chỉ thị xác thực/phê duyệt. | Không thay thế chỉ thị đã được chấp nhận; lưu ghi chú cuộc gọi riêng. |
| DP-007-04 | Lãi suất cũ 5,40%, gốc 1 tỷ, Actual/365, 91 ngày. | Lãi trước làm tròn 13.463.013,6986... VND; ghi Có 13.463.014 VND theo quy tắc làm tròn. |
| DP-007-05 | Tái tục gốc-only. | Gốc 1 tỷ được chuyển sang hợp đồng mới; lãi kỳ cũ trả vào CASA; không nhập lãi vào gốc. |
| DP-007-06 | Lãi suất tái tục trong case là 5,10%, kỳ hạn 3 tháng, ngày bắt đầu 01/06. | Hợp đồng mới ghi đúng rate, tenor, start date và maturity date 01/09/2026. |
| DP-007-07 | IN-88001 ở Accepted/Pending settlement lúc 09:05. | Không ghi Có 200 triệu vào CASA và không mở TD-47002 từ khoản pending. |
| DP-007-08 | CASA đầu ngày 30 triệu, đã nhận lãi 13.463.014, IN-88001 chưa settled. | Số dư CASA theo dữ kiện là 43.463.014 VND. |
| DP-007-09 | Statement xác nhận IN-88001 settled 200 triệu lúc 09:20, posting CASA lúc 09:22. | Ghi Có CASA đúng 200 triệu một lần, gắn settlement reference và value date 01/06. |
| DP-007-10 | CASA có 243.463.014 VND sau khi nhận tiền, khách hàng yêu cầu mở TD mới 200 triệu. | Có thể ghi Nợ CASA và mở TD-47002 sau khi kiểm tra số dư khả dụng, điều kiện và phê duyệt. |
| DP-007-11 | TD-47002 được mở lúc 09:30 bằng 200 triệu. | CASA còn 43.463.014 VND; TD có kỳ hạn tăng thêm 200 triệu. |
| DP-007-12 | IN-88001 bị Rejected trước khi ghi Có. | Không mở TD-47002 từ nguồn tiền này; yêu cầu khách hàng chọn nguồn khác hoặc chờ giao dịch mới. |
| DP-007-13 | IN-88001 vẫn pending sau cut-off mở tiền gửi. | Giữ yêu cầu ở trạng thái chờ; không ghi sổ, không backdate, kiểm tra lại lãi suất khi thực hiện sau. |
| DP-007-14 | IN-88001 được gửi lại ba lần với cùng reference và cùng nội dung. | Chỉ một giao dịch nhận tiền và một lần ghi Có CASA; lưu các lần truyền để truy vết. |
| DP-007-15 | IN-88002 có reference, hóa đơn và chỉ thị riêng, cùng người gửi và cùng số tiền với IN-88001. | Xử lý như lệnh nhận tiền độc lập sau xác minh; không coi là retry theo số tiền/người gửi. |
| DP-007-16 | Chỉ thị thay đổi đáo hạn được nhận lúc 16:10, sau cut-off 16:00. | Không tự áp dụng cho kỳ này; chuyển ngoại lệ hoặc kỳ tiếp theo theo quy trình được phê duyệt. |
| DP-007-17 | Batch tái tục chạy lại sau timeout. | Không tạo hợp đồng tái tục hoặc bút toán lãi thứ hai; trả kết quả xử lý gốc. |
| DP-007-18 | Settlement đã xác nhận nhưng tài khoản thụ hưởng hoặc thông tin người nhận không khớp. | Đưa vào kiểm tra/exception; chưa ghi Có khách hàng cho đến khi đủ điều kiện phân bổ. |
| DP-007-19 | Statement/settlement và posting CASA có số tiền khác nhau. | Mở exception, đối chiếu phí/đồng tiền/partial và không tự điều chỉnh số dư. |
| DP-007-20 | Khách hàng yêu cầu dùng pending incoming transfer để mở tiền gửi trước khi settlement. | Từ chối ghi sổ trước; chỉ thực hiện khi tiền được ghi Có và khả dụng hoặc có sản phẩm tài trợ riêng được phê duyệt. |
| DP-007-21 | Lãi kỳ cũ đã được trích trước vào lãi phải trả. | Khi trả lãi, tất toán lãi phải trả và ghi Có CASA; không ghi nhận chi phí lãi lần hai. |
| DP-007-22 | Gốc cũ được tái tục. | Bút toán Nợ nghĩa vụ TD cũ/Có nghĩa vụ TD mới cân bằng và không làm thay đổi CASA. |
| DP-007-23 | Tiền nhận được ghi Có CASA sau settlement. | Bút toán Nợ tài sản settlement/Có tiền gửi thanh toán khách hàng cân bằng. |
| DP-007-24 | Mở TD-47002 từ CASA. | Bút toán Nợ CASA/Có tiền gửi có kỳ hạn mới cân bằng, đúng funding account và amount. |
| DP-007-25 | Hồ sơ đáo hạn và nhận tiền được kiểm tra. | Truy xuất được hợp đồng, lịch nghỉ, chỉ thị, quyền phê duyệt, phép tính lãi, message, statement, posting và audit trail. |
| DP-007-26 | Số dư cuối ngày sau các giao dịch trong case được đối soát. | CASA 43.463.014 VND; tiền gửi có kỳ hạn gồm 1 tỷ tái tục và 200 triệu mới; không có posting pending chưa giải thích. |

## 15. Thuật ngữ nghiệp vụ

- **Contractual maturity date:** ngày đáo hạn ghi trong hợp đồng tiền gửi.
- **Adjusted processing date:** ngày làm việc được dùng để xử lý khi đáo hạn rơi vào ngày nghỉ theo điều khoản sản phẩm.
- **Value date/ngày giá trị:** ngày có hiệu lực tài chính của giao dịch theo quy tắc sản phẩm.
- **Rollover/renewal:** tái tục khoản tiền gửi sang kỳ hạn mới.
- **Principal-only renewal:** chỉ tái tục gốc, lãi được trả ra tài khoản khác.
- **Auto-renewal:** tái tục tự động theo chỉ thị mặc định nếu khách hàng không thay đổi hợp lệ.
- **Cut-off:** giờ chốt nhận chỉ thị hoặc xử lý giao dịch trong một chu kỳ.
- **Accepted:** thông điệp đã được hệ thống/tuyến tiếp nhận; chưa mặc nhiên là settlement.
- **Pending settlement:** lệnh nhận tiền đang chờ quyết toán.
- **Settlement confirmation:** bằng chứng xác nhận tiền đã quyết toán.
- **Available balance:** số dư khách hàng có thể sử dụng theo quy tắc tài khoản.
- **Duplicate delivery:** cùng một thông điệp nghiệp vụ được truyền lại nhiều lần.
- **End-to-end reference:** mã tham chiếu dùng để liên kết giao dịch giữa các bên.

## 16. Nguyên tắc vận hành

Đáo hạn trùng ngày nghỉ phải được xử lý theo điều khoản sản phẩm và lịch ngày làm việc; chỉ thị đáo hạn có hiệu lực phải được xác định theo thời điểm nhận, xác thực, phê duyệt và cut-off. Lãi phải tính đúng số ngày và quy tắc làm tròn. Lệnh nhận tiền Accepted/Pending settlement chưa làm tăng số dư khách hàng và không được dùng làm nguồn mở tiền gửi mới. Chỉ sau khi settlement được xác nhận, CASA được ghi Có và số dư khả dụng được kiểm tra, ngân hàng mới thực hiện khoản tiền gửi mới. Mỗi lần tái tục, ghi lãi, nhận tiền và mở tiền gửi phải có mã tham chiếu, bút toán cân bằng và dấu vết kiểm toán riêng.
