# Thiết kế trạng thái lỗi, trạng thái rỗng và luồng phục hồi

> **Trọng tâm bài học:** Phân biệt trạng thái lỗi, trạng thái rỗng và kết quả chưa xác nhận để chọn đúng thông điệp, hành động và điểm quay lại công việc. **Nguyên tắc cốt lõi:** Chỉ khẳng định điều hệ thống đã xác minh, bảo toàn công sức trong phạm vi thực sự hỗ trợ và không cho thử lại một thao tác có tác động nghiệp vụ khi chưa kiểm soát được hậu quả trùng.

## Mục tiêu học tập

- Phân loại được trạng thái rỗng lần đầu, không có kết quả, tải thất bại và kết quả thao tác chưa xác nhận từ bằng chứng hệ thống.
- Thiết kế được bảng chuyển trạng thái với điều kiện kích hoạt, dữ liệu cần giữ và kết quả của từng hành động phục hồi.
- Viết được thông điệp lỗi và tiêu chí chấp nhận phản ánh đúng khả năng lưu nháp, kiểm tra trạng thái và chống tác động trùng.
- Xử lý được nhánh lỗi một phần, hết phiên hoặc tra cứu chưa có kết quả mà không xóa dữ liệu đúng hay khẳng định quá mức.
- Tính toán được chỉ số hoàn tất sau gián đoạn và chỉ số bảo vệ, đồng thời kiểm tra luồng bằng bàn phím và công nghệ hỗ trợ.

Một luồng sản phẩm không kết thúc ở màn hình thành công. Người dùng còn có thể gặp danh sách chưa có dữ liệu, kết quả tìm kiếm bằng không, quyền truy cập bị thu hồi, kết nối gián đoạn hoặc một thao tác chưa rõ đã thành công hay chưa. Nếu chỉ thiết kế đường đi thuận lợi, nhóm sản phẩm đã để những quyết định quan trọng nhất cho lúc triển khai hoặc lúc xảy ra sự cố.

Trong quản lý sản phẩm, thiết kế các trạng thái này là xác định **người dùng đang ở tình huống nào, điều gì còn được bảo toàn và con đường an toàn nhất để tiếp tục đạt mục tiêu**. Một thông báo lịch sự nhưng không giúp người dùng biết nên làm gì vẫn là một giải pháp chưa hoàn chỉnh.

## 1. Vì sao đây là quyết định sản phẩm, không chỉ là câu chữ giao diện?

Giả sử một sản phẩm giúp chủ cửa hàng quản lý đơn mua hàng. Chủ cửa hàng đã nhập mười mặt hàng và bấm gửi đơn cho nhà cung cấp. Màn hình hiện “Đã xảy ra lỗi. Vui lòng thử lại”. Có ít nhất ba khả năng:

- Yêu cầu chưa rời thiết bị: có thể gửi lại nếu vẫn giữ đủ dữ liệu.
- Hệ thống đã tạo đơn nhưng phản hồi không tới người dùng: gửi lại như một đơn mới có thể tạo đơn trùng.
- Đơn được tạo nhưng việc gửi thông báo cho nhà cung cấp thất bại: cần xử lý phần gửi thông báo, không tạo lại toàn bộ đơn.

Ba tình huống có thể trông giống nhau trên giao diện nhưng cần ba cách phục hồi khác nhau. Product Manager cần làm rõ hậu quả kinh doanh và nhu cầu của người dùng trước khi chọn thông điệp hoặc nút hành động.

Thiết kế tốt giúp:

- Bảo vệ công sức đã nhập, dữ liệu và các giao dịch đã phát sinh.
- Giảm thao tác lặp, yêu cầu hỗ trợ và tình trạng người dùng bỏ cuộc.
- Tránh biến sự cố kỹ thuật thành sai lệch nghiệp vụ như đơn trùng hoặc cập nhật nhầm.
- Giúp người dùng phân biệt “chưa có gì”, “chưa tải được” và “không được phép xem”.
- Tạo dữ liệu để nhóm biết cần sửa nguyên nhân nào, thay vì chỉ tối ưu tỷ lệ bấm nút thử lại.

Đây cũng là một phần của định vị sản phẩm. Một công cụ dành cho công việc quan trọng phải chứng minh được sự đáng tin cậy khi có trục trặc, không chỉ khi chạy thuận lợi.

## 2. Phân loại đúng trước khi thiết kế

### 2.1. Trạng thái rỗng không đồng nghĩa với lỗi

Trạng thái rỗng xuất hiện khi hệ thống đã có đủ căn cứ để nói rằng **không có dữ liệu phù hợp với ngữ cảnh hiện tại**. Nó có thể hoàn toàn bình thường.

| Tình huống | Ý nghĩa với người dùng | Hướng thiết kế phù hợp |
|---|---|---|
| Chưa tạo dữ liệu lần nào | Chưa biết bắt đầu từ đâu | Giải thích giá trị và hướng dẫn tạo mục đầu tiên |
| Không có kết quả tìm kiếm | Truy vấn hiện tại không khớp | Cho sửa từ khóa, xem gợi ý có liên quan |
| Bộ lọc loại hết kết quả | Dữ liệu có thể vẫn tồn tại ngoài bộ lọc | Hiện bộ lọc đang áp dụng, cho đặt lại |
| Đã xử lý hết công việc | Không còn việc cần làm | Xác nhận hoàn tất, không tạo cảm giác sự cố |
| Người dùng đã xóa mục cuối cùng | Danh sách trở về rỗng | Xác nhận kết quả xóa; cung cấp hoàn tác nếu thực sự hỗ trợ |

Ví dụ, “Bạn chưa có đơn mua hàng” thích hợp cho một cửa hàng mới. Với người đã có nhiều đơn nhưng đang lọc theo một ngày không có giao dịch, câu đúng phải là “Không có đơn trong khoảng ngày đã chọn”. Nhầm hai trường hợp sẽ khiến người dùng nghi ngờ dữ liệu bị mất.

### 2.2. Những trạng thái không nên gộp vào “rỗng”

| Trạng thái | Điều hệ thống thực sự biết | Điều không được ngụ ý |
|---|---|---|
| Đang tải | Chưa có kết quả cuối cùng | Danh sách không có dữ liệu |
| Tải thất bại | Không lấy được dữ liệu cần thiết | Dữ liệu đã bị xóa hoặc chưa từng tồn tại |
| Có dữ liệu lưu trước đó | Có bản dữ liệu từ một thời điểm trước | Dữ liệu chắc chắn mới nhất |
| Thiếu quyền truy cập | Người dùng hiện không được xem hoặc thao tác | Tài nguyên không tồn tại, trừ khi cần che giấu sự tồn tại vì bảo mật |
| Đang đồng bộ | Thay đổi chưa được xác nhận ở nơi có thẩm quyền | Thay đổi đã hoàn tất trên mọi thiết bị |
| Chưa rõ kết quả thao tác | Chưa xác minh được thao tác thành công hay thất bại | Có thể an toàn tạo lại thao tác mới ngay lập tức |

Không nên hiện danh sách rỗng thoáng qua giữa lúc bắt đầu tải và khi có dữ liệu. Người dùng không cần chứng kiến một kết luận sai chỉ vì ứng dụng chưa xử lý xong.

### 2.3. Phân biệt các nhóm lỗi theo cách phục hồi

Phân loại theo nguyên nhân kỹ thuật có ích cho kỹ sư. Khi thiết kế sản phẩm, cần thêm phân loại theo **quyền chủ động của người dùng**:

1. **Người dùng có thể sửa ngay:** thiếu trường bắt buộc, nhập sai định dạng, chọn số lượng vượt giới hạn đang biết.
2. **Có thể thử lại có điều kiện:** kết nối gián đoạn khi đọc dữ liệu, dịch vụ tạm thời chưa sẵn sàng.
3. **Cần thay đổi điều kiện:** đăng nhập lại, chọn tệp khác, xin quyền từ quản trị viên.
4. **Cần xử lý xung đột:** dữ liệu đã thay đổi ở nơi khác, tài nguyên không còn ở trạng thái cho phép thao tác.
5. **Cần xác minh kết quả trước:** đã gửi một thao tác có tác động nghiệp vụ nhưng chưa nhận được xác nhận.
6. **Không thể tự khắc phục trong sản phẩm:** tài khoản bị hạn chế, quy trình cần hỗ trợ hoặc một chức năng đang ngừng phục vụ.

Một lỗi có thể chuyển nhóm theo ngữ cảnh. Hết phiên đăng nhập khi chỉ xem danh sách khác với hết phiên khi đang có một bản nháp dài cần giữ lại.

## 3. Bắt đầu từ mục tiêu, tổn thất và mức độ không chắc chắn

Trước mỗi trạng thái, nhóm sản phẩm nên trả lời sáu câu hỏi:

