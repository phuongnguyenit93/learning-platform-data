# Chứng minh sở hữu khóa và ràng buộc chữ ký với phiên bắt tay

Trong xác thực chứng chỉ của TLS, việc máy chủ gửi một chứng chỉ hợp lệ vẫn chưa đủ để chứng minh máy chủ đang kết nối chính là chủ thể kiểm soát khóa riêng tương ứng. Chứng chỉ có thể được sao chép và công khai; bất kỳ bên nào cũng có thể gửi bản sao đó. Vì vậy, giao thức cần một bằng chứng mới được tạo cho phiên kết nối hiện tại để chứng minh bên gửi đang nắm quyền sử dụng khóa riêng.

TLS 1.3 thực hiện việc này bằng thông điệp **CertificateVerify**. Máy chủ dùng khóa riêng tương ứng với khóa công khai trong chứng chỉ để ký dữ liệu gắn với transcript của phiên bắt tay. Máy khách dùng khóa công khai trong chứng chỉ để kiểm tra chữ ký. Vì dữ liệu được ký phụ thuộc vào chính phiên bắt tay, chữ ký không thể được lấy từ một phiên cũ rồi dùng lại cho một phiên khác.

Hai việc cần được kiểm tra riêng:

- **Xác minh chứng chỉ:** xác định khóa công khai được liên kết với danh tính nào và đường dẫn chứng chỉ có được tin cậy không.
- **Chứng minh sở hữu khóa:** xác định bên đang kết nối có thể thực hiện thao tác cần khóa riêng tương ứng trong phiên hiện tại không.

Bài học này giải thích vai trò của CertificateVerify, cách chữ ký được ràng buộc với transcript TLS, sự khác nhau giữa chữ ký chứng chỉ và chữ ký bắt tay, cùng các điều kiện cần kiểm tra khi xác thực máy chủ hoặc máy khách. Nội dung tập trung vào cơ chế bảo mật chung, không phụ thuộc ngôn ngữ lập trình hay nền tảng triển khai.

## 1. Vì sao gửi chứng chỉ chưa chứng minh được quyền sở hữu khóa?

Chứng chỉ X.509 thường chứa danh tính được khai báo, khóa công khai của chủ thể, thời hạn, mục đích sử dụng và chữ ký của tổ chức phát hành. Chứng chỉ không chứa khóa riêng tương ứng. Vì chứng chỉ là dữ liệu công khai, nó có thể được tải xuống, sao chép hoặc chuyển tiếp.

Giả sử một máy khách kết nối đến dịch vụ có chứng chỉ cho tên DNS `service.example`. Một bên trung gian có thể sao chép chứng chỉ đó và gửi lại cho máy khách. Nếu máy khách chỉ kiểm tra rằng chứng chỉ có chữ ký CA hợp lệ mà không yêu cầu bằng chứng sở hữu khóa riêng, nó chưa xác định được bên đang trả lời có thực sự kiểm soát khóa của dịch vụ hay không.

Để giải quyết vấn đề, TLS yêu cầu bên được xác thực tạo bằng chứng mật mã bằng khóa riêng tương ứng. Bên còn lại xác minh bằng khóa công khai lấy từ chứng chỉ. Bằng chứng cần gắn với phiên hiện tại để ngăn phát lại.

### Hai câu hỏi độc lập

| Câu hỏi | Bằng chứng | Khóa được dùng |
|---|---|---|
| Chứng chỉ có liên kết khóa công khai với danh tính được tin cậy không? | Chữ ký issuer, đường dẫn chứng chỉ, SAN và các kiểm tra chính sách | Khóa công khai của CA/issuer để xác minh chữ ký chứng chỉ |
| Bên đang kết nối có kiểm soát khóa riêng của chủ thể không? | Chữ ký CertificateVerify trên dữ liệu bắt tay của phiên | Khóa riêng của chủ thể để ký; khóa công khai trong chứng chỉ để xác minh |

