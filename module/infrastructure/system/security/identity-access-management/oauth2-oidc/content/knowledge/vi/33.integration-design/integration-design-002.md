# Lập bảng endpoint, issuer, audience, scope và redirect

## Mục tiêu bài học

Sau bài học, người học có thể lập một integration inventory cho hệ thống OAuth 2.0/OpenID Connect; xác định endpoint nào thuộc issuer nào và được thành phần nào sử dụng; phân biệt issuer với audience; ánh xạ scope đến resource server và hành động; quản lý redirect URI theo từng client; đồng thời kiểm tra tính nhất quán của cấu hình giữa authorization server, ứng dụng web/mobile, API và môi trường triển khai.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi tìm hiểu authorization code, PKCE, scope, access token và ID token. Người học tiếp tục xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung bài học là thiết kế tích hợp OAuth2/OIDC ở mức giao thức và kiến trúc chung; bỏ qua nội dung chỉ riêng Java, Spring hoặc Spring Security.

## Vì sao cần một bảng tích hợp?

Một hệ thống thực tế thường có nhiều ứng dụng, API, tenant và môi trường. Mỗi thành phần có thể sử dụng issuer, endpoint, audience, scope và redirect URI khác nhau. Nếu các giá trị này chỉ nằm rải rác trong source code, biến môi trường hoặc tài liệu triển khai, nhóm phát triển khó phát hiện cấu hình lệch nhau.

Một bảng tích hợp giúp trả lời các câu hỏi quan trọng:

- Ứng dụng tin issuer nào và lấy Discovery metadata từ đâu?
- Authorization endpoint và token endpoint nào được dùng cho luồng đăng nhập?
- API nào là resource server và access token phải có audience nào?
- Scope nào cấp quyền cho từng hành động API?
- Redirect URI nào được đăng ký cho từng client và môi trường?
- Thành phần nào được phép gọi UserInfo, introspection, revocation hoặc end-session endpoint?
- Ai sở hữu từng cấu hình, cách thay đổi và kiểm thử ra sao?

Mục tiêu không chỉ là ghi lại URL. Bảng phải thể hiện quan hệ tin cậy và mục đích sử dụng của từng giá trị để tránh gửi token đến sai endpoint, chấp nhận sai audience hoặc chuyển authorization response đến một ứng dụng không được phép.

## Phân biệt các khái niệm nền tảng

| Khái niệm | Ý nghĩa | Câu hỏi cần trả lời khi thiết kế |
|---|---|---|
| Issuer (`iss`) | Định danh authorization server/OpenID Provider phát hành token. | Thành phần nào được tin cậy để phát hành token? |
| Discovery metadata | Tài liệu công bố thông tin issuer và các endpoint/capability. | Metadata được lấy từ đâu và issuer có khớp cấu hình tin cậy không? |
| Endpoint | URL thực hiện một chức năng giao thức như authorization, token, JWKS hoặc UserInfo. | Ai gọi endpoint, dùng phương thức nào và gửi loại credential nào? |
| Audience (`aud`) | Đối tượng nhận token được phát hành. | Resource server/client nào được phép chấp nhận token này? |
| Scope | Quyền hoặc phạm vi truy cập được yêu cầu/cấp cho client. | Client cần hành động nào trên resource nào? |
| Redirect URI | Địa chỉ authorization server chuyển authorization response về client. | Callback nào được đăng ký và thành phần nào xử lý callback? |
| Client ID | Định danh ứng dụng đã đăng ký với authorization server. | Ứng dụng nào đang thực hiện authorization request? |

Các giá trị này liên quan nhưng không thay thế nhau. Issuer cho biết token đến từ ai; audience cho biết token dành cho ai; scope mô tả quyền; redirect URI xác định nơi trả authorization response. Một token có chữ ký hợp lệ vẫn phải bị từ chối nếu issuer, audience, scope hoặc profile không phù hợp với API đang xử lý.

## Issuer là gốc cấu hình tin cậy

Issuer thường được biểu diễn bằng một URI, ví dụ:

```text
https://identity.example.com/tenant-a
```

Ứng dụng phải lấy issuer từ cấu hình tin cậy hoặc registry tenant đã được quản trị. Không lấy issuer tùy ý từ query parameter, request header, payload JWT chưa xác minh hoặc dữ liệu do người dùng gửi.