1. **Người dùng đang cố hoàn thành việc gì?** “Gửi đơn cho nhà cung cấp” cụ thể hơn “bấm nút gửi”.
2. **Điều gì đã xảy ra chắc chắn?** Đã lưu nháp, chưa gửi, đã tạo đơn hay chưa đủ thông tin để biết?
3. **Điều gì có nguy cơ mất?** Dữ liệu nhập, thời gian, tiền, cơ hội hoặc niềm tin?
4. **Người dùng còn tự làm được gì?** Sửa dữ liệu, kiểm tra trạng thái, đổi lựa chọn, chờ, quay lại hay liên hệ hỗ trợ?
5. **Hệ thống có thể tự làm phần nào?** Giữ nháp, kiểm tra lại trạng thái, khôi phục khi có mạng, cung cấp chế độ chỉ đọc?
6. **Khi nào tình huống được xem là đã phục hồi?** Phải gắn với kết quả công việc, không chỉ với việc đóng thông báo.

Mức độ nghiêm trọng không chỉ phụ thuộc việc lỗi có chặn toàn màn hình hay không. Có thể cân nhắc kết hợp:

- **Phạm vi ảnh hưởng:** một trường, một thao tác, một khu vực hay toàn bộ công việc.
- **Hậu quả:** bất tiện nhỏ, mất công nhập, sai dữ liệu, phát sinh nghĩa vụ với bên khác.
- **Khả năng đảo ngược:** sửa được ngay, cần hỗ trợ hoặc không thể hoàn tác hoàn toàn.
- **Độ chắc chắn của kết quả:** đã biết thất bại hay chưa biết thao tác đã được thực hiện chưa.
- **Tính cấp thiết:** có thể làm sau hay đang ngăn một công việc cần hoàn thành ngay.

Không dùng mức độ hiển thị lớn để bù cho việc chưa hiểu hậu quả. Ngược lại, một thông báo nhỏ không làm cho thao tác nguy hiểm trở nên ít rủi ro hơn.

## 4. Thiết kế trạng thái rỗng theo công việc tiếp theo

Một trạng thái rỗng hữu ích thường có ba thành phần: **ngữ cảnh đúng, ý nghĩa rõ và bước tiếp theo phù hợp**. Hình minh họa là tùy chọn; nó không thay thế được ba thành phần này.

### 4.1. Rỗng ở lần sử dụng đầu tiên

Người dùng cần hiểu khu vực này để làm gì và bắt đầu bằng bước nhỏ nào.

> **Chưa có đơn mua hàng**  
> Tạo đơn để lưu các mặt hàng cần nhập và theo dõi việc gửi cho nhà cung cấp.  
> **Tạo đơn đầu tiên**

Nếu sản phẩm hỗ trợ nhập dữ liệu hàng loạt, có thể cung cấp hành động phụ “Nhập từ tệp”. Không nên đưa quá nhiều nút ngang hàng khiến người mới phải tự quyết định cả quy trình.

Dữ liệu mẫu, nếu có, phải được gắn nhãn rõ và không bị tính như dữ liệu thật. Tránh dùng dữ liệu mẫu trong khu vực mà người dùng có thể vô tình gửi ra ngoài hoặc đưa vào báo cáo nghiệp vụ.

### 4.2. Rỗng do tìm kiếm và bộ lọc

Người dùng thường muốn tiếp tục tìm, không muốn được hướng dẫn lại từ đầu.

> **Không có đơn phù hợp với bộ lọc này**  
> Đang lọc: trạng thái “Chờ duyệt”, từ ngày 10 đến ngày 12 tháng 4.  
> **Đặt lại bộ lọc** · Sửa khoảng ngày

Các ngày trên chỉ minh họa ngữ cảnh hiển thị, không phải dữ kiện của một tình huống thực tế. Trong sản phẩm, thông điệp phải lấy đúng bộ lọc đang áp dụng.

Khi đặt lại bộ lọc, cần làm rõ phạm vi: chỉ bỏ bộ lọc trên màn hình này hay cả từ khóa tìm kiếm. Không xóa âm thầm một truy vấn người dùng vừa dành công sức tạo.

### 4.3. Rỗng vì đã hoàn tất

“Không có yêu cầu cần duyệt” có thể là một thành công. Hãy xác nhận trạng thái thay vì thúc người dùng tạo thêm công việc không cần thiết.

> **Bạn đã xử lý hết yêu cầu đang chờ**  
> Yêu cầu mới sẽ xuất hiện tại đây.  
> Xem lịch sử duyệt

Không phải trạng thái rỗng nào cũng cần một nút hành động chính. Ép người dùng bấm một nút chỉ để màn hình trông “đầy đủ” có thể làm lệch mục tiêu sản phẩm.

### 4.4. Chưa có dữ liệu từ một quy trình khác

Ví dụ báo cáo chỉ có dữ liệu sau khi cửa hàng ghi nhận giao dịch đầu tiên. Cần nói rõ điều kiện tạo dữ liệu, tránh để người dùng chờ vô thời hạn.

Nếu báo cáo đang được chuẩn bị, đó là trạng thái xử lý, không phải rỗng. Chỉ hứa thời gian hoàn tất khi hệ thống có căn cứ để cung cấp; nếu không, nói rõ đang xử lý và cách kiểm tra lại hoặc nhận thông báo nếu tính năng đó tồn tại.

## 5. Viết thông báo lỗi để hỗ trợ quyết định

Thông báo nên trả lời lần lượt:

- **Vấn đề gì đang cản trở công việc?**
- **Kết quả và dữ liệu hiện ở tình trạng nào?**
- **Người dùng nên làm gì tiếp theo?**

Không phải thông báo nào cũng cần đủ ba câu. Lỗi của một trường biểu mẫu có thể chỉ cần “Nhập số lượng lớn hơn 0” đặt cạnh đúng trường. Một thao tác chưa rõ kết quả cần giải thích nhiều hơn.

| Cách viết chưa đủ | Vấn đề | Cách viết phù hợp hơn với tình huống đã xác minh |
|---|---|---|
| “Có lỗi xảy ra” | Không giúp quyết định | “Chưa tải được danh sách đơn. Thử tải lại hoặc xem dữ liệu đã lưu.” |
| “Dữ liệu không hợp lệ” | Không chỉ ra chỗ sửa | “Ngày giao hàng cần bằng hoặc sau ngày đặt hàng.” |
| “Hãy thử lại” sau khi gửi đơn bị hết thời gian chờ | Có thể tạo thao tác trùng | “Chưa xác nhận được kết quả gửi đơn. Kiểm tra trạng thái trước khi gửi lại.” |
| “Bạn thao tác sai” | Đổ lỗi, không hướng dẫn | “Đơn đã được duyệt nên không thể sửa trực tiếp. Tạo yêu cầu điều chỉnh để tiếp tục.” |
| “Đã lưu an toàn” khi chưa kiểm tra khả năng giữ nháp | Hứa vượt khả năng thực tế | Chỉ thông báo đã lưu sau khi có xác nhận tương ứng; nếu chỉ giữ trên thiết bị thì nói rõ phạm vi đó |

Các thông điệp trong bảng là mẫu có điều kiện. Chỉ dùng “xem dữ liệu đã lưu”, “đã được duyệt” hay “tạo yêu cầu điều chỉnh” nếu sản phẩm thực sự có trạng thái và chức năng tương ứng.

### Những nguyên tắc quan trọng

- Nói bằng ngôn ngữ công việc của người dùng; mã kỹ thuật có thể đặt ở phần chi tiết hỗ trợ.
- Không suy đoán nguyên nhân. Nếu chỉ biết chưa tải được, không khẳng định máy người dùng mất mạng.
- Không dùng lời xin lỗi để thay cho hướng xử lý.
- Nút phải diễn đạt hành động thật: “Tải lại danh sách”, “Sửa số lượng”, “Kiểm tra trạng thái”, thay vì mọi nơi đều là “OK”.
- Không công bố dấu vết hệ thống, thông tin tài khoản khác, dữ liệu riêng tư hoặc nội dung nội bộ trong thông báo.
- Không hứa tự khôi phục, tự gửi thông báo hoặc hoàn tác nếu chưa có cơ chế thực hiện và giới hạn rõ ràng.

## 6. Chọn cách hiển thị theo phạm vi ảnh hưởng

| Cách hiển thị | Khi phù hợp | Điều cần tránh |
|---|---|---|
| Thông báo tại trường nhập | Lỗi gắn với một dữ liệu có thể sửa | Chỉ đổi màu viền mà không có nội dung hướng dẫn |
| Thông báo trong một khu vực | Một phần trang không tải được | Che toàn bộ trang khi phần còn lại vẫn dùng được |
| Dải thông báo duy trì trên màn hình | Mất kết nối, dữ liệu cũ, một hạn chế đang tồn tại | Tự biến mất trong khi điều kiện lỗi chưa hết |
| Thông báo ngắn, không chặn | Xác nhận một kết quả ít rủi ro, có thể kiểm tra lại | Dùng làm nơi duy nhất báo lỗi làm mất dữ liệu |
| Hộp thoại cần quyết định | Phải chọn giữa các hướng có hệ quả rõ | Chặn người dùng vì một lỗi họ không thể hành động |
| Trạng thái toàn trang | Không có phần nội dung hữu ích nào có thể cung cấp | Dùng mặc định cho mọi lỗi nhỏ |

