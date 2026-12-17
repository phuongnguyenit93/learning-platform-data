# Thực hành theo dõi khoản chuyển qua thời điểm chuyển ngày

Chuyển tiền liên ngân hàng có thể đi qua nhiều mốc xử lý: ngân hàng gửi tiếp nhận lệnh, kiểm tra điều kiện, giữ hoặc ghi nợ tiền khách hàng, gửi thông điệp vào hệ thống thanh toán, clearing, quyết toán và ngân hàng nhận ghi có cho người thụ hưởng. Khi lệnh được gửi gần giờ chốt, các mốc này có thể rơi vào hai ngày làm việc khác nhau. Vì vậy, ngày khách hàng lập lệnh, ngày ngân hàng ghi nợ, ngày gửi sang hệ thống thanh toán, ngày quyết toán và ngày ngân hàng nhận ghi có không nhất thiết trùng nhau.

Bài thực hành dùng một lệnh chuyển VND được tiếp nhận sau giờ chốt của một phiên thanh toán theo lô. Ngân hàng gửi vẫn nhận yêu cầu trên kênh số, giữ tiền và xếp lệnh sang phiên làm việc kế tiếp. Người phân tích phải theo dõi được tiền đang ở đâu qua đêm, khách hàng nhìn thấy trạng thái nào, ngày nào được ghi trên sổ phụ, khi nào người thụ hưởng có thể sử dụng tiền và cách đối soát nếu kết quả bị timeout hoặc trả về.

Các mốc giờ và cách ghi sổ dưới đây là giả định của tình huống học tập. Mỗi ngân hàng và mỗi tuyến thanh toán có thể có giờ chốt, thời điểm quyết toán, quy tắc ngày giá trị và cách giữ/ghi nợ khác nhau. Không áp dụng một giờ chốt hoặc một cách hạch toán cho mọi loại chuyển tiền liên ngân hàng.

## 1. Hồ sơ tình huống và dữ kiện

Ngày giao dịch D là thứ Sáu, 18/12/2026. Tuyến thanh toán liên ngân hàng được chọn xử lý theo phiên; giờ chốt nhận lệnh của phiên trong ngày là 16:55. Kênh ngân hàng số của Ngân hàng A vẫn tiếp nhận yêu cầu đến 17:00 và cho phép xếp lệnh hợp lệ sau giờ chốt sang phiên kế tiếp.

Khách hàng Nguyễn An chuyển tiền từ Ngân hàng A đến tài khoản của Trần Bình tại Ngân hàng B.

| Dữ kiện | Giá trị giả định |
|---|---|
| Khách hàng gửi | Nguyễn An, CIF A-10025 |
| Ngân hàng gửi | Ngân hàng A |
| Tài khoản nguồn | A-10025-01, tài khoản thanh toán VND |
| Số dư sổ cái trước lệnh | 30.000.000 VND |
| Số dư khả dụng trước lệnh | 30.000.000 VND, không có khoản giữ khác |
| Người thụ hưởng | Trần Bình |
| Ngân hàng nhận | Ngân hàng B |
| Tài khoản thụ hưởng | B-20040-02, tài khoản thanh toán VND |
| Số tiền chuyển | 20.000.000 VND |
| Phí chuyển tiền | 10.000 VND, thu riêng từ tài khoản nguồn |
| Tổng tiền cần bảo đảm | 20.010.000 VND |
| Hạn mức chuyển tiền ngày | 25.000.000 VND/ngày, tính trên tiền gốc |
| Hạn mức đã sử dụng trước lệnh | 4.000.000 VND |
| Mã yêu cầu | IBT-20261218-001 |
| Mã giao dịch ngân hàng | A-IBT-20261218-001 |
| Giờ chốt phiên thanh toán | 16:55 ngày D |
| Thời điểm khách hàng gửi lệnh | 16:58 ngày D |
| Phiên xử lý tiếp theo | Thứ Hai, 21/12/2026, giả định không có ngày nghỉ |

Giả định của ca thực hành:

- Tài khoản nguồn và tài khoản đích đều hợp lệ, đang hoạt động và được phép giao dịch.
- An là chủ tài khoản nguồn, đã xác thực và có quyền chuyển tiền liên ngân hàng.
- Số tiền 20.000.000 VND nằm trong hạn mức còn lại 21.000.000 VND.
- Phí 10.000 VND được thu riêng; người thụ hưởng nhận đủ 20.000.000 VND.
- Ngân hàng A áp dụng cách giữ tiền sau khi chấp nhận lệnh và chỉ ghi nợ sổ cái khi đưa lệnh vào phiên thanh toán tiếp theo.
- Lệnh đến sau giờ chốt được xếp hàng, không được gửi vào phiên đã đóng.
- Tuyến thanh toán xác nhận quyết toán trong ngày làm việc kế tiếp; Ngân hàng B ghi có sau khi nhận và xác minh kết quả hợp lệ.

Mục tiêu là xác định đúng trạng thái và vị trí của 20.000.000 VND qua thời điểm chuyển ngày; không coi lệnh đã hoàn tất chỉ vì kênh đã nhận yêu cầu hoặc tài khoản nguồn đã bị giữ tiền.

## 2. Phân biệt các loại giờ chốt

