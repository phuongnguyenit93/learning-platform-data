# Khôi phục phiên, tái sử dụng kết nối và tác động đến thay đổi chứng chỉ

Trong TLS, chứng chỉ thường được xác minh khi hai bên thực hiện một bắt tay đầy đủ (full handshake). Sau khi xác thực thành công, các bên có thể duy trì kết nối đang mở hoặc tạo kết nối mới bằng cách khôi phục phiên (session resumption). Những cơ chế này giảm độ trễ và chi phí tính toán, nhưng cũng ảnh hưởng đến thời điểm danh tính được xác minh lại.

Khi chứng chỉ được gia hạn, thay thế hoặc thu hồi, kết nối đang mở và phiên có thể khôi phục không nhất thiết tự động sử dụng chứng chỉ mới. Một kết nối đang hoạt động thường tiếp tục dùng trạng thái bảo mật đã thương lượng. Một lần khôi phục phiên có thể dựa trên bí mật phiên trước đó mà không gửi lại chứng chỉ trong bắt tay mới. Vì vậy, thay chứng chỉ trên máy chủ không đồng nghĩa mọi kết nối và mọi phiên cũ đã được xác thực lại.

Bài học này phân biệt tái sử dụng kết nối với khôi phục phiên TLS, giải thích các cơ chế session ID, session ticket và PSK, sau đó trình bày cách thay đổi chứng chỉ tác động đến kết nối hiện tại, phiên được khôi phục và chính sách thu hồi. Nội dung tập trung vào nguyên tắc bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Ba khái niệm thường bị nhầm lẫn

“Tái sử dụng kết nối” và “khôi phục phiên” đều có thể giúp tránh một lần bắt tay TLS đầy đủ, nhưng chúng diễn ra ở các mức khác nhau.

| Khái niệm | Điều xảy ra | Có tạo kết nối TLS mới không? | Có xác minh chứng chỉ mới không? |
|---|---|---|---|
| Tái sử dụng kết nối đang mở (connection reuse) | Ứng dụng tiếp tục gửi yêu cầu qua một kết nối TLS hiện có | Không | Không có bắt tay mới, nên không có lần xác minh chứng chỉ mới |
| Khôi phục phiên TLS (session resumption) | Hai bên tạo kết nối mới nhưng tái sử dụng ngữ cảnh/bí mật phiên đã thiết lập trước đó | Có | Thường không trao đổi lại chứng chỉ trong bắt tay khôi phục; danh tính được kế thừa từ phiên gốc theo chính sách |
| Bắt tay TLS đầy đủ (full handshake) | Hai bên thương lượng tham số mới và thực hiện xác thực theo cấu hình hiện tại | Có | Chứng chỉ được gửi và xác minh lại nếu phương thức xác thực của phiên dùng chứng chỉ |

Ví dụ, một ứng dụng có thể giữ một kết nối TLS lâu dài và gửi nhiều yêu cầu trên cùng kết nối. Đây là connection reuse. Nếu kết nối đó đóng và ứng dụng mở kết nối mới bằng một session ticket đã nhận trước đó, đó là session resumption. Nếu không có phiên được chấp nhận và hai bên phải xác thực lại bằng chứng chỉ, đó là full handshake.

Điểm khác biệt này rất quan trọng khi thay chứng chỉ: đóng hoặc thay tệp chứng chỉ không tự động làm mới kết nối đang mở; mở một kết nối mới cũng chưa chắc khiến chứng chỉ mới được gửi nếu TLS session resumption được chấp nhận.

## 2. Bắt tay đầy đủ xác thực chứng chỉ như thế nào?

Trong một bắt tay TLS sử dụng xác thực bằng chứng chỉ, bên xác thực nhận chứng chỉ của đối tác, xây dựng và kiểm tra đường dẫn tới trust anchor, xác minh danh tính mong đợi và kiểm tra mục đích sử dụng. Giao thức còn yêu cầu bằng chứng sở hữu khóa riêng tương ứng, được ràng buộc với dữ liệu của phiên bắt tay.

Một luồng khái quát:

```text
Thiết lập kết nối mới
        │
        ▼
Thương lượng phiên bản và tham số TLS
        │
        ▼
Đối tác gửi chứng chỉ (nếu phương thức xác thực yêu cầu)
        │
        ▼
Kiểm tra chuỗi, thời hạn, mục đích, danh tính và trạng thái
        │
        ▼
Xác minh bằng chứng sở hữu khóa riêng
        │
        ▼
Hoàn tất bắt tay và tạo bí mật phiên
        │
        ▼
Có thể cấp thông tin cho khôi phục phiên sau này
```

Chứng chỉ được xác minh trong ngữ cảnh của lần bắt tay đó. Sau khi bắt tay hoàn tất, hai bên có các khóa phiên để bảo vệ dữ liệu. Chứng chỉ không được gửi lại cho từng bản tin ứng dụng trong cùng kết nối; kết nối tiếp tục dựa trên trạng thái bảo mật đã thiết lập.

Nếu chứng chỉ hết hạn hoặc bị thu hồi sau khi bắt tay đã hoàn tất, kết nối đang mở thường không tự chạy lại toàn bộ quy trình xác minh chứng chỉ. Chính sách có thể yêu cầu đóng kết nối hoặc tái xác thực khi có sự kiện thay đổi, nhưng điều đó cần được thiết kế và thực thi riêng.

## 3. Tái sử dụng kết nối đang mở

Nhiều giao thức ứng dụng duy trì kết nối để gửi nhiều yêu cầu mà không tạo một kết nối TLS mới cho mỗi yêu cầu. Ví dụ, kết nối HTTP bền vững có thể phục vụ nhiều yêu cầu tuần tự; HTTP/2 có thể ghép nhiều luồng trên một kết nối; các giao thức khác cũng có thể duy trì kênh TLS lâu dài.

Trong trường hợp này:

- Chỉ có một lần bắt tay TLS ban đầu cho kết nối đó.
- Các yêu cầu tiếp theo dùng cùng trạng thái xác thực và khóa phiên đã thiết lập.
- Thay chứng chỉ trên máy chủ không thay đổi chứng chỉ đã được trình bày trong lần bắt tay ban đầu.
- Nếu kết nối vẫn mở sau khi chứng chỉ bị thu hồi, giao thức TLS không tự động thực hiện một lần xác minh chứng chỉ mới chỉ vì trạng thái chứng chỉ thay đổi.
- Việc đóng kết nối, giới hạn thời gian sống và tái xác thực phụ thuộc chính sách của ứng dụng, máy chủ và hạ tầng kết nối.

Một connection pool có thể giữ kết nối đã xác thực lâu hơn dự kiến. Khi chứng chỉ hoặc quyền của danh tính thay đổi, các kết nối cũ trong pool có thể tiếp tục phục vụ yêu cầu nếu ứng dụng không chủ động loại bỏ chúng. Vì vậy, thay chứng chỉ cần xem xét cả vòng đời connection pool, thời gian sống tối đa của kết nối và cơ chế drain (rút dần kết nối) khi triển khai.

## 4. Khôi phục phiên TLS là gì?

Session resumption cho phép hai bên tạo một kết nối TLS mới nhưng dựa trên trạng thái hoặc bí mật đã được thiết lập trong một phiên trước đó. Mục tiêu là giảm số vòng trao đổi và chi phí mật mã, đồng thời tránh phải lặp lại mọi bước của một bắt tay đầy đủ.

Tùy phiên bản TLS và cơ chế, thông tin khôi phục có thể được quản lý bằng session ID, session ticket hoặc pre-shared key (PSK). Trong bắt tay khôi phục, hai bên chứng minh khả năng sử dụng bí mật phiên đã có và thương lượng khóa kết nối mới. Nếu cơ chế khôi phục được chấp nhận, chứng chỉ của phiên gốc thường không được gửi lại.

Điều này có nghĩa phiên được khôi phục tiếp tục dựa trên xác thực đã diễn ra trước đó. Nếu chứng chỉ gốc đã được thay mới hoặc thu hồi sau khi phiên được tạo, session resumption có thể tiếp tục sử dụng ngữ cảnh xác thực cũ cho tới khi ticket/session hết hạn hoặc bị vô hiệu hóa theo chính sách.

