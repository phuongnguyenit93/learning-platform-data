# Xác định cấp áp dụng giá cho sản phẩm, biến thể và chào bán

> **Trọng tâm:** Xác định nguồn giá hợp lệ cho đúng sản phẩm, biến thể và chào bán trước khi tính tiền từng dòng mua. **Nguyên tắc cốt lõi:** Cấp khai báo không tự tạo quyền áp dụng; phải giữ đúng chủ thể bán, ngữ cảnh và bằng chứng giá đã chấp nhận để không bán sai hoặc hoàn sai tiền.

## Mục tiêu học tập

- Phân biệt giá khai báo, giá kế thừa, giá tổng hợp để trưng bày và giá giao dịch đã chấp nhận.
- Thiết kế bảng nguồn giá có phạm vi chủ thể bán, quyền kế thừa, thứ tự ưu tiên và điểm dừng rõ ràng.
- Kiểm chứng giá tại biên hiệu lực, khi thiếu giá, giá bằng không hoặc nhiều nguồn đồng hạng xung đột.
- Tính tiền giỏ và phân bổ ưu đãi theo dòng, rồi tính khoản hoàn cho đúng lượng đã thực trả.
- Đặc tả kết quả khi giá đổi, nhiều khách tranh lượng cuối hoặc yêu cầu đã chấp nhận được gửi lại.

Một trang áo thun có thể hiện giá “từ 250.000đ”, trong khi chiếc áo đen cỡ M mà khách chọn có giá 315.000đ ở nhà bán S1 và 305.000đ ở nhà bán S2. Các số đó không nhất thiết mâu thuẫn: chúng thuộc những đối tượng và điều kiện mua khác nhau. Mâu thuẫn xuất hiện khi hệ thống lấy giá thấp nhất của sản phẩm làm giá thanh toán cho mọi màu, lấy giá nhà bán này để bán hàng của nhà bán khác, hoặc dùng giá đang mở bán để hoàn tiền cho đơn đã mua trước đó.

Bài học tập trung vào quyết định nghiệp vụ: giá nào được khai báo ở đâu, có được kế thừa không, điều kiện nào quyết định giá thực sự áp dụng và phải giữ bằng chứng nào khi hình thành dòng đơn. Không mặc định mọi nền tảng đều có cùng cấu trúc dữ liệu hay cùng thứ tự ưu tiên.

## 1. Bối cảnh và ranh giới bài toán

Sau khi phân tích một chính sách giá, BA cần bàn giao được ít nhất sáu đầu ra:

1. Phân biệt rõ sản phẩm, biến thể và chào bán trong mô hình của doanh nghiệp.
2. Chỉ ra giá khai báo, giá kế thừa, giá tổng hợp để trưng bày và giá được chấp nhận vào giao dịch.
3. Viết quy tắc chọn nguồn giá cho một tổ hợp khách, kênh, tiền tệ, thời điểm và số lượng xác định.
4. Xử lý được trường hợp thiếu giá, nhiều giá cùng hợp lệ, chào bán bị khóa hoặc giá thay đổi trong lúc khách mua.
5. Lưu được đơn giá, ưu đãi phân bổ và thực trả theo từng dòng để giải thích hủy hoặc hoàn một phần.
6. Viết tiêu chí nghiệm thu cho tranh đơn vị tồn cuối và yêu cầu đặt hàng gửi lại mà không tạo cam kết hay tiền trùng.

**Không thuộc phạm vi chính:** phương pháp định giá dựa trên chi phí, chiến lược cạnh tranh, thuật toán tối ưu doanh thu hay tổ chức sổ kế toán. Chúng có thể cung cấp đầu vào nhưng không thay thế quy tắc xác định giá của giao dịch cụ thể.

Các con số trong bài là dữ liệu giả định phục vụ phân tích. Điều kiện thuế, phí và ưu đãi đều được nêu trong từng tình huống; không suy chúng thành chính sách mặc định của một nền tảng thật.

## 2. Ba cấp đối tượng, ba loại câu hỏi khác nhau

### 2.1. Sản phẩm: một nhóm hàng để mô tả và khám phá

Sản phẩm là thực thể khách nhận biết như “Áo thun Mộc”. Nó gom mô tả, hình ảnh, chất liệu và tập các lựa chọn có thể bán. Khách thường tìm và so sánh ở cấp này nhưng chưa chắc đã chọn đủ thông tin để mua.

Giá khai báo tại sản phẩm có thể mang một trong các nghĩa:

- Giá mặc định được phép kế thừa cho các biến thể đủ điều kiện.
- Giá tham chiếu dùng cho mục đích giới thiệu, không được dùng để nhận đơn.
- Giá chung cho một sản phẩm không có các biến thể phân biệt giá.

BA phải chọn rõ nghĩa đang dùng. Tên trường “giá sản phẩm” không đủ để quyết định có được thu tiền theo giá đó hay không.

### 2.2. Biến thể: lựa chọn hàng cụ thể

Biến thể xác định một tổ hợp có thể giao nhận như “đen, M” hoặc “trắng, M”. Mỗi biến thể có mã định danh riêng và có thể có giá khác nhau. Nếu thuộc tính không tạo ra lựa chọn hàng để giao, đừng tự động coi nó là một biến thể.

Giá cấp biến thể trả lời: **tổ hợp hàng này có mức giá riêng không?** Nó có thể ghi đè giá mặc định của sản phẩm theo một chính sách được cho phép. Việc khách đổi cỡ có thể đồng thời đổi mã biến thể, đơn giá, tồn và điều kiện giao, không chỉ đổi một dòng chữ trên giao diện.

Không cộng giá sản phẩm và giá biến thể nếu mô hình đang dùng **giá thay thế**. Ví dụ giá sản phẩm 300.000đ và giá biến thể 320.000đ nghĩa là biến thể có giá 320.000đ, không phải 620.000đ. Nếu doanh nghiệp dùng phụ thu 20.000đ thì đó là mô hình khác, phải đặt tên và viết công thức riêng.

### 2.3. Chào bán: ai bán lựa chọn đó, theo điều kiện nào?

Chào bán là một đề xuất mua có thể giao dịch của một nhà bán hoặc một đơn vị bán đối với biến thể xác định. Ngoài hàng hóa, nó có thể gắn với kênh, vùng phục vụ, phương thức đáp ứng, kỳ hạn hoặc điều kiện khác có ý nghĩa cho giá.

Giá cấp chào bán trả lời: **khách đang mua biến thể này từ đề xuất bán nào?** Hai nhà bán cùng có hàng đen cỡ M không có nghĩa họ phải dùng chung giá, cùng tồn hoặc cùng chính sách giao.

Không nhất thiết mỗi kho phải tạo một chào bán riêng. Nếu kho chỉ là nguồn thực hiện nội bộ và không thay đổi đề xuất thương mại, tạo nhiều chào bán giả sẽ làm người học nhầm phạm vi. Ngược lại, nếu hai lựa chọn giao có giá hàng, phí, quyền hủy hoặc chủ thể bán khác nhau thì cần giữ đủ định danh để không ghép chúng thành một lời hứa.

| Cấp | Ví dụ định danh | Câu hỏi chính | Rủi ro khi dùng nhầm |
|---|---|---|---|
| Sản phẩm | P-TS01: Áo thun Mộc | Khách đang xem nhóm hàng nào? | Gán giá thấp nhất cho mọi màu/cỡ |
| Biến thể | V-BM: đen, M | Khách sẽ nhận đúng lựa chọn nào? | Dùng giá cỡ L cho cỡ M |
| Chào bán | O-S1-BM: S1 bán V-BM | Ai cam kết bán với điều kiện nào? | Lấy giá S2, tồn S1, quyền đổi trả S2 |
| Dòng giỏ | C1-L1: 2 chiếc từ O-S1-BM | Khách dự định mua gì trong ngữ cảnh hiện tại? | Quên lượng và điều kiện ưu đãi |
| Dòng đơn | D1-L1: 2 chiếc được chấp nhận | Đã cam kết và đã phân bổ tiền thế nào? | Tính lại đơn cũ theo giá hiện hành |

Trong cửa hàng một nhà bán, chào bán có thể không được trình bày như một thực thể độc lập cho khách. Dù vậy, BA vẫn phải xác định đơn vị bán, kênh và chính sách giá mà dòng mua sử dụng. Không ép doanh nghiệp xây marketplace chỉ để phù hợp với một sơ đồ ba tầng.

## 3. Tách nơi khai báo giá khỏi nơi quyết định giá

### 3.1. Nguồn giá và giá đã chọn

Một giá có thể được lưu ở sản phẩm nhưng áp dụng cho một dòng mua biến thể nhờ quyền kế thừa. Ngược lại, một giá được trưng bày trên thẻ sản phẩm có thể chỉ là phép tổng hợp từ nhiều chào bán, không phải giá được khai báo ở sản phẩm.

Vì vậy, cần phân biệt:

- **Đối tượng khai báo:** sản phẩm, biến thể hoặc chào bán sở hữu bản ghi giá.
- **Đối tượng áp dụng:** biến thể/chào bán và lượng mà khách thực sự được mua.
- **Ngữ cảnh giá:** người mua, nhóm khách, kênh, vùng, tiền tệ, thời điểm và các điều kiện liên quan.
- **Nguồn giá được chọn:** bản ghi hoặc quy tắc thắng sau khi kiểm tra điều kiện.
- **Giá giao dịch đã chấp nhận:** kết quả được cố định vào dòng đơn cùng các bằng chứng cần thiết.

Ví dụ O-S1-BL được phép kế thừa giá sản phẩm 300.000đ. Dòng đơn vẫn phải ghi đang mua V-BL từ S1 với đơn giá đã nhận 300.000đ; không chỉ lưu P-TS01 rồi hy vọng sau này tra lại được đúng giá.

### 3.2. Kế thừa phải có quyền và có điểm dừng

Một quy tắc minh họa cho cửa hàng S1 có thể là:

1. Dùng giá riêng của chào bán nếu hợp lệ trong đúng ngữ cảnh.
2. Nếu chào bán cho phép kế thừa, dùng giá riêng biến thể do S1 quản lý.
3. Nếu vẫn thiếu và biến thể cho phép kế thừa, dùng giá mặc định sản phẩm do S1 quản lý.
4. Nếu không có nguồn hợp lệ, không nhận đơn cho chào bán đó.

Đây là **chính sách giả định** chứ không phải định luật “cấp dưới luôn thắng cấp trên”. Một giá hợp đồng khách hàng có thể được ưu tiên theo chính sách riêng; một chào bán thuộc nhà bán S2 có thể bị cấm kế thừa toàn bộ giá của S1.

Quyền kế thừa cần kiểm được theo dữ liệu, không chỉ ghi trong tài liệu. Một giá giá trị bằng 0 hợp lệ theo chương trình tặng hàng cũng không được coi là “không có giá”; ngược lại, giá thiếu không tự chuyển thành 0.

### 3.3. Không trộn mô hình thay thế với mô hình phụ thu

Có hai cách phổ biến để diễn giải cấp giá, nhưng không được pha trộn không tên:

| Mô hình | Dữ liệu ví dụ | Kết quả khi chọn đen M | Điều phải đặc tả |
|---|---|---:|---|
| Giá thay thế | Sản phẩm 300.000đ; biến thể 320.000đ | 320.000đ | Nguồn nào được phép thay nguồn nào |
| Giá cơ sở cộng phụ thu | Cơ sở 300.000đ; phụ thu cỡ M 20.000đ | 320.000đ | Phụ thu cộng theo lựa chọn, theo chiếc hay theo dòng |

Nếu sau đó chào bán có giá riêng 315.000đ trong mô hình thay thế, không cộng lại phụ thu 20.000đ vốn đã được thể hiện trong giá biến thể. Nếu dùng mô hình phụ thu, phải biết giá chào bán là giá trọn hay chỉ là cơ sở trước phụ thu.

Quy tắc cần tạo ra **một kết quả duy nhất có thể giải thích**, không phải một chuỗi phép cộng phụ thuộc thứ tự màn hình khách đi qua.

## 4. Hợp đồng chọn giá: đủ điều kiện rồi mới so ưu tiên

Một câu “ưu tiên giá chào bán hơn giá biến thể” vẫn chưa đủ. Trước khi so ưu tiên, mỗi ứng viên phải khớp phạm vi và hiệu lực.

### 4.1. Các chiều ngữ cảnh tối thiểu

Không phải doanh nghiệp nào cũng cần mọi chiều dưới đây, nhưng chiều nào có làm đổi giá thì phải được xác định rõ:

| Chiều | Câu hỏi BA cần chốt | Ví dụ kiểm chứng |
|---|---|---|
| Chủ thể bán | Giá của ai, đơn vị nào được dùng? | S2 không được nhận giá nội bộ của S1 |
| Mã hàng | Áp dụng cho sản phẩm chung hay biến thể xác định? | Giá đen M không lan sang trắng M |
| Kênh | Giá web có dùng cho ứng dụng hoặc đại lý không? | Kênh không có giá hợp lệ thì không lén mượn kênh khác |
| Khách/nhóm khách | Điều kiện nhận giá riêng được kiểm ở đâu? | Khách chưa đủ quyền không thấy giá đó là giá chắc chắn |
| Tiền tệ | Số tiền thuộc tiền tệ nào? | 300.000 VND không được hiểu thành 300.000 USD |
| Thuế | Giá đã gồm thuế nào, địa chỉ có đổi cách tính không? | Nhãn và tổng tiền cùng cơ sở thuế |
| Số lượng/quy cách | Giá mỗi chiếc, mỗi gói hay theo bậc lượng? | Hai gói không bị hiểu là hai chiếc |
| Hiệu lực | Mốc bắt đầu/kết thúc và múi giờ nào? | Tại mốc kết thúc dùng quy tắc mới đúng dấu bằng |
| Địa điểm/đáp ứng | Vùng hoặc lựa chọn giao nào làm đổi đề xuất? | Không lấy giá của chào bán không giao tới địa chỉ hiện tại |

Trong ví dụ xuyên suốt, tiền tệ là VND, giá hàng đã gồm thuế theo giả định của bài và không có khoản thuế cộng thêm. Phí giao được ghi riêng. Không được tự suy ra thuế bằng 0 cho một bài toán thật chỉ vì không có cột thuế trong bảng giá.

### 4.2. Thứ tự quyết định minh họa

Quy trình chọn giá nên làm rõ các bước nghiệp vụ sau:

1. Xác định biến thể, chào bán và lượng cần mua; nếu thiếu lựa chọn bắt buộc thì chưa có giá giao dịch cuối.
2. Kiểm tra quyền công bố và quyền nhận đơn của chào bán. Một số tiền có mặt trong dữ liệu không mở lại hàng đang bị chặn.
3. Tìm các ứng viên trong phạm vi chủ thể bán và các nguồn được phép kế thừa.
4. Loại ứng viên sai khách, kênh, tiền tệ, thời điểm hoặc điều kiện lượng.
5. Áp dụng thứ tự ưu tiên do chính sách quy định giữa các ứng viên còn hợp lệ.
6. Nếu còn nhiều ứng viên đồng hạng không có quy tắc phân xử, ghi nhận xung đột; không tùy tiện chọn giá thấp nhất hoặc bản ghi cập nhật cuối.
7. Tính tiền hàng theo lượng và chuyển sang đánh giá ưu đãi giỏ, thuế/phí liên quan theo thứ tự riêng.
8. Ghi nguồn giá, phiên bản và kết quả để giải thích được điều khách thấy và điều được chấp nhận.

“Chọn giá thấp nhất cho khách” chỉ là một quy tắc nếu doanh nghiệp thật sự duyệt nó và định nghĩa rõ tập ứng viên. Nó không cho phép trộn các nhà bán hoặc dùng một ưu đãi khách không đủ điều kiện.

### 4.3. Hiệu lực và giá đổi trong lúc mua

Bài này dùng khoảng hiệu lực **[bắt đầu, kết thúc)**: giá có hiệu lực tại mốc bắt đầu, không còn hiệu lực đúng mốc kết thúc. Phải giữ múi giờ và điểm quyết định trong đặc tả; không giao cho mỗi màn hình tự dùng đồng hồ khác nhau để phân xử.

Giỏ lưu từ hôm qua chưa phải đơn giá đã được cam kết. Nếu chính sách không có giữ giá, khi khách xác nhận hôm nay cần đánh giá giá hiện hành và yêu cầu khách chấp nhận phần thay đổi có ảnh hưởng. Nếu có giữ giá, phải chỉ ra thời hạn, lượng được giữ, điều kiện mất quyền và mối quan hệ với giữ tồn.

**Giữ giá không đồng nghĩa giữ hàng.** Một báo giá còn hạn vẫn có thể không mua được nếu không còn lượng hàng mà chính sách cho phép cam kết. Ngược lại, một giữ tồn không tự bảo đảm giá cũ nếu doanh nghiệp chưa có cam kết giữ giá tương ứng.

Giá đã ghi nhận tại điểm chấp nhận đơn cần được bảo vệ theo chính sách của đơn. Không dùng một đợt thay bảng giá để âm thầm tăng khoản phải thu của đơn đã được nhận.

## 5. Mô hình thông tin tối thiểu để bàn giao

Bảng dưới mô tả ý nghĩa nghiệp vụ, không yêu cầu áp dụng nguyên tên trường hay xây thêm hệ thống riêng.

