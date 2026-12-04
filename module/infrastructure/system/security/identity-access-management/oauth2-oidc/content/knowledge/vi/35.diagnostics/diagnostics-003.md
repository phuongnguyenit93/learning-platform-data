# Invalid_grant do code, PKCE, refresh hoặc thời gian

`invalid_grant` là lỗi tại token endpoint cho biết authorization grant hoặc credential dùng trong grant không còn hợp lệ theo trạng thái và chính sách của Authorization Server (AS). Lỗi thường gặp khi đổi authorization code hoặc refresh token. Nguyên nhân có thể là code hết hạn/đã dùng, code không thuộc client hiện tại, redirect URI không khớp, PKCE verifier sai, refresh token đã bị rotation/revoke, token family bị phát hiện reuse, grant hết idle/absolute lifetime hoặc tài khoản/consent không còn được phép.

Không nên chẩn đoán `invalid_grant` bằng cách thử lại cùng request liên tục. Authorization code thường chỉ dùng một lần; refresh token rotation cũng có thể tiêu thụ token cũ ngay cả khi client không nhận được response. Retry mù có thể biến một lỗi mạng thành reuse detection và làm cả token family bị thu hồi. Cần xác định request thuộc authorization-code grant hay refresh-token grant, đối chiếu transaction/token lifecycle và thời gian ở cả client lẫn AS, sau đó chọn cách phục hồi phù hợp.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, bài này hướng dẫn điều tra `invalid_grant` trong OAuth 2.0/OIDC, tập trung vào authorization code, PKCE, refresh token và thời gian. Nội dung áp dụng chung cho web, mobile, BFF và service; không phụ thuộc Java, Spring hay Spring Security.

## 1. `invalid_grant` có nghĩa gì?

Theo OAuth 2.0, `invalid_grant` cho biết authorization grant hoặc refresh token được cung cấp không hợp lệ, hết hạn, bị thu hồi, không khớp redirect URI hoặc được cấp cho client khác. Provider có thể dùng lỗi này cho nhiều tình huống khác nhau để không tiết lộ quá nhiều thông tin về trạng thái credential.

Vì vậy, `invalid_grant` là một **triệu chứng tổng hợp**, không phải chẩn đoán nguyên nhân. Không thể kết luận PKCE sai chỉ từ mã lỗi; cũng không thể kết luận refresh token bị thu hồi nếu chưa biết loại grant và request context.

Các nhóm nguyên nhân thường gặp:

| Nhóm | Ví dụ | Nơi cần điều tra |
|---|---|---|
| Authorization code | Code hết hạn, đã đổi trước đó, sai client hoặc không thuộc transaction hiện tại | Authorization transaction, token endpoint và client callback |
| Redirect URI | Giá trị gửi khi đổi code khác giá trị trong authorization request/registration | Client config, URL encoding và AS registration |
| PKCE | Verifier sai, bị cắt, encode sai hoặc lấy từ transaction khác | Sinh/lưu verifier, callback state và token request |
| Refresh token | Token hết hạn, revoked, rotated hoặc dùng lại predecessor | Token family, refresh store và concurrency |
| Grant/consent/account | User revoke consent, account disable, grant bị admin thu hồi | AS grant state, IdP/provisioning events |
| Thời gian | Code/refresh token hết lifetime, assertion hoặc proof có `iat` sai, clock lệch | Đồng hồ client, AS, cache và claim timestamps |
| Client context | Token/code được cấp cho client khác hoặc sai tenant/issuer | Client ID, issuer, environment và token binding |

Provider có thể trả `invalid_request`, `invalid_client`, `unauthorized_client` hoặc lỗi riêng thay cho một số trường hợp. Cần căn cứ vào giao thức, response thực tế và tài liệu của provider, không hard-code một mapping duy nhất cho mọi AS.

## 2. Bắt đầu bằng việc xác định grant đang lỗi

Trước khi kiểm tra code hay token, xác định request thất bại là loại nào. Hai tình huống phổ biến có vòng đời rất khác nhau.

### Authorization Code Grant

Client gửi `grant_type=authorization_code`, `code`, `redirect_uri` nếu được yêu cầu, `client_id`/client authentication phù hợp và `code_verifier` nếu dùng PKCE. Code được phát hành cho một authorization transaction và thường chỉ được đổi một lần.

### Refresh Token Grant

Client gửi `grant_type=refresh_token` và refresh token hiện tại cùng client authentication nếu có. Nếu AS dùng rotation, token hiện tại có thể bị tiêu thụ và thay bằng successor. Token cũ không còn là credential hợp lệ sau khi rotation thành công.

| Dấu hiệu | Điều tra trước tiên |
|---|---|
| Lỗi ngay sau callback đăng nhập | Code, state/transaction, redirect URI, PKCE và client binding |
| Đăng nhập lần đầu thành công, lỗi sau vài phút/giờ | Refresh token, rotation, idle/absolute lifetime và concurrency |
| Chỉ xảy ra ở một thiết bị hoặc sau restore backup | Token storage, stale refresh token, clock và nhiều process dùng chung token |
| Chỉ xảy ra sau khi triển khai phiên bản mới | PKCE encoding, redirect URI, client registration, token store migration |
| Chỉ xảy ra sau account disable/consent change | Grant state và sự kiện thu hồi |
| Lỗi xuất hiện sau timeout mạng | Có thể request đầu đã được xử lý; kiểm tra code/token đã bị tiêu thụ chưa |

