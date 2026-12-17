# Lệnh gửi lại trong lúc yêu cầu gốc còn đang xử lý

Khi tải giao dịch tăng cao, khách hàng có thể không nhận được phản hồi đúng lúc và gửi lại cùng một lệnh chuyển tiền. Yêu cầu gốc có thể vẫn đang được ngân hàng kiểm tra, đã giữ tiền, đã gửi sang hệ thống thanh toán hoặc thậm chí đã quyết toán nhưng phản hồi chưa quay về. Nếu ngân hàng coi mỗi lần gửi lại là một lệnh mới, một chỉ thị của khách hàng có thể tạo nhiều khoản giữ, nhiều bút toán ghi Nợ hoặc nhiều lần chuyển tiền.

Ngân hàng phải nhận diện được **một chỉ thị gốc với nhiều lần truyền lại** và **hai chỉ thị thanh toán độc lập**. Retry của cùng chỉ thị phải trả về trạng thái của giao dịch gốc, không tạo nghĩa vụ thanh toán thứ hai. Hai lệnh độc lập phải được xử lý riêng nếu mỗi lệnh có căn cứ chỉ thị/xác thực riêng và đáp ứng số dư, hạn mức, quyền phê duyệt.

Không thể phân biệt hai trường hợp chỉ bằng tài khoản nguồn, số tiền, người thụ hưởng hoặc khoảng cách thời gian. Cần đối chiếu mã chỉ thị gốc, mã yêu cầu, sự kiện xác thực, tham chiếu ngân hàng, trạng thái giữ tiền và dòng tiền quyết toán. Khi chưa rõ kết quả, ngân hàng phải giữ trạng thái chờ và tra soát theo mã gốc trước khi tạo lệnh mới hoặc giải phóng tiền.

Bài tập trung vào nghiệp vụ chuyển tiền ngân hàng khi có tải cao: tính đúng của số dư và hạn mức, trạng thái lệnh, khoản giữ, bút toán, quyền phê duyệt, độ trễ P95/P99 và đối soát giao dịch chưa rõ kết quả. Các số liệu, thời gian và SLA minh họa là giả định; thực tế phải theo sản phẩm, kênh thanh toán và chính sách được phê duyệt.

## 1. Vì sao retry xảy ra khi tải giao dịch cao?

### 1.1. Các nguyên nhân thường gặp

- Ứng dụng chờ phản hồi lâu rồi hết thời gian chờ.
- Mạng di động bị gián đoạn sau khi ngân hàng đã tiếp nhận lệnh.
- Hệ thống ngân hàng đã ghi nhận lệnh nhưng phản hồi bị trễ hoặc thất lạc.
- Hệ thống thanh toán/đối tác nhận lệnh nhưng chưa trả kết quả cuối.
- Khách hàng bấm nút gửi nhiều lần vì không thấy màn hình xác nhận.
- File lệnh theo lô được gửi lại do bên gửi không nhận được biên nhận.
- Đối tác gửi lại thông điệp do chưa nhận ACK.
- Nhân viên vận hành tra cứu chậm và gửi lại yêu cầu trong khi lệnh cũ vẫn chạy.

Một lần timeout chỉ cho biết người gửi chưa nhận được phản hồi đúng hạn. Nó không chứng minh ngân hàng chưa nhận lệnh, lệnh đã thất bại hoặc tiền chưa được chuyển.

### 1.2. Tác động nếu xử lý retry như lệnh mới

Một chỉ thị chuyển 120 triệu có thể bị gửi lại ba lần. Nếu mỗi lần được xử lý như một lệnh mới, ngân hàng có thể:

- Giữ 360 triệu thay vì 120 triệu.
- Ghi Nợ tài khoản khách hàng nhiều lần.
- Gửi nhiều lệnh đến cùng người thụ hưởng.
- Chiếm hạn mức ngày nhiều lần.
- Tạo sai lệch giữa sổ phụ, sổ cái, clearing và sao kê.
- Làm khách hàng mất khả năng sử dụng tiền dù chỉ tạo một lệnh.
- Phát sinh tranh chấp, hoàn trả và tổn thất vận hành.

Ngược lại, nếu ngân hàng gộp hai chỉ thị riêng chỉ vì chúng giống số tiền và người thụ hưởng, ngân hàng có thể bỏ mất một giao dịch hợp lệ và làm sai nghĩa vụ thanh toán.

### 1.3. Mục tiêu kiểm soát

Mỗi chỉ thị hợp lệ phải có một kết quả nghiệp vụ duy nhất, có thể được truy vấn qua nhiều lần truyền lại. Kết quả có thể là đang xử lý, thành công, bị từ chối, bị hủy hoặc chưa rõ kết quả. Nhiều lần gửi cùng chỉ thị không được làm tăng số tiền giữ, số tiền ghi sổ hoặc số lần thanh toán.

## 2. Phân biệt chỉ thị gốc, lần gửi và giao dịch ngân hàng

### 2.1. Các đối tượng cần tách biệt

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Customer instruction | Ý định/chỉ thị thanh toán mà khách hàng đã xác nhận | Chuyển 120 triệu cho tài khoản B. |
| Instruction ID | Mã định danh ổn định của chỉ thị gốc | CMD-771. |
| Request/Idempotency key | Mã dùng để nhận diện các lần truyền lại cùng chỉ thị | K-771. |
| Transmission attempt | Một lần gửi thông điệp qua mạng/kênh | Lần gửi đầu, lần retry thứ nhất, lần retry thứ hai. |
| Bank transaction ID | Mã giao dịch do ngân hàng cấp sau khi tiếp nhận | BT-900771. |
| Payment/settlement reference | Mã tham chiếu khi chuyển qua hệ thống thanh toán/đối tác | Reference do kênh thanh toán trả về. |
| Posting ID | Mã bút toán đã ghi vào sổ | POST-771. |
| Correction/return ID | Mã yêu cầu điều chỉnh, hủy, thu hồi hoặc trả tiền | RET-771. |

Một chỉ thị gốc có thể có nhiều transmission attempt nhưng chỉ có một Bank transaction ID và một nghĩa vụ thanh toán. Một giao dịch có thể có nhiều thông điệp trạng thái, ACK hoặc sao kê, nhưng các thông điệp đó không tự tạo thêm dòng tiền.

### 2.2. Khóa nhận diện retry

