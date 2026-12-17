# Phân tích ưu đãi khách mới khi có nhiều tài khoản và nhiều đơn đầu tiên

> **Trọng tâm bài học:** Xác định đúng chủ thể và mốc đơn đầu để phân xử một quyền khách mới qua nhiều tài khoản, nhiều ý định đặt và các lần gửi lại. **Nguyên tắc cốt lõi:** Lịch sử mua, lượt ưu đãi, tồn giữ và tiền theo dòng phải nhất quán nhưng không thay thế nhau; hoàn một phần hoặc liên kết tài khoản không tự tạo lại quyền hay sửa ngược cam kết.

## Mục tiêu học tập

- Phân biệt tài khoản, chủ thể xét quyền, ứng viên đơn đầu và lượt chương trình bằng dữ kiện quan sát được.
- Đặc tả điều kiện lịch sử, ngưỡng tiền và sự kiện chấp nhận cho đơn trả trước lẫn COD.
- Phân xử hai ứng viên đồng thời, yêu cầu gửi lại và tiền đến sau hết hạn mà không cấp trùng quyền hoặc hàng.
- Tính phần giảm và tiền hoàn của từng dòng, giữ riêng số phải thu, thực thu và khoản hoàn đang chờ.
- Thiết kế bộ quyết định và tiêu chí nghiệm thu khi liên kết tài khoản làm lộ lịch sử trùng, không tự truy thu hoặc lộ dữ liệu tài khoản khác.

## 1. “Khách mới” không đồng nghĩa với “tài khoản vừa tạo”

Một người có thể tạo tài khoản bằng số điện thoại, sau đó đăng nhập bằng email và trước đó đã từng mua không đăng nhập. Ngược lại, hai người trong cùng gia đình có thể dùng chung địa chỉ nhận hàng hoặc nhờ một người thanh toán. Nếu điều kiện ưu đãi chỉ là “tài khoản chưa đặt đơn”, người mua cũ có thể nhận lại quyền không đúng chính sách. Nếu hệ thống coi mọi tài khoản chung địa chỉ là một người, khách mới thật lại bị từ chối.

Bài toán cần phân tích không chỉ là hiện một mã giảm giá. Cần xác định **ai là chủ thể được xét quyền, sự kiện nào kết thúc trạng thái khách mới, đơn nào được quyền đi trước khi nhiều đơn cùng hình thành, và thay đổi sau mua ảnh hưởng thế nào đến quyền đã dùng**. Kết quả phải giải thích được trên giỏ hàng, từng dòng đơn, lượng hàng giữ chỗ và tiền hoàn, không chỉ trên một cờ “đã dùng mã”.

Ba phát biểu sau là ba chính sách khác nhau:

- “Mỗi tài khoản được giảm một lần”: đơn vị hưởng quyền là tài khoản; việc cùng một người có hai tài khoản chưa tự vi phạm điều kiện này.
- “Mỗi khách hàng được giảm cho đơn đầu tiên”: cần một chủ thể khách hàng và định nghĩa đơn đầu tiên; tạo tài khoản mới không đặt lại lịch sử mua.
- “Mỗi khách hàng được giảm cho lần đầu dùng chương trình”: một người có thể đã mua trước đó nhưng chưa từng nhận ưu đãi này, tùy phạm vi chương trình.

Không được dùng tên quảng bá “chào khách mới” thay cho việc chọn một trong những nghĩa trên. Trong bài, chính sách mẫu là **giảm cho đơn đầu tiên được chấp nhận của một chủ thể khách hàng**, không phải lần nhập mã đầu tiên. Các con số, thời hạn và mã ở các phần sau là dữ kiện học tập được chọn cho ví dụ, không phải quy tắc chung của mọi cửa hàng.

### 1.1. Những câu hỏi cần có đáp án quan sát được

| Câu hỏi nghiệp vụ | Đầu ra đủ rõ để nghiệm thu |
|---|---|
| Một người dùng hai tài khoản thì còn mấy lượt? | Một quyền cho cùng chủ thể đã xác định; không phải một quyền cho mỗi tài khoản |
| Hai người chung nhà có bị gộp không? | Không chỉ vì địa chỉ trùng; cần căn cứ và đường xử lý trường hợp bị nhận nhầm |
| Tạo đơn nháp đã làm mất ưu đãi chưa? | Chưa; phân biệt dự kiến, giữ quyền và tiêu dùng quyền |
| Hai đơn cùng được gửi thì đơn nào là đơn đầu? | Có quy tắc phân xử được lưu lại, không dùng số thứ tự hiển thị hoặc thời điểm phía khách |
| Đơn đầu không nhập mã thì đơn sau có được không? | Theo chính sách mẫu: không; “chưa dùng mã” khác “chưa có đơn hợp lệ” |
| Trả một món có được nhận lại toàn bộ mã không? | Theo chính sách mẫu: không; tiền hoàn tính từ dòng đã trả, quyền khách mới không tự phục hồi |

## 2. Tách các đối tượng thường bị trộn lẫn

### 2.1. Tài khoản, chủ thể khách hàng và dấu hiệu liên hệ

**Tài khoản** là cách truy cập. **Chủ thể xét quyền** là đối tượng nghiệp vụ được phép nhận quyền theo chính sách. Một chủ thể có thể liên kết nhiều tài khoản qua quy trình đã được cửa hàng chấp nhận. Số điện thoại, email, địa chỉ giao, thiết bị hoặc phương tiện thanh toán chỉ là các thông tin có ý nghĩa khác nhau; không phải mọi sự trùng khớp đều đủ chứng minh cùng một người.

Ví dụ, hai tài khoản `TK-A` và `TK-B` đã được xác nhận cùng thuộc khách `KH-17`. Hai giỏ đăng nhập bằng hai tài khoản này phải xét cùng lịch sử khách `KH-17`. Tài khoản `TK-C` của người ở cùng địa chỉ nhưng là khách `KH-28` không bị mất quyền chỉ vì địa chỉ giống nhau.

Bài học không yêu cầu thu thập thêm giấy tờ hay suy đoán danh tính từ mọi dấu hiệu kỹ thuật. Trước hết phải dùng dữ liệu và quy trình mà cửa hàng đã xác định là phù hợp với mục đích xét quyền. Nếu chưa đủ căn cứ, ghi nhận **chưa xác định** hoặc **cần kiểm tra**, thay vì âm thầm kết luận “khách cũ” hay gán nhãn gian lận.

| Đối tượng | Ví dụ | Điều không được suy ra trực tiếp |
|---|---|---|
| Tài khoản truy cập | TK-A đăng nhập bằng email | Tài khoản mới luôn là khách mới |
| Chủ thể xét quyền | KH-17 liên kết TK-A và TK-B đã xác nhận | Mọi tài khoản trùng một trường đều là KH-17 |
| Thông tin liên hệ | Số điện thoại đã được xác thực theo quy trình cửa hàng | Người đang dùng số này chắc chắn là người từng dùng số trước đây |
| Địa điểm nhận | Căn hộ, văn phòng, điểm nhận chung | Mỗi địa chỉ chỉ được có một khách mới, nếu chính sách không nói vậy |
| Dữ kiện nghi vấn | Nhiều đơn tương tự, thông tin liên hệ đổi | Có quyền hủy mọi đơn hoặc truy thu ngay |
| Quyền chương trình | KH-17 có tối đa một lượt KHMOI80 | Lượt dùng được tạo lại bằng cách đổi tài khoản |

### 2.2. Giỏ, yêu cầu đặt, đơn và lần thanh toán

Một giỏ có thể được chỉnh sửa nhiều lần. Một lần nhấn đặt có thể được gửi lại do mạng chậm. Một đơn có thể có nhiều lần thử thanh toán. Những đối tượng này không tạo ra nhiều “lần đầu tiên” độc lập.

Cần ít nhất các liên kết nghiệp vụ sau:

- Tài khoản đang thao tác liên kết với chủ thể nào tại lần xét quyền.
- Quyết định quyền gắn với chương trình, phiên bản điều kiện, chủ thể và ý định đặt hàng nào.
- Yêu cầu đặt gửi lại có cùng ý định ban đầu hay là một giao dịch mới thật sự.
- Khoản thanh toán đang xác nhận thuộc đơn nào, lần thử nào, số tiền nào.
- Khoản hoàn thuộc dòng nào và hồ sơ trả nào, không chỉ thuộc tổng khách hàng.

Không cần biến tài liệu nghiệp vụ thành thiết kế cơ sở dữ liệu. Tuy nhiên, nếu không nêu được các liên kết này bằng tên và ví dụ, tiêu chí “không cấp trùng” sẽ khó được chứng minh.

## 3. Chốt chính sách mẫu trước khi tính tiền

Các phần lý thuyết, ví dụ và bài thực hành dùng chung chính sách giả định sau, trừ dữ kiện thay thế được nêu rõ. Mọi thay đổi chính sách phải được nêu riêng, không trộn kết quả của hai chính sách vào một ca.

