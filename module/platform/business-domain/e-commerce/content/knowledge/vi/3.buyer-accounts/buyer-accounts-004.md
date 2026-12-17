# Xử lý giỏ hàng khi đăng nhập, đăng xuất và chuyển tài khoản

> Trọng tâm là nối đúng lựa chọn mua với đúng chủ thể trong lúc danh tính sử dụng trình duyệt thay đổi. Nguyên tắc cốt lõi: đăng nhập có thể làm thay đổi giỏ và điều kiện ưu đãi, nhưng đăng xuất hay chuyển tài khoản không được tự chuyển đơn, giữ hàng, khoản thu hoặc quyền được hoàn sang người khác.

## Mục tiêu học tập

- Phân biệt người đang đăng nhập, chủ thể của giỏ và chủ thể của giao dịch đã chốt.
- Đặc tả cách xử lý giỏ vãng lai và giỏ tài khoản khi trùng dòng, khác biến thể hoặc có thay đổi đồng thời.
- Tính lại giá, ưu đãi và số tiền khách cần xác nhận sau khi thay đổi danh tính mua hàng.
- Viết tiêu chí nghiệm thu cho đăng xuất, chuyển tài khoản, gửi lại yêu cầu và tranh mua sản phẩm cuối.
- Truy ngược quyền trả và tiền hoàn theo dòng đơn đã chốt, không theo giỏ hoặc tài khoản đang hiển thị trên thiết bị.

## 1. Tách danh tính, chủ thể giỏ và chủ thể giao dịch

Cùng một điện thoại có thể được dùng bởi người mua An, rồi Bình. Cùng một người mua cũng có thể mở hai thiết bị và nhiều tab. Vì vậy, không được xem “trình duyệt này đang có gì” là bằng chứng đầy đủ rằng mọi giỏ, địa chỉ và đơn trên đó đều thuộc người vừa đăng nhập.

| Khái niệm | Câu hỏi phải trả lời | Giới hạn cần giữ |
|---|---|---|
| Ngữ cảnh vãng lai | Những lựa chọn chưa đăng nhập này được phép tiếp tục trong phạm vi nào? | Không tự chứng minh quan hệ với bất kỳ tài khoản nào từng dùng thiết bị |
| Tài khoản đang xác thực | Người dùng hiện tại được xác nhận là ai và được phép làm gì? | Đăng nhập thành công không tự cấp quyền đối với giỏ hoặc đơn của tài khoản trước |
| Chủ thể của giỏ | Ai được xem, sửa hoặc dùng tập lựa chọn này để chốt mua? | Giỏ của An không trở thành giỏ của Bình chỉ vì Bình đăng nhập sau |
| Chủ thể của giao dịch | Đơn hoặc yêu cầu chốt cụ thể thuộc phạm vi khách nào? | Đơn đã tạo, khoản thu và quyền hậu mãi không được viết lại theo trạng thái đăng nhập hiện tại |

Tên hiển thị giống nhau, email được gõ vào biểu mẫu hay cùng địa chỉ nhận hàng không thay thế cho việc xác minh quyền. Ngược lại, một đơn mua vãng lai có thể vẫn có cơ chế truy cập hợp lệ riêng; không được bắt buộc sửa chủ thể đơn sang tài khoản mới chỉ để khách tiếp tục theo dõi.

Trong phạm vi bài này, **giỏ** là tập lựa chọn có thể sửa. **Phiên chốt** giữ bộ điều kiện đang xác nhận. **Đơn đã chấp nhận** giữ cam kết và các nghĩa vụ phát sinh. Chuyển danh tính phải được xử lý riêng trên từng đối tượng, không dùng một thao tác “chuyển hết dữ liệu khách” cho cả ba.

## 2. Chọn chính sách chuyển giỏ trước khi mô tả màn hình

Không có một công thức hợp nhất phù hợp cho mọi cửa hàng. Cửa hàng cần chọn chính sách, công bố kết quả dễ hiểu và kiểm thử đúng chính sách đó. Bảng sau dùng một **chính sách giả định** xuyên suốt bài:

| Sự kiện | Xử lý giỏ trong chính sách ví dụ | Không được suy ra |
|---|---|---|
| Vãng lai đăng nhập An, không có giỏ vãng lai | Mở giỏ đang hoạt động của An | Mọi giỏ cũ trên thiết bị đều được đưa vào An |
| Vãng lai đăng nhập An, có giỏ chưa được sử dụng | Kiểm tra quyền tiếp tục giỏ nguồn; cho An xác nhận hợp nhất với giỏ tài khoản | Đăng nhập tự động là chấp nhận mọi giá mới |
| An đăng xuất | Lưu giỏ tài khoản chưa chốt cho An; ngừng hiển thị nó trong ngữ cảnh công khai; bắt đầu giỏ vãng lai mới, rỗng | Xóa giỏ đã lưu của An hoặc hủy đơn đang xử lý |
| An chuyển sang Bình | Tách ngữ cảnh An, mở giỏ hợp lệ của Bình; không dùng giỏ An làm nguồn hợp nhất | Bình thừa hưởng thành viên, địa chỉ hoặc quyền hoàn của An |
| Phiên xác thực của An hết hạn | Chặn thao tác cần quyền tài khoản và yêu cầu xác thực lại; không biến âm thầm giỏ An thành giỏ công khai | Người đang cầm thiết bị được quyền sửa dữ liệu An |
| An đăng nhập lại sau khi giỏ đã chốt | Hiển thị đơn đã có hoặc giỏ hoạt động mới theo thiết kế; không nhập lại nguồn đã được tiêu thụ | Một lần đăng nhập nữa là một ý định đặt hàng mới |

Một cửa hàng khác có thể cho phép khách chủ động mang một số sản phẩm sang giỏ vãng lai sau đăng xuất. Nếu chọn như vậy, phải xác định đây là **sao chép lựa chọn được phép**, loại bỏ thông tin riêng và tính lại điều kiện giao dịch. Không gọi đó là “giữ nguyên giỏ tài khoản” rồi mặc nhiên cho mọi người tiếp theo truy cập. Trong bài này, để các ca kiểm thử có kết quả duy nhất, dùng chính sách rỗng sau đăng xuất ở bảng trên.

Ba quyết định cần bàn giao cùng chính sách:

1. Giỏ nào được lưu ở phía dịch vụ để chủ tài khoản có thể trở lại, giỏ nào chỉ là ngữ cảnh vãng lai có thời hạn.
2. Sự kiện nào tạo một ngữ cảnh mới và sự kiện nào chỉ mở lại đúng giỏ cũ.
3. Khi người dùng không đồng ý hợp nhất, họ có thể giữ giỏ tài khoản, quay lại giỏ vãng lai hoặc dừng như thế nào mà không làm mất lựa chọn ngoài ý muốn.

