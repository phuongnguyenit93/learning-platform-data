# Xác định nguồn và thời điểm cập nhật thông tin bán hàng

> Thông tin bán hàng chỉ đáng tin khi biết nó thuộc mặt hàng nào, lấy từ đâu và còn áp dụng ở thời điểm khách hành động hay không. Nguyên tắc cốt lõi là tách dữ liệu đang công bố khỏi cam kết đã chốt: cập nhật trang sản phẩm không được âm thầm đổi giá, lượng giữ hoặc tiền hoàn của đơn đã được chấp nhận.

## Mục tiêu học tập

- Xác định nguồn có thẩm quyền cho giá, ưu đãi, khả dụng, giao nhận và điều kiện hậu mãi của đúng biến thể hoặc chào bán.
- Phân biệt thời điểm có hiệu lực, thời điểm nguồn ghi nhận, thời điểm bên sử dụng nhận dữ liệu và thời điểm khách chấp nhận điều kiện.
- Đặc tả cách xử lý thông tin cũ, cập nhật đến muộn và dữ liệu không đủ căn cứ mà không biến chúng thành cam kết sai.
- Lập dấu vết từ bản công bố trên trang tới bản tính giỏ, phân bổ dòng đơn và khoản hoàn một phần.
- Viết tiêu chí nghiệm thu cho sản phẩm cuối, yêu cầu đặt hàng gửi lại và thay đổi giá trong lúc khách đang mua.

## 1. Một giá trị hiển thị chưa phải là thông tin đủ để nhận bán

Một trang có thể hiện đúng tên sản phẩm và đúng giá của ngày hôm qua nhưng vẫn khiến khách mua sai điều kiện hôm nay. Ngược lại, giá hiện tại trong danh mục có thể đã tăng, trong khi đơn cũ vẫn phải dùng giá đã chấp nhận. Không thể trả lời cả hai tình huống bằng câu “lấy giá mới nhất”.

Khi phân tích một thông tin bán hàng, cần trả lời ít nhất sáu câu hỏi:

| Câu hỏi | Ví dụ cần làm rõ | Sai lầm nếu bỏ qua |
|---|---|---|
| Thông tin nói về đối tượng nào? | SKU cốc trắng 350 ml, chào bán của nhà bán A, đơn vị chiếc | Giá hộp hoặc tồn nhà bán B bị dùng cho chiếc của A |
| Ai có thẩm quyền quyết định giá trị? | Bảng giá theo kênh đã được duyệt, không phải nội dung banner | Nội dung quảng cáo trở thành giá được phép thu |
| Điều kiện nào làm giá trị áp dụng? | Kênh trực tuyến, đồng VND, nhóm khách lẻ, ngày hiệu lực | Giá hợp đồng doanh nghiệp bị dùng cho khách không đủ điều kiện |
| Khi nào giá trị có hiệu lực? | Từ 09:05 ngày giả định, không phải từ lúc tác vụ đồng bộ chạy | Giá tương lai được áp sớm hoặc giá hết hạn tiếp tục được dùng |
| Bên sử dụng đã biết phiên bản nào? | Bản giá P18, nhận lúc 09:05:03 | Không biết trang cũ hay nguồn gốc thực sự sai |
| Khách đã chấp nhận điều gì? | Bản tính Q102, hai chiếc, tổng 932.500 đồng | Giá mới trên trang ghi đè cam kết của đơn cũ |

Nguồn không chỉ là tên một hệ thống. “Lấy từ ERP” chưa đủ nếu trong đó có giá mua, giá niêm yết, giá sỉ và giá có hiệu lực ở những khoảng khác nhau. Một nguồn cần đi kèm phạm vi quyết định và quy tắc lựa chọn bản áp dụng.

Bài học tập trung vào phân tích nghiệp vụ thương mại điện tử. Các cửa hàng, mã, thời điểm và ngưỡng trong ví dụ đều là giả định học tập. Chúng không phải tần suất đồng bộ hay chính sách mặc định cho mọi nền tảng.

## 2. Chọn nguồn theo ý nghĩa và phạm vi của từng trường

### 2.1. Không ép mọi thông tin về một nguồn duy nhất

Trang sản phẩm là nơi tổng hợp nhiều loại thông tin. Nguồn mô tả hàng có thể không được quyền quyết định lượng còn có thể hứa bán; bộ phận nội dung cũng không được tự sửa kết quả đã thu tiền để làm trang nhất quán.

| Nhóm thông tin | Nguồn quyết định nghiệp vụ cần xác nhận | Khóa/phạm vi cần giữ | Bản dẫn xuất hoặc nơi hiển thị |
|---|---|---|---|
| Tên, mô tả, chất liệu và thuộc tính | Danh mục sản phẩm đã được duyệt | Sản phẩm, biến thể, ngôn ngữ, phiên bản nội dung | Trang chi tiết, kết quả tìm kiếm |
| Ảnh và hình minh họa | Kho nội dung được gắn quan hệ tới cấu hình | Phạm vi sản phẩm/biến thể, vai trò ảnh, bản duyệt | Thư viện ảnh, ảnh thu nhỏ |
| Giá bán áp dụng | Nguồn quản lý giá được phê duyệt | Chào bán, đơn vị bán, kênh, nhóm khách, tiền tệ, khoảng hiệu lực | Giá trên trang, bản tính giỏ |
| Điều kiện và mức ưu đãi | Bộ quy tắc ưu đãi có phiên bản và quyền sử dụng | Chiến dịch, tập dòng đủ điều kiện, khách, ngưỡng, trần, lượt dùng | Nhãn khuyến mãi, kết quả tính giảm |
| Khả năng nhận bán | Nguồn quản lý tồn/phân bổ và giữ chỗ | Mã tồn, kho hoặc nguồn đáp ứng, quyền bán, lượng đang giữ | Nhãn còn hàng, kết quả kiểm tra lượng |
| Phí và phương án giao | Nguồn tính điều kiện giao theo lần mua | Địa chỉ, cấu hình hàng, lượng, phương thức, phạm vi kiện | Ước tính giao, báo phí trong phiên chốt |
| Bảo hành, đổi trả và hạn chế mua | Bộ chính sách đã được công bố và duyệt | Sản phẩm/chào bán, bên bán, kênh, thời gian và điều kiện áp dụng | Phần chính sách trên trang, bản chốt đơn |
| Tiền đã thu hoặc hoàn | Kết quả giao dịch tiền đã được kiểm chứng | Giao dịch gốc, khoản tiền, đơn/dòng, nhận diện tác động | Trạng thái tài chính của đơn, thông báo khách |

Cột cuối không tự trở thành nguồn chuẩn chỉ vì phản hồi nhanh hơn. Chẳng hạn, chỉ mục tìm kiếm có thể sao chép giá từ một lần xuất dữ liệu; nó hữu ích để dẫn khách tới sản phẩm nhưng không tự có quyền chốt số tiền cần thu.

### 2.2. Nguồn gốc và quy tắc ưu tiên phải đi cùng nhau

Giả sử một cửa hàng có giá chung theo sản phẩm và giá riêng theo biến thể. BA phải xác định lúc nào dùng giá chung, lúc nào dùng giá riêng; không ghi chung chung “ưu tiên giá mới nhất”. Bản giá riêng có thể đã hết hiệu lực hoặc dành cho kênh khác.