## 5. Session ID và session cache

Trong các phiên bản TLS cũ hơn, đặc biệt TLS 1.2, session ID có thể được dùng để nhận diện trạng thái phiên đã lưu. Máy chủ duy trì session cache chứa thông tin cần thiết để khôi phục phiên; máy khách gửi lại session ID khi kết nối mới.

Quy trình khái quát:

1. Một bắt tay đầy đủ hoàn tất và tạo trạng thái phiên.
2. Máy chủ lưu trạng thái phiên trong cache và gửi session ID cho máy khách.
3. Khi mở kết nối mới, máy khách gửi lại session ID.
4. Nếu máy chủ còn trạng thái tương ứng và chính sách cho phép, hai bên thực hiện bắt tay rút gọn.
5. Nếu trạng thái không còn, không được chấp nhận hoặc không tương thích, hai bên thực hiện bắt tay đầy đủ.

Session cache có thể được giữ trong bộ nhớ của một máy chủ hoặc chia sẻ trong một cụm, tùy kiến trúc. Nếu trạng thái phiên vẫn tồn tại sau khi chứng chỉ bị thay hoặc thu hồi, một kết nối mới có thể được khôi phục mà không trình lại chứng chỉ mới. Việc xóa cache hoặc vô hiệu hóa trạng thái phiên là một cách buộc các kết nối tiếp theo thực hiện xác thực đầy đủ, nếu không còn cơ chế khôi phục khác được chấp nhận.

## 6. Session ticket và khóa bảo vệ ticket

Session ticket cho phép máy chủ gửi cho máy khách một vé chứa hoặc đại diện cho trạng thái khôi phục. Trong TLS 1.2, ticket thường được bảo vệ bằng khóa ticket của máy chủ; máy chủ có thể giải mã vé khi máy khách gửi lại thay vì phải lưu toàn bộ trạng thái phiên trong cache trung tâm.

Trong TLS 1.3, thông điệp `NewSessionTicket` cung cấp thông tin PSK resumption cho máy khách. Khi kết nối mới được thiết lập, máy khách có thể dùng PSK này để đề xuất khôi phục phiên. Cơ chế TLS 1.3 khác với cách ticket TLS 1.2 đóng gói trạng thái, dù cùng được gọi chung là session ticket trong vận hành.

Những điểm cần quản lý:

- Thời hạn ticket và thời gian tối đa cho phép khôi phục phiên.
- Khóa bảo vệ ticket trong triển khai stateless, bao gồm quyền truy cập, nơi lưu và chu kỳ xoay vòng.
- Khả năng chia sẻ ticket giữa các nút trong cụm và rủi ro khi một nút bị xâm phạm.
- Điều kiện từ chối ticket khi chứng chỉ, danh tính, chính sách hoặc cấu hình dịch vụ đã thay đổi.
- Khả năng vô hiệu hóa ticket cũ khi có sự cố hoặc thay đổi tin cậy khẩn cấp.

Xoay vòng khóa bảo vệ ticket có thể làm các ticket cũ không còn giải mã hoặc xác minh được, từ đó buộc các kết nối mới thực hiện full handshake. Tuy nhiên, nếu các nút trong cụm vẫn chấp nhận khóa ticket cũ hoặc cache vẫn giữ trạng thái cũ, việc thay khóa ở một nút không đủ để vô hiệu hóa toàn bộ phiên. Cần phối hợp trên tất cả nút có thể chấp nhận ticket.

## 7. TLS 1.3 và PSK resumption

TLS 1.3 sử dụng PSK (pre-shared key) để khôi phục phiên. PSK có thể được tạo từ một phiên TLS trước đó hoặc được cấu hình như một khóa chia sẻ ngoài băng. Với session resumption, PSK được dẫn xuất từ bí mật phiên gốc và thông tin ticket.

Trong bắt tay khôi phục dựa trên PSK:

- Máy khách đề xuất một hoặc nhiều PSK identity tương ứng với ticket đã nhận.
- Máy khách gửi binder để chứng minh nắm giữ bí mật PSK và ràng buộc đề xuất với transcript bắt tay.
- Máy chủ quyết định có chấp nhận PSK hay không dựa trên ticket, thời hạn, chính sách và ngữ cảnh kết nối.
- Hai bên dẫn xuất khóa mới cho kết nối mới từ PSK và dữ liệu bắt tay hiện tại.
- Nếu PSK resumption được chọn, bắt tay thường không có trao đổi chứng chỉ như trong full handshake.

Việc có kết nối mới và khóa phiên mới không đồng nghĩa danh tính chứng chỉ được xác minh lại. Danh tính thường được kế thừa từ phiên gốc theo chính sách và trạng thái mà máy chủ duy trì hoặc mã hóa trong ticket.

Một triển khai cần ràng buộc việc khôi phục với đúng dịch vụ, tên máy chủ, giao thức ứng dụng và ngữ cảnh xác thực. Không nên chấp nhận một ticket trong ngữ cảnh khác chỉ vì PSK binder hợp lệ. Nếu chính sách xác thực thay đổi, máy chủ cần có khả năng từ chối PSK cũ và yêu cầu full handshake hoặc xác thực lại theo cơ chế được thiết kế.

## 8. Khôi phục phiên và xác thực hai chiều

Trong TLS có xác thực máy khách bằng chứng chỉ (mutual TLS hoặc mTLS), cả máy chủ và máy khách có thể trình chứng chỉ và chứng minh quyền kiểm soát khóa riêng. Một phiên đã xác thực có thể lưu ngữ cảnh về danh tính máy khách.

Khi phiên được khôi phục, bắt tay thường không trao đổi lại đầy đủ chứng chỉ như trong lần đầu. Vì vậy, máy chủ có thể tiếp tục dựa trên danh tính máy khách đã xác thực trong phiên gốc. Nếu chứng chỉ máy khách bị thu hồi, tài khoản bị khóa hoặc quyền truy cập thay đổi sau đó, chỉ kiểm tra ticket còn hợp lệ có thể chưa đủ để áp dụng thay đổi ngay lập tức.

Các hệ thống mTLS cần xác định rõ:

- Danh tính máy khách có được kế thừa qua session resumption hay phải xác minh lại ở mỗi kết nối mới?
- Phiên khôi phục có được phép tiếp tục sau khi chứng chỉ máy khách hết hạn hoặc bị thu hồi không?
- Thay đổi quyền, trạng thái tài khoản hoặc chính sách có làm mất hiệu lực session ticket không?
- Có cần kiểm tra quyền truy cập ở tầng ứng dụng cho từng yêu cầu dù TLS session đã xác thực thành công không?
- Có cơ chế xác thực lại riêng, ví dụ yêu cầu chứng chỉ sau bắt tay trong các môi trường hỗ trợ, hay phải buộc full handshake?

Xác thực ở tầng TLS không nên thay thế việc kiểm tra quyền truy cập hiện tại ở tầng ứng dụng. Một phiên được thiết lập hợp lệ trước đó không tự chứng minh người dùng hoặc dịch vụ vẫn còn quyền thực hiện mọi thao tác tại thời điểm hiện tại.

## 9. Thay chứng chỉ tác động thế nào đến kết nối đang mở?

Khi máy chủ thay chứng chỉ trên đĩa, trong kho khóa hoặc trong cấu hình dịch vụ, thay đổi đó thường chỉ ảnh hưởng tới những lần bắt tay sử dụng cấu hình mới. Kết nối TLS đang mở đã có khóa phiên và trạng thái xác thực riêng; nó không tự động nhận chứng chỉ mới.

