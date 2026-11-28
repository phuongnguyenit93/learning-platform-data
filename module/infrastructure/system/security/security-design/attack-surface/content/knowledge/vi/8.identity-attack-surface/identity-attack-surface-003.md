# Password reset: bảo vệ quy trình đặt lại và khôi phục mật khẩu

Quên mật khẩu là tình huống phổ biến, vì vậy ứng dụng cần cho phép người dùng lấy lại quyền truy cập mà không phải nhờ nhân viên vận hành can thiệp trong mọi trường hợp. Tuy nhiên, password reset cũng là một đường vào quan trọng của hệ thống danh tính. Nếu tác nhân có thể yêu cầu đặt lại mật khẩu cho tài khoản của người khác, đoán hoặc phát lại token, chiếm kênh email, hoặc lợi dụng quy trình hỗ trợ yếu, họ có thể chiếm tài khoản mà không cần khai thác trực tiếp màn hình đăng nhập.

Trong quản lý **identity attack surface**, cần xem toàn bộ quy trình đặt lại mật khẩu như một luồng xác thực có quyền cấp lại quyền truy cập. Luồng này gồm yêu cầu reset, xác minh quyền kiểm soát kênh liên hệ, phát hành và sử dụng token, thay đổi mật khẩu, xử lý phiên đang hoạt động và giám sát sau thay đổi. Mỗi bước phải có mục đích, điều kiện tin cậy, giới hạn và bằng chứng rõ ràng.

Trong module `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE`, bài học này tập trung vào cách xác định và giảm bề mặt tấn công của hệ thống danh tính. Password reset liên quan trực tiếp đến danh tính, dữ liệu tài khoản, email/SMS, dịch vụ gửi thông báo, hệ thống hỗ trợ và các phiên ứng dụng đang tồn tại. Một thiết kế tốt cần bảo vệ cả người dùng lẫn khả năng vận hành, tránh tạo thêm điểm yếu khi người dùng gặp sự cố truy cập.

## 1. Phân biệt password reset và account recovery

Hai khái niệm thường được dùng thay thế nhau nhưng có phạm vi khác nhau:

| Khái niệm | Mục đích | Mức độ xác minh |
|---|---|---|
| **Password reset** | Đặt mật khẩu mới khi người dùng vẫn kiểm soát một kênh xác minh đã đăng ký, chẳng hạn email khôi phục | Xác minh quyền kiểm soát kênh hoặc yếu tố đã được liên kết với tài khoản |
| **Account recovery** | Khôi phục tài khoản khi người dùng không còn truy cập được yếu tố hoặc kênh khôi phục thông thường | Có thể cần nhiều bằng chứng, kiểm tra rủi ro hoặc quy trình hỗ trợ có kiểm soát |
| **Password change** | Đổi mật khẩu khi người dùng đã đăng nhập và có thể xác thực lại | Thường yêu cầu mật khẩu hiện tại hoặc xác thực mạnh trước khi thay đổi |

Password reset không nên tự động trở thành con đường bỏ qua MFA, xác minh thiết bị hoặc các kiểm soát bảo vệ tài khoản. Nếu người dùng mất cả mật khẩu lẫn yếu tố MFA, đó là tình huống account recovery cần chính sách riêng. Cần đánh giá rủi ro của kênh thay thế và không hạ thấp mức bảo đảm chỉ để quy trình thuận tiện hơn.

Security question hoặc thông tin cá nhân dễ tìm không phải bằng chứng đáng tin cậy về danh tính. Ngày sinh, địa chỉ, tên trường học hay câu trả lời từng được dùng trong hồ sơ có thể bị lộ qua mạng xã hội, dữ liệu rò rỉ hoặc hồ sơ công khai. Nếu cần quy trình khôi phục thủ công, phải dùng tiêu chí xác minh có mức bảo đảm phù hợp và có kiểm soát chống gian lận.

## 2. Luồng password reset và các ranh giới tin cậy

Một luồng phổ biến có các bước sau:

