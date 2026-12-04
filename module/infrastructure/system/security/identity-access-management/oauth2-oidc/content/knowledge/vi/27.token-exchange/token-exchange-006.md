# On-behalf-of theo hợp đồng của nhà cung cấp

## Mục tiêu bài học

Sau bài học, người học có thể mô tả mẫu ủy quyền On-behalf-of (OBO) khi một dịch vụ trung gian gọi API khác thay mặt người dùng; phân biệt mẫu OBO với giao thức OAuth 2.0 Token Exchange chuẩn hóa trong RFC 8693; đọc đúng hợp đồng OBO của authorization server; kiểm tra token đầu vào, audience, scope, consent và danh tính client; đồng thời xử lý an toàn token downstream, cache, claims challenge và lỗi trao đổi token.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung; bỏ qua nội dung chỉ riêng Java, Spring hoặc Spring Security.

## On-behalf-of giải quyết vấn đề gì?

Trong kiến trúc nhiều dịch vụ, một ứng dụng có thể nhận yêu cầu từ người dùng rồi cần gọi một API downstream để hoàn thành công việc. Ví dụ, cổng nhân viên nhận yêu cầu xem báo cáo, sau đó gọi dịch vụ hóa đơn và dịch vụ lưu trữ.

Nếu dịch vụ trung gian gọi API downstream bằng danh tính ứng dụng của chính nó, API downstream chỉ biết ứng dụng đang gọi. Nó có thể không biết người dùng nào khởi tạo hành động và không thể áp dụng đầy đủ quyền delegated của người dùng. Ngược lại, nếu dịch vụ chuyển tiếp nguyên access token nhận được cho API đầu tiên, token đó thường có audience dành cho API đầu tiên, không dành cho API downstream.

Mẫu **On-behalf-of (OBO)** cho phép dịch vụ trung gian yêu cầu authorization server phát hành một access token mới để gọi API downstream thay mặt chủ thể đã được xác thực. Token mới đại diện cho quyền delegated của người dùng trong ngữ cảnh client/dịch vụ trung gian và được cấp cho resource server đích.

Mô hình khái quát:

```text
Người dùng
   |
   | Access token dành cho API A
   v
API A / dịch vụ trung gian
   |
   | Trao đổi token theo hợp đồng OBO của provider
   v
Authorization Server
   |
   | Access token mới, audience dành cho API B
   v
API B / dịch vụ downstream
```

API A không gửi mật khẩu người dùng đến API B và không tự tạo token. API A xác thực chính nó với authorization server, trình token đầu vào làm bằng chứng về ngữ cảnh người dùng, rồi yêu cầu token mới theo quyền và resource đã được cấu hình.

## OBO là mẫu ủy quyền; cách trao đổi cụ thể phụ thuộc provider

Tên gọi **On-behalf-of** mô tả ý nghĩa ủy quyền: một client/dịch vụ gọi tài nguyên thay mặt một chủ thể khác. Không có một bộ tham số HTTP duy nhất được mọi authorization server dùng cho mọi triển khai OBO.

Một số nhà cung cấp triển khai OBO bằng phần mở rộng riêng, ví dụ dùng tham số assertion, một grant type riêng hoặc trường chỉ định rõ mục đích `on_behalf_of`. Một số hệ thống hỗ trợ OAuth 2.0 Token Exchange theo RFC 8693, trong đó token đầu vào được biểu diễn bằng `subject_token`, có thể kèm `actor_token`, và client yêu cầu token mới cho resource đích.

Vì vậy, phải đọc hợp đồng của đúng provider và tenant/environment đang dùng. Hợp đồng cần xác định rõ:

- Token đầu vào phải là loại nào và phải có audience dành cho API nào.
- Client trung gian xác thực bằng shared secret, private key assertion, mTLS hay phương thức khác.
- Grant type và tên tham số dùng để gửi token đầu vào.
- Cách chỉ định resource/audience downstream.
- Cách yêu cầu scope delegated và cách consent được quản lý.
- Token response có thể chứa access token, refresh token, token type, scope, expiry hoặc claim challenge nào.
- Các lỗi và điều kiện bổ sung như consent, MFA, Conditional Access hoặc claims challenge.

