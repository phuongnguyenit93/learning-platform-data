# Rút tiền tại máy nhưng tiền mặt không được trả đủ

## 1. Bản chất nghiệp vụ và số tiền cần phân biệt

Khi khách hàng rút tiền tại ATM, số tiền khách hàng nhập, số tiền ngân hàng cấp phép, số tiền máy được lệnh nhả, số tiền máy thực sự đưa ra khe nhận tiền và số tiền khách hàng thực nhận có thể khác nhau. Sự cố xảy ra khi tài khoản hoặc hạn mức thẻ bị ghi nhận một khoản lớn hơn số tiền mặt khách hàng thực nhận, hoặc máy không trả đủ tiền nhưng giao dịch vẫn được thể hiện là thành công.

Để xử lý đúng, phải phân biệt ít nhất năm giá trị:

1. **Số tiền yêu cầu:** số tiền khách hàng nhập trên ATM, ví dụ 5.000.000 đồng.
2. **Số tiền được cấp phép:** số tiền issuer/host chấp thuận và có thể giữ chỗ hoặc ghi nhận tạm thời trên tài khoản/hạn mức.
3. **Số tiền được lệnh nhả:** số tiền ATM yêu cầu bộ phận dispenser xuất ra.
4. **Số tiền được đưa ra và khách thực nhận:** số tiền giấy bạc thực tế được máy trình ra và số tiền khách đã lấy; phần bị lỗi, bị giữ lại hoặc bị thu hồi phải tách riêng.
5. **Số tiền hạch toán cuối cùng:** số tiền ngân hàng ghi Nợ sau khi xử lý kết quả thực nhả, cộng phí hợp lệ nếu có.

Ví dụ khách yêu cầu rút 5.000.000 đồng, ATM chỉ đưa ra 3.000.000 đồng và thu hồi phần còn lại. Nếu ngân hàng ghi Nợ đủ 5.000.000 đồng thì có chênh lệch 2.000.000 đồng cần được xác minh và điều chỉnh. Không thể kết luận khách đã nhận đủ chỉ vì host trả mã chấp thuận hoặc màn hình ATM hiển thị giao dịch thành công.

Một giao dịch ATM có các lớp trạng thái khác nhau:

- **Cấp phép:** ngân hàng phát hành thẻ xác nhận thẻ, tài khoản, số dư và hạn mức cho phép giao dịch.
- **Điều khiển dispenser:** ATM nhận lệnh và điều khiển cassette nhả tiền.
- **Giao tiền:** tiền được trình ra khe, khách lấy tiền hoặc máy thu hồi tiền không được lấy.
- **Ghi sổ:** tài khoản tiền gửi hoặc hạn mức thẻ được ghi Nợ/giải phóng giữ chỗ theo kết quả.
- **Quyết toán:** ngân hàng thanh toán giữa ngân hàng phát hành, ngân hàng thanh toán/đơn vị quản lý ATM và các bên liên quan.

Các mốc này có thể cách nhau vài giây hoặc lâu hơn khi mạng/kênh gặp sự cố. Hồ sơ phải cho biết sự cố xảy ra ở mốc nào.

## 2. Các bên và trách nhiệm trong giao dịch ATM

| Bên | Vai trò nghiệp vụ |
|---|---|
| Chủ thẻ | Yêu cầu rút tiền và nhận tiền mặt |
| Ngân hàng phát hành thẻ (issuer) | Quản lý thẻ, tài khoản/hạn mức, xác thực và cấp phép, ghi sổ hoặc giải phóng khoản giữ |
| Ngân hàng thanh toán/đơn vị quản lý ATM (acquirer) | Tiếp nhận giao dịch từ ATM, định tuyến tới issuer và quản lý kết quả ATM |
| Đơn vị vận hành ATM | Bảo đảm máy, cassette, dispenser, cảm biến, nhật ký và tiền mặt hoạt động đúng |
| Mạng chuyển mạch/thẻ | Định tuyến thông điệp và hỗ trợ đối chiếu giữa các bên theo quy tắc mạng |
| Bộ phận tiếp quỹ | Nạp tiền, kiểm đếm và ghi nhận số tiền theo từng cassette |
| Bộ phận vận hành thanh toán/kế toán | Đối chiếu giao dịch, bút toán, tài khoản quyết toán và xử lý chênh lệch |
| Bộ phận tra soát/khiếu nại | Thu thập bằng chứng, phối hợp các bên và kết luận yêu cầu của khách hàng |

Nếu ATM thuộc chính ngân hàng phát hành thẻ, nhiều vai trò có thể nằm trong cùng một ngân hàng. Nếu khách rút tại ATM ngân hàng khác, issuer và acquirer có thể khác nhau; việc xác minh phải nối được dữ liệu của cả hai bên.

Ngân hàng phát hành chịu trách nhiệm giải thích biến động tài khoản/hạn mức của chủ thẻ và tiếp nhận yêu cầu tra soát theo quy định áp dụng. Đơn vị quản lý ATM cung cấp nhật ký máy, dữ liệu cassette và bằng chứng tiền thực nhả. Không thể kết luận chỉ dựa trên lời xác nhận của một bên khi dữ liệu giữa ATM, switch và host chưa khớp.

## 3. Hồ sơ giao dịch rút tiền và thông tin phải lưu

### 3.1. Hồ sơ thẻ và tài khoản

Thông tin cần tra cứu:

- CIF/chủ thẻ và trạng thái hồ sơ tại thời điểm giao dịch.
- Thẻ được sử dụng, trạng thái hiệu lực, ngày hết hạn và loại thẻ.
- Tài khoản thanh toán liên kết hoặc tài khoản thẻ tín dụng.
- Loại tiền tài khoản và loại tiền ATM trả.
- Trạng thái tài khoản, quyền ghi Nợ, phong tỏa hoặc hạn chế.
- Hạn mức rút mỗi lần, hạn mức ngày, hạn mức kênh và hạn mức tiền mặt.
- Số dư sổ cái, số dư khả dụng hoặc dư nợ/hạn mức khả dụng trước giao dịch.
- Các khoản giữ chỗ và giao dịch khác đang chờ xử lý.

Chỉ lưu số thẻ đã che hoặc token theo chính sách. Không ghi PIN, CVV, dữ liệu xác thực bí mật hoặc toàn bộ dữ liệu thẻ vào hồ sơ tra soát thông thường.

### 3.2. Định danh giao dịch

Một giao dịch cần liên kết được:

| Trường | Mục đích |
|---|---|
| Mã giao dịch nội bộ | Tra cứu trong hệ thống issuer/host |
| Mã tham chiếu ATM | Liên kết với nhật ký máy |
| STAN/RRN hoặc mã mạng tương đương | Đối chiếu thông điệp qua switch/mạng thẻ nếu có |
| Mã terminal/ATM ID | Xác định máy thực hiện |
| Mã ngân hàng quản lý ATM | Xác định đơn vị chịu trách nhiệm máy |
| Mã thẻ đã che/token | Xác định thẻ mà không lộ dữ liệu nhạy cảm |
| Tài khoản nguồn | Xác định tài khoản hoặc hạn mức bị ảnh hưởng |
| Số tiền yêu cầu | Số tiền khách nhập |
| Số tiền cấp phép | Số tiền issuer chấp thuận |
| Số tiền thực nhả/thực nhận | Số tiền được xác định từ kết quả dispenser và bằng chứng liên quan |
| Ngày giờ | Thời điểm theo ATM, switch, host và múi giờ |
| Mã phản hồi | Kết quả cấp phép, dispenser, reversal hoặc settlement |
| Trạng thái | Chờ, cấp phép, đã nhả, nhả một phần, thu hồi, đảo hoặc chưa rõ |

Không tìm giao dịch chỉ bằng số tiền và ngày vì một chủ thẻ có thể rút nhiều lần cùng số tiền trong cùng ngày.

