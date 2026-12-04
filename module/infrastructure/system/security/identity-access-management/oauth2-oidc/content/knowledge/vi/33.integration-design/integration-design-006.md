# Chính sách TTL, refresh, logout và thu hồi

Thiết kế tích hợp OAuth 2.0 và OpenID Connect (OIDC) cần xác định vòng đời của từng credential ngay từ đầu: access token sống bao lâu, refresh token được cấp cho client nào, khi nào phải refresh, logout kết thúc phiên ở đâu và hệ thống mất bao lâu để ngừng chấp nhận token đã thu hồi. Nếu các chính sách này chỉ được quyết định riêng lẻ ở từng ứng dụng, người dùng có thể đã logout nhưng API vẫn chấp nhận token, refresh token có thể tồn tại quá lâu hoặc một sự kiện account disable không lan đến các dịch vụ liên quan.

TTL, refresh, logout và revocation là các cơ chế liên quan nhưng có mục đích khác nhau. TTL giới hạn thời gian một credential được chấp nhận; refresh cấp access token mới theo grant đã có; logout kết thúc một hay nhiều phiên người dùng; revocation yêu cầu authorization server (AS) vô hiệu hóa token/grant theo khả năng giao thức. Không cơ chế nào tự động thay thế toàn bộ các cơ chế còn lại.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, bài này giúp thiết kế chính sách vòng đời thống nhất cho browser, mobile, BFF, backend service, authorization server và resource server. Nội dung áp dụng chung cho OAuth 2.0/OIDC, không phụ thuộc Java, Spring hay Spring Security.

## 1. Phân biệt các loại thời hạn và credential

Một hệ thống thường có nhiều credential cùng tồn tại. Không dùng một giá trị TTL duy nhất cho tất cả vì mỗi credential có phạm vi, khả năng phát lại và cơ chế thu hồi khác nhau.

| Thành phần | Công dụng | Ai giữ/gửi? | Thời hạn cần quản lý |
|---|---|---|---|
| Authorization code | Đổi lấy token sau authorization | Client nhận qua redirect, gửi đến token endpoint | Ngắn, dùng một lần |
| Access token | Truy cập resource server | Client gửi đến API | Theo mức rủi ro của API và khả năng thu hồi |
| Refresh token | Xin access token mới | Client gửi đến token endpoint | Idle lifetime, absolute lifetime, rotation/reuse policy |
| ID token | Bằng chứng xác thực OIDC dành cho client | OIDC client/BFF | `exp` và thời điểm xác minh; không dùng làm API credential |
| RP session | Phiên đăng nhập tại ứng dụng relying party | Browser/mobile giữ session handle; server giữ trạng thái | Idle timeout và absolute timeout |
| OP session | Phiên đăng nhập tại OpenID Provider | OP quản lý | Theo chính sách SSO, re-authentication và logout |
| DPoP proof | Bằng chứng sở hữu khóa cho một HTTP request | Client tạo proof mới cho request | Cửa sổ thời gian rất ngắn và chống replay |
| Client credential | Xác thực workload/client | Confidential client hoặc workload | Rotation, expiry và thu hồi riêng |

`exp` của access token không phải thời hạn của phiên ứng dụng. Session cookie hết hạn không nhất thiết làm refresh token bị thu hồi. Refresh token bị thu hồi cũng không luôn làm access token JWT đã phát hành mất hiệu lực tức thì. Thiết kế cần ghi rõ từng quan hệ này.

## 2. Xây dựng chính sách TTL theo rủi ro

TTL (time to live) nên dựa trên giá trị tài nguyên, mức độ nhạy cảm, khả năng phát hiện credential bị lộ, trải nghiệm người dùng và khả năng thu hồi. Không có một con số phù hợp cho mọi hệ thống.

Các yếu tố cần xem xét:

- **Mức nhạy cảm:** API đọc nội dung công khai khác API thanh toán, quản trị hoặc dữ liệu sức khỏe.
- **Loại client:** browser public client, mobile app, BFF và workload server có khả năng giữ credential khác nhau.
- **Token audience:** token chỉ dành cho một API có blast radius nhỏ hơn token được chấp nhận bởi nhiều API.
- **Sender constraint:** DPoP hoặc mTLS có thể giảm rủi ro khi token bị sao chép riêng lẻ.
- **Khả năng thu hồi:** opaque token với introspection có thể phản ánh trạng thái mới nhanh hơn JWT tự chứa, tùy cache và availability.
- **Thời gian phát hiện sự cố:** nếu hệ thống cần dừng quyền nhanh, access token lifetime dài sẽ làm tăng cửa sổ rủi ro khi không có trạng thái trực tuyến.
- **Tần suất tương tác:** tác vụ nền hoặc thiết bị hạn chế có thể cần refresh policy khác ứng dụng web tương tác.
- **Độ lệch đồng hồ và cache:** TTL ngắn nhưng clock/cache không nhất quán có thể gây lỗi khó dự đoán.

### Ma trận chính sách mẫu

Các khoảng dưới đây chỉ là ví dụ để bắt đầu threat modeling, không phải giá trị bắt buộc của OAuth/OIDC. Tổ chức cần điều chỉnh theo rủi ro và khả năng AS/API.

