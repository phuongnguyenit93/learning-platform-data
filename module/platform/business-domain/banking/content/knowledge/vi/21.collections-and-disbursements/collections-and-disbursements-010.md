# Thực hành đối soát khoản thu giữa khách hàng, ngân hàng và đối tác

Trong dịch vụ thu hộ, khách hàng thanh toán một hóa đơn hoặc nghĩa vụ cho đối tác thông qua ngân hàng. Đối tác cần biết khoản nào đã được khách hàng trả; ngân hàng cần chứng minh tiền đã nhận và được ghi sổ; khách hàng cần thấy số tiền bị trừ và trạng thái thanh toán đúng. Ba bên có thể ghi nhận cùng một khoản thu ở các thời điểm khác nhau và dùng các mã tham chiếu khác nhau, vì vậy đối soát phải nối được chỉ thị/hoá đơn, giao dịch ngân hàng, báo cáo đối tác và khoản tiền quyết toán.

Đối soát ba bên không chỉ là so tổng tiền cuối ngày. Một tổng tiền khớp vẫn có thể che giấu một hóa đơn bị ghi nhận hai lần và một hóa đơn khác bị bỏ sót. Cần đối chiếu từng khoản theo mã giao dịch, số tiền, đồng tiền, ngày giá trị, trạng thái, phí và bằng chứng ghi Có/ghi Nợ. Các khoản chưa khớp phải được phân loại, giữ đúng trạng thái và giao cho đơn vị xử lý.

Bài học tập trung vào thực hành đối soát khoản thu giữa khách hàng, ngân hàng và đối tác: xác định dữ liệu chuẩn, ghép giao dịch, tính phí và tiền ròng, xử lý khoản thu chưa phân bổ, giao dịch trùng, giao dịch thiếu và sai lệch quyết toán. Ví dụ số liệu là giả định để học nghiệp vụ; phí, thuế, thời điểm ghi nhận và chu kỳ quyết toán thực tế phải theo hợp đồng và quy tắc dịch vụ.

## 1. Ba bên và ba bộ hồ sơ

### 1.1. Khách hàng – bên thanh toán

Khách hàng phát sinh nghĩa vụ thanh toán với đối tác, ví dụ hóa đơn điện, học phí, khoản vay, đơn hàng hoặc phí dịch vụ. Khi thanh toán, khách hàng cung cấp mã hóa đơn/mã khách hàng, số tiền, tài khoản nguồn và xác nhận giao dịch.

Hồ sơ phía khách hàng thường có:

- Mã hóa đơn hoặc nghĩa vụ cần thanh toán.
- Mã yêu cầu thanh toán do kênh tạo.
- Mã giao dịch ngân hàng hoặc mã tham chiếu được hiển thị.
- Tài khoản nguồn, số tiền, đồng tiền và thời điểm xác nhận.
- Trạng thái ghi Nợ, biên nhận và sao kê.

Khách hàng quan tâm khoản tiền đã bị trừ chưa và nghĩa vụ với đối tác đã được tất toán chưa. Hai câu hỏi này có thể có câu trả lời khác nhau trong khoảng thời gian ngân hàng đang gửi thông báo hoặc chờ đối tác xác nhận.

### 1.2. Ngân hàng – bên thu hộ và quản lý dòng tiền

Ngân hàng tiếp nhận lệnh thanh toán, xác thực khách hàng, kiểm tra số dư/hạn mức, ghi Nợ hoặc nhận tiền từ hệ thống thanh toán, ghi nhận nghĩa vụ phải trả đối tác, thu phí theo hợp đồng và chuyển tiền theo chu kỳ.

Hồ sơ phía ngân hàng gồm:

- Mã giao dịch ngân hàng, mã yêu cầu gốc và mã lần gửi.
- Bằng chứng khách hàng xác nhận và kết quả kiểm tra quyền.
- Bút toán ghi Nợ tài khoản khách hàng hoặc bút toán nhận tiền qua clearing.
- Tài khoản phải trả đối tác, tài khoản chờ phân bổ và tài khoản phí.
- Báo cáo giao dịch thu hộ, báo cáo quyết toán và sao kê tài khoản thanh toán.
- Mã lô, ngày nghiệp vụ, ngày giá trị, trạng thái gửi/nhận thông điệp.

Ngân hàng phải phân biệt tiền đã được khách hàng thanh toán, tiền đã nhận vào ngân hàng, tiền đã phân bổ cho đối tác và tiền đã thực sự chuyển cho đối tác.

### 1.3. Đối tác – bên thụ hưởng khoản thu

Đối tác cung cấp danh sách hóa đơn/nghĩa vụ phải thu và quy tắc phân bổ khoản tiền. Khi nhận thông tin thu hộ, đối tác cập nhật khoản phải thu của khách hàng; khi nhận tiền quyết toán, đối tác đối chiếu số gộp, phí và số ròng.

Hồ sơ phía đối tác thường có:

- Mã khách hàng, mã hợp đồng, mã hóa đơn và số tiền phải thu.
- Mã giao dịch thu hộ hoặc tham chiếu ngân hàng.
- Thời điểm nhận thông báo và thời điểm ghi nhận thanh toán.
- Số tiền gộp, phí theo hợp đồng, khoản điều chỉnh và số tiền ròng nhận.
- Báo cáo giao dịch, báo cáo lô và sao kê tài khoản nhận quyết toán.

Đối tác không nên đánh dấu hóa đơn đã thanh toán chỉ vì nhận một thông báo kỹ thuật nếu hợp đồng quy định cần có xác nhận ghi nhận cuối cùng hoặc khoản thu đã được ngân hàng chấp nhận.

## 2. Ba lớp cần đối chiếu

