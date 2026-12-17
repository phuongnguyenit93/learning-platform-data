# Phân biệt cùng mã hàng nhưng khác nhà bán, cấu hình hoặc điều kiện mua

> **Trọng tâm bài học:** Phân biệt sản phẩm danh mục với lựa chọn mua theo nhà bán, cấu hình và điều kiện để tách hoặc gộp dòng mà không làm sai nghĩa vụ. **Nguyên tắc cốt lõi:** Tách dòng không tạo thêm tồn hay thêm lượt ưu đãi; cùng mã hoặc cùng giá không cho phép chuyển bên bán, đổi thành phẩm hay lấy tiền hoàn của đơn vị khác.

## Mục tiêu học tập

- Phân biệt biến thể danh mục, chào bán, cấu hình và dòng giao dịch trong một giỏ nhiều nhà bán.
- Thiết kế phép thử tách/gộp từ những khác biệt làm thay đổi hàng, tiền, quyền và nghĩa vụ thực hiện.
- Tính đúng nền ưu đãi, phần giảm và lượng phải giữ khi các dòng khác cấu hình dùng chung nguồn vật lý.
- Đặc tả kết quả chấp nhận, yêu cầu gửi lại và xung đột phiên bản mà không tự thay lựa chọn của khách.
- Đối chiếu tiền hoàn của đúng đơn vị với bản chốt, nhà bán, nguồn thu và phần đang xử lý.

## 1. Cùng mã hàng chưa chắc là cùng một dòng mua

Khách nhìn thấy hai bình nước có cùng mã B750 trong giỏ. Một bình do nhà bán An cung cấp, bình còn lại do nhà bán Bình cung cấp. Khách cũng có thể mua hai bình của An nhưng chỉ một bình được khắc tên, hoặc mua một bình giao ngay và một bình đặt trước. Cả bốn lựa chọn đều có thể dẫn về cùng một biến thể sản phẩm trong danh mục, nhưng không phải cùng một lời hứa bán hàng.

Nếu giỏ cộng mọi dòng có mã B750 thành “4 bình”, hệ thống có thể lấy nhầm giá, gán mã giảm của An cho hàng của Bình, giữ nhầm nguồn tồn và không biết phải hoàn bao nhiêu khi khách chỉ trả bình khắc tên. Vấn đề không nằm ở cách trình bày bốn dòng hay một dòng. Vấn đề là có bảo toàn được bốn quyết định mua khác nhau hay không.

Bài học này dùng **dòng giỏ** như một đối tượng nghiệp vụ: một lượng hàng có cùng chủ thể bán, cấu hình đã chọn và bộ điều kiện mua đủ tương đương để có thể cộng số lượng mà không làm thay đổi quyền, tiền hoặc nghĩa vụ thực hiện. Đó không phải quy định rằng mọi nền tảng phải dùng một cấu trúc dữ liệu giống nhau. Đó là phép thử để quyết định khi nào được gộp và khi nào phải tách.

Có ba câu hỏi khác nhau cần trả lời:

1. **Đây là sản phẩm nào?** Phục vụ tìm kiếm, so sánh và quy về biến thể.
2. **Đây là chào bán nào, với cấu hình và điều kiện nào?** Phục vụ tính giá, xét quyền và thực hiện giao dịch.
3. **Đây là lần chọn hoặc đơn vị đã được cam kết nào?** Phục vụ sửa giỏ, gửi lại, giao hàng và trả một phần.

Câu trả lời giống nhau ở câu thứ nhất không làm hai câu còn lại tự động giống nhau. Ngược lại, hai mã hiển thị khác nhau vẫn có thể là hai tên thay thế của một chào bán nếu có ánh xạ được quản lý và các điều kiện thực chất hoàn toàn tương đương. Không suy đoán sự tương đương chỉ bằng chuỗi mã, tên hoặc ảnh.

## 2. Tách mã danh mục, chào bán và dòng giao dịch

### 2.1. Mã chỉ có ý nghĩa trong phạm vi của nó

Một mã do nhà bán tự đặt có thể trùng với mã của nhà bán khác. Mã biến thể nội bộ có thể được dùng chung cho nhiều nhà bán trong một sàn. Mã của bộ sản phẩm có thể là mã thương mại, trong khi kho xử lý theo từng thành phần. Trước khi viết quy tắc gộp dòng, phải xác định mã đang được nói đến thuộc phạm vi nào.

| Định danh hoặc khái niệm | Trả lời câu hỏi | Không được dùng một mình để kết luận |
|---|---|---|
| Sản phẩm chung | Khách đang xem mẫu hàng nào? | Hai lựa chọn có cùng màu, dung tích hoặc quy cách |
| Biến thể danh mục | Cấu hình vật lý tiêu chuẩn nào được chọn? | Nhà bán, bảo hành theo cam kết hay giá giao dịch giống nhau |
| Mã hàng của nhà bán | Nhà bán nhận diện hàng của mình ra sao? | Chuỗi trùng nhau ở hai nhà bán là cùng chào bán |
| Chào bán của nhà bán | Ai bán biến thể nào trong một phạm vi thương mại? | Mọi lần mua chào bán đó dùng cùng điều kiện |
| Lựa chọn cấu hình | Khách muốn nhận phiên bản cá nhân hóa nào? | Hai văn bản gần giống nhau là thay thế được |
| Bộ điều kiện mua | Đơn vị hàng được mua theo cơ chế nào? | Giá hiện tại bằng nhau nghĩa là quyền lợi bằng nhau |
| Dòng giỏ | Lượng hàng nào cùng một lựa chọn mua trong giỏ? | Đã có cam kết tồn hoặc cam kết giá |
| Dòng/đơn vị đơn hàng | Phần nào đã được chấp nhận theo bản chốt? | Có thể tính lại từ danh mục đang thay đổi |

Trong giao diện, khách có thể chỉ cần thấy “Bình B750, xanh, 750 ml”. Trong sổ quyết định, cần biết thêm nhà bán, chào bán, cấu hình và phiên bản điều kiện. Hai lớp thông tin phục vụ hai mục đích khác nhau; không lấy một nhãn ngắn thay toàn bộ căn cứ giao dịch.

### 2.2. Ánh xạ là bằng chứng, không phải phép đoán

Giả sử mã cũ `B750-X` được đổi tên hiển thị thành `BINH-750-XANH`, nhưng vẫn trỏ đến cùng chào bán và cấu hình, không đổi quyền mua. Có thể cho phép giữ cùng một dòng sau khi cập nhật nhãn. Ngược lại, hai nhà bán cùng ghi `B750` nhưng chưa có ánh xạ danh mục đáng tin cậy thì chưa đủ cơ sở khẳng định chúng là cùng biến thể.

Ánh xạ mã phải trả lời được ba điều: ai quản lý, có hiệu lực từ khi nào và có áp dụng ngược cho giao dịch cũ không. Đổi mã trong danh mục không được làm một hồ sơ trả hàng của Bình chuyển sang An. Nếu chưa xác định được chào bán đích, trả về tình trạng cần xác minh hoặc không còn mua được; không âm thầm chọn một nhà bán khác vì ảnh giống nhau.

## 3. Chọn những khác biệt thật sự làm thay đổi đơn vị mua

Không phải mọi thuộc tính khác nhau đều tạo một dòng mới. Tên hiển thị, ảnh thu nhỏ hay thứ tự trong giỏ thường không làm thay đổi thứ khách đã chọn. Ngược lại, một chữ khác trong nội dung khắc có thể làm thay đổi hoàn toàn thành phẩm cần giao, dù không đổi giá.

Một thuộc tính cần tham gia quyết định tương đương khi thay đổi nó có thể làm thay đổi ít nhất một trong các đầu ra sau: **hàng phải giao, bên chịu trách nhiệm bán, số tiền hoặc lịch trả, quyền ưu đãi, nguồn hoặc loại cam kết số lượng, điều kiện hậu mãi đã công bố**.

| Nhóm thuộc tính | Ví dụ khác biệt | Quyết định nghiệp vụ điển hình |
|---|---|---|
| Nhà bán | An so với Bình | Tách; không chuyển nghĩa vụ và mã giảm giữa hai bên |
| Biến thể vật lý | Xanh/đen, 750 ml/1 lít | Tách nếu là lựa chọn hàng khác |
| Tình trạng hàng | Mới nguyên hộp so với trưng bày | Tách và thể hiện rõ nếu được bán theo điều kiện khác |
| Cá nhân hóa | Khắc “Lan” so với “Lâm” | Tách; giữ nội dung khách xác nhận |
| Quy cách bán | Một chiếc so với hộp ba chiếc | Tách đơn vị bán hoặc quy đổi theo chính sách rõ ràng, không cộng “1+1” thành hai chiếc |
| Dịch vụ gắn với món | Có/không khắc tên; gói lắp đặt theo món | Tách cấu hình hoặc giữ dòng dịch vụ con có liên kết rõ |
| Phương thức cung ứng | Giao ngay so với đặt trước | Tách khi khác nguồn cam kết, giá hoặc hạn thực hiện |
| Điều kiện thanh toán | Trả đủ so với đặt cọc và trả phần còn lại | Tách nếu nghĩa vụ tiền tương lai khác; không coi số cọc là giá toàn món |
| Hợp đồng chương trình | Mua lẻ so với suất mua giới hạn của chương trình | Tách khi quyền sở hữu suất hoặc giá chốt khác nhau |
| Bộ/nhóm thương mại | Món mua lẻ so với cùng món trong combo | Bảo toàn vai trò và liên kết bộ, không làm mất điều kiện bộ |
| Vai trò quà | Hàng trả tiền so với quà 0đ | Tách vai trò và nguồn quyền, dù cùng nhà bán và SKU |
| Cam kết dịch vụ sau bán | Gói tiêu chuẩn so với gói bổ sung đã chọn | Tách cấu hình/quyền nếu khác nghĩa vụ; không tự suy diễn giới hạn quyền của khách |
| Địa chỉ nhận | Cùng món nhưng khách yêu cầu hai người nhận | Có thể tách phân bổ thực hiện; cần quy tắc, không mặc định luôn đổi định danh hàng |
| Kho thực hiện | Kho được hệ thống phân sau checkout | Thường là phân bổ tồn, không tự là lựa chọn mua mới; khác nếu khách đã chọn cửa hàng nhận cụ thể |
| Giá tính ra | Đổi từ 300.000đ sang 290.000đ do cập nhật báo giá | Không tự sinh hàng mới; tạo bản báo giá mới và yêu cầu đồng ý khi cần |
| Nhãn trình bày | Đổi tên sản phẩm, ảnh, vị trí | Không tự tách/gộp nếu ý nghĩa mua không đổi |

