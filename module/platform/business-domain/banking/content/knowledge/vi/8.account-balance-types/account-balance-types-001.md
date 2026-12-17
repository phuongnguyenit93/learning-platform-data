# Số dư ghi sổ và số dư có thể sử dụng

Trong ngân hàng, số dư ghi sổ và số dư có thể sử dụng trả lời hai câu hỏi khác nhau. Số dư ghi sổ cho biết số tiền đã được ghi nhận vào tài khoản bằng các bút toán đã hạch toán. Số dư có thể sử dụng cho biết khách hàng hiện được phép chi hoặc rút bao nhiêu sau khi tính các khoản giữ chỗ, phong tỏa, hạn mức tín dụng được phép và các điều kiện của sản phẩm.

Hai số dư có thể khác nhau mà không có sai lệch kế toán. Ví dụ, tài khoản có số dư ghi sổ 20 triệu đồng nhưng đang giữ chỗ 5 triệu đồng cho lệnh chuyển tiền và phong tỏa 3 triệu đồng theo quyết định có thẩm quyền. Nếu không có hạn mức thấu chi và không có khoản khấu trừ nào khác, số dư có thể sử dụng là 12 triệu đồng. Việc giữ chỗ hoặc phong tỏa làm giảm khả năng sử dụng tiền, nhưng không tự tạo bút toán ghi Nợ số tiền đó.

## 1. Số dư ghi sổ là gì?

Số dư ghi sổ (ledger balance hoặc book balance) là số dư được xác định từ các bút toán đã hạch toán vào tài khoản đến một thời điểm hoặc ngày hạch toán cụ thể. Với tài khoản tiền gửi của khách hàng, bút toán ghi Có thường làm tăng số dư tiền gửi; bút toán ghi Nợ thường làm giảm số dư tiền gửi.

Số dư ghi sổ phải truy vết được đến các giao dịch và bút toán cấu thành. Mỗi khoản phát sinh cần xác định ít nhất:

- Tài khoản khách hàng và đồng tiền.
- Mã giao dịch hoặc chứng từ gốc.
- Số tiền, chiều ghi Nợ/Ghi Có và nội dung nghiệp vụ.
- Ngày giao dịch, ngày hạch toán và ngày giá trị nếu có.
- Trạng thái hạch toán, người hoặc đơn vị phê duyệt và tham chiếu bút toán đảo/hoàn trả nếu phát sinh.

Số dư ghi sổ không được sửa trực tiếp để xử lý một khiếu nại hoặc làm khớp một báo cáo. Nếu một bút toán sai, ngân hàng phải lập bút toán điều chỉnh hoặc đảo theo quy trình, có lý do, phê duyệt và tham chiếu đến bút toán ban đầu. Lịch sử ban đầu vẫn phải tra cứu được.

Đối với tiền gửi, có thể biểu diễn:

\[
\text{Số dư ghi sổ cuối kỳ}
= \text{Số dư đầu kỳ}
+ \text{Tổng ghi Có đã hạch toán}
- \text{Tổng ghi Nợ đã hạch toán}
\]

Công thức này áp dụng cho một tài khoản và một đồng tiền. Nếu tài khoản có nhiều loại tiền hoặc báo cáo hợp nhất nhiều tài khoản, phải quy định rõ cách quy đổi và phạm vi tổng hợp; không cộng trực tiếp số tiền khác đồng tiền.

## 2. Số dư có thể sử dụng là gì?

Số dư có thể sử dụng (available balance) là số tiền khách hàng được phép sử dụng tại thời điểm kiểm tra, sau khi áp dụng các khoản giữ chỗ, phong tỏa, hạn mức và điều kiện giao dịch. Đây là số dư được dùng khi đánh giá một lệnh rút tiền, chuyển tiền, thanh toán hoặc trích nợ có đủ điều kiện về tiền hay không.

Một cách biểu diễn phổ biến cho tài khoản tiền gửi là:

\[
\begin{aligned}
\text{Số dư có thể sử dụng} ={}&
\text{Số dư ghi sổ}\\
&+ \text{Hạn mức tín dụng còn được phép sử dụng}\\
&- \text{Khoản giữ chỗ chưa hạch toán}\\
&- \text{Khoản phong tỏa chưa được phản ánh trong giữ chỗ}\\
&- \text{Khoản ghi Nợ đang chờ hoặc nghĩa vụ khác phải khấu trừ}
\end{aligned}
\]

Đây là mô hình nghiệp vụ khái quát. Thành phần được cộng hoặc trừ phải theo chính sách từng sản phẩm. Chỉ tính phần hạn mức tín dụng đã được phê duyệt, còn hiệu lực, chưa sử dụng và có thể rút tại thời điểm kiểm tra. Không tính một khoản tín dụng đang chờ phê duyệt hoặc đã bị đình chỉ. Không trừ hai lần cùng một khoản nếu khoản phong tỏa đã được thể hiện trong số giữ chỗ.

Một số ngân hàng có thể gọi số dư sau khi trừ giữ chỗ là số dư khả dụng, số dư được phép rút hoặc số dư có thể chi. Tên gọi có thể khác nhau; định nghĩa, cách tính và thời điểm cập nhật phải được công bố rõ cho từng sản phẩm và kênh.

## 3. Phân biệt các thành phần làm hai số dư khác nhau

| Thành phần | Ý nghĩa | Ảnh hưởng đến số dư ghi sổ | Ảnh hưởng đến số dư có thể sử dụng |
|---|---|---|---|
| Bút toán ghi Có đã hạch toán | Tiền đã được ghi nhận vào tài khoản | Tăng | Thường tăng nếu không có hạn chế hoặc giữ chỗ mới. |
| Bút toán ghi Nợ đã hạch toán | Tiền đã được ghi nhận giảm khỏi tài khoản | Giảm | Giảm theo số tiền ghi Nợ. |
| Khoản giữ chỗ | Dành trước một phần tiền cho giao dịch đã được tiếp nhận hoặc chấp thuận nhưng chưa ghi Nợ cuối cùng | Không đổi | Giảm trong thời gian giữ chỗ còn hiệu lực. |
| Phong tỏa | Hạn chế quyền sử dụng một phần hoặc toàn bộ tiền theo căn cứ hợp lệ | Không đổi chỉ vì thao tác phong tỏa | Giảm theo số tiền bị phong tỏa và phạm vi quyết định. |
| Tiền đến chưa được xác nhận cuối cùng | Khoản chuyển đến, séc hoặc khoản thu đang chờ xác nhận | Chưa tăng nếu chưa hạch toán | Thông thường chưa được sử dụng; chỉ cộng khi chính sách cho phép và điều kiện nhận tiền đã đạt. |
| Hạn mức thấu chi hoặc tín dụng liên kết | Khoản tín dụng được phép sử dụng ngoài số tiền gửi | Không làm tăng số dư ghi sổ tiền gửi | Có thể làm tăng số dư có thể sử dụng trong phạm vi hạn mức còn lại. |
| Phí hoặc lãi đã hạch toán | Khoản phí ghi Nợ hoặc lãi ghi Có theo sản phẩm | Thay đổi theo bút toán | Thay đổi tương ứng, sau khi tính các khoản giữ chỗ và hạn chế khác. |
| Giao dịch bị từ chối trước hạch toán | Yêu cầu không được thực hiện và không có bút toán cuối cùng | Không đổi | Khoản giữ chỗ liên quan phải được giải phóng; số dư có thể sử dụng được phục hồi. |

### 3.1. Khoản giữ chỗ

Khoản giữ chỗ thường xuất hiện khi khách hàng thanh toán thẻ, đặt lệnh chuyển tiền hoặc thực hiện giao dịch mà ngân hàng cần dành trước tiền để tránh sử dụng cùng một khoản tiền cho nhiều yêu cầu. Khoản giữ chỗ có mã tham chiếu, số tiền, thời điểm bắt đầu, thời hạn và trạng thái riêng.