1. Người dùng mở chức năng quên mật khẩu và gửi định danh tài khoản, thường là email hoặc username.
2. Hệ thống tiếp nhận yêu cầu, áp dụng rate limit và phản hồi thông điệp chung.
3. Nếu tài khoản tồn tại và đủ điều kiện, hệ thống tạo reset token và gửi liên kết đến kênh đã xác minh trước đó.
4. Người dùng mở liên kết, xem trang đặt lại và nhập mật khẩu mới.
5. Máy chủ xác minh token, thời hạn, trạng thái sử dụng và chính sách mật khẩu.
6. Hệ thống tiêu thụ token một cách nguyên tử, cập nhật thông tin xác thực và xử lý phiên/credential liên quan.
7. Hệ thống gửi thông báo về việc thay đổi mật khẩu và ghi audit event an toàn.

```mermaid
flowchart TD
    User["Người dùng"] --> Request["Yêu cầu password reset"]
    Request --> Rate["Rate limit và phản hồi chung"]
    Rate --> Lookup["Tra cứu tài khoản"]
    Lookup -->|Tài khoản hợp lệ| Token["Tạo token ngẫu nhiên\nLưu hash + thời hạn"]
    Lookup -->|Không hợp lệ| Generic["Phản hồi không tiết lộ tài khoản"]
    Token --> Delivery["Gửi đến kênh đã xác minh"]
    Delivery --> Link["Người dùng mở liên kết"]
    Link --> Form["Trang đặt mật khẩu mới"]
    Form --> Verify["Xác minh token và chính sách mật khẩu"]
    Verify -->|Hợp lệ| Consume["Tiêu thụ token nguyên tử"]
    Verify -->|Không hợp lệ| Reject["Từ chối an toàn"]
    Consume --> Update["Cập nhật mật khẩu"]
    Update --> Revoke["Xử lý phiên và credential"]
    Revoke --> Notify["Thông báo và audit"]
```

Các ranh giới tin cậy chính:

- **Trình duyệt đến ứng dụng:** request reset và token có thể bị quan sát hoặc can thiệp nếu HTTPS, header và xử lý URL không an toàn.
- **Ứng dụng đến cơ sở dữ liệu:** reset token và trạng thái sử dụng phải được lưu an toàn, cập nhật nhất quán và không bị đọc rộng.
- **Ứng dụng đến dịch vụ email/SMS:** thông tin reset được gửi qua nhà cung cấp bên ngoài; cần quản lý credential và dữ liệu truyền đi.
- **Người dùng đến kênh khôi phục:** email hoặc số điện thoại là yếu tố khôi phục; bảo mật của kênh này ảnh hưởng trực tiếp đến tài khoản.
- **Ứng dụng đến hệ thống phiên và MFA:** sau reset cần quyết định phiên, refresh token, API token và yếu tố xác thực nào còn hợp lệ.
- **Bộ phận hỗ trợ đến tài khoản:** thao tác thủ công có thể cấp lại quyền và cần phân quyền, xác minh, ghi nhận riêng.

Không được coi việc nhận được request ở endpoint reset là bằng chứng người gửi sở hữu tài khoản. Request ban đầu chỉ là yêu cầu bắt đầu quy trình; bằng chứng kiểm soát kênh phải được xác minh trước khi cho phép thay đổi mật khẩu.

## 3. Reset token an toàn

Reset token là bearer credential tạm thời: ai sở hữu token hợp lệ có thể thực hiện bước đặt mật khẩu mới theo quyền của token. Vì vậy, token cần khó đoán, có thời hạn ngắn, chỉ dùng một lần và gắn với đúng tài khoản cùng mục đích.

### 3.1. Tạo token ngẫu nhiên có entropy cao

Sử dụng bộ sinh số ngẫu nhiên mật mã (CSPRNG), không dùng timestamp, số tăng dần, UUID không phù hợp, username, email hoặc giá trị dễ đoán. Token nên có đủ entropy để việc đoán trực tuyến không khả thi, ngay cả khi endpoint nhận nhiều yêu cầu.

Ví dụ tạo token bằng Python:

```python
import secrets

reset_token = secrets.token_urlsafe(32)
```

Đây là ví dụ về cách tạo một giá trị ngẫu nhiên bằng thư viện chuẩn. Trong ứng dụng thực tế, cần bảo đảm token không bị ghi vào log, trace hoặc hệ thống phân tích; chỉ gửi nó qua kênh khôi phục đã xác minh.

