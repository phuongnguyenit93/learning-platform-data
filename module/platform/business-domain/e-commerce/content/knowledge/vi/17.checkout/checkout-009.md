# Cho phép quay lại sửa giỏ mà không làm sai phiên chốt đơn

> **Trọng tâm:** Đặc tả luồng quay lại sửa giỏ sao cho khách tiếp tục đúng ý định mua, trong khi giá, ưu đãi và lượng giữ được kiểm tra theo bản đã thay đổi. **Nguyên tắc cốt lõi:** Sửa ý định tương lai không được viết lại đơn đã nhận, khoản tiền đã thu hoặc quyền hoàn đã phát sinh; kết quả chưa rõ phải được đối chiếu trước khi chốt thay thế.

## Mục tiêu học tập

- Phân biệt thay đổi giỏ, thay thế bản chuẩn bị chốt và thay đổi đơn đã được chấp nhận.
- Tính lại giá phải trả, ngưỡng ưu đãi và phân bổ giảm giá đến đơn vị hàng sau khi khách sửa lượng hoặc bỏ dòng.
- Thiết kế quan hệ thay giữ không chiếm trùng hàng, không tự gia hạn và không lấy lượng đã thuộc cam kết khác.
- Xử lý yêu cầu gửi lại, nhiều tab và kết quả đặt chưa rõ mà không sinh thêm đơn hoặc khoản thu.
- Viết tiêu chí nghiệm thu cho luồng sửa, hàng cuối, tiền đến muộn và hoàn một phần theo đúng bản đơn.

## 1. Quay lại là tiếp tục một ý định mua, không phải quay ngược mọi cam kết

Khách đang ở bước xác nhận mua, phát hiện muốn bỏ chiếc túi và tăng số bình từ hai lên ba. Nút **Quay lại sửa giỏ** có vẻ chỉ đưa họ về màn hình trước. Tuy nhiên, trong lúc đó hệ thống có thể đã tính phí theo địa chỉ, áp mã, giữ một món quà cuối hoặc đang nhận kết quả đặt hàng. Nếu chỉ khôi phục ảnh chụp giỏ cũ rồi cho khách bấm đặt lần nữa, cửa hàng có thể giao sai lượng, giữ hàng hai lần hoặc nhận hai đơn cho cùng một lần mua.

Cần phân biệt ba việc:

- **Điều hướng:** khách muốn nhìn hoặc sửa nội dung ở bước trước.
- **Thay đổi ý định:** tập hàng, số lượng hoặc điều kiện mua thực sự đã khác.
- **Thay đổi cam kết:** cửa hàng có chấp nhận thay đổi đối với một đơn đã nhận hay chưa.

Một lần điều hướng không tự mang cả ba ý nghĩa. Bấm nút quay lại khi chưa gửi đặt hàng khác với bấm quay lại lúc chưa biết đặt hàng thành công hay thất bại. Cả hai lại khác với quay lại sau khi đã có đơn được chấp nhận. Cùng một nút ở giao diện có thể cần ba kết quả nghiệp vụ khác nhau.

Bài học tập trung vào ranh giới này: khách vẫn sửa được giỏ theo chính sách, nhưng phiên chốt đơn không được dùng nhầm một bản hàng, một bản tiền hoặc một chỗ giữ không còn tương ứng. Trọng tâm không phải chọn kiểu trang một bước hay nhiều bước, mà là xác định **bản nào được sửa, bản nào được dùng để nhận đơn và kết quả nào phải được giữ lại để đối chiếu**.

### 1.1. Điều kiện đúng cần quan sát được

Một thiết kế đúng phải trả lời được các câu hỏi cụ thể:

1. Khách bỏ B rồi quay lại checkout thì B có còn trong phần sắp mua không?
2. Mã giảm và quà được xét trên giỏ sau sửa hay bản cũ?
3. Lượng hàng cũ đang giữ đã chuyển, giải phóng hay còn treo cho một ý định khác?
4. Nếu tab cũ bấm xác nhận trong lúc tab mới sửa giỏ, thao tác nào được chấp nhận?
5. Nếu kết quả đặt đơn bị mất trên đường về, khách quay lại có tạo một lần mua mới không?
6. Khi trả một món của đơn đã được chấp nhận, tiền hoàn lấy từ bản đơn nào?

Không thể dùng câu “luôn cập nhật giỏ mới nhất” để thay cho sáu câu trả lời. “Mới nhất” chưa nói rõ mới nhất của giỏ, của báo giá hay của đơn đã nhận.

## 2. Tách giỏ, phiên chốt, báo giá, ý định đặt và đơn

| Đối tượng | Vai trò trong luồng quay lại | Điều không được suy ra |
|---|---|---|
| Giỏ và phiên bản giỏ | Lưu hàng khách muốn mua, phần được chọn và thay đổi đã được chấp nhận | Một bản giỏ có dữ liệu không tự là bản giá được bảo lưu |
| Phiên chốt đơn | Tập hợp lựa chọn nhận hàng, trả tiền, báo giá và tiến trình xác nhận của một lần chốt | Một phiên trình duyệt không có nghĩa chỉ tồn tại một ý định đặt |
| Báo giá | Kết quả tiền theo tập hàng, điều kiện và phạm vi hiệu lực xác định | Còn hạn báo giá không tự giữ đủ hàng hoặc lượt mã |
| Sự đồng ý | Khách chấp thuận một bản nội dung có thể nhận diện | Đồng ý một tổng không tự đồng ý mọi cấu hình tạo ra tổng đó |
| Ý định đặt hàng | Nhận diện một đề nghị mua để xử lý lại hoặc đối chiếu khi gửi lặp | Đổi nội dung không được coi là gửi lại cùng đề nghị |
| Chỗ giữ | Chiếm một phần nguồn hàng hoặc quyền hữu hạn cho đúng ý định và thời hạn | Hàng hiển thị còn không có nghĩa đã thuộc về khách |
| Đơn đã chấp nhận | Lưu cam kết mua bán được cửa hàng nhận, cùng bản phân bổ và điều kiện đã chốt | Giỏ sửa sau đó không tự cập nhật hoặc hủy đơn này |
| Giao dịch thu/hoàn | Ghi số tiền thực sự đã thu, đang hoàn hoặc hoàn thành theo nghĩa vụ | Trở về giỏ không chứng minh thanh toán thất bại |

Giỏ có thể có A, B, C, trong khi phiên chốt chỉ mua A và B. Nếu khách quay lại sửa C nhưng không chọn mua C, cần xác định thay đổi có tác động đến tập checkout không. Có thể bản toàn giỏ tăng phiên bản nhưng tập mua A/B không đổi. Chính sách có thể cho tiếp tục báo giá cũ sau kiểm tra căn cứ, hoặc bắt lập lại bản. Điều quan trọng là không mặc định mọi sửa giỏ đều tác động như nhau, cũng không mặc định sửa ngoài phần chọn hoàn toàn vô hại khi có điều kiện cấp giỏ.

Ví dụ, C không được chọn không được góp tiền để A/B đủ ngưỡng. Nếu trước đó hệ thống đã dùng C sai vào nền mã, việc “C không thuộc checkout” không cứu được kết quả cũ. Đầu vào tính quyền phải đúng trước khi bàn đến tối ưu giữ lại bản tiền.

### 2.1. Liên kết cần giữ theo hai chiều

Từ một đơn phải lần về được phiên chốt, báo giá, phiên bản phần chọn và sự đồng ý tạo ra đơn. Từ phiên cũ cũng phải tìm được kết quả đã nhận hoặc lý do nó không còn được dùng để đặt mới. Không xóa lịch sử chỉ vì người mua đã quay lại giỏ.

Liên kết này không yêu cầu mọi nơi dùng chung một mã. Nó yêu cầu xác định quan hệ đủ chính xác để không gắn kết quả thu của đơn cũ vào một bản checkout mới chỉ vì cùng tài khoản, cùng số điện thoại hoặc cùng tổng tiền.

## 3. Xác định trạng thái trước khi cho sửa và trước khi cho chốt lại

“Đang ở màn hình giỏ” không phải một trạng thái giao dịch đủ dùng. Cần dựa vào kết quả xử lý đề nghị mua.

| Trạng thái tại lúc quay lại | Khách có thể làm gì theo thiết kế mẫu | Xử lý phiên chốt cũ | Điều kiện để chốt tiếp |
|---|---|---|---|
| Chưa gửi đề nghị đặt | Sửa giỏ theo quyền hiện tại | Tạm dừng hoặc thay thế bản chuẩn bị cũ, giữ dấu vết | Có bản tập mua/tiền/nhận hàng phù hợp với giỏ sau sửa |
| Đang xử lý, kết quả chưa rõ | Xem tiến trình; có thể chuẩn bị một ý định mua tương lai được tách riêng | Giữ nguyên mã đề nghị và tiến trình đối chiếu | Chưa được tạo đề nghị thay thế để lách kết quả chưa rõ |
| Đã bị từ chối dứt điểm, không có cam kết đơn | Sửa nguyên nhân và thử lại như một đề nghị mới | Lưu lý do từ chối; xử lý chỗ giữ còn liên quan | Đề nghị mới có nội dung và căn cứ mới, không dùng khóa cũ cho nội dung khác |
| Đã chấp nhận, đang chờ trả tiền | Xem đơn; sửa giỏ cho lần mua sau hoặc gửi yêu cầu đổi/hủy đơn đúng quy trình | Giữ bản đơn, khoản chờ thu và chỗ giữ theo chính sách đơn | Không dùng sửa giỏ để thay trực tiếp đơn đang chờ thu |
| Đã thu hoặc đang phục vụ giao | Xem đơn, đề nghị thay đổi qua cơ chế được phép | Bảo toàn bản tiền và nghĩa vụ đã nhận | Không chốt một lần mua trùng chỉ vì khách trở lại checkout |
| Phiên chuẩn bị hết hạn, chưa có đề nghị chưa rõ hay đơn đã nhận | Khôi phục ý định nếu còn được phép | Không hồi sinh quyền cũ bằng cách mở lại trang | Kiểm tra/tính lại và giữ lại nguồn lực nếu cần |