| Lớp đối chiếu | Nguồn dữ liệu | Câu hỏi nghiệp vụ |
|---|---|---|
| Nghĩa vụ khách hàng | Hóa đơn/danh sách phải thu của đối tác | Khách hàng cần trả khoản nào, bao nhiêu, hạn nào? |
| Giao dịch thu tại ngân hàng | Lệnh thanh toán, bút toán khách hàng, báo cáo thu hộ | Ngân hàng đã nhận và ghi nhận khoản nào, số tiền nào? |
| Phân bổ và quyết toán đối tác | Báo cáo đối tác, tài khoản phải trả, sao kê quyết toán | Khoản thu đã được phân bổ đúng hóa đơn và chuyển đúng số tiền ròng chưa? |

Không đồng nhất các trạng thái sau:

- Khách hàng đã gửi yêu cầu.
- Ngân hàng đã tiếp nhận lệnh.
- Tài khoản khách hàng đã bị ghi Nợ hoặc tiền đã được nhận qua clearing.
- Ngân hàng đã gửi thông báo thu cho đối tác.
- Đối tác đã phân bổ vào hóa đơn.
- Ngân hàng đã quyết toán tiền cho đối tác.
- Đối tác đã xác nhận nhận tiền.

Mỗi trạng thái có bằng chứng và thời điểm riêng. Nếu ngân hàng ghi Nợ khách hàng nhưng đối tác chưa nhận được thông báo, không được tự động ghi Nợ khách hàng lần hai. Nếu đối tác đã nhận thông báo nhưng tiền chưa vào tài khoản quyết toán, cần theo dõi nghĩa vụ phải trả và trạng thái thanh toán.

## 3. Dữ liệu và khóa ghép giao dịch

### 3.1. Các mã cần lưu

Một khoản thu có thể mang nhiều mã:

| Mã | Bên tạo | Mục đích |
|---|---|---|
| Mã hóa đơn/mã nghĩa vụ | Đối tác | Xác định khoản phải thu |
| Mã khách hàng | Đối tác | Xác định người có nghĩa vụ |
| Mã yêu cầu thanh toán | Kênh/ngân hàng | Nhận diện yêu cầu khách hàng gửi |
| Mã giao dịch ngân hàng | Ngân hàng | Nhận diện lệnh nghiệp vụ đã tiếp nhận |
| Mã tham chiếu đối tác | Ngân hàng/đối tác theo thỏa thuận | Ghép giao dịch thu hộ với hồ sơ đối tác |
| Mã thông điệp/attempt | Hệ thống truyền nhận | Theo dõi từng lần gửi thông báo |
| Mã lô thu hộ | Ngân hàng | Gom các giao dịch vào báo cáo/chu kỳ |
| Mã quyết toán | Ngân hàng/đơn vị thanh toán | Theo dõi khoản tiền chuyển cho đối tác |

Mã giao dịch ngân hàng phải liên kết với mã hóa đơn và mã tham chiếu đối tác. Mã lô không thay thế mã giao dịch con; một lô có thể chứa hàng nghìn khoản thu riêng. Một khoản thu có thể có nhiều lần gửi thông báo nhưng chỉ có một giao dịch tiền.

### 3.2. Khóa ghép ưu tiên

Khi đối soát, ưu tiên ghép theo định danh đã được hai bên thống nhất, ví dụ:

1. Mã giao dịch ngân hàng hoặc mã tham chiếu thu hộ duy nhất.
2. Mã hóa đơn/mã nghĩa vụ và mã khách hàng.
3. Số tiền và đồng tiền.
4. Ngày giao dịch/ngày giá trị trong cửa sổ thời gian được quy định.
5. Trạng thái và mã lô.

Không ghép tự động chỉ bằng tên khách hàng hoặc số tiền. Nhiều khách hàng có thể thanh toán cùng số tiền; một khách hàng có thể có nhiều hóa đơn giống giá trị. Nếu mã tham chiếu thiếu hoặc sai, đưa vào danh sách cần xác minh thay vì tự chọn hóa đơn gần giống.

### 3.3. Chuẩn hóa trước khi ghép

Trước khi so sánh, cần thống nhất:

- Múi giờ, ngày nghiệp vụ, ngày giá trị và giờ chốt.
- Định dạng mã tham chiếu, quy tắc viết hoa/thường, khoảng trắng và ký tự đặc biệt.
- Đồng tiền và số chữ số thập phân.
- Quy tắc làm tròn phí và thuế.
- Trạng thái nào được xem là thành công, đang chờ, từ chối hoặc hoàn.
- Cách xử lý giao dịch đến sau giờ chốt và ngày nghỉ.

Chuẩn hóa không được làm thay đổi ý nghĩa mã. Ví dụ, bỏ khoảng trắng thừa có thể hợp lệ; xóa số 0 đầu của mã hóa đơn có thể làm hai mã khác nhau trở thành một.

## 4. Quy trình đối soát ba bên

Một chu kỳ đối soát có thể thực hiện theo trình tự:

1. **Chốt phạm vi:** xác định đối tác, ngày nghiệp vụ, chu kỳ, đồng tiền, kênh và giờ chốt.
2. **Lấy danh sách nghĩa vụ:** nhận danh sách hóa đơn/mã khách hàng/số tiền phải thu từ đối tác.
3. **Lấy giao dịch ngân hàng:** trích các lệnh đã được ghi nhận theo trạng thái, gồm ghi Nợ khách hàng, tiền nhận từ clearing, phí và khoản hoàn.
4. **Lấy báo cáo đối tác:** nhận các khoản đối tác đã ghi nhận, phân bổ vào hóa đơn và các khoản còn chờ.
5. **Ghép từng giao dịch:** sử dụng mã tham chiếu, hóa đơn, khách hàng, số tiền, đồng tiền và ngày giá trị.
6. **Đối chiếu tổng:** so số lượng, tổng gộp, phí, thuế, điều chỉnh, số ròng và khoản đã quyết toán.
7. **Phân loại ngoại lệ:** thiếu ở một bên, trùng, sai số tiền, sai hóa đơn, lệch ngày, chưa quyết toán hoặc hoàn trả.
8. **Xử lý và xác nhận:** yêu cầu bằng chứng, điều chỉnh có phê duyệt, ghi nhận kết quả và đóng ngoại lệ.
9. **Khóa kỳ:** chỉ đóng kỳ khi các khoản đã khớp hoặc được ghi nhận rõ là ngoại lệ được phép chuyển kỳ với chủ sở hữu và thời hạn.

## 5. Thực hành: đối soát một lô thu hộ

### 5.1. Dữ kiện của lô

Ngân hàng A thu hộ cho Đối tác P trong ngày 15/12. Hợp đồng quy định phí dịch vụ thu hộ là 0,5% trên tổng số tiền thu thành công; ngân hàng khấu trừ phí khi quyết toán. Bỏ qua thuế và khoản điều chỉnh khác trong ví dụ để tập trung vào đối soát gốc và phí.

Đối tác gửi danh sách bốn hóa đơn:

| Hóa đơn | Mã khách hàng | Số tiền phải thu |
|---|---|---:|
| INV-101 | C-101 | 1.200.000 VND |
| INV-102 | C-102 | 850.000 VND |
| INV-103 | C-103 | 500.000 VND |
| INV-104 | C-104 | 2.000.000 VND |
| **Tổng** | | **4.550.000 VND** |

Ngân hàng ghi nhận bốn giao dịch thanh toán:

| Mã giao dịch ngân hàng | Hóa đơn/tham chiếu | Số tiền | Trạng thái ghi nhận |
|---|---|---:|---|
| B-001 | INV-101 | 1.200.000 VND | Đã ghi Nợ/đã nhận tiền |
| B-002 | INV-102 | 850.000 VND | Đã ghi Nợ/đã nhận tiền |
| B-003 | INV-103 | 500.000 VND | Đã ghi Nợ/đã nhận tiền |
| B-004 | INV-104 | 2.000.000 VND | Đã ghi Nợ/đã nhận tiền |
| **Tổng** | | **4.550.000 VND** | |

Đối tác gửi báo cáo thu hộ có bốn dòng, cùng mã hóa đơn và số tiền tương ứng. Khi ghép theo mã giao dịch/tham chiếu và hóa đơn, cả bốn khoản khớp.

### 5.2. Tính phí và số tiền quyết toán

Tổng tiền thu thành công:

\[
G = 1.200.000 + 850.000 + 500.000 + 2.000.000
= 4.550.000\ \text{VND}
\]

Phí thu hộ:

\[
F = G \times 0,5\% = 22.750\ \text{VND}
\]

Số tiền ròng ngân hàng chuyển cho đối tác:

\[
N = G - F = 4.527.250\ \text{VND}
\]

Đối tác phải ghi nhận doanh thu/thu tiền gộp 4.550.000 VND, phí ngân hàng 22.750 VND và tiền ròng nhận 4.527.250 VND theo cách hạch toán của đối tác. Không ghi nhận chỉ 4.527.250 VND là khoản khách hàng đã thanh toán; khách hàng đã trả đủ tổng nghĩa vụ 4.550.000 VND.

### 5.3. Bút toán minh họa tại ngân hàng

Giả sử khách hàng thanh toán từ tài khoản tại chính Ngân hàng A:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 4.550.000 | |
| Phải trả Đối tác P – thu hộ | | 4.550.000 |

Khi xác định phí thu hộ theo hợp đồng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả Đối tác P – thu hộ | 22.750 | |
| Thu nhập phí dịch vụ thu hộ | | 22.750 |

Khi chuyển tiền ròng cho đối tác:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả Đối tác P – thu hộ | 4.527.250 | |
| Tiền gửi thanh toán/tài sản thanh toán | | 4.527.250 |

Sau ba bước, nghĩa vụ phải trả đối tác bằng 0 cho lô đã quyết toán: 4.550.000 - 22.750 - 4.527.250 = 0. Nếu khách hàng thanh toán từ ngân hàng khác, tài khoản Nợ đầu tiên có thể là tài sản thanh toán/clearing thay cho tiền gửi khách hàng; nghĩa vụ phải trả đối tác vẫn được ghi nhận theo số tiền gộp đã thu.

### 5.4. Đối chiếu ba phía

| Chỉ tiêu | Khách hàng/hoá đơn | Ngân hàng | Đối tác | Kết quả |
|---|---:|---:|---:|---|
| INV-101 | 1.200.000 | 1.200.000 | 1.200.000 | Khớp |
| INV-102 | 850.000 | 850.000 | 850.000 | Khớp |
| INV-103 | 500.000 | 500.000 | 500.000 | Khớp |
| INV-104 | 2.000.000 | 2.000.000 | 2.000.000 | Khớp |
| **Tổng thu gộp** | **4.550.000** | **4.550.000** | **4.550.000** | **Khớp** |
| Phí ngân hàng | Theo điều khoản | 22.750 | 22.750 | Khớp |
| Tiền ròng quyết toán | Không áp dụng | 4.527.250 | 4.527.250 | Khớp |

Kết quả lô này là khớp cả từng hóa đơn, tổng tiền gộp, phí và tiền ròng. Hồ sơ lưu mã lô, bốn mã giao dịch, báo cáo đối tác, phép tính phí, bút toán và sao kê chuyển tiền.