### 3.2. Chỉ lưu hash của token

Không cần lưu token thô trong cơ sở dữ liệu. Có thể lưu hash mật mã của token và so sánh hash khi người dùng gửi lại token. Vì reset token được tạo ngẫu nhiên với entropy cao, hàm băm mật mã nhanh như SHA-256 thường phù hợp để lưu giá trị tham chiếu; đây khác với mật khẩu người dùng, vốn có thể yếu và cần password hashing chuyên dụng như Argon2id, scrypt hoặc bcrypt với cấu hình phù hợp.

Ví dụ:

```python
import hashlib

token_hash = hashlib.sha256(reset_token.encode("utf-8")).hexdigest()
```

Lưu ý: không dùng ví dụ này để lưu mật khẩu. Hash token và hash mật khẩu phục vụ hai mục đích khác nhau. Có thể dùng HMAC với khóa phía máy chủ nếu kiến trúc cần thêm lớp bảo vệ cho dữ liệu tham chiếu, nhưng khóa đó cũng phải được quản lý như secret.

### 3.3. Gắn token với đúng mục đích và tài khoản

Mỗi token nên gắn với:

- Account ID nội bộ, không chỉ email do request hiện tại cung cấp.
- Mục đích cụ thể: password reset, xác minh email hoặc quy trình khác.
- Thời điểm phát hành và hết hạn.
- Trạng thái đã sử dụng, bị thu hồi hoặc còn hiệu lực.
- Phiên bản credential hoặc trạng thái tài khoản tại thời điểm phát hành nếu cần phát hiện token cũ.
- Metadata kiểm toán cần thiết, tránh lưu dữ liệu không cần.

Không dùng chung một token cho nhiều tài khoản, nhiều mục đích hoặc nhiều lần reset. Token xác minh email không tự động được chấp nhận làm token đặt lại mật khẩu nếu không có thiết kế và chính sách riêng.

### 3.4. Hạn dùng và sử dụng một lần

Đặt thời hạn ngắn phù hợp với độ nhạy cảm và trải nghiệm người dùng. Không có một con số duy nhất phù hợp với mọi sản phẩm; tổ chức cần xác định thời gian dựa trên rủi ro, kênh gửi và khả năng hỗ trợ. Token hết hạn phải bị từ chối ở phía máy chủ, kể cả khi liên kết vẫn còn trong email.

Khi reset thành công, token phải được tiêu thụ hoặc thu hồi. Việc kiểm tra token và đánh dấu đã sử dụng cần diễn ra nguyên tử để hai request đồng thời không thể cùng thành công. Ví dụ, cập nhật có điều kiện trạng thái token trong một transaction và chỉ cập nhật mật khẩu nếu đúng một request chuyển token từ `unused` sang `used`.

Khi người dùng yêu cầu token mới, cần có chính sách đối với token cũ: thu hồi token trước đó hoặc giới hạn rõ số token đang hoạt động. Không để nhiều token cũ cùng tồn tại lâu mà không có lý do. Việc phát hành token mới không nên tự động khóa tài khoản hoặc tạo điều kiện cho người khác gây từ chối dịch vụ bằng cách liên tục yêu cầu reset.

## 4. Ngăn rò rỉ token qua URL và trình duyệt

Liên kết reset thường chứa token trong URL để người dùng có thể mở từ email. Đây là một bearer secret, nên URL có thể trở thành nơi rò rỉ nếu đi qua lịch sử trình duyệt, proxy, access log, công cụ analytics, ảnh chụp màn hình hoặc header `Referer`.

Các biện pháp nên áp dụng:

- Chỉ dùng HTTPS và hostname canonical được cấu hình cố định.
- Không tạo URL reset từ header `Host` hoặc `X-Forwarded-Host` chưa được xác minh; điều này giúp tránh host-header poisoning làm liên kết gửi đến domain của kẻ tấn công.
- Không đưa token vào log, analytics, error reporting, telemetry hoặc công cụ replay request.
- Đặt `Referrer-Policy: no-referrer` trên trang reset và tránh tải tài nguyên bên thứ ba từ trang chứa token.
- Hạn chế thời gian token xuất hiện trong URL; sau khi tiếp nhận, có thể đổi token lấy trạng thái reset ngắn hạn trong session an toàn rồi chuyển hướng đến URL sạch, tùy thiết kế.
- Không chuyển token sang URL redirect do người dùng cung cấp hoặc domain ngoài allowlist.
- Dùng `Cache-Control: no-store` cho trang và phản hồi chứa thông tin reset nhạy cảm.
- Tránh để token xuất hiện trong lịch sử điều hướng lâu hơn mức cần thiết; hướng dẫn và triển khai cần tính đến hành vi của trình duyệt và email scanner.

Một số hệ thống email doanh nghiệp hoặc công cụ bảo vệ có thể tự động mở liên kết để kiểm tra an toàn. Vì vậy, request GET đầu tiên không nên tự hoàn tất việc đổi mật khẩu hoặc tiêu thụ token. GET nên hiển thị trang xác nhận/form; việc thay đổi trạng thái phải diễn ra qua thao tác POST rõ ràng sau khi người dùng nhập mật khẩu mới. Điều này giảm nguy cơ link scanner vô tình sử dụng token trước người dùng.

## 5. Ngăn account enumeration

Account enumeration xảy ra khi tác nhân có thể xác định một email hoặc username có tồn tại trong hệ thống bằng cách so sánh phản hồi của chức năng reset. Ví dụ, ứng dụng trả “không tìm thấy tài khoản” cho email không tồn tại nhưng trả “đã gửi email” cho tài khoản hợp lệ. Thông tin này có thể hỗ trợ phishing có mục tiêu, credential stuffing hoặc thu thập danh sách người dùng.

Để giảm rủi ro:

- Dùng thông điệp chung, chẳng hạn: “Nếu thông tin này khớp với tài khoản, hướng dẫn khôi phục sẽ được gửi đến kênh đã đăng ký.”
- Giữ mã phản hồi và cấu trúc phản hồi nhất quán cho tài khoản tồn tại và không tồn tại.
- Tránh chênh lệch thời gian xử lý rõ rệt; có thể dùng xử lý bất đồng bộ và phản hồi sớm.
- Không tiết lộ một phần email, số điện thoại hoặc trạng thái tài khoản trong phản hồi công khai nếu điều đó làm lộ thông tin.
- Không cho phép endpoint xác nhận token tiết lộ tài khoản hoặc thông tin nội bộ trước khi token hợp lệ.

Thông điệp chung không có nghĩa hệ thống phải gửi email cho mọi địa chỉ. Hệ thống chỉ gửi khi tài khoản tồn tại và thỏa chính sách; người dùng vẫn nhận cùng thông báo công khai. Có thể cung cấp hướng dẫn hỗ trợ chung mà không tiết lộ tài khoản có tồn tại hay không.

## 6. Rate limit và chống lạm dụng

Endpoint reset thường được công bố công khai và dễ bị tự động hóa. Rate limit cần ngăn đoán token, spam email/SMS, vét cạn endpoint và tiêu hao tài nguyên, đồng thời không cho phép tác nhân khóa tài khoản nạn nhân bằng cách cố tình gửi nhiều yêu cầu.

Nên kết hợp nhiều chiều giới hạn:

- Theo IP hoặc nguồn mạng, có xét đến NAT và proxy dùng chung.
- Theo account identifier đã chuẩn hóa và lưu dạng phù hợp để tránh ghi email thô vào log không cần thiết.
- Theo thiết bị hoặc session rủi ro khi có cơ sở pháp lý và quyền riêng tư phù hợp.
- Theo số lượng email/SMS gửi đến một địa chỉ hoặc số điện thoại trong khoảng thời gian.
- Theo toàn hệ thống và nhà cung cấp gửi thông báo để kiểm soát chi phí, hàng đợi và khả năng gửi.
- Theo endpoint xác minh token để giảm thử đoán trực tuyến.

