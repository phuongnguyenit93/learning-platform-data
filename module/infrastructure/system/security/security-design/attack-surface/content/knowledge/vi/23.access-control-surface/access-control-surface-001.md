# Unauthenticated route

Unauthenticated route là route HTTP/API có thể được gọi mà không cần chứng minh danh tính bằng session, access token, client certificate hoặc cơ chế xác thực tương đương. Một số route cần được công khai có chủ đích, chẳng hạn trang đăng nhập, tài liệu public, nội dung catalog, health check được giới hạn hoặc webhook có cơ chế xác minh chữ ký riêng. Rủi ro xuất hiện khi một route có thể truy cập ẩn danh ngoài ý muốn, hoặc khi route được thiết kế public nhưng trả dữ liệu hay thực hiện hành động vượt quá mục đích đã phê duyệt.

Trong bề mặt tấn công của ứng dụng, route là điểm giao tiếp có thể được gọi từ browser, mobile app, service khác, webhook provider, bot hoặc Internet. Mỗi route cần được phân loại theo host, path, HTTP method, version, authentication requirement, authorization policy, dữ liệu trả về và tác động của hành động. Chỉ nhìn vào URL hoặc việc giao diện không hiển thị một liên kết không đủ để kết luận route được bảo vệ.

Một route không yêu cầu đăng nhập vẫn cần chính sách truy cập rõ ràng. Hệ thống phải xác định ai được gọi, gọi bằng cách nào, dữ liệu nào được công khai, request rate nào được chấp nhận và hành động nào bị cấm. Có thể xem caller chưa xác thực là một principal ẩn danh với quyền tối thiểu, thay vì xem họ là người dùng nội bộ hoặc mặc định đáng tin cậy.

Bài học này hướng dẫn cách nhận diện route public và route vô tình bị bỏ qua authentication; kiểm kê route ở gateway, reverse proxy và application; phân biệt authentication với authorization; thiết kế default-deny và allowlist route public; xử lý object-level access, tenant isolation, cache, CORS, CSRF và abuse; đồng thời kiểm thử bằng request không có credential trong phạm vi được phê duyệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa route public có chủ đích và route bị lộ do thiếu authentication.
- Lập inventory route theo host, path, method, middleware, dữ liệu và owner.
- Theo dõi request qua CDN, gateway, reverse proxy và application router.
- Phân biệt authentication, authorization và kiểm tra quyền trên từng object.
- Thiết kế allowlist public route cùng default-deny cho route còn lại.
- Nhận diện rủi ro do middleware order, route precedence và path normalization.
- Giới hạn dữ liệu và hành động mà anonymous caller có thể truy cập.
- Bảo vệ health check, metrics, webhook, file endpoint và API documentation.
- Áp dụng rate limit, input validation, cache policy, CORS và CSRF control đúng ngữ cảnh.
- Kiểm thử route bằng request không có, sai, hết hạn hoặc không đủ quyền.
- Theo dõi sự kiện truy cập ẩn danh và xử lý route exposure.

## 1. Route và bề mặt truy cập

Route là quy tắc ánh xạ một request tới handler hoặc chức năng cụ thể. Route thường được xác định bởi host, path, method và đôi khi bởi header, content type, version hoặc protocol.

Ví dụ:

- GET /public/catalog: đọc danh mục công khai.
- POST /auth/login: gửi thông tin đăng nhập.
- GET /api/profile: đọc hồ sơ người dùng đã đăng nhập.
- DELETE /api/accounts/{id}: xóa tài khoản theo quyền được cấp.
- GET /internal/metrics: đọc metrics nội bộ.
- POST /webhooks/payment: nhận sự kiện từ nhà cung cấp thanh toán.

Các ví dụ này chỉ minh họa loại route. Mỗi ứng dụng phải quyết định route nào public và route nào yêu cầu identity, scope hoặc policy riêng.

### 1.1. Request path qua các lớp

Một request có thể đi qua nhiều thành phần trước khi đến handler:

~~~mermaid
flowchart LR
    C[Anonymous or authenticated client] --> E[CDN / WAF]
    E --> G[API gateway / ingress]
    G --> R[Reverse proxy]
    R --> M[Application middleware]
    M --> T[Route matching]
    T --> A[Authentication]
    A --> Z[Authorization and policy]
    Z --> H[Route handler]
    H --> D[Data and downstream services]
    L[Logs and monitoring] <-->|Events| G
    L <-->|Events| M
    L <-->|Events| H
~~~

Một lớp có thể thực hiện authentication, lớp khác thực hiện authorization. Một gateway có thể chặn anonymous request nhưng backend vẫn cần bảo vệ nếu có đường truy cập trực tiếp. Ngược lại, gateway có thể cho request đi qua để phục vụ route public, trong khi application phải đảm bảo các route private vẫn được bảo vệ.

### 1.2. Public không có nghĩa là không có kiểm soát

Route public có thể không cần đăng nhập nhưng vẫn cần:

- Giới hạn chức năng và dữ liệu.
- Validate input và output.
- Rate limit và chống resource exhaustion.
- Kiểm soát cache và nội dung phản hồi.
- Chữ ký hoặc shared-secret verification cho webhook.
- Kiểm soát CORS nếu browser client cần cross-origin access.
- Logging, monitoring và alert.
- Quy tắc abuse handling và availability.

