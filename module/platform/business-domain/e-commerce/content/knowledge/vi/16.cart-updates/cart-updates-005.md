# Xác định thứ tự xử lý tăng số lượng, xóa dòng và áp mã cùng lúc

> **Trọng tâm bài học:** Phân xử đúng ý định gộp và các yêu cầu độc lập, rồi tính lượng, mã và tiền trên một tập hàng cuối nhất quán. **Nguyên tắc cốt lõi:** Nhận diện gửi lại trước khi xét phiên bản; thứ tự tính không được tự tạo chấp thuận mới hoặc viết lại phân bổ của đơn đã nhận.

## Mục tiêu học tập

- Phân biệt một gói tăng–xóa–áp mã với ba yêu cầu riêng cùng căn cứ bản cũ, và chỉ ra kết quả được phép chấp nhận.
- Thiết kế thứ tự kiểm tra định danh, nội dung, phiên bản và xung đột để không tăng lượng hay áp mã lặp.
- Tính nền ngưỡng, tập nhận giảm và phần dư đến từng đồng trên tập cuối, không dùng trạng thái trung gian.
- Đặc tả kết quả thiếu hàng, mã không đạt, phản hồi về muộn và sự đồng ý đúng bản mà không tự thay ý định khách.
- Đối chiếu từ bản giỏ sang giữ hàng, thu và hoàn từng đơn vị, kể cả khoản hoàn đang chờ và tiền thu sau hết giữ.

## 1. “Cùng lúc” là xung đột giữa các ý định, không chỉ là ba nút bấm

Khách tăng một dòng từ hai lên ba sản phẩm, xóa một dòng khác và nhập mã giảm giá. Ba thao tác có thể xuất phát từ một màn hình, từ hai tab hoặc từ điện thoại và máy tính. Nếu cửa hàng tính mã trên giỏ cũ, xóa dòng sau khi đã phân bổ giảm hoặc nhận lại thao tác tăng như một lần bấm mới, tổng tiền có thể trông hợp lý nhưng không còn phản ánh điều khách muốn mua.

Bài toán không được giải bằng một khẩu quyết như “luôn tăng trước, xóa sau, áp mã cuối”. Khẩu quyết đó trộn hai loại thứ tự:

- **Thứ tự chấp nhận các ý định độc lập:** quyết định thao tác nào được nhận trên phiên bản giỏ nào, thao tác nào cần khách xem lại, thao tác nào chỉ là gửi lại kết quả đã có.
- **Thứ tự suy ra kết quả bên trong một thay đổi được chấp nhận:** xác định tập hàng cuối, kiểm tra khả năng mua, tính nền giá và điều kiện mã, phân bổ giảm rồi lập báo giá.

Ở loại thứ nhất, không có quyền tự ý sắp lại những yêu cầu khác nhau thành một giao dịch mới. Ở loại thứ hai, không được tính giảm trên một tập hàng trung gian rồi mang kết quả đó sang tập hàng cuối.

**Đầu ra cần đặc tả** là trạng thái có thể quan sát: giỏ gồm những dòng và số lượng nào, phiên bản bao nhiêu, mã được yêu cầu và mã đang có hiệu lực là gì, giảm cho từng đơn vị bao nhiêu, khách cần xác nhận điều gì, đã giữ hàng hay chưa. Người mua, vận hành và người kiểm thử phải đọc được cùng một kết quả.

Phạm vi bài là cập nhật giỏ thương mại điện tử. Chỉ xét thanh toán và giao hàng ở ranh giới làm thay đổi cam kết đơn, số được hoàn hoặc quyền giữ hàng; không coi sửa giỏ là một cách sửa ngầm đơn đã chấp nhận.

## 2. Phân biệt một yêu cầu gộp với nhiều yêu cầu độc lập

### 2.1. Một lần xác nhận có thể chứa nhiều thao tác

Giả sử giao diện có chế độ chỉnh giỏ rồi bấm “Cập nhật”: khách đặt lượng A là 3, bỏ B và chọn mã M100 trong cùng bản thay đổi. Cửa hàng có thể coi đây là **một yêu cầu gộp** nếu đã quy định rõ:

1. Tất cả thao tác dựa trên cùng một phiên bản giỏ.
2. Nội dung chứa đủ định danh dòng, lượng đích và mã khách muốn dùng.
3. Các thay đổi nội dung được chấp nhận hoặc bị từ chối cùng nhau khi có xung đột.
4. Mã được xét trên tập cuối của yêu cầu đó; trạng thái áp mã có thể thành công hoặc không đủ điều kiện theo chính sách đã công bố.
5. Khách nhận một bản kết quả cuối, không phải ba tổng tiền tạm được trình bày như ba cam kết.

Chính sách mục 5 của bài chọn: nội dung giỏ hợp lệ vẫn được cập nhật nếu mã không đạt điều kiện; mã không được đánh dấu đã áp dụng và khách thấy rõ lý do. Như vậy “cùng xử lý một lần” không có nghĩa mọi mong muốn đều được đáp ứng. Phải tách **thành công thay đổi nội dung** khỏi **thành công áp mã**.

Nếu cửa hàng muốn “mã không hợp lệ thì hủy toàn bộ lần sửa”, đó là một hợp đồng khác. Cần ghi riêng và kiểm thử riêng; không để nhân viên hoặc từng màn hình tự chọn cách hiểu.

### 2.2. Ba yêu cầu riêng không tự biến thành một yêu cầu gộp

Nếu mỗi nút tự gửi một yêu cầu, cả ba có thể cùng ghi “dựa trên giỏ v17”. Chúng không tự có quyền đọc kết quả của nhau. Yêu cầu tăng A được chấp nhận trước không làm yêu cầu áp mã cũ mặc nhiên chuyển sang v18.

| Tình huống | Cách hiểu đúng | Không được suy ra |
|---|---|---|
| Một nút xác nhận gửi tăng A, xóa B, áp M100 | Một ý định gộp trên v17 nếu hợp đồng có hỗ trợ | Phải xuất ba đơn hay ba lần giữ |
| Ba yêu cầu riêng đều dựa v17 | Ba ứng viên cạnh tranh cập nhật cùng bản | Có thể tự xếp thành một gói theo đồng hồ máy khách |
| Cùng mã yêu cầu, cùng nội dung gửi lại | Cùng ý định chưa biết kết quả | Thêm một lần tăng lượng |
| Cùng mã yêu cầu nhưng đổi lượng hoặc mã | Xung đột nội dung định danh | Một phần “bổ sung” của yêu cầu trước |
| Yêu cầu mới dựa trên bản mới và khách đã xem thay đổi | Một ý định mới có căn cứ hiện hành | Được bỏ bước kiểm tra phiên bản vì khách vừa bấm |

Trong tài liệu yêu cầu, chữ “cùng lúc” nên được thay bằng một trong những mô tả cụ thể này. Chỉ sau đó mới quyết định thứ tự và kết quả.

## 3. Mỗi thao tác phải có nghĩa rõ trước khi bàn đến thứ tự

### 3.1. Lượng đích khác với chênh lệch lượng

“Đặt lượng A thành 3” là ý định về **lượng đích**. “Thêm 1 A” là ý định về **chênh lệch**. Hai yêu cầu riêng đặt cùng lượng 3 không có nghĩa khách muốn 4. Ngược lại, hai ý định thêm một chiếc thật sự, có định danh riêng, có thể biểu diễn tổng cộng thêm hai chiếc nếu được chấp nhận trên căn cứ phù hợp.

Giả sử A đang có 2:

| Nội dung | Một lần xử lý | Khi đúng yêu cầu ấy gửi lại |
|---|---:|---:|
| SET A = 3 | A thành 3 | A vẫn 3, trả kết quả cũ |
| ADD A + 1 | A thành 3 | A vẫn 3, không thành 4 |
| Hai ADD khác ý định được chấp nhận lần lượt | A thành 4 nếu còn đúng điều kiện | Mỗi ý định chỉ tác động một lần |
| SET A = 3 từ tab cũ sau khi A đã thành 4 | Có xung đột căn cứ cần giải quyết | Không âm thầm làm A từ 4 về 3 |

Dù dùng lượng đích hay chênh lệch, yêu cầu vẫn cần nhận diện việc gửi lại. “Dùng lượng đích nên không cần xử lý lặp” là sai: một yêu cầu cũ có thể quay lại sau khi khách đã sửa sang lượng khác.

### 3.2. Xóa dòng là bỏ ý định ở phạm vi xác định

Xóa B phải nhắm đúng dòng giao dịch, không chỉ nhắm tên sản phẩm. Cùng SKU có thể có hai nhà bán, cấu hình khắc tên khác nhau hoặc một dòng mua và một dòng quà. Xóa dòng B của nhà bán An không được xóa cả B của nhà bán Bình.

Cần quy định xóa dòng có làm xóa cả thành phần phụ thuộc không. Ví dụ bỏ bộ bắt buộc có thể bỏ các thành phần của chính bộ; bỏ hàng mua làm mất điều kiện quà có thể bỏ quyền quà dự kiến. Đây là kết quả phụ thuộc đã công bố, không phải quyền xóa mọi dòng cùng mã.

Trong một gói, nếu vừa yêu cầu SET A = 3 vừa REMOVE A mà không có nghĩa rõ về lựa chọn cuối, bài chọn **từ chối gói vì tự mâu thuẫn**. Không tự phỏng đoán “xóa thắng” hoặc “tăng thắng”. Khách có thể xác nhận lại một ý định cuối rõ ràng.

### 3.3. Áp mã là yêu cầu xét quyền trên một bản giỏ

Phải phân biệt:

- Chuỗi mã khách vừa nhập.
- Kết quả kiểm tra điều kiện, phiên bản chương trình và tập hàng nhận giảm.
- Mã đang có hiệu lực trên báo giá cụ thể.
- Lượt mã đã giữ hoặc đã sử dụng tại mốc chấp nhận đơn.