Nếu người mua mở bản cũ từ lịch sử trình duyệt, hệ thống cần xác định nó đang trỏ tới dòng nào trong bảng. Một trang cũ còn nút **Xác nhận mua** không có quyền tự trở thành đề nghị hợp lệ.

### 3.1. Chuẩn bị được không đồng nghĩa gửi mua được

Trong lúc đối chiếu một đề nghị chưa rõ, có thể cho khách ghi nhớ thay đổi mong muốn ở một bản nháp riêng. Ví dụ, khách muốn lần sau mua thêm C. Bản nháp này không được chiếm cùng chỗ giữ cũ như thể đề nghị trước đã thất bại, không được tự gửi thu và không được làm mất mã cần tra cứu đề nghị trước. Giao diện phải phân biệt “đã lưu mong muốn sửa” với “đã thay đổi đơn”.

Một phương án đơn giản hơn là khóa sửa phần mua liên quan cho tới khi biết kết quả. Đây là lựa chọn trải nghiệm cần chốt với nghiệp vụ, không phải lý do bỏ qua nhánh chưa rõ. Dù chọn cách nào, đều phải có đường đối chiếu và một kết quả có thể giải thích.

## 4. Định nghĩa hợp đồng quay lại sửa giỏ

Trước khi vẽ nút, nên chốt bộ quy tắc sau. Mỗi quy tắc phải nêu chủ thể, phạm vi và kết quả quan sát được.

| Nội dung chính sách | Câu hỏi cần chốt | Quy tắc mẫu dùng cho ca chính |
|---|---|---|
| Phạm vi quay lại | Sửa toàn giỏ hay chỉ phần đang checkout? | Trở về giỏ, giữ đánh dấu phần mua cũ; khách chủ động đổi tập chọn |
| Quyền sửa | Có khóa khi đã gửi đặt không? | Cho sửa trực tiếp khi chưa gửi; nếu chưa rõ kết quả phải đối chiếu trước |
| Bản nhận mua cũ | Còn được xác nhận từ tab cũ không? | Khi sửa vật chất được chấp nhận, bản chuẩn bị cũ bị thay thế, không còn được đặt mới |
| Dữ liệu nhập trước | Giữ trường nào? | Giữ lựa chọn nhận/trả đã nhập làm dữ liệu gợi lại, kiểm tra lại phạm vi áp dụng |
| Báo giá | Có tính lại khi thay tập mua không? | Có; lưu bản trước/sau và xin đồng ý đúng bản mới |
| Hàng/quyền đang giữ | Bỏ ngay hay giữ trong thời gian sửa? | Giữ cũ đến hạn gốc trong lúc sửa; khi vào lại thì thay giữ có kết quả rõ |
| Đồng hồ | Mở lại có gia hạn không? | Không tự gia hạn báo giá hoặc chỗ giữ |
| Kết quả đặt | Gửi lại cùng nội dung xử lý thế nào? | Đọc lại cùng kết quả hoặc trạng thái hiện tại của chính đề nghị |
| Đơn đã nhận | Sửa giỏ có đổi đơn không? | Không; đổi đơn là một yêu cầu khác có điều kiện riêng |

“Thay đổi vật chất” trong bài là thay đổi ảnh hưởng đến thứ khách mua, lượng, quyền, tiền, phương án thực hiện hoặc điều kiện chấp nhận. Không chỉ việc tổng tiền tăng mới là thay đổi vật chất. Đổi màu, đổi nhà bán, đổi nguồn nhận hoặc chuyển cùng một khoản giảm sang món khác có thể giữ nguyên tổng mà vẫn cần xác nhận lại.

### 4.1. Không lẫn hành động điều hướng với quyết định giải phóng

Trong chính sách mẫu, bấm quay lại chỉ tạm dừng phần chuẩn bị. Nó không tự giải phóng H17 ngay. Lợi ích là khách còn cơ hội sửa trong khoảng giữ đã có; chi phí là lượng giữ tiếp tục làm giảm khả dụng cho người khác. Nếu cửa hàng chọn giải phóng ngay khi quay lại, phải nói rõ với khách và không hiển thị lời hứa giữ cũ trong lúc sửa.

Cả hai lựa chọn đều có thể được đặc tả. Không được vừa giải phóng lượng cho người khác, vừa cam kết với khách cũ rằng “hàng vẫn được giữ”; cũng không được âm thầm giữ mã/quà nhiều lần qua mỗi lượt quay lại.

## 5. Ví dụ hoàn chỉnh: bỏ B, tăng A và trở lại cùng hành trình mua

### 5.1. Dữ kiện và chính sách cố định

Ca chính độc lập với các bài tập phía sau. Tất cả số tiền là đồng Việt Nam, không có khoản thuế cộng ngoài. Giá đã bao gồm mọi thành phần giá hàng của ví dụ. Không phát sinh phí dịch vụ khác.

| Hàng | Số lượng ở giỏ G17 v17 | Đơn giá | Thành tiền trước ưu đãi |
|---|---:|---:|---:|
| A — bình nước | 2 | 300.000 | 600.000 |
| B — túi giữ nhiệt | 1 | 400.000 | 400.000 |
| C — cốc | 1 | 200.000 | 200.000 |

Khách chọn mua cả ba dòng. Mã M100 giảm 100.000đ khi **tiền hàng được chọn trước mã** đạt ít nhất 1.000.000đ. Chỉ A và B nhận giảm; C được góp ngưỡng nhưng không nhận giảm. Chia mức giảm theo tỷ trọng thành tiền A/B. Nếu chia xuống đơn vị có phần lẻ, lấy phần nguyên trước rồi cấp số đồng còn lại theo phần lẻ giảm dần; hòa thì theo định danh đơn vị giảm dần đã chốt, không theo thứ tự màn hình.

Quà G giá 0đ được nhận một suất khi **tiền hàng sau M100** còn ít nhất 1.000.000đ. Không tính phí giao vào ngưỡng. G dùng tồn thật và chỉ còn một món. Phí giao là 30.000đ cho cả tập chọn trong ca chính; tăng A theo ví dụ chưa làm đổi bậc phí. Phương thức chọn là trả trước qua ngân hàng, chưa có tiền thu ở thời điểm quay lại sửa.

Quy tắc thời hạn:

- Q17 được lập lúc 09:00, chỉ được sử dụng trước 09:10.
- H17 được giữ thành công lúc 09:02, hạn giữ đến trước 09:17 nếu chưa chuyển sang nghĩa vụ phục vụ hợp lệ.
- Lúc 09:04 khách quay lại, **chưa gửi bất kỳ đề nghị đặt hàng nào** của Q17. Vì vậy không có kết quả đặt chưa rõ cần chờ trong ca chính.
- Q18 lập sau sửa lúc 09:06, sử dụng trước 09:16. Thay giữ không làm hạn gốc 09:17 kéo dài.
- Sau khi đơn đã được chấp nhận và thu đủ, hạn chờ thu cũ không còn là căn cứ giải phóng hàng đang phục vụ đơn.

Quy tắc trả hàng của riêng ví dụ: nếu A giao lỗi và được nhận trả, bảo lưu giá ròng của những đơn vị còn giữ, miễn thu hồi ưu đãi/quà, không hoàn phí giao đã thực hiện. Nhánh này không đại diện cho mọi lý do đổi ý hoặc mọi chính sách của cửa hàng.

### 5.2. Bản tiền và nguồn lực trước khi quay lại

Tiền hàng trước mã là 1.200.000đ, đủ ngưỡng. Tập nhận giảm A/B có 1.000.000đ:

| Dòng/đơn vị | Trước mã | M100 được phân bổ | Tiền ròng |
|---|---:|---:|---:|
| A-U1 | 300.000 | 30.000 | 270.000 |
| A-U2 | 300.000 | 30.000 | 270.000 |
| B-U1 | 400.000 | 40.000 | 360.000 |
| C-U1 | 200.000 | 0 | 200.000 |
| Tổng hàng | 1.200.000 | 100.000 | 1.100.000 |

Q17 có G × 1 giá 0đ; số phải trả là **1.130.000đ**, gồm hàng ròng 1.100.000đ và phí giao 30.000đ. Đây mới là bản chuẩn bị, không phải một khoản thực thu.

Nguồn hàng mẫu chỉ có một kho phục vụ. Trước H17, lượng bán được là A:4, B:1, C:5, G:1; không có giữ hoặc nghĩa vụ khác. H17 chiếm A:2/B:1/C:1/G:1. Khả dụng cho người khác sau giữ là A:2/B:0/C:4/G:0. Không lấy lại phần đã giữ để làm số hàng rảnh.

### 5.3. Lần sửa làm thay đổi tập mua và phân bổ

Khách bỏ B, tăng A từ hai lên ba và vẫn chọn C. Giỏ G17 được chấp nhận thành v18 lúc 09:05. Bản Q17 không còn là căn cứ đặt mới cho phần mua đã sửa; việc hạn 09:10 chưa tới không làm Q17 phù hợp trở lại.

Tiền hàng mới là 3 × 300.000 + 200.000 = 1.100.000đ, vẫn đủ ngưỡng M100. Tập nhận giảm lúc này chỉ còn A. Tổng A nhận cả 100.000đ, ròng 800.000đ:

| Đơn vị của bản mới | Giá trước mã | Phân bổ M100 | Tiền ròng đã chốt trong Q18 |
|---|---:|---:|---:|
| A-U1 | 300.000 | 33.333 | 266.667 |
| A-U2 | 300.000 | 33.333 | 266.667 |
| A-U3 | 300.000 | 33.334 | 266.666 |
| C-U1 | 200.000 | 0 | 200.000 |
| Tổng | 1.100.000 | 100.000 | 1.000.000 |

Giảm lý tưởng mỗi A là 33.333,333…đ. Lấy phần nguyên được 99.999đ, còn một đồng giảm; quy tắc định danh ổn định của ví dụ giao đồng giảm đó cho A-U3. Bảng ghi rõ kết quả để lần trả một A không tùy ý chọn 266.666đ hay 266.667đ.

