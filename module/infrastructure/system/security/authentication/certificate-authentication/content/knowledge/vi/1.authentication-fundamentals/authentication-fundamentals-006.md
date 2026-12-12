# Mô hình đe dọa và điều kiện để tin cậy một danh tính

Xác thực bằng chứng chỉ số thường được mô tả ngắn gọn là kiểm tra chữ ký của một tổ chức phát hành chứng chỉ. Cách mô tả đó chưa đủ để quyết định có nên tin một danh tính hay không. Chữ ký hợp lệ chỉ cho biết chứng chỉ được ký bởi khóa của một bên phát hành; hệ thống còn phải xác định bên phát hành có nằm trong chính sách tin cậy hay không, chứng chỉ có đại diện đúng danh tính đang cần xác thực hay không, khóa riêng tương ứng có đang được bên kết nối kiểm soát hay không, và danh tính đó có đủ điều kiện trong bối cảnh hiện tại hay không.

Một quyết định tin cậy tốt bắt đầu từ mô hình đe dọa: tài sản nào cần bảo vệ, ai có thể tấn công, họ có khả năng gì, và hệ thống sẽ chấp nhận rủi ro nào. Sau đó, chính sách xác thực chuyển các giả định ấy thành những điều kiện kiểm tra cụ thể. Bài học này trình bày các điều kiện đó ở mức khái niệm, áp dụng cho chứng chỉ máy chủ, chứng chỉ người dùng, thiết bị và dịch vụ trong nhiều môi trường khác nhau.

## 1. Chứng chỉ chứng minh điều gì?

Chứng chỉ số là một cấu trúc dữ liệu được ký số, thường chứa khóa công khai, thông tin định danh của chủ thể, thông tin về bên phát hành, khoảng thời gian hiệu lực và các giới hạn sử dụng. Trong mô hình PKI, bên phát hành chứng chỉ (CA) dùng khóa ký của mình để xác nhận mối liên hệ giữa khóa công khai và danh tính hoặc thuộc tính được ghi trong chứng chỉ.

Chứng chỉ không chứa khóa riêng của chủ thể. Khóa riêng phải được giữ bí mật bởi chủ thể hoặc hệ thống được ủy quyền sử dụng khóa. Khi xác thực diễn ra, bên chứng minh danh tính phải thực hiện một thao tác mật mã cho thấy họ kiểm soát khóa riêng tương ứng với khóa công khai trong chứng chỉ. Trong một giao thức bắt tay an toàn, thao tác này thường gắn với dữ liệu mới của phiên kết nối để tránh việc chỉ phát lại một bằng chứng cũ.

Vì vậy, cần tách biệt ba mệnh đề:

1. **Chứng chỉ hợp lệ về mặt mật mã:** chữ ký và cấu trúc của chứng chỉ có thể được xác minh theo khóa phát hành tương ứng.
2. **Chứng chỉ được tin cậy theo chính sách:** chuỗi chứng chỉ dẫn đến một điểm tin cậy mà bên xác thực đã cấu hình hoặc chấp nhận, và đáp ứng các giới hạn của chính sách.
3. **Bên kết nối thực sự kiểm soát khóa và đại diện đúng danh tính cần xác thực:** bên đó chứng minh quyền kiểm soát khóa riêng, còn danh tính trong chứng chỉ khớp với mục tiêu xác thực.

Một chứng chỉ có chữ ký hợp lệ nhưng được phát hành bởi CA không được tin cậy không đủ điều kiện. Một chứng chỉ được ký bởi CA đáng tin nhưng mang tên dịch vụ khác cũng không xác thực được dịch vụ đang kết nối. Và ngay cả khi mọi kiểm tra chứng chỉ đều đạt, hệ thống vẫn cần bằng chứng bên kết nối kiểm soát khóa riêng.

## 2. Xây dựng mô hình đe dọa

