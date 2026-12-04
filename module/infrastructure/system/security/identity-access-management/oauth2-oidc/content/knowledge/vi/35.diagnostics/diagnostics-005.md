# State hoặc nonce không khớp

Lỗi `state` hoặc `nonce` không khớp thường xuất hiện ở callback sau khi người dùng đăng nhập qua OAuth 2.0 hoặc OpenID Connect. Ứng dụng đã tạo một giá trị ngẫu nhiên khi bắt đầu giao dịch, nhưng giá trị nhận lại không khớp với transaction đang chờ. Đây là kiểm tra bảo mật quan trọng: `state` ràng buộc authorization response với giao dịch mà client khởi tạo; OIDC `nonce` ràng buộc ID token với authentication request. Không nên tắt kiểm tra hoặc tự động chấp nhận callback để “sửa nhanh”.

Chẩn đoán đúng cần xác định giá trị nào sai, ở bước nào và transaction có còn thuộc đúng browser/session hay không. Các nguyên nhân thường gặp gồm cookie phiên không được gửi về callback, session store không nhất quán giữa nhiều instance, nhiều tab ghi đè transaction, callback bị replay, sai issuer/redirect URI, response mode không tương thích với cookie `SameSite`, lỗi encode/decode hoặc ứng dụng tạo nonce mới trước khi xác minh ID token. Một lỗi tương tự có thể là tấn công login CSRF, authorization response injection hoặc replay; vì vậy chỉ khôi phục luồng sau khi chứng minh được nguyên nhân.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho web, mobile và dịch vụ. Nội dung là hướng dẫn chẩn đoán giao thức và vận hành tổng quát; bỏ qua nội dung chỉ riêng Java, Spring hoặc Spring Security.

## 1. Phân biệt state và nonce trước khi chẩn đoán

Hai giá trị đều là chuỗi ngẫu nhiên, nhưng bảo vệ các phần khác nhau của luồng.

| Thuộc tính | OAuth `state` | OIDC `nonce` |
|---|---|---|
| Được tạo bởi | OAuth client/Relying Party | OIDC client/Relying Party |
| Được gửi ở đâu | Authorization request | Authentication request |
| Được trả về ở đâu | Authorization response (query/form_post hoặc response JWT theo profile) | Claim trong ID token |
| Thời điểm kiểm tra | Callback handler, trước khi tin response hoặc đổi code | Sau khi nhận và xác minh ID token, trước khi tạo phiên đăng nhập |
| Mục tiêu | Liên kết callback với transaction đã khởi tạo; chống CSRF/login CSRF và response injection | Liên kết ID token với authentication request; giảm nguy cơ ID token replay hoặc gắn nhầm response |
| Phạm vi lưu | Transaction store gắn với browser/session và issuer | Transaction store gắn với cùng authentication transaction |
| Khi không khớp | Từ chối callback; không đổi code hoặc tạo session | Từ chối ID token; không tạo session hoặc dùng claims |

PKCE là cơ chế thứ ba: `code_verifier` chứng minh bên đổi authorization code sở hữu verifier tương ứng với `code_challenge`. PKCE không thay thế `state` hoặc `nonce`.

```mermaid
flowchart TD
    A[Client bắt đầu login] --> B[Tạo state, PKCE verifier/challenge và OIDC nonce]
    B --> C[Lưu transaction gắn với browser/session]
    C --> D[Authorization request]
    D --> E[Authorization Server xác thực và consent]
    E --> F[Callback: code + state]
    F --> G{State khớp transaction?}
    G -- Không --> X[Từ chối callback, không đổi code]
    G -- Có --> H[Đổi code + PKCE verifier]
    H --> I[Nhận ID token]
    I --> J[Verify chữ ký, iss, aud, exp và claim]
    J --> K{Nonce khớp transaction?}
    K -- Không --> Y[Từ chối ID token, không tạo session]
    K -- Có --> L[Rotate session và hoàn tất login]
```

## 2. Biểu hiện thường gặp

Các thông báo có thể khác nhau theo thư viện và provider:

- `state mismatch`, `invalid state`, `state parameter missing`.
- `nonce mismatch`, `invalid nonce`, `nonce claim missing`.
- `correlation failed`, `authorization response does not match request`.
- Callback trả `400` hoặc `401`, quay lại trang login hoặc lặp redirect vô hạn.
- Người dùng đăng nhập thành công tại OP nhưng RP không tạo được phiên.
- Lỗi chỉ xảy ra trên Safari/mobile browser, trong môi trường nhiều instance hoặc khi mở nhiều tab.
- Lỗi xuất hiện sau khi thay cookie policy, domain, reverse proxy, callback route hoặc response mode.

Không dựa riêng vào thông báo hiển thị. Cần xác định chính xác lỗi phát sinh ở callback state validation, token exchange, ID token validation hay session creation. Một số thư viện gom các lỗi khác nhau thành thông báo “correlation failed”.

## 3. Luồng dữ liệu cần đối chiếu

Khi bắt đầu login, client tạo transaction chứa các dữ liệu liên quan. Tùy kiến trúc, transaction được lưu server-side hoặc trong cơ chế client-side được bảo vệ; với web/BFF, lưu server-side gắn với pre-auth session thường dễ kiểm soát hơn.

Một transaction logic có thể chứa:

```json
{
  "transaction_id": "tx_9d7a",
  "state_hash": "<hash-of-random-state>",
  "nonce_hash": "<hash-of-random-nonce>",
  "code_verifier_ref": "<server-side-secret-reference>",
  "issuer": "https://id.example.test",
  "redirect_uri": "https://app.example.test/oidc/callback",
  "browser_session_ref": "<pre-auth-session-reference>",
  "created_at": "2026-12-04T09:00:00Z",
  "expires_at": "2026-12-04T09:05:00Z",
  "status": "PENDING"
}
```

Đây là cấu trúc minh họa, không phải schema chuẩn. Không ghi state, nonce, verifier, authorization code, token hoặc cookie thô vào log. Có thể lưu hash/fingerprint để tra cứu, nhưng phải bảo đảm cách so sánh và quản lý secret phù hợp.

Khi callback đến, cần đối chiếu:

1. Callback có đúng endpoint và response mode đã cấu hình không?
2. Browser có gửi cookie/session binding đã tạo transaction không?
3. `state` có tồn tại, đúng transaction, chưa hết hạn và chưa được tiêu thụ không?
4. Transaction có thuộc issuer, client và redirect URI đã chọn không?
5. PKCE verifier có phải verifier được tạo cho transaction đó không?
6. Sau token exchange, ID token có hợp lệ và `nonce` có khớp không?
7. Session mới có được tạo sau khi tất cả xác minh thành công không?

## 4. Chẩn đoán state mismatch theo thứ tự

### Bước 1: Xác định callback có thực sự thuộc một lần login vừa bắt đầu

Kiểm tra có transaction `PENDING` được tạo trước thời điểm callback hay không. Nếu không có, callback có thể là unsolicited response, callback replay, người dùng mở URL cũ hoặc transaction store đã mất dữ liệu.

Không tự tạo transaction mới từ `state` nhận trong callback. `state` phải được tìm trong transaction đã lưu trước đó; callback không được quyền tự khai báo giá trị được tin cậy.

### Bước 2: Kiểm tra cookie/session binding

Với BFF hoặc server-side session, transaction thường gắn với pre-auth session. Kiểm tra cookie phiên có được gửi ở callback hay không, cookie có đúng host/path/domain, có bị đổi ID giữa lúc redirect và callback, hoặc có bị browser chặn vì `SameSite` không.

Nếu callback dùng top-level GET, `SameSite=Lax` thường tương thích hơn `Strict`. Nếu dùng `response_mode=form_post`, callback là cross-site POST; cookie `Lax` có thể không được gửi trong một số browser. Không hạ `SameSite` ngay lập tức để sửa lỗi. Xác minh response mode, cookie requirements, CSRF strategy và browser behavior trước khi điều chỉnh.

### Bước 3: Kiểm tra transaction store và nhiều instance