| Nhóm thông tin | Nội dung cần giữ | Vì sao cần |
|---|---|---|
| Định danh hàng | Sản phẩm, biến thể, quy cách/đơn vị | Biết đang tính giá cho hàng nào |
| Định danh bán | Chào bán, nhà bán, kênh, điều kiện đáp ứng có ý nghĩa | Không ghép giá và nghĩa vụ từ nhiều đề xuất |
| Giá khai báo | Loại giá, cấp khai báo, số tiền, tiền tệ, cơ sở thuế | Phân biệt giá thực, tham chiếu, phụ thu và giá thay thế |
| Phạm vi áp dụng | Khách/nhóm, kênh, vùng, bậc lượng nếu có | Loại ứng viên không có quyền |
| Hiệu lực | Bắt đầu, kết thúc, múi giờ, trạng thái công bố | Chọn giá đúng tại biên |
| Kế thừa | Nguồn được phép, thứ tự, điều kiện dừng | Giải thích vì sao chọn giá cấp trên |
| Phân xử | Thứ tự ưu tiên, tiêu chí đồng hạng, xử lý xung đột | Tránh kết quả phụ thuộc đường truy cập |
| Bằng chứng chọn | Mã giá/quy tắc, phiên bản, ngữ cảnh và thời điểm xét | Đối chiếu khi khách hoặc vận hành hỏi |
| Dòng đã chấp nhận | Lượng, đơn giá, tiền hàng trước giảm, phân bổ ưu đãi, thực trả | Tính nghĩa vụ cho lượng hủy/trả |
| Sự kiện sau mua | Lượng đã hủy/trả, khoản hoàn lũy kế, tham chiếu kết quả | Không hoàn vượt hoặc hoàn trùng |

Không chỉ lưu `currentPrice` trên dòng đơn. Nếu thiếu tiền tệ, số lượng, quy cách và phân bổ ưu đãi, con số đó không đủ trả lời “khách đã trả bao nhiêu cho một chiếc được hoàn?”.

Nếu cùng SKU có hai mức đơn giá được chấp nhận trong một đơn, cần giữ chúng ở các dòng hoặc phần phân bổ có thể truy vết riêng. Gộp lại thành một đơn giá trung bình có thể làm mất cơ sở hoàn cho đúng lượng bị ảnh hưởng.

## 6. Hiển thị giá ở sản phẩm không làm biến mất phạm vi áp dụng

### 6.1. Giá thấp nhất và khoảng giá

Giá “từ” là phép tổng hợp trên một tập lựa chọn, không phải nguồn giá mới thắng mọi chào bán. Hợp đồng tổng hợp cần nêu:

- Tập biến thể/chào bán nào được xét: có công bố, đúng kênh, đúng thị trường và đúng quyền khách.
- Có cần mua được tại địa chỉ hiện tại hay chỉ mới là giá trong danh mục.
- Đang so đơn giá hàng cùng quy cách hay tổng tiền gồm phí.
- Giá ưu đãi nào chắc chắn đủ điều kiện và giá nào chỉ là khả năng theo giỏ.
- Cách xử lý dữ kiện giao thiếu, giá thiếu hoặc biến thể tạm hết hàng.

Nếu chỉ biến thể trắng M từ S2 có giá 250.000đ, thẻ sản phẩm có thể hiện “từ 250.000đ” theo hợp đồng danh sách đã công bố. Nhưng khi khách lọc **đen M**, không được tiếp tục trình bày 250.000đ như giá của kết quả khớp đen M.

### 6.2. Ảnh, giá và lựa chọn đại diện phải cùng bằng chứng

Một thẻ dùng ảnh áo đen nhưng giá thấp nhất chỉ thuộc áo trắng rất dễ tạo kỳ vọng sai. Có thể chọn ảnh đại diện phù hợp nguồn giá hoặc ghi rõ phạm vi giá. Khi mở chi tiết, cần giữ lựa chọn mà khách vừa được giới thiệu; không chuyển sang nhà bán khác mà vẫn giữ nhãn giá cũ.

Nếu người mua đổi nhà bán, phải đánh giá lại giá hàng, ưu đãi, phí và quyền lợi bị ảnh hưởng. Hệ thống có thể đề xuất lựa chọn rẻ hơn, nhưng không tự đổi chủ thể bán chỉ để giữ một con số trên màn hình.

### 6.3. Giá giá trị lớn hơn không tự là giá gốc để gạch ngang

Giá niêm yết, giá tham chiếu, giá trước đợt giảm và giá thay thế có ý nghĩa khác nhau. Một giá sản phẩm 300.000đ không tự trở thành “giá gốc” để gạch ngang cho chào bán 250.000đ của nhà bán khác. Nếu doanh nghiệp muốn hiển thị so sánh, cần xác định căn cứ, phạm vi hàng và điều kiện so sánh hợp lệ.

Bài này không đưa ra kết luận pháp lý về quảng cáo giá. Mục tiêu nghiệp vụ là không lấy hai con số khác chủ thể hoặc khác điều kiện để tạo một lời hứa giảm giá không có bằng chứng.

## 7. Sản phẩm mẫu: chọn nguồn giá và bảo toàn tiền từ giỏ đến hoàn

### 7.1. Dữ kiện độc lập của cửa hàng mẫu

Sản phẩm P-TS01 “Áo thun Mộc” có ba biến thể: V-BM đen M, V-BL đen L và V-WM trắng M. Cửa hàng S1 quản lý giá mặc định sản phẩm 300.000đ/chiếc; V-BM có giá biến thể thay thế 320.000đ; hai biến thể còn lại không có giá riêng.

Các chào bán dưới đây đều đang công bố, đúng kênh web, cùng tiền tệ VND, cùng thời điểm hiệu lực và đủ điều kiện phục vụ địa chỉ của ca cơ sở. Giá đã gồm thuế theo giả định, phí giao tách riêng. Giá 0 và hàng tặng không xuất hiện trong ca này.

| Chào bán | Nhà bán | Biến thể | Giá riêng chào bán | Quyền kế thừa | Đơn giá được chọn |
|---|---|---|---:|---|---:|
| O-S1-BM | S1 | V-BM | 315.000đ | Có, nhưng chỉ dùng khi không có giá riêng hợp lệ | 315.000đ |
| O-S1-BL | S1 | V-BL | Không có | Được kế thừa chuỗi giá S1 | 300.000đ |
| O-S1-WM | S1 | V-WM | Không có | Được kế thừa chuỗi giá S1 | 300.000đ |
| O-S2-BM | S2 | V-BM | 305.000đ | Không được kế thừa giá S1 | 305.000đ |
| O-S2-WM | S2 | V-WM | 250.000đ | Không được kế thừa giá S1 | 250.000đ |

V-BM có giá biến thể 320.000đ nhưng O-S1-BM thắng bằng giá chào bán hợp lệ 315.000đ theo chính sách mẫu. O-S1-BL không có giá biến thể riêng nên đi đến giá mặc định S1 300.000đ. S2 không đi qua chuỗi S1 dù cùng bán một biến thể.

Giá thẻ chung có thể là “từ 250.000đ” nếu tập tổng hợp bao gồm O-S2-WM theo chính sách danh sách. Với lọc đen M, tập phù hợp chỉ còn hai đề xuất 315.000đ và 305.000đ; nguồn 250.000đ không còn làm chứng cho giá của kết quả đã lọc.

### 7.2. Bảng quyết định nguồn giá

Các hàng trong bảng là những ca kiểm độc lập, không cộng dồn thay đổi giữa hàng này và hàng khác.

| Ca | Dữ kiện thay đổi so với cơ sở | Kết quả cần có |
|---|---|---|
| G1 | Chọn O-S1-BM | Chọn giá chào bán 315.000đ, không cộng thêm 320.000đ hoặc phụ thu ngầm |
| G2 | O-S1-BM không còn giá riêng hợp lệ; kế thừa vẫn được cho phép | Chọn giá biến thể S1 320.000đ và lưu nguồn kế thừa |
| G3 | O-S1-BL không có giá biến thể | Chọn giá sản phẩm S1 300.000đ theo quyền kế thừa |
| G4 | O-S2-BM hết hiệu lực giá và không có nguồn S2 hợp lệ khác | Chưa có giá để nhận đơn; không mượn 320.000đ hay 300.000đ từ S1 |
| G5 | O-S1-BL bị cấm kế thừa và không có giá riêng | Không nhận đơn theo 300.000đ dù sản phẩm cha có con số đó |
| G6 | O-S1-BM có hai giá riêng đồng hạng cùng hiệu lực; chưa có quy tắc phân xử | Báo xung đột định giá, không tùy chọn thấp nhất |
| G7 | O-S2-WM bị chặn công bố | Loại khỏi tập giá công khai; không giữ nhãn “từ 250.000đ” nhờ chào bán bị ẩn |
| G8 | Khách chọn đen M nhưng O-S2-WM là lựa chọn rẻ nhất | Không dùng giá trắng M để xác nhận đen M |
| G9 | Giá khách hàng riêng chỉ có quyền sau xác minh nhóm | Chưa đủ quyền thì không coi đó là giá có thể mua chắc chắn |
| G10 | Có giá hợp lệ nhưng O-S1-BM không nhận đơn mới | Không được mua mới; giá tồn tại không vượt lệnh chặn |

### 7.3. Tính tiền giỏ sau khi chốt đúng đề xuất bán

Khách chọn **hai V-BM từ O-S1-BM** và **một V-BL từ O-S1-BL**. Đơn thuộc S1, mọi nguồn giá của ca cơ sở còn hiệu lực. Mã GIAM93 giảm cố định 93.000đ cho tiền hàng S1 trước giảm từ 900.000đ; không cộng dồn ưu đãi khác. Mã phân bổ theo tỷ lệ tiền hàng trước giảm. Phí giao 30.000đ, không được mã giảm và không phát sinh phí khác.

