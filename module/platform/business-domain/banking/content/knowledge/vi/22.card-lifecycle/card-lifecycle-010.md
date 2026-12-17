# Tình huống khóa thẻ nhưng giao dịch trước đó đến quyết toán

Khóa thẻ là thao tác thay đổi trạng thái sử dụng thẻ để ngăn hoặc hạn chế các giao dịch mới theo chính sách ngân hàng. Thao tác này không tự động hủy những giao dịch đã được cấp phép trước thời điểm khóa. Một giao dịch mua hàng có thể đã được ngân hàng phát hành chấp thuận, khoản tiền đã được giữ trên tài khoản, nhưng dữ liệu thanh toán cuối cùng từ đơn vị chấp nhận thẻ chỉ đến sau đó. Khi đó ngân hàng vẫn phải đối chiếu và xử lý giao dịch theo trạng thái gốc, ngay cả khi thẻ hiện đang ở trạng thái khóa.

Bài thực hành dùng thẻ ghi nợ liên kết với tài khoản thanh toán. Giao dịch tại khách sạn được cấp phép và giữ tiền trước; chủ thẻ khóa thẻ sau khi nghi ngờ thẻ bị lộ; ngày hôm sau khách sạn gửi bản ghi thanh toán cuối cùng với số tiền thấp hơn khoản đã giữ. Ngân hàng cần phân biệt trạng thái thẻ với trạng thái giao dịch, chuyển khoản giữ thành bút toán ghi nợ đúng một lần, giải phóng phần giữ thừa và đối soát với dữ liệu clearing/settlement.

Các mốc và quy tắc trong ví dụ là giả định học tập. Quy tắc thực tế còn phụ thuộc loại thẻ, mạng lưới thẻ, điều khoản phát hành, loại giao dịch, khả năng xử lý ngoại tuyến và chính sách của ngân hàng.

## 1. Hồ sơ thẻ và dữ kiện giao dịch

Khách hàng Nguyễn An sử dụng thẻ ghi nợ do Ngân hàng A phát hành. Thẻ liên kết với tài khoản thanh toán VND. An thanh toán tại khách sạn trước khi khóa thẻ.

| Dữ kiện | Giá trị giả định |
|---|---|
| Chủ thẻ | Nguyễn An, CIF A-10025 |
| Ngân hàng phát hành | Ngân hàng A |
| Số thẻ hiển thị | **** **** **** 4455 |
| Mã thẻ nội bộ | CARD-4455 |
| Tài khoản liên kết | ACC-10025-01, VND |
| Số dư sổ cái trước giao dịch | 18.000.000 VND |
| Số dư khả dụng trước giao dịch | 18.000.000 VND |
| Đơn vị chấp nhận thẻ | Khách sạn Riverside |
| Số tiền yêu cầu cấp phép | 2.400.000 VND |
| Mã cấp phép | AUTH-20261215-7781 |
| Mã tham chiếu giao dịch | RRN-6157781 |
| Thời điểm cấp phép | 15/12/2026, 14:05 |
| Thời điểm khách hàng khóa thẻ | 15/12/2026, 14:20 |
| Số tiền merchant gửi clearing | 2.250.000 VND |
| Thời điểm nhận presentment | 16/12/2026, 10:00 |
| Phí chủ thẻ | 0 VND trong ví dụ |

Giả định nghiệp vụ:

- Giao dịch 2.400.000 VND đã được cấp phép trực tuyến trước khi thẻ bị khóa.
- Ngân hàng A đã tạo khoản giữ 2.400.000 VND trên tài khoản thanh toán.
- Khách sạn hoàn tất dịch vụ và gửi số tiền cuối cùng 2.250.000 VND.
- Bản ghi clearing có mã cấp phép/tham chiếu đủ để đối chiếu với giao dịch ban đầu.
- Không có giao dịch khác, phong tỏa tài khoản hoặc khoản giữ khác trong ví dụ.
- Ngân hàng A xử lý presentment hợp lệ và hạch toán số tiền cuối cùng; phần hold thừa 150.000 VND được giải phóng.

## 2. Phân biệt trạng thái thẻ và trạng thái giao dịch

Trạng thái thẻ mô tả khả năng sử dụng phương tiện thanh toán. Trạng thái giao dịch mô tả hành trình của một khoản thanh toán cụ thể. Hai trạng thái liên quan nhưng không thay thế nhau.