## 3. Hợp nhất theo dòng mua được nhận diện đúng

### 3.1. Hai dòng cùng tên chưa chắc là cùng hàng được bán

Để xét hai dòng có thể hợp nhất, phải dùng thông tin làm nên cùng một chào bán: sản phẩm/biến thể cụ thể, nhà bán, đơn vị bán, lựa chọn cá nhân hóa và điều kiện đáp ứng liên quan. “Áo xanh” cỡ M không được gộp vào cỡ L. Hàng của hai nhà bán không được gộp chỉ vì có cùng mã sản phẩm của nhà sản xuất. Một hộp sáu chiếc cũng không phải một chiếc.

Không nhất thiết mọi thông tin trên dòng đều nằm trong khóa định danh. BA cần chỉ ra **khác biệt nào làm thay đổi thứ khách mua**, rồi yêu cầu bên thiết kế chứng minh không gộp nhầm. Ví dụ, hai dòng cùng mẫu cốc nhưng khắc hai tên khác nhau thường phải giữ riêng; ngược lại, chia một dòng sang hai kho để giao không mặc nhiên tạo thành hai sản phẩm thương mại.

### 3.2. Chọn lượng sau hợp nhất, không để kỹ thuật tự quyết

Các lựa chọn thường phải cân nhắc gồm cộng số lượng, lấy số lớn hơn, ưu tiên giỏ tài khoản hoặc hỏi lại từng dòng. Đây là các **phương án nghiệp vụ**, không phải các kết quả được phép dùng lẫn lộn trong cùng ca kiểm thử.

Bài này chọn:

- Dòng hoàn toàn tương đương có trong cả hai giỏ: **lấy số lượng lớn hơn**, không cộng.
- Dòng chỉ có ở một giỏ: giữ lượng mong muốn của dòng đó.
- Dòng không còn được bán hoặc không đủ điều kiện: giữ thông tin để khách biết cần sửa hoặc loại, nhưng không đưa vào phần được chốt khi chưa hợp lệ.
- Lượng mong muốn vượt khả năng cung ứng: thông báo thiếu và yêu cầu quyết định; không âm thầm giảm số lượng rồi báo khách đã chấp nhận.
- Địa chỉ, dữ liệu thanh toán, trạng thái thành viên và lịch sử đơn không được hợp nhất theo quy tắc cộng/lấy lớn hơn của dòng hàng.

Quy tắc lấy số lớn hơn giảm khả năng cùng một lựa chọn bị cộng hai lần khi khách đã bỏ hàng trên hai thiết bị, nhưng có thể không thể hiện ý định mua thêm thật sự. Vì vậy, màn hình kết quả phải cho phép khách thấy lượng và sửa trước khi xác nhận. Không suy từ việc dùng quy tắc này rằng khách không bao giờ muốn mua tổng của cả hai giỏ.

### 3.3. Hợp nhất phải có kết quả ổn định khi gửi lại

Một lần hợp nhất cần nối được với đúng giỏ nguồn, phiên bản nguồn, giỏ đích và tài khoản đích. Khi kết quả trả về bị mất, gửi lại **cùng lần hợp nhất với cùng dữ kiện** phải tra được kết quả đã có, không lấy giỏ nguồn làm một đợt hàng mới.

Sau khi một phiên bản nguồn đã được tiếp nhận vào An, không được tiếp tục dùng chính nó làm nguồn chưa xử lý để hợp nhất sang Bình. Không nên chỉ dựa vào việc trình duyệt đã xóa dòng hay chưa: phản hồi xóa có thể về chậm, còn tab cũ vẫn giữ bản hiển thị.

Nếu giỏ An thay đổi ở thiết bị khác trong lúc đang xem đề xuất hợp nhất, đề xuất cũ không được ghi đè thay đổi mới. Kết quả đúng là đối chiếu lại phiên bản và đưa ra đề xuất còn hiệu lực để khách xác nhận, hoặc áp dụng cơ chế xử lý xung đột đã thống nhất. Không có quyền tự chọn “thiết bị nào gửi sau thắng” nếu điều đó chưa phải chính sách được chấp nhận.

## 4. Thay đổi tài khoản làm thay đổi điều kiện tính tiền thế nào?

Một giỏ hợp nhất giữ các lựa chọn mong muốn; nó chưa phải bản cam kết giá cuối cùng. Trước khi khách chốt, phải tính lại đúng những điều kiện có thể phụ thuộc danh tính hoặc nội dung giỏ.

| Thành phần | Cần kiểm tra sau đăng nhập/hợp nhất | Cách thể hiện kết quả |
|---|---|---|
| Giá theo tài khoản | Giá thành viên, hợp đồng hoặc nhóm khách có thực sự áp dụng cho chủ thể đích không | So sánh giá cũ/mới khi thay đổi có ý nghĩa, không chỉ thay số tổng |
| Quyền dùng ưu đãi | Điều kiện khách mới, hạng thành viên, lượt còn lại, phạm vi nhà bán/sản phẩm | Nêu ưu đãi giữ được, mất đi hoặc cần chọn lại và lý do |
| Nền tính ưu đãi | Lượng hợp nhất, dòng đủ điều kiện, ngưỡng và thứ tự tính | Phân bổ được khoản giảm vào từng dòng để giải thích tổng và hậu mãi |
| Phí và khả năng giao | Địa chỉ đã được chủ thể hiện tại xác nhận, khu vực, kiện và hình thức giao | Không lấy địa chỉ riêng của tài khoản trước làm mặc định cho người sau |
| Tồn kho | Đúng chào bán, biến thể, lượng và nguồn cung theo cơ chế giữ đã chọn | Phân biệt thông tin khả dụng với lượng thực sự đang được giữ |
| Điểm, số dư hoặc phương tiện trả | Quyền sử dụng riêng của chủ thể và điều kiện áp dụng | Không chuyển số dư hoặc phương tiện của An vào lựa chọn thanh toán của Bình |

Có ba thời điểm phải phân biệt:

1. **Dự kiến:** khách vừa đăng nhập và đang xem giỏ; điều kiện có thể còn thay đổi.
2. **Được bảo đảm trong phạm vi xác định:** chẳng hạn một phiên chốt bảo đảm giá hoặc giữ hàng đến một hạn cụ thể theo chính sách cửa hàng.
3. **Đã chấp nhận giao dịch:** các dòng đơn giữ căn cứ giá, phân bổ và chính sách đã chốt; một lần đăng xuất sau đó không tính lại giao dịch theo giá khách vãng lai.

