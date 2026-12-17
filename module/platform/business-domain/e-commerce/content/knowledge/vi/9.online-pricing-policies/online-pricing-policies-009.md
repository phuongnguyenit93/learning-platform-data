# Xử lý sai giá và thay đổi giá trong các giao dịch đang diễn ra

> **Trọng tâm:** Đặc tả xử lý sai giá và đổi giá theo đúng dòng, lượng và giai đoạn cam kết của giao dịch. **Nguyên tắc cốt lõi:** Trước chấp nhận phải bảo đảm lựa chọn giá mới có căn cứ; sau chấp nhận phải giữ lịch sử và điều phối hàng, tiền, bù chênh, trả hàng bằng quyết định riêng, không thu hoặc hoàn trùng.

## Mục tiêu học tập

- Phân biệt thay đổi giá hợp lệ, sai dữ liệu giá và chênh lệch giữa số được phép thu với số thực thu.
- Xác định phạm vi ảnh hưởng theo biến thể, chào bán, phiên bản giá và điểm chấp nhận có thẩm quyền.
- Thiết kế bảng quyết định cho giỏ chưa nhận, báo giá được bảo lưu, đơn đã nhận và lượng đã giao một phần.
- Tính khoản chênh và khoản hoàn từ phân bổ thực trả lịch sử, có xét khoản bù đã thực hiện hoặc đang xử lý.
- Kiểm chứng tranh chiếc cuối, yêu cầu gửi lại, tiền đến muộn và thông báo trung gian bằng bằng chứng đơn, tồn, giao dịch tiền.

Một biến thể đang hiển thị 300.000đ có thể được đổi lên 350.000đ đúng lúc khách xác nhận giỏ. Một lỗi nhập liệu cũng có thể khiến cửa hàng thu 30.000đ cho món đáng lẽ là 300.000đ. Hai tình huống đều có chênh lệch giá, nhưng không nên được xử lý bằng cùng một thao tác “cập nhật giá rồi tính lại tất cả đơn”. Giỏ chưa được chấp nhận, báo giá có bảo lưu, đơn đã nhận, khoản tiền đã thu và phần hàng đã giao là các cam kết khác nhau.

Bài học tập trung vào cách BA thương mại điện tử xác định **giao dịch nào chịu mức giá nào**, **ai cần lựa chọn lại**, và **số lượng, ưu đãi, tiền phải được bảo toàn ra sao** khi sửa giá. Mục tiêu không phải xây một quy trình phê duyệt chung, mà là đặc tả những kết quả có thể kiểm chứng trên từng dòng giỏ, dòng đơn và khoản tiền thực tế.

## 1. Phân biệt thay đổi giá với sửa sai giá

### 1.1. Thay đổi giá có chủ đích

Cửa hàng chủ động mở đợt giá mới, kết thúc giảm giá theo lịch, đổi bảng giá thành viên hoặc áp giá khác khi khách chọn nhà bán khác. Mức cũ có thể hoàn toàn hợp lệ trong khoảng và ngữ cảnh của nó. Khi đó cần trả lời: mức mới áp dụng cho **yêu cầu mới từ thời điểm nào**, và có làm hết hiệu lực một báo giá được bảo lưu hay không.

Ví dụ: biến thể A có giá 300.000đ đến trước 10:00 và 350.000đ từ 10:00. Khách đặt lúc 09:59:59 và khách đặt lúc 10:00:00 có thể được chấp nhận với hai giá khác nhau nếu chính sách khóa giá sử dụng thời điểm chấp nhận. Không có lỗi chỉ vì hai đơn khác giá.

### 1.2. Sai giá cần khắc phục

Một mức giá được công bố không phản ánh quyết định kinh doanh được phép: thiếu một chữ số, áp nhầm tiền tệ, sai đơn vị bán, sai phạm vi thành viên, áp đồng thời hai ưu đãi không được cộng hoặc dùng bảng giá của nhà bán khác. Sửa dữ liệu chỉ ngăn phát sinh mới; chưa tự giải quyết được các giao dịch đã chịu tác động.

| Tình huống | Câu hỏi đầu tiên | Điều không được suy ra tự động |
|---|---|---|
| Giá mới theo lịch | Điểm áp dụng và điều kiện bảo lưu đã công bố là gì? | Mọi giỏ cũ đều có quyền giữ giá vô hạn |
| Nhập sai giá tại một nhà bán | Những chào bán, kênh và phiên bản nào thật sự bị ảnh hưởng? | Toàn bộ sản phẩm cha, mọi nhà bán đều sai |
| Tính thiếu giảm giá hợp lệ | Tiền đã xác nhận và tiền thực thu khác quyền lợi bao nhiêu? | Chỉ sửa giá danh mục là khách tự được bù |
| Hiển thị sai nhưng số tiền xác nhận đúng | Khách đã nhìn và chấp thuận con số nào ở điểm quyết định? | Không ảnh hưởng tiền thì không cần sửa thông điệp |
| Thực thu khác số tiền được phép thu | Chênh lệch thuộc đơn, lần thu hoặc phân bổ nào? | Được lấy tổng mới làm căn cứ trừ thêm tiền |

“Giá đúng” phải gắn với cơ sở đã được duyệt, không phải giá hiện tại mà người vận hành vừa nhìn thấy. Cần lưu phiên bản bị sai, phiên bản khắc phục, phạm vi và quyết định đối với các cam kết cũ.

### 1.3. Giới hạn của chính sách mẫu

Các quy tắc xử lý sau mua trong bài là **giả định để phân tích và kiểm thử**, không phải kết luận pháp lý hay mặc định của mọi nền tảng. Khi triển khai thật, chính sách bảo lưu, hủy do sai giá, bù chênh và thông báo phải được bộ phận có thẩm quyền phê duyệt, phù hợp điều khoản giao dịch và yêu cầu áp dụng. Nếu chưa có chính sách cho đơn đã nhận, BA ghi rõ điểm chưa quyết định; không tự lấp bằng quy tắc “cửa hàng luôn được hủy” hay “khách luôn phải trả thêm”.

## 2. Xác định đúng đối tượng và phạm vi ảnh hưởng

### 2.1. Một dòng giá cần đủ ngữ cảnh

Dấu vết tối thiểu của mức giá bị ảnh hưởng gồm:

- Sản phẩm, **biến thể**, nhà bán/chào bán và đơn vị bán cụ thể.
- Tiền tệ; giá đã gồm hay chưa gồm những thành phần nào theo mô hình của cửa hàng.
- Kênh, nhóm khách, bậc số lượng, địa bàn và khoảng hiệu lực.
- Mã bảng giá, phiên bản quy tắc ưu tiên và phiên bản công bố.
- Các ưu đãi làm thay đổi số phải trả và phần giảm được phân bổ cho từng dòng.

Một áo đen cỡ M của S1 sai giá không cho phép thay giá áo xanh cỡ L của S2. Nếu giá khuyến mãi chỉ sai trên ứng dụng, rà soát phải phân biệt lượt mua ứng dụng với website. Nếu lỗi nằm ở tiền tệ hoặc quy cách thùng/chai, so sánh con số đơn thuần có thể bỏ sót mức chênh thật.

### 2.2. Rà soát theo cả nguyên nhân và bằng chứng giao dịch

Hai tập thường cần đối chiếu:

1. **Tập nguồn bị lỗi:** những phiên bản giá, quy tắc ưu đãi hoặc chào bán nằm trong phạm vi sự cố.
2. **Tập giao dịch đã sử dụng:** giỏ có báo giá, lần xác nhận, dòng đơn, khoản giữ tiền/thu tiền và lượng đã giao có tham chiếu đến nguồn đó.

Không chỉ lọc “đơn tạo trong giờ xảy ra lỗi”. Đơn có thể được tạo trước nhưng xác nhận sau, nhận phản hồi thanh toán muộn, hoặc dùng báo giá được bảo lưu từ trước. Ngược lại, một đơn tạo cùng thời gian có thể dùng bảng giá khác hoàn toàn hợp lệ.

Rà soát là một ảnh chụp phục vụ xử lý, không thay kiểm tra tại điểm cam kết. Trong lúc quét, một yêu cầu cũ còn đang tới hệ thống; cần có kiểm soát có thẩm quyền ở bước chấp nhận để không tiếp tục nhận mới theo nguồn đã bị chặn.

### 2.3. Không thay danh tính dòng khi sửa giá

