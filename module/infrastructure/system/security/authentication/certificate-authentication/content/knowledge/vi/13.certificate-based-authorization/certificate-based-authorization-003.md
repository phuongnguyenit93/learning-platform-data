# Điều kiện để xác thực bằng chứng chỉ đáp ứng yêu cầu nhiều yếu tố

Xác thực bằng chứng chỉ số (certificate-based authentication) thường chứng minh một chủ thể đang kiểm soát khóa riêng tương ứng với chứng chỉ được CA cấp. Khả năng kiểm soát khóa riêng là bằng chứng thuộc nhóm **yếu tố sở hữu** (something you have). Vì vậy, xác thực bằng chứng chỉ đơn lẻ thường là xác thực một yếu tố, dù chứng chỉ có chuỗi CA dài, khóa mạnh hoặc được lưu trên thiết bị đắt tiền.

Để đáp ứng yêu cầu xác thực nhiều yếu tố (multi-factor authentication, MFA), hệ thống phải kết hợp ít nhất hai yếu tố thuộc các nhóm khác nhau, hoặc sử dụng một bộ xác thực mật mã đa yếu tố được thiết kế để yêu cầu nhiều yếu tố khi kích hoạt. Ví dụ phổ biến là thẻ thông minh chứa khóa riêng kết hợp PIN, khóa phần cứng kết hợp xác minh sinh trắc học cục bộ, hoặc chứng chỉ máy khách kết hợp mật khẩu/OTP được kiểm tra độc lập.

Cần phân biệt chứng chỉ công khai với khóa riêng, bằng chứng sở hữu với yếu tố kích hoạt, xác thực với phân quyền và một thiết bị có nhiều thành phần với một bộ xác thực thực sự đa yếu tố. Bài học này trình bày các điều kiện đó trong phạm vi bảo mật và PKI tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Xác thực bằng chứng chỉ chứng minh điều gì?

Chứng chỉ X.509 là một cấu trúc dữ liệu được CA ký, liên kết khóa công khai với danh tính hoặc thuộc tính của một chủ thể. Chứng chỉ có thể chứa Subject, Subject Alternative Name (SAN), Subject Public Key Info (SPKI), thời hạn, Issuer, số sê-ri và các extension quy định mục đích sử dụng.

Chứng chỉ là dữ liệu công khai. Người nhận có thể xem hoặc sao chép chứng chỉ mà không cần bí mật của chủ thể. Do đó, **việc trình bày một tệp chứng chỉ không tự chứng minh người trình bày đang sở hữu khóa riêng**.

Trong một giao thức xác thực đúng, bên xác minh gửi hoặc tham gia vào một thử thách mật mã mới. Chủ thể dùng khóa riêng tương ứng để tạo chữ ký hoặc thực hiện phép toán chứng minh quyền kiểm soát khóa. Bên xác minh kiểm tra bằng khóa công khai trong chứng chỉ.

Quá trình này chứng minh rằng bên đang tham gia có khả năng sử dụng khóa riêng tại thời điểm xác thực, trong phạm vi giao thức và giả định bảo mật. Nó không tự chứng minh:

- Chủ thể là người thật được ghi trong chứng chỉ nếu quy trình định danh ban đầu không đáng tin.
- Thiết bị hoặc người dùng đang có mặt về mặt vật lý.
- Người dùng đã nhập PIN hoặc xác minh sinh trắc học.
- Danh tính được xác thực có quyền truy cập tài nguyên đang yêu cầu.
- Khóa riêng chưa từng bị sao chép hoặc sử dụng trái phép.
- Một yếu tố thứ hai đã được kiểm tra.

Đây là lý do chứng chỉ hợp lệ và chữ ký đúng không tự động đồng nghĩa với MFA.

## 2. Ba nhóm yếu tố xác thực

MFA dựa trên sự kết hợp của các nhóm bằng chứng khác nhau. Cách phân loại thông dụng gồm:

| Nhóm yếu tố | Ý nghĩa | Ví dụ |
|---|---|---|
| Something you know | Thông tin bí mật mà chủ thể biết | Mật khẩu, PIN, cụm mật khẩu |
| Something you have | Vật hoặc bộ xác thực mà chủ thể kiểm soát | Thẻ thông minh, token phần cứng, khóa mật mã trên thiết bị |
| Something you are | Đặc điểm sinh trắc học của chủ thể | Vân tay, khuôn mặt, mống mắt, giọng nói trong hệ thống phù hợp |

Một số hệ thống còn dùng yếu tố vị trí hoặc hành vi để đánh giá rủi ro, nhưng chúng không mặc nhiên thay thế hai yếu tố xác thực độc lập theo mọi tiêu chuẩn.

### Hai bước không nhất thiết là hai yếu tố

Hai lần nhập mật khẩu vẫn thuộc cùng nhóm knowledge. Hai chứng chỉ trên cùng một máy cũng không tự tạo ra hai nhóm yếu tố nếu cả hai đều chỉ chứng minh quyền kiểm soát khóa mà không có yếu tố độc lập khác.

Ví dụ:

- Mật khẩu + PIN: thường vẫn là hai bí mật thuộc nhóm knowledge.
- Chứng chỉ + mật khẩu: có thể là possession + knowledge nếu hai yếu tố được kiểm tra độc lập.
- Chứng chỉ + OTP từ ứng dụng hoặc token: thường là hai phương thức thuộc nhóm sở hữu; việc dùng hai thiết bị riêng có thể giảm phụ thuộc chung nhưng không tự tạo ra hai nhóm yếu tố. Chỉ tính thêm knowledge nếu có PIN/mật khẩu được kiểm tra như yếu tố kích hoạt độc lập theo tiêu chuẩn áp dụng.
- Thẻ thông minh + PIN kích hoạt khóa: có thể là bộ xác thực đa yếu tố nếu PIN thực sự cần thiết để sử dụng khóa và các yêu cầu bảo vệ được đáp ứng.
- Khóa phần cứng + xác minh sinh trắc học cục bộ: có thể là bộ xác thực đa yếu tố nếu sinh trắc học được dùng để kích hoạt phép toán khóa theo chính sách an toàn.

Không đếm số màn hình, số lần bấm hoặc số thông tin được hỏi. Hãy xác định bằng chứng nào được kiểm tra và mỗi bằng chứng thuộc nhóm yếu tố nào.

## 3. Khóa riêng mới là thành phần chứng minh yếu tố sở hữu