Một trang tổng quan có thể tải được danh sách đơn nhưng không tải được biểu đồ. Thiết kế phù hợp là giữ danh sách hoạt động và cho tải lại biểu đồ ở đúng khu vực, không biến cả trang thành màn hình lỗi.

Lỗi xảy ra ngoài vùng nhìn thấy cần được đưa tới sự chú ý của người dùng bằng cơ chế phù hợp. Với biểu mẫu dài, có thể cần tóm tắt lỗi và đường dẫn tới trường cần sửa. Khi người dùng sửa một trường, không xóa các giá trị còn đúng hoặc đưa họ về đầu quy trình một cách không cần thiết.

## 7. Luồng phục hồi là một chuỗi trạng thái, không phải một nút

Một luồng phục hồi đầy đủ gồm: **phát hiện → thông báo → hành động → xác minh → tiếp tục công việc**. Nếu hành động phục hồi lại thất bại, phải biết trạng thái tiếp theo là gì.

### 7.1. Định nghĩa điểm quay lại

Sau khi đăng nhập lại, người dùng có quay về đúng bản nháp hay bị đưa về trang chủ? Sau khi có kết nối, dữ liệu có tự cập nhật hay cần tải lại? Sau khi xin quyền, người dùng có biết quyền đã được cấp chưa?

Điểm quay lại nên càng gần công việc đang dang dở càng tốt, nhưng chỉ khôi phục những phần còn hợp lệ. Một đơn đã thay đổi ở máy khác cần được kiểm tra lại, không âm thầm ghi đè bằng bản cũ.

### 7.2. Bảo toàn công sức trước khi yêu cầu thao tác thêm

Đặc tả cần nói rõ:

- Dữ liệu nào được giữ: trường nhập, tệp đính kèm, lựa chọn, bộ lọc, vị trí cuộn.
- Giữ ở đâu và trong phạm vi nào: trong phiên hiện tại, trên thiết bị hay trong tài khoản.
- Khi nào dữ liệu có thể mất: đóng tab, đổi thiết bị, hết thời hạn lưu, đăng xuất.
- Có ràng buộc bảo mật nào khiến không được giữ một số thông tin.
- Người dùng được báo thế nào nếu không thể bảo toàn dữ liệu.

Không cần biến giao diện thành một trang mô tả kỹ thuật. Nhưng thông tin ảnh hưởng tới quyết định rời màn hình phải xuất hiện đúng lúc.

### 7.3. Phân biệt “thử lại” và “kiểm tra kết quả”

Với thao tác đọc như tải danh sách, thử lại thường không tạo thêm đối tượng nghiệp vụ. Với thao tác tạo đơn, chuyển quyền hoặc gửi yêu cầu cho bên khác, nhóm phải xác định cơ chế tránh tác động lặp trước khi đưa nút thử lại vào thiết kế.

Khả năng nhận lại cùng một yêu cầu mà không tạo thêm tác động trùng thường được gọi là **tính lũy đẳng**. PM không cần chỉ định chi tiết triển khai, nhưng phải yêu cầu kết quả nghiệp vụ: “Gửi lại cùng một yêu cầu chưa xác nhận không được tạo đơn thứ hai”. Kỹ sư sẽ làm rõ hệ thống hỗ trợ kết quả đó thế nào và giới hạn ở đâu.

Việc vô hiệu hóa nút sau một lần bấm chỉ là một lớp bảo vệ giao diện. Nó không tự giải quyết việc người dùng tải lại trang, đổi thiết bị hoặc một yêu cầu được gửi lại ở tầng khác.

### 7.4. Không lặp vô hạn

Một nút thử lại không nên đưa người dùng vào cùng một ngõ cụt không có thông tin mới. Cần xác định:

- Điều kiện nào cho phép thử lại.
- Khi nào hệ thống tự kiểm tra hoặc tự thử lại, khi nào cần người dùng chủ động.
- Cách thể hiện đang xử lý để hạn chế thao tác chồng chéo.
- Điểm chuyển sang phương án khác: lưu nháp, xem dữ liệu cũ, đổi lựa chọn hoặc hỗ trợ.
- Cách dừng một quá trình chờ nếu có thể dừng và hậu quả của việc dừng.

Không coi “đóng màn hình” là “hủy giao dịch”. Nếu yêu cầu đã được gửi và vẫn có thể hoàn tất, thông tin này phải được phản ánh trong luồng.

### 7.5. Sơ đồ chuyển trạng thái có xác minh

```mermaid
flowchart TD
    A["Bản nháp hợp lệ"] -->|Gửi yêu cầu đã nhận diện| B["Đang gửi"]
    B -->|Xác nhận thành công| C["Đã gửi và có mã đơn"]
    B -->|Xác nhận từ chối dữ liệu| D["Cần sửa dữ liệu"]
    D -->|Sửa xong và được phép gửi| A
    B -->|Chưa có kết quả cuối cùng| E["Chưa xác nhận"]
    E -->|Người dùng kiểm tra| F["Tra cứu nguồn có thẩm quyền"]
    F -->|Đã gửi| C
    F -->|Thất bại cuối cùng và được phép thử lại| G["Gửi lại cùng ý định theo quy tắc chống trùng"]
    G --> B
    F -->|Đang xử lý hoặc chưa thấy yêu cầu| H["Giữ trạng thái chờ xác minh"]
    H -->|Đủ điều kiện kiểm tra tiếp| F
    F -->|Tra cứu lỗi| I["Giữ ngữ cảnh và phương án hỗ trợ"]
    I -->|Tra cứu hoạt động trở lại và người dùng kiểm tra| F
```

Sơ đồ có các nhánh kết quả khác nhau, không phải một chuỗi nút “thử lại”. Mũi tên kiểm tra tiếp chỉ được thực hiện theo điều kiện hoặc thao tác đã đặc tả, không có nghĩa tự động lặp vô hạn. Nút “Gửi lại” đòi hỏi cả bằng chứng thất bại cuối cùng lẫn cơ chế chống trùng; chỉ thời gian chờ hết hạn là chưa đủ.

## 8. Sản phẩm mẫu: gửi đơn mua hàng chưa rõ kết quả

Đây là ví dụ giả định để minh họa thiết kế giải pháp. Sản phẩm cho phép lưu nháp và gửi đơn mua hàng. Mỗi lần gửi có một định danh yêu cầu để đối chiếu. Máy chủ là nơi xác nhận cuối cùng rằng đơn đã được gửi. Nhóm kỹ thuật đã xác nhận có thể tra cứu trạng thái yêu cầu và xử lý gửi lại cùng yêu cầu mà không tạo thêm đơn trùng.

**Dữ kiện đầu vào của lượt minh họa:** chủ cửa hàng có bản nháp `NHAP-041` gồm 10 mặt hàng; hệ thống đã xác nhận bản nháp được lưu trong tài khoản. Ý định gửi được nhận diện bởi `YC-041`. Hệ thống trả được trạng thái xử lý và mã đơn tương ứng cho người dùng đang có quyền; việc gửi lại cùng ý định theo quy tắc đã thống nhất không tạo đơn thứ hai. Các mã này chỉ phục vụ ví dụ, không phải dữ liệu khách hàng thật.

### 8.1. Mục tiêu và các bất biến

**Mục tiêu người dùng:** gửi đúng một đơn gồm các mặt hàng đã chọn và biết chắc đơn đang ở tình trạng nào.

**Các điều luôn phải giữ đúng:**

- Một ý định gửi đơn không được biến thành nhiều đơn do thử lại.
- Không báo “Đã gửi” khi chưa có xác nhận phù hợp từ hệ thống.
- Không báo “Gửi thất bại” chỉ vì phản hồi đến chậm.
- Bản nháp được giữ theo phạm vi đã cam kết cho tới khi có kết quả rõ ràng.
- Không cho sửa rồi gửi như một yêu cầu mới trong khi yêu cầu cũ chưa được làm rõ, trừ khi có quy trình quản lý rủi ro trùng tương ứng.

### 8.2. Bảng chuyển trạng thái

| Trạng thái hiện tại | Sự kiện hoặc bằng chứng | Trạng thái tiếp theo | Người dùng thấy và làm được gì |
|---|---|---|---|
| Bản nháp hợp lệ | Bấm “Gửi đơn” | Đang gửi | Thấy tiến trình; không tạo thêm lần gửi từ nút này |
| Đang gửi | Nhận xác nhận thành công | Đã gửi | Thấy mã đơn và có thể mở chi tiết |
| Đang gửi | Hệ thống xác nhận từ chối vì dữ liệu không hợp lệ | Cần sửa | Biết trường cần sửa; giữ các dữ liệu còn đúng |
| Đang gửi | Không nhận được kết quả cuối cùng | Chưa xác nhận | Thấy thông điệp trung thực; có hành động “Kiểm tra trạng thái” |
| Chưa xác nhận | Tra cứu xác nhận đã gửi | Đã gửi | Mở đúng đơn đã tạo, không tạo đơn khác |
| Chưa xác nhận | Tra cứu xác nhận yêu cầu đã thất bại và không còn khả năng được xử lý | Có thể gửi lại | Được gửi lại theo cơ chế chống trùng đã thống nhất |
| Chưa xác nhận | Tra cứu chỉ cho biết “chưa thấy yêu cầu” hoặc vẫn đang xử lý | Tiếp tục chờ xác minh | Không suy ra thất bại; giữ định danh yêu cầu và cách kiểm tra tiếp |
| Chưa xác nhận | Không thể tra cứu | Chưa xác nhận | Giữ đường quay lại; cung cấp hỗ trợ theo điều kiện đã định |

