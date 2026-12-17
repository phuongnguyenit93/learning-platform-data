# Xử lý thao tác đồng thời trên hai thiết bị của cùng khách

> **Trọng tâm bài học:** Phân xử đúng ý định và bản căn cứ khi hai thiết bị cùng sửa hoặc chốt một giỏ, rồi giữ lượng, báo giá và phần chuyển sang đơn nhất quán. **Nguyên tắc cốt lõi:** Một thao tác chỉ tác động một lần; phản hồi cũ không được quay lui bản mới, và cập nhật giỏ không được viết lại tiền hay nghĩa vụ của đơn đã chấp nhận.

## Mục tiêu học tập

- Phân biệt bản nhập cục bộ, phiên bản giỏ, báo giá, kết quả thao tác và cam kết đơn khi hai màn hình khác nhau.
- Thiết kế kết quả chấp nhận, xung đột hoặc chưa rõ cho lệnh lượng đích, xóa dòng và gửi lại trên hai thiết bị.
- Tính lại ngưỡng mã, phân bổ đến từng đơn vị và tổng tiền theo đúng bản được chấp nhận, không ghép dữ liệu hai bản.
- Đặc tả chuyển đúng phần chọn một lần, giữ phần giỏ còn lại và bảo vệ nguồn tồn/lượt hữu hạn khi sửa cạnh tranh với chốt.
- Kiểm chứng phản hồi đến muộn, đổi tài khoản, thu sau hết giữ và hoàn một phần bằng sổ quyết định cùng Given–When–Then.

## 1. Cùng khách hàng không có nghĩa hai màn hình đang nhìn cùng một giỏ

Khách mở giỏ trên điện thoại rồi tiếp tục trên máy tính. Điện thoại đang tăng số bình, trong khi máy tính xóa túi khỏi bản giỏ cũ. Nếu hai màn hình tự ghi đè toàn bộ nội dung của nhau, thao tác cuối có thể khôi phục chiếc túi đã xóa hoặc làm mất số bình vừa thêm. Nếu mỗi bên tự tính ưu đãi, cùng một khách có thể thấy hai tổng tiền khác nhau và không biết bản nào sẽ được dùng khi đặt hàng.

Bài toán cần giải không phải là “đồng bộ màn hình thật nhanh”. Cần xác định **ý định nào được chấp nhận, dựa trên bản giỏ nào, có tác động đúng một lần không và khách cần đồng ý lại khi nào**. Tốc độ cập nhật giúp giảm xung đột nhưng không thay được các quyết định ấy.

Trong bài này, hai thiết bị đã đăng nhập cùng một tài khoản, được quyền xem cùng giỏ G-17. Có thể thay một thiết bị bằng tab trình duyệt thứ hai mà quy tắc không đổi. Những giỏ của người khác chỉ xuất hiện ở nhánh cạnh tranh hàng cuối; không được gộp vào G-17 vì cùng địa chỉ giao hoặc cùng loại sản phẩm.

Đầu ra cần có của việc phân tích gồm:

- Đơn vị đồng bộ: toàn giỏ, từng dòng, phần chọn mua và các quyền đang giữ.
- Ý nghĩa chính xác của lệnh: đặt lượng đích, tăng lượng, xóa, khôi phục, chọn hoặc đặt hàng.
- Điều kiện chấp nhận lệnh cũ và cách trả xung đột.
- Cách tạo một kết quả thống nhất cho lượng, giá, mã, phí và khả năng mua.
- Quy tắc khi phản hồi bị mất, thiết bị ngoại tuyến hoặc kết quả đến không đúng thứ tự.
- Ranh giới giữa giỏ có thể sửa và đơn, chỗ giữ, khoản thu, khoản hoàn đã phát sinh.

Không cần dạy lại kỹ thuật BA chung. Các quy tắc dưới đây được mô tả bằng tác động nhìn thấy được trên giỏ và từng dòng, đủ để chuyển thành yêu cầu cùng tiêu chí nghiệm thu.

## 2. Phân biệt những đối tượng thường bị trộn thành “giỏ mới nhất”

### 2.1. Nội dung giỏ, báo giá và trạng thái thao tác

| Đối tượng | Ý nghĩa | Ví dụ không được nhập làm một |
|---|---|---|
| Giỏ chung | Tập ý định mua hiện tại của khách trong một phạm vi cửa hàng/kênh | G-17 của tài khoản KH-17 |
| Dòng giỏ | Một lựa chọn hàng có định danh, cấu hình, bên bán, vai trò và lượng | L-A: bình đen 750 ml, mua lẻ, 2 chiếc |
| Phiên bản giỏ | Mốc nội dung đã được hệ thống chấp nhận | G-17 v17, v18, v19 |
| Phần chọn mua | Đúng dòng và số lượng được đưa vào lần tính/đặt này | Chọn A:2, B:1; chưa chọn C:1 |
| Báo giá | Kết quả lượng, giá, ưu đãi, phí và điều kiện tại một bản cụ thể | Q17 tính trên v17 và địa chỉ D1 |
| Ý định thao tác | Một lần khách chủ động yêu cầu thay đổi | E-P1: đặt lượng A thành 3 |
| Kết quả thao tác | Đã chấp nhận, từ chối, xung đột hoặc chưa rõ kết quả | E-P1 đã áp vào v18 |
| Chỗ giữ | Cam kết có hạn đối với hàng hoặc quyền hữu hạn | Giữ A:2, B:1 cho ý định đặt I-17 |
| Đơn đã chấp nhận | Cam kết riêng có dòng, giá và nghĩa vụ thực hiện | O-17 chốt A:2, B:1 theo Q17 |

Hai thiết bị có thể cùng xem v17 nhưng một bên đang có bản sửa chưa được chấp nhận. Bản sửa đó không phải v18 chỉ vì màn hình đã hiển thị số mới. Tương tự, nhận được xác nhận thanh toán không biến nội dung giỏ hiện tại thành nội dung đơn cũ.

### 2.2. Định danh dòng phải bền qua thay đổi

Lệnh cần chỉ vào định danh dòng và phạm vi có ý nghĩa nghiệp vụ, không chỉ vào vị trí “dòng thứ hai” trên màn hình. Khách có thể đổi sắp xếp; dòng khác có thể vừa bị xóa; cùng SKU có thể tồn tại ở hai nhà bán hoặc một dòng mua và một dòng quà.

Khi một dòng đã xóa, yêu cầu cũ nhắm dòng đó không được tự tạo lại nó. Khi hai dòng được hợp nhất theo quy tắc gộp, phải có kết quả rõ cho lệnh đang trỏ vào dòng cũ: yêu cầu tải lại hoặc chuyển tham chiếu có kiểm soát và không làm thay đổi ý định. Không suy từ “SKU vẫn có trong giỏ” rằng mọi lệnh cũ còn áp dụng được.

Nếu cho khôi phục, đó là thao tác mới có định danh riêng, còn hạn và được kiểm tra theo điều kiện hiện tại. Khôi phục không phải quyền ưu tiên ghi đè các thay đổi từ thiết bị khác.

### 2.3. Phiên bản nội dung không thay cho mọi điều kiện hiện hành

Ngay cả khi nội dung giỏ chưa thay đổi, giá danh mục, hiệu lực hạng, hạn mã hoặc tồn khả dụng có thể đã khác. Vì vậy, “lệnh mang đúng v17” chỉ giúp xác định căn cứ sửa giỏ, không đủ để bảo đảm Q17 còn dùng được khi đặt.

Tài liệu cần phân biệt:

1. Phiên bản nội dung mà khách đã xem và muốn sửa.
2. Phiên bản tính tiền/quyền lợi mà khách đã đồng ý.
3. Các điều kiện cần tái kiểm tra tại mốc tạo cam kết.
4. Bản lịch sử của đơn đã chấp nhận, không được ghi lại theo dữ liệu hiện tại.

## 3. Chốt chính sách xử lý xung đột trước khi thiết kế thông báo

### 3.1. Chính sách mẫu của bài

Bài dùng một chính sách tương đối dễ giải thích: **kiểm tra phiên bản toàn giỏ**. Mỗi thay đổi nội dung được chấp nhận làm tăng phiên bản. Lệnh sửa phải nêu bản giỏ mà khách đang dựa vào. Nếu bản đó không còn là bản hiện tại, hệ thống không tự áp lệnh mà trả xung đột kèm bản mới để khách quyết định tiếp.

Quy tắc này có thể coi hai lệnh sửa hai dòng khác nhau là xung đột, nên lệnh dựa bản cũ đến sau không được tự áp. Đó là sự đánh đổi có chủ ý: tránh suy đoán rằng hai thay đổi độc lập trong khi chúng cùng tác động ngưỡng mã, phí, quà hoặc phần chọn mua. Không mô tả đây là quy tắc bắt buộc cho mọi nền tảng.

Một sản phẩm có thể chọn kiểm tra theo dòng để giảm xung đột. Khi đó phải chỉ rõ nhóm dữ liệu được phép hợp nhất và vẫn tái tính các phụ thuộc toàn phần chọn. Ví dụ, sửa ghi chú cá nhân không tham gia giá có thể độc lập; sửa lượng hai dòng nhận chung một mã không thể được coi là hai kết quả tiền không liên quan.

### 3.2. Không dùng “thao tác cuối thắng” một cách mơ hồ

“Cuối” có thể là lúc khách bấm, lúc thiết bị gửi, lúc dịch vụ nhận hoặc lúc quyết định được chấp nhận. Đồng hồ hai máy khác nhau; một thiết bị có thể ngoại tuyến rồi gửi lệnh cũ rất muộn.

Trong chính sách mẫu:

- Thứ tự có hiệu lực là thứ tự **quyết định được chấp nhận** ở nơi giữ giỏ có thẩm quyền, không phải thời gian trên thiết bị.
- Hai lệnh độc lập cùng dựa v17 không được cùng ghi thành v18.
- Lệnh đã chấp nhận tạo một kết quả duy nhất; lệnh còn lại nhận xung đột hoặc phải được khách xác nhận lại trên bản mới.
- Không tải toàn bộ bản giỏ cũ từ máy tính rồi thay bản giỏ mới trên điện thoại.
- Không giữ nguyên tổng cũ nếu lượng mới đã được chấp nhận nhưng phép tính giá mới chưa có kết quả đáng tin cậy. Màn hình có thể báo đang tính và chưa cho xác nhận tiền.