Nếu chỉ kiểm tra câu hỏi thứ nhất, kẻ tấn công có thể gửi bản sao chứng chỉ nhưng không có khóa riêng. Nếu chỉ kiểm tra câu hỏi thứ hai mà không xác minh danh tính và đường dẫn, máy khách chỉ biết phía bên kia kiểm soát một khóa nào đó, chưa biết khóa đó thuộc về dịch vụ nào.

## 2. Các khóa và chữ ký có vai trò khác nhau

Trong một phiên TLS dùng xác thực chứng chỉ, có thể có nhiều khóa và nhiều chữ ký. Không nên gộp chúng thành một khái niệm chung.

| Thành phần | Vai trò |
|---|---|
| Khóa riêng của CA | Ký chứng chỉ hoặc chứng chỉ CA cấp dưới |
| Khóa công khai của CA | Xác minh chữ ký trên chứng chỉ trong đường dẫn |
| Khóa riêng của máy chủ | Tạo chữ ký CertificateVerify để chứng minh quyền kiểm soát khóa |
| Khóa công khai của máy chủ trong SPKI | Xác minh CertificateVerify |
| Khóa riêng tạm thời của phiên | Tham gia trao đổi khóa hoặc thiết lập bí mật phiên theo cơ chế đã thương lượng |
| Khóa lưu lượng TLS | Bảo vệ dữ liệu ứng dụng sau khi bắt tay |

Chữ ký CA trên chứng chỉ và chữ ký CertificateVerify là hai chữ ký khác nhau:

- CA ký nội dung chứng chỉ khi phát hành, trước khi phiên TLS hiện tại bắt đầu.
- Máy chủ ký dữ liệu bắt tay trong phiên hiện tại để chứng minh quyền kiểm soát khóa riêng.

Khóa riêng của máy chủ dùng cho CertificateVerify không phải là khóa riêng của CA. Khóa này cũng không nhất thiết là khóa dùng để thiết lập bí mật phiên. Trong TLS 1.3 với trao đổi khóa tạm thời, khóa chứng chỉ chủ yếu phục vụ xác thực chữ ký, còn bí mật phiên được thiết lập bằng cơ chế trao đổi khóa đã thương lượng.

## 3. CertificateVerify trong TLS 1.3 xuất hiện ở đâu?

Trong một phiên TLS 1.3 xác thực máy chủ bằng chứng chỉ, luồng thông điệp khái quát như sau:

~~~text
Máy khách                                      Máy chủ
   |                                               |
   |--------------- ClientHello ------------------>|
   |                                               |
   |<-------------- ServerHello -------------------|
   |<-------------- EncryptedExtensions -----------|
   |<-------------- Certificate -------------------|
   |<-------------- CertificateVerify -------------|
   |<-------------- Finished ----------------------|
   |                                               |
   |  Kiểm tra chứng chỉ và CertificateVerify      |
   |                                               |
   |---------------- Finished -------------------->|
   |                                               |
   |========== Kênh TLS được thiết lập ============|
~~~

Trong một số phiên, máy chủ có thể gửi CertificateRequest để yêu cầu máy khách xác thực bằng chứng chỉ. Khi đó, máy khách có thể gửi Certificate, CertificateVerify và Finished trong phần phản hồi của mình. Việc máy khách có phải gửi chứng chỉ hay không phụ thuộc vào yêu cầu của máy chủ và chính sách xác thực.

Thông điệp Certificate mang chuỗi chứng chỉ. Máy khách phân tích và xác minh đường dẫn, danh tính, thời hạn, mục đích sử dụng và trạng thái theo chính sách. Sau đó, CertificateVerify cung cấp bằng chứng rằng máy chủ kiểm soát khóa riêng tương ứng với khóa công khai trong chứng chỉ cuối.

### Trình tự xử lý phía máy khách

