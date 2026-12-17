# Ghi có tự động và chuyển sang xử lý thủ công

Khi ngân hàng nhận tiền chuyển đến hoặc kiều hối, hệ thống cần xác định đúng khoản tiền, người thụ hưởng, tài khoản nhận, loại tiền và trạng thái thanh toán trước khi ghi Có. Nếu dữ liệu đầy đủ, khớp chắc chắn và mọi điều kiện nghiệp vụ đều đạt, giao dịch có thể được ghi Có tự động. Nếu thiếu thông tin, có dữ liệu mâu thuẫn hoặc cần kiểm tra bổ sung, giao dịch phải chuyển sang hàng đợi xử lý thủ công.

Ghi Có tự động là việc ngân hàng ghi tăng số dư tài khoản người thụ hưởng mà không cần nhân viên xử lý từng lệnh. Xử lý thủ công là việc nhân viên có thẩm quyền kiểm tra hồ sơ, đối chiếu nguồn tiền, xác minh người nhận hoặc quyết định hướng xử lý ngoại lệ. Chuyển sang thủ công không có nghĩa giao dịch thất bại, cũng không có nghĩa nhân viên được phép tự ghi Có chỉ dựa trên suy đoán.

Nguyên tắc quan trọng là chỉ ghi Có tự động khi ngân hàng có đủ căn cứ để xác định đúng người nhận và khoản tiền đã đến trạng thái được phép phân bổ. Nếu tiền đã nhận nhưng chưa thể xác định người thụ hưởng, phải theo dõi ở tài khoản chờ phù hợp và mở vụ việc có người chịu trách nhiệm. Không để tiền mất dấu, không ghi Có nhầm tài khoản và không tạo giao dịch trùng khi thông điệp được gửi lại.

## 1. Các nguồn tiền đến và dữ liệu nhận được

Tiền đến có thể phát sinh từ chuyển tiền trong nước, chuyển tiền quốc tế, kiều hối qua ngân hàng đại lý, công ty chuyển tiền, tổ chức thanh toán hoặc kênh chi trả khác. Mỗi kênh có định dạng thông điệp, mã tham chiếu, quy tắc quyết toán và thời hạn xử lý riêng.

Thông tin ngân hàng nhận có thể bao gồm:

| Nhóm dữ liệu | Trường thường gặp | Mục đích nghiệp vụ |
|---|---|---|
| Nhận diện giao dịch | Mã giao dịch, mã tham chiếu, mã lệnh nguồn, mã phiên/batch | Xác định duy nhất khoản tiền đến và liên kết các thông điệp |
| Ngân hàng gửi/đối tác | Tên tổ chức gửi, mã định tuyến, ngân hàng đại lý, đơn vị chuyển tiền | Xác định nguồn và kênh nhận |
| Người gửi | Họ tên, địa chỉ hoặc thông tin nhận diện theo kênh | Đối chiếu người gửi và hồ sơ giao dịch |
| Người thụ hưởng | Họ tên, số tài khoản/định danh nhận, thông tin liên hệ nếu có | Khớp đúng khách hàng và tài khoản đích |
| Số tiền | Số tiền gốc, loại tiền, phí, số tiền ròng, số tiền quyết toán | Xác định nghĩa vụ và giá trị được phân bổ |
| Nội dung | Mục đích, nội dung chuyển, mã hóa đơn/hợp đồng nếu có | Hỗ trợ xác minh và phân loại |
| Thời gian | Thời điểm gửi, tiếp nhận, quyết toán, ngày giá trị | Xác định thứ tự, kỳ hạch toán và thời hạn xử lý |
| Trạng thái | Đã gửi, đã tiếp nhận, đã chấp nhận, đã quyết toán, trả lại hoặc chờ | Xác định tiền đã đến giai đoạn nào |
| Dữ liệu tuân thủ | Kết quả sàng lọc, cảnh báo, hồ sơ bổ sung theo quy định | Xác định giao dịch có được phép ghi Có hay cần kiểm tra |

Không phải kênh nào cũng cung cấp đầy đủ tất cả trường. Một số trường có thể bị cắt ngắn, mã hóa hoặc không có trong thông điệp ban đầu. Hệ thống phải biết trường nào bắt buộc để tự động ghi Có, trường nào có thể bổ sung từ hồ sơ khách hàng và trường nào thiếu sẽ buộc chuyển xử lý thủ công.

### Phân biệt tiền đã đến với thông điệp đã đến

Một thông điệp chuyển tiền có thể được ngân hàng hoặc hệ thống trung gian tiếp nhận trước khi nghĩa vụ thanh toán được quyết toán. Vì vậy cần phân biệt:

- Thông điệp đến: ngân hàng nhận được dữ liệu giao dịch.
- Lệnh được chấp nhận: thông điệp vượt qua bước kiểm tra nhất định.
- Tiền/quyền đòi tiền đã được nhận: ngân hàng có căn cứ hạch toán theo cơ chế thanh toán.
- Đã quyết toán: nghĩa vụ giữa các tổ chức được hoàn tất theo quy tắc của kênh.
- Đã ghi Có người thụ hưởng: tài khoản khách hàng được ghi tăng.
- Tiền khả dụng: người thụ hưởng được phép sử dụng sau khi xét hạn chế.

Điều kiện ghi Có phụ thuộc từng kênh. Có kênh cho phép ngân hàng nhận ghi Có sau khi nhận xác nhận quyết toán; có kênh quy định ghi Có ngay khi đạt một mốc thanh toán cụ thể. Không lấy việc nhận thông điệp làm bằng chứng tiền đã được thanh toán.

## 2. Điều kiện để ghi Có tự động

Ghi Có tự động chỉ phù hợp khi giao dịch có thể được phân bổ chính xác và không còn điều kiện nghiệp vụ phải xử lý. Các điều kiện phải được cấu hình theo sản phẩm, kênh và chính sách ngân hàng.

### Khớp người thụ hưởng

Hệ thống phải xác định được người nhận từ thông tin trên lệnh đến và dữ liệu khách hàng/tài khoản:

- Số tài khoản hoặc định danh nhận tồn tại và có cấu trúc hợp lệ.
- Tài khoản thuộc đúng khách hàng hoặc người thụ hưởng được đăng ký.
- Tên người nhận khớp theo quy tắc của kênh và chính sách ngân hàng.
- Loại tiền tài khoản phù hợp với loại tiền đến hoặc có cơ chế quy đổi được chấp thuận.
- Tài khoản đang ở trạng thái cho phép nhận tiền.
- Không có mâu thuẫn trọng yếu giữa số tài khoản, tên, định danh và thông tin người nhận.

