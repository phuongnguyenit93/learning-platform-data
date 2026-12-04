# Ràng buộc tenant trong token với tài nguyên yêu cầu

Trong một ứng dụng SaaS nhiều tenant, cùng một API có thể phục vụ nhiều tổ chức, khách hàng hoặc workspace. Người dùng của Tenant A và Tenant B có thể gọi cùng endpoint, nhưng mỗi người chỉ được truy cập dữ liệu và thao tác trong phạm vi được cấp. Vì vậy, khi nhận access token, Resource Server (RS) phải xác định token đại diện cho ai, token đang mang ngữ cảnh tenant nào và tài nguyên đích thuộc tenant nào.

Claim tenant trong token là một phần của ngữ cảnh do Authorization Server (AS) hoặc Identity Provider (IdP) phát hành. Nó có thể biểu diễn tenant đăng nhập, tenant đang hoạt động, tổ chức của subject hoặc một phạm vi khác theo profile của nhà cung cấp. Claim này không tự chứng minh người dùng có quyền trên mọi tài nguyên của tenant đó. RS vẫn phải xác minh token, xác định tenant thực của tài nguyên từ nguồn dữ liệu đáng tin cậy, kiểm tra membership/role/policy và ràng buộc các ngữ cảnh với nhau.

Rủi ro điển hình là confused deputy hoặc insecure direct object reference (IDOR): người dùng có token hợp lệ của Tenant A nhưng thay `tenant_id`, URL, header hoặc resource identifier để yêu cầu dữ liệu Tenant B. Nếu API chỉ xác minh chữ ký token mà không ràng buộc tenant của resource với quyền của principal, dữ liệu có thể bị truy cập chéo tenant dù token hoàn toàn hợp lệ về mật mã.

Bài học thuộc phạm vi OAuth 2.0/OpenID Connect (OIDC) tổng quát cho web, SPA, native app, API, gateway và workload. Không phụ thuộc Java, Spring hoặc Spring Security.

## 1. Các khái niệm tenant cần phân biệt

“Tenant” thường là ranh giới tổ chức hoặc khách hàng trong một hệ thống dùng chung. Tuy nhiên, các hệ thống có thể có nhiều loại tenant và nhiều cách biểu diễn. Trước khi thiết kế token hoặc authorization policy, cần thống nhất ý nghĩa của từng định danh.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Home tenant | Tenant nơi danh tính người dùng được quản lý hoặc đăng nhập ban đầu. | Nhân viên thuộc công ty Alpha đăng nhập bằng IdP của Alpha. |
| Resource tenant | Tenant sở hữu tài nguyên mà request đang truy cập. | Hóa đơn được lưu dưới tenant Beta. |
| Active tenant/context tenant | Tenant mà người dùng chọn làm ngữ cảnh làm việc hiện tại, nếu sản phẩm hỗ trợ chuyển tenant. | Người dùng có membership ở Alpha và Beta, đang làm việc trong Beta. |
| Tenant membership | Quan hệ giữa principal và tenant, kèm trạng thái và quyền. | Người dùng là analyst của Beta nhưng chỉ là viewer ở Alpha. |
| Client/application tenant | Tenant hoặc tổ chức sở hữu/đăng ký client application. | Ứng dụng tích hợp do đối tác Gamma vận hành. |
| Workload/service tenant | Tenant mà service principal hoặc workload được gán quyền hoạt động. | Job xử lý hóa đơn chỉ được cấp quyền cho tenant Delta. |
| Platform/operator context | Quyền quản trị toàn nền tảng, có thể vượt ranh giới tenant thông thường. | Nhân viên vận hành xử lý sự cố theo quy trình break-glass. |

Các khái niệm này không nhất thiết được biểu diễn bằng các claim khác nhau trong mọi issuer. Một claim tên `tenant_id`, `tid`, `org_id` hoặc `organization` chỉ có ý nghĩa khi profile của issuer xác định rõ semantics. Không suy ra home tenant, active tenant và resource tenant là một giá trị chỉ vì token có một claim tenant.

### 1.1. Tenant claim không phải membership database

Token có thể chứa tenant identifier và role/scope tại thời điểm phát hành. Tuy nhiên, membership có thể bị thay đổi sau khi token được cấp: người dùng bị xóa khỏi tenant, bị khóa, hạ role hoặc mất quyền trên một dự án cụ thể.

Với hệ thống cần thu hồi quyền nhanh, RS phải kiểm tra trạng thái membership/policy từ nguồn có thẩm quyền hoặc dùng token lifetime, introspection, revocation/event và cache policy phù hợp. Không nên giả định claim tenant và role trong một JWT luôn phản ánh trạng thái hiện tại trong suốt thời hạn token.

### 1.2. Tenant identifier không phải bí mật

Tenant ID thường là định danh, không phải credential. Che giấu tenant ID không thay thế authorization. Attacker có thể đoán, lấy từ URL, log, tài liệu hoặc response khác. Hệ thống phải an toàn ngay cả khi người dùng biết tenant ID của khách hàng khác.

## 2. Token mang ngữ cảnh tenant như thế nào?