1. Nhận chuỗi chứng chỉ từ máy chủ.
2. Phân tích chứng chỉ và xây dựng đường dẫn đến trust anchor được chấp nhận.
3. Kiểm tra tên máy chủ dự kiến với danh tính trong SAN.
4. Kiểm tra thời hạn, trạng thái thu hồi, Key Usage, Extended Key Usage và chính sách thuật toán.
5. Lấy khóa công khai của chủ thể từ SPKI trong chứng chỉ cuối.
6. Xác minh chữ ký CertificateVerify trên dữ liệu bắt tay của phiên.
7. Chỉ tiếp tục khi tất cả kiểm tra bắt buộc đều thành công.

Một chứng chỉ có đường dẫn hợp lệ nhưng CertificateVerify sai phải bị từ chối. Tương tự, một chữ ký CertificateVerify hợp lệ không cứu được chứng chỉ sai tên, hết hạn hoặc không được tin cậy.

## 4. TLS 1.3 ký dữ liệu nào trong CertificateVerify?

CertificateVerify không ký toàn bộ chứng chỉ và cũng không ký riêng một chuỗi tên máy chủ. Nó ký một cấu trúc dữ liệu được tạo từ ngữ cảnh xác thực và transcript của phiên bắt tay.

Đối với TLS 1.3, dữ liệu đầu vào chữ ký có dạng khái quát:

~~~text
64 byte 0x20
|| context_string
|| 0x00
|| Transcript-Hash(handshake_messages)
~~~

Trong đó:

- **64 byte 0x20:** phần đệm cố định gồm 64 ký tự khoảng trắng theo byte.
- **context_string:** chuỗi ngữ cảnh xác định chữ ký đang dùng cho vai trò nào.
- **0x00:** byte phân cách sau chuỗi ngữ cảnh.
- **Transcript-Hash:** giá trị băm của các thông điệp bắt tay đã được trao đổi đến thời điểm tạo chữ ký, theo hàm băm được chọn cho bộ mật mã của phiên.

Với chữ ký máy chủ, chuỗi ngữ cảnh là `TLS 1.3, server CertificateVerify`. Với chữ ký máy khách, chuỗi ngữ cảnh là `TLS 1.3, client CertificateVerify`. Hai chuỗi khác nhau giúp phân biệt mục đích và vai trò của chữ ký.

Transcript chứa các thông điệp bắt tay theo thứ tự giao thức. Vì vậy, dữ liệu được ký phụ thuộc vào những thông tin đã thương lượng và trao đổi trong phiên, chẳng hạn các thông số ClientHello/ServerHello, khóa trao đổi, chứng chỉ và các thông điệp bắt tay trước CertificateVerify. CertificateVerify không tự đưa chính thông điệp CertificateVerify hiện tại vào phần transcript được ký.

### Vì sao phải có context string?

Context string tách biệt mục đích chữ ký. Chữ ký tạo cho vai trò máy chủ không thể được diễn giải như chữ ký cho vai trò máy khách chỉ vì cùng dùng một cặp khóa hoặc cùng thuật toán. Đây là một lớp bảo vệ chống nhầm lẫn ngữ cảnh giữa các loại chữ ký.

### Vì sao phải có transcript hash?

Nếu chữ ký chỉ bao phủ một giá trị cố định, một kẻ tấn công có thể ghi lại chữ ký hợp lệ rồi phát lại trong phiên khác. Transcript hash làm cho dữ liệu ký thay đổi theo từng phiên và theo chuỗi thông điệp đã trao đổi.

Ví dụ, hai phiên có cùng máy chủ và cùng chứng chỉ vẫn có ClientHello, ServerHello, khóa tạm thời hoặc thông số thương lượng khác nhau. Transcript hash của chúng sẽ khác nhau. Chữ ký CertificateVerify của phiên thứ nhất vì thế không xác minh được trên transcript của phiên thứ hai.

## 5. Transcript ràng buộc chữ ký với phiên bắt tay như thế nào?

Transcript là chuỗi các thông điệp bắt tay được ghi nhận theo đúng thứ tự giao thức. Các thông điệp không chỉ mô tả danh tính mà còn thể hiện quá trình thương lượng tham số bảo mật và thiết lập khóa.

