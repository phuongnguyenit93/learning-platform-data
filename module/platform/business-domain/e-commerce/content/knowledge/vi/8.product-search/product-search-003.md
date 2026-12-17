# Thiết kế bộ lọc theo giá, biến thể, khả năng giao và tình trạng hàng

> **Trọng tâm:** Thiết kế hợp đồng bộ lọc để từng kết quả có ít nhất một lựa chọn bán tương thích về giá, biến thể, khả năng giao và tình trạng hàng. **Nguyên tắc cốt lõi:** Không ghép bằng chứng từ những lựa chọn khác nhau; danh sách chỉ hỗ trợ khám phá, còn cam kết tồn và tiền phải được kiểm chứng lại ở giao dịch.

## Mục tiêu học tập

- Xác định đúng cấp sản phẩm, biến thể, đề xuất bán và phương án thực hiện của từng điều kiện lọc.
- Thiết kế cơ sở giá, dấu so sánh, phép OR/AND và cách xử lý dữ liệu thiếu thành quy tắc kiểm thử được.
- Tính tập kết quả, số đếm theo nhóm tự loại trừ và biến thể đại diện từ một bộ dữ liệu có nhiều lựa chọn bán.
- Phân biệt khả năng mua, giữ tồn, khả năng giao và cam kết giao khi khách đổi địa chỉ hoặc số lượng.
- Kiểm chứng kết quả tìm cũ, tranh lượng cuối, yêu cầu gửi lại và hoàn từng dòng mà không làm sai quyền lợi đã chốt.

Bộ lọc sản phẩm không chỉ giúp thu hẹp một danh sách. Mỗi kết quả sau lọc đưa ra một lời giải thích ngầm: khách có thể tìm thấy một lựa chọn đáp ứng những điều kiện mình vừa chọn. Nếu bộ lọc lấy màu từ biến thể này, giá từ biến thể khác và tồn kho từ một nơi không giao tới địa chỉ của khách, danh sách trông đúng nhưng không có món hàng nào thật sự mua được.

Bài học tập trung vào cách đặc tả bộ lọc thương mại điện tử bằng điều kiện có thể kiểm chứng: lọc trên đơn vị nào, dùng giá nào, xét khả năng giao tới đâu, hiểu tình trạng hàng ra sao và thể hiện kết quả bằng biến thể nào. Kết quả tìm kiếm chỉ là một đánh giá tại thời điểm nhất định; không thay thế kiểm tra lại khi đặt hàng, giữ tồn, thu tiền hoặc giải quyết hoàn trả.

## 1. Đầu ra cần có trước khi thiết kế giao diện

Một đặc tả bộ lọc đủ dùng phải trả lời được sáu câu hỏi sau:

1. **Khách đang lọc cái gì?** Sản phẩm, biến thể, đề xuất bán của nhà bán hay phương án thực hiện từ kho cụ thể?
2. **Giá được so với ngưỡng là giá nào?** Giá niêm yết, giá bán hiện hành, giá theo nhóm khách hay số tiền sau ưu đãi có điều kiện?
3. **Điều kiện biến thể có cùng được thỏa mãn không?** Có một biến thể vừa đúng màu, đúng cỡ, đúng giá và có thể giao hay không?
4. **“Có hàng” có nghĩa gì?** Có tồn vật lý, có lượng được bán, có thể đặt trước hay chỉ đang mở nhận thông báo?
5. **“Giao được” được đánh giá theo ngữ cảnh nào?** Địa chỉ, số lượng, hạn nhận, nhà bán và phương thức giao đã biết đến đâu?
6. **Kết quả được trình bày và duy trì thế nào?** Thẻ sản phẩm dùng biến thể nào, số đếm có cùng đơn vị không, dữ liệu cũ được xử lý ra sao?

Sản phẩm bàn giao không cần là một tài liệu BA chung. Với chủ đề này, có thể dùng gói nhỏ gồm bảng định nghĩa bộ lọc, quy tắc kết hợp, bộ dữ liệu mẫu, bảng kết quả kỳ vọng, quy tắc trạng thái và các tiêu chí nghiệm thu theo hành vi mua hàng.

## 2. Chọn đơn vị đánh giá: điều kiện phải gặp nhau ở một lựa chọn bán

### 2.1. Bốn cấp thường bị trộn lẫn

| Cấp | Ví dụ dữ liệu | Sai sót nếu dùng nhầm cấp |
|---|---|---|
| Sản phẩm | Tên mẫu giày, thương hiệu, ngành hàng | Kết luận mẫu có cỡ 41 và màu đen, nhưng không có biến thể đen cỡ 41 |
| Biến thể | Mã SKU, màu, cỡ, dung lượng, quy cách | Hiển thị giá của SKU rẻ nhất trong khi SKU khớp bộ lọc đắt hơn |
| Đề xuất bán | Nhà bán, kênh, giá theo ngữ cảnh, quyền bán | Ghép giá của nhà bán A với khả năng giao của nhà bán B |
| Phương án thực hiện | Kho phục vụ địa chỉ, lượng khả dụng, hạn giao | Báo có hàng vì kho khác còn tồn nhưng không phục vụ khách |

Một sản phẩm có thể chỉ có một biến thể và một nhà bán. Khi đó mô hình đơn giản hơn, nhưng nguyên tắc không đổi: mọi điều kiện liên quan đến lựa chọn mua phải cùng đúng trên một lựa chọn tương thích.

**Quy tắc cùng lựa chọn:** Sản phẩm được giữ trong kết quả khi tồn tại ít nhất một biến thể, đề xuất bán và phương án thực hiện hợp lệ, cùng thỏa các bộ lọc đang áp dụng. Không cho phép mỗi điều kiện lấy một bằng chứng từ một lựa chọn khác rồi ghép lại.

Ví dụ mẫu áo có SKU đỏ–M giá 250.000đ và SKU đen–L giá 300.000đ. Khách chọn đỏ và L thì mẫu áo không đạt, mặc dù toàn bộ danh mục biến thể của mẫu có cả giá trị đỏ lẫn L. Tương tự, SKU đỏ–M không đạt điều kiện giao trong hai ngày chỉ vì SKU đen–L có ở kho gần khách.

### 2.2. Lượng khách muốn mua là một phần của điều kiện

Nếu ô tìm kiếm chưa có số lượng, phải chốt giả định rõ ràng. Trong bài, trạng thái “mua ngay” của danh sách được xét cho **một đơn vị bán**, trừ khi khách đã chỉ định số lượng khác. Đơn vị bán có thể là một chiếc, một hộp hoặc một kiện theo quy cách đã công bố.

Một SKU còn một chiếc phù hợp với tìm mua một chiếc nhưng không đủ cho tìm mua ba chiếc. Không được âm thầm đổi giả định sang ba chiếc ở trang chi tiết mà vẫn giữ nhãn “đủ hàng” từ danh sách. Khi thay số lượng, phải đánh giá lại tồn, hạn mức, giá bậc thang và khả năng giao nếu những chính sách đó có áp dụng.

Hàng bán theo bộ cũng cần thống nhất đơn vị. “Còn 4” là bốn bộ hay bốn linh kiện? Bộ lọc tồn không thể trả lời đúng khi quy cách bán và quy cách kho bị dùng thay nhau.

## 3. Đặc tả hợp đồng cho từng bộ lọc

Một bộ lọc nên có định nghĩa nghiệp vụ độc lập với kiểu điều khiển giao diện. Thanh kéo, ô đánh dấu hay chip chỉ là cách nhập điều kiện.