| Thuộc tính | Chính sách KHMOI80 trong bài |
|---|---|
| Phạm vi mới | Chưa từng có đơn hợp lệ được chấp nhận trong toàn cửa hàng dưới cùng chủ thể đã xác định |
| Đơn hợp lệ trả trước | Đơn được cửa hàng chấp nhận sau khi đủ hàng, quyền ưu đãi còn hiệu lực và khoản trả đúng số tiền được xác nhận |
| Đơn hợp lệ COD | Đơn được cửa hàng chấp nhận theo quy trình xác nhận COD, hàng được giữ và nghĩa vụ thu tiền được xác lập |
| Đơn nháp/chờ đặt | Không tính là lịch sử đơn hợp lệ |
| Quyền chương trình | Tối đa một lần sử dụng được tiêu dùng cho một chủ thể |
| Giảm giá | 80.000 đồng trên tiền hàng đủ điều kiện từ 800.000 đồng |
| Nền xét ngưỡng | Tiền hàng sau giảm sản phẩm, trước KHMOI80; không gồm phí giao |
| Nền phân bổ giảm | Các dòng hàng đủ điều kiện; không phân bổ vào phí giao |
| Cộng hưởng | Không kết hợp mã giảm đơn khác; ví dụ không có ưu đãi khác |
| Giữ ứng viên đơn đầu | Tối đa 10 phút trong ví dụ, có hạn hết hiệu lực cụ thể và không gia hạn do gửi lại cùng yêu cầu |
| Một chủ thể có nhiều đơn đang hình thành | Một ứng viên đơn đầu được giữ tại một thời điểm; ứng viên khác chưa được chấp nhận vượt qua khi ứng viên trước chưa phân xử |
| Khi đơn đầu không nhập mã | Đơn đó vẫn kết thúc trạng thái khách mới nếu được chấp nhận hợp lệ |
| Hủy trước chấp nhận | Giải phóng đúng lượng hàng và quyền đang giữ; chưa có lịch sử đơn hợp lệ |
| Hủy/trả sau chấp nhận | Không tự xóa lịch sử đơn đầu và không tự phục hồi KHMOI80 |
| Thiếu hàng do cửa hàng sau chấp nhận | Giải quyết nghĩa vụ đơn/hoàn tiền; nếu có bù đắp thì cấp quyền bù đắp riêng theo phê duyệt, không sửa ngược lịch sử mua |
| Trả một phần | Dùng phần tiền hàng đã trả theo dòng; không xét lại ngưỡng KHMOI80, không thu hồi giảm đã chốt trong ví dụ |
| Phí giao của ví dụ trả hàng | Đã thực hiện, không hoàn theo giả định được công bố của bài |

Hai lựa chọn có thể gây bất ngờ cần được nhận diện ngay. Thứ nhất, đơn đầu không nhập mã vẫn làm khách không còn mới. Thứ hai, hủy sau chấp nhận không tự mang lại một lần “đầu tiên” khác. Đây là **lựa chọn của tình huống mẫu**, không phải kết luận cửa hàng nào cũng nên áp dụng. Người phân tích phải hỏi lại người quyết định chính sách nếu nội dung quảng bá, vận hành hỗ trợ hoặc kỳ vọng trải nghiệm trái với hai lựa chọn này.

### 3.1. “Đơn đầu” dựa trên mốc nào?

| Mốc được chọn | Tác động cần hiểu |
|---|---|
| Tạo đơn nháp đầu tiên | Dễ làm khách mất quyền chỉ vì bỏ giỏ hoặc tạo nháp thử |
| Gửi yêu cầu đầu tiên | Cần xử lý yêu cầu lỗi, gửi lại và ứng viên không đủ hàng |
| Đơn được chấp nhận đầu tiên | Cần phân xử đồng thời và định nghĩa chấp nhận cho từng phương thức trả tiền |
| Thanh toán thành công đầu tiên | Cần chính sách riêng cho COD, thanh toán chậm và tiền được nhận sau hết hạn giữ |
| Giao thành công đầu tiên | Nhiều đơn đang mở có thể đều “chưa giao”; phải giữ quyền xuyên suốt thực hiện đơn |

Bài chọn mốc **được chấp nhận**, với khác biệt trả trước/COD đã nêu. Không lấy ngày tạo tài khoản, số đơn nhỏ nhất hoặc thời điểm trên trình duyệt để thay thế mốc này. Đồng hồ phía khách không quyết định thứ tự cam kết của cửa hàng.

## 4. Mô tả vòng đời quyền và lịch sử mua thành hai trục

Một trường “đã dùng ưu đãi” không trả lời được tất cả câu hỏi. Một khách có thể không còn mới nhưng chưa từng dùng KHMOI80 vì đơn đầu không nhập mã. Ngược lại, một khách chưa có đơn hợp lệ có thể đang giữ quyền cho một đơn chờ trả tiền.

### 4.1. Trục lịch sử khách hàng

- **Chưa có đơn hợp lệ:** có thể xét quyền nếu thỏa các điều kiện còn lại.
- **Đang phân xử ứng viên đầu:** chưa ghi lịch sử đã mua nhưng có một ứng viên đang được ưu tiên xử lý, kèm hạn giữ.
- **Đã có đơn hợp lệ:** không còn là khách mới theo phạm vi của bài, kể cả đơn đó không dùng mã.
- **Chưa đủ dữ kiện lịch sử:** chưa thể kết luận; cần xử lý rõ thay vì mặc định mới.

### 4.2. Trục lượt quyền KHMOI80

| Trạng thái quyền | Ý nghĩa nghiệp vụ | Được tạo thêm lượt cho cùng chủ thể? |
|---|---|---|
| Có thể xét | Chưa tiêu dùng, chưa có chủ thể khác/đơn khác đang giữ quyền này | Chỉ được chuyển một lần sang giữ, không nhân số lượt |
| Đang giữ | Gắn với đúng ứng viên đơn và hạn hiệu lực | Không |
| Đã tiêu dùng | Đơn hợp lệ đã được chấp nhận với 80.000 đồng giảm | Không |
| Đã giải phóng | Lần giữ kết thúc mà chưa có đơn được chấp nhận | Có thể xét lại nếu khách vẫn mới và chương trình còn điều kiện |
| Cần xử lý ngoại lệ | Lịch sử, thanh toán hoặc liên kết chủ thể đang mâu thuẫn | Không cấp thêm tự động trong khi chưa phân xử |

**Đã giải phóng không đồng nghĩa luôn đủ điều kiện.** Nếu cùng lúc một đơn hợp lệ khác đã được chấp nhận theo kết quả phân xử, lịch sử khách đã cũ và việc giải phóng một lần giữ không tạo lại quyền.

Khi đơn hợp lệ đầu tiên không dùng mã, trục lịch sử chuyển sang “đã có đơn hợp lệ” nhưng không cần ghi khống một lần giảm 80.000 đồng. Lượt chương trình chưa dùng vẫn không được áp vào đơn thứ hai vì điều kiện khách mới đã không còn. Hai trục giúp giải thích trường hợp này chính xác.

### 4.3. Bốn điều kiện phải luôn giữ đúng

1. Cùng một chủ thể có tối đa một ứng viên đơn đầu còn hiệu lực tại một thời điểm theo chính sách mẫu.
2. Cùng một quyền có tối đa một lần tiêu dùng hợp lệ, dù có nhiều tài khoản, lần gửi lại hoặc thông báo thanh toán.
3. Đơn được chấp nhận phải đồng thời có số tiền khách đã đồng ý, lượng hàng đúng và quyền ưu đãi hợp lệ; không lấy quyền hết hạn để tạo cam kết mới.
4. Lịch sử đơn hợp lệ và số tiền đã tiêu dùng không bị xóa chỉ vì tài khoản được đổi, xóa liên kết hoặc một dòng hàng được trả.

Đây là các điều kiện để đánh giá mọi nhánh, không phải chỉ các điều kiện tại màn hình nhập mã.

## 5. Xác định chủ thể khi nhiều tài khoản cùng có vẻ là khách mới

### 5.1. Chia kết quả nhận diện thành ba loại

**Đã xác nhận cùng chủ thể:** dùng chung quyền và lịch sử. Ví dụ TK-A và TK-B đã được khách liên kết qua quy trình cửa hàng, đều thuộc KH-17. Không cần đợi hai tài khoản tạo đơn để mới gộp lượt.

**Đã xác định là hai chủ thể khác nhau:** xét riêng. Ví dụ KH-17 và KH-28 cùng nhận ở một văn phòng nhưng có hồ sơ khách riêng theo quy trình đã chấp nhận. Không áp dụng giới hạn mỗi hộ nếu chương trình chỉ giới hạn mỗi khách.

**Chưa đủ căn cứ:** không tự biến dấu hiệu trùng thành kết luận cùng người. Có thể yêu cầu bước xác minh phù hợp hoặc đưa vào xử lý ngoại lệ. Cần nói rõ hệ quả: quyền đang chờ kiểm tra, chưa được chấp nhận với giá ưu đãi; khách được chọn chờ, sửa thông tin hoặc mua theo báo giá khác sau khi đồng ý. Không được tự thu giá cao hơn.

| Tình huống | Cách phân tích đúng trọng tâm |
|---|---|
| Hai tài khoản dùng hai email nhưng đã liên kết KH-17 | Một lịch sử khách, một lượt; email khác không tạo quyền mới |
| Mua không đăng nhập rồi tạo tài khoản | Nếu giao dịch cũ đã được liên kết xác nhận với cùng chủ thể, phải đưa vào lịch sử; không chỉ đọc đơn của tài khoản mới |
| Hai người dùng chung địa chỉ | Địa chỉ là dữ kiện phục vụ kiểm tra, không tự gộp chủ thể |
| Số điện thoại đổi người sử dụng | Có đường xác minh/đính chính liên kết; không tuyên bố mọi lịch sử số điện thoại đều thuộc người đang dùng |
| Lịch sử mua chưa tải được | Trạng thái chưa xác định, không phải lịch sử rỗng |
| Một tài khoản doanh nghiệp đặt cho nhiều người nhận | Chủ thể theo chính sách mua hàng; không lấy người nhận làm một khách mới mỗi lần |

### 5.2. Không để việc liên kết tài khoản âm thầm sửa giá đã chốt

Cần phân biệt liên kết xảy ra **trước** hay **sau** khi đơn được chấp nhận.

- Trước chấp nhận: xét lại quyền trên chủ thể đã xác định và báo giá mới nếu điều kiện thay đổi; khách xác nhận lại trước khi có cam kết mới.
- Đang giữ quyền: rà soát các ứng viên đang mở của nhóm vừa liên kết, phân xử về một ứng viên theo quy tắc đã chốt. Không giữ song song cả hai chỉ vì lúc đầu mỗi tài khoản có một khóa khác nhau.
- Sau chấp nhận: bảo toàn lịch sử và giá đã cam kết; ghi nhận hai giao dịch từng được chấp nhận dưới dữ kiện nào. Nếu phát hiện cấp quyền trùng, chuyển xử lý ngoại lệ và ngăn cấp thêm. Không tự cộng nợ hoặc trừ tiền hoàn của một đơn để “sửa” khoản giảm trên đơn khác.

Nếu hệ thống chưa thể bảo đảm một người không có nhiều hồ sơ chưa liên kết, phải nêu giới hạn đó trong yêu cầu và đo tỷ lệ ngoại lệ. Không mô tả thiết kế như thể đã nhận diện tuyệt đối mọi người mua.

