# Thực hành logout và kiểm chứng giới hạn thu hồi

Logout và token revocation là hai thao tác liên quan nhưng không đồng nghĩa. Logout kết thúc một hoặc nhiều phiên đăng nhập; revocation yêu cầu authorization server (AS) vô hiệu hóa token hoặc grant theo khả năng của provider. Một ứng dụng có thể đã xóa local session nhưng OP vẫn giữ SSO session; một refresh token đã bị thu hồi nhưng access token đã phát hành vẫn có thể được resource server chấp nhận cho đến khi hết hạn hoặc được kiểm tra trạng thái trực tuyến.

Bài thực hành này dựng một môi trường OAuth 2.0/OpenID Connect (OIDC) nhỏ gồm OpenID Provider/AS, ứng dụng relying party (RP) và API resource server (RS). Người học thực hiện local logout, RP-Initiated Logout, kiểm tra Front-Channel/Back-Channel Logout nếu provider hỗ trợ, thu hồi refresh/access token và quan sát khác biệt giữa JWT được xác minh offline với opaque token được introspect. Mục tiêu là xác định chính xác điều gì đã bị kết thúc, thành phần nào đã nhận sự kiện và token nào vẫn còn được chấp nhận.

## 1. Mục tiêu và nguyên tắc của lab

Sau bài thực hành, người học có thể:

- Phân biệt RP local session, OP SSO session, access token, refresh token và authorization grant.
- Thực hiện local logout và RP-Initiated Logout theo OIDC.
- Kiểm tra cơ chế Front-Channel Logout hoặc Back-Channel Logout nếu provider hỗ trợ.
- Gọi revocation endpoint theo RFC 7009 và kiểm tra refresh token không còn đổi được token mới.
- Đo giới hạn thu hồi access token với RS xác minh JWT offline và RS introspection opaque token.
- Kiểm tra ảnh hưởng của cache, thời hạn token và refresh-token rotation/reuse detection.
- Ghi nhận bằng chứng kiểm thử mà không lưu token hoặc credential vào log.

Thực hiện trong tenant/client thử nghiệm và tài khoản không chứa dữ liệu thật. Không dùng token production hoặc thu hồi grant đang được người dùng thật sử dụng.

## 2. Mô hình môi trường thực hành

Lab có các thành phần:

| Thành phần | Vai trò trong lab | Trạng thái cần quan sát |
|---|---|---|
| OpenID Provider / AS | Xác thực người dùng, duy trì SSO session, phát hành và thu hồi token, hỗ trợ logout nếu có. | OP session, grant, refresh token family, logout/revocation event. |
| RP / Web app hoặc BFF | Khởi tạo OIDC login, tạo local session, gọi logout và lưu token theo policy. | RP session, cookie, token cache, callback và logout state. |
| Resource server | Bảo vệ API bằng access token. | JWT signature/claims hoặc introspection result, cache và quyết định truy cập. |
| Browser | Duy trì cookie RP/OP và thực hiện redirect/front-channel. | Cookie attributes, redirect, third-party cookie behavior. |
| Test operator | Gửi request, ghi thời gian và kết quả. | Correlation ID, status code, thời gian phát hiện/revoke. |

Sơ đồ luồng:

~~~mermaid
sequenceDiagram
    participant U as User/Browser
    participant RP as Relying Party
    participant OP as OP / Authorization Server
    participant RS as Resource Server
    U->>RP: Login
    RP->>OP: Authorization Code + PKCE
    OP-->>RP: Code, then ID/access/refresh tokens
    RP->>RP: Create local session
    RP->>RS: API request with access token
    RS-->>RP: Protected response
    U->>RP: Logout
    RP->>RP: End local session
    RP->>OP: Optional RP-Initiated Logout / revocation
    OP-->>RP: Logout/revocation response
    OP-->>RP: Optional front/back-channel logout event
~~~