Không mặc định việc đăng nhập tạo giữ tồn hoặc giữ lượt ưu đãi. Nếu hệ thống có giữ trước chốt, phải chỉ rõ tài nguyên đang giữ, chủ thể giữ, hạn giữ và cách tiếp tục/giải phóng. Khi cùng ý định chuyển từ vãng lai sang tài khoản, không được nhân đôi lượng giữ chỉ vì có thêm một chủ thể kỹ thuật.

## 5. Đăng xuất và chuyển tài khoản là ranh giới quyền, không phải hủy giao dịch

### 5.1. Kết thúc quyền trên thiết bị đang dùng

Với chính sách của bài, sau khi An đăng xuất, giao diện công khai không còn hiển thị dòng giỏ riêng, địa chỉ, mã ưu đãi cá nhân, đơn hoặc trạng thái hoàn của An. Dùng nút quay lại hay mở tab cũ không được làm An xuất hiện như chủ thể còn quyền thao tác.

Việc che dữ liệu trên màn hình chưa đủ. Mọi lần xem, sửa, hợp nhất và chốt phải được kiểm tra theo quyền của người đang thực hiện và chủ thể của đối tượng. Một yêu cầu cũ của An đến sau khi phiên đã không còn quyền không được tự chuyển thành yêu cầu của Bình. Hệ thống có thể yêu cầu xác thực lại An hoặc trả kết quả từ chối phù hợp; không sửa giỏ Bình để “giúp thao tác tiếp tục”.

Nếu có thao tác sửa đang chờ lúc đăng xuất, cần phân biệt:

- Đã được dịch vụ tiếp nhận hợp lệ trước ranh giới quyền: kết quả vẫn thuộc giỏ An và phải được truy vết khi An trở lại.
- Chưa được tiếp nhận, hoặc đến khi không còn quyền hợp lệ: không được áp dụng vào giỏ An; càng không được đổi đích sang Bình.
- Chưa biết thao tác đã được tiếp nhận chưa: tra cứu theo yêu cầu gốc trong đúng phạm vi quyền khi có thể, không gửi lại như một thao tác mới của người tiếp theo.

### 5.2. Giữ đúng dữ liệu của từng người

Bình có thể đã có giỏ riêng ở một thiết bị khác. Mở giỏ Bình không có nghĩa phải xóa giỏ đó để thay bằng giỏ đang còn trên màn hình An. Nếu không tìm được giỏ Bình hoặc chưa có quyền mở, kết quả là trạng thái phù hợp với Bình, không phải tự dùng giỏ gần nhất của thiết bị.

Muốn mua hộ hoặc sao chép một danh sách sản phẩm sang người khác cần một thao tác nghiệp vụ riêng đã được phép. Kể cả khi cho sao chép, chỉ sao chép lựa chọn sản phẩm được phép; tính lại giá, ưu đãi và tồn cho chủ thể mới. Không sao chép định danh khoản thu, quyền trả của đơn cũ hoặc địa chỉ riêng ngoài phạm vi được cho phép.

## 6. Đơn, tiền và hậu mãi phải tiếp tục theo giao dịch gốc

Một khách có thể đăng xuất trong lúc cổng thanh toán chưa trả kết quả. Sự kiện đó không chứng minh rằng tiền chưa thu. Cũng không chứng minh giữ hàng phải được nhả ngay: phải xét chính sách thời hạn và trạng thái của **giao dịch gốc**.

Khi kết quả thanh toán đến sau lúc Bình đã đăng nhập trên cùng máy:

- Nối kết quả với yêu cầu thu và đơn đã khởi tạo trước đó, không với tài khoản đang mở trên trình duyệt.
- Chỉ cập nhật tiền cho đúng giao dịch và số tiền có bằng chứng; không tạo đơn mới của Bình để chứa khoản tiền đó.
- Không lộ chi tiết đơn An trên màn hình Bình chỉ vì trang thanh toán quay về cùng thiết bị. Muốn xem lại, người dùng phải có quyền phù hợp đối với giao dịch An.
- Nếu An quay lại và gửi lại yêu cầu gốc cùng nội dung, trả kết quả/tiến độ cũ; không tạo giữ hàng hoặc thu lần thứ hai.

Quyền trả và tiền hoàn gắn với dòng đơn đã chốt. Giỏ hiện tại có thể rỗng, đã đổi lượng hoặc thuộc tài khoản khác; các thay đổi ấy không làm mất lượng đã giao hay phân bổ ưu đãi của đơn gốc. Đơn mua vãng lai cũng không mất quyền hậu mãi chỉ vì ngữ cảnh vãng lai của trình duyệt đã kết thúc; cơ chế chứng minh quyền đối với đơn phải được xác định riêng.

Khi xử lý một yêu cầu trả mới, phải xét cả lượng đã trả và lượng đang được dành cho các yêu cầu đang xử lý; khi tính hoàn phải xét các khoản đã hoàn và đang thực hiện cho cùng nghĩa vụ. Chuyển thiết bị hoặc đăng nhập lại không đặt các bộ đếm ấy về không.

## 7. Ví dụ hoàn chỉnh: hợp nhất vào An rồi chuyển sang Bình

### 7.1. Dữ kiện và chính sách giả định

Cửa hàng Mây dùng một loại tiền là đồng Việt Nam trong ca này. Giá dưới đây là giá dùng để tính số tiền người mua phải trả; không có khoản thuế hoặc phí nào khác ngoài phí giao nêu rõ. Tất cả dòng thuộc cùng cửa hàng, không có cá nhân hóa, và cùng mã trong bảng là cùng một chào bán/biến thể.

| Mã dòng hàng | Mặt hàng | Đơn giá | Giỏ vãng lai G-01 | Giỏ tài khoản An A-01 |
|---|---|---:|---:|---:|
| AO-X-M | Áo xanh cỡ M | 300.000 | 2 chiếc | 1 chiếc |
| TUI-D | Túi đen | 400.000 | 0 | 1 chiếc |
| BINH-T | Bình trắng | 200.000 | 1 chiếc | 0 |

Các điều kiện bổ sung:

- An là thành viên đủ điều kiện; Bình không có quyền thành viên này.
- Ưu đãi TV10 giảm 10% tiền áo và túi, không giảm bình. Mã DON50 giảm 50.000 đồng cho giỏ có tiền hàng trước giảm từ 500.000 đồng. Hai ưu đãi không cộng dồn; trong ca này khách chọn phương án hợp lệ có số tiền giảm lớn hơn.
- Phí giao toàn giỏ là 30.000 đồng, không nằm trong nền tính ưu đãi.
- Hợp nhất dùng lượng lớn hơn cho dòng tương đương, không cộng; An được xem và xác nhận kết quả.
- Giỏ chỉ lưu lựa chọn, chưa giữ hàng. Khi chấp nhận yêu cầu đặt, hệ thống phải giữ đủ toàn giỏ trước khi khởi tạo thu. Kho có đủ áo, túi và còn đúng một bình khả dụng.
- Khoảng giữ của yêu cầu An vẫn có hiệu lực trong mọi mốc của luồng dưới đây; ca này không có nhánh hết hạn giữ.
- Bình đã có giỏ riêng B-01 chứa một BINH-T, chưa chốt, không được nhập giỏ của An vào đó.
- Sau bán, nếu An trả một áo và yêu cầu được duyệt, không tính lại ưu đãi của hàng giữ lại; phí giao không hoàn. Mọi điều kiện nhận trả của nhánh này được coi đã thỏa mãn.

