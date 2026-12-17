# Xử lý sản phẩm hết hàng, ngừng bán và không giao được đến khách

> **Trọng tâm:** Đặc tả cách tìm kiếm và giỏ hàng phản hồi khi một đề xuất hết lượng, ngừng nhận mới hoặc không có phương án giao cho khách. **Nguyên tắc cốt lõi:** Tách nguyên nhân, phạm vi và mức chắc chắn của kết quả; chỉ cam kết ở điểm chấp nhận, còn tiền và quyền lợi sau mua phải bám từng dòng đã nhận.

## Mục tiêu học tập

- Phân biệt hết lượng, ngừng nhận mới, không có phương án giao và chưa đủ bằng chứng để kết luận.
- Thiết kế tập kết quả, nhãn, số đếm và hành động cho đúng SKU, nhà bán, số lượng và nơi nhận.
- Kiểm chứng dữ liệu tìm cũ không vượt quyền nhận đơn, không nhận quá chiếc cuối và không nhân đôi giao dịch khi gửi lại.
- Tính lại tiền của giỏ chưa được nhận khi bỏ dòng lỗi; đối chiếu khoản hoàn từng phần với phân bổ lịch sử của đơn đã mua.
- Viết tiêu chí nghiệm thu phân biệt ngừng bán mới với chặn thực hiện, đồng thời bảo vệ thông tin không được công bố.

Một kết quả tìm kiếm không chỉ trả lời “có mặt hàng giống nhu cầu hay không”. Nó còn tạo kỳ vọng rằng khách có thể chọn đúng biến thể, mua đúng số lượng và nhận hàng tại nơi mong muốn. Nếu sản phẩm hết hàng vẫn hiện như sẵn mua, khách mất thời gian ở bước đặt đơn. Nếu hàng không giao được đến địa chỉ lại bị gọi là hết hàng, khách có thể chờ bổ sung tồn trong khi nguyên nhân thật là vùng phục vụ. Nếu hàng ngừng bán bị xóa khỏi mọi nơi, khách đã mua trước đó có thể không còn đường xem thông tin hoặc yêu cầu hỗ trợ.

Bài học tập trung vào cách đặc tả kết quả tìm kiếm, thông điệp và hành động tiếp theo cho ba nhóm tình huống này. Đơn vị phân tích là **đề xuất bán của một nhà bán cho một biến thể**, đặt trong ngữ cảnh khách, số lượng và nơi nhận. Khi chuyển sang giỏ hoặc đặt hàng, quyết định phải đi xuống từng dòng và từng phần số lượng; nhãn trên thẻ tìm kiếm không thay thế kiểm tra tại điểm cam kết.

## 1. Phân biệt ba nguyên nhân trước khi quyết định hiển thị

### 1.1. Hết hàng là thiếu lượng có thể bán trong một phạm vi

“Hết hàng” có thể có nghĩa rất khác nhau: biến thể màu đen cỡ L hết trong khi cỡ M còn; kho phục vụ địa chỉ hiện tại hết trong khi kho khác còn; lượng còn đủ mua một nhưng không đủ mua ba; tồn vật lý còn nhưng toàn bộ đã được giữ cho những yêu cầu hợp lệ khác.

Vì vậy, quy tắc phải nêu đối tượng, lượng yêu cầu và phạm vi đáp ứng. Không kết luận cả sản phẩm hết hàng chỉ vì biến thể mặc định không còn. Cũng không kết luận có hàng bằng cách cộng kho không thể giao cho khách.

### 1.2. Ngừng bán là mất quyền nhận giao dịch mới theo một quyết định

Sản phẩm có thể còn hàng nhưng cửa hàng hoặc nhà bán đã ngừng nhận đơn mới. Quyết định có thể tạm thời hoặc dài hạn, áp dụng cho toàn sản phẩm, một biến thể, một đề xuất bán, một kênh hay một phạm vi khác. Không có thông tin mở lại được xác nhận thì không gắn lời hứa “sắp có hàng”.

Cần tách ít nhất hai hiệu lực: **chặn đơn mới** và **chặn thực hiện cam kết đã nhận**. Ngừng nhận đơn mới không tự hủy các đơn đã chấp nhận. Nếu có quyết định chặn giao cho một phần hàng, đó là đầu vào riêng để xử lý các dòng đã mua, không được suy từ nhãn tìm kiếm.

### 1.3. Không giao được là không có phương án phục vụ hợp lệ cho nhu cầu nhận

Một biến thể còn lượng có thể bán và vẫn mở bán nhưng không thể giao đến địa chỉ, theo phương thức hoặc trong điều kiện khách yêu cầu. Nguyên nhân có thể là khu vực chưa phục vụ, kiện vượt khả năng tuyến đang chọn, nhà bán không có điểm xuất phù hợp hoặc một dòng không thể đi cùng phương án giao đã chọn.

Không giao được đến địa chỉ A không đồng nghĩa sản phẩm không thể mua ở mọi nơi. Ngược lại, thấy địa chỉ thuộc vùng phục vụ tổng quát chưa đủ kết luận mọi SKU trong vùng đều giao được. Đánh giá phải bám vào hàng, nhà bán và phương án đáp ứng thật.

| Khía cạnh | Hết hàng trong ngữ cảnh | Ngừng nhận đơn mới | Không giao được theo phương án hiện tại |
|---|---|---|---|
| Câu hỏi quyết định | Có đủ lượng được phép bán và có thể đáp ứng không? | Đề xuất bán còn quyền nhận đơn mới không? | Có phương án xuất và giao hợp lệ cho hàng, lượng và nơi nhận không? |
| Có thể còn tồn vật lý? | Có, nhưng bị giữ hoặc không khả dụng | Có | Có |
| Đổi số lượng có thể giúp? | Có, nếu lượng nhỏ hơn còn đáp ứng được | Không vượt được lệnh ngừng | Có thể, nếu phương án mới thật sự đáp ứng được |
| Đổi địa chỉ có thể giúp? | Có thể đổi được nguồn phục vụ | Chỉ khi lệnh chặn không áp dụng ở ngữ cảnh mới; phải kiểm lại | Có, nhưng cần khách chọn địa chỉ thật và xác nhận |
| Chờ bổ sung tồn có chắc giải quyết? | Không chắc; không hứa ngày nếu chưa có cơ sở | Không | Không |
| Có tự hủy đơn cũ? | Không | Không | Không |

Một đề xuất có thể đồng thời vướng nhiều nguyên nhân. Hệ thống cần giữ đủ kết quả đánh giá để thực thi, nhưng chỉ công bố lý do mà khách được biết. Thứ tự trình bày không làm thay đổi các chặn bắt buộc.

## 2. Xác định đơn vị và ngữ cảnh của kết quả

### 2.1. Sản phẩm, biến thể, nhà bán và phương án giao không thay thế nhau

Giả sử sản phẩm “Áo mưa Mây” có biến thể xanh M và đen L, do hai nhà bán cung cấp. Một thẻ tổng hợp không được dùng giá xanh M của nhà bán S1, tồn đen L của S2 và khả năng giao của một nguồn khác để tạo thành một lời chào bán không tồn tại.

Bằng chứng phù hợp phải tồn tại trên một tổ hợp thật: sản phẩm, SKU, nhà bán, lượng, nguồn đáp ứng và phương án giao. Nếu được phép chia nhiều nguồn hoặc nhiều kiện, phải có một phương án thực hiện hợp lệ, với phí và thời gian được giải thích. Không cộng các con số rời nhau rồi hứa một gói giao duy nhất.

| Cấp dữ liệu | Nội dung cần gắn đúng cấp | Lỗi khi dùng sai cấp |
|---|---|---|
| Sản phẩm | Tên chung, mô tả, tập biến thể | Gọi cả sản phẩm hết hàng khi chỉ một cỡ hết |
| Biến thể/SKU | Cỡ, màu, cấu hình, quy cách | Mở nhầm biến thể khác với tiêu chí tìm |
| Đề xuất bán | Nhà bán, quyền mở bán, giá và chính sách áp dụng | Lấy quyền mua của nhà bán này để bán hàng nhà bán khác |
| Nguồn đáp ứng | Lượng có thể cấp, vùng/phương án phục vụ | Dùng tồn của kho không giao được cho địa chỉ |
| Dòng giỏ | SKU, nhà bán, lượng, lựa chọn giao và giá đề nghị | Sửa lượng hoặc đổi nhà bán mà không xét lại tổng tiền |
| Dòng đơn đã nhận | Lượng đã cam kết, phân bổ tiền, giữ hàng và trạng thái thực hiện | Tính lại quyền lợi bằng dữ liệu tìm kiếm hiện hành |

### 2.2. Ngữ cảnh chưa đủ phải được biểu diễn là chưa xác định

Chưa có địa chỉ không đồng nghĩa giao được toàn quốc, cũng không đồng nghĩa không giao được. Chưa biết số lượng thì kết quả có thể kiểm tra cho lượng mặc định một và phải nói rõ giới hạn đó. Có thông tin tỉnh nhưng chưa có khu vực cần thiết thì chỉ được kết luận ở độ chính xác đã kiểm chứng.