Ngân hàng cần một mã chỉ thị/request ổn định do kênh gửi tạo hoặc được ngân hàng cấp trước khi xử lý. Mã này phải được giữ nguyên qua các lần retry của cùng một ý định thanh toán. Phạm vi duy nhất của mã phải được xác định rõ theo khách hàng/kênh/sản phẩm hoặc phạm vi nghiệp vụ phù hợp.

Ngoài mã, ngân hàng lưu dấu vân tay nội dung chỉ thị, tối thiểu gồm các trường có ý nghĩa tài chính:

- Tài khoản nguồn.
- Tài khoản hoặc định danh người thụ hưởng.
- Số tiền và đồng tiền.
- Loại giao dịch/kênh thanh toán.
- Ngày giá trị dự kiến nếu được chỉ định.
- Nội dung và mã tham chiếu quan trọng.
- Sự kiện xác thực/chấp thuận của khách hàng.

Dấu vân tay giúp phát hiện trường hợp cùng một request key nhưng nội dung bị thay đổi. Nó không phải căn cứ duy nhất để gộp hai lệnh có mã khác nhau.

### 2.3. Quy tắc xử lý cùng mã

| Request key | Nội dung chỉ thị | Trạng thái giao dịch gốc | Kết quả của lần gửi lại |
|---|---|---|---|
| Cùng mã | Giống hoàn toàn | Đang xử lý/đang giữ | Trả lại mã giao dịch gốc và trạng thái pending; không tạo hold mới. |
| Cùng mã | Giống hoàn toàn | Đã settled/posted | Trả lại kết quả thành công và tham chiếu gốc; không ghi Nợ lần hai. |
| Cùng mã | Giống hoàn toàn | Đã rejected | Trả lại kết quả từ chối gốc; không tự tạo lệnh mới. |
| Cùng mã | Giống hoàn toàn | Unknown | Trả trạng thái chưa rõ; tiếp tục tra soát lệnh gốc. |
| Cùng mã | Khác số tiền/người nhận/đồng tiền | Bất kỳ | Từ chối do xung đột nội dung; yêu cầu tạo chỉ thị mới sau khi xử lý lệnh gốc. |
| Mã khác | Nội dung giống | Có thể là lệnh riêng hoặc gửi lại sai cách | Xác minh ý định và sự kiện xác thực; không tự gộp hoặc tự thanh toán mù quáng. |

Nếu cùng mã được dùng với nội dung khác, không ghi đè chỉ thị gốc. Trả lỗi xung đột, lưu cả yêu cầu gửi sai và đưa vào kiểm soát phù hợp.

### 2.4. Thời gian lưu dấu vết nhận diện

Thông tin request key, transaction ID và kết quả cuối phải được giữ đủ lâu để bao phủ thời gian xử lý tối đa, thời hạn retry của các kênh, thời gian clearing/settlement, tra soát và đối soát. Không xóa dấu vết ngay khi ứng dụng nhận được phản hồi thành công; thông điệp retry có thể đến muộn hơn.

Thời hạn lưu cụ thể phải theo chính sách dữ liệu, quy định lưu trữ và vòng đời thanh toán của từng kênh. Khi dữ liệu chi tiết hết thời hạn lưu, vẫn cần giữ dấu vết định danh tối thiểu để ngăn một chỉ thị cũ bị xử lý lại như mới nếu quy định cho phép.

## 3. Phân biệt retry với hai lệnh độc lập

### 3.1. Retry của cùng một chỉ thị

Các lần gửi có cùng mã chỉ thị gốc và cùng nội dung tài chính; chúng chỉ nhằm lấy kết quả hoặc tiếp tục xử lý cùng một ý định đã xác nhận. Kết quả đúng:

- Một transaction gốc.
- Một lần kiểm tra điều kiện số dư/hạn mức để nhận lệnh.
- Một khoản giữ tối đa cho nghĩa vụ gốc.
- Một lần ghi sổ cho mỗi nghĩa vụ thanh toán.
- Một dòng tiền quyết toán.
- Nhiều lần truyền lại chỉ trả về cùng trạng thái hoặc cập nhật trạng thái của giao dịch gốc.

### 3.2. Hai lệnh độc lập cùng tài khoản và số tiền

Khách hàng có thể chủ động tạo hai lệnh 120 triệu từ cùng tài khoản nguồn đến cùng người thụ hưởng. Nếu mỗi lệnh có Instruction ID riêng, sự kiện xác thực/chấp thuận riêng và hai nghĩa vụ thanh toán riêng, ngân hàng phải xử lý từng lệnh.

Hai lệnh độc lập có thể giống nhau về:

- Tài khoản nguồn.
- Tài khoản người thụ hưởng.
- Số tiền và đồng tiền.
- Nội dung chuyển tiền.
- Khoảng thời gian tạo lệnh.

Những điểm giống nhau này có thể tạo cảnh báo cần xác minh, nhưng không đủ để tự động gộp hai lệnh.

### 3.3. Bằng chứng phân biệt

| Bằng chứng | Retry cùng chỉ thị | Hai lệnh độc lập |
|---|---|---|
| Instruction ID | Cùng mã gốc | Hai mã gốc riêng |
| Request key | Cùng key hoặc có liên kết retry rõ ràng | Hai key riêng |
| Sự kiện xác thực | Một sự kiện chấp thuận cho chỉ thị gốc | Có căn cứ chấp thuận riêng cho từng lệnh |
| Thời điểm tạo ý định | Một lần tạo lệnh, nhiều lần truyền | Hai lần tạo lệnh riêng |
| Mã giao dịch ngân hàng | Một transaction gốc | Hai transaction gốc |
| Khoản giữ | Một khoản giữ cho nghĩa vụ gốc | Hai khoản giữ riêng nếu cả hai được nhận |
| Dòng tiền quyết toán | Một dòng tiền | Hai dòng tiền nếu cả hai đều thành công |
| Đối soát | Nhiều thông điệp cùng tham chiếu một lệnh | Hai dòng giao dịch độc lập |

### 3.4. Mã khác nhau chưa chắc là hai lệnh

Nếu ứng dụng tạo request key mới mỗi lần người dùng bấm lại, hai thông điệp có thể có hai key dù chỉ có một ý định ban đầu. Cần kiểm tra session/authorization event, mã lệnh trên màn hình xác nhận, batch line ID và lịch sử kênh. Khi chưa đủ căn cứ, chuyển sang xác minh hoặc yêu cầu khách hàng xác nhận rõ lệnh mới; không tự động ghi Nợ lần hai.

