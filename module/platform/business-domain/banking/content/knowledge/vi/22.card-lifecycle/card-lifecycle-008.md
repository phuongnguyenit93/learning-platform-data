# Đóng thẻ khi còn giao dịch chờ quyết toán

Đóng thẻ khi vẫn còn giao dịch chờ quyết toán là tình huống ngân hàng phải ngừng quyền sử dụng thẻ cho các giao dịch mới nhưng vẫn tiếp tục xử lý những nghĩa vụ đã phát sinh trước thời điểm đóng. Một giao dịch có thể đã được cấp phép tại thời điểm thanh toán nhưng chưa được đơn vị chấp nhận thẻ gửi dữ liệu bù trừ; cũng có thể đã được gửi đến ngân hàng nhưng chưa hoàn tất quyết toán hoặc chưa được ghi sổ vào tài khoản thẻ.

Đóng thẻ không làm mất giao dịch đã phát sinh hợp lệ, không tự động xóa khoản giữ tiền và không xóa dư nợ thẻ tín dụng. Ngược lại, một thẻ đã đóng cũng không được tiếp tục chấp nhận giao dịch mua sắm mới chỉ vì tài khoản liên kết còn tiền hoặc tài khoản thẻ tín dụng còn hạn mức. Ngân hàng phải phân biệt thời điểm đóng quyền sử dụng thẻ với thời điểm hoàn tất xử lý các giao dịch cũ.

Khi tiếp nhận yêu cầu đóng thẻ, cần xác định chính xác đối tượng khách hàng muốn đóng: thẻ vật lý, thông tin thẻ/token dùng trên ví điện tử, quyền giao dịch của thẻ, hay cả tài khoản thẻ tín dụng. Với thẻ ghi nợ, đóng thẻ thường không đồng nghĩa đóng tài khoản tiền gửi liên kết. Với thẻ tín dụng, khóa hoặc đóng thẻ không xóa dư nợ, lãi, phí và nghĩa vụ thanh toán đã phát sinh. Những khác biệt này quyết định số dư nào thay đổi, khoản nào còn chờ, quyền nào bị chặn và khi nào có thể tất toán hồ sơ.

## 1. Phân biệt thẻ, tài khoản liên kết và trạng thái đóng

Trong nghiệp vụ ngân hàng, từ “đóng thẻ” có thể được dùng cho nhiều hành động khác nhau. Nhân viên cần xác nhận đúng yêu cầu và phạm vi xử lý.

| Đối tượng/hành động | Ý nghĩa | Ảnh hưởng chính |
|---|---|---|
| Khóa thẻ tạm thời | Tạm ngừng quyền sử dụng thẻ trong một khoảng thời gian hoặc đến khi mở lại | Ngăn giao dịch mới theo phạm vi khóa; tài khoản liên kết vẫn hoạt động |
| Chặn thẻ do mất/cắp/nghi ngờ gian lận | Ngăn sử dụng thẻ và giảm rủi ro phát sinh giao dịch mới | Có thể cần chặn cả token/thẻ phụ; giao dịch cũ vẫn phải xử lý |
| Đóng thẻ vĩnh viễn | Chấm dứt quyền sử dụng số thẻ đó | Không mở lại số thẻ đã đóng; các khoản phát sinh trước đó vẫn được quyết toán/tra soát |
| Thay thế thẻ | Hủy thông tin thẻ cũ và phát hành thẻ mới | Cần xác định token, giao dịch định kỳ và khoản chờ có chuyển sang thẻ mới hay không |
| Đóng tài khoản tiền gửi liên kết | Chấm dứt tài khoản thanh toán/tiền gửi | Là quy trình riêng, phải xử lý số dư và nghĩa vụ của tài khoản |
| Đóng tài khoản thẻ tín dụng | Chấm dứt quan hệ sử dụng hạn mức tín dụng theo hợp đồng | Phải xác định dư nợ, lãi, phí, giao dịch chờ, tranh chấp và nghĩa vụ còn lại |

### Thẻ ghi nợ

Thẻ ghi nợ là phương tiện truy cập vào tài khoản tiền gửi hoặc tài khoản thanh toán. Khi đóng thẻ, ngân hàng ngừng cho phép dùng số thẻ đó để rút tiền, thanh toán hoặc giao dịch theo các kênh được cấu hình. Tài khoản tiền gửi vẫn có thể nhận lương, nhận chuyển khoản, thanh toán bằng kênh khác hoặc tiếp tục hoạt động nếu khách hàng không yêu cầu đóng tài khoản.

Nếu có giao dịch thẻ đã được cấp phép nhưng chưa quyết toán, khoản giữ có thể vẫn làm giảm số dư khả dụng. Khi giao dịch được bù trừ và ghi Nợ, số dư sổ cái giảm theo số tiền thực tế được chấp nhận. Việc đóng thẻ không được tự động giải phóng khoản giữ khi chưa xác định trạng thái giao dịch.

### Thẻ tín dụng

Thẻ tín dụng cho phép khách hàng sử dụng hạn mức do ngân hàng cấp. Đóng thẻ ngăn phát sinh giao dịch mới theo điều khoản, nhưng dư nợ đã phát sinh vẫn phải được thanh toán. Giao dịch đã được cấp phép trước thời điểm đóng có thể được đơn vị chấp nhận thẻ gửi bù trừ sau đó. Ngân hàng phải tiếp tục ghi nhận khoản phải thu, lãi và phí theo hợp đồng cho đến khi nghĩa vụ được tất toán.

Nếu khách hàng yêu cầu đóng cả tài khoản thẻ tín dụng, ngân hàng cần tính dư nợ hiện tại và dự kiến, bao gồm giao dịch chờ, lãi/phí phát sinh, giao dịch trả góp, giao dịch ngoại tệ chưa chốt và khoản tranh chấp. Không xác nhận tài khoản đã tất toán chỉ dựa trên số dư sao kê hiện tại bằng 0 khi vẫn còn giao dịch có thể được gửi bù trừ hợp lệ.

## 2. Các mốc của giao dịch thẻ

Để quyết định khoản nào còn phải xử lý sau khi đóng thẻ, cần phân biệt các mốc của giao dịch thẻ.

| Mốc | Ý nghĩa | Tác động nghiệp vụ thường gặp |
|---|---|---|
| Khởi tạo tại đơn vị chấp nhận thẻ | Khách hàng bắt đầu thanh toán/rút tiền | Chưa chắc ngân hàng phát hành đã nhận yêu cầu |
| Cấp phép (authorization) | Ngân hàng phát hành chấp thuận hoặc từ chối giao dịch dựa trên dữ liệu tại thời điểm đó | Có thể tạo khoản giữ tiền hoặc giữ hạn mức |
| Giữ tiền/giữ hạn mức | Dành trước một phần số dư khả dụng hoặc hạn mức tín dụng | Số dư sổ cái thường chưa thay đổi |
| Đơn vị chấp nhận hoàn tất giao dịch | Hàng hóa/dịch vụ được cung cấp hoặc giao dịch được hoàn tất theo quy trình của đơn vị chấp nhận | Có thể khác thời điểm cấp phép |
| Gửi dữ liệu bù trừ (presentment/clearing) | Đơn vị chấp nhận hoặc ngân hàng thanh toán gửi chi tiết giao dịch để yêu cầu thanh toán | Xác định số tiền cuối cùng, phí và dữ liệu đối chiếu |
| Quyết toán (settlement) | Nghĩa vụ tiền giữa các tổ chức được quyết toán theo cơ chế mạng lưới | Tiền được chuyển/ghi nhận giữa các bên theo quy tắc |
| Ghi sổ tài khoản thẻ | Ngân hàng ghi nhận khoản Nợ/Có vào tài khoản khách hàng | Số dư sổ cái hoặc dư nợ thẻ thay đổi |
| Hoàn tất/đối soát | Các bên xác nhận kết quả và xử lý sai lệch | Đóng trạng thái giao dịch hoặc mở tra soát nếu có |

Một số mạng lưới có thể gộp hoặc sắp xếp các mốc khác nhau. Vì vậy, nhân viên phải dựa trên trạng thái và mã tham chiếu của kênh cụ thể. Không coi “đã cấp phép” là “đã quyết toán”, cũng không coi “đã đóng thẻ” là “mọi giao dịch đã kết thúc”.