OAuth 2.0 không bắt buộc một tên claim tenant thống nhất cho mọi access token. Issuer, profile triển khai hoặc hợp đồng giữa AS và RS quyết định claim nào được dùng và ý nghĩa của nó. Ví dụ minh họa dưới đây dùng `tenant_id`; trong hệ thống thực tế, cần theo đúng metadata và tài liệu của issuer.

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "user-1842",
  "aud": "billing-api",
  "exp": 1796400000,
  "scope": "invoices.read invoices.export",
  "tenant_id": "tenant-alpha"
}
~~~

Token trên có thể cho biết issuer xác nhận subject `user-1842` trong một ngữ cảnh tenant Alpha và token hướng đến `billing-api`. Nó chưa đủ để kết luận subject được đọc mọi hóa đơn của Alpha. RS vẫn phải kiểm tra membership, role, quyền trên invoice cụ thể, trạng thái tài nguyên và policy nghiệp vụ.

### 2.1. Claim tenant phải đến từ nguồn tin cậy

RS chỉ được sử dụng claim tenant sau khi xác minh token:

- Xác minh chữ ký hoặc introspection theo token profile đã cấu hình.
- Kiểm tra `iss` đúng issuer được tin cậy.
- Kiểm tra `aud` chứa định danh chính xác của API.
- Kiểm tra `exp`, `nbf` và các điều kiện thời gian.
- Kiểm tra token type/profile và thuật toán ký được cho phép.
- Kiểm tra scope/claim cần thiết theo hợp đồng của API.
- Xác định semantics claim tenant theo issuer/profile cụ thể.

Không decode JWT rồi sử dụng `tenant_id` trước khi xác minh chữ ký. Không chấp nhận claim tenant do browser gửi trong request body/header như thể đó là claim đã được issuer xác nhận.

### 2.2. Claim có thể không phải lúc nào cũng tồn tại

Một số token không mang tenant claim vì:

- Client được cấp token cho API dùng chung và tenant context được xác định qua resource.
- Token đại diện workload/platform principal thay vì user thuộc một tenant.
- Issuer quản lý membership ngoài token.
- Token có nhiều tenant membership hoặc nhiều organization context.
- API sử dụng opaque token và lấy tenant context qua introspection.

Không có claim tenant không có nghĩa request được phép truy cập mọi tenant. RS phải có cách xác định principal và tenant context từ nguồn tin cậy; nếu thiếu thông tin bắt buộc để quyết định, từ chối request hoặc yêu cầu luồng cấp quyền phù hợp.

## 3. Tenant trong token phải khớp tenant của tài nguyên

Khi xử lý request, API cần xác định tenant của tài nguyên đích. Tenant này phải lấy từ dữ liệu hoặc quan hệ tài nguyên có thẩm quyền, không chỉ từ giá trị client tự gửi.

Ví dụ endpoint:

~~~http
GET /tenants/tenant-alpha/invoices/inv-9001 HTTP/1.1
Host: api.example.com
Authorization: Bearer ACCESS_TOKEN
Accept: application/json
~~~

Request chứa `tenant-alpha` trong path. RS không được mặc nhiên tin path này. Nó cần tải invoice `inv-9001` từ kho dữ liệu, xác định invoice thực sự thuộc tenant nào, rồi kiểm tra:

1. Token hợp lệ và dành cho billing API.
2. Principal có membership/role phù hợp trong tenant sở hữu invoice.
3. Tenant context được token/authorization policy cho phép truy cập.
4. Invoice thuộc đúng tenant được request nhắm tới.
5. Scope và quyền nghiệp vụ cho phép hành động đọc invoice.

Nếu invoice thực tế thuộc `tenant-beta`, API phải từ chối request dù path và claim token cùng ghi `tenant-alpha`. Resource ownership phải được xác định từ nguồn dữ liệu đáng tin cậy.

### 3.1. Quy tắc ràng buộc cơ bản

Với thao tác trong một tenant:

`token tenant context` phải được policy cho phép truy cập `resource tenant`.

Trong trường hợp đơn giản, policy có thể yêu cầu:

`token.tenant_id == resource.tenant_id`

Nhưng phép so sánh bằng không phải quy tắc phổ quát. Một user có thể có membership ở nhiều tenant; một platform operator có thể có quyền hỗ trợ chéo tenant; một workload có thể được cấp quyền trên tập tenant cụ thể. Những trường hợp này phải được biểu diễn bằng policy và quan hệ rõ ràng, không dùng ngoại lệ ngầm.

### 3.2. Tenant từ URL/header/body chỉ là đầu vào định tuyến

Các giá trị như:

- `/tenants/{tenantId}/...`
- `X-Tenant-ID`
- `tenantId` trong JSON body
- query parameter `organization`

có thể giúp ứng dụng chọn ngữ cảnh hoặc định tuyến truy vấn. Chúng không phải bằng chứng authorization. Server cần xác minh giá trị đó có được principal truy cập và có khớp tenant sở hữu tài nguyên hay không.

Không lấy tenant từ header do client tự gửi rồi dùng nó làm điều kiện duy nhất để lọc dữ liệu. Nếu gateway ghi đè header bằng giá trị đã xác minh, service vẫn phải chỉ tin header đó trong một trust boundary được xác định, có xác thực giữa gateway và service và không cho client gửi trực tiếp header giả.

## 4. Quy trình authorization tại Resource Server

