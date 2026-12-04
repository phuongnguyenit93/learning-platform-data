# Ràng buộc cấu hình theo từng môi trường

Một hệ thống OAuth 2.0/OpenID Connect thường chạy qua nhiều môi trường như local development, development dùng chung, test, staging và production. Mỗi môi trường có authorization server, client registration, redirect URI, resource server, khóa ký, secret, cookie và dữ liệu riêng. Nếu cấu hình bị trộn, ứng dụng có thể gửi người dùng đến sai nơi đăng nhập, chấp nhận token phát hành cho môi trường khác, ghi credential production vào log thử nghiệm hoặc chuyển dữ liệu thật vào hệ thống kiểm thử.

Mỗi môi trường cần được xem là một ranh giới tin cậy riêng. Client ID, issuer, audience, callback, JWKS trust, credential và policy phải được ràng buộc với môi trường đã chọn. Việc chọn môi trường phải đến từ cấu hình triển khai đáng tin cậy, không lấy từ query parameter, header hoặc dữ liệu do người dùng điều khiển.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này hướng dẫn cách ràng buộc cấu hình OAuth/OIDC theo từng môi trường, quản lý cấu hình và secret, ngăn token cross-environment, kiểm tra cấu hình trước khi promotion và vận hành thay đổi an toàn. Nội dung áp dụng cho web, mobile, API và service-to-service; không phụ thuộc Java, Spring hoặc Spring Security.

## Vì sao phải tách cấu hình theo môi trường?

Các môi trường phục vụ mục đích khác nhau:

- **Local development:** chạy trên máy cá nhân, thường dùng callback loopback hoặc môi trường giả lập.
- **Development:** tích hợp sớm, dữ liệu thử nghiệm và thay đổi thường xuyên.
- **Test/QA:** kiểm tra chức năng, bảo mật và tương thích với dữ liệu tổng hợp.
- **Staging/pre-production:** mô phỏng cấu hình production để kiểm thử phát hành.
- **Production:** phục vụ người dùng thật, dữ liệu thật và giao dịch thật.

Nếu dùng chung credential hoặc trust giữa các môi trường, sự cố ở môi trường có kiểm soát yếu hơn có thể ảnh hưởng production. Ví dụ:

- Token do issuer development phát hành bị API production chấp nhận vì validator tin một JWKS hoặc issuer quá rộng.
- Callback của staging được đăng ký trong client production, tạo thêm đường chuyển hướng không cần thiết.
- Secret production được sao chép vào CI của test, log hoặc máy phát triển.
- Client ID dùng chung khiến audit không phân biệt được request từ staging hay production.
- Resource server chấp nhận audience tổng quát nên token test có thể gọi API thật.
- Cấu hình mặc định tự chuyển sang endpoint production khi biến môi trường bị thiếu.

Tách môi trường giúp giới hạn tác động, dễ thu hồi credential và làm cho audit chỉ rõ request đến từ đâu.

## Mỗi môi trường là một trust boundary

Một cấu hình OAuth/OIDC hoàn chỉnh không chỉ là URL của authorization server. Nó gồm các thành phần liên quan và phải được kiểm tra như một bộ:

| Thành phần | Ràng buộc theo môi trường |
|---|---|
| Issuer/OP | Issuer riêng hoặc trust configuration riêng, được pin theo môi trường |
| Discovery metadata | Chỉ lấy từ issuer đã cấu hình; xác minh issuer trong metadata khớp chính xác |
| Client registration | Client ID riêng; client authentication và redirect URI theo môi trường |
| Redirect/callback URI | Danh sách chính xác, không wildcard; callback dev không được dùng ở production |
| Post-logout redirect URI | Đăng ký riêng và kiểm tra chính xác |
| Resource/audience | Audience dành riêng cho API của môi trường |
| Scope/authorization policy | Quyền chỉ đủ cho môi trường và chức năng cần thiết |
| Signing keys/JWKS | Khóa ký và trust store không dùng chung tùy tiện giữa môi trường |
| Client secret/private key | Secret riêng, lưu trong secret manager hoặc KMS phù hợp |
| Cookie/session | Domain, Secure, SameSite, tên cookie và session store riêng |
| CORS/origin | Allowlist origin đúng môi trường; không wildcard cùng credentials |
| API endpoint | Base URL và network route của đúng môi trường |
| Logging/monitoring | Không trộn dữ liệu nhạy cảm; phân tách quyền truy cập và retention |
| Data store | Tài khoản, database, bucket, queue và dữ liệu test riêng |

