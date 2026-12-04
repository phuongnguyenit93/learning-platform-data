# Allowlist issuer và lựa chọn tenant tin cậy

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Nhiều tenant**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Một dịch vụ SaaS có thể chấp nhận người dùng từ nhiều tổ chức, nhiều OpenID Provider (OP) hoặc nhiều OAuth Authorization Server. Mỗi issuer có thể phát hành token, công bố metadata và quản lý khóa ký riêng. Nếu ứng dụng tin bất kỳ issuer nào do request hoặc token cung cấp, attacker có thể đưa token từ một hệ thống không được phép vào ứng dụng, lợi dụng discovery để truy cập địa chỉ nội bộ hoặc làm ứng dụng gắn danh tính vào nhầm tenant.

Hai quyết định cần được tách rõ:

- **Issuer trust**: issuer nào được phép phát hành token cho ứng dụng/API này, và metadata/JWKS nào thuộc issuer đó?
- **Tenant selection**: danh tính đã xác minh được phép hoạt động trong tenant nào, và request hiện tại đang nhắm đến tenant nào?

Allowlist issuer là danh sách issuer được quản trị và tin cậy trước. Tenant selection là bước xác định ngữ cảnh tổ chức từ membership/relationship đã được xác minh và lựa chọn hợp lệ của người dùng hoặc workload. Một issuer hợp lệ không tự động có nghĩa mọi tenant do issuer đó nhắc đến đều được phép truy cập.

Sau bài học, người học có thể:

- Thiết kế allowlist issuer theo cấu hình quản trị thay vì tin issuer do caller tự khai.
- Ràng buộc discovery metadata và JWKS với đúng issuer đã được tin cậy.
- Kiểm tra chính xác `iss`, `aud`, chữ ký và các claim theo loại token.
- Ngăn SSRF, issuer mix-up, JWKS substitution và account/tenant confusion.
- Chọn tenant từ membership đã được xác minh, không chỉ từ header, email hoặc request parameter.
- Ràng buộc tenant context với session, API request, resource và authorization policy.
- Xử lý issuer onboarding, key rotation, tenant membership changes và logout an toàn.

## Vì sao multi-tenant cần allowlist issuer?

Trong hệ thống một issuer, ứng dụng thường cấu hình sẵn một issuer URL và chỉ chấp nhận token phát hành từ issuer đó. Trong hệ thống multi-tenant, ứng dụng có thể hỗ trợ nhiều issuer, ví dụ:

- Một OP riêng cho từng khách hàng doanh nghiệp.
- Nhiều identity provider trong mô hình B2B federation.
- Một nền tảng identity phát hành issuer riêng theo tổ chức.
- Một hệ thống SaaS hỗ trợ cả tài khoản nội bộ và đăng nhập liên kết từ đối tác.

Nếu ứng dụng nhận `iss` từ JWT chưa xác minh rồi dùng giá trị đó để tải discovery document hoặc JWKS, attacker có thể kiểm soát nguồn dữ liệu dùng để xác minh chính token của họ. Khi đó, ứng dụng có nguy cơ tin một issuer không được phép, gọi URL nội bộ hoặc lấy nhầm khóa.

### Nguyên tắc gốc

1. Issuer phải được đăng ký/cho phép bởi quản trị viên hoặc quy trình onboarding đáng tin cậy.
2. Discovery chỉ được thực hiện từ issuer nằm trong allowlist hoặc từ cấu hình tin cậy tương đương.
3. Metadata `issuer` trong discovery phải khớp chính xác issuer đã cấu hình theo quy tắc của giao thức.
4. JWKS URI phải lấy từ metadata đã xác minh của issuer đó và được truy cập qua HTTPS theo policy.
5. Token phải có `iss` khớp issuer được chọn và `aud` đúng client/resource server.
6. Tenant phải được xác định từ identity/membership đã xác minh và policy server-side.

Allowlist là trust anchor của ứng dụng. Không tạo allowlist tự động chỉ bằng cách thêm bất kỳ `iss` nào xuất hiện trong token đến.

## Mô hình issuer, client và tenant

Issuer, OAuth client và tenant là các khái niệm khác nhau:

| Thành phần | Vai trò | Không được suy diễn |
|---|---|---|
| Issuer (`iss`) | OP/Authorization Server phát hành token | Không mặc định issuer chính là tenant của người dùng. |
| Client (`client_id`) | Ứng dụng yêu cầu token hoặc thực hiện authorization flow | Không mặc định client ID là danh tính End-User hay tenant. |
| Subject (`sub`) | Principal được token đại diện trong phạm vi issuer | Không xem `sub` đứng riêng là định danh toàn cục giữa các issuer. |
| Tenant | Tổ chức/không gian dữ liệu mà principal được phép hoạt động | Không lấy tenant chỉ từ giá trị client gửi mà không kiểm tra membership. |
| Resource server (`aud`) | API dự kiến nhận access token | Không chấp nhận token dành cho API khác chỉ vì issuer đúng. |

Trong OIDC, cặp `(iss, sub)` là khóa định danh ổn định của subject trong phạm vi issuer. Hai issuer khác nhau có thể phát hành cùng một chuỗi `sub` cho hai người khác nhau. Không nên gộp tài khoản chỉ vì email hoặc `sub` trùng nhau.

Một issuer có thể phục vụ nhiều tenant; một tenant cũng có thể cho phép nhiều issuer đăng nhập. Mô hình quan hệ phải được lưu và quản trị rõ, không suy ra từ tên miền email hay cấu trúc URL nếu chưa có quy tắc được xác minh.

## Quản lý allowlist issuer

Allowlist nên là cấu hình có owner, quy trình thay đổi và audit. Một entry có thể lưu các thông tin sau:

| Thuộc tính cấu hình | Mục đích |
|---|---|
| `issuer` | Issuer identifier chuẩn, so sánh chính xác với metadata và token. |
| `discovery_uri` hoặc quy tắc discovery | Điểm bắt đầu discovery được quản trị phê duyệt. |
| `jwks_uri` đã xác minh | Nguồn public key tin cậy của issuer. |
| `allowed_clients` | Client ID được phép dùng issuer trong ứng dụng. |
| `allowed_audiences` | Audience/resource server được phép chấp nhận. |
| `tenant_mapping` | Quan hệ giữa issuer/subject/claim đã xác minh và tenant nội bộ. |
| `allowed_algorithms` | Thuật toán chữ ký được chấp nhận cho token profile. |
| `status` | Active, suspended, pending hoặc revoked theo quy trình quản trị. |
| `owner`/`reviewed_at` | Người chịu trách nhiệm và thời điểm rà soát cấu hình. |

Ví dụ cấu hình khái niệm:

```yaml
trusted_issuers:
  - issuer: "https://login.partner-a.example"
    discovery_uri: "https://login.partner-a.example/.well-known/openid-configuration"
    allowed_clients:
      - "saas-web-client"
    allowed_audiences:
      - "https://api.saas.example"
    tenant_mapping: "partner-a-directory"
    status: active

  - issuer: "https://identity.partner-b.example/oidc"
    discovery_uri: "https://identity.partner-b.example/oidc/.well-known/openid-configuration"
    allowed_clients:
      - "saas-web-client"
    allowed_audiences:
      - "https://api.saas.example"
    tenant_mapping: "partner-b-directory"
    status: active
```

Đây là ví dụ minh họa, không phải schema chuẩn. Cấu hình thực tế cần được kiểm soát quyền ghi, review, versioning và audit. Không cho người dùng cuối tự thêm issuer production chỉ bằng cách nhập URL vào trang đăng nhập.

### So sánh issuer chính xác

Issuer identifier là URL có semantics chính xác. Không tùy tiện chuẩn hóa bằng cách bỏ path, đổi scheme, xóa dấu `/` cuối hoặc đổi chữ hoa/thường trong path. Ví dụ hai giá trị sau không được coi là cùng issuer nếu metadata/token không định nghĩa như vậy:

```text
https://identity.example/tenant-a
https://identity.example/tenant-b
```

Không chỉ so sánh hostname. Hai issuer có thể dùng chung domain nhưng đại diện cho hai không gian issuer khác nhau. Cũng không dùng suffix match như `endsWith("example")` để xác minh issuer.

## Discovery và ràng buộc JWKS với issuer

OpenID Connect Discovery và OAuth Authorization Server Metadata cho phép client tìm endpoint và khóa công khai của issuer. Discovery hữu ích trong môi trường nhiều issuer, nhưng điểm bắt đầu phải là issuer đã được tin cậy.

Luồng an toàn:

1. Ứng dụng tra allowlist bằng issuer đã được chọn từ cấu hình/tenant onboarding tin cậy.
2. Ứng dụng lấy discovery document qua HTTPS từ discovery URI được cấu hình hoặc được tạo theo quy tắc chuẩn của issuer.
3. Xác minh trường `issuer` trong metadata khớp chính xác issuer dự kiến.
4. Kiểm tra endpoint URLs theo policy: HTTPS, host/port/path được phép, không có redirect bất ngờ đến mạng nội bộ hoặc host không tin cậy.
5. Lưu `jwks_uri` gắn với issuer entry; không lấy JWKS URL từ token chưa xác minh.
6. Tải JWKS qua HTTPS, kiểm tra key metadata và chỉ dùng khóa phù hợp với thuật toán/token profile.
7. Khi xác minh token, chọn issuer theo cấu hình đã tin cậy, sau đó kiểm tra `iss` trong token khớp issuer đó.

```mermaid
flowchart TD
    A[Issuer từ tenant/provider configuration] --> B{Issuer nằm trong allowlist?}
    B -->|Không| X[Từ chối issuer]
    B -->|Có| C[Fetch discovery qua HTTPS]
    C --> D{Metadata issuer khớp chính xác?}
    D -->|Không| X
    D -->|Có| E[Kiểm tra endpoint và JWKS URI]
    E --> F[Cache metadata/JWKS gắn với issuer]
    F --> G[Nhận token]
    G --> H[Chọn cấu hình issuer tin cậy]
    H --> I[Verify signature + iss + aud + time + profile]
    I --> J[Map identity sang tenant membership]
    J --> K[Authorization policy trên resource]
```

### Không dùng token chưa xác minh để khởi tạo discovery

Không thực hiện quy trình sau:

```text
unverified_token = decode(jwt)
discovery_url = unverified_token.iss + "/.well-known/openid-configuration"
fetch(discovery_url)
trust_returned_jwks()
```

Attacker có thể tự tạo JWT với `iss` trỏ đến server do họ kiểm soát hoặc địa chỉ nội bộ. Ứng dụng sẽ trở thành một HTTP client bị điều khiển, có thể gặp SSRF và dùng khóa do attacker cung cấp để xác minh token giả.

Thay vào đó, issuer phải được tra trong allowlist trước khi discovery. Nếu hệ thống cần dynamic tenant onboarding, quy trình đăng ký issuer phải xác minh quyền sở hữu domain/tenant và phê duyệt metadata trước khi đưa vào allowlist.

### Kiểm soát SSRF và endpoint metadata

Ngay cả issuer được cấu hình cũng cần kiểm soát URL endpoint:

- Chỉ cho phép scheme HTTPS trong production trừ ngoại lệ được phê duyệt rõ.
- Chặn loopback, link-local, private network và metadata service IP nếu không có nhu cầu nội bộ được phê duyệt.
- Kiểm soát DNS resolution và redirect; không để DNS rebinding/redirect dẫn đến địa chỉ ngoài allowlist.
- Giới hạn thời gian, kích thước response và số lần fetch.
- Không cho discovery document thay đổi host endpoint sang một đích bất kỳ mà không qua policy.
- Không gửi credential của ứng dụng đến URL metadata/JWKS không được xác minh.
- Dùng cache và circuit breaker để tránh mỗi request người dùng đều kích hoạt discovery fetch.

Discovery/JWKS là control plane trust; không để một request đăng nhập bất kỳ tạo ra network access tùy ý từ backend.

## Xác minh token khi hỗ trợ nhiều issuer

Mỗi token cần được xác minh theo issuer và loại token cụ thể. Quy trình khái quát:

1. Xác định loại token và endpoint nhận token: ID Token tại OIDC RP hay access token tại resource server.
2. Chọn issuer config từ transaction/client context hoặc cấu hình đã tin cậy; không lấy issuer từ header/request tùy ý.
3. Kiểm tra issuer có active trong allowlist.
4. Lấy khóa từ JWKS gắn với issuer config đó; `kid` chỉ chọn key trong tập khóa đã tin cậy.
5. Xác minh chữ ký bằng thuật toán trong allowlist, ràng buộc thuật toán với loại khóa.
6. Kiểm tra `iss` khớp chính xác issuer đã chọn.
7. Kiểm tra `aud` chứa client ID đối với ID Token hoặc resource server đối với access token; kiểm tra `azp` khi profile yêu cầu.
8. Kiểm tra `exp`, `nbf`, `iat` và clock skew theo policy.
9. Với OIDC, kiểm tra `nonce`, `auth_time`, `acr`/`amr` nếu request/policy yêu cầu.
10. Ánh xạ `(iss, sub)` và claim tenant đã xác minh sang identity/membership nội bộ.
11. Thực hiện authorization policy cho tenant, action và resource cụ thể.