Không nên tự động ghi Có chỉ vì tên gần giống. Một tên có thể trùng với nhiều khách hàng; ngược lại, khác biệt dấu, thứ tự họ tên hoặc cách viết phiên âm có thể không phải sai lệch danh tính. Quy tắc so khớp phải xác định rõ trường nào là khóa chính, trường nào hỗ trợ và trường nào cần nhân viên xác minh.

### Xác định đúng khoản tiền

Trước khi ghi Có, cần xác định:

- Mã giao dịch chưa được ghi nhận trước đó.
- Số tiền và loại tiền phù hợp với thông điệp và số tiền nhận/được quyết toán.
- Phí và khoản khấu trừ được xác định theo thỏa thuận.
- Không có dấu hiệu lệnh bị gửi lại hoặc đã xử lý ở một kênh khác.
- Ngày giá trị và thời điểm hạch toán phù hợp với quy tắc kênh.
- Giao dịch không bị hủy, trả lại hoặc thu hồi trước khi ghi Có.

Nếu số tiền nhận được khác số tiền ghi trên thông điệp do phí đại lý, phí ngân hàng trung gian hoặc quy đổi, hệ thống phải có quy tắc phân bổ rõ. Không tự lấy số tiền gốc của người gửi làm số tiền ghi Có khi số tiền ròng thực nhận khác.

### Kiểm tra trạng thái tài khoản đích

Tài khoản nhận cần ở trạng thái phù hợp để ghi Có. Một số trường hợp phải chuyển thủ công:

- Tài khoản đã đóng hoặc không tồn tại.
- Tài khoản bị hạn chế nhận tiền hoặc bị phong tỏa toàn bộ.
- Tài khoản đang có tranh chấp hoặc thay đổi chủ thể chưa hoàn tất.
- Tài khoản không nhận loại tiền đến.
- Tài khoản có quy định riêng về hạn mức nhận hoặc cần xác minh bổ sung.

Tài khoản bị hạn chế sử dụng không phải lúc nào cũng đồng nghĩa không được ghi Có. Ví dụ, quyết định phong tỏa có thể yêu cầu ghi nhận tiền vào nhưng không cho khách hàng sử dụng. Cần áp dụng đúng phạm vi hạn chế: chặn ghi Có, cho ghi Có nhưng phong tỏa, hay đưa vào chờ xử lý. Không tự động trả lại tiền chỉ vì số dư khả dụng của khách hàng không tăng.

### Kiểm tra tuân thủ và điều kiện sản phẩm

Giao dịch phải vượt qua các kiểm tra bắt buộc theo quy định và chính sách, bao gồm sàng lọc danh sách, cảnh báo rủi ro, mục đích nhận tiền, giới hạn sản phẩm và yêu cầu hồ sơ nếu có. Cảnh báo cần rà soát không được tự động bỏ qua chỉ để đạt tỷ lệ ghi Có tự động.

Không phải mọi khoản tiền đến đều cần cùng một bộ chứng từ. Yêu cầu xác minh phụ thuộc kênh, loại giao dịch, khách hàng, giá trị, mục đích và quy định áp dụng. Nếu chính sách yêu cầu kiểm tra bổ sung, giao dịch phải chuyển đúng hàng đợi và chỉ được ghi Có khi có quyết định hợp lệ.

## 3. Luồng ghi Có tự động

Một luồng tự động điển hình gồm các bước:

1. Nhận thông điệp hoặc dữ liệu thanh toán từ kênh.
2. Kiểm tra tính toàn vẹn, nguồn gửi, định dạng và mã tham chiếu.
3. Tra cứu giao dịch đã nhận hoặc đã xử lý để phát hiện thông điệp lặp.
4. Xác định trạng thái tiền: mới có thông điệp, đã nhận tiền, đang quyết toán hay đã quyết toán theo quy tắc kênh.
5. Khớp người thụ hưởng và tài khoản đích.
6. Kiểm tra loại tiền, số tiền, phí, trạng thái tài khoản và hạn mức nhận.
7. Hoàn tất các kiểm tra tuân thủ bắt buộc.
8. Nếu tất cả điều kiện đạt, ghi Có tài khoản khách hàng và ghi nhận bút toán đối ứng.
9. Cập nhật trạng thái giao dịch, thời điểm ghi Có, số dư và khả dụng.
10. Gửi thông báo cho khách hàng và phản hồi cho đối tác nếu kênh yêu cầu.
11. Đưa giao dịch vào đối soát theo mã tham chiếu.

### Kết quả của luồng tự động

| Kết quả | Hành động |
|---|---|
| Đủ điều kiện ghi Có | Ghi Có đúng tài khoản, lưu bút toán và thông báo kết quả |
| Đã xử lý trước đó | Trả trạng thái giao dịch gốc; không ghi Có lần hai |
| Thiếu dữ liệu có thể bổ sung tự động | Tra cứu nguồn dữ liệu được phép; chỉ tiếp tục nếu đạt điều kiện |
| Có sai lệch cần đánh giá | Chuyển hàng đợi thủ công, giữ mã gốc và lý do |
| Tài khoản không thể nhận | Chuyển xử lý từ chối/trả lại hoặc tài khoản chờ theo quy tắc |
| Chưa có bằng chứng tiền đã đến/được quyết toán | Giữ trạng thái chờ; không ghi Có chỉ dựa trên thông điệp |

### Bút toán khi ghi Có tự động

Giả sử ngân hàng nhận được 10.000.000 đồng từ ngân hàng gửi, đủ điều kiện phân bổ vào tài khoản thanh toán của khách hàng B. Bút toán khái quát tại ngân hàng nhận có thể là:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tài khoản thanh toán liên ngân hàng/tiền nhận từ ngân hàng gửi | 10.000.000 | |
| Tiền gửi phải trả khách hàng B | | 10.000.000 |

Tên tài khoản Nợ phụ thuộc cơ chế thanh toán, có thể là tài khoản tiền thanh toán, clearing, khoản phải thu hoặc tài khoản trung gian phù hợp. Điểm cần bảo đảm là nghĩa vụ tiền nhận và nghĩa vụ tiền gửi khách hàng được ghi nhận đúng, cân đối và truy vết được.

Nếu có phí thu riêng, ghi nhận phí theo đúng bên chịu phí và biểu phí. Không gộp phí vào gốc ghi Có nếu điều đó làm sai số tiền người thụ hưởng được nhận.

### Số dư và khả dụng sau ghi Có

Khi ghi Có thành công, số dư sổ cái tài khoản người nhận tăng bằng số tiền được ghi Có. Số dư khả dụng tăng tương ứng nếu không có khoản giữ, phong tỏa hoặc hạn chế khác. Nếu tài khoản bị phong tỏa, có thể ghi tăng sổ cái nhưng phần tiền phải được giữ theo quyết định.

