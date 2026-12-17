# Khung giờ tiếp nhận, thời điểm ngừng nhận và ngày xử lý tiếp theo

Chuyển tiền liên ngân hàng phụ thuộc vào thời điểm ngân hàng nhận lệnh, thời điểm lệnh đáp ứng đủ điều kiện để được chấp nhận, lịch vận hành của tuyến thanh toán và lịch làm việc của các bên tham gia. Khách hàng gửi lệnh trước giờ đóng cửa quầy chưa chắc lệnh đã được chấp nhận để xử lý trong ngày. Ngược lại, một số dịch vụ chuyển nhanh có thể tiếp nhận và xử lý ngoài giờ hành chính nếu tuyến thanh toán và ngân hàng thụ hưởng đang hoạt động.

Ngân hàng cần công bố rõ khung giờ áp dụng cho từng dịch vụ, thời điểm ngừng nhận lệnh để xử lý trong ngày, điều kiện chuyển sang ngày xử lý tiếp theo và trạng thái mà khách hàng sẽ nhìn thấy. Không có một giờ cut-off chung áp dụng cho mọi kênh, mọi số tiền, mọi loại tiền và mọi hệ thống thanh toán.

## 1. Khái niệm giờ tiếp nhận, giờ cut-off và ngày xử lý

**Khung giờ tiếp nhận** là khoảng thời gian ngân hàng cho phép khách hàng gửi yêu cầu qua một kênh hoặc một dịch vụ. Kênh có thể vẫn cho phép tạo lệnh sau giờ cut-off của một tuyến thanh toán.

**Giờ cut-off** là mốc cuối cùng để một lệnh đáp ứng đủ điều kiện được đưa vào một phiên hoặc ngày xử lý xác định theo quy tắc của dịch vụ. Cut-off có thể là giờ ngân hàng ngừng nhận lệnh cho xử lý trong ngày, giờ ngừng gửi sang hệ thống thanh toán hoặc giờ kết thúc một phiên thanh toán. Các mốc này có thể khác nhau.

**Ngày xử lý** là ngày ngân hàng hoặc hệ thống thanh toán thực hiện nghiệp vụ theo lịch được áp dụng. Ngày xử lý có thể là ngày khách hàng gửi lệnh hoặc ngày làm việc tiếp theo nếu lệnh đến sau cut-off/ngày nghỉ.

**Ngày quyết toán** là ngày các nghĩa vụ thanh toán giữa các ngân hàng được quyết toán theo cơ chế của hệ thống thanh toán. Ngày quyết toán có thể trùng hoặc khác ngày khách hàng gửi lệnh.

**Ngày giá trị** là ngày được dùng để xác định hiệu lực tài chính của khoản ghi nợ/ghi có, tính lãi hoặc xác định nghĩa vụ theo sản phẩm và quy tắc áp dụng. Không tự động đồng nhất ngày giá trị với ngày khách hàng bấm gửi lệnh.

Một lệnh có thể có các mốc sau:

| Mốc | Ý nghĩa |
|---|---|
| Thời điểm tạo lệnh | Khách hàng bắt đầu nhập thông tin hoặc tạo yêu cầu. |
| Thời điểm gửi lệnh | Kênh ghi nhận khách hàng đã gửi yêu cầu tới ngân hàng. |
| Thời điểm tiếp nhận | Ngân hàng nhận được thông điệp và cấp mã tham chiếu tiếp nhận. |
| Thời điểm chấp nhận | Lệnh đã qua kiểm tra bắt buộc, đủ quyền phê duyệt, đủ tiền và được nhận để xử lý theo dịch vụ. |
| Thời điểm đưa vào phiên | Lệnh được xếp vào phiên/đợt gửi sang hệ thống thanh toán. |
| Thời điểm quyết toán | Nghĩa vụ giữa các ngân hàng được quyết toán theo quy tắc tuyến. |
| Thời điểm ghi có ngân hàng nhận | Ngân hàng thụ hưởng ghi có tài khoản người nhận. |
| Ngày giá trị | Ngày hiệu lực tài chính được áp dụng cho giao dịch. |

Thông báo “đã tiếp nhận” chỉ xác nhận ngân hàng đã nhận yêu cầu. Nó không đồng nghĩa lệnh đã được chấp nhận, đã gửi sang hệ thống thanh toán, đã quyết toán hoặc đã ghi có cho người nhận.

## 2. Các loại tuyến thanh toán và lịch vận hành

Cut-off phụ thuộc tuyến thanh toán được lựa chọn. Ngân hàng cần phân loại dịch vụ trước khi tính ngày xử lý tiếp theo.

| Loại tuyến/dịch vụ | Đặc điểm lịch | Cách xử lý thời gian |
|---|---|---|
| Chuyển nhanh/ tức thời 24/7 | Có thể hoạt động cả ngày nghỉ và ngoài giờ nếu dịch vụ, ngân hàng gửi/nhận và hệ thống liên quan hỗ trợ. | Thường xử lý ngay khi lệnh hợp lệ; vẫn có giới hạn số tiền, bảo trì, gián đoạn hoặc ngoại lệ. |
| Chuyển liên ngân hàng thông thường theo phiên | Lệnh được gom hoặc gửi theo các phiên trong ngày làm việc. | Lệnh hợp lệ trước cut-off của phiên cuối phù hợp có thể được xử lý trong ngày; sau cut-off chuyển sang ngày làm việc tiếp theo theo lịch tuyến. |
| Chuyển giá trị lớn/khẩn | Có thể dùng tuyến hoặc cơ chế thanh toán riêng, giới hạn và giờ hoạt động riêng. | Cần kiểm tra ngưỡng giá trị, thời gian nhận, phê duyệt và khả năng quyết toán trong ngày. |
| Chuyển theo lô/doanh nghiệp | Có giờ nhận file, giờ kiểm tra file và lịch xử lý từng dòng. | File có thể được nhận trước cut-off nhưng dòng lỗi/chưa đủ điều kiện không được coi là đã chấp nhận. |
| Chuyển ngoại tệ trong nước | Phụ thuộc đồng tiền, hệ thống xử lý và thời gian làm việc liên quan. | Có thể áp dụng lịch riêng theo đồng tiền và ngân hàng tham gia. |
| Chuyển quốc tế | Phụ thuộc ngân hàng đại lý, ngân hàng trung gian, múi giờ, lịch nghỉ và tuyến thanh toán ở nhiều quốc gia. | Ngày xử lý/giá trị có thể lùi qua nhiều ngày làm việc; cần công bố thời gian dự kiến thay vì hứa chắc ngày nhận. |

