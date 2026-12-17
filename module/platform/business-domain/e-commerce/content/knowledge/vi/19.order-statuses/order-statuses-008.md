# Quy định thao tác của khách và nhân viên theo trạng thái thực tế

> **Trọng tâm bài học:** Xác định khách và nhân viên được yêu cầu, phê duyệt hoặc thực hiện thao tác nào trên đúng dòng, phần số lượng, kiện và giao dịch. **Nguyên tắc cốt lõi:** Quyền theo vai trò chỉ là một điều kiện; phải kiểm tra lại phạm vi, bằng chứng và quyền còn lại tại điểm chốt để màn hình cũ hoặc yêu cầu gửi lại không tạo thêm hàng và tiền.

## Mục tiêu học tập

- Phân biệt quyền xem, gửi yêu cầu, phê duyệt và xác nhận thực hiện trên một hành động của đơn hàng.
- Lập ma trận chủ thể–phạm vi–điều kiện cho khách, chăm sóc khách hàng, kho và tài chính.
- Thiết kế hợp đồng thao tác có bản nền, điều kiện chốt, tác động và kết quả lặp, xung đột hoặc chưa rõ.
- Tính phần số lượng và hạn mức tiền còn đủ điều kiện khi hủy, trả hoặc hoàn từng phần.
- Viết tiêu chí nghiệm thu cho màn hình cũ, quyền ngoài nhiệm vụ và cạnh tranh giữa thay đổi cam kết với bàn giao.

## 1. Một nút thao tác không chỉ phụ thuộc vào nhãn trạng thái

Khách thấy nút “Hủy đơn”, bấm vào và nhận thông báo thành công. Cùng lúc, kho đã bàn giao một kiện cho đơn vị vận chuyển. Nếu hệ thống chỉ kiểm tra `đơn = đã xác nhận` trên màn hình đã mở từ trước, kết quả có thể là vừa giao hàng vừa hoàn tiền cho cùng một sản phẩm. Ngược lại, nếu ẩn mọi thao tác khi đầu đơn chuyển sang “đang giao”, khách lại không thể hủy phần hàng khác vẫn chưa được chuẩn bị.

Bài toán không phải là vẽ một danh sách nút cho từng nhãn. Cần xác định **ai được yêu cầu việc gì, trên phần nào của đơn, với điều kiện nào tại thời điểm quyết định, và kết quả nào mới được công nhận là đã thực hiện**.

Trong bài này, “trạng thái thực tế” là trạng thái nghiệp vụ có bằng chứng được hệ thống kiểm tra tại lúc chốt quyết định. Nó không đồng nghĩa với một nhãn tổng đơn, một giá trị người dùng tự chọn hoặc ảnh chụp màn hình cũ. Khi bằng chứng giữa các bên chưa thống nhất, trạng thái có thể là “cần xác minh”; không được tự suy ra kết quả thuận tiện nhất.

Phạm vi bài học là quyền thao tác trong vòng đời đơn thương mại điện tử: thanh toán, thay đổi cam kết, giữ hàng, thực hiện từng phần, hủy, trả và hoàn. Các chính sách dưới đây là mô hình để đặc tả. Cửa hàng phải công bố và cấu hình chính sách phù hợp sản phẩm, kênh bán và thỏa thuận với khách; không coi một lựa chọn trong ví dụ là quy định áp dụng cho mọi doanh nghiệp.

## 2. Tách bốn thứ thường bị gọi chung là “được thao tác”

### 2.1. Được thấy, được yêu cầu, được phê duyệt và được thực hiện

| Lớp | Câu hỏi cần trả lời | Ví dụ | Điều không được suy ra |
| :--- | :--- | :--- | :--- |
| Hiển thị | Người này được nhìn thông tin hoặc nút nào? | Khách thấy phần hàng còn có thể yêu cầu hủy | Thấy nút không có nghĩa điều kiện vẫn đúng khi bấm |
| Gửi yêu cầu | Có được đề nghị một thay đổi không? | Khách gửi yêu cầu đổi địa chỉ của kiện chưa bàn giao | Tiếp nhận không đồng nghĩa đã đổi địa chỉ với hãng vận chuyển |
| Phê duyệt | Ai có quyền chấp thuận, trong giới hạn nào? | Chăm sóc khách hàng chấp thuận hủy một phần theo chính sách | Chấp thuận hủy không chứng minh tiền đã hoàn |
| Thực hiện và xác nhận | Đối tượng nào đã thực sự thay đổi, dựa trên bằng chứng nào? | Kho giải phóng lượng giữ; cổng thanh toán xác nhận hoàn thành công | Một kết quả thành công không thay thế mọi bước còn lại |

Một màn hình có thể cho khách gửi yêu cầu trả hàng khi chưa đủ điều kiện hoàn ngay. Yêu cầu đó chỉ mở hồ sơ xem xét, không tự tăng tồn bán, không tự ghi nhận hàng đã nhận và không tự tạo giao dịch hoàn thành công.

### 2.2. Tách danh tính thao tác khỏi nguồn sự thật

Nhân viên kho có quyền xác nhận đóng gói theo nhiệm vụ được giao. Điều đó không cho họ quyền xác nhận cổng thanh toán đã thu tiền. Nhân viên tài chính có thể đối chiếu một khoản thu, nhưng không được tự đặt trạng thái “đã giao” để ép đơn đóng.

Một sự kiện từ đối tác cũng không phải mệnh lệnh áp dụng vô điều kiện. Cần kiểm tra đúng đối tác, tài khoản, đơn/kiện/giao dịch, tính trùng lặp và quan hệ với bằng chứng đã có. “Hệ thống gửi tới” là nguồn nhập, không mặc nhiên là bằng chứng đúng đối tượng.

### 2.3. Tách quyền thao tác khỏi quyền truy cập dữ liệu

Khách có quyền yêu cầu hủy dòng của mình không có nghĩa được nhìn thông tin nội bộ của kho. Nhân viên có quyền xử lý một kiện không có nghĩa được xem mọi đơn của mọi người bán. Một vai trò phải đi kèm phạm vi cửa hàng, đơn, kho, dòng hoặc giao dịch và mục đích sử dụng.

Đường dẫn khó đoán, số điện thoại đúng định dạng hay biết mã đơn không tự chứng minh quyền thao tác. Với khách không đăng nhập, nghiệp vụ cần cơ chế xác minh phù hợp trước khi cho xem dữ liệu hoặc thay đổi đơn. Không dùng một bước xác minh yếu hơn để đổi người nhận tiền, đổi chủ đơn hoặc lộ toàn bộ lịch sử liên hệ.

## 3. Mô hình ra quyết định theo đúng phạm vi

### 3.1. Công thức nghiệp vụ cho một hành động

Có thể viết điều kiện tổng quát như sau:

```text
Được chốt hành động khi đồng thời thỏa:
  Chủ thể đã được xác minh
  + Có quyền đối với đúng đơn và đúng phần việc
  + Hành động phù hợp chính sách có hiệu lực
  + Trạng thái và bằng chứng hiện tại cho phép
  + Phần số lượng / số tiền còn đủ điều kiện
  + Phiên bản đầu vào chưa bị thay thế bởi quyết định xung đột
  + Yêu cầu chưa tạo tác động nghiệp vụ trước đó
```

Đây là các điều kiện đồng thời, không phải điểm số. Có vai trò cao không bù được thiếu quyền sở hữu đơn; còn dư tiền đã thu không thay được quyền hoàn; có tồn trong kho không thay được sự chấp nhận thay đổi của khách.

### 3.2. Hạt dữ liệu của quyền thao tác

| Hành động | Phạm vi nên xác định | Vì sao không chỉ dùng mã đơn |
| :--- | :--- | :--- |
| Thanh toán | Phiên bản nghĩa vụ, khoản phải trả, lần thử/giao dịch | Gửi lại không được thu lần hai; tổng nghĩa vụ có thể đã thay đổi |
| Hủy | Dòng và phần số lượng còn hủy được | Một dòng có thể chia qua kiện đã giao và kiện chưa giao |
| Đổi địa chỉ | Nhóm giao, phiên bản địa chỉ, lượng liên quan | Một kiện đã bàn giao không cùng khả năng thay đổi với kiện còn lại |
| Xác nhận đóng gói | Nhiệm vụ kho và lượng được phân công | Hai nhân viên không được cùng xuất một phần số lượng |
| Bàn giao | Kiện, các dòng phân bổ và bằng chứng giao nhận | Bàn giao một kiện không kết luận toàn đơn đã giao |
| Yêu cầu trả | Lượng đã giao còn quyền trả theo nguồn giao | Không cấp quyền trả vượt lượng nhận hoặc lượng đã dùng quyền |
| Hoàn tiền | Nghĩa vụ hoàn, khoản thu nguồn, lượng/thành phần tiền | Một khoản hoàn không chỉ là số tiền nhập tại đầu đơn |
| Kết thúc hồ sơ | Đúng hồ sơ và các nghĩa vụ thuộc phạm vi đó | Đóng cam kết bán không xóa hồ sơ hậu mãi đang mở |

