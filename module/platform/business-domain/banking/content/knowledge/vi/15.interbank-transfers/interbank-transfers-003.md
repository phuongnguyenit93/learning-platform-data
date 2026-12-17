# Thông tin người hưởng và ngân hàng hưởng

Trong chuyển tiền liên ngân hàng, thông tin người hưởng và ngân hàng hưởng quyết định tiền được định tuyến đến đúng tổ chức nhận và được ghi có cho đúng người thụ hưởng. Một lệnh có số tiền, tài khoản nguồn và chữ ký hợp lệ vẫn có thể bị từ chối, trả lại hoặc chuyển nhầm nếu số tài khoản đích, tên người hưởng, mã ngân hàng hoặc loại định danh không chính xác.

Ngân hàng chuyển cần kiểm tra đồng thời ba lớp thông tin:

- **Người hưởng:** chủ thể dự kiến nhận tiền, được định danh bằng tên và thông tin nhận tiền phù hợp.
- **Tài khoản/định danh nhận:** số tài khoản, IBAN, số thẻ hoặc bí danh thanh toán được kênh chuyển tiền hỗ trợ.
- **Ngân hàng hưởng:** tổ chức nhận tiền, mã định tuyến và thông tin chi nhánh/trung gian nếu tuyến thanh toán yêu cầu.

Tên ngân hàng hiển thị trên màn hình không thay thế mã định tuyến. Tên người hưởng cũng không thay thế số tài khoản hoặc định danh nhận. Ngân hàng phải xác định trường nào là bắt buộc theo từng loại chuyển tiền, kiểm tra tính nhất quán giữa các trường và lưu lại dữ liệu đã được khách hàng xác nhận.

## 1. Vai trò của thông tin người hưởng và ngân hàng hưởng

Trong một giao dịch chuyển tiền liên ngân hàng, khách hàng ra lệnh cho ngân hàng chuyển trích tiền từ tài khoản nguồn và gửi tiền qua hệ thống thanh toán. Ngân hàng hưởng nhận thông điệp, xác định tài khoản đích và ghi có cho người hưởng theo quy tắc của tuyến thanh toán.

Các chủ thể cần phân biệt:

| Chủ thể | Vai trò nghiệp vụ |
|---|---|
| Người chuyển tiền | Người ra lệnh hoặc chủ thể có quyền yêu cầu trích tiền |
| Chủ tài khoản nguồn | Chủ thể có số dư bị ghi nợ; có thể khác người lập lệnh trong giao dịch doanh nghiệp |
| Ngân hàng chuyển | Ngân hàng tiếp nhận lệnh, kiểm tra, ghi nợ và gửi thanh toán |
| Ngân hàng hưởng | Ngân hàng nhận thông điệp thanh toán và xử lý ghi có cho người hưởng |
| Người hưởng | Cá nhân/tổ chức dự kiến nhận tiền |
| Ngân hàng trung gian/đại lý | Tổ chức tham gia định tuyến hoặc quyết toán trong một số tuyến thanh toán quốc tế |
| Hệ thống thanh toán | Mạng lưới hoặc cơ chế chuyển thông điệp, bù trừ và quyết toán giữa các tổ chức |

Không phải giao dịch nào cũng có ngân hàng trung gian. Với một số tuyến nội địa, ngân hàng chuyển gửi trực tiếp qua mạng thanh toán đến ngân hàng hưởng. Với một số giao dịch quốc tế, có thể cần một hoặc nhiều ngân hàng đại lý để chuyển tiền giữa các đồng tiền hoặc khu vực.

### Người hưởng không nhất thiết là người gửi yêu cầu

Với tài khoản cá nhân, người chuyển tiền thường tự lập lệnh. Với doanh nghiệp, người lập lệnh, người ký, người duyệt và chủ tài khoản nguồn có thể là các vai trò khác nhau. Người hưởng là bên thứ ba theo hóa đơn, hợp đồng hoặc nghĩa vụ thanh toán.

Ngân hàng cần xác minh người lập/ký lệnh có quyền sử dụng tài khoản nguồn và phê duyệt đúng hạn mức. Việc xác minh người hưởng và ngân hàng hưởng là một phần khác của kiểm soát lệnh; không thể thay thế kiểm tra quyền của người chuyển.

## 2. Các trường thông tin cần thu thập

Bộ trường cần thiết phụ thuộc loại thanh toán, quốc gia, đồng tiền, hệ thống thanh toán và quy định áp dụng. Không yêu cầu tất cả trường cho mọi giao dịch; cũng không bỏ qua trường bắt buộc chỉ vì giao diện hiện tại không có chỗ nhập.

### Chuyển tiền nội địa

| Trường | Nội dung | Quy tắc kiểm tra |
|---|---|---|
| Tên người hưởng | Tên cá nhân hoặc tên pháp nhân đứng tên tài khoản nhận | Kiểm tra theo kết quả xác nhận tên nếu dịch vụ hỗ trợ; không tự sửa theo suy đoán |
| Số tài khoản hưởng | Số tài khoản tại ngân hàng nhận | Kiểm tra định dạng, độ dài theo ngân hàng/kênh và trạng thái hợp lệ nếu có dịch vụ tra cứu |
| Ngân hàng hưởng | Tên tổ chức nhận tiền | Chọn từ danh mục ngân hàng được hỗ trợ, không chỉ nhập tên tự do |
| Mã ngân hàng/mã thành viên | Mã định danh ngân hàng trong mạng thanh toán tương ứng | Phải ánh xạ đúng tổ chức nhận và có hiệu lực tại ngày giao dịch |
| Chi nhánh | Chi nhánh mở tài khoản hoặc điểm xử lý nếu tuyến yêu cầu | Không bắt buộc nếu mạng thanh toán định tuyến theo mã ngân hàng và số tài khoản |
| Loại định danh nhận | Tài khoản, thẻ, số điện thoại/bí danh hoặc loại khác được hỗ trợ | Xác định rõ loại để không gửi nhầm số thẻ như số tài khoản |
| Đồng tiền | Đồng tiền ghi nợ và đồng tiền nhận | Kiểm tra tuyến có hỗ trợ và xác định có cần quy đổi |
| Số tiền | Số tiền chuyển | Kiểm tra số dương, giới hạn, độ chính xác và đồng tiền |
| Nội dung chuyển tiền | Tham chiếu hóa đơn, hợp đồng hoặc mục đích | Theo giới hạn ký tự và quy tắc của kênh; tránh thông tin nhạy cảm không cần thiết |
| Mã tham chiếu | Mã giao dịch do ngân hàng chuyển tạo | Dùng để tra soát, chống xử lý trùng và liên kết trạng thái |

### Chuyển tiền quốc tế

Giao dịch quốc tế có thể yêu cầu thêm:

