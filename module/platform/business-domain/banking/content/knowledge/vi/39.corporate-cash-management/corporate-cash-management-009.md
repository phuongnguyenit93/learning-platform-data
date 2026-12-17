# Báo cáo vị thế tiền theo tài khoản và thời điểm trong ngày

Báo cáo vị thế tiền trong ngày cho biết tại một thời điểm xác định, mỗi tài khoản của doanh nghiệp đang có bao nhiêu tiền trên sổ, bao nhiêu tiền có thể sử dụng, bao nhiêu tiền đang bị giữ hoặc chờ xử lý, và những khoản thu/chi nào có thể làm thay đổi vị thế trong phần còn lại của ngày. Báo cáo phục vụ điều hành thanh khoản, quyết định chuyển tiền giữa các tài khoản, chuẩn bị thanh toán và theo dõi nguy cơ thiếu hụt.

**Một con số số dư không đủ để mô tả vị thế tiền.** Số dư sổ cái, số dư khả dụng, số tiền phong tỏa, khoản ghi Nợ/Ghi Có đang chờ, hạn mức thấu chi và số dư theo ngày giá trị có ý nghĩa khác nhau. Báo cáo phải gắn từng số liệu với tài khoản, đồng tiền, thời điểm chốt dữ liệu và trạng thái giao dịch. Nếu không, doanh nghiệp có thể tưởng có đủ tiền để thanh toán trong khi tiền đang bị giữ, hoặc tưởng đã nhận tiền trong khi giao dịch mới chỉ được gửi đi.

Bài này tập trung vào nghiệp vụ lập và sử dụng báo cáo vị thế tiền theo từng tài khoản và thời điểm trong ngày: xác định nguồn dữ liệu, loại số dư, giao dịch trong ngày, nhiều tài khoản/đồng tiền, cash pooling, hạn mức và quyền xem, cảnh báo thanh khoản, retry, tải cao và đối soát. Các số liệu và ngưỡng trong ví dụ là giả định minh họa; quy tắc thực tế phụ thuộc hợp đồng tài khoản, dịch vụ ngân hàng điện tử, sản phẩm quản lý dòng tiền và thỏa thuận của doanh nghiệp.

## 1. Mục đích và phạm vi của báo cáo vị thế tiền

Báo cáo trả lời bốn câu hỏi nghiệp vụ:

1. Tại thời điểm chốt, mỗi tài khoản có bao nhiêu tiền trên sổ và bao nhiêu tiền có thể sử dụng?
2. Những khoản nào đang bị phong tỏa, giữ chỗ, chờ ghi sổ hoặc chưa quyết toán?
3. Trong phần còn lại của ngày, các khoản thu/chi đã xác nhận và dự kiến làm vị thế thay đổi như thế nào?
4. Tài khoản hoặc pháp nhân nào có nguy cơ thiếu tiền, sử dụng thấu chi hoặc giữ tiền dư chưa được điều chuyển?

Báo cáo có thể phục vụ thủ quỹ doanh nghiệp, bộ phận ngân quỹ, kế toán, quản lý tài chính, công ty mẹ và các đơn vị thành viên. Mỗi người chỉ được xem phạm vi tài khoản/pháp nhân theo quyền được cấp.

### 1.1. Báo cáo vị thế khác báo cáo giao dịch

Báo cáo vị thế là ảnh chụp số dư tại một thời điểm. Báo cáo giao dịch liệt kê các khoản phát sinh trong một khoảng thời gian. Hai báo cáo liên kết với nhau nhưng không thay thế nhau.

| Loại báo cáo | Trả lời câu hỏi | Dữ liệu chính |
|---|---|---|
| Vị thế tiền trong ngày | Hiện tại có bao nhiêu tiền và sử dụng được bao nhiêu? | Số dư, hold, pending, hạn mức và thời điểm chốt. |
| Chi tiết giao dịch trong ngày | Tiền đã vào/ra do giao dịch nào? | Mã giao dịch, số tiền, tài khoản, thời điểm, trạng thái và tham chiếu. |
| Dự báo dòng tiền | Cuối ngày hoặc các ngày tới có thể còn bao nhiêu tiền? | Số dư hiện tại, khoản thu/chi đã cam kết và dự kiến. |
| Sao kê cuối ngày | Ngày giao dịch đã được ngân hàng ghi nhận ra sao? | Số dư đầu/cuối ngày và các bút toán đã ghi sổ theo ngày sao kê. |

Không dùng số dư dự báo thay cho số dư thực tế. Không dùng danh sách lệnh đã tạo để kết luận tiền đã được ghi Nợ hoặc Ghi Có.

### 1.2. Phạm vi tài khoản cần xác định

Báo cáo có thể gồm tài khoản thanh toán, tài khoản chuyên thu, tài khoản chuyên chi, tài khoản ký quỹ, tài khoản tiền gửi có kỳ hạn, tài khoản ngoại tệ và tài khoản của các pháp nhân thành viên. Mỗi loại tài khoản có quy tắc sử dụng khác nhau.

Trước khi tổng hợp, phải xác định:

- Pháp nhân sở hữu tài khoản.
- Chủ tài khoản và mã khách hàng doanh nghiệp.
- Ngân hàng, chi nhánh và mã tài khoản.
- Loại tài khoản và mục đích sử dụng.
- Đồng tiền hạch toán.
- Trạng thái hoạt động, phong tỏa hoặc hạn chế giao dịch.
- Có tham gia cash pooling/sweep hay không.
- Hạn mức thấu chi và điều kiện sử dụng.
- Quyền của người dùng đối với tài khoản.

Tài khoản tiền gửi có kỳ hạn không được mặc nhiên cộng vào tiền thanh toán trong ngày nếu chưa đến hạn hoặc không thể tất toán trước hạn. Tiền ký quỹ hoặc tài khoản bị phong tỏa cũng không phải tiền tự do sử dụng.

## 2. Các loại số dư phải phân biệt

Một tài khoản có thể đồng thời có nhiều loại số dư. Tên gọi và cách tính cụ thể có thể khác giữa các ngân hàng, vì vậy báo cáo cần lưu định nghĩa mà ngân hàng cung cấp.

| Loại số dư | Ý nghĩa nghiệp vụ | Cách sử dụng |
|---|---|---|
| Số dư sổ cái (ledger/book balance) | Số tiền đã được ghi nhận vào sổ tài khoản tại thời điểm chốt. | Đối chiếu sao kê và bút toán đã ghi sổ. |
| Số dư khả dụng (available balance) | Số tiền khách hàng có thể sử dụng theo quy tắc tài khoản tại thời điểm chốt. | Quyết định thanh toán, chuyển tiền hoặc rút tiền. |
| Số tiền phong tỏa/giữ chỗ (hold) | Số tiền chưa thể sử dụng do phong tỏa, lệnh chờ, bảo đảm hoặc nghĩa vụ khác. | Giải thích chênh lệch giữa sổ cái và khả dụng. |
| Giao dịch Ghi Nợ đang chờ | Khoản chi đã khởi tạo/được tiếp nhận nhưng chưa được ghi sổ cuối cùng. | Theo dõi dòng tiền sắp ra; xác định đã được hold hay chưa. |
| Giao dịch Ghi Có đang chờ | Khoản thu đang chuyển đến hoặc chờ quyết toán/ghi sổ. | Theo dõi dòng tiền dự kiến; không mặc nhiên tính vào tiền khả dụng. |
| Số dư theo ngày giá trị | Số dư được tính theo ngày giá trị của các giao dịch. | Phân tích hiệu lực tài chính và lãi. |
| Hạn mức thấu chi còn khả dụng | Phần hạn mức thấu chi được phép sử dụng còn lại. | Đánh giá khả năng chi vượt số dư tiền gửi theo hợp đồng. |
| Vị thế dự kiến (projected position) | Số tiền ước tính sau khi cộng/trừ các khoản thu/chi tương lai đủ điều kiện đưa vào dự báo. | Lập kế hoạch thanh khoản; không thay thế số dư thực tế. |

### 2.1. Số dư sổ cái

Từ góc nhìn chủ tài khoản, số dư sổ cái thường được tính từ số dư đầu kỳ cộng các khoản Ghi Có đã hạch toán, trừ các khoản Ghi Nợ đã hạch toán và cộng/trừ các điều chỉnh, đảo giao dịch có hiệu lực.