| Sự kiện thay đổi | Kết nối TLS đang mở | Kết nối mới thực hiện full handshake |
|---|---|---|
| Máy chủ cài chứng chỉ mới | Tiếp tục dùng trạng thái phiên hiện tại cho tới khi đóng hoặc bị buộc ngắt | Nhận chứng chỉ mới nếu nút phục vụ đã cập nhật và cấu hình chọn chứng chỉ mới |
| Chứng chỉ cũ hết hạn | Không tự động chạy lại kiểm tra thời hạn chỉ vì thời gian trôi qua | Chứng chỉ cũ sẽ bị từ chối nếu được trình và thời điểm xác thực nằm ngoài thời hạn |
| Chứng chỉ cũ bị thu hồi | Không tự động tái xác thực trên kết nối đã thiết lập | Bên xác thực kiểm tra trạng thái thu hồi theo chính sách và nguồn trạng thái hiện hành |
| Khóa riêng cũ bị nghi ngờ lộ | Kết nối cũ vẫn có thể tiếp tục nếu chưa bị đóng; cần chính sách ứng phó để ngắt hoặc giới hạn | Máy chủ cần ngừng dùng khóa/chứng chỉ cũ và trình danh tính mới; ticket cũ cũng cần được xem xét |
| Thay đổi trust store phía máy khách | Không tự động thay đổi trạng thái xác thực đã hoàn tất | Có thể làm thay đổi kết quả xác minh ở full handshake tiếp theo |

Nếu cần áp dụng thay đổi ngay, tổ chức có thể đóng kết nối, rút dần connection pool, chặn phiên cũ hoặc yêu cầu tái xác thực. Cần cân nhắc tác động tới yêu cầu đang xử lý, giao dịch chưa hoàn tất và tải tăng đột biến khi nhiều máy khách phải bắt tay đầy đủ cùng lúc.

## 10. Thay chứng chỉ tác động thế nào đến phiên được khôi phục?

Session resumption là trường hợp đặc biệt quan trọng trong quá trình xoay vòng chứng chỉ. Kết nối mới được tạo nhưng có thể không trao đổi chứng chỉ mới. Nếu máy chủ chấp nhận ticket hoặc PSK được tạo trước khi chứng chỉ thay đổi, phiên có thể tiếp tục dùng ngữ cảnh xác thực cũ.

Ví dụ:

1. Máy khách kết nối tới máy chủ bằng full handshake và xác minh chứng chỉ `Cert-A`.
2. Sau khi bắt tay thành công, máy chủ cấp ticket hoặc thông tin khôi phục phiên.
3. Quản trị viên thay `Cert-A` bằng `Cert-B`.
4. Máy khách đóng kết nối cũ nhưng vẫn giữ ticket.
5. Máy khách mở kết nối mới và đề xuất khôi phục bằng ticket cũ.
6. Nếu máy chủ chấp nhận ticket, kết nối mới có thể được thiết lập mà không gửi `Cert-B` trong bắt tay khôi phục.

Kết quả là chứng chỉ mới đã được cài đặt nhưng máy khách chưa chắc đã nhìn thấy hoặc xác minh nó. Nếu mục tiêu thay chứng chỉ là loại bỏ ngay danh tính cũ, chỉ cập nhật tệp chứng chỉ là chưa đủ; cần quản lý cả trạng thái phiên và ticket.

Chứng chỉ hết hạn hoặc bị thu hồi cũng không nhất thiết tự động làm mọi ticket đã cấp trước đó mất hiệu lực. Cách xử lý phụ thuộc vào việc máy chủ lưu gì trong ticket, có kiểm tra trạng thái hiện tại khi khôi phục hay không, thời hạn ticket và chính sách triển khai. Để có hiệu lực thu hồi nhanh, cần thiết kế cơ chế vô hiệu hóa phiên hoặc buộc xác thực đầy đủ.

## 11. Khi nào cần buộc full handshake?

Buộc bắt tay đầy đủ có thể cần thiết khi danh tính, chứng chỉ hoặc chính sách tin cậy đã thay đổi theo cách mà phiên cũ không còn được phép kế thừa.

Các tình huống điển hình:

- Khóa riêng của máy chủ hoặc máy khách bị lộ hoặc nghi ngờ bị lộ.
- Chứng chỉ bị thu hồi do cấp sai, thay đổi quyền kiểm soát tên hoặc sự cố CA.
- Tổ chức cần chuyển sang chứng chỉ mới và muốn mọi bên xác minh chứng chỉ đó trước khi tiếp tục.
- Trust anchor, thuật toán, mục đích sử dụng hoặc chính sách xác thực thay đổi.
- Danh tính máy khách bị khóa, quyền bị thu hồi hoặc quan hệ tin cậy không còn hợp lệ.
- Ticket được cấp trước một sự kiện bảo mật cần bị vô hiệu hóa.