Nếu khách đổi nhà bán để nhận giá khác, đó là thay đổi chào bán cần xác nhận, không chỉ là sửa số tiền trên cùng một dòng. Nếu một đơn có hai dòng cùng SKU nhưng khác nguồn giá hoặc ưu đãi, khi trả một chiếc phải xác định chiếc thuộc dòng nào. Không gộp lịch sử thành “SKU A hiện có giá 350.000đ” rồi mất căn cứ hoàn của chiếc đã mua 300.000đ.

## 3. Đặt điểm cam kết trước khi chọn cách sửa

### 3.1. Các trạng thái nghiệp vụ cần tách

| Vị trí giao dịch | Cam kết cần xác định | Hướng xử lý phải đặc tả |
|---|---|---|
| Trang tìm hoặc trang chi tiết | Thông tin tham khảo của lần hiển thị | Làm mới giá; không coi ảnh chụp là đơn đã nhận |
| Giỏ chưa có bảo lưu | Ý định mua, chưa khóa giá | Tính lại theo quyền hiện hành; trình bày chênh trước xác nhận |
| Báo giá còn hiệu lực | Giá được bảo lưu trong phạm vi và hạn cụ thể | Tôn trọng đúng bảo lưu theo chính sách; không tự gia hạn |
| Bản nháp đơn | Có mã để theo dõi nhưng chưa chắc đã nhận | Không lấy việc có mã làm bằng chứng đã chấp nhận |
| Dòng đơn đã được chấp nhận | Giá, lượng, ưu đãi và nghĩa vụ đã xác nhận | Giữ lịch sử; xử lý thay đổi qua quyết định riêng |
| Đã giữ tiền nhưng chưa thu | Quyền thu trong giới hạn của lần ủy quyền | Phân biệt giải tỏa giữ tiền với hoàn tiền đã thu |
| Đã thu tiền, chưa giao | Nghĩa vụ hàng và tiền đang mở | Không tăng thu hoặc xóa đơn theo giá danh mục mới |
| Giao một phần hoặc giao đủ | Lượng đã thực hiện và lượng còn lại | Quyết định theo dòng/lượng; giữ nghĩa vụ sau mua |

“Đã đặt hàng” trên giao diện có thể chỉ là đã tiếp nhận yêu cầu. Đặc tả cần chọn một sự kiện có thẩm quyền để xác định **đã chấp nhận giao dịch**. Tên sự kiện, người dùng thấy gì và bằng chứng lưu phải khớp nhau.

### 3.2. Khóa giá khác với giữ tồn và thu tiền

Một báo giá bảo lưu không nhất thiết giữ tồn. Một lượng tồn được giữ tạm không nhất thiết cho phép thu tiền nếu giá chưa được khách xác nhận. Khoản thanh toán thành công cũng không tự chứng minh quyền mua còn hiệu lực khi giữ tồn đã hết hạn và yêu cầu đã bị hủy.

Ví dụ: báo giá 900.000đ còn hiệu lực đến 10:05 nhưng tồn A chỉ còn một chiếc. Hai khách có thể cùng có báo giá hợp lệ; chỉ khách được cấp lượng tồn hợp lệ mới được chấp nhận theo chính sách không bán vượt tồn. Không được dùng việc giữ giá để nhận hai cam kết hàng cho một chiếc.

### 3.3. Một kết quả chấp nhận có đủ bằng chứng

Kết quả chấp nhận nên xác định được:

- Mã ý định/yêu cầu, dấu nhận diện nội dung đã xác nhận và phiên bản giỏ.
- Dòng/chào bán, lượng được chấp nhận và quyền giữ/phân bổ tồn liên quan.
- Giá áp dụng, nguồn giá, ưu đãi và cách phân bổ giảm cho dòng/lượng.
- Phí, thành phần tổng và tổng khách đã chấp thuận trong phạm vi liên quan.
- Thứ tự hoặc thời điểm quyết định có thẩm quyền; hiệu lực của bảo lưu nếu có.
- Trạng thái tài chính thật, không gộp giữ tiền, đã thu và đã hoàn.

Nếu các thành phần chỉ được kiểm tra rời rạc, giỏ có thể hợp lệ khi kiểm giá nhưng bị chặn lúc giữ tồn. Kết quả cuối phải nhất quán: chỉ công bố đã chấp nhận khi những điều kiện bắt buộc của chính sách đã được đáp ứng; nếu thất bại thì không để giữ tạm hoặc khoản thu phát sinh ngoài kết quả đã định.

## 4. Xử lý thay đổi trước khi giao dịch được chấp nhận

### 4.1. Hiển thị chênh lệch có thể hiểu được

Khi mở lại giỏ, tăng lượng, đổi địa chỉ hay sang xác nhận, hệ thống tính lại những thành phần đã hết hiệu lực. Thông báo cần cho khách thấy:

- Dòng nào đổi đơn giá hoặc mất/được ưu đãi, lượng nào bị ảnh hưởng.
- Tổng cũ, tổng mới và lý do ở mức đã được phép công bố.
- Phí giao hoặc ngưỡng ưu đãi thay đổi như thế nào khi bỏ dòng.
- Các lựa chọn thực tế: xác nhận giá mới, sửa lượng, bỏ dòng, chọn chào bán khác hoặc dừng.

Không chỉ hiện một thông báo “giá đã cập nhật” trong khi nút thanh toán vẫn dùng tổng cũ. Lựa chọn xác nhận phải gắn với phiên bản giỏ và tổng mới, không phải một dấu đồng ý chung có thể áp cho các thay đổi tiếp theo.

### 4.2. Thay đổi nhỏ vẫn có ranh giới xác nhận

Giả định mẫu trong bài: **bất kỳ thay đổi tổng phải trả nào trước chấp nhận đều cần khách xác nhận lại**. Một sản phẩm giảm giá không cho phép hệ thống tự thêm món khác để giữ tổng; một món tăng giá không cho phép lấy thêm từ thẻ đã lưu. Cửa hàng có thể chọn quy tắc khác cho giảm giá có lợi, nhưng phải mô tả rõ điều kiện và bằng chứng, không để đội triển khai tự suy đoán.

Nếu chỉ sửa giá tham chiếu và số phải trả không đổi, cần làm mới nhãn so sánh đúng căn cứ. Không nhất thiết tạo một khoản thu mới hoặc gọi đó là hoàn tiền.

### 4.3. Giỏ có nhiều dòng

Giả sử giỏ có A bị sai giá và B hợp lệ. Các lựa chọn tùy chính sách có thể là chưa chấp nhận toàn giỏ cho đến khi xử lý A, hoặc cho khách chọn chỉ mua B. Trong cả hai trường hợp, không tự đặt B thay khách. Bỏ A có thể làm mất ngưỡng giảm giá hoặc miễn phí giao; tổng B mới phải được trình bày trước xác nhận.

Không giữ giảm giá 10% vốn chỉ đủ khi có A nếu B riêng lẻ không đạt điều kiện. Cũng không thu hồi giảm giá của một đơn đã nhận bằng cách giả vờ đang tính lại giỏ trước mua. Hai thời điểm cần quy tắc khác nhau.

### 4.4. Báo giá được bảo lưu

Định nghĩa bảo lưu phải nêu đúng dòng, lượng, khách, kênh, tiền tệ, thời hạn và các thay đổi làm mất hiệu lực. Khách đổi lượng từ hai lên ba không đương nhiên được giữ báo giá cho cả ba. Khi khách gửi lại cùng yêu cầu đã chấp nhận, trả kết quả cũ; khi khách tạo một yêu cầu mới sau hết hạn, đánh giá theo điều kiện mới.

Trong sự cố sai giá, nếu cần vô hiệu bảo lưu cũ thì đó phải là quyết định được chính sách cho phép và có cách xử lý người đã dựa vào bảo lưu. Không chỉ xóa bản báo giá rồi tuyên bố nó chưa từng tồn tại. Phạm vi xử lý các báo giá chưa thành đơn phải được tách khỏi đơn đã nhận.

## 5. Xử lý sai giá sau khi giao dịch đã được chấp nhận

### 5.1. Giữ giao dịch gốc, thêm quyết định khắc phục

Theo chính sách mẫu, đơn đã chấp nhận được bảo toàn giá và ưu đãi gốc. Sai giá được xử lý bằng một hồ sơ sự cố và quyết định có phạm vi, không ghi đè các trường tiền lịch sử. Nếu cửa hàng quyết định thực hiện với giá cũ thì khoản chênh là vấn đề nội bộ của quyết định đó, không trở thành khoản khách tự nhiên còn nợ.

