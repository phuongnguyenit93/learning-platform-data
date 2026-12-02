# Phân biệt giao diện dễ nhìn với giao diện giúp hoàn thành công việc

Một ứng dụng có thể có màu sắc hài hòa, ảnh minh họa đẹp, chuyển động mượt và nút bấm tinh tế nhưng vẫn khiến người dùng mất nhiều thời gian để làm xong việc. Ngược lại, một giao diện ít trang trí có thể giúp họ tìm đúng chức năng, nhập thông tin không nhầm lẫn và hoàn thành tác vụ nhanh chóng.

Trong **tương tác người – máy (Human–Computer Interaction, HCI)**, vẻ ngoài là một thành phần quan trọng của thiết kế, nhưng chưa đủ để đánh giá một hệ thống. Mục tiêu là hiểu **con người muốn đạt kết quả gì, tương tác với chương trình như thế nào và giao diện có hỗ trợ họ đạt kết quả đó trong bối cảnh thực tế hay không**.

Ví dụ: người dùng mở ứng dụng ngân hàng để chuyển tiền. Màn hình có đẹp đến đâu cũng không giải quyết được vấn đề nếu họ không tìm thấy nút chuyển khoản, không biết giao dịch đã gửi hay chưa, hoặc phát hiện sai người nhận sau khi xác nhận.

Sau bài học, người đọc có thể:

- Phân biệt tính thẩm mỹ thị giác, tính hữu dụng, tính khả dụng và trải nghiệm người dùng.
- Phân tích một giao diện từ mục tiêu, tác vụ, ngữ cảnh và trạng thái tương tác.
- Nhận diện thiết kế gây khó khăn dù có hình thức hấp dẫn.
- Đề xuất cải tiến dựa trên nguyên tắc HCI, khả năng tiếp cận và phòng tránh lỗi.
- Thiết kế một phép kiểm thử khả dụng nhỏ, chọn chỉ số đo và giải thích kết quả đúng phạm vi.

## 1. “Dễ nhìn” và “giúp hoàn thành công việc” là hai câu hỏi khác nhau

**Giao diện dễ nhìn** thường được đánh giá qua bố cục, màu sắc, kiểu chữ, độ cân đối, khoảng trắng, tính nhất quán thị giác và mức độ dễ đọc. Những yếu tố này giúp người dùng cảm thấy giao diện rõ ràng, tin cậy hoặc dễ chịu khi tiếp xúc.

**Giao diện giúp hoàn thành công việc** cần đi xa hơn: người dùng phải tìm được chức năng phù hợp, hiểu bước cần thực hiện, nhập hoặc chọn đúng dữ liệu, nhận phản hồi từ hệ thống và kiểm tra được kết quả cuối cùng.

Hãy phân biệt một số khái niệm gần nhau:

| Khái niệm | Câu hỏi cốt lõi | Ví dụ |
| --- | --- | --- |
| **Thẩm mỹ thị giác** (visual aesthetics) | Giao diện có đẹp, cân đối, hài hòa và dễ quan sát không? | Màu sắc nhất quán, chữ rõ, bố cục thoáng |
| **Tính hữu dụng** (utility) | Hệ thống có chức năng người dùng thực sự cần không? | Ứng dụng học tập có chức năng xem tiến độ bài học |
| **Tính khả dụng** (usability) | Với chức năng đã có, người dùng có đạt mục tiêu hiệu quả, ít tốn công và dễ hiểu không? | Người học tìm bài cần học và mở được trong vài bước rõ ràng |
| **Khả năng tiếp cận** (accessibility) | Người có khả năng, thiết bị và cách tương tác khác nhau có dùng được không? | Biểu mẫu hỗ trợ bàn phím và trình đọc màn hình |
| **Trải nghiệm người dùng** (UX) | Trước, trong và sau khi sử dụng, toàn bộ trải nghiệm có đáp ứng kỳ vọng, nhu cầu và cảm nhận không? | Người học hiểu kết quả, tin tưởng dữ liệu tiến độ và muốn tiếp tục |

Các khái niệm có liên quan nhưng không đồng nhất. Một giao diện dễ đọc có thể giúp tăng tính khả dụng; một thao tác hiệu quả có thể tạo cảm nhận tốt về trải nghiệm. Tuy vậy, không thể chỉ nhìn ảnh chụp màn hình rồi kết luận hệ thống “dễ sử dụng”.

Trong một bối cảnh sử dụng cụ thể, tính khả dụng thường được xem xét theo ba khía cạnh:

1. **Hiệu quả đạt mục tiêu (effectiveness):** người dùng có làm xong việc và làm đúng không?
2. **Hiệu suất thực hiện (efficiency):** họ mất bao nhiêu thời gian, thao tác và công sức để đạt kết quả?
3. **Mức độ hài lòng (satisfaction):** quá trình sử dụng có gây khó chịu, căng thẳng, thiếu tin tưởng hay không?

Ví dụ, một người đặt vé thành công nhưng phải thử sai sáu lần mới tìm được nút thanh toán: tác vụ **đã hoàn thành** nhưng hiệu suất và trải nghiệm vẫn cần cải thiện.

