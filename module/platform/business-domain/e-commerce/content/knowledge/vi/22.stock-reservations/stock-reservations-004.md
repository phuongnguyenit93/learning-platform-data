# Xác định thời hạn giữ hàng theo phương thức trả tiền và loại sản phẩm

> **Trọng tâm bài học:** Chọn thời hạn bảo vệ từng phần hàng theo bằng chứng trả tiền, loại nguồn và cửa còn thực hiện được lời hứa với khách. **Nguyên tắc cốt lõi:** Hạn gắn với đúng quyền và giai đoạn; hết giữ tạm không xóa cam kết đã chấp nhận, còn tiền đến muộn không tự khôi phục nguồn đã cấp cho người khác.

## Mục tiêu học tập

- Phân biệt hạn giữ hàng, hiệu lực báo giá, phiên trả tiền, quyền thu và hạn chất lượng bằng đối tượng mà mỗi mốc bảo vệ.
- Lập ma trận thời hạn theo phương thức trả tiền, loại sản phẩm và mô hình chấp nhận, có mốc bắt đầu cùng quy ước tại biên.
- Thiết kế chuyển quyền giữ tạm sang bảo vệ đơn mà không tạo khoảng trống nguồn hoặc trừ cùng lượng hai lần.
- Xử lý gia hạn, tiền muộn và đơn hỗn hợp bằng quyết định có bằng chứng cho từng phần hàng, ưu đãi và khoản tiền.
- Viết tiêu chí nghiệm thu kiểm chứng cạnh tranh hết hạn–chấp nhận, gửi lại yêu cầu và hậu mãi sau khi đồng hồ cũ đã kết thúc.

## 1. Thời hạn giữ hàng là giới hạn của một quyền, không chỉ là bộ đếm

Hai khách cùng thấy một chiếc bình cuối. Khách A chọn trả qua thẻ, khách B chọn trả khi nhận hàng. Nếu giữ cho A quá lâu trong lúc A chưa hoàn tất trả tiền, B bị mất cơ hội mua một cách không cần thiết. Nếu thả quyền của A ngay khi giao diện quay chậm, trong khi giao dịch thẻ đã được xác nhận theo điều kiện chấp nhận, cửa hàng có thể bán một chiếc cho hai đơn. Cả hai lỗi đều bắt đầu từ việc dùng một con số “giữ 15 phút” mà không nói rõ giữ cho ai, từ lúc nào, đến sự kiện nào và việc gì xảy ra khi hết hạn.

Một chính sách giữ hàng dùng được phải trả lời đồng thời:

- **Giữ quyền gì:** số lượng của mã hàng, phần dòng và bể nguồn nào; giữ tạm cho một lần xác nhận hay bảo vệ đơn đã được chấp nhận?
- **Đồng hồ nào:** mốc bắt đầu, thời điểm hết hiệu lực, điều kiện gia hạn và nguồn quyết định hạn có thẩm quyền.
- **Đang đợi điều gì:** khách hoàn tất xác thực thẻ, có bằng chứng chuyển khoản phù hợp, nhân viên xác minh COD hay nguồn hàng tương lai được phân bổ?
- **Hết hạn thì tác động gì:** dừng quyền mua cũ, trả lại lượng có thể bán, xử lý lượt mã, cập nhật yêu cầu đặt hàng và giải quyết tiền đã đến.
- **Không còn an toàn để bán thì sao:** hàng hỏng, quá ngưỡng xuất kho, bị cách ly hoặc nguồn bổ sung bị hủy có thể làm quyền không thực hiện được trước cả mốc hết hạn.

Bài này tập trung vào việc chọn và đặc tả thời hạn theo nghiệp vụ thương mại điện tử. Không có một thời lượng mặc định đúng cho mọi cửa hàng. Các phút, giờ và số tiền dưới đây đều là **giả định chính sách của từng tình huống**, không phải giới hạn của một cổng trả tiền, quy định pháp lý hay khuyến nghị áp dụng nguyên xi.

Kết quả phân tích không dừng ở một cột `expire_at`. Đầu ra cần có ma trận chính sách, quy tắc quyết định khi nhận tiền sát hạn, cách nối quyền tạm với cam kết sau chấp nhận và bộ tiêu chí kiểm chứng không tạo thêm hàng hoặc hoàn trùng.

## 2. Phân biệt các thời hạn trước khi chọn thời lượng

### 2.1. Những thời hạn trông giống nhau nhưng bảo vệ đối tượng khác nhau

| Thời hạn | Đối tượng và câu hỏi | Khi hết hạn không được suy ra điều gì? |
| :--- | :--- | :--- |
| Hiệu lực báo giá | Bộ giá, phí và ưu đãi nào còn được khách xác nhận? | Không tự kết luận hàng đã được giữ. |
| Giữ hàng tạm | Phần số lượng nào tạm không cấp cho người khác? | Không tự kết luận tiền đã thu hay đơn đã được chấp nhận. |
| Hoàn tất bước trả tiền | Khách còn được tiếp tục phiên/lần thử này đến lúc nào theo chính sách? | Không tự kết luận giao dịch thất bại cuối cùng tại nguồn tiền. |
| Quyền thu tiền | Khoản được cho phép thu còn có thể thực hiện đến mốc nào? | Không coi đây là thời hạn được bán hoặc giữ hàng tạm của khách. |
| Giữ lượt ưu đãi | Lượt mã hoặc ngân sách nào đang dành cho lần mua? | Không tự giải phóng giữ hàng nếu đơn đã chấp nhận và ưu đãi đã chốt. |
| Xác minh COD | Cần xác nhận thông tin nào trước khi chấp nhận hoặc giao hàng? | Không ghi “chưa trả nên không có cam kết”. |
| Hạn xuất hàng theo chất lượng | Hàng cần xuất trước mốc nào để đáp ứng điều kiện chất lượng đã công bố? | Không coi chưa qua ngày hết hạn là đủ điều kiện giao. |
| Cam kết xử lý đơn | Cửa hàng phải làm gì với đơn đã chấp nhận trong mốc đã hứa? | Không tự thả hàng chỉ vì đồng hồ giữ tạm cũ chạy hết. |
| Lưu kết quả chống trùng | Hệ thống còn nhận diện và trả kết quả lần xác nhận cũ theo cách nào? | Không coi hết hạn lưu phản hồi là một ý định mua mới. |

Ví dụ, một quyền thu có thể còn hiệu lực sau khi giữ hàng tạm đã kết thúc. Khi đó khả năng thu tiền không tạo ra nguồn hàng. Ngược lại, giữ hàng đã chuyển sang cam kết có thể còn nguyên dù phiên trả tiền cũ không mở lại được; cửa hàng phải thực hiện quy trình thu hoặc xử lý ngoại lệ theo mô hình đã chọn, không tự hủy bằng một đồng hồ không còn đúng đối tượng.

### 2.2. Hai giai đoạn giữ cần có hợp đồng khác nhau

**Giữ tạm trước chấp nhận** bảo vệ cơ hội hoàn tất một lần mua trong khoảng đã công bố. Nó có thể kết thúc vì khách hủy, hết hạn, không đủ điều kiện hoặc được chuyển thành quyền bảo vệ cam kết.

**Giữ theo đơn đã chấp nhận** bảo vệ nghĩa vụ thực hiện của cửa hàng. Nó có thể kết thúc do xuất hàng, hủy hợp lệ, thay nguồn có kiểm soát hoặc một quyết định xử lý ngoại lệ. Không dùng thời hạn giữ tạm để âm thầm xóa nghĩa vụ này.

Đổi giai đoạn không nhất thiết đồng nghĩa tạo một bản ghi hoàn toàn mới. Có thể chuyển loại quyền hoặc tạo quan hệ kế thừa. Điều cần nghiệm thu là **không có một khoảng trống để người khác lấy hàng, cũng không trừ cùng lượng hai lần**.

## 3. Hạt dữ liệu của chính sách: phương thức tiền chỉ là một chiều

### 3.1. Chọn đúng phạm vi áp dụng

Thời hạn cần gắn với phần hàng đủ nhỏ để giải thích khi đơn xử lý khác nhau. Một đơn có thể gồm hai áo có sẵn, một món đặt trước và một hộp thực phẩm cần xuất trong ngày. Nếu dùng một mốc cho cả đơn mà không có quy tắc kết hợp, nhân viên sẽ không biết nên giữ toàn bộ, tách giao hay xin khách xác nhận một phương án khác.

Các chiều thường làm thay đổi chính sách:

| Chiều | Dữ kiện cần hỏi | Quyết định nó ảnh hưởng |
| :--- | :--- | :--- |
| Phương thức trả tiền | Xác nhận tiền ở đâu, độ trễ nào là bình thường, có quyền thu hay chỉ có phiên? | Mốc chờ trước chấp nhận và đường xử lý kết quả chưa rõ. |
| Loại sản phẩm | Hàng sẵn, hiếm, dễ hỏng, đặt trước, cá nhân hóa hoặc dùng chung linh kiện? | Khả năng bán lại, thời gian chuẩn bị và chi phí khóa nguồn. |
| Nguồn thực hiện | Kho, lô, chất lượng, ngày nguồn về, phần riêng theo kênh? | Phần lượng thực sự bị chặn bán và hạn chất lượng. |
| Mô hình chấp nhận | Chấp nhận trước tiền, sau xác nhận tiền hay sau xác minh khác? | Khi nào đồng hồ giữ tạm phải dừng tác động. |
| Hành trình khách | Khách có phải rời ứng dụng, xác thực nhiều bước hoặc chờ nhân viên? | Khoảng thời gian hợp lý và cách thông báo trạng thái. |
| Rủi ro chiếm giữ | Có thể tạo nhiều quyền song song bằng cùng chủ thể hoặc cùng lần mua không? | Giới hạn lượng giữ, số phiên và điều kiện gia hạn. |
| Cách giao | Giao chung, giao tách, nhận tại điểm hay khung giờ cụ thể? | Mốc cuối để còn đáp ứng lời hứa đã đưa ra. |

Không sử dụng những chiều này làm lý do tự ý phân biệt quyền lợi đã chốt. Khi một đơn đã được chấp nhận, chính sách mới cho khách khác không tự sửa cam kết cũ. Nếu cần thay đổi phương án, phải có căn cứ, phạm vi, người quyết định và cách xử lý quyền lợi liên quan.

### 3.2. Không dùng nhãn sản phẩm thay cho điều kiện thực hiện

“Hàng thường” vẫn có thể ở lô bị cách ly. “Hàng đặt trước” vẫn có thể đã được phân bổ từ một nguồn tương lai có giới hạn. “Hàng số” có thể không cần giữ lượng vật lý, nhưng quyền cấp mã hoặc lượt sử dụng lại hữu hạn. Do đó, trước khi hỏi giữ bao lâu, phải hỏi **nguồn nào đang bị bảo vệ và điều gì làm nguồn không còn hợp lệ**.

Với combo, quyền giữ phải bao phủ những cấu phần bắt buộc theo tỉ lệ. Hạn của một áo không thể làm một combo tiếp tục được chấp nhận nếu cấu phần quà tặng bắt buộc đã hết quyền. Nếu cửa hàng muốn thay quà, bỏ quà hoặc đổi giá, đó là một đề nghị mua được xác nhận lại, không phải thao tác kéo dài thời gian âm thầm.

## 4. Thiết kế thời hạn theo phương thức trả tiền

### 4.1. Trả ngay qua thẻ hoặc phương thức có phản hồi trực tuyến

Cần tách các câu hỏi: khách đã bắt đầu một lần thử chưa; kết quả đã được xác minh chưa; đó là cho phép thu hay thu thực tế; và mô hình cửa hàng chấp nhận tại bước nào.

Một chính sách tham chiếu có thể là:

1. Tạo giữ tạm khi có lần xác nhận mua hợp lệ và đủ điều kiện, không phải mỗi lần mở trang.
2. Công bố hạn giữ để khách biết cơ hội nào đang được bảo vệ.
3. Khi có bằng chứng trả tiền phù hợp, kiểm tra đúng lần mua, số tiền, tiền tệ, phiên bản giá và quyền hàng còn hiệu lực.
4. Chốt một trong các kết quả: chấp nhận, tiếp tục chờ có giới hạn, hoặc kết thúc không chấp nhận và xử lý tiền theo bằng chứng.
5. Khi chấp nhận, chuyển bảo vệ từ tạm sang cam kết, không tạo thêm một lần giữ.

Khách quay lại từ trang trả tiền với màn hình “thành công” chưa đủ làm bằng chứng duy nhất. Thông tin quay lại có thể thiếu, lặp hoặc đến trước thông báo khác. Bản đặc tả phải gọi đúng nguồn xác nhận đã được thỏa thuận, thay vì để giao diện quyết định hàng còn thuộc về ai.

**Kết quả chưa rõ** là một trạng thái cần quy tắc riêng. Cửa hàng có thể duy trì một cửa chờ ngắn đã được công bố nếu đủ nguồn và có căn cứ, hoặc hết hạn rồi giải quyết khoản tiền đến sau bằng đường khác. Không cho phép chờ vô hạn và cũng không mặc định “chưa thấy thành công” là “chưa có tiền”.

### 4.2. Chuyển khoản có độ trễ xác nhận

Khách có thể chuyển trong hạn nhưng bằng chứng được nhận sau đó. Một ảnh chụp, lời khai hoặc thời điểm khách bấm nút không tự giải quyết câu hỏi này. BA phải thống nhất:

- Thời điểm nào được dùng để xét đủ điều kiện: nguồn ghi nhận khoản tiền, lúc cửa hàng xác minh hay một quy trình đối soát được định nghĩa khác?
- Bằng chứng liên kết khoản tiền về đúng lần mua như thế nào khi khách sai nội dung, thiếu tiền, thừa tiền hoặc nhiều người dùng chung tài khoản?
- Có cửa chờ đối soát riêng sau mốc khách cần thao tác hay không? Nếu có, ai còn được giữ nguồn và đến mốc nào?
- Đơn đã được chấp nhận trước khi tiền đến hay mới chỉ là yêu cầu đang chờ?
- Nếu khoản tiền thực sự đến sau khi quyền hết hiệu lực, cửa hàng có được đề nghị giữ mới không và khách phải xác nhận điều gì?

Có hai mốc không mâu thuẫn nếu được gọi đúng tên: mốc khách cần hoàn tất chuyển và mốc kết thúc cửa chờ xác minh. Ví dụ giả định, khách được yêu cầu chuyển trước 14:20 và quyền giữ được bảo vệ đến 14:30 để chờ đối soát. Cửa hàng không nên hiển thị “giữ đến 14:20” rồi bí mật khóa hàng đến 14:30 mà không có lý do; cũng không nên hiển thị được giữ đến 14:30 nhưng từ chối mọi khoản chuyển lúc 14:25 theo một điều kiện bị giấu.

Nếu nguồn xác minh gián đoạn, phải có một mốc quyết định cuối và người xử lý. Chọn cửa dài hơn là một quyết định chiếm dụng hàng, không chỉ là lựa chọn kỹ thuật.

### 4.3. Trả khi nhận hàng

COD không có một giao dịch trả trước để kết thúc đồng hồ chờ tiền ở checkout. Do đó “giữ đến khi khách thanh toán” thường là quy tắc không dùng được: nó có thể giữ đến nhiều ngày sau khi hàng đã xuất và không còn nằm trong kho.

Phải tách:

- Giữ tạm trong lúc khách xác nhận và hệ thống xử lý yêu cầu.
- Khoảng xác minh địa chỉ, liên hệ hoặc điều kiện COD trước chấp nhận nếu mô hình yêu cầu.
- Quyền bảo vệ đơn sau khi chấp nhận.
- Bằng chứng xuất, giao và thu hộ về sau.

Ví dụ giả định, yêu cầu COD cần xác minh trong 30 phút. Nếu khách không đáp ứng, kết quả phải ghi rõ chưa chấp nhận hoặc kết thúc theo chính sách đã công bố. Nếu cửa hàng đã chấp nhận và hứa giao thì không được coi mọi đơn COD chưa thu là “giữ tạm có thể thả bất kỳ lúc nào”.

Khi hủy COD trước khi phát sinh thu thực tế, không tạo khoản hoàn tiền giả. Hủy giải quyết nghĩa vụ hàng và quyền ưu đãi; số tiền phải thu còn lại cần điều chỉnh theo phần hủy, còn tiền hoàn phụ thuộc việc đã thu gì.

### 4.4. Trả góp, mua trước trả sau và nhiều nguồn tiền

Không suy từ tên phương thức rằng cửa hàng đã được bảo đảm tiền. Cần xác định kết quả nào đủ căn cứ chấp nhận: hồ sơ được gửi, được phê duyệt, được xác nhận hiệu lực hay đã có giao dịch theo hợp đồng cụ thể. Chỉ dùng các trạng thái thật của phương thức đã chọn trong đặc tả triển khai, không phát minh một trạng thái “trả góp thành công” bao trùm.

Với nhiều nguồn, ví dụ số dư và thẻ, phải định nghĩa khi nào tổng nghĩa vụ được đáp ứng. Không kéo dài giữ bằng việc thử lại vô hạn một phần còn thiếu. Nếu dừng, mỗi nguồn phải được giải quyết theo đúng loại tác động: nhả phần dành trong số dư, hủy quyền thu chưa dùng hoặc hoàn khoản đã thu. Những việc này không thay thế nhau.

## 5. Thiết kế thời hạn theo loại sản phẩm

### 5.1. Hàng sẵn phổ thông và hàng hiếm

Hàng phổ thông có nguồn bổ sung ổn định có thể chịu được cửa giữ tạm dài hơn một mặt hàng chỉ còn một chiếc. Nhưng dữ kiện “có thể nhập thêm” không cho phép bán vượt nguồn hiện có nếu cửa hàng chưa chọn mô hình nhận chờ.

Với hàng hiếm, cần đặc tả thêm giới hạn lượng giữ mỗi lần mua/chủ thể, số giữ song song và điều kiện cấp quyền mới. Một bộ đếm ngắn nhưng được khởi động lại vô hạn mỗi lần tải trang vẫn có thể khóa nguồn mãi mãi. Một bộ đếm dài không tự sai nếu đã có lý do nghiệp vụ và quyền người khác được kiểm soát. Mục tiêu là chính sách có căn cứ, không phải luôn chọn số phút nhỏ nhất.