Trong đặc tả, “hủy 1 sản phẩm của dòng A” còn thiếu nếu dòng A có ba đơn vị nằm ở hai kiện với tình trạng khác nhau. Cần quy tắc chọn phần số lượng: khách chọn kiện, hệ thống phân bổ từ phần chưa bàn giao hoặc nhân viên chọn theo bằng chứng cụ thể. Cách chọn phải nhất quán và truy vết được.

### 3.3. Bốn trục trạng thái cần đọc cùng nhau

1. **Thương mại:** cửa hàng đã ghi nhận hay đã chấp nhận cam kết; phần nào được hủy hợp lệ; phiên bản nào đang có hiệu lực.
2. **Thanh toán:** còn phải trả, đang chờ xác định, đã thu; nghĩa vụ hoàn nào đã duyệt, đang xử lý hoặc đã hoàn thành công.
3. **Thực hiện:** lượng giữ, chuẩn bị, bàn giao, giao thành công và ngoại lệ theo dòng/kiện.
4. **Hậu mãi:** quyền mở yêu cầu, lượng đã dành cho hồ sơ trả, nhận hàng, kết quả kiểm tra và nghĩa vụ còn mở.

Không nhất thiết hiển thị bốn nhãn kỹ thuật cho khách. Tuy nhiên, quyết định phải có đủ căn cứ tương ứng. Nhãn “Đã hoàn tất” có thể ngăn sửa đơn gốc nhưng vẫn cho mở yêu cầu trả trong thời hạn chính sách.

### 3.4. Luồng kiểm tra trước khi công nhận kết quả

```mermaid
flowchart TD
    A["Nhận thao tác và phạm vi được yêu cầu"] --> B{"Đã xác minh chủ thể và quyền với đối tượng?"}
    B -- "Không" --> X["Từ chối an toàn, không lộ dữ liệu"]
    B -- "Có" --> C{"Cùng định danh đã có kết quả?"}
    C -- "Cùng nội dung" --> R["Trả kết quả và tiến độ cũ, không tạo tác động mới"]
    C -- "Khác nội dung" --> F["Báo xung đột, không ghi đè ý định"]
    C -- "Chưa có" --> D["Đọc bằng chứng, bản nền và quyền còn lại"]
    D --> E{"Đủ điều kiện tại điểm chốt?"}
    E -- "Không" --> N["Nêu điều kiện thiếu và lựa chọn còn áp dụng"]
    E -- "Có" --> G["Chốt một quyết định đúng phạm vi và giữ bằng chứng"]
    G --> H["Theo dõi thực hiện, tiền và phản hồi riêng"]
```

Luồng này áp dụng sau khi xác minh quyền với đối tượng, kể cả khi tra kết quả cũ; người biết một định danh yêu cầu không được xem đơn của người khác. Bước chốt phải ngăn quyết định cạnh tranh dùng cùng phần quyền, không phải chỉ kiểm tra một lần rồi chờ vô hạn trước khi ghi. Nếu tác động ngoài hệ thống chưa rõ kết quả, giữ trạng thái theo dõi ở bước cuối thay vì quay lại tạo quyết định mới.

## 4. Lập ma trận hành động cho khách mua

### 4.1. Ma trận theo trạng thái và điều kiện thực tế

Bảng dưới là một chính sách minh họa. Từ “cho phép” nghĩa là có thể chốt hành động sau kiểm tra, không phải bỏ qua xác minh hoặc xử lý cạnh tranh.

| Thao tác của khách | Điều kiện để cung cấp | Kiểm tra lại khi chốt | Kết quả không được hứa quá mức |
| :--- | :--- | :--- | :--- |
| Xem đơn và chứng từ liên quan | Đã xác minh quan hệ với đơn | Quyền truy cập từng trường và chứng từ | Không lộ ghi chú nội bộ hoặc đơn khác |
| Thanh toán khoản còn thiếu | Có nghĩa vụ phải trả còn hiệu lực, phương thức được hỗ trợ | Khoản phải trả hiện tại; lần thử đang chờ; khả năng tiếp tục cam kết | Không ghi đã trả chỉ vì quay lại từ trang thanh toán |
| Gửi lại yêu cầu đặt hàng | Có định danh của ý định đặt trước đó | Cùng định danh và cùng nội dung trả kết quả cũ; khác nội dung là xung đột hoặc ý định mới | Không tạo thêm đơn, giữ tồn hoặc thu tiền chỉ vì gửi lại |
| Hủy phần chưa thực hiện | Chính sách cho phép và còn lượng có thể hủy | Quyền theo dòng/nhóm; lượng vừa bàn giao; quyết định hủy đang tồn tại | Không ghi “đã hoàn tiền” ngay sau chấp thuận hủy |
| Đề nghị đổi địa chỉ | Còn nhóm giao có khả năng đổi theo quy trình | Bản nền địa chỉ, khả năng phục vụ, mốc khóa, phí và chấp thuận cần thiết | Không nói kiện đã đổi hướng khi mới nhận đề nghị |
| Thay số lượng hoặc biến thể | Có luồng sửa cam kết được hỗ trợ | Giá, ưu đãi, tồn, phí và phiên bản xác nhận lại | Không sửa trực tiếp đơn cũ rồi giữ nguyên mọi tổng theo suy đoán |
| Theo dõi giao hàng | Có kiện hoặc lịch sử thực hiện thuộc đơn | Nguồn và thời điểm cập nhật, quyền xem địa chỉ/liên hệ | Không biến thông tin dự kiến thành xác nhận đã giao |
| Yêu cầu trả hàng | Có lượng đã giao còn quyền theo chính sách | Thời hạn, loại hàng, lượng đã trả/đang dành, nguồn giao | Không tự ghi đã nhận hàng trả hoặc đã hoàn |
| Rút yêu cầu trả | Hồ sơ đang ở cửa cho phép rút | Chưa phát sinh tác động không thể rút theo quy trình | Không xóa bằng chứng nhận hàng hoặc hoàn đã thực hiện |
| Mua lại | Sản phẩm hiện tại còn mua được | Báo giá và tồn hiện tại trong một giỏ/đơn mới | Không dùng giá cũ như lời cam kết cho lần mua mới |

### 4.2. Nút ẩn, nút khóa và hành động thay thế

Có ba cách giao tiếp khác nhau:

- **Ẩn:** phù hợp khi người xem không có quyền hoặc chức năng hoàn toàn không áp dụng; vẫn cần kiểm soát ở nơi xử lý yêu cầu, không chỉ ở màn hình.
- **Khóa kèm lý do:** phù hợp khi người dùng có quyền nhưng chưa đủ điều kiện, chẳng hạn khoản thanh toán trước đang chờ kết quả.
- **Thay bằng yêu cầu hỗ trợ:** phù hợp khi không thể tự thực hiện nhưng có quy trình xem xét, chẳng hạn đề nghị đổi địa chỉ của kiện đã bàn giao.

Không cung cấp “liên hệ hỗ trợ để chắc chắn hủy được” khi vận hành cũng không có quyền hủy phần đã đi. Thông điệp đúng là có thể kiểm tra khả năng chặn giao hoặc hướng dẫn luồng trả theo chính sách, chưa cam kết kết quả.

### 4.3. Phản hồi khi màn hình đã cũ

Khách mở trang khi còn một sản phẩm chưa bàn giao. Sau đó kho hoàn tất bàn giao trước lúc khách bấm hủy. Hệ thống cần trả một kết quả có nghĩa:

> Phần hàng này vừa được bàn giao nên không còn đủ điều kiện hủy trước giao. Yêu cầu hủy chưa được chấp thuận. Bạn có thể xem kiện đang giao và các lựa chọn hỗ trợ áp dụng.

Tránh thông báo chung “Có lỗi, hãy thử lại” vì khách có thể gửi lại nhiều lần. Cũng không nên trả “Hủy thành công” rồi âm thầm tạo hồ sơ trả, bởi hai lựa chọn có thể khác phí, thời gian và nghĩa vụ của khách.

## 5. Quyền thao tác của nhân viên phải gắn với nhiệm vụ

### 5.1. Phân vai theo trách nhiệm nghiệp vụ

