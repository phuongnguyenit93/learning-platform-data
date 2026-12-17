# Xử lý cùng khóa yêu cầu nhưng nội dung giỏ đã thay đổi

> **Trọng tâm bài học:** Nhận diện bản xác nhận mua đã đổi ý nghĩa dù dùng lại khóa cũ, rồi trả xung đột mà không sửa hoặc tạo thêm tác động của lần mua gốc. **Nguyên tắc cốt lõi:** Một khóa trong đúng phạm vi chỉ gắn với một bản xác nhận; giỏ hiện hành, kết quả gốc và yêu cầu sửa hoặc mua thêm phải được giải thích riêng.

## Mục tiêu học tập

- Phân biệt giỏ hiện hành, bản xác nhận bất biến, lần truyền và kết quả đặt hàng để xác định đúng đối tượng so sánh.
- Thiết kế hợp đồng tương đương nội dung, bao gồm trường cam kết, quy tắc chuẩn hóa và dữ kiện chỉ thuộc lần truyền.
- Lập bảng quyết định cho cùng khóa khi yêu cầu gốc đang xử lý, đã có đơn, đã từ chối hoặc chưa xác minh được lịch sử.
- Tính và đối chiếu tác động lên hàng, ưu đãi, khoản thu và khoản hoàn khi bản xung đột được nối tiếp bằng một quyết định hủy hợp lệ.
- Viết tiêu chí nghiệm thu cho hai bản cạnh tranh, phản hồi tới muộn và dữ liệu chống trùng hết hạn mà không tạo ý định mua mới ngoài mong muốn.

## 1. Vấn đề nghiệp vụ: một khóa không thể đại diện cho hai lần xác nhận khác nhau

Khách bấm đặt hàng, chờ lâu rồi sửa số lượng trong giỏ. Ứng dụng gửi lại yêu cầu với khóa cũ nhưng nội dung mới. Nếu hệ thống chỉ kiểm tra “khóa này đã tồn tại” rồi trả kết quả thành công, khách có thể tưởng mình đã mua giỏ mới trong khi đơn cũ vẫn chứa giỏ trước đó. Nếu hệ thống lấy nội dung mới ghi đè vào yêu cầu cũ, một lần xác nhận có thể tạo ra hai giá trị đơn, hai lần giữ hàng hoặc hai lần khởi tạo thanh toán.

Bài toán không chỉ là tránh có hai mã đơn. Cần bảo vệ **ý nghĩa của lần xác nhận mua**, gồm hàng nào, số lượng nào, điều kiện giá và ưu đãi nào, giao tới đâu, theo phương thức nào. Cùng một khóa nhưng hai nội dung khác nhau phải được nhận diện là **xung đột nội dung của một lần xác nhận**, không được âm thầm coi là gửi lại hợp lệ.

Trong bài này, cửa hàng lựa chọn hợp đồng sau:

- Một khóa yêu cầu, trong phạm vi đã xác định, được gắn với một bộ dữ kiện xác nhận mua bất biến khi yêu cầu hợp lệ lần đầu được tiếp nhận để xử lý.
- Gửi lại đúng bộ dữ kiện đó là truy vấn hoặc tiếp tục cùng một ý định mua; không tạo lại các tác động đã có.
- Dùng lại khóa với dữ kiện có ý nghĩa nghiệp vụ khác bị từ chối theo nhánh xung đột; nhánh này không tự sửa đơn, giữ thêm hàng, dùng thêm ưu đãi hoặc khởi tạo khoản thu mới.
- Muốn thay đổi một đơn đã được chấp nhận phải đi qua luồng sửa hoặc hủy đơn có điều kiện. Muốn mua thêm một đơn mới phải được khách xác nhận là lần mua mới và kiểm tra quyền lợi hiện tại.

Đây là chính sách thiết kế của cửa hàng giả định, không phải khẳng định mọi nền tảng đều có cùng điểm ràng buộc khóa. Khi phân tích một hệ thống thực tế, phải chốt điểm ràng buộc, tập trường so sánh và thời gian lưu bằng chứng trước khi quyết định kết quả của từng trường hợp.

**Phân biệt ngay hai câu hỏi:** “Tôi có thể thử gửi lại không?” là câu hỏi về an toàn của một lần xác nhận đã có. “Tôi có thể mua giỏ hàng đang hiển thị không?” là câu hỏi về một lần xác nhận với dữ kiện hiện tại. Hai câu hỏi có thể cùng xuất hiện trên một màn hình nhưng không có cùng câu trả lời.

## 2. Tách giỏ hiện hành, bản xác nhận và kết quả đặt hàng

### 2.1. Các đối tượng cần gọi đúng tên

| Đối tượng | Ý nghĩa nghiệp vụ | Có được thay khi khách sửa giỏ không? |
| :--- | :--- | :--- |
| Giỏ hiện hành | Không gian chuẩn bị cho lần mua tiếp theo; có thể thêm bớt và tính lại | Có, theo quyền sửa giỏ |
| Phiên bản giỏ | Dấu mốc giúp nhận ra giỏ đã thay đổi; không tự chứng minh toàn bộ nội dung | Có phiên bản mới, không đổi ngầm ý nghĩa phiên bản cũ |
| Bản xác nhận mua | Dữ kiện mà khách đã đồng ý gửi đi trong một lần xác nhận | Không được lấy giỏ mới ghi đè |
| Khóa yêu cầu | Danh tính của một lần xác nhận trong phạm vi nghiệp vụ đã chốt | Không được tái gán cho bản xác nhận khác |
| Lần truyền | Một lần ứng dụng gửi dữ liệu hoặc thử lại sau mất kết nối | Có thể có nhiều lần cho cùng khóa |
| Hồ sơ xử lý yêu cầu | Bằng chứng khóa đã nhận bản nào, đang ở đâu và có kết quả nào | Được tiến triển trạng thái, không sửa lịch sử bản gốc |
| Đơn hàng | Cam kết bán đã được tạo theo cửa chấp nhận của cửa hàng | Chỉ đổi qua nghiệp vụ được phép, có lịch sử |
| Giữ hàng, sử dụng ưu đãi, giao dịch tiền | Các tác động có danh tính và vòng đời riêng, liên kết với yêu cầu và đơn | Không tạo lại chỉ vì có một lần truyền mới |

Một giỏ có thể sinh nhiều lần xác nhận có chủ ý. Một lần xác nhận có thể được truyền nhiều lần. Một lần truyền không nhất thiết tạo ra đơn. Vì vậy, không dùng `cart_id`, mã phiên trình duyệt hay mã lần truyền làm vật thay thế cho khóa của một lần xác nhận.

### 2.2. Phạm vi khóa là một phần của đặc tả

Trong ví dụ của bài, danh tính đầy đủ của yêu cầu gồm:

```text
cửa hàng + chủ thể mua đã được xác minh + loại nghiệp vụ tạo đơn + khóa xác nhận
```

Hai cửa hàng có thể vô tình nhận cùng chuỗi ký tự khóa mà không được coi là cùng một yêu cầu. Một yêu cầu sửa đơn không trở thành yêu cầu tạo đơn chỉ vì dùng cùng chuỗi khóa. Người khác biết khóa cũng không có quyền đọc đơn hoặc biết địa chỉ của khách.

Với mua không đăng nhập, BA phải chốt cơ chế gắn yêu cầu với phiên hoặc bằng chứng quyền xem phù hợp. Không trả hồ sơ cũ chỉ dựa trên việc người gửi đoán đúng khóa. Kiểm tra quyền của người đang hỏi vẫn cần thiết ở mọi lần truy xuất.

### 2.3. Dữ kiện đã gửi khác dữ kiện cuối cùng được chấp nhận

Giá khách gửi là dữ kiện cần kiểm tra, không phải quyền tự quyết định giá bán. Cửa hàng có thể yêu cầu khách xác nhận lại nếu giá, phí hoặc ưu đãi đã thay đổi. Sau khi được chấp nhận, đơn lưu kết quả và căn cứ đã chốt của chính lần xác nhận đó.

Cần giữ được cả hai vai trò:

- **Bản khách xác nhận:** chứng minh khách đã đề nghị mua theo dữ kiện nào.
- **Kết quả kiểm tra/chấp nhận:** chứng minh hệ thống chấp nhận hay từ chối bản đó, tạo đơn nào và các cấu phần tiền cuối cùng là gì.

Không làm cho một bản gửi lại trở thành “giống bản cũ” bằng cách thay giá trong nội dung gửi mới về giá đơn cũ. Cũng không chạy lại giá hiện hành rồi sửa kết quả đã chấp nhận để làm hai bản khớp nhau.

## 3. Chốt thời điểm ràng buộc khóa và ranh giới thành công

### 3.1. Ràng buộc khóa không đồng nghĩa chấp nhận đơn

Trong hợp đồng của bài, hệ thống trước hết xác minh chủ thể, loại yêu cầu và cấu trúc dữ kiện. Khi một bản yêu cầu hợp lệ đã được nhận vào xử lý, khóa được ràng buộc với bản đó. Từ thời điểm này, bản khác dùng cùng khóa là xung đột, kể cả khi yêu cầu gốc chưa tạo được đơn.

Sau điểm ràng buộc, hệ thống còn có thể:

1. Kiểm tra quyền mua, phiên bản báo giá, khả năng đáp ứng và ưu đãi.
2. Thiết lập các quyền giữ hàng và sử dụng ưu đãi theo chính sách.
3. Tạo cam kết đơn hoặc kết thúc từ chối trước chấp nhận.
4. Tiếp tục thu tiền, phát thông báo hoặc xử lý các tác động theo mô hình thanh toán đã chọn.

Do đó, `đã nhận khóa`, `đang xử lý`, `đã chấp nhận đơn` và `đã thu tiền` không phải bốn cách gọi cùng một sự thật.

### 3.2. Trường hợp bị loại trước điểm ràng buộc

Ví dụ thiếu mã biến thể bắt buộc hoặc không xác minh được chủ thể mua. Hệ thống có thể từ chối trước khi tạo hồ sơ xử lý có ràng buộc khóa. Hợp đồng phải nói rõ kết quả trả về có khẳng định **chưa ràng buộc khóa, chưa có tác động nghiệp vụ** hay không.

Không để giao diện suy từ một lỗi chung “không thành công” rằng khóa chưa được dùng. Một lỗi mất kết nối sau khi đơn đã tạo không giống lỗi cấu trúc xảy ra trước tiếp nhận. Nếu không có bằng chứng chắc chắn về điểm dừng, phải truy vấn kết quả theo quyền hợp lệ thay vì tự tạo khóa mới.

Bài lựa chọn cách rõ ràng cho người mua: khi đã sửa dữ kiện có ý nghĩa, giao diện chuẩn bị một bản xác nhận mới và chỉ tạo khóa mới sau khi đã xử lý được kết quả của lần trước cùng ý định của khách. Cách này không buộc tầng giao diện phải dựa vào các khác biệt kỹ thuật nhỏ của từng lỗi.

### 3.3. Yêu cầu gốc bị từ chối sau khi đã ràng buộc

Giả sử khóa `K-17` gắn với bản mua hai áo, nhưng yêu cầu kết thúc vì không đủ hàng. Sau đó khách giảm còn một áo và gửi `K-17`. Không cập nhật hồ sơ từ chối thành một yêu cầu mới. Trả xung đột và hướng sang lần xác nhận mới nếu khách vẫn muốn mua.

Lý do là lịch sử phải giải thích được “hai áo không được chấp nhận”, thay vì sau này chỉ còn một hồ sơ trông như “một áo đã đặt thành công”. Mọi quyền giữ hàng hoặc ưu đãi đã phát sinh trong nhánh gốc cũng cần được giải quyết theo chính nhánh gốc, không chuyển ngầm sang ý định mới.

## 4. Định nghĩa thế nào là “nội dung giống nhau”

### 4.1. So sánh theo ý nghĩa, không theo màn hình hoặc chuỗi ký tự

Cùng `cart_id` chưa đủ: khách có thể đổi số lượng trong chính giỏ đó. Cùng tổng tiền cũng chưa đủ: thay một sản phẩm bằng sản phẩm khác cùng giá vẫn đổi nghĩa vụ giao. Chỉ nhìn phiên bản giỏ cũng chưa đủ nếu thông tin nhận hàng, phương thức giao hoặc quyền ưu đãi được sửa ở ngoài giỏ.

BA cần bàn giao **hợp đồng tương đương nội dung**, chỉ rõ trường nào thay đổi sẽ tạo bản xác nhận khác và trường nào chỉ thuộc một lần truyền.

| Nhóm dữ kiện | Ví dụ trường có ý nghĩa | Tại sao thường phải tham gia đối chiếu? |
| :--- | :--- | :--- |
| Phạm vi bán | Cửa hàng, người bán nếu là sàn, đơn vị bán liên quan | Thay chủ thể cam kết và phạm vi quyền lợi |
| Hàng hóa | Biến thể, cấu hình tùy chọn, bộ hàng, quà đi kèm được chọn | Hai mặt hàng cùng giá không thay thế nhau |
| Lượng và đơn vị | Số lượng, quy cách bán, đơn vị tính | Hai hộp và hai sản phẩm lẻ không nhất thiết tương đương |
| Căn cứ giá | Bản báo giá, phiên bản được khách xác nhận, tiền tệ | Tránh biến báo giá mới thành bản gửi lại của giá cũ |
| Ưu đãi | Mã ưu đãi, quyền thành viên, lựa chọn dùng điểm nếu có | Thay quyền sử dụng hoặc giá trị nghĩa vụ |
| Thực hiện | Phương thức giao/nhận, điểm nhận, địa chỉ được xác nhận, lựa chọn dịch vụ | Thay phí, khả năng giao và cam kết dịch vụ |
| Thanh toán | Lựa chọn trả trước/COD hoặc phương thức theo hợp đồng | Có thể thay điều kiện chấp nhận và số tiền phải thu hộ |
| Chứng từ | Thông tin hóa đơn hoặc chủ thể xuất nếu áp dụng | Không được gắn chứng từ của nội dung mới vào đơn cũ |
| Lựa chọn có cam kết | Gói quà, thông điệp in trên sản phẩm, lịch giao khách chọn | Có thể thay công việc, phí và quyền được sửa |

Bảng này là điểm khởi đầu, không phải danh sách bắt buộc mọi trường ở mọi cửa hàng. Nếu một lựa chọn không tồn tại trong mô hình đang phân tích, không bịa thêm. Nếu tồn tại, phải chốt rõ nó nằm trong xác nhận mua hay một luồng cập nhật riêng.

### 4.2. Những dữ kiện không nên làm đổi ý định mua

Mã lần truyền, thời điểm thiết bị thử lại, ngôn ngữ hiển thị, dấu vết đo lường hoặc đường dẫn màn hình có thể thay mà ý định mua vẫn giữ nguyên. Đưa chúng vào so sánh cứng có thể khiến mọi lần thử lại đều bị báo xung đột.

Tuy nhiên, loại một trường khỏi so sánh **không có nghĩa được dùng giá trị mới để cập nhật đơn**. Ví dụ một trường ghi chú chỉ phục vụ hỗ trợ được quy định ngoài bản xác nhận thì bản gửi lại không được âm thầm sửa ghi chú của đơn qua cửa tạo đơn. Giao diện phải dùng đúng luồng ghi chú có quyền và lịch sử.

Nguyên tắc cần nghiệm thu là: **nếu giá trị không được so sánh, nó cũng không được trở thành lối đi tắt làm thay đổi tác động đã chốt**. Nếu không, hệ thống vừa nói hai bản là một ý định, vừa dùng bản thứ hai để thay nghĩa vụ của ý định thứ nhất.

### 4.3. Chuẩn hóa dữ liệu phải có giới hạn

Một số khác biệt chỉ là biểu diễn. Ví dụ danh sách hai dòng độc lập đổi thứ tự nhưng vẫn giữ cùng danh tính dòng, cùng biến thể, tùy chọn và số lượng có thể được coi là tương đương. Nhưng hai dòng cùng biến thể có thông điệp khắc khác nhau không được gộp thành một dòng có tổng số lượng.

| Hai bản nhận được | Kết luận theo giả định của bảng | Điều cần giữ |
| :--- | :--- | :--- |
| A và B đổi thứ tự trình bày, cùng mọi thuộc tính cam kết | Tương đương nếu thứ tự không mang nghĩa | Không tạo thêm tác động |
| Biến thể A có lượng `2` so với biểu diễn hợp lệ `2.0`, đơn vị sản phẩm nguyên | Có thể tương đương sau kiểm tra kiểu/đơn vị | Không chấp nhận lượng lẻ trái quy tắc |
| Cùng địa chỉ bằng hai mã sổ địa chỉ nhưng bản chụp thực tế khác | Không kết luận tương đương từ mã | So dữ kiện được xác nhận, không chỉ mã nguồn |
| Một dòng số lượng 2 so với hai dòng số lượng 1, mỗi dòng có khắc tên khác | Khác | Giữ tùy chỉnh và phạm vi từng dòng |
| Cùng tiền 500.000 nhưng một bản VND và một bản tiền tệ khác | Khác | Tiền tệ là dữ kiện nghiệp vụ |
| Mã ưu đãi khác chữ hoa/thường | Chỉ tương đương nếu luật mã công bố như vậy | Không tự áp dụng quy tắc viết thường toàn bộ |
| Ghi chú “không gọi trước” đổi thành “gọi trước” | Khác nếu là chỉ dẫn đã chốt trong xác nhận | Không xóa khoảng trắng hoặc từ ngữ làm mất nghĩa |

Không dùng quy tắc “xóa mọi khoảng trắng, sắp xếp tất cả rồi so” cho mọi trường. Chuẩn hóa là một quyết định nghiệp vụ theo kiểu dữ liệu và ý nghĩa, không phải mẹo để tăng tỷ lệ khớp.

### 4.4. Chữ ký nội dung là công cụ, không phải toàn bộ bằng chứng

Thiết kế có thể dùng dấu vân tay của bản nội dung đã chuẩn hóa để nhận diện nhanh. Đặc tả nghiệp vụ vẫn cần trả lời được bản nào được so, theo phiên bản hợp đồng nào và vì sao được xem là khác. Một chuỗi chữ ký không giải thích cho vận hành rằng khách đã đổi lượng áo từ 2 xuống 1.