Nếu chính sách thực tế có nhánh đề nghị khách chấp nhận phương án khác, đó là **đề nghị thay đổi**, không phải xác nhận đã thay đổi. Trong lúc chờ, phải xác định có giữ hàng, có tạm dừng giao, hạn phản hồi và cách xử lý tiền đã thu hay không. Khách không phản hồi không tự động đồng nghĩa đã đồng ý trả thêm.

### 5.2. Ma trận hành động được duyệt

| Quyết định có thẩm quyền | Điều cần lưu | Điều cần kiểm chứng |
|---|---|---|
| Thực hiện giá đã nhận | Phạm vi dòng/lượng được bảo lưu, nguồn duyệt | Giao và thu bám tiền gốc; không tái định giá lúc soạn hàng |
| Bù do thu cao hơn mức được hưởng | Căn cứ, khoản chênh theo dòng, tham chiếu điều chỉnh | Không hoàn trùng với yêu cầu trả hàng đang có |
| Đề nghị đổi phương án | Tổng và điều kiện mới, phản hồi chủ động của khách | Không ghi nợ hoặc thu thêm trước sự đồng ý hợp lệ |
| Hủy phần được phép hủy | Dòng/lượng, lý do, thẩm quyền và trạng thái thực hiện | Không hủy lượng đã giao như thể chưa giao |
| Chờ xác minh | Người chịu trách nhiệm, hạn xử lý, hành động tạm chặn | Không giữ đơn vô thời hạn hoặc báo đã hoàn khi chưa có kết quả |

Một lệnh “giữ xuất để xác minh” chỉ chặn giao theo phạm vi; không tự trở thành quyết định hủy hoặc hoàn. Khi đã có quyết định cuối, cần đóng cả những nghĩa vụ hàng và tiền liên quan, không chỉ đóng phiếu sự cố.

### 5.3. Không hợp thức hóa thu thêm tự động

Thẻ đã lưu, tiền trong ví hoặc lần ủy quyền cũ không phải sự chấp thuận vô hạn cho giá mới. Nếu tổng được khách xác nhận là 900.000đ, việc phát hiện giá đáng lẽ 990.000đ không tạo quyền tự thu thêm 90.000đ. Phương án thu thêm, nếu được chính sách cho phép và khách chọn, cần có xác nhận, mã giao dịch và đối chiếu riêng; không sửa số đã thu trước đó để che chênh.

Nếu khách từ chối phương án mới, phải đi theo nhánh được duyệt cho cam kết hiện có. Không tự kết luận có thể hủy mọi đơn, xóa mọi nghĩa vụ hoặc đánh dấu khách chưa thanh toán chỉ vì họ không đồng ý trả thêm.

## 6. Bảo toàn tiền ở từng trạng thái thanh toán

### 6.1. Chưa thu khác với đã thu

| Bằng chứng tài chính | Hành động khi đơn không tiếp tục | Thông điệp không được dùng sai |
|---|---|---|
| Chưa có khoản giữ hoặc thu | Dừng yêu cầu chưa phát sinh; đóng các giữ hàng thích hợp | Không nói đã hoàn tiền |
| Đã ủy quyền giữ 900.000đ, chưa thu | Hủy/giải tỏa theo cơ chế phương thức; theo dõi kết quả | Không ghi hoàn 900.000đ như tiền đã thu |
| Đã thu 900.000đ | Lập nghĩa vụ hoàn đúng phần được chấp thuận | Không coi hủy đơn là tiền tự quay về |
| Kết quả lần thu chưa rõ | Đối soát cùng tham chiếu trước khi phát sinh hành động mới | Không tự coi thất bại rồi thu lại bằng mã mới |
| Hoàn đã yêu cầu, kết quả chưa rõ | Theo dõi/đối soát đúng nghĩa vụ và tham chiếu | Không báo đã hoàn hoặc tạo hoàn lần hai |

Một khoản giữ tiền 900.000đ không mặc nhiên cho phép thu 990.000đ sau sửa giá. Khi tổng được phép thu thay đổi, luồng thanh toán phải tuân giới hạn và cơ chế của phương thức cùng sự chấp thuận tương ứng. Bài không giả định phương thức nào cũng hỗ trợ tăng ủy quyền, thu một phần hay nhiều lần thu.

### 6.2. Đối chiếu theo sổ giao dịch thực

Các số tối thiểu cần tách là: tổng đã xác nhận, tiền đã được ủy quyền, tiền đã thu thành công, nghĩa vụ điều chỉnh/hoàn, hoàn đang xử lý và hoàn đã thành công. Số “còn phải trả” không được tính bằng giá danh mục mới trừ số đã thu nếu cam kết gốc chưa được thay đổi hợp lệ.

Với khoản hoàn tiền hàng sau trả một phần:

```text
Cơ sở hoàn của lượng trả = thực trả lịch sử phân bổ cho lượng trả
Trần còn được hoàn theo nghĩa vụ = quyền được hoàn đã duyệt
                                  - phần đã hoàn thành công cho nghĩa vụ đó
```

Để ngăn hai yêu cầu độc lập cùng chiếm hết trần, cần kiểm soát cả các khoản hoàn đang xử lý/chưa rõ kết quả. “Chưa thành công” không có nghĩa có thể bỏ qua rồi lập khoản khác cùng số tiền. Trạng thái kết quả và quyền tạo thêm yêu cầu phải được quản lý nhất quán.

### 6.3. Bù chênh và trả hàng có thể cùng tác động một dòng

Giả sử dòng hàng đã được duyệt bù 20.000đ do thu thừa và khoản đó đã hoàn thành công. Sau đó khách trả dòng này. Không hoàn lại toàn bộ thực thu gốc cộng thêm 20.000đ lần nữa. Cần truy phần quyền lợi nào đã được thực hiện, phân bổ cho lượng nào và căn cứ chính sách hoàn khi trả hàng.

Trong một ca mẫu độc lập, khách thực thu 300.000đ cho một chiếc, đúng quyền chỉ phải trả 280.000đ. Bù 20.000đ đã thành công; sau đó được chấp thuận trả toàn bộ chiếc, phí ngoài hàng không xét. Khoản hoàn bổ sung tiền hàng là 280.000đ, tổng hai khoản là 300.000đ. Nếu bù 20.000đ còn chưa rõ kết quả, phải xử lý phối hợp/đối soát, không lập hoàn bổ sung 300.000đ rồi hy vọng khoản bù sẽ thất bại.

## 7. Quản lý cuộc đua giữa sửa giá, đặt hàng và gửi lại

### 7.1. Chọn một thứ tự quyết định có thẩm quyền

Một giá mới được công bố lúc 10:00 nhưng giao diện, dữ liệu tìm và xử lý đơn có thể nhận thông tin khác thời điểm. Đặc tả không chỉ yêu cầu “cập nhật đồng bộ”. Cần chỉ rõ bản giá nào được dùng tại điểm chấp nhận và kết quả khi điều kiện thay đổi trong lúc yêu cầu đang xử lý.

Hai kết quả đều có thể đúng theo chính sách mẫu nếu được xác định rõ:

- Yêu cầu đã được chấp nhận theo V1 trước điểm chuyển: giữ V1 cho đơn đó.
- Chưa chấp nhận trước điểm chuyển, không có bảo lưu: đánh giá V2; nếu tổng khác bản khách xác nhận thì yêu cầu xác nhận lại, không âm thầm nhận với V2.

Không cho kết quả thứ ba: đơn ghi V1 nhưng thu tiền V2, hoặc dùng V2 để hoàn cho phần V1 đã giao. Một timestamp từ thiết bị khách không thay thế thứ tự quyết định có thẩm quyền; việc gửi từ máy khách trước mốc không bảo đảm yêu cầu đã được chấp nhận trước mốc.

### 7.2. Tranh chiếc cuối

Giá mới hợp lệ không giải quyết tranh tồn. Nếu tồn khả dụng bằng một, hai yêu cầu được khách xác nhận đầy đủ vẫn chỉ có tối đa một đơn vị được chấp nhận. Yêu cầu thua không được thu tiền như đơn đã nhận; nếu tiền đã tới do quá trình bất đồng bộ, phải đi theo nhánh tiền đến cho giao dịch không được thực hiện và đối soát nghĩa vụ tương ứng.

Nếu một giỏ gồm A và B mà A không giữ được, áp chính sách nguyên giỏ hoặc mua phần còn lại đã định. Không giữ B vô thời hạn; cũng không tự chấp nhận B với ưu đãi dành cho giỏ A+B.

### 7.3. Gửi lại không phải là mua lại

