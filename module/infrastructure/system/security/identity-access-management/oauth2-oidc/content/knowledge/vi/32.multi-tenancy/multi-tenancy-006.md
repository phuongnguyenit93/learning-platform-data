# Client registration và credential theo tenant

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, ta phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi trong ứng dụng web, mobile và dịch vụ. Bài này tập trung vào hệ thống nhiều tenant: cách đăng ký OAuth/OIDC client, gắn cấu hình và credential với đúng tenant, đồng thời ngăn một tenant sử dụng nhầm hoặc chiếm quyền tích hợp của tenant khác.

Các nguyên tắc áp dụng cho mọi ngôn ngữ, framework và nhà cung cấp. Tên tenant, client ID, issuer và credential là các khái niệm khác nhau; việc biết tenant ID hoặc client ID không chứng minh caller có quyền dùng credential của tenant đó.

## Vì sao client registration cần được quản lý theo tenant?

Trong mô hình SaaS nhiều tenant, một nền tảng có thể phục vụ nhiều tổ chức. Mỗi tổ chức có thể kết nối identity provider riêng, yêu cầu redirect URI riêng, chính sách xác thực khác nhau hoặc tích hợp API riêng. Nền tảng cũng có thể đăng ký một client tại authorization server để nhận token thay mặt người dùng hoặc workload.

Nếu mọi tenant dùng chung một cấu hình client và một credential mà không có ranh giới rõ ràng, sự cố tại một tenant có thể ảnh hưởng đến tenant khác. Ví dụ:

- Tenant A thay đổi client secret nhưng thao tác vô tình ghi đè secret của Tenant B.
- Callback của Tenant A nhận authorization response được khởi tạo cho Tenant B.
- Token hợp lệ từ issuer của Tenant A bị chấp nhận trong ngữ cảnh Tenant B.
- Quản trị viên của Tenant A sửa redirect URI hoặc scope dùng chung, làm thay đổi quyền của các tổ chức khác.
- Một secret dùng chung bị lộ buộc phải xoay vòng cho toàn bộ tenant và làm gián đoạn dịch vụ.

Quản lý theo tenant cần bảo đảm mỗi đăng ký client, credential, issuer, redirect URI, grant và chính sách được gắn với một tenant context đã xác minh. Cấu hình dùng chung chỉ phù hợp khi phạm vi dùng chung được thiết kế có chủ đích và các dữ liệu riêng của tenant vẫn được cô lập.

## Phân biệt tenant, issuer, client và credential

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Tenant | Ranh giới tổ chức, dữ liệu, quản trị và chính sách trong SaaS. | `tenant-acme` |
| Issuer (`iss`) | Authorization server hoặc realm phát hành token. | `https://id.example.test/tenant-acme` |
| Client (`client_id`) | Ứng dụng được đăng ký với authorization server. | `saas-acme-oidc` |
| Credential của client | Bằng chứng client dùng để xác thực tại token endpoint hoặc API quản trị. | Secret, private key hoặc chứng thư client. |
| Redirect URI | Callback đã đăng ký cho client. | `https://app.example.test/oidc/callback/acme` |
| Resource/Audience | API hoặc resource mà access token được phát hành cho. | `https://api.example.test/acme` |

`client_id` thường là định danh công khai, không phải mật khẩu. Client secret, private key và chứng thư có thể là credential bí mật. Tenant ID cũng không phải credential. Không cho phép một request truy cập tenant chỉ vì request chứa `tenant_id` tương ứng.

Trong OIDC, định danh tài khoản liên kết nên dựa trên cặp issuer và subject (`iss`, `sub`) theo hợp đồng của IdP. Subject có thể chỉ duy nhất trong phạm vi issuer hoặc pairwise sector; không dùng `sub` đơn lẻ để ghép người dùng xuyên tenant. Email cũng có thể thay đổi hoặc được tái sử dụng, vì vậy không nên là khóa liên kết duy nhất.

## Chọn mô hình client: dùng chung hay riêng cho từng tenant?

Không có một mô hình registration duy nhất cho mọi SaaS. Lựa chọn phụ thuộc ai kiểm soát authorization server, yêu cầu cô lập, loại client, số tenant và khả năng vận hành credential.

### Một client dùng chung cho nhiều tenant