| Loại credential | Ví dụ chính sách khởi đầu | Điều cần quyết định |
|---|---|---|
| Authorization code | Vài phút hoặc ngắn hơn | One-time use, client/redirect binding, PKCE |
| Access token cho API thông thường | Khoảng 5–15 phút | Audience, scope, introspection/denylist và clock skew |
| Access token cho API nhạy cảm | Vài phút hoặc ngắn hơn | Rủi ro thao tác, sender constraint, re-authentication |
| Refresh token | Từ giờ đến ngày/tuần tùy client và policy | Rotation, reuse detection, idle/absolute expiry |
| Browser/BFF session | Idle timeout và absolute timeout riêng | Cookie lifetime, server-side session expiry, step-up |
| Mobile app session | Theo policy thiết bị và tài khoản | Secure storage, refresh binding, device revocation |
| DPoP proof | Cửa sổ rất ngắn | `iat`, `jti`, nonce và replay cache |

Không sao chép nguyên ví dụ này vào production. Ví dụ, access token 5 phút không tự động an toàn nếu API không kiểm tra audience; refresh token 1 ngày vẫn có thể nguy hiểm nếu lưu trong nơi dễ bị trích xuất và không có reuse detection.

## 3. Access token lifetime và phạm vi chấp nhận

Access token là credential được resource server chấp nhận. Thời hạn của nó nên phù hợp với audience và quyền được cấp. Token cho API đơn hàng không nên tự động dùng được cho API thanh toán hoặc quản trị.

Một access token JWT thường có các claim như:

```json
{
  "iss": "https://id.example.org",
  "sub": "user-123",
  "aud": "https://api.example.org/orders",
  "scope": "orders.read",
  "iat": 1796374800,
  "exp": 1796375400,
  "jti": "access-token-id-83a1"
}
```

Ví dụ trên chỉ minh họa cấu trúc. Resource server cần xác minh chữ ký, issuer, audience, thời hạn, token type và policy scope trước khi tin claim. Nếu access token là opaque, API có thể dùng introspection hoặc cơ chế trạng thái được AS công bố.

### Vì sao access token thường ngắn hơn refresh token?

Access token được gửi đến resource server và có thể xuất hiện trong nhiều request. Nếu bị lộ, attacker có thể dùng token trong thời gian còn hiệu lực. Refresh token chỉ nên được gửi đến token endpoint và có thể dùng để tạo nhiều access token mới, vì vậy nó thường được bảo vệ chặt hơn và quản lý theo family/rotation.

Access token ngắn giúp giới hạn thời gian token bị lộ có thể sử dụng khi API không có kiểm tra trạng thái trực tuyến. Đổi lại, client cần refresh thường xuyên hơn, AS/token endpoint chịu thêm tải và hệ thống cần xử lý refresh concurrency.

### Không nhầm `exp` với thời điểm logout

`exp` là giới hạn thời gian token được chấp nhận theo profile. Nó không biết người dùng đã bấm logout ở một ứng dụng khác hay admin vừa disable tài khoản. Nếu API chỉ xác minh chữ ký và `exp`, JWT có thể vẫn được chấp nhận đến khi hết hạn. Muốn thu hồi nhanh cần một cơ chế trạng thái bổ sung hoặc lifetime ngắn đủ đáp ứng rủi ro.

## 4. Refresh token: quyền xin access token mới

Refresh token được cấp trong token response khi AS và client registration cho phép. Client gửi refresh token đến token endpoint để xin access token mới mà không cần thực hiện lại authorization flow trong mọi lần access token hết hạn.

Refresh token không phải access token và không được gửi đến resource server. Nó thường có giá trị cao hơn vì có thể tạo credential mới. Vì vậy:

- Chỉ cấp refresh token cho client và use case thực sự cần.
- Không yêu cầu scope/resource rộng hơn nhu cầu.
- Giữ refresh token ở nơi an toàn; với BFF, lưu server-side.
- Với public client, áp dụng refresh token rotation hoặc sender constraint theo RFC 9700 và khả năng AS.
- Đặt idle lifetime và absolute lifetime.
- Phát hiện reuse của token đã bị thay thế nếu rotation được dùng.
- Thu hồi token family khi phát hiện compromise theo policy.
- Không ghi refresh token vào log, analytics, URL hoặc crash report.

## 5. Refresh token rotation

Với rotation, mỗi lần refresh thành công, AS phát hành refresh token successor và làm token predecessor không còn được dùng. Client phải thay token cũ bằng token mới một cách nhất quán.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    C->>AS: Refresh request với RT-1
    AS->>AS: Kiểm tra RT-1 còn active và đúng client
    AS->>AS: Tiêu thụ RT-1, tạo RT-2
    AS-->>C: Access token mới + RT-2
    C->>C: Lưu RT-2 nguyên tử
    Note over C,AS: RT-1 không còn được dùng sau rotation
    C->>AS: Lần refresh tiếp theo với RT-2
    AS-->>C: Access token mới + RT-3
