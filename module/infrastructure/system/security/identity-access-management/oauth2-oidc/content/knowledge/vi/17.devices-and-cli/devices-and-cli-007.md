# Nguy cơ phishing qua user code và màn hình xác nhận

OAuth 2.0 Device Authorization Grant (thường gọi là Device Flow) cho phép thiết bị có bàn phím, màn hình hoặc trình duyệt hạn chế đăng nhập bằng cách nhờ người dùng hoàn tất xác thực trên một thiết bị khác. Luồng này phù hợp với TV, thiết bị IoT có giao diện tối giản, CLI trên máy chủ từ xa hoặc thiết bị không thuận tiện mở trình duyệt đầy đủ.

Device Flow giảm nhu cầu nhập mật khẩu trực tiếp trên thiết bị hạn chế, nhưng tạo ra một rủi ro phishing riêng: kẻ tấn công có thể khởi tạo một giao dịch Device Flow của chính chúng, sau đó dụ nạn nhân nhập user code của giao dịch đó vào trang xác minh thật của nhà cung cấp danh tính. Nếu nạn nhân đăng nhập và chấp thuận, thiết bị của kẻ tấn công có thể nhận token. Người dùng đã xác thực với đúng nhà cung cấp, nhưng lại cấp quyền cho nhầm thiết bị/client.

Vì vậy, user code và màn hình xác nhận là một phần của ranh giới bảo mật. Người dùng phải hiểu mã đang ghép nối thiết bị nào, ứng dụng nào yêu cầu quyền gì và họ đang chấp thuận cho ai.

## 1. Device Authorization Grant hoạt động thế nào?

Trong Device Flow, thiết bị bắt đầu yêu cầu cấp quyền tại Authorization Server (AS). AS trả về các giá trị để thiết bị hiển thị cho người dùng và một credential riêng để thiết bị polling token endpoint. Người dùng dùng một thiết bị có trình duyệt để mở verification URI, nhập user code, đăng nhập và xác nhận yêu cầu. Sau khi người dùng chấp thuận, thiết bị ban đầu có thể nhận access token bằng cách polling.

Các giá trị quan trọng:

| Giá trị | Mục đích | Ai sử dụng? |
|---|---|---|
| device_code | Mã giao dịch bí mật để client polling token endpoint và nhận kết quả cấp quyền. | Thiết bị/client khởi tạo flow. |
| user_code | Mã ngắn, dễ nhập để liên kết trình duyệt của người dùng với giao dịch thiết bị đang chờ. | Người dùng nhập tại verification URI. |
| verification_uri | Địa chỉ chính thức để người dùng mở và hoàn tất xác minh. | Người dùng trên thiết bị có trình duyệt. |
| verification_uri_complete | URI có thể chứa sẵn user code để giảm thao tác nhập, nếu AS cung cấp. | Trình duyệt/thiết bị quét QR theo hướng dẫn của client. |
| expires_in | Thời gian giao dịch còn hiệu lực. | Client và AS. |
| interval | Khoảng thời gian tối thiểu giữa các lần polling token endpoint. | Client. |

device_code và user_code không thể thay thế nhau. device_code là credential dùng ở phía client để theo dõi giao dịch và phải được giữ kín. user_code là mã ghép nối được thiết kế để người dùng nhập; nó có thời hạn ngắn và phải được bảo vệ bằng giới hạn thử sai. Không hiển thị device_code cho người dùng, không đưa nó vào URL, log hoặc mã QR.

Luồng chuẩn ở mức khái quát:

~~~text
1. Thiết bị -> Authorization Server: device authorization request
2. Authorization Server -> Thiết bị: device_code, user_code, verification_uri,
   expires_in và interval
3. Thiết bị hiển thị verification_uri và user_code
4. Thiết bị -> Authorization Server: polling token endpoint theo interval
5. Người dùng mở verification_uri, nhập user_code và đăng nhập
6. Authorization Server hiển thị client, quyền yêu cầu và lựa chọn chấp thuận/từ chối
7. Người dùng chấp thuận hoặc từ chối
8. Thiết bị polling tiếp; nhận access token nếu được chấp thuận
~~~