## 2. Đánh giá từ mục tiêu của con người, không chỉ từ màn hình

Trong khoa học máy tính, chương trình nhận dữ liệu đầu vào, thay đổi trạng thái và tạo đầu ra. Giao diện là một phần của con đường kết nối hành động của người dùng với các thay đổi đó. Nếu màn hình không cho biết người dùng đang ở bước nào hoặc tác vụ đã thành công chưa, họ phải tự đoán trạng thái của hệ thống.

Trước khi xem giao diện đẹp hay xấu, hãy hỏi:

- **Ai đang sử dụng?** Người mới, người đã thành thạo, người cao tuổi, người dùng bàn phím hoặc công nghệ hỗ trợ có thể cần những cách tương tác khác nhau.
- **Họ muốn hoàn thành việc gì?** Chẳng hạn nộp bài tập, đặt lịch khám, tìm hóa đơn, xuất báo cáo.
- **Bối cảnh sử dụng là gì?** Điện thoại màn hình nhỏ, mạng chập chờn, nơi đông người, ánh sáng mạnh, công việc cần thao tác lặp lại?
- **Khi nào được coi là thành công?** Không chỉ bấm nút “Gửi”, mà phải biết bài đã nộp, thông tin đã được lưu hoặc giao dịch đã xử lý.
- **Những điều gì có thể sai?** Nhập sai, mất mạng, hết phiên đăng nhập, không có quyền, dữ liệu không tồn tại, nhấn nút hai lần.

### 2.1. Từ mục tiêu đến luồng tác vụ

Ví dụ một người học muốn **nộp bài tập trước hạn**. Chuỗi hành động có thể là:

~~~text
Mục tiêu: Nộp bài tập thành công
    ↓
Tìm đúng môn học
    ↓
Mở đúng bài tập
    ↓
Đọc yêu cầu và hạn nộp
    ↓
Chọn tệp cần nộp
    ↓
Kiểm tra tên tệp / định dạng
    ↓
Xác nhận nộp
    ↓
Nhìn thấy trạng thái "Đã nộp" và thời điểm ghi nhận
~~~

Từng bước có thể tạo ra rào cản. Nếu nút “Nộp bài” đẹp nhưng ẩn dưới một menu khó hiểu, người học vẫn có thể không đạt mục tiêu. Nếu nút “Nộp” hoạt động nhưng không có xác nhận, người học khó biết liệu cần thực hiện lại hay không.

### 2.2. Phân biệt hành động và kết quả

Có ba mức cần kiểm tra:

| Mức độ | Câu hỏi | Ví dụ nộp bài |
| --- | --- | --- |
| **Tìm thấy** | Người dùng có biết phải làm gì và làm ở đâu không? | Tìm được bài tập và chức năng nộp |
| **Thực hiện đúng** | Người dùng có thao tác chính xác không? | Chọn đúng tệp, nhận thông báo nếu sai định dạng |
| **Xác minh kết quả** | Người dùng có bằng chứng rằng mục tiêu đã đạt không? | Nhìn thấy trạng thái đã nộp và có thể xem tệp |

Một giao diện hoàn thành tốt việc **tìm thấy nút** nhưng không cung cấp **xác nhận kết quả** vẫn có lỗ hổng trong trải nghiệm tác vụ.

## 3. Vì sao giao diện trông đẹp vẫn có thể khó dùng?

Người dùng đôi khi đánh giá giao diện hấp dẫn là dễ sử dụng ngay từ cái nhìn đầu tiên. Ấn tượng ban đầu có giá trị, nhưng cần được kiểm chứng bằng hành vi thực tế. Một số tình huống điển hình:

### 3.1. Tối giản quá mức

Một thanh công cụ chỉ hiển thị các biểu tượng không có nhãn:

~~~text
[ ☆ ]   [ ⇧ ]   [ ⧉ ]   [ ⋮ ]
~~~

Người đã quen ứng dụng có thể hiểu, nhưng người mới phải thử từng biểu tượng. Dùng nhãn hoặc tooltip phù hợp giúp tăng khả năng nhận biết. Với chức năng quan trọng, chữ “Lưu bản nháp” rõ nghĩa hơn một biểu tượng có thể bị hiểu theo nhiều cách.

### 3.2. Tương phản yếu và chữ nhỏ

Màu chữ nhạt trên nền gần cùng tông có thể tạo vẻ “tinh tế” trên ảnh mẫu nhưng khó đọc khi dùng ngoài trời, trên màn hình kém chất lượng hoặc với người có thị lực hạn chế. Khoảng trắng không bù đắp được sự thiếu rõ ràng của thông tin bắt buộc.

### 3.3. Chuyển động bắt mắt nhưng ngắt quãng công việc

Một hiệu ứng xuất hiện kéo dài khi đổi trang có thể tạo ấn tượng tốt trong bản trình diễn. Nếu người dùng phải mở hàng chục mục mỗi ngày, hiệu ứng có thể gây chậm trễ hoặc mất tập trung. Chuyển động chỉ nên giúp người dùng hiểu thay đổi trạng thái, mối quan hệ giữa các phần giao diện hoặc phản hồi thao tác.