“Không tìm thấy” trong một lần tra cứu không tự động chứng minh yêu cầu chưa từng được thực hiện. Nhóm phải thống nhất nguồn dữ liệu nào đủ thẩm quyền và bằng chứng nào cho phép chuyển sang gửi lại an toàn.

### 8.3. Thông điệp tương ứng

```text
Chưa xác nhận được kết quả gửi đơn

Yêu cầu có thể vẫn đang được xử lý. Bản nháp này đã được lưu
trong tài khoản của bạn. Kiểm tra trạng thái trước khi gửi lại.

Hành động chính: Kiểm tra trạng thái
Hành động phụ: Về danh sách đơn
```

Câu “đã được lưu trong tài khoản” chỉ xuất hiện sau khi hệ thống xác nhận điều đó. Nếu chỉ giữ được trên thiết bị, phải dùng thông điệp phản ánh đúng giới hạn.

Nếu người dùng về danh sách, cần có một mục thể hiện yêu cầu chưa xác nhận và cho mở lại. Nếu không, họ sẽ mất ngữ cảnh và có thể tạo một đơn mới vì tưởng đơn cũ đã biến mất.

### 8.4. Khi yêu cầu hỗ trợ là phương án cuối

Không nên chỉ đặt nút “Liên hệ hỗ trợ” rồi coi như đã có luồng phục hồi. Cần làm rõ:

- Khi nào người dùng nên dùng phương án này.
- Kênh hỗ trợ thực sự đang hoạt động và có phục vụ tình huống đó không.
- Mã tham chiếu nào giúp tra cứu mà không lộ dữ liệu nhạy cảm.
- Người dùng có thể tiếp tục công việc khác trong lúc chờ không.
- Làm sao biết yêu cầu đã được giải quyết và quay lại đúng công việc.

Nếu cần gửi nhật ký hoặc dữ liệu cho bộ phận hỗ trợ, phải có phạm vi thông tin và cơ chế bảo vệ phù hợp. Không mặc định yêu cầu người dùng chụp toàn bộ màn hình chứa thông tin khách hàng.

### 8.5. Sản phẩm đầu ra: luồng hoàn chỉnh và tiêu chí nghiệm thu

Đầu ra để nhóm thiết kế, kỹ thuật và kiểm thử sử dụng gồm bảng chuyển trạng thái ở mục 8.2, thông điệp ở mục 8.3 và bản đặc tả hành vi sau:

| Bước của lượt minh họa | Bằng chứng và quyết định | Hành vi cần triển khai và kiểm chứng |
|---|---|---|
| Chuẩn bị gửi | Bản nháp `NHAP-041` hợp lệ và đã lưu; gắn `YC-041` | Hiện nút “Gửi đơn”; giữ định danh để đối chiếu qua lần mở lại |
| Gửi | Người dùng xác nhận gửi `YC-041` | Hiện “Đang gửi”; ngăn tạo thêm lần gửi từ cùng nút trong khi đang xử lý |
| Mất phản hồi | Chưa nhận được kết quả cuối cùng | Chuyển sang “Chưa xác nhận”, giữ 10 mặt hàng; không thông báo thất bại hoặc tạo yêu cầu mới |
| Rời màn hình rồi quay lại | Yêu cầu vẫn chưa xác nhận | Danh sách có mục đang chờ của `YC-041`; mở lại đúng luồng và cho “Kiểm tra trạng thái” |
| Kiểm tra | Nguồn có thẩm quyền trả `YC-041` đã tạo đơn `DH-082` | Hiện “Đã gửi” kèm `DH-082`; hành động “Mở đơn” đưa tới chính đơn này |
| Kết thúc | Người dùng mở `DH-082` có đủ 10 mặt hàng | Đánh dấu hoàn tất cùng công việc; không tạo thêm đơn từ bản nháp đã gửi |

**Tiêu chí chấp nhận dùng cho sản phẩm mẫu:**

1. **Given** `YC-041` đang gửi, **When** phản hồi hết thời gian chờ, **Then** hiển thị “Chưa xác nhận”, giữ dữ liệu và không bật hành động tạo yêu cầu mới từ bản nháp này.
2. **Given** yêu cầu đang chưa xác nhận, **When** người dùng về danh sách rồi mở lại, **Then** vẫn truy cập đúng `YC-041` và thấy hành động kiểm tra, không phải một bản nháp trắng.
3. **Given** người dùng có quyền kiểm tra `YC-041`, **When** máy chủ xác nhận đơn `DH-082`, **Then** hiện mã đơn đó và mở đúng đơn, kể cả phản hồi gửi ban đầu tới muộn.
4. **Given** tra cứu báo “chưa thấy yêu cầu”, **When** chưa có bằng chứng thất bại cuối cùng, **Then** giữ “Chưa xác nhận”, không đổi thành “Có thể gửi lại”.
5. **Given** có xác nhận thất bại cuối cùng và điều kiện chống trùng còn hiệu lực, **When** người dùng gửi lại cùng ý định theo quy tắc đã thống nhất, **Then** tối đa một đơn nghiệp vụ được tạo; mọi kết quả được đối chiếu về cùng ý định.
6. **Given** người dùng đã mất quyền xem đơn, **When** mở mục đang chờ, **Then** không lộ nội dung đơn hoặc chi tiết tra cứu; thông báo hạn chế quyền và hướng xử lý phù hợp thay cho màn hình rỗng sai nghĩa.

### 8.6. Vì sao chọn thiết kế này và nhánh ngoại lệ

- **Tách “chưa xác nhận” khỏi “thất bại”:** giao diện phản ánh mức độ chắc chắn thực tế, tránh thúc người dùng tạo đơn trùng khi phản hồi bị mất.
- **Giữ cùng định danh ý định qua các màn hình:** việc về danh sách, mở lại hoặc nhận phản hồi muộn vẫn nối về cùng công việc. Chặn nút trên một màn hình không thay thế được quy tắc nghiệp vụ này.
- **Chỉ hứa nơi lưu đã được xác nhận:** câu “đã lưu trong tài khoản” phù hợp với dữ kiện của ca này; sản phẩm chỉ lưu trong phiên phải dùng lời khác và cảnh báo nguy cơ mất nội dung trước khi rời đi.
- **Xác minh kết quả trước khi đo hoàn tất:** việc bấm kiểm tra chỉ là một hành động trung gian. Chỉ kết quả đơn đã gửi đúng mới được tính là hoàn tất cùng công việc.

**Nhánh ngoại lệ:** nếu lần kiểm tra đầu chỉ trả “chưa thấy `YC-041`”, giữ trạng thái chưa xác nhận và cho kiểm tra tiếp khi có điều kiện phù hợp. Nếu lần sau tra cứu lại lỗi, không xóa bản nháp và không suy ra thất bại; giữ đường về danh sách và phương án hỗ trợ đã được xác nhận hoạt động. Nếu hệ thống chưa bảo đảm chống trùng hoặc chưa định nghĩa được hiệu lực của định danh, nhánh gửi lại phải bị chặn cho đến khi nhóm có quy tắc an toàn, không che giới hạn bằng một thông điệp trấn an.

## 9. Các trường hợp biên cần đưa vào thiết kế

### Dữ liệu cũ nhưng vẫn hữu ích

Khi không tải được dữ liệu mới, bản lưu trước đó có thể giúp người dùng tra cứu. Cần hiển thị thời điểm cập nhật gần nhất có thật và phân biệt dữ liệu cũ với dữ liệu hiện thời. Với thao tác phụ thuộc độ chính xác tức thời, có thể phải yêu cầu xác minh lại hoặc giới hạn thao tác thay vì cho phép làm như bình thường.

### Lỗi một phần

Nếu nhập 20 mục và chỉ 3 mục lỗi, người dùng cần biết mục nào đã thành công, mục nào chưa, và việc gửi lại có tác động tới 17 mục còn lại không. Không thiết kế một nút “Thử lại tất cả” nếu chưa rõ cơ chế tránh xử lý lặp.

### Hết phiên và mất quyền

Đăng nhập lại không đồng nghĩa quyền cũ sẽ được khôi phục. Sau khi xác thực, vẫn cần kiểm tra quyền hiện tại. Việc giữ bản nháp cũng không cho phép tiếp tục hiển thị dữ liệu mà người dùng đã mất quyền truy cập.

### Xung đột dữ liệu