| Dòng | Số lượng | Đơn giá đã chọn | Tiền hàng trước giảm | Phân bổ GIAM93 | Thực trả tiền hàng |
|---|---:|---:|---:|---:|---:|
| D1-L1: V-BM, O-S1-BM | 2 | 315.000đ | 630.000đ | 63.000đ | 567.000đ |
| D1-L2: V-BL, O-S1-BL | 1 | 300.000đ | 300.000đ | 30.000đ | 270.000đ |
| Tổng tiền hàng | 3 | Không có đơn giá chung | 930.000đ | 93.000đ | 837.000đ |

Phân bổ L1: `93.000 × 630.000 / 930.000 = 63.000đ`. Phân bổ L2: `93.000 × 300.000 / 930.000 = 30.000đ`. Tổng ưu đãi đúng 93.000đ. Hai chiếc L1 có điều kiện giống nhau, ưu đãi được phân bổ đều thành 31.500đ/chiếc; thực trả mỗi chiếc là 283.500đ.

Tổng khách xác nhận: **837.000đ tiền hàng + 30.000đ phí giao = 867.000đ**. Không lấy 250.000đ của chào bán S2 để tính một dòng S1; cũng không lấy 305.000đ của S2 chỉ vì rẻ hơn. Nếu khách chọn S2, đó là quyết định đổi chào bán và phải tính lại quyền dùng mã S1 cùng phí liên quan.

Ở ca này phép chia ra số nguyên đồng. Với dữ liệu có phần lẻ, BA phải quy định đơn vị làm tròn, phân bổ số dư và thứ tự ổn định để tổng các phần luôn bằng khoản giảm được chấp nhận. Không để hoàn từng chiếc tạo số dư mà không có chủ sở hữu.

### 7.4. Đừng quảng cáo giá sau phân bổ như giá đơn lẻ chắc chắn

283.500đ là thực trả phân bổ cho một chiếc trong giỏ đủ điều kiện GIAM93; không phải giá chào bán độc lập thay cho 315.000đ. Khách chỉ mua một chiếc 315.000đ không đạt ngưỡng 900.000đ theo dữ kiện này.

Nếu bỏ L2 trước khi đặt, tiền hàng còn 630.000đ, mã GIAM93 không còn hợp lệ. Hệ thống cần trình bày lại tổng theo chính sách và để khách xác nhận; không giữ phân bổ cũ như thể quyền giảm đã hình thành.

Sau khi đơn đã được chấp nhận và trả tiền, việc trả một phần là bài toán khác. Ca hoàn ở mục 9 quy định bảo lưu ưu đãi đã phân bổ cho phần khách giữ lại; không đánh giá lại ngưỡng của giỏ đang mở để viết lại giao dịch đã có.

### 7.5. Sản phẩm bàn giao đầu-cuối và bằng chứng cần nghiệm thu

Dùng ca cơ sở ở trên cho một chuỗi liên tiếp, không trộn các biến thể độc lập G1–G10. Lượng khả dụng dành cho ca là hai BM tại O-S1-BM và một BL tại O-S1-BL; không có giữ chỗ khác. Khách xác nhận giỏ C7 với tổng 867.000đ khi giá cơ sở còn hiệu lực. R1 cùng nội dung C7 được chấp nhận thành D1; sau đó bên thanh toán xác nhận thu đủ, cửa hàng giao đủ ba chiếc. Khách được chấp thuận trả một BM đã giao; chính sách bảo lưu ưu đãi và phí không hoàn của mục 9.1 áp dụng. RT1 là yêu cầu trả của chiếc này, RF1 là tham chiếu xử lý khoản hoàn; chưa có khoản hoàn trước đó.

| Quy tắc | Given — điều kiện | When — điểm quyết định | Then — đầu ra và bằng chứng hoàn chỉnh |
|---|---|---|---|
| TK-01 — Chọn giá | C7 chọn hai BM từ S1 và một BL từ S1 | Xét nguồn giá cho từng chào bán | L1 dùng nguồn chào bán 315.000đ; L2 kế thừa nguồn sản phẩm S1 300.000đ. Lưu mã nguồn, phiên bản, quyền kế thừa và ngữ cảnh; không dùng giá S2 |
| TK-02 — Chấp nhận | Giá không đổi, đủ lượng, GIAM93 còn quyền; khách đã xác nhận 867.000đ | Nhận R1 và phân xử đủ tồn trong cùng quyết định chấp nhận | Một D1, cam kết đúng hai BM và một BL; L1 thực trả 567.000đ, L2 270.000đ, phí 30.000đ; không biến giá sau phân bổ thành giá bảng |
| TK-03 — Gửi lại | R1 đã tạo D1, giá bảng sau đó có thể đổi | Nhận lại cùng mã và cùng nội dung | Trả đúng D1 cùng trạng thái hiện tại; số đơn và lượng cam kết không tăng, không tạo thêm nghĩa vụ thu. Cùng mã nhưng nội dung khác trả xung đột |
| TK-04 — Tiền thực | D1 đã được nhận, một nghĩa vụ thu 867.000đ | Nhận bằng chứng thanh toán thành công, kể cả thông báo lặp | Ghi đúng một khoản thu 867.000đ; không gọi đã thu khi chỉ mới gửi yêu cầu. Giá bảng mới không sửa phân bổ D1 |
| TK-05 — Giao và nhận trả | Có bằng chứng giao đủ, RT1 chỉ một BM thuộc D1-L1 | Chấp thuận trả theo chính sách đã nêu | Lượng trả của L1 bằng một; nghĩa vụ hoàn tiền hàng 283.500đ. Không sửa đơn giá BM còn giữ, không coi hàng trả là tồn được bán ngay |
| TK-06 — Hoàn và đối chiếu | RF1 gắn RT1, đúng dòng và lượng; chưa hoàn trước đó | Bên thanh toán xác nhận RF1 thành công rồi gửi lại cùng kết quả | Một khoản hoàn 283.500đ; thu ròng 583.500đ, gồm BM giữ lại 283.500đ, BL 270.000đ và phí 30.000đ. Tổng hoàn cộng phần giữ bằng 867.000đ; lần lặp không tăng hoàn hoặc lượng trả |

Bộ đầu ra là bảng nguồn G1–G10, phép tính C7, sáu quy tắc chuyển tiếp TK-01–TK-06 và các tiêu chí AC tại mục 10. Khi nghiệm thu, cần đối chiếu cùng mã giao dịch, nguồn giá, dòng/lượng, phân bổ tiền và tham chiếu sự kiện. Một tổng đúng nhưng lưu sai nhà bán hoặc sai dòng chưa phải kết quả đạt.

**Vì sao chọn thiết kế này?**

1. **Tách nơi lưu khỏi nơi áp dụng:** L2 dùng nguồn sản phẩm nhưng vẫn là giao dịch V-BL của S1. Lưu cả hai cấp giúp giải thích kế thừa mà không đánh mất hàng sẽ giao.
2. **Lọc quyền trước ưu tiên:** S2 rẻ hơn không trở thành ứng viên cho giao dịch của S1. Nhờ vậy ưu đãi, chủ thể giao và trách nhiệm sau mua không bị ghép chéo để tạo một mức giá không ai cam kết.
3. **Cố định tiền ở điểm chấp nhận:** Cùng C7 và R1 phải dẫn tới một kết quả có thể truy vết. Thay bảng giá không được biến lần gửi lại thành lần mua mới hoặc đổi số tiền khách đã chấp nhận.
4. **Tách phân bổ khỏi nguồn giá và tiền thực:** 283.500đ/chiếc là thực trả của giỏ có mã, không phải giá mở bán cho khách mua lẻ. Nghĩa vụ hoàn và kết quả hoàn cần riêng biệt để theo dõi được tiền chưa rõ kết quả mà không hoàn hai lần.

**Nhánh ngoại lệ trước cam kết:** Nếu BM đã tăng lên 325.000đ trước khi xét R1 và không có giữ giá, tổng cũ 867.000đ không còn khớp; phản hồi tổng dự kiến mới 887.000đ và chờ xác nhận. Không tự tạo D1 hoặc thu theo tổng cao hơn. Nếu nguồn giá có hai ứng viên đồng hạng chưa phân xử, phản hồi xung đột thay vì dùng giá thấp nhất để vượt bước xác nhận. Hai nhánh này độc lập với chuỗi D1 đã thu 867.000đ ở bảng trên; không tính chúng như những lần thu bổ sung.

## 8. Từ giá hiển thị tới điểm chấp nhận đơn

### 8.1. Các lớp dữ liệu không có cùng mức cam kết