| Trạng thái thẻ | Ý nghĩa | Ảnh hưởng đến giao dịch đã được cấp phép |
|---|---|---|
| Active | Thẻ đang được phép sử dụng theo hạn mức và kiểm soát. | Giao dịch mới có thể được xem xét cấp phép. |
| Temporarily locked | Chủ thẻ/ngân hàng tạm khóa để ngăn giao dịch mới theo phạm vi cấu hình. | Không tự hủy giao dịch đã được chấp thuận trước đó. |
| Blocked/Hotlisted | Thẻ bị chặn do mất, trộm, gian lận hoặc quyết định kiểm soát. | Ngăn các yêu cầu mới theo quy tắc; giao dịch cũ vẫn phải được đối chiếu và xử lý. |
| Expired | Thẻ hết hạn. | Không tự xóa nghĩa vụ thanh toán của giao dịch đã phát sinh khi thẻ còn hiệu lực. |
| Replaced | Thẻ cũ được thay bằng thẻ mới. | Giao dịch cũ vẫn gắn với mã thẻ/tài khoản và tham chiếu gốc; không chuyển tùy tiện sang giao dịch của thẻ mới. |
| Closed | Quan hệ thẻ đã đóng. | Không nhận giao dịch mới theo chính sách; các giao dịch đã phát sinh, hoàn tiền và tranh chấp vẫn cần được xử lý. |

Ví dụ giao dịch khách sạn được cấp phép lúc 14:05. Khi An khóa thẻ lúc 14:20, giao dịch đã có quyết định chấp thuận và khoản giữ tương ứng. Lệnh khóa thẻ không làm quyết định cấp phép trước đó biến mất.

Khóa thẻ cũng không đồng nghĩa phong tỏa tài khoản thanh toán. Trong tình huống này, thẻ bị khóa nhưng tài khoản vẫn hoạt động. Nếu ngân hàng đồng thời phong tỏa tài khoản theo căn cứ riêng, tác động đến việc ghi nợ presentment phải được xem xét theo quyết định phong tỏa và điều khoản sản phẩm.

## 3. Phân biệt các bước trong giao dịch thẻ

Một giao dịch thẻ thường có các bước nghiệp vụ sau:

| Bước | Ý nghĩa | Tác động đến số dư tài khoản ghi nợ |
|---|---|---|
| Authorization – cấp phép | Ngân hàng phát hành quyết định chấp thuận/từ chối yêu cầu tại thời điểm giao dịch. | Nếu chấp thuận, có thể tạo hold làm giảm số dư khả dụng; chưa nhất thiết ghi nợ sổ cái. |
| Hold/authorization hold | Giữ một phần tiền để bảo đảm giao dịch đã được cấp phép. | Số dư khả dụng giảm; số dư sổ cái thường chưa đổi trong mô hình thẻ ghi nợ này. |
| Completion/Capture | Merchant hoàn tất dịch vụ và xác định số tiền cuối cùng cần thu. | Có thể phát sinh bản ghi hoàn tất; chưa chắc tiền đã được quyết toán. |
| Clearing/Presentment | Merchant/acquirer gửi dữ liệu giao dịch tài chính đến mạng lưới/ngân hàng phát hành. | Ngân hàng phát hành đối chiếu với cấp phép và chuẩn bị ghi sổ. |
| Settlement – quyết toán | Các bên thanh toán nghĩa vụ tiền theo quy tắc mạng lưới. | Tiền quyết toán giữa các tổ chức thay đổi; phải đối chiếu với khoản phải trả/nhận của ngân hàng. |
| Posting – ghi sổ khách hàng | Ngân hàng ghi nợ tài khoản chủ thẻ theo số tiền được chấp nhận. | Số dư sổ cái và khả dụng giảm; hold được tiêu thụ/đóng tương ứng. |
| Reversal/Refund | Hủy cấp phép trước presentment hoặc hoàn tiền sau giao dịch, tùy loại thông điệp. | Reversal giải phóng hold; refund sau ghi sổ là khoản ghi có riêng. |

Authorization không phải settlement. Hold không phải khoản ghi nợ cuối cùng. Presentment không phải lúc nào cũng đồng nghĩa merchant đã nhận tiền quyết toán. Ngân hàng phải xác định chính xác sự kiện đã xảy ra trước khi cập nhật trạng thái và số dư.

## 4. Dòng thời gian: cấp phép trước, khóa thẻ sau, presentment đến muộn