Không thử đổi cùng authorization code bằng refresh grant hoặc gửi refresh token đến resource server. Mỗi credential chỉ được dùng đúng endpoint và grant type.

## 3. Quy trình chẩn đoán tổng quát

Thực hiện theo thứ tự để tránh phá hủy thêm bằng chứng hoặc làm token family bị thu hồi do retry.

1. Ghi nhận thời điểm, issuer/environment, client ID, loại grant, endpoint và correlation ID.
2. Xác định request có phải lần đầu hay là retry sau timeout; kiểm tra request có thể đã được AS xử lý không.
3. Phân loại authorization-code grant hay refresh-token grant.
4. Đối chiếu client registration, redirect URI, issuer, token endpoint và client authentication method.
5. Với code grant, kiểm tra transaction, code one-time/expiry và PKCE verifier.
6. Với refresh grant, kiểm tra token family, rotation predecessor/successor, reuse detection và concurrency.
7. Đối chiếu thời gian AS, client và các claim/assertion liên quan; phân biệt clock của client với clock dùng để xác minh token.
8. Kiểm tra account, consent, grant và policy có thay đổi không.
9. Chọn cách phục hồi: tạo authorization transaction mới, yêu cầu đăng nhập lại, hoặc khôi phục token store theo quy trình được hỗ trợ.
10. Ghi kết luận và bằng chứng đã redacted; không ghi code, verifier, refresh token hay access token thô.

```mermaid
flowchart TD
    A[Token endpoint trả invalid_grant] --> B{Grant type?}
    B -- authorization_code --> C[Kiểm tra code transaction và expiry]
    C --> D[Kiểm tra redirect URI và client binding]
    D --> E[Kiểm tra PKCE verifier và callback state]
    E --> F{Có thể code đã được đổi?}
    F -- Có --> G[Không retry code; tạo authorization flow mới]
    F -- Không --> H[Đối chiếu request/AS logs và clock]
    B -- refresh_token --> I[Kiểm tra token family và trạng thái refresh]
    I --> J[Kiểm tra rotation/reuse/concurrency]
    J --> K[Kiểm tra idle/absolute expiry, revoke, consent]
    K --> L{Successor còn được lưu?}
    L -- Có --> M[Đối chiếu token store và request đang chờ]
    L -- Không --> N[Theo semantics AS: authorization mới]
    H --> O[Chốt nguyên nhân và biện pháp]
    G --> O
    M --> O
    N --> O
```

## 4. Authorization code hết hạn

Authorization code là credential ngắn hạn được AS phát hành sau khi người dùng hoàn tất authorization. Code thường có các ràng buộc:

- Được cấp cho một client cụ thể.
- Gắn với redirect URI của authorization request.
- Gắn với PKCE challenge nếu client dùng PKCE.
- Có thời hạn ngắn.
- Chỉ được đổi một lần.

`invalid_grant` có thể xuất hiện nếu client chờ quá lâu mới gọi token endpoint, người dùng quay lại callback cũ, code đã được xử lý bởi một request trước hoặc code thuộc một transaction khác.

### Nguyên nhân thường gặp

- Người dùng mở callback cũ từ browser history hoặc nhấn refresh trang callback.
- Ứng dụng xử lý cùng deep link/callback hai lần.
- SPA mở nhiều tab và callback bị gửi đến nhiều handler.
- Mobile app bị hệ điều hành khởi chạy lại rồi xử lý lại cùng app link.
- BFF nhận callback, đổi code thành công nhưng response về browser bị lỗi; người dùng reload callback.
- Hệ thống retry token request sau timeout dù AS đã tiêu thụ code.
- Code được lưu trong queue hoặc job rồi xử lý sau thời hạn.

### Cách xử lý

- Xem code là one-time credential; không retry code cũ sau khi không rõ trạng thái.
- Dùng transaction state để đánh dấu callback đang xử lý/đã xử lý theo thao tác nguyên tử.
- Khi code chắc chắn hết hạn hoặc đã dùng, bắt đầu authorization flow mới.
- Làm sạch callback URL sau khi xử lý để giảm việc người dùng vô tình mở lại code cũ.
- Không log authorization code để “debug cho dễ”.

Nếu token request timeout sau khi gửi code, client không thể tự kết luận AS chưa xử lý. Hãy kiểm tra trạng thái qua telemetry/correlation ID nếu provider cung cấp; nếu không có cách xác nhận, xử lý theo semantics an toàn và khởi tạo flow mới thay vì thử lại code nhiều lần.

## 5. Authorization code đã được sử dụng

AS phải bảo đảm code chỉ được tiêu thụ một lần. Trong triển khai phân tán, việc đánh dấu code đã dùng phải nguyên tử: hai token request đồng thời không được cùng đổi thành công một code.

