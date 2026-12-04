# Vì sao logout không mặc nhiên thu hồi mọi access token

Người dùng thường hiểu logout là “kết thúc quyền truy cập”. Trong OAuth 2.0 và OpenID Connect (OIDC), logout có thể kết thúc nhiều trạng thái khác nhau: phiên tại ứng dụng (Relying Party - RP), phiên SSO tại OpenID Provider (OP), phiên trên browser/device, grant đã cấp cho client, refresh token và access token đã phát hành. Các trạng thái này có liên quan nhưng không phải một đối tượng duy nhất. Vì vậy, việc người dùng bấm Logout ở một ứng dụng không tự động khiến mọi access token đã cấp cho mọi API lập tức mất hiệu lực.

Nguyên nhân quan trọng là access token có thể được xác minh độc lập tại Resource Server (RS). Với JWT access token, RS thường kiểm tra chữ ký, issuer, audience và thời hạn mà không cần hỏi Authorization Server (AS) ở mỗi request. Khi token đã được phát hành, logout ở RP hoặc OP không thể tự thay đổi nội dung token đang nằm ở client hay làm mọi RS biết ngay rằng token đó đã bị thu hồi. Muốn thu hồi có hiệu lực nhanh, hệ thống cần cơ chế kiểm tra trạng thái, denylist, introspection, sự kiện thu hồi được phân phối hoặc thời hạn access token ngắn phù hợp.

Bài học thuộc phạm vi OAuth 2.0/OIDC tổng quát cho web, SPA, native app, API và dịch vụ; không phụ thuộc Java, Spring hoặc Spring Security. Mục tiêu là phân biệt đúng các lớp logout, hiểu giới hạn của token revocation và thiết kế hành vi thu hồi có thể kiểm chứng.

## 1. Logout có nhiều lớp trạng thái

Trong hệ thống có RP, OP, AS và nhiều RS, một lần đăng nhập có thể tạo ra nhiều trạng thái độc lập:

| Lớp trạng thái | Thành phần quản lý | Logout có thể làm gì? | Điều không nên giả định |
| --- | --- | --- | --- |
| Phiên cục bộ của RP | Ứng dụng web/backend | Xóa hoặc vô hiệu hóa session cookie và server-side session của ứng dụng. | Không tự động kết thúc phiên SSO tại OP. |
| Phiên SSO tại OP | Identity Provider/OpenID Provider | Kết thúc phiên đăng nhập của người dùng tại OP theo khả năng hỗ trợ. | Không tự động xóa mọi session của mọi RP nếu không có cơ chế phối hợp. |
| Phiên browser/device khác | Browser hoặc ứng dụng khác | Có thể nhận tín hiệu logout nếu triển khai front-channel/back-channel hoặc đồng bộ riêng. | Không phải mọi tab, thiết bị hay ứng dụng đều tự biết phiên đã kết thúc. |
| Grant/consent của client | AS/OP | Thu hồi quyền đã cấp hoặc grant liên quan theo chính sách. | Thu hồi grant không nhất thiết vô hiệu access token JWT đã phát hành tại mọi RS ngay lập tức. |
| Refresh token/token family | AS | Từ chối các lần refresh tiếp theo và có thể thu hồi token family liên quan. | Không tự xóa token đã sao chép và không bảo đảm mọi access token đã phát hành bị chặn tức thời. |
| Access token | AS và RS | Có thể bị thu hồi, introspect hoặc chặn qua trạng thái tập trung/phân phối. | RS xác minh JWT offline có thể tiếp tục chấp nhận token đến khi hết hạn nếu không kiểm tra trạng thái. |
| Phiên nghiệp vụ tại API | Ứng dụng/API | Hủy tác vụ, session hoặc quyền nghiệp vụ theo chính sách riêng. | Không nhất thiết trùng với phiên OAuth/OIDC. |

### 1.1. RP session

RP session là trạng thái đăng nhập của người dùng tại ứng dụng đang sử dụng. Ví dụ, người dùng đăng nhập cổng nhân sự bằng OIDC; cổng nhân sự tạo cookie phiên riêng. Khi người dùng chọn Logout, RP có thể xóa cookie, vô hiệu hóa server-side session và dừng các tác vụ gắn với phiên.

Đây là bước ứng dụng cần thực hiện dù có gửi yêu cầu logout đến OP hay không. Nếu chỉ chuyển hướng đến OP mà vẫn giữ session cookie và server-side session ở RP, người dùng có thể quay lại ứng dụng và vẫn được xem là đã đăng nhập.

### 1.2. OP/SSO session

OP session là phiên đăng nhập SSO tại nhà cung cấp danh tính. Khi RP yêu cầu RP-Initiated Logout, OP có thể kết thúc phiên SSO và điều hướng người dùng về một địa chỉ đã đăng ký. Điều này ảnh hưởng đến việc OP có tiếp tục tự động xác thực người dùng cho lần đăng nhập tiếp theo hay không.

