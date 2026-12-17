# Lưu ảnh chụp tên hàng, biến thể, đơn vị tính và nhà bán lúc mua

> **Trọng tâm bài học:** Lưu bản tên hàng, biến thể, đơn vị và nhà bán của từng dòng đúng lúc giao dịch được chấp nhận, để đơn vẫn kể lại được món khách đã mua khi danh mục thay đổi. **Nguyên tắc cốt lõi:** Giữ tham chiếu để truy nguồn nhưng không dùng dữ liệu hiện tại viết lại lịch sử; nối bản lịch sử với đúng lượng và phân bổ tiền để giao, nhận trả và hoàn mà không nhân cam kết.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- **Phân biệt** ba lớp tham chiếu nguồn, bản dữ liệu đã chấp nhận và thông tin hiện tại bằng một dòng đơn có danh mục đã đổi.
- **Thiết kế** bộ dữ kiện tên, biến thể, cấu hình, đơn vị và nhà bán đủ đọc lại độc lập với trang sản phẩm.
- **Kiểm chứng** mốc chụp, tính nhất quán phiên bản và kết quả gửi lại cùng ý định đặt hàng, kể cả lúc đổi quy cách hoặc tranh hàng cuối.
- **Tính toán** lượng bán, lượng thực hiện và tiền hoàn cho đúng đơn vị được phép trả, không lấy hệ số hoặc giá danh mục mới.
- **Viết và rà soát** tiêu chí nghiệm thu cho đổi tên nhà bán, thay hàng có chấp thuận, yêu cầu hoàn trùng và quyền hoàn đang chờ.

## 1. Dòng đơn cần kể lại giao dịch đã mua, không chỉ dẫn đến danh mục hiện tại

Khách đặt hai hộp bình giữ nhiệt loại 500 ml, mỗi hộp sáu chiếc, từ nhà bán An. Một tháng sau, người bán đổi tên sản phẩm, sửa quy cách bán thành hộp bốn chiếc và chuyển trang giới thiệu sang tên thương hiệu mới. Nếu màn hình đơn cũ lấy toàn bộ thông tin từ danh mục hiện tại, khách có thể thấy mình đã mua hai hộp bốn chiếc. Kho lại đang giữ chứng từ giao mười hai chiếc. Bộ phận hỗ trợ không biết “một hộp” trong yêu cầu trả hàng là bốn hay sáu chiếc.

Sai lệch này không thể giải quyết chỉ bằng việc lưu một `product_id`. Mã tham chiếu cho biết giao dịch liên quan đến đối tượng nào; nó không tự chứng minh đối tượng ấy có tên, cấu hình, quy cách và bên bán nào khi cửa hàng chấp nhận giao dịch.

**Ảnh chụp trong bài là bản dữ liệu lịch sử**, không phải ảnh chụp màn hình hoặc ảnh sản phẩm. Đó là tập dữ kiện mô tả đúng hàng và chủ thể đã được chấp nhận cho một dòng đơn, được lưu đủ để giải thích, giao hàng, nhận trả và đối chiếu ngay cả khi danh mục không còn hiển thị như trước. Ảnh sản phẩm có thể là thông tin hỗ trợ, nhưng không thay thế bản mô tả có cấu trúc.

Bài học tập trung vào bốn câu hỏi:

- Khi mua, khách hiểu tên hàng và các lựa chọn biến thể là gì?
- Một đơn vị mua bao gồm chính xác bao nhiêu hàng, theo quy cách nào?
- Ai là bên bán của dòng này, khác với bên giao hoặc đơn vị vận hành sàn ra sao?
- Những dữ kiện ấy gắn với bản giá và phần lượng nào, để về sau giải thích đúng tiền hoàn?

Các ví dụ đều là chính sách giả định của một cửa hàng để người học kiểm chứng kết quả, không phải quy tắc mặc định của mọi nền tảng. Phân tích dữ liệu lịch sử không có nghĩa tự chọn chính sách trả hàng hoặc suy ra nghĩa vụ chứng từ của một thị trường cụ thể.

## 2. Tách ba lớp: tham chiếu, nội dung đã chấp nhận và thông tin đang sống

### 2.1. Ba lớp cùng tồn tại nhưng không thay thế nhau

| Lớp dữ liệu | Mục đích | Ví dụ | Không được suy diễn |
|---|---|---|---|
| Tham chiếu nguồn | Nối về đối tượng và phiên bản đã dùng | Sản phẩm P100, biến thể V500-X, chào bán AN-07, bản cấu hình R12 | Mã này luôn trả về đúng nội dung lịch sử |
| Bản dữ liệu đã chấp nhận | Diễn giải cam kết của dòng đơn | Bình 500 ml xanh, hộp 6 chiếc, bên bán An theo hồ sơ tại mốc nhận đơn | Mọi trường trong danh mục đều phải được sao chép |
| Thông tin hiện tại | Hỗ trợ tác vụ đang diễn ra | Trang hàng mới, tên cửa hàng hiện nay, nơi còn hàng, điểm liên hệ đang hoạt động | Nội dung mới được phép viết lại giao dịch cũ |

Một giao diện có thể hiển thị cả tên lịch sử và nhãn “cửa hàng hiện dùng tên An Plus”. Điều kiện là khách và nhân viên nhìn rõ đâu là thông tin của đơn, đâu là chú thích hiện tại. Không thay tên lịch sử bằng tên hiện tại rồi coi hai bên là cùng một bằng chứng.

Khi liên kết sản phẩm không mở được, dòng đơn vẫn phải đọc được tên, biến thể, quy cách, lượng và bên bán của chính nó. Khi liên kết vẫn mở được, trang hiện tại chỉ là điểm tham khảo. Khách không được bị dẫn sang một biến thể khác và tưởng đó chính là món mình đã mua.

### 2.2. Tên giống nhau không chứng minh cùng hàng

Hai biến thể có thể cùng tên hiển thị “Xanh” nhưng khác mã màu hoặc dung tích. Hai nhà bán có thể đăng cùng mã SKU nội bộ `B500`. Một chào bán của An có thể cho chọn khắc tên, trong khi chào bán của Bình không có dịch vụ ấy. Ảnh chụp phải giữ những khác biệt làm thay đổi thứ phải giao hoặc quyền lợi của khách.

Ngược lại, thay đổi chính tả của tiêu đề hoặc sắp xếp lại các nhãn thuộc tính không nhất thiết tạo một hàng khác. Muốn đối chiếu được, cần lưu cả **định danh ổn định trong phạm vi của nó** và **giá trị khách đã nhìn thấy, đã chọn**. Chỉ giữ chuỗi mô tả tự do khiến khó tách đúng thuộc tính; chỉ giữ mã khiến đơn khó hiểu khi bảng mã đổi.

### 2.3. Không biến ảnh chụp thành bản sao toàn bộ danh mục

Giữ toàn bộ nội dung quảng bá, mọi ảnh và mọi trường quản trị làm bản lịch sử phình to nhưng chưa chắc giải thích được giao dịch. Chọn theo hệ quả nghiệp vụ: trường này có quyết định hàng phải giao, đơn vị, bên bán, giá áp dụng hoặc quyền nhận/trả hay không?

Ví dụ, một mô tả “sản phẩm bán chạy” không xác định thêm nghĩa vụ hàng. Trong khi dòng chữ “không bao gồm nắp thay thế” có thể giải thích chính xác tập hàng đã bán. Nếu thông tin quan trọng nằm trong nội dung dài, cần xác định đoạn hoặc điều kiện có hiệu lực thay vì chỉ lưu liên kết trang có thể thay đổi.

## 3. Xác định thời điểm chụp và phạm vi của một bản nhất quán

### 3.1. Có bản dự kiến trên giỏ chưa phải có bản cam kết của đơn

Khách có thể xem tên và cấu hình ở nhiều mốc: thêm giỏ, chọn phương án giao, nhận báo giá, bấm xác nhận, cửa hàng chấp nhận, xuất hàng. Không dùng tên màn hình làm căn cứ duy nhất. Cần chỉ rõ sự kiện nào biến một tập hàng dự kiến thành cam kết nhận đơn theo chính sách của cửa hàng.

Trong bài này, giả định:

1. Giỏ giữ ý định; chưa giữ hàng chỉ vì được hiển thị.
2. Báo giá có phiên bản, ghi rõ tập hàng và quy cách; còn hạn không tự bảo đảm còn hàng.
3. Cửa hàng chỉ chấp nhận khi đúng bản khách đồng ý, còn được phép nhận bán và giữ đủ lượng hàng cùng quyền hữu hạn liên quan.
4. Ảnh chụp của dòng đơn được chốt cùng kết quả chấp nhận, tham chiếu đúng bản báo giá và cấu hình đã dùng.
5. Đã chấp nhận thì thay đổi danh mục về sau không sửa bản lịch sử; nếu cần đổi cam kết, phải có hồ sơ thay đổi có phạm vi riêng.

Một cửa hàng có chính sách bảo lưu tên cấu hình hoặc giá theo báo giá sẽ cần mô tả điều kiện bảo lưu. Không mặc định bản đang hiển thị được bảo lưu mọi yếu tố chỉ vì còn hạn giá. Nếu quy cách đổi làm đề nghị mua cũ không còn được phép nhận, phải đưa khách một bản mới để quyết định, không âm thầm nhận hộp bốn thay hộp sáu.