Khi sử dụng OIDC Discovery, client lấy metadata từ Discovery URL được xây dựng theo issuer đã cấu hình. Metadata phải công bố trường `issuer` khớp chính xác issuer tin cậy. Không chỉ so sánh hostname hoặc prefix vì các path khác nhau có thể đại diện cho issuer/tenant khác nhau.

Ví dụ metadata minh họa:

```json
{
  "issuer": "https://identity.example.com/tenant-a",
  "authorization_endpoint": "https://identity.example.com/tenant-a/authorize",
  "token_endpoint": "https://identity.example.com/tenant-a/token",
  "jwks_uri": "https://identity.example.com/tenant-a/keys",
  "userinfo_endpoint": "https://identity.example.com/tenant-a/userinfo",
  "revocation_endpoint": "https://identity.example.com/tenant-a/revoke",
  "introspection_endpoint": "https://identity.example.com/tenant-a/introspect",
  "end_session_endpoint": "https://identity.example.com/tenant-a/logout"
}
```

Đây là ví dụ rút gọn; không phải mọi OP đều công bố tất cả endpoint. Một số endpoint thuộc OAuth Authorization Server Metadata, một số thuộc OIDC Discovery hoặc extension/profile riêng. Client chỉ sử dụng endpoint được công bố và hỗ trợ theo đúng metadata/profile của provider.

### Những thuộc tính cần ghi cho issuer

- Issuer URI chính xác, bao gồm scheme, host, port nếu có và path.
- Tenant/realm tương ứng và môi trường sử dụng.
- Discovery URL hoặc cách lấy metadata theo chuẩn provider.
- Chủ sở hữu cấu hình và quy trình phê duyệt thay đổi.
- Danh sách client được phép dùng issuer.
- Các thuật toán ký và loại token được chấp nhận theo policy.
- Quy trình thay issuer, di chuyển tenant và xử lý issuer cũ.

Không dùng chung issuer production với môi trường thử nghiệm nếu provider hỗ trợ tách riêng. Cấu hình issuer sai có thể khiến ứng dụng tin nhầm danh tính hoặc chấp nhận token từ môi trường không đáng tin.

## Phân loại endpoint theo chức năng

Endpoint nên được ghi thành từng dòng riêng, có caller, mục đích, credential và yêu cầu xác minh.

| Endpoint | Ai thường gọi? | Mục đích | Dữ liệu/credential chính |
|---|---|---|---|
| Authorization endpoint | Browser/system user-agent thông qua client | Bắt đầu authorization hoặc OIDC authentication. | `client_id`, `redirect_uri`, `response_type`, `scope`, `state`, PKCE parameters, OIDC `nonce` khi cần. |
| Token endpoint | Client | Đổi authorization code, refresh token hoặc thực hiện grant được hỗ trợ. | Grant parameters, client authentication nếu cần, PKCE verifier hoặc refresh token, DPoP proof nếu dùng. |
| JWKS URI | OIDC client/resource server | Lấy public key để xác minh chữ ký token. | HTTP request đến nguồn khóa tin cậy; không gửi token secret trong URL. |
| UserInfo endpoint | OIDC client | Lấy claim người dùng theo access token. | Access token có scope phù hợp. |
| Revocation endpoint | OAuth client | Yêu cầu thu hồi token theo cơ chế server hỗ trợ. | Token cần thu hồi và client authentication theo policy. |
| Introspection endpoint | Resource server hoặc thành phần được cấp quyền | Kiểm tra trạng thái token opaque hoặc token theo policy. | Token cần introspect và xác thực client gọi endpoint. |
| Device Authorization endpoint | Device/CLI client | Tạo giao dịch Device Authorization Grant. | `client_id` và scope/resource được phép. |
| End-session endpoint | User-agent được RP điều hướng đến | Yêu cầu OP kết thúc phiên SSO theo RP-Initiated Logout. | `id_token_hint`, `post_logout_redirect_uri`, `state` và tham số được hỗ trợ. |
| PAR endpoint | Client | Đẩy authorization request lên server và nhận request URI. | Authorization parameters và client authentication theo profile. |
| Registration endpoint | Client/administrative automation | Đăng ký hoặc quản lý client nếu OP hỗ trợ Dynamic Client Registration. | Metadata đăng ký và credential/quyền quản trị phù hợp. |

Không phải mọi hệ thống đều cần mọi endpoint. Ví dụ, ứng dụng chỉ dùng Authorization Code Flow có thể không cần Device Authorization endpoint; resource server dùng JWT local validation có thể không gọi introspection cho mỗi request. Bảng phải phản ánh kiến trúc thực tế, không sao chép một danh sách endpoint mặc định rồi giả định tất cả đều hoạt động.