Nếu người khác đã sửa cùng bản ghi, cần cho biết phần nào thay đổi và hướng xử lý được hỗ trợ: tải bản mới, so sánh, giữ bản nháp riêng hoặc hợp nhất theo quy tắc. Không gọi việc ghi đè âm thầm là “phục hồi”.

### Xóa và hoàn tác

Nút “Hoàn tác” cần có thời hạn, phạm vi và kết quả thực tế. Một thao tác xóa có thể được khôi phục trong sản phẩm nhưng không thu hồi được thông báo đã gửi cho bên ngoài. Phải phân biệt hoàn tác dữ liệu nội bộ với đảo ngược mọi hệ quả.

### Người dùng rời đi rồi quay lại

Trạng thái phục hồi không chỉ tồn tại trên màn hình lỗi. Thiết kế phải tính tới mở lại ứng dụng, đổi thiết bị, hết phiên và tiếp tục từ một liên kết. Với trạng thái quan trọng, cần có nơi tra cứu bền vững, không chỉ một thông báo thoáng qua.

## 10. Khả năng tiếp cận và tính bao hàm

Một luồng phục hồi không hoàn chỉnh nếu chỉ người dùng nhìn rõ màn hình, dùng chuột và phản ứng nhanh mới thực hiện được.

- Kết hợp nội dung bằng chữ với màu sắc hoặc biểu tượng; không dùng mỗi màu đỏ để báo lỗi.
- Liên kết thông báo với trường hoặc khu vực gây lỗi để công nghệ hỗ trợ có thể nhận biết.
- Có cách điều hướng tới lỗi và quay lại công việc bằng bàn phím; không tạo vòng lặp lấy mất tiêu điểm.
- Thông báo thay đổi trạng thái theo cách phù hợp với trình đọc màn hình, tránh vừa không báo vừa thông báo lặp liên tục.
- Giữ lỗi quan trọng đủ lâu để người dùng đọc và xử lý; không để biến mất trước khi họ hiểu vấn đề.
- Dùng nhãn nút cụ thể và ngôn ngữ dễ hiểu, tránh yêu cầu người dùng ghi nhớ mã lỗi dài.
- Xem xét bản dịch, chuỗi dài và định dạng ngày, số trong ví dụ lỗi. Định dạng nhập phải phù hợp với hướng dẫn đang hiển thị.
- Nếu hành động có thời hạn, giải thích giới hạn và cung cấp cơ chế gia hạn khi nghiệp vụ cho phép.

Các hành vi này cần được kiểm tra trên bản tương tác với thiết bị và công nghệ hỗ trợ phù hợp, không chỉ đánh giá qua ảnh màn hình.

## 11. Chuyển thiết kế thành đặc tả có thể triển khai

Thay vì ghi một yêu cầu chung “xử lý lỗi thân thiện”, hãy tạo một hồ sơ trạng thái ngắn cho từng tình huống quan trọng.

```text
Tên trạng thái:
Mục tiêu người dùng bị gián đoạn:
Điều kiện kích hoạt và nguồn xác nhận:
Điều đã biết / điều chưa biết:
Phạm vi ảnh hưởng:
Dữ liệu và ngữ cảnh cần giữ:
Thông điệp và vị trí hiển thị:
Hành động chính / hành động phụ:
Điều kiện cho phép thử lại:
Trạng thái sau mỗi hành động:
Điểm quay lại công việc:
Phương án khi phục hồi tiếp tục thất bại:
Yêu cầu tiếp cận, quyền riêng tư và hỗ trợ:
Sự kiện và chỉ số cần theo dõi:
```

PM chịu trách nhiệm làm rõ giá trị, hậu quả và quy tắc nghiệp vụ. Thiết kế làm rõ nội dung, phân cấp và tương tác. Kỹ thuật xác nhận điều kiện hệ thống thực sự biết được, khả năng lưu giữ và phục hồi. Kiểm thử biến các nhánh thành tình huống có thể xác minh. Bộ phận hỗ trợ cần biết những gì người dùng sẽ thấy và cách tra cứu.

### Tiêu chí chấp nhận minh họa

Đối với ví dụ gửi đơn ở trên:

1. Khi phản hồi cuối cùng không tới, giao diện không tự kết luận gửi thất bại và không hiện nút tạo một yêu cầu mới không kiểm soát.
2. Kiểm tra trạng thái thành công phải đưa người dùng tới đúng đơn hoặc tới đúng nhánh xử lý đã xác nhận.
3. Kết quả tra cứu còn mơ hồ phải giữ trạng thái chưa xác nhận, không chuyển thành thất bại chỉ vì chưa tìm thấy bản ghi.
4. Khi được phép gửi lại, hệ thống không tạo đơn trùng cho cùng ý định gửi đã được nhận diện.
5. Sau khi về danh sách rồi quay lại, người dùng vẫn thấy yêu cầu chưa xác nhận và cách xử lý tiếp.
6. Thông điệp về nơi lưu bản nháp khớp với kết quả lưu thực tế.
7. Lỗi của một trường không xóa dữ liệu đúng ở các trường khác và có thể tìm, sửa bằng bàn phím.

Các tiêu chí này mô tả hành vi quan sát được. Chúng hữu ích hơn “giao diện đẹp”, “lỗi dễ hiểu” hoặc “thử lại hoạt động”.

## 12. Đo chất lượng phục hồi, không chỉ số lượt bấm

Đo lường cần nối trạng thái lỗi với kết quả công việc. Nên phân biệt một **lần gián đoạn** với nhiều lần hiển thị lại cùng thông báo để tránh đếm lặp khi người dùng tải lại màn hình.

| Chỉ số | Cách định nghĩa minh họa | Cách đọc thận trọng |
|---|---|---|
| Tỷ lệ hoàn tất sau gián đoạn | Số lần gián đoạn có công việc được hoàn tất trong cửa sổ theo dõi / tổng số lần gián đoạn đủ thời gian theo dõi | Cần xác nhận hoàn tất cùng công việc, không tính một lần thành công không liên quan |
| Thời gian phục hồi | Khoảng thời gian từ lúc ghi nhận gián đoạn đến khi xác minh người dùng tiếp tục đạt kết quả | Không chỉ tính thời gian thông báo biến mất; tách trường hợp chưa phục hồi |
| Tỷ lệ gặp lỗi lặp | Số lần gián đoạn quay lại cùng lỗi sau hành động phục hồi / số lần có hành động phục hồi | Cao có thể cho thấy nút hành động không giải quyết đúng nguyên nhân |
| Tỷ lệ cần hỗ trợ | Số lần gián đoạn có yêu cầu hỗ trợ liên quan / tổng số lần gián đoạn đủ thời gian theo dõi | Giảm chưa chắc tốt nếu người dùng không tìm thấy hỗ trợ |
| Tỷ lệ tác động trùng | Số ý định thao tác có nhiều kết quả nghiệp vụ ngoài mong muốn / tổng số ý định thao tác trong phạm vi đo | Là chỉ số bảo vệ, không đánh đổi để làm tỷ lệ hoàn tất trông đẹp hơn |
| Hiệu quả trạng thái rỗng lần đầu | Số người hoàn tất bước khởi tạo sau khi thấy trạng thái rỗng / số người thấy trạng thái rỗng lần đầu trong nhóm theo dõi | Không áp dụng cùng mục tiêu cho trạng thái rỗng vì đã hoàn tất công việc |

Ví dụ giả định: có 100 lần gián đoạn gửi đơn đủ thời gian theo dõi; 60 lần có người dùng bấm “Kiểm tra trạng thái”; 45 lần được xác minh hoàn tất cùng công việc. Khi đó, tỷ lệ bấm là 60%, còn tỷ lệ hoàn tất sau gián đoạn trên toàn bộ nhóm là 45%. Tỷ lệ 45/60 = 75% chỉ mô tả nhóm đã bấm kiểm tra; không được trình bày như tỷ lệ phục hồi của toàn bộ 100 lần.

Trước khi đo cần thống nhất cửa sổ theo dõi, cách nhận diện một công việc và cách xử lý người dùng rời ứng dụng rồi quay lại. Phân tích theo loại lỗi, thiết bị, phiên bản và nhóm người dùng khi có đủ dữ liệu. Tránh đưa nội dung nhập, thông tin nhạy cảm hoặc thông báo lỗi thô vào dữ liệu phân tích.

Tỷ lệ phục hồi cao không phải lý do để bỏ qua nguyên nhân gốc. Một lỗi không xảy ra vẫn tốt hơn một lỗi có màn hình xử lý đẹp, nếu loại bỏ lỗi đó không gây một đánh đổi lớn hơn.

## 13. Ưu tiên đầu tư trong giới hạn nguồn lực

Không nhất thiết thiết kế mọi nhánh với mức độ chi tiết bằng nhau ngay từ đầu. Có thể ưu tiên theo:

- Mức độ thường gặp và số người thực sự bị ảnh hưởng.
- Hậu quả của việc phục hồi sai hoặc không phục hồi được.
- Công sức người dùng đã bỏ ra trước khi gặp vấn đề.
- Khả năng người dùng tự tìm cách vượt qua mà không gây hậu quả phụ.
- Chi phí hỗ trợ, chi phí vận hành và độ khó của giải pháp.

Một lỗi hiếm nhưng có thể tạo giao dịch trùng cần được xử lý trước khi mở rộng sử dụng, dù tổng số lượt gặp thấp. Một trạng thái rỗng xuất hiện với mọi người mới có thể là nút thắt kích hoạt sản phẩm. Lựa chọn ưu tiên phải dựa trên vai trò của từng trạng thái trong hành trình, không chỉ số lượng màn hình cần vẽ.

Khi đưa vào lộ trình, tách ba lớp công việc:

1. **Ngăn lỗi xảy ra:** kiểm tra sớm, giảm dữ liệu phải nhập, loại bỏ điều kiện gây lỗi.
2. **Giới hạn hậu quả:** lưu nháp, cô lập lỗi một phần, tránh tác động lặp.
3. **Giúp phục hồi:** thông điệp, hành động, theo dõi trạng thái và đường tới hỗ trợ.

Chỉ đầu tư lớp thứ ba có thể làm sản phẩm lịch sự hơn nhưng chưa làm sản phẩm đáng tin cậy hơn.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Hiện “Bạn chưa có nhiệm vụ” khi danh sách còn đang tải hoặc tải thất bại | Gộp mọi danh sách không có phần tử hiển thị thành rỗng; người dùng tưởng dữ liệu bị mất | Chỉ hiện rỗng sau khi tải thành công và xác nhận không có dữ liệu phù hợp. Với lỗi tải, hiện “Chưa tải được danh sách” và hành động tải lại; không xóa bộ lọc |
| Báo “Gửi thất bại” rồi bật “Gửi lại” sau khi hết thời gian chờ | Nhầm không nhận được phản hồi với không có tác động; có thể phát sinh đơn trùng | Đổi sang “Chưa xác nhận”; tra cứu nguồn có thẩm quyền và chỉ cho gửi lại theo điều kiện chống trùng đã xác nhận |
| Ghi “Đã lưu trong tài khoản” dù chỉ giữ văn bản trong phiên | Dùng câu trấn an vượt khả năng thật; đóng tab hoặc đổi thiết bị có thể mất công nhập | Chỉ thông báo nơi lưu sau khi có xác nhận. Sai: “Yên tâm thoát, đã lưu”; đúng với lưu phiên: “Nội dung chỉ được giữ trong phiên này”, kèm cảnh báo rời đi phù hợp |
| Cho “Thử lại tất cả” khi một đợt nhập chỉ lỗi vài mục | Không lưu kết quả ở cấp từng mục; các mục đã thành công có nguy cơ bị tạo lại | Hiện rõ nhóm thành công và nhóm lỗi; chỉ chọn mục có thất bại cuối cùng, yêu cầu cơ chế chống trùng và giữ nguyên các mục đã hoàn tất |
| Đăng nhập lại xong khôi phục ngay toàn bộ dữ liệu và quyền cũ | Đồng nhất xác thực danh tính với quyền hiện tại; có thể lộ dữ liệu đã bị thu hồi quyền | Kiểm tra lại quyền trước khi phục hồi nội dung; nếu bị từ chối, ẩn phần không được phép và đưa đường xin quyền hoặc hỗ trợ thực sự có |
| Chỉ đổi viền đỏ hoặc hiện thông báo lỗi biến mất rất nhanh | Thiết kế theo ảnh tĩnh, bỏ qua người dùng bàn phím và trình đọc màn hình; lỗi khó phát hiện hoặc không sửa được | Bổ sung mô tả chữ gắn với đúng trường, đường tới lỗi bằng bàn phím và cơ chế thông báo trạng thái; thử sửa lỗi trên bản tương tác, không chỉ kiểm tra màu |
| Tối ưu tỷ lệ bấm “Thử lại” rồi công bố là tỷ lệ phục hồi | Lấy hành động trung gian thay kết quả công việc; nút dễ thấy có thể làm chỉ số tăng dù lỗi vẫn lặp | Gắn gián đoạn với cùng công việc, xác minh hoàn tất trong cửa sổ cố định và báo riêng tác động trùng; không đổi mẫu số để làm đẹp kết quả |

## Bài thực hành

Các bài dưới đây là những tình huống giả định độc lập, không cộng dồn dữ kiện giữa các bài. Thực hiện theo thứ tự từ phân loại, xử lý biên đến đo lường và thiết kế tổng hợp.

### Bài 1. Phân loại trạng thái và viết bước tiếp theo

Một công cụ quản lý công việc giả định có các khả năng đã xác nhận sau:

- Người dùng tạo nhiệm vụ với tiêu đề, mô tả và tệp đính kèm.
- Tiêu đề là bắt buộc. Hệ thống chỉ nhận các loại tệp được liệt kê ngay tại ô tải lên.
- Bản nháp văn bản chỉ được giữ trong phiên hiện tại, chưa đồng bộ sang thiết bị khác.
- Khi tạo nhiệm vụ thành công, hệ thống trả về mã nhiệm vụ.
- Nếu chờ quá lâu không có phản hồi, hệ thống chưa phân biệt được yêu cầu đã thành công hay chưa. Hiện chưa có khả năng tra cứu bằng định danh yêu cầu hoặc cơ chế bảo đảm gửi lại không tạo trùng.
- Tìm kiếm và bộ lọc được áp dụng đồng thời trên danh sách nhiệm vụ.

Hãy thiết kế ba tình huống:

1. Người mới mở danh sách khi chưa từng tạo nhiệm vụ.
2. Người dùng có nhiệm vụ nhưng không có kết quả do kết hợp từ khóa với bộ lọc.
3. Người dùng bấm tạo nhiệm vụ rồi không nhận được phản hồi cuối cùng.

Với mỗi tình huống, viết: trạng thái thực sự, thông điệp, hành động chính, dữ liệu cần giữ và kết quả mong đợi sau hành động. Riêng tình huống 3, nêu rõ điều chưa đủ khả năng phục hồi an toàn và yêu cầu sản phẩm cần bổ sung. Đề xuất hai chỉ số để đánh giá mà không chỉ đo lượt bấm.

### Bài 2. Phục hồi một đợt nhập lỗi một phần

**Đầu vào:** một công cụ nhập 15 nhà cung cấp trả kết quả có thẩm quyền: 12 mục đã tạo có mã riêng; 2 mục thất bại cuối cùng vì thiếu mã số bắt buộc; 1 mục chưa xác nhận kết quả. Công cụ giữ dữ liệu nhập trong tài khoản, tra cứu được từng mục bằng định danh yêu cầu và hỗ trợ gửi lại cùng ý định đã được nhận diện mà không tạo bản ghi trùng. Không có khả năng hủy một mục đang xử lý. Người dùng đề nghị nút “Nhập lại cả tệp”.

**Đầu ra:** lập bảng cho đủ ba nhóm mục, nêu thông điệp, hành động được phép, điều kiện chuyển trạng thái và dữ liệu phải giữ. Viết hai tiêu chí Given–When–Then: một cho mục chưa xác nhận và một cho mục đã sửa dữ liệu. Giải thích vì sao không chọn nút “Nhập lại cả tệp” làm hành động chính.

### Bài 3. Đo kết quả thay vì đo thao tác

**Đầu vào:** trong một nhóm đã đủ 24 giờ theo dõi, có 80 lần gián đoạn gửi hồ sơ, mỗi lần thuộc một ý định độc lập. Có 44 lần người dùng bấm kiểm tra trạng thái; 32 trong 44 lần đó được xác minh hoàn tất đúng hồ sơ trong 24 giờ. Sáu trong 44 lần gặp lại cùng lỗi sau hành động kiểm tra. Có 1 trong tổng số 80 ý định phát sinh hai hồ sơ ngoài mong muốn. Không có trường hợp hoàn tất nào khác trong nhóm; không đếm việc hiện thông báo lặp thành gián đoạn mới.

**Đầu ra:** tính tỷ lệ bấm kiểm tra, tỷ lệ hoàn tất sau gián đoạn trên toàn bộ nhóm, tỷ lệ hoàn tất trong nhóm đã bấm, tỷ lệ gặp lỗi lặp trong nhóm có hành động và tỷ lệ tác động trùng. Viết nhận xét tối đa ba câu: chỉ số nào phản ánh kết quả, chỉ số nào bảo vệ chất lượng và điều gì cần điều tra trước khi tăng số lượt bấm.

### Bài 4. Đặc tả luồng hết phiên giữa lúc sửa dữ liệu