Một số lỗi triển khai ở client:

- Callback handler được đăng ký hai lần.
- Frontend và backend cùng cố đổi một code.
- Reverse proxy retry POST token request.
- HTTP client retry tự động khi kết nối bị reset.
- Người dùng mở cùng callback ở hai tab.
- Background task và foreground process cùng xử lý một deep link.

Biện pháp:

- Chọn một thành phần duy nhất chịu trách nhiệm đổi code.
- Dùng transaction state có trạng thái `PENDING`, `EXCHANGING`, `COMPLETED` hoặc tương đương.
- Chuyển `PENDING` sang `EXCHANGING` bằng thao tác compare-and-set/atomic update.
- Từ chối callback đã được tiêu thụ.
- Tắt retry tự động cho token request chứa one-time authorization code, trừ khi provider định nghĩa cơ chế idempotency cụ thể.
- Kiểm thử callback trùng, hai tab, app link lặp và timeout sau khi AS đã nhận request.

## 6. Redirect URI không khớp

Khi đổi code, client phải dùng redirect URI phù hợp với authorization request và client registration. Sai khác nhỏ cũng có thể khiến AS từ chối grant.

Những khác biệt thường gặp:

- `https` so với `http`.
- Host hoặc subdomain khác.
- Port khác, kể cả port mặc định được biểu diễn khác theo quy tắc so khớp của provider.
- Path khác hoặc dấu `/` cuối khác.
- Chữ hoa/chữ thường ở phần URI mà provider so khớp phân biệt.
- Percent-encoding hoặc thứ tự/biểu diễn ký tự khác.
- Custom URI scheme khác giữa build debug và release.
- Callback URI của staging bị gửi đến token endpoint production.

Không tự chuẩn hóa URI theo cách phỏng đoán. So sánh giá trị được đăng ký và giá trị thực gửi theo quy tắc AS. Dùng redirect URI chính xác từ cấu hình client và cùng giá trị đã dùng ở authorization request khi giao thức yêu cầu.

### Kiểm tra an toàn

- Kiểm tra client ID, issuer và environment.
- Kiểm tra redirect URI tại authorization request và token request đã redacted.
- Không mở wildcard redirect URI rộng để “sửa nhanh”.
- Không thay redirect URI bằng input do người dùng gửi.
- Với native app, kiểm tra claimed HTTPS link/custom scheme đúng registration.

## 7. PKCE verifier sai hoặc không khớp

PKCE ràng buộc authorization code với client đã khởi tạo giao dịch. Client tạo `code_verifier`, tính `code_challenge` rồi gửi challenge trong authorization request. Khi đổi code, client gửi lại verifier gốc. AS tính challenge từ verifier và so sánh với giá trị đã lưu.

Với `S256`:

```text
code_challenge = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))
```

Verifier phải được sinh ngẫu nhiên, có entropy cao và tuân theo cú pháp RFC 7636 (43–128 ký tự trong tập ký tự unreserved). `S256` là phương thức nên dùng; không hạ xuống `plain` để né lỗi encoding.

### Nguyên nhân PKCE mismatch

- Verifier bị tạo mới khi callback thay vì lấy verifier của transaction ban đầu.
- Verifier bị ghi đè khi người dùng mở một lần đăng nhập thứ hai.
- Nhiều tab dùng chung một storage key, làm transaction A lấy verifier của transaction B.
- Verifier bị cắt do giới hạn field, cookie, database hoặc URL.
- Verifier bị encode/decode hai lần hoặc bị biến đổi bởi form encoding.
- Client tính SHA-256 trên chuỗi Unicode khác với ASCII byte sequence theo chuẩn.
- Base64URL bị padding hoặc dùng bảng chữ cái Base64 thông thường.
- Client gửi `code_challenge_method` không khớp cách đã tính challenge.
- Verifier thuộc client/build/environment khác.
- Code và verifier không cùng transaction sau restore/resume app.

### Cách kiểm tra PKCE

1. Xác định transaction ID nội bộ và state tương ứng, không dựa vào code thô.
2. Kiểm tra verifier được tạo trước authorization redirect và lưu trong transaction đó.
3. Kiểm tra độ dài/ký tự verifier bằng metadata hoặc test harness; không in verifier ra log.
4. Kiểm tra challenge method là `S256`.
5. Tính challenge độc lập trong môi trường test bằng cùng input byte sequence.
6. So sánh challenge đã gửi với challenge AS ghi nhận nếu AS có telemetry an toàn.
7. Kiểm tra request token endpoint gửi verifier của đúng transaction.

Không log verifier hoặc hash có thể giúp khôi phục/đối chiếu credential ngoài môi trường kiểm thử được kiểm soát. Ưu tiên log transaction ID, challenge fingerprint đã bảo vệ và kết quả validation.

## 8. State và transaction bị lệch

`state` không phải PKCE verifier. Nó liên kết authorization response với request đã khởi tạo và giúp phòng CSRF/login mix-up. Nếu ứng dụng nhận callback có state không khớp hoặc không còn transaction, không được tiếp tục đổi code.

Nguyên nhân thường gặp:

- Cookie/storage transaction bị xóa trước callback.
- Người dùng bắt đầu nhiều flow và state bị ghi đè.
- Callback đến tab/process khác không có transaction context.
- Ứng dụng dùng một state tĩnh cho mọi lần đăng nhập.
- Redirect qua domain khác làm mất storage/cookie cần thiết.
- Callback cũ được mở lại sau khi transaction đã hoàn tất.

State mismatch thường nên được phát hiện trước token request. Nếu vẫn gọi token endpoint và nhận `invalid_grant`, kiểm tra cả state/transaction lifecycle; đừng chỉ nhìn lỗi cuối cùng. Sinh state mới cho mỗi flow, lưu transaction có thời hạn và tiêu thụ callback một lần.

## 9. Client ID, issuer và môi trường không khớp

Authorization code được cấp cho client và AS cụ thể. Code từ staging không thể đổi tại token endpoint production; code của client A không được client B đổi. Những lỗi cấu hình này thường xuất hiện sau khi đổi client registration, domain hoặc deployment environment.

Kiểm tra:

- `issuer` trong discovery metadata đúng môi trường.
- Authorization endpoint và token endpoint thuộc cùng issuer/environment.
- `client_id` trong authorization request và token request nhất quán.
- Client authentication method đúng registration.
- Code được tạo bởi cùng AS đang nhận token request.
- Redirect URI thuộc đúng client registration.
- Không dùng code từ tenant/realm khác.

Nếu client authentication sai, AS thường có thể trả `invalid_client` thay vì `invalid_grant`, nhưng provider có thể có cách xử lý riêng. Ghi lại error code thực tế và không đổi hàng loạt client credential khi chưa xác định nguyên nhân.

## 10. Refresh token hết hạn hoặc bị thu hồi

Refresh token có thể hết hiệu lực vì:

- Idle lifetime đã hết do không được sử dụng trong thời gian quy định.
- Absolute lifetime đã hết dù token được refresh thường xuyên.
- Người dùng hoặc admin revoke grant/consent.
- Tài khoản bị disable, deprovision hoặc risk policy thu hồi phiên.
- Client registration hoặc credential bị thu hồi.
- Refresh token bị thay thế do rotation; token cũ được gửi lại.
- AS thu hồi token family sau khi phát hiện reuse hoặc compromise.
- Token được dùng ở issuer/client/environment khác.

Không giả định refresh token sống mãi hoặc được cấp cho mọi client. Kiểm tra policy theo client type và provider. Khi token không còn hợp lệ, client thường cần bắt đầu authorization flow mới để xin grant mới; không tìm cách bỏ qua kiểm tra expiry hoặc đổi token bằng client ID khác.

## 11. Refresh token rotation và reuse detection

Với rotation, mỗi lần refresh thành công, AS cấp successor và làm predecessor không còn hợp lệ. Dùng lại predecessor có thể là dấu hiệu token bị sao chép.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    C->>AS: Refresh bằng RT-1
    AS->>AS: Tiêu thụ RT-1, tạo RT-2
    AS-->>C: Access token mới + RT-2
    C->>C: Lưu RT-2 nguyên tử
    Note over C,AS: RT-1 đã bị thay thế
    C->>AS: Request khác dùng lại RT-1
    AS->>AS: Phát hiện reuse
    AS-->>C: invalid_grant / từ chối theo policy
    AS->>AS: Có thể thu hồi token family