Trong khi người dùng chưa hoàn tất, token endpoint có thể trả trạng thái authorization_pending. Client tiếp tục polling theo interval đã được cấp. Nếu polling quá nhanh, AS có thể trả slow_down; client phải tăng khoảng chờ. Khi hết thời hạn hoặc người dùng từ chối, client dừng polling và thông báo kết quả phù hợp.

## 2. Vì sao user code có thể bị lợi dụng để phishing?

User code là một mã ghép nối giữa thiết bị đang chờ và trình duyệt của người dùng. Kẻ tấn công có thể khởi tạo một giao dịch trên thiết bị hoặc client do chúng kiểm soát, nhận user_code và verification_uri hợp lệ từ OP, rồi thuyết phục nạn nhân nhập mã đó.

Kịch bản tấn công:

1. Kẻ tấn công khởi tạo Device Flow từ client của chúng, ví dụ một CLI giả mạo hoặc một ứng dụng đang chạy trên máy chủ của kẻ tấn công.
2. OP cấp device_code và user_code cho giao dịch của kẻ tấn công.
3. Kẻ tấn công gửi user_code cho nạn nhân qua tin nhắn, cuộc gọi, email hoặc một trang hướng dẫn giả, yêu cầu “xác minh thiết bị”, “kích hoạt tài khoản” hoặc “hoàn tất đăng nhập”.
4. Nạn nhân tự mở verification URI chính thức của OP và nhập user_code. Địa chỉ trang có thể hoàn toàn đúng, nên trình duyệt không nhất thiết hiển thị cảnh báo phishing.
5. OP hiển thị màn hình đăng nhập và xác nhận. Nếu nội dung không giúp người dùng nhận ra client/thiết bị lạ hoặc người dùng chấp thuận theo lời kẻ tấn công, giao dịch của kẻ tấn công được phê duyệt.
6. Client của kẻ tấn công tiếp tục polling bằng device_code riêng và nhận token.
7. Kẻ tấn công dùng token để truy cập resource trong phạm vi đã được cấp.

~~~text
Kẻ tấn công                 OP thật                    Nạn nhân
     |                         |                           |
     |-- Khởi tạo Device Flow ->|                           |
     |<- device_code_A, user_code_A -----------------------|
     |                                                     |
     |-- Gửi user_code_A qua tin nhắn/cuộc gọi ------------>|
     |                                                     |
     |                         |<-- Mở verification URI ---|
     |                         |<-- Nhập user_code_A -------|
     |                         |--- Hiển thị client/quyền ->|
     |                         |<-- Chấp thuận -------------|
     |                                                     |
     |-- Poll bằng device_code_A ->|                       |
     |<- Access token -------------|                       |
     |                                                     |
~~~

Đây là phishing qua ghép nối thiết bị. Nạn nhân có thể không hề cung cấp mật khẩu hoặc OTP cho kẻ tấn công; họ tự xác thực với OP thật và vô tình chấp thuận giao dịch do kẻ tấn công khởi tạo. Vì thế, chỉ nhắc người dùng “kiểm tra trang web có HTTPS” là chưa đủ.

## 3. User code không phải mật khẩu, nhưng vẫn cần bảo vệ

User code không phải access token và không trực tiếp cho phép gọi API. Tuy nhiên, người có user code có thể hoàn tất bước liên kết giao dịch nếu họ truy cập verification URI và xác thực thành công. Do đó, user code có giá trị bảo mật trong thời gian giao dịch đang chờ.

Các nguyên tắc:

- Không chia sẻ user code với người gọi điện, nhắn tin hoặc hướng dẫn từ nguồn không xác minh được.
- Không nhập user code chỉ vì ai đó yêu cầu “xác minh”, “mở khóa”, “hỗ trợ kỹ thuật” hoặc “kích hoạt”.
- Chỉ dùng verification URI được hiển thị bởi ứng dụng/thiết bị mà chính người dùng đang chủ động thiết lập.
- Kiểm tra tên ứng dụng, thiết bị, tổ chức và quyền trên màn hình xác nhận trước khi chấp thuận.
- Nếu mã hết hạn hoặc có dấu hiệu bị lộ, hủy giao dịch và bắt đầu lại từ thiết bị đáng tin cậy.
- Không gửi user code qua ticket hỗ trợ hoặc kênh chat công khai; nhân viên hỗ trợ không cần mã này để chẩn đoán thông thường.

