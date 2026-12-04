# Session management và khả năng hỗ trợ của provider

Quản lý phiên trong OpenID Connect (OIDC) cần phối hợp trạng thái đăng nhập tại OpenID Provider (OP) với phiên cục bộ của từng Relying Party (RP). OP có thể duy trì một phiên SSO dùng chung cho nhiều ứng dụng; mỗi RP lại có cookie và session riêng. Vì vậy, người dùng đăng xuất khỏi OP, phiên OP hết hạn hoặc quản trị viên thu hồi phiên không tự động làm mọi RP kết thúc phiên cục bộ ngay lập tức.

OIDC định nghĩa các cơ chế tùy chọn để RP nhận biết thay đổi phiên hoặc nhận thông báo logout: Session Management qua iframe, Front-Channel Logout và Back-Channel Logout. Khả năng hỗ trợ khác nhau giữa các provider; một OP có thể hỗ trợ một số cơ chế nhưng không hỗ trợ cơ chế khác. RP cần kiểm tra metadata, cấu hình client và thử nghiệm thực tế trước khi phụ thuộc vào một cơ chế. Không được giả định chỉ vì provider hỗ trợ RP-Initiated Logout thì cũng hỗ trợ Session Management hoặc logout liên kênh.

## 1. Các lớp phiên trong hệ thống OIDC

Một tích hợp OIDC thường có nhiều trạng thái phiên độc lập:

| Thành phần | Phạm vi | Ai quản lý? | Ví dụ kết thúc |
|---|---|---|---|
| OP SSO session | Phiên đăng nhập tại nhà cung cấp danh tính, có thể dùng chung giữa nhiều RP. | OP | Người dùng logout khỏi OP, idle/absolute timeout, quản trị viên kết thúc phiên. |
| RP local session | Phiên đăng nhập trong một ứng dụng cụ thể. | RP/backend của ứng dụng | Xóa cookie, vô hiệu hóa session ID, timeout hoặc nhận logout event. |
| Browser session/cookie | Trạng thái cookie trong user-agent. | Trình duyệt và từng domain | Cookie hết hạn, bị xóa, bị chặn hoặc bị phân vùng. |
| Access token | Quyền truy cập một resource/audience. | Authorization server và resource server | Hết hạn, bị thu hồi hoặc không còn đáp ứng policy. |
| Refresh token/grant | Quyền xin access token mới. | Authorization server | Hết hạn, rotation/reuse detection, thu hồi grant hoặc consent. |

Ví dụ: người dùng đăng nhập vào OP rồi mở ứng dụng CRM và ứng dụng báo cáo. Mỗi RP tạo một local session riêng. Nếu người dùng logout khỏi OP, hai RP chỉ biết sự kiện đó khi chúng nhận được tín hiệu qua cơ chế được hỗ trợ, kiểm tra lại trạng thái OP hoặc phiên local tự hết hạn. Một access token còn hạn cũng không có nghĩa phiên RP phải tiếp tục.

Mục tiêu của session management là giảm khoảng thời gian các phiên không còn hợp lệ vẫn được chấp nhận, đồng thời tránh phụ thuộc vào giả định rằng mọi trình duyệt, provider và ứng dụng đều hỗ trợ cùng một giao thức logout.

## 2. Kiểm tra khả năng hỗ trợ từ provider metadata

Trước khi triển khai, RP nên lấy OpenID Provider Configuration từ issuer đã tin cậy và kiểm tra các metadata liên quan. Một số trường có thể xuất hiện:

| Metadata | Ý nghĩa |
|---|---|
| `end_session_endpoint` | Endpoint dùng cho RP-Initiated Logout. |
| `check_session_iframe` | URL iframe của OP dùng trong OIDC Session Management. |
| `frontchannel_logout_supported` | OP công bố hỗ trợ Front-Channel Logout hay không. |
| `frontchannel_logout_session_supported` | OP có hỗ trợ gửi thông tin session trong Front-Channel Logout hay không. |
| `backchannel_logout_supported` | OP công bố hỗ trợ Back-Channel Logout hay không. |
| `backchannel_logout_session_supported` | OP có hỗ trợ định danh session trong Back-Channel Logout hay không. |

