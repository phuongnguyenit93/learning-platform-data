# Strong authentication

## Bối cảnh

Xác thực là điểm kiểm soát đầu tiên giữa một danh tính và tài nguyên mà danh tính đó muốn sử dụng. Một tài khoản có thể mở ra nhiều bề mặt tấn công: giao diện đăng nhập, API cấp token, cổng quản trị, hệ thống liên kết danh tính, luồng khôi phục tài khoản, thiết bị đầu cuối và cả thông tin xác thực của workload. Nếu một trong các điểm này xác thực yếu, kẻ tấn công có thể đi vòng qua những lớp gia cố khác để chiếm quyền truy cập.

Strong authentication là thiết kế và vận hành cơ chế xác thực đủ mạnh cho mức độ nhạy cảm của tài nguyên, đồng thời bảo vệ toàn bộ vòng đời thông tin xác thực. Mục tiêu không chỉ là yêu cầu người dùng nhập thêm một mã. Hệ thống cần xác minh đúng chủ thể, chống đánh cắp hoặc phát lại thông tin xác thực, hạn chế thử đoán, kiểm soát đăng ký và khôi phục yếu tố xác thực, cũng như thu hồi quyền truy cập khi có dấu hiệu bị xâm phạm.

Trong phạm vi quản lý bề mặt tấn công, xác thực mạnh giúp thu hẹp các đường tấn công qua danh tính. Nó cần được áp dụng nhất quán cho ứng dụng, API, hạ tầng cloud, tài khoản đặc quyền, nhà cung cấp danh tính và tài khoản dịch vụ. Chính sách có thể khác nhau theo rủi ro, nhưng mỗi ngoại lệ phải có chủ sở hữu, lý do, thời hạn và biện pháp bù đắp.

## Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt xác thực một yếu tố, đa yếu tố và xác thực chống lừa đảo.
- Chọn phương thức xác thực phù hợp với độ nhạy cảm của tài khoản và tài nguyên.
- Thiết kế các bước đăng ký, đăng nhập, xác thực tăng cường, khôi phục và thu hồi yếu tố.
- Bảo vệ phiên, token và danh tính máy khỏi việc chiếm đoạt hoặc sử dụng lại.
- Kiểm thử các đường tấn công thường gặp và theo dõi hiệu quả của kiểm soát xác thực.

## 1. Xác thực mạnh bảo vệ điều gì?

Xác thực trả lời câu hỏi “chủ thể đang truy cập là ai?”. Ủy quyền trả lời câu hỏi “chủ thể đó được phép làm gì?”. Hai chức năng liên quan chặt chẽ nhưng không thay thế nhau. Xác thực mạnh không thể sửa một chính sách phân quyền quá rộng; ngược lại, phân quyền tốt không ngăn được kẻ tấn công đăng nhập bằng danh tính đã bị chiếm đoạt.

Một yếu tố xác thực thường thuộc một trong ba nhóm:

| Nhóm yếu tố | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Điều người dùng biết | Mật khẩu, PIN | Phishing, tái sử dụng, rò rỉ, thử đoán |
| Thứ người dùng sở hữu | Khóa bảo mật, thiết bị tạo mã, chứng thư trên thiết bị | Mất thiết bị, sao chép bí mật, quy trình đăng ký hoặc khôi phục yếu |
| Đặc điểm sinh trắc học | Vân tay, khuôn mặt | Giả mạo cảm biến, lộ dữ liệu sinh trắc, phụ thuộc vào bảo vệ của thiết bị |

Xác thực đa yếu tố (MFA) kết hợp ít nhất hai nhóm yếu tố độc lập. Hai câu hỏi bảo mật, hai mật khẩu hoặc mật khẩu cùng PIN dùng chung một bí mật không tạo thành MFA. Việc yêu cầu nhiều bước cũng không tự động làm xác thực mạnh hơn nếu tất cả bước đều có thể bị đánh cắp qua cùng một kênh.

Mức bảo đảm còn phụ thuộc vào cách yếu tố được tạo, lưu, truyền và kiểm tra. Một mã dùng một lần có thể giảm rủi ro mật khẩu bị lộ, nhưng mã nhập thủ công vẫn có thể bị trang phishing thời gian thực chuyển tiếp. Một thông báo đẩy có thể bị lạm dụng bằng cách gửi liên tục để người dùng vô tình chấp thuận. Vì vậy, cần đánh giá khả năng chống phishing, chống phát lại, khả năng gắn với đúng dịch vụ và mức độ an toàn của quy trình khôi phục.