| Ngày/giờ | Sự kiện | Trạng thái thẻ | Trạng thái giao dịch | Tác động tài chính |
|---|---|---|---|---|
| 15/12, 14:05 | Khách sạn yêu cầu cấp phép 2.400.000 VND | Active | Authorization approved | Tạo hold 2.400.000 VND. |
| 15/12, 14:06 | Ngân hàng phản hồi chấp thuận | Active | Authorized/Held | Số dư khả dụng giảm; sổ cái chưa giảm. |
| 15/12, 14:20 | An khóa thẻ vì nghi ngờ thông tin thẻ bị lộ | Temporarily locked | Giao dịch cũ vẫn Authorized/Held | Không tự giải phóng hold và không ghi nợ thêm. |
| 15/12, cuối ngày | Ngân hàng chốt số liệu | Temporarily locked | Chờ merchant gửi presentment | Hold tiếp tục được theo dõi theo thời hạn. |
| 16/12, 10:00 | Khách sạn gửi presentment 2.250.000 VND | Temporarily locked | Presentment received/matched | Đối chiếu với AUTH-20261215-7781 và RRN-6157781. |
| 16/12, 10:05 | Ngân hàng xác nhận bản ghi hợp lệ | Temporarily locked | Accepted for posting | Chuyển hold thành ghi nợ 2.250.000 VND; giải phóng 150.000 VND. |
| 16/12, theo phiên | Quyết toán mạng lưới | Temporarily locked | Settled/Posted | Tất toán nghĩa vụ clearing theo báo cáo và hạch toán khách hàng. |

Thẻ vẫn ở trạng thái khóa sau khi giao dịch cũ được quyết toán. Giao dịch hoàn tất không tự mở khóa thẻ. Nếu An muốn sử dụng lại thẻ, phải thực hiện quy trình mở khóa và kiểm soát phù hợp.

## 5. Tác động của khóa thẻ đối với giao dịch đã cấp phép

Khóa thẻ tại 14:20 có hiệu lực đối với các yêu cầu mới theo phạm vi khóa, nhưng không xóa giao dịch đã được chấp thuận lúc 14:05. Ngân hàng cần phân loại các yêu cầu đến sau thời điểm khóa:

- **Presentment khớp với authorization trước khóa:** tiếp tục đối chiếu và xử lý theo quy tắc clearing, dù thẻ hiện đang khóa.
- **Reversal tham chiếu authorization cũ:** xử lý để giải phóng hold nếu hợp lệ; không từ chối chỉ vì thẻ đang khóa.
- **Refund tham chiếu giao dịch đã ghi sổ:** nhận và hạch toán khoản hoàn theo quy tắc; thẻ khóa không làm mất quyền nhận tiền hoàn vào tài khoản liên kết.
- **Authorization mới sau thời điểm khóa:** từ chối hoặc xử lý theo trạng thái khóa và chính sách kiểm soát.
- **Giao dịch ngoại tuyến/stand-in hoặc presentment không có authorization trực tuyến:** đưa vào kiểm tra theo quy tắc mạng lưới và sản phẩm; không mặc định tất cả đều phải từ chối chỉ vì thẻ đang khóa.
- **Recurring/tokenized transaction:** kiểm tra loại giao dịch, trạng thái token và phạm vi khóa; không giả định thao tác khóa vật lý luôn vô hiệu mọi thỏa thuận định kỳ hoặc mọi token theo cùng một thời điểm.

Nếu thẻ bị báo mất hoặc nghi ngờ gian lận, ngân hàng có thể áp dụng hotlist và biện pháp kiểm soát nghiêm ngặt hơn khóa tạm thời. Dù vậy, các presentment hợp lệ của giao dịch đã được cấp phép trước đó vẫn cần được đối chiếu riêng. Trạng thái thẻ không phải căn cứ duy nhất để bỏ qua nghĩa vụ clearing.

## 6. Biến động số dư khi tạo hold

Trước giao dịch, tài khoản ACC-10025 có:

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái | 18.000.000 VND |
| Hold hiện có | 0 VND |
| Số dư khả dụng | 18.000.000 VND |

Khi authorization 2.400.000 VND được chấp thuận:

| Chỉ tiêu | Trước authorization | Sau authorization |
|---|---:|---:|
| Số dư sổ cái | 18.000.000 VND | 18.000.000 VND |
| Hold giao dịch khách sạn | 0 VND | 2.400.000 VND |
| Số dư khả dụng | 18.000.000 VND | 15.600.000 VND |

Trong mô hình này, hold là khoản giữ phục vụ kiểm soát số dư khả dụng. Nó không phải một bút toán ghi nợ tiền gửi cuối cùng. Vì vậy, khi khách hàng khóa thẻ, số dư sổ cái vẫn là 18.000.000 VND và số dư khả dụng vẫn là 15.600.000 VND, trừ khi có giao dịch khác.