Không lấy một ví dụ tham số của provider này rồi áp dụng cho provider khác. Đặc biệt, `assertion`, `subject_token`, `requested_token_use`, `resource` và `audience` không phải các tên có thể thay thế tùy ý cho nhau.

## Phân biệt OBO với OAuth 2.0 Token Exchange (RFC 8693)

RFC 8693 chuẩn hóa một giao thức trao đổi token OAuth 2.0. Nó định nghĩa các tham số như `subject_token`, `subject_token_type`, `requested_token_type`, và tùy trường hợp có thể có `actor_token`, `actor_token_type`, `audience`, `resource` hoặc `scope`.

OBO có thể được triển khai bằng RFC 8693, nhưng không phải mọi hợp đồng OBO đều là RFC 8693. Ngược lại, Token Exchange có nhiều mục đích hơn OBO, chẳng hạn chuyển đổi loại token, thu hẹp audience, chuyển tiếp danh tính qua một trust domain hoặc biểu diễn quan hệ subject/actor.

| Tiêu chí | Mẫu OBO | OAuth Token Exchange RFC 8693 |
|---|---|---|
| Bản chất | Mẫu ủy quyền: middle tier gọi API downstream thay mặt user. | Giao thức chuẩn để đổi một security token lấy token khác. |
| Phạm vi | Tập trung vào delegated user context trong chuỗi dịch vụ. | Tổng quát hơn; có thể trao đổi nhiều loại subject/actor token. |
| Tham số | Theo hợp đồng của provider; có thể dùng extension riêng. | Có các tham số chuẩn như `subject_token` và `subject_token_type`. |
| Audience/resource | Xác định API downstream theo hợp đồng provider. | Có thể dùng `audience` hoặc `resource` theo profile triển khai. |
| Actor | Middle tier là client thực hiện trao đổi; cách biểu diễn actor tùy hợp đồng. | Có thể biểu diễn actor bằng `actor_token` và `actor_token_type`. |
| Tính tương thích | Có thể phụ thuộc nhà cung cấp. | Chuẩn hóa request/response cơ bản, nhưng vẫn cần authorization server hỗ trợ và thống nhất policy. |

Ví dụ request RFC 8693 mang tính minh họa:

```http
POST /token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth-grant-type%3Atoken-exchange&subject_token=INCOMING_ACCESS_TOKEN&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&audience=https%3A%2F%2Finventory.example.com&scope=inventory.read
```

Request trên minh họa cấu trúc RFC 8693; authorization server có thể yêu cầu client authentication khác, thêm actor token, dùng `resource` thay cho `audience`, hoặc áp dụng policy riêng. Không được coi đây là request OBO phổ quát.

## Các vai trò trong luồng OBO

Một luồng OBO thường có các bên:

- **User/subject:** người dùng đã đăng nhập và khởi tạo hành động.
- **Client đầu tiên:** ứng dụng frontend hoặc client đã yêu cầu token cho API A.
- **API A/middle tier:** resource server nhận access token đầu vào và cần gọi API B thay mặt người dùng.
- **Authorization server/OP:** xác minh client và token đầu vào, áp dụng consent/policy, phát hành token downstream.
- **API B/downstream resource server:** API đích nhận access token mới và kiểm tra quyền delegated.

Trong token downstream, subject thường vẫn đại diện người dùng; client/actor thể hiện ứng dụng hoặc dịch vụ thực hiện hành động thay mặt subject theo profile của provider. Cách biểu diễn có thể dùng claim `sub`, `azp`, `act` hoặc claim riêng. Không giả định mọi provider đều phát hành cùng claim hoặc cùng ngữ nghĩa.