Ngược lại, không được gộp hai chỉ thị đã được khách hàng xác thực riêng chỉ vì cùng số tiền, cùng tài khoản và cùng người thụ hưởng. Có thể tạo cảnh báo giao dịch tương tự để kiểm tra, nhưng quyết định phải dựa trên bằng chứng chỉ thị.

## 4. Vòng đời lệnh khi có retry

### 4.1. Các trạng thái nghiệp vụ

| Trạng thái | Ý nghĩa | Xử lý retry cùng key |
|---|---|---|
| Received | Ngân hàng đã nhận thông điệp, đang xác nhận định danh/chỉ thị | Trả trạng thái đã nhận; không tạo một chỉ thị thứ hai. |
| Validating | Đang kiểm tra tài khoản, số dư, hạn mức, quyền và nội dung | Trả pending; không chạy kiểm tra tài chính thành lệnh mới. |
| Reserved/Held | Đã giữ tiền hoặc hạn mức cho lệnh | Trả pending kèm transaction ID; không giữ thêm. |
| Sent | Đã gửi sang hệ thống thanh toán/đối tác | Trả đang xử lý; tra cứu theo reference gốc. |
| Unknown | Chưa nhận được kết quả cuối hoặc timeout ở đối tác | Giữ trạng thái và reservation theo quy tắc; không tạo lệnh mới. |
| Settled | Đã quyết toán thành công theo kênh | Trả kết quả thành công; không chuyển tiền lần nữa. |
| Posted | Bút toán đã ghi sổ | Trả kết quả và posting reference; không post lần hai. |
| Rejected | Lệnh bị từ chối cuối cùng | Trả kết quả từ chối gốc; muốn giao dịch mới phải tạo chỉ thị mới. |
| Cancel pending | Đang xử lý yêu cầu hủy | Trả trạng thái hủy đang chờ; chưa giải phóng tiền khi lệnh gốc vẫn có thể được quyết toán. |
| Cancelled | Hủy được xác nhận trước khi thanh toán hoàn tất | Trả trạng thái hủy; reservation đã giải phóng đúng một lần. |
| Returned/Reversed | Tiền đã được trả hoặc bút toán được đảo theo quy tắc | Trả trạng thái cuối và tham chiếu return/reversal; không tạo giao dịch gốc mới. |

### 4.2. Chuyển trạng thái phải có căn cứ

Không chuyển Unknown thành Rejected chỉ vì đã hết thời gian chờ nội bộ. Không chuyển Sent thành Settled chỉ vì đối tác đã ACK tiếp nhận. Không chuyển Cancel pending thành Cancelled khi ngân hàng nhận có thể đã hoàn tất thanh toán.

Mỗi chuyển trạng thái cần tham chiếu bằng chứng: phản hồi ngân hàng nhận, settlement report, sao kê, thông điệp từ hệ thống thanh toán hoặc kết quả tra soát có thẩm quyền.

### 4.3. Trạng thái phản hồi cho khách hàng

Phản hồi cần phân biệt:

- Đã tiếp nhận và đang xử lý.
- Đã giữ tiền, chờ kết quả thanh toán.
- Đã thành công và có mã giao dịch.
- Bị từ chối và lý do có thể thông báo.
- Chưa rõ kết quả, đang tra soát.
- Đã hủy hoặc đã hoàn trả.

Không hiển thị “thành công” khi mới nhận lệnh; không hiển thị “thất bại” khi chỉ timeout; không yêu cầu khách hàng tạo lệnh mới khi giao dịch gốc còn unknown.

## 5. Quy trình xử lý một lần gửi lại

### 5.1. Tiếp nhận yêu cầu

Khi nhận request:

1. Đọc Instruction ID/request key và thông tin khách hàng/kênh.
2. Tìm giao dịch gốc trong phạm vi định danh đã quy định.
3. Nếu đã có giao dịch gốc, so sánh nội dung chỉ thị với nội dung ban đầu.
4. Nếu cùng chỉ thị, trả lại trạng thái gốc hoặc tiếp tục cập nhật kết quả của chính giao dịch đó.
5. Nếu cùng key nhưng nội dung khác, từ chối xung đột và lưu dấu vết.
6. Nếu chưa có giao dịch gốc, mới thực hiện kiểm tra điều kiện để tiếp nhận một chỉ thị mới.

### 5.2. Chỉ xác nhận tiếp nhận sau khi nghĩa vụ được kiểm soát

Phản hồi Accepted chỉ được gửi khi ngân hàng đã ghi nhận bền vững chỉ thị và trạng thái giữ tiền/hạn mức hoặc quyết định không cần giữ theo quy tắc. Nếu hệ thống chưa thể xác định việc tiếp nhận hoặc reservation, phải trả trạng thái phù hợp như Received/Pending hoặc lỗi tạm thời theo hợp đồng kênh; không khẳng định lệnh đã được nhận và giữ tiền thành công khi chưa có căn cứ.

### 5.3. Tra cứu thay vì gửi lại bằng mã mới

Khi khách hàng không nhận được phản hồi:

- Dùng chức năng tra cứu theo mã yêu cầu/transaction ID gốc.
- Nếu lệnh còn pending, hiển thị trạng thái và thời điểm cập nhật.
- Nếu lệnh đã thành công, trả lại biên nhận gốc.
- Nếu lệnh bị từ chối cuối cùng, hiển thị kết quả và cho phép khách hàng tạo chỉ thị mới theo quy trình.
- Nếu chưa rõ kết quả, tiếp tục tra soát; không tạo lệnh mới tự động.

### 5.4. Nội dung retry không được thay đổi

Nếu khách hàng muốn đổi số tiền, người nhận, đồng tiền hoặc tài khoản nguồn, đó là thay đổi chỉ thị. Không sử dụng lại request key cũ với payload mới. Tùy trạng thái:

- Trước khi tiếp nhận/giữ tiền: hủy yêu cầu cũ theo quy trình và tạo chỉ thị mới.
- Đã giữ nhưng chưa gửi: yêu cầu hủy hoặc sửa có xác thực lại, giải phóng/đặt lại reservation đúng một lần.
- Đã gửi hoặc unknown: tra cứu/hủy theo quy tắc; không tạo lệnh mới cho đến khi biết lệnh cũ không thể thanh toán hoặc đã được hủy.
- Đã settled/posted: không sửa lệnh gốc; dùng quy trình recall/return hoặc giao dịch mới độc lập có căn cứ.