Khi CertificateVerify được tạo, transcript hash ràng buộc chữ ký với phần bắt tay đã diễn ra. Điều này giúp phát hiện các thay đổi như:

- Thay đổi thông số thương lượng giữa máy khách và máy chủ.
- Thay đổi khóa trao đổi tạm thời hoặc dữ liệu bắt tay liên quan.
- Thay thế hoặc sửa nội dung chứng chỉ được gửi trong phiên.
- Chuyển chữ ký từ một phiên hoặc vai trò khác sang phiên hiện tại.

Nếu một bên trung gian sửa một thông điệp đã nằm trong transcript, giá trị băm tính lại sẽ khác. Chữ ký ban đầu không còn xác minh được trên transcript đã bị sửa.

### Ví dụ hai phiên độc lập

Giả sử cùng một máy chủ sử dụng cùng chứng chỉ trong hai kết nối:

| Thành phần | Phiên A | Phiên B |
|---|---|---|
| Danh tính máy chủ | service.example | service.example |
| Chứng chỉ | Cùng chứng chỉ | Cùng chứng chỉ |
| Nonce/thông số ngẫu nhiên | Giá trị A | Giá trị B |
| Khóa trao đổi tạm thời | Giá trị A | Giá trị B |
| Transcript hash | H(A) | H(B) |
| CertificateVerify | Ký trên H(A) | Ký trên H(B) |

Ngay cả khi chứng chỉ giống nhau, chữ ký CertificateVerify được tạo cho phiên A không thể được dùng thay cho chữ ký của phiên B. Chữ ký cần khớp với transcript cụ thể mà bên xác thực đang kiểm tra.

## 6. CertificateVerify khác Finished như thế nào?

TLS 1.3 còn có thông điệp Finished. Cả CertificateVerify và Finished đều bảo vệ tính toàn vẹn của quá trình bắt tay, nhưng chúng dùng khóa và chứng minh điều khác nhau.

| Thuộc tính | CertificateVerify | Finished |
|---|---|---|
| Cơ chế | Chữ ký số | MAC dựa trên khóa Finished |
| Khóa sử dụng | Khóa riêng gắn với chứng chỉ | Khóa dẫn xuất từ bí mật lưu lượng bắt tay |
| Bằng chứng | Bên gửi kiểm soát khóa riêng tương ứng với chứng chỉ | Bên gửi có bí mật phiên cần thiết và xác nhận transcript |
| Dữ liệu được ràng buộc | Ngữ cảnh vai trò và transcript hash | Transcript hash theo quy tắc Finished |
| Vai trò | Xác thực bằng khóa chứng chỉ | Xác nhận tính toàn vẹn bắt tay và sở hữu bí mật phiên |

CertificateVerify gắn danh tính chứng chỉ với transcript thông qua chữ ký của khóa riêng chủ thể. Finished xác nhận bên gửi có thể tạo MAC bằng khóa Finished của phiên và transcript ở thời điểm đó.

Không nên coi Finished là chữ ký chứng chỉ hoặc coi CertificateVerify thay thế Finished. Trong TLS 1.3, hai thông điệp bổ sung cho nhau trong quá trình xác thực và xác nhận bắt tay.

## 7. Máy chủ chứng minh quyền kiểm soát khóa riêng

Khi máy chủ gửi CertificateVerify, nó dùng khóa riêng tương ứng với khóa công khai trong chứng chỉ cuối. Bên xác thực lấy khóa công khai từ SPKI và kiểm tra chữ ký bằng signature scheme đã thương lượng hoặc được phép.

Để kiểm tra đúng, máy khách cần xác nhận:

- Chứng chỉ cuối là chứng chỉ đang được dùng cho vai trò máy chủ.
- Đường dẫn chứng chỉ và danh tính máy chủ đã vượt qua các kiểm tra cần thiết.
- Key Usage và Extended Key Usage cho phép xác thực máy chủ theo chính sách.
- Signature scheme tương thích với khóa và được chính sách cho phép.
- Chữ ký được xác minh trên đúng dữ liệu CertificateVerify được xây dựng từ transcript hiện tại.