Với một giao diện cần hiển thị sản phẩm trước khi có địa chỉ, chính sách mẫu có thể là: cho khám phá các đề xuất công khai đang mở bán, hiển thị “Chọn nơi nhận để kiểm tra”, không gắn bộ lọc “Giao được đến tôi” như đã đáp ứng. Sau khi khách chọn nơi nhận, tính lại tập kết quả và các nhãn phụ thuộc địa chỉ.

Không tự dùng địa chỉ cũ làm cam kết hiện tại mà không cho khách nhận biết. Không hiển thị đầy đủ dữ liệu địa chỉ cá nhân trên thẻ tìm kiếm; chỉ cần nhãn vùng đủ giúp khách hiểu ngữ cảnh đang áp dụng.

### 2.3. Giá trị chưa xác định khác với đánh giá thất bại

Có thể đã có địa chỉ nhưng chưa lấy được kết quả phục vụ; có thể nguồn tồn đang không phản hồi. Đây là tình trạng “chưa xác nhận được”, không phải dữ kiện chứng minh hết hàng hoặc bị cấm giao. Chính sách phải nêu khi nào giữ thẻ ở chế độ khám phá, khi nào tạm không cho tiếp tục và cách khách thử lại.

Không dùng kết quả cũ đã hết hiệu lực để hiển thị chắc chắn. Nếu cho thấy ước tính cũ, cần nêu đây là thông tin cần kiểm tra lại và không cho nó vượt bước kiểm tra có thẩm quyền khi đặt đơn.

## 3. Tách quyền công bố, quyền nhận đơn và khả năng đáp ứng

Ba câu hỏi nên được trả lời riêng trước khi chọn cách hiển thị:

1. Đề xuất này có được phép công bố cho người dùng, kênh và ngữ cảnh hiện tại không?
2. Nếu được công bố, nó còn quyền nhận giao dịch mới không?
3. Nếu được nhận giao dịch mới, có đáp ứng được hàng, lượng và phương án nhận không?

Một sản phẩm chỉ dành cho nhóm được cấp quyền không được xuất hiện ở gợi ý, số đếm hoặc bộ lọc của khách ngoài nhóm chỉ vì hệ thống định “hiển thị nhưng vô hiệu hóa nút Mua”. Ngược lại, hàng công khai đã ngừng bán có thể được giữ lại dưới dạng trang thông tin nếu chính sách cho phép, nhưng không được biến thành lời mời đặt đơn mới.

### 3.1. Không dùng một trạng thái phẳng cho mọi mục đích

Thay vì duy nhất một cờ `available`, hồ sơ quyết định nghiệp vụ có thể gồm các nhóm sau. Các nhãn là khái niệm minh họa để các bên thống nhất ý nghĩa, không bắt buộc một thiết kế phần mềm cụ thể.

| Nhóm kết quả | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Quyền công bố | được công bố / không được công bố | Có được đưa vào những bề mặt khám phá công khai không |
| Quyền nhận mới | cho phép / tạm ngừng / đã kết thúc | Có được chấp nhận một giao dịch mới cho đề xuất này không |
| Khả năng cấp lượng | đủ / thiếu / chưa xác nhận | Xét theo lượng yêu cầu và nguồn thực sự có thể dùng |
| Khả năng giao | có phương án / không có / thiếu ngữ cảnh / chưa xác nhận | Kết quả cho hàng, lượng, địa chỉ và phương thức cụ thể |
| Hành động khách | chọn biến thể / sửa lượng / chọn nơi nhận / chọn thay thế / xem thông tin | Việc có ích, không hứa chắc mua được sau khi làm |
| Dấu vết | mã quyết định, thời điểm, phạm vi và phiên bản ngữ cảnh | Giải thích vì sao thẻ được hiển thị hoặc bị loại |

Nếu không được công bố, dừng công bố các chi tiết bị hạn chế. Nếu chỉ ngừng bán nhưng được công bố, có thể giải thích việc không nhận đơn mới mà không tiết lộ nguyên nhân nội bộ không được phép đưa ra.

### 3.2. Kết quả tìm, trang chi tiết và lịch sử mua có thể có mục đích khác nhau

Theo chính sách mẫu, tìm kiếm mua sắm mặc định chỉ ưu tiên hàng còn khả năng giao dịch; một chế độ “Xem cả hàng chưa mua được” có thể hiển thị một số đề xuất công khai bị hết hàng hoặc ngừng bán. Trang chi tiết thông tin có thể giữ đặc tính của hàng cũ. Lịch sử mua phải tiếp tục chỉ tới dòng đã mua và đường hỗ trợ được phép.

Đây không phải ba bản sự thật mâu thuẫn. Chúng có cùng quyết định nền nhưng khác mục đích trình bày. Cần định nghĩa rõ bề mặt nào cho khám phá, bề mặt nào cho mua mới và bề mặt nào cho tra cứu giao dịch đã có.

## 4. Chính sách với sản phẩm hết hàng

### 4.1. Đặt nghĩa chính xác cho “còn hàng”

Trong một ví dụ đơn giản, nguồn đáp ứng báo lượng có thể nhận mới sau khi đã loại hàng không được bán và trừ các cam kết/giữ chỗ có hiệu lực. Nếu giá trị báo là hai thì dòng tìm kiếm không trừ hai lần lượng đã giữ. Nếu nguồn chỉ báo tồn vật lý, bài toán phải xác định thêm lượng không khả dụng và cam kết; không tự coi tồn vật lý là lượng bán được.

Với nhiều nguồn, quy tắc phải chỉ rõ có được chia hàng không, mỗi phần có giao được không, đơn vị/quy cách có cho chia không và phí có đổi không. Nếu khách cần ba, kho A có hai và kho B có hai nhưng B không phục vụ địa chỉ, không được hiển thị đủ ba chỉ bằng phép cộng bốn.

### 4.2. Hết một biến thể, thiếu số lượng và hết toàn bộ là ba cách trình bày

- **Biến thể đang chọn hết:** giữ rõ lựa chọn cũ, báo biến thể đó chưa mua được; chỉ gợi ý biến thể khác nếu khác biệt được nêu rõ. Không tự chuyển cỡ L sang M.
- **Không đủ lượng yêu cầu:** thông báo chỉ đáp ứng được lượng nào nếu được phép công bố; đề nghị giảm lượng, không âm thầm sửa. Lượng mới vẫn phải qua kiểm tra tại bước tiếp theo.
- **Không có đề xuất phù hợp còn lượng:** tùy mục đích tìm, loại khỏi kết quả mua được hoặc hiển thị có nhãn hết hàng. Không dùng một đề xuất sai tiêu chí để giữ nút Mua sáng.

Nếu có nhận đặt trước, đó phải là một hình thức bán đã được bật rõ ràng, có điều kiện riêng về tiền, lượng và thời gian. Không tự coi “hết hàng” là được nhận đơn chờ. Trong các ví dụ của bài này, **không nhận đặt trước và không nhận vượt lượng có thể bán**.

### 4.3. Đăng ký nhận tin khác với giữ hàng

Một hành động nhận thông báo khi có hàng, nếu có trong sản phẩm, không làm phát sinh giữ tồn, đơn, thu tiền hay ưu tiên mua trừ khi chính sách nói rõ. Không nói “đã giữ chỗ cho bạn” khi chỉ ghi nguyện vọng.

Khi lượng mới xuất hiện, quyền mua vẫn được kiểm tra theo ngữ cảnh lúc giao dịch. Không lấy sự tồn tại của đăng ký nhận tin làm bằng chứng sản phẩm đã mở bán hoặc đã phục vụ địa chỉ hiện tại.

## 5. Chính sách với hàng ngừng bán

### 5.1. Định nghĩa phạm vi và hiệu lực của quyết định

Một quyết định ngừng bán tối thiểu phải trả lời: áp dụng cho sản phẩm/biến thể/đề xuất nào; trên kênh hoặc nhóm khách nào; bắt đầu có hiệu lực khi nào hoặc ở thứ tự quyết định nào; chặn công bố, chặn nhận đơn mới hay chặn cả một hành động thực hiện; ai có quyền đóng quyết định và điều kiện mở lại là gì.

Không dùng thao tác xóa khỏi chỉ mục tìm kiếm để thay cho chặn nhận đơn. Chỉ mục có thể cập nhật sau, giỏ có thể đã lưu từ trước và khách có thể đi thẳng bằng đường dẫn. Chặn phải được kiểm tra ở nơi chấp nhận cam kết mới, không phụ thuộc việc khách đi từ màn hình nào.

### 5.2. Không gắn hàng ngừng bán với lời hứa không có căn cứ

Với ngừng tạm thời, có thể hiển thị “Tạm ngừng nhận đơn” nếu được công bố. Chỉ nêu ngày mở lại khi có dữ liệu được phép sử dụng và có quy tắc xử lý nếu ngày đó thay đổi. Với đã kết thúc, dùng thông điệp rõ rằng đề xuất hiện không nhận đơn mới; gợi ý thay thế phải có danh tính và khác biệt riêng.