Sơ đồ là khái niệm: local logout, OP logout và token revocation là các bước độc lập. Không phải provider nào cũng hỗ trợ mọi kênh logout hoặc mọi loại token revocation.

## 3. Chuẩn bị client, token và quan sát ban đầu

Tạo một OIDC client thử nghiệm với:

- Authorization Code Flow và PKCE S256.
- Redirect URI và post-logout redirect URI chính xác, đã đăng ký.
- Scope tối thiểu, ví dụ openid profile và một scope API thử nghiệm như records.read.
- Refresh token chỉ khi lab cần kiểm tra refresh/revocation; bật rotation nếu provider hỗ trợ.
- Access token có lifetime ngắn, dễ quan sát trong môi trường thử nghiệm.
- Một RP local session có cookie Secure, HttpOnly và SameSite phù hợp.

Chuẩn bị hai kiểu RS nếu có thể:

1. **JWT/offline validation:** RS xác minh chữ ký bằng JWKS và kiểm tra issuer, audience, expiry, scope cùng các claim bắt buộc; không gọi AS cho từng request.
2. **Opaque/introspection:** RS gửi token đến introspection endpoint và dùng trường active cùng metadata theo policy; nếu có cache, ghi lại TTL.

Ghi lại metadata capability của OP/AS: end_session_endpoint, revocation_endpoint, introspection_endpoint, frontchannel_logout_supported, frontchannel_logout_session_supported, backchannel_logout_supported và backchannel_logout_session_supported nếu được công bố. Không tự suy luận provider hỗ trợ chỉ từ việc một endpoint có vẻ tồn tại.

Sau khi đăng nhập thành công, xác nhận:

- RP có local session đang hoạt động.
- OP có SSO session đang hoạt động.
- RP có access token và, nếu được cấp, refresh token.
- RS chấp nhận access token với đúng audience/scope.
- Ghi thời điểm phát hành và exp của access token; không chép giá trị token vào báo cáo.

Tạo mã tham chiếu an toàn cho từng token, ví dụ AT-A, RT-A, SESSION-A, để ghi kết quả mà không ghi credential thật.

## 4. Thử nghiệm A — Local logout tại RP

**Mục đích:** xác nhận ứng dụng kết thúc local session mà không giả định OP SSO session hoặc token tự động bị thu hồi.

Thực hiện:

1. Đăng nhập vào RP và xác nhận RP session hoạt động.
2. Gọi chức năng logout của chính ứng dụng. Nếu logout endpoint dùng cookie, gửi request theo phương thức và CSRF protection mà ứng dụng yêu cầu.
3. Xác nhận RP vô hiệu hóa session ID phía server, xóa cookie phiên trên browser và xóa token cache phía RP theo policy.
4. Gọi lại một endpoint yêu cầu đăng nhập bằng browser hiện tại.
5. Điều hướng đến OP authorization endpoint để bắt đầu login mới; quan sát OP có yêu cầu nhập credential hay dùng SSO session còn tồn tại.

Kết quả mong đợi:

- Cookie/local session cũ không còn truy cập được tài nguyên RP.
- OP SSO session có thể vẫn còn hiệu lực.
- Nếu OP session còn hiệu lực, login mới có thể hoàn tất mà không yêu cầu nhập lại credential, tùy prompt, policy và trạng thái OP.
- Access token đã được phát hành có thể vẫn được RS chấp nhận cho đến khi hết hạn hoặc có cơ chế kiểm tra/thu hồi được áp dụng.

Ghi rõ local logout đã kết thúc session nào. Nếu chỉ xóa cookie ở browser nhưng session phía server vẫn hoạt động, đây chưa phải logout hoàn chỉnh.

## 5. Thử nghiệm B — RP-Initiated Logout tại OP

**Mục đích:** yêu cầu OP kết thúc SSO session theo OIDC RP-Initiated Logout.

Trước khi thử, kiểm tra OP Discovery có công bố end_session_endpoint hay không và client đã đăng ký post_logout_redirect_uri phù hợp chưa.

Luồng tổng quát:

1. RP xác định local session cần kết thúc và lấy id_token_hint nếu có, theo yêu cầu/provider profile.
2. RP tạo state ngẫu nhiên cho logout transaction và lưu liên kết với browser/session.
3. RP redirect browser đến end_session_endpoint với các tham số được OP hỗ trợ, thường gồm id_token_hint, post_logout_redirect_uri và state.
4. OP xử lý yêu cầu kết thúc OP session theo policy.
5. OP redirect về post-logout URI đã đăng ký; RP kiểm tra state trước khi hiển thị kết quả.
6. RP xác nhận local session đã bị kết thúc, kể cả khi OP logout thất bại hoặc browser không quay lại.

Ví dụ URL minh họa:

~~~text
https://id.example.com/logout?
  id_token_hint=ID_TOKEN_HINT&
  post_logout_redirect_uri=https%3A%2F%2Fapp.example.com%2Flogged-out&
  state=RANDOM_LOGOUT_STATE
~~~

Không dùng URL minh họa này như endpoint thực tế; lấy endpoint từ metadata của OP. Không ghi ID token hoặc state nhạy cảm vào log công khai.

Kết quả cần kiểm chứng:

- OP có kết thúc SSO session không?
- post_logout_redirect_uri có được chấp nhận đúng registration không?
- RP có kiểm tra state và chống callback replay không?
- Nếu OP không hỗ trợ RP-Initiated Logout hoặc logout thất bại, local session có vẫn được kết thúc theo policy RP không?
- Sau khi OP logout, một login mới có yêu cầu xác thực lại không, hay vẫn có session khác/IdP upstream còn hoạt động?

Logout OP không đồng nghĩa mọi access token và refresh token đều bị thu hồi. Tiếp tục thử nghiệm revocation ở các bước sau.

## 6. Thử nghiệm C — Front-Channel và Back-Channel Logout

**Mục đích:** kiểm tra cách OP thông báo logout đến RP và độ tin cậy của việc kết thúc local session.

### Front-Channel Logout

Front-Channel Logout dùng browser để OP điều hướng hoặc tải endpoint logout của các RP. Khi provider hỗ trợ, kiểm tra:

- Client có đăng ký front-channel logout URI đúng không?
- RP có đối chiếu session identifier như sid nếu profile/provider sử dụng không?
- Browser có chặn iframe hoặc cookie bên thứ ba khiến logout không hoàn tất không?
- RP có xử lý lặp event an toàn và không xóa nhầm session của người dùng khác không?

Front-channel phụ thuộc browser và cookie policy. Kết quả hiển thị trên browser không phải bằng chứng duy nhất rằng mọi RP session đã bị đóng.

### Back-Channel Logout

Back-Channel Logout gửi Logout Token từ OP đến endpoint RP qua server-to-server. Nếu provider hỗ trợ, kiểm tra RP:

- Xác minh chữ ký Logout Token bằng khóa của issuer tin cậy.
- Kiểm tra iss, aud, iat, jti và event claim events theo OIDC Back-Channel Logout.
- Kiểm tra sid hoặc sub để xác định session/account cần kết thúc.
- Từ chối Logout Token có nonce.
- Chống replay bằng cách lưu/đánh dấu jti đã xử lý trong khoảng thời gian phù hợp.
- Xử lý idempotent: cùng một logout event đến nhiều lần không gây lỗi hoặc ảnh hưởng session khác.

Kết quả mong đợi:

- Event hợp lệ kết thúc đúng RP session liên quan.
- Token sai chữ ký, issuer/audience sai, thiếu event claim hoặc chứa nonce bị từ chối.
- Event lặp không gây tác động ngoài dự kiến.
- Nếu endpoint RP không nhận được event, session có thể còn hoạt động cho đến khi timeout hoặc được xử lý bởi cơ chế khác; cần đo và ghi nhận khoảng trễ.