**Đầu vào:** sản phẩm cho nhân viên sửa hồ sơ nhà cung cấp. Khi bấm lưu, máy chủ xác nhận phiên hết hạn và yêu cầu cập nhật chưa được áp dụng. Bản nháp văn bản chỉ còn trong tab hiện tại, không giữ tệp; người dùng sẽ mất văn bản nếu đóng tab. Sản phẩm có đăng nhập lại trong hộp thoại mà không tải lại tab, kiểm tra quyền sau đăng nhập và kiểm tra phiên bản hồ sơ trước khi lưu. Nếu phiên bản đã thay đổi, chỉ hỗ trợ xem phần khác biệt và sao chép thủ công trường còn hợp lệ; chưa hỗ trợ hợp nhất tự động. Có hướng dẫn nội bộ xin quyền nhưng không bảo đảm sẽ được cấp.

**Đầu ra:** viết hồ sơ trạng thái ngắn gồm thông điệp, dữ liệu giữ được, hành động chính/phụ và điểm quay lại. Lập bảng tối thiểu bốn nhánh: đăng nhập lại còn quyền và hồ sơ chưa đổi; đăng nhập lại đã mất quyền; hồ sơ đã đổi; người dùng hủy đăng nhập. Viết bốn tiêu chí Given–When–Then và chọn hai chỉ số gồm kết quả phục hồi và chỉ số bảo vệ. Không bổ sung chức năng lưu tài khoản hay hợp nhất tự động trái với đầu vào.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

- Tình huống 1 là rỗng lần đầu. Hành động chính nên giúp tạo nhiệm vụ đầu tiên, không phải tải lại vô cớ.
- Tình huống 2 là không có kết quả trong ngữ cảnh truy vấn. Thông điệp cần phản ánh cả tìm kiếm và bộ lọc; cho sửa hoặc xóa điều kiện với phạm vi rõ ràng.
- Tình huống 3 là chưa xác nhận kết quả, không phải đã chắc chắn thất bại. Không hứa có nút kiểm tra trạng thái tự động khi đề bài nói chưa có khả năng đó.
- Có thể hướng dẫn người dùng xem danh sách để tìm nhiệm vụ vừa tạo, nhưng đây chỉ là đối chiếu thủ công, không phải bằng chứng chắc chắn rằng việc gửi lại là an toàn. Nhiệm vụ có thể xuất hiện chậm hoặc có nội dung giống nhau.
- Không được hứa bản nháp đã lưu trong tài khoản. Cần nói đúng giới hạn phiên hiện tại và cảnh báo trước khi người dùng rời đi nếu có nguy cơ mất nội dung.
- Yêu cầu bổ sung quan trọng là có cách nhận diện và xác minh yêu cầu, cùng quy tắc tránh tạo trùng hoặc xử lý yêu cầu đang chờ. Nếu chưa có, nhóm phải thừa nhận giới hạn, thiết kế hỗ trợ tương ứng và cân nhắc mức rủi ro trước khi phát hành luồng.
- Hai hướng đo phù hợp là tỷ lệ hoàn tất cùng công việc sau gián đoạn và tỷ lệ tạo trùng ngoài ý muốn. Với trạng thái rỗng lần đầu, có thể đo việc hoàn tất tạo nhiệm vụ đầu tiên trong một cửa sổ theo dõi được xác định trước.

Một đầu ra ngắn có thể trình bày như sau, với thông điệp chỉ hứa chức năng đã được mô tả:

| Tình huống | Thông điệp và hành động | Dữ liệu giữ và kết quả mong đợi |
|---|---|---|
| Chưa có nhiệm vụ | “Chưa có nhiệm vụ. Tạo nhiệm vụ đầu tiên để bắt đầu”; nút “Tạo nhiệm vụ” | Mở biểu mẫu; giữ nội dung người dùng nhập trong phiên, cuối cùng chỉ xác nhận thành công khi có mã nhiệm vụ |
| Không có kết quả | “Không có nhiệm vụ khớp từ khóa và bộ lọc hiện tại”; cho sửa từ khóa hoặc đặt lại bộ lọc | Hiển thị và giữ truy vấn cho tới khi người dùng đổi; sau hành động chạy lại truy vấn đúng phạm vi, không ngụ ý mọi nhiệm vụ đã mất |
| Gửi chưa rõ kết quả | “Chưa xác nhận được kết quả tạo nhiệm vụ. Nội dung văn bản chỉ được giữ trong phiên này”; giữ ngữ cảnh, không mời gửi mới ngay | Có thể xem danh sách để đối chiếu nhưng chưa đủ bằng chứng thử lại an toàn; cần bổ sung khả năng tra cứu và chống trùng trước khi hứa luồng phục hồi tự động |

Với lỗi trường tiêu đề hoặc tệp, đặt thông báo cạnh đúng trường và giữ các giá trị còn đúng; đề bài chỉ cam kết giữ văn bản, nên không hứa tệp được lưu lại. Các giới hạn này quan trọng vì một hành động trông hữu ích nhưng không thực hiện được sẽ đẩy người dùng vào ngõ cụt mới.

### Bài 2

| Nhóm | Thông điệp và hành động | Điều kiện chuyển và dữ liệu giữ |
|---|---|---|
| 12 mục thành công | “Đã tạo 12 nhà cung cấp”; cho mở mã từng mục, không chọn lại để nhập | Giữ mã kết quả và liên kết tới dòng nguồn để đối chiếu; không đưa về trạng thái chưa gửi |
| 2 mục thất bại cuối cùng | Chỉ rõ từng dòng thiếu mã; cho sửa rồi gửi riêng các dòng hợp lệ | Giữ trường đúng và lỗi theo dòng; kiểm tra lại trước khi gửi và áp dụng quy tắc nhận diện ý định/chống trùng đã thống nhất |
| 1 mục chưa xác nhận | “Một mục chưa có kết quả cuối cùng”; cho “Kiểm tra trạng thái mục này” | Giữ định danh và dữ liệu gốc; chỉ chuyển thành công hoặc thất bại khi có xác nhận đủ thẩm quyền, không coi “chưa thấy” là thất bại |

- **Given** một mục chưa xác nhận, **When** tra cứu vẫn báo đang xử lý, **Then** giữ trạng thái chờ và không tạo yêu cầu nhập mới cho mục đó. Vì chưa hỗ trợ hủy nên không đặt nút “Hủy nhập” giả tạo.
- **Given** một trong hai mục đã bị từ chối cuối cùng, **When** người dùng bổ sung mã bắt buộc hợp lệ và gửi riêng mục đó, **Then** hệ thống xử lý đúng dữ liệu đã sửa theo quy tắc chống trùng, giữ nguyên 12 mục thành công và mục đang chờ. Nếu nội dung sửa làm thay đổi ý định, kỹ thuật phải xác định cách liên kết lượt sửa với lượt đã bị từ chối, không tái dùng định danh một cách mù quáng.

“Nhập lại cả tệp” không phải hành động chính vì phần lớn đã thành công và một mục vẫn có thể hoàn tất. Sửa đúng nhóm bị từ chối giảm công sức và không tạo rủi ro tác động lại các mục đã xử lý.

### Bài 3

| Chỉ số | Phép tính | Kết quả |
|---|---|---|
| Tỷ lệ bấm kiểm tra | 44 / 80 | 55% |
| Hoàn tất sau gián đoạn trên toàn bộ nhóm | 32 / 80 | 40% |
| Hoàn tất trong nhóm đã bấm | 32 / 44 | Khoảng 72,73% |
| Gặp lỗi lặp sau hành động | 6 / 44 | Khoảng 13,64% |
| Ý định có tác động trùng | 1 / 80 | 1,25% |

Tỷ lệ 40% phản ánh kết quả của toàn nhóm trong cửa sổ 24 giờ, còn 72,73% chỉ mô tả nhóm đã bấm nên không thay thế được mẫu số toàn nhóm. Tỷ lệ tác động trùng 1,25% là chỉ số bảo vệ, không được bỏ qua để tăng tỷ lệ hoàn tất. Cần điều tra nguyên nhân tạo trùng và lỗi lặp trước khi coi tăng lượt bấm là cải thiện phục hồi; số liệu này chưa chứng minh quan hệ nhân quả.

### Bài 4

**Hồ sơ trạng thái:** “Phiên đã hết hạn. Thay đổi chưa được lưu. Văn bản hiện chỉ được giữ trong tab này; đóng tab sẽ làm mất nội dung. Tệp cần được chọn lại trước khi lưu.” Hành động chính “Đăng nhập lại” mở đúng hộp thoại đã hỗ trợ; hành động phụ “Tiếp tục giữ bản nháp trong tab” chỉ duy trì văn bản hiện có, không ngụ ý đã lưu bền vững. Cảnh báo trước khi rời tab; không chuyển nội dung hạn chế quyền sang nơi khác để lách quyền.

| Nhánh sau quyết định | Hành vi và điểm quay lại |
|---|---|
| Đăng nhập thành công, còn quyền, phiên bản chưa đổi | Về đúng biểu mẫu với văn bản; yêu cầu chọn lại tệp; kiểm tra hợp lệ và lưu lại khi người dùng chủ động |
| Đăng nhập thành công nhưng mất quyền | Ẩn nội dung hồ sơ không còn được phép xem; cho mở hướng dẫn xin quyền, không hứa được cấp và không tiếp tục cập nhật |
| Còn quyền nhưng phiên bản đã đổi | Hiện phần khác biệt, giữ bản nháp trong phạm vi cho phép và cho chuyển thủ công trường hợp lệ; kiểm tra lại phiên bản trước khi lưu, không ghi đè âm thầm |
| Hủy đăng nhập | Giữ tab và văn bản theo giới hạn phiên hiện tại; chưa gửi thay đổi, nhắc nguy cơ mất nội dung khi rời tab và cho đăng nhập lại sau |