Dịch vụ tức thời không có nghĩa mọi lệnh đều chắc chắn hoàn tất ngay. Lệnh vẫn có thể bị từ chối do sai thông tin, vượt hạn mức, không đủ số dư, tài khoản thụ hưởng không nhận được hoặc hệ thống tham gia đang gián đoạn. Nếu dịch vụ tức thời không khả dụng, ngân hàng phải áp dụng đúng lựa chọn dự phòng đã công bố: từ chối để khách hàng chọn lại, hoặc chuyển sang tuyến thông thường khi khách hàng đã đồng ý với thời gian và phí mới. Không âm thầm đổi tuyến nếu làm thay đổi phí, thời gian hoặc điều kiện giao dịch.

## 3. Cấu trúc cut-off của ngân hàng

Để xác định lệnh có kịp xử lý trong ngày, cần phân biệt ít nhất ba mốc:

1. **Cut-off khách hàng:** thời điểm cuối cùng ngân hàng cam kết nhận lệnh hợp lệ cho ngày xử lý hiện tại.
2. **Cut-off gửi tuyến thanh toán:** thời điểm cuối cùng hệ thống thanh toán nhận lệnh từ ngân hàng tham gia trong phiên/ngày đó.
3. **Cut-off nội bộ:** mốc sớm hơn mà ngân hàng dùng để kiểm tra, phê duyệt, đối chiếu và chuẩn bị lệnh trước khi gửi ra tuyến.

Cut-off khách hàng thường phải sớm hơn mốc cuối của hệ thống thanh toán để ngân hàng có thời gian kiểm tra, xử lý ngoại lệ và gửi lệnh. Không nên lấy giờ hệ thống thanh toán đóng làm giờ khách hàng có thể gửi lệnh cuối cùng.

Ví dụ minh họa, một tuyến chuyển thông thường có phiên cuối nhận lệnh từ ngân hàng đến 16:30. Ngân hàng công bố cut-off khách hàng là 15:45 để có 45 phút kiểm tra và gửi lệnh. Lệnh hợp lệ được chấp nhận trước 15:45 có thể được đưa vào phiên cuối; lệnh đến sau 15:45 được xếp vào ngày xử lý kế tiếp theo lịch. Các mốc 15:45 và 16:30 chỉ là ví dụ, không phải giờ chuẩn áp dụng cho mọi ngân hàng.

Ngân hàng có thể có nhiều cut-off trong cùng ngày: theo kênh, theo loại tiền, theo giá trị, theo loại người nhận, theo dịch vụ hoặc theo phiên thanh toán. Một lệnh có thể đủ điều kiện cho phiên trước nhưng không đủ thời gian để được xử lý trong phiên sau nếu cần kiểm tra bổ sung.

## 4. Xác định thời điểm lệnh được tính là đã nhận hợp lệ

Thời điểm khách hàng nhấn nút gửi không nhất thiết là thời điểm lệnh được chấp nhận. Ngân hàng phải quy định mốc thời gian có giá trị nghiệp vụ và dùng nhất quán trên các kênh.

Một lệnh thường chỉ đủ điều kiện chấp nhận khi:
- Ngân hàng đã nhận đầy đủ thông tin bắt buộc.
- Tài khoản nguồn và tài khoản thụ hưởng được xác định hợp lệ.
- Khách hàng đã hoàn tất xác thực theo yêu cầu.
- Các chữ ký/phê duyệt cần thiết đã hoàn tất.
- Số dư khả dụng và hạn mức đáp ứng điều kiện.
- Phí/tỷ giá (nếu có) đã được xác nhận theo quy tắc.
- Các kiểm tra bắt buộc khác của giao dịch đã hoàn tất.
- Tuyến thanh toán được xác định và lệnh còn trong thời hạn tiếp nhận.

Nếu khách hàng tạo lệnh lúc 15:40 nhưng cần người thứ hai phê duyệt và người này chỉ ký lúc 16:05, lệnh không nên được tính là đã hoàn tất phê duyệt trước cut-off 15:45. Tùy quy tắc sản phẩm, lệnh có thể được xếp vào ngày xử lý kế tiếp hoặc bị hủy/hết hạn để khách hàng xác nhận lại.

Nếu ngân hàng chỉ ghi nhận thông điệp vào hệ thống lúc 15:44 nhưng lệnh thiếu số tài khoản, thiếu xác thực hoặc chưa đủ tiền, không thể cam kết lệnh được xử lý trong ngày chỉ dựa trên dấu thời gian gửi. Cần phân biệt thời điểm tiếp nhận kỹ thuật với thời điểm chấp nhận nghiệp vụ.

Dấu thời gian phải dùng đồng hồ có thẩm quyền của ngân hàng, được đồng bộ và ghi nhận theo múi giờ áp dụng. Với giao dịch nội địa, cần công bố rõ giờ Việt Nam. Với giao dịch quốc tế, phải lưu cả thời gian hệ thống và múi giờ địa phương/của tuyến liên quan để tránh nhầm ngày khi quy đổi.

## 5. Quy tắc trước, đúng và sau giờ cut-off

Ngân hàng cần quy định rõ cách xử lý tại biên thời gian, đặc biệt khi nhiều lệnh đến sát giờ đóng nhận.

| Thời điểm lệnh hợp lệ được chấp nhận | Kết quả dự kiến với tuyến theo phiên |
|---|---|
| Trước cut-off của phiên đang mở | Xếp vào phiên gần nhất còn nhận lệnh nếu đáp ứng điều kiện của phiên. |
| Đúng thời điểm cut-off | Áp dụng quy tắc biên đã công bố, dựa trên dấu thời gian có thẩm quyền; không xử lý tùy ý giữa các kênh. |
| Sau cut-off nhưng ngân hàng vẫn nhận yêu cầu | Xếp vào ngày xử lý tiếp theo nếu dịch vụ cho phép nhận trước; hiển thị ngày dự kiến. |
| Sau giờ hết hạn tiếp nhận của dịch vụ | Từ chối hoặc yêu cầu khách hàng tạo lệnh trong khung giờ phù hợp. |
| Đến trước cut-off nhưng còn thiếu phê duyệt/tiền | Chưa đủ điều kiện xử lý trong ngày; chuyển chờ hoặc sang ngày sau theo quy tắc. |
| Đến trước cut-off nhưng tuyến thanh toán gặp sự cố | Chuyển trạng thái chờ/tra soát hoặc ngày xử lý sau theo thông báo; không tự báo thành công. |