\[
B_{ledger}(T)=B_{opening}+\sum Credit_{posted}-\sum Debit_{posted}+\sum Adjustments
\]

Trong đó T là thời điểm chốt và các giao dịch phải thuộc cùng phạm vi tài khoản, đồng tiền và cách xác định ngày hạch toán. Không cộng một giao dịch đang pending vào số dư sổ cái.

### 2.2. Số dư khả dụng

Số dư khả dụng phản ánh số tiền có thể sử dụng sau khi tính các khoản giữ và hạn mức được phép dùng. Một cách mô tả minh họa:

\[
B_{available}(T)=B_{ledger}(T)-H(T)-F(T)+OD_{available}(T)
\]

Trong đó:

- \(H(T)\): tổng hold/giữ chỗ chưa được ghi Nợ vào sổ.
- \(F(T)\): các khoản phong tỏa/hạn chế khác chưa nằm trong H.
- \(OD_{available}(T)\): hạn mức thấu chi còn khả dụng được phép sử dụng.

Nếu hold đã được tính trong F thì không được trừ lại trong H. Nếu ngân hàng không cho phép dùng thấu chi cho một loại giao dịch, phần hạn mức đó không được cộng vào khả dụng của giao dịch ấy. Một số ngân hàng còn có quy tắc riêng về tiền đang thu, séc chưa thanh toán hoặc giao dịch có ngày giá trị tương lai.

### 2.3. Giao dịch pending không đồng nghĩa tiền khả dụng

Một khoản chuyển đến có trạng thái đã gửi hoặc đã được ngân hàng gửi tiếp nhưng chưa quyết toán có thể chưa làm tăng số dư khả dụng. Một lệnh chuyển đi có thể đã giữ tiền trước khi được ghi Nợ. Báo cáo cần thể hiện pending riêng và cho biết nó đã được tính vào hold hay chưa.

### 2.4. Số dư theo ngày giá trị

Ngày hạch toán và ngày giá trị có thể khác nhau. Một giao dịch được ghi sổ hôm nay nhưng có ngày giá trị khác có thể ảnh hưởng cách tính lãi hoặc báo cáo theo ngày giá trị. Báo cáo vị thế trong ngày cần nêu rõ đang hiển thị số dư theo ngày hạch toán, ngày giá trị hay cả hai.

Không dùng số dư ngày giá trị để thay thế số dư khả dụng nếu quy tắc ngân hàng xác định khả dụng theo trạng thái ghi sổ và hold.

## 3. Thành phần dữ liệu trên một dòng tài khoản

Mỗi dòng vị thế phải định danh được tài khoản, pháp nhân, đồng tiền, thời điểm chốt và nguồn dữ liệu. Một bảng chỉ có tên tài khoản và số dư là chưa đủ để ra quyết định thanh toán.

| Nhóm thông tin | Trường dữ liệu nên có |
|---|---|
| Chủ thể | Mã khách hàng doanh nghiệp, pháp nhân, đơn vị thành viên, chủ tài khoản. |
| Định danh tài khoản | Mã tài khoản nội bộ, số tài khoản hiển thị theo quyền, ngân hàng, chi nhánh, loại tài khoản. |
| Đồng tiền | Mã tiền tệ, đơn vị làm tròn và quy tắc quy đổi nếu có. |
| Thời điểm | Thời điểm chốt dữ liệu, múi giờ, thời điểm tạo báo cáo, thời điểm nhận dữ liệu mới nhất. |
| Số dư | Số dư đầu ngày, số dư sổ cái, số dư khả dụng, số tiền phong tỏa/hold. |
| Giao dịch | Tổng Ghi Có/Ghi Nợ đã hạch toán, pending incoming/outgoing, giao dịch bị trả lại/đảo. |
| Hạn mức | Hạn mức thấu chi, đã sử dụng, còn khả dụng, ngày hết hiệu lực. |
| Dự báo | Khoản thu/chi đã cam kết, khoản dự kiến, vị thế dự kiến và mức độ tin cậy. |
| Trạng thái | Tài khoản hoạt động, hạn chế, phong tỏa, feed stale, dữ liệu thiếu hoặc đang đối soát. |
| Nguồn | Kênh ngân hàng, mã sao kê/báo cáo, số thứ tự giao dịch hoặc watermark nếu có. |

### 3.1. Mốc thời gian phải hiển thị rõ

Báo cáo nên phân biệt:

- As of: thời điểm mà số dư phản ánh.
- Generated at: thời điểm báo cáo được tạo.
- Received at: thời điểm ngân hàng hoặc hệ thống nhận dữ liệu.
- Last transaction time: thời điểm giao dịch gần nhất được nhận.
- Last reconciled at: thời điểm vị thế được đối chiếu thành công gần nhất.

Ví dụ báo cáo tạo lúc 10:35 nhưng số dư mới nhất chỉ đến 10:20. Không được hiển thị 10:35 như thể dữ liệu đã cập nhật đến thời điểm đó. Phải ghi rõ số liệu có độ trễ 15 phút và áp dụng cảnh báo nếu vượt ngưỡng freshness đã thỏa thuận.

### 3.2. Tài khoản đóng hoặc bị hạn chế

Tài khoản đã đóng vẫn có thể xuất hiện trong báo cáo lịch sử nhưng không được tính vào tiền khả dụng hiện tại. Tài khoản bị phong tỏa toàn bộ, hạn chế Ghi Nợ hoặc hạn chế Ghi Có phải có trạng thái rõ ràng. Không chỉ hiển thị số dư bằng 0 vì có thể khiến người dùng tưởng tài khoản hoạt động bình thường.

## 4. Thời điểm chốt và độ mới dữ liệu trong ngày

Vị thế tiền thay đổi liên tục. Một báo cáo có thể là ảnh chụp theo lịch (ví dụ 09:00, 10:00, 11:00) hoặc cập nhật theo sự kiện/gần thời gian thực. Cần xác định tần suất, cut-off, múi giờ và độ trễ chấp nhận được cho từng loại tài khoản/kênh.

| Khái niệm thời gian | Ý nghĩa |
|---|---|
| Thời điểm giao dịch | Khi khách hoặc bên chuyển tiền khởi tạo chỉ thị. |
| Thời điểm ngân hàng tiếp nhận | Khi ngân hàng nhận được chỉ thị hoặc thông điệp. |
| Thời điểm hạch toán | Khi bút toán được ghi vào sổ tài khoản. |
| Ngày giá trị | Ngày hiệu lực tài chính theo quy tắc tài khoản/giao dịch. |
| Thời điểm quyết toán | Khi tiền được quyết toán giữa các bên/ngân hàng nếu có bước clearing. |
| Thời điểm snapshot | Mốc dữ liệu được dùng để tính vị thế. |
| Thời điểm tạo báo cáo | Khi hệ thống tổng hợp và phát hành báo cáo. |

### 4.1. Ảnh chụp theo thời điểm

Ví dụ doanh nghiệp yêu cầu báo cáo lúc 09:00, 12:00 và 16:00. Mỗi ảnh chụp cần lưu mốc as-of và phiên bản dữ liệu. Nếu giao dịch đến muộn có ngày hạch toán hoặc ngày giá trị thuộc thời điểm trước snapshot, báo cáo phải có khả năng truy nguyên việc điều chỉnh.

Không ghi đè snapshot cũ khiến người dùng không thể biết tại 12:00 họ đã nhìn thấy số liệu nào. Nếu cần tái lập, tạo phiên bản điều chỉnh có dấu thời gian và lý do.

### 4.2. Giao dịch đến muộn và cập nhật hồi tố

Ngân hàng có thể gửi giao dịch muộn do clearing, mạng hoặc xử lý cuối ngày. Khi giao dịch đến sau snapshot:

- Giữ nguyên ảnh chụp đã phát hành và lưu phiên bản.
- Ghi nhận giao dịch vào thời điểm nhận thực tế.
- Xác định ngày hạch toán/ngày giá trị theo dữ liệu ngân hàng.
- Tính lại vị thế hiện tại.
- Nếu giao dịch ảnh hưởng snapshot lịch sử, tạo điều chỉnh/ghi chú thay vì âm thầm thay số liệu đã sử dụng.
- Thông báo người dùng nếu vị thế đã dùng để ra quyết định bị thay đổi trọng yếu.

