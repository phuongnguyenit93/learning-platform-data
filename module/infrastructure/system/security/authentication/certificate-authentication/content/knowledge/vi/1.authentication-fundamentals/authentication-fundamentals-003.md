# Bằng chứng sở hữu khóa riêng và giới hạn của việc xuất trình chứng chỉ

Trong xác thực bằng chứng chỉ số, chứng chỉ thường được dùng để liên kết một danh tính với khóa công khai. Tuy nhiên, việc gửi một chứng chỉ hợp lệ chỉ chứng minh rằng bên gửi có được một tài liệu chứng nhận do một tổ chức phát hành ký. Vì chứng chỉ chứa khóa công khai và thường được phân phối rộng rãi, bất kỳ ai có bản sao của chứng chỉ đều có thể xuất trình nó.

Để xác thực một bên đang kết nối, hệ thống thường cần thêm **bằng chứng sở hữu khóa riêng** tương ứng với khóa công khai trong chứng chỉ. Bên xác thực gửi một thử thách mới; bên được xác thực dùng khóa riêng để ký thử thách hoặc một dữ liệu gắn với phiên giao tiếp; bên xác thực kiểm tra chữ ký bằng khóa công khai trong chứng chỉ. Cách làm này chứng minh rằng bên trả lời có khả năng sử dụng khóa riêng tại thời điểm xác thực, trong phạm vi giao thức đã định nghĩa.

Bài học thuộc module `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`, tập trung vào các nguyên tắc bảo mật chung của xác thực bằng chứng chỉ số. Nội dung không phụ thuộc vào một ngôn ngữ lập trình cụ thể. Sau bài học, người học có thể:

- Phân biệt việc xuất trình chứng chỉ với việc chứng minh quyền sử dụng khóa riêng tương ứng.
- Mô tả quy trình challenge-response và lý do thử thách phải mới, khó đoán, có thời hạn và gắn với đúng ngữ cảnh.
- Giải thích các giới hạn của bằng chứng sở hữu khóa riêng.
- Phân biệt xác thực chứng chỉ, xác thực bên đang kết nối và quyết định cấp quyền.
- Xác định các bước kiểm tra chứng chỉ và những trường hợp cần kiểm thử trong hệ thống thực tế.

## 1. Chứng chỉ chứng minh điều gì?

Chứng chỉ khóa công khai, thường theo định dạng X.509, là một cấu trúc dữ liệu được tổ chức phát hành chứng chỉ (Certificate Authority – CA) ký. Nó thường chứa:

- Danh tính hoặc tên định danh của chủ thể (subject), chẳng hạn tên miền, dịch vụ, tổ chức hoặc một định danh người dùng.
- Khóa công khai (public key).
- Thời điểm bắt đầu và kết thúc hiệu lực.
- Thông tin về tổ chức phát hành.
- Các mở rộng như Subject Alternative Name (SAN), Key Usage, Extended Key Usage (EKU), Basic Constraints và chính sách chứng chỉ.
- Chữ ký số của CA hoặc tổ chức phát hành.

Chữ ký của CA cho phép bên kiểm tra xác minh rằng nội dung chứng chỉ không bị sửa đổi sau khi được ký và rằng chứng chỉ được phát hành trong phạm vi một chuỗi tin cậy được chấp nhận. Điều này chỉ có ý nghĩa khi bên kiểm tra xác minh được chuỗi chứng chỉ tới một trust anchor phù hợp và áp dụng đúng chính sách xác thực.

Chứng chỉ không chứa khóa riêng. Khóa riêng phải được chủ thể bảo vệ và sử dụng để tạo chữ ký hoặc thực hiện phép toán mật mã tương ứng. Vì khóa công khai có thể được công bố, một bên không có khóa riêng vẫn có thể tải chứng chỉ từ máy chủ, thư mục công khai hoặc một lần kết nối trước đó rồi gửi lại.

Do đó, cần phân biệt ba mệnh đề:

| Mệnh đề | Điều có thể kết luận |
|---|---|
| Chứng chỉ có chữ ký CA hợp lệ và chuỗi tin cậy được chấp nhận | Chứng chỉ được phát hành trong một miền tin cậy theo chính sách đang áp dụng; nội dung chứng chỉ được bảo vệ bởi chữ ký của tổ chức phát hành. |
| Chứng chỉ còn hiệu lực, phù hợp với mục đích và danh tính cần xác thực | Chứng chỉ có thể được xem xét cho vai trò xác thực đang thực hiện. |
| Bên đang kết nối tạo được bằng chứng mật mã hợp lệ bằng khóa riêng tương ứng | Bên đó có khả năng sử dụng khóa riêng tại thời điểm thực hiện bằng chứng, theo các giả định của giao thức và thiết bị ký. |