```

Nếu nhận `invalid_grant` khi refresh, kiểm tra predecessor/successor và reuse event trước khi cấp lại credential. Một lần refresh thất bại có thể là dấu hiệu compromise, không chỉ là lỗi tạm thời.

### Trạng thái token family cần theo dõi

| Trạng thái | Ý nghĩa |
|---|---|
| Current/active | Token hiện tại có thể dùng để refresh |
| Rotated/consumed | Token đã được dùng và có successor |
| Reused | Token đã tiêu thụ được gửi lại |
| Revoked | AS đã thu hồi token hoặc family theo policy |
| Expired | Idle/absolute lifetime đã hết |

Client không nhất thiết nhìn thấy toàn bộ trạng thái này. AS logs/management API mới là nguồn có thẩm quyền. Không lưu token thô trong ticket để nhờ người khác điều tra.

## 12. Refresh race: nhiều request dùng chung một token

Ứng dụng có thể phát sinh nhiều request đồng thời khi access token gần hết hạn. Nếu tất cả cùng refresh bằng RT-1, AS có thể xử lý request đầu và phát RT-2; request thứ hai vẫn gửi RT-1 và bị xem là reuse.

Các nguyên nhân:

- Nhiều tab SPA cùng refresh.
- Nhiều thread/process BFF cùng lấy token từ session store.
- Mobile foreground và background worker chạy đồng thời.
- Job retry và request người dùng dùng chung refresh token.
- Token store cập nhật chậm hoặc nhiều replica đọc bản cũ.

Biện pháp:

- Dùng single-flight refresh theo session/token family.
- Dùng distributed lock hoặc atomic compare-and-swap nếu nhiều instance chia sẻ token.
- Cập nhật access token và refresh token successor nguyên tử.
- Các request khác chờ kết quả refresh hiện tại.
- Không gửi predecessor sau khi đã lưu successor.
- Có telemetry phân biệt duplicate refresh do concurrency với reuse từ thiết bị khác nếu AS cung cấp.

Không mở rộng grace period tùy tiện. Nếu provider hỗ trợ retry grace window, ghi rõ thời gian, semantics và tác động; vẫn phải bảo vệ token family.

## 13. Timeout khi refresh: AS có thể đã tiêu thụ token

Một trường hợp khó là client gửi refresh request, AS xử lý thành công và rotation RT-1 thành RT-2, nhưng response bị mất do mạng hoặc client timeout. Client chỉ còn RT-1. Khi retry, AS có thể trả `invalid_grant` vì RT-1 đã bị tiêu thụ.

Đây là lý do không thể mặc định token endpoint refresh là idempotent. Cần:

- Không bật HTTP automatic retry cho refresh request nếu chưa có semantics idempotency được provider xác nhận.
- Dùng correlation ID để tra cứu server-side logs.
- Dùng cơ chế idempotency/recovery nếu AS hỗ trợ rõ ràng.
- Nếu không thể khôi phục successor, yêu cầu authorization mới theo policy.
- Xóa/đánh dấu stale token cũ sau khi xác định trạng thái; không tiếp tục thử vô hạn.

Một số provider có grace period hoặc cơ chế reuse handling riêng. Không suy đoán hành vi; xác minh tài liệu và test trên môi trường được phép.

## 14. Thời gian: phân biệt bốn loại vấn đề

“Lỗi thời gian” có thể chỉ nhiều điều khác nhau. Cần phân biệt:

1. **Credential expiry:** authorization code hoặc refresh token đã hết lifetime do AS quản lý.
2. **JWT claim time:** resource server từ chối token vì `exp`, `nbf` hoặc `iat` không hợp lệ.
3. **Client assertion/DPoP proof time:** AS/resource server từ chối JWT assertion hoặc proof vì `iat` quá cũ/quá xa trong tương lai hoặc nonce hết hạn.
4. **Clock skew:** đồng hồ client, AS, API hoặc node cache lệch nhau, làm các phép kiểm tra thời gian không thống nhất.

Không phải mọi lỗi thời gian đều xuất hiện dưới `invalid_grant`. JWT access token hết hạn khi gọi API thường tạo lỗi token/API như `invalid_token`; DPoP proof có thể tạo `invalid_dpop_proof` hoặc challenge nonce; client assertion có thể tạo lỗi xác thực client. Provider có thể ánh xạ khác nhau, vì vậy phải xác định endpoint và credential đang bị kiểm tra.

## 15. Authorization code và thời hạn

Authorization code được AS quản lý. Đồng hồ client thường không quyết định code còn hợp lệ hay không; AS kiểm tra thời điểm phát hành/expiry trong kho của nó. Tuy nhiên, client có thể làm code hết hạn bằng cách chờ quá lâu trước khi đổi hoặc retry callback muộn.

Điều tra:

- Thời điểm AS phát hành code và thời điểm token endpoint nhận request.
- Code có được gửi đến đúng AS/issuer không.
- Code có được tiêu thụ bởi request trước đó không.
- Callback có bị queue, người dùng bỏ dở hoặc browser restore không.
- Có proxy/retry nào làm request token đến trễ hoặc gửi hai lần không.
- AS có clock/time service bất thường không.

Không yêu cầu client tự tính code expiry từ đồng hồ local nếu AS không công bố thời hạn. Hãy dùng response/error và telemetry của AS; tạo flow mới khi code đã cũ hoặc trạng thái không xác định.

## 16. JWT `iat`, `nbf`, `exp` và clock skew

JWT có thể chứa:

- `iat`: thời điểm phát hành.
- `nbf`: thời điểm trước đó token/assertion/proof chưa được chấp nhận.
- `exp`: thời điểm hết hạn.

Verifier cần kiểm tra claim thời gian theo profile. Clock skew nhỏ có thể được cho phép để xử lý sai lệch vài giây, nhưng không được dùng skew rộng để che đồng hồ sai hoặc kéo dài credential.

Các bước điều tra:

1. Lấy thời gian UTC từ AS, client, resource server và node proxy/cache.
2. So sánh offset với nguồn thời gian chuẩn của môi trường.
3. Kiểm tra `iat`, `nbf`, `exp` trong token/assertion/proof đã được redacted hoặc trong test fixture.
4. Kiểm tra cấu hình clock skew ở verifier.
5. Kiểm tra token có được phát hành ở một node nhưng xác minh tại node khác lệch giờ không.
6. Đồng bộ NTP/time service và theo dõi drift.
7. Dùng monotonic clock cho timeout/deadline trong tiến trình.

Không chỉnh `exp` hoặc `iat` trong token đã ký. Không bỏ kiểm tra thời gian để “sửa” lỗi; token sai thời hạn cần được cấp lại bằng flow hợp lệ.

## 17. Client assertion và DPoP proof có thể gặp lỗi thời gian

Một confidential client có thể dùng `private_key_jwt` để xác thực ở token endpoint. Assertion thường có `iss`, `sub`, `aud`, `iat`, `exp` và `jti`. Nếu `aud` sai, assertion quá cũ hoặc `iat` nằm quá xa trong tương lai, AS có thể từ chối client authentication. Lỗi có thể là `invalid_client` hoặc provider-specific chứ không nhất thiết `invalid_grant`.

DPoP proof cũng có `iat`, `jti`, `htm`, `htu` và có thể có `nonce`. Nếu client clock lệch, proof có thể bị xem là quá cũ hoặc ở tương lai. Server có thể trả `use_dpop_nonce` để yêu cầu proof mới; client phải tạo proof mới với `jti` mới và nonce hiện hành.

Kiểm tra:

- Đồng hồ client/workload được đồng bộ.
- Assertion/proof được tạo ngay trước request, không tái sử dụng.
- `aud` đúng endpoint đang gọi.
- `iat` và `exp` nằm trong khoảng được AS chấp nhận.
- `jti` duy nhất và replay cache không bị sai lệch giữa node.
- Nonce gắn với đúng AS/resource server.

## 18. Phân biệt lỗi giao thức với lỗi mạng

Timeout, DNS, TLS handshake, connection reset và HTTP 5xx không tự động có nghĩa grant không hợp lệ. Ngược lại, một request timeout có thể đã được AS xử lý trước khi kết nối bị ngắt.

| Kết quả quan sát | Cách diễn giải | Hành động |
|---|---|---|
| HTTP 400 + `invalid_grant` | AS từ chối grant/credential theo semantics của provider | Điều tra code/refresh/PKCE/lifetime/revocation |
| HTTP 400 + `invalid_client` | Client authentication hoặc registration có vấn đề | Kiểm tra client auth method, credential và registration |
| HTTP 400 + `invalid_request` | Tham số thiếu/sai hoặc request không hợp lệ | Kiểm tra form encoding, grant type và required parameters |
| HTTP 401/403 từ API | Có thể token/API authorization không hợp lệ hoặc thiếu quyền | Kiểm tra access token, audience, scope và policy API |
| Timeout/connection reset | Không biết AS đã xử lý hay chưa | Không retry mù one-time credential; tra correlation ID |
| HTTP 429 | Rate limit | Backoff theo `Retry-After`, không tạo nhiều request song song |
| HTTP 5xx | Lỗi dịch vụ tạm thời hoặc trạng thái chưa rõ | Retry có kiểm soát theo semantics; lưu ý one-time grant |
| TLS/certificate error | Kết nối hoặc trust store sai | Sửa TLS trust/config; không tắt certificate validation |

Không dùng retry policy chung cho mọi POST. Token request có authorization code hoặc refresh token rotation cần chính sách riêng.

## 19. Kiểm tra dữ liệu gửi đến token endpoint

Với authorization code, request thường gồm:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=web-client&
code=REDACTED_CODE&
redirect_uri=https%3A%2F%2Fapp.example.org%2Fcallback&
code_verifier=REDACTED_VERIFIER
```

