# Xác định vòng đời giỏ từ lúc tạo đến khi chốt hoặc hết hiệu lực

> **Trọng tâm bài học:** Xác định giỏ còn quyền sửa hoặc chốt ở mốc nào, bản nội dung nào được chấp nhận và cam kết nào đã chuyển sang đơn. **Nguyên tắc cốt lõi:** Một giỏ hết hạn không được đặt mới nhưng kết quả đơn đã chấp nhận không bị xóa; gửi lại, tiền muộn và trả một phần phải đi theo đúng ý định, chủ sở hữu giữ và bản tiền lịch sử.

## Mục tiêu học tập

- Phân biệt trạng thái giỏ, tính hợp lệ từng dòng, hiệu lực báo giá và vòng đời giữ hàng của đơn bằng quyền thao tác quan sát được.
- Tính hạn giỏ theo hoạt động hợp lệ và phân xử ngay trước, đúng và sau điểm kết thúc theo cùng nguồn thời gian.
- Thiết kế đầu vào, kết quả và dấu vết phiên bản của một ý định chốt để xử lý nhiều tab hoặc mất phản hồi mà không tạo đơn trùng.
- Lập bộ quy tắc và tiêu chí Given–When–Then cho chuyển giao cam kết, tranh món cuối, bỏ giỏ và khôi phục từ nội dung cũ.
- Đối chiếu tiền theo dòng và quyền hoàn sau khi giỏ thành đơn, kể cả thu muộn hoặc kết quả hoàn gửi lặp, mà không hồi sinh giỏ nguồn.

## 1. Giỏ hàng sống lâu hơn một màn hình nhưng không phải là một đơn hàng

Một khách thêm hai bình nước vào giỏ trên điện thoại, vài giờ sau mở máy tính để mua, rồi gặp thông báo giá đã đổi. Khách khác bấm đặt hàng, thấy trình duyệt quay mãi và bấm lại. Một khách thứ ba quay lại sau hạn lưu giỏ, trong khi hệ thống vẫn còn bản ghi để phục vụ đối soát. Cả ba trường hợp đều không thể được giải thích chỉ bằng hai nhãn “có hàng” và “đã thanh toán”.

**Vòng đời giỏ hàng** là chuỗi quyết định về việc giỏ còn được sửa hay không, nội dung nào khách đã đồng ý, thời điểm nào giỏ tạo ra cam kết đơn và khi nào giỏ không còn được dùng để đặt mới. Nó gắn với danh tính giỏ, các dòng hàng, phiên bản nội dung, khoảng hiệu lực và kết quả chốt. Thanh toán, giữ hàng, giao hàng và hoàn tiền liên quan đến vòng đời đó nhưng không phải cùng một trạng thái.

Trong bài này, **chốt giỏ** có nghĩa cụ thể: cửa hàng chấp nhận một ý định đặt và liên kết giỏ với một đơn hàng xác định, trên một bản nội dung được khách đồng ý. Đơn có thể còn chờ thanh toán. Nếu doanh nghiệp chỉ dùng từ “chốt” cho lúc thu tiền thành công thì phải đặt tên khác cho bước chấp nhận đơn; không được để hai cách hiểu tồn tại trong cùng đặc tả.

Một vòng đời được xác định tốt phải trả lời được năm câu hỏi:

1. Đây còn là cùng một giỏ hay là giỏ mới được tạo từ nội dung cũ?
2. Giỏ còn hiệu lực tại thời điểm quyết định hay chỉ còn được lưu để xem?
3. Nội dung nào được phép sửa, nội dung nào đang chờ kết quả đặt?
4. Việc gửi lại yêu cầu sẽ trả một kết quả đã có hay sinh thêm một đơn?
5. Nếu không thể hoàn tất, quyền ưu đãi, lượng giữ và tiền đã thu được xử lý ở hồ sơ nào?

Không cần biến vòng đời thành danh sách mọi trạng thái của toàn hệ thống. Cần một mô hình đủ nhỏ để vận hành hiểu được, nhưng đủ rõ để không bán trùng món cuối, không dùng ưu đãi hai lần và không làm khách mất dấu đơn khi phản hồi đến muộn.

## 2. Phân biệt các đối tượng trước khi vẽ trạng thái

### 2.1. Một giỏ có danh tính, chủ thể và phiên bản

Giỏ cần một định danh ổn định, chẳng hạn `G-18`. Hai lần mở cùng giỏ không tạo hai giỏ chỉ vì khác tab. Một phiên truy cập mới cũng không tự có nghĩa giỏ cũ đã hết hiệu lực. Ngược lại, hai giỏ của cùng khách vẫn là hai đối tượng cho đến khi có quy tắc gộp hoặc chọn một giỏ để tiếp tục.

Mỗi dòng phải có định danh và lượng đang được yêu cầu. Dòng `L1` mua hai đơn vị A khác với dòng `L2` mua một đơn vị B; các quyền gắn theo dòng và từng đơn vị cần được giữ khi chuyển thành đơn. Chỉ lưu tổng 1.130.000đ mà không biết tiền thuộc hàng nào sẽ không đủ cho việc hủy hoặc trả một phần sau đó.

**Phiên bản giỏ** thay đổi khi một sự kiện làm thay đổi nội dung nghiệp vụ cần xét lại, ví dụ thêm hàng, sửa lượng, chọn biến thể, đổi địa chỉ làm đổi phí hoặc đổi người hưởng ưu đãi. Phiên bản không cần đổi chỉ vì khách tải lại trang nếu không có dữ kiện mới. Bản tính giá có thể có phiên bản riêng, liên kết với phiên bản giỏ và căn cứ quyền lợi tại thời điểm tính.

### 2.2. Các đối tượng liên quan không thay thế nhau

| Đối tượng | Trả lời câu hỏi gì? | Không được suy ra chỉ từ nó |
|---|---|---|
| Giỏ hàng | Khách đang dự kiến mua những gì, còn được sửa không? | Hàng đã được giữ hoặc đơn đã được chấp nhận |
| Bản tính tiền và quyền | Các dòng hiện được tính giá, giảm, phí và điều kiện thế nào? | Giá ấy được bảo lưu vô thời hạn |
| Ý định chốt | Yêu cầu đặt nào đang được xử lý, dựa trên bản nào? | Cứ gửi lại là một đơn mới |
| Đơn hàng | Cửa hàng đã chấp nhận cam kết thương mại nào? | Khách đã trả đủ hoặc hàng đã giao |
| Chỗ giữ hàng/quyền | Lượng hàng hoặc lượt ưu đãi nào đang bị chiếm, đến khi nào? | Giỏ còn hiệu lực bằng đúng hạn đó |
| Giao dịch thu/hoàn | Khoản tiền nào đang chờ, thành công hoặc thất bại? | Tất cả các dòng đơn đều còn được thực hiện |

Trong ca chính của bài, giỏ **không giữ tồn kho**. Chỉ tại bước chấp nhận đơn, cửa hàng mới yêu cầu giữ đủ lượng của các dòng. Nếu một doanh nghiệp giữ hàng ngay từ giỏ, đó là một chính sách khác phải bổ sung đối tượng giữ, phạm vi, hạn và cách giải phóng; không được mặc định “thêm giỏ” luôn giữ hàng.

### 2.3. Trạng thái giỏ và tình trạng từng dòng là hai trục

Một giỏ còn hoạt động có thể chứa dòng hết hàng, mã hết hạn hoặc địa chỉ chưa hỗ trợ. Điều đó chưa nhất thiết làm cả giỏ hết hiệu lực. Hệ thống có thể cho khách sửa dòng lỗi rồi tiếp tục. Ngược lại, giỏ đã hết hiệu lực không được chốt mới dù mọi sản phẩm vẫn còn bán.

Các nhãn trên từng dòng nên giải thích nguyên nhân và việc khách có thể làm: “cần xác nhận giá mới”, “chỉ còn 1”, “không giao đến địa chỉ này”. Không dùng nhãn “giỏ lỗi” để che toàn bộ những khác biệt đó. Quyết định chốt phải kiểm tra cả quyền chuyển trạng thái của giỏ và tính hợp lệ của nội dung đã chọn mua.

## 3. Chọn một mô hình vòng đời có thể quan sát và nghiệm thu

Mô hình dưới đây dùng năm trạng thái nghiệp vụ chính. Tên kỹ thuật có thể khác, nhưng ý nghĩa và quyền thao tác phải thống nhất.

| Trạng thái | Ý nghĩa | Được sửa nội dung? | Được tạo ý định chốt mới? | Kết quả khách cần thấy |
|---|---|---|---|---|
| Đang hoạt động | Giỏ đã tạo, còn trong hạn; có thể rỗng hoặc có dòng | Có, theo quy tắc phiên bản | Có khi đủ điều kiện | Nội dung hiện tại và các việc cần xử lý |
| Đang chốt | Một ý định chốt cụ thể đang được phân xử; chưa biết kết quả cuối | Không sửa bản đang xét | Không tạo ý định khác trên cùng bản đang xét | Đang kiểm tra hoặc đang xác minh kết quả |
| Đã chuyển thành đơn | Một đơn xác định đã được chấp nhận từ giỏ | Không | Không | Mã đơn và trạng thái tiếp theo của đơn |
| Hết hiệu lực | Đã qua hạn được dùng để chốt; nội dung có thể còn để xem | Không sửa để tiếp tục giỏ cũ | Không | Hướng dẫn tạo giỏ mới và xét lại dữ kiện |
| Đã bỏ theo yêu cầu | Khách hoặc tác nhân được phép đóng giỏ trước khi thành đơn | Không | Không | Giỏ đã đóng, không có đơn phát sinh từ thao tác đóng |

“Giỏ rỗng” là tình trạng nội dung trong mô hình này, không bắt buộc là một trạng thái chính riêng. Một giỏ hoạt động rỗng có thể nhận dòng đầu tiên. Nếu cần phân biệt “mới tạo” để đo lường thì có thể ghi một sự kiện tạo, không nhất thiết thêm nhánh chuyển trạng thái nghiệp vụ.