Mô hình đe dọa mô tả cách một đối thủ có thể làm sai lệch quyết định xác thực hoặc chiếm quyền sử dụng danh tính. Mục tiêu không phải liệt kê mọi khả năng tưởng tượng, mà xác định các đường tấn công có ý nghĩa đối với hệ thống và những giả định cần được bảo vệ.

### Tài sản cần bảo vệ

- **Danh tính:** tên miền, tên dịch vụ, tài khoản, thiết bị, người dùng hoặc workload mà hệ thống cần nhận diện.
- **Khóa riêng:** bằng chứng mật mã cho phép chủ thể chứng minh quyền kiểm soát danh tính.
- **Quyền truy cập:** dữ liệu, API, phiên làm việc và hành động được cấp sau khi xác thực.
- **Cấu hình tin cậy:** trust store, CA gốc, chính sách phát hành, ánh xạ danh tính và quy tắc thu hồi.
- **Tính toàn vẹn của phiên:** dữ liệu bắt tay, thông tin định danh và nội dung trao đổi sau xác thực.

### Ranh giới tin cậy

Một hệ thống xác thực bằng chứng chỉ thường có nhiều miền tin cậy:

- Chủ thể sở hữu hoặc sử dụng khóa riêng.
- CA phát hành và các CA trung gian trong chuỗi chứng chỉ.
- Bên xác thực quyết định trust anchor và chính sách chấp nhận.
- Hệ thống phân phối trust store, chứng chỉ, thông tin thu hồi và cấu hình.
- Mạng truyền tải và các thiết bị đầu cuối tham gia phiên kết nối.
- Hệ thống cấp quyền sử dụng kết quả xác thực để cho phép hoặc từ chối hành động.

Không nên mặc định tất cả các miền này có cùng mức tin cậy. Ví dụ, một CA công cộng có thể được chấp nhận để xác thực tên miền trên Internet, trong khi danh tính workload nội bộ chỉ được chấp nhận nếu chuỗi chứng chỉ bắt nguồn từ CA riêng của tổ chức và tuân thủ chính sách cấp phát nội bộ.

### Năng lực của đối thủ

Khi phân tích, hãy xác định đối thủ có thể nghe lén, sửa đổi hoặc chuyển hướng lưu lượng; kiểm soát một tên miền hoặc tài khoản; đánh cắp chứng chỉ; lấy được khóa riêng; làm gián đoạn dịch vụ kiểm tra thu hồi; hoặc tác động đến máy khách, máy chủ hay hệ thống phát hành. Một đối thủ chỉ quan sát mạng có năng lực khác với đối thủ đã chiếm quyền quản trị thiết bị đầu cuối hoặc CA.

### Những tình huống tấn công thường gặp

| Tình huống | Mục tiêu của đối thủ | Hệ quả nếu kiểm tra không đầy đủ |
|---|---|---|
| Giả mạo máy chủ trung gian | Đưa bên xác thực đến máy chủ do đối thủ kiểm soát | Người dùng gửi dữ liệu hoặc thông tin xác thực cho sai máy chủ |
| Chứng chỉ cấp sai danh tính | Có chứng chỉ mang tên của một chủ thể khác | Đối thủ có thể vượt qua bước kiểm tra tên nếu chỉ kiểm tra chữ ký CA |
| CA hoặc khóa CA bị xâm phạm | Tạo chứng chỉ giả có chuỗi chữ ký hợp lệ | Nhiều danh tính có thể bị giả mạo trong phạm vi CA bị ảnh hưởng |
| Khóa riêng của chủ thể bị đánh cắp | Đóng giả chủ thể hợp lệ | Chứng chỉ vẫn hợp lệ dù người đang dùng khóa không phải chủ thể dự kiến |
| Chứng chỉ hết hạn hoặc đã bị thu hồi | Tiếp tục dùng một thông tin xác thực không còn được chấp nhận | Danh tính đã mất quyền sử dụng vẫn được xác thực |
| Trust store bị thay đổi | Thêm CA do đối thủ kiểm soát hoặc loại bỏ CA hợp lệ | Quyết định tin cậy bị chuyển hướng bởi cấu hình |
| Hạ cấp thuật toán hoặc giao thức | Ép hai bên dùng cơ chế yếu hơn | Kẻ tấn công có thêm cơ hội giả mạo hoặc phá vỡ bảo vệ |
| Đầu cuối bị xâm nhập | Dùng chính phiên hoặc khóa của đầu cuối hợp lệ | Xác thực thành công nhưng chủ thể hợp lệ không còn kiểm soát hành động |
| Phát lại bằng chứng cũ | Tái sử dụng thông điệp xác thực đã quan sát | Một phiên mới có thể bị nhầm là phiên đã xác thực |