Một giao dịch liên ngân hàng có thể chịu nhiều mốc thời gian khác nhau:

| Loại giờ chốt | Ý nghĩa | Hệ quả nếu lệnh đến sau giờ chốt |
|---|---|---|
| Giờ tiếp nhận của kênh | Thời điểm cuối kênh số/quầy nhận yêu cầu mới. | Kênh có thể từ chối yêu cầu hoặc nhận để xử lý theo quy tắc riêng. |
| Giờ chốt kiểm tra của ngân hàng gửi | Mốc ngân hàng cần hoàn tất kiểm tra và phê duyệt để đưa lệnh vào phiên. | Lệnh có thể được xếp sang đợt xử lý tiếp theo. |
| Giờ chốt của hệ thống thanh toán | Mốc hệ thống/đường thanh toán nhận dữ liệu cho phiên trong ngày. | Lệnh không được quyết toán trong phiên đã đóng và phải chờ phiên tiếp theo nếu tuyến cho phép. |
| Giờ chốt của ngân hàng nhận | Mốc xử lý nội bộ để phân bổ tiền đến tài khoản khách hàng. | Tiền đã đến ngân hàng nhận vẫn có thể chờ phân bổ sang ngày làm việc tiếp theo. |
| Giờ chốt kế toán/ngày nghiệp vụ | Mốc xác định ngày hạch toán và chốt số liệu của ngân hàng. | Giao dịch có thể thuộc ngày kế toán khác với ngày khách hàng lập lệnh. |

Không được gọi chung tất cả là “cut-off ngân hàng”. Trong ca này, kênh số nhận yêu cầu đến 17:00, nhưng phiên thanh toán liên ngân hàng chốt lúc 16:55. Lệnh gửi lúc 16:58 được ngân hàng tiếp nhận và giữ tiền, nhưng được xếp sang phiên tiếp theo.

Giờ chốt phải được xác định theo tuyến thanh toán, loại lệnh, đồng tiền, ngày làm việc, múi giờ và lịch nghỉ. Nếu một tuyến thanh toán tức thời hoạt động 24/7, quy tắc sẽ khác với tuyến xử lý theo phiên hoặc theo lô. Phân tích phải dựa vào tuyến thực tế được sản phẩm sử dụng.

## 3. Kiểm tra hồ sơ, quyền và hạn mức trước giờ chốt

Trước khi tiếp nhận lệnh, ngân hàng A kiểm tra:

| Nhóm kiểm tra | Nội dung | Kết quả giả định |
|---|---|---|
| Khách hàng gửi | CIF, trạng thái KYC và quan hệ | Hợp lệ, không có hạn chế ngăn giao dịch |
| Người thực hiện | Xác thực, quyền trên tài khoản và kênh | An là chủ tài khoản, có quyền chuyển tiền |
| Tài khoản nguồn | Trạng thái, đồng tiền, số dư sổ cái/khả dụng | Đang hoạt động, VND, đủ tiền |
| Người thụ hưởng | Tên, ngân hàng, thông tin định danh | Đã nhập và kiểm tra theo quy tắc tuyến |
| Tài khoản nhận | Số tài khoản, ngân hàng nhận, khả năng tiếp nhận | B-20040-02 hợp lệ theo kiểm tra ban đầu |
| Số tiền | Tiền gốc và đồng tiền | 20.000.000 VND |
| Phí | Biểu phí, phiên bản, tài khoản thu | 10.000 VND, thu riêng |
| Hạn mức | Hạn mức ngày và mức đã dùng | 4.000.000 + 20.000.000 = 24.000.000 VND, không vượt 25.000.000 VND |
| Thời điểm | Giờ nhận lệnh và giờ chốt tuyến | Nhận lúc 16:58, sau giờ chốt 16:55 |

Quyền chuyển tiền và hạn mức là hai điều kiện riêng. An có quyền thực hiện lệnh nhưng ngân hàng vẫn phải kiểm tra hạn mức còn lại. Hạn mức trong ví dụ tính trên tiền gốc; số tiền phí được cộng vào tổng tiền cần có nhưng không cộng vào hạn mức. Nếu điều khoản của sản phẩm tính hạn mức trên tổng tiền ghi nợ, ngân hàng phải dùng 20.010.000 VND làm cơ sở.

Nếu tài khoản nguồn bị phong tỏa, người thực hiện không đủ quyền, thông tin người thụ hưởng không đạt kiểm tra hoặc hạn mức đã hết, ngân hàng phải từ chối hoặc chuyển xử lý theo quy tắc. Giờ chốt không làm giảm yêu cầu kiểm tra; lệnh sau giờ chốt vẫn phải được kiểm tra trước khi xếp hàng.

## 4. Tính tiền giữ và trạng thái tại ngày D

Ngân hàng A dùng mô hình giữ tiền khi nhận lệnh hợp lệ sau giờ chốt:

\[
\text{Tổng tiền giữ} = \text{Tiền gốc} + \text{Phí thu riêng}
\]

\[
20.000.000 + 10.000 = 20.010.000\text{ VND}
\]

Tài khoản có số dư khả dụng 30.000.000 VND nên đủ tiền. Sau khi tạo hold:

| Thành phần | Trước khi giữ | Sau khi giữ ngày D |
|---|---:|---:|
| Số dư sổ cái tài khoản nguồn | 30.000.000 VND | 30.000.000 VND |
| Khoản giữ cho lệnh | 0 VND | 20.010.000 VND |
| Số dư khả dụng | 30.000.000 VND | 9.990.000 VND |
| Số dư tài khoản người thụ hưởng | Giả định 5.000.000 VND | 5.000.000 VND |

Tại thời điểm này, ngân hàng A mới tiếp nhận lệnh và giữ tiền. Tiền chưa được gửi vào phiên thanh toán đã đóng; ngân hàng B chưa nhận tiền; tài khoản Bình chưa được ghi có. An không thể sử dụng phần 20.010.000 VND đang giữ cho giao dịch khác, nhưng số dư sổ cái vẫn chưa giảm trong mô hình giả định.

Trạng thái khách hàng nên thể hiện rõ: “Đã tiếp nhận – chờ phiên thanh toán ngày làm việc tiếp theo”. Không thông báo “đã chuyển thành công” hoặc “người nhận đã nhận tiền”. Cần cung cấp mã giao dịch, số tiền, phí, ngày dự kiến xử lý và lưu ý về lịch nghỉ.

## 5. Dòng thời gian qua thời điểm chuyển ngày

Ca thực hành có các mốc sau:

| Ngày/giờ | Sự kiện | Trạng thái và tác động |
|---|---|---|
| Thứ Sáu 18/12, 16:55 | Phiên thanh toán trong ngày đóng | Không nhận thêm lệnh vào phiên này. |
| Thứ Sáu 18/12, 16:58 | An gửi yêu cầu chuyển 20.000.000 VND | Kênh tiếp nhận; ngân hàng bắt đầu kiểm tra. |
| Thứ Sáu 18/12, 16:59 | Kiểm tra quyền, tài khoản, số dư, hạn mức và phí đạt | Ngân hàng chấp nhận yêu cầu và tạo hold 20.010.000 VND. |
| Thứ Sáu 18/12, 17:00 | Kênh ngừng nhận lệnh mới theo lịch giả định | Lệnh hiện tại vẫn nằm trong hàng chờ phiên tiếp theo. |
| Thứ Sáu 18/12, cuối ngày | Ngân hàng chốt số liệu ngày D | Ghi nhận lệnh chờ và khoản giữ; chưa ghi nhận quyết toán liên ngân hàng. |
| Thứ Hai 21/12, 08:30 | Ngân hàng A đưa lệnh vào phiên kế tiếp | Kiểm tra lại trạng thái lệnh, hold, tài khoản và điều kiện trước khi gửi. |
| Thứ Hai 21/12, 08:31 | Gửi dữ liệu sang hệ thống thanh toán | Lệnh ở trạng thái đã gửi/chờ clearing. |
| Thứ Hai 21/12, 09:15 | Nhận xác nhận quyết toán theo giả định | Ngân hàng A ghi nhận nghĩa vụ thanh toán đã được quyết toán. |
| Thứ Hai 21/12, 09:20 | Ngân hàng B nhận kết quả và ghi có tài khoản Bình | Người thụ hưởng có thể sử dụng tiền theo trạng thái tài khoản và quy tắc ngân hàng B. |

Khoảng thời gian cuối tuần không phải là một phiên thanh toán trong ca này. Ngân hàng A phải giữ hồ sơ ở trạng thái chờ, bảo toàn khoản giữ theo thời hạn chính sách và hiển thị ngày xử lý dự kiến. Nếu ngày làm việc kế tiếp là ngày nghỉ hoặc hệ thống thanh toán thay đổi lịch, ngày xử lý phải được dời theo lịch tuyến thực tế.

## 6. Phân biệt ngày giao dịch, ngày hạch toán và ngày giá trị

Đây là phần dễ gây sai lệch khi lệnh qua ngày:

| Mốc | Trong ca thực hành | Ý nghĩa |
|---|---|---|
| Ngày khách hàng lập lệnh | 18/12/2026 | Ngày An tạo và gửi yêu cầu. |
| Ngày ngân hàng tiếp nhận | 18/12/2026 | Ngân hàng A nhận yêu cầu và cấp mã tham chiếu. |
| Ngày giữ tiền | 18/12/2026 | Số dư khả dụng giảm do hold; chưa ghi nợ sổ cái. |
| Ngày gửi vào phiên thanh toán | 21/12/2026 | Ngân hàng A chuyển lệnh sang tuyến thanh toán ở phiên kế tiếp. |
| Ngày hạch toán ghi nợ nguồn | 21/12/2026 | Ngân hàng A ghi nợ tiền gốc và phí theo chính sách giả định. |
| Ngày quyết toán | 21/12/2026 | Nghĩa vụ giữa các bên được quyết toán theo xác nhận của tuyến. |
| Ngày hạch toán ghi có người nhận | 21/12/2026 | Ngân hàng B ghi có tài khoản Bình sau khi đủ điều kiện. |
| Ngày giá trị | 21/12/2026 theo giả định | Ngày hiệu lực tài chính của khoản chuyển theo quy tắc tuyến và sản phẩm. |