Đây là cách phân tích, không phải bảng cấu hình dùng chung cho mọi doanh nghiệp. Ví dụ, cùng một ngày giao dự kiến có thể chỉ là thông tin ước tính; nhưng một suất giao có phụ phí do khách chọn lại là một cam kết cần giữ. Phải hỏi sự khác biệt đó **được khách lựa chọn và được bên bán chấp nhận đến mức nào**, thay vì nhìn tên trường.

Quyền pháp lý hoặc chính sách áp dụng thực tế cần được xác định riêng bởi đơn vị có trách nhiệm. Trong bài, các phép tính trả hàng đều dùng giả định đã công bố và hồ sơ đã được chấp nhận; không lấy nhãn “cá nhân hóa” để tự kết luận khách mất quyền trả trong mọi trường hợp.

## 4. Xây quy tắc gộp dòng bằng tính tương đương nghiệp vụ

### 4.1. Phép thử trước khi gộp

Hai lựa chọn chỉ được cộng số lượng vào cùng dòng khi có thể trả lời “có” cho toàn bộ câu hỏi phù hợp với mô hình bán:

- Cùng nhà bán và cùng chào bán đã xác định?
- Cùng biến thể, đơn vị bán và cấu hình mà người mua có thể chấp nhận là thay thế được?
- Cùng vai trò mua lẻ, thành phần bộ hoặc quà và cùng nguồn quyền nếu nguồn đó cần bảo toàn?
- Cùng điều kiện cung ứng, thanh toán và cam kết dịch vụ làm thay đổi giao dịch?
- Có thể tính lại giá, ưu đãi và hạn mức trên tổng lượng mới mà không xóa dấu vết một phần đã chốt riêng?
- Khi tách một đơn vị ra để hủy, giao hoặc trả, còn xác định được đúng nghĩa vụ của đơn vị đó?

Nếu một câu trả lời là “không”, cần tách dòng hoặc dùng cấu trúc nhóm/con bảo toàn đúng khác biệt. Nếu chưa biết, chưa cho phép gộp tự động. Tách dòng có giải thích tốt hơn là tạo một tổng lượng không thể thực hiện.

### 4.2. Một biểu thức phục vụ thảo luận, không phải thiết kế khóa cứng

Có thể mô tả lựa chọn mua bằng dạng khái niệm sau:

```text
Lựa chọn mua =
  Nhà bán + Chào bán + Biến thể + Đơn vị bán
  + Cấu hình đã chọn
  + Vai trò/nhóm thương mại cần bảo toàn
  + Bộ điều kiện mua có ý nghĩa
```

Đây là danh sách căn cứ, không yêu cầu ghép các giá trị thành một chuỗi khóa cơ sở dữ liệu. Định danh dòng cần ổn định để thao tác sửa và gửi lại tìm đúng đối tượng. Các căn cứ giúp quyết định dòng có tương đương với một lần thêm mới hay không. Không nhầm hai nhiệm vụ đó: biến động giá không nên làm mất khả năng tìm dòng cũ; một dòng giữ nguyên mã nội bộ cũng không cho phép cấu hình bị đổi ngầm.

Với cấu hình có văn bản, cần quy tắc so sánh được bên nghiệp vụ chấp nhận. Thứ tự các lựa chọn “màu xanh, cỡ M” và “cỡ M, màu xanh” có thể không tạo khác biệt. Nội dung khắc “Lan” và “LAN” chỉ được coi như nhau nếu quy trình tạo thành phẩm thực sự cho kết quả giống nhau và khách được xem đúng bản cuối. Không tự bỏ dấu, đổi chữ hoa hay xóa khoảng trắng có ý nghĩa chỉ để dễ gộp.

### 4.3. Gộp số lượng không đồng nghĩa giữ nguyên tiền

Khách có một bình mua lẻ 300.000đ rồi thêm một bình tương đương. Nếu chương trình được quy định “mua từ hai chiếc, mỗi chiếc 285.000đ”, thao tác gộp phải đánh giá lại giá của lượng đủ điều kiện. Không cộng giá dòng cũ với giá trả về của lần thêm rồi lưu tổng tùy ý.

Ngược lại, nếu một chiếc thuộc giá suất giới hạn đã được giữ riêng, chiếc tiếp theo mua theo giá thường, không được gộp làm mất một suất hoặc áp giá suất cho cả hai chiếc. Có thể hiển thị một nhóm sản phẩm chung nhưng bên dưới phải còn hai phần lượng, hai căn cứ giá và hai hạn mức hoàn có thể truy vết.

**Bằng giá không có nghĩa cùng điều kiện.** Một bình đặt trước và một bình giao ngay cùng giá 270.000đ vẫn khác cam kết. **Khác giá không luôn có nghĩa khác lựa chọn.** Một dòng chưa chốt đang được báo giá lại có thể giữ nguyên định danh và nhận phiên bản giá mới. Cần phân biệt thay đổi giá dự kiến với sự tồn tại của hai phần hàng đã mang hai điều kiện được bảo lưu khác nhau.

## 5. Tách cách hiển thị, tập xét quyền và nguồn giữ hàng

Một thiết kế sai thường bắt một cấu trúc dòng phục vụ mọi việc: cứ tách dòng là tách ưu đãi, cứ gộp dòng là gộp tồn, cứ cùng SKU là dùng cùng tiền hoàn. Ba suy luận đó đều thiếu căn cứ.

### 5.1. Tách dòng nhưng vẫn có thể cộng lượng xét điều kiện

Một bình thường và một bình khắc tên của An khác thành phẩm, nên tách dòng. Tuy nhiên, chương trình của An có thể cho cả hai dòng đóng góp vào ngưỡng mua 500.000đ, chỉ loại phí khắc. Tập xét ngưỡng được xác định bởi quy tắc chương trình, không bởi số ô đang hiển thị trong giỏ.

Tương tự, giới hạn “tối đa ba bình trên một khách” có thể cộng lượng của mọi cấu hình cùng mẫu. Nếu chỉ kiểm tra từng dòng riêng lẻ, khách có thể chia ba bình thường và ba bình khắc tên để vượt giới hạn. Nhưng nếu giới hạn được quy định theo từng chào bán độc lập, cũng không được tự cộng hàng của các nhà bán không liên quan.

Cần chỉ rõ **phạm vi cộng lượng**: theo biến thể, họ sản phẩm, nhà bán, khách hàng hay quyền chương trình. Phạm vi đó không nhất thiết trùng khóa gộp dòng.

### 5.2. Tách dòng nhưng có thể tranh cùng một nguồn vật lý

Một bình khắc tên được lấy từ chính tồn bình trống của An. Bình thường và bình khắc tên vì vậy có thể cùng tiêu một nguồn hàng, dù khách nhận hai cấu hình khác nhau. Nếu mỗi dòng tự đọc “còn 3” rồi đều được mua tối đa 3, giỏ có thể hứa bán 6 bình từ nguồn chỉ có 3.

Nhu cầu giữ cần cộng theo **đối tượng tồn thực sự** và đúng địa điểm phục vụ. Cấu hình còn có thể cần một năng lực thực hiện riêng như suất khắc; năng lực đó không thay thế tồn bình và cũng không tự tăng số bình có thể bán.

### 5.3. Gộp trình bày không được xóa liên kết

Giao diện có thể thu gọn “Bình B750: 5 chiếc” thành một nhóm có thể mở. Nhóm phải cho khách thấy rõ các dòng con, nhà bán, cấu hình và điều kiện. Nút tăng số lượng ở đầu nhóm phải có nghĩa rõ: tăng lựa chọn nào? Nếu không xác định được, yêu cầu chọn dòng con, không nhân đồng loạt hoặc tăng vào nhà bán rẻ nhất.

Nhóm hiển thị không được dùng làm đối tượng hoàn tiền duy nhất. Kho cần biết từng phần thực hiện; bộ phận hỗ trợ cần biết món khách nói đến; hệ thống hoàn cần biết phần tiền của đúng đơn vị. Sự thuận tiện khi đọc không được làm biến mất trách nhiệm theo dòng.

## 6. Ví dụ hoàn chỉnh: bốn dòng B750 từ lựa chọn đến hoàn đúng đơn vị

### 6.1. Dữ kiện và chính sách giả định

Cửa hàng trung gian quy về biến thể danh mục `V-B750-X`: bình xanh 750 ml. An và Bình là hai nhà bán độc lập, đều dùng mã hiển thị B750 nhưng chào bán khác nhau.

Giỏ G-24 có bốn lựa chọn:

| Dòng | Nhà bán/chào bán | Cấu hình và điều kiện | Số lượng | Giá trước giảm |
|---|---|---|---:|---:|
| L1 | An/A-NOW | Không khắc, mua lẻ, giao ngay | 2 | 300.000đ/chiếc |
| L2 | An/A-NOW | Khắc “Lan”, mua lẻ, giao ngay | 1 | 300.000đ bình + 40.000đ khắc |
| L3 | Bình/B-NOW | Không khắc, mua lẻ, giao ngay | 1 | 280.000đ/chiếc |
| L4 | An/A-PRE | Không khắc, đặt trước theo đợt P7 | 1 | 270.000đ/chiếc |