Nếu chỉ nhà bán S1 ngừng, không nói sản phẩm của mọi nhà bán ngừng. Có thể gợi ý S2 nhưng đó là một đề xuất khác: giá, phí, điều kiện đổi trả hoặc quyền dùng ưu đãi có thể khác. Khách cần chọn và xác nhận điều kiện mới; không đổi nhà bán âm thầm trên dòng cũ.

### 5.3. Giỏ và đơn cũ phải được xử lý theo mức cam kết

Giỏ lưu trước khi ngừng bán chưa phải bằng chứng cửa hàng đã chấp nhận đơn. Khi khách quay lại, dòng có thể giữ lại để khách hiểu món hàng bị ảnh hưởng nhưng không được tiếp tục đặt mới bằng trạng thái cũ.

Đơn đã được chấp nhận trước hiệu lực chặn nhận mới cần được xem theo cam kết đã lưu. Nếu vẫn được tiếp tục thực hiện thì không hủy chỉ vì kết quả tìm kiếm hiện đã vô hiệu hóa Mua. Nếu phát sinh chặn giao có phạm vi áp dụng cho dòng đó, phải xử lý riêng lượng, tiền đã thu, giữ hàng và các phần còn tiếp tục.

Mở bán lại không tự hồi sinh đơn đã hủy, tự giữ lại tồn, tự thu tiền hoặc tự gửi đơn cho một giỏ cũ. Nó chỉ thay đổi khả năng của những yêu cầu mới được đánh giá lại theo chính sách hiện hành.

## 6. Chính sách với hàng không giao được đến khách

### 6.1. Kiểm tra trên một phương án thật

Đầu vào có thể gồm vùng nhận cần thiết, SKU, nhà bán, số lượng, quy cách, nguồn xuất, phương thức nhận và yêu cầu thời hạn. Kết quả phải chỉ rõ là không phục vụ địa chỉ, không có tuyến/phương thức hợp lệ cho hàng đó, không đủ nguồn phục vụ hay chưa có đủ dữ liệu.

Ví dụ, cùng một nhà bán giao phụ kiện nhỏ đến khu vực X nhưng không có phương án giao một kiện lớn đến X. Không được dùng kết quả phục vụ của phụ kiện nhỏ để gắn nhãn kiện lớn giao được. Nếu khách chọn nhận tại điểm lấy hàng khác, đó là phương án mới cần kiểm tra điểm, lượng, giờ phục vụ và tiền liên quan theo dữ liệu cửa hàng.

### 6.2. Đổi địa chỉ, đổi phương thức và giao tách cần có sự lựa chọn

Có thể đưa ba loại hành động phù hợp: kiểm tra một địa chỉ khác do khách chọn; kiểm tra phương thức nhận khác đang thực sự cung cấp; chọn một đề xuất thay thế. Không mặc định giao sang địa chỉ khác hoặc chuyển từ giao tận nơi sang tự nhận.

Nếu giỏ nhiều dòng, không phải mọi dòng đều chia sẻ cùng kết luận. Dòng A không giao được không tự làm dòng B không giao được. Tuy nhiên, nếu chính sách giỏ bắt buộc mua nguyên bộ hoặc có một điều kiện dùng chung, cần nói rõ ảnh hưởng đến cả nhóm. Không tự tách một bộ không được tách thành đơn độc lập.

Chia giao nhiều kiện có thể đổi phí, thời điểm nhận và ưu đãi. Phương án mới cần tổng thanh toán mới cho khách xác nhận. Một đề xuất “có thể chia giao” chưa phải đã tạo cam kết giao cho các kiện.

### 6.3. Không đánh tráo không giao được với giao chậm hơn mong muốn

Nếu tuyến vẫn có nhưng không đạt mốc nhận khách yêu cầu, cần nói đúng: không có phương án đáp ứng mốc đó, hoặc phương án hiện tại chỉ có ước tính muộn hơn. Không nói không giao được tuyệt đối khi có phương án khác, cũng không âm thầm bỏ mốc thời gian bắt buộc của khách để làm đầy kết quả.

Với ngày giao chỉ là ước tính, nhãn phải thể hiện đúng mức chắc chắn. Không đổi thành “bảo đảm giao” chỉ vì muốn sản phẩm vượt bộ lọc.

## 7. Quy tắc trả kết quả, bộ lọc, số đếm và gợi ý

Một chính sách rõ ràng cần chỉ ra cả tập dữ liệu được xét, tập được trả về và cách trình bày. Ví dụ dưới đây là chính sách học tập của một cửa hàng giả định, không phải yêu cầu mọi nền tảng phải có cùng giao diện.

| Tình trạng sau kiểm tra quyền công bố | Chế độ mua sắm có địa chỉ và lượng | Chế độ mở rộng/tra cứu nếu được phép | Thông điệp và hành động |
|---|---|---|---|
| Mở bán, đủ lượng, có phương án phục vụ | Được đưa vào tập mua được | Có thể xem thông tin | Mở đúng biến thể/đề xuất; kiểm lại khi đặt |
| Đang mở bán nhưng thiếu lượng cho nhu cầu | Không được coi là đáp ứng đủ | Có thể hiển thị nhãn giới hạn hoặc hết hàng | Đề nghị sửa lượng hoặc xem thay thế; không tự sửa |
| Ngừng nhận mới, được công bố thông tin | Không vào tập mua được | Có thể trả về ở nhóm thông tin riêng | Nêu ngừng nhận mới; không cho tạo đơn từ dữ liệu cũ |
| Còn lượng nhưng không có phương án giao hiện tại | Không vào tập giao được đến nơi đã chọn | Có thể trả về nếu khách chọn xem ngoài vùng | Nêu không phục vụ phương án hiện tại; cho kiểm tra lựa chọn khác |
| Thiếu địa chỉ hoặc chưa kiểm tra được | Không được gắn nhãn đã giao được | Có thể cho khám phá với trạng thái chưa xác định | Chọn nơi nhận hoặc thử kiểm tra lại |
| Không được phép công bố | Không trả về | Không trả về công khai | Không tiết lộ qua gợi ý, số đếm hay lý do nội bộ |

### 7.1. Số đếm phải cùng nghĩa với kết quả

Nếu trang ghi “7 sản phẩm giao được đến khu vực đã chọn” thì số bảy phải đếm các sản phẩm có ít nhất một đề xuất thật thỏa tiêu chí đang áp dụng. Không tính hàng ở nhóm chưa xác định hoặc ngừng bán vào số này. Nếu đếm sản phẩm thay vì đề xuất/SKU, phải nhất quán giữa số đếm, phân trang và nội dung thẻ.

Bộ lọc “Còn hàng”, “Giao được đến tôi” hoặc “Nhận trước ngày…” không được âm thầm đổi nghĩa khi kết quả ít. Khi khách chọn hai điều kiện cùng lúc, cần có bằng chứng chúng cùng đúng trên một đề xuất/phương án, không phải mỗi điều kiện đúng ở một SKU khác nhau.

### 7.2. Gợi ý thay thế phải giữ khác biệt và xin thay đổi điều kiện

Nếu không có kết quả phù hợp, giữ bộ tiêu chí và giải thích phần gây loại bỏ ở mức được phép. Các hướng nới như đổi màu, giảm lượng, đổi nhà bán hoặc đổi nơi nhận cần được trình bày tách khỏi kết quả đã đáp ứng.

Một gợi ý không được mang nhãn “phù hợp hoàn toàn” khi khác điều kiện bắt buộc. Giá gợi ý phải thuộc đúng đề xuất gợi ý; không giữ giá hoặc mã giảm của món đã hết rồi gắn vào món khác. Nếu khách chọn thay thế trong giỏ, đánh giá lại giá, ưu đãi và phương án giao trước khi xác nhận.

### 7.3. Đồng thời nhiều lý do: trình bày có ưu tiên, thực thi đủ mọi chặn

Có thể chọn ngừng nhận mới làm lý do chính thay vì báo hết hàng, vì bổ sung tồn chưa làm đề xuất mua lại được. Nhưng nếu còn một chặn khác sau khi mở bán lại, phải tiếp tục bảo vệ chặn đó. Sửa thông điệp không phải sửa quyền mua.

Không công bố các chi tiết hạn chế như số lượng dự phòng nội bộ, lệnh kiểm soát của nhà bán hoặc dữ liệu của khách khác. Hành động gợi ý cũng không được làm lộ nguyên nhân bị hạn chế qua việc thử nhiều giá trị và trả thông điệp quá chi tiết.

## 8. Từ dữ liệu tìm kiếm cũ đến giỏ và điểm chấp nhận đơn

### 8.1. Mỗi lần đổi ngữ cảnh có thể làm thay đổi kết luận

Địa chỉ, số lượng, biến thể, nhà bán, phương thức nhận hoặc quyền của khách đổi thì phần quyết định liên quan phải được xét lại. Khi mở một kết quả cũ, có thể giữ thông tin để giải thích nhưng không được coi nhãn đã lưu là một quyền được mua vĩnh viễn.