Kết thúc OP session không đồng nghĩa với việc mọi RP đã nhận được thông báo, mọi cookie cục bộ đã bị xóa hoặc mọi access token đã bị vô hiệu hóa. Các RP khác có thể vẫn giữ session cục bộ cho đến khi chúng tự hết hạn hoặc nhận được logout signal theo cơ chế được triển khai.

### 1.3. Grant và token

Grant thể hiện quyền mà AS đã cấp cho client. Refresh token cho phép client xin access token mới trong phạm vi grant. Access token được RS chấp nhận để truy cập API. Một hệ thống có thể thu hồi grant hoặc refresh token mà không có cơ chế tức thời để mọi RS biết access token đã phát hành cần bị từ chối.

Do đó, giao diện logout và tài liệu vận hành cần nói rõ logout kết thúc những trạng thái nào. Không nên hứa “đăng xuất khỏi mọi thiết bị và thu hồi tất cả token ngay lập tức” nếu hệ thống chưa có cơ chế bảo đảm điều đó.

## 2. Vì sao access token có thể còn hiệu lực sau logout?

Access token được phát hành để RS sử dụng. Sau khi cấp token, AS và RS có thể vận hành tách biệt. Có hai mô hình xác minh phổ biến:

- JWT access token: RS xác minh chữ ký và claim cục bộ bằng khóa công khai đã tin cậy, thường lấy từ JWKS.
- Opaque access token: RS gọi token introspection hoặc cơ chế trạng thái tương đương để hỏi AS token còn active không.

Hai mô hình có hành vi thu hồi khác nhau.

### 2.1. JWT access token được xác minh offline

Một JWT có thể chứa issuer, audience, scope, subject và thời hạn. Khi RS đã có khóa công khai phù hợp, RS có thể xác minh chữ ký và các claim mà không gọi AS ở mỗi request.

Ví dụ timeline:

~~~text
10:00  AS phát hành JWT access token, exp = 10:30
10:05  Người dùng bấm Logout tại RP
10:05  RP xóa cookie phiên và kết thúc session cục bộ
10:06  Client hoặc RP yêu cầu thu hồi refresh token
10:07  Attacker vẫn giữ bản sao access token đã lấy trước đó
10:08  RS xác minh chữ ký, iss, aud, exp bằng dữ liệu cục bộ
10:08  Nếu RS không kiểm tra trạng thái/revocation, token vẫn có thể được chấp nhận
10:30  Token hết hạn theo exp; RS từ chối sau thời điểm này
~~~

Chữ ký JWT chứng minh token được ký bởi issuer có khóa tương ứng và nội dung chưa bị sửa đổi. Chữ ký không cho RS biết rằng một sự kiện logout vừa xảy ra ở một RP khác. Nếu RS không kiểm tra trạng thái token/grant, JWT hợp lệ về mật mã vẫn có thể được chấp nhận đến khi hết hạn.

### 2.2. Opaque access token và introspection

Với opaque token, RS thường gọi introspection endpoint của AS. AS có thể trả về trạng thái active/inactive và thông tin liên quan. Nếu AS đã thu hồi token và introspection phản ánh trạng thái mới, RS có thể từ chối token trước khi thời hạn ban đầu kết thúc.

Tuy nhiên, hiệu lực thu hồi vẫn phụ thuộc:

- RS có introspect ở mỗi request hay cache kết quả.
- Cache có TTL bao lâu và có cơ chế invalidation không.
- AS cập nhật trạng thái thu hồi nhanh đến mức nào.
- RS có thể kết nối AS hay không và xử lý lỗi kết nối theo chính sách nào.
- Các gateway/service khác có dùng cùng cơ chế hay không.

Nếu RS cache introspection response trong 5 phút, token vừa bị revoke có thể vẫn được chấp nhận trong thời gian cache còn hiệu lực. Vì vậy, opaque token không tự bảo đảm revocation tức thì; nó chỉ tạo điều kiện để kiểm tra trạng thái tập trung.

### 2.3. Logout không phải một thông điệp broadcast mặc định

Việc xóa cookie tại một domain không khiến browser tự xóa cookie của domain khác. Việc RP kết thúc session không tự gửi sự kiện đến tất cả API. OAuth/OIDC có các cơ chế revocation và logout riêng, nhưng hệ thống phải triển khai, cấu hình và kết nối chúng. Không có một thao tác logout duy nhất mặc định điều khiển mọi trạng thái trong toàn bộ hệ sinh thái.

## 3. Phân biệt logout và token revocation

Logout là hành động kết thúc phiên tương tác hoặc phiên ứng dụng. Token revocation là hành động yêu cầu AS vô hiệu hóa token hoặc quyền liên quan. Một sản phẩm có thể thực hiện cả hai khi người dùng bấm Logout, nhưng đó là quyết định kiến trúc và policy.