| Điểm trong hành trình | Có thể dùng để làm gì? | Chưa được suy ra |
|---|---|---|
| Thẻ sản phẩm | Giới thiệu giá trong tập lựa chọn và ngữ cảnh đã nêu | Mọi biến thể đều có giá đó |
| Chi tiết đã chọn biến thể/chào bán | Hiển thị đơn giá của lựa chọn cụ thể | Đã giữ tồn, đã giữ giá vô thời hạn |
| Giỏ hiện tại | Tính dự kiến theo lượng, khách, mã và phí | Đã có đơn hoặc đã thu tiền |
| Xác nhận của khách | Thể hiện đồng ý với tổng/phạm vi giao dịch được trình bày | Phía nhận đã chấp nhận đủ tồn nếu chưa có quyết định |
| Điểm chấp nhận đơn có thẩm quyền | Cố định kết quả theo chính sách, gắn với cam kết tồn và tiền | Đã thu thành công nếu mới tạo yêu cầu thanh toán |
| Kết quả thanh toán xác nhận | Ghi tiền thực tế và gắn với đơn | Tự động được giao nếu có chặn thực hiện khác |

Chính sách phải nói rõ lúc nào hình thành cam kết về giá. Trong ví dụ, giá được cố định khi đơn được chấp nhận trong một quyết định bảo vệ đủ tồn; thao tác xác nhận của khách với một tổng cũ không cho phép hệ thống tự nhận tổng cao hơn.

### 8.2. Giá đổi trước và sau chấp nhận

Giả sử O-S1-BM tăng từ 315.000đ lên 325.000đ khi khách còn ở giỏ và không có quyền giữ giá. Hai chiếc BM làm tiền hàng của giỏ tăng từ 930.000đ lên 950.000đ; mã cố định 93.000đ vẫn đạt ngưỡng theo giả định. Tổng mới là **950.000 − 93.000 + 30.000 = 887.000đ**, tăng 20.000đ so với 867.000đ trước đó. Phân bổ ưu đãi cần tính lại theo tỷ trọng mới trước khi hình thành đơn.

Hệ thống phải nêu thay đổi và nhận xác nhận phù hợp. Không dùng phiên bản giỏ cũ để thu 887.000đ khi khách mới đồng ý 867.000đ. Sau khi D1 đã được chấp nhận ở tổng 867.000đ, giá hiện hành 325.000đ không sửa đơn giá lịch sử hoặc khoản hoàn của D1.

### 8.3. Hai khách tranh chiếc cuối

Ở một ca độc lập, tồn đủ điều kiện của V-BL tại O-S1-BL còn một chiếc. Hai khách cùng thấy giá 300.000đ và cùng gửi đặt một chiếc. Tính giá thành công cho cả hai không có nghĩa được chấp nhận cả hai.

Điểm chấp nhận phải bảo đảm tổng lượng cam kết không vượt một. Kết quả hợp lệ là một yêu cầu được nhận, yêu cầu kia bị từ chối hoặc được mời chọn phương án khác theo chính sách. Yêu cầu thua không được phát sinh thêm thu tiền hay giữ tồn chỉ vì đã có giá dự kiến.

Nếu tiền đến trong một nhánh không có quyền thực hiện, cần đối soát và xử lý nghĩa vụ tiền theo tình trạng thực tế; không dùng khoản tiền đến để tự sống lại dòng đã mất quyền mua. BA cần phân biệt dự kiến thu, đã yêu cầu thu và đã thu thật, tránh báo “không thu” trong khi có bằng chứng tiền đã đến cần xử lý.

### 8.4. Gửi lại cùng yêu cầu không phải lần chọn giá mới

Khách gửi yêu cầu R1 cho giỏ đã xác nhận. Nếu R1 đã được chấp nhận thành D1, lần gửi lại cùng mã và cùng nội dung phải trả về đúng giao dịch đã có và trạng thái hiện tại của nó. Không chọn lại giá mới 325.000đ để tạo D2; không giữ thêm hàng hay thu thêm 867.000đ.

Nếu khách dùng lại R1 nhưng đổi lượng hoặc chào bán, hệ thống phải phát hiện nội dung khác và xử lý xung đột theo hợp đồng, không coi đó là bản sao vô hại. Một yêu cầu mua mới cần có ngữ cảnh và xác nhận mới; không lợi dụng mã cũ để giữ giá đã hết hiệu lực.

Sơ đồ dưới đây minh họa ranh giới nghiệp vụ, không bắt buộc một thiết kế kỹ thuật cụ thể:

```mermaid
flowchart TD
    A["Nhận yêu cầu và nội dung đã xác nhận"] --> B{"Mã yêu cầu đã có kết quả?"}
    B -->|"Có, cùng nội dung"| C["Trả giao dịch cũ và trạng thái hiện tại"]
    B -->|"Có, khác nội dung"| D["Báo xung đột, không tạo giao dịch mới"]
    B -->|"Chưa có"| E["Xác định biến thể, chào bán và ngữ cảnh"]
    E --> F{"Chọn được một nguồn giá theo chính sách?"}
    F -->|"Không"| G["Chưa nhận đơn; nêu thiếu giá hoặc xung đột"]
    F -->|"Có"| H["Tính tiền hàng, ưu đãi, thuế và phí liên quan"]
    H --> I{"Khớp tổng và điều kiện khách đã xác nhận?"}
    I -->|"Không"| J["Trình bày thay đổi và chờ xác nhận mới"]
    I -->|"Có"| K{"Chấp nhận được lượng hàng theo chính sách?"}
    K -->|"Không"| L["Không cam kết vượt tồn; xử lý phương án thay thế"]
    K -->|"Có"| M["Chấp nhận đơn; lưu nguồn giá, lượng và phân bổ tiền"]
    M --> N["Theo dõi thanh toán theo một nghĩa vụ, không thu lặp"]
```

## 9. Hủy hoặc hoàn một phần phải dùng cấp giá của giao dịch đã có

### 9.1. Ca hoàn độc lập nối tiếp D1

Đây là phần diễn giải cùng ca hoàn TK-05/TK-06 ở mục 7.5, không phải một yêu cầu trả bổ sung.

D1 của mục 7 đã thu thành công 867.000đ, giao đủ ba chiếc. Khách trả **một chiếc V-BM thuộc D1-L1**, được chấp nhận theo chính sách mẫu. Không có thuế/phí khác; phí giao 30.000đ không hoàn trong ca trả một phần này. Doanh nghiệp bảo lưu ưu đãi đã phân bổ của những chiếc khách giữ lại, không thu hồi ngưỡng GIAM93 sau mua. Chưa có khoản hoàn nào trước đó.

| Khoản | Trước trả | Phần được trả/hoàn | Phần giữ lại sau hoàn |
|---|---:|---:|---:|
| D1-L1: hai V-BM | 567.000đ thực trả | Một chiếc: 283.500đ | Một chiếc: 283.500đ |
| D1-L2: một V-BL | 270.000đ thực trả | 0đ | 270.000đ |
| Phí giao | 30.000đ | 0đ theo chính sách mẫu | 30.000đ |
| Tổng | 867.000đ | 283.500đ | 583.500đ |

Khoản hoàn tiền hàng là **283.500đ**, không phải 315.000đ giá trước mã, 320.000đ giá biến thể, 325.000đ giá chào bán hiện tại hay 250.000đ giá thấp nhất sản phẩm. Có thể đối chiếu `283.500 + 583.500 = 867.000đ`.

Sau khi khoản hoàn này thành công, phần tiền hàng L1 còn có thể hoàn tối đa theo dữ kiện là 283.500đ cho chiếc còn lại, chưa tính bất kỳ quyết định phát sinh mới nào. Mọi lần hoàn cần kiểm tra lượng còn quyền và hoàn lũy kế; không chỉ nhìn tổng tiền đã thu của cả đơn.

### 9.2. Gắn đúng dòng, đúng lượng và đúng nghĩa vụ

Nếu nhiều dòng có cùng mã biến thể nhưng khác chào bán hoặc khác đơn giá đã nhận, mã SKU một mình không đủ chọn khoản hoàn. Cần gắn yêu cầu trả với dòng/lượng đã giao và bằng chứng mua tương ứng.

Một nghĩa vụ hoàn có thể trải qua trạng thái được chấp thuận, gửi xử lý, chưa rõ kết quả, thành công hoặc thất bại. Chỉ ghi “đã hoàn” khi có bằng chứng thành công phù hợp. Thông báo kết quả bị gửi lại không tạo nghĩa vụ mới; lần gửi lại yêu cầu sau mất kết nối cũng không được hoàn thêm 283.500đ cho cùng một chiếc.

Hàng trả được nhận lại không tự trở thành tồn được bán. Việc kiểm chất lượng và quyết định nhập lại là vòng đời riêng; hoàn tiền đúng không đồng nghĩa có thêm ngay một chiếc khả dụng.

### 9.3. Hủy trước giao là nhánh khác, không cộng dồn với ca trả

Ở một nhánh độc lập của D1, trước khi giao, cửa hàng hủy một chiếc BM vì không thể thực hiện. Theo cùng giả định bảo lưu phân bổ, tiền hàng cần hoàn của lượng hủy vẫn là 283.500đ. Tuy nhiên phải xét riêng phí giao và các nghĩa vụ đã phát sinh theo chính sách hủy của ca đó; không tự bê nguyên quy định phí không hoàn của ca trả sau giao.

