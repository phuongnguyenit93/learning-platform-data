# Thứ tự sử dụng tiền tự có và hạn mức thấu chi

Tài khoản thanh toán được cấp hạn mức thấu chi cho phép khách hàng thực hiện giao dịch vượt quá số tiền tự có trong tài khoản trong phạm vi hạn mức và điều kiện đã thỏa thuận. Khi phát sinh giao dịch ghi Nợ, ngân hàng phải xác định phần nào được tài trợ từ tiền tự có, phần nào sử dụng hạn mức thấu chi, phần nào đang bị giữ và phần nào đã trở thành dư nợ thấu chi. Thứ tự sử dụng nguồn tiền ảnh hưởng trực tiếp đến số dư khả dụng, dư nợ, lãi, phí và hạn mức còn lại.

Trong mô hình phổ biến dùng tiền tự có trước, nếu tài khoản có 20 triệu VND và hạn mức thấu chi 30 triệu VND, giao dịch 25 triệu VND sử dụng hết 20 triệu tiền tự có rồi rút thêm 5 triệu từ hạn mức. Tài khoản có thể hiển thị số dư âm 5 triệu VND hoặc hệ thống ghi nhận dư nợ thấu chi riêng 5 triệu VND. Khi có khoản tiền vào 8 triệu VND, số tiền vào thường được dùng để hoàn trả 5 triệu dư nợ thấu chi trước; phần còn lại 3 triệu VND mới trở thành tiền tự có, nếu hợp đồng và quy định cho phép cơ chế bù trừ đó.

Thứ tự trên không được suy đoán chỉ từ việc tài khoản có hạn mức. Ngân hàng phải căn cứ hợp đồng, cấu hình sản phẩm và quy tắc tài khoản: có sản phẩm dùng tiền tự có trước, có sản phẩm bảo vệ một phần số dư hoặc phân bổ nguồn theo mục đích, và có mô hình theo dõi khoản vay thấu chi riêng. Bài này làm rõ cách xác định thứ tự, cách tính số dư và hạn mức, tác động của giao dịch, ngoại lệ, phê duyệt và đối soát. Cần phân biệt một yêu cầu ghi Nợ bị gửi lại với hai giao dịch hợp lệ độc lập cùng trừ tiền trên một tài khoản; khi tải cao phải bảo đảm không sử dụng vượt khả năng tài chính và không tạo dư nợ hai lần.

## 1. Các khái niệm cần phân biệt

### 1.1. Tiền tự có

Tiền tự có là số tiền thuộc quyền sử dụng của khách hàng trong tài khoản thanh toán sau khi xét các khoản đã ghi sổ, khoản giữ, phong tỏa, số dư tối thiểu và hạn chế khác. Trong mô hình tài khoản có số dư dương, số dư tự có thường được phản ánh bằng số dư tiền gửi của khách hàng.

Không phải mọi khoản tiền nhìn thấy trên tài khoản đều là tiền tự có có thể sử dụng. Tiền đang bị giữ để bảo đảm giao dịch, tiền phong tỏa theo yêu cầu có thẩm quyền, khoản ghi Có chưa đủ điều kiện sử dụng hoặc số dư phải duy trì tối thiểu có thể không được dùng cho lệnh ghi Nợ.

### 1.2. Hạn mức thấu chi được cấp

Hạn mức thấu chi là mức tín dụng tối đa ngân hàng cho phép khách hàng sử dụng vượt quá tiền tự có trong phạm vi hợp đồng. Hạn mức phải gắn với khách hàng, tài khoản, loại tiền, thời hạn, mục đích và điều kiện sử dụng.

Hạn mức được cấp không phải tiền đã giải ngân và không phải số dư tiền gửi. Ví dụ hạn mức 30 triệu VND không có nghĩa khách hàng đã vay 30 triệu; nếu chưa sử dụng, dư nợ thấu chi có thể bằng 0.

### 1.3. Dư nợ thấu chi đã sử dụng

Dư nợ thấu chi đã sử dụng là phần tín dụng thực tế khách hàng đã rút và chưa hoàn trả. Trong mô hình tài khoản âm, dư nợ có thể tương ứng với trị tuyệt đối của số dư âm. Trong mô hình tài khoản và khoản vay riêng, dư nợ được theo dõi ở sổ khoản vay thấu chi, còn tài khoản thanh toán có thể vẫn hiển thị số dư dương hoặc bằng 0.

Cần xác định mô hình hạch toán trước khi tính. Không cộng cả số dư âm trên tài khoản và dư nợ ở sổ vay riêng nếu hai giá trị đang phản ánh cùng một khoản đã sử dụng.

### 1.4. Hạn mức thấu chi còn khả dụng

Hạn mức còn khả dụng là phần tín dụng khách hàng có thể tiếp tục sử dụng sau khi trừ dư nợ đã rút, khoản đã được giữ/dành trước và các phần bị khóa theo điều kiện.

Cách tính khái quát:

\[
\text{Hạn mức còn khả dụng}
=
\text{Hạn mức có hiệu lực}
-
\text{Dư nợ thấu chi đã sử dụng}
-
\text{Khoản thấu chi đã giữ/chờ ghi nhận}
-
\text{Phần hạn mức bị khóa}
\]

Công thức cụ thể tùy sản phẩm. Một số khoản chờ có thể đã nằm trong số dư tài khoản âm hoặc dư nợ, vì vậy phải tránh trừ hai lần.

### 1.5. Số dư sổ cái và số dư khả dụng

- **Số dư sổ cái:** số dư đã được ghi nhận vào sổ tài khoản theo quy tắc hạch toán.
- **Số dư khả dụng:** số tiền khách hàng được phép sử dụng tại thời điểm kiểm tra, sau khi tính hold, phong tỏa, hạn mức, giao dịch đang chờ và các giới hạn.
- **Số dư tự có khả dụng:** phần tiền thuộc khách hàng có thể dùng trước khi rút thấu chi.
- **Hạn mức thấu chi khả dụng:** phần tín dụng còn được phép rút.
- **Tổng khả năng chi:** tổng nguồn khách hàng có thể dùng nếu sản phẩm cho phép sử dụng tiền tự có trước rồi đến thấu chi.

Không hiển thị một con số “khả dụng” mà không xác định nó gồm tiền tự có, tín dụng thấu chi hay cả hai. Khách hàng và nhân viên cần phân biệt tiền của khách hàng với khoản vay sẽ phát sinh lãi.

## 2. Mô hình quản lý thấu chi và cách biểu diễn số dư

### 2.1. Mô hình tài khoản âm

Trong mô hình này, tài khoản thanh toán có thể chuyển từ số dư dương sang số dư âm. Ví dụ:

- Tiền tự có ban đầu: 20 triệu VND.
- Hạn mức thấu chi: 30 triệu VND.
- Giao dịch ghi Nợ: 25 triệu VND.
- Số dư sau ghi sổ: âm 5 triệu VND.
- Dư nợ thấu chi đã sử dụng: 5 triệu VND.
- Hạn mức còn lại: 25 triệu VND.

Số dư âm phản ánh khoản ngân hàng đã tài trợ cho khách hàng. Hệ thống có thể lưu dư nợ ở một cấu phần sổ cái riêng dù giao diện thể hiện tài khoản thanh toán âm.

### 2.2. Mô hình tài khoản thanh toán và khoản vay riêng

Một số ngân hàng giữ tài khoản thanh toán và khoản vay thấu chi ở hai sổ chi tiết:

- Tài khoản thanh toán ghi nhận tiền tự có và các giao dịch thanh toán.
- Sổ vay thấu chi ghi nhận số tiền đã rút, lãi, phí và hoàn trả.
- Liên kết giữa hai sổ xác định giao dịch nào đã sử dụng nguồn thấu chi.

Trong mô hình này, tài khoản thanh toán có thể không hiển thị số âm dù khách hàng đã sử dụng thấu chi. Giao diện phải thể hiện rõ dư nợ thấu chi và hạn mức còn lại.

### 2.3. Không trộn lẫn số dư và hạn mức

Ví dụ hạn mức được cấp 30 triệu VND, dư nợ đã sử dụng 5 triệu VND và khoản thấu chi đang được giữ cho giao dịch đã duyệt là 3 triệu VND. Nếu không có phần khóa khác, hạn mức còn khả dụng là 22 triệu VND.

Không tính hạn mức còn lại là 25 triệu nếu đã có 3 triệu được giữ cho lệnh chưa ghi sổ. Ngược lại, nếu 3 triệu đã được ghi vào dư nợ 5 triệu, không trừ tiếp 3 triệu lần nữa.

### 2.4. Cấu phần dữ liệu tối thiểu

Hồ sơ tài khoản có thấu chi nên thể hiện:

| Cấu phần | Ý nghĩa |
|---|---|
| Account ID | Tài khoản thanh toán được cấp quyền thấu chi |
| Facility/OD ID | Mã hạn mức hoặc khoản vay thấu chi |
| Currency | Đồng tiền của tài khoản và hạn mức |
| Approved limit | Hạn mức được phê duyệt |
| Effective period | Thời điểm bắt đầu/kết thúc hiệu lực |
| Own ledger balance | Số dư tiền tự có theo sổ cái |
| Own available balance | Tiền tự có còn sử dụng được |
| OD principal used | Dư nợ thấu chi đã rút |
| OD reserved amount | Phần hạn mức đã giữ cho giao dịch đang chờ |
| OD available | Hạn mức còn được sử dụng |
| Holds/blocks | Các khoản giữ/phong tỏa theo từng lý do |
| Interest/fees due | Lãi, phí đến hạn được theo dõi riêng |
| Status | Trạng thái tài khoản và trạng thái hạn mức |
| Repayment rule | Quy tắc phân bổ tiền vào để hoàn trả thấu chi |

## 3. Thứ tự sử dụng tiền tự có và hạn mức thấu chi

