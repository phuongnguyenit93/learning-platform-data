# Logout không hủy hết phiên hoặc quyền API

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này hướng dẫn chẩn đoán tình huống người dùng đã bấm logout nhưng vẫn còn đăng nhập ở đâu đó, vẫn có thể gọi API hoặc ứng dụng tự đăng nhập trở lại. Nguyên nhân thường đến từ việc hệ thống có nhiều trạng thái độc lập: phiên tại ứng dụng (RP), phiên SSO tại OpenID Provider (OP), cookie browser, access token, refresh token, session ở API và cache phân tán.

Logout là một quy trình phối hợp nhiều thành phần. Xóa cookie, đóng màn hình ứng dụng, kết thúc RP session, kết thúc OP session, thu hồi refresh token và làm resource server ngừng chấp nhận access token là các thao tác khác nhau. Chúng không tự động xảy ra cùng lúc chỉ vì người dùng bấm một nút.

Sau bài học, người học có thể:

- Phân biệt RP session, OP SSO session, API session, access token và refresh token.
- Khoanh vùng chính xác nơi trạng thái đăng nhập còn tồn tại.
- Phân tích vì sao cookie đã xóa nhưng ứng dụng vẫn đăng nhập.
- Phân biệt logout local với RP-Initiated Logout và logout liên ứng dụng.
- Kiểm tra việc thu hồi token theo RFC 7009 và introspection theo RFC 7662.
- Giải thích vì sao JWT access token có thể còn được API chấp nhận sau logout.
- Phát hiện cache stale, refresh race, logout propagation bị lỗi và sai lệch session identifier.
- Thiết kế logout orchestration có tính lặp an toàn, audit và khả năng retry.
- Xây dựng runbook và test matrix để xác minh logout thực sự có hiệu lực.

Phạm vi là giao thức và kiến trúc bảo mật tổng quát cho web app, SPA, BFF, mobile, API gateway và microservices. Không sử dụng hướng dẫn riêng cho Java, Spring hoặc Spring Security.

## 2. Bắt đầu bằng cách xác định “vẫn còn đăng nhập” ở đâu

Không nên xử lý sự cố bằng cách xóa thêm cookie hoặc rút ngắn token lifetime ngay khi chưa biết trạng thái nào còn hoạt động. Trước hết, xác định biểu hiện cụ thể.

| Biểu hiện sau logout | Trạng thái cần kiểm tra đầu tiên |
|---|---|
| Tải lại trang vẫn thấy tài khoản đã đăng nhập | RP session và cookie phiên |
| Ứng dụng mở lại trang login rồi tự quay về trạng thái đăng nhập | OP SSO session, silent authorization hoặc session khôi phục |
| Giao diện báo đã logout nhưng API vẫn trả dữ liệu | Access token, API authorization và cache |
| Access token hết hạn nhưng ứng dụng lấy token mới | Refresh token, token cache và background refresh |
| Đăng xuất một thiết bị nhưng thiết bị khác vẫn hoạt động | Session/token family theo thiết bị và phạm vi logout |
| Đăng xuất khỏi một ứng dụng nhưng ứng dụng khác vẫn đăng nhập | OP session và các RP session độc lập |
| Logout thành công ở một API nhưng API khác vẫn chấp nhận token | Audience, resource server, introspection cache và propagation |
| Người dùng bấm logout nhiều lần hoặc mở tab khác thì trạng thái quay lại | Race giữa refresh, request đang chạy và session invalidation |

Ghi nhận chính xác:

1. Người dùng bấm logout ở ứng dụng nào và thiết bị nào?
2. Ứng dụng hiển thị logout thành công ở thời điểm nào?
3. Hành vi còn lại xảy ra ở browser tab, ứng dụng khác, thiết bị khác hay API?
4. Request nào vẫn thành công: tải trang, gọi API, refresh token hay đăng nhập lại?
5. Credential được dùng là cookie, bearer access token, refresh token hay session phía server?
6. Hiện tượng xảy ra ngay lập tức hay chỉ sau một khoảng thời gian?

“Tôi vẫn đăng nhập” có thể chỉ là trang chưa cập nhật UI, một RP session còn hiệu lực, OP tự đăng nhập lại, hoặc một access token cũ vẫn được API chấp nhận. Mỗi trường hợp có cách xử lý khác nhau.

## 3. Bản đồ các trạng thái có thể còn tồn tại

Một tích hợp OAuth/OIDC thường có nhiều lớp trạng thái:

| Thành phần | Nơi quản lý | Điều gì kết thúc nó? |
|---|---|---|
| RP session | Ứng dụng/BFF | Invalidate session record và xóa cookie/credential phía client |
| OP SSO session | OpenID Provider | OP logout hoặc chính sách hết hạn phiên tại OP |
| Browser cookie | Browser | Expiry hoặc Set-Cookie xóa đúng cookie theo tên và phạm vi |
| Access token | Client và resource server | Expiry, revoke nếu được hỗ trợ, introspection inactive hoặc policy khác |
| Refresh token/token family | Authorization Server | Revocation, expiry, reuse detection hoặc policy của grant |
| API session/cache | API, gateway hoặc service | Invalidate session/cache và cập nhật trạng thái revoke |
| Mobile credential | Thiết bị/app | Xóa secure storage, revoke token family và xử lý phiên thiết bị |
| Background job | Ứng dụng/service | Hủy tác vụ và ngăn tác vụ tiếp tục dùng credential đã logout |

Không có một “global session” mặc định bao trùm tất cả thành phần. Một người dùng có thể logout khỏi RP nhưng vẫn còn OP session; access token đã cấp có thể vẫn hợp lệ; một service có thể giữ bản cache của trạng thái xác thực.

### 3.1. RP session còn hiệu lực