```

Rotation làm cho việc sử dụng lại predecessor trở thành tín hiệu có thể phát hiện. Nếu attacker sao chép RT-1 và client hợp lệ đã đổi nó thành RT-2, một lần dùng lại RT-1 có thể cho thấy token bị đánh cắp.

### Reuse detection và token family

AS có thể liên kết các refresh token successor trong cùng một family/grant. Khi phát hiện token đã bị tiêu thụ được dùng lại, AS có thể thu hồi token hiện tại hoặc toàn bộ family để ngăn attacker tiếp tục refresh. Hành vi cụ thể phải theo chính sách AS; client cần xử lý việc bị buộc đăng nhập lại.

Reuse detection có thể tạo false positive nếu client refresh đồng thời từ nhiều tab/process hoặc retry request sau timeout mà không biết lần đầu đã thành công. Do đó client phải điều phối refresh và AS cần có semantics rõ về retry, grace window nếu có, và thu hồi family.

Không tự tạo grace window rộng để mọi token cũ đều tiếp tục dùng được. Nếu AS hỗ trợ grace window, cần ghi rõ thời lượng, điều kiện, tác động bảo mật và cách kiểm thử.

## 6. Refresh concurrency và cập nhật token nguyên tử

Một lỗi thường gặp là nhiều request cùng thấy access token hết hạn rồi đồng thời dùng một refresh token. Với rotation, request đầu có thể tiêu thụ token; request thứ hai gửi lại token cũ và kích hoạt reuse detection.

Client nên triển khai **single-flight refresh** hoặc token broker:

1. Trước khi gọi API, kiểm tra access token còn đủ thời gian sử dụng hay không.
2. Nếu cần refresh, tạo một thao tác refresh dùng chung cho các request đang chờ.
3. Các request khác chờ cùng kết quả, không gửi refresh token riêng.
4. Khi nhận response thành công, lưu access token và refresh token successor theo một thao tác nguyên tử.
5. Chỉ sau khi lưu thành công mới cho request tiếp tục dùng token mới.
6. Nếu refresh thất bại, phân loại lỗi; không retry vô hạn hoặc tiếp tục dùng predecessor.

Trong ứng dụng nhiều process/device, single-flight cục bộ có thể chưa đủ. BFF có thể dùng lock/distributed coordination theo session hoặc token family. Mobile app cần điều phối giữa background task và foreground request. Không chia sẻ một refresh token cho nhiều client độc lập nếu AS không hỗ trợ semantics đó.

### Timeout sau khi gửi refresh request

Nếu client timeout sau khi gửi refresh request, có thể AS đã tiêu thụ token cũ và phát hành token mới nhưng response bị mất. Retry token cũ có thể bị coi là reuse. Client cần hành vi theo hợp đồng AS: có thể phải bắt đầu authorization mới hoặc dùng cơ chế idempotency/retry được provider hỗ trợ. Không tự giả định refresh endpoint idempotent.

## 7. Idle lifetime và absolute lifetime

Refresh token và session nên có hai giới hạn thời gian khác nhau:

- **Idle lifetime:** thời gian tối đa không có hoạt động/refresh hợp lệ trước khi credential hết hiệu lực.
- **Absolute lifetime:** tổng thời gian tối đa kể từ lúc grant/session được tạo, bất kể người dùng hoạt động thường xuyên.

Nếu chỉ có idle timeout, một phiên có thể tồn tại vô hạn khi client refresh đều đặn. Absolute lifetime buộc người dùng xác thực lại sau một khoảng tối đa, giúp giới hạn thời gian quyền được duy trì mà không có tương tác mới.

Ví dụ chính sách minh họa:

```text
Refresh token idle lifetime: 7 ngày kể từ lần sử dụng hợp lệ gần nhất
Refresh token absolute lifetime: 30 ngày kể từ lần cấp grant
Access token lifetime: 10 phút
RP session idle timeout: 30 phút
RP session absolute timeout: 12 giờ
```

Đây chỉ là ví dụ. Hệ thống nhạy cảm có thể yêu cầu ngắn hơn và step-up authentication; workload không tương tác có thể dùng credential rotation khác thay vì phiên người dùng dài hạn.

Idle timeout không nên được reset bởi request vô nghĩa hoặc health check. Định nghĩa rõ hoạt động nào được xem là tương tác hợp lệ hoặc refresh hợp lệ. Absolute lifetime không được kéo dài chỉ vì refresh thành công.

## 8. Refresh policy theo loại client

Các client khác nhau có nơi lưu token và rủi ro khác nhau.

| Client | Chính sách refresh cần cân nhắc |
|---|---|
| SPA trực tiếp | Hạn chế refresh token trong browser; nếu cấp, yêu cầu rotation hoặc sender constraint, reuse detection và lifetime chặt |
| BFF/web confidential client | Lưu refresh token server-side, single-flight, rotation và thu hồi theo RP session |
| Mobile/native public client | Secure storage của hệ điều hành, rotation/sender constraint nếu hỗ trợ, device/session revocation |
| Backend workload | Ưu tiên credential/workload identity và client authentication phù hợp; không dùng refresh token người dùng như service credential |
| CLI/device flow | Bảo vệ token cache theo user/OS account, có expiry và logout/revoke rõ ràng |

Không cấp refresh token cho mọi client chỉ để cải thiện UX. Nếu một client không thể bảo vệ refresh token hoặc không thể thực thi rotation an toàn, cân nhắc dùng session ở backend hoặc yêu cầu authorization lại.

## 9. Logout có nhiều phạm vi

“Logout” có thể có nghĩa khác nhau tùy thành phần:

1. **Local logout:** xóa trạng thái đăng nhập tại một ứng dụng.
2. **Relying Party (RP) logout:** kết thúc phiên tại ứng dụng đang dùng OIDC.
3. **OpenID Provider (OP) logout:** kết thúc phiên đăng nhập tại IdP/OP.
4. **Token revocation:** yêu cầu AS vô hiệu hóa token/grant.
5. **Global/device logout:** kết thúc các phiên hoặc thiết bị liên quan đến một tài khoản.
6. **Account deprovisioning:** chặn danh tính/tài khoản theo sự kiện quản trị; đây không đơn thuần là logout.

Một nút “Sign out” cần mô tả rõ nó kết thúc phiên ở đâu. Xóa cookie của một RP không tự động kết thúc phiên SSO ở OP hoặc các RP khác. Ngược lại, OP logout có thể không xóa mọi local session nếu RP không nhận và xử lý logout notification.

## 10. RP logout và OP logout

### RP logout

RP logout kết thúc phiên ứng dụng tại relying party. Với BFF, ứng dụng thường:

- Đánh dấu session server-side không còn hợp lệ.
- Xóa session/token reference khỏi store hoặc thu hồi session record.
- Xóa cookie ở browser bằng cùng tên và thuộc tính path/domain phù hợp.
- Thu hồi refresh token hoặc grant nếu policy yêu cầu.
- Xóa dữ liệu nhạy cảm khỏi client state/cache theo thiết kế.
- Ghi audit event.

RP logout có thể hoàn tất ngay cả khi OP không truy cập được. Tuy nhiên, phiên OP có thể vẫn hoạt động; lần đăng nhập tiếp theo có thể SSO mà không yêu cầu credential nếu policy cho phép.

### OP logout

OP logout kết thúc phiên tại Identity Provider. OIDC RP-Initiated Logout (OpenID Connect RP-Initiated Logout 1.0) cho phép RP chuyển người dùng đến end-session endpoint theo metadata/registration đã cấu hình. RP có thể gửi `id_token_hint`, `post_logout_redirect_uri` và `state` theo profile.

OP logout có thể ảnh hưởng các client/ứng dụng khác dùng chung phiên SSO, tùy implementation. RP cần xác minh redirect URI sau logout và state callback; không chuyển hướng đến URL do browser tự chỉ định.

Không giả định OP logout tự động thu hồi mọi access token hoặc refresh token. Cần phối hợp logout với token revocation/grant management nếu yêu cầu bảo mật đòi hỏi.

## 11. Front-channel và back-channel logout

OIDC định nghĩa các cơ chế thông báo logout giữa OP và RP. Chúng có hành vi khác nhau:

| Cơ chế | Cách hoạt động | Ưu điểm | Giới hạn |
|---|---|---|---|
| Front-channel logout | OP điều hướng/nhúng thông báo qua browser đến RP logout endpoint | Có thể dùng browser để thông báo nhiều RP | Phụ thuộc browser, cookie và chính sách chặn third-party context |
| Back-channel logout | OP gửi Logout Token trực tiếp đến RP qua back-channel | Không phụ thuộc browser đang mở từng RP | Cần endpoint server-to-server, xác minh token và xử lý idempotent |
| RP-initiated logout | RP khởi tạo điều hướng đến OP end-session endpoint | Cho phép người dùng bắt đầu logout từ app | Không tự đảm bảo mọi RP nhận được trạng thái logout |

### Back-channel Logout Token

Logout Token là JWT do OP phát hành cho RP theo OIDC Back-Channel Logout. RP phải xác minh chữ ký, issuer, audience và các claim bắt buộc như `iat`, `jti`, `events`; token có thể chứa `sid` hoặc `sub` để xác định session/user bị logout. RP cần chống replay và xử lý sự kiện nhiều lần an toàn.

Không dùng Logout Token như access token hoặc ID token đăng nhập thông thường. Nó là thông báo sự kiện logout với profile riêng. Khi nhận được token hợp lệ, RP xác định đúng phiên và thu hồi local session; không xóa toàn bộ tài khoản chỉ vì một session logout.

## 12. Token revocation theo RFC 7009

OAuth 2.0 Token Revocation (RFC 7009) định nghĩa endpoint để client yêu cầu AS thu hồi token. Client gửi token cùng xác thực client phù hợp. AS xử lý token theo khả năng và policy của nó.

Ví dụ request:

```http
POST /oauth2/revoke HTTP/1.1
Host: id.example.org
Authorization: Basic CLIENT_AUTHENTICATION
Content-Type: application/x-www-form-urlencoded

