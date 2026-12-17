# Giao dịch tiền mặt khác đồng tiền tài khoản

## 1. Bản chất nghiệp vụ

Giao dịch tiền mặt khác đồng tiền tài khoản phát sinh khi khách hàng nộp hoặc nhận một loại tiền mặt, nhưng tài khoản được ghi Nợ/ghi Có lại được định danh bằng một loại tiền khác. Ngân hàng phải thực hiện chuyển đổi ngoại tệ theo tỷ giá áp dụng, đồng thời kiểm soát việc nhận, xuất và tồn quỹ tiền mặt theo từng đồng tiền.

Ví dụ thường gặp:

- Khách hàng nộp 500 EUR tiền mặt vào tài khoản thanh toán VND. Ngân hàng nhận EUR, mua EUR từ khách hàng và ghi Có VND theo tỷ giá mua tiền mặt.
- Khách hàng rút 200 USD tiền mặt từ tài khoản VND. Ngân hàng bán USD cho khách hàng và ghi Nợ VND theo tỷ giá bán tiền mặt.
- Khách hàng nộp VND tiền mặt vào tài khoản USD. Ngân hàng mua VND và ghi Có USD theo tỷ giá của cặp tiền VND/USD.
- Khách hàng rút EUR tiền mặt từ tài khoản USD. Ngân hàng bán EUR, ghi Nợ tài khoản USD theo tỷ giá bán EUR quy đổi sang USD.

Điểm cốt lõi là phải tách riêng **đồng tiền khách giao/nhận tại quầy**, **đồng tiền của tài khoản**, **tỷ giá mua/bán áp dụng**, **phí**, **số tiền thực tế ghi sổ** và **số tiền thực tế trong quỹ**. Một giao dịch có thể làm tăng tồn quỹ EUR nhưng làm tăng số dư tài khoản VND; hai đại lượng này không được cộng trừ trực tiếp nếu chưa quy đổi theo quy tắc kế toán.

Nếu tiền mặt và tài khoản cùng đồng tiền, giao dịch thông thường không cần chuyển đổi ngoại tệ. Bài này tập trung trường hợp hai đồng tiền khác nhau, trong đó việc chuyển đổi phải được khách hàng xác nhận và ngân hàng ghi nhận đúng một lần.

## 2. Xác định chiều giao dịch và tỷ giá

### 2.1. Ngân hàng mua hay bán tiền mặt?

Chiều mua/bán được xác định từ góc nhìn của ngân hàng:

| Nghiệp vụ tại quầy | Hành vi của khách hàng | Góc nhìn ngân hàng | Loại tỷ giá thường áp dụng |
|---|---|---|---|
| Nộp tiền mặt đồng C vào tài khoản đồng A | Khách giao tiền C, nhận giá trị ghi Có bằng A | Ngân hàng mua tiền mặt C từ khách hàng | Tỷ giá mua tiền mặt C, quy đổi sang A |
| Rút tiền mặt đồng C từ tài khoản đồng A | Khách dùng giá trị A để nhận tiền C | Ngân hàng bán tiền mặt C cho khách hàng | Tỷ giá bán tiền mặt C, quy đổi sang A |
| Đổi tiền mặt C sang tiền mặt A | Khách giao C và nhận A | Ngân hàng mua C, đồng thời bán A | Tỷ giá mua C và tỷ giá bán A theo bảng giá/quy tắc giao dịch |

Không xác định tỷ giá chỉ theo việc tài khoản ghi Nợ hay ghi Có. Nộp tiền mặt ngoại tệ vào tài khoản VND là ngân hàng mua ngoại tệ; rút ngoại tệ từ tài khoản VND là ngân hàng bán ngoại tệ. Cần nhìn vào loại tiền ngân hàng nhận và loại tiền ngân hàng giao.

### 2.2. Quy ước cặp tiền và đơn vị tỷ giá

Để tránh đảo tỷ giá, hồ sơ giao dịch phải nêu rõ đơn vị của tỷ giá. Trong bài này dùng quy ước minh họa:

> Tỷ giá = số đơn vị tiền tài khoản (A) cho 1 đơn vị tiền mặt (C), tức A/C.

Ví dụ, tỷ giá 27.000 VND/EUR nghĩa là 1 EUR tiền mặt được quy đổi thành 27.000 VND trong tài khoản. Nếu hệ thống lưu cặp theo chiều ngược lại EUR/VND, phải đảo tỷ giá đúng quy tắc và không dùng nhầm trực tiếp con số 27.000.

Mỗi báo giá cần thể hiện:

- Mã đồng tiền tiền mặt và mã đồng tiền tài khoản.
- Chiều mua hoặc bán của ngân hàng.
- Giá trị tỷ giá và đơn vị yết giá.
- Ngày giờ bắt đầu hiệu lực, thời điểm hết hiệu lực hoặc điều kiện khóa giá.
- Kênh/đơn vị phát hành bảng giá và phiên bản bảng giá.
- Mức ưu đãi hoặc tỷ giá thỏa thuận riêng nếu có phê duyệt.
- Quy tắc làm tròn và mức phí đi kèm.

Tỷ giá mua và tỷ giá bán thường khác nhau do biên độ giá và chi phí giao dịch. Không lấy tỷ giá mua để tính tiền ngân hàng bán ra hoặc ngược lại. Cũng không mặc định tỷ giá chuyển khoản giống tỷ giá mua/bán tiền mặt; ngân hàng có thể có bảng giá riêng cho tiền mặt.

### 2.3. Công thức quy đổi

Gọi:

- (C): số tiền mặt khách giao hoặc nhận, tính theo đồng tiền C.
- (R_b): tỷ giá mua tiền mặt C, tính bằng đơn vị tiền tài khoản A cho 1 đơn vị C.
- (R_s): tỷ giá bán tiền mặt C, cùng đơn vị A/C.
- (F_A): phí thu riêng bằng đồng tiền tài khoản A.

Khi khách nộp tiền mặt C vào tài khoản A:

\[
\text{Ghi Có gộp bằng A} = C \times R_b
\]

Nếu phí được thu riêng bằng A:

\[
\text{Biến động ròng tài khoản} = (C \times R_b) - F_A
\]

Khi khách rút tiền mặt C từ tài khoản A:

\[
\text{Ghi Nợ gộp bằng A} = C \times R_s
\]

Nếu phí được thu riêng bằng A:

\[
\text{Tổng ghi Nợ tài khoản} = (C \times R_s) + F_A
\]

Các công thức trên giả định phí được tính riêng bằng đồng tiền tài khoản. Nếu phí tính bằng tiền mặt C hoặc một đồng tiền thứ ba, phải quy đổi phí theo quy tắc được công bố và hiển thị rõ trước khi khách xác nhận.

### 2.4. Khi khách yêu cầu số tiền tài khoản cố định