Một môi trường phải có cấu hình rõ ràng cho từng thành phần. Không nên để một giá trị thiếu rồi tự lấy giá trị từ môi trường khác.

## Ma trận cấu hình tham khảo

Ví dụ dưới đây minh họa cách tách môi trường. URL và identifier là giá trị giả lập:

| Cấu hình | Development | Test | Staging | Production |
|---|---|---|---|---|
| Issuer | https://id.dev.example.test/ | https://id.test.example.test/ | https://id.staging.example.test/ | https://id.example.com/ |
| Client ID | portal-dev | portal-test | portal-staging | portal-prod |
| Callback | https://portal.dev.example.test/oidc/callback | https://portal.test.example.test/oidc/callback | https://portal.staging.example.test/oidc/callback | https://portal.example.com/oidc/callback |
| API audience | https://api.dev.example.test/ | https://api.test.example.test/ | https://api.staging.example.test/ | https://api.example.com/ |
| Cookie domain | portal.dev.example.test | portal.test.example.test | portal.staging.example.test | portal.example.com |
| Signing key | Dev key set | Test key set | Staging key set | Production key set |
| Client credential | Dev secret/key | Test secret/key | Staging secret/key | Production secret/key |
| Data | Synthetic | Test fixture | Synthetic/masked | Production data |

Không cần mọi tổ chức phải dùng bốn issuer vật lý riêng nếu nhà cung cấp hỗ trợ tenant hoặc realm tách biệt. Nhưng trust configuration, client registration, key, audience và policy phải tách đủ để token từ môi trường này không thể được dùng ở môi trường khác. Nếu cùng một issuer phục vụ nhiều môi trường, cần có cách phân vùng issuer/tenant/client và kiểm tra rõ ràng; không dựa vào tên hiển thị.

## Ràng buộc issuer và discovery metadata

Issuer là định danh của authorization server/OpenID Provider. Client cần biết trước issuer đáng tin cậy cho môi trường đang chạy. Không lấy issuer tùy ý từ URL do người dùng gửi, request parameter, tenant header hoặc callback.

Khi dùng discovery:

1. Chọn issuer từ cấu hình triển khai đã được phê duyệt.
2. Tạo discovery URL theo quy tắc của OIDC Discovery hoặc OAuth Authorization Server Metadata.
3. Lấy metadata qua TLS và kiểm tra trường issuer khớp chính xác với issuer đã cấu hình.
4. Chỉ sử dụng authorization endpoint, token endpoint, JWKS URI và các endpoint khác từ metadata đã xác minh.
5. Cache metadata theo issuer; không dùng cache chung cho các issuer khác nhau.
6. Khi metadata thay đổi, áp dụng quy trình cập nhật trust có kiểm soát.

Không tự động discovery issuer dựa trên email domain hoặc query parameter mà không có allowlist và quy trình xác minh. Nếu ứng dụng hỗ trợ nhiều tenant/IdP, mapping tenant-to-issuer phải đến từ cấu hình quản trị đáng tin cậy.

Issuer của staging và production cần được phân biệt trong validator. Token có iss của staging phải bị từ chối ở production ngay cả khi chữ ký được tạo bằng một khóa mà hệ thống khác cũng tin cậy.

## Client registration và redirect URI

Mỗi môi trường nên có client registration riêng. Điều này giúp audit, giới hạn callback, xoay vòng credential và thu hồi độc lập.

Các nguyên tắc:

- Dùng client ID khác nhau cho dev, test, staging và production.
- Đăng ký redirect URI đầy đủ và chính xác; tránh wildcard hoặc pattern quá rộng.
- Không đăng ký callback localhost, IP loopback hoặc custom scheme thử nghiệm trong client production nếu không có yêu cầu native-app đã được đánh giá.
- Tách post_logout_redirect_uri theo môi trường.
- Không cho phép redirect URI tùy ý từ query parameter.
- Public client như SPA/native app không giữ client secret; dùng Authorization Code Flow với PKCE.
- Confidential client dùng client authentication phù hợp và credential riêng theo môi trường.
- Khi đổi domain hoặc callback, cập nhật registration và kiểm thử trước khi phát hành.