### 3.3. Nhật ký ATM và dispenser

Đối với sự cố tiền mặt, dữ liệu quan trọng gồm:

- Electronic journal (EJ) hoặc nhật ký điện tử của ATM.
- Nhật ký giao dịch tại terminal và thông điệp gửi/nhận.
- Lệnh điều khiển dispenser và kết quả từng lần nhả.
- Số lượng tờ theo từng mệnh giá được lấy từ cassette.
- Số lượng tờ bị từ chối/reject hoặc trả lại cơ cấu.
- Số lượng tờ được trình ra khe nhận tiền.
- Số lượng tờ khách đã lấy nếu máy có cảm biến xác định.
- Số lượng tờ được thu hồi vào retract bin.
- Mã lỗi, cảnh báo kẹt tiền, lỗi cảm biến, cửa khe hoặc cassette.
- Bộ đếm trước/sau giao dịch và lần nạp/rút tiền của cassette.

Nhật ký cần được liên kết với mã giao dịch và terminal. Nếu máy có nhiều lệnh nhả trong một giao dịch, phải lưu từng lần và tổng số tiền tương ứng.

### 3.4. Bằng chứng từ hệ thống ngân hàng

Tra cứu:

- Yêu cầu cấp phép và phản hồi issuer.
- Thời điểm giữ chỗ hoặc ghi Nợ.
- Bút toán chính và bút toán phí.
- Giao dịch reversal/void/adjustment nếu có.
- Thông điệp ATM/acquirer gửi về sau khi dispenser hoàn tất.
- Bản ghi switch và kết quả settlement.
- Các lần retry và phản hồi tương ứng.
- Số dư sổ cái, số dư khả dụng hoặc hạn mức trước/sau.

Thông điệp cấp phép chỉ chứng minh ngân hàng đã chấp thuận số tiền yêu cầu theo điều kiện tại thời điểm đó. Nó không tự chứng minh máy đã nhả đủ tiền hoặc khách đã lấy đủ tiền.

## 4. Vòng đời nghiệp vụ của một lần rút ATM

### 4.1. Khởi tạo và xác thực

Khách đưa thẻ vào ATM, xác thực theo phương thức được hỗ trợ và chọn tài khoản, loại tiền, số tiền rút. ATM kiểm tra các điều kiện cục bộ như trạng thái máy, tiền mặt sẵn có theo mệnh giá và giới hạn giao dịch.

### 4.2. Cấp phép

ATM gửi yêu cầu qua acquirer/switch tới issuer. Issuer kiểm tra:

- Thẻ có hiệu lực và không bị khóa.
- PIN/xác thực hợp lệ.
- Tài khoản liên kết có thể ghi Nợ.
- Số dư khả dụng hoặc hạn mức còn đủ.
- Số tiền nằm trong hạn mức mỗi lần/ngày/kênh.
- Giao dịch không bị chặn bởi kiểm soát rủi ro hoặc quy tắc thẻ.

Nếu được chấp thuận, issuer trả kết quả và có thể giữ chỗ hoặc ghi nhận tạm thời số tiền theo mô hình hạch toán. Nếu bị từ chối, ATM không được tiếp tục nhả tiền.

### 4.3. Điều khiển nhả tiền

ATM gửi lệnh tới dispenser. Dispenser lấy tờ từ một hoặc nhiều cassette theo cấu hình mệnh giá. Máy có thể:

- Nhả đủ số tiền.
- Nhả một phần do thiếu tờ, lỗi cassette hoặc kẹt cơ cấu.
- Không nhả được tờ nào.
- Nhả tiền ra khe nhưng khách không lấy.
- Thu hồi một phần hoặc toàn bộ tiền đã trình ra.

Phải phân biệt số tiền máy được lệnh nhả với số tiền thực tế rời khỏi ATM và đến tay khách hàng.

### 4.4. Hoàn tất hoặc báo kết quả dispenser

Sau khi dispenser xử lý, ATM tạo kết quả giao dịch gồm số tiền thực nhả, trạng thái lỗi, số tiền bị reject/retract nếu có và trạng thái khách đã lấy tiền nếu máy hỗ trợ cảm biến.

Kết quả này được gửi về acquirer/switch và issuer để hoàn tất số tiền ghi Nợ hoặc phát sinh reversal phần không được giao. Nếu phản hồi bị mất, trạng thái có thể chưa rõ dù ATM đã nhả tiền.

### 4.5. Ghi sổ và quyết toán

Issuer đối chiếu số tiền được cấp phép với kết quả hoàn tất. Tùy mô hình:

- Khoản giữ được chuyển thành Ghi Nợ theo số tiền thực giao.
- Phần không nhả được được giải phóng hoặc đảo.
- Phí được thu theo biểu phí và quy tắc của giao dịch thành công/không thành công.
- Giao dịch liên ngân hàng được đưa vào clearing/settlement giữa issuer và acquirer.

Không Ghi Nợ lần hai khi nhận thông điệp hoàn tất nếu số tiền đã được ghi sổ trước đó. Cũng không giải phóng toàn bộ khoản giữ nếu máy đã giao một phần tiền.

## 5. Trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Đã tiếp nhận yêu cầu | ATM nhận yêu cầu rút | Chưa kết luận được cấp phép |
| Đang cấp phép | Chờ issuer phản hồi | Theo dõi timeout và trạng thái host |
| Đã cấp phép/đang giữ tiền | Issuer chấp thuận số tiền yêu cầu | Chưa chứng minh đã nhả tiền |
| Đang nhả tiền | Dispenser đang xử lý | Chờ kết quả thực nhả |
| Đã nhả đủ | Máy xác nhận nhả đủ theo dữ liệu dispenser | Đối chiếu trạng thái khách lấy tiền và ghi sổ |
| Nhả một phần | Máy nhả thấp hơn số tiền yêu cầu | Ghi nhận phần thực giao và xử lý phần thiếu |
| Không nhả tiền | Dispenser không đưa tiền ra khe | Kiểm tra bút toán và reversal |
| Đã trình tiền, chờ khách lấy | Tiền ở khe nhận | Chưa biết khách đã lấy hay máy sẽ thu hồi |
| Đã thu hồi tiền | Tiền không được lấy đã quay về retract bin | Xác định số tiền khách thực nhận và đảo phần tương ứng |
| Đang đảo/đang điều chỉnh | Ngân hàng xử lý phần tiền không giao | Theo dõi bút toán và trạng thái |
| Chưa rõ kết quả | Timeout hoặc bằng chứng chưa thống nhất | Tra cứu trước khi retry, hoàn tiền hoặc kết luận |
| Đã ghi sổ một phần | Số tiền ghi Nợ đã điều chỉnh theo phần thực giao | Kiểm tra phí và số dư |
| Đã quyết toán | Nghĩa vụ giữa issuer/acquirer được quyết toán | Không đồng nghĩa luôn có xác nhận khách đã lấy tiền |

Màn hình khách hàng có thể dùng trạng thái rút gọn, nhưng hồ sơ nội bộ phải giữ đủ chi tiết để phân biệt cấp phép, dispenser, cash retract, ghi sổ và quyết toán.

## 6. Phân biệt tiền được trình ra, tiền khách lấy và tiền bị thu hồi

Đây là điểm quyết định số tiền khách thực nhận:

- **Dispensed:** tờ tiền đã được dispenser xuất khỏi cassette.
- **Presented:** tiền đã được trình ra khe nhận cho khách.
- **Taken:** cảm biến hoặc dữ liệu thiết bị xác nhận khách đã lấy tiền.
- **Retracted:** tiền không được lấy và được máy thu hồi vào ngăn riêng.
- **Rejected:** tờ tiền bị cơ cấu từ chối, không được giao cho khách.