## 6. Phân loại các sai lệch thường gặp

| Sai lệch | Dấu hiệu | Cách xử lý |
|---|---|---|
| Có ở ngân hàng, thiếu ở đối tác | Ngân hàng có bút toán/tiền nhận; đối tác không có dòng thu | Giữ nghĩa vụ phải trả; gửi danh sách chi tiết và yêu cầu đối tác kiểm tra phân bổ |
| Có ở đối tác, thiếu ở ngân hàng | Đối tác báo khách hàng đã trả; ngân hàng không tìm thấy bút toán/tiền nhận | Kiểm tra mã tham chiếu, clearing và trạng thái; không xác nhận đã thu nếu chưa có bằng chứng |
| Sai số tiền | Cùng mã nhưng số tiền khác | Kiểm tra hóa đơn, số tiền khách hàng xác nhận, phí, phần thanh toán thiếu/thừa |
| Sai hóa đơn/người trả | Số tiền khớp nhưng mã hóa đơn hoặc khách hàng không khớp | Không tự phân bổ theo số tiền; yêu cầu xác minh và lưu lịch sử điều chỉnh |
| Giao dịch trùng | Một khoản bị ghi nhận hai lần ở một hoặc nhiều bên | Kiểm tra mã lệnh gốc, mã attempt, bằng chứng xác nhận và bút toán |
| Lệch ngày | Một bên ghi ngày giao dịch, bên khác ghi ngày giá trị/ngày quyết toán | Áp dụng cửa sổ ngày nghiệp vụ và quy tắc cut-off; không sửa ngày gốc |
| Chưa quyết toán | Đã ghi nhận thu nhưng tiền chưa chuyển cho đối tác | Theo dõi khoản phải trả và trạng thái settlement; không đánh dấu đã trả tiền đối tác |
| Hoàn/đảo | Giao dịch thu ban đầu bị hoàn lại hoặc đảo | Liên kết khoản hoàn với giao dịch gốc; cập nhật trạng thái hóa đơn và số ròng |
| Lệch phí | Phí thực thu khác biểu phí/hợp đồng hoặc cách tính | Tái tính theo phiên bản hợp đồng, xử lý thu/hoàn chênh lệch riêng |

## 7. Xử lý khoản thu có ở ngân hàng nhưng chưa có ở đối tác

Ví dụ ngân hàng đã ghi nhận 300.000 VND từ khách hàng nhưng không tìm thấy mã hóa đơn trong báo cáo đối tác. Có thể do khách hàng nhập sai tham chiếu, đối tác chưa đồng bộ hóa đơn, giao dịch đến sau giờ chốt hoặc thông điệp thông báo bị lỗi.

Quy trình:

1. Xác định mã giao dịch ngân hàng, mã yêu cầu gốc, khách hàng, số tiền, đồng tiền và thời điểm.
2. Kiểm tra tài khoản khách hàng đã bị ghi Nợ hay tiền đã được nhận qua clearing.
3. Tra cứu mã hóa đơn/tham chiếu trên dữ liệu đối tác được cung cấp trong cùng chu kỳ.
4. Nếu thiếu hoặc sai mã, yêu cầu xác minh qua kênh đối tác có thẩm quyền; không tự gắn vào hóa đơn gần giống.
5. Giữ khoản tiền trong tài khoản phải trả đối tác hoặc tài khoản chờ phân bổ theo quy tắc; không chuyển thành thu nhập ngân hàng.
6. Khi có xác nhận hợp lệ, phân bổ khoản thu vào hóa đơn và cập nhật báo cáo đối tác.
7. Nếu không thể xác minh hoặc phải hoàn, xử lý theo quy tắc hoàn trả và liên kết với giao dịch gốc.

Khoản tiền đã nhận nhưng chưa phân bổ vẫn là nghĩa vụ phải xử lý. Không ghi Có cho một hóa đơn chỉ vì khách hàng gửi ảnh chụp màn hình; phải đối chiếu bút toán và bằng chứng giao dịch.

Ví dụ ngân hàng nhận 300.000 VND từ ngân hàng khác nhưng chưa xác định được hóa đơn:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tài sản thanh toán/clearing | 300.000 | |
| Tiền nhận chưa phân bổ cho đối tác | | 300.000 |

Khi đối tác xác nhận mã hóa đơn hợp lệ và ngân hàng phân bổ:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền nhận chưa phân bổ cho đối tác | 300.000 | |
| Phải trả Đối tác P – thu hộ | | 300.000 |

Nếu khoản thu phải trả lại và tiền đã nằm trong tài sản thanh toán, bút toán trả tiền là Nợ “Tiền nhận chưa phân bổ cho đối tác” 300.000 VND, Có “Tài sản thanh toán/clearing” 300.000 VND khi lệnh trả được thực hiện theo quy tắc tuyến. Nếu khách hàng thanh toán từ tài khoản tại chính ngân hàng, tài khoản Nợ ở bút toán đầu tiên là tiền gửi khách hàng thay cho tài sản thanh toán/clearing. Tên tài khoản cụ thể tùy sơ đồ kế toán; khoản chờ không được chuyển thành thu nhập ngân hàng.

## 8. Xử lý khoản có ở đối tác nhưng chưa thấy ở ngân hàng

Đối tác có thể gửi báo cáo thu trước khi ngân hàng cập nhật trạng thái cuối, hoặc ghi nhận một thông báo thu nhưng tiền chưa được quyết toán. Cũng có thể đối tác ghép nhầm mã giao dịch hoặc ghi nhận khoản thanh toán từ một kênh khác.

Ngân hàng cần kiểm tra:

- Mã giao dịch và mã tham chiếu có được tạo bởi ngân hàng không.
- Lệnh đã được ngân hàng tiếp nhận, ghi Nợ hay chỉ mới ở trạng thái chờ.
- Hệ thống thanh toán/clearing có xác nhận tiền đến hay không.
- Giao dịch có bị từ chối, timeout hoặc hoàn trả không.
- Báo cáo đối tác thuộc ngày nghiệp vụ nào và có dùng múi giờ/cut-off khác không.

Trong khi chưa có bằng chứng ghi Nợ hoặc nhận tiền, không tạo bút toán phải trả đối tác chỉ dựa trên báo cáo một phía. Nếu khách hàng xuất trình biên nhận có mã hợp lệ nhưng ngân hàng chưa tìm thấy giao dịch, chuyển tra soát theo mã gốc và phản hồi trạng thái rõ ràng.

## 9. Phân biệt retry với hai khoản thu hợp lệ

Một khách hàng có thể nhấn thanh toán nhiều lần vì không nhận được phản hồi. Đồng thời, khách hàng cũng có thể chủ động thanh toán hai hóa đơn khác nhau có cùng số tiền hoặc thanh toán hai lần độc lập theo thỏa thuận. Đối soát phải phân biệt hai tình huống này.

**Retry cùng một lệnh thu:** cùng mã yêu cầu/mã giao dịch gốc và cùng một lần xác nhận của khách hàng. Nhiều attempt hoặc thông điệp thông báo có thể xuất hiện, nhưng chỉ có một giao dịch tiền. Ngân hàng chỉ ghi Nợ một lần, đối tác chỉ phân bổ một lần và phí chỉ tính theo một lệnh.

**Hai khoản thu hợp lệ:** khách hàng xác nhận hai chỉ thị độc lập, mỗi chỉ thị có mã giao dịch riêng và có bằng chứng thanh toán riêng. Dù cùng tài khoản, cùng đối tác, cùng số tiền và cùng thời điểm, ngân hàng ghi nhận hai giao dịch và đối tác phải xử lý từng khoản. Nếu cả hai cùng tham chiếu một hóa đơn đã đủ tiền, khoản thứ hai có thể là thanh toán thừa; cần xử lý theo quy tắc hoàn/ghi có khách hàng, không xóa như giao dịch retry.

| Dấu hiệu | Retry cùng lệnh | Hai khoản thu hợp lệ |
|---|---|---|
| Mã lệnh gốc | Cùng mã | Hai mã riêng |
| Bằng chứng xác nhận | Một chỉ thị được gửi lại | Hai chỉ thị độc lập |
| Mã attempt/message | Có thể nhiều | Mỗi lệnh có thể có nhiều lần gửi riêng |
| Bút toán khách hàng | Một lần ghi Nợ | Mỗi lệnh ghi Nợ một lần |
| Dòng thu phía đối tác | Một khoản phân bổ | Hai khoản phân bổ hoặc khoản thứ hai chờ xử lý thừa |
| Phí | Một lần theo lệnh | Theo từng lệnh nếu hợp đồng quy định |

Ví dụ:

- Lệnh R-001: khách hàng xác nhận thanh toán 500.000 VND cho INV-103. Ứng dụng timeout và gửi lại cùng mã R-001. Ngân hàng chỉ có một bút toán ghi Nợ 500.000 VND; đối tác chỉ ghi nhận một khoản thu.
- Lệnh R-002 và R-003: khách hàng xác nhận hai lần thanh toán riêng, mỗi lệnh 500.000 VND. Cả hai mã có bằng chứng độc lập và ngân hàng có hai bút toán ghi Nợ. Đây là hai khoản thu; nếu cùng tham chiếu INV-103 thì đối tác phân bổ khoản đầu và xử lý khoản thứ hai là thu thừa/tiền chờ phân bổ theo hợp đồng.

Không kết luận giao dịch trùng chỉ vì số tiền, khách hàng và hóa đơn giống nhau. Cũng không kết luận hai khoản độc lập chỉ vì mã thông điệp khác nhau; phải xác định mã lệnh gốc và bằng chứng khách hàng xác nhận.

## 10. Đối soát phí và tiền quyết toán

Đối tác và ngân hàng cần thống nhất cách tính phí:

- Phí cố định hay tỷ lệ phần trăm.
- Tính trên giao dịch thành công, giao dịch được chấp nhận hay tổng tiền thực thu.
- Có mức tối thiểu/tối đa hoặc bậc phí hay không.
- Phí được tính trước hay sau thuế.
- Phí được khấu trừ vào tiền quyết toán hay thu riêng.
- Giao dịch hoàn/đảo có làm giảm cơ sở tính phí không.
- Phí của khoản thu chưa phân bổ có được tính trong kỳ hay chỉ sau khi phân bổ.

Không tính phí trên giao dịch đang chờ hoặc bị từ chối nếu hợp đồng quy định chỉ tính phí trên giao dịch thu thành công. Không lấy tổng số tiền khách hàng bị ghi Nợ làm cơ sở phí nếu tổng đó đã gồm phí của ngân hàng.

### 10.1. Công thức đối chiếu

Trong mô hình phí tỷ lệ trên khoản thu thành công:

\[
G = \sum \text{tiền gốc thu thành công}
\]

\[
F = G \times r + F_{\text{cố định}} - F_{\text{miễn/giảm}}
\]

\[
N = G - F - A
\]

Trong đó:

- \(G\): tổng tiền gốc thu hộ.
- \(r\): tỷ lệ phí theo hợp đồng.
- \(F\): tổng phí phải thu sau miễn/giảm.
- \(A\): các khoản điều chỉnh/khấu trừ hợp lệ khác, được theo dõi riêng.
- \(N\): số tiền ròng phải quyết toán cho đối tác.

