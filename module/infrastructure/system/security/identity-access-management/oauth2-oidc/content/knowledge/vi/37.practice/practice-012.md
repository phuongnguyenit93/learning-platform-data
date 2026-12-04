# Hoàn thiện bảng quyền, threat model và runbook tích hợp

Bài thực hành này kết nối các quyết định OAuth 2.0 và OpenID Connect thành một bộ tài liệu có thể dùng để triển khai và vận hành một tích hợp thực tế. Bạn sẽ xác định ai được làm gì trên tài nguyên nào, mô hình hóa các đường tấn công có thể phá vỡ ranh giới tin cậy, rồi viết runbook để đội phát triển và vận hành xử lý đăng nhập, gọi API, làm mới token, thu hồi và sự cố.

Một tích hợp không thể được đánh giá chỉ bằng việc đăng nhập thành công. Hệ thống còn phải chứng minh token được phát hành cho đúng client và resource, quyền được giới hạn theo tenant và hành động, phiên có thể kết thúc, lỗi được xử lý an toàn và đội vận hành có đủ thông tin để khắc phục mà không làm lộ credential.

**Sản phẩm cuối của bài thực hành gồm ba phần liên kết với nhau: bảng quyền, threat model và runbook tích hợp.** Mỗi quyết định trong bảng quyền cần có bằng chứng trong token hoặc nguồn policy; mỗi rủi ro trong threat model cần có biện pháp kiểm soát và test; mỗi kiểm soát vận hành cần xuất hiện trong runbook.

## 1. Bối cảnh bài thực hành

Bạn đang tích hợp nền tảng SaaS đa tenant có tên WorkHub. Hệ thống phục vụ nhiều tổ chức trên cùng hạ tầng và có các thành phần:

- **Web Console:** ứng dụng web cho nhân viên và quản trị viên của từng tổ chức.
- **Mobile App:** ứng dụng di động để người dùng xem công việc và phê duyệt yêu cầu.
- **Workload Services:** service nền xử lý thông báo, đồng bộ và báo cáo.
- **Identity Provider:** OpenID Provider/authorization server (OP/AS) chịu trách nhiệm xác thực, cấp token, consent, refresh và logout.
- **Orders API:** API đọc và cập nhật đơn hàng.
- **Billing API:** API đọc hóa đơn và quản lý thanh toán.
- **Files API:** API tải lên, tải xuống và chia sẻ tài liệu.
- **Administration API:** API quản lý thành viên và cấu hình tenant.
- **Support Console:** công cụ nội bộ cho nhân viên hỗ trợ có quyền truy cập theo phê duyệt.

Mỗi người dùng có thể thuộc một hoặc nhiều tenant. Ví dụ, Lan là người xem hóa đơn tại tenant Northwind và quản lý thành viên tại tenant Contoso. Một role trong tenant này không tự động có hiệu lực trong tenant khác.

Web Console và Mobile App sử dụng Authorization Code Flow với PKCE. Web Console có backend có thể giữ credential phía server; Mobile App là public client. Workload Services dùng danh tính workload để truy cập API và không mượn token người dùng làm credential dùng chung. API kiểm tra access token và quyền trên từng tài nguyên.

### 1.1. Tài sản cần bảo vệ

Trước khi lập bảng quyền, hãy liệt kê tài sản và hậu quả khi chúng bị xâm phạm.

| Tài sản | Ví dụ | Hậu quả nếu bị lộ hoặc sửa đổi |
|---|---|---|
| Danh tính người dùng | Subject, thông tin xác thực, trạng thái tài khoản | Chiếm tài khoản, giả mạo người dùng |
| Client identity | Client ID, secret, private key, certificate | Giả mạo ứng dụng hoặc workload |
| Authorization code | Code đang chờ đổi tại token endpoint | Code interception hoặc đổi code trái phép |
| Access token | Token dành cho API | Truy cập dữ liệu và thao tác ngoài quyền |
| Refresh token | Credential cấp access token mới | Duy trì truy cập sau khi access token hết hạn |
| Session | Cookie và trạng thái phiên | Chiếm hoặc sử dụng lại phiên |
| Tenant membership | Quan hệ người dùng với tenant và role | Truy cập chéo tenant |
| Business data | Đơn hàng, hóa đơn, tài liệu | Rò rỉ, sửa đổi hoặc xóa dữ liệu |
| Policy và cấu hình | Scope, audience, redirect URI, key mapping | Cấp quyền sai hoặc mở rộng trust boundary |
| Audit/telemetry | Lịch sử đăng nhập, quyết định truy cập | Mất khả năng điều tra hoặc lộ dữ liệu cá nhân |

Không đưa token, secret, private key hoặc cookie thật vào tài liệu thực hành. Dùng placeholder và mã tham chiếu giả lập.

## 2. Vẽ luồng và ranh giới tin cậy

Trước khi quyết định quyền, hãy vẽ luồng dữ liệu. Mục tiêu là nhận diện nơi credential đi qua, nơi quyết định quyền được thực hiện và nơi dữ liệu tenant được truy cập.