User code thường được thiết kế ngắn và dễ nhập, nên không thể dựa vào độ dài để chống mọi hình thức đoán mã. AS phải áp dụng entropy phù hợp, thời hạn ngắn, giới hạn số lần thử, giám sát lạm dụng và cơ chế khóa/chặn theo rủi ro.

## 4. Màn hình xác nhận cần cho người dùng biết điều gì?

Màn hình xác nhận là điểm người dùng quyết định có gắn tài khoản của mình với giao dịch đang chờ hay không. Một màn hình chỉ hiển thị “Bạn có muốn tiếp tục?” hoặc một tên ứng dụng chung chung không cung cấp đủ thông tin để phát hiện phishing.

Màn hình xác nhận nên hiển thị rõ:

| Thông tin | Mục đích |
|---|---|
| Tên client/ứng dụng đã đăng ký | Giúp người dùng nhận ra ai đang yêu cầu quyền. |
| Publisher hoặc tổ chức sở hữu ứng dụng, nếu đã xác minh | Giảm nhầm lẫn giữa ứng dụng thật và tên giả mạo. |
| Loại thiết bị hoặc mô tả thiết bị do client cung cấp theo chính sách | Giúp người dùng đối chiếu với thiết bị đang cài đặt. |
| Tài khoản đang được dùng để xác thực | Tránh vô tình cấp quyền bằng tài khoản khác. |
| Resource/API và scope được yêu cầu | Giải thích dữ liệu hoặc hành động ứng dụng có thể truy cập. |
| Thời điểm và trạng thái yêu cầu | Giúp nhận ra yêu cầu bất ngờ hoặc đã cũ. |
| Nút từ chối rõ ràng | Cho phép dừng giao dịch mà không bị ép buộc. |

Tên, logo và mô tả client cần đến từ metadata đã được quản lý hoặc xác minh của AS; không nên hiển thị nội dung tùy ý do client gửi mà không kiểm soát. Nếu client là ứng dụng nội bộ, màn hình có thể nêu tổ chức và môi trường tương ứng. Nếu quyền yêu cầu quá rộng so với tác vụ, người dùng cần có cách nhận biết và từ chối.

Màn hình xác nhận phải phân biệt đăng nhập với cấp quyền. Người dùng có thể đã đăng nhập thành công nhưng vẫn phải quyết định có chấp thuận yêu cầu của client hay không. Đăng nhập không đồng nghĩa với đồng ý cấp mọi scope.

## 5. Thiết kế user code và verification URI an toàn

Authorization Server và client cùng chịu trách nhiệm bảo vệ giao dịch.

**Ở Authorization Server:**

- Tạo user_code khó đoán trong giới hạn dễ nhập, tránh chuỗi tuần tự hoặc mã có thể suy ra từ thời gian/client ID.
- Tạo device_code có entropy cao và không thể suy ra từ user_code.
- Ràng buộc hai mã với cùng một giao dịch, client, scope, resource và thời hạn.
- Giới hạn số lần nhập sai; áp dụng rate limit theo IP, tài khoản, user code và các tín hiệu rủi ro phù hợp.
- Hết hạn hoặc vô hiệu hóa user_code ngay sau khi giao dịch được tiêu thụ, bị từ chối hoặc hết thời hạn.
- Không cho một user_code ghép nối với nhiều giao dịch hoặc nhiều tài khoản.
- Không tiết lộ qua thông báo lỗi liệu một mã bất kỳ có đang hoạt động hay thuộc client nào.
- Theo dõi tần suất tạo mã, thử mã, chấp thuận bất thường và polling bất thường.

**Ở client/thiết bị:**

- Hiển thị verification_uri từ phản hồi của AS; không thay bằng domain do người dùng nhập hoặc domain trong nội dung không tin cậy.
- Hiển thị user_code đủ rõ, không hiển thị device_code.
- Nêu rõ người dùng phải tự mở trang xác minh và tự kiểm tra ứng dụng/quyền.
- Không tự động mở một URL rút gọn hoặc domain chuyển hướng không rõ nguồn gốc.
- Khi có QR code hoặc verification_uri_complete, tạo nó từ URI do AS trả về và giải thích người dùng sẽ được đưa đến đâu.
- Dừng polling khi bị từ chối, hết hạn hoặc nhận lỗi cuối; không tiếp tục thử vô hạn.
- Bảo vệ device_code trong bộ nhớ và lưu trữ; không ghi nó vào log, crash report hoặc telemetry.