| Yêu cầu nhận được | Kết quả nghiệp vụ |
|---|---|
| Cùng mã và cùng nội dung của lần đã chấp nhận V1 | Trả đúng mã đơn/kết quả và trạng thái hiện tại; không tính V2 để tạo đơn khác |
| Cùng mã nhưng khách sửa lượng hoặc chấp thuận tổng khác | Phát hiện xung đột nội dung; không coi là lần cũ đã đồng ý giá mới |
| Mã mới sau khi khách chủ động xác nhận lại V2 | Đánh giá như ý định mới theo quy tắc liên kết với lần trước; không để cả hai thành giao dịch ngoài lựa chọn |
| Phản hồi V1 đến sau khi màn hình đã chuyển V2 | Không để phản hồi cũ ghi đè phiên bản giỏ mới; nếu V1 đã tạo đơn thì phải báo đúng sự thật |
| Thông báo thu/hoàn gửi lại | Ghi kết quả theo đúng giao dịch tiền; không nhân đôi hiệu lực |

Khóa chống lặp của đặt hàng, giữ hàng và hoàn tiền có thể khác nhau về kỹ thuật. Hợp đồng nghiệp vụ phải nối được chúng về cùng ý định và nghĩa vụ, thay vì chỉ chống lặp ở nút bấm nhưng vẫn tạo hai khoản hoàn.

### 7.4. Luồng quyết định mẫu

```mermaid
flowchart TD
    A["Nhận yêu cầu theo mã và phiên bản giỏ"] --> B{"Đã có kết quả cho cùng ý định?"}
    B -- "Có, cùng nội dung" --> C["Trả kết quả cũ và trạng thái hiện tại"]
    B -- "Có, khác nội dung" --> D["Báo xung đột, không tạo cam kết mới"]
    B -- "Chưa có" --> E["Xác định bảo lưu và nguồn giá có thẩm quyền"]
    E --> F{"Giá và tổng còn đúng bản khách xác nhận?"}
    F -- "Không" --> G["Trình chênh lệch, chờ lựa chọn mới"]
    F -- "Có" --> H{"Đủ điều kiện mua và lượng tồn?"}
    H -- "Không" --> I["Không chấp nhận, xử lý giữ tạm và tiền theo bằng chứng"]
    H -- "Có" --> J["Chấp nhận nhất quán giá, lượng, ưu đãi và quyền giữ"]
    J --> K["Theo dõi thu tiền và thực hiện theo cam kết gốc"]
    K --> L{"Phát hiện sai giá sau chấp nhận?"}
    L -- "Có" --> M["Mở quyết định khắc phục theo dòng, không ghi đè lịch sử"]
    L -- "Không" --> N["Tiếp tục giao và phục vụ sau mua"]
    M --> N
```

Sơ đồ mô tả kết quả cần bảo vệ, không quy định một chuỗi gọi dịch vụ cụ thể. Nếu bước giữ hoặc bước thanh toán thất bại, phải có kết quả khép kín tương ứng; không suy ra rằng đi qua ô “chấp nhận” là mọi phương thức đã thu tiền thành công.

## 8. Sản phẩm mẫu: giá đổi trong giỏ, đơn cũ và hoàn một phần

### 8.1. Dữ kiện và chính sách

Cửa hàng có chào bán A của S1 và B của S1, cùng tiền tệ VND. Giỏ G có hai A và một B. Không có thuế tách riêng, phí giao hoặc nguồn tiền trả trước trong ca này. Mã KM10 giảm 10% tiền hàng nếu tổng tiền hàng trước giảm từ 900.000đ; cả A và B đều đủ điều kiện, không có mức giảm tối đa. Giảm được phân bổ theo tiền hàng từng dòng. Khi cửa hàng chấp thuận trả một phần sau mua, ưu đãi của phần khách giữ được bảo lưu, không xét lại ngưỡng.

- V1: A 300.000đ/chiếc, B 400.000đ/chiếc.
- V2: A 350.000đ/chiếc, B vẫn 400.000đ/chiếc; có hiệu lực cho yêu cầu mới từ 10:00.
- Không bảo lưu cho giỏ chưa chấp nhận. Đơn đã chấp nhận giữ giá gốc. Mọi tổng thay đổi trước chấp nhận cần xác nhận mới.
- Các nhánh dưới đây **độc lập**, cùng bắt đầu từ dữ kiện gốc; không cộng lượng hoặc tiền của chúng với nhau.

### 8.2. Nhánh A: giỏ cũ chưa được chấp nhận

Khách xem G theo V1 lúc 09:58, thấy 900.000đ. Đến 10:01 mới gửi yêu cầu đặt hàng, chưa có kết quả chấp nhận từ trước. Giá hợp lệ lúc xét là V2.

| Thành phần | Bản V1 đã xem | Bản V2 cần xác nhận |
|---|---:|---:|
| Tiền hai A trước giảm | 600.000đ | 700.000đ |
| Tiền B trước giảm | 400.000đ | 400.000đ |
| Tổng tiền hàng | 1.000.000đ | 1.100.000đ |
| KM10 | 100.000đ | 110.000đ |
| Tổng phải trả | 900.000đ | 990.000đ |
| Thực trả hai A | 540.000đ | 630.000đ |
| Thực trả B | 360.000đ | 360.000đ |

Kết quả: thông báo A tăng giá và tổng tăng 90.000đ, chờ khách chọn. Chưa tạo đơn đã chấp nhận và chưa thu 990.000đ dựa trên sự đồng ý 900.000đ. Nếu khách xác nhận bản V2 và điều kiện khác còn đạt, đơn mới lưu A thực trả 315.000đ/chiếc và B 360.000đ.

Nếu khách bỏ A để chỉ mua B, tổng hàng còn 400.000đ, không đủ ngưỡng KM10. Tổng mới là 400.000đ, không phải 360.000đ. Khách phải được thấy và xác nhận kết quả này; hệ thống không tự đặt B.

### 8.3. Nhánh B: đơn đã chấp nhận V1 trước mốc đổi

Yêu cầu R1 được chấp nhận thành O1 lúc 09:59, lưu V1, hai A và một B; đã giữ đủ lượng. Tiền 900.000đ được thu thành công lúc 10:02. Giá V2 có hiệu lực từ 10:00 không làm O1 thành thiếu 90.000đ.

Khách gửi lại R1 cùng nội dung lúc 10:03. Hệ thống trả O1 và trạng thái hiện tại, không tạo O2 theo V2, không giữ hai A lần nữa và không thu 990.000đ. Nếu R1 bị dùng lại với ba A, trả xung đột thay vì âm thầm tăng O1.

Sau khi giao đủ, một A được chấp thuận trả theo chính sách mẫu. Khoản hoàn tiền hàng của một A là:

```text
Giảm phân bổ cho hai A = 600.000 × 10% = 60.000đ
Thực trả hai A = 600.000 - 60.000 = 540.000đ
Thực trả một A = 540.000 / 2 = 270.000đ
Hoàn một A = 270.000đ
Phần hàng khách giữ = một A 270.000 + B 360.000 = 630.000đ
Đối chiếu sau hoàn thành công: 270.000 + 630.000 = 900.000đ
```

Không hoàn 350.000đ theo V2, không hoàn 300.000đ trước giảm, không thu hồi KM10 vì phần hàng giữ có tổng trước giảm thấp hơn ngưỡng. RF1 gắn đúng O1, dòng A và lượng một. Chỉ sau bằng chứng hoàn thành công mới ghi đã hoàn 270.000đ; thông báo thành công lặp không làm lũy kế tăng lên 540.000đ.

### 8.4. Nhánh C: phát hiện V1 là sai giá sau khi đã nhận đơn

Trong nhánh độc lập này, O1 đã được chấp nhận V1 và thu 900.000đ, chưa giao. V1 bị xác định là nguồn nhập sai; V2 là mức đã được phê duyệt cho giao dịch mới. Theo chính sách mẫu bảo toàn đơn đã chấp nhận, O1 vẫn có tổng 900.000đ. Cửa hàng lưu sự cố, phạm vi hai A và quyết định thực hiện giá gốc. Không sửa O1 thành 990.000đ và không tự thu thêm.

Nếu cần tạm giữ xuất để xác minh, lưu người xử lý, hạn phản hồi và phạm vi. B vẫn không được tự hủy hoặc chuyển nhà bán. Nếu chính sách khác được duyệt cho phép đề nghị hủy/đổi, cần mô tả luồng đó riêng và ghi đúng phản hồi của khách; không tái sử dụng nhánh mẫu này để khẳng định mọi cửa hàng phải xử lý giống nhau.

### 8.5. Nhánh D: giữ hết hạn rồi tiền đến