Khách hàng có thể yêu cầu “ghi Có đúng 10 triệu VND” khi nộp EUR hoặc “chỉ ghi Nợ tối đa 5 triệu VND” khi rút USD. Khi đó ngân hàng phải tính ngược số tiền mặt cần nhận/giao và áp dụng quy tắc làm tròn, phí.

Nếu khách nộp EUR và muốn ghi Có gộp đúng (A), số EUR cần nhận xấp xỉ (A/R_b). Nếu khách rút USD và chấp nhận tổng ghi Nợ tối đa (D), số USD có thể giao phụ thuộc tỷ giá bán và phí; với phí A thu riêng, số tiền mặt tối đa xấp xỉ ((D-F_A)/R_s). Số tiền thực tế phải làm tròn theo đơn vị tiền mặt và quy định mệnh giá.

Ngân hàng phải phân biệt rõ khách nhập số tiền tiền mặt hay số tiền tài khoản mong muốn. Không dùng cùng một trường “amount” mà không ghi đồng tiền và chiều quy đổi.

## 3. Quy trình nộp tiền mặt khác đồng tiền tài khoản

### 3.1. Tiếp nhận và kiểm tra

Khi khách nộp tiền mặt C vào tài khoản A, giao dịch viên cần:

1. Xác định chủ tài khoản, số tài khoản, đồng tiền tài khoản và trạng thái được phép ghi Có.
2. Xác định người nộp tiền có phải chủ tài khoản hay bên thứ ba; thu thập thông tin theo chính sách KYC/AML và sản phẩm.
3. Kiểm tra loại tiền mặt, mệnh giá, số lượng, tình trạng và khả năng nhận tiền của ngân hàng.
4. Đếm tiền, xác thực tiền thật/tiền đủ điều kiện lưu thông theo quy trình quỹ.
5. Xác định số tiền mặt thực nhận sau khi loại các tờ không được chấp nhận hoặc trả lại khách.
6. Lấy tỷ giá mua tiền mặt đúng cặp C/A, thời điểm và kênh giao dịch.
7. Tính số tiền ghi Có gộp, phí, số tiền ghi Có ròng và quy tắc làm tròn.
8. Thông báo cho khách số tiền quy đổi, tỷ giá, phí, số tiền ghi Có và yêu cầu xác nhận.
9. Chỉ hoàn tất ghi Có sau khi tiền được nhận và kiểm soát theo đúng quy trình.

Nếu tiền có tờ giả nghi vấn, tờ không đủ điều kiện hoặc số tiền đếm lại không khớp khai báo, ngân hàng xử lý theo quy định về tiền mặt. Không ghi Có theo số tiền khách khai nếu ngân hàng thực nhận ít hơn hoặc có phần tiền chưa được chấp nhận.

### 3.2. Tính số tiền ghi Có

Ví dụ khách nộp 500 EUR vào tài khoản VND. Tỷ giá mua tiền mặt được khóa là 27.000 VND/EUR. Phí thu riêng là 20.000 VND.

| Chỉ tiêu | Giá trị |
|---|---:|
| Tiền mặt nhận | 500 EUR |
| Tỷ giá mua tiền mặt | 27.000 VND/EUR |
| Ghi Có gộp | 13.500.000 VND |
| Phí | 20.000 VND |
| Ghi Có ròng nếu thu phí ngay | 13.480.000 VND |

Ngân hàng phải thể hiện khách giao 500 EUR, tài khoản được ghi Có 13.500.000 VND và phí 20.000 VND (nếu thu riêng). Không được chỉ in biên nhận “13.480.000 VND” khiến khách không biết số tiền quy đổi và phí được tính như thế nào.

Nếu khách yêu cầu ghi Có đúng 13.500.000 VND và phí thu riêng, số dư tài khoản tăng ròng 13.480.000 VND nhưng giá trị ghi Có gộp vẫn là 13.500.000 VND. Nếu thỏa thuận sản phẩm thu phí ngoài tài khoản hoặc thu bằng EUR, chứng từ phải thể hiện đúng phương thức đó.

### 3.3. Hạch toán và tồn quỹ

Với ví dụ nhận 500 EUR, nghiệp vụ vận hành ghi nhận quỹ EUR tăng 500 EUR. Sổ phụ tài khoản VND tăng số tiền ghi Có gộp, sau đó ghi Nợ phí nếu thu phí riêng. Bút toán sổ cái cụ thể phụ thuộc hệ thống tài khoản và tỷ giá kế toán của ngân hàng; cần tách:

- Tài sản tiền mặt EUR tăng theo giá trị quy đổi dùng cho kế toán.
- Nghĩa vụ tiền gửi khách hàng VND tăng theo số tiền được ghi Có.
- Chênh lệch giữa tỷ giá giao dịch và tỷ giá kế toán được ghi nhận theo cơ chế chênh lệch/kinh doanh ngoại tệ của ngân hàng.
- Phí dịch vụ được ghi nhận riêng theo quy định kế toán và biểu phí.

Không lấy số EUR trong két trừ trực tiếp số VND ghi Có. Sổ quỹ phải theo dõi nguyên tệ và mệnh giá; sổ cái quy đổi sang đồng tiền kế toán theo chính sách kế toán áp dụng.

## 4. Quy trình rút tiền mặt khác đồng tiền tài khoản

### 4.1. Kiểm tra trước khi xuất quỹ

Khi khách rút tiền mặt C từ tài khoản A, ngân hàng cần:

1. Xác minh chủ tài khoản/người được ủy quyền và quyền rút tiền.
2. Kiểm tra tài khoản đang hoạt động và không có hạn chế ghi Nợ hoặc phong tỏa ảnh hưởng đến lệnh.
3. Kiểm tra số dư khả dụng bằng đồng tiền tài khoản, gồm các khoản giữ chỗ, phong tỏa và hạn mức hợp lệ.
4. Xác định số tiền mặt C khách muốn nhận và tỷ giá bán tiền mặt C theo cặp C/A.
5. Tính tổng số tiền ghi Nợ A, phí và số tiền thực trả C.
6. Kiểm tra tồn quỹ C theo mệnh giá và khả năng xuất tiền.
7. Kiểm tra hạn mức rút tiền, hạn mức ngoại tệ, ngưỡng cần phê duyệt và các kiểm soát khác theo sản phẩm.
8. Hiển thị tỷ giá, phí, số tiền ghi Nợ và số tiền mặt nhận; lấy xác nhận của khách.
9. Chỉ xuất quỹ khi giao dịch đã được phê duyệt và trạng thái tiền được kiểm soát.

Nếu ngân hàng không đủ tiền mặt C, không tự đổi sang đồng tiền khác hoặc giảm số tiền giao mà không có sự đồng ý của khách. Có thể đề nghị khách chọn nhận một phần, đổi lịch hoặc dùng phương thức khác theo chính sách; mọi thay đổi phải được xác nhận và lưu vết.

### 4.2. Tính số tiền ghi Nợ