Nếu ứng dụng dùng server-side session, cookie thường chỉ chứa opaque session identifier. Xóa cookie trên browser không xóa record ở session store. Nếu cookie bị sao chép trước đó, bản sao vẫn có thể được dùng cho tới khi server invalidate record hoặc session hết hạn.

### 3.2. OP session còn hiệu lực

RP logout có thể chỉ kết thúc phiên của một ứng dụng. OP vẫn giữ phiên SSO để các ứng dụng khác có thể đăng nhập mà không cần nhập lại mật khẩu.

Khi người dùng quay lại RP và ứng dụng khởi tạo authorization request, OP có thể nhận diện browser session hiện có và hoàn tất đăng nhập mà không hiển thị trang đăng nhập. Điều này có thể bị hiểu nhầm là logout không hoạt động.

### 3.3. Access token còn hiệu lực

Access token là credential dành cho resource server. Việc xóa cookie hoặc kết thúc RP session không tự động thay đổi token đã được cấp.

Nếu access token là JWT tự chứa và resource server chỉ kiểm tra chữ ký, issuer, audience, thời hạn và scope, token có thể tiếp tục được chấp nhận tới exp. Resource server cần một cơ chế biết token/grant đã bị thu hồi nếu muốn dừng token trước thời hạn.

### 3.4. Refresh token còn hiệu lực

Refresh token có thể cho phép client xin access token mới sau khi access token cũ hết hạn. Nếu logout chỉ xóa access token ở client nhưng refresh token vẫn còn trong secure storage hoặc credential store, ứng dụng có thể tạo access token mới.

### 3.5. API hoặc gateway giữ cache

Resource server có thể cache kết quả introspection, trạng thái session, quyền hoặc mapping user. Nếu cache chưa hết TTL hoặc không nhận được invalidation event, nó có thể tiếp tục chấp nhận request trong một khoảng thời gian.

## 4. Quy trình chẩn đoán theo lớp

Đi từ nơi gần người dùng nhất tới nơi thực thi quyền:

1. Kiểm tra UI và client storage.
2. Kiểm tra cookie và RP session.
3. Kiểm tra OP SSO session và OIDC logout.
4. Kiểm tra refresh token/token family.
5. Kiểm tra access token tại resource server.
6. Kiểm tra API gateway, introspection cache và session cache.
7. Kiểm tra sự kiện logout/revoke có được truyền tới mọi thành phần không.

Không kết luận “logout thành công” chỉ dựa vào việc browser chuyển về trang login. Cần thử lại request được bảo vệ bằng credential cũ và xác nhận server từ chối.

## 5. Kiểm tra browser cookie và RP session

### 5.1. Kiểm tra cookie đã được xóa đúng chưa

Browser xác định cookie theo các thuộc tính như tên, domain/host-only, path và các thuộc tính liên quan. Một lệnh xóa cookie cần gửi Set-Cookie với cùng tên và phạm vi phù hợp, kèm thời hạn đã hết.

Ví dụ cookie phiên:

    Set-Cookie: __Host-app_session=OPAQUE_ID;
      Path=/;
      Secure;
      HttpOnly;
      SameSite=Lax

Để xóa, server cần gửi cookie cùng tên và phạm vi tương ứng với giá trị rỗng và expiry trong quá khứ. Với cookie __Host-, vẫn phải tuân thủ yêu cầu Secure, Path=/ và không có Domain.

Các lỗi thường gặp:

- Xóa cookie với Path khác Path đã tạo.
- Tạo cookie host-only nhưng cố xóa bằng Domain.
- Còn một cookie trùng tên ở domain/path khác.
- Ứng dụng dùng nhiều subdomain nhưng chỉ xóa cookie ở một host.
- Cookie được phân vùng hoặc có chính sách browser đặc biệt nhưng code logout không tính tới.
- Browser có nhiều tab và UI state được cache riêng.

Không dựa vào ảnh chụp giao diện cookie để kết luận session server đã bị vô hiệu hóa.

### 5.2. Kiểm tra server-side session

Với opaque session ID:

- Tìm session record bằng hash/reference, không đưa session ID thô vào log.
- Kiểm tra status, expiry và revoked_at.
- Xác nhận logout đã invalidate record.
- Kiểm tra mọi instance cùng đọc một session store hoặc nhận invalidation.
- Xác nhận request tiếp theo với cookie cũ bị từ chối.

Nếu record đã bị xóa nhưng request vẫn thành công, kiểm tra cache local, sticky session hoặc một instance đang dùng session store khác.

### 5.3. Phân biệt UI state với authentication state

SPA có thể giữ tên người dùng, avatar hoặc trạng thái giao diện trong memory/cache sau khi session server đã hết hiệu lực. Ngược lại, UI có thể hiển thị logged out nhưng cookie cũ vẫn còn được browser gửi.

Kiểm tra network request thực tế và phản hồi từ server. Không dùng trạng thái component hoặc local flag làm bằng chứng session đã kết thúc.

## 6. Kiểm tra OP SSO session và RP-Initiated Logout

RP-Initiated Logout cho phép RP yêu cầu OP kết thúc phiên của người dùng tại OP thông qua end_session_endpoint nếu OP hỗ trợ.

Quy trình thường gồm:

1. RP xác định OP/issuer gắn với phiên hiện tại.
2. RP invalidate local session theo policy.
3. RP chuyển browser tới end_session_endpoint.
4. RP có thể gửi id_token_hint để OP xác định phiên liên quan.
5. RP có thể gửi post_logout_redirect_uri đã đăng ký để browser quay lại sau logout.
6. OP xử lý logout theo policy và trả browser về URI được phép.

Ví dụ khái niệm:

    GET /logout?
      id_token_hint=ID_TOKEN_HINT
      &post_logout_redirect_uri=https%3A%2F%2Fapp.example.com%2Fsigned-out
      &state=LOGOUT_STATE