| Hành động | Đối tượng chính | Kết quả mong đợi |
| --- | --- | --- |
| RP local logout | RP session | Cookie/session của ứng dụng không còn dùng được. |
| RP-Initiated Logout | OP session và tương tác RP/OP | OP xử lý yêu cầu kết thúc phiên SSO theo OIDC. |
| Front-Channel Logout | Session của RP trong browser | OP điều hướng/tải logout URI của các RP qua browser nếu hỗ trợ. |
| Back-Channel Logout | Session của RP ở backend | OP gửi Logout Token đến RP backend để RP kết thúc các session liên quan. |
| OAuth token revocation | Access token hoặc refresh token được gửi đến revocation endpoint | AS vô hiệu token theo khả năng và chính sách đã triển khai. |
| Grant/consent revocation | Quyền đã cấp cho client | AS ngăn việc tiếp tục dùng grant/refresh token theo policy. |
| Device/session management | Phiên hoặc thiết bị cụ thể | Người dùng/quản trị viên kết thúc phiên được chọn. |

### 3.1. RP-Initiated Logout

OIDC RP-Initiated Logout cho phép RP điều hướng user agent đến logout endpoint của OP, thường được công bố qua metadata. Request có thể chứa các tham số như:

- `id_token_hint`: ID token đã được phát hành trước đó, giúp OP xác định phiên/ngữ cảnh liên quan.
- `post_logout_redirect_uri`: URI RP muốn browser quay về sau logout; URI phải được đăng ký/kiểm tra theo quy tắc của OP.
- `state`: giá trị RP dùng để liên kết response/redirect với yêu cầu logout đã khởi tạo.

Việc hỗ trợ và yêu cầu tham số phụ thuộc OIDC RP-Initiated Logout profile và OP. RP vẫn phải tự kết thúc session cục bộ, không chờ OP làm thay. `id_token_hint` không phải access token và không phải lệnh revoke mọi token của người dùng.

### 3.2. Front-Channel Logout

Front-Channel Logout dùng browser làm kênh thông báo đến các RP. OP có thể tải front-channel logout URI của RP trong ngữ cảnh browser để RP xóa session tương ứng.

Giới hạn:

- Browser privacy controls, third-party cookie blocking và iframe restrictions có thể làm thông báo không đến nơi.
- Việc chạy logout trong browser không bảo đảm mọi thiết bị hoặc session backend đều được cập nhật.
- RP phải xác định session liên quan và xóa trạng thái an toàn.
- Không được xem front-channel logout là bằng chứng rằng access token tại mọi RS đã bị thu hồi.

### 3.3. Back-Channel Logout

Back-Channel Logout cho phép OP gửi Logout Token trực tiếp đến back-channel logout endpoint của RP. RP xác minh Logout Token theo OIDC Back-Channel Logout, sau đó tìm và kết thúc các session tương ứng, thường dựa trên `sid` và/hoặc `sub` cùng issuer.

Ưu điểm là không phụ thuộc browser đang mở hay third-party cookie. Tuy nhiên:

- RP phải xác minh chữ ký, issuer, audience, thời hạn và các claim logout bắt buộc.
- RP cần xử lý `jti` để chống xử lý lặp và `events` theo đặc tả.
- Session store phải có chỉ mục để tìm session theo subject/session identifier.
- Logout Token chỉ là tín hiệu kết thúc session OIDC liên quan; nó không tự thay thế OAuth token revocation hoặc cơ chế RS kiểm tra access token.

## 4. OAuth 2.0 Token Revocation Endpoint

RFC 7009 định nghĩa token revocation endpoint. Client gửi token cần thu hồi và loại token gợi ý; AS xử lý yêu cầu theo chính sách và trả kết quả. Client phải xác thực tại endpoint nếu loại client/phương thức đăng ký yêu cầu.

Ví dụ request minh họa:

~~~http
POST /revoke HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_AUTHENTICATION

token=REFRESH_TOKEN_VALUE&token_type_hint=refresh_token
~~~

Với public client, cách xác định client có thể khác; không nhúng client secret dùng chung vào browser/mobile app. Endpoint, client authentication method và tham số phải theo metadata/tài liệu AS.

### 4.1. Revocation response không chứng minh mọi RS đã dừng chấp nhận token

RFC 7009 dùng response thành công cho yêu cầu revocation và được thiết kế để client không cần phân biệt token đã không còn hợp lệ với token vừa được thu hồi. Client không nên dựa vào response để suy luận rằng mọi cache, gateway và RS trên toàn hệ thống đã cập nhật trạng thái ngay lập tức.

Cần xác định rõ:

- AS hỗ trợ revoke refresh token, access token hay cả hai.
- Revoke refresh token có thu hồi các token liên quan/token family hay không.
- Grant/consent có bị thu hồi cùng không.
- Access token tự chứa đã phát hành được xử lý ra sao.
- Thời gian trạng thái revoke lan tới introspection cache và RS.
- Những RS nào xác minh offline và không nhận sự kiện thu hồi.

### 4.2. Revocation và token family

Một refresh token có thể thuộc token family được rotation qua nhiều lần refresh. Khi revoke một refresh token, AS có thể thu hồi token hiện tại, các refresh token cùng family hoặc grant liên quan. Semantics cụ thể phụ thuộc AS. Không tự giả định revoke một token luôn kết thúc mọi phiên của người dùng trên mọi client.

Nếu muốn “logout thiết bị này”, cần xác định token family/grant gắn với thiết bị đó. Nếu muốn “logout tất cả thiết bị”, cần một thao tác quản trị phạm vi tài khoản/consent/grant có chủ đích và có khả năng tìm tất cả session/token family liên quan.

## 5. Cơ chế giúp RS nhận biết access token đã bị thu hồi

Không có một cơ chế duy nhất phù hợp mọi kiến trúc. Các lựa chọn thường được kết hợp:

| Cơ chế | Cách hoạt động | Độ trễ thu hồi | Đánh đổi |
| --- | --- | --- | --- |
| Access token lifetime ngắn | Chờ token hết hạn trong thời gian ngắn. | Tối đa gần bằng thời gian còn lại của token. | Tăng tần suất cấp token; không chặn ngay. |
| Introspection | RS hỏi AS token còn active không. | Theo thời điểm truy vấn và cache. | Phụ thuộc AS/network, tăng latency. |
| Denylist/token status store | RS tra cứu token ID/JTI hoặc reference bị revoke. | Theo độ trễ cập nhật store. | Cần lưu trữ, đồng bộ và dọn dữ liệu. |
| Event-driven revocation | AS phát sự kiện revoke đến gateway/RS. | Theo độ trễ message delivery và xử lý. | Cần xử lý retry, ordering, duplicate và mất kết nối. |
| Centralized gateway enforcement | Gateway kiểm tra trạng thái trước khi chuyển request. | Theo cache/state của gateway. | Không bảo vệ đường truy cập bỏ qua gateway; vẫn cần service policy. |
| Sender-constrained token | DPoP/mTLS ràng buộc token với khóa client. | Không phải revoke; giảm khả năng token bị dùng từ nơi khác. | Cần quản lý khóa/proof và không giải quyết mọi trường hợp compromise. |

### 5.1. Access token lifetime ngắn

Token có thời hạn ngắn giới hạn cửa sổ mà token bị lộ có thể được sử dụng nếu không có cơ chế kiểm tra trạng thái. Đây là biện pháp đơn giản, có thể hoạt động với JWT xác minh offline.

Thời hạn ngắn không phải revocation. Nếu token còn hiệu lực 10 phút, attacker có thể tiếp tục dùng nó trong thời gian đó trừ khi RS có thêm trạng thái kiểm tra. Cần cân bằng giữa mức rủi ro, tải cấp token, độ trễ và trải nghiệm người dùng.

### 5.2. Introspection theo RFC 7662

Token introspection cho phép RS hỏi AS về trạng thái token. RS có thể nhận `active: false` sau khi AS thu hồi token hoặc khi token hết hạn/không được chấp nhận.

Ví dụ phản hồi khái niệm:

~~~json
{
  "active": true,
  "iss": "https://identity.example.com",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1796400000,
  "client_id": "orders-portal"
}
~~~

Khi token bị revoke, AS có thể trả `active: false` trong lần introspection tiếp theo. Tuy nhiên, nếu RS cache kết quả `active: true`, token vẫn có thể được chấp nhận đến khi cache hết hạn hoặc bị invalidation.

Introspection endpoint cần được bảo vệ: RS phải xác thực, chỉ được introspect token cần thiết, truyền qua TLS, giới hạn tốc độ và không ghi token thô vào log. Client cuối không nên được cấp quyền gọi endpoint này thay RS.

### 5.3. Denylist hoặc trạng thái token

Với JWT access token, AS/RS có thể dùng `jti` hoặc token reference để tra cứu denylist. Khi revoke, AS ghi nhận identifier; RS kiểm tra denylist trước khi chấp nhận token.

Điểm cần thiết kế:

- `jti` phải duy nhất trong phạm vi issuer phù hợp và không được dùng làm credential.
- Denylist entry phải tồn tại ít nhất đến khi token hết hạn.
- Phải xác định cách phân phối trạng thái đến mọi RS/region.
- Nếu cache denylist, TTL phải phù hợp mục tiêu thu hồi.
- Không ghi raw token; dùng identifier/reference an toàn.
- Xử lý fail-open hay fail-closed khi status store không khả dụng theo mức rủi ro.

### 5.4. Event-driven revocation