1. **Given** phiên hết hạn và cập nhật đã bị từ chối, **When** hộp thoại xuất hiện, **Then** thông báo “chưa lưu” và giữ văn bản trong tab, không hứa lưu tệp. Điều này phản ánh đúng bằng chứng máy chủ và giới hạn lưu nháp.
2. **Given** đăng nhập lại thành công nhưng mất quyền, **When** hệ thống kiểm tra quyền, **Then** không hiển thị tiếp dữ liệu hạn chế và không cho lưu. Đăng nhập không khôi phục quyền đã thu hồi.
3. **Given** người dùng còn quyền nhưng hồ sơ đã đổi, **When** quay lại luồng, **Then** yêu cầu so sánh và chuyển thủ công trước khi lưu theo phiên bản hợp lệ. Như vậy bản nháp cũ không ghi đè thay đổi mới.
4. **Given** người dùng hủy đăng nhập, **When** trở về tab, **Then** văn bản vẫn còn trong phạm vi đã cam kết và chưa có cập nhật nào được gửi. Hủy hộp thoại không được coi là bỏ bản nháp hoặc lưu thành công.

Hai chỉ số phù hợp: tỷ lệ gián đoạn hết phiên dẫn tới lưu thành công cùng hồ sơ trong cửa sổ theo dõi đã định; tỷ lệ cập nhật ghi đè phiên bản mới ngoài ý muốn trong nhóm phục hồi. Chỉ số thứ hai bảo vệ tính đúng đắn, vì lưu được nhiều hơn chưa chắc tốt nếu dữ liệu của người khác bị mất.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “không có kết quả tìm kiếm” khác với “chưa tải được danh sách”, dù cả hai đều không hiện mục nào?
2. Tính lũy đẳng của thao tác nghiệp vụ khác gì với vô hiệu hóa nút gửi sau một lần bấm?
3. Tại sao một lần tra cứu “không tìm thấy yêu cầu” chưa đủ để kết luận gửi thất bại?
4. Khi nào một trạng thái rỗng không cần nút hành động chính?
5. Nếu thông báo lỗi đọc được bằng mắt nhưng trình đọc màn hình không nhận biết thay đổi, luồng phục hồi còn thiếu gì?
6. Vì sao “thời gian đến lúc thông báo biến mất” không phải lúc nào cũng là thời gian phục hồi công việc?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. **Không có kết quả** là kết luận từ truy vấn đã thực hiện thành công trong ngữ cảnh cụ thể; **chưa tải được** nghĩa là thiếu bằng chứng về dữ liệu. Trường hợp đầu cho sửa điều kiện tìm kiếm, trường hợp sau cần khôi phục việc đọc dữ liệu, không nói dữ liệu không tồn tại.
2. **Tính lũy đẳng** là đặc tính tác động của việc lặp cùng thao tác theo phạm vi đã định; nút bị vô hiệu chỉ chặn một đường thao tác trên giao diện. Tải lại trang, thiết bị khác hoặc tầng mạng vẫn có thể tạo lần gửi khác, nên cần quy tắc chống trùng ở nơi thực thi nghiệp vụ.
3. Yêu cầu có thể đang được xử lý hoặc chưa xuất hiện ở nguồn tra cứu. Chỉ bằng chứng thất bại cuối cùng từ nguồn phù hợp, cùng điều kiện gửi lại an toàn, mới đủ cho nhánh gửi lại; thiếu một bản ghi tạm thời không chứng minh không có tác động.
4. Khi người dùng đã hoàn tất công việc, như không còn yêu cầu chờ duyệt, hoặc không có hành động có ích được hỗ trợ tại đó. Có thể xác nhận hoàn tất và cung cấp đường xem lịch sử thay vì ép tạo thêm việc.
5. Thiếu cơ chế giúp công nghệ hỗ trợ nhận biết và đọc thay đổi đúng lúc, cùng liên kết giữa lỗi và vị trí cần sửa. Cần kiểm tra bản tương tác để thông báo không bị bỏ sót hoặc đọc lặp gây gián đoạn; chỉ thêm màu hay biểu tượng không giải quyết được.
6. Người dùng có thể đóng thông báo trong khi công việc vẫn chưa hoàn tất, hoặc thông báo tự hết hạn dù lỗi chưa hết. Thời gian phục hồi phải nối từ gián đoạn tới kết quả công việc được xác minh, đồng thời báo riêng trường hợp chưa phục hồi để tránh làm số đo ngắn giả tạo.

</details>

## Checklist nghiệm thu

- [ ] Mỗi trạng thái rỗng có bằng chứng tải thành công và nêu đúng ngữ cảnh lần đầu, bộ lọc hoặc đã hoàn tất.
- [ ] Luồng phân biệt đang tải, lỗi tải, dữ liệu cũ, thiếu quyền và kết quả thao tác chưa xác nhận.
- [ ] Mỗi hành động phục hồi có điều kiện cho phép, trạng thái tiếp theo và điểm quay lại công việc cụ thể.
- [ ] Thử lại thao tác có tác động nghiệp vụ đã có bằng chứng và quy tắc chống trùng được kỹ thuật xác nhận, kể cả tải lại trang và mở lại trên thiết bị khác.
- [ ] Thông điệp về nơi lưu, thời hạn giữ và loại dữ liệu được bảo toàn khớp kiểm thử thực tế; có cảnh báo trước khi rời đi làm mất nội dung.
- [ ] Lỗi một phần hiển thị rõ mục thành công, thất bại cuối cùng và chưa xác nhận; không gửi lại mục đã hoàn tất một cách không kiểm soát.
- [ ] Đăng nhập lại luôn kiểm tra quyền hiện tại trước khi phục hồi nội dung; bản nháp không làm lộ dữ liệu đã mất quyền xem.
- [ ] Có đường xử lý khi kiểm tra trạng thái tiếp tục lỗi hoặc chưa tìm thấy; không có vòng lặp vô hạn hay nút hỗ trợ không hoạt động.
- [ ] Người dùng bàn phím và trình đọc màn hình phát hiện được lỗi, tới đúng trường, sửa và tiếp tục mà không mất dữ liệu đúng.
- [ ] Đo lường nhận diện cùng công việc và cửa sổ theo dõi, báo riêng hoàn tất, lỗi lặp và tác động trùng; sự kiện không chứa dữ liệu nhạy cảm không cần thiết.

## Kết luận

Thiết kế trạng thái lỗi, trạng thái rỗng và luồng phục hồi là thiết kế phần còn lại của lời hứa sản phẩm: khi công việc không diễn ra như dự kiến, người dùng vẫn hiểu chuyện gì đang xảy ra, biết điều gì được giữ lại và có một bước tiếp theo an toàn.

Hãy phân loại đúng trạng thái trước khi viết thông báo; bảo toàn công sức trước khi yêu cầu thử lại; xác minh kết quả trước khi tạo tác động mới. Chất lượng không nằm ở việc mọi màn hình đều có một nút, mà ở việc người dùng có thể quay lại mục tiêu mà không mất dữ liệu, tạo hậu quả trùng hoặc phải tự đoán tình trạng của hệ thống.

## Tài liệu tham khảo

1. [W3C WAI — Understanding WCAG 2.2, SC 3.3.1: Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html)  
   Tra cứu yêu cầu nhận diện trường lỗi và mô tả lỗi bằng chữ; đây là tài liệu giải thích để đối chiếu phần thông báo và kiểm thử khả năng tiếp cận.
2. [W3C WAI — Understanding WCAG 2.2, SC 4.1.3: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)  
   Tra cứu cách công nghệ hỗ trợ nhận biết thay đổi trạng thái mà không nhất thiết chuyển tiêu điểm; dùng khi kiểm tra thông báo đang xử lý, kết quả và lỗi động.
3. [IBM Carbon Design System — Empty states](https://www.carbondesignsystem.com/building-blocks/core/patterns/empty-states)  
   Tra cứu cấu trúc, ngữ cảnh và bước tiếp theo của trạng thái không có nội dung. Carbon dùng cách nhóm rộng, gồm cả quản lý lỗi; trong đặc tả bài này vẫn phải tách nguyên nhân và bằng chứng để không suy ra “không có dữ liệu” từ lỗi tải.
4. [IETF / RFC Editor — RFC 9110, mục 9.2.2: Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2)  
   Tra cứu ý nghĩa lũy đẳng và điều kiện thử lại ở lớp HTTP để trao đổi với kỹ thuật. Đây không phải bằng chứng rằng thao tác tạo đơn của mọi sản phẩm đã có cơ chế chống trùng; khả năng đó phải được xác nhận riêng.
