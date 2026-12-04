# Một issuer hay nhiều issuer cho hệ thống nhiều tenant

Một hệ thống SaaS nhiều tenant có thể dùng một OpenID Provider (OP)/authorization server chung cho tất cả tổ chức, hoặc kết nối đến nhiều issuer khác nhau theo từng tenant. Hai mô hình đều có thể đáp ứng đăng nhập và ủy quyền, nhưng tạo ra ranh giới tin cậy, cách quản lý danh tính, cấu hình client và yêu cầu vận hành khác nhau.

**Issuer** định danh authorization server hoặc OpenID Provider phát hành response và token. **Tenant** định danh một tổ chức, không gian dữ liệu hoặc phạm vi quản trị trong ứng dụng. Một issuer có thể phục vụ nhiều tenant; một tenant cũng có thể dùng issuer riêng hoặc liên kết nhiều identity provider. Vì vậy, tenant ID và issuer không phải hai tên gọi thay thế nhau.

Lựa chọn đúng phụ thuộc vào mô hình danh tính, mức độ cô lập, yêu cầu liên kết identity provider, quản trị consent, vòng đời tenant và khả năng vận hành. Dù chọn một hay nhiều issuer, client và resource server vẫn phải xác minh issuer, audience, scope, tenant context và quyền trên từng tài nguyên. Một claim tenant trong token không tự động bảo đảm cách ly dữ liệu nếu API không kiểm tra nó ở mọi thao tác liên quan.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này tập trung vào kiến trúc OAuth 2.0/OIDC cho ứng dụng nhiều tenant, từ lựa chọn issuer đến xác minh token và phân tách quyền. Các nguyên tắc áp dụng cho web, mobile và dịch vụ nói chung; không phụ thuộc Java, Spring hoặc Spring Security.

## Phân biệt issuer, tenant, client và subject

Các khái niệm này có quan hệ với nhau nhưng đại diện cho những thực thể khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Issuer | Authorization server/OP phát hành token và được định danh bởi issuer identifier. | https://login.identity.example/ |
| Tenant | Tổ chức hoặc không gian quản trị/dữ liệu trong ứng dụng. | tenant-acme |
| Client | Ứng dụng OAuth/OIDC được đăng ký với một authorization server. | web-portal |
| Subject | Người dùng hoặc workload mà token đại diện. | user-742 |
| Resource server | API nhận access token và kiểm tra quyền. | Orders API |
| Audience | Đối tượng nhận token theo hợp đồng phát hành. | https://api.example.com/orders |

Một issuer chung có thể phát hành token cho người dùng thuộc Acme, Beta và Gamma. Trong trường hợp đó, giá trị **iss** có thể giống nhau, còn tenant context được biểu diễn bằng claim hoặc authorization context theo hợp đồng riêng của hệ thống.

Ngược lại, nếu mỗi tổ chức có một OP riêng, mỗi token có thể mang issuer khác nhau. Tenant thường được suy ra từ mapping issuer đã được quản trị, nhưng API vẫn cần xác minh quyền truy cập dữ liệu theo tenant và resource cụ thể.

**Không được suy tenant chỉ từ email domain, tên hiển thị hoặc header do trình duyệt gửi.** Email có thể thay đổi, domain có thể được chia sẻ hoặc tái cấp, và header có thể bị giả mạo. Tenant context phải đến từ cấu hình tin cậy, membership đã xác minh hoặc claim được issuer tin cậy phát hành và được API kiểm tra.

## Hai mô hình chính

### Một issuer phục vụ nhiều tenant

Trong mô hình shared issuer, một authorization server/OP quản lý người dùng, đăng nhập và token cho nhiều tenant. Client thường cấu hình một issuer và một bộ endpoint. Sau khi xác thực, người dùng chọn tenant hoặc authorization server xác định tenant theo membership và policy.

Ví dụ:

~~~text
Issuer: https://login.example.com/

Tenant Acme  ─┐
Tenant Beta  ─┼──> Shared Authorization Server / OP
Tenant Gamma ─┘
                         |
                         v
              Access token có tenant context
                         |
             Orders API / Billing API / Files API
~~~

Access token có thể mang một claim tenant riêng theo hợp đồng của hệ thống, ví dụ tenant_id. Đây không phải claim tenant chuẩn bắt buộc của OAuth 2.0 hoặc OIDC; tên, ý nghĩa, kiểu dữ liệu và quy tắc phát hành phải được tài liệu hóa giữa authorization server và resource server.

Ví dụ payload minh họa:

~~~json
{
  "iss": "https://login.example.com/",
  "sub": "user-742",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read orders.create",
  "tenant_id": "tenant-acme",
  "exp": 1796385180
}
~~~