Không nên chỉ dựa vào IP vì nhiều người dùng hợp lệ có thể chung một địa chỉ NAT, và tác nhân có thể phân tán nguồn. Không nên khóa tài khoản vĩnh viễn chỉ vì nhận nhiều yêu cầu reset; điều này có thể biến chức năng khôi phục thành công cụ từ chối dịch vụ. Có thể trì hoãn, giới hạn số lần gửi, áp dụng CAPTCHA hoặc step-up risk check khi cần, nhưng phải cân bằng với khả năng tiếp cận của người dùng thật.

Các giới hạn cần có cảnh báo và khả năng điều chỉnh. Ghi lại lý do request bị giới hạn ở dạng an toàn để phân biệt tấn công, lỗi tích hợp và người dùng vô tình gửi lặp.

## 7. Bảo vệ kênh khôi phục

Reset link chỉ mạnh bằng mức bảo mật của kênh nhận nó. Nếu email bị chiếm quyền, tác nhân có thể nhận token reset. Nếu số điện thoại bị chiếm qua SIM swap hoặc chuyển tiếp SMS, mã khôi phục qua SMS có thể bị lấy cắp.

Khi thiết kế kênh khôi phục:

- Chỉ gửi đến địa chỉ email hoặc số điện thoại đã được xác minh và gắn với tài khoản trước đó.
- Không cho request reset thay đổi địa chỉ email/số điện thoại nhận token ngay trong cùng luồng.
- Khi người dùng đổi kênh khôi phục, yêu cầu xác thực phù hợp và gửi thông báo đến kênh cũ nếu có thể.
- Không coi SMS là yếu tố mạnh cho mọi loại tài khoản; đánh giá rủi ro SIM swap, chuyển số và khả năng chiếm đoạt số điện thoại.
- Với tài khoản đặc quyền hoặc rủi ro cao, yêu cầu xác thực bổ sung, quy trình phê duyệt hoặc recovery code đã phát hành trước.
- Không tiết lộ token hoặc mật khẩu mới qua email/SMS; gửi liên kết hoặc mã một lần theo thiết kế.
- Cảnh báo người dùng về yêu cầu reset mà họ không thực hiện và hướng dẫn kênh liên hệ chính thức.

Không tự động thay thế hoặc xóa MFA chỉ vì password reset thành công. Nếu người dùng mất MFA, cần một quy trình recovery riêng có mức xác minh tương xứng. Nếu chính sách yêu cầu tái đăng ký MFA sau sự cố, phải thu hồi yếu tố cũ và thông báo rõ ràng.

## 8. Xác minh mật khẩu mới và cập nhật thông tin xác thực

Sau khi token hợp lệ, mật khẩu mới vẫn phải đáp ứng chính sách xác thực của ứng dụng. Chính sách cần ưu tiên mật khẩu dài, hỗ trợ password manager và paste, kiểm tra mật khẩu phổ biến hoặc đã xuất hiện trong dữ liệu rò rỉ khi có dịch vụ phù hợp, và không áp đặt quy tắc ký tự phức tạp thiếu cơ sở.

Các nguyên tắc quan trọng:

- Không gửi mật khẩu mới qua URL, query string, email hoặc log.
- Dùng POST qua HTTPS để gửi mật khẩu mới.
- Không cắt ngắn mật khẩu âm thầm; giới hạn độ dài tối đa phải đủ lớn và được công bố hợp lý.
- Hash mật khẩu bằng thuật toán chuyên dụng như Argon2id, scrypt hoặc bcrypt với tham số phù hợp; dùng salt riêng cho từng mật khẩu.
- Không mã hóa mật khẩu để có thể giải mã lại.
- Nếu hỗ trợ password manager, cho phép paste và tự động điền.
- Có xác nhận mật khẩu mới nếu UX cần, nhưng không coi việc nhập hai lần là biện pháp bảo mật chính.
- Trả lỗi dễ hiểu mà không tiết lộ trạng thái token hoặc tài khoản cho người không sở hữu token.

Thay đổi mật khẩu nên được ghi nhận cùng thời điểm và trạng thái xử lý để hỗ trợ kiểm toán. Không ghi mật khẩu hoặc reset token vào event log.

## 9. Xử lý phiên, refresh token và MFA sau reset