### 3.4. “Một màn hình thật sạch” bằng cách giấu chức năng

Ẩn mọi thao tác dưới các menu phụ giúp trang chính thoáng hơn nhưng có thể khiến người dùng mất dấu chức năng hay dùng. Sự đơn giản nhìn thấy được đôi khi chuyển gánh nặng sang trí nhớ và số bước phải đi.

### 3.5. Nút hành động nổi bật nhưng không rõ hệ quả

Nút “Tiếp tục” rất đẹp nhưng không cho biết tiếp tục đến bước kiểm tra, thanh toán hay đăng ký dịch vụ sẽ khiến người dùng lo lắng. Với hành động có hệ quả quan trọng, nhãn cần nói rõ tác dụng.

**Kết luận của phần này:** thẩm mỹ có thể hỗ trợ sự tập trung, khả năng đọc và niềm tin, nhưng phải được đánh giá trong luồng công việc chứ không chỉ ở một màn hình tĩnh.

## 4. Các nguyên tắc giúp giao diện thực sự hỗ trợ tác vụ

### 4.1. Hiển thị trạng thái của hệ thống

Khi người dùng thao tác, hệ thống cần phản hồi kịp thời, dễ hiểu và đúng sự thật.

| Tình huống | Phản hồi nên có |
| --- | --- |
| Đang tải dữ liệu | Trạng thái tải hoặc vùng nội dung tạm thời |
| Đã lưu thành công | Xác nhận “Đã lưu” và thông tin liên quan |
| Mạng mất kết nối | Thông báo kết nối gián đoạn và hướng xử lý |
| Không có dữ liệu | Giải thích “Chưa có bài học” thay vì trang trắng |
| Hành động thất bại | Nói rõ lỗi, giữ dữ liệu đã nhập khi có thể, cho phép thử lại an toàn |

Một nút “Gửi” chuyển màu sau khi nhấn chưa đủ chứng minh hệ thống đã nhận dữ liệu. Với thao tác gửi dữ liệu quan trọng, nên hiển thị trạng thái gửi và xác nhận khi máy chủ đã xử lý thành công.

### 4.2. Dùng ngôn ngữ quen thuộc với người dùng

Tên chức năng nên mô tả công việc người dùng đang nghĩ đến. Người học tìm “Nộp bài” dễ hơn một nút chỉ ghi “Submit payload”; người mua hàng hiểu “Phí vận chuyển” hơn “Logistics surcharge”. Thuật ngữ kỹ thuật vẫn có chỗ trong công cụ chuyên môn, nhưng phải phù hợp nhóm người dùng.

### 4.3. Giúp nhận ra thay vì bắt nhớ

Người dùng không nên phải nhớ tên mã lệnh, trạng thái ở màn trước hoặc vị trí một chức năng ẩn. Gợi ý, tên trường rõ ràng, menu dễ dự đoán, ví dụ định dạng và lịch sử gần đây có thể giảm gánh nặng ghi nhớ.

### 4.4. Tổ chức thông tin theo ưu tiên

Thông tin quan trọng và hành động chính phải dễ nhận thấy. Bố cục có thể theo thứ tự:

1. Người dùng đang làm gì?
2. Thông tin nào phải đọc trước khi quyết định?
3. Hành động chính là gì?
4. Có lựa chọn phụ hoặc đường quay lại nào?

Cỡ chữ, độ tương phản, khoảng cách và nhóm thông tin nên tạo **thứ bậc thị giác** phù hợp với thứ tự công việc. Không nên dùng màu nổi cho quảng cáo hoặc chức năng phụ làm lu mờ hành động chính.

### 4.5. Nhất quán giữa các màn hình

Nếu nút “Lưu” thường nằm ở góc phải phía dưới, việc đột ngột chuyển sang góc khác ở một màn tương tự dễ gây nhầm. Cùng tên gọi nên chỉ cùng khái niệm; cùng kiểu nút nên dẫn tới hành vi nhất quán. Điều này giúp người dùng áp dụng điều đã học ở màn trước.

### 4.6. Ngăn lỗi trước khi phải sửa lỗi

Ví dụ, với biểu mẫu đặt lịch:

- Chỉ hiển thị ngày và khung giờ hợp lệ nếu đã biết.
- Ghi rõ định dạng thông tin cần nhập.
- Phát hiện dữ liệu thiếu hoặc bất thường trước khi gửi.
- Đưa thông báo lỗi cạnh trường liên quan, diễn đạt cách sửa.
- Cho phép sửa mà không mất dữ liệu đã nhập.

Đừng buộc người dùng đi hết quy trình rồi chỉ nhận được thông báo “Có lỗi xảy ra” không có chỉ dẫn.

### 4.7. Có thể phục hồi và kiểm soát hành động