## 6. Polling không được trở thành kênh rò rỉ token

Trong Device Flow, client dùng device_code để polling token endpoint. Giá trị này phải được coi là credential bí mật. Nếu kẻ tấn công lấy được device_code, họ có thể theo dõi hoặc nhận kết quả của giao dịch đang chờ tùy cách triển khai.

Client cần:

1. Gửi device_code chỉ đến token endpoint chính thức qua TLS.
2. Tuân thủ interval do AS trả về.
3. Khi nhận authorization_pending, tiếp tục chờ đúng interval.
4. Khi nhận slow_down, tăng khoảng chờ theo quy tắc của giao thức và không quay lại polling nhanh.
5. Dừng khi nhận access_denied, expired_token hoặc kết quả cuối khác.
6. Hủy giao dịch nếu người dùng hủy thao tác trên thiết bị.
7. Không log request/response chứa device_code hoặc access token.

AS cần rate limit token endpoint và ràng buộc device_code với client đã khởi tạo giao dịch. Việc một người nhập user_code thành công không được khiến một client khác có thể lấy token chỉ bằng cách biết user_code.

## 7. Verification URI hoàn chỉnh và QR code

Một số OP cung cấp verification_uri_complete chứa user_code để người dùng không phải gõ mã. QR code có thể mã hóa URI này để người dùng quét bằng điện thoại. Cách này giảm lỗi nhập, nhưng không loại bỏ phishing: nếu client giả mạo hướng người dùng quét QR của giao dịch do kẻ tấn công khởi tạo, người dùng vẫn có thể phê duyệt nhầm.

Client nên:

- Chỉ tạo QR từ verification_uri_complete do AS trả về qua kết nối đã xác minh.
- Hiển thị domain chính thức bên cạnh QR để người dùng có thể đối chiếu.
- Không rút gọn URL hoặc chuyển qua dịch vụ tracking không cần thiết.
- Không cho phép nội dung không tin cậy thay đổi verification URI.
- Nhắc người dùng xem tên client và quyền trên trang OP trước khi xác nhận.

Người dùng nên thận trọng với QR code xuất hiện trong email, tin nhắn, cuộc gọi hỗ trợ hoặc trang web không phải nơi họ chủ động bắt đầu ghép nối thiết bị. QR code chỉ là cách truyền URI; nó không chứng minh giao dịch hoặc ứng dụng là đáng tin.

## 8. CLI và thiết bị nên hướng dẫn người dùng ra sao?

CLI thường chạy trên máy chủ từ xa hoặc terminal không có trình duyệt. Một hướng dẫn an toàn cần ngắn, dễ hiểu và không khiến người dùng nghĩ rằng user code là mật khẩu.

Ví dụ thông báo trên terminal:

~~~text
Để đăng nhập, hãy mở trang xác minh chính thức:
https://login.example.net/device

Nhập mã ghép nối: FJQK-PMTR

Chỉ tiếp tục nếu bạn vừa khởi tạo lệnh này trên thiết bị tin cậy
và màn hình xác nhận hiển thị đúng tên ứng dụng cùng quyền cần cấp.
Không đọc hoặc gửi mã này cho người gọi điện/tin nhắn yêu cầu hỗ trợ.
~~~

Client không nên:

- Nói “gửi mã cho quản trị viên để kích hoạt”.
- Yêu cầu người dùng dán mật khẩu, OTP hoặc recovery code vào terminal để hoàn tất Device Flow.
- Hiển thị thông báo gây áp lực như “phải xác nhận ngay nếu không tài khoản sẽ bị khóa”.
- Ẩn tên ứng dụng hoặc scope được yêu cầu.
- Tự động khởi động flow mới liên tục khi giao dịch trước bị từ chối.

Nếu thiết bị có thể mở trình duyệt và nhập liệu an toàn, cân nhắc Authorization Code Flow với PKCE và system browser thay vì Device Flow. Device Flow nên dành cho tình huống thiết bị thực sự có giới hạn giao diện hoặc không có khả năng thực hiện redirect tương tác thuận tiện.

