# Kiểm thử xác thực thành công nhưng truy cập vẫn phải bị từ chối

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, xác thực thành công chỉ cho biết request gắn với một principal đã được hệ thống nhận diện theo một cơ chế tin cậy. Nó chưa chứng minh principal đó được phép thực hiện mọi hành động hoặc truy cập mọi dữ liệu. Resource server phải tiếp tục đánh giá quyền cho từng thao tác dựa trên principal, action, resource và context.

Ví dụ, một nhân viên có access token hợp lệ, chữ ký token đúng, issuer và audience phù hợp, token chưa hết hạn và có scope **invoices.read**. Tuy nhiên, nhân viên đó yêu cầu đọc hóa đơn thuộc tenant khác hoặc hóa đơn mà họ không có quan hệ truy cập. API phải từ chối request dù bước xác thực đã thành công. Nếu API chỉ kiểm tra token hợp lệ rồi trả dữ liệu theo ID do caller gửi, hệ thống có thể mắc lỗi Broken Object Level Authorization (BOLA), thường được biết đến qua nhóm rủi ro IDOR.

OAuth 2.0 cung cấp cơ chế ủy quyền và access token; OpenID Connect bổ sung xác thực danh tính. Resource server cần xác minh access token trước, rồi áp dụng authorization policy ở cấp API, chức năng, đối tượng, tenant và trường dữ liệu. Bài học này áp dụng cho web, SPA, mobile, CLI và service-to-service, không phụ thuộc Java, Spring hay Spring Security.

## 1. Xác thực thành công không đồng nghĩa được phép truy cập

Authentication trả lời câu hỏi: **request đang được thực hiện dưới danh tính nào và bằng chứng xác thực có hợp lệ không?**

Authorization trả lời câu hỏi: **principal đó có được phép thực hiện hành động này trên tài nguyên này trong ngữ cảnh hiện tại không?**

Hai bước có liên quan nhưng có mục đích riêng:

| Bước | Câu hỏi | Ví dụ kết quả |
|---|---|---|
| Token validation | Access token có được issuer tin cậy phát hành và còn hợp lệ không? | Signature, iss, aud, exp hợp lệ |
| Authentication | Request đại diện cho principal nào? | user-482 hoặc workload billing-worker |
| Authorization | Principal có quyền với hành động và tài nguyên cụ thể không? | Được đọc hóa đơn của tenant mình |
| Enforcement | API sẽ thực hiện hay từ chối request? | Cho phép, 403 hoặc 404 theo policy |

Một request có thể vượt qua token validation và authentication nhưng thất bại ở authorization. Đây là hành vi bảo mật bình thường và cần được kiểm thử có chủ đích.

Không nên dùng một cờ authenticated=true làm điều kiện duy nhất để truy cập mọi endpoint. Cũng không nên coi việc authorization server đã cấp scope là bằng chứng rằng mọi đối tượng cùng loại đều thuộc quyền của principal.

## 2. Ví dụ: token hợp lệ nhưng hóa đơn thuộc tenant khác

Giả sử nhân viên An thuộc tenant northwind có access token hợp lệ với scope **invoices.read**. An gọi:

~~~http
GET /v1/invoices/inv-9002 HTTP/1.1
Host: api.example.com
Authorization: Bearer VALID_ACCESS_TOKEN
~~~

Hóa đơn inv-9002 tồn tại nhưng thuộc tenant contoso. Token của An vẫn hợp lệ và scope invoices.read vẫn có thể đúng cho API hóa đơn nói chung. Tuy nhiên, policy tenant isolation không cho phép An đọc hóa đơn của Contoso.

API phải từ chối request. Nếu API chỉ kiểm tra scope rồi truy vấn hóa đơn theo ID mà không kiểm tra tenant, người dùng có thể thay ID trên URL để đọc dữ liệu của tổ chức khác.

Kết quả đúng là: **xác thực thành công, authorization thất bại, dữ liệu không được trả về**.