Các tham số thực tế và khả năng hỗ trợ phụ thuộc OIDC RP-Initiated Logout và cấu hình OP. id_token_hint là gợi ý để OP xác định session, không phải access token để gọi API. post_logout_redirect_uri phải được OP cho phép; không dùng URL do người dùng tùy ý cung cấp.

### 6.1. Nếu OP session vẫn còn

Nếu RP chỉ xóa local cookie mà không yêu cầu OP logout, lần đăng nhập tiếp theo có thể được OP hoàn tất im lặng nhờ SSO session còn hiệu lực.

Kiểm tra:

- RP có gọi đúng end_session_endpoint của issuer hiện tại không?
- post_logout_redirect_uri có khớp registration không?
- Browser có hoàn tất redirect tới OP không?
- OP có nhận đúng id_token_hint/ngữ cảnh session không?
- OP có policy giữ SSO session hoặc chỉ logout một client không?
- Ứng dụng có ngay lập tức tạo authorization request mới sau logout không?

Nếu sản phẩm muốn giữ SSO cho các ứng dụng khác, local RP logout có thể là hành vi chủ đích. UI cần mô tả rõ “Đăng xuất khỏi ứng dụng này” khác với “Đăng xuất khỏi tài khoản/SSO”.

### 6.2. Không nhầm OP logout với API token revocation

Kết thúc OP browser session không tự động chứng minh mọi access token đã bị thu hồi. OP session, authorization grant và access token là các trạng thái riêng. Cần xử lý từng lớp theo policy và khả năng của authorization server.

## 7. Front-Channel Logout và Back-Channel Logout

Một người dùng có thể đăng nhập vào nhiều RP qua cùng một OP. Khi OP session kết thúc, các RP có thể cần được thông báo để invalidate local session tương ứng.

### 7.1. Front-Channel Logout

Front-Channel Logout dùng browser để tải logout URI của các RP, thường thông qua iframe hoặc cơ chế điều hướng tương đương.

Ưu điểm:

- Browser tham gia vào việc phát tín hiệu logout.
- Có thể phối hợp nhiều RP mà không cần OP gọi trực tiếp từng backend.

Hạn chế:

- Phụ thuộc browser, tab và chính sách iframe.
- Cookie bên thứ ba bị chặn hoặc phân vùng có thể làm RP không xác định được session.
- Một RP không phản hồi có thể làm quá trình khó dự đoán.
- Không nên coi việc browser tải iframe là bằng chứng backend đã invalidate session.

### 7.2. Back-Channel Logout

Back-Channel Logout cho phép OP gửi Logout Token trực tiếp tới back-channel logout URI của RP. RP xác minh token và tìm các session liên quan để invalidate.

Logout Token là JWT theo đặc tả OIDC Back-Channel Logout. RP cần xác minh issuer, audience, chữ ký, thời gian, sự kiện logout và các điều kiện của đặc tả. Claim sid có thể xác định session OP cụ thể; claim sub có thể dùng để xác định các session của subject theo semantics của đặc tả.

RP nên:

- Chỉ nhận Logout Token từ issuer đã cấu hình tin cậy.
- Xác minh JWT và logout event theo đặc tả.
- Kiểm tra sid/sub phù hợp với session index đang lưu.
- Invalidate đúng session hoặc nhóm session.
- Xử lý request lặp theo cách idempotent.
- Ghi audit event mà không lưu token nguyên vẹn.

### 7.3. Không giả định mọi RP đều hỗ trợ logout propagation

Nếu RP không đăng ký hoặc không triển khai front-channel/back-channel logout, OP có thể không có cách chuẩn để báo RP kết thúc local session. Cần xem khả năng thực tế của OP, RP và sản phẩm.

## 8. Kiểm tra refresh token

Một nguyên nhân phổ biến là refresh token còn hoạt động sau khi UI đã logout.

Quy trình kiểm tra:

1. Xác định client giữ refresh token: BFF, backend, SPA hay native app.
2. Xác định kho lưu: credential store, secure storage, browser storage hay cache.
3. Kiểm tra logout có xóa credential phía client không.
4. Kiểm tra logout có gọi revocation endpoint hoặc thu hồi grant/token family không.
5. Xác nhận authorization server đã xử lý revoke theo policy.
6. Thử dùng refresh token cũ trong môi trường kiểm thử an toàn và xác nhận bị từ chối.
7. Kiểm tra background job hoặc tab khác có còn gửi refresh request không.

Không đưa refresh token vào ticket, log hoặc công cụ chia sẻ để thử nghiệm. Nếu cần tái hiện, dùng credential thử nghiệm được cấp riêng và xử lý như bí mật.

### 8.1. Refresh-token rotation

Nếu OP/authorization server dùng refresh-token rotation, mỗi lần refresh thành công có thể cấp token mới và vô hiệu hóa token cũ. Logout cần thu hồi token family hoặc grant theo policy.

Khi nhiều request refresh đồng thời:

- Request A có thể đổi token cũ và nhận token mới.
- Request B dùng lại token cũ có thể bị phát hiện reuse.
- Một request refresh đang chạy có thể trả token mới sau khi logout đã bắt đầu.

Client nên serialize refresh theo token family, dùng atomic update và gắn token set với session generation. Khi logout, đánh dấu generation đã kết thúc; mọi response refresh đến muộn phải bị bỏ và token mới cần được revoke nếu đã được cấp.

### 8.2. Refresh token không phải bằng chứng RP session còn hoạt động

Ứng dụng có thể còn refresh token trong credential store nhưng RP session đã bị invalidate. Không được tự động tạo lại RP session chỉ vì refresh thành công. Việc refresh token được phép không thay thế bước xác minh trạng thái phiên và policy đăng nhập của ứng dụng.

## 9. Kiểm tra access token tại Resource Server

Khi giao diện đã logout nhưng API vẫn trả dữ liệu, cần xác định API đang xác thực request bằng gì.