### 3.1. Quy tắc tiền tự có trước

Đây là cách phân bổ phổ biến: ngân hàng sử dụng phần tiền tự có khả dụng trước; khi phần đó không đủ cho toàn bộ giao dịch, phần thiếu mới được tài trợ từ hạn mức thấu chi còn khả dụng.

Ví dụ:

- Số dư tự có khả dụng: 20 triệu VND.
- Hạn mức thấu chi còn khả dụng: 30 triệu VND.
- Giao dịch cần thanh toán: 25 triệu VND.

Phân bổ:

| Nguồn | Số tiền sử dụng |
|---|---:|
| Tiền tự có | 20 triệu VND |
| Hạn mức thấu chi | 5 triệu VND |
| Tổng thanh toán | 25 triệu VND |

Sau khi ghi sổ, tiền tự có đã dùng hết; dư nợ thấu chi tăng 5 triệu VND; hạn mức còn lại là 25 triệu VND. Nếu không có khoản giữ khác, tài khoản theo mô hình âm có số dư âm 5 triệu VND.

### 3.2. Vì sao tiền tự có thường được dùng trước?

Quy tắc này giúp hạn chế phát sinh dư nợ và lãi thấu chi khi khách hàng vẫn còn tiền gửi có thể sử dụng. Nó cũng làm rõ phần nào là tiền của khách hàng và phần nào là tín dụng ngân hàng đã cấp.

Tuy nhiên, thứ tự phải được công bố trong điều khoản sản phẩm và cấu hình nhất quán. Không tự suy luận rằng mọi tài khoản có thấu chi đều dùng tiền tự có trước; tài khoản có tiền được bảo vệ, tài khoản ký quỹ, tài khoản chuyên dùng hoặc sản phẩm có cơ chế phân bổ khác có thể áp dụng thứ tự khác.

### 3.3. Dùng thấu chi trước hoặc bảo vệ một phần tiền tự có

Một số sản phẩm có thể có cơ chế đặc biệt, ví dụ:

- Một phần tiền gửi được giữ để bảo đảm hoặc phải duy trì tối thiểu.
- Tiền trong tài khoản chuyên dùng chỉ được dùng cho mục đích nhất định.
- Nguồn thấu chi được gắn với một giao dịch/nhóm giao dịch cụ thể.
- Hợp đồng cho phép khách hàng duy trì một mức tiền tự có nhất định trong khi sử dụng khoản vay.
- Tài khoản có nhiều nguồn tiền hoặc nhiều hạn mức với thứ tự ưu tiên riêng.

Khi có cơ chế như vậy, phải xác định khoản tiền nào được bảo vệ, nguồn nào được dùng trước, nguồn nào không được phép sử dụng và cách tính lãi. Không tự lấy toàn bộ số dư dương để bù trừ nếu điều khoản hoặc lệnh phong tỏa không cho phép.

### 3.4. Thứ tự hoàn trả khi có tiền vào

Trong mô hình tài khoản âm/netting, khoản tiền vào thường được dùng để giảm dư nợ thấu chi trước. Khi dư nợ đã được hoàn trả hết, phần tiền vào còn lại mới làm tăng số dư tự có.

Ví dụ tài khoản đang âm 5 triệu VND. Khách hàng nhận 8 triệu VND:

- 5 triệu VND được phân bổ để hoàn trả thấu chi.
- Dư nợ thấu chi về 0.
- 3 triệu VND còn lại trở thành số dư tiền tự có.

Nếu khoản tiền vào bị phong tỏa, có điều kiện sử dụng hoặc thuộc trường hợp pháp luật/hợp đồng không cho phép tự động bù trừ, phải xử lý theo phạm vi áp dụng. Không dùng cơ chế hoàn trả tự động để bỏ qua quyền của bên thứ ba hoặc lệnh có thẩm quyền.

### 3.5. Thứ tự phân bổ nhiều nguồn tiền

Nếu tài khoản có nhiều cấu phần, ví dụ tiền tự có, hạn mức thấu chi và hạn mức tín dụng riêng, quy tắc cần nêu rõ thứ tự:

1. Nguồn nào được dùng cho giao dịch.
2. Nguồn nào phải được bảo vệ hoặc không được sử dụng.
3. Khi tiền tự có không đủ, hạn mức nào được rút tiếp.
4. Nếu có nhiều hạn mức, hạn mức nào được ưu tiên.
5. Khi có tiền vào, khoản nào được hoàn trả trước.
6. Cách phân bổ phí, lãi, gốc và các khoản phải thu theo hợp đồng.
7. Cách xử lý khi một nguồn bị khóa hoặc hết hiệu lực giữa lúc giao dịch đang chờ.

Không dùng một thứ tự mặc định cho tất cả sản phẩm nếu các hợp đồng có điều khoản khác nhau.

## 4. Cách tính số dư và hạn mức trước giao dịch

### 4.1. Tính tiền tự có khả dụng

Cách tính khái quát:

\[
\text{Tiền tự có khả dụng}
=
\text{Số dư tiền gửi theo sổ cái}
-
\text{Hold trên tiền tự có}
-
\text{Phong tỏa}
-
\text{Số dư tối thiểu phải duy trì}
-
\text{Khoản ghi Nợ đang chờ được tính trước}
\]

Các khoản trừ phải được định nghĩa theo sản phẩm. Nếu giao dịch đang chờ đã được phản ánh trong số dư sổ cái, không trừ thêm lần nữa. Nếu phong tỏa không được phép dùng để thanh toán, phải tách khỏi nguồn tiền có thể sử dụng.

### 4.2. Tính hạn mức thấu chi khả dụng

\[
\text{OD khả dụng}
=
\text{Hạn mức có hiệu lực}
-
\text{Dư nợ gốc thấu chi}
-
\text{OD đã giữ cho giao dịch chờ}
-
\text{Phần hạn mức bị khóa}
\]

Lãi và phí có thể được thu từ tài khoản hoặc ghi nhận thành khoản phải thu riêng. Chỉ tính vào phần sử dụng hạn mức nếu hợp đồng quy định lãi/phí được vốn hóa hoặc được tài trợ từ thấu chi.

### 4.3. Tính tổng khả năng chi

Nếu sản phẩm cho phép dùng tiền tự có trước rồi đến thấu chi:

\[
\text{Tổng khả năng chi}
=
\text{Tiền tự có khả dụng}
+
\text{OD khả dụng}
\]

Ví dụ:

- Số dư sổ cái: 15 triệu VND.
- Hold trên tiền tự có: 2 triệu VND.
- Số dư tối thiểu: 1 triệu VND.
- Hạn mức thấu chi: 20 triệu VND.
- Dư nợ thấu chi: 4 triệu VND.
- OD đang giữ cho lệnh khác: 3 triệu VND.

Tiền tự có khả dụng = 15 - 2 - 1 = 12 triệu VND.

OD khả dụng = 20 - 4 - 3 = 13 triệu VND.

Tổng khả năng chi = 12 + 13 = 25 triệu VND.

Giao dịch 26 triệu VND không đủ điều kiện nếu không có nguồn hoặc phê duyệt bổ sung. Không dùng số dư sổ cái 15 triệu cộng toàn bộ hạn mức 20 triệu để kết luận có thể chi 35 triệu, vì phép tính đó bỏ qua hold, số dư tối thiểu, dư nợ đã sử dụng và phần OD đang được giữ.

### 4.4. Kiểm tra hiệu lực hạn mức

Trước khi cho phép sử dụng, cần kiểm tra:

- Hạn mức đã được phê duyệt và có hiệu lực.
- Tài khoản được liên kết đúng với hạn mức.
- Đồng tiền phù hợp.
- Hạn mức chưa hết hạn hoặc bị hủy.
- Khách hàng không vi phạm điều kiện dừng sử dụng.
- Tài sản bảo đảm/điều kiện duy trì còn hợp lệ nếu sản phẩm yêu cầu.
- Không có lệnh khóa hoặc hạn chế có thẩm quyền.
- Giao dịch thuộc loại được phép sử dụng thấu chi.
- Hạn mức còn khả dụng sau các giao dịch đã ghi nhận và đang chờ.

Một hạn mức được phê duyệt nhưng chưa đến ngày hiệu lực không thể dùng cho giao dịch hiện tại. Một hạn mức đã hết hiệu lực có thể vẫn còn dư nợ phải trả; hết hiệu lực không đồng nghĩa dư nợ tự biến mất.

## 5. Xử lý giao dịch ghi Nợ theo thứ tự tiền tự có trước

### 5.1. Giao dịch nhỏ hơn tiền tự có khả dụng

Tài khoản có 20 triệu VND tiền tự có khả dụng, hạn mức thấu chi 30 triệu VND chưa sử dụng. Khách hàng thanh toán 8 triệu VND.

Kết quả theo quy tắc tiền tự có trước:

- Tiền tự có giảm 8 triệu VND.
- Dư nợ thấu chi không thay đổi.
- Hạn mức thấu chi còn khả dụng không thay đổi.
- Số dư tự có còn 12 triệu VND.

Không phát sinh lãi thấu chi cho giao dịch này nếu khách hàng không có dư nợ thấu chi từ giao dịch khác và không có điều khoản tính phí khác.

### 5.2. Giao dịch đúng bằng tiền tự có khả dụng

Tài khoản có 20 triệu VND khả dụng, khách hàng thanh toán 20 triệu VND. Toàn bộ giao dịch được lấy từ tiền tự có; số dư tự có về 0; dư nợ thấu chi vẫn bằng 0.

Không được rút một phần hạn mức thấu chi nếu tiền tự có đủ và hợp đồng quy định dùng tiền tự có trước. Nếu sản phẩm có số dư tối thiểu phải duy trì, phần tiền đó không được xem là tiền tự có khả dụng.