## 9. Dấu hiệu yêu cầu ghép nối đáng ngờ

Người dùng nên từ chối nếu gặp một trong các dấu hiệu:

- Có người khác chủ động gửi user code và yêu cầu nhập tại trang đăng nhập.
- Cuộc gọi hỗ trợ yêu cầu đọc mã đang hiển thị trên TV, terminal hoặc thiết bị.
- Trang xác nhận hiển thị client, publisher hoặc thiết bị mà người dùng không nhận ra.
- Scope yêu cầu vượt xa chức năng người dùng đang thiết lập.
- Người dùng không chủ động bắt đầu đăng nhập hoặc không biết giao dịch xuất phát từ thiết bị nào.
- Một mã bất ngờ xuất hiện dù không có thao tác ghép nối.
- Trang xác nhận yêu cầu chấp thuận gấp hoặc đe dọa khóa tài khoản.
- QR code hoặc đường dẫn được gửi từ nguồn không đáng tin thay vì hiển thị trên thiết bị đang được thiết lập.

Khi nghi ngờ, từ chối yêu cầu, quay lại thiết bị ban đầu, hủy giao dịch và bắt đầu lại từ ứng dụng chính thức. Nếu đã chấp thuận nhầm, thu hồi quyền hoặc phiên của client đó qua trang quản lý tài khoản/ứng dụng đã kết nối, kết thúc các phiên liên quan và báo bộ phận hỗ trợ bảo mật theo quy trình của tổ chức.

## 10. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Xem user_code như mã vô hại | Người dùng chia sẻ mã cho kẻ tấn công và vô tình phê duyệt giao dịch của họ. | Giải thích mã ghép nối có giá trị trong thời gian ngắn; cảnh báo không chia sẻ. |
| Màn hình xác nhận chỉ hiện nút Allow | Người dùng không biết client hoặc quyền nào đang được cấp. | Hiển thị tên client, publisher, thiết bị, tài khoản và scope/resource. |
| Không rate limit nhập user_code | Kẻ tấn công có thể thử đoán mã. | Giới hạn thử, thời hạn ngắn, theo dõi và phản hồi lỗi không tiết lộ trạng thái mã. |
| user_code có thể đoán hoặc tuần tự | Tăng khả năng chiếm giao dịch đang chờ. | Dùng mã ngẫu nhiên có entropy phù hợp và giới hạn thử sai. |
| device_code bị ghi vào log hoặc URL | Người khác có thể chiếm kết quả giao dịch. | Giữ device_code bí mật, chỉ gửi đến token endpoint qua TLS. |
| Client polling quá nhanh | Tăng tải và tạo điều kiện lạm dụng endpoint. | Tuân thủ interval và slow_down; AS áp dụng rate limit. |
| Chấp thuận chỉ dựa trên user_code | Người dùng có thể cấp quyền cho client do kẻ tấn công khởi tạo. | Xác minh tên ứng dụng, thiết bị và quyền trên màn hình OP. |
| QR code dùng domain chuyển hướng không rõ | Người dùng bị dẫn đến trang giả hoặc luồng không mong muốn. | Dùng URI do OP cung cấp, hiển thị domain và không dùng URL rút gọn. |
| Không dừng giao dịch sau khi bị từ chối/hết hạn | Client tiếp tục polling và tạo trải nghiệm gây áp lực. | Dừng polling, xóa dữ liệu giao dịch và yêu cầu người dùng chủ động bắt đầu lại. |
| Cho phép user_code tái sử dụng | Một mã cũ có thể gắn với giao dịch mới ngoài ý muốn. | Tiêu thụ một lần, hết hạn và không tái cấp ngay mã cũ. |

## 11. Xử lý khi người dùng đã chấp thuận nhầm

Nếu phát hiện người dùng nhập user_code do kẻ tấn công cung cấp và đã chấp thuận, cần phản ứng như một sự cố cấp quyền:

1. Xác định ứng dụng/client đã được chấp thuận và thời điểm giao dịch.
2. Thu hồi consent, refresh token hoặc grant liên quan nếu OP hỗ trợ.
3. Thu hồi access token theo cơ chế có sẵn; nếu access token tự chứa chưa thể vô hiệu hóa tức thời, áp dụng biện pháp tại Resource Server như introspection, denylist hoặc chặn client.
4. Kết thúc phiên của client/thiết bị lạ và đăng xuất các phiên liên quan khi cần.
5. Xem audit log để xác định API, scope và dữ liệu đã được truy cập.
6. Đổi hoặc thu hồi credential khác nếu có bằng chứng chúng cũng bị lộ.
7. Thông báo cho người dùng và bộ phận phụ trách theo quy trình ứng phó sự cố.

Không yêu cầu người dùng gửi lại mật khẩu hoặc OTP qua kênh hỗ trợ. Nhân viên hỗ trợ cần hướng dẫn người dùng vào trang quản lý tài khoản chính thức để xem và thu hồi ứng dụng/thiết bị đã kết nối.

## 12. Checklist kiểm thử Device Flow

Trước khi triển khai, cần kiểm tra:

- user_code đủ khó đoán, có thời hạn và không được tái sử dụng sau khi kết thúc giao dịch.
- device_code có entropy cao, gắn với client và không xuất hiện trong giao diện/log.
- Nhập sai user_code nhiều lần bị rate limit hoặc chặn theo policy.
- Một user_code chỉ liên kết với một giao dịch đang chờ.
- Tên client, publisher, thiết bị, tài khoản và scope hiển thị chính xác trên màn hình xác nhận.
- Người dùng có thể từ chối rõ ràng; từ chối sẽ làm client nhận kết quả cuối và dừng polling.
- Giao dịch hết hạn không thể được phê duyệt hoặc đổi thành token.
- Client tuân thủ interval và slow_down.
- device_code không thể dùng từ client khác hoặc giao dịch khác.
- QR/verification_uri_complete chỉ dùng URI do OP trả về và không bị thay thế bởi nguồn không tin cậy.
- Token chỉ được cấp cho đúng client và resource sau khi giao dịch được chấp thuận.
- Có audit cho khởi tạo, nhập mã, chấp thuận, từ chối, hết hạn và thu hồi mà không ghi mã/token bí mật.
- Có hướng dẫn thu hồi quyền khi người dùng phát hiện đã phê duyệt nhầm.

## 13. Nguyên tắc cần ghi nhớ

1. Device Flow dành cho thiết bị có giới hạn giao diện; không mặc định đây là flow tốt nhất cho mọi CLI hoặc ứng dụng.
2. device_code là credential bí mật của client; user_code là mã ghép nối ngắn hạn người dùng nhập tại verification URI.
3. Kẻ tấn công có thể tạo giao dịch Device Flow của chính chúng rồi dụ nạn nhân nhập user_code và phê duyệt trên OP thật.
4. HTTPS và domain chính thức không đủ để phát hiện kiểu phishing này; người dùng phải kiểm tra client, thiết bị và quyền đang yêu cầu.
5. AS phải dùng mã khó đoán, thời hạn ngắn, rate limit, một lần sử dụng và giám sát lạm dụng.
6. Màn hình xác nhận phải hiển thị rõ danh tính client/publisher, tài khoản, thiết bị, resource và scope.
7. Client chỉ hiển thị verification URI từ AS, bảo vệ device_code, tuân thủ polling interval và dừng khi giao dịch kết thúc.
8. QR code hoặc verification_uri_complete chỉ giảm thao tác nhập; không chứng minh giao dịch là đáng tin.
9. Không chia sẻ user_code cho người gọi điện hoặc tin nhắn yêu cầu hỗ trợ; chỉ bắt đầu ghép nối từ thiết bị người dùng chủ động kiểm soát.
10. Nếu đã chấp thuận nhầm, thu hồi grant/token, kết thúc phiên liên quan và kiểm tra audit log.

Device Flow an toàn cần bảo vệ cả giao dịch kỹ thuật lẫn quyết định của người dùng. AS phải ràng buộc mã với đúng client và giới hạn việc đoán mã; client phải bảo vệ device_code và hướng dẫn rõ; màn hình xác nhận phải cho người dùng biết ai đang xin quyền gì. Khi người dùng không thể xác định thiết bị hoặc ứng dụng đang được ghép nối, lựa chọn an toàn là từ chối.