**Đang chốt** không được trở thành vùng chờ vô hạn. Phải có cơ chế tìm kết quả theo định danh ý định, phân xử việc đã có đơn hay chưa và chỉ cho sửa lại khi chắc chắn nhánh chốt đó không tạo cam kết. Hết thời gian chờ trên giao diện không phải bằng chứng rằng nghiệp vụ đã thất bại.

Các trạng thái cuối của một giỏ trong mô hình này là đã chuyển thành đơn, hết hiệu lực và đã bỏ theo yêu cầu. “Mua lại” hoặc “tiếp tục nội dung cũ” sẽ tạo giỏ mới, thay vì kéo giỏ cuối về hoạt động và mang theo các quyền cũ.

### 3.1. Các nhãn không nên bị dùng làm trạng thái chốt

- **Bị bỏ quên:** thường là nhãn phân tích sau một khoảng không hoạt động. Nó có thể áp lên giỏ vẫn còn hiệu lực và không tự tạo quyền xóa hoặc khôi phục.
- **Đang checkout:** có thể chỉ là khách mở trang điền địa chỉ; chưa có ý định chốt đang xử lý. Không khóa cả giỏ chỉ vì một tab mở trang checkout nhiều giờ.
- **Đã thanh toán:** thuộc giao dịch và đơn; không thay thế trạng thái giỏ đã chuyển thành đơn.
- **Đơn đã hủy:** không làm giỏ nguồn hoạt động trở lại.
- **Giá không còn hợp lệ:** có thể chỉ yêu cầu tính lại báo giá trong một giỏ còn hoạt động.

## 4. Xác định sự kiện tạo giỏ, hoạt động hợp lệ và đồng hồ hết hạn

### 4.1. Tạo giỏ ở mốc nào?

Doanh nghiệp có thể tạo giỏ khi khách mở trang, thêm dòng đầu tiên hoặc bắt đầu phiên mua. Chọn một mốc và giải thích hệ quả. Nếu tạo ngay khi mở trang, sẽ có nhiều giỏ rỗng; nếu tạo khi thêm dòng đầu tiên, thao tác thêm lặp phải không tạo nhiều giỏ không mong muốn.

Cần xác định:

- Ai được tiếp cận giỏ: khách vãng lai, tài khoản, thiết bị hay liên kết truy cập được phép.
- Mỗi chủ thể có thể có bao nhiêu giỏ hoạt động và giỏ nào là giỏ mặc định.
- Thao tác tạo gửi lại có trả về cùng giỏ hay chủ động tạo giỏ độc lập.
- Giỏ mới có hạn ban đầu nào và dùng đồng hồ nào.
- Khi thêm dòng đầu thất bại, bản giỏ rỗng có được giữ lại hay không.

Không lấy “cùng địa chỉ giao” làm bằng chứng hai giỏ cùng người. Một gia đình có thể dùng chung địa chỉ; việc gộp hoặc đổi chủ thể cần căn cứ danh tính và quyền truy cập của chính giao dịch.

### 4.2. Hạn cố định và hạn theo lần hoạt động là hai chính sách khác nhau

**Hạn cố định** kết thúc sau khoảng tính từ lúc tạo hoặc một mốc đã định. **Hạn theo lần hoạt động** được kéo dài bởi các hoạt động được công nhận. Còn có thể có hạn trần tổng thể, để một giỏ không được gia hạn vô hạn. Không được trộn ba khái niệm bằng một câu “giỏ hết hạn sau 30 phút”.

Trong ca chính, chọn chính sách minh họa sau:

- Giỏ hoạt động có hạn 30 phút kể từ lần sửa nội dung thành công gần nhất.
- Tạo giỏ được tính là hoạt động đầu tiên.
- Chỉ tải lại, xem giỏ hoặc tra cứu kết quả chốt không gia hạn.
- Sửa thất bại và yêu cầu sửa gửi lại không được tính như một lần sửa mới.
- Quyền chốt tại thời điểm `t` chỉ tồn tại khi `t < expiresAt`.
- Tại đúng `expiresAt`, giỏ không còn được chấp nhận đặt mới.
- Mọi thời điểm ví dụ dùng UTC+7; quyết định dựa vào thời gian có thẩm quyền của hệ thống, không theo đồng hồ trình duyệt.

| Sự kiện của G-18 | Giờ UTC+7 | Hạn sau sự kiện | Diễn giải |
|---|---|---|---|
| Tạo giỏ | 09:00 | 09:30 | Bắt đầu vòng đời hoạt động |
| Sửa lượng thành công | 09:12 | 09:42 | Gia hạn theo một thay đổi hợp lệ |
| Tải lại trang | 09:35 | 09:42 | Không phải sự kiện gia hạn |
| Xem kết quả chốt | 09:41 | 09:42 nếu chưa có kết quả cuối | Không kéo dài bằng thao tác tra cứu |
| Yêu cầu chốt được phân xử đúng 09:42 | 09:42 | Không gia hạn | Không được tạo đơn mới từ giỏ hết hạn |

Hạn là một điều kiện nghiệp vụ, không chỉ là lúc tác vụ nền đi dọn dữ liệu. Nếu tác vụ dọn chạy trễ đến 09:45, không có nghĩa các yêu cầu lúc 09:43 được phép đặt. Việc giữ bản ghi lâu hơn hạn phục vụ giải thích và đối soát không hồi sinh quyền chốt.

### 4.3. Các đồng hồ khác phải được ghi riêng

Báo giá có thể hết hạn trước giỏ; lượt mã có thể không còn; chỗ giữ hàng cho đơn có thể hết sau khi giỏ đã thành đơn. Đặc tả phải cho thấy hạn nào được dùng ở quyết định nào.

Ví dụ giỏ còn đến 09:42 nhưng báo giá chỉ hợp lệ đến 09:39. Yêu cầu lúc 09:40 cần một báo giá mới và sự đồng ý cần thiết, không tự coi giỏ đã chết. Ngược lại, báo giá đến 09:50 không kéo dài giỏ đã hết hạn lúc 09:42. Nếu chính sách muốn cho báo giá có hiệu lực bảo lưu quyền đặt, phải mô tả rõ sự chuyển giao và chấp thuận của khách, thay vì suy ra từ một ngày giờ đơn lẻ.

## 5. Sửa giỏ, đăng nhập và mở nhiều nơi mà không làm mất dấu phiên bản

### 5.1. Sửa là một quyết định trên phiên bản cụ thể

Khách có G-18 phiên bản 7 trong hai tab. Tab A tăng A từ một lên hai đơn vị, tạo phiên bản 8. Tab B đang nhìn phiên bản 7 xóa B. Không nên âm thầm lấy toàn bộ nội dung cũ của tab B ghi đè lên phiên bản 8, vì có thể mất lượng A vừa chọn.

Có thể chọn cách từ chối bản cũ và yêu cầu tải lại, hoặc áp dụng một thay đổi có phạm vi rõ lên bản mới nếu quy tắc cho phép. Dù chọn cách nào, kết quả trả về phải nói rõ nội dung và phiên bản thực sự đang có. Các tính toán tổng tiền, ngưỡng mã và lượng đặt phải bám cùng phiên bản, không ghép tổng của phiên bản 7 với các dòng của phiên bản 8.

Yêu cầu tăng lượng gửi lại cần phân biệt hai ý nghĩa: “đặt lượng thành 2” và “tăng thêm 1”. Nếu lần đầu đã tăng mà phản hồi bị mất, lặp một lệnh “tăng thêm” không có nhận diện có thể tăng thành 3. Đặc tả phải chọn ngữ nghĩa và nhận diện thao tác để cùng một ý định không áp dụng hai lần.

### 5.2. Đăng nhập không tự xóa hay nhân giỏ

Khách vãng lai đăng nhập khi tài khoản đã có một giỏ khác. Đó là một quyết định chuyển quyền tiếp cận và chọn nội dung, không phải lý do mặc định biến cả hai giỏ thành một đơn.

Những điểm cần chốt khi có gộp:

1. Giỏ nào là giỏ đích; giỏ nguồn được đóng hay giữ độc lập.
2. Khi cùng SKU nhưng khác biến thể, giá điều kiện hoặc nguồn ưu đãi, có thực sự được cộng lượng hay không.
3. Có cần xét lại giới hạn mua, tồn, địa chỉ và quyền hưởng theo tài khoản mới.
4. Các chỗ giữ hoặc ý định chốt đang chạy có ngăn gộp hay phải phân xử trước.
5. Nếu sự kiện đăng nhập/gộp được gửi lại, làm sao không cộng lượng hai lần.

Bài này không chọn một thuật toán gộp chung. Điều phải bảo toàn là không có hai giỏ cùng tuyên bố sở hữu cùng một cam kết giữ hoặc cùng một ý định đặt sau chuyển giao. Nếu chưa phân xử được ý định đang chốt, hướng khách đến trạng thái của ý định đó trước khi cho bắt đầu mua mới trên nội dung sao chép.

### 5.3. Tiếp tục trên thiết bị khác phải có cùng sự thật

Khi tài khoản mở giỏ trên thiết bị thứ hai, hệ thống cần trả trạng thái hiện tại, không chỉ nội dung đã lưu cục bộ. Nếu giỏ đã thành đơn, thiết bị thứ hai nên thấy đơn hoặc thông báo đã chốt, chứ không có nút đặt lại tự tạo đơn trùng. Nếu giỏ hết hiệu lực, bản dữ liệu còn trong thiết bị không phải quyền đặt tiếp.

## 6. Chốt giỏ là chuyển cam kết có điều kiện, không chỉ đổi một nhãn

### 6.1. Xác định hợp đồng đầu vào của ý định chốt

Một yêu cầu chốt cần chỉ ra ít nhất:

- Giỏ nào và phiên bản nội dung nào được dùng.
- Những dòng, biến thể, lượng và cách giao nào thực sự được chọn.
- Bản giá và phân bổ ưu đãi nào khách đã đồng ý.
- Người mua/người hưởng nào được xét quyền.
- Định danh ý định đặt để tìm lại kết quả khi không biết yêu cầu trước đã xong hay chưa.

Định danh ý định không thay thế việc so nội dung. Cùng một ý định gửi lại với lượng hoặc địa chỉ khác không được âm thầm coi là đặt thêm, cũng không được trả một kết quả không khớp mà không giải thích xung đột. Cần từ chối hoặc yêu cầu một ý định mới sau khi kết quả ý định cũ đã được xác định.