Trong xác thực dựa trên chứng chỉ, khóa công khai nằm trong chứng chỉ; khóa riêng được giữ bởi chủ thể hoặc bộ xác thực. Khóa riêng không nên được gửi cho bên xác minh. Chủ thể dùng khóa riêng để ký một thử thách hoặc tham gia phép trao đổi mật mã, còn bên xác minh dùng khóa công khai để kiểm tra.

Một luồng xác thực khái quát:

~~~text
Bên xác minh                         Chủ thể / bộ xác thực
     |                                         |
     |---- thử thách mới, ngữ cảnh phiên ----->|
     |                                         |
     |                         dùng khóa riêng |
     |                         tạo bằng chứng  |
     |<--- chứng chỉ + chữ ký/bằng chứng ------|
     |                                         |
     | kiểm tra đường dẫn chứng chỉ            |
     | kiểm tra chữ ký và thử thách            |
     | kiểm tra yếu tố thứ hai nếu yêu cầu     |
     |                                         |
     |---- chấp nhận hoặc từ chối ------------>|
~~~

Thử thách cần có tính mới và gắn với đúng phiên hoặc giao dịch. Nếu chỉ ký một chuỗi cố định, kẻ tấn công có thể ghi lại chữ ký rồi phát lại. Một challenge có nonce ngẫu nhiên, thời hạn ngắn và ngữ cảnh giao dịch giúp giảm nguy cơ replay.

Bằng chứng sở hữu khóa cần được gắn với chứng chỉ và danh tính đang xác minh. Bên xác minh phải kiểm tra khóa công khai trong chứng chỉ thực sự là khóa đã xác minh chữ ký, đồng thời áp dụng đầy đủ quy tắc PKI.

## 4. Chứng chỉ đơn lẻ có đáp ứng MFA không?

Thông thường, không. Khi người dùng trình bày chứng chỉ và chứng minh quyền kiểm soát khóa riêng, hệ thống có một bằng chứng thuộc nhóm sở hữu. Việc CA đã xác minh danh tính khi cấp chứng chỉ không phải là yếu tố xác thực thứ hai trong mỗi lần đăng nhập.

Quy trình cấp chứng chỉ (enrollment) và quy trình xác thực (authentication) là hai hoạt động khác nhau:

- **Enrollment:** tổ chức kiểm tra danh tính, quyền yêu cầu, thiết bị và quy trình cấp phát trước khi gắn khóa công khai với chứng chỉ.
- **Authentication:** tại mỗi lần truy cập, bên xác minh kiểm tra chứng chỉ và bằng chứng sử dụng khóa riêng.
- **Authorization:** sau khi xác thực, hệ thống quyết định chủ thể được phép thực hiện hành động nào.

Việc một nhân viên đã được kiểm tra giấy tờ hoặc gặp trực tiếp lúc enrollment không tự tạo thành yếu tố thứ hai ở các lần đăng nhập sau. Để một lần truy cập được xem là MFA, lần truy cập đó phải yêu cầu và kiểm tra đủ các yếu tố theo chính sách áp dụng.

### Các đặc điểm không tự tạo thêm yếu tố

Những thuộc tính sau không tự làm chứng chỉ đơn lẻ trở thành MFA:

- Chứng chỉ được CA gốc tin cậy ký.
- Chứng chỉ có nhiều extension hoặc nhiều SAN.
- Khóa dài hơn hoặc dùng thuật toán mạnh hơn.
- Chứng chỉ có thời hạn ngắn.
- Người dùng phải bấm nút xác nhận nhưng không có yếu tố độc lập được kiểm tra.
- Chứng chỉ được lưu trên một máy tính hoặc điện thoại.
- Chứng chỉ và khóa riêng được đặt trong cùng một tệp được mã hóa nhưng mật khẩu mở tệp không được yêu cầu hoặc không được kiểm tra trong lần xác thực.

Các đặc điểm này có thể cải thiện độ tin cậy, quản lý hoặc bảo vệ khóa, nhưng không thay đổi nguyên tắc phân loại yếu tố.

## 5. Kết hợp chứng chỉ với mật khẩu

Một mô hình phổ biến là yêu cầu người dùng xác thực bằng chứng chỉ và nhập mật khẩu cho tài khoản. Chứng chỉ chứng minh quyền kiểm soát khóa riêng; mật khẩu chứng minh người dùng biết một bí mật được hệ thống kiểm tra.

Luồng minh họa:

1. Người dùng bắt đầu đăng nhập và chọn chứng chỉ phù hợp.
2. Máy chủ gửi thử thách xác thực hoặc yêu cầu TLS client authentication.
3. Bộ xác thực sử dụng khóa riêng để tạo bằng chứng.
4. Máy chủ xác minh đường dẫn, chữ ký, danh tính và trạng thái chứng chỉ.
5. Ứng dụng yêu cầu mật khẩu cho tài khoản được liên kết.
6. Máy chủ kiểm tra mật khẩu bằng cơ chế lưu trữ và xác minh an toàn.
7. Chỉ khi cả hai yếu tố đạt yêu cầu, hệ thống mới tạo phiên MFA.

Mô hình này chỉ có ý nghĩa MFA khi:
- Chứng chỉ và mật khẩu được kiểm tra như hai yếu tố riêng.
- Mật khẩu không chỉ là dữ liệu phụ được gửi nhưng không được xác minh.
- Chứng chỉ thực sự yêu cầu bằng chứng sở hữu khóa riêng.
- Tài khoản, chứng chỉ và danh tính được liên kết chính xác.
- Phiên chỉ được cấp sau khi cả hai yếu tố hoàn tất.
- Cơ chế khôi phục và dự phòng không làm mất yêu cầu hai yếu tố.

Nếu mật khẩu chỉ dùng để mở một tệp chứa khóa riêng trên máy, cần phân tích kỹ hơn: mật khẩu có thực sự là yếu tố kích hoạt bộ xác thực và có được bảo vệ theo tiêu chuẩn liên quan hay không? Không nên mặc định mọi mật khẩu giải mã tệp đều tự động tạo thành MFA.

## 6. Thẻ thông minh kết hợp PIN

Thẻ thông minh (smart card) là ví dụ phổ biến về bộ xác thực mật mã. Khóa riêng có thể được tạo và lưu bên trong chip, được thiết kế để không xuất ra ngoài. Người dùng cần có thẻ và cung cấp PIN để kích hoạt thao tác ký hoặc xác thực.

Hai yếu tố được kết hợp:

- Thẻ và khóa riêng bên trong: something you have.
- PIN: something you know.