Nhập đúng chuỗi M100 không đồng nghĩa đang được giảm 100.000đ; có thể thiếu ngưỡng, không thuộc nhóm khách, hết thời gian hoặc không còn lượt. Giỏ có thể giữ một thông báo “mã chưa đủ điều kiện” nhưng không được vừa báo lỗi vừa trừ tiền.

Đối với bài này, một lần áp thất bại không tạo mã hoạt động và không tự kích hoạt khi khách tăng lượng sau đó. Nếu sản phẩm muốn giữ mã ở trạng thái chờ để tự xét lại, phải nêu rõ thời gian, điều kiện tự kích hoạt và cách khách nhận biết. Không trộn chính sách chờ đó vào các ví dụ dưới đây.

## 4. Chọn quy tắc phân xử ở ranh giới chấp nhận giỏ

### 4.1. Không dùng thời gian trên thiết bị làm bằng chứng thao tác đã thắng

Hai tab có thể có đồng hồ lệch nhau. Một yêu cầu được bấm trước có thể tới sau; phản hồi được nhận trước có thể thuộc bản cũ. Vì vậy không nghiệm thu bằng “timestamp nhỏ hơn thì thắng” nếu chưa định nghĩa đó là thời gian do bên nào ghi và tại mốc nào.

Cần một điểm phân xử có thẩm quyền đối với chính giỏ: tại đó yêu cầu được xác định là gửi lại, xung đột, chấp nhận hoặc không thể chấp nhận. Tài liệu nghiệp vụ không bắt buộc một công nghệ thực hiện, nhưng phải có các kết quả sau:

1. Một bản nội dung được chấp nhận dựa trên đúng căn cứ phiên bản.
2. Hai yêu cầu khác nhau không đồng thời ghi đè lên cùng bản rồi mỗi bên cho rằng mình là kết quả cuối.
3. Yêu cầu cũ không được tự áp vào bản mới nếu điều đó có thể làm thay đổi số hàng, ưu đãi hoặc giá khách chưa đồng ý.
4. Một yêu cầu đã có kết quả có thể được tra lại kể cả giỏ hiện đã đổi tiếp.

### 4.2. Chính sách xung đột của bài

Bài chọn chính sách thận trọng: **không tự gộp lại các thay đổi độc lập từ bản cũ**. Một yêu cầu mới trên v17 chỉ được nhận khi căn cứ v17 còn phù hợp. Nếu yêu cầu khác đã tạo v18, yêu cầu cũ nhận kết quả cần xem lại, kèm bản hiện tại hoặc thay đổi đủ để khách hiểu.

Một số thao tác có thể an toàn để chuyển tiếp trong phạm vi hẹp, nhưng phải chứng minh quy tắc đó giữ nguyên ý định. Ví dụ “bỏ chọn dòng C” có thể không ảnh hưởng lượng A, song vẫn làm đổi ngưỡng mã. Không được chỉ vì khác dòng mà kết luận luôn độc lập.

### 4.3. Nhận diện gửi lại trước khi kết luận căn cứ cũ là lỗi

Yêu cầu X đã được chấp nhận từ v17 thành v18. Khách mất phản hồi và gửi X lần nữa khi giỏ hiện đã là v19. Kết quả đúng là trả quyết định đã có của X và cho biết trạng thái hiện tại nếu cần; không chạy lại X, cũng không nói “X chưa từng thành công vì v17 đã cũ”.

Ngược lại, X cùng định danh nhưng nội dung bị đổi từ SET A = 3 sang SET A = 4 phải bị báo xung đột. Định danh không được dùng như một “vé” để thay đổi nội dung sau khi đã chấp nhận.

**Ba câu hỏi phải trả lời theo thứ tự logic:** đây có phải cùng ý định đã xử lý không; căn cứ nội dung có còn phù hợp không; tập kết quả mới có hợp lệ và được khách chấp nhận không. Không thay ba câu hỏi bằng việc nhìn trạng thái spinner trên giao diện.

## 5. Ví dụ hoàn chỉnh: tăng A, xóa B và áp M100

### 5.1. Dữ kiện và chính sách cố định

Đơn vị tiền là đồng. Giỏ G-17 v17 có các dòng đều được chọn mua, cùng nhà bán và cùng phương án giao tiêu chuẩn:

| Dòng | Hàng | Lượng | Giá một đơn vị | Thành tiền trước giảm |
|---|---|---:|---:|---:|
| L-A | A | 2 | 300.000 | 600.000 |
| L-B | B | 1 | 400.000 | 400.000 |
| L-C | C | 1 | 200.000 | 200.000 |
| Tổng | | 4 | | 1.200.000 |

Phí giao cố định 30.000đ trong ca chính; chưa có mã hoạt động. Giá hiện hành chưa đổi. Tồn quan sát ban đầu đủ cho A:3, B:1, C:1; thêm giỏ và sửa giỏ chỉ lưu ý định, **chưa giữ hàng**. Giới hạn mua A là 5 đơn vị; không có combo hoặc quà trong ca chính.

M100 giảm cố định 100.000đ, có những điều kiện đã công bố:

- Nền xét ngưỡng là tổng tiền hàng hợp lệ được chọn, trước M100; tối thiểu 1.000.000đ, không gồm phí giao.
- Chỉ A và B nhận phân bổ giảm; C góp vào ngưỡng nhưng không nhận giảm.
- Tổng giảm không vượt nền hàng được nhận giảm. Chỉ một mã hoạt động; còn lượt và hiệu lực trong toàn bộ ca chính.
- Phân bổ theo tỷ trọng giá trước mã trên từng đơn vị đủ điều kiện. Lấy phần nguyên trước, cấp phần dư một đồng theo phần lẻ giảm dần; hòa thì theo thứ tự định danh đơn vị đã chốt.
- Lượt mã chỉ được cam kết ở bước chấp nhận đơn; sửa giỏ không tự chiếm lượt hay giữ hàng.

Khách xác nhận một gói U-18 dựa v17: **SET L-A = 3; REMOVE L-B; APPLY M100**. Đây là một ý định gộp rõ ràng, không phải ba yêu cầu rời do hệ thống tự nối lại.

### 5.2. Xác định tập hàng cuối trước khi xét mã

Tập cuối được đề nghị là A:3, C:1; không còn B. Tiền hàng 900.000 + 200.000 = 1.100.000đ. Giỏ đạt ngưỡng 1.000.000đ. Tập nhận giảm chỉ có ba đơn vị A, nền 900.000đ, đủ để nhận 100.000đ giảm.

Không được lấy tập sau khi xóa B nhưng trước khi tăng A để kết luận “chỉ còn 800.000đ nên mã mất điều kiện”. Đó không phải tập cuối của U-18. Cũng không được phân bổ một phần M100 vào B rồi giữ lại phần giảm của B sau khi đã xóa B.

| Kết quả U-18 | A | B | C | Toàn giỏ |
|---|---:|---:|---:|---:|
| Lượng cuối | 3 | 0 | 1 | 4 |
| Tiền trước mã | 900.000 | 0 | 200.000 | 1.100.000 |
| Giảm M100 | 100.000 | 0 | 0 | 100.000 |
| Tiền hàng sau mã | 800.000 | 0 | 200.000 | 1.000.000 |
| Phí giao | | | | 30.000 |
| Tổng báo giá | | | | **1.030.000** |

Nếu đủ điều kiện nội dung và căn cứ v17, giỏ chuyển sang v18 một lần. Kết quả phải cho biết A:3, B đã xóa, C:1, M100 đang áp trên báo giá mới, tổng 1.030.000đ và chưa giữ hàng. Không được chỉ trả mỗi tổng mà bỏ trạng thái mã hay số lượng.

### 5.3. Phân bổ đến đơn vị để chuẩn bị quyền hoàn

Mỗi A có tỷ trọng bằng nhau. 100.000 / 3 cho phần nguyên 33.333đ mỗi đơn vị, còn dư 1đ. Chọn thứ tự định danh ổn định A-U1, A-U2, A-U3; A-U1 nhận thêm 1đ giảm:

| Đơn vị | Giá trước M100 | Giảm M100 | Tiền hàng thực trả |
|---|---:|---:|---:|
| A-U1 | 300.000 | 33.334 | 266.666 |
| A-U2 | 300.000 | 33.333 | 266.667 |
| A-U3 | 300.000 | 33.333 | 266.667 |
| C-U1 | 200.000 | 0 | 200.000 |
| Tổng hàng | 1.100.000 | 100.000 | 1.000.000 |

Đổi cách sắp xếp màn hình không được chuyển 1đ giảm giữa các đơn vị của bản đã chấp nhận. Trong giỏ chưa chốt, một thay đổi hợp lệ có thể tạo báo giá mới; khi chuyển sang đơn phải lưu đúng bản phân bổ được đồng ý, không chỉ lưu tên mã và tổng giảm.

### 5.4. Những ảnh trung gian không phải cam kết cuối

Nếu một bộ xử lý nội bộ cần dựng trạng thái tạm để tính, các trạng thái đó không được rò ra như kết quả đã hoàn thành. Khách không nên thấy lần lượt “mã không đủ ngưỡng”, “đã áp mã” rồi “không có B” cho cùng một U-18 đã được định nghĩa là gói cuối.

Một gói có thể cần thời gian xử lý. Khi chưa có quyết định, giao diện nói đang cập nhật và không cho dùng một tổng cũ làm cam kết mới. Nếu xử lý thất bại trước chấp nhận, giữ bản đã chấp nhận trước đó và trả lý do; không để lượng mới đi với giảm cũ.

### 5.5. Sản phẩm bàn giao: quyết định XL-G17 và sổ đầu-cuối

