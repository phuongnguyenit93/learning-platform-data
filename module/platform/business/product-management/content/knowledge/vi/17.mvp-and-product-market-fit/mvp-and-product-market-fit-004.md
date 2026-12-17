# Thiết lập chất lượng tối thiểu cho độ tin cậy và niềm tin người dùng

> **Trọng tâm bài học:** Xây sàn chất lượng cho MVP từ lời hứa cốt lõi, để phép thử giá trị không bị nhiễu bởi mất dữ liệu, sai quyền hoặc trạng thái gây hiểu nhầm. **Nguyên tắc cốt lõi:** Thu hẹp phạm vi tính năng trước khi hạ độ trung thực và an toàn của việc đã nhận làm; điều kiện chặn theo rủi ro luôn có hiệu lực ngay cả khi chỉ số trung bình đạt mục tiêu.

## Mục tiêu học tập

- Phân biệt phạm vi giá trị, sàn chất lượng và mức hoàn thiện có thể hoãn trong một MVP.
- Chuyển lời hứa với người dùng thành tiêu chí nghiệm thu có đầu vào, kết quả và bằng chứng kiểm chứng.
- Tính tỷ lệ hoàn thành hành trình từ tử số, mẫu số và thời hạn; phát hiện sai lệch do bỏ lượt chưa có kết quả.
- Thiết kế điều kiện phát hành, tạm dừng và mở lại phù hợp với rủi ro dữ liệu, quyền truy cập và năng lực hỗ trợ.
- Đối chiếu tín hiệu giá trị với chất lượng và chi phí xử lý thủ công trước khi quyết định mở rộng thử nghiệm.

Một MVP có thể chỉ giải quyết một việc rất hẹp, nhưng không được khiến người dùng đoán xem việc đó đã hoàn tất hay chưa. Khi sản phẩm nói “đã lưu”, dữ liệu phải thực sự được lưu theo lời hứa đã công bố. Khi sản phẩm nói một tài liệu là riêng tư, người dùng không được vô tình chia sẻ nó chỉ vì một mặc định khó hiểu.

Trong quản lý sản phẩm, chất lượng tối thiểu là điều kiện để phép thử giá trị có ý nghĩa. Nếu người dùng bỏ đi vì mất dữ liệu, ta chưa thể kết luận rằng họ không cần giải pháp. Ngược lại, một sản phẩm chạy ổn định nhưng không giải quyết vấn đề đáng quan tâm cũng chưa đạt độ phù hợp sản phẩm–thị trường.

Bài học này trình bày cách thu hẹp phạm vi MVP mà vẫn giữ được độ tin cậy và niềm tin: xác định lời hứa cốt lõi, đặt ngưỡng theo rủi ro, chuyển ngưỡng thành điều kiện phát hành, đo trải nghiệm thật và xử lý khi sản phẩm không giữ được lời hứa.

## 1. Chất lượng tối thiểu phục vụ quyết định sản phẩm nào?

Khi xây MVP, nhóm thường cần trả lời các câu hỏi:

- Người dùng có vấn đề này đủ thường xuyên và đủ khó chịu không?
- Giải pháp có giúp họ hoàn thành công việc tốt hơn cách đang dùng không?
- Họ có quay lại, giới thiệu hoặc sẵn sàng trả tiền không?
- Phân khúc nào nhận được giá trị rõ nhất?

Để diễn giải được những tín hiệu ấy, nhóm cần một môi trường sử dụng đủ đáng tin. Chất lượng tối thiểu không nhằm làm sản phẩm “hoàn hảo”; nó nhằm ngăn các sai hỏng làm tổn hại người dùng hoặc làm nhiễu phép thử giá trị.

Có thể phân biệt ba lớp:

| Lớp | Câu hỏi quản lý sản phẩm | Ví dụ |
|---|---|---|
| Phạm vi giá trị | MVP giúp người dùng hoàn thành việc gì? | Ghi công việc và xem tổng kết tuần của nhóm nhỏ |
| Sàn chất lượng | Điều gì phải đúng mỗi khi cung cấp giá trị đó? | Không báo lưu thành công khi chưa lưu; không để nhóm khác xem dữ liệu |
| Mức hoàn thiện tăng thêm | Điều gì giúp trải nghiệm hấp dẫn hoặc thuận tiện hơn? | Hiệu ứng chuyển cảnh, bộ giao diện, nhiều kiểu biểu đồ |

Ranh giới không cố định theo tên tính năng. Một cải tiến giao diện có thể là phần “đẹp hơn” trong trường hợp này nhưng là yêu cầu bắt buộc trong trường hợp khác. Nếu độ tương phản hoặc cách điều khiển khiến người dùng mục tiêu không thể đọc và hoàn thành việc chính, đó không còn là trang trí.

**Nguyên tắc:** cắt bớt số việc sản phẩm nhận làm trước khi cắt độ trung thực, tính an toàn và khả năng hoàn thành của việc đã nhận làm.

## 2. Hiểu đúng độ tin cậy và niềm tin

### 2.1. Độ tin cậy không chỉ là hệ thống đang chạy

Một trang vẫn mở được chưa có nghĩa là hành trình người dùng đáng tin cậy. Người dùng quan tâm đến kết quả:

- Công việc đã tạo có còn sau khi mở lại không?
- Người nhận được mời vào đúng nhóm không?
- Tổng kết có phản ánh đúng các công việc đã hoàn thành không?
- Khi mất kết nối, sản phẩm có cho biết thao tác nào còn chờ không?
- Nếu có lỗi, họ có thể tiếp tục mà không phải nhập lại mọi thứ không?

Vì vậy, cần đo độ tin cậy tại **đơn vị công việc có ý nghĩa với người dùng**, không chỉ ở số yêu cầu kỹ thuật thành công. Một hành trình có thể đi qua nhiều bước; từng bước đều báo bình thường nhưng kết quả cuối cùng vẫn sai.

### 2.2. Niềm tin là kỳ vọng có căn cứ

Niềm tin hình thành khi sản phẩm liên tục giữ được lời hứa và nói đúng về giới hạn của mình. Nó bao gồm ít nhất các khía cạnh sau:

| Khía cạnh | Người dùng cần tin điều gì? | Dấu hiệu phá vỡ niềm tin |
|---|---|---|
| Tính đúng đắn | Kết quả phản ánh thao tác và dữ liệu thật | Báo cáo sai nhưng trông rất thuyết phục |
| Tính bền vững của dữ liệu | Dữ liệu đã xác nhận không tự biến mất | Mở lại thấy bản cũ sau khi nhận thông báo đã lưu |
| Quyền kiểm soát | Hành động quan trọng diễn ra đúng chủ ý | Xóa hoặc chia sẻ mà không hiểu hậu quả |
| Bảo mật và riêng tư | Dữ liệu chỉ đến đúng người được phép | Thành viên nhóm này nhìn thấy dữ liệu nhóm khác |
| Minh bạch | Trạng thái, chi phí và giới hạn được trình bày trung thực | Nói “xong” trong khi vẫn xử lý hoặc chưa rõ kết quả |
| Khả năng khắc phục | Khi sai, có người chịu trách nhiệm và có đường xử lý | Không biết liên hệ ai, chỉ được khuyên thử lại |

Độ tin cậy kỹ thuật góp phần tạo niềm tin, nhưng không thay thế nó. Một sản phẩm ít lỗi vẫn có thể gây mất niềm tin nếu giấu phí, dùng dữ liệu ngoài điều người dùng đã hiểu hoặc hứa mức phục vụ mà nhóm không đủ sức cung cấp.

### 2.3. Đừng đánh đồng ba tín hiệu

- **Hài lòng sau một lần dùng:** có thể đến từ sự mới lạ hoặc sự hỗ trợ sát sao.
- **Tin tưởng để giao việc thật:** người dùng chấp nhận dựa vào sản phẩm cho một công việc quan trọng.
- **Độ phù hợp sản phẩm–thị trường:** giá trị được chứng minh trong phân khúc phù hợp bằng hành vi sử dụng, duy trì và các tín hiệu kinh doanh liên quan.

Không dùng lời khen về giao diện hay việc ít khiếu nại để thay thế bằng chứng về độ tin cậy. Người dùng có thể âm thầm quay về bảng tính mà không gửi phản hồi nào.

## 3. Bắt đầu từ lời hứa cốt lõi và phạm vi thử nghiệm