Q18 còn đủ ngưỡng quà đúng 1.000.000đ. Tổng mới là **1.030.000đ**. Không được giữ nguyên giảm 30.000đ của từng A cũ rồi tự cộng thêm một A giá 300.000đ: cách ấy làm mức giảm chỉ còn 60.000đ mà màn hình vẫn tuyên bố dùng M100 đủ 100.000đ.

Nếu khách chỉ bỏ B mà **không tăng A**, tiền hàng còn 800.000đ, M100 không đủ ngưỡng, G cũng mất điều kiện; tổng mới là **830.000đ**. Đây là biến thể thay cho v18, không cộng tiếp vào lịch sử ca chính.

### 5.4. Thay giữ phải theo chênh lệch nhu cầu thật

Q18 cần A:3/B:0/C:1/G:1. H17 đang chiếm A:2/B:1/C:1/G:1. Kết quả thành công của thay giữ là:

- Giữ thêm một A.
- Giải phóng một B.
- Duy trì một C và đúng một G cho cùng hành trình, không giữ thêm G thứ hai.
- Kết thúc quyền dùng bản giữ cũ để nhận một đơn Q17 độc lập.
- Ghi được bản trước, bản sau, kết quả và hạn giữ còn lại.

Sau thay giữ, nguồn có lượng đang giữ A:3/B:0/C:1/G:1; khả dụng là A:1/B:1/C:4/G:0. Nếu cộng H17 và H18 như hai chỗ giữ độc lập, sẽ thành A:5/C:2/G:2 trên nguồn không đủ. Nếu giải phóng H17 rồi kết luận Q18 thành công trước khi lấy được A mới, lại có thể hứa bộ hàng không được bảo đảm.

Không bắt buộc thao tác kỹ thuật diễn ra trong một lệnh. Yêu cầu nghiệp vụ là người mua không được nhận trạng thái “đủ và đã giữ” khi quá trình thay chưa xác định. Nếu kết quả thay giữ chưa rõ, phải đối chiếu chính lần thay đó; không tạo lần thay khác rồi giả định lần trước thất bại.

### 5.5. Chấp nhận, giao và hoàn vẫn bám Q18

Khách kiểm tra Q18 và đồng ý lúc 09:07. Đề nghị I18 ràng buộc G17 v18, Q18, lựa chọn nhận/trả và các điều kiện vừa chấp thuận. Cửa hàng nhận đúng một O18, giữ đúng A:3/C:1/G:1. Tab Q17 nếu quay lại xác nhận phải bị từ chối đặt mới hoặc dẫn tới bản hiện hành, không nhận đơn cũ song song.

Ngân hàng xác nhận thu đủ 1.030.000đ lúc 09:09. Hàng chuyển sang phục vụ O18; đến 09:17 không giải phóng chỉ vì tác vụ hết chờ thu dùng dữ kiện cũ. Khi xuất và giao đủ, lượng giữ chưa xuất tương ứng được giải quyết, không đồng thời trừ hai lần cho cùng một đơn vị.

Sau giao, A-U1 bị lỗi và được nhận trả theo chính sách mẫu. Quyền hoàn là **266.667đ**, không phải 270.000đ của Q17, 300.000đ niêm yết hay 100.000đ chênh lệch giữa hai tổng. Một khoản hoàn đang chờ chiếm quyền đó; yêu cầu hoặc xác nhận thành công gửi lặp không tạo thêm quyền.

Sau hoàn thành công:

**1.030.000 − 266.667 = 763.333đ**.

Đối chiếu: A-U2 266.667 + A-U3 266.666 + C 200.000 + phí 30.000 = 763.333đ. G được miễn thu hồi theo chính sách ca lỗi, có căn cứ lưu kèm; G giá 0đ không sinh khoản hoàn tiền riêng. A nhận về khu kiểm tra chưa tự tăng khả dụng bán được.

### 5.6. Sản phẩm BA bàn giao cho ca G17

Bảng quyết định dưới đây là bản chính sách mẫu **QL-G17** của riêng ca này. Các con số, ngưỡng, thời hạn, cơ chế giữ và miễn thu hồi quà là quyết định kinh doanh đã nêu ở đầu ca, không phải quy tắc mặc định của mọi nền tảng.

| Điều kiện được xác nhận | Quyết định phải đặc tả | Bằng chứng đầu ra |
|---|---|---|
| Chưa gửi đề nghị đặt, nhận sửa A:3/C:1 trên đúng bản nền | Nhận v18; loại Q17 khỏi quyền đặt mới; lập Q18 và xin đồng ý mới | Quan hệ v17 → v18, Q17 bị thay thế bởi Q18, tổng 1.030.000đ và phân bổ A theo đơn vị |
| Q18 còn hiệu lực, khách đồng ý, thay giữ thành công | Thêm một A, trả một B; C và G không giữ lần hai; giữ hạn gốc | Kết quả thay giữ có mã riêng, H17 → tập giữ mới A:3/C:1/G:1, hạn gốc trước 09:17 |
| Thay giữ thiếu một A hoặc chưa rõ | Thiếu được xác nhận: không nhận A:3; chưa rõ: đối chiếu cùng lần thay, không chạy lần chiếm mới | Trạng thái có lý do; phương án thay thế chỉ là đề xuất cho đến khi được tính lại và đồng ý |
| I18 được nhận thành O18 và thực thu đủ | Bảo toàn v18/Q18/chấp thuận gắn O18; chuyển hàng sang nghĩa vụ phục vụ | Một O18, một thực thu 1.030.000đ; tác vụ cũ không trả hàng vào khả dụng |
| A-U1 của O18 được nhận trả lỗi | Dùng ròng 266.667đ; chiếm quyền khi duyệt chờ hoàn; không thu hồi quà trong chính sách mẫu | Một quyền R-AU1, tổng đã/đang hoàn không vượt 266.667đ cho đơn vị này |

Bộ tiêu chí sau là mẫu Given–When–Then có thể bàn giao trực tiếp cùng bảng giá và bảng giữ ở các phần trên:

| Mã | Given — Dữ kiện đã có | When — Sự kiện | Then — Kết quả bắt buộc |
|---|---|---|---|
| G17-01 | Chưa có đề nghị đặt; G17 v17 đang được phép sửa | Nhận yêu cầu bỏ B, tăng A thành 3 trên v17 | Lưu v18 A:3/C:1; Q17 không còn quyền đặt mới; Q18 hiển thị 1.030.000đ và cần đồng ý |
| G17-02 | Đang giữ A:2/B:1/C:1/G:1; nguồn còn đủ thêm A:1 | Khách đồng ý Q18 và thay giữ được xác nhận thành công | Giữ A:3/C:1/G:1, khả dụng A:1/B:1/C:4/G:0; không kéo dài hạn gốc |
| G17-03 | Nhánh độc lập: hai A khả dụng đã thuộc cam kết khác | Xin thay từ A:2 thành A:3 | Báo thiếu một A, không tạo O18 cho A:3; đề nghị A:2 phải có báo giá và đồng ý riêng |
| G17-04 | Kết quả thay giữ hoặc I18 chưa rõ | Khách nhấn tiếp và trình duyệt gửi lại cùng mã, cùng nội dung | Đọc lại hoặc đối chiếu chính lần đó, không nhân đôi giữ hay đơn; không gán chưa rõ thành thất bại |
| G17-05 | Q17 bị thay thế, tab cũ vẫn hiển thị tổng cũ | Gửi đề nghị mới gắn Q17 trước 09:10 | Không nhận đơn bản cũ và không âm thầm chuyển sang Q18; hướng khách xem thay đổi và xác nhận lại |
| G17-06 | O18 đã thu đủ, A-U1 được duyệt hoàn 266.667đ, kết quả đang chờ | Gửi lại hồ sơ hoặc nhận lặp kết quả thành công | Không cấp thêm quyền; hoàn thành một lần với tổng 266.667đ, tiền ròng O18 còn 763.333đ |

### 5.7. Vì sao chọn thiết kế này?

1. **Dùng phiên bản và quan hệ thay thế thay vì chỉ lưu tổng:** Hai bản có thể cùng tổng nhưng khác nhà bán, đơn vị hay điều kiện hoàn. Bằng chứng đồng ý phải trỏ đúng nội dung khách đã xem, không chỉ một con số.
2. **Thay theo chênh lệch nhu cầu thay vì cộng hai bộ giữ:** A cũ vẫn phục vụ cùng hành trình mua; chỉ thiếu thêm một A. Cách đặc tả này bảo vệ món cuối và không tự làm mất quà đang giữ hợp lệ.
3. **Tách hạn báo giá, hạn giữ và nghĩa vụ phục vụ:** Giá hết hiệu lực không đồng nghĩa hàng đã được trả kho; tác vụ chờ thu cũ cũng không được giải phóng hàng của đơn đã chuyển sang phục vụ.
4. **Chốt phân bổ đến đơn vị ngay trên đơn:** Sau khi bỏ B, mức giảm của mỗi A thay đổi. Lưu phân bổ ổn định giúp trả đúng 266.667đ cho A-U1 và ngăn hồ sơ hoàn lặp ăn vào phần quyền của đơn vị khác.

## 6. Giữ lại thông tin thuận tiện nhưng tính lại những gì mất căn cứ

Quay lại sửa giỏ không nên buộc khách nhập lại mọi thứ. Tuy nhiên, giữ trường đã nhập và giữ hiệu lực của quyết định là hai việc khác nhau.