token=REFRESH_TOKEN_VALUE&
token_type_hint=refresh_token
```

Đây là ví dụ minh họa. Endpoint, client authentication và token type hint phải theo discovery/provider documentation. Public client không gửi client secret; confidential client dùng phương thức đã đăng ký.

### Revocation response không phải bằng chứng duy nhất về mọi API đã dừng

RFC 7009 thiết kế response để tránh làm lộ thông tin token có hợp lệ hay không; client không nên suy luận quá nhiều từ response. Quan trọng hơn, việc AS chấp nhận revocation request không bảo đảm mọi resource server đã ngừng chấp nhận access token ngay lập tức.

- Opaque token có thể được API introspect và nhận `active=false`, tùy cache.
- JWT tự chứa có thể tiếp tục được API chấp nhận đến `exp` nếu API không kiểm tra trạng thái trực tuyến.
- Refresh token bị thu hồi ngăn cấp token mới từ grant đó theo semantics AS, nhưng access token đã cấp cần được xử lý riêng.
- Một số AS thu hồi cả token liên quan hoặc grant family; cần xác minh semantics thực tế.

Ma trận tích hợp phải ghi rõ loại token được hỗ trợ tại revocation endpoint, phạm vi thu hồi, propagation delay và cách resource server nhận biết trạng thái mới.

## 13. Introspection và kiểm tra trạng thái token

OAuth 2.0 Token Introspection (RFC 7662) cho phép resource server hỏi AS về trạng thái token. Response có thể chứa `active`, `scope`, `client_id`, `username`, `token_type`, `exp`, `iat`, `sub`, `aud`, `iss` và các claim khác tùy profile.

Introspection giúp API nhận biết token đã bị thu hồi hoặc không còn active, nhưng tạo phụ thuộc runtime vào AS. Cần quyết định:

- Cache response trong bao lâu.
- API làm gì khi introspection endpoint timeout hoặc unavailable.
- Có kiểm tra audience/resource của token không.
- Introspection client được xác thực và phân quyền thế nào.
- Có thể phân biệt token hết hạn, revoked và token không tồn tại hay không (không nên lộ chi tiết cho caller).
- Cách bảo vệ endpoint khỏi bị lạm dụng để dò token.

Cache lâu làm tăng độ trễ thu hồi; không cache làm tăng latency và tải AS. Với API nhạy cảm, cache ngắn hoặc kiểm tra trạng thái trực tuyến có thể phù hợp hơn. Với API ít nhạy cảm, JWT lifetime ngắn có thể là lựa chọn cân bằng. Quyết định phải ghi rõ mục tiêu thời gian thu hồi.

## 14. JWT revocation và giới hạn của token tự chứa

JWT access token có chữ ký cho phép API xác minh cục bộ mà không gọi AS ở mỗi request. Đây là ưu điểm về latency và availability, nhưng token tự chứa không tự biết trạng thái grant đã bị thu hồi sau khi phát hành.

Các cách giảm cửa sổ còn hiệu lực:

- Dùng access token lifetime ngắn.
- Dùng denylist theo `jti` hoặc token fingerprint cho sự kiện thu hồi khẩn cấp.
- Kiểm tra session/account version hoặc authorization epoch khi cần.
- Dùng introspection cho token/API yêu cầu trạng thái mới.
- Phát sự kiện deprovisioning/logout đến resource server để cập nhật cache trạng thái.
- Ràng buộc token với sender bằng DPoP/mTLS để giảm khả năng token bị sao chép riêng lẻ.

Mỗi cách có trade-off. Denylist cần storage và consistency; account version cần claim/lookup và cache; introspection tạo phụ thuộc AS; lifetime ngắn tăng refresh traffic. Không có cơ chế nào được bật một cách miễn phí.

Không thu hồi signing key toàn issuer để xử lý một user logout thông thường. Key rotation/revocation dành cho sự cố khóa hoặc thay đổi mật mã, có ảnh hưởng rộng hơn nhiều.

## 15. Logout và revocation theo loại client

### Browser SPA trực tiếp

- Xóa access token khỏi memory và xóa trạng thái ứng dụng.
- Nếu có refresh token, gọi revocation endpoint theo policy và xóa token cục bộ.
- Điều hướng đến OP logout nếu cần kết thúc SSO.
- Xóa cache dữ liệu nhạy cảm và service worker state theo thiết kế.
- Không giả định xóa token khỏi browser đã thu hồi token bị sao chép trước đó.

SPA trực tiếp có thể khó bảo đảm refresh token được xóa ở mọi tab/device. Cần AS rotation/reuse detection và session management rõ ràng; với yêu cầu kiểm soát tập trung, cân nhắc BFF.

### BFF/web confidential client

- Thu hồi RP session server-side trước hoặc đồng thời với việc xóa cookie.
- Xóa token reference và revoke refresh token/grant theo policy.
- Điều phối logout với OP khi cần.
- Xử lý back-channel logout để kết thúc session khi OP logout ở nơi khác.
- Đảm bảo mọi instance BFF dùng chung session state hoặc có cơ chế invalidation nhất quán.

### Mobile/native app

- Xóa token khỏi secure storage và session state cục bộ.
- Revoke refresh token nếu có mạng và AS hỗ trợ.
- Cho phép quản lý/thu hồi thiết bị từ một kênh khác khi thiết bị bị mất.
- Không phụ thuộc vào app bị mất có thể tự logout.
- Xử lý OP logout/browser session theo API hệ điều hành và provider.

### Backend workload

- Quản lý client credential/key lifecycle, không dùng user logout như cơ chế duy nhất.
- Khi workload bị decommission, revoke client credential, rotate key và dừng cấp token.
- Thu hồi token theo grant/client nếu AS hỗ trợ.
- Cập nhật policy resource server và audit các request còn lại.

## 16. Logout không đồng nghĩa deprovisioning

Logout là kết thúc một phiên hoặc phiên SSO. Deprovisioning là thu hồi quyền sử dụng danh tính/tài khoản do tổ chức hoặc provider quản trị. Hai sự kiện có phạm vi khác nhau.

| Sự kiện | Hành động điển hình |
|---|---|
| Người dùng logout khỏi một ứng dụng | Thu hồi local RP session; tùy chọn logout OP/revoke grant |
| Người dùng logout khỏi OP | OP kết thúc phiên SSO và gửi logout notification nếu hỗ trợ |
| Admin disable account | Chặn đăng nhập mới, thu hồi session/grant và cập nhật authorization state |
| User consent bị thu hồi | Thu hồi quyền/grant liên quan và ngừng gọi API theo consent đó |
| Thiết bị bị mất | Thu hồi session/device grant và refresh token liên quan |
| Client secret/key bị lộ | Rotate/revoke client credential và xử lý token đã cấp theo risk |
| Provider account bị xóa | Disable external identity mapping, xử lý session/token và dữ liệu cục bộ theo policy |

Không xóa dữ liệu nghiệp vụ hoặc chuyển owner chỉ vì nhận logout event. Ngược lại, không chỉ logout một browser khi admin đã deprovision tài khoản và cần chặn mọi phiên.

## 17. Phân phối sự kiện thu hồi trong hệ thống nhiều dịch vụ

Một hệ thống có nhiều RP, BFF và resource server cần truyền trạng thái thu hồi đến các thành phần liên quan. Cách làm có thể gồm back-channel logout, event bus nội bộ, introspection, denylist hoặc kiểm tra session/account version.

Sự kiện nội bộ nên có định danh và phạm vi rõ:

```json
{
  "event_type": "identity.session.revoked",
  "issuer": "https://id.example.org",
  "subject": "user-123",
  "session_id": "sid-opaque-456",
  "grant_id": "grant-789",
  "reason": "admin_deprovisioning",
  "occurred_at": "2026-12-04T10:15:00Z",
  "event_id": "evt-unique-3a91"
}
```

Ví dụ trên là event nội bộ minh họa, không phải schema OIDC chuẩn. Cần bảo vệ event channel bằng xác thực service, chữ ký hoặc cơ chế integrity phù hợp; xác định issuer nguồn, tenant và audience của consumer.

### Idempotency và ordering

- Consumer phải xử lý cùng `event_id` nhiều lần mà không tạo side effect lặp.
- Sự kiện cũ không được mở lại session đã bị thu hồi bởi sự kiện mới hơn.
- Dùng version/sequence hoặc thời điểm authoritative theo hợp đồng nguồn.
- Có dead-letter/retry policy và reconciliation để phát hiện event bị mất.
- Không đưa token thô vào event bus.
- Ghi nhận thời gian nhận và thời gian xử lý để đo propagation delay.

### Mục tiêu propagation

Đặt mục tiêu cụ thể như “BFF session bị thu hồi trong vài giây” hoặc “API nhạy cảm kiểm tra trạng thái mỗi request”. Mục tiêu phải đo được bằng telemetry. Nếu kiến trúc chỉ dựa trên JWT tự chứa có TTL 30 phút, không thể tuyên bố logout toàn hệ thống tức thì nếu không có cơ chế khác.

## 18. Clock skew, cache và distributed consistency

TTL chỉ có ý nghĩa khi các thành phần diễn giải thời gian nhất quán. AS, BFF và API có thể chạy ở nhiều region hoặc node có đồng hồ lệch nhau. Cache introspection/denylist cũng có thể làm trạng thái mới lan chậm.

Thực hành:

- Đồng bộ thời gian server bằng nguồn tin cậy.
- Dùng clock skew nhỏ và thống nhất cho `exp`, `nbf`, `iat`.
- Không kéo dài token lifetime để che lỗi đồng hồ.
- Ghi rõ TTL cache introspection, JWKS, denylist và session store.
- Khi thu hồi, invalidation event cần có retry và quan sát được.
- Dùng monotonic clock cho timeout trong tiến trình.
- Khi cache unavailable, chọn fail-closed hoặc chế độ dự phòng theo mức nhạy cảm; không âm thầm bỏ authorization.

Một API đọc dữ liệu công khai có thể chấp nhận cache trạng thái ngắn. API chuyển tiền hoặc quản trị có thể yêu cầu trạng thái gần thời gian thực. Phải ghi rõ lý do và risk acceptance.

## 19. Chính sách TTL và refresh theo tài nguyên

Không nhất thiết mọi scope trong một hệ thống đều có cùng lifetime. Nếu AS hỗ trợ policy theo resource/client/scope, có thể cấp token ngắn hơn cho hành động nhạy cảm hoặc resource có rủi ro cao.

| Tình huống | Chính sách gợi ý |
|---|---|
| API đọc thông tin cơ bản | Access token ngắn-vừa, scope read-only, audience riêng |
| API thay đổi dữ liệu nhạy cảm | Access token ngắn hơn, scope hẹp, có thể yêu cầu step-up/re-authentication |
| API quản trị | Token ngắn, quyền tối thiểu, audit mạnh và kiểm tra trạng thái nhanh |
| Batch workload | Client credential/workload identity riêng, token audience hẹp và key rotation |
| Mobile app | Refresh rotation/sender constraint, secure storage và device revocation |
| BFF | Token server-side, refresh single-flight, RP session idle/absolute timeout |

Không dùng refresh token để kéo dài một quyền đã bị giảm hoặc consent đã bị thu hồi. AS phải áp dụng policy grant hiện tại khi refresh; nếu quyền không còn hợp lệ, từ chối hoặc cấp token với quyền đã điều chỉnh theo semantics được công bố.

## 20. Ví dụ chính sách và state machine

Một mô hình state đơn giản cho refresh token family:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: cấp RT-1
    ACTIVE --> ROTATED: dùng RT-1 thành công, cấp RT-2
    ROTATED --> ACTIVE: RT-2 là successor hiện tại
    ROTATED --> COMPROMISED: phát hiện RT-1 bị dùng lại
    ACTIVE --> EXPIRED: idle/absolute lifetime hết
    ACTIVE --> REVOKED: logout/admin/consent revoke
    COMPROMISED --> REVOKED: thu hồi family
    EXPIRED --> [*]
    REVOKED --> [*]
```