Không chấp nhận token chỉ vì chữ ký hợp lệ. Một token do issuer hợp lệ cấp nhưng dành cho client/API khác vẫn phải bị từ chối.

### JWKS và `kid`

`kid` trong JOSE header là gợi ý chọn khóa, không phải bằng chứng về issuer. RS/RP phải tìm `kid` trong JWKS đã gắn với issuer config. Không tải `jku`/`x5u` từ header chưa xác minh để chọn nguồn khóa tùy ý.

Khi không tìm thấy `kid`, ứng dụng có thể refresh JWKS từ `jwks_uri` tin cậy một cách có giới hạn rồi thử lại. Không gọi fetch vô hạn theo từng token; cần rate limit, cache và bảo vệ khỏi attacker gửi nhiều `kid` giả để gây tải.

## Lựa chọn tenant tin cậy

Sau khi xác minh token, ứng dụng cần xác định tenant mà principal được phép hoạt động. Tenant có thể đến từ membership nội bộ, relationship, claim đã được issuer cam kết hoặc lựa chọn của người dùng trong danh sách tenant mà họ được phép truy cập.

Quy trình lựa chọn tenant an toàn:

1. Xác minh token và tạo identity key `(iss, sub)`.
2. Tra cứu membership/relationship của identity trong tenant directory đáng tin cậy.
3. Nếu người dùng thuộc một tenant, có thể chọn tenant đó theo policy.
4. Nếu người dùng thuộc nhiều tenant, hiển thị danh sách tenant mà server đã xác định; người dùng chọn một tenant trong danh sách.
5. Server xác minh tenant được chọn vẫn nằm trong membership hiện tại và client/app được phép truy cập.
6. Gắn active tenant vào session hoặc request context đã được server xác lập.
7. Với mỗi API request, kiểm tra tenant context, resource ownership và policy; không chỉ dựa vào tenant ID trong URL/header.

Người dùng có thể chọn tenant để chuyển ngữ cảnh, nhưng không thể tự tạo membership bằng cách gửi một tenant ID bất kỳ.

### Tenant claim có thể giúp gì?

Issuer có thể phát hành claim như `tenant_id`, `org_id` hoặc claim tùy chỉnh để chỉ tenant context. Claim chỉ đáng tin sau khi token được xác minh và semantics của claim được định nghĩa trong hợp đồng issuer-client.

Ngay cả khi token có `tenant_id`, ứng dụng vẫn cần xác định:

- Claim đại diện tenant phát hành token, tenant đang đăng nhập hay tenant của resource?
- Giá trị có phải internal tenant ID hay ID trong hệ thống của issuer?
- Một token có thể chứa nhiều tenant hay chỉ một tenant?
- Claim có được cập nhật khi membership bị thu hồi không?
- API nào được phép dùng claim đó và có cần kiểm tra membership lần nữa không?

Không suy diễn ý nghĩa chỉ từ tên claim. Map external tenant identifier sang internal tenant ID bằng bảng mapping do server quản trị.

### Không chọn tenant chỉ từ email

Email domain có thể là tín hiệu gợi ý nhưng không đủ làm bằng chứng membership:

- Người dùng có thể dùng email cá nhân hoặc domain thay đổi.
- Domain có thể được chia sẻ bởi nhiều tổ chức.
- Email có thể chưa verified hoặc đã được chuyển giao.
- Một người có thể là guest/member ở nhiều tenant.
- Email alias không nhất thiết biểu thị cùng một quyền tổ chức.

Nếu cần domain-based discovery, dùng nó chỉ để gợi ý issuer hoặc tenant onboarding, rồi vẫn yêu cầu xác thực issuer và membership theo nguồn tin cậy.

## Ràng buộc tenant với session và API request

Sau khi người dùng chọn tenant, RP có thể lưu active tenant trong session server-side. Session cần ràng buộc với identity và membership đã xác minh.

Ví dụ session context khái niệm:

```json
{
  "identity": {
    "issuer": "https://login.partner-a.example",
    "subject": "user-1842"
  },
  "active_tenant": "tenant-730",
  "membership_version": 18,
  "authenticated_at": 1893452700
}
```

Không gửi session context này từ browser rồi tin nguyên trạng. Backend lưu hoặc ký/bảo vệ theo kiến trúc; browser chỉ mang session identifier an toàn. `membership_version` là ví dụ thuộc tính nội bộ giúp phát hiện membership đã thay đổi.

Mỗi API request nên kiểm tra:

- Session/principal vẫn hợp lệ và chưa logout/revoke.
- Active tenant thuộc membership hiện tại của principal.
- Access token có audience dành cho API và scope phù hợp.
- Tenant context trong request không xung đột với tenant của resource.
- Subject có quyền trên object cụ thể trong tenant đó.

Không coi `X-Tenant-ID` hoặc `/tenants/{tenantId}` là bằng chứng rằng caller thuộc tenant đó. Các giá trị này chỉ xác định resource/context cần kiểm tra; server phải xác minh membership và authorization.

## Phòng chống tenant confusion và issuer mix-up

### Issuer mix-up

Nếu một client hỗ trợ nhiều Authorization Server, attacker có thể tìm cách làm client gửi code hoặc token đến nhầm issuer/Token Endpoint. Rủi ro tăng khi client chọn issuer dựa trên dữ liệu chưa tin cậy hoặc không lưu issuer của authorization transaction.

Biện pháp:

- Chọn issuer từ allowlist trước khi khởi tạo authorization request.
- Lưu issuer/authorization server ID trong transaction state phía server.
- Dùng redirect URI và callback binding đúng với issuer/transaction.
- Kiểm tra authorization response issuer (`iss`) theo cơ chế hỗ trợ của profile khi cần.
- Gửi authorization code đến đúng Token Endpoint của issuer đã khởi tạo flow.
- Xác minh ID Token/access token với đúng issuer và audience.

### Tenant ID spoofing

Attacker sửa tenant ID trong path, query, body hoặc header để truy cập dữ liệu tổ chức khác. Biện pháp:

- Xác định principal từ token/session đã xác minh.
- Tra membership server-side.
- Ràng buộc truy vấn dữ liệu với tenant được phép.
- Kiểm tra ownership/relationship cho từng object.
- Không cache authorization decision chỉ theo user ID mà thiếu tenant/resource.
- Kiểm thử IDOR/BOLA trên mọi endpoint nhận object ID hoặc tenant ID.

### Cross-issuer account linking

Không tự động liên kết hai account chỉ vì email giống nhau. Hai issuer có thể xác thực hai principal khác nhau hoặc email có thể bị tái sử dụng. Account linking cần quy trình chứng minh quyền kiểm soát cả hai account, xác nhận người dùng, audit và khả năng hủy liên kết.

Identity key nên dựa trên `(iss, sub)` theo issuer đã tin cậy. Nếu hệ thống có internal user ID, mapping phải được tạo qua quy trình linking an toàn.

## Tenant onboarding và thay đổi cấu hình issuer

Thêm một issuer mới là thay đổi trust boundary. Quy trình onboarding nên gồm:

1. Xác minh tổ chức yêu cầu có quyền quản trị domain/issuer.
2. Xác minh issuer identifier và discovery metadata qua kênh tin cậy.
3. Kiểm tra metadata `issuer`, authorization endpoint, token endpoint, JWKS URI và supported signing algorithms.
4. Đăng ký client/redirect URI và xác định phương thức client authentication.
5. Xác định audience/resource, scope, claim mapping và tenant mapping.
6. Kiểm tra MFA/assurance/consent/logout behavior cần thiết.
7. Thử nghiệm token hợp lệ, sai issuer, sai audience, key rotation và tenant isolation.
8. Phê duyệt, đưa issuer vào allowlist và audit thay đổi.

Khi issuer bị đình chỉ hoặc xóa:

- Ngừng tạo authorization transaction mới với issuer đó.
- Từ chối token mới từ issuer bị suspended.
- Xử lý session, refresh token và grant đang tồn tại theo chính sách thu hồi.
- Xóa hoặc vô hiệu hóa metadata/JWKS cache theo trạng thái issuer.
- Không tự động chuyển user sang issuer khác dựa trên email.
- Ghi audit và thông báo owner/tenant theo quy trình.