Nếu máy chủ chỉ có bản sao chứng chỉ mà không có khóa riêng, nó không thể tạo chữ ký phù hợp với transcript mới. Nếu một bên trung gian chuyển tiếp chứng chỉ của máy chủ nhưng không chuyển tiếp được quyền sử dụng khóa riêng theo cách hợp lệ, quá trình xác thực sẽ thất bại.

### Khóa chứng chỉ và khóa trao đổi tạm thời

Trong các bộ mật mã TLS 1.3 phổ biến dùng trao đổi khóa tạm thời, khóa riêng chứng chỉ ký transcript, còn khóa trao đổi tạm thời tham gia tạo bí mật phiên. Việc tách hai vai trò giúp khóa chứng chỉ không phải trực tiếp mã hóa toàn bộ dữ liệu ứng dụng.

Khóa trao đổi tạm thời thường có vòng đời ngắn và được dùng để thiết lập bí mật phiên. Khóa chứng chỉ có thể tồn tại qua nhiều phiên và được dùng để xác thực danh tính. Vì vậy, bảo vệ khóa chứng chỉ, xoay vòng và thu hồi vẫn rất quan trọng dù khóa phiên được tạo riêng cho từng kết nối.

## 8. Xác thực máy khách bằng chứng chỉ (mTLS)

Trong xác thực máy chủ thông thường, máy khách xác minh máy chủ. Một số hệ thống cần xác minh cả máy khách, chẳng hạn giao tiếp giữa các dịch vụ, thiết bị được quản lý hoặc kết nối đối tác. TLS có thể yêu cầu máy khách trình chứng chỉ và chứng minh quyền kiểm soát khóa riêng.

Luồng khái quát:

1. Máy chủ gửi CertificateRequest để yêu cầu xác thực máy khách.
2. Máy khách chọn chứng chỉ phù hợp với yêu cầu và chính sách.
3. Máy khách gửi chuỗi chứng chỉ của mình.
4. Máy khách tạo CertificateVerify bằng khóa riêng tương ứng, ký dữ liệu gắn với transcript và ngữ cảnh client.
5. Máy chủ xác minh đường dẫn, danh tính, mục đích và chữ ký CertificateVerify.
6. Hai bên hoàn tất các bước xác nhận bắt tay.

Nếu máy khách không gửi chứng chỉ hoặc gửi chứng chỉ không phù hợp, máy chủ xử lý theo chính sách. Một số hệ thống cho phép kết nối không có chứng chỉ máy khách; hệ thống khác yêu cầu bắt buộc mTLS.

### Xác thực máy khách không tự cấp quyền nghiệp vụ

Chứng chỉ máy khách có thể xác thực một dịch vụ hoặc thiết bị. Sau khi xác thực thành công, máy chủ vẫn cần ánh xạ danh tính đó sang quyền truy cập cụ thể.

Ví dụ, một dịch vụ báo cáo có thể được xác thực bằng chứng chỉ hợp lệ nhưng chỉ được phép đọc dữ liệu báo cáo. Chứng chỉ không tự cấp quyền sửa dữ liệu, quản lý tài khoản hoặc gọi API quản trị.

## 9. TLS 1.2 và TLS 1.3 có khác biệt

Không nên áp dụng nguyên xi cách mô tả CertificateVerify của TLS 1.3 cho mọi phiên bản TLS.

- **TLS 1.3:** CertificateVerify được dùng trong xác thực chứng chỉ để ký dữ liệu bắt tay theo định dạng và context string được quy định. Cả xác thực máy chủ và xác thực máy khách có thể dùng thông điệp này khi dùng chứng chỉ.
- **TLS 1.2:** cách chứng minh quyền kiểm soát khóa phụ thuộc bộ mật mã và vai trò. Trong một số bộ mật mã trao đổi khóa tạm thời, máy chủ ký các tham số trong ServerKeyExchange. CertificateVerify thường xuất hiện trong xác thực chứng chỉ máy khách để chứng minh quyền kiểm soát khóa riêng bằng chữ ký trên transcript bắt tay.