Các trường logout/session là tùy chọn theo đặc tả tương ứng. Trường không xuất hiện không nên được hiểu là `true`; RP phải coi khả năng đó chưa được xác nhận. Cũng cần phân biệt metadata discovery của OP với client registration: RP có thể phải đăng ký `frontchannel_logout_uri`, `frontchannel_logout_session_required`, `backchannel_logout_uri` hoặc `backchannel_logout_session_required` theo yêu cầu của provider.

Metadata chỉ là một phần của kiểm tra. RP còn cần biết:

- Provider có yêu cầu đăng ký URI logout trước không và cách so khớp URI.
- Provider gửi `sid`, `sub` hoặc cả hai trong từng cơ chế.
- Back-channel Logout Token được ký bằng thuật toán nào và lấy khóa từ JWKS nào.
- Provider có hỗ trợ nhiều session của cùng một subject và cách phân biệt chúng.
- Thời hạn idle/absolute của OP session và hành vi khi người dùng đổi mật khẩu, khóa tài khoản hoặc bị quản trị viên logout.
- Các giới hạn trình duyệt, cookie và chính sách mạng có ảnh hưởng đến iframe/callback hay không.

Không suy ra các endpoint hoặc khả năng bằng cách nối chuỗi URL. Chỉ dùng metadata lấy từ issuer tin cậy qua HTTPS và tài liệu cấu hình client của provider.

## 3. OIDC Session Management qua iframe

OIDC Session Management cho phép RP theo dõi thay đổi trạng thái phiên OP thông qua iframe và `postMessage`. Đây là cơ chế tùy chọn, không phải mọi OP đều triển khai.

Luồng khái niệm:

1. Trong authorization response, OP có thể trả `session_state` cùng các tham số OIDC khác.
2. RP tải `check_session_iframe` của OP trong một iframe ẩn.
3. RP định kỳ gửi thông điệp `postMessage` đến iframe OP, gồm `client_id` và `session_state`.
4. Iframe OP kiểm tra trạng thái phiên trong ngữ cảnh OP và phản hồi một trong các trạng thái như `unchanged`, `changed` hoặc `error` theo đặc tả.
5. Nếu trạng thái thay đổi, RP thường khởi tạo lại yêu cầu xác thực thụ động với `prompt=none` để xác định người dùng còn phiên OP hay không.
6. Nếu OP trả kết quả như `login_required` hoặc `interaction_required`, RP kết thúc hoặc yêu cầu xác thực lại local session theo policy.

`session_state` không phải access token, ID token hay session ID mà RP tự giải mã. Nó là giá trị opaque do OP phát hành để RP sử dụng trong cơ chế kiểm tra session. RP không tự phân tích hoặc tạo lại giá trị này.

### An toàn của `postMessage`

Việc trao đổi thông điệp giữa RP và OP iframe cần kiểm tra origin chính xác:

- RP chỉ gửi thông điệp đến origin của OP đã được xác minh, không dùng `*` làm target origin.
- RP chỉ chấp nhận phản hồi từ origin và cửa sổ iframe OP mong đợi.
- Không tin message chỉ vì payload có cấu trúc đúng; kiểm tra `event.origin` và `event.source`.
- Không đưa access token, refresh token hoặc dữ liệu hồ sơ nhạy cảm vào message.
- Không polling quá thường xuyên; tuân thủ giới hạn và hướng dẫn của provider.

### Giới hạn do cookie bên thứ ba

Session Management iframe thường cần OP kiểm tra cookie hoặc trạng thái trình duyệt trong ngữ cảnh iframe. Trình duyệt có thể chặn third-party cookies, phân vùng cookie hoặc áp dụng chính sách chống theo dõi. Khi đó, iframe có thể không nhận ra trạng thái OP session một cách đáng tin cậy, gây `changed` giả, `error` hoặc không phát hiện được logout.