### Authorization không phải bút toán ghi Nợ

Khi ngân hàng phát hành cấp phép giao dịch, hệ thống có thể tạo khoản giữ để ngăn khách hàng sử dụng cùng số tiền cho mục đích khác. Khoản giữ làm giảm số dư khả dụng hoặc hạn mức còn dùng nhưng thường chưa làm thay đổi số dư sổ cái. Khi nhận dữ liệu bù trừ, ngân hàng ghi nhận giao dịch theo số tiền được quyết toán và tất toán khoản giữ tương ứng.

Nếu ngân hàng giải phóng khoản giữ khi đóng thẻ nhưng sau đó nhận một presentment hợp lệ, tài khoản có thể bị ghi Nợ mà khách hàng không còn dự trù khoản tiền đó. Do vậy, việc giải phóng phải theo trạng thái giao dịch, thời hạn giữ và quy tắc mạng lưới, không chỉ theo trạng thái thẻ.

### Giao dịch chờ quyết toán

Trong bài này, giao dịch chờ quyết toán bao gồm các giao dịch đã được cấp phép hoặc đã phát sinh tại đơn vị chấp nhận nhưng chưa có kết quả cuối được ghi sổ/đối soát. Cần ghi rõ từng giao dịch đang ở bước nào:

- Đã cấp phép, đang giữ tiền, chưa nhận dữ liệu bù trừ.
- Đã nhận presentment, đang kiểm tra hoặc chờ quyết toán.
- Đã quyết toán nhưng chưa ghi sổ tài khoản khách hàng.
- Giao dịch offline hoặc không cần cấp phép trực tuyến, có thể đến muộn.
- Giao dịch có số tiền cuối khác số tiền cấp phép.
- Giao dịch đang chờ reversal, refund hoặc xử lý tranh chấp.

## 3. Phân loại giao dịch tồn tại tại thời điểm đóng thẻ

Trước khi đóng thẻ, ngân hàng cần lập danh sách giao dịch còn mở. Không phải mọi giao dịch đều có cùng cách xử lý.

| Loại giao dịch | Ví dụ | Hướng xử lý |
|---|---|---|
| Đã cấp phép, chưa presentment | Mua hàng trực tuyến, đặt phòng, thuê xe | Giữ liên kết authorization; theo dõi presentment, reversal hoặc hết hạn |
| Đã presentment, chưa quyết toán | Đơn vị chấp nhận đã gửi dữ liệu | Kiểm tra số tiền, mã tham chiếu và tiếp tục clearing/settlement |
| Đã quyết toán, chưa ghi sổ | Kết quả quyết toán đã có nhưng posting chưa hoàn tất | Ghi sổ đúng ngày/giá trị và đối chiếu tài khoản trung gian |
| Giao dịch offline/stand-in | Thiết bị chấp nhận giao dịch khi không kết nối trực tiếp ngân hàng phát hành | Kiểm tra dữ liệu đến muộn và quy tắc chấp nhận của mạng lưới |
| Giao dịch có số tiền thay đổi | Nhà hàng cộng tiền tip, trạm xăng/khách sạn điều chỉnh số cuối | Đối chiếu số tiền cuối với quy tắc và mức cho phép |
| Giao dịch định kỳ/token | Phí thuê bao hoặc thanh toán tự động | Ngừng quyền thanh toán tương lai theo yêu cầu; xử lý khoản đã phát sinh |
| Hoàn tiền/reversal đang chờ | Đơn vị chấp nhận hủy giao dịch hoặc gửi hoàn | Đối chiếu giao dịch gốc và ghi Có đúng một lần |
| Tranh chấp/chargeback | Khách hàng khiếu nại giao dịch | Tiếp tục quy trình tranh chấp dù thẻ đã đóng |

### Giao dịch được cấp phép nhưng chưa hoàn tất tại đơn vị chấp nhận

Ví dụ khách hàng đặt phòng khách sạn, ngân hàng cấp phép 5.000.000 đồng để bảo đảm đặt phòng. Khách hàng đóng thẻ trước ngày trả phòng. Khách sạn có thể gửi khoản thanh toán cuối hoặc khoản phí hủy theo điều kiện đã chấp thuận. Ngân hàng cần kiểm tra giao dịch cuối có liên quan authorization ban đầu và có tuân thủ quy tắc mạng lưới/hợp đồng hay không.

Đóng thẻ không tự động hủy hợp đồng đặt phòng hoặc nghĩa vụ của khách hàng với đơn vị chấp nhận. Ngân hàng phải xử lý giao dịch đến theo quy tắc thanh toán, đồng thời bảo đảm khách hàng có kênh khiếu nại nếu số tiền hoặc căn cứ thu không đúng.

### Giao dịch đã presentment

Nếu dữ liệu bù trừ đã đến trước khi đóng thẻ nhưng đang chờ kiểm tra hoặc quyết toán, ngân hàng tiếp tục xử lý giao dịch đó. Không loại khỏi batch chỉ vì thẻ chuyển trạng thái đóng. Nếu dữ liệu sai hoặc trùng, xử lý theo quy tắc clearing và đối soát, không sửa bằng cách xóa lịch sử.

### Giao dịch offline hoặc đến muộn

Một số giao dịch có thể được chấp nhận tại thiết bị đầu cuối khi không có kết nối trực tuyến hoặc theo cơ chế cho phép của mạng lưới. Dữ liệu có thể đến ngân hàng phát hành sau khi thẻ đã bị khóa/đóng. Ngân hàng cần kiểm tra thời điểm giao dịch, mã tham chiếu, điều kiện chấp nhận offline và quy tắc trách nhiệm của các bên.

Không mặc định từ chối mọi giao dịch đến sau ngày đóng thẻ. Cũng không tự động chấp nhận mọi giao dịch đến muộn. Phải đánh giá căn cứ cấp phép (nếu có), loại giao dịch, thời hạn presentment, bằng chứng và quy tắc mạng lưới.

## 4. Tiếp nhận yêu cầu và xác định phạm vi đóng

### Xác thực người yêu cầu

Ngân hàng xác thực chủ thẻ hoặc người đại diện có thẩm quyền theo hồ sơ. Với thẻ doanh nghiệp, phải kiểm tra người yêu cầu có quyền quản lý thẻ cá nhân, thẻ nhân viên hoặc tài khoản thanh toán của tổ chức. Với thẻ phụ, xác định ai có quyền yêu cầu đóng và thông báo cho chủ tài khoản chính theo quy định.

### Làm rõ lý do đóng

Các lý do thường gặp:

- Khách hàng chủ động không còn nhu cầu sử dụng.
- Thẻ mất, thất lạc hoặc nghi ngờ bị lộ thông tin.
- Phát hiện giao dịch gian lận hoặc tranh chấp.
- Thay thế thẻ do hỏng, hết hạn hoặc đổi sản phẩm.
- Ngân hàng chấm dứt thẻ theo điều khoản/hạn chế rủi ro.
- Đóng tài khoản thẻ tín dụng theo yêu cầu khách hàng.

Lý do ảnh hưởng đến cách chặn giao dịch, xử lý token, thông báo, điều tra gian lận và quyền sử dụng lại thẻ. Ví dụ, thẻ bị nghi gian lận cần chặn ngay theo quy trình, không chờ hoàn tất kiểm kê giao dịch chờ.

### Xác định phạm vi

Nhân viên cần hỏi rõ khách hàng muốn:

- Khóa tạm thời hay đóng vĩnh viễn thẻ.
- Đóng một thẻ hay toàn bộ thẻ phụ liên quan.
- Gỡ thẻ khỏi ví điện tử/token và dịch vụ thanh toán tự động.
- Giữ hay đóng tài khoản tiền gửi liên kết.
- Đóng thẻ tín dụng hay đóng cả tài khoản/hạn mức tín dụng.
- Chuyển sang thẻ thay thế hoặc sản phẩm khác.

Không đánh dấu tài khoản tiền gửi đã đóng khi khách hàng chỉ yêu cầu đóng thẻ ghi nợ. Không xác nhận tài khoản thẻ tín dụng đã tất toán nếu còn dư nợ hoặc giao dịch chưa ghi sổ.

