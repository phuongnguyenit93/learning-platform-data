# Tạo, xoay và hủy session ID sau đăng nhập

## Mục tiêu bài học

Sau bài học, người học có thể giải thích session ID của ứng dụng khác gì với ID token và access token; tạo session ID khó đoán; xoay ID ngay sau khi xác thực thành công hoặc khi thay đổi mức quyền; vô hiệu hóa ID cũ để ngăn session fixation; và hủy phiên đúng cách khi đăng xuất, hết hạn hoặc có sự kiện bảo mật.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## Session ID là gì?

Sau khi người dùng đăng nhập, ứng dụng thường cần duy trì trạng thái đã xác thực qua nhiều HTTP request. Với mô hình session phía máy chủ, ứng dụng tạo một bản ghi phiên trong session store và gửi cho trình duyệt một **session ID** để tham chiếu đến bản ghi đó.

Ở mỗi request tiếp theo, trình duyệt gửi session ID (thường trong cookie). Máy chủ tra cứu session, kiểm tra trạng thái và thời hạn, rồi xác định người dùng cùng ngữ cảnh phiên tương ứng. Session ID hoạt động như một bí mật dạng bearer: ai sở hữu ID hợp lệ có thể có khả năng sử dụng phiên đó. Vì vậy, nó phải khó đoán, được bảo vệ khi truyền và lưu trữ, và có thể bị vô hiệu hóa.

OAuth 2.0 và OIDC không quy định một session ID chung cho mọi ứng dụng. Session ID là cơ chế quản lý phiên cục bộ của client/application. OpenID Provider có thể duy trì phiên SSO riêng; ứng dụng cũng có phiên riêng của mình. Hai phiên có liên quan nhưng vòng đời không nhất thiết giống nhau.

## Phân biệt session ID với các token OAuth2/OIDC

Các giá trị sau thường xuất hiện trong cùng một luồng đăng nhập nhưng có mục đích khác nhau:

| Giá trị | Được dùng bởi | Mục đích | Có phải session ID của ứng dụng? |
|---|---|---|---|
| Session ID | Trình duyệt/client và ứng dụng | Tham chiếu đến phiên cục bộ do ứng dụng quản lý. | Có. |
| ID token | OIDC client | Mang thông tin xác thực và claim về chủ thể do issuer phát hành. | Không. |
| Access token | Resource server hoặc UserInfo endpoint phù hợp | Cho phép gọi protected resource trong phạm vi được cấp. | Không. |
| Refresh token | Client gửi đến token endpoint | Xin token mới theo grant đã cấp. | Không. |
| Authorization code | Client gửi đến token endpoint | Đổi lấy token; có thời hạn ngắn và chỉ dùng một lần. | Không. |

Không đặt ID token hoặc access token vào cookie session rồi coi chúng là session ID nếu kiến trúc không định nghĩa và bảo vệ rõ ràng cách làm đó. Một ứng dụng có thể dùng token-based session thay cho session store, nhưng đó là mô hình khác và phải có chính sách riêng về thu hồi, thời hạn, audience, lưu trữ và bảo vệ token.

## Tạo session ID an toàn

Session ID phải được tạo bằng **bộ sinh số ngẫu nhiên an toàn mật mã (CSPRNG)** của hệ điều hành hoặc nền tảng. Không tạo ID từ timestamp, bộ đếm, email, username, số thứ tự, UUID tự chế hoặc `Math.random()`.

Một lựa chọn triển khai phổ biến là sinh 32 byte ngẫu nhiên (256 bit entropy) rồi biểu diễn bằng Base64url không padding. Đây là khuyến nghị thực tế, không phải độ dài bắt buộc do OAuth2/OIDC quy định. Có thể dùng định dạng khác nếu có entropy đủ cao, không thể dự đoán và được tạo từ CSPRNG đáng tin cậy.

Nguyên tắc tạo ID:

- Sinh ID mới, độc lập cho mỗi phiên mới.
- Không mã hóa username, user ID, role hoặc dữ liệu cá nhân vào session ID.
- Không dùng lại ID đã hết hạn hoặc đã bị vô hiệu hóa.
- Không chấp nhận session ID do người dùng tự chọn hoặc do URL/query string cung cấp.
- Không ghi session ID thô vào log, analytics, URL hoặc thông báo lỗi.

Session ID nên là một giá trị ngẫu nhiên không mang ý nghĩa. Thông tin người dùng, thời điểm xác thực, role, quyền và trạng thái phiên được lưu trong session store phía máy chủ, nơi có thể kiểm soát truy cập và cập nhật.

## Vòng đời phiên trong luồng OIDC

Một ứng dụng web có backend thường thực hiện các bước sau:

1. Người dùng truy cập ứng dụng; ứng dụng có thể tạo một phiên ẩn danh hoặc transaction tạm để lưu state, nonce, PKCE verifier và đường dẫn quay lại đã kiểm tra.
2. Ứng dụng chuyển trình duyệt đến authorization endpoint của OpenID Provider.
3. Provider xác thực người dùng và xử lý consent theo chính sách.
4. Provider chuyển trình duyệt về callback. Ứng dụng kiểm tra state/issuer, đổi authorization code tại token endpoint và xác minh ID token.
5. Khi kết quả xác thực hợp lệ, ứng dụng tạo một phiên đã xác thực với session ID mới.
6. Ứng dụng vô hiệu hóa session ID trước đăng nhập và chỉ chuyển sang phiên mới những dữ liệu không nhạy cảm, đã được kiểm tra.
7. Trình duyệt nhận cookie chứa session ID mới; các request sau dùng ID mới để truy cập phiên.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Trình duyệt
    participant A as Ứng dụng
    participant OP as OpenID Provider
    participant S as Session Store
    U->>B: Mở ứng dụng
    B->>A: Request chưa đăng nhập
    A->>S: Tạo transaction/phiên tạm
    A-->>B: Chuyển hướng đến OP
    B->>OP: Authorization request
    OP->>U: Xác thực và consent
    OP-->>B: Callback với authorization response
    B->>A: Gửi callback
    A->>A: Kiểm tra state, đổi code, xác minh ID token
    A->>S: Tạo session ID mới và phiên đã xác thực
    A->>S: Vô hiệu hóa session ID cũ
    A-->>B: Set-Cookie với session ID mới
    B->>A: Request tiếp theo với cookie mới
    A->>S: Tra cứu và kiểm tra phiên
    A-->>B: Trả nội dung theo quyền phiên