API chỉ có thể tin tenant_id sau khi xác minh chữ ký, issuer, audience và các claim bắt buộc. Sau đó, API phải kiểm tra resource đang được truy cập thuộc tenant-acme và subject có membership/quyền cần thiết. Không dùng riêng claim tenant để bỏ qua kiểm tra ownership hoặc policy trên đối tượng.

Ưu điểm thường gặp:

- Client chỉ cần quản lý một issuer trust configuration.
- Discovery, JWKS cache, endpoint monitoring và key rotation tập trung.
- Trải nghiệm SSO và quản lý tài khoản có thể thống nhất.
- Ít cấu hình client và callback hơn.
- Chính sách bảo mật, logging và vận hành được chuẩn hóa.

Đổi lại, shared issuer tạo một trust domain chung. Sự cố tại OP, cấu hình claim sai hoặc lỗi tenant authorization có thể ảnh hưởng nhiều tổ chức. Hệ thống cần phân tách tenant policy, consent, dữ liệu, audit và quyền quản trị thật rõ ràng.

### Nhiều issuer, mỗi tenant hoặc nhóm tenant có OP riêng

Trong mô hình multi-issuer, ứng dụng tin cậy và kết nối đến nhiều authorization server. Một tenant có thể sở hữu OP riêng; hoặc một nhóm tenant dùng chung một provider do tổ chức quản lý.

Ví dụ:

~~~text
Tenant Acme --> Issuer A: https://login.acme.example/
Tenant Beta --> Issuer B: https://identity.beta.example/
Tenant Gamma -> Issuer C: https://sso.gamma.example/

                 Multi-issuer client
                         |
             Orders API / Billing API
~~~

Mỗi issuer có metadata, authorization endpoint, token endpoint, JWKS, client registration và chính sách riêng. Client phải xác định issuer nào được phép dùng cho tenant đang đăng nhập, sau đó ràng buộc toàn bộ authorization transaction với issuer đó.

Ưu điểm:

- Tenant có thể dùng identity provider và chính sách đăng nhập riêng.
- Có thể đáp ứng yêu cầu quản trị, lưu trú dữ liệu hoặc kiểm soát độc lập.
- Sự cố khóa hoặc cấu hình tại một issuer có thể được cô lập tốt hơn nếu các thành phần được tách đúng.
- Tenant có quyền quản lý vòng đời người dùng, MFA, conditional access hoặc federation theo nhu cầu riêng.

Đổi lại:

- Client phải quản lý allowlist issuer, discovery, JWKS và key rotation cho nhiều nguồn.
- Client registration, redirect URI, consent và logout có thể khác theo issuer.
- Cần chống authorization server mix-up.
- Cần xử lý trùng subject identifier, account linking và tenant membership.
- Việc theo dõi trạng thái, thu hồi token và ứng phó sự cố phức tạp hơn.

## So sánh một issuer và nhiều issuer

| Tiêu chí | Một issuer chung | Nhiều issuer |
| --- | --- | --- |
| Trust configuration | Một issuer chính, một bộ metadata tin cậy. | Nhiều issuer cần onboarding và quản lý riêng. |
| Tenant context | Thường nằm trong claim/context được phát hành bởi issuer chung. | Có thể mapping issuer với tenant; vẫn cần kiểm tra membership và resource. |
| Client registration | Thường ít registration hơn. | Có thể một registration cho mỗi issuer/tenant hoặc một số registration dùng chung tùy provider. |
| SSO | Dễ chuẩn hóa nếu OP chung quản lý phiên. | Phiên có thể độc lập; federation/broker có thể tạo trải nghiệm thống nhất. |
| JWKS/cache | Tập trung, ít nguồn khóa. | Cache và rotation phải cô lập theo issuer. |
| Chính sách tenant | Cần phân tách policy trong một trust domain. | Có thể tách policy tại từng OP, nhưng ứng dụng vẫn phải thực thi data isolation. |
| Cô lập sự cố | Sự cố shared OP có thể ảnh hưởng nhiều tenant. | Có thể khoanh vùng theo issuer nếu hạ tầng thực sự tách biệt. |
| Vận hành | Ít endpoint và cấu hình hơn. | Nhiều health check, metadata, key lifecycle và quy trình onboarding hơn. |
| Account linking | Thường dựa vào subject/membership trong một issuer. | Phải xử lý cùng một người xuất hiện ở nhiều issuer. |
| Phù hợp khi | Một tổ chức vận hành danh tính tập trung cho nhiều tenant. | Tenant có identity provider, chính sách hoặc yêu cầu quản trị độc lập. |