Một request nhiều tenant nên được xử lý theo chuỗi kiểm tra có thứ tự:

~~~mermaid
flowchart TD
    A[Nhận API request] --> B[Xác minh access token]
    B -->|Không hợp lệ| X[401 Unauthorized]
    B -->|Hợp lệ| C[Xác định principal và client]
    C --> D[Đọc resource từ nguồn dữ liệu tin cậy]
    D --> E[Xác định resource tenant]
    E --> F[Đọc tenant context và membership policy]
    F --> G{Principal được phép trong tenant?}
    G -->|Không| Y[403 hoặc 404 theo policy]
    G -->|Có| H{Quyền cho action/resource đủ?}
    H -->|Không| Y
    H -->|Có| I[Thực thi thao tác có tenant scope]
    I --> J[Audit tenant, principal và resource]
~~~

### 4.1. Xác minh token trước khi dùng claim

Không dùng `sub`, tenant claim, role hoặc scope trước khi token được xác minh. Với JWT, kiểm tra chữ ký bằng khóa của issuer tin cậy và allowlist thuật toán. Với opaque token, dùng introspection theo cấu hình và xác minh phản hồi từ AS. Sau đó mới tạo principal nội bộ cho request.

### 4.2. Xác định resource tenant từ dữ liệu

Đối với invoice, project, document hoặc customer record, hãy lấy tenant ownership từ record đã truy vấn theo khóa đáng tin cậy. Nếu tenant ID nằm trong path, có thể dùng nó để giới hạn truy vấn ban đầu, nhưng cần kiểm tra record thực sự thuộc tenant đó.

Một truy vấn an toàn có thể ràng buộc tenant ngay trong câu truy vấn:

~~~sql
SELECT id, tenant_id, status, total
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :authorized_tenant_id;
~~~

`:authorized_tenant_id` phải là tenant context đã được server xác minh theo policy. Không thay bằng giá trị body/header chưa kiểm tra. Khi truy vấn không trả kết quả, API có thể trả 404 để tránh tiết lộ sự tồn tại của tài nguyên tenant khác, tùy chính sách sản phẩm.

### 4.3. Kiểm tra membership và quyền

Membership có thể gồm:

- Trạng thái active/suspended/removed.
- Role trong tenant.
- Nhóm hoặc project membership.
- Quyền theo tài nguyên.
- Điều kiện theo thời gian, thiết bị hoặc mức xác thực.

Scope trong access token thường biểu diễn quyền API đã được cấp cho client; nó không thay thế membership và authorization trên từng đối tượng. `invoices.read` có thể cho phép gọi loại API đọc invoice, nhưng user vẫn chỉ được đọc invoice trong tenant và project mà policy cho phép.

### 4.4. Thực thi thao tác trong tenant scope

Sau khi authorization thành công, mọi truy vấn tiếp theo phải tiếp tục mang tenant scope. Không kiểm tra tenant ở đầu request rồi thực hiện một truy vấn phụ không có tenant filter. Background job, export, batch API và downstream call cũng phải giữ tenant context đã được xác minh.

## 5. Các kiểu token và tenant context

Không có một cấu trúc token duy nhất cho mọi SaaS. Có thể gặp các mô hình:

| Mô hình | Cách biểu diễn | Điểm cần kiểm tra |
| --- | --- | --- |
| Tenant-specific token | Token được cấp trong context của một tenant. | Issuer/audience và claim tenant phải đúng; không dùng cho tenant khác. |
| Home-tenant token | Token ghi tenant nơi user được quản lý/đăng nhập. | Không mặc nhiên coi home tenant là resource tenant. |
| Multi-tenant membership token | Token mang nhiều tenant hoặc membership claim. | Chỉ dùng membership được issuer xác nhận; kiểm tra trạng thái và quyền theo tenant được chọn. |
| Tenant-scoped token sau khi chọn context | Token mới được cấp cho tenant active. | Ràng buộc tenant context với transaction và grant; kiểm tra không bị đổi bằng header. |
| Workload token | Token đại diện service principal/workload. | Kiểm tra client identity, tenant assignment và application permission. |
| Platform operator token | Token dành cho quyền vận hành xuyên tenant. | Quyền đặc biệt, phạm vi, thời hạn, step-up và audit chặt chẽ. |

### 5.1. Home tenant không nhất thiết là resource tenant

Một người dùng có thể thuộc công ty Alpha nhưng được mời cộng tác trong workspace Beta. IdP có thể phát hành token với home tenant Alpha; ứng dụng vẫn cần kiểm tra membership của user trong Beta trước khi cho truy cập tài nguyên Beta.

Nếu hệ thống dùng một claim tenant duy nhất cho home tenant, không được dùng claim đó như active tenant nếu semantics không nói như vậy. Hãy truy vấn membership hoặc yêu cầu token/context được cấp theo tenant đích.

### 5.2. Multi-tenant token

Một token có thể chứa nhiều tenant membership, nhưng điều đó làm tăng độ phức tạp và kích thước token. Nếu dùng mô hình này:

- Claim phải có schema rõ ràng, giới hạn số lượng và kích thước.
- Mỗi membership phải gắn với role/permission có semantics cụ thể.
- RS phải chọn tenant context theo request transaction và xác minh membership tương ứng.
- Không suy ra quyền trên mọi tenant từ việc tenant ID xuất hiện trong danh sách.
- Có cơ chế xử lý membership bị thu hồi sau khi token được cấp.

Với số tenant lớn hoặc membership thay đổi thường xuyên, tra cứu membership server-side hoặc cấp token riêng theo tenant có thể phù hợp hơn.

## 6. Chuyển tenant an toàn

Một ứng dụng cho phép người dùng chuyển từ Tenant A sang Tenant B cần xử lý tenant switch như một thay đổi authorization context, không phải chỉ đổi giá trị hiển thị trên UI.

### 6.1. Luồng chuyển tenant

Một quy trình tổng quát:

1. Người dùng chọn tenant B từ danh sách tenant mà ứng dụng hiển thị.
2. Server xác minh người dùng có membership còn active trong B.
3. Server xác minh client được phép yêu cầu token/context cho B.
4. Nếu cần, ứng dụng yêu cầu AS cấp token mới hoặc token exchange với audience/resource và tenant context được policy cho phép.
5. AS kiểm tra subject, client, grant, consent và quyền trong tenant B.
6. Client nhận token/context mới và gắn nó với session/transaction B.
7. API xác minh token mới và kiểm tra resource tenant trên từng request.
8. Ứng dụng xóa hoặc tách cache/state của Tenant A để tránh hiển thị nhầm dữ liệu sau chuyển tenant.

### 6.2. Không chuyển tenant bằng cách đổi request header

Giả sử access token có claim `tenant_id=tenant-alpha`. Nếu client đổi `X-Tenant-ID: tenant-beta`, RS không được chuyển sang tenant Beta chỉ vì header đã thay đổi. Server cần xác minh membership/authorization cho Beta và kiểm tra token có hỗ trợ tenant context đó không.

Nếu kiến trúc yêu cầu token tenant-specific, client phải nhận token phù hợp qua AS. Không tự sửa JWT payload hoặc thêm claim vào request để chuyển tenant.

### 6.3. Ràng buộc transaction khi chuyển tenant

Tenant switch cần chống CSRF và response mix-up như các thao tác thay đổi context khác. Với browser session, bảo vệ endpoint switch bằng CSRF controls phù hợp. Nếu việc chuyển tenant tạo authorization request mới, liên kết callback với đúng state, PKCE verifier và issuer; không chấp nhận response của một tenant/issuer khác transaction.

### 6.4. Xử lý tab và cache

Khi chuyển tenant, cần xác định cách các tab khác xử lý context:

- Mỗi tab có session/context riêng và hiển thị rõ tenant đang hoạt động.
- Hoặc tenant switch toàn ứng dụng được broadcast như một sự kiện không chứa token.
- Cache key phải chứa tenant ID đã được xác minh.
- Dữ liệu đang mở của tenant cũ phải được xóa hoặc giữ trong namespace riêng theo policy.
- Request đang chạy của tenant cũ không được ghi kết quả vào state của tenant mới.

Không chia sẻ access token giữa tab chỉ để đồng bộ tenant. Chỉ broadcast trạng thái chuyển context; mỗi tab xác minh lại session và lấy token phù hợp.

## 7. Delegated access và tenant authorization

Với delegated access, token đại diện cho quyền được cấp để client hành động thay người dùng. Tuy nhiên, việc user đã consent cho scope ở cấp API không đồng nghĩa user có quyền trên mọi tenant hoặc mọi record.

Ví dụ:

- Client có delegated scope `documents.read`.
- Người dùng đăng nhập bằng IdP của Alpha.
- Người dùng được mời vào workspace Beta với role `viewer`.
- Request đọc document trong Beta chỉ được phép nếu membership Beta còn active và document thuộc Beta.
- Request đọc document trong Gamma phải bị từ chối nếu không có membership hoặc quan hệ chia sẻ hợp lệ.

Scope trả lời “client được gọi loại API nào theo grant”; tenant membership và resource policy trả lời “principal được thực hiện hành động đó trên tài nguyên nào”.

### 7.1. Không dùng role chung thay cho tenant role

Một claim `roles=["Admin"]` có thể là role toàn ứng dụng, role tại tenant hoặc role của client, tùy issuer. RS phải hiểu rõ semantics. Không dùng một role `Admin` không có tenant context để cho phép quản trị tất cả tenant.

Nếu role được gắn với tenant, dữ liệu role phải liên kết rõ tenant ID và được kiểm tra với resource tenant. Ví dụ `tenant_roles` có thể biểu diễn quan hệ `(subject, tenant_id, role)`.

### 7.2. Consent không đồng nghĩa membership

Consent là sự chấp thuận để client truy cập dữ liệu/quyền theo grant. Membership là quan hệ người dùng với tenant. Một user có thể consent cho client dùng `documents.read` nhưng không phải thành viên của mọi tenant mà client phục vụ.

AS và RS cần giữ riêng các khái niệm:

- Consent/grant của user đối với client và scope/resource.
- Membership/role của user trong tenant.
- Authorization trên resource cụ thể.

## 8. Application permissions và workload trong môi trường nhiều tenant