Yêu cầu đã chấp nhận V1 nhưng chưa thanh toán; theo chính sách mẫu của nhánh này, quyền giữ hết hạn lúc 10:05, đơn chờ bị hủy hợp lệ và lượng được giải phóng. Lúc 10:06 mới có xác nhận tiền thực thu 900.000đ cho tham chiếu cũ. Không khôi phục đơn để lấy hàng của khách khác, không đổi tiền này thành sự đồng ý với V2 và không thu thêm 90.000đ.

Luồng ghi nhận một khoản thu thật, đưa vào đối soát tiền đến sau hủy và xử lý nghĩa vụ hoàn 900.000đ nếu không có giao dịch được tiếp tục theo quyết định mới hợp lệ. Kết quả tiền đến lặp không tạo thu lần hai; yêu cầu hoàn lại cùng nghĩa vụ không tạo hoàn trùng. Trước khi hoàn thành công, không thông báo rằng khách đã nhận lại tiền.

### 8.6. Sản phẩm đầu ra: bảng quyết định và bằng chứng đầu-cuối

Bộ dưới đây là đầu ra bàn giao cho phát triển, kiểm thử và đối soát. Mỗi hàng chỉ thuộc nhánh ghi rõ; không cộng tiền của nhánh A, B, C, D. Với nhánh B, mã thu là P1 và khoản hoàn RF1 chỉ có một nghĩa vụ gắn dòng A, lượng một.

| Quy tắc | Cho trước | Khi | Kết quả và bằng chứng phải giữ |
|---|---|---|---|
| SG-M01 — Chưa cam kết | Nhánh A, G đã xem V1; V2 đang áp dụng; chưa có bảo lưu | R2 mang xác nhận tổng 900.000đ tới điểm xét | Trả yêu cầu xác nhận lại 990.000đ, ghi phiên bản giỏ mới và chênh 90.000đ; chưa nhận đơn, chưa thu theo tổng mới. Nếu khách bỏ A, trình riêng tổng B 400.000đ |
| SG-M02 — Đã nhận giá cũ | Nhánh B, R1 đã tạo O1 V1 trước mốc đổi, giữ đủ lượng và còn hạn thanh toán | P1 xác nhận thu 900.000đ lúc 10:02 | O1 vẫn V1, hai A thực trả 540.000đ và B 360.000đ; P1 gắn đúng O1. Không phát sinh khoản thiếu 90.000đ |
| SG-M03 — Gửi lại | O1 đã có kết quả của R1 | Nhận R1 cùng nội dung sau khi V2 đã công bố | Trả O1 và trạng thái thực; số đơn, lượng giữ và tổng thu không tăng. R1 khác nội dung bị xử lý xung đột, không thay O1 |
| SG-M04 — Trả một phần | Nhánh B, O1 giao đủ; đã thu 900.000đ; chưa bù hoặc hoàn; duyệt trả một A | Lập RF1 cho một A | Một nghĩa vụ 270.000đ, không phải 300.000đ hoặc 350.000đ; còn giữ một A và B thực trả 630.000đ; chưa gọi yêu cầu là đã hoàn |
| SG-M05 — Khép khoản hoàn | RF1 đang xử lý | Nhận xác nhận hoàn thành công 270.000đ rồi nhận lại cùng kết quả | Ghi một khoản hoàn thành công, lượng trả một A, tổng thu ròng 630.000đ. Bằng chứng nối O1–dòng A–RF1–tham chiếu bên thanh toán; lặp không tăng hiệu lực |
| SG-M06 — Tiền sau kết thúc | Nhánh D, đơn chờ đã hủy hợp lệ khi giữ hết hạn; lượng đã giải phóng | Tiền 900.000đ thực đến cho tham chiếu cũ, phản hồi bị lặp | Ghi nhận khoản thu thật một lần; không phục hồi đơn hoặc thu thêm. Mở nghĩa vụ đối soát/hoàn theo quyết định, theo dõi tới kết quả; không dùng trạng thái đã hoàn khi mới gửi yêu cầu |

Đội kiểm thử cần kiểm cả trạng thái trước và sau: khách chưa xác nhận mới thì không có giao dịch tự phát; sau hoàn thành công thì phương trình 900.000 = 270.000 + 630.000 vẫn đúng. Người hỗ trợ phải truy được quyết định khắc phục mà không cần suy từ giá danh mục hiện tại.

### 8.7. Vì sao chọn thiết kế này?

1. **Phân nhánh theo cam kết, không theo giao diện:** cùng tổng 900.000đ có thể là giỏ đang xem hoặc nghĩa vụ của O1 đã nhận. Sự kiện chấp nhận và hiệu lực bảo lưu quyết định quyền giá, tránh lấy việc có mã đơn hoặc đã mở trang làm bằng chứng sai.
2. **Giữ giá gốc ở cấp dòng/lượng:** hai A có tổng thực trả 540.000đ cho phép xác định một A là 270.000đ; chỉ lưu tổng 900.000đ sẽ không giải thích được số hoàn và quyền lợi của B.
3. **Tách sự cố, quyết định và hiệu lực tiền:** sửa V1 chỉ ngăn nguồn sai cho giao dịch mới. Quyết định thực hiện giá gốc, bù chênh hoặc hủy phần được phép cần bằng chứng riêng; không lấy đóng phiếu làm bằng chứng đã hoàn.
4. **Nối chống lặp với nghĩa vụ:** mã đặt hàng bảo vệ O1, còn mã nghĩa vụ/tham chiếu hoàn bảo vệ RF1. Hai lớp cùng quan hệ dòng/lượng ngăn việc giao diện không tạo hai đơn nhưng xử lý nền vẫn hoàn hai lần.

### 8.8. Ngoại lệ mở rộng: chưa rõ kết quả hoàn

Trong nhánh B, giả sử RF1 đã được gửi nhưng mất phản hồi. Hệ thống hiển thị đang xác minh 270.000đ, không tăng số đã hoàn và cũng không coi khoản này đã thất bại để lập RF2 độc lập. Nhân viên đối soát cùng tham chiếu: nếu xác nhận RF1 thành công thì khép nghĩa vụ một lần; nếu xác nhận thất bại cuối cùng thì xử lý lại theo cùng nghĩa vụ và cơ chế được phép, giữ lịch sử thử trước. Nếu khách đồng thời yêu cầu bù giá cho đúng một A này, phải kiểm tra phần quyền lợi trùng và trạng thái đang xử lý trước khi duyệt khoản bổ sung. Không được cho hai luồng cùng tiêu hết quyền hoàn của một lượng chỉ vì chúng mang hai tên lý do khác nhau.

## 9. Đơn đang thực hiện: xử lý tới dòng và số lượng

### 9.1. Đã giao một phần

Nếu hai A có một chiếc đã giao, chiếc còn lại chưa giao, trạng thái của dòng không thể chỉ là “chưa giao” hoặc “hủy”. Theo dõi ít nhất lượng chấp nhận, lượng giao, lượng hủy, lượng trả, lượng đã chấp thuận hoàn và lượng đã hoàn tương ứng. Quyết định hủy một A chưa giao không biến chiếc đã giao thành chưa từng bán.

Trong nhánh độc lập dùng O1 V1 đã thu 900.000đ, nếu cửa hàng có quyết định hợp lệ hủy một A chưa giao và B tiếp tục, tiền hàng của lượng hủy là 270.000đ theo phân bổ gốc. Một A đã giao và B giữ tổng thực trả 630.000đ. Bất kỳ phí giao, khoản bù hay thay đổi ưu đãi khác phải có chính sách riêng và được đưa vào đối chiếu, không tự thêm từ ví dụ không có phí.

### 9.2. Đã bàn giao vận chuyển

“Sai giá” không làm kiện đã bàn giao lập tức quay lại kho. Yêu cầu chặn giao có trạng thái đang chờ kết quả; chỉ ghi nhận thu hồi/hủy phần thực hiện khi có bằng chứng vận hành phù hợp. Khoảng chờ phải có đầu mối và cách cập nhật cho khách, tránh vừa báo đã hủy vừa để kiện giao và tiếp tục thu tiền.

Nếu đơn COD chưa giao, phân biệt khoản phải thu khi giao với tiền cửa hàng đã thật sự nhận. Hủy phần hợp lệ có thể làm giảm nghĩa vụ COD; đó không phải một khoản hoàn tiền đã thu. Nếu có nhiều kiện, COD và các điều chỉnh cần đối chiếu theo đúng kiện/lần thu, không ghi lại tổng một cách tùy tiện vì danh mục vừa đổi giá.