Không có mô hình nào mặc định an toàn hơn. Một issuer chung vẫn có thể cách ly tốt nếu authorization và data access được thiết kế đúng. Nhiều issuer cũng không tự động bảo đảm cách ly nếu ứng dụng gộp subject, token hoặc tenant context sai cách.

## Mô hình trung gian: identity broker hoặc federation hub

Một hệ thống có nhiều identity provider bên ngoài nhưng muốn client chỉ tin một issuer có thể dùng identity broker. Broker kết nối đến các upstream IdP, xác thực người dùng, ánh xạ danh tính và phát hành token dưới issuer của chính broker.

~~~text
Acme IdP ─┐
Beta IdP ─┼──> Identity Broker / Federation Hub
Gamma IdP ┘                  |
                             v
                  Issuer chung của ứng dụng
                             |
                             v
                     SaaS applications
~~~

Trong mô hình này, client tin issuer của broker. Upstream IdP không nhất thiết trở thành issuer của token cuối cùng. Broker phải xác minh upstream response, quản lý account linking và giữ thông tin nguồn xác thực đủ để audit.

Broker giảm số issuer mà client cần tích hợp, nhưng thêm một thành phần trust quan trọng. Nếu broker ánh xạ hai danh tính thành một subject mà không có bằng chứng liên kết phù hợp, có thể xảy ra account takeover hoặc gộp nhầm tài khoản. Cần định nghĩa rõ khóa định danh upstream, tenant membership, quy trình liên kết và hủy liên kết.

## Chọn issuer theo tenant một cách an toàn

Ứng dụng nhiều tenant thường cần xác định tenant trước khi bắt đầu đăng nhập. Có thể dùng tenant slug trong URL, mã tổ chức, lựa chọn trên màn hình hoặc thông tin do quản trị viên cung cấp. Những dữ liệu này chỉ là đầu vào để tìm cấu hình tenant; chúng không tự chứng minh issuer là đáng tin cậy.

Quy trình tham khảo:

1. Người dùng chọn tổ chức hoặc truy cập tenant URL đã được provision.
2. Client tra cứu tenant trong cấu hình tin cậy của hệ thống.
3. Cấu hình tenant chỉ ra issuer được phép, client registration và redirect URI tương ứng.
4. Client lấy metadata qua HTTPS nếu cần và kiểm tra trường issuer khớp chính xác issuer đã cấu hình.
5. Client tạo transaction riêng chứa issuer, client ID, redirect URI, state, PKCE verifier và nonce nếu dùng OIDC.
6. Client chuyển người dùng đến authorization endpoint của issuer đã chọn.
7. Khi callback quay về, client kiểm tra state và issuer response hoặc redirect route trước khi gửi code đến token endpoint.
8. Client xác minh token theo issuer và client/resource đã lưu trong transaction.

Không lấy token endpoint từ một query parameter tùy ý. Không cho email domain tự động tạo trust với một issuer mới. Nếu tenant chưa được onboarding, yêu cầu quy trình xác minh và phê duyệt trước khi discovery hoặc kết nối đến endpoint bên ngoài.

### Home realm discovery

Home realm discovery là quá trình chọn identity provider phù hợp với người dùng hoặc tổ chức. Ứng dụng có thể hỏi người dùng chọn tổ chức, nhận tenant slug từ URL hoặc dùng domain đăng nhập để gợi ý provider.

Đây là bước định tuyến, không phải bước xác thực. Nếu dùng email domain làm gợi ý, phải xác nhận người dùng vẫn thuộc tenant và provider đã được quản trị. Không dùng domain email làm issuer hoặc làm bằng chứng rằng người dùng có quyền trong tenant.

Tránh tự động discovery từ domain do người dùng nhập mà không kiểm soát SSRF. Nếu hỗ trợ domain discovery, cần xác minh domain ownership, chặn địa chỉ loopback/private/link-local, kiểm soát redirect/DNS rebinding, giới hạn response và yêu cầu admin approval theo policy.

## Ràng buộc issuer và chống mix-up

Với client hỗ trợ nhiều issuer, authorization server mix-up là rủi ro quan trọng. Một callback có thể đến từ issuer khác với issuer đã khởi tạo transaction. Nếu client gửi authorization code đến token endpoint sai, code, PKCE verifier hoặc client authentication material có thể bị tiết lộ.

Các biện pháp:

- Mỗi transaction gắn với đúng một issuer đã được tin cậy.
- Lưu token endpoint từ metadata đã xác minh hoặc cấu hình quản trị, không lấy từ callback.
- Dùng redirect URI riêng theo issuer khi phù hợp.
- Xác minh tham số authorization response issuer theo RFC 9207 khi provider hỗ trợ/yêu cầu.
- So sánh issuer response với issuer đã lưu trước token exchange.
- Dùng PKCE S256 cho Authorization Code Flow.
- Kiểm tra state trên cả success response và error response.
- Với OIDC, kiểm tra issuer, audience, chữ ký, thời hạn và nonce trong ID token.
- Không dùng JWKS của issuer A để xác minh token issuer B.

Ví dụ hai issuer và callback riêng:

| Tenant | Issuer đã provision | Redirect URI |
| --- | --- | --- |
| Acme | https://login.acme.example/ | https://app.example.com/callback/acme |
| Beta | https://identity.beta.example/ | https://app.example.com/callback/beta |

Nếu dùng callback chung, cần cơ chế issuer identification đáng tin cậy như RFC 9207 và transaction binding chặt. Dù chọn cách nào, client không được suy issuer từ ID token chưa xác minh hoặc chuyển code sang endpoint khác khi request đầu tiên timeout.

## Discovery metadata và JWKS theo issuer

OIDC Discovery hoặc OAuth Authorization Server Metadata cung cấp issuer và các endpoint. Client cần bắt đầu từ issuer đã được cấu hình hoặc onboarding. Sau khi tải metadata qua HTTPS, kiểm tra trường issuer khớp chính xác giá trị mong đợi rồi mới sử dụng authorization endpoint, token endpoint và jwks_uri.

Trong multi-issuer:

- Mỗi issuer có metadata và JWKS riêng.
- Cache key phải chứa issuer và jwks_uri; không chỉ dùng kid.
- Kid không có tính duy nhất toàn cục giữa các issuer.
- Không tải jku/x5u hoặc nguồn khóa tùy ý do JWT header cung cấp.
- Khi gặp unknown kid, chỉ refresh JWKS của đúng issuer và giới hạn tần suất.
- Key rotation ở issuer A không được làm thay đổi trust cache của issuer B.
- Khi tenant/issuer bị disable, xóa hoặc vô hiệu hóa metadata/cache theo quy trình vận hành.

Một cache key minh họa:

~~~text
(trusted_issuer, jwks_uri, kid, configuration_version)
~~~

Client ID cũng có thể trùng giữa các issuer. Không dùng client ID đơn lẻ để xác định issuer hoặc làm khóa cache toàn cục. Trong hệ thống đa issuer, cặp issuer và client ID mới xác định registration context.

## Token tenant context và cách xác minh

OAuth 2.0 không định nghĩa một claim tenant chung bắt buộc cho mọi access token. OIDC Core cũng không biến tenant ID thành claim phổ quát. Provider có thể phát hành claim tùy chỉnh như tenant_id, organization_id hoặc roles theo hợp đồng riêng; resource server phải hiểu rõ nguồn gốc và semantics của claim đó.

Một access token trong shared issuer có thể chứa:

~~~json
{
  "iss": "https://login.example.com/",
  "sub": "user-742",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "tenant_id": "tenant-acme",
  "exp": 1796385180
}
~~~

API cần thực hiện tối thiểu các bước:

1. Xác minh chữ ký hoặc introspection theo loại access token và profile.
2. Kiểm tra issuer khớp chính xác issuer được tin cậy.
3. Kiểm tra audience là API hiện tại.
4. Kiểm tra thời hạn và các claim bắt buộc.
5. Đọc tenant context từ claim đã xác minh hoặc từ mapping server-side tin cậy.
6. Kiểm tra subject có membership và quyền cần thiết trong tenant đó.
7. Kiểm tra đối tượng dữ liệu đang truy cập thực sự thuộc tenant đó.
8. Áp dụng scope/role và policy nghiệp vụ cho thao tác cụ thể.

Nếu token là opaque, API có thể dùng introspection để nhận trạng thái và thuộc tính token theo hợp đồng. Không được giải mã JWT mà bỏ qua xác minh chữ ký, hoặc tin claim tenant từ một header do client gửi.

### Tenant claim không thay thế kiểm tra dữ liệu

Giả sử token có tenant_id=tenant-acme nhưng request truy cập order thuộc tenant-beta. API phải từ chối, ngay cả khi scope orders.read hợp lệ. Scope chỉ cho biết loại hành động; nó không chứng minh người dùng sở hữu mọi order.

Mỗi truy vấn dữ liệu cần ràng buộc tenant context. Ví dụ:

~~~sql
SELECT order_id, status, total
FROM orders
WHERE tenant_id = :validated_tenant_id
  AND order_id = :requested_order_id;
~~~