Luồng đăng nhập web/mobile điển hình:

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Web/Mobile Client
    participant OP as OpenID Provider
    participant API as Resource API
    participant DB as Tenant Data Store

    U->>C: Bắt đầu đăng nhập
    C->>OP: Authorization request + state + PKCE
    OP-->>C: Redirect với authorization code
    C->>OP: Token request + code verifier
    OP-->>C: Access token + ID token
    C->>API: API request + access token
    API->>API: Validate token và authorize
    API->>DB: Query với tenant scope đã xác minh
    DB-->>API: Kết quả đúng tenant
    API-->>C: Response
~~~

Các ranh giới tin cậy cần đánh dấu:

1. Trình duyệt/thiết bị người dùng đến ứng dụng client.
2. Client đến OP/AS.
3. Client hoặc gateway đến resource server.
4. Resource server đến membership/policy store.
5. Resource server đến database, cache và object storage.
6. Workload service đến token endpoint hoặc identity broker.
7. Support Console đến dữ liệu nhiều tenant.
8. Hệ thống production đến logging, tracing và monitoring.

Ở mỗi ranh giới, ghi rõ dữ liệu nào đi qua, ai xác thực bên gửi, cách bảo vệ kênh truyền và cách kiểm tra quyền. HTTPS bảo vệ dữ liệu trên đường truyền nhưng không chứng minh tenant ID do client gửi là tenant mà người dùng được phép truy cập.

### 2.1. Phân biệt các loại principal

Không gộp người dùng, OAuth client và workload thành một danh tính.

| Principal | Ví dụ | Vai trò trong quyết định |
|---|---|---|
| User subject | Lan | Người được truy cập hoặc thực hiện hành động |
| OAuth client | web-console | Ứng dụng yêu cầu token |
| Workload identity | orders-worker | Service tự gọi API hoặc hành động thay subject |
| Actor | Service thực hiện thao tác thay người dùng | Thành phần thực hiện hành động trong delegation |
| Support operator | Nhân viên hỗ trợ | Người truy cập theo quyền đặc biệt và thời hạn |
| Tenant | Northwind | Phạm vi dữ liệu và membership |

Khi một service gọi API thay mặt người dùng, cần ghi riêng subject và actor. Client ID cho biết ứng dụng nào yêu cầu token; nó không tự cấp quyền nghiệp vụ cho mọi người dùng của ứng dụng đó.

## 3. Hoàn thiện bảng quyền

Bảng quyền là tài liệu mô tả quyết định truy cập. Mỗi dòng phải chỉ rõ principal, tenant, resource, action, điều kiện và kết quả. Không ghi chung chung “user đã đăng nhập thì được truy cập”.

### 3.1. Các chiều của một quyết định

Một quyết định có thể được biểu diễn bằng bộ thuộc tính:

~~~text
Decision = (
  issuer,
  subject,
  client,
  actor,
  tenant,
  resource,
  action,
  scope,
  role,
  authentication_context,
  environment
)
~~~

Không phải hệ thống nào cũng cần mọi thuộc tính trong mọi request. Tuy nhiên, tài liệu phải xác định thuộc tính nào bắt buộc cho từng API và nguồn nào cung cấp nó.

- **Issuer và subject:** danh tính đã được xác minh; khóa tài khoản nội bộ thường dựa trên cặp issuer/subject.
- **Client:** ứng dụng đã yêu cầu token.
- **Actor:** workload hoặc service đang hành động thay subject, nếu có delegation.
- **Tenant:** phạm vi dữ liệu đã được resolve và kiểm tra membership.
- **Resource và action:** đối tượng cùng thao tác cần thực hiện.
- **Scope:** quyền OAuth ở mức API hoặc nhóm thao tác.
- **Role/permission:** quyền nghiệp vụ có phạm vi tenant và resource.
- **Authentication context:** mức xác thực, MFA/step-up hoặc điều kiện phiên khi cần.
- **Environment:** production, staging hoặc môi trường khác.

### 3.2. Phân biệt scope, role và quyền trên tài nguyên

Scope trong access token thường biểu diễn quyền mà client được cấp để gọi một API hoặc nhóm endpoint. Role thường biểu diễn trách nhiệm nghiệp vụ trong một tenant. Quyền trên tài nguyên quyết định chủ thể có thể thao tác trên một đối tượng cụ thể hay không.

Ví dụ:

- Scope `orders:read` cho phép gọi nhóm API đọc đơn hàng.
- Role `tenant_order_manager` cho phép quản lý đơn hàng trong tenant cụ thể.
- Policy kiểm tra đơn hàng 123 có thuộc tenant đó và người dùng có quyền xem đơn hàng này hay không.

Một scope rộng không nên thay thế kiểm tra ownership hoặc tenant boundary. Một role `admin` không có phạm vi tenant rõ ràng cũng không nên được hiểu là quyền quản trị toàn hệ thống.

### 3.3. Bảng quyền mẫu

Dùng bảng sau làm điểm khởi đầu. Hãy điều chỉnh theo yêu cầu thực tế và ghi rõ mọi ngoại lệ.