### 4.3. Múi giờ và cut-off

Tài khoản trong nước và tài khoản nước ngoài có thể dùng múi giờ khác nhau. Báo cáo tập đoàn cần lưu múi giờ của tài khoản/ngân hàng và múi giờ hiển thị chung. Không đổi ngày giao dịch sang múi giờ tập đoàn mà làm mất thời điểm ngân hàng thực tế nhận lệnh.

## 5. Nguồn dữ liệu và cách đọc thông tin ngân hàng gửi

Nguồn chính là dữ liệu số dư và giao dịch do ngân hàng cung cấp qua kênh doanh nghiệp, host-to-host, API, file sao kê hoặc cổng ngân hàng điện tử. Phạm vi và tần suất phụ thuộc dịch vụ đã đăng ký.

| Nguồn | Dữ liệu thường nhận | Lưu ý nghiệp vụ |
|---|---|---|
| Báo cáo số dư trong ngày | Số dư tại một hoặc nhiều thời điểm. | Xác định as-of, loại số dư và tần suất cập nhật. |
| Báo cáo giao dịch trong ngày | Các giao dịch Ghi Nợ/Ghi Có và trạng thái. | Kiểm tra giao dịch đã hạch toán hay chỉ đang chờ. |
| Thông báo ghi Nợ/Ghi Có | Sự kiện giao dịch riêng lẻ. | Có thể đến trước hoặc sau snapshot; cần chống ghi nhận trùng. |
| Sao kê cuối ngày | Số dư đầu/cuối ngày và giao dịch đã ghi sổ. | Dùng đối soát kết thúc ngày. |
| ERP/TMS của doanh nghiệp | Lệnh thanh toán, khoản thu/chi dự kiến, hóa đơn và nghĩa vụ. | Phân biệt dữ liệu kế hoạch với dữ liệu ngân hàng đã xác nhận. |

Nếu ngân hàng cung cấp chuẩn thông điệp ISO 20022, doanh nghiệp có thể nhận báo cáo tài khoản trong ngày camt.052, sao kê cuối ngày camt.053 và thông báo ghi Nợ/Ghi Có camt.054. Việc sử dụng từng loại phụ thuộc dịch vụ ngân hàng cung cấp; tên chuẩn không tự bảo đảm dữ liệu đã cập nhật tức thời hoặc có đủ trường doanh nghiệp cần.

### 5.1. Kiểm tra trạng thái giao dịch

Các trạng thái thường gặp có thể gồm:

- Initiated/Created: khách đã tạo lệnh.
- Accepted/Received: ngân hàng đã tiếp nhận.
- Pending/Processing: đang xử lý.
- Booked/Posted: đã ghi sổ tài khoản.
- Settled: đã quyết toán theo trạng thái/kênh được xác định.
- Rejected/Failed: bị từ chối hoặc thất bại.
- Returned: tiền bị trả lại sau khi đã chuyển đi.
- Reversed/Cancelled: giao dịch bị đảo hoặc hủy theo nghiệp vụ.

Tên trạng thái thực tế phụ thuộc ngân hàng. Phải có bảng ánh xạ giữa trạng thái ngân hàng và trạng thái báo cáo. Không gộp accepted, pending, booked và settled thành một trạng thái “thành công”.

### 5.2. Nguồn dữ liệu không đồng bộ

Số dư và giao dịch có thể đến từ hai luồng khác nhau. Nếu snapshot số dư đến trước thông báo giao dịch, hoặc ngược lại, không cộng/trừ giao dịch vào snapshot lần nữa khi snapshot đã bao gồm nó. Cần dùng thời điểm chốt, số thứ tự, mã tham chiếu hoặc watermark để xác định giao dịch đã nằm trong số dư hay chưa.

## 6. Tính vị thế tài khoản trong ngày

Vị thế cần được tính theo từng tài khoản và đồng tiền trước khi tổng hợp. Các khoản pending, hold và dự báo phải được trình bày riêng để người dùng không nhầm tiền hiện có với tiền sẽ có.

### 6.1. Cầu nối số dư sổ cái

Với một tài khoản và một khoảng từ đầu ngày đến thời điểm T:

\[
B_{ledger}(T)=B_{opening}+\sum Credit_{posted}-\sum Debit_{posted}+\sum Adjustments
\]

Bảng cầu nối cần chỉ ra:

- Số dư đầu ngày theo sao kê/ảnh chụp đầu ngày.
- Tổng Ghi Có đã hạch toán.
- Tổng Ghi Nợ đã hạch toán.
- Các giao dịch đảo, hoàn, điều chỉnh.
- Số dư sổ cái tại thời điểm T.

Nếu phép tính không khớp số dư ngân hàng cung cấp, đánh dấu sai lệch và tra soát. Không tự thêm một khoản điều chỉnh không có mã tham chiếu để làm cho tổng bằng nhau.

### 6.2. Cầu nối số dư khả dụng

Một cách mô tả:

\[
B_{available}=B_{ledger}-H-F+OD_{available}
\]

Báo cáo phải nêu H và F gồm những loại nào. Nếu hold cho lệnh thanh toán đã nằm trong số dư phong tỏa, không trừ thêm khoản pending debit tương ứng. Nếu hạn mức thấu chi chỉ áp dụng cho thanh toán được phép, cần trình bày available balance theo loại giao dịch hoặc nêu rõ hạn mức đó có được tính hay không.

### 6.3. Vị thế dự kiến trong ngày

Vị thế dự kiến cần tách khoản đã cam kết với khoản chỉ là dự báo. Một công thức minh họa cho vị thế sau các dòng tiền còn lại:

\[
B_{projected}=B_{available}+I_{eligible}-O_{not\ reserved}
\]

Trong đó:

- \(I_{eligible}\): khoản thu dự kiến đủ điều kiện đưa vào kịch bản, chưa nằm trong số dư khả dụng.
- \(O_{not\ reserved}\): khoản chi tương lai chưa ghi Nợ và chưa bị hold.
- Các khoản đã ghi sổ hoặc đã giữ chỗ không được cộng/trừ lần nữa.

Nên trình bày ít nhất ba lớp:

1. Actual: số dư sổ cái và khả dụng tại thời điểm chốt.
2. Committed: giao dịch đã được xác nhận hoặc nghĩa vụ chi/thu có độ chắc chắn cao.
3. Forecast: khoản dự báo từ ERP/TMS, hóa đơn, lịch lương, thuế và kế hoạch kinh doanh.

Không cộng mọi khoản dự báo vào số dư khả dụng. Một hóa đơn dự kiến thu không phải tiền đã nhận; một lệnh thanh toán mới tạo không nhất thiết là tiền đã ra khỏi tài khoản.

## 7. Báo cáo nhiều tài khoản và nhiều đồng tiền

Doanh nghiệp có thể có nhiều tài khoản ở nhiều ngân hàng, chi nhánh, pháp nhân và quốc gia. Báo cáo tập đoàn cần cho phép xem tổng quan nhưng vẫn giữ khả năng truy ngược đến từng tài khoản.

### 7.1. Tổng hợp theo pháp nhân, ngân hàng và đồng tiền

Có thể tổng hợp theo:

- Pháp nhân sở hữu tài khoản.
- Tập đoàn/công ty mẹ.
- Ngân hàng và chi nhánh.
- Loại tài khoản: thu, chi, ký quỹ, tiền gửi có kỳ hạn.
- Đồng tiền.
- Mục đích sử dụng.
- Vị thế actual/committed/forecast.
- Thời điểm snapshot.

Không cộng trực tiếp VND, USD, EUR thành một số tổng duy nhất. Nếu cần số tổng quy đổi, phải chọn đồng tiền báo cáo, tỷ giá, thời điểm tỷ giá và cách xử lý chênh lệch. Số quy đổi là chỉ tiêu quản trị, không thay thế số dư gốc của từng tài khoản.

### 7.2. Ví dụ tổng hợp theo đồng tiền

Giả sử tại 10:30 doanh nghiệp có:

| Tài khoản | Pháp nhân | Đồng tiền | Số dư sổ cái | Hold/phong tỏa | OD còn khả dụng | Số dư khả dụng |
|---|---|---|---:|---:|---:|---:|
| A-001 | Công ty mẹ | VND | 12.000.000.000 | 2.500.000.000 | 1.000.000.000 | 10.500.000.000 |
| A-002 | Công ty con 1 | VND | 4.000.000.000 | 800.000.000 | 0 | 3.200.000.000 |
| A-003 | Công ty con 2 | USD | 100.000 | 10.000 | 0 | 90.000 |

Theo giả định, tổng khả dụng VND là 13,7 tỷ VND. Tài khoản USD còn 90.000 USD. Không cộng 13,7 tỷ VND với 90.000 USD nếu chưa quy đổi theo tỷ giá và thời điểm đã chọn.

### 7.3. Tổng tập đoàn không đồng nghĩa tiền có thể chuyển tự do

Tiền thuộc các pháp nhân khác nhau có thể bị giới hạn bởi hợp đồng vay nội bộ, quy định ngoại hối, thuế, quy định chuyển tiền xuyên biên giới hoặc điều kiện của ngân hàng. Báo cáo có thể hiển thị tổng tập đoàn nhưng không được coi mọi số dư là có thể điều chuyển tức thời giữa mọi công ty.

### 7.4. Tài khoản chuyên thu/chuyên chi

Tài khoản chuyên thu có thể nhận tiền nhưng không cho phép thanh toán trực tiếp; tài khoản chuyên chi có thể được cấp nguồn theo lịch. Báo cáo cần thể hiện mục đích và quyền giao dịch để người dùng không lấy số dư tài khoản chuyên thu làm tiền có thể chi ngay.

## 8. Cash pooling và điều chuyển tiền nội bộ

Cash pooling giúp tập trung hoặc tối ưu số dư giữa nhiều tài khoản. Báo cáo vị thế phải phân biệt chuyển tiền thực tế (physical pooling) với bù trừ số dư tính lãi (notional pooling).

### 8.1. Physical pooling / zero balancing

Trong zero balancing, tiền từ tài khoản thành viên được chuyển thực tế về tài khoản trung tâm theo lịch/quy tắc. Khi báo cáo:

- Tài khoản nguồn có giao dịch Ghi Nợ chuyển sweep.
- Tài khoản trung tâm có giao dịch Ghi Có tương ứng.
- Mỗi giao dịch có mã tham chiếu liên kết.
- Tổng tiền trong nhóm sau khi loại các chuyển nội bộ phải khớp.
- Phải tính thời gian chuyển và trạng thái pending giữa các tài khoản.

Nếu nguồn đã bị ghi Nợ nhưng tài khoản trung tâm chưa Ghi Có, vị thế nhóm có thể tạm thời giảm hoặc có khoản đang chuyển. Không ghi nhận tiền đã tập trung hoàn tất chỉ vì lệnh sweep được tạo.

### 8.2. Target balancing

Trong target balancing, hệ thống điều chuyển để đưa tài khoản về số dư mục tiêu, ví dụ duy trì 500 triệu VND. Phần vượt mục tiêu được chuyển về tài khoản trung tâm; nếu thiếu thì nhận bổ sung. Báo cáo cần thể hiện:

- Số dư trước sweep.
- Mức target.
- Số tiền dự kiến chuyển.
- Số tiền đã chuyển.
- Số dư sau sweep.
- Phí và lãi liên quan nếu có.
- Giao dịch đang pending hoặc bị từ chối.

### 8.3. Notional pooling

Notional pooling thường bù trừ số dư để tính lãi/chi phí theo thỏa thuận mà không nhất thiết chuyển tiền thực tế giữa tài khoản. Báo cáo phải hiển thị số dư thực của từng tài khoản riêng; khoản bù trừ tính lãi chỉ là chỉ tiêu của nhóm pooling. Không cộng một khoản notional credit vào số dư tiền mặt của tài khoản.

### 8.4. Không đếm trùng tiền trong báo cáo tập đoàn

Khi sweep từ tài khoản thành viên sang tài khoản trung tâm, tổng số dư tài khoản riêng lẻ có thể được giữ nguyên sau khi cả hai bút toán đã ghi nhận, nhưng nếu báo cáo đồng thời hiển thị số dư tài khoản thành viên trước sweep và số dư tài khoản trung tâm sau sweep thì có thể đếm trùng. Cần dùng cùng thời điểm snapshot và cùng trạng thái giao dịch để tổng hợp.

### 8.5. Điều kiện điều chuyển và phê duyệt

Điều chuyển tiền có thể phụ thuộc:

- Hợp đồng cash pooling và phạm vi tài khoản tham gia.
- Pháp nhân sở hữu tài khoản nguồn/đích.
- Đồng tiền và quy tắc quy đổi.
- Số dư tối thiểu hoặc target balance.
- Hạn mức giao dịch và hạn mức thấu chi.
- Người lập lệnh, người duyệt và cấp phê duyệt.
- Thời gian cut-off và ngày làm việc.
- Hạn chế pháp lý, thuế và ngoại hối.

Báo cáo vị thế chỉ cung cấp dữ liệu ra quyết định. Nếu người dùng khởi tạo sweep từ báo cáo, lệnh vẫn phải qua quyền và phê duyệt của sản phẩm; quyền xem báo cáo không tự động là quyền chuyển tiền.

## 9. Cảnh báo thanh khoản và ngưỡng số dư

Báo cáo có thể tạo cảnh báo khi số dư khả dụng thấp, sử dụng thấu chi gần hết, giao dịch lớn đang chờ hoặc dữ liệu không cập nhật đúng hạn. Mỗi cảnh báo cần có ngưỡng, phạm vi, thời điểm, nguyên nhân và người xử lý.

| Cảnh báo | Điều kiện minh họa | Hành động nghiệp vụ |
|---|---|---|
| Số dư khả dụng thấp | Khả dụng dưới ngưỡng tối thiểu của tài khoản. | Xem dòng tiền đến, điều chuyển hoặc bố trí nguồn. |
| Sử dụng thấu chi cao | Tỷ lệ sử dụng vượt ngưỡng cảnh báo. | Kiểm tra khoản chi, hạn mức còn lại và kế hoạch nộp tiền. |
| Dòng tiền ra lớn đang chờ | Pending outgoing vượt ngưỡng giá trị. | Xác minh lệnh, hold và thời điểm quyết toán. |
| Khoản thu dự kiến bị trễ | Khoản thu cam kết chưa đến sau thời gian dự kiến. | Tra soát bên trả/ngân hàng gửi. |
| Dữ liệu stale | Thời điểm nhận dữ liệu cũ hơn ngưỡng freshness. | Không ra quyết định dựa trên vị thế chưa cập nhật; yêu cầu làm mới/tra soát. |
| Sai lệch đối soát | Cầu nối số dư không khớp. | Khoanh vùng giao dịch và xử lý ngoại lệ. |
| Tài khoản bị hạn chế | Trạng thái tài khoản thay đổi. | Ngăn sử dụng số dư bị hạn chế và thông báo người có quyền. |

### 9.1. Ngưỡng theo tài khoản và thời điểm

Ngưỡng không nên áp dụng một giá trị chung cho mọi tài khoản. Tài khoản trả lương có thể cần số dư cao trước ngày trả lương; tài khoản thu có thể có số dư thấp trong phần lớn ngày; tài khoản ký quỹ không được đánh giá như tài khoản thanh toán.

Ngưỡng có thể phụ thuộc pháp nhân, đồng tiền, ngày trong tuần, lịch trả lương, cut-off, mùa vụ và nghĩa vụ thanh toán đã biết. Lưu phiên bản ngưỡng và người phê duyệt thay đổi.

### 9.2. Cảnh báo không tự tạo lệnh chuyển tiền

Khi số dư thấp, hệ thống có thể đề xuất điều chuyển nhưng không tự thực hiện nếu chưa có ủy quyền. Nếu có sweep tự động theo hợp đồng, phải kiểm tra điều kiện kích hoạt, giới hạn, tài khoản đích, số tiền tối đa và quyền phê duyệt đã được thiết lập trước.