Khóa thẻ không được tự động giải phóng hold. Nếu giải phóng hold ngay khi khóa, khách hàng có thể sử dụng lại số tiền đã cam kết cho giao dịch đã được chấp thuận; khi presentment đến, tài khoản có thể không đủ tiền hoặc phát sinh thấu chi ngoài dự kiến.

## 7. Đối chiếu presentment với authorization

Khi nhận presentment 2.250.000 VND, ngân hàng phát hành phải xác minh bản ghi có liên quan đến giao dịch đã cấp phép:

| Dữ liệu | Authorization | Presentment | Kết quả kiểm tra |
|---|---|---|---|
| Mã tham chiếu | RRN-6157781 | RRN-6157781 | Khớp |
| Mã cấp phép | AUTH-20261215-7781 | AUTH-20261215-7781 | Khớp |
| Merchant | Khách sạn Riverside | Khách sạn Riverside | Khớp |
| Ngày giao dịch | 15/12/2026 | 15/12/2026 | Khớp theo dữ liệu tuyến |
| Đồng tiền | VND | VND | Khớp |
| Số tiền | 2.400.000 VND | 2.250.000 VND | Presentment thấp hơn hold 150.000 VND |
| Thẻ | CARD-4455 | CARD-4455 | Khớp |

Presentment thấp hơn số tiền authorization có thể xảy ra khi số tiền cuối cùng thấp hơn khoản ước tính ban đầu, ví dụ khách sạn giữ một mức dự phòng rồi chốt hóa đơn thấp hơn. Ngân hàng phải áp dụng quy tắc loại giao dịch và mạng lưới để xác định presentment có hợp lệ hay không.

Trong ca này, các trường định danh khớp và số tiền cuối cùng thấp hơn khoản giữ. Ngân hàng chấp nhận presentment 2.250.000 VND, chuyển hold tương ứng thành bút toán ghi nợ và giải phóng phần chênh lệch 150.000 VND.

## 8. Bút toán khi presentment được chấp nhận

Giả định ngân hàng ghi nợ khách hàng khi nhận presentment hợp lệ và theo dõi nghĩa vụ thanh toán thẻ:

| Bút toán tại Ngân hàng A | Nợ | Có |
|---|---:|---:|
| Ghi nợ tài khoản thanh toán của An | Tiền gửi khách hàng: 2.250.000 | — |
| Ghi nhận nghĩa vụ thanh toán giao dịch thẻ | — | Phải trả thanh toán thẻ/clearing: 2.250.000 |
| **Tổng** | **2.250.000** | **2.250.000** |

Khi mạng lưới/ngân hàng thanh toán quyết toán:

| Bút toán quyết toán | Nợ | Có |
|---|---:|---:|
| Tất toán nghĩa vụ clearing giao dịch thẻ | Phải trả thanh toán thẻ/clearing: 2.250.000 | — |
| Giảm tài khoản quyết toán của ngân hàng | — | Tài khoản thanh toán/quyết toán: 2.250.000 |

Tài khoản kế toán thực tế có thể khác tùy mô hình thành viên, đơn vị thanh toán, phí mạng lưới và cách ghi nhận net settlement. Tuy nhiên, số tiền giao dịch khách hàng và số tiền clearing phải truy vết được qua mã giao dịch gốc.

Hold 2.400.000 VND được đóng/tiêu thụ. Ngân hàng không ghi nợ 2.250.000 VND rồi tiếp tục trừ 2.400.000 VND hold như một khoản giảm khả dụng độc lập.

## 9. Số dư sau khi presentment đến và phần hold thừa được giải phóng

| Mốc | Số dư sổ cái | Hold còn mở | Số dư khả dụng |
|---|---:|---:|---:|
| Trước authorization | 18.000.000 VND | 0 VND | 18.000.000 VND |
| Sau authorization 2.400.000 VND | 18.000.000 VND | 2.400.000 VND | 15.600.000 VND |
| Sau presentment 2.250.000 VND được ghi sổ | 15.750.000 VND | 0 VND | 15.750.000 VND |

Phần chênh lệch được giải phóng:

\[
2.400.000 - 2.250.000 = 150.000\text{ VND}
\]

Biến động số dư sổ cái:

\[
18.000.000 - 2.250.000 = 15.750.000\text{ VND}
\]

Số dư khả dụng sau ghi sổ là 15.750.000 VND, giả định không có khoản giữ hoặc giao dịch khác. Nếu hệ thống giữ nguyên hold 2.400.000 VND sau khi đã ghi nợ 2.250.000 VND, số dư khả dụng sẽ chỉ còn 13.350.000 VND, tức bị giảm sai thêm 2.400.000 VND.