```

Session ID mới chỉ được phát hành sau khi callback và kết quả xác thực đã được kiểm tra. Không coi việc trình duyệt quay lại callback hoặc có authorization code là đủ để tạo phiên đăng nhập.

## Vì sao phải xoay session ID sau đăng nhập?

Xoay session ID (session ID rotation) nghĩa là tạo một ID mới và liên kết nó với phiên hiện tại, đồng thời vô hiệu hóa ID cũ. Đây là biện pháp quan trọng để ngăn **session fixation**.

Trong tấn công session fixation, kẻ tấn công tìm cách khiến nạn nhân sử dụng một session ID mà kẻ tấn công đã biết trước. Nếu ứng dụng giữ nguyên ID đó sau khi nạn nhân đăng nhập, kẻ tấn công có thể dùng cùng ID để truy cập phiên đã xác thực.

Ví dụ tình huống:

1. Kẻ tấn công biết hoặc kiểm soát một session ID trước đăng nhập.
2. Nạn nhân được dẫn vào ứng dụng với session ID đó.
3. Nạn nhân đăng nhập thành công.
4. Nếu ứng dụng giữ nguyên session ID, ID đã biết có thể tiếp tục đại diện cho phiên đã xác thực.

Biện pháp phòng vệ là không nâng cấp phiên ẩn danh thành phiên đã xác thực bằng cách giữ nguyên ID. Sau khi xác thực thành công, ứng dụng tạo ID mới, gắn trạng thái đã xác thực với ID mới và vô hiệu hóa ID cũ. Khi đó, ID cũ không còn tham chiếu đến phiên đăng nhập.

## Khi nào cần xoay session ID?

Ít nhất phải xoay ID sau khi đăng nhập thành công. Ngoài ra, cần đánh giá xoay ID khi ranh giới tin cậy hoặc mức quyền của phiên thay đổi:

| Sự kiện | Hành động đề xuất | Lý do |
|---|---|---|
| Đăng nhập thành công | Bắt buộc tạo ID mới và vô hiệu hóa ID trước đăng nhập. | Ngăn session fixation. |
| Step-up/MFA hoàn tất | Xoay ID khi phiên được nâng lên mức bảo đảm cao hơn. | Tách phiên trước và sau khi tăng mức tin cậy. |
| Chuyển sang tài khoản khác | Hủy phiên cũ và tạo phiên mới. | Tránh trộn trạng thái của hai chủ thể. |
| Thay đổi quyền quản trị hoặc vai trò nhạy cảm | Xoay ID hoặc tái tạo phiên theo chính sách. | Giảm nguy cơ giữ lại trạng thái phiên cũ. |
| Khôi phục tài khoản hoặc thay đổi thông tin xác thực quan trọng | Xoay ID và cân nhắc hủy các phiên khác. | Bảo vệ sau sự kiện có thể làm thay đổi quyền kiểm soát tài khoản. |
| Phát hiện dấu hiệu session bị lộ | Vô hiệu hóa ID nghi bị lộ và tạo phiên mới sau khi xác minh lại. | Ngăn tiếp tục sử dụng credential bị xâm phạm. |

Không nhất thiết phải xoay ID ở mọi request. Xoay quá thường xuyên có thể gây lỗi trải nghiệm và race condition giữa các tab. Hãy chọn các điểm chuyển trạng thái bảo mật rõ ràng và triển khai việc thay ID một cách nhất quán.

## Quy trình xoay ID an toàn

Việc xoay ID cần được thực hiện như một thao tác nhất quán trong session store:

1. Xác minh sự kiện cho phép tạo hoặc nâng cấp phiên, chẳng hạn callback OIDC đã hợp lệ.
2. Sinh session ID mới từ CSPRNG.
3. Tạo bản ghi phiên mới với chủ thể, issuer, thời điểm xác thực, quyền và thời hạn đã được kiểm tra.
4. Chỉ chuyển các dữ liệu ứng dụng cần thiết và an toàn từ phiên cũ; không sao chép mù quáng toàn bộ trạng thái.
5. Vô hiệu hóa ID cũ hoặc loại bỏ ánh xạ cũ trong cùng giao dịch logic.
6. Gửi cookie chứa ID mới về trình duyệt qua HTTPS với thuộc tính bảo vệ phù hợp.
7. Đảm bảo request tiếp theo dùng ID mới; request dùng ID cũ phải bị từ chối.

Pseudocode minh họa, không phụ thuộc ngôn ngữ hoặc framework:

```text
function establishAuthenticatedSession(oldSessionId, verifiedIdentity):
    require verifiedIdentity.isValid

    newSessionId = secureRandomSessionId()
    newSession = {
        subject: verifiedIdentity.subject,
        issuer: verifiedIdentity.issuer,
        authenticatedAt: verifiedIdentity.authTime,
        createdAt: now(),
        lastActivityAt: now(),
        absoluteExpiresAt: policy.absoluteExpiry(),
        privileges: loadCurrentPrivileges(verifiedIdentity)
    }

    atomically:
        sessionStore.create(newSessionId, newSession)
        if oldSessionId exists:
            sessionStore.invalidate(oldSessionId)

    return newSessionId