Back-channel thường ít phụ thuộc browser hơn front-channel, nhưng vẫn cần retry, giám sát delivery, xác minh token và correlation session.

## 7. Thử nghiệm D — Thu hồi refresh token theo RFC 7009

**Mục đích:** xác nhận refresh token không thể tiếp tục cấp access token mới sau khi AS chấp nhận yêu cầu revocation.

Gọi revocation endpoint theo metadata của AS. Client xác thực theo phương thức đã đăng ký nếu cần:

~~~http
POST /revoke HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_CREDENTIALS

token=REFRESH_TOKEN_VALUE&
token_type_hint=refresh_token
~~~

Đây là request minh họa. Không đưa credential thật vào tài liệu hoặc log.

Sau khi nhận response thành công:

1. Thử dùng refresh token vừa thu hồi tại token endpoint.
2. Ghi lại HTTP status và OAuth error code; token không được tiếp tục cấp access token mới.
3. Nếu refresh token rotation được bật, thử lại token cũ đã dùng trước đó trong một giao dịch kiểm thử riêng để quan sát reuse detection theo policy provider.
4. Xác nhận RP xóa refresh token khỏi cache/secure storage và không tiếp tục gửi token cũ.

RFC 7009 quy định revocation endpoint có thể trả thành công cả khi token gửi lên đã không còn hợp lệ. Vì vậy HTTP 200 không chứng minh token trước đó còn active; nó cho biết AS đã xử lý yêu cầu theo semantics của endpoint. Kiểm chứng bằng cách thử refresh hoặc introspect theo khả năng provider.

AS có thể thu hồi các token liên quan cùng grant, nhưng không được giả định mọi provider thực hiện cùng một phạm vi. Ghi rõ provider đã thu hồi refresh token, token family hay toàn bộ grant theo tài liệu và kết quả quan sát.

## 8. Thử nghiệm E — Đo giới hạn thu hồi access token

**Mục đích:** so sánh cách RS xử lý token sau khi AS chấp nhận revocation.

### E1. JWT access token được xác minh offline

1. Phát hành access token JWT AT-JWT-A.
2. Gửi token đến RS và xác nhận request thành công.
3. Gọi revocation endpoint cho token nếu AS hỗ trợ loại token này.
4. Gửi lại đúng token đến RS ngay sau revocation.
5. Gửi lại token sau một khoảng thời gian, nhưng trước exp.
6. Gửi lại token sau exp.

Nếu RS chỉ xác minh chữ ký và claim offline, token có thể tiếp tục được chấp nhận cho đến khi hết hạn, vì RS không biết AS đã ghi nhận revocation. Token tự chứa không tự biến mất khi logout hoặc khi AS nhận revocation request.

Để có hiệu lực thu hồi sớm hơn, kiến trúc cần một cơ chế bổ sung như denylist/cache trạng thái, introspection, token version/grant status lookup hoặc access token lifetime ngắn. Mỗi cơ chế có trade-off về độ trễ, tính sẵn sàng và chi phí gọi mạng.

### E2. Opaque access token và introspection

1. Phát hành opaque access token AT-OPAQUE-A.
2. Gửi token đến RS; RS introspect và nhận active=true.
3. Thu hồi token qua revocation endpoint.
4. Introspect lại token và ghi giá trị active.
5. Nếu RS cache kết quả introspection, thử request trong thời gian cache TTL và sau khi cache hết hạn.

RS chỉ có thể phản ứng nhanh với revocation nếu introspection phản ánh trạng thái mới và cache được vô hiệu hóa/hết hạn phù hợp. Cache dài có thể khiến token đã thu hồi vẫn được chấp nhận trong một khoảng thời gian.

### E3. Bảng kết quả cần điền