### 5.3. Thông tin khách cần thấy

Thông báo nên giải thích điều kiện liên quan đến giao dịch của khách: “Bạn đã có đơn hợp lệ trước đó”, “Đơn đầu của bạn đang được xử lý”, hoặc “Chưa xác minh được điều kiện khách mới”. Không hiển thị thông tin của tài khoản khác, lịch sử thanh toán hoặc dữ kiện nhận diện nhạy cảm để chứng minh lý do. Nhân viên hỗ trợ có thể cần dữ kiện đối chiếu phù hợp với vai trò, nhưng khách không cần thấy toàn bộ đồ thị liên kết tài khoản.

## 6. Nhiều “đơn đầu tiên” phải được phân xử như một nhóm

### 6.1. Vì sao kiểm tra rồi mới ghi là chưa đủ?

Giả sử TK-A và TK-B đều thuộc KH-17, cùng mở giỏ khi chưa có đơn hợp lệ. Nếu từng yêu cầu chỉ đọc “chưa có đơn” rồi tiếp tục riêng, cả hai có thể cùng nhận ưu đãi. Một lần kiểm tra đúng ở đầu luồng không bảo đảm kết quả còn đúng khi đơn được chấp nhận.

Yêu cầu nghiệp vụ cần nêu kết quả khi hai yêu cầu cạnh tranh, không chỉ mô tả trạng thái của một yêu cầu đơn lẻ:

- Chỉ một ứng viên được giữ quyền và quyền đi trước cho đơn đầu.
- Ứng viên còn lại nhận kết quả đang có đơn đầu được xử lý, không được chấp nhận như một đơn đầu khác.
- Cùng một yêu cầu được gửi lại phải lấy kết quả của ứng viên hiện có, không tham gia tranh lượt thêm lần nữa.
- Khi ứng viên trước thất bại và việc giải phóng đã được xác nhận, một yêu cầu mới có thể xét lại nếu mọi điều kiện còn đúng.

### 6.2. Không chỉ chặn đơn có mã

Nếu A đang giữ KHMOI80 mà B đặt một đơn không dùng mã, B vẫn có thể trở thành **đơn hợp lệ đầu tiên**. Nếu B được chấp nhận trước rồi A tiếp tục được giảm vì “đã giữ mã”, chính sách “đơn đầu” bị phá vỡ. Vì vậy, cơ chế phân xử trong ví dụ bao phủ **mọi ứng viên đơn đầu của cùng chủ thể**, không chỉ yêu cầu có mã.

Trong chính sách mẫu, khi A đang là ứng viên còn hiệu lực, B có thể tiếp tục xem/sửa giỏ hoặc lưu dự kiến nhưng chưa được chấp nhận vượt qua A. Cửa hàng phải thông báo lựa chọn phù hợp: hoàn tất A, hủy A theo quy tắc cho phép, hoặc đợi giữ hết hạn. Không tự chuyển sang B trong khi A đã được thu tiền mà chưa phân xử kết quả.

Đây là một đánh đổi trải nghiệm có thật. Nếu doanh nghiệp không chấp nhận việc chờ này, có thể chọn chính sách khác như “lần dùng ưu đãi đầu tiên”, nhưng phải đổi tên điều kiện và toàn bộ tiêu chí tương ứng. Không chỉ bỏ bước chặn rồi vẫn gọi đó là ưu đãi cho đơn hợp lệ đầu tiên.

### 6.3. Phân xử quyền phải đi cùng phân xử tồn

Đủ quyền nhưng không đủ hàng không tạo được đơn hợp lệ. Đủ hàng nhưng quyền bị người mua đó dùng ở đơn khác cũng không cho phép giữ giá giảm cũ.

| Kết quả kiểm tra cuối | Quyết định cần thấy |
|---|---|
| Đủ quyền, đủ hàng, giá được đồng ý | Giữ đúng quyền và đúng lượng cho cùng ứng viên |
| Đủ quyền nhưng món cuối đã được đơn khác giữ | Không để quyền khách mới bị kẹt; giải phóng lần giữ chưa thành cam kết theo quy trình |
| Đủ hàng nhưng ứng viên khác đang giữ quyền đầu | Không tạo lần giữ hàng vô hạn hoặc chấp nhận giá ưu đãi không hợp lệ |
| Một phần thao tác giữ chưa có kết quả | Hiển thị đang xử lý; không tạo ứng viên mới khi gửi lại |
| Khách sửa số lượng làm tiền hàng xuống ngưỡng | Tính lại quyền và số tiền; muốn tiếp tục theo giá khác thì cần xác nhận lại |

Không nhất thiết mọi bước được triển khai bằng một thao tác kỹ thuật duy nhất. Nhưng đầu ra quan sát được phải là một quyết định nhất quán; nếu cần bù trừ phải theo dõi phần đang chờ và thời điểm thực sự giải phóng, không tuyên bố “đã trả lượt” khi kết quả chưa chắc chắn.

## 7. Ví dụ hoàn chỉnh: từ hai tài khoản đến một đơn và hoàn theo dòng

### 7.1. Dữ kiện ban đầu

TK-A và TK-B đã được xác nhận cùng thuộc KH-17. KH-17 chưa có đơn hợp lệ. Cả hai cùng tạo giỏ giống nhau:

| Dòng | Số lượng | Tiền hàng đủ điều kiện | Phần KHMOI80 | Tiền hàng sau giảm |
|---|---:|---:|---:|---:|
| A — máy pha | 1 | 600.000đ | 48.000đ | 552.000đ |
| B — bình đựng | 1 | 400.000đ | 32.000đ | 368.000đ |
| Tổng hàng | 2 | 1.000.000đ | 80.000đ | 920.000đ |
| Phí giao | — | Không xét ngưỡng | 0đ | 30.000đ |
| Tổng phải trả/thu | — | — | — | **950.000đ** |

Phân bổ 80.000 đồng theo tỷ trọng 600.000:400.000 tạo kết quả 48.000 và 32.000 đồng. Tổng phần giảm đúng 80.000 đồng; tiền hàng sau giảm cộng phí bằng 950.000 đồng. Giỏ không đủ điều kiện dùng mã có giá 1.030.000 đồng, không phải 950.000 đồng.

### 7.2. Nhánh thành công chính

Để đối chiếu lượng trong nhánh chính, bổ sung dữ kiện tại kho K1: A có 2 đơn vị bán được, B có 1, chưa có giữ khác. Đây là lượng của tình huống KH-17, không phải lượng của các bài tập. YD-A giữ một A và một B; sau chấp nhận, giữ chuyển thành lượng dành thực hiện DH-A, không được cộng trả vào khả dụng trước khi xuất hoặc giải phóng hợp lệ.

1. TK-A gửi ý định đặt `YD-A`. KH-17 được xác định tại lần xét này, giá và phiên bản KHMOI80 được lưu. YD-A thắng quyền làm ứng viên đầu, giữ một A, một B và một lượt, hạn giữ là 10:10 trong ví dụ.
2. TK-B gửi `YD-B` lúc A đang được giữ. B không được cấp lượt thứ hai và chưa được chấp nhận vượt qua ứng viên A, kể cả B chọn bỏ mã. B nhận thông báo đang có đơn đầu được xử lý, không bị trừ tiền.
3. TK-A gửi lại YD-A do chưa thấy phản hồi. Kết quả vẫn là ứng viên/đơn chờ hiện có, một lần giữ hàng và một lượt. Hạn 10:10 không tự lùi thêm 10 phút.
4. Khoản trả 950.000 đồng của A được xác nhận khi các điều kiện giữ còn hiệu lực. Cửa hàng chấp nhận đơn `DH-A`, chốt giảm 80.000 đồng và tiền từng dòng; lịch sử KH-17 chuyển sang đã có đơn hợp lệ, lượt chuyển đã tiêu dùng.
5. Thông báo trả tiền của A đến lặp. Kết quả vẫn là DH-A, không có đơn mới, khoản giảm mới hoặc lần giữ tồn mới.
6. TK-B tính lại giỏ sau đó. B không còn là khách mới, dù chính TK-B chưa từng có đơn. Nếu khách muốn mua, phải đồng ý tổng 1.030.000 đồng theo báo giá đang áp dụng. Hệ thống không tự thu thêm 80.000 đồng trên một lệnh trả đã được đồng ý ở mức khác.

### 7.3. Sổ kết quả cần đối chiếu

| Sau sự kiện | Lịch sử KH-17 | Lượt KHMOI80 | Lượng giữ cho YD-A và YD-B | Nghĩa vụ tiền |
|---|---|---|---|---|
| Trước đặt | Chưa có đơn hợp lệ | Chưa dùng | 0/0 | Chưa phát sinh |
| YD-A được giữ | Một ứng viên đang phân xử | Giữ bởi YD-A | YD-A: 1 A và 1 B; YD-B: 0 | Dự kiến YD-A 950.000đ |
| YD-B và YD-A gửi lại | Không đổi | Vẫn một lượt giữ | Không tăng | B chưa có khoản phải thu được chấp nhận |
| DH-A được chấp nhận | Đã có một đơn hợp lệ | Tiêu dùng bởi DH-A | Theo lượng thực hiện DH-A, không nhân đôi | A đã trả 950.000đ |
| B xem lại giá | Đã có đơn hợp lệ | Không cấp lại | Không có giữ mới nếu B chưa đặt lại | Giá B 1.030.000đ cần đồng ý |

Tên ứng viên YD-A và YD-B được viết đầy đủ để không nhầm với tên sản phẩm A và B. Sổ kết quả là công cụ đối chiếu quyền, tồn và tiền cùng lúc, không phải một màn hình bắt buộc phải hiện nguyên bảng cho khách.

### 7.4. Hai nhánh thay thế độc lập

**A không đủ hàng trước chấp nhận:** nếu sản phẩm B cuối cùng đã được một người mua khác giữ, YD-A không được chấp nhận với đủ hai món. Lần giữ quyền chưa thành tiêu dùng và phần hàng còn giữ phải được giải phóng theo kết quả đã xác nhận. KH-17 vẫn mới nếu chưa có đơn hợp lệ nào khác. Muốn mua giỏ chỉ có máy pha 600.000 đồng thì dưới ngưỡng 800.000 đồng; tổng phải trả mới là 630.000 đồng, không còn giảm 80.000 đồng. Khách phải đồng ý thay đổi này.