Bộ XL-G17 kết nối gói U-18 với báo giá Q18, ý định đặt I-18, đơn O-18 và đơn vị trả A-U2. Đây là mẫu đầu ra nghiệp vụ để người học giao cho thiết kế và kiểm thử, không phải khẳng định một API có sẵn tự bảo đảm toàn bộ hợp đồng. Áp dụng nguyên dữ kiện mục 5.1–5.4 và chính sách thu, giữ, trả mục 9; không bổ sung thu hồi mã vào ca bảo lưu.

**Bản quyết định giao cho bên thực hiện:** chủ thể được quyền sửa G-17; căn cứ v17; U-18 chứa lượng đích L-A=3, bỏ đúng L-B và yêu cầu M100; nội dung phải được nhận cùng nhau nếu hợp lệ. Kết quả là v18/Q18 có A:3/C:1, nền ngưỡng 1.100.000đ, tập nhận giảm A-U1/U2/U3, giảm 100.000đ, phí 30.000đ và tổng 1.030.000đ. Q18 chưa giữ hàng hay lượt. Nếu mã không đạt nhưng nội dung hợp lệ, vẫn nhận bản nội dung và trả trạng thái mã thất bại; nếu gói tự mâu thuẫn hoặc sai bản căn cứ, không nhận một phần thao tác như thể toàn gói thành công.

Sổ sau đây là **một lịch sử ca chính**, nối sang mục 9. Mốc “nhận trả” là chấp nhận đúng đơn vị; không đồng nhất với lúc nhận tiền hoàn. Ký hiệu H là hoàn thành công, P là nghĩa vụ hoàn đang xử lý; quyền còn có thể cấp không bao gồm phần P đã chiếm.

| Bước | Bản nội dung và quyết định mã | Lượng, giữ và thực hiện | Sổ tiền quan sát được |
|---|---|---|---|
| CS00 — khách xem v17 | A:2/B:1/C:1, chưa mã | Chưa giữ; tồn quan sát đủ A:3/B:1/C:1 | Tiền hàng 1.200.000đ, phí 30.000đ; chưa thu |
| CS01 — nhận U-18 | Một v18/Q18, A:3/C:1, M100 hợp lệ trên tập cuối | B bị xóa; chưa giữ A/C, chưa chiếm lượt mã | Tổng 1.030.000đ, phân bổ A 266.666/266.667/266.667 và C 200.000đ |
| CS02 — gửi lại U-18 | Tra cùng quyết định, không viết lại v18 dù bản hiện tại có thể đổi tiếp | Không thêm A, không thêm giữ/lượt | Không phát sinh thu hoặc chênh lệch tiền mới |
| CS03 — 09:00 nhận I-18 | Q18 được khách đồng ý, còn đủ hàng và lượt; một O-18 | Giữ A:3/C:1 cùng một lượt M100 đến hạn chờ thu 09:15; B không giữ | Nghĩa vụ thu 1.030.000đ, chưa phải đã thu |
| CS04 — 09:05 thu đủ, rồi giao đủ | O-18 giữ nguyên bản chốt | Không giải phóng vì lịch cũ 09:15; khi xuất chuyển nghĩa vụ đúng một lần | Thu 1.030.000đ; H=0đ, P=0đ |
| CS05 — chấp nhận R18-U2 | Dùng phân bổ lịch sử, bảo lưu A-U1/A-U3/C và không hoàn phí | Nhận A-U2 vào kiểm tra, không tự tăng lượng bán được | Cấp đúng 266.667đ cho A-U2; gửi RF18-U2, H=0đ, P=266.667đ |
| CS06 — RF18-U2 thành công, kết quả tới lại | Một quyết định hoàn của R18-U2; không xét mã trên giỏ hiện tại | Kho xử lý A-U2 theo kiểm nhận riêng; không thêm giữ vì kết quả hoàn | H=266.667đ, P=0đ một lần; ròng 763.333đ |

Tại CS05, số tiền đã thực giữ vẫn 1.030.000đ vì chưa có hoàn thành công, nhưng không còn quyền cấp thêm 266.667đ cho chính A-U2. Tại CS06, 763.333đ = 266.666 + 266.667 + 200.000 + 30.000, khớp các đơn vị giữ lại và phí. Phải thể hiện được cả hai sự thật này thay vì dùng duy nhất nhãn “đã hoàn”.

**Nhánh ngoại lệ độc lập trước CS03:** nếu một A cuối đã thuộc giao dịch khác, Q18 chưa thể được nhận đúng lượng. Đề nghị A:2/C:1 có nền 800.000đ, M100 không đạt và tổng 830.000đ; đây là bản mới cần đồng ý, không phải kết quả thành công nguyên vẹn của I-18. Nếu I-18 đã nhận nhưng hết giữ hợp lệ trước khi thu, áp nhánh tiền muộn mục 9.4: không tiếp tục khi thiếu hàng, thực nhận 1.030.000đ tạo một nghĩa vụ hoàn toàn bộ; không cộng khoản đó vào CS04–CS06.

### 5.6. Vì sao chọn cách thiết kế này?

1. **Gắn ý định với nội dung và căn cứ:** U-18 cùng nội dung phải tra được dù v17 không còn hiện hành. Nếu chỉ khóa bằng phiên bản, lần gửi lại sẽ bị báo lỗi như chưa từng thành công, thúc khách mở ý định mới và nhân thao tác.
2. **Chốt tập cuối trước điều kiện mã:** gói có ba thao tác nhưng chỉ một tập được khách xác nhận. M100 phải xét trên 1.100.000đ, không phải ảnh 800.000đ sau xóa; nhờ vậy quy tắc tính không phụ thuộc thứ tự nội bộ vô tình.
3. **Tách bản giỏ khỏi nguồn cam kết:** A:3 và M100 hợp lệ trên Q18 chưa đồng nghĩa giữ được hàng/lượt lúc đặt. Mốc I-18 phải phân xử đủ nguồn; không dùng “giỏ cập nhật thành công” để lấy A của người khác hoặc tự đổi thành A:2.
4. **Lưu phân bổ và quyền đang xử lý theo đơn vị:** A-U1 khác U2 đúng 1đ do phần dư. Dùng bản lịch sử cùng P tránh hoàn 300.000đ theo giá lẻ, chuyển đồng dư khi đổi màn hình hoặc cấp hai lần lúc chưa rõ phản hồi.

### 5.7. Tiêu chí Given–When–Then của bộ XL-G17

Các CS-G1–CS-G8 là ca độc lập hoặc đúng bước được ghi, không cộng tồn/thu của nhánh lỗi vào lịch sử chính.

| Mã | Given — căn cứ | When — hành động | Then — kết quả nghiệm thu |
|---|---|---|---|
| CS-G1 | G-17 v17 và U-18 hợp lệ; đủ điều kiện hiện tại | Nhận gói tăng A, xóa B, áp mã | Một v18 A:3/C:1, M100 giảm 100.000đ trên A, tổng 1.030.000đ; chưa giữ |
| CS-G2 | U-18 đã được nhận; giỏ sau đó có bản mới | Gửi lại U-18 cùng nội dung | Trả quyết định cũ và tình trạng hiện tại thích hợp, không chạy lại hay quay giỏ về v18 |
| CS-G3 | U-18 đã có quyết định A=3 | Cùng định danh gửi A=4 | Báo xung đột nội dung; không đổi lượng và không coi là một lần tăng mới |
| CS-G4 | Ba yêu cầu riêng căn cứ v17; R-TANG đã tạo v18 | R-XOA/R-MA cũ tới sau | Hai yêu cầu cần xem lại; không tự nối thành U-18, không dùng thời gian máy khách để ghi đè |
| CS-G5 | Khách đồng ý Q18, nguồn và lượt đủ; I-18 chưa có kết quả | Nhận I-18 rồi nhận lại cùng yêu cầu | Một O-18; giữ A:3/C:1 và một lượt; không giữ B hoặc nhân đơn |
| CS-G6 | O-18 đã thu/giao đủ, A-U2 đủ điều kiện trả | Chấp nhận R18-U2 và RF18-U2 đang chờ; hồ sơ thứ hai nhắm cùng U2 | Một quyền 266.667đ bị chiếm; H=0đ/P=266.667đ, chưa cấp thêm và chưa ghi đã hoàn |
| CS-G7 | RF18-U2 còn chờ đúng một nghĩa vụ | Xác nhận thành công tới hai lần | H=266.667đ/P=0đ, ròng 763.333đ một lần; không tự cộng kho bán được |
| CS-G8 | Nhánh độc lập đã hết/giải phóng giữ, một A thuộc người khác, không tiếp tục | Thực thu muộn 1.030.000đ và thông báo thu lặp | Ghi thu một lần, một nghĩa vụ hoàn toàn bộ; không tái giữ A hoặc thu thêm theo báo giá mới |

## 6. Chuỗi tính lại bên trong một thay đổi được chấp nhận

Thứ tự sau là quan hệ phụ thuộc nghiệp vụ, không phải yêu cầu viết hệ thống bằng một kiến trúc cụ thể.

### 6.1. Xác định nội dung đề nghị và tập phụ thuộc

Trước hết xác định đúng giỏ, người có quyền sửa, bản căn cứ, định danh yêu cầu và các dòng mục tiêu. Chuẩn hóa lượng đích, đơn vị bán và cấu hình nhưng không xóa khác biệt có ý nghĩa. Kiểm tra gói có tự mâu thuẫn không; chẳng hạn cùng dòng vừa xóa vừa đặt lượng mà không có quy ước cuối rõ ràng.

Sau đó dựng tập cuối theo nội dung đã xác nhận: dòng nào còn, lượng nào được chọn mua, bộ nào còn đủ thành phần, quà nào chỉ là quyền dự kiến. Không đem một dòng đã xóa vào nền mã chỉ vì nó tồn tại lúc bắt đầu.