Các cơ chế có thể sử dụng gồm:

1. Xóa hoặc vô hiệu hóa session cache trên tất cả máy chủ có thể khôi phục phiên.
2. Xoay vòng hoặc thu hồi khóa bảo vệ session ticket để ticket cũ không còn được chấp nhận.
3. Giảm thời hạn ticket hoặc giới hạn tuổi tối đa của phiên được khôi phục.
4. Cập nhật chính sách để từ chối ticket gắn với chứng chỉ, danh tính hoặc phiên bản cấu hình cũ.
5. Đóng các kết nối đang mở và rút dần connection pool khi cần áp dụng thay đổi cho kết nối hiện tại.
6. Yêu cầu full handshake hoặc cơ chế xác thực lại phù hợp trước khi cấp quyền tiếp tục.

Không phải mọi thay đổi chứng chỉ đều cần vô hiệu hóa toàn bộ phiên. Nếu chứng chỉ mới chỉ là gia hạn định kỳ và khóa, danh tính, chính sách không thay đổi, tổ chức có thể cho phép một giai đoạn chuyển tiếp có giới hạn. Quyết định phải dựa trên mục tiêu bảo mật, không chỉ dựa vào việc triển khai chứng chỉ mới đã hoàn tất.

## 12. Thời hạn ticket và độ mới của xác thực

Ticket có thời hạn càng dài thì máy khách càng có thể khôi phục phiên dựa trên xác thực cũ lâu hơn. Điều này giảm số lần full handshake nhưng làm chậm thời điểm các thay đổi về chứng chỉ hoặc quyền được áp dụng.

Một chính sách session resumption nên xác định:

- Tuổi tối đa của ticket và thời gian tối đa từ lần xác thực đầy đủ gần nhất.
- Cách xử lý ticket khi chứng chỉ gốc hết hạn trước hoặc trong thời gian ticket còn hiệu lực.
- Cách vô hiệu hóa ticket khi chứng chỉ bị thu hồi hoặc khóa bị lộ.
- Việc ticket có ràng buộc với danh tính, tên máy chủ, ALPN, nhóm mật mã và cấu hình xác thực hay không.
- Cách xử lý khi máy chủ không còn trạng thái hoặc khóa ticket tương ứng.
- Sự khác nhau về chính sách giữa xác thực máy chủ thông thường và mTLS.
- Yêu cầu xác thực lại ở tầng ứng dụng khi quyền truy cập có thể thay đổi thường xuyên.

Không nên chỉ dựa vào `notAfter` của chứng chỉ để suy ra ticket sẽ tự hết hiệu lực cùng lúc. Ticket có thời hạn riêng và cơ chế chấp nhận riêng. Nếu chính sách yêu cầu phiên không được sống lâu hơn chứng chỉ gốc, hệ thống cần lưu hoặc ràng buộc thông tin thời hạn xác thực vào ticket và kiểm tra khi khôi phục.

## 13. 0-RTT và rủi ro phát lại

TLS 1.3 có thể cho phép gửi dữ liệu sớm (early data hoặc 0-RTT) cùng đề xuất khôi phục PSK. Cơ chế này giúp giảm độ trễ, nhưng dữ liệu 0-RTT có đặc tính bảo mật khác dữ liệu được gửi sau khi bắt tay hoàn tất.

Do dữ liệu sớm có thể bị phát lại trong một số điều kiện, ứng dụng không nên gửi thao tác có tác động không thể lặp an toàn, chẳng hạn chuyển tiền, tạo đơn hàng hoặc thay đổi trạng thái quan trọng, trừ khi có biện pháp chống phát lại phù hợp. Máy chủ và ứng dụng cần đánh giá tính idempotent, nonce, chống trùng lặp và chính sách chấp nhận early data.

0-RTT không có nghĩa chứng chỉ được xác minh lại. Dữ liệu sớm dựa trên PSK/ticket của phiên trước, nên vẫn kế thừa ngữ cảnh xác thực cũ. Nếu chứng chỉ hoặc quyền đã thay đổi và cần áp dụng ngay, máy chủ cần từ chối ticket/early data cũ hoặc yêu cầu một lần xác thực mới theo chính sách.