Khách thêm dòng vào giỏ không mặc nhiên đã được giữ hàng, trừ khi cửa hàng đã quy định bước đó thực sự tạo giữ và có hạn giữ rõ. Trong ví dụ của bài này, **giỏ không giữ hàng; giữ hàng chỉ được chấp nhận ở bước nhận đơn**. Điều này phải được giải thích trên giao diện nếu khách dễ hiểu ngược.

### 8.2. Các điểm cần kết quả có thẩm quyền

| Điểm trong hành trình | Việc kiểm tra | Khi kết quả khác trước |
|---|---|---|
| Trả kết quả tìm kiếm | Quyền công bố; khả năng theo tiêu chí và ngữ cảnh đang có | Trả đúng nhóm và nhãn, không tạo giữ tồn |
| Mở chi tiết/chọn SKU | Đúng đề xuất; quyền bán và ngữ cảnh liên quan | Giải thích biến thể hoặc phương án không còn phù hợp |
| Thêm/sửa dòng giỏ | SKU, lượng, khả năng phục vụ và điều kiện tiền | Giữ dấu dòng lỗi để khách quyết định; không âm thầm thay |
| Chốt phương án thanh toán | Tập dòng được mua, tổng tiền, ưu đãi và giao | Có thay đổi cần khách biết/xác nhận thì trình bày lại |
| Chấp nhận đơn và lượng giữ | Quyền nhận mới, lượng có thể cấp và phương án hợp lệ | Không nhận vượt; trả kết quả từng dòng theo chính sách nguyên đơn hoặc mua phần còn lại |
| Thực hiện đơn đã nhận | Cam kết đã lưu và các quyết định mới thực sự tác động đến giao | Xử lý ngoại lệ, không dùng trạng thái tìm kiếm để hủy tự động |

```mermaid
flowchart TD
    A["Truy vấn cùng tiêu chí, lượng và nơi nhận"] --> B{"Được công bố cho ngữ cảnh này?"}
    B -->|"Không"| C["Không trả thông tin công khai"]
    B -->|"Có"| D{"Còn quyền nhận đơn mới?"}
    D -->|"Không"| E["Nhóm thông tin ngừng bán nếu được phép"]
    D -->|"Có"| F{"Đủ ngữ cảnh và kết quả kiểm tra?"}
    F -->|"Chưa"| G["Chưa xác nhận; yêu cầu chọn nơi nhận hoặc thử lại"]
    F -->|"Đủ"| H{"Có phương án cấp lượng và giao hợp lệ?"}
    H -->|"Không"| I["Loại khỏi tập đáp ứng; nêu lý do được phép và lựa chọn"]
    H -->|"Có"| J["Trả đúng đề xuất; chưa tạo giữ hàng"]
    J --> K["Khách chọn và xác nhận giỏ, tiền, phương án giao"]
    K --> L{"Điểm chấp nhận còn cho phép và giữ đủ?"}
    L -->|"Không"| M["Không thu mới; báo thay đổi và xin lựa chọn lại"]
    L -->|"Có"| N["Nhận đơn, lưu cam kết và kết quả theo mã yêu cầu"]
    N --> O["Gửi lại cùng mã và nội dung trả kết quả cũ"]
    N --> P["Ngoại lệ sau mua xử lý theo từng dòng đã cam kết"]
```

Sơ đồ minh họa đường chấp nhận trong đó cửa hàng chỉ khởi tạo thu tiền sau khi nhận được lượng giữ hợp lệ. Nếu một phương thức thực tế có tiền đến ngoài thứ tự mong muốn, vẫn phải đối soát tiền đã thu và xử lý nghĩa vụ tương ứng; không biến tiền đến muộn thành quyền bán hàng đang bị chặn.

### 8.3. Chiếc cuối và yêu cầu gửi lại là hai bài toán khác nhau

Hai khách cùng nhìn thấy một sản phẩm còn một không phải lỗi nếu thông tin tìm được kiểm tra ở hai thời điểm trước khi người thắng giữ. Tiêu chí cần bảo vệ là chỉ tối đa một lượng được chấp nhận cho chiếc đó, người không được nhận không bị thu tiền mới và có thông điệp phù hợp.

Gửi lại một yêu cầu sau mất kết nối không phải một đơn mới. Cùng mã và cùng nội dung phải trả về kết quả đã ghi mà không tạo thêm đơn, giữ hoặc khoản thu. Cùng mã nhưng khác SKU, lượng, nhà bán, địa chỉ hay tổng cần xác nhận phải được nhận diện là xung đột, không diễn giải như lần gửi lại hợp lệ.

Giải phóng một lượng giữ hoặc hoàn tiền cũng phải chịu kiểm soát lặp riêng. Không dùng việc tìm kiếm đã cập nhật tồn làm bằng chứng rằng giữ hàng của đơn đã được giải phóng đúng một lần.

## 9. Sản phẩm mẫu: kết quả tìm, giỏ nhiều dòng và hoàn một phần

### 9.1. Dữ kiện và chính sách của cửa hàng mẫu

Khách K chọn khu vực X, lượng ban đầu một cho mỗi đề xuất, các tiêu chí màu/cỡ được kiểm trên cùng SKU. Các đề xuất dưới đây đều được phép công bố thông tin. Cửa hàng không nhận đặt trước; giỏ không giữ hàng; điểm chấp nhận đơn tạo giữ có hạn và ngăn nhận vượt lượng. Các con số “có thể cấp” đã loại phần không được bán và trừ các cam kết cũ, nên không trừ lại chúng khi tính ví dụ.

| Mã đề xuất | Hàng và biến thể | Giá tiền hàng | Quyền nhận mới | Lượng có thể cấp theo nguồn | Phục vụ khu vực X |
|---|---|---:|---|---|---|
| A | Áo mưa xanh M, nhà bán S1 | 300.000đ/chiếc | Cho phép | Một chiếc tại nguồn giao X | Có phương án cho một chiếc |
| B | Áo mưa đen L, nhà bán S1 | 300.000đ/chiếc | Cho phép | Không còn lượng tại mọi nguồn dùng được | Chưa đủ hàng để tạo phương án đáp ứng |
| C | Áo mưa xanh M đời cũ, nhà bán S1 | 280.000đ/chiếc | Đã ngừng | Hai chiếc còn ở kho | Có tuyến nhưng không vượt quyền ngừng nhận mới |
| D | Bộ thùng lớn, nhà bán S2 | 400.000đ/bộ | Cho phép | Ba bộ tại nguồn Y | Không có phương án giao loại kiện này đến X |
| E | Túi chống nước, nhà bán S1 | 200.000đ/chiếc | Cho phép | Đủ lượng tại nguồn giao X | Có phương án |

Chế độ mặc định của khách là “Mua được và giao đến X”. Do vậy, A và E thuộc tập đáp ứng theo lượng một. B không được coi là có thể mua vì không còn lượng. C không được nhận mới dù còn hai chiếc. D không đáp ứng giao X dù còn ba bộ. Nếu khách chọn chế độ xem rộng, B/C/D có nhãn riêng, không trộn vào số đếm hàng đáp ứng.

Nếu truy vấn bắt buộc đen L, không được trả A như kết quả đúng hoàn toàn. A chỉ có thể xuất hiện ở gợi ý đổi màu/cỡ, có khác biệt rõ và không tự thay B trong giỏ.

### 9.2. Hai khách tranh A và cách xử lý kết quả tìm cũ

K và khách Q cùng thấy A còn mua được. K gửi yêu cầu R1 với một A và hai E; Q gửi yêu cầu riêng cho một A. Tại điểm chấp nhận, K thắng giữ một A; Q không còn lượng đáp ứng. K có đúng một đơn O1 và một lượng giữ A. Q nhận kết quả không thể nhận A, không có khoản thu mới theo chính sách mẫu.

K gửi lại R1 vì chưa thấy phản hồi. Cùng nội dung, hệ thống trả lại O1; không giữ A lần nữa và không tạo O2. Nếu K gửi R1 nhưng tăng A thành hai, kết quả là xung đột nội dung; không mượn kết quả cũ để nhận phần tăng. Nếu một yêu cầu khác muốn mua A sau đó, phải kiểm tra tình trạng hiện hành.

Sau khi lượng giữ A được tạo cho O1, nguồn tìm kiếm có thể cập nhật sau. Một khách khác mở thẻ cũ không được phép vượt kiểm tra chấp nhận chỉ vì thẻ còn ghi có hàng. Điều cần ghi nhận là thời điểm đánh giá và kết quả thực tế ở từng điểm, không phải yêu cầu mọi màn hình cùng đổi trong một khoảnh khắc giả định.

### 9.3. Tiền của O1: phân bổ một lần và lưu theo dòng

Chính sách của ca: O1 gồm một A và hai E, không có phí giao hoặc thuế tách riêng. Mã giảm 70.000đ áp dụng khi tiền hàng từ 700.000đ, phân bổ theo giá trị tiền hàng. Khi khách trả một phần sau mua, phần giữ lại không bị truy thu ưu đãi đã nhận. Không có thay đổi giá hoặc ưu đãi khác trước lúc K xác nhận tổng.

