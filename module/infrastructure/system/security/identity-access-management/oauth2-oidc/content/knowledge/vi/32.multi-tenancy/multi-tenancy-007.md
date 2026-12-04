# Không tin tenant từ URL hoặc header khi chưa xác minh

Trong hệ thống multi-tenant, một API thường phục vụ nhiều tổ chức trên cùng hạ tầng. Request có thể chứa tên tenant trong hostname, đường dẫn, query parameter hoặc header như X-Tenant-ID. Những giá trị này giúp định tuyến request đến đúng phạm vi dữ liệu, nhưng chúng do client hoặc lớp mạng gửi đến và có thể bị sửa đổi.

**Tenant được nêu trong request chỉ là tín hiệu lựa chọn ngữ cảnh; nó chưa chứng minh người gọi có quyền truy cập tenant đó.** Server phải xác định danh tính người dùng hoặc workload, xác minh quyền thành viên và quyền trên tài nguyên, rồi mới thiết lập tenant context đáng tin cậy. Nếu dùng trực tiếp URL hoặc header làm căn cứ truy vấn dữ liệu, kẻ tấn công có thể đổi tenant ID để đọc hoặc sửa dữ liệu của tổ chức khác.

Trong OAuth 2.0 và OpenID Connect, access token có thể mang thông tin về người dùng, client, scope và tenant. Tuy nhiên, chỉ những claim được xác minh theo issuer, audience, chữ ký và profile tin cậy mới có thể tham gia quyết định. Ngay cả claim tenant đã xác minh cũng cần được đối chiếu với membership và chính sách của resource server.

## 1. Tenant selector không phải bằng chứng ủy quyền

Một request có thể mang tenant theo nhiều cách:

- Hostname: acme.api.example.com.
- Path: /tenants/acme/orders/123.
- Query parameter: ?tenant_id=acme.
- Header tùy chỉnh: X-Tenant-ID: acme.
- Claim trong access token: tenant_id hoặc claim riêng của provider.
- Ngữ cảnh được xác định từ phiên đăng nhập hoặc membership đã lưu phía server.

Bốn cách đầu là dữ liệu do request mang đến. Chúng có thể hữu ích để chọn tenant mà người dùng muốn thao tác, nhưng client có thể tự thay đổi. Cách cuối có thể là nguồn dữ liệu server-side đáng tin cậy nếu được thiết lập sau xác thực và kiểm tra quyền. Claim trong token chỉ đáng tin sau khi token được xác minh đầy đủ và claim đó có ngữ nghĩa đã được thống nhất.

Ví dụ, người dùng thuộc tenant acme gửi GET /tenants/contoso/invoices hoặc header X-Tenant-ID: contoso. Server không được chuyển sang dữ liệu của contoso chỉ vì request nêu tên tenant đó. Server cần kiểm tra người dùng có membership phù hợp trong tenant contoso hay không, và có quyền đọc hóa đơn đang yêu cầu hay không. Nếu không, request phải bị từ chối.

### 1.1. Phân biệt ba câu hỏi

Một thiết kế an toàn cần trả lời riêng:

1. **Ai đang gọi?** Xác minh người dùng hoặc workload từ credential đã được xác thực.
2. **Request đang nhắm đến tenant nào?** Xác định tenant selector và kiểm tra nó thuộc danh sách tenant hợp lệ.
3. **Chủ thể có được phép làm việc trong tenant đó không?** Kiểm tra membership, role, scope, quyền trên tài nguyên và chính sách hiện tại.

Không được gộp ba câu hỏi thành một phép so sánh chuỗi. Xác thực thành công không tự động cấp quyền cho mọi tenant; biết tenant ID cũng không chứng minh membership.

## 2. Vì sao URL và header có thể bị giả mạo?

HTTP request được tạo từ phía client. Nếu API chấp nhận tenant ID trong header mà không kiểm tra, client có thể gửi bất kỳ giá trị nào:

    GET /api/orders HTTP/1.1
    Host: api.example.com
    Authorization: Bearer <access-token>
    X-Tenant-ID: victim-tenant

Nếu middleware lấy X-Tenant-ID rồi gắn trực tiếp vào database query, một người dùng bình thường có thể thử đổi header để truy cập dữ liệu của tenant khác. Đây là dạng tenant isolation failure, thường liên quan đến broken object-level authorization hoặc insecure direct object reference (IDOR).