| Dữ liệu ở phiên trước | Khi quay lại nên làm gì? | Khi vào checkout lại cần chứng minh gì? |
|---|---|---|
| Người nhận, số liên hệ | Gợi lại nếu đúng chủ thể và vẫn phù hợp | Liên hệ cần thiết còn đủ, không dùng dữ liệu của tài khoản trước trên thiết bị chung |
| Địa chỉ giao | Có thể giữ lựa chọn | Tập hàng mới còn phục vụ được địa chỉ; phí và lời hứa giao còn áp dụng |
| Điểm nhận, lịch nhận | Gợi lại nhưng đánh dấu cần kiểm tra khi có thay đổi | Điểm còn nhận được hàng/cấu hình mới, lịch còn đủ năng lực |
| Thông tin chứng từ | Giữ theo phạm vi đã chọn nếu được phép | Nhà bán/chủ thể phát hành và nội dung của tập đơn mới có còn tương thích |
| Phương thức trả tiền | Có thể giữ lựa chọn mong muốn | Đơn mới còn nằm trong điều kiện phương thức, trần và nguồn được phép |
| Mã giảm | Giữ mã khách nhập như ý định | Chương trình còn hiệu lực, đúng chủ thể, ngưỡng, tập nhận và lượt còn dùng |
| Số điểm muốn đổi | Giữ mong muốn, không giữ kết quả trừ cũ một cách ngầm định | Khả dụng, hạn lô, trần đổi và phân bổ được kiểm tra theo tập mua mới |
| Quà đã chọn | Giữ lựa chọn mong muốn | Còn quyền được quà, còn nguồn thực hiện, không tạo suất lặp |
| Phân bổ tiền theo đơn vị | Lưu lịch sử cũ để giải thích | Bản mới được tính và nhận diện riêng; chỉ chuyển thành căn cứ hoàn khi được chấp nhận |
| Sự đồng ý cũ | Lưu làm bằng chứng lịch sử | Có áp dụng cho đúng nội dung hiện tại không; nếu không phải xin đồng ý mới |

Nếu bỏ B làm ngưỡng mã mất, không nên chỉ xóa M100 khỏi tổng rồi giữ thông báo “mã đã áp dụng”. Cần thể hiện mã vẫn là lựa chọn đã nhập nhưng kết quả hiện tại là không đủ điều kiện, cùng chênh lệch có thể giải thích. Khách có thể tăng lượng, bỏ mã hoặc chọn phương án khác theo chính sách.

Nếu thay giỏ làm phương thức COD không còn hợp lệ, không được tự chuyển sang trả trước như thể khách đã đồng ý. Giữ lựa chọn cũ ở trạng thái không còn áp dụng, nêu nguyên nhân và yêu cầu chọn lại. Cũng không được gửi lệnh thu bằng phương thức trước chỉ vì phần giao diện đang dựng lại.

## 7. Ba thời hạn và vòng đời nguồn lực không được dùng chung một nút “reset”

### 7.1. Phân biệt các đồng hồ

1. **Hạn của bản giá/điều kiện:** quyết định bản báo giá còn được dùng trong phạm vi bảo lưu hay không.
2. **Hạn giữ hàng/quyền:** quyết định nguồn lực còn bị chiếm cho ai và đến khi nào.
3. **Hạn chờ thu hoặc hoàn tất điều kiện của đơn:** thuộc tiến trình sau chấp nhận theo chính sách của đơn.

Một chính sách có thể đặt các mốc bằng nhau để đơn giản hóa, nhưng không vì vậy mà chúng là cùng một đối tượng. Trong ca chính Q18 hết 09:16, chỗ giữ có mốc gốc 09:17; khách phải đáp ứng cả điều kiện cần thiết trước chấp nhận. Sau thu đủ, tác vụ cũ không được lấy mốc 09:17 để tước hàng của đơn đang được phục vụ.

### 7.2. Quay lại nhiều lần không được kéo dài quyền vô hạn

Nếu mỗi lượt “sửa xong rồi tiếp tục” lại đặt thêm mười lăm phút, một khách có thể giữ món cuối rất lâu mà không mua. Nếu nghiệp vụ cho gia hạn, phải có điều kiện rõ: số lần, khoảng tối đa, đối tượng được gia hạn và thời điểm kiểm tra lại. Không coi tải lại trang là một yêu cầu gia hạn hợp lệ.

Cần ghi cả thời điểm cũ và kết quả gia hạn mới. Khi người mua khác đã nhận cam kết từ lượng vừa giải phóng, một yêu cầu gia hạn đến muộn không có quyền lấy ngược lượng ấy.

### 7.3. Thay giữ thất bại và thay giữ chưa rõ là hai nhánh

- **Thất bại dứt điểm:** ví dụ A cần thêm đã thuộc đơn khác. Chính sách mẫu không chấp nhận v18 đủ A:3. Có thể đề nghị A:2/C:1, đổi nguồn hoặc chờ, nhưng đó là phương án cần tính lại và có sự đồng ý; không tự nhận A:2 thay A:3.
- **Chưa rõ:** chưa biết việc chuyển giữ A/C/G đã xong hay chưa. Không tuyên bố mất giữ cũ hoặc đủ giữ mới. Khóa các thao tác gây chiếm trùng trong phạm vi liên quan và đối chiếu kết quả của đúng yêu cầu.

Lượt mã, điểm và quà cũng cần cùng cách phân biệt. Một nhãn chung “đã hủy phiên” không đủ để chứng minh cả bốn loại nguồn lực đã giải phóng thành công.

## 8. Nhiều tab, sửa đồng thời với chốt và yêu cầu gửi lại

### 8.1. Sửa thắng trước ranh giới nhận đơn

Tab T1 có Q17/v17. Khách ở T2 gửi sửa B:1 thành 0, A:2 thành 3. Nếu thay đổi được chấp nhận trước khi T1 gửi đề nghị hợp lệ, T1 không được đặt theo bản bị thay thế. Kết quả cần chỉ rõ phải xem lại v18/Q18, không tự áp Q18 vào lần bấm đang trỏ Q17.

Không chỉ so tổng. Ví dụ độc lập: hai bản đều 900.000đ nhưng bản trước mua A của nhà bán An, bản sau mua cùng mã ở nhà bán Bình. T1 phải xác nhận đúng nhà bán/phương án hiện tại. Cùng số tiền không làm cam kết cũ trở thành cam kết mới.

### 8.2. Nhận đơn thắng trước

Nếu I17 đã được cửa hàng chấp nhận thành O17 trước khi thao tác sửa có hiệu lực, việc sửa không được viết lại O17. Theo chính sách mẫu, lượng đã chuyển sang đơn được tách khỏi phần giỏ có thể sửa. Khách có thể sửa bản nháp cho lần mua khác; muốn đổi O17 phải đi qua yêu cầu đổi/hủy đơn phù hợp.

Nếu I17 đang chưa rõ kết quả, không được lấy nhánh “sửa thắng” chỉ vì điện thoại chưa thấy mã đơn. Cần đối chiếu. Mất phản hồi không phải bằng chứng từ chối.

### 8.3. Gửi lại là một loại dữ kiện riêng

| Yêu cầu đến | Kết quả cần có |
|---|---|
| Cùng mã thao tác sửa, cùng nội dung | Trả cùng bản đã nhận hoặc trạng thái hiện tại của chính thao tác; không tăng lượng thêm |
| Cùng mã thao tác sửa, đổi lượng hoặc đổi dòng | Xung đột nội dung; không áp phần chênh ngầm, không đoán đây là lần gửi hợp lệ mới |
| Cùng đề nghị đặt, cùng bản được xác nhận | Trả cùng kết quả đơn hoặc tiến trình chưa rõ; không giữ/thu lần hai |
| Cùng đề nghị đặt, dùng báo giá sau sửa | Xung đột; nội dung khác cần đề nghị mới sau khi kết quả cũ được giải quyết |
| Phản hồi bản cũ đến sau bản mới | Không kéo giao diện lùi và không khôi phục sự đồng ý cũ cho bản hiện tại |
| Tab cũ quay lại sau khi đơn đã nhận | Hiển thị kết quả/đường vào đơn; không biến nút cũ thành lần mua mới không báo trước |

Một thao tác “tăng thêm 1 A” và “đặt lượng A thành 3” cũng khác nhau. Sau khi yêu cầu tăng đã thành công, gửi lại cùng mã không được cộng thêm lần nữa. Nếu chọn biểu đạt bằng lượng đích, vẫn phải kiểm tra phiên bản gốc và phạm vi dòng; không được ghi đè thay đổi từ thiết bị khác một cách im lặng.

## 9. Tiền đến muộn, COD và đơn đã chấp nhận

### 9.1. Thu muộn thuộc đúng giao dịch cũ

Nhánh độc lập thay cho phần thành công của Q18: chưa thu, hết hạn giữ hợp lệ lúc 09:17, toàn bộ phần chưa thực hiện đã được giải phóng; A bổ sung sau đó thuộc đơn khác. Chính sách nhánh này không tiếp tục O18 khi không còn đủ nguồn lực. Lúc 09:20 thực nhận 1.030.000đ từ luồng ngân hàng cũ.

Phải ghi nhận một khoản thực thu đúng một lần và một nghĩa vụ trả lại **1.030.000đ** nếu không tiếp tục thực hiện. Không đưa khoản này sang một giỏ mới đang có giá khác, không lấy hàng của người đã nhận cam kết và không yêu cầu khách đặt lại để “khớp tiền”. Nếu cần thỏa thuận một lần mua khác, đó là đề nghị riêng có nội dung và chấp thuận riêng.

Nhánh thu muộn không có giao và trả A. Vì vậy không cộng hoàn toàn bộ 1.030.000đ với khoản hoàn A-U1 266.667đ của ca thành công. Hai nhánh có lịch sử và nghĩa vụ khác nhau.

### 9.2. COD chưa thu không có tiền để hoàn

Với một đơn COD chưa thu, khách quay lại sửa giỏ không tự làm giảm số phải thu của đơn cũ. Nếu yêu cầu đổi/hủy đơn được chấp nhận qua quy trình riêng, hệ thống mới cập nhật nghĩa vụ cần thu theo quyết định đó. Không ghi “đã hoàn” chỉ vì giá trị hàng phải giao giảm.

Nếu COD mới thu một phần, phải đối chiếu tiền thật đã thu theo phần giao, số còn phải thu và khoản thực sự dư. Không lấy tổng gốc làm nguồn tiền đã có. Thông tin “đơn trị giá 1.130.000đ” không chứng minh cửa hàng đã nhận 1.130.000đ.

### 9.3. Đơn Q17 đã nhận là một nhánh lịch sử khác