### 5.3. Giao dịch lớn hơn tiền tự có khả dụng

Tài khoản có 20 triệu VND tiền tự có khả dụng và OD khả dụng 30 triệu VND. Khách hàng thanh toán 25 triệu VND.

Phân bổ:

- 20 triệu VND từ tiền tự có.
- 5 triệu VND từ thấu chi.
- Dư nợ thấu chi tăng 5 triệu VND.
- OD khả dụng giảm còn 25 triệu VND.

Nếu tài khoản dùng mô hình số dư âm, số dư sau giao dịch là âm 5 triệu VND. Nếu dùng sổ vay riêng, tài khoản tiền gửi về 0 và dư nợ OD là 5 triệu VND.

### 5.4. Giao dịch vượt tổng khả năng chi

Tài khoản có tiền tự có khả dụng 20 triệu VND và OD khả dụng 30 triệu VND. Khách hàng yêu cầu thanh toán 55 triệu VND.

Tổng khả năng chi chỉ 50 triệu VND. Nếu không có hạn mức khác hoặc cơ chế cho phép, ngân hàng từ chối toàn bộ giao dịch. Không tự động thanh toán 50 triệu rồi để thiếu 5 triệu, trừ khi lệnh cho phép thanh toán một phần và khách hàng đã chấp nhận.

### 5.5. Giao dịch có phí

Nếu khách hàng thanh toán 25 triệu VND và phí 50.000 VND được thu từ cùng tài khoản, ngân hàng phải xác định phí có được tài trợ bằng OD không và tổng yêu cầu kiểm tra là 25.050.000 VND hay phí được thu riêng theo cơ chế khác.

Nếu tiền tự có khả dụng 20 triệu VND, OD khả dụng 30 triệu VND, tổng nguồn 50 triệu VND, giao dịch cùng phí có thể được chấp nhận nếu các điều kiện khác đủ. Phân bổ theo quy tắc: tiền tự có được dùng trước, sau đó OD. Không bỏ qua phí khi kiểm tra khả năng chi rồi mới ghi Nợ vượt hạn mức.

## 6. Hold và giao dịch đang chờ

### 6.1. Hold trên tiền tự có

Hold có thể phát sinh từ giao dịch thẻ, lệnh chuyển tiền, séc, khoản ký quỹ hoặc giao dịch khác. Hold làm giảm tiền tự có khả dụng dù số dư sổ cái chưa thay đổi. Khi kiểm tra giao dịch mới, ngân hàng phải trừ hold trước khi xác định phần tiền tự có có thể dùng.

Ví dụ số dư sổ cái 20 triệu VND, hold 6 triệu VND, số dư tối thiểu 1 triệu VND. Tiền tự có khả dụng chỉ còn 13 triệu VND. Nếu khách hàng có OD khả dụng 30 triệu VND, tổng khả năng chi theo thứ tự tiền tự có trước là 43 triệu VND.

### 6.2. Hold sử dụng hạn mức thấu chi

Nếu giao dịch đã được chấp thuận nhưng chưa ghi sổ, phần vượt tiền tự có có thể phải giữ trước trên hạn mức thấu chi. Phần giữ này làm giảm OD khả dụng nhưng chưa chắc đã là dư nợ gốc đã ghi nhận.

Ví dụ tiền tự có khả dụng 10 triệu VND, OD khả dụng 20 triệu VND. Giao dịch 25 triệu VND được ủy quyền. Ngân hàng có thể giữ 10 triệu trên tiền tự có và dự trữ 15 triệu hạn mức thấu chi. Sau khi giữ:

- Tiền tự có khả dụng còn 0.
- OD đã dự trữ 15 triệu.
- OD khả dụng còn 5 triệu.
- Dư nợ thấu chi đã ghi sổ có thể vẫn bằng 0 cho đến khi giao dịch được ghi Nợ, tùy mô hình.

Không hiển thị 15 triệu đã dự trữ là dư nợ đã phát sinh nếu chưa có bút toán rút vốn.

### 6.3. Hold chuyển thành ghi Nợ

Khi giao dịch được ghi sổ, khoản hold tương ứng phải được chuyển hóa hoặc giải phóng. Ví dụ đã giữ 10 triệu tiền tự có và 15 triệu hạn mức cho giao dịch 25 triệu. Khi ghi Nợ:

- Hold tiền tự có được chuyển thành ghi Nợ 10 triệu.
- Phần OD dự trữ chuyển thành dư nợ đã sử dụng 15 triệu.
- Không tiếp tục trừ thêm 25 triệu khỏi khả dụng.
- Phần giữ dư (nếu số tiền clearing thấp hơn) được giải phóng theo quy tắc.

### 6.4. Hold hết hạn hoặc bị hủy

Nếu giao dịch không được hoàn tất và có căn cứ giải phóng hold, ngân hàng trả lại phần tiền tự có và hạn mức đã dự trữ. Việc hết thời gian chờ ở giao diện không đủ để tự động giải phóng nếu trạng thái thanh toán còn unknown.

Phải tra cứu giao dịch gốc, reversal, clearing và trạng thái đối tác trước khi giải phóng hold. Nếu hold được giải phóng nhưng clearing hợp lệ đến sau, cần xử lý ngoại lệ theo quy tắc thanh toán và thấu chi, không ghi Nợ vượt giới hạn mà không kiểm tra.

### 6.5. Giao dịch nhiều phần

Một giao dịch có thể được ghi sổ từng phần hoặc clearing với số tiền khác authorization. Hệ thống phải phân bổ tiền tự có và OD theo quy tắc đã thỏa thuận, giải phóng phần hold không còn cần thiết và không làm dư nợ vượt hạn mức. Nếu merchant gửi nhiều lần capture hợp lệ, cần xác định mỗi capture thuộc giao dịch gốc nào và tổng số tiền đã được chấp thuận.

## 7. Thứ tự sử dụng khi có tiền vào tài khoản

### 7.1. Tiền vào khi tài khoản đang âm

Theo mô hình tài khoản âm/netting, tiền vào trước hết làm giảm dư nợ thấu chi. Ví dụ:

- Số dư tài khoản trước tiền vào: âm 12 triệu VND.
- Tiền vào: 7 triệu VND.
- Số dư sau tiền vào: âm 5 triệu VND.
- Dư nợ thấu chi giảm từ 12 triệu xuống 5 triệu.
- Hạn mức còn khả dụng tăng thêm 7 triệu nếu hạn mức vẫn hiệu lực và không có phần khóa khác.

Tiền vào chưa tạo số dư tiền tự có dương vì dư nợ chưa được hoàn trả hết.

### 7.2. Tiền vào lớn hơn dư nợ thấu chi

Tài khoản đang âm 5 triệu VND và nhận 8 triệu VND. Sau bù trừ:

- Dư nợ thấu chi được hoàn trả 5 triệu.
- Phần còn lại 3 triệu VND trở thành tiền tự có.
- Hạn mức thấu chi chưa sử dụng trở về toàn bộ mức có hiệu lực, trừ các phần giữ/khóa khác.

### 7.3. Tiền vào không đủ điều kiện bù trừ

Một số khoản ghi Có có thể bị giữ hoặc có hạn chế sử dụng. Ví dụ khoản tiền chuyển đến đang chờ xác minh, tiền thuộc tài khoản chuyên dùng, tiền bị phong tỏa hoặc có yêu cầu không được đối trừ. Ngân hàng phải xác định quyền sử dụng và quyền bù trừ theo hợp đồng/quy định trước khi áp dụng vào dư nợ.

Không tự động dùng mọi khoản ghi Có để giảm dư nợ thấu chi nếu khoản tiền chưa thuộc quyền sử dụng hoặc bị hạn chế. Trạng thái “đã nhận thông điệp” không nhất thiết có nghĩa “tiền đã được ghi Có khả dụng”.

### 7.4. Phân bổ tiền vào cho gốc, lãi và phí

Nếu khách hàng đang có dư nợ thấu chi, lãi đến hạn hoặc phí, hợp đồng cần quy định thứ tự phân bổ tiền thu. Có thể có thứ tự gốc/lãi/phí khác nhau theo sản phẩm và quy định. Không mặc định mọi khoản tiền vào đều giảm gốc trước nếu điều khoản quy định thu lãi/phí trước hoặc có thứ tự bắt buộc.

Hệ thống cần lưu từng cấu phần đã thu: gốc thấu chi, lãi, phí và phần còn lại vào tiền tự có. Không ghi toàn bộ khoản tiền vào là hoàn gốc nếu một phần đã được dùng thu lãi/phí theo quy tắc.

### 7.5. Tiền vào sau khi hạn mức hết hiệu lực

Nếu hạn mức đã hết hiệu lực nhưng khách hàng còn dư nợ, tiền vào vẫn phải được xử lý theo nghĩa vụ trả nợ và điều khoản. Việc hết hạn mức ngăn sử dụng mới; không ngăn nghĩa vụ hoàn trả dư nợ đã phát sinh. Sau khi thu nợ, không tự khôi phục quyền rút mới nếu hạn mức không còn hiệu lực.

## 8. Cách tính lãi và phí theo phần thấu chi đã sử dụng

### 8.1. Lãi tính trên dư nợ sử dụng

Thông thường lãi thấu chi được tính trên số dư thấu chi đã sử dụng theo số ngày và lãi suất/chu kỳ quy định. Không tính lãi trên toàn bộ hạn mức được cấp nếu khách hàng chưa sử dụng, trừ phí cam kết hoặc khoản phí riêng được hợp đồng cho phép.

Ví dụ hạn mức 30 triệu VND, khách hàng chỉ sử dụng 5 triệu trong 10 ngày. Lãi thấu chi được tính trên dư nợ và số ngày thực tế theo phương pháp tính lãi của hợp đồng, không mặc định tính trên 30 triệu.

### 8.2. Dư nợ thay đổi trong ngày