## 14. Triển khai thay chứng chỉ trong môi trường nhiều máy chủ

Trong cụm máy chủ, nhiều nút có thể cùng phục vụ một tên dịch vụ. Chứng chỉ, khóa riêng, session cache và khóa bảo vệ ticket có thể được phân phối hoặc chia sẻ giữa các nút. Nếu chỉ cập nhật một nút, máy khách có thể nhận chứng chỉ cũ tùy nút được chọn. Nếu chỉ xoay khóa ticket trên một nút nhưng các nút khác vẫn chấp nhận ticket cũ, phiên cũ vẫn có thể được khôi phục qua các nút đó.

Một kế hoạch chuyển đổi cần:

1. Xác định tất cả nút, vùng triển khai, proxy, bộ cân bằng tải và điểm kết thúc TLS đang sử dụng chứng chỉ cũ.
2. Phân phối chứng chỉ và khóa mới qua kênh bảo vệ, kiểm tra khớp cặp khóa và chuỗi chứng chỉ.
3. Cập nhật cấu hình lựa chọn chứng chỉ trên tất cả điểm kết thúc TLS.
4. Đồng bộ chính sách session ticket, khóa bảo vệ ticket và cache giữa các nút.
5. Quyết định thời điểm dừng cấp ticket cũ và thời điểm từ chối ticket cũ.
6. Theo dõi tỷ lệ full handshake, lỗi xác thực, độ trễ và tải CPU trong quá trình chuyển đổi.
7. Rút dần kết nối cũ hoặc đóng chúng theo mức độ khẩn cấp.
8. Xác minh sau triển khai rằng mọi nút đều trình chứng chỉ mới trong full handshake và không còn chấp nhận phiên cũ ngoài chính sách.

Nếu buộc tất cả máy khách bắt tay đầy đủ cùng lúc, tải CPU và độ trễ có thể tăng đột biến. Có thể triển khai theo đợt nếu không có sự cố khẩn cấp, nhưng không được kéo dài chấp nhận ticket cũ khi khóa đã bị xâm phạm hoặc chứng chỉ bị thu hồi vì lý do nghiêm trọng.

## 15. Ví dụ chính sách theo loại thay đổi

| Sự kiện | Kết nối đang mở | Session ticket/cache | Hành động thường cần cân nhắc |
|---|---|---|---|
| Gia hạn chứng chỉ định kỳ, cùng danh tính và khóa vẫn an toàn | Có thể cho phép hoàn tất trong thời gian drain đã định | Có thể chấp nhận trong khoảng chuyển tiếp có giới hạn | Triển khai chứng chỉ mới, kiểm tra full handshake và đặt thời hạn kết thúc phiên cũ |
| Thay khóa theo chu kỳ | Có thể tiếp tục tạm thời nếu chính sách cho phép | Cần quyết định ticket cũ có được kế thừa danh tính cũ hay không | Cài chứng chỉ mới, theo dõi chuyển đổi và vô hiệu hóa ticket cũ theo lịch |
| Chứng chỉ bị thu hồi do cấp sai hoặc danh tính không còn hợp lệ | Cần đóng hoặc hạn chế sớm theo mức độ rủi ro | Từ chối ticket gắn với chứng chỉ/danh tính bị ảnh hưởng | Buộc xác thực đầy đủ và kiểm tra trạng thái mới |
| Khóa riêng bị lộ | Cần ngắt hoặc cô lập kết nối bị ảnh hưởng theo kế hoạch ứng phó | Vô hiệu hóa session cache/ticket liên quan; xem xét khóa ticket nếu bị ảnh hưởng | Thu hồi chứng chỉ, thay khóa, triển khai mới và giám sát việc ngừng sử dụng khóa cũ |
| Thay trust anchor hoặc chính sách xác thực | Kết nối cũ có thể vẫn mang trạng thái tin cậy trước thay đổi | Ticket cũ có thể tiếp tục kế thừa quyết định cũ | Đánh giá phạm vi ảnh hưởng, buộc full handshake hoặc tái xác thực khi cần |

## 16. Những lỗi thường gặp