URL cũng không đáng tin hơn header. Người dùng có thể thay tenant slug trong path, sửa query parameter hoặc truy cập một hostname khác. Việc hostname có vẻ thuộc domain doanh nghiệp không chứng minh request đã được định tuyến an toàn; Host header có thể bị giả mạo ở những cấu hình proxy hoặc virtual host sai.

### 2.1. Host header và reverse proxy

Một số ứng dụng xác định tenant từ hostname, ví dụ acme.example.com. Cách này có thể phù hợp nếu domain đã được đăng ký và ánh xạ tenant ở server. Tuy nhiên, cần xác minh:

- Host nhận được nằm trong danh sách domain đã đăng ký và xác minh quyền sở hữu.
- Reverse proxy hoặc load balancer chỉ chuyển tiếp host đã được kiểm tra.
- Header Forwarded, X-Forwarded-Host và các header tương tự chỉ được tin từ proxy được cấu hình tin cậy.
- Proxy loại bỏ hoặc ghi đè các header forwarding do client gửi từ Internet.
- Ứng dụng không dùng host tùy ý để tạo URL redirect, callback hoặc link reset password.
- Tenant mapping không chấp nhận domain chưa được xác minh hoặc domain đã bị gỡ khỏi tenant.

Nếu ứng dụng đứng sau proxy, giá trị host gốc có thể được truyền trong header. Chỉ tin header đó khi proxy nằm trong trust boundary và đã loại bỏ dữ liệu giả mạo. Không được cho client bên ngoài tự quyết định X-Forwarded-Host rồi dùng nó làm tenant identity.

### 2.2. Header tùy chỉnh

Header như X-Tenant-ID, X-Organization hoặc X-Workspace không có tính xác thực mật mã. HTTPS bảo vệ đường truyền, nhưng không ngăn chính client hợp lệ gửi một giá trị header khác. TLS chứng minh kết nối đến server và có thể xác thực client trong một số mô hình; nó không tự chứng minh tenant mà client khai báo là tenant được phép truy cập.

Nếu gateway thêm tenant header sau khi xác minh token, backend chỉ nên tin header đó khi backend xác thực được gateway hoặc kênh nội bộ. Gateway cần xóa header cùng tên do client gửi trước khi thêm giá trị đã xác minh. Nếu không, client có thể tạo header trùng lặp hoặc lợi dụng khác biệt cách parser chọn giá trị đầu/cuối.

## 3. Xác minh danh tính và tenant trong OAuth/OIDC

Access token là đầu vào cho quyết định truy cập API. Resource server phải xác minh token theo profile của issuer trước khi sử dụng bất kỳ claim nào.

Với JWT access token, các bước thường gồm:

1. Chọn issuer từ cấu hình tin cậy.
2. Xác minh chữ ký bằng khóa lấy từ JWKS tin cậy.
3. Kiểm tra thuật toán ký được cho phép.
4. Kiểm tra iss khớp issuer cấu hình.
5. Kiểm tra aud có chứa API/resource server hiện tại.
6. Kiểm tra exp, nbf và giới hạn thời gian.
7. Xác định đúng loại token và profile access token.
8. Đọc subject, client, scope và claim tenant theo hợp đồng đã thống nhất.

Với opaque access token, resource server có thể dùng introspection để xác minh trạng thái và thuộc tính token. Phản hồi introspection cũng phải đến từ endpoint tin cậy và được xác thực theo cấu hình. Không dùng dữ liệu introspection chưa xác minh để chọn tenant hoặc cấp quyền.

### 3.1. Claim tenant trong token

Một provider có thể phát hành claim như tenant_id, org_id hoặc tid. Tên claim không có ý nghĩa chuẩn chung cho mọi provider; cần biết chính xác issuer nào phát hành, claim đại diện cho điều gì và nó áp dụng ở phạm vi nào.

Trước khi tin claim tenant, resource server cần xác nhận:

- Token có chữ ký hợp lệ hoặc introspection response được xác thực.
- iss là issuer đã được cấu hình.
- aud dành cho API đang xử lý request.
- Token là access token phù hợp, không phải ID token được gửi nhầm.
- Claim tenant nằm trong profile hoặc hợp đồng phát hành của issuer.
- Claim không bị nhầm với tenant mặc định, tenant đăng nhập hoặc tenant quản trị.
- Chính sách cho phép subject/client truy cập tenant được nêu.

Không phải mọi token đều có claim tenant. Nếu claim vắng mặt, API phải dùng cơ chế membership hoặc tenant context đã được xác minh khác, hoặc từ chối nếu tenant là điều kiện bắt buộc. Không tự suy tenant từ email domain hoặc header để lấp chỗ trống.

### 3.2. ID token không phải căn cứ gọi API

OIDC ID token dành cho client để xác nhận kết quả xác thực. Audience của ID token thường là client ID, không phải API. API không được chấp nhận ID token thay access token chỉ vì nó có claim sub hoặc tenant_id.

Nếu ứng dụng cần gọi API, hãy gửi access token được cấp cho API đó. Resource server kiểm tra audience, scope và claim theo profile access token. Client có thể dùng ID token để thiết lập phiên đăng nhập cục bộ sau khi xác minh OIDC, nhưng tenant membership vẫn cần được đánh giá theo chính sách phù hợp.

## 4. Xây dựng tenant context đáng tin cậy

Tenant context là ngữ cảnh server-side được gắn với request sau khi hệ thống đã xác định tenant và kiểm tra quyền. Nó có thể chứa:

- Tenant ID nội bộ chuẩn hóa.
- Issuer và subject đã xác minh.
- Client ID hoặc workload identity.
- Membership hoặc principal role trong tenant.
- Scope và quyền đã được đánh giá.
- Correlation ID và thông tin audit cần thiết.

Không để controller, service hoặc repository tùy ý lấy tenant từ request header rồi ghi vào context. Nên có một điểm duy nhất chịu trách nhiệm resolve tenant và một chính sách rõ ràng để kiểm tra membership.

Luồng xử lý tổng quát:

    Nhận request
        |
        v
    Xác thực access token
        |
        v
    Lấy subject/client/claims đã xác minh
        |
        v
    Đọc tenant selector (host/path/header nếu có)
        |
        v
    Chuẩn hóa và resolve tenant từ registry tin cậy
        |
        v
    Kiểm tra subject/client có membership phù hợp?
        |
        +---- Không ---> Từ chối
        |
        v
    Tạo tenant context server-side
        |
        v
    Kiểm tra quyền trên resource và action
        |
        v
    Truy vấn dữ liệu có tenant scope

Tenant selector chỉ đề xuất phạm vi. Tenant registry và membership store là nguồn dữ liệu kiểm soát việc ánh xạ. Context chỉ được tạo sau khi xác minh và phải bất biến trong phần còn lại của request. Nếu có thao tác chuyển tenant, đó phải là một bước xác thực/ủy quyền rõ ràng, không phải thay đổi biến context giữa chừng.

### 4.1. Chọn tenant từ nhiều nguồn

Một ứng dụng có thể đồng thời nhận tenant từ hostname, path và token claim. Cần quy định nguồn nào là selector và nguồn nào là ràng buộc xác minh.

Ví dụ:

- Hostname xác định tenant được yêu cầu.
- Token claim giới hạn tenant mà token được phát hành cho.
- Membership store xác nhận subject hiện còn quyền trong tenant.
- Resource server kiểm tra scope/action trên đối tượng.

Nếu các nguồn mâu thuẫn, không tự chọn nguồn có quyền rộng hơn. Từ chối request và ghi nhận sự kiện an toàn để điều tra. Không dùng quy tắc “header ưu tiên hơn token” hoặc “URL ưu tiên hơn membership” nếu quy tắc đó cho phép client ghi đè ranh giới quyền.

### 4.2. Tenant switching

Người dùng có thể thuộc nhiều tenant. Chuyển từ tenant A sang tenant B là một quyết định truy cập mới. Ứng dụng có thể cho người dùng chọn tenant, nhưng server phải kiểm tra membership của subject tại tenant đích.

Nếu token hiện tại chỉ giới hạn ở tenant A, client không thể đổi header thành B để mở rộng quyền. Hệ thống cần một trong các cách được thiết kế rõ:

- Authorization server cấp token mới có tenant/audience/scope phù hợp sau khi kiểm tra membership.
- Backend kiểm tra membership và policy hiện tại cho tenant đích trước mỗi thao tác cần thiết.
- Dùng token exchange để phát hành token hẹp cho resource/tenant đích khi authorization server hỗ trợ và policy cho phép.

Token mới phải có audience phù hợp và quyền tối thiểu. Không phát hành token toàn tenant chỉ vì người dùng có thể truy cập một tenant bất kỳ.

## 5. Kiểm tra membership và quyền theo tenant

Membership trả lời người dùng hoặc workload có quan hệ với tenant hay không. Role và permission trả lời họ được làm gì trong tenant. Đây là hai bước khác nhau.

Ví dụ, một người có thể là admin trong tenant A, viewer trong tenant B và không có membership trong tenant C. Một claim role toàn cục như admin không nên tự động biến người đó thành admin của mọi tenant. Role cần có phạm vi, ví dụ role được gắn với tenant cụ thể và thời điểm hiệu lực.

Một quyết định có thể dựa trên bộ thuộc tính:

    (issuer, subject, client, tenant, resource, action, context)

Policy có thể kiểm tra:

- Subject đã xác thực có membership active trong tenant không?
- Client/workload có được phép gọi API này trong tenant đó không?
- Role trong tenant có cho phép action không?
- Scope trong access token có đủ không?
- Tài nguyên có thuộc tenant đã chọn không?
- Có điều kiện bổ sung như trạng thái tài khoản, môi trường hoặc mức xác thực không?

Không dùng một claim role không có tenant scope để cấp quyền xuyên tenant. Nếu quyền được cache, cache key và thời hạn phải bao gồm tenant và phiên bản policy/membership phù hợp.

## 6. Bảo vệ truy vấn dữ liệu và object-level authorization

Ngay cả khi middleware đã xác minh tenant, các tầng dữ liệu vẫn cần bảo vệ. Một lỗi phổ biến là truy vấn theo object ID mà không ràng buộc tenant:

    SELECT * FROM invoices WHERE id = :invoice_id;

Nếu ID đoán được hoặc bị lộ, người dùng có thể truy cập invoice thuộc tenant khác. Truy vấn cần gắn tenant đã được xác minh:

    SELECT * FROM invoices
    WHERE tenant_id = :trusted_tenant_id
      AND id = :invoice_id;

Giá trị trusted_tenant_id phải lấy từ tenant context server-side đã xác minh, không lấy trực tiếp từ query hoặc header. Với thao tác cập nhật hoặc xóa, điều kiện tenant phải nằm trong chính câu lệnh hoặc trong cơ chế kiểm soát dữ liệu tương đương; không chỉ kiểm tra ở một bước trước rồi truy vấn object theo ID riêng.

Các biện pháp bổ sung:

- Mọi bảng tenant-scoped có khóa tenant rõ ràng.
- Dùng composite key hoặc unique constraint theo tenant khi phù hợp.
- Áp dụng row-level security (RLS) ở database nếu nền tảng hỗ trợ.
- Kiểm tra quyền object-level cho từng action.
- Không cho phép client tự đặt tenant ID khi tạo dữ liệu; server gắn tenant từ context.
- Kiểm thử IDOR bằng cách thay object ID và tenant selector.
- Với file/object storage, tenant phải nằm trong authorization check, không chỉ trong tên thư mục.

RLS là lớp phòng vệ bổ sung, không thay thế xác thực và authorization ở ứng dụng. Nếu dùng session variable hoặc database context để RLS hoạt động, connection pool phải đặt lại context cho mỗi request và xóa nó trước khi connection được tái sử dụng.

## 7. Cô lập cache, file, job và message

Tenant isolation không chỉ nằm ở truy vấn database. Các hệ thống phụ trợ cũng có thể làm lộ dữ liệu nếu không gắn tenant context.

### 7.1. Cache

Cache key cần bao gồm tenant đã xác minh và các yếu tố ảnh hưởng đến quyền. Ví dụ:

    cache_key = tenant_id + resource_type + resource_id + policy_version