Ví dụ tài khoản B có số dư sổ cái 4.000.000 đồng và không có hạn chế. Nhận tiền 10.000.000 đồng, sau ghi Có số dư sổ cái là 14.000.000 đồng và khả dụng tăng lên 14.000.000 đồng. Nếu 6.000.000 đồng bị phong tỏa hợp lệ, số dư sổ cái vẫn là 14.000.000 đồng nhưng số dư khả dụng có thể chỉ là 8.000.000 đồng.

## 4. Khi nào phải chuyển sang xử lý thủ công

Chuyển thủ công khi hệ thống không thể tự xác định chính xác người nhận, số tiền, quyền ghi Có hoặc trạng thái thanh toán. Mỗi trường hợp cần có mã lý do để nhân viên biết phải kiểm tra điều gì.

### Không khớp người thụ hưởng

- Số tài khoản không tồn tại hoặc không đúng cấu trúc.
- Tên người thụ hưởng sai khác vượt ngưỡng cho phép.
- Tên khớp nhiều khách hàng và không đủ trường để phân biệt.
- Người nhận ghi trên lệnh không phải chủ tài khoản, chưa có căn cứ cho phép ghi Có.
- Số tài khoản và tên thuộc hai khách hàng khác nhau.
- Thông tin người thụ hưởng bị thiếu hoặc bị cắt khiến không thể định danh.

Nhân viên phải tra cứu hồ sơ và bằng chứng được phép sử dụng. Không sửa tên hoặc tài khoản đích dựa trên suy đoán, kể cả khi có một tài khoản “gần giống” trong hệ thống.

### Sai khác số tiền hoặc loại tiền

- Số tiền thông điệp khác số tiền thực nhận/được quyết toán.
- Loại tiền trong lệnh không khớp tài khoản nhận.
- Phí bị trừ không rõ bên chịu hoặc số tiền ròng không khớp.
- Tỷ giá hoặc số tiền quy đổi thiếu căn cứ.
- Giao dịch chia nhỏ hoặc gộp lệnh không phù hợp quy tắc kênh.

Nhân viên cần đối chiếu thông điệp, sao kê thanh toán của đối tác, biểu phí, tỷ giá và thỏa thuận với khách hàng. Nếu cần đổi loại tiền, phải thực hiện nghiệp vụ quy đổi có tỷ giá, thời điểm và xác nhận phù hợp; không tự ghi Có loại tiền khác.

### Tài khoản đích có trạng thái bất thường

Tài khoản có thể đóng, bị phong tỏa, bị hạn chế nhận tiền, đang chờ xác minh hoặc đã chuyển đổi sản phẩm. Nhân viên phải xác định trạng thái có cho phép ghi Có, ghi Có vào tài khoản chờ, hay phải trả lại. Nếu có quyết định pháp lý, tuân thủ đúng phạm vi và thời điểm hiệu lực.

### Cảnh báo tuân thủ hoặc rủi ro

Nếu có cảnh báo cần rà soát, giao dịch phải được chuyển tới bộ phận có thẩm quyền. Không ghi Có hoặc trả lại tự động nếu việc đó có thể vi phạm yêu cầu kiểm soát. Việc xử lý cần bảo đảm nguyên tắc bảo mật, giới hạn người được xem thông tin và lưu dấu vết quyết định.

### Thiếu bằng chứng thanh toán

Đối tác có thể đã gửi thông điệp hoặc xác nhận chấp nhận, nhưng ngân hàng chưa có bằng chứng tiền đã đến hoặc nghĩa vụ thanh toán đã đạt mốc được phép ghi Có. Khi đó giao dịch được giữ ở trạng thái chờ thanh toán/đối soát. Không chuyển thủ công chỉ để nhân viên “bấm ghi Có” khi điều kiện tiền đến chưa được xác nhận.

### Nghi ngờ giao dịch trùng hoặc gửi lại

Thông điệp đến có thể được gửi lại do timeout, mất phản hồi hoặc xử lý lại theo lô. Nếu mã giao dịch, mã tham chiếu hoặc dấu vết cho thấy cùng một khoản tiền đã được ghi nhận, không ghi Có lần hai. Nếu hai giao dịch có hai chỉ thị riêng, hai mã tham chiếu độc lập và hai khoản tiền thực nhận, có thể là hai khoản nhận hợp lệ dù số tiền và người gửi giống nhau.

## 5. Hàng đợi xử lý thủ công

Giao dịch cần xử lý thủ công phải được đưa vào hàng đợi có kiểm soát. Không để giao dịch nằm trong hộp thư hoặc danh sách cá nhân không có thời hạn và chủ sở hữu.

### Thông tin cần có trong hồ sơ xử lý

| Trường | Nội dung |
|---|---|
| Mã vụ việc | Mã duy nhất liên kết với giao dịch đến |
| Mã giao dịch nguồn | Mã từ ngân hàng gửi/đối tác/kênh |
| Mã giao dịch nội bộ | Mã ngân hàng nhận dùng để theo dõi |
| Ngân hàng/đơn vị gửi | Nguồn tiền và kênh nhận |
| Người thụ hưởng | Thông tin trên lệnh và dữ liệu khách hàng tìm được |
| Số tiền và loại tiền | Gốc, phí, số tiền ròng, số tiền nhận thực tế |
| Trạng thái thanh toán | Đã tiếp nhận, đã quyết toán, chờ quyết toán hoặc chưa rõ |
| Lý do chuyển thủ công | Sai tên, sai tài khoản, thiếu dữ liệu, cảnh báo, trùng lặp, loại tiền... |
| Tài khoản chờ | Tài khoản kế toán theo dõi khoản tiền chưa phân bổ nếu có |
| Bằng chứng | Thông điệp, chứng từ, xác minh khách hàng, phản hồi đối tác |
| Người xử lý/người duyệt | Vai trò, đơn vị và thời điểm nhận/xử lý/phê duyệt |
| Thời hạn | Mốc phản hồi/tra soát theo kênh và chính sách |
| Kết quả | Ghi Có, yêu cầu bổ sung, từ chối, trả lại hoặc tiếp tục chờ |

### Trạng thái hàng đợi

Một mô hình trạng thái có thể gồm:

| Trạng thái | Ý nghĩa |
|---|---|
| Mới vào hàng đợi | Giao dịch được đánh dấu cần xử lý thủ công |
| Chờ phân công | Chưa có nhân viên chịu trách nhiệm |
| Đang xác minh | Nhân viên đang đối chiếu hồ sơ, tài khoản hoặc đối tác |
| Chờ khách hàng bổ sung | Cần tài liệu/thông tin từ khách hàng theo quy định |
| Chờ ngân hàng gửi/đối tác | Cần phản hồi hoặc xác nhận giao dịch |
| Chờ bộ phận kiểm soát | Cần quyết định của cấp có thẩm quyền |
| Đủ điều kiện ghi Có | Đã xác minh đúng người nhận và tiền đủ điều kiện phân bổ |
| Chờ trả lại | Có căn cứ trả lại nhưng chưa hoàn tất dòng tiền |
| Đã ghi Có/đã trả lại | Đã hoàn tất hành động tài chính |
| Chưa xác định | Chưa đủ bằng chứng; tiếp tục tra soát |

Mỗi lần chuyển trạng thái cần ghi thời điểm, người thực hiện, lý do và bằng chứng. Giao dịch được chuyển thủ công phải giữ nguyên mã tham chiếu gốc; không tạo giao dịch mới để thay thế.

### Ưu tiên xử lý

Thứ tự ưu tiên có thể căn cứ vào tuổi giao dịch, giá trị, thời hạn phản hồi của kênh, nguy cơ ảnh hưởng khách hàng, yêu cầu pháp lý và mức độ rủi ro. Giao dịch có giá trị lớn hoặc đã quyết toán nhưng chưa phân bổ có thể cần ưu tiên cao. Tuy nhiên, ưu tiên cao không có nghĩa được bỏ qua xác minh hoặc phê duyệt.

Ngân hàng cần theo dõi số lượng giao dịch theo lý do, thời gian nằm ở từng trạng thái, tỷ lệ quá hạn, tỷ lệ xử lý lại và số dư tài khoản chờ. Giao dịch quá hạn phải được cảnh báo và chuyển cấp.

## 6. Xác minh người thụ hưởng và xử lý sai khác

### Khớp chính xác theo tài khoản

Nếu số tài khoản là khóa nhận diện chính theo kênh, hệ thống vẫn phải kiểm tra trạng thái tài khoản và mối liên hệ với khách hàng. Không ghi Có chỉ vì số tài khoản hợp lệ về định dạng.

### Tên người thụ hưởng gần giống

Sai khác có thể đến từ:

- Không dấu/có dấu hoặc thứ tự họ tên.
- Tên viết tắt, tên đệm bị thiếu hoặc tên giao dịch khác tên hồ sơ.
- Phiên âm từ ngôn ngữ khác.
- Tên doanh nghiệp rút gọn hoặc tên thương mại.
- Lỗi nhập liệu của ngân hàng gửi.

Nếu quy tắc kênh cho phép bỏ qua sai khác hình thức và các trường định danh khác khớp, giao dịch có thể tiếp tục tự động. Nếu sai khác làm thay đổi danh tính hoặc không đủ căn cứ, chuyển thủ công. Không đặt một tỷ lệ giống tên chung cho mọi hệ thống nếu chưa có chính sách được duyệt.

### Không xác định được người nhận

Nếu số tài khoản không tồn tại hoặc thông tin người nhận không đủ, ngân hàng cần xác định tiền đã quyết toán và đang được quản lý ở đâu. Nếu chưa nhận tiền, trả kết quả từ chối theo kênh. Nếu tiền đã đến, có thể ghi nhận vào tài khoản chờ phù hợp trong khi tra soát hoặc trả lại theo quy tắc. Không ghi Có vào tài khoản của người có tên gần giống.

### Người nhận yêu cầu thay đổi tài khoản

Nếu người thụ hưởng liên hệ yêu cầu chuyển tiền sang tài khoản khác, ngân hàng phải kiểm tra quyền và bằng chứng chỉ thị từ nguồn gửi. Không tự đổi tài khoản đích dựa trên cuộc gọi hoặc email không được xác minh. Nếu cần sửa lệnh, yêu cầu ngân hàng gửi/đối tác phát hành thông điệp điều chỉnh hoặc thực hiện quy trình thay đổi chính thức.

## 7. Tài khoản chờ và bút toán khi chưa thể phân bổ

Khi ngân hàng đã nhận được tiền hoặc có quyền ghi nhận khoản phải thu nhưng chưa thể xác định đúng tài khoản người thụ hưởng, khoản tiền cần được theo dõi ở tài khoản chờ phù hợp. Tài khoản chờ là công cụ kế toán để giữ dấu vết khoản phải trả chưa phân bổ; nó không phải tài khoản tiền gửi của một khách hàng cụ thể và không được dùng để che giao dịch sai.

### Bút toán khi tiền đến nhưng chưa xác định người nhận

Giả sử ngân hàng nhận được 10.000.000 đồng theo cơ chế thanh toán đã đủ điều kiện ghi nhận, nhưng thông tin người thụ hưởng không khớp. Bút toán minh họa:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tài khoản thanh toán/tiền nhận từ ngân hàng gửi | 10.000.000 | |
| Tiền nhận chờ xác định người thụ hưởng | | 10.000.000 |

Tài khoản Có là khoản phải trả/chờ phân bổ theo chính sách kế toán. Tên tài khoản và cách phân loại phụ thuộc hệ thống tài khoản ngân hàng. Nếu thông điệp đến nhưng tiền chưa được nhận hoặc chưa có quyền ghi nhận, không được tự ghi nhận tiền vào sổ chỉ dựa trên thông điệp; giữ trạng thái chờ xác nhận thanh toán.

### Khi xác minh xong và ghi Có khách hàng

Sau khi xác định đúng người thụ hưởng và được duyệt, bút toán chuyển khoản chờ sang tiền gửi khách hàng:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền nhận chờ xác định người thụ hưởng | 10.000.000 | |
| Tiền gửi phải trả khách hàng B | | 10.000.000 |

Số dư tài khoản B tăng 10.000.000 đồng tại thời điểm ghi Có. Thời điểm này phải được lưu riêng với thời điểm ngân hàng nhận tiền ban đầu. Ngày giá trị áp dụng theo quy tắc kênh, sản phẩm và chính sách; không tự gán ngày ghi Có hồi tố nếu chưa có căn cứ.

### Khi quyết định trả lại

Nếu không thể xác định người thụ hưởng hoặc có căn cứ từ chối, ngân hàng thực hiện trả lại qua kênh phù hợp. Bút toán khái quát:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền nhận chờ xác định người thụ hưởng | 10.000.000 | |
| Tài khoản thanh toán/tiền trả lại ngân hàng gửi | | 10.000.000 |

Chỉ ghi nhận trả lại theo trạng thái và thời điểm thực tế của dòng tiền. Nếu yêu cầu trả lại đã gửi nhưng chưa được quyết toán, cần theo dõi khoản phải trả đang chờ; không đóng vụ việc chỉ vì đã tạo thông điệp trả lại.

### Quản lý tuổi khoản chờ

Mỗi khoản chờ cần có:

- Mã giao dịch nguồn và mã vụ việc.
- Số tiền, loại tiền và ngày nhận.
- Ngân hàng gửi/đối tác và trạng thái quyết toán.
- Lý do chưa phân bổ.
- Tài khoản kế toán chờ và số dư còn lại.
- Người xử lý, cấp phê duyệt và thời hạn.
- Các lần tra soát, phản hồi và chứng từ.
- Kết quả ghi Có, trả lại hoặc chuyển xử lý tiếp.

Đối soát tuổi khoản theo ngày/nhóm thời hạn và chuyển cấp khi quá hạn. Không bù trừ khoản chờ của giao dịch này với khoản thiếu của giao dịch khác để làm tổng tài khoản bằng 0.

## 8. Ngoại tệ, phí và kiều hối

### Nhận tiền cùng loại tiền với tài khoản

Nếu tiền đến và tài khoản nhận cùng loại tiền, số tiền ghi Có được xác định theo số tiền ròng được phép phân bổ sau khi xét phí và các khoản khấu trừ hợp lệ. Phải ghi rõ số tiền gốc, phí do ai chịu và số tiền thực nhận.

### Nhận tiền khác loại tiền với tài khoản

Nếu tiền đến là USD nhưng tài khoản khách hàng là VND, ngân hàng cần áp dụng quy tắc quy đổi được khách hàng chấp thuận hoặc đã thỏa thuận:

- Loại tiền và số tiền gốc nhận.
- Tỷ giá áp dụng và thời điểm chốt tỷ giá.
- Phí ngân hàng gửi, ngân hàng trung gian và ngân hàng nhận.
- Số tiền sau phí trước quy đổi.
- Số tiền VND ghi Có.
- Cách xử lý phần lẻ và quy tắc làm tròn.
- Chứng từ xác nhận tỷ giá và giao dịch quy đổi.

Không tự quy đổi nếu sản phẩm yêu cầu khách hàng chọn loại tiền hoặc xác nhận tỷ giá trước. Nếu chưa có tỷ giá hoặc thỏa thuận cần thiết, chuyển thủ công để xin xác nhận.

### Kiều hối qua đại lý hoặc công ty chuyển tiền

Kiều hối có thể đi kèm mã nhận tiền, thông tin người gửi, người nhận, quốc gia gửi, loại tiền, số tiền gốc, phí và tỷ giá do đối tác cung cấp. Khi chi trả vào tài khoản hoặc bằng tiền mặt, ngân hàng cần kiểm tra mã nhận, danh tính người thụ hưởng và trạng thái lệnh tại đối tác.

Nếu người nhận đến quầy nhận tiền mặt thay vì ghi Có tài khoản, đây là phương thức chi trả khác và cần chứng từ giao nhận, kiểm đếm, xác nhận đã nhận. Không đồng thời ghi Có tài khoản và chi tiền mặt cho cùng một lệnh kiều hối.

### Phí và số tiền ròng

Giả sử đối tác gửi 500 USD, phí ngân hàng nhận theo thỏa thuận là 2 USD do người thụ hưởng chịu. Nếu điều khoản cho phép khấu trừ, số tiền quy đổi/ghi Có được tính trên 498 USD trước khi áp dụng tỷ giá, hoặc theo thứ tự tính phí được quy định. Nếu phí do người gửi chịu và đã khấu trừ ở nguồn, ngân hàng nhận không được thu thêm cùng khoản phí lần nữa.

Mọi chênh lệch giữa số tiền gốc, số tiền ngân hàng nhận, số tiền quy đổi và số tiền khách hàng nhận phải có giải thích và chứng từ. Không suy diễn phí đại lý nếu thông điệp không cung cấp và thỏa thuận không quy định.

## 9. Quyền phê duyệt và kiểm soát xử lý thủ công

Ghi Có tự động chỉ áp dụng trong phạm vi chính sách đã được phê duyệt. Nhân viên xử lý thủ công không được tự mở rộng quyền hoặc bỏ qua điều kiện sản phẩm.

### Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Hệ thống nhận tiền | Tiếp nhận, kiểm tra dữ liệu, khớp tự động, phát hiện trùng và định tuyến ngoại lệ |
| Nhân viên xử lý | Kiểm tra hồ sơ, đối chiếu thông tin người nhận và đề xuất hướng xử lý |
| Kiểm soát viên | Xác nhận căn cứ, số tiền, tài khoản đích và quyết định ghi Có/trả lại theo quyền |
| Bộ phận tuân thủ/rủi ro | Xử lý cảnh báo thuộc phạm vi thẩm quyền và hướng dẫn quyết định |
| Bộ phận đối soát | Đối chiếu tiền nhận, tài khoản chờ, ghi Có, trả lại và phản hồi đối tác |
| Quản lý vận hành | Theo dõi tuổi khoản, SLA, tồn đọng và phân công xử lý |

### Nguyên tắc maker-checker

Với giao dịch cần kiểm soát kép, người nhập/đề xuất không đồng thời là người phê duyệt cuối. Người duyệt phải xem được:

- Thông tin gốc từ ngân hàng gửi/đối tác.
- Hồ sơ khách hàng và kết quả xác minh.
- Số tiền, loại tiền, phí và tỷ giá.
- Tài khoản nhận được đề xuất.
- Trạng thái thanh toán và tài khoản chờ.
- Lý do chuyển thủ công và bằng chứng giải quyết.
- Ảnh hưởng đến số dư, ngày giá trị và trạng thái giao dịch.

Nếu nhân viên thay đổi tài khoản đích hoặc số tiền phân bổ, cần lưu giá trị ban đầu, giá trị sau điều chỉnh, lý do, người lập và người duyệt. Không sửa thông điệp gốc.

### Quyền ghi Có và quyền trả lại

Ngưỡng phê duyệt phụ thuộc sản phẩm, giá trị, loại tiền, rủi ro và phân quyền của ngân hàng. Không tự đặt một ngưỡng tiền chung. Một số trường hợp cần phê duyệt bổ sung:

- Ghi Có vào tài khoản khác với thông tin người thụ hưởng ban đầu.
- Chấp nhận sai khác tên vượt quy tắc tự động.
- Phân bổ một khoản tiền lớn hoặc nhiều giao dịch gộp.
- Điều chỉnh phí/tỷ giá ngoài quy tắc mặc định.
- Ghi Có sau khi đã qua thời hạn xử lý thông thường.
- Trả lại khoản tiền đã quyết toán hoặc đang tranh chấp.
- Xử lý cảnh báo tuân thủ.

Nhân viên không được vừa tự xác minh, tự thay đổi tài khoản nhận, tự ghi Có và tự đóng vụ việc nếu quy trình yêu cầu kiểm soát kép.