| Principal | Tenant | Resource | Action | Điều kiện | Quyết định |
|---|---|---|---|---|---|
| User có role `order_viewer` | Tenant đang hoạt động | Orders | Read | Membership active, scope `orders:read`, object thuộc tenant | Allow |
| User có role `order_editor` | Tenant đang hoạt động | Orders | Update | Membership active, scope `orders:write`, policy cho phép trạng thái đơn hàng | Allow |
| User không có membership | Tenant bất kỳ | Orders | Read/Update | Không có quan hệ với tenant | Deny |
| User có role `billing_viewer` | Tenant đang hoạt động | Invoices | Read | Scope `billing:read`, invoice thuộc tenant | Allow |
| User có role `billing_viewer` | Tenant đang hoạt động | Billing | Refund | Role không có quyền refund | Deny |
| Workload `report-worker` | Tenant được cấp trong policy | Reports | Read | Workload identity hợp lệ, audience `reports-api`, scope tối thiểu | Allow |
| Workload `notify-worker` | Tenant bất kỳ | Administration | Manage members | Không có quyền quản trị thành viên | Deny |
| Support operator | Tenant được phê duyệt | Files | Read | Ticket hợp lệ, approval, thời hạn và audit | Conditional allow |
| Anonymous | Không xác định | Administration | Any | Không có principal đã xác thực | Deny |
| User có role admin ở tenant A | Tenant B | Administration | Manage | Không có membership admin ở B | Deny |

Đối với mỗi dòng, bổ sung các cột vận hành:

- Nguồn bằng chứng: token claim, membership store, policy engine hoặc workload registry.
- Chủ sở hữu policy.
- Thời hạn cache nếu có.
- Log/audit event cần tạo.
- Test case xác minh allow và deny.
- Ngày review và trạng thái phê duyệt.

### 3.4. Quy tắc quyết định

Viết các quy tắc bằng ngôn ngữ rõ ràng trước khi chuyển thành policy kỹ thuật:

1. Mặc định từ chối nếu thiếu principal, tenant, resource hoặc action cần thiết.
2. Chỉ tin claim sau khi xác minh token theo issuer, audience, chữ ký, thời hạn và profile.
3. Tenant selector từ URL, hostname hoặc header chỉ là yêu cầu chọn phạm vi; phải resolve và kiểm tra membership.
4. Role có hiệu lực trong tenant mà nó được gán.
5. Scope phải phù hợp API; quyền trên object vẫn được kiểm tra riêng.
6. Client identity không thay thế user authorization.
7. Workload chỉ được gọi resource đã được policy cho phép.
8. Cross-tenant support là quyền riêng, cần approval, time limit và audit.
9. Mọi thay đổi quyền phải có hiệu lực theo thời gian đã định nghĩa; cache không được giữ quyền đã thu hồi quá lâu.
10. Không có quy tắc cho phép rõ ràng thì từ chối và ghi nhận lý do an toàn.

### 3.5. Mẫu bảng quyền để hoàn thiện

Sao chép mẫu này cho từng API và điền các ô còn thiếu:

| Principal/actor | Tenant scope | Resource | Action | Scope | Role/permission | Điều kiện bổ sung | Nguồn kiểm tra | Allow/Deny |
|---|---|---|---|---|---|---|---|---|
| `<principal>` | `<tenant>` | `<resource>` | `<action>` | `<scope>` | `<role>` | `<condition>` | `<evidence source>` | `<decision>` |

Nếu một API có nhiều action, tạo dòng riêng cho read, create, update, delete, approve, export và administer. Không gộp các thao tác có tác động khác nhau vào một quyền `manage` nếu không có định nghĩa rõ.

## 4. Xây dựng threat model

Threat model giúp nhóm triển khai xác định điều gì có thể bị tấn công, kẻ tấn công cần điều kiện nào, tác động ra sao và kiểm soát nào giảm rủi ro. Dùng STRIDE làm khung phân loại, nhưng tập trung vào luồng OAuth/OIDC và ranh giới tenant của WorkHub.

### 4.1. Xác định threat actor

Các actor có thể gồm:

- Người dùng hợp lệ cố truy cập tenant hoặc tài nguyên ngoài quyền.
- Kẻ tấn công đánh cắp authorization code, token, cookie hoặc client credential.
- Ứng dụng client bị cấu hình sai hoặc bị xâm phạm.
- Workload/service bị chiếm quyền.
- Tenant administrator có hành vi vượt phạm vi.
- Nhân viên hỗ trợ lạm dụng quyền cross-tenant.
- Bên thứ ba hoặc provider bị cấu hình sai.
- Người có quyền truy cập log, backup hoặc telemetry không phù hợp.

Không giả định mọi request đến từ người dùng cuối. Workload, gateway, browser extension, automation và support operator cũng có thể tạo request.

### 4.2. STRIDE cho tích hợp OAuth/OIDC

| STRIDE | Mối đe dọa trong WorkHub | Tác động | Kiểm soát cần ghi |
|---|---|---|---|
| Spoofing | Giả mạo issuer, client, workload hoặc tenant host | Nhận nhầm danh tính | Issuer allowlist, client authentication, workload federation, domain verification |
| Tampering | Sửa state, redirect URI, tenant header hoặc policy mapping | Đổi đích callback hoặc phạm vi dữ liệu | State binding, exact redirect URI, trusted proxy, immutable tenant context |
| Repudiation | Người dùng/service phủ nhận thao tác | Không truy vết được quyết định | Audit event, correlation ID, actor/subject separation, log integrity |
| Information disclosure | Token trong log, IDOR, cache cross-tenant | Rò rỉ credential hoặc dữ liệu | Redaction, audience check, tenant-scoped query/cache, least privilege |
| Denial of service | Token endpoint polling/retry storm, JWKS fetch flood | Login/API không khả dụng | Rate limit, backoff, jitter, cache, circuit breaker, concurrency cap |
| Elevation of privilege | Scope escalation, role toàn cục, refresh token bị lạm dụng | Quyền vượt mức | Scope policy, tenant-scoped roles, sender constraint/rotation, object authorization |