- **Cho rằng thay tệp chứng chỉ sẽ làm mới mọi kết nối:** kết nối TLS đang mở tiếp tục dùng trạng thái đã thương lượng cho tới khi đóng hoặc bị buộc ngắt.
- **Cho rằng kết nối mới luôn nhận chứng chỉ mới:** session resumption có thể tạo kết nối mới mà không trao đổi lại chứng chỉ.
- **Nhầm connection reuse với session resumption:** một trường hợp dùng lại kết nối hiện có; trường hợp kia tạo kết nối mới và khôi phục bí mật phiên.
- **Cho rằng chứng chỉ hết hạn tự động vô hiệu hóa mọi ticket:** ticket có thời hạn và chính sách riêng; máy chủ cần kiểm tra hoặc vô hiệu hóa theo yêu cầu.
- **Chỉ cập nhật chứng chỉ trên một nút:** các nút khác hoặc proxy có thể vẫn trình chứng chỉ cũ hoặc chấp nhận ticket cũ.
- **Xoay khóa ticket không đồng bộ:** một số nút tiếp tục chấp nhận ticket cũ nếu vẫn giữ khóa bảo vệ hoặc trạng thái cache cũ.
- **Không tính tới mTLS:** danh tính máy khách có thể được kế thừa từ phiên gốc khi khôi phục; cần chính sách cho thay đổi tài khoản và thu hồi chứng chỉ.
- **Coi 0-RTT như dữ liệu sau bắt tay:** dữ liệu sớm có rủi ro phát lại và cần giới hạn thao tác được phép.
- **Buộc full handshake mà không theo dõi tải:** lượng bắt tay tăng có thể gây quá tải hoặc tăng độ trễ.
- **Không xác minh sau triển khai:** cần kiểm tra chứng chỉ được trình trên mọi nút, ticket cũ bị xử lý đúng và kết nối mới thực hiện đúng phương thức xác thực.

## 17. Danh sách rà soát khi thay đổi chứng chỉ

Trước và sau khi thay chứng chỉ, hãy xác nhận:

- Chứng chỉ nào được thay, khóa riêng có thay hay không và lý do thay đổi là gì?
- Có bao nhiêu điểm kết thúc TLS đang dùng chứng chỉ cũ?
- Kết nối đang mở và connection pool có thời gian sống tối đa bao lâu?
- Hệ thống dùng session ID, session ticket, PSK resumption hay nhiều cơ chế cùng lúc?
- Ticket có thời hạn bao lâu và danh tính/chứng chỉ gốc được ràng buộc thế nào?
- Session cache hoặc khóa bảo vệ ticket có được chia sẻ giữa các nút không?
- Khi chứng chỉ bị thu hồi hoặc khóa bị lộ, cơ chế nào vô hiệu hóa ticket và đóng kết nối cũ?
- mTLS có được sử dụng không; danh tính máy khách được xử lý ra sao khi khôi phục phiên?
- Có sử dụng 0-RTT không; các thao tác có thể phát lại đã được giới hạn chưa?
- Việc buộc full handshake có được triển khai theo đợt và theo dõi tải không?
- Sau triển khai, đã xác minh full handshake trình chứng chỉ mới và ticket cũ bị chấp nhận/từ chối đúng chính sách chưa?
- Các quyền truy cập ở tầng ứng dụng có được kiểm tra lại khi danh tính hoặc quyền thay đổi không?

Khôi phục phiên và tái sử dụng kết nối giúp TLS giảm độ trễ, nhưng cũng kéo dài ảnh hưởng của trạng thái xác thực đã thiết lập trước đó. Connection reuse tiếp tục dùng chính kết nối cũ; session resumption tạo kết nối mới nhưng thường dựa trên bí mật và danh tính của phiên gốc mà không trao đổi lại chứng chỉ. Vì vậy, thay chứng chỉ cần được quản lý cùng thời hạn kết nối, session cache, ticket, PSK, trạng thái thu hồi và chính sách tái xác thực. Khi cần áp dụng thay đổi tin cậy ngay, phải có cơ chế chủ động vô hiệu hóa phiên cũ và xác minh rằng mọi điểm kết thúc TLS đều tuân theo chính sách mới.