AS có thể phát sự kiện khi token, grant, refresh family hoặc user session bị thu hồi. Gateway/RS nhận sự kiện và cập nhật trạng thái cục bộ.

Đây là cơ chế do kiến trúc triển khai, không phải mọi OAuth deployment tự động có. Cần bảo đảm:

- Xác thực nguồn phát sự kiện và bảo vệ kênh truyền.
- Sự kiện có ID, thời điểm, issuer và loại đối tượng bị thu hồi.
- Consumer xử lý idempotent để sự kiện lặp không gây lỗi.
- Có retry, dead-letter và giám sát consumer lag.
- Có cơ chế đồng bộ lại trạng thái sau khi consumer offline.
- Có thứ tự hoặc version để sự kiện cũ không ghi đè trạng thái mới.

Nếu một RS không nhận được event, nó có thể tiếp tục chấp nhận token cho đến khi có cơ chế khác phát hiện. Vì vậy, event delivery cần SLA và kiểm thử mất kết nối.

## 6. Vì sao thu hồi refresh token không đồng nghĩa thu hồi access token?

Refresh token và access token có mục đích, nơi sử dụng và vòng đời khác nhau:

- Refresh token được gửi đến token endpoint để xin access token mới.
- Access token được gửi đến RS để truy cập API.
- Revoke refresh token ngăn các lần refresh tiếp theo nếu AS đã cập nhật trạng thái.
- Access token đã phát hành có thể đã được sao chép sang client, gateway hoặc cache và có thể được RS xác minh độc lập.

Ví dụ:

1. Client có refresh token RT-1 và access token AT-1.
2. Người dùng logout; RP thu hồi RT-1.
3. AS không cấp access token mới từ RT-1 nữa.
4. AT-1 vẫn còn thời hạn và RS xác minh JWT offline.
5. Nếu RS không introspect hoặc kiểm tra trạng thái, AT-1 có thể tiếp tục được chấp nhận đến `exp`.

Điều này không có nghĩa revocation vô ích. Thu hồi refresh token ngăn attacker tiếp tục tạo token mới. Để chặn access token đã phát hành, cần kết hợp cơ chế kiểm tra trạng thái hoặc thời hạn ngắn.

## 7. Logout theo từng kiến trúc client

### 7.1. Web application dùng BFF

Với BFF, browser thường chỉ giữ cookie session opaque; access/refresh token nằm phía backend.

Logout nên:

1. Xác thực request logout và bảo vệ CSRF theo thiết kế cookie session.
2. Vô hiệu hóa server-side session ngay tại BFF.
3. Gửi Set-Cookie để xóa cookie đúng name/path/domain và thuộc tính.
4. Thu hồi refresh token/grant nếu policy yêu cầu.
5. Gọi RP-Initiated Logout nếu người dùng muốn kết thúc OP SSO session.
6. Ghi nhận kết quả và trạng thái revocation; không tuyên bố mọi access token đã bị vô hiệu nếu RS chưa xác minh.

Vì backend kiểm soát session, BFF có thể từ chối request mới ngay cả khi access token downstream vẫn còn hạn. Tuy nhiên, nếu token đã bị lộ và được dùng trực tiếp ở một RS khác, BFF local logout không đủ để chặn nó.

### 7.2. SPA giữ access token trong browser

SPA cần:

- Xóa access token, ID token và refresh state khỏi memory/storage.
- Dừng timer refresh, request nền và worker liên quan.
- Gọi revocation endpoint cho refresh token nếu được hỗ trợ và policy yêu cầu.
- Điều phối logout cho các tab khác bằng tín hiệu không chứa credential.
- Chuyển hướng đến OP logout nếu cần kết thúc SSO.

Xóa token khỏi storage chỉ xóa bản sao của ứng dụng hiện tại. Nếu token đã bị XSS hoặc malware sao chép, bản sao đó vẫn tồn tại. Vì vậy, cần revocation, access token lifetime ngắn và RS status check theo mức rủi ro.

### 7.3. Native app và thiết bị

Native app cần xóa token khỏi secure storage, dừng tác vụ nền và gọi revocation khi có thể. Nếu người dùng chọn “đăng xuất thiết bị này”, AS cần có cách gắn token family/session với thiết bị để thu hồi đúng phạm vi. Nếu thiết bị bị mất, người dùng nên có trang quản lý thiết bị trên một thiết bị tin cậy khác để kết thúc session và revoke grant liên quan.

Không thể giả định app sẽ gọi được revocation endpoint khi bị gỡ cài đặt, thiết bị mất mạng hoặc bị xóa dữ liệu. Vì vậy, server-side expiry, inactivity timeout và khả năng quản lý session từ xa vẫn quan trọng.

### 7.4. Workload/service-to-service

Workload thường không có phiên browser. “Logout” có thể có nghĩa dừng process, xóa credential khỏi runtime hoặc kết thúc job; các thao tác đó không tự thu hồi client credential, grant hoặc access token đã phát hành.