Mô hình đe dọa nên ghi rõ phạm vi. Chẳng hạn, nếu khóa riêng được bảo vệ trong phần cứng chống trích xuất, rủi ro lấy cắp khóa có thể giảm; nhưng phần mềm độc hại vẫn có thể yêu cầu thiết bị ký dữ liệu nếu nó chiếm quyền sử dụng thiết bị. Một biện pháp bảo vệ giải quyết một năng lực tấn công cụ thể, không loại bỏ mọi rủi ro liên quan.

## 3. Chuỗi tin cậy và trust anchor

Chứng chỉ của chủ thể thường được xác minh thông qua một chuỗi chứng chỉ. Chứng chỉ cuối (leaf certificate) được CA trung gian ký; CA trung gian có thể được một CA cấp cao hơn ký; quá trình tiếp tục cho đến khi tìm được một trust anchor được bên xác thực cấu hình hoặc chấp nhận.

Trust anchor là điểm bắt đầu tin cậy của bên xác thực, thường là chứng chỉ gốc hoặc khóa công khai gốc được cài đặt qua một kênh quản trị đáng tin cậy. Một chứng chỉ gốc tự ký không tự trở nên đáng tin chỉ vì chữ ký của chính nó hợp lệ. Niềm tin vào trust anchor đến từ cách nó được lựa chọn, phân phối, kiểm soát và cập nhật.

```text
Danh tính đang kết nối
        |
        v
Chứng chỉ chủ thể (leaf)
        |
        v
CA trung gian
        |
        v
CA cấp cao hơn (nếu có)
        |
        v
Trust anchor được bên xác thực chấp nhận
        |
        v
Chính sách tin cậy và kiểm tra danh tính
        |
        v
Chấp nhận hoặc từ chối
```

Việc xây dựng đường dẫn chứng chỉ cần kiểm tra chữ ký ở từng liên kết, thời hạn hiệu lực, ràng buộc CA, giới hạn đường dẫn và các chính sách áp dụng. Một chứng chỉ trung gian phải được phép phát hành chứng chỉ khác; một chứng chỉ chủ thể phải được dùng đúng mục đích được cho phép. Không phải mọi chứng chỉ có thể nối chữ ký với nhau đều tạo thành một đường dẫn được chấp nhận.

Các điểm cần xác minh gồm:

- Trust anchor nằm trong tập tin cậy của đúng ứng dụng hoặc môi trường đang xác thực.
- Chữ ký của từng chứng chỉ trong đường dẫn hợp lệ theo khóa của bên phát hành.
- Các chứng chỉ CA trung gian được đánh dấu và giới hạn đúng vai trò CA.
- Các ràng buộc về tên, chính sách chứng chỉ và độ dài đường dẫn được tuân thủ nếu có.
- Chứng chỉ chủ thể không được dùng để phát hành chứng chỉ khác nếu không được ủy quyền.
- Đường dẫn kết thúc ở trust anchor được phép cho mục tiêu xác thực hiện tại.