Ngân hàng cần quyết định mốc biên dùng dấu thời gian nhỏ hơn hay bằng cut-off, và công bố thống nhất. Ví dụ, nếu quy tắc là “trước 15:45:00”, lệnh đúng 15:45:00 sẽ không thuộc nhóm trước giờ. Nếu quy tắc là “đến và được chấp nhận không muộn hơn 15:45:00”, lệnh có dấu thời gian đúng mốc có thể được tính. Không để mỗi kênh hiểu khác nhau.

Nếu lệnh được tiếp nhận trước cut-off nhưng chờ kiểm tra thủ công, ngân hàng cần công bố liệu thời điểm hoàn tất kiểm tra có quyết định ngày xử lý hay không. Khách hàng cần nhìn thấy trạng thái “chờ xác minh” và không được hiểu là đã được xếp vào phiên.

## 6. Xác định ngày xử lý tiếp theo

Ngày xử lý tiếp theo không đơn giản là ngày lịch liền sau. Ngân hàng phải xét lịch làm việc của ngân hàng gửi, hệ thống thanh toán, ngân hàng nhận và đồng tiền/tuyến thanh toán.

Với chuyển nội địa theo phiên, một quy tắc tham khảo là:

1. Xác định ngày và giờ ngân hàng nhận/chấp nhận lệnh.
2. Xác định tuyến thanh toán phù hợp với số tiền, đồng tiền, loại người nhận và lựa chọn khách hàng.
3. Kiểm tra tuyến có hoạt động trong ngày hiện tại không.
4. Kiểm tra lệnh đã hoàn tất các điều kiện trước cut-off khách hàng chưa.
5. Nếu đủ điều kiện, xác định phiên/ngày xử lý hiện tại; nếu không, tìm ngày làm việc tiếp theo mà tuyến thanh toán có hoạt động.
6. Kiểm tra ngày nghỉ, lịch đặc biệt và giờ cut-off của ngày đó.
7. Tính ngày giá trị và thời gian dự kiến ghi có theo quy tắc tuyến.
8. Thông báo ngày xử lý dự kiến và trạng thái cho khách hàng.

Ví dụ: ngân hàng công bố cut-off chuyển thông thường là 16:00 ngày làm việc. Khách hàng gửi lệnh hợp lệ lúc 16:20 thứ Sáu. Thứ Bảy và Chủ nhật không có phiên của tuyến thông thường, nên ngày xử lý dự kiến là thứ Hai nếu thứ Hai là ngày làm việc. Nếu thứ Hai là ngày nghỉ lễ, ngày xử lý dự kiến chuyển sang thứ Ba hoặc ngày làm việc kế tiếp theo lịch chính thức. Đây là ví dụ lịch giả định; phải tra lịch thực tế của tuyến và ngân hàng tham gia.

Với tuyến tức thời hoạt động 24/7, ngày cuối tuần hoặc ngoài giờ không nhất thiết làm lệnh chuyển sang ngày làm việc tiếp theo. Nếu lệnh đáp ứng điều kiện và hệ thống đang hoạt động, giao dịch có thể xử lý ngay. Nếu tuyến tức thời không khả dụng, việc chuyển sang tuyến khác phải theo lựa chọn và điều khoản đã công bố.

## 7. Lịch ngày làm việc, ngày nghỉ và lịch riêng theo đồng tiền

Một ngày được xem là ngày xử lý chỉ khi các bên cần thiết trong tuyến thanh toán có thể tiếp nhận và xử lý theo lịch áp dụng. Ngân hàng cần quản lý lịch theo từng loại dịch vụ.

Các yếu tố lịch cần xét:
- Ngày làm việc của ngân hàng gửi.
- Ngày làm việc và phiên hoạt động của hệ thống thanh toán.
- Ngày làm việc của ngân hàng nhận.
- Lịch nghỉ lễ, nghỉ bù, cuối tuần và lịch vận hành đặc biệt.
- Đồng tiền thanh toán và lịch của thị trường/tổ chức thanh toán liên quan.
- Múi giờ và giờ mùa hè (nếu có) của các bên tham gia giao dịch quốc tế.
- Thông báo đóng/mở sớm, bảo trì hoặc thay đổi lịch từ đơn vị vận hành.

Không dùng một lịch ngày làm việc chung cho tất cả đồng tiền và tuyến. Ví dụ, lệnh quốc tế bằng USD có thể phụ thuộc ngày làm việc của ngân hàng đại lý hoặc hệ thống thanh toán USD; lệnh bằng EUR có thể phụ thuộc lịch khác. Ngày làm việc tại Việt Nam không bảo đảm các bên trung gian ở nước ngoài cũng đang hoạt động.

Nếu ngày dự kiến xử lý rơi vào ngày nghỉ của một bên bắt buộc tham gia, hệ thống phải chuyển sang ngày phù hợp kế tiếp theo quy tắc của tuyến. Nếu có nhiều ngày nghỉ liên tiếp, ngày xử lý tiếp theo là ngày đầu tiên mà các thành phần bắt buộc có thể thực hiện nghiệp vụ, không phải ngày làm việc tiếp theo của riêng ngân hàng gửi.

## 8. Phân biệt ngày xử lý, ngày quyết toán và ngày giá trị

Các ngày này ảnh hưởng tới cam kết thời gian, số dư và lãi của khách hàng.

| Khái niệm | Ví dụ ý nghĩa | Điều ngân hàng cần công bố/lưu |
|---|---|---|
| Ngày khách hàng gửi | Ngày khách hàng khởi tạo lệnh. | Thời điểm gửi và mã tiếp nhận. |
| Ngày ngân hàng chấp nhận | Ngày lệnh đủ điều kiện được nhận xử lý. | Kết quả kiểm tra, thời điểm chấp nhận và tuyến được chọn. |
| Ngày xử lý | Ngày lệnh được đưa vào phiên hoặc xử lý trên tuyến. | Phiên, ngày gửi ra hệ thống và trạng thái. |
| Ngày quyết toán | Ngày nghĩa vụ liên ngân hàng được quyết toán. | Mã tham chiếu, ngày quyết toán và kết quả từ hệ thống. |
| Ngày ghi có | Ngày ngân hàng nhận ghi có tài khoản người thụ hưởng. | Thời điểm ghi sổ và số tiền thực nhận. |
| Ngày giá trị | Ngày hiệu lực tài chính theo quy tắc áp dụng. | Ngày tính lãi/hiệu lực và căn cứ lựa chọn. |