| Dòng | Lượng | Tiền hàng trước giảm | Giảm giá phân bổ | Thực trả dòng | Thực trả một đơn vị |
|---|---:|---:|---:|---:|---:|
| A | 1 | 300.000đ | 30.000đ | 270.000đ | 270.000đ |
| E | 2 | 400.000đ | 40.000đ | 360.000đ | 180.000đ |
| Tổng | 3 | 700.000đ | 70.000đ | 630.000đ | Không dùng đơn giá bình quân toàn đơn |

K xác nhận và thanh toán thành công 630.000đ cho O1. Dữ kiện tiền và phân bổ được lưu gắn với các dòng đã nhận, không chỉ lưu một tổng tiền không giải thích được.

### 9.4. Ngừng nhận mới sau mua không tự hủy O1

Sau thanh toán, cửa hàng ngừng nhận đơn mới cho A vì kết thúc đợt bán. Quyết định này không chặn giao cam kết cũ. Tìm kiếm chuyển A sang nhóm thông tin ngừng bán; O1 vẫn được thực hiện. Sau đó, K nhận đủ hàng và được chấp thuận trả một E theo chính sách mẫu.

Nghĩa vụ hoàn tiền hàng cho một E là 180.000đ, không phải giá niêm yết 200.000đ và không phải một phần ba tổng 630.000đ. Một E còn lại vẫn có thực trả 180.000đ; A giữ 270.000đ. Sau khi khoản hoàn thực sự thành công, tiền thu ròng là 450.000đ, bằng 270.000đ cộng 180.000đ cho lượng giữ lại.

Giá tìm kiếm E về sau có thể đổi nhưng không tính lại khoản hoàn này. Cửa hàng không thu hồi phần giảm 70.000đ chỉ vì lượng giữ sau trả thấp hơn ngưỡng 700.000đ, bởi chính sách ca đã chốt bảo lưu ưu đãi sau mua. Yêu cầu hoàn gửi lại hoặc thông báo kết quả hoàn lặp không được hoàn thêm một lần nữa.

### 9.5. Nhánh độc lập: A bị chặn giao trước khi giao, không cộng với nhánh trả E

Xét một biến thể tình huống **thay cho diễn biến ở mục 9.4**, không cộng dồn hai nhánh. O1 đã thu 630.000đ nhưng chưa giao; xuất hiện quyết định chặn giao thật sự áp dụng cho A và cửa hàng chấp thuận hủy một A. E không bị ảnh hưởng, vẫn thực hiện bình thường. Theo chính sách mẫu bảo lưu ưu đãi cho phần còn lại, nghĩa vụ hoàn tiền hàng A là 270.000đ; giá trị thực trả giữ lại cho hai E là 360.000đ.

Trước khi có kết quả hoàn thành công, chỉ nói “cần hoàn” hoặc “đang xử lý hoàn” đúng sự thật. Nếu chưa rõ kết quả của lần hoàn đang có tham chiếu, cần đối soát trước khi tạo một lần chi mới. Không giải phóng A về lượng bán được nếu quyết định chặn hàng vẫn khiến lượng đó không được phép bán.

Nhánh này minh họa khác biệt giữa ngừng nhận mới và chặn thực hiện. Không có chặn thực hiện tương ứng thì không được lấy tình trạng tìm kiếm làm lý do tự hủy A đã bán.

### 9.6. Bộ quy tắc bàn giao đầu-cuối

Bảng dưới đây là phần đầu ra có thể giao cho nhóm phát triển và kiểm thử cùng bộ dữ kiện A–E. Các mã TK là quy tắc mẫu của bài, không phải trạng thái mặc định của một nền tảng. Mỗi dòng cần có bằng chứng từ điểm quyết định được nêu, thay vì chỉ có ảnh chụp giao diện.

| Mã | Given — đầu vào đã biết | When — sự kiện quyết định | Then — kết quả và bằng chứng cần lưu |
|---|---|---|---|
| TK-01 | K chọn X, lượng một; cả A–E được phép công bố, chế độ mua được/giao X | Tính tập kết quả | Tập đáp ứng gồm A và E; B thiếu lượng, C ngừng nhận mới, D không có phương án giao X. Số đếm dùng đúng đơn vị đã công bố; không coi B/C/D là đáp ứng |
| TK-02 | K và Q cùng đề nghị một A cuối, giỏ chưa giữ | K thắng điểm chấp nhận R1 cho một A, hai E | Chỉ O1 có một A giữ hợp lệ; Q không có cam kết A hoặc khoản thu mới. Lưu mã quyết định, SKU, nguồn và lượng để đối chiếu tổng nhận không vượt một |
| TK-03 | R1 đã tạo O1 | Nhận lại R1 cùng nội dung, hoặc R1 với lượng A thay đổi | Cùng nội dung trả O1 và không tạo giữ/đơn/thu mới; khác nội dung trả xung đột. Không dùng kết quả cũ để chấp nhận phần tăng |
| TK-04 | O1 đã được chấp nhận; tổng 700.000đ, giảm 70.000đ | Thu thành công 630.000đ rồi ngừng nhận mới A | Lưu A thực trả 270.000đ, hai E thực trả 360.000đ cùng tham chiếu thu. Lệnh chỉ ngừng nhận mới không tự hủy O1, không xóa đường xem đơn và hỗ trợ |
| TK-05 | Theo nhánh 9.4, O1 giao đủ; chấp thuận trả một E | Lập nghĩa vụ hoàn, sau đó nhận hai thông báo cho cùng kết quả hoàn thành công | Chỉ một nghĩa vụ và một khoản hoàn 180.000đ; lũy kế hoàn 180.000đ, thu ròng 450.000đ. Trước xác nhận chỉ hiển thị trạng thái đang xử lý phù hợp |
| TK-06 | Theo nhánh độc lập 9.5, O1 chưa giao; chặn giao A áp dụng và hủy được chấp thuận | Xử lý hủy một A, E tiếp tục | Nghĩa vụ hoàn A 270.000đ, giá trị giữ cho hai E 360.000đ; không cộng khoản hoàn 180.000đ của TK-05. Không trả A về tập bán được khi chặn hàng vẫn còn |

**Vì sao chọn thiết kế này?**

1. **Tách lý do với hành động:** B cần thay đổi lượng/tồn, C cần quyền nhận mới, D cần phương án nhận khác. Một nhãn chung không chỉ gây khó chịu mà còn dẫn tới ca kiểm thử sai; bảng giữ đủ điều kiện nhưng chỉ công bố lý do hợp lệ cho khách.
2. **Giữ kết quả tìm và quyền giữ là hai lớp:** TK-01 phục vụ khám phá, TK-02 mới tạo cam kết. Nhờ vậy, việc tìm kiếm cập nhật chậm không làm mất bất biến chiếc cuối; không cần giả định mọi màn hình đồng thời nhìn cùng dữ liệu.
3. **Đóng dấu giao dịch theo dòng và mã yêu cầu:** TK-03 bảo vệ lần gửi lại; TK-04 lưu tiền gốc cho TK-05/TK-06. Tổng tiền hoặc ảnh chụp giá hiện tại không đủ giải thích một E được hoàn bao nhiêu.
4. **Giữ hai nhánh sau mua độc lập:** Chặn nhận đơn mới, chặn giao và chấp thuận trả là ba đầu vào khác nhau. Tách nhánh ngăn vừa hủy A vừa tính tiền của nhánh đã giao đủ mà không có dữ kiện cho chuỗi kết hợp đó.

### 9.7. Ngoại lệ: có địa chỉ nhưng dịch vụ kiểm tra giao chưa trả lời

Xét một ca độc lập trước điểm chấp nhận, chưa tạo giữ hoặc thu tiền: K đã chọn X nhưng kết quả kiểm tra phục vụ của E không lấy được. Dữ kiện này **không** chứng minh E hết hàng hoặc X bị từ chối. Giữ E ở trạng thái chưa xác nhận; không tính E vào tập đã chứng minh giao được, không tự nhận đơn bằng kết quả tìm cũ. Khách có thể thử lại hoặc tự chọn phương án khác đang có thật.

Khi kết quả hợp lệ quay về, phải đối chiếu đúng SKU, nhà bán, lượng và phiên bản nơi nhận hiện hành. Kết quả cho X đến sau khi khách đã đổi sang Y không được ghi đè ngữ cảnh Y. Chỉ khi phương án và tổng tiền mới được xác nhận phù hợp mới tiến tới điểm chấp nhận. Nếu đang xử lý một đơn đã nhận thay vì ca chưa nhận này, cần dùng cam kết và quy trình ngoại lệ của đơn, không gọi nó là một giỏ chưa có quyền.

## 10. Tiêu chí nghiệm thu có thể kiểm chứng

Các ca dưới đây giả định chính sách và dữ liệu ở mục 9, trừ khi từng ca nêu một thay đổi độc lập.