Nếu doanh nghiệp quy định hủy toàn bộ trước giao được hoàn cả phí chưa phát sinh, phải biểu diễn khoản phí ở cấp phù hợp, không chia ngầm vào đơn giá rồi không thể xác định. Bài này không cộng nhánh hủy vào kết quả ca trả tại mục 9.1.

## 10. Tiêu chí nghiệm thu có thể quan sát

Các tiêu chí sau dùng dữ kiện mục 7 trừ khi ghi rõ là ca độc lập:

| Mã | Given — điều kiện | When — hành động | Then — kết quả cần kiểm |
|---|---|---|---|
| AC-01 | O-S1-BM có giá riêng hợp lệ 315.000đ | Khách chọn chào bán | Giá áp dụng 315.000đ; lưu nguồn chào bán, không cộng giá biến thể |
| AC-02 | O-S1-BL không có giá riêng, quyền kế thừa còn hiệu lực | Xác định đơn giá | Dùng 300.000đ từ sản phẩm S1; không phát sinh giá giả ở cấp biến thể |
| AC-03 | O-S2-BM không có nguồn S2 hợp lệ | Khách thử đặt | Không nhận đơn bằng giá S1; phản hồi rõ chưa thể xác nhận giá |
| AC-04 | Hai ứng viên cùng mức ưu tiên và cùng hiệu lực, chưa có quy tắc phân xử | Yêu cầu báo giá giao dịch | Phát hiện xung đột, không chọn theo thứ tự dữ liệu trả về |
| AC-05 | Khoảng hiệu lực theo [bắt đầu, kết thúc) | Xét ngay mốc kết thúc | Không chọn giá vừa hết hiệu lực; dùng chính sách tiếp theo nếu hợp lệ |
| AC-06 | Giá riêng không tồn tại nhưng giá 0 có thể hợp lệ trong một chương trình được duyệt | Kiểm tra trường giá | Phân biệt thiếu giá với giá 0; không coi thiếu là miễn phí |
| AC-07 | Bộ lọc đen M đang áp dụng | Tổng hợp giá thẻ | Không lấy 250.000đ của trắng M làm giá khớp đen M |
| AC-08 | O-S2-WM bị chặn công bố | Hiển thị giá “từ” và số đếm | Không rò giá chào bán bị ẩn qua số tổng hợp |
| AC-09 | Giỏ hai BM từ S1 và một BL từ S1 đủ GIAM93 | Tính tổng theo ca cơ sở | Tiền hàng 930.000đ; giảm 93.000đ; phân bổ 63.000đ/30.000đ; tổng 867.000đ |
| AC-10 | Khách bỏ BL trước chấp nhận | Tính lại giỏ | Tiền hàng 630.000đ không đủ ngưỡng; không giữ quyền GIAM93 cũ; yêu cầu xác nhận tổng thay đổi |
| AC-11 | O-S1-BM đổi lên 325.000đ trước chấp nhận, không giữ giá | Khách gửi xác nhận cho tổng cũ 867.000đ | Không tự thu 887.000đ; trình bày thay đổi và yêu cầu xác nhận mới |
| AC-12 | D1 đã được chấp nhận ở giá cũ | Giá mở bán tăng | Không thay đơn giá, phân bổ hay nghĩa vụ tiền của D1 chỉ do bảng giá mới |
| AC-13 | Ca độc lập: một BL khả dụng, hai người đặt đồng thời | Điểm chấp nhận phân xử | Tổng lượng nhận không vượt một; yêu cầu thua không tạo thêm cam kết hoặc khoản thu |
| AC-14 | R1 đã tạo D1, cùng mã/cùng nội dung gửi lại | Tiếp nhận lần lặp | Trả đúng D1 và trạng thái hiện tại; không chọn giá mới, tạo đơn, giữ hoặc thu thêm |
| AC-15 | R1 đã dùng cho nội dung cũ | Gửi lại R1 nhưng đổi lượng/nhà bán | Phát hiện xung đột; không lặng lẽ coi là giao dịch được bảo đảm giá cũ |
| AC-16 | D1 đã thu 867.000đ; một BM được trả theo mục 9.1 | Chấp thuận và xác nhận hoàn thành công | Hoàn một lần 283.500đ; giữ lại 583.500đ; không tính theo giá hiện hành |
| AC-17 | Khoản hoàn của AC-16 đã thành công | Kết quả thành công gửi lại | Không tăng hoàn lũy kế hoặc lượng đã trả; đối chiếu cùng tham chiếu |
| AC-18 | Cùng biến thể có hai dòng đơn khác chào bán/giá | Khách yêu cầu trả một chiếc | Xác định đúng dòng và lượng trước tính tiền; không dùng SKU để gộp quyền hoàn |

Có thể viết sâu thêm một ca theo dạng Given–When–Then trong hồ sơ bàn giao:

> **Given** giỏ phiên bản C7 gồm hai O-S1-BM giá 315.000đ và một O-S1-BL giá 300.000đ, mã GIAM93 đủ quyền, khách xác nhận 867.000đ; **When** nguồn giá BM đổi thành 325.000đ trước điểm chấp nhận và không có giữ giá; **Then** yêu cầu C7 không được nhận thành một đơn tổng 887.000đ mà không có xác nhận mới, không tạo khoản thu cho tổng mới, đồng thời trả về phần thay đổi đủ để khách quyết định tiếp tục hay dừng.

Bằng chứng cần giữ là phiên bản giỏ, nguồn/phiên bản giá, tổng đã xác nhận, kết quả quyết định và các mã cam kết thực tế. Chỉ chụp ảnh nút “thành công” không chứng minh được không thu trùng hoặc không vượt tồn.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả cụ thể | Cách sửa đặc tả |
|---|---|---|
| Lấy giá thấp nhất sản phẩm làm đơn giá mọi biến thể | Khách đen M bị hứa giá chỉ tồn tại ở trắng M | Giữ tập biến thể/chào bán làm chứng và nguồn đại diện |
| Mặc định chào bán nào cũng kế thừa sản phẩm cha | S2 nhận giá của S1, không còn chủ thể chịu trách nhiệm đúng | Khai báo phạm vi sở hữu và quyền kế thừa có điểm dừng |
| Cộng giá thay thế như cộng phụ thu | Giá 315.000đ bị đội thêm các mức cha/con | Chọn mô hình giá và công thức rõ ràng, không suy từ tên trường |
| Bản ghi mới nhất tự thắng mọi giá khác | Giá sai khách hoặc chưa hiệu lực được chọn | Lọc điều kiện trước, phân xử ưu tiên sau |
| Không có giá thì coi bằng 0 | Có đơn hàng không chủ ý miễn phí | Tách missing, invalid, inactive và zero hợp lệ |
| Có giá nghĩa là được mua | Hàng bị chặn hoặc hết tồn vẫn tạo đơn | Kiểm tra quyền nhận đơn và cam kết lượng độc lập với tính giá |
| Lấy thực trả sau mã giỏ làm giá đơn lẻ | Khách một chiếc bị hứa mức giảm chưa đủ quyền | Ghi rõ điều kiện và phân biệt đơn giá với tiền phân bổ |
| Đổi nhà bán để giữ giá rẻ mà không hỏi | Thay cam kết giao, mã giảm và đầu mối xử lý sau mua | Coi đổi chào bán là thay đổi có ý nghĩa cần đánh giá và xác nhận |
| Chỉ lưu tổng đơn | Không biết hoàn bao nhiêu cho một chiếc trong dòng hai chiếc | Lưu lượng và thực trả phân bổ, quy tắc làm tròn và lịch sử hoàn |
| Đánh giá lại bảng giá hiện tại khi hoàn | Khách nhận thừa hoặc thiếu tiền so với giao dịch đã trả | Bám nguồn tiền lịch sử, lượng còn quyền và hoàn lũy kế |
| Gửi lại đơn là chọn giá lại | Tạo hai đơn, giữ đôi lượng hoặc thu giá mới | Trả kết quả cũ cho cùng mã/nội dung; phát hiện nội dung xung đột |
| Gửi yêu cầu hoàn là đã hoàn | Thông báo sai khi bên thanh toán chưa xác nhận | Tách nghĩa vụ, yêu cầu xử lý và kết quả thực tế |

## Bài thực hành

### Bài 1. Chọn nguồn giá, không chỉ chọn con số nhỏ nhất

Một sản phẩm P-01 của S1 có giá mặc định 400.000đ/chiếc. Biến thể V-A có giá thay thế 420.000đ; V-B không có giá riêng. O1 của S1 bán V-A giá riêng 410.000đ và được phép kế thừa khi thiếu giá hợp lệ. O2 của S1 bán V-B, không có giá riêng và được kế thừa. O3 của S2 bán V-A, không có giá riêng và bị cấm dùng chuỗi giá S1. Cùng kênh, tiền tệ VND, hiệu lực và cơ sở thuế; chưa có ưu đãi giỏ.

1. Xác định đơn giá của O1, O2 và kết quả của O3.
2. Trong ca độc lập, giá riêng O1 hết hiệu lực nhưng quyền kế thừa còn hiệu lực. Giá nào được chọn?
3. Một ảnh chụp danh sách hiện “từ 400.000đ”. Vì sao không đủ chứng minh khách mua V-A từ O3 với giá 400.000đ?