### 3.2. Tránh bản lai giữa các lần đọc

Giả sử lúc kiểm tra, tên hàng được đọc từ R12, đơn vị từ R13 và nhà bán từ một chào bán khác. Các trường riêng lẻ có thể hợp lệ nhưng ghép lại thành món chưa từng được chào bán. Bản nhất quán cần chứng minh tên, biến thể, quy cách, bên bán và tiền của dòng cùng thuộc nội dung đã được chấp nhận.

Đầu ra nghiệp vụ cần có:

- Mã dòng đơn và mã bản chấp nhận; liên kết về ý định đặt cùng báo giá nguồn.
- Mã bản mô tả hoặc dấu vết nguồn của các thành phần cần thiết.
- Thời điểm và ngữ cảnh chấp nhận, gồm múi giờ hoặc thời điểm chuẩn đủ để phân xử biên hiệu lực.
- Kết quả đối chiếu với bản khách đã đồng ý; thay đổi quan trọng phải được giải quyết trước khi nhận.
- Bản dữ liệu đầy đủ của từng dòng sau chấp nhận, không cần phụ thuộc màn hình giỏ còn tồn tại.

Không cần quy định công nghệ lưu trữ để nghiệm thu yêu cầu này. Câu hỏi kiểm chứng là: khi hai phiên bản đổi cạnh nhau, có thể tái hiện chính xác tập hàng đã nhận mà không pha trộn hai bản không?

### 3.3. Gửi lại không chụp một giao dịch mới

Cùng ý định đặt đã được chấp nhận nhưng phản hồi bị mất thì lần gửi lại phải trở về kết quả cũ hoặc trạng thái đang đối chiếu của chính ý định ấy. Không đọc danh mục mới rồi sinh ảnh chụp mới cho cùng một đơn. Cùng khóa nhưng nội dung khác cần được nhận diện là xung đột, không được âm thầm sửa dòng cũ hoặc coi là lượt mua mới.

Nếu kết quả lần đầu chưa rõ, không được khẳng định thất bại chỉ vì màn hình chờ lâu. Cần phân xử kết quả trước khi cho phép tạo một ý định khác có thể nhân đôi số lượng mua.

## 4. Lưu tên hàng, biến thể và cấu hình đủ để nhận diện thứ phải giao

### 4.1. Bộ thông tin tối thiểu của phần mô tả

| Nhóm | Cần xác định và lưu | Ví dụ | Lý do |
|---|---|---|---|
| Tên thương mại | Tên khách đã mua, tách với ghi chú hiện tại | Bình giữ nhiệt Dòng M | Đọc được đơn dù danh mục đổi tên |
| Mã nguồn | Mã sản phẩm, biến thể, chào bán và phạm vi mã | P100 / V500-X / AN-07 | Không nhầm SKU giống nhau của hai nhà bán |
| Biến thể | Tên thuộc tính, mã và giá trị đã chọn | Dung tích: 500 ml; màu: xanh | Tên chung không đủ quyết định hàng giao |
| Cấu hình | Thành phần, phụ kiện, lựa chọn cá nhân hóa có ảnh hưởng | Nắp tiêu chuẩn, không khắc tên | Nhận diện đúng nội dung chào bán |
| Nội dung loại trừ | Phần không bao gồm nếu ảnh hưởng hiểu biết về món mua | Không kèm ống hút | Tránh dùng ảnh minh họa để suy ra phụ kiện |
| Ngôn ngữ | Ngôn ngữ của nhãn đã trình bày khi chấp nhận | Tiếng Việt | Không viết lại lịch sử bằng bản dịch vừa đổi |
| Quan hệ dòng | Hàng mua, quà, thành phần bộ hoặc dịch vụ gắn dòng nào | Quà G của quyền QG17 | Không nhầm cùng SKU ở vai trò khác nhau |

Không phải mọi dòng đều có đủ mọi nhóm. Sản phẩm không có biến thể không cần bịa màu hay kích cỡ. Trường không áp dụng cần được phân biệt với trường đáng lẽ bắt buộc nhưng bị thiếu. Nếu dung tích là yếu tố khách phải chọn mà bản cuối không có, đó là thiếu dữ liệu chấp nhận chứ không phải “sản phẩm mặc định”.

### 4.2. Giá trị chuẩn hóa và giá trị hiển thị

Cấu hình có thể được trình bày là “500ml”, “500 ml” hoặc tên nội bộ “V0500”. Bản dữ liệu cần đủ để đối chiếu về cùng thuộc tính, đồng thời giữ nhãn có nghĩa đối với khách tại lúc mua. Không dùng chuẩn hóa để xóa những khác biệt thực chất như xanh lam và xanh lục.

Nếu có nội dung cá nhân hóa, chỉ lưu phần cần cho cam kết hàng và thực hiện đơn. Không lấy thêm thông tin cá nhân ngoài phạm vi khách đã cung cấp cho tác vụ ấy. Không chèn bí mật thanh toán vào trường ghi chú sản phẩm. Nhân viên không có nhiệm vụ xử lý cá nhân hóa không nhất thiết được xem toàn bộ nội dung đó.

### 4.3. Bộ sản phẩm và quà tặng

Với bộ có thành phần thay đổi, tên “Combo làm việc” chưa đủ. Cần lưu bản cấu hình của bộ và thành phần đã chọn, gồm lượng mỗi thành phần, quy cách và quan hệ với dòng thương mại. Nếu bộ có một giá tổng nhưng kho giao theo thành phần, phân biệt dòng tính tiền với lượng vật lý để không cộng tiền hai lần.

Quà có giá giao dịch 0 đồng vẫn cần tên, biến thể, đơn vị và bên thực hiện nghĩa vụ quà. Giá tham khảo của quà không phải khoản khách đã trả, cũng không tự trở thành khoản khấu trừ khi khách trả hàng mua. Chính sách điều chỉnh quà cần căn cứ riêng và gắn với đúng quyền quà của đơn.

## 5. Lưu đơn vị mua, quy cách và quy đổi mà không làm sai lượng hoặc tiền

### 5.1. “Số lượng 2” không có nghĩa khi thiếu đơn vị

Một dòng `quantity = 2` có thể là hai chiếc, hai hộp, hai bộ hoặc hai mét. Đơn vị hiển thị hiện tại trong danh mục không được phép giải nghĩa lại số 2 của đơn cũ.

Tối thiểu cần tách:

- **Đơn vị bán:** đơn vị khách dùng để đặt và đọc giá, chẳng hạn hộp.
- **Quy cách tại giao dịch:** một hộp gồm sáu chiếc cùng biến thể.
- **Số lượng đơn vị bán:** khách mua hai hộp.
- **Đơn vị thực hiện hoặc tồn:** chiếc, nếu kho vận hành theo chiếc.
- **Quy đổi đã chốt:** hai hộp tương ứng mười hai chiếc, không lấy hệ số của danh mục hôm nay.
- **Đơn vị được phép trả:** nguyên hộp hay từng chiếc, cùng giới hạn và cách tính tiền theo chính sách đã chấp nhận.

Không mặc định đơn vị tồn bằng đơn vị khách được quyền trả. Kho có thể kiểm đếm từng chiếc nhưng chính sách giao dịch chỉ chấp nhận trả nguyên hộp. Ngược lại, có thể cho trả từng chiếc trong hộp nếu đã xác định cách nhận diện lượng và phân bổ tiền thích hợp.

### 5.2. Quy đổi lượng và phân bổ tiền là hai phép khác nhau

Trong ca hai hộp sáu chiếc, `2 × 6 = 12 chiếc` xác định nghĩa vụ hàng. Nếu dòng có tiền ròng 540.000đ, chưa thể tự kết luận mỗi chiếc được hoàn 45.000đ trong mọi trường hợp. Kết luận ấy chỉ đúng trong ca có chính sách cho trả lẻ, sáu chiếc đồng nhất và quy tắc chia đều đã chốt.

Hộp có phụ kiện trả phí, các món không đồng giá hoặc bộ nhiều thành phần có thể cần cách phân bổ khác. Phải lưu kết quả phân bổ đủ chi tiết cho đơn vị được trả, thay vì chờ phát sinh trả hàng rồi chia theo giá hiện tại.

Nếu quy đổi dùng phần lẻ, ví dụ một gói bán theo khối lượng, cần lưu độ chính xác, đơn vị gốc và quy tắc đo/nhận. Không dùng một hệ số làm tròn mơ hồ để đổi lượng, rồi lại lấy lượng ấy nhân giá theo đơn vị khác. Bài này dùng toàn bộ số lượng nguyên để người học thấy rõ sự tách biệt giữa hai sổ.

### 5.3. Khi bao bì đổi sau mua

Danh mục chuyển hộp 6 thành hộp 4 là một thay đổi quy cách có ý nghĩa. Đơn cũ vẫn ghi hai hộp sáu chiếc. Nếu bên bán đề nghị giao ba hộp bốn chiếc thay thế, cùng mười hai chiếc chưa đủ chứng minh hoàn toàn tương đương: bao bì, phân chia, điều kiện trả hoặc phụ kiện có thể khác.