## 6. Kiểm soát đồng thời số dư và hạn mức

### 6.1. Kiểm tra số dư trước khi nhận lệnh

Ngân hàng phải kiểm tra số dư khả dụng tại thời điểm nhận từng chỉ thị độc lập. Khi nhiều lệnh đến đồng thời từ cùng tài khoản, kết quả kiểm tra và giữ tiền phải nhất quán để không có hai lệnh cùng sử dụng một phần số dư chưa được giữ.

Ví dụ, số dư khả dụng là 150 triệu và hai lệnh độc lập cùng yêu cầu 100 triệu. Chỉ một lệnh có thể được giữ đủ 100 triệu nếu không có thấu chi hoặc hạn mức bổ sung. Lệnh còn lại phải bị từ chối hoặc chờ theo chính sách. Không được nhận cả hai dựa trên cùng số dư 150 triệu rồi để tổng hold thành 200 triệu.

### 6.2. Retry không chạy kiểm tra giữ tiền lần hai

Khi request key đã gắn với giao dịch gốc, retry không tạo một lần kiểm tra số dư mới để giữ thêm tiền. Nó đọc trạng thái hiện tại của giao dịch gốc. Nếu lệnh gốc đã giữ 120 triệu, số dư khả dụng đã phản ánh khoản giữ đó; lần retry chỉ trả lại trạng thái và tham chiếu.

### 6.3. Hạn mức ngày và hạn mức sản phẩm

Phải xác định reservation ảnh hưởng đến hạn mức như thế nào:

- Lệnh đã nhận và đang giữ có thể chiếm hạn mức giao dịch/ngày.
- Retry cùng lệnh không chiếm thêm hạn mức.
- Lệnh bị từ chối/hủy giải phóng phần reservation theo chính sách.
- Lệnh đã post chuyển từ reservation sang mức sử dụng thực tế.
- Hai lệnh độc lập chiếm hạn mức riêng.
- Giao dịch hoàn/đảo chỉ khôi phục hạn mức khi quy tắc sản phẩm cho phép và có sự kiện tương ứng.

Không vừa tính reservation vừa tính usage cho cùng một nghĩa vụ sau khi lệnh đã post.

### 6.4. Quyền phê duyệt

Nếu lệnh vượt ngưỡng cần phê duyệt bổ sung, trạng thái pending approval phải được gắn với chỉ thị gốc. Retry không khởi tạo vòng phê duyệt mới hoặc bỏ qua người duyệt đã yêu cầu. Nếu hai lệnh độc lập, từng lệnh phải đáp ứng ma trận quyền riêng; không dùng phê duyệt của lệnh thứ nhất cho lệnh thứ hai.

## 7. Tác động đến số dư và bút toán

### 7.1. Số dư sổ cái và số dư khả dụng

Với tài khoản thanh toán đơn giản:

\[
AvailableBalance = LedgerBalance - ExistingHolds - NewActiveHolds - LegalBlocks + AvailableOverdraft
\]

Lệnh đang giữ có thể làm giảm số dư khả dụng mà chưa làm giảm số dư sổ cái. Khi lệnh được ghi sổ, khoản giữ tương ứng phải được giải phóng để không trừ tiền hai lần.

### 7.2. Hold không phải bút toán ghi Nợ cuối cùng

Nếu lệnh 120 triệu được giữ:

- Ledger balance không đổi nếu chưa có posting.
- Available balance giảm 120 triệu.
- Hold record liên kết với Instruction ID và transaction ID gốc.
- Retry cùng key không tạo hold mới.

Hold phải có số tiền, đồng tiền, thời điểm tạo, trạng thái, hạn hiệu lực và điều kiện giải phóng.

### 7.3. Bút toán chuyển khoản nội bộ

Khi hai tài khoản cùng ngân hàng thực hiện chuyển tiền 120 triệu:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán khách hàng nguồn A | Tiền gửi thanh toán người thụ hưởng B | 120.000.000 |

Mỗi lệnh độc lập được ghi một bộ bút toán riêng. Nếu cùng một lệnh bị gửi lại nhiều lần, chỉ có một bộ bút toán cho giao dịch gốc.

### 7.4. Bút toán chuyển liên ngân hàng

Với chuyển tiền ra ngoài ngân hàng, tài khoản Có có thể là clearing/settlement payable hoặc tài khoản đối ứng theo sơ đồ thanh toán:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán khách hàng nguồn A | Clearing/settlement payable | 120.000.000 |

Khi settlement và hạch toán liên ngân hàng, ghi nhận tài khoản tiền tại ngân hàng thanh toán/nostro và clearing theo quy tắc. Không tạo thêm bút toán chỉ vì nhận lại thông điệp trạng thái.

### 7.5. Khi từ chối hoặc hủy

Nếu lệnh chưa post:

- Không ghi Nợ tiền gửi cuối cùng.
- Giải phóng hold đúng một lần.
- Khôi phục số dư khả dụng và hạn mức theo chính sách.
- Lưu mã từ chối/hủy và bằng chứng.

Nếu lệnh đã settled, không thể coi thao tác hủy là giải phóng hold đơn thuần. Cần xử lý return/recall hoặc bút toán đảo theo trạng thái tiền thực tế.

## 8. Tình huống thực hành LOAD-771: retry trong lúc lệnh gốc đang xử lý

### 8.1. Dữ kiện tài khoản

Tài khoản thanh toán A-771 có:

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái | 1.000 triệu VND |
| Khoản giữ hợp lệ từ trước | 100 triệu VND |
| Số dư khả dụng ban đầu | 900 triệu VND |

Khách hàng tạo lệnh CMD-771, chuyển 120 triệu cho tài khoản B-771. Kênh cấp request key K-771 và khách hàng xác thực lệnh. Ngân hàng tiếp nhận, kiểm tra đủ điều kiện và giữ 120 triệu.

Số dư khả dụng ban đầu:

\[
Available = 1.000 - 100 = 900\ triệu\ VND
\]

### 8.2. Các lần gửi