Các mệnh đề này bổ sung cho nhau. Chứng chỉ hợp lệ không tự chứng minh rằng bên đang kết nối có khóa riêng. Ngược lại, một chữ ký hợp lệ bằng một khóa riêng cũng không tự chứng minh khóa đó thuộc về danh tính được mong đợi nếu chứng chỉ không được xác minh.

## 2. Bằng chứng sở hữu khóa riêng là gì?

Bằng chứng sở hữu khóa riêng (proof of possession – PoP) là một phép kiểm tra mật mã cho thấy bên được xác thực có khả năng sử dụng khóa riêng tương ứng với khóa công khai trong chứng chỉ. Với cặp khóa dùng chữ ký số, bên xác thực có thể gửi một thử thách và yêu cầu bên kia ký thử thách đó.

Quy trình khái quát:

1. Bên xác thực nhận chứng chỉ và kiểm tra cấu trúc ban đầu.
2. Bên xác thực tạo một giá trị thử thách mới, chẳng hạn một nonce ngẫu nhiên đủ mạnh.
3. Bên xác thực gửi thử thách cùng thông tin ngữ cảnh cần thiết cho bên được xác thực.
4. Bên được xác thực dùng khóa riêng tương ứng để ký dữ liệu thử thách.
5. Bên xác thực lấy khóa công khai từ chứng chỉ đã kiểm tra và xác minh chữ ký.
6. Nếu chữ ký hợp lệ, thử thách còn hiệu lực và mọi điều kiện ngữ cảnh đều khớp, bên xác thực chấp nhận bằng chứng sở hữu khóa trong phiên đó.

Có thể biểu diễn khái quát:

`s = Sign(K_priv, M)`

Trong đó:

- `K_priv` là khóa riêng mà bên được xác thực kiểm soát hoặc có quyền sử dụng.
- `M` là thông điệp thử thách đã được ràng buộc với phiên và mục đích xác thực.
- `s` là chữ ký được tạo ra.

Bên xác thực kiểm tra:

`Verify(K_pub, M, s) = true`

với `K_pub` lấy từ chứng chỉ. Chỉ khi chữ ký xác minh thành công trên đúng thông điệp mà bên xác thực đã tạo và các kiểm tra khác đạt yêu cầu, bằng chứng mới có giá trị.

Đây là phép kiểm tra khả năng sử dụng khóa riêng, không phải quá trình gửi khóa riêng qua mạng. Khóa riêng không cần rời khỏi thiết bị, phần mềm quản lý khóa hoặc thiết bị mật mã bảo vệ nó. Một thiết bị có thể chỉ cung cấp thao tác ký mà không cho phép xuất khóa riêng ra ngoài.

## 3. Thiết kế thử thách để chống phát lại

Một chữ ký chỉ có giá trị khi bên xác thực biết dữ liệu được ký là dữ liệu mới và gắn với đúng phiên. Nếu hệ thống yêu cầu bên được xác thực ký một thông điệp cố định, chữ ký đã thu thập trước đó có thể bị kẻ tấn công phát lại. Kẻ tấn công không cần biết khóa riêng nếu có thể tái sử dụng một phản hồi cũ được chấp nhận.

Thử thách cần có các đặc tính sau:

**Tính mới.** Nonce phải được tạo mới cho mỗi lần xác thực hoặc mỗi phiên theo thiết kế giao thức. Không dùng lại một thử thách sau khi đã hoàn tất hoặc hết hạn.

**Khó đoán.** Giá trị thử thách cần được tạo bằng bộ sinh số ngẫu nhiên mật mã phù hợp. Bộ đếm tuần tự có thể hữu ích trong một số giao thức có trạng thái, nhưng không nên tự thay thế nonce ngẫu nhiên nếu hệ thống không bảo đảm tính duy nhất, đồng bộ và chống giả mạo.