### 6.2. Kiểm tra khả năng mua và các lớp giá

Giá, bậc giá, hạn mức, quyền khách và khả năng phục vụ phải được đánh giá trên tập cuối phù hợp. Nếu tăng A làm đạt bậc giá mới, phải tính lại tiền A trước khi xét mã theo nền mà chính sách quy định.

Trong ca chính, giá một A vẫn 300.000đ. Ở nhánh khác có bậc giá, tài liệu phải nói ngưỡng M100 dựa giá trước hay sau giảm bậc. Không được áp một mã trên giá bậc cũ rồi chỉ sửa số lượng.

Khi nguồn hiện tại không đủ lượng khách yêu cầu, không âm thầm sửa A:3 thành A:2 và vẫn coi đó là U-18 thành công nguyên vẹn. Có thể lưu lượng mong muốn 3 cùng trạng thái cần xem lại, hoặc từ chối thay đổi theo chính sách. Bài chọn ở giỏ chưa chốt: giữ ý định hợp lệ về lượng, đánh dấu thiếu, **không phát hành báo giá có thể chốt** cho tập thiếu và không ghi mã đang áp dụng thành công trên tập đó. Khách phải chọn phương án mới, rồi toàn bộ phép tính được thực hiện lại.

### 6.3. Xét quyền mã rồi phân bổ và lập tổng

Sau khi có nền tiền đúng:

1. Kiểm tra hiệu lực, đối tượng, ngưỡng và điều kiện loại trừ của mã.
2. Xác định đúng tập nhận giảm, độc lập với tập góp vào ngưỡng nếu chính sách phân biệt.
3. Tính số giảm có trần; phân bổ và xử lý phần dư đến đồng.
4. Tính quà, phí và quyền liên quan theo thứ tự chính sách của chúng. Nếu phí dựa tiền sau mã, không tính phí từ tiền trước mã.
5. Lập tổng cuối và đối chiếu: tổng tiền dòng sau giảm cộng các khoản phí phải bằng tổng được trình bày cho khách.
6. Công bố một kết quả gắn phiên bản, kèm điều kiện cần xác nhận nếu khác bản khách đã đồng ý.

Một vòng phụ thuộc không thể giải bằng cách “chạy lại tới khi ổn”: ví dụ ngưỡng mã dựa phí được miễn nhờ chính mã đó. Cần làm rõ chính sách để có nền xét xác định trước khi triển khai hoặc nghiệm thu. Không tự chọn một nghiệm tiền thấp hơn vì có lợi cho khách, cũng không tự chọn nghiệm tiền cao hơn vì có lợi cho bên bán.

### 6.4. Xác nhận bản nào được dùng đặt hàng

Bản kết quả bao gồm cả tập mua, giá theo dòng, giảm, phí, quyền dự kiến và điều kiện mua; không chỉ có tổng. Hai bản có cùng 1.030.000đ nhưng phân bổ khác nhau có thể tạo quyền hoàn khác nhau. Vì vậy chấp thuận tổng bằng nhau không thay cho chấp thuận đúng bản nội dung.

## 7. Khi ba yêu cầu riêng cùng dựa trên v17

Các ca dưới đây **độc lập với U-18 đã chấp nhận**. Mỗi ca bắt đầu lại từ G-17 v17, A:2/B:1/C:1, chưa có mã. Không cộng lịch sử hoặc tiền của ca này vào ca khác.

### 7.1. Tăng A được chấp nhận trước

R-TANG đặt A = 3 trên v17 được nhận, tạo v18 với A:3/B:1/C:1. Tiền hàng là 1.500.000đ, chưa mã, phí 30.000đ, tổng 1.530.000đ. R-XOA và R-MA vẫn căn cứ v17 phải nhận kết quả cần xem lại, không tự ghi đè lên v18.

Khách xem v18 rồi xác nhận yêu cầu mới xóa B, tạo v19 với A:3/C:1, tổng chưa mã 1.130.000đ. Khách tiếp tục xác nhận áp M100 trên v19, tạo v20 tổng 1.030.000đ. Kết quả cuối trùng số tiền U-18 nhưng có lịch sử chấp thuận khác và ba quyết định độc lập.

Nếu R-TANG gửi lại sau khi giỏ đã là v20, chỉ trả kết quả từng có của R-TANG và thông tin hiện tại thích hợp. Không đặt A về 3 lần nữa, không xóa mã M100 vì bản v18 ban đầu chưa có mã.

### 7.2. Xóa B trước và áp mã quá sớm

R-XOA trên v17 được nhận, tạo v18 A:2/C:1. Tiền hàng 800.000đ, phí 30.000đ, tổng 830.000đ. Khách xem v18 rồi áp M100: thiếu ngưỡng 200.000đ nên mã không hoạt động, không giảm tiền, không giữ lượt.

Sau đó khách xác nhận tăng A thành 3 trên bản hiện hành; tiền hàng lên 1.100.000đ, tổng chưa mã 1.130.000đ. Theo chính sách bài, lần áp M100 thất bại trước đó **không tự sống lại**. Khách phải áp lại hoặc xác nhận đề nghị mã mới; khi hợp lệ tổng mới là 1.030.000đ.

Điều khác biệt không phải lỗi tính toán. Trong chuỗi này, hành động áp mã đã được quyết định trên tập 800.000đ. U-18 thì yêu cầu áp mã trên tập cuối 1.100.000đ. Không được tuyên bố hai chuỗi luôn tương đương nếu hợp đồng về ý định khác nhau.

### 7.3. Áp mã trước rồi xóa B nhưng không tăng A

Một nhánh riêng: áp M100 trên giỏ gốc v17 được nhận. Nền 1.200.000đ đạt ngưỡng; A nhận 60.000đ giảm, B nhận 40.000đ, C nhận 0. Tổng là 1.130.000đ.

Khách sau đó xóa B trên bản hiện hành nhưng chưa tăng A. Nền còn 800.000đ, mã mất điều kiện. Phải bỏ cả 100.000đ giảm khỏi báo giá mới, không chỉ bỏ 40.000đ của B. Giỏ A:2/C:1 có tiền hàng 800.000đ, phí 30.000đ, tổng 830.000đ.

Khoảng chênh 300.000đ giữa hai báo giá không phải “giá B sau giảm”: B từng có tiền ròng 360.000đ, nhưng xóa B còn làm mất 60.000đ giảm trên A. Đây là sửa giỏ chưa chốt, **không phải hoàn một B của đơn đã thu**.

## 8. Những xung đột phải trả kết quả rõ thay vì tự sắp thứ tự

### 8.1. Tăng và xóa cùng một dòng

Trong một gói U-X, SET L-A = 3 và REMOVE L-A không có lựa chọn cuối rõ ràng. Kết quả theo hợp đồng bài: từ chối gói, chỉ ra dòng L-A mâu thuẫn; giỏ đã chấp nhận không đổi. Không áp M100 một mình rồi thông báo cả gói đã thành công.

Nếu là hai yêu cầu độc lập, yêu cầu nào được nhận trước tạo bản mới; yêu cầu còn lại từ bản cũ cần xem lại. Xóa không có ưu tiên tuyệt đối chỉ vì hậu quả của nó làm dòng biến mất.

### 8.2. Dòng mục tiêu đã đổi hoặc đã bị gộp

Yêu cầu xóa trỏ L-A cũ trong khi một thay đổi khác đã thay cấu hình hay hợp nhất dòng. Cần giải thích đúng đối tượng hiện tại, không lấy SKU để xóa mọi dòng mới. Thông tin liên kết từ dòng cũ có thể giúp khách nhận diện, nhưng không cho phép tự mở rộng phạm vi xóa.

Tương tự, “tăng thêm một” ở dòng quà không được biến quà thành hàng mua hoặc tạo thêm quyền quà. Cần biết vai trò dòng và giới hạn thao tác trước khi tính lại mã.

### 8.3. Mã đổi trong lúc sửa lượng

Nếu có M50 đang hoạt động và khách gửi yêu cầu áp M100 từ bản cũ, không để hai mã cùng có hiệu lực chỉ vì hai phản hồi về khác thời điểm. Bản kết quả phải xác định mã cuối, điều kiện loại trừ và phần giảm của từng dòng.

Nếu M100 thất bại, cần quy định giữ M50 hay bỏ M50. Không mặc định một cách chung cho mọi cửa hàng. Ca chính chưa có mã nên không cần giả định này; ở biến thể phải công bố trước khi tính.

### 8.4. Giá hoặc lượt mã thay đổi sau khi đã dựng báo giá

Một báo giá 1.030.000đ còn trên màn hình không đảm bảo cửa hàng vẫn có đủ hàng hoặc lượt M100 lúc nhận đơn. Nếu phải tái kiểm tra, trả thay đổi có căn cứ và xin xác nhận cần thiết; không thu 1.130.000đ khi khách chỉ đồng ý 1.030.000đ.

Nếu có chính sách bảo lưu giá hoặc mã trong một khoảng thời gian, phải lưu phạm vi, thời hạn và điều kiện của bảo lưu. Chữ “đang áp mã” trên giỏ không tự tạo quyền bảo lưu vô điều kiện.

## 9. Từ giỏ cuối sang đơn: giữ đúng một lần, hoàn đúng phần đã trả

### 9.1. Sửa giỏ không phải giữ hàng

Ở ca chính U-18, v18 có A:3/C:1 và báo giá 1.030.000đ. Khách xác nhận đặt với ý định I-18. Đến mốc chấp nhận, cửa hàng cần kiểm tra và cam kết đủ A:3, C:1 cùng một lượt M100 theo chính sách; không giữ B vì B đã bị xóa.