- Tên người hưởng theo hồ sơ ngân hàng nhận.
- Số tài khoản hoặc IBAN nếu quốc gia/tuyến sử dụng IBAN.
- Địa chỉ người hưởng hoặc thông tin định danh theo quy định tuyến.
- Tên ngân hàng hưởng, địa chỉ ngân hàng và mã BIC/SWIFT khi cần.
- Ngân hàng trung gian/đại lý và mã định tuyến tương ứng nếu tuyến yêu cầu.
- Đồng tiền chuyển, đồng tiền nhận, tỷ giá và lựa chọn phân bổ phí.
- Mục đích thanh toán và chứng từ hỗ trợ nếu quy định hoặc chính sách yêu cầu.

IBAN không được sử dụng ở mọi quốc gia. Một số quốc gia dùng số tài khoản nội địa và mã ngân hàng riêng. BIC/SWIFT định danh tổ chức hoặc điểm tham gia mạng SWIFT, nhưng không thay thế số tài khoản người hưởng. Phải dùng đúng định dạng và quy tắc của quốc gia/tuyến thanh toán.

### Không trộn lẫn số tài khoản, số thẻ và bí danh

Một người có thể có số tài khoản, số thẻ và số điện thoại liên kết để nhận tiền. Các định danh này không tương đương:

- Số tài khoản được dùng khi tuyến thanh toán yêu cầu tài khoản ngân hàng.
- Số thẻ chỉ được dùng nếu dịch vụ chuyển tiền hỗ trợ chuyển đến thẻ.
- Số điện thoại/bí danh chỉ được dùng nếu đã được đăng ký và ánh xạ hợp lệ với tài khoản nhận trong dịch vụ tương ứng.

Nếu khách hàng chọn loại định danh là số điện thoại nhưng nhập số tài khoản, hệ thống không được tự suy đoán loại dữ liệu. Phải yêu cầu chọn đúng loại hoặc tra cứu lại theo dịch vụ hỗ trợ.

## 3. Kiểm tra tên người hưởng

Tên người hưởng là thông tin quan trọng để khách hàng nhận biết bên nhận và hỗ trợ ngân hàng xử lý sai khác. Tuy nhiên, cách xác nhận tên phụ thuộc dịch vụ tra cứu của ngân hàng hưởng và mạng thanh toán. Không phải mọi tuyến đều cung cấp chức năng xác nhận tên theo thời gian thực.

### Kết quả xác nhận tên

Nếu dịch vụ xác nhận người hưởng được hỗ trợ, kết quả có thể được phân loại theo quy tắc của nhà cung cấp:

| Kết quả | Ý nghĩa | Cách xử lý |
|---|---|---|
| Khớp | Tên truy vấn phù hợp với tên tài khoản nhận theo quy tắc dịch vụ | Hiển thị thông tin đã xác nhận và cho phép tiếp tục nếu các điều kiện khác đạt |
| Khớp một phần/gần khớp | Có khác biệt về thứ tự, dấu, viết tắt hoặc dữ liệu tên | Hiển thị cảnh báo và yêu cầu người chuyển xác nhận; chuyển kiểm tra nếu sai khác trọng yếu |
| Không khớp | Tên truy vấn không phù hợp với tài khoản được tra cứu | Không tự bỏ qua; yêu cầu kiểm tra lại số tài khoản/tên hoặc từ chối theo chính sách |
| Không tìm thấy tài khoản | Ngân hàng hưởng không xác nhận được tài khoản/định danh | Yêu cầu khách hàng kiểm tra lại; không khẳng định tài khoản chắc chắn tồn tại |
| Dịch vụ không khả dụng | Không nhận được kết quả xác nhận do tuyến không hỗ trợ hoặc lỗi dịch vụ | Thể hiện rõ chưa xác minh tên; áp dụng chính sách cho phép tiếp tục hay tạm dừng |
| Hết thời gian phản hồi | Yêu cầu tra cứu timeout | Không coi timeout là kết quả khớp; có thể tra cứu lại bằng yêu cầu mới theo quy tắc |

Không được hiển thị kết quả “khớp” chỉ vì ngân hàng hưởng trả về phản hồi kỹ thuật thành công. Phản hồi thành công của dịch vụ phải được phân biệt với kết quả nghiệp vụ về tên và tài khoản.

### Khác biệt tên có thể chấp nhận hay không

Tên tiếng Việt có dấu/không dấu, thứ tự họ tên, chữ viết tắt, tên giao dịch và tên pháp lý có thể tạo ra sai khác. Tên doanh nghiệp còn có thể có loại hình pháp lý, dấu câu hoặc tên viết tắt. Chính sách xác nhận cần quy định rõ sai khác nào chỉ là định dạng và sai khác nào có thể làm thay đổi chủ thể.

Ví dụ:

- Tên có dấu và không dấu nhưng các thành phần tên còn lại khớp có thể được dịch vụ phân loại gần khớp.
- Tên doanh nghiệp viết tắt có thể không đủ để xác nhận nếu có nhiều pháp nhân tên gần giống.
- Tên người hưởng hoàn toàn khác với kết quả tra cứu là sai khác trọng yếu, cần dừng để kiểm tra.

Ngân hàng chuyển không tự chuẩn hóa tên bằng cách thay đổi dữ liệu khách hàng nhập cho đến khi khớp. Nếu dịch vụ trả tên đã xác nhận, cần hiển thị tên đó để khách hàng kiểm tra và xác nhận theo quy tắc kênh.

### Xác nhận của khách hàng

Khi tên trả về khác tên khách hàng nhập, khách hàng phải có đủ thông tin để quyết định có tiếp tục hay không. Tùy mức độ sai khác và chính sách, ngân hàng có thể:

- Yêu cầu nhập lại số tài khoản hoặc chọn lại ngân hàng.
- Yêu cầu xác nhận tên người hưởng đã được ngân hàng hưởng trả về.
- Chặn giao dịch nếu kết quả không khớp hoặc có dấu hiệu chuyển nhầm/gian lận.
- Chuyển kiểm tra thủ công đối với giao dịch doanh nghiệp, giá trị lớn hoặc trường hợp đặc biệt.

Không dùng thao tác “khách hàng đã bấm tiếp tục” để hợp thức hóa dữ liệu không hợp lệ hoặc vượt kiểm soát bắt buộc.

## 4. Kiểm tra ngân hàng hưởng và mã định tuyến

Ngân hàng hưởng cần được xác định bằng mã định danh có hiệu lực trong mạng thanh toán được chọn. Tên hiển thị là thông tin hỗ trợ người dùng; mã định tuyến mới là dữ liệu để gửi thông điệp đến đúng tổ chức.

### Danh mục ngân hàng

Danh mục ngân hàng cần quản lý tối thiểu:

| Thuộc tính | Mục đích |
|---|---|
| Mã nội bộ | Định danh ngân hàng trong hệ thống của ngân hàng chuyển |
| Mã thành viên/mã định tuyến | Định danh ngân hàng trong mạng thanh toán cụ thể |
| Tên pháp lý | Tên chính thức của tổ chức |
| Tên hiển thị/alias | Tên thương mại, tên cũ hoặc tên thường dùng để khách hàng tìm kiếm |
| BIC/SWIFT | Mã định danh dùng cho các tuyến quốc tế khi cần |
| Quốc gia/khu vực | Xác định tuyến và yêu cầu dữ liệu liên quan |
| Đồng tiền/tuyến hỗ trợ | Xác định khả năng nhận theo đồng tiền và dịch vụ |
| Trạng thái | Đang hoạt động, ngừng tham gia, tạm dừng hoặc chỉ hỗ trợ một số dịch vụ |
| Ngày hiệu lực | Xác định mã và tên có hiệu lực tại thời điểm giao dịch |
| Chi nhánh/điểm xử lý | Thông tin định tuyến bổ sung nếu mạng yêu cầu |

Một ngân hàng có thể thay đổi tên thương mại, sáp nhập hoặc thay đổi mã tham gia mạng thanh toán. Danh mục cần có ngày hiệu lực và lịch sử ánh xạ để tra soát giao dịch cũ. Không sửa mã lịch sử của giao dịch đã gửi chỉ vì danh mục hiện tại đã thay đổi.

### Chọn đúng tuyến thanh toán

Ngân hàng chuyển phải xác định tuyến dựa trên:

- Ngân hàng nhận và mã thành viên phù hợp.
- Loại dịch vụ: chuyển nhanh, chuyển thường, thanh toán theo lô hoặc tuyến quốc tế.
- Đồng tiền giao dịch.
- Số tiền và giới hạn giá trị của tuyến.
- Thời gian hoạt động, giờ cắt và lịch nghỉ.
- Khả năng xử lý của ngân hàng hưởng.
- Quy tắc phí, quyết toán và thông điệp trả kết quả.

Không tự động chọn tuyến nhanh nhất nếu tuyến đó không hỗ trợ đồng tiền, loại tài khoản hoặc số tiền. Nếu một ngân hàng tham gia nhiều tuyến, lựa chọn tuyến phải theo quy tắc sản phẩm và thời điểm; khách hàng cần được thông báo nếu lựa chọn ảnh hưởng đến phí hoặc thời gian nhận tiền.

### Chi nhánh ngân hàng hưởng

Một số dịch vụ định tuyến chỉ cần mã ngân hàng và số tài khoản. Một số giao dịch khác, đặc biệt theo quy tắc quốc gia hoặc ngân hàng cụ thể, có thể yêu cầu mã chi nhánh/điểm xử lý. Không bắt buộc khách hàng nhập chi nhánh khi tuyến không cần, vì thông tin thừa có thể gây nhầm lẫn.

Nếu khách hàng nhập tên chi nhánh tự do, ngân hàng cần kiểm tra trường đó có thực sự được sử dụng trong thông điệp hay chỉ là thông tin tham khảo. Không gửi trường chi nhánh không được xác thực như một mã định tuyến.

## 5. Ngân hàng trung gian và ngân hàng đại lý

Với một số giao dịch quốc tế, ngân hàng chuyển không có quan hệ thanh toán trực tiếp với ngân hàng hưởng hoặc không giữ đồng tiền thanh toán tại tuyến cần thiết. Giao dịch có thể đi qua ngân hàng trung gian/đại lý.

Phải phân biệt:

- **Ngân hàng chuyển:** ngân hàng của người gửi tiền.
- **Ngân hàng trung gian:** tổ chức chuyển tiếp hoặc hỗ trợ quyết toán giữa các ngân hàng.
- **Ngân hàng hưởng:** ngân hàng quản lý tài khoản của người nhận.

Ngân hàng trung gian không phải người hưởng cuối cùng. Không nhập mã BIC của ngân hàng trung gian vào trường ngân hàng hưởng nếu thông điệp yêu cầu BIC ngân hàng của người nhận. Sai trường có thể làm tiền đi sai tuyến hoặc bị ngân hàng trung gian trả lại.

### Dữ liệu tuyến quốc tế

Khi cần ngân hàng trung gian, hồ sơ chuyển tiền có thể phải lưu:

- Tên và BIC/SWIFT của ngân hàng hưởng.
- Tên và BIC/SWIFT của ngân hàng trung gian.
- Số tài khoản/IBAN người hưởng.
- Đồng tiền thanh toán qua từng ngân hàng.
- Chỉ dẫn thanh toán hoặc thông tin tài khoản đại lý theo yêu cầu tuyến.
- Phân bổ phí giữa người gửi, người hưởng và ngân hàng trung gian theo lựa chọn được hỗ trợ.

Không tự thêm ngân hàng trung gian chỉ vì khách hàng cung cấp thông tin trên một hóa đơn cũ. Tuyến phải được ngân hàng xác nhận theo quan hệ đại lý và quy tắc thanh toán hiện hành.

## 6. Kiểm tra tính hợp lệ và nhất quán của thông tin

Trước khi chấp nhận lệnh, ngân hàng cần kiểm tra từng trường và mối quan hệ giữa các trường.

### Kiểm tra định dạng

Các kiểm tra có thể gồm:

- Số tài khoản không rỗng, đúng ký tự và độ dài theo quy tắc ngân hàng hưởng/kênh.
- IBAN có cấu trúc và kiểm tra số kiểm soát hợp lệ nếu tuyến sử dụng IBAN.
- BIC/SWIFT đúng cấu trúc và tồn tại trong danh mục được phép sử dụng.
- Mã ngân hàng thuộc tuyến thanh toán đã chọn và còn hiệu lực.
- Đồng tiền được hỗ trợ cho tài khoản và tuyến.
- Số tiền lớn hơn 0, có số chữ số thập phân phù hợp và không vượt giới hạn.
- Nội dung thanh toán đáp ứng giới hạn ký tự và yêu cầu trường bắt buộc.

Kiểm tra định dạng chỉ chứng minh dữ liệu có hình thức phù hợp. Nó không chứng minh tài khoản tồn tại, còn hoạt động hoặc thuộc người hưởng đã nhập. Muốn xác nhận các yếu tố đó cần dịch vụ tra cứu hoặc phản hồi từ ngân hàng hưởng.

### Kiểm tra nhất quán

