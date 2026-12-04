# Incremental authorization theo khả năng hỗ trợ

Incremental authorization là cách ứng dụng xin thêm quyền khi một tính năng mới thực sự cần đến quyền đó. Thay vì yêu cầu tất cả scope ngay lần người dùng đăng nhập đầu tiên, ứng dụng bắt đầu với tập quyền tối thiểu, sau đó khởi tạo thêm một yêu cầu ủy quyền khi người dùng sử dụng tính năng cần quyền bổ sung. Authorization Server có thể dùng phiên đăng nhập hiện có, hiển thị consent cho phần quyền mới và cấp token theo chính sách của mình.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Các nguyên tắc trong bài áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay một framework cụ thể.

## 1. Incremental authorization giải quyết bài toán nào?

Hãy xét một ứng dụng quản lý công việc. Khi người dùng đăng nhập lần đầu, ứng dụng chỉ cần xác thực người dùng và đọc hồ sơ cơ bản để hiển thị giao diện. Vài ngày sau, người dùng chọn tính năng “Đính kèm tệp từ kho lưu trữ”. Tính năng này cần thêm quyền đọc tệp. Nếu ứng dụng đã yêu cầu mọi quyền ngay lần đăng nhập đầu, người dùng có thể phải chấp thuận nhiều quyền mà họ chưa hiểu hoặc chưa có nhu cầu sử dụng.

Incremental authorization chia việc cấp quyền thành những thời điểm gắn với tính năng:

- Ban đầu, ứng dụng chỉ yêu cầu scope cần để đăng nhập và cung cấp trải nghiệm cơ bản.
- Khi người dùng mở tính năng cần đọc tệp, ứng dụng giải thích lý do và yêu cầu thêm scope tương ứng.
- Authorization Server xử lý yêu cầu mới, có thể dùng phiên đăng nhập hiện tại và yêu cầu consent cho quyền bổ sung.
- Ứng dụng chỉ bật tính năng sau khi nhận được token có quyền phù hợp và API xác nhận quyền truy cập.

Cách làm này giúp người dùng hiểu quyền đang được yêu cầu vào đúng thời điểm, giảm quyền cấp dư và cho phép ứng dụng hoạt động với một phần chức năng khi người dùng từ chối quyền bổ sung.

Ví dụ về các giai đoạn cấp quyền:

| Thời điểm | Tính năng | Scope minh họa |
|---|---|---|
| Lần đăng nhập đầu | Xác thực người dùng và hiển thị hồ sơ cơ bản | `openid profile` |
| Người dùng bật đồng bộ lịch | Đọc sự kiện lịch | `calendar.events.read` |
| Người dùng chọn đính kèm tệp | Đọc tệp được người dùng chọn | `files.read` |
| Người dùng bật tính năng chỉnh sửa lịch | Tạo hoặc cập nhật sự kiện | `calendar.events.write` |

Các scope trên chỉ là ví dụ. OAuth không định nghĩa sẵn tên hoặc ý nghĩa của `calendar.events.read` hay `files.read`; Authorization Server và Resource Server phải thống nhất chính xác quyền mà từng scope đại diện.

## 2. Incremental authorization không phải một grant type riêng

OAuth 2.0 định nghĩa các grant như Authorization Code và Client Credentials, cùng tham số `scope` để client yêu cầu phạm vi quyền. Thuật ngữ **incremental authorization** mô tả một cách tổ chức trải nghiệm và quản lý quyền: ứng dụng thực hiện các yêu cầu ủy quyền bổ sung theo nhu cầu phát sinh. OAuth core không định nghĩa một grant type độc lập có tên “Incremental Authorization”, cũng không bắt buộc mọi Authorization Server phải hợp nhất quyền từ nhiều lần consent.

Thông thường, ứng dụng khởi tạo một authorization request mới bằng Authorization Code Flow, kèm scope bổ sung cần cho tính năng. Authorization Server có thể:

- Ghi nhận quyền mới cùng grant đã cấp trước đó và phát hành token với tập quyền được hợp nhất.
- Cấp token chỉ có quyền của yêu cầu hiện tại.
- Yêu cầu người dùng consent lại cho một phần hoặc toàn bộ quyền, theo chính sách.
- Từ chối scope không được phép, không được người dùng chấp thuận hoặc không phù hợp với client.