Ví dụ, khách hàng gửi lệnh sau cut-off vào thứ Sáu. Ngân hàng tiếp nhận lúc đó, nhưng ngày xử lý có thể là thứ Hai; ngày quyết toán và ngày ghi có phụ thuộc tuyến. Ngân hàng không được hiển thị thứ Sáu là ngày xử lý nếu lệnh thực tế được gửi đi vào thứ Hai.

Ngày giá trị phải tuân theo quy định của tuyến và điều khoản sản phẩm. Không tự lùi ngày giá trị để làm cho giao dịch có vẻ hoàn tất trong ngày gửi. Nếu có cơ chế ngày giá trị khác ngày ghi sổ, cần thể hiện rõ và tính lãi đúng theo cơ chế đó.

## 9. Số dư, giữ tiền và hạn mức khi lệnh chờ ngày xử lý tiếp theo

Khi lệnh được chấp nhận sau cut-off hoặc trước ngày nghỉ, ngân hàng phải quyết định có giữ tiền ngay hay chỉ kiểm tra số dư khi đến ngày xử lý. Cách xử lý ảnh hưởng trực tiếp đến số dư khả dụng và khả năng khách hàng sử dụng tiền trong thời gian chờ.

### 9.1. Giữ tiền ngay khi chấp nhận lệnh

Nếu sản phẩm quy định giữ tiền khi lệnh được chấp nhận, số dư khả dụng giảm ngay nhưng số dư sổ chưa nhất thiết giảm. Khoản giữ cần liên kết với mã lệnh, số tiền, phí và ngày dự kiến xử lý. Khi lệnh được gửi đi và ghi nợ, khoản giữ chuyển thành bút toán ghi nợ một lần.

Nếu lệnh hết hạn, bị hủy hoặc không thể xử lý, ngân hàng phải giải phóng khoản giữ theo thời hạn và thông báo. Không để khoản giữ tồn tại vô thời hạn chỉ vì lệnh đã qua cut-off.

### 9.2. Không giữ tiền cho đến ngày xử lý

Nếu ngân hàng không giữ tiền trong thời gian chờ, khách hàng vẫn có thể sử dụng số dư. Đến ngày xử lý, ngân hàng phải kiểm tra lại số dư khả dụng, hạn mức, trạng thái tài khoản và điều kiện phê duyệt. Nếu không đủ tiền, lệnh có thể bị từ chối hoặc chuyển trạng thái chờ theo chính sách; không tự ghi nợ vượt số dư.

Khách hàng cần được thông báo rằng việc tiếp nhận lệnh chưa bảo đảm tiền sẽ được chuyển nếu số dư thay đổi trước ngày xử lý.

### 9.3. Kiểm tra lại hạn mức và quyền phê duyệt

Lệnh được tạo trước cut-off nhưng chuyển sang ngày khác có thể gặp thay đổi hạn mức ngày, quyền người ký, trạng thái tài khoản hoặc chính sách tuyến. Ngân hàng cần xác định điều kiện nào được chốt tại thời điểm chấp nhận và điều kiện nào phải kiểm tra lại khi xử lý.

Nếu lệnh doanh nghiệp cần hai cấp phê duyệt và một người ký bị thu hồi quyền trước khi lệnh được gửi đi, ngân hàng phải áp dụng quy tắc hiệu lực quyền đã công bố. Không coi phê duyệt cũ luôn hợp lệ cho mọi ngày nếu hợp đồng hoặc chính sách yêu cầu kiểm tra lại.

## 10. Phí, tỷ giá và lựa chọn dịch vụ khi lệnh chuyển sang ngày sau

Thời điểm xử lý có thể làm thay đổi phí, tỷ giá hoặc thời gian dự kiến nhận tiền. Ngân hàng cần quy định khoản nào được chốt tại lúc khách hàng xác nhận và khoản nào được xác định tại lúc thực hiện.

| Nội dung | Câu hỏi nghiệp vụ cần quy định |
|---|---|
| Phí chuyển tiền | Phí được chốt khi nhận lệnh, khi chấp nhận hay khi gửi ra tuyến? Nếu chuyển sang ngày sau, có thay đổi biểu phí không? |
| Phí khẩn/ưu tiên | Nếu lệnh không kịp phiên ưu tiên và chuyển sang phiên thường, có thu phí khẩn không? Khách hàng có cần xác nhận lại? |
| Tỷ giá | Báo giá có hiệu lực trong bao lâu? Nếu hết hạn trước ngày xử lý, có cần báo lại và khách hàng chấp thuận? |
| Số tiền nhận | Nếu tỷ giá thay đổi, số tiền ghi có có thay đổi hay số tiền nguồn được cố định? |
| Thuế/phí khác | Khoản thu nào phát sinh theo ngày xử lý hoặc theo nơi nhận? |
| Hủy lệnh | Nếu khách hàng không chấp nhận phí/tỷ giá mới, có thể hủy không và khoản giữ được giải phóng khi nào? |

Với chuyển nội tệ không có quy đổi, phí vẫn cần được xác định rõ nếu lệnh được xử lý ngày tiếp theo. Không thu thêm phí chỉ vì cùng một lệnh được xếp lại sang ngày sau, trừ khi biểu phí và điều khoản dịch vụ cho phép.

Với giao dịch ngoại tệ, báo giá có thể hết hiệu lực trước ngày xử lý. Nếu phải lấy tỷ giá mới, ngân hàng cần báo số tiền nguồn/đích mới và yêu cầu khách hàng xác nhận theo điều kiện dịch vụ. Không âm thầm thay tỷ giá đã chấp nhận rồi ghi nợ số tiền khác.

## 11. Lệnh khẩn, lệnh giá trị lớn và lệnh doanh nghiệp

Lệnh khẩn hoặc giá trị lớn có thể có cut-off sớm hơn hoặc tuyến thanh toán riêng. Khách hàng có thể cần nộp lệnh trước thời hạn để ngân hàng xác minh hồ sơ, nguồn tiền, mục đích và phê duyệt.

Đối với doanh nghiệp, ngân hàng cần xét:
- Giờ nhận file/lệnh của kênh doanh nghiệp.
- Thời gian kiểm tra cấu trúc file và từng dòng.
- Thời gian người có thẩm quyền phê duyệt.
- Hạn mức theo người lập, người duyệt, tài khoản và tổng lô.
- Giờ cut-off của tuyến thanh toán.
- Khả năng xử lý từng giao dịch riêng lẻ hoặc cả lô.
- Chính sách với dòng lỗi, dòng thiếu phê duyệt và dòng vượt hạn mức.