Đây là mô hình khái niệm. AS có thể quản lý token family theo cách khác, nhưng phải có semantics rõ cho successor, predecessor, reuse, expiry và revoke.

### Ví dụ chính sách dạng YAML

```yaml
clients:
  browser-bff:
    access_token_ttl: 600s
    refresh_token:
      enabled: true
      rotation: required
      reuse_detection: required
      idle_lifetime: 7d
      absolute_lifetime: 30d
    rp_session:
      idle_timeout: 30m
      absolute_timeout: 12h

  mobile-public:
    access_token_ttl: 600s
    refresh_token:
      enabled: true
      rotation: required
      sender_constraint: preferred
      idle_lifetime: 7d
      absolute_lifetime: 30d

resources:
  payments-api:
    access_token_ttl: 300s
    introspection_cache: 15s
    require_audience: https://api.example.org/payments
```

Đây là cấu hình minh họa, không phải schema chuẩn hoặc khuyến nghị TTL phổ quát. Tên field, đơn vị, khả năng policy theo client/resource và semantics refresh phụ thuộc AS. Giá trị phải được phê duyệt sau threat modeling và kiểm thử tải/thu hồi.

## 21. Xử lý lỗi refresh và logout

Client cần phân biệt lỗi tạm thời với lỗi cho thấy credential không còn hợp lệ.