### 9.1. JWT access token tự chứa

Resource server có thể xác minh JWT tại chỗ bằng public key và kiểm tra:

- Chữ ký và thuật toán được phép.
- Issuer.
- Audience.
- Thời hạn exp và các claim thời gian liên quan.
- Scope/claims quyền.
- Token profile và policy của API.

Nếu không tra cứu trạng thái revoke, JWT có thể tiếp tục hợp lệ tới exp. Xóa cookie ở browser hoặc revoke refresh token không tự thay đổi chữ ký hoặc claim của JWT đã phát hành.

Biện pháp giảm cửa sổ:

- Dùng access token lifetime ngắn phù hợp rủi ro.
- Dùng introspection hoặc trạng thái revoke nếu cần dừng sớm.
- Dùng denylist theo jti/grant/session reference khi có kiến trúc phù hợp.
- Truyền logout/revocation event tới các resource server.
- Kiểm tra session/grant version ở thao tác nhạy cảm.

### 9.2. Opaque access token

Opaque token không cho resource server tự đọc claims. API thường gọi introspection endpoint hoặc dùng cơ chế tra cứu trạng thái khác theo thỏa thuận với authorization server.

Resource server cần kiểm tra active và các thuộc tính liên quan như scope, client, subject, audience và thời hạn theo policy. Nếu cache introspection response quá lâu, token đã revoke có thể vẫn được chấp nhận cho tới khi cache hết hạn.

### 9.3. Token audience không khớp

Một API không nên chấp nhận access token chỉ vì chữ ký hợp lệ. Token phải có audience dành cho resource server đó. Nếu token của API A được dùng tại API B, đó là lỗi kiểm tra audience và có thể dẫn tới confused deputy hoặc token substitution.

### 9.4. Không dùng ID token để kiểm thử quyền API

ID token dành cho OIDC client, không phải access token dành cho resource server. Dùng ID token để gọi API là lỗi phân loại credential; API cần access token phù hợp audience và scope.

## 10. RFC 7009 Token Revocation

OAuth 2.0 Token Revocation (RFC 7009) định nghĩa endpoint để client yêu cầu authorization server thu hồi token.

Request khái niệm:

    POST /oauth2/revoke HTTP/1.1
    Host: as.example.com
    Content-Type: application/x-www-form-urlencoded

    token=REFRESH_TOKEN
    &token_type_hint=refresh_token

Client phải xác thực theo phương thức được đăng ký nếu endpoint yêu cầu. token_type_hint chỉ là gợi ý loại token; authorization server vẫn phải xử lý theo đặc tả và policy.

### 10.1. Thu hồi refresh token và access token

Authorization server phải hỗ trợ thu hồi refresh token và được khuyến nghị hỗ trợ access token. Khi revoke một token, server có thể thu hồi các token liên quan trong cùng authorization grant theo policy.

Không giả định revoke refresh token luôn làm mọi access token đang tồn tại mất hiệu lực ngay. Hành vi với token liên quan phụ thuộc authorization server, token format và cách resource server kiểm tra trạng thái.

### 10.2. Phản hồi revoke không phải bằng chứng mọi API đã dừng

Revocation endpoint có thể trả thành công mà không tiết lộ token có hợp lệ trước đó hay không. Đây là hành vi giúp tránh biến endpoint thành oracle để dò token.

Sau khi nhận phản hồi, vẫn cần kiểm tra:

- Refresh token cũ không còn dùng được.
- Token family/grant liên quan được xử lý đúng policy.
- Resource server có biết access token đã bị revoke nếu yêu cầu dừng trước exp.
- Cache introspection và cache quyền được invalidate theo kế hoạch.

### 10.3. Không gửi token revoke tới sai issuer

Mỗi token thuộc issuer và client context cụ thể. Dùng nhầm revocation endpoint, client authentication hoặc token store có thể khiến request không tác động đến grant mong muốn. Hãy lấy endpoint từ metadata/configuration tin cậy của issuer tương ứng, không suy ra từ token chưa xác minh.

## 11. RFC 7662 Token Introspection

Token Introspection (RFC 7662) cho phép protected resource hỏi authorization server về trạng thái token. Response thường có claim active và có thể chứa scope, client, subject, audience, issuer, expiry hoặc metadata khác theo policy.

Quy trình:

1. Resource server nhận access token.
2. Resource server gửi token tới introspection endpoint bằng client authentication phù hợp.
3. Authorization server trả trạng thái và metadata được phép chia sẻ.
4. Resource server kiểm tra active, audience, scope, expiry và policy.
5. Resource server quyết định chấp nhận hoặc từ chối request.

Introspection giúp API biết trạng thái token gần với authorization server hơn so với chỉ xác minh JWT offline. Tuy nhiên, kết quả có thể được cache. TTL cache càng dài thì cửa sổ stale sau revoke càng lớn.

Không để client công khai gọi introspection endpoint thay resource server nếu endpoint yêu cầu credential của resource server. Không log token nguyên vẹn trong request introspection.

## 12. Logout propagation và cache invalidation

Trong hệ thống nhiều API, logout cần truyền trạng thái tới các thành phần đang giữ session hoặc cache.

Một kiến trúc có thể dùng:

- Back-channel logout từ OP tới RP.
- Revocation event từ authorization server tới gateway/resource server theo cơ chế đã thiết kế.
- Session invalidation event từ RP tới các instance.
- Cache invalidation cho introspection result và authorization decision.
- Session/grant version để request mới nhận biết trạng thái cũ.

Các event cần có:

- Event ID duy nhất.
- Issuer/tenant.
- Subject reference hoặc session identifier đã được bảo vệ.
- sid, grant ID hoặc token family reference nếu phù hợp.
- Thời điểm và loại hành động.
- Correlation ID.

Không đưa access token, refresh token hoặc session cookie nguyên vẹn vào event bus.

### 12.1. Event phải có tính idempotent