## 10. Khi presentment khác số tiền đã cấp phép

Số tiền presentment có thể thấp hơn hoặc cao hơn số tiền authorization. Cách xử lý phụ thuộc loại merchant, loại giao dịch, quy tắc mạng lưới, thời hạn presentment và điều khoản tài khoản.

| Tình huống | Ví dụ | Hướng xử lý nghiệp vụ |
|---|---|---|
| Presentment thấp hơn hold | Hold 2.400.000, presentment 2.250.000 VND | Đối chiếu hợp lệ; ghi nợ số tiền cuối cùng và giải phóng phần thừa. |
| Presentment bằng hold | Cả hai 2.400.000 VND | Tiêu thụ toàn bộ hold và ghi nợ đúng số tiền. |
| Presentment cao hơn hold trong ngưỡng được phép | Hold 2.400.000, presentment 2.500.000 VND | Kiểm tra quy tắc loại giao dịch, khoản tăng thêm và khả năng ghi nợ; không tự áp dụng ngưỡng chung cho mọi thẻ. |
| Presentment cao hơn hold ngoài điều kiện | Hold 2.400.000, presentment 2.800.000 VND | Đưa vào xử lý ngoại lệ, xác định căn cứ chênh lệch và cách xử lý số tiền vượt. |
| Presentment không có authorization khớp | Không tìm thấy mã cấp phép | Kiểm tra giao dịch ngoại tuyến, stand-in, late presentment hoặc dữ liệu sai; không tự gắn với một hold gần giống. |
| Presentment trùng | Cùng mã giao dịch được gửi hai lần | Phát hiện trùng theo mã tham chiếu và dữ liệu tuyến; không ghi nợ hai lần. |
| Presentment đến sau thời hạn | Merchant gửi muộn | Áp dụng quy tắc late presentment; kiểm tra hold đã hết hạn chưa và trách nhiệm thanh toán theo quy tắc mạng lưới. |

Không có một mức chênh lệch hoặc thời hạn chung cho tất cả loại thẻ. Ngân hàng cần lưu quy tắc áp dụng theo mạng lưới, loại giao dịch và sản phẩm. Nếu giao dịch đã được cấp phép hợp lệ nhưng presentment đến muộn, việc hold đã hết hạn không tự chứng minh ngân hàng không còn nghĩa vụ xử lý; cần kiểm tra điều khoản và quy tắc clearing.

Nếu presentment cao hơn hold, ngân hàng không được âm thầm ghi nợ vượt số tiền đã được khách hàng chấp thuận nếu chưa có căn cứ theo quy tắc thẻ và điều khoản. Phần vượt có thể cần kiểm tra số dư khả dụng, hạn mức, loại giao dịch và quy tắc xử lý ngoại lệ.

## 11. Reversal trước ghi sổ và refund sau ghi sổ

Hai loại thông điệp này có tác động khác nhau:

| Sự kiện | Thời điểm | Tác động |
|---|---|---|
| Authorization reversal | Sau khi cấp phép nhưng trước khi presentment được ghi sổ | Hủy hoặc giảm khoản giữ nếu reversal hợp lệ và khớp giao dịch gốc. |
| Partial reversal | Merchant giảm số tiền cần giữ trước presentment | Giảm hold theo số tiền được xác nhận; không phải khoản hoàn tiền đã ghi sổ. |
| Refund | Sau khi giao dịch mua đã được ghi sổ | Tạo giao dịch ghi có riêng vào tài khoản liên kết; không xóa giao dịch mua ban đầu. |
| Chargeback/dispute credit | Theo quy trình tranh chấp | Có thể tạo khoản ghi có tạm thời hoặc điều chỉnh theo quy tắc; cần theo dõi kết quả cuối cùng. |

Nếu khách sạn gửi reversal hợp lệ trước presentment, ngân hàng giải phóng hold theo số tiền reversal. Nếu presentment 2.250.000 VND đã được ghi sổ, một thông điệp refund 2.250.000 VND về sau phải được xử lý như giao dịch ghi có mới có tham chiếu đến giao dịch mua; không xóa bút toán ghi nợ gốc.

Khóa thẻ không ngăn ngân hàng nhận và xử lý reversal hoặc refund hợp lệ cho giao dịch cũ. Nếu thẻ đã được thay thế, khoản refund vẫn cần được định tuyến vào tài khoản hoặc phương tiện nhận tiền phù hợp theo quy tắc của ngân hàng.