Cửa hàng không nên giải quyết xung đột bằng cách âm thầm chọn thay khách một phương án có giá, lượng hoặc quyền khác với điều họ đã đồng ý.

### 3.3. Các kết quả cần phân biệt

| Kết quả | Nội dung giỏ chung đã đổi? | Khách được làm gì tiếp? |
|---|---|---|
| Chấp nhận | Có, đúng một lần theo lệnh | Dùng bản mới và báo giá tương ứng |
| Xung đột bản | Không đổi do lệnh bị xung đột | Đọc bản mới; xác nhận lại ý định nếu vẫn muốn |
| Từ chối điều kiện | Không áp phần thay đổi không được nhận | Sửa lượng/cấu hình/quyền theo lý do cụ thể |
| Đang xử lý/chưa rõ | Chưa được phép kết luận có hoặc không | Hỏi lại kết quả cùng thao tác; không tạo tác động mới |

“Mạng lỗi” là tình trạng trao đổi thông tin, không phải bằng chứng lệnh đã thất bại. Nếu đã ghi thành công nhưng phản hồi mất, xử lý như thất bại rồi gửi một lệnh mới có thể nhân lượng hoặc tạo hai cam kết.

## 4. Mô tả lệnh để không biến gửi lại thành một lần mua mới

### 4.1. Lượng đích và chênh lệch là hai ý định khác nhau

| Lệnh | Ý định thực tế | Rủi ro nếu không nêu rõ |
|---|---|---|
| Đặt A thành 3 | Khách muốn nhìn thấy tổng 3 trên dòng | Gửi lại bị hiểu thành cộng thêm 3 |
| Thêm 1 A | Khách chủ động tăng thêm một đơn vị | Hai lần bấm thật bị gộp nhầm thành một |
| Xóa L-B | Khách bỏ toàn bộ dòng đã thấy | Phản hồi cũ khôi phục B hoặc xóa nhầm SKU khác |
| Bỏ chọn B | Giữ nội dung nhưng chưa mua B | Bị hiểu thành hủy B của đơn đã đặt |
| Chọn A:1 trong A:3 | Chỉ mua một phần lượng | Dọn cả dòng sau đặt làm mất hai A chưa mua |
| Khôi phục L-B từ lần xóa X1 | Xin thêm lại lựa chọn đã xóa | Lấy lại cả giỏ hoặc giữ cũ đã hết hạn |

Mã thao tác cần gắn với chủ thể, giỏ, loại lệnh, dòng/phần lượng, căn cứ phiên bản và nội dung yêu cầu. Cùng mã với cùng nội dung là gửi lại. Cùng mã nhưng nội dung khác phải bị báo xung đột nội dung, không âm thầm sửa kết quả cũ.

Hai lần thêm chủ động có mã khác nhau không được bị loại chỉ vì cùng SKU và cùng số lượng. Ngược lại, một lần bấm bị gửi lại từ hai thiết bị phải dùng chung tham chiếu kết quả nếu hai thiết bị đang theo tiếp cùng ý định.

### 4.2. Thứ tự nhận diện gửi lại

Đối với một thao tác đã biết, hệ thống cần nhận diện và trả đúng kết quả trước khi coi nó là một lệnh sửa mới. Sau khi E-P1 đã chuyển v17 thành v18, lần hỏi lại E-P1 vẫn mang căn cứ v17; không nên trả lỗi bản cũ như thể E-P1 chưa từng được nhận.

Kết quả có thể bao gồm:

- Xác nhận E-P1 đã được áp đúng một lần vào v18.
- Bản giỏ hiện tại, có thể là v20 vì thao tác khác đã xảy ra sau đó.
- Phân biệt rõ “kết quả của thao tác” với “nội dung mới nhất”.

Không cần đưa màn hình quay lại v18 để chứng minh E-P1 thành công nếu v20 đã có. Khách cần biết lệnh thành công trong lịch sử nhưng kết quả hiện tại đã được cập nhật tiếp.

### 4.3. Khi chưa rõ kết quả

Thiết bị giữ thao tác ở trạng thái đang xác minh và không tự cấp một mã mới để làm lại cùng ý định. Cho phép khách tải lại, chuyển thiết bị hoặc tra cứu, nhưng phải giữ được liên kết với ý định chưa rõ.

Nếu khách thực sự đổi ý, cần xác định thao tác trước đã kết thúc chưa. Không xóa một lệnh khỏi màn hình rồi coi tác động phía hệ thống cũng biến mất. Quy tắc này đặc biệt quan trọng khi lệnh đã chuyển sang giữ hàng, tạo đơn hoặc thu tiền.

## 5. Ví dụ hoàn chỉnh: tăng A và xóa B trên hai thiết bị

### 5.1. Dữ kiện cố định của G-17 v17

| Dòng | Hàng và vai trò | Lượng trong giỏ | Phần chọn | Giá mỗi đơn vị |
|---|---|---:|---:|---:|
| L-A | Bình A, mua lẻ | 2 | 2 | 300.000đ |
| L-B | Túi B, mua lẻ | 1 | 1 | 400.000đ |
| L-C | Cốc C, mua lẻ | 1 | 0 | 200.000đ |

Chính sách giả định cho toàn bộ ca:

1. M100 giảm 100.000đ khi tiền hàng trước mã của phần chọn A/B từ 800.000đ; C không được chọn nên không tham gia ngưỡng hoặc nhận giảm.
2. Chia giảm theo tỷ trọng tiền hàng đủ điều kiện. Lấy phần nguyên đến đồng rồi cấp phần dư theo số lẻ giảm dần; hòa thì theo thứ tự đơn vị đã xác định ổn định.
3. Phí giao 30.000đ cho các cấu hình đang xét; không nhận giảm từ M100.
4. Thêm hoặc sửa giỏ không giữ hàng. Chỗ giữ chỉ được cấp trong luồng chấp nhận đơn, sau khi khách đồng ý đúng báo giá.
5. Trong các bước sửa ở mục này giả định đủ hàng và mã còn quyền dùng. Nhánh hàng cuối ở mục 8 có dữ kiện riêng.
6. Các lệnh sửa dùng kiểm tra phiên bản toàn giỏ. Không tự phát lại lệnh xung đột trên phiên bản mới.

Q17 của phần chọn A:2/B:1 là:

| Phần lượng | Tiền hàng | Giảm M100 | Tiền hàng ròng |
|---|---:|---:|---:|
| A-1 | 300.000đ | 30.000đ | 270.000đ |
| A-2 | 300.000đ | 30.000đ | 270.000đ |
| B-1 | 400.000đ | 40.000đ | 360.000đ |
| Tổng | 1.000.000đ | 100.000đ | 900.000đ |

Tổng phải trả là 900.000 + 30.000 = **930.000đ**. C vẫn được lưu trong giỏ, không góp thêm 200.000đ vào báo giá.

### 5.2. Nhánh P: điện thoại được chấp nhận trước

Điện thoại phát E-P1 “đặt tổng lượng A thành 3” trên v17. Máy tính gần như đồng thời phát E-L1 “xóa L-B” cũng trên v17.

| Bước | Quyết định | Giỏ và số tiền sau quyết định |
|---|---|---|
| P1 | Chấp nhận E-P1 trên v17 | Tạo v18: A:3/B:1 được chọn, C:1 chưa chọn |
| P2 | Tính báo giá của v18 | Hàng A/B 1.300.000đ; giảm 100.000đ; phí 30.000đ; phải trả 1.230.000đ |
| P3 | Nhận E-L1 còn dựa v17 | Xung đột; không xóa B và không khôi phục A:2 |
| P4 | Máy tính đọc v18, khách vẫn muốn xóa B | Gửi E-L2 mới, căn cứ v18, xác nhận xóa L-B |
| P5 | Chấp nhận E-L2 | Tạo v19: A:3 được chọn, C:1 chưa chọn; hàng 900.000đ vẫn đủ ngưỡng |
| P6 | Khách kiểm tra Q19 | A ròng 800.000đ, phí 30.000đ; phải trả 830.000đ |

Phân bổ Q18: giảm A là 69.231đ, giảm B là 30.769đ. Tiền ròng A là 830.769đ, mỗi A 276.923đ; B ròng 369.231đ. Kiểm tra tổng ròng 830.769 + 369.231 = 1.200.000đ.

Sang Q19 chỉ còn ba A nhận 100.000đ giảm. Các đơn vị theo thứ tự ổn định có tiền ròng 266.666đ, 266.667đ và 266.667đ: đơn vị đầu nhận 33.334đ giảm, hai đơn vị sau mỗi đơn vị 33.333đ. Tổng ròng vẫn đúng 800.000đ. Không mang số 276.923đ của Q18 sang Q19 vì tập nhận giảm đã đổi.

Trong nhánh này, máy tính không được hiện “đã xóa” sau P3. Có thể giữ thông báo rằng mong muốn xóa B chưa được áp và cho khách xem khác biệt, nhưng bản giỏ chung vẫn có B đến P5.

### 5.3. Nhánh L: máy tính được chấp nhận trước

Nhánh này độc lập, bắt đầu lại từ G-17 v17, không tiếp sau P6.

1. E-L1 xóa B được nhận trước, tạo v18-L chỉ chọn A:2. Hàng 600.000đ, mất ngưỡng M100, cộng phí thành **630.000đ**.
2. E-P1 dựa v17 bị xung đột. Không được áp một bản giỏ A:3/B:1 cũ rồi làm B xuất hiện trở lại.
3. Điện thoại đọc v18-L. Nếu khách vẫn muốn A:3, phát E-P2 mới đặt tổng A thành 3 trên v18-L.
4. E-P2 được nhận, tạo v19-L: hàng 900.000đ, giảm 100.000đ, phí 30.000đ, phải trả **830.000đ**.