Khi giao dịch hoàn tất, ngân hàng hạch toán ghi Nợ và giải phóng khoản giữ chỗ tương ứng. Khi giao dịch bị hủy hoặc hết hiệu lực mà không phát sinh hạch toán, khoản giữ chỗ phải được giải phóng theo chính sách. Không được vừa giữ chỗ toàn bộ số tiền vừa trừ thêm cùng khoản tiền đó lần thứ hai khi tính số dư có thể sử dụng.

### 3.2. Phong tỏa

Phong tỏa là hạn chế quyền sử dụng tiền theo căn cứ pháp lý, hợp đồng hoặc quyết định có thẩm quyền. Hồ sơ phong tỏa phải thể hiện tài khoản, số tiền hoặc phạm vi, loại giao dịch bị hạn chế, thời điểm hiệu lực, căn cứ và người có thẩm quyền.

Phong tỏa 3 triệu đồng không có nghĩa ngân hàng đã ghi Nợ 3 triệu đồng. Tiền vẫn thuộc số dư ghi sổ của tài khoản theo cách hạch toán áp dụng, nhưng khách hàng không được sử dụng trong phạm vi phong tỏa. Khi gỡ phong tỏa, ngân hàng cập nhật số dư có thể sử dụng theo quyết định hợp lệ; không ghi Có lại khoản tiền nếu trước đó chưa có bút toán ghi Nợ.

### 3.3. Hạn mức thấu chi và tín dụng

Hạn mức thấu chi có thể cho phép khách hàng chi vượt số dư tiền gửi đến giới hạn được phê duyệt. Hạn mức phải được quản lý riêng với số dư ghi sổ tiền gửi. Phần được cộng vào số dư có thể sử dụng là hạn mức còn lại, còn hiệu lực, đủ điều kiện rút và chưa bị khóa.

Ví dụ, tài khoản có số dư ghi sổ 2 triệu đồng và hạn mức thấu chi 5 triệu đồng còn được sử dụng. Nếu không có giữ chỗ hoặc phong tỏa, số dư có thể sử dụng có thể là 7 triệu đồng. Khi khách hàng sử dụng thấu chi 3 triệu đồng, khoản vay hoặc dư nợ thấu chi tăng theo bút toán tương ứng; không trình bày như thể số dư tiền gửi ghi sổ đã tăng thêm 3 triệu đồng.

## 4. Cách tính qua ví dụ số dư

Giả sử tài khoản thanh toán VND có số dư ghi sổ 20.000.000 đồng. Tài khoản có các khoản sau:

| Khoản mục | Số tiền | Cách tính |
|---|---:|---|
| Số dư ghi sổ | 20.000.000 | Số dư đã hạch toán |
| Giữ chỗ lệnh chuyển tiền đang xử lý | 5.000.000 | Trừ khỏi số dư có thể sử dụng |
| Giữ chỗ giao dịch thẻ | 1.000.000 | Trừ khỏi số dư có thể sử dụng |
| Phong tỏa theo quyết định | 2.000.000 | Trừ khỏi số dư có thể sử dụng, giả sử chưa nằm trong khoản giữ chỗ |
| Hạn mức thấu chi còn được phép sử dụng | 3.000.000 | Cộng vào số dư có thể sử dụng |

Số dư có thể sử dụng:

\[
20.000.000 - 5.000.000 - 1.000.000 - 2.000.000
+ 3.000.000 = 15.000.000\ \text{đồng}
\]

Khách hàng có thể thực hiện lệnh mới tối đa 15 triệu đồng nếu không có hạn chế khác và lệnh đáp ứng các điều kiện về hạn mức, xác thực và phê duyệt. Số dư ghi sổ vẫn là 20 triệu đồng cho đến khi có bút toán mới.

Nếu lệnh chuyển tiền 5 triệu đồng hoàn tất, ngân hàng ghi Nợ tài khoản 5 triệu đồng và giải phóng khoản giữ chỗ 5 triệu đồng. Số dư ghi sổ mới là 15 triệu đồng. Các khoản còn lại gồm giữ chỗ thẻ 1 triệu, phong tỏa 2 triệu và hạn mức thấu chi còn 3 triệu, nên số dư có thể sử dụng vẫn là:

\[
15.000.000 - 1.000.000 - 2.000.000 + 3.000.000
= 15.000.000\ \text{đồng}
\]

Số dư có thể sử dụng không đổi trong ví dụ này vì khoản giữ chỗ 5 triệu đã được thay bằng bút toán ghi Nợ 5 triệu. Nếu lệnh bị từ chối trước khi hạch toán, không ghi Nợ 5 triệu; khi giải phóng giữ chỗ, số dư ghi sổ vẫn là 20 triệu và số dư có thể sử dụng tăng từ 15 triệu lên 20 triệu đồng.

## 5. Tiền đến đang chờ và ngày hạch toán

Không phải mọi khoản tiền khách hàng nhìn thấy trong thông báo đều đã được ghi sổ hoặc có thể sử dụng. Ngân hàng cần phân biệt tiền đã được tiếp nhận, tiền đang chờ xác nhận, tiền đã quyết toán, tiền đã hạch toán và tiền được phép sử dụng.

Ví dụ, khách hàng được thông báo có khoản chuyển đến 4 triệu đồng nhưng ngân hàng chưa nhận xác nhận cuối cùng từ ngân hàng gửi. Nếu khoản tiền chưa đủ điều kiện hạch toán, số dư ghi sổ không tăng và số dư có thể sử dụng không được tự động cộng 4 triệu đồng. Khi giao dịch được xác nhận và ghi Có, cả hai số dư mới được cập nhật theo chính sách.

Ngày giao dịch, ngày hạch toán và ngày giá trị có thể khác nhau:

- **Ngày giao dịch:** ngày khách hàng hoặc bên gửi khởi tạo giao dịch.
- **Ngày hạch toán:** ngày bút toán được ghi nhận vào sổ kế toán.
- **Ngày giá trị:** ngày được dùng để tính lãi hoặc xác định hiệu lực tài chính theo sản phẩm.

Ngày giá trị không tự thay thế ngày hạch toán. Một bút toán có ngày giá trị trong quá khứ nhưng chỉ được ghi sổ sau khi xử lý vẫn phải có thời điểm ghi nhận và dấu vết điều chỉnh rõ ràng. Việc tính lãi hồi tố, nếu có, phải theo quy tắc sản phẩm và được thể hiện đúng trong bút toán lãi.

## 6. Ảnh hưởng của số dư đến từng nghiệp vụ ngân hàng

| Nghiệp vụ | Số dư ghi sổ | Số dư có thể sử dụng và điều kiện |
|---|---|---|
| Nộp tiền mặt | Tăng khi tiền được xác nhận và hạch toán | Tăng sau khi khoản nộp đủ điều kiện sử dụng; có thể bị giữ hoặc hạn chế theo chính sách. |
| Chuyển tiền nội bộ | Tài khoản nguồn ghi Nợ, tài khoản đích ghi Có khi hạch toán | Nguồn phải đủ số dư có thể sử dụng; khoản giữ chỗ của lệnh nguồn được xử lý khi hoàn tất hoặc hủy. |
| Chuyển tiền liên ngân hàng | Ghi Nợ và các bút toán thanh toán theo mô hình của ngân hàng | Không coi thông báo tiếp nhận là hoàn tất; giao dịch chưa rõ kết quả cần tra soát theo mã lệnh gốc. |
| Thanh toán thẻ | Có thể tạo giữ chỗ trước khi ghi Nợ cuối cùng | Số dư có thể sử dụng giảm khi giữ chỗ được áp dụng; khi bút toán thẻ về, giữ chỗ được đối chiếu và giải phóng. |
| Thu phí | Giảm khi phí được hạch toán | Chỉ được thu nếu biểu phí, thời điểm và điều kiện thu hợp lệ; không trừ phí hai lần. |
| Trả lãi tiền gửi | Tăng khi lãi được ghi Có | Tăng theo số lãi được hạch toán, trừ các hạn chế khác. |
| Trích tiền lập tiền gửi có kỳ hạn | Tài khoản thanh toán giảm, tài khoản tiền gửi kỳ hạn tăng | Tiền chỉ được chuyển khi nguồn đủ khả dụng; không tạo hai khoản tiền từ cùng một số dư. |
| Giải ngân khoản vay | Tài khoản dư nợ tăng và tài khoản nhận tiền được ghi Có theo bút toán | Chỉ thực hiện trong hạn mức và sau khi điều kiện giải ngân, quyền phê duyệt đạt yêu cầu. |
| Thu nợ | Ghi giảm dư nợ gốc, ghi nhận lãi/phí theo từng thành phần | Tài khoản thu nợ phải đủ khả dụng hoặc có phương thức thu hợp lệ; không gộp lãi/phí vào giảm gốc sai bản chất. |
| Phong tỏa hoặc gỡ phong tỏa | Không tự làm thay đổi số dư ghi sổ | Số dư có thể sử dụng giảm hoặc tăng theo phạm vi và thời điểm hiệu lực. |