Giả định dùng nhất quán trong ca chính:

1. Mã A60 giảm 60.000đ cho đơn của An khi tiền bình giao ngay đủ 500.000đ. L1 và phần bình của L2 được xét ngưỡng và nhận giảm; phí khắc, L3 và L4 không thuộc chương trình.
2. Giảm được phân bổ theo giá tiền bình hợp lệ. Hai đơn vị L1 bằng nhau nên nhận phần giảm bằng nhau. Không có giảm khác.
3. Phí giao của nhóm An là 30.000đ cho cả L1, L2 và L4 theo chính sách ca này; nhóm Bình là 25.000đ. Giao L4 sau không tự phát sinh thêm phí cho khách.
4. An có 3 bình trống giao ngay dùng chung cho L1/L2; Bình có 1 bình thuộc B-NOW. L4 dùng hạn mức đặt trước P7 riêng, còn 5 suất, không dùng số khả dụng giao ngay của An. Một đơn vị đặt trước tương ứng một bình trong ca này.
5. Giá trên giỏ là dự kiến. Chấp nhận đơn chỉ thành công khi giữ đủ hàng/quyền theo quy tắc của toàn lựa chọn khách đồng ý. Nếu một phần thất bại, không tự chấp nhận phần còn lại; khách được chọn lại trước một quyết định mới.
6. Ca chính trả đủ tiền trước giao. Trả hàng về sau chỉ được tính khi hồ sơ đã đủ điều kiện và được chấp nhận. Phương án mẫu bảo lưu giá đã phân bổ của món còn giữ, không thu hồi A60 vì trả một phần, không hoàn phí giao; lượt mã đã dùng không tự hồi lại. Đây là chính sách bài tập, không phải mặc định chung.

### 6.2. Tính tiền đúng theo phạm vi của A60

Tiền bình hợp lệ của An là:

```text
L1: 2 × 300.000                       = 600.000đ
L2: 1 × 300.000                       = 300.000đ
Nền xét ngưỡng và nhận giảm            = 900.000đ
Giảm L1: 60.000 × 600.000 / 900.000    =  40.000đ
Giảm L2: 60.000 × 300.000 / 900.000    =  20.000đ
```

L2 có giá dòng trước giảm 340.000đ nhưng chỉ 300.000đ tham gia tỷ trọng. Phí khắc 40.000đ vẫn phải thu, không được đưa vào nền để lấy thêm phần giảm. L3 của Bình không được hưởng A60 chỉ vì cùng mã B750.

| Dòng/nhóm | Tiền trước giảm | A60 được phân bổ | Tiền hàng/dịch vụ sau giảm |
|---|---:|---:|---:|
| L1, hai bình thường | 600.000đ | 40.000đ | 560.000đ |
| L2, một bình khắc Lan | 340.000đ | 20.000đ | 320.000đ |
| L3, bình của Bình | 280.000đ | 0đ | 280.000đ |
| L4, bình đặt trước | 270.000đ | 0đ | 270.000đ |
| Tổng các dòng | 1.490.000đ | 60.000đ | 1.430.000đ |

Cộng phí giao An 30.000đ và Bình 25.000đ, khách phải trả **1.485.000đ**. Trong L1, mỗi bình có giá thực trả 280.000đ. L2 có 280.000đ tiền bình sau giảm và 40.000đ khắc, tổng 320.000đ. Không chia đều 60.000đ cho năm bình và không chia tiền L2 theo số ký tự trong tên khắc.

### 6.3. Giữ số lượng theo đúng nguồn, không theo số dòng

| Nguồn cam kết | Nhu cầu từ giỏ | Kết quả sau chấp nhận nếu không có người mua khác |
|---|---:|---|
| Tồn bình trống An giao ngay | L1:2 + L2:1 = 3 | Giữ 3; còn khả dụng 0 |
| Tồn Bình/B-NOW | L3:1 | Giữ 1; còn khả dụng 0 |
| Suất đặt trước An/P7 | L4:1 | Giữ 1 suất; còn 4 suất |

Khắc “Lan” không sinh một bình vật lý mới. Nó làm khác lựa chọn mua và yêu cầu thực hiện, nhưng dùng một trong ba bình trống. L4 không lấy bình giao ngay, song vẫn là một nghĩa vụ hàng phải theo dõi, không phải “không quản lý số lượng”.

Nếu khách thêm một bình thường của An tương đương L1, có thể đề xuất L1 thành 3. Khi đó nhu cầu An giao ngay là 3 + 1 = 4, vượt nguồn 3. Giỏ phải chỉ ra thiếu một bình trong phạm vi thực sự dùng chung. Không giảm L2, đổi sang nhà bán Bình hay chuyển một chiếc thành đặt trước để làm tổng trở lại hợp lệ mà chưa được khách chọn.

### 6.4. Một lần trả không được lấy giá của dòng khác

Sau khi thu đủ 1.485.000đ và hoàn tất giao theo từng cam kết, khách được chấp nhận trả **một bình không khắc của L1**. Theo chính sách ca chính:

- Hoàn 280.000đ tiền hàng của đúng đơn vị L1.
- Không hoàn 300.000đ giá niêm yết; không lấy 270.000đ giá đặt trước; không lấy 320.000đ của L2.
- Không chuyển hồ sơ trả sang Bình dù nhà bán này cũng dùng mã B750.
- Tiền ròng cửa hàng còn giữ sau hoàn thành công: 1.485.000 − 280.000 = **1.205.000đ**.
- Đối chiếu phần còn giữ: L1 còn một chiếc 280.000 + L2 320.000 + L3 280.000 + L4 270.000 + phí 55.000 = **1.205.000đ**.
- Bình nhận lại thuộc luồng nhận trả của An và chờ kiểm tra. Việc đã hoàn tiền không tự đưa bình về lượng bán được ngay.

Nhánh độc lập: nếu hồ sơ chấp nhận trả chính bình L2 và quyết định của hồ sơ cho phép hoàn cả dịch vụ khắc đã thu, số hoàn là 320.000đ. Nếu chính sách chỉ cho hoàn một cấu phần trong một nguyên nhân khác, phải nêu căn cứ và số được duyệt cụ thể. Không tự suy từ tên SKU để hoàn hoặc loại phí dịch vụ.

### 6.5. Sản phẩm bàn giao: bản chốt và sổ quyết định G-24

Sản phẩm mẫu không phải một danh sách SKU khác nhau. Đầu ra là bộ quy tắc tách/gộp ở mục 4, bản phân bổ mục 6.2, bảng nguồn mục 6.3 và sổ quyết định dưới đây. Chúng đủ để nhóm giao diện, đơn hàng, kho và đối soát dùng chung một kết quả nghiệm thu mà không bắt buộc một thiết kế cơ sở dữ liệu cụ thể.

Gọi bản khách đã xem và đồng ý là Q24-v1; ý định đặt là I24, đơn được chấp nhận là O24. Định danh đơn vị L1-1/L1-2 chỉ để phân biệt hai bình thường của An khi giao/trả, không phải hai sản phẩm mới. L2-1 là bình khắc Lan; L3-1 thuộc Bình; L4-1 thuộc đợt P7. Nội dung cấu hình được lưu trong phạm vi thực hiện đơn, không công khai ra ngoài người cần xử lý.

| Phần bản chốt | Giá trị của O24 | Điều kiện phải bảo toàn |
|---|---|---|
| Bản mua được chấp nhận | Q24-v1, I24, bốn dòng L1–L4 và năm đơn vị | Không dùng chuỗi B750 thay định danh dòng/đơn vị |
| Phần của An | L1 560.000đ + L2 320.000đ + L4 270.000đ + phí 30.000đ = 1.180.000đ | L2 gồm 280.000đ tiền bình và 40.000đ khắc; L4 vẫn là đặt trước |
| Phần của Bình | L3 280.000đ + phí 25.000đ = 305.000đ | Không nhận mã A60 và không dùng nguồn An |
| Cam kết số lượng | An giao ngay 3 bình; Bình 1 bình; An/P7 1 suất | Nguồn chung L1/L2 chỉ có 3 bình, không phải 3 cho mỗi dòng |
| Căn cứ hoàn mẫu | L1-1 280.000đ, bảo lưu phần còn giữ; không hoàn phí | Chọn đúng đơn vị, kiểm tra đã/đang hoàn trước khi cấp nghĩa vụ mới |

Trong bảng sau, **H** là tổng tiền hoàn thành công và **P** là tổng đang chiếm quyền thực hiện hoàn; cả hai theo cùng khoản thu gốc 1.485.000đ. Bảng là lịch sử ca chính, không ghép thêm các nhánh thay thế của mục 9.