Cho phép “Quay lại”, “Sửa”, “Hủy”, “Hoàn tác” trong những tình huống thích hợp. Nhưng không phải thao tác nào cũng có thể hoàn tác: chuyển tiền, xóa dữ liệu vĩnh viễn hoặc công bố thông tin có thể cần xác nhận bổ sung và cơ chế bảo vệ từ hệ thống.

### 4.8. Hỗ trợ nhiều cách tiếp cận

Người dùng có thể thao tác bằng chuột, bàn phím, màn hình cảm ứng, đọc màn hình hoặc phóng to giao diện. Thiết kế cần duy trì khả năng nhận biết và điều khiển ở các cách sử dụng đó, thay vì giả định tất cả đều nhìn và chạm vào cùng một vị trí.

## 5. Tình huống so sánh: hai giao diện chuyển khoản

Xét tác vụ: **chuyển một khoản tiền tới đúng người nhận và biết chắc giao dịch đã được xử lý**. Hai giao diện sau là ví dụ giả định để phân tích, không mô tả sản phẩm cụ thể.

### Phương án A: ấn tượng về hình thức

- Trang chính có ảnh nền lớn và nhiều hiệu ứng.
- Chức năng chuyển khoản nằm sau biểu tượng ba chấm không có tên.
- Trường nhập số tiền không cho thấy rõ đơn vị.
- Nút cuối ghi “Tiếp tục” mà không rõ khi nào tiền sẽ được gửi.
- Khi nhấn nút, chỉ có vòng quay rồi ứng dụng trở về trang chính.
- Nếu mạng chập chờn, không có thông tin giao dịch đã được ghi nhận hay chưa.

### Phương án B: thiết kế theo tác vụ

- Chức năng “Chuyển tiền” được đặt ở vị trí dễ tìm.
- Màn hình có các trường rõ nhãn “Người nhận”, “Số tài khoản”, “Số tiền (VND)”, “Nội dung”.
- Hệ thống kiểm tra dữ liệu trước khi thực hiện; các trường lỗi có thông báo cụ thể.
- Có bước xem lại người nhận, số tiền và phí trước khi xác nhận giao dịch.
- Trong lúc xử lý, trạng thái được hiển thị và ngăn gửi trùng khi phù hợp.
- Sau khi máy chủ xác nhận, giao diện cung cấp trạng thái và mã giao dịch/biên nhận; khi kết quả chưa rõ, giao diện hướng dẫn kiểm tra lịch sử trước khi thử lại.

| Tiêu chí | Phương án A | Phương án B |
| --- | --- | --- |
| Tìm chức năng | Phải khám phá menu ẩn | Có nhãn công việc rõ ràng |
| Hiểu dữ liệu | Thiếu đơn vị và hướng dẫn | Trường có nhãn, đơn vị và kiểm tra |
| Biết hệ quả thao tác | Nút không rõ nghĩa | Có bước xem lại và xác nhận |
| Xử lý lỗi | Thông báo chung hoặc không phản hồi | Nêu lỗi và cách xử lý |
| Xác nhận hoàn tất | Không biết đã chuyển hay chưa | Có trạng thái, tham chiếu và biên nhận |
| Hình thức | Có thể hấp dẫn | Vẫn có thể đẹp và nhất quán |

Phương án B có khả năng giúp hoàn thành công việc tốt hơn **theo các đặc điểm đã mô tả**, nhưng vẫn phải được kiểm thử trên người dùng thật. Đặc biệt, với chuyển khoản, không thể chỉ tối ưu số lần nhấn mà bỏ qua bước xác minh thông tin quan trọng.

### 5.1. Giao diện thể hiện máy trạng thái của tác vụ

Có thể hình dung quy trình chuyển tiền bằng sơ đồ trạng thái:

~~~text
[Nhập thông tin]
       |
       v
[Kiểm tra dữ liệu] ---- không hợp lệ ---> [Sửa trường lỗi]
       |                                       |
    hợp lệ <-----------------------------------+
       |
       v
[Xem lại giao dịch]
       |
       v
[Xác nhận] --> [Đang xử lý] --> [Thành công]
                    |
                    +----------> [Thất bại, có thể sửa/thử lại]
                    |
                    +----------> [Chưa xác định, cần tra cứu trạng thái]
~~~

Trong thiết kế giao diện, mỗi trạng thái phải có nội dung và hành động phù hợp. “Chưa xác định” khác với “Thất bại”; hướng dẫn bấm gửi lại ngay có thể làm phát sinh giao dịch trùng trong một số hệ thống. Cơ chế giao dịch an toàn cần được xử lý cả ở tầng ứng dụng và máy chủ.

Đây là điểm kết nối HCI với nền tảng khoa học máy tính: **một quy trình giao diện cũng là chuỗi trạng thái, điều kiện chuyển trạng thái, dữ liệu đầu vào và kết quả đầu ra**. Lỗi trải nghiệm đôi khi bắt nguồn từ việc mô hình hóa hoặc thể hiện trạng thái không chính xác, chứ không chỉ từ chọn màu và căn lề.

## 6. Trường hợp khác: nền tảng học tập