Đối với khoản vay, cần phân biệt số dư tiền gửi với dư nợ. Dư nợ gốc là nghĩa vụ khách hàng còn phải trả; hạn mức tín dụng còn lại là phần khách hàng có thể được giải ngân thêm nếu đáp ứng điều kiện. Không cộng hạn mức chưa giải ngân vào số dư tiền gửi ghi sổ. Với thẻ tín dụng, số dư nợ thẻ, hạn mức khả dụng và số tiền thanh toán đến hạn cũng là các chỉ tiêu khác nhau.

## 7. Nhiều lệnh cùng sử dụng một tài khoản

Khi có nhiều lệnh cùng lúc, ngân hàng phải kiểm tra số dư có thể sử dụng và giữ chỗ hoặc ghi Nợ theo quy tắc bảo đảm một khoản tiền không bị sử dụng cho nhiều lệnh vượt quá khả năng chi trả.

Ví dụ, tài khoản có 10 triệu đồng số dư có thể sử dụng và nhận đồng thời hai lệnh độc lập, mỗi lệnh 7 triệu đồng. Nếu không có hạn mức bổ sung, tối đa một lệnh được phép sử dụng 7 triệu đồng; lệnh còn lại phải bị từ chối hoặc chờ theo quy tắc xử lý. Không được xác nhận cả hai lệnh thành công rồi để số dư khả dụng âm ngoài thỏa thuận thấu chi.

Phải phân biệt:

| Trường hợp | Dấu hiệu | Quy tắc số dư |
|---|---|---|
| Gửi lại cùng một lệnh | Cùng mã lệnh gốc và cùng nội dung; yêu cầu mới chỉ để lấy lại kết quả | Tra cứu trạng thái lệnh gốc; không giữ chỗ hoặc ghi Nợ lần hai. |
| Hai lệnh hợp lệ | Hai mã lệnh khác nhau, mỗi lệnh được khách hàng khởi tạo và xác nhận riêng | Kiểm tra độc lập; nếu cả hai đủ số dư, hạn mức và phê duyệt thì mỗi lệnh được ghi Nợ một lần. |
| Cùng mã lệnh nhưng khác nội dung | Mã tham chiếu trùng nhưng số tiền, tài khoản nhận hoặc dữ liệu trọng yếu khác | Đưa vào ngoại lệ xung đột; không ghi đè hoặc hạch toán như lệnh mới. |

Ví dụ, khách hàng tạo lệnh BAL-801 chuyển 4 triệu đồng. Ứng dụng hết thời gian chờ và gửi lại BAL-801; ngân hàng trả trạng thái hiện tại của lệnh gốc và không trừ thêm 4 triệu đồng. Sau đó khách hàng chủ động tạo BAL-802 cũng chuyển 4 triệu đồng. Đây là lệnh mới. Nếu tài khoản có đủ số dư có thể sử dụng và cả hai lệnh được xác thực, phê duyệt theo quy định thì hai lần ghi Nợ riêng được thực hiện.

Không dùng CIF hoặc số tài khoản làm khóa chống gửi trùng. Một tài khoản có thể phát sinh nhiều giao dịch hợp lệ. Khóa nhận diện phải gắn với từng chỉ thị; số dư được kiểm tra riêng cho từng lệnh theo trạng thái giữ chỗ và bút toán đã có.