## Lập endpoint inventory

Một endpoint inventory nên có tối thiểu các cột sau:

| Cột | Nội dung |
|---|---|
| `environment` | `dev`, `staging`, `production` hoặc tên môi trường nội bộ. |
| `issuer` | Issuer URI chính xác. |
| `endpoint_name` | Authorization, token, JWKS, UserInfo, revocation... |
| `endpoint_url` | URL chính xác theo metadata/config đã xác minh. |
| `caller` | Web backend, native app, API gateway, resource server hoặc admin automation. |
| `purpose` | Chức năng giao thức. |
| `http_method` | GET/POST hoặc phương thức được provider quy định. |
| `client_id` | Client nào được phép gọi, nếu áp dụng. |
| `authentication` | Public client, client secret, private_key_jwt, mTLS hoặc cách khác. |
| `token_type` | Authorization code, refresh token, access token, ID token hint hoặc DPoP proof. |
| `network_policy` | HTTPS, egress allowlist, proxy, DNS và giới hạn redirect. |
| `owner` | Nhóm chịu trách nhiệm và quy trình thay đổi. |

Ví dụ bảng rút gọn cho một hệ thống:

| Environment | Endpoint | Caller | Purpose | Authentication/validation |
|---|---|---|---|---|
| Production | `/tenant-a/authorize` | System browser | Đăng nhập và consent | Exact client ID, redirect URI, state, PKCE, nonce nếu OIDC. |
| Production | `/tenant-a/token` | Web backend/mobile client | Đổi code hoặc refresh | Client authentication phù hợp; PKCE verifier; TLS. |
| Production | `/tenant-a/keys` | Web backend/API | Xác minh JWT | JWKS từ issuer đã xác minh; cache và key rotation. |
| Production | `/tenant-a/userinfo` | OIDC client | Lấy profile claim | Access token hợp lệ với scope cần thiết. |
| Production | `/tenant-a/revoke` | Client backend | Thu hồi refresh/access token | Token và client authentication theo policy. |

Các path ở bảng là ví dụ minh họa. Trong triển khai, lấy URL thật từ metadata hoặc cấu hình provider đã được phê duyệt; không tự ghép path theo ví dụ.

## Audience: token dành cho ai?

Audience (`aud`) chỉ ra một hoặc nhiều đối tượng nhận token. Với ID token, audience thường là client ID của OIDC client. Với access token, audience thường xác định resource server/API được phép chấp nhận token theo profile của authorization server.

Ví dụ:

```json
{
  "iss": "https://identity.example.com/tenant-a",
  "sub": "user-82a1",
  "aud": "inventory-api",
  "scope": "inventory.read",
  "exp": 1796403600
}
```

Ví dụ access token trên dành cho `inventory-api`. Billing API không được chấp nhận token chỉ vì chữ ký hợp lệ hoặc vì token có scope đọc dữ liệu. Nó phải kiểm tra audience của chính nó.

Một số access token có `aud` là chuỗi; một số profile cho phép mảng audience. Resource server phải áp dụng đúng quy tắc token profile đang sử dụng. Không tự chuyển đổi hoặc so sánh audience theo cách lỏng lẻo.

### Audience của ID token và access token

| Loại token | Audience thường hướng đến | Không được dùng để |
|---|---|---|
| ID token | OIDC client có `client_id` tương ứng. | Gọi resource API thay access token. |
| Access token | Resource server/API được cấp quyền. | Chứng minh đăng nhập cho client như ID token. |

Không dùng chung một validator chỉ kiểm tra chữ ký cho mọi loại JWT. Validator cần biết loại token và áp dụng audience, issuer, thời hạn, token profile và claim bắt buộc tương ứng. Việc này giảm nguy cơ token substitution, ví dụ ID token bị dùng nhầm tại API.

## Lập bảng audience theo API

Mỗi API nên có một audience/resource identifier ổn định, được quản trị. Ví dụ:

| API/resource server | Audience identifier | Chức năng |
|---|---|---|
| Profile API | `profile-api` | Đọc/cập nhật profile theo quyền. |
| Orders API | `orders-api` | Xem và quản lý đơn hàng. |
| Billing API | `billing-api` | Xem hóa đơn và thanh toán theo policy. |
| Admin API | `admin-api` | Tác vụ quản trị đặc quyền. |