### 7.2. Kết quả hợp nhất và bản tính An phải xác nhận

Hợp nhất G-01 vào A-01 theo lần chuyển M-01:

| Dòng | Quy tắc lượng | Lượng sau hợp nhất | Tiền trước giảm | Giảm TV10 phân bổ | Tiền hàng thực trả |
|---|---|---:|---:|---:|---:|
| AO-X-M | Lớn hơn giữa 2 và 1 | 2 | 600.000 | 60.000 | 540.000 |
| TUI-D | Chỉ có trong A-01 | 1 | 400.000 | 40.000 | 360.000 |
| BINH-T | Chỉ có trong G-01 | 1 | 200.000 | 0 | 200.000 |
| **Tổng** | | **4 đơn vị** | **1.200.000** | **100.000** | **1.100.000** |

TV10 giảm 100.000, nhiều hơn DON50 giảm 50.000; không áp cả hai. Tổng An cần xác nhận là **1.130.000 đồng**, gồm 1.100.000 tiền hàng và 30.000 phí giao. Mỗi áo có 30.000 giảm phân bổ và **270.000 đồng thực trả**.

Nếu dùng nhầm phép cộng cho áo, lượng áo thành 3, tiền hàng trước giảm thành 1.500.000 đồng. Đây không phải một cách tính khác cũng đúng: nó sai với chính sách ca này và có thể làm khách mua thừa, giữ thừa hoặc trả nhiều hơn số họ định xác nhận.

### 7.3. Nhật ký giỏ, quyền và tiền

| Mốc | Sự kiện | Kết quả cần có |
|---|---|---|
| E1 | An đăng nhập từ G-01 | Xác định nguồn G-01 hợp lệ và đích An; tạo đề xuất M-01, chưa giữ hàng hoặc thu tiền |
| E2 | An chấp nhận hợp nhất | A-01 có 2 áo, 1 túi, 1 bình; phiên bản nguồn G-01 đã được tiếp nhận, không còn là nguồn tự do cho Bình |
| E3 | Phản hồi M-01 bị mất, trình duyệt gửi lại cùng lần chuyển | Trả lại kết quả M-01 hoặc phiên bản hiện tại được nối đúng với nó; không cộng thêm hàng hoặc lấy nguồn đã xử lý làm mới |
| E4 | An xác nhận bản tính 1.130.000 và gửi R-A | Kiểm tra điều kiện, giữ đúng 2 áo, 1 túi, 1 bình; tạo đơn O-A cho An theo chính sách; khởi tạo thu P-A một lần |
| E5 | Kết quả P-A chưa rõ, An đăng xuất | Ngừng quyền hiển thị riêng trên trình duyệt; O-A/P-A và giữ hiệu lực vẫn thuộc An, không tự thất bại hoặc biến thành giỏ vãng lai |
| E6 | Bình đăng nhập, mở B-01 | Chỉ thấy giỏ và điều kiện của Bình, không thấy A-01/O-A, không có TV10 của An |
| E7 | Bình yêu cầu mua bình trong B-01 | Không giữ được bình đang dành cho O-A; báo không thể đáp ứng theo ca này; không khởi tạo thu của Bình |
| E8 | Kết quả P-A xác nhận thu đủ đến muộn | O-A ghi đã thu 1.130.000 đồng đúng một lần; không nhập vào Bình, không hiện dữ liệu An trong B-01 |
| E9 | An đăng nhập lại và gửi lại R-A cùng nội dung | Sau khi có quyền, nhận lại O-A đã có, không tạo đơn hoặc giữ/thu thêm; nguồn G-01 không được nhập lại như giỏ mới |
| E10 | Cửa hàng giao đủ và An trả một áo được duyệt | Yêu cầu trả nối O-A/AO-X-M, lượng 1; tạo nghĩa vụ hoàn đúng 270.000 đồng theo bản chốt |
| E11 | Có kết quả hoàn thành, rồi yêu cầu hoàn được gửi lại | Đã hoàn 270.000 một lần; lần gửi lại trả kết quả cũ, không hoàn thêm |

Sau hoàn, khách thực chi **860.000 đồng**. Kiểm tra độc lập: áo còn giữ 270.000 + túi 360.000 + bình 200.000 + phí giao 30.000 = 860.000. Giỏ Bình không tham gia công thức này.

### 7.4. Sản phẩm BA bàn giao và lý do thiết kế

Bộ bàn giao cho ca này không chỉ có sơ đồ đăng nhập. Nó gồm:

1. **Bảng quyết định chuyển giỏ:** loại nguồn/đích hợp lệ, lượng lấy lớn hơn, trường nào không chuyển và cách biết nguồn đã tiếp nhận. Giúp không nhân hàng khi gửi lại hoặc lộ giỏ An sang Bình.
2. **Bản chốt tiền theo dòng:** phân bổ TV10 60.000/40.000/0, tổng 1.130.000 và chính sách hoàn 270.000 mỗi áo. Giúp việc hậu mãi không phụ thuộc giỏ đang hiển thị.
3. **Quy tắc quyền theo đối tượng:** Bình chỉ mở/sửa B-01; An mở lại O-A sau khi được kiểm tra quyền. Giúp kết quả thanh toán về muộn không đổi chủ theo trình duyệt.
4. **Bất biến tài nguyên:** chiếc bình chỉ có một phân bổ giữ hiệu lực; yêu cầu R-A lặp không giữ hoặc thu thêm; chốt giỏ không thành công của Bình không làm giảm giữ của An.
5. **Các kết quả chưa rõ có chủ sở hữu:** P-A chưa rõ vẫn phải được đối soát với O-A, không bị bỏ quên do người mua đã đăng xuất.

### 7.5. Các nhánh ngoại lệ độc lập