Trước khi chọn chỉ số chất lượng, hãy viết rõ năm thành phần:

1. **Ai sử dụng:** phân khúc, vai trò và điều kiện sử dụng được hỗ trợ.
2. **Việc cần hoàn thành:** kết quả quan sát được, không chỉ danh sách màn hình.
3. **Lời hứa:** sản phẩm cam kết kết quả gì và vào lúc nào.
4. **Giới hạn:** việc gì chưa hỗ trợ, mức độ trễ nào có thể xảy ra, điều gì vẫn do con người xử lý.
5. **Đường lui:** người dùng làm gì khi chưa hoàn tất hoặc khi muốn ngừng dùng thử.

### Tình huống minh họa xuyên suốt

Các tên, số liệu và ngưỡng trong bài là giả định học tập, không phải chuẩn chung hay dữ liệu của một sản phẩm có thật.

Nhóm đang thử **SổViệc**, công cụ ghi việc và tổng kết tuần cho các nhóm thiết kế nhỏ. Giả thuyết giá trị là: trưởng nhóm giảm thời gian tổng hợp vì các thành viên cập nhật việc ngay trong tuần.

Phạm vi MVP:

- Tạo nhóm bằng lời mời.
- Tạo, sửa và đánh dấu hoàn thành công việc.
- Xem tổng kết tuần dựa trên các công việc đã ghi nhận.
- Xuất danh sách công việc để giữ một bản độc lập.

Phạm vi chưa làm:

- Đồng bộ hai chiều với công cụ khác.
- Tự động giao việc bằng mô hình dự đoán.
- Chỉnh sửa ngoại tuyến; lúc mất mạng, giao diện phải nói rõ chưa thể xác nhận lưu.
- Quản lý quy trình phê duyệt phức tạp.

Lời hứa cốt lõi có thể viết:

> Trong phạm vi nhóm đã được cấp quyền, một cập nhật được báo “Đã lưu” phải xuất hiện khi mở lại; tổng kết tuần phải dùng các cập nhật đã lưu và cho biết thời điểm dữ liệu được cập nhật gần nhất.

Lời hứa này đủ cụ thể để kiểm tra. “Nhanh, an toàn và đáng tin” thì chưa đủ: nhóm vẫn không biết phải chặn phát hành vì tình huống nào.

### Chọn phần phải đúng và phần có thể làm thủ công

MVP SổViệc có thể để một người hỗ trợ tạo nhóm đầu tiên. Nhưng việc đó không cho phép người hỗ trợ bỏ qua xác minh người nhận hoặc gửi dữ liệu nhầm nhóm. Xử lý thủ công thay đổi cách cung cấp dịch vụ, không xóa nghĩa vụ giữ lời hứa.

Khi dùng hỗ trợ thủ công, cần công bố phần liên quan đến trải nghiệm, giới hạn dữ liệu người hỗ trợ được tiếp cận và cách ghi nhận các lần can thiệp. Nếu mỗi tổng kết tuần đều cần nhân viên âm thầm sửa số, kết quả thử nghiệm chưa chứng minh rằng sản phẩm tự phục vụ hoạt động tốt.

## 4. Xếp rủi ro trước khi đặt ngưỡng

Không phải lỗi nào cũng đáng ưu tiên như nhau. Hãy xem xét từng thất bại trên hành trình cốt lõi theo các câu hỏi:

- **Hậu quả:** làm phiền, mất thời gian, mất dữ liệu, tiết lộ thông tin hay gây thiệt hại khác?
- **Khả năng xuất hiện:** đã có bằng chứng hay mới là giả thuyết?
- **Khả năng nhận biết:** người dùng và nhóm có phát hiện được ngay không?
- **Khả năng đảo ngược:** có khôi phục đầy đủ được không, trong bao lâu?
- **Phạm vi ảnh hưởng:** một thao tác, một nhóm hay nhiều nhóm?
- **Mức phụ thuộc:** người dùng đã bỏ cách làm cũ để dựa vào sản phẩm chưa?

Có thể chấm điểm để sắp xếp thảo luận, nhưng không để tổng điểm che khuất một hậu quả không thể chấp nhận. Rủi ro tiết lộ dữ liệu không tự trở nên phù hợp để phát hành chỉ vì ước lượng xác suất thấp.

| Tình huống của SổViệc | Ảnh hưởng chính | Quyết định về sàn chất lượng |
|---|---|---|
| Hoạt ảnh mở tổng kết chưa mượt | Giảm cảm giác hoàn thiện | Có thể hoãn nếu không cản trở đọc và thao tác |
| Tải tổng kết chậm nhưng có trạng thái rõ | Người dùng phải chờ | Đặt ngưỡng chờ, cho phép thử lại an toàn và đo thời gian |
| Thông báo “Đã lưu” dù cập nhật bị mất | Người dùng tin vào dữ liệu không tồn tại | Chặn phát hành cho đến khi có cách lưu/xác nhận đúng |
| Tổng kết thiếu việc nhưng không báo dữ liệu chưa đầy đủ | Có thể dẫn đến đánh giá công việc sai | Phải đối soát hoặc hiển thị rõ giới hạn; không trình bày như kết quả đầy đủ |
| Thành viên nhìn thấy công việc của nhóm khác | Vi phạm ranh giới truy cập | Chặn phát hành; giới hạn số người dùng không phải biện pháp thay thế |
| Không gửi được lời mời | Cản trở bắt đầu dùng | Cần phát hiện, báo lỗi rõ và có đường hỗ trợ |

### Không dùng “beta” như sự miễn trừ

Nhãn thử nghiệm giúp người dùng hiểu mức hoàn thiện, nhưng không làm cho những rủi ro không được nói rõ trở nên chấp nhận được. Người dùng phải hiểu giới hạn trước khi giao dữ liệu hoặc công việc thật cho sản phẩm.

Nếu nhóm chưa thể kiểm soát một rủi ro nghiêm trọng, các lựa chọn hợp lý gồm:

- Chuyển sang nguyên mẫu có dữ liệu giả.
- Giới hạn chức năng gây rủi ro, chẳng hạn chưa cho chia sẻ ra ngoài nhóm.
- Thử nghiệm có giám sát với đầu vào ít nhạy cảm hơn.
- Giữ quy trình cũ làm nguồn dữ liệu chính và nói rõ vai trò thử nghiệm của sản phẩm.
- Hoãn phép thử cho đến khi có cơ chế bảo vệ phù hợp.

Các sản phẩm liên quan đến sức khỏe, tài chính hoặc quyết định khó đảo ngược cần sự đánh giá chuyên môn tương ứng. Không lấy ngưỡng của ví dụ công cụ ghi việc làm chuẩn cho các bối cảnh đó.

## 5. Chuyển sàn chất lượng thành các yêu cầu quan sát được

Một yêu cầu hữu ích cần có: hành trình, kết quả cần giữ, điều kiện áp dụng, cách kiểm chứng và phản ứng khi không đạt. Tránh các mục kiểu “ổn định”, “bảo mật tốt”, “không có lỗi lớn” mà không có cách nhận diện.

### 5.1. Tính đúng và toàn vẹn dữ liệu

Với SổViệc, sàn chất lượng có thể bao gồm:

- Nội dung được báo đã lưu vẫn đúng sau khi mở lại phiên làm việc.
- Việc nhấn gửi nhiều lần không tạo ra nhiều bản ghi ngoài ý muốn; nếu không thể ngăn hoàn toàn, phải phát hiện và xử lý được bản trùng.
- Khi hai người sửa cùng một việc, sản phẩm không âm thầm làm mất thay đổi mà không có cách nhận biết hoặc khôi phục phù hợp.
- Tổng kết dùng cùng quy tắc tính khoảng tuần và trạng thái hoàn thành đã được giải thích cho người dùng.
- Xóa công việc có cảnh báo phù hợp với hậu quả và có cơ chế hoàn tác hoặc khôi phục nếu lời hứa sản phẩm yêu cầu.

Cần phân biệt **đúng dữ liệu** và **hiển thị có vẻ hợp lý**. Tổng kết 17 công việc có thể trông thuyết phục nhưng vẫn sai nếu thực tế có 19 việc đã lưu. Thử nghiệm phải đối chiếu với dữ liệu nguồn, không chỉ kiểm tra biểu đồ có xuất hiện.

### 5.2. Trạng thái và thời gian phản hồi

Thiết kế tối thiểu phải phân biệt các trạng thái mà người dùng cần quyết định khác nhau:

```mermaid
flowchart TD
    A["Chưa gửi: nội dung đang nhập"] --> B["Đang lưu: đã gửi yêu cầu"]
    B -->|Có xác nhận đúng| C["Đã lưu: mở lại để đối soát"]
    B -->|Chắc chắn chưa ghi| D["Chưa lưu được: giữ bản nháp"]
    B -->|Mất kết nối, chưa biết kết quả| E["Chưa rõ kết quả"]
    D --> F["Người dùng chọn thử lại an toàn"]
    F --> B
    E --> G["Kiểm tra trạng thái yêu cầu đã gửi"]
    G -->|Đã ghi đúng| C
    G -->|Xác nhận chưa ghi| D
    G -->|Chưa xác định được| H["Giữ nội dung và chuyển hỗ trợ"]
```

“Chưa rõ kết quả” quan trọng khi người dùng mất kết nối sau khi đã gửi. Tự động kết luận thất bại rồi tạo lại có thể gây trùng; kết luận thành công có thể gây mất dữ liệu. Cách xử lý cụ thể do thiết kế và kỹ thuật phối hợp quyết định, nhưng yêu cầu sản phẩm phải mô tả được kết quả mong muốn.

Một tác vụ dài có thể chấp nhận xử lý bất đồng bộ nếu người dùng biết:

- Yêu cầu đã được tiếp nhận hay chưa.
- Kết quả đã hoàn tất hay mới đang chờ.
- Họ có thể rời màn hình không.
- Làm sao biết việc đã xong hoặc cần can thiệp.

Không dùng biểu tượng quay vô hạn như đường xử lý lỗi duy nhất. Nếu phải chờ lâu hơn dự kiến, cần có thông tin và lựa chọn tiếp theo.

### 5.3. Ranh giới truy cập và dữ liệu

PM cần cùng kỹ thuật xác định rõ ai được xem, sửa, mời thêm người và xuất dữ liệu. Tối thiểu phải có tình huống kiểm chứng quyền truy cập, không chỉ một ô “đã kiểm tra bảo mật”.

Ví dụ với SổViệc:

- Thành viên nhóm A không thể đọc hoặc sửa công việc của nhóm B.
- Người bị gỡ khỏi nhóm không tiếp tục truy cập bằng liên kết cũ.
- Lời mời chưa được chấp nhận không tự cấp quyền cho một danh tính khác.
- Xuất dữ liệu chỉ bao gồm phạm vi người dùng được phép lấy.
- Nhật ký và phản hồi hỗ trợ không vô tình trở thành một kho nội dung công việc không cần thiết.

Phải kiểm tra ranh giới ở nơi thực thi quyền, không chỉ bằng việc ẩn nút trên giao diện. PM không cần quyết định mọi giải pháp kỹ thuật, nhưng phải giữ được yêu cầu và bằng chứng nghiệm thu.

Thu thập ít dữ liệu nhất cần cho phép thử giúp giảm rủi ro và công việc bảo vệ dữ liệu. Tuy nhiên, giảm số trường không thay thế kiểm soát truy cập cho dữ liệu vẫn đang thu thập.

### 5.4. Khả năng sử dụng, tiếp cận và thoát khỏi dịch vụ

Độ tin cậy cũng bị giới hạn nếu người dùng mục tiêu không thể hoàn thành việc chính:

- Thông báo lỗi phải nói rõ thao tác tiếp theo, không chỉ đưa mã lỗi nội bộ.
- Không chỉ dùng màu để phân biệt “đã lưu” và “chưa lưu”.
- Điều khiển chính phải có nhãn và cách sử dụng phù hợp với phương thức truy cập của nhóm mục tiêu.
- Không mất toàn bộ nội dung đang nhập chỉ vì một lỗi có thể xử lý.
- Có cách lấy lại dữ liệu hoặc kết thúc thử nghiệm theo lời hứa ban đầu.

“Có nút xuất dữ liệu” chưa đủ nếu tệp xuất thiếu trường quan trọng hoặc người dùng không biết mở bằng cách nào. Sàn chất lượng phải kiểm tra kết quả thoát khỏi dịch vụ, không chỉ sự tồn tại của nút.

### 5.5. Khả năng phát hiện và khắc phục

Một MVP cần đủ khả năng vận hành để nhóm biết khi nào lời hứa bị phá vỡ:

- Biết số lần người dùng bắt đầu và hoàn thành hành trình chính.
- Phát hiện các lỗi có thể gây mất dữ liệu hoặc sai quyền truy cập.
- Có người chịu trách nhiệm nhận cảnh báo trong khung thời gian đã công bố.
- Biết cách dừng phần chức năng có vấn đề và đưa người dùng về phương án an toàn.
- Có phương án khôi phục được kiểm chứng ở mức phù hợp với dữ liệu đang giữ.

Có bản sao lưu không đồng nghĩa với khôi phục được. Cần biết dữ liệu nào có thể phục hồi, mất tối đa bao nhiêu thay đổi theo thiết kế, ai thực hiện và cách xác nhận sau khôi phục. Nếu chưa biết, không nên hứa “không bao giờ mất dữ liệu”.

## 6. Đặt chỉ số, ngưỡng và quy tắc quyết định

### 6.1. Phân biệt ba loại công cụ

- **Chỉ số theo dõi:** mô tả điều đang xảy ra, chẳng hạn tỷ lệ cập nhật lưu thành công.
- **Mục tiêu vận hành:** mức nhóm muốn duy trì trong một cửa sổ thời gian xác định.
- **Điều kiện chặn:** tình huống khiến không được mở rộng hoặc phải dừng, dù số trung bình đang đẹp.

Một mục tiêu “ít nhất 99% lượt lưu thành công” không thể thay thế điều kiện chặn “không tiếp tục thử nghiệm khi phát hiện mất dữ liệu đã xác nhận lưu”. Lượt lưu thất bại nhưng báo rõ khác hẳn lượt lưu báo thành công rồi biến mất.

### 6.2. Một mẫu đặc tả chỉ số

```text
Tên chỉ số:
Hành trình và lời hứa liên quan:
Đơn vị đo: người / nhóm / lượt thao tác / khoảng thời gian
Tử số:
Mẫu số:
Thời điểm bắt đầu và kết thúc đo:
Điều kiện được tính hoặc loại trừ:
Cửa sổ quan sát và số quan sát:
Các phân đoạn cần xem riêng:
Mục tiêu nội bộ và lý do chọn:
Điều kiện chặn độc lập:
Người chịu trách nhiệm:
Hành động khi không đạt:
```

Ví dụ “lượt lưu thành công” phải nêu rõ là thành công sau lần gửi đầu hay sau cả các lần thử lại. Nếu chỉ đếm những lần người dùng bấm lại đến khi được, chỉ số sẽ che trải nghiệm gián đoạn và công sức sửa lỗi.

Tương tự, thời gian đáp ứng phải đo từ thao tác người dùng đến trạng thái họ có thể tin cậy, không chỉ đến lúc máy chủ tiếp nhận yêu cầu.

### 6.3. Bảng ngưỡng minh họa cho đợt dùng thử

Giả sử SổViệc chuẩn bị một đợt thử kín kéo dài hai tuần, trong khung hỗ trợ đã thống nhất với các nhóm. Nhóm đặt các ngưỡng dưới đây để điều hành phép thử, không công bố chúng như cam kết dịch vụ dài hạn.

| Mặt chất lượng | Cách quan sát | Ngưỡng hoặc điều kiện minh họa | Khi vi phạm |
|---|---|---|---|
| Lưu công việc | Lượt bắt đầu lưu có kết quả xác nhận đúng trong 10 giây, không cần gửi lại | Mục tiêu nội bộ ít nhất 99% trên các lượt đủ điều kiện trong đợt thử; kiểm tra cả số tuyệt đối | Dừng mở rộng, phân tích hành trình bị lỗi |
| Mất dữ liệu sau xác nhận | Đối soát bản ghi đã báo lưu với dữ liệu khi mở lại, kết hợp báo cáo người dùng | Bất kỳ trường hợp xác nhận nào cũng là điều kiện chặn | Tạm dừng luồng bị ảnh hưởng, xác định phạm vi và khôi phục |
| Quyền truy cập | Các kịch bản tách biệt nhóm và thu hồi quyền | Không phát hành nếu còn đường truy cập trái quyền đã biết; không bỏ qua phát hiện mới | Dừng chức năng có rủi ro và điều tra |
| Tổng kết tuần | Đối chiếu tập công việc nguồn với kết quả tổng kết | Bộ tình huống nghiệm thu phải khớp quy tắc đã công bố | Chặn tổng kết hoặc đánh dấu chưa đủ dữ liệu; không dùng kết quả sai như kết quả cuối |
| Độ trễ lưu | Thời gian từ thao tác đến xác nhận đúng | p95 không quá 3 giây trong điều kiện kết nối được hỗ trợ | Xem nguyên nhân; chưa tăng số nhóm nếu thường xuyên vượt ngưỡng |
| Hỗ trợ | Thời gian đến phản hồi đầu tiên của con người | Trong 4 giờ làm việc của khung hỗ trợ đã thông báo | Thu hẹp đợt thử hoặc tăng năng lực hỗ trợ |