Một hệ thống có thể có nhiều trust anchor. Việc thêm CA vào trust store mở rộng miền danh tính mà hệ thống có thể chấp nhận, do đó phải được quản lý như một thay đổi bảo mật. Không nên thêm một CA chỉ để làm cho lỗi kết nối biến mất mà không xác minh nguồn gốc và phạm vi phát hành của CA đó.

## 4. Xác minh chứng chỉ có đại diện đúng danh tính không

Chữ ký hợp lệ xác nhận chứng chỉ được ký bởi khóa phát hành, nhưng không tự xác nhận rằng chứng chỉ phù hợp với mục tiêu đang kết nối. Bên xác thực phải so sánh danh tính mong đợi với danh tính được chứng chỉ thể hiện theo đúng quy tắc của loại danh tính đó.

Với chứng chỉ máy chủ, danh tính thường được kiểm tra bằng tên DNS hoặc địa chỉ IP trong Subject Alternative Name (SAN). Tên mà bên gọi yêu cầu phải khớp với một danh tính được chứng chỉ cho phép. Việc chỉ kiểm tra trường Subject Common Name theo quy tắc cũ có thể không đáp ứng chính sách hiện đại. Với chứng chỉ người dùng, thiết bị hoặc workload, định danh có thể là URI, mã định danh tổ chức, địa chỉ thư điện tử hoặc một thuộc tính được profile chứng chỉ cho phép; hệ thống phải quy định chính xác thuộc tính nào có ý nghĩa.

Không nên so khớp danh tính bằng các phép chuẩn hóa tùy tiện. Cần xác định rõ cách xử lý chữ hoa/chữ thường, dấu chấm cuối tên miền, tên quốc tế hóa, địa chỉ IP, wildcard và bí danh. Wildcard chỉ nên được chấp nhận theo quy tắc phạm vi cụ thể; không được coi một tên miền gốc và mọi tên miền con là tương đương nếu chính sách không cho phép.

Với chứng chỉ client hoặc workload, xác minh tên trong chứng chỉ mới chỉ là bước đầu. Bên xác thực thường cần ánh xạ danh tính chứng chỉ sang một thực thể nội bộ đã biết, chẳng hạn tài khoản, dịch vụ hoặc thiết bị đã đăng ký. Ánh xạ phải tránh nhầm lẫn giữa các định danh trùng, bí danh cũ và danh tính thuộc các tenant khác nhau.

Ví dụ, nếu một dịch vụ cần kết nối đến `payments.example.internal`, chứng chỉ máy chủ phải được xác minh cho chính tên đó theo chính sách tên của giao thức. Một chứng chỉ hợp lệ cho `reports.example.internal` không thể được chấp nhận chỉ vì cùng do một CA phát hành. Ngược lại, chứng chỉ của một workload client có thể chứa một URI định danh; máy chủ cần kiểm tra URI đó thuộc namespace được phép và ánh xạ đúng đến workload được cấp quyền.

## 5. Chứng minh quyền kiểm soát khóa riêng

Chứng chỉ công khai có thể được sao chép và phân phối. Chỉ có bản sao chứng chỉ không chứng minh người đang kết nối là chủ thể hợp lệ. Bên kết nối phải chứng minh họ có thể sử dụng khóa riêng tương ứng với khóa công khai trong chứng chỉ.

Trong một giao thức bắt tay, bên xác thực gửi hoặc tham gia tạo dữ liệu mới cho phiên. Bên chứng minh danh tính dùng khóa riêng để ký hoặc thực hiện phép toán mật mã được giao thức quy định. Bên còn lại kiểm tra bằng khóa công khai trong chứng chỉ. Bằng chứng cần gắn với phiên hiện tại, danh tính hai bên và các tham số giao thức để ngăn phát lại hoặc chuyển bằng chứng sang một phiên khác.

Các câu hỏi cần đặt ra:

- Thử thách hoặc dữ liệu được ký có đủ mới và gắn với phiên hiện tại không?
- Bằng chứng có ràng buộc với đúng chứng chỉ và đúng danh tính đang xác minh không?
- Giao thức có bảo vệ tính toàn vẹn của quá trình thương lượng thuật toán và tham số phiên không?
- Bên xác thực có kiểm tra bằng chứng trước khi cấp quyền hoặc gửi dữ liệu nhạy cảm không?
- Khóa riêng có được giữ trong phạm vi chủ thể được phép sử dụng không?

Nếu khóa riêng bị sao chép, kẻ tấn công có thể tạo bằng chứng mật mã hợp lệ. Từ góc nhìn của giao thức, chữ ký vẫn xác minh được; vì thế hệ thống không thể phân biệt chủ thể thật và người đang giữ bản sao khóa chỉ bằng chứng chỉ. Đây là lý do cần bảo vệ khóa riêng, giám sát việc sử dụng khóa, giới hạn quyền truy cập và có quy trình thu hồi hoặc thay thế khi nghi ngờ khóa bị lộ.

Khóa riêng có thể được bảo vệ bằng kho khóa của hệ điều hành, thiết bị phần cứng bảo mật, TPM, HSM hoặc cơ chế tương đương tùy môi trường. Việc dùng phần cứng không tự giải quyết mọi rủi ro: quyền gọi thao tác ký, khả năng trích xuất, sao lưu, khôi phục, kiểm soát quản trị và giám sát vẫn cần được xem xét.

## 6. Kiểm tra hiệu lực, mục đích và trạng thái thu hồi

Một chứng chỉ được ký bởi CA đáng tin và có danh tính khớp vẫn có thể không còn được chấp nhận. Bên xác thực phải kiểm tra các điều kiện thời gian và phạm vi sử dụng.

### Thời hạn hiệu lực

Chứng chỉ có thời điểm bắt đầu và kết thúc hiệu lực. Thời điểm xác thực phải nằm trong khoảng này theo quy tắc của hệ thống. Đồng hồ của máy xác thực cần được đồng bộ và được bảo vệ; đồng hồ sai có thể khiến chứng chỉ hết hạn vẫn được chấp nhận hoặc chứng chỉ mới bị từ chối. Không nên kéo dài thời hạn bằng cách bỏ qua lỗi thời gian.

### Mục đích sử dụng

Key Usage và Extended Key Usage (EKU), cùng các ràng buộc profile liên quan, giới hạn cách dùng chứng chỉ và khóa. Chứng chỉ được cấp cho mục đích ký tài liệu không mặc nhiên được dùng để xác thực máy chủ. Chứng chỉ CA cũng có những điều kiện khác với chứng chỉ chủ thể cuối. Bên xác thực cần yêu cầu đúng mục đích và từ chối chứng chỉ thiếu hoặc không phù hợp với mục đích đó theo chính sách.

### Thu hồi

CA hoặc hệ thống quản lý chứng chỉ có thể thu hồi chứng chỉ trước ngày hết hạn, ví dụ khi khóa riêng bị lộ, chủ thể không còn thuộc tổ chức, chứng chỉ được cấp sai hoặc dịch vụ ngừng hoạt động. Các cơ chế phổ biến để phân phối trạng thái thu hồi gồm Certificate Revocation List (CRL) và Online Certificate Status Protocol (OCSP). Giao thức và môi trường triển khai quyết định cách truy vấn, lưu cache và xử lý khi không thể lấy được trạng thái.

Không thể kết luận một chứng chỉ còn an toàn chỉ vì nó chưa hết hạn. Cần xác định chính sách khi trạng thái thu hồi không truy cập được:

| Chính sách khi không lấy được trạng thái | Hành vi | Đánh đổi |
|---|---|---|
| Fail closed | Từ chối xác thực khi không thể xác minh trạng thái theo yêu cầu | Giảm nguy cơ chấp nhận chứng chỉ đã thu hồi, nhưng có thể làm gián đoạn khi dịch vụ trạng thái lỗi |
| Fail open | Tiếp tục theo các kiểm tra còn lại | Tăng khả năng sẵn sàng, nhưng có thể chấp nhận chứng chỉ đã thu hồi trong thời gian không kiểm tra được |
| Cache có giới hạn | Dùng trạng thái đã nhận trước đó trong khoảng thời gian xác định | Giảm phụ thuộc tức thời vào mạng, nhưng có độ trễ giữa thời điểm thu hồi và thời điểm cache hết hạn |

Không có lựa chọn duy nhất phù hợp cho mọi hệ thống. Chính sách cần dựa trên mức nhạy cảm của tài nguyên, thời gian chấp nhận rủi ro, yêu cầu sẵn sàng và khả năng vận hành của hạ tầng thu hồi. Với hệ thống có rủi ro cao, cần đánh giá kỹ việc tiếp tục chấp nhận khi không thể kiểm tra trạng thái.

## 7. Thuật toán, giao thức và cấu hình cũng thuộc miền tin cậy

Một chuỗi chứng chỉ có thể hợp lệ theo chữ ký nhưng dùng thuật toán không còn đáp ứng chính sách bảo mật. Bên xác thực cần áp dụng ngưỡng chấp nhận cho thuật toán chữ ký, kích thước khóa, loại khóa, tham số mật mã và giao thức. Chính sách này cần được cập nhật khi tiêu chuẩn hoặc mức an toàn thay đổi.

Giao thức bắt tay phải bảo vệ việc thương lượng thuật toán và tham số. Nếu đối thủ có thể sửa thông điệp thương lượng mà không bị phát hiện, họ có thể tìm cách ép hai bên dùng cơ chế yếu hơn hoặc làm sai ngữ cảnh của bằng chứng khóa. Cần sử dụng giao thức đã được phân tích, cấu hình phiên bản an toàn và tránh tự thiết kế giao thức xác thực riêng khi không có chuyên môn và đánh giá mật mã phù hợp.

Cấu hình tin cậy cũng là tài sản nhạy cảm. Trust store, danh sách CA được phép, chính sách tên, cấu hình thu hồi, đồng hồ hệ thống và ánh xạ danh tính đều có thể làm thay đổi quyết định. Những thay đổi này cần có kiểm soát truy cập, phê duyệt, ghi nhận và khả năng kiểm toán. Một cấu hình sai có thể vô hiệu hóa toàn bộ lợi ích của việc dùng chứng chỉ.

## 8. Từ xác thực danh tính đến cấp quyền

Xác thực trả lời câu hỏi “đối tượng nào đang tham gia?”. Cấp quyền trả lời “đối tượng đó được phép làm gì?”. Hai bước liên quan nhưng không thay thế nhau.

Sau khi xác thực chứng chỉ thành công, hệ thống thường ánh xạ thông tin chứng chỉ thành danh tính nội bộ rồi đánh giá chính sách truy cập. Ví dụ, chứng chỉ của một dịch vụ có thể chứng minh workload `billing-worker` đang kết nối. Kết quả đó không có nghĩa workload được đọc mọi dữ liệu; nó chỉ được phép thực hiện các hành động được gán cho danh tính ấy trong phạm vi môi trường và tài nguyên tương ứng.

Chính sách cấp quyền nên áp dụng nguyên tắc quyền tối thiểu, ràng buộc theo tài nguyên, hành động, môi trường, tenant và trạng thái vòng đời của danh tính. Khi chứng chỉ được gia hạn, thay khóa hoặc thay CA, ánh xạ danh tính cần giữ được tính liên tục có kiểm soát, tránh vô tình cấp quyền cho một chủ thể khác chỉ vì thuộc tính tên giống nhau.

Một quyết định truy cập hoàn chỉnh có thể được mô hình hóa như sau:

```text
Chứng chỉ được trình ra
        |
        v
Xây dựng và xác minh chuỗi đến trust anchor
        |
        v
Kiểm tra thời hạn, mục đích, thuật toán, thu hồi
        |
        v
So khớp danh tính mong đợi
        |
        v
Xác minh quyền kiểm soát khóa riêng trong phiên
        |
        v
Ánh xạ sang danh tính nội bộ
        |
        v
Đánh giá chính sách cấp quyền
        |
        v
Cho phép hoặc từ chối hành động
```

Nếu bất kỳ bước bắt buộc nào thất bại, hệ thống cần xử lý theo chính sách đã công bố. Không nên biến một lỗi xác thực thành một danh tính mặc định có quyền cao hoặc cho phép tiếp tục mà không ghi nhận lý do.

## 9. Ví dụ áp dụng theo bối cảnh

| Bối cảnh | Danh tính cần xác thực | Điều kiện bổ sung quan trọng |
|---|---|---|
| Máy khách truy cập website | Tên máy chủ mà người dùng yêu cầu | SAN khớp tên, chuỗi đến CA được tin cậy, chứng chỉ phù hợp mục đích máy chủ và khóa được chứng minh trong phiên |
| Dịch vụ gọi dịch vụ bằng mutual TLS | Danh tính máy khách và máy chủ | Cả hai bên xác minh chứng chỉ của bên kia; danh tính client được ánh xạ sang workload hoặc tài khoản được phép |
| Thiết bị tham gia mạng doanh nghiệp | Danh tính thiết bị đã đăng ký | Chứng chỉ gắn với hồ sơ thiết bị, khóa được bảo vệ, trạng thái thiết bị và chứng chỉ còn được chấp nhận |
| Người dùng sử dụng chứng chỉ cá nhân | Danh tính người dùng | Ràng buộc danh tính với quy trình cấp phát đã xác minh, bảo vệ khóa, kiểm soát mất thiết bị và thu hồi khi thay đổi trạng thái |
| Hệ thống nội bộ dùng CA riêng | Dịch vụ hoặc workload trong namespace tổ chức | Trust anchor được phân phối có kiểm soát, profile phát hành giới hạn, tên và quyền được ánh xạ đúng môi trường |

Các bối cảnh này dùng cùng nguyên tắc PKI nhưng không nhất thiết dùng cùng trust store hoặc cùng chính sách. Chấp nhận CA công cộng cho máy chủ Internet không đồng nghĩa phải chấp nhận CA đó cho danh tính máy khách nội bộ. Chính sách cần phản ánh đúng ranh giới tổ chức và mục tiêu xác thực.

## 10. Quy trình ra quyết định tin cậy

Khi một chứng chỉ được trình ra, bên xác thực có thể đánh giá theo trình tự sau:

1. **Xác định mục tiêu:** đang xác thực máy chủ, người dùng, thiết bị hay workload nào; định danh mong đợi đến từ đâu?
2. **Xây dựng đường dẫn:** tìm chuỗi chứng chỉ hợp lệ đến trust anchor được phép cho mục tiêu này.
3. **Xác minh mật mã:** kiểm tra chữ ký, cấu trúc, ràng buộc CA và chính sách thuật toán trên toàn đường dẫn.
4. **Kiểm tra phạm vi:** xác minh thời hạn, Key Usage, EKU, tên, chính sách chứng chỉ và các giới hạn liên quan.
5. **Kiểm tra trạng thái:** đánh giá thu hồi theo chính sách, kể cả hành vi khi dịch vụ trạng thái không khả dụng.
6. **Xác minh chủ thể đang kết nối:** yêu cầu bằng chứng kiểm soát khóa riêng gắn với phiên hiện tại.
7. **Ánh xạ danh tính:** chuyển định danh trong chứng chỉ thành thực thể nội bộ đúng namespace và tenant.
8. **Cấp quyền riêng biệt:** đánh giá hành động yêu cầu theo chính sách truy cập, quyền tối thiểu và trạng thái danh tính.
9. **Ghi nhận và giám sát:** lưu kết quả, lý do từ chối, thay đổi trust store, sự kiện cấp phát, gia hạn, thu hồi và sử dụng khóa theo yêu cầu kiểm toán.