Giả sử độc lập với ca chính, I17 đã được nhận và thu/giao đủ theo Q17: A:2/B:1/C:1/G:1, tổng 1.130.000đ. Khách mở lại giỏ rồi sửa thành A:3/C:1 không làm B biến mất khỏi O17. Nếu B lỗi được nhận trả theo chính sách bảo lưu tương tự, quyền hoàn B là **360.000đ**; tiền ròng còn **770.000đ** = A 540.000 + C 200.000 + phí 30.000.

Không hoàn 400.000đ giá niêm yết B, không hoàn 100.000đ chênh tổng Q17/Q18 và không lấy 266.667đ của A ở Q18. Đúng món nhưng sai phiên bản tiền vẫn là một lỗi quyền lợi.

## 10. Dữ liệu bàn giao, trạng thái giải thích và sơ đồ quyết định

### 10.1. Hồ sơ tối thiểu cho một lần quay lại

| Nhóm dữ liệu | Nội dung cần giữ | Mục đích đối chiếu |
|---|---|---|
| Nguồn ý định | Giỏ, bản giỏ, phần chọn, dòng/đơn vị nguồn | Biết khách đang sửa cái gì, không đưa hàng chưa chọn vào tiền |
| Phiên trước/sau | Mã phiên, bản chuẩn bị, quan hệ thay thế, trạng thái hiện hành | Tab cũ không tạo lời hứa khác với bản đang tiếp tục |
| Lần sửa | Mã thao tác, nội dung, bản gốc, kết quả và lý do từ chối nếu có | Phân biệt gửi lại, yêu cầu mới và xung đột |
| Báo giá | Tiền theo dòng/đơn vị, mã/quà/phí, điều kiện và thời hạn | Giải thích vì sao tiền đổi hoặc cùng tổng nhưng quyền hoàn đổi |
| Chấp thuận | Chủ thể, nội dung/bản được đồng ý, thời điểm và kết quả | Chứng minh khách chấp thuận đúng tập mua chứ không chỉ bấm nút |
| Nguồn lực | Giữ trước/sau, lượng từng nguồn, quyền hữu hạn, hạn và kết quả chuyển | Không chiếm trùng, không hồi sinh nguồn đã hết |
| Đề nghị và đơn | Định danh đề nghị, nội dung liên kết, chưa rõ/từ chối/chấp nhận, đơn kết quả | Không tạo lần mua thứ hai để che kết quả lần đầu |
| Tiền | Thực thu, nghĩa vụ hoàn, khoản chờ và thành công theo giao dịch | Không dùng điều hướng hoặc thông báo thất bại làm bằng chứng tiền |

Chỉ lưu dữ liệu cần thiết để thực hiện và giải thích giao dịch. Không vì muốn đối chiếu mà thu thêm thông tin cá nhân không liên quan. Khi đổi tài khoản trên thiết bị chung, bản gợi lại phải được kiểm tra theo chủ thể đang có quyền truy cập; không trộn người nhận hoặc chứng từ của tài khoản khác.

### 10.2. Diễn đạt trạng thái cho khách

- “Đã lưu thay đổi trong giỏ; cần xem lại tổng tiền trước khi mua” khác “đơn đã được thay đổi”.
- “Đang kiểm tra kết quả lần đặt trước” khác “đặt thất bại, vui lòng thử đơn mới”.
- “Không còn giữ được một A cho phương án mới” khác “giỏ trống”.
- “Khoản hoàn đã được yêu cầu, đang chờ kết quả” khác “khách đã nhận tiền”.
- “Phiên chuẩn bị này đã được thay thế” khác “đơn cũ bị hủy”.

Thông báo phải nêu hành động tiếp theo gắn với đúng trạng thái. Không đặt nút tạo đơn mới nổi bật trong nhánh chưa rõ mà không có cơ chế bảo vệ chống trùng; cũng không bắt khách tự đoán phải quay về tab nào để tìm kết quả.

### 10.3. Luồng tổng quát

```mermaid
flowchart TD
    A["Khách quay lại sửa giỏ"] --> B{"Đề nghị cũ có kết quả gì?"}
    B -->|"Chưa rõ"| C["Đối chiếu đúng đề nghị; không chốt thay thế"]
    C --> B
    B -->|"Đã chấp nhận"| D["Mở đơn; sửa giỏ tương lai hoặc yêu cầu đổi đơn riêng"]
    B -->|"Chưa gửi hoặc đã từ chối dứt điểm"| E["Mở đúng phần giỏ được phép sửa"]
    E --> F["Nhận thay đổi trên phiên bản hợp lệ"]
    F --> G["Thay thế bản chuẩn bị cũ; tính lại hàng, quyền và phí"]
    G --> H{"Khách đồng ý đúng bản mới?"}
    H -->|"Chưa"| E
    H -->|"Có"| I["Kiểm tra hiệu lực và thay giữ theo nhu cầu"]
    I --> J{"Kết quả nguồn lực?"}
    J -->|"Chưa rõ"| K["Đối chiếu chính lần thay giữ"]
    K --> J
    J -->|"Thiếu hoặc không hợp lệ"| E
    J -->|"Đủ và hợp lệ"| L["Gửi đề nghị gắn đúng bản; đọc lại nếu gửi lặp"]
    L --> M["Lưu kết quả đơn; bảo toàn cam kết theo từng dòng"]
```

Sơ đồ không có đường từ “đã chấp nhận” quay vào sửa trực tiếp cùng đơn. Nếu nghiệp vụ cho sửa đơn, phải bổ sung một luồng riêng kiểm tra phần đã thu, đã giao, nguồn giữ và sự đồng ý cần thiết. Việc cửa hàng có chức năng đổi đơn không cho phép bỏ qua ranh giới giữa đổi giỏ và đổi cam kết.

## 11. Ma trận 24 tiêu chí nghiệm thu theo kết quả quan sát được

Các ca dưới đây dùng chính sách mẫu của bài. Ca có ghi **nhánh độc lập** phải đặt lại dữ kiện trước khi chạy, không cộng tiền, tồn hoặc số đơn giữa các nhánh.

| Mã | Điều kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| QR01 | Q17 chưa gửi đặt; khách quay lại lúc 09:04 | Mở đúng G17 v17 và phần đã chọn; chưa có khoản thực thu hoặc đơn được coi đã nhận |
| QR02 | Khách chỉ mở giỏ rồi không sửa | Không tự tạo bản mua khác hay gia hạn Q17/H17; khi tiếp tục vẫn kiểm tra căn cứ hiện hành |
| QR03 | Bỏ B, tăng A thành 3, giữ C; sửa được nhận thành v18 | Q17 bị thay thế cho đặt mới; v18 ghi A:3/C:1, không còn B trong phần mua |
| QR04 | Lập Q18 theo v18 | M100 100.000đ chỉ phân bổ cho A; hàng ròng 1.000.000đ, quà G:1, phí 30.000đ, tổng 1.030.000đ |
| QR05 | Đối chiếu các A của Q18 | A-U1/U2/U3 ròng 266.667/266.667/266.666đ; tổng phân bổ khớp, không đổi theo thứ tự hiển thị |
| QR06 | Nhánh độc lập: bỏ B nhưng giữ A:2/C:1 | M100 không đủ ngưỡng, không G; tổng 830.000đ; giải thích thay đổi quyền, không chỉ thay ô lượng |
| QR07 | Q17 đã bị thay thế nhưng tab cũ bấm xác nhận trước 09:10 | Không nhận đơn theo Q17, không tự coi là đồng ý Q18; trả thay đổi phải xem lại |
| QR08 | Giữ thành công cho Q18 từ H17 | Chỉ thêm một A, trả một B, giữ nguyên C và một G; khả dụng A:1/B:1/C:4/G:0, không cộng hai bộ giữ |
| QR09 | Nhánh độc lập: cả hai A còn khả dụng đã thuộc các đơn khác trước thay giữ | Không cam kết A:3; giữ kết quả cũ/mới theo chính sách rõ và đề nghị phương án mới, không tự giảm lượng rồi đặt |
| QR10 | Thay giữ chưa rõ kết quả, khách bấm tiếp hai lần | Đối chiếu cùng yêu cầu; không tạo giữ trùng hoặc tuyên bố đã giải phóng khi chưa biết |
| QR11 | Khách quay lại rồi vào checkout nhiều lần | Không tự kéo dài Q17/Q18 hoặc hạn gốc H17 09:17; nếu có gia hạn phải có quyết định riêng |
| QR12 | Giữ địa chỉ và phương thức trả khi quay lại, nhưng lượng mới làm điều kiện thay đổi | Gợi lại dữ liệu nhập, kiểm tra lại phí/phương thức; không tự chuyển lựa chọn mà coi đã được đồng ý |
| QR13 | Khách sửa ở T2 trước khi T1 gửi đặt được nhận | T1 không chốt bản cũ; không ghi đè v18 bằng phản hồi v17 đến muộn |
| QR14 | Nhánh độc lập: I17 đã được nhận trước khi yêu cầu sửa có hiệu lực | Lưu O17 theo Q17; giỏ sửa không đổi lượng/tiền của O17, không âm thầm hủy đơn |
| QR15 | I17 mất phản hồi, chưa xác định nhận hay từ chối | Hiển thị cần đối chiếu; không tạo đề nghị mới cho cùng lần mua chỉ vì khách quay lại |
| QR16 | Cùng mã sửa được gửi lại với nội dung cũ, rồi một lần với nội dung khác | Cùng nội dung không tác động thêm; khác nội dung trả xung đột, không áp chênh ngầm |
| QR17 | I18 được chấp nhận, mất phản hồi rồi gửi lại cùng nội dung | Một O18, một tập giữ A:3/C:1/G:1; đọc lại kết quả hoặc trạng thái chính I18 |
| QR18 | Cùng I18 nhưng thay Q18 bằng báo giá khác | Không nhận như gửi lại hợp lệ; yêu cầu giải quyết kết quả cũ và dùng đề nghị phù hợp cho ý định mới |
| QR19 | O18 thu đủ 09:09, tác vụ hết chờ thu cũ chạy 09:17 | Không giải phóng hàng đang phục vụ O18; không tăng khả dụng giả cho người khác |
| QR20 | Nhánh độc lập: hết giữ hợp lệ, không tiếp tục, thực thu muộn 1.030.000đ tới hai lần | Một thực thu và một nghĩa vụ hoàn toàn bộ 1.030.000đ; không lấy A của đơn khác hoặc cộng vào giỏ mới |
| QR21 | Ca chính giao đủ, A-U1 lỗi được nhận trả theo chính sách mẫu | Duyệt 266.667đ từ Q18; không dùng Q17 hoặc giá danh mục mới; G được miễn thu hồi có căn cứ |
| QR22 | R-AU1 đang chờ, hồ sơ gửi lại hoặc hồ sơ khác nhắm cùng đơn vị | Quyền 266.667đ đã bị chiếm, không cấp thêm; hai thông báo thành công chỉ ghi một lần, ròng 763.333đ |
| QR23 | Nhánh O17 độc lập đã thu/giao đủ, khách sửa giỏ rồi trả B lỗi | O17 không bị v18 viết lại; một quyền hoàn B 360.000đ, tiền ròng 770.000đ |
| QR24 | Đổi tài khoản ở thiết bị chung hoặc mở lại trang cũ của chủ thể khác | Không gợi lại trái quyền người nhận/chứng từ; kiểm tra lại chủ thể và không dùng quyền ưu đãi của phiên trước |