### 5.2. Hàng dễ hỏng và hàng có ngưỡng chất lượng

Ngày hết hạn trên hàng không phải mốc duy nhất. Còn có thời gian chuẩn bị, khung lấy hàng, thời gian vận chuyển và mức chất lượng tối thiểu cần còn khi giao.

Ví dụ giả định, một hộp thực phẩm phải được xuất trước 16:00 để đáp ứng phương án giao đã chốt; cửa hàng cần 20 phút chuẩn bị sau khi chấp nhận. Khi khách xác nhận lúc 15:35, giữ tạm 15 phút đến 15:50 sẽ khiến không còn đủ thời gian chấp nhận và chuẩn bị theo cùng lời hứa. Chính sách phải giảm cửa, đổi khung giao với sự đồng ý hoặc không cấp quyền cho phương án đó.

Không “sửa” bằng cách giữ hàng lâu hơn nhưng giảm âm thầm chất lượng hoặc thời gian giao. Nếu hàng bị mất điều kiện chất lượng trong lúc giữ, quyền phải được đưa vào xử lý ngoại lệ: tìm nguồn hợp lệ, đề nghị phương án khác hoặc kết thúc nghĩa vụ theo chính sách. Thả quyền khỏi lô hỏng không làm lượng đó trở lại khả dụng bán.

### 5.3. Đặt trước và nhận chờ hàng

Quyền đối với nguồn tương lai phải có đối tượng và giới hạn riêng. Một lần giữ tạm 10 phút có thể bảo vệ **lượt nhận trong đợt** trong lúc khách hoàn tất xác nhận. Sau chấp nhận, nghĩa vụ chờ đến tháng sau không có nghĩa quyền giữ tạm vẫn chạy suốt một tháng.

Cần tách ít nhất: lượt đợt, nguồn dự kiến, phân bổ cho đơn, thời hạn xác nhận trả tiền và mốc xử lý nếu nguồn về chậm hoặc thiếu. Không cộng lượt nguồn tương lai thành hàng vật lý đang sẵn; không dùng hết hạn checkout để xóa cam kết đã được chấp nhận.

Nếu khách phải trả cọc, khoản cọc không mặc nhiên bảo đảm toàn bộ số lượng nếu chính sách chưa xác lập quyền. Điều kiện hoàn hoặc giữ cọc cần được chốt riêng bởi chính sách được phép áp dụng, không suy từ cơ chế giữ tồn.

### 5.4. Hàng cá nhân hóa và sản phẩm tạo theo yêu cầu

Điểm khó không chỉ là tồn thành phẩm. Có thể cần bảo vệ nguyên liệu, suất sản xuất hoặc khung thời gian. Hạn giữ tạm bảo vệ khả năng khách xác nhận trước khi cửa hàng bắt đầu phần không dễ đảo ngược.

Khi đã chấp nhận và cho phép bắt đầu cá nhân hóa, không dùng hết hạn giữ tạm để coi sản phẩm trở lại kho bán chung. Quy tắc hủy, thay nội dung và xử lý nguyên liệu phải dựa vào giai đoạn công việc cùng cam kết thực tế.

Nếu chỉ cần bảo vệ suất sản xuất mà chưa chọn lô nguyên liệu, phải ghi rõ đó là quyền công suất, không giả vờ đã có một giữ vật lý cụ thể. Lúc chuyển sang cấp phát nguyên liệu, quan hệ cha/con hoặc kế thừa phải giúp tránh đếm hai nguồn cho cùng một lời hứa.

## 6. Lập ma trận chính sách và quy tắc kết hợp

### 6.1. Ma trận tham chiếu có điều kiện

Bảng dưới đây minh họa một cửa hàng giả định. Các thời lượng chỉ giúp luyện cách đặc tả, không phải số cần sao chép.

| Nhóm | Sự kiện bắt đầu giữ tạm | Hạn giả định | Điều kiện chuyển sang cam kết | Kết quả hết hạn trước chấp nhận |
| :--- | :--- | :--- | :--- | :--- |
| Hàng sẵn + trả trực tuyến | Cấp quyền cho lần xác nhận hợp lệ | 12 phút | Bằng chứng tiền đúng điều kiện mô hình và mọi quyền còn hợp lệ | Kết thúc lần mua, giải phóng quyền tạm; xử lý tiền muộn riêng. |
| Hàng sẵn + chuyển khoản | Cấp quyền và phát hướng dẫn đối chiếu | 30 phút gồm cửa xác minh đã công bố | Xác minh khoản tiền phù hợp và chốt đủ nguồn | Không chấp nhận mới từ quyền hết hiệu lực; mở đối chiếu nếu đã có tiền. |
| Hàng sẵn + COD cần xác minh | Ghi nhận yêu cầu và cấp quyền chờ xác minh | 30 phút | Đủ điều kiện COD và cửa hàng chấp nhận | Kết thúc chờ, không tạo hoàn nếu chưa thu. |
| Hàng hiếm + trả trực tuyến | Cấp quyền giới hạn theo lần mua | 8 phút, không làm mới khi tải trang | Chốt nguồn độc quyền và điều kiện tiền trong hạn | Trả lại nguồn đúng một lần nếu vẫn đủ chất lượng. |
| Hàng dễ hỏng giao trong ngày | Cấp quyền cho nguồn/lô và phương án giao | Nhỏ hơn hoặc bằng cửa còn đủ chuẩn bị | Mọi điều kiện tiền và thời gian thực hiện cùng đạt | Dừng phương án; không bán lại lô nếu đã quá ngưỡng xuất. |
| Đặt trước + trả trực tuyến | Giữ lượt đợt cho lần xác nhận | 12 phút | Chấp nhận quyền theo đợt và điều kiện tiền | Nhả lượt tạm, không tăng hàng vật lý. |
| Cá nhân hóa + cần duyệt nội dung | Giữ quyền nguyên liệu/công suất được chỉ rõ | Theo cửa duyệt đã công bố | Khách xác nhận nội dung và cửa hàng cho bắt đầu thực hiện | Giải phóng đúng nguồn chưa sử dụng; không coi công việc đã làm là chưa từng có. |

Mỗi hàng phải dẫn được tới một phiên bản chính sách. Một bảng có “12 phút” nhưng không có sự kiện bắt đầu sẽ cho các hệ thống tính ra mốc khác nhau.

### 6.2. Quy tắc cho đơn hỗn hợp

Nếu cửa hàng chấp nhận toàn bộ một lần mua hoặc không chấp nhận gì, việc chấp nhận chỉ được xảy ra khi tất cả quyền bắt buộc còn hợp lệ. Mốc cuối cho phương án hiện tại không thể muộn hơn mốc giới hạn sớm nhất của những điều kiện bắt buộc.

Có thể mô tả:

```text
Cửa còn có thể chấp nhận phương án = phần giao nhau của:
- hiệu lực xác nhận giá;
- hiệu lực quyền hàng của từng phần bắt buộc;
- hiệu lực quyền ưu đãi cần có;
- cửa còn đáp ứng phương án giao/chất lượng;
- điều kiện tiền đủ cho mô hình chấp nhận.
```

Không cộng các thời lượng của từng dòng. Giữ áo 12 phút và thực phẩm 5 phút không tạo cửa 17 phút cho toàn đơn. Cũng không tự thả áo sớm nếu thực phẩm hết hạn nhưng cửa hàng vẫn cho khách lựa chọn mua riêng áo; cần một kết quả rõ cho lần xác nhận cũ và sự xác nhận cho phương án mới.

Nếu cho phép chấp nhận từng phần, BA phải đặc tả đồng thời số lượng, giá, phân bổ ưu đãi, phí và sự đồng ý của khách. Không biến đơn “mua đủ combo” thành “chỉ mua áo” mà vẫn báo thành công cho toàn bộ yêu cầu gốc.

## 7. Tính mốc hết hiệu lực, gia hạn và xử lý sát hạn

### 7.1. Hợp đồng đồng hồ

Một bản ghi giữ tối thiểu cần giải thích được:

| Nhóm dữ liệu | Nội dung nghiệp vụ |
| :--- | :--- |
| Danh tính | Quyền giữ, lần xác nhận mua, chủ thể được phép sử dụng. |
| Phạm vi | Mã hàng, lượng, phần dòng, nguồn/kho/lô hoặc bể nguồn, loại quyền. |
| Căn cứ thời gian | Mốc bắt đầu có thẩm quyền, thời điểm hết hiệu lực tuyệt đối, múi giờ/quy ước biểu diễn, phiên chính sách. |
| Điều kiện | Phương thức tiền, phiên giá, quyền ưu đãi và điều kiện giao liên quan. |
| Vòng đời | Đang hiệu lực, chuyển cam kết, hết hạn, giải phóng chủ động hoặc ngoại lệ nguồn. |
| Bằng chứng quyết định | Quyết định nào thắng, lúc chốt, căn cứ tiền và người/hệ thống có quyền. |
| Kế thừa | Quyền theo đơn hoặc lần gia hạn nào thay thế, phần lượng nào còn lại. |