Một quy tắc giả định có thể là:

1. Tìm bản giá riêng đúng chào bán, biến thể, đơn vị, kênh, nhóm khách và tiền tệ.
2. Kiểm tra khoảng hiệu lực tại thời điểm cần tính tiền.
3. Nếu không có bản riêng phù hợp, chỉ dùng giá mặc định khi chính sách cho phép kế thừa và chứng minh được giá đó phù hợp cùng ngữ cảnh.
4. Nếu hai bản cùng mức ưu tiên chồng hiệu lực trái quy tắc, chặn nhận bán và chuyển xử lý xung đột. Không tự chọn số thấp hơn hoặc số tới trước.

“Không có giá hợp lệ” khác “giá bằng 0”. “Chưa xác minh được khả dụng” khác “hết hàng”. Đặc tả phải có kết quả riêng để hệ thống không tự chuyển lỗi dữ liệu thành một quyết định thương mại.

### 2.3. Khả dụng là một kết quả có căn cứ, không phải ô nhập tùy ý

Một nhãn “còn 3” có thể được tính từ lượng hàng đủ điều kiện bán trừ các phân bổ đang giữ hợp lệ. Muốn kiểm tra nhãn này cần biết đơn vị tồn, phạm vi kho, hàng cách ly và quyền bán; không chỉ biết một thời điểm cập nhật.

Nếu cùng một nguồn hàng được bán theo chiếc và theo hộp, hai chào bán phải liên kết tới cùng nguồn thực theo hệ số đã xác định. Bản cập nhật tồn cho một mã không được nhân đôi sang hai nguồn hàng độc lập chỉ vì trang có hai cách mua.

Dù thông tin còn hàng vừa được đọc, hai khách vẫn có thể cùng nhìn thấy chiếc cuối. Kiểm tra gần thời điểm chốt không thay thế thao tác dành lượng có kiểm soát. Nghiệm thu phải kiểm chứng tổng lượng giữ hợp lệ, không chỉ độ mới của nhãn trên trang.

## 3. Phân biệt các mốc thời gian trước khi quy định “cập nhật ngay”

### 3.1. Năm mốc phục vụ năm câu hỏi

| Mốc | Câu hỏi nó trả lời | Không được suy ra |
|---|---|---|
| Thời điểm có hiệu lực | Điều kiện mới bắt đầu hoặc chấm dứt áp dụng khi nào? | Bên sử dụng đã nhận được bản đó |
| Thời điểm nguồn ghi nhận | Nguồn có thẩm quyền đã lưu hoặc phê duyệt thay đổi khi nào? | Đây chắc chắn là phiên bản đang áp dụng cho mọi kênh |
| Thời điểm bên nhận tiếp nhận | Bản công bố/bên tính giỏ nhận dữ liệu khi nào? | Sự kiện xảy ra sau tất cả tin đã nhận trước đó |
| Thời điểm đánh giá | Hệ thống đã tính giá hoặc kiểm tra điều kiện cho ngữ cảnh cụ thể khi nào? | Giá hoặc tồn được bảo đảm vô thời hạn |
| Thời điểm chấp nhận cam kết | Khách và hệ thống đã chốt bộ điều kiện của giao dịch nào? | Dữ liệu danh mục hiện tại được phép ghi ngược vào giao dịch đó |

Ví dụ, giá P18 được duyệt lúc 08:50 nhưng có hiệu lực từ 09:05. Dữ liệu tới trang lúc 08:51 không có nghĩa phải áp dụng ngay lúc 08:51. Ngược lại, nếu bản đó tới lúc 09:06, người phân tích cần phát hiện khoảng trang vẫn công bố giá cũ, không sửa lịch sử bằng cách giả vờ trang đã được cập nhật đúng giờ.

Với các khoảng hiệu lực, nên nêu ranh giới nhất quán, chẳng hạn từ thời điểm bắt đầu có tính tới nhưng không tính thời điểm kết thúc. Phải ghi rõ múi giờ hoặc cơ sở thời gian dùng để đánh giá. Cụm từ “hết hạn lúc nửa đêm” thiếu ngày, vùng giờ và quy tắc biên có thể làm hai kênh áp hai mức giá khác nhau.

### 3.2. Tin tới sau chưa chắc mới hơn về nghiệp vụ

Một tác vụ đồng bộ lại có thể chuyển bản P17 tới sau P18. Nếu chỉ dùng thời điểm nhận tin để chọn bản, trang sẽ quay về giá cũ.

Cần giữ được mã thay đổi hoặc phiên bản từ nguồn và quy tắc so sánh trong đúng phạm vi. Không lấy hai con số phiên bản của hai nguồn khác nhau để so với nhau. Bản P18 của nguồn giá không “mới hơn” chính sách trả R6 chỉ vì 18 lớn hơn 6.

Các tình huống cần tách:

- **Bản cũ được gửi lại:** nhận diện cùng thay đổi hoặc bản đã bị thay thế, không tạo một lần cập nhật nghiệp vụ mới.
- **Bản có hiệu lực trong tương lai:** có thể lưu để chờ, chưa công bố như giá đang áp dụng.
- **Điều chỉnh có chủ ý:** một bản sửa sai có thể thay thế giá trị đang áp dụng, nhưng phải có căn cứ và hiệu lực được xác định; không đánh đồng với tin cũ về muộn.
- **Xung đột nguồn hoặc thiếu chuỗi thay đổi:** giữ trạng thái cần xác minh cho phần bị ảnh hưởng, không tự suy diễn mọi dữ liệu khác cũng sai.

Không cần ép một kỹ thuật truyền tin cụ thể vào bài toán BA. Điều bắt buộc là kết quả nghiệp vụ phải rõ khi thay đổi đến muộn, đến lặp hoặc không đủ căn cứ sắp thứ tự.

### 3.3. “Cập nhật lần cuối” phải có phạm vi

Một dấu thời gian chung ở chân trang có thể chỉ phản ánh lần sửa mô tả, trong khi giá và tồn vẫn dùng dữ liệu cũ. Nếu dùng dấu thời gian này để tạo niềm tin rằng mọi trường đều mới, thông tin công bố gây hiểu sai.

Bộ phận vận hành có thể cần theo dõi thời điểm riêng cho từng nhóm thông tin. Khách không nhất thiết phải nhìn thấy mọi mã phiên bản nội bộ, nhưng cần được biết điều kiện ảnh hưởng tới quyết định mua: giá nào đang áp dụng, tồn chưa được giữ, phí còn phải tính hay thông tin đang xác minh.

Không lấy thời điểm lớn nhất của các trường làm bằng chứng cả gói dữ liệu nhất quán. Một trang ghép ảnh biến thể A vừa cập nhật với giá biến thể B vừa cập nhật vẫn sai dù cả hai mốc đều rất mới.

## 4. Đặt thời điểm cập nhật theo điểm quyết định của khách

### 4.1. Phân biệt công bố, tính lại, giữ và chấp nhận