Các ngưỡng cần có lý do từ công việc người dùng. Nếu chậm 3 giây không làm gián đoạn cách dùng, mục tiêu đó có thể phù hợp cho phép thử này; nếu công việc đòi phản hồi tức thời, nó có thể không đủ. Tốc độ tốt trong ví dụ này không chứng minh phù hợp cho sản phẩm khác.

Khung hỗ trợ cũng phải được trình bày chính xác. “Phản hồi trong 4 giờ làm việc” không đồng nghĩa “giải quyết xong trong 4 giờ” và không đồng nghĩa trực cả ngày đêm.

### 6.4. Diễn giải đúng dữ liệu nhỏ

Giả sử có 1.000 lượt bắt đầu lưu đủ điều kiện, trong đó 992 lượt được xác nhận đúng trong 10 giây mà không gửi lại:

```text
Tỷ lệ thành công lần đầu = 992 / 1.000 = 99,2%
Số lượt không đạt điều kiện = 1.000 - 992 = 8
```

Kết quả vượt mục tiêu nội bộ 99%, nhưng vẫn cần trả lời:

- Tám lượt đó chỉ chậm, cần thử lại hay thực sự mất dữ liệu?
- Chúng phân bố ở nhiều người hay tập trung vào một nhóm?
- Có lượt nào bị báo thành công sai không?
- Số liệu có thiếu những lần người dùng rời đi trước khi gửi sự kiện kết thúc không?

Nếu cả tám lượt đều xảy ra trong 40 lượt của cùng một nhóm, nhóm đó chỉ có 32/40 = 80% lượt đạt điều kiện. Báo cáo tổng 99,2% sẽ che một trải nghiệm rất kém. Cần xem theo nhóm, môi trường dùng và phiên bản sản phẩm khi có đủ dữ liệu để phân tích mà vẫn bảo vệ riêng tư.

Với mẫu nhỏ, đạt ngưỡng chỉ là tín hiệu vận hành ban đầu. Không quan sát thấy mất dữ liệu trong 50 lượt lưu không chứng minh xác suất mất dữ liệu bằng không. Hãy kết hợp số đo với kiểm thử tình huống lỗi, đối soát và theo dõi người dùng; mở rộng theo từng đợt thay vì suy rộng quá nhanh.

### 6.5. Dùng ngân sách lỗi mà không hợp thức hóa tổn hại

Với một mục tiêu 99% và 1.000 lượt đủ điều kiện, ngân sách không đạt mục tiêu tương ứng là 10 lượt. Đây là công cụ để quyết định năng lực phát triển nên dành cho cải thiện độ tin cậy hay tính năng mới.

Không được diễn giải thành “được phép làm mất dữ liệu 10 lần”. Những loại lỗi có hậu quả nghiêm trọng vẫn chịu điều kiện chặn riêng. Ngân sách này cũng không tích lũy thành quyền gây lỗi trong tương lai và không thay thế đánh giá tác động đối với từng nhóm.

Nếu đã dùng gần hết ngân sách sớm trong đợt thử, nhóm có thể tạm dừng tính năng mới để sửa độ tin cậy. Nếu vượt ngân sách, cần hành động đã thống nhất từ trước, thay vì sửa định nghĩa chỉ số để bảng theo dõi lại chuyển xanh.

## 7. Đưa sàn chất lượng vào backlog và điều kiện phát hành

### 7.1. Viết yêu cầu theo tình huống có thể nghiệm thu

Ví dụ cho luồng lưu công việc:

```text
Bối cảnh:
Một thành viên đang sửa mô tả công việc trong nhóm mình có quyền truy cập.

Khi kết nối bị gián đoạn trước khi hệ thống xác nhận lưu:
- Giao diện không hiển thị "Đã lưu".
- Nội dung chưa xác nhận vẫn được giữ để người dùng tiếp tục.
- Người dùng biết cần kiểm tra kết nối hoặc thử lại.

Khi kết nối gián đoạn sau khi yêu cầu đã được gửi và kết quả chưa rõ:
- Sản phẩm không khẳng định chắc chắn thành công hoặc thất bại.
- Có cách kiểm tra trạng thái và tiếp tục mà không tạo bản trùng ngoài ý muốn.

Khi đã hiển thị "Đã lưu":
- Mở lại công việc cho thấy đúng nội dung được xác nhận.
- Nếu có xung đột chỉnh sửa, người dùng được thông báo theo quy tắc đã chọn.
```

Những tiêu chí này giúp kỹ thuật và thiết kế chọn giải pháp. Chúng không ép PM tự quyết cấu trúc cơ sở dữ liệu hay cách truyền dữ liệu.

### 7.2. Chia backlog thành ba nhóm

| Nhóm | Tiêu chí xếp vào | Ví dụ |
|---|---|---|
| Bắt buộc trước đợt thử | Thiếu sẽ gây rủi ro không chấp nhận hoặc làm phép thử không diễn giải được | Xác nhận lưu đúng; tách quyền giữa các nhóm; ghi nhận thất bại của hành trình chính |
| Được nợ có kiểm soát | Tác động giới hạn, có đường lui, có người nhận và hạn xem lại | Chưa có gửi lại lời mời tự phục vụ; hỗ trợ thực hiện trong khung công bố |
| Hoãn ngoài MVP | Chưa cần để kiểm chứng giá trị hoặc giữ lời hứa | Nhiều mẫu biểu đồ và bộ màu trang trí |

Một khoản nợ chất lượng có kiểm soát phải ghi rõ: ai bị ảnh hưởng, điều kiện chấp nhận, biện pháp bù, người chịu trách nhiệm, thời điểm xem lại và tín hiệu phải sửa ngay. “Sẽ xử lý sau khi có người dùng” không đủ.

Ví dụ: chưa tự phục vụ gửi lại lời mời chỉ có thể chấp nhận nếu có kênh hỗ trợ thật, người dùng biết chờ bao lâu và việc gửi lại vẫn kiểm tra đúng người nhận. Nếu trưởng nhóm thường xuyên bị kẹt ở bước này, khoản nợ đang cản phép thử và phải được ưu tiên lại.

### 7.3. Bằng chứng trước phát hành

PM nên yêu cầu nhóm trả lời bằng bằng chứng, không chỉ bằng lời xác nhận:

- Luồng cốt lõi có đi được từ đầu đến kết quả cuối không?
- Tình huống mất mạng, gửi lặp, dữ liệu trống, dữ liệu sai và thu hồi quyền đã được thử chưa?
- Người dùng có hiểu khác biệt giữa đang xử lý và hoàn tất không?
- Dữ liệu tổng kết đã được đối soát với nguồn chưa?
- Có thể dừng chức năng gây lỗi mà không làm tình hình tệ hơn không?
- Đã thử cách khôi phục cần thiết cho mức rủi ro của đợt thử chưa?
- Nhóm có thực sự nhận được cảnh báo và biết ai xử lý không?
- Giới hạn thử nghiệm và đường liên hệ đã đến được người tham gia chưa?

Có thể phát hành khi các điều kiện bắt buộc đạt và rủi ro còn lại được chấp nhận rõ ràng bởi người có trách nhiệm. Không dùng bình quân điểm kiểm thử để bù cho một điều kiện chặn chưa đạt.

## 8. Mở thử nghiệm có kiểm soát và đọc đúng tín hiệu PMF

### 8.1. Mở rộng theo bằng chứng, không chỉ theo lịch

Một trình tự phù hợp có thể là:

1. Thử nội bộ với dữ liệu giả và các tình huống lỗi chủ đích.
2. Thử với một nhóm phù hợp, có hướng dẫn và đường liên hệ rõ.
3. Mở thêm một số nhóm khi hành trình cốt lõi giữ được lời hứa và nhóm vận hành xử lý nổi.
4. Xem lại ngưỡng trước khi tăng quy mô hoặc thay đổi mức nhạy cảm của dữ liệu.

Mỗi đợt nên có điều kiện vào, điều kiện kết thúc và điều kiện tạm dừng. Giới hạn số người dùng làm giảm phạm vi ảnh hưởng nhưng không biến lỗi đã biết về mất dữ liệu hoặc truy cập trái quyền thành chấp nhận được.

### 8.2. Tách giá trị khỏi gánh nặng vận hành

Giả sử trưởng nhóm quay lại SổViệc hằng tuần. Trước khi coi đó là tín hiệu mạnh, cần biết:

- Họ quay lại vì nhận được tổng kết hữu ích hay vì phải sửa công việc bị mất?
- Họ tự hoàn thành hay luôn cần người hỗ trợ?
- Thời gian tiết kiệm được có lớn hơn thời gian kiểm tra và đối soát không?
- Họ có tin đủ để dùng dữ liệu trong công việc thật hay vẫn duy trì hai bản song song vì sợ sai?

Nên theo dõi song song:

| Nhóm tín hiệu | Ví dụ | Cách dùng |
|---|---|---|
| Giá trị | Số nhóm quay lại hoàn tất tổng kết tuần; thời gian tổng hợp do người dùng báo cáo | Kiểm tra giả thuyết giải quyết vấn đề |
| Chất lượng | Tỷ lệ hoàn thành hành trình, lỗi lưu, sai dữ liệu, độ trễ | Xác định liệu giá trị có được cung cấp đáng tin hay không |
| Chi phí ẩn | Lần hỗ trợ, phút sửa tay, lần nhập lại, lần đối soát | Tránh coi dịch vụ cứu hộ thủ công là sản phẩm tự vận hành |
| Niềm tin | Người dùng hiểu trạng thái; sẵn sàng giao việc thật; lý do giữ bản phụ | Giải thích mức phụ thuộc và sự dè dặt |

Không loại bỏ im lặng những người gặp lỗi khỏi phân tích giữ chân. Họ là một phần kết quả sản phẩm. Có thể phân đoạn nhóm bị ảnh hưởng và nhóm không bị ảnh hưởng để hiểu nguyên nhân, nhưng vẫn báo cáo toàn bộ bức tranh và giới hạn suy luận.

### 8.3. Một khung diễn giải đơn giản

| Giá trị quan sát được | Chất lượng | Hướng quyết định |
|---|---|---|
| Có tín hiệu tốt | Đạt sàn | Mở rộng thận trọng, tiếp tục kiểm chứng nhu cầu và khả năng cung cấp |
| Có tín hiệu tốt | Không đạt sàn | Ưu tiên độ tin cậy; chưa mở rộng dựa trên tín hiệu này |
| Chưa rõ | Đạt sàn | Xem lại vấn đề, phân khúc, cách định vị hoặc thiết kế giải pháp |
| Chưa rõ | Không đạt sàn | Chưa đủ cơ sở kết luận về giá trị; thu hẹp và làm phép thử diễn giải được |

Khung này không phải công thức xác nhận PMF. Nó giúp tránh hai kết luận vội: “người dùng không cần” khi sản phẩm liên tục hỏng và “đã phù hợp thị trường” chỉ vì một nhóm thử nghiệm được chăm sóc đặc biệt phản hồi tốt.

## 9. Khi sàn chất lượng bị vi phạm

Một sự cố là bài kiểm tra lời hứa thứ hai: sản phẩm đã thất bại một lần, nhóm có xử lý trung thực và hữu ích không?

### Trình tự xử lý từ góc nhìn sản phẩm

1. **Hạn chế ảnh hưởng:** dừng mở rộng hoặc tắt phần chức năng có vấn đề; không tiếp tục mời người dùng vào một luồng đã biết có rủi ro.
2. **Xác định điều đã biết:** thời điểm, hành trình, nhóm bị ảnh hưởng, dữ liệu chắc chắn đúng và phần còn chưa rõ.
3. **Bảo vệ khả năng khôi phục:** tránh các thao tác khiến dữ liệu cần đối soát bị ghi đè hoặc mất dấu.
4. **Hướng dẫn người bị ảnh hưởng:** nói rõ họ nên làm gì và điều gì không nên làm trong lúc chờ.
5. **Khôi phục và kiểm chứng:** kiểm tra kết quả với phạm vi bị ảnh hưởng, không chỉ với một tài khoản nội bộ.
6. **Quyết định mở lại:** cần bằng chứng khắc phục, người chịu trách nhiệm và theo dõi sau mở lại.
7. **Học từ sự cố:** sửa tiêu chí nghiệm thu, cách phát hiện hoặc lời hứa nếu phát hiện khoảng trống.

### Nội dung thông báo cần rõ

Thông báo cho người bị ảnh hưởng nên có:

- Điều gì đang xảy ra, bằng ngôn ngữ công việc của họ.
- Phạm vi đã xác nhận và phần vẫn đang kiểm tra.
- Cách tránh mất công hoặc gây trùng lặp.
- Giải pháp tạm thời nếu có.
- Khi nào sẽ có cập nhật tiếp theo và cách nhận hỗ trợ.

Không tuyên bố “dữ liệu của bạn an toàn” chỉ vì chưa tìm thấy bằng chứng mất dữ liệu. Không hứa thời điểm khắc phục chắc chắn khi nhóm mới chỉ có ước lượng. Có thể cam kết thời điểm cập nhật tiếp theo dù chưa thể cam kết sửa xong.

Sau sự cố, việc đóng phiếu hỗ trợ không tự chứng minh niềm tin đã phục hồi. Hãy quan sát xem nhóm bị ảnh hưởng có tiếp tục dùng, có còn phải kiểm tra bằng tay và có hiểu thay đổi đã được thực hiện hay không.

## 10. Mẫu quyết định chất lượng cho một MVP

Trước mỗi đợt thử, PM có thể cùng nhóm điền bản ghi ngắn sau:

```text
Phân khúc và công việc được thử:
Giả thuyết giá trị cần học:
Phạm vi có / không hỗ trợ:

Lời hứa cốt lõi với người dùng:
Những rủi ro không chấp nhận:
Các hành trình phải hoàn thành đáng tin cậy:

Bằng chứng nghiệm thu cần có:
Chỉ số, mẫu số và cửa sổ theo dõi:
Mục tiêu vận hành có lý do:
Điều kiện không phát hành / tạm dừng / mở lại:

Giới hạn đã nói với người tham gia:
Đường hỗ trợ và người chịu trách nhiệm:
Cách dừng, khôi phục và lấy dữ liệu ra:
Nợ chất lượng được chấp nhận, biện pháp bù và ngày xem lại:

Kết quả đợt thử:
Điều học được về giá trị:
Điều chưa kết luận được vì chất lượng hoặc dữ liệu đo:
Quyết định tiếp theo và người chịu trách nhiệm:
```

Bản ghi này nối chiến lược sản phẩm với backlog, hoạt động ra mắt và cách dùng số liệu để điều chỉnh. Nó giúp nhóm tránh việc đến ngày phát hành mới tranh luận xem một lỗi có “đủ nghiêm trọng” hay không.

## Sản phẩm mẫu: Hồ sơ phát hành MVP SổViệc

Đây là hồ sơ đã điền hoàn chỉnh cho một kịch bản giả định, không phải chuẩn SLA áp dụng chung. **Đầu vào:** thử kín hai tuần với bốn nhóm thiết kế; thành viên đã được mời mới xem được công việc; tổng kết được phép trễ tối đa 10 phút sau lưu. Đợt thử chỉ nhận dữ liệu công việc thông thường, không nhận hồ sơ nhạy cảm. Giả thuyết cần kiểm chứng là trưởng nhóm tự làm tổng kết nhanh hơn cách cũ, sau khi tính cả thời gian kiểm tra và nhờ hỗ trợ.

**Đầu ra 1: bản ghi quyết định phát hành.** PM phụ trách quyết định mở rộng và tổng hợp bằng chứng; QA phụ trách đối soát; kỹ thuật phụ trách quyền truy cập, khôi phục và tắt luồng; hỗ trợ phụ trách tiếp nhận trong khung đã thống nhất với từng nhóm.