## 2. Xây dựng chính sách theo rủi ro

Không phải mọi tài khoản đều có cùng tác động khi bị chiếm đoạt. Trước khi chọn phương thức xác thực, hãy lập danh mục các loại danh tính và tài nguyên:

- Người dùng phổ thông truy cập chức năng ít nhạy cảm.
- Người dùng có quyền xem hoặc thay đổi dữ liệu nhạy cảm.
- Quản trị viên, người vận hành cloud, quản trị danh tính và tài khoản khẩn cấp.
- Tài khoản nhà cung cấp, đối tác và nhân viên hỗ trợ.
- Danh tính máy: dịch vụ, workload, pipeline triển khai, agent và tác vụ tự động.

Với từng nhóm, xác định tác động của việc chiếm đoạt, khả năng tiếp cận từ Internet, phạm vi quyền, mức độ nhạy cảm của dữ liệu và yêu cầu sẵn sàng. Từ đó đặt chính sách tối thiểu. Ví dụ, tài khoản quản trị nên sử dụng phương thức chống phishing và thiết bị được quản lý; thao tác thay đổi thông tin khôi phục hoặc cấp quyền đặc biệt có thể yêu cầu xác thực lại. Một ứng dụng nội bộ ít nhạy cảm có thể dùng chính sách khác, nhưng vẫn phải có kiểm soát chống thử đoán và quản lý phiên.

Chính sách nên xác định rõ:

1. Phương thức chính được chấp nhận và phương thức dự phòng.
2. Những hành động yêu cầu xác thực tăng cường (step-up authentication).
3. Điều kiện đăng ký, thay thế và xóa yếu tố xác thực.
4. Quy trình khôi phục khi người dùng mất thiết bị hoặc mất quyền truy cập.
5. Thời hạn phiên, điều kiện thu hồi và người có quyền phê duyệt ngoại lệ.

Không nên dùng một tín hiệu đơn lẻ như địa chỉ IP hoặc vị trí địa lý làm bằng chứng danh tính. Các tín hiệu rủi ro có thể hỗ trợ quyết định tăng cường xác thực, nhưng có thể sai lệch do VPN, mạng di động, thiết bị dùng chung hoặc kẻ tấn công kiểm soát một phần môi trường.

## 3. Ưu tiên phương thức chống phishing

### Passkey và WebAuthn

Passkey dựa trên cặp khóa mật mã. Thiết bị hoặc trình quản lý thông tin xác thực giữ khóa riêng; dịch vụ lưu khóa công khai để xác minh phản hồi. Trong mô hình WebAuthn, thông tin xác thực được ràng buộc với nguồn gốc (origin) của dịch vụ. Điều này giúp trình duyệt không thể dùng một thông tin xác thực hợp lệ cho một tên miền phishing khác.

Passkey thường đem lại trải nghiệm đăng nhập thuận tiện và khả năng chống phishing tốt. Khi triển khai, cần kiểm tra:

- Tên miền, origin và RP ID được cấu hình chính xác trên mọi môi trường.
- Quy trình đăng ký yêu cầu người dùng đã xác thực bằng một phương thức đủ tin cậy.
- Khóa công khai được gắn đúng tài khoản và có thể bị thu hồi khi thiết bị mất.
- Quy trình đồng bộ passkey, nếu được bật, phù hợp với chính sách thiết bị và tài khoản đồng bộ.
- Có phương án dự phòng an toàn, tránh làm yếu toàn bộ tài khoản xuống mức của phương thức yếu nhất.

Passkey đồng bộ qua hệ sinh thái có thể cải thiện khả năng khôi phục và tính tiện dụng. Với tài khoản có đặc quyền cao, tổ chức có thể yêu cầu khóa bảo mật phần cứng hoặc phương thức được quản lý chặt hơn. Quyết định cần dựa trên mô hình đe dọa, khả năng vận hành và rủi ro của tài khoản đồng bộ.

### Khóa bảo mật phần cứng