Ví dụ callback:

~~~text
Development: https://portal.dev.example.test/oidc/callback
Staging:     https://portal.staging.example.test/oidc/callback
Production:  https://portal.example.com/oidc/callback
~~~

Một callback của staging không nên được dùng để nhận authorization response cho production. Redirect URI phải được kiểm tra chính xác theo đăng ký client, không chỉ kiểm tra hostname hoặc suffix.

## Audience, resource và scope theo môi trường

Access token được phát hành cho resource server hoặc resource cụ thể. API production chỉ chấp nhận token có issuer và audience phù hợp với production.

Ví dụ:

~~~text
Development API audience:
  https://api.dev.example.test/

Production API audience:
  https://api.example.com/
~~~

Không dùng audience tổng quát như api cho tất cả môi trường nếu điều đó khiến resource server không phân biệt được token. Resource server cần kiểm tra:

- Issuer thuộc trust configuration production.
- Audience chứa identifier của chính API production.
- Thời hạn, chữ ký hoặc trạng thái token hợp lệ.
- Scope/permission phù hợp với endpoint.
- Sender constraint nếu token được ràng buộc với khóa.
- Tenant/resource ownership và policy nghiệp vụ.

Scope có thể giống tên giữa các môi trường, nhưng quyền thực tế phải được cấu hình riêng. Ví dụ payments.create ở staging chỉ tác động dữ liệu giả lập; không được ánh xạ đến quyền tạo thanh toán production.

Không dùng access token của staging để gọi production API chỉ vì cả hai API có cùng endpoint path hoặc cùng schema.

## Tách signing key, JWKS và trust store

Signing key phát hành token là tài sản bảo mật quan trọng. Không dùng một private key chung cho development và production nếu có thể tách riêng.

Các nguyên tắc:

- Mỗi issuer hoặc môi trường có key set và quy trình quản lý riêng.
- Production private key nằm trong HSM/KMS hoặc vùng bảo vệ phù hợp; hạn chế người và workload có thể ký.
- Không sao chép private key production vào máy cá nhân, CI test hoặc staging.
- JWKS public có thể được công bố, nhưng resource server phải lấy từ JWKS URI thuộc issuer đã tin cậy.
- Không ghép nhiều JWKS vào một key store chung rồi xác minh token mà không kiểm tra issuer.
- Kiểm tra kid trong phạm vi JWKS của issuer tương ứng; không tìm kid trên mọi môi trường.
- Xoay vòng khóa theo kế hoạch, có thời gian overlap và khả năng thu hồi khẩn cấp.
- Ghi audit hoạt động key management, không ghi private key hoặc token.

Nếu staging và production vô tình dùng chung key, một token được ký bởi staging có thể vượt qua bước xác minh chữ ký ở production nếu validator không kiểm tra issuer/audience. Tách key giúp giảm rủi ro nhưng không thay thế kiểm tra issuer, audience và token profile.

## Quản lý client secret và private key

Credential phải được tách theo client và môi trường:

- Lưu confidential client secret trong secret manager; không lưu trong source control hoặc file cấu hình public.
- Dùng private_key_jwt hoặc mTLS khi phù hợp với profile; private key riêng theo client và môi trường.
- Không nhúng client secret trong SPA hoặc mobile binary.
- Không dùng secret production trong pipeline test, fixture, local environment hoặc screenshot.
- Cấp quyền đọc secret theo workload identity và nguyên tắc least privilege.
- Hỗ trợ rotation, versioning và thu hồi; không hard-code secret trong image hoặc artifact dùng chung.
- Che credential trong log, trace, crash report và thông báo lỗi.

Public client không có khả năng giữ bí mật dùng chung. Với SPA và native app, client ID không phải secret; bảo vệ luồng bằng PKCE, redirect URI, token lifecycle và các cơ chế sender constraint khi phù hợp.

Ví dụ cấu trúc secret reference:

~~~text
OIDC_CLIENT_SECRET_REF=secret://identity/portal/staging/client-secret
OIDC_SIGNING_KEY_REF=kms://identity/portal/staging/signing-key
~~~