| Tình huống | Hành vi client | Hành vi server/AS |
|---|---|---|
| Access token hết hạn | Thử refresh nếu grant còn hợp lệ | Cấp token mới theo policy |
| Refresh token `invalid_grant` | Dừng dùng token cũ, yêu cầu authorization mới khi cần | Từ chối token hết hạn/revoked/reused |
| Timeout khi refresh | Không retry vô hạn cùng token; xử lý theo provider semantics | Có thể đã tiêu thụ predecessor; response có thể bị mất |
| Reuse detected | Xóa credential local và yêu cầu đăng nhập lại | Thu hồi family theo policy và audit |
| Revocation endpoint unavailable | Đánh dấu logout pending, không tiếp tục dùng refresh token nếu local logout đã được xác nhận | Retry có backoff; session server-side vẫn cần bị vô hiệu hóa |
| OP logout timeout | Hoàn tất local logout, thông báo giới hạn nếu cần | Phiên OP có thể vẫn tồn tại |
| Back-channel logout lặp | Xử lý idempotent | Gửi lại event theo delivery semantics |
| Unknown session ID | Không mở lại session | Trả kết quả phù hợp và ghi audit tối thiểu |

Khi người dùng chủ động logout, ứng dụng nên kết thúc local session ngay cả khi AS revocation endpoint tạm thời không sẵn sàng. Có thể lưu tác vụ revoke cần retry ở server-side với bảo vệ credential; không giữ session hoạt động chỉ để chờ revoke thành công.