| Điểm quan sát | Kết quả cần có | Giới hạn phải nói rõ |
|---|---|---|
| Khách mở trang chi tiết | Thông tin đúng sản phẩm/chào bán và ngữ cảnh đang biết | Chưa tự giữ hàng; một số phí còn là ước tính |
| Khách đổi màu, cỡ hoặc quy cách | Giá, ảnh, khả dụng và chính sách chuyển cùng lựa chọn | Không ghép phản hồi của lựa chọn cũ vào lựa chọn mới |
| Khách thêm hoặc sửa lượng trong giỏ | Bản tính theo lượng và điều kiện hiện tại | Chưa chắc đã có cam kết giá hoặc tồn |
| Khách chuẩn bị gửi đặt | Tái đánh giá các điều kiện cần chốt, phát hiện bản đã thay đổi | Thay đổi bất lợi hoặc làm khác điều kiện đã thấy cần kết quả xác nhận lại theo chính sách |
| Hệ thống giữ lượng và quyền ưu đãi nếu có | Có bằng chứng phân bổ, phạm vi và thời hạn rõ | Giữ lượng không chứng minh tiền đã thu |
| Giao dịch được chấp nhận | Lưu bộ điều kiện đã chốt của từng dòng và các phân bổ | Giá mới của giao dịch mua mới không ghi đè đơn cũ |
| Khách yêu cầu hậu mãi | Tính quyền lợi theo cam kết, lịch sử thực hiện và chính sách áp dụng | Không chỉ mở trang hiện tại rồi lấy giá/chính sách đang quảng cáo |

Một bản báo giá có thời hạn không mặc nhiên bảo đảm mọi tài nguyên. Cửa hàng có thể bảo đảm giá trong hai phút nhưng chỉ xác nhận hàng sau khi giữ được; cũng có thể bảo đảm cả giá lẫn lượng trong một phiên đã được tạo. BA phải nêu chính xác thứ gì được bảo đảm, bắt đầu khi nào và hết hạn thì xử lý ra sao.

### 4.2. Chọn nhịp và điểm kích hoạt theo rủi ro

Không nên đặc tả tất cả trường “cập nhật mỗi năm phút” chỉ vì thuận tiện. Mô tả chất liệu ít thay đổi có nhu cầu khác với chiếc cuối hoặc mã giảm sắp hết lượt.

| Nhóm | Điểm kích hoạt nên phân tích | Kết quả khi chưa có thông tin đủ tin cậy |
|---|---|---|
| Nội dung đã duyệt | Phê duyệt nội dung, thay đổi phạm vi biến thể, tới mốc hiệu lực | Không công bố bản nháp như cam kết; giữ hoặc ẩn đúng phần theo chính sách |
| Giá và ưu đãi | Tới mốc hiệu lực, đổi ngữ cảnh, thay lượng, chuẩn bị chốt | Không tiếp tục thu theo bản lỗi; cung cấp giá mới hoặc trạng thái chưa thể chốt |
| Khả dụng | Phát sinh giữ, nhả, giao, cách ly hoặc thay quyền bán | Kiểm tra/dành lượng tại điểm cần cam kết; không coi dữ liệu không biết là hàng miễn phí hoặc lượng 0 |
| Phí và khả năng giao | Đổi địa chỉ, phương thức, cấu hình, lượng hoặc hạn mức giao | Bản báo phí cũ mất hiệu lực trong phạm vi bị thay đổi; cần báo lại trước khi chấp nhận |
| Chính sách | Duyệt bản mới, tới mốc áp dụng, đổi chào bán/kênh | Xác định đúng bản áp dụng cho mua mới; không xóa căn cứ của đơn cũ |

Có thể đặt mục tiêu đo lường cho độ trễ công bố và thời gian khôi phục, nhưng mục tiêu đó không thay thế quy tắc nghiệp vụ. Việc một bản tồn nằm trong ngưỡng tuổi dữ liệu cho phép không bảo đảm nó chưa bị một giao dịch khác dùng mất.

### 4.3. Tránh ba kiểu tự sửa gây sai tiền

1. **Giá mới đến sau khi khách bấm đặt:** không tự thu số tiền mới khi khách chỉ chấp nhận số cũ. Xác định yêu cầu đã được chấp nhận chưa; nếu chưa, áp luồng thông báo/thương lượng lại theo chính sách. Nếu đã chấp nhận với bảo đảm hợp lệ, giữ cam kết đó.
2. **Đã thấy thiếu hàng nhưng tiền chưa rõ:** không dựa vào nhãn trang để kết luận chưa thu, rồi tạo lần thu mới. Phải tra giao dịch tiền gốc và xử lý kết quả đúng phạm vi.
3. **Đơn cũ đang trả hàng khi danh mục đổi:** không tính lại ưu đãi của đơn hoặc chuyển mã hàng gốc chỉ để khớp giao diện hiện tại. Lịch sử chốt và lịch sử hậu mãi vẫn cần truy vết được.

## 5. Thiết kế trạng thái chưa rõ và bằng chứng chuyển tiếp

### 5.1. Một hợp đồng dữ liệu có thể kiểm chứng

Với mỗi thông tin quan trọng, bộ bàn giao nên nêu được:

- Đối tượng và ngữ cảnh áp dụng, gồm đơn vị bán, tiền tệ và bên bán nếu chúng ảnh hưởng kết quả.
- Nguồn quyết định, người hoặc cơ chế được quyền thay đổi và quy tắc ưu tiên/kế thừa.
- Mã phiên bản hoặc bằng chứng nhận diện thay đổi; khoảng hiệu lực và căn cứ thời gian.
- Các điểm công bố lại, tính lại hoặc bắt buộc kiểm chứng trước khi cam kết.
- Ý nghĩa của trạng thái đang chờ, không có dữ liệu, nguồn lỗi và xung đột.
- Điều kiện kết thúc việc chờ và đầu mối xử lý, không để khách mắc ở trạng thái vô hạn.
- Những dấu vết phải giữ khi chuyển thành đơn để giải thích giá và quyền hoàn sau này.

Các mục trên là nội dung cần quyết định, không phải yêu cầu mọi hệ thống phải có đúng một bảng dữ liệu với từng cột tương ứng. Mục tiêu là có đủ căn cứ để người kiểm thử dựng lại kết quả.

### 5.2. Trạng thái chưa rõ phải gắn đúng phần bị ảnh hưởng

Nếu chỉ giá của cỡ L chưa có bản hợp lệ, không tự tuyên bố toàn bộ sản phẩm hết hàng. Nếu phí tới một địa chỉ chưa tính được, cũng không tự đặt phí 0 cho khách đi tiếp. Cần trả kết quả đúng phạm vi và nêu được bước tiếp theo.

Một thông điệp phù hợp có thể là: “Chưa xác minh được giá cho cấu hình đã chọn. Bạn chưa bị thu tiền từ lần kiểm tra này; hãy thử lại hoặc chọn cấu hình khác.” Phần “chưa bị thu” chỉ được dùng khi có bằng chứng cho đúng thao tác đó. Nếu đã có lần thanh toán chưa rõ kết quả, thông điệp phải chuyển sang theo dõi giao dịch cũ thay vì khẳng định chưa thu.

### 5.3. Sơ đồ từ thay đổi nguồn đến sử dụng khi chốt