1. **Lọc đúng lượng và nơi nhận:** Với địa chỉ X và lượng một, khi tìm ở chế độ mua được/giao đến X, A và E được tính là đáp ứng; B, C, D không được tính vào số hàng đáp ứng. D không bị gọi sai là hết hàng toàn hệ thống.
2. **Cùng biến thể thỏa tiêu chí:** Với truy vấn bắt buộc đen L, khi B hết lượng, hệ thống không lấy tồn A xanh M để bật Mua cho B. Gợi ý A, nếu có, nêu rõ khác cỡ/màu.
3. **Thiếu địa chỉ:** Khi khách chưa chọn nơi nhận, hệ thống không gắn nhãn đã giao được đến khách; hành động chọn nơi nhận không tạo đơn hoặc giữ tồn.
4. **Nguồn không phục vụ:** Khi nguồn giao X có một A và nguồn khác có hai A nhưng không phục vụ X, yêu cầu ba A không được coi là đủ ba. Không cộng lượng ngoài phương án để vượt điều kiện.
5. **Không tự giảm lượng:** Khi K yêu cầu hai A nhưng chỉ còn một, hệ thống nêu thiếu lượng và cho K chọn sửa; không nhận một A rồi thu tổng theo một A mà không có xác nhận phù hợp.
6. **Đổi địa chỉ:** Khi đổi từ nơi nhận có thể giao sang X cho D, trạng thái, tập kết quả, số đếm và giỏ liên quan được đánh giá lại. D không tiếp tục dùng kết quả giao của địa chỉ cũ.
7. **Quyền ngừng nhận mới:** Khi C còn hai chiếc nhưng đã ngừng nhận mới, khách đi từ thẻ cũ hoặc đường dẫn thẳng vẫn không tạo được đơn mới cho C. Dữ liệu hiển thị cũ không vượt kiểm tra chấp nhận.
8. **Không lộ hàng bị hạn chế:** Với một đề xuất không được công bố cho khách, mọi bề mặt kết quả, gợi ý và số đếm công khai không tiết lộ đề xuất đó. Thông điệp lỗi không công bố chi tiết nội bộ bị hạn chế.
9. **Chiếc cuối:** Khi K và Q cùng yêu cầu một A trong lúc chỉ còn một, tổng lượng A được chấp nhận không vượt một. Người thua không bị thu tiền mới theo chính sách ca và có thể chọn phương án khác.
10. **Gửi lại không nhân đôi:** Khi R1 đã tạo O1, nhận lại R1 cùng nội dung trả O1, không tạo đơn, giữ hoặc khoản thu thứ hai. R1 đổi lượng hoặc địa chỉ bị nhận diện xung đột, không dùng kết quả cũ cho giao dịch mới.
11. **Mua phần còn lại trong giỏ mới:** Khi giỏ trước chấp nhận có một A và hai E nhưng A không còn nhận được, khách chọn chỉ mua hai E thì tiền hàng mới là 400.000đ, không đạt ngưỡng dùng mã; phải trình tổng mới và lấy xác nhận, không dùng 360.000đ của một giao dịch chưa được nhận.
12. **Cam kết trước ngừng bán:** Khi O1 đã được nhận và thu tiền trước quyết định chỉ ngừng nhận mới cho A, O1 không tự hủy. Nếu có chặn giao riêng áp dụng, xử lý đúng dòng/lượng theo nhánh độc lập đã chọn.
13. **Trả một phần sau mua:** Khi một E của O1 được chấp thuận trả và khoản hoàn thành công, tiền hoàn là 180.000đ; lũy kế hoàn không tăng khi nhận thông báo lặp, tiền thu ròng là 450.000đ và lượng giữ còn một A, một E.
14. **Trạng thái chưa xác nhận:** Khi không lấy được kết quả phục vụ nhưng chưa có bằng chứng từ chối, thông điệp là chưa xác nhận được, không gọi hết hàng hoặc cam kết giao. Thử lại không tự tạo đơn.
15. **Mở lại không hồi sinh đơn:** Khi một đề xuất được mở bán lại, đơn đã hủy và khoản hoàn cũ không bị tự khôi phục, tự thu lại hoặc tự giữ lại tồn. Yêu cầu mới qua đánh giá mới.
16. **Không tự thay nhà bán:** Khi S1 ngừng nhận nhưng S2 có hàng tương tự, việc gợi ý S2 không sửa nhà bán trên dòng đã có. Giá, ưu đãi và phương án của S2 chỉ áp sau lựa chọn và xác nhận tương ứng.

Cần thu được bằng chứng của kết quả quan sát, lượng được nhận, mã yêu cầu, phiên bản ngữ cảnh và tiền theo dòng. Không coi việc chụp một thẻ tìm kiếm đã đổi nhãn là bằng chứng đủ cho các bất biến về tồn hoặc tiền.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả có thể quan sát | Cách đặc tả lại |
|---|---|---|
| Dùng một cờ có/không có hàng cho mọi nguyên nhân | Báo sai hướng xử lý, khách chờ tồn cho món không giao được | Tách quyền công bố, quyền nhận mới, lượng và phương án phục vụ |
| Cộng tồn kho không thể đáp ứng địa chỉ | Chấp nhận nhu cầu không có phương án thực hiện | Kiểm tra lượng trên nguồn/phương án hợp lệ; chỉ chia khi chính sách cho phép |
| Lấy một SKU thỏa màu và SKU khác thỏa tồn | Thẻ nhìn hợp lệ nhưng không có biến thể mua đúng nhu cầu | Yêu cầu bằng chứng cùng SKU/đề xuất cho các điều kiện bắt buộc |
| Xóa chỉ mục rồi cho rằng đã chặn đặt hàng | Giỏ cũ hoặc đường dẫn thẳng vẫn tạo đơn | Kiểm tra quyền tại điểm nhận cam kết; cập nhật chỉ mục là một phần trình bày |
| Tự sửa lượng, đổi nơi nhận hoặc nhà bán | Khách nhận món/điều kiện khác với lựa chọn | Đưa phương án mới với khác biệt, tiền và xác nhận của khách |
| Gọi đăng ký nhận tin là giữ hàng | Khách tưởng có ưu tiên hoặc đã được cam kết | Tách nguyện vọng nhận tin khỏi giữ, đơn và tiền |
| Bỏ dòng không mua được rồi giữ ưu đãi cũ cho giỏ chưa nhận | Thu sai tổng, dùng mã không đạt ngưỡng | Tính lại giỏ mới và xin xác nhận; phân biệt với bảo lưu ưu đãi giao dịch đã nhận |
| Dùng giá tìm hiện tại để hoàn sau mua | Hoàn sai thực trả hoặc vượt quyền của lượng trả | Dùng dòng đơn, phân bổ lịch sử và hoàn lũy kế của cùng lượng |
| Cho rằng gửi lại là giao dịch mới | Nhân đôi giữ, đơn hoặc khoản thu/hoàn | Ghi nhận kết quả theo mã và nội dung; xử lý xung đột rõ ràng |
| Báo “đã hoàn” ngay khi yêu cầu hoàn được tạo | Khách tưởng đã có kết quả tiền thực tế | Theo dõi nghĩa vụ, yêu cầu và kết quả thành công riêng; đối soát khi chưa rõ |

## Bài thực hành

### Bài 1. Chọn trạng thái và hành động cho ba người mua

Dùng các đề xuất A–E ở mục 9, xét ba lượt **độc lập**, chưa có ai đặt hàng hoặc tạo giữ trong lượt đó.

- Người thứ nhất tìm đúng A, lượng một, địa chỉ X.
- Người thứ hai tìm D, lượng một, địa chỉ X; hệ thống biết D còn ba bộ và không có phương án giao loại kiện đến X.
- Người thứ ba tìm C, lượng một, địa chỉ X; C còn hai chiếc nhưng đã ngừng nhận mới, vẫn được công bố trang thông tin.

Với mỗi người, hãy nêu kết luận quyền mua, nhãn trên kết quả nếu cho hiển thị và một hành động tiếp theo hợp lý. Tiếp đó, giải thích vì sao cùng một nhãn “hết hàng” cho cả ba là sai. Nếu người thứ hai chưa chọn địa chỉ thay vì đã chọn X, kết luận về khả năng giao thay đổi thế nào?

<details>
<summary>Hướng tự đối chiếu bài 1</summary>

1. Người thứ nhất có đề xuất đáp ứng ở thời điểm kiểm tra: A còn nhận mới, có một chiếc và có phương án giao X. Có thể mở đúng A; chưa có giữ chỉ vì tìm thấy, vẫn cần kiểm lại lúc chấp nhận.
2. Người thứ hai không có phương án giao D đến X. Nếu hiển thị mở rộng, nhãn nên nêu không phục vụ phương án hiện tại, không gọi D hết hàng. Cho khách kiểm tra một địa chỉ/phương thức khác thực sự muốn dùng, hoặc chọn thay thế; không tự đổi nơi nhận.
3. Người thứ ba không được đặt đơn mới cho C dù còn tồn. Có thể xem thông tin ngừng bán hoặc chọn một đề xuất thay thế có khác biệt rõ; không hứa bổ sung tồn sẽ giải quyết.
4. A đang đáp ứng, D thiếu phương án giao, C mất quyền nhận mới. Nhãn chung làm sai cả kết luận và hành động khắc phục.
5. Nếu chưa có địa chỉ thì khả năng giao D là thiếu ngữ cảnh, không phải đã bị từ chối ở X và cũng không phải chắc giao được. Yêu cầu chọn nơi nhận, không tính D vào số hàng đã xác nhận giao được đến khách.