Một file được tải lên trước cut-off nhưng còn chờ chữ ký không nhất thiết được xử lý trong ngày. Nếu từng dòng có thể được chấp nhận độc lập, ngân hàng phải trả kết quả theo từng dòng; không gắn trạng thái thành công cho toàn file khi chỉ một phần được gửi.

Lệnh giá trị lớn có thể cần kiểm tra hạn mức thanh toán, số dư và thời gian quyết toán. Nếu không đủ điều kiện trước cut-off, ngân hàng cần thông báo ngày xử lý dự kiến mới hoặc yêu cầu khách hàng chọn dịch vụ khác. Không chia nhỏ một lệnh thành nhiều lệnh để né hạn mức hoặc quy tắc phê duyệt.

## 12. Trạng thái lệnh theo khung giờ và ngày xử lý

Trạng thái phải thể hiện lệnh đang ở bước nào và vì sao chưa được xử lý. Một bộ trạng thái tham khảo:

| Trạng thái | Ý nghĩa | Thông tin cần hiển thị |
|---|---|---|
| Mới tạo | Khách hàng đang nhập hoặc chưa gửi xác nhận cuối. | Chưa được ngân hàng tiếp nhận. |
| Đã tiếp nhận | Ngân hàng nhận thông điệp và cấp mã tiếp nhận. | Chưa khẳng định đã đủ điều kiện xử lý. |
| Chờ xác thực/phê duyệt | Thiếu xác thực hoặc chữ ký bắt buộc. | Ai cần hoàn tất và thời hạn trước cut-off nếu có. |
| Chờ bổ sung thông tin | Lệnh thiếu dữ liệu hoặc cần xác minh. | Trường cần bổ sung và ảnh hưởng đến ngày xử lý. |
| Đã chấp nhận | Lệnh đủ điều kiện và được nhận theo dịch vụ. | Ngày xử lý dự kiến, tuyến và trạng thái giữ tiền. |
| Đã xếp lịch ngày sau | Lệnh hợp lệ nhưng đã qua cut-off/ngày nghỉ. | Ngày xử lý tiếp theo dự kiến và lý do chuyển lịch. |
| Đang gửi hệ thống thanh toán | Ngân hàng đang gửi lệnh ra tuyến. | Mã tham chiếu nội bộ và thời điểm gửi. |
| Đã được hệ thống thanh toán chấp nhận | Tuyến thanh toán xác nhận tiếp nhận. | Mã tham chiếu bên ngoài; chưa nhất thiết là đã ghi có người nhận. |
| Đã quyết toán | Nghĩa vụ liên ngân hàng đã được quyết toán. | Ngày quyết toán và kết quả. |
| Đã ghi có người nhận | Ngân hàng thụ hưởng ghi có tài khoản đích. | Thời điểm, số tiền và ngày giá trị nếu có. |
| Bị từ chối | Lệnh không được chấp nhận hoặc bị từ chối ở một bước. | Lý do và hướng xử lý. |
| Đang tra soát/chưa rõ kết quả | Chưa xác định được trạng thái cuối cùng. | Mã lệnh gốc, người xử lý và thời hạn cập nhật. |
| Đã trả lại/đã hoàn | Lệnh bị trả lại hoặc tiền được hoàn về. | Mã giao dịch gốc, số tiền hoàn và ngày ghi có lại. |

Không gộp “đã tiếp nhận”, “đã chấp nhận”, “đã quyết toán” và “đã ghi có” thành một trạng thái “thành công”. Khách hàng cần biết chính xác ngân hàng đã làm đến bước nào.

## 13. Bút toán và tác động số dư theo thời điểm xử lý

Thời điểm giữ tiền, ghi nợ tài khoản nguồn và ghi có tài khoản thụ hưởng có thể khác nhau. Ngân hàng cần xác định rõ mốc ghi sổ theo quy tắc tuyến và hợp đồng.

### 13.1. Khi tiếp nhận và giữ tiền

Nếu chỉ tiếp nhận lệnh, chưa giữ tiền và chưa ghi nợ, số dư sổ và số dư khả dụng không thay đổi. Nếu ngân hàng đặt giữ tiền, số dư khả dụng giảm nhưng số dư sổ vẫn giữ nguyên.

Ví dụ tài khoản nguồn có số dư sổ 50.000.000 đồng. Khách hàng gửi lệnh 20.000.000 đồng sau cut-off và ngân hàng giữ tiền theo điều khoản:

| Chỉ tiêu | Trước lệnh | Sau khi giữ tiền |
|---|---:|---:|
| Số dư sổ | 50.000.000 | 50.000.000 |
| Khoản giữ cho lệnh | 0 | 20.000.000 |
| Số dư khả dụng trước khoản giữ khác | 50.000.000 | 30.000.000 |

### 13.2. Khi gửi lệnh và ghi nợ

Khi lệnh được thực hiện và ngân hàng ghi nợ tài khoản nguồn, khoản giữ được chuyển thành ghi nợ. Ở mức sơ đồ kế toán minh họa:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nợ tiền gửi khách hàng | Tiền gửi khách hàng A: 20.000.000 | |
| Ghi nhận khoản phải trả/đối ứng thanh toán liên ngân hàng | | Tài khoản thanh toán/đối ứng liên ngân hàng: 20.000.000 |

Tên tài khoản đối ứng thực tế phụ thuộc cơ chế quyết toán và hệ thống tài khoản kế toán của ngân hàng. Có thể là tài khoản thanh toán, tài khoản bù trừ hoặc tài khoản trung gian theo từng tuyến.

### 13.3. Khi ngân hàng nhận ghi có cho người thụ hưởng

Ngân hàng nhận ghi có tài khoản khách hàng sau khi nhận kết quả hợp lệ từ tuyến thanh toán và đáp ứng điều kiện ghi có. Ở mức sơ đồ minh họa, ngân hàng nhận ghi nợ tài khoản thanh toán/đối ứng và ghi có nghĩa vụ tiền gửi khách hàng thụ hưởng.

Không mặc định thời điểm ngân hàng gửi ghi nợ nguồn cũng là thời điểm ngân hàng nhận ghi có tài khoản đích. Nếu lệnh bị trả lại sau quyết toán, khoản hoàn phải được ghi nhận theo giao dịch trả lại có liên kết với mã gốc; không xóa bút toán ban đầu.

### 13.4. Lệnh bị chuyển sang ngày sau

Nếu lệnh đã được chấp nhận và giữ tiền, khoản giữ có thể tiếp tục qua ngày nghỉ theo thời hạn đã công bố. Nếu ngân hàng chưa giữ tiền, phải kiểm tra lại số dư và hạn mức vào ngày xử lý. Ngày giá trị và ngày tính lãi phải theo quy tắc tuyến; không tự coi ngày tạo lệnh là ngày tiền đã rời tài khoản.