## 10. Phân biệt thông điệp gửi lại với hai khoản tiền đến hợp lệ

Đây là điểm cần kiểm soát để tránh ghi Có trùng hoặc gộp nhầm hai khoản nhận riêng.

### Một giao dịch bị gửi lại

Ngân hàng nhận được thông điệp chuyển tiền 20.000.000 đồng với mã tham chiếu RMT-001. Giao dịch đã được ghi Có cho khách hàng B nhưng phản hồi kết quả gửi về ngân hàng chuyển bị timeout. Ngân hàng gửi truyền lại cùng thông điệp hoặc gửi yêu cầu tra cứu.

Ngân hàng nhận phải tra cứu mã gốc, xác định đã ghi Có và trả lại trạng thái hiện tại. Không ghi Có thêm 20.000.000 đồng. Nếu thông điệp retry có mã truyền tin mới, vẫn phải liên kết được với mã giao dịch gốc theo quy tắc của kênh.

### Hai khoản tiền đến hợp lệ

Khách hàng B nhận hai khoản riêng, mỗi khoản 20.000.000 đồng, từ cùng một người gửi trong cùng ngày. Hai khoản có hai mã tham chiếu độc lập, hai lệnh riêng và hai khoản tiền thực nhận/được quyết toán riêng. Nếu cả hai đều hợp lệ, ngân hàng ghi Có tổng cộng 40.000.000 đồng. Không gộp thành một khoản chỉ vì người gửi, người nhận và số tiền giống nhau.

| Dấu hiệu | Thông điệp gửi lại cùng giao dịch | Hai khoản tiền đến riêng |
|---|---|---|
| Chỉ thị nguồn | Một lệnh được truyền lại | Hai lệnh riêng |
| Mã tham chiếu nghiệp vụ | Cùng mã gốc hoặc có liên kết retry rõ ràng | Hai mã độc lập |
| Tiền thực nhận/quyết toán | Một khoản | Hai khoản |
| Số lần ghi Có | Tối đa một lần | Mỗi khoản một lần |
| Đối soát | Đối chiếu thông điệp lặp với giao dịch đã ghi nhận | Đối chiếu từng khoản với từng mã và dòng tiền |

Không tự kết luận hai khoản là trùng chỉ vì số tiền, người gửi và người nhận giống nhau. Cũng không coi hai thông điệp là hai khoản tiền nếu chúng cùng tham chiếu một giao dịch gốc.

### Hai mã khác nhau nhưng một khoản tiền thực nhận

Nếu có hai mã giao dịch khác nhau nhưng chỉ một khoản quyết toán hoặc một khoản tiền nhận, phải chuyển thủ công để đối chiếu. Có thể là lỗi tạo lệnh, tách/gộp giao dịch hoặc sai tham chiếu. Không ghi Có hai lần khi chưa chứng minh có hai nghĩa vụ thanh toán riêng.

### Một mã tham chiếu nhưng có hai khoản tiền thực nhận

Nếu đối tác gửi cùng mã cho hai khoản tiền riêng, cần tra soát với nguồn gửi để xác định mã có được tái sử dụng hay không và hai khoản có phải hai lệnh độc lập. Không tự bỏ một khoản hoặc ghi Có trùng; theo dõi từng khoản tiền nhận và chờ kết luận có căn cứ.

## 11. Xử lý giao dịch chưa rõ kết quả

Giao dịch chưa rõ kết quả có thể xảy ra khi thông điệp đã đến nhưng trạng thái quyết toán chưa rõ, tiền đã nhận nhưng chưa khớp được người thụ hưởng, hoặc ngân hàng đã ghi Có nhưng phản hồi cho đối tác bị mất.

### Những câu hỏi phải xác minh

- Ngân hàng đã nhận thông điệp hay đã nhận tiền/quyền đòi tiền?
- Giao dịch đã được quyết toán chưa và theo mã nào?
- Khoản tiền đã được ghi Có cho khách hàng chưa?
- Nếu chưa ghi Có, tiền đang ở tài khoản chờ nào?
- Có thông điệp retry hoặc giao dịch cùng mã đã được xử lý không?
- Tài khoản đích có bị phong tỏa hoặc hạn chế khả dụng không?
- Phản hồi từ ngân hàng gửi/đối tác có mâu thuẫn với sổ cái không?

### Hướng xử lý theo kết quả

| Kết quả xác minh | Xử lý |
|---|---|
| Đã quyết toán, khớp chính xác, đủ điều kiện ghi Có | Ghi Có một lần và cập nhật trạng thái |
| Đã nhận tiền nhưng thiếu thông tin người nhận | Theo dõi tài khoản chờ, mở tra soát và yêu cầu bổ sung |
| Đối tác chấp nhận nhưng chưa quyết toán | Giữ trạng thái chờ; không ghi Có nếu kênh chưa cho phép |
| Đã ghi Có nhưng phản hồi chưa gửi được | Tra cứu giao dịch gốc, gửi lại phản hồi; không ghi Có lại |
| Tài khoản nhận không tồn tại/không thể nhận | Xử lý từ chối hoặc trả lại theo quy tắc |
| Có cảnh báo cần kiểm tra | Chuyển bộ phận có thẩm quyền; không tự bỏ qua |
| Chưa đủ bằng chứng kết luận | Giữ trạng thái chưa rõ, có người phụ trách và thời hạn |

### Thông tin cần lưu khi tra soát

- Mã giao dịch nguồn, mã tham chiếu kênh và mã nội bộ.
- Ngân hàng gửi, đối tác và phiên thanh toán.
- Số tiền, loại tiền, phí và tỷ giá.
- Thời điểm nhận thông điệp, nhận tiền, quyết toán và ghi Có.
- Tài khoản chờ, tài khoản khách hàng và số dư liên quan.
- Các lần retry, phản hồi đối tác và kết quả tra cứu.
- Người xử lý, người duyệt, quyết định và thời điểm.
- Kết quả cuối: ghi Có, trả lại, từ chối hoặc tiếp tục chờ.

## 12. Đối soát cuối ngày

Đối soát phải nối được thông điệp đến, tiền thực nhận/quyết toán, tài khoản chờ, bút toán ghi Có và phản hồi cho đối tác. Không chỉ đối chiếu tổng tiền theo ngày; cần truy vết từng mã giao dịch.

### Các nhóm cần đối chiếu