Không phải hệ thống nào cũng thực hiện các bước bằng cùng một thành phần hoặc cùng thời điểm. Tuy nhiên, trách nhiệm của từng bước phải rõ ràng và có thể kiểm tra. Khi xác thực thất bại, thông tin chẩn đoán nên đủ để vận hành điều tra nhưng không tiết lộ dữ liệu nhạy cảm hoặc tạo điều kiện cho đối thủ dò cấu hình nội bộ.

## 11. Những câu hỏi cần trả lời trong một mô hình đe dọa

Trước khi đưa xác thực bằng chứng chỉ vào vận hành, nhóm thiết kế nên có câu trả lời cụ thể cho các câu hỏi sau:

- Tài sản và hành động nào cần bảo vệ bằng danh tính chứng chỉ?
- Danh tính nào được chấp nhận, và ai có thẩm quyền xác nhận mối liên hệ giữa danh tính với khóa công khai?
- Trust anchor được phân phối và cập nhật qua kênh nào? Ai có thể thêm hoặc xóa CA?
- Đối thủ có thể kiểm soát DNS, mạng, tài khoản, endpoint, CA hay hệ thống quản lý khóa ở mức nào?
- Hệ thống kiểm tra đúng danh tính mong đợi bằng thuộc tính nào và quy tắc so khớp ra sao?
- Bằng chứng kiểm soát khóa có gắn với phiên hiện tại và chống phát lại không?
- Khi khóa bị lộ, thiết bị mất, nhân sự rời tổ chức hoặc workload bị xóa, chứng chỉ và quyền được thu hồi nhanh đến mức nào?
- Nếu CRL hoặc OCSP không truy cập được, hệ thống fail open, fail closed hay dùng cache trong giới hạn nào?
- Ai chịu trách nhiệm gia hạn, luân chuyển khóa, kiểm tra thời hạn và xử lý chứng chỉ cấp sai?
- Kết quả xác thực được ánh xạ sang quyền nào, và làm sao bảo đảm xác thực thành công không dẫn đến quyền vượt mức?
- Có log và cảnh báo cho việc phát hành bất thường, thay đổi trust store, lỗi xác minh lặp lại và sử dụng khóa bất thường không?

Nếu không trả lời được một câu hỏi có ảnh hưởng trực tiếp đến ranh giới tin cậy, cần ghi nhận đó là giả định hoặc khoảng trống thiết kế. Không nên che giấu khoảng trống bằng cách mở rộng tập CA được tin cậy hoặc bỏ qua một bước xác minh.

## 12. Kết luận thực hành

Chỉ nên tin một danh tính dựa trên chứng chỉ khi có đủ căn cứ rằng đường dẫn chứng chỉ kết thúc ở trust anchor được chấp nhận; mọi chữ ký, giới hạn CA và thuật toán đều đạt chính sách; chứng chỉ còn hiệu lực, chưa bị thu hồi theo quy tắc áp dụng và được cấp cho đúng mục đích; danh tính trong chứng chỉ khớp với mục tiêu xác thực; bên kết nối chứng minh quyền kiểm soát khóa riêng trong phiên hiện tại; và kết quả được ánh xạ sang danh tính nội bộ đúng trước khi cấp quyền.

Mô hình đe dọa giúp quyết định mức kiểm tra cần thiết, cách bảo vệ khóa, cách vận hành thu hồi và cách phản ứng khi một miền tin cậy bị xâm phạm. Chứng chỉ là một phần của hệ thống xác thực. Mức tin cậy cuối cùng phụ thuộc vào toàn bộ chuỗi phát hành, phân phối, xác minh, quản lý khóa, cấu hình và cấp quyền trong suốt vòng đời danh tính.