### 6.2. Kiểm tra trước khi chấp nhận phải dùng cùng một bản quyết định

Ở mốc chấp nhận, cần đồng thời có căn cứ cho các điều kiện quan trọng: giỏ chưa kết thúc, phiên bản còn hợp lệ, giá và quyền đã được đồng ý, có đủ lượng có thể cam kết và không có đơn khác đã được chấp nhận cho cùng giỏ theo chính sách một giỏ một đơn.

“Đồng thời” ở đây là yêu cầu về **kết quả nghiệp vụ**, không bắt người phân tích chọn một công nghệ khóa cụ thể. Không được có cửa sổ mà hai yêu cầu đều nhận lời hứa món cuối, hoặc tạo đơn đã chấp nhận nhưng không có căn cứ giữ quyền bắt buộc. Nếu các bước nội bộ trải qua nhiều hệ thống, đặc tả vẫn phải nói kết quả nào được phép xác nhận và cách thu hồi những phần chưa tạo cam kết.

Một kết quả chốt thành công cần liên kết được:

`giỏ + phiên bản đã chấp nhận → ý định chốt → đơn → bản giá/quyền và lượng cam kết`

Đây là quan hệ truy vết, không phải chuỗi để sao chép mọi dữ liệu hiện tại sang nhau. Đơn cần giữ bản chốt của chính nó để những thay đổi của danh mục hay hạng khách sau đó không viết lại giá đã mua.

### 6.3. Khi chốt không thành công, có ba loại kết quả khác nhau

| Loại kết quả | Giỏ nên thế nào? | Khách được làm gì? | Điều không được làm |
|---|---|---|---|
| Thất bại đã xác định, chưa có đơn và giỏ còn hạn | Trở lại hoạt động theo bản hiện tại hoặc bản đã xét; thông báo rõ | Sửa lỗi, đồng ý báo giá mới rồi chốt một ý định phù hợp | Giữ mã hoặc lượng không còn lý do mà không có hạn |
| Chưa biết kết quả | Giữ trạng thái cần xác minh của cùng ý định | Tra cứu/gửi lại cùng ý định theo quy tắc | Cho đặt ý định mới và coi yêu cầu cũ chắc chắn thất bại |
| Giỏ hết hạn trước khi được chấp nhận | Hết hiệu lực sau phân xử; không tạo đơn mới từ giỏ ấy | Tạo giỏ mới có xét lại | Kéo dài chỉ vì tác vụ chốt đã bắt đầu sớm |

Nếu ý định đã được chấp nhận tạo O-18 trước hạn, việc phản hồi đến sau hạn không biến nó thành thất bại. Kết quả đã có phải thắng cách suy đoán dựa vào thời điểm nhận phản hồi. Nếu chưa có chấp nhận và tại mốc phân xử đã hết hạn thì không thể lùi thời điểm một cách ngầm định để tạo đơn.

### 6.4. Giỏ đã thành đơn không cần chờ đơn hoàn thành

Một đơn chờ trả trước vẫn là đơn đã được chấp nhận theo quy ước của bài. Giỏ nguồn ở trạng thái đã chuyển thành đơn, trong khi đơn quản lý hạn thanh toán và giữ hàng. Khi đơn hủy vì quá hạn trả, giỏ nguồn không tự mở lại. Tính lại từ dữ liệu hiện tại trên giỏ cũ sẽ làm mất ranh giới lịch sử giữa giao dịch đã được chấp nhận và một ý định mua mới.

## 7. Ví dụ hoàn chỉnh: một giỏ, hai cách kết thúc và tiền theo từng dòng

### 7.1. Dữ kiện và các chính sách được chọn cho ca chính

G-18 của khách KH-18 được tạo lúc 09:00, sửa nội dung thành công lần gần nhất lúc 09:12. Phiên bản cần chốt là 8; hạn giỏ 09:42. Giỏ không giữ hàng. Mọi thời điểm cùng ngày theo UTC+7.

Bản tính Q-8 đã được khách đồng ý và còn hợp lệ tại lúc chấp nhận trong nhánh thành công. Mã M100 giảm 100.000đ cho tổng tiền A và B, không áp cho C hoặc phí giao. Chính sách ca này bảo lưu phân bổ đã chốt khi khách trả một phần, không thu hồi mã theo ngưỡng. Đây là giả định của ví dụ, không phải quy tắc chung cho mọi chương trình.

| Dòng | SKU | Lượng | Đơn giá trước mã | Thành tiền trước mã | Phân bổ M100 | Tiền hàng phải trả |
|---|---|---:|---:|---:|---:|---:|
| L1 | A | 2 | 300.000đ | 600.000đ | 60.000đ | 540.000đ |
| L2 | B | 1 | 400.000đ | 400.000đ | 40.000đ | 360.000đ |
| L3 | C | 1 | 200.000đ | 200.000đ | 0đ | 200.000đ |
| Tổng | — | 4 | — | 1.200.000đ | 100.000đ | 1.100.000đ |

Phí giao khách trả là 30.000đ. Tổng cần thu: **1.130.000đ**. Mỗi đơn vị A mang 30.000đ giảm và 270.000đ tiền hàng phải trả. B mang 40.000đ giảm và 360.000đ phải trả. Không dùng giá B 400.000đ làm mặc định tiền hoàn.

Trong nhánh chấp nhận, lượng có thể cam kết đúng mốc đó là A:2, B:1, C:3. Cửa hàng giữ A:2, B:1, C:1 cho O-18 trong 15 phút từ 09:41 đến trước 09:56. Đây là hạn giữ của đơn, độc lập với hạn giỏ 09:42. Thu đủ trước hạn không giải phóng hàng cho người khác; lượng vẫn bị ràng buộc cho đơn cho đến xuất hoặc một quyết định giải phóng hợp lệ.

### 7.2. Nhánh A: chấp nhận trước hạn rồi trả một phần

| Mốc | Sự kiện | Trạng thái và quyền sửa giỏ | Cam kết hàng, quyền và tiền |
|---|---|---|---|
| T0, 09:35 | Khách xem phiên bản 8 | Hoạt động; xem không đổi hạn | Chưa giữ hàng; tổng dự kiến 1.130.000đ |
| T1, 09:40 | Gửi ý định I-18 cho G-18/v8/Q-8 | Đang chốt bản v8; không sửa bản đang xét | Đang phân xử, chưa được khẳng định có đơn |
| T2, 09:41 | Cửa hàng chấp nhận I-18 và tạo O-18 | Đã chuyển thành đơn; không chốt thêm | Giữ A:2/B:1/C:1; lượt M100 gắn một lần với O-18; tiền phải thu 1.130.000đ |
| T3, 09:43 | Trình duyệt nhận phản hồi hoặc gửi lại I-18 | Vẫn đã chuyển thành đơn dù qua hạn giỏ | Trả O-18; không thêm đơn, giữ, lượt hay nghĩa vụ thu |
| T4, 09:44 | Thu đủ 1.130.000đ thành công | Không đổi giỏ | O-18 đủ tiền; giữ hàng tiếp cho thực hiện đơn |
| T5, 09:50 | Xuất và giao đủ hàng | Giỏ vẫn là lịch sử đã thành đơn | Xuất A:2/B:1/C:1; kết thúc lượng giữ tương ứng, không trừ hai lần |
| T6 | Khách được nhận trả B theo chính sách | Không mở giỏ cũ | Duyệt hoàn 360.000đ; B nhận vào khu kiểm tra, chưa mặc định bán lại |
| T7 | Khoản hoàn B được xác nhận thành công | Không đổi giỏ | Tổng thu 1.130.000đ − hoàn 360.000đ = còn giữ 770.000đ |

770.000đ còn giữ khớp với A 540.000đ + C 200.000đ + phí giao 30.000đ. Phí không hoàn trong ca này vì quy tắc được chọn đã nói rõ; nếu lỗi của người bán có chính sách hoàn phí khác thì tách nhánh, không tự áp thêm lên ca trên. Một thông báo hoàn thành công gửi lại không làm số hoàn thành 720.000đ.

Khách muốn mua thêm sau T2 phải tạo giỏ khác. Không thêm C vào G-18 rồi coi O-18 tự có thêm hàng; đó sẽ là yêu cầu sửa đơn riêng, nếu doanh nghiệp hỗ trợ, với quy tắc và phê duyệt của chính đơn.

### 7.3. Nhánh B: chưa được chấp nhận trước hạn

Nhánh này bắt đầu lại từ G-18/v8 trước T1, độc lập với nhánh A. Ý định I-18 được nhận lúc 09:40 nhưng đến đúng 09:42 chưa có quyết định chấp nhận. Quyền giỏ đã hết theo khoảng mở ở mục 4. Không tạo O-18 mới từ giỏ đó, không tiêu M100 và không giữ A/B/C sau phân xử. Nếu có giữ tạm nội bộ trước khi biết thất bại thì phải giải phóng theo định danh của chính lần thử; ca này không cho phép xác nhận đơn nửa vời.

Khách được đề nghị tạo G-19 từ nội dung tham khảo của G-18. G-19 có danh tính và thời điểm tạo mới, phải kiểm tra lại sản phẩm, lượng, giá, M100, phí và căn cứ quyền tại hiện tại. Không sao chép Q-8 như một cam kết còn hiệu lực; không mang lượt mã hay giữ hàng của ý định cũ sang giỏ mới một cách ngầm định.

Nếu một bản ghi thu 1.130.000đ đến muộn trong nhánh không có đơn được chấp nhận, phải tìm nguồn và phân xử rõ khoản thu. Chính sách của nhánh minh họa là **không thực hiện đơn không được chấp nhận**, giữ tiền ở trạng thái cần xử lý và hoàn lại toàn bộ khoản thực nhận theo cùng hồ sơ, không tạo đơn mới hồi tố để che sai lệch. Chỉ báo đã hoàn khi có kết quả hoàn thành công. Không áp phép hoàn 360.000đ của B vì ở nhánh này không có giao dịch bán B đã được chấp nhận.