Không phải mọi ATM đều cung cấp mức chi tiết giống nhau. Nếu chỉ có dữ liệu “dispensed” mà không có dữ liệu “taken/retracted”, ngân hàng phải nêu giới hạn bằng chứng và dùng nhật ký, bộ đếm, kiểm đếm vật lý cùng dữ liệu liên quan để kết luận.

### 6.1. Tiền bị reject

Tờ bị reject thường không được đưa tới khách. Cần xác định tờ đó:

- Được trả lại cassette.
- Được đưa vào reject bin.
- Bị giữ trong cơ cấu do lỗi.

Không tính tờ reject vào số tiền khách đã nhận. Bộ đếm cassette và reject bin phải được đối chiếu để tránh coi cùng một tờ vừa bị trừ khỏi cassette vừa bị mất khỏi tồn máy.

### 6.2. Tiền bị retract

Nếu máy đã trình tiền nhưng khách không lấy trong thời gian cho phép, máy có thể thu hồi tiền vào retract bin. Khi có bằng chứng retract thành công và không có dấu hiệu khách đã lấy tiền, số tiền đó thường không được coi là đã giao cho khách; phần ghi Nợ tương ứng cần được đảo/điều chỉnh theo quy trình.

Nếu chỉ một phần tiền bị thu hồi, phải tính số tiền khách đã lấy và số tiền được thu hồi riêng. Không đảo cả giao dịch khi khách đã lấy một phần tiền.

### 6.3. Tiền được trình ra nhưng trạng thái lấy tiền không rõ

Nếu cảm biến lấy tiền lỗi hoặc nhật ký không đầy đủ, không tự kết luận khách đã nhận đủ. Phải tra cứu:

- Số tiền trình ra.
- Trạng thái cảm biến khe nhận.
- Bản ghi retract.
- Bộ đếm cassette và retract bin.
- Camera nếu quy trình và quyền truy cập cho phép.
- Biên bản kiểm đếm và dữ liệu từ đơn vị vận hành ATM.

Camera chỉ là nguồn bổ trợ; phải tuân thủ quy định bảo mật và lưu trữ hình ảnh.

## 7. Các nguyên nhân rút tiền không đủ

### 7.1. Thiếu tiền hoặc sai cơ cấu mệnh giá

ATM có thể không còn đủ tờ ở một cassette, một mệnh giá bị khóa hoặc cấu hình nhả tiền không thể tạo đúng số tiền yêu cầu. Máy có thể nhả một phần rồi dừng hoặc từ chối toàn bộ.

Ngân hàng cần kiểm tra số dư cassette theo từng mệnh giá tại thời điểm giao dịch, không chỉ tổng số tiền ATM còn lại. Máy có thể còn 20 triệu đồng nhưng không đủ cơ cấu mệnh giá để trả một yêu cầu cụ thể.

### 7.2. Kẹt tiền hoặc lỗi dispenser

Tờ tiền có thể bị kẹt, kéo đôi, lệch đường dẫn hoặc bị cảm biến phát hiện bất thường. Máy có thể dừng sau khi một phần tiền đã được xuất. Nhật ký cần chỉ ra mệnh giá, số tờ và bước lỗi nếu thiết bị hỗ trợ.

### 7.3. Mất điện hoặc mất kết nối sau cấp phép

Issuer đã chấp thuận nhưng ATM mất điện hoặc mất kết nối trước khi gửi kết quả dispenser. Khi đó:

- Host có thể đang giữ hoặc đã Ghi Nợ số tiền yêu cầu.
- ATM có thể đã nhả đủ, nhả một phần hoặc chưa nhả.
- Switch có thể chưa nhận được thông điệp hoàn tất.

Đây là trạng thái chưa rõ, không được tự động coi là giao dịch thất bại hoặc thành công. Cần lấy nhật ký ATM sau khi khôi phục và đối chiếu với host.

### 7.4. Tiền được trình ra nhưng khách không lấy

Khách có thể rời máy, không lấy tiền trong thời gian quy định hoặc không nhận ra tiền đã được trình. Máy có thể thu hồi tiền. Cần phân biệt trường hợp này với dispenser không nhả tiền.

### 7.5. Máy nhả thiếu nhưng báo đủ

Có thể có lỗi cảm biến, lỗi đếm tờ hoặc lỗi truyền dữ liệu khiến trạng thái host không phản ánh lượng tiền thực tế. Khi đó cần so sánh:

- Số tiền lệnh.
- Số tờ dispenser báo.
- Bộ đếm cassette.
- Số tờ trong reject/retract bin.
- Kiểm đếm tiền thực tế.
- Thông điệp hoàn tất gửi về host.

Không chỉ dựa vào mã phản hồi “approved” hoặc “completed” nếu bằng chứng thiết bị và kiểm đếm có sai lệch.

## 8. Tác động đến số dư và hạn mức thẻ

### 8.1. Tài khoản ghi Nợ

Với thẻ ghi nợ, tài khoản nguồn thường là tài khoản thanh toán liên kết. Cần phân biệt:

- Số dư sổ cái.
- Số dư khả dụng.
- Khoản giữ chỗ cho giao dịch ATM.
- Số tiền ghi Nợ cuối cùng.
- Phí rút tiền/thuế nếu có.

Nếu ngân hàng giữ chỗ khi cấp phép, số dư sổ cái chưa giảm nhưng số dư khả dụng giảm. Khi giao dịch hoàn tất, khoản giữ được chuyển thành ghi Nợ theo số tiền thực giao và phí hợp lệ. Phần không giao được giải phóng hoặc đảo.

### 8.2. Thẻ tín dụng hoặc thẻ có hạn mức tiền mặt

Nếu rút tiền từ thẻ tín dụng, khoản rút có thể làm tăng dư nợ thẻ hoặc sử dụng hạn mức ứng tiền mặt. Phí rút tiền, lãi ứng tiền mặt và thời điểm tính lãi phụ thuộc hợp đồng thẻ.

Không mô tả mọi giao dịch ATM là ghi Nợ tài khoản tiền gửi. Hồ sơ phải xác định loại thẻ và tài khoản/hạn mức thực sự bị ảnh hưởng.

### 8.3. Hạn mức

Ngân hàng có thể kiểm tra:

- Hạn mức mỗi lần rút.
- Hạn mức tổng ngày.
- Hạn mức theo kênh ATM.
- Hạn mức theo loại thẻ/tài khoản.
- Hạn mức tiền mặt trên thẻ tín dụng.
- Hạn mức ngoại tệ hoặc rút tiền ở nước ngoài.

Phải xác định hạn mức được tiêu thụ tại thời điểm cấp phép hay theo số tiền thực tế hoàn tất. Nếu giao dịch nhả một phần, phần không giao phải được giải phóng khỏi hạn mức theo quy tắc sản phẩm. Không trừ hạn mức hai lần khi nhận thông điệp hoàn tất hoặc retry.

### 8.4. Giao dịch ngoại tệ

Nếu khách rút ngoại tệ hoặc rút tại ATM ở nước ngoài, cần lưu:

- Số tiền và loại tiền khách yêu cầu.
- Số tiền và loại tiền ATM thực trả.
- Tỷ giá chuyển đổi áp dụng.
- Phí ngân hàng phát hành, phí ATM/acquirer và thuế.
- Số tiền quy đổi ghi Nợ tài khoản/hạn mức.

Nếu tiền mặt thực nhận thấp hơn số tiền yêu cầu, trước hết xác định chênh lệch là do thiếu tiền mặt, phí hay quy đổi. Không lấy chênh lệch VND và ngoại tệ để kết luận số tiền ATM đã nhả thiếu.

## 9. Cách tính số tiền cần ghi Nợ hoặc đảo

### 9.1. Quy tắc tổng quát

Với giao dịch rút tiền đơn giản:

~~~text
Số tiền rút thực được công nhận
= số tiền khách thực nhận theo bằng chứng

Số tiền ghi Nợ cuối
= số tiền rút thực được công nhận
  + phí/thuế hợp lệ theo biểu phí

Số tiền cần giải phóng/đảo
= số tiền đã giữ hoặc đã ghi Nợ
  - số tiền rút thực được công nhận
  - các khoản phí hợp lệ đã được giữ/ghi nhận
~~~

Phải tính riêng tiền gốc và phí. Nếu phí chỉ được thu khi rút thành công, giao dịch không nhả tiền có thể không phát sinh phí rút; nếu biểu phí quy định một khoản phí xử lý khác, phải thể hiện riêng và có căn cứ.

### 9.2. Ví dụ rút 5 triệu nhưng chỉ nhận 3 triệu

Giả định:

- Số dư sổ cái trước giao dịch: 20.000.000 đồng.
- Không có khoản giữ khác.
- Khách yêu cầu: 5.000.000 đồng.
- Phí rút tiền theo biểu phí: 5.500 đồng, giả định thu một lần khi có tiền được giao.
- ATM trình và khách lấy được: 3.000.000 đồng.
- Phần 2.000.000 đồng còn lại không nhả được hoặc đã được thu hồi.

Khi cấp phép và giữ toàn bộ tiền cùng phí:

~~~text
Khoản giữ = 5.000.000 + 5.500
          = 5.005.500 đồng

Số dư sổ cái vẫn là 20.000.000 đồng
Số dư khả dụng = 20.000.000 - 5.005.500
               = 14.994.500 đồng
~~~

Khi xác nhận khách chỉ nhận 3.000.000 đồng:

~~~text
Ghi Nợ cuối = 3.000.000 + 5.500
            = 3.005.500 đồng

Phần giữ cần giải phóng = 5.005.500 - 3.005.500
                        = 2.000.000 đồng

Số dư sổ cái sau ghi Nợ = 20.000.000 - 3.005.500
                        = 16.994.500 đồng
~~~

Số dư khả dụng sau khi khoản giữ được tất toán và không còn khoản giữ khác cũng là 16.994.500 đồng.

Nếu chính sách quy định không thu phí khi giao dịch bị lỗi hoặc nhả một phần, cần thay khoản phí bằng số thực tế theo biểu phí; không mặc định thu đủ 5.500 đồng.

### 9.3. Trường hợp đã Ghi Nợ đủ 5 triệu

Nếu host đã ghi Nợ 5.005.500 đồng ngay sau cấp phép, sau khi xác nhận khách chỉ nhận 3.000.000 đồng, ngân hàng cần đảo/ghi Có lại 2.000.000 đồng nếu phí 5.500 đồng vẫn hợp lệ:

~~~text
Nợ  Tài khoản điều chỉnh/hoàn giao dịch ATM    2.000.000
Có  Tiền gửi khách hàng                         2.000.000
~~~

Tên tài khoản kế toán phụ thuộc sơ đồ tài khoản. Bút toán phải liên kết với giao dịch gốc và mã tra soát. Không đảo toàn bộ 5.005.500 đồng nếu khách đã nhận 3.000.000 đồng và phí vẫn được thu theo điều khoản.

### 9.4. Không nhả tiền

Nếu khách không nhận được tờ nào và bằng chứng xác nhận không nhả/retract toàn bộ:

- Số tiền rút thực được công nhận bằng 0.
- Giải phóng toàn bộ khoản giữ hoặc đảo toàn bộ tiền gốc đã ghi Nợ.
- Phí được xử lý theo biểu phí và quy tắc giao dịch thất bại.
- Không để khoản giữ treo sau khi đã xác minh máy không giao tiền.

## 10. Bằng chứng cần thu thập khi khách khiếu nại

### 10.1. Thông tin từ khách hàng

Tiếp nhận:

- Thời điểm và địa điểm ATM.
- Mã ATM/địa chỉ máy nếu khách biết.
- Số tiền khách yêu cầu.
- Số tiền khách thực nhận theo lời khai.
- Tài khoản/thẻ sử dụng đã được che theo quy định.
- Biên nhận ATM nếu có.
- Ảnh chụp sao kê hoặc thông báo biến động số dư.
- Mô tả: không nhả tiền, nhả thiếu, tiền bị máy thu hồi hay máy báo lỗi.
- Số điện thoại liên hệ và xác nhận người yêu cầu có quyền tra soát.

Không yêu cầu khách cung cấp PIN, CVV hoặc toàn bộ số thẻ. Nếu khách không có biên nhận, ngân hàng vẫn có thể tra cứu theo thời gian, ATM, thẻ và số tiền.

### 10.2. Bằng chứng nội bộ issuer

Thu thập:

- Hồ sơ thẻ và tài khoản liên kết.
- Yêu cầu cấp phép và phản hồi.
- Số tiền giữ/ghi Nợ và phí.
- Bút toán reversal/adjustment.
- Số dư trước/sau và hạn mức trước/sau.
- Mã giao dịch, STAN/RRN hoặc mã tham chiếu.
- Nhật ký retry và timeout.
- Kết quả clearing/settlement.

### 10.3. Bằng chứng từ đơn vị quản lý ATM

Yêu cầu:

- Electronic journal đúng terminal và khoảng thời gian.
- Nhật ký dispenser từng lệnh nhả.
- Số lượng/mệnh giá tờ được lấy từ cassette.
- Số tờ được trình ra, taken, rejected và retracted nếu máy có dữ liệu.
- Bộ đếm cassette trước/sau giao dịch.
- Bộ đếm reject/retract bin.
- Mã lỗi và cảnh báo thiết bị.
- Biên bản tiếp quỹ/kiểm đếm tiền gần thời điểm giao dịch.
- Bằng chứng camera nếu được phép và cần thiết.

Nếu ATM thuộc ngân hàng khác, issuer phải gửi yêu cầu qua kênh tra soát liên ngân hàng/thẻ và theo dõi mã yêu cầu, thời hạn, phản hồi. Không kết luận chỉ từ số liệu tồn tiền cuối ngày nếu không thể liên kết với giao dịch cụ thể.

## 11. Đối chiếu tiền trong ATM

### 11.1. Đối chiếu theo cassette

Mỗi cassette có mệnh giá và số lượng tờ riêng. Ví dụ:

| Cassette | Mệnh giá | Số tờ đầu kỳ | Nạp thêm | Số tờ xuất theo dispenser | Số tờ cuối kỳ theo đếm |
|---|---:|---:|---:|---:|---:|
| C1 | 500.000 | 400 | 0 | 8 | 392 |
| C2 | 200.000 | 300 | 0 | 0 | 300 |
| C3 | 100.000 | 500 | 0 | 0 | 500 |

Trong ví dụ, dispenser báo xuất 8 tờ 500.000 đồng, tổng 4.000.000 đồng. Nếu khách chỉ nhận 3.000.000 đồng, phải tìm bằng chứng 2 tờ 500.000 đồng còn lại bị reject/retract hoặc không được giao. Không thể chỉ dựa vào tổng tiền ATM cuối ngày.

### 11.2. Đối chiếu tổng tiền mặt

Ở mức tổng quát:

~~~text
Tiền mặt vật lý cuối kỳ
= tiền mặt vật lý đầu kỳ
  + tiền nạp vào ATM
  - tiền thực sự rời ATM đến khách hàng
  - tiền được lấy ra khỏi ATM khi kiểm quỹ/thu hồi
  +/- điều chỉnh có chứng từ
~~~

Tiền được thu hồi vào retract bin vẫn còn trong ATM nhưng nằm ở ngăn riêng; đó là chuyển vị trí vật lý bên trong máy, không phải tiền đã giao cho khách. Vì vậy phải đối chiếu riêng cassette, reject bin và retract bin, không cộng trừ một khoản hai lần.