**Ràng buộc ngữ cảnh.** Dữ liệu được ký nên bao gồm hoặc được liên kết mật mã với mục đích, bên xác thực, định danh phiên, vai trò, giao thức hoặc các tham số quan trọng khác. Điều này giảm nguy cơ một chữ ký hợp lệ trong một ngữ cảnh bị chuyển sang ngữ cảnh khác.

**Có thời hạn và trạng thái sử dụng.** Bên xác thực cần xác định thử thách hết hạn khi nào và đánh dấu thử thách đã sử dụng để từ chối phản hồi trùng. Với hệ thống phân tán, trạng thái thử thách cần được quản lý nhất quán giữa các nút xác thực có thể cùng xử lý yêu cầu.

**Không tạo cơ chế phản chiếu.** Thiết kế phải tránh để chữ ký cho một chiều giao tiếp hoặc một vai trò có thể được dùng lại như câu trả lời cho chiều ngược lại. Có thể ràng buộc rõ vai trò của bên ký và bên xác minh trong thông điệp.

Ví dụ, thay vì yêu cầu ký một chuỗi chung như `AUTHENTICATE`, hệ thống có thể yêu cầu ký một cấu trúc dữ liệu có định dạng chuẩn chứa nonce, định danh dịch vụ đích, mã phiên và mục đích xác thực. Hai bên phải thống nhất cách mã hóa cấu trúc đó để tránh diễn giải khác nhau giữa các thành phần.

Không nên tự thiết kế định dạng ký và giao thức mật mã khi đã có giao thức chuẩn phù hợp. Các giao thức xác thực đã được kiểm chứng thường định nghĩa cách ràng buộc chữ ký vào phiên, cách xử lý nonce, thuật toán được phép và thứ tự thông điệp. Việc tự ghép các trường dữ liệu tùy ý có thể tạo lỗ hổng do nhập nhằng mã hóa, thiếu ngữ cảnh hoặc lỗi quản lý trạng thái.

## 4. Ví dụ trong xác thực TLS hai chiều

TLS hai chiều (mutual TLS, mTLS) là ví dụ phổ biến về xác thực bằng chứng chỉ ở cả hai phía. Máy chủ xác thực chứng chỉ máy khách và máy khách cũng xác thực chứng chỉ máy chủ. Trong quá trình bắt tay, máy khách có thể gửi chứng chỉ để máy chủ kiểm tra. Việc gửi chứng chỉ không phải là bằng chứng duy nhất về việc máy khách sở hữu khóa riêng.

Trong TLS 1.3, khi máy chủ yêu cầu xác thực máy khách bằng chứng chỉ, máy khách gửi thông điệp Certificate và thông điệp CertificateVerify. CertificateVerify chứa chữ ký được tạo bằng khóa riêng tương ứng, trên dữ liệu gắn với transcript của quá trình bắt tay và ngữ cảnh xác thực TLS. Máy chủ xác minh chữ ký bằng khóa công khai trong chứng chỉ. Cách ràng buộc với transcript giúp chữ ký gắn với phiên bắt tay cụ thể, giảm nguy cơ lấy chữ ký từ một phiên khác để phát lại.

Có thể mô tả luồng ở mức khái quát:

```text
Máy khách                              Máy chủ
    |                                    |
    |<------ Yêu cầu chứng chỉ ----------|
    |                                    |
    |------ Chứng chỉ máy khách -------->|
    |                                    |
    |------ Bằng chứng chữ ký ---------->|
    |                                    |
    |                     Kiểm tra chuỗi chứng chỉ,
    |                     mục đích, danh tính và chữ ký
    |                                    |
    |<------ Kết quả bắt tay -------------|
```

Trong giao thức thực tế, thông điệp và thứ tự xử lý được quy định chi tiết bởi chuẩn TLS. Sơ đồ chỉ nhấn mạnh sự khác biệt giữa chứng chỉ và bằng chứng chữ ký.

Nếu máy khách gửi một chứng chỉ hợp lệ nhưng không thể tạo chữ ký phù hợp, xác thực máy khách không đạt. Nếu chữ ký hợp lệ nhưng chứng chỉ không được tin cậy, đã hết hạn hoặc không phù hợp với vai trò máy khách, hệ thống cũng không nên chấp nhận. Hai nhóm kiểm tra này giải quyết các câu hỏi khác nhau.

## 5. Những giới hạn của bằng chứng sở hữu khóa riêng