Không nên suy luận rằng một route an toàn chỉ vì dữ liệu trả về được gọi là public. Thông tin cấu trúc hệ thống, metadata, object identifier, stack trace hoặc trạng thái nội bộ có thể bị lộ qua response tưởng như vô hại.

## 2. Phân loại route theo yêu cầu xác thực

Mỗi route cần có trạng thái truy cập được phê duyệt. Một mô hình phân loại tham chiếu:

| Loại route | Yêu cầu identity | Ví dụ | Kiểm soát chính |
|---|---|---|---|
| Public read | Không bắt buộc | Catalog, public article | Dữ liệu allowlist, rate limit, cache |
| Public action | Không có user session; có thể cần proof riêng | Login, password reset request | Anti-abuse, validation, token/challenge |
| Authenticated user | User identity | Profile, order history | Authentication và object-level authorization |
| Privileged/admin | Role hoặc permission cao | Admin console, user management | MFA, strong authorization, audit |
| Service-to-service | Workload identity | Internal API | mTLS/OIDC, audience, scope |
| Webhook | Provider identity/signature | Payment event | Signature, timestamp, replay protection |
| Operational/internal | Network + identity control | Metrics, diagnostics | Private network và explicit authorization |

### 2.1. Route public có chủ đích

Route public phải được khai báo trong inventory và có owner. Tài liệu thiết kế nên ghi:

- Mục đích nghiệp vụ.
- Host/path/method được hỗ trợ.
- Dữ liệu được phép trả về.
- Request body và query parameter được chấp nhận.
- Có tác dụng phụ hay không.
- Rate limit và quota.
- Cache policy.
- Cơ chế chống abuse.
- Owner, approver và ngày review.
- Các route tương tự phải yêu cầu authentication.

### 2.2. Route vô tình bị public

Các nguyên nhân thường gặp:

- Route mới được thêm nhưng không gắn authentication middleware.
- Middleware chỉ áp dụng cho một prefix, còn route nằm ngoài prefix đó.
- Router được mount trước middleware bảo vệ.
- Một method khác như POST, PUT hoặc DELETE không có policy tương ứng.
- Gateway rewrite path khiến request không đi qua policy mong muốn.
- Route alias, legacy version hoặc debug endpoint bị bỏ sót.
- Framework cho phép handler kế thừa cấu hình public từ parent router.
- Một cấu hình exception rộng hơn dự kiến.
- Backend có thể truy cập trực tiếp bỏ qua gateway.
- Route được đổi path nhưng policy cũ không được cập nhật.

### 2.3. Anonymous principal

Có thể mô hình hóa caller không có credential thành principal anonymous. Principal này nên có quyền rõ ràng và tối thiểu, ví dụ chỉ đọc một tập dữ liệu public hoặc gửi một request vào hàng đợi được giới hạn.

Không gán anonymous caller vào role user, member hoặc internal. Không để logic authorization diễn giải việc thiếu identity như một trường hợp được phép. Khi policy cần identity nhưng request không có identity hợp lệ, kết quả phải là từ chối.

## 3. Authentication và authorization

Authentication trả lời câu hỏi “caller là ai?”. Authorization trả lời “caller này được phép làm gì trên tài nguyên nào?”. Hai bước liên quan nhưng không thay thế nhau.

### 3.1. Authentication

Một route yêu cầu authentication có thể chấp nhận:

- Session cookie được xác minh.
- Access token hợp lệ với issuer, audience, expiry và signature đúng.
- Client certificate hoặc workload identity.
- Cơ chế identity được tổ chức phê duyệt.

Kiểm tra token chỉ dựa trên việc header tồn tại là không đủ. Token sai chữ ký, hết hạn, sai audience, sai issuer hoặc bị revoke cần bị từ chối.

### 3.2. Authorization

Sau khi xác thực, cần kiểm tra quyền theo hành động và tài nguyên:

- Role hoặc permission.
- Tenant/organization membership.
- Ownership hoặc delegated access.
- Scope và resource relationship.
- Trạng thái nghiệp vụ.
- Policy theo môi trường hoặc mức nhạy cảm.

Một người dùng đã đăng nhập không tự động có quyền đọc mọi object. Route GET /api/orders/{id} phải kiểm tra người gọi có quyền với đúng order được yêu cầu.

### 3.3. Không dùng authentication làm thay authorization

Nếu route chỉ kiểm tra token hợp lệ rồi trả object theo ID trong URL, có thể xảy ra Broken Object Level Authorization (BOLA/IDOR). Tương tự, route admin có thể bị truy cập bởi user đã đăng nhập nhưng không có role admin.

Mỗi handler cần kiểm tra quyền trên object cụ thể hoặc gọi một policy layer có ngữ cảnh đầy đủ. Không dựa vào việc ID khó đoán để thay thế authorization.

## 4. Route inventory và access matrix

Inventory là cơ sở để rà soát route public, route yêu cầu identity và các ngoại lệ. Cần tổng hợp từ source code, API specification, gateway config và runtime observation.