### 11.3. Tiền reject và retract

Tờ reject có thể quay về cassette hoặc nằm trong ngăn reject. Tờ retract được thu từ khe nhận về ngăn retract. Biên bản kiểm quỹ phải xác định:

- Số tờ từng mệnh giá trong cassette.
- Số tờ reject.
- Số tờ retract.
- Tiền bị giữ trong đường dẫn hoặc vùng lỗi.
- Số tờ đã được lấy ra khỏi máy.

Không coi toàn bộ số tiền giảm khỏi cassette là tiền khách đã nhận. Một phần có thể đã nằm trong reject/retract bin.

### 11.4. Kiểm đếm và chênh lệch tồn máy

Nếu tổng tiền thực tế khác số liệu dự kiến:

- Kiểm tra các giao dịch rút tiền trong cùng khoảng thời gian.
- Đối chiếu mọi lần nhả, reject, retract và giao dịch chưa rõ.
- Kiểm tra tiếp quỹ, lấy tiền, đổi cassette và kiểm kê.
- Xác định giao dịch nào có chênh lệch cụ thể.
- Lập biên bản và phê duyệt điều chỉnh theo thẩm quyền.

Không phân bổ chênh lệch tiền mặt chung cho một khách hàng nếu chưa có bằng chứng liên kết với giao dịch của họ.

## 12. Bút toán theo các mô hình hạch toán

### 12.1. Mô hình giữ chỗ rồi ghi Nợ cuối

Khi cấp phép:

- Ghi nhận khoản giữ trên số dư khả dụng.
- Số dư sổ cái chưa thay đổi.
- Hạn mức giao dịch có thể bị dành theo chính sách.

Khi xác nhận số tiền thực giao, khoản giữ được chuyển thành bút toán ghi Nợ đúng số tiền thực giao và phí hợp lệ. Phần còn lại được giải phóng.

### 12.2. Mô hình ghi Nợ ngay sau cấp phép

Một số mô hình ghi Nợ tài khoản khách hàng sớm và dùng tài khoản chờ/clearing để phản ánh nghĩa vụ:

~~~text
Nợ  Tiền gửi khách hàng - tài khoản nguồn
Có  Tài khoản giao dịch ATM chờ quyết toán
~~~

Khi có kết quả dispenser:

- Nếu nhả đủ, chuyển khoản chờ sang nghĩa vụ thanh toán với acquirer.
- Nếu nhả một phần, điều chỉnh phần không giao về tài khoản khách hàng hoặc tài khoản phải trả theo quy trình.
- Nếu không nhả tiền, đảo phần gốc tương ứng.

Không Ghi Nợ khách hàng lần hai khi hoàn tất clearing.

### 12.3. Giao dịch tại ATM cùng ngân hàng

Nếu issuer và đơn vị quản lý ATM là cùng ngân hàng, giao dịch vẫn cần đối chiếu tài khoản khách hàng với tài khoản tiền mặt/ATM và sổ vận hành ATM. Bút toán tổng quát:

~~~text
Nợ  Tiền gửi khách hàng
Có  Tiền mặt tại ATM/tài khoản kiểm soát ATM
~~~

Số tiền ghi Nợ phải là số tiền khách thực nhận được công nhận, cộng phí hợp lệ; các tài khoản chi tiết phụ thuộc sơ đồ kế toán.

### 12.4. Giao dịch tại ATM ngân hàng khác

Với giao dịch liên ngân hàng, issuer có thể ghi Nợ chủ thẻ và ghi nhận khoản phải trả/clearing với acquirer:

~~~text
Nợ  Tiền gửi khách hàng hoặc dư nợ thẻ
Có  Phải trả ngân hàng thanh toán/clearing ATM
~~~

Khi quyết toán:

~~~text
Nợ  Phải trả ngân hàng thanh toán/clearing ATM
Có  Tài khoản thanh toán tại ngân hàng/đơn vị quyết toán
~~~

Nếu giao dịch bị điều chỉnh sau đó, phải liên kết bút toán hoàn/điều chỉnh với mã giao dịch gốc và đối chiếu với acquirer. Không tạo một khoản thanh toán thứ hai để sửa khoản đầu tiên.

### 12.5. Phí rút tiền

Phí có thể gồm phí issuer, phí sử dụng ATM ngoài hệ thống, phí ứng tiền mặt và thuế. Cần xác định:

- Bên thu phí.
- Thời điểm thu.
- Phí tính theo lần hay theo tỷ lệ.
- Phí có thu khi giao dịch nhả một phần/không nhả không.
- Phí ATM do acquirer thông báo có trùng với phí issuer không.
- Cách hoàn phí nếu giao dịch bị điều chỉnh.

Không gộp phí vào tiền mặt thực nhận. Nếu khách rút 3.000.000 đồng và phí 5.500 đồng, tiền mặt khách nhận vẫn là 3.000.000 đồng; tổng Ghi Nợ là 3.005.500 đồng nếu phí hợp lệ.

## 13. Phân biệt retry một giao dịch với hai lần rút hợp lệ

### 13.1. Một yêu cầu rút tiền được gửi lại

Khách chọn rút 2.000.000 đồng. ATM gửi yêu cầu cấp phép nhưng không nhận được phản hồi do timeout. ATM hoặc switch truyền lại cùng yêu cầu với mã tham chiếu/trace theo quy tắc của mạng.

Đây là retry cùng giao dịch nếu cùng chỉ thị và cùng mã định danh giao dịch:

- Issuer trả trạng thái của yêu cầu gốc.
- Không tạo thêm một khoản giữ hoặc ghi Nợ mới.
- ATM không được nhả tiền lần hai chỉ vì thông điệp được gửi lại.
- Nếu kết quả dispenser của giao dịch gốc đã có, dùng kết quả đó.
- Nếu trạng thái vật lý chưa rõ, không phát lệnh nhả mới cho đến khi tra cứu.

Nếu cùng mã tham chiếu được gửi lại nhưng số tiền hoặc tài khoản khác, phải từ chối xung đột và đưa vào tra soát.

### 13.2. Hai lần rút độc lập

Khách hàng rút 2.000.000 đồng, lấy tiền, kết thúc phiên ATM; sau đó bắt đầu phiên mới và rút thêm 2.000.000 đồng. Hai lần có mã giao dịch riêng, hai chuỗi xác thực/cấp phép và hai kết quả dispenser riêng.

Đây là hai giao dịch hợp lệ nếu thẻ, số dư và hạn mức cho phép. Hai dòng Ghi Nợ cùng số tiền trong một ngày không tự động là giao dịch trùng.

### 13.3. Bảng phân biệt

| Tiêu chí | Retry cùng giao dịch | Hai lần rút hợp lệ |
|---|---|---|
| Chỉ thị khách hàng | Một lần rút | Hai lần rút riêng |
| Phiên ATM | Cùng phiên/yêu cầu gốc | Hai phiên hoặc hai thao tác riêng biệt |
| Mã tham chiếu | Cùng mã theo quy tắc | Mã riêng cho từng lần |
| Cấp phép | Một kết quả gốc được truy vấn/gửi lại | Hai lần cấp phép riêng |
| Dispenser | Một lần thực hiện vật lý cho giao dịch gốc | Hai lần nhả tiền riêng |
| Bút toán | Một hiệu ứng tài chính | Hai hiệu ứng tài chính |
| Xử lý | Trả trạng thái gốc, không nhả/ghi Nợ thêm | Đối chiếu từng giao dịch |

### 13.4. Cùng một mã nhưng máy có thể đã nhả tiền

Nếu ATM đã nhả tiền nhưng thông điệp hoàn tất bị mất, retry ở tầng truyền tin không được kích hoạt nhả tiền lần nữa. Cần tra cứu nhật ký dispenser và mã giao dịch gốc. Nếu có hai lần nhả vật lý cùng một mã do lỗi thiết bị, phải ghi nhận sự cố dispenser và xác định tiền thực giao; không xử lý như hai giao dịch hợp lệ chỉ vì có hai lần thay đổi tồn cassette.