Khi workload bị decommission hoặc credential bị lộ:

- Disable client hoặc thu hồi credential theo quy trình AS.
- Revoke refresh token/grant nếu workload có dùng refresh token.
- Thu hồi hoặc chặn access token đã phát hành theo khả năng hệ thống.
- Cập nhật policy ở RS/gateway và allowlist workload.
- Rotation key/certificate/secret theo quy trình có kiểm soát.
- Kiểm tra audit để xác định request sau thời điểm incident.

## 8. Front-channel và back-channel logout không thay thế revocation

OIDC logout protocols tập trung vào kết thúc session tại OP/RP. Chúng không tự định nghĩa rằng mọi access token OAuth phải bị thu hồi và mọi RS phải từ chối ngay.

| Cơ chế | Có thể kết thúc RP session? | Có thể yêu cầu OP kết thúc SSO session? | Tự bảo đảm access token bị chặn ở mọi RS? |
| --- | --- | --- | --- |
| RP local logout | Có | Không nhất thiết | Không |
| RP-Initiated Logout | RP tự xử lý local session; OP xử lý yêu cầu logout | Có, theo OP support | Không |
| Front-Channel Logout | Có thể thông báo RP qua browser | Là cơ chế OP điều phối logout | Không |
| Back-Channel Logout | Có, qua server-to-server Logout Token | Là cơ chế OP thông báo RP | Không |
| OAuth token revocation | Không tự xóa RP session | Không tự kết thúc browser SSO session | Chỉ khi RS có cách nhận biết trạng thái revoke |

RP cần triển khai cả logout session lẫn token lifecycle phù hợp. Đừng dùng Front-Channel/Back-Channel Logout thay cho RFC 7009 nếu mục tiêu là revoke token; cũng đừng dùng token revocation thay cho việc xóa RP session và cookie.

## 9. Logout một thiết bị và logout tất cả thiết bị

Hai thao tác có phạm vi khác nhau:

- **Logout thiết bị này:** kết thúc RP session/device session và token family liên quan đến thiết bị hiện tại.
- **Logout tất cả thiết bị:** kết thúc mọi session/device session của người dùng, revoke grant/token family theo policy và cập nhật trạng thái tại các RS.

Để thực hiện chính xác, AS/RP cần có inventory hoặc mapping giữa user, client, device, session ID, grant và token family. Không phải mọi provider đều cung cấp danh sách thiết bị hoặc endpoint revoke-all theo chuẩn chung; có thể cần API quản trị riêng.

### 9.1. Token family theo thiết bị

Nếu mỗi thiết bị có token family riêng, revoke family của laptop có thể giữ phiên điện thoại hoạt động. Nếu AS dùng một grant/family chung cho nhiều thiết bị, revoke có thể ảnh hưởng rộng hơn. Cần xác minh semantics của provider và thử nghiệm trên môi trường staging.

### 9.2. Quản lý session tập trung

Trang quản lý thiết bị nên hiển thị tối thiểu tên thiết bị/ứng dụng, thời điểm hoạt động gần nhất và hành động thu hồi. Tránh hiển thị raw token, session cookie hoặc identifier có thể dùng trực tiếp để chiếm phiên. Hành động revoke cần có xác nhận phù hợp và audit.

## 10. Độ trễ thu hồi và propagation

Mục tiêu “revoke ngay lập tức” cần được định nghĩa bằng thời gian tối đa một token đã thu hồi còn có thể được chấp nhận. Ví dụ:

| Thành phần | Cách kiểm tra trạng thái | Độ trễ có thể xuất hiện |
| --- | --- | --- |
| AS token endpoint | Kiểm tra refresh token/grant khi refresh | Trạng thái cập nhật sau khi transaction revoke commit. |
| Introspection service | Trả active/inactive | Cache, replication hoặc consistency delay. |
| API gateway | Cache token/JWT validation hoặc status | Cache TTL, event consumer lag. |
| RS service A | Xác minh JWT offline | Có thể đến exp nếu không có denylist/status check. |
| RS service B | Introspection mỗi request | Phụ thuộc latency và cache của service. |
| RS service C | Event-driven denylist | Phụ thuộc event delivery/consumer availability. |

### 10.1. Xác định revocation SLA

Một yêu cầu vận hành cần nêu rõ:

- Loại token cần thu hồi: refresh, access, family hay grant.
- Phạm vi: một thiết bị, một client, một người dùng hay toàn tổ chức.
- Các RS/gateway cần nhận trạng thái.
- Thời gian tối đa để mọi RS từ chối token.
- Hành vi khi AS, message bus hoặc status store không khả dụng.
- Cách xác minh trạng thái sau khi revoke.

Không thể tuyên bố revocation tức thì nếu không đo propagation trên mọi đường truy cập có thể sử dụng.