Bằng chứng sở hữu khóa riêng là một thành phần quan trọng, nhưng kết luận của nó có giới hạn. Cần hiểu chính xác điều gì đã được chứng minh và điều gì vẫn cần kiểm tra riêng.

### 5.1. Không chứng minh danh tính ngoài phạm vi chứng chỉ

Chữ ký hợp lệ chỉ liên kết bên trả lời với khóa riêng tương ứng. Muốn suy ra danh tính, bên xác thực còn phải kiểm tra chứng chỉ, chuỗi tin cậy, tên định danh và chính sách phát hành. Nếu CA cấp nhầm chứng chỉ hoặc quy trình đăng ký danh tính không đáng tin cậy, PoP không sửa được sai sót đó.

### 5.2. Không chứng minh con người cụ thể đang thao tác

Khóa riêng có thể được dùng bởi một máy chủ, dịch vụ, thiết bị, HSM hoặc một quy trình tự động. Một chữ ký hợp lệ không chứng minh rằng một cá nhân cụ thể đang ngồi trước thiết bị hoặc chủ động đồng ý với giao dịch. Nếu cần xác nhận sự hiện diện, ý định hoặc yếu tố người dùng, hệ thống phải bổ sung cơ chế phù hợp như xác thực đa yếu tố, xác nhận giao dịch hoặc kiểm soát tại thiết bị đầu cuối.

### 5.3. Không phân biệt chủ sở hữu hợp pháp với kẻ đã đánh cắp khóa

Nếu kẻ tấn công sao chép được khóa riêng hoặc chiếm quyền gọi dịch vụ ký, họ có thể tạo bằng chứng hợp lệ. PoP chứng minh khả năng sử dụng khóa, không chứng minh người sử dụng khóa có quyền hợp pháp. Vì vậy, bảo vệ khóa, phát hiện xâm nhập, thu hồi chứng chỉ và xử lý sự cố là những phần thiết yếu của hệ thống.

### 5.4. Không bảo đảm khóa được bảo vệ trong tương lai

Một lần ký thành công chỉ phản ánh khả năng sử dụng khóa ở thời điểm đó. Nó không chứng minh khóa sẽ tiếp tục an toàn sau phiên, không bị sao chép, không bị lộ hoặc không bị lạm dụng. Tình trạng bảo vệ khóa có thể thay đổi sau khi phần mềm độc hại xâm nhập hoặc thiết bị bị mất.

### 5.5. Không tự cấp quyền truy cập

Xác thực trả lời câu hỏi “bên này là ai hoặc đang chứng minh quyền sử dụng khóa nào?”. Phân quyền trả lời “bên này được phép làm gì?”. Một chứng chỉ được tin cậy và PoP thành công không có nghĩa chủ thể được quyền truy cập mọi tài nguyên. Hệ thống cần ánh xạ danh tính đã xác thực sang chính sách quyền, vai trò, phạm vi và điều kiện truy cập cụ thể.

### 5.6. Không thay thế bảo vệ tính toàn vẹn và bí mật của phiên

PoP trong một bước bắt tay không tự mã hóa mọi dữ liệu ứng dụng. Nó cũng không tự bảo đảm dữ liệu gửi sau đó không bị thay đổi nếu kênh giao tiếp không cung cấp bảo vệ thích hợp. Cần dùng giao thức kênh bảo mật đã được kiểm chứng để bảo vệ tính bí mật, toàn vẹn và xác thực thông điệp theo yêu cầu.

### 5.7. Không bảo đảm thiết bị đầu cuối an toàn

Một thiết bị bị chiếm quyền có thể yêu cầu phần cứng bảo mật ký dữ liệu mà người dùng hoặc chủ hệ thống không mong muốn. Dù khóa riêng không thể xuất khỏi HSM hoặc phần tử bảo mật, kẻ tấn công có thể lợi dụng thiết bị như một signing oracle nếu kiểm soát được quyền gọi. Bảo vệ khóa cần đi cùng kiểm soát quyền sử dụng khóa, xác nhận thao tác nhạy cảm, giám sát và giới hạn tần suất.

## 6. Các bước xác thực cần phối hợp

Một quy trình xác thực bằng chứng chỉ đáng tin cậy thường kết hợp kiểm tra chứng chỉ, bằng chứng sở hữu khóa và chính sách truy cập. Thứ tự cụ thể phụ thuộc giao thức, nhưng các nhóm kiểm tra sau cần được bao phủ.