| Thời điểm | Sự kiện | Kết quả nghiệp vụ |
|---|---|---|
| 10:00:00 | Khách hàng gửi CMD-771/K-771 | Ngân hàng tiếp nhận lệnh gốc. |
| 10:00:01 | Lệnh được giữ 120 triệu | Available giảm từ900m xuống780m. |
| 10:00:03 | Ứng dụng timeout trước khi nhận phản hồi | Trạng thái gốc vẫn đang xử lý. |
| 10:00:05 | Ứng dụng gửi lại cùng K-771 và nội dung | Ngân hàng trả lại CMD-771 đang pending; không giữ thêm tiền. |
| 10:00:08 | Ứng dụng gửi K-771 lần nữa | Trả lại cùng transaction ID/trạng thái; hold vẫn120m. |
| 10:00:12 | Khách hàng chủ động tạo CMD-772, cũng120m cho B-771 | Đây là chỉ thị riêng, có key và xác thực riêng. |
| 10:00:13 | Ngân hàng kiểm tra CMD-772 | Đủ khả dụng, giữ thêm120m cho lệnh độc lập. |

Sau khi chỉ giữ CMD-771:

\[
Available = 1.000 - 100 - 120 = 780\ triệu\ VND
\]

### 8.3. Số dư sau khi nhận hai chỉ thị độc lập

Sau khi CMD-771 và CMD-772 đều được giữ:

\[
TotalHolds = 100 + 120 + 120 = 340\ triệu\ VND
\]

\[
Available = 1.000 - 340 = 660\ triệu\ VND
\]

| Chỉ tiêu | Sau CMD-771 | Sau CMD-772 |
|---|---:|---:|
| Số dư sổ cái | 1.000 triệu | 1.000 triệu |
| Hold cũ | 100 triệu | 100 triệu |
| Hold CMD-771 | 120 triệu | 120 triệu |
| Hold CMD-772 | 0 | 120 triệu |
| Tổng hold | 220 triệu | 340 triệu |
| Số dư khả dụng | 780 triệu | 660 triệu |

Các lần retry của K-771 không làm số dư khả dụng giảm thêm. CMD-772 được nhận vì là chỉ thị riêng và tài khoản còn đủ khả dụng sau khi giữ CMD-771.

### 8.4. Cả hai lệnh được quyết toán

Giả định CMD-771 và CMD-772 đều được quyết toán thành công, mỗi lệnh 120 triệu. Khi CMD-771 post:

\[
Ledger = 1.000 - 120 = 880\ triệu\ VND
\]

Hold còn lại gồm hold cũ100 triệu và CMD-772120 triệu:

\[
Available = 880 - 100 - 120 = 660\ triệu\ VND
\]

Khi CMD-772 post:

\[
Ledger = 880 - 120 = 760\ triệu\ VND
\]

\[
Available = 760 - 100 = 660\ triệu\ VND
\]

| Chỉ tiêu | Ban đầu | Sau giữ hai lệnh | Sau CMD-771 post | Sau CMD-772 post |
|---|---:|---:|---:|---:|
| Số dư sổ cái | 1.000m | 1.000m | 880m | 760m |
| Hold cũ | 100m | 100m | 100m | 100m |
| Hold CMD-771 | 0 | 120m | 0 | 0 |
| Hold CMD-772 | 0 | 120m | 120m | 0 |
| Số dư khả dụng | 900m | 660m | 660m | 660m |

Kết quả cuối: hai lệnh độc lập tạo hai lần ghi Nợ, tổng 240 triệu; các lần retry CMD-771 không tạo lần ghi Nợ thứ ba. Hold cũ100 triệu vẫn còn hiệu lực.

### 8.5. Nếu CMD-772 bị từ chối

Nếu CMD-772 bị từ chối trước khi quyết toán:

- Không ghi Nợ 120 triệu cho CMD-772.
- Giải phóng hold CMD-772 đúng một lần.
- Nếu CMD-771 thành công, ledger còn880 triệu.
- Hold còn lại chỉ là hold cũ100 triệu.
- Available cuối là780 triệu.

Không được đảo CMD-771 chỉ vì CMD-772 bị từ chối; hai chỉ thị là độc lập.

## 9. Timeout tại từng bước và kết quả phải trả

| Điểm timeout | Trạng thái có thể có | Xử lý retry cùng key | Tác động tiền |
|---|---|---|---|
| Trước khi ngân hàng tiếp nhận | Chưa có transaction gốc | Tra cứu; nếu chưa có bản ghi, tiếp nhận một lần theo cùng key | Chưa hold nếu chưa nhận lệnh. |
| Sau khi tiếp nhận, trước khi hoàn tất kiểm tra | Received/validating | Trả pending hoặc tiếp tục cùng hồ sơ | Không tạo transaction thứ hai. |
| Sau khi giữ tiền, trước khi trả phản hồi | Reserved/held | Trả transaction ID và pending | Giữ nguyên một khoản hold. |
| Sau khi gửi sang clearing | Sent/unknown | Tra cứu theo reference gốc; không gửi lệnh mới | Duy trì hold theo quy tắc khi lệnh còn hiệu lực. |
| Đối tác đã quyết toán nhưng phản hồi thất lạc | Settled/unknown ở kênh khách hàng | Lấy kết quả gốc; không gửi tiền lần nữa | Một lần settlement và một lần posting. |
| Đã post nhưng ứng dụng timeout | Posted | Trả biên nhận/posting ID cũ | Không ghi Nợ lần hai. |
| Đã bị từ chối nhưng phản hồi thất lạc | Rejected | Trả rejection gốc | Hold đã giải phóng đúng một lần. |
| Yêu cầu hủy timeout | Cancel pending/unknown | Tra cứu trạng thái hủy gốc | Không giải phóng cho đến khi hủy được xác nhận. |

## 10. Hủy hoặc sửa lệnh trong khi lệnh gốc đang xử lý

### 10.1. Yêu cầu hủy không đồng nghĩa đã hủy

Khi khách hàng yêu cầu hủy lệnh đang Sent hoặc Unknown, ngân hàng gửi yêu cầu hủy/recall theo kênh. Trạng thái phải là Cancel pending cho đến khi có xác nhận. Nếu đối tác đã quyết toán, hủy có thể không còn hiệu lực; khi đó phải chuyển sang quy trình return/recall.

### 10.2. Điều kiện giải phóng hold

Chỉ giải phóng hold khi:

- Lệnh bị từ chối cuối cùng.
- Lệnh được hủy trước khi có thể quyết toán và có xác nhận hợp lệ.
- Lệnh được ghi sổ, khi đó hold chuyển sang trạng thái đã sử dụng và được giải phóng tương ứng.
- Có căn cứ hết hiệu lực theo chính sách và đã xác minh lệnh không còn khả năng thực hiện.