Một client registration chung có thể phù hợp khi nền tảng SaaS là một ứng dụng duy nhất đăng nhập qua một authorization server chung. Tenant được xác định sau đăng nhập bằng claim đã xác minh, lựa chọn tổ chức được người dùng xác nhận hoặc ánh xạ membership nội bộ.

Ưu điểm là ít registration, ít credential cần xoay vòng và cấu hình vận hành đơn giản. Tuy nhiên, mọi tenant cùng phụ thuộc vào một client và redirect URI set. Cần tránh dùng tham số tenant tùy ý để thay đổi issuer, credential, redirect hoặc scope. Việc định tuyến tenant phải được kiểm tra bằng membership và chính sách phía server.

### Client registration riêng cho từng tenant

Registration riêng phù hợp khi mỗi tenant kết nối IdP riêng, có client ID/secret riêng, redirect URI riêng, consent riêng hoặc yêu cầu quản trị độc lập. Cấu hình mỗi tenant được lưu dưới một tenant identifier nội bộ và gắn với issuer cùng metadata đã được quản trị viên xác minh.

Ưu điểm là cô lập credential, redirect URI, grant và vòng đời. Có thể thu hồi hoặc xoay credential của một tenant mà ít ảnh hưởng tenant khác. Đổi lại, hệ thống cần quản lý nhiều registration, kiểm tra cấu hình và xử lý sự cố theo từng tenant.

### Mô hình kết hợp

Nền tảng có thể dùng một client chung cho đăng nhập vào chính SaaS, nhưng dùng registration riêng cho từng tenant khi kết nối hệ thống bên ngoài hoặc gọi API của khách hàng. Hai luồng có chủ sở hữu, issuer, resource và credential khác nhau; không gộp cấu hình chỉ vì chúng cùng phục vụ một tenant.

| Tiêu chí | Client dùng chung | Client riêng theo tenant |
|---|---|---|
| Số registration | Ít | Nhiều |
| Cô lập secret | Thường dùng credential chung hoặc không có secret với public client | Credential riêng cho từng tenant/client |
| Cấu hình redirect | Tập callback chung, cần kiểm soát chặt tenant routing | Có thể cấu hình riêng nhưng vẫn phải exact match |
| Thu hồi một tenant | Có thể ảnh hưởng nhiều tenant nếu credential/grant dùng chung | Có thể thu hồi riêng |
| Vận hành | Đơn giản hơn lúc đầu | Cần lifecycle và automation tốt |
| Phù hợp | Một ứng dụng/issuer chung với chính sách thống nhất | IdP, credential, consent hoặc yêu cầu cô lập khác nhau |

Không nên tạo client riêng chỉ để đưa tenant ID vào `client_id`; cũng không nên dùng client chung chỉ để giảm số bản ghi nếu điều đó làm mất khả năng cô lập chính sách và credential.

## Public client và confidential client trong môi trường nhiều tenant

Phân loại client dựa trên khả năng giữ bí mật credential:

- **Public client:** ứng dụng chạy trong browser hoặc thiết bị người dùng, nơi mã và cấu hình có thể bị trích xuất. Không nhúng client secret trong SPA hoặc native app. Dùng Authorization Code với PKCE `S256` và redirect URI phù hợp.
- **Confidential client:** backend hoặc workload có môi trường kiểm soát để bảo vệ credential. Có thể xác thực bằng client secret, private key hoặc chứng thư theo khả năng authorization server. Credential phải nằm trong secret manager/KMS/HSM hoặc cơ chế tương đương.

Một SPA không trở thành confidential client chỉ vì mỗi tenant có một client secret riêng được đóng gói trong JavaScript. Người dùng có thể tải bundle và lấy secret. Nếu cần giữ OAuth token phía server, cân nhắc Backend for Frontend: backend là OAuth client và trình duyệt dùng phiên cookie được bảo vệ.

Với confidential client theo tenant, credential cần được gắn với đúng registration và tenant record. Không dùng một secret toàn cục làm fallback khi không tìm thấy secret của tenant; fallback có thể biến lỗi ánh xạ tenant thành quyền truy cập chéo.

## Mô hình dữ liệu registration theo tenant

Một bản ghi cấu hình nội bộ có thể quản lý các thông tin sau:

| Trường | Mục đích | Quy tắc bảo vệ |
|---|---|---|
| `tenant_id` nội bộ | Liên kết registration với tổ chức. | Sinh và quản lý phía server; không dùng giá trị request làm bằng chứng quyền. |
| `issuer` | Định danh authorization server/realm. | Chỉ cập nhật sau khi xác minh và phê duyệt; so khớp chính xác khi xác minh token. |
| `client_id` | Định danh registration tại issuer. | Có thể lưu như metadata; không coi là secret. |
| `credential_ref` | Tham chiếu đến secret/key trong kho bảo mật. | Không lưu secret thô trong bảng cấu hình hoặc log. |
| `redirect_uris` | Danh sách callback được phép. | Quản lý theo registration, exact matching, thay đổi có phê duyệt. |
| `allowed_scopes` | Scope nền tảng cho phép client yêu cầu. | Giới hạn theo tenant, resource và tính năng đã bật. |
| `resource/audience` | API đích được phép nhận token. | Allowlist theo cấu hình tin cậy; không lấy URL tùy ý từ request. |
| `status` | Trạng thái registration: pending, active, suspended, disabled. | Chỉ chuyển trạng thái qua quy trình quản trị có audit. |
| `credential_version` | Phiên bản hoặc mã lần xoay credential. | Dùng để kiểm soát rollout và thu hồi bản cũ. |
| `created_by`, `updated_by` | Chủ thể quản trị thay đổi. | Lưu định danh quản trị viên và sự kiện audit, không lưu credential. |

Ví dụ cấu trúc khái niệm:

```json
{
  "tenant_id": "tenant-acme",
  "issuer": "https://id.example.test/tenant-acme",
  "client_id": "saas-acme-oidc",
  "credential_ref": "secret://oauth/tenant-acme/client-v3",
  "redirect_uris": [
    "https://app.example.test/oidc/callback/acme"
  ],
  "allowed_scopes": ["openid", "profile", "orders.read"],
  "resources": ["https://api.example.test/orders"],
  "status": "active",
  "credential_version": 3
}
```

Đây là mô hình minh họa, không phải schema bắt buộc của OAuth/OIDC. Có thể tách registration, credential reference và policy thành các bảng hoặc dịch vụ riêng. Điều quan trọng là quan hệ tenant được xác định ở phía server và các thao tác đọc/ghi đều kiểm tra quyền trên tenant đó.

## Onboarding một tenant và đăng ký client

Quy trình onboarding cần xác minh tenant có quyền cấu hình IdP và callback được yêu cầu. Một quy trình có kiểm soát thường gồm:

1. Tạo tenant nội bộ sau khi hoàn tất quy trình đăng ký tổ chức và xác minh quản trị viên.
2. Thu thập issuer/metadata từ quản trị viên hoặc nguồn cấu hình được phê duyệt; không tự động tin URL issuer do người dùng cuối gửi trong request đăng nhập.
3. Xác minh issuer, metadata endpoint, TLS, authorization endpoint, token endpoint, JWKS URI và các tính năng được hỗ trợ.
4. Đăng ký client tại authorization server bằng quy trình thủ công hoặc API quản trị được bảo vệ. Ghi nhận client ID và phương thức xác thực.
5. Đăng ký redirect URI chính xác cho client. Không dùng wildcard rộng hoặc open redirect để phục vụ nhiều tenant.
6. Nếu confidential client, tạo credential mới và lưu vào secret manager; chỉ lưu `credential_ref` trong cấu hình ứng dụng.
7. Cấu hình scope, resource/audience và grant tối thiểu cho chức năng tenant đã bật.
8. Thực hiện luồng đăng nhập thử, xác minh issuer/subject và kiểm tra token audience/scope trước khi kích hoạt.
9. Ghi audit người phê duyệt, thời điểm, issuer, client ID và thay đổi policy. Không ghi secret hoặc token.
10. Chuyển registration sang `active` sau khi các kiểm tra hoàn tất.

Nếu hỗ trợ Dynamic Client Registration, endpoint registration phải được bảo vệ theo chính sách của authorization server, ví dụ registration access token hoặc software statement khi phù hợp. Không mở endpoint đăng ký công khai để bất kỳ người dùng nào có thể tạo client và redirect URI tùy ý trong tenant.

### Discovery và SSRF