## 14. Gửi lại cùng lệnh và hai lệnh chuyển độc lập

Khách hàng có thể gửi lại lệnh vì không thấy phản hồi trước cut-off hoặc sau khi lệnh được xếp lịch ngày sau. Ngân hàng phải phân biệt yêu cầu tra cứu/gửi lại cùng lệnh với một lệnh chuyển mới.

| Tiêu chí | Gửi lại cùng lệnh | Hai lệnh độc lập |
|---|---|---|
| Mã yêu cầu | Cùng mã lệnh/khóa chống lặp. | Mỗi lệnh có mã riêng. |
| Thời điểm | Có thể gửi lại trước hoặc sau cut-off. | Mỗi lệnh có thời điểm tiếp nhận và điều kiện xử lý riêng. |
| Nội dung | Cùng tài khoản nguồn/đích, số tiền, đồng tiền và người nhận. | Có thể trùng hoàn toàn nhưng là hai chỉ thị riêng. |
| Ngày xử lý | Giữ ngày xử lý/trạng thái của lệnh gốc nếu đã được chấp nhận. | Mỗi lệnh xác định cut-off và ngày xử lý riêng. |
| Ghi nợ | Chỉ một lần cho lệnh gốc. | Mỗi lệnh ghi nợ một lần nếu thành công. |
| Đối soát | Liên kết lần gửi lại với mã giao dịch gốc. | Đối soát riêng từng mã và từng kết quả. |

Ví dụ, khách hàng gửi lệnh chuyển 10.000.000 đồng lúc 16:10 sau cut-off 16:00. Ngân hàng đã tiếp nhận và xếp lịch xử lý ngày làm việc tiếp theo. Khách hàng bấm gửi lại cùng mã lúc 16:15 vì chưa thấy tiền chuyển. Hệ thống phải trả trạng thái lệnh gốc và ngày xử lý dự kiến; không tạo thêm một lệnh 10.000.000 đồng.

Nếu khách hàng chủ động tạo một lệnh mới 10.000.000 đồng với mã khác, đó có thể là giao dịch độc lập. Ngân hàng phải kiểm tra ý định, quyền phê duyệt, số dư và hạn mức cho lệnh mới. Nếu cả hai lệnh đều hợp lệ, có thể phát sinh hai lần ghi nợ và hai lần ghi có. Không coi hai lệnh là trùng chỉ vì cùng số tiền và người nhận.

Nếu lệnh gốc đang ở trạng thái chưa rõ kết quả sau khi gửi ra hệ thống thanh toán, khách hàng cần được hướng dẫn tra cứu mã gốc. Không khuyến khích tạo lệnh mới cho đến khi biết lệnh đầu đã thất bại hay thành công.

## 15. Hủy lệnh, thay đổi ngày xử lý và hoàn trả

Khả năng hủy phụ thuộc trạng thái lệnh và quy tắc của tuyến thanh toán. Lệnh đã gửi ra hệ thống hoặc đã quyết toán có thể không còn hủy được theo yêu cầu đơn phương của khách hàng.

| Trạng thái | Khả năng hủy/thay đổi | Cách xử lý |
|---|---|---|
| Mới tạo/chưa gửi | Có thể hủy theo kênh. | Không có bút toán tiền. |
| Đã tiếp nhận, chờ xác thực | Có thể hủy trước thời hạn theo điều khoản. | Ghi nhận hủy và không xếp phiên. |
| Đã chấp nhận, đang chờ ngày xử lý | Có thể hủy nếu dịch vụ cho phép và lệnh chưa gửi ra tuyến. | Giải phóng khoản giữ; lưu thời điểm hủy. |
| Đã gửi sang hệ thống thanh toán | Phải tra cứu khả năng thu hồi theo quy tắc tuyến. | Không hứa hủy thành công trước khi có xác nhận. |
| Đã quyết toán | Thường không thể xóa giao dịch đã quyết toán; có thể yêu cầu thu hồi/hoàn theo quy trình riêng. | Lập yêu cầu thu hồi hoặc giao dịch hoàn trả có tham chiếu gốc. |
| Đã ghi có người nhận | Không tự động ghi nợ ngược tài khoản đích. | Xử lý theo cơ chế thu hồi, đồng ý của bên nhận hoặc căn cứ có thẩm quyền. |
| Đã bị trả lại | Hoàn tiền theo luồng trả lại. | Liên kết mã gốc, số tiền, phí và ngày ghi có lại. |

Nếu lệnh được xếp lịch ngày sau và khách hàng thay đổi thông tin, ngân hàng cần xác định thay đổi đó có làm thay đổi nội dung đã được phê duyệt không. Thay đổi số tiền, tài khoản đích, đồng tiền hoặc người nhận thường là nội dung trọng yếu và có thể cần tạo lệnh mới/thu thập phê duyệt lại. Không sửa trực tiếp nội dung lệnh đã ký mà không lưu dấu vết.

## 16. Tải cao, sát cut-off và yêu cầu độ trễ

Gần giờ cut-off, nhiều lệnh có thể đến đồng thời. Ngân hàng cần bảo đảm lệnh hợp lệ được sắp xếp và xử lý theo quy tắc công bố, không phụ thuộc vào kênh nào gửi trước nếu dấu thời gian và điều kiện chấp nhận khác nhau.

Các chỉ tiêu cần theo dõi:
- Độ trễ từ khi gửi đến khi tiếp nhận.
- Độ trễ kiểm tra thông tin, số dư, hạn mức và phê duyệt.
- Độ trễ từ chấp nhận đến xếp phiên và gửi hệ thống thanh toán.
- Độ trễ nhận xác nhận từ hệ thống thanh toán.
- Độ trễ cập nhật trạng thái và số dư cho khách hàng.
- Số lượng lệnh trong hàng đợi theo từng tuyến và thời gian còn lại trước cut-off.
- Tỷ lệ lệnh hợp lệ trước cut-off được gửi đúng phiên; theo dõi p95/p99 thay vì chỉ thời gian trung bình.

Ngưỡng cụ thể phải theo cam kết dịch vụ của ngân hàng và tuyến thanh toán. Ví dụ minh họa để thảo luận: 95% yêu cầu tra cứu cut-off/ngày xử lý phản hồi trong 2 giây; 99% lệnh đã được chấp nhận trước cut-off được gửi vào phiên đã cam kết trong cửa sổ 60 giây; 99% thay đổi trạng thái sau khi nhận phản hồi tuyến được cập nhật trong 5 giây. Đây không phải chuẩn chung cho mọi ngân hàng.