Đổi mật khẩu thành công không tự động làm mất hiệu lực mọi credential đã phát hành trước đó. Ứng dụng cần có chính sách rõ ràng cho:

- Session cookie và session server-side.
- Refresh token và access token dài hạn.
- API key hoặc personal access token do người dùng tạo.
- Thiết bị tin cậy và remember-me token.
- Recovery code, passkey và yếu tố MFA.
- Phiên đăng nhập ở ứng dụng mobile, desktop hoặc thiết bị khác.

Với reset do người dùng quên mật khẩu, một lựa chọn an toàn là thu hồi các phiên đang hoạt động hoặc yêu cầu đăng nhập lại trên các thiết bị, đồng thời cho người dùng biết nếu họ có thể chọn giữ phiên hiện tại. Với sự kiện nghi ngờ chiếm đoạt tài khoản, nên thu hồi mạnh hơn: session, refresh token và credential có nguy cơ, sau đó yêu cầu xác thực lại và kiểm tra hoạt động bất thường.

Nếu access token là JWT tự chứa và không có cơ chế thu hồi phía máy chủ, token cũ có thể còn hợp lệ đến khi hết hạn. Cần cân nhắc access token ngắn hạn, token version/security stamp, introspection hoặc denylist theo kiến trúc. Không giả định đổi mật khẩu sẽ vô hiệu hóa JWT đã phát hành.

Thông báo sau reset nên được gửi đến kênh đã xác minh. Thông báo cần nêu thời điểm thay đổi, hướng dẫn hành động nếu người dùng không thực hiện và đường dẫn hỗ trợ chính thức. Không đưa mật khẩu mới hoặc token vào thông báo.

## 10. Account recovery và thao tác hỗ trợ

Người dùng có thể mất quyền truy cập email, điện thoại hoặc MFA. Đây là lúc quy trình hỗ trợ có thể trở thành đường tắt để chiếm tài khoản. Nhân viên hỗ trợ không nên chỉ dựa vào thông tin công khai, câu trả lời bảo mật hoặc yêu cầu khẩn cấp qua điện thoại.

Một quy trình recovery có kiểm soát cần:

1. Phân loại tài khoản theo mức rủi ro: người dùng phổ thông, quản trị viên, tài khoản tài chính hoặc tài khoản có quyền truy cập dữ liệu nhạy cảm.
2. Xác định bằng chứng độc lập và mức bảo đảm cần có trước khi thay đổi kênh xác thực.
3. Yêu cầu phê duyệt bổ sung cho thao tác có tác động cao hoặc thay đổi yếu tố MFA.
4. Tách người yêu cầu, người xác minh và người phê duyệt khi rủi ro yêu cầu kiểm soát kép.
5. Ghi audit event về ai đã thực hiện, lý do, bằng chứng loại nào và thời điểm; không lưu tài liệu nhạy cảm vượt nhu cầu.
6. Gửi thông báo đến kênh cũ và kênh mới khi thay đổi thông tin khôi phục.
7. Thu hồi session và credential có nguy cơ sau khi hoàn tất.
8. Có thời gian chờ hoặc bước xác minh bổ sung cho các thay đổi có rủi ro cao.

Nhân viên hỗ trợ không được yêu cầu người dùng đọc mật khẩu, gửi token reset hoặc cung cấp recovery code qua chat/email. Quy trình nội bộ phải dùng công cụ xác minh và quyền thao tác được cấp chính thức.

## 11. Giám sát và kiểm toán password reset

Password reset cần có telemetry để phát hiện lạm dụng và giúp điều tra, nhưng log không được trở thành nơi lưu token hoặc dữ liệu xác thực.

Các sự kiện nên ghi nhận ở mức metadata:

- Yêu cầu reset được nhận, bị giới hạn hoặc bị từ chối.
- Kênh gửi được sử dụng ở dạng đã che hoặc định danh nội bộ.
- Token được phát hành, hết hạn, thu hồi, sử dụng hoặc bị từ chối.
- Số lần xác minh thất bại và nguồn mạng ở mức cần thiết.
- Thay đổi mật khẩu hoàn tất và thời điểm.
- Session/refresh token/API credential bị thu hồi.
- Thay đổi email, số điện thoại hoặc yếu tố MFA liên quan đến recovery.
- Nhân viên hỗ trợ hoặc quản trị viên thực hiện thao tác khôi phục.