Hai nhánh có thể về cùng kết quả cuối nếu khách xác nhận lại cùng ý định. Điều đó không có nghĩa hai kết quả trung gian có thể bị bỏ qua hoặc lệnh cũ được tự thực hiện. Khách có quyền dừng ở v18-L với A:2 và tổng 630.000đ.

### 5.4. Bằng chứng cần đối chiếu

Người nghiệm thu cần thấy mã thao tác, bản căn cứ, kết quả chấp nhận/xung đột, bản đích, dòng và lượng sau xử lý, báo giá cùng lý do mất/được mã. Chụp hai màn hình cùng hiện 830.000đ không chứng minh không có ghi đè hoặc nhân tác động ở giữa.

### 5.5. Sản phẩm bàn giao DT-G17: từ hai lệnh sửa đến một đơn và một lần trả

Bộ quy tắc **DT-G17** dùng nguyên dữ kiện mục 5.1 và chính sách phiên bản toàn giỏ ở mục 3. Nó gồm sổ thao tác, bản chốt được đồng ý, liên kết phần lượng đã chuyển và sổ thu/hoàn. Đây là đầu ra nghiệp vụ mẫu để người thiết kế giao diện, quản lý đơn và nghiệm thu cùng đối chiếu, không phải thông báo đã chạy hệ thống thật.

**Chọn nhánh P làm lịch sử chính.** E-P1 được nhận lúc 10:00, E-L1 cũ bị xung đột, sau đó khách xem v18 và gửi E-L2 xóa B lúc 10:01. Tại 10:02, giả định còn đủ A:3, M100 còn một lượt cho KH-17 và khách đồng ý Q19 830.000đ. I-19 chấp nhận đúng A-1/A-2/A-3, giữ chờ thu đến trước 10:17. C:1 vẫn chưa chọn; B đã xóa không thuộc lần đặt. Sau thu/giao đủ, cho trả A-1, bảo lưu tiền ròng A-2/A-3 và không hoàn phí giao. Các nhánh L, O-17 ở mục 8–9 và ngoại lệ dưới đây là **lịch sử thay thế độc lập**, không cộng vào lịch sử P này.

| Thành phần DT-G17 | Giá trị phải có sau quyết định | Ràng buộc bàn giao |
|---|---|---|
| Phạm vi và lệnh | KH-17, G-17; E-P1 đặt lượng đích A:3/v17; E-L1 xóa B/v17; E-L2 xóa B/v18 | Mỗi mã gắn nguyên nội dung; E-L1 xung đột không tự trở thành E-L2 |
| Kết quả sửa | E-P1 thành công ở v18; E-L1 không áp; E-L2 thành công ở v19 | B không mất trước E-L2; A không về 2 do thiết bị cũ |
| Báo giá đã đồng ý | Q19: A-1 266.666đ, A-2/A-3 mỗi 266.667đ; phí 30.000đ; tổng 830.000đ | Phân bổ giảm 33.334/33.333/33.333; thứ tự đơn vị được lưu để hoàn đúng |
| Quyền chuyển | I-19, căn cứ v19/Q19 và đúng A-1/A-2/A-3, kết quả O-19 | Một phần lượng chỉ chuyển một lần, kể cả thiết bị kia cấp mã đặt khác |
| Giỏ sau chuyển | v20 chỉ còn C:1 chưa chọn; trạng thái ba A là đã chuyển O-19 | Không giữ C; không xóa thêm lượng mới nếu khách tiếp tục thêm ở bản sau |
| Giữ và thu | A:3 và một lượt M100 cho I-19; thu thực tế TT19 830.000đ lúc 10:05 | Chuyển sang phục vụ O-19, không đếm thêm một nhu cầu A:3 hoặc giải phóng ở hạn chờ thu cũ |
| Trả và hoàn | R19-A1 nhận A-1 vào kiểm tra; RF19-A1 duyệt 266.666đ | Tiền đang chờ chiếm quyền của A-1; giá danh mục hoặc Q18 không thay được số này |

**Sổ đầu-cuối của lịch sử chính:**

| Mốc | Nội dung có thẩm quyền và hiển thị cần giải thích | Hàng/quyền và tiền phải đối chiếu |
|---|---|---|
| CS00: hai thiết bị đọc v17 | Cùng Q17 930.000đ; bản nhập trên mỗi máy chưa là thay đổi được nhận | Chưa có giữ hàng hoặc lượt chỉ vì đang xem |
| CS01: E-P1 được nhận, E-L1 xung đột | v18 A:3/B:1 được chọn, C:1 chưa chọn; Q18 1.230.000đ | Chỉ một lần đổi A; chưa giữ; không xóa B ngầm |
| CS02: E-L2 được nhận sau khách xem v18 | v19 A:3 được chọn, C:1 chưa chọn; Q19 830.000đ | Phân bổ A đổi theo tập mới, tổng hàng ròng 800.000đ |
| CS03: 10:02 chấp nhận I-19 | O-19 chốt Q19; G-17 v20 giữ C:1 chưa mua | Giữ A:3, một lượt M100; phải thu 830.000đ, thực thu 0đ |
| CS04: 10:05 thu đủ rồi xuất/giao đủ | Hai thiết bị theo cùng O-19; phản hồi E-P1 tới lại chỉ là kết quả lịch sử | Thực thu 830.000đ; không nhân giữ/thu; A đã giao không còn là giữ chờ thu |
| CS05: nhận trả A-1 và duyệt R19-A1 | Đối chiếu A-1 từ O-19, không từ giỏ v20 | A-1 vào kiểm tra; hoàn đang chờ 266.666đ; hoàn thành công 0đ |
| CS06: RF19-A1 thành công, kết quả tới lại | R19-A1 đóng đúng một lần; C của giỏ không đổi | Hoàn thành công 266.666đ, chờ 0đ; ròng 563.334đ = hai A 533.334đ + phí 30.000đ |

**Vì sao chọn bốn điểm thiết kế này?**

1. **Phiên bản toàn giỏ thay vì coi hai dòng độc lập:** tăng A và xóa B cùng thay tập nhận M100. Chấp nhận mù cả hai bản dễ ghép lượng của v19 với phân bổ Q18; trả xung đột buộc quyết định tiền có một căn cứ thống nhất.
2. **Tách mã ý định khỏi phiên bản:** E-P1 hỏi lại vẫn mang v17 sau khi nó đã tạo v18. Nhận diện kết quả đã biết trước tránh báo lỗi như chưa từng xử lý; cùng mã khác nội dung vẫn phải bị chặn. Điều này không cho phép bỏ qua kiểm tra chủ thể hoặc quyền truy cập.
3. **Chuyển phần lượng thay vì xóa cả giỏ hoặc chỉ chống lặp theo mã đặt:** hai thiết bị có thể đặt bằng hai mã khác nhau. Liên kết A-1/A-2/A-3 đã chuyển bảo vệ cùng lượng, trong khi C:1 và lần thêm mới vẫn thuộc ý định chưa mua.
4. **Tách bản hiện tại khỏi sổ lịch sử và hạn mức tiền:** cập nhật mới giúp khách sửa giỏ, nhưng Q19 quyết định quyền hoàn A-1. Cả khoản đang chờ lẫn khoản đã thành công phải được xét để hai thiết bị không cấp lại 266.666đ.

**Nhánh biên độc lập sau CS03:** nếu đến 10:17 đã xác minh chưa thu, chỗ giữ hết hợp lệ và quyết định không tiếp tục O-19, giải phóng A/lượt đúng quy tắc. A sau đó được cam kết cho người khác. Thực thu TT19-L 830.000đ tới lúc 10:19 thì phải ghi một thực thu và một nghĩa vụ hoàn đủ 830.000đ, không lấy lại A hoặc tự khôi phục v19. Khi hoàn chưa rõ, máy còn lại trả cùng trạng thái. Hai xác nhận thành công của cùng khoản hoàn chỉ đưa ròng về 0đ một lần. Nhánh này không có giao đủ hay hoàn A-1 của CS04–CS06.

| Mã | Given: tiền đề | When: sự kiện | Then: kết quả phải nhìn thấy |
|---|---|---|---|
| DT-G1 | Hai lệnh E-P1/E-L1 đều dựa v17; E-P1 được nhận trước | Xử lý E-L1 | v18 A:3/B:1 vẫn nguyên; E-L1 xung đột, chưa xóa B |
| DT-G2 | E-P1 từng thành công, giỏ đã ở v20 | Thiết bị gửi lại E-P1 cùng nội dung | Trả thành công lịch sử cùng bản hiện tại; không cộng lượng hoặc quay về v18 |
| DT-G3 | E-P1 đã gắn lượng đích A:3 | Cùng mã được gửi với A:4 | Xung đột nội dung; không đổi kết quả đã chấp nhận |
| DT-G4 | Khách đã xem v18 và đồng ý E-L2, điều kiện vẫn hợp lệ | Nhận E-L2 | v19 chỉ chọn A:3; Q19 830.000đ và phân bổ đến đồng đúng bảng |
| DT-G5 | I-19 đã chuyển ba A sang O-19; C còn trong giỏ | Thiết bị khác gửi mã đặt mới trên chính phần chọn v19 | Không có đơn/giữ/lượt thứ hai; C không bị dọn hay giữ |
| DT-G6 | O-19 thu/giao đủ; RF19-A1 đang chờ 266.666đ | Gửi lại R19-A1 hoặc hồ sơ khác nhắm A-1 | Không cấp lại quyền; trạng thái vẫn truy về một A-1 và phần đang xử lý |
| DT-G7 | RF19-A1 đang chờ | Cùng kết quả thành công tới hai lần | Chỉ hoàn 266.666đ; ròng 563.334đ; A-1 chỉ được nhận kiểm tra một lần |
| DT-G8 | Nhánh đã hết giữ hợp lệ, A thuộc giao dịch khác và không tiếp tục | Thực thu muộn 830.000đ rồi yêu cầu hoàn lặp | Không hồi sinh giữ; một nghĩa vụ hoàn đủ, theo dõi chờ/thành công và ròng 0đ khi hoàn xong |

## 6. Tái tính một bản nhất quán cho lượng, ưu đãi và quyền lợi