Khi phân tích một phiên, cần xác định phiên bản TLS và bộ mật mã trước khi kết luận thông điệp nào chứng minh quyền sở hữu khóa. Không nên giả định mọi phiên đều có cùng thứ tự thông điệp hoặc cùng định dạng dữ liệu được ký.

## 10. Những trường hợp không dùng CertificateVerify theo mô hình chứng chỉ thông thường

TLS 1.3 cũng hỗ trợ các phương thức xác thực khác, chẳng hạn xác thực dựa trên pre-shared key (PSK) trong một số phiên hoặc phiên tiếp tục. Trong các trường hợp đó, quá trình xác thực có thể dựa trên binder và Finished gắn với bí mật PSK thay vì chứng minh khóa riêng của chứng chỉ bằng CertificateVerify.

Do đó:

- Không thấy CertificateVerify không tự động chứng minh phiên TLS bị lỗi.
- Cần xác định mô hình xác thực được thương lượng: chứng chỉ, PSK hay cơ chế được hỗ trợ khác.
- Nếu chính sách yêu cầu xác thực chứng chỉ, không được âm thầm chấp nhận một phiên chỉ xác thực bằng PSK trừ khi chính sách cho phép.
- Phiên tiếp tục vẫn cần được đánh giá theo chính sách danh tính, thời hạn và trạng thái của thông tin xác thực liên quan.

## 11. Những lỗi thường gặp khi xác minh CertificateVerify

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Chỉ kiểm tra chứng chỉ mà không kiểm tra CertificateVerify | Chấp nhận bên chỉ có bản sao chứng chỉ | Yêu cầu và xác minh bằng chứng sở hữu khóa riêng |
| Dùng khóa công khai của CA để xác minh CertificateVerify | Nhầm chữ ký phát hành với chữ ký bắt tay | Dùng khóa công khai của subject trong chứng chỉ cuối |
| Dùng khóa công khai của subject để xác minh chữ ký CA | Nhầm hai vai trò khóa | Xác minh chữ ký chứng chỉ bằng khóa issuer; xác minh CertificateVerify bằng khóa subject |
| Ký dữ liệu tùy ý thay vì transcript đúng chuẩn | Không ràng buộc bằng chứng với phiên bắt tay | Dùng đúng quy tắc tạo dữ liệu chữ ký của phiên bản TLS |
| Bỏ qua context string hoặc vai trò | Tạo nguy cơ nhầm lẫn giữa chữ ký client và server | Kiểm tra đúng ngữ cảnh theo giao thức |
| Tái sử dụng chữ ký của phiên trước | Có thể cho phép replay nếu không ràng buộc transcript | Xác minh chữ ký trên transcript của phiên hiện tại |
| Chấp nhận signature scheme không phù hợp | Làm suy yếu xác thực hoặc tạo khác biệt diễn giải | Kiểm tra scheme, khóa và chính sách thuật toán |
| Coi Finished là CertificateVerify | Không chứng minh được khóa chứng chỉ đã được sử dụng | Phân biệt chữ ký khóa chứng chỉ và MAC khóa phiên |
| Coi CertificateVerify thay cho kiểm tra SAN | Chấp nhận đúng khóa nhưng sai danh tính đích | Xác minh tên máy chủ độc lập |
| Coi mTLS thành phân quyền | Danh tính hợp lệ có thể nhận quyền quá rộng | Ánh xạ danh tính sang chính sách truy cập |
| Áp dụng quy tắc TLS 1.3 cho TLS 1.2 | Phân tích sai thông điệp và dữ liệu được ký | Xác định phiên bản và bộ mật mã trước khi kiểm tra |

## 12. Tình huống minh họa: bên trung gian phát lại chứng chỉ