Không ghi reset token, mật khẩu, mã MFA, recovery code, session cookie hoặc header xác thực. Có thể dùng account ID nội bộ, event ID, correlation ID và dữ liệu nguồn đã giảm định danh để liên kết sự kiện. Áp dụng phân quyền truy cập, thời hạn lưu giữ và kiểm soát xuất log.

Một số chỉ số và cảnh báo hữu ích:

- Tỷ lệ yêu cầu reset trên tổng số tài khoản và theo nguồn.
- Số email/SMS gửi bất thường cho cùng một địa chỉ hoặc số điện thoại.
- Tỷ lệ token không hợp lệ, hết hạn hoặc bị phát lại.
- Nhiều tài khoản cùng bị yêu cầu reset từ một nguồn hoặc cùng pattern.
- Reset thành công theo sau bởi đổi email, tắt MFA hoặc tạo API key mới.
- Yêu cầu recovery thủ công tăng đột biến hoặc tập trung vào tài khoản đặc quyền.
- Sự kiện reset ngoài giờ hoặc vị trí bất thường kết hợp với hành vi rủi ro khác.

Một chỉ số đơn lẻ không đủ kết luận tài khoản bị tấn công. Kết hợp tín hiệu với lịch sử đăng nhập, thay đổi thiết bị, hoạt động MFA và hành vi sau reset để giảm cảnh báo sai.

## 12. Ví dụ: quy trình reset cho cổng khách hàng

Giả sử một cổng khách hàng dùng email đã xác minh làm kênh khôi phục. Người dùng nhập email tại trang “Quên mật khẩu”. Hệ thống trả cùng một thông báo cho mọi địa chỉ. Với tài khoản hợp lệ, backend tạo token ngẫu nhiên, lưu hash, gắn với account ID và thời hạn, sau đó gửi liên kết đến email đã đăng ký.

Khi người dùng mở liên kết, ứng dụng hiển thị trang reset qua HTTPS. GET chỉ hiển thị form và không tiêu thụ token. Trang không tải analytics hoặc tài nguyên bên thứ ba, có `Referrer-Policy: no-referrer` và `Cache-Control: no-store`. Khi người dùng gửi mật khẩu mới qua POST, máy chủ kiểm tra token, thời hạn, trạng thái sử dụng và chính sách mật khẩu.

Trong một transaction, máy chủ đánh dấu token đã dùng nếu token vẫn còn hiệu lực, cập nhật hash mật khẩu và tăng credential version. Các session và refresh token cũ bị thu hồi theo chính sách. Hệ thống gửi thông báo đến email đã xác minh và ghi audit event không chứa token hoặc mật khẩu.

Nếu người dùng không còn truy cập email, họ được chuyển sang account recovery với quy trình xác minh riêng. Bộ phận hỗ trợ không được đổi email nhận reset chỉ dựa vào yêu cầu qua điện thoại hoặc thông tin cá nhân công khai.

## 13. Checklist kiểm thử có kiểm soát

Kiểm thử trên môi trường và tài khoản được phép, ưu tiên staging với email thử nghiệm và token giả. Không dùng tài khoản người dùng thật hoặc gửi lượng lớn email/SMS để kiểm tra.

| Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|
| Email tồn tại và không tồn tại | Phản hồi công khai không tiết lộ sự khác biệt |
| Token ngẫu nhiên sai | Bị từ chối, không thay đổi tài khoản |
| Token hết hạn | Bị từ chối và yêu cầu quy trình mới |
| Token đã sử dụng | Không thể sử dụng lần thứ hai |
| Hai request sử dụng cùng token đồng thời | Chỉ một request có thể hoàn tất |
| Token của tài khoản A dùng cho tài khoản B | Bị từ chối |
| Token reset dùng cho mục đích khác | Bị từ chối |
| GET mở liên kết bởi email scanner | Không tự đổi mật khẩu hoặc tiêu thụ token |
| Host header bất thường | Liên kết vẫn dùng hostname canonical đã cấu hình |
| Redirect URL do người dùng cung cấp | Không chuyển token hoặc người dùng đến domain không tin cậy |
| Nhiều yêu cầu reset liên tục | Rate limit có hiệu lực nhưng không khóa tài khoản nạn nhân |
| Reset thành công | Phiên và credential được xử lý theo chính sách; người dùng nhận thông báo |
| Reset qua hỗ trợ | Có xác minh, phê duyệt và audit phù hợp với mức rủi ro |
| Log và telemetry | Không chứa token, mật khẩu hoặc recovery code |