Ví dụ khách rút 200 USD tiền mặt từ tài khoản VND. Tỷ giá bán tiền mặt là 25.500 VND/USD; phí thu riêng là 10.000 VND.

| Chỉ tiêu | Giá trị |
|---|---:|
| Tiền mặt xuất | 200 USD |
| Tỷ giá bán tiền mặt | 25.500 VND/USD |
| Ghi Nợ gộp tài khoản | 5.100.000 VND |
| Phí | 10.000 VND |
| Tổng ghi Nợ tài khoản | 5.110.000 VND |

Nếu số dư khả dụng trước giao dịch là 6.000.000 VND và không có hạn chế khác, sau khi hoàn tất số dư khả dụng giảm 5.110.000 VND, còn 890.000 VND. Nếu khách chỉ có 5.105.000 VND khả dụng, giao dịch không đủ tiền do tổng ghi Nợ gồm cả phí vượt số dư; ngân hàng phải thông báo và chờ khách điều chỉnh, không âm thầm giảm phí hoặc thay đổi tỷ giá.

### 4.3. Xuất quỹ và ghi sổ

Khi rút tiền thành công:

- Tồn quỹ tiền mặt C giảm đúng số tiền thực giao khách.
- Sổ phụ tài khoản A giảm theo số tiền quy đổi và phí được phép thu.
- Bút toán sổ cái ghi giảm nghĩa vụ tiền gửi A, ghi giảm tài sản tiền mặt C theo giá trị kế toán và phản ánh chênh lệch tỷ giá/phí theo quy tắc.
- Biên nhận ghi rõ số tiền mặt xuất, đồng tiền, tỷ giá, số tiền ghi Nợ tài khoản và phí.

Nếu giao dịch đã ghi Nợ nhưng khách chưa nhận tiền do lỗi kiểm đếm hoặc sự cố quầy, phải xác định tiền còn trong quỹ hay đã giao. Chỉ thực hiện hoàn trả/đảo bút toán sau khi đối chiếu tiền thực tế và phê duyệt theo quy trình; không vừa trả lại tiền vào tài khoản vừa giao tiền mặt lần nữa.

## 5. Bảng tỷ giá, khóa giá và xác nhận khách hàng

### 5.1. Chọn đúng tỷ giá

Ngân hàng có thể công bố nhiều loại tỷ giá theo cặp tiền, kênh, loại tiền mặt/tiền chuyển khoản, giá trị giao dịch, chi nhánh hoặc phân khúc khách hàng. Giao dịch viên phải chọn đúng bảng giá và điều kiện.

| Yếu tố | Câu hỏi cần trả lời |
|---|---|
| Cặp tiền | Tiền mặt C đổi sang tài khoản A hay ngược lại? |
| Chiều mua/bán | Ngân hàng nhận tiền mặt hay giao tiền mặt? |
| Loại tỷ giá | Tỷ giá mua/bán tiền mặt hay tỷ giá chuyển khoản? |
| Giá trị giao dịch | Có ngưỡng giá trị hoặc tỷ giá thỏa thuận không? |
| Kênh/chi nhánh | Có bảng giá riêng hoặc hạn chế theo điểm giao dịch không? |
| Thời điểm | Tỷ giá có hiệu lực lúc báo giá, lúc khách xác nhận hay lúc hạch toán? |
| Phê duyệt | Ai được phép cấp tỷ giá ưu đãi hoặc ngoài bảng giá? |

### 5.2. Khóa tỷ giá

Tỷ giá có thể thay đổi trong ngày. Ngân hàng cần quy định rõ thời điểm báo giá và thời hạn khách được chấp nhận. Khi khách xác nhận trong thời gian khóa giá, giao dịch dùng tỷ giá đã chấp nhận theo điều kiện. Nếu hết hạn trước khi xác nhận, ngân hàng phải lấy báo giá mới và yêu cầu khách đồng ý lại.

Không được báo một tỷ giá, để khách xác nhận, rồi âm thầm áp dụng tỷ giá khác tại thời điểm hạch toán. Nếu giao dịch cần phê duyệt tỷ giá riêng, phải nêu rõ trạng thái chờ duyệt và điều kiện tỷ giá chỉ có hiệu lực sau khi được duyệt.

### 5.3. Nội dung xác nhận trước giao dịch

Trước khi nhận tiền hoặc xuất tiền, khách cần thấy tối thiểu:

- Số tiền mặt và đồng tiền khách giao/nhận.
- Số tiền tài khoản sẽ ghi Có/ghi Nợ và đồng tiền tài khoản.
- Tỷ giá mua/bán, đơn vị yết giá và thời điểm áp dụng.
- Phí, thuế (nếu có), cách tính và đồng tiền thu.
- Số tiền ròng vào tài khoản hoặc tổng số tiền bị ghi Nợ.
- Thời hạn hiệu lực của báo giá và điều kiện giao dịch.
- Các hạn chế có thể ảnh hưởng việc thực hiện như thiếu tiền mặt, hạn mức hoặc trạng thái tài khoản.

Khách phải có cơ hội xác nhận trước khi giao dịch không thể hủy hoặc trước khi ngân hàng xuất/nhận tiền theo quy trình. Việc ký phiếu nộp/rút không thay thế việc công khai tỷ giá và phí nếu các thông tin này chưa được thể hiện trên chứng từ.

## 6. Làm tròn, phí và chênh lệch tỷ giá

### 6.1. Quy tắc làm tròn

Mỗi đồng tiền có đơn vị nhỏ nhất và quy tắc làm tròn riêng. Ngân hàng phải xác định làm tròn tại bước nào: sau khi nhân tỷ giá, sau khi cộng phí hay tại bước ghi sổ. Không làm tròn nhiều lần ở các bước trung gian khiến tổng số tiền khác với chứng từ.

Ví dụ, nếu phép quy đổi tạo ra số lẻ nhỏ hơn đơn vị hạch toán của đồng tiền tài khoản, áp dụng quy tắc làm tròn đã công bố. Kết quả làm tròn và phần chênh lệch phải nhất quán giữa báo giá, phiếu giao dịch, sổ phụ và sổ cái.

### 6.2. Phí giao dịch

Phí có thể là số tiền cố định, tỷ lệ phần trăm, mức tối thiểu/tối đa hoặc phí theo kênh. Cần xác định:

- Phí tính trên số tiền mặt hay số tiền quy đổi.
- Phí được thu bằng đồng tiền tài khoản hay đồng tiền tiền mặt.
- Phí trừ trước hay sau khi quy đổi.
- Phí có thu khi giao dịch bị hủy, từ chối hoặc chỉ hoàn tất một phần không.
- Phí có được miễn/giảm và ai có quyền phê duyệt.
- Thuế hoặc khoản thu khác có áp dụng theo quy định không.

