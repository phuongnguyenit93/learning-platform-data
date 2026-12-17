# Hủy giao dịch trước giao nhận tiền và hoàn tác sau giao nhận

## 1. Bản chất nghiệp vụ: hủy lệnh và hoàn tác giao dịch

Trong giao dịch tiền mặt tại quầy, ngân hàng cần phân biệt **hủy một yêu cầu chưa hoàn tất việc giao nhận tiền** với **hoàn tác một giao dịch đã thực hiện giao nhận tiền hoặc đã ghi sổ**. Hai việc có thể cùng làm cho khách hàng không còn bị ảnh hưởng bởi giao dịch dự kiến, nhưng căn cứ, trình tự và tác động tài chính khác nhau.

- **Hủy trước giao nhận tiền:** giao dịch chưa hoàn tất việc chuyển quyền kiểm soát tiền mặt giữa khách hàng và ngân hàng. Ngân hàng dừng yêu cầu, thu hồi phê duyệt hoặc giữ chỗ nếu có, trả lại tiền đã chuẩn bị nhưng chưa giao, và bảo đảm không còn bút toán của giao dịch chưa thực hiện.
- **Hoàn tác sau giao nhận tiền:** tiền mặt đã được giao từ khách hàng cho ngân hàng hoặc từ ngân hàng cho khách hàng. Nếu cần đảo kết quả, phải có căn cứ, xác nhận tiền đã được trả lại hoặc thu hồi, và ghi nhận bút toán điều chỉnh liên kết với giao dịch gốc.

Điểm quyết định không chỉ là màn hình hiển thị “thành công” hay “thất bại”. Ngân hàng phải biết tiền mặt đã rời khỏi quyền kiểm soát của bên nào, ai đã nhận, số tiền thực tế là bao nhiêu, giao dịch đã ghi sổ chưa và có khoản giữ chỗ nào đang tồn tại.

Ví dụ:

- Khách hàng yêu cầu rút 20.000.000 đồng. Giao dịch đã được phê duyệt và tiền đã đếm xong nhưng giao dịch viên chưa trao tiền cho khách hàng. Khách hàng đổi ý. Đây là tình huống có thể hủy trước giao nhận; tiền được trả lại quỹ giao dịch viên và khoản giữ chỗ được giải phóng. Nếu tài khoản đã bị ghi nợ trước khi trao tiền, cần có bút toán đảo ghi nợ.
- Khách hàng đã nhận 20.000.000 đồng tiền mặt, sau đó phát hiện yêu cầu rút nhầm tài khoản. Đây không còn là hủy trước giao nhận. Muốn hoàn tác, ngân hàng phải nhận lại tiền mặt theo quy trình, xác nhận số tiền thực nhận và ghi bút toán hoàn trả liên kết với lệnh rút gốc.

Không được dùng thao tác hủy trên màn hình để che đi việc tiền đã được giao. Cũng không được ghi bút toán hoàn tiền nếu tiền mặt chưa được thu hồi hoặc chưa có căn cứ khác cho phép ngân hàng chịu khoản tiền đó.

## 2. Mốc giao nhận tiền và mốc ghi sổ

Giao dịch tiền mặt có hai chuỗi sự kiện cần theo dõi song song:

1. **Chuỗi tiền mặt:** khách hàng xuất trình tiền, giao tiền cho giao dịch viên, ngân hàng kiểm đếm và nhận quyền kiểm soát; hoặc ngân hàng chuẩn bị tiền, giao tiền cho khách hàng và khách hàng xác nhận đã nhận.
2. **Chuỗi hạch toán:** tạo yêu cầu, kiểm tra quyền và số dư, phê duyệt, giữ chỗ, ghi nợ/ghi có tài khoản khách hàng, ghi nhận tiền mặt tại quỹ và hoàn tất đối chiếu.

Hai chuỗi này thường được thiết kế để khớp chặt chẽ nhưng có thể lệch thời điểm do lỗi kết nối, xử lý ngoại lệ hoặc quy trình kiểm soát. Vì vậy, phải lưu riêng mốc giao nhận tiền và mốc ghi sổ.

### 2.1. Giao nhận tiền trong giao dịch nộp tiền

Với giao dịch nộp tiền, chiều giao nhận là từ khách hàng sang ngân hàng:

- Khách hàng khai báo tài khoản nhận, số tiền và loại tiền.
- Giao dịch viên kiểm tra tài khoản, chủ thể nộp, điều kiện nhận tiền và các yêu cầu liên quan.
- Khách hàng đưa tiền; giao dịch viên kiểm đếm và xác nhận số tiền thực nhận.
- Khi giao dịch viên chấp nhận tiền và đưa tiền vào phạm vi kiểm soát của quỹ, ngân hàng đã nhận tiền mặt.
- Ngân hàng ghi có tài khoản khách hàng theo số tiền được xác nhận và phát hành chứng từ.

Việc khách hàng đặt tiền lên quầy hoặc đưa tiền qua khe nhận chưa nhất thiết đồng nghĩa ngân hàng đã chấp nhận đủ số tiền. Mốc nhận tiền phải theo quy trình quầy: ai kiểm đếm, thời điểm chấp nhận, số tiền xác nhận và chứng từ giao nhận.

### 2.2. Giao nhận tiền trong giao dịch rút tiền

Với giao dịch rút tiền, chiều giao nhận là từ ngân hàng sang khách hàng:

- Khách hàng yêu cầu rút tiền và xác thực.
- Ngân hàng kiểm tra quyền, số dư khả dụng, hạn mức, chữ ký và điều kiện sản phẩm.
- Giao dịch viên hoặc bộ phận quỹ chuẩn bị và kiểm đếm tiền.
- Tiền có thể được đặt trên khay hoặc quầy để khách hàng kiểm tra; cần xác định quy tắc tại thời điểm nào ngân hàng coi là đã giao.
- Khi khách hàng nhận tiền và việc bàn giao được xác nhận theo quy trình, ngân hàng đã giao tiền mặt.

Tiền đã được đếm và đặt trên khay nhưng khách hàng chưa nhận vẫn nằm trong quyền kiểm soát của ngân hàng. Giao dịch viên phải thu hồi tiền về quỹ nếu lệnh bị hủy trước giao nhận; không được coi việc đếm tiền là bằng chứng khách hàng đã nhận.

### 2.3. Ma trận giao nhận tiền và ghi sổ

| Tiền mặt đã giao nhận? | Giao dịch đã ghi sổ? | Cách xử lý nghiệp vụ |
|---|---|---|
| Chưa | Chưa | Hủy yêu cầu; thu hồi phê duyệt/giữ chỗ; không tạo bút toán tiền |
| Chưa | Đã ghi sổ | Có thể hủy việc giao nhận nhưng phải đảo bút toán đã ghi sổ, xác nhận tiền vẫn nằm trong quỹ hoặc chưa rời khỏi quyền kiểm soát ngân hàng |
| Đã | Chưa ghi sổ | Không coi như giao dịch chưa xảy ra; ghi nhận tiền đang được ngân hàng/khách hàng kiểm soát và hoàn tất hoặc xử lý ngoại lệ hạch toán |
| Đã | Đã ghi sổ | Giao dịch đã thực hiện; muốn đảo phải có căn cứ hoàn tác và xác nhận tiền đã được trả lại/thu hồi |