| Nhóm kiểm tra | Câu hỏi cần trả lời | Ví dụ lỗi cần từ chối |
|---|---|---|
| Cấu trúc và chữ ký chứng chỉ | Chứng chỉ có đúng định dạng và chữ ký phát hành có hợp lệ không? | Chứng chỉ bị sửa hoặc chữ ký không hợp lệ |
| Chuỗi tin cậy | Có thể xây dựng đường dẫn hợp lệ tới trust anchor được cấu hình không? | CA không được tin cậy, chuỗi thiếu hoặc sai |
| Thời hạn | Thời điểm hiện tại có nằm trong khoảng hiệu lực không? | Chứng chỉ chưa có hiệu lực hoặc đã hết hạn |
| Danh tính | Subject/SAN có khớp với danh tính hoặc tên đích cần xác thực không? | Chứng chỉ thuộc dịch vụ hoặc chủ thể khác |
| Mục đích sử dụng | Key Usage, EKU và chính sách có cho phép vai trò hiện tại không? | Chứng chỉ chỉ dùng cho mục đích khác |
| Trạng thái chứng chỉ | Chứng chỉ có bị thu hồi hoặc bị chính sách đánh dấu không còn được chấp nhận không? | Chứng chỉ đã bị thu hồi |
| Thuật toán | Thuật toán, kích thước khóa và tham số có nằm trong chính sách an toàn không? | Thuật toán yếu hoặc bị cấm |
| Bằng chứng sở hữu | Chữ ký thử thách có hợp lệ bằng khóa công khai trong chứng chỉ không? | Thiếu chữ ký hoặc chữ ký không khớp |
| Tính mới của thử thách | Thử thách có đúng phiên, chưa hết hạn và chưa được dùng không? | Phản hồi cũ hoặc nonce trùng |
| Phân quyền | Danh tính đã xác thực có quyền thực hiện hành động được yêu cầu không? | Chủ thể đã xác thực nhưng không có quyền |

Không phải mọi ứng dụng đều cần cùng một chính sách chứng chỉ. Ví dụ, xác thực máy chủ theo tên miền, xác thực thiết bị trong mạng nội bộ và xác thực dịch vụ giữa các hệ thống có thể dùng các quy tắc định danh và EKU khác nhau. Điều quan trọng là chính sách phải được xác định rõ và áp dụng nhất quán, không chấp nhận chứng chỉ chỉ vì chữ ký CA hợp lệ.

### Chuỗi tin cậy và trust anchor

Bên xác thực thường xây dựng đường dẫn từ chứng chỉ đầu cuối qua một hoặc nhiều chứng chỉ CA trung gian tới trust anchor đã cấu hình. Chữ ký của từng chứng chỉ trong đường dẫn phải hợp lệ; các ràng buộc về CA, path length, chính sách và mục đích sử dụng cũng cần được kiểm tra. Trust anchor là điểm tin cậy được cấu hình cục bộ; không nên tự động tin một chứng chỉ gốc chỉ vì nó tự ký hợp lệ.

### Danh tính và mục đích sử dụng

Tên trong chứng chỉ phải được so khớp với danh tính mà ứng dụng muốn xác thực. Với chứng chỉ máy chủ, việc so khớp tên thường dựa trên SAN theo quy tắc của giao thức và ứng dụng. Với chứng chỉ máy khách hoặc thiết bị, có thể cần ánh xạ một định danh được cấp sang tài khoản hoặc đối tượng trong hệ thống. Không nên suy ra quyền từ một chuỗi subject tùy ý nếu chưa có quy tắc ánh xạ rõ ràng.

Key Usage và EKU giới hạn những mục đích mà khóa và chứng chỉ được phép phục vụ. Một chứng chỉ được cấp cho mục đích ký mã hoặc ký tài liệu không mặc nhiên thích hợp cho xác thực máy khách TLS. Hệ thống phải xác định vai trò đang yêu cầu và kiểm tra đúng mục đích.

### Thu hồi và vòng đời

Chứng chỉ có thể bị thu hồi trước ngày hết hạn nếu khóa riêng bị lộ, chủ thể thay đổi trạng thái hoặc chứng chỉ được cấp sai. Hệ thống có thể dùng CRL, OCSP hoặc cơ chế trạng thái khác tùy môi trường. Cần định nghĩa hành vi khi không truy vấn được dịch vụ kiểm tra thu hồi: từ chối, chấp nhận có điều kiện hay áp dụng chính sách dự phòng. Quyết định này ảnh hưởng trực tiếp tới mức độ rủi ro và tính sẵn sàng.