STRIDE là cách phân loại để tìm câu hỏi, không phải danh sách kiểm soát đầy đủ. Với mỗi rủi ro, cần ghi luồng bị ảnh hưởng, điều kiện khai thác, xác suất, tác động, kiểm soát hiện có, rủi ro còn lại và người chịu trách nhiệm.

### 4.3. Abuse case trọng yếu

Ít nhất hãy mô hình hóa các tình huống sau:

**A. Authorization code interception hoặc replay**

Kẻ tấn công lấy được code từ callback hoặc log và cố đổi code. Phòng vệ gồm Authorization Code Flow, PKCE S256, redirect URI exact match, state, issuer validation và code dùng một lần. Kiểm thử code đã dùng, verifier sai và callback sai.

**B. Authorization server mix-up**

Client hỗ trợ nhiều issuer nhưng không xác minh response issuer. Code có thể bị gửi đến token endpoint sai. Phòng vệ bằng RFC 9207 issuer response hoặc redirect URI riêng cho từng issuer, kết hợp transaction state đã lưu.

**C. Token leakage**

Access token hoặc refresh token bị lộ qua log, browser storage, crash dump, proxy hoặc telemetry. Giảm thiểu bằng lưu trữ phù hợp, TLS, redaction, token TTL, rotation và sender constraint khi hỗ trợ. Định nghĩa cách thu hồi và xử lý token đã cấp.

**D. Cross-tenant access**

Người dùng đổi tenant ID trong URL/header hoặc đoán object ID. Phòng vệ bằng membership check, tenant-scoped role, object-level authorization, truy vấn có tenant predicate và cache key có tenant. Kiểm thử với hai tenant có object ID giống nhau.

**E. Refresh token reuse**

Kẻ tấn công dùng refresh token đã bị rotation hoặc nhiều request đồng thời dùng cùng token. Phòng vệ bằng single-flight, lưu token mới nguyên tử, rotation/reuse detection và recovery rõ ràng khi response bị mất.

**F. JWKS/key rotation failure**

Resource server không cập nhật khóa hoặc tải key từ nguồn không tin cậy. Phòng vệ bằng issuer-bound JWKS URI, allowlist thuật toán, refresh có kiểm soát khi gặp `kid` mới và quy trình khẩn cấp khi key bị lộ.

**G. Consent hoặc scope overreach**

Client yêu cầu quyền vượt nhu cầu, hoặc người dùng không hiểu dữ liệu được chia sẻ. Phòng vệ bằng scope tối thiểu, consent minh bạch, tách quyền nhạy cảm và review định kỳ.

**H. Cross-tenant support abuse**

Support operator dùng quyền rộng để đọc dữ liệu ngoài ticket. Phòng vệ bằng approval, time-bound access, lý do bắt buộc, audit actor/subject và cảnh báo truy cập bất thường.

### 4.4. Risk register

Dùng bảng sau để ghi kết quả threat modeling:

| ID | Tài sản/luồng | Threat và điều kiện khai thác | Tác động | Khả năng (1-5) | Mức độ (1-5) | Kiểm soát | Rủi ro còn lại | Owner |
|---|---|---|---|---:|---:|---|---|---|
| T-01 | Token callback | Code bị lộ trước khi exchange | Account/API compromise |  |  | PKCE, state, exact redirect |  |  |
| T-02 | Tenant data | Selector bị sửa và thiếu membership check | Cross-tenant disclosure |  |  | Tenant context, object policy |  |  |
| T-03 | Refresh token | Token cũ bị replay hoặc refresh race | Phiên bị chiếm hoặc bị hủy |  |  | Rotation, single-flight |  |  |
| T-04 | Audit | Token bị ghi vào log | Credential exposure |  |  | Redaction, access control |  |  |
| T-05 | Support | Quyền cross-tenant bị lạm dụng | Data exposure |  |  | Approval, expiry, audit |  |  |
| T-06 | Workload identity | Subject hoặc audience mapping sai khiến workload gọi API ngoài quyền | Unauthorized service access |  |  | Issuer/subject binding, audience restriction, workload policy |  |  |
| T-07 | Consent và scope | Client xin hoặc được cấp quyền vượt nhu cầu nghiệp vụ | Excessive data access |  |  | Least privilege, consent review, scope policy |  |  |

Có thể tính điểm ưu tiên ban đầu bằng khả năng nhân tác động. Đây chỉ là cách sắp xếp thảo luận, không thay thế đánh giá chuyên môn. Một rủi ro có xác suất thấp nhưng tác động rất lớn vẫn có thể cần xử lý trước.

## 5. Viết runbook tích hợp