Ngày giao dịch không tự động là ngày hạch toán. Ngày giá trị cũng không tự động bằng ngày khách hàng gửi lệnh. Trong ca này, ngân hàng chọn ngày giá trị là ngày thanh toán thực tế D+1. Nếu một tuyến hoặc thỏa thuận khác quy định ngày giá trị khác, ngân hàng phải áp dụng quy tắc đó và thông báo phù hợp.

Nếu ngân hàng A chọn ghi nợ sổ cái ngay ngày D thay vì chỉ giữ tiền, cách hạch toán sẽ khác: tiền gửi khách hàng giảm ngày D và ngân hàng ghi nhận khoản phải trả chuyển tiền đi trong khi chờ thanh toán. Không được vừa ghi nợ khách hàng ngày D vừa giữ nguyên hold như một khoản giảm khả dụng độc lập đến D+1. Bài này sử dụng mô hình hold đến khi đưa lệnh vào phiên ngày 21/12 để nhất quán với bảng số dư.

## 7. Ghi sổ và quyết toán tại ngày làm việc kế tiếp

Tại 08:30 ngày 21/12, trước khi gửi lệnh, ngân hàng A cần kiểm tra lại:

- Hold 20.010.000 VND còn hiệu lực và chưa bị giải phóng.
- Lệnh chưa bị khách hàng hủy hợp lệ.
- Tài khoản nguồn vẫn đủ điều kiện ghi nợ; không có phong tỏa mới làm lệnh không thể thực hiện.
- Hạn mức và các điều kiện sản phẩm vẫn đáp ứng theo quy tắc tại thời điểm chấp nhận/xử lý.
- Lệnh chưa được gửi hoặc quyết toán ở một phiên khác.
- Thông tin người thụ hưởng và tuyến thanh toán vẫn hợp lệ.

Khi ngân hàng A chấp nhận gửi lệnh vào phiên và ghi nợ khách hàng theo chính sách:

| Bút toán tại Ngân hàng A | Nợ | Có |
|---|---:|---:|
| Ghi nợ tài khoản thanh toán của An | Tiền gửi khách hàng: 20.010.000 | — |
| Ghi nhận nghĩa vụ chuyển tiền liên ngân hàng | — | Phải trả thanh toán/chuyển tiền đi: 20.000.000 |
| Ghi nhận phí chuyển tiền | — | Thu nhập phí dịch vụ: 10.000 |
| **Tổng** | **20.010.000** | **20.010.000** |

Khoản giữ 20.010.000 VND được tiêu thụ/đóng tương ứng với bút toán ghi nợ. Số dư sổ cái tài khoản An sau ghi nợ là 9.990.000 VND. Số dư khả dụng vẫn là 9.990.000 VND nếu không có giao dịch khác; không trừ thêm khoản hold đã được chuyển thành bút toán.

Khi hệ thống thanh toán xác nhận quyết toán:

| Bút toán quyết toán tại Ngân hàng A | Nợ | Có |
|---|---:|---:|
| Xóa nghĩa vụ phải trả chuyển tiền đi | Phải trả thanh toán/chuyển tiền đi: 20.000.000 | — |
| Giảm số dư tài khoản thanh toán/quyết toán của ngân hàng | — | Tài khoản thanh toán tại ngân hàng trung ương/ngân hàng quyết toán: 20.000.000 |

Tên tài khoản thực tế phụ thuộc mô hình thanh toán và hệ thống kế toán. Nếu hệ thống thanh toán quyết toán ròng, số tiền trên tài khoản quyết toán có thể là số ròng của nhiều giao dịch; từng lệnh vẫn phải được đối chiếu riêng bằng mã tham chiếu.

Tại Ngân hàng B, khi nhận được tiền và đủ căn cứ ghi có:

| Bút toán tại Ngân hàng B | Nợ | Có |
|---|---:|---:|
| Nhận tiền quyết toán | Tài khoản thanh toán tại ngân hàng trung ương/ngân hàng quyết toán: 20.000.000 | — |
| Ghi có tài khoản của Bình | — | Tiền gửi khách hàng: 20.000.000 |

Nếu Ngân hàng B nhận thông điệp trước khi tiền được quyết toán và chính sách cho phép ghi có tạm thời, phải quản lý khoản ghi có có điều kiện riêng. Trong ca này, giả định Ngân hàng B chỉ ghi có sau khi nhận xác nhận đủ điều kiện.

## 8. Biến động số dư theo từng ngày

### Tài khoản nguồn tại Ngân hàng A

| Mốc | Số dư sổ cái | Khoản giữ | Số dư khả dụng |
|---|---:|---:|---:|
| Trước lệnh ngày 18/12 | 30.000.000 | 0 | 30.000.000 |
| Sau khi nhận và giữ lệnh ngày 18/12 | 30.000.000 | 20.010.000 | 9.990.000 |
| Sau khi ghi nợ ngày 21/12 | 9.990.000 | 0 | 9.990.000 |

### Tài khoản thụ hưởng tại Ngân hàng B

| Mốc | Số dư giả định |
|---|---:|
| Trước khi nhận tiền | 5.000.000 VND |
| Trong ngày 18/12, khi lệnh mới được giữ ở Ngân hàng A | 5.000.000 VND |
| Sau khi Ngân hàng B nhận quyết toán và ghi có ngày 21/12 | 25.000.000 VND |

### Phí và hạn mức