## 8. Số dư trong các trạng thái hạn chế

Trạng thái tài khoản có thể giới hạn một số chiều giao dịch mà không làm mất số dư ghi sổ. Ngân hàng phải thể hiện rõ tài khoản bị khóa toàn bộ hay chỉ hạn chế ghi Nợ, ghi Có, rút tiền, chuyển tiền, tất toán hoặc thay đổi thông tin.

| Trạng thái hoặc hạn chế | Tác động đến số dư | Hành động được phép |
|---|---|---|
| Chặn ghi Nợ | Số dư ghi sổ không tự thay đổi; số dư có thể sử dụng cho giao dịch ghi Nợ bằng 0 trong phạm vi bị chặn | Có thể cho phép tra cứu hoặc ghi Có nếu quyết định và sản phẩm cho phép. |
| Chặn ghi Có | Số dư hiện tại không tự thay đổi; tiền đến có thể bị từ chối hoặc chuyển xử lý chờ | Chỉ nhận tiền theo ngoại lệ được phép hoặc khi hạn chế được gỡ. |
| Phong tỏa một phần | Số dư ghi sổ giữ nguyên; số dư có thể sử dụng giảm theo số tiền phong tỏa | Sử dụng phần không bị phong tỏa nếu quyết định cho phép. |
| Phong tỏa toàn bộ | Số dư ghi sổ giữ nguyên; số dư có thể sử dụng bằng 0 hoặc theo ngoại lệ được phê duyệt | Không thực hiện giao dịch trong phạm vi phong tỏa; chỉ xử lý ngoại lệ theo thẩm quyền. |
| Tài khoản ngủ đông | Số dư ghi sổ vẫn được duy trì; quyền giao dịch có thể yêu cầu xác minh lại | Khôi phục sau khi xác thực và hoàn thành điều kiện chính sách. |
| Đóng tài khoản | Số dư cuối cùng phải được xử lý hoặc chuyển sang tài khoản chờ phù hợp theo quy trình | Không tiếp nhận giao dịch thông thường mới; xử lý hậu đóng theo quy định. |

Nếu khách hàng có số dư ghi sổ 6 triệu đồng nhưng bị chặn toàn bộ giao dịch ghi Nợ, ngân hàng không được hiển thị số dư ghi sổ bằng 0 chỉ để thể hiện trạng thái khóa. Cần hiển thị riêng số dư và quyền sử dụng. Nếu khách hàng được phép nhận tiền vào, khoản ghi Có mới được xử lý theo phạm vi hạn chế; khoản tiền mới không tự động gỡ lệnh phong tỏa cũ.

## 9. Tính đúng số dư khi tải cao

Khi lưu lượng giao dịch tăng, rủi ro lớn là nhiều lệnh cùng đọc một số dư cũ và cùng được chấp nhận trước khi khoản giữ chỗ hoặc bút toán được cập nhật. Nghiệp vụ phải bảo đảm mọi quyết định chấp nhận chi tiền đều dựa trên số dư có thể sử dụng nhất quán tại thời điểm xử lý.

Các yêu cầu cần xác định gồm:

- Độ trễ từ khi nhận lệnh đến khi kiểm tra số dư, tạo giữ chỗ hoặc ghi Nợ và trả kết quả; theo dõi p95, p99 theo từng kênh và loại giao dịch.
- Số dư có thể sử dụng phải phản ánh các lệnh đã được giữ chỗ, khoản phong tỏa, bút toán mới và hạn mức còn lại có hiệu lực.
- Hai lệnh độc lập cùng tài khoản phải được đánh giá theo số dư sau khi tính các lệnh đã được chấp nhận trước đó, không cùng dùng một phần tiền.
- Retry cùng mã lệnh không tạo giữ chỗ, phí hoặc bút toán mới; hai mã lệnh khác nhau vẫn được xét như hai chỉ thị hợp lệ.
- Khi không xác định được trạng thái giao dịch, phải giữ trạng thái chưa rõ kết quả và tra cứu bằng mã lệnh gốc; không tự giải phóng giữ chỗ hoặc ghi Có để làm số dư khớp.
- Mọi thay đổi hạn mức, phong tỏa hoặc gỡ phong tỏa phải có thời điểm hiệu lực và người phê duyệt; giao dịch dùng đúng quyết định có hiệu lực tại điểm kiểm tra.