| Nhóm lọc | Đầu vào cần chốt | Quy tắc mẫu của bài | Thông tin phải hiển thị hoặc giải thích |
|---|---|---|---|
| Giá | Hai cận, tiền tệ, cơ sở giá, ngữ cảnh khách | So giá bán một đơn vị của lựa chọn khớp; hai cận đều bao gồm | Đơn vị đồng; đã gồm thuế của ví dụ; chưa gồm phí giao |
| Màu/cỡ | Mã thuộc tính, tập giá trị đã chọn | OR trong một thuộc tính; AND giữa các thuộc tính trên cùng biến thể | Tên dễ hiểu, không chỉ mã nội bộ |
| Khả năng giao | Địa chỉ hoặc vùng, số lượng, hạn nhận, phương thức nếu có | Chỉ đạt khi có phương án hợp lệ cho chính lựa chọn đang xét | Nơi giao và thời điểm đánh giá; không ngụ ý đã giữ hàng |
| Tình trạng hàng | Tập trạng thái muốn xem | “Mua ngay” khác “Đặt trước”; không gộp thành có hàng | Hành động tiếp theo và giới hạn của từng trạng thái |

Mọi quy tắc ở bảng là **chính sách giả định để học và kiểm thử**, không phải quy tắc mặc định của mọi cửa hàng. Nhóm phân tích phải chốt lại nếu doanh nghiệp dùng giá chưa thuế, chia kiện nhiều kho, cho phép nợ hàng hoặc có chương trình giá riêng.

### 3.1. Giá trị thiếu không được giả thành đạt

Cần phân biệt:

- Không chọn bộ lọc giá khác với chọn giá từ 0đ.
- Chưa biết địa chỉ khác với giao được tới mọi nơi.
- Chưa cập nhật tồn khác với tồn bằng không.
- Chưa có ngày giao dự kiến khác với giao ngay.
- Không áp dụng cỡ cho ngành hàng này khác với một sản phẩm có cỡ “không xác định”.

Nếu bộ lọc yêu cầu một thông tin nhưng lựa chọn không có dữ liệu đủ tin cậy, phải dùng chính sách rõ ràng: loại khỏi tập “đã xác nhận đạt”, giữ trong nhóm cần xác định thêm, hoặc yêu cầu khách bổ sung ngữ cảnh. Không tự gán kết quả thuận lợi để làm danh sách dài hơn.

## 4. Lọc theo giá: một con số phải có đủ ngữ cảnh

### 4.1. Cơ sở so sánh phải nhất quán

Trong tình huống mẫu của bài, giá lọc là **giá bán hiện hành của một đơn vị biến thể cho khách và kênh đang xét, đã gồm thuế, chưa gồm phí giao**. Không có giá thành viên và không có ngoại tệ. Vì vậy, lựa chọn giá 1.200.000đ đạt bộ lọc “không quá 1.200.000đ”; giá 1.200.001đ không đạt.

Nếu cửa hàng dùng điều kiện “dưới 1.200.000đ”, dấu so sánh phải đổi thành nhỏ hơn, không được dùng cùng nhãn cho hai cách hiểu. Với hai ô “Từ” và “Đến”, cần chốt có bao gồm hai cận không; trong bài là có. Đầu vào có cận dưới lớn hơn cận trên phải được báo để sửa, không tự đổi chỗ rồi coi như khách đã xác nhận.

Tiền cần được so trên giá trị chính xác theo đơn vị tiền đã chốt. Không quyết định bằng chuỗi định dạng hoặc bằng số đã rút gọn trên thẻ như “1,2 triệu”. Bước nhảy của thanh kéo là lựa chọn giao diện, không được làm mất ý nghĩa cận khách nhập chính xác.

### 4.2. Không dùng giá thấp nhất của sản phẩm để đại diện sai biến thể

Mẫu giày có trắng–41 giá 950.000đ và đen–41 giá 1.200.000đ. Khi chọn đen và cỡ 41, giá lọc và giá hiển thị của kết quả phải dựa trên đen–41. Thẻ “từ 950.000đ” có thể đúng cho toàn bộ mẫu nhưng làm khách hiểu sai điều kiện đã lọc.

Nếu nhiều lựa chọn cùng đạt, có thể chọn biến thể đại diện theo một quy tắc ổn định, chẳng hạn lựa chọn đạt có giá thấp nhất, sau đó ưu tiên hạn giao sớm hơn, cuối cùng dùng mã ổn định để phá hòa. Chính sách này phải áp dụng **sau khi** xác định tập đạt, không chọn SKU rẻ nhất trước rồi bỏ qua các lựa chọn khác.

Một thẻ có thể hiển thị khoảng giá trong các lựa chọn đạt. Phải ghi rõ khoảng đó thuộc tập đã lọc; không trộn lại các cỡ hoặc nhà bán mà khách vừa loại bỏ.

### 4.3. Ưu đãi cấp giỏ chưa đủ điều kiện không phải giá lọc chắc chắn

Ví dụ cửa hàng giảm 100.000đ cho giỏ đủ 900.000đ. Một SKU giá 600.000đ không tự có giá lọc 500.000đ, vì giỏ chỉ có SKU đó chưa đủ ngưỡng. Nếu cần thể hiện tiềm năng ưu đãi, tách nó khỏi giá dùng cho bộ lọc: “Có ưu đãi khi giỏ đủ điều kiện”, kèm điều kiện thật.

Nếu hệ thống có đủ giỏ hiện tại và cho phép lọc theo “số tiền tăng thêm khi thêm sản phẩm”, đó là một chức năng khác với lọc giá một đơn vị. Nó phải xử lý lại toàn giỏ, phân bổ giảm giá và thay đổi số lượng; không được dùng cùng nhãn “Giá sản phẩm” để che sự khác nhau.

Với giá thành viên hoặc mã riêng, chỉ dùng khi đã xác định khách thật sự có quyền và đã chọn chính sách áp dụng. Mức giảm tối đa có thể đạt bởi một nhóm khác không phải giá của khách hiện tại.

### 4.4. Giá đổi giữa hai bước không được bị che giấu

Danh sách có thể được lập từ một phiên đánh giá trước. Khi khách mở sản phẩm hoặc đặt hàng, hệ thống cần kiểm tra lại theo điểm cam kết đã quy định. Nếu giá thay đổi, hiển thị giá và tổng tiền mới trước khi khách xác nhận giao dịch bị thay đổi. Không được dựa vào thao tác lọc trước đó để tự thu một số tiền khác.

Sau khi đơn đã được chấp nhận, giá và phân bổ ưu đãi gốc của dòng đơn là bằng chứng cho giao dịch đó. Việc khách thay bộ lọc hoặc giá danh sách đổi về sau không làm thay đổi khoản được hoàn của lượng hàng trả lại.

## 5. Lọc theo biến thể: OR, AND và lựa chọn đại diện

### 5.1. Quy tắc kết hợp cần đọc được thành lời

Giả định cửa hàng dùng:

- Chọn màu đen hoặc trắng: **màu thuộc {đen, trắng}**.
- Chọn cỡ 41 hoặc 42: **cỡ thuộc {41, 42}**.
- Giữa màu và cỡ: **màu đạt AND cỡ đạt trên cùng một biến thể**.
- Giá, tình trạng hàng và khả năng giao: tiếp tục AND với biến thể đó và đề xuất bán tương thích.
- Không chọn giá trị nào trong một thuộc tính: thuộc tính đó không hạn chế kết quả, không phải loại mọi sản phẩm.

Không thể giả định tất cả ngành hàng đều dùng cùng phép kết hợp. Một bộ lọc “phải có đồng thời USB-C và HDMI” của máy tính có thể cần AND trong thuộc tính tính năng. Tên bộ lọc, dữ liệu thuộc tính và câu mô tả phải phản ánh đúng ý nghĩa. Trong bài, màu và cỡ là thuộc tính đơn trị của biến thể nên dùng OR trong nhóm đã chọn.

### 5.2. Không để thẻ kết quả mở sang một biến thể không đạt

Khách chọn đen–41 không quá 1.200.000đ. Nếu sản phẩm đạt nhờ SKU đen–41, nhấp vào thẻ phải ưu tiên mở đúng lựa chọn đó hoặc đưa khách tới tập lựa chọn đạt đã được chỉ rõ. Không mở mặc định trắng–42 rồi bắt khách tự tìm lại.

Quy tắc đại diện còn phải áp dụng cho ảnh, nhãn giá, trạng thái và hạn giao. Ảnh màu trắng đi cùng chip đen có thể gây nhầm dù giá đúng. Nếu chỉ có một ảnh sản phẩm chung, dùng nhãn và lựa chọn đang áp dụng để tránh tạo một lời khẳng định sai về màu.