| Vai trò minh họa | Việc có thể được giao | Giới hạn cần ghi rõ | Không được dùng làm đường tắt |
| :--- | :--- | :--- | :--- |
| Chăm sóc khách hàng | Tiếp nhận, xác minh, giải thích; chấp thuận thay đổi trong hạn mức | Đơn/cửa hàng được phân công, chính sách, mức bồi hoàn nếu có | Tự xác nhận tiền đã về hoặc hàng đã nhận |
| Nhân viên kho | Giữ, lấy, đóng gói, bàn giao, nhận trả và phân loại theo nhiệm vụ | Kho, kiện, lượng, mốc khóa và bằng chứng thực hiện | Sửa giá hoặc tự hoàn tiền để đóng hồ sơ |
| Điều phối giao nhận | Xử lý khả năng giao/đổi hướng và sự cố với đối tác | Kiện, vùng phục vụ, thỏa thuận và xác nhận đối tác | Coi gửi yêu cầu cho hãng là hãng đã đồng ý |
| Tài chính/đối soát | Kiểm tra thu, duyệt/thực hiện hoàn theo phân quyền | Nguồn thu, nghĩa vụ, hạn mức, bằng chứng giao dịch | Tạo khoản hoàn không có căn cứ chỉ vì còn dư tiền đã thu |
| Quản lý | Xét ngoại lệ trong thẩm quyền được định nghĩa | Loại ngoại lệ, hạn mức, lý do, quy tắc kiểm tra chéo | Bỏ qua bảo toàn tiền/lượng hoặc sửa xóa lịch sử |
| Quản trị hệ thống | Quản lý cấu hình và quyền theo quy trình | Không đồng nhất quyền cấu hình với quyền quyết định mọi nghiệp vụ | Nút “ép hoàn tất” làm giả bằng chứng thực hiện |

Tên vai trò chỉ là ví dụ. Một cửa hàng nhỏ có thể để một người kiêm nhiều vai, nhưng vẫn phải phân biệt **người đó đang thực hiện quyền nào, cho đối tượng nào và dựa vào căn cứ nào**. Nếu cần kiểm tra chéo, một người giữ hai vai cũng không được tự biến thành hai người phê duyệt độc lập.

### 5.2. Không cấp quyền bằng cách cho sửa trường trạng thái

Thay vì yêu cầu “nhân viên được sửa `payment_status`”, hãy mô tả hành động có nghĩa:

- Ghi nhận bằng chứng một khoản thu chuyển khoản đã được xác minh.
- Liên kết bằng chứng với khoản phải trả và đối chiếu sai lệch.
- Chấp thuận một nghĩa vụ hoàn theo dòng và căn cứ giá gốc.
- Gửi lệnh hoàn trên nguồn thu đủ điều kiện.
- Cập nhật kết quả giao dịch sau khi có xác nhận hợp lệ.

Mỗi hành động có điều kiện và hậu quả khác nhau. Một ô chọn trạng thái tự do không thể hiện được những ranh giới đó, rất dễ làm mất số tiền, chứng từ và trách nhiệm.

### 5.3. Thao tác thay mặt khách

Nhân viên nhập hộ yêu cầu qua điện thoại phải lưu cả người yêu cầu thực tế và người nhập. Nếu thay đổi cần sự đồng ý của khách, cần bằng chứng tương ứng với đúng phạm vi: phần hàng nào, địa chỉ nào, phí nào, cam kết giao nào.

Một ghi chú “khách đồng ý” không đủ nếu không xác định khách đồng ý điều gì. Không lấy đồng ý đổi địa chỉ để tự đổi sản phẩm, thu thêm phí hoặc thay người nhận tiền hoàn. Nếu không lấy được xác nhận cần thiết thì giữ yêu cầu ở trạng thái chờ, không giả thành đã chấp nhận.

## 6. Hợp đồng nghiệp vụ cho từng thao tác

### 6.1. Các trường cần đặc tả

Một đặc tả hành động nên trả lời đủ các phần sau:

| Thành phần | Nội dung cần chốt | Ví dụ với hủy một phần |
| :--- | :--- | :--- |
| Tên và mục đích | Kết quả nghiệp vụ muốn tạo | Chấm dứt nghĩa vụ giao 1 A chưa bàn giao |
| Chủ thể và phạm vi | Người yêu cầu, người quyết định, đơn/dòng/nhóm | Khách của O-808, dòng A, phần phân bổ G2 |
| Đầu vào | Số lượng, lý do, phiên bản, định danh yêu cầu | 1 A; phiên bản v1; yêu cầu C-808 |
| Tiền điều kiện | Những điều phải đúng trước quyết định | Còn 1 A hủy được và không có quyết định xung đột |
| Điều kiện chốt | Những điều phải kiểm tra lại cùng quyết định | Bàn giao chưa thắng; quyền hủy chưa dùng |
| Tác động được chấp nhận | Thay đổi cam kết, lượng, tiền và công việc | Hủy 1; giải phóng lượng giữ phù hợp; phát sinh quyền hoàn 270.000 |
| Tác động chưa kết luận | Việc còn chờ bằng chứng khác | Khoản hoàn chưa được xác nhận thành công |
| Gửi lại và xung đột | Kết quả khi lặp hoặc dùng bản nền cũ | Cùng C-808 trả lại quyết định cũ; không hủy thêm |
| Phản hồi và bằng chứng | Nội dung trả khách và dữ liệu truy vết | Mã quyết định, phạm vi, số tiền dự kiến hoàn, tiến độ hoàn riêng |
| Xử lý thất bại | Phần nào giữ nguyên, phần nào phải đối soát | Không hứa đã hủy nếu chưa chốt; không tạo nghĩa vụ thứ hai để thử lại |

### 6.2. Kết quả nên phân biệt được

Không gộp mọi trường hợp thành thành công/thất bại kỹ thuật. Có thể dùng các kết quả nghiệp vụ:

1. **Đã chấp nhận và có hiệu lực:** quyết định đã tạo đúng tác động thuộc thẩm quyền.
2. **Đã tiếp nhận, đang xử lý:** yêu cầu được ghi nhận nhưng còn chờ phê duyệt hoặc đối tác.
3. **Đã có kết quả trước đó:** yêu cầu lặp được trả về cùng kết quả, không phát sinh tác động mới.
4. **Không còn đủ điều kiện:** trạng thái hiện tại không cho hành động đó; nêu lựa chọn còn áp dụng.
5. **Xung đột phiên bản hoặc nội dung:** dữ liệu dựa trên cam kết đã cũ hoặc cùng định danh nhưng khác ý định.
6. **Chưa rõ kết quả:** có thể đã gửi ra ngoài nhưng chưa xác minh được; cần theo dõi/đối soát, không mặc định chưa thực hiện.
7. **Không có quyền:** không tiết lộ dữ liệu ngoài phạm vi, kể cả trong thông báo lỗi.

Đặc tả phải nêu kết quả nào cho phép người dùng thử lại với cùng định danh, kết quả nào cần đọc lại đơn hoặc bắt đầu một yêu cầu mới. Không tự cấp một ý định mới sau mỗi lần mất kết nối.

## 7. Kiểm soát phần số lượng, tiền và quyền lợi

### 7.1. Hủy không vượt phần còn hủy được

Với một dòng, không lấy `số đặt − số giao thành công` làm lượng hủy được. Phần đã bàn giao nhưng chưa giao thành công cũng có thể đã qua cửa hủy trước giao. Phần đang có yêu cầu khác được chốt cũng không được tính lại như chưa dùng quyền.

Một mô hình phù hợp là chia lượng đã chấp nhận thành các phần không chồng lấn theo cửa thực hiện. Từ đó chọn đúng tập đủ điều kiện cho hành động. Nếu chính sách cho dừng xử lý một phần đã lấy hàng nhưng chưa bàn giao, đặc tả phải có bước thu hồi nhiệm vụ/nhãn và xác nhận kho, không chỉ đổi nhãn dòng.

Khi hủy được chấp thuận, giải phóng lượng giữ đúng phần. Không tăng tồn bán hai lần khi kho hủy nhiệm vụ sau đó gửi thêm thông báo giải phóng. Giữ lịch sử lượng đã đặt, lượng hủy và lượng còn thực hiện để giải thích lại đơn.

### 7.2. Trả hàng không vượt quyền còn lại

Lượng có thể mở hồ sơ trả phải xét lượng đã giao có đủ điều kiện, lượng đã được nhận trả và lượng đang dành cho các hồ sơ chưa kết thúc. Nếu khách gửi hai yêu cầu đồng thời cho cùng một đơn vị hàng, chỉ một quyền có thể được dành hợp lệ.

Cần tách:

- Được gửi yêu cầu trả.
- Được chấp thuận cho gửi hàng về.
- Hàng đã về thực tế.
- Hàng đủ điều kiện hoàn theo chính sách.
- Hàng được nhập bán lại hay phải cách ly.
- Tiền đã hoàn thành công.