Ngưỡng độ trễ cụ thể cần do ngân hàng quy định theo kênh, sản phẩm và mức độ rủi ro. Một phản hồi “đã tiếp nhận” không được hiển thị là “đã chuyển tiền” hoặc “đã ghi Có” nếu bút toán và kết quả thanh toán chưa được xác nhận.

## 10. Đối soát số dư và giao dịch chưa rõ kết quả

Đối soát cần xác nhận số dư ghi sổ được cấu thành từ các bút toán nào và số dư có thể sử dụng được tính từ những khoản giữ chỗ, phong tỏa và hạn mức nào. Ít nhất cần so khớp:

1. Số dư đầu kỳ với số dư cuối kỳ trước đã xác nhận.
2. Tổng bút toán ghi Nợ và ghi Có theo tài khoản, đồng tiền và ngày hạch toán.
3. Các khoản giữ chỗ đang mở, đã sử dụng, đã hết hạn hoặc đã giải phóng.
4. Các quyết định phong tỏa, gỡ phong tỏa và số tiền còn bị hạn chế.
5. Hạn mức thấu chi hoặc tín dụng được phép sử dụng và phần đã dùng.
6. Giao dịch đã tiếp nhận nhưng chưa có kết quả cuối, bao gồm giao dịch chuyển tiền và khoản ghi Có đến.
7. Số dư trên hệ thống sản phẩm, sao kê khách hàng và sổ cái kế toán.

Nếu lệnh chuyển tiền đã ghi Nợ nhưng chưa nhận xác nhận từ ngân hàng nhận, số dư ghi sổ đã phản ánh bút toán ghi Nợ theo mô hình hạch toán; trạng thái thanh toán vẫn cần tra soát. Không tự ghi Có lại tiền hoặc tạo lệnh mới chỉ vì chưa nhận phản hồi. Khi có kết quả thất bại và đủ căn cứ hoàn trả, ghi bút toán hoàn trả hoặc đảo có tham chiếu giao dịch gốc.

Danh sách ngoại lệ phải có mã tài khoản, mã lệnh, số tiền, đồng tiền, trạng thái bút toán, trạng thái giữ chỗ, trạng thái thanh toán, nguyên nhân, người phụ trách và thời hạn xử lý. Giao dịch chưa rõ kết quả không được đóng chỉ vì đã qua thời điểm chốt ngày; cần tiếp tục theo dõi đến khi có kết luận và bút toán tương ứng.