## 3. Chuỗi xử lý tại resource server

Một API được bảo vệ nên tách rõ các bước:

~~~mermaid
flowchart TD
    A[HTTP request] --> B{Có credential hợp lệ?}
    B -- Không --> U[401 Unauthorized]
    B -- Có --> C[Validate access token]
    C --> D{Token hợp lệ?}
    D -- Không --> U
    D -- Có --> E[Resolve principal và context tin cậy]
    E --> F[Load resource và action]
    F --> G[Evaluate authorization policy]
    G --> H{Được phép?}
    H -- Có --> I[Thực hiện thao tác]
    H -- Không --> J[403 hoặc 404 theo policy]
    I --> K[Audit kết quả phù hợp]
    J --> K
~~~

Thứ tự có ý nghĩa:

1. Nhận credential theo cơ chế được endpoint hỗ trợ.
2. Xác minh access token: chữ ký hoặc introspection, issuer, audience, thời hạn và profile.
3. Tạo principal từ claim đã xác minh; không lấy danh tính từ header tùy ý do caller gửi.
4. Xác định action và resource thực tế.
5. Đánh giá policy với thuộc tính tin cậy.
6. Chỉ thực hiện thao tác nếu policy cho phép.
7. Ghi audit event phù hợp, không ghi token hoặc bí mật.

Không tải hoặc trả dữ liệu nhạy cảm trước khi hoàn tất kiểm tra quyền. Nếu policy service không sẵn sàng, quyết định phải tuân theo fail-closed policy cho tài nguyên nhạy cảm thay vì mặc định cho phép.

## 4. Xác định đúng principal

Principal là chủ thể mà hệ thống đang đánh giá quyền. Tùy grant và token profile, principal có thể là người dùng, client/workload hoặc một actor thực hiện hành động thay mặt người dùng.

Resource server cần lấy principal từ token đã được xác minh và ánh xạ theo hợp đồng issuer:

- Với delegated user access, subject thường đại diện người dùng hoặc chủ thể được ủy quyền.
- Với Client Credentials Grant, token đại diện cho client/workload, không tự động đại diện một người dùng cuối.
- Với token exchange hoặc delegation, hệ thống có thể có cả subject và actor; phải hiểu rõ semantics của từng claim theo profile đã thống nhất.

Không suy ra user ID từ client ID. Không tin X-User-ID, X-Tenant-ID, X-Role hoặc header tương tự nếu caller có thể tự gửi. Nếu gateway cung cấp identity context nội bộ, backend chỉ được tin khi kết nối và gateway nằm trong trust boundary đã xác minh, đồng thời gateway xóa và ghi đè giá trị do client gửi.

## 5. Kiểm tra token là lớp đầu, không phải quyết định cuối

Trước khi authorization, resource server phải xác minh access token theo issuer và token profile. Tùy định dạng, việc này có thể bao gồm:

- Chữ ký JWT bằng khóa tin cậy hoặc introspection với opaque token.
- Issuer iss khớp chính xác.
- Audience aud dành cho API/resource server.
- Thời hạn exp, nbf và các claim thời gian cần thiết.
- Thuật toán và token type đúng profile.
- Scope và các claim quyền có nguồn gốc tin cậy.

Sau đó, API mới dùng principal và claim đã xác minh để đánh giá quyền. Nếu token sai audience, hết hạn hoặc chữ ký không hợp lệ, đây là lỗi credential và thường trả 401. Nếu token hợp lệ nhưng principal không có quyền trên resource, đây là lỗi authorization và thường trả 403 hoặc 404 theo chính sách che giấu sự tồn tại.

Không parse payload JWT rồi coi claim role hoặc tenant là đáng tin trước khi xác minh chữ ký. Không dùng ID token thay access token cho API.

## 6. Scope không thay thế authorization trên từng đối tượng

Scope mô tả nhóm quyền mà client được cấp đối với resource server. Ví dụ:

~~~text
invoices.read
invoices.create
invoices.approve
invoices.export
~~~