Đây là định danh tham chiếu giả lập. Giá trị secret thật chỉ được tải vào workload được cấp quyền khi chạy; không commit secret value vào repository.

## Cookie, session và CORS theo môi trường

Cookie và session cũng phải tách theo host và môi trường:

- Dùng host riêng cho dev, staging và production khi có thể.
- Không đặt Domain quá rộng để cookie production được gửi đến subdomain thử nghiệm.
- Cookie session production phải dùng Secure và HttpOnly; chọn SameSite theo luồng đăng nhập và yêu cầu CSRF.
- Đặt tên cookie khác nhau nếu môi trường có thể cùng chạy dưới một browser profile.
- Dùng session store riêng; không chia sẻ session database giữa staging và production.
- Hủy session cũ khi thay đổi cấu hình issuer/client hoặc khi có sự cố credential.

CORS allowlist phải liệt kê origin cụ thể của từng môi trường. Không dùng Access-Control-Allow-Origin: * cùng credentialed request. Không phản chiếu Origin tùy ý từ request. CORS không thay thế CSRF protection hoặc authorization.

Nếu ứng dụng dùng cookie cho session, kiểm tra CSRF token, Origin/Referer và SameSite theo threat model. Một origin staging không được phép gửi credential đến API production chỉ vì hai môi trường dùng chung một parent domain.

## Cấu hình native/mobile theo môi trường

Ứng dụng native có thêm các ràng buộc về bundle identifier, application ID, signing certificate và redirect URI:

- Tách app identifier hoặc registration theo môi trường khi nền tảng và quy trình phát hành yêu cầu.
- Đăng ký redirect URI đúng với app/environment.
- Dùng universal link/app link đã xác minh domain hoặc custom scheme được thiết kế an toàn; không để hai ứng dụng khác nhau cùng nhận callback không kiểm soát.
- Không đưa client secret vào binary.
- Tách API base URL, issuer, client ID và resource/audience.
- Không dùng refresh token production trong bản build debug hoặc test.
- Dùng secure storage của hệ điều hành cho credential; không đưa token vào log hoặc backup không được bảo vệ.

Một bản build debug được ký bằng key thử nghiệm không nên có khả năng truy cập issuer hoặc API production theo mặc định. Nếu có yêu cầu kiểm thử production, phải có quy trình phê duyệt, client riêng và quyền giới hạn.

## Cấu hình service-to-service

Workload và batch job cũng cần credential riêng theo môi trường:

| Thành phần | Development | Production |
|---|---|---|
| Client identity | orders-worker-dev | orders-worker-prod |
| Credential | Key/secret dev | Key/certificate production |
| Audience | Orders API dev | Orders API production |
| Scope | orders.read trên dữ liệu test | orders.read hoặc quyền cần thiết trên dữ liệu thật |
| Network | Mạng dev | Mạng production và policy riêng |
| Audit | Log dev | Audit production có kiểm soát truy cập |

Không dùng một service account có quyền admin trên mọi môi trường. Workload production nên lấy credential bằng workload identity hoặc secret manager được kiểm soát, và chỉ có quyền truy cập resource cần thiết.

Nếu một service gọi service khác, token phải có audience phù hợp với API đích. Không chuyển tiếp token production qua môi trường test hoặc ngược lại. Nếu cần đổi audience, dùng Token Exchange hoặc cơ chế cấp token được hỗ trợ và policy phải giới hạn quyền.

## Cấu hình như dữ liệu có kiểu và kiểm tra khi khởi động

Không nên rải URL và credential qua nhiều biến môi trường không có kiểm tra. Hãy định nghĩa một schema cấu hình rõ ràng và validate trước khi ứng dụng nhận traffic.

Ví dụ cấu trúc không chứa secret:

~~~yaml
environment: staging
oidc:
  issuer: https://id.staging.example.test/
  client_id: portal-staging
  redirect_uri: https://portal.staging.example.test/oidc/callback
  post_logout_redirect_uri: https://portal.staging.example.test/logged-out
  audience: https://api.staging.example.test/
  scopes:
    - openid
    - profile
    - orders.read
  jwks_cache_seconds: 300
  client_secret_ref: secret://identity/portal/staging/client-secret
~~~

Ví dụ này chỉ minh họa schema. Secret value không nằm trong file. Cấu hình thực tế cần định nghĩa kiểu dữ liệu, required fields, allowed issuer, URL scheme, redirect allowlist, scope và giới hạn TTL.