Đồng hồ trên thiết bị khách chỉ dùng để hiển thị. Nó không có thẩm quyền kéo dài nguồn. Người mua đổi giờ máy, để tab ngủ hoặc mất mạng không làm thay đổi mốc đã lưu.

Tại đúng mốc hết hiệu lực, phải có một quy ước dứt khoát. Ví dụ giả định: quyền được sử dụng nếu quyết định chấp nhận có hiệu lực **trước** `expires_at`; bằng hoặc sau mốc thì không sử dụng quyền cũ. Có thể chọn quy ước khác nếu nhất quán và chứng minh được, nhưng không để hai bên tự dùng hai bất đẳng thức khác nhau.

### 7.2. Hết hiệu lực khác thời điểm công việc giải phóng được chạy

Nếu quyền hết hạn lúc 10:12 nhưng tác vụ dọn dẹp chạy lúc 10:13, phút chậm đó không mặc nhiên cho khách quyền chấp nhận muộn. Ngược lại, không được để cả cơ chế đọc quyền hết hạn và tác vụ giải phóng cùng cộng lượng trở lại hai lần.

Đặc tả cần chốt nguồn nào quyết định quyền có hiệu lực và cách ghi nhận một tác động giải phóng. Không yêu cầu một công nghệ cụ thể; yêu cầu nghiệp vụ là cùng quyền, cùng phần lượng chỉ chuyển ra khỏi giữ hiệu lực một lần và không thể vừa dùng để chấp nhận vừa thả cho người khác.

Sơ đồ dưới đây là cửa quyết định nghiệp vụ cho một quyền. Nhánh chờ chỉ còn mở khi chính sách đã công bố cho phép và chưa vượt bất kỳ hạn bắt buộc nào; nó không tự tạo quyền gia hạn.

```mermaid
flowchart TD
    A["Cấp quyền tạm theo lần xác nhận và phiên chính sách"] --> B["Lưu phạm vi nguồn và hạn có thẩm quyền"]
    B --> C["Nhận yêu cầu hoặc bằng chứng mới"]
    C --> D{"Đã có kết quả hiệu lực cho quyền này?"}
    D -- "Có" --> E["Trả kết quả và đối chiếu tiền riêng, không áp dụng lại"]
    D -- "Chưa" --> F{"Nguồn, hạn và điều kiện bắt buộc còn hợp lệ?"}
    F -- "Có" --> G{"Đủ bằng chứng tiền hoặc xác minh theo mô hình?"}
    G -- "Đủ" --> H["Chốt chấp nhận và chuyển bảo vệ liên tục sang cam kết"]
    H --> I["Bỏ tác động của hạn tạm cũ trên phần cam kết"]
    G -- "Chưa đủ" --> J["Chờ trong cửa đã công bố hoặc ra quyết định gia hạn riêng"]
    J --> C
    F -- "Không" --> K["Kết thúc quyền tạm hoặc ghi ngoại lệ nguồn đúng phạm vi"]
    K --> L{"Có khoản thu thật đã xác minh?"}
    L -- "Có" --> M["Đối chiếu và xử lý nghĩa vụ tiền, không hồi sinh quyền cũ"]
    L -- "Chưa xác minh có thu" --> N["Xử lý quyền thu hoặc hồ sơ chưa rõ, không tạo hoàn giả"]
```

Hai nhánh H và K không được cùng thắng trên một phần lượng. Nếu kết quả tiền chưa rõ ở N, hồ sơ tiền vẫn phải được theo dõi tới kết luận; kết thúc giữ không phải quyền bỏ qua khoản thu có thể xuất hiện sau đó. Với lô mất chất lượng ở K, việc gỡ quyền không làm hàng trở lại đủ điều kiện bán.

### 7.3. Gia hạn không phải tạo giữ mới vô điều kiện

Một lần gia hạn cần có lý do, người có quyền, giới hạn số lần/tổng thời gian và kết quả khi không còn đủ điều kiện. Làm mới trang, đổi tab, gửi lại cùng yêu cầu hoặc nhận thông báo tiền lặp không được tự làm mới hạn.

Một chính sách minh họa có thể cho gia hạn một lần 3 phút khi nguồn xác nhận đang xử lý có bằng chứng và hàng vẫn hợp lệ. Nhưng quyền đã hết hiệu lực không được âm thầm “hồi sinh” nếu đã có người khác được cấp nguồn. Khi đó phải xử lý như một quyết định cấp quyền mới có kiểm tra, nối lịch sử với lần cũ và không tự gán một ý định mua mới cho khách.

Không gia hạn lô vượt ngưỡng chất lượng. Không gia hạn quyền ưu đãi chỉ vì quyền hàng được gia hạn nếu chính sách ưu đãi không cho phép. Nếu một điều kiện không thể tiếp tục, phải hỏi lại phương án đúng thay vì sửa giá khách đã xác nhận.

## 8. Ví dụ hoàn chỉnh: hạn giữ tạm kết thúc nhưng quyền theo đơn tiếp tục

### 8.1. Dữ kiện và chính sách của ca O-2204

Cửa hàng giả định dùng mô hình chấp nhận sau khi có bằng chứng cho phép thu phù hợp. Giữ tạm bắt đầu lúc cấp quyền cho lần xác nhận, có hiệu lực 12 phút. Chỉ chấp nhận khi bằng chứng tiền đúng số tiền/tiền tệ và mọi quyền hàng vẫn hợp lệ. Sau chấp nhận, quyền hàng chuyển thành giữ theo đơn; đồng hồ 12 phút cũ không được giải phóng nữa.

Đơn vị tiền trong ca là đồng, giá đã gồm những cấu phần thuế giả định của cửa hàng; không có thuế cộng thêm. Phí giao một lần 30.000, không hoàn trong ca trả áo. Giảm cấp đơn được chốt 80.000 trên tiền hàng và phân bổ theo tỷ lệ giá hàng trước giảm.

| Dòng | Lượng | Đơn giá | Tiền trước giảm | Giảm phân bổ | Tiền hàng thực trả |
| :--- | ---: | ---: | ---: | ---: | ---: |
| L1: áo | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2: bình | 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng hàng | 3 |  | 800.000 | 80.000 | 720.000 |

Mỗi áo thực trả 270.000. Tổng cần đáp ứng khi chấp nhận là 720.000 + 30.000 = **750.000**.

Tại 10:00, nguồn bán có hai áo và một bình; bình là chiếc cuối. Lần xác nhận `PI-2204` nhận quyền `H-2204` cho đúng ba đơn vị, hết hiệu lực 10:12. Lượt mã tạm `V-2204` cũng có điều kiện cần còn hợp lệ lúc chấp nhận; không có xung đột ưu đãi trong ca chính.

### 8.2. Chuỗi sự kiện và quyền có hiệu lực

| Mốc | Bằng chứng/việc xảy ra | Quyền hàng và kết quả đúng |
| :--- | :--- | :--- |
| 10:00 | Cấp H-2204 theo PI-2204 | Giữ tạm 2 áo + 1 bình; nguồn không còn dành cho một lần mua khác. |
| 10:04 | Khách gửi lại PI-2204 cùng nội dung | Trả cùng tình hình; không tạo giữ thứ hai, không đẩy hạn thành 10:16. |
| 10:09 | Nhận bằng chứng cho phép thu phù hợp 750.000 | Đây là điều kiện tiền của mô hình, chưa được hiểu là đã thu 750.000. |
| 10:10 | Chốt chấp nhận, kiểm tra mọi quyền còn hợp lệ | O-2204 được chấp nhận; H-2204 chuyển/kế thừa thành giữ cam kết C-2204, cùng lượng. |
| 10:11 | Giao dịch thu CHG-2204 xác nhận thành công 750.000 | Tiền đã thu 750.000; không phát sinh giữ mới. |
| 10:12 | Mốc cũ của giữ tạm đi qua | Không thả C-2204 vì H-2204 không còn là quyền tạm đang chờ. |
| Lần giao S1 | Xuất/giao một áo | Giảm vật lý và lượng giữ theo đúng một áo; còn bảo vệ 1 áo + 1 bình chưa xuất. |
| Lần giao S2 | Xuất/giao áo còn lại và bình | Giữ còn lại kết thúc theo xuất; không cộng trở lại khả dụng như nhả quyền chưa xuất. |
| Trả R1 | Khách trả một áo được duyệt theo chính sách ca | Quyền hoàn 270.000; việc hàng quay lại bán được phụ thuộc kiểm tra kho riêng. |
| Hoàn RF1 | Xác nhận hoàn thành công 270.000 | Thu ròng 480.000; thông báo hoàn lặp không tạo khoản mới. |

Trong ca này, 10:12 không phải mốc hủy đơn. Nó chỉ là mốc từng áp dụng nếu H-2204 vẫn ở giai đoạn tạm. Sau 10:10, nghĩa vụ đã thay đổi.

### 8.3. Đối chiếu hàng, ưu đãi và tiền

Trước khi xuất, tổng lượng giữ có hiệu lực là 2 áo + 1 bình, không phải lượng tạm 3 cộng lượng cam kết 3. Sau S1 còn đúng 1 áo + 1 bình giữ theo đơn. Sau S2 không còn lượng chưa xuất của đơn; điều này không tạo nguồn bán vì hàng đã rời kho.