### 6.1. Không ghép kết quả từ hai phiên bản

Sau khi lượng hoặc phần chọn đổi, đầu ra cần được gắn cùng một căn cứ: các dòng được chọn, lượng mỗi dòng, giá áp dụng, tập xét ngưỡng, tập nhận giảm, phân bổ, phí, quà và điều kiện mua.

Ví dụ, không dùng lượng A:3 của v18 nhưng vẫn lấy tổng 930.000đ của v17. Cũng không lấy mức giảm B 40.000đ của Q17 ghép vào Q18; ở Q18 B chỉ nhận 30.769đ giảm. Mọi tổng nhìn có vẻ hợp lý đều phải truy về được từng dòng.

Nếu tính giá hoặc kiểm tra quyền tạm thời chưa xong, có thể lưu trạng thái “đã nhận thay đổi lượng, đang tính lại” theo chính sách thiết kế, nhưng chưa cho chấp nhận một tổng cuối không có căn cứ. Cần quy định việc sửa tiếp, hủy ý định hoặc hiển thị kết quả cũ như dữ liệu tham khảo trong giai đoạn này.

### 6.2. Các thay đổi ít thấy nhưng có phụ thuộc toàn giỏ

| Thao tác thiết bị thứ hai | Phụ thuộc phải xét | Điều không nên làm |
|---|---|---|
| Đổi địa chỉ | Kho phục vụ, phí, mã giao, khả năng đáp ứng | Giữ phí cũ vì không sửa lượng |
| Bỏ chọn một dòng | Ngưỡng mã, số quà, phần điểm đổi | Dùng tổng toàn giỏ để giữ quyền |
| Đổi hạng được xác minh | Thời điểm hiệu lực, bản quyền đã chốt | Viết lại đơn đã chấp nhận |
| Đổi lượng trong combo | Định mức, tính hợp lệ bộ, giữ thành phần | Chỉ sửa dòng cha và quên linh kiện |
| Xóa dòng làm điều kiện quà mất | Quyền quà dự kiến, lựa chọn, tồn quà | Xóa hàng mua nhưng vẫn giữ quà như đã cam kết |
| Tiêu điểm ở lượt mua khác | Lượng khả dụng và chỗ giữ chung | Hai thiết bị cùng tiêu hết số dư hiển thị |

Không phải mọi thay đổi đều làm tăng tiền. Giảm giá cũng cần có bản xác nhận và lưu phân bổ đúng nếu nó thay nghĩa vụ, nguồn quyền hoặc điều kiện hoàn. Đặc biệt, tổng không đổi nhưng phân bổ A/B đổi vẫn là một thay đổi có ý nghĩa khi khách có thể trả một phần.

### 6.3. Quà và điểm không được sinh bản sao theo số thiết bị

Một quyền quà cấp một suất cho phần chọn không trở thành hai suất vì hai thiết bị cùng thấy thông báo đủ điều kiện. Nếu phải giữ điểm hoặc lượt mã, mỗi chỗ giữ phải gắn đúng ý định và kết quả lịch sử, không gắn tùy tiện với lần mở màn hình.

Khi lệnh xung đột bị từ chối, nó không được để lại phần giữ hàng, điểm hay lượt không có cam kết tương ứng. Nếu luồng có bước kiểm tra/giữ tạm, cần có kết quả cuối nhất quán và quy tắc giải phóng phần không dùng, kể cả khi thiết bị không còn kết nối.

## 7. Thể hiện trên hai thiết bị mà không làm mất ý định của khách

### 7.1. Cập nhật mới không được ghi đè bản sửa chưa gửi

Nếu khách đang nhập lượng 12 nhưng chưa xác nhận, cập nhật từ thiết bị khác không nên biến số đang nhập thành 2 mà không giải thích. Phân biệt bản hiển thị đã được chấp nhận với bản nhập cục bộ; cho khách biết giỏ chung vừa đổi và cần xác minh lại lượng muốn gửi.

Giao diện có thể hiển thị tạm tác động dự kiến để thao tác nhanh, nhưng phải phân biệt “đang gửi” với “đã lưu”. Khi bị từ chối, hoàn lại đúng phần dự kiến của lệnh đó, không quay lui toàn giỏ và làm mất thao tác đã thành công từ nơi khác.

### 7.2. Phản hồi đến sai thứ tự

Giả sử điện thoại đã đọc v20, sau đó nhận phản hồi E-P1 từng tạo v18:

- Vẫn ghi nhận E-P1 thành công trong lịch sử.
- Không đưa nội dung toàn màn hình từ v20 về v18.
- Nếu báo giá Q18 đã cũ, không dùng nó cho nút xác nhận đặt hàng.
- Nếu đang có lệnh khác chưa rõ, giữ liên kết riêng; không dùng trạng thái E-P1 để đóng nhầm lệnh đó.

Số phiên bản chỉ so sánh trong cùng phạm vi giỏ và cách đánh phiên bản. Không so v20 của giỏ khác với v18 của G-17 để chọn một kết quả.

### 7.3. Ngoại tuyến, mở lại và đăng nhập lại

Thiết bị ngoại tuyến có thể giữ ý định cục bộ, nhưng khi kết nối lại phải đối chiếu với giỏ chung và điều kiện hiện tại. Không tự phát toàn bộ hàng đợi cũ rồi báo mọi thao tác đều thành công.

Cần tách:

1. Lệnh đã gửi nhưng chưa biết kết quả: tra lại cùng mã.
2. Bản nhập chưa từng gửi: trình bày như ý định mới và kiểm tra trên bản hiện tại.
3. Lệnh đã bị từ chối/xung đột: không tự thử lại âm thầm như chưa có quyết định.
4. Giỏ đã hết hiệu lực hoặc chuyển thành đơn: không dùng thao tác ngoại tuyến để mở lại quyền sửa cũ.

Sau đăng xuất hoặc đổi tài khoản, không gửi tiếp thao tác của KH-17 dưới tài khoản mới. Dữ liệu giỏ và tham chiếu kết quả phải được kiểm tra lại quyền truy cập; cùng một thiết bị không đồng nghĩa cùng một chủ thể.

### 7.4. Thông báo giúp khách hành động

Thông báo xung đột nên nói điều đã xảy ra và điều chưa xảy ra: “Giỏ đã được cập nhật trên thiết bị khác. Số lượng A hiện là 3; yêu cầu xóa B của bạn chưa được áp dụng.” Sau đó cho khách xem bản mới và xác nhận lại nếu còn muốn xóa.

Tránh thông báo chung “có lỗi, thử lại” nếu thử lại bằng mã mới có thể tạo tác động lần hai. Với đơn đang xác minh, nói rõ “đang kiểm tra kết quả đặt hàng” thay vì khẳng định chưa đặt hoặc yêu cầu bấm đặt lại.

## 8. Hai thiết bị cùng chốt giỏ và tình huống hàng cuối

### 8.1. Giỏ đúng không có nghĩa chỗ giữ đã được cấp

Nhánh này bắt đầu độc lập từ v17/Q17, không dùng v19 chỉ còn A ở mục 5. Giả định A còn đủ 2 chiếc và B chỉ còn 1 chiếc tại nguồn đáp ứng. M100 còn một lượt hợp lệ cho KH-17. Điện thoại và máy tính cùng nhìn Q17 930.000đ.

Nếu cả hai đang theo tiếp cùng lần đặt I-17, kết quả phải là một cam kết: một O-17, giữ A:2/B:1, một lượt M100 và một số phải thu 930.000đ. Lần gửi lại từ máy tính chỉ trả kết quả của I-17. Không giữ thêm B hoặc trừ lượt mã lần hai.

Nếu hai thiết bị đã tạo hai ý định khác nhau, **không được chỉ dựa vào cùng tổng tiền để gộp chúng**. Chính sách mẫu kiểm tra quyền chuyển chính phần chọn của v17: sau khi I-17 đã được chấp nhận và phần lượng đó đã chuyển sang O-17, ý định I-18 dựa chính phần chọn cũ không được tạo đơn mới cho cùng lượng. Nó nhận thông tin phần chọn đã được mua/chuyển và liên kết kết quả phù hợp.

Khách muốn mua thêm phải có hành động mới tạo phần lượng mới và bản giỏ/báo giá mới. Quy tắc chống lặp không được khóa vĩnh viễn việc mua cùng SKU lần sau.

### 8.2. Đặt hàng cạnh tranh với sửa giỏ

| Quyết định có hiệu lực trước | Kết quả hợp lệ | Kết quả bị cấm |
|---|---|---|
| Xóa B được chấp nhận trước, tạo v18-L | I-17 dựa v17 bị xung đột; cần khách đồng ý Q mới 630.000đ | Vẫn thu 930.000đ hoặc tự đặt A:2 dù khách xác nhận A/B |
| Chấp nhận I-17 trước | O-17 chốt A:2/B:1; lệnh xóa B cũ không sửa được O-17 | Xóa B khỏi nghĩa vụ đơn nhưng giữ khoản thu cũ |
| I-17 đang xử lý, chưa biết có cam kết không | Giỏ/phần chọn ở trạng thái đang xác minh theo chính sách | Thiết bị kia lập tức đặt lại hoặc coi hết giữ vì màn hình quay lâu |

Để dễ nghiệm thu, chính sách mẫu tạm chặn lệnh sửa G-17 trong lúc quyết định chấp nhận đang chưa rõ; hệ thống trả trạng thái đang xử lý và không âm thầm xếp lệnh xóa để chạy sau. Một thiết kế cho sửa phần không liên quan vẫn phải bảo đảm không làm đổi bản chốt đang xử lý và không mất phần còn lại.

Sau khi O-17 được chấp nhận, cần dọn đúng A:2/B:1 đã chuyển, giữ C:1 chưa chọn. Không xóa cả giỏ vì một màn hình chỉ hiển thị phần mua. Nếu cho thêm hàng mới trong lúc chờ, phần mới phải có dấu vết riêng, không bị tác vụ dọn bản cũ xóa nhầm.

### 8.3. Người khác lấy B cuối