Không giải phóng hold chỉ vì ứng dụng đã hết thời gian chờ hoặc khách hàng bấm hủy nhưng chưa có kết quả.

### 10.3. Thay đổi số tiền hoặc người nhận

Thay đổi số tiền, đồng tiền, tài khoản nguồn hoặc người thụ hưởng làm thay đổi nghĩa vụ thanh toán. Không gửi payload mới với cùng request key. Cần hủy/sửa theo trạng thái và tạo chỉ thị mới sau khi lệnh gốc không còn có thể được thực hiện hoặc có quy trình amendment được hỗ trợ.

Nếu lệnh gốc đã settled, thay đổi người nhận không phải sửa dữ liệu; phải xử lý tra soát, thu hồi hoặc giao dịch mới có căn cứ.

## 11. Lệnh gửi lại từ đối tác và giao dịch theo lô

### 11.1. Đối tác gửi lại thông điệp

Ngân hàng có thể nhận lại cùng thông điệp từ switch, clearing, ngân hàng đại lý hoặc tổ chức thẻ. Cần đối chiếu:

- Message ID và original message reference.
- End-to-end ID/payment ID.
- Settlement reference.
- Số tiền, đồng tiền, tài khoản nguồn/đích.
- Loại thông điệp: yêu cầu thanh toán, ACK, status, settlement, return hay reversal.

Một status message lặp không tạo bút toán. Một settlement report lặp không tạo thêm dòng tiền. Một return message lặp không ghi giảm nghĩa vụ nhiều lần.

### 11.2. File thanh toán theo lô

Với file lệnh có nhiều dòng:

- File ID nhận diện lần nộp file.
- Mỗi dòng có instruction/line ID ổn định.
- Gửi lại toàn file phải đối chiếu từng dòng, không ghi nhận toàn bộ file như một lô mới.
- Dòng đã thành công giữ nguyên kết quả; dòng pending tiếp tục được tra cứu; dòng bị từ chối có kết quả riêng.
- Một file mới có thể chứa lệnh mới, nhưng phải có line ID và chỉ thị riêng.

Không chỉ dựa trên tổng số tiền file để chống trùng; hai file độc lập có thể có tổng tiền giống nhau.

### 11.3. Giao dịch thẻ và ủy quyền

Giao dịch thẻ có thể có authorization, clearing, presentment, reversal và refund. Một authorization retry không tạo thêm khoản giữ; một presentment lặp không tạo thêm ghi Nợ. Tuy nhiên, giao dịch mua riêng biệt tại cùng đơn vị chấp nhận thẻ có thể có số tiền giống nhau và phải được ghi nhận riêng nếu có hai giao dịch thực tế.

## 12. Tải cao, độ trễ và khả năng xử lý

### 12.1. Đo riêng thời gian phản hồi và thời gian hoàn tất

Không gộp thời gian phản hồi ban đầu với thời gian thanh toán cuối:

- P95/P99 từ khi gửi đến khi ngân hàng xác nhận đã tiếp nhận.
- P95/P99 từ khi tiếp nhận đến khi kiểm tra và giữ tiền xong.
- P95/P99 từ khi gửi đối tác đến khi có ACK.
- P95/P99 từ khi gửi đến khi có kết quả settlement cuối.
- P95/P99 từ khi settlement đến khi posting và cập nhật số dư.
- P95/P99 từ khi phát sinh unknown đến khi giải quyết tra soát.

Ngân hàng có thể trả phản hồi Pending nhanh dù settlement còn chờ. Không dùng chỉ số phản hồi nhanh để tuyên bố giao dịch hoàn tất nhanh.

### 12.2. Chỉ số tải và tồn đọng

- Số request/giây theo kênh, loại giao dịch và phân khúc.
- Tỷ lệ retry trên tổng chỉ thị gốc.
- Tỷ lệ request trùng được nhận diện và trả trạng thái gốc.
- Số lượng và tuổi lệnh pending/unknown.
- Số lượng/giá trị hold còn mở.
- Backlog thông điệp gửi/nhận và settlement chưa đối chiếu.
- Tỷ lệ duplicate hold, duplicate posting và duplicate settlement.
- Tỷ lệ lệnh bị từ chối do thiếu số dư/hạn mức.
- Tỷ lệ cảnh báo và giao dịch phải xử lý thủ công.
- P95/P99 thời gian giải phóng hold sau khi có kết quả cuối.

### 12.3. Quy tắc khi hàng đợi tăng

Khi lượng lệnh vượt năng lực xử lý:

- Không xác nhận Accepted nếu chưa ghi nhận được chỉ thị và trạng thái giữ tiền/hạn mức tương ứng.
- Không biến một request đang chờ thành nhiều transaction để tăng throughput.
- Ưu tiên tra cứu trạng thái giao dịch gốc và xử lý kết quả settlement để tránh tiền bị giữ lâu không cần thiết.
- Giữ nguyên thứ tự và quan hệ phụ thuộc của các chỉ thị trong cùng lô/chuỗi thanh toán.
- Không để retry liên tục chiếm hết năng lực xử lý lệnh mới hoặc tra soát.
- Có cơ chế cảnh báo khi tuổi tồn và backlog vượt ngưỡng được duyệt.
- Khi không thể xác định kết quả, trả trạng thái chờ rõ ràng thay vì kết luận thành công/thất bại giả.

### 12.4. Tính đúng quan trọng hơn việc trả trạng thái thành công giả

Trong tải cao, ngân hàng có thể cần trả Pending hoặc Unknown để giữ tính trung thực của trạng thái. Không được giảm số dư khả dụng hai lần, ghi Nợ hai lần hoặc bỏ mất một lệnh độc lập chỉ để cải thiện tỷ lệ phản hồi thành công.

## 13. Đối soát giao dịch retry và giao dịch chưa rõ kết quả

### 13.1. Đối soát theo chỉ thị gốc

Mỗi Instruction ID phải có một chuỗi sự kiện:

1. Chỉ thị và sự kiện xác thực của khách hàng.
2. Các lần truyền request/retry.
3. Kết quả tiếp nhận và kiểm tra.
4. Hold/reservation đã tạo và đã giải phóng.
5. Thông điệp gửi sang đối tác.
6. ACK/status/settlement/return/reversal.
7. Bút toán GL và sổ phụ.
8. Biên nhận/kết quả trả cho khách hàng.