Đây là ví dụ minh họa. Giá trị validated_tenant_id phải lấy từ token đã xác minh hoặc context server-side đáng tin cậy, không lấy trực tiếp từ query/body/header của client. Database có thể bổ sung row-level security hoặc partitioning để tăng lớp bảo vệ.

## Subject và danh tính người dùng giữa nhiều issuer

Claim sub chỉ có ý nghĩa trong phạm vi issuer. Hai issuer khác nhau có thể cùng phát hành sub=user-123 cho hai người hoàn toàn khác nhau. Vì vậy, định danh bên ngoài cần được xem là cặp issuer và subject, không phải subject đơn lẻ.

Một định danh federation tham khảo:

~~~text
(external_issuer, external_subject)
~~~

Nếu một người dùng thuộc nhiều tenant hoặc đăng nhập qua nhiều IdP, hệ thống cần account linking có kiểm soát. Không tự động gộp hai tài khoản chỉ vì email giống nhau. Email có thể chưa được xác minh, có thể thay đổi hoặc được tái cấp cho người khác.

Quy trình account linking nên yêu cầu:

- Người dùng xác thực độc lập với cả hai tài khoản hoặc có bằng chứng quản trị phù hợp.
- Xác minh issuer và subject của mỗi danh tính.
- Ghi liên kết với audit event và actor thực hiện.
- Có quy trình unlink/recovery và xử lý khi một IdP bị thu hồi.
- Không thay đổi tenant membership chỉ vì hai external identity được liên kết.
- Giữ mapping issuer-subject ổn định qua các lần đăng nhập.

Với OIDC pairwise subject identifiers, cùng một người có thể nhận sub khác nhau ở các client/sector khác nhau. Không giả định sub luôn giống nhau giữa các client hoặc issuer; sử dụng cơ chế account mapping được provider hỗ trợ và quy trình liên kết rõ ràng.

## Người dùng thuộc nhiều tenant

Một người có thể là thành viên Acme và Beta, với vai trò khác nhau ở mỗi tenant. Sau khi đăng nhập, ứng dụng cần xác định tenant context của thao tác hiện tại. Không nên gắn một tenant mặc định vĩnh viễn vào account nếu người dùng có thể chuyển tổ chức.

Có thể chọn tenant theo các cách:

- Người dùng chọn tenant trên giao diện sau khi đăng nhập.
- Ứng dụng bắt đầu flow từ tenant-specific URL đã được provision.
- Authorization server phát hành token có tenant context sau khi membership và policy được kiểm tra.
- Một backend trung gian xác định tenant context và yêu cầu token phù hợp qua cơ chế được hỗ trợ.

Khi tenant context thay đổi, session và token phải được cập nhật nhất quán. Không tái sử dụng access token của tenant A cho request tenant B chỉ vì subject giống nhau. Nếu token đại diện nhiều tenant, API phải có policy rõ để giới hạn tenant đang được phép sử dụng trong từng request; thiết kế token đơn tenant thường dễ kiểm tra hơn cho API dữ liệu nhạy cảm.

## Client registration, redirect URI và consent

Một client có thể có một registration dùng chung tại shared issuer, hoặc registration riêng tại từng issuer. Cách tổ chức phụ thuộc provider, tenant ownership và yêu cầu quản trị.

| Chủ đề | Shared issuer | Multi-issuer |
| --- | --- | --- |
| Client ID | Một registration có thể phục vụ nhiều tenant theo policy. | Client ID có thể khác hoặc trùng giữa issuer; luôn gắn với issuer. |
| Redirect URI | Một tập URI đã đăng ký cho ứng dụng. | Có thể cần URI riêng theo issuer hoặc tenant. |
| Consent | Có thể ghi nhận theo client, subject và tenant context. | Consent được quản lý tại từng issuer; cùng client có thể có trạng thái khác nhau. |
| Client authentication | Một cấu hình theo registration. | Credential/key có thể riêng theo issuer; không gửi credential sang endpoint khác. |
| Logout | Có thể kết thúc session tại OP chung. | Cần biết OP nào đang giữ session và endpoint logout tương ứng. |

Consent phải gắn với đúng client, subject, resource, scope và tenant context theo mô hình provider. Nếu người dùng thu hồi consent ở tenant Acme, không tự động suy ra consent tại Beta cũng bị thu hồi, trừ khi policy account-level quy định rõ.

Với nhiều issuer, cùng một client có thể có consent khác nhau. Không cache consent chỉ theo client ID; cần gắn với issuer và context liên quan.

## SSO, logout và thu hồi trong mô hình nhiều tenant