Không nên dùng một audience chung như `all-apis` cho toàn bộ resource server nếu không có lý do kiến trúc rõ ràng. Audience riêng giúp token chỉ có thể được chấp nhận tại API đích. Với gateway hoặc API aggregation, cần xác định rõ token được phát hành cho gateway hay cho từng backend; không chuyển token của gateway đến backend nếu audience không cho phép.

Audience là một phần của quyết định xác minh token, không phải quyết định authorization hoàn chỉnh. API vẫn cần kiểm tra scope, tenant, ownership, role, trạng thái tài nguyên và policy nghiệp vụ.

## Scope: client được yêu cầu quyền nào?

Scope là chuỗi định danh quyền hoặc phạm vi truy cập mà client yêu cầu trong authorization request hoặc token request theo grant. Authorization server quyết định scope nào được cấp dựa trên client registration, consent và policy.

Ví dụ:

```text
openid profile email orders.read invoices.read
```

Trong OIDC, `openid` là scope bắt buộc để yêu cầu authentication theo OIDC. `profile` và `email` là các scope chuẩn liên quan đến claim người dùng. `orders.read` và `invoices.read` là scope ví dụ do hệ thống định nghĩa cho API.

Scope không tự động là role, không thay thế policy trên tài nguyên và không bảo đảm mọi bản ghi thuộc API đều được phép truy cập. API cần kiểm tra quyền chi tiết theo user, tenant, record và ngữ cảnh.

## Ánh xạ scope tới resource và hành động

Scope nên được thiết kế theo resource và hành động có ý nghĩa rõ ràng. Tránh scope quá rộng như `admin` nếu không có phân tách quyền và kiểm soát bổ sung.

| Resource | Scope | Hành động dự kiến | API phải kiểm tra thêm |
|---|---|---|---|
| Profile API | `profile.read` | Đọc thông tin profile được phép. | Chủ sở hữu profile, tenant, field-level policy. |
| Profile API | `profile.update` | Cập nhật field cho phép. | Field cụ thể, xác thực gần đây nếu nhạy cảm. |
| Orders API | `orders.read` | Đọc đơn hàng. | Đơn thuộc người dùng/tenant nào. |
| Orders API | `orders.write` | Tạo/cập nhật đơn. | Trạng thái đơn, giới hạn nghiệp vụ, chống lặp. |
| Billing API | `invoices.read` | Đọc hóa đơn. | Quan hệ khách hàng, tenant, dữ liệu tài chính. |
| Admin API | `accounts.disable` | Vô hiệu hóa tài khoản. | Vai trò đặc quyền, phê duyệt, audit và MFA. |

Không cấp `orders.write` chỉ vì client cần `orders.read`. Tách scope đọc, ghi và quản trị giúp giảm thiệt hại nếu token bị lộ.

### Scope chuẩn và scope riêng của API

Scope chuẩn OIDC như `openid`, `profile`, `email`, `address`, `phone` có ý nghĩa theo OIDC. Scope riêng như `orders.read` hoặc `billing.pay` do authorization server/resource server định nghĩa theo policy hệ thống.

Không giả định tên scope riêng có cùng ngữ nghĩa giữa hai provider. Tài liệu tích hợp phải định nghĩa:

- Scope được cấp cho resource nào.
- Hành động nào được phép.
- Có delegated user context hay application permission.
- Scope có thể kết hợp với scope nào.
- Điều kiện consent hoặc phê duyệt.
- API xử lý scope thiếu hoặc scope lạ ra sao.

## Scope không phải Audience

Audience trả lời “token dành cho resource server nào?”. Scope trả lời “token được cấp những quyền nào?”.

Ví dụ:

```text
aud = orders-api
scope = orders.read
```

Token dành cho Orders API và được cấp quyền đọc đơn hàng. Nếu một token có scope `orders.read` nhưng audience là `profile-api`, Orders API phải từ chối vì token không dành cho nó.

Ngược lại, token có audience `orders-api` nhưng không có scope cần thiết cũng phải bị từ chối cho hành động đó. API cần cả kiểm tra audience lẫn scope.

## Redirect URI: callback được phép của từng client

Redirect URI là địa chỉ authorization server chuyển authorization response về client sau khi người dùng hoàn tất hoặc từ chối authorization. Redirect URI phải được đăng ký trước và kiểm tra theo chính sách của authorization server.

Ví dụ:

```text
Web backend:
https://portal.example.com/oidc/callback

Native mobile app (claimed HTTPS link):
https://login.example.com/mobile/callback

CLI/device flow:
Không dùng redirect URI theo cách Authorization Code Flow thông thường;
dùng Device Authorization Grant nếu phù hợp và được hỗ trợ.
```