Client Credentials thường đại diện ứng dụng/workload, không đại diện người dùng. Một service principal có thể được cấp quyền trên một tenant, nhiều tenant cụ thể hoặc toàn nền tảng theo policy. Không nên suy ra workload được truy cập mọi tenant chỉ vì nó có application permission.

### 8.1. Tenant assignment của workload

Một workload có thể có:

- Client identity được AS xác thực.
- Danh sách tenant được phép xử lý.
- Permission theo API/action.
- Mục đích và giới hạn thời gian.
- Quan hệ với customer subscription hoặc deployment.

RS cần xác minh client/workload principal và tenant assignment. Nếu token có `client_id` hoặc claim application role, semantics phải được issuer định nghĩa; không lấy `client_id` làm tenant ID.

### 8.2. Batch processing

Một job xử lý nhiều tenant cần có danh sách tenant được cấp quyền từ nguồn server-side tin cậy. Không nhận danh sách tenant tùy ý từ message queue rồi xử lý bằng quyền service toàn cục.

Với mỗi item:

1. Lấy tenant ID và resource ID từ message.
2. Xác minh tenant nằm trong assignment của workload.
3. Tải resource có tenant filter.
4. Kiểm tra policy/action và trạng thái nghiệp vụ.
5. Ghi audit theo tenant, workload và correlation ID.

Nếu job được phép xử lý nhiều tenant, hãy cấp quyền đa tenant có phạm vi rõ ràng và audit từng tenant. Tránh token “all tenants” không giới hạn cho mọi job.

## 9. Cross-tenant administration và break-glass

Một số vai trò vận hành cần truy cập xuyên tenant để hỗ trợ khách hàng hoặc xử lý sự cố. Đây là ngoại lệ nhạy cảm, cần policy riêng và không nên trộn với role quản trị tenant thông thường.

### 9.1. Quyền hỗ trợ có giới hạn

Thiết kế có thể yêu cầu:

- Principal vận hành thuộc nhóm/operator identity được quản lý riêng.
- Lý do hỗ trợ và ticket/case reference.
- Tenant đích được chọn rõ ràng.
- Quyền chỉ đọc hoặc hành động cụ thể theo nhu cầu.
- Step-up authentication/MFA trước thao tác nhạy cảm.
- Thời hạn ngắn và tự động hết quyền.
- Audit bất biến và thông báo cho tenant khi phù hợp.
- Phê duyệt hai người cho hành động rủi ro cao.

### 9.2. Không dùng tenant claim của user để mở quyền platform admin

Một user có tenant claim hợp lệ không vì thế có quyền cross-tenant. Platform operator cần principal/role/policy riêng. RS phải phân biệt user principal, service principal và operator principal.

### 9.3. Break-glass

Break-glass là quyền khẩn cấp có kiểm soát, không phải đường tắt thường ngày. Cần kích hoạt có lý do, giới hạn thời gian, cảnh báo, audit và review sau sự cố. Không tạo một claim `is_admin=true` do client có thể tự gửi hoặc một scope toàn cục không có kiểm soát.

## 10. Token exchange và tenant context cho downstream API

Một backend có thể nhận token dành cho API gateway hoặc API A rồi cần gọi API B. Không nên chuyển tiếp token nguyên trạng nếu audience không dành cho B hoặc B cần tenant context/quyền khác.

OAuth Token Exchange (RFC 8693) có thể giúp AS cấp token mới cho resource/audience downstream theo policy. Token exchange không tự động mở rộng quyền; AS phải kiểm tra subject token, actor/client, target resource, scope và tenant context.

### 10.1. Ví dụ

- Frontend có token dành cho `orders-api` với tenant context Alpha.
- Orders service cần gọi `invoice-api` để đọc invoice của một order.
- Service yêu cầu token mới dành cho `invoice-api`, giữ subject/actor semantics và tenant context Alpha nếu được policy cho phép.
- Invoice API xác minh issuer, audience, scope, tenant context và ownership của invoice.

Nếu invoice thực tế thuộc Beta, invoice API phải từ chối dù token exchange đã thành công. Token exchange chứng minh AS cho phép token downstream theo policy; nó không thay thế kiểm tra resource ownership.

### 10.2. Không tin tenant context chỉ vì backend yêu cầu

AS phải xác minh backend có quyền yêu cầu tenant B, subject có membership hoặc delegation hợp lệ trong B và target resource được phép. Không cho client tùy ý truyền `tenant_id=tenant-beta` để AS ký claim mà không kiểm tra policy.

## 11. Ngăn IDOR và confused deputy

IDOR xảy ra khi API cho phép caller truy cập object chỉ bằng cách thay ID trong URL/body mà không kiểm tra quyền sở hữu/quan hệ. Trong môi trường multi-tenant, IDOR thường trở thành cross-tenant data exposure.

Confused deputy xảy ra khi một service có quyền rộng bị caller lợi dụng để truy cập tài nguyên ngoài quyền caller. Ví dụ, backend có service token đọc tất cả tenant nhưng nhận `tenant_id` từ browser và thực hiện truy vấn mà không kiểm tra user membership.

### 11.1. Các nguyên tắc phòng vệ