Khi tải cao, ngân hàng cần bảo đảm:
- Không nhận lệnh sau cut-off rồi gắn nhầm ngày xử lý hiện tại.
- Không đẩy lệnh chưa đủ chữ ký hoặc chưa đủ tiền vào phiên.
- Lệnh hợp lệ được sắp xếp theo quy tắc ưu tiên đã công bố.
- Không bỏ sót lệnh đã chấp nhận trước cut-off.
- Một lệnh chỉ có một lần ghi nợ dù được gửi lại hoặc tác vụ chạy lại.
- Hai lệnh độc lập vẫn được xử lý riêng và cùng kiểm tra hạn mức/số dư.
- Không để hàng đợi quá tải làm lệnh mất mã tham chiếu hoặc mất dấu thời điểm tiếp nhận.
- Nếu không kịp phiên vì sự cố, cập nhật ngày xử lý mới và lý do; không tự chuyển trạng thái thành thành công.

## 17. Giao dịch chưa rõ kết quả và đối soát cuối ngày

Lệnh có thể đã được gửi sang hệ thống thanh toán nhưng ngân hàng chưa nhận được phản hồi. Timeout không chứng minh lệnh thất bại. Đặc biệt khi timeout xảy ra sát cut-off, việc gửi lại thành lệnh mới có thể làm khách hàng bị ghi nợ hai lần hoặc khiến hai lệnh cùng được đưa vào hai ngày xử lý khác nhau.

Quy trình xử lý:
1. Giữ trạng thái đang xử lý/chưa rõ kết quả; lưu mã lệnh gốc, thời điểm nhận/chấp nhận, ngày xử lý dự kiến, tuyến, số tiền, đồng tiền và tài khoản nguồn/đích.
2. Khi nhận lại cùng mã, tra cứu trạng thái lệnh gốc; không tạo yêu cầu thanh toán mới.
3. Đối chiếu nhật ký gửi, mã tham chiếu hệ thống thanh toán, trạng thái quyết toán và bút toán tài khoản nguồn.
4. Nếu hệ thống thanh toán đã chấp nhận hoặc quyết toán, tiếp tục tra cứu kết quả ghi có tại ngân hàng nhận; không ghi nợ lần hai.
5. Nếu hệ thống từ chối trước quyết toán, giải phóng khoản giữ hoặc hoàn bút toán ghi nợ theo quy tắc; thông báo lý do.
6. Nếu lệnh chưa được gửi do đã qua cut-off, giữ trạng thái xếp lịch ngày sau hoặc thông báo ngày xử lý mới; không tạo mã giao dịch khác.
7. Nếu chưa thể xác định, đưa vào danh sách tra soát có người phụ trách, thời hạn cập nhật và bằng chứng còn thiếu.

Đối soát cuối ngày cần khớp từng mã lệnh giữa:
- Lệnh khách hàng và trạng thái tiếp nhận/chấp nhận của ngân hàng gửi.
- Danh sách lệnh được xếp vào từng phiên.
- Nhật ký gửi và phản hồi của hệ thống thanh toán.
- Tài khoản thanh toán/đối ứng liên ngân hàng và bút toán ghi nợ nguồn.
- Xác nhận quyết toán, thông báo trả lại hoặc trạng thái chưa rõ.
- Xác nhận ghi có từ ngân hàng thụ hưởng nếu tuyến cung cấp.
- Khoản giữ tiền, khoản hoàn và số dư khả dụng của khách hàng.

Không chỉ đối chiếu tổng số tiền theo ngày. Tổng ghi nợ và tổng ghi có có thể cân bằng nhưng một lệnh bị gửi hai lần và một lệnh khác bị bỏ sót. Phải đối chiếu theo mã tham chiếu, số tiền, đồng tiền, tài khoản, ngày xử lý và trạng thái cuối cùng.

## 18. Hồ sơ và dấu vết kiểm toán

Mỗi lệnh cần lưu đủ thông tin để giải thích vì sao lệnh được xếp vào ngày xử lý hiện tại hay ngày tiếp theo.

| Nhóm dữ liệu | Thông tin cần lưu |
|---|---|
| Lệnh | Mã lệnh, người gửi, tài khoản nguồn/đích, số tiền, đồng tiền, nội dung và kênh. |
| Thời gian | Thời điểm tạo, gửi, tiếp nhận, chấp nhận, phê duyệt, xếp phiên, gửi tuyến, quyết toán và ghi có. |
| Cut-off | Mã phiên bản lịch, cut-off khách hàng, cut-off tuyến, múi giờ và quy tắc biên đã áp dụng. |
| Lịch | Ngày làm việc/ngày nghỉ của ngân hàng gửi, tuyến, ngân hàng nhận và đồng tiền. |
| Phê duyệt | Người khởi tạo, người duyệt, thời điểm, phương thức xác thực và trạng thái quyền. |
| Số dư | Số dư sổ/khả dụng trước và sau, khoản giữ, thời điểm ghi nợ và giải phóng. |
| Phí/tỷ giá | Biểu phí, thời điểm chốt phí, báo giá, tỷ giá và sự chấp thuận của khách hàng. |
| Tuyến thanh toán | Loại dịch vụ, phiên, mã tham chiếu ngoài, phản hồi và trạng thái quyết toán. |
| Ngày xử lý | Ngày dự kiến ban đầu, ngày thực tế, lý do thay đổi và thông báo khách hàng. |
| Ngoại lệ | Lệnh trễ, lỗi phiên, thiếu phê duyệt, thiếu tiền, timeout, trả lại và người xử lý. |
| Đối soát | Kết quả so khớp, chênh lệch, thời điểm xử lý và bằng chứng đóng ngoại lệ. |

Lịch cut-off phải có phiên bản và ngày hiệu lực. Nếu ngân hàng thay đổi giờ nhận lệnh do ngày lễ, bảo trì hoặc thông báo từ hệ thống thanh toán, cần lưu ai phê duyệt thay đổi, thời điểm công bố và các lệnh đã được tiếp nhận theo lịch cũ.