| Kiểu token/RS | Ngay sau revocation | Trước exp hoặc trước cache expiry | Sau exp/cache expiry | Kết luận |
|---|---|---|---|---|
| JWT, offline validation | Ghi HTTP status | Ghi HTTP status | Ghi HTTP status | Token có bị chấp nhận đến exp không? |
| Opaque, introspection không cache | Ghi active/HTTP status | Ghi active/HTTP status | Ghi active/HTTP status | AS phản ánh revocation nhanh đến đâu? |
| Opaque, introspection có cache | Ghi active/HTTP status | Ghi trạng thái trước cache expiry | Ghi trạng thái sau cache expiry | Cache tạo cửa sổ chấp nhận token dài bao lâu? |
| JWT có denylist/status lookup | Ghi kết quả kiểm tra trạng thái | Ghi kết quả kiểm tra trạng thái | Ghi kết quả kiểm tra trạng thái | Cơ chế phân phối denylist có độ trễ nào? |

Không kết luận “revocation không hoạt động” chỉ vì JWT offline còn được chấp nhận. Cần xác định RS có cơ chế kiểm tra trạng thái hay không và token được thiết kế theo mô hình nào.

## 9. Thử nghiệm F — Refresh rotation, logout và session lifetime

**Mục đích:** xác định refresh token và local session có vòng đời độc lập thế nào.

Nếu provider hỗ trợ refresh token rotation:

1. Dùng RT-A để lấy access token mới và refresh token kế tiếp RT-B.
2. Xác nhận RP lưu RT-B và loại bỏ RT-A khỏi kho token.
3. Thử dùng lại RT-A trong một giao dịch kiểm thử riêng.
4. Quan sát AS từ chối token cũ, phát hiện reuse hoặc thu hồi token family theo policy.
5. Xác nhận RP không tiếp tục dùng refresh token cũ sau khi rotation thành công.

Kiểm tra session:

- Hết idle timeout của RP có kết thúc local session dù refresh token còn hạn không?
- Hết absolute timeout có yêu cầu login lại không?
- OP SSO session còn tồn tại có làm login mới hoàn tất mà không nhập credential không?
- Thu hồi refresh token có kết thúc local session không, hay RP cần nhận event/kiểm tra trạng thái riêng?
- Local logout có xóa token cache và vô hiệu hóa session phía server không?

Refresh token dùng để xin access token mới; nó không chứng minh người dùng vừa tương tác hoặc vừa xác thực lại. Không reset idle timeout chỉ vì backend refresh token thành công.

## 10. Phân tích kết quả và xử lý sai lệch

Ghi kết quả theo từng thao tác, không gộp tất cả thành “logout thành công”:

| Thao tác | Thành phần trực tiếp xử lý | Bằng chứng tối thiểu |
|---|---|---|
| RP local logout | RP/session store | Session cũ bị từ chối, cookie bị xóa, token cache được dọn. |
| RP-Initiated Logout | OP qua browser redirect | OP xử lý logout, state hợp lệ, hành vi SSO ở lần login kế tiếp. |
| Front-Channel Logout | OP và browser/RP | RP nhận thông báo, session tương ứng bị kết thúc, ghi nhận giới hạn cookie/iframe. |
| Back-Channel Logout | OP và RP backend | Logout Token hợp lệ, session tương ứng bị kết thúc, replay bị chặn. |
| Refresh token revocation | AS/token endpoint | Refresh token cũ không đổi được token mới; ghi semantics response. |
| Access token revocation | AS và cơ chế kiểm tra của RS | RS từ chối ngay, sau introspection/cache expiry hoặc chỉ sau exp. |

Nếu kết quả khác dự kiến, kiểm tra:

- Client có dùng đúng issuer, client ID, endpoint và token type không?
- RP có xóa local session ở server hay chỉ xóa cookie browser?
- OP có thực sự hỗ trợ logout/revocation capability đang thử không?
- RS xác minh JWT offline hay gọi introspection? Có cache không?
- Token đã được phát hành cho audience nào và request đang đi đến RS nào?
- Có nhiều OP session, RP session, browser profile hoặc thiết bị đang hoạt động không?
- Refresh token có rotation và token family policy không?
- Back-channel event có được gửi, xác minh, xử lý idempotent và ghi nhận delivery không?