### Key rotation

Issuer có thể xoay khóa ký. RP/RS cần refresh JWKS theo cache policy và chấp nhận khóa mới khi metadata/JWKS thuộc issuer tin cậy. Khi `kid` không tồn tại, refresh JWKS có giới hạn rồi thử lại; nếu vẫn không có key, từ chối token.

Không giữ khóa cũ vô thời hạn và không xóa khóa cũ ngay khi issuer vừa công bố khóa mới nếu còn token hợp lệ được ký bằng khóa cũ. Thời gian overlap phụ thuộc chính sách issuer, token lifetime và khả năng phát hiện key compromise.

Nếu private signing key bị xâm phạm, cần xử lý như sự cố: đình chỉ issuer/key, cập nhật trust, thu hồi token/grant theo khả năng và điều tra token đã được chấp nhận trong khoảng ảnh hưởng.

## Ví dụ tổng hợp

Một nền tảng SaaS phục vụ hai tổ chức Partner A và Partner B. Mỗi tổ chức dùng OP riêng. Một nhân viên của Partner A cũng là guest trong Partner B.

1. Người dùng mở SaaS và chọn đăng nhập qua Partner A.
2. Ứng dụng tra issuer Partner A trong allowlist; không nhận issuer URL tùy ý từ query string.
3. Ứng dụng lấy discovery metadata từ endpoint đã cấu hình, xác minh `issuer` khớp chính xác và gắn JWKS URI với issuer A.
4. Người dùng hoàn tất OIDC Authorization Code Flow. RP xác minh ID Token: chữ ký từ JWKS A, `iss` là issuer A, `aud` là client ID, thời hạn và nonce hợp lệ.
5. RP tạo identity key `(issuer-A, sub-1842)` và tra membership directory. Kết quả cho thấy người dùng thuộc tenant A và là guest trong tenant B.
6. Ứng dụng hiển thị hai tenant trong danh sách được phép. Người dùng chọn Partner B; server kiểm tra membership guest còn active và gắn `tenant-B` vào session context.
7. Khi gọi API, backend xác minh access token có audience đúng API, kiểm tra active tenant B, membership và quyền trên resource B.
8. Nếu người dùng sửa header `X-Tenant-ID` thành tenant C, API từ chối vì principal không có membership ở C.
9. Nếu người dùng đăng nhập qua issuer B ở một lần khác, `(issuer-B, sub-1842)` được xem là identity key khác cho đến khi có quy trình account linking được xác minh.

Ví dụ cho thấy issuer, subject và tenant là ba lớp thông tin khác nhau. Allowlist issuer xác định nguồn token được tin cậy; membership và policy quyết định tenant nào có thể được chọn và resource nào có thể truy cập.

## Lỗi thường gặp và cách phòng vệ

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Tin `iss` trong JWT chưa xác minh để fetch discovery | SSRF hoặc attacker tự đưa JWKS của họ vào trust path | Tra issuer trong allowlist trước; discovery/JWKS gắn với cấu hình đã phê duyệt. |
| So sánh issuer chỉ theo hostname | Chấp nhận nhầm issuer khác path/tenant trên cùng domain | So sánh issuer identifier chính xác theo giao thức. |
| Dùng `kid` hoặc `jku` từ header làm nguồn khóa | Key substitution hoặc SSRF | Chỉ tra `kid` trong JWKS URI đã xác minh; không fetch URL tùy ý từ token. |
| Chấp nhận token đúng issuer nhưng sai audience | Token dành cho client/API khác bị dùng nhầm | Kiểm tra `aud`, `azp` và token profile theo đúng bên nhận. |
| Dùng `sub` riêng lẻ làm khóa user toàn cục | Hai issuer có thể có cùng `sub`, gây gộp account sai | Dùng cặp `(iss, sub)` và account-linking có xác minh. |
| Chọn tenant chỉ từ header/query/body | Tenant spoofing và cross-tenant data access | Kiểm tra membership server-side và gắn active tenant vào session/context đáng tin. |
| Coi `tenant_id` claim là quyền truy cập | Claim có thể chỉ mô tả context, không chứng minh membership/permission hiện tại | Xác định semantics claim, map external ID và kiểm tra policy hiện tại. |
| Dùng email domain để tự động cấp tenant | Guest, alias, domain chuyển giao hoặc email chưa verified gây nhầm quyền | Dùng domain chỉ để gợi ý; yêu cầu issuer trust và membership được xác minh. |
| Dùng chung JWKS cache cho mọi issuer | Khóa từ issuer này có thể xác minh token issuer khác | Cache key phải bao gồm issuer và cấu hình JWKS tương ứng. |
| Dynamic discovery không giới hạn URL/redirect | SSRF đến mạng nội bộ hoặc metadata service | HTTPS, allowlist host, chặn IP nhạy cảm, kiểm soát redirect/DNS và giới hạn fetch. |
| Cache membership/tenant authorization quá lâu | Người đã bị gỡ khỏi tenant vẫn truy cập | TTL/invalidation theo rủi ro; kiểm tra lại quyền trước thao tác nhạy cảm. |
| Tự động fallback sang issuer khác khi login lỗi | Issuer mix-up hoặc đăng nhập nhầm tổ chức | Giữ issuer binding trong transaction; yêu cầu người dùng/chính sách chọn lại rõ ràng. |