- Lấy resource tenant từ dữ liệu server-side.
- Ràng buộc truy vấn bằng tenant ID đã xác minh.
- Kiểm tra principal có membership/permission trong tenant.
- Kiểm tra action và resource cụ thể.
- Không dùng client-supplied tenant header làm quyết định duy nhất.
- Không để backend dùng quyền service rộng hơn mà bỏ qua quyền của caller.
- Giữ tenant context qua downstream call và message queue.
- Dùng audit để phát hiện truy cập chéo tenant.

### 11.2. Tránh kiểm tra tenant chỉ ở controller đầu tiên

Một request có thể gọi nhiều service hoặc tạo background job. Nếu controller kiểm tra tenant nhưng service phụ tải document bằng ID không có tenant filter, lỗ hổng vẫn tồn tại. Tenant context cần được truyền qua các tầng bằng một cấu trúc đã xác minh, và mỗi service sở hữu dữ liệu cần enforce policy của mình.

## 12. Cô lập tenant ở các lớp dữ liệu và hạ tầng

Ràng buộc tenant trong token chỉ là một phần của isolation. Cần giữ cùng một tenant boundary ở các lớp:

| Lớp | Kiểm soát |
| --- | --- |
| API | Xác minh token, tenant context, membership và resource ownership. |
| Database | Tenant-aware query, composite key, row-level security khi phù hợp. |
| Object storage | Bucket/prefix/key namespace theo tenant; kiểm tra quyền trước khi phát URL tải xuống. |
| Cache | Cache key chứa tenant ID đã xác minh; tránh dùng object ID đơn lẻ. |
| Search index | Filter tenant bắt buộc; không cho client tự bỏ filter. |
| Message queue | Message có tenant context được xác thực; consumer kiểm tra tenant assignment. |
| Background job | Job context gắn tenant và principal/actor; kiểm tra lại trước khi thực thi. |
| Export/report | File và link tải xuống gắn tenant; quyền và thời hạn rõ ràng. |
| Audit/log | Ghi tenant, principal, resource và correlation ID; tránh log token/PII không cần thiết. |

### 12.1. Cache key

Không dùng `invoice:inv-9001` làm cache key nếu invoice ID không bảo đảm globally unique hoặc cache dùng chung giữa tenant. Dùng namespace có tenant context đã xác minh, ví dụ `tenant-alpha:invoice:inv-9001`.

Khi tenant context thay đổi, cache cũ không được tái sử dụng nhầm. Cache invalidation cũng cần bao gồm tenant namespace.

### 12.2. Object storage và signed URL

Một signed URL có thể cho phép tải file mà không cần access token trong mỗi request. Trước khi tạo URL, API phải xác minh tenant ownership và quyền truy cập file. URL nên có thời hạn ngắn, giới hạn method/object và không thể thay object key để tải file tenant khác.

### 12.3. Database row-level security

Row-level security (RLS) có thể là lớp phòng vệ bổ sung. Nhưng context tenant đưa vào DB session phải đến từ tầng server đã xác minh; nếu client có thể tự đặt session variable tenant thì RLS không bảo vệ được. Cần kiểm tra connection pooling để context của request trước không rò sang request sau.

## 13. Ví dụ xử lý request an toàn

Pseudocode dưới đây minh họa thứ tự kiểm tra độc lập với ngôn ngữ hoặc framework:

~~~text
function readInvoice(request):
    token = extractBearerToken(request)
    principal = verifyAccessToken(token, expectedIssuer, billingApiAudience)

    requestedTenant = request.path.tenantId
    invoiceId = request.path.invoiceId

    invoice = repository.findInvoice(invoiceId)
    if invoice is missing:
        return notFound()

    resourceTenant = invoice.tenantId

    if requestedTenant != resourceTenant:
        return notFoundOrForbidden()

    if not tenantPolicy.canAccess(principal, resourceTenant):
        return notFoundOrForbidden()

    if not authorization.can(principal, "invoices.read", invoice):
        return forbidden()

    audit.record(
        principal=principal.subject,
        tenant=resourceTenant,
        resource=invoice.id,
        action="invoices.read"
    )

    return invoice
~~~

Trong triển khai thực tế, repository có thể truy vấn ngay theo invoice ID và tenant context đã được policy xác minh để tránh tải object không cần thiết. Điều quan trọng là resource tenant phải được kiểm chứng và quyền phải áp dụng trên object thực tế.

## 14. Xử lý token thiếu, sai hoặc mơ hồ về tenant

Không nên cố đoán tenant context khi token không rõ semantics.

| Tình huống | Hành vi an toàn |
| --- | --- |
| Token không có tenant claim nhưng API yêu cầu tenant-scoped principal | Từ chối hoặc yêu cầu luồng cấp quyền/context phù hợp; không mặc định all tenants. |
| Tenant claim không thuộc issuer/profile đã tin cậy | Từ chối token hoặc claim theo policy. |
| Tenant trong path khác active tenant được xác minh | Từ chối, trừ khi policy cho phép chuyển context có kiểm soát. |
| User có membership nhưng membership đã suspended | Từ chối theo trạng thái hiện tại. |
| Token có role nhưng không rõ role áp dụng tenant nào | Không dùng role đó để cấp quyền tenant. |
| Resource không có tenant ownership hợp lệ | Không truy cập; đưa vào quy trình dữ liệu lỗi/quarantine. |
| Workload yêu cầu tenant ngoài assignment | Từ chối và ghi audit/alert. |
| Tenant ID trùng hoặc ánh xạ sai giữa issuer | Dùng namespace/issuer-aware identifier; không chỉ so chuỗi ID. |