Scope có thể cho biết client được gọi chức năng đọc hóa đơn nói chung. Nó thường không diễn tả đầy đủ việc người dùng được đọc hóa đơn số 9002, hóa đơn của tenant nào hoặc trường nào được xem.

Có thể hình dung các lớp quyền:

| Lớp | Ví dụ |
|---|---|
| OAuth scope | invoices.read |
| API/function permission | Được gọi endpoint đọc hóa đơn |
| Object-level permission | Được đọc hóa đơn inv-9002 |
| Tenant boundary | Hóa đơn thuộc tenant của principal |
| Field-level permission | Được xem tổng tiền nhưng không được xem thông tin ngân hàng |
| Contextual policy | Chỉ được tải dữ liệu khi thiết bị đáp ứng policy |

Scope là một tín hiệu trong quyết định authorization, không phải quyết định đầy đủ. API phải kết hợp scope với quyền nội bộ, quan hệ dữ liệu và context của request.

## 7. RBAC: phân quyền theo vai trò

Role-Based Access Control (RBAC) gán người dùng hoặc workload vào vai trò; vai trò gắn với tập quyền. Ví dụ:

| Role | Quyền minh họa |
|---|---|
| invoice-reader | Đọc hóa đơn trong phạm vi được gán |
| invoice-approver | Phê duyệt hóa đơn theo hạn mức |
| finance-admin | Quản trị cấu hình tài chính trong tenant |
| support-agent | Xem thông tin hỗ trợ đã được giới hạn |

RBAC giúp quản lý quyền theo nhóm chức năng, nhưng role không tự giải quyết mọi điều kiện. Hai người cùng role invoice-reader vẫn có thể chỉ được đọc dữ liệu thuộc các tenant hoặc dự án khác nhau.

Cần kiểm tra role từ nguồn tin cậy, xác định phạm vi gán role và tránh dùng một role toàn cục khi ứng dụng multi-tenant. Không cấp quyền admin chỉ vì tên role hoặc claim do client tự gửi.

## 8. ABAC: phân quyền theo thuộc tính

Attribute-Based Access Control (ABAC) đánh giá quyền dựa trên thuộc tính của principal, resource, action và environment.

Ví dụ policy đọc hóa đơn:

~~~text
ALLOW read invoice WHEN
  principal.status == "active"
  AND principal.tenant_id == resource.tenant_id
  AND action == "read"
  AND resource.classification <= principal.clearance
  AND environment.request_time within allowed_hours
~~~

Các thuộc tính có thể gồm:

- Principal: tenant, department, employment status, clearance.
- Resource: owner, tenant, classification, status, amount.
- Action: read, update, approve, export.
- Environment: thời gian, network zone, device posture, risk level.

ABAC linh hoạt hơn role đơn thuần nhưng phụ thuộc chất lượng dữ liệu thuộc tính. Thuộc tính phải có nguồn đáng tin, được cập nhật và kiểm tra tính hợp lệ. Không dùng IP hoặc user-agent làm bằng chứng duy nhất cho danh tính hoặc thiết bị.

## 9. ReBAC: phân quyền theo quan hệ

Relationship-Based Access Control (ReBAC) đánh giá quyền dựa trên quan hệ giữa principal và resource. Ví dụ:

- Người tạo dự án có quyền quản lý dự án đó.
- Thành viên nhóm được đọc tài liệu của nhóm.
- Người được chỉ định reviewer được xem hồ sơ đang chờ duyệt.
- Quản lý của một nhân viên có thể xem một số thông tin công việc theo policy.

Quan hệ phải được lấy từ dữ liệu có thẩm quyền và được kiểm tra ở thời điểm cần thiết. Không tin quan hệ do client gửi trong request. Một user ID có mặt trong URL không chứng minh người dùng hiện tại là chủ sở hữu.

RBAC, ABAC và ReBAC có thể kết hợp. Role xác định loại hành động, attribute giới hạn tenant hoặc trạng thái, relationship xác định principal có quan hệ với đối tượng cụ thể hay không.