### 4.1. Trường inventory

| Nhóm | Trường cần ghi |
|---|---|
| Identity | Route ID, service, owner, version |
| Matching | Host, path pattern, HTTP method, protocol |
| Entry point | CDN, gateway, ingress, proxy, direct backend |
| Middleware | Middleware chain, order, exception |
| Authentication | Required/optional/none, identity type |
| Authorization | Role, scope, tenant, object policy |
| Data | Request/response classification, fields |
| Side effect | Read, write, delete, external call |
| Abuse control | Rate, quota, payload limit, timeout |
| Cache | Cache key, TTL, private/public, vary |
| Browser controls | CORS, CSRF, cookie behavior |
| Observability | Audit event, metrics, alert |
| Lifecycle | Created, reviewed, deprecated, last tested |

Không ghi access token, session cookie hoặc secret vào inventory. Chỉ ghi loại identity, secret reference và policy identifier.

### 4.2. Access matrix

Ma trận tham chiếu:

| Route | Anonymous | Authenticated user | Admin | Service identity |
|---|---:|---:|---:|---:|
| GET /public/catalog | Allow | Allow | Allow | Allow |
| POST /auth/login | Limited | Limited | Limited | Deny |
| GET /api/profile | Deny | Own profile | Policy-based | Deny |
| GET /api/orders/{id} | Deny | Own/authorized order | Policy-based | Service policy |
| DELETE /admin/users/{id} | Deny | Deny | Explicit permission | Deny |
| GET /internal/metrics | Deny | Deny | Restricted | Monitoring identity |
| POST /webhooks/payment | Signature required | Not applicable | Not applicable | Provider proof |

Allow, Deny và Limited cần được chuyển thành policy kiểm tra được trong code hoặc gateway. Đặc biệt, webhook không phải route anonymous theo nghĩa tin bất kỳ request nào; nó xác thực nguồn sự kiện bằng chữ ký hoặc cơ chế proof riêng.

### 4.3. Route inventory phải bao gồm method

Một path có thể có nhiều method với quyền khác nhau. Ví dụ GET /api/documents/{id} có thể yêu cầu user ownership, trong khi DELETE yêu cầu quyền cao hơn. Không ghi một dòng duy nhất cho path rồi xem mọi method có cùng policy.

Rà soát cả HEAD, OPTIONS, PATCH, PUT, DELETE và method mở rộng nếu framework hỗ trợ. Xác minh framework xử lý method không được khai báo như thế nào.

## 5. Default-deny và public route allowlist

Thiết kế an toàn bắt đầu từ việc mọi route cần authentication trừ các ngoại lệ public được khai báo tường minh. Cách triển khai cụ thể phụ thuộc framework, nhưng nguyên tắc là policy rõ, hẹp và dễ kiểm tra.

### 5.1. Default-deny

- Route mới mặc định yêu cầu identity.
- Nếu policy không tìm thấy, từ chối.
- Không dùng wildcard public cho cả prefix nếu chỉ một số endpoint cần public.
- Không cho route con tự kế thừa trạng thái public ngoài dự kiến.
- Tách policy cho từng HTTP method.
- Tách user, admin và service identity.
- Yêu cầu review khi route được chuyển từ private sang public.

### 5.2. Public allowlist