Khi một SKU đại diện không còn đạt sau cập nhật, có thể chuyển sang SKU khác vẫn đạt theo chính sách đã công bố. Không được giữ nhãn cũ rồi thay giá hoặc cỡ âm thầm. Nếu không còn SKU nào đạt, bỏ sản phẩm khỏi tập đạt hoặc chuyển sang trạng thái thông báo phù hợp.

### 5.3. Nhà bán và kho không được làm vỡ liên kết

Một SKU từ hai nhà bán có thể có hai mức giá và hai vùng giao khác nhau. Cần xét từng đề xuất bán, không lấy giá thấp của A và hạn giao nhanh của B. Tương tự, lượng khả dụng ở kho X không được đi cùng thời gian giao của kho Y nếu Y không có lượng có thể cấp cho yêu cầu.

Nếu doanh nghiệp cho phép gom lượng từ nhiều kho, phải có một phương án thực hiện hợp lệ cho đúng số lượng, chi phí và hạn nhận. Tổng tồn của các kho không tự chứng minh có một phương án như vậy. Không cần thiết kế thuật toán chia kho trong bài này; cần xác định điều kiện đầu ra mà phương án đó phải đáp ứng để bộ lọc được kết luận đạt.

## 6. Lọc theo khả năng giao: đủ dữ kiện mới được hứa đủ mức

### 6.1. Tách bốn câu hỏi

| Câu hỏi | Bằng chứng cần có | Điều không được suy ra |
|---|---|---|
| Có phục vụ vùng này không? | Vùng giao và hạn chế cho nhà bán, loại hàng | Không có nghĩa là còn lượng bán |
| Có phương án cho lượng cần mua không? | Lượng được cấp và phương án kho phù hợp | Không có nghĩa là nhận đúng hạn khách muốn |
| Có thể giao trước hạn đã chọn không? | Mốc đánh giá, thời gian chuẩn bị, lịch phục vụ, phương án giao | Không có nghĩa là đã đặt chỗ vận chuyển |
| Có được giao miễn phí không? | Chính sách phí, giá trị giỏ, địa chỉ, phương thức | Không thể suy từ nhãn giao được hoặc giao nhanh |

Trong tình huống của bài, “giao trước hoặc đúng D+3” là hạn giao của phương án đã đánh giá cho một đơn vị tới địa chỉ thử nghiệm. Những mốc D+1, D+2, D+5 là dữ kiện giả định; không phải một cam kết chung của hãng vận chuyển nào.

### 6.2. Khi chưa có địa chỉ

Không nên hiển thị “Giao trong hai ngày” như kết luận chắc chắn cho mọi khách. Có thể:

- Yêu cầu chọn vùng trước khi bật bộ lọc cần địa chỉ.
- Hiển thị danh sách chưa đánh giá giao và nhắc bổ sung vùng khi khách chọn giao nhanh.
- Dùng vùng đã chọn trước đó nhưng phải cho thấy vùng đang áp dụng và cho phép đổi.

Nếu dùng tỉnh/thành mà chưa biết địa chỉ chi tiết, cần công bố mức độ đánh giá tương ứng. Một vùng có ngoại lệ không được mô tả là đã xác nhận tới mọi địa chỉ. Đổi địa chỉ, phương thức giao hoặc số lượng là sự kiện đánh giá lại, không chỉ đổi dòng chữ trên đầu trang.

### 6.3. Ranh giới và thời điểm

Đặc tả cần chốt giờ lấy đơn, lịch làm việc, ngày nghỉ và múi giờ khi các yếu tố này ảnh hưởng kết quả. Một lựa chọn “đến cuối ngày thứ Sáu” không đồng nghĩa “trong 72 giờ”. Không đưa một ngày dự kiến thiếu cơ sở vào bộ lọc chỉ để khách có thể chọn.

Khi phương án giao hết hiệu lực hoặc không lấy được dữ liệu cần thiết, trạng thái nên là chưa xác định theo chính sách, không tự giữ nhãn giao nhanh từ lần trước. Giao diện cần cho khách biết điều kiện nào đang thiếu và hành động nào có ích, chẳng hạn đổi địa chỉ hoặc thử lại, thay vì kết luận sản phẩm không tồn tại.

## 7. Lọc theo tình trạng hàng: mô hình hành động thay vì một cờ có/không

### 7.1. Phân biệt các trạng thái có ý nghĩa mua hàng

| Trạng thái | Ý nghĩa theo chính sách mẫu | Có trong bộ lọc “Mua ngay” không? | Hành động phù hợp |
|---|---|---|---|
| Mua ngay | Đang được bán, đủ lượng khả dụng cho yêu cầu và có phương án giao hợp lệ nếu đã yêu cầu | Có | Chọn mua; tiếp tục kiểm tra khi đặt |
| Đặt trước | Được nhận đơn trước khi có lượng thực hiện ngay; có điều kiện riêng | Không | Xem và chấp nhận điều kiện đặt trước |
| Tạm hết | Không đủ lượng được bán cho yêu cầu hiện tại | Không | Xem lựa chọn khác hoặc nhận thông báo nếu có |
| Tạm ngừng bán | Bị chặn nhận đơn mới theo phạm vi hiện hành | Không | Hiển thị thông tin phù hợp; không mời đặt bằng đường vòng |
| Chưa xác định | Chưa có đủ dữ liệu đáng tin để kết luận | Không thuộc tập đã xác nhận | Bổ sung ngữ cảnh hoặc đánh giá lại |

Nếu bộ lọc cho chọn “Mua ngay hoặc Đặt trước”, hai trạng thái được OR nhưng phải giữ nhãn riêng trên từng lựa chọn. Không đổi tất cả thành “có hàng”, vì thời điểm thực hiện và nghĩa vụ tiền khác nhau.

### 7.2. Tồn vật lý không bằng lượng được mua

Lượng được mua có thể nhỏ hơn tồn vật lý do giữ chỗ còn hiệu lực, cách ly chất lượng, hạn mức bán, phần dành cho kênh khác hoặc hạn chế theo lô. Bộ lọc không nhất thiết công khai mọi số nội bộ, nhưng phải kết luận dựa trên lượng có quyền bán cho yêu cầu, không dựa trên con số tồn tổng thuận lợi nhất.

Nếu số tồn đầu vào đã trừ giữ chỗ, không được trừ lần nữa. Đặc tả cần ghi rõ ý nghĩa dữ liệu được cung cấp cho quyết định. Với tồn âm hoặc nguồn dữ liệu mâu thuẫn, không tự suy là có thể nhận đơn rồi xử lý sau.

Một dòng có đủ tồn nhưng bị chặn giao tới địa chỉ khách không đạt tập “mua ngay và giao tới đây”. Một dòng được đặt trước cũng không được mô tả là còn tồn. Chỉ có thể dùng nhãn tổng hợp khi từng điều kiện thành phần và thứ tự giải thích đã được chốt.

## 8. Số đếm, sắp xếp và trạng thái bộ lọc phải dùng cùng một hợp đồng

### 8.1. Đếm sản phẩm hay đếm biến thể?

Trong bài, danh sách hiển thị **một thẻ cho một sản phẩm**, vì vậy tổng kết quả đếm sản phẩm có ít nhất một lựa chọn đạt. Một sản phẩm có ba SKU đạt vẫn tính là một kết quả. Nếu muốn hiện số SKU, dùng nhãn riêng, không thay đổi đơn vị đếm giữa các bộ lọc.

Sắp xếp theo giá dùng giá đại diện của **các lựa chọn đạt**. Không sắp xếp theo SKU rẻ nhất toàn sản phẩm khi SKU đó đã bị loại. Khi bằng giá, dùng quy tắc phá hòa ổn định để tránh thứ tự thay đổi không cần thiết giữa các trang.

### 8.2. Số cạnh một giá trị lọc phải giải thích được

Có hai cách đếm phổ biến cần chọn rõ, không trộn:

- Đếm kết quả hiện tại: áp dụng toàn bộ điều kiện, kể cả nhóm đang nhìn.
- Đếm theo nhóm tự loại trừ: khi tính số cho một giá trị màu, bỏ toàn bộ điều kiện màu hiện tại rồi thử đúng giá trị đó; giữ nguyên các nhóm giá, cỡ, giao và trạng thái.

Bài dùng cách thứ hai để giúp khách nhìn thấy lựa chọn thay thế. Con số cạnh màu trắng có nghĩa “số sản phẩm sẽ đạt nếu chỉ chọn màu trắng, với các nhóm khác giữ nguyên”. Nó **không** có nghĩa số kết quả tăng thêm nếu cộng trắng vào đen đang chọn, vì hai tập có thể trùng sản phẩm.

Ví dụ mẫu X có cả đen–41 và trắng–41 cùng đạt. Hai số đếm riêng có thể đều bằng một nhưng chọn cả hai màu vẫn chỉ có một thẻ X. Không cộng cơ học các số cạnh giá trị để suy tổng kết quả.

### 8.3. Thao tác và dữ liệu trả về

Chuyển nhóm lọc cần quy định rõ khi nào áp dụng: ngay khi chọn hay sau nút “Áp dụng”. Nếu có nút áp dụng, tập đang sửa và tập đã áp dụng phải phân biệt; nút “Hủy” không được để danh sách dùng một nửa bộ lọc mới.

Khi áp dụng thay đổi, trở về trang đầu nếu trang cũ không còn có ý nghĩa. Thẻ, tổng kết quả và số đếm bộ lọc phải thuộc cùng ngữ cảnh đánh giá. Phản hồi của yêu cầu cũ đến sau không được ghi đè bộ lọc mới hơn.

Liên kết chia sẻ hoặc lịch sử điều hướng có thể lưu các lựa chọn lọc và vùng phù hợp theo chính sách riêng tư. Không nhúng địa chỉ cá nhân đầy đủ vào URL. Khi khôi phục, đánh giá lại dữ liệu hiện hành; liên kết lưu bộ lọc không phải vé bảo đảm giá hoặc tồn cũ.

## 9. Sản phẩm mẫu: tìm giày đen cỡ 41 để nhận đúng hạn

### 9.1. Dữ kiện đầu vào

Cửa hàng Mây có một nhà bán và một loại giày. Tại mốc T0, khách chọn địa chỉ thử nghiệm Z, mua một đôi, giá không quá 1.200.000đ, màu đen, cỡ 41, nhận trước hoặc đúng D+3 và chỉ xem “Mua ngay”. D+0 là ngày đánh giá trong tình huống. Các giá đã gồm thuế, chưa gồm phí giao; bộ lọc không xét phí giao. Không có giá thành viên, mã giảm hay giới hạn khách trong lượt lọc này. Các lượng trong bảng là lượng được bán còn lại sau giữ chỗ tại T0.

| Sản phẩm | SKU | Màu | Cỡ | Giá một đôi | Lượng được bán | Phương án tới Z | Tình trạng |
|---|---|---|---:|---:|---:|---|---|
| P1 Gió | G-D41 | Đen | 41 | 1.200.000đ | 1 | D+2 | Mua ngay |
| P1 Gió | G-D42 | Đen | 42 | 1.050.000đ | 3 | D+5 | Mua ngay |
| P1 Gió | G-T41 | Trắng | 41 | 950.000đ | 2 | D+2 | Mua ngay |
| P1 Gió | G-X41 | Xanh | 41 | 900.000đ | 0 | D+12 theo điều kiện đặt trước | Đặt trước |
| P2 Mây | M-D41 | Đen | 41 | 1.400.000đ | 2 | D+1 | Mua ngay |
| P2 Mây | M-D42 | Đen | 42 | 1.100.000đ | 1 | D+2 | Mua ngay |
| P3 Nắng | N-D41 | Đen | 41 | 1.150.000đ | 1 | D+2 | Mua ngay |
| P4 Sương | S-D41 | Đen | 41 | 1.000.000đ | 1 | D+5 | Mua ngay |

Bảng cho sẵn phương án giao của từng SKU; không suy thêm từ tên sản phẩm. “Mua ngay” ở cột cuối nói hàng được bán ngay với phương án riêng của nó, không tự nói phương án đó đạt D+3 khách đang chọn.

### 9.2. Hợp đồng đánh giá và kết quả kỳ vọng

Luồng kiểm tra có thể mô tả như sau. Đây là luồng quyết định nghiệp vụ, không bắt buộc thứ tự gọi dịch vụ hay kiến trúc triển khai.

```mermaid
flowchart TD
    A["Nhận bộ lọc và ngữ cảnh khách"] --> B{"Giá trị và ngữ cảnh đủ để đánh giá?"}
    B -->|"Không"| C["Báo trường cần sửa hoặc cần bổ sung"]
    B -->|"Có"| D["Xét từng biến thể và đề xuất bán tương thích"]
    D --> E{"Cùng lựa chọn đạt màu, cỡ và giá?"}
    E -->|"Không"| F["Loại lựa chọn này, không ghép từ lựa chọn khác"]
    E -->|"Có"| G{"Đúng trạng thái và đủ lượng được bán?"}
    G -->|"Không"| F
    G -->|"Có"| H{"Có phương án tới Z đạt hạn nhận?"}
    H -->|"Không hoặc chưa rõ"| F
    H -->|"Có"| I["Giữ lựa chọn đạt"]
    I --> J["Nhóm theo sản phẩm và chọn đại diện trong tập đạt"]
    J --> K["Trả thẻ, tổng và số đếm cùng ngữ cảnh"]
    K --> L["Kiểm tra lại khi khách tạo cam kết mua"]
```

Kết quả chuẩn tại T0:

| Sản phẩm | Kết luận | Bằng chứng hoặc lý do loại | Giá trên thẻ theo lựa chọn đạt |
|---|---|---|---:|
| P1 Gió | Đạt | G-D41 đúng đen–41, giá bằng cận, đủ một đôi, D+2 | 1.200.000đ |
| P2 Mây | Không đạt | M-D41 vượt giá; M-D42 đúng giá và giao nhưng sai cỡ | Không có thẻ trong tập hiện tại |
| P3 Nắng | Đạt | N-D41 đồng thời đạt tất cả điều kiện | 1.150.000đ |
| P4 Sương | Không đạt | S-D41 đúng màu, cỡ, giá, tồn nhưng D+5 trễ hạn | Không có thẻ trong tập hiện tại |

Tổng kết quả là hai sản phẩm. Sắp xếp giá tăng dần cho P3 trước P1. Nhấp P1 mở G-D41, không mở G-T41 chỉ vì SKU trắng rẻ hơn. Không dùng G-D42 để làm P1 có giá 1.050.000đ trong tập cỡ 41.

Với số đếm màu theo nhóm tự loại trừ và giữ nguyên các nhóm khác: đen có 2 sản phẩm, trắng có 1 sản phẩm, xanh có 0. Khi chọn cả đen và trắng, tập sản phẩm vẫn là P1 và P3, tổng 2; P1 có hai lựa chọn đạt. Theo quy tắc đại diện rẻ nhất trong tập đạt, thẻ P1 khi đó đại diện G-T41 giá 950.000đ và phải chuyển ảnh/nhãn tương ứng, không giữ ảnh đen cùng giá trắng mà không giải thích.

Nếu chọn thêm cỡ 42 trong nhóm cỡ, nhưng vẫn chỉ đen, P2 được bổ sung nhờ M-D42; G-D42 vẫn bị loại do D+5. Tổng là ba sản phẩm P1, P2, P3. Nếu xóa riêng hạn D+3, giữ các điều kiện gốc còn lại, P4 được bổ sung nhưng P2 vẫn không đạt vì cỡ 41 vượt giá.

### 9.3. Từ hai danh sách cùng thấy chiếc cuối tới một đơn thật