Luồng điển hình:

1. Người dùng đưa thẻ vào đầu đọc hoặc chạm thẻ vào thiết bị hỗ trợ.
2. Bộ xác thực yêu cầu PIN.
3. Thẻ kiểm tra PIN theo cơ chế được thiết kế.
4. Nếu PIN hợp lệ, thẻ cho phép thực hiện thao tác mật mã bằng khóa riêng.
5. Bên xác minh kiểm tra chữ ký bằng khóa công khai trong chứng chỉ.
6. Hệ thống ghi nhận trạng thái xác thực đã sử dụng bộ xác thực đa yếu tố theo chính sách.

Để mô hình này thực sự đáp ứng yêu cầu, PIN phải có vai trò kích hoạt khóa hoặc cho phép phép toán mật mã. Nếu người dùng nhập PIN để mở một màn hình nhưng khóa riêng vẫn có thể được sử dụng mà không cần PIN, PIN đó có thể chỉ là bước giao diện và không phải yếu tố thứ hai của thao tác xác thực.

### Điều kiện bảo vệ PIN

- PIN không được gửi tới máy chủ như một mật khẩu tài khoản nếu thiết kế yêu cầu xác minh cục bộ.
- Việc kiểm tra PIN nên diễn ra trong bộ xác thực hoặc thành phần bảo vệ phù hợp.
- Có giới hạn số lần nhập sai và cơ chế khóa/thử lại an toàn.
- PIN không được ghi vào log hoặc lưu ở dạng rõ.
- Thay đổi PIN và mở khóa thẻ phải có quy trình bảo đảm danh tính.
- Mất thẻ hoặc nghi ngờ lộ PIN phải kích hoạt quy trình thu hồi và cấp lại.

## 7. Khóa phần cứng và yếu tố kích hoạt cục bộ

Khóa phần cứng hoặc module bảo mật có thể giữ khóa riêng trong môi trường khó trích xuất. Thiết bị có thể yêu cầu PIN, nút chạm, xác minh sinh trắc học hoặc một thao tác xác nhận trước khi thực hiện chữ ký.

Không phải mọi thao tác kích hoạt đều là một yếu tố độc lập. Cần phân biệt:

- **Sự hiện diện của thiết bị:** có thể chứng minh thiết bị được kết nối hoặc đang được sử dụng.
- **Nút chạm:** thường xác nhận ý định hoặc sự hiện diện; tự nó không phải yếu tố knowledge hay inherence.
- **PIN:** có thể là yếu tố knowledge nếu được kiểm tra và bảo vệ đúng.
- **Sinh trắc học:** có thể là yếu tố inherence hoặc yếu tố kích hoạt theo khuôn khổ áp dụng.
- **Chữ ký bằng khóa riêng:** chứng minh khả năng sử dụng khóa thuộc bộ xác thực.

Một khóa phần cứng chỉ yêu cầu chạm nút có thể vẫn là xác thực một yếu tố sở hữu. Một khóa yêu cầu PIN hoặc sinh trắc học được xác minh an toàn trước khi dùng khóa có thể đáp ứng cấu trúc đa yếu tố, tùy tiêu chuẩn và cách triển khai.

## 8. Sinh trắc học dùng để kích hoạt khóa

Một số bộ xác thực dùng vân tay, khuôn mặt hoặc đặc điểm sinh trắc học khác để mở quyền sử dụng khóa riêng. Trong mô hình này, sinh trắc học không thay thế chứng chỉ. Nó là yếu tố kích hoạt bộ xác thực; phép toán khóa riêng vẫn cung cấp bằng chứng mật mã cho bên xác minh.

Điều kiện quan trọng:

- Việc so khớp sinh trắc học diễn ra trong thành phần bảo vệ phù hợp.
- Mẫu sinh trắc học không bị gửi hoặc lưu trữ không cần thiết ở bên xác minh.
- Khóa riêng chỉ được sử dụng sau khi phép xác minh sinh trắc học thành công.
- Có cơ chế chống giả mạo phù hợp với mức rủi ro.
- Có quy trình dự phòng khi cảm biến lỗi hoặc người dùng không thể xác minh.
- Cơ chế dự phòng không làm yếu yêu cầu MFA.
- Hệ thống tuân thủ quy định bảo vệ dữ liệu sinh trắc học.

Một số tiêu chuẩn không xem sinh trắc học là yếu tố độc lập có thể dùng một mình; chúng chỉ cho phép dùng sinh trắc học để kích hoạt một bộ xác thực vật lý. Vì vậy, phải kiểm tra định nghĩa của khuôn khổ bảo mật đang áp dụng thay vì suy luận từ việc có cảm biến vân tay hoặc camera.

## 9. Bộ xác thực đa yếu tố và xác thực hai bước

Có hai cách thiết kế thường gặp:

**Hai yếu tố được xác minh riêng:** hệ thống xác minh chứng chỉ và sau đó xác minh mật khẩu hoặc OTP. Mỗi yếu tố có quy trình kiểm tra riêng và cả hai cùng gắn với một lần đăng nhập.

**Một bộ xác thực mật mã đa yếu tố:** bộ xác thực yêu cầu người dùng cung cấp hai yếu tố để kích hoạt khóa, ví dụ thẻ thông minh và PIN. Bên xác minh nhận bằng chứng mật mã được tạo từ bộ xác thực đã được đánh giá là đa yếu tố theo tiêu chuẩn.

| Đặc điểm | Hai yếu tố riêng | Bộ xác thực mật mã đa yếu tố |
|---|---|---|
| Số lần kiểm tra phía dịch vụ | Thường có hai bước xác minh rõ | Có thể chỉ nhận một bằng chứng mật mã |
| Nơi kiểm tra yếu tố thứ hai | Có thể ở phía máy chủ | Có thể được kiểm tra cục bộ trong bộ xác thực |
| Ví dụ | Chứng chỉ + mật khẩu | Smart card + PIN |
| Điều cần chứng minh | Cả hai yếu tố đã được xác minh trong cùng phiên | Bộ xác thực chỉ tạo bằng chứng khi đủ yếu tố kích hoạt |
| Rủi ro cần xem xét | Liên kết tài khoản và phiên giữa hai bước | Độ tin cậy của phần cứng, PIN/biometric và cơ chế kích hoạt |

Một giao diện chỉ hiển thị một bước không có nghĩa hệ thống chỉ dùng một yếu tố. Ngược lại, hai màn hình liên tiếp không bảo đảm MFA nếu cả hai bước cùng thuộc một nhóm hoặc một bước không được kiểm tra thực sự.