RP không nên coi iframe polling là nguồn duy nhất để bảo đảm logout. Cần kiểm thử trên các trình duyệt mục tiêu và có phương án dự phòng như Back-Channel Logout, session timeout ngắn hơn hoặc reauthentication trước thao tác nhạy cảm.

## 4. Front-Channel Logout

Front-Channel Logout là cơ chế OP thông báo logout đến RP thông qua trình duyệt. Khi người dùng logout tại OP, OP có thể tải `frontchannel_logout_uri` của từng RP trong iframe để RP kết thúc phiên tương ứng.

OP có thể gửi tham số `iss` và `sid` đến URI logout tùy theo khả năng session logout đã đăng ký. `iss` xác định OP phát sự kiện; `sid` định danh session liên quan. Nếu provider không hỗ trợ session identifier trong front channel, RP có thể chỉ nhận thông báo rộng hơn và phải xử lý theo chính sách đã thống nhất.

Ví dụ đăng ký client minh họa:

```json
{
  "client_id": "crm-web",
  "frontchannel_logout_uri": "https://crm.example.com/oidc/frontchannel-logout",
  "frontchannel_logout_session_required": true
}
```

Các tên trường và khả năng thực tế phải được xác nhận với OP. Endpoint front-channel của RP nên kết thúc phiên đúng phạm vi `sid`/subject được gửi, không xóa mọi phiên người dùng nếu provider gửi đủ định danh một session.

### Hạn chế của front channel

Front-Channel Logout phụ thuộc trình duyệt tải iframe đến RP. Cookie của RP có thể bị chặn trong ngữ cảnh third-party, iframe có thể không tải được do mạng, CSP hoặc chính sách trình duyệt, và người dùng có thể đóng trình duyệt giữa chừng. Vì vậy, việc OP phát iframe không bảo đảm RP đã thực sự vô hiệu hóa session phía server.

Không chỉ xóa giao diện hoặc cookie ở trình duyệt. RP cần có endpoint xử lý logout phù hợp và vô hiệu hóa session ID phía server. Nếu cookie không được gửi trong iframe, RP cần đánh giá cơ chế ánh xạ session khác hoặc ưu tiên Back-Channel Logout.

Front-channel endpoint không nên trở thành một endpoint logout công khai có thể bị gọi tùy ý để kết thúc mọi phiên. RP cần kiểm tra issuer, session identifier và ràng buộc request theo đặc tả/provider; giới hạn hành vi theo session được chỉ định và chống logout giả mạo.

## 5. Back-Channel Logout

Back-Channel Logout cho phép OP gửi thông báo logout trực tiếp đến endpoint server-to-server của RP, không cần trình duyệt của người dùng tham gia. Đây thường là lựa chọn đáng tin cậy hơn khi cần thông báo logout ngay cả khi người dùng đã đóng tab hoặc trình duyệt chặn third-party cookies.

RP đăng ký một `backchannel_logout_uri`. Khi OP kết thúc session, OP gửi HTTP POST đến URI này với một `logout_token` là JWT được ký. RP phải xác minh Logout Token theo OIDC Back-Channel Logout, sau đó tìm và vô hiệu hóa các local session tương ứng.

Ví dụ request rút gọn:

```http
POST /oidc/backchannel-logout HTTP/1.1
Host: crm.example.com
Content-Type: application/x-www-form-urlencoded

logout_token=SIGNED_LOGOUT_TOKEN
```

Logout Token chứa event claim cho Back-Channel Logout:

```json
{
  "alg": "RS256",
  "typ": "logout+jwt",
  "kid": "op-signing-key-2026"
}
```

Header cần dùng loại token `logout+jwt`; RP phải kiểm tra token type theo đặc tả, không xử lý Logout Token như access token hoặc ID token.

Payload ví dụ:

```json
{
  "iss": "https://id.example.com",
  "aud": "crm-web-client",
  "iat": 1796396400,
  "jti": "logout-event-unique-id",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  },
  "sid": "op-session-7f91",
  "sub": "user-2481"
}
```