## 10. Object-level authorization và BOLA

Object-level authorization kiểm tra quyền trên từng đối tượng dữ liệu. Đây là lớp cần thiết cho API có ID trong path, query hoặc body.

Ví dụ endpoint:

~~~http
GET /v1/projects/project-73/documents/doc-18
~~~

Trước khi trả document, API cần xác minh:

1. Principal đã được xác thực và token dành cho API.
2. Principal có quyền đọc tài liệu theo scope/role.
3. Document tồn tại trong đúng project.
4. Project thuộc tenant mà principal được phép truy cập.
5. Principal là thành viên, owner hoặc có quan hệ được policy cho phép.
6. Trạng thái tài liệu không cấm truy cập.

Không dựa vào việc ID khó đoán. UUID, số ngẫu nhiên hoặc ID dài không thay thế authorization. BOLA xảy ra khi caller có thể đổi ID để truy cập object mà họ không được phép xem hoặc sửa.

Một cách triển khai an toàn là truy vấn resource với điều kiện tenant/ownership đã ràng buộc, hoặc tải resource rồi gọi policy engine trước khi trả dữ liệu. Cách nào cũng phải bảo đảm không có đường code khác bỏ qua kiểm tra.

## 11. Function-level authorization và BFLA

Function-level authorization kiểm tra principal có được gọi chức năng hay không. Ví dụ, endpoint quản trị có thể yêu cầu role hoặc permission đặc biệt:

~~~http
POST /v1/admin/users/user-82/disable
Authorization: Bearer VALID_ACCESS_TOKEN
~~~

Một nhân viên có token hợp lệ và scope users.read không được tự động gọi chức năng disable user. API phải kiểm tra quyền chức năng, phạm vi quản trị và tenant.

Broken Function Level Authorization (BFLA) xảy ra khi API bảo vệ một số route nhưng bỏ sót route quản trị, endpoint nội bộ hoặc HTTP method khác. Cần lập danh mục route/action và kiểm tra quyền nhất quán ở mọi entry point, gồm REST, GraphQL, RPC, batch và background operation.

Không chỉ ẩn nút quản trị ở frontend. Client có thể gọi endpoint trực tiếp; enforcement phải ở server.

## 12. Tenant isolation là một điều kiện authorization

Trong ứng dụng multi-tenant, principal thường chỉ được truy cập dữ liệu trong một hoặc một số tenant đã được cấp quyền. Tenant context phải lấy từ token đã xác minh, session đáng tin cậy hoặc mapping phía server; không tin tenant ID do caller tự chọn.

Ví dụ:

~~~text
principal.tenant_id = "northwind"
resource.tenant_id  = "contoso"

decision = DENY
~~~

Cần kiểm tra tenant ở mọi đường truy cập:

- Query trực tiếp theo object ID.
- Search, filter, export và report.
- Batch update hoặc bulk delete.
- File download và object storage.
- GraphQL nested resolver.
- Background job và event consumer.
- Cache key và dữ liệu đã materialize.

Nếu chỉ kiểm tra tenant ở trang danh sách nhưng bỏ qua endpoint lấy chi tiết, attacker có thể gọi trực tiếp endpoint chi tiết bằng ID của tenant khác. Tenant isolation cần được thực thi xuyên suốt API và tầng dữ liệu phù hợp.

## 13. Field-level authorization và dữ liệu nhạy cảm

Một principal có thể được phép đọc một object nhưng không được xem mọi trường của object. Ví dụ, nhân viên hỗ trợ có thể xem trạng thái hóa đơn và mã giao dịch nhưng không được xem thông tin tài khoản ngân hàng hoặc dữ liệu định danh nhạy cảm.

Field-level authorization có thể được thực hiện bằng:

- Response projection chỉ chọn trường được phép.
- Masking hoặc redaction trường nhạy cảm.
- Tách endpoint hoặc view theo nhóm quyền.
- Policy kiểm tra từng trường đối với action cụ thể.
- Không cho phép mass assignment cập nhật trường đặc quyền.