Event có thể được gửi lặp, đến sai thứ tự hoặc được xử lý lại sau retry. Consumer nên xử lý cùng event nhiều lần mà không làm hỏng trạng thái.

Ví dụ, invalidate một session đã bị invalidate không nên tạo lỗi khiến queue dừng. Dùng event ID/deduplication, trạng thái terminal và thao tác cập nhật nguyên tử.

### 12.2. Outbox và retry

Nếu ứng dụng vừa cập nhật session database vừa phát logout event, hai thao tác có thể không cùng thành công. Transactional outbox hoặc cơ chế tương đương giúp lưu sự kiện cùng transaction thay đổi trạng thái, sau đó worker gửi event và retry.

Không báo logout propagation hoàn tất nếu event chưa được publish hoặc các consumer quan trọng chưa nhận theo mức bảo đảm của hệ thống. Có thể phân biệt “local session ended” với “logout propagated”.

### 12.3. Cache TTL và cửa sổ rủi ro

Ví dụ resource server cache introspection result trong 5 phút. Nếu token bị revoke ngay sau lần introspection, API có thể tiếp tục chấp nhận token cho tới khi cache hết hạn, trừ khi có invalidation event.

TTL phải được chọn theo:

- Độ nhạy của resource.
- Thời gian chấp nhận được để revoke có hiệu lực.
- Tải lên authorization server.
- Khả năng phát event và độ tin cậy của cache invalidation.
- Hành vi khi authorization server hoặc event bus không khả dụng.

## 13. Race condition giữa logout và request đang chạy

Logout là một thay đổi trạng thái có thể cạnh tranh với request API hoặc refresh đang diễn ra.

Ví dụ:

1. Browser gửi request refresh.
2. Người dùng bấm logout ở tab khác.
3. Server invalidate RP session và revoke refresh token.
4. Request refresh đang xử lý trả response thành công hoặc response đến muộn.
5. Client ghi token mới vào storage và phiên có thể được khôi phục ngoài ý muốn.

Biện pháp:

- Gắn token set với session generation/version.
- Khi logout, tăng generation hoặc đánh dấu session terminal trước khi xử lý response đến muộn.
- Serialize refresh operation theo token family.
- Không ghi token response nếu session đã bị logout.
- Nếu token mới đã được cấp, revoke token mới/token family theo policy.
- Không cho refresh tự tạo RP session mới.
- Dừng background task và request queue gắn với session.

Với API request đang chạy, cần xác định semantics: request đã được authorization trước logout có thể hoàn tất hay phải hủy? Các thao tác nhạy cảm nên kiểm tra session/grant state gần thời điểm commit hoặc dùng cơ chế transaction phù hợp.

## 14. Logout orchestration có tính lặp an toàn

Một quy trình logout đáng tin cậy nên điều phối các bước theo thứ tự và ghi trạng thái từng bước.

Ví dụ state machine:

    ACTIVE
      |
      | user requests logout
      v
    LOGOUT_STARTED
      |
      | invalidate local RP session
      v
    LOCAL_SESSION_ENDED
      |
      | revoke refresh token / grant
      v
    CREDENTIALS_REVOKED
      |
      | OP logout and/or propagation
      v
    PROPAGATION_PENDING
      |
      | resource servers acknowledge or TTL policy applies
      v
    LOGOUT_COMPLETED

Các trạng thái lỗi/retry có thể được thêm tùy kiến trúc. Không nên giữ local RP session hoạt động chỉ vì OP hoặc một resource server tạm thời không phản hồi. Có thể kết thúc local session ngay, sau đó tiếp tục retry các bước propagation/revocation và hiển thị trạng thái phù hợp.

### 14.1. Thứ tự ưu tiên

Một thứ tự thường hợp lý:

1. Đánh dấu local session không còn hoạt động.
2. Xóa cookie/client-side session state.
3. Ngăn refresh và background work dùng token set đó.
4. Gửi yêu cầu revoke refresh token/token family.
5. Thu hồi access token nếu authorization server hỗ trợ và policy yêu cầu.
6. Yêu cầu OP logout nếu người dùng chọn logout SSO.
7. Phát logout event tới gateway/API/RP liên quan.
8. Ghi audit và theo dõi các bước retry.

Thứ tự cụ thể có thể khác nếu giao thức hoặc kiến trúc có yêu cầu riêng. Nguyên tắc là local session phải bị vô hiệu hóa trước khi phụ thuộc vào các thành phần từ xa.

### 14.2. Idempotency

Người dùng có thể bấm logout nhiều lần, browser retry hoặc event được gửi lặp. Mỗi bước cần an toàn khi chạy lại:

- Invalidate session đã hết hạn vẫn trả trạng thái terminal.
- Revoke token đã revoke không làm khôi phục token.
- Xóa cookie nhiều lần không tạo session mới.
- Logout event trùng không làm vô hiệu nhầm session khác.
- Retry OP logout không dùng redirect URI không được đăng ký.

## 15. Runbook chẩn đoán theo triệu chứng

### Tình huống A: Reload trang vẫn hiện logged in

Kiểm tra theo thứ tự:

1. Browser còn gửi cookie phiên không?
2. Cookie có đúng tên, host/domain và path không?
3. Session record phía server đã bị invalidate chưa?
4. Các application instance có cùng session store không?
5. UI có đang hiển thị state cache cũ không?

Nếu cookie còn: kiểm tra Set-Cookie xóa cookie và phạm vi cookie. Nếu cookie đã mất nhưng server vẫn coi phiên hợp lệ, kiểm tra session identifier khác, bearer token riêng hoặc cơ chế auto-login.

### Tình huống B: Logout xong mở lại app thì tự đăng nhập

Kiểm tra:

1. RP local session đã kết thúc chưa?
2. OP SSO session còn không?
3. Ứng dụng có gọi end_session_endpoint không?
4. Authorization request mới có dùng prompt=none hoặc cơ chế silent authentication không?
5. OP có policy giữ SSO session cho các RP khác không?

Nếu local session đã kết thúc nhưng OP session còn, đây có thể là SSO behavior dự kiến. Nếu người dùng mong muốn logout toàn bộ SSO, cần flow logout tại OP và thông báo rõ phạm vi.

### Tình huống C: API vẫn trả 200 sau logout

Kiểm tra:

1. Request API có dùng access token cũ không?
2. Token có còn trước exp không?
3. Resource server xác minh JWT offline hay gọi introspection?
4. Nếu introspection, active hiện tại là gì và cache TTL bao lâu?
5. API có kiểm tra audience, scope và revoke state không?
6. API gateway có cache authorization decision không?

Nếu JWT còn hạn và API chỉ xác minh chữ ký/claims, hành vi có thể đúng với thiết kế hiện tại. Muốn revoke có hiệu lực sớm hơn, cần introspection, denylist, event propagation hoặc access token lifetime ngắn hơn.

### Tình huống D: API từ chối rồi vài giây sau lại chấp nhận

Kiểm tra:

- Refresh token có được dùng để lấy token mới không?
- Một tab hoặc thiết bị khác có token set riêng không?
- Request refresh đang chạy có trả token sau logout không?
- Token cache có trả lại token cũ hoặc token mới không?
- Một service có tạo session mới từ refresh response không?

Kiểm tra session generation/version và log refresh/revoke theo correlation ID. Không ghi token thật vào log.

### Tình huống E: Một thiết bị logout nhưng thiết bị khác vẫn gọi API

Xác định mong muốn là logout thiết bị hiện tại hay mọi thiết bị. Nếu logout một thiết bị, token family của thiết bị khác có thể vẫn hợp lệ theo policy. Nếu logout mọi thiết bị, cần tra cứu và thu hồi tất cả session/token family liên quan tới subject, không chỉ cookie hiện tại.

### Tình huống F: Back-channel logout đã gửi nhưng RP vẫn hoạt động

Kiểm tra:

- RP có nhận được request không?
- Logout Token có đúng issuer, audience và chữ ký không?
- Event claim có đúng không?
- sid/sub có khớp session index mà RP lưu không?
- Consumer có lỗi parse, retry hoặc dead-letter không?
- Session cache có được invalidate trên mọi instance không?

## 16. Bảng nguyên nhân gốc và cách xác minh

| Nguyên nhân | Dấu hiệu | Bằng chứng cần tìm | Khắc phục |
|---|---|---|---|
| Chỉ xóa UI state | Reload vẫn có session | Request sau logout còn cookie/session hợp lệ | Invalidate server-side session |
| Xóa sai cookie scope | Browser tiếp tục gửi cookie | Set-Cookie không khớp Domain/Path/host-only | Xóa đúng tên và phạm vi |
| RP session store chưa invalidate | Cookie cũ vẫn được chấp nhận | Session record vẫn ACTIVE | Invalidate record và đồng bộ cache |
| OP SSO session còn | Tự đăng nhập lại qua redirect | OP vẫn nhận diện browser session | RP-Initiated Logout nếu cần SSO logout |
| Refresh token chưa revoke | Access token mới được cấp sau logout | Token endpoint refresh thành công | Revoke token family/grant và chặn refresh |
| JWT access token còn hạn | API chấp nhận token cũ tới exp | JWT hợp lệ, API không kiểm tra revoke state | Short lifetime hoặc online revoke check |
| Introspection cache stale | API tiếp tục dùng active=true cũ | Cache timestamp/TTL vượt thời điểm revoke | Invalidate cache hoặc giảm TTL |
| Logout event không tới API | Một số instance vẫn chấp nhận | Event lag, consumer error, dead-letter | Retry, outbox và idempotent consumer |
| sid/sub mapping sai | Logout token hợp lệ nhưng không session nào bị xóa | Session index không khớp claim | Chuẩn hóa key theo issuer và subject/session |
| Refresh race | Token mới xuất hiện sau logout | Refresh response sau logout timestamp | Session generation và atomic update |
| Token cache dùng sai key | Token của resource khác được tái sử dụng | Cache key thiếu audience/scope/tenant | Phân tách cache theo ngữ cảnh quyền |
| API authorization cache stale | JWT/opaque token hợp lệ nhưng quyền cũ | Cached policy decision | Invalidate policy cache/version |

## 17. Thiết kế logout cho web, BFF và SPA

### 17.1. Web app/BFF

Browser giữ cookie phiên opaque; BFF giữ access token và refresh token phía server.

Logout cần:

- Invalidate RP session trong session store.
- Xóa cookie bằng phạm vi chính xác.
- Ngăn BFF lấy token set từ session đã kết thúc.
- Revoke refresh token/token family theo policy.
- Thu hồi access token nếu hỗ trợ và cần.
- Gọi OP logout nếu người dùng yêu cầu kết thúc SSO.
- Phát sự kiện tới service phụ thuộc session.

Không trả token về browser chỉ để xóa token bằng JavaScript nếu token vốn được giữ phía server.

### 17.2. SPA

SPA có thể giữ access token trong memory hoặc storage phù hợp. Logout cần:

- Xóa token khỏi memory và các storage được ứng dụng sử dụng.
- Xóa UI/session state và ngăn request queue gửi token cũ.
- Gửi refresh token tới revoke endpoint nếu SPA được phép và có giữ token đó.
- Xử lý tab khác qua BroadcastChannel hoặc cơ chế đồng bộ phù hợp, nhưng không coi thông điệp client-side là thay thế server revoke.
- Điều hướng tới OP logout nếu cần.

Nếu XSS đã xảy ra, attacker có thể đã sao chép token trước khi logout. Vì vậy logout không thay thế incident response và revoke credential bị lộ.