Sau kiểm thử, xác minh rằng các hành động nghiệp vụ, thông báo và audit event đều đúng. Lưu bằng chứng đã redacted và ghi lại phạm vi, tài khoản thử nghiệm, thời điểm cùng kết quả.

## 14. Sai lầm thường gặp

- **Tiết lộ tài khoản có tồn tại:** thông điệp hoặc thời gian phản hồi khác nhau giúp enumeration.
- **Dùng token dễ đoán:** timestamp, ID tuần tự hoặc giá trị có cấu trúc làm giảm khả năng chống đoán.
- **Lưu token thô:** nếu cơ sở dữ liệu bị đọc trái phép, token vẫn có thể dùng trực tiếp.
- **Token sống quá lâu hoặc dùng nhiều lần:** mở rộng cửa sổ chiếm đoạt và replay.
- **Không tiêu thụ token nguyên tử:** hai request đồng thời có thể cùng đổi mật khẩu.
- **Tạo liên kết từ Host header không tin cậy:** email có thể chứa domain do tác nhân kiểm soát.
- **Để token trong log hoặc analytics:** tạo thêm nơi rò rỉ bearer credential.
- **Cho GET hoàn tất reset:** email scanner hoặc trình duyệt prefetch có thể vô tình tiêu thụ token.
- **Chỉ rate limit theo IP:** bỏ sót lạm dụng phân tán hoặc ảnh hưởng người dùng chung NAT.
- **Khóa tài khoản khi có nhiều yêu cầu reset:** tạo cơ chế từ chối dịch vụ với nạn nhân.
- **Gửi mật khẩu mới qua email:** biến hộp thư thành nơi lưu thông tin xác thực lâu dài.
- **Không thu hồi session và refresh token:** người chiếm phiên trước đó vẫn có thể truy cập sau khi mật khẩu đổi.
- **Dùng password reset để bỏ qua MFA:** làm suy yếu toàn bộ mức bảo đảm của hệ thống danh tính.
- **Recovery qua hỗ trợ thiếu kiểm soát:** biến nhân viên hoặc quy trình thủ công thành điểm vào dễ bị thao túng.

## 15. Tự kiểm tra

1. Vì sao reset token cần ngẫu nhiên, thời hạn ngắn và chỉ sử dụng một lần?
2. Vì sao có thể lưu hash SHA-256 của reset token ngẫu nhiên nhưng không nên dùng SHA-256 đơn thuần để lưu mật khẩu người dùng?
3. Làm thế nào để thông điệp reset không tiết lộ email có tồn tại trong hệ thống?
4. Vì sao GET mở liên kết reset không nên tự hoàn tất thay đổi mật khẩu?
5. Chữ ký hoặc token reset hợp lệ chứng minh điều gì về quyền kiểm soát tài khoản, và giới hạn của bằng chứng đó là gì?
6. Sau khi đổi mật khẩu, những session, refresh token và yếu tố MFA nào cần được xem xét?
7. Vì sao account recovery qua nhân viên hỗ trợ cần mức xác minh và audit riêng?

Khi trả lời được các câu hỏi này, bạn có thể mô hình hóa password reset như một luồng xác thực có ranh giới tin cậy rõ ràng, kiểm soát token từ lúc phát hành đến thu hồi, giảm enumeration và tự động hóa lạm dụng, bảo vệ kênh khôi phục, xử lý phiên sau thay đổi và duy trì bằng chứng giám sát. Đây là phần thiết yếu của việc kiểm kê và giảm bề mặt tấn công danh tính trong toàn bộ hệ thống.