| Nhóm | Nội dung đối chiếu | Sai lệch cần phát hiện |
|---|---|---|
| Đã ghi Có tự động | Mã giao dịch, số tiền, người nhận, tài khoản và bút toán | Ghi Có sai người, sai tiền hoặc ghi Có trùng |
| Đã nhận tiền nhưng chưa khớp | Số tiền, loại tiền, người gửi, người nhận và tài khoản chờ | Khoản chờ thiếu hồ sơ hoặc không có người xử lý |
| Đối tác chấp nhận nhưng chưa quyết toán | Trạng thái kênh, thời hạn và khoản tiền dự kiến | Ghi Có trước điều kiện hoặc treo trạng thái quá hạn |
| Đã quyết toán nhưng chưa ghi Có | Tiền nhận, tài khoản chờ và lý do chưa phân bổ | Nghĩa vụ chưa được ghi nhận cho khách hàng |
| Đã trả lại | Mã trả lại, tiền thực chuyển và tài khoản đối ứng | Đã gửi trả nhưng chưa quyết toán hoặc trả sai số tiền |
| Có thông điệp lặp | Mã gốc, mã truyền tin, số lần ghi Có | Một khoản bị ghi Có nhiều lần |
| Hai khoản riêng | Hai mã, hai khoản tiền và hai lần ghi Có | Hai khoản hợp lệ bị gộp hoặc một khoản bị bỏ sót |
| Ngoại tệ/kiều hối | Tiền gốc, phí, tỷ giá, tiền quy đổi và số tiền ròng | Chênh lệch không giải thích được |
| Tài khoản hạn chế | Số dư sổ cái, số dư khả dụng và khoản phong tỏa | Ghi Có/khả dụng sai phạm vi hạn chế |

### Đối chiếu số tiền

Với từng giao dịch, đối chiếu số tiền thông điệp, số tiền ngân hàng thực nhận hoặc được quyết toán, phí và số tiền ghi Có. Nếu có quy đổi, đối chiếu thêm tỷ giá, thời điểm chốt và quy tắc làm tròn.

Tổng tiền đã nhận phải được giải thích bằng tổng ghi Có cho khách hàng, tổng ghi nhận ở tài khoản chờ, tổng trả lại và các khoản điều chỉnh hợp lệ. Không được dùng chênh lệch tổng của giao dịch này để bù thiếu cho giao dịch khác.

### Theo dõi tài khoản chờ

Mỗi khoản chờ cần có tuổi khoản, lý do, số tiền, loại tiền, mã tham chiếu, đối tác, người phụ trách và hạn xử lý. Đối chiếu số dư đầu ngày, phát sinh tăng, chuyển sang ghi Có, trả lại, điều chỉnh và số dư cuối ngày. Khoản chờ đã đủ điều kiện nhưng chưa được xử lý phải được cảnh báo; khoản quá hạn phải chuyển cấp.

Không tự xóa số dư tài khoản chờ khi hết thời gian theo dõi. Việc ghi Có, trả lại hoặc xử lý kế toán khác phải có căn cứ và lưu dấu vết.

## 13. Khi tải giao dịch tăng cao

Khi số lượng tiền đến tăng, ngân hàng cần giữ được tốc độ xử lý tự động nhưng không được làm giảm độ chính xác khớp người nhận và số tiền. Cần đặt mục tiêu độ trễ riêng cho tiếp nhận thông điệp, xác minh, ghi Có tự động, định tuyến thủ công, phản hồi đối tác và đóng tra soát. Theo dõi p95/p99, tỷ lệ ghi Có tự động, tỷ lệ chuyển thủ công, số dư tài khoản chờ, tuổi khoản chờ, tỷ lệ ghi Có trùng và thời gian xử lý.

Các yêu cầu nghiệp vụ cần giữ trong mọi mức tải:

- Một khoản tiền đến chỉ được ghi Có tối đa một lần cho cùng một chỉ thị.
- Hai khoản nhận riêng biệt phải được ghi nhận riêng khi có hai lệnh và hai khoản tiền hợp lệ.
- Kiểm tra mã giao dịch, người thụ hưởng, loại tiền và số tiền trước ghi Có.
- Không tự động ghi Có khi thiếu bằng chứng thanh toán hoặc có cảnh báo cần kiểm tra.
- Khi hệ thống không thể khớp chắc chắn, chuyển vào hàng đợi có mã lý do; không bỏ qua bước xác minh.
- Tài khoản chờ phải cân đối và truy vết được theo từng khoản tiền.
- Retry thông điệp không tạo thêm bút toán; nếu phản hồi timeout, tra cứu trạng thái gốc.
- Số dư sổ cái và số dư khả dụng phải cập nhật đúng; khoản phong tỏa không được làm biến mất hoặc tăng sai số tiền.
- Giao dịch chưa rõ kết quả phải có người phụ trách, thời hạn và trạng thái công khai phù hợp.
- Đối soát cuối ngày phải phát hiện khoản đã nhận nhưng chưa phân bổ, khoản đã ghi Có nhưng phản hồi chưa gửi và khoản trả lại chưa hoàn tất.

Độ trễ cần được đo cùng độ chính xác phân bổ, tỷ lệ xử lý thủ công, số dư tài khoản chờ và số giao dịch trùng. Không đặt mục tiêu tự động hóa 100% nếu dữ liệu nguồn không đủ tin cậy. Tỷ lệ ghi Có tự động cao chỉ có ý nghĩa khi tỷ lệ ghi Có nhầm và ghi Có trùng được kiểm soát ở mức chấp nhận được theo chính sách.