## 5. Quy trình đóng thẻ khi còn giao dịch chờ

Một quy trình nghiệp vụ điển hình:

1. Xác thực khách hàng/người đại diện và ghi nhận yêu cầu.
2. Xác định loại thẻ, tài khoản liên kết, thẻ phụ, token và dịch vụ liên quan.
3. Tra cứu trạng thái thẻ và lập danh sách authorization, hold, presentment, settlement, refund, giao dịch offline và tranh chấp chưa kết thúc.
4. Xác định lý do đóng và mức độ khẩn cấp; nếu mất/cắp/gian lận, chặn quyền giao dịch mới ngay theo quy trình.
5. Xác định chính sách với giao dịch đã được cấp phép: giữ tiền, chờ presentment, reversal hoặc hết hạn.
6. Chốt phạm vi đóng: thẻ, token, thẻ phụ, giao dịch định kỳ và tài khoản liên quan.
7. Ghi nhận thời điểm đóng có hiệu lực và mã yêu cầu.
8. Thông báo cho khách hàng về giao dịch chờ, khoản giữ, dư nợ, phí/lãi có thể phát sinh và cách tra cứu.
9. Tiếp tục nhận và xử lý presentment/reversal/refund hợp lệ liên quan giao dịch trước thời điểm đóng.
10. Đối soát từng giao dịch, giải phóng khoản giữ khi đủ điều kiện và cập nhật số dư.
11. Chỉ đóng hồ sơ/tất toán quan hệ khi mọi điều kiện còn lại đã được xử lý theo chính sách.

### Chặn giao dịch mới và xử lý giao dịch cũ là hai luồng riêng

Khi thẻ bị đóng, ngân hàng cần ngăn yêu cầu cấp phép mới trong phạm vi đóng. Đồng thời, vẫn phải nhận diện và xử lý thông điệp liên quan giao dịch cũ, bao gồm presentment đến muộn, reversal, refund và chargeback. Nếu dùng một cờ đóng chung để từ chối mọi thông điệp, ngân hàng có thể bỏ sót nghĩa vụ hợp lệ hoặc không ghi nhận khoản hoàn tiền.

### Thời điểm hiệu lực

Lưu riêng:

- Thời điểm khách hàng gửi yêu cầu.
- Thời điểm ngân hàng xác thực và tiếp nhận.
- Thời điểm thẻ bị chặn cấp phép mới.
- Thời điểm trạng thái đóng có hiệu lực.
- Thời điểm token/thẻ phụ bị vô hiệu hóa.
- Thời điểm từng khoản giữ được giải phóng.
- Thời điểm giao dịch chờ được ghi sổ/quyết toán.

Thời điểm đóng thẻ không nhất thiết trùng thời điểm tất toán tài khoản thẻ. Chứng từ phải cho biết thẻ đã ngừng sử dụng từ lúc nào và các giao dịch trước đó còn được xử lý ra sao.

## 6. Xử lý authorization và khoản giữ sau khi đóng thẻ

### Thẻ ghi nợ

Khi giao dịch được cấp phép, ngân hàng có thể giữ số tiền trên tài khoản tiền gửi để bảo đảm thanh toán. Ví dụ tài khoản có số dư sổ cái 12.000.000 đồng, khách hàng thanh toán 3.000.000 đồng và được cấp phép. Nếu ngân hàng giữ toàn bộ số tiền:

| Chỉ tiêu | Trước cấp phép | Sau cấp phép/giữ tiền |
|---|---:|---:|
| Số dư sổ cái | 12.000.000 | 12.000.000 |
| Khoản giữ thẻ | 0 | 3.000.000 |
| Số dư khả dụng (không có khoản khác) | 12.000.000 | 9.000.000 |

Khi đóng thẻ, số dư sổ cái vẫn là 12.000.000 đồng và khoản giữ 3.000.000 đồng tiếp tục được theo dõi nếu authorization còn hiệu lực. Không giải phóng khoản giữ chỉ vì thẻ đã đóng.

Khi nhận presentment hợp lệ 3.000.000 đồng, ngân hàng ghi Nợ tài khoản và tất toán khoản giữ:

| Chỉ tiêu | Trước ghi sổ | Sau ghi sổ |
|---|---:|---:|
| Số dư sổ cái | 12.000.000 | 9.000.000 |
| Khoản giữ liên quan | 3.000.000 | 0 |
| Số dư khả dụng (không có khoản khác) | 9.000.000 | 9.000.000 |

Số dư khả dụng không giảm thêm lần thứ hai vì khoản giữ đã được chuyển thành giao dịch ghi Nợ.

### Thẻ tín dụng

Authorization thường làm giảm hạn mức khả dụng, chưa nhất thiết làm tăng dư nợ đã ghi sổ. Ví dụ hạn mức thẻ 50.000.000 đồng, dư nợ đã ghi sổ 18.000.000 đồng, giao dịch được cấp phép 4.000.000 đồng:

| Chỉ tiêu | Trước cấp phép | Sau cấp phép |
|---|---:|---:|
| Hạn mức | 50.000.000 | 50.000.000 |
| Dư nợ đã ghi sổ | 18.000.000 | 18.000.000 |
| Khoản giữ authorization | 0 | 4.000.000 |
| Hạn mức khả dụng (minh họa) | 32.000.000 | 28.000.000 |

Khi đóng thẻ, ngân hàng chặn quyền sử dụng mới. Hạn mức khả dụng có thể được đặt về 0 hoặc bị khóa theo chính sách sản phẩm; khoản authorization 4.000.000 đồng vẫn cần được theo dõi cho đến khi có presentment, reversal hoặc hết hạn theo quy tắc. Nếu presentment 4.000.000 đồng đến sau khi thẻ đóng, khoản đó vẫn có thể làm dư nợ đã ghi sổ tăng từ 18.000.000 lên 22.000.000 đồng nếu giao dịch hợp lệ.

Không được coi hạn mức khả dụng bằng 0 sau đóng thẻ là khoản dư nợ đã tất toán. Hạn mức là quyền vay; dư nợ là nghĩa vụ phải trả. Đóng quyền vay không làm mất nghĩa vụ.

### Reversal và hết hạn authorization

Nếu đơn vị chấp nhận gửi reversal hợp lệ, ngân hàng giải phóng khoản giữ tương ứng sau khi đối chiếu đúng mã authorization và số tiền. Nếu không có reversal, khoản giữ chỉ được giải phóng theo thời hạn và quy tắc của mạng lưới/sản phẩm. Không tự giải phóng mọi khoản giữ vào thời điểm đóng thẻ.

Nếu reversal chỉ giải phóng một phần, phần còn lại tiếp tục được theo dõi. Nếu presentment đã đến trước reversal, cần xử lý thứ tự và mối liên hệ theo quy tắc của kênh, tránh vừa ghi Nợ vừa giải phóng giữ như hai nghĩa vụ riêng.

## 7. Presentment đến sau thời điểm đóng thẻ

Presentment đến muộn là một trong những nguyên nhân khiến hồ sơ đóng thẻ chưa thể tất toán ngay. Ngân hàng phải xác định giao dịch có phát sinh trước thời điểm đóng, có được cấp phép hay được chấp nhận theo cơ chế offline/stand-in và có đáp ứng quy tắc mạng lưới không.

### Kiểm tra dữ liệu presentment

- Mã thẻ hoặc token được dùng tại thời điểm giao dịch.
- Mã authorization và mã tham chiếu giao dịch gốc nếu có.
- Đơn vị chấp nhận, ngân hàng thanh toán và loại giao dịch.
- Thời điểm giao dịch, thời điểm cấp phép và thời điểm presentment.
- Số tiền cấp phép, số tiền presentment và loại tiền.
- Mã tiền tệ, tỷ giá, phí và số tiền quyết toán.
- Trạng thái thẻ tại thời điểm giao dịch.
- Dấu hiệu giao dịch offline, giao dịch định kỳ hoặc giao dịch không cần authorization.
- Bằng chứng reversal, hủy giao dịch hoặc giao dịch đã ghi sổ trước đó.

### Giao dịch có authorization trước khi đóng