Một người học muốn tìm bài “Cấu trúc dữ liệu hàng đợi” và tiếp tục học từ vị trí trước đó.

**Thiết kế dễ nhìn nhưng cản trở tác vụ:**

- Các thẻ bài học có hình minh họa lớn nhưng tiêu đề bị cắt quá sớm.
- Không có tìm kiếm hoặc bộ lọc theo chủ đề.
- Nhấp vào thẻ luôn mở bài đầu tiên của chương.
- Tiến độ hiển thị bằng vòng tròn màu nhưng không có phần trăm hoặc tên trạng thái.
- Bài đã học, bài đang học và bài chưa học có màu gần giống nhau.

**Thiết kế hỗ trợ tác vụ:**

- Có tìm kiếm theo tên bài và đường dẫn chương/mục rõ ràng.
- Tiêu đề đầy đủ hoặc có cách xem khi bị rút gọn.
- Nút “Tiếp tục học” đưa người dùng đến đúng vị trí đã lưu.
- Tiến độ có thông tin dạng chữ như “Đã hoàn thành 6/10 bài”.
- Nếu tải bài thất bại, giao diện thông báo và cho phép thử lại.
- Trên màn hình nhỏ, tìm kiếm và thao tác chính vẫn truy cập được.

Ở đây, công nghệ tìm kiếm, lưu tiến độ và truy xuất dữ liệu quyết định khả năng hỗ trợ công việc. Thiết kế giao diện phải dựa trên những trạng thái và chức năng thực sự mà hệ thống có.

## 7. Khả năng tiếp cận là một phần của khả năng hoàn thành công việc

Không thể kết luận giao diện giúp hoàn thành tác vụ nếu chỉ kiểm tra bằng chuột trên một màn hình lớn. Một số kiểm tra quan trọng gồm:

| Tình huống | Vấn đề có thể gặp | Cách thiết kế |
| --- | --- | --- |
| Người dùng chỉ dùng bàn phím | Không thể mở menu hoặc kích hoạt nút | Mọi điều khiển thiết yếu có thể lấy focus và thao tác bằng bàn phím |
| Người dùng dùng trình đọc màn hình | Nút chỉ có biểu tượng, trường thiếu nhãn | Tên điều khiển và nhãn trường có thể được công nghệ hỗ trợ đọc |
| Người dùng khó phân biệt màu | Lỗi chỉ được đánh dấu bằng viền đỏ | Kèm thông báo lỗi bằng chữ và dấu hiệu khác ngoài màu sắc |
| Người dùng phóng to nội dung | Trường/nút bị che hoặc tràn màn hình | Bố cục thích ứng, nội dung không mất khi phóng to |
| Người dùng màn hình cảm ứng | Vùng chạm quá nhỏ, nút quá sát nhau | Kích thước và khoảng cách vùng chạm hợp lý |
| Người dùng mạng chậm | Chỉ thấy màn hình trắng và tưởng ứng dụng hỏng | Hiển thị trạng thái tải, lỗi và cách phục hồi |

### 7.1. Ví dụ trường nhập có nhãn và lỗi rõ ràng

Đoạn HTML minh họa nguyên tắc liên kết nhãn, gợi ý và thông báo lỗi:

~~~html
<label for="email">Email nhận thông báo</label>
<input
  id="email"
  name="email"
  type="email"
  autocomplete="email"
  aria-describedby="email-hint email-error"
  aria-invalid="true"
>
<p id="email-hint">Nhập địa chỉ bạn có thể truy cập.</p>
<p id="email-error">Email chưa đúng định dạng. Hãy kiểm tra lại.</p>
~~~

Trong ví dụ này, `aria-invalid="true"` thể hiện **trạng thái hiện đang có lỗi**. Khi dữ liệu hợp lệ, ứng dụng phải cập nhật trạng thái và ẩn/xóa thông báo lỗi tương ứng. Mã minh họa cấu trúc, chưa phải một biểu mẫu hoàn chỉnh với xử lý submit, focus và thông báo động. Việc đặt `<label>` đúng chỗ giúp người dùng nhấp vào chữ để chọn trường và hỗ trợ công nghệ đọc màn hình.

Khả năng tiếp cận không chỉ là thêm thuộc tính vào mã HTML. Cần **thử thao tác thực tế**: di chuyển bằng phím Tab, kích hoạt bằng Enter/Space khi thích hợp, kiểm tra thứ tự focus, phóng to và dùng trình đọc màn hình nếu có điều kiện.

## 8. Đo giao diện bằng kết quả tác vụ

Hỏi “Bạn thấy giao diện có đẹp không?” chỉ đo cảm nhận về hình thức. Để đánh giá khả năng giúp hoàn thành việc, hãy thiết kế **tác vụ có mục tiêu và tiêu chí thành công quan sát được**.

Ví dụ kiểm thử: “Bạn vừa học xong chương về thuật toán. Hãy tìm bài kiểm tra của chương và gửi câu trả lời. Cho biết bằng chứng nào cho thấy bài đã được nộp.”