Không dùng redirect URI tùy ý từ request. Không chấp nhận wildcard host/path rộng nếu provider hoặc chính sách bảo mật không yêu cầu. Không chuyển code hoặc error response đến domain không thuộc quyền kiểm soát của client.

### Exact matching và quy tắc đăng ký

Authorization server nên áp dụng so khớp redirect URI nghiêm ngặt theo yêu cầu OAuth cho loại client và profile sử dụng. Với web client, đăng ký URI cụ thể và so khớp chính xác. Với native app, dùng redirect URI đã đăng ký; claimed HTTPS redirect URI qua App Links/Universal Links giúp ràng buộc domain với ứng dụng. Không dùng kiểm tra kiểu “cùng domain là đủ” nếu nó cho phép attacker lợi dụng open redirect hoặc path khác.

Redirect URI nên được ghi rõ scheme, host, port và path. Query component chỉ dùng nếu profile/provider cho phép và đã được thiết kế cẩn thận. Không đưa token, client secret hoặc thông tin nhạy cảm cố định vào redirect URI.

### Redirect URI theo loại client

| Client | Redirect URI thường dùng | Lưu ý |
|---|---|---|
| Confidential web backend | HTTPS callback do backend kiểm soát. | Callback xử lý ở server; dùng state, PKCE và client authentication theo policy. |
| SPA/public browser client | Callback HTTPS trong origin của ứng dụng. | Không có client secret; dùng Authorization Code + PKCE và bảo vệ token phía browser. |
| Native mobile | Claimed HTTPS link/App Link/Universal Link hoặc private-use scheme theo hướng dẫn native app. | Ưu tiên external user-agent và PKCE; domain association không thay state. |
| CLI có browser | Loopback redirect URI theo hướng dẫn native app nếu phù hợp. | Giới hạn listener vào loopback và xử lý port/URI đúng quy tắc. |
| Device/TV/CLI hạn chế nhập liệu | Thường dùng Device Authorization Grant. | Thiết bị polling token endpoint; không giả lập redirect callback không có trong flow. |

Không tái sử dụng một redirect URI cho các client có ranh giới bảo mật khác nhau nếu điều đó làm khó phân biệt callback hoặc tạo cơ hội code interception.

## Liên kết Redirect URI với `state`, PKCE và `nonce`

Redirect URI xác định nơi trả response; nó không tự chứng minh response thuộc giao dịch do client khởi tạo. Cần các cơ chế bảo vệ bổ sung:

- `state`: giá trị ngẫu nhiên do client tạo và kiểm tra khi callback quay về, liên kết response với giao dịch ban đầu và chống CSRF.
- PKCE: client tạo `code_verifier`, gửi `code_challenge` trong authorization request, rồi dùng verifier khi đổi authorization code. Điều này giảm nguy cơ code bị chặn rồi đổi bởi client khác.
- OIDC `nonce`: client gửi trong authentication request và kiểm tra claim tương ứng trong ID token để liên kết ID token với request.

Không dùng `state` thay PKCE hoặc ngược lại. Không dùng OIDC `nonce` làm redirect URI. Mỗi giá trị bảo vệ một ranh giới khác nhau.

## Ma trận tích hợp tổng hợp

Một integration matrix có thể gộp các quan hệ chính vào một bảng:

| Client | Issuer | Flow | Redirect URI | Resource/Audience | Scope | Token validation |
|---|---|---|---|---|---|---|
| Employee Web | `https://identity.example.com/tenant-a` | Authorization Code | `https://portal.example.com/oidc/callback` | `profile-api` | `openid profile profile.read` | Web backend xác minh ID token; Profile API xác minh access token. |
| Mobile App | `https://identity.example.com/tenant-a` | Authorization Code + PKCE | `https://login.example.com/mobile/callback` | `orders-api` | `openid orders.read` | Mobile client xác minh ID token; Orders API xác minh access token. |
| Background Worker | `https://identity.example.com/tenant-a` | Client Credentials nếu tác vụ không có user context | Không có user redirect | `billing-api` | `invoices.read` theo application permission | Billing API xác minh token và client/workload policy. |
| TV App | `https://identity.example.com/tenant-a` | Device Authorization Grant | Không dùng callback redirect thông thường | `media-api` | `media.play` | Media API xác minh access token và scope. |