Nếu authorization được cấp trước thời điểm đóng và presentment đến sau, ngân hàng kiểm tra tính hợp lệ, thời hạn, số tiền và quy tắc của mạng lưới. Nếu đạt, ghi nhận giao dịch theo quy trình dù thẻ hiện đã đóng. Nếu sai số tiền hoặc vượt điều kiện cho phép, xử lý ngoại lệ/tra soát theo quy tắc; không tự động từ chối chỉ vì trạng thái thẻ hiện tại là đóng.

### Giao dịch không có authorization trực tuyến

Một số giao dịch có thể được chấp nhận theo chế độ offline, stand-in hoặc loại giao dịch được miễn/không yêu cầu cấp phép. Khi presentment đến sau khi đóng thẻ, ngân hàng đánh giá thời điểm, loại giao dịch, giới hạn trách nhiệm và quy tắc mạng lưới. Nếu giao dịch hợp lệ, ghi nhận nghĩa vụ tương ứng; nếu không hợp lệ, xử lý từ chối/chargeback theo cơ chế cho phép.

### Giao dịch phát sinh sau thời điểm đóng

Nếu giao dịch mới được thực hiện sau thời điểm đóng có hiệu lực, ngân hàng kiểm tra vì sao mạng lưới vẫn chấp nhận và liệu đó là giao dịch định kỳ, offline, token chưa vô hiệu hóa hoặc giao dịch gian lận. Không tự động coi giao dịch là hợp lệ chỉ vì presentment được gửi đến; cũng không tự động xóa khoản ghi Nợ. Cần phân loại trách nhiệm theo điều kiện thẻ, token, mạng lưới, thông báo chặn và quy trình tranh chấp.

### Giao dịch đến quá thời hạn presentment

Nếu presentment vượt thời hạn quy định, ngân hàng kiểm tra điều kiện xử lý và quyền từ chối/chargeback theo mạng lưới. Thời hạn không giống nhau cho mọi loại giao dịch và kênh. Không tự đặt một số ngày chung; phải tham chiếu quy tắc sản phẩm và thỏa thuận hiện hành.

## 8. Giao dịch có số tiền cuối khác số tiền cấp phép

Một số loại giao dịch có số tiền cuối chỉ xác định sau khi dịch vụ hoàn tất. Ví dụ nhà hàng cộng tiền tip, khách sạn tính thêm phí phát sinh, thuê xe tính tiền nhiên liệu hoặc thời gian sử dụng, trạm xăng cấp phép trước với một số tiền ước tính.

### Cấp phép trước và số tiền cuối

Ngân hàng cần đối chiếu:

- Số tiền authorization ban đầu.
- Các lần tăng/giảm authorization nếu có.
- Số tiền presentment cuối.
- Quy tắc cho phép chênh lệch của loại giao dịch.
- Phí, tỷ giá và số tiền quyết toán.
- Thời điểm giao dịch hoàn tất và thời hạn gửi presentment.

Nếu số tiền cuối cao hơn số tiền cấp phép, phần chênh lệch không tự động được xem là sai hoặc hợp lệ. Cần áp dụng mức dung sai và quy tắc mạng lưới cho loại giao dịch đó. Nếu vượt phạm vi được phép, chuyển tra soát hoặc xử lý theo quyền từ chối/chargeback.

### Ví dụ nhà hàng

Khách hàng thanh toán hóa đơn nhà hàng, authorization 1.000.000 đồng. Sau đó nhà hàng gửi presentment 1.150.000 đồng gồm tiền tip. Nếu quy tắc của loại giao dịch cho phép khoản tip bổ sung và dữ liệu hợp lệ, ngân hàng có thể ghi Nợ 1.150.000 đồng. Nếu chỉ giữ 1.000.000 đồng, phần chênh lệch 150.000 đồng cần được tính vào số dư khả dụng khi ghi sổ; không được bỏ qua vì thẻ đã đóng.

### Ví dụ khách sạn

Khách sạn có thể giữ trước 5.000.000 đồng khi khách nhận phòng, sau đó gửi số tiền cuối 4.600.000 đồng. Khi nhận presentment, ngân hàng ghi Nợ 4.600.000 đồng và giải phóng phần giữ dư 400.000 đồng. Nếu số tiền cuối là 5.400.000 đồng, phải kiểm tra điều kiện tăng số tiền và khoản vượt authorization.

## 9. Giao dịch định kỳ, token và thẻ phụ

Đóng thẻ vật lý không nhất thiết tự động dừng mọi giao dịch định kỳ hoặc mọi token đã được cấp cho ví điện tử/đơn vị chấp nhận. Ngân hàng cần xác định phạm vi token và dịch vụ được liên kết.

### Token trên ví điện tử

Nếu thẻ đã được thêm vào ví điện tử, cần chặn hoặc xóa token theo yêu cầu và cơ chế của nhà cung cấp. Việc đóng số thẻ không nên để token cũ tiếp tục tạo giao dịch mới ngoài ý muốn. Tuy nhiên, giao dịch đã được cấp phép trước thời điểm token bị vô hiệu hóa vẫn phải được xử lý theo trạng thái.

### Giao dịch định kỳ/card-on-file

Khách hàng có thể đã đăng ký dịch vụ định kỳ với đơn vị chấp nhận. Đóng thẻ có thể ngăn giao dịch mới tùy cơ chế token, cập nhật thông tin thẻ và quy tắc mạng lưới. Ngân hàng cần:

- Xác định dịch vụ định kỳ đã đăng ký và trạng thái giao dịch chờ.
- Thực hiện yêu cầu dừng token/cập nhật thông tin thẻ theo chính sách.
- Thông báo khách hàng rằng họ có thể cần hủy đăng ký trực tiếp với đơn vị cung cấp dịch vụ.
- Tiếp tục xử lý khoản đã phát sinh hợp lệ trước khi chặn.
- Tra soát giao dịch định kỳ phát sinh sau khi đóng nếu khách hàng khiếu nại.

Không cam kết rằng đóng thẻ sẽ tự động hủy hợp đồng thuê bao với đơn vị cung cấp dịch vụ.

### Thẻ phụ

Nếu khách hàng đóng thẻ chính, cần xác định thẻ phụ có bị đóng theo cấu trúc sản phẩm hay không. Nếu chỉ đóng một thẻ phụ, tài khoản thẻ chính và các thẻ phụ khác có thể tiếp tục hoạt động. Giao dịch chờ của từng thẻ phải được tách riêng nhưng có thể cùng ghi vào một tài khoản thẻ tín dụng. Không đóng toàn bộ tài khoản tín dụng khi khách hàng chỉ yêu cầu đóng một thẻ phụ, trừ khi điều khoản quy định.

## 10. Hoàn tiền, reversal và chargeback sau khi đóng thẻ

Đóng thẻ không làm mất quyền nhận tiền hoàn hoặc quyền khiếu nại giao dịch đã phát sinh. Ngân hàng cần giữ khả năng liên kết khoản hoàn/tranh chấp với giao dịch gốc.

### Reversal trước khi giao dịch ghi sổ

Nếu đơn vị chấp nhận hủy giao dịch trước khi presentment được ghi sổ, reversal có thể giải phóng khoản giữ. Ngân hàng cần kiểm tra mã authorization, số tiền và trạng thái hold. Nếu hold đã hết hạn hoặc đã được giải phóng, reversal không được tạo thêm một khoản Có tiền gửi ngoài căn cứ.

### Refund sau khi đã ghi sổ

Nếu giao dịch đã được ghi Nợ và sau đó đơn vị chấp nhận hoàn tiền, khoản refund thường được ghi Có vào tài khoản thẻ/tài khoản thanh toán theo quy tắc sản phẩm. Với thẻ ghi nợ đã đóng nhưng tài khoản tiền gửi còn mở, khoản hoàn có thể được ghi Có về tài khoản liên kết nếu phù hợp. Với thẻ tín dụng đã đóng, khoản hoàn được ghi giảm dư nợ hoặc xử lý theo quy tắc tài khoản; nếu tài khoản đã tất toán, ngân hàng cần có quy trình xử lý số tiền Có dư cho khách hàng.

Không từ chối refund chỉ vì thẻ đã đóng. Cũng không tự mở lại thẻ để ghi nhận refund nếu sản phẩm cho phép hạch toán vào tài khoản/ledger phù hợp.