Cần xác định chính sách cho phép thay thế, nội dung phải xin chấp thuận và hồ sơ thay đổi. Lưu bản gốc cùng bản thay thế được duyệt; không sửa ngầm hệ số của dòng gốc từ sáu thành bốn. Khi nhận trả một hộp, phải biết khách đang trả hộp theo cam kết nào và lượng nào đã được giao thực tế.

## 6. Lưu nhà bán theo đúng vai trò, không lấy tên kho thay bên bán

### 6.1. Bốn vai trò có thể khác nhau

| Vai trò | Câu hỏi cần trả lời | Không được đồng nhất với |
|---|---|---|
| Bên bán của dòng | Ai chấp nhận bán hàng theo chào bán và cam kết này? | Tên nhãn hàng hoặc chủ sở hữu sản phẩm danh mục |
| Cửa hàng hiển thị | Khách nhìn thấy tên gian hàng nào khi mua? | Mọi thông tin định danh của chủ thể bán |
| Bên thực hiện/giao | Ai đóng gói, bàn giao hoặc giao hàng? | Bên được tự thay vào lịch sử người bán |
| Chủ thể chứng từ hoặc thu hộ | Ai phát hành chứng từ hoặc nhận tiền trong phương án cụ thể? | Mặc định là bên bán của mọi dòng |

Một kho chung có thể phục vụ hai nhà bán. Một lượt mua có thể gom nhiều dòng của hai bên nhưng khách chỉ chuyển tiền một lần. Một đơn vị giao có thể thu COD hộ. Các quan hệ ấy không làm mất nhu cầu lưu đúng bên bán của từng dòng.

### 6.2. Định danh và phần mô tả lịch sử

Bản dữ liệu cần có mã bên bán trong phạm vi nền tảng, mã chào bán, tên gian hàng đã trình bày và phần thông tin chủ thể được yêu cầu theo nghiệp vụ của giao dịch. Không dùng tên gian hàng tự do như định danh duy nhất. Hai cửa hàng có thể có tên gần giống; một cửa hàng có thể đổi tên.

Các thông tin phục vụ chứng từ cần được xác định riêng với đơn vị phụ trách và yêu cầu áp dụng. Không lấy bảng trường của một quốc gia rồi tuyên bố đó là yêu cầu chung. Trong phạm vi bài này, điều kiện nghiệm thu là hệ thống lưu và đọc lại được đúng dữ kiện đã chọn cho giao dịch, không âm thầm thay bằng dữ kiện của chủ thể khác.

Khi cửa hàng đổi tên hoặc chào bán chuyển sang một chủ thể khác, đơn cũ không tự chuyển bên bán. Thông tin liên hệ hỗ trợ hiện tại có thể được cập nhật như một kênh tác nghiệp, nhưng cần ghi rõ nguồn và không dùng nó để viết lại chủ thể lịch sử.

### 6.3. Chuyển kho không phải chuyển bên bán

Dòng A của An được giao từ W1 hoặc W2 vẫn có thể là cùng bên bán An. Ngược lại, hàng giống hệt ở kho của Bình không được tự dùng để thực hiện nghĩa vụ của An nếu không có phương án và chấp thuận tương ứng. Đổi nguồn hàng, đổi bên thực hiện và đổi bên bán là ba loại thay đổi khác nhau.

Việc hiển thị đơn cũ cần ưu tiên tên và vai trò đã chốt; tác vụ vận hành có thể xem thêm kho hiện phục vụ. Một phiếu giao không được trở thành căn cứ duy nhất để suy ra ai là bên bán của dòng hàng.

## 7. Ví dụ hoàn chỉnh: một đơn còn đọc được sau khi danh mục và quy cách đổi

### 7.1. Dữ kiện của bản Q17 được khách đồng ý

Giả định cửa hàng dùng đồng Việt Nam, giá trong ca không có thuế hoặc phụ phí cần tính thêm ngoài khoản giao đã nêu. Một mã M100 giảm 100.000đ cho hai dòng hàng mua, chia theo giá trị trước mã. Không có quà. Chính sách ca chính bảo lưu tiền ròng các món còn giữ khi trả một phần; không thu lại mã hoặc phí giao. Chính sách cho trả nguyên hộp A; nhánh trả lẻ ở mục 8 là ca độc lập.

| Dòng | Tham chiếu và ảnh chụp Q17 | Lượng mua | Tiền trước mã |
|---|---|---:|---:|
| L-A | P100 / V500-X / AN-07 R12; “Bình giữ nhiệt Dòng M”; 500 ml, xanh; hộp 6 chiếc đồng nhất; bên bán An | 2 hộp = 12 chiếc | 2 × 300.000 = 600.000đ |
| L-B | P200 / V1-L / AN-09 R8; “Túi giữ nhiệt”; cỡ L, xám; chiếc; bên bán An | 1 chiếc | 400.000đ |
| Phí | Giao tiêu chuẩn theo phương án Q17 | 1 khoản | 30.000đ |

Tiền hàng trước mã 1.000.000đ. L-A nhận 60.000đ giảm, còn 540.000đ; mỗi hộp A nhận 30.000đ giảm, trả 270.000đ. L-B nhận 40.000đ giảm, trả 360.000đ. Tổng phải thu là 540.000 + 360.000 + 30.000 = **930.000đ**.

Mã dòng đơn O17-LA được gắn đúng hai đơn vị hộp LA-H1, LA-H2; mỗi hộp có quy cách sáu chiếc từ R12. Mã O17-LB gắn B-U1. Cách đặt mã trong bài chỉ minh họa quan hệ; không bắt buộc một định dạng mã kỹ thuật cụ thể.

### 7.2. Mốc chấp nhận và thực hiện

09:00, Q17 được phát hành. 09:03, khách đồng ý đúng Q17 và gửi ý định I17. Cửa hàng giữ đủ A:12 chiếc và B:1 chiếc, chấp nhận O17. Hạn chờ thu trong ca là 09:18. 09:06 nhận đủ 930.000đ và chuyển lượng đã giữ sang phục vụ O17; tác vụ hết chờ thu cũ không được giải phóng hàng chỉ vì đồng hồ đến 09:18. Khi xuất hàng, lượng đang giữ phải được giảm cùng nghĩa vụ thực hiện tương ứng, không vừa giữ vừa trừ khả dụng thêm lần nữa cho cùng hàng.

Ảnh chụp của O17 lưu mô tả Q17, quy đổi hộp 6, bên bán An và kết quả phân bổ đã nêu. Tên trên trang danh mục không còn là nguồn để dựng lại nội dung của O17.

09:10, danh mục P100 đổi tên thành “Bình Dòng M Plus”, chào bán hiện tại chuyển sang hộp 4 chiếc, nhãn xanh thành xanh ngọc. Đây là bản hiện tại R13, không phải nội dung O17 đã chấp nhận. Nếu khách gửi lại I17 sau 09:10, kết quả vẫn O17 với hai hộp sáu chiếc; không thêm một đơn và không thay bằng R13.

Đơn được giao đủ. Khách nhận mười hai bình 500 ml xanh và một túi cỡ L xám. Chứng từ vận hành liên kết đúng O17-LA/O17-LB và đơn vị giao; lịch sử có thể giải thích tại sao số hộp bán khác với số chiếc kho xuất.

### 7.3. Một lần trả hàng kiểm chứng cả tên, đơn vị và tiền

Khách được duyệt trả LA-H1 nguyên hộp sáu chiếc. Bản R13 hôm nay có giá hộp bốn chiếc 240.000đ, nhưng không dùng con số ấy để tính O17. Theo bản O17 và chính sách ca chính, quyền hoàn của LA-H1 là **270.000đ**.

Khi hồ sơ R17-H1 đã được chấp nhận và khoản RF17-H1 đang chờ, phần 270.000đ này đã chiếm hạn mức hoàn của hộp ấy. Một hồ sơ khác nhắm cùng LA-H1 không được cấp thêm quyền. Hai thông báo thành công của cùng RF17-H1 chỉ ghi một lần 270.000đ.

Sau hoàn thành công, tiền ròng cửa hàng giữ là 930.000 − 270.000 = **660.000đ**, khớp hộp A còn lại 270.000 + B 360.000 + phí giao 30.000. Hộp nhận về có sáu chiếc theo đơn cũ; không ghi bốn chiếc vì quy cách hiện tại. Nhận hàng trả chưa có nghĩa sáu chiếc đều được bán lại. Kiểm tra chất lượng và quyết định đưa vào nguồn hứa bán là sự kiện riêng.

Nếu khách trả tiếp hộp LA-H2 theo chính sách bảo lưu, hoàn thêm 270.000đ. Tổng hoàn hai hộp 540.000đ, tiền ròng 390.000đ = B 360.000 + phí 30.000. Nếu một nhân viên đọc giá hiện tại rồi đề nghị hoàn 240.000đ mỗi hộp, đối chiếu phải chỉ ra chênh lệch 30.000đ mỗi hộp và nguồn lịch sử đúng.

### 7.4. Sản phẩm bàn giao và lý do chọn thiết kế

Kết quả đầu-cuối của ca chính là một bộ hồ sơ nhất quán, không phải chỉ một tiêu đề được sao chép. BA có thể bàn giao bảng sau cùng dữ kiện Q17 ở mục 7.1 và ma trận SN01–SN24 ở mục 11:

| Đầu ra cần bàn giao | Giá trị phải đọc lại của ca O17 | Phép kiểm tra đạt |
|---|---|---|
| Bản chấp nhận từng dòng | O17-LA/O17-LB liên kết I17, Q17 và đúng chào bán R12/R8 | Mở lại đơn sau thay danh mục vẫn có nguồn và nội dung đã đồng ý |
| Nghĩa vụ hàng A | Hai hộp LA-H1/LA-H2, mỗi hộp 6 bình 500 ml xanh; An là bên bán | Tổng lượng thực hiện 12 chiếc; không phải 8 chiếc của R13 |
| Căn cứ tiền | A ròng 540.000đ, B ròng 360.000đ, giao 30.000đ | Tổng thu 930.000đ; hai hộp A mỗi hộp 270.000đ |
| Hồ sơ trả và nghĩa vụ hoàn | R17-H1 nhắm LA-H1; RF17-H1 có hạn mức 270.000đ | Một hộp chỉ chiếm quyền một lần, kể cả có yêu cầu hoặc thông báo lặp |
| Đối soát sau hoàn hộp đầu | Đã hoàn 270.000đ, tiền ròng 660.000đ | Khớp hộp còn lại 270.000 + B 360.000 + giao 30.000; hàng nhận về kiểm tra riêng |

Bốn quyết định thiết kế cần giải thích với bên nghiệp vụ:

1. **Giữ cả mã nguồn và nội dung có nghĩa:** mã AN-07/P100/V500-X giúp truy nguồn; tên, màu và dung tích lịch sử giúp đọc đơn khi nguồn đổi hoặc không truy cập được. Chỉ một trong hai lớp sẽ làm yếu khả năng đối chiếu.
2. **Chốt một bộ nhất quán tại kết quả nhận:** Q17 và bản chào bán là căn cứ cùng nhau cho tên, quy cách, bên bán và tiền. Nếu chụp riêng từng trường vào các mốc khác nhau, người nhận có thể tạo một hộp chưa từng được bán.
3. **Tách hộp bán khỏi chiếc thực hiện và hộp được trả:** hai hộp là lượng khách đặt, mười hai chiếc là nghĩa vụ vật lý, LA-H1/LA-H2 là phạm vi quyền trả của ca chính. Tách ba ý này ngăn lấy hệ số hộp mới hoặc quyền trả lẻ chưa được phép để suy tiền.
4. **Giữ bản mô tả ổn định, nối sự kiện phát sinh bằng định danh:** nhận trả và hoàn phải tiến triển trạng thái nhưng không cần đổi tên hàng gốc. Nhờ vậy, trạng thái đang chờ có thể chiếm quyền 270.000đ mà vẫn chưa bị ghi thành một khoản đã hoàn.

**Ngoại lệ tại biên chấp nhận:** Nếu R13 có hiệu lực trước lúc nhận I17 và R12 không được bảo lưu, không được tạo O17 theo một bản ghép. Phải đưa khách đề nghị mới và chỉ chốt sau khi có quyết định cần thiết; chưa có quyết định không đồng nghĩa đã nhận hộp 4. Ngược lại, R13 xuất hiện sau mốc O17 đã nhận không tự làm mất cam kết hộp 6. Trong cả hai nhánh, kết quả gửi lại phải theo đúng ý định và kết quả đã được phân xử, không dựa trên thời điểm người dùng tải lại trang.

## 8. Biến thể cần tách khỏi ca chính: trả lẻ, bộ và nhiều bên bán

### 8.1. Cho trả một chiếc trong hộp là một chính sách khác

Ca độc lập dùng lại dữ kiện Q17, nhưng giả định ngay từ khi mua đã cho trả lẻ từng chiếc A đồng nhất và chia đều tiền mỗi hộp đến từng chiếc. Khi ấy mỗi chiếc A mang tiền ròng 270.000 / 6 = 45.000đ. Trả hai chiếc thuộc LA-H1 có quyền hoàn 90.000đ; LA-H1 còn bốn chiếc có tiền 180.000đ, LA-H2 vẫn 270.000đ.

Sau hoàn hai chiếc, tiền ròng là 930.000 − 90.000 = 840.000đ = mười chiếc A còn giữ 450.000 + B 360.000 + phí 30.000. Không cộng khoản hoàn 90.000đ này vào lịch sử trả nguyên hộp 270.000đ của mục 7; đó là hai ca thay thế.

Nếu đơn vị được trả không chia đều được đến đồng, bản phân bổ cần có quy tắc phần dư và định danh hoặc thứ tự đơn vị ổn định. Không giao đồng dư theo vị trí hàng trên màn hình, vì khách đổi sắp xếp không được làm đổi hạn mức hoàn của cùng đơn vị.

### 8.2. Bộ có thành phần khác nhau

Một bộ gồm bình, túi và phụ kiện không thể áp dụng hệ số “mỗi bộ sáu chiếc giống nhau”. Cần lưu định mức của từng thành phần, lựa chọn khách chọn và phân bổ tiền nếu có trả thành phần. Định mức hiện tại đổi không được sửa cấu hình bộ đã bán.

Nếu bộ được quản lý như một hộp tồn độc lập, lượng giữ có thể là hộp đã đóng, không đồng thời giữ thêm các linh kiện ấy như hàng rời. Ảnh chụp mô tả thành phần giúp giải thích món mua; nó không cho phép đếm hai nguồn vật lý cho một cam kết.

### 8.3. Hai nhà bán cùng một mã nội bộ

Ca độc lập: An và Bình cùng dùng mã `B500`, cùng tên “Bình 500 ml xanh”. An bán hộp sáu chiếc, Bình bán chiếc. Khách mua một hộp của An và hai chiếc của Bình. Dòng của An không được gộp với dòng của Bình thành “B500 × 3”, cũng không được gộp thành tám chiếc rồi quên nguồn nghĩa vụ.

Có thể có một tổng kết mua và một khoản thu chung, nhưng từng dòng vẫn cần bản nhà bán, chào bán, đơn vị và phân bổ của nó. Trả một chiếc của Bình phải tham chiếu dòng của Bình. Nhận một thùng giao chung không chứng minh toàn bộ hàng đều do một bên bán.

### 8.4. Thay hàng sau chấp nhận

Bên bán thiếu xanh 500 ml và đề nghị xanh 600 ml. Không sửa `variant` của O17-LA rồi để nhân viên nghĩ khách đã đặt 600 ml ngay từ đầu. Hồ sơ cần giữ bản gốc, lý do thay, phần lượng ảnh hưởng, bản thay thế, chấp thuận cần thiết và hệ quả tiền/giữ hàng/đổi trả.

Nếu khách không đồng ý, cần xử lý theo chính sách thiếu hàng/hủy liên quan. Ảnh chụp là bằng chứng về cam kết; nó không hợp thức hóa việc tự giao món thay chỉ vì giá cao hơn hoặc dung tích lớn hơn.

## 9. Đồng thời, hàng cuối và thanh toán muộn: ảnh chụp đúng phải đi cùng cam kết đúng

### 9.1. Hai khách cùng mua đơn vị cuối

Giả sử chỉ còn đúng mười hai chiếc A đủ quy cách phục vụ hai hộp R12. Hai khách đều thấy “còn 2 hộp” trên giỏ. Việc tạo bản mô tả dự kiến cho cả hai không gây ra quyền sở hữu hàng. Khi nhận đơn, chỉ giao dịch được phân xử giữ đủ mười hai chiếc mới được coi là có cam kết hàng theo chính sách ca.

Khách còn lại phải nhận kết quả thiếu hàng hoặc phương án mới cần đồng ý. Không lưu một O khác với ảnh chụp “hai hộp sáu chiếc đã chấp nhận” trong khi thực tế chưa có nguồn đáp ứng. Đúng tên và đúng quy cách không bù được cam kết lượng không có căn cứ.

### 9.2. Danh mục đổi trong lúc xác nhận

Nếu R13 xuất hiện trước khi I17 được chấp nhận, cần kiểm tra chính sách cho phép tiếp tục dùng R12 hay không. Nếu được bảo lưu R12 và nguồn hàng đúng R12 còn đáp ứng, bản nhận có thể tiếp tục R12 theo căn cứ ấy. Nếu không được phép, phát hành bản thay thế và xin đồng ý. Không dùng tên R12, quy cách R13 và tiền Q17 thành một bản lai.

Nếu thay đổi chỉ xảy ra sau khi O17 đã nhận, nó không tự mở lại đơn. Cần lưu thứ tự sự kiện đủ phân xử chấp nhận nằm trước hay sau mốc hiệu lực. Trong tình huống cùng mốc, quy tắc thứ tự đã xác định phải cho kết quả nhất quán, không phụ thuộc thiết bị nào nhận phản hồi trước.

### 9.3. Hết giữ rồi mới thực nhận tiền

Nhánh độc lập thay cho lịch sử thành công ở mục 7: O17 chưa thu đến 09:18, đã hết giữ hợp lệ và giải phóng; B được giao dịch khác giữ. Chính sách nhánh này không tiếp tục O17 khi thiếu B và không có chấp thuận thay thế. 09:20 hệ thống xác nhận thực nhận muộn 930.000đ.