- **Giỏ An bị sửa trước khi M-01 được xác nhận:** phải làm lại đối chiếu phiên bản. Không lấy bảng 7.2 để ghi đè một lượng áo mới mà An đã sửa ở thiết bị khác.
- **M-01 cùng mã nhưng đổi đích sang Bình:** đây không phải gửi lại hợp lệ. Không chuyển nội dung An sang Bình và không trả kết quả có dữ liệu An cho người không có quyền.
- **Bình chủ động tạo một giỏ có cùng bốn đơn vị ở một lần mua khác:** đó là lựa chọn mới của Bình, không phải giỏ An được chuyển chủ. Theo dữ kiện ưu đãi, Bình không dùng TV10; nếu đủ mọi điều kiện DON50 thì bản tính là 1.200.000 − 50.000 + 30.000 = 1.180.000 đồng. Bản tính đó chưa chứng minh có thể giữ được bình trong lúc O-A đang giữ chiếc cuối.
- **An yêu cầu trả thêm áo còn lại:** không chặn chỉ vì dòng đã từng hoàn. Kiểm tra lượng còn được trả và tiền còn được hoàn, tính cả phần đang xử lý. Lần gửi lại của yêu cầu đầu và yêu cầu mới cho đơn vị thứ hai phải được nhận diện khác nhau.

## 8. Sơ đồ ra quyết định khi thay đổi danh tính

```mermaid
flowchart TD
    A["Có yêu cầu đăng nhập hoặc chuyển tài khoản"] --> B["Kết thúc ngữ cảnh quyền cũ theo kết quả xác thực"]
    B --> C["Xác định tài khoản đích và giỏ thuộc quyền của tài khoản đó"]
    C --> D{"Có yêu cầu tiếp tục giỏ vãng lai?"}
    D -->|Không| E["Mở giỏ của tài khoản đích hoặc tạo giỏ rỗng phù hợp"]
    D -->|Có| F["Đối chiếu quyền nguồn đích và dữ kiện lần chuyển"]
    F --> G{"Đã xử lý cùng lần hợp nhất?"}
    G -->|Có| H["Trả kết quả cũ trong đúng phạm vi quyền"]
    G -->|Chưa| I["Đề xuất hợp nhất dòng theo chính sách"]
    I --> J["Khách xác nhận lượng và điều kiện cần thay đổi"]
    J --> K["Ghi kết quả và đánh dấu nguồn đã tiếp nhận"]
    E --> L["Tính lại giá ưu đãi và khả năng giao trước chốt"]
    H --> L
    K --> L
    L --> M["Chốt bằng yêu cầu nghiệp vụ được nhận diện riêng"]
    M --> N["Đơn hàng tiền và hậu mãi theo giao dịch gốc"]
```

Sơ đồ chỉ cho phép hợp nhất nguồn vãng lai hợp lệ. Nó không có nhánh “đổi tài khoản rồi hợp nhất giỏ tài khoản cũ”, vì đó là hành vi bị cấm trong chính sách này. Kiểm tra quyền vẫn cần ở mỗi thao tác, không chỉ tại nút xác thực đầu luồng.

## 9. Tiêu chí nghiệm thu trọng yếu

### AC1 — Hợp nhất không cộng nhầm lượng

**Given** G-01 có 2 AO-X-M và A-01 có 1 AO-X-M, cả hai dòng tương đương, **When** An xác nhận M-01 theo chính sách lấy lượng lớn hơn, **Then** giỏ kết quả có 2 AO-X-M, không phải 3; khách thấy lượng kết quả và được sửa trước chốt.

### AC2 — Gửi lại hợp nhất không dùng nguồn hai lần

**Given** M-01 đã được tiếp nhận cho đúng nguồn, phiên bản và tài khoản An, **When** gửi lại M-01 cùng dữ kiện do mất phản hồi, **Then** không phát sinh lần nhập nguồn mới; cùng nguồn đã tiếp nhận không được tự dùng để nhập vào Bình sau đó.

### AC3 — Giỏ đổi đồng thời không bị ghi đè âm thầm

**Given** đề xuất hợp nhất dựa trên phiên bản A-01 cũ và An vừa sửa lượng ở một thiết bị khác, **When** xác nhận đề xuất cũ, **Then** không ghi đè lựa chọn mới mà không đối chiếu; hệ thống trả kết quả xung đột hoặc đề xuất mới theo chính sách và nêu phần cần khách xác nhận.

### AC4 — Đăng xuất không lộ giỏ cũ

**Given** An đang mở giỏ riêng, **When** đăng xuất thành công rồi dùng nút quay lại hoặc tab cũ, **Then** không hiển thị lại dữ liệu riêng như thể An còn đăng nhập; yêu cầu xem/sửa trái quyền không được thực hiện. Giỏ đã lưu của An không bị xóa chỉ để làm trống màn hình công khai.

### AC5 — Chuyển tài khoản không chuyển ưu đãi

**Given** An dùng TV10 và Bình không đủ điều kiện, **When** Bình đăng nhập sau An trên cùng thiết bị, **Then** Bình chỉ nhận giỏ thuộc quyền mình; không nhận TV10, địa chỉ hoặc lựa chọn thanh toán riêng của An. Nếu Bình chủ động tạo lựa chọn mới, giá được tính theo điều kiện Bình.

### AC6 — Chiếc cuối vẫn chỉ được giữ một lần

**Given** O-A giữ hiệu lực chiếc BINH-T cuối và Bình có BINH-T trong giỏ chưa chốt, **When** Bình chốt mua, **Then** không có hai phân bổ giữ hiệu lực cho chiếc đó; theo chính sách ví dụ, yêu cầu Bình không được đáp ứng và không khởi tạo thu. Việc Bình nhìn thấy dòng trong giỏ không chứng minh hàng thuộc quyền giữ của Bình.

### AC7 — Tiền về sau chuyển tài khoản vẫn thuộc đơn gốc

**Given** P-A đã khởi tạo cho O-A của An và trình duyệt hiện đang là Bình, **When** nhận xác nhận thu đủ hợp lệ của P-A, **Then** chỉ O-A ghi nhận tiền; Bình không có đơn hoặc khoản thu mới từ kết quả này, và không được xem chi tiết O-A nếu không có quyền.

### AC8 — Yêu cầu của tab cũ không đổi đích

**Given** tab cũ chuẩn bị sửa giỏ An nhưng phiên không còn quyền sau chuyển tài khoản, **When** yêu cầu được gửi đến, **Then** không áp vào giỏ Bình để thao tác “tiếp tục chạy”; chỉ được xử lý theo trạng thái tiếp nhận và quyền hợp lệ của yêu cầu gốc, hoặc yêu cầu xác thực lại/từ chối.

### AC9 — Hoàn tiền không dựa trên giỏ hiện tại