## Kiểm thử allowlist issuer và tenant selection

Kế hoạch kiểm thử nên bao gồm:

- Token từ issuer nằm trong allowlist, đúng audience và chữ ký hợp lệ: được xử lý theo policy.
- Token từ issuer chưa đăng ký: bị từ chối trước khi fetch discovery/JWKS.
- Token có `iss` khác issuer đã chọn dù cùng hostname: bị từ chối.
- Discovery metadata có `issuer` không khớp cấu hình: không lưu metadata/JWKS và không chấp nhận issuer.
- Discovery/JWKS URI redirect đến loopback, private IP hoặc host không allowlist: bị chặn.
- Token có `kid` lạ: refresh JWKS có giới hạn từ issuer tin cậy; không fetch `jku` tùy ý.
- Token đúng issuer nhưng sai `aud` hoặc `azp`: bị từ chối.
- Hai issuer phát hành cùng `sub`: tạo hai identity key khác nhau.
- Người dùng thuộc nhiều tenant: chỉ được chọn tenant trong membership hiện tại.
- Người dùng bị gỡ membership sau khi đăng nhập: session/API bị giới hạn theo SLA thu hồi.
- Caller sửa `X-Tenant-ID`, path hoặc body sang tenant khác: API từ chối.
- Resource ID thuộc tenant khác nhưng scope endpoint đúng: object-level policy vẫn từ chối.
- Issuer bị suspended: token/session/grant được xử lý theo policy; không tự chuyển sang issuer khác.
- Key rotation: token ký bằng key mới được xác minh sau refresh JWKS; token ký bằng key không tin cậy bị từ chối.

Ghi nhận audit về issuer ID nội bộ, client, identity reference, tenant đã chọn và decision. Không ghi raw ID Token, access token, refresh token hoặc secret vào log.

## Nguyên tắc ghi nhớ

- Allowlist issuer phải được quản trị trước; không tin issuer do request hoặc JWT chưa xác minh cung cấp.
- Discovery metadata phải có `issuer` khớp chính xác issuer đã cấu hình; JWKS URI phải được ràng buộc với issuer đó.
- Không fetch `jku`/`x5u` tùy ý từ JOSE header; `kid` chỉ chọn khóa trong JWKS tin cậy.
- Kiểm tra `iss`, `aud`, thời hạn, chữ ký và token profile; đúng issuer không có nghĩa đúng audience.
- Identity OIDC nên được định danh bằng `(iss, sub)`; email và `sub` đứng riêng không đủ để gộp tài khoản giữa issuer.
- Issuer, client, subject và tenant là các khái niệm khác nhau; một issuer có thể phục vụ nhiều tenant.
- Tenant selection phải dựa trên membership/relationship đã xác minh và lựa chọn trong danh sách server cho phép.
- Không tin `X-Tenant-ID`, URL path, body, email domain hoặc claim tenant chưa được định nghĩa semantics như bằng chứng quyền.
- Mỗi API request phải kiểm tra tenant context, audience/scope và quyền trên resource cụ thể.
- Dynamic onboarding, discovery, JWKS refresh, key rotation và issuer suspension đều là thay đổi trust boundary cần audit và kiểm thử.

## Tài liệu tham khảo

- [OpenID Connect Core 1.0 — Issuer Identifier and ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html)
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414.html)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html)