**A hết hạn rồi thanh toán đến muộn:** nhánh này thay cho bước 4 của nhánh chính, không cộng tiếp vào lịch sử đã chấp nhận. Sau khi giữ hết hạn và được giải phóng, thông báo nhận tiền 950.000 đồng đến muộn không tự phục hồi lượt và tồn. Nếu một ứng viên mới đã tiêu dùng quyền hoặc hàng đã hết, phải đưa giao dịch tiền vào xử lý ngoại lệ: đối chiếu đúng đơn, không tạo đơn giảm lần hai, không tự thu thêm, và thực hiện phương án được phép như hoàn số đã nhận khi không thể thực hiện cam kết. Chỉ có thể chấp nhận lại khi quyền, tồn và chấp thuận giá đều còn hợp lệ theo chính sách xử lý muộn rõ ràng.

### 7.5. Hoàn tất đầu-cuối: giao hàng, trả B và đối chiếu tiền

Tiếp tục **duy nhất nhánh chính**: DH-A được giao đủ một A và một B; khách sau đó trả B theo điều kiện mục 9. Phí giao đã thực hiện không hoàn, không xét lại ngưỡng. Hồ sơ `TRA-B-01` được duyệt và tiếp nhận B; trong ca này B cần kiểm tra nên chưa trở lại nguồn bán được. Khoản hoàn `HOAN-B-01` có mục tiêu 368.000 đồng. Không cộng nhánh thiếu hàng hoặc tiền đến muộn vào chuỗi dưới đây.

| Mốc đã xác nhận | Khả dụng bán K1 A/B | Lượng dành thực hiện DH-A | Thu thành công | Hoàn thành công / đang xử lý | Lịch sử và lượt |
|---|---|---|---:|---|---|
| Trước YD-A | 2 / 1 | 0 / 0 | 0đ | 0đ / 0đ | Chưa có đơn; chưa dùng |
| YD-A giữ thành công | 1 / 0 | 1 / 1 | 0đ | 0đ / 0đ | Một ứng viên; giữ một lượt |
| DH-A chấp nhận sau xác nhận trả tiền | 1 / 0 | 1 / 1 | 950.000đ | 0đ / 0đ | Đã có đơn; tiêu dùng một lượt |
| DH-A xuất giao đủ | 1 / 0 | 0 / 0 | 950.000đ | 0đ / 0đ | Không thay lịch sử hoặc số lượt |
| B đã tiếp nhận chờ kiểm tra; HOAN-B-01 được nhận xử lý | 1 / 0 | 0 / 0 | 950.000đ | 0đ / 368.000đ | Không phục hồi KHMOI80 |
| HOAN-B-01 xác nhận thành công | 1 / 0 | 0 / 0 | 950.000đ | 368.000đ / 0đ | KH-17 vẫn đã có đơn hợp lệ |
| Thông báo hoàn thành công gửi lại | 1 / 0 | 0 / 0 | 950.000đ | 368.000đ / 0đ | Không phát sinh quyền, hoàn hay nhập hàng thêm |

Trước khi hoàn thành công, tiền thực giữ vẫn là 950.000 đồng, trong đó 368.000 đồng là nghĩa vụ đang xử lý; không được báo đã trả lại tiền khi chưa có kết quả. Sau thành công, tiền ròng còn `950.000 − 368.000 = 582.000` đồng, khớp `552.000 A + 30.000 phí`. Lượng B tiếp nhận nằm ở trạng thái chờ kiểm tra riêng, không bị biến thành một đơn vị khả dụng chỉ vì hoàn xong. Bảng này cùng bảng phân bổ mục 7.1 và các quyết định dưới đây là **sản phẩm đặc tả mẫu**, không phải báo cáo đã chạy hệ thống thực.

### 7.6. Vì sao chọn các điểm thiết kế này?

1. **Xét chủ thể thay vì khóa tài khoản:** TK-A/TK-B là hai lối truy cập nhưng cùng KH-17. Dùng chung lịch sử ngăn cấp lại mà không chặn KH-28 chỉ vì ở chung địa chỉ; dữ kiện chưa xác nhận phải có kết quả riêng.
2. **Phân xử mọi ứng viên đầu, kể cả không mã:** nếu cho YD-B không mã vượt qua, DH-A không còn là đơn đầu nhưng vẫn mang giá đã giữ. Chặn tại mốc chấp nhận làm rõ đánh đổi thay vì âm thầm thu thêm tiền của khách.
3. **Gắn hạn giữ với ý định và giữ quyền cùng lượng hàng:** gửi lại chỉ đọc trạng thái YD-A, không kéo dài hạn. Cửa hàng không có một lượt đã dùng cho đơn không thể giữ đủ hàng; phần bù trừ chưa xác nhận phải còn trạng thái chờ.
4. **Chốt phân bổ theo dòng và tách các sổ sau mua:** phần giảm B là 32.000 đồng giải thích được khoản hoàn 368.000 đồng. Tiền hoàn, B chờ kiểm tra và lịch sử đã mua có ba kết quả khác nhau; sửa một cờ tổng không thay cho việc đối chiếu cả ba.

### 7.7. Tiêu chí Given–When–Then cho sản phẩm mẫu

Các ca CS01–CS05 nối tiếp nhánh chính khi dữ kiện tương ứng đã hình thành. CS06–CS08 là các **nhánh độc lập**, không cộng lịch sử, tồn hoặc tiền vào chuỗi chính.

| Mã | Given — trạng thái đầu | When — sự kiện | Then — đầu ra phải kiểm chứng |
|---|---|---|---|
| CS01 | KH-17 chưa có đơn, kho 2 A/1 B, YD-A và YD-B cùng đòi lượt | YD-A thắng phân xử và giữ đủ | Chỉ YD-A giữ một lượt cùng 1 A/1 B; khả dụng 1 A/0 B; YD-B chưa có đơn được chấp nhận |
| CS02 | YD-A còn hiệu lực, YD-B chọn bỏ mã | YD-B xin được chấp nhận; YD-A cũng gửi lại | Không cho B vượt qua; YD-A giữ nguyên định danh, lượng và hạn 10:10, không có giữ hoặc thu thứ hai |
| CS03 | YD-A giữ còn hợp lệ, giá 950.000đ được đồng ý | Khoản đúng số tiền được xác nhận, rồi thông báo lặp | Một DH-A, giảm 48.000/32.000, thu 950.000đ, tiêu dùng một lượt; không nhân lịch sử hoặc tồn |
| CS04 | DH-A giao đủ, TRA-B-01 được duyệt theo chính sách bảo lưu | B tiếp nhận chờ kiểm tra, HOAN-B-01 đang xử lý rồi yêu cầu trả được gửi lại | Mục tiêu hoàn 368.000đ duy nhất; khoản chờ giữ đúng nghĩa vụ, B chưa khả dụng; lịch sử không phục hồi |
| CS05 | HOAN-B-01 đang xử lý 368.000đ | Nhận thành công hai lần | Thành công 368.000đ, chờ 0đ, tiền ròng 582.000đ; không tự tăng tồn B hoặc lượt |
| CS06 | YD-A hết hạn và đã giải phóng; một đơn mới đã tiêu dùng quyền | Nhận muộn 950.000đ gắn YD-A | Không hồi sinh đơn giảm hoặc lấy quyền mới; đối chiếu khoản tiền riêng, xử lý ngoại lệ theo phương án được phép, không thu bù ngầm |
| CS07 | Hai hồ sơ đã có các cam kết được chấp nhận rồi mới được xác nhận cùng chủ thể | Thực hiện liên kết | Giữ giá/lịch sử theo lúc chốt; chuyển ngoại lệ và chặn cấp thêm; không sửa giá cũ hoặc khấu trừ khoản hoàn của đơn kia |
| CS08 | KH-17 chưa có đơn, đủ quyền và hàng theo nhánh COD | Quy trình COD chấp nhận giá 950.000đ | Một lịch sử đầu và lượt tiêu dùng; phải thu 950.000đ nhưng thực thu 0đ; không có tiền để ghi đã hoàn |

## 8. Từ giỏ dự kiến đến chấp nhận đơn: nói rõ mức cam kết

Giỏ hiện “được giảm 80.000 đồng” là kết quả dự kiến tại một lần tính. Điều này khác với một lượt đã được giữ và càng khác với một đơn đã được chấp nhận. Giao diện cần cho khách hiểu khi nào ưu đãi có thể thay đổi và khi nào cửa hàng đang xử lý một cam kết cụ thể.

```mermaid
flowchart TD
    A["Xác định chủ thể và đọc lịch sử cần thiết"] --> B{"Đủ dữ kiện xét khách mới?"}
    B -- "Chưa đủ" --> C["Thông báo chờ xác minh hoặc chọn báo giá khác"]
    B -- "Đủ" --> D{"Đã có đơn hợp lệ?"}
    D -- "Có" --> E["Không áp KHMOI80; khách xác nhận lại giá nếu tiếp tục"]
    D -- "Chưa" --> F["Tính ngưỡng, phạm vi dòng và phần giảm"]
    F --> G{"Ý định đặt đủ điều kiện?"}
    G -- "Không" --> E
    G -- "Có" --> H{"Giữ được ứng viên đầu, lượt và hàng?"}
    H -- "Không" --> I["Trả kết quả chờ hoặc thiếu; không tạo cam kết trùng"]
    H -- "Có" --> J["Chờ điều kiện chấp nhận theo trả trước hoặc COD"]
    J --> K{"Giữ và dữ kiện còn hợp lệ?"}
    K -- "Có, đủ điều kiện" --> L["Chấp nhận một đơn; chốt lịch sử và lượt dùng"]
    K -- "Hết hạn hoặc thất bại" --> M["Phân xử, giải phóng đúng phần chưa cam kết"]
    M --> N["Tiền đến muộn được đối chiếu ngoại lệ; không tự cấp lại lượt"]
```