## 10. Ví dụ vị thế tiền lúc 10:30

Dữ kiện giả định tại thời điểm snapshot 10:30, múi giờ ICT:

- Tài khoản A-001 bằng VND có số dư sổ cái 12 tỷ.
- Hold tổng cộng 2,5 tỷ; trong đó 1,5 tỷ là lệnh chuyển đi đã giữ tiền và 1 tỷ là khoản phong tỏa khác.
- Hạn mức thấu chi còn khả dụng là 1 tỷ.
- Có khoản chuyển đến 3 tỷ đang pending, chưa được tính vào số dư khả dụng.
- Có khoản chi dự kiến 2 tỷ trong ngày, chưa được ghi Nợ và chưa được giữ tiền.
- Tài khoản A-002 bằng VND có số dư sổ cái 4 tỷ, hold 800 triệu, không có thấu chi.
- Tài khoản A-003 bằng USD có số dư sổ cái 100.000 USD, hold 10.000 USD.

### 10.1. Tính số dư khả dụng

Tài khoản A-001:

\[
12-2,5+1=10,5\ \text{tỷ VND}
\]

Tài khoản A-002:

\[
4-0,8=3,2\ \text{tỷ VND}
\]

Tài khoản A-003:

\[
100.000-10.000=90.000\ \text{USD}
\]

### 10.2. Vị thế dự kiến của tài khoản A-001

Khoản chuyển đến 3 tỷ được đưa vào kịch bản committed khi có đủ bằng chứng xác nhận và chưa nằm trong số dư khả dụng. Khoản chi dự kiến 2 tỷ chưa được hold nên có thể trừ trong dự báo. Hold 1,5 tỷ cho lệnh chuyển đi đã được phản ánh trong số dư khả dụng; không trừ lại lần nữa.

Vị thế dự kiến khả dụng gồm cả phần thấu chi còn lại:

\[
10,5+3-2=11,5\ \text{tỷ VND}
\]

Vị thế tiền mặt dự kiến, chưa tính thấu chi:

\[
12-2,5+3-2=10,5\ \text{tỷ VND}
\]

Báo cáo nên trình bày cả hai chỉ tiêu hoặc ghi rõ projected position đã bao gồm hạn mức thấu chi. Nếu khoản chuyển đến 3 tỷ chỉ là lệnh được khởi tạo, chưa có xác nhận đủ tin cậy, phải để ở kịch bản forecast/uncertain thay vì committed.

### 10.3. Bảng báo cáo mẫu

| Tài khoản | Currency | Ledger | Hold | OD available | Available | Pending in | Planned out | Projected available |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A-001 | VND | 12.000.000.000 | 2.500.000.000 | 1.000.000.000 | 10.500.000.000 | 3.000.000.000 | 2.000.000.000 | 11.500.000.000 |
| A-002 | VND | 4.000.000.000 | 800.000.000 | 0 | 3.200.000.000 | 0 | 0 | 3.200.000.000 |
| A-003 | USD | 100.000 | 10.000 | 0 | 90.000 | 0 | 0 | 90.000 |

Không cộng trực tiếp các giá trị VND và USD. Bảng phải có thêm as-of 10:30 ICT, generated-at, last-updated-at, nguồn ngân hàng và trạng thái freshness.

## 11. Phân biệt một lệnh chuyển tiền gửi lại với hai lệnh hợp lệ

Báo cáo vị thế có thể nhận nhiều thông điệp cho cùng một giao dịch. Đồng thời, một doanh nghiệp có thể chủ động lập hai lệnh chuyển tiền riêng cùng số tiền từ một tài khoản. Phải phân biệt hai tình huống vì tác động lên số dư và số dư khả dụng khác nhau.

**Retry cùng một lệnh** là cùng chỉ thị thanh toán được gửi lại do timeout hoặc không nhận được phản hồi. Các lần gửi phải liên kết với mã lệnh gốc/End-to-End ID và chỉ tạo một tác động tài chính.

**Hai lệnh hợp lệ** là hai chỉ thị độc lập, có mã lệnh riêng, được phê duyệt riêng và ngân hàng chấp nhận thực hiện. Dù cùng tài khoản nguồn, người nhận, số tiền và thời điểm gần nhau, cả hai đều làm giảm tiền nếu đã ghi Nợ.

| Tiêu chí | Retry cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Mã chỉ thị | Cùng mã lệnh gốc/End-to-End ID. | Hai mã chỉ thị riêng. |
| Ý định khách hàng | Một lần thanh toán, gửi lại do chưa rõ kết quả. | Hai khoản thanh toán riêng. |
| Bằng chứng ngân hàng | Một giao dịch được ghi nhận; thông điệp có thể được truyền lại. | Hai giao dịch có tham chiếu/booking riêng. |
| Tác động số dư | Chỉ một lần Ghi Nợ hoặc một hold cho cùng nghĩa vụ. | Hai lần Ghi Nợ hoặc hai hold riêng. |
| Xử lý báo cáo | Loại trùng thông điệp, giữ một sự kiện kinh tế. | Giữ cả hai giao dịch, không gộp chỉ vì giống số tiền. |

### 11.1. Ví dụ retry cùng một lệnh

Tài khoản có số dư sổ cái 12 tỷ VND. Doanh nghiệp gửi lệnh PAY-7001 chuyển 2 tỷ. Ngân hàng đã tiếp nhận và giữ tiền nhưng phản hồi bị timeout. Kênh gửi lại cùng PAY-7001.

Kết quả đúng:

- Một lệnh kinh tế 2 tỷ.
- Một hold 2 tỷ nếu ngân hàng đã giữ tiền.
- Khi ghi sổ, chỉ một lần Ghi Nợ 2 tỷ.
- Số dư sổ cái sau ghi Nợ còn 10 tỷ.
- Số dư khả dụng không giảm thêm lần thứ hai do retry.
- Báo cáo lưu các lần truyền thông điệp nhưng liên kết về một giao dịch gốc.

Nếu ngân hàng gửi hai thông báo giao dịch giống nhau cho cùng booking reference, phải chống ghi nhận trùng ở lớp sự kiện/báo cáo. Không được làm số dư giảm hai lần chỉ vì feed gửi lại thông điệp.

### 11.2. Ví dụ hai lệnh hợp lệ cùng tài khoản

Tài khoản có số dư sổ cái 12 tỷ VND. Doanh nghiệp tạo hai lệnh độc lập:

- PAY-7002: chuyển 2 tỷ.
- PAY-7003: chuyển 2 tỷ.

Hai lệnh được duyệt, có mã tham chiếu riêng và ngân hàng thực hiện cả hai. Kết quả khi cả hai đã ghi Nợ:

- Tổng tiền ra: 4 tỷ.
- Số dư sổ cái còn 8 tỷ.
- Nếu cả hai mới được giữ tiền, số dư khả dụng giảm 4 tỷ trong khi số dư sổ cái chưa giảm.
- Không được coi PAY-7003 là retry của PAY-7002 chỉ vì cùng số tiền, tài khoản hoặc người nhận.

### 11.3. Không chống trùng chỉ bằng số tiền và thời gian

Hai lệnh cùng số tiền trong cùng phút vẫn có thể hợp lệ. Một lệnh retry có thể được gửi lại sau nhiều phút với message ID khác nhưng cùng mã lệnh kinh tế. Cần đối chiếu End-to-End ID, mã lệnh nguồn, booking reference, tài khoản, đồng tiền, người nhận và trạng thái cuối.

### 11.4. Trạng thái giữ tiền và ghi Nợ

Một lệnh chuyển tiền có thể làm giảm số dư khả dụng ngay khi hold được tạo, nhưng chỉ làm giảm số dư sổ cái khi bút toán Ghi Nợ được ghi nhận. Khi hold được giải phóng do lệnh thất bại, số dư khả dụng tăng lại. Nếu lệnh đã Ghi Nợ rồi bị trả lại, phải có giao dịch Ghi Có hoàn trả/return tương ứng; không chỉ xóa dòng Ghi Nợ khỏi lịch sử.

## 12. Tài khoản có hạn mức thấu chi và hạn mức giao dịch

Báo cáo cần phân biệt hạn mức thấu chi, hạn mức giao dịch và hạn mức phê duyệt của người dùng.