### Chargeback/tranh chấp

Khách hàng có thể khiếu nại giao dịch sau khi thẻ đã đóng. Ngân hàng phải tiếp nhận trong thời hạn và điều kiện của mạng lưới, lưu chứng từ và theo dõi kết quả. Nếu khoản tiền được hoàn tạm thời theo chính sách, phải phân biệt ghi Có tạm thời với kết quả chargeback cuối cùng. Nếu tranh chấp không được chấp nhận, có thể cần ghi Nợ lại theo quy tắc và thông báo khách hàng.

### Bút toán refund minh họa

Giả sử giao dịch thẻ ghi nợ 1.150.000 đồng đã được ghi Nợ tài khoản A. Đơn vị chấp nhận hoàn 1.150.000 đồng sau khi thẻ đóng, tài khoản tiền gửi A vẫn hoạt động. Bút toán khái quát:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền nhận từ tổ chức thẻ/clearing | 1.150.000 | |
| Tiền gửi phải trả khách hàng A | | 1.150.000 |

Nếu là thẻ tín dụng, khoản refund thường ghi giảm khoản phải thu/dư nợ thẻ theo quy tắc sản phẩm. Tên tài khoản cụ thể tùy hệ thống kế toán; phải liên kết refund với giao dịch mua ban đầu.

## 11. Bút toán và số dư khi đóng thẻ

### Thẻ ghi nợ: giữ tiền rồi ghi Nợ

Ví dụ:

- Số dư sổ cái tài khoản A: 12.000.000 đồng.
- Authorization đã được cấp: 3.000.000 đồng.
- Thẻ được đóng sau authorization, trước presentment.
- Presentment hợp lệ đến sau đó với số tiền 3.000.000 đồng.

Trước presentment, số dư sổ cái vẫn 12.000.000 đồng, số dư khả dụng là 9.000.000 đồng nếu không có khoản khác. Khi ghi Nợ, số dư sổ cái giảm còn 9.000.000 đồng và khoản giữ được tất toán. Không ghi Nợ lần hai vì thẻ đóng hoặc vì presentment được nhận ở ngày sau.

### Thẻ ghi nợ: giao dịch offline đến muộn

Nếu giao dịch offline không tạo hold trước, tài khoản có thể đã được khách hàng sử dụng số dư cho mục đích khác. Khi presentment hợp lệ đến, ngân hàng ghi nhận theo quy tắc và xử lý tình trạng thiếu số dư theo thỏa thuận tài khoản, hạn mức thấu chi và chính sách. Không được âm thầm bỏ giao dịch hoặc ghi nợ vượt hạn mức không được phép. Nếu phát sinh số dư âm hợp lệ theo hợp đồng, phải ghi nhận nghĩa vụ và phí/lãi liên quan đúng quy tắc.

### Thẻ tín dụng: giao dịch chờ trở thành dư nợ

Khi presentment hợp lệ 4.000.000 đồng đến sau đóng thẻ, ngân hàng ghi tăng khoản phải thu khách hàng thẻ tín dụng. Bút toán khái quát:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Phải thu chủ thẻ/tài khoản thẻ tín dụng | 4.000.000 | |
| Tài khoản thanh toán với tổ chức thẻ/clearing | | 4.000.000 |

Số dư dư nợ khách hàng tăng 4.000.000 đồng. Nếu trước đó dư nợ đã ghi sổ là 18.000.000 đồng, dư nợ mới là 22.000.000 đồng, chưa tính lãi/phí khác. Hạn mức sử dụng mới vẫn bị khóa theo trạng thái đóng.

### Tất toán dư nợ thẻ tín dụng

Khi khách hàng thanh toán dư nợ, ngân hàng ghi giảm khoản phải thu. Nhưng trước khi xác nhận tài khoản đã tất toán, cần kiểm tra:

- Giao dịch authorization còn có thể presentment.
- Giao dịch offline/đến muộn theo quy tắc.
- Giao dịch trả góp, lãi và phí chưa lên sao kê.
- Giao dịch ngoại tệ chưa chốt tỷ giá.
- Refund/chargeback đang xử lý.
- Phí thường niên hoặc phí dịch vụ còn phải thu theo hợp đồng.

Nếu còn khoản có thể phát sinh hợp lệ, ngân hàng có thể cung cấp số tiền tất toán tạm tính và nêu rõ cách xử lý khoản đến sau. Không xác nhận dư nợ bằng 0 vĩnh viễn khi còn nghĩa vụ có căn cứ chưa được ghi nhận.

## 12. Tính phí, lãi và ngày giá trị

Đóng thẻ có thể xảy ra giữa chu kỳ sao kê hoặc trước khi giao dịch được ghi sổ. Ngân hàng phải xác định ngày ghi sổ, ngày giá trị, ngày giao dịch, ngày quyết toán và điều khoản tính phí/lãi.

### Ngày giao dịch và ngày ghi sổ

Ngày giao dịch là ngày khách hàng thực hiện tại đơn vị chấp nhận; ngày ghi sổ là ngày ngân hàng hạch toán vào tài khoản. Hai ngày có thể khác nhau do presentment đến muộn hoặc lịch xử lý. Chứng từ phải lưu cả hai, không sửa ngày giao dịch thành ngày presentment để che việc đến muộn.

### Lãi thẻ tín dụng

Lãi được tính theo hợp đồng, loại giao dịch, ngày ghi sổ/ngày giá trị và chính sách miễn lãi. Đóng thẻ không tự động dừng lãi trên dư nợ còn tồn. Giao dịch chờ có thể làm thay đổi dư nợ và số tiền thanh toán cuối. Ngân hàng phải giải thích cho khách hàng cách xử lý khoản phát sinh sau sao kê hoặc sau ngày đóng.

### Phí

Phí thường niên, phí giao dịch, phí chuyển đổi ngoại tệ, phí rút tiền mặt và phí trả chậm được xử lý theo điều khoản. Không thu phí giao dịch mới không có căn cứ sau khi thẻ đã đóng; nhưng phí liên quan giao dịch hợp lệ trước thời điểm đóng vẫn có thể phát sinh theo hợp đồng.

### Giao dịch ngoại tệ

Với giao dịch ngoại tệ, số tiền cuối có thể chỉ xác định khi clearing/settlement. Ngân hàng cần lưu loại tiền giao dịch, loại tiền ghi sổ, tỷ giá áp dụng, thời điểm chốt, phí chuyển đổi và số tiền quy đổi. Không dùng tỷ giá ngày đóng thẻ để thay cho tỷ giá theo quy tắc của mạng lưới nếu giao dịch được quyết toán sau đó.

## 13. Phân biệt giao dịch bị gửi lại với hai giao dịch hợp lệ

Một giao dịch thẻ có thể được gửi lại do thiết bị đầu cuối mất kết nối, đơn vị chấp nhận không nhận được phản hồi hoặc dữ liệu clearing được truyền lại. Cùng một giao dịch không được tạo hai khoản giữ hoặc hai bút toán ghi Nợ. Tuy nhiên, khách hàng có thể thực hiện hai giao dịch hợp lệ cùng số tiền tại cùng đơn vị chấp nhận trong một khoảng thời gian ngắn.

### Một giao dịch bị gửi lại

Khách hàng thanh toán 650.000 đồng tại cửa hàng. Thiết bị POS không nhận được phản hồi dù ngân hàng đã cấp phép và ghi nhận authorization. Nhân viên cửa hàng bấm gửi lại cùng giao dịch. Ngân hàng phải đối chiếu mã giao dịch/authorization, mã tham chiếu của mạng lưới, thông tin terminal và dữ liệu clearing. Nếu là cùng giao dịch được truyền lại, chỉ giữ một khoản và chỉ ghi Nợ một lần.

### Hai giao dịch hợp lệ

Khách hàng mua hai món hàng riêng, mỗi món 650.000 đồng, tại cùng cửa hàng và thanh toán hai lần độc lập. Hai giao dịch có hai lần xác nhận, hai mã tham chiếu/authorization riêng và hai chứng từ. Nếu cả hai được chấp nhận, ngân hàng ghi Nợ tổng cộng 1.300.000 đồng. Không gộp thành một giao dịch chỉ vì cùng thẻ, đơn vị chấp nhận, số tiền và thời gian gần nhau.