Khi ghi kết quả nghiệm thu, cần giữ mã bản giỏ, báo giá, đề nghị và khoản thu/hoàn đã dùng. Một ảnh chụp tổng tiền không đủ chứng minh QR08, QR15 hoặc QR22. Các ca đó cần đối chiếu lượng giữ, trạng thái đề nghị và quyền hoàn đang mở.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả hoặc dấu hiệu nhận biết | Cách đặc tả lại |
|---|---|---|
| Coi nút quay lại là lệnh hủy phiên và mọi thứ liên quan | Đơn đã nhận hoặc khoản thu đang về bị mất dấu | Đọc trạng thái đề nghị/đơn trước, tách điều hướng khỏi quyết định hủy |
| Giữ báo giá cũ chỉ vì chưa hết giờ | Giỏ A:3/C:1 nhưng tiền vẫn tính cho A:2/B:1/C:1 | Hiệu lực phải bao gồm tập mua, cấu hình và điều kiện, không chỉ hạn |
| Tính lại tổng nhưng giữ phân bổ cũ | Tổng có thể khớp trong khi tiền hoàn một món sai | Tính và chốt đến đơn vị theo quy tắc phần dư, lưu bản trước/sau |
| Đồng ý tổng được tái dùng cho bản khác cùng tổng | Khách bị chuyển nhà bán, nguồn quyền hoặc điều kiện nhận | Gắn đồng ý với nội dung có phiên bản, không gắn với một con số |
| Mỗi lần vào lại tạo thêm một bộ giữ | Món cuối hoặc quà bị chiếm nhiều lần bởi cùng lần mua | Thay giữ theo quan hệ trước/sau và nhận diện ý định; kiểm tổng nguồn |
| Giải phóng cũ rồi báo mới đã giữ khi chưa biết kết quả | Khách tưởng chắc có hàng nhưng A mới đã thuộc người khác | Có trạng thái đang thay/chưa rõ; chỉ báo thành công khi kết quả đủ |
| Quay lại tự gia hạn mọi đồng hồ | Một khách kéo dài giữ hàng vô hạn, tab cũ dùng quyền quá hạn | Hạn gốc rõ; gia hạn là quyết định riêng có điều kiện và giới hạn |
| Đọc mất phản hồi là đặt thất bại | Một lần mua sinh hai đơn hoặc thu hai lần | Đối chiếu cùng đề nghị, phân biệt chưa rõ với bị từ chối dứt điểm |
| Dùng cùng khóa cho đề nghị sau sửa | Kết quả cũ bị gắn cho tập hàng mới hoặc chấp nhận nội dung lẫn | Khác nội dung là xung đột; đề nghị mới chỉ sau xử lý kết quả cũ |
| Phản hồi cũ ghi đè giỏ mới | B vừa xóa xuất hiện lại, mã mất điều kiện lại hiện hợp lệ | So phiên bản/kết quả đã nhận, không để thứ tự mạng quyết định ý định |
| Sửa giỏ làm đổi trực tiếp đơn chờ thu | Cửa hàng nhận tiền theo một bản nhưng giao theo bản khác | Đơn có bản chốt riêng; đổi đơn phải kiểm tra và có kết quả riêng |
| Hết hạn chờ thu cũ giải phóng đơn đã thu đủ | Bán lượng đang phục vụ cho người khác | Phân biệt giữ chuẩn bị với nghĩa vụ phục vụ sau chấp nhận/thu |
| Dùng giá giỏ hiện tại để hoàn món của đơn cũ | Hoàn A 270.000đ thay 266.667đ hoặc hoàn B theo chênh tổng | Dùng đơn vị và phân bổ của đúng đơn đã nhận, trừ phần đã/đang hoàn |
| Thông báo “đã lưu thay đổi” nhưng không nói phạm vi | Khách tưởng đơn đã đổi trong khi chỉ có nháp tương lai | Nêu rõ giỏ, đề nghị hay đơn được tác động, cùng bước cần tiếp theo |

Một cách phát hiện sớm là yêu cầu người phân tích giải thích cùng ca cho ba phía: khách muốn mua gì, kho đang dành hàng cho ai và đối soát đang giữ bao nhiêu tiền. Nếu mỗi phía phải nhìn một phiên bản khác mà không có quan hệ chuyển đổi rõ, luồng quay lại chưa được đặc tả xong.

## Bài thực hành

Các bài độc lập với nhau và với ca G17. Trước khi xem gợi ý, hãy lập bản giỏ, bản tiền và quan hệ giữ/đơn của riêng bài. Không cộng các nhánh thay thế vào một lịch sử thu/hoàn.

### Bài 1. Sửa lượng làm đổi ngưỡng và phân bổ

Giỏ V21 có X × 2, mỗi X 250.000đ; Y × 1 giá 300.000đ. Khách chọn mua hết. Mã M80 giảm 80.000đ nếu tiền hàng trước mã đạt ít nhất 700.000đ, chỉ X nhận giảm. Phí giao cố định 20.000đ, không có quà, điểm hay nguồn số dư. Phiên cũ chưa gửi đặt; hàng đủ, chưa có tiền thu.

Khách quay lại và bỏ Y, giữ X × 2. Sau đó họ đổi ý tăng X thành 3, không thêm lại Y. Mỗi thay đổi được nhận thành bản riêng trước khi vào checkout. Nếu bản X × 3 được nhận đơn rồi giao đủ, một X lỗi được nhận trả; chính sách bảo lưu ròng các X còn lại và không hoàn phí giao. Lấy phần nguyên của mức giảm lý tưởng trước; số đồng còn lại cấp mỗi đơn vị một đồng theo phần lẻ giảm dần, hòa thì ưu tiên định danh đơn vị giảm dần (U3 trước U2 trước U1).

1. Tính tổng ban đầu và tiền ròng một X ở bản đầu.
2. Tính bản sau khi chỉ bỏ Y. Có được tiếp tục M80 của bản đầu không?
3. Tính bản X × 3, phân bổ 80.000đ đến từng đơn vị và tổng cần xác nhận.
4. Khách trả X-U1 của bản X × 3. Tính quyền hoàn và tiền ròng sau hoàn. Vì sao không dùng tiền ròng X của bản đầu?
5. Nêu kết quả nếu tab cũ vẫn bấm xác nhận bản đầu sau khi các thay đổi được nhận, dù bản đầu chưa hết hạn thời gian.

<details>
<summary>Gợi ý tự đối chiếu Bài 1</summary>

1. Tiền hàng đầu 800.000đ, đủ M80. X tổng 500.000đ nhận giảm 80.000đ, mỗi X giảm 40.000đ và ròng 210.000đ. Y ròng 300.000đ. Tổng cần trả 720.000 + 20.000 = **740.000đ**.
2. Bỏ Y còn 500.000đ, không đủ ngưỡng 700.000đ. M80 không tiếp tục chỉ vì từng được tính ở bản trước. Tổng mới là **520.000đ**. Không có khoản hoàn nào vì chưa thu, chưa có đơn.
3. X × 3 có nền 750.000đ, đủ M80. Giảm lý tưởng mỗi X 26.666,666…đ. Lấy nguyên được 79.998đ, cần cấp thêm hai đồng giảm; theo thứ tự ưu tiên đã quy định, X-U2 và X-U3 nhận thêm một đồng. Kết quả giảm U1/U2/U3 là **26.666/26.667/26.667đ**; ròng **223.334/223.333/223.333đ**. Tổng hàng ròng 670.000đ, cộng phí 20.000đ thành **690.000đ**. Có thể chọn thứ tự ổn định khác khi đặc tả, nhưng một khi bài đã chốt phải dùng nhất quán.
4. U1 của đơn này ròng **223.334đ**, nên quyền hoàn đúng số đó. Sau hoàn còn **466.666đ**, bằng hai X còn lại 446.666đ và phí 20.000đ. Bản đầu ròng 210.000đ/X thuộc lượng và phân bổ khác, không phải căn cứ của đơn X × 3.
5. Bản đầu đã bị thay thế cho việc đặt mới khi thay đổi vật chất được nhận. Tab cũ không được nhận đơn X:2/Y:1 hoặc tự chuyển sang X:3 mà coi khách đã đồng ý. Phải hiển thị bản có quyền tiếp tục và yêu cầu chấp thuận phù hợp.

</details>

### Bài 2. Thay giữ qua hai hạn, thành công và thiếu nguồn

Giỏ có M:2 và N:1. Chỗ giữ H2 đã chiếm đúng M:2/N:1 lúc 10:00, hạn đến trước 10:15; báo giá Q2 có hạn trước 10:08. Trước H2, nguồn có M:5/N:1 và không có nghĩa vụ khác. Khách chưa gửi đặt, quay lại lúc 10:04 rồi sửa thành M:4/N:0. Theo chính sách, giữ cũ còn đến hạn gốc trong khi sửa và thay giữ được thực hiện khi tiếp tục checkout; không tự gia hạn.