| Mốc | Quyết định và bằng chứng | Tiền và trạng thái nguồn cần đối chiếu |
|---|---|---|
| CS00 — xem giỏ | G-24 hiện đúng bốn lựa chọn; chưa chấp nhận Q24-v1 | Tổng dự kiến 1.485.000đ; chưa giữ nguồn chỉ vì có dòng giỏ |
| CS01 — chấp nhận I24 | Khách đồng ý Q24-v1; giữ đủ nguồn rồi ghi một O24 | Giữ An 3, Bình 1, P7 1; khả dụng tương ứng 0/0/4. Phải thu 1.485.000đ; H = P = 0đ |
| CS02 — trình duyệt gửi lại | Cùng I24, cùng nội dung; trả O24 và trạng thái hiện có | Không thêm đơn, giữ, lượt mã hay khoản thu; không thay L2 bằng cấu hình hiện tại trong danh mục |
| CS03 — nhận đủ tiền | Ghi khoản thu thực tế một lần cho O24 | Thực thu 1.485.000đ. Tiền đến trong hạn không tự giải phóng hàng đã dành cho việc giao |
| CS04 — giao theo cam kết | Giao L1/L2/L3 trước; L4 được thực hiện theo P7 rồi giao sau | Lượng xuất đối chiếu lượng giữ, không trừ hai lần cùng đơn vị. P7 đã thực hiện không được cộng trả thành suất trống chỉ vì dòng giao xong; không phát sinh phí giao mới |
| CS05 — duyệt R24 | Chọn L1-1 của An, nhận trả được chấp nhận; tạo nghĩa vụ HT24 | Duyệt 280.000đ; H = 0đ, P = 280.000đ. Cửa hàng vẫn đang giữ tiền thực tế, chưa báo đã hoàn |
| CS06 — R24 gửi lại khi chờ | Trả cùng R24/HT24, không cấp một khoản hoàn khác | P vẫn 280.000đ. Đơn vị L1-1 đã bị hồ sơ này chiếm quyền trả, không còn cho hồ sơ trùng |
| CS07 — HT24 thành công | Ghi một kết quả thành công; bản tin thành công lặp chỉ tra lại | H = 280.000đ, P = 0đ; tiền ròng 1.205.000đ. Phần An ròng 900.000đ, phần Bình vẫn 305.000đ |

Sau CS07, 900.000đ của An bằng L1-2 280.000 + L2-1 320.000 + L4-1 270.000 + phí 30.000. Bình không bị giảm tiền vì hồ sơ của An. L1-1 được nhận về khu chờ kiểm tra của An; chưa có kết luận bán lại nên nguồn khả dụng không tự tăng. Sổ này phân biệt kết quả vật lý, nghĩa vụ tiền và kết quả chuyển tiền thay vì dùng một nhãn “đã trả”.

### 6.6. Vì sao chọn những ranh giới này?

1. **Nhà bán/chào bán tách khỏi biến thể:** cùng bình V-B750-X nhưng nơi chịu trách nhiệm và nguồn tiền khác; nhờ vậy A60 và hồ sơ R24 không đi sang Bình. Mã danh mục vẫn dùng được cho so sánh sản phẩm.
2. **Cấu hình tách khỏi nguồn vật lý:** L1/L2 phải khác thành phẩm, nhưng nhu cầu An phải cộng thành ba bình trống. Thiết kế không buộc chọn giữa “giữ đúng tên khắc” và “không bán vượt tồn”.
3. **Giá và điều kiện chốt tách khỏi nhãn hiện tại:** đổi ảnh, giá hay tên mã sau CS01 không sửa Q24-v1. Một đơn vị L1 vẫn có căn cứ 280.000đ; giá L4 270.000đ không trở thành giá hoàn chung.
4. **Ý định và quyền thực hiện tách khỏi SKU:** I24 giữ kết quả đặt, R24/HT24 giữ kết quả trả/hoàn. Hai đơn vị khác nhà bán có thể trả độc lập, nhưng một đơn vị đang chờ hoàn không được cấp tiền lần nữa.

### 6.7. GWT cho ca chính và các nhánh biên độc lập

| Mã | Given — tiền đề | When — sự kiện | Then — đầu ra nghiệm thu |
|---|---|---|---|
| CS-G1 | G-24 chưa chốt, cả bốn lựa chọn có dữ kiện mục 6.1 | Tính bản Q24-v1 | Bốn dòng; nền A60 900.000đ; tổng 1.485.000đ; An/P7 không dùng tồn giao ngay |
| CS-G2 | Khách đã đồng ý Q24-v1, đủ ba nguồn | Chấp nhận I24 | Một O24 và một bộ giữ 3/1/1; định danh L2 mang khắc Lan |
| CS-G3 | CS01 đã ghi nhưng mất phản hồi | Cùng I24 gửi lại cùng nội dung | Trả đúng O24; không thêm giữ hoặc đổi cấu hình theo báo giá mới |
| CS-G4 | O24 đã thu/giao đủ; L1-1 chưa được trả | Chấp nhận R24 theo chính sách mẫu | Nghĩa vụ 280.000đ cho An; không dùng giá 270.000đ của L4 hoặc 320.000đ của L2 |
| CS-G5 | HT24 280.000đ còn chờ; H = 0đ | Cùng R24 gửi lại hoặc hồ sơ khác đòi cùng L1-1 | Không cấp thêm tiền; P vẫn 280.000đ; chỉ một hồ sơ chiếm quyền trên L1-1 |
| CS-G6 | HT24 được xác nhận thành công | Bản tin thành công đến hai lần | H chỉ 280.000đ, P = 0đ; ròng 1.205.000đ; không tự tăng hàng bán được |
| CS-G7 | Nhánh thay CS01: giỏ khác đã giữ bình cuối của Bình, G-24 chưa chấp nhận | I24 xin chốt toàn giỏ | Không có O24 được chấp nhận thiếu L3; nếu đã có giữ tạm An/P7 thì giải phóng phần thuộc I24 đúng một lần, không lấy hàng An thay |
| CS-G8 | Nhánh thay CS03 trở đi: giữ hết hạn, đã giải phóng; thiếu L3, không tiếp tục đơn | Thực nhận muộn 1.485.000đ rồi thông báo thu bị lặp | Chỉ một khoản thu và một nghĩa vụ hoàn toàn bộ 1.485.000đ; không phục hồi giữ hoặc ghi hoàn thành công trước kết quả |

CS-G7 và CS-G8 là hai nhánh độc lập, không cộng vào H/P của ca chính. Ở CS-G7, kết quả thiếu hàng không làm tồn của khách thắng cuộc bị giải phóng; chỉ phần giữ tạm thuộc I24 mới được xử lý. Ở CS-G8, P toàn bộ khoản phải hoàn chỉ trở về 0 khi có kết quả thành công hoặc được xử lý dứt điểm theo quy tắc; mất phản hồi không cho phép phát lệnh hoàn thứ hai không kiểm soát.

## 7. Mô tả thao tác giỏ để không đổi ý định của khách

### 7.1. Thêm, tăng và sửa là ba thao tác khác nhau

**Thêm một lựa chọn tương đương** có thể cộng lượng. **Tăng số lượng** phải nhắm đúng dòng hiện hữu. **Sửa cấu hình** có thể biến dòng thành lựa chọn khác, đòi hỏi tính lại giá và quyền; không chỉ thay một nhãn.

Khách đổi L2 từ khắc “Lan” sang “Lâm”. Giỏ cần xác định có còn cùng dòng về mặt thao tác hay tạo dòng thay thế, nhưng kết quả phải rõ: chỉ một cấu hình được chọn, phí đúng, lượng bình không bị cộng thêm. Nếu trong giỏ đã có một dòng khắc Lâm tương đương, chỉ gộp khi các điều kiện thực sự khớp và không xóa dấu vết cần giữ của bản chốt.

Khách đổi nhà bán từ Bình sang An không phải cập nhật nhà bán bằng cách thay tên trên L3. Đó là thay chào bán, cần kiểm tra giá, số lượng, phí giao và quyền lại; đồng thời giải phóng mọi cam kết cũ phù hợp. Cần cho khách biết số phải trả mới trước khi chấp nhận điều kiện thay đổi.

### 7.2. Xóa một dòng không có nghĩa xóa cùng SKU ở mọi nơi

Nút xóa L3 phải xóa lựa chọn Bình/B-NOW, không xóa cả L1/L2/L4. Nếu xóa hết hàng của Bình, phí giao 25.000đ có thể mất theo chính sách giỏ. Đó là hệ quả tính lại nhóm thực hiện, không phải giảm giá của An.

Xóa L2 trong giỏ chưa chốt làm nền A60 còn 600.000đ, vẫn đủ điều kiện. Theo chương trình giả định, toàn bộ 60.000đ phân bổ cho L1, tiền L1 còn 540.000đ. Không giữ nguyên phần giảm 40.000đ của L1 nếu đang tính mới cả giỏ, cũng không áp quy tắc trả một phần sau chấp nhận vào một giỏ còn thay đổi tự do. Hai mốc nghiệp vụ khác nhau có thể cho cách xử lý khác nhau nhưng phải được giải thích.

### 7.3. Phản hồi cũ không được ghi đè lựa chọn mới

Khách đổi L2 sang khắc Lâm, rồi đổi lại Lan trước khi yêu cầu trước trả về. Phản hồi của bản Lâm không được làm màn hình quay lại Lâm hoặc làm đơn mang nội dung mà khách không chấp nhận. Mỗi cập nhật cần có căn cứ xác định bản nào còn hiện hành và bản báo giá nào tương ứng.

Cùng tổng tiền không phải bằng chứng đồng ý: khắc Lan và Lâm đều 40.000đ nhưng hàng tạo ra khác nhau. Khi sửa cấu hình có ý nghĩa, bản xem lại phải nêu sự khác biệt đó, không chỉ ghi “tổng không đổi”.

## 8. Giữ nguyên ý nghĩa dòng khi chuyển từ giỏ sang đơn

Một dòng giỏ là dự kiến; một phần đơn đã chấp nhận là căn cứ để thực hiện. Chuyển giỏ sang đơn cần mang theo đủ thông tin để trả lời “khách đã mua gì từ ai theo điều kiện nào”, kể cả danh mục sau đó đổi.

Tối thiểu cần bảo toàn:

- Định danh nhà bán, chào bán, biến thể và đơn vị bán; nhãn tại thời điểm khách xác nhận.
- Cấu hình được xác nhận, liên kết thành phần/dịch vụ/quà hoặc combo nếu có.
- Loại mua và điều kiện cung ứng, thanh toán; đợt đặt trước hoặc điểm nhận do khách chọn nếu là cam kết.
- Lượng được chấp nhận, nguồn số lượng bị giữ và liên kết thực hiện có thể phát sinh sau.
- Giá các cấu phần, tập ưu đãi áp dụng, nền tính, phần phân bổ và tổng phải trả của từng đơn vị hoặc quy tắc tách được kiểm chứng.
- Phiên bản điều kiện/báo giá khách đã chấp nhận; thời điểm và kết quả quyết định.
- Liên kết từ đơn vị đơn đến đúng lựa chọn giỏ nguồn và ý định đặt, phục vụ giải thích thao tác lặp.

Không nhất thiết hiện tất cả thành cột cho người mua. Nhưng các thông tin ảnh hưởng đến lựa chọn phải được thể hiện đủ rõ; dữ liệu để đối soát cần được giữ trong phạm vi cần thiết. Nội dung khắc có thể là tên riêng. Không dùng thông tin đó làm nhãn công khai hoặc ghi tràn ra nơi không cần xem.

Một dòng đơn có thể được giao qua nhiều kiện; nhiều dòng có thể dùng cùng một nguồn tồn. Các quan hệ này không làm mất ranh giới giá và quyền của từng dòng. Ngược lại, nếu hệ thống tách một dòng thành nhiều phần thực hiện, phải bảo toàn tổng lượng và tổng tiền, không nhân phí khắc một lần thành phí cho mỗi kiện.

Khi nhà bán không còn cung cấp chào bán cũ, không đổi lịch sử đơn sang chào bán mới. Nếu cần phương án thay thế, đó là một quyết định có liên kết và chấp thuận phù hợp, không phải sửa dữ liệu cũ cho giống tình trạng hiện tại.

## 9. Đồng thời, gửi lại và tiền đến muộn làm lộ lỗi phân biệt dòng

### 9.1. Hai người mua bình cuối của Bình

L3 dùng một bình cuối thuộc Bình/B-NOW. Hai giỏ có thể cùng hiển thị “còn hàng” trước cam kết. Khi hai ý định đặt được phân xử, chỉ một ý định được giữ đơn vị đó. Bên còn lại không được tự chuyển sang bình An hoặc giữ một suất P7 vì cùng mã B750.

Theo chính sách tất-cả-hoặc-chọn-lại của ví dụ, nếu L3 không giữ được thì không chấp nhận ngầm toàn giỏ thiếu L3. Các giữ tạm đã có cho An phải được giải quyết nhất quán, không để khách bị mất quyền hoặc tồn treo mà không có đơn tương ứng. Nếu sản phẩm thực tế hỗ trợ chấp nhận từng nhóm nhà bán, cần có chính sách khác được khách hiểu và đồng ý; không trộn hai mô hình trong cùng tiêu chí.

### 9.2. Một lần thêm bị gửi lại khác với hai lần thêm thật

Khách bấm thêm một bình thường vào L1 nhưng mất phản hồi. Gửi lại cùng thao tác không được cộng hai lần. Hai lần bấm mới có chủ ý lại có thể là tăng thêm hai chiếc. Cần nhận diện **ý định thao tác** chứ không suy “cùng SKU trong thời gian gần nhau chắc là trùng”.

Với đặt hàng, gửi lại cùng ý định sau khi mất phản hồi phải tìm đúng kết quả hiện có: cùng đơn và cùng bản cấu hình đã chấp nhận, không tạo đơn thứ hai hoặc đổi giá theo lúc gửi lại. Nếu nội dung gửi lại khác cấu hình, số lượng hay nhà bán, phải trả kết quả xung đột phù hợp; không coi cùng mã thao tác là cho phép thay nội dung của giao dịch đã chốt.

### 9.3. Thanh toán sau khi giữ đã hết hạn

Nhánh độc lập của G-24: đơn chưa thu, giữ hàng hết hạn hợp lệ và được giải phóng; bình cuối của Bình đã thuộc giao dịch khác. Một khoản tiền cho đơn cũ đến sau đó không tự làm L3 có hàng, không cho phép lấy bình của An và không tự đổi sang đặt trước.

Giả định chính sách nhánh này không tiếp tục đơn khi thiếu L3 và không có chấp thuận thay thế. Nếu thực nhận toàn bộ 1.485.000đ, cần ghi nhận đúng khoản thu và mở nghĩa vụ trả lại toàn bộ 1.485.000đ; trạng thái “đã nhận tiền nhưng không thực hiện” khác “đơn giao thành công”. Chỉ báo đã hoàn khi có kết quả hoàn thành công. Gửi lặp thông báo thu hoặc hoàn không được tạo khoản tiền thứ hai.

Nếu chính sách cho phép giữ lại mới khi còn đủ nguồn và còn trong phạm vi được phép, đó là một lần đánh giá mới với kết quả rõ ràng. Không tái sử dụng mù bản tồn cũ. Mọi khác biệt có ý nghĩa về bên bán, thành phẩm, hạn giao hoặc tiền đều cần xử lý theo quy tắc chấp thuận tương ứng.

### 9.4. Hai hồ sơ cùng trả một SKU

Khách có L1 và L3, mỗi bên đều là bình thường. Một nhân viên mở trả L1 của An, nhân viên khác mở trả L3 của Bình. Hai hồ sơ có thể độc lập nếu đúng hai đơn vị khác nhau, không được chặn chỉ vì cùng SKU. Ngược lại, hai hồ sơ cùng chọn một đơn vị L1 phải được phân xử để không hoàn hai lần.

Đối tượng chống trùng là đơn vị/quyền hoàn cụ thể và nghĩa vụ đang xử lý, không phải mã sản phẩm chung. Hạn mức hoàn phải tính cả phần đã thành công và phần đang chiếm quyền thực hiện. Mất phản hồi không làm phần đang chờ trở thành khả dụng lần nữa.

## 10. Dữ liệu và luồng giải thích quyết định

### 10.1. Giữ dữ liệu theo câu hỏi, không theo số lượng trường

| Câu hỏi cần trả lời | Bằng chứng cần giữ theo giao dịch | Sai lệch khi thiếu |
|---|---|---|
| Ai phải thực hiện món này? | Nhà bán và chào bán tại bản chốt | Chuyển yêu cầu sang bên chỉ tình cờ trùng mã |
| Khách chọn thành phẩm nào? | Biến thể và cấu hình xác nhận | Giao sai tên khắc hoặc quy cách |
| Vì sao không gộp? | Những khác biệt có ý nghĩa | Nhân viên tự gộp để màn hình gọn hơn |
| Vì sao hưởng mã này? | Tập hợp lệ và phần tiền từng cấu phần | Mã An giảm cho Bình hoặc phí khắc |
| Tồn nào bị dùng? | Nguồn vật lý/quota và lượng liên quan | Tách dòng tạo ra số có thể hứa bán giả |
| Vì sao thu số này? | Giá chốt, phân bổ, phí và bản đồng ý | Tính lại từ giá hiện tại |
| Vì sao hoàn cho dòng này? | Đơn vị được trả, nguồn thu, đã/đang hoàn | Hoàn nhầm bên hoặc vượt số đã thu |
| Vì sao thao tác lặp không cộng thêm? | Ý định thao tác và kết quả gắn với nội dung | Cộng lượng hoặc tạo đơn lặp |

Không đưa thông tin thanh toán nhạy cảm vào khóa dòng hoặc dùng nội dung cá nhân hóa để nhận diện khách giữa các nhà bán. Dữ liệu cần đủ để thực hiện và đối chiếu, không phải thu mọi thông tin có thể có.

### 10.2. Sơ đồ quyết định ở mức nghiệp vụ

```mermaid
flowchart TD
    A["Khách thêm một lựa chọn mua"] --> B["Xác định nhà bán, chào bán và biến thể"]
    B --> C["Chuẩn hóa cấu hình theo quy tắc đã công bố"]
    C --> D["So sánh điều kiện và vai trò thương mại"]
    D --> E{"Có dòng tương đương được phép gộp?"}
    E -->|Có| F["Đề xuất lượng mới trên đúng dòng"]
    E -->|Không| G["Tạo lựa chọn riêng có liên kết cần thiết"]
    F --> H["Tính lại giá, tập ưu đãi và nhu cầu nguồn chung"]
    G --> H
    H --> I{"Khách đồng ý bản hiện hành và đủ nguồn để chốt?"}
    I -->|Không| J["Giải thích khác biệt; chưa tự thay bên bán hoặc điều kiện"]
    I -->|Có| K["Chốt dòng và giữ đúng nguồn một lần"]
    K --> L["Thực hiện theo cấu hình và cam kết đã lưu"]
    L --> M["Khi trả: chọn đúng đơn vị, dùng phân bổ lịch sử"]
```

Sơ đồ không nói giỏ đã giữ tồn ngay khi thêm. Bước giữ nằm ở mốc chấp nhận theo chính sách ca này. Nếu một mô hình cho giữ sớm, phải mô tả hạn giữ và giải phóng riêng; không dùng cùng một từ “có hàng” cho cả dự kiến lẫn cam kết.

## 11. Tiêu chí nghiệm thu phải nhìn thấy sai khác theo dòng

Các ca dưới đây dùng G-24 và các giả định mục 6, trừ khi nêu nhánh độc lập. Không cộng lượng hoặc tiền của những ca thay thế vào lịch sử ca chính.