Tại T0, hai khách cùng có thể nhìn thấy G-D41 còn mua được. Việc hiển thị cho cả hai không phải lỗi nếu tìm kiếm không giữ hàng. Lỗi xảy ra khi cả hai được xác nhận mua một lượng tổng cộng vượt một đôi còn lại.

Tại điểm chấp nhận đặt hàng, hệ thống phải quyết định và giữ lượng theo một cơ chế có thẩm quyền. Theo chính sách giả định, chỉ một yêu cầu được chấp nhận giữ một đôi; yêu cầu còn lại nhận thông báo hết lượng phù hợp và không bị thu tiền cho G-D41. Nếu giỏ còn món khác, khách được xem lại tổng và tự chọn mua phần hợp lệ, không tự tạo đơn thay.

Khách gửi lại cùng mã yêu cầu đặt hàng và cùng nội dung phải nhận lại cùng kết quả, không tạo đơn thứ hai, không giữ thêm một đôi và không thu tiền lặp. Cùng mã nhưng đổi số lượng hoặc SKU là xung đột nội dung, không coi là một yêu cầu mới đã được phép. Khóa chống lặp của giao dịch không được nhầm với mã bộ lọc hoặc mã truy vấn tìm kiếm.

### 9.4. Giỏ có ưu đãi và hoàn một phần không đi theo bộ lọc mới

Một ca tiền độc lập giúp thấy ranh giới. Khách đã được chấp nhận mua hai dòng: giày A giá 600.000đ và phụ kiện B giá 400.000đ. Không có thuế tách riêng, phí giao hay phương tiện thanh toán khác. Mã giảm 100.000đ cho tổng hàng 1.000.000đ được phân bổ tỷ lệ giá hàng: A nhận 60.000đ, B nhận 40.000đ. Tiền thực trả A là 540.000đ, B là 360.000đ, tổng thu thành công 900.000đ.

Chính sách ca này cho bảo lưu ưu đãi khi chấp thuận trả một phần, không thu hồi mã giảm và không tính phí trả. Khi khách trả B và được chấp thuận hoàn, nghĩa vụ hoàn tiền hàng là 360.000đ. Không dùng giá hiện hành của B, không chia đều 50.000đ mỗi dòng và không cộng ưu đãi của A vào B. Sau khi khoản hoàn đó thành công, tiền thu ròng còn 540.000đ ứng với A giữ lại. Sự kiện hoàn gửi lại không tạo thêm khoản hoàn cho cùng nghĩa vụ.

Ca này **không phải** dữ liệu để hạ giá các SKU trong bảng giày tại T0. Nó cho thấy ba ảnh chụp phải tách: giá dùng để lọc một lựa chọn; tổng giỏ cần đánh giá và xác nhận; giá trị thực trả của giao dịch đã chốt dùng để hoàn theo lượng. Kết quả lọc có thể hết hiệu lực, nhưng bằng chứng tiền của đơn không được viết lại theo bộ lọc hiện tại.

### 9.5. Gói đầu ra hoàn chỉnh và lý do thiết kế

Gói bàn giao gồm bảng dữ liệu T0, hợp đồng ở mục 3, bảng kết quả ở mục 9.2 và bảng chuyển tiếp dưới đây. Mã ngữ cảnh K0 chỉ lượt đánh giá bộ lọc gốc; K1 chỉ lượt mở rộng màu ở cùng dữ kiện T0, không phải khóa đặt hàng. Các dòng K0/K1 và ca tiền độc lập không được cộng dồn thành một diễn biến tiêu thụ tồn.

| Mã | Given — tiền đề | When — sự kiện | Then — đầu ra và bằng chứng nghiệm thu |
|---|---|---|---|
| C-01 | K0 có địa chỉ Z, một đôi, đen–41, giá tối đa 1.200.000đ, D+3, mua ngay | Áp dụng bộ lọc | Hai thẻ P3/N-D41 và P1/G-D41 theo giá tăng; lưu bộ điều kiện, mốc T0 và SKU chứng minh đạt; chưa giữ đôi nào |
| C-02 | Cùng T0, khách thêm màu trắng tạo K1 | K1 được áp dụng | P1 có hai SKU đạt nhưng chỉ một thẻ, đại diện G-T41 giá 950.000đ; P3 vẫn còn; tổng 2; số đếm, chip và thẻ đều thuộc K1 |
| C-03 | K1 đã hiện đúng, phản hồi K0 tới muộn | Nhận phản hồi cũ | Không thay thẻ, giá, tổng hoặc chip của K1 bằng dữ liệu K0; liên kết mở chi tiết vẫn mang lựa chọn đạt của K1 |
| C-04 | Một lượt độc lập dùng K0, hai khách cùng thấy một G-D41 | Cả hai yêu cầu đặt một đôi ở điểm chấp nhận | Chỉ một yêu cầu giữ được một đôi; yêu cầu thua không bị thu tiền cho G-D41. Danh sách được đánh giá lại, không đổi màu/cỡ để nhận đơn thay khách |
| C-05 | Yêu cầu thắng đã có mã đơn và lượng giữ một đôi | Cùng mã đặt hàng/cùng nội dung tới lại | Trả cùng kết quả giao dịch hiện tại theo chính sách; không tạo thêm đơn, giữ hoặc thu. Đổi nội dung với mã đó phải nhận xung đột, không dùng K0 làm khóa chống lặp |
| C-06 | Ca tiền độc lập mục 9.4 đã thu thành công 900.000đ | Chấp thuận trả B rồi nhận kết quả hoàn thành công hai lần | Một nghĩa vụ và một khoản hoàn 360.000đ; tiền thu ròng 540.000đ; trước xác nhận chỉ được nói phải hoàn/đang hoàn. Giá lọc hiện hành không sửa tiền thực trả gốc |

**Vì sao chọn thiết kế này?**

1. **Chứng minh ở lựa chọn bán trước, gom thẻ sau:** nhờ vậy P2 không thể mượn giá M-D42 cho cỡ M-D41. Bằng chứng SKU/đề xuất bán giúp kiểm thử giải thích được kết quả, thay vì chỉ nhìn tổng thẻ.
2. **Giá đại diện lấy trong tập đạt:** K1 được dùng giá trắng 950.000đ vì trắng đã được khách chọn. K0 không được dùng giá đó. Ảnh, nhãn và đường mở chi tiết phải chuyển cùng lựa chọn để không tạo giá mồi.
3. **Một ngữ cảnh cho toàn bộ phản hồi:** K0/K1 gắn thẻ, chip, số đếm và thời điểm đánh giá với nhau. Loại phản hồi cũ bảo vệ ý định mới của khách, nhưng không biến K1 thành quyền giữ giá hoặc tồn.
4. **Tách bằng chứng khám phá khỏi bằng chứng giao dịch:** kiểm tra lại ở điểm cam kết bảo vệ lượng cuối; phân bổ tiền gốc bảo vệ hoàn một phần. Đây là hai ranh giới khác nhau, không thể giải quyết bằng một cờ “còn hàng”.

**Nhánh ngoại lệ — giá trị đúng nhưng dữ liệu giao chưa rõ:** trong một lượt độc lập, nếu phương án D+2 của N-D41 không còn được xác định, P3 không ở tập đã xác nhận đáp ứng D+3. Giao diện giữ điều kiện, báo cần kiểm tra lại khả năng giao và có thể gợi ý bỏ hạn nhận để khách chủ động chọn; không đổi trạng thái thành “hết hàng” khi chỉ thiếu dữ liệu giao. Nếu cả G-D41 cũng hết lượng sau một giao dịch khác, tập đạt có thể rỗng. Vẫn giữ chip, không tự mở cỡ 42 và không thu tiền cho lựa chọn chưa được chấp nhận.

## 10. Tiêu chí nghiệm thu cho hợp đồng bộ lọc

Các ca sau dùng dữ liệu và chính sách ở mục 9, trừ khi ca nêu thay đổi riêng. Mỗi ca độc lập, không cộng dồn việc tiêu thụ tồn giữa các ca.