## 19. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Lệnh hợp lệ trước cut-off | Đủ thông tin, xác thực, tiền và phê duyệt trước mốc cuối. | Được xếp vào phiên/ngày hiện tại theo tuyến; lưu thời điểm chấp nhận. |
| Lệnh sau cut-off | Lệnh hợp lệ đến sau giờ ngừng nhận trong ngày. | Hiển thị ngày xử lý tiếp theo theo lịch; không gắn nhầm ngày hiện tại. |
| Lệnh đúng tại cut-off | Gửi đúng dấu thời gian biên. | Áp dụng nhất quán quy tắc trước/đến không muộn hơn; các kênh cho cùng kết quả. |
| Gửi trước cut-off, duyệt sau cut-off | Lệnh doanh nghiệp cần thêm chữ ký sau mốc. | Chưa được coi là đủ điều kiện trong ngày; chuyển ngày sau hoặc hết hạn theo chính sách. |
| Tiếp nhận trước cut-off nhưng thiếu tiền | Số dư khả dụng không đủ khi kiểm tra. | Không chấp nhận để xử lý trong ngày; không ghi nợ vượt số dư. |
| Lệnh qua tuyến tức thời ngoài giờ | Dịch vụ và các bên tham gia hỗ trợ 24/7, lệnh đủ điều kiện. | Xử lý theo tuyến tức thời; không tự chuyển sang ngày làm việc tiếp theo chỉ vì ngoài giờ hành chính. |
| Tuyến tức thời gián đoạn | Lệnh không thể đi qua tuyến đã chọn. | Trả trạng thái lỗi/chờ; chỉ chuyển tuyến dự phòng nếu điều khoản và sự chấp thuận cho phép. |
| Chuyển thông thường sau cut-off thứ Sáu | Thứ Bảy, Chủ nhật không có phiên tuyến. | Ngày xử lý dự kiến là ngày làm việc kế tiếp theo lịch tuyến, thường là thứ Hai nếu không nghỉ lễ. |
| Ngày làm việc kế tiếp là ngày nghỉ | Ngày dự kiến đầu tiên trùng ngày nghỉ. | Chuyển tới ngày hoạt động tiếp theo của các bên bắt buộc; hiển thị lý do. |
| Nhiều ngày nghỉ liên tiếp | Lịch có kỳ nghỉ kéo dài. | Tính đúng ngày đầu tiên tuyến có thể xử lý; không cộng đơn giản một ngày lịch. |
| Khác lịch ngân hàng và hệ thống thanh toán | Ngân hàng mở nhưng tuyến đóng hoặc ngược lại. | Áp dụng lịch của tuyến cần thiết và quy tắc dịch vụ; không hứa xử lý khi tuyến không nhận. |
| Chuyển ngoại tệ/quốc tế | Có ngày nghỉ ở ngân hàng đại lý hoặc thị trường tiền tệ. | Tính ngày xử lý/giá trị theo lịch liên quan và múi giờ; thông báo thời gian dự kiến. |
| Lệnh khẩn/giá trị lớn | Lệnh cần tuyến hoặc phê duyệt riêng. | Kiểm tra cut-off, ngưỡng, thời gian phê duyệt và khả năng quyết toán; không tự hạ cấp tuyến. |
| Lệnh theo lô | File được gửi trước cut-off nhưng một số dòng lỗi/chưa duyệt. | Trả trạng thái từng dòng; chỉ dòng đủ điều kiện được xếp phiên. |
| Giữ tiền khi chờ ngày sau | Ngân hàng áp dụng cơ chế giữ tiền. | Số dư khả dụng giảm đúng một lần; số dư sổ chỉ giảm khi ghi nợ; giải phóng khi hủy/thất bại. |
| Không giữ tiền khi chờ ngày sau | Số dư có thể thay đổi trước ngày xử lý. | Kiểm tra lại số dư/hạn mức vào ngày xử lý; từ chối hoặc xử lý theo chính sách nếu thiếu tiền. |
| Thay đổi cut-off đặc biệt | Có thông báo đóng sớm/mở muộn do lịch vận hành. | Áp dụng đúng phiên bản lịch và ngày hiệu lực; lưu thông báo và cập nhật khách hàng. |
| Phí khi chuyển ngày | Lệnh sau cut-off được xếp lịch ngày tiếp theo. | Thu phí theo quy tắc đã công bố; không thu trùng do xếp lịch hoặc gửi lại. |
| Tỷ giá hết hiệu lực | Lệnh ngoại tệ được xếp sang ngày khác sau khi báo giá hết hạn. | Lấy báo giá mới và xin chấp thuận nếu cần; không tự thay tỷ giá đã chốt. |
| Gửi lại cùng lệnh sau cut-off | Cùng mã lệnh được gửi lại khi lệnh đang chờ ngày xử lý. | Trả trạng thái và ngày xử lý của lệnh gốc; không tạo thêm lần ghi nợ. |
| Hai lệnh độc lập cùng người nhận | Hai mã lệnh riêng, cùng số tiền và người nhận. | Xử lý riêng nếu hợp lệ; mỗi lệnh có cut-off, ngày xử lý và bút toán riêng. |
| Timeout sau khi gửi tuyến | Không nhận được phản hồi cuối cùng từ hệ thống thanh toán. | Tra cứu mã gốc và đối soát; không gửi lệnh mới hoặc ghi nợ lần hai. |
| Lệnh bị trả lại | Hệ thống thanh toán/ngân hàng nhận từ chối sau khi nhận lệnh. | Cập nhật trạng thái trả lại, xử lý khoản giữ/hoàn tiền và thông báo lý do. |
| Lệnh đã quyết toán nhưng chưa thấy ghi có | Có xác nhận quyết toán, chưa có xác nhận ghi có tài khoản đích. | Tra soát ngân hàng nhận; không coi là thất bại và không tạo lệnh thay thế. |
| Tải cao sát cut-off | Nhiều lệnh đến trong khoảng thời gian ngắn trước giờ đóng. | Lưu đúng dấu thời gian, không bỏ sót lệnh đã chấp nhận; p95/p99 trong ngưỡng đã thống nhất. |
| Đối soát cuối ngày | Có lệnh thành công, chờ, trả lại, chuyển ngày sau và chưa rõ kết quả. | Khớp từng mã lệnh với phiên, ngày xử lý, bút toán, quyết toán và trạng thái; mọi chênh lệch có người xử lý. |

Nghiệm thu chỉ đạt khi ngân hàng xác định đúng tuyến và lịch áp dụng, phân biệt tiếp nhận với chấp nhận, tính đúng cut-off và ngày xử lý tiếp theo, phản ánh chính xác số dư/giữ tiền/phí, và đối soát được từng lệnh đến trạng thái cuối cùng. Một lệnh gửi lại cùng mã chỉ được xử lý một lần; hai lệnh có mã riêng và ý định riêng vẫn có thể cùng được thực hiện nếu đáp ứng điều kiện.