Sơ đồ thể hiện quyết định nghiệp vụ, không quy định thứ tự gọi hệ thống cụ thể. Nhánh gửi lại cùng ý định phải trả về trạng thái hiện có của chính ý định đó ở mọi điểm có thể nhận lặp; không quay lại từ đầu để cấp lượt mới.

### 8.1. Khi giỏ thay đổi sau khi giữ

Nếu KH-17 thay B 400.000 đồng bằng món C 100.000 đồng, nền xét ngưỡng chỉ còn 700.000 đồng. Cần tính lại giá, quyền và lượng hàng, không chỉ thay số lượng trên màn hình. Nếu chọn giữ giỏ mới không mã, tổng hàng 700.000 cộng giao 30.000 thành 730.000 đồng; mức này cần được đồng ý trước chấp nhận. Đơn không dùng mã nếu được chấp nhận vẫn là đơn đầu hợp lệ.

Nếu giữ giá cũ cho cấu hình cũ trong một khoảng thời gian, phải nói rõ thay giỏ có hủy cam kết giữ đó hay không. Không dùng cùng một lượt giữ để đồng thời bảo đảm cả giỏ cũ và giỏ mới.

### 8.2. Khác biệt COD không được bỏ qua

COD không có sự kiện trả tiền trực tuyến trước chấp nhận, nhưng vẫn có một mốc chấp nhận đơn theo quy trình cửa hàng. Tại mốc đó, KH-17 không còn mới và KHMOI80 được tiêu dùng trong chính sách mẫu; nghĩa vụ thu 950.000 đồng được ghi nhận, chưa được gọi là đã thu.

Nếu sau này giao thất bại, phải cập nhật thực hiện đơn, số thực thu và nghĩa vụ thu còn lại. Không sửa “đã thu 950.000” khi tiền chưa được nhận. Việc có cấp bù quyền vì lỗi cửa hàng hay không là quyết định riêng, không phải hệ quả tự động của việc hàng quay về kho.

## 9. Hủy đơn, trả một phần và quyền khách mới không phải cùng một sổ

### 9.1. Hủy trước khi đơn hợp lệ được chấp nhận

Một ứng viên bị hủy hợp lệ khi chưa được chấp nhận có thể giải phóng lượt và lượng hàng đang giữ. Chỉ sau khi kết quả giải phóng được xác nhận mới cho ứng viên khác dùng quyền. Yêu cầu hủy gửi lại không giải phóng thêm một lượt hoặc cộng thêm lượng hàng.

Nếu thông báo thanh toán thành công và yêu cầu hủy cùng đến, cần phân xử một kết quả cuối: đơn được chấp nhận rồi xử lý hủy sau chấp nhận, hoặc ứng viên bị hủy và tiền đến được xử lý ngoại lệ. Không được vừa đánh dấu chưa từng mua vừa giữ một đơn hợp lệ hưởng ưu đãi.

### 9.2. Hủy sau chấp nhận

Theo chính sách mẫu, lịch sử đơn đầu không bị xóa. Nếu hoàn toàn bộ tiền phải hoàn, số đã hoàn và phần nghĩa vụ còn lại phải đối chiếu với số thực thu. Không cấp lại KHMOI80 chỉ bằng thao tác đưa đơn về trạng thái hủy.

Nếu cửa hàng quyết định bù đắp do lỗi của mình, phiếu bù phải liên kết lý do và giao dịch, có phạm vi sử dụng riêng. Không ghi thêm một lượt KHMOI80 hợp lệ vào lịch sử cũ như thể lần đầu chưa xảy ra. Cách tách này giúp khách nhận được hỗ trợ mà sổ lịch sử vẫn phản ánh đúng điều đã được chấp nhận.

### 9.3. Trả B trong ví dụ DH-A

Giả sử nhánh chính ở mục 7 đã hoàn tất và hàng đã giao. Khách được duyệt trả riêng bình B, phí giao đã thực hiện không hoàn theo giả định. Chính sách của ví dụ không xét lại ngưỡng và không thu hồi khoản giảm của hàng còn giữ.

| Đối chiếu | Kết quả |
|---|---:|
| Giá B trước giảm | 400.000đ |
| Phần KHMOI80 đã phân bổ cho B | 32.000đ |
| Tiền hàng B khách đã trả | **368.000đ** |
| Khoản hoàn cho B khi đủ điều kiện hoàn | **368.000đ** |
| Tiền hàng A khách còn giữ | 552.000đ |
| Phí giao không hoàn theo giả định | 30.000đ |
| Tổng đã thu ban đầu | 950.000đ |
| Tổng đã hoàn sau lần này | 368.000đ |
| Phần tiền còn lại | **582.000đ** |

Phép đối chiếu: `950.000 = 368.000 + 552.000 + 30.000`. Không hoàn 400.000 đồng vì khách không trả đủ 400.000 đồng cho B; cũng không trừ thêm 80.000 đồng vì giỏ còn lại dưới ngưỡng, do ví dụ đã chọn không xét lại quyền sau chấp nhận. Dùng chính sách khác phải nêu rõ cách tính và thông tin đã được khách chấp thuận, không ghép hai cách tính vào một công thức.

Nếu sau đó trả tiếp A và đủ điều kiện hoàn, hoàn thêm 552.000 đồng. Tổng tiền hàng hoàn là 920.000 đồng, không vượt tiền hàng thực trả. Khách vẫn có lịch sử đơn hợp lệ và không tự được dùng KHMOI80 cho tài khoản khác.

### 9.4. Hồ sơ trả gửi lại và khoản hoàn đang chờ

Một hồ sơ trả B được gửi lại cùng mã chỉ có một khoản hoàn mục tiêu 368.000 đồng. Trong khi hoàn đang chờ, phần tiền này đã có nghĩa vụ xử lý; không coi đó là ngân sách hoàn còn trống để tạo yêu cầu thứ hai. Kết quả thanh toán hoàn được báo lặp không làm tổng hoàn thành tăng gấp đôi.

Quyền khách mới không được “giữ lại để chờ hoàn xong rồi tái cấp” trong chính sách mẫu. Lịch sử mua, lượt ưu đãi, phê duyệt trả, hoàn tiền và nhập lại tồn là các kết quả liên quan nhưng độc lập. Hàng trả chỉ trở lại nguồn bán được sau khi qua quyết định nhận/kiểm tra thích hợp; hoàn tiền không tự chứng minh hàng đã bán lại được.

## 10. Dữ liệu để giải thích một quyết định mà không đọc quá mức

Cần lưu đủ để trả lời tại sao đơn này được hoặc không được giảm, với dữ kiện tại lúc ra quyết định. Không cần gom mọi thông tin cá nhân vào một nhật ký ưu đãi.

| Nhóm dữ kiện | Ví dụ cần có | Mục đích |
|---|---|---|
| Chương trình | KHMOI80, phiên bản điều kiện, khoảng hiệu lực | Không dùng điều kiện mới để sửa giao dịch cũ |
| Chủ thể | KH-17 và kết quả xác định chủ thể ở lần xét | Đối chiếu nhiều tài khoản về đúng một quyền |
| Lịch sử căn cứ | Tham chiếu đơn hợp lệ đầu nếu có; kết quả chưa xác định nếu thiếu | Phân biệt khách cũ với lỗi đọc lịch sử |
| Ý định và ứng viên | YD-A, trạng thái, hạn giữ, kết quả phân xử | Không tạo thêm giao dịch vì gửi lại |
| Lượt quyền | Chủ sở hữu lần giữ, thời điểm tiêu dùng/giải phóng, lý do | Chứng minh không cấp trùng |
| Dòng và số tiền | Nền xét ngưỡng, nền phân bổ, giảm 48.000/32.000, phí | Tính giá và tiền hoàn đúng theo dòng |
| Tồn | Dòng hàng và lượng giữ có liên kết cùng ứng viên | Không giữ quyền không gắn giao dịch thực hiện được |
| Cam kết khách | Báo giá đã đồng ý, cấu hình giỏ, lần xác nhận thay đổi | Không tự thu giá mới |
| Tiền và trả | Tham chiếu thanh toán, khoản hoàn, phần đang chờ | Không thu/hoàn lặp và không trộn thực thu với phải thu |
| Ngoại lệ | Loại mâu thuẫn, người/quy trình xử lý, quyết định bù riêng nếu có | Xử lý nhận nhầm và cam kết đã phát sinh có căn cứ |

Dữ liệu xem được phải phù hợp với vai trò. Người hỗ trợ cần giải thích được lý do nhưng không nhất thiết được xem đầy đủ thông tin của mọi tài khoản liên quan. Khi kiểm thử, dùng dữ kiện giả định và mã chủ thể giả, không cần chép thông tin cá nhân thật vào bộ ca.

### 10.1. Theo dõi kết quả để phân biệt lỗi và lạm dụng

Không chỉ đo số tiền ưu đãi đã cấp. Cần phân biệt ít nhất:

- Được giảm đúng một lần trên đơn đầu hợp lệ.
- Bị từ chối vì đã có lịch sử mua đã xác định.
- Đang chờ một ứng viên đầu khác của cùng chủ thể.
- Chưa xác định được chủ thể hoặc không đọc được lịch sử.
- Bị nhận nhầm và được xử lý lại có căn cứ.
- Thanh toán đến muộn sau giải phóng giữ.
- Hai quyền từng được cấp dưới hai chủ thể sau này được liên kết.

Một mức giảm số lượt ưu đãi không tự chứng minh hệ thống tốt hơn nếu số khách mới thật bị chặn tăng mạnh. Một tỷ lệ “nhiều tài khoản” cao cũng không đủ kết luận gian lận. Dữ liệu phải giúp điều chỉnh chính sách và sửa lỗi, không chỉ phục vụ việc từ chối.

## 11. Ma trận tình huống chuyển thành tiêu chí nghiệm thu

Các ca dưới đây sử dụng đúng chính sách mẫu. Trừ khi nói tiếp nối, mỗi ca khởi tạo dữ kiện độc lập; không cộng dồn tiền, tồn hoặc lịch sử giữa các ca.