Khóa bảo mật FIDO2/WebAuthn hoặc thiết bị mật mã tương đương có thể cung cấp yếu tố sở hữu chống phishing. Với nhóm quản trị, nên cấp ít nhất một phương án dự phòng được bảo vệ và kiểm kê. Việc mất khóa phải kích hoạt quy trình thu hồi thông tin xác thực tương ứng và đánh giá các phiên đã đăng nhập.

### Ứng dụng tạo mã và thông báo đẩy

Mã TOTP từ ứng dụng xác thực tốt hơn việc dùng lại mật khẩu đơn thuần, nhưng mã có thể bị phishing hoặc chuyển tiếp theo thời gian thực. Hãy giới hạn thời gian hiệu lực, giới hạn số lần thử, bảo vệ bí mật seed khi đăng ký và không ghi seed hoặc mã vào log.

Thông báo đẩy cần hiển thị đủ ngữ cảnh, có giới hạn tần suất và ưu tiên xác nhận bằng số hoặc thao tác rõ ràng. Người dùng phải có cách báo cáo yêu cầu không do họ khởi tạo. Với tài khoản có rủi ro cao, không nên xem thông báo đẩy đơn thuần là phương thức chống phishing.

### SMS, cuộc gọi và email

SMS và cuộc gọi chịu rủi ro chuyển SIM, chiếm quyền nhà mạng, nghe lén hoặc chuyển tiếp. Email có thể dùng chung cơ chế khôi phục với tài khoản chính và thường không phải yếu tố độc lập đủ mạnh. Chỉ dùng các kênh này khi đã đánh giá rủi ro, giới hạn mục đích, thông báo rõ mức bảo đảm và có lộ trình chuyển sang phương thức mạnh hơn. Không để phương thức dự phòng yếu trở thành đường vòng mặc định cho tài khoản đặc quyền.

## 4. Bảo vệ mật khẩu khi vẫn cần sử dụng

Mật khẩu vẫn có thể là một phần của hệ thống xác thực. Hãy hỗ trợ mật khẩu dài, cho phép trình quản lý mật khẩu và dán mật khẩu, tránh quy tắc thành phần ký tự gây khó nhớ nhưng không tăng đáng kể độ an toàn. Kiểm tra mật khẩu mới với danh sách mật khẩu phổ biến hoặc đã bị lộ, đồng thời không tiết lộ mật khẩu nào đã khớp trong thông báo lỗi.

Không lưu mật khẩu dạng rõ hoặc mã hóa có thể giải ngược. Sử dụng hàm băm mật khẩu chuyên dụng có salt riêng cho từng tài khoản và tham số chi phí phù hợp với năng lực hệ thống. Bảo vệ kho hash, giới hạn truy cập vận hành và theo dõi việc thay đổi cấu hình. Khi có bằng chứng lộ lọt, buộc đặt lại thông tin xác thực bị ảnh hưởng và thu hồi phiên liên quan.

Giới hạn tốc độ đăng nhập theo nhiều tín hiệu như tài khoản, nguồn, thiết bị và cụm hành vi. Tránh khóa tài khoản vĩnh viễn chỉ vì nhiều lần đăng nhập sai, vì kẻ tấn công có thể lợi dụng để gây từ chối dịch vụ. Có thể dùng trì hoãn tăng dần, CAPTCHA theo rủi ro, thông báo bảo mật và quy trình mở khóa có kiểm soát. Thông báo lỗi nên tránh xác nhận tài khoản có tồn tại hay không.

## 5. Bảo vệ vòng đời yếu tố xác thực

### Đăng ký ban đầu

Kẻ tấn công có thể chiếm tài khoản ngay từ bước đăng ký yếu tố. Chỉ cho phép thêm yếu tố sau khi xác minh phiên hiện tại đủ tin cậy; với tài khoản nhạy cảm, yêu cầu xác thực lại bằng yếu tố hiện có hoặc phê duyệt theo quy trình. Hiển thị tên thiết bị, thời điểm và phương thức vừa đăng ký. Gửi cảnh báo qua kênh đã xác minh và cung cấp cách báo cáo hoạt động không mong muốn.

### Thay thế hoặc xóa yếu tố

Thay đổi yếu tố là hành động nhạy cảm vì có thể mở đường cho chiếm đoạt lâu dài. Yêu cầu xác thực tăng cường, kiểm tra rủi ro và áp dụng thời gian chờ hoặc phê duyệt bổ sung khi phù hợp. Thông báo cho người dùng về yếu tố được thêm hoặc xóa. Khi xóa yếu tố cuối cùng, phải kiểm tra chính sách tối thiểu của nhóm tài khoản.