```mermaid
flowchart TD
    A["Nguồn có thẩm quyền phát hành thay đổi"] --> B["Kiểm tra đối tượng và phạm vi áp dụng"]
    B --> C{"Đủ căn cứ và không xung đột?"}
    C -->|Không| D["Giữ việc cần xác minh cho phần bị ảnh hưởng"]
    C -->|Có| E["Xác định phiên bản và khoảng hiệu lực"]
    E --> F{"Đã tới thời điểm áp dụng?"}
    F -->|Chưa| G["Lưu bản chờ có hiệu lực"]
    F -->|Có| H["Công bố lại đúng trang và ngữ cảnh"]
    G -->|Tới mốc hiệu lực| H
    H --> I["Khách chọn cấu hình và lập bản tính giỏ"]
    I --> J["Kiểm chứng điều kiện tại điểm chốt"]
    J --> K{"Có thay đổi cần khách xác nhận?"}
    K -->|Có| L["Báo điều kiện mới trước khi nhận cam kết"]
    L --> I
    K -->|Không| M["Giữ đúng tài nguyên và chấp nhận điều kiện"]
    M --> N["Lưu căn cứ từng dòng cho thực hiện và hậu mãi"]
```

Sơ đồ không khẳng định rằng mọi thay đổi đều phải truyền theo một công nghệ cụ thể. Điểm cần nghiệm thu là thay đổi đúng phạm vi, hiệu lực đúng lúc và không làm mất bản chốt của những giao dịch đã phát sinh.

## 6. Ví dụ hoàn chỉnh: giá mới đến chậm trên trang nhưng đơn phải chốt đúng

### 6.1. Dữ kiện và chính sách giả định

Cửa hàng Mây có hai chào bán, đều do cửa hàng tự nhận cam kết bán. Các thời điểm dưới đây thuộc cùng một ngày giả định, múi giờ UTC+07:00.

| Dòng giỏ | Mặt hàng | Lượng | Giá trước 09:05 | Giá từ 09:05 | Khả năng đáp ứng trước chốt |
|---|---|---:|---:|---:|---|
| L1 | Cốc trắng 350 ml, SKU COC-TR-350 | 2 chiếc | 200.000/chiếc | 250.000/chiếc | Có 2 chiếc đủ điều kiện ở K-HN |
| L2 | Ấm inox 1 lít, SKU AM-IN-1L | 1 chiếc | 500.000/chiếc | 500.000/chiếc | Còn đúng 1 chiếc đủ điều kiện ở K-HCM |

Các chính sách đã xác định:

- Giá do nguồn giá phát hành. P17 có giá cốc 200.000 đồng; P18 đổi thành 250.000 đồng từ 09:05. Hai giá đều đã là giá dùng cho người mua trong ví dụ, không cộng thêm khoản thuế nào.
- Cốc được giảm riêng 10%. Sau giảm riêng, mã đơn giảm tiếp 5% toàn bộ tiền hàng còn đủ điều kiện; không có trần, mọi hàng trong ca đều đủ điều kiện. Phí giao không thuộc nền giảm.
- Phí giao hai kiện cộng lại là 30.000 đồng. Kho không phải lý do tách thêm dòng thương mại hoặc nhân lượng mua.
- Giỏ lưu lựa chọn nhưng không bảo đảm giá hoặc tồn. Chỉ khi khách chấp nhận bản tính cuối và hệ thống giữ đủ hàng thì yêu cầu mới được nhận theo luồng thành công.
- Chính sách nhận toàn giỏ: nếu không giữ được ấm cuối, không nhận thành công riêng phần cốc. Phần giữ đã tạo cho cốc phải được hoàn tác đúng quy trình.
- Khi giữ đủ hàng, phân bổ có hiệu lực năm phút; vòng đời tiền được theo dõi riêng. Kết quả tiền chưa rõ không tự giải phóng nghĩa vụ tiền hoặc cho phép thu lại không kiểm soát.
- Sau khi giao đủ, khách được chấp nhận trả một cốc. Ca này không tính lại ưu đãi của hàng giữ lại và không hoàn phí giao. Đây là chính sách giả định, không phải quy tắc chung cho mọi cửa hàng.

### 6.2. Nguồn và thời gian của các bản được sử dụng

| Thông tin | Bằng chứng nguồn | Hiệu lực hoặc phạm vi | Điều đã xảy ra ở bên hiển thị |
|---|---|---|---|
| Giá cốc cũ | P17 | Trước 09:05, đúng kênh trực tuyến | Trang đang có bản này lúc 09:00 |
| Giá cốc mới | P18, duyệt lúc 08:50 | Từ 09:05, cùng SKU và ngữ cảnh | Nguồn nhận áp dụng lúc 09:05; trang nhận lúc 09:05:03 |
| Giá trong chỉ mục tìm kiếm | Bản sao P17 | Không có quyền chốt tiền | Chỉ mục còn hiện 200.000 tới 09:06:20 |
| Quy tắc ưu đãi | D7 và C4 | Đúng giỏ và thời điểm chốt của ca | Bộ tính giỏ kiểm tra lại trước khi nhận |
| Khả dụng ấm | Nguồn tồn và phân bổ K-HCM | SKU AM-IN-1L, chiếc cuối | Hai khách có thể cùng thấy nhãn còn hàng trước khi một bên giữ |
| Điều kiện trả | R3 | Được chốt cho các dòng của đơn | Phải giữ R3 để tính hậu mãi dù bản công bố sau đó thay đổi |

Không cần đợi chỉ mục tìm kiếm cập nhật xong mới cho phép trang chi tiết cung cấp giá đúng. Tuy nhiên, khi khách từ chỉ mục cũ đi vào, trang phải thể hiện rõ giá thực sự của lựa chọn hiện tại; không duy trì 200.000 chỉ vì khách vừa nhìn thấy con số đó ở kết quả tìm kiếm.

### 6.3. Bản tính khách cần xác nhận lúc 09:06

Khách mở giỏ sau 09:05 và được tính lại theo P18. Bản cũ theo P17 không còn là điều kiện có thể tự chốt cho ca này.

| Dòng | Tiền trước giảm | Giảm riêng | Sau giảm riêng | Giảm mã đơn phân bổ 5% | Tiền hàng thực trả |
|---|---:|---:|---:|---:|---:|
| L1: 2 cốc | 500.000 | 50.000 | 450.000 | 22.500 | 427.500 |
| L2: 1 ấm | 500.000 | 0 | 500.000 | 25.000 | 475.000 |
| **Tổng** | **1.000.000** | **50.000** | **950.000** | **47.500** | **902.500** |

Cộng phí giao 30.000 đồng, khách phải trả **932.500 đồng**. Giá trị thực trả của mỗi cốc là **213.750 đồng**. Không cần làm tròn trong ca này vì các phân bổ đều nguyên đồng.

Bản tính theo giá cốc cũ sẽ là 847.000 đồng: cốc sau hai lớp giảm còn 342.000, ấm 475.000 và phí giao 30.000. Chênh lệch là **85.500 đồng**. Cửa hàng phải cho khách nhận biết và chấp nhận bản 932.500 đồng trước khi đặt, không âm thầm tăng khoản thu từ bản cũ.

### 6.4. Nhật ký đầu-cuối và đầu ra có thể bàn giao