Nếu khách hàng rút thêm, trả bớt hoặc phát sinh nhiều giao dịch trong ngày, dư nợ tính lãi phải phản ánh số dư có hiệu lực theo quy tắc ngày giá trị/cut-off. Cần xác định:

- Thời điểm ghi nhận khoản rút.
- Thời điểm khoản tiền vào được tính trả nợ.
- Ngày giá trị của giao dịch.
- Cách xử lý ngày nghỉ và giao dịch cuối ngày.
- Cách tính lãi khi dư nợ thay đổi nhiều lần.
- Quy tắc làm tròn lãi và thu lãi.

Không dùng số dư cuối ngày duy nhất nếu hợp đồng tính lãi theo dư nợ thực tế trong từng khoảng thời gian hoặc theo phương pháp khác.

### 8.3. Lãi, phí và gốc là các cấu phần riêng

Dư nợ gốc thấu chi, lãi phải trả, phí và khoản phạt (nếu có) cần được theo dõi riêng. Thu lãi không tự giảm gốc. Thu phí không tự giải phóng hạn mức gốc nếu không có quy tắc. Nếu lãi/phí được phép tài trợ bằng OD, phần đó phải làm tăng dư nợ theo cách đã thỏa thuận và vẫn chịu giới hạn.

### 8.4. Hạn mức đủ nhưng không đủ tiền thu lãi/phí

Nếu hợp đồng cho phép thu lãi/phí từ tài khoản có thấu chi, kiểm tra hạn mức còn lại và loại phí có được tài trợ không. Nếu không cho phép, không tự động rút thêm OD để thu. Ghi nhận khoản phải thu hoặc xử lý theo quy trình đến hạn.

## 9. Thay đổi hạn mức và trạng thái sử dụng

### 9.1. Tăng hạn mức

Tăng hạn mức cần quyết định/phê duyệt có hiệu lực, cập nhật thời điểm áp dụng và điều kiện. Chỉ sau thời điểm hiệu lực mới được dùng phần tăng thêm. Không ghi nhận tăng hạn mức chỉ từ đề nghị khách hàng hoặc email chưa được phê duyệt.

### 9.2. Giảm hạn mức khi chưa sử dụng hết

Nếu hạn mức 30 triệu, dư nợ 5 triệu, không có phần giữ, ngân hàng có thể giảm hạn mức xuống 20 triệu theo quyền và điều khoản; phần khả dụng sau giảm là 15 triệu. Cần kiểm tra thông báo, ngày hiệu lực và điều kiện giảm.

### 9.3. Giảm hạn mức thấp hơn dư nợ hiện tại

Nếu khách hàng đang sử dụng 25 triệu nhưng hạn mức bị giảm còn 20 triệu, ngân hàng không thể giả định dư nợ 25 triệu tự giảm xuống 20 triệu. Cần xác định khoản vượt hạn mức, nghĩa vụ hoàn trả, thời hạn xử lý, khả năng dừng sử dụng mới và quy trình thông báo theo hợp đồng/quy định.

### 9.4. Hết hiệu lực hoặc chấm dứt hạn mức

Khi hạn mức hết hiệu lực, khách hàng không được rút thêm, trừ gia hạn/phê duyệt mới. Dư nợ đã sử dụng vẫn phải được thu hồi theo lịch/điều khoản. Tiền vào có thể được dùng để trả nợ; phần dư sau trả nợ được xử lý theo quyền sử dụng của khách hàng.

### 9.5. Khóa sử dụng nhưng còn dư nợ

Tài khoản hoặc hạn mức có thể bị khóa giao dịch mới do vi phạm điều kiện, yêu cầu khách hàng hoặc quyết định có thẩm quyền. Khóa sử dụng không đồng nghĩa xóa dư nợ. Hệ thống cần tách trạng thái tài khoản thanh toán, trạng thái facility và trạng thái khoản vay.

### 9.6. Gia hạn hạn mức

Gia hạn phải có quyết định và thời điểm hiệu lực mới. Không tự kéo dài hạn mức chỉ vì khách hàng còn dư nợ hoặc tài khoản vẫn đang âm. Khi gia hạn, đánh giá lại điều kiện, tài sản bảo đảm, nguồn trả nợ, hạn mức và quyền phê duyệt theo chính sách.

## 10. Quyền sử dụng, điều kiện và thứ tự ưu tiên

### 10.1. Giao dịch được phép sử dụng thấu chi

Hạn mức có thể giới hạn loại giao dịch: chuyển khoản, thanh toán hóa đơn, thanh toán thẻ, chi lương, thanh toán nhà cung cấp hoặc giao dịch khác. Có sản phẩm không cho rút tiền mặt hoặc chuyển tiền ra ngoài từ nguồn thấu chi. Vì vậy, số dư khả dụng tổng đủ không có nghĩa mọi giao dịch đều được phép sử dụng OD.

### 10.2. Hạn mức theo tài khoản và khách hàng

Một khách hàng có thể có nhiều tài khoản, mỗi tài khoản có hạn mức riêng hoặc dùng chung một facility. Cần xác định hạn mức gắn với tài khoản nào, có chia sẻ giữa các tài khoản không, và tổng dư nợ trên facility được tính ra sao.

Nếu hai tài khoản cùng dùng một hạn mức chung, giao dịch ở tài khoản thứ nhất phải làm giảm khả năng sử dụng còn lại của tài khoản thứ hai theo quy tắc. Không để mỗi tài khoản dùng toàn bộ hạn mức như thể có hai hạn mức độc lập.

### 10.3. Tiền tự có bị phong tỏa

Nếu tiền tự có bị phong tỏa, ngân hàng cần xác định có được tính vào nguồn dùng trước hay không. Thông thường phần phong tỏa không thể sử dụng cho giao dịch khác; nhưng có thể được giữ làm tài sản bảo đảm cho chính facility. Không dùng phần đó để thanh toán rồi vẫn coi tài sản bảo đảm còn nguyên.

### 10.4. Số dư tối thiểu

Một số tài khoản yêu cầu duy trì số dư tối thiểu. Phần này không được xem là tiền tự có khả dụng nếu điều khoản quy định phải duy trì. Khi tính thứ tự nguồn, phải trừ số dư tối thiểu trước khi phân bổ tiền tự có cho giao dịch.

### 10.5. Nhiều lệnh cùng thời điểm

Khi nhiều lệnh ghi Nợ cùng lúc, ngân hàng cần có quy tắc thứ tự xử lý nhất quán: thời điểm tiếp nhận, thứ tự ưu tiên hợp đồng, loại giao dịch hoặc quy tắc đã công bố. Dù thứ tự nào, tổng tiền tự có và OD được sử dụng không được vượt khả năng có hiệu lực.

Nếu hai lệnh độc lập đến đồng thời và tổng tiền vượt nguồn, không được để cả hai cùng đọc một số dư ban đầu rồi cùng được duyệt. Phải phân bổ nguồn một cách nhất quán và lưu dấu vết lệnh được chấp nhận/từ chối.

## 11. Ví dụ tính toán chi tiết

### 11.1. Giao dịch nhỏ, không dùng thấu chi

Tài khoản có số dư tự có khả dụng 12 triệu VND, hạn mức OD còn khả dụng 20 triệu VND. Khách hàng thanh toán 7 triệu VND.

| Chỉ tiêu | Trước | Sau |
|---|---:|---:|
| Tiền tự có khả dụng | 12 triệu | 5 triệu |
| OD đã sử dụng | 0 | 0 |
| OD còn khả dụng | 20 triệu | 20 triệu |
| Tổng khả năng chi | 32 triệu | 25 triệu |

Giao dịch chỉ dùng tiền tự có. Hạn mức thấu chi không thay đổi.

### 11.2. Giao dịch vượt tiền tự có

Tài khoản có tiền tự có khả dụng 12 triệu VND, OD còn khả dụng 20 triệu VND. Khách hàng thanh toán 18 triệu VND.

| Chỉ tiêu | Trước | Sau |
|---|---:|---:|
| Tiền tự có khả dụng | 12 triệu | 0 |
| OD đã sử dụng | 0 | 6 triệu |
| OD còn khả dụng | 20 triệu | 14 triệu |
| Tổng khả năng chi | 32 triệu | 14 triệu |

Phân bổ 12 triệu từ tiền tự có và 6 triệu từ thấu chi. Số dư theo mô hình âm là -6 triệu VND.

### 11.3. Giao dịch vượt tổng khả năng chi

Tài khoản có tiền tự có khả dụng 12 triệu VND, OD còn khả dụng 20 triệu VND. Khách hàng yêu cầu thanh toán 35 triệu VND. Tổng khả năng chi chỉ 32 triệu VND nên giao dịch bị từ chối toàn bộ nếu không có nguồn bổ sung hoặc cơ chế thanh toán một phần được chấp thuận.

Sau từ chối, tiền tự có, dư nợ OD và hạn mức còn lại giữ nguyên; không tạo hold mới cho khoản bị từ chối.

### 11.4. Tiền vào hoàn trả OD

Tài khoản đang có dư nợ OD 6 triệu VND và nhận 10 triệu VND. Theo mô hình bù trừ:

| Chỉ tiêu | Trước tiền vào | Sau tiền vào |
|---|---:|---:|
| Dư nợ OD | 6 triệu | 0 |
| OD còn khả dụng | 14 triệu | 20 triệu |
| Tiền tự có | 0 | 4 triệu |

Nếu không có hold/phong tỏa khác, 6 triệu hoàn trả dư nợ và 4 triệu trở thành tiền tự có.

### 11.5. Có hold trước khi sử dụng OD

Tài khoản có tiền tự có sổ cái 20 triệu VND, hold 5 triệu và số dư tối thiểu 1 triệu. Tiền tự có khả dụng là 14 triệu. OD còn khả dụng là 10 triệu. Khách hàng yêu cầu thanh toán 20 triệu.