| Thành phần | Trước lệnh | Sau lệnh |
|---|---:|---:|
| Hạn mức ngày | 25.000.000 VND | 25.000.000 VND |
| Đã sử dụng trước lệnh | 4.000.000 VND | 4.000.000 VND |
| Tiền gốc lệnh này | 0 VND | 20.000.000 VND |
| Tổng sử dụng sau lệnh | 4.000.000 VND | 24.000.000 VND |
| Hạn mức còn lại | 21.000.000 VND | 1.000.000 VND |
| Phí | 0 VND | 10.000 VND theo điều kiện thu phí |

Trong ví dụ, hạn mức được tính khi lệnh được chấp nhận và giữ chỗ, không đợi đến ngày quyết toán. Nếu lệnh bị từ chối hoặc hủy hợp lệ trước khi thực hiện, phần hạn mức đã giữ phải được giải phóng. Nếu chính sách chỉ tính hạn mức khi ghi nợ, hệ thống phải thể hiện rõ cách xử lý các lệnh đang chờ để không cho phép vượt hạn mức do nhiều lệnh đồng thời.

## 9. Phí và thông tin khách hàng nhìn thấy

Phí 10.000 VND trong ca này được thu riêng từ tài khoản nguồn tại thời điểm ghi nợ ngày 21/12. Khoản giữ đã bao gồm phí để bảo đảm khách hàng đủ tiền khi lệnh được đưa vào phiên.

Ngân hàng cần thông báo rõ:

- Tiền gốc chuyển là 20.000.000 VND.
- Phí chuyển tiền là 10.000 VND.
- Tổng tiền dự kiến bị ghi nợ là 20.010.000 VND.
- Lệnh được tiếp nhận lúc 16:58 ngày 18/12 nhưng đã qua giờ chốt phiên 16:55.
- Lệnh đang chờ phiên thanh toán ngày làm việc tiếp theo.
- Người thụ hưởng chưa được xác nhận đã nhận tiền cho đến khi ngân hàng nhận ghi có.

Nếu phí chỉ phát sinh khi lệnh được gửi đi hoặc thành công, ngân hàng không thu phí ở bước tiếp nhận nếu điều kiện chưa xảy ra. Nếu biểu phí quy định phí tiếp nhận hoặc phí xử lý riêng, phải tách khoản đó với phí chuyển tiền thành công. Khi giao dịch bị trả về, việc hoàn phí phụ thuộc biểu phí và thỏa thuận; không tự động giả định mọi phí đều được hoàn.

## 10. Ngoại lệ khi lệnh đi qua ngày

| Tình huống | Xử lý nghiệp vụ |
|---|---|
| Lệnh đến sau giờ chốt phiên nhưng trước giờ đóng kênh | Tiếp nhận và xếp sang phiên tiếp theo nếu sản phẩm cho phép; thông báo ngày xử lý dự kiến. |
| Lệnh đến sau giờ tiếp nhận của kênh | Từ chối hoặc hẹn gửi vào ngày làm việc tiếp theo theo quy tắc; không tạo hold nếu chưa chấp nhận. |
| Ngày kế tiếp là ngày nghỉ | Xếp theo lịch phiên kế tiếp thực tế; giữ trạng thái chờ và thông báo thời gian dự kiến mới. |
| Hold hết hạn trước phiên kế tiếp | Kiểm tra thời hạn giữ và chính sách gia hạn; không gửi lệnh khi khoản bảo đảm đã hết hiệu lực nếu chưa xác nhận lại điều kiện. |
| Tài khoản nguồn bị phong tỏa qua đêm | Kiểm tra phạm vi và thời điểm hiệu lực của phong tỏa; dừng lệnh nếu giao dịch chưa được chấp nhận/ghi nợ theo quy tắc. |
| Khách hàng yêu cầu hủy khi lệnh còn trong hàng chờ | Xác định lệnh đã được gửi/được chấp nhận vào tuyến chưa; nếu còn hủy được, hủy và giải phóng hold/hạn mức. |
| Lệnh đã gửi sang hệ thống thanh toán nhưng chưa có kết quả | Không coi là hủy thành công chỉ từ yêu cầu khách hàng; tra soát trạng thái trước khi giải phóng tiền. |
| Ngân hàng nhận từ chối do sai thông tin | Ghi nhận trạng thái trả về; xử lý hoàn tiền gốc và phí theo quy tắc, liên kết mã gốc. |
| Hệ thống thanh toán báo quyết toán nhưng ngân hàng nhận chưa ghi có | Tra soát phân bổ tại ngân hàng nhận; không gửi lại lệnh gốc. |
| Số tiền quyết toán khác số tiền lệnh | Đối chiếu phí/khấu trừ và thông điệp; ghi nhận chênh lệch có căn cứ, không tự sửa số tiền. |
| Thông điệp bị gửi trùng vào phiên kế tiếp | Nhận diện cùng mã tham chiếu và không tạo thêm lần ghi nợ hoặc thanh toán. |
| Giao dịch bị trả về sau khi đã ghi nợ nguồn | Chờ xác nhận tiền hoàn; ghi có lại cho khách hàng theo kết quả thực tế, không chỉ giải phóng hold đã đóng. |

### Hủy trước khi gửi và hoàn tiền sau khi gửi là hai việc khác nhau