Hành vi cụ thể phụ thuộc Authorization Server, API và profile tích hợp. Vì vậy, client phải đọc kết quả cấp quyền và tuân theo hợp đồng của nhà cung cấp. Không được giả định rằng yêu cầu scope mới tự động mở rộng mọi access token hoặc refresh token cũ.

## 3. Scope, grant và quyền thực tế

Scope là chuỗi mô tả phạm vi quyền client yêu cầu. Trong authorization request, nhiều scope thường được phân tách bằng dấu cách. Authorization Server có thể cấp đúng tập được yêu cầu, tập nhỏ hơn, hoặc từ chối yêu cầu theo chính sách và consent.

Cần phân biệt bốn khái niệm:

| Khái niệm | Ý nghĩa |
|---|---|
| Requested scopes | Các scope client gửi trong authorization request. |
| Consented scopes | Các quyền người dùng đã chấp thuận, nếu luồng yêu cầu consent của người dùng. |
| Granted scopes | Quyền Authorization Server thực sự cấp cho grant/token theo chính sách. |
| Effective permissions | Quyền mà API cuối cùng cho phép sau khi xét token, chính sách ứng dụng và quyền trên tài nguyên cụ thể. |

Các tập này có thể khác nhau. Người dùng có thể từ chối một quyền; Authorization Server có thể không cho phép một scope; token có thể chỉ đại diện cho một tập quyền hẹp; API có thể từ chối truy cập một tài nguyên dù scope hợp lệ vì người dùng không phải chủ sở hữu hoặc không thuộc tenant tương ứng.

Ví dụ, client yêu cầu `calendar.events.read files.read`, nhưng người dùng chỉ chấp thuận quyền đọc lịch. Ứng dụng không được bật tính năng đọc tệp chỉ vì scope đó từng xuất hiện trong request. Nó phải dựa trên quyền thực sự được cấp và kết quả kiểm tra ở API.

Với JWT access token, Resource Server có thể đọc scope/permission theo profile đã thống nhất sau khi xác minh token. Với opaque token, Resource Server có thể dùng introspection hoặc cơ chế tra cứu. Client không nên suy ra quyền thực tế chỉ từ danh sách scope mình đã gửi.

## 4. Quy trình incremental authorization

Một quy trình tổng quát có thể diễn ra như sau:

1. Người dùng đăng nhập và cấp các quyền cơ bản để ứng dụng hoạt động.
2. Ứng dụng lưu trạng thái quyền đã được cấp theo đúng tài khoản, client và resource; chỉ lưu những thông tin cần thiết để điều phối trải nghiệm.
3. Người dùng chọn một tính năng cần scope bổ sung.
4. Ứng dụng xác định quyền còn thiếu và giải thích rõ tính năng cần quyền gì, để làm gì.
5. Client khởi tạo authorization request mới bằng Authorization Code, tạo `state` và PKCE verifier/challenge mới, gửi scope cần bổ sung theo cách mà Authorization Server hỗ trợ.
6. Authorization Server xác minh yêu cầu, xác định người dùng, áp dụng chính sách consent và có thể yêu cầu xác thực tăng cường.
7. Người dùng chấp thuận hoặc từ chối. Nếu chấp thuận, client nhận authorization code và đổi code tại token endpoint bằng `code_verifier`.
8. Client xử lý token response, xác định scope thực sự được cấp và lưu token theo đúng tài khoản/resource. Nếu token mới thay thế token cũ theo hợp đồng của nhà cung cấp, client cập nhật trạng thái tương ứng.
9. Client gọi API bằng access token phù hợp. Resource Server xác minh token và quyền trên tài nguyên trước khi trả kết quả.
10. Nếu người dùng từ chối hoặc quyền không được cấp, ứng dụng giữ các tính năng cơ bản hoạt động và giải thích tính năng bổ sung chưa khả dụng.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Client application
    participant AS as Authorization Server
    participant API as Resource Server
    U->>C: Đăng nhập và dùng tính năng cơ bản
    C->>AS: Authorization Code: scope cơ bản + PKCE
    AS-->>C: Access token cho quyền đã cấp
    C->>API: Gọi API cơ bản
    API-->>C: Kết quả được phép
    U->>C: Chọn tính năng cần quyền mới
    C->>C: Xác định scope còn thiếu
    C->>AS: Authorization request mới: scope bổ sung + state + PKCE
    AS->>U: Consent hoặc xác thực tăng cường nếu cần
    AS-->>C: Authorization code hoặc lỗi từ chối
    C->>AS: Đổi code với code_verifier
    AS-->>C: Token response theo chính sách cấp quyền
    C->>API: Gọi API bằng access token phù hợp
    API->>API: Xác minh token, scope và quyền tài nguyên
    API-->>C: Kết quả hoặc từ chối truy cập