Không ghi dữ liệu thẻ hoặc bí mật thanh toán vào chữ ký có thể hiển thị, log hoặc nội dung lỗi. Chỉ giữ tham chiếu được phép và dữ kiện cần thiết. Khi báo xung đột cho người mua, có thể nêu nhóm thay đổi an toàn như “hàng hoặc số lượng đã đổi”, không phải phát tán toàn bộ nội dung của yêu cầu cũ.

## 5. Bảng quyết định cho cùng khóa và nội dung đã thay đổi

Bảng dưới áp dụng sau khi đã xác minh người hỏi có quyền trong đúng phạm vi. “Khác” là khác theo hợp đồng tương đương, không chỉ khác chuỗi dữ liệu.

| Hồ sơ của khóa | Nội dung gửi lại | Kết quả được phép | Tác động lên đơn, tồn, ưu đãi và tiền |
| :--- | :--- | :--- | :--- |
| Chưa có ràng buộc | Bản hợp lệ đầu tiên | Ràng buộc bản và xử lý theo cửa chấp nhận | Chỉ tạo các tác động được phép của bản này |
| Đang xử lý | Tương đương bản gốc | Trả đang xử lý hoặc tiếp tục theo hồ sơ gốc | Không khởi tạo một quy trình độc lập thứ hai |
| Đang xử lý | Khác bản gốc | Báo xung đột, nêu yêu cầu gốc vẫn đang được xác minh | Không thay bản gốc, không hủy tự động, không giữ thêm |
| Đã chấp nhận đơn | Tương đương bản gốc | Trả tham chiếu/kết quả đơn đã có và thông tin hiện tại phù hợp | Không tạo lại đơn hoặc tác động tài chính |
| Đã chấp nhận đơn | Khác bản gốc | Báo xung đột; cung cấp đường xem đơn đã có nếu có quyền | Không sửa đơn bằng cửa tạo đơn |
| Đã từ chối sau ràng buộc, chưa có đơn | Tương đương bản gốc | Trả kết quả từ chối và căn cứ còn được phép hiển thị | Không tự thử lại với hàng/giá mới bằng cùng khóa |
| Đã từ chối sau ràng buộc, chưa có đơn | Khác bản gốc | Báo xung đột; có thể chuẩn bị xác nhận mới | Không phục sinh hồ sơ cũ thành bản mới |
| Đơn gốc đã hủy hoặc đã hoàn tất | Bất kỳ bản khác | Báo xung đột với lần xác nhận cũ | Không mở lại đơn hoặc đảo kết quả cũ |
| Không xác minh được kết quả lịch sử | Có hoặc không có khác biệt | Trả chưa xác định, mở đường tra cứu/đối soát | Không coi thiếu dữ liệu là bằng chứng chưa từng tạo đơn |

Đừng trả “thành công” đơn thuần ở nhánh khác nội dung, dù có kèm mã đơn cũ trong một trường nhỏ. Người mua phải phân biệt được **yêu cầu vừa gửi không được áp dụng** với **lần xác nhận trước đã có đơn**.

Đồng thời, đừng thông báo “không có đơn nào được tạo” khi chỉ biết bản mới bị từ chối. Đơn từ bản cũ có thể đã được chấp nhận và khoản thu có thể đang diễn ra. Thông điệp sai này thường dẫn khách mua lại thêm một lần.

## 6. Luồng xử lý nghiệp vụ cần đặc tả

### 6.1. Khi nhận một lần truyền

1. Xác minh quyền của người gửi đối với đúng cửa hàng và phạm vi mua.
2. Phân loại đây là truy vấn kết quả, gửi lại cùng lần xác nhận hay hành động mua mới đã được khách xác nhận.
3. Xác định khóa đầy đủ và bản dữ kiện gửi tới; không tự đọc giỏ hiện hành để thay bản gửi tới.
4. Nếu đã có bản ràng buộc, so theo hợp đồng tương đương đang áp dụng cho hồ sơ đó.
5. Nếu khác, kết thúc nhánh xung đột trước mọi tác động mới; ghi nhận lần truyền và nhóm khác biệt được phép lưu.
6. Nếu giống, trả trạng thái hoặc kết quả của hồ sơ gốc; khi kết quả đang tiến triển, dẫn người mua theo dõi đúng yêu cầu.
7. Nếu chưa có ràng buộc, nhận duy nhất một bản đầu tiên, sau đó xử lý điều kiện hàng, giá, quyền lợi và tiền theo chính sách.

Việc “nhận duy nhất” là yêu cầu về kết quả khi cạnh tranh. BA không cần chỉ định công nghệ khóa cơ sở dữ liệu, nhưng phải yêu cầu hai tiến trình không cùng nhìn thấy “chưa có” rồi chấp nhận hai bản khác nhau cho cùng khóa.

Sơ đồ dưới đặt nhánh xung đột trước tác động mua bán mới. Khi hai bản cùng cạnh tranh, cửa ràng buộc phải trả một bản thắng duy nhất; bản còn lại quay về so sánh với bản đã có, không cùng đi vào xử lý lần đầu.

```mermaid
flowchart TD
    A["Nhận khóa và bản xác nhận gửi tới"] --> B{"Đúng chủ thể và phạm vi?"}
    B -- "Không" --> X["Từ chối truy cập và không lộ hồ sơ"]
    B -- "Có" --> C{"Xác minh được lịch sử khóa?"}
    C -- "Không" --> U["Trả chưa xác định và tra cứu hoặc đối soát"]
    C -- "Có" --> D{"Đã có bản ràng buộc?"}
    D -- "Chưa" --> E["Chốt duy nhất một bản tại cửa ràng buộc"]
    E --> F["Kiểm tra và xử lý bản gốc theo chính sách"]
    D -- "Rồi" --> G["So theo hợp đồng tương đương của hồ sơ"]
    G --> H{"Tương đương bản gốc?"}
    H -- "Có" --> I["Trả hoặc tiếp tục hồ sơ gốc không tạo tác động lặp"]
    H -- "Không" --> J["Báo xung đột và giữ nguyên bản gốc cùng các tác động"]
    J --> K["Khách xem kết quả gốc trước khi chọn sửa hủy hoặc mua thêm"]
```

### 6.2. Kết quả khi phát hiện xung đột

Một kết quả đủ để giao diện xử lý có thể gồm:

```text
Loại kết quả: XUNG_DOT_NOI_DUNG_CUNG_KHOA
Bản vừa gửi: Không được áp dụng
Lần xác nhận gốc: Đã chấp nhận / Đang xử lý / Đã từ chối / Chưa xác minh
Hành động an toàn: Xem kết quả cũ hoặc tiếp tục xác minh
Thay đổi tiếp theo: Chỉ qua bước khách xác nhận riêng
```

Tên trường trên là mô hình nghiệp vụ, không bắt buộc một mã giao thức cụ thể. Quan trọng là các bên thống nhất cùng ý nghĩa và giao diện không chuyển xung đột thành “thử lại tự động với khóa mới”.

### 6.3. Điều không được làm trong nhánh xung đột

- Không giải phóng giữ hàng của đơn gốc chỉ vì bản mới ít hàng hơn.
- Không hủy lượt dùng mã ưu đãi cũ để nhường cho giỏ mới.
- Không khởi tạo một thanh toán theo tổng mới rồi chờ đối soát với tổng cũ.
- Không cập nhật địa chỉ, giao hàng, hóa đơn hoặc ghi chú đã chốt qua cửa tạo đơn.
- Không sửa trạng thái hồ sơ gốc thành thất bại chỉ để phản ánh bản gửi lại bị từ chối.
- Không xóa giỏ hiện hành của khách nếu giỏ đó đã chuyển sang một phiên bản mua khác.

Việc ghi nhật ký kỹ thuật cho bản xung đột không phải tác động mua bán mới. Nhưng nhật ký không nên chứa dữ liệu cá nhân hoặc thông tin thanh toán vượt mục đích kiểm chứng.

## 7. Ví dụ hoàn chỉnh: giảm số lượng sau khi phản hồi đặt hàng bị mất

### 7.1. Dữ kiện và chính sách của ca chính

Ca giả định chỉ có một người bán, tiền tệ VND. Các số tiền dưới đây đã gồm thuế; không có thuế cộng thêm, không có điểm thưởng và không có phí thanh toán. Phí giao cố định cho ca là 30.000 đồng, không đổi theo số kiện do kho tách.

Bản xác nhận `S-904-A`, dựa trên giỏ `C-904` phiên bản 12, có nội dung:

| Dòng | Hàng | Số lượng | Đơn giá | Tiền trước giảm |
| :--- | :--- | ---: | ---: | ---: |
| L1 | Áo, biến thể xanh cỡ M | 2 | 300.000 | 600.000 |
| L2 | Bình giữ nhiệt | 1 | 200.000 | 200.000 |
| Tổng | | 3 | | 800.000 |

Mã `U100` giảm 100.000 đồng khi tiền hàng đủ điều kiện ít nhất 750.000 đồng; chỉ dùng một lần cho một đơn được chấp nhận. Cả hai dòng đủ điều kiện. Ưu đãi được phân bổ theo giá trị trước giảm và giữ kết quả lúc đặt cho lần trả một phần trong ca này:

- L1 nhận 100.000 × 600.000 / 800.000 = 75.000 đồng; tiền hàng L1 còn 525.000 đồng.
- Mỗi áo có giá trị thực trả 262.500 đồng.
- L2 nhận 25.000 đồng; tiền hàng L2 còn 175.000 đồng.
- Tổng tiền hàng sau giảm là 700.000 đồng; cộng phí giao 30.000 thành **730.000 đồng**.

Khách chọn trả trước và địa chỉ đã xác nhận `ADDR-A`. Khóa lần xác nhận là `K-904`. Mô hình của cửa hàng là tạo đơn được chấp nhận sau khi kiểm tra hợp lệ và thiết lập quyền giữ hàng/ưu đãi; thanh toán tiếp tục theo hồ sơ đơn. Không kết luận đã thu tiền chỉ từ việc đã có đơn.

### 7.2. Diễn tiến thực tế

| Mốc | Sự kiện | Sự thật nghiệp vụ cần lưu |
| :--- | :--- | :--- |
| T0 | Khách xác nhận `S-904-A`, gửi `K-904` | Bản xác nhận gồm 2 áo, 1 bình, địa chỉ A và tổng khách đồng ý 730.000 |
| T1 | Hệ thống ràng buộc khóa với A | Không còn quyền thay bản gốc bằng một giỏ mới |
| T2 | Tạo đơn `O-904`, giữ 2 áo và 1 bình, ghi một lượt dùng U100 | Đây là đơn của A, không phải giỏ đang thay đổi sau đó |
| T3 | Khoản thu `PAY-904` thành công 730.000 | Có bằng chứng tiền độc lập; phản hồi đặt hàng chưa tới thiết bị |
| T4 | Khách giảm giỏ còn 1 áo và 1 bình, giỏ lên phiên bản 13 | Giỏ hiện hành là bản B, không sửa được A hoặc O-904 |
| T5 | Ứng dụng gửi `K-904` kèm B | Cùng khóa nhưng khác số lượng, điều kiện ưu đãi và tổng tiền |
| T6 | Hệ thống trả xung đột, chỉ ra lần trước đã có O-904 | B không được tạo đơn và không có tác động hàng/tiền mới |

Bản `S-904-B` có tiền hàng 500.000 đồng. Vì không đạt điều kiện 750.000, U100 không đủ điều kiện trong một giao dịch mới theo chính sách ca. Nếu khách xác nhận một giao dịch mới hợp lệ, tổng dự kiến của B là 500.000 + 30.000 = **530.000 đồng**, chưa xét mọi thay đổi khác tại thời điểm xác nhận mới.

Không được tính B là 430.000 chỉ vì A từng có quyền giảm 100.000. Cũng không được sửa O-904 xuống 530.000 qua bản gửi lại. Quyền lợi được chốt cho A và điều kiện cho B là hai câu hỏi độc lập.

### 7.3. Kết quả đúng ngay sau xung đột

| Sổ hoặc đối tượng | Kết quả đúng |
| :--- | :--- |
| Yêu cầu K-904 | Vẫn liên kết bản A và đơn O-904 |
| Đơn được chấp nhận | Một đơn O-904 chứa 2 áo và 1 bình |
| Giữ hàng của đơn | 2 áo và 1 bình, chưa tính các chuyển động sau đó |
| Lượt dùng ưu đãi | Một lượt U100 của O-904 |
| Thu thành công | Một khoản PAY-904, 730.000 đồng |
| Tác động do bản B xung đột | Không tạo đơn, không giữ thêm, không dùng mã, không khởi tạo thu mới |
| Giỏ hiện hành | Vẫn là phiên bản 13 với 1 áo và 1 bình; chưa được chấp nhận thành đơn qua K-904 |

Đây là lý do tiêu chí “đếm mã đơn bằng 1” chưa đủ. Một lỗi có thể không tạo thêm đơn nhưng vẫn tạo thêm một lệnh thu hoặc trừ thêm một lượt dùng mã. Phải đối chiếu từng sổ theo danh tính tác động, không chỉ tổng số đối tượng đầu đơn.

### 7.4. Giao diện cần nói gì?

Một thông báo phù hợp có thể là:

> Nội dung giỏ đã thay đổi nên lần gửi vừa rồi không được áp dụng. Lần xác nhận trước đã tạo đơn O-904 gồm 2 áo và 1 bình, tổng 730.000 đồng. Bạn có thể xem đơn đó trước khi quyết định sửa, hủy hoặc mua thêm.

Không viết “đặt hàng thất bại, hãy thử lại” vì lần trước đã có đơn. Không viết “đặt hàng thành công 530.000” vì bản B không được chấp nhận. Không tự đẩy người mua sang một nút đã chọn sẵn “tạo đơn mới”, đặc biệt khi còn rủi ro họ chỉ đang muốn sửa đơn cũ.

Giỏ hiện hành cần giữ dấu hiệu chưa được mua, nhưng không được tự động xóa hoặc phục hồi lượng theo A. Việc dọn giỏ sau đặt hàng phải gắn đúng phiên bản và đúng phần đã được chấp nhận, không dùng phản hồi cũ để xóa những gì khách vừa chỉnh.

### 7.5. Nếu khách thật sự chỉ muốn nhận một áo

Trong ca chính, khách xem O-904 và chọn **yêu cầu hủy một áo** qua luồng hủy riêng. Kho xác nhận phần đó chưa bàn giao và chấp thuận hủy. Chính sách riêng của ca cho phép giữ phân bổ gốc khi hủy một phần sau chấp nhận; không xét lại điều kiện ngưỡng U100 cho phần còn lại, không hoàn phí giao. Đây là giả định cần nêu rõ, không phải hệ quả tự nhiên của chống lặp.

Theo chính sách này:

- Giá trị áo hủy là 262.500 đồng từ phân bổ gốc.
- Một nghĩa vụ hoàn 262.500 được tạo; chỉ ghi đã hoàn khi có kết quả thành công của giao dịch hoàn.
- Sau khi hoàn thành công, thu ròng là 730.000 − 262.500 = **467.500 đồng**.
- Phần giữ lại gồm một áo 262.500, một bình 175.000 và phí 30.000: tổng **467.500 đồng**.
- Nếu phần áo chưa xuất, quyền giữ hàng được giải phóng đúng một áo theo quyết định hủy; giữ lại một áo và một bình.

Kết quả 467.500 không cần bằng 530.000 của một giao dịch mới B. Một bên là điều chỉnh đơn đã được chấp nhận theo chính sách giữ phân bổ; một bên là báo giá cho lần mua mới không đủ ngưỡng ưu đãi. Ép hai kết quả bằng nhau bằng cách chạy lại giỏ sẽ làm sai hợp đồng đã chốt.

Nếu cửa hàng lựa chọn chính sách thu hồi ưu đãi khi hủy, phải đặc tả lại toàn bộ quyền lợi và cách thu/hoàn phần chênh. Không được âm thầm đổi sang chính sách đó trong ca này hoặc lấy xung đột khóa làm lý do áp dụng lại ưu đãi.

### 7.6. Bốn quyết định thiết kế và một nhánh biên

1. **Giữ A bất biến:** mất phản hồi không làm mất ý nghĩa khách đã xác nhận gì; nội dung B không được thay A chỉ vì có cùng cart_id.
2. **Phân biệt lỗi của lần gửi với kết quả của lần mua:** B xung đột nhưng O-904 và khoản thu 730.000 vẫn tồn tại; giao diện phải giữ hai sự thật cùng lúc.
3. **Kiểm soát tác động độc lập:** một đơn duy nhất không chứng minh một lần giữ tồn, một lượt ưu đãi và một khoản thu; mỗi tác động có tham chiếu gốc và điều kiện chống lặp riêng.
4. **Tách thay đổi sau chấp nhận:** hủy một áo là một quyết định mới có quyền, trạng thái hàng và chính sách tiền riêng; không thực hiện bằng việc tái gửi cửa tạo đơn.

**Nhánh biên:** nếu T5 đến khi PAY-904 mới đang chờ, xung đột vẫn không cho phép khởi tạo thu 530.000. Màn hình nói đơn gốc đang chờ kết quả tiền. Nếu sau đó tiền 730.000 thành công, cập nhật đúng PAY-904; nếu thất bại cuối cùng, xử lý theo mô hình đơn gốc. Không coi trạng thái “chưa rõ” là quyền dùng bản B thay vào hồ sơ đã ràng buộc.

## 8. Giữ đúng hàng, ưu đãi và tiền khi từ chối bản mới

### 8.1. Giữ hàng không theo giỏ sống

Sau khi K-904 đã chấp nhận A, việc giỏ hiện hành bớt một áo không đồng nghĩa quyền giữ áo của O-904 bị giảm. Khách có thể đang chuẩn bị một giao dịch khác, hoặc giao diện có thể đã mở hai tab. Quyền giữ phải đổi theo sự kiện của đơn hoặc quy trình hết hạn được công bố, không theo bất kỳ lần sửa giỏ nào.

Với bản xung đột, cần kiểm chứng:

```text
Tác động giữ hàng mới do bản xung đột = 0
Tác động giải phóng hàng của đơn gốc do bản xung đột = 0
```

Một tác động giải phóng hợp lệ về sau phải truy về quyết định hủy, hết hạn hoặc kết quả khác đã chốt. Không gắn nó với lý do “giỏ bây giờ ít hơn”.