Một OP chung có thể cung cấp SSO cho nhiều ứng dụng. Tuy nhiên, đăng xuất khỏi một tenant hoặc một ứng dụng không nhất thiết chấm dứt mọi session hoặc grant.

Cần phân biệt:

- Local logout tại ứng dụng: xóa session cục bộ của client.
- OP session logout: kết thúc phiên đăng nhập tại issuer/OP cụ thể.
- Grant revocation: thu hồi quyền đã cấp cho client trong tenant/context.
- Token revocation: vô hiệu hóa token hoặc refresh token theo khả năng provider.
- Account disable: chặn danh tính hoặc membership tại phạm vi account/tenant.
- Tenant deprovisioning: kết thúc quan hệ tích hợp và quyền của tenant.

Trong multi-issuer, client phải gửi logout request đến OP đúng với session đã tạo. Không dùng endpoint logout của issuer B cho session được thiết lập tại issuer A. Back-Channel Logout hoặc RP-Initiated Logout cần xác minh issuer, audience, session reference và các claim theo OIDC logout specification.

Khi tenant bị offboard, cần thu hồi grant, token family và session liên quan theo policy; xóa tenant-specific cache và ngăn cấp token mới. Access token JWT tự xác minh có thể còn hiệu lực đến exp nếu resource server không kiểm tra trạng thái. Vì vậy, cần TTL phù hợp, introspection, denylist hoặc sự kiện thu hồi để đạt SLA mong muốn.

## Tenant onboarding và offboarding

Tenant lifecycle là một phần của trust management. Một tenant mới không nên tự động trở thành issuer tin cậy chỉ vì có domain hoặc gửi metadata.

### Onboarding

1. Tạo tenant record với tenant ID ổn định.
2. Xác minh tổ chức và domain ownership theo quy trình quản trị.
3. Chọn shared issuer, dedicated issuer hoặc broker/federation model.
4. Nếu dùng issuer riêng, xác minh issuer identifier và metadata qua HTTPS.
5. Xác minh metadata issuer khớp chính xác cấu hình đã được phê duyệt.
6. Đăng ký client, redirect URI, logout URI và phương thức client authentication.
7. Cấu hình mapping issuer/subject với tenant membership.
8. Kiểm thử login, token validation, tenant isolation, consent, logout và revocation.
9. Bật tenant theo trạng thái provisioning sau khi các kiểm tra đạt yêu cầu.

### Offboarding

1. Xác thực yêu cầu offboard và phạm vi tenant.
2. Ngăn đăng nhập hoặc cấp grant mới theo policy.
3. Thu hồi consent/grant, refresh token family và session liên quan.
4. Phát sự kiện thu hồi để resource server xóa cache hoặc cập nhật denylist.
5. Xóa hoặc disable issuer trust configuration nếu issuer chỉ phục vụ tenant đó.
6. Dọn metadata/JWKS cache và client registration theo retention policy.
7. Giữ audit và dữ liệu cần thiết theo yêu cầu lưu trữ.
8. Kiểm tra token còn hạn không thể tiếp tục truy cập tenant sau thời gian SLA.

Không xóa một issuer dùng chung khi chỉ một tenant rời hệ thống. Với shared issuer, offboarding phải thu hồi đúng tenant membership/grant và dữ liệu liên quan, không làm gián đoạn tenant khác.

## Threat model cho hệ thống nhiều tenant

| Rủi ro | Ví dụ | Kiểm soát chính |
| --- | --- | --- |
| Tenant confusion | Người dùng gửi tenant_id của tổ chức khác trong request. | Tenant context từ nguồn đã xác minh; kiểm tra membership và resource ownership. |
| Issuer mix-up | Callback của issuer A bị xử lý bằng token endpoint B. | Transaction issuer binding, RFC 9207 hoặc redirect URI riêng, PKCE và state. |
| Token replay cross-tenant | Token tenant A được gửi đến API tenant B. | Audience/resource validation và tenant authorization ở mọi request. |
| Subject collision | Hai issuer cùng có sub=user-1. | Định danh ngoài theo cặp issuer-subject. |
| Account linking takeover | Gộp hai tài khoản chỉ vì email giống nhau. | Xác thực cả hai identity, audit và quy trình linking rõ ràng. |
| Discovery SSRF | Người dùng nhập URL metadata trỏ đến mạng nội bộ. | Issuer onboarding, domain verification, network egress policy và kiểm soát redirect/DNS. |
| JWKS cache confusion | kid giống nhau giữa hai issuer khiến dùng nhầm key. | Cache theo issuer/JWKS URI/kid và xác minh iss. |
| Consent leakage | Consent Acme bị áp dụng cho Beta. | Consent key theo issuer/client/subject/tenant/resource/scope. |
| Cross-tenant object access | Token đúng tenant nhưng API đọc object thuộc tenant khác. | Ràng buộc tenant trong query và kiểm tra ownership/policy. |
| Admin privilege bleed | Admin tenant A được coi là admin toàn hệ thống. | Phân tách role theo tenant; không nâng quyền toàn cục từ role cục bộ. |
| Stale membership | Người dùng đã bị gỡ khỏi tenant nhưng token/cache cũ còn hiệu lực. | Membership version, revocation, TTL và kiểm tra trạng thái cho tài nguyên nhạy cảm. |