### 10.2. Fail-open và fail-closed

Nếu RS không thể kiểm tra trạng thái token, quyết định phụ thuộc rủi ro:

- Fail-closed: từ chối request khi không thể xác minh trạng thái; tăng bảo mật nhưng giảm availability.
- Fail-open: tạm chấp nhận token dựa trên chữ ký/thời hạn; tăng availability nhưng có thể chấp nhận token đã revoke trong thời gian dependency lỗi.

Không có lựa chọn mặc định đúng cho mọi API. Với giao dịch tài chính hoặc dữ liệu rất nhạy cảm, fail-closed có thể phù hợp hơn. Với một số API ít rủi ro, có thể chấp nhận TTL ngắn hoặc fallback có giới hạn. Quyết định cần được ghi thành policy và kiểm thử.

## 11. Vai trò của key rotation và JWKS

Một hiểu lầm thường gặp là xoay signing key sẽ thu hồi mọi JWT access token đã phát hành. Thực tế:

- RS có thể cache JWKS và vẫn giữ khóa cũ trong cache.
- Issuer có thể tiếp tục công bố khóa cũ trong giai đoạn overlap để token cũ được xác minh.
- Xóa một khóa khỏi JWKS có thể khiến mọi token ký bằng khóa đó bị từ chối sau khi cache cập nhật, không chỉ token của một người dùng.
- Key rotation ảnh hưởng diện rộng và có thể gây outage nếu thực hiện không đúng.
- Một RS có thể không tải JWKS mới ngay lập tức hoặc có cache/refresh policy riêng.

Key rotation là biện pháp quản lý khóa và ứng phó khi khóa ký bị compromise, không phải cơ chế logout người dùng thông thường. Không nên xoay toàn bộ signing key chỉ để kết thúc một phiên người dùng. Dùng token revocation/session state hoặc token lifetime phù hợp cho mục tiêu đó.

## 12. Audit và quan sát logout/revocation

Hệ thống nên ghi nhận các sự kiện cần thiết để xác minh logout thực sự đã tác động đến những lớp nào:

- RP local session terminated.
- OP logout request initiated/completed hoặc lỗi theo provider.
- Front-channel/back-channel logout nhận được và xác minh thành công/thất bại.
- Refresh token/grant revocation requested/result.
- Token family/session/device bị revoke.
- Introspection trả inactive.
- RS/gateway cập nhật denylist hoặc xử lý revocation event.
- Request bị từ chối do token revoked/expired.

Audit nên chứa issuer, client ID, subject reference, session/family reference, event ID, thời điểm, correlation ID và kết quả. Không ghi raw access token, refresh token, ID token, session cookie hoặc Logout Token vào log thông thường.

### 12.1. Metric nên theo dõi

| Metric | Ý nghĩa |
| --- | --- |
| Logout request success/failure | Đo việc kết thúc phiên ở RP/OP. |
| Revocation request success/failure | Theo dõi yêu cầu revoke tại AS. |
| Time to inactive at introspection | Đo thời gian từ revoke đến khi introspection báo inactive. |
| Revocation event delivery lag | Đo độ trễ phân phối event đến gateway/RS. |
| Rejected revoked-token count | Số request bị chặn do trạng thái revoke. |
| Active sessions per user/client/device | Hỗ trợ kiểm soát phiên và phát hiện bất thường. |
| Logout propagation coverage | Tỷ lệ RS/gateway đã nhận trạng thái mới. |

Không suy luận thành công toàn hệ thống chỉ từ việc RP nhận HTTP success tại logout endpoint. Cần đo trạng thái ở các lớp đích.

## 13. Ví dụ end-to-end: logout khỏi cổng mua hàng

Một browser app dùng OIDC đăng nhập tại OP. RP tạo session cookie riêng; backend giữ refresh token. API đơn hàng chấp nhận JWT access token trong 10 phút và xác minh offline.

Khi người dùng bấm Logout:

1. RP vô hiệu hóa session server-side và xóa cookie.
2. RP gửi revocation request cho refresh token theo chính sách.
3. RP điều hướng đến OP logout endpoint để kết thúc SSO session nếu người dùng chọn.
4. OP xử lý logout; các RP khác có thể nhận Back-Channel Logout nếu đã đăng ký.
5. API đơn hàng vẫn có thể chấp nhận JWT access token cũ đến exp nếu không introspect/kiểm tra denylist.
6. Nếu yêu cầu bảo mật cần chặn ngay, AS/RS phải có cơ chế state check hoặc event/denylist được xác nhận đã lan truyền.

Ví dụ này cho thấy logout có thể đã hoàn tất ở RP nhưng access token cũ vẫn được chấp nhận ở RS. Đây là hành vi có thể dự đoán từ kiến trúc xác minh offline, không nhất thiết là lỗi triển khai. Lỗi xảy ra khi sản phẩm hứa thu hồi tức thì nhưng không có cơ chế thực hiện và kiểm chứng cam kết đó.