Không cộng phí vào tỷ giá rồi hiển thị như thể khách chỉ chịu một mức tỷ giá nếu cách công bố yêu cầu tách phí. Nếu ngân hàng dùng giá quy đổi đã bao gồm biên độ, phải công bố đúng cách tính và không thu thêm một khoản trùng lặp.

### 6.3. Chênh lệch mua/bán và kết quả kinh doanh ngoại tệ

Chênh lệch giữa tỷ giá mua và tỷ giá bán là một phần của cơ chế định giá ngoại tệ. Chênh lệch giao dịch của ngân hàng còn phụ thuộc giá trị ghi nhận tiền mặt, tỷ giá kế toán, chi phí xử lý, tồn quỹ và quy tắc quản trị ngoại hối. Không được coi toàn bộ chênh lệch giữa hai mức tỷ giá là phí khách hàng nếu biểu phí không quy định như vậy.

Đối với từng giao dịch, cần lưu tỷ giá khách được áp dụng và tỷ giá kế toán/định giá dùng cho ghi nhận nội bộ. Hai giá trị có thể khác nhau; phần chênh lệch được ghi nhận theo chính sách kế toán và quản trị ngoại tệ của ngân hàng.

## 7. Kiểm soát tiền mặt và tồn quỹ theo đồng tiền

### 7.1. Nhận tiền mặt

Khi nhận ngoại tệ, giao dịch viên cần kiểm tra đúng loại tiền, mệnh giá, số lượng, tình trạng và tính xác thực của từng tờ theo quy trình. Tiền không được chấp nhận phải được tách riêng và thông báo cho khách trước khi hoàn tất số tiền nhận.

Nếu khách nộp nhiều loại tiền trong cùng một lần, mỗi loại tiền cần được kiểm đếm và định giá riêng. Không cộng 100 USD với 100 EUR thành “200 ngoại tệ” rồi áp một tỷ giá chung. Nếu khách muốn đổi nhiều loại tiền sang một đồng tiền tài khoản, phải có kết quả quy đổi riêng theo từng cặp và tổng hợp sau khi làm tròn.

### 7.2. Xuất tiền mặt

Trước khi chi, giao dịch viên kiểm tra tồn quỹ theo đồng tiền và mệnh giá. Nếu cần rút số tiền lớn, có thể phải điều chuyển từ kho quỹ hoặc xin phê duyệt theo ngưỡng. Tình trạng đủ tiền trên sổ quỹ tổng không đồng nghĩa quầy có đủ mệnh giá để giao ngay.

Khi xuất tiền, phải đếm và xác nhận số tiền thực giao. Nếu khách không nhận đủ số tiền hoặc yêu cầu đổi mệnh giá, ghi nhận chính xác số đã giao và phần còn lại. Không đóng giao dịch ở trạng thái hoàn tất khi tiền chưa được giao đủ.

### 7.3. Hạn mức và kiểm soát kép

Ngân hàng có thể áp dụng hạn mức tiền mặt theo giao dịch, ngày, khách hàng, nhân viên, chi nhánh, đồng tiền hoặc mệnh giá. Một số giao dịch có thể yêu cầu kiểm soát kép khi số tiền vượt ngưỡng, tỷ giá ưu đãi hoặc xuất quỹ đặc biệt.

Ma trận thẩm quyền cần phân biệt:

- Người tiếp nhận và kiểm đếm tiền.
- Người nhập giao dịch và tỷ giá.
- Người phê duyệt giao dịch vượt hạn mức hoặc tỷ giá đặc biệt.
- Người kiểm soát/chi tiền từ quỹ.
- Người đối soát tiền quỹ và chứng từ cuối ca.

Người có quyền sửa tỷ giá không mặc nhiên có quyền bỏ qua hạn mức rút tiền hoặc phê duyệt sai lệch quỹ. Nếu một người kiêm nhiều vai trò, phải tuân thủ yêu cầu kiểm soát độc lập của ngân hàng.

## 8. Tác động đến số dư tài khoản và bút toán

### 8.1. Nộp tiền mặt ngoại tệ vào tài khoản VND

Với ví dụ nộp 500 EUR, tỷ giá mua 27.000 VND/EUR và phí 20.000 VND:

| Thành phần | Tác động |
|---|---|
| Quỹ tiền mặt EUR | Tăng 500 EUR |
| Số dư ghi sổ tài khoản VND | Tăng 13.500.000 VND nếu ghi Có gộp |
| Phí | Ghi Nợ 20.000 VND nếu thu riêng từ tài khoản |
| Biến động ròng tài khoản | Tăng 13.480.000 VND |
| Số dư khả dụng | Tăng theo số ghi Có thực tế sau khi xét phong tỏa/giữ chỗ khác |

Minh họa hạch toán theo góc nhìn sổ phụ khách hàng:

1. Ghi Có tiền gửi khách hàng 13.500.000 VND.
2. Nếu thu phí từ tài khoản, ghi Nợ phí 20.000 VND theo mã phí riêng.
3. Số dư ròng tăng 13.480.000 VND.

Trên sổ cái, ngân hàng ghi nhận tài sản tiền mặt EUR theo tỷ giá kế toán, nghĩa vụ tiền gửi VND theo số tiền đã ghi Có và chênh lệch ngoại tệ theo chính sách. Bảng bút toán minh họa ở cấp sổ phụ không thay thế sơ đồ tài khoản kế toán tổng hợp của từng ngân hàng.

Ví dụ bút toán tổng hợp giản lược: giả sử tỷ giá ghi nhận tiền mặt EUR theo chính sách kế toán là 27.100 VND/EUR, khác tỷ giá mua khách hàng 27.000 VND/EUR:

| Tài khoản kế toán minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền mặt EUR (500 × 27.100) | 13.550.000 | |
| Tiền gửi khách hàng VND | | 13.500.000 |
| Chênh lệch/thu nhập kinh doanh ngoại tệ | | 50.000 |

Nếu thu phí 20.000 VND riêng từ tài khoản khách hàng, hạch toán thêm Nợ Tiền gửi khách hàng 20.000 VND / Có Thu nhập phí 20.000 VND. Số dư khách hàng tăng ròng 13.480.000 VND. Tài khoản chênh lệch thực tế và cách xác định tỷ giá ghi nhận phải theo chính sách kế toán của ngân hàng.

### 8.2. Rút tiền mặt USD từ tài khoản VND

Với ví dụ rút 200 USD, tỷ giá bán 25.500 VND/USD và phí 10.000 VND:

| Thành phần | Tác động |
|---|---|
| Quỹ tiền mặt USD | Giảm 200 USD |
| Số dư ghi sổ tài khoản VND | Giảm 5.100.000 VND do tiền quy đổi |
| Phí | Giảm thêm 10.000 VND nếu thu riêng |
| Tổng biến động tài khoản | Giảm 5.110.000 VND |
| Số dư khả dụng | Giảm theo tổng ghi Nợ và các khoản hạn chế còn lại |