```

Trong triển khai thực tế, Authorization Server có thể dùng cookie phiên đăng nhập sẵn có nên người dùng không cần nhập lại mật khẩu. Tuy nhiên, việc có phiên đăng nhập không có nghĩa consent mới luôn được bỏ qua. Với quyền nhạy cảm, server có thể yêu cầu người dùng xác thực lại, MFA hoặc xác nhận consent rõ ràng.

## 5. Xây dựng authorization request bổ sung

Khi tính năng cần quyền mới, client khởi tạo một authorization request theo Authorization Code Flow. Ví dụ minh họa:

```http
GET /authorize?
  response_type=code&
  client_id=work-planner-web&
  redirect_uri=https%3A%2F%2Fplanner.example.test%2Foauth%2Fcallback&
  scope=openid%20profile%20calendar.events.read%20files.read&
  state=<random_state>&
  code_challenge=<base64url_sha256_challenge>&
  code_challenge_method=S256 HTTP/1.1
Host: login.example.test
```

Đây là ví dụ khái niệm; URL thực tế phải được mã hóa đúng và được tạo bởi thư viện OAuth/OIDC đã được kiểm chứng. Client cần:

- Giữ nguyên `client_id` và redirect URI đã đăng ký cho đúng ứng dụng.
- Tạo `state` mới, ngẫu nhiên và liên kết với giao dịch đang chờ.
- Tạo PKCE verifier/challenge mới cho lần authorization này; không tái sử dụng verifier của giao dịch cũ.
- Yêu cầu tập scope cần thiết theo quy tắc của Authorization Server. Nếu nhà cung cấp yêu cầu gửi cả scope cũ và scope mới, client phải tuân theo tài liệu của họ.
- Khi dùng OIDC, duy trì scope `openid` nếu yêu cầu mới cũng là một OIDC authentication request; không nhầm scope OIDC với scope của API.
- Nếu yêu cầu `nonce`, lưu nonce theo giao dịch và kiểm tra ID token tương ứng.

Một số nhà cung cấp hỗ trợ tham số hoặc cơ chế riêng để hợp nhất các quyền đã cấp, yêu cầu consent cho phần mới hoặc chọn tài khoản. Những tham số này không thuộc một quy tắc incremental authorization chung của OAuth core. Chỉ dùng khi đã xác nhận đặc tả và hành vi của Authorization Server đang tích hợp.

## 6. Đọc token response và cập nhật quyền

Sau khi đổi authorization code, client nhận token response. Response có thể chứa `access_token`, `token_type`, `expires_in`, có thể có `refresh_token` và `scope`. Theo RFC 6749, trường `scope` trong token response được yêu cầu khi scope thực tế khác scope đã yêu cầu; nếu không xuất hiện, client diễn giải theo quy tắc của giao thức và ngữ cảnh request. Với incremental authorization, nhà cung cấp có thể có thêm quy tắc về cách quyền cũ và mới được kết hợp.

Ví dụ response minh họa:

```json
{
  "access_token": "<redacted_access_token>",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "openid profile calendar.events.read files.read"
}
```

Client cần:

1. Xác nhận token response đến từ token endpoint tin cậy qua TLS đã được xác minh.
2. Xử lý token theo loại client và chính sách lưu trữ an toàn.
3. Ghi nhận phạm vi được cấp theo hợp đồng của Authorization Server, không chỉ ghi lại scope đã yêu cầu.
4. Gắn quyền với đúng `client_id`, tài khoản/subject, issuer và resource/audience liên quan.
5. Không giả định access token cũ đã được mở rộng hoặc vẫn còn phù hợp với API mới.
6. Nếu response không cấp refresh token mới, không tự xóa refresh token cũ chỉ vì trường đó vắng mặt; xử lý theo hợp đồng token và trạng thái đã lưu.
7. Nếu provider phát hành token mới thay thế token cũ hoặc áp dụng refresh token rotation, cập nhật trạng thái theo đúng quy tắc và xử lý đồng thời an toàn.

Không phải Authorization Server nào cũng trả một access token có toàn bộ quyền từ các lần consent trước. Có hệ thống cấp token riêng cho từng resource hoặc từng lần yêu cầu; có hệ thống kết hợp quyền theo grant. Do đó, ứng dụng nên lưu trạng thái quyền theo từng resource và kiểm tra token thực tế được dùng cho API nào.

## 7. Incremental authorization và refresh token

Refresh token dùng để xin access token mới khi token hiện tại hết hạn, theo quyền đã được cấp cho grant. Theo OAuth 2.0, refresh request không phải con đường để tự mở rộng quyền vượt quá phạm vi đã được cấp; client chỉ có thể yêu cầu scope bằng hoặc hẹp hơn scope ban đầu theo quy tắc của RFC 6749. Nếu cần scope mới, thông thường phải khởi tạo một authorization request mới để người dùng hoặc chính sách cấp quyền xử lý.

Vì vậy, không nên gửi refresh token với kỳ vọng server tự cấp quyền mới. Cần phân biệt:

- **Refresh:** làm mới access token trong phạm vi grant đã có.
- **Incremental authorization:** khởi tạo thêm một lần ủy quyền để xin quyền mới.
- **Re-consent:** yêu cầu người dùng xem xét hoặc chấp thuận lại quyền theo chính sách; có thể xảy ra khi xin quyền mới hoặc khi quyền cũ cần xác nhận lại.

Refresh token có thể được xoay vòng. Nếu server cấp refresh token mới, client phải lưu token mới an toàn và xử lý token cũ theo chính sách rotation. Nếu phát hiện refresh token cũ bị tái sử dụng, Authorization Server có thể thu hồi chuỗi token liên quan. Việc xin thêm scope không nên làm client ghi đè refresh token đang dùng bằng một giá trị rỗng hoặc token không gắn đúng grant.

## 8. Incremental authorization và consent

Consent là quyết định cho phép client truy cập một tập quyền. Một trải nghiệm consent tốt cần giúp người dùng hiểu:

- Tên ứng dụng và tổ chức vận hành ứng dụng.
- Dữ liệu hoặc tài nguyên mà ứng dụng muốn truy cập.
- Hành động ứng dụng có thể thực hiện, ví dụ chỉ đọc hay có thể chỉnh sửa.
- Lý do tính năng cần quyền đó và thời điểm quyền được sử dụng.
- Cách từ chối, thu hồi hoặc xem lại quyền đã cấp.

Incremental authorization nên gắn consent với hành động người dùng vừa chọn. Nếu người dùng chọn đính kèm tệp, ứng dụng giải thích vì sao cần quyền đọc tệp tại thời điểm đó. Không nên hiển thị một danh sách quyền kỹ thuật khó hiểu hoặc yêu cầu nhiều scope không liên quan cùng lúc.

Một số nguyên tắc thiết kế consent:

1. Yêu cầu scope nhỏ nhất đủ cho tính năng.
2. Mô tả quyền bằng ngôn ngữ người dùng, phân biệt đọc, tạo, sửa và xóa.
3. Không lặp lại consent không cần thiết nếu nhà cung cấp đã ghi nhận grant còn hiệu lực.
4. Không che giấu hoặc làm khó thao tác từ chối.
5. Nếu người dùng từ chối, giữ các tính năng không cần scope đó hoạt động.
6. Cung cấp nơi xem hoặc thu hồi quyền đã cấp nếu hệ thống hỗ trợ.

Tham số OIDC như `prompt=consent` có thể yêu cầu OpenID Provider hiển thị consent theo đặc tả OIDC, nhưng không phải cơ chế hợp nhất scope chung. Chỉ dùng khi cần và hiểu tác động; yêu cầu consent ở mọi lần gọi có thể gây mệt mỏi và khiến người dùng chấp thuận theo thói quen.

## 9. Xử lý khi người dùng từ chối hoặc chỉ cấp một phần quyền

Ứng dụng cần xem việc từ chối là một kết quả hợp lệ của quy trình. Không nên coi từ chối là lỗi hệ thống hoặc liên tục tự động mở lại màn hình consent.

| Tình huống | Cách ứng dụng nên xử lý |
|---|---|
| Người dùng từ chối toàn bộ yêu cầu | Giữ các tính năng cơ bản; thông báo tính năng cần quyền chưa thể sử dụng. |
| Authorization Server từ chối một scope theo chính sách | Không gọi API dựa trên scope đó; hướng người dùng đến quản trị viên nếu đây là quyền do tổ chức kiểm soát. |
| Người dùng chỉ cấp một phần quyền | Chỉ bật tính năng tương ứng với tập quyền thực tế; không giả định scope còn thiếu đã được cấp. |
| Token hợp lệ nhưng thiếu scope | API từ chối với lỗi quyền phù hợp; ứng dụng có thể đề nghị người dùng thực hiện incremental authorization nếu phù hợp. |
| Người dùng thu hồi grant sau đó | Ngừng sử dụng token/refresh token liên quan theo chính sách; yêu cầu cấp quyền lại khi tính năng cần. |
| Người dùng đổi tài khoản | Không gắn quyền hoặc token của tài khoản cũ vào phiên của tài khoản mới. |

OAuth có thể trả lỗi `access_denied` khi người dùng hoặc Authorization Server từ chối yêu cầu. Nếu nhà cung cấp hỗ trợ cấp một tập scope nhỏ hơn, client cần dựa trên scope thực tế được trả về và chính sách API. Không tự suy diễn rằng không có lỗi nghĩa là tất cả scope đã được cấp.

## 10. Nhiều tài nguyên và nhiều API

Một ứng dụng có thể cần quyền trên nhiều API khác nhau. Ví dụ, ứng dụng quản lý công việc gọi API lịch và API lưu trữ tệp. Scope của hai API có thể khác nhau, audience cũng có thể khác nhau. Việc có một grant cho một API không có nghĩa access token đó dùng được cho API còn lại.

OAuth Resource Indicators (RFC 8707) cho phép client chỉ rõ resource đích trong authorization hoặc token request theo profile được hỗ trợ. Authorization Server có thể dùng thông tin này để phát hành access token dành cho đúng resource. Resource Server phải kiểm tra audience/resource và từ chối token dành cho API khác.

Với quyền chi tiết hơn scope dạng chuỗi, Rich Authorization Requests (RAR, RFC 9396) định nghĩa tham số `authorization_details` để mô tả cấu trúc quyền truy cập, chẳng hạn loại tài nguyên và hành động cụ thể. RAR không tự động được mọi Authorization Server hỗ trợ và không loại bỏ scope nếu hệ thống vẫn yêu cầu scope. Client phải tuân thủ profile và hợp đồng của nhà cung cấp.

Ví dụ, người dùng có thể cấp quyền đọc một thư mục cụ thể thay vì toàn bộ kho lưu trữ. Dù token có scope đọc tệp, API vẫn cần xác nhận quyền trên thư mục đó. Với RAR hoặc cơ chế quyền chi tiết tương tự, thông tin tài nguyên/hành động có thể giúp thể hiện rõ hơn ý định ủy quyền, nhưng Resource Server vẫn là nơi thực thi chính sách.

## 11. Incremental authorization trong ứng dụng web, mobile và dịch vụ

| Bối cảnh | Cách áp dụng | Điểm cần chú ý |
|---|---|---|
| Web có backend | Backend quản lý phiên ứng dụng; khi người dùng chọn tính năng mới, khởi tạo Authorization Code Flow bổ sung và xử lý callback ở backend. | Bảo vệ cookie phiên, state, PKCE và token; không gửi refresh token vào trình duyệt nếu kiến trúc không yêu cầu. |
| Mobile native | Ứng dụng mở user-agent hệ thống để yêu cầu quyền mới qua Authorization Code + PKCE. | Không nhúng client secret; lưu token trong vùng lưu trữ an toàn của hệ điều hành; liên kết callback với giao dịch đang chờ. |
| Ứng dụng trình duyệt | Client công khai yêu cầu quyền bổ sung theo luồng được hỗ trợ; có thể dùng backend/BFF để quản lý token. | Tránh lưu token dài hạn trong nơi dễ bị JavaScript không tin cậy truy cập; PKCE và bảo vệ chống XSS/CSRF vẫn quan trọng. |
| Dịch vụ máy-với-máy | Quản trị viên hoặc quy trình cấp quyền cập nhật quyền app-only cho client/workload. | Không có consent người dùng cuối trong Client Credentials; quyền mới thường cần thay đổi chính sách/registration và phát hành token theo cấu hình mới. |

Incremental authorization thường gắn với quyền người dùng trong ứng dụng tương tác. Với app-only access, việc xin thêm quyền không nhất thiết là màn hình consent của người dùng; nó có thể là thay đổi application permission do quản trị viên phê duyệt, sau đó workload lấy token mới. Không nên dùng cùng một trải nghiệm hoặc giả định cho cả delegated và app-only.

## 12. Bảo vệ incremental authorization

Yêu cầu quyền mới là một điểm nhạy cảm vì nó có thể làm tăng khả năng truy cập của ứng dụng. Cần bảo vệ cả authorization request, consent và token sau khi cấp:

1. **Liên kết đúng tài khoản và client:** lưu giao dịch theo phiên, issuer, `client_id` và tài khoản dự kiến; không áp dụng grant của một người dùng cho phiên người dùng khác.
2. **Dùng Authorization Code + PKCE:** tạo verifier/challenge mới cho mỗi giao dịch; xác minh `state` khi callback.
3. **Không tự tăng scope:** chỉ yêu cầu scope do tính năng cần; không thêm scope quản trị hoặc quyền rộng làm mặc định.
4. **Kiểm tra kết quả cấp quyền:** dựa trên token response và hợp đồng provider; không coi scope được yêu cầu là scope đã cấp.
5. **Ràng buộc resource/audience:** xin token đúng API và không dùng một access token cho nhiều API nếu audience không cho phép.
6. **Bảo vệ token và refresh token:** truyền qua TLS, không đưa vào URL/log; lưu trữ an toàn và hỗ trợ rotation/thu hồi theo khả năng.
7. **Xử lý callback an toàn:** kiểm tra state, issuer/authorization response theo profile, chống callback giả và không để open redirect làm rò code.
8. **Chống consent phishing:** hiển thị tên ứng dụng, tổ chức và quyền cần thiết rõ ràng; giám sát client yêu cầu quyền bất thường.
9. **Giới hạn tần suất yêu cầu:** tránh liên tục mở consent; có backoff hoặc yêu cầu người dùng chủ động thử lại khi phù hợp.
10. **Kiểm tra quyền tại API:** scope hợp lệ vẫn phải kết hợp kiểm tra tenant, chủ sở hữu, trạng thái và chính sách nghiệp vụ.

Đặc biệt, không nên dựa vào giá trị `scope` do client gửi từ giao diện người dùng. Backend cần xác định tập quyền hợp lệ cho tính năng và kiểm tra quyền trước khi khởi tạo yêu cầu ủy quyền. Nếu client có thể tùy ý thêm scope, người dùng có thể bị dẫn đến consent cho quyền ngoài mục đích sản phẩm.

## 13. Những lỗi thiết kế thường gặp

- **Yêu cầu mọi scope ngay lần đăng nhập đầu.** Người dùng khó hiểu vì sao ứng dụng cần nhiều quyền; hãy bắt đầu với tập tối thiểu và xin thêm theo tính năng.
- **Cho rằng incremental authorization là grant type chuẩn.** Đây là cách tổ chức nhiều authorization request; hành vi hợp nhất grant phụ thuộc Authorization Server.
- **Cho rằng yêu cầu scope mới tự động mở rộng token cũ.** Token cũ có thể không đổi; hãy dùng token response phù hợp và đúng resource.
- **Dùng refresh token để xin quyền mới.** Refresh token chỉ làm mới quyền trong phạm vi grant đã có; quyền mới thường cần authorization request mới.
- **Coi requested scopes là granted scopes.** Người dùng hoặc server có thể từ chối hoặc giới hạn quyền; phải kiểm tra quyền thực tế.
- **Gộp scope của nhiều API vào một token không kiểm soát.** Audience/resource phải đúng; token dành cho API này không mặc nhiên dùng được ở API khác.
- **Hiển thị consent lặp lại không cần thiết.** Điều này gây consent fatigue; hãy dựa vào trạng thái grant và chính sách provider.
- **Không xử lý từ chối.** Người dùng có quyền từ chối; ứng dụng cần giữ chức năng cơ bản và giải thích giới hạn tính năng.
- **Áp dụng grant người dùng cho tài khoản khác.** Grant phải gắn với đúng issuer, client, subject và resource.
- **Coi app-only permission giống delegated consent.** Quyền của workload thường cần quy trình quản trị/phê duyệt riêng, không có người dùng cuối consent trong Client Credentials.

## 14. Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Người dùng chấp thuận scope bổ sung | Client nhận token theo chính sách cấp quyền và chỉ bật tính năng sau khi kiểm tra quyền. |
| Người dùng từ chối | Tính năng cần scope mới bị giới hạn; các tính năng cơ bản tiếp tục hoạt động. |
| Authorization Server cấp ít scope hơn yêu cầu | Client ghi nhận tập quyền thực tế và không gọi API bằng quyền chưa được cấp. |
| Callback có `state` không khớp | Client từ chối phản hồi và không đổi authorization code. |
| PKCE verifier sai | Token endpoint từ chối việc đổi authorization code. |
| Token mới dành cho resource khác | API hiện tại từ chối do audience/resource không phù hợp. |
| Access token cũ không có scope mới | API từ chối tính năng mới; client dùng quy trình xin quyền bổ sung và token phù hợp. |
| Refresh token yêu cầu scope vượt quyền đã cấp | Authorization Server từ chối hoặc giới hạn theo quy tắc; không có quyền mới ngoài grant. |
| Người dùng thu hồi quyền sau khi cấp | Ứng dụng xử lý token/grant theo cơ chế thu hồi và không tiếp tục gọi API với quyền đã mất. |
| Tài khoản đổi giữa quá trình consent | Callback được liên kết đúng giao dịch và subject; không gắn token vào tài khoản khác. |
| Workload app-only cần quyền mới | Quy trình quản trị/phê duyệt quyền ứng dụng được thực hiện; workload nhận token mới theo cấu hình. |

## 15. Ghi nhớ

Incremental authorization là cách xin quyền bổ sung khi người dùng sử dụng tính năng cần quyền đó. Ứng dụng nên bắt đầu với scope tối thiểu, giải thích rõ yêu cầu mới và dùng authorization request mới theo Authorization Code + PKCE. OAuth core không chuẩn hóa một grant type incremental riêng hoặc bắt buộc Authorization Server hợp nhất scope giữa các lần cấp quyền. Hãy phân biệt requested, consented, granted scopes và quyền thực tế tại API; không dùng refresh token để tự mở rộng quyền. Token mới phải được gắn đúng issuer, client, subject và resource; Resource Server tiếp tục xác minh token, audience, scope và quyền trên tài nguyên. Nếu người dùng từ chối, ứng dụng cần giữ các tính năng không phụ thuộc quyền mới hoạt động. Với app-only access, thay đổi quyền thường đi qua quy trình quản trị và phê duyệt của workload, không phải consent của người dùng cuối.

## Tài liệu chuẩn tham khảo

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, đặc biệt scope và refresh token.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 8707 — *Resource Indicators for OAuth 2.0*.
- RFC 9396 — *OAuth 2.0 Rich Authorization Requests (RAR)*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OpenID Connect Core 1.0 — Authentication Request, scope và consent liên quan.