<details>
<summary>Tự đối chiếu bài 1</summary>

1. O1 chọn 410.000đ từ chào bán. O2 chọn 400.000đ từ sản phẩm S1 theo quyền kế thừa. O3 chưa có nguồn hợp lệ để nhận đơn; không dùng 400.000đ hoặc 420.000đ của S1.
2. O1 chọn 420.000đ của V-A theo chính sách mẫu. Không dùng lại 410.000đ đã hết hiệu lực và không cộng 400.000đ với 420.000đ.
3. Nhãn danh sách là một giá tổng hợp, chưa xác định đúng chủ thể bán, biến thể và quyền kế thừa của giao dịch. O3 không có nguồn S2 hợp lệ; ảnh chụp không tạo quyền dùng giá của S1.

</details>

### Bài 2. Đọc đúng tiền của một lượng trả

Một đơn độc lập đã giao và thu thành công, gồm hai chiếc A đơn giá 200.000đ và một chiếc B đơn giá 100.000đ. Mã giảm cố định 50.000đ áp dụng cho tiền hàng 500.000đ, phân bổ tỷ lệ theo tiền hàng trước giảm. Phí giao 20.000đ không giảm và không hoàn trong ca trả một phần. Giá hàng đã gồm thuế theo giả định; không có khoản khác. Chính sách bảo lưu ưu đãi của phần giữ lại. Chưa có khoản hoàn trước đó.

1. Tính phân bổ ưu đãi và thực trả từng dòng.
2. Tính tổng thu; khoản hoàn nếu chấp thuận trả một chiếc A; phần giữ lại sau hoàn.
3. Giá A hiện hành tăng thành 230.000đ. Điều này có thay đổi khoản hoàn không?
4. Kết quả hoàn thành công gửi hai lần. Cần kiểm những gì ngoài số tiền một lần hoàn?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. A có tiền hàng 400.000đ, giảm 40.000đ, thực trả 360.000đ cho hai chiếc, tương ứng 180.000đ/chiếc theo phân bổ đều. B giảm 10.000đ, thực trả 90.000đ.
2. Tổng thu `360.000 + 90.000 + 20.000 = 470.000đ`. Một A được hoàn 180.000đ. Phần giữ lại là một A 180.000đ, B 90.000đ và phí 20.000đ, tổng 290.000đ. Kiểm tra `180.000 + 290.000 = 470.000đ`.
3. Không. Khoản hoàn bám dòng và lượng thực trả của giao dịch cũ, không theo bảng giá 230.000đ. Cũng không hoàn 200.000đ trước ưu đãi.
4. Kiểm một nghĩa vụ/một tham chiếu kết quả, lượng trả A chỉ tăng một, hoàn lũy kế chỉ 180.000đ, không tạo yêu cầu tiền mới và không tự tăng tồn được phép bán khi hàng trả chưa đánh giá.

</details>

### Bài 3. Giá hợp lệ nhưng chiếc cuối và tổng cũ không đủ để nhận đơn

Ở một ca độc lập, chào bán O-X của S1 có giá 600.000đ, một chiếc khả dụng, không có ưu đãi hoặc thuế/phí cộng thêm. Khách K1 và K2 cùng xem giá này. Trước điểm chấp nhận, giá có thể đổi thành 620.000đ; chính sách không giữ giá. Chỉ yêu cầu được chấp nhận mới đi tới yêu cầu thu tiền, và điểm chấp nhận phải kiểm tổng khách đã xác nhận cùng lượng còn khả dụng.

1. Viết kết quả khi cả hai khách gửi tổng đã xác nhận 600.000đ nhưng giá đã đổi trước khi xét và chưa ai xác nhận 620.000đ.
2. Trong một nhánh khác, cả hai đã xác nhận 620.000đ rồi cùng tranh một chiếc. Nêu bất biến cần bảo vệ, không cần đoán ai thắng.
3. Khách thắng gửi lại cùng mã, cùng nội dung sau khi giá đổi tiếp. Nêu kết quả và các tác động không được lặp.
4. Khách dùng lại mã đã chấp nhận nhưng đổi từ O-X sang chào bán O-Y. Cần xử lý ra sao?

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Không tự nhận đơn với tổng 620.000đ. Mỗi yêu cầu cần được phản hồi thay đổi giá và chờ xác nhận mới; chưa hình thành cam kết mua hoặc khoản thu theo tổng mới. Việc cùng nhìn giá 600.000đ không tạo quyền giữ giá trong chính sách này.
2. Tổng lượng được nhận không vượt một, cùng một chiếc không có hai chủ thể được cam kết. Chỉ yêu cầu thắng đi tới nghĩa vụ thu theo giao dịch được nhận; yêu cầu thua nhận kết quả hết quyền mua hoặc đề xuất rõ ràng, không tự đổi sang O-Y.
3. Trả đúng giao dịch đã chấp nhận và trạng thái hiện tại. Không chọn giá mới để tạo đơn khác, giữ thêm một chiếc, gia hạn quyền cũ trái chính sách hoặc thu thêm tiền.
4. Nhận diện khác nội dung đối với mã cũ và trả xung đột theo hợp đồng. Đổi chào bán cần được đánh giá và xác nhận như yêu cầu phù hợp mới, không tự giữ quyền giá hoặc quyền tồn của O-X.

</details>

### Bài 4. Thiết kế kế thừa tại biên hiệu lực và bảo toàn khoản đã trả

Một ca độc lập có P của S1 giá mặc định 250.000đ/chiếc; biến thể V giá thay thế 270.000đ, hiệu lực [10:00, 12:00). Chào bán O của S1 bán V với giá riêng 260.000đ, hiệu lực [10:00, 11:00), và cho phép kế thừa V rồi P nếu thiếu nguồn hợp lệ. Một chào bán O2 của S2 bán cùng V nhưng không có giá và cấm dùng giá S1. Mọi mốc cùng ngày, múi giờ Việt Nam. Tất cả nguồn cùng VND, web, đúng khách; giá đã gồm thuế, không có khoản thuế cộng thêm. Quy tắc là giá thay thế, không phụ thu.

Khách mua hai chiếc từ O; lượng khả dụng đủ hai, không giữ giá trước chấp nhận. Mã D50 giảm 50.000đ cho tiền hàng S1 trước giảm từ 500.000đ, phân bổ đều cho hai chiếc cùng giá. Phí giao 20.000đ không giảm, không hoàn khi trả một phần; không có ưu đãi hoặc khoản khác. Giá đã chấp nhận không đổi theo bảng giá mới; phần khách giữ được bảo lưu ưu đãi. Các nhánh dưới độc lập trừ câu 4 nối đơn của câu 1.

1. R1 được chấp nhận lúc 10:59 và sau đó thu đủ, giao đủ. Xác định nguồn giá, tổng khách xác nhận, thực trả mỗi chiếc và các bằng chứng tối thiểu trên dòng đơn. O2 có được nhận cùng giá đó không?
2. Một khách khác gửi tổng cũ ở đúng 11:00. Chọn nguồn và tổng mới; nêu hành động trước khi nhận đơn. Không có giá thay đổi khác tại mốc này.
3. Ở ca độc lập lúc 11:05, V có hai nguồn 270.000đ và 275.000đ cùng mức ưu tiên, đều hiệu lực, chưa có quy tắc phân xử. Hệ thống có được bỏ qua xung đột để dùng giá P không? Nêu kết quả và một tiêu chí nghiệm thu.
4. Quay lại đơn R1 câu 1: khách được chấp thuận trả một chiếc, chưa hoàn trước đó; giá hiện hành của O là 290.000đ. Tính nghĩa vụ hoàn, phần giữ sau hoàn thành công và cách xử lý khi kết quả hoàn gửi hai lần.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. Nguồn chào bán 260.000đ còn hiệu lực lúc 10:59 nên thắng chuỗi kế thừa. Tiền hàng hai chiếc 520.000đ đủ D50; giảm 50.000đ, thực trả tiền hàng 470.000đ, mỗi chiếc 235.000đ. Tổng xác nhận và thu là 490.000đ gồm phí 20.000đ. Dòng lưu V, O, S1, lượng hai, nguồn/phiên bản giá, ngữ cảnh, đơn giá 260.000đ, phân bổ giảm 25.000đ/chiếc và liên kết tới tổng/phí của đơn. O2 không được mượn giá S1 vì không có nguồn của S2 hoặc quyền kế thừa phù hợp.
2. Giá 260.000đ hết hiệu lực đúng 11:00 theo khoảng nửa mở. O được kế thừa V 270.000đ, tiền hàng 540.000đ, giảm D50 50.000đ, phí 20.000đ, tổng mới 510.000đ. Phải nêu chênh 20.000đ và chờ khách xác nhận; tổng cũ 490.000đ không cho phép tự thu 510.000đ. Không cộng thêm giá sản phẩm vào giá V.
3. Không. Quy tắc cho phép đi tiếp khi thiếu nguồn hợp lệ, không cho che xung đột giữa hai nguồn đang hợp lệ. Chưa nhận đơn và đưa ra trạng thái cần phân xử giá. Given cùng hai ứng viên đồng hạng, When đảo thứ tự phản hồi dữ liệu, Then vẫn báo xung đột, không tự chọn 250.000đ của P, 270.000đ hoặc 275.000đ và không tạo nghĩa vụ thu.
4. Hoàn tiền hàng 235.000đ của một chiếc thuộc đơn cũ, không theo 260.000đ trước giảm hoặc 290.000đ hiện hành. Khi hoàn thành công, phần giữ là một chiếc 235.000đ và phí 20.000đ, tổng 255.000đ; đối chiếu 235.000 + 255.000 = 490.000đ. Gắn một nghĩa vụ với đúng dòng/lượng và tham chiếu kết quả; thông báo lặp không tăng hoàn lũy kế quá 235.000đ, không tăng lượng trả quá một và không tự đưa hàng chưa kiểm vào tồn được bán.