Sổ phụ khách hàng phải thể hiện riêng giao dịch rút tiền quy đổi và phí. Sổ quỹ USD giảm đúng số USD thực giao. Chênh lệch tỷ giá kế toán và tỷ giá bán được ghi nhận theo chính sách kế toán/kinh doanh ngoại tệ.

Ví dụ bút toán tổng hợp giản lược: giả sử giá trị ghi sổ của 200 USD tiền mặt là 25.400 VND/USD, thấp hơn số tiền quy đổi khách hàng bị ghi Nợ theo tỷ giá bán 25.500 VND/USD:

| Tài khoản kế toán minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng VND | 5.100.000 | |
| Tiền mặt USD (200 × 25.400) | | 5.080.000 |
| Chênh lệch/thu nhập kinh doanh ngoại tệ | | 20.000 |

Nếu thu phí 10.000 VND riêng, hạch toán thêm Nợ Tiền gửi khách hàng 10.000 VND / Có Thu nhập phí 10.000 VND. Tổng ghi Nợ tài khoản khách hàng là 5.110.000 VND; quỹ USD giảm 200 USD. Đây là ví dụ để minh họa quan hệ giữa nguyên tệ, số tiền ghi Nợ và chênh lệch; hệ thống tài khoản thực tế có thể dùng tài khoản trung gian/đối ứng khác.

### 8.3. Tài khoản không đủ số dư hoặc quỹ không đủ tiền

Hai điều kiện độc lập phải được kiểm tra:

- **Tài khoản đủ tiền nhưng quỹ thiếu ngoại tệ:** ngân hàng không được ghi Nợ rồi báo đã trả tiền nếu chưa giao tiền. Có thể đề nghị khách đổi lịch, nhận một phần hoặc nhận đồng tiền khác khi khách đồng ý và giao dịch được lập lại đúng cách.
- **Quỹ đủ ngoại tệ nhưng tài khoản không đủ số dư khả dụng:** không được xuất tiền chỉ vì quỹ có sẵn. Lệnh phải bị từ chối/chờ bổ sung tiền hoặc xử lý theo thấu chi/hạn mức hợp lệ.

Nếu khách đồng ý nhận một phần, cần xác định đó là giao dịch một phần của lệnh gốc hay lệnh mới. Số tiền ghi Nợ, tiền mặt đã giao và phần còn lại phải được liên kết, không ghi Nợ toàn bộ khi mới giao một phần trừ khi hợp đồng và quy tắc sản phẩm quy định khác.

## 9. Giao dịch bị gửi lại và hai giao dịch hợp lệ

### 9.1. Gửi lại cùng một yêu cầu nộp tiền

Khách nộp 500 EUR vào tài khoản VND theo mã giao dịch `CASH-1001`. Giao dịch viên đã nhận tiền, đếm đủ và hệ thống đã tiếp nhận lệnh ghi Có nhưng màn hình không nhận được phản hồi. Kênh gửi lại cùng mã `CASH-1001` với cùng thông tin.

Đây là **một lần nộp tiền**. Ngân hàng phải tra cứu lệnh gốc, xác định tiền đã được ghi Có hay đang chờ hạch toán và trả lại trạng thái. Không ghi Có thêm 500 EUR quy đổi lần hai, không tăng tồn quỹ thêm lần nữa và không yêu cầu khách nộp lại cùng khoản tiền.

### 9.2. Gửi lại cùng một lệnh rút tiền

Khách yêu cầu rút 200 USD từ tài khoản VND với mã `CASH-2001`. Hệ thống đã ghi Nợ hoặc đã xuất tiền nhưng phản hồi bị mất. Khi nhận lại đúng mã và dữ liệu, ngân hàng phải tra cứu giao dịch gốc. Không ghi Nợ lần hai và không xuất thêm 200 USD.

Nếu chưa rõ tiền đã được giao hay chưa, giao dịch viên phải kiểm tra biên nhận, trạng thái xuất quỹ, camera/chứng từ theo quy trình, tồn quỹ và sổ phụ. Không xử lý bằng cách tạo lệnh rút mới chỉ để làm màn hình hết trạng thái chờ.

### 9.3. Hai giao dịch tiền mặt hợp lệ cùng số tiền

Khách chủ động nộp hai lần, mỗi lần 500 EUR, có hai mã `CASH-3001` và `CASH-3002`; mỗi lần tiền mặt được giao và kiểm đếm độc lập. Đây là hai lần nộp hợp lệ, quỹ EUR tăng tổng 1.000 EUR và tài khoản được ghi Có theo từng tỷ giá/phí của từng giao dịch.

Tương tự, khách yêu cầu hai lần rút 200 USD với hai mã `CASH-4001` và `CASH-4002`, xác nhận riêng. Đây là hai giao dịch độc lập; mỗi lần phải kiểm tra số dư khả dụng, tỷ giá bán, tồn quỹ USD, hạn mức và phê duyệt. Nếu tài khoản chỉ đủ cho một lần rút, lệnh thứ hai phải bị từ chối/chờ theo quy tắc.

| Tiêu chí | Gửi lại cùng một giao dịch | Hai giao dịch độc lập |
|---|---|---|
| Mã yêu cầu | Cùng mã và cùng dữ liệu | Hai mã riêng |
| Ý định khách hàng | Một lần nộp/rút, gửi lại vì chưa nhận phản hồi | Hai lần nộp/rút được xác nhận riêng |
| Tiền mặt | Một lần nhận hoặc giao tiền vật lý | Hai lần nhận/giao tiền vật lý riêng |
| Sổ phụ | Một lần ghi Có hoặc ghi Nợ | Hai giao dịch hạch toán riêng |
| Tồn quỹ | Chỉ tăng/giảm một lần | Tăng/giảm theo tổng tiền thực nhận/giao |
| Cùng mã nhưng đổi số tiền/đồng tiền/tài khoản | Từ chối xung đột; yêu cầu mã mới | Mỗi lệnh mới có mã và xác nhận riêng |

Không kết luận retry chỉ dựa trên số tiền, đồng tiền và tài khoản giống nhau. Cần đối chiếu mã yêu cầu, xác nhận của khách, chứng từ và sự kiện tiền mặt thực tế.

## 10. Giao dịch chưa rõ kết quả tại quầy

### 10.1. Nộp tiền: đã nhận tiền nhưng chưa rõ đã ghi Có

Nếu giao dịch viên đã nhận và kiểm đếm tiền EUR nhưng hệ thống ghi Có VND chưa trả kết quả, tiền EUR vẫn phải được kiểm soát trong quỹ/túi giao dịch theo quy trình. Giao dịch viên tra cứu mã gốc và xác định:

- Tiền đã được ghi nhận vào tồn quỹ hay đang ở trạng thái tiền nhận chờ xử lý.
- Tài khoản khách hàng đã ghi Có hay chưa.
- Phí đã được thu hay chưa.
- Có mã giao dịch/biên nhận tạm nào đã phát hành không.