Nếu login bắt đầu ở instance A nhưng callback được route đến instance B, B phải đọc được cùng transaction. Nếu transaction chỉ nằm trong memory của A, state sẽ không được tìm thấy.

Kiểm tra:

- Session/transaction store có dùng chung và có consistency phù hợp không?
- TTL transaction có quá ngắn hoặc bị xóa sớm không?
- Serialization/deserialization có làm mất state, issuer hoặc session binding không?
- Có race khi callback đồng thời hoặc request cleanup chạy không?
- Sticky session có bị thay đổi khi scale/deploy không?
- Clock giữa các instance có lệch làm transaction bị coi là hết hạn không?

Sticky session có thể che triệu chứng nhưng không thay thế shared session/transaction store nếu hệ thống cần hoạt động nhiều instance.

### Bước 4: Kiểm tra nhiều tab và nhiều giao dịch đồng thời

Nếu ứng dụng chỉ lưu một `state`/nonce trong một cookie hoặc một biến session duy nhất, tab thứ hai có thể ghi đè transaction của tab thứ nhất. Khi callback của tab đầu quay về, state không còn khớp.

Mỗi lần login phải có transaction riêng, được tra cứu bằng state ngẫu nhiên và gắn với browser session. Không dùng một key cố định như `oauth_state` cho mọi tab nếu thao tác ghi mới ghi đè dữ liệu cũ. Việc tiêu thụ transaction phải nguyên tử để callback lặp không xử lý hai lần.

### Bước 5: Kiểm tra encode/decode và callback parameters

So sánh giá trị theo đúng chuỗi bytes/encoding mà ứng dụng đã lưu và nhận. Các lỗi có thể đến từ:

- URL encoding/decoding hai lần.
- Dấu `+` bị diễn giải thành khoảng trắng trong form encoding.
- Cắt chuỗi, trim hoặc thay đổi chữ hoa/thường.
- Parser chọn nhầm giá trị khi query có tham số trùng lặp.
- Framework hoặc proxy rewrite query/form body.
- Callback nhận đồng thời query và form parameters nhưng code lấy sai nguồn.

State là giá trị opaque; không tự chuẩn hóa nội dung hoặc giải mã theo quy tắc nghiệp vụ. Nếu có nhiều giá trị `state`, từ chối response mơ hồ thay vì chọn một giá trị tùy ý.

### Bước 6: Kiểm tra issuer và callback routing

Trong multi-issuer, transaction cần lưu issuer đã chọn. Callback phải được xác minh với issuer tương ứng, và code phải được đổi tại token endpoint của đúng issuer. Kiểm tra reverse proxy có đổi scheme/host/path khiến callback URI hoặc route khác cấu hình không.

Không lấy issuer từ callback hoặc token chưa xác minh để tự động chọn discovery/token endpoint. Kiểm tra `iss` trong authorization response theo RFC 9207 khi được hỗ trợ/yêu cầu; nếu dùng JARM, xác minh JWT response theo profile trước khi đọc code/state.

## 5. Chẩn đoán nonce mismatch

Nonce được kiểm tra trong ID token sau khi token response đã nhận. Nếu nonce mismatch, không được tạo session dựa trên subject/email của ID token đó.

Các nguyên nhân thường gặp:

- Client tạo nonce cho transaction A nhưng callback/token response thuộc transaction B.
- Nhiều tab ghi đè nonce trong một slot dùng chung.
- Nonce được tạo lại trước khi xác minh ID token thay vì lấy từ transaction gốc.
- Transaction store bị mất hoặc session binding đổi sau redirect.
- ID token được phát hành cho authentication request khác hoặc bị replay.
- Client nhầm nonce của một lần refresh/re-authentication với nonce của login hiện tại.
- Parser/serializer làm thay đổi giá trị nonce.
- Ứng dụng nhận ID token từ một issuer/client khác với transaction.

### Quy trình kiểm tra nonce