| Tổ hợp dữ liệu | Kiểm tra |
|---|---|
| Tên người hưởng và số tài khoản | Tên có khớp kết quả xác nhận của tài khoản đích không? |
| Số tài khoản và ngân hàng hưởng | Số tài khoản có thuộc ngân hàng được chọn không? |
| Mã ngân hàng và tên ngân hàng | Mã định tuyến có ánh xạ đúng tên hiển thị và ngày hiệu lực không? |
| BIC và quốc gia | BIC có thuộc tổ chức/ngân hàng ở quốc gia dự kiến không? |
| IBAN và ngân hàng hưởng | Mã quốc gia/ngân hàng trong IBAN có nhất quán với tuyến không? |
| Đồng tiền và tài khoản đích | Tài khoản có thể nhận đồng tiền đó hoặc tuyến có cơ chế quy đổi không? |
| Ngân hàng trung gian và đồng tiền | Ngân hàng trung gian có hỗ trợ tuyến/đồng tiền tương ứng không? |
| Người hưởng và mục đích | Thông tin người hưởng có phù hợp chứng từ/mục đích đã khai báo khi cần không? |

Nếu có mâu thuẫn, phải yêu cầu sửa dữ liệu hoặc chuyển kiểm tra. Không tự ưu tiên một trường để ghi đè trường còn lại nếu không có quy tắc rõ.

## 7. Hồ sơ người hưởng đã lưu và thay đổi thông tin

Khách hàng có thể lưu người hưởng để sử dụng nhiều lần. Hồ sơ người hưởng nên lưu:

- Mã người hưởng nội bộ.
- Tên hiển thị và tên đã xác nhận nếu có.
- Loại định danh nhận và số tài khoản/IBAN/số thẻ/bí danh.
- Ngân hàng hưởng, mã định tuyến và chi nhánh nếu cần.
- Quốc gia, đồng tiền và tuyến thanh toán được hỗ trợ.
- Ngày tạo, người tạo và kênh tạo.
- Trạng thái xác minh tên/tài khoản và thời điểm xác minh gần nhất.
- Lịch sử thay đổi, người sửa và người phê duyệt.

### Thay đổi thông tin người hưởng

Thay đổi số tài khoản, ngân hàng hưởng, tên hoặc mã định tuyến có thể làm tiền chuyển đến một chủ thể khác. Ngân hàng phải xem đây là thay đổi quan trọng:

1. Xác thực người yêu cầu thay đổi có quyền sử dụng tài khoản nguồn.
2. Kiểm tra dữ liệu mới và tra cứu tên/tài khoản nếu dịch vụ hỗ trợ.
3. Hiển thị thông tin mới để khách hàng xác nhận.
4. Áp dụng xác thực tăng cường hoặc phê duyệt bổ sung theo chính sách, nhất là với tài khoản doanh nghiệp hoặc người hưởng mới.
5. Lưu phiên bản cũ, phiên bản mới, thời điểm hiệu lực và người thực hiện.
6. Khi lập lệnh, sử dụng đúng phiên bản được khách hàng xác nhận tại thời điểm gửi.

Không cập nhật đè hồ sơ người hưởng cũ mà mất lịch sử. Khi tra soát một giao dịch đã gửi, phải truy xuất đúng thông tin người hưởng và mã ngân hàng đã dùng tại thời điểm giao dịch.

### Người hưởng mới và người hưởng thường xuyên

Ngân hàng có thể áp dụng kiểm soát bổ sung cho người hưởng mới, ví dụ xác thực tăng cường, giới hạn ban đầu hoặc thời gian chờ theo chính sách. Đây là quy tắc quản lý rủi ro của từng ngân hàng, không phải điều kiện mặc định cho mọi dịch vụ.

Người hưởng đã lưu cũng phải được kiểm tra lại khi:

- Thông tin tài khoản hoặc ngân hàng thay đổi.
- Tên xác nhận có kết quả khác lần trước.
- Tài khoản đích bị đóng, khóa hoặc không còn nhận thanh toán.
- Danh mục mã ngân hàng thay đổi.
- Giao dịch có dấu hiệu bất thường hoặc rủi ro tăng cao.

## 8. Quyền phê duyệt, hạn mức và kiểm soát giao dịch

Thông tin người hưởng chính xác không đồng nghĩa lệnh được phép thực hiện. Ngân hàng chuyển còn phải kiểm tra quyền của người lập/ký lệnh, hạn mức và các điều kiện kiểm soát.

Với tài khoản cá nhân, lệnh phải được xác thực bởi chủ tài khoản hoặc người được ủy quyền theo sản phẩm. Với doanh nghiệp, ma trận phê duyệt có thể yêu cầu người lập lệnh, người ký và người duyệt độc lập; hạn mức có thể theo từng lệnh, tổng trong ngày, người ký, nhóm người hưởng hoặc đồng tiền.

Các điểm cần kiểm tra:

- Chủ tài khoản nguồn có quyền chuyển tiền không?
- Người lập và người ký có đúng vai trò/ủy quyền không?
- Số tiền có nằm trong hạn mức mỗi giao dịch và hạn mức còn lại trong ngày không?
- Người hưởng mới có cần phê duyệt hoặc xác thực bổ sung không?
- Lệnh có vượt ngưỡng cần kiểm tra mục đích/chứng từ không?
- Tài khoản nguồn có đủ số dư khả dụng sau khoản giữ chỗ và giao dịch đang xử lý không?
- Tài khoản nguồn có bị phong tỏa hoặc hạn chế ghi nợ không?

Nếu thay đổi người hưởng làm vượt giới hạn được phép hoặc thay đổi người nhận so với lệnh đã phê duyệt, phải yêu cầu phê duyệt lại. Không sửa thông tin người hưởng sau khi ký duyệt mà vẫn giữ nguyên phê duyệt cũ nếu nội dung đã thay đổi trọng yếu.

## 9. Phí, đồng tiền và số tiền thực nhận

Số tiền bị ghi nợ ở ngân hàng chuyển có thể khác số tiền người hưởng nhận, đặc biệt với giao dịch quốc tế có phí và quy đổi ngoại tệ.

### Chuyển cùng đồng tiền

Nếu chuyển cùng đồng tiền và không có khoản khấu trừ từ ngân hàng trung gian/ngân hàng hưởng, số tiền gửi đi có thể bằng số tiền người hưởng nhận. Tuy nhiên, phí của ngân hàng chuyển có thể được thu riêng hoặc cộng vào số tiền ghi nợ tài khoản nguồn.

Ví dụ, khách hàng chuyển 20.000.000 VND và phí chuyển tiền 5.000 VND được thu riêng. Tài khoản nguồn bị ghi nợ tổng 20.005.000 VND; thông điệp thanh toán gửi đi là 20.000.000 VND. Tài khoản người hưởng được ghi có 20.000.000 VND nếu không có khoản khấu trừ ở tuyến nhận.

### Chuyển khác đồng tiền

Khi đồng tiền nguồn khác đồng tiền người hưởng nhận, phải xác định:

- Số tiền nguồn bị ghi nợ.
- Đồng tiền và số tiền gửi qua tuyến thanh toán.
- Tỷ giá và thời điểm chốt.
- Phí của ngân hàng chuyển, trung gian và ngân hàng hưởng nếu có.
- Cách phân bổ phí theo lựa chọn được hỗ trợ.
- Số tiền ước tính hoặc số tiền cuối cùng người hưởng nhận.