Ma trận này áp dụng cho cả nộp và rút tiền, nhưng chiều tiền mặt khác nhau. Với nộp tiền, “đã giao nhận” nghĩa là ngân hàng đã nhận tiền từ khách hàng. Với rút tiền, “đã giao nhận” nghĩa là khách hàng đã nhận tiền từ ngân hàng.

## 3. Trạng thái nghiệp vụ của giao dịch tiền mặt

Ngân hàng nên sử dụng các trạng thái đủ rõ để phân biệt yêu cầu, phê duyệt, tiền mặt và hạch toán. Tên trạng thái thực tế có thể khác, nhưng phải xác định được ý nghĩa:

| Trạng thái | Ý nghĩa | Có thể hủy theo luồng trước giao nhận? |
|---|---|---|
| Mới tạo | Khách hàng hoặc giao dịch viên vừa tạo yêu cầu | Có |
| Chờ xác thực | Chưa hoàn tất xác thực người yêu cầu | Có, theo quy trình |
| Chờ phê duyệt | Chưa có đủ phê duyệt | Có; không được giao tiền |
| Đã phê duyệt | Đủ điều kiện nghiệp vụ nhưng chưa giao nhận tiền | Có thể, nếu chưa vượt điểm chốt và quy trình cho phép |
| Đang chuẩn bị tiền | Giao dịch viên đang lấy/đếm tiền | Có; phải kiểm soát số tiền đã chuẩn bị |
| Chờ giao nhận | Tiền đã chuẩn bị hoặc khách hàng đã xuất trình tiền nhưng chưa hoàn tất bàn giao | Có thể, nhưng phải xác định tiền đang thuộc quyền kiểm soát của ai |
| Đã nhận tiền mặt | Ngân hàng đã nhận tiền từ khách hàng | Không hủy như chưa nhận; cần hoàn trả tiền hoặc xử lý tiền chờ |
| Đã giao tiền mặt | Khách hàng đã nhận tiền từ ngân hàng | Không hủy như chưa giao; cần thu hồi tiền nếu hoàn tác |
| Đã ghi sổ | Bút toán tài khoản đã được hạch toán | Cần bút toán đảo/điều chỉnh nếu sửa kết quả |
| Đã hoàn tất | Tiền mặt và hạch toán đã khớp, chứng từ được phát hành | Chỉ xử lý qua quy trình hoàn tác/điều chỉnh riêng |
| Chưa rõ kết quả | Chưa xác định được giao nhận hoặc ghi sổ đã hoàn tất hay chưa | Không retry hoặc đảo mù; phải tra cứu và đối soát |
| Đã hủy trước giao nhận | Yêu cầu dừng khi chưa hoàn tất chuyển giao tiền | Kết thúc luồng hủy; lưu dấu vết |
| Đã hoàn tác | Giao dịch gốc đã được điều chỉnh bằng nghiệp vụ riêng | Kết thúc khi tiền, bút toán và chứng từ đã khớp |

Không chuyển trạng thái “đã giao tiền” chỉ vì giao dịch viên đã in phiếu hoặc nhấn nút xác nhận. Cần có sự kiện bàn giao thực tế và bằng chứng theo quy trình.

## 4. Hủy giao dịch trước khi giao nhận tiền

### 4.1. Điều kiện hủy

Giao dịch có thể được hủy theo luồng trước giao nhận khi:

- Tiền mặt chưa được bàn giao cho bên nhận theo định nghĩa nghiệp vụ.
- Giao dịch chưa hoàn tất theo điểm chốt đã quy định.
- Người yêu cầu hủy có quyền hoặc việc hủy được người có thẩm quyền chấp thuận.
- Không có quyết định pháp lý hoặc quy tắc sản phẩm cấm hủy.
- Nếu đã tạo giữ chỗ hoặc ghi sổ, có cơ chế giải phóng/đảo tương ứng.
- Tiền đã chuẩn bị hoặc đã nhận nhưng chưa bàn giao được kiểm kê và trả về đúng bên.

Khách hàng có thể đổi ý, nhập sai số tiền, chọn nhầm tài khoản hoặc phát hiện chứng từ chưa đúng. Giao dịch viên cũng có thể dừng lệnh khi phát hiện chữ ký không hợp lệ, số tiền không khớp hoặc điều kiện sản phẩm chưa đạt. Mọi lý do phải được lưu theo mã phù hợp.

### 4.2. Hủy lệnh rút tiền trước khi giao tiền

Ví dụ khách hàng yêu cầu rút 30.000.000 đồng:

1. Ngân hàng xác thực khách hàng, kiểm tra tài khoản và số dư khả dụng.
2. Giao dịch được phê duyệt và ngân hàng giữ chỗ 30.000.000 đồng.
3. Giao dịch viên chuẩn bị và đếm tiền, nhưng chưa trao cho khách hàng.
4. Khách hàng yêu cầu hủy.
5. Giao dịch viên dừng giao nhận, kiểm đếm lại tiền và đưa toàn bộ tiền về quỹ theo quy trình.
6. Ngân hàng hủy lệnh, giải phóng khoản giữ chỗ và trả trạng thái cuối.

Nếu chưa ghi sổ, số dư sổ cái không thay đổi; số dư khả dụng tăng lại 30.000.000 đồng sau khi giữ chỗ được giải phóng. Nếu ngân hàng đã ghi nợ tài khoản trước khi giao tiền, phải ghi bút toán đảo để khôi phục số dư khách hàng, vì tiền chưa rời khỏi quỹ ngân hàng.

Bút toán rút tiền gốc:

~~~text
Nợ  Tiền gửi khách hàng - tài khoản rút
Có  Tiền mặt tại quỹ giao dịch viên
~~~

Nếu đã ghi sổ nhưng chưa giao tiền, bút toán đảo:

~~~text
Nợ  Tiền mặt tại quỹ giao dịch viên
Có  Tiền gửi khách hàng - tài khoản rút
~~~

Sau khi đảo, phải xác nhận tiền thực tế vẫn nằm trong quỹ giao dịch viên và số dư tài khoản khách hàng đã được khôi phục đúng. Không chỉ đổi trạng thái lệnh thành “đã hủy” mà bỏ qua bút toán đã phát sinh.

### 4.3. Hủy yêu cầu nộp tiền trước khi ngân hàng nhận tiền

Khách hàng tạo phiếu nộp 15.000.000 đồng nhưng chưa đưa tiền cho giao dịch viên. Khách hàng đổi ý hoặc phát hiện sai số tài khoản.

Giao dịch viên hủy yêu cầu, không ghi có tài khoản, không ghi nhận tiền mặt vào quỹ và không tạo bút toán tiền. Nếu có giữ chỗ hoặc mã giao dịch chờ, phải giải phóng hoặc đóng trạng thái theo quy trình.