Nếu một khách khác đã lấy một A làm chỉ còn A:2, không được nhận đơn A:3 rồi “bổ sung sau” như thể khách đã đồng ý. Có thể đề nghị A:2/C:1, nhưng nền mới là 800.000đ, M100 không đạt, tổng 830.000đ; khách phải xem lại cả lượng lẫn quyền giảm. Không lấy 1.030.000 trừ riêng tiền một A vì mã và tập mua đã thay đổi.

Nếu đủ nguồn, một I-18 tạo một đơn O-18 và một cam kết lượng. Mất phản hồi rồi gửi I-18 lại không tạo O-19, không giữ thêm A:3/C:1, không tiêu lượt M100 lần hai. Khi một kết quả chưa rõ, phải tra chính I-18 thay vì giả định thất bại rồi mở ý định mới.

### 9.2. Chấp nhận, thu và giao là các mốc khác nhau

Giả định O-18 được chấp nhận 09:00, hạn chờ thu và giữ là 09:15; thu đủ 1.030.000đ lúc 09:05, sau đó giao đủ. Kết quả thu đến lặp chỉ ghi một lần. Đến 09:15 không được giải phóng lượng vẫn đang phục vụ đơn đã thu đủ chỉ vì một lịch chờ thu cũ chưa được cập nhật.

Khi xuất A:3/C:1, lượng giữ tương ứng được chuyển hoặc giảm theo nghiệp vụ, không vừa giảm tồn vật lý vừa giữ nguyên một nghĩa vụ trừ khả dụng khác cho cùng số hàng. Tài liệu kiểm thử phải đối chiếu vật lý, giữ và lượng đã cam kết riêng, không dùng một nhãn “đã thanh toán” để suy ra tất cả.

### 9.3. Một lần trả không chạy lại thứ tự sửa giỏ

Giả định chính sách đổi trả của ca chính bảo lưu giá các món giữ, không thu hồi mã và không hoàn phí giao khi chỉ trả một món. Khách được chấp nhận trả A-U2 sau khi giao đủ. Theo bản phân bổ mục 5, quyền hoàn là **266.667đ**, không phải giá lẻ 300.000đ và không phải chênh lệch khi giảm A từ 3 về 2 trên giỏ hiện tại.

| Đối chiếu sau hoàn A-U2 thành công | Số tiền |
|---|---:|
| Đã thu thành công | 1.030.000 |
| Hoàn một lần cho A-U2 | 266.667 |
| Tiền ròng còn giữ | **763.333** |
| A-U1 còn giữ | 266.666 |
| A-U3 còn giữ | 266.667 |
| C-U1 còn giữ | 200.000 |
| Phí giao không hoàn theo giả định | 30.000 |
| Tổng phần còn giữ và phí | **763.333** |

Khi khoản hoàn đang chờ, 266.667đ phải được giữ chỗ trong quyền hoàn để một nhân viên khác không duyệt lại cùng đơn vị. Cùng hồ sơ gửi lại hoặc cùng thông báo thành công đến hai lần không tăng tổng hoàn. A-U2 nhận về khu kiểm tra không tự trở thành hàng bán được; quyết định tiền và quyết định khả dụng kho độc lập.

### 9.4. Nhánh tiền muộn sau khi hết giữ

Nhánh này thay cho lịch sử thu/giao thành công ở trên, không cộng tiếp. Giả sử đến 09:15 O-18 chưa thu, việc hết hạn đã được xác nhận và A:3/C:1 đã giải phóng; một A sau đó được cam kết cho khách khác. 09:20 thực nhận 1.030.000đ cho giao dịch cũ.

Chính sách nhánh chọn không tiếp tục đơn khi thiếu lượng đã hứa và không có chấp thuận thay thế. Phải ghi đúng khoản thực nhận và nghĩa vụ hoàn toàn bộ 1.030.000đ; không tự giữ lại A từ đơn khác, không phục hồi bản giỏ rồi tự áp mã mới. Thông báo thu lặp không sinh tiền thu hay nghĩa vụ hoàn thứ hai. Chỉ báo đã hoàn khi có kết quả hoàn thành công, không khi mới tạo yêu cầu.

## 10. Dữ liệu và sơ đồ để bàn giao thứ tự xử lý

### 10.1. Bộ dữ kiện tối thiểu của một quyết định

| Nhóm | Dữ liệu cần giữ | Câu hỏi đối soát |
|---|---|---|
| Ý định | Mã yêu cầu, nội dung đã xác nhận, giỏ và người có quyền sửa | Đây là ý định mới hay gửi lại? |
| Căn cứ | Phiên bản giỏ đầu vào, bản báo giá khách nhìn thấy | Yêu cầu có dựa trên trạng thái đã đổi không? |
| Phạm vi thao tác | Định danh dòng, lượng đích hoặc chênh lệch, xóa dòng nào | Có xóa/tăng nhầm dòng cùng SKU không? |
| Kết quả nội dung | Bản cuối, dòng còn/xóa, lượng chọn và lý do bị chặn | Khách thực sự muốn mua gì sau thay đổi? |
| Quyền mã | Mã được yêu cầu, mã có hiệu lực, bản chương trình, nền xét, lý do từ chối | Vì sao giảm hoặc không giảm? |
| Sổ tiền | Giá từng đơn vị, từng lớp giảm, phần dư, phí và tổng | Tổng dòng có khớp tổng giỏ, quyền hoàn không? |
| Cam kết | Chưa giữ, đã giữ, nguồn và hạn, liên kết I-18/O-18 | Có nhân hàng hoặc lượt bởi gửi lại không? |
| Theo sau | Thu thực nhận, hồ sơ trả, hoàn chờ/thành công và đơn vị trả | Có xử lý trùng hoặc vượt quyền còn lại không? |

Không cần đọc hay lưu thừa dữ liệu nhạy cảm để giải quyết việc này. Tập kiểm thử có thể dùng mã khách giả và dữ kiện định danh cần thiết; không dùng dữ liệu người mua thật nếu không có lý do nghiệp vụ.

### 10.2. Sơ đồ quyết định ở mức nghiệp vụ

```mermaid
flowchart TD
    A["Nhận yêu cầu sửa giỏ"] --> B{"Đã có cùng định danh?"}
    B -->|"Cùng nội dung"| C["Trả quyết định đã có; không áp lại"]
    B -->|"Khác nội dung"| D["Báo xung đột định danh"]
    B -->|"Chưa có"| E{"Đúng phạm vi và bản căn cứ?"}
    E -->|"Không"| F["Giữ bản đã chấp nhận; yêu cầu xem lại"]
    E -->|"Có"| G{"Gói có ý định cuối rõ ràng?"}
    G -->|"Không"| F
    G -->|"Có"| H["Dựng tập cuối và quan hệ phụ thuộc"]
    H --> I["Kiểm tra khả năng mua; tính giá trên tập cuối"]
    I --> J["Xét mã, phân bổ giảm, tính phí và tổng"]
    J --> K["Công bố một bản kết quả và điều cần xác nhận"]
    K --> L["Đặt hàng là bước riêng: kiểm tra và giữ đủ một lần"]
```

Nếu khả năng mua hoặc dữ kiện giá chưa xác định, kết quả tại K phải nói đang cần xem lại, không phải một tổng có thể đem chốt ngay. Sơ đồ không thay cho các điều kiện ngưỡng, trạng thái mã và tiền hoàn cụ thể trong bảng nghiệm thu.

### 10.3. Giao diện phải chống kết quả về sai thứ tự

Nếu phản hồi U-18 về sau phản hồi của một thay đổi mới đã được nhận, giao diện không quay về bản cũ. Có thể hiển thị U-18 từng thành công và đồng thời tải trạng thái hiện tại. Không được xóa thông báo xung đột bằng cách lấy tổng nhỏ nhất trong các phản hồi.

Nút đặt hàng phải gắn bản khách đã xem và đồng ý, không lấy lượng từ phản hồi mới nhưng tổng từ phản hồi cũ. Trong lúc cập nhật chưa rõ kết quả, nên cho khách biết đang xử lý hoặc cần kiểm tra; không khuyến khích họ tạo mã yêu cầu mới để “thử lại cho chắc”.

## 11. Ma trận tiêu chí nghiệm thu theo kết quả quan sát được

Mỗi dòng dưới đây là ca độc lập nếu không nêu tiếp nối. Dùng dữ kiện mục 5; tồn và lượt đủ trừ nơi có thay đổi rõ. “Không đổi” nghĩa bản nội dung đã chấp nhận không bị thao tác ấy viết lại.