Không cam kết số tiền người hưởng nhận bằng số tiền khách hàng nhập nếu còn phụ thuộc tỷ giá hoặc phí của ngân hàng khác. Thông tin xác nhận trước giao dịch phải nêu rõ phần nào đã cố định và phần nào có thể thay đổi theo tuyến.

## 10. Kiểm tra trước khi ghi nợ tài khoản nguồn

Trước khi chấp nhận lệnh, ngân hàng chuyển nên hoàn tất các kiểm tra nghiệp vụ cần thiết:

1. Xác thực người lập/ký và quyền sử dụng tài khoản nguồn.
2. Xác định người hưởng, loại định danh nhận và ngân hàng hưởng.
3. Kiểm tra định dạng, mã định tuyến, tài khoản và kết quả xác nhận tên nếu có.
4. Kiểm tra tuyến thanh toán, đồng tiền, giới hạn số tiền và giờ hoạt động.
5. Kiểm tra mục đích/chứng từ, sàng lọc và các kiểm soát bắt buộc.
6. Kiểm tra số dư khả dụng, hạn mức và trạng thái hạn chế.
7. Tính phí, tỷ giá và số tiền tổng bị ghi nợ.
8. Hiển thị thông tin người hưởng/ngân hàng hưởng, số tiền và phí để khách hàng xác nhận.
9. Ghi nhận lệnh theo mã tham chiếu và giữ chỗ/ghi nợ theo quy tắc sản phẩm.
10. Gửi thông điệp thanh toán và theo dõi trạng thái đến kết quả cuối cùng.

Thứ tự ghi nợ/giữ chỗ phụ thuộc tuyến thanh toán. Có dịch vụ ghi nợ khi chấp nhận lệnh; có dịch vụ giữ chỗ trước rồi ghi sổ khi lệnh được gửi hoặc chấp nhận. Tài liệu sản phẩm phải nêu rõ mốc nào làm giảm số dư khả dụng và mốc nào làm giảm số dư đã ghi sổ.

### Trạng thái giao dịch

| Trạng thái | Ý nghĩa | Tác động tài chính cần hiểu |
|---|---|---|
| Nháp/chưa xác thực | Khách hàng mới nhập dữ liệu | Chưa ghi nợ |
| Chờ xác thực/phê duyệt | Đang kiểm tra quyền và phê duyệt | Có thể chưa giữ tiền hoặc giữ theo chính sách |
| Đã xác nhận thông tin người hưởng | Các trường đã được kiểm tra theo khả năng dịch vụ | Chưa đồng nghĩa đã thanh toán |
| Đã giữ chỗ | Khoản tiền được dành cho lệnh | Giảm số dư khả dụng; chưa nhất thiết giảm số dư đã ghi sổ |
| Đã ghi nợ/chấp nhận gửi | Ngân hàng chuyển đã ghi nhận khoản tiền đi theo quy tắc | Số dư đã ghi sổ giảm; theo dõi khoản phải trả/clearing |
| Đã gửi, chờ phản hồi | Thông điệp đã gửi nhưng chưa có kết quả cuối | Không gửi lệnh mới chỉ vì timeout |
| Đã quyết toán/thành công | Kết quả thanh toán xác nhận hoàn tất theo tuyến | Đóng nghĩa vụ thanh toán tương ứng |
| Bị từ chối trước ghi nợ | Lệnh không được chấp nhận | Không ghi nợ; giải phóng giữ chỗ nếu có |
| Bị trả lại sau ghi nợ | Tiền quay về theo thông điệp trả lại | Ghi có lại tài khoản nguồn theo bút toán có tham chiếu |
| Chưa rõ kết quả | Không xác định được giao dịch đã thành công hay thất bại | Giữ trạng thái tra soát; không ghi nợ hoặc hoàn tiền lần hai |

## 11. Bút toán và tác động đến số dư

Chuyển tiền liên ngân hàng làm giảm tiền gửi khách hàng tại ngân hàng chuyển và phát sinh khoản thanh toán qua hệ thống liên ngân hàng. Bút toán chính xác phụ thuộc thời điểm ghi sổ và sơ đồ tài khoản của ngân hàng.

### Ví dụ chuyển 20 triệu VND

Khách hàng có số dư đã ghi sổ 80 triệu VND và chuyển 20 triệu VND đến tài khoản tại ngân hàng khác. Phí 5.000 VND được thu riêng. Giả sử ngân hàng ghi nợ khi chấp nhận lệnh và ghi nhận khoản phải trả thanh toán:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán của khách hàng | Nợ | 20.000.000 VND |
| Phải trả thanh toán liên ngân hàng/tài khoản clearing | Có | 20.000.000 VND |
| Tiền gửi thanh toán của khách hàng | Nợ | 5.000 VND |
| Thu nhập phí dịch vụ | Có | 5.000 VND |

Số dư đã ghi sổ của khách hàng còn 59.995.000 VND. Thông điệp thanh toán mang số tiền 20.000.000 VND; phí 5.000 VND không cộng vào số tiền người hưởng nếu biểu phí thu riêng.

Khi quyết toán qua tài khoản thanh toán liên ngân hàng, ngân hàng chuyển tất toán khoản phải trả/clearing với tài khoản tiền gửi tại ngân hàng trung ương hoặc tài khoản quyết toán phù hợp. Tài khoản cụ thể tùy cơ chế quyết toán và sơ đồ kế toán.

### Từ chối trước khi ghi nợ

Nếu số tài khoản không hợp lệ, ngân hàng hưởng không được hỗ trợ hoặc tên người hưởng không khớp theo chính sách và lệnh bị từ chối trước ghi nợ:

- Không ghi Nợ tiền gửi khách hàng.
- Không phát sinh khoản phải trả thanh toán.
- Không ghi nhận phí nếu biểu phí chỉ thu khi giao dịch được chấp nhận.
- Giải phóng khoản giữ chỗ nếu đã tạo và không còn nghĩa vụ.
- Lưu lý do từ chối và mã yêu cầu.

### Đã ghi nợ nhưng ngân hàng hưởng trả lại

Nếu ngân hàng chuyển đã ghi nợ và gửi lệnh, sau đó ngân hàng hưởng trả lại vì tài khoản đóng, sai định danh hoặc không nhận được tiền:

- Ghi nhận khoản tiền hoàn về từ hệ thống thanh toán.
- Ghi Có lại tiền gửi khách hàng theo bút toán hoàn/đảo có liên kết giao dịch gốc.
- Xử lý phí theo biểu phí và nguyên nhân trả lại; không tự hoàn mọi loại phí nếu chính sách quy định phí xử lý vẫn được thu.
- Lưu mã giao dịch gốc, mã trả lại, lý do và ngày quyết toán.