### 7.4. Hai người cùng mua B cuối cùng

Giả sử G-18 và G-20 đều thấy B còn 1, nhưng không giỏ nào giữ B khi xem. Tại chốt, chỉ một ý định được cam kết B. Nếu I-20 thắng trước, I-18 phải có kết quả thiếu hàng, không được xác nhận đủ toàn giỏ theo bản Q-8.

Trong chính sách một lần chấp nhận phải đủ toàn giỏ của ví dụ, thất bại thiếu B không được giữ A và C vô hạn, không tiêu M100 rồi để khách tự đoán. G-18 trở lại hoạt động nếu còn hạn sau phân xử; dòng B được giải thích rõ. Nếu đã hết hạn, kết quả là hết hiệu lực. Khách có thể sửa hoặc tạo giỏ mới theo đúng nhánh, nhưng không được hiểu “còn A và C” là đã đặt thành công hai dòng ấy.

### 7.5. Sản phẩm bàn giao: sổ quyết định vòng đời và hợp đồng nghiệm thu

Bộ bàn giao cho ca G-18 gồm bảng dòng ở mục 7.1, lịch T0–T7 ở mục 7.2 và các quy tắc dưới đây. Đơn vị nghiệm thu là **một kết quả phân xử cho một bản giỏ**, không phải số lần người mua bấm nút. Bộ này dùng đủ dữ kiện đã chốt để dựng lại kết quả mà không đọc giá hoặc hạng khách hiện tại.

| Quyết định cần lưu | Giá trị hoặc liên kết của ca chính | Điều kiện phải kiểm chứng |
|---|---|---|
| Đối tượng và đầu vào | KH-18; G-18/v8; Q-8; ý định I-18 | Người yêu cầu được tiếp cận giỏ và nội dung trùng bản khách đồng ý |
| Hiệu lực | Lần sửa hợp lệ 09:12; hạn giỏ 09:42; chấp nhận 09:41 | 09:41 trước 09:42; mốc nhận phản hồi 09:43 không thay mốc chấp nhận |
| Kết quả giỏ | Đã chuyển thành O-18 theo v8 | Mọi thiết bị có cùng kết quả cuối; không còn quyền sửa/chốt thêm trên G-18 |
| Chuyển giao hàng và quyền | Giữ A:2/B:1/C:1 cho O-18; M100 gắn một lần | Giỏ không giữ trước chốt; giữ của đơn không bị tác vụ hết hạn giỏ thu hồi |
| Bản tiền được chấp nhận | L1:540.000đ; L2:360.000đ; L3:200.000đ; phí:30.000đ | Cộng đúng 1.130.000đ; giảm 60.000/40.000 chỉ nằm trên A/B |
| Kết quả thực hiện | Thu đủ trước hạn giữ; xuất A:2/B:1/C:1 | Lượng giữ chuyển sang đã xuất, không vừa giữ vừa trừ khả dụng lần nữa |
| Hồ sơ sau bán | Một hồ sơ nhận trả B; một nghĩa vụ hoàn 360.000đ | Nhận B về khu kiểm tra không tự làm B bán lại; hoàn chờ và hoàn xong khác nhau |
| Kết thúc đối soát | Thu 1.130.000đ; hoàn thành công 360.000đ; ròng 770.000đ | Ròng bằng A+C+phí; G-18 vẫn đã thành đơn, không quay về hoạt động |

**Bốn lý do thiết kế:**

1. **Chọn mốc chấp nhận thay vì mốc trình duyệt nhận kết quả.** Hai đường truyền khác nhau không được tạo hai quyền mua khác nhau cho cùng quyết định đã có. Vì vậy phản hồi 09:43 dẫn về O-18; chỉ nhánh chưa chấp nhận mới bị chặn đúng 09:42.
2. **Tách kết thúc giỏ khỏi hết hạn giữ của đơn.** Sau 09:41, O-18 là chủ sở hữu cam kết. Nếu vẫn dùng hạn giỏ 09:42 để dọn giữ, hàng đã được hứa hợp lệ sẽ bị bán tiếp. Hạn 09:56 chỉ điều khiển nhánh đơn còn chờ thu theo chính sách; thu đủ 09:44 chuyển sang giữ cho thực hiện, không tự hết vào 09:56.
3. **Gắn ý định với cả phiên bản lẫn nội dung.** Chỉ có khóa I-18 chưa đủ: yêu cầu sửa lượng dưới cùng khóa là xung đột, không phải lần gửi lại hợp lệ. Quy tắc này ngăn trả nhầm kết quả hoặc âm thầm nhân một giao dịch mới.
4. **Lưu phân bổ từng dòng ở đơn thay vì tái tính từ giỏ.** B được trả theo 360.000đ đã mua, không theo 400.000đ niêm yết hiện tại. Khi giỏ đã kết thúc, tiền thu/hoàn vẫn diễn ra ở đơn; không cần mở giỏ lại để giải thích 770.000đ tiền ròng.

| Mã | Given — dữ kiện trước thao tác | When — sự kiện | Then — kết quả nhìn thấy và sổ phải khớp |
|---|---|---|---|
| CS-G1 | G-18/v8 còn hạn, Q-8 đã đồng ý, đủ A:2/B:1/C:1 | I-18 được chấp nhận lúc 09:41 | Một O-18, G-18 thành đơn, giữ đúng lượng một lần, cần thu 1.130.000đ |
| CS-G2 | CS-G1 đã xảy ra; trình duyệt chưa nhận phản hồi | Gửi lại I-18 cùng nội dung lúc 09:43 | Tìm O-18 dù đã qua hạn giỏ; không thêm đơn, giữ, lượt M100 hoặc nghĩa vụ thu |
| CS-G3 | O-18 thu đủ 09:44, hàng chưa xuất | Tác vụ hết hạn G-18 chạy lúc 09:45 | Không đổi kết quả giỏ và không giải phóng giữ của O-18; hàng vẫn dành cho thực hiện đơn |
| CS-G4 | CS-G3, sau đó đã giao đủ; B được nhận trả đúng một lần | Khoản hoàn B được duyệt nhưng chưa có kết quả chuyển tiền | Quyền hoàn 360.000đ đang xử lý, chưa thông báo đã hoàn; không tạo lại nghĩa vụ khi gửi lại hồ sơ |
| CS-G5 | CS-G4, khoản hoàn có kết quả thành công | Cùng kết quả ấy đến hai lần | Tổng hoàn thành công chỉ 360.000đ, ròng 770.000đ; giỏ vẫn thành đơn |
| CS-G6 | Nhánh độc lập từ trước T1: chưa có chấp nhận; giỏ đến đúng 09:42 | Phân xử I-18 | Không có đơn mới hay quyền giữ; giỏ hết hiệu lực dù tác vụ dọn chưa chạy; có thể tạo giỏ mới để xét lại |
| CS-G7 | Nhánh độc lập: I-20 đã cam kết B cuối; G-18 còn hạn và I-18 chưa tạo đơn | Phân xử I-18 dựa Q-8 | Không chấp nhận thiếu B như đủ toàn giỏ; không tiêu M100 hoặc giữ A/C vô hạn; cho sửa đúng bản khi thất bại đã xác định |
| CS-G8 | Tiếp riêng CS-G6, thực nhận muộn 1.130.000đ và chính sách không thực hiện đơn chưa chấp nhận | Đối soát khoản thực nhận | Liên kết một hồ sơ xử lý và hoàn toàn bộ 1.130.000đ; chờ xác nhận mới ghi hoàn xong, không hồi tố tạo O-18 |

CS-G1 đến CS-G5 nối tiếp ca thành công. CS-G6/CS-G8 là chuỗi không chấp nhận riêng; CS-G7 là nhánh tranh hàng khác. Không cộng tiền thực nhận hoặc lượng B giữa các nhánh. Một kiểm thử đạt phải so cả trạng thái cuối, quyền thao tác, lượng giữ và sổ tiền, không chỉ nhìn thông báo thành công.

## 8. Hết hiệu lực, bỏ giỏ và khôi phục nội dung cũ

### 8.1. Hết hiệu lực là chấm dứt quyền dùng giỏ cũ để đặt

Khi hết hạn, cần nói rõ các quyền còn lại: xem nội dung lịch sử, xem lý do không đặt được, tạo giỏ mới từ các dòng còn bán. Hết hiệu lực không bắt buộc xóa vật lý ngay, cũng không có nghĩa có quyền giữ dữ liệu mãi; thời hạn lưu và quyền tiếp cận thuộc chính sách lưu dữ liệu của doanh nghiệp.

Nếu giỏ có giữ tạm, việc hết hiệu lực phải kích hoạt hoặc liên kết quyết định giải phóng. Nhưng không được giải phóng theo nhãn giỏ những lượng đã chuyển sang một đơn được chấp nhận. Mỗi chỗ giữ cần biết đối tượng nào đang sở hữu nó ở hiện tại. Một tác vụ dọn giỏ trễ không được lấy lại B của O-18 chỉ vì G-18 có ngày hết hạn cũ.

### 8.2. Khách bấm bỏ giỏ trong lúc đang chốt

Không thể hứa “đã bỏ, chắc chắn không có đơn” nếu một ý định đang có khả năng được chấp nhận. Cần phân xử kết quả của cùng ý định:

- Nếu chưa có đơn và thao tác đóng thắng trong quy tắc phân xử, giỏ đóng, ý định chốt không được chấp nhận sau đó.
- Nếu đơn đã được chấp nhận, phản hồi phải dẫn đến O-18 và giải thích rằng hủy đơn là bước khác.
- Nếu chưa biết, hiển thị đang xác minh; không tạo cả xác nhận bỏ giỏ lẫn xác nhận đơn mà không có cách giải thích thứ tự.

Một thiết kế có thể không cho bấm bỏ khi đang chốt và chỉ cho tra cứu kết quả. Thiết kế khác cho gửi yêu cầu hủy ý định. Cả hai đều phải có quy tắc thắng rõ; không dùng hành vi nút trên màn hình thay cho quyết định ở phía nghiệp vụ.

### 8.3. Khôi phục nên là sao chép dự kiến, không sao chép quyền