| Mã | Given/When rút gọn | Then: kết quả có thể đối chiếu |
|---|---|---|
| AC01 | An và Bình cùng ghi mã B750; khách thêm mỗi bên một chiếc | Hai chào bán được phân biệt, không cộng vào một dòng vô danh |
| AC02 | Thêm hai lần mới lựa chọn tương đương L1 | Lượng tăng đúng ý định; giá và nguồn chung được xét lại |
| AC03 | Gửi lại cùng một thao tác thêm L1 sau mất phản hồi | Chỉ cộng lượng một lần, trả kết quả của cùng thao tác |
| AC04 | L1 không khắc và L2 khắc Lan cùng chào bán gốc | Giữ hai cấu hình; L2 có phí khắc đúng một lần mỗi đơn vị được cấu hình |
| AC05 | Khắc Lan và Lâm có giá bằng nhau | Không tự gộp hoặc thay nội dung vì tổng không đổi |
| AC06 | Cùng cấu hình nhưng thứ tự thuộc tính hiển thị khác | Theo quy tắc chuẩn hóa được chấp thuận; không tách chỉ do thứ tự |
| AC07 | L1 giao ngay và L4 đặt trước cùng biến thể | Không gộp; giữ riêng giá, đợt P7 và cam kết thực hiện |
| AC08 | Tính A60 cho G-24 | Nền 900.000đ; giảm L1 40.000đ, L2 20.000đ; L3/L4/phí khắc không nhận giảm |
| AC09 | Đối chiếu G-24 trước thu | Các dòng sau giảm 1.430.000đ, phí 55.000đ, tổng 1.485.000đ |
| AC10 | Giữ G-24 khi đủ nguồn như dữ kiện | An giao ngay giữ 3, Bình giữ 1, P7 giữ 1 suất; không giữ 4 bình An giao ngay |
| AC11 | Tăng L1 lên ba trong khi L2 còn một, An chỉ có ba bình | Báo thiếu một bình nguồn chung; không giảm L2 hoặc đổi sang P7 tự động |
| AC12 | Hai khách cùng đặt bình cuối của Bình | Chỉ một ý định được giữ đơn vị đó; không lấy bình An thay thế ngầm |
| AC13 | L3 thất bại khi chốt theo chính sách toàn giỏ | Không tự chấp nhận phần còn lại; mọi giữ tạm được giải quyết nhất quán |
| AC14 | Xóa L3 khỏi giỏ chưa chốt | Chỉ bỏ dòng Bình; tính lại phí nhóm Bình theo chính sách, không xóa L1/L2/L4 |
| AC15 | Xóa L2 khỏi giỏ chưa chốt | Nền A60 còn 600.000đ; giảm L1 thành 60.000đ, L1 ròng 540.000đ |
| AC16 | Khách đổi L2 Lan sang Lâm rồi lại Lan; phản hồi Lâm tới muộn | Bản Lan hiện hành không bị ghi đè; đơn chỉ dùng bản khách xác nhận |
| AC17 | Gửi lại ý định đặt đã thành công, danh mục vừa đổi giá | Cùng đơn/bản chốt; không tạo giữ hoặc thu mới, không xét lại theo giá mới |
| AC18 | Cùng mã ý định nhưng đổi nhà bán/cấu hình gửi lại | Có kết quả xung đột rõ, không sửa ngầm giao dịch đã chốt |
| AC19 | Giá danh mục L1 tăng sau chấp nhận | Lịch sử 280.000đ/đơn vị của L1 không bị viết lại |
| AC20 | Hồ sơ chấp nhận trả một L1 theo ca chính | Duyệt 280.000đ; sau hoàn ròng 1.205.000đ; gắn đúng nhà bán An |
| AC21 | Hai hồ sơ cùng yêu cầu hoàn cùng một đơn vị L1 | Không cấp trùng; phần đang thực hiện cũng chiếm hạn mức |
| AC22 | Một hồ sơ trả L1, hồ sơ khác trả L3 | Không chặn chỉ vì cùng SKU; xét đúng đơn vị và nhà bán từng hồ sơ |
| AC23 | Hết giữ, thiếu L3, nhận tiền muộn theo nhánh không tiếp tục | Ghi thực nhận và nghĩa vụ hoàn 1.485.000đ; không tự đặt thay từ An/P7 |
| AC24 | Một mã hiển thị đổi tên, ánh xạ chào bán không đổi | Không tạo lựa chọn mua mới chỉ vì tên mã; lịch sử đơn vẫn giải thích được |

Ngoài kiểm tra tổng tiền, cần kiểm tra những điều **không được xảy ra**: không thêm suất ưu đãi, không nhân lượng nguồn chung, không đổi thành phẩm và không chuyển trách nhiệm nhà bán. Một tổng cuối trùng đáp án vẫn có thể che hai lỗi bù trừ nhau.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả trong giao dịch | Cách sửa yêu cầu |
|---|---|---|
| Dùng SKU hiển thị làm khóa gộp duy nhất | Gộp An/Bình, mất trách nhiệm thực hiện | Xác định phạm vi mã và căn cứ nhà bán/chào bán |
| Coi mọi thuộc tính là khóa tách | Đổi ảnh hoặc tên sinh dòng mới vô ích | Chỉ dùng khác biệt làm thay đổi ý nghĩa mua; tách nhãn khỏi lựa chọn |
| Bỏ dấu hoặc đổi chữ khắc để so sánh | Thành phẩm không đúng khách xác nhận | Chuẩn hóa theo quy tắc tạo sản phẩm đã được chấp thuận |
| Khác dòng nên không cộng nhu cầu tồn | Bán bốn bình từ nguồn ba bình trống | Cộng theo đối tượng tồn thực sự sau khi bảo toàn từng cấu hình |
| Tách cấu hình để né giới hạn mỗi khách | Vượt hạn mức của cùng chương trình | Định nghĩa tập cộng lượng độc lập với khóa gộp |
| Cộng mọi dòng cùng SKU vào mã nhà bán | A60 giảm cả L3 hoặc đặt trước | Lưu tập xét và tập nhận giảm đúng phạm vi |
| Bằng giá thì cho là cùng lựa chọn | Gộp giao ngay/đặt trước hoặc Lan/Lâm | So sánh cam kết và thành phẩm, không chỉ số tiền |
| Khác giá thì luôn sinh dòng mới | Giỏ bị nhân bản mỗi lần báo giá lại | Giữ định danh thao tác, quản lý phiên bản giá và chấp thuận |
| Gộp quà với hàng mua vì cùng mã | Thu tiền quà hoặc hoàn tiền chưa từng trả | Giữ vai trò và nguồn quyền quà tách biệt |
| Đổi nhà bán bằng cập nhật nhãn | Lấy sai tồn, phí và nơi nhận trả | Xử lý thay chào bán như quyết định mua mới, đối chiếu cam kết cũ |
| Hoàn theo giá rẻ nhất của cùng SKU | Mất quyền của người mua món đắt hơn | Dùng đơn vị đã chốt và phân bổ lịch sử tương ứng |
| Chỉ chống trùng theo mã sản phẩm | Chặn hai món độc lập hoặc hoàn trùng một món | Nhận diện ý định và quyền trên đúng đơn vị/nguồn tiền |
| Thấy tiền muộn thì tự chọn nguồn hàng khác | Giao sai bên bán hoặc trễ hạn không được đồng ý | Ghi nhận thu, đánh giá lại có giới hạn và xin lựa chọn khi điều kiện đổi |
| Dùng nhóm thu gọn làm đối tượng sửa duy nhất | Không biết tăng, xóa hoặc trả món nào | Cho chọn dòng con và giữ liên kết xuyên suốt |

Để phát hiện lỗi nhanh, hỏi bộ phận hỗ trợ một câu thực tế: “Khách nói muốn trả bình An không khắc, hệ thống chọn được chính xác chiếc đã mua và số hoàn của chiếc đó không?”. Nếu phải chọn theo ảnh hoặc giá hiện tại, ranh giới dòng đang thiếu.

## Bài thực hành

### Bài 1. Quyết định tách hay gộp trước khi tính tiền

Giỏ độc lập có các lựa chọn sau, tất cả chưa có cam kết giá/tồn:

- D1: nhà bán M, chào bán M10, áo xanh cỡ M, không in tên, một chiếc, mua lẻ giao ngay.
- D2: cùng nhà bán/chào bán và lựa chọn như D1; thứ tự thuộc tính trên màn hình đảo lại.
- D3: cùng như D1 nhưng in “Minh”.
- D4: nhà bán N cũng ghi mã hàng A10 và dùng ảnh giống D1; chưa có ánh xạ đáng tin cậy đến biến thể của M.
- D5: cùng mẫu áo của M nhưng thuộc một suất đặt trước đợt T2, giá bằng giá giao ngay.
- D6: một áo cùng biến thể của M làm quà 0đ do chương trình G10 cấp, có định danh quyền quà riêng.

Yêu cầu:

1. Chọn những lựa chọn được phép gộp và nêu căn cứ.
2. Với từng lựa chọn không gộp, xác định khác biệt phải bảo toàn.
3. Có thể hiện tất cả dưới một nhóm “Áo A10” không? Nút tăng ở đầu nhóm cần xử lý thế nào?
4. Nếu giới hạn chương trình là tối đa ba áo của mẫu M cho một khách, có mặc định kiểm tra ba chiếc trên từng dòng riêng không?

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

1. D1 và D2 có thể gộp nếu thứ tự thuộc tính không thay đổi cấu hình, mọi điều kiện khác khớp và không có phần lượng được bảo lưu riêng. Tổng là hai chiếc; tính lại giá/hạn mức trên tổng lượng phù hợp.
2. D3 khác nội dung thành phẩm. D4 khác nhà bán/chào bán và chưa đủ bằng chứng cùng biến thể; ảnh và chuỗi mã không chứng minh tương đương. D5 khác phương thức/đợt cung ứng dù bằng giá. D6 khác vai trò và nguồn quyền quà, không biến thành món trả tiền hoặc nhận tiền hoàn riêng do gộp.
3. Có thể thu gọn trình bày nếu vẫn thấy rõ nhà bán, cấu hình và điều kiện của các dòng con. Nút tăng phải cho biết tăng dòng nào; nếu không xác định được thì yêu cầu chọn, không mặc định dòng rẻ nhất.
4. Không. Nếu chính sách định nghĩa tập theo mẫu M, phải cộng các lượng thuộc tập đó theo quy tắc, độc lập với việc tách cấu hình. Cần xác định quà, đặt trước và các phạm vi loại trừ có được tính hay không, không tự bịa từ cấu trúc dòng.