Nếu lệnh chỉ đang nằm trong hàng chờ nội bộ và chưa được gửi vào hệ thống thanh toán, ngân hàng có thể hủy theo điều kiện sản phẩm, giải phóng khoản giữ và hoàn lại hạn mức. Nếu lệnh đã được gửi đi, ngân hàng phải tra cứu khả năng hủy/recall theo quy tắc tuyến. Nếu tiền đã quyết toán, việc thu hồi phụ thuộc ngân hàng nhận và trạng thái tài khoản thụ hưởng; không được cam kết có thể hủy đơn phương.

Nếu tiền đã bị ghi nợ nguồn và sau đó hệ thống thanh toán trả tiền về, ngân hàng phải ghi nhận khoản tiền hoàn khi thực nhận hoặc khi có xác nhận đủ căn cứ. Không chỉ xóa khoản phải trả hoặc đánh dấu lệnh thất bại mà bỏ qua bút toán hoàn tiền khách hàng.

## 11. Timeout, retry và phân biệt hai lệnh độc lập

Timeout có thể xảy ra ở nhiều thời điểm: sau khi kênh gửi yêu cầu, sau khi ngân hàng tạo hold, sau khi gửi thông điệp thanh toán hoặc sau khi hệ thống thanh toán đã quyết toán nhưng phản hồi chưa về. Timeout không chứng minh giao dịch thất bại.

### Gửi lại cùng một lệnh

Nếu An gửi lại yêu cầu có cùng mã tham chiếu IBT-20261218-001, ngân hàng phải tra cứu trạng thái của lệnh gốc:

- Nếu lệnh còn trong hàng chờ, trả lại trạng thái chờ và ngày dự kiến xử lý.
- Nếu lệnh đã được gửi vào phiên, trả trạng thái đã gửi/chờ kết quả.
- Nếu lệnh đã quyết toán và Bình đã được ghi có, trả kết quả thành công hiện có.
- Nếu lệnh đã bị từ chối hoặc trả về, trả trạng thái và kết quả xử lý gốc.

Không tạo thêm hold 20.010.000 VND, không ghi nợ An lần thứ hai, không gửi thêm một lệnh thanh toán mới, không ghi có Bình lần thứ hai và không thu phí lặp cho cùng yêu cầu.

### Hai lệnh hợp lệ độc lập

Nếu An chủ động tạo một lệnh khác với mã yêu cầu IBT-20261218-002, đó có thể là một giao dịch độc lập. Ví dụ lệnh thứ hai chuyển 3.000.000 VND cho cùng người thụ hưởng. Ngân hàng phải kiểm tra riêng quyền, số dư, phí, hạn mức và giờ chốt của lệnh thứ hai.

Trong ca này, sau khi giữ lệnh đầu, số dư khả dụng còn 9.990.000 VND và hạn mức ngày còn 1.000.000 VND. Vì vậy lệnh thứ hai 3.000.000 VND không đủ hạn mức, dù tài khoản vẫn còn đủ số dư cho tiền gốc và phí. Ngân hàng phải từ chối hoặc xử lý theo cơ chế phê duyệt/nâng hạn mức được phép; không gộp lệnh thứ hai thành retry của lệnh đầu.

| Tiêu chí | Retry cùng lệnh | Lệnh độc lập |
|---|---|---|
| Mã yêu cầu | Cùng mã gốc | Mã riêng |
| Ý chí khách hàng | Gửi lại vì chưa nhận kết quả | Xác nhận một giao dịch mới |
| Hold | Không tạo thêm hold | Kiểm tra và giữ riêng nếu đủ điều kiện |
| Hạn mức | Không tính thêm lần sử dụng | Tính theo quy tắc cho lệnh mới |
| Bút toán | Không tạo thêm bút toán | Ghi sổ riêng nếu lệnh mới thành công |
| Phí | Không thu lại cho cùng yêu cầu | Thu theo biểu phí của lệnh mới nếu đủ điều kiện |

Không dùng riêng tài khoản nguồn, tài khoản đích, số tiền hoặc thời gian gần nhau để kết luận hai lệnh là trùng. Mã tham chiếu và lịch sử xác nhận của khách hàng phải được đối chiếu; kiểm soát giao dịch đáng ngờ là lớp kiểm soát riêng.

## 12. Đối soát khi kết quả chưa rõ

Giả sử lúc 08:31 ngày 21/12, Ngân hàng A gửi lệnh vào hệ thống thanh toán nhưng bị timeout. Ngân hàng chưa biết hệ thống đã nhận lệnh hay chưa. Không được gửi lại bằng mã mới hoặc giải phóng hold ngay lập tức.

Tra cứu theo thứ tự:

1. Mã yêu cầu khách hàng và mã giao dịch nội bộ.
2. Trạng thái hàng chờ và thời điểm lệnh được lấy ra xử lý.
3. Mã tham chiếu của thông điệp thanh toán, trạng thái gửi và phản hồi nhận được.
4. Báo cáo clearing/settlement của phiên.
5. Bút toán ghi nợ tài khoản nguồn và phí.
6. Tài khoản phải trả chuyển tiền đi hoặc tài khoản quyết toán.
7. Xác nhận của ngân hàng nhận và trạng thái ghi có người thụ hưởng nếu có.