| Mã | Điều kiện và hành động | Kết quả quan sát được |
|---|---|---|
| F-01 | Áp dụng đen, 41, giá tối đa 1.200.000đ, một đôi, Z, D+3, mua ngay | Có P1/G-D41 và P3/N-D41; tổng 2; giá lần lượt 1.200.000đ và 1.150.000đ |
| F-02 | Kiểm tra P2 với bộ lọc gốc | Không ghép giá M-D42 với cỡ M-D41; P2 không có trong kết quả |
| F-03 | Chọn thêm trắng nhưng giữ các nhóm khác | Tổng vẫn 2 sản phẩm; P1 có G-D41 và G-T41 đạt; đại diện P1 đổi đúng toàn bộ giá/ảnh/nhãn theo quy tắc |
| F-04 | Chọn thêm cỡ 42 với màu chỉ đen | P2 được thêm nhờ M-D42; G-D42 không đạt hạn nhận; tổng 3 sản phẩm |
| F-05 | Chỉ đổi cận giá trên từ 1.200.000đ thành 1.199.999đ | G-D41 bị loại; còn P3; không quyết định bằng giá rút gọn “1,2 triệu” |
| F-06 | Giữ lọc gốc nhưng nhập số lượng hai đôi | Không có kết quả vì G-D41 và N-D41 chỉ còn một đôi mỗi SKU; không cộng hai sản phẩm khác nhau để báo đủ |
| F-07 | Bỏ hạn D+3 nhưng giữ điều kiện gốc khác | P4 được thêm; P2 vẫn loại do cỡ 41 vượt giá; không tự mở cỡ 42 |
| F-08 | Chưa có địa chỉ nhưng khách bật điều kiện giao D+3 | Thực hiện đúng chính sách yêu cầu ngữ cảnh; không khẳng định mọi SKU giao được và không giả ra danh sách chắc chắn |
| F-09 | Xem số đếm màu ở bộ lọc gốc | Đen 2, trắng 1, xanh 0 theo tự loại trừ nhóm màu; tổng hiện tại 2, không lấy 2+1+0 làm tổng |
| F-10 | Một yêu cầu lọc A trả chậm, sau khi kết quả bộ lọc B mới hơn đã hiển thị | A không ghi đè thẻ, tổng, số đếm hay chip của B |
| F-11 | Hai khách cùng đặt một đôi G-D41 từ dữ liệu T0 | Tối đa một đơn vị được chấp nhận giữ; người không có lượng không bị thu tiền cho dòng đó; không dùng kết quả tìm làm bằng chứng đã giữ |
| F-12 | Gửi lại yêu cầu đặt đã chấp nhận, cùng mã và nội dung | Cùng đơn và kết quả; không tăng lượng giữ, số giao dịch thu hay số đơn. Cùng mã/khác nội dung bị phát hiện xung đột |
| F-13 | Giá được kiểm tra lại khác giá trên thẻ trước khi khách xác nhận giao dịch | Hiển thị thay đổi và tổng mới theo chính sách; không thu tiền âm thầm dựa trên bộ lọc cũ |
| F-14 | Chấp thuận trả B trong ca tiền mục 9.4; thông báo kết quả hoàn bị gửi lại | Nghĩa vụ và khoản hoàn thành công chỉ 360.000đ một lần; không thay phân bổ gốc theo giá lọc hiện tại |

Nếu danh sách không có kết quả, phải giữ các chip đang áp dụng để khách biết mình vừa loại những gì. Có thể gợi ý bỏ hạn nhận hoặc mở rộng cỡ, nhưng phải là lựa chọn cho khách xác nhận. Không tự bỏ bộ lọc giá, chọn màu khác hay đưa sản phẩm quảng bá không đạt vào cùng tập mà không phân biệt.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả trong hành trình mua | Cách sửa cụ thể |
|---|---|---|
| Chỉ ghi “hỗ trợ lọc giá và cỡ” | Mỗi nhóm tự diễn giải một loại giá và cấp dữ liệu | Định nghĩa đơn vị, cơ sở giá, dấu so sánh và quy tắc cùng lựa chọn |
| Giá thấp nhất toàn mẫu quyết định đạt | Thẻ lọc cỡ 41 mở ra giá cao hơn khách chọn | Tính giá trên các lựa chọn cùng đạt, hiển thị đúng biến thể đại diện |
| Trộn tồn tổng với vùng giao | Khách có hàng trên danh sách nhưng không thể nhận tới địa chỉ | Xét lượng và phương án thực hiện tương thích với ngữ cảnh giao |
| Đặt trước được gộp vào có hàng | Khách hiểu sai ngày nhận và nghĩa vụ thanh toán | Tách trạng thái, điều kiện và hành động; chỉ gộp khi nhãn nói rõ |
| Số đếm biến thể đi với thẻ sản phẩm | Tổng kết quả không khớp số thẻ và bộ lọc khó giải thích | Chọn đơn vị đếm, gom theo sản phẩm và kiểm chứng bằng bộ dữ liệu nhỏ |
| Bỏ bộ lọc đang chọn để tránh trang rỗng | Kết quả mới không còn đáp ứng nhu cầu mà khách không biết | Giữ điều kiện; đề xuất thay đổi có chủ đích để khách chọn |
| Dữ liệu cũ ghi đè lần lọc mới | Chip nói một điều, danh sách nói điều khác | Gắn ngữ cảnh/thứ tự yêu cầu và chỉ hiển thị kết quả tương ứng hiện hành |
| Coi nhãn còn hàng là quyền giữ hàng | Hai khách được chấp nhận chiếc cuối hoặc khách bị thu cho hàng không có | Kiểm tra và giữ ở điểm cam kết; xử lý gửi lại độc lập với tìm kiếm |
| Đánh giá lại ưu đãi cũ khi hoàn | Hoàn sai tiền hoặc thu hồi ưu đãi không đúng chính sách | Giữ phân bổ thực trả theo dòng/lượng; theo dõi nghĩa vụ hoàn và chống lặp |

## Bài thực hành

### Bài 1. Chứng minh kết quả cùng biến thể

Dùng bảng giày ở mục 9.1. Mỗi câu là một lượt lọc độc lập; số lượng một đôi, tới Z, chỉ mua ngay. Liệt kê sản phẩm và SKU đạt, giá đại diện và tổng số sản phẩm.

1. Đen, cỡ 41, tối đa 1.200.000đ, hạn D+3.
2. Đen hoặc trắng, cỡ 41, tối đa 1.200.000đ, hạn D+3.
3. Đen, cỡ 41 hoặc 42, tối đa 1.200.000đ, hạn D+3.
4. Đen, cỡ 41, tối đa 1.200.000đ, không đặt hạn giao.
5. Chỉ ra một kết luận sai nếu dùng giá rẻ nhất toàn mẫu để quyết định cho P2 trong câu 1.

<details>
<summary>Hướng tự đối chiếu bài 1</summary>

1. P1/G-D41 giá 1.200.000đ; P3/N-D41 giá 1.150.000đ; tổng 2. Giá bằng cận đạt.
2. P1 có G-D41 và G-T41; đại diện G-T41 giá 950.000đ theo quy tắc rẻ nhất trong tập đạt. P3/N-D41 giá 1.150.000đ. Tổng vẫn 2 sản phẩm.
3. P1/G-D41, P2/M-D42, P3/N-D41; giá đại diện lần lượt 1.200.000đ, 1.100.000đ, 1.150.000đ; tổng 3. G-D42 không đạt vì D+5.
4. P1/G-D41, P3/N-D41 và P4/S-D41; tổng 3; giá đại diện lần lượt 1.200.000đ, 1.150.000đ, 1.000.000đ. P2/M-D41 vẫn vượt giá. Việc không đặt hạn không bỏ điều kiện phải có phương án phục vụ Z.
5. Có thể nhận nhầm P2 nhờ giá 1.100.000đ của M-D42 kết hợp cỡ 41 của M-D41. Không có một SKU P2 nào vừa đúng cỡ 41 vừa không quá 1.200.000đ, nên kết luận đó sai.

</details>

### Bài 2. Viết hợp đồng số đếm và xử lý bộ lọc rỗng