Phải ghi nhận khoản thực thu và một nghĩa vụ trả lại 930.000đ theo giao dịch ấy, không xóa dấu vết tiền chỉ vì đơn không tiếp tục. Hai thông báo thu lặp không nhân thực thu; hai thông báo hoàn lặp không nhân khoản đã trả lại. Không lấy B khỏi đơn khác, không dùng ảnh chụp cũ để “hồi sinh” lượng đã giải phóng.

Nhánh này không có giao hàng hoặc trả LA-H1. Vì vậy không cộng thêm 270.000đ trả hộp vào 930.000đ trả khoản thu muộn. Mỗi khoản hoàn phải được giải thích bằng một căn cứ và một lịch sử nhánh cụ thể.

## 10. Mô hình đầu ra và luồng bàn giao cho người dùng dữ liệu

### 10.1. Bản mô tả dòng và các quan hệ cần đọc lại được

Một mẫu khái niệm cho O17-LA có thể ghi như sau. Đây là minh họa dữ liệu nghiệp vụ, không phải yêu cầu về bảng cơ sở dữ liệu hoặc cú pháp API bắt buộc.

```text
Dòng đơn: O17-LA
Nguồn: I17 -> Q17 -> chào bán AN-07 R12
Sản phẩm / biến thể nguồn: P100 / V500-X
Tên lúc mua: Bình giữ nhiệt Dòng M
Biến thể lúc mua: dung tích 500 ml; màu xanh
Cấu hình: nắp tiêu chuẩn; không khắc tên; không kèm ống hút
Bên bán: mã SELLER-AN; tên gian hàng lúc mua An
Đơn vị bán lúc mua: hộp
Quy cách: 1 hộp = 6 chiếc cùng biến thể
Lượng mua: 2 hộp; lượng thực hiện tương ứng 12 chiếc
Đơn vị hoàn được phép ở ca chính: nguyên hộp
Tiền trước mã: 600.000đ
Giảm M100: 60.000đ
Tiền hàng ròng: 540.000đ
Phân bổ: LA-H1 270.000đ; LA-H2 270.000đ
Bản chấp nhận: O17, mốc 09:03, theo ngữ cảnh thời gian của ca
```

Phần tiền được liên kết để đọc cùng mô tả, không có nghĩa phải nhét mọi sự kiện thu/hoàn vào bản bất biến của tên hàng. Giao dịch tiền, hồ sơ nhận trả và quyết định nhập hàng là các đối tượng phát sinh; chúng tham chiếu đúng dòng/đơn vị cùng cam kết lịch sử.

### 10.2. Luồng quyết định

```mermaid
flowchart TD
    A["Nhận đề nghị mua và bản đã đồng ý"] --> B{"Cùng ý định đã có kết quả?"}
    B -->|"Có, cùng nội dung"| C["Đọc lại đúng đơn và bản lịch sử"]
    B -->|"Chưa hoặc cần phân xử"| D["Đối chiếu trạng thái và nội dung ý định"]
    D --> E{"Được phép nhận mới?"}
    E -->|"Không hoặc chưa rõ"| F["Trả xung đột hoặc đối chiếu, không nhân cam kết"]
    E -->|"Có"| G["Kiểm tên, biến thể, quy cách, bên bán và tiền cùng bản"]
    G --> H{"Bản hợp lệ và đủ nguồn giữ?"}
    H -->|"Không"| I["Đưa phương án mới, xin lựa chọn cần thiết"]
    H -->|"Có"| J["Chấp nhận đơn cùng ảnh chụp từng dòng"]
    J --> K["Thực hiện và đọc lịch sử độc lập danh mục hiện tại"]
    K --> L["Nhận trả theo đúng đơn vị, bản tiền và quyền còn lại"]
```

Trước khi dùng lại kết quả cũ, nội dung của yêu cầu phải được đối chiếu: cùng khóa mà thay quy cách không được nhận như yêu cầu giống nhau. Khi kết quả chưa rõ, nhánh đối chiếu không được đi thẳng sang cấp một đơn thứ hai.

### 10.3. Cách trình bày và quyền truy cập

- Màn hình khách xem đơn cần đọc được tên, biến thể, quy cách, lượng và tên gian hàng lúc mua; chú thích hiện tại phải tách nhãn.
- Kho cần lượng và quy đổi thực hiện đúng bản lịch sử; không buộc mở danh mục mới để giải nghĩa một hộp cũ.
- Nhân viên trả hàng cần đơn vị được trả, phần đã nhận/đang xử lý và tiền phân bổ; không chỉ thấy một tên sản phẩm.
- Người đối soát cần nối từ khoản hoàn về hồ sơ, đơn vị, dòng và bên bán liên quan; không suy ngược bên bán từ tài khoản thu hộ.
- Nội dung cá nhân hóa, thông tin chủ thể và dữ liệu liên hệ chỉ mở cho vai trò cần xử lý; ảnh chụp lịch sử không phải lý do cấp quyền xem rộng hơn.

Khi phát hiện sai sót dữ liệu, không cho sửa trực tiếp âm thầm bản đã chấp nhận. Cần phân biệt sửa cách hiển thị với sửa nội dung cam kết, giữ căn cứ trước/sau, người thực hiện, lý do và tác động. Chỉ có một bản “mới nhất” mà mất bản gốc sẽ không đủ giải thích tranh chấp giữa đơn và hàng giao.

## 11. Ma trận tiêu chí nghiệm thu theo kết quả quan sát được

Các ca độc lập trừ khi hàng ghi rõ tiếp nối; không cộng tiền hoặc lượng giữa nhánh thành công, trả nguyên hộp, trả lẻ và thu muộn.

| Mã | Dữ kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| SN01 | Chấp nhận Q17 theo R12 | O17-LA ghi đúng tên, 500 ml/xanh, hộp 6, An và 2 hộp/12 chiếc |
| SN02 | Danh mục đổi tên sau nhận O17 | Tên lúc mua trên đơn không bị thay; tên hiện tại nếu có được gắn nhãn riêng |
| SN03 | R13 chuyển hộp 6 sang hộp 4 | O17 vẫn 2 hộp/12 chiếc, không thành 8 chiếc |
| SN04 | Nhãn xanh trong danh mục đổi thành xanh ngọc | Biến thể lịch sử còn nguyên, không suy theo nhãn mới |
| SN05 | Mã sản phẩm không còn mở được trang hàng | Đơn vẫn đọc được mô tả/biến thể/quy cách/bên bán/tiền của bản đã nhận |
| SN06 | An và Bình có cùng SKU nội bộ | Tham chiếu chào bán và bên bán không bị đồng nhất; dòng của hai bên tách được |
| SN07 | Đổi kho W1 sang W2 nhưng vẫn cùng nghĩa vụ An | Không thay bên bán lịch sử thành tên kho hoặc đối tác giao |
| SN08 | Hai bản mô tả đổi trong khi nhận đề nghị | Không tạo bản lai tên R12/quy cách R13; phải xác định căn cứ được phép nhận |
| SN09 | R12 không được bảo lưu và đã mất hiệu lực trước nhận đơn | Chặn nhận theo bản cũ, đưa bản mới cần khách quyết định |
| SN10 | Q17 còn hạn nhưng không giữ được B cuối | Không tuyên bố đủ cam kết; không tự bỏ B và nhận phần còn lại |
| SN11 | I17 đã nhận nhưng phản hồi mất; gửi lại sau đổi danh mục | Cùng O17 và bản R12; không thêm đơn, không đổi lượng giữ |
| SN12 | Cùng I17 nhưng nội dung đổi sang hộp 4 | Xung đột nội dung; không sửa đơn cũ hoặc ngầm tạo ý định mới |
| SN13 | I17 chưa rõ kết quả; khách gửi lại | Đối chiếu cùng ý định, không nhận hai tập hàng vì hai lần chờ |
| SN14 | Hai khách tranh đúng 12 chiếc đủ hai hộp | Chỉ cam kết lượng được phân xử giữ đủ; không cấp hai lần 12 chiếc |
| SN15 | O17 đã thu đủ trước hạn chờ thu | Tác vụ hạn cũ không giải phóng lượng đang phục vụ, xuất không đếm giữ hai lần |
| SN16 | Đọc lại tiền L-A/L-B của Q17 | Giảm 60.000/40.000; ròng 540.000/360.000; tổng kèm phí 930.000đ |
| SN17 | Ca chính duyệt trả LA-H1 nguyên hộp | Lượng nhận 1 hộp/6 chiếc, quyền hoàn 270.000đ theo O17, không theo R13 |
| SN18 | RF17-H1 đang chờ, hồ sơ khác nhắm cùng hộp | Không cấp thêm quyền 270.000đ; trạng thái chờ chiếm phần quyền đã duyệt |
| SN19 | RF17-H1 thành công và thông báo tới hai lần | Tổng hoàn 270.000đ, tiền ròng 660.000đ một lần |
| SN20 | Tiếp ca chính, duyệt trả LA-H2 | Hoàn thêm 270.000đ; tổng 540.000đ, ròng 390.000đ; không đổi B/phí |
| SN21 | Nhánh trả lẻ được phép ngay từ khi mua, trả hai chiếc A | Hoàn 90.000đ; lượng A còn giữ 10 chiếc; không cộng vào nhánh nguyên hộp |
| SN22 | Hộp A đã nhận về nhưng chưa kiểm tra đạt | Không tăng ngay lượng đủ điều kiện hứa bán; tên và quy cách vẫn theo đơn |
| SN23 | Nhánh hết giữ/thiếu B, thực nhận muộn 930.000đ | Không lấy hàng của người khác; ghi một thực thu và một nghĩa vụ trả lại 930.000đ |
| SN24 | Người bán đổi tên hoặc đề nghị đổi biến thể sau chấp nhận | Không ghi đè bản gốc; thay đổi có phạm vi/căn cứ/chấp thuận riêng và truy vết được |