Runbook là hướng dẫn có thể làm theo khi thiết lập, triển khai, vận hành hoặc xử lý lỗi. Nó phải ghi điều kiện tiên quyết, bước thao tác, kết quả mong đợi, cách xác minh và cách khôi phục. Tránh ghi bí mật thật hoặc các giá trị môi trường production trong tài liệu dùng chung.

### 5.1. Thông tin provider và client

Mỗi provider profile cần có:

| Trường | Giá trị cần ghi |
|---|---|
| Provider/issuer | Issuer identifier chính xác |
| Discovery metadata | URI và thời điểm xác minh |
| Authorization endpoint | Endpoint đã kiểm tra |
| Token endpoint | Endpoint đã kiểm tra |
| JWKS URI | URI gắn với issuer tin cậy |
| UserInfo endpoint | Nếu ứng dụng sử dụng |
| Revocation/introspection | Endpoint và client auth method nếu hỗ trợ |
| End-session endpoint | Nếu hỗ trợ RP-Initiated Logout |
| Client ID | Định danh client, không phải secret |
| Client type | Public hoặc confidential |
| Redirect URI | Exact URI theo môi trường |
| Grant/response type | Authorization Code, refresh nếu được phép |
| PKCE | Bắt buộc S256 cho public client và theo policy |
| Client authentication | Phương thức đã đăng ký |
| Scopes/resources | Danh sách tối thiểu theo API |
| Token profile | JWT/opaque, issuer, audience, claim |
| Logout mode | RP-Initiated, Front-Channel, Back-Channel nếu có |
| Owner và contact | Nhóm sở hữu tích hợp và kênh hỗ trợ |

Không đưa client secret, private key, certificate private material hoặc token vào runbook. Chỉ ghi tên secret reference và vị trí quản lý an toàn.

### 5.2. Runbook: đăng ký và cấu hình client

1. Xác nhận issuer thuộc danh sách provider tin cậy.
2. Lấy metadata qua HTTPS và xác minh trường issuer khớp chính xác.
3. Ghi endpoint, JWKS URI và khả năng giao thức đã xác minh.
4. Chọn client type phù hợp. Public client không nhúng secret; confidential client lưu credential trong secret manager hoặc kho bảo mật tương đương.
5. Đăng ký redirect URI cụ thể cho từng môi trường.
6. Bật Authorization Code Flow và PKCE S256 theo policy.
7. Chọn client authentication method đã được provider hỗ trợ.
8. Đăng ký scope và resource tối thiểu cần thiết.
9. Cấu hình issuer response validation cho multi-provider flow.
10. Kiểm thử login, callback, token exchange, token validation và logout ở sandbox/staging.
11. Lưu profile, bằng chứng kiểm thử, owner và ngày review.
12. Chỉ đưa production sau khi các lỗi bảo mật trọng yếu đã được xử lý hoặc có quyết định chấp nhận rủi ro được ghi nhận.

### 5.3. Runbook: đăng nhập và tạo phiên

Khi người dùng chọn đăng nhập:

1. Client tạo transaction reference ngẫu nhiên.
2. Client sinh state và PKCE verifier mới; tạo code challenge bằng S256.
3. Với OIDC, tạo nonce nếu flow yêu cầu.
4. Lưu transaction phía client/server theo kiến trúc, gắn issuer, redirect URI, token endpoint và thời hạn.
5. Redirect trình duyệt đến authorization endpoint đã cấu hình.
6. Khi callback về, tra transaction bằng state và kiểm tra chưa hết hạn/chưa dùng.
7. Xác minh issuer response theo RFC 9207 hoặc callback route riêng.
8. Xử lý authorization error sau khi kiểm tra state và issuer.
9. Gửi authorization code đến đúng token endpoint đã lưu, kèm PKCE verifier và client authentication nếu cần.
10. Xác minh token response và ID token theo OIDC.
11. Tạo session ID mới, xoay session identifier và lưu trạng thái phiên an toàn.
12. Chuyển người dùng đến trang đích đã được allowlist.

Nếu state không khớp, issuer sai hoặc callback không đúng, từ chối flow. Không thử đổi code ở provider khác và không bỏ qua PKCE để khôi phục đăng nhập.

### 5.4. Runbook: xác minh access token và authorize API

Resource server cần thực hiện theo thứ tự:

1. Xác định token profile và issuer được phép.
2. Nếu JWT, xác minh chữ ký với JWKS từ URI tin cậy; nếu opaque, gọi introspection theo cấu hình.
3. Kiểm tra thuật toán, issuer, audience/resource, thời hạn và loại token.
4. Đọc scope và claim theo profile đã xác nhận.
5. Resolve tenant từ selector hoặc ngữ cảnh được thiết kế.
6. Kiểm tra membership hiện tại của subject trong tenant.
7. Kiểm tra role/permission, actor nếu có, resource ownership và action.
8. Tạo tenant context server-side bất biến.
9. Thực thi truy vấn có tenant predicate và object-level authorization.
10. Ghi audit event tối thiểu cho quyết định allow/deny.

Nếu token hợp lệ nhưng audience sai, scope thiếu hoặc membership không còn, từ chối. Không dùng ID token thay access token và không coi tenant header là bằng chứng quyền.

### 5.5. Runbook: refresh token