Các cửa này có thể có nhánh ngoại lệ được công bố, chẳng hạn hoàn không yêu cầu gửi hàng. Ngoại lệ phải có quyết định riêng, không giả thành “đã nhận hàng” để đi qua luồng thường.

### 7.3. Hoàn tiền chịu hai nhóm giới hạn

Một khoản hoàn chỉ được thực hiện khi vừa có **nghĩa vụ hoàn hợp lệ còn chưa được đáp ứng** vừa có **nguồn thu thành công còn đủ khả năng hoàn**, cùng điều kiện phương thức tương ứng.

```text
Số có thể gửi hoàn mới theo nguồn
  = Số đã thu thành công của nguồn
    − Số hoàn thành công
    − Số đang dành cho các lệnh hoàn chưa có kết quả cuối

Số có thể dùng của một nghĩa vụ hoàn
  = Số được duyệt theo nghĩa vụ
    − Số đã đáp ứng
    − Số đang được thực hiện để đáp ứng nghĩa vụ đó
```

Một lần hoàn thất bại cuối cùng có thể mở lại phần chưa được đáp ứng theo quy trình. Nhưng một kết quả “chưa rõ” không được coi là thất bại cuối cùng để tạo lệnh độc lập khác. Nhận thông báo thành công lặp không làm tăng tổng hoàn.

Giá trị hủy/trả cần dùng đúng giá, phân bổ ưu đãi và chính sách của cam kết liên quan. Không tự dùng giá hiện tại. Nếu có chính sách thu hồi quà hoặc ưu đãi khi trả một phần, phải tính và giải thích từ dữ kiện đã chốt; không áp một khoản trừ bất ngờ chỉ vì nhân viên chọn “hoàn ít hơn”.

## 8. Thao tác đồng thời và thông tin đến muộn

### 8.1. Hủy cạnh tranh với bàn giao

Cùng một phần số lượng không được có hai quyết định hiệu lực mâu thuẫn. Luồng cần có điểm chốt mà tại đó xác định hành động nào thắng theo bằng chứng và thứ tự nghiệp vụ được thiết kế.

| Kết quả chốt | Quyền hủy trước giao | Việc kho được làm | Cách nói với khách |
| :--- | :--- | :--- | :--- |
| Hủy đã có hiệu lực trước | Không hủy lại; giữ quyết định cũ | Không bàn giao phần đã hủy; thu hồi công việc/nhãn theo quy trình | Đã hủy đúng phần; hoàn theo tiến độ riêng |
| Bàn giao đã có hiệu lực trước | Không còn ở luồng hủy trước giao | Tiếp tục xử lý kiện và bằng chứng | Chưa hủy; giải thích trạng thái mới và lựa chọn còn lại |
| Bằng chứng mâu thuẫn hoặc chưa đủ | Không tạo thêm quyết định tài chính độc lập | Cô lập ngoại lệ và xác minh trách nhiệm | Đang xác minh; không hứa hàng đã dừng hoặc tiền đã hoàn |

Nếu kiện thực tế vẫn rời kho sau quyết định hủy, đó là ngoại lệ vận hành cần xử lý, không phải lý do xóa quyết định hoặc chỉnh số liệu để cả hai trông hợp lệ. Hồ sơ cần giữ bằng chứng, người xử lý và phương án giải quyết khách hàng.

### 8.2. Hai người cùng sửa đơn

Một nhân viên đổi địa chỉ G2 từ phiên bản v3 trong khi người khác đã thay đổi phạm vi G2 ở v4. Không được ghi đè toàn bộ đơn bằng biểu mẫu v3. Hệ thống phải so sánh đúng phần bị ảnh hưởng, yêu cầu đọc lại hoặc tái kiểm tra và xác nhận khi có khác biệt làm đổi cam kết.

Không phải mọi thay đổi đều phải chặn nhau. Một ghi chú nội bộ mới có thể không xung đột với yêu cầu hủy. BA cần chỉ ra **loại thay đổi nào làm mất hiệu lực căn cứ của hành động**, thay vì một quy tắc chung khiến mọi thao tác nhỏ đều thất bại hoặc mọi thao tác đều ghi đè.

### 8.3. Thu tiền đến sau khi mất quyền giữ sản phẩm cuối

Giả định cửa hàng chỉ bán một sản phẩm cuối, không cho nhận đơn thiếu hàng. Khách A mất quyền giữ và đơn không được tiếp tục; sau đó một khoản thu của A mới được xác minh thành công. Khoản thu đó không tự phục hồi quyền giữ hoặc lấy hàng đã dành hợp lệ cho khách B.

Các thao tác phù hợp có thể là khóa tiếp tục thanh toán, ghi nhận tiền đến muộn theo đúng nguồn, mở nghĩa vụ xử lý tiền và hoàn theo phương án được duyệt. Nếu muốn đề nghị sản phẩm thay thế hoặc chờ hàng, cần một sự chấp nhận mới rõ ràng; không âm thầm biến tiền đã thu thành đồng ý mua sản phẩm khác.

## 9. Ví dụ hoàn chỉnh: cùng một đơn nhưng mỗi phần có quyền thao tác khác nhau

### 9.1. Dữ kiện và chính sách giả định

Đơn `O-808` đã được cửa hàng chấp nhận và thu trước thành công. Không có thuế hoặc khoản phí nào khác ngoài bảng dưới. Giá đã gồm các cấu phần cần dùng trong ca.

| Dòng | Số lượng | Đơn giá trước giảm | Thành tiền trước giảm | Giảm đã phân bổ | Giá trị thực trả |
| :--- | ---: | ---: | ---: | ---: | ---: |
| A — Áo | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| B — Bình | 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng hàng | 3 | Không áp dụng | 800.000 | 80.000 | 720.000 |
| Phí giao toàn đơn | Không áp dụng | Không áp dụng | 30.000 | 0 | 30.000 |
| Tổng phải trả/đã thu | Không áp dụng | Không áp dụng | Không áp dụng | Không áp dụng | 750.000 |

Mỗi áo A có giá thực trả 270.000 đồng. Phân bổ thực hiện:

- `G1`: 1 A, đã giao thành công cho khách.
- `G2`: 1 A và 1 B, chưa bàn giao, đang có lượng giữ hợp lệ.
- Một khoản thu `PAY-808` thành công 750.000 đồng, chưa có hoàn.

Chính sách ca:

1. Khách có thể hủy phần chưa bàn giao; việc chốt phải kiểm tra lại tình trạng kho và không có quyết định xung đột.
2. Khi hủy/trả, giữ nguyên phân bổ ưu đãi của các đơn vị; không xét lại ngưỡng ưu đãi hoặc thu hồi giảm trên phần giữ.
3. Phí giao 30.000 đồng không thay đổi do tách kiện và không hoàn trong các nhánh hủy/trả của ca này.
4. Đổi địa chỉ chỉ áp dụng cho nhóm chưa bàn giao, có khả năng phục vụ và được xác nhận đúng phạm vi; không có phụ phí trong ca.
5. Phần đã giao có thể mở hồ sơ trả nếu còn trong thời hạn, đúng loại hàng và chưa dùng quyền. Nhận trả, kiểm tra và hoàn là các bước riêng.
6. Hoàn qua nguồn thu gốc, dùng giá trị thực trả của phần được duyệt; không đổi người nhận tiền bằng ghi chú.

### 9.2. Những thao tác hiện có

| Chủ thể và yêu cầu | Được xử lý thế nào? | Căn cứ và giới hạn |
| :--- | :--- | :--- |
| Khách muốn hủy toàn đơn | Không chấp thuận “hủy cả ba sản phẩm” trong luồng hủy trước giao | G1 đã giao; có thể chọn phần G2 còn đủ điều kiện, phần G1 đi luồng hậu mãi |
| Khách hủy 1 A ở G2 | Có thể chốt nếu kho chưa bàn giao phần đó | Ghi rõ dòng A, lượng 1, phân bổ G2; không tác động A đã giao ở G1 |
| Khách đổi địa chỉ toàn đơn | Không sửa lịch sử G1 | Có thể đề nghị đổi G2 theo điều kiện ca; G1 giữ địa chỉ và bằng chứng đã giao |
| Khách thanh toán lại vì thấy “đã xác nhận” | Không tạo một khoản thu mới | Đơn đã thu đủ, không có nghĩa vụ mới; phải đối chiếu tiền trước khi cho trả thêm |
| Kho bấm hoàn thành toàn đơn | Không cho khi G2 còn phải thực hiện | Nhân viên chỉ xác nhận công việc/kiện có bằng chứng, không tự chọn nhãn đầu đơn |
| Chăm sóc khách hàng ghi “hoàn tiền A” | Chỉ là đề nghị/ghi chú nếu chưa có quyết định đúng quyền | Cần nghĩa vụ hoàn và giao dịch liên kết, không biến văn bản thành tiền đã hoàn |