## 22. Quan sát và audit vòng đời credential

Telemetry cần giúp trả lời: token sống bao lâu trong thực tế, refresh thất bại bao nhiêu, reuse detection xảy ra ở đâu, logout lan đến API mất bao lâu và token revoked còn được chấp nhận bao lâu.

Các chỉ số nên theo dõi:

- Số access token được cấp theo client/resource và lifetime.
- Tỷ lệ refresh thành công, `invalid_grant`, timeout và retry.
- Số refresh token rotation và reuse detection.
- Số token/session bị revoke theo reason.
- Thời gian từ revoke event đến khi BFF/API ngừng chấp nhận.
- Tỷ lệ introspection cache hit/miss và lỗi AS.
- Back-channel logout delivery, validation failure và duplicate event.
- Session idle/absolute expiry và số lần step-up.
- Token bị từ chối do issuer/audience/scope/expiry mismatch.

Không ghi access token, refresh token, ID token, session cookie, DPoP proof hoặc client secret vào log. Dùng `jti`, session ID dạng opaque hoặc fingerprint đã bảo vệ theo policy. Giới hạn quyền truy cập log và retention.

## 23. Kiểm thử TTL, refresh, logout và revocation

Kiểm thử phải bao gồm happy path, negative path, concurrency, outage và propagation.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Access token còn hạn, đúng audience/scope | API chấp nhận nếu object policy cho phép |
| Access token hết `exp` | API từ chối |
| `nbf` ở tương lai ngoài clock skew | API từ chối |
| Refresh token còn active | AS cấp access token mới và successor nếu rotation bật |
| Refresh token predecessor được dùng lại | AS phát hiện reuse và xử lý family theo policy |
| Hai request refresh đồng thời | Client điều phối; không gây reuse ngoài ý muốn |
| Refresh response timeout sau khi AS đã rotate | Client không retry mù; xử lý theo semantics đã định |
| Refresh token quá idle/absolute lifetime | AS từ chối |
| RP logout | Local session bị vô hiệu hóa và cookie được xóa |
| OP logout | RP nhận và xử lý notification theo profile nếu đăng ký |
| Back-channel logout token sai issuer/audience/signature | RP từ chối |
| Back-channel logout trùng `jti` | Không tạo side effect lặp |
| Revoked opaque token | Introspection trả inactive hoặc trạng thái tương đương |
| Revoked JWT chỉ kiểm tra local signature | API có thể chấp nhận đến `exp`; hành vi phải khớp thiết kế |
| Revoke event bị trễ/mất | Retry/reconciliation phát hiện và cập nhật trạng thái |
| AS/introspection unavailable | API áp dụng fail policy đã định, không âm thầm bỏ xác minh |
| User deprovisioned | Các session/grant liên quan bị xử lý theo policy, không chỉ một browser |