OIDC Discovery giúp client lấy metadata của issuer, nhưng URL discovery là dữ liệu cần được tin cậy và kiểm soát. Nếu người dùng có thể nhập issuer tùy ý rồi server tự fetch metadata/JWKS, kẻ tấn công có thể khiến backend truy cập địa chỉ nội bộ hoặc endpoint ngoài dự kiến.

- Chỉ cho phép issuer thuộc domain/nhà cung cấp đã được tổ chức phê duyệt hoặc yêu cầu xác minh thủ công.
- Kiểm tra scheme HTTPS, hostname, DNS/IP và redirect khi tải metadata theo chính sách chống SSRF.
- Chặn địa chỉ loopback, link-local, private network và metadata service không được phép.
- Không theo `jwks_uri`, `token_endpoint` hoặc URL từ metadata chưa xác minh nếu chúng vượt khỏi chính sách host/issuer.
- Gắn metadata và JWKS cache với đúng issuer; không chia sẻ cache khóa giữa các issuer chỉ vì cùng `kid`.

Issuer là định danh bảo mật, không chỉ là URL để truy cập. Khi xác minh token, `iss` phải khớp issuer đã gắn với tenant context của giao dịch.

## Quản lý credential theo tenant

### Tạo và lưu credential

Với confidential client, ưu tiên phương thức xác thực mạnh mà authorization server hỗ trợ. Client secret cần đủ entropy, được sinh bằng bộ sinh ngẫu nhiên mật mã và chỉ hiển thị/trao một lần theo quy trình an toàn. Với hệ thống hỗ trợ, có thể cân nhắc private_key_jwt hoặc mutual TLS để tránh dùng shared secret dài hạn.

Secret hoặc private key phải được lưu trong secret manager, KMS hoặc HSM với quyền truy cập tối thiểu. Ứng dụng chỉ nhận credential đúng tenant và đúng registration tại thời điểm cần sử dụng. Hạn chế quyền đọc secret theo workload identity; quản trị viên tenant không nên được xem secret thô sau khi cấu hình.

Không lưu secret trong:

- Mã nguồn, frontend bundle, mobile package hoặc file cấu hình được phân phối cho người dùng.
- Cơ sở dữ liệu tenant dưới dạng plaintext.
- Log, trace, crash report, ticket hỗ trợ hoặc thông báo chat.
- URL, query string hoặc tham số redirect.

### Xoay vòng credential

Credential cần có quy trình rotation và thu hồi. Một lần xoay vòng có thể thực hiện theo các bước:

1. Tạo credential mới cho đúng client/tenant và lưu vào secret manager với version mới.
2. Cấu hình authorization server chấp nhận credential mới; nếu hỗ trợ giai đoạn overlap, giới hạn thời gian cả hai credential cùng hợp lệ.
3. Cập nhật workload dùng `credential_ref` phiên bản mới và xác minh token request thành công.
4. Theo dõi lỗi xác thực client và xác nhận không còn workload sử dụng credential cũ.
5. Thu hồi credential cũ, xóa secret cũ khỏi vùng sử dụng và lưu audit metadata cần thiết.

Không để hai credential cùng hiệu lực vô thời hạn. Nếu secret bị lộ, thu hồi khẩn cấp và kiểm tra token/grant được phát hành trong khoảng thời gian bị ảnh hưởng. Xoay secret không tự động thu hồi access token đã phát hành; cần xử lý token và phiên theo chính sách riêng.

### Phân quyền truy cập secret

Secret access cần được kiểm tra theo cả workload identity lẫn tenant registration. Một service xử lý tenant A không nên đọc secret tenant B chỉ vì nó có quyền đọc chung một path. Dùng tên/namespace tách biệt, policy IAM giới hạn, audit truy cập và cơ chế chống nhầm tenant.

Khi một request xử lý nhiều tenant, cần lấy credential riêng cho từng thao tác và tránh giữ credential trong biến dùng chung có thể bị ghi đè giữa các request đồng thời. Không dùng cache key chỉ dựa trên `client_id` nếu client ID có thể trùng giữa các issuer; gắn cache với tenant và issuer/registration identity.

## Ràng buộc tenant trong Authorization Code Flow

Tenant context cần được xác lập trước khi bắt đầu giao dịch đăng nhập và được giữ xuyên suốt callback. Không suy ra tenant từ tham số callback sau khi nhận code.

Một giao dịch an toàn có thể gồm:

1. Người dùng chọn tổ chức hoặc được định tuyến đến tenant dựa trên domain/email đã xác minh và membership nội bộ.
2. Backend tra registration đang active của tenant, lấy issuer, client ID, redirect URI và credential policy từ cấu hình tin cậy.
3. Client tạo `state`, `code_verifier`, `code_challenge` và OIDC `nonce` mới; lưu transaction gắn với tenant, issuer, client ID và redirect URI.
4. Authorization request dùng redirect URI đã đăng ký, `state`, PKCE `S256`, scope và resource đã được policy cho phép.
5. Callback tra transaction theo state, xác nhận tenant/issuer/client khớp, rồi mới đổi code bằng verifier tương ứng.
6. Xác minh ID token theo issuer, audience, thời hạn, chữ ký và nonce; xác minh subject và membership tenant trước khi tạo phiên ứng dụng.
7. Xóa transaction tạm sau khi hoàn tất hoặc thất bại; không cho callback được replay.

Ví dụ dữ liệu transaction nội bộ:

```json
{
  "transaction_id": "tx-opaque-random",
  "tenant_id": "tenant-acme",
  "issuer": "https://id.example.test/tenant-acme",
  "client_id": "saas-acme-oidc",
  "redirect_uri": "https://app.example.test/oidc/callback/acme",
  "state_hash": "server-side-state-reference",
  "pkce_verifier_ref": "ephemeral-secret-reference",
  "nonce_hash": "server-side-nonce-reference",
  "expires_at": "short-lived-deadline"
}
```

Các giá trị trên chỉ minh họa. `state` và verifier phải được tạo ngẫu nhiên, bảo vệ khỏi lộ và gắn với đúng browser session. Với SPA public client, verifier nằm ở client theo thiết kế PKCE; backend-for-frontend có thể giữ transaction phía server. Không lưu code/token thô trong log.

## Xác minh token trong đúng tenant context

Một access token hoặc ID token hợp lệ về chữ ký vẫn có thể thuộc tenant khác. Thành phần xác minh cần biết tenant context đáng tin cậy trước khi chọn issuer, khóa và policy.

Với OIDC ID token, kiểm tra tối thiểu:

- `iss` khớp chính xác issuer đã gắn với registration/transaction.
- Chữ ký hợp lệ theo khóa thuộc JWKS của đúng issuer; thuật toán nằm trong allowlist.
- `aud` chứa client ID mong đợi; áp dụng quy tắc `azp` khi có nhiều audience.
- `exp`, `iat` và các điều kiện thời gian hợp lý.
- `nonce` khớp giao dịch đã khởi tạo nếu request có gửi nonce.
- `sub` được liên kết với đúng tenant và tài khoản theo issuer/subject mapping đã xác minh.

Với access token tại resource server, kiểm tra issuer, chữ ký hoặc trạng thái introspection, audience/resource, thời hạn, scope và tenant claim nếu hệ thống dùng claim đó. Tenant claim phải do issuer tin cậy phát hành và được kiểm tra với tenant context; không tin `X-Tenant-ID` hoặc tham số route một cách độc lập.

Ví dụ: token từ issuer Tenant A có `aud=orders-api` và `tenant_id=A`. Nếu request được định tuyến vào dữ liệu Tenant B, API phải từ chối hoặc xác định lại tenant theo token đã xác minh. Không được chỉ kiểm tra scope `orders.read` rồi truy vấn dữ liệu bằng tenant ID do client gửi.

Một số hệ thống dùng issuer riêng cho từng tenant; một số dùng issuer chung và claim tenant. Với issuer chung, cần kiểm tra claim tenant và membership theo chính sách. Với issuer riêng, cần ánh xạ issuer vào tenant đã được đăng ký. Không tự chọn JWKS URL từ token header hoặc từ tenant ID không đáng tin.

## Consent, scope và resource theo tenant

Quyền được cấp có thể khác nhau theo tenant. Tenant A chỉ cho phép `orders.read`, trong khi Tenant B có thể bật thêm `orders.update`. Hãy lưu chính sách allowed scope/resource theo registration hoặc tenant policy và kiểm tra trước khi gửi authorization request.

Consent của người dùng tại authorization server cần gắn với client, resource và scope tương ứng. Không dùng consent của Tenant A để suy ra người dùng đã đồng ý cho client hoặc resource khác ở Tenant B. Khi tenant thay đổi IdP hoặc registration, đánh giá lại grant và consent cũ.