Nếu đã ghi Có, chỉ in/cấp lại biên nhận theo mã gốc. Nếu chưa ghi Có, tiếp tục hoàn tất giao dịch gốc sau khi xác nhận đủ điều kiện. Không tạo lệnh nộp mới và không nhận lại cùng số tiền từ khách.

### 10.2. Rút tiền: đã ghi Nợ nhưng chưa rõ đã giao tiền

Nếu tài khoản đã bị ghi Nợ nhưng khách chưa xác nhận đã nhận tiền, giao dịch viên phải xác minh tiền còn trong khay/quầy hay đã giao. Nếu tiền chưa rời quyền kiểm soát của ngân hàng, thực hiện quy trình hủy/hoàn theo phê duyệt và đối chiếu quỹ. Nếu tiền đã giao, không hoàn lại tài khoản chỉ vì khách chưa nhận được biên nhận.

Trạng thái “đã ghi Nợ” và “đã giao tiền” phải được theo dõi riêng nếu quy trình nghiệp vụ có khoảng thời gian giữa hai sự kiện. Chỉ khi hai sự kiện được xác nhận và khớp số tiền thì giao dịch mới được đóng hoàn tất.

### 10.3. Không rõ kết quả từ hệ thống hoặc đối tác

Không tự động đảo bút toán, ghi Có lại hoặc xuất tiền lần nữa khi chưa xác định trạng thái gốc. Tra cứu theo mã yêu cầu, mã giao dịch quầy, mã tham chiếu sổ phụ và trạng thái quỹ. Mọi xử lý ngoại lệ phải lưu người quyết định, lý do, số tiền và bằng chứng.

## 11. Tải cao, độ trễ và tính đúng của số dư/quỹ

Khi lượng giao dịch tiền mặt lớn, đặc biệt vào cuối ngày, kỳ trả lương, mùa du lịch hoặc thời điểm biến động tỷ giá, ngân hàng cần đặt SLA theo từng công đoạn:

- Lấy tỷ giá và tính số tiền quy đổi.
- Xác minh tài khoản, số dư khả dụng và hạn mức.
- Kiểm tra tồn quỹ theo đồng tiền/mệnh giá.
- Phê duyệt giao dịch vượt ngưỡng.
- Ghi sổ phụ và cập nhật tồn quỹ.
- In biên nhận và đối soát cuối ca.

Có thể đặt mục tiêu tham chiếu p95 không quá 2 giây cho bước tính tỷ giá/kiểm tra số dư nội bộ sau khi đã có dữ liệu đầu vào; đây chỉ là giả định để xây dựng SLA, không phải chuẩn chung. Thời gian đếm tiền, xác thực tiền mặt, phê duyệt và điều chuyển quỹ cần đo riêng.

Các yêu cầu về tính đúng:

- Một mã giao dịch chỉ có một lần nhận tiền hoặc xuất tiền vật lý và một lần tác động tài chính tương ứng.
- Tồn quỹ phải được quản lý riêng theo đồng tiền và mệnh giá; không dùng tổng quy đổi VND để che thiếu/thừa USD hoặc EUR.
- Hai giao dịch độc lập phải kiểm tra lại số dư khả dụng và tồn quỹ sau khi giao dịch trước đã dành tiền hoặc xuất quỹ.
- Tỷ giá phải được khóa theo đúng thời điểm xác nhận; không để các lần retry lấy tỷ giá mới và tạo số tiền ghi sổ khác.
- Nếu hệ thống gián đoạn, tiền mặt thực nhận/thực giao phải được kiểm soát vật lý và liên kết với mã giao dịch chờ.
- Không được đánh đổi tính đúng của số dư, tồn quỹ hoặc tỷ giá để đạt độ trễ thấp.

## 12. Đối soát quỹ và giao dịch cuối ngày

### 12.1. Đối soát theo đồng tiền và mệnh giá

Cuối ca/cuối ngày, giao dịch viên và kiểm soát quỹ đối chiếu:

- Tồn đầu ngày theo từng đồng tiền và mệnh giá.
- Tổng tiền mặt nhận vào từ giao dịch nộp tiền.
- Tổng tiền mặt xuất ra từ giao dịch rút tiền/đổi tiền.
- Điều chuyển tiền giữa quầy và kho quỹ.
- Tồn cuối ngày kiểm đếm thực tế.
- Giao dịch đang chờ, tiền nhận chưa ghi Có, tiền ghi Nợ chưa giao và khoản hoàn trả.

Công thức kiểm soát theo nguyên tệ:

\[
\text{Tồn cuối theo đồng tiền} = \text{Tồn đầu} + \text{Tiền nhận} - \text{Tiền xuất} + \text{Điều chuyển ròng}
\]

Phải tính riêng cho từng đồng tiền và có thể chi tiết đến mệnh giá. Không bù thiếu USD bằng thừa EUR chỉ vì giá trị quy đổi gần bằng nhau.

### 12.2. Đối soát sổ phụ và sổ cái

Với từng giao dịch, cần đối chiếu:

- Mã yêu cầu, mã giao dịch quầy và số chứng từ.
- Số tiền mặt thực nhận/thực giao và đồng tiền.
- Tỷ giá mua/bán, đơn vị yết giá, thời điểm khóa và phiên bản bảng giá.
- Số tiền quy đổi gộp, phí, số tiền ghi Có/ghi Nợ ròng.
- Sổ phụ tài khoản khách hàng và số dư trước/sau.
- Sổ quỹ nguyên tệ, sổ cái tiền mặt và tài khoản chênh lệch/kinh doanh ngoại tệ.
- Trạng thái phê duyệt, trạng thái vật lý tiền mặt và kết quả cuối cùng.

Các chênh lệch thường gặp gồm tiền đã nhận nhưng chưa ghi Có, đã ghi Có nhưng chứng từ quỹ không có tiền nhận, đã ghi Nợ nhưng chưa giao tiền, giao tiền nhưng không có ghi Nợ, dùng sai tỷ giá mua/bán, thu phí trùng, làm tròn không nhất quán hoặc một mã giao dịch tạo hai tác động tài chính.

### 12.3. Xử lý chênh lệch

Chênh lệch quỹ phải được phân loại theo đồng tiền, mệnh giá, giao dịch và người giữ quỹ. Mọi bút toán điều chỉnh cần có biên bản, nguyên nhân, phê duyệt và tham chiếu giao dịch gốc. Không ghi một khoản “điều chỉnh tỷ giá” để che thiếu tiền mặt chưa giải thích.

Giao dịch chưa rõ kết quả phải có người phụ trách, số tiền, đồng tiền, mã giao dịch, thời điểm phát sinh, tuổi khoản treo và hạn xử lý. Khi đối tác hoặc hệ thống xác nhận, cập nhật đúng giao dịch gốc và đối soát lại số dư tài khoản lẫn tồn quỹ.