1. Kiểm tra access token sắp hết hạn theo clock policy.
2. Dùng single-flight hoặc khóa theo session/token family để tránh refresh đồng thời.
3. Gửi refresh token đến token endpoint với client authentication và sender proof nếu được yêu cầu.
4. Nếu rotation thành công, lưu access token và refresh token mới nguyên tử.
5. Đánh dấu token cũ không còn được dùng.
6. Nếu `invalid_grant`, kiểm tra revoked/expired/reuse theo telemetry an toàn và yêu cầu xác thực lại khi cần.
7. Nếu timeout sau khi request có thể đã được xử lý, đánh dấu kết quả không xác định; không retry mù refresh token cũ.
8. Chỉ dùng recovery/grace mechanism nếu provider tài liệu hóa và đã kiểm thử.
9. Theo dõi refresh reuse, concurrency, timeout và tỷ lệ reauthentication.

Nếu hệ thống dùng DPoP hoặc mTLS, xác minh proof/key/certificate binding theo profile. Không chuyển binding sang key mới chỉ vì client gửi một public key mới trong request.

### 5.6. Runbook: logout và thu hồi

Logout ở ứng dụng, OIDC logout và token revocation là các thao tác khác nhau. Runbook cần ghi thứ tự phù hợp với sản phẩm:

1. Ngăn ứng dụng tạo request bảo vệ mới từ phiên đang logout.
2. Gọi revocation endpoint với token được hỗ trợ, nếu policy yêu cầu.
3. Thực hiện RP-Initiated Logout nếu cần kết thúc phiên tại OP.
4. Xử lý Back-Channel Logout Token nếu OP hỗ trợ; xác minh chữ ký, issuer, audience, events và sid/sub.
5. Kết thúc session cục bộ, xóa cookie/token storage theo chính sách.
6. Invalidate cache và ghi công việc cleanup bền vững nếu cần.
7. Đánh dấu trạng thái logout và audit kết quả.

Nếu revocation endpoint timeout, không báo đã thu hồi chắc chắn. Retry theo ngữ nghĩa RFC 7009 và policy giới hạn. Với JWT access token được xác minh ngoại tuyến, cần hiểu resource server có thể tiếp tục chấp nhận token đến khi hết hạn nếu không có introspection, denylist hoặc cơ chế trạng thái khác.

## 6. Runbook xử lý sự cố

Runbook sự cố phải bắt đầu bằng việc xác định phạm vi, tránh thao tác làm mất bằng chứng hoặc gây thêm tải.

### 6.1. Người dùng không đăng nhập được

Kiểm tra theo thứ tự:

- Thời điểm, provider, client, môi trường và flow.
- Transaction reference/correlation ID; không yêu cầu người dùng gửi code, token, cookie hoặc state.
- Redirect URI có đúng đăng ký và callback có đến không.
- State lookup, issuer response và PKCE outcome.
- Token endpoint status, latency và OAuth error.
- ID token signature, issuer, audience, nonce, expiry và JWKS state.
- Session store, cookie domain, Secure, HttpOnly, SameSite và clock skew.
- Thay đổi cấu hình/client version gần thời điểm lỗi.

Không khắc phục bằng cách bỏ qua state, PKCE, issuer hoặc audience. Nếu lỗi do cấu hình mới, rollback thay đổi đã xác định và kiểm thử lại.

### 6.2. Token endpoint timeout

- Xác định request có thể đã đến server hay không.
- Phân biệt authorization code exchange, refresh, token exchange và client credentials.
- Không retry mù thao tác one-time-use hoặc refresh token rotation.
- Dùng correlation ID và attempt number để tìm kết quả ở telemetry đã redacted.
- Áp dụng recovery theo provider; nếu không thể xác định an toàn, yêu cầu flow mới hoặc xác thực lại.
- Theo dõi timeout, 429, 5xx, Retry-After và circuit breaker.
- Giảm retry storm bằng backoff, jitter, deadline và concurrency limit.

### 6.3. Refresh token reuse tăng đột biến

- Xác định client version, session family reference và thời điểm rotation.
- Kiểm tra có nhiều request refresh đồng thời hay không.
- Kiểm tra token storage có lưu cặp token mới nguyên tử không.
- Kiểm tra timeout và retry có gửi token cũ sau khi server đã rotate không.
- Xác định provider đã thu hồi token family hay grant nào.
- Kết thúc phiên bị ảnh hưởng và yêu cầu xác thực lại theo policy.
- Kiểm tra dấu hiệu token theft trước khi kết luận chỉ là race condition.
- Khắc phục single-flight và recovery; không tắt reuse detection để làm giảm lỗi.

### 6.4. Phát hiện truy cập chéo tenant

- Tạm chặn đường truy cập bị ảnh hưởng nếu cần để ngăn rò rỉ tiếp diễn.
- Xác định tenant selector, principal, issuer, client và resource bị ảnh hưởng bằng log an toàn.
- Kiểm tra membership/policy, query predicate, cache key, object storage, search và background job.
- Xác định dữ liệu đã bị đọc, sửa hoặc export và phạm vi tenant liên quan.
- Thu hồi credential hoặc session nếu có dấu hiệu compromise.
- Giữ bằng chứng và thực hiện quy trình ứng phó sự cố dữ liệu của tổ chức.
- Thêm test regression cho đường dữ liệu và mọi service dùng chung tenant context.