Phân bổ theo thứ tự tiền tự có trước:

- 14 triệu từ tiền tự có khả dụng.
- 6 triệu từ OD.
- OD còn khả dụng 4 triệu sau khi ghi nhận/giữ đủ.
- Hold 5 triệu cũ vẫn được giữ cho giao dịch gốc; không lấy hold cũ để tài trợ lệnh mới.

Nếu khoản 20 triệu chỉ được authorization và chưa clearing, 6 triệu OD có thể ở trạng thái reserved, chưa phải dư nợ đã ghi sổ.

### 11.6. Hai giao dịch độc lập đồng thời

Tài khoản có tiền tự có khả dụng 20 triệu VND và OD còn khả dụng 20 triệu VND, tổng khả năng chi 40 triệu. Hai lệnh độc lập cùng thời điểm, mỗi lệnh 25 triệu VND.

Nếu cả hai đều được chấp nhận, tổng nhu cầu là 50 triệu, vượt 40 triệu. Hệ thống chỉ được chấp nhận các lệnh trong giới hạn tổng theo quy tắc thứ tự. Ví dụ lệnh A được xử lý trước: dùng 20 triệu tự có và 5 triệu OD; lệnh B sau đó chỉ còn 15 triệu OD khả dụng và không đủ cho 25 triệu nên bị từ chối toàn bộ. Không để cả hai cùng được chấp nhận dựa trên 20 triệu tiền tự có và 20 triệu OD ban đầu.

### 11.7. Retry cùng lệnh

Tài khoản có 20 triệu tiền tự có và OD còn khả dụng 20 triệu. Khách hàng lập lệnh thanh toán 25 triệu với mã giao dịch TX-001. Ngân hàng đã chấp nhận và giữ 20 triệu tiền tự có cùng 5 triệu OD, nhưng phản hồi về ứng dụng bị timeout. Ứng dụng gửi lại TX-001.

Retry phải trả lại trạng thái của TX-001. Không tạo thêm hold 20 triệu tiền tự có, không dự trữ thêm 5 triệu OD, không tăng dư nợ hai lần và không gửi thanh toán lần hai.

Nếu khách hàng thực sự muốn thanh toán thêm 25 triệu cho một hóa đơn khác, phải tạo lệnh mới có mã riêng. Lệnh mới được kiểm tra trên số dư và OD còn lại sau TX-001.

## 12. Hạch toán và biến động tài chính

### 12.1. Nguyên tắc hạch toán

Bút toán thực tế phụ thuộc mô hình tài khoản âm hay sổ vay riêng, sơ đồ tài khoản và cách ngân hàng quản lý khoản phải trả/cho vay. Cần theo dõi riêng:

- Tiền gửi phải trả khách hàng.
- Khoản phải thu cho vay thấu chi.
- Tài khoản thanh toán/clearing.
- Lãi phải thu/lãi phải trả theo cấu trúc kế toán.
- Phí và khoản phải thu khác.
- Hold/reservation trên sổ phụ hoặc hệ thống authorization.

Bảng dưới đây là bút toán khái niệm để hiểu tác động; không thay thế sơ đồ tài khoản kế toán được phê duyệt.

### 12.2. Giao dịch dùng tiền tự có

Khách hàng có tiền gửi 20 triệu VND và thanh toán 8 triệu VND. Ngân hàng giảm nghĩa vụ tiền gửi khách hàng 8 triệu và ghi nhận khoản thanh toán tương ứng.

| Tài khoản khái niệm | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng | 8 triệu | |
| Thanh toán/clearing phải trả | | 8 triệu |

Dư nợ thấu chi không thay đổi.

### 12.3. Giao dịch sử dụng một phần OD

Khách hàng có 20 triệu tiền tự có, thanh toán 25 triệu. Phần 20 triệu lấy từ tiền gửi, phần 5 triệu là khoản vay thấu chi.

| Tài khoản khái niệm | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng | 20 triệu | |
| Cho vay thấu chi khách hàng | 5 triệu | |
| Thanh toán/clearing phải trả | | 25 triệu |

Nợ phải thu cho vay thấu chi tăng 5 triệu. Không ghi nhận toàn bộ 25 triệu là tiền gửi đã giảm nếu 5 triệu là nguồn tín dụng mới.

### 12.4. Tiền vào trả dư nợ thấu chi

Khách hàng đang nợ thấu chi 5 triệu và nhận tiền 8 triệu. Bút toán khái niệm:

| Tài khoản khái niệm | Nợ | Có |
|---|---:|---:|
| Tiền/clearing nhận về | 8 triệu | |
| Cho vay thấu chi khách hàng | | 5 triệu |
| Tiền gửi phải trả khách hàng | | 3 triệu |

Khoản vay thấu chi giảm 5 triệu, tiền gửi khách hàng tăng 3 triệu. Nếu tiền vào có hạn chế hoặc chưa được phép bù trừ, phải treo/giữ theo quy tắc và không ghi giảm dư nợ trước khi đủ căn cứ.

### 12.5. Thu lãi và phí

Thu lãi và phí phải ghi nhận riêng. Ví dụ lãi thấu chi đến hạn 100.000 VND được thu từ tài khoản, bút toán sẽ giảm tiền gửi hoặc tăng khoản sử dụng thấu chi nếu hợp đồng cho phép, đồng thời tất toán lãi phải thu theo sơ đồ tài khoản.

Không giảm dư nợ gốc 5 triệu khi chỉ thu 100.000 VND tiền lãi. Nếu lãi được vốn hóa theo hợp đồng, cần thể hiện rõ phần tăng nghĩa vụ và không nhầm thành gốc đã giải ngân mới.

### 12.6. Hold chưa phải bút toán ghi sổ

Hold thường là trạng thái giữ khả dụng ở sổ phụ/authorization. Khi mới hold, số dư sổ cái và dư nợ gốc có thể chưa thay đổi. Khi giao dịch được ghi sổ, hold chuyển thành bút toán và phần OD reserved chuyển thành dư nợ theo số tiền thực tế.

Không cộng hold vào dư nợ đã ghi sổ rồi lại ghi Nợ lần nữa khi clearing. Cũng không giải phóng hold trước khi xác định giao dịch gốc đã bị hủy/reversal hoặc không còn hiệu lực.

## 13. Quyền phê duyệt và điều kiện sử dụng thấu chi

### 13.1. Phê duyệt hạn mức

Hồ sơ hạn mức cần xác định khách hàng, tài khoản, số tiền, đồng tiền, thời hạn, lãi suất, phí, mục đích, tài sản bảo đảm nếu có và điều kiện duy trì. Cấp phê duyệt phụ thuộc tổng mức tín dụng, rủi ro, sản phẩm và phân quyền.

Phê duyệt hạn mức không có nghĩa mọi giao dịch đều được phép sử dụng. Giao dịch cụ thể còn phải đáp ứng số dư, hạn mức còn lại, trạng thái tài khoản, loại giao dịch và điều kiện hợp đồng.

### 13.2. Quyền sử dụng theo người dùng và kênh

Tài khoản doanh nghiệp có thể có người lập lệnh, người duyệt và người ký. Cần xác định người dùng có quyền sử dụng nguồn OD không, giới hạn theo giao dịch/ngày và yêu cầu nhiều cấp duyệt. Một người có quyền chuyển tiền từ tiền tự có không mặc nhiên có quyền sử dụng hạn mức tín dụng nếu hợp đồng hoặc cấu hình yêu cầu phê duyệt riêng.

### 13.3. Giao dịch vượt ngưỡng

Một giao dịch có thể nằm trong OD khả dụng nhưng vượt hạn mức phê duyệt giao dịch hoặc cần cấp duyệt bổ sung. Ví dụ hạn mức OD còn 50 triệu nhưng quyền người lập chỉ cho tạo lệnh đến 10 triệu; lệnh 15 triệu phải qua cấp duyệt phù hợp nếu chính sách cho phép.

Không chia nhỏ một khoản thanh toán thành nhiều lệnh để né ngưỡng phê duyệt. Nếu các lệnh cùng nghĩa vụ hoặc cùng hóa đơn, kiểm tra tổng theo quy tắc.

### 13.4. Điều kiện dừng sử dụng

Hạn mức có thể bị dừng khi hết hạn, vi phạm điều kiện, tài sản bảo đảm không còn hợp lệ, khách hàng quá hạn nghĩa vụ khác hoặc có quyết định khóa. Cần lưu căn cứ, thời điểm hiệu lực, người quyết định và phạm vi dừng.

Dừng sử dụng mới không tự động thu hồi dư nợ đã phát sinh. Nghĩa vụ trả nợ tiếp tục theo hợp đồng và quyết định có thẩm quyền.

## 14. Ngoại lệ nghiệp vụ