Khoản giảm 80.000 đã được chốt không bị xét lại chỉ vì giữ tạm hết mốc hoặc khách trả một áo. Trong giả định ca, giữ nguyên phân bổ ưu đãi của phần hàng còn lại. Nếu một cửa hàng có chính sách thu hồi ưu đãi khác, phải nêu riêng và tính theo chính sách được chấp nhận, không tự đổi trong lời giải này.

```text
Tiền hàng ban đầu sau giảm = 540.000 + 180.000 = 720.000
Tổng đã thu thành công = 720.000 + 30.000 = 750.000
Hoàn một áo = 270.000
Thu ròng = 750.000 - 270.000 = 480.000
Đối chiếu phần khách giữ = 270.000 + 180.000 + 30.000 = 480.000
```

Hàng trả được nhận về không mặc nhiên làm khả dụng tăng một. Nếu áo đạt kiểm tra và chính sách cho phép bán lại thì ghi nhập lại đúng một chiếc. Nếu áo cách ly, tiền hoàn vẫn có thể thành công theo quyết định đã duyệt nhưng khả dụng không tăng.

### 8.4. Bốn quyết định thiết kế cần bàn giao

1. **Gắn hạn vào H-2204 và PI-2204:** nhờ vậy gửi lại cùng lần xác nhận không tạo quyền mới và không làm mới đồng hồ.
2. **Chuyển loại quyền tại chấp nhận:** cửa hàng bảo vệ liên tục nguồn, nhưng không đếm cùng ba đơn vị ở cả tạm và cam kết.
3. **Tách bằng chứng cho phép thu khỏi thu thành công:** mô hình chấp nhận có thể dựa vào quyền thu, còn báo cáo tiền chỉ tăng khi thu thật đã xác nhận.
4. **Tách hậu mãi khỏi giữ tạm cũ:** trả một phần dựa vào dòng và phân bổ đã chốt; không phục hồi bộ đếm 12 phút hoặc một lượt giảm cho lần mua cũ.

### 8.5. Nhánh độc lập: tiền đến sau khi giữ đã hết

Không cộng nhánh này vào ca chính. Giả sử PI-2204 chưa được chấp nhận trước 10:12. Quyền H-2204 hết hiệu lực, giải phóng nguồn hợp lệ và lượt ưu đãi tạm theo chính sách; người mua khác nhận được quyền hợp lệ đối với bình cuối lúc 10:13. Lúc 10:14, cửa hàng xác minh một khoản thu thật 750.000 liên quan PI-2204.

Kết quả không được là tự phục hồi O-2204 trên chiếc bình đã thuộc quyền người khác. Cửa hàng phải giữ kết quả lần mua cũ là không được chấp nhận, ghi khoản tiền cần xử lý và đi theo chính sách đã công bố. Trong giả định nhánh này, quyết định hoàn toàn bộ 750.000 được duyệt, một nghĩa vụ hoàn được tạo và một lần hoàn thành công được xác nhận. Thu ròng của **nhánh độc lập** bằng 0.

Nếu nguồn tiền mới chỉ cho phép thu mà chưa thu, cần hủy/để kết thúc quyền thu theo khả năng hợp đồng, không ghi hoàn 750.000 giả. Nếu kết quả tiền còn chưa rõ, giữ hồ sơ đối chiếu chưa kết thúc và không tạo một lần thu hay hoàn mới chỉ vì tác vụ trước chưa có phản hồi.

### 8.6. Bảng bàn giao để đối chiếu đúng giai đoạn

| Phạm vi cần truy vết | Đầu ra của ca chính | Điều kiện kiểm chứng |
| :--- | :--- | :--- |
| Hạn của H-2204 | Cấp 10:00, hạn cũ 10:12, liên kết PI-2204 và phiên chính sách 12 phút | Gửi lại 10:04 không đổi hạn và không cấp lượng mới. |
| Điểm chốt chấp nhận | Quyết định 10:10 dựa vào bằng chứng cho phép thu 750.000 và mọi quyền còn hiệu lực | Có liên kết H-2204 → C-2204; tổng bảo vệ vẫn đúng 2 áo + 1 bình. |
| Tác vụ hạn cũ | Không còn tác động giải phóng trên C-2204 tại 10:12 | Sau tác vụ, bình cuối không trở lại khả dụng cho người mua thứ hai. |
| Hai lần xuất và hậu mãi | S1 dùng 1 áo; S2 dùng 1 áo + 1 bình; R1 trả đúng 1 áo đã giao | Không phục hồi giữ tạm; hàng trả chỉ bán lại sau kết quả chất lượng phù hợp. |
| Tiền và ưu đãi | Thu thật 750.000; hoàn thành công 270.000; thu ròng 480.000, giữ phân bổ giảm gốc | Lặp CHG-2204/RF1 không cộng lại; 480.000 khớp áo còn giữ 270.000 + bình 180.000 + phí 30.000. |

Bảng là kết quả bàn giao của ca chính, không gồm khoản thu/hoàn 750.000 của nhánh độc lập. Nếu chỉ có bảng số cuối mà thiếu quyết định 10:10 hoặc quan hệ kế thừa quyền, chưa chứng minh được vì sao tác vụ 10:12 phải bỏ qua phần cam kết.

## 9. Hết hạn cạnh tranh với tiền, xác nhận và thay đổi nguồn

### 9.1. Một phần lượng chỉ có một quyết định hiệu lực

Khi việc hết hạn và việc chấp nhận cùng đến sát mốc, yêu cầu nghiệp vụ là có một quyết định có thẩm quyền cho cùng phần lượng:

| Kết quả chốt | Quyền hàng | Xử lý tiền và phản hồi |
| :--- | :--- | :--- |
| Chấp nhận trong điều kiện hợp lệ thắng | Bảo vệ cam kết, không được nhả theo H cũ | Trả kết quả chấp nhận; tiếp tục tiền theo mô hình. |
| Hết hiệu lực trước khi chấp nhận | Không dùng quyền cũ để cam kết | Trả hết hạn/không chấp nhận; tiền đến sau vào đường đối chiếu. |
| Nguồn không còn hợp lệ do chất lượng | Không coi hàng đủ bán dù đồng hồ chưa hết | Ghi thiếu bảo đảm, chọn phương án theo chính sách và sự đồng ý cần có. |
| Bằng chứng mâu thuẫn hoặc thiếu | Chưa được khẳng định cả hai kết quả | Khóa quyết định có rủi ro, giao người xử lý; không cộng lại hàng/tiền tùy đoán. |

“Thông báo cho phép thu có thời điểm 10:11” chưa tự cho biết quyết định chấp nhận có hợp lệ trước 10:12 hay không. Nếu mô hình cho phép xét một mốc hiệu lực ở nguồn tiền thay vì thời điểm quyết định tại cửa hàng, phải mô tả cơ chế bảo vệ nguồn trong cửa đối chiếu. Không hồi tố chấp nhận để hợp thức hóa việc đã cấp chiếc cuối cho người khác.

### 9.2. Bốn kiểu lặp cần phân biệt

- **Cùng PI, cùng nội dung:** trả cùng quyền/kết quả, không cấp thêm giữ, không gia hạn tự động.
- **Cùng PI, nội dung khác:** trả xung đột; không thay phần lượng đang giữ theo bản đã xác nhận.
- **Cùng giao dịch tiền, nhiều thông báo:** xác nhận một tác động tiền; không chuyển giữ hoặc hoàn lại nhiều lần.
- **Một lần mua mới được khách xác nhận rõ:** dùng danh tính mới, kiểm tra nguồn/giá/ưu đãi hiện tại; không lấy giữ cũ đã hết làm bảo đảm.

Không dùng cùng số tiền làm định danh duy nhất: hai khoản thu thật có thể cùng giá trị. Nếu thực sự phát sinh khoản thu thứ hai, hồ sơ phải ghi nhận tiền thật rồi xử lý thừa theo đúng quyền, không “bỏ qua vì giống lần trước”.

### 9.3. Thay đổi nguồn sau chấp nhận

Một lô bị cách ly sau chấp nhận là ngoại lệ thực hiện, không phải hết hạn giữ tạm. Cần xác định phần cam kết mất bảo đảm, bảo vệ quyền người mua ở các phần còn lại và quyết định tìm nguồn, đổi lịch hoặc hủy/hoàn theo chính sách.

Nếu chuyển kho/lô, phải có quan hệ thay thế nguồn để không đồng thời thả nguồn cũ hợp lệ cho người khác và vẫn tính nó đang bảo vệ đơn. Hàng không đủ chất lượng không được cộng vào khả dụng chỉ vì quyền giữ bị gỡ.

## 10. Thông tin cần hiển thị cho khách và vận hành

### 10.1. Cho khách biết giới hạn thực sự đang được bảo vệ

Thông báo tốt cần nói đúng giai đoạn:

| Giai đoạn | Cách thể hiện đúng ý nghĩa | Cách thể hiện dễ gây hiểu nhầm |
| :--- | :--- | :--- |
| Đang giữ tạm | “Giữ các mặt hàng trong phương án này đến 10:12 để hoàn tất xác nhận theo điều kiện đã nêu.” | “Đặt hàng thành công” khi còn chờ điều kiện chấp nhận. |
| Đang xác minh tiền | “Đang kiểm tra kết quả trả tiền, chưa yêu cầu bạn trả lại.” Có mốc cập nhật hoặc cách tra cứu. | “Thanh toán thất bại” chỉ vì chưa nhận thông báo. |
| Đã chấp nhận | Thể hiện mã đơn, phần đã cam kết và bước tiếp theo | Vẫn đếm ngược rồi tự xóa đơn khi đồng hồ cũ về 0. |
| Hết hạn, chưa có tiền xác nhận | Nêu quyền cũ đã hết và cách tạo phương án mua mới nếu muốn | Tự mở giữ mới mỗi lần khách quay lại. |
| Có tiền sau hết hạn | Nêu đã ghi nhận tiền, kết quả đơn và bước xử lý đang có bằng chứng | Hứa đã hoàn thành công khi mới lập yêu cầu hoàn. |

Bộ đếm không cần hiện mọi chi tiết hệ thống, nhưng phải khớp kết quả có thể thực hiện. Khi đơn có nhiều hạn và cửa hàng chỉ cho chấp nhận toàn bộ, giao diện cần phản ánh cửa còn hiệu lực của **phương án toàn bộ**, không lấy mốc dài nhất để khách hiểu sai.

### 10.2. Cho vận hành khả năng giải thích thay vì chỉ nút gia hạn

Màn hình hỗ trợ cần thấy được phiên chính sách, hạn cũ/hạn mới, lý do gia hạn, phần lượng, điều kiện tiền và quyết định chấp nhận. Người có quyền gia hạn không mặc nhiên có quyền đổi giá, vượt nguồn hoặc sửa giao dịch tiền.

Một nút “gia hạn 10 phút” cần vô hiệu hoặc trả lý do khi nguồn đã hết hiệu lực, đang thuộc người khác, lô mất chất lượng hay đơn đã chuyển sang một giai đoạn không dùng giữ tạm. Mọi can thiệp phải có phạm vi và lịch sử, không sửa trực tiếp mốc cũ rồi làm mất bằng chứng vì sao khách A giữ lâu hơn khách B.

Dữ liệu xuất chỉ gồm những thông tin cần cho nhiệm vụ. Mã giao dịch và kết quả đối chiếu hữu ích hơn việc sao chép dữ liệu nhạy cảm của phương thức trả tiền vào ghi chú hỗ trợ.

## 11. Bộ bất biến và tiêu chí nghiệm thu

### 11.1. Những bất biến không phụ thuộc số phút chính sách

- Tổng lượng giữ tạm còn hiệu lực cộng lượng giữ theo cam kết chưa xuất không vượt nguồn đủ điều kiện theo mô hình đã định nghĩa; mỗi phần quyền chỉ thuộc một nhóm, không cộng trùng quyền kế thừa.
- Một phần quyền không thể vừa chuyển thành cam kết vừa giải phóng thành khả dụng cho người khác.
- Hết hạn không xóa khoản tiền thật; tiền thật không tự tạo nguồn hàng.
- Xuất hàng giảm vật lý và giảm phần quyền tương ứng; nhả quyền chưa xuất chỉ giảm giữ, không tăng vật lý.
- Thả giữ trên nguồn hỏng/cách ly không làm nguồn đủ điều kiện bán.
- Một nghĩa vụ hoàn có thể có nhiều lần thử nhưng chỉ tính tiền hoàn thành công theo giao dịch thực, không tính theo số thông báo.
- Thay phương thức tiền hoặc bản giỏ phải có quy tắc rõ; không vừa tiếp tục bản cũ vừa cấp vô điều kiện một giữ mới.
- Quyền và giá trị ưu đãi đã chốt không bị thay ngầm bởi bộ đếm giữ hàng; mỗi luồng giải phóng/khôi phục lượt phải có bằng chứng riêng.

### 11.2. Mười sáu tình huống chấp nhận được

| # | Cho trước | Khi | Thì |
| :-: | :--- | :--- | :--- |
| 1 | H có hạn tuyệt đối, khách đổi giờ thiết bị | Bộ đếm hiển thị lại | Quyền tại nguồn không đổi; giao diện dùng kết quả được xác nhận. |
| 2 | PI cùng dữ kiện đã nhận H | Khách gửi lại nhiều lần | Vẫn một quyền cùng hạn, không giữ hoặc trừ lượt mã thêm. |
| 3 | Cùng PI nhưng tăng số lượng | Yêu cầu được gửi lại | Trả xung đột, không sửa ngầm quyền cũ. |
| 4 | H đủ điều kiện trước mốc chốt | Quyết định chấp nhận có hiệu lực hợp lệ | Bảo vệ cam kết liên tục và không trừ lượng hai lần. |
| 5 | H đã chuyển cam kết | Tác vụ hết hạn H cũ chạy | Không giải phóng phần lượng đang bảo vệ đơn. |
| 6 | H hết hiệu lực theo quy ước biên | Bản tin chấp nhận tới sau | Không dùng H cũ để bán lại hàng đã cấp cho người khác. |
| 7 | Tác vụ giải phóng cùng H được gọi lại | Thực hiện lần hai | Không tăng khả dụng thêm lần nữa. |
| 8 | Có quyền thu nhưng chưa có khoản thu | Quyền hàng hết và lần mua không chấp nhận | Không ghi hoàn tiền đã thu; giải quyết quyền thu đúng loại tác động. |
| 9 | Khoản thu thật đến sau hết hạn | Đối chiếu tìm đúng PI | Ghi nhận tiền, không tự phục hồi nguồn; có quyết định tiếp tục/hoàn có căn cứ. |
| 10 | Kết quả tiền chưa rõ | Khách hoặc nhân viên bấm thử lại | Không tạo thêm một nghĩa vụ hoặc giao dịch chỉ để thay trạng thái chưa rõ. |
| 11 | COD chưa thu gì và chưa chấp nhận | Hết cửa xác minh | Kết thúc quyền chờ theo chính sách, không phát sinh hoàn giả. |
| 12 | Hàng dễ hỏng còn 5 phút cửa thực hiện | Yêu cầu giữ thêm 10 phút | Từ chối/đổi phương án có xác nhận; không vượt hạn chất lượng. |
| 13 | Một nguồn đặt trước được cấp lượt tạm | Lần mua hết hạn | Nhả lượt đợt đúng một lần, không tăng hàng vật lý. |
| 14 | Đơn hỗn hợp yêu cầu chấp nhận toàn bộ | Một quyền bắt buộc hết trước | Không báo thành công toàn bộ từ các quyền còn lại. |
| 15 | Một áo đã giao được nhận trả nhưng cách ly | Duyệt hoàn 270.000 theo ca | Tiền và hàng cập nhật riêng; khả dụng chưa tăng vì hoàn. |
| 16 | Nhân viên gia hạn hợp lệ một lần | Đối chiếu lịch sử | Có hạn cũ/mới, lý do, người quyết định và giới hạn; thông báo lặp không gia hạn lại. |

Các ca biên phải quan sát cả số lượng theo phần dòng và sổ tiền/ưu đãi. Chỉ kiểm tra “cuối cùng có một mã đơn” chưa phát hiện được việc một lần mua đã giữ hai chiếc hoặc một mã đã bị dành lượt hai lần.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nghiệp vụ | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Dùng một TTL cho mọi phương thức và sản phẩm mà không có căn cứ | Khóa hàng hiếm quá lâu hoặc cắt đứt hành trình trả tiền hợp lệ | Lập ma trận theo nguồn, mô hình chấp nhận, độ trễ tiền và cửa thực hiện. |
| Tính hạn từ lúc mở trang thay vì sự kiện cấp quyền | Khách chưa được giữ đã thấy đếm ngược, hoặc quyền mới vừa cấp đã hết | Chọn mốc có thẩm quyền gắn với bản ghi giữ và dùng thống nhất. |
| Mỗi lần tải trang đẩy hạn về đầu | Người mua có thể chiếm nguồn vô hạn | Giữ hạn tuyệt đối cho cùng lần xác nhận; gia hạn là quyết định riêng có giới hạn. |
| Hết hạn theo đồng hồ thiết bị khách | Hai khách/nhân viên nhìn hai quyền khác nhau | Nguồn nghiệp vụ quyết định hiệu lực; thiết bị chỉ hiển thị. |
| Tác vụ dọn dẹp chậm thì vẫn cho chấp nhận | Quyền được sử dụng sau mốc công bố, dễ bán trùng | Tách hiệu lực khỏi lúc công việc giải phóng chạy; quy định điểm chốt rõ. |
| Chấp nhận xong vẫn giữ tác vụ thả lượng tạm | Đơn đã hứa hàng nhưng nguồn bị bán tiếp | Chuyển/kế thừa quyền và làm tác vụ cũ không còn tác động lên lượng cam kết. |
| Xem cho phép thu là tiền đã thu | Hoàn giả hoặc báo sai dòng tiền | Phân biệt quyền thu, khoản thu thật và nghĩa vụ hoàn. |
| Tiền đến muộn thì tự phục hồi giữ cũ | Tước nguồn đã cấp hợp lệ cho khách khác | Đối chiếu và xử lý theo chính sách; cấp quyền mới cần kiểm tra lại và xác nhận phù hợp. |
| COD giữ đến khi khách trả mà không có giai đoạn | Không biết đơn nào đang chờ xác minh, đã hứa hay đã xuất | Tách giữ chờ, cam kết, giao và thu hộ; mỗi giai đoạn có điều kiện kết thúc. |
| Gia hạn lô qua mốc còn đủ chất lượng để giao | Lời hứa không thực hiện được dù “chưa hết hạn dùng” | Tính cả chuẩn bị, vận chuyển và ngưỡng chất lượng; đổi phương án nếu cần. |
| Nhả giữ trên lô hỏng thì cộng vào khả dụng | Hiển thị hàng được bán dù nguồn không an toàn/hợp lệ | Cập nhật quyền và trạng thái đủ điều kiện nguồn độc lập; không tăng vật lý. |
| Thay phương thức tiền tạo thêm H nhưng bỏ H cũ | Một lần mua chiếm nhiều quyền hàng và mã | Có quy tắc giữ nguyên, chuyển hoặc kết thúc quyền cũ, liên kết phiên và chống lặp tác động. |