Nếu có thuế trên phí, phải xác định thuế có được khấu trừ từ tiền quyết toán hay thu riêng; không gộp vào \(F\) nếu cần hạch toán riêng. Công thức phải được điều chỉnh theo điều khoản cụ thể.

### 10.2. Kiểm tra số dư phải trả đối tác

Số dư phải trả đối tác tại cuối kỳ có thể được kiểm tra:

\[
\text{Phải trả cuối kỳ}
= \text{Phải trả đầu kỳ}
+ \text{Thu gộp mới}
- \text{Phí được khấu trừ}
- \text{Tiền đã quyết toán}
\pm \text{Điều chỉnh hợp lệ}
\]

Khoản thu chưa phân bổ, khoản hoàn đang chờ và khoản quyết toán bị trả lại cần được theo dõi theo tài khoản/trạng thái riêng nếu chính sách kế toán yêu cầu. Không gộp chúng vào một số dư phải trả duy nhất mà không có chi tiết.

## 11. Xử lý hoàn, đảo và điều chỉnh sau đối soát

Nếu một khoản thu đã được phân bổ vào hóa đơn rồi bị hoàn hoặc đảo, cần cập nhật cả sổ ngân hàng và sổ đối tác:

- Liên kết khoản hoàn với mã giao dịch thu gốc.
- Xác định tiền đã được chuyển cho đối tác chưa.
- Nếu chưa quyết toán, điều chỉnh nghĩa vụ phải trả trong kỳ theo quy tắc.
- Nếu đã quyết toán, ghi nhận khoản phải thu/đòi hoàn từ đối tác hoặc khấu trừ ở kỳ sau theo hợp đồng.
- Đối tác cập nhật lại trạng thái hóa đơn, số dư khách hàng và khoản phải thu.
- Phí có được hoàn hay không phải theo biểu phí/hợp đồng; không tự động đảo toàn bộ phí.

Không xóa giao dịch thu gốc khỏi lịch sử. Giao dịch hoàn là sự kiện mới có mã riêng, tham chiếu mã gốc và bút toán đối ứng. Nếu chỉ hoàn một phần, phần còn lại vẫn được đối chiếu như khoản thu đã hoàn tất một phần.

Nếu đối tác đã sử dụng tiền quyết toán, ngân hàng không tự ghi Nợ tài khoản đối tác ngoài thỏa thuận hoặc quyền thu hồi. Cần xác định căn cứ hợp đồng, số dư phải trả/khấu trừ kỳ sau và phê duyệt cần thiết.

## 12. Đối soát theo ngày, giờ chốt và ngày giá trị

Các bên có thể dùng các mốc thời gian khác nhau:

- Ngày khách hàng khởi tạo và xác nhận thanh toán.
- Ngày ngân hàng ghi Nợ hoặc nhận tiền qua clearing.
- Ngày giao dịch được gửi vào báo cáo đối tác.
- Ngày đối tác ghi nhận khoản thu.
- Ngày ngân hàng quyết toán tiền ròng.
- Ngày đối tác nhận được tiền vào tài khoản.

Một giao dịch được ghi nhận cuối ngày ở ngân hàng có thể xuất hiện trong báo cáo đối tác của ngày tiếp theo nếu sau giờ chốt. Đối soát cần dùng ngày nghiệp vụ và ngày giá trị riêng, không sửa ngày gốc để làm khớp báo cáo.

Hợp đồng dịch vụ phải nêu:

- Giờ chốt nhận giao dịch trong ngày.
- Cửa sổ xử lý giao dịch đến sau giờ chốt.
- Lịch làm việc/ngày nghỉ áp dụng.
- Chu kỳ gửi báo cáo giao dịch và báo cáo quyết toán.
- Ngày giá trị và thời hạn chuyển tiền cho đối tác.
- Cách xử lý lệnh pending, timeout, hoàn trả và giao dịch cuối ngày.

Nếu báo cáo ngân hàng và đối tác lệch ngày, ghép theo mã giao dịch và ngày giá trị; phân loại khoản lệch cut-off, không kết luận ngay là thiếu tiền.

## 13. Hồ sơ và báo cáo đối soát

Một báo cáo đối soát hữu ích cần có chi tiết từng khoản và tổng hợp theo đối tác, ngày, đồng tiền, kênh và trạng thái.

Các trường chi tiết nên gồm:

| Nhóm | Trường dữ liệu |
|---|---|
| Định danh | Mã lệnh ngân hàng, mã yêu cầu gốc, mã hóa đơn, mã khách hàng, mã đối tác |
| Tiền | Số tiền gốc, đồng tiền, phí, thuế/khấu trừ, số ròng |
| Thời gian | Thời điểm khách hàng xác nhận, ngày ghi sổ, ngày giá trị, ngày đối tác nhận, ngày quyết toán |
| Trạng thái | Đã ghi Nợ/đã nhận tiền, đã thông báo, đã phân bổ, đã quyết toán, hoàn/đảo, pending |
| Tham chiếu | Mã attempt/message, mã lô, mã quyết toán, tham chiếu sao kê |
| Đối soát | Kết quả ghép, loại chênh lệch, số tiền chênh, nguyên nhân, người xử lý, thời hạn |

Báo cáo tổng hợp cần hiển thị:

- Tổng số giao dịch và tổng tiền khách hàng đã thanh toán.
- Tổng tiền ngân hàng đã nhận/ghi sổ.
- Tổng tiền đối tác đã phân bổ.
- Tổng phí, thuế và điều chỉnh.
- Tổng tiền đã quyết toán và số dư phải trả còn lại.
- Số khoản khớp, khoản thiếu, khoản trùng, khoản sai số tiền và khoản đang chờ.
- Tuổi của khoản chưa xử lý và đơn vị chịu trách nhiệm.