Đo propagation delay bằng timestamp của sự kiện và thời điểm API thực sự từ chối. Không kết luận “logout tức thì” chỉ vì browser đã quay về màn hình đăng nhập.

## 24. Checklist thiết kế

- Có inventory riêng cho authorization code, access token, refresh token, ID token, RP session và OP session không?
- TTL có được chọn theo client, audience, scope và mức nhạy cảm của tài nguyên không?
- Access token có lifetime đủ ngắn và audience hẹp không?
- Refresh token chỉ cấp cho client cần thiết không?
- Public client có rotation hoặc sender constraint theo policy không?
- Refresh token có idle lifetime và absolute lifetime riêng không?
- Client có single-flight refresh và lưu successor nguyên tử không?
- AS có reuse detection và semantics thu hồi token family rõ ràng không?
- Timeout sau refresh có được xử lý mà không retry mù predecessor không?
- RP logout có thu hồi server-side session trước/đồng thời xóa cookie không?
- OP logout, front-channel và back-channel logout có được phân biệt không?
- Logout Token có được xác minh issuer, audience, signature, event và chống replay không?
- Revocation endpoint có hỗ trợ đúng loại token/client không?
- Resource server biết độ trễ revocation thực tế và giới hạn JWT self-contained không?
- Introspection cache TTL và outage policy có được ghi rõ không?
- Deprovisioning, consent revoke, device loss và client credential compromise có quy trình riêng không?
- Sự kiện thu hồi có idempotency, ordering, retry và reconciliation không?
- Clock skew, cache invalidation và propagation delay có được đo không?
- Log/audit có tránh lưu token và secret thô không?
- Đã kiểm thử refresh concurrency, reuse, logout nhiều thiết bị, AS outage và revoke propagation chưa?

## 25. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 – RFC 6749:** access token, refresh token và token endpoint.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** bảo vệ refresh token, public client và token lifecycle.
- **OAuth 2.0 Token Revocation – RFC 7009:** endpoint yêu cầu thu hồi token.
- **OAuth 2.0 Token Introspection – RFC 7662:** kiểm tra trạng thái token tại resource server.
- **OpenID Connect Core 1.0:** phiên xác thực và ID token.
- **OpenID Connect RP-Initiated Logout 1.0:** RP khởi tạo logout tại OP.
- **OpenID Connect Front-Channel Logout 1.0:** thông báo logout qua browser.
- **OpenID Connect Back-Channel Logout 1.0:** thông báo logout trực tiếp từ OP đến RP.
- **OAuth 2.0 Demonstrating Proof of Possession (DPoP) – RFC 9449:** sender-constrained token và proof gắn khóa.
- **OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens – RFC 8705:** ràng buộc token với chứng thư client.

Chính sách TTL, refresh, logout và revocation cần được thiết kế như một vòng đời thống nhất nhưng giữ rõ phạm vi từng credential. Access token ngắn và audience hẹp giới hạn tác động khi bị lộ; refresh rotation cùng reuse detection bảo vệ quyền cấp token mới; RP/OP logout kết thúc các phiên theo từng phạm vi; revocation và introspection giúp hệ thống nhận biết trạng thái đã thay đổi. Khi dùng JWT tự chứa, phải công khai giới hạn thu hồi và đo propagation thực tế thay vì hứa rằng logout sẽ vô hiệu hóa mọi token ngay lập tức.