### Khôi phục tài khoản

Khôi phục thường là mắt xích yếu nhất của MFA. Không sử dụng câu hỏi bảo mật có câu trả lời dễ đoán hoặc tìm thấy trên mạng. Mã khôi phục phải có entropy đủ lớn, chỉ hiển thị một lần, được lưu an toàn và có thể thu hồi. Nếu dùng bộ phận hỗ trợ, cần xác minh theo quy trình độc lập, ghi nhận người phê duyệt và kiểm soát rủi ro giả mạo nhân viên hoặc người dùng.

Sau khôi phục, hệ thống nên thu hồi hoặc đánh giá lại các phiên đang hoạt động, thông báo cho chủ tài khoản và cho phép báo cáo sự cố. Không tự động bỏ MFA vĩnh viễn chỉ vì người dùng không còn thiết bị. Quy trình khôi phục phải được kiểm thử thường xuyên như luồng đăng nhập chính.

### Thu hồi

Khi thiết bị mất, nhân sự rời tổ chức, nghi ngờ lộ bí mật hoặc tài khoản bị xâm phạm, cần thu hồi yếu tố tương ứng, phiên đăng nhập, refresh token và thông tin xác thực liên quan. Việc thu hồi phải lan truyền đến các ứng dụng phụ thuộc vào nhà cung cấp danh tính trong thời gian đã cam kết. Ghi lại ai yêu cầu, ai phê duyệt, thời điểm và phạm vi thu hồi.

## 6. Xác thực tăng cường và bảo vệ phiên

Không nhất thiết yêu cầu người dùng xác thực lại cho mọi thao tác. Hãy xác định các hành động có tác động lớn, chẳng hạn thay đổi phương thức MFA, thêm khóa API, tạo người dùng quản trị, xuất dữ liệu nhạy cảm, thay đổi thông tin thanh toán hoặc triển khai lên môi trường sản xuất. Trước hành động đó, yêu cầu step-up bằng phương thức phù hợp và gắn kết quả xác thực với phiên hoặc giao dịch cụ thể.

Một lần đăng nhập thành công không bảo đảm phiên luôn an toàn. Cookie phiên cần có thuộc tính Secure và HttpOnly, cấu hình SameSite phù hợp và chống CSRF ở các thao tác thay đổi trạng thái. Sinh lại mã phiên sau khi đăng nhập hoặc tăng quyền để tránh session fixation. Giới hạn thời gian không hoạt động và thời gian sống tối đa; cân nhắc rủi ro khi cho phép phiên kéo dài trên thiết bị dùng chung.

Access token nên có thời hạn ngắn phù hợp với khả năng vận hành. Refresh token cần được bảo vệ, xoay vòng và phát hiện việc tái sử dụng bất thường. Không đặt token trong URL, log, thông báo lỗi hoặc kho lưu trữ phía trình duyệt không phù hợp. Với ứng dụng native, sử dụng kho lưu trữ bảo mật của nền tảng. Khi đăng xuất hoặc thu hồi, cần xác định rõ token nào bị vô hiệu hóa ngay, token nào hết hạn theo thời gian và cách các dịch vụ nhận tín hiệu thu hồi.

Không ghi mật khẩu, mã OTP, seed TOTP, khóa riêng, mã khôi phục hoặc token đầy đủ vào log. Log sự kiện xác thực nên chứa định danh sự kiện, tài khoản nội bộ, thời gian, kết quả, phương thức, nguồn và mã tương quan cần thiết; che hoặc băm dữ liệu nhạy cảm theo chính sách. Bảo vệ log khỏi sửa đổi và giới hạn người có quyền đọc.

## 7. Danh tính máy và API

Strong authentication áp dụng cả cho workload, dịch vụ và pipeline. Không dùng chung một mật khẩu hoặc API key dài hạn cho nhiều ứng dụng. Ưu tiên danh tính workload do nền tảng cấp, chứng thư ngắn hạn, mTLS hoặc cơ chế liên kết danh tính có phạm vi hẹp. Mỗi workload cần danh tính riêng, quyền tối thiểu và khả năng thu hồi độc lập.