Nhiều transmission attempt có thể trỏ về một instruction và một transaction. Đối soát phải gom theo quan hệ gốc, không đếm số thông điệp như số giao dịch.

### 13.2. Đối soát số dư

Với từng tài khoản:

- Ledger balance phải bằng số dư đầu kỳ cộng các bút toán đã post.
- Available balance phải tính từ ledger trừ hold/block còn hiệu lực cộng hạn mức khả dụng theo sản phẩm.
- Tổng hold phải bằng tổng reservation đang hiệu lực theo từng transaction/instruction.
- Khi post hoặc reject/cancel, hold tương ứng phải được giải phóng đúng một lần.
- Không có một hold bị gắn vào nhiều instruction.
- Không có một instruction tạo nhiều posting ID cho cùng một nghĩa vụ.

### 13.3. Đối soát clearing và sao kê

Đối chiếu transaction ID, end-to-end reference, settlement reference, số tiền, đồng tiền, tài khoản và ngày giá trị giữa:

- Hệ thống tiếp nhận lệnh.
- Hệ thống thanh toán/switch.
- Clearing/settlement report.
- Sao kê tài khoản thanh toán/nostro.
- GL và sổ phụ khách hàng.

Nếu realtime message và statement file cùng mô tả một settlement, chỉ ghi nhận một dòng tiền; giữ cả hai nguồn làm bằng chứng.

### 13.4. Xử lý unknown

Unknown phải có:

- Instruction ID và Bank transaction ID nếu đã cấp.
- Số tiền, đồng tiền, tài khoản nguồn/đích.
- Thời điểm gửi và lần retry gần nhất.
- Hold hiện tại.
- Đối tác/kênh đang chờ xác nhận.
- Người phụ trách, tuổi tồn và hạn tra soát.
- Kết quả đối chiếu mới nhất và hành động tiếp theo.

Không đóng unknown chỉ vì đã gửi tra soát. Chỉ đóng khi có kết quả cuối, giao dịch đã được ghi sổ, bị từ chối, hủy hợp lệ, trả lại hoặc xử lý theo quyết định có thẩm quyền.

## 14. Ngoại lệ và cách xử lý

| Tình huống | Kiểm tra nghiệp vụ | Kết quả mong đợi |
|---|---|---|
| Khách hàng gửi lại cùng key khi lệnh đang validating | Tra cứu Instruction ID và nội dung gốc | Trả pending; không tạo lệnh mới. |
| Retry cùng key sau khi hold đã tạo | Kiểm tra Hold ID | Trả transaction gốc; không tăng hold. |
| Retry cùng key sau khi settled | Kiểm tra settlement/posting reference | Trả kết quả thành công gốc; không ghi Nợ lần hai. |
| Retry cùng key sau khi rejected | Kiểm tra rejection cuối | Trả kết quả từ chối; lệnh mới cần chỉ thị/key mới. |
| Cùng key nhưng đổi số tiền | So sánh payload với chỉ thị gốc | Từ chối xung đột; giữ nguyên lệnh gốc. |
| Cùng key nhưng đổi người thụ hưởng | Kiểm tra chỉ thị và xác thực | Từ chối xung đột; không định tuyến sang người nhận mới. |
| Key khác nhưng nội dung giống | Kiểm tra sự kiện xác thực và ý định riêng | Xác minh; không tự deduplicate theo payload. |
| Hai lệnh độc lập cùng số tiền, cùng người nhận | Kiểm tra hai Instruction ID và hai xác thực | Xử lý riêng nếu cả hai hợp lệ. |
| Hai lệnh đồng thời cùng tài khoản nhưng chỉ đủ tiền cho một | Kiểm tra số dư và reservation theo thứ tự tiếp nhận | Chỉ nhận/giữ được lệnh đủ điều kiện; lệnh còn lại xử lý theo chính sách. |
| Ứng dụng timeout sau khi lệnh được gửi đối tác | Tra cứu trạng thái clearing | Giữ unknown; không gửi mã mới. |
| Đối tác ACK nhưng chưa settlement | Xác định loại ACK | Tiếp tục pending; không ghi thành công cuối. |
| Settlement thành công nhưng phản hồi thất lạc | Đối chiếu statement/reference | Một lần posting; trả kết quả gốc khi retry. |
| Rejection đến sau nhiều lần retry | Liên kết rejection với lệnh gốc | Giải phóng một hold; mọi retry nhận cùng kết quả. |
| Cancel request timeout | Tra cứu trạng thái cancel/settlement | Giữ cancel pending; không giải phóng sớm. |
| Cancel được xác nhận trước settlement | Kiểm tra mã xác nhận hủy | Giải phóng hold một lần; không post debit. |
| Cancel đến sau settlement | Kiểm tra dòng tiền thực tế | Chuyển sang return/recall; không coi là hủy trước thanh toán. |
| File lệnh gửi lại toàn bộ | Đối chiếu File ID và line ID | Dòng cũ không post lại; dòng mới được nhận diện riêng. |
| Một settlement xuất hiện trong realtime và statement | So sánh settlement reference | Chỉ ghi nhận một dòng tiền. |
| Hold đã post nhưng chưa release | Đối chiếu posting ID và Hold ID | Giải phóng hold tương ứng; tránh giảm available hai lần. |
| Hold bị release hai lần | Đối chiếu lịch sử hold | Chỉ một lần release có hiệu lực; khôi phục sai lệch khả dụng theo quy trình. |
| Giao dịch pending qua ngày nghiệp vụ | Giữ Instruction ID và value date | Tiếp tục trạng thái gốc; không tạo lệnh mới do sang ngày. |
| Retry đến sau khi kết thúc thời hạn lưu chi tiết | Kiểm tra tombstone/reference tối thiểu và statement | Không xử lý mù; tra soát để tránh lệnh cũ bị thực hiện lại. |
| Tải cao làm backlog vượt SLA | Xem tuổi tồn và năng lực xử lý | Cảnh báo/escalate; trả trạng thái chờ trung thực, không giả thành công. |
| Một phần giao dịch được quyết toán | Đối chiếu số tiền đã settle và còn lại | Ghi nhận phần thực tế; quản lý phần còn lại riêng theo trạng thái. |

## 15. Tiêu chí nghiệm thu nghiệp vụ