## 13. Ngoại lệ nghiệp vụ

| Tình huống | Cách xử lý | Dấu vết cần lưu |
|---|---|---|
| Tỷ giá hết hiệu lực trước khi khách xác nhận | Lấy báo giá mới và yêu cầu xác nhận lại | Báo giá cũ/mới, thời điểm và lựa chọn của khách |
| Khách không đồng ý tỷ giá/phí | Hủy trước khi nhận/giao tiền hoặc trước bước không thể đảo theo quy trình | Báo giá, phí và xác nhận không tiếp tục |
| Tiền mặt có tờ giả nghi vấn hoặc không đủ điều kiện | Tách riêng và xử lý theo quy định tiền mặt; không tính vào số tiền nhận hợp lệ | Mệnh giá, số lượng, kết quả kiểm tra và biên bản |
| Tiền thực nhận ít hơn số khách khai | Tính lại giao dịch trên số tiền được chấp nhận; yêu cầu khách xác nhận | Số khai báo, số thực nhận và số tiền bị trả lại |
| Quỹ thiếu đồng tiền khách muốn rút | Đề nghị phương án khác và chỉ thực hiện khi khách đồng ý | Tồn quỹ, phương án đề nghị và xác nhận |
| Tài khoản không đủ số dư khả dụng | Từ chối/chờ bổ sung hoặc kiểm tra thấu chi hợp lệ; không xuất tiền | Số dư, khoản hạn chế và lý do từ chối |
| Khách muốn nhận một phần tiền mặt | Xác định giao dịch một phần hoặc lập lệnh mới theo quy tắc; ghi đúng số đã giao | Số tiền yêu cầu, số giao thực tế, phần còn lại và xác nhận |
| Tỷ giá ưu đãi vượt thẩm quyền giao dịch viên | Chuyển cấp phê duyệt; chưa khóa giá trước khi được duyệt | Tỷ giá chuẩn, tỷ giá đề nghị, người duyệt và thời điểm |
| Giao dịch đã nhận tiền nhưng chưa ghi Có | Giữ tiền trong kiểm soát quỹ, tra cứu mã gốc và hoàn tất đúng lệnh | Mã giao dịch, biên nhận tạm, số tiền trong quỹ và trạng thái sổ phụ |
| Giao dịch đã ghi Nợ nhưng chưa rõ đã giao tiền | Kiểm tra tiền thực tế và chứng từ; chỉ hoàn/đảo theo phê duyệt | Mã lệnh, số tiền ghi Nợ, tiền đã giao/chưa giao và quyết định |
| Cùng mã yêu cầu được gửi lại | Trả trạng thái lệnh gốc; không nhận/giao tiền hoặc ghi sổ lần hai | Mã gốc, payload, trạng thái và số lần nhận yêu cầu |
| Hai lệnh độc lập cùng số tiền | Xử lý riêng nếu khách xác nhận riêng và đủ điều kiện | Hai mã, hai chứng từ, hai lần nhận/giao tiền và hai bút toán |
| Cuối ngày tồn quỹ lệch | Kiểm đếm lại, phân tích theo đồng tiền/mệnh giá và giao dịch; chuyển cấp | Biên bản quỹ, giao dịch liên quan và bút toán điều chỉnh được duyệt |

## 14. Ví dụ nghiệp vụ tổng hợp

### Ví dụ 1: Nộp EUR vào tài khoản VND

Khách hàng nộp 500 EUR tiền mặt vào tài khoản VND. Ngân hàng áp dụng tỷ giá mua 27.000 VND/EUR và phí 20.000 VND thu riêng từ tài khoản. Sau khi kiểm đếm đủ và khách xác nhận, quỹ EUR tăng 500 EUR; tài khoản VND được ghi Có gộp 13.500.000 VND và ghi Nợ phí 20.000 VND. Biến động ròng tăng 13.480.000 VND.

Nếu màn hình mất phản hồi sau khi tiền đã nhận, giao dịch viên tra cứu mã gốc. Không nhận thêm 500 EUR hoặc ghi Có thêm lần nữa.

### Ví dụ 2: Rút USD từ tài khoản VND

Khách rút 200 USD. Tỷ giá bán là 25.500 VND/USD, phí 10.000 VND. Tổng ghi Nợ tài khoản là 5.110.000 VND; quỹ USD giảm 200 USD khi giao đủ tiền. Nếu tài khoản chỉ có 5.105.000 VND khả dụng, giao dịch bị từ chối hoặc khách thay đổi số tiền sau khi được thông báo.

### Ví dụ 3: Khách nộp tiền bằng hai loại ngoại tệ

Khách giao 300 USD và 200 EUR vào tài khoản VND. Ngân hàng kiểm đếm từng loại tiền, áp dụng tỷ giá mua USD/VND và EUR/VND tương ứng, tính số tiền ghi Có từng phần, sau đó tổng hợp và tính phí theo biểu phí. Quỹ USD tăng 300 USD, quỹ EUR tăng 200 EUR; không gộp hai loại ngoại tệ thành một lượng tiền trước khi quy đổi.

### Ví dụ 4: Hai lệnh rút cùng số tiền nhưng chỉ đủ tiền cho một lệnh

Khách tạo hai lệnh riêng, mỗi lệnh rút 200 USD từ cùng tài khoản VND. Mỗi lệnh có mã và xác nhận riêng. Sau khi giữ tiền cho lệnh thứ nhất, số dư khả dụng còn thấp hơn tổng ghi Nợ của lệnh thứ hai. Ngân hàng chỉ hoàn tất lệnh thứ nhất; lệnh thứ hai bị từ chối/chờ theo chính sách. Nếu kênh gửi lại cùng mã lệnh thứ nhất, ngân hàng chỉ trả trạng thái lệnh gốc, không xuất thêm 200 USD.