Nếu một khách khác giữ B trước khi I-17 được chấp nhận, I-17 không được cam kết đủ A/B. Theo chính sách ca này, không tự chuyển sang đơn chỉ có A, không tự tăng giá A do mất ngưỡng và không lấy B của người khác.

Hệ thống có thể trả phương án thay đổi để KH-17 chọn lại, nhưng phải giải thích lượng thiếu và số tiền mới. Các phần giữ tạm A hoặc lượt M100 không còn dùng phải được xử lý theo kết quả thất bại, không để treo chỉ vì điện thoại mất kết nối.

## 9. Giữ hàng, thu muộn và hoàn một phần phải theo cam kết đúng

### 9.1. Ba thời hạn không đồng nghĩa

Giỏ có thể hết hiệu lực, báo giá có thể cần xác nhận lại và chỗ giữ chờ thu có thể hết hạn tại ba mốc khác nhau. Một giỏ cũ hết hạn không tự hủy đơn đã chấp nhận. Một khoản thu đã thành công trong hạn chờ không bị tác vụ hết hạn cũ giải phóng hàng đang phục vụ đơn.

Trong nhánh thành công, giả định I-17 chấp nhận 09:00, giữ chờ thu đến trước 09:15; thực thu đủ 930.000đ lúc 09:04 được xác minh. Khi chuyển sang nghĩa vụ thực hiện O-17, lượng hàng không vừa còn bị trừ ở chỗ giữ tạm vừa bị trừ thêm ở đơn. Phải mô tả chuyển loại cam kết, không cộng một nhu cầu mới.

Nếu kết quả chưa rõ ở sát hạn, hệ thống phải xác minh trạng thái trước khi giải phóng theo chính sách. “Chưa thấy trên thiết bị” không chứng minh “chưa thu” hoặc “chưa chấp nhận”.

### 9.2. Nhánh tiền đến sau giải phóng

Nhánh này thay cho nhánh thu lúc 09:04, không cộng tiếp vào nó. Giả định đến 09:15 hệ thống xác minh chưa thu, quyết định không tiếp tục đơn, giải phóng A/B cùng quyền M100 đúng quy tắc; B sau đó được cam kết cho người khác. Một khoản **thực thu** 930.000đ được xác nhận muộn lúc 09:17.

Kết quả cần có:

- Ghi nhận đúng khoản thực thu, không gọi là chưa thu chỉ vì đơn đã hết giữ.
- Không hồi sinh chỗ giữ B, không tự thay B hoặc đổi sang cấu hình A riêng.
- Theo giả định không tiếp tục, ghi nghĩa vụ hoàn 930.000đ gắn đúng khoản thu muộn.
- Khi hoàn đang chờ, hai thiết bị đều thấy đang xử lý; gửi lại không tạo khoản hoàn thứ hai.
- Hai thông báo thành công cho cùng giao dịch hoàn chỉ ghi một kết quả; tiền ròng sau hoàn đủ về 0đ.

Nếu chỉ là yêu cầu thanh toán chưa được xác nhận đã thực thu, chưa có căn cứ ghi đã thu hoặc đã hoàn. Cũng không gộp hai khoản thu khác nhau chỉ vì cùng số tiền: cần phân biệt thông báo lặp của một khoản với một khoản thu thêm thực sự cần đối soát.

### 9.3. Trả B từ O-17, không từ giỏ hiện tại

Quay lại nhánh thành công đã thu và giao đủ A:2/B:1. Giả định khách được trả B, chính sách bảo lưu giá ròng A, không thu hồi M100 và không hoàn phí giao đã thực hiện. C chưa từng mua.

Tiền hàng ròng B trên bản chốt Q17 là **360.000đ**. Do đó:

- Một hồ sơ R-B17 được duyệt hoàn 360.000đ theo B-1.
- Khi 360.000đ đang xử lý, nó chiếm đúng hạn mức tương ứng; gửi cùng hồ sơ từ hai thiết bị không cấp lại quyền.
- Kết quả hoàn thành công tới hai lần vẫn chỉ ghi hoàn 360.000đ một lần.
- Tiền ròng còn 930.000 − 360.000 = **570.000đ**, bằng A:2 ròng 540.000đ và phí 30.000đ.
- B nhận trả vào khu kiểm tra, không tự tăng tồn bán được trước quyết định kiểm nhận.

Đổi lượng giỏ về A:3 hoặc xóa B trên giỏ sau mua không đổi quyền hoàn này. Không dùng 400.000đ giá trước mã, 369.231đ của Q18 ở nhánh khác hay 300.000đ chênh lệch giữa Q17 và giỏ mất ngưỡng để hoàn cho B-1 của O-17.

## 10. Dữ liệu và luồng quyết định để bàn giao yêu cầu

### 10.1. Bộ dữ liệu tối thiểu theo mục đích

| Nhóm | Dữ kiện cần giữ | Để trả lời câu hỏi nào? |
|---|---|---|
| Phạm vi | Chủ thể, giỏ, cửa hàng/kênh và quyền truy cập | Hai thiết bị có thực sự cùng phạm vi không? |
| Thao tác | Định danh, loại, nội dung, dòng/phần lượng, bản căn cứ | Đây là gửi lại hay ý định mới? |
| Quyết định | Chấp nhận/xung đột/từ chối/chưa rõ, lý do, bản đích | Lượng hoặc tiền đổi vì lệnh nào? |
| Phiên bản và báo giá | Bản nội dung, phần chọn, từng lớp tiền, hiệu lực | Khách đã đồng ý chính xác điều gì? |
| Chuyển cam kết | Ý định đặt, dòng/đơn vị chuyển, đơn tạo, phần còn lại | Có mua hoặc dọn cùng lượng hai lần không? |
| Nguồn giữ | Hàng, lượt, điểm; trạng thái, hạn, sự kiện kết thúc | Quyền nào còn chiếm và vì sao? |
| Thu/hoàn | Giao dịch thực tế, nghĩa vụ, phần đang chờ/thành công | Một thông báo lặp có làm tăng tiền không? |

Không cần lưu mọi chi tiết thiết bị để quyết định đúng quyền mua. Nhãn “điện thoại” hay “máy tính” giúp giải thích lịch sử, nhưng không thay định danh chủ thể và thao tác. Tránh yêu cầu thu thập dữ liệu không cần thiết chỉ để có một nhật ký dài.

### 10.2. Sơ đồ quyết định của một yêu cầu sửa

```mermaid
flowchart TD
    A["Nhận yêu cầu và xác minh đúng chủ thể, giỏ"] --> B{"Đã biết mã thao tác?"}
    B -->|"Có, cùng nội dung"| C["Trả kết quả đã có và bản hiện tại, không áp lại"]
    B -->|"Có, khác nội dung"| D["Báo xung đột nội dung, không sửa"]
    B -->|"Chưa"| E{"Giỏ còn sửa được và không đang chốt chưa rõ?"}
    E -->|"Không"| F["Trả trạng thái phù hợp, không sửa cam kết đơn"]
    E -->|"Có"| G{"Bản căn cứ còn đúng?"}
    G -->|"Không"| H["Trả xung đột cùng bản mới để khách quyết định"]
    G -->|"Có"| I["Kiểm tra dòng, lượng và phụ thuộc giá, quyền, khả năng mua"]
    I --> J{"Có thể chấp nhận toàn bộ thay đổi?"}
    J -->|"Không"| K["Trả lý do hoặc phương án cần đồng ý, không nhận ngầm"]
    J -->|"Có"| L["Chấp nhận một lần và tạo bản kết quả nhất quán"]
    L --> M["Hai thiết bị đối chiếu kết quả, không quay lui bản mới hơn"]
```

Sơ đồ không nói rằng kiểm tra rồi ghi tách rời là đủ an toàn khi hai yêu cầu cùng đến. Quy tắc nghiệp vụ cần giữ là chỉ một quyết định được quyền dựa vào một bản còn hiện hành; nếu có thay đổi xen giữa, kết quả phải được phân xử lại đúng chính sách.

### 10.3. Các bất biến để đối soát

1. Một mã thao tác cùng nội dung có tối đa một tác động được chấp nhận.
2. Tổng lượng của bản giỏ phải giải thích được bằng các thay đổi được chấp nhận, không bằng mọi lần gửi.
3. Một báo giá cuối dùng cùng phần chọn và cùng căn cứ cho tất cả lớp tiền.
4. Tổng giảm phân bổ bằng giảm thực tế; tổng tiền ròng các dòng cộng phí bằng số phải trả.
5. Phần lượng chuyển sang đơn không đồng thời còn là phần chưa mua có thể được chuyển lần hai từ cùng bản.
6. Giữ tạm chuyển sang nghĩa vụ đơn không làm đếm nhu cầu tồn hai lần.
7. Một khoản hoàn đang chờ vẫn chiếm hạn mức tương ứng; thông báo lặp không làm tăng hoàn thành công.
8. Đơn và quyền hoàn dùng bản lịch sử; cập nhật giỏ sau đó không viết lại chúng.

## 11. Ma trận tiêu chí nghiệm thu theo kết quả quan sát được

Mỗi hàng là một ca độc lập trừ khi nêu rõ tiếp nối. Các nhánh P/L, thu thành công và thu muộn không được cộng tồn hoặc tiền của nhau.