## 11. Ghi nhận bằng chứng và báo cáo lab

Báo cáo lab nên chứa:

- Issuer alias, client ID thử nghiệm, capability được công bố và thời gian thực hiện.
- Token type và token reference (AT-JWT-A, RT-A), không chứa token value.
- Access token iat/exp, audience, scope và loại RS.
- Local session state trước/sau logout.
- OP SSO behavior trước/sau RP-Initiated Logout.
- Front-channel/back-channel capability và kết quả event delivery.
- Revocation endpoint HTTP status/error code và kết quả refresh/introspection.
- Thời gian RS bắt đầu từ chối token và cache TTL nếu có.
- Các lỗi quan sát được, correlation ID và cấu hình liên quan.

Không đưa access token, refresh token, ID token, authorization code, cookie, client secret, PKCE verifier hoặc Logout Token vào báo cáo. Nếu cần bằng chứng request/response, thay giá trị credential bằng placeholder trước khi lưu.

Mẫu bảng thời gian:

| Thời điểm | Hành động | RP session | OP session | Refresh token | Access token tại RS |
|---|---|---|---|---|---|
| T0 | Login hoàn tất | Active | Active | Active | Accepted |
| T1 | RP local logout | Revoked | Chưa đổi | Chưa đổi | Kiểm tra riêng |
| T2 | OP logout | Ended nếu được hỗ trợ | Ended theo kết quả | Kiểm tra riêng | Kiểm tra riêng |
| T3 | Refresh token revoke | Không tự suy ra | Không tự suy ra | Không dùng được nếu revoke có hiệu lực | Có thể còn được chấp nhận |
| T4 | RS kiểm tra sau revoke | Không liên quan trực tiếp | Không liên quan trực tiếp | Revoked | Phụ thuộc introspection/cache/denylist/exp |

## 12. Checklist hoàn tất và dọn dẹp lab

- [ ] Local logout kết thúc RP session phía server và xóa cookie phiên.
- [ ] Đã quan sát OP SSO session còn tồn tại hoặc bị kết thúc, không suy đoán từ local logout.
- [ ] RP-Initiated Logout dùng endpoint/URI đã đăng ký và kiểm tra state.
- [ ] Đã xác định provider hỗ trợ Front-Channel/Back-Channel Logout hay không.
- [ ] Logout Token được xác minh đầy đủ, kiểm tra sid/sub, event claim, thời gian và replay.
- [ ] Refresh token revocation được kiểm tra bằng một lần refresh mới.
- [ ] Đã ghi nhận semantics của revocation response, không coi HTTP 200 là bằng chứng token trước đó còn active.
- [ ] Đã so sánh JWT offline validation với opaque introspection và cache.
- [ ] Đã đo khoảng thời gian access token còn được RS chấp nhận sau revocation.
- [ ] Đã thử refresh rotation/reuse detection nếu provider hỗ trợ.
- [ ] Local session timeout không bị kéo dài chỉ bởi refresh token nền.
- [ ] Báo cáo không chứa token, cookie, verifier, secret hoặc private key.

Sau lab, xóa client/test user và grant thử nghiệm theo policy; thu hồi refresh token còn lại, kết thúc local/OP session, xóa token cache và dữ liệu kiểm thử. Không để credential thử nghiệm trong shell history, browser storage, log hoặc tài liệu chia sẻ.

Kết quả cần rút ra là logout và revocation có phạm vi khác nhau. RP local logout đóng phiên của ứng dụng; OP logout xử lý SSO session; front/back-channel logout truyền thông báo kết thúc phiên đến RP; revocation tác động đến token/grant theo khả năng AS; còn việc RS ngừng chấp nhận access token phụ thuộc cách RS kiểm tra trạng thái, cache và thời hạn token. Chỉ khi kiểm thử từng lớp riêng, nhóm vận hành mới biết chính xác giới hạn thu hồi và cửa sổ rủi ro còn lại.