Các số liệu trong case LOAD-771 là giả định để kiểm tra quy tắc. SLA và thời hạn lưu request key phải được phê duyệt theo kênh và vòng đời thanh toán.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| PL-01 | Ledger1.000m, hold cũ100m | Available ban đầu900m. |
| PL-02 | CMD-771/K-771 được nhận và giữ120m | Ledger không đổi; available780m; có một Hold ID. |
| PL-03 | K-771 được gửi lại khi CMD-771 đang pending | Trả cùng transaction ID/trạng thái; không tạo hold thứ hai. |
| PL-04 | K-771 gửi lại nhiều lần trước settlement | Tổng hold CMD-771 vẫn120m. |
| PL-05 | K-771 gửi lại sau khi CMD-771 đã posted | Trả kết quả gốc; không tạo posting mới. |
| PL-06 | K-771 gửi lại với số tiền khác | Từ chối xung đột payload; giữ nguyên lệnh gốc. |
| PL-07 | K-771 gửi lại với tài khoản thụ hưởng khác | Từ chối xung đột; không định tuyến sang người nhận mới. |
| PL-08 | CMD-772 có Instruction ID/key/xác thực riêng, cùng nguồn/người nhận/số tiền120m | Xử lý là lệnh độc lập nếu đủ số dư và hạn mức. |
| PL-09 | CMD-771 và CMD-772 đều được giữ | Tổng hold gồm hold cũ là340m; available660m. |
| PL-10 | Cả CMD-771 và CMD-772 được post120m mỗi lệnh | Ledger760m; hold cũ100m; available660m. |
| PL-11 | CMD-772 bị rejected trước settlement | Không ghi Nợ CMD-772; giải phóng hold120m đúng một lần. |
| PL-12 | Hai lệnh độc lập cùng tài khoản nhưng available chỉ đủ một | Không cho tổng hold vượt available/hạn mức. |
| PL-13 | Hai thông điệp khác ID cùng tham chiếu một Instruction ID gốc | Chỉ một nghĩa vụ thanh toán. |
| PL-14 | Cùng request key nhưng nội dung thay đổi | Từ chối conflict; không ghi đè dữ liệu gốc. |
| PL-15 | Timeout trước khi ngân hàng tiếp nhận | Tra cứu cùng key; chỉ tạo một chỉ thị khi tiếp nhận được. |
| PL-16 | Timeout sau khi hold đã tạo | Retry trả trạng thái pending và Hold ID gốc. |
| PL-17 | Timeout sau khi gửi clearing | Giữ unknown; không tạo lệnh mới hoặc giải phóng hold khi chưa có kết quả. |
| PL-18 | Đối tác ACK tiếp nhận nhưng chưa settlement | Không đánh dấu giao dịch thành công cuối. |
| PL-19 | Settlement đã thành công nhưng phản hồi thất lạc | Retry trả kết quả success gốc; một posting duy nhất. |
| PL-20 | Rejection cuối cùng đến sau nhiều retry | Một rejection cho lệnh gốc; release hold đúng một lần. |
| PL-21 | Cancel request còn pending | Hold tiếp tục tồn tại nếu lệnh còn khả năng settlement. |
| PL-22 | Cancel được xác nhận trước settlement | Không post debit; giải phóng hold một lần. |
| PL-23 | Cancel sau settlement | Xử lý return/recall, không xóa giao dịch gốc. |
| PL-24 | Hai lệnh độc lập có hai approval riêng | Mỗi lệnh đáp ứng ma trận quyền riêng. |
| PL-25 | Retry cùng lệnh đang chờ phê duyệt | Không tạo vòng phê duyệt mới hoặc bỏ qua phê duyệt. |
| PL-26 | Realtime status và statement cùng mô tả settlement | Chỉ một lần ghi nhận tiền và posting. |
| PL-27 | Hold chuyển sang posted | Release đúng hold; available không bị trừ hai lần. |
| PL-28 | Hàng đợi tăng mạnh | Theo dõi P95/P99, backlog, tuổi pending và tỷ lệ duplicate. |
| PL-29 | Unknown còn qua ngày | Có owner, tuổi tồn, hold, reference và hạn tra soát; không tạo lệnh mới do sang ngày. |
| PL-30 | Kết thúc đối soát | Instruction, request attempts, holds, settlement, GL, sổ phụ và statement khớp; không còn duplicate posting chưa xử lý. |

## 16. Checklist xử lý retry khi tải cao

- [ ] Đã xác định Instruction ID và request/idempotency key của chỉ thị gốc.
- [ ] Đã so sánh nội dung tài chính của lần gửi lại với chỉ thị gốc.
- [ ] Cùng key nhưng payload khác đã bị từ chối xung đột.
- [ ] Đã tra cứu trạng thái gốc trước khi gửi lại hoặc tạo lệnh mới.
- [ ] Đã phân biệt Received/Validating/Held/Sent/Unknown/Settled/Posted/Rejected.
- [ ] Retry cùng chỉ thị không tạo thêm hold, usage hạn mức hoặc bút toán.
- [ ] Hai lệnh độc lập có chỉ thị và xác thực riêng được xử lý riêng.
- [ ] Kiểm tra số dư và reservation đồng thời không làm vượt số dư khả dụng.
- [ ] Hold chuyển sang posted/rejected/cancelled được giải phóng đúng một lần.
- [ ] ACK tiếp nhận không bị coi nhầm là settlement.
- [ ] Cancel pending không bị coi là cancelled.
- [ ] Giao dịch unknown có người phụ trách và hạn tra soát.
- [ ] Đã đối chiếu settlement reference, sao kê, GL và sổ phụ.
- [ ] P95/P99, tỷ lệ retry, backlog và tuổi tồn được theo dõi.
- [ ] Báo cáo cuối ngày phân biệt retry, lệnh độc lập và giao dịch chưa rõ kết quả.

Trong tải giao dịch cao, ngân hàng phải bảo đảm mỗi chỉ thị gốc chỉ tạo một nghĩa vụ thanh toán, một khoản giữ tương ứng và một lần ghi sổ cho mỗi kết quả thực tế. Retry cùng request key trả về trạng thái của giao dịch gốc; hai chỉ thị độc lập phải được xử lý riêng khi có bằng chứng xác thực riêng. Khi kết quả chưa rõ, giữ trạng thái unknown, bảo toàn hold hợp lệ và tra soát theo mã gốc. Chỉ đóng giao dịch sau khi trạng thái thanh toán, số dư, hạn mức, bút toán và sao kê đã được đối chiếu.