```

Đây là mô hình khái niệm. Trong triển khai thực tế, cần xử lý lỗi giữa các bước để không tạo phiên mới nhưng vẫn giữ ID cũ hợp lệ, hoặc xóa phiên cũ trước khi có thể hoàn tất phiên mới mà khiến người dùng rơi vào trạng thái không nhất quán. Cần có thao tác nguyên tử hoặc cơ chế khôi phục phù hợp với session store.

## Không sao chép toàn bộ dữ liệu của phiên cũ

Phiên ẩn danh có thể chứa dữ liệu trước đăng nhập như giỏ hàng, lựa chọn ngôn ngữ hoặc đường dẫn quay lại. Sau đăng nhập, chỉ chuyển các trường đã được kiểm tra và không làm tăng quyền ngoài ý muốn.

Không nên chuyển tiếp một cách mù quáng:

- Quyền hoặc role do client gửi lên.
- Đường dẫn redirect chưa được xác thực.
- CSRF token cũ hoặc transaction đã hoàn tất.
- Dữ liệu định danh do người dùng tự khai báo nhưng chưa kiểm tra.
- Trạng thái xác thực hoặc cờ “đã đăng nhập” từ session trước.
- Dữ liệu có thể chứa HTML/script không an toàn.

Các transaction OAuth/OIDC như state, nonce và PKCE verifier chỉ được giữ trong thời gian cần thiết để xử lý callback. Sau khi giao dịch hoàn tất, xóa chúng theo vòng đời. Không mang verifier sang phiên đăng nhập lâu dài.

## Bảo vệ session ID trong cookie

Với ứng dụng web, session ID thường được truyền bằng cookie. Cookie nên được cấu hình để hạn chế truy cập từ script, gửi qua kết nối an toàn và giảm nguy cơ bị gửi trong ngữ cảnh cross-site không mong muốn.

Ví dụ header:

```http
Set-Cookie: __Host-app_session=RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

Các thuộc tính:

| Thuộc tính | Tác dụng |
|---|---|
| `Secure` | Trình duyệt chỉ gửi cookie qua HTTPS. |
| `HttpOnly` | JavaScript phía trang không đọc trực tiếp được cookie. Điều này giảm khả năng đánh cắp cookie qua XSS, nhưng không ngăn XSS thực hiện hành động thay người dùng. |
| `SameSite` | Hạn chế cookie được gửi trong một số request cross-site, giúp giảm rủi ro CSRF. Cần chọn phù hợp với luồng đăng nhập và response mode OIDC. |
| `Path=/` | Cookie có phạm vi đường dẫn toàn ứng dụng. |
| Tiền tố `__Host-` | Yêu cầu cookie có `Secure`, `Path=/` và không có thuộc tính `Domain` trong các trình duyệt hỗ trợ quy tắc này. |

`SameSite=Lax` thường phù hợp với callback điều hướng top-level bằng GET. Nếu dùng response mode OIDC như `form_post`, cookie có thể cần được gửi trong ngữ cảnh cross-site POST; phải kiểm tra hành vi trình duyệt và cấu hình tương ứng, chẳng hạn `SameSite=None; Secure` khi thật sự cần. Không chọn `SameSite=None` một cách mặc định nếu không có nhu cầu.

Cookie session ID không nên đặt thuộc tính `Domain` rộng nếu không cần chia sẻ giữa subdomain. Không truyền session ID trong query string vì URL có thể xuất hiện trong lịch sử trình duyệt, log, analytics hoặc Referer.

`HttpOnly` và `SameSite` không thay thế CSRF protection, kiểm soát XSS, CSP hoặc xác thực nguồn request. Chúng là các lớp bảo vệ bổ sung.

## Quản lý thời hạn phiên

Một phiên nên có ít nhất hai giới hạn thời gian:

- **Idle timeout:** hết hạn sau một khoảng thời gian không có hoạt động hợp lệ.
- **Absolute timeout:** hết hạn sau một tổng thời gian tối đa kể từ khi phiên được tạo hoặc xác thực, kể cả khi người dùng vẫn hoạt động.