1. Xác minh ID token chữ ký theo key của issuer tin cậy.
2. Kiểm tra `iss`, `aud`, `exp` và `azp` khi áp dụng.
3. Tìm transaction đã tạo authentication request và lấy nonce mong đợi từ đó.
4. So sánh chính xác claim `nonce` trong ID token với nonce của transaction.
5. Kiểm tra transaction có đúng browser/session, issuer và client không.
6. Từ chối token nếu nonce thiếu hoặc không khớp khi request đã gửi nonce và profile yêu cầu kiểm tra.
7. Không dùng claim `sub`, `email` hoặc `email_verified` từ token không qua validation để tạo/liên kết account.

Nonce không phải một giá trị cố định cho toàn ứng dụng. Mỗi authentication request cần nonce ngẫu nhiên riêng, đủ khó đoán và được lưu cho đúng transaction.

## 6. Các lỗi thiết kế dễ tạo mismatch

| Lỗi | Triệu chứng | Cách sửa đúng |
|---|---|---|
| Một state dùng chung cho mọi login | Tab/session ghi đè nhau | Tạo state riêng và transaction riêng cho từng lần login. |
| Transaction chỉ lưu trong memory của một instance | Callback sang instance khác không tìm thấy state | Dùng shared transaction/session store hoặc bảo đảm routing theo thiết kế có kiểm soát. |
| Cookie không gửi về callback | Không tìm thấy browser session binding | Kiểm tra domain/path/SameSite/response mode/HTTPS. |
| Dùng `SameSite=Strict` không phù hợp | Callback cross-site thiếu cookie | Chọn cookie policy theo response mode và bổ sung CSRF controls cần thiết. |
| Dùng `form_post` nhưng không kiểm thử cookie | State/session mismatch chỉ ở POST callback | Kiểm thử browser và thiết kế cookie/CSRF theo form_post. |
| State bị encode/decode hai lần | Giá trị nhận khác giá trị đã lưu | Dùng parser chuẩn, giữ state opaque và so sánh chính xác. |
| Nonce tạo lại ở callback | ID token nonce không khớp | Lấy nonce mong đợi từ transaction ban đầu. |
| Transaction hết hạn quá sớm | Login chậm bị từ chối | Đặt TTL theo UX/provider latency nhưng vẫn ngắn và hữu hạn. |
| Cleanup xóa transaction đang xử lý | Callback hợp lệ thất bại ngẫu nhiên | Dùng trạng thái/lock/atomic consume và TTL đủ. |
| Callback được xử lý hai lần | Lần hai báo state mismatch hoặc code already used | One-time transaction và idempotent handling an toàn; không chấp nhận replay. |
| Issuer/redirect URI bị thay đổi | Response không gắn với transaction | Lưu issuer/redirect URI từ lúc bắt đầu và so khớp. |
| Dùng token của client khác | Audience/nonce/issuer không khớp | Tách client registration và validator theo issuer/client. |

## 7. Log và telemetry đủ để chẩn đoán mà không lộ bí mật

Không log raw `state`, `nonce`, `code_verifier`, authorization code, access token, refresh token, ID token hoặc cookie session. Các giá trị này có thể giúp liên kết hoặc replay giao dịch.

Nên ghi event an toàn:

```json
{
  "event": "oidc_callback_validation_failed",
  "request_id": "req-4d8c",
  "transaction_ref": "tx_9d7a",
  "issuer_alias": "corp-idp",
  "client_id": "web-portal",
  "stage": "state_session_binding",
  "reason_code": "BROWSER_SESSION_MISMATCH",
  "response_mode": "query",
  "instance": "auth-edge-02",
  "timestamp": "2026-12-04T09:02:11Z"
}
```

Các trường hữu ích:

- Request/correlation ID nội bộ.
- Transaction reference ngẫu nhiên không phải state/nonce thô.
- Issuer alias và client ID đã phân loại.
- Stage lỗi: transaction lookup, state compare, session binding, issuer check, token exchange, ID token validation hoặc nonce compare.
- Reason code không nhạy cảm.
- Response mode, route/instance, browser family ở mức cần thiết.
- Transaction age, TTL remaining và trạng thái pending/consumed.