## 15. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau xác nhận ngân hàng chọn đúng chiều tỷ giá, tính đúng số tiền, quản lý đúng tiền mặt và ghi nhận chính xác tác động tài khoản. Mức phí, tỷ giá, hạn mức và SLA thực tế phải theo bảng giá, hợp đồng và chính sách đã phê duyệt.

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| FXC-01 | Nộp tiền mặt EUR vào tài khoản VND | Dùng tỷ giá mua tiền mặt EUR/VND; ghi Có đúng số tiền quy đổi và lưu 500 EUR thực nhận |
| FXC-02 | Rút tiền mặt USD từ tài khoản VND | Dùng tỷ giá bán tiền mặt USD/VND; ghi Nợ đúng số tiền quy đổi và xuất đúng USD |
| FXC-03 | Nộp VND vào tài khoản USD | Chọn đúng chiều mua tiền mặt VND và đơn vị tỷ giá USD/VND; không đảo cặp |
| FXC-04 | Rút EUR từ tài khoản USD | Chọn tỷ giá bán EUR quy đổi sang USD; hiển thị rõ đơn vị yết giá |
| FXC-05 | Cùng đồng tiền tiền mặt và tài khoản | Không tự áp dụng chuyển đổi ngoại tệ hoặc tỷ giá sai |
| FXC-06 | Có bảng giá tiền mặt và chuyển khoản khác nhau | Giao dịch quầy dùng đúng loại tỷ giá tiền mặt |
| FXC-07 | Tỷ giá hết hiệu lực trước khi khách xác nhận | Lấy tỷ giá mới và yêu cầu xác nhận lại; không âm thầm thay giá |
| FXC-08 | Giao dịch dùng tỷ giá ưu đãi | Chỉ áp dụng sau khi đúng cấp phê duyệt; lưu người duyệt và thời điểm |
| FXC-09 | Cặp tiền được yết theo chiều ngược với màn hình khách | Quy đổi đúng đơn vị; không nhân/chia nhầm tỷ giá |
| FXC-10 | Tính phí bằng đồng tiền tài khoản | Tách phí khỏi số tiền quy đổi; tổng ghi Nợ/biến động ròng đúng |
| FXC-11 | Phí được thu bằng đồng tiền mặt | Thể hiện cách tính và số tiền mặt thực nhận/giao sau phí |
| FXC-12 | Phép quy đổi có phần lẻ | Làm tròn theo quy tắc đồng tiền; báo giá, biên nhận và sổ phụ khớp |
| CASH-01 | Nộp tiền có tờ không được chấp nhận | Không tính tờ đó vào số tiền ghi Có; lưu kết quả và số tiền trả lại |
| CASH-02 | Nộp nhiều loại ngoại tệ cùng lúc | Kiểm đếm, quy đổi và ghi quỹ riêng theo từng đồng tiền |
| CASH-03 | Rút tiền khi quỹ thiếu đồng tiền yêu cầu | Không ghi Nợ/xuất tiền như hoàn tất; đề nghị phương án và chờ khách đồng ý |
| CASH-04 | Tài khoản không đủ số dư khả dụng | Không xuất tiền; thông báo số thiếu sau khi tính phí và hạn chế |
| CASH-05 | Giao dịch vượt hạn mức tiền mặt | Chuyển cấp phê duyệt đúng thẩm quyền trước khi xuất/nhận tiền |
| CASH-06 | Khách nhận một phần tiền mặt | Ghi đúng số tiền thực giao, phần còn lại và trạng thái lệnh |
| BAL-01 | Nộp 500 EUR với tỷ giá 27.000 VND/EUR | Quỹ EUR tăng 500; tài khoản VND ghi Có gộp 13.500.000 VND |
| BAL-02 | Thu phí 20.000 VND riêng trên giao dịch nộp | Ghi Nợ phí riêng; biến động ròng tài khoản tăng 13.480.000 VND |
| BAL-03 | Rút 200 USD với tỷ giá 25.500 VND/USD và phí 10.000 VND | Ghi Nợ tổng 5.110.000 VND; quỹ USD giảm 200 khi giao đủ |
| BAL-04 | Nộp tiền mặt nhưng tài khoản đang bị hạn chế ghi Có | Xử lý theo phạm vi hạn chế; không tự ghi Có khả dụng |
| PAY-01 | Cùng mã nộp tiền được gửi lại sau khi đã nhận tiền | Tra cứu lệnh gốc; không nhận tiền hoặc ghi Có lần hai |
| PAY-02 | Cùng mã rút tiền được gửi lại sau khi đã xuất quỹ | Trả trạng thái gốc; không ghi Nợ hoặc xuất tiền lần hai |
| PAY-03 | Cùng mã yêu cầu nhưng thay số tiền/đồng tiền/tài khoản | Từ chối xung đột; yêu cầu mã mới |
| PAY-04 | Hai lệnh nộp độc lập cùng số tiền | Chỉ ghi nhận hai lần khi có hai lần tiền mặt thực nhận và hai mã riêng |
| PAY-05 | Hai lệnh rút độc lập cùng số tiền | Kiểm tra số dư/quỹ cho từng lệnh; mỗi lệnh có một lần ghi Nợ/xuất tiền nếu thành công |
| REC-01 | Đối soát quỹ EUR/USD cuối ngày | Tồn đầu + nhận - xuất + điều chuyển khớp tồn thực tế theo từng đồng tiền/mệnh giá |
| REC-02 | Giao dịch đã nhận tiền nhưng chưa rõ ghi Có | Tiền còn được kiểm soát; tra cứu mã gốc; không nhận lại cùng tiền |
| REC-03 | Giao dịch đã ghi Nợ nhưng chưa rõ đã giao tiền | Đối chiếu quỹ và chứng từ trước khi hoàn/đảo; không xuất tiền lần hai |
| REC-04 | Tỷ giá/biên nhận/sổ phụ không khớp | Đưa vào ngoại lệ; xác định tỷ giá khóa, phí và bút toán trước khi điều chỉnh |
| PERF-01 | Tải giao dịch tiền mặt tăng theo SLA | Đạt p95/p99 đã thống nhất; không ghi sổ, nhận/giao tiền hoặc thu phí trùng |

Khi nghiệm thu, phải đối chiếu báo giá, xác nhận khách hàng, tiền mặt thực nhận/thực giao, tồn quỹ theo nguyên tệ, phí, sổ phụ, bút toán và biên nhận. Một giao dịch chỉ được xem là hoàn tất khi tiền vật lý và tác động tài khoản khớp đúng số tiền, đồng tiền, tỷ giá và mã giao dịch.

## 16. Những điểm cần nhớ

- Nộp tiền mặt khác đồng tiền tài khoản là ngân hàng mua đồng tiền mặt; rút tiền mặt khác đồng tiền tài khoản là ngân hàng bán đồng tiền mặt.
- Tỷ giá phải ghi rõ cặp tiền, đơn vị yết giá, chiều mua/bán, loại tiền mặt và thời điểm khóa.
- Số tiền khách giao/nhận, số tiền quy đổi, phí và biến động ròng tài khoản là các giá trị riêng.
- Quỹ tiền mặt được theo dõi theo từng đồng tiền và mệnh giá; không bù trừ thiếu/thừa giữa các ngoại tệ bằng giá trị quy đổi.
- Phong tỏa và số dư khả dụng vẫn phải được kiểm tra trước khi ghi Nợ; quỹ đủ tiền không thay thế điều kiện số dư tài khoản.
- Tỷ giá hết hạn phải được báo lại và khách xác nhận; không âm thầm thay đổi giá sau khi đã chấp nhận.
- Gửi lại cùng mã là một giao dịch; hai mã riêng với hai lần nhận/giao tiền thực tế là hai giao dịch độc lập.
- Khi kết quả chưa rõ, phải tra cứu mã gốc, xác minh tiền đang ở quỹ hay đã giao, đối chiếu sổ phụ và không nhận/giao hoặc ghi sổ lần hai.