## Bài thực hành

Các ca dưới đây độc lập với O-2204 và độc lập với nhau. Không cộng tiền, thời hạn hoặc lượng giữ giữa các ca.

### Bài 1. Bộ đếm nào có thẩm quyền?

**Dữ kiện.** Quyền H-A có hiệu lực từ 09:00 đến 09:10. Cửa hàng quy định quyết định chấp nhận phải có hiệu lực trước 09:10. Lúc 09:04 khách tải lại trang; đồng hồ điện thoại chạy chậm hai phút. Cùng PI và cùng dữ kiện được gửi lúc 09:04 và 09:09. Công việc dọn hết hạn chạy lúc 09:11. Chưa có bằng chứng đủ điều kiện chấp nhận.

**Yêu cầu.** Nêu hạn phải dùng; số quyền giữ hợp lệ được tạo; trạng thái tại 09:10; giải thích vì sao chưa chạy dọn dẹp không kéo dài cơ hội chấp nhận. Viết hai tiêu chí kiểm chứng.

<details>
<summary>Tự đối chiếu bài 1</summary>

Hạn vẫn là 09:10 theo nguồn có thẩm quyền. Cùng PI/cùng dữ kiện dùng một quyền H-A, không gia hạn bởi tải trang hoặc gửi lại. Theo quy ước đã cho, tại đúng 09:10 không được sử dụng quyền cũ để chấp nhận. Công việc dọn dẹp trễ đến 09:11 chỉ là thời điểm thực hiện ghi nhận/giải phóng, không thay điều kiện hiệu lực.

Hai tiêu chí mẫu: gửi lại tại 09:09 trả cùng H-A với hạn 09:10 và không tạo lượng giữ mới; yêu cầu chấp nhận có hiệu lực tại 09:10 bị từ chối theo quyền cũ dù công việc dọn chưa chạy. Việc thả lượng phải chỉ có một tác động, không một lần do hết hiệu lực và thêm một lần do tác vụ dọn.

</details>

### Bài 2. Trả tiền đến muộn và bình cuối đã có người khác

**Dữ kiện.** H-B bảo vệ một bình cho PI-B đến 14:20. Không có quyết định chấp nhận trước hạn. H-B hết hiệu lực và được giải phóng đúng một lần. PI-C nhận nguồn đó hợp lệ lúc 14:21. Lúc 14:23 cửa hàng xác minh một khoản thu thật CHG-B 200.000 liên quan PI-B. Chính sách ca không cho lấy nguồn của PI-C; quyết định hoàn toàn bộ cho PI-B được duyệt. Thông báo CHG-B đến hai lần, lệnh RF-B đang chờ chưa có kết quả cuối.

**Yêu cầu.** Xác định kết quả đơn, quyền hàng, số đã thu, nghĩa vụ hoàn và số đã hoàn thực tế của PI-B. Nêu có được tạo RF-B2 ngay không và cần quan sát gì khi kết thúc hồ sơ.

<details>
<summary>Tự đối chiếu bài 2</summary>

PI-B không được chấp nhận bằng H-B cũ; nguồn tiếp tục thuộc quyền hợp lệ của PI-C. CHG-B là một khoản thu thật 200.000, không phải hai khoản vì hai thông báo. Nghĩa vụ hoàn đã duyệt 200.000; RF-B đang chờ bảo vệ hạn mức đó. Chưa có bằng chứng hoàn thành công nên số đã hoàn thực tế là 0 và không được báo khách đã nhận lại tiền.

Không tạo RF-B2 độc lập khi RF-B chưa rõ kết quả, vì có thể hoàn trùng cùng nghĩa vụ. Khi xác minh RF-B thành công 200.000, pending về 0, thu ròng của PI-B là 0, không phát sinh quyền hàng mới. Nếu RF-B thất bại cuối cùng có căn cứ, một lần thử thay thế có thể được lập theo quy trình nhưng vẫn nối vào cùng nghĩa vụ và phải kiểm tra không còn lần khác đang dùng quyền đó.

</details>

### Bài 3. Hàng dễ hỏng trong một đơn hỗn hợp

**Dữ kiện.** Đơn dự kiến gồm một hộp thực phẩm P và một túi vải T. P phải xuất trước 16:00; sau chấp nhận cần 20 phút chuẩn bị. T là hàng sẵn có thể giữ đến 16:10. Khách xin xác nhận lúc 15:35, hệ thống thường cấp giữ tạm 12 phút. Chính sách ca yêu cầu chấp nhận toàn bộ hoặc không chấp nhận và không cho thay đổi khung giao nếu khách chưa đồng ý. Điều kiện tiền chưa được đáp ứng tại 15:35.

**Yêu cầu.** Xác định mốc chấp nhận cuối để giữ nguyên phương án; nhận xét hạn 15:47 theo cấu hình thường; nêu kết quả nếu chưa đủ điều kiện tại 15:40 và vì sao không báo chỉ T thành công.

<details>
<summary>Tự đối chiếu bài 3</summary>

Vì đề yêu cầu xuất **trước** 16:00 và cần đủ 20 phút chuẩn bị, quyết định chấp nhận phải có hiệu lực **trước 15:40**. 15:40 là ranh giới loại trừ, không phải một thời điểm còn được chấp nhận theo phương án cũ. Nếu dự án muốn cho phép quyết định đúng 15:40 thì phải thay điều kiện đầu ra thành xuất không muộn hơn 16:00; không dùng hai quy ước khác nhau cho cùng một cam kết.

Hạn thường 15:47 vượt cửa thực hiện nên không đủ làm lời hứa cho toàn phương án. Cần cấp cửa phù hợp, xin đổi phương án hoặc không nhận. Tại 15:40 mà điều kiện chưa đủ, không chấp nhận theo phương án cũ; giải quyết các quyền tạm và tiền theo bằng chứng. Không báo chỉ T thành công vì khách chưa đồng ý mua một phần và chính sách ca là toàn bộ hoặc không.

</details>

### Bài 4. Bàn giao chính sách thẻ và COD mà không dùng chung sai đồng hồ

**Dữ kiện.** Cửa hàng bán áo A, giá 300.000/chiếc, còn hai chiếc đủ điều kiện. Mỗi lần mua một chiếc, phí giao 20.000, không ưu đãi. Với thẻ, giữ tạm 10 phút và chấp nhận khi có bằng chứng cho phép thu phù hợp trước hạn; sau chấp nhận chuyển giữ cam kết. Với COD, giữ chờ xác minh 20 phút; chấp nhận sau xác minh, không chờ thu trước. Hai khách X/thẻ và Y/COD được cấp mỗi người một quyền lúc 11:00. X có bằng chứng cho phép thu đúng 320.000 lúc 11:07, được chấp nhận lúc 11:08 rồi thu thật 320.000 lúc 11:09. Y được chấp nhận lúc 11:15, chưa có thu. Tác vụ hết hạn cũ của X/Y lần lượt chạy lúc 11:10/11:20. Sau đó Y hủy hợp lệ trước xuất; X nhận áo rồi trả đủ điều kiện, chính sách ca hoàn hàng 300.000, không hoàn phí. Áo X trả về cách ly chờ kiểm tra.

**Yêu cầu.** Lập bảng quyền hàng tại bốn mốc 11:00, 11:15, sau Y hủy và sau X trả. Tính tiền cần hoàn cho từng khách và thu ròng cuối; viết ba tiêu chí kiểm chứng gắn thời hạn với đúng giai đoạn. Không cộng hàng cách ly vào khả dụng.

<details>
<summary>Tự đối chiếu bài 4</summary>

| Mốc | Quyền và vật lý | Khả dụng được bán |
| :--- | :--- | ---: |
| 11:00 | Vật lý 2; giữ tạm X 1, chờ COD Y 1 | 0 |
| 11:15 | X đã chuyển cam kết, Y vừa chuyển cam kết; trước xuất vẫn vật lý 2 | 0 |
| Sau Y hủy, X chưa xuất | Giải phóng cam kết Y 1 theo hủy; vẫn bảo vệ X 1; vật lý 2 | 1 |
| Sau X xuất, nhận trả và cách ly | Sau xuất vật lý 1; nhận trả làm vật lý 2 nhưng 1 cách ly; không còn giữ X/Y | 1 |