| Mã | Dữ kiện / hành động | Kết quả quan sát bắt buộc |
|---|---|---|
| KM01 | KH-17 chưa có đơn; nền hàng 1.000.000đ, giao 30.000đ | Dự kiến giảm 80.000đ, tổng 950.000đ; dự kiến chưa tiêu dùng lượt |
| KM02 | Nền hàng 799.999đ, phí giao 50.000đ | Không đạt ngưỡng; phí giao không bù phần hàng thiếu |
| KM03 | Nền hàng đúng 800.000đ, mọi điều kiện khác đủ | Đạt ngưỡng bao gồm ranh giới bằng; giảm đúng 80.000đ |
| KM04 | Tài khoản mới liên kết chủ thể đã có đơn hợp lệ | Không được giảm dù tài khoản chưa đặt đơn nào |
| KM05 | Khách từng mua không đăng nhập; đơn cũ đã được liên kết xác nhận | Lịch sử cũ được dùng xét quyền, không mặc định mới vì chưa có đơn trong tài khoản |
| KM06 | Hai chủ thể khác nhau chung địa chỉ theo dữ kiện đã xác nhận | Xét riêng, không tự chặn người sau vì địa chỉ trùng |
| KM07 | Lịch sử đọc lỗi hoặc đang chờ xác minh | Trạng thái chưa xác định; không tự kết luận đủ quyền, không thu giá khác khi chưa đồng ý |
| KM08 | Hai tài khoản cùng KH-17 đồng thời gửi hai ý định có mã | Tối đa một ứng viên đầu và một lượt giữ còn hiệu lực; ứng viên còn lại có kết quả rõ |
| KM09 | Ý định YD-A được gửi lại ba lần trong khi đang xử lý | Một ứng viên, một lần giữ từng lượng, cùng hạn hiệu lực; không nhân số lần đặt |
| KM10 | A giữ ứng viên đầu, B cùng chủ thể gửi đơn không mã | B không được chấp nhận vượt qua khi A chưa được phân xử; không âm thầm làm A mất quyền đã giữ |
| KM11 | Đơn đầu hợp lệ được chấp nhận không dùng mã, rồi khách thử dùng mã ở đơn hai | Từ chối theo điều kiện không còn mới; không ghi khống lần giảm ở đơn đầu |
| KM12 | Đủ quyền nhưng thiếu món cuối trước chấp nhận | Không có đơn hợp lệ giả; phần giữ chưa thành cam kết được giải phóng đúng; không tiêu dùng lượt |
| KM13 | Hủy ứng viên trước chấp nhận và gửi lại lệnh hủy | Giải phóng đúng một lần; không tăng số lượt hoặc lượng tồn |
| KM14 | Giữ hết hạn, chưa có đơn hợp lệ khác; khách gửi ý định mới | Xét lại cả lịch sử, quyền, giá và tồn; không mặc định dùng dữ liệu cũ |
| KM15 | Giữ hết hạn, tiền 950.000đ đến muộn khi quyền/hàng không còn | Không tự chấp nhận đơn giảm trùng; đối chiếu tiền và xử lý ngoại lệ, không tự thu thêm |
| KM16 | Thông báo trả 950.000đ được gửi lặp sau chấp nhận DH-A | Một đơn, một lượt tiêu dùng và một kết quả thu tương ứng; không giữ thêm hàng |
| KM17 | A đang giữ, khách sửa giỏ xuống 700.000đ tiền hàng | Không giữ giảm 80.000đ trái ngưỡng; báo giá mới và xác nhận lại trước chấp nhận |
| KM18 | COD được chấp nhận với tổng 950.000đ | Lượt tiêu dùng và lịch sử đã có đơn; tiền là phải thu, chưa bị ghi thành đã thu |
| KM19 | Đơn hợp lệ bị hủy sau chấp nhận | Không xóa lịch sử hoặc tự phục hồi lượt; tiền xử lý theo thực thu/nghĩa vụ đã chốt |
| KM20 | DH-A trả riêng B theo mục 9 | Hoàn 368.000đ khi đủ điều kiện; A còn 552.000đ, phí 30.000đ; không xét lại ngưỡng |
| KM21 | Hồ sơ trả B gửi lại lúc hoàn còn chờ | Không tạo thêm khoản 368.000đ; theo dõi đúng khoản đang chờ của hồ sơ |
| KM22 | DH-A sau trả B tiếp tục trả A hợp lệ | Tổng hoàn tiền hàng tối đa 920.000đ theo dữ kiện; không cấp lại quyền khách mới |
| KM23 | Hai hồ sơ chủ thể vừa được liên kết khi cùng đang giữ ứng viên | Rà soát về một ứng viên theo quy tắc; không cho cả hai tiếp tục tự động như hai khách mới |
| KM24 | Liên kết sau khi cả hai giao dịch từng được chấp nhận | Giữ lịch sử cam kết, chuyển ngoại lệ/ngăn cấp thêm; không tự sửa giá hay trừ tiền hoàn của đơn khác |

Khi chuyển bảng thành ca thực thi, cần cung cấp trạng thái đầu, thứ tự sự kiện và bằng chứng đầu ra cho từng ca. Riêng KM08, KM10 và KM15 phải kiểm tra kết quả quyền, tồn, đơn và tiền đồng thời. Chỉ chụp màn hình “mã đã dùng” không đủ chứng minh toàn bộ giao dịch đúng.

## Lỗi thường gặp và cách sửa

| Cách mô tả dễ sai | Hệ quả trong giao dịch e-commerce | Hướng sửa |
|---|---|---|
| “Tài khoản mới thì được mã” | Cùng chủ thể nhận nhiều lần; tài khoản mới của khách cũ lọt điều kiện | Chốt đơn vị chủ thể và nguồn lịch sử cần xét |
| “Trùng địa chỉ là một khách” | Chặn người mua thật trong gia đình/văn phòng | Tách dấu hiệu kiểm tra khỏi kết luận cùng chủ thể; có xử lý nhận nhầm |
| “Chưa thấy đơn là chưa mua” | Lỗi lịch sử trở thành cấp quyền sai | Phân biệt rỗng thật, không tải được và chưa xác minh |
| Chỉ kiểm tra khi nhập mã | Hai checkout cùng qua kiểm tra rồi cùng tiêu dùng | Phân xử khi giữ và kiểm tra lại khi chấp nhận; có kết quả cạnh tranh rõ |
| Chỉ khóa đơn có mã | Đơn không mã vượt qua làm mâu thuẫn điều kiện “đơn đầu” | Bao phủ mọi ứng viên đầu hoặc đổi chính sách sang nghĩa khác rõ ràng |
| Dùng số đơn nhỏ nhất | Nháp bỏ dở hoặc thứ tự sinh mã quyết định sai quyền | Dùng mốc nghiệp vụ được chấp nhận với quy tắc phân xử |
| Gửi lại là giữ thêm 10 phút | Quyền và tồn bị chiếm kéo dài bởi các lần thử lại | Cùng ý định giữ nguyên hạn; gia hạn nếu có phải là quyết định riêng |
| Tiền đến là chấp nhận đơn ngay | Tiền muộn vượt quyền/tồn, nhận hai đơn giảm | Đối chiếu ứng viên, hạn giữ và kết quả hiện có trước khi chấp nhận |
| Đơn đầu không dùng mã vẫn cho đơn sau | Trái chính sách “đơn đầu”, số liệu lịch sử và mã lẫn nhau | Tách trạng thái khách mới khỏi số lượt mã đã tiêu dùng |
| Hủy/hoàn là xóa cờ đã mua | Khách được cấp lại nhiều lần; lịch sử sai | Giữ lịch sử; bù đắp riêng nếu chính sách cho phép |
| Hoàn B theo giá 400.000đ | Hoàn hơn số thực trả của dòng 32.000đ | Dùng phân bổ 32.000đ giảm và tiền hàng thực trả 368.000đ |
| Giỏ còn dưới ngưỡng thì trừ lại toàn mã | Áp chính sách sau mua không được chọn; hoàn tiền bị thiếu | Dùng đúng phiên bản và quy tắc sau mua; không trộn thu hồi với bảo lưu |
| Gộp tài khoản rồi sửa giá cũ | Cam kết khách và số đối soát bị thay ngược | Ghi dữ kiện tại quyết định, phân xử ngoại lệ, không truy thu tự động |
| Báo COD đã thu khi chấp nhận | Số thực thu, khoản hoàn và nghĩa vụ đối soát sai | Tách phải thu/đã thu/hoàn đang chờ/hoàn xong |

## Bài thực hành

Mỗi bài độc lập, không sử dụng lịch sử hoặc khoản tiền của bài khác. Người học tự trả lời trước khi mở phần đối chiếu.

### Bài 1. Chọn đúng người và đúng nghĩa của “đầu tiên”

Cửa hàng quảng bá: “Giảm 80.000 đồng cho khách mới, đơn đầu từ 800.000 đồng”. Dùng chính sách KHMOI80 trong bài.

- TK-1 vừa tạo, đã được xác nhận thuộc KH-X. KH-X từng có một đơn COD hợp lệ đã được chấp nhận nhưng chưa giao.
- TK-2 và TK-3 thuộc hai chủ thể khác nhau đã xác định, cùng địa chỉ nhận ở một ký túc xá. Cả hai chưa có đơn hợp lệ.
- TK-4 thuộc KH-Y. Lịch sử mua của KH-Y hiện không đọc được.
- TK-5 thuộc KH-Z. KH-Z từng tạo ba đơn nháp bỏ dở, chưa có ứng viên giữ hoặc đơn hợp lệ.

Yêu cầu:

1. Xếp mỗi trường hợp vào đủ điều kiện lịch sử, không đủ hoặc chưa xác định. Chưa cần xét giá/tồn.
2. Nêu vì sao “TK-1 mới tạo” và “COD chưa thu tiền” không đủ để cho lại quyền theo chính sách mẫu.
3. Viết thông báo ngắn cho KH-Y mà không tuyên bố khách gian lận hoặc tự chuyển sang giá cao hơn.
4. Nêu thêm dữ kiện cần kiểm tra trước khi thực sự chấp nhận đơn của TK-5.

<details>
<summary>Đối chiếu bài 1</summary>