**Given** O-A có hai áo với giá thực trả mỗi áo 270.000 và một áo được duyệt trả, **When** tạo rồi hoàn tất khoản hoàn, **Then** hoàn 270.000 theo dòng đơn gốc đúng một lần. Giỏ hiện tại rỗng, đã đổi lượng hoặc thuộc tài khoản khác không sửa số tiền này; lần gửi lại không hoàn thêm.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nghiệp vụ | Cách sửa trong bản yêu cầu |
|---|---|---|
| “Đăng nhập thì lấy tất cả hàng trên máy cộng vào tài khoản” | Cộng nhầm lựa chọn lặp hoặc nhập hàng của người trước | Xác định nguồn hợp lệ, đích có quyền, phiên bản và quy tắc lượng riêng |
| Chỉ so tên sản phẩm khi hợp nhất | Gộp khác cỡ, đơn vị hoặc nhà bán; khó giữ đúng hàng | Dùng nhận diện chào bán/biến thể và các khác biệt làm thay đổi thứ khách mua |
| Đăng xuất chỉ ẩn nút, tab cũ vẫn sửa bình thường | Thao tác của người không còn quyền làm đổi giỏ riêng | Kiểm tra quyền của từng thao tác và xử lý yêu cầu đang bay theo ranh giới tiếp nhận |
| Giữ nguyên TV10 của An cho người đăng nhập sau | Khách không đủ quyền vẫn dùng ưu đãi, sai số tiền phải trả | Tách quyền tài khoản khỏi dòng hàng và tính lại trước giao dịch mới |
| Đăng xuất là hủy đơn hoặc coi thanh toán thất bại | Nhả hàng đã cam kết, bỏ quên khoản thu về muộn | Đơn, giữ và tiền tiếp tục theo trạng thái giao dịch gốc, có luồng đối soát |
| Cổng trả về thì gán đơn cho tài khoản đang mở | Lộ thông tin và chuyển nghĩa vụ tiền/hàng sang người khác | Nối theo yêu cầu thu, đơn gốc và kiểm tra quyền xem kết quả |
| Trả một áo thì nhìn giá trong giỏ hiện tại để hoàn | Hoàn theo giá mới, mất ưu đãi đã phân bổ hoặc hoàn vượt | Dùng bản chốt và lịch sử lượng/tiền của đúng dòng đơn, kể cả phần đang xử lý |

## Bài thực hành

### Bài 1 — Hợp nhất và ranh giới sau đăng xuất

Giỏ vãng lai G-8 có 2 cốc C và 1 bút P. Giỏ tài khoản Lan có 1 cốc C và 2 sổ S. Các dòng C là cùng chào bán, biến thể và đơn vị, mọi hàng còn được bán. Chính sách là lấy lượng lớn hơn cho dòng trùng, giữ dòng riêng; Lan chấp nhận lần hợp nhất M-8. Ngay sau đó phản hồi bị mất và M-8 được gửi lại cùng dữ kiện. Sau cùng Lan đăng xuất, tài khoản Minh đăng nhập; Minh đã có giỏ riêng chứa 1 sổ S.

Hãy lập lượng sau M-8, kết quả của lần gửi lại và lượng Minh được thấy theo chính sách rỗng công khai sau đăng xuất của bài. Nêu điều kiện nào ngăn giỏ Lan trở thành nguồn của Minh.

### Bài 2 — Tính lại ưu đãi rồi hoàn một phần

Sau hợp nhất, Hạnh có 2 áo giá 250.000 đồng/chiếc và 1 túi giá 300.000 đồng. Hạnh là thành viên được giảm 10% cả hai loại hàng. Mã thường giảm 30.000 đồng cho tiền hàng trước giảm từ 600.000 đồng; không cộng hai ưu đãi, khách chọn mức giảm hợp lệ lớn hơn. Phí giao là 20.000 đồng, không giảm; không có khoản khác. Sau khi Hạnh chấp nhận và thanh toán đủ, hai áo cùng điều kiện giá nên giảm được chia đều cho mỗi áo. Hạnh trả một áo được duyệt; không thu hồi ưu đãi của hàng còn lại, không hoàn phí giao.

Tính tổng phải trả, phân bổ giảm cho hai dòng, số hoàn và thực chi sau hoàn. Nếu người khác không có hạng thành viên đăng nhập trên cùng thiết bị, có được dùng bản chốt của Hạnh làm bản chốt giỏ mới của họ không? Giả sử người đó chủ động tạo một giỏ mới có cùng hàng và đủ điều kiện mã thường, tính tổng dự kiến riêng của giỏ mới; không xét ràng buộc tồn trong câu này.

### Bài 3 — Chuyển tài khoản khi tiền chưa rõ

Cửa hàng còn một máy xay X giá 500.000 đồng, miễn phí giao, không ưu đãi. Khách Tâm chốt R-T, hệ thống đã chấp nhận đơn O-T cho Tâm, giữ một X có hiệu lực và khởi tạo P-T 500.000 đồng, nhưng chưa nhận kết quả. Tâm đăng xuất; Nam đăng nhập và dùng giỏ riêng để yêu cầu mua một X. Không bán vượt tồn; chỉ khởi tạo thu sau khi giữ được hàng. Trong ca này giữ của Tâm chưa hết hạn ở mọi mốc. Sau đó P-T được xác nhận thu đủ và thông báo xác nhận ấy được gửi lặp.

Lập kết quả cho Tâm và Nam về giỏ/đơn, lượng giữ, số tiền và quyền xem. Viết ba tiêu chí nghiệm thu để việc chuyển tài khoản không tạo thu trùng hoặc đổi chủ giao dịch. Không giả định Nam có quyền xem O-T vì đang cầm cùng thiết bị.

### Bài 4 — Đặc tả chuyển tài khoản khi đã có phần hoàn đang xử lý

Giỏ vãng lai G-D phiên bản 4 có 1 cốc C giá 200.000 đồng; giỏ của Dung có 2 cốc C cùng chào bán và biến thể. Chính sách lấy lượng lớn hơn, không cộng. Dung có ưu đãi thành viên giảm 10% tiền cốc; phí giao 20.000 đồng, không giảm, không có khoản khác. Dung xác nhận hợp nhất M-D, chốt đơn O-D, được thu đủ và nhận đủ hai cốc. Khi chấp nhận trả hàng, giữ nguyên ưu đãi của hàng còn lại và không hoàn phí giao.

Yêu cầu R1 của Dung trả 1 cốc đã được duyệt, khoản hoàn đúng tiền hàng của cốc ấy đang thực hiện nhưng chưa có kết quả cuối. Dung đăng xuất; Em đăng nhập trên cùng thiết bị, có giỏ riêng rỗng và không có quyền với O-D. Tab cũ gửi lại M-D nhưng đổi đích thành Em; Em cũng thử xem R1. Sau đó Dung xác thực lại, gửi lại R1 cùng dữ kiện và gửi yêu cầu mới R2 trả 2 cốc. Cửa hàng không tự giảm lượng yêu cầu trả: nếu lượng vượt phần còn đủ điều kiện thì từ chối và thông báo lượng còn có thể yêu cầu.