Nếu khách hàng đã đưa tiền qua quầy nhưng giao dịch viên chưa xác nhận nhận tiền, phải xác định tiền đang ở đâu và ai đang kiểm soát. Nếu tiền đã được giao dịch viên tiếp nhận và kiểm đếm, đây không còn là trường hợp “chưa nhận tiền”; phải xử lý như khoản tiền ngân hàng đang giữ và trả lại có xác nhận.

### 4.4. Hủy sau khi khách hàng đã xuất trình tiền nhưng chưa bàn giao hoàn tất

Khách hàng có thể đặt tiền trên quầy, giao dịch viên đang kiểm đếm, hoặc hai bên phát hiện số tiền khai báo không khớp. Cần xác định thời điểm ngân hàng chấp nhận quyền kiểm soát tiền:

- Nếu khách hàng vẫn giữ tiền hoặc giao dịch viên chưa nhận quyền kiểm soát theo quy trình, dừng giao dịch và trả tiền ngay tại quầy; không ghi nhận nộp tiền.
- Nếu giao dịch viên đã nhận tiền và đưa vào phạm vi kiểm soát của quỹ, phải ghi nhận việc nhận tiền theo quy trình. Nếu hủy trước khi ghi có tài khoản, cần trả lại đúng số tiền đã xác nhận và lưu chứng từ trả tiền.
- Nếu số tiền kiểm đếm khác số tiền khai báo, yêu cầu khách hàng xác nhận số tiền thực tế hoặc từ chối giao dịch; không tự sửa số tiền rồi tiếp tục mà không có xác nhận.

Nếu tiền đã vào quỹ nhưng chưa được hạch toán vào tài khoản khách hàng, ngân hàng vẫn phải theo dõi trách nhiệm giữ tiền. Tùy mô hình kế toán, khoản tiền có thể được ghi nhận trong sổ theo dõi tiền nhận chờ xử lý hoặc tài khoản tạm giữ phù hợp. Không để tiền mặt thực tế trong quỹ mà không có chứng từ hoặc dấu vết giao nhận.

### 4.5. Kết quả của hủy trước giao nhận

Sau khi hủy, cần xác nhận:

- Tiền chưa được giao cho bên nhận hoặc đã được trả về đúng bên.
- Số tiền chuẩn bị/nhận vào quỹ đã được kiểm kê.
- Không còn giữ chỗ của giao dịch đã hủy.
- Không còn bút toán chưa được đảo hoặc khoản tạm giữ chưa được xử lý.
- Số dư sổ cái và số dư khả dụng đúng.
- Biên nhận, phiếu giao dịch và nhật ký thể hiện trạng thái hủy.
- Lý do hủy, người yêu cầu, người thực hiện và người phê duyệt được lưu.

## 5. Hoàn tác sau khi đã giao nhận tiền

### 5.1. Điều kiện hoàn tác

Hoàn tác là nghiệp vụ điều chỉnh một giao dịch đã được thực hiện. Trước khi hoàn tác, ngân hàng phải xác định:

- Giao dịch gốc có thực sự hoàn tất không?
- Tiền mặt đã được giao cho ai và ai đang kiểm soát hiện tại?
- Tiền có được trả lại đầy đủ không, hay chỉ trả một phần?
- Có căn cứ hợp đồng, yêu cầu khách hàng hoặc quyết định có thẩm quyền để hoàn tác không?
- Giao dịch gốc đã ghi sổ ở tài khoản khách hàng và tài khoản quỹ chưa?
- Có phí, thuế, lãi hoặc giao dịch liên quan cần điều chỉnh không?
- Ai có quyền phê duyệt hoàn tác và mức giá trị nào cần kiểm soát tăng cường?

Không dùng hoàn tác để xóa một giao dịch tiền mặt đã xảy ra. Giao dịch gốc vẫn phải được giữ trong lịch sử; bút toán hoàn tác là một giao dịch mới có liên kết với giao dịch gốc.

### 5.2. Hoàn tác giao dịch nộp tiền đã nhận và đã ghi có

Khách hàng đã nộp 20.000.000 đồng. Ngân hàng đã nhận tiền và ghi có vào tài khoản khách hàng. Sau đó phát hiện giao dịch được ghi nhầm tài khoản hoặc khách hàng yêu cầu trả lại tiền theo điều kiện được chấp thuận.

Bút toán nộp tiền gốc:

~~~text
Nợ  Tiền mặt tại quỹ giao dịch viên       20.000.000
Có  Tiền gửi khách hàng                   20.000.000
~~~

Nếu ngân hàng hoàn tác bằng cách trả lại đủ 20.000.000 đồng tiền mặt cho người nộp và có căn cứ hợp lệ, bút toán đảo minh họa:

~~~text
Nợ  Tiền gửi khách hàng                   20.000.000
Có  Tiền mặt tại quỹ giao dịch viên       20.000.000
~~~

Trình tự phải bảo đảm ngân hàng thực tế trả tiền và tài khoản khách hàng bị ghi nợ theo cùng quyết định. Nếu khách hàng đã sử dụng một phần số tiền đã ghi có, không được ghi nợ làm số dư âm trái điều kiện. Phải xác định số dư khả dụng, khoản đã sử dụng và phương án thu hồi hoặc xử lý công nợ theo thẩm quyền.

Nếu giao dịch nộp tiền được ghi nhầm vào tài khoản người khác, việc điều chỉnh không phải lúc nào cũng là trả tiền mặt cho người nộp. Có thể cần bút toán chuyển điều chỉnh giữa các tài khoản, thu hồi tiền theo quy trình và thông báo cho các bên theo quy định bảo mật. Không tự ý ghi nợ tài khoản nhận nếu không có căn cứ, nhất là khi tiền đã được người nhận sử dụng.

### 5.3. Hoàn tác giao dịch rút tiền đã giao cho khách hàng

Khách hàng đã nhận 10.000.000 đồng tiền mặt và ngân hàng đã ghi nợ tài khoản. Sau đó hai bên thống nhất hoàn tác vì giao dịch được thực hiện sai số tiền hoặc khách hàng trả lại toàn bộ tiền.

Bút toán rút tiền gốc:

~~~text
Nợ  Tiền gửi khách hàng                   10.000.000
Có  Tiền mặt tại quỹ giao dịch viên       10.000.000
~~~

Khi ngân hàng thực tế nhận lại đủ tiền và phê duyệt hoàn tác:

~~~text
Nợ  Tiền mặt tại quỹ giao dịch viên       10.000.000
Có  Tiền gửi khách hàng                   10.000.000
~~~

Giao dịch viên phải kiểm đếm tiền trả lại, xác nhận loại tiền và số tiền, lập chứng từ nhận lại và liên kết với lệnh rút gốc. Nếu khách hàng không trả lại tiền, ngân hàng không được ghi có tài khoản khách hàng như thể tiền đã quay về quỹ. Khi đó cần xử lý khiếu nại, yêu cầu thu hồi hoặc khoản phải thu theo căn cứ và thẩm quyền.

### 5.4. Hoàn tác một phần

Nếu khách hàng chỉ trả lại một phần tiền, ngân hàng không được đảo toàn bộ giao dịch gốc. Ví dụ khách hàng đã rút 10.000.000 đồng, trả lại 4.000.000 đồng:

- Giao dịch rút gốc vẫn ghi nợ 10.000.000 đồng.
- Giao dịch nhận lại tiền ghi nhận 4.000.000 đồng.
- Phần hoàn tác/điều chỉnh tài khoản chỉ là 4.000.000 đồng nếu được phê duyệt.
- Phần 6.000.000 đồng còn lại tiếp tục là giao dịch rút đã thực hiện.

Mỗi phần hoàn phải có mã tham chiếu riêng, liên kết giao dịch gốc và ghi rõ số tiền đã hoàn, số tiền còn hiệu lực. Không cho phép tổng các lần hoàn vượt số tiền gốc được phép hoàn.

### 5.5. Không có tiền mặt quay lại

Nếu tiền đã giao cho khách hàng hoặc người nộp đã giao tiền cho ngân hàng nhưng tiền không được trả lại, ngân hàng không được ghi nhận hoàn tác vật lý như thể đã có tiền quay về.

Tùy tình huống, có thể cần:

- Giữ nguyên giao dịch gốc và mở hồ sơ tra soát.
- Yêu cầu bên nhận hoàn trả theo thỏa thuận hoặc căn cứ pháp lý.
- Ghi nhận khoản phải thu hoặc khoản chờ xử lý theo chính sách kế toán nếu đã có quyết định.
- Thực hiện bút toán điều chỉnh khi đủ căn cứ, không giả lập giao nhận tiền mặt.
- Báo cáo sự cố thiếu quỹ hoặc sai lệch tiền mặt nếu tiền thực tế không khớp.

## 6. Bút toán và đối chiếu quỹ giao dịch viên

Giao dịch tiền mặt tác động đồng thời đến tiền gửi khách hàng và tiền mặt tại quỹ. Khi hủy hoặc hoàn tác, cần bảo đảm cả hai phía khớp.

### 6.1. Bút toán nộp tiền

Khi ngân hàng nhận tiền và ghi có tài khoản khách hàng:

~~~text
Nợ  Tiền mặt tại quỹ giao dịch viên
Có  Tiền gửi khách hàng
~~~

Số dư tiền gửi khách hàng tăng; tiền mặt tại quỹ giao dịch viên tăng. Nếu thu phí nộp tiền theo biểu phí, khoản phí là bút toán riêng, phải xác định người chịu phí và tài khoản thu phí.

### 6.2. Bút toán rút tiền

Khi ngân hàng giao tiền và ghi nợ tài khoản khách hàng:

~~~text
Nợ  Tiền gửi khách hàng
Có  Tiền mặt tại quỹ giao dịch viên
~~~

Số dư tiền gửi khách hàng giảm; tiền mặt tại quỹ giao dịch viên giảm. Nếu lệnh đã giữ chỗ trước khi giao tiền, khi ghi sổ phải tất toán giữ chỗ tương ứng để không làm giảm số dư khả dụng lần thứ hai.

### 6.3. Hủy trước giao nhận khi đã có giữ chỗ

Giữ chỗ chưa phải là bút toán ghi nợ tiền gửi. Khi hủy lệnh rút trước khi giao tiền, ngân hàng giải phóng giữ chỗ. Số dư sổ cái không đổi; số dư khả dụng tăng đúng số tiền giữ được giải phóng.

Ví dụ tài khoản có số dư sổ cái 50.000.000 đồng, giữ chỗ rút tiền 15.000.000 đồng. Trước khi hủy, số dư khả dụng là 35.000.000 đồng. Khi hủy hợp lệ và giải phóng giữ chỗ, số dư khả dụng trở lại 50.000.000 đồng; không ghi có thêm 15.000.000 đồng vào sổ cái.

### 6.4. Hủy trước giao nhận khi đã ghi sổ

Nếu tài khoản đã bị ghi nợ nhưng tiền chưa rời khỏi quỹ, ngân hàng phải đảo bút toán ghi nợ và xác nhận tiền vẫn nằm trong quỹ. Việc đảo không phải hoàn tiền mặt cho khách hàng vì khách hàng chưa nhận tiền; đó là sửa trạng thái tài chính của lệnh đã ghi sổ nhưng chưa thực hiện giao nhận.

### 6.5. Hoàn tác sau giao nhận

Sau giao nhận, bút toán đảo phải đi cùng dòng tiền mặt thực tế quay lại. Nếu chỉ đảo tài khoản khách hàng mà không có tiền mặt nhận lại, quỹ sẽ thiếu hoặc thừa so với sổ. Nếu chỉ nhận tiền mặt nhưng không ghi nhận bút toán/biên nhận, số dư quỹ sẽ không giải thích được.

### 6.6. Đối chiếu quỹ

Cuối ca hoặc cuối ngày, giao dịch viên phải đối chiếu:

~~~text
Tiền mặt thực tế cuối ca
= Tiền mặt đầu ca
  + tổng tiền nộp đã nhận
  + tiền rút khách hàng trả lại
  + tiền nhận từ/điều chuyển quỹ khác
  - tổng tiền rút đã giao khách hàng
  - tiền giao/điều chuyển sang quỹ khác
  - các khoản chi quỹ hợp lệ khác
~~~

Số tiền thực tế phải khớp với số dư quỹ trên sổ và các chứng từ tiền mặt. Các giao dịch hủy trước giao nhận không được tính như tiền đã giao cho khách hàng hoặc đã nhận từ khách hàng, trừ khi tiền đã thực sự chuyển quyền kiểm soát và được ghi nhận theo quy trình.

## 7. Quyền phê duyệt và kiểm soát khi hủy/hoàn tác

Không phải mọi yêu cầu hủy hoặc hoàn tác đều do giao dịch viên tự quyết định. Ngân hàng cần quy định thẩm quyền theo giá trị, loại giao dịch, nguyên nhân và trạng thái.

### 7.1. Hủy trước giao nhận

Có thể cho phép giao dịch viên hủy một giao dịch chưa giao nhận nếu:

- Người yêu cầu có quyền.
- Giao dịch chưa vượt điểm chốt.
- Số tiền nằm trong ngưỡng được phép tự hủy.
- Không có cảnh báo hoặc quyết định hạn chế cần cấp duyệt.
- Tiền chuẩn bị hoặc tiền khách hàng đã đưa được kiểm đếm và xử lý đúng.

Một số trường hợp vẫn cần người kiểm soát hoặc quản lý quầy phê duyệt, ví dụ giao dịch đã được phê duyệt ở cấp cao, giao dịch giá trị lớn, tài khoản doanh nghiệp có đồng ký hoặc yêu cầu hủy sau khi đã ghi sổ.

### 7.2. Hoàn tác sau giao nhận

Hoàn tác thường cần kiểm soát chặt hơn vì giao dịch đã tác động đến tiền mặt và tài khoản. Hồ sơ phê duyệt cần có:

- Mã giao dịch gốc.
- Lý do và căn cứ hoàn tác.
- Số tiền cần hoàn toàn bộ hoặc một phần.
- Xác nhận tiền mặt đã nhận lại hoặc căn cứ khác cho phép điều chỉnh.
- Tình trạng số dư tài khoản khách hàng.
- Bút toán gốc và bút toán dự kiến đảo.
- Người đề nghị, người kiểm đếm, người phê duyệt và người ghi sổ.
- Ảnh hưởng phí, thuế, lãi hoặc giao dịch liên quan.

Với giao dịch tiền mặt giá trị lớn hoặc hoàn tác sau khi kết thúc ca, nên áp dụng nguyên tắc người đề nghị và người phê duyệt độc lập theo chính sách. Không dùng cùng một tài khoản người dùng để vừa tạo yêu cầu, vừa phê duyệt và tự xác nhận tiền đã quay về quỹ nếu quy định yêu cầu phân tách.

### 7.3. Lý do và mã nghiệp vụ

Ngân hàng nên chuẩn hóa mã lý do:

- Khách hàng đổi ý trước giao nhận.
- Nhập sai tài khoản hoặc số tiền trước giao nhận.
- Thiếu điều kiện xác thực/phê duyệt.
- Không đủ tiền mặt hoặc sai mệnh giá khi chuẩn bị.
- Giao dịch viên phát hiện sai sót trước giao nhận.
- Hoàn tác do ghi nhầm tài khoản.
- Hoàn tác do sai số tiền.
- Khách hàng trả lại tiền theo thỏa thuận.
- Điều chỉnh một phần.
- Xử lý sai lệch quỹ hoặc sự cố vận hành.

Mã lý do phải đi cùng mô tả và bằng chứng. Không sử dụng lý do “khác” cho hầu hết giao dịch vì sẽ làm giảm khả năng phân tích lỗi và kiểm soát gian lận.

## 8. Ngoại lệ theo giao dịch nộp tiền và rút tiền

### 8.1. Nộp tiền mặt

| Tình huống | Xử lý |
|---|---|
| Khách hàng đổi ý trước khi đưa tiền | Hủy phiếu, không nhận tiền, không ghi có |
| Tiền đã đưa nhưng giao dịch viên chưa nhận quyền kiểm soát | Dừng, trả lại tiền và xác nhận tại quầy |
| Ngân hàng đã nhận tiền nhưng chưa ghi có | Ghi nhận tiền đang được kiểm soát; nếu hủy, trả lại đúng số đã kiểm đếm và lưu chứng từ |
| Đã ghi có nhưng khách hàng yêu cầu trả lại tiền | Kiểm tra căn cứ, nhận lại tiền hoặc xử lý theo quy trình hoàn tác; ghi bút toán đảo nếu đủ điều kiện |
| Ghi nhầm tài khoản người nhận | Tra soát và xử lý điều chỉnh theo thẩm quyền; không tự ý ghi nợ tài khoản nhận nếu thiếu căn cứ |
| Tiền kiểm đếm thiếu/thừa so với khai báo | Thông báo khách hàng, xác nhận số tiền thực nhận hoặc trả lại; không tự sửa số tiền |
| Phát hiện tiền nghi giả | Xử lý theo quy định nhận biết và quản lý tiền nghi giả; lập biên bản và không coi là khoản nộp hợp lệ thông thường |
| Giao dịch viên đã nhận tiền nhưng hệ thống lỗi | Theo dõi tiền trong quỹ/chờ xử lý; không để mất dấu vết hoặc yêu cầu khách hàng nộp lại |

### 8.2. Rút tiền mặt

| Tình huống | Xử lý |
|---|---|
| Khách hàng đổi ý trước khi giao tiền | Hủy lệnh, thu hồi tiền đã chuẩn bị, giải phóng giữ chỗ |
| Đã ghi nợ nhưng chưa giao tiền | Đảo bút toán, xác nhận tiền vẫn ở quỹ và khôi phục số dư khách hàng |
| Tiền đã đặt trên quầy nhưng khách hàng chưa nhận | Thu hồi, kiểm đếm lại và xử lý như chưa giao nhận |
| Khách hàng đã nhận đủ tiền | Giao dịch đã thực hiện; không hủy như chưa giao |
| Khách hàng trả lại toàn bộ tiền | Nhận lại, kiểm đếm, phê duyệt và ghi bút toán hoàn tác liên kết |
| Khách hàng trả lại một phần | Ghi nhận số tiền thực nhận lại và điều chỉnh đúng phần được duyệt |
| Khách hàng khẳng định chưa nhận tiền nhưng giao dịch viên xác nhận đã giao | Tạm dừng kết luận, bảo toàn chứng từ, camera/nhật ký theo quy định và chuyển tra soát |
| Hệ thống timeout sau khi giao tiền | Không giao lại tiền; tra cứu giao dịch và đối chiếu quỹ trước khi xác định trạng thái |
| Giao dịch viên đếm thiếu tiền trước bàn giao | Đếm lại và điều chỉnh trước khi khách hàng nhận; nếu đã giao, xử lý khiếu nại/điều chỉnh có chứng cứ |

### 8.3. Tiền không đủ, sai mệnh giá hoặc nghi giả

Nếu giao dịch viên không chuẩn bị được đúng số tiền hoặc mệnh giá, phải thông báo khách hàng và xin xác nhận thay đổi nếu có thể thực hiện. Nếu khách hàng không đồng ý, hủy trước giao nhận và giải phóng giữ chỗ.

Với nộp tiền, nếu kiểm đếm phát hiện tiền nghi giả hoặc không đủ điều kiện nhận, phải xử lý theo quy định riêng về tiền nghi giả/tiền không đủ tiêu chuẩn lưu thông. Không tự ghi có đủ số tiền khách hàng khai báo khi ngân hàng chưa nhận được tiền hợp lệ.

## 9. Phân biệt hủy giao dịch, hoàn tác và điều chỉnh sai lệch

Ba nghiệp vụ này cần được phân biệt để tránh làm sai lịch sử:

| Nghiệp vụ | Khi dùng | Tác động |
|---|---|---|
| Hủy giao dịch | Yêu cầu chưa hoàn tất giao nhận tiền và chưa được thực hiện theo điểm chốt | Dừng yêu cầu, giải phóng giữ chỗ; nếu đã ghi sổ nhưng chưa giao nhận thì phải đảo phần đã ghi |
| Hoàn tác giao dịch | Giao nhận tiền đã xảy ra hoặc giao dịch đã hoàn tất, sau đó có căn cứ trả lại/đảo kết quả | Ghi giao dịch điều chỉnh mới, liên kết giao dịch gốc và xác nhận dòng tiền quay lại |
| Điều chỉnh sai lệch | Số tiền, tài khoản, mệnh giá hoặc bút toán ghi nhận sai nhưng không nhất thiết có việc hoàn lại toàn bộ tiền | Ghi nhận bút toán điều chỉnh theo căn cứ và số tiền chênh lệch |

Ví dụ:

- Khách hàng chưa nhận tiền rút và yêu cầu dừng: hủy trước giao nhận.
- Khách hàng đã nhận tiền rồi trả lại đủ: hoàn tác sau giao nhận.
- Khách hàng đã nhận 10 triệu nhưng ngân hàng chỉ ghi nợ 9 triệu do sai sót: cần điều chỉnh sai lệch 1 triệu theo quy trình, không giả lập rằng khách hàng trả lại 10 triệu.