| Loại hạn mức | Ý nghĩa | Cách thể hiện |
|---|---|---|
| Hạn mức thấu chi | Số tiền tài khoản được phép âm theo hợp đồng. | Tổng hạn mức, đã sử dụng, còn khả dụng, ngày hết hiệu lực và lãi suất. |
| Hạn mức chuyển tiền | Giới hạn số tiền hoặc tổng giao dịch theo ngày/kênh. | Hạn mức còn lại trong ngày, theo người dùng/tài khoản. |
| Hạn mức phê duyệt | Ngưỡng mà một hoặc nhiều người được quyền duyệt. | Người duyệt, cấp duyệt, số tiền tối đa và quy tắc đồng phê duyệt. |
| Hạn mức sweep | Giới hạn điều chuyển tự động/thủ công theo thỏa thuận. | Số tiền tối đa, target, tài khoản nguồn/đích và thời gian hiệu lực. |

Số dư khả dụng có thể bao gồm thấu chi còn lại nhưng không đồng nghĩa người dùng có quyền chuyển toàn bộ số đó. Lệnh thanh toán vẫn phải đáp ứng hạn mức giao dịch, quyền phê duyệt, hạn chế tài khoản và điều kiện sản phẩm.

### 12.1. Ví dụ hạn mức thấu chi

Tài khoản có số dư sổ cái 200 triệu VND, hold 50 triệu, hạn mức thấu chi 500 triệu đã sử dụng 100 triệu. Hạn mức thấu chi còn 400 triệu.

Theo cách tính minh họa:

\[
B_{available}=200-50+400=550\ \text{triệu VND}
\]

Nếu người dùng chỉ có hạn mức phê duyệt 300 triệu, họ không được tự duyệt một lệnh 400 triệu dù số dư khả dụng theo tài khoản là 550 triệu. Có thể cần người duyệt cấp cao hơn theo ma trận quyền.

### 12.2. Hạn mức thấu chi sắp hết hiệu lực

Báo cáo cần cảnh báo ngày hết hạn, hạn mức được gia hạn hay chưa, khoản lãi/phí và ảnh hưởng đến projected position. Không cộng hạn mức đã hết hiệu lực hoặc đang bị đình chỉ vào số tiền có thể sử dụng.

## 13. Quyền xem báo cáo và quyền thực hiện giao dịch

Thông tin vị thế tiền là dữ liệu tài chính nhạy cảm. Quyền xem cần theo pháp nhân, tài khoản, đồng tiền, loại thông tin và vai trò. Một người có quyền xem tổng hợp không nhất thiết được xem số tài khoản đầy đủ hoặc chi tiết mọi giao dịch.

| Vai trò | Quyền có thể được cấp | Kiểm soát |
|---|---|---|
| Treasury group | Xem vị thế tổng hợp toàn tập đoàn. | Chỉ xem pháp nhân/tài khoản trong phạm vi được ủy quyền. |
| Treasury subsidiary | Xem tài khoản của pháp nhân mình. | Không tự mở rộng sang đơn vị khác. |
| Kế toán | Xem số dư, giao dịch và sao kê phục vụ đối chiếu. | Hạn chế dữ liệu không liên quan và quyền sửa. |
| Người lập lệnh | Xem tài khoản nguồn/đích được phép và số dư cần thiết. | Không tự phê duyệt lệnh vượt quyền. |
| Người phê duyệt | Xem thông tin cần để duyệt giao dịch. | Áp dụng hạn mức và nguyên tắc maker-checker. |
| Kiểm toán/kiểm soát | Xem lịch sử và bằng chứng theo phạm vi. | Quyền đọc, có nhật ký truy cập. |

Báo cáo cần ghi nhận ai đã xem, tải xuống, xuất dữ liệu hoặc thực hiện hành động từ báo cáo. Dữ liệu xuất ra phải tuân theo quyền tương tự màn hình; không cho phép người dùng tải toàn bộ tài khoản tập đoàn nếu chỉ có quyền xem một công ty con.

## 14. Phí và tác động tài chính liên quan đến vị thế tiền

Báo cáo vị thế có thể giúp nhận diện phí tài khoản, phí giao dịch, phí sweep, lãi thấu chi và phí chuyển đổi ngoại tệ. Các khoản này cần phân biệt với tiền đang bị hold hoặc nghĩa vụ thanh toán chính.

| Khoản mục | Tác động đến vị thế | Nội dung cần theo dõi |
|---|---|---|
| Phí quản lý tài khoản | Ghi Nợ tài khoản theo kỳ thu. | Biểu phí, ngày thu, thuế và tài khoản chịu phí. |
| Phí chuyển tiền | Làm giảm số dư khi được thu. | Loại phí, người chịu phí, phí ngân hàng trung gian. |
| Phí cash pooling/sweep | Có thể phát sinh theo giao dịch hoặc kỳ. | Tài khoản chịu phí và căn cứ tính. |
| Lãi thấu chi | Làm tăng chi phí và có thể bị ghi Nợ theo kỳ. | Dư nợ, số ngày, lãi suất và ngày giá trị. |
| Lãi tiền gửi | Làm tăng thu nhập; ngày ghi Có có thể khác ngày tính lãi. | Số dư tính lãi, kỳ tính, thuế và ngày ghi Có. |
| Phí chuyển đổi ngoại tệ | Làm thay đổi số tiền quy đổi thực nhận. | Tỷ giá, spread, phí và thời điểm áp dụng. |

Không cộng khoản lãi dự thu vào số dư khả dụng trước khi được ghi Có. Không coi phí dự kiến là giao dịch đã ghi Nợ; trình bày riêng trong phần forecast/committed theo trạng thái.

## 15. Đối soát vị thế trong ngày

Đối soát giúp chứng minh số dư trong báo cáo khớp với dữ liệu ngân hàng và giải thích được các khoản pending, hold, đảo giao dịch và cập nhật muộn.

### 15.1. Đối soát số dư sổ cái

Với từng tài khoản:

\[
B_{opening}+Credits_{posted}-Debits_{posted}+Adjustments=B_{ledger}(T)
\]

Đối chiếu với số dư snapshot do ngân hàng gửi. Nếu có sai lệch, phân loại theo giao dịch thiếu, giao dịch trùng, thông điệp đến muộn, ngày giá trị khác, đảo giao dịch hoặc điều chỉnh ngân hàng.

### 15.2. Đối soát số dư khả dụng

Đối chiếu số dư khả dụng với:

- Số dư sổ cái.
- Danh sách hold/authorization.
- Phong tỏa pháp lý hoặc phong tỏa theo hợp đồng.
- Hạn mức thấu chi còn hiệu lực.
- Giao dịch pending đã hoặc chưa được tính vào hold.
- Các khoản tiền đang thu/đang chuyển có quy tắc khả dụng riêng.

Không lấy tổng pending outgoing trừ khỏi available nếu cùng khoản đã nằm trong hold. Không cộng pending incoming vào available nếu ngân hàng chưa xác nhận có thể sử dụng.

### 15.3. Đối soát giao dịch theo mã tham chiếu

Mỗi giao dịch nên có các mã để liên kết:

- Payment instruction ID/End-to-End ID.
- Bank transaction ID/booking reference.
- Message ID của thông điệp.
- Account ID.
- Số tiền và đồng tiền.
- Ngày hạch toán và ngày giá trị.
- Trạng thái cuối.
- Mã giao dịch gốc nếu là retry, return hoặc reversal.

Nếu thông điệp bị gửi lại nhưng cùng một giao dịch gốc, chỉ ghi nhận một tác động kinh tế. Nếu hai giao dịch có mã lệnh riêng và có hai booking reference hợp lệ, phải ghi nhận hai khoản.

### 15.4. Giao dịch chưa rõ kết quả cuối ngày

Danh sách pending/unknown cần có:

- Tài khoản nguồn/đích.
- Mã lệnh gốc và các lần gửi lại.
- Số tiền, đồng tiền và người thụ hưởng.
- Thời điểm gửi/nhận gần nhất.
- Trạng thái ngân hàng và mã tham chiếu.
- Hold đang tồn tại hay đã giải phóng.
- Bút toán Ghi Nợ/Ghi Có đã có hay chưa.
- Người/đơn vị xử lý và thời hạn tra soát.

