# Thiết kế khả năng tiếp cận và tránh loại trừ nhóm người dùng

> **Trọng tâm bài học:** Biến rào cản tiếp cận trên hành trình cốt lõi thành yêu cầu sản phẩm, bằng chứng kiểm chứng và điều kiện phát hành cụ thể. **Nguyên tắc cốt lõi:** Ưu tiên khả năng hoàn thành độc lập và không để số liệu trung bình hay quy mô nhóm nhỏ che khuất người dùng đang bị loại trừ.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt khả năng tiếp cận, tính dễ sử dụng và thiết kế bao trùm.
- Nhận diện rào cản theo nhiệm vụ, cách tương tác, công nghệ và hoàn cảnh sử dụng thay vì chỉ dựa vào chân dung nhân khẩu học.
- Viết yêu cầu sản phẩm và tiêu chí nghiệm thu có thể quan sát, kiểm thử được.
- Ưu tiên xử lý rào cản mà không dùng quy mô nhóm nhỏ để hợp thức hóa việc loại trừ.
- Kết hợp kiểm tra kỹ thuật, đánh giá thủ công và nghiên cứu với người dùng phù hợp.
- Đo kết quả theo từng hành trình, theo dõi chênh lệch giữa các điều kiện sử dụng và ra quyết định phát hành có trách nhiệm.

Một sản phẩm có thể đạt mục tiêu tăng trưởng nhưng vẫn khiến một nhóm người dùng không thể hoàn thành việc cơ bản. Ví dụ, nút đăng ký chỉ có biểu tượng mà không có tên dễ hiểu, thông báo lỗi chỉ đổi màu, hoặc thao tác xác nhận chỉ thực hiện được bằng kéo thả. Nếu báo cáo chỉ nhìn vào tỷ lệ chuyển đổi chung, những rào cản này rất dễ bị che khuất.

Trong quản lý sản phẩm, khả năng tiếp cận là một phần của chất lượng và quản trị rủi ro ngay từ khi xác định vấn đề, kiểm chứng giả thuyết, ưu tiên tính năng và lập lộ trình. Người quản lý sản phẩm cần làm rõ ai có thể bị bỏ lại, họ bị chặn ở đâu, bằng chứng nào cần thu thập và điều kiện nào phải đáp ứng trước khi ra mắt.

## 1. Hiểu đúng vấn đề cần giải quyết

### Khả năng tiếp cận

Khả năng tiếp cận, thường gọi là accessibility, là việc thiết kế để người có những khả năng và nhu cầu khác nhau có thể nhận biết, hiểu và sử dụng sản phẩm, bao gồm người khuyết tật và người sử dụng công nghệ hỗ trợ. Công nghệ hỗ trợ có thể là trình đọc màn hình, bộ chuyển mạch điều khiển, công cụ nhập bằng giọng nói hoặc các thiết lập hỗ trợ có sẵn trên thiết bị.

Một giao diện nhìn đẹp trong bản thiết kế chưa chứng minh được khả năng tiếp cận. Cần kiểm tra cả cấu trúc thông tin, tên và trạng thái của thành phần tương tác, thứ tự điều hướng, phản hồi sau thao tác và khả năng phục hồi khi có lỗi.

### Tính dễ sử dụng

Tính dễ sử dụng tập trung vào việc người dùng thực hiện nhiệm vụ có hiệu quả, tốn bao nhiêu công sức và có hiểu chuyện gì đang diễn ra hay không. Một luồng có thể hoạt động với trình đọc màn hình nhưng yêu cầu đi qua hàng chục thành phần không liên quan trước khi đến nút chính. Luồng đó có thể đã có một số hỗ trợ kỹ thuật, nhưng trải nghiệm vẫn rất khó dùng.

### Thiết kế bao trùm

Thiết kế bao trùm là cách tiếp cận chủ động tìm những cơ chế khiến con người bị loại khỏi sản phẩm, rồi tạo giải pháp cùng những người chịu ảnh hưởng. Phạm vi có thể bao gồm ngôn ngữ, mức độ quen thuộc với công nghệ, thiết bị, điều kiện kết nối và những ràng buộc xã hội liên quan đến nhiệm vụ.

Không nên đánh đồng mọi khó khăn về mạng hay thu nhập với khuyết tật. Tuy nhiên, các yếu tố này có thể kết hợp với một rào cản tiếp cận và làm ảnh hưởng nặng hơn. Chẳng hạn, một biểu mẫu khó dùng còn tự mất dữ liệu khi mạng yếu sẽ tạo chi phí thử lại rất lớn.

### Đừng thiết kế cho một “người dùng trung bình” duy nhất

Nhu cầu có thể lâu dài, tạm thời hoặc phụ thuộc tình huống. Người hạn chế vận động tay, người đang hồi phục sau chấn thương và người chỉ có thể dùng một tay có thể cùng hưởng lợi từ thao tác không đòi hỏi độ chính xác cao. Dù vậy, một ví dụ tình huống không thay thế được việc nghiên cứu với người thực sự sử dụng công nghệ hỗ trợ hằng ngày.

Không có một chế độ duy nhất phù hợp cho tất cả mọi người. Cho phép lựa chọn cách nhận thông tin và cách thực hiện nhiệm vụ thường hữu ích hơn việc thêm một “chế độ đặc biệt” rồi bỏ qua chất lượng của luồng chính.

## 2. Xác định người có thể bị loại trừ từ hành trình sản phẩm

Bắt đầu bằng nhiệm vụ người dùng muốn hoàn thành, không bắt đầu bằng danh sách tính năng hỗ trợ.

Giả sử sản phẩm cho phép người dùng tìm một buổi học, đăng ký chỗ và nhận xác nhận. Hành trình tối thiểu gồm:

1. Tìm được buổi học phù hợp.
2. Hiểu nội dung, điều kiện tham gia, giá và thời gian.
3. Chọn buổi học hoặc suất tham gia.
4. Cung cấp thông tin cần thiết.
5. Kiểm tra và xác nhận đăng ký.
6. Nhận, tìm lại hoặc hủy đăng ký theo chính sách đã công bố.

Nếu bước xác nhận không dùng được với bàn phím, việc các trang khám phá có thể truy cập tốt không đủ để người dùng hoàn thành mục tiêu.

### Bốn câu hỏi cho mỗi bước

| Góc nhìn | Câu hỏi cần đặt | Ví dụ rào cản |
|---|---|---|
| Nhận biết thông tin | Người dùng có tiếp nhận được nội dung và thay đổi trạng thái không? | Lịch học còn chỗ chỉ được đánh dấu bằng màu xanh |
| Thực hiện thao tác | Có cách thao tác phù hợp ngoài chuột, động tác chính xác hoặc cử chỉ phức tạp không? | Phải kéo thẻ lịch vào giỏ đăng ký |
| Hiểu và quyết định | Câu chữ, bố cục và phản hồi có đủ rõ để biết cần làm gì tiếp theo không? | Lỗi “Dữ liệu không hợp lệ” không chỉ ra trường cần sửa |
| Khôi phục và kiểm soát | Người dùng có thể sửa sai, xin thêm thời gian hoặc tiếp tục sau gián đoạn không? | Hết thời gian thao tác thì xóa toàn bộ biểu mẫu mà không cảnh báo |

Bên cạnh bốn câu hỏi trên, kiểm tra các điều kiện công nghệ: màn hình nhỏ, mức phóng to chữ, kết nối không ổn định, thiết bị cũ và những công cụ hỗ trợ thực tế trong phạm vi sản phẩm cam kết hỗ trợ.

### Ghi nhận giả định trước khi biến thành kết luận

Một bảng giả định giúp phân biệt điều đã biết với điều cần kiểm chứng:

| Giả định | Rủi ro nếu sai | Cách thu thập bằng chứng |
|---|---|---|
| Người dùng nhận ra lịch còn chỗ nhờ màu sắc | Một số người không phân biệt được trạng thái | Kiểm tra trạng thái khi không dựa vào màu; thử nhiệm vụ với người dùng phù hợp |
| Ai cũng nhận được cuộc gọi xác minh | Có người không nghe, không nói hoặc không thể nhận cuộc gọi lúc đó | Kiểm tra nhu cầu và khả năng cung cấp phương án xác minh khác, cùng yêu cầu bảo mật |
| Biểu mẫu chỉ cần vài phút | Người nhập chậm không hoàn thành trước khi phiên hết hạn | Quan sát tác vụ với công cụ nhập và điều kiện sử dụng khác nhau |
| Nhóm dùng trình đọc màn hình quá nhỏ để ưu tiên | Rào cản làm người dùng rời đi trước khi hệ thống ghi nhận | Kết hợp nghiên cứu tuyển có chủ đích, phản hồi hỗ trợ và kiểm thử hành trình |

Không suy ra “không có nhu cầu” chỉ vì chưa có phản ánh. Người bị chặn có thể không tìm được kênh hỗ trợ, không muốn tiết lộ thông tin cá nhân hoặc đã rời sản phẩm từ sớm.

## 3. Kiểm chứng cùng người dùng, không chỉ kiểm tra hộ người dùng

### Tuyển theo hành vi và nhu cầu tương tác

Thay vì tuyển một nhóm chung mang tên “người dùng đặc biệt”, hãy xác định các điều kiện có liên quan đến rủi ro của sản phẩm. Ví dụ:

- Người thường điều hướng bằng bàn phím hoặc thiết bị nhập thay thế.
- Người sử dụng trình đọc màn hình trong công việc hằng ngày.
- Người cần phóng to chữ hoặc tăng khả năng phân biệt nội dung.
- Người cần phụ đề hoặc bản chép lời để tiếp nhận nội dung âm thanh.
- Người gặp khó khăn với câu chữ phức tạp, nhiều bước hoặc yêu cầu ghi nhớ thông tin.