## 14. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi RP logout là revoke mọi token | Access token đã phát hành vẫn có thể được RS chấp nhận. | Tách local session logout, OP logout, grant và token revocation. |
| Chỉ xóa cookie phía browser | Server-side session có thể còn hoạt động hoặc cookie bị đánh cắp vẫn dùng được. | Vô hiệu hóa session phía server và xóa cookie. |
| Chỉ logout OP, không xóa RP session | Ứng dụng có thể vẫn xem người dùng đã đăng nhập. | Kết thúc RP session độc lập. |
| Revoke refresh token nhưng không kiểm tra access token | JWT access token cũ có thể còn hiệu lực đến exp. | Dùng introspection, denylist/event hoặc TTL ngắn theo yêu cầu. |
| Giả định Front-Channel Logout luôn đến mọi RP | Browser privacy controls có thể chặn thông báo. | Dùng Back-Channel Logout khi cần độ tin cậy server-to-server và có kiểm tra kết quả. |
| Coi Back-Channel Logout là token revocation | RS có thể tiếp tục chấp nhận access token. | Kết hợp logout session với OAuth revocation/status check. |
| Coi RFC 7009 response là bằng chứng toàn hệ thống đã cập nhật | Cache và RS offline có thể chưa nhận trạng thái. | Đo propagation và kiểm thử tại các RS. |
| Dùng key rotation để logout một người dùng | Gây ảnh hưởng rộng, có thể tạo outage. | Revoke grant/token family hoặc session state cụ thể. |
| Không phân biệt revoke một thiết bị và revoke tất cả | Thu hồi quá rộng hoặc để sót session. | Quản lý mapping user-client-device-session-family. |
| Cache introspection quá lâu | Token đã revoke vẫn được chấp nhận trong cache window. | TTL theo SLA và invalidation/event. |
| Không có audit revocation | Không chứng minh được logout đã tác động đến lớp nào. | Ghi event/reference/correlation ID và metric propagation. |
| Log raw token để điều tra | Log trở thành nơi lưu credential có thể bị đánh cắp. | Dùng token reference/hash và redaction. |

## 15. Checklist thiết kế và kiểm thử

**Phân lớp logout**

- [ ] RP local session được vô hiệu hóa ở server khi logout.
- [ ] Cookie được xóa với đúng thuộc tính và scope.
- [ ] OP SSO logout được gọi khi yêu cầu và provider hỗ trợ.
- [ ] Front-Channel/Back-Channel Logout được triển khai đúng profile nếu cần.
- [ ] Logout một thiết bị và logout tất cả thiết bị có phạm vi rõ ràng.

**Token revocation**

- [ ] Xác định AS hỗ trợ revoke refresh token, access token và grant nào.
- [ ] Kiểm tra semantics token family/reuse theo provider.
- [ ] Xác định access token đã phát hành còn được chấp nhận trong bao lâu.
- [ ] Nếu cần thu hồi nhanh, chọn introspection, denylist hoặc event-driven state.
- [ ] Đặt access token lifetime phù hợp với mức rủi ro.
- [ ] Không coi key rotation là cơ chế logout thông thường.

**Resource Server và propagation**

- [ ] Xác định RS nào xác minh JWT offline và RS nào dùng introspection.
- [ ] Đo cache TTL, replication lag và event delivery lag.
- [ ] Có SLA cho thời gian tối đa token revoked còn được chấp nhận.
- [ ] Xác định fail-open/fail-closed khi status dependency lỗi.
- [ ] Kiểm thử token bị revoke trên mọi gateway/API path.
- [ ] Có cơ chế resync khi RS bỏ lỡ revocation event.

**Audit và trải nghiệm**

- [ ] Ghi nhận RP logout, OP logout, token revoke và RS propagation riêng.
- [ ] Không log raw token, cookie hoặc Logout Token.
- [ ] Giao diện nói rõ logout hiện tại áp dụng cho thiết bị hay tất cả thiết bị.
- [ ] Có trang quản lý session/device nếu sản phẩm yêu cầu.
- [ ] Không tuyên bố “thu hồi tức thì mọi token” nếu chưa có bằng chứng kỹ thuật.

Logout OIDC kết thúc phiên tương tác theo các cơ chế RP/OP; OAuth token revocation xử lý token/grant tại AS; Resource Server cần cách nhận biết trạng thái thu hồi. JWT được xác minh offline có thể tiếp tục hợp lệ đến hết hạn nếu RS không kiểm tra trạng thái. Vì vậy, hãy thiết kế logout theo từng lớp, xác định rõ phạm vi và SLA thu hồi, kết hợp session termination với revocation/introspection hoặc denylist/event khi cần, rồi kiểm thử thời gian propagation trên tất cả RS.