### 9.3. Chốt hủy 1 A chưa bàn giao

Khách gửi `C-808` yêu cầu hủy 1 A thuộc G2 trên phiên bản v1. Tại điểm chốt, kho chưa bàn giao phần này; quyền hủy chưa được dùng. Quyết định `D-C808` có hiệu lực:

- Lượng A gốc vẫn là 2; lượng hủy lũy kế là 1; phạm vi cam kết không hủy còn 1 A và 1 B, trong đó A đã giao và chỉ B còn phải giao.
- G1 giữ nguyên 1 A đã giao; G2 chỉ còn 1 B phải giao.
- Giải phóng phần giữ của A ở G2 đúng một lần; không giải phóng B hoặc A của G1.
- Giá trị hủy là 270.000 đồng. Nghĩa vụ còn lại của cam kết là 480.000 đồng, gồm A 270.000 + B 180.000 + phí 30.000.
- Tạo nghĩa vụ hoàn `RO-C808` trị giá 270.000 đồng liên kết quyết định hủy và `PAY-808`.

Ngay sau quyết định nhưng trước khi hoàn thành công, phải thể hiện **đã thu 750.000, có nghĩa vụ hoàn 270.000**, không được sửa lịch sử thu thành 480.000. Nếu lệnh hoàn đang chờ, số tiền đang dành là 270.000; khách chưa được báo đã nhận tiền.

Khách mất mạng và gửi lại `C-808` cùng nội dung. Hệ thống trả `D-C808` và tiến độ hiện tại. Không tạo hủy thứ hai, không giải phóng tồn thêm, không tạo nghĩa vụ hoàn thứ hai. Nếu cùng mã `C-808` nhưng đổi thành hủy cả B, đó là nội dung khác; không được tự coi là lần gửi lại hợp lệ.

Sau khi giao dịch hoàn `RF-C808` được xác nhận thành công 270.000 đồng, thu ròng là 480.000 đồng. Đây là tổng tiền thực tế còn giữ ở thời điểm đó, không phải sửa lại giá trị khoản thu gốc.

### 9.4. Đổi địa chỉ cho phần còn giao và trả phần đã nhận

Khách đề nghị đổi địa chỉ nhận B của G2. Nhân viên kiểm tra G2 chưa bàn giao, vùng mới phục vụ được, không đổi phí và khách xác nhận đúng địa chỉ. Yêu cầu `A-808` được chấp thuận cho G2 theo phiên bản mới. Phải cập nhật nhiệm vụ/nhãn và có bằng chứng sử dụng phiên bản mới trước khi thông báo đã áp dụng.

Địa chỉ trên lịch sử G1 không đổi. Sửa sổ địa chỉ của khách sau đó cũng không tự sửa hai bản chụp giao này.

Khách đồng thời mở yêu cầu trả áo A đã giao ở G1. Hồ sơ `R-808` được chấp thuận cho gửi trả 1 A; lúc này chưa thể khẳng định kho đã nhận hoặc khách đã được hoàn. Sau khi nhận đúng hàng và quyết định kiểm tra cho hoàn theo chính sách, nghĩa vụ `RO-R808` là 270.000 đồng. Kho phân loại khả năng bán lại riêng, không lấy “được hoàn” thay cho “bán lại được”.

Giả sử `RF-R808` hoàn thành công 270.000 đồng và B được giao xong. Đối chiếu cuối:

```text
Đã thu thành công                         750.000
Hoàn do hủy A chưa giao                   270.000
Hoàn do trả A đã giao                     270.000
Tổng hoàn thành công                     540.000
Thu ròng                                 210.000
Giá trị B khách giữ                       180.000
Phí giao không hoàn                        30.000
Giá trị B + phí                           210.000
```

Lượng gốc là 2 A và 1 B. A có 1 hủy chưa giao, 1 đã giao rồi nhận trả; B đã giao và khách giữ. Không đổi lượng A đã giao thành 0 chỉ vì A đã được trả; lịch sử giao và lịch sử trả giải thích hai sự thật khác nhau.

### 9.5. Nhánh độc lập: kho bàn giao thắng trước yêu cầu hủy

Xét lại thời điểm trước `D-C808`, không cộng dồn nhánh này vào kết quả 210.000 ở trên. Nếu G2 đã bàn giao hợp lệ trước khi hủy 1 A được chốt, `C-808` không được chấp thuận trong luồng hủy trước giao. Không có `D-C808` và không phát sinh quyền hoàn do hủy 270.000 từ yêu cầu đó.

Hệ thống phản hồi phạm vi không còn đủ điều kiện và cung cấp lựa chọn hỗ trợ hoặc hậu mãi thích hợp. Nếu khách chọn trả sau khi nhận hàng thì mở một hồ sơ có căn cứ riêng, không âm thầm chuyển yêu cầu hủy thành trả để giữ thông báo “thành công”.

Nếu hai hệ thống báo trái nhau về bàn giao, nhân viên không được tự bấm hoàn để làm khách yên tâm. Cần xác minh bằng chứng và xử lý ngoại lệ; các cam kết gửi khách phải đúng mức chắc chắn hiện có.

### 9.6. Bản bàn giao quyết định và lý do thiết kế

Bảng dưới là đầu ra đặc tả của **nhánh chính**; chỉ ghi thành công cho các bước mà dữ kiện ở trên đã xác nhận. Mã quyết định đổi địa chỉ và duyệt trả có thể được dự án đặt riêng, nhưng phải liên kết trở lại đúng yêu cầu, phạm vi và bằng chứng.

| Yêu cầu hoặc hành động | Chủ thể và cửa kiểm tra | Kết quả có hiệu lực | Việc chưa được suy ra hoặc phải giữ riêng |
| :--- | :--- | :--- | :--- |
| C-808 hủy 1 A của G2 | Khách đúng đơn; người quyết định có quyền; tại điểm chốt phần này chưa bàn giao | D-C808 hủy 1 A, giải phóng đúng lượng giữ, tạo RO-C808 270.000 | Không hủy A của G1; không gọi tiền đã hoàn khi mới có quyết định |
| Gửi lại C-808 cùng nội dung | Kiểm tra lại quyền truy cập và nội dung khớp quyết định trước | Trả D-C808 cùng tiến độ RF-C808 | Không tạo nghĩa vụ hoặc giải phóng tồn lần hai |
| A-808 đổi nơi nhận B của G2 | Khách xác nhận địa chỉ mới, nhân viên đúng nhiệm vụ; nhóm chưa bàn giao và phục vụ được | Bản địa chỉ G2 mới có hiệu lực, nhiệm vụ/nhãn dùng đúng bản được xác nhận | G1 giữ lịch sử cũ; tổng tiền không đổi; nếu chưa rõ việc áp dụng thì chưa báo xong |
| R-808 trả A của G1 | Còn quyền trả; xác minh hàng nguồn, nhận và kiểm tra đúng quy trình | RO-R808 được duyệt 270.000 theo giá thực trả gốc | Quyền hoàn không đồng nghĩa hàng đủ điều kiện bán lại |
| Xác nhận RF-C808 và RF-R808 | Tài chính hoặc nguồn kết quả có thẩm quyền, đúng PAY-808 và từng nghĩa vụ | Tổng hoàn thành công 540.000, thu ròng 210.000 | Lặp thông báo không tăng tổng; kho không có quyền tự xác nhận thay nguồn tiền |

Bốn lựa chọn thiết kế cần giải thích khi nghiệm thu:

1. **Gắn quyền hủy với A của G2 thay vì nhãn đầu đơn:** G1 đã giao nhưng không làm mất quyền hủy phần G2 chưa bàn giao. Ngược lại, nhãn đầu đơn còn “đã xác nhận” cũng không mở quyền hủy phần đã đi.
2. **Giữ quyết định và thực hiện thành các bằng chứng riêng:** D-C808 chứng minh thay đổi cam kết, RO-C808 chứng minh quyền tiền, RF-C808 mới chứng minh kết quả hoàn. Nhờ vậy phản hồi không hứa vượt điều đã xảy ra.
3. **Kết hợp vai trò với phạm vi và điều kiện hiện hành:** nhân viên tài chính có thể xử lý nghĩa vụ được giao nhưng không chọn số hoàn tùy ý; nhân viên kho xác nhận hàng nhưng không sửa kết quả thanh toán. Quyền rộng không thay được căn cứ.
4. **Dùng định danh ý định cùng bản nền:** gửi lại C-808 phải tra đúng quyết định cũ; dùng cùng mã để hủy B là xung đột. Bản nền và kiểm tra lại tại điểm chốt ngăn màn hình cũ thắng một quyết định bàn giao mới hơn.