Một người có thể thuộc nhiều nhóm nhu cầu; hai người cùng dùng một công cụ có thể có kinh nghiệm và cách làm rất khác nhau. Không dùng một người tham gia để đại diện cho toàn bộ người khuyết tật. Hướng dẫn [W3C WAI về sự tham gia của người dùng](https://www.w3.org/WAI/planning/involving-users/) là nguồn tra cứu cách đưa người có nhu cầu tiếp cận vào suốt quá trình phát triển.

### Chuẩn bị phiên nghiên cứu có thể tham gia được

Khả năng tiếp cận bắt đầu trước buổi thử nghiệm:

- Gửi thư mời, hướng dẫn, biểu mẫu đồng thuận và tài liệu ở định dạng người tham gia sử dụng được.
- Hỏi người tham gia cần điều chỉnh gì để tham gia thoải mái; không yêu cầu chẩn đoán y khoa không cần thiết.
- Khi có thể, để họ dùng thiết bị và thiết lập quen thuộc. Nếu dùng môi trường thử nghiệm khác, ghi rõ giới hạn khi diễn giải kết quả.
- Bố trí thời gian, nghỉ giữa buổi, phương tiện giao tiếp và hỗ trợ phiên phù hợp. Dự trù chi phí điều chỉnh và thù lao trong kế hoạch nghiên cứu.
- Xin phép riêng đối với ghi âm, ghi hình hoặc thu thập dữ liệu có thể nhạy cảm. Chỉ giữ dữ liệu cần thiết, giới hạn người truy cập và thời gian lưu.

### Giao nhiệm vụ theo mục tiêu

Nhiệm vụ tốt: “Bạn muốn đăng ký một buổi học vào chiều thứ Bảy và tìm lại xác nhận sau đó.”

Nhiệm vụ dẫn dắt: “Hãy nhấn nút màu xanh ở góc phải rồi chọn thẻ thứ hai.”

Trong khi quan sát, ghi lại:

- Người dùng định làm gì và đã hiểu trạng thái ra sao.
- Điểm bị chặn, thao tác phải thử lại và thông tin bị bỏ lỡ.
- Họ hoàn thành độc lập, cần gợi ý hay cần người khác làm hộ.
- Cách họ thường xử lý tình huống tương tự ngoài buổi nghiên cứu.
- Mức độ chắc chắn rằng đăng ký đã thành công và cách họ kiểm tra lại.

Nếu người điều phối đã can thiệp, không ghi kết quả là hoàn thành độc lập. Việc giúp người tham gia tiếp tục có thể cần thiết về mặt trải nghiệm, nhưng phải được phản ánh đúng trong dữ liệu.

Mô phỏng như nhắm mắt hoặc chỉ dùng một tay có thể giúp đội ngũ nhận ra giả định của mình. Nó không tái hiện kinh nghiệm sống hay kỹ năng dùng công nghệ hỗ trợ của người khác, và không thay thế nghiên cứu thực tế.

## 4. Chuyển phát hiện thành yêu cầu sản phẩm kiểm thử được

Yêu cầu “giao diện thân thiện và có accessibility” không giúp đội ngũ biết khi nào công việc hoàn tất. Một yêu cầu tốt mô tả nhiệm vụ, điều kiện tương tác, hành vi mong đợi và bằng chứng nghiệm thu.

### Ví dụ chuyển từ ý định sang tiêu chí

| Ý định ban đầu | Yêu cầu có thể nghiệm thu |
|---|---|
| Hỗ trợ người không dùng chuột | Các bước tìm buổi học, chọn lịch, sửa thông tin và xác nhận hoàn thành được bằng bàn phím; vị trí đang tương tác được nhận biết; không mắc kẹt trong thành phần |
| Đọc được bằng trình đọc màn hình | Điều khiển có tên, vai trò và trạng thái phù hợp; thứ tự đọc có nghĩa; thay đổi quan trọng như đăng ký thành công được thông báo mà không bắt người dùng tự dò lại toàn trang |
| Dễ nhìn hơn | Thông tin không chỉ dựa vào màu; chữ và điều khiển vẫn dùng được trong các mức phóng to thuộc ma trận kiểm thử; nội dung quan trọng không bị che hoặc mất |
| Thông báo lỗi rõ ràng | Xác định trường có lỗi, giải thích cách sửa bằng chữ, giữ dữ liệu hợp lệ đã nhập và cung cấp đường đi thuận tiện tới lỗi |
| Video có thể tiếp cận | Có phụ đề được kiểm tra về nội dung và đồng bộ; thông tin hình ảnh thiết yếu cũng có cách tiếp nhận phù hợp khi không nhìn được hình |
| Tránh thao tác quá khó | Các hành động thiết yếu không chỉ có kéo thả hoặc cử chỉ phức tạp; có cách thay thế đạt cùng kết quả |
| Có đủ thời gian hoàn thành | Với giới hạn thời gian do sản phẩm kiểm soát và có thể điều chỉnh, người dùng nhận cảnh báo rõ, có cách xin thêm thời gian và không mất dữ liệu vô cớ |

Không dùng các ví dụ này như một bộ chứng nhận đầy đủ. Đội ngũ vẫn cần thống nhất phạm vi nền tảng, bộ tiêu chí tiếp cận, phiên bản áp dụng và cách đánh giá phù hợp với sản phẩm. Những yêu cầu pháp lý, hợp đồng hoặc ngành nghề phải được người có chuyên môn phù hợp xác nhận riêng.

### Một câu chuyện người dùng hoàn chỉnh hơn

> Khi đăng ký buổi học bằng trình đọc màn hình, tôi cần biết trường nào chưa hợp lệ, cách sửa và đăng ký đã được ghi nhận hay chưa, để hoàn tất mà không phải nhờ người khác đọc màn hình hoặc nhập hộ.

Ví dụ tiêu chí nghiệm thu cho lỗi email:

```text
Cho trước: người dùng đã nhập tên, chọn buổi học và nhập email sai định dạng.
Khi: người dùng gửi biểu mẫu bằng một phương thức nhập được hỗ trợ.
Thì:
- Biểu mẫu không tạo đăng ký mới.
- Có thông báo bằng chữ xác định lỗi email và gợi ý cách sửa.
- Thông báo liên kết rõ với trường email đối với công nghệ hỗ trợ.
- Người dùng nhận biết được có lỗi và đi tới trường cần sửa.
- Tên và lựa chọn buổi học hợp lệ vẫn được giữ lại.
- Sau khi sửa, người dùng có thể gửi lại và nhận một xác nhận rõ ràng.
```

Tiêu chí cần xét cả trạng thái tải, không có dữ liệu, lỗi kết nối và gửi lặp. Chỉ thử màn hình ở trạng thái lý tưởng sẽ bỏ sót nhiều điểm khiến người dùng không biết nên chờ, thử lại hay dừng.

### Tách ràng buộc thật khỏi thói quen thiết kế

Nếu một suất học chỉ được giữ trong một thời gian nhất định do giới hạn chỗ, đội ngũ cần giải thích lý do, cảnh báo rõ và thiết kế cách xử lý khi hết hạn. Không hứa gia hạn vô hạn nếu điều đó làm sai quy tắc giữ chỗ. Tuy nhiên, “thư viện mặc định hoạt động như vậy” không phải lý do đủ để buộc người dùng chạy đua với một bộ đếm không cần thiết.

Tương tự, cần duy trì yêu cầu bảo mật khi bổ sung phương thức xác thực thay thế. Không xử lý vấn đề tiếp cận bằng cách bỏ xác minh hoặc chuyển người dùng sang kênh làm lộ thông tin riêng tư.

## 5. Ưu tiên theo mức độ loại trừ và hậu quả

Khả năng tiếp cận thường thất thế khi mọi yêu cầu đều được xếp hạng bằng số người dùng hiện tại nhân với doanh thu dự kiến. Cách tính đó dễ tạo vòng lặp: sản phẩm có rào cản, nhóm chịu rào cản không sử dụng, số liệu nhóm nhỏ, rồi đội ngũ kết luận không đáng sửa.

### Dùng điều kiện tối thiểu trước điểm ưu tiên

Một cách làm thực dụng gồm hai tầng:

1. **Điều kiện chất lượng bắt buộc:** Không tạo rào cản đã biết khiến người dùng không hoàn thành được hành trình cốt lõi trong phạm vi hỗ trợ đã cam kết; đáp ứng yêu cầu bắt buộc đã được xác định cho sản phẩm.
2. **Ưu tiên cải thiện còn lại:** So sánh mức nghiêm trọng, độ thường gặp, phạm vi ảnh hưởng, độ chắc chắn của bằng chứng, chi phí và khả năng tái sử dụng giải pháp.

Không dùng tổng điểm thương mại để bỏ qua tầng thứ nhất. Khi cần thu hẹp phạm vi ra mắt, hãy cân nhắc bỏ hoặc thiết kế lại thành phần gây chặn thay vì giữ tính năng nhưng chấp nhận một nhóm không thể dùng được.

### Ví dụ thang mức độ nội bộ

Bảng sau là quy ước minh họa cho một đội sản phẩm, không phải phân loại pháp lý hoặc chuẩn chứng nhận:

| Mức độ | Biểu hiện | Cách xử lý dự kiến |
|---|---|---|
| Chặn nhiệm vụ cốt lõi | Không thể đăng ký, xác nhận hoặc hủy; không có đường đi phù hợp khác | Chặn phát hành phần thay đổi liên quan; chỉ tiếp tục khi khắc phục và kiểm thử lại |
| Cản trở nghiêm trọng | Chỉ hoàn thành khi người khác làm hộ, phải cung cấp thêm thông tin nhạy cảm hoặc chịu chi phí bất hợp lý | Ưu tiên cao, xác định giải pháp và trách nhiệm rõ; xem xét lại điều kiện phát hành |
| Tăng công sức đáng kể | Có thể hoàn thành độc lập nhưng phải lặp nhiều thao tác hoặc dò tìm thông tin | Lập kế hoạch sửa cùng bằng chứng và thời hạn cụ thể |
| Gây khó chịu cục bộ | Chưa ngăn hoàn thành nhưng làm trải nghiệm thiếu nhất quán | Sửa trong công việc chất lượng phù hợp; theo dõi nếu tác động thực tế lớn hơn dự kiến |

Không xếp lỗi vào mức nhẹ chỉ vì có nút “liên hệ hỗ trợ”. Kênh thay thế phải được đánh giá về giờ phục vụ, thời gian chờ, chi phí, quyền riêng tư và khả năng hoàn thành độc lập. Một số nhu cầu hỗ trợ vẫn cần con người, nhưng đó không phải lý do để bỏ mặc rào cản có thể tránh trong luồng tự phục vụ.

### Ghi sổ rủi ro đủ để hành động

Mỗi rào cản quan trọng nên có:

- Hành trình, bước và điều kiện sử dụng chịu ảnh hưởng.
- Mô tả hậu quả đối với người dùng, tách khỏi tên lỗi kỹ thuật.
- Bằng chứng và phần còn chưa chắc chắn.
- Mức độ, phạm vi ảnh hưởng đã biết và mức ưu tiên.
- Người chịu trách nhiệm, phương án xử lý và ngày xem xét lại.
- Bằng chứng cần có để xác nhận đã khắc phục.

Ví dụ, “thành phần chọn lịch có vấn đề” quá mơ hồ. “Người dùng bàn phím không thể chọn suất học vì các ô lịch không nhận điều hướng; hành trình dừng trước khi xác nhận” cho thấy ngay hậu quả và lý do phải xử lý.

### Vòng quyết định chất lượng và rủi ro tiếp cận

```mermaid
flowchart TD
    A["Xác định hành trình cốt lõi"] --> B["Nhận diện điều kiện dễ bị loại trừ"]
    B --> C["Nghiên cứu cùng người dùng và kiểm tra"]
    C --> D["Đặc tả tiêu chí và xếp mức rủi ro"]
    D --> E["Sửa thành phần và các trạng thái"]
    E --> F["Kiểm thử lại theo ma trận"]
    F --> G{"Còn rào cản chặn nhiệm vụ?"}
    G -->|Có| D
    G -->|Không| H["Quyết định phát hành trong phạm vi đã xác minh"]
    H --> I["Theo dõi và kiểm tra hồi quy"]
    I --> B
```

Nếu còn điểm chặn, đội quay lại tiêu chí và phương án sửa thay vì dùng ngày ra mắt để bỏ qua bằng chứng. Nhánh “không” chỉ cho phép xem xét phát hành trong phạm vi đã kiểm chứng, không phải tuyên bố sản phẩm tiếp cận được trong mọi hoàn cảnh.

## 6. Đưa khả năng tiếp cận vào cách làm việc của đội ngũ

### Trong khám phá vấn đề

Xác định phạm vi người dùng và điều kiện sử dụng, ghi giả định dễ gây loại trừ, tuyển người tham gia phù hợp. Kiểm tra cả phương án thay thế ngoài sản phẩm hiện tại để hiểu chi phí thật mà người dùng đang gánh.

### Trong thiết kế giải pháp

Thiết kế cả thứ tự điều hướng, cách đọc thông tin, trạng thái lỗi và cách phục hồi. Chọn thành phần đã được đánh giá phù hợp thay vì chỉ dựa vào giao diện mẫu. Nếu một thành phần dùng chung được sửa tốt, lợi ích có thể lan sang nhiều hành trình.

Bản mẫu hình ảnh có thể kiểm chứng bố cục hoặc câu chữ nhưng thường chưa đủ để kết luận về tương tác với công nghệ hỗ trợ. Ghi rõ giả thuyết nào cần bản chạy thật để kiểm tra.

### Trong lập kế hoạch và phát triển

Đưa tiêu chí vào câu chuyện sản phẩm ngay từ đầu, ước lượng cả thời gian kiểm thử và sửa lỗi. Không để khả năng tiếp cận thành một hạng mục cuối đợt phát triển không có người phụ trách.

Phân công theo trách nhiệm thực tế:

| Vai trò | Trách nhiệm chính |
|---|---|
| Quản lý sản phẩm | Xác định kết quả, phạm vi hỗ trợ, mức ưu tiên, điều kiện phát hành và xử lý đánh đổi |
| Nghiên cứu người dùng | Lập kế hoạch tuyển, tổ chức phiên tiếp cận được và diễn giải bằng chứng đúng giới hạn |
| Thiết kế nội dung và trải nghiệm | Thông tin dễ hiểu, cấu trúc hợp lý, tương tác và trạng thái được đặc tả đầy đủ |
| Kỹ thuật | Cấu trúc, hành vi tương tác và tích hợp công nghệ hỗ trợ hoạt động trên sản phẩm thật |
| Kiểm thử | Thực hiện ma trận kiểm tra, ghi bằng chứng, kiểm tra lại và phòng ngừa lỗi tái xuất hiện |
| Hỗ trợ khách hàng | Kênh phản hồi có thể tiếp cận, nhận diện điểm bị chặn và chuyển phản hồi thành dữ liệu hành động |

Chuyên gia khả năng tiếp cận có thể hướng dẫn và đánh giá các ca khó, nhưng không nên trở thành người duy nhất chịu trách nhiệm cho chất lượng của cả sản phẩm.

### Với nhà cung cấp và thành phần bên ngoài

Luồng của sản phẩm có thể phụ thuộc vào xác thực, thanh toán, tài liệu hoặc công cụ đặt lịch bên thứ ba. Người dùng vẫn bị chặn nếu một mắt xích không tiếp cận được.

Trước khi chọn nhà cung cấp, yêu cầu bằng chứng phù hợp, thử hành trình quan trọng và thống nhất cách tiếp nhận, khắc phục lỗi. Một tuyên bố chung của nhà cung cấp không thay thế việc kiểm tra phiên bản và cấu hình đang tích hợp. Theo dõi lại khi nhà cung cấp thay đổi giao diện hoặc hành vi.

## 7. Kiểm chứng trước phát hành bằng nhiều lớp bằng chứng

Không có một công cụ duy nhất xác nhận đầy đủ khả năng tiếp cận, như [tổng quan đánh giá của W3C WAI](https://www.w3.org/WAI/test-evaluate/) lưu ý về vai trò của đánh giá con người. Cần kết hợp các lớp kiểm tra có mục đích khác nhau:

| Lớp kiểm tra | Giúp phát hiện | Giới hạn cần nhớ |
|---|---|---|
| Tự động | Một số vấn đề cấu trúc, nhãn hoặc quy tắc kiểm tra được bằng máy | Không chứng minh tên gọi có nghĩa, nội dung dễ hiểu hay nhiệm vụ thực sự hoàn thành được |
| Đánh giá thủ công | Thứ tự điều hướng, vị trí tương tác, bẫy bàn phím, phóng to và hành vi trạng thái | Phụ thuộc kỹ năng người kiểm tra và phạm vi đã chọn |
| Thử với công nghệ hỗ trợ | Cách tên, trạng thái và thay đổi được trình bày trong môi trường thật | Một tổ hợp thiết bị và công cụ không đại diện cho mọi tổ hợp |
| Nghiên cứu với người dùng | Khả năng hoàn thành độc lập, khó hiểu, chiến lược xử lý và chi phí thực tế | Mẫu nhỏ không cho phép suy rộng mọi tỷ lệ trong thị trường |

Ma trận kiểm thử nên ghi nền tảng, thiết bị hoặc trình duyệt được hỗ trợ, phương thức nhập, công nghệ hỗ trợ liên quan, hành trình và trạng thái cần thử. Chọn theo rủi ro và bằng chứng sử dụng; ghi rõ những tổ hợp chưa kiểm chứng thay vì tuyên bố “hỗ trợ mọi thiết bị”.

### Điều kiện phát hành có thể quan sát

Ví dụ cho lần thay đổi luồng đăng ký:

- Các hành trình cốt lõi đã được chạy trên ma trận kiểm thử đã thống nhất.
- Không còn lỗi chặn nhiệm vụ cốt lõi đã biết do phần thay đổi gây ra.
- Lỗi đã sửa có bằng chứng kiểm thử lại; những thành phần dùng chung chịu ảnh hưởng được kiểm tra hồi quy.
- Những vấn đề còn lại có mức độ, chủ sở hữu và thời điểm xử lý rõ ràng, phù hợp với yêu cầu bắt buộc của sản phẩm.
- Hướng dẫn và kênh phản hồi có thể tiếp cận; đội hỗ trợ biết cách ghi nhận và chuyển lỗi.
- Có cách dừng hoặc quay lại phiên bản trước nếu phát hiện rào cản nghiêm trọng sau phát hành.

Các điều kiện trên là đề xuất vận hành cho ví dụ. Cần điều chỉnh theo rủi ro thực tế và tiêu chí đã chọn. Việc hoàn thành danh sách nội bộ không tự động chứng minh tuân thủ một chuẩn hay quy định bên ngoài.

## 8. Đo kết quả mà không biến người dùng thành dữ liệu nhạy cảm

### Theo dõi cả kết quả và chênh lệch

Chỉ số trung tâm nên gắn với nhiệm vụ có giá trị, chẳng hạn tỷ lệ đăng ký thành công độc lập. Một số chỉ số bổ sung:

- Tỷ lệ bỏ cuộc tại từng bước của hành trình.
- Tỷ lệ gặp lỗi, số lần thử lại và dữ liệu phải nhập lại.
- Tỷ lệ hoàn thành cần trợ giúp, tách khỏi hoàn thành độc lập.
- Thời gian hoàn thành và mức tự tin của người dùng sau nhiệm vụ.
- Số rào cản nghiêm trọng đang mở, thời gian khắc phục và lỗi tái xuất hiện.
- Chất lượng tiếp nhận phản hồi: người dùng có gửi được phản hồi và có nhận được câu trả lời sử dụng được không.

Không đặt mục tiêu mọi người hoàn thành nhanh như nhau. Một người có thể chọn nhịp độ chậm hơn nhưng vẫn hoàn thành độc lập, hiểu rõ và kiểm soát tốt. Thời gian là tín hiệu cần giải thích trong hoàn cảnh, không phải lý do ép người dùng thao tác nhanh hơn.

### Chọn dữ liệu cần thiết, không suy đoán tình trạng cá nhân

Không mặc định theo dõi công nghệ hỗ trợ hoặc suy luận khuyết tật từ hành vi để tạo phân khúc phân tích. Dữ liệu như vậy có thể nhạy cảm, không đầy đủ và dễ bị diễn giải sai.

Có thể bắt đầu bằng lỗi ở từng bước, phản hồi tự nguyện và các nhóm nghiên cứu đã đồng thuận. Khi thật sự cần đo theo điều kiện tương tác, phải xác định mục đích, cơ sở thu thập phù hợp, cách xin đồng thuận khi cần, quyền truy cập, thời gian lưu và biện pháp tránh nhận diện người trong nhóm nhỏ. Không công khai bảng phân tích khiến cá nhân có thể bị nhận ra.

### Đọc dữ liệu đúng giới hạn

Dữ liệu sản phẩm thường chỉ ghi nhận người đã tiếp cận được một bước nhất định. Người không vượt qua trang đầu hoặc không tải được nội dung có thể không nằm trong mẫu. Vì vậy, tỷ lệ chuyển đổi của người đã bắt đầu không mô tả đầy đủ mức độ bao trùm của sản phẩm.

Kết hợp số liệu với nghiên cứu định tính, phản hồi hỗ trợ và đánh giá hành trình. Nếu một sửa đổi làm tỷ lệ hoàn thành tốt hơn nhưng số cuộc gọi nhờ người khác làm hộ tăng lên, cần kiểm tra định nghĩa thành công thay vì vội kết luận chất lượng đã cải thiện.

## 9. Sản phẩm mẫu: hồ sơ quyết định ra mắt Lớp Mở

Toàn bộ tên, số liệu, nguồn lực và quy tắc trong tình huống này là giả định học tập, không phải dữ liệu thị trường hoặc cam kết của một sản phẩm thật.

### Bối cảnh và dữ kiện

Sản phẩm **Lớp Mở** đang thử nghiệm luồng đăng ký buổi học mới. Một phiên nghiên cứu có 20 người, mỗi người thực hiện một nhiệm vụ đăng ký trên phiên bản hiện tại. Hai nhóm tuyển riêng trong bài tập không chồng lặp:

| Nhóm thử nghiệm | Số người | Hoàn thành độc lập | Hoàn thành sau khi người điều phối giúp | Không hoàn thành |
|---|---:|---:|---:|---:|
| Nhóm dùng chuột hoặc cảm ứng trong nhiệm vụ | 12 | 11 | 1 | 0 |
| Nhóm có nhu cầu tương tác tiếp cận được tuyển riêng | 8 | 3 | 2 | 3 |
| Tổng | 20 | 14 | 3 | 3 |

Trong nhóm thứ hai, 4 người thường dùng trình đọc màn hình và 4 người thường điều hướng chỉ bằng bàn phím. Bảng không tách kết quả hoàn thành theo hai phương thức này, nên chưa thể so sánh tỷ lệ giữa chúng.

Quan sát ghi nhận:

- Hai người dùng bàn phím không thể đi tới một số ô chọn lịch.
- Một người dùng trình đọc màn hình không nhận biết được trạng thái xác nhận sau khi gửi.
- Ba lượt cần hỗ trợ có cả việc người điều phối chỉ vị trí lỗi và giải thích trường cần sửa.
- Có lỗi nội dung: trường bắt buộc chỉ được phân biệt bằng màu viền.

Đội có 5 ngày công kỹ thuật trước đợt ra mắt. Các ước lượng đã có gồm:

| Hạng mục | Ước lượng kỹ thuật | Bằng chứng hiện có |
|---|---:|---|
| Sửa chọn lịch và hành vi điều hướng bàn phím | 2 ngày công | Quan sát được điểm chặn tại bước chọn lịch |
| Sửa nhãn, trạng thái xác nhận và liên kết thông báo lỗi | 2 ngày công | Quan sát được việc bỏ lỡ trạng thái và cần người giải thích lỗi |
| Thêm hoạt ảnh chúc mừng và hiệu ứng chuyển cảnh | 3 ngày công | Mong muốn của nội bộ, chưa có bằng chứng về giá trị đối với nhiệm vụ |

Đây chỉ là năng lực kỹ thuật; thời gian nghiên cứu và kiểm thử lại phải được phối hợp riêng. Nếu chưa bố trí được, đội chưa thể coi hai hạng mục sửa lỗi là đã đủ điều kiện phát hành sau khi hoàn tất lập trình.

### Phân tích số liệu và phương án ưu tiên

**Cách tính:**

- Nhóm dùng chuột hoặc cảm ứng: 11 / 12, xấp xỉ 91,7% hoàn thành độc lập.
- Nhóm nhu cầu tương tác tiếp cận: 3 / 8 = 37,5% hoàn thành độc lập.
- Toàn bộ mẫu: 14 / 20 = 70% hoàn thành độc lập.
- Chênh lệch: 11 / 12 trừ 3 / 8, xấp xỉ 54,2 điểm phần trăm.
- Nếu tính cả lượt cần giúp: 17 / 20 = 85%. Con số này che khuất việc 3 người cần trợ giúp và 3 người vẫn không hoàn thành.

Không diễn giải các tỷ lệ này thành ước lượng chính xác cho toàn bộ người dùng. Đây là mẫu nghiên cứu nhỏ, được tuyển có chủ đích, không phải mẫu ngẫu nhiên của thị trường. Tuy nhiên, những điểm chặn quan sát được vẫn là bằng chứng cụ thể cần xử lý.

**Ưu tiên hợp lý:** Làm hai hạng mục sửa rào cản trước, tổng cộng 4 ngày công kỹ thuật; hoãn hoạt ảnh. Ngày công còn lại là khoảng đệm nhỏ cho tích hợp hoặc sửa phát sinh, không phải bằng chứng rằng toàn bộ kiểm thử chắc chắn đủ thời gian. Nếu kiểm thử lại chưa đạt hoặc phát hiện lỗi chặn mới, điều chỉnh phạm vi hoặc thời điểm ra mắt.

**Ví dụ tiêu chí nghiệm thu:**

- Người dùng bàn phím có thể tới bộ chọn lịch, biết lựa chọn hiện tại và lịch không còn chỗ, chọn một suất hợp lệ, sửa lựa chọn và rời bộ chọn để tiếp tục; vị trí tương tác luôn nhận biết được và không bị kẹt.
- Sau khi gửi đăng ký hợp lệ, người dùng trình đọc màn hình nhận biết rõ trạng thái thành công, biết buổi học đã chọn và có đường đi tới thông tin xác nhận; không phải gửi lại chỉ để đoán thao tác đã thành công chưa.

**Bằng chứng cần bổ sung:** Kết quả kiểm thử lại với người dùng phù hợp và công nghệ hỗ trợ trong phạm vi cam kết; kiểm tra giữ dữ liệu khi lỗi; kiểm tra trạng thái gửi thất bại hoặc gửi lặp; kiểm tra hồi quy các bước liên quan. Cũng cần làm rõ liệu lỗi viền màu đã nằm trong phạm vi sửa thứ hai hay cần công việc bổ sung. Không tự giả định một hạng mục có tên rộng sẽ xử lý hết mọi lỗi.

### Đầu ra hoàn chỉnh: phiếu quyết định và tiêu chí bàn giao

Đây là **hồ sơ đề xuất trước sửa lỗi**, không phải biên bản kiểm thử đã đạt. Các mã và quy tắc chi tiết dưới đây được bổ sung riêng cho ví dụ học tập, không phải dữ kiện quan sát mới.

| Thành phần hồ sơ | Nội dung đã chốt cho ví dụ |
|---|---|
| Kết quả người dùng | Tìm buổi học, chọn suất, nhập và sửa thông tin, xác nhận, tìm lại xác nhận hoặc hủy theo chính sách mà không cần người khác thao tác hộ |
| Quyết định hiện tại | Chưa phát hành luồng mới vì có điểm chặn đã quan sát và chưa có bằng chứng kiểm thử lại |
| Phạm vi sửa | Sửa chọn lịch, nhãn, trạng thái và liên kết lỗi; lỗi chỉ dùng viền màu phải có đầu việc được xác nhận, không mặc định đã nằm trong ước lượng 2 ngày công |
| Nguồn lực | Hai hạng mục ban đầu ước lượng 4 ngày công; giữ 1 ngày công dự phòng, hoãn hoạt ảnh và lên lịch kiểm thử riêng; nếu phần bổ sung vượt năng lực 5 ngày công thì thu hẹp phạm vi hoặc hoãn, không bỏ tiêu chí chất lượng |
| Chủ sở hữu | PM chốt phạm vi và quyết định phát hành; kỹ thuật sửa; thiết kế nội dung đặc tả lỗi; QA ghi kết quả từng tiêu chí; nghiên cứu viên tổ chức kiểm chứng phù hợp |
| Bằng chứng cần bàn giao | Ma trận thiết bị, trình duyệt, phương thức nhập và công nghệ hỗ trợ được đội thống nhất trước kiểm thử; kết quả từng bước, trạng thái, lỗi và kiểm thử lại |
| Điều kiện mở phát hành | Các tiêu chí dưới đây đạt trong ma trận đã chốt, không còn điểm chặn đã biết, lỗi còn lại có chủ sở hữu và lịch xử lý; PM cùng QA rà soát bằng chứng |
| Theo dõi sau ra mắt | Tách hoàn thành độc lập khỏi cần giúp; theo dõi lỗi từng bước và phản hồi tự nguyện; dừng triển khai luồng mới nếu tái xuất hiện rào cản chặn nhiệm vụ |

Bộ tiêu chí nghiệm thu nối các bước thành một hành trình, không chỉ mô tả vài điều khiển rời rạc:

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| AC1 | Người dùng mở danh sách buổi học trong tổ hợp hỗ trợ đã chọn | Tìm và đọc chi tiết một buổi học | Đọc được nội dung, điều kiện, giá, thời gian và tình trạng chỗ bằng chữ có cấu trúc; không phải dựa riêng vào màu |
| AC2 | Bộ chọn lịch có suất hợp lệ và suất hết chỗ | Dùng bàn phím duyệt, chọn rồi đổi suất | Biết vị trí tương tác, tên và trạng thái từng suất; không chọn được suất hết chỗ; có thể rời bộ chọn và tiếp tục mà không bị kẹt |
| AC3 | Tên và suất hợp lệ nhưng email sai định dạng | Gửi đăng ký | Chưa tạo đăng ký; báo lỗi bằng chữ liên kết với email, hướng dẫn sửa và cho tới lỗi thuận tiện; giữ các dữ liệu hợp lệ |
| AC4 | Người dùng đã sửa email và máy chủ ghi nhận đăng ký | Gửi lại rồi dùng trình đọc màn hình kiểm tra | Nhận biết thành công, buổi học và mã xác nhận; mở được phần tìm lại và hướng dẫn hủy theo chính sách; không cần gửi thêm để đoán trạng thái |
| AC5 | Đã có đăng ký được ghi nhận nhưng phản hồi mạng bị gián đoạn | Người dùng kiểm tra trạng thái hoặc thử lại | Hệ thống đối chiếu lần gửi cũ, không tạo đăng ký trùng; thông báo trạng thái có thể tiếp nhận và cho tìm lại xác nhận |
| AC6 | Người dùng mở lại đăng ký đã xác nhận | Chọn hủy trong điều kiện chính sách cho phép và xác nhận hủy | Có bước kiểm tra trước hành động, trạng thái hủy được thông báo bằng chữ và công nghệ hỗ trợ; không để người dùng nhầm là chỗ vẫn được giữ |

**Nhánh biên bổ sung:** Nếu suất vừa hết chỗ khi gửi, máy chủ không tạo đăng ký và không hiển thị thành công giả. Thông báo rõ suất đã hết, giữ thông tin hợp lệ cần thiết trong phiên, đưa ra cách chọn suất khác bằng phương thức nhập đang dùng và yêu cầu người dùng kiểm tra trước khi gửi lại. Nếu việc giữ dữ liệu phụ thuộc phiên hoặc quyền riêng tư, phải nêu giới hạn đó thay vì hứa giữ vô thời hạn. AC5 cần được kiểm thử bằng tình huống phản hồi bị mất sau khi máy chủ ghi nhận, không chỉ bằng cách ngắt mạng trước khi gửi.

### Vì sao thiết kế hồ sơ như vậy?

1. **Tách quan sát, quyết định và xác minh:** Mức chênh lệch 54,2 điểm phần trăm giúp thấy vấn đề trong mẫu; điểm chặn cụ thể mới chỉ ra cần sửa gì. Chưa có kết quả kiểm thử lại thì phiếu vẫn ghi “chưa phát hành”, không tự suy ra sửa xong là đạt.
2. **Nghiệm thu theo hành trình và trạng thái:** AC1–AC6 nối khám phá, chọn, sửa lỗi, xác nhận và quản lý đăng ký. Điều này tránh một bộ chọn lịch dùng được nhưng xác nhận hoặc hủy vẫn không thể hoàn thành độc lập.
3. **Không chuyển chi phí sửa lỗi sang người dùng:** Giữ thông tin hợp lệ và đối chiếu lần gửi cũ giảm nhập lại, đăng ký trùng và nhu cầu nhờ người khác làm hộ; vẫn không bỏ xác minh hay quy tắc chỗ học.
4. **Giới hạn tuyên bố theo bằng chứng:** Ma trận kiểm thử và trách nhiệm bàn giao được chốt trước khi ký phát hành. Báo cáo kỹ thuật và nghiên cứu bổ sung cho nhau; tỷ lệ mẫu nhỏ không trở thành tuyên bố tuân thủ hay tỷ lệ thành công toàn thị trường.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ mở việc sửa khi có khiếu nại | Giả định không phản ánh nghĩa là không có lỗi; người bị chặn phải tự báo hoặc đã rời đi nên không được ghi nhận | Kiểm tra chủ động hành trình cốt lõi trước ra mắt, tuyển theo nhu cầu tương tác và thử cả kênh báo lỗi |
| Đóng hạng mục vì công cụ tự động báo sạch | Nhầm độ bao phủ của công cụ với khả năng hoàn thành; tên gọi vô nghĩa hoặc thứ tự điều hướng sai có thể bị bỏ sót | Giữ kiểm tra thủ công, công nghệ hỗ trợ và thử nhiệm vụ với người dùng; lưu riêng bằng chứng mỗi lớp |
| Tạo phiên bản thay thế nghèo chức năng | Bản thay thế cập nhật chậm, thiếu thao tác chính hoặc đòi tiết lộ nhu cầu cá nhân nên vẫn loại trừ | Ưu tiên luồng chính tiếp cận được; nếu cần phương án thay thế, đối chiếu cùng nhiệm vụ, quyền riêng tư và chi phí thực tế |
| Hạ mức lỗi vì “ít người bị ảnh hưởng” | Trộn mức nghiêm trọng với quy mô quan sát, trong khi số liệu có thể đã bỏ sót người không vào được sản phẩm | Ghi mức chặn nhiệm vụ độc lập với quy mô; xử lý điều kiện chất lượng bắt buộc trước điểm ưu tiên thương mại |
| Giao toàn bộ cho thiết kế hoặc QA | Không ai sở hữu đánh đổi phạm vi, nhà cung cấp và lịch ra mắt, khiến rào cản bị để lại tới cuối | PM sở hữu quyết định phát hành, phân công thiết kế, kỹ thuật và QA có đầu ra cụ thể; kiểm tra cả bước của nhà cung cấp |
| Sửa một lần rồi bỏ kiểm tra | Thành phần mới, nội dung mới hoặc nhà cung cấp cập nhật tái tạo lỗi cũ | Thêm ca hồi quy cho lỗi đã sửa, cập nhật quy tắc thành phần dùng chung, rà lại khi tích hợp thay đổi và theo dõi phản hồi sau ra mắt |

## Bài thực hành

Các bài dưới đây là những ca giả định độc lập, không cộng số liệu với Lớp Mở hoặc với nhau. Nêu rõ giả định nếu cần bổ sung dữ kiện.

### Bài 1. Chuyển dấu hiệu giao diện thành tiêu chí

**Đầu vào:** Thư viện số đánh dấu sách còn mượn được bằng viền xanh, hết lượt bằng viền đỏ; không có chữ chỉ trạng thái. Nút lưu sách chỉ là ngôi sao không có tên được cung cấp cho công nghệ hỗ trợ.

**Đầu ra:** Lập bảng hai hàng, mỗi hàng gồm rào cản, hậu quả đối với một nhu cầu tương tác cụ thể và một tiêu chí Cho trước–Khi–Thì có thể kiểm thử. Không dùng câu “hỗ trợ accessibility tốt hơn”.

### Bài 2. Phục hồi sau hết hạn giữ chỗ

**Đầu vào:** Luồng đặt lịch tư vấn giả định giữ một chỗ trong 90 giây. Khi hết hạn, hệ thống trả chỗ về kho và có thể có người khác lấy; không được hứa gia hạn hoặc giữ chỗ đã mất. Bản hiện tại tự xóa toàn bộ biểu mẫu và đưa người dùng về trang đầu. Đội có thể thay cách chọn lại chỗ và cách giữ thông tin hợp lệ trong phiên.

**Đầu ra:** Viết ba tiêu chí nghiệm thu cho trước hết hạn, đúng lúc hết hạn và chọn lại sau hết hạn. Nêu một thay đổi thiết kế cần cân nhắc nếu thời gian vẫn khiến một nhóm không thể hoàn thành, thay vì mặc định cảnh báo là đủ.

### Bài 3. Đọc đúng dữ liệu hoàn thành

**Đầu vào:** Một thử nghiệm mới có hai nhóm không chồng lặp. Nhóm chuột/cảm ứng gồm 10 người: 9 hoàn thành độc lập, 1 cần người điều phối giúp. Nhóm chỉ dùng bàn phím gồm 6 người: 3 hoàn thành độc lập, 1 cần giúp, 2 không hoàn thành. Không thu thập dữ liệu trình đọc màn hình.

**Đầu ra:** Tính tỷ lệ độc lập từng nhóm, toàn bộ mẫu, chênh lệch theo điểm phần trăm và tỷ lệ toàn mẫu nếu gộp cần giúp. Viết hai giới hạn diễn giải và một việc kiểm chứng tiếp theo có liên quan đến rào cản.

### Bài 4. Lập kế hoạch kiểm chứng và quyết định phát hành

**Đầu vào:** Cổng nộp hồ sơ học bổng có ba bước cốt lõi: xác thực, tải hồ sơ, nhận biên nhận. Dịch vụ xác thực ngoài chỉ đọc mã qua cuộc gọi thoại; người tham gia không nghe được cuộc gọi bị chặn. Bước tải tệp chỉ có kéo thả; khi mất mạng không rõ hồ sơ đã nhận hay chưa. Chưa thử với bàn phím và trình đọc màn hình. Đội muốn thu thập chẩn đoán khuyết tật để chia nhóm báo cáo, nhưng chưa xác định mục đích cần thiết.

**Đầu ra:** Viết kế hoạch ngắn gồm ba rủi ro có chủ sở hữu, ma trận ít nhất ba ca kiểm chứng theo bước và điều kiện tương tác, điều kiện dừng/mở phát hành, cùng phương án dữ liệu tối thiểu. Phương án xác thực thay thế phải được đội bảo mật đánh giá, không được bỏ xác minh hoặc coi hỗ trợ qua điện thoại là lối đi tương đương.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Một đáp án đạt có thể gồm:

| Rào cản | Hậu quả | Tiêu chí gợi ý |
|---|---|---|
| Chỉ dùng màu cho tình trạng sách | Người không phân biệt được hai màu không biết sách có thể mượn hay không | Cho trước danh sách có sách còn và hết lượt, khi xem mà không dựa vào màu hoặc dùng trình đọc màn hình, thì nhận biết tình trạng từng sách qua chữ và thông tin trạng thái có cấu trúc |
| Nút ngôi sao không có tên | Người dùng trình đọc màn hình không biết mục đích thao tác và sách nào đang được tác động | Cho trước một thẻ sách, khi điều hướng tới nút lưu, thì nhận biết đây là hành động lưu sách đó và trạng thái đã lưu/chưa lưu; khi kích hoạt thì trạng thái cập nhật được nhận biết |

Hai tiêu chí gắn với kết quả nhận biết và thao tác, nên QA có thể thử được thay vì chỉ xác nhận đã thêm một biểu tượng.

**Bài 2.** Trước hết hạn: người dùng nhận cảnh báo rõ theo phương thức tương tác đang dùng, biết thời gian còn lại và cách tiếp tục; không tự đổi vị trí tương tác khiến họ mất định hướng. Tại hết hạn: thông báo chỗ đã được trả lại, chưa có đặt lịch thành công, giữ các trường hợp lệ trong phạm vi phiên đã công bố, không báo giữ chỗ cũ. Sau hết hạn: chọn chỗ còn trống khác bằng bàn phím hoặc công nghệ hỗ trợ trong ma trận, kiểm tra lại thông tin rồi xác nhận; hệ thống kiểm tra lại tồn chỗ trước khi ghi nhận. Cần cân nhắc chuyển bước nhập dài ra trước khi bắt đầu giữ chỗ hoặc thay quy trình giữ chỗ, rồi kiểm chứng lại với người chịu rào cản. Chỉ thêm cảnh báo không giải quyết được giới hạn thời gian vốn không phù hợp; các tiêu chí trên cũng chưa phải kết luận tuân thủ chuẩn.

**Bài 3.** Nhóm chuột/cảm ứng: 9/10 = 90%; nhóm bàn phím: 3/6 = 50%; toàn mẫu: 12/16 = 75%; chênh lệch 40 điểm phần trăm. Nếu gộp cần giúp: 14/16 = 87,5%, làm mờ mức độ tự chủ. Giới hạn thứ nhất: mẫu nhỏ, không có căn cứ suy rộng tỷ lệ ra thị trường. Giới hạn thứ hai: không có dữ liệu trình đọc màn hình, không kết luận nhóm đó dùng tốt hoặc kém. Việc tiếp theo là quan sát lại bước khiến người dùng bàn phím bị chặn hoặc cần giúp, sửa theo bằng chứng rồi thử lại cả ca lỗi và hành trình; không chỉ cố tăng con số tổng.

**Bài 4.** Một phương án đạt gồm:

- Rủi ro xác thực chỉ bằng thoại: PM quản lý phụ thuộc nhà cung cấp, kỹ thuật và bảo mật xác nhận phương án khác có mức bảo đảm phù hợp; chưa có phương án dùng được thì vẫn chặn phát hành luồng liên quan.
- Rủi ro tải tệp chỉ kéo thả: thiết kế và kỹ thuật bổ sung thao tác chọn tệp tương đương, tên và trạng thái rõ; QA kiểm tra bằng bàn phím.
- Rủi ro không rõ đã nhận sau mất mạng: kỹ thuật đối chiếu trạng thái nộp, tránh nộp trùng; thiết kế nội dung làm rõ đang gửi, đã nhận hoặc chưa xác định, không báo thành công khi chưa có bằng chứng.

| Ca kiểm chứng | Điều kiện | Bằng chứng cần ghi |
|---|---|---|
| Xác thực bằng phương án đã được duyệt ngoài thoại | Người tham gia không tiếp nhận cuộc gọi thoại, dùng cách giao tiếp họ lựa chọn | Hoàn thành độc lập với mức bảo đảm phù hợp; không phải nhờ người khác đọc mã hay lộ dữ liệu |
| Tải tệp hợp lệ và sửa tệp sai | Chỉ bàn phím trong tổ hợp trình duyệt được đội chốt | Chọn tệp, biết lỗi và sửa được; không bắt kéo thả hoặc mắc kẹt |
| Nhận/tìm lại biên nhận sau phản hồi mạng gián đoạn | Trình đọc màn hình trên tổ hợp đã chốt, có kiểm soát trạng thái máy chủ | Nhận biết trạng thái, đối chiếu được hồ sơ đã nhận, không nộp trùng; ghi rõ có/không cần người giúp |

Dừng phát hành khi còn chặn một bước cốt lõi hoặc chưa có bằng chứng cho bước đó; chỉ mở khi kiểm thử lại và hồi quy đạt phạm vi đã thống nhất, rủi ro còn lại có chủ sở hữu và phương án dừng triển khai. Tuyển theo nhu cầu tương tác tự nguyện, chỉ lưu kết quả tác vụ cần thiết, giới hạn truy cập/thời gian lưu; không thu chẩn đoán khi chưa có nhu cầu chính đáng. Kế hoạch như vậy kiểm tra cả phụ thuộc ngoài lẫn trạng thái lỗi, thay vì chỉ quét giao diện nội bộ.

</details>

## Câu hỏi tự kiểm tra

1. Một luồng dùng được bằng trình đọc màn hình nhưng cần đi qua hàng chục điều khiển thừa cho biết gì về khả năng tiếp cận và tính dễ sử dụng?
2. Tại sao kết quả kiểm tra tự động không có lỗi không đủ để ký nghiệm thu hành trình?
3. Mức độ nghiêm trọng khác với số người bị ảnh hưởng ở điểm nào khi xếp ưu tiên?
4. Vì sao một người dùng công nghệ hỗ trợ không thể đại diện cho tất cả người có cùng nhu cầu?
5. Khi người điều phối chỉ đúng trường cần sửa, kết quả tác vụ nên được ghi nhận thế nào và vì sao?
6. Nếu đã sửa toàn bộ lỗi đã biết nhưng nhà cung cấp đổi màn hình xác thực, điều gì cần được kiểm tra lại?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Luồng có một số hỗ trợ kỹ thuật nhưng vẫn có vấn đề về hiệu quả và công sức sử dụng. Cần đánh giá thứ tự, điểm vào và thao tác thừa trên nhiệm vụ thực tế; không thể suy ra toàn bộ khả năng tiếp cận đã đạt chỉ từ việc đọc được các điều khiển.
2. Công cụ chỉ kiểm tra được một phần quy tắc và không chứng minh người dùng hiểu nội dung, nhận biết phản hồi hay hoàn thành độc lập. Cần bổ sung đánh giá thủ công, công nghệ hỗ trợ và nghiên cứu nhiệm vụ theo phạm vi.
3. Mức độ mô tả hậu quả với người gặp lỗi; quy mô mô tả phạm vi ảnh hưởng đã biết. Lỗi chặn nhiệm vụ không thành lỗi nhẹ chỉ vì mẫu ít người hoặc dữ liệu chưa ghi nhận người bỏ cuộc.
4. Thiết bị, kỹ năng, chiến lược, tổ hợp nhu cầu và hoàn cảnh của họ khác nhau. Cần tuyển theo rủi ro liên quan và kết hợp bằng chứng; một phiên thành công chỉ chứng minh được điều đã quan sát ở điều kiện đó.
5. Ghi “hoàn thành cần trợ giúp”, không phải độc lập; ghi rõ loại hỗ trợ và điểm can thiệp. Tách biệt như vậy mới phát hiện được thông báo lỗi hoặc đường đi chưa đủ rõ.
6. Kiểm tra hồi quy toàn bước xác thực và các bước trước/sau trong ma trận hỗ trợ, gồm lỗi, thử lại và phản hồi trạng thái. Bằng chứng của phiên bản cũ không tự áp dụng cho cấu hình mới, nên cần cập nhật điều kiện phát hành và làm việc với nhà cung cấp nếu có điểm chặn.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định rõ hành trình cốt lõi, bước bắt đầu/kết thúc và phạm vi nền tảng được hỗ trợ.
- [ ] Ghi các điều kiện tương tác dễ bị loại trừ và bằng chứng/giả định cho từng bước, không chỉ có chân dung “trung bình”.
- [ ] Chốt tiêu chí áp dụng và ma trận kiểm thử cụ thể trước khi dùng kết quả để ra quyết định.
- [ ] Kiểm tra bàn phím hoặc phương thức nhập thay thế: có vị trí tương tác nhận biết được, không có bước chỉ kéo thả hay bẫy điều hướng.
- [ ] Kiểm tra tên, vai trò, trạng thái và thông báo thay đổi quan trọng với công nghệ hỗ trợ trong ma trận.
- [ ] Xác minh thông tin thiết yếu không chỉ dựa vào màu, nội dung vẫn dùng được khi phóng to theo phạm vi kiểm thử, phương tiện truyền thông có cách tiếp nhận phù hợp.
- [ ] Chạy ca lỗi nhập, giới hạn thời gian, hết chỗ, gián đoạn mạng và gửi lặp; người dùng biết trạng thái, sửa được và không mất thông tin hợp lệ vô cớ.
- [ ] Có kết quả đánh giá thủ công và kiểm chứng với người dùng phù hợp, ghi rõ khi có can thiệp thay vì gộp vào hoàn thành độc lập.
- [ ] Không còn rào cản chặn hành trình đã biết trong phần thay đổi; mỗi vấn đề còn mở có mức độ, chủ sở hữu và lịch xem xét.
- [ ] Kiểm tra cả nhà cung cấp và phương án thay thế về nhiệm vụ tương đương, bảo mật, quyền riêng tư và chi phí cho người dùng.
- [ ] Chỉ thu dữ liệu cần thiết với mục đích và quyền truy cập rõ, không suy đoán khuyết tật hoặc để bảng nhóm nhỏ làm lộ cá nhân.
- [ ] Gắn bằng chứng kiểm thử lại/hồi quy với quyết định phát hành, kênh phản hồi tiếp cận được và điều kiện dừng hoặc quay lại bản trước.

## Kết luận

Thiết kế khả năng tiếp cận bắt đầu từ việc hỏi ai có thể không hoàn thành được mục tiêu và vì sao. Công việc của người quản lý sản phẩm là biến câu hỏi đó thành phạm vi nghiên cứu, tiêu chí nghiệm thu, ưu tiên, điều kiện phát hành và bằng chứng sau ra mắt.

Thước đo hữu ích là người dùng có thể hoàn thành nhiệm vụ có giá trị một cách độc lập, hiểu điều đang xảy ra và sửa được sai sót trong các điều kiện đã cam kết hỗ trợ. Số liệu trung bình và danh sách tính năng chỉ có ý nghĩa khi không che khuất những người đang bị chặn khỏi hành trình đó.

## Tài liệu tham khảo

- [W3C WAI — WCAG 2 Overview](https://www.w3.org/WAI/standards-guidelines/wcag/). Tra cứu phạm vi WCAG, các nguyên tắc, cấp độ và tiêu chí thành công để chọn bộ tiêu chí kỹ thuật; không thay bằng checklist nội bộ của ví dụ.
- [W3C WAI — Evaluating Web Accessibility Overview](https://www.w3.org/WAI/test-evaluate/). Tra cứu cách kết hợp công cụ, đánh giá con người và phương pháp báo cáo bằng chứng kiểm chứng khả năng tiếp cận.
- [W3C WAI — Involving Users in Web Projects for Better, Easier Accessibility](https://www.w3.org/WAI/planning/involving-users/). Tra cứu việc đưa người có nhu cầu tiếp cận vào quá trình phát triển và phối hợp nghiên cứu với tiêu chuẩn.
- [W3C WAI — Planning and Policies Overview](https://www.w3.org/WAI/planning/). Tra cứu lập kế hoạch, phân công trách nhiệm và duy trì công việc tiếp cận trong tổ chức, phù hợp vai trò quản lý sản phẩm.