Hãy lập: (a) lượng và bản tính đã chốt; (b) kết quả của hai thao tác từ ngữ cảnh Em; (c) lượng và tiền còn có thể dành cho một yêu cầu trả mới trong khi R1 đang xử lý, cùng kết quả R1/R2; (d) ba tiêu chí Given–When–Then. Phân biệt số tiền đã hoàn thành với số tiền đang thực hiện, không coi thay tài khoản là đặt lại lịch sử hoàn.

<details>
<summary>Gợi ý đối chiếu các bài thực hành</summary>

**Bài 1:** Giỏ Lan sau xác nhận có **2 C, 1 P, 2 S**. Hai cốc không thành ba vì ca dùng lượng lớn hơn. M-8 gửi lại phải nối về kết quả đã tiếp nhận, không nhập nguồn G-8 thêm lần nữa. Khi Minh đăng nhập, Minh thấy **1 S trong giỏ riêng của Minh**, không thấy các dòng Lan. Phiên bản G-8 đã được tiếp nhận vào Lan không còn là giỏ vãng lai chưa xử lý để nhập vào Minh; kiểm tra quyền với giỏ đích cũng ngăn dùng giỏ tài khoản Lan làm nguồn. Không được xóa sổ của Minh chỉ để thay bằng giỏ gần nhất trên thiết bị.

**Bài 2:** Tiền trước giảm là `2 × 250.000 + 300.000 = 800.000 đồng`. Thành viên giảm **80.000**, lớn hơn 30.000; áo nhận giảm 50.000 cho cả dòng, túi nhận 30.000. Khách trả `450.000 + 270.000 + 20.000 = 740.000 đồng`. Mỗi áo thực trả **225.000**, nên hoàn một áo **225.000**. Thực chi sau hoàn là **515.000** = 225.000 áo còn giữ + 270.000 túi + 20.000 phí giao. Không lấy giá của tài khoản khác hoặc giá đang xem để tính lại đơn Hạnh. Người sau không được nhận bản chốt của Hạnh như giao dịch của mình; nếu họ chủ động tạo giỏ mới theo dữ kiện thì tổng riêng là `800.000 − 30.000 + 20.000 = 790.000 đồng`, còn bản chốt Hạnh vẫn giữ nguyên.

**Bài 3:** O-T và P-T vẫn thuộc Tâm. Giữ của Tâm chiếm một X, khả dụng còn 0; Nam có thể còn dòng X mong muốn trong giỏ nhưng không giữ/chốt được theo ca này và không phát sinh thu của Nam. Khi có xác nhận P-T, O-T ghi đã thu **500.000 đồng một lần**, tiếp tục thực hiện nghĩa vụ của Tâm; tin lặp không tăng tổng thu. Nam không được mở O-T hoặc nhận dữ liệu Tâm qua trang quay lại; Tâm phải có quyền hợp lệ để xem lại. Ba tiêu chí có thể viết:

1. **Given** phiên Tâm kết thúc nhưng O-T và giữ còn hiệu lực, **When** Nam chốt X, **Then** không lấy giữ của Tâm chuyển cho Nam, không tạo phân bổ giữ thứ hai và không khởi tạo thu của Nam.
2. **Given** trình duyệt hiện là Nam, **When** P-T xác nhận thu đủ, **Then** ghi vào O-T của Tâm và không tiết lộ dữ liệu O-T cho Nam; tài khoản hiện trên máy không phải căn cứ đổi chủ.
3. **Given** kết quả P-T đã được tiếp nhận, **When** nhận lại cùng kết quả hoặc Tâm gửi lại R-T cùng nội dung sau khi có quyền, **Then** trả trạng thái giao dịch gốc, không tạo thêm đơn, giữ hoặc khoản thu.

**Bài 4:** Lượng hợp nhất là **2 cốc**, không phải 3. Tiền trước giảm 400.000 đồng; giảm thành viên 40.000, chia đều 20.000 cho mỗi cốc. O-D đã thu **380.000 đồng** = 360.000 tiền hàng + 20.000 phí giao; mỗi cốc thực trả **180.000 đồng**.

| Điểm xử lý | Kết quả đúng và lý do |
|---|---|
| M-D đổi đích thành Em | Không phải lần gửi lại hợp lệ; không nhập nguồn đã tiếp nhận vào Em và không trả nội dung riêng của Dung. Giỏ Em vẫn rỗng theo dữ kiện |
| Em xem R1 | Từ chối hoặc yêu cầu xác thực đúng chủ thể theo thiết kế; cùng thiết bị không cấp quyền xem đơn và hoàn của Dung |
| Dung gửi lại R1 | Trả tiến độ R1 đang có; vẫn một phần lượng 1 cốc và một khoản hoàn 180.000 đang thực hiện, không tạo thêm nghĩa vụ hoặc khoản hoàn |
| Dung gửi R2 trả 2 cốc | Còn 2 đã giao − 1 đang dành cho R1 = **1 cốc** có thể xét cho yêu cầu mới. R2 vượt lượng nên bị từ chối toàn yêu cầu theo chính sách, không tự sửa thành 1 |
| Giới hạn tiền cho yêu cầu mới | Tiền hàng được phép hoàn tối đa 360.000; đã dành 180.000 cho R1, còn **180.000 đồng** gắn với cốc còn lại. Đây là khả năng xem xét, chưa phải một khoản hoàn mới đã được duyệt |

Tại mốc đề bài, **đã hoàn thành 0 đồng**, đang thực hiện 180.000 đồng; không báo khách đã nhận tiền. Khoản thu ròng theo hoàn thành vẫn là 380.000 đồng. Nếu sau đó chỉ R1 hoàn thành, khoản thu ròng còn **200.000 đồng** = 180.000 cho cốc giữ lại + 20.000 phí giao. Yêu cầu mới hợp lệ cho cốc thứ hai vẫn có thể được xem xét; không khóa toàn bộ dòng chỉ vì đã có R1.

Ba tiêu chí có thể bàn giao:

1. **Given** M-D đã nhập G-D phiên bản 4 vào Dung, **When** gửi lại mã M-D với đích Em, **Then** phát hiện khác dữ kiện, không chuyển nguồn lần nữa và không tiết lộ kết quả của Dung cho Em.
2. **Given** R1 đang thực hiện hoàn 180.000 đồng cho 1 cốc, **When** Dung có quyền gửi lại R1 cùng nội dung, **Then** trả tiến độ gốc và giữ tổng lượng/tiền đang xử lý không đổi; chưa có bằng chứng hoàn thành thì không báo đã hoàn.
3. **Given** R1 đã dành 1 trong 2 cốc, **When** R2 xin trả 2 cốc, **Then** từ chối lượng vượt và nêu còn 1 cốc, tối đa 180.000 đồng theo chính sách; không tự giảm R2, không hoàn trùng và không dùng giỏ Em làm căn cứ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cửa hàng phải công bố quy tắc cộng lượng, lấy lượng lớn hơn hoặc hỏi lại, thay vì để hệ thống tự chọn một cách hợp nhất thuận tiện?
2. Vì sao xóa dòng giỏ nguồn trên màn hình chưa đủ để chứng minh phiên bản nguồn đã được tiếp nhận đúng một lần?
3. Một người xác thực thành công có được mặc nhiên xem mọi đơn và giỏ từng xuất hiện trên cùng thiết bị không? Cần phân biệt hai loại kiểm tra nào?
4. Vì sao kết thúc quyền của phiên trình duyệt và kết thúc nghĩa vụ giao dịch phải có hai căn cứ riêng?
5. Khi giỏ được tính lại sau đăng nhập, bản tính mới có được thay thế giá và phân bổ ưu đãi của một đơn đã chấp nhận trước đó không? Vì sao?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Mỗi công thức thể hiện một giả định khác về ý định mua.** Cộng lượng có thể làm mua thừa; lấy lượng lớn hơn có thể bỏ ý định mua thêm. Chính sách rõ, kết quả có thể xem và sửa trước chốt giúp khách xác nhận đúng lượng và tạo tiêu chí kiểm thử có kết quả xác định.
2. **Màn hình chỉ là một bản hiển thị có thể cũ hoặc mất phản hồi.** Phải đối chiếu trạng thái xử lý của đúng nguồn, phiên bản và đích ở phía chịu trách nhiệm giao dịch. Khi ấy tab cũ không thể biến cùng nguồn thành một lần nhập mới chỉ vì nó chưa xóa dòng.
3. **Không.** Xác thực trả lời người đang thao tác là ai; kiểm tra quyền trả lời người ấy có được xem hoặc sửa đối tượng cụ thể không. Cần cả hai để một lần đăng nhập của Bình không mở dữ liệu thuộc An.
4. **Hai sự kiện quản lý hai phạm vi khác nhau.** Đăng xuất kết thúc quyền của ngữ cảnh đang dùng; đơn, phân bổ giữ và khoản thu có thể còn hiệu lực theo chính sách giao dịch. Nhầm chúng với nhau sẽ làm bỏ nghĩa vụ đã nhận hoặc gán kết quả về muộn cho sai người.
5. **Không.** Bản tính mới dùng cho lựa chọn hoặc lần chốt mới theo điều kiện hiện tại. Đơn cũ giữ căn cứ khách đã chấp nhận để xử lý giao và hoàn; một điều chỉnh được phép sau chốt phải có luồng riêng, không được xảy ra ngầm từ việc mở lại giỏ.

</details>

## Checklist nghiệm thu

- [ ] Xác định được chủ thể và quyền xem/sửa riêng của giỏ vãng lai, giỏ tài khoản, phiên chốt và đơn.
- [ ] Mỗi sự kiện đăng nhập, đăng xuất, hết phiên và chuyển tài khoản có kết quả giỏ rõ, không mất giỏ đã lưu của người trước.
- [ ] Khóa tương đương dòng phân biệt đúng biến thể, nhà bán, đơn vị và cá nhân hóa liên quan.
- [ ] Quy tắc lượng sau hợp nhất được chốt thành chính sách, hiển thị cho khách xem và sửa trước khi chấp nhận.
- [ ] Lần hợp nhất nối đúng nguồn, phiên bản và đích; gửi lại không dùng nguồn hai lần, đổi đích không được coi là lần gửi lại cũ.
- [ ] Đề xuất dựa trên giỏ cũ không ghi đè thay đổi mới ở thiết bị khác mà bỏ qua xử lý xung đột.
- [ ] Giá, ưu đãi và điều kiện giao được xét cho chủ thể mới; địa chỉ, số dư và phương tiện riêng không tự chuyển sang tài khoản sau.
- [ ] Tab cũ và thao tác sau đăng xuất không xem/sửa trái quyền hoặc đổi đích yêu cầu sang người đang đăng nhập.
- [ ] Tranh sản phẩm cuối, thanh toán về muộn và tin lặp không nhân giữ, tạo thêm đơn hoặc ghi tiền cho sai chủ thể.
- [ ] Hoàn một phần dựa vào dòng đơn đã chốt, có tính lượng/tiền đang xử lý và phân biệt nghĩa vụ hoàn với kết quả hoàn thành.

## 10. Ghi nhớ khi bàn giao quy tắc giỏ và tài khoản

Hãy kiểm tra kết quả bằng ba câu hỏi: **giỏ này thuộc quyền ai, điều kiện giá nào đang được khách nào xác nhận, và nghĩa vụ nào đã phát sinh từ giao dịch nào?** Nếu không trả lời được cả ba, một luồng đăng nhập trông thuận tiện vẫn có thể cộng sai lượng, chuyển ưu đãi, lộ dữ liệu hoặc hoàn sai tiền.

Đăng nhập là một ranh giới để đối chiếu nguồn/đích và tính lại điều kiện trước mua. Đăng xuất và chuyển tài khoản là ranh giới kết thúc quyền trên ngữ cảnh đang dùng, không phải công cụ sửa chủ thể của đơn cũ. Giữ đúng liên kết từ lựa chọn tới dòng đơn, khoản thu và phần được hoàn mới bảo vệ được cả trải nghiệm mua lẫn quyền lợi sau bán.

## Tài liệu tham khảo

1. [commercetools — Manage Cart sessions and merges](https://docs.commercetools.com/learning-implement-carts-and-shopping-lists/implement-carts/manage-cart-sessions-and-merges). Tra cứu các phương án nối giỏ vãng lai với giỏ tài khoản khi đăng nhập và lựa chọn quy tắc hợp nhất riêng. Hành vi nền tảng là ví dụ tham khảo, không thay thế chính sách lấy lượng lớn hơn của bài.
2. [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html). Tra cứu kết thúc phiên và dữ liệu còn lưu phía trình duyệt; đối chiếu yêu cầu chặn quyền sau đăng xuất, không chỉ làm trống màn hình.
3. [Stripe — Fulfill orders](https://docs.stripe.com/checkout/fulfillment). Tra cứu xử lý kết quả thanh toán và thực hiện đơn khi khách không quay về trang kết quả. Dùng để rà ranh giới giữa phiên trình duyệt với giao dịch tiền; không suy chủ thể đơn từ tài khoản đang mở trên thiết bị.