Không đóng đối soát bằng cách giả định mọi timeout đều thất bại hoặc đều thành công. Phải truy vấn trạng thái ngân hàng và sổ tài khoản.

### 15.5. Đối soát cuối ngày

Snapshot intraday là dữ liệu tạm thời theo từng mốc. Cuối ngày, đối chiếu với sao kê cuối ngày, giao dịch đã hạch toán, giao dịch đảo/return và các hold còn tồn tại. Các khoản chưa quyết toán phải được chuyển sang danh sách theo dõi ngày kế tiếp với mã tham chiếu và chủ sở hữu xử lý.

## 16. Tải cao, độ trễ và tính đúng của vị thế

Vào thời điểm trả lương, thuế, thanh toán nhà cung cấp hoặc cuối ngày, nhiều tài khoản có thể phát sinh giao dịch đồng thời. Báo cáo cần đáp ứng độ trễ phù hợp và không làm sai số dư khi các luồng giao dịch đến không cùng thứ tự.

### 16.1. Độ mới dữ liệu và SLA

Cần xác định SLA riêng cho:

- Thời gian từ khi ngân hàng ghi sổ đến khi báo cáo nhận được giao dịch.
- Thời gian từ khi ngân hàng gửi snapshot đến khi hệ thống cập nhật vị thế.
- Thời gian làm mới số dư sau khi có hold, release, debit, credit hoặc reversal.
- Thời gian tra cứu trạng thái giao dịch pending/unknown.
- Thời gian phát hiện feed bị gián đoạn.
- Thời gian hoàn tất đối soát intraday và end-of-day.

Theo dõi P95/P99 độ trễ, tuổi dữ liệu, số tài khoản stale, số giao dịch chưa ghép, số snapshot thiếu và số lần vị thế được điều chỉnh hồi tố. Ngưỡng cụ thể phải được thống nhất theo ngân hàng, kênh và mức độ quan trọng của tài khoản. Không gán một con số SLA chung cho mọi dịch vụ.

### 16.2. Tính nhất quán khi nhiều giao dịch cùng tác động một tài khoản

Nếu hai lệnh chuyển tiền hợp lệ cùng trích một tài khoản, hệ thống phải phản ánh cả hai hold hoặc cả hai bút toán. Nếu một lệnh được gửi lại, hệ thống chỉ phản ánh một tác động. Cập nhật số dư phải dựa trên giao dịch đã được xác nhận, không cộng/trừ theo số lần thông điệp được nhận.

### 16.3. Không sử dụng snapshot cũ để phê duyệt giao dịch mới

Nếu người dùng mở báo cáo từ 10:00 nhưng đến 10:20 mới lập lệnh, phải làm mới số dư và hạn mức trước khi kiểm tra khả năng thanh toán. Snapshot cũ có thể không phản ánh giao dịch mới hoặc hold mới.

### 16.4. Kiểm soát thứ tự sự kiện

Giao dịch có thể đến sai thứ tự: thông báo Ghi Nợ đến trước snapshot, thông báo hold đến sau snapshot, hoặc reversal đến trước thông điệp giao dịch gốc. Báo cáo cần giữ mã sự kiện, thời điểm nguồn, thời điểm nhận và quan hệ với giao dịch gốc để tính lại đúng vị thế.

### 16.5. Không để một tài khoản có hai snapshot đồng thời ghi đè lẫn nhau

Nếu hai nguồn dữ liệu gửi snapshot khác nhau, phải xác định nguồn có thẩm quyền, thời điểm as-of và watermark. Không chọn bản đến sau chỉ vì thời gian nhận mới hơn; bản đến sau có thể chứa dữ liệu cũ hơn.

## 17. Ngoại lệ nghiệp vụ

| Ngoại lệ | Dấu hiệu | Cách xử lý |
|---|---|---|
| Snapshot không có as-of rõ ràng | Không biết số dư phản ánh tới thời điểm nào. | Đánh dấu dữ liệu không đủ điều kiện ra quyết định; yêu cầu ngân hàng bổ sung. |
| Báo cáo tạo mới nhưng dữ liệu cũ | Generated-at mới, last-updated-at cũ. | Hiển thị freshness và cảnh báo stale. |
| Số dư sổ cái khớp nhưng khả dụng lệch | Hold hoặc hạn mức thấu chi chưa đồng bộ. | Đối chiếu hold ID, hạn mức và quy tắc khả dụng. |
| Pending debit đã bị trừ hai lần | Vừa trừ trong hold vừa trừ như pending độc lập. | Loại phần trùng theo mã lệnh; tính lại available. |
| Pending credit bị cộng vào available quá sớm | Tiền chưa quyết toán/ghi Có nhưng đã được dùng. | Điều chỉnh vị thế và đánh dấu khoản thu chưa khả dụng. |
| Một lệnh chuyển tiền gửi lại | Cùng End-to-End ID/message gốc. | Chỉ một tác động kinh tế; lưu các lần truyền. |
| Hai lệnh hợp lệ cùng số tiền | Hai payment ID và booking reference riêng. | Ghi nhận cả hai giao dịch. |
| Giao dịch bị return sau khi đã Ghi Nợ | Có khoản hoàn trả/đảo riêng. | Ghi nhận giao dịch return; khôi phục số dư theo ngày giá trị và trạng thái. |
| Giao dịch đến muộn | Thông điệp nhận sau snapshot nhưng ngày hạch toán sớm hơn. | Giữ lịch sử snapshot và tạo điều chỉnh có dấu vết. |
| Hai nguồn snapshot mâu thuẫn | Số dư từ API và file sao kê không giống nhau. | Xác định nguồn ưu tiên và watermark; mở sai lệch. |
| Tài khoản bị phong tỏa | Số dư sổ cái còn nhưng không thể chi. | Hiển thị trạng thái và phần khả dụng bị hạn chế. |
| Hạn mức thấu chi hết hiệu lực | Dữ liệu hạn mức cũ vẫn được cộng vào khả dụng. | Loại hạn mức hết hiệu lực và cảnh báo. |
| Sweep đã Ghi Nợ nhưng chưa Ghi Có tài khoản đích | Tiền đang chuyển hoặc settlement pending. | Hiển thị khoản chuyển nội bộ đang đi; không coi đã tập trung hoàn tất. |
| Notional pooling bị cộng vào tiền mặt | Số dư bù trừ lãi được cộng như tiền thực. | Tách vị thế tiền mặt và chỉ tiêu pooling. |
| Tỷ giá quy đổi không cùng thời điểm | Tổng tập đoàn dùng tỷ giá khác ngày/giờ. | Gắn tỷ giá, thời điểm và nguồn; tính lại số tổng quy đổi. |
| Người dùng xem ngoài phạm vi pháp nhân | Tài khoản khác công ty con xuất hiện trong báo cáo. | Chặn truy cập và ghi nhật ký kiểm soát. |
| Tài khoản đóng vẫn xuất hiện như đang hoạt động | Snapshot lịch sử không có trạng thái. | Hiển thị trạng thái đóng và loại khỏi vị thế khả dụng hiện tại. |
| Hold được giải phóng nhưng feed chưa cập nhật | Số dư khả dụng vẫn thấp hơn thực tế. | Tra cứu hold ID và cập nhật khi có xác nhận ngân hàng. |
| Feed giao dịch bị gián đoạn | Không có dữ liệu mới nhưng hệ thống vẫn hiển thị trạng thái xanh. | Đánh dấu stale, cảnh báo và không dùng vị thế để duyệt chi. |