Access token nên được cấp cho audience/resource cụ thể. Nếu một ứng dụng cần gọi API của nhiều tenant, xin token theo đúng issuer và resource đã cấu hình cho từng tenant. Không dùng một token của tenant này để gọi API của tenant khác chỉ vì API dùng chung hostname.

## Thay đổi cấu hình và quản trị tenant

Các thay đổi nhạy cảm cần kiểm soát quyền quản trị:

- Thay issuer, metadata URL hoặc JWKS URI.
- Thêm/sửa redirect URI.
- Tạo, xem một lần, xoay hoặc thu hồi client credential.
- Thay allowed scope, resource/audience hoặc grant type.
- Bật/tắt registration và thay đổi trạng thái tenant.
- Thêm hoặc gỡ administrator, owner hoặc integration operator.

Áp dụng phân quyền theo vai trò và tenant. Một quản trị viên tenant chỉ được sửa cấu hình tenant mình quản lý. Các thay đổi issuer, redirect URI hoặc credential có thể yêu cầu xác minh bổ sung, phê duyệt hai người hoặc thông báo cho owner khác. Ghi audit ai thay đổi, thời điểm, giá trị metadata trước/sau ở mức an toàn và kết quả kiểm tra; không ghi secret.

Không cho phép quản trị viên tenant tự đổi issuer sang endpoint tùy ý rồi backend tự động tin metadata mới. Quy trình thay issuer cần xác minh domain/IdP, kiểm tra ownership và cập nhật liên kết account có kiểm soát để tránh account takeover.

## Offboarding: tenant rời hệ thống

Khi tenant đóng tài khoản hoặc ngừng tích hợp, cần vô hiệu hóa quyền sử dụng registration và xử lý credential/token liên quan:

1. Xác thực yêu cầu offboarding từ owner có thẩm quyền.
2. Chuyển tenant và registration sang trạng thái suspended/disabled để chặn giao dịch mới.
3. Dừng workload và job sử dụng credential của tenant.
4. Thu hồi client secret, private key, chứng thư hoặc registration phía authorization server theo khả năng hỗ trợ.
5. Thu hồi refresh token, grant và consent liên quan; xử lý access token còn hiệu lực tại resource server.
6. Xóa cache issuer/JWKS/credential theo tenant và vô hiệu hóa các session liên quan.
7. Xử lý dữ liệu tenant, log, backup và nghĩa vụ lưu giữ theo chính sách dữ liệu riêng.
8. Xác nhận các dịch vụ phụ thuộc không còn gọi bằng credential cũ; ghi audit kết quả.

Nếu dùng JWT tự xác minh, thu hồi client secret không làm chữ ký của access token cũ mất hiệu lực. Resource server cần cơ chế kiểm tra trạng thái, denylist, phiên bản grant, sự kiện thu hồi hoặc thời hạn token ngắn theo mô hình rủi ro. Offboarding phải tính cả token đã phát hành trước khi registration bị tắt.

## Ví dụ: SaaS kết nối hai IdP khách hàng

Một nền tảng quản lý đơn hàng phục vụ hai tổ chức Acme và Northwind. Mỗi tổ chức có IdP riêng:

| Thuộc tính | Acme | Northwind |
|---|---|---|
| Tenant ID nội bộ | `tenant-acme` | `tenant-northwind` |
| Issuer | `https://login.acme.example/` | `https://identity.northwind.example/` |
| Client ID | `orders-acme` | `orders-northwind` |
| Credential | Secret version 4 trong secret manager | Private key reference version 2 |
| Redirect URI | `https://saas.example.test/callback/acme` | `https://saas.example.test/callback/northwind` |
| Scope cho phép | `openid profile orders.read` | `openid profile orders.read orders.update` |

Khi người dùng chọn Acme, backend tra registration của `tenant-acme`, tạo transaction gắn với issuer và client Acme, rồi chuyển browser đến IdP Acme. Callback chỉ được chấp nhận nếu state tìm về đúng transaction. ID token phải có issuer Acme và audience là client Acme. Sau đó ứng dụng kiểm tra người dùng thuộc tenant Acme trước khi tạo phiên và truy cập dữ liệu.