## 12. Khóa thẻ, báo mất và phong tỏa tài khoản

Các thao tác sau cần được phân biệt:

| Thao tác | Phạm vi | Tác động đến presentment đã được cấp phép |
|---|---|---|
| Khóa tạm thời thẻ | Ngăn các giao dịch mới theo cấu hình khóa. | Không tự hủy authorization cũ; tiếp tục xử lý presentment hợp lệ. |
| Báo mất/đánh cắp và hotlist | Chặn thẻ theo trạng thái rủi ro cao hơn. | Giao dịch trước thời điểm hotlist vẫn phải được tra cứu và đối chiếu; giao dịch sau đó được xử lý theo quy tắc mạng lưới. |
| Đóng thẻ | Chấm dứt sử dụng thẻ. | Không xóa nghĩa vụ của giao dịch đã phát sinh; vẫn xử lý presentment, refund và tranh chấp theo quy tắc. |
| Phong tỏa tài khoản liên kết | Hạn chế ghi nợ/ghi có trên tài khoản theo căn cứ. | Cần đánh giá riêng quyền ghi nợ presentment, phạm vi quyết định và nghĩa vụ thanh toán; không đồng nhất với khóa thẻ. |
| Thay thẻ mới | Cấp phương tiện mới, số thẻ hoặc thông tin xác thực mới. | Giao dịch cũ tiếp tục gắn với thẻ/mã tham chiếu gốc; không tạo giao dịch mới. |

Trong tình huống chính, chỉ thẻ bị khóa tạm thời. Tài khoản thanh toán vẫn hoạt động, nên presentment hợp lệ được ghi nợ theo quy tắc. Nếu tài khoản cũng bị phong tỏa, ngân hàng cần xác định quyết định có áp dụng với nghĩa vụ thẻ đã được cấp phép trước đó hay không và chuyển xử lý cho đơn vị có thẩm quyền; không tự suy ra từ trạng thái khóa thẻ.

## 13. Ngoại lệ khi giao dịch đến sau khi khóa thẻ

| Tình huống | Xử lý nghiệp vụ |
|---|---|
| Presentment khớp authorization trước khi khóa | Xử lý theo quy tắc clearing; tiêu thụ hold và ghi nợ đúng số tiền cuối cùng. |
| Presentment đến sau khi hold hết hạn | Tra cứu authorization, thời hạn, loại merchant và quy tắc late presentment; không mặc định bỏ qua hoặc ghi nợ tự động. |
| Presentment không có mã authorization | Kiểm tra giao dịch ngoại tuyến/stand-in, tham chiếu tuyến và dữ liệu merchant; chuyển ngoại lệ nếu chưa xác định. |
| Presentment cao hơn hold | Xác minh chênh lệch và quy tắc cho phép; kiểm tra số dư/hạn mức và xử lý phần vượt. |
| Presentment thấp hơn hold | Ghi nợ số tiền cuối cùng hợp lệ và giải phóng phần hold thừa. |
| Merchant gửi presentment trùng | Không ghi nợ lần hai; phản hồi hoặc xử lý bản ghi trùng theo quy tắc tuyến. |
| Merchant gửi reversal sau khi thẻ bị khóa | Nếu tham chiếu hợp lệ, giải phóng hold; khóa thẻ không làm reversal mất hiệu lực. |
| Refund đến sau khi thẻ đóng/thay thế | Đối chiếu giao dịch gốc và định tuyến khoản ghi có theo quy tắc; không từ chối chỉ vì thẻ cũ không còn active. |
| Chủ thẻ khiếu nại không thực hiện giao dịch | Mở hồ sơ tranh chấp, bảo toàn chứng cứ authorization/presentment và xử lý theo quy tắc; không tự đảo bút toán chỉ vì thẻ đã khóa. |
| Khách hàng khóa thẻ sau khi thấy giao dịch lạ | Kiểm tra giao dịch nào được cấp phép trước/sau thời điểm khóa; phân loại riêng giao dịch hợp lệ và nghi ngờ gian lận. |
| Tài khoản nguồn không đủ tiền tại thời điểm presentment | Áp dụng điều khoản tài khoản và quy tắc thẻ; xác định có thấu chi, khoản phải thu hoặc xử lý ngoại lệ hay không. |

## 14. Phân biệt presentment gửi lại với hai giao dịch hợp lệ

Merchant/acquirer có thể gửi lại dữ liệu do timeout hoặc lỗi truyền nhận. Nếu cùng một giao dịch gốc, ngân hàng phải nhận diện bằng các trường như mã tham chiếu, mã cấp phép, merchant, ngày giao dịch, số tiền, terminal và các định danh tuyến được cung cấp. Retry của cùng presentment không được tạo thêm bút toán ghi nợ.