API B cần biết cả hai khía cạnh nếu nghiệp vụ yêu cầu: người dùng nào là chủ thể được ủy quyền và ứng dụng/dịch vụ nào đang thực hiện request. API B không được suy ra danh tính người dùng từ header tùy ý do API A gửi kèm.

## Điều kiện tiên quyết: token đầu vào phải dành cho API A

Trước khi thực hiện OBO, API A phải xác minh access token mà client gửi đến. Token này cần được cấp cho chính API A, không phải cho API B hoặc một resource khác.

Các kiểm tra thường bao gồm:

1. Xác minh chữ ký JWT bằng khóa của issuer tin cậy; nếu token opaque, dùng cơ chế introspection/validation mà provider quy định.
2. Kiểm tra `iss` khớp issuer/tenant được cấu hình.
3. Kiểm tra `aud` dành cho API A.
4. Kiểm tra `exp`, `nbf` và các giới hạn thời gian.
5. Kiểm tra token type/profile và các claim bắt buộc theo hợp đồng.
6. Kiểm tra scope/permission đầu vào cho phép người dùng gọi chức năng tại API A.
7. Nếu có ràng buộc tenant, client hoặc authentication context, xác minh các giá trị đó.

Không thực hiện OBO với token chưa xác minh hoặc token được gửi tùy ý từ request body. Không nhận ID token thay access token: ID token chứng minh kết quả xác thực cho OIDC client, không phải credential gọi API A.

Việc token đầu vào hợp lệ chỉ cho phép API A xử lý request trong phạm vi của nó. Nó không tự động chứng minh người dùng được phép gọi mọi API downstream. API A phải kiểm tra quyền nghiệp vụ của hành động đang thực hiện trước khi yêu cầu token mới.

## Client trung gian phải xác thực với authorization server

Trong OBO, API A vừa là resource server nhận token, vừa là confidential client khi gọi token endpoint. Authorization server cần xác thực API A để biết dịch vụ nào đang yêu cầu token thay mặt user.

Các phương thức client authentication có thể gồm:

- `client_secret_basic` hoặc `client_secret_post` nếu provider cho phép và secret được bảo vệ tốt.
- `private_key_jwt` khi client ký assertion bằng private key đã đăng ký.
- Mutual TLS (mTLS) khi provider hỗ trợ certificate-bound client authentication.
- Workload identity hoặc cơ chế xác thực client chuyên biệt của nền tảng.

Ưu tiên credential có thể luân chuyển và giới hạn theo workload; không nhúng client secret vào mobile app, SPA hoặc mã chạy ở trình duyệt. Không dùng token đầu vào của người dùng thay cho client authentication: hai credential chứng minh hai chủ thể khác nhau.

## Yêu cầu scope và resource downstream

API A chỉ nên yêu cầu các scope cần cho hành động cụ thể tại API B. Nếu API A cần đọc tồn kho để tính phí giao hàng, nó không nên xin quyền sửa tồn kho hoặc quản trị kho.

Ví dụ:

| API downstream | Scope cần thiết | Không nên xin nếu không có nhu cầu |
|---|---|---|
| Inventory API | `inventory.read` | `inventory.write`, `inventory.admin` |
| Invoice API | `invoices.read` | `invoices.issue`, `invoices.delete` |
| Document API | `documents.read` | `documents.share`, `documents.admin` |

Scope phải được authorization server cấp theo consent và policy. Scope client yêu cầu không đồng nghĩa scope đã được cấp. API B vẫn phải kiểm tra quyền trên tenant, bản ghi, trạng thái và ngữ cảnh nghiệp vụ cụ thể.

Một số provider yêu cầu chỉ định resource/audience theo URL hoặc identifier đã đăng ký; một số provider dùng scope theo định dạng riêng để biểu thị API đích và quyền. Có provider dùng scope đặc biệt để yêu cầu tập permission được cấu hình trước. Đây là chi tiết của provider, không phải quy tắc chung của OAuth 2.0.