Nếu chỉ dùng invoice:123, dữ liệu được cache cho tenant A có thể được trả cho request của tenant B nếu ID trùng hoặc cache dùng chung. Cũng cần xem xét quyền theo subject nếu response phụ thuộc người dùng hoặc role.

### 7.2. Object storage và file

Không coi đường dẫn file do client gửi là bằng chứng tenant. Server phải xác minh object metadata, tenant owner và quyền truy cập trước khi tạo signed URL hoặc tải file. Bucket dùng chung cần namespace và policy riêng; bucket riêng từng tenant vẫn cần kiểm tra quyền trước khi truy cập.

### 7.3. Background job và message queue

Khi request tạo job bất đồng bộ, tenant context cần được truyền như dữ liệu đã xác minh và bảo vệ toàn vẹn. Worker không nên tin một trường tenant_id tùy ý trong message nếu producer không được xác thực hoặc message có thể bị sửa.

Message nên gắn tenant ID nội bộ, subject/client, correlation ID và thông tin policy cần thiết. Worker phải xác minh nguồn message, kiểm tra tenant còn active và áp dụng quyền trước khi đọc hoặc ghi dữ liệu. Không dựa vào tenant context của request trước đó trong worker dùng chung.

### 7.4. Search index, analytics và export

Search index và data warehouse thường gom dữ liệu từ nhiều tenant. Mỗi document/row cần có tenant boundary rõ ràng; truy vấn và export phải lọc theo tenant context đã xác minh. Báo cáo quản trị toàn hệ thống cần một quyền cross-tenant riêng, audit và phê duyệt phù hợp.

## 8. Quyền quản trị xuyên tenant

Một số nhân viên vận hành hoặc support cần truy cập nhiều tenant. Đây là quyền đặc biệt, không nên được suy ra từ một header hoặc role thông thường.

Thiết kế nên:

- Dùng role hoặc permission riêng cho hoạt động cross-tenant.
- Yêu cầu lý do truy cập và ghi audit.
- Giới hạn thời gian hoặc phiên truy cập hỗ trợ.
- Có thể yêu cầu step-up authentication hoặc phê duyệt khi truy cập dữ liệu nhạy cảm.
- Hiển thị rõ tenant đang được hỗ trợ để tránh thao tác nhầm.
- Tách quyền quản trị nền tảng khỏi quyền quản trị tenant.
- Theo dõi hành động đọc, sửa, export và impersonation.

Nếu support impersonation, hệ thống phải ghi nhận cả actor là nhân viên hỗ trợ và subject là người dùng được đại diện. Không ghi đè danh tính nhân viên bằng subject giả lập; audit cần giữ cả hai vai trò.

## 9. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng X-Tenant-ID trực tiếp trong truy vấn | Client đổi header để truy cập tenant khác | Resolve tenant và kiểm tra membership server-side |
| Tin tenant slug trong URL | IDOR hoặc truy cập chéo tenant | So sánh tenant với context đã xác minh |
| Tin Host/X-Forwarded-Host tùy ý | Host spoofing, tenant routing sai | Allowlist domain và chỉ tin proxy đã xác thực |
| Coi tenant_id claim là đủ quyền | Token cũ hoặc claim không đúng ngữ nghĩa vẫn cấp quyền | Xác minh token, membership và policy hiện tại |
| Dùng ID token cho API | Nhầm audience và mục đích token | Chỉ chấp nhận access token dành cho API |
| Role toàn cục được áp dụng mọi tenant | Quyền admin lan sang tenant khác | Gắn role với tenant cụ thể |
| Cache key thiếu tenant | Dữ liệu tenant A xuất hiện ở tenant B | Phân vùng cache theo tenant và quyền |
| Background job tin message field | Message giả mạo hoặc tenant context bị trộn | Xác thực producer và xác minh tenant ở worker |
| Query theo object ID đơn lẻ | IDOR xuyên tenant | Luôn ràng buộc tenant trong truy vấn |
| Tin header từ client qua proxy | Header spoofing hoặc duplicate header | Proxy xóa và ghi đè header; backend xác thực proxy |
| Tenant context có thể đổi giữa request | Một phần request đọc/ghi sai tenant | Context bất biến, tenant switching là flow riêng |

## 10. Ví dụ xử lý request an toàn