| Mã | Dữ kiện và hành động | Kết quả cần chứng minh |
|---|---|---|
| AC01 | Hai thiết bị tải cùng G-17 v17 | Cùng dòng/định danh/phần chọn và Q17 930.000đ; chưa có giữ chỉ vì mở giỏ |
| AC02 | E-P1 đặt A thành 3 và E-L1 xóa B cùng dựa v17; E-P1 được nhận trước | Chỉ E-P1 tạo v18; A:3/B:1 được chọn, C:1 chưa chọn, tổng 1.230.000đ |
| AC03 | Tiếp AC02, E-L1 đến sau | Trả xung đột; không giảm A về 2, không xóa B và không báo đã xóa |
| AC04 | Độc lập từ v17, E-L1 được nhận trước | A:2 được chọn, mất M100, tổng 630.000đ; E-P1 cũ không khôi phục B |
| AC05 | Sau xung đột, khách đọc bản mới và xác nhận lại đặt A:3 khi B đã xóa | Ý định mới tạo A:3, giảm 100.000đ, tổng 830.000đ; C vẫn chưa chọn |
| AC06 | E-P1 đã áp, phản hồi bị mất; cùng E-P1 được gửi lại | Trả kết quả lịch sử của E-P1 và bản hiện tại; không thêm ba A hoặc báo như lệnh mới |
| AC07 | Cùng mã E-P1 nhưng nội dung đổi thành A:4 | Xung đột nội dung; không viết lại kết quả E-P1 |
| AC08 | Hai lần thêm 1 A thật sự có mã khác nhau và lần sau dựa bản hợp lệ | Nhận đủ hai ý định nếu điều kiện cho phép; không gộp nhầm chỉ vì payload giống |
| AC09 | Điện thoại đã hiển thị v20, phản hồi tạo v18 tới sau | Không quay nội dung/báo giá về v18; vẫn giải thích được E-P1 từng thành công |
| AC10 | Thiết bị ngoại tuyến đang có bản nhập và một lệnh chưa rõ kết quả | Tách bản chưa gửi khỏi lệnh đã gửi; tra lại lệnh cũ, không tự phát lại bằng mã mới |
| AC11 | Một dòng đã xóa; thiết bị kia gửi lệnh lượng nhắm định danh cũ | Không hồi sinh dòng hoặc sửa dòng khác cùng SKU; trả kết quả cần tải/kiểm tra lại |
| AC12 | Q18 A:3/B:1 sau giảm được đối soát | A 830.769đ, B 369.231đ; tổng ròng 1.200.000đ, phí 30.000đ; không ghép phân bổ Q17 |
| AC13 | Xóa B đã được nhận trước I-17 vốn dựa v17/Q17 | I-17 không được chấp nhận/thu theo Q17; cần đồng ý bản mới, không tự mua A riêng |
| AC14 | I-17 được nhận trước lệnh xóa B; điện thoại/máy tính theo cùng I-17 | Một O-17 A:2/B:1, một giữ và một lượt mã; xóa giỏ cũ không hủy B của đơn |
| AC15 | Ý định đặt khác mã nhưng nhắm cùng phần chọn v17 đã chuyển sang O-17 | Không tạo cam kết trùng cùng lượng; trả kết quả phần đã chuyển; vẫn cho mua thêm khi có lượng/ý định mới hợp lệ |
| AC16 | Quyết định I-17 chưa rõ, thiết bị kia gửi sửa hoặc đặt lại | Trạng thái đang xác minh; không tự coi thất bại hoặc xếp lệnh xóa chạy ngầm |
| AC17 | O-17 được chấp nhận; C:1 chưa chọn còn trong giỏ | Chỉ chuyển/dọn A:2/B:1 tương ứng; không mất C và không giữ C |
| AC18 | Khách khác giữ B cuối trước I-17 | Không chấp nhận thiếu B hoặc chiếm lại B; xử lý phần giữ tạm không dùng theo kết quả thất bại |
| AC19 | Thu đủ lúc 09:04 trước hạn 09:15; tác vụ hạn cũ tới | Không giải phóng cam kết đang phục vụ O-17; không đếm giữ tạm và nhu cầu đơn hai lần |
| AC20 | Nhánh độc lập đã giải phóng và không tiếp tục; thực thu muộn 930.000đ tới lặp | Một ghi nhận thực thu, không hồi sinh hàng; nghĩa vụ hoàn 930.000đ đúng một lần |
| AC21 | Hoàn nhánh AC20 đang chờ, cùng yêu cầu từ thiết bị khác | Không cấp khoản hoàn thứ hai; kết quả thành công lặp cho tiền ròng 0đ một lần |
| AC22 | O-17 thu/giao đủ; R-B17 nhận B-1 hợp lệ | Duyệt 360.000đ theo Q17, không lấy giá giỏ hiện tại; hàng về khu kiểm tra |
| AC23 | R-B17 được gửi từ hai thiết bị khi hoàn đang chờ; thành công tới hai lần | Một quyền và một hoàn 360.000đ; ròng còn 570.000đ; không thay đổi A/C của giỏ hiện tại |
| AC24 | Thiết bị đổi sang tài khoản khác rồi hàng đợi KH-17 được tiếp tục | Không gửi/áp thay đổi dưới chủ thể mới; xác minh quyền và phạm vi trước khi truy cập kết quả |

Ngoài giá trị cuối, bằng chứng cần thể hiện phiên bản căn cứ và đích, định danh thao tác, phần lượng đã chuyển, số tiền đang chờ và thành công. Không coi tốc độ hiển thị hay một lần bấm thuận lợi là bằng chứng đã nghiệm thu đồng thời.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả quan sát được | Cách sửa yêu cầu |
|---|---|---|
| Ghi lại cả giỏ từ thiết bị có phản hồi đến cuối | A vừa tăng bị mất hoặc B đã xóa quay lại | Gửi đúng ý định, nêu bản căn cứ và chính sách xung đột |
| Dùng thời gian trên máy khách để chọn thao tác thắng | Lệnh ngoại tuyến cũ đè thao tác mới | Dựa vào thứ tự quyết định có thẩm quyền và kết quả đã lưu |
| Không phân biệt lượng đích với lượng tăng thêm | Gửi lại “3” thành mua thêm ba chiếc | Định nghĩa loại lệnh, mã và nội dung bất biến |
| Trả lỗi bản cũ cho thao tác đã thành công bị mất phản hồi | Khách tạo mã mới và nhân tác động | Nhận diện gửi lại trước khi xét như lệnh mới |
| Loại mọi payload giống nhau như lặp | Hai lần thêm thật chỉ được tính một | Phân biệt định danh ý định với giá trị nội dung |
| Tự áp lệnh xung đột lên bản mới | Hành động được nhận với giá/quyền khách chưa xem | Cho xem khác biệt và xác nhận lại khi cần |
| Ghép lượng mới với tiền hoặc phân bổ cũ | Tổng đúng tình cờ nhưng tiền hoàn từng món sai | Một bản báo giá nhất quán cho đúng phần chọn |
| Hoàn tác bằng cách nạp lại toàn bộ snapshot cũ | Mất các thay đổi hợp lệ từ thiết bị khác | Chỉ xử lý phần dự kiến của lệnh, tải bản hiện hành |
| Phản hồi v18 ghi đè màn hình đã ở v20 | Khách xác nhận giá cũ hoặc mua sai lượng | Tách kết quả lệnh khỏi bản hiện tại; không quay lui |
| Coi tắt ứng dụng/mạng lỗi là lệnh chưa làm | Hai giữ hoặc hai đơn cho một ý định | Lưu trạng thái chưa rõ và tra lại cùng tham chiếu |
| Chống lặp chỉ bằng mã đặt, bỏ qua cùng phần chọn đã chuyển | Hai thiết bị dùng hai mã vẫn mua trùng bản cũ | Quy định quyền chuyển phần lượng và mua thêm hợp lệ |
| Xóa giỏ đồng nghĩa hủy dòng của đơn | Giao/thu không khớp bản đã chấp nhận | Ranh giới rõ giữa sửa ý định và thay đổi cam kết đơn |
| Hết hạn cũ tự giải phóng cả đơn đã thu | B cuối bị bán thêm cho người khác | Chuyển trạng thái giữ đúng mốc, đối chiếu sự kiện đã thành công |
| Hoàn theo màn hình giỏ hiện tại hoặc bỏ qua khoản đang chờ | Hoàn B sai giá hoặc hoàn hai lần | Dùng bản chốt theo đơn vị và hạn mức gồm cả phần đang xử lý |

## Bài thực hành

### Bài 1. Phân xử hai thao tác thay vì chọn màn hình nào “đúng”

Giỏ H-40 v40 có X:2 giá 180.000đ/chiếc và Y:1 giá 240.000đ, đều được chọn. M60 giảm 60.000đ nếu hàng trước mã từ 500.000đ, chia theo tỷ trọng đến đồng theo quy tắc của bài. Phí giao 20.000đ. Chỉ sửa giỏ, chưa giữ hàng.

Điện thoại phát E1 đặt tổng X thành 3 trên v40. Máy tính phát E2 xóa Y cũng trên v40. Dùng chính sách kiểm tra phiên bản toàn giỏ, không tự áp lệnh xung đột. Các giả định giá và quyền không đổi.

Yêu cầu:

1. Tính báo giá ban đầu của H-40.
2. Nếu E1 được nhận trước, tính báo giá mới và kết quả E2.
3. Nếu E2 được nhận trước, tính báo giá mới và kết quả E1. Khách sau đó xác nhận mới đặt X thành 3 trên bản hiện tại thì trả bao nhiêu?
4. E1 đã thành công nhưng phản hồi mất. Cùng E1 được gửi lại, rồi cùng mã E1 mang nội dung X:4 được gửi tới. Phân biệt hai kết quả.

<details>
<summary>Phần tự đối chiếu bài 1</summary>

1. Ban đầu hàng 600.000đ, đủ M60. Giảm X 36.000đ và Y 24.000đ; X ròng 324.000đ, mỗi X 162.000đ; Y ròng 216.000đ. Tổng phải trả 540.000 + 20.000 = **560.000đ**.
2. E1 nhận trước: X:3/Y:1, hàng 780.000đ, giảm 60.000đ, phí 20.000đ, tổng **740.000đ**. Giảm X 41.538đ, Y 18.462đ; X ròng 498.462đ, Y ròng 221.538đ. E2 dựa v40 bị xung đột, không xóa Y và không làm X về 2.
3. E2 nhận trước: chỉ X:2, hàng 360.000đ không đủ ngưỡng, tổng **380.000đ**. E1 cũ bị xung đột. Nếu khách đọc bản mới rồi xác nhận ý định mới X:3, hàng 540.000đ đủ M60, ròng 480.000đ cộng phí thành **500.000đ**. Hai nhánh độc lập, không cộng giảm của chúng.
4. Gửi lại cùng E1 và cùng nội dung trả kết quả lịch sử, không thêm lượng; có thể kèm bản hiện tại mới hơn. Cùng E1 nhưng đổi X:4 là xung đột nội dung, không sửa kết quả đã có. Nếu E1 ban đầu đã bị từ chối/xung đột, hỏi lại cùng mã cũng không tự biến nó thành một ý định mới được chấp nhận.