### 17.3. Browser-based app có nhiều tab

Một tab logout không tự xóa JavaScript memory của tab khác. Dùng cơ chế thông báo giữa tab để cập nhật UI và dừng request, đồng thời server-side session invalidation là nguồn quyết định cuối cùng.

Mọi tab phải xử lý 401/invalid session và không tự refresh bằng credential đã bị revoke.

## 18. Thiết kế logout cho native mobile

Native app có thể lưu refresh token trong secure storage và có nhiều tài khoản hoặc thiết bị.

Logout cần:

1. Đánh dấu local account/session đã logout.
2. Dừng background task, scheduled sync và request queue.
3. Xóa access/refresh token khỏi secure storage.
4. Gọi revocation endpoint khi còn kết nối và policy yêu cầu.
5. Xóa dữ liệu/cache gắn với account theo retention policy.
6. Nếu cần, mở external user-agent tới OP logout endpoint.
7. Xử lý callback logout và không khôi phục session cũ.

Nếu thiết bị offline, app vẫn phải kết thúc local session ngay. Ghi nhận pending revocation theo cách an toàn nếu có thể, nhưng không giữ app ở trạng thái authenticated chỉ vì chưa gọi được OP.

Khi thiết bị online trở lại, pending revoke cần được xử lý theo policy. Nếu refresh token đã bị xóa hoàn toàn trước khi revoke được gửi, thiết kế phải cân nhắc cách giữ credential đủ an toàn để hoàn tất thao tác hoặc dùng server-side device session management.

## 19. Logout cho service-to-service và workload

Workload thường không có browser session hoặc OP SSO session. Nó có thể có:

- Client credential hoặc workload identity.
- Access token cache.
- Refresh token nếu authorization server cấp.
- Long-running job đang dùng token.
- Connection pool hoặc downstream session riêng.

Khi thu hồi quyền workload:

- Vô hiệu hóa workload identity hoặc client credential theo policy.
- Revoke refresh token/token family nếu có.
- Chặn cấp token mới.
- Invalidate token cache.
- Thông báo tới resource server/gateway.
- Dừng hoặc giới hạn job đang chạy.
- Xoay secret/key nếu credential bị lộ.

Không giả định restart service sẽ thu hồi token đã phát hành. Resource server vẫn có thể chấp nhận token còn hiệu lực nếu không có kiểm tra revoke state.

## 20. Bảo mật khi thu thập bằng chứng chẩn đoán

Runbook cần dữ liệu đủ để nối sự kiện nhưng không thu thập bí mật.

Nên ghi:

- Correlation ID/trace ID.
- Client ID và issuer.
- Subject reference được pseudonymize khi phù hợp.
- Session reference dạng hash hoặc ID nội bộ không phải credential.
- sid, grant ID hoặc token family reference nếu được bảo vệ.
- Thời điểm logout, revoke request, revoke response và event delivery.
- Resource server và audience.
- Token expiry timestamp, không phải token value.
- Trạng thái introspection và cache age.
- Kết quả invalidation ở từng instance.

Không ghi:

- Authorization code.
- Access token hoặc refresh token nguyên vẹn.
- ID token/Logout Token nguyên vẹn.
- Session cookie hoặc session identifier đang hoạt động.
- PKCE code_verifier.
- Client secret, private key hoặc bearer credential.

Nếu cần phân tích JWT, chỉ dùng token thử nghiệm hoặc payload đã được loại bỏ chữ ký/credential và dữ liệu cá nhân theo quy trình an toàn. Không dán token production vào ticket, chat hoặc decoder công khai.

## 21. Định nghĩa tiêu chí logout thành công

Không nên dùng một tiêu chí mơ hồ như “đã chuyển về trang đăng xuất”. Hãy định nghĩa theo phạm vi:

| Phạm vi | Tiêu chí xác minh |
|---|---|
| Local RP logout | Cookie bị xóa và server từ chối RP session cũ |
| OP SSO logout | OP xác nhận/hoàn tất logout theo flow và session OP không còn được dùng để silent sign-in theo policy |
| Refresh token revoke | Refresh token cũ không thể cấp token mới |
| Access token revoke | Resource server từ chối token cũ trước hoặc tại thời điểm policy quy định |
| Device logout | Token/session gắn với thiết bị bị vô hiệu hóa và app xóa credential local |
| Global logout | Mọi RP/device/session/token family trong phạm vi đã định được xử lý hoặc báo rõ trạng thái propagation |

Nếu resource server chấp nhận JWT cho tới exp, tiêu chí access-token logout phải nêu rõ cửa sổ còn hiệu lực tối đa thay vì tuyên bố revoke tức thời.

## 22. Test matrix cho logout

| Kịch bản | Hành động | Kết quả mong đợi |
|---|---|---|
| Local RP logout | Logout rồi gửi lại cookie cũ | RP từ chối session cũ |
| Cookie scope mismatch | Tạo cookie cùng tên ở path/domain khác | Kiểm tra cookie thừa không còn xác thực được |
| OP SSO logout | RP-Initiated Logout rồi mở lại app | Không silent sign-in nếu policy yêu cầu kết thúc OP session |
| Chỉ revoke refresh token | Thử refresh bằng token cũ | Token endpoint từ chối |
| JWT access token còn hạn | Dùng token cũ gọi API ngay sau logout | Hành vi khớp chính sách TTL/revoke đã công bố |
| Introspection token | Revoke rồi introspect | active phản ánh trạng thái theo cache/propagation policy |
| Cache stale | Revoke trong lúc cache còn TTL | Invalidation event hoặc TTL giới hạn cửa sổ chấp nhận |
| Back-channel logout | Gửi Logout Token hợp lệ | RP invalidate đúng session theo sid/sub |
| Logout token sai issuer/audience | Gửi token không hợp lệ | RP từ chối và ghi audit an toàn |
| Duplicate logout event | Gửi cùng event nhiều lần | Consumer xử lý idempotent |
| Refresh/logout race | Refresh đang chạy thì logout | Token response đến muộn không khôi phục session |
| Multi-tab | Logout ở tab A, request ở tab B | Tab B nhận trạng thái hết phiên và dừng refresh |
| Multi-device | Logout một thiết bị | Chỉ phạm vi được chọn bị thu hồi |
| Global logout | Thu hồi mọi phiên theo user | Tất cả session/token family trong phạm vi được xử lý |
| Offline mobile logout | Thiết bị offline khi logout | Local session kết thúc ngay; pending revoke xử lý khi có kết nối |
| Workload revoke | Thu hồi workload identity | Không cấp token mới và resource server từ chối theo policy |