Vẫn dùng dữ liệu mục 9.1. Chọn giá tối đa 1.100.000đ, đen, cỡ 41, một đôi, Z, hạn D+3, mua ngay. Dùng chính sách đếm màu tự loại trừ ở mục 8.2.

1. Tập hiện tại có bao nhiêu sản phẩm? Vì sao P1, P2, P3, P4 đều không đạt?
2. Số cạnh màu đen, trắng, xanh là bao nhiêu khi giữ các nhóm khác?
3. Khi chỉ đổi màu sang trắng, thẻ nào xuất hiện và giá đại diện bao nhiêu?
4. Đề xuất một thông báo rỗng và một hành động gợi ý không tự phá bộ lọc.

<details>
<summary>Hướng tự đối chiếu bài 2</summary>

1. Tổng 0. G-D41 của P1 giá 1.200.000đ vượt cận; M-D41 của P2 giá 1.400.000đ vượt cận, M-D42 sai cỡ; N-D41 của P3 giá 1.150.000đ vượt cận; S-D41 của P4 trễ hạn D+3. Không dùng SKU trắng của P1 để làm màu đen đạt.
2. Đen 0, trắng 1 nhờ P1/G-T41 giá 950.000đ, xanh 0 vì G-X41 là đặt trước và không đạt hạn. Mỗi số tính khi bỏ nhóm màu hiện tại và thử riêng màu đó.
3. P1, đại diện G-T41 giá 950.000đ; tổng 1. Các nhóm giá, cỡ, giao và trạng thái vẫn giữ nguyên.
4. Ví dụ: “Chưa có giày đen cỡ 41 trong mức giá đã chọn có thể nhận trước hoặc đúng D+3 tại Z.” Hành động: “Xem màu trắng” hoặc “Điều chỉnh mức giá”, chỉ áp dụng khi khách chọn. Không đổi sang trắng âm thầm rồi ghi có một kết quả đạt bộ lọc cũ.

</details>

### Bài 3. Từ kết quả cũ tới giao dịch không trùng và hoàn đúng dòng

Một cửa hàng độc lập có SKU A giá 600.000đ, lượng được bán một đơn vị, và SKU B giá 400.000đ, đủ tồn. Hai khách cùng nhìn thấy A trên danh sách. Chính sách nhận đơn chỉ khi giữ đủ toàn bộ giỏ; không tự mua phần còn lại. Mã giảm 100.000đ cho giỏ từ 900.000đ được phân bổ theo giá trị hàng; không có thuế tách riêng hoặc phí giao. Khi chấp thuận trả một phần, bảo lưu ưu đãi, không thu hồi mã và không thu phí trả. Cả hai khách đều gửi giỏ một A và một B; chỉ yêu cầu R1 của khách thứ nhất được chấp nhận, thu thành công 900.000đ. Yêu cầu R2 của khách thứ hai bị từ chối do không giữ được A. Sau đó R1 được gửi lại cùng mã và cùng nội dung. Cuối cùng khách thứ nhất trả B, được chấp thuận và khoản hoàn được xác nhận thành công; thông báo thành công đó tới hai lần.

1. Giải thích tại sao hai danh sách cùng hiện A không cho phép xác nhận hai đơn có A.
2. Nêu kết quả tiền và giữ tồn cần có cho R2 theo chính sách nguyên giỏ.
3. Nêu kết quả của việc gửi lại R1; phân biệt với một yêu cầu mới đổi số lượng.
4. Tính thực trả từng dòng, tiền hoàn B và tiền thu ròng sau hoàn; chỉ ra dữ liệu không được lấy từ danh sách hiện tại.

<details>
<summary>Hướng tự đối chiếu bài 3</summary>

1. Danh sách chỉ đánh giá khả năng mua tại một mốc, không giữ hàng. Điểm chấp nhận phải bảo vệ tổng lượng cam kết không vượt một A. R1 đã chiếm quyền nên R2 không có đủ lượng.
2. R2 không có đơn được chấp nhận, không thu tiền, không giữ treo B hoặc bất kỳ phần nào sau khi kết thúc quyết định nguyên giỏ. Có thể gợi ý khách sửa giỏ bằng một xác nhận mới, không tự tạo đơn B.
3. Gửi lại R1 trả cùng đơn và kết quả đã chấp nhận, không giữ thêm A/B, không thu thêm 900.000đ. Cùng mã R1 mà đổi nội dung là xung đột; muốn có ý định giao dịch mới phải theo quy trình yêu cầu mới và đánh giá hiện hành, không vượt giới hạn tồn.
4. Giảm A = 100.000 × 600.000/1.000.000 = 60.000đ; giảm B = 40.000đ. Thực trả A 540.000đ, B 360.000đ. Hoàn B một lần 360.000đ; thông báo lặp không tạo nghĩa vụ hoặc giao dịch hoàn mới. Tiền thu ròng sau hoàn thành công = 900.000 − 360.000 = 540.000đ. Không dùng giá mới, mức giảm quảng bá hoặc bộ lọc hiện tại để thay phân bổ gốc.

</details>

### Bài 4. Thiết kế bộ lọc có nhiều đề xuất bán và dữ liệu giao thiếu

Một cửa hàng bình nước có bộ dữ liệu độc lập dưới đây. Mọi SKU có dung tích 500 ml, đang được mở bán; giá một bình đã gồm thuế, không có mã giảm, không xét phí giao. Lượng là lượng được bán sau giữ chỗ tại thời điểm U0. Mỗi đề xuất bán có phương án riêng tới vùng Z; không được lấy giá của nhà bán này ghép hạn giao của nhà bán khác.

| Sản phẩm | SKU | Màu | Nhà bán | Giá một bình | Lượng được bán | Phương án tới Z |
|---|---|---|---|---:|---:|---|
| A | A-R500 | Đỏ | S1 | 190.000đ | 1 | D+1 |
| A | A-B500 | Xanh | S1 | 180.000đ | 3 | D+1 |
| B | B-R500 | Đỏ | S1 | 200.000đ | 2 | D+2 |
| B | B-R500 | Đỏ | S2 | 180.000đ | 2 | D+5 |
| C | C-R500 | Đỏ | S1 | 180.000đ | 4 | Chưa xác định |

Khách chọn đỏ, 500 ml, giá một bình không quá 200.000đ, mua hai bình, tới Z trước hoặc đúng D+2, chỉ xem “Mua ngay”. Đếm một thẻ/sản phẩm; số cạnh màu theo nhóm tự loại trừ, giữ nguyên mọi nhóm khác. Không có giảm giá theo số lượng và không gom lượng từ các nhà bán khác nhau. Mỗi câu sau là một ca độc lập tại U0.