### 8.1. Những chỉ số hữu ích

**Tỷ lệ hoàn thành tác vụ (task completion rate):**

~~~text
Tỷ lệ hoàn thành = Số lượt hoàn thành đúng / Tổng số lượt thực hiện × 100%
~~~

Phải định nghĩa “hoàn thành đúng” trước khi đo. Một người chỉ bấm “Nộp” nhưng chưa có xác nhận lưu bài có thể chưa đáp ứng tiêu chí thành công.

**Thời gian hoàn thành (time on task):** tính từ khi bắt đầu một tác vụ đến khi đạt tiêu chí hoàn thành. Cần quy định rõ cách xử lý lượt thất bại; thời gian trung bình của người thành công không tự phản ánh khó khăn của người không làm xong.

**Số lỗi hoặc lượt thử sai:** đếm việc chọn nhầm chức năng, gửi sai dữ liệu, phải quay lại hoặc phải xin trợ giúp. Phân biệt lỗi của người dùng với lỗi máy chủ.

**Mức độ hài lòng:** có thể dùng câu hỏi sau tác vụ, ví dụ đánh giá từ 1 đến 5 mức độ dễ thực hiện. Đây là **dữ liệu tự báo cáo**, nên đối chiếu với quan sát thực tế.

**Khả năng học:** so sánh tác vụ ở lần đầu và các lần sau. Công cụ chuyên nghiệp có thể mất thời gian làm quen nhưng lại rất hiệu quả khi sử dụng thường xuyên.

### 8.2. Bảng số liệu minh họa

Giả sử hai bản giao diện được thử trong một bài tập minh họa với mỗi bản có 12 lượt tác vụ. Các số liệu dưới đây **được đặt ra để luyện cách đọc kết quả**, không phải kết quả nghiên cứu thực tế.

| Chỉ số | Giao diện A | Giao diện B |
| --- | ---: | ---: |
| Lượt hoàn thành đúng | 8/12 | 11/12 |
| Tỷ lệ hoàn thành | 66,7% | 91,7% |
| Thời gian trung vị của lượt hoàn thành | 240 giây | 150 giây |
| Lượt có ít nhất một lần chọn sai | 5/12 | 2/12 |
| Điểm dễ sử dụng tự báo cáo (trung bình, thang 1–5) | 2,8 | 4,1 |

**Cách diễn giải hợp lý:** trong ví dụ này, giao diện B có kết quả tốt hơn ở những chỉ số đã đo. Tuy nhiên, với số lượt thử nhỏ, không nên khẳng định B chắc chắn tốt hơn cho mọi nhóm người dùng. Cần biết ai đã thử, mức độ quen thuộc, thứ tự thử hai bản, thiết bị và độ khó tác vụ có tương đương hay không. Nếu cùng một người dùng thử cả hai bản, hiệu ứng học từ lần thử đầu cũng có thể làm sai lệch kết quả.

**Không nên chỉ nhìn một chỉ số.** Một giao diện rút ngắn thời gian 20% nhưng khiến người dùng xác nhận nhầm giao dịch nhiều hơn có thể là một thay đổi tệ đối với tác vụ có rủi ro cao.

## 9. Quy trình kiểm thử khả dụng đơn giản

Có thể thực hiện một vòng kiểm thử nhỏ trước khi đầu tư hoàn thiện giao diện. Mục đích là **phát hiện vấn đề để sửa**, không phải chứng minh một sản phẩm tốt bằng mọi giá.

### Bước 1. Chọn tác vụ đại diện

Ưu tiên công việc quan trọng, được sử dụng thường xuyên hoặc dễ gây hậu quả khi sai. Ví dụ: đăng nhập, tìm bài, gửi bài, thanh toán, đổi mật khẩu hoặc tải báo cáo.

### Bước 2. Xác định người dùng và ngữ cảnh

Mời người phù hợp với nhóm mục tiêu, chẳng hạn người học lần đầu dùng nền tảng hoặc giảng viên cần chấm bài. Ghi nhận thiết bị, độ quen thuộc và cách tương tác có ảnh hưởng đến kết quả.

### Bước 3. Viết kịch bản không chỉ đường

Nên giao nhiệm vụ theo mục tiêu:

> “Bạn cần gửi bài tập của chương này trước hạn. Hãy thực hiện và cho biết khi nào bạn chắc chắn bài đã được nộp.”

Không nên viết:

> “Bấm menu ở góc phải, chọn ‘Bài tập’, rồi bấm nút màu xanh.”

Kịch bản thứ hai chỉ kiểm tra khả năng làm theo chỉ dẫn; nó che giấu khó khăn trong việc tự tìm đường.

### Bước 4. Quan sát mà không hướng dẫn quá sớm

Ghi lại người tham gia tìm chức năng ra sao, dừng lại ở đâu, hiểu sai chỗ nào, thao tác vòng lại hay thử nhiều lần. Có thể đề nghị họ nói điều đang nghĩ, nhưng không ép hoặc gợi ý đáp án. Khi cần can thiệp để tiếp tục thử nghiệm, đánh dấu rõ mức trợ giúp đã cung cấp.