Không ghi Có lại khách hàng chỉ vì ngân hàng chuyển nhận được thông điệp “đã gửi”. Phải có bằng chứng tiền đã quay về hoặc xác nhận thất bại đủ điều kiện theo tuyến.

## 12. Xử lý thông tin người hưởng sai hoặc tài khoản không hợp lệ

Thông tin người hưởng có thể sai ở nhiều mức. Cách xử lý phụ thuộc lệnh đang ở trạng thái nào.

| Tình huống | Trạng thái | Cách xử lý |
|---|---|---|
| Sai tên/số tài khoản trước khi xác nhận lệnh | Chưa ghi nợ | Yêu cầu sửa và xác nhận lại |
| Mã ngân hàng không khớp số tài khoản | Chưa gửi | Chặn lệnh và yêu cầu chọn lại ngân hàng/tài khoản |
| Tài khoản không tồn tại hoặc đã đóng | Ngân hàng hưởng từ chối | Ghi nhận trả lại/từ chối; hoàn tiền nếu đã ghi nợ và tiền thực sự quay về |
| Tên người hưởng không khớp | Trước khi gửi | Dừng hoặc yêu cầu xác nhận theo chính sách; không bỏ qua cảnh báo trọng yếu |
| Lệnh đã gửi nhưng chưa rõ kết quả | Đang chờ | Tra cứu cùng mã tham chiếu; không gửi lại lệnh mới |
| Tiền đã ghi có nhầm tài khoản do thông tin khách hàng cung cấp sai | Đã quyết toán | Mở tra soát/thu hồi theo quy tắc; không tự ghi nợ tài khoản người nhận |
| Khách hàng yêu cầu đổi người hưởng sau khi lệnh đã gửi | Đã gửi | Không sửa thông điệp đã gửi; tra cứu khả năng hủy/thu hồi và lập giao dịch mới chỉ sau khi xử lý lệnh cũ |

### Tiền đã vào nhầm tài khoản

Nếu số tài khoản hợp lệ nhưng thuộc người khác, ngân hàng hưởng có thể ghi có theo quy tắc tài khoản. Ngân hàng chuyển không thể tự sửa tên người hưởng sau khi tiền đã quyết toán. Cần tiếp nhận tra soát, gửi yêu cầu thu hồi theo tuyến và theo dõi phản hồi. Việc thu hồi có thể phụ thuộc quy tắc thanh toán, sự đồng ý của người nhận hoặc căn cứ pháp lý.

Không hứa chắc chắn lấy lại tiền khi người chuyển nhập sai thông tin. Không ghi nợ tài khoản của người nhận tại ngân hàng khác hoặc tự hoàn tiền cho người gửi khi ngân hàng chưa có căn cứ và tiền chưa được thu hồi, trừ khi ngân hàng có chính sách ứng trước/chi trả riêng được phê duyệt.

### Thông tin ngân hàng đã thay đổi

Nếu ngân hàng hưởng đổi tên, sáp nhập hoặc thay mã thành viên, danh mục phải ánh xạ đúng mã tại thời điểm giao dịch. Nếu lệnh cũ đã được gửi bằng mã hợp lệ tại ngày gửi, tra soát phải giữ mã đó. Không chuyển đổi lịch sử sang mã mới theo danh mục hiện tại vì sẽ làm sai dấu vết tuyến thanh toán.

## 13. Phân biệt một lệnh gửi lại với hai lệnh chuyển tiền hợp lệ

Đây là kiểm soát quan trọng để tránh ghi nợ trùng hoặc nhầm hai nghĩa vụ thanh toán độc lập. Không thể chỉ dựa vào số tiền, người hưởng và thời điểm gần nhau để xác định lệnh trùng.

| Tình huống | Dấu hiệu nhận diện | Kết quả đúng |
|---|---|---|
| Một lệnh chuyển bị gửi lại do timeout | Cùng mã lệnh/khóa chống trùng, cùng tài khoản nguồn, người hưởng, ngân hàng và số tiền | Trả trạng thái lệnh gốc; không ghi nợ hoặc gửi thanh toán lần hai |
| Cùng mã lệnh nhưng thông tin người hưởng thay đổi | Cùng khóa nhưng số tài khoản, ngân hàng, đồng tiền hoặc số tiền khác | Báo xung đột; không ghi đè lệnh gốc |
| Hai lệnh độc lập cùng người hưởng và số tiền | Hai mã lệnh riêng, được xác thực/phê duyệt riêng | Có thể ghi nợ hai lần nếu đủ số dư, hạn mức và điều kiện |
| Một lệnh bị từ chối trước ghi nợ, khách hàng tạo lệnh mới | Mã lệnh mới, nội dung đã sửa và lệnh cũ kết thúc | Kiểm tra lại dữ liệu và điều kiện; chỉ xử lý lệnh mới |
| Hai lệnh cùng được phê duyệt trong batch | Mỗi lệnh có mã riêng và nghĩa vụ riêng | Xử lý từng lệnh; tổng ghi nợ phải tuân thủ số dư và hạn mức |

Ví dụ, tài khoản nguồn có 100 triệu VND. Khách hàng gửi lệnh 30 triệu VND đến một người hưởng. Ngân hàng đã ghi nợ và gửi lệnh nhưng phản hồi bị timeout. Ứng dụng gửi lại cùng mã lệnh. Ngân hàng phải trả trạng thái đang xử lý hoặc kết quả cuối của lệnh gốc; số dư không được giảm thêm 30 triệu VND.

Nếu khách hàng tạo hai lệnh riêng, một lệnh 30 triệu VND và một lệnh 20 triệu VND đến cùng người hưởng, hai mã riêng và hai lần xác thực/phê duyệt riêng, ngân hàng có thể ghi nợ tổng 50 triệu VND nếu đủ điều kiện. Không gộp thành một lệnh hoặc từ chối lệnh thứ hai chỉ vì người hưởng giống nhau.

Khóa chống trùng cần gắn với mã lệnh do ngân hàng chuyển cấp và phạm vi nghiệp vụ. Khi nhận lại cùng mã, hệ thống trả trạng thái gốc. Khi cùng mã nhưng nội dung khác, phải báo xung đột và không ghi đè. Hai mã khác nhau là hai yêu cầu riêng, nhưng vẫn phải kiểm tra quyền, số dư và hạn mức tổng hợp trên tài khoản nguồn.

## 14. Tải cao, độ trễ và tính đúng của số dư

Trong giờ cao điểm, nhiều lệnh có thể đồng thời trừ tiền từ một tài khoản nguồn. Việc kiểm tra số dư phải tính cả các khoản đã ghi nợ, khoản giữ chỗ và lệnh đang chờ theo quy tắc sản phẩm. Nếu mỗi lệnh cùng đọc số dư cũ, tổng tiền chuyển có thể vượt số dư khả dụng.