| Tình huống | Rủi ro | Cách xử lý |
|---|---|---|
| Tiền tự có đủ nhưng hệ thống vẫn rút OD | Khách hàng phát sinh lãi không cần thiết | Kiểm tra thứ tự nguồn, hold và số dư khả dụng; điều chỉnh nếu phân bổ sai |
| Tiền tự có bị hold nhưng hệ thống dùng cả phần hold | Sử dụng tiền không khả dụng | Tách hold theo giao dịch; chỉ dùng phần tự có thực sự khả dụng |
| OD đã được giữ cho lệnh chờ nhưng lệnh khác vẫn dùng lại | Vượt hạn mức | Tính cả OD reserved khi kiểm tra lệnh mới |
| Hạn mức hết hiệu lực nhưng giao dịch mới vẫn được duyệt | Rút vốn không có hiệu lực | Từ chối giao dịch mới; giữ nghĩa vụ dư nợ cũ |
| Hạn mức giảm thấp hơn dư nợ đã sử dụng | Phần dư nợ vượt hạn mức | Dừng rút mới, xử lý thu hồi/điều chỉnh theo hợp đồng |
| Tiền vào bị phong tỏa nhưng được tự động bù trừ OD | Xâm phạm quyền sử dụng hoặc lệnh phong tỏa | Xác minh quyền bù trừ và phạm vi phong tỏa |
| Tiền vào được ghi nhận nhưng chưa khả dụng | Hoàn trả OD quá sớm | Chờ trạng thái tiền có hiệu lực hoặc áp dụng cơ chế đã phê duyệt |
| Lãi/phí bị tự động tài trợ ngoài điều khoản | Tăng dư nợ sai | Kiểm tra quyền thu và cách vốn hóa; điều chỉnh khoản phải thu |
| Hai tài khoản cùng dùng một facility | Cấp tín dụng vượt tổng hạn mức | Tổng hợp dư nợ và reservation trên facility chung |
| Một lệnh bị gửi lại | Hold/dư nợ/chi tiền hai lần | Tra cứu mã lệnh gốc; trả trạng thái hiện tại |
| Hai lệnh độc lập cùng số tiền | Gộp nhầm hoặc từ chối sai | Kiểm tra mã và ý định; xử lý từng lệnh trên tổng khả năng chi |
| Giao dịch clearing đến sau khi hold hết hạn | Ghi Nợ ngoài dự kiến | Tra cứu authorization, thời điểm và quy tắc mạng; xử lý ngoại lệ |
| Tiền vào và lệnh ghi Nợ cùng thời điểm | Sai thứ tự nguồn và khả dụng | Áp dụng thứ tự thời gian/giá trị và quy tắc khóa số dư nhất quán |
| Giao dịch cuối ngày qua cut-off | Sai ngày tính lãi | Áp dụng ngày giá trị/cut-off theo hợp đồng và lưu thời điểm |
| Khách hàng rút tiền mặt bằng OD nhưng sản phẩm cấm | Sử dụng sai mục đích | Từ chối loại giao dịch và lưu mã lý do |
| Tài khoản bị khóa ghi Nợ nhưng OD vẫn mở | Vượt hạn chế tài khoản | Xác định phạm vi khóa; không cho sử dụng nguồn bị hạn chế |
| Một khoản thu nợ bị gửi lại | Giảm dư nợ hai lần | Nhận diện cùng mã thu nợ và chỉ hạch toán một lần |
| Phí bị thu hai lần do retry | Thu sai phí | Liên kết phí với giao dịch gốc và hoàn/điều chỉnh khoản trùng |

### 14.1. Tiền tự có bị phong tỏa sau khi đã đặt hold

Nếu tài khoản có hold giao dịch trước và sau đó phát sinh lệnh phong tỏa mới, cần xác định thứ tự ưu tiên và phạm vi hiệu lực. Không tự giải phóng hold giao dịch để đáp ứng lệnh khác nếu chưa có căn cứ. Giao dịch đã được chấp thuận trước đó có thể cần xử lý theo quy tắc và thời điểm phát sinh.

### 14.2. Hạn mức bị khóa giữa lúc authorization và clearing

Nếu hạn mức bị khóa sau khi giao dịch đã được chấp thuận, ngân hàng phải phân biệt giao dịch đã được cam kết/ủy quyền với giao dịch mới. Clearing hợp lệ của giao dịch cũ cần được xử lý theo quy tắc; việc khóa hạn mức thường ngăn giao dịch mới, không tự xóa nghĩa vụ đã phát sinh.

### 14.3. Tiền vào đến trong khi lệnh thanh toán đang chờ

Nếu lệnh thanh toán đã giữ tiền tự có/OD và tiền vào cùng lúc, hệ thống phải xác định thứ tự hiệu lực. Không vừa dùng tiền vào để giảm OD vừa giữ nguyên reservation cũ theo cách làm hạn mức bị tính sai. Sau khi cập nhật, số dư tự có, OD used, OD reserved và OD available phải khớp.

### 14.4. Giao dịch bị từ chối

Nếu tổng tiền tự có khả dụng và OD khả dụng không đủ, giao dịch bị từ chối theo quy tắc. Không tạo dư nợ, không giữ thêm hạn mức hoặc thu phí giao dịch thành công. Nếu trạng thái không rõ vì timeout, không được coi là từ chối; cần tra cứu mã giao dịch trước khi khách hàng thử lại.

## 15. Retry và hai giao dịch độc lập trên cùng tài khoản

### 15.1. Một lệnh bị gửi lại

Khi khách hàng hoặc kênh gửi lại cùng lệnh do timeout, ngân hàng phải nhận diện mã lệnh gốc và trả trạng thái hiện tại. Retry không được:

- Dùng tiền tự có lần thứ hai.
- Dự trữ hạn mức OD lần thứ hai.
- Tăng dư nợ thấu chi lần thứ hai.
- Gửi thanh toán ra ngoài lần thứ hai.
- Thu phí giao dịch lần thứ hai.
- Tiêu thụ hạn mức giao dịch/ngày lần thứ hai.

Nếu lần đầu đã ghi Nợ, retry trả kết quả đã ghi sổ. Nếu lần đầu mới giữ tiền, retry trả trạng thái đang chờ. Nếu lần đầu bị từ chối xác định, trả lại kết quả từ chối; không tạo hold mới.

### 15.2. Hai lệnh hợp lệ độc lập

Hai lệnh có mã riêng, được khách hàng xác nhận riêng và phục vụ hai nghĩa vụ khác nhau là hai giao dịch độc lập. Ví dụ cùng một tài khoản thanh toán hai hóa đơn khác nhau, mỗi hóa đơn 15 triệu VND cho cùng nhà cung cấp. Dù số tiền và người hưởng giống nhau, ngân hàng xử lý hai lệnh riêng và kiểm tra tổng nguồn tiền sau khi giữ lệnh đầu.

Không gộp hai lệnh chỉ vì cùng số tiền, cùng người hưởng và thời điểm gần nhau. Cũng không được bỏ qua lệnh thứ hai chỉ vì lệnh đầu có dữ liệu bề mặt tương tự.

### 15.3. Ví dụ phân biệt

Tài khoản có tiền tự có khả dụng 20 triệu VND và OD khả dụng 20 triệu VND. Lệnh TX-100 thanh toán 25 triệu VND được chấp thuận, sử dụng 20 triệu tiền tự có và 5 triệu OD. Kênh bị timeout và gửi lại TX-100. Sau đó khách hàng tạo lệnh TX-101 thanh toán một hóa đơn khác 10 triệu VND.

Kết quả:

- Retry TX-100 không tạo thêm hold hay dư nợ; trạng thái vẫn là một giao dịch 25 triệu.
- TX-101 là lệnh mới, được kiểm tra trên phần còn lại sau TX-100.
- Sau khi giữ TX-100, tiền tự có khả dụng còn 0 và OD khả dụng còn 15 triệu.
- TX-101 10 triệu có thể sử dụng OD thêm 10 triệu nếu loại giao dịch được phép và hạn mức vẫn hiệu lực.
- Sau khi cả hai giao dịch ghi sổ, dư nợ OD tổng là 15 triệu, không phải 40 triệu hoặc 25 triệu do retry.

### 15.4. Cùng mã nhưng nội dung thay đổi

Nếu cùng mã lệnh nhưng số tiền, người hưởng, tài khoản hoặc nội dung thanh toán thay đổi, hệ thống phải báo xung đột. Không sửa lệnh đã xác nhận bằng cách ghi đè dữ liệu. Thực hiện sửa đổi/hủy và tạo lệnh mới theo quy trình, với xác nhận và phê duyệt tương ứng.

### 15.5. Nhiều tài khoản cùng dùng hạn mức chung

Nếu một facility chung hỗ trợ hai tài khoản, retry ở tài khoản A không được tiêu thụ hạn mức của tài khoản B lần nữa. Hai lệnh độc lập ở hai tài khoản vẫn phải dùng chung tổng hạn mức đã được cấp. Mọi reservation và dư nợ cần được tổng hợp ở cấp facility.

## 16. Đối soát số dư, dư nợ và hạn mức

### 16.1. Đối chiếu các cấu phần

Đối soát cần kết nối:

- Số dư sổ cái tài khoản.
- Tiền tự có khả dụng.
- Hold trên tiền tự có.
- Phong tỏa và số dư tối thiểu.
- Hạn mức OD được cấp và thời hạn hiệu lực.
- Dư nợ OD đã ghi sổ.
- OD đã dự trữ cho giao dịch chờ.
- OD còn khả dụng.
- Bút toán giải ngân, thu gốc, thu lãi và phí.
- Giao dịch thanh toán, clearing, reversal và return.

Không chỉ so số dư tài khoản âm/dương. Phải biết phần nào là tiền gửi, phần nào là dư nợ, phần nào đang được giữ và phần nào đã bị khóa.

### 16.2. Đối soát từng giao dịch

Mỗi giao dịch ghi Nợ phải có mã duy nhất, nguồn tiền được phân bổ, số tiền tự có sử dụng, số tiền OD rút, phí, trạng thái hold và bút toán cuối. Nếu giao dịch bị hủy/reversal, phải khôi phục đúng cấu phần đã giữ/rút.

Nếu clearing khác số tiền authorization, phân bổ theo quy tắc và giải phóng phần dư. Không ghi Nợ thêm phần đã được ghi nhận ở một hệ thống khác.

### 16.3. Đối soát tiền vào và thu nợ

Mỗi khoản tiền vào cần xác định phần được dùng trả gốc, lãi, phí và phần tăng tiền tự có. Đối chiếu số tiền nhận thực tế, ngày giá trị, trạng thái khả dụng và quyền bù trừ. Nếu tiền vào chưa có hiệu lực, không giảm dư nợ/hạn mức trước thời điểm cho phép.