Nếu phải dùng API key, hãy tạo khóa ngẫu nhiên đủ mạnh, chỉ hiển thị khi cấp, lưu trong secret manager, gắn với chủ sở hữu và mục đích cụ thể, giới hạn phạm vi và thời hạn. Không nhúng khóa vào mã nguồn, image container, file cấu hình công khai hoặc log CI/CD. Có quy trình luân chuyển, phát hiện khóa bị lộ và kiểm tra khóa không còn được sử dụng trước khi thu hồi.

Đối với mTLS, xác minh chuỗi chứng thư, danh tính SAN, thời hạn, mục đích sử dụng và trạng thái thu hồi theo kiến trúc. Tránh chỉ kiểm tra rằng “có chứng thư”; phải xác minh chứng thư thuộc đúng workload được phép gọi API. Với token liên dịch vụ, kiểm tra issuer, audience, scope, thời hạn và chữ ký; không chấp nhận token hợp lệ về chữ ký nhưng được phát hành cho dịch vụ khác.

## 8. Liên kết danh tính và nhà cung cấp bên ngoài

Khi dùng SSO hoặc liên kết với nhà cung cấp danh tính, ứng dụng phải xác minh chữ ký, issuer, audience, thời hạn và các tham số chống giả mạo theo giao thức. Với luồng OAuth/OIDC, sử dụng redirect URI khớp chính xác, state và nonce khi phù hợp, PKCE cho ứng dụng công khai và không đặt client secret trong ứng dụng không thể giữ bí mật. Với SAML, kiểm tra chữ ký và điều kiện của assertion, thời gian hiệu lực, recipient và audience.

Chính sách MFA của nhà cung cấp cần được xác minh theo claim hoặc ngữ cảnh bảo đảm mà hệ thống thực sự tin cậy. Không suy ra rằng người dùng đã MFA chỉ vì đăng nhập qua SSO. Nếu nhà cung cấp bị xâm phạm hoặc cấu hình federation thay đổi, tổ chức cần khả năng tạm dừng liên kết, thu hồi phiên và chuyển sang quy trình khẩn cấp đã kiểm thử.

## 9. Luồng tham chiếu

Sơ đồ dưới đây minh họa một luồng đăng nhập có xác thực tăng cường. Mỗi bước phải có kiểm tra phía máy chủ; giao diện chỉ hỗ trợ trải nghiệm và không được quyết định quyền truy cập.

```mermaid
flowchart TD
    A[Người dùng yêu cầu đăng nhập] --> B[Ứng dụng chuyển tới IdP]
    B --> C[IdP kiểm tra thông tin xác thực]
    C --> D{Yếu tố và mức bảo đảm hợp lệ?}
    D -- Không --> E[Giới hạn thử, ghi sự kiện, từ chối]
    D -- Có --> F[Phát hành kết quả xác thực]
    F --> G[Ứng dụng xác minh issuer, audience, chữ ký và thời hạn]
    G --> H[Tạo phiên an toàn]
    H --> I{Thao tác có rủi ro cao?}
    I -- Không --> J[Thực hiện theo quyền đã cấp]
    I -- Có --> K[Step-up authentication]
    K --> L{Step-up thành công?}
    L -- Không --> M[Từ chối thao tác và ghi sự kiện]
    L -- Có --> N[Kiểm tra quyền và ràng buộc giao dịch]
    N --> O[Thực hiện thao tác]
```

Ví dụ: một quản trị viên đăng nhập vào cổng cloud bằng khóa bảo mật. Sau khi xác minh, hệ thống cấp phiên có thời hạn. Khi quản trị viên muốn tạo khóa truy cập mới, cổng yêu cầu xác thực lại, kiểm tra quyền quản trị phù hợp, ghi nhận lý do và gửi thông báo. Nếu thiết bị bảo mật bị báo mất, quy trình thu hồi vô hiệu hóa yếu tố đó và các phiên liên quan, sau đó yêu cầu đăng ký lại qua quy trình xác minh có kiểm soát.

## 10. Kiểm thử và xác minh kiểm soát

Kiểm thử cần bao phủ cả đường đi hợp lệ và các nhánh lỗi. Có thể tổ chức theo các nhóm sau:

| Nhóm kiểm thử | Tình huống cần xác minh | Kết quả mong đợi |
|---|---|---|
| Đăng nhập | Thử mật khẩu sai liên tục, credential stuffing, dò tài khoản | Có giới hạn tốc độ, thông báo không tiết lộ tài khoản, sự kiện được ghi nhận |
| MFA | Dùng lại OTP, OTP hết hạn, gửi nhiều push, từ chối push lạ | Mã cũ bị từ chối, tần suất bị giới hạn, hành vi bất thường được cảnh báo |
| Chống phishing | Dùng trang có origin khác để yêu cầu passkey | Trình duyệt không chấp nhận thông tin xác thực cho origin không khớp |
| Đăng ký yếu tố | Thử thêm khóa từ phiên yếu hoặc phiên đã hết hạn | Máy chủ yêu cầu xác thực lại hoặc từ chối |
| Khôi phục | Thử dùng mã khôi phục đã sử dụng, giả mạo yêu cầu hỗ trợ | Mã đã dùng bị từ chối; quy trình hỗ trợ cần bằng chứng và phê duyệt |
| Phiên và token | Dùng refresh token cũ sau khi xoay vòng, token sai audience | Token bị từ chối; tái sử dụng được phát hiện; không cấp quyền chéo dịch vụ |
| Thu hồi | Thu hồi yếu tố khi có phiên đang hoạt động | Phiên và token liên quan bị xử lý theo SLA thu hồi đã công bố |
| Danh tính máy | Dùng chứng thư hết hạn hoặc token của workload khác | Kết nối bị từ chối và sự kiện có thể truy vết |

Kiểm thử phải được thực hiện trong môi trường và phạm vi được phép. Không thử credential stuffing trên tài khoản thật hoặc dịch vụ bên ngoài nếu chưa có ủy quyền và giới hạn rõ ràng. Dùng tài khoản thử nghiệm, dữ liệu giả và kịch bản mô phỏng để tránh ảnh hưởng người dùng.

Ngoài kiểm thử chức năng, hãy rà soát cấu hình IdP, ứng dụng, API gateway, secret manager, hệ thống log và quy trình hỗ trợ. Kiểm tra đường dự phòng, tài khoản khẩn cấp và tích hợp cũ vì đây thường là nơi chính sách mới chưa được áp dụng đầy đủ.

## 11. Chỉ số vận hành

Các chỉ số giúp phát hiện khoảng cách giữa chính sách và thực tế:

- Tỷ lệ tài khoản thuộc nhóm nhạy cảm đã đăng ký phương thức chống phishing.
- Tỷ lệ MFA được áp dụng trên các điểm đăng nhập và API có yêu cầu.
- Số tài khoản còn sử dụng SMS, email hoặc phương thức dự phòng yếu.
- Số lần đăng nhập bất thường, thử đoán, MFA fatigue và tái sử dụng refresh token.
- Thời gian trung bình từ khi báo mất thiết bị đến khi thu hồi yếu tố và phiên.
- Tỷ lệ tài khoản có yếu tố dự phòng hợp lệ và đã kiểm thử khôi phục.
- Số API key hoặc chứng thư quá hạn, dùng chung, không có chủ sở hữu hoặc không rõ mục đích.
- Số ngoại lệ chính sách đã quá hạn hoặc không có người chịu trách nhiệm.

Không tối ưu chỉ số bằng cách ép người dùng đăng ký nhanh hoặc giảm bước xác minh. Cần theo dõi cả tỷ lệ hoàn tất, tỷ lệ khóa nhầm, thời gian hỗ trợ và sự cố khôi phục để cân bằng an toàn với khả năng sử dụng.

## 12. Sai lầm thường gặp

**Bật MFA nhưng để khôi phục yếu.** Kẻ tấn công bỏ qua MFA bằng cách chiếm email, giả mạo hỗ trợ hoặc khai thác câu hỏi bảo mật. Hãy kiểm thử toàn bộ vòng đời và bảo vệ kênh khôi phục ở mức tương xứng.

**Coi mọi MFA là tương đương.** OTP và push có thể bị chuyển tiếp hoặc lạm dụng; phương thức chống phishing có khả năng ràng buộc với dịch vụ tốt hơn. Chính sách phải phân biệt mức bảo đảm.

**Bỏ quên tài khoản đặc quyền và tài khoản máy.** Một số tài khoản không đăng nhập qua giao diện người dùng nhưng có quyền lớn trong cloud, CI/CD hoặc API. Đưa chúng vào kiểm kê danh tính và quản lý vòng đời.