Khi tạo G-19 từ G-18 đã hết hiệu lực, có thể giữ liên kết nguồn để khách hiểu đang mua lại. Những gì được sao chép là ý định tham khảo: SKU, biến thể, lượng mong muốn và các lựa chọn còn có nghĩa. Những gì phải xét lại gồm khả năng bán, tồn có thể cam kết, giá, mã, điểm, hạng khách, địa chỉ, dịch vụ giao và phí.

Mặt hàng ngừng bán cần được chỉ rõ thay vì lặng lẽ bỏ khỏi tổng. Nếu lượng cũ lớn hơn giới hạn mua hiện tại, khách cần biết lượng nào được giữ lại và lý do thay đổi. Tạo giỏ mới không được tự động trừ điểm, tiêu mã hoặc thu tiền chỉ vì giỏ nguồn từng có những quyền ấy.

Nếu đơn nguồn đã hủy, “mua lại” vẫn là giỏ mới. Tránh tên gọi “mở lại đơn cũ” khi thực tế hệ thống đang tạo một giao dịch mới với giá và quyền hiện tại.

## 9. Đồng thời, yêu cầu lặp và sự kiện đến muộn làm lộ ranh giới vòng đời

### 9.1. Chốt và sửa cùng lúc

Nếu sửa v8 thành v9 thắng trước mốc chấp nhận, I-18 dựa v8 phải bị từ chối hoặc đòi xác nhận lại theo chính sách. Nếu I-18 đã được chấp nhận cho v8, sửa muộn không được đổi O-18. Có thể tạo giỏ mới từ mong muốn bổ sung, nhưng phải cho khách biết đó không phải thay đổi của đơn vừa chốt.

Không được chấp nhận đơn theo v8 nhưng ghi nhãn giỏ là v9 đã chốt, bởi vận hành sẽ không tìm được lý do vì sao đơn thiếu hoặc thừa hàng. Kết quả phải có bằng chứng bản nào đã thắng.

### 9.2. Hết hạn và chấp nhận cùng lúc

Mốc chấp nhận dùng thời gian có thẩm quyền và thứ tự phân xử. Bắt đầu checkout lúc 09:40 không đủ để được chấp nhận sau 09:42 nếu không có chính sách bảo lưu riêng. Ngược lại, đơn đã được chấp nhận 09:41 không bị tác vụ hết hạn lúc 09:42 lấy lại.

Tiêu chí cần nghiệm thu là chỉ có một kết quả cuối cho giỏ: đã chuyển thành một đơn, hoặc không còn quyền chốt. Hệ thống có thể còn trạng thái nội bộ tạm thời, nhưng không được hiển thị hai lời hứa mâu thuẫn cho khách và bộ phận thực hiện.

### 9.3. Cùng ý định gửi lại và ý định mới khác nhau

Gửi lại I-18 với cùng nội dung phải tìm lại cùng kết quả hoặc tiến độ. Nếu giỏ đã thành O-18, cả khi I-18 được gửi từ thiết bị khác sau hạn vẫn trả liên kết O-18, không báo “giỏ hết hạn, thử đặt lại” làm khách đặt trùng.

Một ý định mới I-19 cho giỏ đã thành đơn phải bị từ chối theo chính sách một giỏ một đơn. Một ý định mới cho giỏ hoạt động sau thất bại đã xác định chỉ được tạo khi không còn cam kết treo của ý định cũ. Nhận diện ý định không thay cho kiểm tra sở hữu và quyền truy cập của người yêu cầu.

### 9.4. Hạn giữ của đơn hết và tiền đến muộn

Sau khi G-18 thành đơn, hạn giỏ không còn điều khiển giữ hàng. Nếu O-18 chưa được thu đủ đến 09:56 theo chính sách giữ 15 phút, đơn có thể giải phóng hàng và chuyển sang trạng thái không tiếp tục thực hiện. Khi tiền đến muộn, phải áp chính sách của đơn: kiểm tra lại khả năng thực hiện nếu được phép, hoặc hoàn khoản thực nhận nếu không thực hiện. Không tự mở G-18 và không tự phục hồi chỗ giữ B khi người khác đã nhận lời hứa B.

Tình huống này khác nhánh B ở mục 7: ở đây từng có một đơn được chấp nhận, còn nhánh B không có. Dữ liệu và thông báo cần giữ được khác biệt, dù kết quả có thể cùng là không giao và hoàn tiền.

### 9.5. Sự kiện cũ không được ghi đè trạng thái mới

Thông báo “giỏ đang hoạt động” được tạo trước T2 nhưng đến màn hình sau T3 không được kéo giỏ đã thành đơn về hoạt động. Tương tự, kết quả sửa cũ không được hạ phiên bản hiện tại. Mỗi phản hồi cần đủ căn cứ để biết có thuộc bản đang xem và còn mới hơn trạng thái đã biết hay không.

Không yêu cầu người học chọn giao thức kỹ thuật. Yêu cầu nghiệp vụ là trạng thái cuối và cam kết không bị đảo bởi thông tin cũ, đồng thời vẫn có lịch sử để giải thích thứ tự đã xảy ra.

## 10. Dữ liệu và sơ đồ để người mua, vận hành và đối soát cùng hiểu

### 10.1. Bộ dữ liệu tối thiểu theo quyết định

| Nhóm dữ kiện | Cần giữ hoặc liên kết | Dùng để trả lời |
|---|---|---|
| Danh tính và quyền tiếp cận | Mã giỏ, chủ thể, căn cứ tiếp cận; liên kết giỏ nguồn nếu sao chép | Người đang hỏi có được xem/sửa không? Đây có phải giỏ mới không? |
| Thời gian | Lúc tạo, lần hoạt động hợp lệ, hạn và căn cứ múi giờ | Vì sao giỏ còn hoặc hết hiệu lực? |
| Nội dung | Phiên bản, mã dòng, biến thể, lượng chọn mua, lựa chọn giao liên quan | Khách đã định mua chính xác những gì? |
| Giá và quyền | Bản tính, căn cứ điều kiện, phân bổ giảm, tiền theo dòng, phí, sự đồng ý | Vì sao phải trả tổng này? Hoàn một đơn vị theo căn cứ nào? |
| Ý định và kết quả | Mã ý định, bản đầu vào, trạng thái phân xử, mã đơn nếu có | Gửi lại có tạo đơn khác không? Có được thử mới chưa? |
| Cam kết tài nguyên | Liên kết giữ hàng, lượt mã, điểm hoặc quyền khác và chủ sở hữu hiện tại | Phần nào cần giải phóng, phần nào đã thuộc đơn? |
| Kết thúc | Sự kiện chấp nhận/hết hạn/bỏ, lý do và quan hệ tiếp tục | Giỏ kết thúc thế nào, khách nên đi đâu tiếp? |

Đây là dữ liệu phục vụ quyết định, không phải lý do thu thập mọi thông tin cá nhân. Giao diện khách không cần hiển thị các định danh nội bộ của người khác hoặc chi tiết kiểm tra không liên quan; cần hiển thị kết quả và nguyên nhân có thể hành động.

### 10.2. Sơ đồ quyết định rút gọn

```mermaid
flowchart TD
    A["Giỏ đang hoạt động"] --> B{"Có yêu cầu chốt?"}
    B -->|"Chưa"| C{"Đã tới hạn hoặc bỏ giỏ?"}
    C -->|"Chưa"| A
    C -->|"Tới hạn"| D["Hết hiệu lực; chỉ xem hoặc tạo giỏ mới"]
    C -->|"Bỏ hợp lệ"| E["Đã bỏ theo yêu cầu"]
    B -->|"Có"| F["Ghi nhận một ý định và bản được đồng ý"]
    F --> G{"Đã có kết quả cho ý định?"}
    G -->|"Có đơn"| H["Trả cùng đơn; giỏ đã chuyển thành đơn"]
    G -->|"Chưa rõ"| I["Tiếp tục xác minh cùng ý định"]
    I --> G
    G -->|"Chưa được chấp nhận"| J{"Còn hạn, đúng bản, đủ hàng và quyền?"}
    J -->|"Đủ"| K["Chấp nhận một đơn và chuyển cam kết"]
    K --> H
    J -->|"Hết hạn"| D
    J -->|"Lỗi đã xác định, còn hạn"| L["Giải phóng phần chưa cam kết; báo lỗi có thể sửa"]
    L --> A
    H --> M["Theo dõi thu, giữ, giao, hủy hoặc hoàn ở đơn"]
```

Sơ đồ tóm tắt kết quả nghiệp vụ, không mô tả cơ chế đồng bộ hệ thống. Nhánh quay lại hoạt động chỉ áp dụng khi thất bại đã xác định, chưa có đơn và giỏ còn hạn. “Chưa rõ” phải tìm bằng chứng, không tự đổi thành thất bại để làm sơ đồ chạy tiếp.

### 10.3. Thông báo phải cho biết hành động tiếp theo

Thay vì “Lỗi giỏ”, dùng một kết quả đủ ngắn nhưng có nghĩa: “B đã hết trước khi đơn được chấp nhận. Chưa tạo đơn và chưa thu tiền. Bạn có thể sửa giỏ còn hiệu lực.” Nếu chưa biết đã thu hay chưa thì không được dùng câu khẳng định chưa thu; thông báo phải phản ánh đang xác minh và dẫn về cùng hồ sơ.

Với kết quả đã thành đơn: “Đơn O-18 đã được tạo từ giỏ này” tốt hơn “giỏ không hợp lệ”. Với giỏ hết hạn: giải thích có thể tạo giỏ mới và giá/quyền sẽ được kiểm tra lại, không hứa giữ mọi giá cũ. Từ ngữ chính xác giảm khả năng khách tự đặt lặp khi đang chờ.

## 11. Ma trận tiêu chí nghiệm thu theo kết quả quan sát được

Các ca độc lập phải khởi tạo lại đúng trạng thái gốc; không cộng số tiền hoặc tồn của ca này sang ca khác. Một số ca dưới đây là chuỗi nối tiếp và được ghi rõ để tránh hiểu sai.