| Thành phần | Quyết định đã chốt cho đợt thử |
|---|---|
| Lời hứa lưu | Chỉ hiện “Đã lưu” sau xác nhận đúng; khi mở lại phải thấy nội dung đã xác nhận. Chưa hỗ trợ chỉnh sửa ngoại tuyến. |
| Lời hứa tổng kết | Hiện thời điểm dữ liệu đã xử lý; cập nhật mới có thể cần tối đa 10 phút. Nếu quá hạn, đánh dấu dữ liệu chưa đầy đủ và không trình bày như bản cuối. |
| Ngưỡng theo dõi | Ít nhất 99% lượt bắt đầu lưu đủ điều kiện được xác nhận đúng trong 10 giây, không phải gửi lại; p95 không quá 3 giây. Hai ngưỡng được kiểm tra riêng. |
| Điều kiện chặn | Có bằng chứng mất dữ liệu đã báo lưu hoặc truy cập ngoài quyền thì dừng luồng có rủi ro ngay; chỉ số tổng không bù được. |
| Bằng chứng mở thử | Tất cả tiêu chí ở bảng nghiệm thu bên dưới đạt; thử được cảnh báo, cách tắt luồng và khôi phục bản ghi kiểm thử. QA lưu kết quả không chứa nội dung công việc thật. |
| Nợ được nhận | Chưa có gửi lại lời mời tự phục vụ. Hỗ trợ xác minh người nhận, phản hồi đầu tiên trong 4 giờ làm việc của khung đã công bố; ghi số lần và thời gian can thiệp, xem lại sau tuần đầu. |
| Dừng và mở lại | Kỹ thuật cô lập luồng, hỗ trợ hướng dẫn giữ bản nháp hoặc dùng bản xuất đã đối soát. Chỉ mở lại sau khi tái hiện lỗi không còn xảy ra, đối soát phạm vi ảnh hưởng và PM cùng kỹ thuật chấp thuận bằng chứng. |
| Quyết định học tập | Cuối mỗi tuần xem tỷ lệ hoàn tất tổng kết, thời gian tổng hợp so với cách cũ và phút hỗ trợ; cuối hai tuần quyết định mở thêm, sửa độ tin cậy hoặc đổi giả thuyết. Chưa kết luận PMF từ một đợt thử. |

**Đầu ra 2: tiêu chí nghiệm thu Given–When–Then.** Mỗi hàng là một kịch bản phải có kết quả kiểm thử trước khi mở thử.

| Mã | Given — điều kiện đầu | When — hành động hoặc sự kiện | Then — kết quả bắt buộc và cách đối soát |
|---|---|---|---|
| AC1 | Thành viên A có quyền sửa việc trong nhóm A | Lưu, nhận xác nhận rồi mở lại việc | Đúng nội dung đã xác nhận; QA so với đầu vào kiểm thử, không chỉ nhìn thông báo thành công. |
| AC2 | Bản nháp đã nhập, kết nối đứt trước khi gửi được | Người dùng chọn lưu | Không báo “Đã lưu”; giữ nội dung trong phiên để tiếp tục và nêu rõ chưa xác nhận. Không hứa bản nháp tồn tại qua đóng ứng dụng nếu chưa hỗ trợ. |
| AC3 | Yêu cầu có thể đã được ghi nhưng phản hồi bị mất | Người dùng muốn gửi lại | Hiện “Chưa rõ kết quả”, kiểm tra trạng thái trước; sau đối soát chỉ có một cập nhật logic, không tạo bản trùng do thử lại. |
| AC4 | Thành viên bị gỡ khỏi nhóm A | Dùng liên kết cũ để đọc hoặc sửa việc | Bị từ chối ở nơi thực thi quyền, không lộ nội dung qua phản hồi; QA thử cả đọc và sửa bằng danh tính đã bị thu hồi. |
| AC5 | Dữ liệu nguồn có 19 việc thuộc tuần theo quy tắc đã chốt | Xem tổng kết sau cửa sổ xử lý | Hiển thị đủ 19 việc theo quy tắc và mốc cập nhật. Nếu mới có 17, không nghiệm thu là đủ chỉ vì biểu đồ vẫn vẽ được. |
| AC6 | Thành viên có quyền xuất dữ liệu nhóm A | Xuất và mở tệp | Có đủ trường cần khôi phục cách làm cũ, không lẫn dữ liệu nhóm B; so với tập nguồn kiểm thử. |

**Vòng đầu–cuối:** sau khi AC1–AC6 và diễn tập vận hành đạt, PM mở bốn nhóm; người dùng lưu việc, kiểm tra tổng kết có mốc cập nhật và xuất dữ liệu khi cần. Nhóm vận hành theo dõi lượt bắt đầu, kết quả và phân đoạn từng nhóm; cuối tuần đối chiếu giá trị với thời gian hỗ trợ. Nếu đạt sàn nhưng chưa tiết kiệm thời gian, nhóm xem lại giải pháp thay vì gọi việc ít lỗi là bằng chứng PMF.

**Ba điểm phân tích thiết kế:**

1. Tách mục tiêu vận hành khỏi điều kiện chặn để một tỷ lệ lưu đẹp không che sự cố sai quyền hoặc mất dữ liệu.
2. Giữ trạng thái “chưa rõ kết quả” riêng vì mất phản hồi không chứng minh chưa ghi; nó ngăn cả xác nhận sai lẫn gửi trùng.
3. Đặt mốc cập nhật và kiểm tra xuất dữ liệu để người dùng quyết định được có nên dựa vào tổng kết và có đường lui thật, không bị giữ lại vì sợ mất công việc.

**Nhánh ngoại lệ hoàn chỉnh:** một người thấy lưu treo rồi bấm lại; đối soát xác định yêu cầu đầu đã ghi. Sản phẩm hiển thị bản đã lưu, không tạo bản thứ hai; lượt vượt 10 giây vẫn không đạt chỉ số lần đầu. Nếu không xác định được trạng thái, giữ nội dung và hướng dẫn hỗ trợ, chưa gắn nhãn “Đã lưu”. Nếu phát hiện bản đã xác nhận thực sự bị mất, dừng luồng lưu bị ảnh hưởng, đối soát và khôi phục; không tiếp tục chỉ vì tỷ lệ tổng còn trên 99%.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ghi “beta nên có thể mất dữ liệu” rồi mở thử như bình thường | Nhầm công bố giới hạn với kiểm soát rủi ro; người dùng vẫn dựa vào trạng thái đã lưu | Chuyển sang dữ liệu giả hoặc khóa luồng rủi ro; chỉ nhận dữ liệu thật sau khi kiểm chứng lưu và khôi phục. Sai: dùng nhãn beta để miễn điều kiện chặn → Đúng: thu hẹp phạm vi thử. |
| Dùng số lần máy chủ trả thành công làm tỷ lệ hoàn thành công việc | Đo bộ phận thay vì kết quả; có thể bỏ lỗi hiển thị hoặc dữ liệu không tồn tại khi mở lại | Định nghĩa hành trình từ thao tác đến xác nhận đúng, đối soát với dữ liệu lưu; tách tiếp nhận khỏi hoàn tất. |
| Loại lượt chưa có sự kiện kết thúc khỏi mẫu số | Thiếu ghi nhận khiến bảng xanh giả; người bỏ đi vì lỗi biến mất khỏi số đo | Giữ mọi lượt bắt đầu đủ điều kiện; sau thời hạn tính chưa đạt, báo riêng thiếu kết quả và điều tra chất lượng đo. |
| Cho phép một lỗi mất dữ liệu vì vẫn còn ngân sách lỗi | Trộn mục tiêu vận hành với hậu quả không chấp nhận; bình quân che thiệt hại thật | Đặt điều kiện chặn độc lập cho mất dữ liệu đã xác nhận và sai quyền; dừng, xác định phạm vi, khôi phục trước mở lại. |
| Chỉ ẩn nút hoặc màn hình đối với người bị thu hồi quyền | Nhầm thiết kế hiển thị với kiểm soát truy cập; liên kết cũ vẫn có thể lộ dữ liệu | Viết ca đọc/sửa/xuất bằng danh tính không còn quyền, yêu cầu chặn ở nơi thực thi và lưu bằng chứng nghiệm thu. |
| Kết luận sản phẩm tự phục vụ tốt vì nhiều nhóm quay lại | Nhân viên âm thầm sửa tay và người dùng nhập lại có thể tạo giữ chân giả | Ghi phút hỗ trợ, lần nhập lại và thời gian đối soát bên cạnh hoàn tất tổng kết; tách người tự hoàn thành với người được cứu hộ nhưng vẫn báo tổng thể. |