## 14. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra điều kiện ghi Có tự động, lý do chuyển thủ công, bút toán và đối soát. Quy tắc khớp tên, thời hạn xử lý, hạn mức và yêu cầu tuân thủ phải theo sản phẩm, kênh và chính sách được ngân hàng phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| IR-01 | Thông điệp đến có nguồn hợp lệ, mã duy nhất, tài khoản và số tiền khớp | Đưa vào kiểm tra tự động theo kênh |
| IR-02 | Đã có bằng chứng tiền đến/đủ điều kiện quyết toán và mọi kiểm tra đạt | Ghi Có tự động đúng tài khoản một lần |
| IR-03 | Chỉ nhận được thông điệp nhưng chưa có bằng chứng tiền đến | Giữ trạng thái chờ; không tự ghi Có |
| IR-04 | Số tài khoản và người thụ hưởng khớp chính xác, tài khoản hoạt động | Có thể ghi Có tự động nếu các điều kiện khác đều đạt |
| IR-05 | Tên người thụ hưởng gần giống nhưng chưa đủ căn cứ | Chuyển thủ công; không tự chọn khách hàng có tên gần nhất |
| IR-06 | Một tên khớp nhiều khách hàng | Chuyển thủ công để xác minh định danh |
| IR-07 | Tài khoản đích không tồn tại hoặc đã đóng | Từ chối/chuyển xử lý trả lại theo quy tắc; không ghi Có nhầm |
| IR-08 | Tài khoản bị phong tỏa nhưng vẫn được phép ghi nhận tiền vào | Ghi Có sổ cái và áp dụng hạn chế khả dụng đúng phạm vi |
| IR-09 | Tài khoản không được phép nhận loại tiền đến | Chuyển thủ công để quy đổi hoặc trả lại theo điều khoản |
| IR-10 | Số tiền thông điệp khác số tiền thực nhận/quyết toán | Chuyển thủ công, đối chiếu phí và số tiền ròng |
| IR-11 | Phí đã được khấu trừ ở ngân hàng gửi | Không thu trùng cùng khoản phí tại ngân hàng nhận |
| IR-12 | Giao dịch cần kiểm tra tuân thủ | Chuyển bộ phận có thẩm quyền; không bỏ qua cảnh báo để ghi Có |
| IR-13 | Đối tác chấp nhận nhưng chưa đến mốc thanh toán cho phép ghi Có | Giữ trạng thái chờ theo quy tắc kênh |
| IR-14 | Tiền đã nhận nhưng không xác định được người thụ hưởng | Ghi nhận tài khoản chờ phù hợp và mở vụ việc có người xử lý |
| IR-15 | Xác minh xong khoản chờ và đủ điều kiện ghi Có | Chuyển từ tài khoản chờ sang tiền gửi khách hàng đúng một lần |
| IR-16 | Không thể xác định người nhận và có căn cứ trả lại | Thực hiện trả lại; giảm tài khoản chờ theo số tiền thực trả |
| IR-17 | Một thông điệp được gửi lại cùng mã sau timeout | Tra cứu giao dịch gốc; không ghi Có lần hai |
| IR-18 | Hai khoản tiền đến riêng có hai mã và hai khoản tiền thực nhận | Ghi Có hai lần riêng nếu cả hai đủ điều kiện |
| IR-19 | Hai mã khác nhau nhưng chỉ có một khoản tiền thực nhận | Chuyển thủ công; không ghi Có hai lần khi chưa xác minh |
| IR-20 | Một mã tham chiếu nhưng có hai khoản tiền riêng | Tra soát nguồn gửi; theo dõi riêng từng khoản, chưa tự gộp hoặc bỏ khoản |
| IR-21 | Kiều hối nhận bằng tiền mặt | Xác minh người nhận, kiểm đếm, lập phiếu chi; không đồng thời ghi Có tài khoản |
| IR-22 | Kiều hối ngoại tệ quy đổi sang VND | Lưu tiền gốc, phí, tỷ giá, thời điểm, số tiền quy đổi và số tiền ghi Có |
| IR-23 | Nhân viên thay đổi tài khoản đích hoặc số tiền phân bổ | Lưu dữ liệu gốc, lý do, người lập và phê duyệt đúng thẩm quyền |
| IR-24 | Giao dịch thủ công cần kiểm soát kép | Người lập và người duyệt tách biệt theo chính sách |
| IR-25 | Ghi Có tự động thành công | Số dư sổ cái tăng đúng; khả dụng phản ánh phong tỏa/giữ nếu có |
| IR-26 | Giao dịch chưa rõ kết quả cuối ngày | Có mã vụ việc, số tiền, tài khoản chờ, người phụ trách và thời hạn |
| IR-27 | Đối soát cuối ngày | Tiền nhận được phân bổ vào ghi Có, tài khoản chờ, trả lại hoặc điều chỉnh có căn cứ |
| IR-28 | Tải cao gây timeout sau khi ghi Có | Tra cứu mã gốc và trả trạng thái cũ; không ghi Có lần hai |
| IR-29 | Tải cao làm hàng đợi thủ công tăng | Ghi nhận tuổi khoản, phân công, cảnh báo quá hạn và chuyển cấp |
| IR-30 | Đối tác gửi xác nhận muộn sau khi đã mở tra soát | Cập nhật giao dịch gốc, lưu bằng chứng; không tạo giao dịch mới |

Một ca nghiệm thu phải kiểm tra thông điệp nguồn, mã tham chiếu, trạng thái tiền đến/quyết toán, người thụ hưởng, tài khoản đích, loại tiền, số tiền, phí, tỷ giá, kết quả sàng lọc, quyền phê duyệt, bút toán, số dư sổ cái, số dư khả dụng và trạng thái hàng đợi. Nếu giao dịch chuyển thủ công, phải kiểm tra cả lý do, bằng chứng, người xử lý, người duyệt và kết quả cuối.

## 15. Những lỗi nghiệp vụ cần tránh

- Coi thông điệp đến hoặc phản hồi chấp nhận là bằng chứng tiền đã được nhận/quyết toán.
- Ghi Có tự động chỉ dựa trên tên gần giống hoặc số tài khoản đúng định dạng.
- Bỏ qua kiểm tra trạng thái tài khoản, loại tiền, hạn chế hoặc cảnh báo bắt buộc.
- Ghi Có số tiền gốc khi số tiền ròng thực nhận khác do phí/khấu trừ.
- Tự quy đổi ngoại tệ khi chưa có tỷ giá và căn cứ chấp thuận.
- Đưa khoản tiền chưa xác định người thụ hưởng vào tài khoản của một khách hàng cụ thể.
- Để khoản tiền đã nhận nhưng chưa phân bổ ngoài tài khoản chờ và không có người phụ trách.
- Chuyển thủ công nhưng nhân viên tự thay đổi tài khoản đích không có bằng chứng/phê duyệt.
- Ghi Có hai lần khi thông điệp được gửi lại hoặc phản hồi bị mất.
- Gộp hai khoản nhận hợp lệ thành một vì cùng người gửi, người nhận và số tiền.
- Trả lại tiền khi giao dịch đã ghi Có hợp lệ mà chưa có căn cứ thu hồi.
- Ghi Có khách hàng trước khi có bằng chứng tiền đến theo quy tắc kênh.
- Dùng một trạng thái “thành công” cho cả tiếp nhận, quyết toán, ghi Có và khả dụng.
- Bù trừ tài khoản chờ giữa các giao dịch khác nhau để làm khớp tổng cuối ngày.
- Đóng vụ việc chỉ vì đã gửi yêu cầu trả lại, dù tiền chưa thực sự được trả.

Ghi Có tự động đạt yêu cầu khi ngân hàng xác định đúng khoản tiền, đúng người thụ hưởng, đúng tài khoản và đúng thời điểm được phép phân bổ. Chuyển xử lý thủ công đạt yêu cầu khi lý do rõ ràng, tiền được theo dõi trong tài khoản phù hợp, có người chịu trách nhiệm và quyết định được lưu bằng chứng. Trong cả hai trường hợp, số dư và bút toán phải chính xác, thông điệp retry không tạo ghi Có trùng và mọi khoản chưa rõ kết quả đều có thể đối soát đến khi kết thúc.