Kiểm tra lúc khởi động có thể gồm:

1. Environment name thuộc danh sách được phê duyệt.
2. Issuer khớp allowlist dành cho môi trường.
3. Discovery metadata trả issuer chính xác.
4. Authorization/token/JWKS endpoint dùng HTTPS trong môi trường dùng chung và production.
5. Client ID có registration tương ứng với issuer.
6. Redirect URI và post-logout redirect URI khớp danh sách đã đăng ký.
7. Audience thuộc resource server của môi trường.
8. Secret reference trỏ đúng namespace và workload có quyền đọc.
9. Không có secret value trong config artifact hoặc log.
10. Production không dùng localhost, test hostname, signing key hoặc client credential của non-production.

Nếu kiểm tra thất bại, ứng dụng phải fail closed và không nhận traffic. Không tự thay issuer hoặc audience bằng giá trị mặc định production.

## Chọn môi trường từ nguồn đáng tin cậy

Môi trường phải được xác định bởi deployment manifest, workload identity, secret namespace hoặc cấu hình được quản trị. Không chọn issuer bằng cách đọc:

- Query parameter như env=prod.
- Header X-Environment do client gửi.
- Hostname chưa được allowlist.
- Email domain do người dùng nhập.
- Giá trị tenant hoặc callback chưa được xác minh.

Nếu một ứng dụng phục vụ nhiều tenant/issuer, cần mapping tenant-to-issuer được quản trị và kiểm tra. Đây là lựa chọn trust configuration theo tenant, không phải quyền để client tùy ý chọn issuer.

Không cho phép request production điều khiển discovery đến URL tùy ý. Việc này có thể dẫn đến SSRF, issuer mix-up hoặc tin nhầm metadata/keys của attacker.

## Quản lý cấu hình bằng versioning và promotion

Cấu hình nên được quản lý như artifact có version, review và lịch sử thay đổi:

- Lưu cấu hình không chứa secret trong repository hoặc hệ thống quản lý cấu hình có kiểm soát.
- Dùng schema validation và policy-as-code để phát hiện cấu hình không hợp lệ.
- Review thay đổi issuer, audience, redirect URI, CORS, scope và key reference.
- Tách secret reference theo môi trường; secret value được quản lý trong secret manager.
- Promotion artifact qua môi trường phải có bước binding với environment-specific values.
- Không sao chép nguyên file cấu hình staging sang production nếu còn endpoint/identifier staging.
- Ghi lại phiên bản config đã triển khai và người phê duyệt.
- Theo dõi drift giữa cấu hình mong muốn và cấu hình thực tế ở authorization server/client registration.

Một artifact ứng dụng có thể giống nhau giữa staging và production; cấu hình runtime và credential phải được inject theo môi trường. Điều này giảm khác biệt binary nhưng vẫn giữ trust boundary riêng.

## Promotion từ staging sang production

Trước khi promotion:

1. Xác nhận issuer production và metadata được quản trị đúng.
2. Tạo hoặc xác minh client registration production riêng.
3. Đăng ký callback và post-logout URI production chính xác.
4. Xác minh audience/resource production và scope tối thiểu.
5. Cấu hình signing key, client credential và secret reference production.
6. Kiểm tra cookie, CORS, TLS, session store và network policy.
7. Xác minh production không tin issuer/JWKS/key của dev, test hoặc staging.
8. Chạy smoke test bằng tài khoản và dữ liệu production được phép, không dùng credential staging.
9. Kiểm tra logging/trace không chứa token hoặc PII không cần thiết.
10. Có kế hoạch rollback và thu hồi credential nếu phát hiện cấu hình sai.

Promotion không có nghĩa đưa dữ liệu test hoặc secret staging sang production. Dữ liệu thật chỉ được dùng trong production theo quyền và quy trình được phê duyệt.

## Kiểm thử chống cross-environment token

Negative test phải chứng minh token của môi trường này không thể gọi API môi trường khác:

| Test case | Kết quả mong đợi |
|---|---|
| Token dev gửi đến API production | Từ chối vì issuer/audience không khớp |
| Token staging gửi đến API test | Từ chối nếu trust/audience không được cấu hình rõ |
| ID token dùng gọi resource API | Từ chối; API chỉ nhận access token theo profile |
| Token production có chữ ký hợp lệ nhưng audience là API khác | Từ chối |
| Token đúng issuer nhưng client/subject không có scope | Từ chối theo authorization policy |
| Callback staging gửi đến client production | Authorization server từ chối redirect URI không đăng ký |
| Origin dev gọi API production bằng cookie | Bị chặn theo CORS/CSRF và session policy |
| Thiếu issuer config khi khởi động production | Ứng dụng fail closed |
| Secret reference trỏ namespace staging trong production | Deployment validation từ chối |
| JWKS cache còn khóa của issuer cũ không còn tin cậy | Token theo khóa bị thu hồi phải bị từ chối theo quy trình cập nhật trust |
| Client gửi header environment=production từ staging | Không thay đổi môi trường trust của workload |
| Log/trace chứa Authorization header | Test phát hiện và pipeline phải loại bỏ/redact |

Nên kiểm thử cả đường đi trực tiếp đến resource server và đường qua gateway. Nếu API có thể bị gọi bỏ qua gateway, bản thân API vẫn phải xác minh token và policy.

## Xoay vòng và thu hồi credential theo môi trường

Credential production cần quy trình rotation độc lập:

- Xoay client secret/private key theo client và môi trường.
- Xoay signing key với JWKS publication, thời gian overlap và cache policy phù hợp.
- Xoay certificate mTLS trước ngày hết hạn.
- Thu hồi credential bị lộ mà không làm ảnh hưởng môi trường khác.
- Xác minh tất cả node, gateway và resource server đã nhận key/trust update.
- Theo dõi token cũ còn được chấp nhận đến khi hết TTL hoặc trạng thái thu hồi được truyền đến nơi xác minh.

Không thu hồi key production chỉ vì test key bị lộ nếu chúng thực sự tách biệt; ngược lại, nếu phát hiện dùng chung key hoặc trust store sai, phải đánh giá phạm vi ảnh hưởng rộng hơn và xử lý như sự cố production.

Khi xoay signing key, validator cần xử lý kid và JWKS theo issuer đúng. Không xóa key cũ trước khi token hợp lệ cuối cùng được ký bằng key đó hết hạn, trừ khi key bị xâm phạm và cần thu hồi khẩn cấp. Trong sự cố compromise, ưu tiên chặn token được ký bởi key bị lộ và chấp nhận tác động đến phiên đăng nhập.

## Rollback và xử lý cấu hình sai

Rollback phải đưa ứng dụng về một phiên bản cấu hình đã được xác minh, không mở rộng trust:

- Lưu version cấu hình trước đó và biết chính xác issuer/client/audience của version đó.
- Không rollback sang cấu hình chứa secret đã bị thu hồi hoặc endpoint không còn tin cậy.
- Nếu callback production đổi, giữ callback cũ chỉ trong khoảng thời gian migration đã phê duyệt.
- Không tạm thời thêm wildcard redirect URI để khắc phục lỗi đăng nhập.
- Không tạm thời tin tất cả issuer/JWKS để xử lý lỗi token.
- Nếu credential bị lộ, không rollback bằng cách khôi phục credential cũ.
- Nếu môi trường bị trộn, dừng traffic nhạy cảm, cô lập trust và xác minh token/session đã phát hành.

Khi issuer hoặc audience sai, fail closed. Thông báo lỗi vận hành cần đủ để xử lý nhưng không tiết lộ token, secret hoặc dữ liệu cá nhân.

## Ví dụ: triển khai cùng một portal ở staging và production

Một portal quản lý đơn hàng dùng OIDC đăng nhập và OAuth access token để gọi Orders API:

1. Staging có issuer, client ID, callback và audience riêng; dữ liệu là đơn hàng tổng hợp.
2. Production có issuer, client ID, callback và audience riêng; dữ liệu là đơn hàng thật.
3. Bản build portal giống nhau, nhưng runtime config được inject từ namespace tương ứng.
4. Backend xác minh issuer, audience, chữ ký, exp và scope trước khi gọi Orders API.
5. Token staging chỉ được chấp nhận bởi Orders API staging. Production không tin issuer hoặc key của staging.
6. Client secret và signing key production được lấy từ secret manager/KMS production; pipeline staging không có quyền đọc.
7. Trước promotion, nhóm triển khai chạy negative test dùng token staging gọi production và xác nhận bị từ chối.
8. Sau promotion, dashboard tách metric theo environment/client ID và log chỉ chứa request ID, không ghi token.
9. Nếu staging credential bị lộ, nhóm vận hành thu hồi credential staging mà không cần thay key production khi đã xác nhận trust được tách biệt.