### 16.4. Đối soát cuối ngày

Báo cáo cuối ngày cần thể hiện:

- Hạn mức đầu ngày, tăng/giảm, hết hiệu lực và cuối ngày.
- Dư nợ đầu ngày, rút mới, thu gốc và dư nợ cuối ngày.
- Hold đầu ngày, phát sinh, giải phóng và còn tồn.
- Tiền tự có, phong tỏa, số dư tối thiểu và số dư khả dụng.
- Lãi/phí phát sinh, thu được và còn phải thu.
- Giao dịch pending/unknown, tuổi khoản và người xử lý.
- Giao dịch retry, số lần attempt và mã gốc.
- Các lệnh độc lập cùng số tiền/người hưởng cần đối chiếu theo mã riêng.
- Các sai lệch giữa tài khoản thanh toán, sổ OD, clearing và sổ cái.

Tổng dư nợ thấu chi trên sổ khoản vay phải khớp với cấu phần số dư âm/OD sử dụng theo mô hình sản phẩm. Không cộng dư nợ hai lần nếu tài khoản âm và sổ vay đang phản ánh cùng khoản.

### 16.5. Giao dịch chưa rõ kết quả

Nếu timeout xảy ra sau khi lệnh được gửi, tra cứu mã lệnh, trạng thái authorization, hold, bút toán, clearing và đối tác. Có thể có các trường hợp:

- Lệnh chưa được tiếp nhận: không có hold, không có bút toán.
- Lệnh đã được giữ nhưng chưa ghi sổ: reservation vẫn còn.
- Lệnh đã ghi Nợ và thanh toán: trả trạng thái thành công của giao dịch gốc.
- Lệnh bị từ chối: không phát sinh hold/dư nợ mới.
- Lệnh đã reversal/return: giải phóng/hoàn theo trạng thái thực tế.
- Không đủ dữ liệu để kết luận: giữ unknown và chuyển đối soát.

Không hướng dẫn khách hàng gửi một lệnh mới khi có khả năng lệnh cũ đã sử dụng tiền hoặc hạn mức. Không tự giải phóng hold hoặc xóa dư nợ để làm số dư hiển thị đẹp hơn.

## 17. Yêu cầu khi tải cao

### 17.1. Độ trễ theo từng chặng

Theo dõi riêng thời gian:

- Đọc số dư tự có và các hold.
- Tính OD used, reserved và available.
- Kiểm tra hiệu lực facility và quyền giao dịch.
- Phân bổ tiền tự có/OD.
- Giữ tiền và hạn mức.
- Ghi sổ khoản rút OD và giao dịch thanh toán.
- Xử lý tiền vào/thu nợ.
- Cập nhật số dư và thông báo trạng thái.
- Đối soát giao dịch pending/unknown.

Theo dõi thông lượng đỉnh, độ trễ p95/p99, tỷ lệ timeout, tỷ lệ từ chối do không đủ nguồn, số reservation quá hạn, số tài khoản có tranh chấp số dư và tuổi khoản unknown. Mục tiêu thời gian phải theo SLA từng kênh/sản phẩm; không đặt một con số chung nếu ngân hàng chưa phê duyệt.

### 17.2. Tính đúng số dư khi nhiều lệnh đồng thời

Nếu hai lệnh cùng tài khoản đến gần như đồng thời, ngân hàng phải phân bổ nguồn trên số dư và hạn mức sau khi đã tính reservation của lệnh được chấp nhận. Không để hai lệnh cùng dùng toàn bộ tiền tự có và OD ban đầu.

Ví dụ tiền tự có khả dụng 20 triệu, OD khả dụng 20 triệu. Hai lệnh độc lập 25 triệu và 10 triệu cùng đến. Nếu lệnh 25 triệu được giữ trước, lệnh 10 triệu chỉ còn OD khả dụng 15 triệu và có thể được chấp nhận nếu các điều kiện khác đủ. Tổng OD sử dụng/dự trữ sau hai lệnh không được vượt 20 triệu.

### 17.3. Không sử dụng vượt hạn mức

Mỗi lần rút phải kiểm tra hạn mức còn lại sau dư nợ và reservation. Nếu nhiều tài khoản dùng chung facility, kiểm tra tổng ở cấp facility. Không chỉ kiểm tra hạn mức ở từng tài khoản riêng lẻ.

### 17.4. Độ chính xác khi tiền vào và tiền ra đồng thời

Tiền vào có thể làm giảm dư nợ OD và tăng khả năng sử dụng, trong khi lệnh ghi Nợ mới đang chờ. Phải xác định thứ tự hiệu lực và khóa cập nhật để không dùng khoản tiền vào hai lần hoặc bỏ qua một reservation đã có.

### 17.5. Xử lý retry hàng loạt

Khi kênh gặp sự cố, nhiều request có thể được gửi lại. Phải nhóm theo mã lệnh gốc, tra cứu kết quả và cập nhật attempt. Không chạy lại tất cả như giao dịch mới. Báo cáo cần phân biệt retry, lệnh độc lập và lệnh có trạng thái unknown.

### 17.6. Kiểm soát cuối ngày

Nếu giao dịch gần cut-off, xác định ngày giá trị, ngày ghi sổ và ngày tính lãi theo điều khoản. Các giao dịch chưa rõ phải được đưa vào danh sách đối soát với số tiền tiền tự có/OD liên quan, trạng thái và người phụ trách. Không tự chuyển pending thành success hoặc failed chỉ để đóng batch.

## 18. Hồ sơ và dấu vết kiểm toán

Mỗi lần sử dụng thấu chi cần đủ thông tin để tái dựng thứ tự nguồn, số dư trước/sau và dư nợ phát sinh. Tối thiểu lưu:

| Nhóm dữ liệu | Nội dung |
|---|---|
| Khách hàng/tài khoản | Customer ID, Account ID, chủ tài khoản, đồng tiền và trạng thái |
| Hạn mức | Facility ID, hạn mức được cấp, thời hạn, điều kiện, lãi suất và phí |
| Nguồn tiền | Số dư sổ cái, tiền tự có khả dụng, hold, phong tỏa, số dư tối thiểu |
| Thấu chi | OD used, OD reserved, OD available trước và sau giao dịch |
| Chỉ thị | Transaction ID, mã attempt, loại giao dịch, số tiền, người hưởng và thời điểm |
| Phân bổ | Số tiền từ tiền tự có, số tiền từ OD, phí và thứ tự phân bổ |
| Quyền | Người lập/duyệt, cấp phê duyệt, giới hạn giao dịch và căn cứ |
| Hạch toán | Bút toán tiền gửi, cho vay thấu chi, clearing, lãi và phí |
| Hold | Mã hold, số tiền, nguồn được giữ, thời điểm đặt/giải phóng và lý do |
| Hậu xử lý | Clearing, reversal, return, thu nợ và trạng thái cuối |
| Đối soát | Chênh lệch, mã giao dịch gốc, người xử lý và kết quả |
| Lịch sử | Thay đổi hạn mức, khóa/mở, gia hạn, retry và amendment |

Không ghi đè trạng thái cũ. Mỗi lần thay đổi hạn mức, điều kiện hoặc thứ tự nguồn phải có phiên bản, thời điểm hiệu lực và người phê duyệt. Retry giữ mã chỉ thị gốc; lệnh độc lập có mã riêng.