Không ghi payload JWT hoặc query callback đầy đủ. Nếu cần đối chiếu sự kiện, có thể dùng fingerprint có keyed HMAC với key log riêng và quyền truy cập hạn chế; không dùng hash yếu/không khóa của giá trị entropy thấp.

## 8. Không “sửa” bằng cách bỏ kiểm tra

Các cách xử lý nguy hiểm:

- Tắt state validation vì callback “thỉnh thoảng” thất bại.
- Bỏ qua nonce mismatch và vẫn tạo session từ ID token.
- Dùng state cố định hoặc nonce cố định để tránh lỗi.
- Chấp nhận callback không có transaction pending.
- Tự động tạo transaction mới từ state nhận trong callback.
- Nếu state sai thì thử tìm user theo email rồi đăng nhập.
- Nếu PKCE exchange thất bại thì đổi code mà không có verifier.
- Chấp nhận issuer hoặc redirect URI bất kỳ để tránh lỗi môi trường.
- Ghi token/state/nonce thô vào log để debug production.

Các cách này làm mất kiểm soát correlation và có thể mở đường login CSRF, authorization response injection, replay hoặc account confusion. Nếu không xác định được nguyên nhân, dừng login transaction và yêu cầu người dùng bắt đầu lại; bảo vệ tài khoản quan trọng hơn việc tự động hoàn tất callback không thể xác minh.

## 9. Cách phục hồi an toàn cho người dùng

Khi transaction không thể xác minh:

1. Không tạo session authenticated.
2. Đánh dấu transaction lỗi/consumed theo policy để không thử lại response không tin cậy.
3. Xóa verifier/nonce/state và dữ liệu tạm khi an toàn.
4. Hiển thị thông báo chung, không tiết lộ claim/token hoặc chi tiết nội bộ.
5. Cho phép bắt đầu login mới với transaction và state/nonce mới.
6. Nếu lỗi lặp lại, cung cấp correlation ID để hỗ trợ tra cứu log an toàn.
7. Nếu có dấu hiệu response injection hoặc session compromise, tăng mức cảnh báo và xem xét revoke phiên liên quan.

Không giữ một callback thất bại để tự động replay sau khi sửa cấu hình. Người dùng nên bắt đầu transaction mới, trừ khi provider có cơ chế resume an toàn được tài liệu hóa.

## 10. Quy trình chẩn đoán theo lớp

```mermaid
flowchart TD
    A[Callback hoặc ID token validation thất bại] --> B{Lỗi state hay nonce?}
    B -- State --> C{Có transaction pending?}
    C -- Không --> D[Kiểm tra unsolicited callback, replay, TTL và transaction store]
    C -- Có --> E{Browser/session binding khớp?}
    E -- Không --> F[Kiểm tra cookie, SameSite, domain/path, proxy và multi-instance]
    E -- Có --> G[Kiểm tra state encoding, duplicate parameters, issuer và one-time consume]
    B -- Nonce --> H[Trước hết xác minh ID token]
    H --> I{ID token hợp lệ?}
    I -- Không --> J[Từ chối token; kiểm tra issuer, key, audience, expiry]
    I -- Có --> K{Nonce khớp transaction gốc?}
    K -- Không --> L[Kiểm tra multi-tab, transaction overwrite, nonce lifecycle và replay]
    K -- Có --> M[Tiếp tục session creation sau session rotation]
    D --> N[Khởi tạo login mới sau khi xử lý nguyên nhân]
    F --> N
    G --> N
    J --> N
    L --> N
```