Bản Q3 lập 10:06 cho M:4, dùng trước 10:14. Mỗi M 180.000đ, giảm cấp tập chọn 72.000đ chia đều cho bốn M, phí 25.000đ, không có quyền lợi khác. Phương thức ngân hàng. Nếu thành công thì trả một M lỗi theo chính sách bảo lưu giá và không hoàn phí giao.

Nhánh A: chưa ai khác lấy M; thay giữ đủ, I3 được nhận lúc 10:07 và thu đủ 10:09. Nhánh B thay cho A: trước thay giữ, người khác đã nhận cam kết hai M từ lượng khả dụng. Không giả định cửa hàng được lấy ngược lượng của họ.

1. Tính lượng khả dụng ngay sau H2 và chênh lệch nguồn lực cần cho phương án mới.
2. Với A, tính lượng giữ/khả dụng sau thay và tổng tiền cần thu. Hạn nào không được tự kéo dài?
3. Tác vụ 10:15 có được giải phóng hàng của nhánh A đã thu đủ không? Khi trả một M, quyền hoàn và tiền ròng là bao nhiêu?
4. Với B, phương án M:4 có còn đủ không? Nêu trạng thái có thể cam kết và lựa chọn cần đưa cho khách, không âm thầm giảm lượng.
5. Nếu kết quả thay giữ chưa rõ thay vì bị từ chối dứt điểm, có được gửi một lần thay mới rồi giải phóng H2 theo suy đoán không?

<details>
<summary>Gợi ý tự đối chiếu Bài 2</summary>

1. Sau H2, đang giữ M:2/N:1, khả dụng M:3/N:0. Nhu cầu mới tăng hai M, bỏ một N. Không cần giữ thêm toàn bộ bốn M ngoài hai M cũ.
2. Nhánh A kết thúc với M:4/N:0 đang giữ; khả dụng M:1/N:1. Giá hàng 720.000đ, giảm 72.000đ còn 648.000đ, mỗi M ròng 162.000đ; tổng thu **673.000đ**. Q3 hết 10:14, hạn giữ gốc 10:15 không kéo dài chỉ vì có Q3 hoặc khách vào lại trang. Q2 hết 10:08 và bị thay thế về nội dung, không được dùng để đặt M:4.
3. Đã thu đủ theo quyết định hợp lệ và chuyển sang phục vụ thì tác vụ chờ thu cũ không có quyền giải phóng. Một M lỗi có quyền hoàn **162.000đ**; sau hoàn còn **511.000đ** = ba M 486.000đ + phí 25.000đ. Nhận M về chưa tự chứng minh bán lại được.
4. Người khác đã chiếm hai trong ba M rảnh, còn một M có thể bổ sung. Cộng với hai M của H2 chỉ đủ ba, không đủ bốn. Không báo phương án M:4 đã được giữ. Theo chính sách, giải thích thiếu một M, nêu phương án M:3 hoặc nguồn khác nếu có bằng chứng; phương án mới phải được tính và đồng ý lại. Không khẳng định khách đã đồng ý mua ba.
5. Không. Chưa rõ không phải thất bại. Phải đối chiếu đúng lần thay, giữ được liên kết trạng thái trước/sau và ngăn hai lần chiếm trùng. Chỉ giải phóng hoặc chuyển khi có căn cứ quyết định tương ứng.

</details>

### Bài 3. Đặt chưa rõ, quay lại và hai kết thúc không được cộng chung

Ca độc lập. Q7 cho P × 2, mỗi P 200.000đ; Q × 1 giá 300.000đ. M70 giảm 70.000đ trên toàn bộ hàng theo tỷ trọng; phí 20.000đ. Không có quà, điểm, số dư. Giá theo đơn vị sau giảm được chốt: mỗi P 180.000đ, Q 270.000đ. Tổng cần trả 650.000đ. Khách gửi I7 lúc 11:00 nhưng trình duyệt không nhận được phản hồi. Hạn giữ/chờ thu của tiến trình là trước 11:15 nếu chưa chuyển sang phục vụ.

Lúc 11:01 khách quay lại, muốn bỏ Q, giữ P × 2. Giả sử phương án mới nếu được thực hiện như lần mua khác sẽ mất M70 do ngưỡng 600.000đ, nên tổng 420.000đ. Việc muốn sửa không chứng minh I7 đã thất bại.

Nhánh A: đối chiếu cho thấy I7 đã được nhận thành O7 lúc 11:00; sau đó ngân hàng thu đủ 650.000đ lúc 11:02, giao đủ. Q lỗi được nhận trả, bảo lưu ròng P và không hoàn phí giao. Nhánh B độc lập: kết quả đối chiếu xác nhận tiến trình không tiếp tục sau hết giữ hợp lệ, không giao, toàn bộ giữ đã giải phóng; một P đã thuộc đơn khác. Lúc 11:18 thực nhận muộn 650.000đ từ luồng cũ, thông báo được gửi hai lần.

1. Đặc tả hành động an toàn ở 11:01 khi I7 còn chưa rõ. Có thể coi 420.000đ là số tiền mới của O7 không?
2. Trong A, xác định kết quả sửa giỏ đối với O7 và số đơn khi I7 được gửi lại cùng nội dung.
3. Trong A, tính quyền hoàn Q và tiền ròng sau hoàn; nêu giới hạn khi khoản hoàn đang chờ.
4. Trong B, nêu cách ghi tiền và xử lý hàng; tính tổng nghĩa vụ hoàn do khoản thu muộn. Vì sao không cộng với hoàn Q của A?
5. Viết ba tiêu chí nghiệm thu ngắn cho ba điểm: chưa rõ, gửi lại đổi nội dung và kết quả hoàn thành công gửi lặp.

<details>
<summary>Gợi ý tự đối chiếu Bài 3</summary>

1. Giữ mã I7, đối chiếu kết quả và không chốt đề nghị thay thế cho cùng lần mua khi chưa biết kết quả. Có thể lưu mong muốn bỏ Q trong bản nháp tương lai được tách rõ nếu chính sách cho, nhưng không sửa cam kết hoặc tự chuyển tiền. **420.000đ không tự là số tiền mới của O7**.
2. O7 giữ P:2/Q:1 theo Q7. Sửa giỏ không tự bỏ Q khỏi O7; phải dùng quy trình đổi/hủy đơn riêng nếu muốn tác động. Gửi lại I7 cùng nội dung trả cùng O7 hoặc trạng thái của nó, không sinh O7 thứ hai và không thu lần hai.
3. Q có quyền hoàn **270.000đ**. Tiền ròng sau hoàn là **380.000đ** = hai P 360.000đ + phí 20.000đ. Khoản 270.000đ đang chờ đã chiếm phần quyền, không cấp lại cho hồ sơ khác; hai thông báo thành công chỉ ghi một khoản.
4. Ghi một thực thu 650.000đ đúng giao dịch cũ và một nghĩa vụ hoàn **650.000đ**, không tự phục hồi P hoặc lấy P đã thuộc người khác. A là nhánh đã giao rồi trả Q; B chưa giao và không tiếp tục. Không cộng 270.000đ của A vào B thành 920.000đ. Trong B cũng không chuyển 650.000đ sang phương án 420.000đ khi chưa có đề nghị và chấp thuận riêng.
5. Ví dụ: (a) I7 chưa rõ, khi khách quay lại thì giữ tiến trình đối chiếu I7, không tạo đơn thay thế; (b) I7 đang gắn Q7, khi gửi cùng khóa với bản bỏ Q thì báo xung đột, không trả kết quả cũ như thể nhận bản mới; (c) khoản hoàn Q 270.000đ đã thành công, khi kết quả đến lần nữa thì lũy kế vẫn 270.000đ, tiền ròng vẫn 380.000đ.

</details>

### Bài 4. Đặc tả tổng hợp khi hàng cuối, đơn chưa rõ và hoàn đang chờ

Ca độc lập. Giỏ v40 chọn K:1 giá 400.000đ và L:2, mỗi L 150.000đ. M70 giảm 70.000đ theo tỷ trọng toàn bộ hàng nếu tiền hàng trước mã đạt 600.000đ. Bản Q40 đã chốt K ròng 360.000đ, mỗi L ròng 135.000đ; phí giao cố định 20.000đ. Không có quà, điểm, số dư hay khoản thuế/phí khác. Nguồn trước giữ có K:1/L:4; H40 đã giữ K:1/L:2 đến trước 14:15. Q40 có hạn trước 14:08. Không có nghĩa vụ khác tại lúc giữ.

I40 gắn Q40 được gửi lúc 14:02 nhưng mất phản hồi. Lúc 14:03 khách muốn bỏ L-U2, giữ K:1/L:1; khách khác muốn mua K cuối lúc 14:04. Giữ cũ còn đến hạn gốc trong khi sửa, việc sửa không tự gia hạn. Phương án mới, nếu được phép tiếp tục, có Q41 lập 14:05 dùng trước 14:12, phí giao vẫn 20.000đ.

- **Nhánh A:** Đối chiếu xác nhận I40 đã được nhận thành O40 lúc 14:02, thu đủ theo Q40 lúc 14:06 và giao đủ. L-U1 lỗi được nhận trả; bảo lưu giá hàng còn lại, không hoàn phí giao. R1 cho L-U1 đang chờ, khách gửi lại R1 rồi gửi R2 cũng nhắm L-U1.
- **Nhánh B độc lập:** Đối chiếu lúc 14:03 xác nhận I40 đã bị từ chối dứt điểm; H40 vẫn còn hiệu lực và chưa bị giải phóng. Bản sửa v41 được nhận trước khi thay giữ thành công lúc 14:05. I41 được nhận 14:06, thu đủ 14:07 và chuyển sang phục vụ.
- **Biến thể B-muộn thay cho kết thúc có thu của B:** I41 chưa được chuyển sang phục vụ; đến 14:15 hết chờ thu, tiến trình không tiếp tục và toàn bộ giữ được giải phóng hợp lệ. Người khác được nhận cam kết K sau đó. Thực thu từ luồng I41 đến lúc 14:17, thông báo thu gửi hai lần; chính sách không tiếp tục đơn đã hết giữ.