| Mã | Dữ kiện và sự kiện | Kết quả bắt buộc quan sát được |
|---|---|---|
| GH01 | Tạo giỏ mới lúc 09:00 theo chính sách 30 phút | Có một mã giỏ hoạt động, hạn 09:30; giỏ chưa giữ hàng |
| GH02 | Sửa thành công lúc 09:12 | Tăng phiên bản theo thay đổi; hạn thành 09:42; dòng và tổng dùng cùng bản |
| GH03 | Tải lại lúc 09:35 sau GH02 | Hạn vẫn 09:42; không tự tạo giỏ hoặc giữ hàng mới |
| GH04 | Sửa thất bại hoặc gửi lại cùng thao tác sửa đã áp dụng | Không gia hạn như một thay đổi mới và không tăng lượng lặp |
| GH05 | Báo giá hết lúc 09:39, giỏ còn đến 09:42 | Giỏ chưa bị kết thúc chỉ vì giá hết; cần tính lại và đồng ý theo chính sách |
| GH06 | Chốt đúng 09:42, chưa từng có chấp nhận | Không tạo đơn mới; giỏ hết hiệu lực dù tác vụ dọn chưa chạy |
| GH07 | Chấp nhận G-18/v8/Q-8 lúc 09:41 | Một O-18; giỏ thành đơn; giữ A:2/B:1/C:1 và gắn M100 một lần |
| GH08 | Tiếp GH07, phản hồi mất và I-18 gửi lại 09:43 | Trả O-18 hoặc tiến độ của chính I-18; không thêm đơn, lượng giữ, lượt hoặc khoản cần thu |
| GH09 | Cùng I-18 nhưng nội dung được thay thành lượng khác | Phát hiện xung đột; không âm thầm tạo đơn bổ sung hoặc ghi đè O-18 |
| GH10 | Ý định mới cho giỏ đã thành đơn | Không chấp nhận đơn thứ hai; cung cấp liên kết kết quả đã có phù hợp quyền tiếp cận |
| GH11 | Sửa thành v9 thắng trước chấp nhận ý định dựa v8 | Không chấp nhận bản v8 như thể vẫn là bản hiện tại đã được đồng ý |
| GH12 | Chấp nhận v8 thắng trước sửa muộn | O-18 giữ bản v8; sửa muộn không thay đơn; giỏ không hoạt động lại |
| GH13 | Hai giỏ cùng yêu cầu B cuối | Chỉ một cam kết B; giỏ thua có kết quả thiếu rõ ràng, không xác nhận toàn giỏ hoặc tiêu M100 trái quy tắc |
| GH14 | Thất bại thiếu B đã xác định lúc 09:41, chưa có đơn | Giải phóng phần chưa cam kết; giỏ còn hạn có thể sửa; không để giữ A/C vô hạn |
| GH15 | Chưa biết kết quả đặt sau hết thời gian chờ màn hình | Chỉ tra cứu cùng ý định; không coi chắc chắn thất bại và mời đặt trùng |
| GH16 | Tác vụ hết hạn chạy sau khi GH07 đã thành công | Không chuyển giỏ thành hết hiệu lực thay cho kết quả đã thành đơn, không lấy lại giữ của O-18 |
| GH17 | Bỏ giỏ cạnh tranh với chốt | Có một kết quả phân xử; nếu đã có đơn thì dẫn về đơn và quy trình hủy riêng |
| GH18 | Tạo giỏ mới từ giỏ đã hết hạn | Mã mới; xét lại giá, quyền, lượng, phí; không sao chép giữ hoặc tự tiêu mã/điểm |
| GH19 | Tài khoản mở giỏ đã thành đơn trên thiết bị khác | Nhìn cùng kết quả O-18 theo quyền truy cập, không đặt mới từ bản lưu cũ |
| GH20 | Đăng nhập/gộp được gửi lại | Không cộng lượng hai lần; giỏ nguồn/đích và quyền đang sở hữu không mâu thuẫn |
| GH21 | Tiếp GH07, đơn chưa thu và hết hạn giữ lúc 09:56 | Xử lý theo vòng đời đơn, giải phóng đúng giữ; giỏ nguồn không mở lại |
| GH22 | Không có đơn được chấp nhận nhưng thực nhận muộn 1.130.000đ trong nhánh B | Không tự giao hoặc tạo đơn hồi tố; theo dõi và hoàn toàn bộ khoản thực nhận một lần theo chính sách nhánh |
| GH23 | Chuỗi nhánh A: thu 1.130.000đ, giao đủ, nhận trả B hợp lệ | Duyệt và hoàn thành 360.000đ một lần; còn giữ 770.000đ; giỏ vẫn thành đơn |
| GH24 | Sau GH23, cùng kết quả hoàn đến lại hoặc phản hồi hoạt động cũ đến muộn | Không hoàn thêm, không hồi sinh giỏ, không hạ phiên bản hoặc xóa liên kết đơn |

Ma trận cần chạy cùng điều kiện tiền chưa thu, thu chờ và thu thành công khi các điều kiện đó ảnh hưởng kết quả. Ví dụ không được chép thông báo “chưa thu tiền” từ GH14 sang một ca đã thực nhận nhưng đang đối soát. Các ca thời gian cần có ngay trước hạn, đúng hạn và sau hạn với cùng nguồn thời gian, không chỉ đổi giờ trên máy người kiểm thử.

## Lỗi thường gặp và cách sửa

| Sai lầm | Biểu hiện hoặc hệ quả | Cách đặc tả lại |
|---|---|---|
| Đồng nhất giỏ với phiên đăng nhập | Đăng xuất làm mất giỏ, hoặc đăng nhập tạo trùng ngoài ý muốn | Tách danh tính giỏ, chủ thể và quy tắc tiếp cận/tiếp tục |
| Xem giỏ là giữ hàng | Nhiều khách cùng thấy món cuối đều được hứa giao | Nói rõ giỏ không giữ trong ca mặc định; chỉ xác nhận khi đủ điều kiện cam kết |
| Không định nghĩa “30 phút” | Mỗi lần xem hoặc sửa lỗi cũng gia hạn, các nhóm hiểu khác nhau | Chọn mốc bắt đầu, hoạt động hợp lệ, điều kiện biên và hạn trần nếu có |
| Dùng tác vụ dọn làm căn cứ còn hạn | Giỏ quá hạn vẫn đặt được do tác vụ chạy chậm | Kiểm tra hạn tại quyết định nghiệp vụ, độc lập với việc xóa dữ liệu |
| Lấy hạn báo giá làm hạn giỏ | Không thể sửa giỏ dù chỉ giá cần tính lại, hoặc giỏ chết được đặt tiếp | Giữ các đồng hồ và quan hệ bảo lưu riêng |
| Ghi đè từ tab cũ | Mất lượng mới hoặc đặt theo giá không cùng bản dòng | Kiểm tra phiên bản; quy định xung đột và bản khách đồng ý |
| Timeout nghĩa là thất bại | Khách đặt lại tạo hai đơn và bị thu hai lần | Có trạng thái chưa biết; tra cùng ý định trước khi cho thử mới |
| Cùng khóa ý định thì bỏ qua nội dung | Yêu cầu lượng mới nhận kết quả của lượng cũ không được giải thích | So định danh cùng dấu vết nội dung; báo xung đột thay vì đặt thêm |
| Chỉ khóa màn hình | Thiết bị khác vẫn sửa/chốt cùng giỏ | Đặt quy tắc phân xử trên chính đối tượng và cam kết, không phụ thuộc nút |
| Hết hạn giỏ giải phóng mọi giữ cùng nguồn | Lấy lại hàng đã thuộc đơn được chấp nhận | Chuyển quyền sở hữu giữ rõ ràng; dọn theo chủ sở hữu hiện tại |
| Đơn hủy tự mở giỏ cũ | Giá, quyền và lịch sử của lần mua mới lẫn vào lần cũ | Mua lại bằng giỏ mới và xét lại các điều kiện |
| Chỉ lưu tổng phải thu | Không biết hoàn B 360.000đ hay 400.000đ | Lưu bản chốt và phân bổ tới dòng/đơn vị cần xử lý |
| Bỏ giỏ được xác nhận ngay khi chốt còn treo | Vừa báo không có đơn vừa giao hàng sau đó | Phân xử cùng ý định; nếu đã có đơn dùng quy trình hủy của đơn |
| Sự kiện cũ ghi đè kết quả cuối | Giỏ thành đơn quay lại hoạt động hoặc hoàn thành tiền hai lần | Giữ thứ tự/căn cứ bản; trạng thái cuối và nghĩa vụ tiền không bị đảo bởi phản hồi cũ |

Cách sửa không phải thêm thật nhiều nhãn trạng thái. Nếu nhãn mới không thay đổi quyền thao tác, chủ sở hữu cam kết hoặc nghĩa vụ quan sát được thì có thể chỉ cần một thuộc tính hoặc sự kiện. Ngược lại, nếu hai trường hợp cần hành động khác nhau mà vẫn dùng một nhãn chung không có dữ liệu phân biệt, người dùng và vận hành sẽ phải tự đoán.

## Bài thực hành

Tự giải trước khi mở đáp án. Bốn bài độc lập; chỉ cộng các sự kiện được ghi là nối tiếp trong cùng một bài. Các chính sách của đề bài là giả định học tập, không phải cam kết mặc định cho mọi cửa hàng.

### Bài 1. Biên hết hạn không phụ thuộc lúc tác vụ dọn chạy

Giỏ G-51 được tạo lúc 10:00, hạn trượt 20 phút theo lần sửa thành công. Xem hoặc yêu cầu sửa thất bại không gia hạn. Khoảng hợp lệ có điều kiện `t < expiresAt`. Các sự kiện cùng ngày, UTC+7:

- 10:08: sửa lượng thành công.
- 10:18: chỉ tải lại trang.
- 10:26: yêu cầu sửa bị từ chối vì lượng vượt giới hạn.
- 10:28: yêu cầu chốt đến mốc phân xử, chưa có chấp nhận trước đó.
- Tác vụ đánh dấu hết hạn trong dữ liệu chạy lúc 10:31.

Yêu cầu:

1. Xác định hạn sau từng sự kiện trước 10:28.
2. Cho biết lúc 10:28 có được tạo đơn mới không và vì sao.
3. Đề xuất cách tiếp tục nếu khách vẫn muốn mua cùng sản phẩm.
4. Tách một biến thể: nếu đã chấp nhận 10:27 nhưng phản hồi đến 10:29, khách phải được thấy kết quả nào?

<details>
<summary>Đáp án đối chiếu bài 1</summary>

1. Lúc tạo, hạn 10:20. Sửa thành công 10:08 đưa hạn đến 10:28. Tải lại 10:18 và sửa thất bại 10:26 đều không đổi hạn, vẫn 10:28.
2. Không tạo đơn mới từ G-51 đúng 10:28 vì khoảng hợp lệ không gồm điểm kết thúc. Tác vụ dọn lúc 10:31 chỉ ghi nhận/dọn trạng thái; không gia hạn nghiệp vụ thêm ba phút.
3. Cho tạo giỏ G-52 hoặc định danh mới tương đương từ nội dung tham khảo, xét lại biến thể, lượng được mua, giá, quyền và phí. Không coi báo giá hoặc quyền cũ là đã bảo lưu; cần sự đồng ý mới khi kết quả thay đổi.
4. Đây là nhánh độc lập. Đơn đã được chấp nhận trước hạn nên phản hồi 10:29 phải dẫn đến cùng đơn; tra cứu hoặc gửi lại cùng ý định không tạo đơn mới và không báo hết hạn để mời đặt lại.

</details>

### Bài 2. Một ý định chốt, một khoản hoàn theo bản đã mua

Giỏ G-62/v4 có hai dòng hàng và phí giao. Mã giảm 80.000đ phân bổ theo tỷ trọng tiền hàng cho cả hai dòng. Giá và phân bổ được bảo lưu khi trả một phần; không thu hồi mã. Phí giao không hoàn ở ca trả này.

| Dòng | Lượng | Đơn giá trước mã | Thành tiền trước mã |
|---|---:|---:|---:|
| X | 2 | 250.000đ | 500.000đ |
| Y | 1 | 300.000đ | 300.000đ |

Phí giao khách trả 20.000đ. Giỏ không giữ hàng trước chốt. I-62 được chấp nhận một lần khi giỏ còn hạn, tạo O-62, nhưng phản hồi bị mất. Khách gửi lại I-62 với cùng nội dung sau hạn giỏ. Sau đó O-62 thu đủ, giao đủ và được duyệt trả một đơn vị X; kết quả hoàn thành công đến hai lần.

Yêu cầu:

1. Lập phân bổ mã, tiền từng dòng, từng X và tổng cần thu.
2. Nêu kết quả khi gửi lại I-62 sau hạn giỏ và số lượng cam kết phải có.
3. Tính tiền hoàn một X và tiền ròng còn giữ sau hoàn thành công.
4. Xác định giỏ nguồn có trở lại hoạt động sau trả hàng không; đề xuất nếu khách muốn mua thêm Y.

<details>
<summary>Đáp án đối chiếu bài 2</summary>

1. Tổng tiền hàng 800.000đ. X nhận 50.000đ giảm, còn 450.000đ cho hai đơn vị, mỗi X giảm 25.000đ và phải trả 225.000đ. Y nhận 30.000đ giảm, còn 270.000đ. Tổng hàng 720.000đ; cộng phí 20.000đ, cần thu 740.000đ.
2. I-62 đã tạo O-62 trước hạn nên gửi lại trả cùng O-62 hoặc trạng thái của chính ý định đó, không tạo đơn mới. Lượng cam kết cho O-62 là X:2/Y:1 một lần, không thành X:4/Y:2 vì gửi lại. Hạn giỏ không xóa kết quả chấp nhận đã có.
3. Một X được hoàn 225.000đ, không phải giá trước mã 250.000đ. Hai thông báo cho cùng khoản hoàn chỉ ghi một kết quả. Tiền ròng: 740.000 − 225.000 = 515.000đ, khớp một X 225.000 + Y 270.000 + phí 20.000.
4. G-62 vẫn đã chuyển thành đơn. Muốn mua thêm Y thì tạo giỏ mới và xét điều kiện hiện tại; không thêm Y vào giỏ nguồn rồi tự sửa O-62.

</details>

### Bài 3. Hai tab, món cuối và kết quả chưa biết

Giỏ G-73/v5 của khách N có A:1 và B:1; G-74 của khách M cũng có B:1. Cả hai giỏ chưa giữ hàng. Kho chỉ có một B có thể cam kết. Chính sách yêu cầu đủ toàn giỏ mới chấp nhận một đơn; một giỏ chỉ tạo một đơn. Chốt dùng đúng phiên bản đã được đồng ý. Các ca sau độc lập với nhau:

- Ca A: tab thứ nhất của N sửa G-73 thành v6 trước khi ý định I-73 dựa v5 được chấp nhận.
- Ca B: I-73 chấp nhận v5 trước; một phản hồi sửa v6 cũ đến sau đó.
- Ca C: ý định của M cam kết B cuối trước; I-73 được xác định chưa tạo đơn và giỏ N vẫn còn hạn.
- Ca D: N chờ quá lâu nhưng chưa xác định I-73 có tạo đơn hay không, rồi bấm “đặt lần nữa”.

Yêu cầu:

1. Với mỗi ca, nêu kết quả giỏ và hành động tiếp theo được phép.
2. Viết ba điều kiện không được vi phạm về số đơn, lượng B và quyền sửa.
3. Thêm một nhánh của ca D: sau tra cứu thấy một đơn đã được chấp nhận trước hạn nhưng chưa thu tiền, rồi hết hạn giữ của đơn. Xác định trách nhiệm xử lý nằm ở giỏ hay đơn.

<details>
<summary>Đáp án đối chiếu bài 3</summary>

1. Ca A: không chấp nhận v5 như bản còn được đồng ý hiện tại; trả xung đột và cho N xem/xác nhận bản phù hợp, với điều kiện giỏ còn hạn và ý định cũ đã được phân xử. Ca B: giỏ đã chuyển thành đơn theo v5; phản hồi sửa cũ không được đổi đơn hay hồi sinh giỏ. Ca C: không chấp nhận đủ G-73; không tiêu quyền hoặc giữ A vô hạn trong nhánh thất bại. Giỏ còn hạn có thể hoạt động lại, B báo thiếu, khách được sửa và xác nhận lại. Ca D: tiếp tục tra cứu/gửi lại cùng ý định và nội dung; chưa được coi là thất bại để tạo ý định đặt độc lập có thể trùng.
2. Mỗi giỏ chỉ liên kết tối đa một đơn đã chấp nhận theo chính sách này; tổng lượng B cam kết từ nguồn một đơn vị không vượt 1; bản giỏ đã chuyển thành đơn không được sửa để thay đổi cam kết đó. Quyền sửa lại chỉ xuất hiện khi thất bại chưa tạo đơn đã xác định và giỏ còn hạn.
3. Đây là xử lý vòng đời đơn và chỗ giữ thuộc đơn. Đơn phân xử hết hạn, giải phóng đúng lượng và xử lý tiền đến muộn theo chính sách đã công bố. Giỏ nguồn vẫn đã thành đơn; không mở lại giỏ, không tự hồi phục giữ B từ người mua khác, không suy ra có khoản hoàn khi chưa thực thu.

</details>

### Bài 4. Thiết kế hai kết thúc của một giỏ qua hai hạn khác nhau

Ca này độc lập với ba bài trước. G-84 được tạo 14:00, sửa hợp lệ cuối 14:10, hạn trượt 30 phút; xem hoặc gửi lại không gia hạn. Dùng điều kiện còn hạn là thời điểm quyết định nhỏ hơn hạn. Mọi giờ cùng ngày, UTC+7. G-84/v6 có P:2, mỗi P 180.000đ; Q:1 giá 420.000đ; mã M78 giảm 78.000đ theo tỷ trọng tiền P/Q; phí 20.000đ không được mã giảm. Bảo lưu phân bổ khi trả một phần, không hoàn phí ở ca trả này. Q-6 còn hợp lệ đến trước 14:38 và đã được khách đồng ý.

I-84 được gửi lúc 14:37, chấp nhận v6/Q-6 lúc 14:37:30, tạo O-84 và giữ P:2/Q:1 trong 15 phút từ lúc chấp nhận. Không giữ từ giỏ. Phản hồi bị mất; 14:41 khách gửi lại cùng ý định. Kho chỉ có một Q, đã thuộc giữ của O-84. Khi đơn thu đủ đúng hạn, giữ chuyển sang phục vụ thực hiện đơn và không tự giải phóng vì hết cửa sổ chờ thu.

- **Nhánh A nối tiếp:** thu đủ lúc 14:45, giao đủ; sau đó nhận trả một P hợp lệ và khoản hoàn của hồ sơ ấy thành công hai thông báo giống nhau.
- **Nhánh B thay thế từ sau chấp nhận:** chưa có khoản thu thành công nào đến đúng hạn giữ, cửa hàng xác nhận dừng thực hiện và giải phóng; Q được cam kết cho đơn khác. 14:54 thực nhận đủ tiền muộn. Chính sách nhánh không tái khởi động đơn dừng thực hiện mà hoàn toàn bộ khoản thực nhận.

Yêu cầu đầu ra:

1. Tính hạn giỏ và hạn chờ thu/giữ của O-84; quyết định nút sửa/chốt G-84 ở 14:41 và kết quả gửi lại I-84.
2. Lập tiền gốc, giảm, tiền từng dòng/từng P và tổng cần thu; nêu bản dữ kiện phải lưu theo O-84.
3. Đối chiếu nhánh A: tiền hoàn, tiền ròng và trạng thái giỏ sau hai thông báo hoàn. Nêu tác động của mốc hết cửa sổ chờ thu đối với đơn đã đủ tiền.
4. Đối chiếu nhánh B: ai sở hữu Q sau giải phóng, nghĩa vụ xử lý 14:54, khi nào được báo hoàn xong và có mở giỏ lại không.
5. Viết tối thiểu năm tiêu chí Given–When–Then cho gửi lại sau hạn giỏ, hết hạn báo giá sau chấp nhận, tác vụ dọn giỏ, tranh Q cuối và tiền muộn. Phân biệt ca nối tiếp với ca độc lập.