## Bài thực hành

Các bài độc lập dùng dữ kiện giả định; chỉ áp dụng ngưỡng được nêu trong từng đề. Hoàn thành đầu ra trước khi mở đáp án.

### Bài 1. Phân loại theo lời hứa

MVP đặt lịch phòng chỉ cam kết xác nhận đúng một phòng, một khung giờ và không lộ người đặt sang nhóm khác. Có bốn việc chưa hoàn tất: A — thêm ảnh nền; B — hai người có thể cùng được xác nhận phòng duy nhất vào một giờ; C — mã nhóm trong đường dẫn bị sửa sẽ xem được người đặt của nhóm khác; D — chưa có đổi ảnh đại diện nhưng tên hiển thị vẫn phân biệt được người đặt. **Đầu ra:** bảng bốn dòng ghi bắt buộc trước thử / hoãn, và lý do gắn với lời hứa; viết một tiêu chí nghiệm thu cho B. Không tự bổ sung yêu cầu thương mại ngoài dữ kiện.

### Bài 2. Tính và đọc chỉ số có lượt chưa rõ kết quả

Đợt thử độc lập có 600 lượt bắt đầu lưu đủ điều kiện. Trong đó 585 lượt xác nhận đúng trong 10 giây ngay lần đầu, 6 lượt xác nhận đúng ở giây 11–20, 4 lượt báo lỗi rõ, 5 lượt chưa có kết quả sau 20 giây. Không quan sát thấy mất bản đã xác nhận. Mục tiêu nội bộ là ít nhất 98% trong 10 giây, không phải gửi lại. **Đầu ra:** tử số, mẫu số, tỷ lệ đạt, số lượt chưa đạt; quyết định có đạt ngưỡng không; nêu hai kiểm tra tiếp theo và giới hạn suy luận. Không tính 5 lượt chưa rõ là thành công hay tự loại chúng.

### Bài 3. Xử lý biên khi phản hồi bị mất

MVP đăng ký nhận bản tin theo chủ đề không cam kết xử lý ngoại tuyến. Một yêu cầu đăng ký đã được gửi; kết nối mất trước khi nhận phản hồi. Người dùng vẫn nhìn thấy nội dung lựa chọn và muốn bấm lại. Dữ liệu đăng ký có thể đã được ghi. **Đầu ra:** viết ba tiêu chí Given–When–Then cho trường hợp (a) kiểm tra thấy đã ghi đúng, (b) xác nhận chưa ghi, (c) chưa thể xác định; nêu trạng thái hiển thị và cách tránh đăng ký trùng ở mỗi nhánh. Không hứa đã thành công khi chưa có bằng chứng.

### Bài 4. Tổng hợp quyết định mở thử với dữ liệu thật

SổViệc chuẩn bị mở thử với bốn nhóm thiết kế trong hai tuần. Dữ liệu là các công việc thực tế của từng nhóm, chỉ thành viên được mời mới được xem. Mục tiêu học tập là xem công cụ có giúp trưởng nhóm giảm thời gian tổng hợp cuối tuần hay không.

Hiện còn sáu vấn đề:

1. Khi mất mạng, giao diện đôi lúc hiện “Đã lưu” dù chưa có bản ghi được lưu.
2. Một bộ biểu đồ thứ hai chưa có màu sắc đồng nhất; bộ tổng kết cơ bản vẫn đọc được.
3. Người đã bị gỡ khỏi nhóm vẫn mở được công việc từ một liên kết cũ.
4. Chưa có nút tự gửi lại lời mời; người hỗ trợ có thể làm trong khung giờ đã công bố.
5. Tổng kết chưa hiển thị thời điểm cập nhật dữ liệu, dù dữ liệu có thể chậm tối đa 10 phút theo thiết kế thử nghiệm.
6. Nhóm chưa ghi nhận thời điểm bắt đầu lưu, chỉ ghi các lần lưu thành công.

Yêu cầu:

- Phân loại mỗi vấn đề: bắt buộc xử lý, chấp nhận có điều kiện hoặc hoãn.
- Viết lại lời hứa đủ trung thực cho tổng kết có độ trễ.
- Đặc tả một chỉ số hành trình lưu, gồm tử số, mẫu số, giới hạn thời gian và cách xử lý trường hợp không có sự kiện kết thúc.
- Nêu hai điều kiện phải tạm dừng đợt thử.
- Nêu một tín hiệu giá trị và một tín hiệu chi phí ẩn cần theo dõi riêng.

Hãy tự viết câu trả lời trước khi xem phần đối chiếu.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1.** A và D hoãn vì không ngăn xác nhận đúng lịch hay kiểm soát dữ liệu trong phạm vi đề bài. B và C bắt buộc trước thử: B phá tính đúng đắn, C phá ranh giới riêng tư. Tiêu chí cho B: Given một phòng còn một khung giờ trống, When hai người xác nhận đồng thời, Then chỉ một lượt được xác nhận thành công; người còn lại được báo hết chỗ và không thấy xác nhận giả. Phải đối soát hai kết quả với một bản đặt thực tế, không chỉ kiểm tra một màn hình.

**Bài 2.** Tử số 585; mẫu số 600; tỷ lệ = 585 / 600 = **97,5%**. Có 15 lượt chưa đạt: 6 chậm + 4 lỗi rõ + 5 chưa có kết quả. Ngưỡng 98% cần ít nhất 588 lượt đạt, nên thiếu 3 lượt và chưa đạt mục tiêu. Kiểm tra tiếp: phân bố 15 lượt theo nhóm/phiên bản để tìm cụm ảnh hưởng và đối soát 5 lượt chưa rõ để phân biệt lỗi đo, chậm hay thất bại. Chưa thấy mất dữ liệu không chứng minh rủi ro bằng không; mục tiêu vận hành chưa đạt cũng không đồng nghĩa mọi lượt lỗi đều gây mất dữ liệu. Không mở rộng theo quy tắc chưa đạt sàn đã nêu trong bài.

**Bài 3.** Given phản hồi mất sau gửi, When kiểm tra xác nhận yêu cầu đã ghi đúng, Then hiện “Đã đăng ký” từ kết quả đối soát và không tạo đăng ký mới. Với cùng Given, When xác nhận chắc chắn chưa ghi, Then báo chưa đăng ký và cho thử lại như một yêu cầu được kiểm soát để chỉ tạo một đăng ký logic. Khi chưa xác định được, Then hiện “Chưa rõ kết quả”, giữ lựa chọn, tiếp tục tra trạng thái hoặc chuyển hỗ trợ; không khuyến khích bấm gửi vô hạn. Cả ba nhánh cần đối chiếu yêu cầu cũ trước khi tạo thêm, vì mất phản hồi không chứng minh thất bại. Việc giữ lựa chọn trong phiên không tự đồng nghĩa lưu bền qua đóng ứng dụng.

**Bài 4.**

**Vấn đề 1 và 3 phải xử lý trước khi mở thử với dữ liệu thật.** Chúng phá vỡ lời hứa về dữ liệu và quyền truy cập. Nhãn beta, số nhóm ít hoặc việc có người hỗ trợ không bù được các thiếu sót này.

**Vấn đề 2 có thể hoãn** nếu bộ tổng kết cơ bản vẫn giúp người dùng mục tiêu đọc và hiểu đúng, không dùng màu làm tín hiệu duy nhất và không có trở ngại tiếp cận nghiêm trọng.

**Vấn đề 4 có thể chấp nhận có điều kiện:** công bố đường liên hệ, khung hỗ trợ, người chịu trách nhiệm và cách xác minh người nhận. Ghi nhận số lần hỗ trợ để không đánh giá sai khả năng tự phục vụ.

**Vấn đề 5 cần xử lý để phép thử được diễn giải đúng.** Có thể hiển thị thời điểm cập nhật và nói rõ tổng kết chưa bao gồm thay đổi vừa thực hiện. Nếu độ trễ 10 phút làm mất giá trị của công việc cần kiểm chứng, phải thay đổi thiết kế hoặc phạm vi, không chỉ thêm một dòng chú thích.