## 18. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra báo cáo vị thế tiền theo tài khoản và thời điểm trong ngày. Định nghĩa số dư, nguồn dữ liệu, SLA, quyền truy cập và ngưỡng cảnh báo phải lấy từ thỏa thuận dịch vụ ngân hàng và chính sách doanh nghiệp.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Báo cáo tại một thời điểm xác định. | Hiển thị as-of, generated-at, múi giờ và nguồn dữ liệu. |
| AC-02 | Tài khoản có số dư sổ cái và số dư khả dụng khác nhau. | Hiển thị riêng hai số dư và giải thích hold/phong tỏa/hạn mức. |
| AC-03 | Tài khoản có pending debit đã được hold. | Hiển thị pending và hold nhưng không trừ cùng khoản hai lần. |
| AC-04 | Tài khoản có pending credit chưa quyết toán. | Hiển thị riêng, không cộng vào available nếu ngân hàng chưa cho phép. |
| AC-05 | Tài khoản có hạn mức thấu chi còn khả dụng. | Hiển thị hạn mức, đã dùng, còn lại và cách tính available. |
| AC-06 | Hạn mức thấu chi hết hiệu lực hoặc bị đình chỉ. | Không cộng phần hạn mức đó vào available; hiển thị cảnh báo. |
| AC-07 | Giao dịch có ngày hạch toán khác ngày giá trị. | Báo cáo phân biệt hai mốc và không dùng nhầm số dư. |
| AC-08 | Dữ liệu snapshot cũ hơn thời điểm tạo báo cáo. | Hiển thị last-updated-at và freshness; cảnh báo khi quá ngưỡng. |
| AC-09 | Giao dịch đến muộn sau snapshot. | Giữ snapshot lịch sử, cập nhật vị thế hiện tại và lưu dấu vết điều chỉnh. |
| AC-10 | Tập đoàn có tài khoản VND và USD. | Tổng hợp riêng theo đồng tiền; nếu quy đổi phải ghi tỷ giá và thời điểm. |
| AC-11 | Nhiều pháp nhân cùng thuộc tập đoàn. | Cho phép tổng hợp theo quyền nhưng giữ định danh pháp nhân/tài khoản. |
| AC-12 | Tài khoản tiền gửi có kỳ hạn chưa đến hạn. | Không tự cộng vào tiền thanh toán khả dụng trong ngày. |
| AC-13 | Tài khoản ký quỹ hoặc bị phong tỏa. | Hiển thị số dư và phần không thể sử dụng riêng. |
| AC-14 | Physical cash sweep từ tài khoản thành viên về tài khoản trung tâm. | Liên kết debit/credit hai đầu và không đếm trùng vị thế tập đoàn. |
| AC-15 | Notional pooling. | Hiển thị số dư tiền thực riêng; không cộng số bù trừ lãi thành tiền mặt. |
| AC-16 | Target balancing. | Thể hiện target, số tiền dự kiến/đã chuyển, số dư trước/sau và trạng thái. |
| AC-17 | Cảnh báo số dư khả dụng thấp. | Kích hoạt theo ngưỡng tài khoản/đồng tiền/thời điểm đã duyệt; có người xử lý. |
| AC-18 | Dữ liệu ngân hàng bị stale. | Cảnh báo rõ và không thể hiện vị thế cũ như số liệu hiện tại. |
| AC-19 | Một lệnh chuyển tiền gửi lại sau timeout. | Cùng mã lệnh chỉ tạo một hold hoặc một lần Ghi Nợ; các lần gửi liên kết về lệnh gốc. |
| AC-20 | Hai lệnh chuyển tiền hợp lệ cùng trích một tài khoản, cùng số tiền. | Hai mã lệnh riêng được phản ánh đủ; số dư giảm theo tổng hai giao dịch. |
| AC-21 | Ngân hàng gửi lại cùng thông báo giao dịch. | Không ghi nhận trùng sự kiện hoặc giảm số dư lần hai. |
| AC-22 | Lệnh chuyển đi bị từ chối trước ghi Nợ. | Không giảm ledger; giải phóng hold nếu đã tạo và cập nhật trạng thái. |
| AC-23 | Giao dịch đã Ghi Nợ sau đó bị return. | Ghi nhận giao dịch hoàn/đảo riêng, khôi phục vị thế đúng và lưu tham chiếu gốc. |
| AC-24 | Hai lệnh đồng thời sử dụng cùng số dư khả dụng. | Không cho kết quả chi vượt số dư/hạn mức; vị thế sau hold nhất quán. |
| AC-25 | Người dùng chỉ có quyền xem một pháp nhân. | Không hiển thị chi tiết tài khoản ngoài phạm vi; ghi nhật ký truy cập. |
| AC-26 | Người dùng có quyền xem nhưng không có quyền chuyển tiền. | Báo cáo cho xem; thao tác tạo lệnh bị chặn hoặc yêu cầu quyền riêng. |
| AC-27 | Snapshot từ hai nguồn có thời điểm/watermark khác nhau. | Chọn nguồn theo quy tắc ưu tiên; hiển thị nguồn và sai lệch cần tra soát. |
| AC-28 | Vị thế dự kiến có khoản thu/chi chưa chắc chắn. | Tách actual, committed và forecast; không cộng khoản dự báo vào available. |
| AC-29 | Tải cao vào giờ trả lương/cuối ngày. | Không mất/trùng giao dịch; P95/P99 và freshness đạt SLA đã thỏa thuận. |
| AC-30 | Đối soát cuối ngày với sao kê ngân hàng. | Số dư đầu ngày + Ghi Có - Ghi Nợ + điều chỉnh khớp số dư cuối ngày; khoản pending/unknown có mã và người xử lý. |

Một ca nghiệm thu cần lưu mã pháp nhân, tài khoản, đồng tiền, as-of, generated-at, last-updated-at, số dư đầu ngày, Ghi Có/Ghi Nợ, ledger, available, hold, pending, hạn mức thấu chi, trạng thái giao dịch và mã tham chiếu. Với retry, phải chứng minh nhiều lần truyền cùng một lệnh chỉ tạo một tác động kinh tế. Với hai lệnh độc lập, phải chứng minh cả hai đều được ghi nhận và số dư giảm theo tổng tiền thực hiện.

## 19. Checklist rà soát báo cáo vị thế tiền

- Báo cáo đang phản ánh thời điểm nào và múi giờ nào?
- Generated-at có khác as-of hoặc last-updated-at không?
- Nguồn dữ liệu và tài khoản có được xác định đầy đủ không?
- Tài khoản thuộc pháp nhân nào và người xem có quyền không?
- Số dư đang hiển thị là ledger, available, value-date hay projected?
- Hold/phong tỏa gồm những khoản nào?
- Pending debit đã được tính trong hold chưa?
- Pending credit đã quyết toán và có thể sử dụng chưa?
- Hạn mức thấu chi còn hiệu lực và còn bao nhiêu?
- Tài khoản có bị hạn chế Ghi Nợ/Ghi Có không?
- Có giao dịch đến muộn hoặc snapshot stale không?
- Tổng hợp nhiều tài khoản đã tách theo đồng tiền chưa?
- Số quy đổi có tỷ giá và thời điểm tỷ giá rõ không?
- Cash pooling là physical hay notional?
- Sweep đã Ghi Nợ đầu nguồn và Ghi Có đầu đích chưa?
- Có nguy cơ đếm trùng tiền nội bộ giữa các tài khoản không?
- Các khoản thu/chi trong forecast có độ tin cậy và thời điểm dự kiến không?
- Có khoản pending/unknown hoặc return cần xử lý không?
- Cùng một lệnh chuyển tiền có bị gửi lại không?
- Hai lệnh hợp lệ cùng số tiền có bị nhầm là retry không?
- Số dư và hạn mức có đủ trước khi duyệt thanh toán mới không?
- Cảnh báo thanh khoản có đúng ngưỡng và đúng người nhận không?
- Đối soát với sao kê cuối ngày có khớp không?

Báo cáo vị thế tiền chỉ có ý nghĩa khi mỗi số dư được gắn với tài khoản, đồng tiền, loại số dư và thời điểm dữ liệu. Ledger cho biết số đã ghi sổ; available phản ánh khả năng sử dụng sau hold, phong tỏa và hạn mức được phép; pending và forecast phải được trình bày riêng. Khi tổng hợp nhiều tài khoản, phải giữ quyền sở hữu pháp nhân và đồng tiền, đồng thời tránh đếm trùng cash pooling. Một lệnh chuyển tiền gửi lại chỉ tạo một tác động tài chính, còn hai lệnh hợp lệ cùng trích một tài khoản phải được ghi nhận riêng. Đối soát theo snapshot, mã giao dịch, sao kê và trạng thái hold giúp doanh nghiệp ra quyết định thanh khoản trên số liệu có thể truy nguyên.