</details>

### Bài 2. Giỏ chưa được nhận khác với đơn đã mua

Xét hai ca độc lập, đều có giá A 300.000đ và E 200.000đ; mã giảm 70.000đ cho tiền hàng từ 700.000đ, phân bổ theo giá trị dòng; không có phí giao hoặc thuế tách riêng.

- **Ca G:** Giỏ gồm một A và hai E, chưa được nhận thành đơn và chưa thu tiền. A không còn lượng ở lúc chấp nhận. Khách chọn chỉ mua hai E.
- **Ca O:** Đơn có cùng thành phần đã được nhận, đã thu đủ 630.000đ, giao đủ. Theo chính sách bảo lưu ưu đãi sau mua, khách trả một E và được chấp thuận hoàn tiền hàng. Chưa có hoàn trước đó.

Hãy tính tổng cần khách xác nhận ở ca G, tiền hoàn ở ca O và tiền giữ lại sau khi hoàn thành công. Nêu vì sao không thể lấy tổng sau giảm của ca O gắn cho giỏ mới ca G. Nếu thông báo hoàn thành công của ca O gửi hai lần, kết quả lũy kế phải thế nào?

<details>
<summary>Hướng tự đối chiếu bài 2</summary>

1. Ca G chỉ còn hai E, tiền hàng 400.000đ, không đạt ngưỡng 700.000đ nên tổng mới là 400.000đ. Phải trình lại và được khách xác nhận, không tự chốt thay khách. Không nhận A và không có khoản thu cũ để “hoàn A”.
2. Ca O có phân bổ gốc: A giảm 30.000đ, thực trả 270.000đ; hai E giảm 40.000đ, thực trả tổng 360.000đ, tức 180.000đ mỗi E. Trả một E tạo nghĩa vụ hoàn 180.000đ.
3. Sau hoàn thành công, tiền thu ròng là 630.000đ trừ 180.000đ bằng 450.000đ. Phần giữ gồm A thực trả 270.000đ và một E thực trả 180.000đ. Không truy thu ưu đãi vì chính sách ca O đã bảo lưu.
4. Ca G là đề nghị giao dịch mới chưa có quyền ưu đãi được chấp nhận; ca O là xử lý quyền lợi từ giao dịch lịch sử. Dùng 360.000đ cho ca G sẽ giữ một mã không còn đủ ngưỡng trước chốt, còn tính lại giá ca O như giỏ mới sẽ làm sai cam kết sau mua.
5. Hai thông báo của cùng khoản hoàn không tạo hai khoản chi. Lũy kế hoàn vẫn 180.000đ, thu ròng vẫn 450.000đ; lưu tham chiếu để đối chiếu kết quả và không chi thêm vì chỉ nhận lại cùng thông báo.

</details>

### Bài 3. Thiết kế ca nghiệm thu cho chiếc cuối và lệnh ngừng

Một đề xuất F có đúng một đơn vị có thể nhận mới tại nguồn phục vụ khách. Giỏ không giữ hàng. K và Q cùng thấy F mua được. Cửa hàng có quy tắc ngừng nhận mới hiệu lực tại một điểm có thứ tự quyết định xác định; đơn đã được chấp nhận trước đó vẫn được giao nếu không có chặn thực hiện riêng. Việc khởi tạo thu tiền chỉ diễn ra sau khi nhận giữ hợp lệ. Không nhận đặt trước.

Hãy viết kết quả nghiệm thu cho bốn tình huống độc lập:

1. Hai yêu cầu của K và Q cùng tranh chiếc cuối, chưa có lệnh ngừng.
2. Yêu cầu K được chấp nhận trước lệnh ngừng, sau đó K gửi lại cùng mã và nội dung.
3. K dùng cùng mã cũ nhưng thay địa chỉ hoặc tăng lượng sau lệnh ngừng.
4. Yêu cầu mới được quyết định sau lệnh ngừng, dù thẻ tìm kiếm vẫn ghi mua được.

Trong mỗi tình huống, nêu lượng được nhận, số đơn/giữ/khoản thu mới có thể phát sinh và thông điệp không được gây hiểu sai. Cuối cùng nêu cách xử lý nếu F được mở bán lại nhưng một đơn trước đó đã bị hủy đúng chính sách.

<details>
<summary>Hướng tự đối chiếu bài 3</summary>

1. Tổng lượng được nhận tối đa một. Một yêu cầu thắng có tối đa một đơn và một giữ cho đơn vị đó; yêu cầu thua không được thu tiền mới, phải biết F không còn đáp ứng ở điểm chấp nhận. Không hứa người thấy thẻ trước chắc thắng.
2. Lần nhận đầu đã có quyền hợp lệ. Gửi lại đúng mã/nội dung trả kết quả cũ, không tạo đơn, giữ hoặc khoản thu mới. Lệnh chỉ chặn nhận mới không tự hủy đơn đã nhận trước; không trả kết quả như thể khách vừa gửi một giao dịch mới bị chặn.
3. Nội dung khác phải bị nhận diện xung đột; không lấy quyền của yêu cầu cũ để chấp nhận địa chỉ mới hay phần tăng. Nếu khách muốn giao dịch mới, cần một lựa chọn mới theo điều kiện hiện hành, không tự tạo thay. Trong tình huống đang ngừng nhận, đề nghị mới không vượt lệnh đó.
4. Không nhận đơn mới sau điểm ngừng có thẩm quyền; lượng cam kết mới bằng không, không tạo giữ hoặc khoản thu mới. Nêu đúng việc đã ngừng nhận mới thay vì giả vờ bảo đảm chỉ cần tải lại là mua được. Nhãn cũ không phải bằng chứng quyền mua.
5. Mở lại chỉ khiến yêu cầu mới có thể được đánh giá theo điều kiện mới. Không tự hồi sinh đơn đã hủy, tự giữ hàng hoặc tự thu tiền; các khoản tiền và hoàn của giao dịch cũ phải tiếp tục theo kết quả thật của chúng.

</details>

### Bài 4. Thiết kế tập kết quả có nguồn đáp ứng và phản hồi đến muộn

Bộ dữ liệu độc lập, không dùng A–E: khách chọn địa chỉ X, cần hai đơn vị cùng SKU và không nhận đặt trước. Giỏ không giữ hàng; không được tự thay nơi nhận, nguồn hoặc số lượng. Mọi số lượng dưới đây đã trừ giữ cũ nên không được trừ lần nữa.

| Đề xuất | Quyền công bố/nhận mới | Nguồn và lượng | Kiểm tra giao X |
|---|---|---|---|
| H | Công khai, còn nhận mới | H1 một đơn vị; H2 hai đơn vị | H1 giao X; H2 chỉ giao Y, không có tuyến đến X |
| J | Công khai, còn nhận mới | J1 hai đơn vị | Đã có X nhưng dịch vụ kiểm tra đang lỗi; chưa có kết quả xác nhận |
| K | Công khai, ngừng nhận mới | K1 năm đơn vị | Có tuyến X nhưng không vượt lệnh ngừng |
| Z | Không được công bố cho khách này | Dữ kiện nội bộ không được tiết lộ | Không công bố kết quả hay lý do nội bộ |

Chế độ mặc định chỉ trả đề xuất đã chứng minh đáp ứng đủ lượng và giao X. Sau lượt tìm Q1 cho lượng hai, khách tạo Q2 giảm lượng H xuống một; Q2 đã trả H đáp ứng. Sau đó phản hồi Q1 mới về. Nếu khách muốn nhận từ H2 tại Y thì phải chủ động chọn một phương án mới; chưa có phí hoặc tổng tiền mới được khách xác nhận.

Yêu cầu đầu ra:

1. Lập kết luận cho H/J/K/Z ở Q1, tập đáp ứng và hai hành động phục hồi có ích; không tiết lộ Z.
2. Xác định Q2 được trả gì và phản hồi Q1 đến muộn có được thay kết quả Q2 không. Nêu dữ kiện cần so khớp.
3. Viết hai tiêu chí Given–When–Then: một cho quy tắc không cộng H2 để giao X, một cho lỗi kiểm tra J không bị biến thành hết hàng.
4. Viết quyết định khi khách xem gợi ý nhận tại Y: điều gì chưa được tự thay và điều gì phải kiểm tra/xác nhận trước cam kết?
5. Giải thích vì sao kết quả Q2 không phải một lần giữ hàng và vì sao việc mở lại K không tự khôi phục một đơn K đã hủy trước đó.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. H không đủ hai đơn vị trong nguồn giao X; H2 không được cộng vì không có phương án phục vụ X. J chưa xác nhận giao, không đủ bằng chứng để coi là đáp ứng hoặc bị từ chối. K còn tồn nhưng mất quyền nhận mới. Z không được công bố và không xuất hiện trong gợi ý/số đếm công khai; không giải thích chi tiết nội bộ. Tập đáp ứng Q1 rỗng. Có thể đề nghị khách giảm H xuống một hoặc thử lại kiểm tra J; cả hai là lựa chọn, không phải quyền mua đã được cấp.
2. Với ngữ cảnh Q2 lượng một và X, H có thể được trả là đáp ứng tại thời điểm kiểm tra, chưa giữ hàng. Phản hồi Q1 không thay kết quả Q2 vì khác phiên bản yêu cầu/lượng. Cần so mã/phiên bản truy vấn, SKU, nhà bán, lượng, nơi nhận và bộ lọc; chỉ dùng kết quả thuộc ngữ cảnh đang hiệu lực.
3. **Ca nguồn:** Given H1 có một giao X, H2 có hai chỉ giao Y; When xét hai H giao X; Then không nhận đủ hai và không gắn nhãn đã đáp ứng, dù tổng vật lý là ba. **Ca chưa xác nhận:** Given J có đủ hai tại J1 nhưng kết quả giao X bị lỗi; When trả kết quả; Then J là chưa xác nhận, không tính vào tập đã giao được và không nói đã hết hàng; thử lại không tạo đơn/giữ/thu.
4. Gợi ý tại Y chỉ là phương án khác, chưa thay địa chỉ X hoặc đổi nguồn trên dòng giỏ. Khách cần chọn Y thực sự muốn dùng; kiểm lại quyền, lượng H2 và phương án nhận, hiển thị giá/phí/thời gian/ưu đãi cùng tổng mới rồi lấy xác nhận trước điểm chấp nhận. Không coi việc mở gợi ý là khách đã đồng ý.
5. Q2 chỉ cung cấp bằng chứng khám phá tại một thời điểm; một người khác có thể được nhận H trước khi khách chốt. Giữ chỉ phát sinh theo bước nhận đơn đã quy định. Mở lại K chỉ thay quyền xét yêu cầu mới; đơn đã hủy có lịch sử lượng và tiền riêng, không tự sống lại, giữ hàng hoặc thu tiền lần nữa.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tồn vật lý dương chưa đủ để bật nút mua cho một địa chỉ cụ thể?
2. Chưa chọn nơi nhận khác gì đã kiểm tra và xác nhận không có phương án giao?
3. Vì sao xóa sản phẩm khỏi chỉ mục không thay thế việc ngừng nhận đơn mới?
4. Khi nào được gợi ý SKU hoặc nhà bán khác, và vì sao không được tự thay trên giỏ?
5. Ngừng nhận đơn mới sau thanh toán có tự tạo quyền hủy/hoàn cho toàn đơn không?
6. Vì sao một thông báo hoàn thành công nhận hai lần không làm khoản hoàn lũy kế tăng hai lần?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Tồn vật lý có thể đã giữ, bị cách ly hoặc nằm ở nguồn không phục vụ khách. Quyền nhận mới, lượng khả dụng và phương án cho cùng SKU/nhà bán phải cùng hợp lệ; cộng kho không giao được sẽ tạo cam kết không thể thực hiện.
2. Chưa chọn nơi nhận là thiếu ngữ cảnh, chưa có bằng chứng đạt hay bị từ chối. Không có phương án là kết luận cho ngữ cảnh đã kiểm tra; mỗi loại dẫn tới hành động khác nhau, lần lượt chọn nơi nhận hoặc tự chọn phương án/thay thế.
3. Khách vẫn có thể mở thẻ cũ, giỏ lưu hoặc đường dẫn thẳng. Chặn tại điểm chấp nhận mới ngăn giao dịch không hợp lệ; việc cập nhật chỉ mục chỉ điều chỉnh khả năng khám phá.
4. Được gợi ý khi lựa chọn thay thế được phép công bố, nêu đúng khác biệt và điều kiện. SKU/nhà bán khác có giá, giao, ưu đãi hoặc quyền lợi khác; chỉ lựa chọn và xác nhận phù hợp của khách mới cho phép áp thay đổi, không tự sửa để làm giỏ có vẻ hợp lệ.
5. Không. Phải xem cam kết đã nhận và liệu có chặn thực hiện hoặc căn cứ xử lý cụ thể cho dòng/lượng nào. Hoàn phát sinh theo quyết định hợp lệ và tiền gốc; nhãn tìm kiếm không tự quyết định hủy cả đơn.
6. Đó là cùng kết quả cho một nghĩa vụ và tham chiếu, không phải hai lần chấp thuận trả độc lập. Kiểm soát lặp giữ đúng lũy kế, đối soát khi chưa rõ và không tạo khoản chi mới chỉ vì nhận lại thông báo.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được thiếu lượng, ngừng nhận mới, không có phương án và chưa xác nhận bằng các đầu vào độc lập.
- [ ] Mỗi kết luận gắn đúng SKU, nhà bán, lượng, nơi nhận và phương án thực hiện thật; không cộng nguồn ngoài phạm vi phục vụ.
- [ ] Kiểm tra quyền công bố trước kết quả, gợi ý và số đếm; dữ liệu hạn chế không lọt qua thông báo phụ.
- [ ] Tập kết quả, nhãn, số đếm và bộ lọc dùng cùng định nghĩa đáp ứng, không tính nhóm chưa xác nhận như đã đạt.
- [ ] Thiếu địa chỉ và lỗi kiểm tra có thông điệp/hành động riêng; kết quả cũ không ghi đè truy vấn có ngữ cảnh mới.
- [ ] Mọi thay SKU, nhà bán, lượng, nơi nhận hoặc phương thức đều nêu khác biệt và lấy xác nhận cần thiết trước cam kết mới.
- [ ] Giỏ cũ/đường dẫn thẳng không vượt lệnh ngừng tại điểm chấp nhận; xóa chỉ mục không bị xem là bằng chứng chặn đủ.
- [ ] Ca hai khách tranh chiếc cuối chứng minh tổng lượng nhận không vượt lượng hợp lệ và bên thua không phát sinh thu mới.
- [ ] Cùng mã/cùng nội dung không tạo thêm đơn/giữ/thu; cùng mã/khác nội dung bị phát hiện xung đột.
- [ ] Ngừng nhận mới và chặn thực hiện có kiểm thử riêng; mở lại không hồi sinh đơn đã hủy hoặc bỏ quên tiền đang xử lý.
- [ ] Giỏ chưa nhận khi bỏ dòng tính lại ưu đãi/tổng; đơn đã mua hoàn một phần theo phân bổ lịch sử và lượng hợp lệ.
- [ ] Khoản hoàn có nghĩa vụ, tham chiếu và kết quả thật; nhận thông báo lặp không tăng hoàn, các nhánh độc lập không bị cộng dồn.

## Kết luận

Hết hàng, ngừng bán và không giao được là ba nhóm nguyên nhân có cách khắc phục khác nhau, nhưng có thể cùng xuất hiện trên một đề xuất. Đặc tả tốt không chỉ chọn một câu báo lỗi. Nó xác định đúng SKU, nhà bán, lượng và phương án giao; phân biệt đã biết với chưa xác định; làm nhất quán thẻ, bộ lọc, số đếm và giỏ; rồi bảo vệ quyền nhận đơn tại điểm cam kết.

Kết quả tìm kiếm có thể thay đổi theo ngữ cảnh và theo giao dịch của người khác. Điều không được thay đổi tùy tiện là cam kết đã nhận, lượng đã giữ và tiền thực trả theo dòng. Gợi ý thay thế cần sự lựa chọn của khách; hoàn một phần phải bám giao dịch lịch sử; yêu cầu lặp không được tạo thêm tồn giữ, đơn, thu hoặc hoàn. Đây là ranh giới giúp trải nghiệm tìm hàng trung thực mà không làm sai quyền lợi khi giao dịch đi tiếp.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khái niệm và hành vi nền tảng, không biến chính sách giả định của bài thành mặc định của mọi hệ thống. Khi triển khai thật, cần chốt riêng quy tắc công bố, giữ hàng, phương án giao và bảo lưu ưu đãi.

- [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra cứu sự khác nhau giữa tồn tại kho, lượng được bán, lượng đã cam kết và lượng không khả dụng; đối chiếu việc không dùng tồn vật lý làm quyền mua.
- [Shopify Help Center — Product status and availability](https://help.shopify.com/en/manual/products/product-status): Tra cứu trạng thái sản phẩm và phạm vi xuất bản theo kênh; đối chiếu việc tách quyền bán với khả năng được khám phá.
- [Shopify Help Center — Shipping profiles](https://help.shopify.com/en/manual/fulfillment/setup/shipping-profiles): Tra cứu quy tắc giao theo sản phẩm, nơi xuất và khu vực; dùng để rà phạm vi một phương án có thật, không suy từ tồn toàn hệ thống.
- [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hoàn một phần và trạng thái xử lý hoàn; đối chiếu nghĩa vụ hoàn với kết quả tiền thực tế, không coi yêu cầu vừa tạo là đã hoàn thành.