| Dấu hiệu | Retry cùng giao dịch | Hai giao dịch hợp lệ |
|---|---|---|
| Ý chí/hoạt động mua hàng | Một lần mua, thông điệp bị gửi lại | Hai lần mua hoặc hai lần thanh toán riêng |
| Mã tham chiếu | Cùng giao dịch gốc hoặc có liên kết retry rõ | Hai mã giao dịch độc lập |
| Authorization | Một authorization gốc; thông điệp lặp tham chiếu nó | Hai authorization riêng nếu loại giao dịch yêu cầu |
| Chứng từ đơn vị chấp nhận | Một hóa đơn/biên nhận cho giao dịch | Hai hóa đơn/biên nhận hoặc hai dòng thanh toán riêng |
| Khoản giữ/ghi Nợ | Tối đa một lần | Mỗi giao dịch một lần |
| Đối soát | Gộp thông điệp lặp vào giao dịch gốc | Đối chiếu riêng từng giao dịch |

Không kết luận giao dịch trùng chỉ dựa trên số tiền và thời điểm. Cũng không coi mã thông điệp mới là giao dịch mới nếu nó tham chiếu cùng giao dịch gốc. Khi dữ liệu không đủ, chuyển tra soát với đơn vị chấp nhận/ngân hàng thanh toán trước khi ghi Nợ lần hai.

### Presentment lặp

Nếu clearing gửi lại cùng một bản ghi presentment do truyền lại hoặc xử lý lại batch, ngân hàng phải nhận diện bằng các mã giao dịch và tham chiếu phù hợp. Một bản ghi trùng không được tạo thêm bút toán. Nếu có hai presentment riêng cùng số tiền nhưng mã giao dịch độc lập, kiểm tra chứng từ và authorization để xác định đó là hai lần thanh toán hợp lệ.

## 14. Xử lý theo trạng thái thẻ sau khi đóng

| Trạng thái thẻ | Giao dịch mới | Giao dịch cũ chờ quyết toán | Refund/reversal/chargeback |
|---|---|---|---|
| Khóa tạm thời | Từ chối theo phạm vi khóa | Tiếp tục theo trạng thái và quy tắc | Tiếp tục xử lý |
| Chặn do mất/cắp/gian lận | Chặn cấp phép mới và token theo quy trình | Kiểm tra giao dịch trước/sau thời điểm chặn | Tiếp tục xử lý và tra soát |
| Đóng vĩnh viễn | Không cấp phép giao dịch mới theo thẻ đã đóng | Tiếp tục xử lý presentment hợp lệ | Vẫn tiếp nhận theo quy tắc |
| Thẻ thay thế | Thẻ cũ bị chặn; thẻ mới hoạt động sau kích hoạt | Theo dõi giao dịch cũ theo số thẻ/token cũ | Liên kết với giao dịch gốc |
| Tài khoản thẻ tín dụng đóng nhưng còn dư nợ | Không cho chi tiêu mới | Ghi nhận khoản hợp lệ đến muộn và nghĩa vụ còn lại | Ghi giảm dư nợ hoặc xử lý Có dư theo chính sách |

### Không mở lại thẻ để xử lý khoản cũ

Presentment, refund hoặc chargeback liên quan giao dịch trước thời điểm đóng phải được xử lý trên hồ sơ giao dịch gốc. Không mở lại quyền sử dụng thẻ chỉ để hạch toán. Nếu hệ thống cần một trạng thái kỹ thuật cho phép xử lý giao dịch cũ, trạng thái đó không được làm phát sinh quyền giao dịch mới cho khách hàng.

### Thẻ thay thế

Khi thay thẻ, ngân hàng cần xác định có chuyển token hoặc dịch vụ định kỳ sang thẻ mới hay không. Giao dịch cũ vẫn phải tham chiếu thẻ cũ và authorization gốc. Không tự chuyển một presentment cũ sang số thẻ mới hoặc ghi nợ nhầm tài khoản.

## 15. Thông báo và quyền lợi khách hàng

Thông báo đóng thẻ phải nêu rõ:

- Thẻ nào được đóng và thời điểm hiệu lực.
- Tài khoản tiền gửi liên kết có tiếp tục hoạt động hay không.
- Danh sách giao dịch chờ hoặc tổng số tiền đang giữ.
- Dư nợ thẻ tín dụng đã ghi sổ và khoản có thể đến muộn nếu có.
- Phí/lãi còn có thể phát sinh theo điều khoản.
- Tình trạng thẻ phụ, token và dịch vụ thanh toán định kỳ.
- Cách tra cứu giao dịch đến muộn, refund và chargeback.
- Cách khách hàng thanh toán dư nợ còn lại hoặc nhận khoản hoàn tiền.

Không thông báo “đã đóng và không còn nghĩa vụ” khi tài khoản thẻ tín dụng còn giao dịch chờ có thể presentment. Có thể xác nhận thẻ đã ngừng sử dụng và nêu riêng khoản tài chính đang chờ xử lý.

Nếu đóng thẻ do gian lận, hướng dẫn khách hàng kiểm tra giao dịch, đổi thông tin xác thực cần thiết và tra soát khoản không nhận diện. Không tiết lộ dữ liệu nhạy cảm hoặc thông tin điều tra vượt phạm vi được phép.

## 16. Giao dịch chưa rõ kết quả và tài khoản chờ

Một số giao dịch có thể đã được cấp phép, ngân hàng đã giữ tiền hoặc ghi Nợ nhưng chưa nhận được presentment hoặc xác nhận quyết toán. Những khoản này cần được quản lý đến khi có kết quả.

### Các câu hỏi phải xác minh

- Authorization có được cấp và còn hiệu lực tại thời điểm liên quan không?
- Thẻ/token ở trạng thái nào tại thời điểm giao dịch?
- Đơn vị chấp nhận đã hoàn tất giao dịch hay đã hủy?
- Presentment đã đến chưa; có mã tham chiếu và số tiền cuối không?
- Giao dịch đã quyết toán hay chỉ mới được gửi vào clearing?
- Hold còn tồn tại hay đã hết hạn/được reversal?
- Đã ghi Nợ/ghi Có vào tài khoản khách hàng chưa?
- Có thông điệp lặp hoặc giao dịch thứ hai độc lập không?
- Có tranh chấp, chargeback hoặc refund đang xử lý không?

### Khoản giữ chưa có presentment

Theo dõi mã authorization, số tiền, thời điểm cấp phép, đơn vị chấp nhận, thời hạn giữ và trạng thái thẻ. Khi nhận reversal, giải phóng đúng phần giữ. Khi hết hạn theo quy tắc, giải phóng phần còn lại sau khi kiểm tra không có presentment hợp lệ đã đến nhưng chưa cập nhật.

### Đã ghi Nợ nhưng chưa có kết quả cuối

Đối với giao dịch thẻ ghi nợ, theo dõi khoản tiền trong tài khoản thanh toán/clearing phù hợp. Đối với thẻ tín dụng, theo dõi giao dịch đã ghi sổ hoặc khoản phải thu/clearing theo mô hình kế toán. Không ghi Nợ lại khi retry hoặc khi phản hồi đến muộn.

### Đã quyết toán nhưng chưa ghi sổ

Nếu quyết toán đã hoàn tất nhưng posting chưa được thực hiện, phải ghi sổ theo quy trình và đối chiếu tài khoản trung gian. Khoản tiền không được bỏ khỏi clearing chỉ vì thẻ đã đóng.

### Người phụ trách và thời hạn

Mỗi giao dịch tồn cần có mã giao dịch, số thẻ đã che, mã authorization, mã tham chiếu, số tiền, loại tiền, trạng thái, tài khoản chờ, ngày phát sinh, tuổi khoản, người phụ trách và hạn xử lý. Khi vượt thời hạn của mạng lưới hoặc quy trình nội bộ, chuyển cấp và lưu kết quả tra soát.

## 17. Đối soát cuối ngày và sau đóng thẻ

Đối soát cần nối dữ liệu thẻ, authorization, hold, presentment, settlement, posting và trạng thái tài khoản. Không chỉ kiểm tra danh sách thẻ đã đóng.

### Các nguồn dữ liệu