</details>

### Bài 2. Đặt hàng cạnh tranh với xóa dòng

Ca độc lập. K-50 v50 chọn P:2 giá 250.000đ/chiếc và Q:1 giá 300.000đ; còn R:1 giá 100.000đ chưa chọn. M80 giảm 80.000đ nếu phần chọn trước mã từ 700.000đ, phân bổ theo tỷ trọng; phí 25.000đ. Chỉ giữ trong luồng chấp nhận, giả định đủ P và chỉ còn một Q.

Điện thoại yêu cầu I50 đặt đúng v50. Máy tính yêu cầu D50 xóa Q trên v50. Chính sách một phần chọn cũ chỉ chuyển một lần; khi chấp nhận đang chưa rõ thì tạm chặn sửa. Sau chấp nhận, giả định đã thu/giao đủ, cho trả Q, bảo lưu giá P và không hoàn phí.

Yêu cầu:

1. Tính báo giá v50 và tiền ròng từng đơn vị.
2. Mô tả kết quả khi D50 được chấp nhận trước I50, rồi khi I50 được chấp nhận trước D50. Không cộng hai nhánh.
3. Hai thiết bị hỏi lại I50 hoặc thiết bị thứ hai tạo mã mới nhưng vẫn nhắm phần chọn v50 đã chuyển. Những gì không được phát sinh thêm? R còn ở đâu?
4. Khách trả Q trên cả hai thiết bị khi một khoản hoàn đang chờ. Tính quyền hoàn và tiền ròng sau một kết quả thành công tới hai lần.

<details>
<summary>Phần tự đối chiếu bài 2</summary>

1. Hàng phần chọn 800.000đ, giảm 80.000đ. P tổng giảm 50.000đ, ròng 450.000đ, mỗi P **225.000đ**. Q giảm 30.000đ, ròng **270.000đ**. Cộng phí 25.000đ thành **745.000đ**. R không góp vào ngưỡng hoặc nhận giảm.
2. D50 nhận trước tạo bản không có Q: P 500.000đ mất M80, cộng phí thành **525.000đ**. I50 dựa v50 không được tự nhận theo giá 745.000đ hay tự tạo đơn P riêng. Nếu I50 nhận trước, O50 giữ/chốt P:2/Q:1, tổng 745.000đ. D50 cũ không hủy Q của O50; nếu khách muốn đổi đơn phải đi theo quy trình của đơn. Khi kết quả I50 chưa rõ, không lặng lẽ chạy D50 sau đó.
3. Hỏi lại I50 cùng nội dung trả một kết quả. Ý định khác mã nhắm chính phần chọn v50 đã chuyển không tạo đơn, giữ, lượt giảm hoặc thu lần hai cho cùng lượng. Sau chuyển, R:1 vẫn là ý định chưa mua trong giỏ, không bị giữ và không bị dọn. Mua thêm cùng P/Q sau này vẫn được phép khi có phần lượng và ý định mới hợp lệ.
4. Q-1 của O50 có quyền hoàn **270.000đ**, không phải 300.000đ giá trước mã hay 220.000đ chênh lệch giữa hai báo giá độc lập. Khoản đang chờ chiếm 270.000đ tương ứng. Cùng hồ sơ gửi lại hoặc hồ sơ khác nhắm cùng đơn vị không tạo quyền mới. Hai thông báo cùng giao dịch thành công chỉ ghi một lần; tiền ròng còn **475.000đ**, bằng P ròng 450.000đ cộng phí 25.000đ. Q trả về cần kiểm nhận trước khi đưa bán.

</details>

### Bài 3. Thiết kế kết quả cho phản hồi cũ và tiền đến sau hết giữ

Ca độc lập. W-60 v60 chọn U:2 giá 200.000đ/chiếc và V:1 giá 300.000đ; mã M70 giảm 70.000đ khi hàng được chọn từ 600.000đ. Phí giao 30.000đ. Chia giảm tỷ trọng, dùng tiền nguyên. Lượt M70 và V đều là nguồn hữu hạn.

I60 được chấp nhận lúc 10:00 theo báo giá Q60, chờ thu đến trước 10:15. Thiết bị thứ nhất mất phản hồi chấp nhận. Máy tính lúc 10:02 vẫn nhìn v60 và muốn đổi U thành 3. Hệ thống sau đó đã có một bản giỏ mới hơn cho phần chưa mua. Xét riêng nhánh chưa thu: đến 10:15 xác minh hết giữ hợp lệ, giải phóng, không tiếp tục; V được khách khác giữ. Lúc 10:17 nhận xác nhận thực thu đủ của I60 và lúc 10:18 nhận lại cùng thông báo. Nghĩa vụ hoàn còn chờ.

Yêu cầu:

1. Tính Q60 và phân bổ ròng theo đơn vị.
2. Viết kết quả cho thao tác đổi U từ bản cũ và lần tra lại I60 sau khi giỏ có bản mới. Không cho hai kết quả ghi đè nhau.
3. Xác định tiền phải đối soát, quyền đối với V và kết quả khi máy tính yêu cầu hoàn lại cùng khoản đang chờ.
4. Đề xuất bốn tiêu chí nghiệm thu cho nhánh này, trong đó có một tiêu chí phân biệt thông báo thu lặp với khoản thu thêm thực sự.

<details>
<summary>Phần tự đối chiếu bài 3</summary>

1. Hàng 700.000đ, giảm 70.000đ. U tổng giảm 40.000đ, ròng 360.000đ, mỗi U **180.000đ**. V ròng **270.000đ**. Q60 là 630.000 + 30.000 = **660.000đ**.
2. Bản v60 đã chuyển phần chọn sang cam kết I60/O60 nên lệnh cũ đổi U không được viết lại O60 hay tự tạo ba U trong đơn. Hệ thống trả trạng thái phần đã chuyển/bản hiện tại và hướng khách xử lý đúng phạm vi. Tra lại I60 cùng nội dung trả kết quả chấp nhận lịch sử cùng trạng thái hiện tại của chính cam kết; không áp lại hoặc đưa giỏ mới về v60. Nếu quyết định từng chưa rõ thì bước đầu là xác minh, không tự khẳng định thất bại.
3. Nhánh đã hết giữ không được lấy lại V thuộc khách khác. Thực thu 660.000đ phải được ghi một lần và, theo giả định không tiếp tục, có nghĩa vụ hoàn **660.000đ**. Thông báo 10:18 của cùng giao dịch không tạo khoản thu mới. Khi hoàn đang chờ, gửi lại trả cùng trạng thái, không tạo thêm 660.000đ; thành công lặp vẫn chỉ hoàn một lần, ròng về 0đ. Nếu đó là một khoản thu thứ hai thật sự có định danh giao dịch khác, phải ghi nhận và đối soát riêng, không xóa nó vì cùng số tiền hoặc cùng đơn.
4. Ví dụ tiêu chí: (a) cùng I60 gửi lại không có đơn/giữ/lượt thứ hai; (b) phản hồi lịch sử không làm bản giỏ hiện tại quay lui; (c) sau hết giữ hợp lệ và thu muộn, V không hồi sinh, một nghĩa vụ hoàn 660.000đ được theo dõi cả khi đang chờ; (d) hai thông báo một giao dịch chỉ tính một thực thu, nhưng hai giao dịch thực thu khác nhau đều được nhận diện và xử lý riêng. Có thể bổ sung tiêu chí về hạn theo thời điểm có thẩm quyền và quyền truy cập khi đổi tài khoản.

</details>

### Bài 4. Thiết kế hai bản có cùng tổng nhưng khác phần mua và hai hồ sơ hoàn

Ca độc lập. T-90 v90 chọn P:2 giá 210.000đ/chiếc và Q:1 giá 280.000đ; R:1 giá 150.000đ chưa chọn. M70 giảm 70.000đ nếu phần chọn trước mã từ 650.000đ; phân bổ tỷ trọng đến từng đơn vị, lấy phần nguyên rồi cấp dư theo số lẻ giảm dần, hòa theo thứ tự P-1/P-2/P-3/Q-1. Phí giao 25.000đ, không nhận giảm. Chưa giữ khi sửa giỏ; lúc chấp nhận có đúng P:3/Q:1 và một lượt M70. Hai thiết bị cùng được quyền truy cập; dùng chính sách phiên bản toàn giỏ.

E-A đặt lượng đích P:3 trên v90 được nhận trước, tạo v91. E-B xóa Q cũng dựa v90 đến sau. Có hai lựa chọn độc lập: (a) khách giữ Q và chấp nhận v91; (b) khách đọc v91 rồi gửi E-B2 xóa Q, tạo v92. Trong nhánh (a), I-90 chấp nhận đúng v91/Q91, thu/giao đủ và chỉ chuyển P:3/Q:1. Sau đó nhận trả Q-1, bảo lưu tiền P và không hoàn phí; RF-Q90 đang chờ, hai nhân viên trên hai thiết bị cùng muốn xử lý lại.

Yêu cầu:

1. Tính báo giá v90 và v91, gồm phần giảm/tiền ròng từng đơn vị; nêu kết quả của E-B.
2. Trong nhánh (b), tính v92 và giải thích vì sao bằng tổng v90 vẫn không được coi là khách đã đồng ý cùng một phần mua.
3. Trong nhánh (a), bàn giao kết quả cho hai mã đặt khác nhau nhắm cùng phần v91 và cho phản hồi E-A đến khi giỏ đã ở bản mới hơn. R còn ở đâu?
4. Tính quyền hoàn Q-1, phần đang chờ, kết quả hồ sơ thứ hai cùng đơn vị và ròng sau hai thông báo thành công của RF-Q90.
5. Viết bốn tiêu chí Given–When–Then cho xung đột sửa, hỏi lại lệnh đã thành công, chuyển phần chọn và hoàn đang chờ; mỗi tiêu chí phải nêu bằng chứng tiền hoặc lượng cụ thể.