Không dùng một mã “cancel” chung cho cả ba loại. Báo cáo quản trị và đối soát cần phân biệt được giao dịch hủy, giao dịch hoàn tác, giao dịch điều chỉnh và lý do tương ứng.

## 10. Gửi lại yêu cầu và hai giao dịch tiền mặt hợp lệ

Giao dịch tiền mặt cũng có thể gặp trường hợp kênh gửi lại yêu cầu do mất phản hồi. Ngân hàng phải phân biệt một yêu cầu được gửi lại với hai yêu cầu riêng do khách hàng chủ động thực hiện.

### 10.1. Một giao dịch bị gửi lại

Khách hàng yêu cầu rút 5.000.000 đồng. Giao dịch viên đã giao tiền và hệ thống đã ghi sổ, nhưng màn hình quầy bị timeout trước khi nhận phản hồi cuối. Kênh gửi lại cùng mã tham chiếu.

Đây vẫn là một giao dịch. Giao dịch viên phải tra cứu trạng thái gốc, đối chiếu số tiền đã giao và quỹ, sau đó trả kết quả ban đầu. Không chuẩn bị hoặc giao thêm 5.000.000 đồng; không ghi nợ tài khoản lần thứ hai.

Nếu chưa xác định được tiền đã giao hay chưa, phải giữ trạng thái chưa rõ kết quả và kiểm tra nhật ký, chứng từ, quỹ và bằng chứng bàn giao. Không gửi lại lệnh thanh toán như một giao dịch mới.

### 10.2. Hai giao dịch hợp lệ

Khách hàng có số dư khả dụng 20.000.000 đồng và chủ động yêu cầu hai lần rút riêng:

- Lệnh A: rút 5.000.000 đồng, mã tham chiếu A.
- Lệnh B: rút 7.000.000 đồng, mã tham chiếu B.

Hai yêu cầu có mã riêng, được xác thực và phê duyệt riêng. Nếu cả hai đáp ứng số dư, hạn mức rút tiền, điều kiện tiền mặt và quyền giao dịch, ngân hàng thực hiện cả hai. Tổng ghi nợ là 12.000.000 đồng; số dư khả dụng còn 8.000.000 đồng, giả sử không có khoản giữ hoặc phí khác.

Không gộp hai lệnh vì cùng khách hàng, cùng tài khoản hoặc cùng mệnh giá. Ngược lại, không được xử lý cùng mã lệnh hai lần chỉ vì màn hình gửi lại thông điệp.

### 10.3. Hai lệnh độc lập cạnh tranh cùng số dư

Nếu số dư khả dụng là 10.000.000 đồng và hai lệnh rút riêng mỗi lệnh 7.000.000 đồng đến gần như đồng thời, ngân hàng không được cùng chấp nhận dựa trên một số dư cũ. Lệnh đầu được giữ chỗ hoặc ghi nợ sẽ làm số dư khả dụng còn 3.000.000 đồng; lệnh thứ hai bị từ chối do không đủ tiền, trừ khi có thấu chi hợp lệ và giao dịch được phép sử dụng.

Với tiền mặt tại quầy, còn phải kiểm tra tiền mặt sẵn có trong quỹ và giới hạn chi của giao dịch viên. Số dư khách hàng đủ không có nghĩa quầy có đủ tiền mặt để giao ngay.

## 11. Giao dịch chưa rõ kết quả và đối soát tiền mặt

### 11.1. Những trường hợp chưa rõ

Giao dịch có thể chưa rõ kết quả khi:

- Hệ thống bị timeout sau khi giao dịch viên đã nhận tiền nộp.
- Giao dịch viên đã trao tiền rút nhưng hệ thống chưa trả xác nhận.
- Bút toán đã ghi nhưng biên nhận chưa in được.
- Biên nhận đã in nhưng trạng thái ghi sổ chưa được xác nhận.
- Tiền đã đếm nhưng chưa rõ đã bàn giao hay khách hàng còn giữ.
- Giao dịch bị gián đoạn giữa quầy và bộ phận quỹ.

Không suy ra trạng thái giao nhận từ việc in biên nhận hoặc phản hồi của màn hình. Cần tra cứu theo mã giao dịch, nhật ký giao dịch viên, chứng từ, số dư quỹ và bằng chứng giao nhận được phép sử dụng.

### 11.2. Luồng tra soát

1. Giữ nguyên mã tham chiếu của giao dịch gốc.
2. Xác định giao dịch là nộp hay rút, số tiền khai báo và số tiền thực tế.
3. Kiểm tra trạng thái ghi sổ, giữ chỗ và mã bút toán.
4. Kiểm tra sự kiện giao nhận tiền: người giao, người nhận, thời điểm, số tiền và xác nhận.
5. Đối chiếu tiền mặt tại quỹ giao dịch viên và chứng từ liên quan.
6. Nếu giao dịch đã hoàn tất, trả kết quả gốc và không tạo lần giao nhận hoặc bút toán mới.
7. Nếu chưa giao nhận và chưa ghi sổ, hủy theo quy trình và giải phóng khoản giữ nếu có.
8. Nếu giao nhận đã xảy ra nhưng chưa ghi sổ, ghi nhận ngoại lệ tiền mặt và hoàn tất hạch toán hoặc điều chỉnh theo thẩm quyền.
9. Nếu chưa thể xác định, giữ trạng thái chờ tra soát; không hủy mù, không giao tiền lần hai và không ghi bút toán đảo khi chưa có căn cứ.
10. Khi có kết luận, cập nhật trạng thái, số dư, quỹ và thông báo cho khách hàng.

### 11.3. Đối soát cuối ca/cuối ngày

Đối soát cần so khớp ít nhất:

- Mã giao dịch và mã tham chiếu.
- Tài khoản khách hàng, CIF và người thực hiện.
- Loại giao dịch: nộp hay rút.
- Số tiền khai báo, số tiền kiểm đếm và số tiền ghi sổ.
- Thời điểm nhận tiền hoặc giao tiền.
- Trạng thái giữ chỗ, ghi nợ/ghi có và bút toán.
- Số dư tài khoản khách hàng.
- Số dư quỹ đầu ca, tiền nộp, tiền rút, tiền hoàn nhận lại và số dư quỹ cuối ca.
- Chứng từ, chữ ký hoặc xác nhận bàn giao.
- Mã hủy, mã hoàn tác hoặc mã điều chỉnh nếu có.

Các ngoại lệ cần theo dõi:

- Tài khoản đã ghi có nhưng quỹ không có tiền nhận tương ứng.
- Quỹ đã nhận tiền nhưng tài khoản chưa ghi có và không có trạng thái chờ hợp lệ.
- Tài khoản đã ghi nợ nhưng tiền rút chưa giao.
- Tiền rút đã giao nhưng không có bút toán hoặc chứng từ.
- Giao dịch đã hủy nhưng khoản giữ chưa giải phóng.
- Giao dịch đã hoàn tác nhưng tiền chưa quay về quỹ.
- Một mã giao dịch có hai lần ghi nợ hoặc hai lần giao nhận.
- Số tiền hoàn tác lớn hơn số tiền gốc.
- Tiền thực tế cuối ca lệch với sổ quỹ.