### 6.5. JWKS hoặc signing key bất thường

- Xác minh issuer và JWKS URI theo cấu hình tin cậy.
- Kiểm tra metadata/key rotation notification và thời điểm thay đổi.
- Refresh JWKS có kiểm soát khi gặp kid chưa biết.
- Không tải key từ URL tùy ý trong token header.
- Không nới lỏng thuật toán hoặc bỏ qua chữ ký.
- Nếu key bị lộ, áp dụng quy trình khẩn cấp: loại bỏ trust key, thu hồi hoặc giới hạn token bị ảnh hưởng và đánh giá access token đã phát hành.

## 7. Kết nối bảng quyền với threat model và runbook

Ba tài liệu phải tham chiếu lẫn nhau. Nếu bảng quyền nói một hành động chỉ được phép khi có membership active, threat model phải có rủi ro membership bị giả mạo hoặc cache lỗi, còn runbook phải chỉ rõ nguồn membership và cách kiểm tra khi lỗi.

Dùng bảng traceability:

| Permission rule | Threat ID | Control | Runbook section | Test |
|---|---|---|---|---|
| User chỉ đọc Orders trong tenant có membership | T-02 | Membership + object authorization | API authorization | Đổi tenant selector, truy cập object tenant khác |
| Workload chỉ gọi Reports API | T-06 | Workload identity + audience + scope | Provider/workload setup | Token sai audience hoặc subject |
| Refresh token chỉ dùng một lần theo rotation | T-03 | Rotation + single-flight + reuse detection | Refresh token | Hai refresh đồng thời, timeout sau commit |
| Token không xuất hiện trong telemetry | T-04 | Redaction ở app/proxy/APM | Logging and monitoring | Scan log sau login/refresh |
| Support chỉ truy cập tenant đã duyệt | T-05 | Approval + expiry + audit | Support access | Hết hạn approval, đổi tenant |
| Workload chỉ gọi Reports API | T-06 | Workload identity + audience + scope | Provider/workload setup | Token sai audience hoặc subject |
| Client chỉ được cấp scope đã duyệt | T-07 | Least privilege + consent/policy review | Provider and client setup | Yêu cầu scope vượt policy |
| Authorization response phải thuộc issuer đã chọn | T-01 | RFC 9207 hoặc callback riêng | Login and callback | Issuer mismatch/missing issuer |

Mỗi threat quan trọng phải liên kết đến ít nhất một control, một runbook action và một test. Nếu không có test để chứng minh control hoạt động, ghi rõ khoảng trống thay vì đánh dấu hoàn tất.

## 8. Bộ kiểm thử chấp nhận

Tạo test plan bao gồm happy path, negative path, concurrency và recovery. Các test dưới đây là khung tối thiểu; bổ sung theo provider và loại client.

### 8.1. Authorization và authentication

- Authorization Code Flow hoàn tất với state và PKCE S256 đúng.
- State sai, hết hạn hoặc đã dùng bị từ chối.
- PKCE verifier sai bị từ chối.
- Redirect URI không khớp bị từ chối.
- Issuer response sai hoặc thiếu trong trường hợp bắt buộc bị từ chối.
- ID token sai chữ ký, issuer, audience, nonce hoặc expiry bị từ chối.
- ID token không được chấp nhận làm access token tại API.
- Client authentication sai không được đổi code hoặc refresh token.

### 8.2. Authorization và tenant isolation

- User chỉ đọc được tài nguyên thuộc tenant có membership.
- Đổi tenant trong URL/header không mở rộng quyền.
- Role admin ở tenant A không có hiệu lực ở tenant B.
- Scope thiếu hoặc audience sai bị từ chối.
- Workload chỉ gọi đúng API và resource được cấp.
- Object ID thuộc tenant khác không trả dữ liệu.
- Cache key, file URL, search, export và job không làm rò tenant.
- Support access hết hạn hoặc thiếu approval bị từ chối.

### 8.3. Token lifecycle

- Refresh token rotation lưu token mới nguyên tử.
- Refresh đồng thời được coalesce hoặc khóa đúng.
- Reuse token cũ được phát hiện và xử lý theo policy.
- Timeout sau refresh commit không gây retry mù.
- Revocation request có thể retry an toàn theo hợp đồng endpoint.
- Back-channel logout lặp được xử lý idempotent.
- Token hết hạn, bị thu hồi hoặc sai sender binding bị từ chối theo profile.
- JWKS rotation không làm verifier chấp nhận key ngoài issuer tin cậy.

### 8.4. Operations và telemetry

- Log/trace không chứa code, token, secret, verifier, cookie hoặc private key.
- Correlation ID nối được transaction mà không dùng state/token.
- Alert phát hiện login failure, token endpoint timeout, refresh reuse và tenant mismatch.
- Runbook chỉ rõ người sở hữu, điều kiện escalation và bước rollback.
- Circuit breaker/retry budget giới hạn tải khi provider lỗi.
- Audit ghi actor, subject, tenant, resource, action và kết quả theo chính sách dữ liệu.

## 9. Mẫu bàn giao cuối cùng

Sau khi hoàn thiện, bộ tài liệu cần có ba phần có thể được review độc lập nhưng liên kết bằng ID.