## 23. Checklist xử lý sự cố

- [ ] Ghi nhận chính xác biểu hiện “vẫn đăng nhập” và request còn thành công.
- [ ] Xác định RP session, OP session, access token, refresh token hay API cache đang còn hiệu lực.
- [ ] Kiểm tra cookie theo đúng tên, host/domain, path và thuộc tính.
- [ ] Xác nhận server-side RP session đã bị invalidate.
- [ ] Xác nhận mọi instance dùng cùng trạng thái session hoặc nhận invalidation.
- [ ] Xác định OP logout có được thực hiện hay chỉ local logout.
- [ ] Kiểm tra refresh token/token family và background refresh.
- [ ] Kiểm tra access token type, audience, expiry và validation mode.
- [ ] Nếu dùng introspection, kiểm tra active state và cache TTL.
- [ ] Nếu dùng JWT offline, xác định cửa sổ còn hiệu lực sau revoke.
- [ ] Kiểm tra Front-Channel/Back-Channel Logout và mapping sid/sub.
- [ ] Kiểm tra event delivery, retry, dead-letter và consumer lag.
- [ ] Kiểm tra race giữa refresh, request đang chạy và logout.
- [ ] Xác nhận logout không tạo lại RP session từ refresh response đến muộn.
- [ ] Kiểm tra token cache và authorization decision cache.
- [ ] Dùng correlation ID và reference đã bảo vệ; không thu thập token thật.
- [ ] Định nghĩa tiêu chí thành công theo từng phạm vi logout.
- [ ] Có test cho multi-tab, multi-device, offline mobile và multi-instance.

## 24. Bài tập thực hành

1. Người dùng logout khỏi RP nhưng khi quay lại vẫn được đăng nhập tự động. Vẽ chuỗi RP session, OP session và authorization request để tìm nguyên nhân.
2. Browser đã xóa cookie nhưng request API vẫn thành công bằng Bearer token. Liệt kê các bước xác minh phía resource server.
3. Refresh token cũ vẫn cấp access token mới sau logout. Thiết kế quy trình revoke và test xác minh.
4. API dùng JWT access token và chỉ xác minh chữ ký cùng exp. Vì sao token còn hạn vẫn được chấp nhận sau revoke? Đề xuất ba cách giảm cửa sổ này.
5. Authorization server revoke token nhưng API gateway cache introspection trong 10 phút. Tính cửa sổ chấp nhận tối đa theo thiết kế và đề xuất cải thiện.
6. OP gửi Back-Channel Logout Token hợp lệ nhưng RP không tìm thấy session. Những sai lệch mapping sid, sub, issuer hoặc client nào cần kiểm tra?
7. Refresh request bắt đầu trước logout nhưng response đến sau. Thiết kế session generation để không ghi token mới vào phiên đã kết thúc.
8. Người dùng chọn “Logout mọi thiết bị”. Xác định những session, token family, background task và API cache cần xử lý.
9. Một thiết bị mobile đang offline khi người dùng logout. Thiết kế local logout và pending revocation an toàn.
10. Viết tiêu chí nghiệm thu phân biệt local logout, OP logout, refresh-token revoke và access-token revoke.

## 25. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| RP session | Phiên đăng nhập tại ứng dụng relying party |
| OP SSO session | Phiên đăng nhập một lần tại OpenID Provider |
| RP-Initiated Logout | RP yêu cầu OP kết thúc phiên qua end_session_endpoint |
| Front-Channel Logout | Logout propagation qua browser/front channel |
| Back-Channel Logout | OP gửi Logout Token trực tiếp tới RP |
| Logout Token | JWT thông báo logout theo OIDC Back-Channel Logout |
| sid | Session identifier trong ngữ cảnh OIDC khi được sử dụng |
| Access token | Credential gọi resource server |
| Refresh token | Credential xin access token mới theo grant/policy |
| Token Revocation | Cơ chế yêu cầu authorization server thu hồi token theo RFC 7009 |
| Token Introspection | Cơ chế resource server hỏi trạng thái token theo RFC 7662 |
| Cache invalidation | Làm cache không còn dùng dữ liệu trạng thái cũ |
| Token family | Nhóm refresh token liên quan qua rotation/grant |
| Session generation | Phiên bản trạng thái dùng ngăn response cũ khôi phục session đã logout |
| Logout propagation | Truyền trạng thái logout tới các RP/API/service |
| Idempotency | Xử lý lặp một thao tác mà không tạo tác động sai |
| Confused deputy | Thành phần có quyền mạnh bị lợi dụng để vượt quyền caller |

Khi logout không hủy hết phiên hoặc quyền API, hãy tìm đúng trạng thái còn sống trước khi sửa. RP session, OP SSO session, refresh token, access token và cache của resource server có vòng đời riêng. Kết thúc local session trước, sau đó phối hợp OP logout, token revocation, logout propagation và cache invalidation theo policy. Cuối cùng xác minh bằng request sử dụng credential cũ và tiêu chí rõ ràng cho từng phạm vi logout; không kết luận thành công chỉ từ giao diện đã chuyển về trang đăng xuất.