## 19. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận thứ tự sử dụng nguồn, tính đúng của số dư, dư nợ và hạn mức thấu chi. Giá trị hạn mức, lãi suất, phí, thứ tự phân bổ và quyền phê duyệt phải theo hợp đồng và chính sách đã được phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-OD-ORDER-01 | Tài khoản có 20 triệu tiền tự có, OD 30 triệu, giao dịch 8 triệu | Chỉ dùng 8 triệu tiền tự có; OD không tăng |
| BANK-OD-ORDER-02 | Tiền tự có khả dụng đúng bằng giao dịch 20 triệu | Dùng hết tiền tự có; không rút OD theo quy tắc tiền tự có trước |
| BANK-OD-ORDER-03 | Tiền tự có 20 triệu, giao dịch 25 triệu, OD khả dụng 30 triệu | Phân bổ 20 triệu tự có và 5 triệu OD |
| BANK-OD-ORDER-04 | Tiền tự có 20 triệu, OD 30 triệu, giao dịch 55 triệu | Từ chối toàn bộ nếu không có nguồn/cơ chế khác; không vượt tổng 50 triệu |
| BANK-OD-ORDER-05 | Tiền tự có có hold 6 triệu và số dư tối thiểu 1 triệu trên ledger 20 triệu | Tiền tự có khả dụng là 13 triệu |
| BANK-OD-ORDER-06 | OD limit 30 triệu, used 5 triệu, reserved 3 triệu | OD available là 22 triệu nếu không có khóa khác |
| BANK-OD-ORDER-07 | OD đã được cấp nhưng chưa sử dụng | Dư nợ OD bằng 0; không tính lãi trên toàn hạn mức nếu hợp đồng không quy định |
| BANK-OD-ORDER-08 | Hạn mức chưa đến ngày hiệu lực | Không cho sử dụng phần hạn mức chưa có hiệu lực |
| BANK-OD-ORDER-09 | Hạn mức đã hết hiệu lực nhưng còn dư nợ | Không cho rút mới; vẫn theo dõi và thu hồi dư nợ cũ |
| BANK-OD-ORDER-10 | Hạn mức giảm thấp hơn dư nợ đã sử dụng | Không tự giảm dư nợ; xử lý phần vượt theo hợp đồng và thẩm quyền |
| BANK-OD-ORDER-11 | Tiền vào 7 triệu khi tài khoản âm 12 triệu | Dư nợ giảm còn 5 triệu; chưa tạo tiền tự có dương |
| BANK-OD-ORDER-12 | Tiền vào 8 triệu khi tài khoản âm 5 triệu | Hoàn 5 triệu OD; 3 triệu còn lại thành tiền tự có nếu được phép bù trừ |
| BANK-OD-ORDER-13 | Tiền vào bị phong tỏa/chưa khả dụng | Không tự động dùng để hoàn OD nếu chưa đủ căn cứ |
| BANK-OD-ORDER-14 | Sản phẩm có quy tắc thu lãi/phí trước gốc | Phân bổ theo điều khoản; lưu riêng từng cấu phần |
| BANK-OD-ORDER-15 | Giao dịch đã được giữ 10 triệu tự có và 15 triệu OD | Tiền tự có khả dụng và OD available giảm đúng phần reserved; chưa ghi dư nợ nếu chưa posting |
| BANK-OD-ORDER-16 | Hold chuyển thành giao dịch ghi Nợ 25 triệu | Chuyển hold thành ghi sổ; không trừ khả dụng hai lần |
| BANK-OD-ORDER-17 | Authorization bị reversal hợp lệ trước clearing | Giải phóng đúng phần tiền tự có và OD reserved |
| BANK-OD-ORDER-18 | Clearing thấp hơn số tiền hold | Ghi nhận số thực tế và giải phóng phần hold dư |
| BANK-OD-ORDER-19 | Giao dịch vượt tổng tiền tự có và OD khả dụng | Từ chối; không tạo dư nợ hoặc reservation vượt hạn mức |
| BANK-OD-ORDER-20 | Phí giao dịch được thu từ cùng tài khoản | Tính phí vào tổng nhu cầu nguồn theo quy tắc; không bỏ qua khi kiểm tra khả năng chi |
| BANK-OD-ORDER-21 | Tiền tự có đủ nhưng hệ thống lại sử dụng OD | Phát hiện sai thứ tự nguồn; điều chỉnh dư nợ/lãi nếu phân bổ sai |
| BANK-OD-ORDER-22 | Một phần tiền tự có bị phong tỏa | Không sử dụng phần phong tỏa nếu không được phép |
| BANK-OD-ORDER-23 | OD chỉ cho phép thanh toán, không cho rút tiền mặt | Từ chối giao dịch rút tiền mặt dù tổng khả năng chi đủ |
| BANK-OD-ORDER-24 | Hai tài khoản dùng chung một facility | Tổng used/reserved trên facility không vượt hạn mức chung |
| BANK-OD-ORDER-25 | Người lập có quyền chuyển tiền nhưng không có quyền dùng OD | Không cho sử dụng OD nếu thiếu quyền/phê duyệt bắt buộc |
| BANK-OD-ORDER-26 | Giao dịch vượt ngưỡng phê duyệt người lập | Chuyển cấp duyệt phù hợp; không chia nhỏ để né ngưỡng |
| BANK-OD-ORDER-27 | Lãi thấu chi tính trên dư nợ sử dụng | Tính theo dư nợ/ngày giá trị/phương pháp trong hợp đồng, không tính trên hạn mức chưa dùng |
| BANK-OD-ORDER-28 | Dư nợ thay đổi nhiều lần trong ngày | Lãi phản ánh các khoảng dư nợ và ngày giá trị theo quy tắc |
| BANK-OD-ORDER-29 | Thu lãi 100.000 VND trên dư nợ gốc 5 triệu | Giảm lãi phải thu; không tự giảm gốc 5 triệu |
| BANK-OD-ORDER-30 | Hợp đồng cho phép tài trợ lãi/phí bằng OD | Tăng nghĩa vụ đúng cấu phần và kiểm tra hạn mức; lưu căn cứ |
| BANK-OD-ORDER-31 | Hợp đồng không cho tài trợ phí bằng OD | Không tự rút OD để thu phí; xử lý theo khoản phải thu/quy trình |
| BANK-OD-ORDER-32 | Cùng Transaction ID được gửi lại sau timeout | Trả trạng thái gốc; không giữ tiền, rút OD, ghi Nợ hoặc gửi thanh toán lần hai |
| BANK-OD-ORDER-33 | Cùng Transaction ID nhưng số tiền/người hưởng thay đổi | Báo xung đột; không ghi đè lệnh đã xác nhận |
| BANK-OD-ORDER-34 | Hai Transaction ID độc lập cùng số tiền và người hưởng | Xử lý riêng; kiểm tra tổng tiền tự có và OD sau lệnh thứ nhất |
| BANK-OD-ORDER-35 | Tiền tự có 20 triệu, OD 20 triệu, hai lệnh độc lập 25 triệu và 10 triệu | Không cho tổng sử dụng vượt 40 triệu; lệnh sau dùng phần khả dụng còn lại |
| BANK-OD-ORDER-36 | Một lệnh 25 triệu đã hold và kênh timeout, gửi lại cùng mã | Chỉ một hold 20 triệu tự có và 5 triệu OD |
| BANK-OD-ORDER-37 | Lệnh mới được tạo sau khi lệnh cũ đã hoàn tất | Kiểm tra trên số dư và OD còn lại; xử lý như giao dịch độc lập |
| BANK-OD-ORDER-38 | Hạn mức bị khóa sau authorization nhưng trước clearing | Xử lý giao dịch cũ theo quy tắc; ngăn giao dịch mới |
| BANK-OD-ORDER-39 | Tiền vào và lệnh ghi Nợ phát sinh đồng thời | Áp dụng thứ tự hiệu lực nhất quán; không dùng khoản tiền vào hoặc reservation hai lần |
| BANK-OD-ORDER-40 | Một khoản thu nợ OD được gửi lại cùng mã | Chỉ giảm dư nợ và khôi phục hạn mức một lần |
| BANK-OD-ORDER-41 | Tài khoản bị khóa ghi Nợ | Không cho giao dịch mới sử dụng tiền tự có/OD trong phạm vi bị khóa |
| BANK-OD-ORDER-42 | Tài khoản có số dư âm và sổ OD riêng cùng phản ánh một khoản | Không cộng đôi dư nợ; số dư và sổ vay khớp mô hình |
| BANK-OD-ORDER-43 | Đối soát cuối ngày giữa tài khoản, OD, hold và clearing | Khớp số dư, used, reserved, available, bút toán và trạng thái |
| BANK-OD-ORDER-44 | Giao dịch timeout chưa rõ kết quả | Giữ unknown; tra cứu mã gốc trước retry hoặc giải phóng hold |
| BANK-OD-ORDER-45 | Tải cao với nhiều lệnh cùng tài khoản | Đạt p95/p99 theo SLA; không vượt tổng khả năng chi hoặc ghi Nợ trùng |
| BANK-OD-ORDER-46 | Tra cứu một giao dịch thấu chi đã hoàn tất | Tái dựng được thứ tự nguồn, số tiền tự có, OD rút, dư nợ, lãi/phí và bút toán |

### Ví dụ kiểm tra tổng hợp

Tài khoản thanh toán A có số dư sổ cái 20.000.000 VND, không có hold hay phong tỏa. A được cấp hạn mức thấu chi 30.000.000 VND còn hiệu lực. Sản phẩm quy định dùng tiền tự có trước, sau đó mới sử dụng OD; tiền vào được dùng hoàn trả dư nợ OD trước khi tạo số dư tự có dương. Không có phí trong ví dụ.

Khách hàng tạo lệnh TX-001 thanh toán 25.000.000 VND. Ngân hàng chấp thuận và giữ 20.000.000 VND tiền tự có cùng 5.000.000 VND hạn mức OD. Phản hồi trên kênh bị timeout nên TX-001 được gửi lại với cùng mã. Sau đó khách hàng tạo lệnh độc lập TX-002 thanh toán 10.000.000 VND cho hóa đơn khác. Cuối ngày tài khoản nhận 8.000.000 VND từ một khoản thu hợp lệ; giao dịch TX-001 và TX-002 đều đã được clearing đúng số tiền.

Kết quả cần quan sát:

1. Trước TX-001, tiền tự có khả dụng là 20.000.000 VND, OD khả dụng là 30.000.000 VND, tổng khả năng chi là 50.000.000 VND.
2. TX-001 dùng 20.000.000 VND tiền tự có và dự trữ/rút 5.000.000 VND OD. Retry cùng mã không tạo thêm hold, không tăng OD thêm 5.000.000 VND và không gửi thanh toán lần hai.
3. Sau khi TX-001 được ghi sổ, dư nợ OD là 5.000.000 VND, tiền tự có bằng 0 và OD còn khả dụng 25.000.000 VND.
4. TX-002 là giao dịch độc lập, được kiểm tra trên nguồn còn lại. Nếu được chấp thuận, 10.000.000 VND được tài trợ từ OD; dư nợ OD tăng lên 15.000.000 VND và OD còn khả dụng giảm còn 15.000.000 VND.
5. Khoản tiền vào 8.000.000 VND được phân bổ trả OD trước; dư nợ OD giảm từ 15.000.000 xuống 7.000.000 VND. Tiền tự có chưa dương; OD còn khả dụng tăng lên 23.000.000 VND nếu không có phần khóa khác.
6. Bút toán clearing chỉ ghi nhận TX-001 một lần 25.000.000 VND và TX-002 một lần 10.000.000 VND. Retry TX-001 không tạo thêm bút toán.
7. Đối soát cuối ngày khớp số dư tài khoản, OD used 7.000.000 VND, OD available 23.000.000 VND, hai giao dịch độc lập, một attempt retry và khoản tiền vào 8.000.000 VND.

Khi nghiệm thu, cần kiểm tra số dư sổ cái/khả dụng, hold, OD reserved, OD used, OD available, thứ tự phân bổ, mã giao dịch, clearing, tiền vào, lãi/phí và bút toán. Chỉ nhìn số dư âm hoặc hạn mức được cấp không đủ để kết luận giao dịch đã sử dụng nguồn nào và dư nợ thực tế còn bao nhiêu.