### 9.3. Hàng trả và lượng giải phóng

Khắc phục sai giá không đồng nghĩa hàng trả đã đạt điều kiện bán lại. Hủy giữ trước xuất có thể trả lượng về nguồn phù hợp; hàng đã giao rồi trả cần kiểm tra theo quy trình. Nếu hàng bị chặn chất lượng hoặc ngừng nhận đơn mới, giải phóng quyền giữ của đơn không làm nó trở thành hàng được phép bán.

Tương tự, hủy/hoàn không tự phục hồi hạn mức mua hoặc quyền dùng mã. Cần chính sách riêng về phục hồi, đúng thời điểm và chống lặp. Sự kiện giá đổi không được lạm dụng để đặt lại các quyền này.

## 10. Tiêu chí nghiệm thu có thể tái hiện

Bộ ca cần lưu phiên bản giỏ, giá, chính sách và bằng chứng tiền/tồn ở điểm quyết định. Các ca dưới đây dùng giả định mẫu; trừ khi ghi tiếp nối, mỗi ca khởi tạo độc lập.

| Mã | Cho trước | Khi | Kết quả phải quan sát |
|---|---|---|---|
| SG-01 | Giỏ G V1 chưa nhận, không bảo lưu; V2 đã hiệu lực | Khách gửi tổng đã xem 900.000đ | Hiện tổng 990.000đ và chênh 90.000đ; chưa tự nhận/thu theo tổng mới |
| SG-02 | Trạng thái chờ xác nhận V2 | Khách bỏ A | B là 400.000đ vì không đủ KM10; chỉ đặt sau lựa chọn xác nhận mới |
| SG-03 | Bản giỏ V2 đã được khách xác nhận, tồn đủ | Chấp nhận yêu cầu | Lưu V2, A thực trả 315.000đ/chiếc, B 360.000đ, tổng 990.000đ |
| SG-04 | O1 đã nhận V1 trước mốc đổi, giữ đủ lượng | Tiền đến thành công sau mốc V2 trong hạn | Ghi thu 900.000đ cho O1, không tạo thiếu 90.000đ |
| SG-05 | O1 đã nhận, R1 cùng nội dung | Gửi lại sau công bố V2 | Cùng O1; không thêm đơn, giữ, thu hoặc tự gia hạn |
| SG-06 | R1 đã dùng cho hai A | Gửi R1 với ba A | Phát hiện xung đột; không sửa đơn hoặc tính là đã đồng ý giá mới |
| SG-07 | Tồn A khả dụng một; hai khách đều đã xác nhận giá hợp lệ | Chấp nhận song song | Tổng lượng được nhận không quá một; bên thua không có khoản thu như giao dịch thành công |
| SG-08 | O1 đã nhận và thu 900.000đ; V1 bị xác định sai | Chính sách mẫu duyệt thực hiện giá gốc | Giữ tiền/lịch sử O1; quyết định khắc phục tách biệt; không thu thêm |
| SG-09 | Một báo giá có bảo lưu còn hạn cho đúng dòng/lượng | Giá danh mục đổi, khách đặt đúng phạm vi bảo lưu | Xử lý theo bảo lưu đã định; không tự vô hiệu vì giá hiện tại khác |
| SG-10 | Báo giá cho hai A; khách đổi lên ba | Yêu cầu dùng giá bảo lưu cho toàn lượng | Áp quy tắc phạm vi đã định, trình lại thay đổi; không ngầm mở rộng quyền |
| SG-11 | Ủy quyền giữ 900.000đ, chưa thu; giao dịch không tiếp tục | Xử lý tiền | Theo dõi giải tỏa/hủy giữ, không ghi hoàn tiền đã thu; không thu 990.000đ dựa trên ủy quyền cũ |
| SG-12 | Lần thu 900.000đ đang chưa rõ kết quả | Hết thời gian chờ phản hồi | Đối soát tham chiếu cũ, không tạo lần thu mới do giả định thất bại |
| SG-13 | O1 V1 đã giao, chấp thuận trả một A | Hoàn thành công | Hoàn 270.000đ, phần giữ 630.000đ; không tính V2 hoặc xét lại KM10 |
| SG-14 | RF1 270.000đ đã thành công | Nhận lại thông báo kết quả | Hoàn lũy kế và lượng trả không tăng thêm |
| SG-15 | Một A đã giao, một A chưa giao; có quyết định hợp lệ hủy phần chưa giao | Thực thi quyết định | Chỉ lượng hủy thay trạng thái; một A đã giao và B giữ đúng tiền gốc |
| SG-16 | Quyền giữ hết hạn và đơn hủy hợp lệ; sau đó thu 900.000đ tới | Nhận kết quả muộn hai lần | Không phục hồi đơn/tồn; một khoản thu thật, một nghĩa vụ được đối soát, không hoàn trùng |
| SG-17 | Ca độc lập: thu 300.000đ, bù 20.000đ đã thành công, sau đó trả toàn chiếc | Tính khoản hoàn bổ sung | 280.000đ; tổng hoàn mọi nguyên nhân tiền hàng bằng 300.000đ |
| SG-18 | Cùng SKU có hai nhà bán, chỉ S1 bị sai giá | Sửa nguồn và rà soát | Chỉ dòng/chào bán đúng phạm vi bị tác động; S2 không bị đổi giá hoặc hủy |

Khi kiểm thử cuộc đua, cần bằng chứng tổng lượng và hiệu lực tiền chứ không chỉ ảnh chụp hai thông báo. Khi kiểm thử tiền muộn hoặc chưa rõ kết quả, phải đưa hệ thống tới kết quả xác minh cuối, đồng thời kiểm tra trạng thái trung gian không nói quá sự thật.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả quan sát được | Cách sửa |
|---|---|---|
| Cập nhật mọi đơn bằng giá hiện tại | Mất tiền gốc, tạo thiếu tiền hoặc hoàn sai | Bảo toàn giao dịch đã nhận; khắc phục bằng quyết định riêng |
| Gọi mọi giá khác nhau là sai giá | Phủ nhận giá cũ hợp lệ hoặc chính sách theo nhóm | Xác định nguồn, ngữ cảnh và khoảng hiệu lực trước |
| Dùng giờ mở trang để khóa giá vô hạn | Giỏ cũ né mọi đợt giá mới | Định nghĩa rõ bảo lưu và điểm chấp nhận có thẩm quyền |
| Có mã đơn là coi đã nhận | Không biết ai được bảo lưu khi yêu cầu mới chỉ tiếp nhận | Tách bản nháp, đã tiếp nhận và đã chấp nhận |
| Xác nhận một lần dùng cho mọi tổng mới | Thu tiền vượt lựa chọn khách | Gắn đồng ý với phiên bản giỏ và tổng cụ thể |
| Gộp ủy quyền, thu và hoàn | Báo hoàn khi chưa thu; mất dấu tiền bị giữ | Theo dõi từng loại nghiệp vụ theo bằng chứng thật |
| Sửa sai giá bằng tự trừ thêm từ thẻ đã lưu | Phát sinh khoản thu không gắn xác nhận mới | Luồng đề nghị thay đổi và sự lựa chọn riêng của khách |
| Gửi lại sau đổi giá thành một đơn mới | Nhân đôi tồn, đơn và khoản thu | Định danh ý định/nội dung, trả kết quả đã có và trạng thái hiện tại |
| Hoàn theo giá mới hoặc trước giảm | Vượt thực trả hoặc mất quyền lợi phần giữ | Dùng dòng/lượng và phân bổ lịch sử, đối chiếu hoàn lũy kế |
| Bù chênh và trả hàng tính độc lập toàn số | Tổng hoàn vượt khoản tiền hàng đã thu | Nối các nghĩa vụ cùng dòng/lượng, xét khoản đã thực hiện và đang xử lý |
| Chặn giao là coi đã hủy/thu hồi | Trạng thái sai trong lúc kiện vẫn đang giao | Đợi bằng chứng vận hành, quản lý lượng và tiền riêng |
| Quét danh sách xong là đóng sự cố | Yêu cầu đang xử lý tiếp tục nhận giá sai; tiền muộn bị bỏ sót | Chặn nguồn tại điểm nhận mới và theo dõi mọi nghĩa vụ còn mở |

Không khắc phục sự cố bằng cách xóa bằng chứng mà đội hỗ trợ và người mua cần để đối chiếu. Có thể giới hạn chi tiết nội bộ trong thông báo công khai, nhưng dữ liệu quyết định phải giữ được căn cứ và quan hệ giữa giao dịch gốc với điều chỉnh.

## Bài thực hành