### 8.2. Quyền ưu đãi không được chuyển chủ ngầm

Bản mới có thể dùng mã khác, bỏ mã hoặc thay lựa chọn dùng điểm. Nếu cho bản mới ghi đè cùng khóa, lịch sử sẽ không còn trả lời được mã nào đã được giữ, mã nào đã tiêu và phần quyền nào cần trả khi hủy.

Đối với cùng khóa nhưng khác mã:

- Không dùng mã mới trên đơn cũ qua cửa tạo đơn.
- Không trả lượt mã cũ trước khi biết đơn gốc có bị hủy hợp lệ hay không.
- Không để một lần gửi lại tạo thêm sổ trừ điểm hoặc hoàn điểm.
- Không so chỉ số tổng giảm; hai quyền giảm cùng giá trị có thể có chủ sở hữu, hạn dùng và quy tắc hoàn khác nhau.

### 8.3. Nguồn thanh toán không giải quyết được xung đột mua hàng

Một tham chiếu thanh toán mới không làm bản B trở thành bản gửi lại hợp lệ. Ngược lại, đổi phương thức từ trả trước sang COD có thể thay rủi ro và điều kiện nhận đơn, nên không được tự áp dụng chỉ vì tổng tiền không đổi.

Khi có tiền đến cho bản gốc nhưng hàng không còn được phép giao, cần một nhánh giải quyết tiền và đơn có bằng chứng. Không cố “dùng khoản tiền đó” cho giỏ mới để làm sạch lỗi. Việc chuyển giá trị giữa nghĩa vụ khác nhau, nếu cửa hàng có hỗ trợ, phải là nghiệp vụ riêng có chấp thuận và đối chiếu, không nằm trong xử lý gửi lại.

## 9. Cạnh tranh, nhiều thiết bị và kết quả đến muộn

### 9.1. Hai bản khác nhau cùng đến khi chưa có hồ sơ

Thiết bị A gửi khóa K với hai áo; thiết bị B gửi cùng K với một áo. Yêu cầu cần nghiệm thu là **chỉ một bản được ràng buộc**, bản còn lại nhận xung đột. Không được để hai bản cùng qua kiểm tra “khóa chưa tồn tại”.

Bản được ràng buộc trước theo cửa quyết định của hệ thống là bản có hiệu lực, không phải bản có đồng hồ thiết bị sớm hơn hoặc bản có tổng nhỏ hơn. Nếu việc nào thắng ảnh hưởng trải nghiệm, phải có bằng chứng quyết định để vận hành giải thích. BA không hứa thứ tự tuyệt đối giữa các thiết bị mà hệ thống không bảo đảm.

### 9.2. Giỏ mới thay đổi sau khi yêu cầu đã được tiếp nhận

Nếu cửa xử lý bất đồng bộ lấy `cart_id` rồi đọc giỏ nhiều phút sau, nó có thể vô tình mua B dù khách đã xác nhận A. Đây không còn là lỗi so khóa ở đầu vào mà là lỗi sử dụng dữ kiện ở phía sau.

Hợp đồng cần yêu cầu mọi bước quyết định của yêu cầu gốc sử dụng bản đã ràng buộc hoặc dữ kiện bất biến tương đương, không đọc giỏ hiện hành để thay thế. Kiểm tra lại tồn hoặc tính hợp lệ vẫn được phép theo chính sách; nhưng kết quả là chấp nhận, từ chối hoặc yêu cầu xác nhận lại bản A, không tự đổi A thành B.

### 9.3. Phản hồi cũ tới sau khi khách đã chỉnh giỏ

Phản hồi thành công của A có thể đến sau khi màn hình đang hiển thị B. Giao diện phải gắn phản hồi với khóa và bản xác nhận A. Không tô trạng thái “đã mua” lên B chỉ vì nó là giỏ đang mở.

Một thao tác an toàn là hiển thị kết quả A cùng nội dung tóm tắt; giữ B là giỏ chưa chấp nhận. Mọi việc xóa dòng, giảm số lượng hoặc chọn lại ưu đãi trong giỏ phải kiểm tra đúng phiên bản và phạm vi, tránh xóa nhầm hàng khách vừa thêm để mua tiếp.

### 9.4. Sản phẩm cuối và khoản thu muộn

Ca độc lập: sản phẩm Z còn một đơn vị dành cho bán. K-A đã hết quyền giữ hợp lệ trước khi tiền đến; K-B sau đó giữ được đơn vị cuối theo chính sách. Khách của K-A sửa giỏ và gửi lại K-A.

Các ranh giới vẫn giữ nguyên:

- Nếu bản mới khác bản đã ràng buộc, trả xung đột; không cướp quyền giữ của K-B.
- Khoản thu muộn của K-A không tự khôi phục đơn hoặc quyền giữ cũ.
- Tiền đến phải được xác minh và đưa vào luồng hoàn hoặc xử lý ngoại lệ của chính nghĩa vụ cũ.
- Một lần mua mới được khách xác nhận bằng khóa mới vẫn phải kiểm tra tồn; không thể thành công chỉ vì đã từng có tiền cho K-A.

Chống lặp không tạo thêm hàng. Sửa giỏ cũng không tạo quyền ưu tiên đối với hàng đã thuộc một cam kết hợp lệ khác.

### 9.5. Khi dữ liệu chống lặp hết hạn

Không đồng nhất thời hạn giữ phản hồi nhanh với thời hạn nghĩa vụ đơn hàng. Nếu hồ sơ nhanh không còn nhưng đơn vẫn tồn tại, việc không tìm thấy khóa ở một nơi không chứng minh chưa có đơn.

Đặc tả cần chốt cách tra cứu liên kết lâu dài, điều kiện sử dụng lại khóa và hành vi với kết quả chưa xác minh. Không cho phép hệ thống xóa bằng chứng rồi coi bản khác dùng lại khóa là một yêu cầu chưa từng thấy. Nếu không đủ bằng chứng tự giải, báo chưa xác định và đưa vào quy trình đối soát thay vì tạo đơn mới theo phỏng đoán.

## 10. Chọn đúng luồng tiếp theo sau xung đột

| Ý định thật của khách | Điều phải làm trước | Luồng phù hợp |
| :--- | :--- | :--- |
| Chỉ muốn biết lần trước đã thành công chưa | Tra kết quả A theo quyền hợp lệ | Theo dõi hoặc xem đơn gốc |
| Muốn thay một phần của đơn đã có | Xác định đơn, phần lượng, trạng thái và quyền sửa | Sửa/hủy có kiểm tra điều kiện, không tái gửi tạo đơn |
| Muốn bỏ toàn bộ lần trước và mua giỏ mới | Giải quyết khả năng hủy và nghĩa vụ hàng/tiền của đơn cũ | Hủy theo chính sách, rồi khách xác nhận mua mới nếu vẫn muốn |
| Muốn mua thêm thật sự | Hiển thị đủ thông tin để tránh nhầm với gửi lại | Tạo lần xác nhận mới, khóa mới và kiểm tra hiện tại |
| Không xác minh được lần trước | Giữ kết quả chưa rõ, không khuyến khích thử mới mù | Tra cứu/đối soát, trả lời rõ giới hạn |
| Yêu cầu gốc đã bị từ chối chắc chắn, không còn tác động chưa xử lý | Cho khách xem lý do và dữ kiện mới | Xác nhận bản mới như lần mua mới |

**Không tạo khóa mới chỉ để làm biến mất lỗi xung đột.** Tạo khóa mới là tuyên bố có một lần xác nhận khác; nếu người mua chưa hiểu đơn cũ đã tồn tại, hành vi tự động này có thể biến một sự cố kết nối thành hai đơn đều hợp lệ.

Nếu khách yêu cầu thay địa chỉ nhưng đơn đã bàn giao, phải áp dụng điều kiện thay địa chỉ hoặc quy trình ngoại lệ của đơn đó. Việc dữ kiện địa chỉ mới khiến bản tạo đơn xung đột không có nghĩa khách được đổi địa chỉ bất kể trạng thái thực hiện.

Với thanh toán lại cho cùng đơn sau một lần thử thất bại, phải đi qua nghiệp vụ thanh toán của đơn, có danh tính lần thử và giới hạn tiền. Không dùng một yêu cầu tạo đơn với giỏ “gần giống” để tạo đường thanh toán thay thế.

## 11. Dữ liệu và màn hình để giải thích được quyết định

### 11.1. Hồ sơ tối thiểu cho vận hành

| Nhóm bằng chứng | Cần trả lời được câu hỏi nào? |
| :--- | :--- |
| Phạm vi và chủ thể | Ai có quyền hỏi hoặc tác động, tại cửa hàng nào? |
| Khóa, bản xác nhận và hợp đồng so sánh | Khóa đã ràng buộc với bản nào và theo cách so nào? |
| Mốc tiếp nhận và điểm quyết định | Đã qua điểm ràng buộc/chấp nhận hay chưa? |
| Kết quả và tham chiếu đơn | Có đơn hay chưa, đơn nào, kết quả còn đang xử lý không? |
| Liên kết giữ hàng | Phần lượng nào đang giữ, đã giải phóng hoặc đã bàn giao? |
| Liên kết quyền lợi | Mã/điểm nào đã giữ hoặc dùng, có trả quyền không? |
| Liên kết tiền | Khoản thu/hoàn nào của nghĩa vụ nào, trạng thái xác minh gì? |
| Lần truyền xung đột | Bản nào không được áp dụng và khác ở nhóm dữ kiện nào? |
| Hành động sau xung đột | Khách xem đơn, yêu cầu sửa, hủy hay xác nhận mua thêm? |