Một allowlist nên nêu rõ route ID, host, path, method và lý do public. Không chỉ đánh dấu một prefix như /api/* là public vì điều đó có thể vô tình mở các handler được thêm sau này.

Ví dụ policy tham chiếu:

~~~yaml
routes:
  - id: public-catalog-read
    host: api.example.test
    path: /public/catalog
    methods:
      - GET
    access: anonymous
    data_classification: public
    rate_limit: catalog_read_policy
    cache: public_catalog_policy
    owner: commerce-api
    review_required: true

  - id: user-profile-read
    host: api.example.test
    path: /api/profile
    methods:
      - GET
    access: authenticated
    authorization: self_profile
    data_classification: personal
    cache: private_no_store
    owner: identity-api
~~~

Đây là metadata tham chiếu, không phải schema chung cho mọi gateway hoặc framework. Cần chuyển policy sang cấu hình thực tế và kiểm thử kết quả.

### 5.3. Phân tách router

Có thể tách router public và private để dễ đọc:

~~~text
registerPublicRoute("GET", "/public/catalog", catalogHandler)

registerProtectedGroup("/api", [
    authenticateRequest,
    requireAuthenticatedPrincipal,
    apiRouter
])

registerProtectedGroup("/admin", [
    authenticateRequest,
    requireAdminPermission,
    adminRouter
])
~~~

Ví dụ chỉ mô tả ý tưởng. Cần xác minh framework thực thi middleware theo thứ tự nào và router có thể bị truy cập qua mount point khác hay không. Không đặt một route nhạy cảm trong public router rồi trông chờ handler tự nhớ kiểm tra.

## 6. Middleware order và route matching

Middleware là các bước xử lý request trước hoặc sau handler. Lỗi thứ tự có thể làm authentication hoặc authorization không được chạy.

### 6.1. Thứ tự xử lý tham chiếu

Một pipeline thường cần:

1. Chuẩn hóa request theo quy tắc nhất quán.
2. Xác minh host, protocol và trusted proxy metadata.
3. Áp dụng request size và connection limits.
4. Ghi correlation ID và security context không nhạy cảm.
5. Match route và method.
6. Xác thực identity nếu route yêu cầu.
7. Kiểm tra authorization và tenant/object policy.
8. Validate input và business invariant.
9. Thực thi handler.
10. Áp response header, cache policy và audit.

Thứ tự cụ thể thay đổi theo framework. Điều quan trọng là không để handler nhạy cảm chạy trước authentication/authorization, và không tin header identity do client tự gửi.

### 6.2. Route shadowing

Route cụ thể và route wildcard có thể cạnh tranh:

- /api/users/me
- /api/users/{id}
- /api/{resource}/{id}
- /{*path}

Nếu route wildcard được đăng ký trước hoặc match rộng hơn dự kiến, request có thể đến handler có policy khác. Review route precedence và test path tương tự nhau.

### 6.3. Prefix và mount point

Nếu middleware chỉ bảo vệ /api/private/*, một alias như /private/api/*, /v1/* hoặc route được mount trực tiếp có thể bỏ qua policy. Duy trì một nơi định nghĩa route access và kiểm tra tất cả mount point.

## 7. Path normalization và proxy mismatch

Gateway, reverse proxy và application framework có thể diễn giải path khác nhau. Sự không nhất quán có thể tạo đường đi vòng qua authentication.

Các dạng cần kiểm tra:

- Dấu slash kép hoặc slash cuối.
- Percent-encoding và ký tự được encode nhiều lần.
- Dấu chấm và segment ..
- Backslash trong môi trường có cách xử lý khác nhau.
- Case sensitivity.
- Unicode normalization.
- Path parameter hoặc matrix parameter.
- Header override hoặc rewrite.
- Duplicate header và conflicting host.
- URL rewrite giữa gateway và backend.

Không tự viết một quy tắc normalization khác nhau ở từng lớp. Chọn canonical form, áp dụng nhất quán và từ chối request mơ hồ. Test cả đường đi qua gateway và đường truy cập backend nếu backend có thể bị tiếp cận.

### 7.1. Method override

Một số framework hoặc proxy hỗ trợ method override qua header hoặc form field. Nếu gateway kiểm tra GET nhưng application chuyển request thành DELETE, policy có thể bị bypass. Tắt method override nếu không cần hoặc bảo đảm mọi lớp kiểm tra cùng method hiệu lực.

### 7.2. Header trust

Không tin header như X-User, X-Role, X-Forwarded-For hoặc X-Original-URL từ client Internet. Chỉ chấp nhận header do proxy tin cậy ghi đè, xóa giá trị do client gửi và giới hạn nguồn có thể kết nối trực tiếp tới backend.

## 8. Các route thường cần public và rủi ro đi kèm

### 8.1. Login và account recovery

Login và password reset thường phải cho phép request chưa xác thực, nhưng cần:

- Rate limit theo IP, account identifier và device/risk signal phù hợp.
- Response không tiết lộ account có tồn tại hay không.
- Challenge hoặc anti-automation khi cần.
- Token reset ngẫu nhiên, một lần, có expiry.
- Không log password, reset token hoặc OTP.
- Giới hạn resend và verify attempts.
- Không cho phép redirect tới URL tùy ý sau login.
- Kiểm soát session fixation và cookie flags.

### 8.2. Public content và catalog

Chỉ trả field được phê duyệt. Tránh serialize toàn bộ database object rồi dựa vào client ẩn field. Không để endpoint public trả internal ID mapping, email, trạng thái moderation, supplier data hoặc metadata vận hành không cần thiết.

### 8.3. Health check

Tách liveness và readiness. Liveness thường chỉ trả trạng thái process; readiness có thể phản ánh dependency cần thiết cho việc nhận traffic. Không công khai connection string, hostname nội bộ, version chi tiết, dependency topology hoặc secret trong health response.

Endpoint kiểm tra sâu nên giới hạn mạng hoặc identity. Không để public health route trở thành công cụ dò service nội bộ.

### 8.4. Metrics và diagnostics

Metrics, profiling, debug, trace dump và admin diagnostics thường không phải public route. Chúng có thể tiết lộ hostname, path, tenant ID, query pattern, feature flag, exception hoặc thông tin hệ thống. Đặt trong private network và yêu cầu monitoring identity hoặc quyền vận hành.

### 8.5. Webhook

Webhook có thể nhận request không có user session nhưng phải xác minh provider:

- Kiểm tra signature trên raw request body theo hướng dẫn provider.
- Xác minh timestamp và giới hạn clock skew.
- Dùng event ID hoặc idempotency để chống replay.
- Giới hạn payload size và content type.
- Xử lý event bất đồng bộ sau khi xác minh.
- Không tin IP allowlist là biện pháp duy nhất nếu provider dùng dải IP thay đổi.
- Không thực thi side effect trước khi signature verification hoàn tất.

## 9. Object-level authorization và dữ liệu

Một route có authentication vẫn có thể lộ dữ liệu nếu quyền không được kiểm tra trên object. Với route public, cần tránh cho anonymous caller chọn object nội bộ bằng ID, slug hoặc query parameter.

### 9.1. BOLA/IDOR

Ví dụ rủi ro:

GET /api/invoices/10042 trả invoice theo ID mà không kiểm tra owner hoặc tenant. Attacker có thể thay ID để đọc invoice khác.

Biện pháp:

- Lấy tenant/user context từ identity đã xác minh.
- Query object trong phạm vi caller được phép truy cập.
- Kiểm tra quyền ở server, không dựa vào UI.
- Dùng policy service nhất quán cho read/write/delete.
- Tránh phân biệt response quá chi tiết khi object không tồn tại hoặc không thuộc quyền.
- Audit access vào object nhạy cảm.

ID ngẫu nhiên làm giảm khả năng đoán nhưng không thay authorization.

### 9.2. Public object access

Nếu cần chia sẻ public một object, dùng cơ chế share token riêng có entropy cao, scope cụ thể, expiry và khả năng revoke. Token cần được bảo vệ khỏi referer, log và analytics. Public link không nên mở toàn bộ collection hoặc các object liên quan.

### 9.3. Tenant isolation

Không lấy tenant ID từ request body rồi tin tưởng. Derive tenant context từ principal đã xác minh hoặc validate membership. Với public route, không để caller tự chọn tenant nội bộ trừ khi use case được thiết kế công khai và dữ liệu được giới hạn.

## 10. Input validation và side effect

Route public thường nhận input từ nguồn không tin cậy. Validation phải thực hiện ở server và gắn với business rules.

Kiểm soát:

- Schema validation cho path, query, header và body.
- Giới hạn độ dài, số phần tử, kích thước file và nesting depth.
- Parse kiểu dữ liệu rõ ràng, từ chối giá trị mơ hồ.
- Parameterized query và safe serialization.
- Kiểm tra URL/destination để tránh SSRF.
- Giới hạn file type và nội dung thực tế.
- Chống path traversal khi truy cập file.
- Kiểm tra redirect target.
- Timeout và giới hạn concurrency.
- Idempotency cho thao tác có thể retry.
- Không để anonymous request kích hoạt tác vụ tốn kém không giới hạn.

Không xem input validation là thay thế authentication. Một request hợp lệ về schema vẫn có thể không được phép thực hiện.

## 11. Abuse control và resource limits

Public route có thể bị gọi tự động với số lượng lớn. Rate limit cần dựa trên loại route và tài nguyên bị tiêu thụ.

### 11.1. Các lớp giới hạn

- Request per IP/network prefix khi phù hợp.
- Request per account hoặc identifier đã chuẩn hóa.
- Token bucket hoặc leaky bucket theo endpoint.
- Concurrent request limit.
- Payload size và upload quota.
- Pagination maximum và query complexity.
- Timeout và downstream budget.
- Queue depth và background job quota.
- Login/reset attempt limit.
- CAPTCHA/challenge theo risk signal khi phù hợp.

Rate limit chỉ theo IP có thể gây ảnh hưởng user dùng chung NAT hoặc bị bypass qua nhiều IP. Kết hợp nhiều tín hiệu nhưng tránh thu thập fingerprint vượt nhu cầu và chính sách.

### 11.2. GraphQL và query endpoint

Nếu public route nhận query có độ phức tạp tùy ý, giới hạn depth, breadth, resolver cost, alias count, batch size và timeout. Không để anonymous caller truy vấn toàn bộ graph hoặc kích hoạt N+1 query gây cạn tài nguyên.

### 11.3. File và media endpoint

Giới hạn file size, decompression ratio, image dimensions, page count và processing time. Đặt file parsing trong worker cô lập. Không trả file từ path do client tùy ý điều khiển.

## 12. CORS, CSRF và cookie

CORS là chính sách browser quyết định JavaScript từ origin nào có thể đọc response cross-origin. CORS không phải authentication và không chặn mọi client như curl, script server-side hoặc attacker tự gửi HTTP request.

### 12.1. CORS

- Chỉ allowlist origin thực sự cần.
- Tránh wildcard origin khi dùng credential.
- Không phản chiếu origin tùy ý từ request.
- Giới hạn methods và headers.
- Kiểm tra preflight OPTIONS.
- Không đưa sensitive data vào public response chỉ vì CORS đang chặn browser khác.
- Đảm bảo gateway và application thống nhất CORS policy.

### 12.2. CSRF

CSRF thường liên quan tới browser tự gửi credential như cookie tới một site khác. Với route thay đổi trạng thái dùng cookie session, áp dụng CSRF token hoặc cơ chế phù hợp, SameSite cookie và kiểm tra Origin/Referer theo policy.

Route public không dùng cookie auth vẫn có thể bị abuse, nhưng CSRF không phải biện pháp thay thế rate limit hoặc authorization. Với bearer token chỉ được JavaScript chủ động gắn vào header, threat model khác cookie tự động gửi.

### 12.3. Cookie

Cookie session cần flags phù hợp như Secure, HttpOnly và SameSite theo luồng ứng dụng. Không đặt session cookie trên domain quá rộng nếu không cần. Route public không nên vô tình tạo hoặc thay đổi session state theo cách mở đường cho session fixation.

## 13. Cache và response behavior

Cache có thể lưu response public hoặc private. Một route được đánh dấu public sai có thể khiến dữ liệu cá nhân bị cache và trả cho caller khác.

Cần xác định:

- Response có phụ thuộc identity/cookie không?
- Cache key có bao gồm query/header cần thiết không?
- Có dùng shared CDN cache không?
- TTL và stale behavior là gì?
- Có Vary đúng không?
- Có thể cache error hoặc redirect nhạy cảm không?
- Có purge khi dữ liệu thay đổi không?
- Response có chứa token hoặc personal data không?

Với dữ liệu user-specific, thường dùng Cache-Control private hoặc no-store tùy yêu cầu. Không dựa vào URL giống nhau để cache response có authorization khác nhau. Public cache chỉ nên áp dụng khi response thực sự giống nhau giữa anonymous callers theo policy.

## 14. Route exposure qua gateway và backend

API gateway, ingress hoặc reverse proxy thường thực hiện TLS termination, routing, rate limit, authentication hoặc rewrite. Cần biết lớp nào là policy enforcement point và lớp nào chỉ chuyển tiếp.

### 14.1. Gateway policy

- Route public được khai báo rõ theo host/path/method.
- Route private yêu cầu identity trước khi forward.
- Không có wildcard public ngoài mục đích.
- Rewrite path không làm đổi access classification.
- Kiểm tra direct backend access bị chặn hoặc backend tự bảo vệ.
- Header identity do gateway thêm phải được ghi đè từ nguồn tin cậy.
- Admin/config endpoint của gateway không public.
- Policy change có review và audit.

### 14.2. Direct backend access

Nếu service có thể truy cập qua internal load balancer, pod IP, service mesh hoặc alternate hostname, cần xác minh authentication ở backend. Không giả định traffic nội bộ luôn đáng tin.

### 14.3. Version và legacy route

API version cũ có thể giữ policy yếu hơn. Khi thêm /v2, không được để /v1 vẫn public ngoài ý muốn. Inventory phải ghi cả alias, deprecated path và route tương thích ngược.

## 15. Ví dụ triển khai route public và private

Một service có public catalog và private order API. Cách tổ chức tham chiếu:

~~~javascript
// Public route: response chỉ chứa field được duyệt.
app.get("/public/catalog", publicRateLimit, validateCatalogQuery, catalogHandler);

// Protected group: authentication chạy trước router riêng.
app.use("/api", authenticateRequest, requireUserPrincipal, apiRouter);

// Object-level policy nằm trong handler/service layer.
async function getOrder(req, res) {
  const order = await orderService.findVisibleToPrincipal(
    req.auth.principalId,
    req.params.orderId
  );

  if (!order) {
    return res.sendStatus(404);
  }

  return res.json(toPublicOrderView(order));
}
~~~

Đoạn code là ví dụ cấu trúc, không phải drop-in implementation. Cần kiểm tra framework, route mount order, error handling, async behavior và cách authenticateRequest tạo principal. Handler phải fail closed nếu principal không tồn tại hoặc không hợp lệ.

### 15.1. Một số điều cần review

- Public handler có trả object đầy đủ từ ORM không?
- Private router có alias nào mount ngoài /api không?
- Middleware có được đăng ký trước tất cả protected routes không?
- Error handler có làm lộ stack trace hoặc token không?
- Object query có giới hạn theo principal/tenant không?
- Rate limit được áp dụng trước xử lý tốn kém không?
- Backend có endpoint trực tiếp bỏ qua gateway không?

## 16. Logging, audit và monitoring

Log route access giúp phát hiện route mới bị public, brute force, enumeration và abuse. Logging cần tránh ghi credential hoặc payload nhạy cảm.

Ghi nhận phù hợp:

- Route ID, host, method và normalized path.
- Access classification và policy decision.
- Anonymous/authenticated/service principal type.
- Status code và latency.
- Rate limit decision.
- Request size và response size.
- Source network metadata đã được policy cho phép.
- Correlation ID và gateway/backend trace.
- Authorization denial reason ở mức không tiết lộ dữ liệu.
- Route/config change và actor thực hiện.

Không log Authorization header, cookie, password, reset token, webhook secret hoặc raw body nhạy cảm.

### 16.1. Tín hiệu cần cảnh báo

| Tín hiệu | Ý nghĩa cần điều tra |
|---|---|
| Anonymous request tới route private | Có thể thiếu hoặc bypass authentication |
| Route mới nhận traffic Internet | Route exposure hoặc rollout ngoài dự kiến |
| Tăng 401/403 bất thường | Brute force, scan hoặc client misconfiguration |
| Nhiều ID liên tiếp bị truy vấn | Enumeration hoặc BOLA probing |
| Anonymous POST/DELETE thành công | Public write route cần xác minh |
| Request qua path variant | Normalization hoặc route matching mismatch |
| Direct backend request | Bypass gateway hoặc network segmentation gap |
| Metrics/admin route có traffic public | Operational endpoint exposure |
| Cache hit trả response có dữ liệu user | Cache isolation failure |
| OPTIONS/CORS policy thay đổi | Browser access policy drift |

### 16.2. Metrics

Theo dõi request count theo route ID, method, access class, status class và decision. Tránh dùng raw user ID, token hoặc path parameter có cardinality lớn làm metric label. Dùng log/trace có kiểm soát để điều tra chi tiết.

## 17. Kiểm thử route không xác thực

Kiểm thử cần bắt đầu từ route inventory và expected access matrix. Chỉ dùng môi trường, tài khoản, dữ liệu và endpoint nằm trong scope được phê duyệt.

### 17.1. Anonymous request

Với mỗi route được phân loại protected, gửi request không có cookie, Authorization header hoặc client certificate. Xác minh request bị từ chối trước khi handler thực hiện side effect.

Với route public, xác minh response chỉ chứa dữ liệu được allowlist và hành vi không vượt purpose.

### 17.2. Credential state matrix

Kiểm tra từng route protected với:

- Không có credential.
- Credential sai định dạng.
- Token có chữ ký không hợp lệ.
- Token hết hạn.
- Token sai issuer hoặc audience.
- Token bị revoke.
- Session hết hạn.
- Identity hợp lệ nhưng thiếu scope.
- User hợp lệ nhưng không thuộc tenant/object.
- Service identity sai audience hoặc certificate.

Kết quả phải phù hợp policy. Không phải mọi trường hợp đều trả cùng status code, nhưng không được xử lý như principal có quyền.

### 17.3. Method và path matrix

- Thử GET/HEAD/OPTIONS/POST/PUT/PATCH/DELETE theo scope.
- Kiểm tra trailing slash, duplicate slash và encoded path.
- Kiểm tra alias và version cũ.
- Kiểm tra case/Unicode normalization khi framework có hỗ trợ.
- Kiểm tra method override nếu được bật.
- Kiểm tra wildcard route và route precedence.
- So sánh request đi qua gateway với đường truy cập backend được phép trong test.

Không fuzz production hoặc gửi payload gây tải lớn nếu chưa được phê duyệt.

### 17.4. Object và tenant tests

Dùng hai user và hai tenant test. Xác minh user A không thể đọc, sửa hoặc xóa object của user/tenant B bằng cách đổi ID, slug hoặc query parameter. Kiểm tra cả GET và các method thay đổi trạng thái.

### 17.5. Browser controls

- Kiểm tra CORS origin allowlist.
- Kiểm tra preflight OPTIONS.
- Kiểm tra CSRF cho cookie-authenticated state change.
- Kiểm tra SameSite/Secure/HttpOnly cookie.
- Kiểm tra cache không chia sẻ response private.
- Kiểm tra redirect và Location header.

### 17.6. Public route abuse

Dùng traffic test có giới hạn để xác minh rate limit, quota, timeout, body size, pagination và query complexity. Kiểm tra login/reset/webhook không tiết lộ account, chấp nhận replay hoặc tạo side effect lặp.

### 17.7. Điều kiện dừng

Dừng kiểm thử nếu request tạo giao dịch, xóa/sửa dữ liệu thật, gửi thông báo thật, khóa tài khoản người dùng, làm cạn tài nguyên hoặc chạm endpoint ngoài scope. Dừng ngay khi phát hiện dữ liệu nhạy cảm của người dùng thật. Ghi route ID, method, test identity, thời điểm, request correlation ID và kết quả; không lưu credential hoặc payload nhạy cảm. Báo đầu mối theo Rules of Engagement.

## 18. Ứng phó khi phát hiện route bị public ngoài ý muốn

Khi route nhạy cảm có thể truy cập ẩn danh, ưu tiên ngăn truy cập và xác định phạm vi dữ liệu/hành động đã bị lộ.

Quy trình tham chiếu:

1. Xác định host, path, method, route ID và các alias.
2. Thêm deny rule hoặc yêu cầu authentication ở policy enforcement point phù hợp.
3. Bảo vệ backend direct access và kiểm tra gateway rewrite.
4. Giữ access log, gateway log, trace và deployment/config history.
5. Xác định thời điểm route được public và traffic anonymous liên quan.
6. Xác định dữ liệu được trả về và side effect đã thực hiện.
7. Tìm object/tenant/user bị ảnh hưởng.
8. Revoke credential hoặc session nếu có nguy cơ lộ.
9. Purge shared cache nếu response nhạy cảm đã bị cache.
10. Sửa middleware, route mapping và access matrix.
11. Re-test anonymous và authenticated behavior.
12. Cập nhật inventory, alert và review quy trình thay đổi route.

Không chỉ đổi URL hoặc ẩn liên kết trên UI. Attacker có thể gọi route trực tiếp. Không xóa log hoặc cache evidence trước khi đánh giá incident.

## 19. Mẫu access control route inventory

YAML dưới đây minh họa hai route trong một service. Đây là metadata tham chiếu, cần điều chỉnh theo schema policy thực tế.

~~~yaml
route_inventory:
  service: catalog-api
  default_access: deny
  routes:
    - id: public-catalog
      host: api.example.test
      path: /public/catalog
      methods:
        - GET
      authentication: none
      authorization: anonymous_read_allowlist
      response_fields:
        - item_name
        - public_description
        - public_price
      rate_limit: public_catalog_policy
      cache: shared_public_short_ttl
      owner: commerce-team
      review_required: true

    - id: customer-order
      host: api.example.test
      path: /api/orders/{order_id}
      methods:
        - GET
      authentication: required
      authorization: tenant_and_object_owner
      data_classification: confidential
      cache: private_no_store
      audit: access_decision
      owner: order-service-team
      review_required: true
~~~

Các trường như default_access, response_fields, tenant_and_object_owner và shared_public_short_ttl là tên policy minh họa, không phải cấu hình thực thi phổ quát. Cần ánh xạ sang framework, gateway, authorization service và cache provider đang dùng.

## 20. Sai lầm thường gặp

**Cho rằng route không có link trên UI thì không ai truy cập được.** Route vẫn có thể được gọi trực tiếp. Inventory và kiểm thử phải bao gồm endpoint không được điều hướng tới.

**Đánh dấu cả prefix là public.** Route nhạy cảm mới có thể được thêm vào cùng prefix. Dùng allowlist theo route và method.

**Chỉ kiểm tra GET.** POST, PUT, PATCH, DELETE, HEAD hoặc OPTIONS có thể có policy khác. Kiểm thử method matrix.

**Coi authenticated là authorized.** User đăng nhập vẫn có thể truy cập object hoặc chức năng không thuộc quyền. Kiểm tra object và tenant.

**Dùng CORS như authentication.** CORS không ngăn client ngoài browser gọi API. Bảo vệ bằng authentication, authorization và abuse control.

**Để backend tin header identity từ client.** Header có thể bị giả mạo. Chỉ tin proxy đã xác thực và ghi đè header từ client.

**Không kiểm tra middleware order.** Route có thể chạy trước authentication. Review router registration và test anonymous request.

**Chỉ bảo vệ gateway.** Backend có thể bị gọi trực tiếp qua internal network hoặc alternate hostname. Enforce policy ở backend và giới hạn network path.

**Public health/metrics endpoint quá chi tiết.** Response có thể tiết lộ cấu trúc và trạng thái nội bộ. Tách liveness/readiness và giới hạn diagnostics.

**Cache response private như public.** CDN có thể trả dữ liệu user cho caller khác. Thiết kế cache key và cache directive theo identity.

**Webhook không xác minh chữ ký.** Bất kỳ client nào cũng có thể giả event. Verify signature, timestamp và replay protection trước side effect.

**Chỉ pin ID khó đoán.** ID khó đoán không thay object authorization. Kiểm tra quyền trên từng object.

**Không rà soát alias và legacy route.** Route cũ có thể còn public sau khi route mới được bảo vệ. Duy trì inventory theo host/path/method/version.

**Log toàn bộ request.** Token, cookie và dữ liệu cá nhân có thể bị ghi vào log. Ghi metadata cần thiết và redact payload.

## 21. Quy trình rà soát unauthenticated route

Một vòng rà soát có thể thực hiện theo trình tự:

1. Thu thập route từ application router, API specification, gateway, ingress và runtime observation.
2. Chuẩn hóa inventory theo host, path, method, version và owner.
3. Phân loại route public, authenticated, privileged, service-to-service, webhook và operational.
4. Ghi mục đích public, dữ liệu, side effect, rate limit và cache policy.
5. Kiểm tra default-deny, public allowlist, middleware order và route precedence.
6. Đối chiếu path rewrite, normalization, method override và direct backend access.
7. Kiểm tra authentication, authorization, object-level policy và tenant isolation.
8. Rà soát CORS, CSRF, cookie, cache, webhook signature và input validation.
9. Kiểm thử anonymous, invalid/expired credential, method/path variant và abuse control trong scope.
10. Kiểm tra logs, alerts, metrics và response behavior.
11. Khắc phục route exposure, purge cache nếu cần và đánh giá dữ liệu/side effect bị ảnh hưởng.
12. Ghi evidence, owner, mức ưu tiên và thời hạn khắc phục.
13. Cập nhật inventory khi route, method, gateway policy hoặc middleware thay đổi.

Mỗi route cần có classification, owner, authentication requirement, authorization rule, dữ liệu, side effect và bằng chứng test. Khi inventory được liên kết với gateway config, application route và runtime logs, tổ chức có thể phát hiện route bị mở ngoài dự kiến trước khi nó trở thành đường truy cập vào dữ liệu hoặc chức năng nhạy cảm.

## Kết luận

Unauthenticated route có thể là một phần hợp lệ của ứng dụng, nhưng phải được công khai có chủ đích, giới hạn theo host/path/method và chỉ phục vụ dữ liệu hoặc hành động đã được phê duyệt. Rủi ro thường xuất hiện khi route thiếu middleware, policy áp dụng sai prefix, gateway và backend diễn giải request khác nhau, hoặc authentication bị nhầm với authorization. Phòng vệ cần inventory đầy đủ, default-deny, public allowlist hẹp, kiểm tra object/tenant, giới hạn abuse, bảo vệ cache và browser flow, đồng thời kiểm thử trực tiếp bằng request anonymous. Khi route classification được quản lý như một phần của access control surface, tổ chức có thể nhận diện và giảm các điểm vào không xác thực trước khi chúng bị lạm dụng.
