# Giữ credential tại máy người dùng theo cơ chế an toàn

Ứng dụng native và công cụ dòng lệnh (CLI) thường cần giữ thông tin xác thực sau khi người dùng đăng nhập để tiếp tục gọi API hoặc duy trì phiên giữa các lần chạy. Các dữ liệu này có thể gồm access token, refresh token, ID Token và một số metadata liên quan đến tài khoản. Nếu lưu token trong file cấu hình dạng rõ, log, shell history hoặc thư mục đồng bộ thiếu bảo vệ, người khác có thể sao chép và sử dụng token để truy cập tài nguyên như chính người dùng.

Với OAuth 2.0 và OpenID Connect (OIDC), ứng dụng trên thiết bị người dùng thường là **public client**: không thể giữ một `client_secret` cố định như bí mật đáng tin cậy. Vì vậy, cần dùng đúng flow cho native app, bảo vệ authorization code bằng PKCE và lưu credential trong kho bảo mật do hệ điều hành cung cấp. Bài học này thuộc phạm vi `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, áp dụng cho desktop, mobile và CLI; các nguyên tắc không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Xác định loại credential cần bảo vệ

Không phải token nào cũng có cùng mục đích hoặc cần lưu giống nhau.

| Dữ liệu | Mục đích | Cách xử lý tại client |
| --- | --- | --- |
| `client_id` | Định danh ứng dụng đã đăng ký; thường không phải bí mật. | Có thể lưu trong cấu hình ứng dụng. |
| Authorization code | Mã tạm thời dùng một lần để đổi token. | Chỉ giữ trong thời gian ngắn; không ghi log hoặc lưu lâu dài. |
| PKCE `code_verifier` | Chứng minh client khởi tạo authorization request đang đổi code. | Giữ trong bộ nhớ hoặc vùng lưu tạm được bảo vệ cho đúng giao dịch; xóa sau khi hoàn tất. |
| Access token | Truy cập resource server/API theo audience và quyền được cấp. | Ưu tiên giữ trong bộ nhớ; chỉ lưu lâu dài nếu trải nghiệm yêu cầu và có kho bảo mật. |
| Refresh token | Xin access token mới mà không cần người dùng tương tác lại, theo chính sách AS. | Là credential có giá trị cao; chỉ lưu trong OS secure storage và bảo vệ rotation. |
| ID Token | Chứa thông tin xác thực cho OIDC client. | Dùng để xác minh đăng nhập; không dùng thay access token để gọi API. Chỉ lưu nếu ứng dụng thực sự cần. |
| `state`, `nonce` | Ràng buộc authorization response với giao dịch và chống CSRF/replay theo vai trò tương ứng. | Tạo ngẫu nhiên theo từng giao dịch, giữ tạm thời và tiêu thụ một lần. |

Nguyên tắc tối thiểu là chỉ lưu dữ liệu cần thiết. Nếu ứng dụng có thể lấy access token mới bằng refresh token được bảo vệ, không cần lưu thêm nhiều bản access token cũ. Nếu ứng dụng không cần duy trì đăng nhập sau khi đóng, có thể không lưu refresh token và yêu cầu người dùng đăng nhập lại ở lần chạy sau.

## 2. Native app và CLI là public client

Ứng dụng desktop, mobile và CLI được cài hoặc chạy trên thiết bị mà người dùng có quyền kiểm soát. Người dùng hoặc phần mềm chạy cùng quyền có thể kiểm tra binary, bộ nhớ, file cấu hình và biến môi trường. Do đó, một secret được đóng gói trong ứng dụng không thể được coi là bí mật riêng của client.

Đối với native app, thực hành phổ biến là:

- Dùng Authorization Code Flow với PKCE (`S256`).
- Mở trình duyệt hệ thống hoặc external user-agent để người dùng xác thực tại OP.
- Không nhúng client secret cố định vào binary, app bundle, script cài đặt hoặc source code.
- Dùng redirect URI phù hợp với nền tảng, chẳng hạn claimed HTTPS URI, private-use URI scheme hoặc loopback IP cho ứng dụng desktop theo hướng dẫn native app.
- Xác minh `state`, `nonce` khi dùng OIDC, PKCE và toàn bộ ID Token trước khi tạo phiên.
- Lưu refresh token trong kho bảo mật của hệ điều hành nếu cần duy trì phiên.

CLI có thể mở trình duyệt mặc định và nhận callback qua loopback listener, hoặc dùng Device Authorization Grant khi thiết bị/terminal không thuận tiện mở trình duyệt hay nhập thông tin đăng nhập. Dù chọn flow nào, CLI vẫn là public client và không được dựa vào một `client_secret` được cài chung cho mọi người dùng.

### Device Authorization Grant không phải là cách lưu token

Device Authorization Grant (RFC 8628) cho phép thiết bị có hạn chế về trình duyệt hoặc nhập liệu hiển thị một mã để người dùng hoàn tất xác thực trên thiết bị khác. Grant này giải quyết cách bắt đầu authorization; sau khi nhận token, thiết bị vẫn phải bảo vệ token theo nguyên tắc tương tự.

Không ghi `device_code`, `user_code` hoặc token response vào terminal log. `device_code` là credential tạm thời nhạy cảm; chỉ giữ trong tiến trình trong thời gian flow đang chạy và dừng polling khi người dùng hoàn tất, từ chối hoặc giao dịch hết hạn.

## 3. Ưu tiên kho credential của hệ điều hành

Kho credential của hệ điều hành thường bảo vệ dữ liệu bằng cơ chế mã hóa, quyền truy cập theo người dùng hoặc ứng dụng, và tích hợp với vùng lưu khóa an toàn. Đây là lựa chọn ưu tiên để lưu refresh token và credential cần tồn tại qua nhiều lần chạy.

| Nền tảng | Cơ chế có thể dùng | Điểm cần chú ý |
| --- | --- | --- |
| Windows | Windows Credential Manager, DPAPI hoặc cơ chế bảo vệ credential được nền tảng hỗ trợ. | Ràng buộc dữ liệu với tài khoản người dùng/máy theo nhu cầu; kiểm soát ACL và hành vi roaming/backup. |
| macOS | Keychain Services. | Dùng access control phù hợp, giới hạn ứng dụng được phép đọc và cân nhắc đồng bộ iCloud Keychain theo chính sách dữ liệu. |
| Linux desktop | Secret Service API với keyring như GNOME Keyring hoặc KDE Wallet khi có sẵn. | Xử lý trường hợp keyring chưa mở khóa, môi trường headless và session không có desktop. |
| iOS/iPadOS | Keychain Services; có thể kết hợp Secure Enclave cho khóa phù hợp. | Chọn accessibility class theo yêu cầu khóa khi thiết bị khóa, backup và đồng bộ. |
| Android | Android Keystore, thường kết hợp mã hóa dữ liệu ứng dụng. | Private key có thể không xuất được; kiểm soát việc bảo vệ khóa, backup và vòng đời app/user. |

Tên API cụ thể thay đổi theo phiên bản và nền tảng. Ứng dụng nên dùng thư viện hoặc API chính thức của hệ điều hành, kiểm tra tài liệu về quyền truy cập, backup và khả năng đồng bộ. Không tự tạo một file “vault” bằng cách mã hóa token với một khóa hard-code trong cùng binary; kẻ tấn công có thể lấy cả ciphertext lẫn khóa.

### Nguyên tắc cấu hình kho bảo mật

- Gắn credential với đúng user account và ứng dụng; không dùng một kho chung có thể đọc bởi mọi user trên máy.
- Hạn chế ứng dụng, tiến trình hoặc user được phép đọc credential.
- Yêu cầu xác thực thiết bị hoặc người dùng lại khi phù hợp với mức nhạy cảm.
- Chọn chính sách backup/synchronization có chủ đích; token không nên tự động đi vào bản backup không được bảo vệ.
- Xử lý rõ trường hợp keychain/keystore bị khóa, bị xóa, reset hoặc không khả dụng.
- Không coi mã hóa at rest là đủ nếu malware đang chạy dưới cùng user có thể gọi API giải mã hoặc đọc token sau khi ứng dụng mở khóa.

## 4. Không lưu token trong file cấu hình, shell history hoặc log

Những vị trí sau thường không phù hợp để lưu refresh token hoặc access token:

- File `.env`, file YAML/JSON cấu hình hoặc dotfile trong home directory ở dạng rõ.
- Repository Git, kể cả repository private.
- Command line argument, vì có thể xuất hiện trong process listing hoặc telemetry.
- Shell history, ví dụ lệnh `tool login --token ...`.
- Terminal transcript, CI log, debug log, crash report hoặc telemetry.
- Thư mục đồng bộ cloud, thư mục chia sẻ hoặc backup không kiểm soát.
- Clipboard hoặc file tạm không có chính sách xóa rõ ràng.

Đặc biệt, không khuyến khích nhập token trực tiếp sau một flag như `--access-token` hoặc `--refresh-token`. Nếu CLI cần nhập credential, nên dùng luồng đăng nhập tương tác hoặc stdin được kiểm soát, sau đó lưu vào OS credential store. Không echo token ra terminal.

Nếu buộc phải dùng file trong môi trường headless không có OS credential vault, file phải được xem là một phương án giảm thiểu rủi ro, không tương đương secure storage. Trên hệ Unix-like, giới hạn quyền file và thư mục ở user sở hữu (ví dụ mode `0600` cho file, `0700` cho thư mục); trên Windows, dùng ACL giới hạn đúng user/service identity. Bảo vệ ổ đĩa, backup, file tạm và quyền đọc của tiến trình. Không đặt token trong file được chia sẻ giữa nhiều user.

## 5. Tách metadata khỏi bí mật

Ứng dụng có thể cần lưu thông tin để biết token thuộc tài khoản và issuer nào. Những metadata không nhạy cảm có thể lưu riêng, ví dụ:

```json
{
  "issuer": "https://identity.example.com",
  "client_id": "desktop-cli-42",
  "subject": "user-184",
  "account_label": "work-account",
  "scopes": ["openid", "profile", "files.read"],
  "created_at": "2026-12-04T10:00:00Z"
}
```

Ví dụ này không chứa access token hay refresh token. Ứng dụng có thể dùng metadata để hiển thị danh sách tài khoản, chọn issuer hoặc xác định credential entry tương ứng. Tuy nhiên, metadata cũng cần được kiểm tra và không được dùng để tự xác thực người dùng. Không tin `subject` hoặc `issuer` từ file đã bị sửa để bỏ qua việc xác minh token.

Nếu lưu nhiều tài khoản, dùng khóa định danh riêng cho mỗi entry, gắn với issuer, client và subject đã xác minh. Tránh ghi đè token của tài khoản A bằng token của tài khoản B chỉ vì cả hai cùng dùng một client ID.

## 6. Quản lý access token và refresh token

Access token thường có thời hạn ngắn và được gửi đến resource server. Ứng dụng có thể giữ access token trong bộ nhớ và chỉ xin token mới khi gần hết hạn. Refresh token thường tồn tại lâu hơn, nên phải được bảo vệ chặt hơn.

Quy trình khuyến nghị:

1. Sau authorization code exchange, xác minh ID Token nếu có OIDC và kiểm tra token response.
2. Lưu refresh token vào OS credential vault nếu ứng dụng cần duy trì đăng nhập.
3. Giữ access token trong bộ nhớ; nếu cần cache trên đĩa, dùng cùng mức bảo vệ và thời hạn xóa ngắn.
4. Khi access token gần hết hạn, dùng refresh token qua TLS để xin token mới theo chính sách AS.
5. Nếu AS hỗ trợ refresh token rotation, lưu token mới một cách nguyên tử trước khi bỏ token cũ.
6. Nếu refresh trả `invalid_grant`, token bị thu hồi hoặc tài khoản không còn hợp lệ, xóa credential liên quan và yêu cầu đăng nhập lại khi người dùng chủ động.
7. Khi logout, xóa local credential theo chính sách và gọi revocation endpoint nếu cần thu hồi token phía AS.

### Xử lý refresh token rotation

Với rotation, AS có thể phát refresh token mới mỗi lần token cũ được sử dụng. Client cần cập nhật token theo cách tránh mất phiên hoặc tái sử dụng token cũ:

- Chỉ một tiến trình refresh một credential tại một thời điểm; CLI có thể có nhiều terminal hoặc process chạy đồng thời.
- Dùng khóa đồng bộ hoặc cơ chế compare-and-swap để tránh hai process cùng refresh một token.
- Ghi token mới vào secure store thành một thao tác nguyên tử nếu nền tảng hỗ trợ.
- Chỉ đánh dấu refresh token cũ đã thay thế sau khi lưu token mới thành công.
- Nếu response bị mất sau khi AS đã rotate, không lặp lại mù quáng với token cũ; xử lý theo chính sách reuse detection của AS và có thể yêu cầu đăng nhập lại.

Không ghi token cũ hoặc mới vào log để điều tra lỗi. Dùng request ID, mã lỗi, issuer, client ID và timestamp không nhạy cảm.

## 7. Bảo vệ phiên trên thiết bị dùng chung

Máy dùng chung, máy kiosk, terminal lab hoặc tài khoản hệ điều hành dùng chung làm tăng nguy cơ credential bị người khác lấy lại. Ứng dụng cần cung cấp logout rõ ràng và không để refresh token còn trong kho sau khi người dùng kết thúc phiên.

Các biện pháp:

- Lưu credential theo user profile của hệ điều hành, không lưu ở vị trí toàn máy nếu không có nhu cầu rõ ràng.
- Khi logout, xóa entry đúng tài khoản và issuer; không chỉ xóa access token trong bộ nhớ.
- Nếu người dùng chọn “Sign out from all devices” hoặc “Disconnect”, gọi cơ chế logout/revocation mà OP hỗ trợ.
- Không giữ credential trong thư mục temporary profile hoặc home directory sẽ được sao chép cho user tiếp theo.
- Tự động khóa giao diện hoặc yêu cầu xác thực lại sau thời gian không hoạt động với dữ liệu nhạy cảm.
- Cung cấp chức năng xem và gỡ tài khoản đã đăng nhập khỏi CLI/native app.

Logout cục bộ không tự động thu hồi grant tại OP. Ngược lại, thu hồi grant ở OP cũng không bảo đảm mọi token JWT đã phát hành lập tức vô hiệu nếu API không kiểm tra trạng thái. Ứng dụng phải xử lý cả credential cục bộ, token phía AS và phiên đăng nhập theo cơ chế tương ứng.

## 8. Backup, đồng bộ và khôi phục thiết bị

Backup có thể làm token tồn tại lâu hơn dự kiến hoặc xuất hiện trên thiết bị khác. Cần quyết định rõ credential nào được backup, credential nào được đồng bộ và điều kiện khôi phục.

- Không đưa token vào backup ứng dụng không mã hóa hoặc backup do người dùng chia sẻ.
- Kiểm tra chính sách backup của hệ điều hành và secure storage; không mặc định mọi keychain/keystore entry đều bị loại khỏi backup.
- Nếu token được đồng bộ giữa thiết bị, đánh giá việc thiết bị thứ hai có được phép dùng cùng phiên hay không.
- Khi thiết bị bị mất, dùng cơ chế thu hồi phiên/grant/token của OP nếu có và xóa thiết bị khỏi danh sách tin cậy.
- Sau khi khôi phục backup, xác minh credential còn hợp lệ; nếu secure key không được khôi phục cùng dữ liệu, yêu cầu đăng nhập lại.
- Xóa dữ liệu credential khỏi backup cũ theo chính sách lưu trữ khi cần.

Không nên tự mã hóa token bằng một khóa lưu cùng backup. Khi attacker lấy được cả dữ liệu và khóa giải mã, mã hóa không còn bảo vệ được credential.

## 9. Bảo vệ CLI và môi trường headless

CLI thường chạy trong nhiều ngữ cảnh: terminal tương tác, SSH, máy build, container, cron job hoặc CI/CD. Mỗi môi trường có khả năng lưu credential khác nhau.

| Môi trường | Hướng xử lý phù hợp |
| --- | --- |
| Terminal desktop có trình duyệt | Dùng Authorization Code + PKCE qua trình duyệt hệ thống; lưu refresh token trong OS credential vault. |
| Terminal không có trình duyệt | Dùng Device Authorization Grant nếu AS hỗ trợ; người dùng hoàn tất đăng nhập trên thiết bị khác. |
| SSH vào máy người dùng | Mở luồng đăng nhập phù hợp hoặc dùng device flow; lưu token theo user account của máy đích, không gửi token qua lệnh SSH. |
| Container/job tự động | Ưu tiên workload identity/federation thay cho refresh token của người dùng hoặc secret dài hạn. |
| CI/CD | Dùng identity token ngắn hạn của nền tảng CI và trust policy ràng buộc repository/workflow/environment. |
| Máy headless không có vault | Hạn chế credential, dùng file bảo vệ quyền truy cập như phương án cuối, có TTL, rotation và hướng dẫn logout/xóa. |

Không dùng password grant để tránh mở trình duyệt hoặc để CLI tự thu thập mật khẩu người dùng. Không yêu cầu người dùng dán access token vào command line. Với automation không có người dùng, dùng mô hình M2M/workload identity phù hợp thay vì tái sử dụng refresh token cá nhân.

## 10. Phân biệt lưu credential với bảo vệ khóa mã hóa

Một số ứng dụng tự mã hóa token trước khi lưu file. Cách này chỉ hữu ích khi khóa mã hóa được bảo vệ độc lập. Nếu khóa nằm trong cùng file, cùng thư mục hoặc được hard-code trong binary, attacker có thể lấy cả hai.

Nếu cần mã hóa ở tầng ứng dụng:

- Tạo khóa mã hóa riêng và lưu khóa trong OS keystore hoặc KMS được bảo vệ.
- Dùng thuật toán AEAD hiện đại và thư viện mật mã đã được kiểm chứng; không tự thiết kế thuật toán hoặc chế độ mã hóa.
- Gắn dữ liệu phụ (AAD) với account/issuer/client để ngăn tráo ciphertext giữa các entry.
- Có version cho định dạng dữ liệu để hỗ trợ thay khóa và migration.
- Xóa ciphertext khi logout và xóa khóa khi credential không còn cần.

Nếu OS credential vault đã bảo vệ giá trị trực tiếp và đáp ứng yêu cầu, không cần thêm một lớp mã hóa tự chế. Nhiều lớp mã hóa không tự động làm tăng an toàn nếu khóa quản lý kém.

## 11. Xử lý khi credential bị lộ hoặc thiết bị thất lạc

Khi nghi ngờ token bị lộ, cần giả định kẻ tấn công có thể sử dụng token cho đến khi token hết hạn hoặc bị vô hiệu hóa. Thực hiện theo thứ tự phù hợp với khả năng của OP:

1. Xác định issuer, client, subject và loại token bị ảnh hưởng; không đưa token đầy đủ vào ticket/log.
2. Dùng revocation endpoint hoặc chức năng quản lý phiên của OP để thu hồi refresh token/grant khi có thể.
3. Kết thúc phiên ứng dụng và xóa credential khỏi secure store trên thiết bị còn kiểm soát được.
4. Nếu thiết bị mất, dùng trang quản lý tài khoản để ngắt kết nối ứng dụng hoặc thu hồi phiên từ xa.
5. Kiểm tra audit log của OP và API để tìm hoạt động bất thường.
6. Xem xét access token đã phát hành: JWT tự xác minh có thể còn được chấp nhận đến `exp` nếu API không có introspection hoặc cơ chế thu hồi.
7. Yêu cầu đăng nhập lại và cấp credential mới sau khi thiết bị/ứng dụng đã được bảo vệ.

Nếu thiết bị bị root/jailbreak hoặc có malware chạy dưới cùng user, secure storage có thể không bảo vệ được token khi ứng dụng đang sử dụng. Cần kết hợp phát hiện rủi ro thiết bị, token lifetime ngắn, scope tối thiểu, step-up cho hành động nhạy cảm và khả năng thu hồi phía máy chủ.

## 12. Ví dụ: CLI đăng nhập vào dịch vụ quản lý tệp

Một CLI tên `filesctl` cho phép người dùng liệt kê và tải tệp từ tài khoản công việc.

1. Người dùng chạy `filesctl login`; CLI mở trình duyệt hệ thống và bắt đầu Authorization Code Flow với PKCE.
2. CLI tạo `state`, `nonce` và `code_verifier` riêng cho giao dịch; không yêu cầu người dùng nhập mật khẩu vào terminal.
3. Sau callback, CLI kiểm tra state, đổi code bằng verifier và xác minh ID Token nếu scope `openid` được yêu cầu.
4. CLI lưu refresh token trong credential vault của user hệ điều hành; access token được giữ trong bộ nhớ.
5. Khi người dùng chạy `filesctl list`, CLI lấy access token hợp lệ và gọi API qua TLS.
6. Khi access token hết hạn, CLI đồng bộ refresh để chỉ một process dùng refresh token; token mới được lưu nguyên tử nếu AS rotation.
7. Người dùng chạy `filesctl logout`; CLI xóa credential cục bộ và gửi yêu cầu revocation nếu OP hỗ trợ.
8. Nếu refresh token đã bị thu hồi từ trang tài khoản OP, lần refresh tiếp theo thất bại; CLI xóa entry cũ và yêu cầu đăng nhập lại.

Metadata tài khoản như issuer, subject và nhãn tài khoản có thể được lưu để người dùng chọn đúng profile, nhưng token bí mật chỉ nằm trong secure store. Nếu người dùng chạy nhiều profile, mỗi profile cần entry riêng và không được dùng lẫn token giữa các issuer hoặc tài khoản.

## 13. Checklist lưu credential trên thiết bị người dùng

- [ ] Xác định ứng dụng là public client; không nhúng client secret cố định vào app hoặc CLI.
- [ ] Dùng Authorization Code + PKCE hoặc Device Authorization Grant phù hợp với thiết bị.
- [ ] Dùng external user-agent cho native app; không tự thu thập mật khẩu OP.
- [ ] Chỉ lưu token cần thiết; access token ưu tiên ở bộ nhớ, refresh token trong OS credential vault.
- [ ] Phân biệt ID Token với access token; không dùng ID Token gọi API.
- [ ] Dùng Windows Credential Manager/DPAPI, macOS/iOS Keychain, Android Keystore hoặc Linux Secret Service khi nền tảng hỗ trợ.
- [ ] Ràng buộc credential với đúng user, app, issuer, client và account profile.
- [ ] Không ghi token vào file cấu hình, source code, shell history, command-line arguments, clipboard, log hoặc crash report.
- [ ] Nếu bắt buộc dùng file, giới hạn quyền file/thư mục và ACL; bảo vệ backup, ổ đĩa và môi trường multi-user.
- [ ] Xử lý refresh token rotation nguyên tử và tránh nhiều process refresh cùng lúc.
- [ ] Có logout cục bộ, revocation phía OP và quy trình gỡ tài khoản rõ ràng.
- [ ] Xem xét backup/sync và khả năng thu hồi khi thiết bị thất lạc.
- [ ] Có quy trình xử lý token bị lộ và kiểm tra hoạt động bất thường.
- [ ] Với workload tự động, ưu tiên workload identity/federation thay cho token người dùng lưu lâu dài.

Giữ credential an toàn tại máy người dùng đòi hỏi cả flow OAuth/OIDC phù hợp lẫn cơ chế lưu trữ đúng. Khi ứng dụng dùng PKCE, không nhúng secret vào public client, lưu refresh token trong kho bảo mật của hệ điều hành, giới hạn dữ liệu được lưu và có quy trình logout/thu hồi rõ ràng, nguy cơ token bị lấy từ file, log hoặc môi trường chạy sẽ giảm đáng kể.