## 10. Tính độc lập giữa các yếu tố

MFA có giá trị khi một sự cố đơn lẻ khó làm lộ hoặc vô hiệu hóa tất cả yếu tố. Tính độc lập không chỉ là khác tên hoặc khác giao diện; cần xem xét nơi lưu trữ, đường truyền, quyền kiểm soát và khả năng bị chiếm cùng lúc.

Ví dụ về sự phụ thuộc:

- Chứng chỉ và mật khẩu đều được lưu trong một tệp cấu hình không bảo vệ.
- Khóa riêng và mật khẩu tài khoản đều bị phần mềm độc hại trên cùng thiết bị lấy cắp.
- OTP được gửi tới cùng thiết bị đã chứa khóa riêng và không có bảo vệ bổ sung.
- PIN được lưu trong cùng bộ nhớ có thể đọc bởi tiến trình sử dụng khóa.
- Yếu tố thứ hai được kiểm tra ở một dịch vụ nhưng kết quả có thể bị giả mạo hoặc tái sử dụng ở dịch vụ khác.

Các biện pháp tăng tính độc lập:

- Giữ khóa riêng trong phần cứng hoặc vùng bảo vệ có kiểm soát truy cập.
- Kiểm tra mật khẩu/OTP ở thành phần xác minh có thẩm quyền.
- Liên kết hai bước với cùng nonce, phiên và giao dịch.
- Không cho phép tái sử dụng kết quả của yếu tố thứ hai giữa các phiên.
- Giới hạn quyền và thời hạn của phiên nếu một yếu tố thất bại.
- Giám sát thiết bị, token và kênh xác thực độc lập.
- Đánh giá rủi ro khi nhiều yếu tố cùng nằm trên một thiết bị.

Hai yếu tố có thể cùng hiện diện trên một thiết bị nhưng vẫn được xem là các yếu tố khác nhóm trong một số mô hình. Tuy nhiên, nếu thiết bị bị xâm nhập và kẻ tấn công có thể lấy cả hai bằng chứng, khả năng chống chịu thực tế sẽ giảm. Cần đánh giá cả định nghĩa tiêu chuẩn lẫn mô hình đe dọa.

## 11. Liên kết chứng chỉ với tài khoản và danh tính

Để kết hợp chứng chỉ với yếu tố thứ hai, hệ thống phải biết chứng chỉ thuộc về tài khoản nào và danh tính nào. Việc liên kết có thể dựa trên Subject, SAN, định danh chứng chỉ, issuer/serial, fingerprint hoặc bản ghi enrollment có thẩm quyền.

Không nên chỉ dựa vào Common Name hoặc một chuỗi tên dễ thay đổi. Cần có quy tắc xác định danh tính rõ ràng:

- CA nào được chấp nhận?
- Chứng chỉ phải chứa SAN hoặc thuộc tính nào?
- Issuer và serial được quản lý ra sao?
- Một tài khoản có thể có bao nhiêu chứng chỉ?
- Một chứng chỉ có thể gắn với nhiều tài khoản không?
- Khi đổi vai trò hoặc thiết bị, bản ghi liên kết được cập nhật thế nào?
- Chứng chỉ được cấp lại có giữ nguyên định danh hay tạo một credential mới?

Nếu chứng chỉ hợp lệ nhưng được liên kết nhầm tài khoản, yếu tố mật khẩu có thể xác minh cho một người trong khi chứng chỉ xác minh một người khác. Hệ thống phải bảo đảm hai yếu tố cùng chứng minh một chủ thể hoặc một danh tính được ủy quyền cụ thể.

## 12. Xác minh chứng chỉ vẫn là điều kiện bắt buộc

MFA không làm giảm yêu cầu kiểm tra PKI. Trước khi chấp nhận yếu tố sở hữu, bên xác minh cần thực hiện các kiểm tra phù hợp:

1. Xây dựng đường dẫn chứng chỉ đến trust anchor được cấu hình.
2. Xác minh chữ ký của từng chứng chỉ con.
3. Kiểm tra thời hạn notBefore và notAfter.
4. Kiểm tra trạng thái thu hồi bằng CRL, OCSP hoặc cơ chế được phê duyệt.
5. Xác minh SAN hoặc định danh tham chiếu phù hợp.
6. Kiểm tra Basic Constraints, Key Usage và Extended Key Usage.
7. Kiểm tra thuật toán, tham số và kích thước khóa.
8. Kiểm tra chính sách chứng chỉ và extension critical.
9. Xác minh bằng chứng quyền kiểm soát khóa riêng cho phiên hiện tại.

Một chứng chỉ bị thu hồi hoặc hết hạn không trở nên chấp nhận được chỉ vì người dùng nhập đúng mật khẩu. Tương tự, mật khẩu đúng không bù được chữ ký khóa riêng sai.

Mỗi yếu tố phải đạt yêu cầu riêng; chính sách kết hợp chỉ chấp nhận khi tất cả điều kiện bắt buộc đều đạt.

## 13. Xác thực, xác thực đa yếu tố và phân quyền là ba quyết định khác nhau

Sau khi hệ thống xác minh chứng chỉ và yếu tố thứ hai, nó mới có thể kết luận danh tính đã được xác thực theo mức bảo đảm tương ứng. Việc cấp quyền là bước tiếp theo.

| Giai đoạn | Câu hỏi | Ví dụ |
|---|---|---|
| Xác thực chứng chỉ | Chủ thể có kiểm soát khóa riêng tương ứng không? | Chữ ký challenge hợp lệ |
| Xác thực yếu tố thứ hai | Chủ thể có biết mật khẩu hoặc đã kích hoạt bộ xác thực bằng PIN/biometric không? | Mật khẩu đúng hoặc thẻ xác minh PIN thành công |
| Xác thực MFA | Các yếu tố bắt buộc có được kiểm tra trong cùng ngữ cảnh không? | Cả chứng chỉ và mật khẩu đều đạt |
| Phân quyền | Danh tính đã xác thực được phép làm gì? | Vai trò chỉ đọc hoặc phê duyệt giao dịch |

Một chứng chỉ có thể chứa thuộc tính vai trò, nhóm hoặc tổ chức, nhưng hệ thống không nên coi thuộc tính đó là quyền truy cập cuối cùng nếu chưa kiểm tra nguồn, thời điểm, chính sách và trạng thái hiện tại.