<details>
<summary>Phần tự đối chiếu bài 4</summary>

1. v90 có hàng 700.000đ, đủ M70: mỗi P giảm 21.000đ còn 189.000đ; Q giảm 28.000đ còn 252.000đ. Tổng hàng ròng 630.000đ cộng phí thành **655.000đ**. v91 hàng 910.000đ, vẫn giảm 70.000đ: mỗi P nhận 16.154đ giảm, còn **193.846đ**; Q giảm 21.538đ còn **258.462đ**. Ba P giảm 48.462đ cộng Q 21.538đ đúng 70.000đ; ròng 840.000đ cộng phí thành **865.000đ**. E-B dựa v90 bị xung đột, không xóa Q hoặc làm P trở lại 2.
2. v92 chỉ còn P:3, hàng 630.000đ dưới ngưỡng 650.000đ nên mất mã; mỗi P là 210.000đ, cộng phí thành **655.000đ**. Tổng bằng v90 nhưng v90 là P:2/Q:1 có mã, còn v92 là P:3 không mã. Phần giao và quyền hoàn khác nhau; cần khách xác nhận đúng bản mới, không chỉ so một số tổng.
3. I-90 chấp nhận một O-90 P:3/Q:1, giữ P:3/Q:1 và một lượt, dọn đúng phần lượng đã chuyển. Mã đặt khác nhắm cùng phần v91 không tạo đơn/giữ/thu thêm; muốn mua thêm phải có phần lượng mới hợp lệ. R:1 vẫn chưa chọn trong giỏ. Hỏi lại E-A trả kết quả từng tạo v91 và bản hiện tại, không ghi đè bản mới bằng v91 hay sửa O-90.
4. RF-Q90 có quyền **258.462đ**, không lấy 280.000đ trước mã hoặc 252.000đ từ v90. Đang chờ 258.462đ chiếm toàn quyền của Q-1; hồ sơ khác cùng Q-1 không được duyệt thêm phần đã chiếm. Hai xác nhận cùng khoản thành công chỉ ghi một lần; chờ về 0đ, ròng **606.538đ** = P:3 ròng 581.538đ + phí 25.000đ. Q nhận vào kiểm tra, không tự tăng tồn bán.
5. Bộ mẫu: (i) Given E-A đã tạo v91, When E-B/v90 đến, Then Q còn một và tổng 865.000đ, E-B xung đột. (ii) Given E-A thành công nhưng giỏ đã có bản sau, When cùng E-A được hỏi lại, Then kết quả lịch sử là P:3/v91 và không thay lượng hiện tại. (iii) Given phần P:3/Q:1 của v91 đã chuyển O-90, When mã đặt khác nhắm lại, Then không thêm đơn/giữ/lượt và R:1 vẫn chưa mua. (iv) Given RF-Q90 đang chờ 258.462đ, When hồ sơ thứ hai cùng Q-1 hoặc kết quả thành công lặp tới, Then không có quyền hoàn mới và chỉ một ròng 606.538đ sau hoàn. Cách viết khác đạt nếu giữ đủ tiền đề, hành động và đầu ra đo được tương đương.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai thiết bị đã đăng nhập cùng tài khoản vẫn có thể cần trả xung đột khi mỗi bên sửa một dòng khác nhau?
2. Một lệnh đã thành công từ v17, nay được hỏi lại khi giỏ ở v20: nên trả lỗi v17 cũ, trả nội dung v18 hay xử lý thế nào?
3. Hai lần gửi cùng nội dung có luôn là một ý định không? Cùng mã nhưng khác lượng có thể coi là một lần sửa tiếp không?
4. Vì sao tắt ứng dụng, hết hạn giỏ hoặc tác vụ hết hạn chờ thu cũ không đủ để kết luận phải giải phóng hàng của một đơn?
5. Chống lặp theo mã đặt đã đủ ngăn hai thiết bị mua cùng phần chọn cũ chưa, và làm sao vẫn cho khách mua thêm cùng SKU?
6. Vì sao đang hoàn phải chiếm hạn mức, và vì sao sửa giỏ thành A:3 không đổi 360.000đ quyền hoàn B của O-17?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Hai dòng có thể cùng tác động ngưỡng mã, phí, quà và phần chọn. Chính sách toàn giỏ cố ý phân xử trên cùng bản, không ghép hai kết quả tiền độc lập. Nếu chọn hợp nhất theo dòng phải chứng minh phạm vi nào độc lập và vẫn tái tính các phụ thuộc chung.
2. Sau xác minh đúng chủ thể và phạm vi, nhận diện mã/nội dung đã biết, trả kết quả lịch sử của lệnh cùng bản hiện tại. Không áp lại, không báo như một lệnh mới chưa thành công và không buộc màn hình v20 quay về v18.
3. Không: hai lần bấm chủ động có mã khác nhau có thể là hai ý định thật. Ngược lại, cùng mã với lượng khác phải trả xung đột nội dung; không cho viết lại kết quả cũ hoặc ngầm coi đó là lệnh mới.
4. Đây là ba dữ kiện khác nhau. Tắt ứng dụng không xóa kết quả; giỏ hết hiệu lực không xóa đơn; hạn chờ thu cũ không được giải phóng cam kết đã thu trong hạn và chuyển phục vụ. Phải xác minh trạng thái có thẩm quyền và điều kiện giải phóng thực tế.
5. Chưa đủ nếu hai máy cấp hai mã cho cùng lượng cũ. Cần liên kết phần lượng đã chuyển sang cam kết để không chuyển lần nữa. Khách mua thêm bằng lượng/ý định/bản mới hợp lệ, không bị khóa SKU vĩnh viễn.
6. Phần đang xử lý đã chiếm quyền, nếu chỉ trừ khi thành công sẽ cho máy kia cấp lại cùng khoản. B của O-17 dùng phân bổ Q17 đã chốt: 400.000đ trước mã trừ 40.000đ giảm bằng 360.000đ; A:3 của giỏ hoặc Q18 thuộc bản/nhánh khác không thay lịch sử này.

</details>

## Checklist nghiệm thu

- [ ] Nêu chính sách phiên bản toàn giỏ hay theo dòng và chỉ rõ phụ thuộc mã/phí/quà khiến hai sửa có thể xung đột.
- [ ] Tách bản nhập cục bộ, kết quả lệnh, bản hiện tại và báo giá đã đồng ý; không gọi dữ liệu tạm là đã lưu.
- [ ] Kiểm tra cùng mã/cùng nội dung trước khi xử lý như lệnh mới; cùng mã/khác nội dung bị chặn.
- [ ] Kiểm chứng E-P1 và E-L1 cùng v17 theo cả hai thứ tự, không mất lượng A hoặc hồi sinh B đã xóa.
- [ ] Gửi phản hồi v18 sau khi thiết bị đã thấy v20; lịch sử vẫn đúng nhưng nội dung và báo giá không quay lui.
- [ ] Tách lệnh ngoại tuyến chưa gửi khỏi lệnh đã gửi chưa rõ; đổi tài khoản không tiếp tục thao tác của chủ thể cũ.
- [ ] Đối chiếu Q18/Q19: đủ tổng giảm 100.000đ, số tiền đến từng đơn vị và phần dư ổn định, không ghép phân bổ hai bản.
- [ ] Thử sửa cạnh tranh với chốt và hai mã đặt nhắm cùng phần chọn: chỉ chuyển lượng một lần, không xóa C chưa mua.
- [ ] Thử B cuối thuộc người khác và lượng giữ tạm không dùng: không chấp nhận thiếu ngầm hoặc để quyền treo không có cam kết.
- [ ] Phân biệt hạn giỏ/báo giá/giữ chờ thu; thu đúng hạn không bị giải phóng bởi tác vụ cũ hoặc đếm nhu cầu hai lần.
- [ ] Với R-B17, chứng minh 360.000đ đang chờ chiếm quyền, thành công lặp chỉ một hoàn và ròng 570.000đ; hàng trả còn cần kiểm nhận.
- [ ] Với nhánh thực thu muộn không tiếp tục, chứng minh một nghĩa vụ hoàn đủ, không hồi sinh tồn và ròng 0đ sau hoàn thành công.

## Ghi nhớ

Hai thiết bị phải có cùng cách hiểu về kết quả đã được chấp nhận, không nhất thiết luôn có cùng hình ảnh ở mọi thời điểm. Thiết kế đúng bảo vệ ý định của khách, giữ tiền và lượng theo cùng một bản, và để mỗi cam kết có thể đối chiếu dù khách đổi thiết bị, gửi lại yêu cầu hoặc chỉ trả một món.

## Tài liệu tham khảo

Ba nguồn dưới đây cung cấp đối chiếu về điều kiện cập nhật và nhận diện dòng; DT-G17 cùng chính sách phiên bản toàn giỏ, ngưỡng ưu đãi và hoàn tiền của bài là thiết kế nghiệp vụ giả định, không phải lời khẳng định mọi nền tảng áp dụng nguyên xi.

1. [commercetools — General concepts: Optimistic concurrency control](https://docs.commercetools.com/api/general-concepts). Tra cứu cập nhật theo phiên bản kỳ vọng và kết quả khi phiên bản không khớp; tài liệu này dùng trường phiên bản, không dùng ETag/If-Match cho cơ chế đó.
2. [IETF — RFC 9110, HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html). Tra cứu mục 13 về yêu cầu có điều kiện và mục 13.1.1 về If-Match để đối chiếu nguyên tắc tránh ghi đè thay đổi song song; đây là cơ chế giao thức, không tự quyết định chính sách giỏ hoặc quyền hoàn.
3. [Shopify — Ajax Cart API reference](https://shopify.dev/docs/api/ajax/reference/cart). Tra cứu nhận diện dòng khi một biến thể xuất hiện nhiều lần, lượng đích và thay đổi/xóa dòng; lưu ý khóa dòng của nền tảng có thể đổi khi đặc tính đổi, nên phải quy định xử lý tham chiếu cũ thay vì mặc định khóa luôn bền.