### A. Bảng quyền

- Danh sách principal và loại client/workload.
- Tenant scope cho từng role/permission.
- Resource và action cụ thể.
- Scope, audience và claim cần thiết.
- Điều kiện membership, step-up và ownership.
- Quy tắc deny-by-default và cross-tenant exception.
- Nguồn dữ liệu xác minh, owner và test.

### B. Threat model

- Sơ đồ thành phần, data flow và trust boundary.
- Tài sản, threat actor và abuse case.
- STRIDE/risk register có khả năng, tác động và owner.
- Control hiện có, control cần bổ sung và residual risk.
- Liên kết tới test chứng minh từng control.

### C. Runbook

- Provider profile và client registration.
- Login, callback, token validation và session.
- API authorization và tenant context.
- Refresh, rotation, sender constraint và recovery.
- Revocation, logout và notification.
- Xử lý login failure, timeout, reuse, tenant breach và key incident.
- Logging, dashboard, alert, escalation và rollback.

Không điền các thông tin chưa xác minh bằng giả định. Dùng trạng thái `verified`, `not_supported`, `not_applicable` hoặc `needs_confirmation` và ghi người chịu trách nhiệm làm rõ. Credential thực tế chỉ được tham chiếu qua secret reference an toàn.

## 10. Tiêu chí hoàn thành

Bài thực hành đạt yêu cầu khi:

1. Mỗi API có bảng quyền cho từng action quan trọng, gồm allow và deny.
2. Mọi role đều có phạm vi tenant rõ ràng; quyền cross-tenant có policy riêng.
3. Scope, audience, subject, actor và tenant claim được phân biệt đúng.
4. Có sơ đồ data flow và trust boundary từ client đến OP, API và data store.
5. Threat model có abuse case cho code interception, mix-up, token leakage, refresh reuse, cross-tenant access, key rotation và support abuse.
6. Mỗi rủi ro ưu tiên có control, owner, residual risk và test.
7. Runbook mô tả được cấu hình provider, login, token validation, authorization, refresh, logout/revocation và xử lý sự cố.
8. Các trạng thái timeout không xác định có cách recovery cụ thể; không retry mù code hoặc refresh token.
9. Telemetry không lưu credential và có đủ correlation để điều tra.
10. Test chứng minh được cả happy path, negative path, tenant isolation và concurrency.
11. Mọi giả định hoặc khả năng provider chưa xác minh được ghi rõ.
12. Reviewer có thể lần từ một permission rule đến threat, control, runbook và test tương ứng.

## 11. Cách thực hiện bài thực hành

Thực hiện theo trình tự sau:

1. **Đọc yêu cầu nghiệp vụ:** liệt kê user, client, workload, tenant, API, resource và action.
2. **Vẽ data flow:** đánh dấu endpoint, token, dữ liệu nhạy cảm và trust boundary.
3. **Lập bảng quyền:** điền principal, tenant, resource, action, scope, role, điều kiện và quyết định.
4. **Review deny cases:** thử principal thiếu membership, token sai audience, scope thiếu và object thuộc tenant khác.
5. **Lập threat model:** chọn threat actor, mô tả abuse case và chấm mức ưu tiên.
6. **Gắn control:** xác định kiểm soát kỹ thuật, vận hành và bằng chứng cần thu thập.
7. **Viết runbook:** ghi cấu hình, thao tác bình thường, lỗi, recovery, escalation và rollback.
8. **Tạo test plan:** biến từng permission rule và threat quan trọng thành test có kết quả mong đợi.
9. **Kiểm tra traceability:** bảo đảm mỗi rủi ro quan trọng nối tới control, runbook và test.
10. **Review và ký nhận:** ghi owner, ngày review, khoảng trống còn lại và quyết định chấp nhận rủi ro.

### Câu hỏi tự đánh giá

- Nếu một user có role admin ở tenant A gửi request đến tenant B, hệ thống dựa vào bằng chứng nào để cho phép hoặc từ chối?
- Nếu access token có chữ ký hợp lệ nhưng audience dành cho API khác, resource server phải làm gì?
- Khi service gọi API thay mặt người dùng, tài liệu có phân biệt subject và actor không?
- Nếu refresh token đã được rotation nhưng response bị mất, runbook có ngăn client gửi lại token cũ một cách mù quáng không?
- Nếu OP xoay vòng signing key, hệ thống lấy JWKS từ nguồn nào và xử lý kid chưa biết ra sao?
- Nếu Back-Channel Logout được gửi hai lần, RP có thể xử lý idempotent không?
- Nếu support operator truy cập tenant, audit có ghi cả operator, subject được đại diện, lý do và thời hạn không?
- Nếu log bị export cho bên thứ ba, credential và dữ liệu cá nhân nào đã được loại bỏ?
- Mỗi quyền được cấp có thể truy ngược đến scope, role, policy và test chứng minh hay không?
- Khi provider không hỗ trợ một extension cần thiết, tài liệu ghi rõ khoảng trống và phương án xử lý nào?

Một bộ bảng quyền, threat model và runbook có chất lượng phải cho phép người khác triển khai, kiểm thử và vận hành tích hợp mà không cần suy đoán ranh giới tin cậy hoặc quyền truy cập.