Hai giao dịch hợp lệ có thể phát sinh tại cùng merchant, cùng thẻ và số tiền giống nhau, ví dụ khách hàng thanh toán hai hóa đơn riêng. Mỗi giao dịch phải có mã cấp phép hoặc định danh giao dịch riêng và bằng chứng giao dịch riêng.

| Tiêu chí | Presentment gửi lại cùng giao dịch | Hai giao dịch độc lập |
|---|---|---|
| Authorization/RRN | Cùng tham chiếu gốc | Mỗi giao dịch có tham chiếu riêng |
| Chứng từ merchant | Cùng một hóa đơn/giao dịch mua | Hai hóa đơn hoặc hai lần mua riêng |
| Hold | Một hold gắn với giao dịch gốc | Có thể có hai hold riêng |
| Ghi nợ | Tối đa một lần cho giao dịch gốc | Có thể ghi nợ hai lần nếu cả hai hợp lệ |
| Đối soát | Ghép với cùng authorization và loại bản trùng | Đối chiếu riêng từng authorization/presentment |

Không dùng riêng số tiền và merchant để kết luận trùng. Nếu hai presentment giống nhau nhưng mã tham chiếu khác hoặc dữ liệu chưa đủ, chuyển kiểm tra ngoại lệ trước khi ghi sổ; không tự loại một giao dịch hợp lệ hoặc ghi nợ hai lần.

## 15. Tải cao, độ trễ và tính đúng của số dư

Trong các đợt cao điểm, ngân hàng có thể nhận nhiều authorization, lock request, reversal và presentment cùng lúc. Cần theo dõi độ trễ p95/p99 riêng cho cấp phép, cập nhật trạng thái thẻ, tạo hold, nhận clearing, đối chiếu authorization, ghi sổ và quyết toán.

Các yêu cầu nghiệp vụ cần bảo đảm:

- Thời điểm khóa thẻ và thời điểm authorization được lưu đủ chính xác để phân loại giao dịch trước/sau khi khóa.
- Presentment khớp giao dịch đã cấp phép được xử lý theo trạng thái gốc, không bị từ chối chỉ vì thẻ hiện đang khóa.
- Authorization mới sau khi khóa phải chịu đúng quy tắc khóa và phạm vi chặn.
- Mỗi authorization chỉ tạo một hold; mỗi presentment hợp lệ chỉ tạo một lần ghi nợ.
- Khi presentment được ghi sổ, hold phải được tiêu thụ/đóng; không trừ hold và bút toán cùng lúc khỏi số dư khả dụng.
- Chênh lệch giữa authorization và presentment phải được tính và xử lý theo quy tắc loại giao dịch.
- Reversal giải phóng hold; refund sau ghi sổ là giao dịch ghi có riêng.
- Timeout khi chưa rõ presentment đã ghi sổ hay chưa phải được tra cứu theo mã gốc; không ghi nợ lại để thử.
- Trạng thái thẻ, trạng thái authorization, trạng thái clearing/settlement và trạng thái bút toán khách hàng được lưu riêng.
- Số dư sổ cái, số dư khả dụng, hold, tài khoản clearing và báo cáo quyết toán phải khớp theo từng giao dịch.

### Đối soát khi kết quả presentment chưa rõ

Nếu ngân hàng timeout sau khi nhận presentment, cần tra cứu:

1. Mã thẻ nội bộ và mã giao dịch gốc.
2. Mã authorization, RRN và dữ liệu merchant.
3. Bản ghi presentment, số tiền, đồng tiền và mã phiên clearing.
4. Hold đang mở, đã tiêu thụ hay đã hết hạn.
5. Bút toán ghi nợ tài khoản khách hàng.
6. Trạng thái clearing/settlement và tài khoản phải trả/quyết toán.
7. Có reversal, refund hoặc presentment trùng nào đã được xử lý không.

Nếu bút toán đã ghi sổ, trả lại trạng thái gốc và không ghi nợ lần nữa. Nếu presentment chưa được tiếp nhận, xử lý lại theo cùng định danh tuyến và quy tắc retry. Nếu đã nhận nhưng chưa rõ trạng thái settlement, giữ giao dịch ở trạng thái chờ đối soát; không giải phóng hoặc tạo hold mới chỉ vì timeout.

## 16. Đối soát cuối ngày

Ngân hàng phát hành cần đối chiếu các lớp dữ liệu:

- Danh sách thẻ active/locked/blocked và mốc hiệu lực thay đổi trạng thái.
- Authorization đã chấp thuận trước và sau thời điểm khóa.
- Hold được tạo, điều chỉnh, reversal, tiêu thụ và hết hạn.
- Presentment nhận được, presentment đã khớp, bị từ chối, trùng hoặc chờ kiểm tra.
- Tổng tiền ghi nợ khách hàng theo từng giao dịch.
- Tổng nghĩa vụ clearing và số tiền quyết toán theo phiên.
- Refund, chargeback hoặc khoản điều chỉnh liên quan đến giao dịch cũ.
- Các giao dịch timeout, late presentment và chênh lệch authorization/presentment.

Đối với ca này:

| Chỉ tiêu | Giá trị |
|---|---:|
| Authorization ban đầu | 2.400.000 VND |
| Hold tạo ra | 2.400.000 VND |
| Presentment hợp lệ | 2.250.000 VND |
| Ghi nợ tài khoản khách hàng | 2.250.000 VND |
| Hold được giải phóng | 150.000 VND |
| Hold còn mở sau xử lý | 0 VND |
| Số dư sổ cái sau giao dịch | 15.750.000 VND |
| Số dư khả dụng sau giao dịch | 15.750.000 VND |

Mọi chênh lệch phải có mã giao dịch, nguyên nhân, đơn vị xử lý và trạng thái. Không xóa hold hoặc sửa số dư trực tiếp để làm khớp báo cáo mà không có sự kiện reversal, posting hoặc điều chỉnh có căn cứ.

## 17. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Authorization 2.400.000 VND được chấp thuận khi thẻ active | Tạo một hold 2.400.000 VND; sổ cái giữ nguyên 18.000.000 VND; khả dụng còn 15.600.000 VND. |
| Chủ thẻ khóa thẻ sau authorization | Thẻ chuyển sang locked; hold giao dịch cũ vẫn được theo dõi; không ghi nợ hoặc giải phóng hold chỉ vì khóa thẻ. |
| Presentment 2.250.000 VND khớp authorization đến sau khi thẻ khóa | Đối chiếu và xử lý theo quy tắc; không từ chối chỉ do thẻ đang khóa. |
| Presentment được ghi sổ | Ghi nợ 2.250.000 VND; đóng hold 2.400.000 VND; giải phóng 150.000 VND. |
| Số dư sau ghi sổ | Số dư sổ cái và khả dụng đều là 15.750.000 VND trong giả định không có giao dịch khác. |
| Authorization mới đến sau thời điểm khóa | Xử lý theo phạm vi khóa; từ chối hoặc áp dụng kiểm soát tương ứng. |
| Reversal hợp lệ đến sau khi khóa | Giải phóng hold theo số tiền reversal; không tạo khoản refund như thể đã ghi nợ. |
| Refund đến sau khi giao dịch đã ghi sổ và thẻ bị khóa | Ghi có theo giao dịch refund riêng, tham chiếu giao dịch mua gốc. |
| Presentment cao hơn hold | Kiểm tra loại giao dịch, quy tắc mạng lưới, số dư và căn cứ phần vượt; không tự áp dụng một ngưỡng chung. |
| Presentment trùng sau timeout | Tra cứu cùng mã gốc; không ghi nợ lần hai. |
| Hai giao dịch độc lập cùng merchant và số tiền | Đối chiếu hai authorization/chứng từ riêng; ghi nợ riêng nếu cả hai hợp lệ. |
| Tài khoản liên kết bị phong tỏa riêng với khóa thẻ | Đánh giá theo quyết định phong tỏa và nghĩa vụ giao dịch cũ; không đồng nhất hai trạng thái. |
| Đối soát cuối ngày | Authorization, hold, presentment, posting, clearing, settlement và số dư khớp hoặc có sai lệch được phân công xử lý. |

Tình huống khóa thẻ nhưng giao dịch trước đó đến quyết toán được xử lý đúng khi ngân hàng giữ riêng trạng thái thẻ và trạng thái giao dịch; không hủy một authorization hợp lệ chỉ vì thẻ bị khóa sau đó; đối chiếu presentment với mã gốc; ghi nợ số tiền cuối cùng đúng một lần; giải phóng phần hold thừa; và đối soát được số dư khách hàng với clearing/settlement. Khóa thẻ ngăn giao dịch mới theo phạm vi chính sách, còn các nghĩa vụ của giao dịch đã phát sinh phải được xử lý theo trạng thái và quy tắc thanh toán tương ứng.