1. Hồ sơ thẻ: chủ thẻ, số thẻ đã che, loại thẻ, trạng thái và thời điểm đóng.
2. Hồ sơ tài khoản liên kết: trạng thái tài khoản tiền gửi hoặc tài khoản thẻ tín dụng.
3. Nhật ký authorization: mã giao dịch, số tiền, thời điểm, kết quả và khoản giữ.
4. Dữ liệu clearing/presentment: mã tham chiếu, số tiền cuối, loại tiền và phí.
5. Dữ liệu settlement: số tiền quyết toán, ngày và tài khoản đối ứng.
6. Sổ cái/sổ phụ khách hàng: bút toán Nợ/Có, số dư và hạn mức.
7. Reversal/refund/chargeback: giao dịch gốc, số tiền, trạng thái và kết quả.
8. Token/thẻ phụ/giao dịch định kỳ: trạng thái vô hiệu hóa và giao dịch liên quan.

### Nhóm sai lệch cần phát hiện

| Nhóm | Sai lệch | Hướng xử lý |
|---|---|---|
| Authorization | Thẻ đã đóng nhưng vẫn có cấp phép mới không đúng quy tắc | Kiểm tra thời điểm chặn, token và nguồn cấp phép |
| Hold | Thẻ đã đóng nhưng khoản giữ không còn căn cứ hoặc bị treo quá hạn | Tra cứu reversal/presentment và giải phóng đúng phần |
| Presentment | Presentment hợp lệ bị từ chối chỉ vì thẻ đã đóng | Đánh giá lại trạng thái giao dịch tại thời điểm phát sinh |
| Presentment trùng | Cùng giao dịch bị ghi sổ hai lần | Đối chiếu mã gốc, điều chỉnh theo quy trình |
| Offline/late presentment | Giao dịch đến sau ngày đóng chưa được phân loại | Kiểm tra loại giao dịch và quy tắc mạng lưới |
| Posting | Đã quyết toán nhưng chưa ghi sổ | Hoàn tất posting và tất toán clearing |
| Dư nợ | Tài khoản tín dụng được báo tất toán nhưng còn giao dịch chờ hợp lệ | Cập nhật dư nợ và thông báo số tiền còn phải trả |
| Refund | Khoản hoàn đến sau đóng bị bỏ sót | Ghi Có vào tài khoản/ledger phù hợp |
| Token/recurring | Token vẫn tạo giao dịch mới sau khi khách hàng yêu cầu chặn | Kiểm tra phạm vi vô hiệu hóa và xử lý tranh chấp |
| Chargeback | Vụ việc bị đóng cùng thẻ | Tiếp tục xử lý tranh chấp theo thời hạn |

### Đối chiếu số tiền

Với mỗi giao dịch, đối chiếu số tiền authorization, số tiền presentment, số tiền settlement, số tiền ghi sổ và số tiền refund/reversal. Chênh lệch phải giải thích được bằng tip, điều chỉnh, phí, tỷ giá, partial reversal hoặc quy tắc mạng lưới. Không bù trừ giao dịch này với giao dịch khác chỉ để tổng batch khớp.

Với thẻ ghi nợ, đối chiếu số dư đầu kỳ, khoản giữ, ghi Nợ, khoản giải phóng, refund và số dư cuối kỳ. Với thẻ tín dụng, đối chiếu dư nợ đầu kỳ, authorization đang giữ hạn mức, giao dịch đã ghi sổ, phí/lãi, thanh toán, refund và dư nợ cuối kỳ.

### Theo dõi sau khi đóng

Danh sách thẻ đóng còn giao dịch mở phải được duy trì đến khi:

- Mọi authorization đã được presentment, reversal hoặc hết hạn hợp lệ.
- Mọi presentment đã được quyết toán và ghi sổ.
- Các khoản refund/chargeback đã có kết quả theo quy trình.
- Các khoản dư nợ và phí/lãi được xác định, thông báo và thanh toán theo hợp đồng.
- Khoản giữ và tài khoản clearing được tất toán.

Nếu vẫn còn nghĩa vụ có thể phát sinh, hồ sơ thẻ có thể ở trạng thái đóng quyền sử dụng nhưng hồ sơ tài chính vẫn đang theo dõi. Hai trạng thái này phải được thể hiện riêng.

## 18. Khi tải giao dịch tăng cao

Vào thời điểm cuối ngày, ngày nghỉ dài hoặc khi ngân hàng phát hành nhiều đợt đóng thẻ, số lượng giao dịch authorization, reversal và presentment đến muộn có thể tăng. Ngân hàng cần duy trì khả năng chặn giao dịch mới đồng thời tiếp nhận chính xác dữ liệu giao dịch cũ.

Các yêu cầu nghiệp vụ cần giữ:

- Thời điểm chặn cấp phép mới phải rõ và nhất quán giữa thẻ, token và kênh.
- Giao dịch đã được cấp phép trước đóng phải tiếp tục được theo dõi bằng mã gốc.
- Presentment hợp lệ không bị bỏ chỉ vì thẻ đã đóng.
- Giao dịch mới sau đóng phải được kiểm tra theo thời điểm phát sinh và quy tắc mạng lưới.
- Một authorization hoặc presentment bị gửi lại không tạo khoản giữ/ghi Nợ lần hai.
- Hai giao dịch độc lập cùng số tiền phải được xử lý riêng nếu có hai lần thanh toán hợp lệ.
- Hold chỉ được giải phóng theo reversal, hết hạn hoặc căn cứ được quy định.
- Số dư khả dụng thẻ ghi nợ và hạn mức khả dụng thẻ tín dụng phải phản ánh khoản giữ và giao dịch đã ghi sổ chính xác.
- Dư nợ thẻ tín dụng vẫn được theo dõi sau khi đóng quyền sử dụng.
- Refund và chargeback vẫn được xử lý trên hồ sơ giao dịch gốc.
- Danh sách tồn phải tra cứu được xuyên ngày, kể cả khi ngày giao dịch khác ngày presentment/posting.
- Đối soát phải phát hiện presentment trùng, hold treo, khoản quyết toán chưa ghi sổ và refund chưa ghi Có.

Đặt mục tiêu độ trễ riêng cho chặn thẻ, cập nhật trạng thái token, tiếp nhận presentment, ghi sổ, giải phóng hold và tra soát. Theo dõi p95/p99, tỷ lệ presentment đến muộn, số lượng hold tồn, tuổi khoản chờ, tỷ lệ giao dịch trùng, thời gian posting và thời gian đóng sai lệch. Không đánh giá hiệu năng chỉ bằng tốc độ đóng thẻ nếu khoản giữ hoặc giao dịch cũ bị bỏ sót.