## Lỗi thường gặp và cách sửa

| Sai lầm | Biểu hiện và hệ quả | Cách sửa yêu cầu |
|---|---|---|
| Chỉ lưu mã sản phẩm | Xóa trang là mất khả năng đọc món đã mua | Giữ cả tham chiếu và bản mô tả lịch sử cần thiết |
| Luôn lấy tên hiện tại | Đơn cũ trông như khách mua bản nâng cấp mới | Hiển thị tên lúc mua, tách chú thích hiện tại |
| Chỉ giữ chữ “Xanh” | Không phân biệt hai mã màu hoặc dung tích | Lưu thuộc tính, mã và giá trị có nghĩa tại giao dịch |
| Lấy đơn vị bán hiện tại | Hai hộp sáu chiếc thành hai hộp bốn | Chốt đơn vị, hệ số và lượng nguồn của đúng bản |
| Coi quy đổi lượng là cách hoàn tiền | Tự chia giá hộp cho mọi món dù khác giá trị | Xác định đơn vị được trả và phân bổ đã chốt riêng |
| Lấy tên gian hàng làm định danh | Đổi tên hoặc trùng tên làm nhầm chủ thể | Có mã bên bán/chào bán và tên lịch sử trong đúng phạm vi |
| Suy bên bán từ kho/thu hộ | Hàng An được gắn thành nghĩa vụ của bên khác | Tách vai trò bán, thực hiện, chứng từ và giao dịch tiền |
| Chụp các trường ở nhiều phiên bản | Tạo hàng có cấu hình chưa từng được chào bán | Nghiệm thu bản nhất quán gắn báo giá và mốc nhận |
| Gửi lại là chụp lại | Một ý định sinh đơn hoặc bản hàng khác | Đối chiếu ý định/nội dung trước, trả đúng kết quả cũ |
| Dùng bản còn hạn như bằng chứng đủ hàng | Bán vượt món cuối dù ảnh chụp rất đầy đủ | Phân xử giữ đủ nguồn trước cam kết theo chính sách |
| Sửa bản gốc khi thay hàng | Không giải thích được khách từng đồng ý món nào | Giữ gốc và hồ sơ thay thế có phạm vi, chấp thuận |
| Hoàn theo giá danh mục mới | Trả hộp cũ bị thiếu hoặc thừa tiền | Tra đúng đơn vị và phần ròng của dòng đã nhận |
| Nhận trả là tự cộng tồn bán | Hàng chưa kiểm tra đã được hứa cho khách khác | Tách tiếp nhận, kiểm tra và quyết định đủ điều kiện bán |
| Thu muộn tự hồi sinh ảnh chụp và giữ | Lấy hàng đã thuộc giao dịch khác, nhân hoàn | Giữ lịch sử, ghi thực thu và giải quyết đúng nhánh độc lập |

## Bài thực hành

Các bài dùng chính sách giả định riêng. Không lấy kết quả bài trước để cộng sang bài sau. Tự lập bảng mô tả, quy đổi, lượng và tiền trước khi mở phần gợi ý.

### Bài 1. Quy cách đổi sau khi khách đã mua

Ngày D1, K mua 3 túi cà phê loại 500 g từ nhà bán Lam, tên lúc mua “Cà phê Hạt Sáng”, rang vừa. Một túi giá 180.000đ. Mã giảm 54.000đ chia đều theo giá trị hàng; phí giao 20.000đ. Đơn đã thu/giao đủ. D2, danh mục đổi tên “Hạt Sáng Mới”, túi 400 g, giá 160.000đ; nhãn rang vừa vẫn giống nhưng mã biến thể khác.

Ca quy định cho trả nguyên túi theo tiền đã phân bổ, không xét lại mã hoặc phí khi trả một túi. Khách được duyệt trả một túi D1; hàng về chưa kiểm tra chất lượng.

1. Liệt kê phần tham chiếu và dữ kiện lịch sử phải còn đọc được dù trang D1 không mở.
2. Tính lượng mua theo g và tiền ròng từng túi, tổng đơn.
3. Tính hoàn một túi và tiền ròng sau hoàn. Nêu vì sao không dùng 160.000đ.
4. Nêu kết quả khi thông báo hoàn tới hai lần và khi kho chưa kiểm tra túi trả.
5. Nếu Lam đổi tên gian hàng ở D2, mô tả cách hiển thị để không làm sai bên bán lúc mua.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

1. Cần mã nguồn sản phẩm/biến thể/chào bán đúng phạm vi và bản đã dùng; tên “Cà phê Hạt Sáng”, rang vừa theo mã D1, túi 500 g, nhà bán Lam cùng mã của bên bán, lượng ba túi và liên kết bản chấp nhận/phân bổ. Không chỉ lưu liên kết hiện tại hoặc chuỗi “rang vừa”.
2. Lượng 3 × 500 = 1.500 g. Trước mã 540.000đ, mỗi túi giảm 18.000đ, ròng 162.000đ. Tiền hàng ròng 486.000đ, tổng thu 506.000đ.
3. Hoàn 162.000đ; tiền ròng 344.000đ = hai túi 324.000 + phí 20.000. 160.000đ thuộc chào bán 400 g D2, không giải thích tiền khách đã trả cho túi D1.
4. Cùng nghĩa vụ chỉ hoàn 162.000đ một lần. Khi đang chờ, phần ấy đã chiếm quyền. Túi nhận về chưa được tự cộng vào nguồn hứa bán; cần kết quả kiểm tra riêng.
5. Hiển thị Lam là tên gian hàng lúc mua gắn đúng mã bên bán. Có thể thêm tên hiện tại như chú thích có nhãn, không ghi đè bản gốc hoặc suy rằng chủ thể mới tự kế thừa mọi nghĩa vụ.

</details>

### Bài 2. Hai nhà bán và một đơn vị được phép trả lẻ

Trong ca độc lập, An bán P theo hộp 4 chiếc đồng nhất, giá 200.000đ/hộp. Bình bán cùng loại P theo chiếc, giá 60.000đ/chiếc. Hai bên cùng dùng SKU nội bộ `P-X`. K mua 2 hộp của An và 2 chiếc của Bình. Mã 52.000đ áp dụng cả hai dòng, chia theo giá trị trước mã; phí giao chung 30.000đ được giữ nguyên sau trả.

Chính sách đã chốt cho trả lẻ P của An, chia đều tiền ròng mỗi hộp cho bốn chiếc; các món còn giữ không xét lại mã. Đơn thu/giao đủ. K được duyệt trả 1 chiếc từ hộp thứ nhất của An và 1 chiếc của Bình.

1. Thiết kế hai bản dòng tối thiểu để không lẫn SKU, bên bán và đơn vị.
2. Tính lượng vật lý của mỗi bên, phần mã và tiền ròng từng dòng/đơn vị.
3. Tính hai nghĩa vụ hoàn và tổng tiền còn giữ sau khi cả hai thành công.
4. Nếu khoản hoàn của An đã xong, của Bình đang chờ, một yêu cầu mới nhắm lại đúng chiếc của Bình được xử lý thế nào?
5. Nêu vì sao nhận một kiện chung không cho phép gộp hai bên bán thành một bản dòng mới.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

1. Dòng An có mã SELLER-AN/chào bán An, SKU trong phạm vi An, đơn vị hộp, quy cách 4 chiếc, lượng hai hộp; dòng Bình có mã bên bán/chào bán Bình, SKU trong phạm vi Bình, đơn vị chiếc, lượng hai. Cả hai giữ tên/biến thể lúc mua và liên kết phân bổ, không gộp vì cùng `P-X`.
2. An giao 8 chiếc, Bình 2 chiếc. Giá trị 400.000/120.000, tổng 520.000đ. Mã chia 40.000/12.000đ; An ròng 360.000đ, mỗi hộp 180.000đ, mỗi chiếc 45.000đ. Bình ròng 108.000đ, mỗi chiếc 54.000đ. Tổng thu 498.000đ = 468.000 hàng + 30.000 phí.
3. Hoàn An 45.000đ, Bình 54.000đ; tổng 99.000đ. Tiền ròng 399.000đ = bảy chiếc An 315.000 + một chiếc Bình 54.000 + phí 30.000.
4. Khoản 54.000đ đang chờ đã chiếm quyền chiếc của Bình. Không cấp lại; cùng hồ sơ trả trạng thái hiện tại, hồ sơ khác nhắm cùng đơn vị bị chặn phần trùng. Kết quả thành công lặp không nhân 54.000đ.
5. Kiện là cách thực hiện giao, không phải đối tượng xác định bên bán hay đơn vị định giá. Giữ ánh xạ phần lượng trong kiện về đúng dòng, không dùng một nhãn kiện thay nguồn nghĩa vụ.