Không tự đổi scope khi nhận `403` từ API B. Nếu cần thêm quyền, phải có luồng cấp quyền/consent đúng chính sách và người có thẩm quyền phê duyệt.

## Luồng OBO điển hình

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Client
    participant A as API A / Middle Tier
    participant AS as Authorization Server
    participant B as API B / Downstream
    U->>C: Thực hiện hành động
    C->>A: Request + access token dành cho API A
    A->>A: Xác minh token, audience, scope và quyền nghiệp vụ
    A->>AS: Client authentication + token đầu vào + resource/scope B
    AS->>AS: Kiểm tra subject, client, consent và policy
    AS-->>A: Access token mới dành cho API B
    A->>B: Request + access token downstream
    B->>B: Xác minh token và quyền delegated
    B-->>A: Kết quả downstream
    A-->>C: Kết quả đã được kiểm soát
    C-->>U: Hiển thị kết quả
```

Trình tự tổng quát:

1. Người dùng đăng nhập qua OIDC/OAuth và client nhận access token dành cho API A.
2. Client gọi API A bằng access token đó.
3. API A xác minh token, xác định subject và kiểm tra quyền gọi chức năng.
4. API A xác thực chính nó tại token endpoint theo phương thức đã đăng ký.
5. API A gửi token đầu vào cùng thông tin resource/scope theo hợp đồng OBO của provider.
6. Authorization server xác minh token đầu vào, client, consent, tenant và policy; có thể yêu cầu thêm tương tác hoặc claims.
7. Authorization server phát access token mới có audience dành cho API B và quyền delegated được cấp.
8. API A gọi API B bằng token mới.
9. API B xác minh token và áp dụng authorization policy trước khi trả dữ liệu.
10. API A trả kết quả cho client, đồng thời ghi audit về subject, actor và API đích mà không lưu token thô.

## Token downstream không phải bản sao của token đầu vào

Token đầu vào được cấp cho API A; token downstream được cấp cho API B. Hai token có thể khác nhau về:

- `aud`: resource server đích.
- `scope`/permission: quyền được cấp cho API đích.
- `exp`: thời hạn token.
- `azp`, `act` hoặc thông tin client/actor theo provider.
- `sub`, tenant và các claim liên quan đến subject.
- Cách ký, định dạng và chính sách sử dụng.

API A không nên chuyển nguyên token đầu vào đến API B. Nếu `aud` không dành cho API B, API B phải từ chối. Tái sử dụng token sai audience vừa vi phạm ranh giới bảo mật vừa có thể làm lộ quyền của một API cho resource khác.

Không sửa payload JWT để thay `aud` hoặc `scope`. Chỉ authorization server mới được phát hành token downstream hợp lệ.

## Consent và quyền delegated

OBO không có nghĩa middle tier có thể tự cấp quyền thay người dùng. Authorization server phải kiểm tra rằng client được phép thực hiện luồng này, token đầu vào đại diện cho subject hợp lệ và các scope downstream đã được consent hoặc được quản trị viên cấp theo policy.

Tùy provider, consent có thể được cấp trước bởi quản trị viên, được người dùng chấp thuận trong authorization flow ban đầu hoặc được yêu cầu bổ sung khi API downstream cần scope mới. Một số policy yêu cầu xác thực mạnh hơn hoặc điều kiện bổ sung cho resource nhạy cảm.

API A không được:

- Tự thêm scope vượt quá nhu cầu hoặc vượt quá quyền đã được cấp.
- Giả định consent cho API A cũng bao gồm consent cho mọi API B.
- Bỏ qua lỗi consent bằng cách gọi API B bằng application-only token nếu hành động yêu cầu quyền delegated.
- Yêu cầu mật khẩu người dùng để tự xử lý consent.

Nếu provider trả lỗi yêu cầu tương tác, API A cần xử lý theo hợp đồng: trả claims challenge hoặc chỉ dẫn phù hợp cho client để bắt đầu authorization flow mới. Không tự chuyển hướng người dùng từ server-to-server request nếu kiến trúc không quy định cách tương tác đó.

## Claims challenge và xác thực bổ sung

API downstream có thể yêu cầu điều kiện xác thực bổ sung, ví dụ MFA, thiết bị tuân thủ hoặc mức assurance cao hơn. Provider có thể biểu diễn yêu cầu bằng claims challenge trong phản hồi lỗi hoặc header `WWW-Authenticate` theo profile riêng.

Khi nhận challenge:

1. API A xác định đây là yêu cầu tương tác/xác thực bổ sung, không phải lỗi mạng thông thường.
2. API A không bỏ qua challenge và không thử lại cùng token vô hạn.
3. API A chuyển thông tin challenge cần thiết về client theo hợp đồng provider, sau khi kiểm tra và giới hạn dữ liệu trả về.
4. Client khởi động authorization flow phù hợp để người dùng hoàn tất MFA/consent/điều kiện policy.
5. Client gửi access token mới dành cho API A; API A thực hiện lại OBO theo hợp đồng.
6. Nếu challenge vẫn chưa được đáp ứng, từ chối hành động và thông báo rõ ràng.

Không tự tạo claims JSON hoặc sửa challenge để hạ mức bảo đảm. Challenge phải được chuyển tiếp đúng theo tài liệu provider và không được làm lộ dữ liệu nhạy cảm trong log.

## Cache token OBO an toàn

Token exchange có thể tốn thời gian và authorization server có thể giới hạn tần suất. Middle tier thường cache access token downstream đến gần thời điểm hết hạn. Cache cần phân tách theo toàn bộ ngữ cảnh ủy quyền, không chỉ theo user ID.

Khóa cache có thể cần bao gồm:

- Issuer và tenant.
- Client/API A thực hiện OBO.
- Subject `(iss, sub)` hoặc định danh subject tương ứng.
- Resource/audience API B.
- Tập scope thực tế được cấp.
- Claims challenge/authentication context nếu provider yêu cầu.
- Token binding hoặc thông tin khóa/certificate nếu token bị ràng buộc sender.

Không dùng một token downstream cho mọi người dùng hoặc mọi tenant. Không cache token chỉ theo email hoặc username. Không ghi access token vào log, metric label, distributed trace hoặc cache không mã hóa.

Khi cache, đặt thời điểm hết hạn sớm hơn `exp` một khoảng đệm để tránh dùng token đúng lúc hết hạn. Nếu token bị thu hồi hoặc policy yêu cầu kiểm tra trạng thái mới, cache phải có cơ chế invalidation hoặc TTL phù hợp. Khi refresh/renew theo SDK hoặc provider contract, chỉ lưu token mới nhất theo thao tác nguyên tử.

## Chuỗi nhiều dịch vụ và actor context

Một request có thể đi qua nhiều dịch vụ: API A gọi API B, rồi API B gọi API C. Nếu cần tiếp tục delegated user context, mỗi bước phải dùng cơ chế token exchange/OBO được provider và trust architecture hỗ trợ.

Không chuyển token của API A xuyên suốt toàn bộ chuỗi. Mỗi resource server phải nhận token có audience dành cho chính nó. Khi đổi token tiếp, dịch vụ hiện tại phải xác thực client của mình và chứng minh subject/actor context theo hợp đồng.

Nếu provider phát hành claim actor như `act` hoặc thông tin authorized party như `azp`, resource server có thể dùng chúng theo semantics đã thống nhất. Không tự giả định claim này luôn có mặt hoặc có cùng cấu trúc giữa các provider.

Giới hạn số tầng delegation, scope và resource được phép. Chuỗi delegation quá dài làm khó audit, tăng nguy cơ confused deputy và mở rộng phạm vi tác động khi một dịch vụ bị xâm phạm.

## Xử lý lỗi OBO

| Lỗi/tình huống | Nguyên nhân có thể | Hành động phù hợp |
|---|---|---|
| `invalid_grant` | Token đầu vào không hợp lệ, hết hạn, bị thu hồi hoặc không phù hợp với grant OBO. | Không retry cùng token mù quáng; yêu cầu client lấy token đầu vào mới hoặc xác thực lại theo chính sách. |
| `invalid_client` | API A xác thực sai hoặc credential client không hợp lệ. | Sửa cấu hình/credential của middle tier; không yêu cầu user nhập lại mật khẩu. |
| `invalid_scope` | Scope downstream không hợp lệ hoặc không được client cấp phép yêu cầu. | Kiểm tra hợp đồng scope và cấu hình resource; không tự nâng quyền. |
| `unauthorized_client` | Client không được phép dùng grant OBO/token exchange. | Kiểm tra registration, grant enablement và policy provider. |
| Consent/interaction required | Cần người dùng hoặc quản trị viên cấp quyền/xác thực bổ sung. | Trả challenge/điều hướng theo provider contract; không bỏ qua điều kiện. |
| API B trả `401` | Token downstream không hợp lệ, hết hạn, sai issuer/audience hoặc không được chấp nhận. | Kiểm tra token acquisition và cấu hình API B; không chuyển token đầu vào thay thế. |
| API B trả `403` | Token hợp lệ nhưng scope/policy không cho phép hành động hoặc tài nguyên. | Không retry cùng request để nâng quyền; xử lý theo quy trình cấp quyền. |
| `429`, `5xx`, timeout | Provider/API tạm thời lỗi hoặc giới hạn tốc độ. | Backoff có giới hạn, tôn trọng `Retry-After`, chống request trùng; không đổi sang quyền rộng hơn. |

Mã lỗi và cách biểu diễn challenge phụ thuộc provider. Client cần dựa vào mã OAuth, HTTP status và tài liệu hợp đồng, không suy ra nguyên nhân chỉ từ một chuỗi `error_description`.

## Không fallback âm thầm sang application-only token

Một lỗi nguy hiểm là OBO thất bại, sau đó API A lấy client credentials token của chính ứng dụng rồi tiếp tục hành động như thể vẫn đang thay mặt người dùng.

Hai token có ngữ nghĩa khác nhau:

- **Delegated token:** quyền ứng dụng thực hiện thay mặt người dùng, bị giới hạn bởi quyền người dùng, client, consent và policy.
- **Application token:** quyền của workload/client tự hành động, không đại diện cho user consent.

Nếu API A âm thầm đổi sang application token, API B có thể thực hiện hành động bằng quyền rộng của dịch vụ thay vì quyền của người dùng. Điều này tạo confused deputy và có thể vượt qua kiểm soát truy cập dự kiến.

Chỉ dùng application-only access khi nghiệp vụ được thiết kế riêng cho tác vụ nền không có user context, có policy và audit độc lập. Khi một request được khởi tạo dưới dạng delegated OBO, lỗi OBO phải dẫn đến từ chối hoặc yêu cầu tương tác, không tự động đổi mô hình ủy quyền.

## Ví dụ: cổng nhân viên gọi API hóa đơn

Một nhân viên đăng nhập vào cổng nội bộ. Cổng nhận access token dành cho `Employee API` với quyền đọc dữ liệu hồ sơ. Khi người dùng yêu cầu xem hóa đơn, Employee API cần gọi `Invoice API` thay mặt người dùng.

Thiết kế:

1. Employee API xác minh token đầu vào: issuer, audience, thời hạn, chữ ký/trạng thái và scope.
2. Employee API xác định subject và tenant từ token đã xác minh; kiểm tra người dùng có quyền yêu cầu xem hóa đơn.
3. Employee API xác thực chính nó với authorization server bằng credential được bảo vệ.
4. Employee API yêu cầu token downstream theo hợp đồng OBO của provider, chỉ xin `invoices.read` và resource/audience của Invoice API.
5. Authorization server kiểm tra grant, consent, tenant, client và policy; phát token mới dành cho Invoice API.
6. Employee API gửi token mới đến Invoice API.
7. Invoice API xác minh token, kiểm tra delegated scope và kiểm tra hóa đơn có thuộc tenant/phạm vi người dùng được phép truy cập hay không.
8. Employee API trả kết quả và ghi audit gồm subject, actor/client, resource, hành động và kết quả.

Nếu Invoice API yêu cầu MFA hoặc consent bổ sung, Employee API trả challenge theo hợp đồng. Nếu người dùng không đáp ứng, yêu cầu bị từ chối. Employee API không dùng token quản trị ứng dụng để lấy hóa đơn thay người dùng.

## Checklist triển khai OBO

- Token đầu vào có được cấp cho chính API/middle tier đang thực hiện OBO không?
- API A đã xác minh chữ ký/trạng thái, issuer, audience, thời hạn và scope trước khi trao đổi chưa?
- Client trung gian có xác thực riêng với authorization server không?
- Hợp đồng OBO có được xác định theo đúng provider, tenant và phiên bản không?
- Grant type, tham số assertion/subject token, resource/audience và scope có đúng tài liệu provider không?
- Có phân biệt OBO provider-specific với RFC 8693 Token Exchange không?
- Token downstream có audience dành cho đúng API đích không?
- Scope có theo nguyên tắc quyền tối thiểu và đã được consent/policy cấp không?
- API downstream có kiểm tra token và policy trên tenant/tài nguyên cụ thể không?
- Có xử lý claims challenge, MFA và consent bổ sung theo đúng hợp đồng không?
- Cache có phân tách theo issuer, tenant, client, subject, resource, scope và context không?
- Token/credential có được bảo vệ khỏi log, trace, URL và cache không mã hóa không?
- Có xử lý race, timeout, retry và token rotation mà không dùng lại token cũ mù quáng không?
- Có tránh fallback âm thầm từ delegated token sang application-only token không?
- Audit có thể hiện subject, actor/client, API đích và quyết định mà không ghi token thô không?
- Có giới hạn độ sâu delegation và các resource mà middle tier được phép gọi không?

## Tự kiểm tra

1. OBO giải quyết vấn đề gì khi một middle tier cần gọi API downstream thay mặt người dùng?
2. Vì sao access token dành cho API A không nên được chuyển nguyên vẹn sang API B?
3. OBO khác OAuth 2.0 Token Exchange RFC 8693 ở điểm nào?
4. Vì sao phải đọc hợp đồng của đúng provider thay vì giả định mọi OBO request có cùng tham số?
5. API A cần kiểm tra những gì trên token đầu vào trước khi yêu cầu token downstream?
6. Vì sao client authentication của API A khác với access token đại diện người dùng?
7. Scope downstream và consent được quyết định như thế nào?
8. Khi API B trả claims challenge, middle tier nên xử lý ra sao?
9. Vì sao cache token OBO không thể chỉ dùng user ID làm cache key?
10. Vì sao fallback âm thầm sang application-only token có thể tạo confused deputy?
11. Trong chuỗi API A → API B → API C, mỗi API cần bảo đảm audience và actor context như thế nào?

OBO cho phép dịch vụ trung gian tiếp tục ngữ cảnh ủy quyền của người dùng khi gọi API downstream, nhưng chỉ trong phạm vi hợp đồng và policy của authorization server. Hãy xác minh token đầu vào dành cho chính middle tier, xác thực client riêng, yêu cầu resource/scope tối thiểu, dùng token mới đúng audience và để API đích kiểm tra quyền nghiệp vụ. Khi tham số, consent hoặc claims challenge khác nhau giữa các nhà cung cấp, tuân thủ đúng hợp đồng đã đăng ký thay vì tự suy diễn hoặc hạ mức bảo vệ.