Ví dụ chỉ minh họa cấu trúc; OP có thể gửi `sid`, `sub` hoặc cả hai theo quy tắc đặc tả và cấu hình session logout. RP cần xử lý token như một thông báo bảo mật có chữ ký, không phải một access token.

### Xác minh Logout Token

RP cần kiểm tra ít nhất:

- Chữ ký hợp lệ bằng khóa của issuer tin cậy và thuật toán được cho phép.
- `iss` khớp chính xác OP đã đăng ký.
- `aud` chứa client ID của RP nhận thông báo.
- `iat` hợp lệ theo giới hạn thời gian của RP.
- Có `jti` để nhận diện sự kiện và phát hiện replay.
- `events` chứa đúng URI event Back-Channel Logout với giá trị object rỗng.
- Có ít nhất một trong `sid` hoặc `sub`.
- Không có `nonce` trong Logout Token; nếu có, RP phải từ chối theo đặc tả.

RP nên lưu `jti` đã xử lý trong một khoảng thời gian phù hợp để chống phát lại. Khi nhận token hợp lệ, RP tìm session theo cặp issuer/client và `sid` hoặc theo `sub` trong phạm vi chính sách. Nếu chỉ có `sub`, thông báo có thể áp dụng cho nhiều session của subject tại RP; nếu có `sid`, RP có thể nhắm đến session cụ thể. Cần tránh xóa nhầm session thuộc issuer hoặc client khác.

```mermaid
sequenceDiagram
    participant OP as OpenID Provider
    participant RP as RP Backend
    participant DB as Session Store
    OP->>RP: POST logout_token (Back-Channel)
    RP->>RP: Verify typ, signature, iss, aud, iat, jti, events, sid/sub
    RP->>DB: Find matching local sessions
    DB-->>RP: Session references
    RP->>DB: Revoke matching sessions and record jti
    DB-->>RP: Committed
    RP-->>OP: Success response
```

Sơ đồ mô tả xử lý khái niệm. RP chỉ phản hồi thành công sau khi đã lưu bền vững sự kiện hoặc đưa nó vào hàng đợi đáng tin cậy; nếu không, OP có thể không biết cần retry.

### Xử lý idempotent và độ tin cậy

OP có thể gửi lại thông báo do retry hoặc lỗi mạng. Endpoint nên xử lý idempotent: cùng một logout event đã được xác minh không gây lỗi nếu xử lý lần nữa. Lưu dấu `jti`, ghi audit event và thực hiện vô hiệu hóa session bằng thao tác nguyên tử phù hợp.

Nếu endpoint tạm thời không xử lý được, trả lỗi phù hợp để provider có thể retry theo chính sách của họ. Không trả thành công trước khi sự kiện đã được lưu bền vững hoặc đưa vào hàng đợi đáng tin cậy. Không ghi nguyên Logout Token vào log.

## 6. So sánh ba cơ chế session/logout

| Cơ chế | Kênh | Cần trình duyệt? | Tín hiệu chính | Hạn chế nổi bật |
|---|---|---:|---|---|
| Session Management iframe | Browser `postMessage` giữa RP và OP iframe | Có | `session_state` và trạng thái `changed`/`unchanged` | Third-party cookies, tracking prevention, iframe restrictions. |
| Front-Channel Logout | OP tải RP URI qua iframe | Có | `iss`, `sid` nếu provider hỗ trợ | Cookie RP có thể không được gửi; phụ thuộc browser và mạng. |
| Back-Channel Logout | HTTP server-to-server | Không | Logout Token đã ký, chứa `sid`/`sub` và event claim | Cần endpoint công khai an toàn, xác minh JWT, replay protection và xử lý retry. |

Ba cơ chế có thể bổ sung cho nhau. Một provider có thể hỗ trợ Back-Channel Logout nhưng không hỗ trợ Session Management iframe; một provider khác có thể chỉ hỗ trợ Front-Channel Logout. RP nên ưu tiên cơ chế phù hợp với yêu cầu bảo đảm và năng lực triển khai, không coi một cơ chế là bắt buộc ở mọi môi trường.