Không trả toàn bộ object rồi dựa vào frontend ẩn một số trường. Dữ liệu đã gửi đến client có thể được đọc qua developer tools hoặc request trực tiếp.

## 14. Deny by default và nguyên tắc quyền tối thiểu

Authorization nên dùng **deny by default**: nếu không có policy cho phép rõ ràng, request bị từ chối. Không tìm thấy role, policy service lỗi, thuộc tính thiếu hoặc dữ liệu quan hệ không xác định không được biến thành quyền truy cập mặc định.

Các nguyên tắc:

- Chỉ cấp quyền tối thiểu cần thiết cho action và resource.
- Tách quyền đọc, tạo, sửa, xóa, phê duyệt và xuất dữ liệu.
- Không dùng wildcard hoặc admin scope nếu không cần.
- Mọi endpoint mới phải có policy rõ ràng trước khi mở.
- Policy không khớp hoặc dữ liệu thuộc tính thiếu phải xử lý theo hướng từ chối.
- Tài khoản quản trị và break-glass phải có kiểm soát riêng, audit và thời hạn.

Nếu có nhiều rule, định nghĩa thứ tự ưu tiên rõ ràng. Một mô hình phổ biến là explicit deny có ưu tiên hơn allow; nếu không có allow hợp lệ thì deny. Tránh logic cộng dồn mơ hồ khiến một rule rộng vô tình ghi đè hạn chế cụ thể.

## 15. PEP, PDP và nguồn thuộc tính

Trong hệ thống có nhiều API và policy phức tạp, có thể tách các vai trò:

- **Policy Enforcement Point (PEP):** điểm thực thi tại API/gateway, nơi request được cho phép hoặc từ chối.
- **Policy Decision Point (PDP):** thành phần đánh giá policy và trả decision.
- **Policy Administration Point (PAP):** nơi quản trị, phiên bản hóa và phân phối policy.
- **Policy Information Point (PIP):** nguồn cung cấp thuộc tính principal, resource và context.

~~~mermaid
flowchart LR
    C[Client request] --> PEP[PEP tại API]
    PEP -->|principal, action, resource, context| PDP[PDP]
    PDP <--> PIP[PIP: dữ liệu thuộc tính tin cậy]
    PAP[PAP: policy đã quản trị] --> PDP
    PDP -->|allow / deny| PEP
    PEP -->|allow| R[Thực hiện thao tác]
    PEP -->|deny| E[401/403/404 theo policy]
~~~

Không bắt buộc mọi hệ thống phải triển khai một policy engine riêng. API nhỏ có thể dùng policy trong ứng dụng. Dù kiến trúc nào, cần xác định rõ nơi quyết định quyền và bảo đảm mọi đường truy cập đều đi qua enforcement point.

Nếu PDP hoặc nguồn thuộc tính không sẵn sàng, policy phải quy định rõ hành vi. Với dữ liệu nhạy cảm, fail closed thường phù hợp hơn việc cho phép truy cập để duy trì availability.

## 16. Kiểm tra quyền trước khi trả dữ liệu hoặc thực hiện side effect

Authorization phải xảy ra trước khi dữ liệu nhạy cảm được trả về hoặc hành động được thực hiện. Không chỉ kiểm tra ở màn hình, route cha hoặc bước đầu của một workflow.

Ví dụ với thao tác phê duyệt:

1. Xác minh access token.
2. Xác định principal và tenant.
3. Tải bản ghi cần phê duyệt trong phạm vi tenant.
4. Kiểm tra principal có permission invoices.approve.
5. Kiểm tra principal có quan hệ approver với bản ghi.
6. Kiểm tra trạng thái hóa đơn đang chờ phê duyệt.
7. Kiểm tra hạn mức hoặc quy tắc phân tách nhiệm vụ.
8. Thực hiện cập nhật trong transaction.
9. Ghi audit event.