Một lời hứa phù hợp với giả định độ trễ là: “Tổng kết phản ánh các cập nhật đã được xử lý đến thời điểm hiển thị trên màn hình; thay đổi vừa lưu có thể cần tối đa 10 phút để xuất hiện trong phạm vi thử nghiệm này.” Chỉ dùng câu đó khi giới hạn 10 phút đã có cơ sở kiểm chứng; nếu chưa có, phải nói đúng mức độ chưa chắc chắn và tiếp tục đo.

**Vấn đề 6 cần khắc phục trước khi dựa vào tỷ lệ lưu thành công để ra quyết định.** Nếu chỉ biết lượt thành công, mẫu số bị thiếu và không thể tính tỷ lệ thất bại. Có thể dùng cách ghi nhận đơn giản nhưng phải quan sát được các lượt bắt đầu đủ điều kiện và kết quả tương ứng.

Một đặc tả chỉ số có thể là:

- Mẫu số: mọi lượt lưu bắt đầu bởi người dùng thử trong môi trường được hỗ trợ, không gồm dữ liệu kiểm thử nội bộ đã gắn nhãn trước.
- Tử số: các lượt trong mẫu số được xác nhận đúng trong 10 giây, không cần người dùng gửi lại.
- Lượt chưa có kết quả sau 10 giây: không tính là đạt ngưỡng; tiếp tục đối soát để biết chậm, thất bại hay thiếu dữ liệu đo.
- Báo riêng số lượt thiếu kết quả và mức đầy đủ của ghi nhận; không tự xóa các lượt đó khỏi mẫu số để cải thiện tỷ lệ.
- Cửa sổ: hai tuần thử, đồng thời xem theo ngày và theo nhóm để phát hiện ảnh hưởng tập trung.

Hai điều kiện dừng có thể là phát hiện dữ liệu đã báo lưu nhưng bị mất và phát hiện một người truy cập được dữ liệu ngoài quyền. Khi sự cố xảy ra, xác định phạm vi dừng phù hợp để ngăn tổn hại, không mặc định toàn bộ sản phẩm vẫn được vận hành như cũ.

Tín hiệu giá trị: số trưởng nhóm tự hoàn tất tổng kết và cho biết thời gian tổng hợp giảm so với cách cũ. Tín hiệu chi phí ẩn: thời gian người dùng hoặc nhân viên phải nhập lại, đối soát và sửa tay. Cần định nghĩa cách thu thập nhất quán; hai tín hiệu này bổ sung cho nhau, không thay thế nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thu hẹp phạm vi MVP khác với hạ sàn chất lượng của lời hứa đã đưa ra?
2. “Hệ thống hoạt động 99,9% thời gian” có đủ chứng minh hành trình lưu đáng tin không? Vì sao?
3. Vì sao mục tiêu tỷ lệ thành công và điều kiện chặn phải được đặc tả riêng?
4. Điều gì xảy ra với tỷ lệ thành công nếu bỏ người rời màn hình trước khi có sự kiện kết thúc?
5. Một nhóm tự nguyện dùng tiếp nhưng vẫn giữ bảng tính song song vì sợ sai cho biết gì về niềm tin và PMF?
6. Có bản sao lưu và có thể khôi phục khác nhau thế nào khi xét điều kiện mở thử?

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. Thu hẹp phạm vi là nhận làm ít việc hơn và công bố rõ giới hạn; hạ sàn là vẫn nhận việc nhưng không bảo đảm kết quả cần thiết. Cắt bộ biểu đồ có thể hợp lý, còn báo lưu sai làm hỏng cả niềm tin lẫn phép thử giá trị.
2. Không. Chỉ số thời gian hoạt động có thể không phản ánh lưu sai, dữ liệu mất khi mở lại hoặc lỗi tập trung ở một nhóm. Phải đo kết quả hành trình và đối soát dữ liệu đúng với lời hứa.
3. Tỷ lệ mô tả mức vận hành trên một tập quan sát; điều kiện chặn kiểm soát hậu quả không chấp nhận. Một vụ sai quyền không trở nên chấp nhận được chỉ vì hàng nghìn lượt khác thành công.
4. Mẫu số có thể mất đúng các lượt gặp lỗi nên tỷ lệ bị nâng giả. Cần giữ lượt bắt đầu đủ điều kiện, xác định thời hạn chốt kết quả và báo phần thiếu dữ liệu đo riêng.
5. Có thể có giá trị nhưng niềm tin để giao việc thật chưa đủ; công sức duy trì hai bản là chi phí ẩn. Cần hỏi lý do và đo chi phí đó, không suy ra PMF chỉ từ việc quay lại.
6. Bản sao lưu là đầu vào cho khôi phục, chưa chứng minh dùng được. Cần thử phục hồi đúng dữ liệu, xác nhận phạm vi và giới hạn mất thay đổi, người thực hiện và thời gian phù hợp với lời hứa trước khi coi có đường khắc phục đáng tin.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ người dùng, công việc cốt lõi và môi trường được hỗ trợ; phần chưa hỗ trợ đã được công bố trước khi nhận dữ liệu thật.
- [ ] Mỗi lời hứa về lưu, tổng kết và xuất dữ liệu có ca nghiệm thu đối chiếu kết quả với đầu vào nguồn.
- [ ] Đã thử mất mạng trước gửi, mất phản hồi sau gửi, thử lại và xung đột; không có trạng thái “Đã lưu” khi chưa xác nhận.
- [ ] Đã thử đọc, sửa và xuất dữ liệu bằng danh tính khác nhóm hoặc đã bị gỡ; bằng chứng cho thấy bị chặn tại nơi thực thi quyền.
- [ ] Có tử số, mẫu số, thời hạn và cửa sổ đo; lượt thiếu kết quả không bị âm thầm loại khỏi tỷ lệ.
- [ ] Đã xem số tuyệt đối và phân bố theo nhóm/phiên bản bên cạnh tỷ lệ tổng, không dùng trung bình để che một cụm lỗi.
- [ ] Điều kiện dừng vì mất dữ liệu đã xác nhận hoặc sai quyền có chủ sở hữu và hành động cô lập được diễn tập.
- [ ] Có bằng chứng thử khôi phục và mở tệp xuất; phạm vi phục hồi, giới hạn bản nháp và điều kiện mở lại được ghi rõ.
- [ ] Các trạng thái quan trọng đọc hiểu được mà không chỉ dựa vào màu; thông báo lỗi có bước tiếp theo, không chỉ mã lỗi.
- [ ] Nợ chất lượng có người nhận, biện pháp bù và ngày xem lại; khung hỗ trợ, giá trị quan sát và phút sửa tay được ghi nhận tách biệt.

## Kết luận

Chất lượng tối thiểu của MVP không phải số lượng lỗi tối đa được phép tồn tại. Đó là tập lời hứa phải giữ, rủi ro không được vượt qua và bằng chứng cần có để người dùng có thể thử giá trị một cách đáng tin.

Hãy thu hẹp tính năng để có thể làm tốt việc cốt lõi; xác nhận trạng thái trung thực; bảo vệ dữ liệu và quyền kiểm soát; đặt chỉ số có mẫu số rõ; chuẩn bị đường khắc phục trước khi mở rộng. Một MVP đáng tin không đảm bảo đạt độ phù hợp sản phẩm–thị trường, nhưng giúp nhóm học đúng hơn và không tiêu hết niềm tin của người dùng trong quá trình học.

## Tài liệu tham khảo

1. [Google — Site Reliability Engineering](https://sre.google/): tra cứu sách SRE và SRE Workbook, các phần Service Level Objectives, Implementing SLOs và Error Budget Policy để phân biệt chỉ số, mục tiêu vận hành và quy tắc ra quyết định; không sao chép ngưỡng của hệ thống khác làm chuẩn MVP.
2. [OWASP — Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/): tra cứu bộ yêu cầu kiểm chứng an toàn ứng dụng và kiểm soát truy cập, chuyển rủi ro sai quyền thành bằng chứng nghiệm thu thay vì chỉ ẩn nút.
3. [W3C — Web Content Accessibility Guidelines 2.2](https://www.w3.org/TR/WCAG22/): tra cứu các tiêu chí Use of Color, Error Identification và Status Messages để rà thông báo lỗi, trạng thái và khả năng tiếp cận của luồng cốt lõi trên web; với nền tảng khác cần bổ sung hướng dẫn tương ứng.