</details>

### Bài 2. Một nguồn bình trống, hai cấu hình và một mã của nhà bán

Giỏ độc lập gồm:

| Dòng | Lựa chọn | Số lượng | Giá |
|---|---|---:|---:|
| R1 | Nhà bán S, bình trống giao ngay | 2 | 240.000đ/chiếc |
| R2 | Nhà bán S, cùng bình khắc “An” | 1 | 240.000đ bình + 30.000đ khắc |
| R3 | Nhà bán T, cùng biến thể bình trống | 1 | 230.000đ/chiếc |

S có 3 bình trống dùng chung cho R1/R2. Mã S72 giảm 72.000đ khi tiền bình của S đủ 600.000đ, phân bổ theo phần bình, không gồm khắc; T không tham gia. Phí S là 20.000đ, T là 15.000đ. Không có giảm khác. Sau thu đủ và giao, chính sách hồ sơ trả giả định bảo lưu giá các món còn giữ, không thu hồi giảm, không hoàn phí giao. Hồ sơ chấp nhận trả một R1.

Yêu cầu:

1. Tính nền nhận giảm, giảm và tiền ròng từng dòng, tổng phải trả.
2. Tính lượng phải giữ ở S và T; nếu tăng R1 thêm một chiếc thì sai khác nào phải báo?
3. Tính số hoàn của một R1 và đối chiếu tiền ròng còn giữ sau hoàn thành công.
4. Chỉ ra vì sao không dùng giá R3 để hoàn cho R1 và vì sao không trả phí khắc của R2 trong hồ sơ này.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

1. Tiền bình S = 480.000 + 240.000 = 720.000đ, đủ ngưỡng. R1 nhận 48.000đ giảm, ròng 432.000đ; mỗi chiếc 216.000đ. R2 nhận 24.000đ giảm, phần bình 216.000đ cộng khắc 30.000đ = 246.000đ. R3 ròng 230.000đ. Hàng/dịch vụ sau giảm = 908.000đ. Cộng phí 35.000đ, tổng phải trả 943.000đ.
2. S giữ 2 + 1 = 3 bình trống; T giữ 1. Tăng R1 thành 3 làm nhu cầu S thành 4, thiếu một bình. Không bỏ khắc R2 hoặc thay một chiếc sang T để làm đủ hàng ngầm.
3. Hoàn 216.000đ cho một R1. Ròng sau hoàn = 943.000 − 216.000 = 727.000đ. Phần còn giữ là R1 một chiếc 216.000 + R2 246.000 + R3 230.000 + phí 35.000 = 727.000đ.
4. R3 là giao dịch của nhà bán T với điều kiện/giá riêng, không phải căn cứ tiền của R1. R2 vẫn được khách giữ và hồ sơ không chọn đơn vị đó, nên không có căn cứ hoàn dịch vụ khắc của R2. Việc chung biến thể không chuyển tiền giữa các dòng.

</details>

### Bài 3. Đặc tả gửi lại và thay cấu hình mà không nhân cam kết

Một giỏ độc lập có L-A: hai cốc nhà bán P, không in; L-B: một cốc P in “Hoa”. Cả hai dùng cùng nguồn ba cốc trống. Điều kiện hiện hành khác nhau về phí in và yêu cầu thành phẩm, vì vậy không gộp. Khách gửi thao tác đổi L-B thành in “Hòa”, rồi đổi lại “Hoa”. Phản hồi “Hòa” tới sau. Tiếp đó khách đặt giỏ và mất phản hồi. Khách gửi lại cùng ý định đặt, nhưng một tab cũ lại gửi cùng mã ý định với L-B không in. Một khách khác đang cùng tranh cốc cuối. Không có chính sách tự thay nhà bán hoặc tự chấp nhận thiếu hàng.

Yêu cầu:

1. Mô tả bản cấu hình nào được phép hiển thị/chốt và cách xử lý phản hồi đến muộn.
2. Viết kết quả mong đợi cho hai trường hợp: ý định đặt đã chấp nhận trước khi mất phản hồi; ý định chưa chấp nhận vì không giữ đủ ba cốc.
3. Xử lý thế nào khi cùng mã ý định nhưng nội dung không in khác với bản in đã gửi?
4. Nêu dữ liệu tối thiểu để chứng minh không có đơn, giữ tồn hoặc khoản thu lặp. Nếu một khoản tiền thật đến sau khi giữ hết hạn và nguồn không còn đủ, cần giữ ranh giới nào?

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

1. Bản “Hoa” sau cùng còn hiện hành phải được giữ; phản hồi “Hòa” cũ không được ghi đè. Khách cần thấy nội dung in và giá/phí tương ứng trước chấp nhận, không chỉ thấy tổng tiền. “Hoa” và “Hòa” không được tự chuẩn hóa thành cùng nội dung nếu thành phẩm khác.
2. Nếu đã chấp nhận, gửi lại trả đúng đơn và cấu hình đã chốt; cùng nhu cầu ba cốc, không tạo giữ hoặc đơn mới. Nếu chưa chấp nhận vì thiếu nguồn, trả rõ chưa có cam kết theo mô hình toàn giỏ; giải quyết giữ tạm nhất quán, không tự chuyển L-B sang không in hay chấp nhận hai chiếc còn lại. Khách có thể chọn giỏ mới cho một ý định mới theo quy tắc.
3. Không dùng mã trùng để sửa giao dịch. Trả kết quả xung đột hoặc trạng thái của ý định gốc và yêu cầu thao tác thay đổi phù hợp. Nếu đã có đơn, thay đổi phải đi qua luồng sửa/hủy được cho phép, không viết đè cấu hình lịch sử.
4. Cần nhận diện ý định, nội dung/bản giỏ được gửi, cấu hình đã đồng ý, kết quả chấp nhận, liên kết đơn, lượng giữ theo nguồn, trạng thái/giải phóng và các khoản thu thực tế. Tiền đến muộn không tạo ra cốc, không đổi thành phẩm và không xác nhận giao thành công. Ghi nhận khoản thu đúng một lần, xử lý nghĩa vụ tiền theo chính sách không tiếp tục hoặc đánh giá mới có giới hạn; chỉ báo hoàn khi có kết quả thành công. Không dùng SKU chung làm bằng chứng các hiệu ứng là một hay hai lần.

</details>

### Bài 4. Thiết kế hai hồ sơ cùng SKU nhưng khác nhà bán và nguồn giữ

Tình huống độc lập với G-24 và ba bài trước. Giỏ K40 chọn cùng biến thể cốc C220 nhưng có bốn dòng:

| Dòng | Lựa chọn đã xác định | Số lượng | Giá trước giảm |
|---|---|---:|---:|
| U1 | Nhà bán U, chào bán U-NOW, không in, giao ngay | 2 | 220.000đ/chiếc |
| U2 | U/U-NOW, in “Mai”, giao ngay | 1 | 220.000đ cốc + 30.000đ in |
| V1 | Nhà bán V, V-NOW, không in, giao ngay | 1 | 210.000đ/chiếc |
| U3 | U/U-PRE, không in, đặt trước đợt P5 | 1 | 200.000đ/chiếc |

U có ba cốc trống dùng chung U1/U2; V có đúng một cốc; P5 còn hai suất độc lập. Mã U66 giảm 66.000đ khi tiền cốc giao ngay của U đủ 600.000đ, phân bổ theo tiền cốc, loại phí in/V1/U3. Phí U 20.000đ cho cả nhóm kể cả giao P5 sau; phí V 15.000đ. Chỉ chấp nhận toàn giỏ khi đủ nguồn; thêm giỏ chưa giữ. Sau thu đủ và giao đủ, hồ sơ được nhận trả một đơn vị U1 và một đơn vị V1, bảo lưu giảm của phần còn giữ, không hoàn phí. Hai nhân viên dùng hai hồ sơ khác nhau cho hai đơn vị này; lệnh hoàn U1 còn chờ trong khi V1 đã thành công. Chưa có hồ sơ trả U2/U3.

Yêu cầu:

1. Lập bản chốt bốn dòng, tập nhận U66, tiền từng đơn vị và tổng; nêu vì sao không thể gộp U1/U2/V1/U3 chỉ vì cùng biến thể.
2. Lập kết quả giữ theo nguồn và tiêu chí khi V bị khách khác giữ trước chấp nhận. Nêu đúng phạm vi phần giữ được phép giải phóng.
3. Tính hạn mức hoàn, H/P của từng hồ sơ và tiền ròng sau khi cả hai thành công. Viết kết quả khi gửi lại hồ sơ U1 trong lúc chờ và khi một hồ sơ khác chọn lại cùng đơn vị U1.
4. Thiết kế tối thiểu năm trường/bằng chứng của sổ quyết định và ba tiêu chí Given–When–Then bao phủ: hai nhà bán cùng SKU, bản cấu hình cũ tới muộn và tiền đến sau giải phóng. Nhánh tiền muộn giả định không tiếp tục đơn và thực nhận toàn bộ số phải trả của bản gốc.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