Các yêu cầu nghiệp vụ:

- Mỗi lệnh được định danh duy nhất; retry cùng mã không tạo thêm bút toán, phí hoặc thông điệp thanh toán.
- Hai lệnh độc lập được đánh giá riêng nhưng tổng số tiền ghi nợ/giữ chỗ phải được tính trên cùng số dư và hạn mức hiện hành.
- Thông tin người hưởng, ngân hàng hưởng và mã định tuyến phải được cố định tại thời điểm khách hàng xác nhận lệnh.
- Thay đổi danh mục ngân hàng không được làm thay đổi dữ liệu của lệnh đã gửi.
- Kết quả xác nhận tên phải được gắn với tài khoản và thời điểm tra cứu; không dùng kết quả cũ cho tài khoản đã thay đổi.
- Giao dịch đã ghi nợ nhưng chưa có kết quả quyết toán phải được theo dõi riêng, không gửi lệnh thay thế.
- Bút toán ghi nợ, khoản phải trả/clearing, phí và khoản hoàn phải khớp theo từng mã lệnh.

### Độ trễ cần đo theo từng chặng

SLA nên tách:

1. Thời gian tra cứu ngân hàng hưởng và xác nhận tên/tài khoản.
2. Thời gian kiểm tra quyền, số dư, hạn mức và sàng lọc.
3. Thời gian chấp nhận lệnh và giữ chỗ/ghi nợ.
4. Thời gian gửi thông điệp đến hệ thống thanh toán.
5. Thời gian nhận phản hồi tiếp nhận và kết quả quyết toán.
6. Thời gian cập nhật trạng thái và số dư trên kênh khách hàng.
7. Thời gian tra soát và đóng giao dịch chưa rõ kết quả.

Đo p95, p99, thông lượng giờ cao điểm, tỷ lệ timeout và tuổi tồn của giao dịch đang chờ. Chỉ tiêu cụ thể phải theo SLA tuyến và năng lực ngân hàng. Không coi giao dịch đạt chỉ vì màn hình phản hồi nhanh nếu tiền bị ghi nợ trùng, định tuyến sai hoặc trạng thái thanh toán không được cập nhật.

### Đối soát giao dịch chưa rõ kết quả

Khi ngân hàng chuyển đã ghi nợ nhưng chưa nhận phản hồi cuối, cần tra cứu theo cùng mã tham chiếu tại:

- Hệ thống tiếp nhận lệnh và lịch sử xác thực/phê duyệt.
- Sổ chi tiết tài khoản nguồn.
- Sổ cái và tài khoản phải trả/clearing.
- Cổng hoặc hệ thống thanh toán liên ngân hàng.
- Ngân hàng hưởng hoặc ngân hàng trung gian theo kênh tra soát.
- Tài khoản nhận nếu có phản hồi xác nhận ghi có.

Quy trình:

1. Giữ nguyên mã lệnh và khóa chống trùng ban đầu.
2. Xác định lệnh đã ghi nợ/giữ chỗ hay chưa và đã gửi thông điệp chưa.
3. Tra cứu trạng thái bên ngoài bằng mã tham chiếu.
4. Nếu thành công, hoàn tất trạng thái và không ghi nợ lại.
5. Nếu đang xử lý, tiếp tục chờ/tra soát và giữ khoản tiền theo quy tắc.
6. Nếu thất bại trước ghi nợ, kết thúc lệnh và giải phóng giữ chỗ.
7. Nếu thất bại sau ghi nợ và tiền đã quay về, ghi Có lại tài khoản nguồn bằng bút toán hoàn/đảo liên kết.
8. Nếu đã ghi có nhầm tài khoản, mở yêu cầu thu hồi; không tự hoàn tiền khi chưa có căn cứ.
9. Nếu chưa thể xác định kết quả, giữ trạng thái chưa rõ, giao chủ sở hữu xử lý và theo dõi tuổi tồn.

### Đối soát cuối ngày

| Nguồn | Dữ liệu cần đối chiếu |
|---|---|
| Lệnh chuyển tiền | Mã lệnh, người hưởng, tài khoản đích, ngân hàng hưởng, đồng tiền, số tiền và trạng thái |
| Danh mục ngân hàng | Mã định tuyến, tên pháp lý/alias, trạng thái và ngày hiệu lực |
| Sổ chi tiết tài khoản nguồn | Số dư đầu kỳ, ghi nợ, phí, hoàn tiền và số dư cuối kỳ |
| Sổ cái | Tài khoản tiền gửi, phí, phải trả/clearing và tài khoản quyết toán |
| Hệ thống thanh toán | Mã tham chiếu, ngân hàng nhận, trạng thái gửi, quyết toán, từ chối hoặc trả lại |
| Tra soát | Lệnh chưa rõ, sai thông tin, yêu cầu thu hồi và kết quả xử lý |

Các sai khác cần có mã lệnh, mã tham chiếu, số tiền, đồng tiền, ngân hàng hưởng, trạng thái, chủ sở hữu và hạn xử lý. Không sửa trực tiếp số dư tài khoản nguồn để làm khớp báo cáo. Mọi bút toán điều chỉnh phải liên kết với lệnh gốc, lý do và người phê duyệt.