## 11. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| AB-01 | Tài khoản mở mới chưa phát sinh giao dịch tiền | Số dư ghi sổ và số dư có thể sử dụng bằng 0 nếu không có hạn mức hoặc khoản ghi nhận khác. |
| AB-02 | Khách hàng nộp 10 triệu đồng và tiền được hạch toán | Số dư ghi sổ tăng 10 triệu đồng; số dư có thể sử dụng tăng tương ứng nếu không có giữ chỗ hoặc hạn chế. |
| AB-03 | Tài khoản có 20 triệu đồng, giữ chỗ 5 triệu đồng và phong tỏa 3 triệu đồng | Số dư ghi sổ vẫn là 20 triệu đồng; số dư có thể sử dụng là 12 triệu đồng nếu không có hạn mức hoặc khấu trừ khác. |
| AB-04 | Giao dịch được giữ chỗ 5 triệu đồng rồi hoàn tất | Ghi Nợ 5 triệu đồng và giải phóng giữ chỗ tương ứng; không trừ hai lần trong số dư có thể sử dụng. |
| AB-05 | Giao dịch bị từ chối trước hạch toán sau khi đã giữ chỗ | Không phát sinh ghi Nợ; giữ chỗ được giải phóng và số dư có thể sử dụng được phục hồi. |
| AB-06 | Phong tỏa 3 triệu đồng theo quyết định hợp lệ | Số dư ghi sổ không tự giảm; số dư có thể sử dụng giảm đúng 3 triệu đồng, không tính trùng với giữ chỗ. |
| AB-07 | Gỡ phong tỏa 3 triệu đồng | Số dư ghi sổ không phát sinh ghi Có giả; số dư có thể sử dụng tăng đúng phạm vi được giải tỏa. |
| AB-08 | Tài khoản có hạn mức thấu chi 5 triệu đồng, còn sử dụng được | Số dư có thể sử dụng cộng phần hạn mức còn hiệu lực; số dư ghi sổ tiền gửi không tăng chỉ vì hạn mức được cấp. |
| AB-09 | Khách hàng sử dụng 3 triệu đồng thấu chi | Dư nợ thấu chi tăng theo bút toán; hạn mức còn lại giảm; không ghi tăng số dư tiền gửi ghi sổ sai bản chất. |
| AB-10 | Khoản chuyển đến 4 triệu đồng chưa được xác nhận cuối | Không ghi Có và không cộng vào số dư có thể sử dụng trước khi đủ điều kiện theo chính sách. |
| AB-11 | Khoản tiền đến được xác nhận và ghi Có | Số dư ghi sổ tăng đúng số tiền; số dư có thể sử dụng cập nhật sau khi xét hạn chế và giữ chỗ. |
| AB-12 | Phí 50.000 đồng được thu hợp lệ | Số dư ghi sổ và số dư có thể sử dụng giảm đúng một lần; phí có chứng từ và hiển thị riêng. |
| AB-13 | Lãi tiền gửi được ghi Có | Số dư ghi sổ tăng theo số lãi đã hạch toán; số dư có thể sử dụng thay đổi theo điều kiện sản phẩm. |
| AB-14 | Một tài khoản có hai lệnh độc lập, mỗi lệnh 7 triệu đồng, số dư khả dụng 10 triệu đồng | Không xác nhận cả hai vượt khả năng chi trả; mỗi lệnh có kết quả theo quy tắc xử lý đồng thời và giữ chỗ. |
| AB-15 | Cùng một mã lệnh chuyển tiền được gửi lại sau timeout | Trả trạng thái lệnh gốc; không tạo giữ chỗ hoặc ghi Nợ lần hai. |
| AB-16 | Hai mã lệnh khác nhau cùng chuyển tiền từ một tài khoản | Xử lý độc lập; nếu đủ điều kiện thì hai lần ghi Nợ riêng được phản ánh đầy đủ. |
| AB-17 | Cùng mã lệnh nhưng số tiền hoặc người thụ hưởng thay đổi | Đưa vào ngoại lệ xung đột; không ghi đè lệnh đã tiếp nhận hoặc hạch toán. |
| AB-18 | Tài khoản bị chặn ghi Nợ nhưng vẫn được phép nhận tiền | Số dư ghi sổ và giao dịch ghi Có được xử lý đúng phạm vi; lệnh ghi Nợ bị từ chối hoặc chờ theo chính sách. |
| AB-19 | Lệnh đã ghi Nợ nhưng chưa có kết quả thanh toán cuối | Giữ trạng thái chưa rõ, tra soát theo mã gốc; không ghi Có thủ công hoặc gửi lệnh mới. |
| AB-20 | Đối soát cuối ngày phát hiện số dư sản phẩm khác sổ cái | Lập ngoại lệ có tài khoản, mã bút toán, số tiền, nguyên nhân, người phụ trách; điều chỉnh chỉ sau khi có căn cứ và phê duyệt. |

Quản lý số dư đạt yêu cầu khi số dư ghi sổ luôn truy vết được đến bút toán, số dư có thể sử dụng phản ánh chính xác các khoản giữ chỗ, phong tỏa và hạn mức, giao dịch cạnh tranh không làm chi vượt tiền được phép, và mọi sai lệch hoặc giao dịch chưa rõ kết quả đều được đối soát đến khi có kết luận.