Thiết kế này cho phép dùng cùng mã ứng dụng nhưng giữ danh tính client, trust, token và dữ liệu của mỗi môi trường độc lập.

## Những lỗi thường gặp

- Dùng chung client ID, client secret hoặc signing key giữa staging và production.
- Để production trust JWKS của dev/test.
- Chỉ kiểm tra chữ ký mà không kiểm tra issuer và audience.
- Dùng redirect URI wildcard hoặc callback localhost trong client production.
- Lấy issuer từ query parameter hoặc header do client gửi.
- Dùng audience chung khiến token cross-environment được chấp nhận.
- Dùng secret production trong CI/test hoặc file cấu hình nằm trong repository.
- Cho CORS wildcard cùng credentialed request.
- Dùng cookie domain quá rộng khiến cookie production đi đến subdomain thử nghiệm.
- Chia sẻ session store hoặc token cache giữa staging và production.
- Tự động fallback sang endpoint production khi config môi trường bị thiếu.
- Copy nguyên config staging sang production mà không thay identifier/secret reference.
- Cho rằng staging giống production nên có thể dùng dữ liệu hoặc credential thật.
- Xoay key nhưng không cập nhật JWKS/cache ở mọi resource server.
- Rollback bằng cách mở rộng issuer, redirect URI hoặc trust store.

## Checklist triển khai

- [ ] Mỗi môi trường có issuer/trust configuration được pin và xác minh.
- [ ] Mỗi môi trường có client registration và client ID riêng.
- [ ] Redirect URI và post-logout redirect URI đăng ký chính xác theo môi trường.
- [ ] Audience/resource riêng và được resource server kiểm tra.
- [ ] Scope/policy production không được thừa hưởng quyền rộng từ test.
- [ ] Signing key, JWKS trust, client secret và certificate được tách theo môi trường.
- [ ] Secret value chỉ nằm trong secret manager/KMS phù hợp; không commit hoặc log.
- [ ] Cookie/session store và CORS origin được tách riêng.
- [ ] Mobile app identifier, signing identity và redirect URI được cấu hình theo bản build.
- [ ] Workload/service identity có credential và audience riêng.
- [ ] Môi trường được chọn từ deployment config đáng tin cậy, không từ request.
- [ ] Startup validation fail closed khi issuer, audience, callback hoặc secret reference sai.
- [ ] Cấu hình có version, review, promotion và drift detection.
- [ ] Có negative test cho token cross-environment, callback, CORS và secret namespace.
- [ ] Có quy trình rotation/revocation và xác minh cache/JWKS propagation.
- [ ] Rollback không mở rộng trust hoặc khôi phục credential bị thu hồi.

## Tự kiểm tra

1. Vì sao mỗi môi trường cần được xem là một trust boundary riêng?
2. Tại sao kiểm tra chữ ký token mà không kiểm tra issuer và audience là chưa đủ?
3. Client ID, redirect URI và post-logout redirect URI cần được tách như thế nào?
4. Vì sao production không nên tin JWKS hoặc signing key của staging?
5. Secret manager giúp gì và không giải quyết điều gì nếu secret vẫn được ghi vào log?
6. Vì sao không được chọn issuer từ query parameter hoặc header do client gửi?
7. Làm thế nào để chứng minh token staging không gọi được production API?
8. CORS, cookie domain và session store cần ràng buộc theo môi trường ra sao?
9. Khi xoay signing key, vì sao phải quan tâm JWKS cache và token cũ?
10. Rollback an toàn khác với việc mở rộng issuer/redirect/trust như thế nào?

Người học nắm vững bài này khi có thể thiết kế bộ cấu hình OAuth/OIDC độc lập cho từng môi trường, xác định trust boundary, bảo vệ credential, kiểm thử chéo môi trường và triển khai/rollback mà không làm lẫn token, dữ liệu hoặc quyền giữa staging và production.