Các giá trị trong bảng chỉ là ví dụ thiết kế. Flow, scope và audience thực tế phải được authorization server hỗ trợ và phê duyệt. Không dùng Client Credentials cho hành động cần quyền delegated của người dùng; không dùng Device Flow chỉ vì ứng dụng có giao diện nhỏ nếu Authorization Code Flow vẫn phù hợp.

## Ví dụ đầy đủ: Employee Web gọi Profile và Orders API

Giả sử một cổng nhân viên có backend riêng, gọi hai resource server. Bảng tích hợp cần thể hiện hai audience và scope khác nhau:

| Thành phần | Profile API | Orders API |
|---|---|---|
| Audience | `profile-api` | `orders-api` |
| Read scope | `profile.read` | `orders.read` |
| Write scope | `profile.update` | `orders.write` |
| Token caller | Employee Web backend | Employee Web backend |
| Kiểm tra bổ sung | Chủ sở hữu profile, tenant, field policy | Chủ đơn hàng, tenant, trạng thái đơn |

Khi người dùng chỉ xem profile, client chỉ yêu cầu quyền cần thiết cho Profile API. Nếu sau đó người dùng mở đơn hàng, ứng dụng có thể yêu cầu scope bổ sung theo flow được provider hỗ trợ. Backend không chuyển access token dành cho Profile API sang Orders API; nó phải lấy token có audience và scope phù hợp theo cơ chế cấp token của authorization server.

Nếu API trả `403`, ứng dụng không tự tăng scope hoặc chuyển sang application token rộng hơn. Nó phải xử lý theo quyền đã được cấp, consent và policy của resource server.

## Quy trình lập bảng endpoint, issuer, audience, scope và redirect

Thực hiện theo trình tự sau để tránh bỏ sót quan hệ:

1. **Liệt kê client:** web backend, SPA, mobile app, CLI, TV/device và service workload.
2. **Liệt kê issuer:** ghi issuer URI chính xác theo tenant và môi trường.
3. **Lấy metadata:** xác minh Discovery metadata và thu thập endpoint được hỗ trợ.
4. **Liệt kê resource server:** xác định API nào chấp nhận access token và audience identifier tương ứng.
5. **Thiết kế scope:** ánh xạ scope với API, hành động, consent và loại quyền delegated/application.
6. **Đăng ký redirect URI:** ghi chính xác callback của từng client, môi trường và flow.
7. **Ghi token validation:** nêu issuer, audience, thuật toán, key source, thời hạn và profile cho từng loại token.
8. **Ghi network/trust policy:** HTTPS, egress allowlist, DNS, proxy, redirect và cache.
9. **Chỉ định owner:** nhóm quản lý issuer, client registration, API policy và vận hành.
10. **Kiểm thử:** xác minh cấu hình đúng và thử các trường hợp sai issuer, audience, scope, redirect và state.

## Kiểm tra nhất quán giữa các bảng

Sau khi lập inventory, kiểm tra các quan hệ sau:

- Mọi client phải trỏ đến issuer được phê duyệt cho môi trường tương ứng.
- Mọi endpoint phải thuộc metadata hoặc cấu hình tin cậy của issuer đó.
- Mọi API phải có audience được định nghĩa và verifier phải kiểm tra audience này.
- Mọi scope phải có resource/action owner và mô tả rõ quyền.
- Mọi redirect URI phải thuộc client tương ứng và được đăng ký tại authorization server.
- Mọi flow phải phù hợp loại client và có cơ chế bảo vệ cần thiết.
- ID token phải có audience là client OIDC; access token phải có audience dành cho resource server.
- Token downstream phải được cấp cho API đích, không tái sử dụng token có audience của API khác.
- Scope được yêu cầu không được vượt quyền client được đăng ký hoặc consent/policy cho phép.
- Redirect URI callback không được trỏ sang staging/test khi client production đang chạy.
- Metadata/JWKS không được lấy từ URL do người dùng hoặc token chưa xác minh điều khiển.

## Kiểm thử âm tính cho integration matrix

Không chỉ kiểm tra cấu hình đúng. Cần thử các trường hợp hệ thống phải từ chối:

| Ca kiểm thử | Kỳ vọng |
|---|---|
| ID token có `iss` khác issuer đã cấu hình | OIDC client từ chối token. |
| Access token có audience của API khác | Resource server từ chối token. |
| Token có chữ ký hợp lệ nhưng hết hạn | Verifier từ chối theo thời gian. |
| Token có audience đúng nhưng thiếu scope | API từ chối hành động cần scope đó. |
| Redirect URI khác một ký tự so với URI đã đăng ký | Authorization server từ chối request theo quy tắc matching. |
| Callback có `state` không khớp | Client không hoàn tất giao dịch. |
| Authorization code được đổi bằng PKCE verifier sai | Token endpoint từ chối code exchange. |
| Client production dùng issuer staging | Cấu hình không được chấp nhận. |
| Scope được yêu cầu vượt quyền client/policy | Authorization server từ chối hoặc chỉ cấp phần được phép theo policy. |
| UserInfo được gọi bằng ID token thay access token | Request không hợp lệ; client phải dùng access token thích hợp. |

Các bài kiểm thử cần chạy trong môi trường được kiểm soát, dùng tài khoản và token thử nghiệm. Không đưa token production vào log hoặc test fixture.

## Quản lý thay đổi cấu hình

Issuer, endpoint, audience, scope và redirect URI là cấu hình bảo mật. Thay đổi chúng có thể làm gián đoạn đăng nhập hoặc mở rộng quyền truy cập.

Quy trình thay đổi nên có:

- Owner chịu trách nhiệm và lý do thay đổi.
- Phê duyệt phù hợp với mức độ ảnh hưởng.
- Diff rõ trước/sau, bao gồm môi trường và client liên quan.
- Kiểm tra Discovery metadata và endpoint sau thay đổi.
- Kiểm thử token validation, redirect matching và scope authorization.
- Kế hoạch rollout/rollback và thời gian overlap khi rotation.
- Audit người thay đổi, người phê duyệt và thời điểm áp dụng.

Không cập nhật redirect URI production bằng cách thêm wildcard tạm thời để xử lý lỗi callback. Không đổi audience hoặc scope để “làm cho request chạy được” nếu chưa xác định quyền nghiệp vụ và trust boundary.

## Những lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Ghi một issuer chung cho mọi môi trường | Token test có thể bị tin trong production hoặc ngược lại. | Tách issuer theo môi trường và tenant. |
| Nhầm issuer với audience | Token từ issuer đúng nhưng dành cho API khác có thể bị chấp nhận. | Kiểm tra `iss` và `aud` độc lập. |
| Dùng chung audience cho mọi API không có lý do | Token có thể được tái sử dụng vượt ranh giới resource. | Định danh audience theo resource server hoặc trust boundary. |
| Coi scope là role/permission hoàn chỉnh | Bỏ qua tenant, ownership và policy nghiệp vụ. | Kiểm tra scope cùng policy tài nguyên ở API. |
| Dùng scope quá rộng | Token bị lộ có thể gây thiệt hại lớn. | Tách scope theo hành động và quyền tối thiểu. |
| Dùng ID token gọi API | Nhầm bằng chứng xác thực với credential ủy quyền. | Gọi API bằng access token đúng audience. |
| Đăng ký redirect URI wildcard | Có thể tạo open redirect hoặc code leakage. | Đăng ký URI cụ thể và so khớp nghiêm ngặt. |
| Cho người dùng cung cấp issuer/endpoint | SSRF hoặc tin nhầm authorization server. | Dùng registry và metadata từ nguồn tin cậy. |
| Dùng một redirect URI cho client không cùng ranh giới | Callback có thể được xử lý bởi sai ứng dụng. | Tách client registration và callback theo client. |
| Không ghi owner của cấu hình | Thay đổi không kiểm soát và khó điều tra. | Gắn owner, approval, audit và change process. |
| Không kiểm thử cấu hình sai | Lỗi trust boundary chỉ bị phát hiện sau triển khai. | Có negative tests cho issuer, audience, scope, redirect và state. |

## Mẫu bảng có thể dùng trong thiết kế

### Bảng client và flow

| Client name | Client ID | Client type | Issuer/environment | Flow | Redirect URI | PKCE | Owner |
|---|---|---|---|---|---|---|---|
| Employee Web | `employee-web` | Confidential web | `identity-prod/tenant-a` | Authorization Code | `https://portal.example.com/oidc/callback` | Có | Identity Platform |
| Mobile App | `employee-mobile` | Native public | `identity-prod/tenant-a` | Authorization Code | `https://login.example.com/mobile/callback` | Có | Mobile Platform |
| Batch Worker | `billing-worker` | Confidential workload | `identity-prod/tenant-a` | Client Credentials | Không áp dụng | Không áp dụng cho flow này | Billing Platform |

### Bảng resource, audience và scope