Nếu nhiều issuer có thể tạo tenant ID cùng giá trị, định danh nội bộ cần bao gồm issuer hoặc namespace phù hợp. Không so sánh một tenant ID dạng chuỗi mà bỏ qua authority đã cấp ID đó.

## 15. Tenant context trong API gateway và microservices

Gateway có thể xác minh token ban đầu và thêm tenant context vào request nội bộ. Nhưng gateway không nên làm mọi service tin header tenant mà không có trust boundary.

Các lựa chọn:

- Mỗi service tự xác minh access token và tenant policy.
- Gateway xác minh token rồi phát hành assertion nội bộ có chữ ký/được bảo vệ, service xác minh assertion đó.
- Service-to-service dùng workload identity và token dành riêng cho downstream API.

Dù chọn cách nào:

- Chặn client bên ngoài tự gửi header nội bộ như `X-Verified-Tenant`.
- Xác thực kết nối gateway-to-service và giới hạn network path.
- Ràng buộc assertion/token nội bộ với audience, thời hạn và issuer.
- Không cho service nhận token dành cho API khác.
- Service sở hữu dữ liệu phải enforce tenant isolation tại ranh giới dữ liệu.

## 16. Audit và giám sát truy cập tenant

Audit cho mỗi quyết định nhạy cảm nên có:

- Issuer và client/application identity.
- Subject hoặc workload principal reference.
- Tenant context đã xác minh.
- Resource tenant và resource identifier.
- Action được yêu cầu.
- Scope/role/policy decision reference.
- Kết quả allow/deny và lý do tổng quát.
- Correlation/request ID và thời điểm.

Không ghi raw access token, refresh token, ID token hoặc cookie vào audit. Không ghi quá nhiều dữ liệu cá nhân nếu không cần cho điều tra.

Các tín hiệu đáng theo dõi:

- Principal liên tục thử tenant ID không thuộc membership.
- Request path tenant không khớp resource tenant.
- Workload truy cập tenant ngoài assignment.
- Tỷ lệ 403/404 cross-tenant tăng đột biến.
- Cache/search query thiếu tenant filter.
- Một token/client xuất hiện ở tenant context bất thường.
- Tenant switch liên tục hoặc đổi context sau khi request nhạy cảm đã bắt đầu.

Không tự động kết luận tấn công chỉ từ một request sai tenant; có thể do lỗi UI hoặc dữ liệu cũ. Kết hợp tần suất, principal, resource, client và hành vi để cảnh báo phù hợp.

## 17. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Tin `tenant_id` trong header/body do client gửi | Người dùng có thể chọn tenant khác bằng cách sửa request. | Xác minh tenant context từ token/membership/policy; coi header là input. |
| Chỉ xác minh chữ ký JWT | Token hợp lệ vẫn có thể bị dùng để truy cập resource tenant khác. | Kiểm tra audience, scope, tenant context, membership và ownership. |
| Đồng nhất home tenant với resource tenant | Người dùng được mời vào tenant khác không truy cập đúng hoặc bị cấp sai quyền. | Phân biệt home, active và resource tenant. |
| Dùng tenant ID trong URL làm điều kiện duy nhất | IDOR/cross-tenant access khi thay URL. | Tải resource và xác minh tenant ownership. |
| Dùng scope thay membership | User có scope API nhưng không thuộc tenant sở hữu resource. | Kiểm tra membership và policy theo tenant. |
| Dùng role `Admin` không có tenant context | Role tenant có thể bị hiểu thành platform admin. | Định nghĩa semantics role và gắn tenant rõ ràng. |
| Chuyển tenant bằng cách đổi header | Token cũ được dùng trong context mới mà AS chưa cấp quyền. | Xác minh membership và cấp context/token mới khi cần. |
| Backend dùng service token rộng thay user policy | Confused deputy cho phép caller truy cập tenant khác. | Giữ subject/actor và enforce delegated authorization. |
| Token exchange chỉ đổi audience nhưng không kiểm tra tenant | Downstream token mang context không được phép. | AS kiểm tra subject, actor, tenant, resource và scope. |
| Cache key không có tenant | Dữ liệu tenant này có thể được trả cho tenant khác. | Namespace cache theo tenant đã xác minh. |
| RLS dùng tenant variable do caller tự đặt | Caller có thể đổi tenant context ở DB. | Chỉ set context từ server đã xác minh; kiểm tra pooling. |
| Gateway tin `X-Verified-Tenant` từ Internet | Attacker giả mạo tenant context nội bộ. | Strip header đầu vào, xác thực gateway và bảo vệ assertion nội bộ. |
| Workload có quyền all-tenants không giới hạn | Một lỗi/compromise có thể ảnh hưởng toàn bộ khách hàng. | Tenant assignment, least privilege và audit từng tenant. |
| Operator dùng quyền cross-tenant thường ngày | Khó kiểm soát truy cập dữ liệu khách hàng. | Quyền hỗ trợ tạm thời, step-up, approval và audit. |

## 18. Ma trận kiểm thử tenant isolation

| # | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Token tenant Alpha đọc resource thuộc Alpha và membership active | Cho phép nếu scope/action policy đủ. |
| 2 | Token tenant Alpha đọc resource thuộc Beta | Từ chối; không trả dữ liệu Beta. |
| 3 | Path ghi Alpha nhưng resource ID thuộc Beta | Từ chối hoặc 404 theo policy. |
| 4 | Header `X-Tenant-ID` đổi từ Alpha sang Beta | Không làm thay đổi authorization context nếu chưa được xác minh. |
| 5 | User home tenant Alpha có membership viewer ở Beta | Chỉ cho quyền viewer trên tài nguyên Beta phù hợp. |
| 6 | User bị xóa membership sau khi token được cấp | Từ chối theo cơ chế freshness/revocation của hệ thống. |
| 7 | Token thiếu tenant context trong API yêu cầu tenant-specific access | Từ chối hoặc yêu cầu cấp context hợp lệ. |
| 8 | Token đúng tenant nhưng sai audience | RS từ chối. |
| 9 | Token đúng tenant/audience nhưng thiếu scope | RS từ chối authorization. |
| 10 | Scope đủ nhưng user không có quyền trên invoice cụ thể | RS từ chối. |
| 11 | Workload được gán Alpha nhưng yêu cầu Beta | Từ chối và audit. |
| 12 | Platform operator có quyền hỗ trợ Beta, có ticket và step-up hợp lệ | Cho phép đúng phạm vi/thời hạn đã phê duyệt và audit. |
| 13 | Operator token hết thời hạn hỗ trợ | Từ chối cross-tenant access. |
| 14 | Token exchange yêu cầu tenant ngoài membership/assignment | AS từ chối hoặc không cấp context đó. |
| 15 | Cache key chỉ dựa trên resource ID giống nhau giữa tenant | Test phát hiện và yêu cầu namespace tenant. |
| 16 | Message queue chứa tenant ID giả mạo | Consumer kiểm tra workload assignment và resource ownership; từ chối. |
| 17 | Gateway nhận header nội bộ giả từ client | Gateway loại bỏ/ghi đè; service không tin header chưa xác thực. |
| 18 | DB connection pool tái sử dụng connection từ tenant Alpha sang Beta | Context được reset/set lại; không rò dữ liệu giữa tenant. |

## 19. Checklist triển khai

**Token và identity**

- [ ] Xác minh chữ ký/active status, issuer, audience, thời hạn và token profile trước khi dùng claim.
- [ ] Xác định semantics chính xác của tenant claim theo issuer.
- [ ] Phân biệt home tenant, active tenant, resource tenant và client/workload tenant.
- [ ] Không coi tenant ID là bí mật hoặc bằng chứng authorization.
- [ ] Không dùng claim/role mơ hồ để cấp quyền tenant.

**Resource authorization**

- [ ] Xác định resource tenant từ nguồn dữ liệu server-side đáng tin cậy.
- [ ] Ràng buộc tenant context với resource tenant theo policy.
- [ ] Kiểm tra membership, trạng thái, role, scope và quyền trên object/action.
- [ ] Không dựa duy nhất vào path, query, body hoặc tenant header.
- [ ] Giữ tenant scope trong truy vấn, transaction, export và downstream call.
- [ ] Phân biệt delegated user, workload principal và platform operator.

**Tenant switching và service**

- [ ] Tenant switch xác minh membership và tạo context/token phù hợp.
- [ ] State/PKCE/nonce và CSRF protection được giữ đúng khi có authorization redirect.
- [ ] Cache, tab, background request và UI state được tách theo tenant.
- [ ] Token exchange giữ đúng subject/actor, audience, scope và tenant context.
- [ ] Workload có tenant assignment rõ ràng; batch job kiểm tra từng tenant.
- [ ] Cross-tenant admin có step-up, approval, expiry và audit.

**Data isolation và vận hành**

- [ ] Database, object storage, cache, search, queue và export đều có tenant boundary.
- [ ] Gateway strip header tenant nội bộ từ client và xác thực trust boundary.
- [ ] Có audit tenant/principal/resource/action và alert cross-tenant.
- [ ] Kiểm thử negative case giữa các tenant và các đường truy cập trực tiếp.
- [ ] Membership revocation và token freshness đáp ứng mục tiêu bảo mật.

## 20. Kết luận

Tenant claim trong access token là dữ liệu ngữ cảnh do issuer xác nhận sau khi token được xác minh; nó không tự cấp quyền trên mọi tài nguyên cùng tenant. Mỗi request cần ràng buộc principal và tenant context với tenant thực của resource, membership hiện tại, scope và policy nghiệp vụ. Giá trị tenant do client gửi trong URL, header hoặc body chỉ là đầu vào, không phải bằng chứng quyền truy cập.

Hãy phân biệt home tenant, active tenant, resource tenant và workload assignment; xử lý tenant switch như thay đổi authorization context; giữ tenant boundary xuyên suốt API, database, cache, storage, queue và downstream service. Với quyền cross-tenant, dùng principal và policy riêng, giới hạn thời gian và audit. Kiểm thử cả trường hợp token hợp lệ nhưng resource thuộc tenant khác để chứng minh tenant isolation thực sự được thực thi.