Nhánh ngoại lệ ở mục 9.5 có đầu ra khác hẳn: không tạo D-C808 hoặc RO-C808 do hủy. Không được lấy bảng nhánh chính, giữ khoản hoàn 270.000 rồi chỉ đổi lời giải thích thành “hỗ trợ sau giao”.

## 10. Thiết kế màn hình và phản hồi theo nhu cầu từng người

### 10.1. Khách cần quyết định rõ, không cần bảng trạng thái kỹ thuật

Một khu vực thao tác phù hợp có thể ghi:

- 1 áo đã giao: xem giao hàng, mở yêu cầu trả nếu còn quyền.
- 1 áo và 1 bình chưa bàn giao: chọn phần muốn hủy hoặc đề nghị đổi địa chỉ cho G2.
- Đã thu 750.000 đồng: không có khoản phải trả thêm.
- Nếu đã chấp thuận hủy: hiển thị phạm vi hủy và tiến độ hoàn riêng, không giữ nút hủy cho cùng phần đó.

Khi cho chọn một phần, phải hiển thị giá trị liên quan và chính sách áp dụng trước lúc xác nhận. Không đưa ra một số tiền hoàn ước tính rồi trình bày như cam kết đã được duyệt nếu còn kiểm tra chất lượng, phí hoặc điều kiện chưa xác minh.

### 10.2. Nhân viên cần thấy lý do cho phép hoặc chặn

Màn hình tác nghiệp nên trả lời được:

- Phần nào thuộc nhiệm vụ và quyền của mình?
- Điều kiện nào đang thiếu và căn cứ cập nhật lúc nào?
- Ai đang giữ một quyền hủy/trả/hoàn liên quan?
- Quyết định trước đó là gì, gửi lại có tạo thêm tác động không?
- Nếu không thực hiện được, phải chuyển cho vai trò nào và kèm bằng chứng gì?

Không cần lộ dữ liệu nhạy cảm để giải thích một nút bị khóa. Nhân viên kho có thể biết “chưa đủ điều kiện bàn giao theo thanh toán” mà không cần số thẻ, tài khoản ngân hàng hoặc toàn bộ lịch sử tranh chấp của khách.

### 10.3. Hành động thay thế không được đổi ý định âm thầm

“Hủy phần chưa giao”, “yêu cầu chặn giao”, “mở yêu cầu trả” và “khiếu nại giao nhận” là các luồng khác nhau. Có thể điều hướng sang lựa chọn phù hợp, nhưng phải nói rõ việc sẽ làm và lấy xác nhận khi phạm vi, chi phí hoặc nghĩa vụ khác đi.

Tương tự, không tự chuyển khoản hoàn về số dư cửa hàng nếu khách đã được hứa hoàn nguồn gốc. Khi nguồn gốc không xử lý được, cần quy trình ngoại lệ với quyền duyệt và sự đồng ý cần thiết, không giải quyết bằng cách cho nhân viên nhập tài khoản tùy ý.

## 11. Nhật ký và bằng chứng để giải thích lại quyết định

Một kết quả thao tác cần truy ngược được:

| Nhóm thông tin | Dữ liệu cần giữ theo mục đích | Câu hỏi phục vụ |
| :--- | :--- | :--- |
| Chủ thể | Người yêu cầu, người thực hiện, người phê duyệt nếu có | Ai đề nghị và ai chịu trách nhiệm quyết định? |
| Phạm vi | Đơn, dòng, lượng, nhóm giao, nguồn tiền/hồ sơ | Chính xác phần nào đã bị tác động? |
| Căn cứ | Chính sách/phiên bản, trạng thái và bằng chứng được dùng | Vì sao lúc đó cho phép hoặc từ chối? |
| Yêu cầu | Định danh ý định, nội dung đã xác nhận, bản nền | Đây là gửi lại hay một ý định khác? |
| Quyết định | Kết quả, lý do, thời điểm có hiệu lực, phiên bản sau | Khi nào quyền được dùng và cam kết thay đổi? |
| Thực hiện | Công việc, giao dịch, bằng chứng gửi/nhận và kết quả | Quyết định đã được thực hiện đến đâu? |
| Ngoại lệ | Sai lệch, người tiếp nhận, phương án và kết quả xử lý | Vì sao hiện trạng khác diễn tiến bình thường? |

Không phải mọi dữ liệu đều giữ vô thời hạn hoặc hiển thị cho mọi người. Đặc tả cần gắn với chính sách lưu giữ và quyền truy cập của doanh nghiệp; nhật ký nên đủ giải thích mà không chép thừa thông tin thanh toán hoặc dữ liệu cá nhân vào trường văn bản tự do.

Không xóa quyết định sai để trông như chưa xảy ra nếu nó đã tạo tác động. Cần quyết định điều chỉnh có liên kết và căn cứ. Điều chỉnh một kết quả tài chính đã thực hiện cũng không đồng nghĩa được “đảo trạng thái” mà không có giao dịch hoặc phương án đối soát tương ứng.

## 12. Tiêu chí nghiệm thu theo tình huống có thể kiểm chứng

Các tiêu chí dưới đây dùng dữ kiện O-808 trừ khi nêu một ca độc lập.

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| AC-01 | Người xem không được xác minh là chủ thể có quyền với O-808 | Gọi trực tiếp thao tác hủy dù không có nút | Không tạo quyết định hoặc lộ dữ liệu ngoài phạm vi |
| AC-02 | G1 đã giao, G2 chưa bàn giao | Khách yêu cầu hủy toàn bộ trong luồng trước giao | Không coi cả đơn đủ điều kiện; nêu phạm vi G2 và cần khách xác nhận lựa chọn đúng |
| AC-03 | 1 A của G2 còn đủ quyền hủy | C-808 được chốt | Hủy đúng 1 A, tạo quyền hoàn 270.000, không tác động B hoặc A của G1 |
| AC-04 | D-C808 đã hiệu lực | Nhận lại C-808 cùng nội dung | Trả quyết định cũ; không tăng hủy, giải phóng tồn hoặc nghĩa vụ hoàn |
| AC-05 | C-808 đã có nội dung hủy 1 A | Nhận cùng mã nhưng nội dung hủy B | Báo xung đột nội dung; không tự sửa quyết định cũ |
| AC-06 | Màn hình còn cũ nhưng kho đã bàn giao trước điểm chốt | Khách bấm hủy A của G2 | Không chấp thuận hủy trước giao; cập nhật tình trạng và lựa chọn phù hợp |
| AC-07 | RF-C808 đang chờ 270.000 | Nhân viên khác đề nghị hoàn lại cùng nghĩa vụ | Không tạo thêm lệnh dùng trùng quyền; hiển thị lệnh đang xử lý |
| AC-08 | RF-C808 đã thành công | Nhận thông báo thành công lặp | Tổng hoàn của nghĩa vụ vẫn 270.000 |
| AC-09 | Chỉ G2 đủ điều kiện đổi địa chỉ | A-808 được chấp thuận và áp dụng | G2 dùng đúng bản mới; G1 giữ lịch sử địa chỉ đã giao |
| AC-10 | R-808 mới được cho phép gửi trả | Nhân viên xem hồ sơ | Không hiển thị đã nhận hàng hoặc hoàn thành công nếu chưa có bằng chứng tương ứng |
| AC-11 | Kho đã nhận A trả, hàng cần cách ly theo kiểm tra | Nghĩa vụ hoàn được duyệt đúng chính sách | Có thể xử lý hoàn theo quyền, nhưng không tự tăng tồn bán của A |
| AC-12 | Hai khoản hoàn của nhánh chính đã thành công | Xem đối chiếu cuối | Thu ròng 210.000 = B 180.000 + phí 30.000; lịch sử giao/trả/hủy còn đủ |
| AC-13 | Nhân viên kho chỉ có nhiệm vụ ở G2 | Cố đổi số tiền hoàn hoặc xác nhận PAY-808 | Không cho vì ngoài thẩm quyền; không dựa riêng vào việc đã đăng nhập |
| AC-14 | Nhân viên có quyền ngoại lệ được giao | Chấp thuận phương án khác chính sách thường | Ghi rõ phạm vi, lý do, hạn mức và kiểm tra chéo cần thiết; không sửa xóa bằng chứng |
| AC-15 | Ca độc lập: tiền đến sau khi khách mất giữ sản phẩm cuối | Ghi nhận khoản thu thật | Không giành lại giữ của khách khác; mở xử lý tiền đúng nguồn và cam kết mới nếu có |