1. TK-1 không đủ theo lịch sử: đã có đơn COD hợp lệ được chấp nhận của cùng KH-X. TK-2 và TK-3 đủ điều kiện lịch sử xét riêng; địa chỉ chung không tự gộp. TK-4 chưa xác định, không phải đủ quyền. TK-5 đủ điều kiện lịch sử vì ba đơn nháp chưa được chấp nhận không phải ba lần mua.
2. Đơn vị xét là chủ thể KH-X, không phải tài khoản. Mốc COD là chấp nhận đơn theo quy trình, không phải lúc thu tiền; tiền còn là phải thu nhưng lịch sử đầu đã hình thành.
3. Ví dụ: “Chưa xác minh được điều kiện khách mới của bạn. Bạn có thể chờ kiểm tra trước khi đặt; mọi thay đổi giá cần bạn xác nhận.” Thông báo không lộ hồ sơ người khác và không tự chốt giá không ưu đãi.
4. Cần xét phạm vi/chủ thể đã xác định, hiệu lực chương trình, ngưỡng và dòng đủ điều kiện, ưu đãi khác, ứng viên đầu cạnh tranh, quyền, tồn và giá khách đồng ý. Đủ lịch sử mới chỉ là một điều kiện.

</details>

### Bài 2. Hai ứng viên và tiền đến sau hết hạn

KH-M chưa có đơn hợp lệ, có hai tài khoản đã liên kết. Giỏ mỗi bên có hàng đủ điều kiện 900.000 đồng, phí giao 20.000 đồng, được giảm 80.000 đồng khi hợp lệ. Không có ưu đãi khác.

- YD-1 được giữ trước, hạn 14:10; lần gửi lại lúc 14:05 vẫn cùng ý định.
- YD-2 đến lúc 14:06 và khách chọn không dùng mã để “đặt nhanh”.
- Nhánh A: YD-1 không trả tiền, hết hạn và đã giải phóng; YD-2 gửi ý định mới khi điều kiện vẫn đủ, được giữ và chấp nhận hợp lệ với mã.
- Sau khi YD-2 đã được chấp nhận, khoản 840.000 đồng gắn YD-1 đến muộn.

Yêu cầu:

1. Tính tổng có mã và không mã.
2. Quyết định với YD-2 lúc 14:06; có được nhận đơn không mã vượt qua hay không?
3. Lần gửi lại YD-1 có gia hạn đến 14:15 không? Vì sao?
4. Sau khi YD-2 đã tiêu dùng quyền, xử lý tiền YD-1 đến muộn cần bảo toàn những gì? Có được tự nhận thêm đơn giảm hoặc thu bù 80.000 đồng không?

<details>
<summary>Đối chiếu bài 2</summary>

1. Có mã: 900.000 − 80.000 + 20.000 = 840.000 đồng. Không mã: 920.000 đồng.
2. Không chấp nhận YD-2 vượt qua ứng viên YD-1 còn hiệu lực theo chính sách mẫu, kể cả không mã. Cho xem/sửa giỏ hoặc chọn xử lý ứng viên cũ theo quy tắc; không thu tiền trên giả định YD-2 đã được nhận.
3. Không. Cùng ý định giữ nguyên hạn 14:10. Cho gia hạn chỉ vì gửi lại sẽ tạo cách giữ quyền/tồn kéo dài và làm sai phân xử.
4. YD-2 đã là đơn hợp lệ đầu và đã tiêu dùng một lượt. YD-1 không được hồi sinh quyền hoặc tồn tự động. Phải đối chiếu khoản 840.000 đồng đúng ý định, ghi nhận ngoại lệ tiền đến muộn và xử lý phương án được phép, chẳng hạn hoàn số đã nhận nếu không thể thực hiện. Không tự nhận thêm đơn giảm, không lấy 840.000 đồng làm đủ cho đơn giá 920.000 đồng, không tự thu thêm 80.000 đồng. Trạng thái và khoản xử lý phải ổn định khi thông báo được gửi lặp.

</details>

### Bài 3. Trả một phần nhưng không có lần “khách mới” thứ hai

Dùng chính sách mẫu không xét lại ngưỡng sau chấp nhận. KH-P mua đơn đầu hợp lệ:

| Dòng | Tiền hàng đủ điều kiện |
|---|---:|
| C | 750.000đ |
| D | 250.000đ |
| Phí giao | 25.000đ |

Cả C và D nhận phân bổ mã 80.000 đồng theo tỷ trọng tiền hàng. Khách đã trả đủ, nhận đủ hàng. Sau đó được duyệt trả riêng C, phí giao không hoàn theo giả định; khoản hoàn C còn đang chờ. Khách mở tài khoản mới đã được xác nhận cùng KH-P và gửi lại hồ sơ trả C vì chưa nhận tiền.

Yêu cầu:

1. Tính phần giảm và tiền thực trả cho C, D; đối chiếu tổng ban đầu.
2. Tính khoản hoàn C và phần tiền còn lại sau khi hoàn xong.
3. Vì sao không trừ lại toàn bộ mã khi chỉ còn D dưới ngưỡng?
4. Mô tả số khoản hoàn khi hồ sơ được gửi lại lúc đang chờ, và quyền ưu đãi của tài khoản mới.
5. Nếu sau đó D cũng được trả hợp lệ, tổng tiền hàng hoàn tối đa là bao nhiêu trong dữ kiện này?

<details>
<summary>Đối chiếu bài 3</summary>

1. C nhận 80.000 × 750.000 / 1.000.000 = 60.000 đồng; thực trả 690.000 đồng. D nhận 20.000 đồng; thực trả 230.000 đồng. Tổng hàng 920.000 cộng phí giao 25.000 bằng 945.000 đồng đã trả.
2. Hoàn C 690.000 đồng khi đủ điều kiện. Sau hoàn còn 230.000 tiền D và 25.000 phí giao, tổng 255.000 đồng. Đối chiếu 945.000 = 690.000 + 255.000.
3. Vì chính sách mẫu bảo lưu kết quả sau chấp nhận và không xét lại ngưỡng. Không được ghép chính sách thu hồi giảm vào một ca đã chọn bảo lưu.
4. Một khoản hoàn mục tiêu 690.000 đồng gắn cùng hồ sơ C; gửi lại không tạo khoản thứ hai, phần đang chờ vẫn được tính là nghĩa vụ đang xử lý. Tài khoản mới cùng KH-P không tạo khách mới và không cấp lại KHMOI80.
5. Nếu trả D đủ điều kiện, hoàn thêm 230.000 đồng, tổng tiền hàng hoàn 920.000 đồng. Phí 25.000 đồng vẫn không hoàn theo giả định; lịch sử khách mới không phục hồi chỉ vì mọi hàng đã trả.

</details>

### Bài 4. Thiết kế xử lý liên kết sau cam kết và hoàn đang chờ

Dữ kiện độc lập: cửa hàng vẫn dùng KHMOI80 và quy tắc sau chấp nhận của mục 3. Hai hồ sơ KH-U và KH-V trước đó chưa được nhận diện cùng chủ thể, đã hình thành hai đơn dưới dữ kiện lúc đó:

- `DH-U` được chấp nhận có mã, đã thu đủ và giao đủ: E 800.000đ, F 200.000đ, phí giao 35.000đ; giảm 80.000đ phân bổ theo tỷ trọng hàng. Không có giảm khác.
- `DH-V` được chấp nhận COD có mã: tiền hàng đủ điều kiện 900.000đ, phí giao 30.000đ; chưa thu và chưa giao; lượng hàng cho đơn đang được giữ thực hiện. Không có yêu cầu hủy.
- Sau hai mốc chấp nhận, cửa hàng mới xác nhận KH-U và KH-V cùng chủ thể KH-Q. Chính sách xử lý nhận diện muộn của bài bảo toàn cam kết, chuyển ngoại lệ và không truy thu tự động; quyền bù mới chỉ có nếu được phê duyệt riêng.
- Cùng lúc, khách được duyệt trả F của DH-U. Phí giao 35.000đ không hoàn; hồ sơ `TRA-F` có một khoản hoàn đang xử lý và bị gửi lại. Hàng F đã nhận ở khu kiểm tra, chưa được cho bán lại.

Yêu cầu:

1. Dựng bảng quyết định sau liên kết cho lịch sử, giá hai đơn, quyền tương lai, tồn và ngoại lệ; nêu điều gì không được làm tự động.
2. Tính phần giảm E/F, số đã thu DH-U, mục tiêu hoàn F và tiền ròng khi hoàn thành công; đối chiếu tiền còn giữ theo dòng.
3. Tính phải thu COD của DH-V và thực thu hiện tại. Có được bù 80.000đ “cấp trùng” vào tiền hoàn F hoặc hoàn tiền COD chưa thu không?
4. Viết ít nhất bốn tiêu chí Given–When–Then phủ liên kết gửi lại, TRA-F gửi lại khi chờ, thông báo hoàn lặp và một tài khoản khác của KH-Q xin lượt mới.
5. Chọn các tham chiếu tối thiểu cho hồ sơ ngoại lệ và viết một thông báo chờ xử lý không tiết lộ thông tin của tài khoản kia.

<details>
<summary>Đối chiếu bài 4</summary>

1. Bảng quyết định mẫu bảo toàn căn cứ lịch sử, không làm hai lần cấp từng xảy ra biến mất:

   | Phạm vi | Quyết định sau liên kết | Điều không tự thực hiện |
   |---|---|---|
   | Lịch sử | Giữ hai đơn và dữ kiện lúc chấp nhận, liên kết về KH-Q | Xóa một đơn cho có vẻ chỉ có một lượt |
   | Giá cam kết | Giữ nguyên giá DH-U/DH-V đã được đồng ý | Truy thu hoặc sửa ngược phân bổ |
   | Quyền tương lai | KH-Q đã có đơn; chặn cấp thêm KHMOI80, mở hồ sơ ngoại lệ | Cấp lại vì đổi tài khoản hoặc hoàn F |
   | Hàng DH-V | Giữ lượng dành thực hiện vì chưa có quyết định hủy | Giải phóng chỉ vì hồ sơ vừa gộp |
   | Hàng F | Đã nhận ở khu kiểm tra, chưa khả dụng bán | Nhập bán chỉ vì hoàn tiền xong |
   | Xử lý ngoại lệ | Lưu hai lượt từng tiêu dùng và chuyển đúng thẩm quyền | Gán gian lận, bù trừ chéo tiền hay cấp bù chưa duyệt |