Ngoài kiểm tra tại thời điểm xác thực, tổ chức cần quản lý cấp phát, lưu trữ, luân chuyển, gia hạn và thu hồi khóa/chứng chỉ. Chứng chỉ hết hạn không tự xóa bản sao khóa riêng đã bị lộ; cần thu hồi và xử lý sự cố theo quy trình.

## 7. Tình huống thực tế: chứng chỉ bị sao chép

Giả sử một dịch vụ nội bộ có chứng chỉ hợp lệ cho danh tính `service-payments`. Chứng chỉ được phân phối tới các hệ thống cần xác thực dịch vụ. Kẻ tấn công lấy được bản sao chứng chỉ nhưng không lấy được khóa riêng.

Nếu máy chủ chỉ kiểm tra chứng chỉ do CA nội bộ ký rồi chấp nhận kết nối, kẻ tấn công có thể xuất trình bản sao và giả mạo dịch vụ. Chứng chỉ công khai không phải bí mật nên việc xuất trình nó không chứng minh quyền kiểm soát khóa.

Khi máy chủ yêu cầu PoP, nó gửi thử thách mới được ràng buộc với phiên. Kẻ tấn công chỉ có chứng chỉ không thể tạo chữ ký hợp lệ cho thử thách đó. Máy chủ từ chối phiên vì thiếu bằng chứng sở hữu.

Nếu kẻ tấn công lấy được cả khóa riêng, tình huống thay đổi: họ có thể ký thử thách và vượt qua PoP. Khi đó hệ thống cần phát hiện sự cố, thu hồi chứng chỉ, thay khóa, rà soát quyền và điều tra các phiên đã được xác thực. Nếu khóa được giữ trong HSM, cần đánh giá liệu kẻ tấn công có thể gọi chức năng ký thông qua tài khoản hoặc thiết bị bị chiếm quyền hay không.

Tình huống này cho thấy ba lớp bảo vệ có vai trò riêng:

- Chứng chỉ và chuỗi tin cậy liên kết khóa công khai với danh tính theo chính sách phát hành.
- PoP chứng minh khả năng sử dụng khóa riêng trong phiên hiện tại.
- Bảo vệ khóa, giám sát và phân quyền giới hạn hậu quả khi khóa hoặc thiết bị bị xâm phạm.

## 8. Kiểm thử và đánh giá hệ thống

Kiểm thử xác thực bằng chứng chỉ cần bao gồm cả trường hợp hợp lệ và các trường hợp cố tình vi phạm từng giả định. Một ca kiểm thử chỉ chứng minh “chứng chỉ hợp lệ thì đăng nhập thành công” chưa đủ để xác minh PoP hoặc chính sách từ chối.

| Ca kiểm thử | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Chứng chỉ và khóa khớp | Chứng chỉ tin cậy, khóa riêng tương ứng, thử thách mới | Xác thực thành công nếu các chính sách khác đạt |
| Chỉ có chứng chỉ | Bên gửi có chứng chỉ nhưng không thể ký thử thách | Từ chối |
| Khóa không khớp | Ký bằng khóa riêng không tương ứng với khóa công khai trong chứng chỉ | Từ chối |
| Chữ ký sai | Thay đổi chữ ký hoặc dữ liệu được ký | Từ chối |
| Phát lại phản hồi | Gửi lại chữ ký của một thử thách đã dùng | Từ chối |
| Thử thách hết hạn | Phản hồi được gửi sau thời hạn quy định | Từ chối |
| Thử thách sai phiên | Chữ ký gắn với phiên khác hoặc ngữ cảnh khác | Từ chối |
| Chứng chỉ hết hạn | Thời điểm kiểm tra nằm ngoài thời hạn hiệu lực | Từ chối |
| Chuỗi không tin cậy | CA phát hành không nằm trong miền tin cậy | Từ chối |
| Danh tính không khớp | SAN hoặc định danh không khớp đối tượng cần xác thực | Từ chối |
| Mục đích sai | EKU hoặc Key Usage không phù hợp vai trò | Từ chối |
| Chứng chỉ bị thu hồi | Trạng thái thu hồi cho biết không còn hợp lệ | Từ chối theo chính sách |
| Thuật toán không được phép | Chứng chỉ hoặc chữ ký dùng thuật toán bị cấm | Từ chối |
| Thiếu quyền | Xác thực thành công nhưng hành động không được cấp quyền | Từ chối hành động |