Nghiệm thu cả đường gọi trực tiếp, không chỉ bấm trên giao diện. Một nút đã ẩn nhưng yêu cầu vẫn được nơi xử lý chấp nhận là lỗi quyền thao tác, không phải chỉ lỗi giao diện.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Hướng sửa |
| :--- | :--- | :--- |
| Chỉ lập quyền theo một nhãn đầu đơn | Chặn nhầm phần chưa giao hoặc hủy nhầm phần đã giao | Dùng đúng trục và phạm vi dòng/kiện/lượng |
| Có vai trò nhân viên là được thao tác mọi đơn | Lộ dữ liệu hoặc thay đổi đơn ngoài cửa hàng/nhiệm vụ | Kiểm tra vai trò cùng phạm vi sở hữu và phân công |
| Ẩn nút là đủ bảo vệ | Yêu cầu gọi trực tiếp vẫn gây tác động trái quyền | Kiểm tra ở nơi chốt nghiệp vụ với trạng thái hiện tại |
| Cho sửa trường trạng thái tùy ý | Trạng thái không còn chứng từ, không đối chiếu được tiền/lượng | Cấp hành động nghiệp vụ có điều kiện và bằng chứng |
| Tiếp nhận yêu cầu là báo thành công hoàn tất | Khách tưởng hàng đã dừng hoặc tiền đã về | Tách tiếp nhận, quyết định, thực hiện và xác nhận |
| Xem số đặt trừ số giao là số hủy được | Hủy cả hàng đang trên đường | Loại đúng phần đã qua cửa hủy và phần quyền đang dùng |
| Mọi lỗi mạng đều tạo yêu cầu mới | Hủy, giữ tồn hoặc hoàn tiền lặp | Giữ định danh ý định, trả lại kết quả cũ và phân biệt chưa rõ kết quả |
| Quản lý có quyền bỏ qua mọi bất biến | Vừa giao vừa hoàn hoặc hoàn vượt thu/quyền | Quy định ngoại lệ có giới hạn; bảo toàn và lịch sử vẫn bắt buộc |
| Đổi địa chỉ ở đầu đơn đồng loạt | Viết lại lịch sử kiện đã giao, nhãn và nhiệm vụ lệch nhau | Gắn phiên bản địa chỉ với đúng nhóm và bằng chứng áp dụng |
| Đóng đơn là xóa mọi nút hậu mãi | Khách mất khả năng dùng quyền còn hiệu lực | Tách kết thúc cam kết gốc khỏi quyền mở và xử lý hậu mãi |

## Bài thực hành

Các bài dưới độc lập với nhau và với nhánh cuối O-808. Tự dựng kết quả trước khi mở phần đối chiếu.

### Bài 1. Một nút hủy cho ba nhóm giao

Đơn X có dòng C gồm 3 sản phẩm, mỗi sản phẩm thực trả 120.000 đồng; không phí và không cấu phần tiền khác. K1 đã giao 1 C, K2 đã bàn giao 1 C, K3 còn giữ 1 C chưa bàn giao. Chính sách chỉ hủy trước bàn giao; trả sau nhận có quy trình riêng. Khách đã thanh toán thành công 360.000 đồng và bấm “hủy cả dòng C”.

Yêu cầu:

1. Xác định phần nào có thể đề nghị hủy trước giao và giá trị tương ứng.
2. Viết phản hồi không tự thay ý định của khách.
3. Nếu khách xác nhận chỉ hủy phần đủ điều kiện, cần giữ những số lượng nào để đối chiếu?

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

Chỉ 1 C ở K3 đủ cửa hủy trước giao, giá trị 120.000 đồng. K1 đã giao có thể xem quyền trả theo chính sách; K2 đã bàn giao không thuộc cửa hủy trước giao dù chưa giao thành công.

Phản hồi nên nói rõ không thể hủy cả dòng theo luồng này, chỉ 1 C chưa bàn giao có thể hủy, và yêu cầu khách xác nhận phạm vi đó. Không âm thầm chấp thuận một phần rồi giữ thông báo “đã hủy dòng C”.

Sau khi chấp thuận, giữ lượng gốc 3, hủy 1, bàn giao lũy kế 2 và giao thành công 1 ở thời điểm đang xét. Còn 1 đang giao, không còn lượng chờ bàn giao. Tạo nghĩa vụ hoàn 120.000; trước khi hoàn thành công vẫn đã thu 360.000. Sau hoàn, thu ròng 240.000 tương ứng hai sản phẩm chưa hủy. Lịch sử K1 không bị xóa và K2 không bị tự chuyển thành hủy.

</details>

### Bài 2. Quyền vai trò và quyền với đối tượng

Nhân viên N có vai trò chăm sóc khách hàng của cửa hàng S1, được xử lý thay đổi trước bàn giao cho các đơn được phân công. N biết mã đơn Y của cửa hàng S2 qua một ảnh chụp. Khách của Y gọi nhờ N đổi địa chỉ; N chưa xác minh người gọi. Màn hình quản trị cho phép nhập mã đơn bằng tay.

Yêu cầu: chỉ ra các điều kiện chưa đạt; nêu kết quả xử lý đúng; phân biệt việc tiếp nhận nhu cầu với việc mở dữ liệu hoặc thay đổi đơn.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

Chưa có quyền của N trên cửa hàng/đơn Y, chưa có phân công phù hợp và chưa xác minh người gọi có quyền với đơn. Biết mã hoặc có ảnh chụp không thay các điều kiện này. Cũng chưa biết trạng thái thực hiện của phần cần đổi.

N có thể hướng người gọi đến kênh xác minh và nhóm có thẩm quyền theo quy trình, nhưng không tự mở toàn bộ thông tin của Y hoặc sửa địa chỉ. Việc ghi nhận có một nhu cầu hỗ trợ phải tuân theo phạm vi dữ liệu được phép và không hứa yêu cầu đã được chấp thuận. Sau khi đúng nhóm xác minh và nhận việc, nhóm đó còn phải kiểm tra khả năng đổi theo từng kiện, bản nền, phí và xác nhận cần thiết.

</details>

### Bài 3. Hoàn đang chờ nhưng nhân viên muốn thử lại

Một đơn đã thu 500.000 đồng. Khách trả một phần và có nghĩa vụ hoàn được duyệt 180.000 đồng. Lệnh F1 đã gửi 180.000, chưa có kết quả cuối. Nhân viên A ghi chú “khách chưa thấy tiền”, nhân viên B định tạo F2 với mã mới cùng số tiền. Không có nghĩa vụ hoàn khác.

Yêu cầu:

1. Tính số còn khả năng gửi hoàn mới của nguồn và số còn khả năng dùng của chính nghĩa vụ.
2. Chỉ ra vì sao số dư nguồn lớn không cho phép F2.
3. Nêu cách xử lý khi chưa rõ, khi F1 thất bại cuối cùng và khi thông báo thành công bị gửi lặp.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

Nguồn còn 320.000 đồng khả năng gửi hoàn mới theo trần nguồn: 500.000 − 0 − 180.000. Tuy nhiên, nghĩa vụ 180.000 đã có toàn bộ 180.000 đang được thực hiện, nên phần có thể dùng cho lệnh mới của cùng nghĩa vụ là 0. Phải thỏa cả hai giới hạn; không được dùng dư địa nguồn để hoàn hai lần một quyền.

Khi chưa rõ, theo dõi và đối soát F1, không tạo một lệnh độc lập để thử. Ghi chú của A là thông tin hỗ trợ, không chứng minh thất bại cuối cùng. Nếu F1 được xác minh thất bại cuối cùng và không còn lệnh khác đang dùng nghĩa vụ, có thể thực hiện lần thử thay thế theo quy trình, vẫn gắn cùng nghĩa vụ 180.000. Nếu F1 thành công, đánh dấu đã đáp ứng 180.000; thông báo lặp không tăng số hoàn. Thu ròng sau một lần hoàn thành công là 320.000 đồng.

</details>

### Bài 4. Đặc tả đổi địa chỉ khi có thao tác cạnh tranh

Đơn Z gồm 2 D, mỗi D thực trả 250.000 đồng; phí giao cố định 20.000, đã thu 520.000 đồng. P1 đã giao 1 D ở địa chỉ A, P2 chưa bàn giao 1 D ở địa chỉ A. Khách đề nghị đổi địa chỉ P2 sang B; chính sách cho phép nếu P2 chưa bàn giao và B phục vụ được. Không thu thêm phí. Trong lúc nhân viên đang đọc phiên bản v5, kho có thể chốt bàn giao P2 theo v6. Yêu cầu đổi địa chỉ mang mã AZ-1.

Yêu cầu: viết một bản đặc tả ngắn có phạm vi, tiền điều kiện, hai kết quả cạnh tranh, xử lý gửi lại và bằng chứng. Nêu tác động đến tiền và lịch sử P1.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