1. Liệt kê sản phẩm/SKU/nhà bán đạt, giá đại diện và tổng số thẻ; giải thích vì sao hai đề xuất B không được ghép.
2. Tính số cạnh màu đỏ, xanh và tập khi khách chọn đồng thời hai màu; nêu cách đếm nếu một sản phẩm có nhiều lựa chọn đạt.
3. Khách đổi số lượng thành ba bình nhưng giữ màu đỏ và các nhóm khác. Viết kết quả, thông báo rỗng và một hành động gợi ý không tự thay điều kiện.
4. Gọi lượt hai bình là U1, lượt ba bình là U2. U2 đã hiển thị rồi U1 mới trả về. Viết hai tiêu chí Given–When–Then để kiểm tra phản hồi cũ và trường hợp dữ liệu giao của C được bổ sung thành D+2 ở một lần đánh giá mới.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. Chỉ B/B-R500/S1 đạt; giá 200.000đ bằng cận, đủ hai bình, D+2; tổng một thẻ. A đỏ chỉ đủ một bình, A xanh sai màu; C chưa có bằng chứng đạt hạn giao. S2 của B rẻ hơn nhưng D+5 nên bị loại. Không dùng giá 180.000đ của S2 với D+2 của S1; thẻ B phải hiển thị 200.000đ và mở đúng đề xuất S1.
2. Đỏ 1 nhờ B/S1; xanh 1 nhờ A/A-B500/S1. Chọn cả đỏ và xanh cho A và B, tổng 2; giá đại diện A 180.000đ, B 200.000đ. Dù một sản phẩm có thêm nhiều lựa chọn đạt, vẫn đếm một thẻ và chọn đại diện trong tập đạt, không cộng số SKU thành tổng thẻ.
3. Tập đạt rỗng: A đỏ thiếu lượng, mỗi đề xuất B chỉ có hai bình và không có chính sách gom hai nhà bán, C chưa rõ giao. Ví dụ thông báo: “Chưa có bình đỏ 500 ml đủ ba bình trong mức giá đã chọn và đã xác nhận nhận tới Z trước hoặc đúng D+2.” Có thể gợi ý “Xem màu xanh”, vì A xanh đủ ba bình, nhưng chỉ đổi sau khi khách chọn; không tự giảm lượng xuống hai.
4. **Ca phản hồi cũ:** Given U2 đã hiện tổng 0 và chip ba bình, When U1 trả kết quả B, Then vẫn giữ U2, không đưa B hoặc tổng 1 vào giao diện và không giữ hàng từ phản hồi tìm. **Ca bổ sung giao:** Given lượt độc lập ba bình/đỏ với C đủ bốn bình và các nhóm khác không đổi, When đánh giá mới xác nhận C/S1 nhận được D+2, Then C/C-R500/S1 đạt với giá 180.000đ, tổng một thẻ; ghi ngữ cảnh mới và kiểm tra lại khi đặt. Bổ sung dữ liệu không tự tạo đơn hoặc thu tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao sản phẩm có màu đen và cỡ 41 trong danh mục chưa đủ chứng minh đạt bộ lọc đen–41?
2. “Giá không quá 1.200.000đ” khác “dưới 1.200.000đ” ở ca kiểm thử nào?
3. Khi số cạnh màu trắng bằng một, có chắc thêm trắng vào đen làm tổng tăng một không? Vì sao?
4. Điều gì xảy ra nếu chỉ biết tồn vật lý nhưng chưa biết lượng được bán và địa chỉ nhận?
5. Vì sao một nhãn “mua ngay” vẫn có thể không đạt bộ lọc nhận trước D+3?
6. Khi giá và trạng thái tìm đã thay đổi sau mua, dữ liệu nào quyết định số tiền hoàn cho một phần dòng đơn?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Màu và cỡ có thể thuộc hai SKU khác nhau. Phải có cùng biến thể và đề xuất bán/phương án thực hiện tương thích đạt mọi điều kiện liên quan; không dùng tập thuộc tính của cả sản phẩm để ghép một SKU tưởng tượng.
2. Giá đúng 1.200.000đ đạt điều kiện “không quá” nhưng không đạt “dưới”. Cần ca bằng cận, không quyết định bằng nhãn làm tròn như “1,2 triệu”.
3. Không. Số trắng được tính sau khi bỏ nhóm màu hiện tại, còn tổng khi chọn nhiều màu là hợp của các sản phẩm đạt. Một sản phẩm có cả SKU đen và trắng vẫn chỉ là một thẻ nên hai tập có thể trùng.
4. Chưa đủ cơ sở kết luận đạt tập mua được và giao tới đây. Giữ chỗ, cách ly hoặc hạn mức có thể làm lượng bán nhỏ hơn tồn; thiếu địa chỉ cũng không chứng minh có phương án giao. Cần bổ sung dữ liệu hoặc tách nhóm chưa xác định theo chính sách.
5. “Mua ngay” nói về trạng thái được nhận mua trong chính sách; một SKU có thể có phương án D+5. Hạn nhận là điều kiện bổ sung phải cùng thỏa, không tự suy từ nhãn còn hàng.
6. Dùng lượng trả được chấp thuận cùng tiền thực trả và giảm giá đã phân bổ của giao dịch gốc; theo dõi hoàn lũy kế và kết quả thực tế. Giá tìm mới không viết lại quyền lợi đã chốt, sự kiện lặp không tạo khoản hoàn thứ hai.

</details>

## Checklist nghiệm thu

- [ ] Xác định đơn vị bán, số lượng và cấp đánh giá của từng điều kiện trước khi gom theo sản phẩm.
- [ ] Có ca chứng minh mọi bộ lọc cùng đạt trên một SKU, đề xuất bán và phương án thực hiện tương thích.
- [ ] Giá lọc ghi rõ tiền tệ, thuế, phí giao và quyền áp dụng ưu đãi; giá bằng cận có kết quả kiểm thử riêng.
- [ ] OR trong nhóm và AND giữa nhóm được chốt đúng nghĩa thuộc tính; không chọn giá trị không bị coi là loại hết.
- [ ] Ảnh, nhãn, giá và đường mở chi tiết của đại diện đều thuộc tập lựa chọn đạt.
- [ ] Bộ kiểm thử phân biệt tồn vật lý, lượng được bán, đặt trước, ngừng bán và dữ liệu chưa xác định.
- [ ] Đổi địa chỉ, số lượng, hạn nhận hoặc phương thức giao làm mới đúng điều kiện phụ thuộc, không giữ cam kết giao cũ.
- [ ] Tổng thẻ, thứ tự và số đếm theo nhóm có cùng ngữ cảnh; kiểm thử sản phẩm trùng giữa nhiều giá trị màu.
- [ ] Danh sách rỗng giữ chip; gợi ý nới điều kiện chỉ áp dụng sau lựa chọn của khách.
- [ ] Phản hồi cũ không ghi đè lượt lọc mới; trạng thái đang sửa và đã áp dụng có hành vi rõ ràng.
- [ ] Ca chiếc cuối và yêu cầu gửi lại chứng minh không giữ, tạo đơn hoặc thu trùng; mã tìm không thay khóa giao dịch.
- [ ] Ca hoàn từng phần đối chiếu phân bổ gốc, lượng và hoàn lũy kế; không nói đã hoàn trước kết quả thành công.

## Kết luận

Bộ lọc tốt phải chứng minh được vì sao từng thẻ trong danh sách đáp ứng đúng điều kiện khách chọn, bằng một lựa chọn bán tương thích từ biến thể, giá đến phương án giao và tình trạng hàng. Số đếm, sắp xếp, biến thể đại diện và thông báo rỗng đều phải dùng cùng hợp đồng đó. Khi khách đi từ khám phá sang đặt hàng, hệ thống cần kiểm tra lại và bảo vệ cam kết tồn, tiền, quyền ưu đãi; khi hoàn một phần, dùng giao dịch gốc của dòng và lượng đã chấp thuận, không dùng trạng thái của danh sách hiện tại.

## Tài liệu tham khảo

Các nguồn dưới đây giúp đối chiếu khái niệm và khả năng hệ thống; hợp đồng bộ lọc, số đếm và chính sách mẫu trong bài là quyết định thiết kế cần được doanh nghiệp xác nhận, không phải mặc định chung của Shopify.

1. [Shopify Help Center — Adding filters with Shopify Search & Discovery](https://help.shopify.com/en/manual/online-store/storefront-search/search-and-discovery-filters). Tra cứu bộ lọc chuẩn, nguồn thuộc tính và các giới hạn của bộ lọc trên cửa hàng.
2. [Shopify Developers — Filter products in a collection with the Storefront API](https://shopify.dev/docs/storefronts/headless/building-with-the-storefront-api/products-collections/filter-products). Đối chiếu cách diễn đạt và kết hợp lọc theo giá, tùy chọn biến thể và khả dụng trong một nền tảng cụ thể.
3. [Shopify Developers — ProductVariant, Storefront API](https://shopify.dev/docs/api/storefront/latest/objects/ProductVariant). Tra cứu cấp dữ liệu biến thể, giá và khả dụng; không đồng nhất một cờ được bán với giao được theo mọi phương thức.
4. [Shopify Help Center — Fulfillment time and delivery dates](https://help.shopify.com/en/manual/fulfillment/setup/delivery-expectations). Tra cứu sự khác nhau giữa thời gian xử lý và ngày giao dự kiến khi định nghĩa điều kiện nhận hàng.