### Bài 1. Cùng một giỏ qua mốc đổi giá

Ca độc lập: V1 bán A 300.000đ/chiếc, B 400.000đ/chiếc; V2 bán A 350.000đ/chiếc, B vẫn 400.000đ/chiếc. Giỏ gồm hai A và một B, cùng nhà bán và VND; không có phí, thuế tách riêng hay nguồn tiền khác. KM10 giảm 10% tiền hàng nếu tổng trước giảm từ 900.000đ, cả hai dòng đủ điều kiện, không trần giảm. Khách xem tổng V1 là 900.000đ lúc 09:58. V2 hiệu lực từ 10:00, không bảo lưu cho giỏ; mọi đổi tổng cần xác nhận lại. R2 tới điểm xét lúc 10:01 và chưa từng được chấp nhận.

1. Tính tổng mới và chênh so với 900.000đ đã xem.
2. Nêu điều hệ thống phải làm trước khi thu tiền theo V2.
3. Khách bỏ A: B phải trả bao nhiêu, vì sao không phải 360.000đ?
4. Nếu R2 vẫn dùng cùng mã nhưng sửa nội dung sau khi đã có kết quả nhận đơn, nêu cách phân biệt với gửi lại.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Hai A là 700.000đ, B 400.000đ; tổng trước giảm 1.100.000đ, KM10 110.000đ, phải trả 990.000đ, tăng 90.000đ.
2. Hiển thị dòng A đổi, tổng cũ/mới và yêu cầu khách xác nhận phiên bản mới; kiểm lại quyền mua/tồn tại điểm chấp nhận. Không lấy sự đồng ý 900.000đ để thu 990.000đ.
3. Chỉ B có tiền hàng 400.000đ, dưới ngưỡng 900.000đ nên KM10 không áp. Đây là giỏ mới trước cam kết, phải trình lại 400.000đ rồi chờ lựa chọn.
4. Cùng mã/cùng nội dung của lần đã nhận trả kết quả cũ. Cùng mã/khác lượng, dòng hoặc tổng xác nhận là xung đột, không âm thầm sửa giao dịch cũ. Ý định sửa mới phải được định danh và xử lý rõ để không tạo hai đơn ngoài lựa chọn của khách.

</details>

### Bài 2. Thu tiền muộn không làm đổi giá đơn đã nhận

Ca độc lập: V1 bán A 300.000đ/chiếc, B 400.000đ/chiếc. Giỏ hai A và một B được giảm KM10 bằng 10% vì tổng tiền hàng đạt ngưỡng 900.000đ; giảm phân bổ theo tiền hàng. Không có phí, thuế tách riêng hoặc nguồn tiền khác. R3 được chấp nhận thành O3 lúc 09:59 theo V1, giữ đủ lượng đến 10:05. V2 hiệu lực lúc 10:00 chỉ tăng A lên 350.000đ/chiếc. Khoản thu 900.000đ thành công lúc 10:02, vẫn trong hạn. Chính sách bảo toàn giá đã nhận và ưu đãi phần giữ sau trả. Sau giao đủ, một A được chấp thuận trả; không có khoản bù hoặc hoàn trước đó.

1. O3 có thiếu 90.000đ sau mốc đổi giá không?
2. Gửi lại R3 lúc 10:03 cần trả kết quả gì và không được tạo thêm gì?
3. Tính khoản hoàn một A và tiền hàng còn giữ.
4. RF3 được xác nhận thành công hai lần cần tác động thế nào tới hoàn lũy kế?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Không. O3 đã được nhận V1; kết quả thu muộn trong hạn không thay V1 thành V2. Tổng gốc và tiền thực thu đều 900.000đ.
2. Trả O3 và trạng thái hiện tại; không tạo đơn mới, giữ thêm hai A, tính lại tổng theo V2, thu thêm hoặc gia hạn giữ chỉ vì gửi lại.
3. Hai A thực trả 540.000đ sau giảm phân bổ 60.000đ; một A được hoàn 270.000đ. Phần giữ là một A 270.000đ cộng B 360.000đ, bằng 630.000đ. 270.000 + 630.000 = 900.000đ.
4. Chỉ một khoản hoàn thành công 270.000đ cho nghĩa vụ RF3, lượng trả một A. Thông báo lần hai không tăng hoàn hoặc lượng. Trước bằng chứng thành công chỉ ghi đang xử lý theo trạng thái thực.

</details>

### Bài 3. Bù do thu thừa và trả hàng không được cộng sai

Ca độc lập: đơn O4 có một chiếc X được khách trả 300.000đ, không có phí hoặc dòng khác. Sau xác minh sai giá, người có thẩm quyền duyệt mức khách được hưởng là 280.000đ và bù 20.000đ. Khách sau đó được chấp thuận trả toàn bộ chiếc X; chính sách cho phép nhận lại toàn bộ tiền hàng đã trả nhưng không hoàn hai lần cùng quyền lợi.

1. Nếu khoản bù 20.000đ đã hoàn thành công, khoản hoàn bổ sung là bao nhiêu?
2. Nếu khoản bù đang chưa rõ kết quả, vì sao không thể lập ngay một khoản hoàn mới 300.000đ?
3. Cần liên kết những dữ kiện nào để giải thích tổng hoàn cho khách và đội đối soát?
4. Viết một tiêu chí Given–When–Then bắt lỗi gửi lại kết quả hoàn.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Hoàn bổ sung 280.000đ; tổng khoản bù và khoản hoàn sau trả là 300.000đ, đúng tiền hàng thực thu. Không hoàn 300.000đ lần nữa sau khi đã bù 20.000đ.
2. Khoản bù có thể đã thành công nhưng phản hồi chưa tới. Lập thêm 300.000đ có thể làm tổng thực hoàn thành 320.000đ. Phải đối soát/điều phối các yêu cầu cùng quyền lợi và lượng, không coi chưa rõ là thất bại chắc chắn.
3. O4, dòng X, lượng một, tiền thực thu 300.000đ, quyết định bù và căn cứ 280.000đ, nghĩa vụ/đề nghị hoàn 20.000đ cùng tham chiếu/kết quả, quyết định trả X, khoản bổ sung và mọi trạng thái còn mở. Dữ kiện phải cho thấy phần nào đã thực hiện, phần nào còn nghĩa vụ.
4. Cho khoản hoàn bổ sung 280.000đ đã thành công sau khoản bù 20.000đ; khi nhận lại cùng kết quả thành công của khoản bổ sung; thì tổng hoàn vẫn 300.000đ và lượng trả vẫn một, không tạo thêm nghĩa vụ hoặc giao dịch tiền.

</details>

### Bài 4. Thiết kế khắc phục theo nhà bán và lượng giao

Ca độc lập: O5 đã được chấp nhận và thu đủ 760.000đ. Dòng X thuộc chào bán S1 có hai chiếc, đơn giá gốc 300.000đ, giảm phân bổ 60.000đ nên thực trả 540.000đ. Dòng Y thuộc S2 có một chiếc thực trả 220.000đ; không có khoản ngoài hàng. Một X đã giao, một X chưa giao, Y chưa giao. Phát hiện chỉ nguồn giá X/S1 sai; giá đúng cho giao dịch mới là 330.000đ/chiếc. Chính sách mẫu giữ giá đơn đã nhận. Người có thẩm quyền vẫn duyệt hủy chiếc X chưa giao vì lý do đáp ứng riêng, bảo lưu ưu đãi phần giữ; không có bù trước đó. Khoản hoàn H5 270.000đ đang chưa rõ kết quả. Y được tiếp tục và sau đó giao đủ; khách tiếp tục được duyệt trả chiếc X đã giao theo cùng phân bổ gốc.