Giả sử người dùng có access token dành cho Orders API. Token được xác minh và cho biết subject là user-482, issuer là https://identity.example. Request chọn tenant acme trong path:

    GET /tenants/acme/orders/123

Một quy trình an toàn:

1. API xác minh chữ ký hoặc introspection của access token.
2. API kiểm tra issuer, audience, thời hạn, loại token và scope orders:read.
3. API đọc tenant selector acme từ path.
4. Tenant registry ánh xạ slug acme sang tenant ID nội bộ.
5. Membership service xác nhận (issuer, subject) có membership active trong tenant đó.
6. Authorization policy kiểm tra người dùng có quyền đọc order 123 trong tenant.
7. Query database dùng cả trusted tenant ID và order ID.
8. API ghi audit với tenant, subject, client, action và kết quả.

Nếu người dùng thay URL thành /tenants/contoso/orders/123, bước membership phải thất bại nếu họ không có quyền trong tenant contoso. API không được tiếp tục chỉ vì access token vẫn hợp lệ cho Orders API.

Pseudocode:

    handleRequest(request):
        principal = verifyAccessToken(request.authorization)
        tenantSelector = parseTenantSelector(request)
        tenant = tenantRegistry.resolve(tenantSelector)

        if tenant is missing:
            reject(404_or_policy_error)

        membership = membershipStore.findActive(
            issuer = principal.issuer,
            subject = principal.subject,
            tenantId = tenant.id
        )

        if membership is missing:
            reject(403)

        tenantContext = immutableContext(
            tenantId = tenant.id,
            principal = principal,
            membership = membership
        )

        authorize(
            tenantContext,
            resource = request.resource,
            action = request.action
        )

        return executeWithTenantScope(tenantContext)

Đây là pseudocode mô tả luồng. Triển khai thực tế cần xử lý lỗi, timeout, cache membership, transaction và audit theo kiến trúc hệ thống.

## 11. Tenant claim và token dành cho nhiều tenant

Có nhiều mô hình token:

- Token gắn với một tenant cụ thể.
- Token chứa danh sách tenant mà principal được phép truy cập.
- Token không chứa tenant; API tra membership từ nguồn server-side.
- Token dành cho workload, tenant được quyết định theo policy và resource.

Token gắn một tenant thường dễ kiểm tra và giảm nguy cơ nhầm phạm vi. Token nhiều tenant có thể giảm số lần cấp token nhưng cần quản lý danh sách và quyền chính xác; token không nên mang một danh sách quá rộng hoặc lỗi thời. Token không có claim tenant đòi hỏi API tra membership, nhưng có thể phù hợp khi membership thay đổi thường xuyên.

Dù chọn mô hình nào, token không thay thế kiểm tra object-level authorization. Một token tenant-specific không có nghĩa người dùng được truy cập mọi object trong tenant. API vẫn cần kiểm tra scope, role, ownership và policy của tài nguyên.

### 11.1. Token exchange khi chuyển tenant hoặc service

Token exchange có thể dùng để đổi token đầu vào thành token mới với audience/resource và scope hẹp hơn. Nếu người dùng có quyền trong tenant B, authorization server có thể phát hành token mới sau khi kiểm tra subject, actor, membership và policy.

Không cho client gửi tenant B trong tham số exchange rồi cấp token mà không kiểm tra membership. Token exchange là điểm thực thi chính sách, không phải cơ chế nâng quyền tự động. Token đích nên có tenant/resource rõ ràng, thời hạn ngắn và chỉ chứa scope cần thiết.

## 12. Kiểm thử tenant isolation

Kiểm thử phải chủ động thay tenant selector và object ID để xác nhận ranh giới không bị phá vỡ:

- Người dùng thuộc tenant A đổi header sang tenant B; API phải từ chối.
- Người dùng thuộc tenant A thay tenant slug trong path; API phải từ chối nếu không có membership B.
- Gửi nhiều header tenant hoặc header trùng lặp; proxy và backend phải xử lý theo quy tắc xác định, không chọn giá trị do client kiểm soát ngoài ý muốn.
- Giả mạo Host hoặc X-Forwarded-Host; tenant resolution phải từ chối domain chưa đăng ký.
- Gửi token đúng chữ ký nhưng sai audience; API phải từ chối.
- Gửi ID token thay access token; API phải từ chối.
- Token có claim tenant A nhưng request chọn tenant B; API phải từ chối hoặc yêu cầu flow chuyển tenant hợp lệ.
- Membership bị thu hồi; cache phải cập nhật trong giới hạn chính sách.
- Thử đọc object ID thuộc tenant khác; query phải không trả dữ liệu.
- Tạo cache entry ở tenant A rồi yêu cầu cùng resource ID ở tenant B; không được trả dữ liệu A.
- Worker nhận message có tenant ID bị sửa; phải xác minh nguồn và từ chối.
- Dùng connection pool với RLS; kiểm tra tenant context không rò giữa hai request liên tiếp.
- Thử quyền support cross-tenant; chỉ principal có permission riêng và audit đầy đủ mới truy cập được.
- Kiểm tra export, search, analytics và signed URL có tenant scope chính xác.

Có thể xây test matrix với hai tenant A/B, hai principal có membership khác nhau và object ID có thể trùng. Kiểm thử cả read, create, update, delete, list, export và background processing. Một test chỉ kiểm tra endpoint đơn lẻ không đủ chứng minh toàn bộ đường dữ liệu được cô lập.

## 13. Quan sát và phản ứng khi phát hiện tenant mismatch

Log và telemetry cần giúp phát hiện request cố truy cập tenant ngoài phạm vi nhưng không làm lộ dữ liệu nhạy cảm.

Nên ghi:

- Tenant selector đã nhận và tenant ID nội bộ sau resolve, theo chính sách bảo vệ dữ liệu.
- Issuer, subject hoặc mã tương quan đã được bảo vệ.
- Client/workload identity.
- Kết quả membership và authorization.
- Resource/action bị từ chối.
- Nguồn tenant selector như host, path hoặc header.
- Correlation ID, thời điểm và kết quả xử lý.

Không ghi access token, refresh token, ID token hoặc dữ liệu cá nhân không cần thiết. Không phản hồi quá chi tiết để kẻ tấn công dò tenant tồn tại hay không; mã lỗi cần cân bằng giữa bảo mật và khả năng vận hành.

Các tín hiệu cần theo dõi:

- Một principal liên tục thử nhiều tenant ID.
- Hostname hoặc forwarding header không nằm trong allowlist.
- Token tenant claim không khớp tenant selector.
- Tỷ lệ 403/404 bất thường theo client hoặc địa chỉ nguồn.
- Cache hoặc query trả về tenant ID không khớp context.
- Background job chạy với tenant không tồn tại hoặc không còn active.

Khi phát hiện lỗi tenant isolation, cần chặn đường truy cập, giữ lại audit cần thiết, xác định dữ liệu và tenant bị ảnh hưởng, thu hồi credential nếu có dấu hiệu compromise và kiểm tra các tầng cache, export, search, file storage cùng job queue. Không chỉ sửa middleware rồi giả định dữ liệu đã được bảo vệ ở mọi nơi.

## 14. Nguyên tắc cần nhớ

- URL, query, hostname và header do request mang đến là tenant selector; chúng không tự chứng minh quyền truy cập.
- Xác thực principal, resolve tenant và kiểm tra membership/permission là các bước riêng.
- Chỉ dùng claim tenant sau khi xác minh token theo issuer, audience, chữ ký và profile tin cậy.
- ID token không thay access token khi gọi API.
- Tenant context phải được tạo phía server sau xác minh và không thể bị client thay đổi giữa request.
- Kiểm tra tenant trong mọi truy vấn dữ liệu, cache, file, search, export và background job.
- Role phải có phạm vi tenant; quyền cross-tenant cần permission riêng và audit.
- Proxy phải xóa/ghi đè header do client gửi; chỉ tin forwarding metadata từ proxy tin cậy.
- Tenant switching cần kiểm tra membership hoặc token mới theo policy; đổi header không phải chuyển quyền.
- Kiểm thử bằng cách thay tenant ID và object ID, đồng thời giám sát mismatch trong production.

Một hệ thống multi-tenant an toàn phải chứng minh được tenant context đến từ nguồn đã xác minh, principal có quyền trong tenant đó và mọi thao tác dữ liệu đều giữ nguyên ranh giới tenant.