Kết quả tra cứu có thể là:

- **Chưa nhận lệnh:** tiếp tục gửi cùng mã tham chiếu theo quy tắc retry của tuyến.
- **Đã nhận nhưng đang xử lý:** giữ trạng thái chờ, không tạo thông điệp mới có thể gây trùng.
- **Đã quyết toán:** cập nhật kết quả, đối chiếu bút toán và yêu cầu ngân hàng nhận xác nhận ghi có nếu cần.
- **Bị từ chối:** ghi nhận lý do, hoàn/giải phóng tiền theo trạng thái thực tế và quy tắc phí.
- **Chưa xác định:** chuyển tra soát, giữ liên kết với mã gốc và thông báo khách hàng rằng kết quả đang được xác minh.

Nếu tiền đã ghi nợ nguồn nhưng chưa có xác nhận quyết toán, khoản tiền phải được theo dõi trong nghĩa vụ chuyển tiền đi. Nếu tiền đã quyết toán nhưng ngân hàng nhận chưa ghi có, tra soát tại khâu phân bổ của ngân hàng nhận. Không tạo lệnh mới chỉ để thúc đẩy việc ghi có.

## 13. Tải cao, độ trễ và tính đúng của số dư

Gần giờ chốt, nhiều lệnh có thể dồn vào hàng chờ. Ngân hàng cần đặt mục tiêu độ trễ riêng cho tiếp nhận, xác thực, kiểm tra quyền/hạn mức, giữ tiền, xếp hàng, gửi phiên thanh toán, nhận kết quả và cập nhật trạng thái khách hàng. Theo dõi p95/p99 giúp phát hiện hàng chờ tăng nhanh, thời gian xử lý kéo dài hoặc kết quả thanh toán về chậm.

Các yêu cầu nghiệp vụ cần bảo đảm:

- Giờ chốt được cấu hình theo từng tuyến, đồng tiền, loại giao dịch và lịch ngày làm việc; không dùng một mốc chung cho mọi tuyến.
- Lệnh nhận sau giờ chốt phải được gắn ngày/phiên dự kiến và không được báo đã quyết toán.
- Hold phải được liên kết với đúng mã lệnh, có thời hạn và không bị nhân đôi khi khách hàng gửi lại.
- Kiểm tra số dư khả dụng và hạn mức phải nhất quán khi nhiều lệnh đến đồng thời, đặc biệt sát giờ chốt.
- Khi lệnh được ghi nợ, hold phải được tiêu thụ/đóng; không làm giảm số dư khả dụng hai lần.
- Khi lệnh bị từ chối hoặc hủy hợp lệ trước ghi nợ, hold và hạn mức phải được giải phóng đúng một lần.
- Một mã yêu cầu chỉ tạo một nghĩa vụ thanh toán; hai mã yêu cầu độc lập được xử lý riêng.
- Giao dịch đã gửi nhưng chưa rõ kết quả phải giữ trạng thái chờ và được đối soát theo mã thông điệp gốc.
- Số dư sổ cái, số dư khả dụng, khoản giữ, phí, hạn mức và tài khoản phải trả chuyển tiền đi phải khớp sau mỗi phiên và cuối ngày.

Ngân hàng cần có quy tắc ưu tiên xử lý hàng chờ, thời hạn tối đa một lệnh được giữ ở trạng thái chờ, cách thông báo nếu phiên bị gián đoạn và cơ chế giải phóng hold khi lệnh không còn đủ điều kiện. Không kéo dài hold vô thời hạn chỉ vì chưa nhận được phản hồi.

## 14. Đối soát cuối ngày qua hai ngày làm việc

### Cuối ngày D – Thứ Sáu 18/12

Ngân hàng A phải ghi nhận lệnh IBT-20261218-001 ở trạng thái đã tiếp nhận/chờ phiên kế tiếp, hold 20.010.000 VND còn hiệu lực, chưa ghi nợ sổ cái theo mô hình ca này và chưa có xác nhận quyết toán. Danh sách chờ phải lưu ngày tạo, giờ chốt đã qua, phiên kế tiếp, ngày dự kiến xử lý, thời hạn hold và đơn vị chịu trách nhiệm.

Ngân hàng không được đưa khoản này vào tổng giao dịch đã quyết toán của ngày D. Có thể báo cáo riêng số lệnh nhận sau giờ chốt và giá trị đang chờ xử lý.

### Trong ngày D+1 – Thứ Hai 21/12

Sau khi gửi lệnh và nhận kết quả, ngân hàng đối chiếu:

- Lệnh trong hàng chờ với thông điệp đã gửi.
- Thông điệp đã gửi với xác nhận clearing/settlement.
- Tiền gốc 20.000.000 VND với nghĩa vụ phải trả và tài khoản quyết toán.
- Tiền ghi nợ khách hàng 20.010.000 VND với phí 10.000 VND.
- Khoản giữ đã được tiêu thụ/đóng.
- Xác nhận ghi có 20.000.000 VND tại ngân hàng nhận hoặc trạng thái phân bổ/tra soát.

### Các chỉ tiêu tổng hợp