## 14. Đối soát khi tải cao và giao dịch chưa rõ kết quả

Vào ngày đến hạn hóa đơn, cuối tháng hoặc thời điểm thu hộ tập trung, số lượng giao dịch có thể tăng mạnh. Yêu cầu nghiệp vụ cần xác định:

- **Độ trễ:** đo từ lúc khách hàng xác nhận đến khi ngân hàng ghi nhận, đối tác nhận thông báo, đối tác phân bổ và tiền quyết toán đến tài khoản đối tác. Theo dõi SLA, p95/p99, tỷ lệ pending, tỷ lệ timeout và tuổi khoản chờ.
- **Tính đúng của số dư:** mỗi lệnh chỉ ghi Nợ khách hàng một lần; nghĩa vụ phải trả đối tác khớp tiền gộp đã thu trừ phí/điều chỉnh hợp lệ; số ròng quyết toán không được làm mất dấu tiền gốc.
- **Tính đúng của phân bổ:** một mã giao dịch chỉ được phân bổ một lần vào đúng hóa đơn; một hóa đơn có thể có nhiều lần thanh toán hợp lệ nếu quy tắc cho phép, nhưng phải cộng lũy kế đúng.
- **Retry an toàn:** gửi lại cùng mã lệnh hoặc thông báo không tạo thêm giao dịch thu, dòng phân bổ, phí hay bút toán; hai lệnh độc lập vẫn được ghi nhận riêng.
- **Xử lý đồng thời:** nhiều giao dịch thanh toán cùng một hóa đơn cần kiểm tra số phải thu còn lại; khoản vượt được chuyển thành tiền thừa/chờ xử lý, không tự ghi nhận vượt nghĩa vụ.
- **Kết quả chưa rõ:** timeout không đồng nghĩa thất bại. Tra cứu mã gốc, bút toán, clearing, báo cáo đối tác và trạng thái quyết toán trước khi gửi lại, hoàn hoặc phân bổ.
- **Đối soát:** chạy theo lô và theo giao dịch; so cả số lượng và tổng giá trị, có thể tái dựng từng khoản từ mã gốc đến sao kê.

SLA cần nêu điểm bắt đầu/kết thúc, loại kênh, đồng tiền, ngày nghiệp vụ và phân vị. Không lấy thời gian phản hồi của ngân hàng làm đại diện cho thời gian đối tác đã phân bổ hoặc nhận tiền. Dù tải cao, số dư khách hàng, nghĩa vụ phải trả đối tác và số tiền quyết toán phải chính xác.

## 15. Quy trình xử lý ngoại lệ và trách nhiệm

| Ngoại lệ | Đơn vị chủ trì | Bằng chứng cần có | Kết quả cần ghi nhận |
|---|---|---|---|
| Ngân hàng có, đối tác thiếu | Vận hành thu hộ/ngân hàng phối hợp đối tác | Bút toán, mã giao dịch, báo cáo gửi | Đối tác phân bổ hoặc xác nhận khoản chờ |
| Đối tác có, ngân hàng thiếu | Vận hành ngân hàng phối hợp đối tác | Mã tham chiếu, lệnh khách hàng, clearing | Xác định giao dịch thật, giao dịch kênh khác hoặc báo cáo sai |
| Sai hóa đơn | Ngân hàng và đối tác | Chỉ thị khách hàng, hóa đơn, xác nhận sửa | Điều chỉnh phân bổ có lịch sử |
| Sai số tiền/thu thiếu | Ngân hàng/đối tác theo chặng phát sinh | Số tiền khách hàng xác nhận, bút toán, biểu phí | Thu bổ sung/hoàn phần thừa hoặc điều chỉnh |
| Giao dịch trùng | Ngân hàng chủ trì xác minh mã gốc | Mã lệnh, attempt, bằng chứng xác nhận, bút toán | Chỉ giữ một tác động nếu là retry; giữ cả hai nếu là hai lệnh hợp lệ |
| Lệch phí | Bộ phận quản lý hợp đồng/thu phí | Phiên bản hợp đồng, phép tính phí, chứng từ | Điều chỉnh phí và số quyết toán |
| Lệch cut-off | Vận hành hai bên | Ngày giá trị, giờ chốt, lịch xử lý | Chuyển kỳ có kiểm soát |
| Hoàn/đảo | Ngân hàng và đối tác | Mã hoàn, mã gốc, sao kê và phê duyệt | Điều chỉnh hóa đơn, nghĩa vụ phải trả và số dư |

Mỗi ngoại lệ phải có mã vụ việc, số tiền, đồng tiền, mã giao dịch gốc, nguyên nhân sơ bộ, người phụ trách, thời hạn và trạng thái. Không đóng ngoại lệ chỉ bằng trao đổi miệng; cần bằng chứng trong hồ sơ đối soát.

## 16. Tiêu chí nghiệm thu nghiệp vụ

Chức năng đối soát khoản thu giữa khách hàng, ngân hàng và đối tác được nghiệm thu khi đáp ứng:

1. **Đủ ba nguồn dữ liệu:** có danh sách nghĩa vụ khách hàng, giao dịch/bút toán ngân hàng và báo cáo phân bổ/quyết toán của đối tác.
2. **Liên kết được mã:** mã hóa đơn, mã khách hàng, mã lệnh ngân hàng, mã tham chiếu đối tác, mã lô và mã quyết toán có quan hệ truy vết rõ.
3. **Ghép đúng giao dịch:** ưu tiên khóa duy nhất đã thỏa thuận; không tự ghép chỉ bằng tên hoặc số tiền.
4. **Chuẩn hóa nhất quán:** ngày nghiệp vụ, ngày giá trị, giờ chốt, đồng tiền, trạng thái và quy tắc làm tròn được áp dụng đồng nhất.
5. **Đối chiếu từng khoản:** xác định được giao dịch khớp, thiếu ở ngân hàng, thiếu ở đối tác, sai số tiền, sai hóa đơn, trùng và lệch ngày.
6. **Đối chiếu tổng gộp:** tổng tiền khách hàng thanh toán, tổng ngân hàng ghi nhận và tổng đối tác phân bổ khớp hoặc có giải thích cho từng khoản chênh.
7. **Tính phí chính xác:** phí được tính đúng trên cơ sở theo hợp đồng, đúng phiên bản, miễn giảm, thuế và thời điểm; không tính phí trên retry hoặc giao dịch không đủ điều kiện.
8. **Tính đúng tiền ròng:** tổng thu gộp trừ phí/thuế/điều chỉnh hợp lệ bằng số tiền quyết toán; nghĩa vụ phải trả đối tác được tất toán đúng.
9. **Quản lý khoản chưa phân bổ:** tiền đã nhận nhưng thiếu hóa đơn/tham chiếu được giữ trong tài khoản/trạng thái chờ; không ghi nhận là thu nhập hoặc phân bổ tùy tiện.
10. **Phân biệt retry với hai khoản thu:** cùng mã lệnh gửi lại không tạo ghi Nợ/phân bổ/phí lần hai; hai chỉ thị độc lập có mã và bằng chứng riêng được đối chiếu như hai giao dịch.
11. **Xử lý hoàn/đảo:** khoản hoàn liên kết giao dịch gốc, cập nhật hóa đơn, số dư phải trả, phí và báo cáo đối tác; không xóa lịch sử.
12. **Xử lý timeout:** trạng thái chưa rõ được tra cứu theo mã gốc và đối chiếu bút toán/clearing/đối tác trước khi gửi lại hoặc đóng kỳ.
13. **Đối soát quyết toán:** số gộp, phí, số ròng, mã lô và sao kê chuyển tiền khớp; khoản chưa quyết toán được theo dõi riêng.
14. **Đáp ứng SLA khi tải cao:** đo được độ trễ tiếp nhận, thông báo, phân bổ và quyết toán theo SLA/p95/p99; không có ghi Nợ trùng, phân bổ trùng hoặc sai số dư.
15. **Quản lý ngoại lệ:** mỗi khoản lệch có mã vụ việc, chủ sở hữu, bằng chứng, thời hạn và kết quả; khoản chuyển kỳ vẫn truy vết được.
16. **Có lịch sử kiểm toán:** lưu dữ liệu gốc, kết quả ghép, thay đổi phân bổ, phí, bút toán, phê duyệt, báo cáo và sao kê để tái dựng được từng khoản thu.

## 17. Bài tập tự kiểm tra

Sử dụng lô ở mục 5 làm dữ kiện cơ sở. Mỗi câu dưới đây là một biến thể độc lập; chỉ thay đổi dữ kiện được nêu trong câu đó, không cộng dồn các thay đổi giữa các câu:

1. Ngân hàng có giao dịch B-003 trị giá 500.000 VND nhưng báo cáo đối tác không có INV-103. Xác định trạng thái khoản tiền, dữ liệu cần tra cứu và điều kiện để phân bổ.
2. Đối tác báo INV-104 đã thanh toán 2.000.000 VND nhưng ngân hàng chưa tìm thấy bút toán. Nêu các bước kiểm tra trước khi xác nhận khoản thu.
3. Ứng dụng gửi lại yêu cầu R-001 cùng mã gốc và cùng nội dung sau timeout. Xác định số lần ghi Nợ, số dòng phân bổ và phí được ghi nhận.
4. Khách hàng tạo hai lệnh R-002 và R-003, mỗi lệnh 500.000 VND, có hai xác nhận độc lập nhưng cùng tham chiếu INV-103. Xác định cách ghi nhận khoản thứ hai khi hóa đơn đã được thanh toán đủ.
5. Phí hợp đồng thay đổi từ 0,5% sang 0,6% từ ngày 16/12. Xác định phiên bản phí áp dụng cho lô ngày 15/12 và bằng chứng cần lưu.

Khi trả lời, cần chỉ ra mã giao dịch, số tiền, trạng thái, bút toán hoặc tài khoản chờ, người chịu trách nhiệm và bằng chứng để đóng từng ngoại lệ. Không gộp các tình huống độc lập thành một khoản chênh lệch chung.

## 18. Kết luận

Đối soát thu hộ phải nối được nghĩa vụ khách hàng, giao dịch ngân hàng và khoản đối tác phân bổ/quyết toán. Cần ghép từng khoản theo mã tham chiếu, xác định đúng ngày nghiệp vụ, số tiền gộp, phí, thuế, số ròng và trạng thái. Tổng tiền khớp chỉ là một điều kiện; từng hóa đơn và từng giao dịch cũng phải khớp.

Khoản đã nhận nhưng chưa phân bổ phải được theo dõi như nghĩa vụ chờ xử lý. Retry cùng một lệnh chỉ tạo một tác động tiền, trong khi hai chỉ thị độc lập có thể tạo hai khoản thu hợp lệ dù cùng số tiền và cùng khách hàng. Khi timeout hoặc tải cao, phải tra cứu mã gốc và đối chiếu bút toán, clearing, báo cáo đối tác và quyết toán trước khi ghi nhận lại hoặc đóng kỳ. Cách kiểm soát này giúp số dư khách hàng, nghĩa vụ phải trả đối tác và tiền thực chuyển luôn có thể giải thích và truy vết.