Mỗi ngoại lệ cần có số tiền, mã giao dịch, tài khoản, giao dịch viên, thời điểm, nguyên nhân sơ bộ, người phụ trách và thời hạn xử lý. Không sửa trực tiếp số dư hoặc xóa chứng từ để làm khớp.

## 12. Độ trễ và tính đúng trong giờ cao điểm

Giao dịch tiền mặt thường có áp lực phục vụ tại quầy, nhưng tốc độ không được làm mất kiểm soát việc giao nhận và ghi sổ. Ngân hàng cần đo riêng các bước:

- Tra cứu tài khoản, quyền và số dư khả dụng.
- Xác thực, kiểm tra hạn mức và phê duyệt.
- Chuẩn bị, kiểm đếm và xác nhận tiền.
- Ghi sổ và phát hành chứng từ.
- Hủy trước giao nhận hoặc hoàn tác sau giao nhận.
- Tra cứu giao dịch chưa rõ và đối soát quỹ.

Theo dõi p50, p95, p99, tỷ lệ timeout, tỷ lệ giao dịch chờ xử lý và thời gian đối soát theo chi nhánh, quầy, loại giao dịch và khung giờ. Mục tiêu cụ thể do ngân hàng xác lập theo SLA và năng lực quầy. Ví dụ minh họa: p95 tra cứu tài khoản dưới 1 giây, p95 ghi nhận giao dịch tiền mặt dưới 3 giây sau khi hoàn tất kiểm đếm và phê duyệt; đây không phải chuẩn chung cho mọi ngân hàng.

Trong tải cao phải bảo đảm:

- Mỗi yêu cầu chỉ tạo một lần giao nhận tiền và một hiệu ứng ghi sổ tương ứng.
- Hai lệnh độc lập phải cạnh tranh trên số dư khả dụng mới nhất.
- Không giao tiền khi thiếu xác thực hoặc phê duyệt.
- Không ghi có tiền nộp khi ngân hàng chưa nhận và xác nhận tiền.
- Không ghi nhận hoàn tác khi tiền chưa được trả lại hoặc thu hồi theo căn cứ.
- Không giải phóng giữ chỗ chỉ vì timeout.
- Tiền mặt tại quỹ và sổ cái phải đối chiếu được theo từng giao dịch.
- Giao dịch viên không được tự xác nhận một khoản tiền đã giao nếu thực tế vẫn nằm trong quỹ.

## 13. Ví dụ nghiệp vụ tổng hợp

### 13.1. Rút tiền hủy trước khi giao

Anh Nam yêu cầu rút 12.000.000 đồng từ tài khoản có số dư khả dụng 20.000.000 đồng. Ngân hàng phê duyệt và giữ chỗ 12.000.000 đồng. Giao dịch viên đếm tiền nhưng khách hàng phát hiện chọn nhầm tài khoản và yêu cầu dừng trước khi nhận tiền.

Giao dịch viên thu hồi tiền đã chuẩn bị về quỹ, kiểm đếm lại, xác nhận chưa giao tiền và hủy lệnh. Khoản giữ chỗ 12.000.000 đồng được giải phóng. Số dư sổ cái không đổi; số dư khả dụng trở lại 20.000.000 đồng. Nếu lệnh đã ghi nợ trước khi giao, phải đảo bút toán trước khi kết thúc hủy.

### 13.2. Nộp tiền đã nhận nhưng chưa ghi có

Chị Hoa nộp 25.000.000 đồng. Giao dịch viên đã nhận và kiểm đếm đủ tiền, nhưng hệ thống gặp lỗi trước khi ghi có tài khoản. Chị Hoa yêu cầu lấy lại tiền.

Ngân hàng phải xác nhận 25.000.000 đồng vẫn nằm trong quỹ và chưa được sử dụng, lập chứng từ trả lại tiền và yêu cầu chị Hoa xác nhận đã nhận đủ. Nếu đã có ghi nhận tạm thời vào sổ tiền nhận chờ xử lý, phải tất toán hoặc đảo đúng tài khoản tạm giữ. Không được chỉ xóa yêu cầu nộp tiền mà không ghi nhận dòng tiền mặt đã nhận và trả.

### 13.3. Rút tiền đã giao, sau đó hoàn tác

Ông Bình rút 8.000.000 đồng và đã nhận đủ tiền. Sau đó phát hiện giao dịch viên nhập nhầm loại tài khoản theo yêu cầu đã xác minh và hai bên được phép điều chỉnh. Ông Bình trả lại đủ 8.000.000 đồng.

Giao dịch viên lập chứng từ nhận lại tiền, kiểm đếm, liên kết lệnh rút gốc và chuyển phê duyệt hoàn tác. Sau khi được duyệt, ngân hàng ghi nợ tiền mặt tại quỹ và ghi có lại tiền gửi khách hàng theo bút toán đảo. Lệnh rút gốc vẫn được giữ trong lịch sử; khoản hoàn tác có mã riêng.

### 13.4. Hai lệnh rút độc lập và một lần gửi lại

Tài khoản chị Linh có số dư khả dụng 18.000.000 đồng. Chị chủ động tạo hai lệnh rút riêng: lệnh A 5.000.000 đồng và lệnh B 6.000.000 đồng. Hai lệnh có mã riêng, đều được xác thực và quỹ có đủ tiền. Nếu cả hai hoàn tất, tổng ghi nợ là 11.000.000 đồng, số dư khả dụng còn 7.000.000 đồng.

Sau khi lệnh B đã giao tiền và ghi sổ, màn hình quầy bị timeout và gửi lại cùng mã B. Giao dịch viên tra cứu mã gốc, xác nhận tiền đã giao và trả kết quả cũ; không giao thêm 6.000.000 đồng. Nếu chị Linh chủ động tạo lệnh C mới 4.000.000 đồng với mã riêng, đó là giao dịch độc lập và phải kiểm tra số dư 7.000.000 đồng còn lại cùng các điều kiện khác.

## 14. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây dùng để kiểm tra đúng mốc giao nhận, trạng thái giao dịch, số dư khách hàng, số dư quỹ và khả năng đối soát. Giá trị hạn mức, thời gian xử lý và thẩm quyền cụ thể phải theo chính sách đã được phê duyệt.

### 14.1. Hủy trước giao nhận