</details>

### Bài 3. Bản cấu hình cũ, món cuối và một khoản tiền đến muộn

Ca độc lập: Q8 mô tả M là bộ gồm 2 bình 500 ml và 1 túi, nhà bán Trúc, giá bộ 700.000đ. Khách mua một bộ và thêm N giá 300.000đ. Mã 100.000đ chia theo giá trị hàng; phí 25.000đ. Chính sách ca chính cho trả thành phần theo phân bổ đã chốt: tiền ròng M chia bình thứ nhất:bình thứ hai:túi = 2:2:1. Giữ nguyên giá các món còn lại khi trả, phí không hoàn.

09:00 Q8 được lập, 09:04 I8 được chấp nhận với đủ nguồn; hạn chờ thu 09:19. 09:05 danh mục đổi bộ M thành 1 bình 750 ml và 1 túi nhưng giữ tên quảng bá “Bộ M”. Có hai nhánh thay thế:

- S: thu đủ trước hạn, giao đúng cấu hình Q8; khách trả túi thuộc bộ.
- L: chưa thu đến hết hạn hợp lệ; đã giải phóng, một bình thuộc giao dịch khác; không tiếp tục đơn. Sau đó thực nhận đủ tiền muộn, thông báo thu đến hai lần.

1. Tính tổng thu, tiền ròng M/N và phân bổ thành phần M của bản Q8.
2. Chỉ ra dữ kiện cần giữ để “Bộ M” mới không viết lại bộ đã mua; giải quyết gửi lại I8 cùng nội dung sau 09:05.
3. Tính hoàn và tiền ròng của nhánh S khi túi được duyệt trả. Hàng nhận về có tự tăng khả dụng không?
4. Xác định kết quả lượng và nghĩa vụ tiền ở nhánh L; giải thích vì sao không cộng tiền hoàn túi của S vào L.
5. Viết ba tiêu chí nghiệm thu cho đổi cấu hình, gửi lại và hai thông báo thu muộn; mỗi tiêu chí phải có kết quả lượng hoặc tiền kiểm chứng được.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

1. M nhận 70.000đ giảm, ròng 630.000đ; N nhận 30.000đ giảm, ròng 270.000đ. Tổng thu 925.000đ. M chia 252.000/252.000/126.000đ cho hai bình và túi, khớp 630.000đ.
2. Lưu bản cấu hình Q8, định mức hai bình 500 ml/một túi, mã biến thể và chào bán Trúc, tên lúc mua, đơn vị bộ và phân bổ thành phần. Gửi lại cùng I8 đọc đúng đơn Q8; không thành bộ mới một bình 750 ml và không giữ thêm nguồn.
3. Hoàn túi 126.000đ; ròng 799.000đ = hai bình 504.000 + N 270.000 + phí 25.000. Nhận túi chỉ là bước nhận/kiểm tra, chưa tự tăng nguồn đủ điều kiện bán.
4. Không khôi phục quyền với bình đã thuộc người khác. Ghi một khoản thực nhận 925.000đ và một nghĩa vụ trả lại 925.000đ theo nhánh không tiếp tục. Không có giao hay nhận trả túi ở L, nên không cộng 126.000đ của S; thông báo thu lặp không thành hai thực thu.
5. Có thể viết: (a) I8 đã chấp nhận Q8, khi danh mục đổi, thì đơn vẫn hai bình 500 ml/một túi với M ròng 630.000đ; (b) cùng I8 gửi lại sau mất phản hồi, thì một đơn, một bộ giữ, không cộng thêm hai bình/một túi; (c) nhánh L đã giải phóng và thực thu muộn được thông báo hai lần, thì một thực thu và một nghĩa vụ trả lại 925.000đ, lượng cam kết phục hồi bằng 0.

</details>

### Bài 4. Hồ sơ bàn giao có phần dư tiền và quyền hoàn đang chờ

Ca độc lập: O44 đã chấp nhận từ I44/Q44 theo chào bán LIEN-03 R8, mã sản phẩm T30, biến thể T30-N. Khách mua 1 hộp “Trà Mộc” gồm 3 lọ đồng nhất, mỗi lọ 100 g, vị nguyên bản; bên bán có mã SELLER-LIEN, tên gian hàng lúc mua Liên. Đơn đã thu đủ; kho W1 giao đủ theo O44. Giá hộp 120.001đ, mã giảm 20.001đ chỉ áp dụng hộp này; phí giao 15.000đ không hoàn. Không có khoản khác.

Chính sách đã chốt cho trả từng lọ và bảo lưu phần tiền các lọ còn giữ. Tiền hàng ròng được chia đến đồng: lấy phần nguyên cho mỗi lọ, rồi giao đồng dư theo thứ tự định danh cố định U1, U2, U3 thuộc O44-L1. Đây là định danh phân bổ nghiệp vụ, không mặc định lọ có số sê-ri vật lý; khi lập hồ sơ phải gán phần lượng trả vào phần quyền còn trống và giữ ánh xạ ấy ổn định. Không cho việc đổi thứ tự hiển thị gán lại tiền.

Sau mua, R9 đổi thành hộp 2 lọ, mỗi lọ 125 g, giá 110.000đ. Gian hàng đổi tên thành Sen nhưng mã SELLER-LIEN không đổi; kho phục vụ hiện tại đổi W1 thành W2. Trong O44, U2 đã hoàn thành công; U1 đã được duyệt trả và có khoản hoàn đang chờ. Nhân viên đề xuất hiển thị lại tên/quy cách theo R9 và mở một hồ sơ mới cho chính phần lượng U1 vì chưa thấy tiền hoàn thành công.

Hãy bàn giao một gói yêu cầu gồm:

1. Bảng dòng O44-L1 đủ tham chiếu, tên/biến thể, đơn vị/quy đổi, bên bán, đơn vị được trả và liên kết phân bổ. Tách nhãn hiện tại khỏi bản lịch sử.
2. Bảng phân bổ U1/U2/U3, tổng thu, tiền đã hoàn, quyền đang chờ và phần còn có thể cấp mới tại thời điểm đề bài. Nêu cả lượng g tương ứng.
3. Quyết định với hai đề xuất của nhân viên và một hồ sơ mới nhắm phần U1; giải thích tại sao đổi kho không đổi bên bán.
4. Kết quả đối soát khi khoản U1 thành công nhưng thông báo đến hai lần. Sau đó tính giới hạn hoàn còn lại nếu U3 được duyệt.
5. Bốn tiêu chí Given–When–Then riêng cho thay quy cách, đổi thứ tự hiển thị, quyền U1 đang chờ và thông báo thành công lặp. Mỗi tiêu chí phải có kết quả có thể kiểm chứng.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

1. Bản lịch sử O44-L1 giữ I44/Q44, LIEN-03 R8, T30/T30-N, “Trà Mộc”, vị nguyên bản, đơn vị hộp, 1 hộp = 3 lọ × 100 g = 300 g, lượng một hộp, SELLER-LIEN/tên Liên và quyền trả từng lọ. Phân bổ U1/U2/U3 gắn đúng dòng và bản chấp nhận; ghi rõ mỗi quyền tương ứng một lọ 100 g. Có thể chú thích gian hàng hiện dùng tên Sen và kho tác nghiệp W2, không thay bản Liên hoặc quy cách R8. Vì R9 là 250 g/hộp, cùng chữ “hộp” không chứng minh tương đương.
2. Tiền hàng ròng = 120.001 − 20.001 = 100.000đ; tổng thu 115.000đ. Chia phần nguyên 33.333đ cho mỗi lọ, còn 1đ gán U1. Do đó U1 = 33.334đ đang chờ, U2 = 33.333đ đã hoàn, U3 = 33.333đ chưa cấp quyền. Tiền thực còn giữ là 115.000 − 33.333 = 81.667đ; không trừ U1 trước khi thành công. Quyền hàng đã hoàn 100 g, đang xử lý 100 g, còn có thể cấp mới 100 g/33.333đ. Tổng phần quyền đã dùng, đã chiếm và chưa dùng vẫn bằng 100.000đ, không phải 115.000đ vì phí không hoàn trong ca.
3. Bác việc dựng lại lịch sử theo R9; chỉ thêm thông tin hiện tại có nhãn. Bác việc cấp lại quyền cho cùng phần U1: cùng hồ sơ thì trả trạng thái hiện tại, hồ sơ khác nhắm phần trùng bị chặn. Trạng thái chưa thành công không chứng minh quyền trống. W1/W2 là bên thực hiện, còn bên bán được chốt theo SELLER-LIEN và chào bán đã nhận.
4. Hai thông báo của cùng khoản U1 chỉ tăng tổng đã hoàn thêm 33.334đ một lần. Tổng hoàn 66.667đ, quyền đang chờ của U1 về 0 sau thành công, thực còn giữ 48.333đ = U3 33.333 + phí 15.000. Quyền có thể cấp cho U3 vẫn 33.333đ, không đổi thành 33.334đ khi sắp lại giao diện. Nếu U3 cũng hoàn thành công thì tổng hoàn hàng 100.000đ, thực còn giữ 15.000đ, không còn quyền hoàn hàng; lượng trả không tự chứng minh đã đủ điều kiện nhập bán.
5. Có thể viết bốn tiêu chí:
   - **Given** O44 đã nhận R8, **When** R9 được công bố, **Then** O44-L1 vẫn 1 hộp/3 lọ/300 g, Liên và tiền ròng 100.000đ; R9 không viết lại dòng.
   - **Given** phân bổ cố định U1/U2/U3, **When** màn hình đổi sắp xếp để U3 đứng đầu, **Then** U1 vẫn 33.334đ, U3 vẫn 33.333đ và tổng vẫn 100.000đ.
   - **Given** U1 đang chiếm 33.334đ, **When** một hồ sơ khác xin đúng phần U1, **Then** không cấp thêm quyền; chỉ U3 còn có thể cấp mới 33.333đ.
   - **Given** U2 đã hoàn 33.333đ, **When** cùng kết quả U1 thành công được gửi hai lần, **Then** tổng hoàn 66.667đ, thực còn giữ 48.333đ và quyền U3 không đổi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lưu `product_id` và liên kết trang hàng vẫn chưa đủ để biết khách đã mua món gì?