Nếu một bước policy thất bại, không được thực hiện một phần side effect rồi mới trả lỗi. Với batch operation, cần xác định rõ xử lý all-or-nothing hay partial result và không để response tiết lộ dữ liệu của object bị từ chối.

## 17. TOCTOU và race condition trong authorization

Time-of-check to time-of-use (TOCTOU) xảy ra khi quyền hoặc trạng thái resource thay đổi giữa lúc kiểm tra và lúc thực hiện hành động. Ví dụ, API kiểm tra user là approver, nhưng membership bị thu hồi trước khi update; hoặc trạng thái hóa đơn thay đổi đồng thời.

Với thao tác nhạy cảm:

- Thực hiện kiểm tra và cập nhật trong cùng transaction khi có thể.
- Dùng row-level lock, optimistic concurrency hoặc version check phù hợp.
- Kiểm tra lại trạng thái quan trọng tại thời điểm commit.
- Không cache decision quá lâu nếu membership hoặc tenant mapping có thể thay đổi nhanh.
- Đảm bảo job bất đồng bộ kiểm tra lại quyền hoặc dùng authorization context đã được cấp có thời hạn và phạm vi rõ ràng.

Không dựa vào kết quả authorization cũ vô thời hạn. Quyền có thể bị thu hồi, người dùng có thể chuyển tenant hoặc tài nguyên có thể đổi owner.

## 18. Authorization cho background job và service-to-service

Một request được khởi tạo bởi người dùng có thể tạo background job. Khi job chạy sau đó, hệ thống cần xác định job đại diện cho ai và được phép làm gì.

Có hai mô hình phổ biến:

- **Workload action:** job chạy theo quyền của service principal, ví dụ invoice-worker xử lý batch theo scope của workload.
- **Delegated action:** job thực hiện thay mặt người dùng; cần giữ actor/subject context đã xác minh, mục đích, resource và giới hạn thời gian.

Không lưu một user ID do caller gửi rồi dùng nó làm bằng chứng ủy quyền cho job. Không biến access token người dùng thành credential dùng chung cho worker dài hạn. Dùng cơ chế delegation hoặc token exchange phù hợp nếu hệ thống hỗ trợ; nếu không, thiết kế một authorization record phía server có nguồn gốc, phạm vi và expiry rõ ràng.

Resource server cần phân biệt workload principal với end-user principal. Client Credentials token không tự chứng minh người dùng đã yêu cầu hoặc đồng ý thao tác.

## 19. 401, 403 và 404 khi từ chối truy cập

HTTP status nên phản ánh đúng loại lỗi:

| Status | Trường hợp thường dùng | Ý nghĩa |
|---|---|---|
| 401 Unauthorized | Không có credential, token sai, hết hạn hoặc không thể xác minh | Request chưa được xác thực bằng credential hợp lệ |
| 403 Forbidden | Token hợp lệ nhưng principal không có quyền | Đã nhận diện principal nhưng policy từ chối |
| 404 Not Found | Resource không tồn tại hoặc policy cố ý che giấu sự tồn tại | Caller không nhận được thông tin về object |

Tên 401 có chữ Unauthorized nhưng về ngữ nghĩa HTTP thường là lỗi authentication. 403 phù hợp khi authentication thành công nhưng authorization bị từ chối.

Một số hệ thống trả 404 cho object mà caller không được biết sự tồn tại, để tránh enumeration. Cách này cần nhất quán; không được trả 404 cho object ngoài tenant nhưng 403 cho object trong tenant theo cách làm lộ thông tin nhạy cảm.

Với Bearer token, nếu lỗi là token không hợp lệ, có thể dùng WWW-Authenticate với error=invalid_token. Nếu token hợp lệ nhưng thiếu scope, RFC 6750 định nghĩa insufficient_scope cùng phản hồi 403. Với các policy object-level hoặc tenant-level, có thể trả thông báo chung mà không tiết lộ lý do chi tiết cho caller.