### Không tin tenant ID do client tự khai báo

Một request có thể chứa tenant trong URL hoặc header để chọn workspace. Giá trị đó có thể giúp định tuyến, nhưng backend phải so sánh với tenant context đã xác minh và membership của subject. Nếu URL là /tenants/acme/orders/123, API cần kiểm tra token cho phép truy cập Acme và order 123 thực sự thuộc Acme.

Không chỉ ẩn tenant selector ở giao diện. Attacker có thể gọi API trực tiếp với tenant ID khác. Mọi resource server phải thực hiện authorization server-side.

## Lựa chọn kiến trúc theo yêu cầu

Có thể dùng các câu hỏi sau để quyết định:

| Câu hỏi | Gợi ý kiến trúc |
| --- | --- |
| Tất cả tenant dùng cùng một đội quản trị danh tính và policy đăng nhập? | Shared issuer thường đơn giản hơn. |
| Mỗi tenant bắt buộc dùng IdP, domain và MFA policy riêng? | Multi-issuer hoặc broker có federation riêng theo tenant. |
| Ứng dụng cần một giao diện SSO thống nhất qua nhiều upstream IdP? | Identity broker có thể chuẩn hóa issuer cho client. |
| Yêu cầu cô lập khóa/issuer và vòng đời identity theo tổ chức? | Dedicated issuer có thể phù hợp nếu vận hành tách biệt thật sự. |
| Đội vận hành chưa có khả năng quản lý nhiều issuer, JWKS và incident response? | Tránh mở rộng multi-issuer tùy tiện; cân nhắc shared issuer hoặc broker. |
| Tenant có thể chuyển IdP trong tương lai? | Thiết kế mapping external identity và quy trình migration/linking ngay từ đầu. |
| Một người dùng thuộc nhiều tenant? | Tách subject, membership và active tenant context; không coi một sub/email là quyền toàn cục. |

Có thể bắt đầu với shared issuer và tách tenant bằng policy nếu danh tính được quản lý tập trung. Khi xuất hiện yêu cầu IdP riêng, có thể thêm federation broker hoặc multi-issuer theo tenant. Tuy nhiên, migration cần giữ mapping danh tính ổn định, xử lý session/grant cũ và tránh tự động gộp tài khoản.

## Ví dụ end-to-end: người dùng đăng nhập vào Acme hoặc Beta

Giả sử SaaS hỗ trợ hai tenant. Acme dùng issuer A; Beta dùng issuer B. Người dùng truy cập tenant-specific URL.

1. Client nhận yêu cầu mở workspace Acme.
2. Client tra tenant Acme trong registry tin cậy và lấy issuer A.
3. Client xác minh issuer A và metadata đã provision.
4. Client tạo transaction riêng: issuer A, client ID, redirect URI A, state và PKCE verifier.
5. Người dùng xác thực tại issuer A.
6. Callback quay về; client xác minh state, redirect route và response issuer.
7. Client đổi code tại token endpoint A bằng PKCE verifier.
8. Client xác minh ID token: chữ ký, issuer A, audience, thời hạn và nonce.
9. Ứng dụng tạo session và chọn tenant Acme theo membership đã xác minh.
10. Khi gọi Orders API, access token phải có audience phù hợp và tenant context/permission theo hợp đồng.
11. Orders API xác minh token và kiểm tra order thuộc Acme.
12. Khi người dùng chuyển sang Beta, ứng dụng thực hiện quy trình chọn tenant/issuer B theo policy; không tái sử dụng token Acme cho Beta.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as SaaS client
    participant R as Tenant registry
    participant A as Issuer Acme
    participant B as Issuer Beta
    participant API as Orders API
    U->>C: Mở workspace Acme
    C->>R: Tra cấu hình tenant Acme
    R-->>C: Issuer A + client/redirect config
    C->>A: Authorization request + state + PKCE
    A-->>C: Callback code + state + issuer
    C->>C: Kiểm tra transaction và issuer
    C->>A: Token request + code_verifier
    A-->>C: ID token / access token
    C->>C: Xác minh issuer, audience, nonce
    C->>API: Request với access token dành cho Orders
    API->>API: Kiểm tra tenant Acme và ownership
    API-->>C: Kết quả
    U->>C: Chuyển sang workspace Beta
    C->>R: Tra cấu hình tenant Beta
    R-->>C: Issuer B + client/redirect config