Nếu người dùng cố sửa tham số tenant thành Northwind sau khi đăng nhập, ứng dụng không được đổi tenant context chỉ dựa trên tham số đó. Muốn chuyển sang Northwind, người dùng phải đi qua quy trình chọn tenant và xác thực/membership phù hợp. Token Acme không được dùng để truy cập dữ liệu Northwind.

## Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng một secret toàn cục cho mọi tenant | Một lần lộ secret ảnh hưởng toàn bộ khách hàng. | Credential riêng theo registration khi cần cô lập; nếu dùng chung phải có lý do và kiểm soát rõ. |
| Nhúng secret tenant vào SPA/mobile | Credential có thể bị trích xuất từ bundle/gói ứng dụng. | Public client dùng PKCE; giữ credential ở backend nếu cần confidential client. |
| Chọn tenant chỉ từ request parameter | Kẻ tấn công có thể đổi tenant context và truy cập chéo dữ liệu. | Xác minh membership và gắn tenant vào transaction/session phía server. |
| Chỉ kiểm tra client ID | Client ID không phải bí mật và có thể không duy nhất giữa issuer. | Kết hợp tenant, issuer, registration và phương thức xác thực client. |
| Dùng chung cache JWKS chỉ theo `kid` | Khóa của issuer khác có thể bị dùng nhầm. | Namespace cache theo issuer và tenant registration; xác minh `iss`. |
| Cho phép issuer URL tùy ý | Có thể dẫn đến SSRF hoặc tin IdP giả. | Allowlist/phê duyệt issuer và bảo vệ discovery/metadata fetch. |
| Redirect URI wildcard rộng | Callback của tenant có thể bị nhận bởi host/subdomain không tin cậy. | Exact match và registration riêng theo chính sách. |
| Secret không có rotation | Credential cũ bị lộ có thể tiếp tục được dùng. | Versioning, overlap ngắn, xác minh rollout và thu hồi bản cũ. |
| Xóa registration nhưng quên token đã phát hành | API có thể tiếp tục chấp nhận JWT cũ. | Thu hồi grant/refresh token và kiểm soát access token còn hạn. |
| Quản trị viên tenant sửa cấu hình tenant khác | Mất ranh giới quản trị. | Authorization theo tenant ở mọi thao tác quản trị và audit. |

## Checklist thiết kế và vận hành

- [ ] Xác định mô hình client dùng chung, riêng theo tenant hoặc kết hợp và ghi rõ lý do.
- [ ] Mỗi registration gắn với tenant, issuer, client ID, redirect URI, resource và policy rõ ràng.
- [ ] Phân loại public/confidential client theo khả năng giữ bí mật thực tế.
- [ ] Không nhúng client secret vào frontend hoặc native package.
- [ ] Lưu secret/private key trong secret manager/KMS/HSM; cấu hình chỉ giữ reference.
- [ ] Giới hạn workload được đọc credential đúng tenant và đúng registration.
- [ ] Có version, rotation, overlap có hạn, thu hồi và audit cho credential.
- [ ] Xác minh issuer/metadata trước khi kích hoạt tenant; chống SSRF khi discovery/JWKS fetch.
- [ ] Đăng ký redirect URI chính xác; ràng buộc callback transaction với tenant và issuer.
- [ ] Dùng Authorization Code với PKCE `S256` cho public client; kiểm tra `state` và OIDC `nonce`.
- [ ] Xác minh issuer, audience, thời hạn, chữ ký/trạng thái, scope và tenant context của token.
- [ ] Không tin tenant ID từ header/query nếu chưa kiểm tra membership và policy.
- [ ] Namespace cache theo tenant/issuer/registration; không dùng `kid` đơn lẻ.
- [ ] Giới hạn scope, resource và consent theo tenant.
- [ ] Có quy trình onboarding, thay đổi cấu hình, suspension và offboarding.
- [ ] Kiểm thử tenant A không đọc secret, token, session, JWKS cache hoặc dữ liệu của tenant B.

Client registration và credential theo tenant là một phần của ranh giới cô lập trong SaaS nhiều tổ chức. Khi tenant context, issuer, client, redirect URI và credential được liên kết rõ ràng, hệ thống có thể cấp quyền đúng tổ chức, xoay hoặc thu hồi tích hợp riêng lẻ và ngăn cấu hình của một tenant ảnh hưởng đến tenant khác.