## 7. Chính sách phiên và sự kiện quản trị tại OP

Khả năng session management không chỉ là endpoint. RP cần hiểu các sự kiện làm thay đổi trạng thái phiên tại OP:

- Người dùng chủ động logout khỏi OP.
- Phiên OP hết idle timeout hoặc absolute timeout.
- Người dùng đổi mật khẩu hoặc thay đổi yếu tố xác thực.
- Quản trị viên khóa tài khoản, kết thúc tất cả session hoặc thu hồi quyền truy cập.
- OP phát hiện rủi ro, yêu cầu tái xác thực hoặc vô hiệu hóa phiên.
- Consent/grant bị thu hồi, khiến việc cấp token mới không còn được phép.

Không phải provider nào cũng gửi logout event cho mọi sự kiện trên. Ví dụ, đổi mật khẩu có thể chỉ làm các phiên khác bị vô hiệu hóa theo policy riêng; việc thu hồi grant có thể không đồng nghĩa kết thúc OP SSO session. Cần hỏi provider chính xác sự kiện nào kích hoạt Session Management, Front-Channel Logout hoặc Back-Channel Logout.

RP nên có chính sách riêng cho local session: idle timeout, absolute timeout, reauthentication trước thao tác nhạy cảm và cách xử lý khi không nhận được logout event. Không để phiên RP sống vô hạn chỉ vì OP chưa gửi thông báo.

## 8. Áp dụng theo kiến trúc ứng dụng

### Website có backend/BFF

Backend lưu session và ánh xạ OP `sid`/`sub` với local session. Back-Channel Logout thường phù hợp vì OP có thể thông báo trực tiếp đến backend. Khi nhận Logout Token hợp lệ, backend vô hiệu hóa session liên quan và xóa cache phiên. Front-channel có thể được bổ sung để cải thiện trải nghiệm nhưng không nên là nguồn duy nhất.

### SPA

SPA thường dựa vào cookie phiên của BFF hoặc token trong runtime. Nếu dùng Session Management iframe, cần kiểm tra giới hạn third-party cookies và `postMessage` origin. Không đưa refresh token vào iframe hoặc message. Khi nhận thay đổi session, SPA nên hỏi backend/BFF về trạng thái local session thay vì tự kết luận chỉ từ trạng thái giao diện.

### Mobile và desktop native

Ứng dụng native không nên giả định cơ chế iframe trong trình duyệt nhúng hoạt động ổn định. Có thể dùng system browser cho đăng nhập và logout, còn backend nhận Back-Channel Logout để vô hiệu hóa phiên phía server. Ứng dụng cần đồng bộ trạng thái local qua API an toàn hoặc cơ chế push riêng của sản phẩm; push notification không phải một cơ chế OIDC chuẩn và phải được xác thực độc lập.

### API và dịch vụ nền

Resource server cần quyết định cách token bị thu hồi ảnh hưởng request đang hoạt động. Back-Channel Logout có thể cập nhật session state hoặc cache authorization của dịch vụ, nhưng không tự làm mọi access token JWT mất hiệu lực nếu RS chỉ xác minh chữ ký và `exp`. Với yêu cầu thu hồi nhanh, cần kết hợp access token lifetime ngắn, introspection, denylist hoặc policy state.

## 9. Khả năng tương thích và kiểm thử provider

Trước khi phụ thuộc vào một tính năng, hãy xác minh cả metadata và hành vi thực tế trong môi trường thử nghiệm. Một số câu hỏi cần kiểm tra:

| Hạng mục | Cách xác minh |
|---|---|
| Session Management iframe | Metadata có `check_session_iframe` không; iframe có hoạt động trên trình duyệt mục tiêu không? |
| Front-Channel Logout | OP có `frontchannel_logout_supported` không; URI có được đăng ký và OP có gửi `sid` khi được yêu cầu không? |
| Back-Channel Logout | OP có `backchannel_logout_supported` không; Logout Token có đúng event, issuer, audience và session claim không? |
| Session-specific logout | Metadata có báo hỗ trợ session identifier không; thử nhiều session cùng subject để tránh xóa nhầm. |
| Provider session policy | Kiểm tra idle/absolute timeout, logout toàn cục, account disable, password reset và admin session termination. |
| Browser behavior | Thử third-party cookies bị chặn, iframe bị chặn, tab đóng, mạng gián đoạn và nhiều profile trình duyệt. |
| Retry và replay | Gửi lại cùng Logout Token, gửi token hết hạn/sai audience/sai issuer và xác minh RP từ chối đúng cách. |
| Token sau logout | Kiểm tra access token và refresh token còn dùng được bao lâu, resource server phát hiện thu hồi bằng cơ chế nào. |

Không chỉ kiểm thử luồng logout thành công. Cần kiểm tra trường hợp OP không hỗ trợ tính năng, endpoint không khả dụng, event đến trễ, event bị lặp, sai `sid`, subject có nhiều session và người dùng đăng nhập lại ngay sau logout.

## 10. Lỗi thường gặp và checklist triển khai

Các lỗi cần tránh:

- Giả định mọi OP hỗ trợ Session Management, Front-Channel và Back-Channel Logout.
- Coi metadata không có trường hỗ trợ là provider chắc chắn có tính năng.
- Dùng iframe polling làm cơ chế duy nhất dù trình duyệt chặn third-party cookies.
- Không kiểm tra `event.origin`/`event.source` khi dùng `postMessage`.
- Để front-channel endpoint kết thúc mọi session mà không ràng buộc `iss`/`sid`.
- Nhận Logout Token mà không xác minh chữ ký, issuer, audience, event, `iat`, `jti` và `sid`/`sub`.
- Không chống replay hoặc không xử lý thông báo lặp idempotently.
- Nhầm logout session OP với thu hồi access token/refresh token.
- Không có local session timeout dự phòng khi provider không gửi logout event.
- Tin push notification hoặc callback không xác thực như một sự kiện logout OIDC.

Checklist trước khi triển khai:

1. Lấy metadata từ issuer đã tin cậy; xác định rõ endpoint và cơ chế session/logout được provider hỗ trợ.
2. Xác nhận client registration cho front-channel/back-channel URI và yêu cầu session identifier.
3. Duy trì local session policy độc lập với OP session và token lifetime.
4. Nếu dùng Session Management iframe, kiểm tra origin, `postMessage`, polling interval và tác động third-party cookie.
5. Nếu dùng Front-Channel Logout, kiểm tra `iss`/`sid`, cookie trong iframe và khả năng endpoint bị gọi giả mạo.
6. Nếu dùng Back-Channel Logout, xác minh Logout Token đầy đủ, kiểm tra event claim, `sid`/`sub`, `jti` và chống replay.
7. Xử lý thông báo lặp idempotently, ghi audit và lưu sự kiện bền vững trước khi báo thành công.
8. Có timeout và reauthentication dự phòng khi OP không hỗ trợ hoặc không gửi logout event.
9. Phân biệt kết thúc local session, OP SSO session, refresh grant và access token.
10. Kiểm thử nhiều session, nhiều RP, nhiều trình duyệt, cookie bị chặn, event đến trễ và token còn hiệu lực sau logout.

Khả năng quản lý phiên của provider phải được xác minh theo metadata, client registration và thử nghiệm thực tế. Session Management iframe giúp RP phát hiện thay đổi qua trình duyệt; Front-Channel Logout gửi tín hiệu qua iframe; Back-Channel Logout gửi Logout Token trực tiếp đến backend. Khi RP hiểu đúng giới hạn của từng kênh, xác minh thông báo và duy trì local session policy độc lập, hệ thống có thể xử lý logout nhất quán hơn ngay cả khi provider hoặc trình duyệt chỉ hỗ trợ một phần các cơ chế OIDC.