<details>
<summary>Đáp án đối chiếu bài 4</summary>

1. Hạn giỏ là 14:40; cửa sổ chờ thu/giữ của đơn kết thúc 14:52:30. Chấp nhận 14:37:30 hợp lệ vì trước cả 14:40 và 14:38. 14:41 G-84 đã chuyển thành đơn nên không sửa/chốt mới; cùng I-84 phải trả O-84 hoặc tiến độ chính ý định ấy, không tạo đơn thứ hai. Không dùng giờ phản hồi để xét lại việc chấp nhận.
2. Hàng trước giảm 780.000đ. P nhận 36.000đ giảm cho hai đơn vị, còn 324.000đ, mỗi P giảm 18.000đ và trả 162.000đ. Q nhận 42.000đ giảm, còn 378.000đ. Tổng hàng 702.000đ; phí 20.000đ nên cần thu 722.000đ. Lưu G-84/v6/Q-6, I-84/O-84, mốc chấp nhận và hạn, định danh từng đơn vị, phân bổ 36.000/42.000 cùng phí; không tái dựng bằng giá đang hiện ở giỏ mới.
3. Hoàn một P là 162.000đ một lần; ròng 722.000 − 162.000 = 560.000đ = P còn lại 162.000 + Q 378.000 + phí 20.000. G-84 vẫn thành đơn. Thu đủ lúc 14:45 đã chuyển giữ sang thực hiện; 14:52:30 không tự giải phóng lượng chưa xuất. Giao thành công kết thúc giữ tương ứng một lần, không trừ thêm như một lần đặt khác.
4. Q sau giải phóng đã được cam kết cho đơn khác nên không được lấy lại chỉ vì O-84 có tiền muộn. Khoản thực nhận 722.000đ gắn hồ sơ xử lý của O-84; tạo nghĩa vụ hoàn toàn bộ 722.000đ theo chính sách nhánh, chưa coi là đã hoàn khi chỉ mới gửi lệnh. Kết quả thành công một lần mới ghi hoàn xong và ròng 0đ. G-84 không mở lại; muốn mua lại thì giỏ mới và kiểm tra giá, quyền, hàng hiện tại.
5. Bộ GWT có thể là: (a) đã chấp nhận 14:37:30, khi gửi lại I-84 lúc 14:41, thì trả một O-84 và đúng P:2/Q:1 một lần; (b) đã chấp nhận Q-6 còn hiệu lực, khi qua 14:38, thì không viết lại giá đơn theo báo giá mới; (c) O-84 đã tồn tại, khi tác vụ dọn G-84 chạy sau 14:40, thì không thu hồi giữ của đơn; (d) ca độc lập, nếu một đơn khác thắng Q trước 14:37:30, khi chốt toàn giỏ, thì chưa chấp nhận O-84 và giải phóng phần chưa cam kết theo hạn, không giả định đã có O-84 của ca chính; (e) nhánh B sau giải phóng, khi thực nhận 722.000đ lúc 14:54, thì không hứa Q lại mà theo một nghĩa vụ hoàn toàn bộ và trạng thái chờ/thành công riêng. Có thể thêm GWT hai thông báo hoàn nhánh A, khi ấy tổng hoàn vẫn 162.000đ. Không cộng khoản hoàn nhánh A vào nghĩa vụ nhánh B.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giỏ còn hiệu lực vẫn có thể chưa được chốt, và giỏ đã hết hạn lại vẫn có thể trả về một đơn?
2. “Đang checkout”, “đang chốt” và “đã chuyển thành đơn” khác nhau ở quyền thao tác nào?
3. Vì sao chỉ tra cứu hoặc gửi lại thao tác sửa thành công cũ không nên được tính là một lần sửa mới để gia hạn giỏ theo chính sách của bài?
4. Khi người mua bấm bỏ giỏ trong lúc ý định chốt chưa biết kết quả, vì sao không thể hứa ngay là sẽ không có đơn?
5. Điều gì xảy ra nếu tác vụ hết hạn giỏ giải phóng mọi lượng từng mang mã giỏ, kể cả lượng đã chuyển sang đơn?
6. Vì sao trả B sau khi giao đủ phải dựa trên bản tiền của đơn và không làm giỏ nguồn hoạt động trở lại?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Hiệu lực giỏ chỉ là một điều kiện; giá chưa được đồng ý, dòng thiếu hàng hoặc quyền hết có thể chặn chốt. Ngược lại, nếu chấp nhận đã xảy ra trước hạn, tra cứu sau hạn chỉ tìm kết quả lịch sử có thật chứ không tạo quyền đặt mới.
2. Đang checkout có thể chỉ là xem/điền thông tin và chưa khóa bản giỏ. Đang chốt nghĩa là một bản cụ thể đang được phân xử, không được khởi tạo ý định khác hoặc sửa bản đang xét. Đã thành đơn là kết quả cuối: dẫn về đơn, không sửa giỏ để đổi cam kết.
3. Xem/tra cứu không thay nội dung mua; lặp thao tác đã áp dụng không phải thay đổi mới. Nếu vẫn gia hạn, một tab nền hoặc mạng gửi lại có thể kéo dài quyền đặt mà không có hành động hợp lệ thực sự, trái định nghĩa hạn trượt đã chọn.
4. Ý định có thể đã được chấp nhận dù phản hồi chưa tới. Cần phân xử đóng hay chấp nhận thắng; nếu đã có đơn thì chuyển sang quy trình hủy đơn. Khẳng định chưa có đơn khi chưa xác minh sẽ tạo hai thông báo và nghĩa vụ mâu thuẫn.
5. Một đơn hợp lệ có thể mất món đã được giữ và hàng bị hứa cho người khác. Phải dọn theo chủ sở hữu cam kết hiện tại: hết hạn giỏ chỉ xử lý phần chưa chuyển giao, không thu hồi lượng của đơn đã chấp nhận.
6. B đã có tiền thực trả 360.000đ khác giá trước mã 400.000đ; lấy dữ liệu hiện tại sẽ dễ hoàn quá mức hoặc đổi phân bổ. Trả và hoàn thuộc vòng đời đơn, trong khi giỏ đã kết thúc nhiệm vụ tạo cam kết; mua mới phải có giỏ mới cùng kiểm tra quyền hiện tại.

</details>

## Checklist nghiệm thu

- [ ] Định nghĩa mốc tạo giỏ, danh tính giỏ và quyền tiếp cận, không suy từ phiên đăng nhập hoặc địa chỉ giao chung.
- [ ] Chỉ ra trạng thái cuối và quyền sửa/chốt của từng trạng thái; tách tình trạng dòng khỏi kết thúc toàn giỏ.
- [ ] Tính đúng hạn sau tạo, sửa thành công, xem, sửa thất bại và gửi lại; kiểm tra ngay trước/đúng/sau điểm kết thúc.
- [ ] Tách hạn giỏ, hạn báo giá và hạn giữ/chờ thu của đơn; dùng cùng nguồn thời gian có thẩm quyền.
- [ ] Mỗi ý định liên kết đúng phiên bản, dòng, lượng, báo giá và sự đồng ý; cùng khóa khác nội dung có kết quả xung đột rõ.
- [ ] Kiểm chứng một giỏ tối đa một đơn theo chính sách đã chọn, cả khi nhiều tab/thiết bị và mất phản hồi.
- [ ] Tranh món cuối chỉ có một cam kết; nhánh thất bại đã xác định không tiêu quyền hoặc giữ phần còn lại vô hạn.
- [ ] Chưa biết kết quả chỉ tra cứu cùng ý định; không tự coi thời gian chờ màn hình là thất bại để đặt mới.
- [ ] Sau chấp nhận, tác vụ hết hạn giỏ không thu hồi giữ của đơn; thu đủ và xuất hàng có kết quả chuyển/kết thúc giữ riêng.
- [ ] Tạo lại từ giỏ cũ dùng mã mới và xét lại hàng/giá/quyền/phí; không sao chép cam kết hoặc tự thu tiền.
- [ ] Mỗi nhánh tiền muộn chỉ dựa trên khoản thực nhận và chính sách thực hiện; lệnh hoàn chờ không được báo hoàn xong.
- [ ] Trả một phần dùng bản phân bổ đã chốt, hoàn lặp không tăng tổng và giỏ vẫn kết thúc; đối chiếu ròng với hàng giữ cùng phí.

## Kết luận

Một vòng đời giỏ tốt giữ được ranh giới giữa **ý định mua có thể đổi**, **cam kết đơn đã được chấp nhận** và **dữ liệu cũ chỉ còn để tham khảo**. Khi mỗi chuyển đổi đều gắn với đúng phiên bản, mốc hiệu lực và chủ sở hữu quyền, các tình huống tưởng như rời rạc như tab cũ, món cuối, gửi lại, tiền muộn và trả một phần sẽ có một kết quả nhất quán để nghiệm thu.

## Tài liệu tham khảo

Các nguồn dưới đây giúp đối chiếu cách nền tảng biểu diễn giỏ, cập nhật nội dung và tiếp tục giỏ. Mô hình năm trạng thái, hạn trượt 30 phút và các chính sách thu/hoàn trong bài là lựa chọn của tình huống học tập, không được gán thành mặc định chung của các nền tảng.

1. [commercetools — Carts API](https://docs.commercetools.com/api/projects/carts). Tra cứu danh tính, phiên bản, trạng thái, dòng giỏ và thao tác tính lại để đối chiếu căn cứ của một bản giỏ với giá/quyền hiện tại.
2. [Shopify — Cart API reference](https://shopify.dev/docs/api/ajax/reference/cart). Tra cứu đọc, thêm, thay đổi và xóa dòng giỏ; dùng để phân biệt thao tác sửa nội dung với một kết quả chấp nhận đơn.
3. [Adobe Commerce — Cart persistence](https://experienceleague.adobe.com/en/docs/commerce-admin/stores-sales/point-of-purchase/cart/cart-persistent). Tra cứu việc tiếp tục nội dung khi phiên đăng nhập hết và cập nhật qua thiết bị; đối chiếu vì sao tuổi phiên không đồng nghĩa vòng đời nghiệp vụ của giỏ.