## 20. Thông báo lỗi và audit không làm lộ dữ liệu

Thông báo cho client nên đủ để xử lý nhưng không tiết lộ thông tin nội bộ:

~~~json
{
  "error": "access_denied",
  "message": "Bạn không có quyền thực hiện thao tác này.",
  "request_id": "req-7f91"
}
~~~

Không nên trả các thông tin như:

- “Hóa đơn này thuộc tenant Contoso” nếu caller không được biết tenant đó tồn tại.
- Tên hoặc email owner của object bị từ chối.
- Danh sách role nội bộ hoặc policy expression.
- Claim nhạy cảm trong access token.
- Tên bảng, truy vấn, stack trace hoặc đường dẫn nội bộ.

Audit log phía server có thể ghi principal reference, action, resource reference, policy version, decision, reason code, request ID và thời điểm. Không ghi access token, refresh token hoặc secret. Bảo vệ audit log khỏi sửa đổi trái phép và giới hạn người có quyền đọc.

## 21. Cache authorization decision an toàn

Cache có thể cải thiện hiệu năng khi policy engine hoặc nguồn membership ở xa. Tuy nhiên, cache key phải bao gồm các yếu tố ảnh hưởng đến decision, chẳng hạn principal, action, resource, tenant và policy version.

Các rủi ro:

- Dùng chung decision của user A cho user B.
- Cache allow sau khi membership hoặc role bị thu hồi.
- Bỏ tenant khỏi cache key.
- Không invalidation khi owner/resource state thay đổi.
- Cache decision chỉ theo route mà không theo object ID.
- Dùng decision cũ cho thao tác nhạy cảm.

Có thể dùng TTL ngắn, versioned policy, event invalidation hoặc bỏ cache cho thao tác nhạy cảm. Nếu cache miss hoặc policy state không xác định, áp dụng deny-by-default theo policy.

## 22. Bộ kiểm thử âm: xác thực thành công nhưng phải bị từ chối

Kiểm thử authorization cần tập trung vào các trường hợp token hợp lệ nhưng quyền không đủ. Ví dụ ma trận:

| Principal | Token | Resource/action | Kết quả mong đợi |
|---|---|---|---|
| User A | Hợp lệ, invoices.read | Đọc hóa đơn thuộc tenant A | Allow nếu policy cho phép |
| User A | Hợp lệ, invoices.read | Đọc hóa đơn tenant B | Deny |
| User A | Hợp lệ, invoices.read | Hủy hóa đơn | Deny |
| User A | Hợp lệ, invoices.approve | Phê duyệt hóa đơn không được giao | Deny |
| User B | Hợp lệ, cùng role | Đọc tài liệu riêng của User A | Deny nếu không có quan hệ |
| Workload X | Client token hợp lệ | Gọi endpoint chỉ dành cho user | Deny |
| User A | Token hợp lệ | Gọi endpoint admin | Deny nếu không có quyền admin |
| User A | Token hợp lệ | Đọc trường dữ liệu nhạy cảm | Deny hoặc mask theo policy |
| User A | Token hợp lệ | Truy cập resource đã bị thu hồi membership | Deny |
| User A | Token hợp lệ | Gọi endpoint không có policy rõ ràng | Deny |

Nên kiểm thử cả REST, GraphQL, RPC, batch, export, file download và background jobs. Kiểm thử trực tiếp bằng HTTP client, không chỉ kiểm thử giao diện frontend.

## 23. Ví dụ tổng hợp: API từ chối người dùng có token hợp lệ

An đã đăng nhập qua OIDC và nhận access token hợp lệ cho billing-api, có scope invoices.read. An gọi endpoint đọc hóa đơn inv-9002. Resource server xác minh chữ ký, issuer, audience và thời hạn thành công. Principal được ánh xạ thành user-482, tenant northwind.