### 13.5. Hai giao dịch khác mã nhưng chỉ có một lần nhả

Nếu host có hai lần cấp phép/ghi Nợ nhưng nhật ký ATM chỉ có một lần nhả, đây là dấu hiệu ghi nhận trùng hoặc một giao dịch chưa hoàn tất. Cần xác minh từng mã và reversal tương ứng. Không tự động đảo giao dịch thứ hai nếu chưa xác định nó không có lần nhả riêng ở ATM khác hoặc một terminal khác.

## 14. Xử lý các tình huống ngoại lệ

| Tình huống | Bằng chứng chính | Quy tắc xử lý |
|---|---|---|
| ATM không nhả tiền, tài khoản bị Ghi Nợ | EJ, dispenser journal, bộ đếm cassette, host posting | Xác minh không có tiền giao; giải phóng/đảo tiền gốc và xử lý phí |
| ATM nhả thiếu | Số tờ theo mệnh giá, reject/retract, kiểm đếm | Ghi Nợ theo tiền thực nhận; đảo phần thiếu |
| Tiền trình ra nhưng khách không lấy | Cảm biến khe, retract log, retract bin | Đảo phần được thu hồi sau khi xác minh |
| Khách lấy một phần, máy thu hồi phần còn lại | Taken/retract counters, EJ | Giữ Ghi Nợ phần khách đã lấy; đảo phần thu hồi |
| Mất kết nối sau cấp phép | Host, switch, EJ, dispenser log | Giữ trạng thái chưa rõ; không retry nhả tiền |
| Mất điện khi dispenser đang chạy | Nhật ký lỗi, bộ đếm, kiểm đếm cassette | Đối chiếu vật lý trước khi kết luận |
| Dispenser báo đủ nhưng khách phản ánh thiếu | EJ, cảm biến, camera/kiểm đếm theo quyền | Mở tra soát; không bác khiếu nại chỉ bằng mã approved |
| Bộ đếm cassette lệch | Kiểm quỹ, tiếp quỹ, log nhả/retract | Điều tra toàn bộ giao dịch trong khoảng lệch |
| Host ghi Nợ hai lần | Hai bút toán, mã tham chiếu, nhật ký retry | Xác định một hay hai chỉ thị; đảo đúng bút toán thừa |
| ATM ngân hàng khác | Dữ liệu issuer, acquirer, switch và terminal | Gửi tra soát theo mạng/kênh; theo dõi phản hồi |
| Phí bị thu khi không nhả tiền | Biểu phí, bút toán phí, kết quả dispenser | Hoàn phí nếu quy tắc không cho thu trong trường hợp đó |
| Giao dịch ngoại tệ | Số tiền ATM, tỷ giá, phí, dữ liệu ghi Nợ | Tách thiếu tiền mặt với chênh lệch quy đổi |
| Một khoản giữ chỗ tồn lâu | Host hold, trạng thái ATM và reversal | Tra cứu giao dịch gốc, giải phóng theo quy trình và SLA |
| Hai lần rút cùng số tiền | Mã tham chiếu, hai phiên ATM, hai dispenser record | Chỉ coi là hai giao dịch nếu có hai chỉ thị và hai lần nhả riêng |

## 15. Quy trình tiếp nhận và giải quyết khiếu nại

### 15.1. Tiếp nhận yêu cầu

Ghi nhận:

- Chủ thẻ/người được ủy quyền.
- Thời điểm và địa điểm ATM.
- Số tiền yêu cầu và số tiền khách cho biết đã nhận.
- Số tiền bị ghi Nợ trên sao kê.
- Mã giao dịch/biên nhận nếu có.
- Loại sự cố: không nhả, nhả thiếu, thu hồi tiền, ghi Nợ trùng hoặc chưa rõ.
- Kết quả khách hàng yêu cầu: hoàn phần thiếu, hoàn toàn bộ, giải thích phí hoặc xác nhận trạng thái.

### 15.2. Xác minh giao dịch tại issuer

Kiểm tra:

- Thẻ và tài khoản liên kết.
- Yêu cầu cấp phép và phản hồi.
- Hạn mức/số dư trước giao dịch.
- Khoản giữ hoặc bút toán Ghi Nợ.
- Phí.
- Reversal/adjustment.
- Mã tham chiếu và nhật ký retry.

### 15.3. Yêu cầu dữ liệu ATM

Nếu máy thuộc ngân hàng khác, gửi yêu cầu tra soát có mã giao dịch, terminal, thời gian, số tiền và nội dung khiếu nại. Yêu cầu nhật ký dispenser, kết quả nhả, reject/retract, bộ đếm và biên bản kiểm quỹ theo quy tắc mạng.

Nếu máy thuộc cùng ngân hàng, chuyển yêu cầu tới bộ phận vận hành ATM/tiếp quỹ để lấy dữ liệu gốc; không chỉ dựa vào dữ liệu hiển thị của hệ thống khách hàng.

### 15.4. Đối chiếu và xác định số tiền

Tính:

~~~text
Chênh lệch cần xử lý
= số tiền đã giữ/đã Ghi Nợ cho phần gốc
  - số tiền khách thực nhận được công nhận
  - phần phí hợp lệ
~~~

Nếu kết quả dương, đây là phần cần giải phóng/đảo sau khi xác minh. Nếu kết quả âm, cần kiểm tra dữ liệu tiền mặt, phí hoặc ghi sổ có bị thiếu hay không; không tự động ghi Nợ bổ sung nếu chưa có căn cứ.

### 15.5. Điều chỉnh và thông báo

Khi đủ căn cứ:

- Giải phóng phần giữ hoặc ghi Có lại phần tiền không được giao.
- Hoàn phí nếu thu không đúng quy tắc.
- Điều chỉnh hạn mức nếu phần không giao đã bị tính vào hạn mức.
- Cập nhật trạng thái giao dịch.
- Gửi thông báo nêu số tiền khách thực nhận được công nhận, số tiền điều chỉnh và phí.
- Lưu bút toán điều chỉnh, mã tra soát và bằng chứng.

Nếu dữ liệu chưa thống nhất, giữ hồ sơ ở trạng thái tra soát và cập nhật khách hàng theo thời hạn; không tự kết luận thành công/thất bại.

## 16. Giao dịch chưa rõ kết quả và đối soát cuối ngày

### 16.1. Vì sao timeout không đồng nghĩa không nhả tiền?

ATM có thể nhận được chấp thuận, nhả tiền, nhưng không gửi được thông điệp hoàn tất do mất mạng. Host có thể chỉ thấy yêu cầu cấp phép và chờ kết quả. Nếu hệ thống tự động gửi lại lệnh nhả hoặc ghi Nợ thêm, khách có thể bị tính tiền hai lần hoặc nhận tiền hai lần.

Vì vậy, trạng thái timeout phải được xem là chưa rõ cho đến khi đối chiếu:

- Nhật ký điện tử ATM.
- Nhật ký dispenser và số tờ thực nhả.
- Trạng thái taken/retract nếu có.
- Thông điệp issuer/acquirer/switch.
- Bút toán và khoản giữ.
- Bộ đếm cassette/reject/retract.

### 16.2. Đối soát từng giao dịch

Mỗi giao dịch cần nối được:

1. Yêu cầu rút của khách.
2. Phản hồi cấp phép.
3. Lệnh dispenser.
4. Số tiền thực nhả/trình/taken/retract.
5. Bút toán Ghi Nợ và phí.
6. Reversal/adjustment.
7. Trạng thái clearing/settlement.