2. Tên biến thể hiện tại vẫn là “Xanh”, vậy có thể thay giá trị lịch sử bằng nhãn ấy không? Cần đối chiếu gì?
3. Một giỏ đã có bản mô tả đầy đủ có đồng nghĩa đã chốt ảnh chụp cam kết và đã giữ hàng không?
4. Vì sao 2 hộp × 6 chiếc là một phép quy đổi, còn 540.000đ chia 12 chiếc lại cần thêm chính sách?
5. Trường mô tả “nhà cung cấp” hoặc tên đơn vị thu hộ có tự chứng minh bên bán của dòng không?
6. Một yêu cầu đặt đã nhận nhưng mất phản hồi; danh mục vừa đổi. Khi khách gửi lại cùng khóa nhưng đổi sang quy cách mới, có được trả đơn cũ như thể nội dung giống nhau không?
7. Khi phát hiện tên lịch sử bị nhập sai, vì sao không chỉ sửa thẳng thành tên đúng trên mọi đơn rồi bỏ giá trị cũ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Mã và liên kết là tham chiếu nguồn, không bảo đảm nguồn còn mở được hoặc giữ đúng dữ liệu tại mốc mua. Cần bản tên, lựa chọn biến thể, quy cách và bên bán đã nhận cùng nguồn/phiên bản, để đọc độc lập với danh mục hiện tại.
2. Không thể chỉ so chữ. Cần đối chiếu định danh biến thể trong đúng sản phẩm/chào bán, thuộc tính cấu thành và giá trị đã đồng ý; “Xanh” có thể được dùng lại cho màu hoặc dung tích khác. Nhãn hiện tại chỉ là chú thích nếu khác bản giao dịch.
3. Không. Giỏ mô tả ý định tại một mốc; sự kiện chấp nhận và điều kiện giữ nguồn do chính sách xác định riêng. Với giả định bài học, chỉ kết quả nhận hợp lệ mới chốt bản cam kết và lượng phục vụ, nên một bản giỏ đẹp không chứng minh quyền với món cuối.
4. Quy đổi trả lời phải giao bao nhiêu hàng: 12 chiếc. Chia tiền trả lời quyền tài chính của mỗi phần có thể trả, nên cần biết cho trả lẻ không, các phần có đồng giá không và phân bổ/làm tròn đã chốt ra sao. Không suy quyền hoàn 45.000đ/chiếc chỉ từ đơn vị tồn.
5. Không. Một trường có thể chỉ nhà sản xuất, nhà cung ứng hoặc tên hiển thị; đơn vị thu hộ cũng là vai trò tiền riêng. BA phải xác định đúng định danh chủ thể bán trong chào bán và cam kết của dòng, không đổi tên trường rồi mặc định đã giải quyết nghĩa vụ nhiều bên.
6. Không. Phải so nội dung, không chỉ khóa. Cùng khóa với quy cách mới là xung đột cần xử lý rõ; trả đơn cũ mà không báo khác nội dung làm khách tưởng yêu cầu mới đã được nhận, còn tạo đơn mới ngầm có thể nhân lượng. Cùng khóa và cùng nội dung mới được đọc lại đúng kết quả cũ.
7. Cần phân biệt lỗi trình bày với sửa nội dung cam kết và kiểm tra căn cứ lịch sử. Sửa âm thầm có thể xóa bằng chứng khách từng đồng ý hoặc che một lần thay hàng. Hồ sơ hiệu chỉnh cần giữ giá trị trước/sau, lý do, người thực hiện và phạm vi, để truy vết mà không giả rằng giá trị mới luôn là bản gốc.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ sự kiện chấp nhận, thứ tự hiệu lực phiên bản và căn cứ khách đã đồng ý; kiểm thử thay quy cách ngay trước và sau mốc ấy.
- [ ] Mở lại đơn khi trang sản phẩm bị xóa hoặc không truy cập được vẫn đọc đủ tên, biến thể, cấu hình quan trọng, đơn vị, lượng và bên bán lúc mua.
- [ ] Đối chiếu tất cả trường của một dòng với cùng bản chào bán/báo giá đã được nhận; ca R12/R13 không tạo bản lai.
- [ ] Lưu mã nguồn đúng phạm vi và nhãn lịch sử có nghĩa; kiểm thử hai nhà bán dùng cùng SKU hoặc hai biến thể cùng tên hiển thị.
- [ ] Kiểm tra đơn vị bán, hệ số quy đổi và lượng thực hiện của đơn cũ không thay đổi khi danh mục đổi hộp 6 thành hộp 4.
- [ ] Tách tên gian hàng, định danh bên bán, kho thực hiện và đơn vị thu hộ; đổi kho hoặc tên gian hàng không tự chuyển nghĩa vụ bán.
- [ ] Đọc lại được đơn vị được phép trả, phần lượng/định danh phân bổ và tiền ròng của đúng phiên bản; tổng phần tiền khớp tổng dòng, kể cả có đồng dư.
- [ ] Gửi lại cùng ý định/cùng nội dung chỉ có một kết quả và một tập lượng giữ; cùng khóa/khác nội dung bị nhận diện xung đột.
- [ ] Thử hai khách tranh hàng cuối: chỉ cam kết lượng được giữ hợp lệ; ảnh chụp dự kiến không trở thành bằng chứng đã có hàng.
- [ ] Yêu cầu hoàn đang chờ chiếm đúng phần quyền; yêu cầu khác nhắm trùng không cấp thêm và thông báo thành công lặp không nhân tiền.
- [ ] Đối chiếu riêng từng nhánh trả nguyên hộp, trả lẻ, thay hàng và thu muộn; tổng thu/hoàn và lượng không bị cộng chéo các lịch sử thay thế.
- [ ] Hiệu chỉnh có căn cứ trước/sau và quyền truy cập phù hợp; dữ liệu cá nhân hóa không lộ cho vai trò không cần xem, không chứa bí mật thanh toán.

## Ghi nhớ

Giá trị của ảnh chụp không nằm ở số trường được sao chép mà ở khả năng giải thích cùng một giao dịch qua thời gian. Khi tên, biến thể, đơn vị và bên bán được giữ đúng bản đã chấp nhận, dòng đơn còn có nghĩa sau khi danh mục đổi; khi nối đúng lượng và tiền, bản lịch sử ấy mới dùng được để giao hàng, nhận trả và đối soát mà không nhân cam kết.

## Tài liệu tham khảo

Các tài liệu sau là ví dụ mô hình của nền tảng, không ấn định chính sách bảo lưu quy cách, giữ hàng hoặc hoàn tiền của cửa hàng giả định trong bài. Khi áp dụng thực tế, đối chiếu phiên bản tài liệu và ý nghĩa từng trường; không coi `vendor`, kênh cung ứng hay tên hiển thị là định danh bên bán nếu nghiệp vụ chưa xác nhận.

1. [Shopify Admin GraphQL API: LineItem](https://shopify.dev/docs/api/admin-graphql/latest/objects/LineItem). Tra cứu `title` và `variantTitle` ở lúc tạo đơn, cùng mã, số lượng, phân bổ giảm và liên kết sản phẩm/biến thể. Lưu ý `vendor` được mô tả là tên bên làm ra biến thể, không phải cam kết sẵn về định danh chủ thể bán trên mọi mô hình sàn.
2. [commercetools Carts API: LineItem](https://docs.commercetools.com/api/projects/carts#cartlineitem). Tra cứu `variant` chứa dữ liệu tại lúc thêm vào giỏ, cách cập nhật qua Recalculate, và sự khác biệt với `productSlug` có thể đổi hoặc rỗng khi sản phẩm bị xóa. Nguồn này giúp phân biệt trường có dữ liệu được lưu với liên kết còn phụ thuộc danh mục.
3. [commercetools Orders API: Order và dữ liệu trả hàng](https://docs.commercetools.com/api/projects/orders). Tra cứu quan hệ đơn với `lineItems`, giỏ/báo giá nguồn, dữ liệu giao và `returnInfo`; dùng để đối chiếu cách nối sự kiện phát sinh về đúng đơn/dòng thay vì viết lại mô tả món đã mua.