MFA tăng độ tin cậy của quá trình đăng nhập; nó không tự cấp quyền quản trị hoặc quyền truy cập mọi dữ liệu.

## 14. Gắn hai yếu tố với cùng phiên xác thực

Khi chứng chỉ và mật khẩu được xác minh ở hai bước, hệ thống cần bảo đảm cả hai thuộc cùng một lần đăng nhập. Nếu không, kẻ tấn công có thể kết hợp bằng chứng của các phiên khác nhau hoặc lợi dụng bước xác thực chưa hoàn tất.

Các yêu cầu:

- Tạo định danh phiên hoặc giao dịch trước khi bắt đầu.
- Dùng nonce hoặc challenge duy nhất cho phép chứng minh khóa riêng.
- Ràng buộc kết quả chứng chỉ với phiên đang xử lý.
- Ràng buộc kết quả mật khẩu/OTP với cùng tài khoản và phiên.
- Giới hạn thời gian giữa các bước.
- Hủy phiên nếu một bước thất bại hoặc hết hạn.
- Không cho phép tái sử dụng bằng chứng đã dùng.
- Chỉ phát hành session cookie, token hoặc quyền truy cập sau khi đủ yếu tố.

Nếu yếu tố thứ hai được kiểm tra qua dịch vụ khác, phản hồi cần được xác thực, có audience hoặc context phù hợp, có thời hạn ngắn và chống replay. Không nên chỉ truyền một cờ Boolean như `mfa=true` mà không có nguồn tin cậy và bằng chứng liên kết.

## 15. Chống phishing và relay

Chứng chỉ có thể hỗ trợ xác thực chống phishing khi phép chứng minh khóa riêng được ràng buộc với đúng verifier hoặc kênh giao tiếp. Tuy nhiên, việc dùng chứng chỉ không tự động bảo đảm mọi luồng xác thực đều chống phishing.

Các điều kiện quan trọng:

- Bằng chứng chữ ký gắn với challenge mới của đúng phiên.
- Challenge gắn với danh tính verifier, dịch vụ hoặc kênh theo cơ chế giao thức.
- Chứng chỉ được kiểm tra đúng tên máy chủ hoặc danh tính tham chiếu.
- Không cho phép một chữ ký chung có thể dùng lại ở nhiều dịch vụ.
- Người dùng hoặc bộ xác thực có cách xác nhận ngữ cảnh nếu cần.
- Yếu tố thứ hai không bị chuyển tiếp qua một kênh dễ bị chiếm.
- Phản hồi của yếu tố thứ hai không thể phát lại ở phiên khác.

Trong TLS client authentication, CertificateVerify được ràng buộc với transcript handshake, giúp chữ ký gắn với kết nối đang được thiết lập. Dù vậy, ứng dụng vẫn cần xác minh danh tính máy chủ, chứng chỉ, chính sách và quyền truy cập đúng cách. Nếu dùng mật khẩu hoặc OTP bổ sung, cần bảo vệ chúng trước phishing và relay theo mô hình phù hợp.

## 16. Trường hợp xác thực một yếu tố bị hiểu nhầm là MFA

| Cấu hình | Vì sao chưa chắc là MFA |
|---|---|
| Chứng chỉ máy khách không yêu cầu PIN | Chỉ có bằng chứng sở hữu khóa |
| Chứng chỉ + hai mật khẩu | Hai bí mật cùng nhóm knowledge |
| Hai chứng chỉ trên cùng token | Vẫn có thể chỉ là một nhóm possession |
| Chứng chỉ + nút chạm | Nút chạm có thể chỉ xác nhận ý định, không phải yếu tố độc lập |
| Chứng chỉ + màn hình xác nhận | Màn hình không tự chứng minh yếu tố thứ hai |
| Chứng chỉ + câu hỏi bảo mật | Câu trả lời vẫn thuộc nhóm knowledge và có thể yếu |
| Chứng chỉ + mật khẩu chỉ dùng để mở ứng dụng nhưng không ảnh hưởng thao tác khóa | Mật khẩu có thể không tham gia vào bộ xác thực |
| Chứng chỉ + OTP nhưng OTP không được xác minh | Không có yếu tố thứ hai thực sự |
| Chứng chỉ + thông tin thiết bị | Metadata thiết bị không tự động là yếu tố sở hữu độc lập |

Đánh giá đúng phải dựa trên cách hệ thống tạo, kiểm tra và ràng buộc từng bằng chứng, không dựa vào tên tính năng trong giao diện.

## 17. Xử lý khóa bị sao chép, thiết bị mất và yếu tố bị lộ

Một khóa riêng được lưu dưới dạng tệp có thể bị sao chép nếu quyền truy cập hoặc mã hóa không đủ mạnh. Nếu kẻ tấn công lấy được bản sao khóa, họ có thể chứng minh quyền kiểm soát khóa mà không cần thiết bị ban đầu.

Các biện pháp bảo vệ:

- Ưu tiên tạo khóa bên trong thẻ thông minh, TPM, HSM hoặc bộ xác thực phù hợp khi yêu cầu bảo đảm cao.
- Đánh dấu khóa không xuất được nếu kiến trúc hỗ trợ.
- Giới hạn quyền đọc và sử dụng khóa.
- Yêu cầu PIN hoặc xác minh sinh trắc học để kích hoạt thao tác nhạy cảm.
- Có giới hạn lần thử, cơ chế khóa và giám sát bất thường.
- Theo dõi thiết bị, chứng chỉ và tài khoản gắn với credential.
- Thu hồi chứng chỉ khi khóa bị lộ hoặc thiết bị mất theo chính sách.
- Thu hồi phiên, token và kết nối được tạo từ credential bị ảnh hưởng.
- Cấp lại khóa và chứng chỉ qua quy trình enrollment đã xác minh.

Nếu mật khẩu là yếu tố thứ hai nhưng cũng bị lưu cùng thiết bị bị xâm nhập, kẻ tấn công có thể chiếm cả hai yếu tố. Vì vậy, bảo vệ yếu tố thứ hai và quy trình phục hồi quan trọng không kém việc bảo vệ khóa riêng.

## 18. Quy trình enrollment và kích hoạt MFA

Một hệ thống certificate-based MFA cần kiểm soát từ lúc cấp credential đến lúc người dùng kích hoạt.

Quy trình tổng quát:

1. **Xác minh danh tính:** kiểm tra người dùng hoặc thiết bị theo chính sách định danh.
2. **Xác nhận quyền yêu cầu:** bảo đảm người yêu cầu có quyền nhận chứng chỉ cho vai trò và mục đích cụ thể.
3. **Tạo khóa:** tạo cặp khóa trong bộ xác thực hoặc môi trường được phê duyệt.
4. **Bảo vệ khóa riêng:** thiết lập quyền truy cập, non-exportability và cơ chế kích hoạt nếu có.
5. **Tạo CSR hoặc yêu cầu cấp:** ràng buộc khóa công khai với danh tính đã xác minh.
6. **Cấp chứng chỉ:** CA phát hành chứng chỉ với profile, Key Usage và EKU phù hợp.
7. **Liên kết tài khoản:** ghi nhận issuer, serial, fingerprint, chủ thể và thiết bị.
8. **Đăng ký yếu tố thứ hai:** thiết lập mật khẩu, PIN, OTP hoặc cơ chế kích hoạt được chấp nhận.
9. **Kiểm tra hoạt động:** thực hiện một lần xác thực thử, xác minh cả hai yếu tố và trạng thái phiên.
10. **Ghi nhận mức bảo đảm:** lưu phương thức, loại authenticator, chính sách và kết quả kiểm tra.

Nếu yếu tố thứ hai là PIN kích hoạt cục bộ, cần xác minh rằng bộ xác thực chỉ cho phép dùng khóa sau khi PIN được chấp nhận. Nếu yếu tố thứ hai được kiểm tra ở máy chủ, cần bảo đảm phản hồi được liên kết với đúng tài khoản và phiên.

## 19. Quản lý vòng đời và khôi phục

MFA chỉ đáng tin nếu các trạng thái thay đổi được xử lý đồng bộ. Các sự kiện cần có quy trình:

- Người dùng quên mật khẩu hoặc PIN.
- Thẻ thông minh bị khóa do nhập sai nhiều lần.
- Thiết bị hoặc khóa phần cứng bị mất.
- Khóa riêng nghi bị sao chép.
- Chứng chỉ hết hạn hoặc bị thu hồi.
- Người dùng chuyển vai trò hoặc rời tổ chức.
- Thiết bị bị loại khỏi quản lý.
- Yếu tố OTP hoặc phương tiện sinh trắc học không còn dùng được.
- Người dùng cần đăng ký thiết bị mới.

Quy trình khôi phục phải có mức bảo đảm tương đương hoặc cao hơn quy trình xác thực bình thường. Nếu người dùng có thể gọi hỗ trợ và chỉ cần trả lời vài câu hỏi dễ đoán để bỏ qua chứng chỉ lẫn mật khẩu, kẻ tấn công có thể nhắm vào quy trình khôi phục thay vì phá MFA.

Các nguyên tắc:

- Xác minh danh tính lại theo mức rủi ro.
- Thu hồi credential cũ khi cần.
- Không tự động sao chép khóa riêng sang thiết bị mới.
- Cấp chứng chỉ mới sau khi xác minh quyền và danh tính.
- Đăng ký lại yếu tố thứ hai bằng quy trình an toàn.
- Thu hồi phiên, token và phương tiện khôi phục cũ.
- Ghi audit trail và thông báo sự kiện quan trọng.

## 20. Chính sách phiên sau khi xác thực MFA

Sau khi đủ yếu tố, hệ thống có thể cấp một phiên hoặc token biểu thị mức bảo đảm đã đạt. Cần bảo vệ trạng thái này để không thể nâng quyền bằng cách giả mạo thuộc tính MFA.

Nên lưu hoặc truyền các thông tin cần thiết:
- Danh tính đã xác thực.
- Phương thức chứng chỉ và định danh credential.
- Yếu tố thứ hai đã được kiểm tra.
- Thời điểm xác thực gần nhất.
- Mức bảo đảm hoặc chính sách đã áp dụng.
- Ngữ cảnh phiên và thời hạn.
- Trạng thái thu hồi hoặc sự kiện rủi ro có thể làm mất hiệu lực.

Không nên coi một phiên MFA là có hiệu lực vô hạn. Với thao tác nhạy cảm, có thể yêu cầu xác thực lại hoặc xác nhận lại yếu tố theo thời gian, mức rủi ro và chính sách.

Nếu chứng chỉ bị thu hồi, mật khẩu bị đổi do nghi ngờ lộ hoặc thiết bị bị đánh dấu không an toàn, hệ thống cần đánh giá và thu hồi các phiên liên quan. MFA ở thời điểm đăng nhập không bảo đảm phiên vẫn an toàn mãi mãi.

## 21. Ví dụ kiến trúc và luồng xác thực

### Mô hình A: Chứng chỉ + mật khẩu

~~~text
Người dùng
   |
   | 1. Chọn chứng chỉ / thực hiện proof of possession
   v
Bộ xác thực ---- chứng chỉ + chữ ký challenge ----> Dịch vụ xác minh
                                                     |
                                                     | 2. Kiểm tra PKI
                                                     | 3. Ánh xạ tài khoản
                                                     v
                                                  Tài khoản
                                                     |
Người dùng ---- 4. Mật khẩu -----------------------> |
                                                     |
                                                     | 5. Kiểm tra mật khẩu
                                                     v
                                           Đạt cả hai yếu tố?
                                                /       \
                                              Có         Không
                                              |             |
                                        Cấp phiên MFA   Từ chối
~~~

Điều kiện: chữ ký challenge và mật khẩu đều phải được xác minh cho cùng tài khoản và cùng phiên. Không cấp phiên trước khi bước thứ hai hoàn tất.

### Mô hình B: Smart card + PIN

~~~text
Người dùng
   |
   | 1. Có thẻ
   v
Thẻ thông minh
   |
   | 2. Yêu cầu PIN
   v
Người dùng nhập PIN
   |
   | 3. Thẻ xác minh PIN cục bộ
   v
Khóa riêng được phép thực hiện chữ ký
   |
   | 4. Chữ ký challenge
   v
Bên xác minh
   |
   | 5. Kiểm tra chứng chỉ và chữ ký
   v
Xác thực bộ xác thực đa yếu tố theo chính sách
~~~

Trong mô hình này, máy chủ có thể chỉ thấy chứng chỉ và chữ ký. Việc PIN được kiểm tra an toàn bên trong thẻ hoặc bộ xác thực là một phần của bằng chứng về loại authenticator; hệ thống phải dựa vào profile, chứng nhận và quy trình quản lý phù hợp để tin thuộc tính đó.