## 15. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận thông tin người hưởng/ngân hàng hưởng được kiểm tra, tiền được định tuyến đúng, số dư và bút toán chính xác. Quy tắc tên, mã ngân hàng, trường bắt buộc, phí và SLA phải lấy từ tuyến thanh toán và chính sách ngân hàng đang áp dụng.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| IBT-01 | Khách hàng chọn ngân hàng hưởng từ danh mục và nhập số tài khoản | Mã định tuyến khớp tên ngân hàng và có hiệu lực tại ngày giao dịch |
| IBT-02 | Số tài khoản sai định dạng hoặc thiếu ký tự | Không chấp nhận lệnh; không ghi nợ; hiển thị trường cần sửa |
| IBT-03 | Số tài khoản đúng định dạng nhưng không tra cứu được | Không khẳng định tài khoản tồn tại; xử lý theo kết quả dịch vụ và chính sách |
| IBT-04 | Dịch vụ xác nhận tên trả về khớp | Hiển thị tên xác nhận gắn với tài khoản và thời điểm tra cứu |
| IBT-05 | Tên người hưởng khớp một phần | Hiển thị cảnh báo và yêu cầu xác nhận/kiểm tra theo chính sách; không tự sửa tên |
| IBT-06 | Tên người hưởng không khớp | Dừng hoặc từ chối theo quy tắc; không bỏ qua cảnh báo trọng yếu |
| IBT-07 | Dịch vụ xác nhận tên timeout | Hiển thị chưa xác minh; không coi timeout là khớp |
| IBT-08 | Khách hàng chọn số điện thoại nhưng nhập số tài khoản | Báo sai loại định danh; không tự chuyển loại dữ liệu |
| IBT-09 | Khách hàng dùng số thẻ để nhận tiền | Chỉ chấp nhận nếu tuyến hỗ trợ chuyển đến thẻ và kiểm tra đúng định dạng |
| IBT-10 | Ngân hàng hưởng thay đổi tên thương mại nhưng giữ lịch sử mã | Hiển thị alias phù hợp; giữ đúng mã có hiệu lực tại ngày giao dịch |
| IBT-11 | Mã ngân hàng không thuộc tuyến đã chọn | Chặn lệnh hoặc yêu cầu chọn tuyến/ngân hàng phù hợp |
| IBT-12 | Tuyến yêu cầu mã chi nhánh nhưng khách hàng bỏ trống | Không gửi lệnh thiếu trường bắt buộc; yêu cầu bổ sung |
| IBT-13 | Tuyến không yêu cầu chi nhánh | Không bắt khách hàng nhập trường không cần thiết |
| IBT-14 | Chuyển quốc tế có IBAN và BIC | Kiểm tra định dạng, quốc gia, ngân hàng và quan hệ giữa các trường |
| IBT-15 | Giao dịch cần ngân hàng trung gian | Phân biệt BIC ngân hàng hưởng và BIC ngân hàng trung gian; định tuyến theo chỉ dẫn hợp lệ |
| IBT-16 | Đồng tiền nguồn khác đồng tiền nhận | Hiển thị tỷ giá, phí, số tiền nguồn và số tiền nhận ước tính/đã cố định theo tuyến |
| IBT-17 | Phí chuyển tiền thu riêng 5.000 VND trên lệnh 20 triệu VND | Ghi nợ nguồn 20.005.000 VND; thông điệp chuyển 20.000.000 VND |
| IBT-18 | Người hưởng đã lưu thay đổi số tài khoản | Lưu phiên bản mới, người sửa, thời điểm và kết quả xác minh; không mất lịch sử cũ |
| IBT-19 | Người hưởng mới cần xác thực tăng cường theo chính sách | Chỉ gửi lệnh sau khi hoàn tất bước xác thực/phê duyệt bắt buộc |
| IBT-20 | Lệnh doanh nghiệp vượt hạn mức người ký | Yêu cầu đúng cấp/chữ ký bổ sung; không gửi trước khi đủ phê duyệt |
| IBT-21 | Tài khoản nguồn có 100 triệu, hai lệnh độc lập 70 triệu và 40 triệu cùng đến | Không chấp nhận tổng ghi nợ/giữ chỗ vượt số dư khả dụng; kết quả theo thứ tự/quy tắc đã công bố |
| IBT-22 | Một lệnh 30 triệu đã ghi nợ bị gửi lại cùng mã do timeout | Trả trạng thái lệnh gốc; không ghi nợ hoặc gửi thông điệp lần hai |
| IBT-23 | Cùng mã lệnh nhưng thay đổi số tài khoản hoặc số tiền | Báo xung đột; không ghi đè lệnh ban đầu |
| IBT-24 | Hai lệnh riêng 30 triệu và 20 triệu đến cùng người hưởng | Xử lý riêng nếu đủ quyền, số dư và hạn mức; ghi nợ tổng 50 triệu |
| IBT-25 | Lệnh bị từ chối trước khi ghi nợ | Không có bút toán tiền gửi/clearing; giải phóng giữ chỗ nếu có |
| IBT-26 | Lệnh đã ghi nợ và ngân hàng hưởng trả lại | Ghi nhận tiền hoàn và ghi Có tài khoản nguồn theo mã gốc; xử lý phí theo chính sách |
| IBT-27 | Tiền đã ghi có vào tài khoản sai do khách hàng nhập sai | Mở tra soát/thu hồi; không tự ghi nợ tài khoản người nhận hoặc cam kết hoàn ngay |
| IBT-28 | Ngân hàng hưởng đổi mã sau ngày giao dịch | Tra soát theo mã đã dùng tại thời điểm gửi; không ghi đè lịch sử bằng mã hiện tại |
| IBT-29 | Giao dịch timeout sau khi ngân hàng chuyển đã ghi nợ | Tra cứu cùng mã tham chiếu; không gửi lệnh mới hoặc hoàn tiền mù |
| IBT-30 | Tải cao với nhiều lệnh trên cùng tài khoản nguồn | p95/p99 đạt SLA; số dư, hạn mức và khoản giữ chỗ được tính nhất quán; không ghi trùng |
| IBT-31 | Đối soát cuối ngày giữa sổ chi tiết, sổ cái và hệ thống thanh toán | Tổng ghi nợ, phí, hoàn tiền và clearing khớp; giao dịch chưa rõ có chủ sở hữu và hạn xử lý |

### Những lỗi nghiệp vụ cần tránh

- Chỉ kiểm tra tên ngân hàng hiển thị mà không kiểm tra mã định tuyến.
- Coi tên người hưởng là đủ để thay thế số tài khoản hoặc loại định danh nhận.
- Nhập số thẻ, số điện thoại và số tài khoản vào cùng một trường mà không phân biệt loại.
- Coi định dạng số tài khoản hợp lệ là bằng chứng tài khoản tồn tại và thuộc người hưởng.
- Bỏ qua kết quả không khớp hoặc timeout của dịch vụ xác nhận tên.
- Dùng mã ngân hàng hiện tại để sửa lịch sử giao dịch đã gửi theo mã cũ có hiệu lực.
- Nhầm ngân hàng trung gian với ngân hàng hưởng cuối cùng.
- Gửi lệnh qua tuyến không hỗ trợ đồng tiền hoặc loại tài khoản.
- Sửa thông tin người hưởng sau phê duyệt mà không yêu cầu phê duyệt lại.
- Ghi nợ hai lần khi cùng một lệnh được gửi lại; hoặc gộp hai lệnh độc lập vì cùng người hưởng/số tiền.
- Coi timeout là thất bại khi giao dịch có thể đã quyết toán.
- Hoàn tiền cho người gửi khi chưa xác nhận tiền đã quay về hoặc chưa có căn cứ.
- Đánh giá tải cao chỉ bằng thời gian phản hồi mà không đối chiếu số dư, phí, clearing và giao dịch chưa rõ kết quả.

Một lệnh chuyển tiền liên ngân hàng chỉ được coi là có thông tin nhận hợp lệ khi người hưởng, định danh tài khoản, ngân hàng hưởng và tuyến thanh toán nhất quán theo dịch vụ được chọn. Hồ sơ đã xác nhận phải được giữ cùng mã lệnh để giải thích tiền đã gửi đến đâu, ngân hàng nào nhận, số dư nguồn đã thay đổi thế nào và cần xử lý gì khi giao dịch bị từ chối, trả lại hoặc chưa rõ kết quả.