1. Lập bảng quyết định gồm: sửa giá nguồn, giữ/hủy từng lượng, khoản phải hoàn và điều không được thực hiện tự động. Nêu rõ tác động với S2.
2. Tính tổng nghĩa vụ hoàn tiền hàng sau cả hủy một X và trả một X; phần hàng giữ và phép đối chiếu với 760.000đ.
3. Xác định khoản cần xử lý cho lần trả X khi H5 chưa rõ; vì sao không được tạo khoản mới 540.000đ?
4. Viết ba tiêu chí Given–When–Then cho kết quả H5 lặp, yêu cầu sửa nội dung với mã cũ và thay đổi giá S1 không lan sang S2.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. Nguồn X/S1 mới là 330.000đ cho các yêu cầu mới đúng phạm vi; O5 giữ giá/phân bổ gốc, không tự thu thêm 60.000đ. X chia lượng đã giao một và hủy một theo quyết định riêng, không ghi cả dòng là chưa giao. Y/S2 vẫn thực trả 220.000đ và tiếp tục; sửa nguồn S1 không đổi chào bán hoặc hủy Y. Hủy tạo nghĩa vụ H5 270.000đ, không đồng nghĩa đã hoàn hoặc hàng trả được bán lại.
2. Hai quyền hoàn tiền hàng là 270.000đ cho X bị hủy và 270.000đ cho X đã giao được trả, tổng 540.000đ. Y giữ thực trả 220.000đ; 540.000 + 220.000 = 760.000đ. Đây là tổng nghĩa vụ; số đã hoàn chỉ tăng theo kết quả thành công thực tế.
3. Lần trả chỉ mở nghĩa vụ cho chiếc X còn lại là 270.000đ, phân biệt lượng với H5 và liên kết về O5/dòng X. H5 270.000đ tiếp tục đối soát trên tham chiếu cũ. Không lập thêm 540.000đ vì nếu H5 thành công sẽ hoàn 810.000đ cho dòng chỉ thu 540.000đ; chưa rõ không giải phóng quyền đã dành cho lượng hủy. Điều phối cả khoản đang xử lý và khoản đã thành công trước khi phát lệnh tiền.
4. Cho H5 đã xác nhận thành công 270.000đ, khi nhận lại cùng kết quả thì số hoàn của H5 và lượng hủy không tăng. Cho mã yêu cầu đã dùng cho lượng hủy một, khi nhận lại mã đó với lượng hai thì báo xung đột, không mở rộng hủy/hoàn. Cho chỉ X/S1 nằm trong nguồn sai, khi công bố giá khắc phục thì Y/S2 và tiền gốc O5 không đổi; không tạo khoản thu ngoài lựa chọn mới của khách. Mỗi ca kiểm thêm bằng chứng dòng, lượng, quyết định và tham chiếu tiền để không chỉ dựa thông báo màn hình.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai đơn có cùng sản phẩm nhưng khác giá chưa đủ chứng minh có sai giá?
2. Một báo giá còn hạn có bảo đảm khách được nhận chiếc cuối không?
3. Vì sao thẻ đã lưu hoặc ủy quyền giữ tiền cũ không phải quyền thu thêm sau sửa giá?
4. Điều gì phải xảy ra khi khách bỏ dòng bị tăng giá khiến giỏ mất ngưỡng ưu đãi?
5. Vì sao trạng thái hoàn chưa rõ cần được tính khi quyết định có lập yêu cầu tiền khác hay không?
6. Sửa nguồn giá xong có đủ để đóng sự cố khi vẫn còn đơn đã giao một phần không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Khác thời điểm, chào bán, nhóm khách, lượng hoặc bảo lưu có thể tạo hai mức đều hợp lệ. Cần kiểm nguồn được phép và điểm cam kết của từng giao dịch, không so với duy nhất giá hiện tại.
2. Không. Bảo lưu giá chỉ bảo vệ những điều đã ghi trong phạm vi, không thay quyền giữ tồn. Hai báo giá hợp lệ vẫn phải tranh lượng theo quy tắc không bán vượt tồn tại điểm chấp nhận.
3. Các bằng chứng đó chỉ áp trong phạm vi giao dịch và cơ chế được cho phép. Giá mới không tự biến thành sự đồng ý mới; đề nghị thu thêm cần quyết định, lựa chọn khách và giao dịch đối chiếu riêng.
4. Tính lại giỏ còn lại theo điều kiện hiện hành, nêu tổng/ưu đãi/phí thay đổi và chờ xác nhận phù hợp. Không tự đặt phần còn lại hay giữ giảm giá chưa đủ quyền chỉ vì khách từng thấy giỏ cũ.
5. Khoản tiền có thể đã thực hiện dù phản hồi chưa tới. Bỏ qua nó sẽ cho hai luồng cùng hoàn một quyền lợi; cần đối soát và phối hợp phần đang xử lý, không coi chưa rõ là thất bại.
6. Chưa đủ. Quyết định theo lượng đã giao/chưa giao, khoản bù, trả và tiền muộn còn phải được giải quyết với đầu mối và bằng chứng kết thúc; sửa nguồn chỉ xử lý phát sinh mới đúng phạm vi.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt thay đổi theo lịch, sai nguồn giá, sai hiển thị và sai thực thu bằng dữ kiện kiểm được.
- [ ] Truy phạm vi lỗi tới đúng biến thể, chào bán, kênh, phiên bản, tiền tệ và đơn vị; có ca đối chứng nhà bán không bị ảnh hưởng.
- [ ] Chốt sự kiện chấp nhận và điều kiện bảo lưu; không suy quyền giá từ giờ mở trang, mã nháp hoặc timestamp thiết bị khách.
- [ ] Giỏ đổi tổng trước chấp nhận có bản cũ/mới và lựa chọn khách gắn phiên bản; bỏ dòng kiểm lại ngưỡng ưu đãi và phí.
- [ ] Giá, lượng, nguồn giá và ưu đãi đã nhận được bảo toàn; quyết định khắc phục không ghi đè giao dịch gốc hoặc tự thu thêm.
- [ ] Kiểm riêng ủy quyền, thu, giải tỏa, nghĩa vụ hoàn và hoàn thành công; tiền COD chưa thu không bị báo là đã hoàn.
- [ ] Ca chiếc cuối chứng minh tổng cam kết không vượt tồn, xử lý rõ giữ tạm và tiền thật tới cho yêu cầu không thực hiện.
- [ ] Gửi lại cùng mã/cùng nội dung không nhân đơn, giữ hoặc tiền; cùng mã/khác nội dung xử lý xung đột rõ.
- [ ] Hoàn theo lượng và thực trả lịch sử, không lấy giá mới hoặc xét lại ưu đãi phần giữ trái chính sách đã chốt.
- [ ] Bù chênh và trả hàng chung dòng/lượng được điều phối cả khoản đã thành công lẫn đang xử lý, không dùng hai lý do để hoàn trùng.
- [ ] Tiền muộn không tự khôi phục đơn; lệnh chặn giao không bị gọi là đã thu hồi khi chưa có bằng chứng vận hành.
- [ ] Mọi nghĩa vụ mở có người chịu trách nhiệm, hạn cập nhật và bằng chứng kết thúc; thông báo chỉ nêu trạng thái đã xác minh.

## Kết luận và gói bàn giao

Một phương án xử lý sai giá hoàn chỉnh không dừng ở việc cập nhật bảng giá. Nó cần chỉ được **nguồn bị lỗi**, **giao dịch đã dùng nguồn đó**, **điểm cam kết quyết định quyền giá**, và **hành động hàng/tiền đúng theo từng dòng, từng lượng**. Thay đổi trước cam kết cần phản ánh vào lựa chọn mới của khách; sau cam kết cần giữ lịch sử và xử lý bằng quyết định có thẩm quyền thay vì viết lại quá khứ.

Gói bàn giao nên có ma trận phạm vi ảnh hưởng, chính sách giá/bảo lưu và thẩm quyền khắc phục đã chốt, bảng quyết định theo trạng thái đơn và tiền, ví dụ đối chiếu phân bổ, cùng ca nghiệm thu tranh chiếc cuối, gửi lại và kết quả tiền đến muộn. Những nghĩa vụ còn mở phải có người phụ trách và bằng chứng đóng. Nhờ vậy, sửa một con số không vô tình tạo đơn trùng, thu thêm ngoài lựa chọn, hoàn vượt tiền hàng hoặc làm mất quyền lợi của phần khách vẫn giữ.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để kiểm tra ranh giới trạng thái và cơ chế nền tảng, không biến chính sách xử lý sai giá mẫu trong bài thành quy tắc pháp lý hoặc mặc định của mọi cửa hàng.

1. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cách hoàn cả đơn hoặc một phần, sửa sai giá và tách lựa chọn hoàn tiền với nhập lại hàng.
2. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds). Tra hoàn sau thu, số hoàn từng phần, trần theo khoản thu và các kết quả hoàn để thiết kế đối soát.
3. [Stripe — Place a hold on a payment method](https://docs.stripe.com/payments/place-a-hold-on-a-payment-method). Tra phân biệt ủy quyền giữ tiền với thu tiền và giới hạn theo phương thức; không nhầm giải tỏa với hoàn khoản đã thu.
4. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests). Tra chống lặp yêu cầu và phát hiện tham số khác nhau; dùng làm tham chiếu kỹ thuật, không thay hợp đồng nghĩa vụ theo dòng/lượng của cửa hàng.