## 22. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi chứng chỉ là hai yếu tố vì CA đã kiểm tra danh tính | Nhầm enrollment với authentication | Xác định yếu tố được kiểm tra ở mỗi lần đăng nhập |
| Chỉ gửi chứng chỉ, không chứng minh khóa riêng | Có thể chấp nhận dữ liệu chứng chỉ bị sao chép | Yêu cầu proof of possession bằng challenge mới |
| Dùng hai mật khẩu làm MFA | Cả hai thuộc nhóm knowledge | Kết hợp yếu tố thuộc nhóm khác |
| PIN chỉ mở giao diện | PIN không kích hoạt thao tác khóa | Ràng buộc PIN với việc sử dụng khóa trong authenticator |
| Khóa riêng có thể xuất tự do | Dễ bị sao chép và dùng từ thiết bị khác | Dùng kho khóa bảo vệ và giới hạn xuất |
| Chứng chỉ và mật khẩu liên kết sai tài khoản | Kết hợp hai danh tính khác nhau | Ánh xạ danh tính có thẩm quyền và kiểm tra nhất quán |
| Bước thứ hai không gắn với phiên | Có thể phát lại hoặc ghép kết quả giữa phiên | Dùng nonce, session binding và thời hạn |
| Chấp nhận chứng chỉ bị thu hồi vì OTP đúng | Một yếu tố bù cho lỗi yếu tố khác | Mỗi yếu tố phải đạt điều kiện bắt buộc |
| Cấp phiên trước khi hoàn tất yếu tố thứ hai | Phiên một yếu tố có thể bị dùng như MFA | Chỉ cấp phiên sau khi toàn bộ bước thành công |
| Quy trình khôi phục yếu hơn MFA | Kẻ tấn công bỏ qua cơ chế chính | Bảo vệ recovery với mức bảo đảm tương đương |
| Không thu hồi phiên khi credential bị lộ | Phiên cũ vẫn tiếp tục truy cập | Liên kết phiên với credential và hỗ trợ revoke |
| Ghi PIN, mật khẩu hoặc khóa vào log | Lộ bí mật xác thực | Chỉ log trạng thái, định danh và mã lỗi cần thiết |

## 23. Kiểm thử điều kiện MFA

Kiểm thử cần chứng minh hệ thống không chấp nhận một yếu tố đơn lẻ khi chính sách yêu cầu nhiều yếu tố.

| Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|
| Chứng chỉ hợp lệ, proof of possession đúng, mật khẩu đúng | Chấp nhận MFA nếu cả hai thuộc cùng tài khoản và phiên |
| Chứng chỉ hợp lệ nhưng không có proof of possession | Từ chối |
| Chứng chỉ hợp lệ nhưng mật khẩu sai | Từ chối |
| Mật khẩu đúng nhưng chứng chỉ bị thu hồi | Từ chối |
| Hai mật khẩu khác nhau nhưng không có yếu tố possession | Không được ghi nhận là MFA |
| Smart card đúng nhưng PIN sai | Không thực hiện chữ ký bằng khóa |
| PIN đúng nhưng không có thẻ/khóa | Không hoàn tất xác thực |
| Khóa riêng bị thay bằng khóa không khớp chứng chỉ | Chữ ký không xác minh được |
| Challenge cũ được phát lại | Từ chối |
| Kết quả mật khẩu từ phiên khác được ghép vào phiên hiện tại | Từ chối |
| Chứng chỉ hợp lệ nhưng ánh xạ sai tài khoản | Từ chối hoặc yêu cầu xử lý liên kết |
| Chứng chỉ hết hạn | Từ chối theo chính sách |
| Thiếu yếu tố thứ hai | Không cấp phiên MFA |
| Thiết bị mất và chứng chỉ đã thu hồi | Từ chối xác thực mới; xử lý phiên cũ |
| Khôi phục tài khoản qua quy trình dự phòng | Chỉ thành công khi đạt mức xác minh được phê duyệt |
| Người dùng nhập sai PIN quá giới hạn | Bộ xác thực khóa hoặc áp dụng chính sách bảo vệ |
| Sinh trắc học không đạt | Không cho phép kích hoạt khóa theo chính sách |

Ngoài kết quả chấp nhận/từ chối, cần kiểm tra log có ghi đúng phương thức, thời điểm, credential, yếu tố thất bại và mã chính sách mà không tiết lộ bí mật.

## 24. Tình huống luyện tập

**Tình huống 1: Người dùng chỉ cần chứng chỉ để đăng nhập**

Một nhân viên dùng chứng chỉ máy khách hợp lệ và chữ ký challenge để đăng nhập. CA đã xác minh danh tính nhân viên khi cấp chứng chỉ. Hệ thống có thể gọi đây là MFA không?

Không. Việc CA xác minh danh tính diễn ra trong enrollment. Lần đăng nhập chỉ kiểm tra quyền kiểm soát khóa riêng, tức bằng chứng thuộc nhóm sở hữu. Cần thêm yếu tố độc lập hoặc bộ xác thực đa yếu tố đủ điều kiện.

**Tình huống 2: Smart card và PIN**

Một hệ thống yêu cầu người dùng cắm thẻ thông minh và nhập PIN. Thẻ chỉ thực hiện chữ ký khi PIN được kiểm tra thành công bên trong chip. Đây có thể là MFA không?

Có thể. Thẻ/khóa là yếu tố sở hữu, PIN là yếu tố knowledge. Cần bảo đảm cơ chế kiểm tra PIN, bảo vệ khóa, giới hạn lần thử và profile của bộ xác thực đáp ứng tiêu chuẩn áp dụng.

**Tình huống 3: Chứng chỉ và hai mật khẩu**

Một ứng dụng yêu cầu chứng chỉ, mật khẩu tài khoản và một PIN khác. Có ba yếu tố không?

Không nhất thiết. Chứng chỉ chứng minh yếu tố sở hữu; mật khẩu và PIN đều thuộc nhóm knowledge. Đây thường vẫn là hai nhóm yếu tố, không phải ba.

**Tình huống 4: Chứng chỉ và nút chạm**

Một khóa phần cứng yêu cầu người dùng chạm nút trước khi ký challenge. Không có PIN hoặc sinh trắc học. Có thể khẳng định đây là MFA không?

Không thể chỉ dựa vào thao tác chạm. Nút chạm thường chứng minh sự hiện diện hoặc ý định, nhưng không tự động là một yếu tố xác thực độc lập. Cần xem profile và tiêu chuẩn của bộ xác thực.

**Tình huống 5: Chứng chỉ và OTP cùng điện thoại**