Yêu cầu đầu ra:

1. Lập quyết định tại 14:03 khi I40 còn chưa rõ: nêu dữ liệu tối thiểu cần đối chiếu, việc được lưu và việc phải chặn.
2. Với A, tính số tiền O40, số đơn khi gửi lại I40, quyền hoàn L-U1, phần quyền còn có thể cấp thêm cho R2 và tiền ròng sau khi R1 thành công một lần.
3. Với B, tính Q41, chênh giữ và lượng khả dụng sau thay; kết luận quyền mua K của khách khác tại 14:04 và quyền của tác vụ hết hạn 14:15. Chỉ ra hai hạn riêng phải giữ đúng.
4. Với B-muộn, tính một nghĩa vụ hoàn đúng; viết bốn tiêu chí Given–When–Then lần lượt cho: I40 chưa rõ, cùng I40 nhưng gửi nội dung bỏ L-U2, tab Q40 cũ sau v41, và thông báo thu muộn gửi lặp.

<details>
<summary>Gợi ý tự đối chiếu Bài 4</summary>

1. Đối chiếu đúng I40, bản nội dung Q40/v40, trạng thái nhận/từ chối, đơn nếu có và các quan hệ giữ/thu; không suy đoán từ trang trắng. Có thể lưu mong muốn K:1/L:1 vào nháp tương lai nếu tách rõ khỏi cam kết. Chặn chốt thay thế và khoản thu mới cho cùng ý định mua khi I40 chưa rõ; không tự hủy O40 hay trả H40 chỉ vì khách bấm quay lại.
2. Q40 = 700.000 − 70.000 + 20.000 = **650.000đ**. I40 gửi lại cùng nội dung vẫn là một O40, không thêm một đơn K cuối. Sửa giỏ không bỏ L-U2 khỏi O40. L-U1 có quyền hoàn **135.000đ**; R1 đang chờ đã chiếm toàn bộ phần này nên **R2 được cấp thêm 0đ**, không phải còn 135.000đ vì tiền chưa về. Sau khi R1 thành công một lần, tiền ròng **515.000đ** = K 360.000 + L-U2 135.000 + giao 20.000. Lặp kết quả thành công không làm ròng giảm lần nữa.
3. Hàng mới trước giảm là 550.000đ, dưới ngưỡng 600.000đ nên M70 không còn hợp lệ. **Q41 = 570.000đ**. Thay giữ chỉ trả L:1, không cần chiếm thêm K; giữ còn K:1/L:1, khả dụng **K:0/L:3**. K đã được H40 giữ nên khách khác không được nhận cam kết K tại 14:04, dù I40 đã bị từ chối, vì ca xác nhận H40 vẫn hiệu lực. Q41 dùng trước **14:12**; hạn giữ gốc trước **14:15**, không tự gia hạn. Trong kết thúc B đã thu đủ và chuyển phục vụ, tác vụ 14:15 không được trả K/L vào khả dụng. Bị từ chối đặt không được tự suy ra đã giải phóng giữ; phải đọc kết quả tài nguyên riêng.
4. B-muộn có một thực thu **570.000đ** và một nghĩa vụ hoàn **570.000đ**. Không lấy lại K của người khác, không cộng hoàn L 135.000đ từ A. Bốn AC có thể viết: (a) Given I40 chưa rõ, When khách quay lại, Then đối chiếu I40 và không chốt thay thế; (b) Given I40 gắn Q40, When gửi cùng mã với nội dung bỏ L-U2, Then báo xung đột nội dung, không nhận như yêu cầu gửi lại hợp lệ; (c) Given v41 đã được nhận và Q40 bị thay thế, When tab Q40 chốt mới, Then yêu cầu xem và đồng ý bản được phép tiếp tục, không lập đơn cũ; (d) Given I41 hết giữ hợp lệ, không tiếp tục và có một thực thu muộn 570.000đ, When cùng thông báo thu đến lần hai, Then vẫn một khoản thu, một nghĩa vụ hoàn 570.000đ, không khôi phục giữ hay tạo đơn phục vụ mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao vẫn cần kiểm tra quyền đặt theo bản khi báo giá chưa hết hạn thời gian?
2. Hai bản có cùng tổng tiền nhưng thay nhà bán có thể dùng chung sự đồng ý cũ không? Vì sao?
3. Một thay giữ đã thành công nhưng phản hồi đến trễ khác gì một thay giữ bị từ chối dứt điểm?
4. Vì sao giữ địa chỉ đã nhập không đồng nghĩa bảo lưu mức phí hoặc quyền dùng phương thức trả?
5. Trong hoàn một phần, vì sao số đã thu trừ số đã hoàn thành công chưa đủ để xác định quyền hoàn còn mở?
6. Khi khách chỉ mở lại giỏ mà không sửa, có cần tạo báo giá mới và gia hạn giữ vô điều kiện không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Thời gian chỉ là một điều kiện. Tập mua, phiên bản, điều kiện ưu đãi hoặc quan hệ thay thế có thể đã đổi; bản bị thay thế không được dùng để đặt mới dù đồng hồ chưa hết.
2. Không. Chủ thể bán và điều kiện giao, đổi trả có thể đổi dù tổng bằng nhau; phải trình bày nội dung mới và lấy sự đồng ý tương ứng, không tái dùng sự đồng ý một con số.
3. Bị từ chối dứt điểm cho biết phương án không được chấp nhận theo kết quả xác nhận. Phản hồi trễ tạo khoảng chưa rõ ở phía gọi, trong khi nguồn có thể đã bị chiếm; cần đọc lại cùng thao tác trước khi thay mới để tránh giữ trùng hoặc giải phóng sai.
4. Địa chỉ lưu là thông tin tiện nhập, không phải cam kết giá. Lượng, trọng lượng, vùng phục vụ hoặc hạn mức có thể làm phí và phương thức mất điều kiện; cần kiểm tra lại rồi xin đồng ý nếu thay đổi trọng yếu.
5. Các hồ sơ đã duyệt đang chờ cũng chiếm quyền của đúng đơn vị. Chỉ trừ hoàn thành công sẽ cho phép hai hồ sơ cùng lấy một phần quyền; còn phải xét đơn vị đủ điều kiện, số đang chờ, phần đã hoàn và chính sách phí/quà.
6. Không. Mở lại không tạo thêm ý định mua hay làm mới nguồn lực tự động. Kiểm tra bản còn được phép tiếp tục; chỉ lập lại hoặc gia hạn khi có điều kiện và quyết định riêng, tránh giữ hàng vô hạn.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ giỏ, phần hàng được chọn, báo giá, đề nghị và đơn nào bị tác động khi quay lại.
- [ ] Kiểm tra trạng thái đề nghị cũ trước khi cho chốt thay thế; có lối đối chiếu khi chưa rõ.
- [ ] Gắn mọi thay đổi lượng với bản nền hợp lệ; phản hồi tab cũ không ghi đè bản mới.
- [ ] Tính lại ngưỡng, đối tượng nhận giảm, quà và phí theo phần mua mới, không tính hàng bỏ chọn.
- [ ] Cộng phân bổ đến đơn vị khớp tổng giảm và ròng; quy tắc xử lý phần dư không phụ thuộc thứ tự hiển thị.
- [ ] Loại quyền đặt mới của bản bị thay thế và lấy đồng ý lại cho thay đổi trọng yếu, kể cả khi tổng bằng nhau.
- [ ] Đối chiếu giữ cũ/mới theo nguồn và chênh lượng; không giữ đôi hoặc lấy lượng đã thuộc đơn khác.
- [ ] Kiểm thử thiếu món cuối và kết quả thay giữ chưa rõ; không tự giảm lượng hay báo chắc có hàng.
- [ ] Giữ riêng hạn báo giá, hạn giữ, hạn chờ thu; không tự kéo dài và không giải phóng đơn đang phục vụ.
- [ ] Kiểm thử cùng mã/cùng nội dung, cùng mã/khác nội dung, thông báo thu/hoàn lặp và tiền đến muộn.
- [ ] Dùng phân bổ của đúng đơn cho trả một phần; trừ cả quyền đang chờ và đã hoàn thành công theo đơn vị.
- [ ] Ghi rõ phạm vi thông báo cho khách, giới hạn truy cập khi đổi tài khoản và bằng chứng để đối soát hàng/tiền.

## Ghi nhớ

Quy tắc cần mang sang đặc tả thực tế là: **cho phép tiếp tục sửa ý định mà không viết lại kết quả đã nhận**. Để làm được điều đó, phải có phiên bản phần mua, bản tiền có hiệu lực, chấp thuận đúng nội dung, quan hệ thay giữ và đường đối chiếu đề nghị chưa rõ. Nút quay lại chỉ là điểm khởi đầu; sự nhất quán của hàng, quyền và tiền mới là kết quả cần nghiệm thu.

## Tài liệu tham khảo

- [commercetools — Carts](https://docs.commercetools.com/api/projects/carts): Tra cứu vòng đời giỏ, phiên bản và thao tác tính lại để phân biệt dữ liệu giỏ đã lưu với giá/ưu đãi hiện hành khi quay lại.
- [commercetools — Orders](https://docs.commercetools.com/api/projects/orders): Tra cứu việc tạo đơn từ giỏ và thông tin dòng đơn, làm điểm đối chiếu cho ranh giới giỏ đang sửa với đơn đã được nhận.
- [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra cứu nguyên tắc gửi lại cùng thao tác và kiểm tra nội dung không khớp; không suy rộng thời hạn lưu khóa của một cổng thanh toán thành thời hạn đối chiếu nghiệp vụ của cửa hàng.

Các tài liệu trên minh họa cơ chế của sản phẩm cụ thể. Chính sách M100, quà G, thời hạn, thay giữ và hoàn lỗi của bài là giả định kinh doanh trong các ca, phải được chủ thể có thẩm quyền chốt khi áp dụng thực tế.