| Mốc | Sự kiện hoặc bằng chứng | Kết quả cần quan sát |
|---|---|---|
| 09:00 | Khách xem cốc theo P17 | Trang cung cấp 200.000 đồng; chưa giữ hàng hoặc chấp nhận đơn |
| 09:05 | P18 bắt đầu có hiệu lực | Mua mới phải được đánh giá theo giá cốc 250.000 đồng trong phạm vi của ca |
| 09:06 | Khách mở lại giỏ | Bản tính mới là 932.500 đồng, nêu thay đổi so với bản cũ; chưa tự thu tiền |
| 09:06:30 | Khách chấp nhận bản Q102, gửi yêu cầu R102 | Lưu cùng nội dung và mã yêu cầu; bắt đầu kiểm tra/giữ đúng hai SKU |
| 09:06:31 | R102 giữ thành công 2 cốc và 1 ấm | Có hai phân bổ theo kho, không vượt tồn; nhận toàn giỏ theo chính sách |
| 09:06:33 | Khách gửi lại R102 vì mất phản hồi | Trả về cùng kết quả hoặc tiến độ R102; không tạo đơn hay giữ thêm ấm |
| 09:07:12 | Có kết quả thu thành công của giao dịch gốc | Ghi đã thu 932.500 đồng; không suy ra hàng đã giao |
| 09:08 | Một bản sao P17 được gửi lại tới bên công bố | Không ghi lùi giá hiện hành từ P18 về P17; giữ dấu vết tin cũ về muộn |
| Sau chốt | Giá cốc mua mới đổi tiếp thành 280.000 đồng | Đơn đã chấp nhận vẫn giữ giá, giảm và quyền lợi đã chốt; không sửa thành giá mới |
| Khi giao | Hai kho giao đủ các phần lượng có bằng chứng | Theo dõi đúng hai cốc và một ấm, không đóng toàn đơn chỉ vì một kiện đã giao |
| Hậu mãi | Khách trả một cốc, yêu cầu được duyệt theo R3 | Dành đúng một đơn vị và 213.750 đồng cho nghĩa vụ hoàn; bản giá mới không thay căn cứ |
| Có kết quả hoàn thành | Khoản hoàn gốc thành công 213.750 đồng | Đã hoàn đúng một lần; thu ròng còn 718.750 đồng |

Đối soát cuối luồng: **213.750 đồng** tiền cốc khách giữ + **475.000 đồng** tiền ấm + **30.000 đồng** phí giao = **718.750 đồng**. Đây là thu ròng sau khoản hoàn của ca, không phải cách xác định doanh thu kế toán.

Khi yêu cầu hoàn đang xử lý, không báo đã hoàn thành. Cần giữ cả lượng/tiền đã dành cho yêu cầu đang mở để một yêu cầu khác không sử dụng lại đúng một chiếc cốc đó. Sau khi hoàn xong, sự kiện kết quả được gửi lại không làm tăng tổng hoàn lần hai.

### 6.5. Những quyết định phân tích cần giải thích

1. **Chọn giá bằng phạm vi và hiệu lực, không bằng nơi tải nhanh nhất.** Chỉ mục cũ không quyết định khoản thu; P18 chỉ áp dụng khi đã tới mốc và đúng ngữ cảnh.
2. **Tách bản giỏ và bản chốt đơn.** Khách được xác nhận lại khi giá trước chốt thay đổi; sau chấp nhận, dữ liệu mua mới không được ghi đè cam kết.
3. **Giữ tồn đúng tài nguyên ở thời điểm cam kết.** Nhãn còn hàng không ngăn hai yêu cầu cùng tranh ấm cuối. Chỉ một phân bổ có thể thắng.
4. **Giữ phân bổ ưu đãi theo dòng và đơn vị.** Nhờ vậy trả một cốc cho ra 213.750 đồng, không phải giá 280.000 hiện tại hoặc nửa tổng đơn.
5. **Giữ định danh tác động xuyên các lần gửi lại.** R102, giao dịch thu và khoản hoàn đều cần nhận diện trong đúng phạm vi để cập nhật dữ liệu không biến thành đặt/thu/hoàn mới.

### 6.6. Các nhánh ngoại lệ độc lập

- **Khách khác giữ được ấm trước R102:** R102 không được nhận thành công toàn giỏ; nhả đúng phần cốc đã giữ nếu có. Không tự thay ấm của chào bán khác hoặc xóa ấm rồi giữ nguyên tổng khách vừa chấp nhận.
- **Nguồn giá chưa cung cấp được P18 khi chuẩn bị chốt:** không mặc định P17 vẫn hợp lệ chỉ vì có sẵn. Theo chính sách ca này, trạng thái là chưa thể chốt cho tới khi xác minh được giá áp dụng; không phát sinh khoản thu mới.
- **Cùng R102 nhưng khách đổi lượng cốc từ 2 thành 3:** đây là nội dung khác, không phải bản gửi lại hợp lệ. Phát hiện xung đột và yêu cầu luồng thay đổi/mua mới rõ ràng, không sửa đơn gốc.
- **Bản giá P19 có hiệu lực ngày mai tới trước:** có thể chuẩn bị dữ liệu chờ nhưng không dùng cho giao dịch hôm nay chỉ vì phiên bản lớn hơn P18.
- **Tiền thành công về sau khi giữ đã hết hạn:** xác minh giao dịch gốc và khả năng đáp ứng hiện tại; không lấy hàng đã dành hợp lệ cho khách khác. Giữ việc xử lý tiền hoặc cam kết chưa hoàn tất, không coi trang đang báo hết hàng là bằng chứng chưa từng thu.

## 7. Tiêu chí nghiệm thu tại các ranh giới dễ sai

### AC1 — Không ghép nguồn của chào bán khác

**Given** cùng sản phẩm có chào bán A và B, giá A là 250.000 đồng, tồn khả dụng B là 3 chiếc nhưng A chưa có căn cứ khả dụng, **When** khách chọn A, **Then** trang không lấy lượng của B để tuyên bố A có thể nhận bán; kết quả phải đúng phạm vi A.

### AC2 — Áp đúng mốc hiệu lực

**Given** trong một ca độc lập, bản giá mới tới bên nhận lúc 08:51 nhưng chỉ có hiệu lực từ 09:05, **When** tính giỏ lúc 09:04, **Then** không áp giá mới sớm. Khi tính lại sau 09:05 với cùng phạm vi và không có bản thay thế khác, phải chọn bản đã tới mốc áp dụng, không dùng giờ nhận dữ liệu thay giờ hiệu lực.

### AC3 — Tin cũ về muộn không làm ghi lùi giá

**Given** P18 đã là bản hiện hành đúng phạm vi và P17 đã bị thay thế, **When** bản sao P17 tới sau, **Then** không công bố lại P17 như giá mới; dấu vết tiếp nhận vẫn đủ để giải thích vì sao bản cũ không được dùng.

### AC4 — Điều kiện thay đổi trước đặt cần kết quả xác nhận lại

**Given** khách từng xem bản 847.000 đồng nhưng giỏ chưa có bảo đảm giá và P18 đã có hiệu lực, **When** chuẩn bị nhận yêu cầu đặt trong ca mẫu, **Then** khách được thấy bản 932.500 đồng và chọn chấp nhận hoặc thay đổi/dừng; hệ thống không tự thu mức mới bằng sự đồng ý dành cho mức cũ.

### AC5 — Không dùng độ mới của nhãn để nhận vượt chiếc cuối

**Given** ấm chỉ còn một chiếc ở đúng nguồn và hai khách cùng thấy nhãn còn hàng, **When** hai yêu cầu độc lập cùng giữ một chiếc, **Then** tổng phân bổ hợp lệ không vượt một; yêu cầu không giữ được nhận kết quả đúng chính sách toàn giỏ.