1. U1/U2 khác thành phẩm do in; V1 khác bên bán/chào bán; U3 khác phương thức và đợt cung ứng. Nền U66 là 2 × 220.000 + 220.000 = 660.000đ. U1 nhận 44.000đ, ròng 396.000đ, mỗi chiếc 198.000đ. U2 nhận 22.000đ ở tiền cốc; ròng 198.000 + 30.000 = 228.000đ. V1 210.000đ, U3 200.000đ không nhận giảm. Các dòng ròng 1.034.000đ; cộng phí 35.000đ = **1.069.000đ**. Phần U cả phí 844.000đ; phần V cả phí 225.000đ. Đừng cộng phí in hai lần: nó đã nằm trong U2.
2. Khi chấp nhận đủ nguồn, giữ U-NOW ba cốc, V-NOW một cốc, P5 một suất; khả dụng 0/0/1. Nếu V đã thuộc khách khác thì không chấp nhận thiếu V1 và không chuyển V1 sang U. Mọi giữ tạm thuộc chính ý định K40 cần được hoàn nguyên theo kết quả không chấp nhận; không giải phóng giữ của khách khác. Không lấy số dòng U1/U2 làm hai nguồn cốc riêng.
3. Quyền hoàn U1 là 198.000đ, V1 là 210.000đ. Trong mốc đã nêu, U1 có H = 0đ/P = 198.000đ; V1 có H = 210.000đ/P = 0đ; tổng H = 210.000đ/P = 198.000đ. Gửi lại U1 trả cùng hồ sơ/lệnh chờ; hồ sơ khác chọn lại chính đơn vị U1 không được cấp quyền trùng. Hai hồ sơ chọn hai đơn vị khác nhà bán không bị chặn chỉ vì cùng C220. Khi cả hai thành công, H = 408.000đ/P = 0đ, ròng **661.000đ**. Đối chiếu U: 198.000 + 228.000 + 200.000 + 20.000 = 646.000đ; V còn phí 15.000đ; tổng 661.000đ. Chưa có căn cứ hoàn phí in U2 hoặc tiền U3.
4. Sổ cần liên kết: ý định và bản giỏ đã đồng ý; nhà bán/chào bán/biến thể; nội dung in/đợt P5 và phiên bản; đơn vị/nguồn giữ; nền giảm/phân bổ/nguồn thu; hồ sơ chọn đơn vị và lệnh tiền; H/P cùng kết quả sự kiện đã xử lý. Ba tiêu chí mẫu:
   - **Given** U1 và V1 đã được giao, thuộc hai đơn vị khác bên bán; **When** chấp nhận hai hồ sơ trả hợp lệ; **Then** mở đúng hai nghĩa vụ 198.000đ và 210.000đ, không lấy cùng SKU để gộp hoặc chặn nhầm.
   - **Given** khách đã đổi U2 từ in Mai sang My rồi trở lại Mai ở bản mới nhất; **When** phản hồi My cũ tới; **Then** giữ Mai hiện hành, không chốt My chỉ vì phí in bằng nhau, bản đồng ý phải chỉ đúng nội dung.
   - **Given** nhánh độc lập đã hết giữ, không tiếp tục K40 do thiếu V1; **When** thực nhận muộn 1.069.000đ; **Then** ghi một khoản thu, một nghĩa vụ hoàn toàn bộ 1.069.000đ; không tự dùng nguồn U/P5 và không báo đã hoàn trước kết quả thành công.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng mã danh mục và cùng giá vẫn có thể phải giữ hai dòng mua riêng?
2. Tách bình khắc và bình thường thành hai dòng có làm nhu cầu tồn của chúng độc lập không? Vì sao?
3. Giá dự kiến của một dòng đổi có luôn buộc sinh một dòng mới không, và khác gì hai phần lượng được bảo lưu hai điều kiện?
4. Khách yêu cầu xóa nhóm thu gọn cùng SKU: cần quyết định gì trước khi thực hiện để không đổi ý định mua?
5. Vì sao hai hồ sơ khác nhà bán nhưng cùng SKU có thể được hoàn độc lập, còn hai hồ sơ cùng đơn vị phải được phân xử cả khi lệnh tiền chưa có kết quả?
6. Khi danh mục đổi tên chào bán sau khi giao, căn cứ nào quyết định nơi nhận trả và số tiền của một đơn vị đã mua?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Mã quy về hàng để nhận diện, còn lựa chọn mua gồm bên bán, cấu hình, vai trò và điều kiện. Lan/Lâm hoặc giao ngay/đặt trước có thể bằng giá nhưng khác thành phẩm hoặc nghĩa vụ, nên giá không chứng minh tương đương.
2. Không. Hai dòng có thể cùng dùng bình trống ở một kho; tổng giữ phải cộng theo nguồn thực sự. Tách cấu hình giúp giao đúng, không tạo thêm đơn vị vật lý hoặc nới hạn mức mỗi khách.
3. Không. Dòng chưa chốt có thể giữ định danh để sửa nhưng nhận phiên bản báo giá mới. Hai phần lượng có hai cam kết giá/điều kiện cần bảo lưu lại phải còn phân biệt và truy vết được, dù giao diện cho thu gọn.
4. Phải xác định khách muốn xóa mọi dòng con hay một lựa chọn cụ thể và cho biết phần nào bị tác động. Nhóm trình bày không đủ để quyết định tự xóa nhà bán khác hoặc đổi phạm vi ưu đãi mà không giải thích.
5. Quyền hoàn gắn với đơn vị và nguồn tiền đã chốt, không với mã chung. Hai đơn vị khác nhau có quyền riêng; một đơn vị đang có nghĩa vụ chờ đã chiếm quyền thực hiện, nếu cấp tiếp sẽ có thể hoàn trùng khi cả hai lệnh cùng thành công.
6. Dùng lịch sử nhà bán/chào bán, bản cấu hình và điều kiện đã được chấp nhận cùng phân bổ/thu/hoàn của đơn vị. Ánh xạ mới có thể hỗ trợ tra cứu nhưng không được chuyển trách nhiệm hoặc tính lại tiền theo giá hiện tại.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt rõ mã danh mục, chào bán theo nhà bán, dòng giỏ và đơn vị đã chấp nhận; không dùng SKU đơn lẻ thay cả bốn.
- [ ] Chạy cặp cùng mã khác nhà bán, cùng giá khác cấu hình và giao ngay/đặt trước; chỉ gộp khi mọi khác biệt có ý nghĩa đều tương đương.
- [ ] Kiểm chứng đổi tên/ảnh/thứ tự thuộc tính không sinh dòng mới vô cớ; chuẩn hóa không xóa nội dung thành phẩm khách đã chọn.
- [ ] Cộng đúng nhu cầu nguồn chung giữa các cấu hình; hạn mức chương trình được kiểm tra trên tập đã định nghĩa thay vì từng dòng riêng.
- [ ] Đối chiếu nền và phần nhận giảm của từng nhà bán/cấu phần; tổng giảm đúng ngân sách, phí dịch vụ không lọt vào nền bị loại.
- [ ] Xác nhận nhóm thu gọn vẫn cho chọn đúng dòng con để tăng, sửa hoặc xóa, không tự chọn chào bán thay khách.
- [ ] Lưu bản cấu hình/điều kiện/giá đã đồng ý; phản hồi cũ và danh mục mới không ghi đè cam kết lịch sử.
- [ ] Gửi lại cùng ý định cho đúng kết quả cũ; cùng mã ý định nhưng khác nội dung có kết quả xung đột rõ ràng.
- [ ] Cho hai người tranh nguồn cuối: chỉ một quyền được giữ, bên thất bại không tự đổi nhà bán/cấu hình hoặc giải phóng giữ của người khác.
- [ ] Chọn chính xác đơn vị trả và căn cứ phân bổ; tổng đã/đang hoàn được tính để không cấp trùng, không chặn nhầm đơn vị khác cùng SKU.
- [ ] Kiểm chứng hết hạn và thu muộn không tự tạo lại hàng; nghĩa vụ hoàn, lệnh đang chờ và kết quả thành công được tách và chống ghi lặp.
- [ ] Đối soát tiền ròng với đúng hàng/dịch vụ/phí còn giữ, đồng thời không tự coi hàng nhận trả là tồn bán được hoặc công khai nội dung cá nhân hóa.

## Ghi nhớ

Tóm lại, **sản phẩm giống nhau không đồng nghĩa lựa chọn mua giống nhau**. Một mô hình giỏ đáng tin cậy giữ được khác biệt mà khách quan tâm, đồng thời vẫn cộng đúng nhu cầu nguồn chung và phạm vi ưu đãi. Khi từ một đơn vị đã mua có thể lần ra đúng nhà bán, thành phẩm, điều kiện, lượng cam kết và tiền được hoàn, quy tắc tách/gộp mới thực sự phục vụ giao dịch thay vì chỉ làm màn hình gọn.

## Tài liệu tham khảo

1. [Shopify Storefront API — CartLineInput](https://shopify.dev/docs/api/storefront/latest/input-objects/CartLineInput). Tra cứu cách biểu diễn hàng được chọn, số lượng, thuộc tính bổ sung và kế hoạch mua như những thông tin riêng khi thêm dòng.
2. [Shopify Storefront API — CartLine](https://shopify.dev/docs/api/storefront/latest/objects/CartLine). Tra cứu định danh dòng, hàng hóa, cấu phần tiền, phân bổ giảm, thuộc tính và kế hoạch mua; dùng để đối chiếu thông tin dòng chứ không suy một quy tắc gộp dùng chung cho mọi nền tảng.
3. [commercetools — Carts, LineItem và LineItemDraft](https://docs.commercetools.com/api/projects/carts). Tra cứu sự tách biệt giữa biến thể, dữ liệu tùy chỉnh, kênh chọn giá và kênh cung ứng khi phân tích dòng giỏ; kênh không tự đồng nghĩa nhà bán trong mọi mô hình.

Các nguồn chính thức trên hỗ trợ đối chiếu khái niệm biểu diễn dòng; chính sách A60, giữ toàn giỏ và hoàn trong bài là giả định học tập đã nêu, không phải cam kết mặc định của các nền tảng.