| Mã | Dữ kiện và hành động | Kết quả phải quan sát |
|---|---|---|
| AC01 | U-18 gộp SET A=3, REMOVE B, APPLY M100 trên v17 | Một v18 A:3/C:1; giảm 100.000đ; tổng 1.030.000đ; chưa giữ hàng |
| AC02 | Cũng U-18 nhưng bộ xử lý nội bộ dựng tạm trạng thái xóa B trước | Không loại M100 theo nền tạm 800.000đ; kết quả cuối vẫn AC01 |
| AC03 | Phân bổ M100 của v18 tới đơn vị | A-U1 giảm 33.334đ; U2/U3 giảm 33.333đ; C không giảm; tổng giảm đúng 100.000đ |
| AC04 | U-18 đã thành công nhưng trình duyệt mất kết quả và gửi lại | Một v18; A vẫn 3; không thêm phiên bản hoặc giữ/lượt do cùng ý định |
| AC05 | Cùng định danh U-18 đổi nội dung thành A=4 | Báo xung đột; không sửa thành 4 và không ghi đè quyết định U-18 |
| AC06 | Giỏ đã đổi tiếp, U-18 cũ gửi lại cùng nội dung | Tra được quyết định U-18; không áp lại và không quay giỏ về v18 |
| AC07 | R-TANG nhận v17; R-XOA và R-MA riêng vẫn căn cứ v17 | R-TANG tạo v18; hai yêu cầu còn lại cần xem lại, không tự nối thành một gói |
| AC08 | Trong một gói vừa SET L-A=3 vừa REMOVE L-A không có nghĩa cuối | Từ chối gói; nêu L-A mâu thuẫn; không áp riêng mã như thể cả gói thành công |
| AC09 | Xóa B trước, giỏ A:2/C:1; sau đó áp M100 trên bản hiện hành | Nền 800.000đ; thiếu ngưỡng 200.000đ; không mã hoạt động, tổng 830.000đ |
| AC10 | Sau AC09 tăng A thành 3 nhưng không yêu cầu áp mã mới | Nền 1.100.000đ, chưa mã, tổng 1.130.000đ; lần áp thất bại không tự sống lại |
| AC11 | Khách áp lại M100 hợp lệ trên bản sau AC10 | Giảm 100.000đ vào ba A; tổng 1.030.000đ, nêu rõ mã hoạt động |
| AC12 | Nhánh áp M100 trên giỏ gốc rồi xóa B, không tăng A | Bỏ cả giảm trên A/B; A:2/C:1 tổng 830.000đ; không giữ 60.000đ giảm A |
| AC13 | Dòng B bị xóa có SKU trùng dòng của nhà bán khác | Chỉ xóa đúng định danh được yêu cầu; không mở rộng sang dòng khác |
| AC14 | Tăng A=3 nhưng hiện chỉ mua được A:2 trước chốt | Lưu/hiện lượng mong muốn và thiếu rõ; không tự nhận A:2 là chấp thuận A:3; chưa phát hành báo giá chốt cho tập thiếu |
| AC15 | Hai ý định mới thật sự ADD A+1 lần lượt được xác nhận trên căn cứ phù hợp | A:2 thành 3 rồi 4 nếu điều kiện đủ; gửi lại từng ý định không tăng thêm |
| AC16 | Tab cũ gửi SET A=3 sau khi bản mới đã A=4 | Báo xung đột căn cứ cần xem lại; không làm A giảm về 3 ngầm định |
| AC17 | Hai phản hồi về đảo thứ tự sau hai thay đổi đã quyết định | Màn hình giữ bản hiện tại; không ghép lượng mới với tiền cũ |
| AC18 | I-18 đặt v18 gặp người khác giữ A cuối làm chỉ còn A:2 | Không cam kết A:3; nếu đề nghị A:2/C:1 phải xét lại mã và xin đồng ý tổng 830.000đ |
| AC19 | I-18 đủ nguồn, chấp nhận rồi gửi lại khi chưa biết kết quả | Một O-18, giữ A:3/C:1 và lượt M100 một lần; không giữ B |
| AC20 | O-18 thu đủ 09:05; tới hạn chờ thu cũ 09:15 | Không giải phóng cam kết phục vụ đơn chỉ vì lịch cũ; không ghi thu thêm khi thông báo lặp |
| AC21 | Ca thu/giao đủ, chấp nhận trả A-U2 theo chính sách bảo lưu | Quyền hoàn 266.667đ; không tái xét ngưỡng như sửa giỏ, không hoàn 300.000đ |
| AC22 | Khoản AC21 đang chờ; cùng hồ sơ hoặc hồ sơ khác xin lại cùng U2 | Một quyền bị chiếm 266.667đ; không duyệt thêm cùng đơn vị |
| AC23 | Hoàn AC21 thành công, thông báo thành công gửi hai lần | Tổng hoàn 266.667đ; ròng 763.333đ; hàng nhận vào kiểm tra, chưa tự tăng khả dụng |
| AC24 | Nhánh hết giữ đã giải phóng, thiếu A; nhận muộn 1.030.000đ, không tiếp tục đơn | Ghi thực nhận và một nghĩa vụ hoàn toàn bộ; không lấy hàng của đơn khác; chỉ ghi hoàn xong theo kết quả thực tế |

Bằng chứng nghiệm thu nên gồm phiên bản đầu/cuối, dòng và lượng, kết quả mã, tổng, liên kết ý định và thay đổi giữ/thu/hoàn nếu có. Chỉ ảnh một màn hình tổng tiền không chứng minh được không nhân thao tác hoặc không làm mất dòng khác.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả có thể thấy | Cách sửa trong yêu cầu |
|---|---|---|
| Quy định cứng “tăng, xóa, mã” cho mọi yêu cầu độc lập | Tự tạo một gói khách chưa xác nhận; áp mã trên bản khác căn cứ | Tách thứ tự phân xử ý định khỏi chuỗi tính trên tập cuối |
| Lấy thời gian bấm trên thiết bị làm thứ tự tuyệt đối | Tab cũ thắng bản mới, đồng hồ lệch làm đổi tiền | Chỉ rõ mốc quyết định có thẩm quyền và kiểm tra bản căn cứ |
| Coi lần gửi lại ADD là lần bấm mới | A:3 thành A:4, vượt lượng khách muốn mua | Nhận diện ý định/nội dung trước khi áp thay đổi |
| Thấy bản cũ là báo lỗi ngay cả khi yêu cầu từng thành công | Khách tưởng chưa thành công và tạo ý định mới trùng | Tra quyết định cũ trước, không áp lại, giải thích bản hiện tại |
| Tự chọn “xóa thắng” khi một gói tăng/xóa cùng dòng | Làm mất hàng trái ý định không rõ của khách | Đặt quy tắc chuẩn hóa hoặc từ chối mâu thuẫn để xác nhận lại |
| Xét M100 sau bước xóa B nhưng trước tăng A của cùng gói | Loại mã sai dù tập cuối đạt 1.100.000đ | Dựng tập cuối trước khi xét nền và phân bổ |
| Giữ phần giảm đã phân cho dòng bị xóa | Tổng con lệch tổng mã, có thể âm hoặc giảm quá mức | Phân bổ lại toàn bộ quyền trên tập nhận giảm cuối |
| Đồng nhất tập góp ngưỡng với tập nhận giảm | Cho C nhận giảm sai hoặc loại C khỏi nền ngưỡng sai | Định nghĩa hai tập độc lập bằng điều kiện cụ thể |
| Tự kích hoạt mã từng bị từ chối mà không có chính sách chờ | Tổng và quyền giảm đổi khi khách không yêu cầu | Nêu rõ quy tắc giữ mã chờ; ca không có chờ thì phải áp lại |
| Âm thầm giảm A:3 thành A:2 khi thiếu tồn | Khách nhận sai lượng, mã/ngưỡng có thể sai theo | Giữ ý định và báo thiếu hoặc xin xác nhận phương án mới |
| Coi cập nhật giỏ thành công là đã giữ hàng hoặc lượt | Hai khách cùng tin mình sở hữu món cuối | Tách báo giá dự kiến khỏi mốc cam kết đủ nguồn |
| Ghép số lượng của phản hồi mới với tổng của phản hồi cũ | Khách đặt một bản chưa từng được tính nhất quán | Hiển thị và xác nhận theo một bản kết quả đầy đủ |
| Dùng chênh lệch sửa giỏ để hoàn hàng sau giao | Hoàn theo ngưỡng hiện tại thay vì tiền đã chốt | Dùng đơn vị và phân bổ lịch sử của đơn; công bố chính sách thu hồi nếu có |
| Cho hoàn chờ không chiếm quyền hoàn hoặc nhận trả tự tăng tồn bán | Hoàn trùng cùng đơn vị, bán lại hàng chưa kiểm tra | Theo dõi nghĩa vụ đang chờ và kiểm nhận kho riêng với tiền |

## Bài thực hành

### Bài 1. Một gói thay đổi với ngưỡng và tập nhận khác nhau

Ca độc lập. Giỏ V-21 có X:2, giá 250.000đ/đơn vị; Y:1, giá 300.000đ; Z:1, giá 150.000đ. Tất cả được chọn, đủ hàng, chưa có mã, phí 20.000đ. M75 giảm 75.000đ khi nền hàng cuối trước mã đạt 900.000đ; X/Y/Z đều góp vào ngưỡng nhưng chỉ X nhận giảm. Một gói đặt X thành 3, xóa Y và áp M75. Lấy phần dư theo thứ tự X-U1, U2, U3.

Yêu cầu:

1. Xác định tập cuối, nền ngưỡng, mã có hiệu lực và tổng báo giá.
2. Phân bổ M75 tới từng X; giải thích vì sao không được xét mã sau xóa Y nhưng trước tăng X.
3. Nêu kết quả khi cùng gói gửi lại và khi cùng định danh đổi lượng X thành 4.
4. Sau thu/giao đủ, chính sách bảo lưu giá và không hoàn phí; khách được nhận trả X-U3. Tính tiền hoàn và ròng còn lại, nêu trạng thái khi hoàn đang chờ.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Tập cuối X:3/Z:1; nền 750.000 + 150.000 = 900.000đ, vừa đạt ngưỡng. M75 hoạt động, tiền hàng sau mã 825.000đ; cộng phí 20.000đ thành **845.000đ**.
2. Chỉ X nhận giảm, mỗi X nhận 25.000đ, trả 225.000đ. Trạng thái sau xóa Y trước tăng X chỉ có 650.000đ là trạng thái trung gian, không phải tập cuối của gói; dùng nó sẽ loại mã sai.
3. Cùng định danh/nội dung trả quyết định cũ, không tăng thêm. Đổi lượng dưới cùng định danh là xung đột nội dung, không trở thành một lần tăng mới.
4. Hoàn X-U3 **225.000đ** một lần; ròng 845.000 − 225.000 = **620.000đ**, khớp hai X còn giữ 450.000 + Z 150.000 + phí 20.000. Khi đang chờ, quyền 225.000đ đã bị chiếm; chưa gọi là hoàn thành công và không cấp lại cho cùng đơn vị.