Với refresh token:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
client_id=web-client&
refresh_token=REDACTED_REFRESH_TOKEN
```

Đây là ví dụ rút gọn; confidential client cần client authentication theo registration. Khi điều tra, kiểm tra tên tham số và encoding, nhưng chỉ dùng dữ liệu đã redacted. Không sao chép code/verifier/refresh token thật vào ticket, chat hoặc log.

### Những lỗi form encoding thường gặp

- Body được gửi dưới JSON trong khi endpoint yêu cầu `application/x-www-form-urlencoded`.
- `+` bị hiểu thành dấu cách do form encoding.
- Percent-encoding bị áp dụng hai lần.
- `code_verifier` bị trim hoặc normalize.
- `redirect_uri` bị encode sai hoặc khác giá trị đã đăng ký.
- `grant_type` sai chính tả hoặc bị ghi đè.
- Token store gửi nhầm refresh token của user/client khác.

Kiểm tra raw request trong môi trường test bằng giá trị giả. Production telemetry chỉ nên ghi tên tham số, độ dài/format đã kiểm soát và correlation ID, không ghi credential.

## 20. Dữ liệu cần thu thập khi điều tra

Một ticket chẩn đoán hữu ích nên có:

| Trường | Ví dụ/ghi chú |
|---|---|
| Thời điểm | UTC timestamp và timezone nguồn |
| Environment | dev/staging/production và region |
| Issuer | URL issuer đã cấu hình |
| Client ID | Định danh client, không phải secret |
| Grant type | `authorization_code` hoặc `refresh_token` |
| Endpoint | Token endpoint đã gọi |
| Correlation/request ID | ID từ client và AS nếu có |
| Lần thử | Lần đầu, retry, callback replay hay refresh concurrent |
| Transaction ID | ID nội bộ, không phải authorization code |
| Redirect URI fingerprint | Giá trị đã redacted/fingerprint để đối chiếu |
| PKCE method | `S256`; không ghi verifier |
| Token lifecycle | Token family state/successor ID đã bảo vệ nếu AS cung cấp |
| Clock offset | Offset giữa client, AS và API |
| Response | HTTP status, OAuth error code, error description đã lọc |
| Thay đổi gần đây | Client config, SDK, proxy, AS policy hoặc deployment |

Không thu thập authorization code, access token, refresh token, ID token, client secret, private key, PKCE verifier hoặc session cookie thô. Nếu cần liên kết một token với log, dùng fingerprint một chiều hoặc internal ID do AS cung cấp.

## 21. Các nguyên nhân và cách khắc phục theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Đăng nhập vừa xong đã `invalid_grant` | Code đã dùng, code hết hạn, redirect URI sai, verifier sai | Kiểm tra transaction, one-time handling, redirect và PKCE |
| Chỉ lỗi trên callback reload | Code bị đổi ở lần đầu, callback replay | Đánh dấu callback consumed; khởi tạo flow mới |
| Chỉ lỗi khi nhiều tab | State/verifier bị ghi đè hoặc code đổi hai lần | Lưu transaction riêng theo state/tab và single handler |
| Chỉ lỗi sau khi app resume | Transaction cũ, verifier mất hoặc callback trùng | Lưu transaction an toàn có expiry; từ chối callback stale |
| Refresh lỗi sau deployment | Token store migration, client ID/issuer thay đổi | Kiểm tra mapping, environment và token family |
| Refresh lỗi ngẫu nhiên dưới tải | Concurrent refresh hoặc nhiều replica | Single-flight/distributed lock và atomic update |
| Refresh lỗi sau timeout | AS đã rotate nhưng response bị mất | Tra AS logs; không retry predecessor mù; authorization mới nếu cần |
| Refresh lỗi sau nhiều ngày không dùng | Idle expiry | Yêu cầu đăng nhập/authorization mới |
| Refresh lỗi sau thời gian cố định | Absolute lifetime | Xác thực lại theo policy |
| Refresh lỗi sau revoke/logout/admin action | Grant/token family bị thu hồi | Xác minh event và yêu cầu cấp grant mới khi phù hợp |
| Lỗi sau khi đổi email | Mapping/account linking sai hoặc account policy thay đổi | Dùng issuer + subject, không dùng email làm khóa |
| Lỗi sau IdP migration | Issuer/subject/client registration thay đổi | Thực hiện identity migration có kiểm chứng |
| Lỗi client assertion/DPoP | `iat`, `exp`, `aud`, nonce hoặc clock sai | Điều tra assertion/proof riêng; không gán mọi lỗi cho refresh |

## 22. Phục hồi an toàn

Sau khi xác định credential không còn hợp lệ, cách phục hồi thường là tạo credential mới qua giao thức chuẩn, không cố “sửa” credential cũ.

### Với authorization code

- Hủy transaction cũ.
- Xóa verifier/state/nonce tạm của transaction đã hết hạn hoặc bị tiêu thụ.
- Bắt đầu Authorization Code Flow mới với state, nonce và PKCE verifier mới.
- Nếu OIDC, xác minh ID token mới trước khi tạo phiên.

### Với refresh token

- Nếu AS xác nhận token hết hạn/revoked/reused, dừng dùng token đó.
- Xóa token stale khỏi storage theo policy.
- Nếu token family bị thu hồi, yêu cầu người dùng xác thực/consent lại theo policy.
- Nếu là workload, thực hiện client authentication/credential issuance theo quy trình workload; không giả lập user login.
- Thông báo người dùng khi cần và ghi audit.

### Khi trạng thái chưa rõ sau timeout

- Không chạy nhiều retry song song.
- Kiểm tra correlation ID và server-side audit nếu có.
- Nếu không thể biết predecessor đã bị tiêu thụ chưa, xử lý theo semantics an toàn của provider.
- Không khôi phục token cũ từ backup một cách tự động nếu rotation có thể đã xảy ra sau thời điểm backup.

## 23. Những cách “sửa nhanh” không an toàn

- Không tắt PKCE hoặc hạ từ `S256` xuống `plain` chỉ để login chạy lại.
- Không kéo dài authorization code hoặc refresh token lifetime tùy tiện.
- Không tắt kiểm tra redirect URI hoặc dùng wildcard rộng.
- Không cho phép đổi code nhiều lần.
- Không bỏ reuse detection vì client refresh concurrent; hãy sửa điều phối client.
- Không tắt kiểm tra `exp`, `nbf`, issuer hoặc audience để tránh lỗi clock.
- Không gửi refresh token qua query string hoặc đến resource server.
- Không log token/verifier để so sánh thủ công.
- Không chấp nhận ID token làm access token.
- Không dùng client secret nhúng trong SPA/mobile để né lỗi public-client configuration.

Những thay đổi này làm giảm bảo vệ OAuth/OIDC và có thể che nguyên nhân gốc. Nếu cần ngoại lệ, phải có đánh giá rủi ro, phạm vi, owner và thời hạn; không biến workaround thành cấu hình mặc định.

## 24. Checklist điều tra `invalid_grant`

### Xác định request

- Đã xác định grant type là `authorization_code` hay `refresh_token` chưa?
- Đã xác định issuer, environment, client ID và token endpoint chưa?
- Request có phải retry sau timeout hoặc callback replay không?
- Có correlation ID để tra AS logs không?

### Authorization code

- Code còn trong transaction và chưa bị tiêu thụ chưa?
- Callback có được xử lý một lần không?
- Redirect URI có khớp chính xác authorization request/registration không?
- Client ID/issuer/environment có nhất quán không?
- Token request có đúng `grant_type` và form encoding không?
- Nếu có PKCE, verifier có thuộc đúng transaction và challenge method là `S256` không?
- Có proxy/HTTP client tự retry POST token request không?

### Refresh token

- Token có còn active, chưa hết idle/absolute lifetime và chưa revoke không?
- Có rotation không; token gửi lên là current successor hay predecessor?
- Có reuse detection event hoặc token family revocation không?
- Có nhiều tab/thread/process/device refresh đồng thời không?
- Token store có cập nhật successor nguyên tử không?
- Có timeout khiến response successor bị mất không?
- Token có thuộc đúng client, issuer, tenant và sender key không?

### Thời gian và trạng thái

- Đồng hồ client, AS và API có được đồng bộ không?
- Có clock skew cấu hình quá rộng hoặc quá chặt không?
- `iat`, `nbf`, `exp` của JWT/assertion/proof có hợp lệ không?
- Account, consent, grant hoặc client registration có vừa bị thay đổi không?
- Có event logout/deprovisioning/device revoke nào xảy ra không?

### Bảo vệ bằng chứng

- Log có redacted code, verifier, refresh token và access token không?
- Ticket chỉ chứa correlation ID, transaction ID và fingerprint an toàn không?
- Đã tránh retry mù hoặc khôi phục token stale chưa?
- Biện pháp phục hồi có tạo authorization transaction mới khi credential cũ không còn hợp lệ không?

## 25. Ma trận kiểm thử phòng ngừa

| Kịch bản kiểm thử | Kết quả mong đợi |
|---|---|
| Authorization code hợp lệ, dùng lần đầu | Token endpoint cấp token theo policy |
| Dùng lại authorization code | AS từ chối; không cấp token lần hai |
| Code hết hạn | AS từ chối; client tạo flow mới |
| Code của client khác | AS từ chối |
| Redirect URI khác giá trị đã đăng ký | AS từ chối |
| PKCE verifier đúng | AS chấp nhận nếu các kiểm tra khác đạt |
| PKCE verifier sai/thiếu | AS từ chối token request |
| Verifier của transaction khác | Client/AS từ chối; không tạo phiên |
| Callback state sai hoặc transaction đã consumed | Client từ chối trước khi đổi code |
| Refresh token hiện tại | AS cấp token mới theo rotation policy |
| Refresh token predecessor đã rotate | AS từ chối và áp dụng reuse policy |
| Hai refresh request đồng thời | Client coordination ngăn gửi predecessor lặp |
| Response refresh bị mất | Client không retry mù; xử lý theo semantics provider |
| Refresh token hết idle/absolute lifetime | AS từ chối |
| Refresh token đã revoke/consent thu hồi | AS từ chối |
| Client assertion `iat` quá xa hoặc `aud` sai | AS từ chối client authentication |
| DPoP proof hết hạn/nonce sai | Server từ chối hoặc yêu cầu nonce mới theo profile |
| Đồng hồ node lệch | Monitoring phát hiện; verifier áp dụng skew policy |
| HTTP client tự retry token POST | Test xác nhận retry bị tắt hoặc có cơ chế idempotency được hỗ trợ |

## 26. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 – RFC 6749:** định nghĩa `invalid_grant`, authorization code grant và refresh token grant.
- **Proof Key for Code Exchange (PKCE) – RFC 7636:** sinh verifier/challenge và xác minh code binding.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** refresh token rotation, replay detection và bảo vệ public client.
- **OpenID Connect Core 1.0:** state, nonce, ID token và xác minh authentication response.
- **OAuth 2.0 Token Revocation – RFC 7009:** thu hồi refresh/access token.
- **OAuth 2.0 Token Introspection – RFC 7662:** kiểm tra trạng thái token.
- **OAuth 2.0 Demonstrating Proof of Possession (DPoP) – RFC 9449:** proof, nonce, `iat`, `jti` và sender constraint.
- **JWT – RFC 7519:** claim thời gian `iat`, `nbf`, `exp` và `jti`.

`invalid_grant` cần được điều tra theo đúng loại grant và vòng đời credential. Với authorization code, tập trung vào one-time use, expiry, client/redirect binding, transaction và PKCE. Với refresh token, tập trung vào rotation, reuse detection, concurrency, idle/absolute lifetime và revocation. Với lỗi thời gian, phân biệt expiry do AS quản lý với claim JWT/assertion/proof và clock skew. Khi trạng thái credential không còn chắc chắn, hãy khởi tạo flow hợp lệ mới theo policy; không retry mù, tắt kiểm tra hoặc làm lộ token để tìm nguyên nhân.