Không cần hiển thị mọi trường cho mọi vai trò. Nhân viên xử lý số lượng có thể không cần thấy toàn bộ địa chỉ hoặc tham chiếu tiền đầy đủ. Khách chỉ được xem dữ kiện của mình; khóa không phải mã chia sẻ công khai hồ sơ.

### 11.2. Ví dụ bản ghi nghiệp vụ của ca K-904

```text
Yêu cầu gốc:
  Phạm vi: cửa hàng SHOP-A, người mua BUYER-904, tạo đơn
  Khóa xác nhận: K-904
  Bản ràng buộc: S-904-A, giỏ C-904 phiên bản 12
  Hợp đồng so sánh: CONFIRMATION-1
  Kết quả chấp nhận: O-904
  Tiền đã chốt: 730.000 VND
  Giữ hàng: HOLD-904, L1 = 2, L2 = 1
  Quyền ưu đãi: USE-904, U100 = 1 lượt
  Khoản thu: PAY-904, thành công 730.000 VND

Lần truyền sau:
  Bản gửi: S-904-B, giỏ C-904 phiên bản 13
  Khóa gửi: K-904
  Khác biệt: số lượng L1, điều kiện U100, tổng xác nhận
  Quyết định: xung đột; B không được áp dụng
  Đơn mới / giữ mới / dùng mã mới / khoản thu mới: không có
  Tham chiếu người mua được xem: O-904, sau kiểm tra quyền
```

Lịch sử xung đột không được làm trạng thái của yêu cầu gốc chuyển từ “đã chấp nhận” sang “lỗi”. Có thể có kết quả riêng cho từng lần truyền trong khi hồ sơ lần xác nhận gốc giữ đúng kết quả nghiệp vụ của nó.

### 11.3. Ba màn hình thường cần phân biệt

- **Màn hình giỏ:** trình bày B và nói rõ B chưa được chấp nhận thành đơn qua lần gửi vừa rồi. Không kế thừa dấu thành công của A.
- **Màn hình kết quả đặt hàng:** trình bày A, O-904 và trạng thái tiền có bằng chứng. Nếu người mua đang xem B, cần gọi rõ sự khác biệt chứ không chỉ điều hướng im lặng.
- **Màn hình vận hành:** cho tra từ khóa tới bản ràng buộc, đơn và các tác động; nêu lần xung đột là một lần truyền không áp dụng, không phải đơn bị mất cần tạo bù.

Báo cáo theo dõi nên tách số lần truyền, số xung đột, số lần xác nhận và số đơn được chấp nhận. Tỷ lệ xung đột cao có thể phản ánh giao diện tái dùng khóa sai hoặc phản hồi chậm; không nên “sửa số đẹp” bằng cách bỏ kiểm tra nội dung.

## 12. Tiêu chí nghiệm thu theo kết quả quan sát được

Các ca dưới dùng hợp đồng ràng buộc của bài, không suy ra một lựa chọn kỹ thuật cụ thể.

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| AC01 | K chưa được ràng buộc, A hợp lệ | Tiếp nhận A để xử lý | K chỉ gắn với A; có một hồ sơ lần xác nhận |
| AC02 | K đang xử lý A | Nhận lại K và A tương đương | Trả trạng thái gốc; không tạo quy trình mua độc lập |
| AC03 | K đang xử lý A | Nhận K và B khác số lượng | B nhận xung đột; A không bị ghi đè hoặc hủy ngầm |
| AC04 | A đã tạo O và thu tiền | Nhận K và B có tổng nhỏ hơn | Không tạo thu theo tổng B và không sửa tổng O |
| AC05 | A có 2 áo và 1 bình | B thay bình bằng hàng khác cùng giá, cùng tổng | Vẫn nhận diện khác nội dung, không chỉ so tổng tiền |
| AC06 | Các dòng chỉ đổi thứ tự, không đổi thuộc tính cam kết | Nhận cùng K | Xử lý tương đương theo hợp đồng, không báo sai xung đột |
| AC07 | A và B cùng cart_id nhưng khác phiên bản và số lượng | Nhận cùng K | Không dùng cart_id để bỏ qua thay đổi |
| AC08 | A và B cùng hàng/tiền nhưng khác địa chỉ đã xác nhận | Nhận cùng K | Xung đột hoặc luồng thay địa chỉ riêng đúng hợp đồng; không đổi ngầm |
| AC09 | A dùng mã X, B dùng mã Y cùng số tiền giảm | Nhận cùng K | Không coi cùng tiền giảm là cùng quyền lợi; không dùng thêm hoặc trả mã |
| AC10 | Hai bản khác nhau cùng cạnh tranh cho K chưa có | Cả hai đi tới điểm ràng buộc | Chỉ một bản có hiệu lực, bản kia xung đột; không hai bộ tác động |
| AC11 | O đã chấp nhận A, giỏ chuyển sang B | Phản hồi A tới muộn | Hiển thị đúng O/A; không đánh dấu B đã mua hoặc xóa nhầm giỏ B |
| AC12 | A đã từ chối sau ràng buộc | Gửi B bằng K | Không đổi hồ sơ từ chối thành đơn mới; cần lần xác nhận mới |
| AC13 | O đã hủy, một phần tiền còn đang hoàn | Gửi K với giỏ đã sửa | Không phục sinh O hoặc bù tiền bằng cách tạo đơn từ B |
| AC14 | Người hỏi không có quyền với K trong phạm vi gốc | Gửi K và bất kỳ nội dung nào | Không lộ bản gốc, đơn, địa chỉ hoặc chi tiết khác biệt |
| AC15 | PAY gốc chưa rõ kết quả | B dùng K gây xung đột | Không khởi tạo khoản thu mới; có đường theo dõi PAY gốc |
| AC16 | Khoản thu muộn xuất hiện sau hết quyền giữ hàng | Khách gửi K với nội dung mới | Không lấy hàng đã giữ cho khách khác; xử lý tiền theo nghĩa vụ gốc |
| AC17 | Hồ sơ tra cứu nhanh đã hết hạn nhưng chưa xác minh lịch sử | Có lần dùng K khác nội dung | Không mặc định chưa có đơn để tạo lại; trả chưa xác minh/đối soát |
| AC18 | Khách đã xem O và xác nhận mua thêm B | Tạo lần xác nhận với khóa mới | Kiểm tra hàng/giá/ưu đãi hiện tại; không bảo đảm thành công nhờ A |

Với các ca có xung đột, nghiệm thu cả **không thêm** lẫn **không sửa/không giải phóng sai**. Không thêm một giữ hàng mới nhưng lại xóa giữ hàng cũ vẫn là sai.

Đối với ca chính, bộ đối chiếu ngay sau T6 phải cho thấy một O-904, giữ 2 áo/1 bình, một USE-904, một PAY-904 thành công 730.000 và không có tác động từ B. Chỉ sau quyết định hủy hợp lệ mới đổi lượng giữ và tạo nghĩa vụ hoàn 262.500.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong vận hành | Cách sửa cụ thể |
| :--- | :--- | :--- |
| “Cùng khóa thì trả thành công” mà không kiểm tra nội dung | Khách tưởng mua giỏ mới, kho giao giỏ cũ | Tách tương đương và xung đột; nêu bản vừa gửi không được áp dụng |
| Chỉ so cart_id hoặc tổng tiền | Bỏ lọt đổi biến thể, lượng, người bán, địa chỉ hoặc quyền ưu đãi | Định nghĩa tập dữ kiện cam kết và ca thử cùng tiền khác hàng |
| Lấy giỏ hiện hành để tiếp tục yêu cầu cũ | Mua hàng khác với bản khách đã xác nhận | Lưu và dùng bản ràng buộc; kiểm tra lại không có nghĩa thay nội dung |
| Tự cấp khóa mới sau lỗi xung đột | Tạo thêm một đơn có vẻ hợp lệ khi khách chỉ muốn thử lại | Yêu cầu xác minh lần trước và làm rõ ý định sửa hay mua thêm |
| Ghi đè bản cũ vì chưa tạo đơn | Mất lịch sử, tác động đang xử lý có thể thuộc bản khác | Chốt điểm ràng buộc; đã ràng buộc thì bản khác phải xung đột |
| Đổi trạng thái yêu cầu gốc sang lỗi khi bản gửi lại xung đột | Vận hành tưởng đơn chưa có và tạo bù hoặc thu lại | Lưu kết quả từng lần truyền riêng, giữ trạng thái gốc đúng bằng chứng |
| Trừ lượng giữ theo giỏ mới | Đơn cũ vẫn hứa giao nhưng mất hàng; khách khác có thể mua mất | Chỉ đổi giữ qua quyết định hợp lệ của đơn |
| Chỉ chống trùng đơn, không đối chiếu mã và tiền | Một đơn nhưng hai lượt ưu đãi hoặc hai khoản thu | Nghiệm thu từng tác động bằng tham chiếu và giới hạn riêng |
| Chuẩn hóa mọi chuỗi như nhau | Gộp nhầm địa chỉ, lời khắc hoặc lựa chọn dịch vụ khác nghĩa | Chuẩn hóa có kiểu dữ liệu, có hợp đồng và dữ kiện minh họa |
| Coi khóa là quyền truy cập | Người đoán được khóa xem được nội dung của khách khác | Kiểm tra chủ thể và phạm vi trước khi trả bằng chứng |
| Trả “không tạo đơn” vì bản B không được áp dụng | Khách đặt mới dù O của A đã có và tiền đã thu | Phân biệt tác động của bản B với kết quả của lần xác nhận A |
| Hết hạn bản ghi nhanh thì coi khóa chưa từng dùng | Tạo lại đơn hoặc mất cơ sở từ chối bản khác | Có chính sách lưu liên kết và nhánh chưa xác minh lịch sử |