## 11. Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Callback có state đúng, transaction pending và session binding đúng | Chấp nhận bước callback và tiếp tục code exchange. |
| Callback thiếu state | Từ chối; không tạo session. |
| State không khớp transaction | Từ chối; ghi reason code an toàn. |
| State từ browser A được gửi ở browser B | Từ chối do session binding mismatch. |
| Callback không có transaction pending | Từ chối unsolicited response. |
| Transaction hết TTL | Từ chối và yêu cầu login mới. |
| Callback được gửi lại sau khi transaction consumed | Từ chối replay. |
| Hai tab login đồng thời | Mỗi tab có transaction riêng; callback không ghi đè nhau. |
| Callback được route sang instance khác | Instance khác đọc được transaction nhất quán hoặc từ chối an toàn nếu store unavailable. |
| Cookie bị browser chặn do SameSite | Không bỏ state validation; chẩn đoán cookie/response mode. |
| `form_post` callback trên browser mục tiêu | Cookie/CSRF context hoạt động theo thiết kế đã kiểm thử. |
| State có ký tự cần URL encoding | Round-trip không đổi giá trị opaque. |
| Query có hai tham số state | Từ chối response mơ hồ. |
| Issuer callback khác issuer transaction | Từ chối; không gửi code đến token endpoint sai. |
| ID token chữ ký sai nhưng nonce đúng | Từ chối ID token; nonce không cứu được chữ ký sai. |
| ID token hợp lệ nhưng nonce sai | Từ chối; không tạo session. |
| Nonce của tab A được dùng cho ID token tab B | Từ chối. |
| ID token thiếu nonce dù request đã gửi nonce | Từ chối theo OIDC validation. |
| Log khi state/nonce mismatch | Không có raw state, nonce, code, token hoặc cookie. |

## 12. Checklist khắc phục

- [ ] Xác định chính xác lỗi xảy ra ở state validation hay nonce validation.
- [ ] Mỗi login transaction có state, PKCE verifier và OIDC nonce riêng khi dùng OIDC.
- [ ] Transaction gắn với browser/pre-auth session, issuer, client và redirect URI.
- [ ] Transaction có TTL hữu hạn, trạng thái pending/consumed và atomic consume.
- [ ] Cookie được gửi đúng callback theo response mode; SameSite/domain/path/Secure được kiểm tra.
- [ ] Session/transaction store hoạt động nhất quán qua mọi instance và region liên quan.
- [ ] Nhiều tab không ghi đè state/nonce của nhau.
- [ ] Parser giữ nguyên giá trị opaque; duplicate/malformed callback parameters bị từ chối.
- [ ] Issuer và redirect URI được so khớp với transaction đã lưu.
- [ ] PKCE verifier được lấy từ đúng transaction; không tái sử dụng.
- [ ] ID token được xác minh đầy đủ trước khi kiểm tra nonce hoặc dùng claims.
- [ ] Nonce được so với giá trị của authentication request ban đầu, không tạo lại ở callback.
- [ ] Callback replay/unsolicited response bị từ chối.
- [ ] Log có stage/reason code/correlation ID nhưng không có credential thô.
- [ ] Không có đường tắt tắt state/nonce validation hoặc fallback sang email matching.
- [ ] Session ID được rotate sau khi login thành công; session cũ bị vô hiệu hóa.

## 13. Ghi nhớ

State mismatch và nonce mismatch là dấu hiệu transaction correlation bị đứt, không phải kiểm tra có thể bỏ qua. `state` được kiểm tra tại callback và phải khớp transaction pending gắn với đúng browser/session; PKCE bảo vệ code exchange; OIDC `nonce` được kiểm tra trong ID token đã xác minh để liên kết token với authentication request. Hãy kiểm tra transaction store, cookie/SameSite, multi-instance, nhiều tab, TTL, encoding, issuer và callback routing theo thứ tự. Không tạo transaction từ callback, không dùng state/nonce cố định, không chấp nhận unsolicited response và không log giá trị thô. Khi không chứng minh được callback thuộc đúng transaction, từ chối giao dịch và yêu cầu login mới. Sau khi xác minh thành công, tạo session mới và rotate session ID.

## Tài liệu chuẩn tham khảo

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, mục 10.12 Cross-Site Request Forgery.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OpenID Connect Core 1.0 — Authentication Request, `state`, `nonce` và ID Token Validation.
- RFC 9207 — *OAuth 2.0 Authorization Server Issuer Identification*.
- RFC 9110 — *HTTP Semantics*, redirect và request semantics.
- OWASP Cheat Sheet Series — Cross-Site Request Forgery Prevention, Session Management và Authentication.