~~~

Trong thực tế, access token có thể được lấy cùng token response hoặc qua bước tiếp theo tùy flow. Sơ đồ tập trung vào việc giữ issuer/tenant context nhất quán; không hàm ý mọi provider dùng cùng một claim tenant chuẩn.

## Bảng kiểm triển khai

| Nhóm | Câu hỏi cần xác nhận |
| --- | --- |
| Kiến trúc | Shared issuer, multi-issuer hay broker phù hợp với trust domain và yêu cầu tenant? |
| Tenant identity | Tenant ID có ổn định, được provision và không dựa riêng vào email/domain không? |
| Issuer trust | Issuer có được onboarding/allowlist và metadata được xác minh chính xác không? |
| Discovery | Metadata/JWKS có lấy qua HTTPS từ issuer tin cậy không? |
| Mix-up | Transaction có issuer binding, state, PKCE và response issuer/redirect route validation không? |
| Client registration | Client ID, redirect URI và authentication method có được quản lý theo issuer không? |
| Subject mapping | External identity có khóa theo issuer-subject và account linking an toàn không? |
| Tenant membership | Subject có membership/quyền hiện hành trong tenant không? |
| Token | Issuer, audience, expiry, scope và tenant context có được xác minh đúng không? |
| Data isolation | Mọi truy vấn/command có kiểm tra tenant và ownership ở backend không? |
| Consent | Consent có gắn đúng issuer, client, subject, tenant, resource và scope không? |
| Cache | Token, metadata, JWKS và consent cache có phân vùng theo issuer/tenant/context không? |
| Logout/revocation | Có kết thúc đúng OP session, grant, family và tenant membership không? |
| Lifecycle | Onboarding/offboarding có quy trình, audit và cleanup không? |
| Incident response | Có thể cô lập một issuer/tenant mà không ảnh hưởng tenant khác không? |
| Testing | Có kiểm thử tenant ID giả, issuer mix-up, subject collision và cross-tenant object access không? |

## Những lỗi thiết kế thường gặp

- **Đồng nhất tenant với issuer.** Một issuer có thể phục vụ nhiều tenant; tenant là phạm vi tổ chức/dữ liệu riêng.
- **Cho rằng nhiều issuer tự động tạo data isolation.** Resource server vẫn phải kiểm tra tenant, ownership và policy.
- **Tin tenant_id trong header/query.** Chỉ dùng tenant context từ token đã xác minh hoặc mapping server-side tin cậy.
- **Dùng sub làm định danh toàn cục.** Kết hợp issuer và subject; xử lý pairwise subject/account linking.
- **Gộp tài khoản chỉ vì email giống nhau.** Xác thực cả hai identity và ghi audit trước khi liên kết.
- **Discovery issuer tùy ý từ domain người dùng.** Onboard, xác minh domain và chống SSRF/DNS rebinding.
- **Dùng token endpoint theo callback không kiểm tra.** Ràng buộc issuer và endpoint trong transaction; xác minh response trước token exchange.
- **Cache JWKS chỉ theo kid.** Phân vùng theo issuer và JWKS URI.
- **Dùng chung consent giữa tenant.** Gắn consent với issuer, client, subject, tenant, resource và scope.
- **Dùng token của tenant A tại tenant B.** Kiểm tra audience và tenant context ở mọi request.
- **Cho admin tenant trở thành admin toàn hệ thống.** Phân tách vai trò tenant và global administration.
- **Offboard tenant nhưng giữ token/cache hoạt động.** Thu hồi grant/family/session, xóa cache và kiểm tra SLA access token.
- **Coi broker là thành phần trung tính.** Broker là trust boundary; phải xác minh upstream identity và account mapping.

Một issuer hay nhiều issuer là quyết định về trust boundary và vận hành danh tính. Shared issuer phù hợp khi danh tính được quản lý tập trung và tenant context có thể được kiểm soát bằng policy rõ ràng. Multi-issuer phù hợp khi tenant cần identity provider, khóa và vòng đời độc lập; broker là lựa chọn trung gian khi muốn kết nối nhiều upstream IdP nhưng cung cấp một issuer ổn định cho ứng dụng. Dù chọn mô hình nào, client phải ràng buộc transaction với issuer tin cậy, còn resource server phải xác minh audience, tenant membership và quyền trên từng đối tượng dữ liệu.