## Bài thực hành

Các bài dưới là những ca độc lập, không cộng tiền, số lượng hoặc quyền mã giữa các bài. Mọi số tiền dùng đơn vị đồng Việt Nam; không có thuế hoặc phụ phí cộng thêm ngoài dữ kiện đã nêu. Người học nên tự lập bảng quyết định trước khi mở phần đối chiếu.

### Bài 1. Cùng tổng tiền nhưng không cùng nội dung

Một lần xác nhận A gồm hai dòng X có danh tính riêng, mỗi dòng một sản phẩm giá 200.000 đồng, không có phí hay giảm giá. Khóa `K-EX1` đã ràng buộc với A nhưng đang kiểm tra tồn. Bản B gửi cùng khóa gồm một sản phẩm Y giá 400.000 đồng. Bản C chỉ đổi thứ tự hai dòng có danh tính riêng của A, mọi thuộc tính và số lượng giữ nguyên; hợp đồng của cửa hàng không coi thứ tự trình bày là dữ kiện cam kết.

**Yêu cầu đầu ra:**

1. Quyết định riêng cho B và C, kèm lý do.
2. Nêu tác động được phép lên đơn, giữ hàng và tiền ở mỗi bản gửi lại.
3. Nêu một thông điệp có thể gây hiểu nhầm cần tránh.

<details>
<summary>Tự đối chiếu bài 1</summary>

- B khác vì nghĩa vụ giao hai X không bằng một Y dù cùng 400.000. B nhận xung đột, không được áp dụng, không tạo thêm giữ hàng hoặc lệnh thu và không làm yêu cầu A bị hủy.
- C tương đương theo giả định thứ tự không mang nghĩa. Trả trạng thái đang kiểm tra của A, không khởi tạo lần mua thứ hai.
- Nếu A cuối cùng không đủ tồn, kết quả của A vẫn là từ chối bản hai X; không tự thử chấp nhận Y từ B.
- Tránh “đặt thành công 400.000” cho B hoặc “đặt hàng thất bại, chưa có đơn” khi chưa biết kết quả A. Phải phân biệt bản B bị từ chối với yêu cầu A đang xử lý.

</details>

### Bài 2. Ưu đãi gốc và một lần hủy sau xung đột

Ca độc lập `O-EX2` đã được chấp nhận từ bản A: hai sản phẩm P giá 250.000/sản phẩm, một Q giá 100.000, giảm cấp đơn 60.000 phân bổ theo giá trước giảm, phí giao 20.000. Đã thu đủ một lần. Chính sách ca giữ phân bổ gốc sau hủy một phần, không hoàn phí giao.

Khách sửa giỏ còn một P và một Q, gửi lại cùng khóa. Bản mới bị xung đột. Sau khi xem đơn cũ, khách gửi yêu cầu hủy riêng một P; kho chấp thuận vì chưa bàn giao, một giao dịch hoàn đúng giá trị được duyệt hoàn thành công. Yêu cầu hủy và thông báo hoàn sau đó đều được gửi lại cùng nội dung.

**Yêu cầu đầu ra:**

1. Tính số đã thu, phân bổ giảm cho mỗi P và Q.
2. Tính khoản hoàn và thu ròng sau khi hủy thành công.
3. Lập bảng tác động do bản giỏ xung đột so với tác động do quyết định hủy.
4. Nêu kết quả của các bản gửi lại sau cùng.

<details>
<summary>Tự đối chiếu bài 2</summary>

Tiền hàng gốc là 2 × 250.000 + 100.000 = 600.000. Mức giảm 60.000 tương đương 10% cơ sở phân bổ: mỗi P nhận 25.000, Q nhận 10.000. Giá trị thực trả mỗi P là 225.000, Q là 90.000. Tiền hàng sau giảm 540.000, cộng phí 20.000 nên đã thu **560.000 đồng**.

Bản giỏ mới xung đột không thay đơn, không giải phóng P, không trả lượt ưu đãi, không khởi tạo khoản thu hay hoàn. Chỉ quyết định hủy riêng có quyền mới giải phóng đúng một P chưa xuất và tạo nghĩa vụ hoàn **225.000 đồng**. Sau khi giao dịch hoàn thành công, thu ròng là 560.000 − 225.000 = **335.000 đồng**; bằng P còn giữ 225.000 + Q 90.000 + phí 20.000.

| Phạm vi đối chiếu | Bản giỏ xung đột | Quyết định hủy riêng đã được chấp thuận |
| :--- | :--- | :--- |
| Cam kết đơn | Không thay hai P và một Q của bản gốc | Giữ lịch sử đặt hai P; ghi hủy đúng một P, còn phải thực hiện một P và một Q |
| Giữ hàng | Không giữ thêm hoặc giải phóng theo giỏ mới | Giải phóng đúng một P chưa xuất theo quyết định hủy |
| Phân bổ ưu đãi | Không cấp lại, trả hoặc xét lại quyền qua cửa tạo đơn | Giữ phân bổ gốc: mỗi P 25.000 và Q 10.000 theo chính sách ca |
| Tiền | Không phát sinh thu hoặc hoàn do xung đột | Một nghĩa vụ hoàn 225.000; khi thành công, tổng hoàn 225.000 và thu ròng 335.000 |

Yêu cầu hủy gửi lại không hủy thêm P thứ hai hoặc tạo nghĩa vụ hoàn mới. Thông báo thành công lặp của cùng giao dịch không cộng hoàn lần hai. Bài không cung cấp chính sách cho một lần mua mới, nên không cần và không được tự tính lại ưu đãi của giỏ mới để sửa kết quả hủy.

</details>

### Bài 3. Hai thiết bị, một khóa và khoản thu chưa rõ

Thiết bị A gửi khóa `K-EX3` với ba đơn vị M. Hồ sơ đã ràng buộc A, tạo O-A và quyền giữ ba M; khoản thu PA đang chờ, chưa có bằng chứng thành công. Thiết bị B đang hiển thị một M và gửi cùng K. Có một bản tin từ bên thanh toán tới sau, xác nhận chính PA thành công. Không có yêu cầu hủy hoặc sửa đơn hợp lệ nào.

**Yêu cầu đầu ra:**

1. Lập kết quả cho bản gửi từ B trước khi PA có kết quả.
2. Nêu trạng thái phải giữ khi PA thành công và những điều không được suy ra.
3. Viết ba tiêu chí Given–When–Then về nội dung, giữ hàng và tiền.
4. Nêu thông tin giao diện cần cho khách để không mua trùng.

<details>
<summary>Tự đối chiếu bài 3</summary>

B nhận xung đột với lần xác nhận đang có; một M trên thiết bị B không thay ba M của A. O-A và quyền giữ ba M vẫn theo hồ sơ gốc. Không khởi tạo khoản thu PB để “thử với số mới”.

Khi PA được xác nhận thành công, ghi tiền của PA cho O-A theo đúng số tiền và nguồn chứng minh. Bản tin này không chứng minh khách vừa mua bản một M, không tự đổi quyền giữ hoặc tạo O-B.

Ba tiêu chí mẫu:

- Given K đã gắn với ba M, When nhận cùng K với một M, Then kết quả là xung đột và bản ràng buộc vẫn là ba M.
- Given giữ ba M của O-A còn hiệu lực, When xử lý bản xung đột, Then không giải phóng hai M và không thêm quyền giữ khác.
- Given PA đang chờ, When nhận xác nhận thành công và sau đó nhận lại cùng kết quả, Then ghi đúng một khoản thu PA; không có khoản thu mới do B hoặc do thông báo lặp.

Giao diện cần chỉ ra bản một M không được áp dụng, lần trước đã có O-A với ba M và trạng thái PA đang chờ hoặc đã thành công theo bằng chứng. Mời khách xem đơn trước khi chọn luồng sửa/hủy hoặc chủ động mua thêm; không tự cấp khóa mới.

</details>

### Bài 4. Thiết kế hợp đồng cho thay đổi ngoài giỏ

Một cửa hàng cho khách chọn sản phẩm trong giỏ và chọn giao/nhận ở bước xác nhận. Khóa `K-EX4` đã gắn với một áo, nhận tại điểm P1, tổng 300.000 đồng, trả trước; chưa có đơn được chấp nhận nhưng đang xử lý. Khách đổi sang giao tận nhà A2 với phí 25.000; cart_id và phiên bản giỏ sản phẩm không đổi. Một nhân viên đề xuất chỉ so cart_id, phiên bản giỏ và số lượng để cho bản mới tiếp tục vì “chưa có đơn nên sửa được”.