**Không thu hồi phiên sau sự cố.** Đổi mật khẩu không nhất thiết vô hiệu hóa token đã phát hành. Quy trình ứng phó phải bao gồm phiên, refresh token, khóa API, chứng thư và các liên kết federation liên quan.

**Dựa hoàn toàn vào nhà cung cấp SSO.** SSO giảm số mật khẩu và tập trung chính sách, nhưng cấu hình sai hoặc tài khoản quản trị IdP bị chiếm đoạt có thể ảnh hưởng nhiều ứng dụng. Bảo vệ quản trị IdP, giám sát thay đổi cấu hình và kiểm thử phương án khẩn cấp.

## 13. Checklist triển khai

- [ ] Đã kiểm kê danh tính người dùng, đặc quyền, nhà cung cấp và workload.
- [ ] Mỗi nhóm danh tính có mức xác thực tối thiểu gắn với tác động khi bị chiếm đoạt.
- [ ] Tài khoản đặc quyền sử dụng phương thức chống phishing phù hợp.
- [ ] Quy trình đăng ký, thay thế, xóa và khôi phục yếu tố yêu cầu bằng chứng đủ mạnh.
- [ ] Mật khẩu được lưu bằng hàm băm chuyên dụng; đăng nhập có giới hạn thử và giám sát.
- [ ] Phiên, cookie, access token và refresh token được bảo vệ và có cơ chế thu hồi.
- [ ] API và workload có danh tính riêng, quyền tối thiểu và thông tin xác thực có vòng đời.
- [ ] Liên kết SSO xác minh đầy đủ issuer, audience, chữ ký, thời hạn và tham số chống giả mạo.
- [ ] Log không chứa bí mật xác thực và có thể truy vết các sự kiện quan trọng.
- [ ] Các kịch bản phishing, khôi phục, mất thiết bị, thu hồi và tài khoản khẩn cấp đã được kiểm thử.
- [ ] Ngoại lệ có người chịu trách nhiệm, lý do, biện pháp bù đắp và ngày hết hạn.

## 14. Bài tập áp dụng

Một công ty có cổng quản trị cloud, ứng dụng quản lý khách hàng và pipeline triển khai. Nhân viên đang dùng mật khẩu cùng mã OTP; quản trị viên có thể khôi phục tài khoản qua email; pipeline dùng một API key tĩnh được chia sẻ giữa nhiều dự án.

Hãy lập phương án gia cố theo các bước:

1. Liệt kê danh tính, điểm đăng nhập và tài nguyên có thể bị ảnh hưởng khi thông tin xác thực bị chiếm đoạt.
2. Chọn phương thức xác thực tối thiểu cho nhân viên, quản trị viên và workload; giải thích vì sao mức bảo đảm khác nhau.
3. Thiết kế lại đăng ký MFA, khôi phục và thu hồi khi thiết bị bị mất.
4. Đề xuất cách thay API key dùng chung bằng danh tính workload hoặc khóa riêng theo dự án, có phạm vi và thời hạn.
5. Viết ít nhất năm ca kiểm thử bao gồm phishing, khôi phục yếu, token bị phát lại và thu hồi phiên.
6. Chọn các chỉ số để xác minh sau triển khai rằng đường tấn công qua danh tính đã giảm.

Một phương án tốt phải giải thích được cả cách kiểm soát hoạt động lẫn bằng chứng chứng minh kiểm soát có hiệu lực. Hãy ghi rõ giả định, chủ sở hữu, hệ thống phụ thuộc và thời gian xử lý khi xảy ra sự cố.

## Kết luận

Xác thực mạnh là một tập hợp kiểm soát xuyên suốt vòng đời danh tính. Ưu tiên phương thức chống phishing cho tài khoản nhạy cảm, bảo vệ mật khẩu và phiên khi còn sử dụng, kiểm soát chặt đăng ký và khôi phục, đồng thời quản lý danh tính máy như một phần của bề mặt tấn công. Khi các luồng chính, luồng dự phòng và quy trình thu hồi đều được kiểm thử, tổ chức có thể giảm đáng kể khả năng kẻ tấn công biến một thông tin xác thực bị lộ thành quyền truy cập lâu dài.