</details>

### Bài 2. Ba yêu cầu trên bản cũ và mã không tự sống lại

Ca độc lập. Giỏ V-35 v5 có P:2 × 200.000đ, Q:1 × 300.000đ, phí 15.000đ. K60 giảm 60.000đ nếu nền hàng trước mã từ 700.000đ; P và Q đều nhận phân bổ theo tiền trước mã. Chưa có mã. Ba yêu cầu riêng đều căn cứ v5: A đặt P=3, B xóa Q, C áp K60. Chính sách xung đột giống bài học; mã áp thất bại không được lưu chờ tự kích hoạt.

Yêu cầu:

1. Nếu B được chấp nhận trước, nêu bản kết quả và cách xử lý A/C cũ.
2. Khách xem bản sau B rồi áp K60; sau đó xác nhận P=4. Tính hai tổng liên tiếp và giải thích có tự được giảm không.
3. Khi khách áp lại K60 hợp lệ sau P=4, tính giảm mỗi P và tổng; nếu trả một P sau thu/giao đủ theo chính sách bảo lưu thì hoàn bao nhiêu?
4. Trong nhánh độc lập, A được nhận trước, khách sau đó xóa Q trên bản mới. Tính nền sau xóa và nói C cũ có thể được coi là áp mã mới hay không.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. B tạo bản mới chỉ còn P:2, tiền hàng 400.000đ, tổng **415.000đ**. A/C vẫn căn cứ v5 phải xem lại; không tự nối vào bản mới.
2. Áp K60 trên nền 400.000đ thiếu 300.000đ nên thất bại, tổng vẫn 415.000đ. Khi P=4 được nhận, nền 800.000đ, chưa mã, tổng **815.000đ**. Không tự giảm vì lần thất bại không có hợp đồng lưu chờ.
3. Áp lại hợp lệ giảm 60.000đ, chia bốn P mỗi chiếc 15.000đ; tiền ròng một P 185.000đ. Tổng **755.000đ** gồm hàng 740.000 + phí 15.000; trả một P hoàn **185.000đ**, ròng 570.000đ. Không dùng K60 hiện tại để tính lại giá lịch sử khi hoàn.
4. A trước tạo P:3/Q:1; xóa Q hợp lệ sau đó còn nền P 600.000đ, chưa đạt K60, tổng **615.000đ** nếu chưa mã. C cũ không phải chấp thuận mới trên bản hiện tại; phải xử lý căn cứ và ý định rõ ràng, không tự đổi phiên bản giúp khách.

</details>

### Bài 3. Đặc tả gói có phần dư, món cuối và hoàn đang chờ

Ca độc lập. Giỏ V-90 v12 có R:2 × 190.000đ, S:1 × 230.000đ, T:1 × 180.000đ, tất cả chọn mua; chưa mã, phí 25.000đ. U100 giảm 100.000đ nếu nền hàng cuối trước mã đạt 750.000đ. R và T góp ngưỡng và cùng nhận giảm; S cũng góp ngưỡng nhưng không nhận giảm. Khách gửi gói G90 đặt R=3, xóa S, áp U100. Giá không đổi, giới hạn lượng đủ. Trước mốc đặt, báo cáo khả dụng R:3/T:1; thêm giỏ không giữ. Đơn vị có thứ tự R1, R2, R3, T1; phân bổ theo tỷ trọng tiền trước mã, phần nguyên rồi phần dư theo số lẻ giảm dần, hòa theo thứ tự đó.

Ca chính được chấp nhận, thu và giao đủ; bảo lưu giá khi trả và không hoàn phí. Sau đó nhận trả R2. Nhánh thiếu hàng độc lập có một R đã được cam kết cho khách khác trước khi G90 được dùng đặt đơn.

Yêu cầu:

1. Dựng kết quả gói gồm tập cuối, nền, số giảm và tổng.
2. Lập bảng phân bổ giảm và thực trả của bốn đơn vị, đối chiếu tổng tới đồng.
3. Tính quyền hoàn R2 và tiền ròng; nêu cách xử lý cùng hồ sơ gửi lại khi hoàn chờ hoặc thông báo thành công bị lặp.
4. Với nhánh thiếu hàng, tính báo giá nếu khách được đề nghị R:2/T:1; nói rõ phần nào cần chấp thuận lại và có được tự lấy R của khách khác không.
5. Viết ít nhất bốn tiêu chí nghiệm thu phân biệt gửi lại gói, định danh đổi nội dung, phản hồi cũ và mốc giữ. Không dùng một câu “xử lý đồng thời đúng” thay cho kết quả cụ thể.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Tập cuối R:3/T:1, nền 570.000 + 180.000 = **750.000đ**, đủ ngưỡng. Giảm 100.000đ, hàng ròng 650.000đ; tổng **675.000đ** gồm phí.
2. R mỗi đơn vị có phần giảm lý tưởng 100.000 × 190.000 / 750.000 = 25.333,333…đ; T là 24.000đ. Lấy phần nguyên, tổng 99.999đ; một đồng dư về R1. R1 giảm 25.334, trả **164.666đ**; R2/R3 mỗi đơn vị giảm 25.333, trả **164.667đ**; T giảm 24.000, trả **156.000đ**. Tổng giảm 100.000; tổng hàng ròng 650.000.
3. Hoàn R2 **164.667đ** một lần; ròng 675.000 − 164.667 = **510.333đ**. Đối chiếu R1 164.666 + R3 164.667 + T 156.000 + phí 25.000 = 510.333. Hoàn chờ đã chiếm quyền đơn vị R2; gửi lại không tạo khoản mới; thông báo thành công lặp chỉ ghi một kết quả. Không tự chuyển R2 nhận trả thành khả dụng bán.
4. R:2/T:1 có nền 380.000 + 180.000 = **560.000đ**, thiếu 190.000đ so ngưỡng; U100 không áp, tổng **585.000đ** gồm phí. Đây là đề nghị mới khác lượng và quyền mã, cần khách đồng ý đúng bản. Không lấy lại R đã cam kết cho người khác, không tự coi tổng thấp hơn là khách đã đồng ý.
5. Bộ tiêu chí có thể gồm: cùng G90/nội dung gửi lại chỉ có một kết quả và lượng R3/T1; cùng G90 đổi R=4 bị xung đột không sửa; phản hồi bản cũ về sau không ghi đè bản hiện tại hoặc ghép tổng cũ; báo còn R3 không tạo chỗ giữ, chỉ mốc chấp nhận đặt mới cam kết nguồn; cùng ý định đặt chưa biết kết quả phải tra lại trước khi tạo ý định mới. Mỗi tiêu chí cần nêu bản đầu/cuối và tác động tiền/lượng phù hợp với nhánh, không cộng nhánh thiếu vào lịch sử ca chính.

</details>

### Bài 4. Thiết kế một gói cuối và hai hồ sơ trả khác trạng thái

Ca độc lập. Giỏ V-64 v8 có P:2 × 240.000đ, Q:1 × 320.000đ, R:1 × 180.000đ; tất cả chọn mua, phí cố định 25.000đ, chưa mã và chưa giữ. K70 giảm 70.000đ khi nền hàng cuối trước mã đạt 900.000đ. P/Q/R đều góp ngưỡng nhưng chỉ P nhận giảm; phân bổ tới từng P theo tỷ trọng giá, lấy phần nguyên rồi chia phần dư theo thứ tự P1, P2, P3. Mã còn hiệu lực/lượt, giá không đổi, khả năng mua đủ P:3/R:1 ở ca chính. Khách gửi gói U64 căn cứ v8: SET P=3, REMOVE Q, APPLY K70. Chính sách mã thất bại không lưu chờ; yêu cầu riêng từ bản cũ cần xem lại. Ca chính nhận gói, nhận một I64, thu/giao đủ; khi trả bảo lưu giá các món giữ và không hoàn phí.

Sau giao, P2 được chấp nhận trả qua RP2; lệnh hoàn FP2 chưa rõ kết quả. R1 được chấp nhận trả qua hồ sơ RR1 khác và khoản FR1 thành công trước FP2. Không có giao dịch khác. Nhánh so sánh độc lập bắt đầu lại v8, khách xóa Q trước rồi áp K70, sau đó tăng P lên 3 trên bản hiện hành.

Yêu cầu đầu ra:

1. Lập bản quyết định U64: tập cuối, ngưỡng, tập nhận giảm, trạng thái mã và tổng; phân biệt điều gì chưa được cam kết về tồn/lượt.
2. Lập phân bổ ba P tới đồng; mô tả kết quả khi gửi lại U64, khi đổi P=4 dưới cùng U64 và khi một phản hồi bản cũ về muộn.
3. Lập sổ hoàn khi FP2 còn chờ nhưng FR1 đã thành công: H, P, tổng quyền đã cấp, hạn mức còn lại cho chính P2/R1 và tiền thực ròng. Sau đó FP2 thành công hai lần thì sổ đổi ra sao?
4. Tính các tổng của nhánh xóa Q trước, áp mã thất bại rồi tăng P; giải thích vì sao phải áp lại K70 và không được trộn lịch sử nhánh này với U64.
5. Viết bốn GWT phân biệt gói cuối, yêu cầu cũ độc lập, thiếu P cuối trước I64 và hồ sơ thứ hai nhắm P2 khi FP2 còn chờ; nêu đầu ra có thể quan sát, không chỉ tên chức năng.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. U64 tạo một bản P:3/R:1; nền 720.000 + 180.000 = 900.000đ vừa đạt ngưỡng. K70 hoạt động, chỉ P nhận 70.000đ; hàng ròng 830.000đ, tổng **855.000đ**. Đây là báo giá, chưa giữ P/R hoặc lượt. I64 phải kiểm tra và cam kết đủ theo bản khách đồng ý; không tạo chỗ giữ chỉ vì nhận gói sửa.
2. Ba P có phần nguyên giảm 23.333đ, còn dư 1đ về P1. P1 giảm 23.334đ/trả **216.666đ**; P2/P3 mỗi đơn vị giảm 23.333đ/trả **216.667đ**. Tổng P ròng 650.000đ; cộng R 180.000đ và phí 25.000đ khớp 855.000đ. Cùng U64/nội dung tra quyết định cũ không thêm bản hoặc lượng; đổi P=4 là xung đột; phản hồi cũ không ghi đè bản hiện tại hay ghép lượng mới với tiền cũ.
3. RP2 cấp 216.667đ, RR1 cấp 180.000đ, tổng quyền cấp **396.667đ**. Khi FR1 đã xong và FP2 chưa rõ: H=180.000đ, P=216.667đ; quyền cấp thêm của chính P2/R1 bằng 0đ. Tiền thực ròng **675.000đ** = 855.000 − 180.000; còn một nghĩa vụ 216.667đ chưa hoàn thành, nên đây chưa phải ròng sau quyết toán đầy đủ. FP2 thành công lặp chỉ làm H thành **396.667đ**, P về 0đ một lần. Ròng **458.333đ** = P1 216.666 + P3 216.667 + phí 25.000; không trả thêm cho cùng đơn vị do khác mã hồ sơ.
4. Xóa Q còn P:2/R:1, nền 660.000đ, tổng **685.000đ**; áp K70 thất bại do thiếu ngưỡng 240.000đ, tổng không đổi. Tăng P=3 trên bản mới tạo nền 900.000đ nhưng chưa mã, tổng **925.000đ**. Phải áp lại và được nhận K70 mới về 855.000đ vì lần thất bại không có trạng thái lưu chờ. Cùng tổng cuối không biến chuỗi ba quyết định thành gói U64; mỗi nhánh có lịch sử riêng, không cộng tiền hay bản giữa chúng.
5. GWT mẫu: (a) v8 hợp lệ, khi nhận U64, thì một bản P3/R1 với K70 và tổng 855.000đ/chưa giữ; (b) yêu cầu riêng đã làm đổi v8, khi yêu cầu xóa hoặc mã khác vẫn căn cứ v8, thì cần xem lại, không tự chuyển căn cứ; (c) đã đồng ý bản P3/R1 nhưng chỉ còn P:2, khi I64 xin đủ lượng, thì không nhận thiếu như thành công, đề nghị mới P:2/R:1 không mã 685.000đ cần đồng ý; (d) RP2 đã cấp và FP2 chưa rõ, khi hồ sơ khác nhắm cùng P2, thì quyền cấp thêm 0đ, không gửi khoản hoàn thứ hai. Bộ kiểm thử lưu bản đầu/cuối, trạng thái mã, lượng cam kết và H/P làm bằng chứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một gói tăng–xóa–áp mã không thể bị thay bằng ba yêu cầu độc lập mà vẫn luôn được xem là cùng ý định?
2. Nhận diện gửi lại và kiểm tra phiên bản phải giải quyết theo thứ tự logic nào, và vì sao bản cũ không tự chứng minh yêu cầu từng thất bại?
3. Tập góp vào ngưỡng khác tập nhận giảm như thế nào? Trong ca G-17, C tham gia ở đâu?
4. Nếu tăng lượng sau một lần mã thất bại làm giỏ đủ ngưỡng, mã có tự hoạt động không? Dữ kiện chính sách nào quyết định?
5. Một phản hồi có tổng bằng bản hiện tại nhưng phân bổ khác có được ghép với số lượng mới không? Vì sao điều này quan trọng với trả một đơn vị?
6. Vì sao hoàn A-U2 của O-18 là 266.667đ, khoản đang chờ phải chiếm quyền, nhưng nhận A-U2 về vẫn chưa thể cộng tồn hứa bán?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Gói chỉ rõ một tập cuối và cùng căn cứ; ba yêu cầu có thể được quyết định trên các bản khác nhau hoặc bị xung đột. Ví dụ xóa B rồi áp mã trên 800.000đ bị từ chối, trong khi U-18 xét tập cuối 1.100.000đ đạt; không được tự nối những chấp thuận độc lập.
2. Trước tiên tra định danh và đối chiếu nội dung để biết có quyết định cũ hay xung đột định danh không; chỉ ý định mới mới xét căn cứ còn phù hợp. Một U-18 đã thành công có thể quay lại khi giỏ là v20; chạy lại hay báo chưa từng thành công đều làm mất sự thật giao dịch.
3. Tập góp ngưỡng quyết định giỏ có đủ điều kiện; tập nhận giảm quyết định các đơn vị được chia số giảm. C góp 200.000đ vào nền 1.100.000đ nhưng nhận 0đ từ M100; xóa hay phân bổ sai C có thể làm sai cả điều kiện lẫn quyền hoàn.
4. Không tự hoạt động trong chính sách bài vì mã thất bại không lưu chờ. Một sản phẩm khác có thể chọn tự xét lại, nhưng phải ghi rõ điều kiện kích hoạt, thời hạn và cách khách thấy bản mới; không suy quy tắc đó chỉ từ việc mã còn nằm trên giao diện.
5. Không: tổng bằng nhau không chứng minh cùng hàng, vai trò, phân bổ hoặc chấp thuận. Đổi phần dư giữa A-U1 và U2 làm quyền hoàn chênh 1đ; phải dùng một bản đầy đủ đã đồng ý, không lắp kết quả từ hai thời điểm.
6. Bản đơn đã chốt U2 thực trả 266.667đ; sửa giỏ hiện tại không thay nó trong nhánh bảo lưu. Khoản chờ chưa làm giảm tiền thực giữ nhưng đã chiếm quyền để tránh cấp trùng; nhận hàng vào kiểm tra chỉ xác nhận hiện vật, còn khả dụng bán cần quyết định chất lượng/kho riêng.

</details>

## Checklist nghiệm thu

- [ ] Phân loại được một gói cuối hay nhiều ý định độc lập, ghi căn cứ và đối tượng của từng yêu cầu.
- [ ] Nhận diện cùng định danh/nội dung trước kiểm tra bản; khác nội dung trả xung đột, không áp bổ sung.
- [ ] Phát hiện mâu thuẫn tăng và xóa cùng dòng; không tự chọn thao tác thắng hoặc áp một phần gói.
- [ ] Dựng tập hàng cuối cùng phụ thuộc trước xét ngưỡng, giá bậc, mã, phần dư và phí.
- [ ] Tách tập góp ngưỡng và tập nhận giảm; tổng giảm đơn vị khớp đúng giảm mã, không còn dòng bị xóa nhận giảm.
- [ ] Xác định rõ mã thất bại có lưu chờ không; thử tăng lượng sau thất bại theo đúng hợp đồng đã chọn.
- [ ] Hai yêu cầu riêng từ bản cũ không tự được chuyển căn cứ; phản hồi muộn không ghi đè hoặc ghép hai bản.
- [ ] Thiếu lượng cuối tạo kết quả cần xem lại và bản đề nghị rõ; không tự giảm lượng hoặc đổi quyền mã.
- [ ] Chỉ I-18 chấp nhận đủ nguồn mới giữ A:3/C:1 và một lượt; gửi lại không thêm đơn, giữ hoặc lượt.
- [ ] Thu đủ trước hạn làm vô hiệu căn cứ giải phóng của lịch chờ thu cũ; nhánh thu muộn có sổ độc lập.
- [ ] Trả A-U2 dùng đúng 266.667đ; H/P chống hoàn trùng, ròng sau hoàn khớp 763.333đ và kho kiểm nhận tách riêng.
- [ ] Bằng chứng lưu ý định, bản đầu/cuối, dòng/đơn vị, kết quả mã và các nghĩa vụ; mọi bài tập và tự kiểm tra có đáp án ẩn khớp số.

## Ghi nhớ

Thứ tự đúng bắt đầu bằng việc biết đây là một ý định gộp hay các ý định cạnh tranh. Một thay đổi được nhận phải tạo tập hàng cuối nhất quán, rồi mới xét giá và mã trên đúng tập đó. Sau khi chuyển sang đơn, phân bổ đã chốt cùng lịch sử giữ, thu và hoàn mới là căn cứ; không để một thứ tự sửa giỏ hiện tại viết lại quyền lợi của giao dịch đã xảy ra.

## Tài liệu tham khảo

1. [commercetools — Update Carts](https://docs.commercetools.com/learning-implement-carts-and-shopping-lists/implement-carts/update-carts). Tra cứu các thao tác cập nhật dòng và yêu cầu phiên bản hiện hành để nhận diện xung đột; dùng đối chiếu cách ghi căn cứ trong hợp đồng giỏ.
2. [commercetools — Carts and Orders APIs overview](https://docs.commercetools.com/api/carts-orders-apis-overview). Tra cứu thay đổi giá, điều kiện giảm và tổng sau cập nhật, cùng ranh giới giữa giỏ, đơn và thanh toán; không coi sửa giỏ là sửa ngầm giao dịch đã nhận.
3. [Shopify — Cart API reference](https://shopify.dev/docs/api/ajax/reference/cart). Tra cứu phân biệt thao tác thêm, đổi lượng, bỏ dòng và cập nhật mã, định danh dòng và giới hạn kiểm tra tồn của từng thao tác; không suy một lần cập nhật thành công là cam kết giữ hàng.

Các nguồn mô tả hành vi của từng nền tảng, không áp đặt chính sách mẫu của bài. Quy tắc không lưu mã thất bại, gói cuối, ngưỡng/tập giảm, phần dư và trả bảo lưu ở đây là giả định nghiệp vụ đã công bố, phải được xác nhận riêng nếu áp dụng cho cửa hàng khác.