</details>

## Câu hỏi tự kiểm tra

1. Một giá được lưu ở sản phẩm có thể dùng cho dòng biến thể không, và cần chứng minh điều gì?
2. Vì sao giá “từ” trên thẻ không đủ để xác định đơn giá của dòng mua?
3. Giá thay thế khác phụ thu ở điểm nào; điều gì sai nếu cộng cả hai như những giá đầy đủ?
4. Vì sao cần lọc hiệu lực và quyền khách trước khi so ưu tiên nguồn giá?
5. Giữ giá và giữ tồn có bảo đảm thay thế cho nhau không?
6. Sau khi đơn được nhận, giá bảng đổi và yêu cầu đặt hàng được gửi lại thì phải dựa vào bằng chứng nào; khi hoàn một phần phải dựa vào tiền nào?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Có, nếu mô hình cho phép kế thừa và nguồn còn hợp lệ trong đúng chủ thể bán/ngữ cảnh. Dòng giao dịch vẫn cần mã biến thể/chào bán và bằng chứng nguồn; chỉ cùng sản phẩm cha không tự tạo quyền dùng giá.
2. Đó là số tổng hợp trên một tập lựa chọn có điều kiện. Nguồn rẻ nhất có thể thuộc màu, cỡ hoặc nhà bán khác; muốn chấp nhận dòng phải xác định lựa chọn thật và quyền áp dụng của nó.
3. Giá thay thế là kết quả dùng thay nguồn trước; phụ thu là phần cộng theo công thức đã định nghĩa. Cộng các giá đầy đủ như phụ thu sẽ tính lặp thành phần cơ sở, chẳng hạn giá sản phẩm 300.000đ và giá biến thể 320.000đ thành 620.000đ thay vì 320.000đ.
4. Ưu tiên chỉ phân xử các ứng viên có quyền tham gia. Giá riêng chưa hiệu lực hoặc dành cho nhóm khách khác không được thắng một nguồn hợp lệ chỉ vì nằm ở cấp cụ thể hơn; nếu đồng hạng chưa phân xử thì phải ghi xung đột.
5. Không. Báo giá còn hạn có thể không còn lượng hàng để cam kết; giữ hàng cũng không tự cho phép dùng giá cũ. Đặc tả phải chốt điều kiện và điểm hình thành từng quyền, rồi kiểm chúng tại điểm chấp nhận.
6. Với cùng mã và nội dung đã nhận, trả giao dịch cũ cùng trạng thái hiện tại, dựa trên kết quả nhận đơn và nguồn/phiên bản đã lưu; không chọn lại bảng giá để tạo đơn hoặc thu mới. Hoàn một phần dựa đúng dòng/lượng và thực trả đã phân bổ của đơn đó, có kiểm hoàn lũy kế và kết quả tiền thực tế.

</details>

## Checklist nghiệm thu

- [ ] Mô hình phân biệt sản phẩm, biến thể, chào bán và dòng đã chấp nhận; có ca cùng SKU khác nhà bán hoặc khác giá.
- [ ] Mỗi trường giá có nghĩa rõ: mặc định, tham chiếu, thay thế, phụ thu hoặc tổng hợp; công thức không cộng lặp giá cơ sở.
- [ ] Quyền kế thừa nêu nguồn, phạm vi chủ thể bán và điểm dừng; kiểm được ca cấm dùng giá của nhà bán khác.
- [ ] Bộ chọn lọc khách, kênh, tiền tệ, lượng, cơ sở thuế và hiệu lực trước khi phân xử ưu tiên.
- [ ] Ca đầu/kết thúc hiệu lực có múi giờ và dấu bằng; thiếu giá, giá 0 hợp lệ và nguồn đồng hạng không bị đồng nhất.
- [ ] Ảnh, giá “từ”, khoảng giá và lựa chọn mở chi tiết có cùng bằng chứng; nguồn bị ẩn không rò qua giá tổng hợp.
- [ ] Giỏ chỉ dùng đúng giá của chào bán đã chọn; quyền mã giảm và phí được kiểm riêng khi đổi lượng hoặc nhà bán.
- [ ] Tổng các phân bổ giảm bằng ưu đãi được chấp nhận; tiền hàng từng dòng cộng phí đối chiếu được với tổng khách xác nhận.
- [ ] Giá đổi trước chấp nhận có xác nhận mới khi cần; thay bảng giá sau chấp nhận không viết lại dòng cũ.
- [ ] Ca tranh lượng cuối không vượt tổng được cam kết; gửi lại cùng mã/nội dung không nhân đơn, giữ hoặc thu, nội dung khác được phát hiện.
- [ ] Hoàn từng lượng dùng dòng và thực trả lịch sử, xét chính sách phí của đúng nhánh; tổng hoàn không vượt lượng/tiền còn quyền.
- [ ] Một nghĩa vụ tiền có tham chiếu và kết quả kiểm chứng; kết quả lặp không tăng thu/hoàn, hàng trả chưa kiểm không tự bán lại.

## 11. Gói bàn giao và kết luận

Một đặc tả hoàn chỉnh về cấp áp dụng giá không dừng ở sơ đồ sản phẩm → biến thể → chào bán. Gói bàn giao nên có:

- Từ điển các đối tượng và sự khác nhau giữa giá thay thế, phụ thu, tham chiếu, giá tổng hợp và thực trả phân bổ.
- Bảng nguồn giá được phép sử dụng theo chủ thể bán, quyền kế thừa và thứ tự ưu tiên.
- Ngữ cảnh, khoảng hiệu lực, quy tắc thiếu/xung đột và cách xử lý tại các mốc quyết định.
- Bộ dữ liệu chứng minh giá thẻ, giá biến thể và giá dòng đơn có thể khác mà vẫn giải thích được.
- Ví dụ giỏ nhiều dòng với tổng ưu đãi/phí đối chiếu được và ví dụ hủy/trả từng lượng.
- Tiêu chí kiểm thử giá đổi, chào bán đổi, tranh tồn cuối, yêu cầu gửi lại và hoàn tiền gửi lặp.

Điểm quan trọng nhất là bảo toàn cùng một đối tượng giao dịch từ lúc khách chọn hàng đến lúc xử lý quyền lợi sau mua. Cấp khai báo giúp tổ chức dữ liệu; quyền áp dụng, ngữ cảnh và bằng chứng cam kết mới quyết định khách thực sự phải trả bao nhiêu. Khi ranh giới ấy rõ, hệ thống có thể thay bảng giá mà không thay lịch sử, gộp sản phẩm để khám phá mà không bán nhầm biến thể, và hoàn một phần mà không phải đoán giá từ màn hình hiện tại.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu cách mô hình hóa giá của nền tảng cụ thể, không xác nhận chuỗi kế thừa S1/S2, khoảng hiệu lực hay chính sách hoàn giả định trong bài là mặc định của mọi hệ thống.

1. [Shopify GraphQL Admin API — ProductVariant](https://shopify.dev/docs/api/admin-graphql/latest/objects/ProductVariant). Tra cứu định danh biến thể và các trường giá gắn với lựa chọn hàng cụ thể, thay vì coi mọi lựa chọn trong sản phẩm có chung giá.
2. [commercetools — Pricing and discounts overview](https://docs.commercetools.com/api/pricing-and-discounts-overview). Tra cứu phạm vi giá theo biến thể và ngữ cảnh như tiền tệ, quốc gia, nhóm khách, kênh, hiệu lực; dùng để đặt câu hỏi về ứng viên hợp lệ và quy tắc chọn giá.
3. [Shopify GraphQL Admin API — ProductVariantContextualPricing](https://shopify.dev/docs/api/admin-graphql/latest/objects/ProductVariantContextualPricing). Tra cứu giá biến thể trong ngữ cảnh quốc gia, giá kết quả và dữ liệu liên quan đến lượng; đối chiếu vì sao giá phải mang ngữ cảnh áp dụng.
4. [Shopify GraphQL Admin API — DiscountAllocation](https://shopify.dev/docs/api/admin-graphql/latest/objects/DiscountAllocation). Tra cứu số tiền giảm thực tế được phân bổ vào dòng và liên kết tới quy tắc ưu đãi; phân biệt ý định giảm với kết quả tiền cần đối chiếu.