Người dùng có chứng chỉ trên điện thoại và tạo OTP bằng ứng dụng trên chính điện thoại đó. Đây có phải MFA không?

Thông thường không thể kết luận là MFA theo quy tắc hai nhóm yếu tố: chứng chỉ và OTP từ ứng dụng đều thường là bằng chứng thuộc nhóm sở hữu. Việc cùng thiết bị còn làm tăng rủi ro phụ thuộc chung. Nếu ứng dụng OTP yêu cầu PIN được kiểm tra an toàn để kích hoạt bộ xác thực, PIN có thể là yếu tố knowledge trong một bộ xác thực đa yếu tố nếu tiêu chuẩn và triển khai đáp ứng yêu cầu.

**Tình huống 6: Mật khẩu đúng nhưng chứng chỉ bị thu hồi**

Người dùng nhập đúng mật khẩu nhưng chứng chỉ đã bị CA thu hồi vì nghi ngờ khóa bị lộ. Hệ thống có thể cho đăng nhập vì đã có một yếu tố hợp lệ không?

Không. Khi chính sách yêu cầu cả hai yếu tố, từng yếu tố bắt buộc phải đạt. Mật khẩu đúng không bù cho credential đã bị thu hồi.

**Tình huống 7: Hai yếu tố thuộc hai tài khoản khác nhau**

Một phiên xác minh chứng chỉ thuộc tài khoản A, nhưng bước mật khẩu được thực hiện bằng tài khoản B. Hệ thống có thể ghép hai kết quả để tạo MFA không?

Không. Hai yếu tố phải được liên kết với cùng danh tính hoặc chủ thể được ủy quyền trong cùng ngữ cảnh xác thực. Ghép hai tài khoản khác nhau tạo ra kết quả không có ý nghĩa.

**Tình huống 8: Khôi phục tài khoản bằng hỗ trợ thủ công**

Người dùng mất thẻ và quên mật khẩu. Bộ phận hỗ trợ chỉ hỏi ngày sinh và cấp quyền bỏ qua MFA. Quy trình này có an toàn không?

Không nếu câu hỏi dễ đoán và quy trình không đạt mức xác minh tương đương. Kẻ tấn công có thể nhắm vào recovery để vượt qua cả hai yếu tố. Cần xác minh lại danh tính, thu hồi credential cũ và cấp lại theo quy trình được kiểm soát.

## 25. Checklist đánh giá một thiết kế certificate-based MFA

Trước khi phê duyệt thiết kế, hãy kiểm tra:

- Chứng chỉ được dùng để liên kết khóa công khai với danh tính nào?
- Bên xác minh có yêu cầu proof of possession bằng challenge mới không?
- Khóa riêng được bảo vệ ở đâu và có thể xuất ra ngoài không?
- Yếu tố thứ hai thuộc nhóm nào?
- Yếu tố thứ hai được kiểm tra ở máy chủ hay trong bộ xác thực?
- Nếu là PIN/biometric, nó có thực sự kích hoạt việc sử dụng khóa không?
- Hai yếu tố có độc lập đủ theo mô hình đe dọa và tiêu chuẩn áp dụng không?
- Chứng chỉ và yếu tố thứ hai có gắn với cùng tài khoản không?
- Hai bước có ràng buộc cùng phiên, nonce và thời hạn không?
- Chứng chỉ có được kiểm tra đường dẫn, SAN, thời hạn, thu hồi, Key Usage và EKU không?
- Phiên chỉ được cấp sau khi mọi yếu tố bắt buộc đạt không?
- Có chống replay và relay phù hợp không?
- Có chính sách thu hồi phiên khi chứng chỉ hoặc yếu tố thứ hai bị lộ không?
- Quy trình recovery có mức bảo đảm tương đương không?
- Log có đủ thông tin kiểm toán mà không ghi bí mật không?
- Có kiểm thử cả trường hợp thiếu, sai, hết hạn và bị thu hồi từng yếu tố không?

## 26. Quy trình ra quyết định

Khi xác định xác thực bằng chứng chỉ có đáp ứng yêu cầu MFA hay không, hãy đi theo trình tự:

1. **Xác định bằng chứng chứng chỉ:** kiểm tra chứng chỉ chỉ được trình bày hay có proof of possession bằng khóa riêng.
2. **Phân loại yếu tố sở hữu:** xác định khóa được giữ trong thiết bị nào, có thể sao chép không và được bảo vệ ra sao.
3. **Xác định yếu tố bổ sung:** mật khẩu, PIN, OTP hoặc sinh trắc học thuộc nhóm nào và được kiểm tra ở đâu.
4. **Kiểm tra kích hoạt:** nếu yếu tố thứ hai nằm trong authenticator, xác minh nó thực sự cần thiết để sử dụng khóa.
5. **Đánh giá tính độc lập:** xem xét liệu một sự cố trên cùng thiết bị hoặc tài khoản có thể làm lộ cả hai yếu tố không.
6. **Liên kết danh tính:** bảo đảm chứng chỉ và yếu tố bổ sung cùng thuộc một chủ thể trong cùng phiên.
7. **Xác minh PKI:** kiểm tra đường dẫn, chữ ký, thời hạn, thu hồi, SAN, Key Usage và EKU.
8. **Ràng buộc phiên:** dùng challenge mới, thời hạn và ngữ cảnh để chống replay hoặc ghép kết quả giữa phiên.
9. **Áp dụng chính sách:** chỉ chấp nhận khi đủ yếu tố và đạt mức bảo đảm được yêu cầu.
10. **Kiểm tra vòng đời:** bảo vệ enrollment, recovery, thu hồi, cấp lại và quản lý phiên.
11. **Lưu bằng chứng kiểm toán:** ghi phương thức và kết quả mà không lưu bí mật xác thực.

Xác thực bằng chứng chỉ có thể là nền tảng mạnh cho MFA vì nó cung cấp bằng chứng mật mã về quyền kiểm soát khóa riêng. Tuy nhiên, chứng chỉ đơn lẻ thường chỉ đại diện cho yếu tố sở hữu. Hệ thống chỉ đáp ứng yêu cầu nhiều yếu tố khi kết hợp thêm yếu tố độc lập được kiểm tra thực sự, hoặc dùng bộ xác thực mật mã đa yếu tố đáp ứng tiêu chuẩn áp dụng. Việc xác minh PKI, ràng buộc phiên, bảo vệ khóa và quy trình khôi phục đều phải nhất quán để mức bảo đảm MFA có ý nghĩa trong thực tế.