2. E nhận 80.000 × 800.000 / 1.000.000 = 64.000đ giảm, thực trả 736.000đ; F nhận 16.000đ giảm, thực trả 184.000đ. DH-U đã thu `736.000 + 184.000 + 35.000 = 955.000đ`. Mục tiêu TRA-F là 184.000đ duy nhất. Khi chờ, thành công hoàn vẫn 0đ, nghĩa vụ chờ 184.000đ; khi hoàn thành công, tiền ròng `955.000 − 184.000 = 771.000đ = 736.000 E + 35.000 phí`. Không xét lại ngưỡng của E và không trừ khoản giảm bên DH-V.
3. DH-V phải thu `900.000 − 80.000 + 30.000 = 850.000đ`; thực thu 0đ. Không có khoản COD đã nhận để ghi hoàn. Không khấu trừ thêm 80.000đ vào TRA-F: việc nhận diện muộn không tự tạo nghĩa vụ truy thu, và khoản hoàn F được tính từ cam kết DH-U. Nếu có quyết định xử lý riêng sau này thì phải có căn cứ/phạm vi, không sửa phép tính đang được duyệt.
4. Bộ ca tối thiểu: **Given** đã liên kết KH-Q, **When** gửi lại yêu cầu liên kết, **Then** vẫn hai tham chiếu đơn gốc, một kết quả liên kết, không cộng thêm lịch sử/giải phóng hàng. **Given** TRA-F đang chờ 184.000đ, **When** gửi lại hồ sơ, **Then** cùng khoản hoàn, chờ 184.000đ chứ không 368.000đ. **Given** khoản đó đang chờ, **When** xác nhận thành công hai lần, **Then** tổng thành công 184.000đ, chờ 0đ, tiền ròng DH-U 771.000đ; F vẫn chờ kiểm tra nếu chưa có quyết định nhập bán. **Given** tài khoản khác đã liên kết KH-Q, **When** xin KHMOI80 ở đơn mới, **Then** không cấp thêm vì lịch sử khách, không vì số lần đăng nhập; báo giá khác chỉ được chấp nhận sau khi khách đồng ý.
5. Cần mã kết quả liên kết KH-U/KH-V → KH-Q, thời điểm/quy trình xác nhận, tham chiếu hai đơn và bản chính sách lúc chốt, hai lượt lịch sử, khoản thu DH-U, hồ sơ TRA-F/khoản hoàn và trạng thái, phải thu DH-V cùng lượng hàng đang thực hiện, người/quy trình có quyền quyết định ngoại lệ. Không cần sao chép toàn bộ địa chỉ, phương tiện trả tiền hoặc thông tin tài khoản kia vào ghi chú cho khách. Thông báo ví dụ: “Yêu cầu trả F của bạn đã được ghi nhận; khoản hoàn 184.000đ đang được xử lý. Việc kiểm tra điều kiện ưu đãi không tạo thêm khoản thu hoặc thay đổi giá đã xác nhận.”

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chưa dùng mã không đồng nghĩa còn là khách mới theo chính sách đơn đầu được chấp nhận?
2. Một địa chỉ giao chung và hai tài khoản đã liên kết khác nhau thế nào khi xác định chủ thể?
3. Vì sao cơ chế phân xử phải nhìn cả đơn không mã, không chỉ hai lần nhập KHMOI80?
4. Nếu lần gửi lại kéo dài hạn giữ, điều kiện nghiệp vụ nào bị phá dù số lượt vẫn chỉ là một?
5. Vì sao COD có thể tiêu dùng quyền khi thực thu vẫn bằng 0đ, nhưng chưa thể phát sinh hoàn tiền đã thu?
6. Sau khi hoàn hết tiền hàng, vì sao không tự xóa lịch sử đầu hoặc nhập mọi hàng trả vào tồn bán được?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. “Khách mới” đọc lịch sử đơn hợp lệ; “chưa dùng mã” đọc lượt giảm. Đơn đầu không mã vẫn kết thúc điều kiện lịch sử, dù không có khoản giảm nào để ghi tiêu dùng. Gộp hai sổ làm cấp sai vào đơn thứ hai.
2. Địa chỉ trùng chỉ là dấu hiệu, có thể thuộc gia đình hoặc văn phòng nhiều người; không đủ tự gộp. Liên kết đã xác nhận là căn cứ các tài khoản dùng chung chủ thể và lịch sử theo quy trình. Khi thiếu dữ kiện phải giữ kết quả chưa xác định, không suy đoán theo hướng có lợi hay bất lợi.
3. Một đơn không mã vẫn có thể là đơn hợp lệ đầu. Nếu cho vượt qua ứng viên đang giữ mã, cửa hàng tạo đồng thời hai lời khẳng định mâu thuẫn về cùng “đơn đầu”. Chính sách khác có thể không chặn, nhưng phải đổi định nghĩa và tiêu chí nhất quán.
4. Cùng ý định được giữ lại quyền ưu tiên và hàng lâu hơn cam kết chỉ nhờ thử lại; ứng viên khác bị chờ quá hạn. Phải giữ nguyên hạn gốc và trạng thái hiện có. Một quyết định gia hạn hợp lệ, nếu chính sách có, cần căn cứ riêng chứ không ẩn trong gửi lại.
5. Mốc quyền COD là chấp nhận đơn theo chính sách, còn dòng tiền đợi thu thật. Đơn 950.000đ lúc đó có phải thu 950.000đ và thực thu 0đ. Hoàn tiền đã thu đòi có khoản nhận và nghĩa vụ hoàn thích hợp, không lấy giá trị đơn thay cho số đã nhận.
6. Hoàn phản ánh tiền, không xóa sự kiện cửa hàng từng chấp nhận đơn. Theo chính sách mẫu khách vẫn có lịch sử đầu. Hàng trả có thể chưa nhận hoặc không đủ chất lượng; chỉ quyết định nhận/kiểm tra và nhập bán thích hợp mới thay đổi khả dụng, không phải thông báo hoàn thành công.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ chủ thể xét quyền, phạm vi lịch sử và căn cứ liên kết tài khoản; địa chỉ trùng không tự gộp.
- [ ] Phân biệt lịch sử rỗng thật, lỗi đọc và chưa xác minh bằng kết quả kiểm thử riêng.
- [ ] Định nghĩa sự kiện đơn hợp lệ cho trả trước và COD; đơn nháp không kết thúc quyền nếu chưa đạt mốc.
- [ ] Kiểm chứng đơn đầu không mã làm mất điều kiện lịch sử mà không ghi khống khoản giảm.
- [ ] Kiểm thử hai tài khoản cùng chủ thể: một ứng viên đầu/lượt giữ, bao gồm nhánh ứng viên thứ hai không mã.
- [ ] Gửi lại cùng ý định không tạo giữ, thu hay ứng viên mới và không thay hạn gốc.
- [ ] Khi tranh món cuối hoặc thất bại giữ, theo dõi đúng lượng/quyền đã giải phóng và phần còn chờ phân xử.
- [ ] Tiền đến muộn không hồi sinh quyền/tồn hoặc tự thu bù khi báo giá khác chưa được chấp thuận.
- [ ] Đối chiếu giảm 48.000/32.000 và tổng 950.000đ của case, không phân bổ vào phí giao.
- [ ] Trả B hoàn mục tiêu 368.000đ duy nhất, kể cả lúc đang chờ; sau thành công tiền ròng khớp 582.000đ.
- [ ] Liên kết sau chấp nhận giữ cam kết và lịch sử ngoại lệ, chặn cấp thêm; không tự khấu trừ chéo hoặc hủy đơn.
- [ ] Tách tiền đã thu/phải thu/hoàn đang chờ/hoàn thành công và tồn kiểm tra/bán được; thông báo không lộ dữ liệu tài khoản khác.

## Kết luận

Phân tích ưu đãi khách mới cần nối được bốn phần: **chủ thể đúng, mốc đơn đầu đúng, một lượt được phân xử nhất quán và tiền theo dòng được bảo toàn sau mua**. Chỉ kiểm tra tài khoản hoặc mã chưa dùng sẽ bỏ sót các đơn đồng thời, tài khoản liên kết, COD, tiền đến muộn và hoàn từng phần.

Một đặc tả dùng được phải nói rõ ai được hưởng, lúc nào quyền chỉ là dự kiến, ứng viên nào đang giữ, sự kiện nào tiêu dùng quyền và trường hợp nào cần giải quyết ngoại lệ. Mỗi quyết định sau đó phải giải thích được bằng lịch sử tại lúc chốt, không bằng việc sửa ngược giá hoặc xóa dấu vết để làm dữ liệu có vẻ nhất quán.

## Tài liệu tham khảo

1. [Shopify Help Center — Discount codes FAQ](https://help.shopify.com/en/manual/discounts/discounts-faq). Tra cứu giới hạn lượt, trạng thái giữ mã khi checkout chưa kết thúc và lưu ý về khách mua lần đầu trong phân khúc; dùng để nhận diện điểm phải đối chiếu giữa điều kiện chương trình và khả năng sản phẩm.
2. [Shopify Help Center — Managing customers: Merging customer profiles](https://help.shopify.com/en/manual/customers/manage-customers#merging-customer-profiles). Tra cứu quản lý/gộp hồ sơ và lịch sử liên quan, làm căn cứ đặt câu hỏi về liên kết chủ thể thay vì coi mỗi tài khoản là một khách độc lập.
3. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn toàn bộ/một phần, số tiền hoàn theo giao dịch và lựa chọn nhập lại tồn, để phân biệt kết quả tiền với kết quả hàng.

Các nguồn trên là tài liệu sản phẩm chính thức để đối chiếu nghiệp vụ, không quy định toàn bộ chính sách KHMOI80. Mốc chấp nhận COD, khoảng giữ 10 phút, cách phân xử ứng viên và việc bảo lưu giảm sau trả hàng là **giả định của bài**; phải xác nhận yêu cầu và khả năng triển khai thực tế, không suy ra mặc định Shopify đã bảo đảm toàn bộ cơ chế mẫu.