| Resource server | Audience | Scope | Permission semantics | Token validator owner |
|---|---|---|---|---|
| Profile API | `profile-api` | `profile.read` | Đọc profile theo chủ sở hữu/tenant | Profile Team |
| Profile API | `profile-api` | `profile.update` | Cập nhật field được phép | Profile Team |
| Orders API | `orders-api` | `orders.read` | Đọc đơn hàng theo quyền | Commerce Team |
| Orders API | `orders-api` | `orders.write` | Tạo/cập nhật đơn hàng | Commerce Team |
| Billing API | `billing-api` | `invoices.read` | Đọc hóa đơn | Finance Platform |

### Bảng issuer và endpoint

| Issuer | Metadata source | Endpoint name | Endpoint URL | Caller | Validation/transport |
|---|---|---|---|---|---|
| `https://identity.example.com/tenant-a` | OIDC Discovery | Authorization | Lấy từ metadata | Browser/client | HTTPS, client/redirect/state/PKCE. |
| `https://identity.example.com/tenant-a` | OIDC Discovery | Token | Lấy từ metadata | Client | HTTPS, grant và client authentication. |
| `https://identity.example.com/tenant-a` | OIDC Discovery | JWKS | Lấy từ metadata | Client/API | HTTPS, issuer-bound key cache. |
| `https://identity.example.com/tenant-a` | OIDC Discovery | UserInfo | Lấy từ metadata nếu có | OIDC client | Access token và scope phù hợp. |

Các bảng mẫu cần được thay bằng giá trị thật đã được phê duyệt. Không dùng những hostname hoặc client ID minh họa làm cấu hình production.

## Checklist trước khi tích hợp hoặc phát hành

- Issuer URI có được lấy từ nguồn cấu hình tin cậy và tách theo tenant/môi trường không?
- Discovery metadata có `issuer` khớp chính xác cấu hình không?
- Endpoint có được lấy từ metadata/config đã xác minh, dùng HTTPS và có egress policy không?
- Mỗi client có client ID, loại client, flow và owner rõ ràng không?
- Mỗi API có audience/resource identifier riêng hoặc trust boundary được giải thích không?
- API có kiểm tra audience độc lập với chữ ký và scope không?
- Scope có ánh xạ đến API, hành động, consent và delegated/application semantics không?
- ID token và access token có validator/profile tách biệt không?
- Redirect URI có được đăng ký cụ thể theo client, môi trường và callback path không?
- Authorization Code Flow có `state`, PKCE và OIDC `nonce` khi phù hợp không?
- Native app có dùng external user-agent và redirect URI đã xác minh phù hợp không?
- Token downstream có audience đúng API đích không?
- Có negative tests cho sai issuer, audience, scope, redirect URI, state và PKCE không?
- Bảng có owner, quy trình phê duyệt, audit và kế hoạch thay đổi/rollback không?
- Log và tài liệu có tránh chứa token, client secret, private key hoặc dữ liệu cá nhân không cần thiết không?

## Tự kiểm tra

1. Issuer khác audience ở điểm nào và vì sao phải kiểm tra cả hai?
2. Discovery metadata giúp lập endpoint inventory như thế nào?
3. Vì sao không phải mọi hệ thống đều có hoặc cần tất cả endpoint OAuth/OIDC?
4. Audience của ID token thường khác audience của access token ra sao?
5. Scope và audience phối hợp thế nào khi resource server quyết định chấp nhận request?
6. Vì sao `orders.read` không tự động cho phép đọc mọi đơn hàng trong mọi tenant?
7. Redirect URI cần được đăng ký và so khớp như thế nào để giảm open redirect/code leakage?
8. `state`, PKCE và OIDC `nonce` bảo vệ những phần nào của authorization flow?
9. Vì sao không nên cho người dùng cuối gửi issuer hoặc JWKS URL tùy ý?
10. Những negative tests nào cần có trước khi phát hành tích hợp OAuth2/OIDC?

Integration matrix là bản đồ tin cậy giữa client, issuer, endpoint, resource server, audience, scope và redirect URI. Hãy ghi rõ mỗi giá trị phục vụ ai và mục đích gì, xác minh issuer và endpoint từ nguồn tin cậy, giới hạn audience/scope theo API, đăng ký callback cụ thể cho từng client và kiểm thử cả trường hợp sai. Bảng được duy trì cùng owner và quy trình thay đổi sẽ giúp các nhóm tích hợp nhất quán mà không vô tình mở rộng quyền hoặc chuyển token qua sai ranh giới.