Ví dụ chính sách minh họa:

```text
idle_timeout = 20 phút
absolute_timeout = 8 giờ
```

Các giá trị cần chọn theo mức nhạy cảm của ứng dụng, yêu cầu vận hành và chính sách tổ chức. Không có một ngưỡng chung phù hợp cho mọi hệ thống.

Khi request hợp lệ đến, ứng dụng có thể cập nhật `lastActivityAt` và gia hạn idle timeout, nhưng không nên vượt qua absolute timeout. Một phiên có thể bị từ chối dù cookie trong trình duyệt vẫn còn, vì session store phía server là nguồn quyết định cuối cùng.

Không dùng thời hạn cookie phía trình duyệt làm cơ chế duy nhất. Kẻ tấn công có thể sao chép cookie trước khi hết hạn; máy chủ phải kiểm tra trạng thái và thời hạn phiên mỗi khi nhận request.

## Hủy session ID khi đăng xuất

Đăng xuất cục bộ phải làm mất hiệu lực phiên ở phía máy chủ. Chỉ xóa cookie trên trình duyệt là chưa đủ, vì một bản sao cookie có thể vẫn được kẻ tấn công giữ lại.

Quy trình đăng xuất cục bộ:

1. Xác định phiên hiện tại từ cookie hợp lệ.
2. Vô hiệu hóa session ID trong session store hoặc xóa bản ghi phiên tương ứng.
3. Xóa cookie trên trình duyệt bằng cookie có cùng tên, Path và Domain/host scope với cookie ban đầu, đồng thời đặt thời hạn đã qua.
4. Xóa token hoặc credential cục bộ liên quan theo chính sách của ứng dụng.
5. Chuyển người dùng đến trang đã đăng xuất và không giữ lại session ID trong URL.

Ví dụ xóa cookie:

```http
Set-Cookie: __Host-app_session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

Sau khi logout, mọi request dùng session ID cũ phải bị từ chối, kể cả khi cookie vẫn còn trong một tab khác hoặc đã bị sao chép. Với nhiều thiết bị, cần xác định người dùng đang đăng xuất phiên hiện tại hay chọn đăng xuất mọi phiên.

## Đăng xuất ứng dụng khác với đăng xuất OpenID Provider

Ứng dụng và OP có thể duy trì hai phiên độc lập:

- **Local application session:** phiên của ứng dụng, thường được tham chiếu bằng session ID cục bộ.
- **OP/SSO session:** phiên đăng nhập tại nhà cung cấp danh tính, có thể được chia sẻ với nhiều client.

Hủy local session không nhất thiết đăng xuất người dùng khỏi OP. Người dùng có thể được đăng nhập lại ngay khi quay lại ứng dụng nếu phiên SSO vẫn còn hiệu lực. Ngược lại, đăng xuất khỏi OP cũng không tự động bảo đảm mọi phiên cục bộ tại các ứng dụng khác đã bị hủy.

OIDC có cơ chế logout như RP-Initiated Logout và các cơ chế phối hợp front-channel/back-channel tùy khả năng provider. Ứng dụng cần triển khai đúng cơ chế đã hỗ trợ và vẫn phải hủy local session khi nhận yêu cầu logout hợp lệ. Thu hồi access/refresh token là thao tác riêng với việc hủy session ID.

## Hủy phiên khi có sự kiện bảo mật

Ngoài thao tác logout của người dùng, ứng dụng có thể cần hủy một hoặc nhiều phiên khi:

- Người dùng đổi mật khẩu hoặc khôi phục tài khoản.
- Tài khoản bị khóa, đình chỉ hoặc bị xóa.
- Quản trị viên thu hồi quyền hoặc kết thúc phiên.
- Phát hiện session ID bị lộ, hành vi bất thường hoặc đăng nhập từ thiết bị không tin cậy.
- Người dùng chọn “đăng xuất khỏi tất cả thiết bị”.
- Quyền truy cập của nhân viên bị thu hồi khi họ rời tổ chức.

Session store cần hỗ trợ tra cứu phiên theo chủ thể/thiết bị hoặc một chỉ mục tương đương để hủy phiên có mục tiêu. Không lưu session ID thô trong audit log; có thể ghi session reference nội bộ không thể dùng để xác thực, cùng lý do và thời điểm hủy.

Với hệ thống phân tán, cần bảo đảm lệnh hủy phiên được truyền đến các instance liên quan hoặc mọi instance đều tra cứu một nguồn trạng thái chung. Cache cục bộ không được tiếp tục chấp nhận session ID đã bị thu hồi quá lâu.

## Nhiều tab, nhiều request và race condition

Khi xoay hoặc hủy session ID, có thể có nhiều request đồng thời từ nhiều tab. Một request đang dùng ID cũ có thể đến sau khi ID đã bị vô hiệu hóa. Ứng dụng cần xác định hành vi nhất quán:

- Request mới dùng ID cũ sau khi xoay phải bị từ chối hoặc yêu cầu hoàn tất lại luồng xác thực.
- Cookie mới chỉ được gửi sau khi bản ghi phiên mới đã sẵn sàng.
- Không giữ ID cũ hợp lệ vô thời hạn để tránh lỗi tab; điều đó làm suy yếu mục đích xoay ID.
- Nếu cần xử lý request đang chạy, hãy kiểm soát bằng transaction hoặc trạng thái chuyển tiếp có thời hạn rất ngắn và không cho phép ID cũ mở phiên mới.
- Khi logout, hủy phiên phía server trước hoặc đồng thời với việc xóa cookie để tránh cửa sổ sử dụng lại.

Ứng dụng nên kiểm thử các tình huống đăng nhập đồng thời, callback trùng lặp, logout từ một tab trong khi tab khác đang hoạt động, và xoay ID trong lúc có request song song.

## Ví dụ hoàn chỉnh: đăng nhập và đăng xuất

Một cổng nhân viên dùng OIDC Authorization Code Flow với PKCE. Khi người dùng chưa đăng nhập, backend tạo transaction tạm chứa state, nonce, verifier và một đường dẫn quay lại nội bộ đã kiểm tra. Sau khi provider chuyển về callback, backend kiểm tra state, đổi code và xác minh ID token.

Backend không tiếp tục sử dụng session ID ẩn danh. Nó tạo một session ID mới từ CSPRNG, lưu issuer, subject, `auth_time`, thời điểm tạo phiên, quyền hiện hành và thời hạn trong session store, rồi vô hiệu hóa ID cũ. Trình duyệt nhận cookie `Secure`, `HttpOnly` và `SameSite` phù hợp. Transaction tạm được xóa sau khi hoàn tất.

Khi người dùng đăng xuất, backend xóa bản ghi phiên và gửi cookie hết hạn. Nếu người dùng chọn đăng xuất khỏi tất cả thiết bị, backend tra các phiên thuộc chủ thể và vô hiệu hóa từng phiên. Nếu chính sách còn yêu cầu kết thúc SSO tại provider, ứng dụng thực hiện OIDC logout theo cơ chế provider hỗ trợ.

Trong suốt vòng đời, ID token được dùng để xác minh lần xác thực, access token được dùng để gọi resource phù hợp, refresh token được gửi đến token endpoint khi cần, còn session ID chỉ tham chiếu đến phiên cục bộ. Không dùng lẫn các giá trị này.

## Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Giữ nguyên session ID trước đăng nhập sau khi xác thực thành công | Có thể bị session fixation. | Xoay ID ngay sau khi xác thực và vô hiệu hóa ID cũ. |
| Tạo ID từ timestamp hoặc giá trị tuần tự | Kẻ tấn công có thể đoán session ID. | Dùng CSPRNG với entropy cao. |
| Chỉ xóa cookie khi logout | Bản sao cookie vẫn có thể dùng nếu server session còn hiệu lực. | Vô hiệu hóa session phía server và xóa cookie. |
| Lưu session ID trong URL hoặc log | ID có thể rò rỉ qua lịch sử, Referer, analytics hoặc log. | Chỉ truyền qua cookie/header được bảo vệ và che dữ liệu log. |
| Coi ID token là session ID | Trộn bằng chứng xác thực với cơ chế phiên cục bộ. | Tách rõ token OIDC và session ID của ứng dụng. |
| Xoay ID nhưng để ID cũ còn hợp lệ | Kẻ tấn công vẫn có thể sử dụng phiên cũ. | Vô hiệu hóa ID cũ ngay trong thao tác xoay. |
| Sao chép toàn bộ session state trước đăng nhập | Dữ liệu không tin cậy hoặc quyền cũ có thể đi vào phiên đã xác thực. | Chỉ chuyển dữ liệu allow-list đã kiểm tra. |
| Chỉ dùng cookie expiry mà không kiểm tra server-side TTL | Cookie bị sao chép có thể tồn tại sau thời hạn dự kiến. | Kiểm tra idle và absolute timeout tại server. |
| Cho rằng local logout đồng nghĩa OP logout | Phiên SSO vẫn có thể còn và đăng nhập lại tự động. | Phân biệt local session với OP session, triển khai OIDC logout khi cần. |

## Checklist quản lý session ID

- Session ID có được tạo từ CSPRNG và có entropy đủ cao không?
- ID có hoàn toàn ngẫu nhiên, không chứa dữ liệu người dùng hoặc quyền không?
- Ứng dụng có xoay ID sau đăng nhập thành công và khi nâng mức tin cậy không?
- ID cũ có bị vô hiệu hóa sau khi xoay không?
- Session store có lưu chủ thể, issuer, thời điểm xác thực và thời hạn ở phía server không?
- Cookie có `Secure`, `HttpOnly`, `SameSite` và phạm vi host/path phù hợp không?
- Cấu hình cookie có tương thích với redirect/callback OIDC và response mode đang dùng không?
- Session ID có bị loại khỏi URL, log, analytics và Referer không?
- Có cả idle timeout và absolute timeout không?
- Logout có hủy bản ghi server-side trước hoặc đồng thời với việc xóa cookie không?
- Ứng dụng có phân biệt local session, OP SSO session và token OAuth/OIDC không?
- Có quy trình hủy phiên theo chủ thể, thiết bị và sự kiện bảo mật không?
- Việc xoay/hủy có xử lý nhất quán nhiều tab, request song song và nhiều instance không?

## Tự kiểm tra

1. Session ID khác ID token và access token như thế nào?
2. Vì sao phải xoay session ID ngay sau khi đăng nhập thành công?
3. Session fixation xảy ra như thế nào nếu ứng dụng giữ nguyên ID trước đăng nhập?
4. Vì sao session ID cần được tạo bằng CSPRNG và không chứa thông tin người dùng?
5. Những sự kiện nào ngoài đăng nhập có thể cần xoay ID?
6. Vì sao chỉ xóa cookie ở trình duyệt không đủ để đăng xuất an toàn?
7. Idle timeout khác absolute timeout như thế nào?
8. Local application logout khác OP/SSO logout ra sao?
9. Khi xoay session ID, ứng dụng nên chuyển dữ liệu nào từ phiên cũ và vì sao không sao chép toàn bộ?

Hãy coi session ID là credential nhạy cảm của phiên ứng dụng: tạo nó bằng nguồn ngẫu nhiên an toàn, thay ID khi xác thực hoặc mức quyền thay đổi, vô hiệu hóa ID cũ và hủy bản ghi phía máy chủ khi đăng xuất hoặc thu hồi phiên. Giữ ranh giới rõ ràng giữa session ID cục bộ, phiên SSO của provider và các token OAuth2/OIDC để mỗi cơ chế được quản lý đúng mục đích và vòng đời.