Máy khách muốn kết nối đến dịch vụ `service.example`. Một bên trung gian đã sao chép được chứng chỉ hợp lệ của dịch vụ và gửi chứng chỉ đó cho máy khách.

Nếu máy khách chỉ xác minh chữ ký CA, tên máy chủ và thời hạn, nó có thể thấy bản chứng chỉ có vẻ hợp lệ. Nhưng bên trung gian không sở hữu khóa riêng của dịch vụ.

Trong TLS 1.3:

1. Máy khách và bên đang trả lời thực hiện bắt tay, tạo transcript riêng cho phiên.
2. Bên đang trả lời cần gửi CertificateVerify được ký bằng khóa riêng tương ứng với chứng chỉ.
3. Bên trung gian chỉ có chứng chỉ công khai nên không thể tạo chữ ký hợp lệ trên transcript hiện tại.
4. Máy khách xác minh bằng khóa công khai trong chứng chỉ và phát hiện chữ ký không hợp lệ.
5. Máy khách dừng bắt tay và không gửi dữ liệu ứng dụng qua phiên chưa được xác thực.

Nếu bên trung gian chuyển tiếp toàn bộ thông điệp đến máy chủ thật, kết quả phụ thuộc vào khả năng thiết lập hai phiên và các ràng buộc xác thực đầu cuối. Một kết nối TLS đúng chuẩn vẫn yêu cầu mỗi đầu cuối xác minh danh tính của peer theo tên và chính sách dự kiến; chỉ mã hóa một đoạn đường truyền không tự bảo đảm toàn bộ ứng dụng đang giao tiếp với đúng đối tượng.

## 13. Checklist kiểm tra xác thực chứng chỉ trong TLS

- [ ] Xác định phiên bản TLS và mô hình xác thực được thương lượng.
- [ ] Phân tích đúng chuỗi chứng chỉ được gửi trong thông điệp Certificate.
- [ ] Xây dựng đường dẫn đến trust anchor được chấp nhận.
- [ ] Kiểm tra tên máy chủ hoặc danh tính máy khách theo đúng ngữ cảnh.
- [ ] Kiểm tra Validity, trạng thái thu hồi, Key Usage, EKU và chính sách thuật toán.
- [ ] Lấy khóa công khai của subject từ SPKI trong chứng chỉ cuối.
- [ ] Xác minh CertificateVerify bằng khóa công khai của subject.
- [ ] Kiểm tra dữ liệu chữ ký được tạo từ đúng transcript và context string của vai trò.
- [ ] Phân biệt CertificateVerify với chữ ký của CA và thông điệp Finished.
- [ ] Kiểm tra Finished theo khóa và transcript của phiên.
- [ ] Nếu dùng mTLS, xác minh chứng chỉ và CertificateVerify của máy khách.
- [ ] Ánh xạ danh tính đã xác thực sang quyền truy cập tối thiểu.
- [ ] Từ chối bắt tay khi bất kỳ kiểm tra bắt buộc nào thất bại.

## 14. Nguyên tắc cần nhớ

Chứng chỉ xác định khóa công khai được liên kết với danh tính theo một đường dẫn tin cậy. CertificateVerify chứng minh bên gửi đang kiểm soát khóa riêng tương ứng bằng cách ký dữ liệu gắn với transcript của phiên bắt tay. Trong TLS 1.3, context string phân biệt vai trò máy chủ và máy khách, còn transcript hash làm cho chữ ký gắn với đúng phiên hiện tại và các thông điệp đã trao đổi.

Finished bổ sung bằng chứng về tính toàn vẹn của transcript và việc sở hữu bí mật phiên. Cả hai thông điệp đều cần được xử lý theo đúng giao thức. Khi xác minh chứng chỉ, chữ ký bắt tay, danh tính, thời hạn, trạng thái và chính sách cùng thành công, TLS mới có cơ sở xác thực peer trước khi sử dụng kênh bảo mật cho dữ liệu ứng dụng.