API tải hóa đơn và thấy bản ghi thuộc tenant contoso. Policy yêu cầu principal và resource cùng tenant, nên PDP trả deny. PEP không trả dữ liệu, ghi audit event với reason code TENANT_MISMATCH và trả 404 theo policy che giấu object.

Nếu An gọi endpoint phê duyệt hóa đơn, scope invoices.read không đủ cho action approve; API trả 403. Nếu An gửi token hết hạn, API trả 401 trước khi chạy authorization policy. Ba tình huống có kết quả khác nhau vì lỗi nằm ở các lớp khác nhau.

## 24. Checklist triển khai authorization tại API

Trước khi đưa API vào production, hãy xác nhận:

- [ ] Token validation và authorization là hai bước riêng.
- [ ] Principal được lấy từ token đã xác minh hoặc context nội bộ có trust boundary rõ ràng.
- [ ] Phân biệt user principal, client/workload principal và delegated actor.
- [ ] Mọi endpoint, method, GraphQL resolver, RPC và batch operation đều có policy.
- [ ] Có kiểm tra function-level và object-level authorization.
- [ ] Scope không được dùng thay cho ownership, tenant hoặc relationship check.
- [ ] Tenant context đến từ nguồn tin cậy; không tin tenant ID do caller tự khai báo.
- [ ] Field nhạy cảm được lọc/mask ở server trước khi trả response.
- [ ] Authorization dùng deny-by-default và xử lý rõ policy/attribute service unavailable.
- [ ] RBAC, ABAC hoặc ReBAC được chọn theo yêu cầu và dùng thuộc tính có nguồn tin cậy.
- [ ] Kiểm tra quyền diễn ra trước khi đọc/trả dữ liệu nhạy cảm hoặc thực hiện side effect.
- [ ] Thao tác nhạy cảm xử lý TOCTOU và race condition.
- [ ] Background job giữ đúng workload hoặc delegated context đã xác minh.
- [ ] 401, 403 và 404 được dùng nhất quán, không làm lộ sự tồn tại của resource.
- [ ] Audit log ghi decision và reason code nhưng không ghi token hoặc bí mật.
- [ ] Cache key chứa principal, action, resource, tenant và policy version khi cần.
- [ ] Có kiểm thử âm với token hợp lệ nhưng sai tenant, sai owner, sai action, thiếu role/scope và truy cập field nhạy cảm.

## 25. Những điểm cần ghi nhớ

- Xác thực thành công chỉ nhận diện principal; authorization vẫn phải quyết định quyền trên từng action và resource.
- Token hợp lệ, đúng issuer và audience không có nghĩa principal được truy cập mọi object.
- Scope thường là quyền ở mức API/resource; cần thêm object-level, tenant-level và field-level checks.
- RBAC, ABAC và ReBAC có thể kết hợp để biểu diễn vai trò, thuộc tính và quan hệ.
- BOLA/IDOR xảy ra khi caller thay object ID và API không kiểm tra quyền trên object thực tế.
- BFLA xảy ra khi endpoint/chức năng nhạy cảm không có enforcement đầy đủ.
- Deny by default: thiếu policy, thiếu thuộc tính hoặc lỗi policy engine không được biến thành allow.
- Không tin user ID, role, tenant hoặc ownership do caller tự gửi.
- 401 dành cho credential không hợp lệ; 403 cho principal đã nhận diện nhưng không đủ quyền; 404 có thể dùng để che giấu resource theo policy.
- Kiểm tra quyền phải bao phủ API, batch, export, file, background job và thao tác bất đồng bộ.
- Cần kiểm thử âm có chủ đích với token hợp lệ nhưng quyền sai.

Khi thiết kế API, hãy kiểm tra riêng hai câu hỏi: token có hợp lệ và principal là ai; sau đó principal có được phép thực hiện action trên resource cụ thể trong tenant và context hiện tại không. Giữ hai quyết định độc lập, thực thi ở server và kiểm thử các trường hợp bị từ chối sẽ ngăn việc một danh tính hợp lệ vô tình trở thành quyền truy cập quá rộng.