1. **Hủy lệnh rút trước bàn giao:** Khi khách hàng hủy sau khi tiền đã đếm nhưng chưa nhận, tiền được kiểm đếm lại và trả về quỹ; không ghi nhận là đã giao tiền.
2. **Giải phóng giữ chỗ:** Khi lệnh rút chưa ghi sổ và được hủy, khoản giữ chỗ được giải phóng đúng một lần; số dư sổ cái không đổi.
3. **Đảo ghi nợ chưa giao tiền:** Khi tài khoản đã bị ghi nợ nhưng tiền chưa bàn giao, hệ thống tạo bút toán đảo có liên kết và khôi phục số dư khách hàng.
4. **Hủy yêu cầu nộp chưa nhận tiền:** Khi khách hàng chưa giao tiền cho ngân hàng, lệnh bị hủy mà không ghi có tài khoản hoặc tăng tiền mặt tại quỹ.
5. **Tiền đã nhận nhưng chưa ghi có:** Khi ngân hàng đã nhận tiền nộp nhưng chưa hạch toán, tiền được theo dõi trong quỹ hoặc tài khoản chờ; nếu trả lại phải có chứng từ và xác nhận.
6. **Không sửa số tiền âm thầm:** Khi tiền kiểm đếm khác số khai báo, khách hàng xác nhận số tiền mới hoặc giao dịch bị dừng.
7. **Đúng người có quyền:** Yêu cầu hủy được xác thực theo vai trò và thẩm quyền của khách hàng hoặc người đại diện.

### 14.2. Hoàn tác sau giao nhận

8. **Hoàn tác nộp tiền:** Khi ngân hàng đã nhận tiền và ghi có tài khoản, hoàn tác chỉ được thực hiện sau khi có căn cứ và tiền được trả lại/thu hồi theo quy trình.
9. **Hoàn tác rút tiền:** Khi khách hàng đã nhận tiền, ngân hàng chỉ ghi có lại tài khoản sau khi nhận lại tiền hoặc có căn cứ điều chỉnh được phê duyệt.
10. **Hoàn tác một phần:** Khi chỉ trả lại một phần tiền, số tiền hoàn không vượt phần thực nhận và được ghi nhận riêng.
11. **Không hoàn khống:** Khi tiền chưa quay về quỹ, hệ thống không ghi nhận hoàn tác tiền mặt như đã nhận lại.
12. **Liên kết giao dịch gốc:** Mọi bút toán hoàn tác có mã tham chiếu riêng và liên kết với giao dịch gốc, lý do và người phê duyệt.
13. **Không xóa lịch sử:** Giao dịch gốc vẫn tra cứu được sau khi hoàn tác.
14. **Phí và nghĩa vụ liên quan:** Phí, thuế hoặc lãi được điều chỉnh theo chính sách riêng; không tự hoàn phí chỉ vì giao dịch tiền mặt được đảo.

### 14.3. Bút toán và quỹ

15. **Nộp tiền:** Khi nhận 20.000.000 đồng và ghi có khách hàng, tiền mặt tại quỹ tăng 20.000.000 đồng và tiền gửi khách hàng tăng đúng số tiền.
16. **Rút tiền:** Khi giao 10.000.000 đồng và ghi nợ khách hàng, tiền mặt tại quỹ giảm 10.000.000 đồng và tiền gửi khách hàng giảm đúng số tiền.
17. **Không trừ giữ chỗ hai lần:** Khi khoản giữ được chuyển thành ghi nợ, khoản giữ được tất toán và không tiếp tục làm giảm số dư khả dụng.
18. **Khớp quỹ:** Tiền mặt thực tế cuối ca khớp với số dư quỹ và chứng từ nộp, rút, nhận lại, điều chuyển.
19. **Không bỏ sót tiền chờ:** Tiền đã nhận nhưng chưa ghi có hoặc tiền đã giao nhưng chưa ghi nợ được thể hiện trong danh sách ngoại lệ có người xử lý.
20. **Số dư khả dụng:** Sau hủy, hoàn tác hoặc giải phóng giữ, số dư khả dụng được tính đúng; không tạo số dư dương giả hoặc âm trái hạn mức.

### 14.4. Chống trùng, tải cao và đối soát

21. **Gửi lại cùng lệnh:** Khi cùng mã tham chiếu và nội dung được gửi lại sau timeout, hệ thống trả trạng thái gốc và không giao/nhận tiền hoặc ghi sổ lần thứ hai.
22. **Hai lệnh độc lập:** Hai lệnh có mã riêng, được xác nhận riêng và đủ điều kiện được xử lý độc lập dù cùng tài khoản và cùng số tiền.
23. **Cạnh tranh số dư:** Hai lệnh rút đồng thời không cùng sử dụng một số dư khả dụng cũ để ghi nợ vượt tiền.
24. **Trạng thái chưa rõ:** Khi timeout xảy ra sau khi giao nhận tiền, giao dịch được đưa vào tra soát; không tự động hủy hoặc giao tiền lần nữa.
25. **Độ trễ:** Báo cáo có p50, p95, p99 và tỷ lệ timeout cho tra cứu, phê duyệt, kiểm đếm, ghi sổ, hủy/hoàn tác và đối soát.
26. **Đối soát cuối ca:** Báo cáo phát hiện tiền đã giao nhưng thiếu bút toán, bút toán đã ghi nhưng tiền chưa giao, tiền nhận chưa ghi có và giữ chỗ chưa giải phóng.
27. **Kiểm soát phê duyệt:** Hoàn tác sau giao nhận đáp ứng cấp phê duyệt theo giá trị, nguyên nhân và vai trò.
28. **Dấu vết:** Hệ thống lưu người giao, người nhận, người kiểm đếm, thời điểm, số tiền, mã chứng từ và kết quả bàn giao.
29. **Giới hạn hoàn:** Tổng số tiền hoàn tác không vượt số tiền gốc được phép điều chỉnh.
30. **Khôi phục nhất quán:** Sau khi tra soát, số dư khách hàng, số dư quỹ, trạng thái giao dịch và chứng từ được cập nhật nhất quán, không phát sinh giao nhận hoặc bút toán lặp.

## 15. Nguyên tắc vận hành

Hủy trước giao nhận và hoàn tác sau giao nhận khác nhau ở việc tiền mặt đã chuyển quyền kiểm soát hay chưa. Trước giao nhận, ngân hàng dừng yêu cầu, thu hồi tiền đã chuẩn bị hoặc trả lại tiền chưa chấp nhận, giải phóng giữ chỗ và đảo bút toán nếu đã ghi sổ. Sau giao nhận, ngân hàng phải giữ nguyên lịch sử giao dịch gốc, xác nhận tiền được trả lại/thu hồi và ghi bút toán điều chỉnh riêng.

Mỗi giao dịch cần theo dõi song song mốc giao nhận tiền, mốc ghi sổ, số dư tài khoản khách hàng và số dư quỹ. Một giao dịch đã ghi sổ nhưng chưa giao tiền cần được đảo đúng; một giao dịch đã giao tiền nhưng chưa ghi sổ phải được đưa vào ngoại lệ để hoàn tất hoặc xử lý có kiểm soát. Không dùng timeout hoặc thao tác màn hình làm bằng chứng giao nhận.

Trong mọi trường hợp, cùng một yêu cầu gửi lại không được tạo thêm lần giao nhận hoặc bút toán; hai yêu cầu độc lập vẫn phải được xử lý riêng khi đủ điều kiện. Đối soát cuối ca phải chứng minh được tiền thực tế, sổ quỹ, số dư khách hàng và chứng từ cùng phản ánh một kết quả.