| Nhóm đối soát | Nội dung |
|---|---|
| Lệnh nhận | Số lượng và tổng giá trị lệnh theo ngày/giờ tiếp nhận |
| Lệnh qua giờ chốt | Số lệnh xếp phiên sau, tổng tiền gốc và tổng hold |
| Lệnh gửi đi | Số lượng, tổng giá trị, mã phiên và mã thông điệp |
| Lệnh quyết toán | Tổng tiền gốc đã quyết toán theo ngày giá trị/ngày settlement |
| Lệnh bị từ chối/trả về | Số lượng, lý do, số tiền hoàn và trạng thái hoàn phí |
| Sổ phụ nguồn | Tổng tiền ghi nợ, hold còn mở và hold đã giải phóng |
| Phí | Tổng phí tính, thu, miễn, giảm hoặc hoàn |
| Tài khoản thanh toán | Số tiền quyết toán ròng và chênh lệch chưa phân bổ |
| Ngân hàng nhận | Giao dịch đã ghi có, chờ phân bổ hoặc cần tra soát |
| Tồn đọng | Lệnh chưa rõ kết quả, tuổi tồn, người xử lý và hạn xử lý |

Một lệnh chỉ được chuyển sang trạng thái hoàn tất khi ngân hàng có đủ căn cứ theo tuyến: lệnh đã được chấp nhận, nghĩa vụ thanh toán đã được xử lý theo quy tắc, bút toán nguồn/phí phù hợp và trạng thái ghi có người thụ hưởng được xác nhận ở mức mà sản phẩm cam kết. Nếu sản phẩm chỉ cam kết gửi lệnh thành công mà không cam kết người nhận đã ghi có, thông báo phải phân biệt đúng phạm vi cam kết.

## 15. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Lệnh 20.000.000 VND gửi lúc 16:58, sau giờ chốt 16:55 nhưng trước giờ đóng kênh 17:00 | Ngân hàng tiếp nhận và xếp phiên kế tiếp theo chính sách; không báo đã quyết toán trong ngày D. |
| Tài khoản nguồn có 30.000.000 VND, phí 10.000 VND thu riêng | Giữ 20.010.000 VND; số dư sổ cái vẫn 30.000.000 VND; số dư khả dụng còn 9.990.000 VND. |
| Lệnh đang chờ qua cuối tuần | Giữ trạng thái chờ và hold theo thời hạn; hiển thị ngày xử lý dự kiến là phiên làm việc kế tiếp theo lịch. |
| Phiên ngày 21/12 nhận và xử lý lệnh | Ghi nợ nguồn 20.010.000 VND, đóng hold, ghi nhận nghĩa vụ thanh toán gốc 20.000.000 VND và phí 10.000 VND. |
| Hệ thống thanh toán xác nhận quyết toán | Xóa nghĩa vụ phải trả chuyển tiền đi và ghi giảm tài khoản quyết toán theo số tiền/phiên thực tế. |
| Ngân hàng B nhận tiền hợp lệ | Ghi có 20.000.000 VND vào tài khoản Bình theo quy tắc; số dư giả định tăng từ 5.000.000 lên 25.000.000 VND. |
| Lệnh bị từ chối trước khi ghi nợ | Giải phóng hold, trả hạn mức đã giữ và không thu phí chuyển tiền nếu sự kiện thu chưa phát sinh. |
| Lệnh bị trả về sau khi đã ghi nợ | Theo dõi khoản tiền hoàn; ghi có lại nguồn theo xác nhận thực tế và xử lý phí theo điều khoản. |
| Khách hàng gửi lại cùng mã sau timeout | Trả trạng thái lệnh gốc; không tạo hold, ghi nợ, thông điệp thanh toán hoặc phí lần hai. |
| Khách hàng tạo lệnh thứ hai với mã khác | Xét riêng quyền, số dư, hạn mức và phí; không coi là retry của lệnh đầu. |
| Hai lệnh đồng thời sát giờ chốt | Mỗi lệnh được gắn đúng phiên theo thời điểm tiếp nhận và quy tắc tuyến; số dư/hạn mức không bị sử dụng vượt. |
| Ngày làm việc kế tiếp là ngày nghỉ | Chuyển sang phiên tiếp theo theo lịch thực tế; thông báo ngày dự kiến mới và quản lý thời hạn hold. |
| Timeout sau khi gửi vào hệ thống thanh toán | Tra cứu mã thông điệp, clearing, settlement và bút toán trước khi retry; không tạo lệnh thay thế khi chưa rõ kết quả. |
| Đối soát cuối ngày | Lệnh, hold, tiền ghi nợ, phí, clearing, settlement, ghi có người nhận và tồn đọng khớp hoặc có chênh lệch được phân công xử lý. |

Một khoản chuyển liên ngân hàng đi qua thời điểm chuyển ngày được theo dõi đúng khi ngân hàng phân biệt được ngày nhận lệnh với ngày xử lý và ngày quyết toán, xác định đúng phiên theo giờ chốt, quản lý hold và hạn mức trong thời gian chờ, ghi nợ/ghi có theo đúng trạng thái thực tế và tra cứu được toàn bộ hành trình bằng mã tham chiếu. Khách hàng phải biết lệnh đang chờ, đã gửi, đã quyết toán hay người nhận đã được ghi có; ngân hàng không được đánh đồng các trạng thái này hoặc tạo giao dịch trùng khi retry.