## 19. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra đóng thẻ trong khi còn giao dịch chờ. Thời hạn authorization, thời hạn presentment, dung sai số tiền, quy tắc offline, thời điểm giải phóng hold và cách xử lý dư nợ phải theo sản phẩm cùng quy tắc mạng lưới áp dụng.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| CL-01 | Khách hàng yêu cầu đóng thẻ ghi nợ | Đóng quyền sử dụng thẻ; tài khoản tiền gửi liên kết vẫn hoạt động nếu không có yêu cầu đóng riêng |
| CL-02 | Khách hàng yêu cầu đóng tài khoản thẻ tín dụng | Kiểm tra dư nợ, giao dịch chờ, lãi/phí và nghĩa vụ còn lại trước khi xác nhận tất toán |
| CL-03 | Khách hàng chỉ yêu cầu khóa tạm thời | Thẻ chuyển trạng thái khóa; không đánh dấu đóng vĩnh viễn |
| CL-04 | Thẻ mất/cắp hoặc nghi gian lận | Chặn giao dịch mới theo quy trình khẩn cấp; tiếp tục theo dõi giao dịch cũ |
| CL-05 | Thẻ chính có thẻ phụ | Xác định phạm vi đóng theo yêu cầu và cấu trúc sản phẩm; lưu trạng thái từng thẻ |
| CL-06 | Thẻ có token trên ví điện tử | Vô hiệu hóa token theo phạm vi yêu cầu; lưu thời điểm và trạng thái token |
| CL-07 | Thẻ có giao dịch định kỳ | Thông báo khả năng cần hủy dịch vụ tại đơn vị chấp nhận; tiếp tục xử lý khoản đã phát sinh hợp lệ |
| CL-08 | Authorization được cấp trước khi đóng, chưa presentment | Giữ mã giao dịch và khoản hold; theo dõi presentment/reversal/hết hạn |
| CL-09 | Thẻ ghi nợ có hold 3.000.000 đồng khi đóng | Số dư sổ cái không đổi; khả dụng giảm đúng 3.000.000 đồng cho đến khi có căn cứ giải phóng/ghi Nợ |
| CL-10 | Presentment 3.000.000 đồng đến sau khi thẻ ghi nợ đóng | Ghi Nợ một lần nếu hợp lệ; tất toán hold tương ứng |
| CL-11 | Hold được chuyển thành ghi Nợ | Số dư khả dụng không giảm hai lần |
| CL-12 | Đơn vị chấp nhận gửi reversal đúng mã authorization | Giải phóng khoản hold đúng phần và đúng một lần |
| CL-13 | Hold hết hạn nhưng chưa rõ presentment | Tra cứu dữ liệu clearing trước khi giải phóng |
| CL-14 | Presentment hợp lệ đến sau ngày đóng thẻ | Xử lý theo giao dịch gốc và quy tắc mạng lưới; không từ chối chỉ vì trạng thái thẻ hiện là đóng |
| CL-15 | Giao dịch offline đến sau khi đóng | Kiểm tra thời điểm, loại giao dịch, giới hạn và trách nhiệm; lưu kết quả xử lý |
| CL-16 | Giao dịch mới phát sinh sau thời điểm đóng | Kiểm tra token, offline/recurring và quy tắc mạng lưới; phân loại gian lận/ngoại lệ nếu cần |
| CL-17 | Presentment đến quá thời hạn | Áp dụng quyền từ chối/chargeback theo quy tắc của loại giao dịch; lưu căn cứ |
| CL-18 | Số tiền presentment bằng authorization | Ghi sổ đúng một lần và giải phóng hold tương ứng |
| CL-19 | Số tiền presentment thấp hơn authorization | Ghi Nợ số tiền hợp lệ; giải phóng phần hold dư |
| CL-20 | Số tiền presentment cao hơn authorization | Kiểm tra dung sai và quy tắc loại giao dịch; không tự động chấp nhận phần vượt |
| CL-21 | Thẻ tín dụng có authorization 4.000.000 đồng trước đóng | Hạn mức/hold được theo dõi; đóng thẻ không xóa giao dịch chờ |
| CL-22 | Presentment thẻ tín dụng 4.000.000 đồng đến sau đóng | Ghi tăng dư nợ nếu hợp lệ; không mở lại quyền chi tiêu |
| CL-23 | Khách hàng thanh toán dư nợ khi còn giao dịch chờ | Hiển thị số tiền tạm tính và khoản chờ; không xác nhận tất toán cuối khi còn nghĩa vụ chưa xác định |
| CL-24 | Refund đến sau khi thẻ ghi nợ đóng nhưng tài khoản tiền gửi còn mở | Ghi Có tài khoản liên kết phù hợp; không bỏ refund vì thẻ đóng |
| CL-25 | Refund đến sau khi tài khoản thẻ tín dụng đóng | Ghi giảm dư nợ hoặc xử lý Có dư theo chính sách; không mở lại thẻ |
| CL-26 | Khách hàng chargeback sau khi đóng thẻ | Tiếp nhận và xử lý tranh chấp theo thời hạn; không đóng vụ việc cùng thẻ |
| CL-27 | Giao dịch POS bị gửi lại cùng mã sau timeout | Nhận diện cùng giao dịch; chỉ một hold và một bút toán ghi Nợ |
| CL-28 | Hai giao dịch POS riêng cùng số tiền tại cùng cửa hàng | Xử lý hai giao dịch nếu có hai tham chiếu và bằng chứng thanh toán độc lập |
| CL-29 | Presentment batch gửi lại cùng bản ghi | Loại trừ bản ghi trùng; không ghi sổ lần hai |
| CL-30 | Hai presentment có mã riêng nhưng dữ liệu giống nhau | Kiểm tra authorization/chứng từ; không tự gộp nếu là hai giao dịch hợp lệ |
| CL-31 | Giao dịch ngoại tệ đến sau đóng | Lưu số tiền gốc, tỷ giá, phí, ngày giá trị và số tiền ghi sổ |
| CL-32 | Thẻ bị đóng nhưng tài khoản tiền gửi vẫn mở | Không khóa nhận tiền hoặc giao dịch qua kênh khác của tài khoản nếu không có căn cứ |
| CL-33 | Thẻ được thay thế bằng thẻ mới | Giao dịch cũ tiếp tục liên kết số thẻ/mã gốc cũ; không ghi sang thẻ mới nhầm lẫn |
| CL-34 | Cuối ngày còn authorization/presentment chưa kết thúc | Có danh sách tồn, số tiền, mã tham chiếu, tuổi khoản và người phụ trách |
| CL-35 | Đã quyết toán nhưng chưa posting | Ghi sổ và tất toán tài khoản trung gian theo đúng giao dịch |
| CL-36 | Thẻ tín dụng được đánh dấu tất toán nhưng còn presentment hợp lệ có thể đến | Không xác nhận tất toán cuối; tiếp tục theo dõi và thông báo nghĩa vụ |
| CL-37 | Tải cao làm presentment đến muộn sau đóng thẻ | Xử lý theo mã gốc; không bỏ giao dịch và không ghi trùng |
| CL-38 | Đối soát sau đóng thẻ | Số dư, hold, dư nợ, settlement, refund và chargeback khớp theo từng giao dịch |

Một ca nghiệm thu phải kiểm tra thời điểm đóng, trạng thái thẻ/token, authorization, khoản giữ, presentment, settlement, posting, số dư sổ cái, số dư khả dụng hoặc dư nợ, hạn mức, phí/lãi, refund và mã tham chiếu. Nếu còn giao dịch chờ, phải chứng minh khoản đó đang ở trạng thái nào, ảnh hưởng đến số dư ra sao, ai phụ trách và điều kiện nào làm nó kết thúc.

## 20. Những lỗi nghiệp vụ cần tránh

- Coi đóng thẻ là xóa mọi giao dịch đã được cấp phép trước đó.
- Coi đóng thẻ ghi nợ là đóng tài khoản tiền gửi liên kết.
- Coi đóng thẻ tín dụng là xóa dư nợ hoặc dừng mọi lãi/phí còn phải thu.
- Giải phóng hold chỉ vì thẻ chuyển trạng thái đóng.
- Từ chối presentment hợp lệ chỉ vì thẻ hiện đã đóng.
- Chấp nhận mọi giao dịch đến muộn mà không kiểm tra thời điểm và quy tắc mạng lưới.
- Ghi Nợ hai lần khi authorization/presentment được gửi lại.
- Gộp hai giao dịch riêng chỉ vì cùng số tiền, cửa hàng và thời điểm gần nhau.
- Bỏ qua giao dịch offline hoặc giao dịch định kỳ đến sau khi đóng.
- Đóng tài khoản tín dụng khi còn dư nợ, phí, lãi hoặc giao dịch chờ chưa được xử lý.
- Bỏ sót refund hoặc chargeback vì thẻ đã đóng.
- Mở lại quyền sử dụng thẻ chỉ để xử lý giao dịch cũ.
- Không vô hiệu hóa token/thẻ phụ theo phạm vi khách hàng yêu cầu.
- Đối soát tổng batch mà không truy vết authorization, presentment và bút toán.
- Xác nhận tất toán cuối cùng trong khi vẫn còn nghĩa vụ tài chính có thể phát sinh hợp lệ.

Đóng thẻ khi còn giao dịch chờ đạt yêu cầu khi ngân hàng chặn đúng quyền sử dụng mới, giữ nguyên khả năng xử lý giao dịch cũ hợp lệ, theo dõi đúng khoản giữ và dư nợ, ghi sổ một lần, giải phóng hold theo căn cứ và đối soát được mọi khoản đến muộn. Trạng thái thẻ đã đóng và trạng thái tài chính đã tất toán phải được quản lý riêng để bảo vệ số dư, nghĩa vụ và quyền lợi của khách hàng.