### AC6 — Gửi lại không định giá lại một cam kết đã có

**Given** R102 cùng nội dung đã được chấp nhận theo Q102 và P18, **When** khách gửi lại R102 sau khi giá mua mới đã đổi, **Then** hệ thống nối về giao dịch gốc, không tự chốt giá mới, tạo đơn mới, giữ thêm hàng hoặc thu thêm tiền.

### AC7 — Phân biệt thiếu dữ liệu với giá hoặc lượng bằng không

**Given** nguồn giá lỗi và không có căn cứ cho giá áp dụng, **When** khách bấm chốt, **Then** kết quả là chưa thể xác minh giá theo chính sách, không chuyển thành đơn 0 đồng. Nếu đang có giao dịch tiền chưa rõ, theo dõi giao dịch đó, không khẳng định chưa thu chỉ từ lỗi nguồn giá.

### AC8 — Hậu mãi dùng bản chốt, không dùng trang hiện tại

**Given** đơn ca mẫu đã thu 932.500 đồng, giá cốc mua mới hiện là 280.000 đồng và một cốc đủ điều kiện trả theo R3, **When** yêu cầu trả được duyệt, **Then** nghĩa vụ hoàn tiền hàng là 213.750 đồng. Yêu cầu gửi lại không làm hoàn thêm; chiếc cốc còn lại không bị đánh dấu đã trả chỉ vì cùng mã SKU.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Ghi “nguồn là ERP” cho mọi trường | Không biết dùng giá nào hoặc ai được sửa chính sách | Chỉ rõ nguồn quyết định, trường, phạm vi và quy tắc chọn bản áp dụng |
| Một dấu “cập nhật lúc” đại diện cả trang | Mô tả mới che giá/tồn cũ, không điều tra được lệch dữ liệu | Giữ thời điểm và phiên bản theo nhóm quan trọng, thông điệp khách không phóng đại độ mới |
| Bản tới sau luôn được coi mới hơn | Tin cũ về muộn làm trang và giỏ ghi lùi | Dùng căn cứ phiên bản và hiệu lực trong đúng phạm vi, tách điều chỉnh hợp lệ khỏi gửi lại |
| Tồn còn trong ngưỡng tuổi cho phép là có thể hứa bán | Hai khách vẫn được hứa cùng chiếc cuối | Kiểm tra và dành lượng có kiểm soát tại điểm cam kết; nghiệm thu bất biến tổng giữ |
| Nguồn giá lỗi thì dùng 0 hoặc dùng giá cũ không điều kiện | Thu sai hoặc bán ngoài chính sách được duyệt | Có kết quả chưa xác minh, quy tắc dữ liệu dự phòng rõ và không nhận cam kết khi thiếu căn cứ |
| Banner khuyến mãi được dùng làm quyền giảm | Khách không đủ điều kiện vẫn được giảm, hoặc quyền bị từ chối sau khi đã thu | Tính ưu đãi từ bộ quy tắc có phiên bản, ngữ cảnh và kết quả chốt theo dòng |
| Giá hiện tại được ghi vào đơn cũ cho đồng nhất | Mất căn cứ hoàn tiền và điều khách đã đồng ý | Tách dữ liệu mua mới khỏi bản cam kết lịch sử; thay đổi đơn qua nghiệp vụ có truy vết |
| Gửi lại yêu cầu thì tính và tạo giao dịch mới cho nhanh | Trùng đơn, giữ hàng, thu hoặc hoàn | Nối cùng mã và nội dung với giao dịch gốc; nội dung đổi phải phát hiện xung đột |
| Chỉ lưu tổng giảm và tổng tiền | Không tính được trả một phần, nhất là nhiều mức ưu đãi | Lưu căn cứ và phân bổ ở dòng/phần lượng, cùng lịch sử hoàn đang xử lý và đã hoàn |

## Bài thực hành

### Bài 1 — Chọn bản áp dụng, không chọn bản tới sau

Nguồn giá của chào bán X có ba bản, cùng kênh và tiền tệ:

- P10: 120.000 đồng, áp dụng từ đầu ngày tới trước 10:00.
- P11: 130.000 đồng, áp dụng từ 10:00; bên tính giỏ nhận lúc 09:58.
- Một bản sao P10 được gửi lại và tới lúc 10:02.

Giỏ chưa có cam kết bảo đảm giá. Hãy xác định giá tính lúc 09:59 và 10:03; nêu dữ kiện nào cần lưu để giải thích vì sao không dùng bản nhận lúc 10:02 như bản hiện hành. Nếu cùng mã P11 nhưng hai payload giá khác nhau thì kết quả phân tích phải thay đổi thế nào?

### Bài 2 — Bản công bố mới và nghĩa vụ hoàn cũ

Một đơn đã chốt và thu tiền cho 2 chai cùng loại, giá 150.000 đồng/chai. Giảm riêng 10%, sau đó mã đơn giảm tiếp 20.000 đồng cho dòng; chia đều cho hai chai. Phí giao 15.000 đồng không nằm trong ưu đãi. Theo chính sách đã chốt, trả một chai đủ điều kiện được hoàn phần tiền hàng thực trả của chai đó, không hoàn phí giao và không tính lại ưu đãi của chai giữ lại.

Sau mua, giá công bố đổi thành 170.000 đồng và mã giảm cũ không còn áp dụng cho mua mới. Khách được chấp nhận trả một chai. Hãy tính tổng đã thu, nghĩa vụ hoàn tiền hàng và thu ròng khi hoàn hoàn tất. Chỉ ra những dữ liệu phải dùng và dữ liệu hiện tại nào không được thay căn cứ cũ. Nếu kết quả hoàn được gửi lại hai lần thì tổng hoàn hợp lệ là bao nhiêu?

### Bài 3 — Lập tiêu chí cho ba thông tin có độ trễ khác nhau

Trang biến thể V đang có ảnh đúng cấu hình. Chỉ mục tìm kiếm còn giá 250.000 đồng, nguồn giá hiện hành đã xác nhận 270.000 đồng. Nguồn tồn cho biết trước hai yêu cầu độc lập còn một chiếc khả dụng; chưa có phân bổ nào. Chính sách: giỏ không bảo đảm giá, phải chấp nhận giá hiện hành trước chốt, không bán vượt tồn, chỉ khởi tạo thu sau khi giữ thành công.

Khách K1 và K2 cùng gửi yêu cầu mua một chiếc; K1 sau đó gửi lại đúng mã và nội dung vì mất phản hồi. Hãy viết ít nhất ba tiêu chí Given–When–Then để kiểm chứng giá cần xác nhận, lượng giữ và xử lý gửi lại. Không giả định K1 thắng chỉ vì đề nhắc K1 trước. Nêu thêm kết quả nếu nguồn giá đang lỗi chứ không phải đã xác nhận 270.000 đồng.

### Bài 4 — Đối chiếu mua mới, đơn cũ và khoản hoàn đang chờ

Tất cả giá của chào bán B dưới đây đều đúng kênh, đồng VND và đơn vị chiếc. Cơ sở thời gian là UTC+07:00:

- P19: 200.000 đồng, hết hiệu lực lúc bắt đầu ngày N. Một bản sao tới bên công bố lúc 11:55 ngày N.
- P20: 220.000 đồng, có hiệu lực suốt ngày N; bên công bố đã nhận lúc 08:00 ngày N.
- P21: 240.000 đồng, chỉ có hiệu lực từ đầu ngày N+1; bên công bố nhận trước lúc 11:00 ngày N.
- Mua mới được giảm riêng 10%, rồi giảm 40.000 đồng cho dòng mua 2 chiếc; phí giao 20.000 đồng không giảm. Giỏ không bảo đảm giá. Khả dụng đủ cho lần mua mới và không có điều kiện ưu đãi nào khác.
- Đơn O60 đã chốt trước ngày N theo P19, mua 2 chiếc, cùng cách giảm và phí giao trên; đã thu thành công và giao đủ. Phân bổ hậu mãi theo hai phần lượng U1, U2 của dòng, không phải hai SKU khác nhau. Chính sách cũ cho phép hoàn đúng tiền hàng thực trả của phần lượng được duyệt, không hoàn phí giao, không tính lại phần khách giữ.
- Lúc 12:00 ngày N, khoản hoàn F1 cho U1 đã được duyệt, đã dành tiền nhưng chưa có kết quả cuối. Chưa có khoản hoàn nào hoàn tất. Một yêu cầu F2 khác mã nhưng cũng nhắm đúng U1 vừa tới.

Hãy bàn giao một bảng đối chiếu với năm hàng: giá công bố hiện tại, bản tính mua mới 2 chiếc, tổng đã thu O60, tiền đang dành cho F1 và tiền hoàn đã hoàn tất. Với mỗi hàng, ghi số tiền, nguồn/bản căn cứ và điều không được suy ra. Sau đó tính thu ròng của O60 nếu chỉ F1 hoàn thành; viết ba tiêu chí Given–When–Then về P21 tới sớm, F2 chồng phần lượng và kết quả F1 gửi lại. Không tự coi F2 là trả chiếc U2 chỉ vì khách đã mua hai chiếc.

<details>
<summary>Gợi ý tự đối chiếu bài thực hành</summary>

**Bài 1.** Lúc 09:59 dùng P10, 120.000 đồng, vì P11 chưa có hiệu lực dù đã tới. Lúc 10:03 dùng P11, 130.000 đồng, vì P10 đã hết khoảng áp dụng. Giữ định danh bản, phạm vi chào bán/kênh/tiền tệ, khoảng hiệu lực và dấu thời điểm nhận để giải thích tin cũ về muộn. Hai payload khác nhau cho cùng định danh/phiên bản là xung đột cần xác minh, không được tự chọn một bằng giờ nhận hoặc giá thấp hơn; phần giao dịch cần giá đó phải đi theo kết quả chặn/chờ đã được đặc tả.

**Bài 2.** Trước giảm là 300.000 đồng; giảm riêng 30.000 còn 270.000; giảm mã thêm 20.000 còn 250.000 tiền hàng. Cộng phí giao, tổng đã thu là **265.000 đồng**. Mỗi chai có tiền hàng thực trả **125.000 đồng**, nên nghĩa vụ hoàn của một chai là 125.000. Khi có kết quả hoàn thành, thu ròng còn **140.000 đồng** = 125.000 tiền chai giữ lại + 15.000 phí giao. Dùng bản giá và phân bổ đã chốt cùng chính sách, lượng đã giao, lượng được trả, số tiền đã/đang hoàn. Giá 170.000 và việc mã cũ hết hạn cho mua mới không sửa các căn cứ này. Tin kết quả gửi lại hai lần vẫn chỉ có **125.000 đồng** hoàn thành hợp lệ cho nghĩa vụ gốc, không phải 250.000 đồng.

**Bài 3.** Có thể viết:

1. **Given** giỏ chưa có bảo đảm giá và nguồn hiện hành xác nhận 270.000 đồng cho đúng V, **When** khách chuẩn bị chốt từ kết quả tìm kiếm 250.000 đồng, **Then** cung cấp giá 270.000 và yêu cầu khách chấp nhận theo chính sách trước khi nhận cam kết; không tự thu từ sự đồng ý với 250.000.
2. **Given** chỉ có một chiếc khả dụng và chưa có phân bổ, **When** K1 và K2 cùng giữ một chiếc, **Then** chỉ một yêu cầu có thể giữ thành công; yêu cầu còn lại nhận kết quả thiếu hàng. Tổng lượng giữ hợp lệ không vượt một, bất kể khách nào thắng.
3. **Given** mã của K1 đã được tiếp nhận với đúng nội dung, **When** K1 gửi lại mã và nội dung đó, **Then** trả về cùng tiến độ/kết quả gốc. Không giữ thêm, tạo thêm đơn hoặc thu thêm. Quy tắc này đúng cả khi K1 thắng, thua hoặc còn đang xử lý.

Nếu nguồn giá lỗi và không có giá áp dụng đủ căn cứ, 270.000 không còn là dữ kiện đã xác nhận. Theo chính sách cần chốt giá hiện hành, chưa thể nhận cam kết giá hoặc khởi tạo một khoản thu mới. Không mặc định về 250.000 từ chỉ mục và không biến lỗi thành giá 0 đồng. Phần ảnh đúng cấu hình vẫn có thể đúng; lỗi nguồn giá không tự chứng minh mọi dữ liệu đều sai.

**Bài 4.** Bảng đối chiếu tham khảo:

| Nội dung | Kết quả lúc 12:00 ngày N | Căn cứ | Không được suy ra |
|---|---:|---|---|
| Giá công bố hiện tại | 220.000/chiếc | P20 đúng phạm vi, đang có hiệu lực | P21 tới sớm hoặc P19 tới muộn được thay P20 |
| Bản tính mua mới 2 chiếc | 376.000 | P20: 440.000 − 44.000 − 40.000 + 20.000 | Khách đã chấp nhận hoặc tiền đã thu chỉ vì có bản tính |
| Tổng đã thu O60 | 340.000 | Bản chốt P19: 400.000 − 40.000 − 40.000 + 20.000; giao dịch thu thành công | Đổi tổng cũ thành 376.000 để khớp trang hiện tại |
| Tiền đang dành cho F1 | 160.000 | Tiền hàng O60 là 320.000, chia đều U1/U2; F1 dành U1 | Khoản dành này đã hoàn thành hoặc U1 còn được dành thêm cho F2 |
| Tiền hoàn đã hoàn tất | 0 | Chưa có kết quả hoàn thành đã kiểm chứng | Thu ròng đã giảm ngay khi duyệt F1 |

Nếu chỉ F1 hoàn thành, đã hoàn là **160.000 đồng**, tiền đang dành cho F1 trở về 0 và thu ròng O60 là **180.000 đồng** = 160.000 tiền U2 + 20.000 phí giao. Phải chuyển nghĩa vụ từ đang xử lý sang hoàn thành đúng một lần, không vừa giữ 160.000 trong cả hai cột. Giá 220.000 hoặc 240.000 không là căn cứ hoàn cho O60.

Ba tiêu chí tham khảo:

1. **Given** đang là ngày N và P21 chỉ có hiệu lực ngày N+1, **When** P21 tới trước hoặc bản sao P19 tới sau P20, **Then** công bố và tính giỏ mới vẫn dùng P20; giữ dấu vết hai bản kia mà không ghi lùi hoặc áp sớm giá.
2. **Given** F1 đã dành U1 và 160.000 đồng, **When** F2 khác mã cũng yêu cầu U1, **Then** nhận diện chồng nghĩa vụ và trả kết quả xung đột/đang xử lý theo luồng đã định; không tạo khoản dành mới cho U1 và không tự chuyển F2 sang U2. Mã yêu cầu khác không tạo thêm quyền hoàn cho cùng phần lượng.
3. **Given** F1 đã có kết quả hoàn thành hợp lệ 160.000 đồng, **When** cùng kết quả hoặc bản gửi lại của cùng tác động hoàn tới lần nữa, **Then** tổng hoàn hoàn tất vẫn là 160.000 đồng, không phải 320.000; U2 vẫn chưa được trả và thu ròng vẫn là 180.000 đồng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên hệ thống nguồn chưa đủ để khẳng định một giá là giá được phép thu?
2. Thời điểm dữ liệu tới bên nhận và thời điểm có hiệu lực trả lời hai câu hỏi khác nhau nào?
3. Nhãn còn hàng vừa cập nhật có thể thay bằng chứng giữ chiếc cuối không? Vì sao?
4. Khi một chính sách đổi trả mới được công bố, vì sao không tự dùng nó cho mọi đơn lịch sử?
5. Vì sao chỉ chống trùng theo mã yêu cầu hoàn vẫn chưa đủ để ngăn hoàn vượt quyền lợi của một phần lượng?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

**Câu 1.** Một hệ thống có thể chứa nhiều giá theo biến thể, chào bán, đơn vị, kênh, nhóm khách và tiền tệ. Phải biết trường có thẩm quyền, phạm vi, hiệu lực và quy tắc ưu tiên mới chọn được giá áp dụng; tên hệ thống không quyết định các điều kiện đó.

**Câu 2.** Thời điểm nhận cho biết bên sử dụng đã biết bản dữ liệu từ khi nào. Thời điểm có hiệu lực cho biết điều kiện được phép áp dụng từ/lúc nào. Tới sớm không cho phép áp sớm; tới muộn không biến khoảng công bố cũ thành khoảng đã cập nhật đúng.

**Câu 3.** Không. Nhãn là kết quả quan sát ở một thời điểm; một yêu cầu khác có thể dành chiếc đó ngay sau quan sát. Phải kiểm chứng và dành lượng đúng tài nguyên tại ranh giới cam kết, sao cho tổng giữ hợp lệ không vượt lượng được phép bán.

**Câu 4.** Đơn cũ đã có căn cứ quyền lợi được chấp nhận và lịch sử thực hiện riêng. Cần xác định bản chính sách áp dụng cho đơn đó và cách thay đổi được phê duyệt, nếu có; việc công bố bản mới cho mua mới tự nó không sửa căn cứ hậu mãi của đơn cũ.

**Câu 5.** Hai mã khác nhau vẫn có thể yêu cầu cùng phần lượng và cùng nghĩa vụ tiền. Ngoài nhận diện lần gửi lại, phải đối chiếu lượng/tiền đã dành và đã hoàn của giao dịch gốc; nếu không, mỗi yêu cầu riêng đều có vẻ hợp lệ nhưng tổng lại vượt quyền hoàn.

</details>

## Checklist nghiệm thu

- [ ] Gắn từng trường bán hàng quan trọng với nguồn có thẩm quyền và phạm vi được quyết định.
- [ ] Xác định đúng chào bán, biến thể, đơn vị, kênh, tiền tệ và nhóm khách trước khi chọn bản giá hoặc khả dụng.
- [ ] Phân biệt khoảng hiệu lực, thời điểm nhận, thời điểm đánh giá và thời điểm chấp nhận; nêu cơ sở thời gian và quy tắc biên.
- [ ] Kiểm thử bản tương lai tới sớm, bản cũ tới muộn và cùng định danh nhưng nội dung xung đột mà không ghi đè tùy tiện.
- [ ] Đặc tả riêng công bố trên trang, tính giỏ, giữ tài nguyên và chấp nhận đơn; không suy diễn chúng là một trạng thái.
- [ ] Cho khách nhận biết và chấp nhận lại điều kiện thay đổi trước chốt theo đúng chính sách bảo đảm của giỏ.
- [ ] Kiểm thử hai khách cùng mua chiếc cuối bằng tổng phân bổ thực, không chỉ bằng độ mới của nhãn còn hàng.
- [ ] Giữ căn cứ đã chốt và phân bổ ưu đãi theo dòng/phần lượng để tính được hoàn một phần mà không dùng giá hiện tại.
- [ ] Phân biệt tiền chưa rõ, tiền đang dành cho hoàn và tiền đã hoàn; đối soát thu ròng chỉ bằng tác động hoàn đã hoàn tất.
- [ ] Kiểm thử cả yêu cầu gửi lại cùng mã và yêu cầu khác mã nhưng chồng cùng quyền lượng/tiền; không tạo thêm nghĩa vụ hợp lệ.
- [ ] Định nghĩa kết quả thiếu dữ liệu, nguồn lỗi hoặc xung đột, bước xử lý tiếp theo và điều kiện kết thúc chờ; không mặc định thành 0.

## 8. Ghi nhớ khi bàn giao yêu cầu

Mỗi trường bán hàng cần có nguồn quyết định, phạm vi và thời điểm áp dụng. Các bản sao để hiển thị, chỉ mục tìm kiếm hoặc dữ liệu đã lưu để tăng tốc không được tự vượt quyền của nguồn quyết định khi nhận cam kết.

Phân tích cập nhật không dừng ở việc đo một lần truyền dữ liệu mất bao lâu. Nó phải xác định khách được thấy gì, điều kiện nào cần tính lại, khi nào hàng hoặc quyền ưu đãi được dành và khi nào bản tính trở thành căn cứ lịch sử của từng dòng đơn.

Một luồng đáng tin giữ được hai điều cùng lúc: mua mới được đánh giá theo điều kiện đang áp dụng, còn đơn đã chốt vẫn giải thích được giá đã nhận, lượng đã cam kết và tiền được hoàn. “Đồng bộ cho mới” không phải lý do hợp lệ để xóa sự phân biệt đó.

## Tài liệu tham khảo

Các tài liệu chính thức sau giúp đối chiếu những cách biểu diễn dữ liệu cụ thể. Chính sách, mã bản và các phép tính trong bài là giả định học tập; không suy ra một nền tảng có sẵn đúng toàn bộ luồng mẫu.

1. [commercetools — Product Projections](https://docs.commercetools.com/api/projects/productProjections): đối chiếu bản current/staged và việc chọn dữ liệu theo ngữ cảnh cửa hàng, giá và nguồn tồn khi phục vụ trang sản phẩm.
2. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): đối chiếu ý nghĩa available, committed, unavailable và incoming; dùng để kiểm tra vì sao tổng tại kho không đồng nghĩa lượng còn có thể bán.
3. [Stripe — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): xem các mục Event ordering và Handle duplicate events để đối chiếu rủi ro sự kiện tới khác thứ tự và gửi lại; không dùng giờ nhận làm bằng chứng thay đổi nghiệp vụ mới.
4. [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): đối chiếu nhận diện lần thử lại và kiểm tra tham số khác với yêu cầu gốc. Khi đặc tả nghiệp vụ, vẫn phải quyết định phạm vi và thời hạn nhận diện; không mặc định một khóa kỹ thuật bảo đảm quyền lợi của đơn vô thời hạn.