Phạm vi là 1 D của P2 và phiên bản địa chỉ liên quan, không phải toàn đơn Z. Cần xác minh khách, quyền của nhân viên, xác nhận B, khả năng phục vụ, mốc khóa và bản nền còn hợp lệ tại điểm chốt.

- Nếu đổi địa chỉ thắng trước bàn giao: ghi quyết định cho P2, chuyển công việc/nhãn sang đúng bản B và có bằng chứng áp dụng; kho chỉ được bàn giao theo bản có hiệu lực. Không chỉ lưu B trong biểu mẫu rồi để nhãn A tiếp tục dùng.
- Nếu bàn giao theo v6 thắng: không chốt đổi địa chỉ trong luồng trước bàn giao dựa trên v5. Trả tình trạng mới và khả năng hỗ trợ thực tế; đề nghị đổi hướng sau bàn giao là luồng khác, chưa được hứa thành công.

Gửi lại AZ-1 cùng nội dung trả kết quả và tiến độ cũ, không tạo thêm phiên bản hoặc yêu cầu đối tác trùng. Cùng mã nhưng khác địa chỉ phải có kết quả xung đột rõ ràng. Nếu đã gửi yêu cầu ngoài hệ thống mà chưa rõ đối tác nhận bản nào, giữ trạng thái cần xác minh thay vì tự đánh dấu xong.

Tổng phải trả và đã thu vẫn 520.000 đồng vì ca không đổi phí hoặc hàng. Không phát sinh quyền hoàn chỉ do đổi địa chỉ. P1 tiếp tục giữ địa chỉ A cùng bằng chứng giao ban đầu; không đồng bộ B ngược vào lịch sử đã giao.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khách thấy nút hủy chưa chứng minh yêu cầu hủy sẽ được chấp thuận khi bấm?
2. Nhân viên có vai trò tài chính và biết mã đơn có mặc nhiên được hoàn tiền cho đơn đó không? Cần kiểm tra những lớp nào?
3. Chấp thuận cho gửi trả khác duyệt hoàn và xác nhận hoàn thành công như thế nào?
4. Vì sao còn dư tiền có thể hoàn của nguồn thu nhưng một nghĩa vụ cụ thể vẫn có thể không cho gửi thêm lệnh?
5. Đơn đã hoàn tất có nhất thiết phải khóa mọi thao tác của khách không? Phân biệt sửa cam kết gốc và hậu mãi.
6. Khi hỗ trợ đổi địa chỉ không thể thực hiện trước bàn giao, vì sao không được tự chuyển sang yêu cầu đổi hướng rồi báo thành công?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Nút phản ánh thông tin lúc dựng màn hình, còn trạng thái và quyền có thể đã đổi. Phải kiểm tra lại đúng phần số lượng, bản nền và quyết định cạnh tranh tại điểm chốt; bàn giao thắng trước thì không chấp thuận hủy trước giao.
2. Không. Phải xác minh danh tính, quyền đối với cửa hàng/đơn/nghĩa vụ cụ thể, hạn mức, chính sách và nguồn tiền; sau đó kiểm tra trạng thái cùng phần quyền còn lại. Vai trò chỉ mô tả loại trách nhiệm, không cấp quyền trên mọi đối tượng.
3. Cho gửi trả mở quyền gửi lượng hàng về, chưa chứng minh đã nhận. Duyệt hoàn xác lập nghĩa vụ tiền theo bằng chứng và chính sách, còn hoàn thành công cần kết quả giao dịch hợp lệ. Gộp các cửa sẽ báo sai tiến độ hoặc tạo tiền/hàng không có căn cứ.
4. Trần nguồn và quyền của nghĩa vụ là hai giới hạn đồng thời. Ví dụ nguồn thu 500.000 còn dư địa 320.000 nhưng toàn bộ nghĩa vụ 180.000 đang do F1 sử dụng thì quyền gửi mới cho nghĩa vụ đó bằng 0; F2 độc lập sẽ trả hai lần cùng một quyền.
5. Không nhất thiết. Hoàn tất có thể khóa sửa lượng hoặc địa chỉ của cam kết gốc, nhưng quyền mở yêu cầu trả còn hạn và hồ sơ hậu mãi đang xử lý vẫn tồn tại. Mỗi thao tác phải theo đối tượng và chính sách của chính nó, không suy từ một nhãn tổng.
6. Đổi hướng là hành động khác, có thể cần đối tác xác nhận, chi phí và sự đồng ý khác. Chỉ được đề xuất lựa chọn rồi xác nhận đúng ý định; mới gửi yêu cầu không chứng minh đã đổi địa chỉ hoặc kiện sẽ đi theo bản mới.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt quyền xem, gửi yêu cầu, phê duyệt và thực hiện cho từng hành động, không coi thấy nút là đủ quyền.
- [ ] Kiểm tra quyền ở nơi chốt với đúng cửa hàng, đơn, nhiệm vụ và phần số lượng, kể cả khi gọi trực tiếp.
- [ ] Hủy dùng phạm vi chưa qua cửa hủy; không lấy số đặt trừ số giao thành công để suy lượng còn hủy được.
- [ ] Màn hình cũ không thắng quyết định bàn giao; cùng đơn vị chỉ có một quyết định hiệu lực phù hợp cửa nghiệp vụ.
- [ ] Cùng định danh và nội dung trả kết quả cũ; cùng mã khác nội dung bị nhận diện xung đột mà không sửa quyết định trước.
- [ ] Đổi địa chỉ G2 không viết lại G1; nhãn và công việc kho có bằng chứng đã áp dụng đúng bản mới.
- [ ] Phân biệt cho gửi trả, nhận thực tế, duyệt hoàn và phân loại bán lại; không dùng một trạng thái thay mọi cửa.
- [ ] Lệnh hoàn thỏa cả giới hạn nguồn thu lẫn nghĩa vụ, trừ đúng phần đang chờ và đã hoàn thành công.
- [ ] Kết quả chưa rõ được theo dõi/đối soát, không sinh ý định hoặc giao dịch độc lập chỉ để thử lại.
- [ ] Nhánh O-808 chính đối chiếu thu 750.000, hoàn 540.000, thu ròng 210.000; nhánh bàn giao thắng không cộng khoản hoàn do hủy.
- [ ] Phản hồi chỉ hứa phần đã có bằng chứng; hành động thay thế cần xác nhận khi đổi phạm vi, phí hoặc nghĩa vụ.
- [ ] Nhật ký đủ chủ thể, phạm vi, chính sách, bản nền, quyết định và thực hiện; dữ liệu hiển thị đúng nhiệm vụ, không lộ thông tin ngoài quyền.

## 13. Bản bàn giao nên dùng trong dự án

Với một nhóm thao tác trên đơn, bộ đầu ra hữu ích gồm:

1. Danh mục hành động có tên nghiệp vụ rõ, phân biệt yêu cầu, phê duyệt và thực hiện.
2. Ma trận chủ thể–phạm vi–điều kiện cho khách, từng nhóm nhân viên và hệ thống đối tác.
3. Hợp đồng của từng hành động: đầu vào, bản nền, điều kiện chốt, tác động, kết quả lặp/xung đột/chưa rõ và thông điệp.
4. Quy tắc bảo toàn lượng, tiền và quyền lợi trên dòng/kiện/giao dịch.
5. Mẫu bằng chứng và nhật ký đủ truy vết, kèm giới hạn dữ liệu từng người được xem.
6. Bộ tình huống nghiệm thu có thao tác đồng thời, màn hình cũ, gọi trực tiếp, gửi lại và sự kiện đến muộn.

Điểm kiểm tra cuối cùng không phải “mỗi trạng thái đã có đủ nút chưa”, mà là: **một người có thể tạo đúng tác động mình được phép trên đúng phần đủ điều kiện, và không thể dùng màn hình cũ, gửi lại hay vai trò rộng để tạo thêm hàng, tiền hoặc quyền lợi trái với cam kết hay không**.

## Tài liệu tham khảo

1. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): Tra nguyên tắc quyền tối thiểu, kiểm tra quyền trên mỗi yêu cầu và quyền theo quan hệ/thuộc tính; dùng đối chiếu ma trận vai trò cùng phạm vi, không chỉ ẩn nút.
2. [Shopify Help Center — Canceling orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/canceling-orders): Tra các hành động phụ thuộc tình trạng đơn và việc theo dõi hoàn sau hủy; là ví dụ của nền tảng, không thay chính sách hủy từng phần giả định trong O-808.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn toàn phần/một phần, giới hạn theo khoản thu và trạng thái hoàn để tách quyền duyệt của nhân viên khỏi kết quả giao dịch tiền thực tế.