**Yêu cầu đầu ra:**

1. Đánh giá đề xuất và đưa ra quyết định cho bản mới theo hợp đồng ràng buộc của bài.
2. Đề xuất tối thiểu sáu nhóm dữ kiện cần xem xét trong hợp đồng tương đương.
3. Thiết kế kết quả trả về và hành động tiếp theo khi kết quả yêu cầu gốc vẫn chưa rõ.
4. Nêu ít nhất bốn bằng chứng nghiệm thu ngăn phát sinh hàng/tiền/ưu đãi ngoài ý muốn.

<details>
<summary>Tự đối chiếu bài 4</summary>

Đề xuất sai vì bản ràng buộc không chỉ là giỏ sản phẩm. Chuyển từ nhận tại P1 sang giao A2 thay phương thức thực hiện, địa chỉ, phí và tổng khách đồng ý. K đã ràng buộc, nên bản mới xung đột dù chưa có đơn được chấp nhận; không cập nhật bản gốc chỉ vì cửa chấp nhận chưa xong.

Sáu nhóm tối thiểu nên xem xét là phạm vi bán/chủ thể; hàng và tùy chọn; số lượng/đơn vị; căn cứ giá và tiền tệ; quyền ưu đãi/điểm; thực hiện và thanh toán. Với cửa hàng này, phương thức nhận, điểm nhận/địa chỉ và phí được xác nhận phải hiện diện trong bản cam kết hoặc tham chiếu bất biến có cùng ý nghĩa. Nếu có hóa đơn hay gói dịch vụ riêng thì bổ sung đúng phần đó.

Kết quả nêu bản giao A2 không được áp dụng và yêu cầu nhận tại P1 còn đang xử lý. Hành động tiếp theo là theo dõi/tra cứu kết quả gốc. Không tự tạo khóa mới. Nếu khách muốn bỏ P1, cần xác minh gốc rồi đi theo luồng hủy/sửa được phép hoặc xác nhận mua mới có chủ ý.

Bằng chứng nghiệm thu có thể gồm: K vẫn trỏ bản P1; không phát thêm công việc giao A2; không tạo khoản thu 325.000 trong nhánh xung đột; không sửa phí hoặc tổng của hồ sơ gốc; không nhân lượt ưu đãi nếu có; quyền giữ hàng chỉ thuộc lần xác nhận gốc; nhật ký phân biệt bản xung đột với kết quả chấp nhận gốc. Một phản hồi tới muộn phải gắn P1 và bản gốc, không đánh dấu A2 đã mua.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai yêu cầu cùng `cart_id` và cùng tổng tiền vẫn có thể là hai bản xác nhận khác nhau?
2. Vì sao loại mã lần truyền khỏi hợp đồng tương đương không có nghĩa được lấy các trường ngoài so sánh để cập nhật đơn?
3. Nếu chưa có đơn nhưng khóa đã ràng buộc, người mua đổi địa chỉ đã xác nhận thì có được ghi đè hồ sơ không? Vì sao?
4. Tại sao bản B nhận xung đột không cho phép giao diện kết luận rằng lần xác nhận A chưa tạo đơn hoặc chưa thu tiền?
5. Khi hai bản khác nhau cùng dùng một khóa chưa có hồ sơ, cần nghiệm thu điều gì ngoài việc cuối cùng chỉ thấy một mã đơn?
6. Vì sao tiền còn lại sau hủy hợp lệ của O-904 là 467.500 đồng, trong khi báo giá cho bản mua mới B có thể là 530.000 đồng?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Giỏ có thể đã đổi hàng, lượng, tùy chọn hoặc phương thức giao mà vẫn giữ mã và tổng. Phải so các dữ kiện cam kết cùng phạm vi của bản khách đã xác nhận; hai hàng khác nhau cùng giá không tạo cùng nghĩa vụ giao.
2. Mã lần truyền chỉ nhận diện một lần gửi, nên thay nó không tạo ý định mua mới. Các trường ngoài so sánh cũng không được trở thành cửa sửa ngầm: nếu muốn cập nhật một ghi chú hoặc thuộc tính khác, phải dùng luồng có quyền và lịch sử riêng phù hợp.
3. Không theo hợp đồng của bài. Ràng buộc đã cố định bản xác nhận dù cửa chấp nhận đơn chưa xong; đổi địa chỉ có thể đổi phí và khả năng giao. Trả xung đột, tiếp tục xác minh A, rồi xử lý ý định thay đổi qua đúng luồng thay vì biến A thành B.
4. Xung đột chỉ nói B không được áp dụng. A có thể đang xử lý, đã có đơn hoặc đã thu tiền; những sự thật ấy phải đọc từ hồ sơ và bằng chứng gốc. Thông điệp kết luận sai dễ thúc khách xác nhận mua thêm một đơn ngoài ý muốn.
5. Chỉ một bản được ràng buộc tại cửa quyết định, bản kia xung đột; bản thua không tạo thêm hoặc sửa sai quyền giữ hàng, lượt ưu đãi và lệnh thu. Phải kiểm từng tác động cùng tham chiếu nguồn, vì một mã đơn vẫn có thể đi kèm hai lượt dùng mã hoặc hai khoản thu.
6. O-904 là cam kết đã chấp nhận với phân bổ giảm gốc: áo hủy được hoàn 262.500, nên 730.000 trừ 262.500 còn 467.500. B là lần mua mới có tiền hàng 500.000, không đủ ngưỡng U100 và cộng phí 30.000. Chính sách giữ phân bổ khi hủy của ca làm hai kết quả hợp lệ khác nhau; không chạy lại B để sửa giá lịch sử O-904.

</details>

## Checklist nghiệm thu

- [ ] Xác định đầy đủ cửa hàng, chủ thể có quyền, loại nghiệp vụ và khóa của một lần xác nhận.
- [ ] Chỉ rõ điểm ràng buộc khóa; phân biệt từ chối trước ràng buộc, đang xử lý và kết quả sau ràng buộc.
- [ ] Giữ bản xác nhận gốc bất biến, không đọc giỏ hiện hành để thay dữ kiện ở bước xử lý sau.
- [ ] Liệt kê tập dữ kiện cam kết và phiên bản hợp đồng tương đương, kể cả lựa chọn giao hoặc thanh toán nằm ngoài giỏ sản phẩm.
- [ ] Thử cùng tổng tiền nhưng khác hàng, cùng giỏ nhưng khác lượng hoặc địa chỉ, và chỉ đổi thứ tự dòng không mang nghĩa.
- [ ] Chứng minh hai bản cạnh tranh chỉ ràng buộc một bản; bản còn lại không tạo hoặc thay tác động mua bán.
- [ ] Với bản xung đột, đối chiếu cả không giữ thêm lẫn không giải phóng sai hàng của đơn gốc.
- [ ] Đối chiếu riêng lượt mã, điểm nếu có, lệnh thu và khoản thu theo tham chiếu; một mã đơn không che được tác động lặp.
- [ ] Phản hồi nói rõ bản vừa gửi không được áp dụng và kết quả A theo bằng chứng, không hứa chưa có đơn khi chưa xác minh.
- [ ] Phản hồi cũ gắn đúng bản xác nhận, không đánh dấu giỏ mới đã mua hoặc xóa nhầm dữ kiện khách vừa sửa.
- [ ] Sửa, hủy hoặc mua thêm đi qua quyết định có quyền riêng; ca O-904 đối chiếu hoàn 262.500 và thu ròng 467.500 theo phân bổ gốc.
- [ ] Khi kết quả tiền hoặc lịch sử khóa chưa rõ, có đường tra cứu/đối soát; không tạo khóa mới tự động hoặc lộ hồ sơ cho người không có quyền.

## 13. Chốt lại yêu cầu để có thể bàn giao

Trước khi chốt đặc tả, người phân tích cần trả lời bằng dữ kiện của cửa hàng: khóa đại diện cho lần xác nhận nào; ràng buộc ở đâu; trường nào làm đổi ý nghĩa; thế nào là tương đương; nhánh xung đột trả gì; người mua phải làm gì khi muốn sửa; và bằng chứng nào chứng minh hàng, ưu đãi, tiền không bị tác động lại.

Câu trả lời đúng không phải “cùng khóa thì không tạo trùng” mà là: **cùng khóa chỉ được tiếp tục cùng một bản xác nhận; bản khác không được áp dụng qua đường gửi lại, và kết quả của lần xác nhận gốc vẫn phải được giải thích, theo dõi và giải quyết đầy đủ**.

## Tài liệu tham khảo

1. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra cách so tham số của cùng khóa và phân biệt hợp đồng API v1/v2; không lấy thời hạn lưu hoặc điểm lưu kết quả của nhà cung cấp thay chính sách xác nhận mua của cửa hàng.
2. [Amazon Builders’ Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): Tra mục về cùng mã yêu cầu nhưng khác ý định, giữ tham số gốc và xử lý yêu cầu đến muộn để xây hợp đồng tương đương có bằng chứng.
3. [PayPal Developer — Idempotency](https://developer.paypal.com/api/rest/reference/idempotency/): Tra phạm vi hỗ trợ, thời gian lưu theo API và tình huống gửi đồng thời để tách bảo đảm của thao tác thanh toán khỏi bảo đảm tạo đơn đầu-cuối.