### Bước 5. Ghi kết quả nhất quán

Một bảng ghi đơn giản:

| Người tham gia | Hoàn thành đúng? | Thời gian | Lỗi/điểm vướng | Có cần trợ giúp? |
| --- | --- | --- | --- | --- |
| P01 | Có | 2 phút 10 giây | Không thấy trạng thái bài đã lưu | Không |
| P02 | Không | — | Không tìm được chức năng nộp | Có |
| P03 | Có | 3 phút 05 giây | Chọn nhầm tệp rồi sửa lại | Không |

Các dòng này chỉ minh họa **cách ghi biên bản**; khi triển khai thực tế phải ghi số liệu thu được. Cần giải thích cho người tham gia mục đích kiểm thử và xử lý dữ liệu quan sát một cách phù hợp.

### Bước 6. Xác định nguyên nhân và sửa theo ưu tiên

Ví dụ, nếu nhiều người không nhìn thấy nút “Nộp bài”, hãy xem thứ bậc thị giác, nhãn, vị trí và điểm xuất hiện của nút trong luồng tác vụ. Nếu nhiều người gửi nhầm tệp, cần xem cơ chế xem lại, tên tệp và xác nhận. Ưu tiên lỗi ngăn hoàn thành tác vụ, lỗi gây mất dữ liệu và lỗi có hậu quả lớn.

### Bước 7. Kiểm thử lại

Sau khi sửa, cho người dùng phù hợp thử lại bằng cùng mục tiêu và tiêu chí thành công. So sánh hành vi và kết quả; không kết luận chỉ từ cảm giác rằng màn hình mới “gọn hơn”.

## 10. Đánh giá nhanh khi chưa có điều kiện thử với người dùng

**Rà soát theo nguyên tắc HCI (heuristic evaluation)** là cách nhóm thiết kế/đánh giá chủ động kiểm tra giao diện dựa trên những nguyên tắc như: trạng thái rõ ràng, thuật ngữ dễ hiểu, tính nhất quán, ngăn ngừa lỗi, cho phép phục hồi, giảm gánh nặng ghi nhớ và hỗ trợ nhiều cách tương tác.

Có thể sử dụng câu hỏi rà soát sau cho một tác vụ cụ thể:

| Tiêu chí | Câu hỏi kiểm tra |
| --- | --- |
| Định hướng | Người mới có hiểu mình đang ở đâu và bước tiếp theo không? |
| Khám phá | Hành động chính có dễ tìm và được gọi đúng tên không? |
| Dữ liệu | Nhãn trường, đơn vị, yêu cầu và ví dụ có rõ không? |
| Phản hồi | Sau mỗi hành động, có biết hệ thống đang làm gì không? |
| Lỗi | Khi nhập sai hoặc gặp sự cố, có biết cách sửa hoặc thử lại an toàn không? |
| Kết quả | Có bằng chứng rõ ràng rằng mục tiêu đã hoàn thành không? |
| Tiếp cận | Có thể thực hiện bằng bàn phím, phóng to và công nghệ hỗ trợ không? |
| Hiệu suất | Có bước lặp lại hoặc quyết định không cần thiết không? |

Đánh giá chuyên gia giúp tìm nhanh nhiều vấn đề, nhưng không thay thế hoàn toàn kiểm thử với người dùng thực vì người đánh giá có thể đã quá quen cấu trúc sản phẩm.

### 10.1. Ưu tiên sửa lỗi theo mức ảnh hưởng

Có thể phân loại vấn đề thành ba nhóm để quyết định thứ tự xử lý:

1. **Nghiêm trọng:** ngăn hoàn thành công việc, gây nhầm giao dịch, mất dữ liệu hoặc có nguy cơ hậu quả lớn. Cần xử lý trước.
2. **Đáng kể:** khiến nhiều người mất thời gian, phải thử sai, cần trợ giúp hoặc khó truy cập chức năng quan trọng.
3. **Nhỏ:** chưa chặn tác vụ, nhưng làm giảm sự nhất quán, dễ đọc hoặc thoải mái.

Cần xem xét **tần suất, nhóm người bị ảnh hưởng và hậu quả khi lỗi xảy ra**. Một lỗi hiếm nhưng gây mất dữ liệu vẫn có thể cần ưu tiên cao hơn một khó chịu thị giác xảy ra thường xuyên.

## 11. Khi nào nên ưu tiên đẹp và khi nào ưu tiên tốc độ?

Đây không phải lựa chọn “chỉ một trong hai”. Thiết kế tốt tìm cách kết hợp **thứ bậc thị giác rõ ràng, cảm nhận đáng tin cậy và luồng thao tác hiệu quả**. Tuy nhiên, mức độ ưu tiên có thể khác nhau theo bối cảnh:

- **Trang giới thiệu thương hiệu:** ấn tượng thị giác đóng vai trò lớn, nhưng thông điệp và hành động cần thực hiện vẫn phải rõ.
- **Biểu mẫu khai báo hoặc thanh toán:** chính xác, phản hồi, ngăn lỗi và xác minh kết quả là ưu tiên cao.
- **Công cụ dùng hàng trăm lần mỗi ngày:** giảm thao tác lặp lại, hỗ trợ phím tắt, giữ tính nhất quán và tối ưu hiệu suất.
- **Ứng dụng dành cho người mới:** dễ khám phá, tên chức năng rõ và hướng dẫn theo ngữ cảnh thường quan trọng hơn biểu tượng tối giản khó hiểu.
- **Hệ thống có rủi ro cao:** thêm bước xác nhận có thể làm chậm tác vụ một chút nhưng giảm khả năng mắc lỗi nguy hiểm.

Lấy ví dụ nút xác nhận xóa tài khoản. Thiết kế nhanh nhất có thể là một lần bấm duy nhất. Nhưng trong trường hợp này, một bước yêu cầu người dùng đọc rõ hệ quả và xác nhận chủ ý có thể phù hợp hơn. **Ít lần nhấn không luôn đồng nghĩa với khả dụng tốt hơn**.

Cũng không nên cố tình gây khó hoặc che giấu lựa chọn để ép người dùng đi theo mục tiêu của hệ thống, chẳng hạn làm nút hủy đăng ký cực khó tìm. Thiết kế cần tôn trọng mục tiêu và quyền quyết định của người sử dụng.

## 12. Bài tập phân tích một giao diện

Hãy chọn một chức năng quen thuộc như đăng ký học phần, tìm kiếm tài liệu, đặt món, nộp bài tập hoặc xuất báo cáo. Có thể dùng bản phác thảo trên giấy, ảnh thiết kế hoặc phiên bản thử nghiệm.

### Nhiệm vụ A: phát hiện điểm vướng

Ghi lại những nội dung sau:

1. **Người dùng:** ai thực hiện, mức độ quen thuộc ra sao?
2. **Mục tiêu:** kết quả nào được coi là thành công?
3. **Các bước:** từ điểm bắt đầu đến lúc xác minh kết quả.
4. **Trở ngại:** nhãn mơ hồ, thông tin thiếu, thao tác khó tìm, mất phản hồi, không thể sửa lỗi.
5. **Cải tiến:** thay đổi cụ thể nào giúp giải quyết từng trở ngại?

### Nhiệm vụ B: so sánh hai phương án

Giả sử màn hình nộp bài có hai bản:

- **Bản A:** trình bày rất đẹp, biểu tượng tải lên không có nhãn, sau khi gửi chỉ đóng hộp thoại.
- **Bản B:** có nút “Chọn tệp”, hiển thị tên và kích thước tệp, nút “Nộp bài”, trạng thái “Đã nộp lúc…” và đường dẫn xem bài đã nộp.

Hãy trả lời:

1. Những điểm nào của B có liên hệ trực tiếp đến việc hoàn thành tác vụ?
2. Những điểm nào của A vẫn đáng giữ lại khi cải tiến B?
3. Nếu muốn đo bản nào tốt hơn, bạn sẽ giao tác vụ gì và đo tối thiểu hai chỉ số nào?
4. Điều gì xảy ra nếu mất mạng ngay sau khi nhấn “Nộp bài”? Giao diện nên thông báo và cho thao tác như thế nào?
5. Làm sao kiểm tra tác vụ vẫn thực hiện được khi chỉ dùng bàn phím?

**Gợi ý:** B giúp người dùng nhận biết đầu vào, thực hiện và xác minh kết quả; A có thể có ưu điểm về màu sắc, khoảng cách và nhịp điệu thị giác. Kết hợp ưu điểm thị giác với thông tin, phản hồi và trạng thái rõ ràng thường là hướng cải tiến tốt.

## 13. Tổng kết

Khi đánh giá một giao diện, đừng dừng ở câu hỏi “Nó có đẹp không?”. Hãy đặt các câu hỏi gắn với mục tiêu: **Người dùng có tìm được việc cần làm, thực hiện đúng, hiểu phản hồi, xử lý khi gặp lỗi và xác minh được kết quả hay không?**

Những nguyên tắc đáng ghi nhớ:

- **Dễ nhìn** là một thành phần của thiết kế; **giúp hoàn thành công việc** đòi hỏi cả chức năng đúng nhu cầu, luồng thao tác, phản hồi và khả năng phục hồi.
- Một màn hình tĩnh không thể đại diện cho toàn bộ trải nghiệm; cần xem hành trình của người dùng từ mục tiêu tới kết quả.
- Hiệu quả, thời gian, sai sót và cảm nhận của người dùng phải được đo trong bối cảnh tác vụ cụ thể.
- Khả năng tiếp cận, ngăn ngừa lỗi và tính minh bạch của trạng thái hệ thống là điều kiện thiết yếu để nhiều người có thể hoàn thành việc.
- Thiết kế tốt kết hợp thẩm mỹ với tính khả dụng, rồi **kiểm chứng qua hành vi thực tế và cải tiến liên tục**.