Y chưa bị thu, nên hủy không tạo hoàn tiền. X đã thu 320.000 và được hoàn hàng 300.000; thu ròng cuối của toàn ca là 20.000 phí giao. Nếu lệnh hoàn X mới đang chờ thì 20.000 là thu ròng dự kiến sau hoàn, chưa phải kết quả tiền thực tế; chỉ ghi thu ròng cuối 20.000 khi có xác nhận hoàn thành công.

Ba tiêu chí: tác vụ hạn cũ của X lúc 11:10 không nhả quyền đã chuyển cam kết; tác vụ hạn cũ của Y lúc 11:20 không tự hủy đơn đã chấp nhận lúc 11:15; hủy Y và nhận trả X cập nhật đúng loại nguồn, không tạo hoàn cho Y và không tăng khả dụng từ chiếc X đang cách ly. Mỗi sự kiện gửi lại không tạo tác động lần hai.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao quyền thu còn hiệu lực không chứng minh chiếc cuối vẫn được giữ cho người mua?
2. Một tác vụ dọn giữ chạy trễ có làm quyền có hiệu lực lâu hơn không? Cần phân biệt hai loại mốc nào?
3. Vì sao đồng hồ chờ COD không được kết thúc đơn đã được chấp nhận chỉ vì chưa thu hộ?
4. Một đơn bắt buộc giao đủ gồm ba phần có hạn khác nhau. Vì sao không chọn hạn dài nhất hoặc cộng các thời lượng để hiển thị?
5. Gia hạn giữ hàng có mặc nhiên gia hạn quyền ưu đãi hoặc hạn chất lượng không? Khi thiếu một điều kiện phải làm gì?
6. Một quyền giữ nguồn tương lai hết hạn có làm hàng vật lý tăng lên không, và vì sao khoản thu đến sau vẫn phải đối chiếu?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Quyền thu bảo vệ khả năng thực hiện một tác động tiền theo hợp đồng phương thức; quyền hàng bảo vệ phần nguồn cụ thể. Hai đối tượng có hạn và nguồn xác nhận riêng, nên còn quyền thu không được dùng để tước hàng đã cấp hợp lệ cho người khác.
2. Không theo hợp đồng hạn đã công bố. Cần phân biệt thời điểm quyền hết hiệu lực với thời điểm công việc giải phóng được ghi nhận; kiểm tra chấp nhận phải xét hạn có thẩm quyền và tác động nhả chỉ được tính một lần.
3. Sau chấp nhận, giữ đang bảo vệ nghĩa vụ giao của cửa hàng, không còn chỉ bảo vệ cơ hội xác minh ban đầu. Thu hộ là sự kiện về sau; muốn hủy cần một quyết định có điều kiện và đúng phạm vi, không dùng lại bộ đếm tạm.
4. Toàn bộ phương án chỉ khả thi trong phần giao nhau của mọi điều kiện bắt buộc. Mốc dài nhất hoặc tổng thời lượng sẽ che phần đã hết quyền, gây lời hứa không đủ nguồn; nếu muốn mua từng phần phải có chính sách và sự xác nhận phù hợp.
5. Không. Mỗi điều kiện bảo vệ một đối tượng riêng; không thể kéo dài chất lượng bằng quyết định giữ, cũng không tự cấp thêm lượt mã. Phải tìm phương án còn hợp lệ, xin xác nhận thay đổi nếu cần hoặc kết thúc đúng quyền và xử lý tiền bằng bằng chứng.
6. Không; đó là nhả lượt/nguồn dự kiến của đợt, không phải nhập hàng thật. Khoản thu là sự thật riêng không bị xóa bởi hết hạn: cần xác minh đúng lần mua, số đã thu, quyền xử lý và nghĩa vụ hoàn hoặc phương án mới, tránh thu/hoàn thêm khi kết quả trước chưa rõ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi chính sách nêu đúng loại quyền, phần dòng, nguồn và phiên bản áp dụng, không chỉ có một số phút.
- [ ] Mốc bắt đầu và hạn tuyệt đối dùng nguồn có thẩm quyền; đổi giờ máy, tải trang và gửi lại không tự gia hạn.
- [ ] Quy ước tại đúng hạn và cửa chờ đối chiếu tiền được công bố nhất quán với thông tin khách nhìn thấy.
- [ ] Ma trận phân biệt thẻ, chuyển khoản, COD và các kết quả đủ điều kiện tiền của mô hình chấp nhận.
- [ ] Hạn theo sản phẩm tính cả chuẩn bị, vận chuyển và chất lượng; không cấp cửa dài hơn phương án còn thực hiện được.
- [ ] Đơn hỗn hợp có quy tắc toàn bộ/từng phần, giá, phí, ưu đãi và sự đồng ý tương ứng; không tự đổi nội dung mua.
- [ ] Chuyển giữ tạm sang cam kết bảo vệ liên tục đúng lượng, không trừ hai lần và không bị tác vụ hạn cũ giải phóng.
- [ ] Cạnh tranh chấp nhận–hết hạn chỉ có một quyết định hiệu lực trên cùng phần lượng; nhả lặp không tăng khả dụng lần hai.
- [ ] Gia hạn có hạn cũ/mới, lý do, quyền quyết định và giới hạn; không hồi sinh quyền đã mất nguồn hoặc vượt điều kiện chất lượng.
- [ ] Khoản tiền đến sau hạn được đối chiếu đúng lần mua, không tự lấy lại nguồn người khác hoặc tạo hoàn khi mới có quyền thu.
- [ ] Ca chính đối chiếu thu 750.000, hoàn thành công 270.000 và thu ròng 480.000; không cộng nhánh độc lập vào kết quả này.
- [ ] Xuất, hủy và nhận trả tác động đúng loại lượng; hàng trả cách ly và nguồn dự kiến không trở thành hàng sẵn chỉ vì đã nhả giữ hoặc hoàn tiền.

## 12. Bản bàn giao chính sách dùng được trong dự án

Một bản quyết định có thể ngắn nhưng phải đủ để đội sản phẩm, vận hành và kiểm thử hiểu cùng một nghĩa:

> Với mỗi loại quyền giữ tạm, xác định đúng lần xác nhận, phần lượng, nguồn và phiên chính sách. Hạn bắt đầu từ sự kiện cấp quyền và được lưu dưới dạng mốc có thẩm quyền, không tự làm mới khi tải trang hoặc gửi lại. Phương thức tiền quyết định bằng chứng cần có, không tự quyết định nguồn hàng còn hay hết. Loại sản phẩm giới hạn cửa còn thực hiện được, đặc biệt với chất lượng và nguồn tương lai. Khi chấp nhận, quyền phải bảo vệ liên tục cam kết và không bị tác vụ hết hạn cũ giải phóng. Khi hết hiệu lực trước chấp nhận, không hồi sinh quyền nếu nguồn đã cấp cho người khác; mọi tiền thật được đối chiếu và xử lý theo một nghĩa vụ có kiểm soát.

Bộ bàn giao tối thiểu nên gồm:

1. Ma trận phương thức tiền × loại nguồn/sản phẩm × mô hình chấp nhận, có mốc bắt đầu và điều kiện kết thúc.
2. Quy ước tại biên thời gian, điểm chốt quyết định và cách phân biệt hết hiệu lực với thời điểm chạy tác vụ.
3. Hợp đồng cho đơn hỗn hợp, gia hạn, đổi phương thức, tiền muộn và nguồn mất chất lượng.
4. Bảng vòng đời quyền tạm → cam kết → xuất/hủy/thay nguồn với phạm vi phần lượng rõ ràng.
5. Hồ sơ đối chiếu hàng–ưu đãi–tiền cho ít nhất một ca bình thường, một ca cạnh tranh và một ca tiền đến sau hạn.
6. Thông báo khách và quyền can thiệp của vận hành khớp với những kết quả đã có bằng chứng.

Một thời hạn tốt không phải thời hạn dài nhất để khách đỡ vội, cũng không phải ngắn nhất để cửa hàng bán nhanh. Nó là khoảng bảo vệ có căn cứ cho một cơ hội mua, kết thúc hoặc chuyển giai đoạn bằng quyết định nhất quán, và vẫn giải thích được từng đơn vị hàng cùng từng khoản tiền khi các bên nhận thông tin không cùng lúc.

## Tài liệu tham khảo

1. [Stripe — Manage limited inventory](https://docs.stripe.com/payments/checkout/managing-limited-inventory): Tra hiệu lực Checkout Session và sự kiện hết hạn để đối chiếu một cơ chế kết thúc phiên. Không sao chép giới hạn của phiên này thành hạn giữ nghiệp vụ hoặc cho rằng cổng tự quản lý tồn của cửa hàng.
2. [Stripe — Place a hold on a payment method](https://docs.stripe.com/payments/place-a-hold-on-a-payment-method): Tra phân biệt cho phép thu và thu thực tế, cùng hiệu lực riêng của quyền thu; dùng để kiểm tra điều kiện tiền mà không đồng nhất với quyền hàng.
3. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra các trạng thái hàng sẵn, cam kết, không được bán và đang về; đối chiếu vì sao nhả quyền, nhập vật lý và cho phép bán là các thay đổi khác nhau.