Ngoài kết quả cho phép/từ chối, cần kiểm tra các thuộc tính vận hành:

- Một thử thách đã được chấp nhận không thể dùng lại.
- Thử thách được ràng buộc với đúng dịch vụ, vai trò và phiên.
- Lỗi không làm lộ khóa riêng, dữ liệu nhạy cảm hoặc chi tiết nội bộ không cần thiết.
- Nhật ký ghi nhận danh tính đã xác thực, chứng chỉ hoặc fingerprint liên quan, kết quả xác thực, lý do từ chối và thời điểm theo chính sách bảo vệ dữ liệu.
- Thông tin bí mật như khóa riêng, mật khẩu bảo vệ khóa và dữ liệu xác thực không xuất hiện trong log.
- Hệ thống xử lý được trường hợp dịch vụ kiểm tra thu hồi tạm thời không khả dụng theo đúng chính sách đã công bố.
- Luân chuyển khóa và thay chứng chỉ không tạo khoảng thời gian mà hệ thống vô tình chấp nhận khóa cũ không còn được phép.

Kiểm thử âm tính cần được thực hiện trong môi trường kiểm thử được kiểm soát, với khóa và chứng chỉ thử nghiệm. Không dùng khóa riêng thật của hệ thống sản xuất để tạo tình huống tấn công.

## 9. Checklist khi thiết kế xác thực bằng chứng chỉ

Trước khi đưa cơ chế vào vận hành, hãy xác minh:

1. Danh tính nào được chứng chỉ đại diện và ai chịu trách nhiệm xác minh danh tính trước khi cấp chứng chỉ?
2. Trust anchor nào được chấp nhận, và ai quản lý danh sách tin cậy đó?
3. Chứng chỉ có đúng thời hạn, danh tính, Key Usage, EKU và chính sách cho vai trò xác thực không?
4. Giao thức có yêu cầu bằng chứng sở hữu khóa riêng hay chỉ nhận chứng chỉ?
5. Bằng chứng có gắn với thử thách mới, đúng phiên, đúng bên xác thực và đúng mục đích không?
6. Nonce có khó đoán, có thời hạn và có cơ chế chống dùng lại không?
7. Khóa riêng được lưu giữ và sử dụng như thế nào? Có thể xuất khóa hay chỉ gọi thao tác ký?
8. Ai có quyền yêu cầu thiết bị hoặc dịch vụ ký, và các yêu cầu đó có được giới hạn/giám sát không?
9. Chính sách thu hồi và xử lý khi không truy vấn được trạng thái thu hồi là gì?
10. Xác thực thành công được ánh xạ sang quyền nào? Có kiểm tra quyền riêng cho từng hành động không?
11. Quy trình xử lý khi khóa bị lộ, chứng chỉ cấp sai hoặc thiết bị đầu cuối bị chiếm quyền là gì?
12. Có kiểm thử phát lại, sai khóa, sai danh tính, sai mục đích và thiếu quyền hay chưa?

## Kết luận

Xuất trình chứng chỉ và chứng minh sở hữu khóa riêng là hai bước khác nhau. Chứng chỉ được xác minh theo chuỗi tin cậy và chính sách giúp liên kết khóa công khai với một danh tính hoặc vai trò. Bằng chứng sở hữu khóa riêng cho thấy bên đang kết nối có khả năng sử dụng khóa tương ứng trong phiên xác thực, thường thông qua chữ ký trên một thử thách mới và được ràng buộc ngữ cảnh.

PoP không chứng minh rằng con người cụ thể đang thao tác, khóa chưa từng bị đánh cắp, thiết bị đầu cuối an toàn hoặc chủ thể được quyền truy cập mọi tài nguyên. Một hệ thống vững chắc phải phối hợp xác minh chứng chỉ, PoP, bảo vệ khóa, kiểm tra trạng thái thu hồi, bảo vệ phiên và phân quyền. Hiểu đúng giới hạn của từng lớp giúp thiết kế cơ chế xác thực phù hợp với rủi ro thực tế.