Nếu một mắt xích thiếu, đưa giao dịch vào danh sách ngoại lệ. Không dùng tổng tiền giao dịch trong ngày để thay thế đối chiếu từng mã.

### 16.3. Đối soát tổng ATM

Cuối ngày, đối chiếu:

- Số dư tiền mặt đầu ngày theo từng cassette.
- Tổng tiền nạp trong ngày.
- Tổng tiền nhả theo dispenser.
- Tiền reject/retract.
- Tiền kiểm quỹ và tiền lấy khỏi ATM.
- Số dư cuối ngày theo cassette, reject bin và retract bin.
- Tổng giao dịch cấp phép, hoàn tất, nhả một phần, đảo và chưa rõ.
- Tổng bút toán Ghi Nợ, Ghi Có lại và phí.

Chênh lệch tồn máy phải được gắn với các giao dịch nghi vấn hoặc sự kiện vận hành. Không phân bổ tự động cho khách hàng khi chưa xác định giao dịch cụ thể.

### 16.4. Đối soát liên ngân hàng

Với ATM ngoài hệ thống:

- Đối chiếu giao dịch issuer ghi Nợ với file clearing/acquirer.
- Kiểm tra mã tham chiếu, số tiền, loại tiền và phí.
- Xác định giao dịch bị reversal hoặc adjustment.
- Đối chiếu khoản phải trả/đã trả acquirer.
- Xử lý khoản issuer đã ghi Nợ nhưng acquirer không có giao dịch hoặc ngược lại.

Một giao dịch đã quyết toán liên ngân hàng vẫn có thể cần điều chỉnh với khách hàng nếu bằng chứng cho thấy ATM không giao đủ tiền. Quyết toán giữa ngân hàng không thay thế trách nhiệm xác định số tiền khách thực nhận.

## 17. Tải cao, độ trễ và tính đúng của số dư

Trong giờ cao điểm, nhiều ATM có thể gửi yêu cầu cấp phép đồng thời; cùng một máy cũng có thể xử lý nhiều giao dịch liên tiếp. Hệ thống cần phản hồi nhanh nhưng phải giữ được tính đúng của tiền mặt, số dư và trạng thái giao dịch.

### 17.1. Chỉ số độ trễ

Theo dõi riêng:

- Thời gian ATM gửi yêu cầu đến issuer.
- Thời gian issuer kiểm tra thẻ, số dư và hạn mức.
- Thời gian phản hồi cấp phép.
- Thời gian dispenser nhả tiền.
- Thời gian ATM gửi kết quả hoàn tất.
- Thời gian ghi sổ/reversal.
- Thời gian cập nhật số dư khả dụng.
- Thời gian tra cứu nhật ký ATM và đối soát.

Theo dõi p50, p95, p99, tỷ lệ timeout và tỷ lệ giao dịch chưa rõ theo terminal, acquirer, issuer, loại thẻ và khung giờ. Mục tiêu cụ thể phải theo SLA của ngân hàng và mạng thẻ. Ví dụ minh họa: p95 phản hồi cấp phép dưới 2 giây và p95 cập nhật trạng thái sau khi ATM báo kết quả dưới 5 giây; đây không phải chuẩn chung cho mọi ngân hàng.

Không lấy thời gian phản hồi cấp phép làm thời gian hoàn tất rút tiền. Dispenser và xác nhận tiền mặt là một chặng riêng.

### 17.2. Tính đúng số dư và hạn mức

Ngân hàng phải bảo đảm:

- Một lần rút chỉ tạo một hiệu ứng tài chính cho số tiền thực giao.
- Khoản giữ không bị ghi Nợ lần hai khi hoàn tất.
- Phần không nhả hoặc bị retract được giải phóng/đảo đúng một lần.
- Phí được thu đúng theo biểu phí và trạng thái thực giao.
- Hạn mức được khôi phục cho phần không giao theo quy tắc.
- Hai giao dịch độc lập cạnh tranh trên số dư/hạn mức mới nhất.
- Retry cùng mã không tạo thêm lệnh nhả tiền hoặc bút toán.
- Số dư khả dụng phản ánh đúng khoản giữ và giao dịch đang chờ.

Nếu giao dịch có kết quả chưa rõ, khoản giữ có thể tiếp tục tồn tại trong thời gian tra cứu theo quy tắc. Ngân hàng cần có giới hạn thời gian, cơ chế chuyển cấp và cập nhật khách hàng; không giải phóng tự động nếu ATM có thể đã giao tiền và cũng không giữ vô thời hạn khi đã có bằng chứng không giao.

### 17.3. Nhiều giao dịch đồng thời

Ví dụ tài khoản có số dư khả dụng 8.000.000 đồng và hai yêu cầu rút độc lập 5.000.000 đồng cùng đến gần như đồng thời. Nếu không có thấu chi:

- Một giao dịch được cấp phép và dành 5.000.000 đồng.
- Số dư khả dụng còn 3.000.000 đồng.
- Giao dịch thứ hai phải bị từ chối hoặc chỉ được chấp nhận ở mức mà sản phẩm cho phép.

Không để cả hai yêu cầu cùng sử dụng số dư cũ 8.000.000 đồng và được cấp phép toàn bộ.

### 17.4. Quản lý hàng đợi giao dịch chưa rõ

Danh sách giao dịch chưa rõ cần có:

- Mã giao dịch và terminal.
- Số tiền yêu cầu và số tiền đã giữ/ghi Nợ.
- Thời điểm cấp phép.
- Kết quả dispenser đã biết.
- Tình trạng kết nối.
- Số tiền nghi đã giao/đã thu hồi.
- Người/bộ phận phụ trách.
- Thời hạn tra cứu và lần cập nhật gần nhất.

Ưu tiên tra cứu các giao dịch có chênh lệch tiền mặt, khoản giữ lớn, terminal lỗi hoặc nhiều lần retry. Không retry lệnh dispenser chỉ để giảm hàng đợi.

## 18. Ví dụ thực hành và đáp án

### 18.1. Dữ kiện

Chủ thẻ có tài khoản thanh toán VND:

- Số dư sổ cái: 15.000.000 đồng.
- Khoản giữ khác: 1.000.000 đồng.
- Số dư khả dụng: 14.000.000 đồng.
- Yêu cầu rút tại ATM: 6.000.000 đồng.
- Phí rút tiền giả định: 5.500 đồng, chỉ thu nếu có tiền được giao.
- Issuer cấp phép và giữ 6.005.500 đồng.
- ATM báo đã trình 4.000.000 đồng.
- Nhật ký cho thấy khách lấy 3.000.000 đồng; 1.000.000 đồng được thu hồi vào retract bin.
- 2.000.000 đồng còn lại không được dispenser nhả.
- Host ban đầu ghi Nợ đủ 6.005.500 đồng.

### 18.2. Yêu cầu tự giải

1. Tính số dư khả dụng sau khi giữ tiền.
2. Xác định số tiền khách thực nhận.
3. Tính số tiền Ghi Nợ cuối nếu phí 5.500 đồng vẫn hợp lệ.
4. Tính phần tiền gốc cần đảo/ghi Có lại.
5. Tính số dư sổ cái và số dư khả dụng sau điều chỉnh, giả định không có giao dịch khác.
6. Nêu bằng chứng cần đối chiếu trước khi thực hiện điều chỉnh.

### 18.3. Đáp án tự kiểm tra

Số dư khả dụng sau giữ:

~~~text
14.000.000 - 6.005.500
= 7.994.500 đồng
~~~

Tiền khách thực nhận:

~~~text
3.000.000 đồng
~~~

Ghi Nợ cuối:

~~~text
3.000.000 + 5.500
= 3.005.500 đồng
~~~

Phần tiền gốc cần đảo:

~~~text
6.000.000 - 3.000.000
= 3.000.000 đồng
~~~

Số dư sổ cái sau điều chỉnh:

~~~text
15.000.000 - 3.005.500
= 11.994.500 đồng
~~~

Số dư khả dụng sau khi tất toán khoản giữ và giữ khác 1.000.000 đồng:

~~~text
11.994.500 - 1.000.000
= 10.994.500 đồng
~~~

Trước khi điều chỉnh, cần đối chiếu lệnh gốc, phản hồi cấp phép, EJ, dispenser log, số tiền khách lấy, retract bin, cassette counter, bút toán Ghi Nợ và quy tắc phí. Nếu bằng chứng retract hoặc taken chưa đủ, giữ hồ sơ ở trạng thái tra soát và không kết luận chỉ từ thông báo cấp phép.

## 19. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra giao dịch rút tiền ATM không nhả đủ, từ cấp phép đến tiền thực giao, ghi sổ và đối soát. Hạn mức, biểu phí, thời hạn giữ và quy trình tra soát thực tế phải theo hợp đồng thẻ, quy tắc mạng và chính sách ngân hàng.

### 19.1. Hồ sơ và cấp phép

1. **Định danh giao dịch:** Giao dịch liên kết được mã nội bộ, mã terminal và mã tham chiếu mạng nếu có.
2. **Đúng thẻ/tài khoản:** Hệ thống xác định đúng thẻ, tài khoản liên kết hoặc hạn mức thẻ tín dụng.
3. **Đúng quyền:** Thẻ, tài khoản và trạng thái khách hàng cho phép rút tại thời điểm giao dịch.
4. **Đúng hạn mức:** Kiểm tra hạn mức mỗi lần, ngày, kênh và tiền mặt.
5. **Đúng số dư:** Cấp phép dựa trên số dư khả dụng/hạn mức mới nhất, có tính khoản giữ hiện hữu.
6. **Lưu phản hồi:** Kết quả cấp phép, số tiền và thời điểm được lưu.
7. **Tách trạng thái:** Cấp phép không được coi là bằng chứng đã nhả hoặc khách đã lấy tiền.

### 19.2. Tiền mặt thực giao

8. **Số tiền yêu cầu:** Lưu số tiền khách nhập.
9. **Số tiền được lệnh nhả:** Lưu số tiền dispenser nhận lệnh.
10. **Số tiền thực nhả:** Lưu kết quả theo từng cassette/mệnh giá nếu thiết bị cung cấp.
11. **Tiền trình ra:** Phân biệt tiền được trình ra khe với tiền khách đã lấy.
12. **Tiền reject:** Tờ bị reject không được tính là tiền khách nhận.
13. **Tiền retract:** Tiền thu hồi được tách khỏi tiền khách đã lấy và có bộ đếm riêng.
14. **Nhả một phần:** Trạng thái partial ghi rõ số tiền được giao và phần thiếu.
15. **Không nhả:** Giao dịch không nhả tiền có trạng thái riêng và được đối chiếu với dispenser.

### 19.3. Số dư, phí và bút toán

16. **Giữ chỗ:** Khoản giữ làm giảm số dư khả dụng nhưng không làm giảm số dư sổ cái nếu mô hình chưa ghi Nợ.
17. **Ghi Nợ cuối:** Số tiền ghi Nợ bằng tiền thực giao cộng phí hợp lệ.
18. **Đảo phần thiếu:** Phần không giao được giải phóng/ghi Có đúng một lần.
19. **Không đảo thừa:** Giao dịch đã giao một phần không bị đảo toàn bộ nếu phần đó khách đã nhận.
20. **Phí:** Phí rút và phí ATM ngoài hệ thống được thu đúng theo trạng thái và biểu phí; phí không hợp lệ được hoàn.
21. **Hạn mức:** Phần không giao được hoàn lại hạn mức theo quy tắc.
22. **Không ghi Nợ trùng:** Nhận thông điệp hoàn tất không tạo thêm bút toán Ghi Nợ nếu khoản đã được ghi sổ.
23. **Hoàn trả:** Bút toán điều chỉnh liên kết đúng mã giao dịch gốc và có phê duyệt.

### 19.4. Retry, ngoại lệ và tra soát

24. **Retry cùng giao dịch:** Cùng mã tham chiếu và cùng nội dung chỉ trả trạng thái gốc; không nhả tiền hoặc ghi Nợ lần hai.
25. **Hai lần rút hợp lệ:** Hai phiên/chỉ thị và mã giao dịch riêng được xử lý độc lập dù cùng số tiền.
26. **Xung đột mã:** Cùng mã nhưng khác số tiền/thẻ/terminal bị từ chối và đưa vào tra soát.
27. **Timeout:** Timeout sau cấp phép không tự động bị coi là không nhả; phải tra cứu dispenser và host trước retry.
28. **Bằng chứng ATM:** Hồ sơ có EJ, dispenser, cassette, reject/retract và kiểm đếm phù hợp với sự cố.
29. **ATM khác ngân hàng:** Có mã yêu cầu tra soát, đơn vị phụ trách và phản hồi acquirer/đối tác.
30. **Kết luận đúng phạm vi:** Không kết luận khách đã nhận đủ nếu chỉ có bằng chứng cấp phép hoặc trạng thái clearing.

### 19.5. Tải cao và đối soát

31. **Độ trễ:** Có p50, p95, p99 cho cấp phép, dispenser, hoàn tất, ghi sổ, reversal và tra soát.
32. **Cạnh tranh số dư:** Nhiều giao dịch đồng thời không được cùng sử dụng một số dư khả dụng cũ.
33. **Đối soát cassette:** Số tờ đầu kỳ, nạp, nhả, reject, retract và cuối kỳ khớp theo mệnh giá.
34. **Đối soát tổng ATM:** Tiền mặt vật lý, giao dịch hoàn tất và các khoản chưa rõ được đối chiếu; chênh lệch có biên bản.
35. **Đối soát issuer/acquirer:** Giao dịch Ghi Nợ, reversal và settlement liên kết đúng mã tham chiếu.
36. **Giao dịch tồn:** Giao dịch chưa rõ có người phụ trách, thời hạn và lịch sử cập nhật.
37. **Thông báo khách hàng:** Trạng thái, số tiền điều chỉnh, phí và thời điểm cập nhật được giải thích rõ.
38. **Dấu vết:** Mọi cấp phép, nhả tiền, retry, reversal, điều chỉnh và kiểm quỹ lưu người/cơ chế, thời điểm và mã giao dịch.

## 20. Nguyên tắc vận hành xuyên suốt

Khi khách rút tiền tại ATM nhưng không nhận đủ tiền mặt, ngân hàng phải đối chiếu số tiền được yêu cầu, cấp phép, lệnh nhả, tiền được trình, tiền khách lấy và tiền bị reject/retract. Số tiền cấp phép không chứng minh tiền đã được giao; số tiền giảm khỏi cassette cũng không tự động bằng số tiền khách nhận.

Tài khoản hoặc hạn mức chỉ nên chịu tác động cuối cùng theo số tiền thực giao và phí hợp lệ. Phần tiền không nhả hoặc được thu hồi phải được giải phóng/đảo đúng một lần. Mọi điều chỉnh phải dựa trên hồ sơ thẻ, bút toán, nhật ký ATM, bộ đếm cassette/retract và kết quả clearing phù hợp.

Một yêu cầu retry cùng mã không được tạo thêm lần nhả hoặc lần Ghi Nợ; hai lần rút độc lập cần có hai chỉ thị và hai kết quả dispenser riêng. Khi timeout hoặc dữ liệu mâu thuẫn, phải giữ trạng thái chưa rõ, tra cứu bằng chứng vật lý và điện tử trước khi retry, đảo tiền hoặc kết luận. Trong tải cao, tốc độ cấp phép phải đi cùng tính đúng của số dư, hạn mức, tiền mặt và khả năng đối soát từng giao dịch.
