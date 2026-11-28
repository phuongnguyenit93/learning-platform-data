# Authorization at boundary

Authorization at boundary là việc kiểm tra quyền ngay tại ranh giới nơi một chủ thể yêu cầu truy cập tài nguyên hoặc thực hiện hành động. Ranh giới có thể là API gateway, service, handler, message consumer, database, object storage, giao diện quản trị hoặc một hệ thống của đối tác. Mỗi ranh giới cần xác định rõ ai đang yêu cầu, tài nguyên nào bị tác động, hành động gì được thực hiện và điều kiện nào cho phép yêu cầu đó.

Xác thực cho biết chủ thể là ai hoặc bằng chứng danh tính có hợp lệ không. Phân quyền quyết định chủ thể đó được làm gì trên tài nguyên cụ thể. Một token hợp lệ, một kết nối mTLS thành công hoặc một người dùng đã đăng nhập không có nghĩa họ được phép đọc mọi bản ghi hay gọi mọi endpoint. Quyền cần được đánh giá tại nơi có thể bảo vệ tài nguyên và thực thi hành động.

Trong thiết kế bề mặt tấn công, ranh giới phân quyền thường bị bỏ sót khi hệ thống giả định rằng gateway đã kiểm tra một lần, mọi dịch vụ trong mạng nội bộ đều đáng tin, hoặc việc ẩn nút giao diện là đủ để ngăn truy cập. Attacker có thể gọi trực tiếp endpoint, thay ID trong request, gửi message giả, dùng lại token ở audience khác hoặc khai thác một service có quyền cao để hành động thay cho caller. Bài học này trình bày cách xác định ranh giới, thiết kế policy, thực thi quyền nhất quán và kiểm thử các đường truy cập hợp lệ lẫn bị từ chối.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt identification, authentication, authorization và accounting.
- Xác định ranh giới phân quyền trong API, service, queue, database, storage và hệ thống bên thứ ba.
- Mô hình hóa subject, action, resource, context và policy decision.
- Thiết kế quyền tối thiểu theo vai trò, thuộc tính và quan hệ.
- Ngăn các lỗi BOLA/IDOR, function-level authorization, property-level authorization và tenant isolation.
- Bảo vệ giao tiếp service-to-service, tác vụ nền, webhook và luồng bất đồng bộ.
- Xác định điểm thực thi policy, cách xử lý lỗi và vòng đời quyền.
- Xây dựng kiểm thử âm tính, kiểm thử ma trận quyền và giám sát quyết định phân quyền.

## 1. Authorization tại ranh giới là gì?

Authorization tại ranh giới là quyết định có cho phép một yêu cầu cụ thể đi qua một điểm kiểm soát hay không. Quyết định cần dựa trên danh tính đã được xác minh, tài nguyên đích, hành động, ngữ cảnh và policy đang có hiệu lực.

Một quyết định phân quyền đầy đủ cần trả lời:

1. **Subject:** Ai hoặc thành phần nào đang yêu cầu?
2. **Action:** Chủ thể muốn đọc, tạo, sửa, xóa, phê duyệt, xuất hay thực thi điều gì?
3. **Resource:** Tài nguyên cụ thể nào bị tác động?
4. **Context:** Yêu cầu đến từ tenant, môi trường, thiết bị, workflow hoặc trạng thái nào?
5. **Policy:** Quy tắc nào quyết định cho phép hay từ chối?
6. **Enforcement point:** Thành phần nào thực sự ngăn hoặc cho phép hành động?
7. **Evidence:** Hệ thống ghi nhận quyết định bằng cách nào để kiểm toán?

Ví dụ: một nhân viên đã đăng nhập muốn xem hóa đơn INV-2048. Xác thực xác nhận danh tính nhân viên. Authorization phải kiểm tra người đó có quyền xem hóa đơn này, hóa đơn thuộc đúng tổ chức, trạng thái có cho phép truy cập và dữ liệu nào được phép trả về.

Nếu chỉ kiểm tra isAuthenticated=true, hệ thống mới xác minh người dùng có phiên hợp lệ. Nó chưa chứng minh người đó được đọc hóa đơn.

## 2. Phân biệt xác thực và phân quyền

Hai cơ chế liên quan nhưng có nhiệm vụ khác nhau.

| Cơ chế | Câu hỏi | Ví dụ |
|---|---|---|
| Identification | Chủ thể khai danh tính nào? | Request khai user ID hoặc workload ID. |
| Authentication | Bằng chứng có xác minh danh tính đó không? | Session hợp lệ, chữ ký token đúng hoặc mTLS certificate hợp lệ. |
| Authorization | Danh tính này được làm gì trên tài nguyên nào? | User chỉ đọc hóa đơn thuộc tenant của mình. |
| Accounting/Audit | Hành động nào đã xảy ra và bởi ai? | Ghi actor, action, resource, decision và thời điểm. |

Authentication có thể được thực hiện ở gateway hoặc identity provider, nhưng authorization vẫn cần được thực thi tại các ranh giới bảo vệ tài nguyên. Một service nhận token đã xác thực vẫn cần kiểm tra audience, scope, tenant, ownership và hành động cụ thể.

Không dùng thông tin do client tự khai như role=user, tenantId=trusted-company hoặc isOwner=true làm bằng chứng phân quyền. Client có thể thay đổi payload, header, query parameter hoặc request body. Server phải lấy danh tính từ credential đã xác minh và xác định phạm vi tài nguyên từ nguồn đáng tin cậy.

## 3. Lập bản đồ ranh giới phân quyền

Ranh giới phân quyền xuất hiện ở mọi nơi có thể đọc dữ liệu, thay đổi trạng thái, tạo side effect hoặc sử dụng quyền thay mặt chủ thể khác.

Các điểm cần kiểm kê:

- API gateway, reverse proxy và ingress controller.
- Route, controller, handler và resolver trong ứng dụng.
- Microservice, internal API và service mesh.
- Message broker, queue, topic, event consumer và dead-letter queue.
- Database, view, stored procedure, search index và cache.
- Object storage, file download, upload và export job.
- Admin console, support tool, debug endpoint và control plane.
- Cron job, worker, batch job, scheduler và automation.
- Webhook, callback, OAuth integration và API đối tác.
- GraphQL, WebSocket, gRPC và giao thức streaming.
- CI/CD, deployment API, secret manager và KMS.

Sơ đồ minh họa:

~~~mermaid
flowchart LR
    U[User or client] --> G[API gateway]
    G --> A[Application API]
    A --> O[Order service]
    O --> P[Payment service]
    O --> Q[Message broker]
    Q --> W[Background worker]
    O --> D[(Order database)]
    P --> PD[(Payment database)]
    W --> S[Object storage]
    A --> I[Identity provider]
    G -.-> X[Authorization policy]
    O -.-> X
    P -.-> X
    W -.-> X
~~~

Mỗi điểm có mũi tên dữ liệu hoặc quyền cần được hỏi: thành phần nào xác minh subject, thành phần nào kiểm tra action/resource, policy lấy từ đâu và điều gì xảy ra khi không thể đánh giá policy?

Một sơ đồ chỉ có gateway và service là chưa đủ nếu worker hoặc database có thể truy cập trực tiếp. Hãy bao gồm cả đường vận hành, retry, replay, export, recovery và truy cập hỗ trợ.

## 4. Mô hình subject, action, resource và context

Một policy tốt mô tả quyết định bằng các thuộc tính rõ ràng.

- **Subject:** user, service identity, workload, nhóm hoặc principal được ủy quyền.
- **Action:** hành động nghiệp vụ, ví dụ invoice.read, invoice.approve, user.disable.
- **Resource:** đối tượng cụ thể, ví dụ invoice, tenant, bucket, record hoặc deployment.
- **Context:** tenant, môi trường, thời gian, trạng thái workflow, nguồn yêu cầu hoặc mức xác thực.
- **Effect:** allow hoặc deny.
- **Obligations:** điều kiện bổ sung khi cho phép, ví dụ che trường dữ liệu, giới hạn số lượng hoặc ghi audit.

Ví dụ policy mô tả bằng ngôn ngữ tự nhiên:

> Nhân viên có quyền invoice.read chỉ được đọc hóa đơn thuộc tenant đang được cấp; nếu hóa đơn chứa trường tài chính hạn chế, chỉ nhóm Finance mới được xem các trường đó.

Policy không nên chỉ ghi role=user hoặc role=admin mà thiếu tài nguyên và hành động. Role có thể là đầu vào của policy, nhưng không phải toàn bộ quyết định.

## 5. Các mô hình kiểm soát truy cập

### 5.1. RBAC — Role-Based Access Control

RBAC gán quyền cho role, sau đó gán role cho subject. Ví dụ:

- BillingReader: đọc hóa đơn.
- BillingApprover: phê duyệt hóa đơn trong phạm vi được giao.
- SupportAgent: xem thông tin hỗ trợ đã được che.
- PlatformOperator: vận hành hạ tầng theo phạm vi quản trị.

RBAC dễ quản lý khi tổ chức có nhóm chức năng ổn định. Tuy nhiên, role có thể phình to nếu cần biểu diễn mọi tenant, trạng thái và quan hệ. Không nên tạo hàng nghìn role chỉ để mã hóa từng đối tượng.

### 5.2. ABAC — Attribute-Based Access Control

ABAC đánh giá thuộc tính của subject, resource, action và environment.

Ví dụ điều kiện:

- Subject thuộc nhóm Finance.
- Resource thuộc tenant được giao.
- Action là invoice.approve.
- Invoice ở trạng thái pending.
- Request đến từ môi trường production và có mức xác thực phù hợp.

ABAC phù hợp khi quyền phụ thuộc nhiều thuộc tính. Cần quản lý nguồn dữ liệu thuộc tính, độ mới, tính toàn vẹn và cách xử lý thuộc tính bị thiếu.

### 5.3. ReBAC — Relationship-Based Access Control

ReBAC dựa trên quan hệ giữa subject và resource, chẳng hạn chủ sở hữu, thành viên workspace, người được chia sẻ hoặc người quản lý.

Ví dụ:

- Người tạo được đọc bản nháp của mình.
- Thành viên workspace được xem tài liệu trong workspace.
- Người được chia sẻ quyền editor có thể sửa tài liệu cụ thể.
- Người quản lý dự án được phê duyệt thay đổi trong dự án đó.

Quan hệ cần được lưu và kiểm tra ở nguồn đáng tin cậy. Không suy ra quan hệ từ ID do client gửi.

### 5.4. Kết hợp mô hình

Hệ thống thực tế thường kết hợp RBAC, ABAC và ReBAC. Role xác định loại chức năng, thuộc tính giới hạn môi trường và tenant, còn relationship xác định quyền với đối tượng cụ thể.

Không chọn mô hình chỉ vì nó phổ biến. Chọn dựa trên cách quyền phát sinh trong nghiệp vụ, khả năng kiểm toán và khả năng thay đổi policy an toàn.

## 6. Nguyên tắc least privilege và default deny

Least privilege yêu cầu mỗi subject chỉ có quyền tối thiểu cần thiết để hoàn thành nhiệm vụ. Default deny nghĩa là yêu cầu không khớp policy cho phép phải bị từ chối.

Áp dụng:

- Cấp quyền theo hành động nhỏ, không dùng quyền tổng quát nếu không cần.
- Giới hạn theo resource, tenant, project và environment.
- Tách quyền đọc, ghi, phê duyệt, export và quản trị.
- Không cấp quyền production cho workload chỉ phục vụ staging.
- Tách quyền của người vận hành và người phê duyệt.
- Rà soát quyền thừa và quyền không còn owner.
- Đặt thời hạn cho quyền tạm thời.
- Thu hồi quyền khi nhân sự, service hoặc tích hợp ngừng hoạt động.

Ví dụ ma trận:

| Subject | Resource | Allow | Deny |
|---|---|---|---|
| BillingReader | Invoice thuộc tenant được giao | Read summary | Approve, delete, export all |
| BillingApprover | Invoice đang pending trong phạm vi | Approve | Thay đổi payment account |
| SupportAgent | Hồ sơ hỗ trợ | Read masked fields | Xem secret và dữ liệu thanh toán đầy đủ |
| NotificationWorker | Notification topic | Consume | Đọc payment topic, quản trị broker |
| DeploymentAgent | Workload được giao | Deploy version đã duyệt | Đọc customer data, sửa policy toàn cụm |

Không dùng một role nội bộ chung như trusted-service để cho phép mọi hành động. Mạng nội bộ, service account hoặc mTLS chỉ xác định danh tính và kênh; policy vẫn phải giới hạn hành động.

## 7. Đặt enforcement point đúng vị trí

Enforcement point là thành phần thực thi quyết định phân quyền. Một thiết kế thường có:

- **Policy Administration Point (PAP):** nơi quản lý và phê duyệt policy.
- **Policy Decision Point (PDP):** nơi đánh giá yêu cầu theo policy.
- **Policy Enforcement Point (PEP):** nơi chặn hoặc cho phép hành động.
- **Policy Information Point (PIP):** nơi cung cấp thuộc tính và quan hệ cần cho quyết định.

Các thành phần có thể được triển khai tập trung, phân tán hoặc kết hợp. Điều quan trọng là PEP nằm trước hành động có tác động và không thể bị bỏ qua qua một đường khác.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as API PEP
    participant D as Policy PDP
    participant A as Attribute source
    participant R as Protected resource
    C->>P: Request action on resource
    P->>P: Verify authenticated subject
    P->>D: Subject, action, resource, context
    D->>A: Read trusted attributes and relationships
    A-->>D: Attributes
    D-->>P: Allow or deny
    alt Allow
        P->>R: Execute authorized operation
        R-->>P: Result
        P-->>C: Response
    else Deny
        P-->>C: Forbidden response
    end
~~~

Nếu PEP chỉ tồn tại ở gateway, caller có thể bỏ qua gateway bằng cách gọi service trực tiếp nếu mạng hoặc route cho phép. Nếu PEP chỉ nằm trong giao diện, API vẫn có thể bị gọi trực tiếp. Nếu database cho phép nhiều service truy cập bằng một tài khoản quản trị chung, ứng dụng có thể vô tình bỏ qua phạm vi quyền ở tầng dữ liệu.

## 8. Không tin dữ liệu phân quyền do client cung cấp

Client có thể gửi các trường như:

- userId, ownerId, tenantId, accountId.
- role, isAdmin, isApproved.
- resourcePath, bucket, objectKey.
- scope, permission, organization.
- Header nội bộ giả mạo hoặc query parameter thay đổi.

Các trường này chỉ là dữ liệu đầu vào. Server phải:

1. Xác minh credential và lấy subject từ nguồn tin cậy.
2. Xác định tenant và resource từ dữ liệu đã được kiểm soát.
3. Kiểm tra quan hệ giữa subject và resource.
4. Kiểm tra action và trạng thái nghiệp vụ.
5. Chỉ sử dụng các thuộc tính do nguồn được ủy quyền cung cấp.
6. Ghi nhận quyết định và correlation ID phù hợp.

Không cho phép client tự chọn tenant chỉ bằng cách đổi tenantId. Nếu người dùng được tham gia nhiều tenant, hệ thống phải xác minh membership và quyền của họ trong tenant đang chọn.

## 9. Object-level authorization: BOLA và IDOR

Broken Object Level Authorization (BOLA) xảy ra khi ứng dụng xác thực người dùng nhưng không kiểm tra họ có quyền với đối tượng cụ thể hay không. IDOR là một dạng lỗi truy cập đối tượng trực tiếp, thường xuất hiện khi thay ID trong URL hoặc request.

Ví dụ:

~~~http
GET /api/invoices/2048
Authorization: Bearer <user-token>
~~~

Nếu ứng dụng chỉ kiểm tra token hợp lệ rồi truy vấn invoice 2048, người dùng có thể đổi ID sang hóa đơn của người khác.

Kiểm soát đúng cần ràng buộc truy vấn với subject và tenant:

~~~sql
SELECT invoice_id, amount, status
FROM invoices
WHERE invoice_id = :requested_invoice_id
  AND tenant_id = :authorized_tenant_id;
~~~

authorized_tenant_id phải đến từ context đã được xác minh và policy, không phải giá trị tùy ý do client gửi. Nếu có quan hệ owner hoặc sharing, truy vấn hoặc lớp domain cần xác minh quan hệ đó.

Kiểm thử phải dùng ít nhất hai subject và hai resource thuộc phạm vi khác nhau. Kiểm tra cả read, update, delete, export, attachment, history và nested resource.

## 10. Function-level authorization

Broken Function Level Authorization xảy ra khi người dùng có thể gọi chức năng vượt quá quyền của mình. Ví dụ user thông thường gọi endpoint quản trị, thay HTTP method hoặc gửi request trực tiếp dù giao diện không hiển thị chức năng.

Rà soát:

- Admin route và endpoint nội bộ.
- Chức năng approve, refund, disable, delete, export và impersonate.
- HTTP method khác nhau trên cùng resource.
- Bulk operation và batch endpoint.
- API version cũ hoặc route legacy.
- GraphQL mutation và resolver.
- Endpoint debug, support và maintenance.
- Tác vụ được gọi qua queue hoặc job API.

Mỗi function cần policy riêng theo action và resource. Không dùng một middleware xác thực chung rồi giả định mọi route đều có quyền giống nhau.

Ví dụ một user được xem hóa đơn không đồng nghĩa họ có quyền hoàn tiền. Một support agent có thể xem trạng thái giao dịch nhưng không được thay đổi tài khoản nhận tiền.

## 11. Property-level authorization và giảm dữ liệu trả về

Một chủ thể có thể được phép đọc một object nhưng chỉ được xem một số trường. Nếu API trả toàn bộ object rồi dựa vào giao diện để ẩn field, dữ liệu nhạy cảm vẫn đã được gửi tới client.

Cần kiểm tra quyền theo thuộc tính:

- Hồ sơ người dùng: tên hiển thị, email, số điện thoại, giấy tờ.
- Hóa đơn: tổng tiền, thông tin thanh toán, ghi chú nội bộ.
- Đơn hàng: địa chỉ, dữ liệu khách hàng, trạng thái nội bộ.
- Nhân sự: lương, đánh giá, thông tin cá nhân.
- Tài nguyên cloud: secret reference, policy, owner và audit metadata.

Dùng response DTO hoặc projection theo quyền. Không serialize trực tiếp entity có nhiều trường nhạy cảm. Với update, chỉ cho phép sửa field được policy và nghiệp vụ cho phép; kiểm tra mass assignment và over-posting.

Ví dụ: SupportAgent được xem bốn trường trạng thái đơn hàng nhưng không được đọc token thanh toán, địa chỉ đầy đủ hoặc ghi chú nội bộ. API cần tạo response đã lọc tại server.

## 12. Tenant isolation

Trong hệ thống multi-tenant, tenant là ranh giới bảo mật quan trọng. Lỗi thường xuất hiện khi tenant context bị lấy từ request không tin cậy, bị mất trong background job hoặc không được truyền qua cache và storage.

Kiểm soát:

- Xác định tenant từ membership đã xác thực hoặc workload context được cấp.
- Gắn tenant constraint vào mọi truy vấn dữ liệu thuộc tenant.
- Kiểm tra tenant khi đọc object storage, cache, search index và file export.
- Không dùng cache key thiếu tenant khi dữ liệu phụ thuộc tenant.
- Gắn tenant vào event và kiểm tra lại ở consumer.
- Không tin tenant ID trong message nếu producer không được xác thực.
- Kiểm thử cross-tenant read, write, delete, search và export.
- Rà soát admin/support access xuyên tenant và ghi audit đầy đủ.

Một truy vấn database thiếu tenant predicate có thể làm lộ dữ liệu dù API đã xác thực đúng user. Cần xác định enforcement ở tầng service, data access và database policy phù hợp với kiến trúc.

## 13. Authorization cho service-to-service

Mỗi workload cần identity riêng. Bên nhận xác minh caller, audience, issuer và credential trước khi áp dụng policy.

Cần phân biệt:

- Workload identity: service nào đang gọi.
- User identity: hành động được thực hiện thay mặt người dùng nào.
- Delegation: workload được ủy quyền thực hiện hành động trong phạm vi nào.
- Service permission: quyền riêng của workload trên resource.

Không chuyển tiếp một token rộng qua mọi service. Nếu cần delegation, token cần audience cụ thể, scope hẹp, thời hạn ngắn và thể hiện actor/subject rõ ràng.

Ví dụ: Order Service có quyền tạo payment request nhưng không có quyền đọc private key của Payment Service hoặc sửa cấu hình thanh toán. Payment Service vẫn kiểm tra trạng thái đơn hàng, tenant và giới hạn nghiệp vụ.

## 14. Authorization cho queue, event và background job

Luồng bất đồng bộ có thể làm mất context người dùng hoặc chạy sau khi quyền đã bị thu hồi. Không được coi message là đáng tin chỉ vì nó đến từ broker nội bộ.

Mỗi message hoặc job cần có:

- Producer identity đã xác minh.
- Event type và resource reference.
- Tenant context lấy từ nguồn tin cậy.
- Actor hoặc initiating subject nếu có hành động thay mặt người dùng.
- Correlation ID và timestamp phù hợp.
- Chữ ký/MAC hoặc cơ chế provenance khi threat model yêu cầu.
- Quy tắc kiểm tra quyền tại consumer.

Consumer phải xác minh producer và policy trước khi thực hiện side effect. Nếu job kéo dài, quyền có thể đã thay đổi kể từ lúc enqueue; cần xác định quyết định được chốt tại thời điểm enqueue hay đánh giá lại khi thực thi. Với thao tác nhạy cảm, thường cần kiểm tra lại quyền và trạng thái nghiệp vụ ngay trước khi hành động.

Không cấp quyền đọc toàn bộ topic cho một worker chỉ vì worker cần một loại event. Giới hạn topic, subscription, action và resource scope.

## 15. Authorization cho file, object storage và export

File thường bị bỏ sót vì endpoint download được tạo tự động hoặc sử dụng URL trực tiếp.

Rà soát:

- Quyền upload theo tenant và loại tài liệu.
- Quyền đọc, preview, download, share và delete.
- Signed URL có thời hạn, scope và resource cụ thể.
- Khả năng đổi object key hoặc path để đọc file người khác.
- Quyền truy cập thumbnail, rendition, version và attachment.
- Export hàng loạt và job tạo archive.
- Metadata của object và quyền truy cập public ACL.
- Quyền của support tool và admin console.

Signed URL là bearer capability: ai có URL trong thời hạn có thể dùng theo quyền được gắn. Không để URL có thời hạn quá dài hoặc cho phép truy cập một prefix rộng nếu chỉ cần một object. Không ghi signed URL nguyên vẹn vào log hoặc ticket.

Khi quyền bị thu hồi, cân nhắc cách vô hiệu hóa URL đã phát hành, ví dụ giới hạn TTL ngắn, kiểm tra qua proxy hoặc thay đổi object access policy theo khả năng nền tảng.

## 16. Authorization trong GraphQL, WebSocket và API phức tạp

GraphQL có thể có một endpoint nhưng nhiều query, mutation và nested resolver. Kiểm tra quyền ở endpoint duy nhất là chưa đủ.

- Xác minh quyền ở resolver hoặc service layer cho từng object/action.
- Kiểm tra nested relationship và field-level access.
- Giới hạn depth, complexity và batch size để giảm lạm dụng.
- Kiểm tra alias và query batching không vượt rate limit.
- Không trả field nhạy cảm chỉ vì parent object được phép đọc.

WebSocket và streaming có kết nối kéo dài. Cần xác minh lúc handshake, kiểm tra quyền với từng subscription/channel và xử lý token expiry, role change hoặc session revoke trong suốt vòng đời kết nối. Không giả định quyền lúc mở socket luôn còn hợp lệ đến khi đóng.

Với gRPC, kiểm tra authorization theo method và resource, không chỉ theo service name. Với API version cũ, bảo đảm policy không bị bỏ sót sau khi thêm route mới.

## 17. Confused deputy và quyền được ủy quyền

Confused deputy xảy ra khi một thành phần có quyền cao thực hiện yêu cầu thay cho chủ thể có quyền thấp mà không kiểm tra quyền ban đầu. Service trung gian có thể vô tình dùng credential của mình để truy cập dữ liệu hoặc thao tác mà caller không được phép.

Ví dụ: một Export Service có quyền đọc toàn bộ dữ liệu để tạo báo cáo. Người dùng gửi yêu cầu export với tenantId do họ tự chọn. Nếu service tin tenant ID và dùng quyền rộng của chính nó, user có thể xuất dữ liệu tenant khác.

Kiểm soát:

- Gắn actor/subject ban đầu với yêu cầu.
- Xác minh quyền của caller trước khi dùng quyền service.
- Ràng buộc resource và tenant theo policy đã xác minh.
- Giới hạn scope của credential service.
- Kiểm tra audience và delegation chain.
- Không nhận arbitrary URL, object key hoặc resource ID mà không xác minh.
- Ghi audit cả caller ban đầu và workload thực hiện.

Một service có quyền rộng cần có policy bảo vệ rõ hơn vì nó có thể trở thành đường nâng quyền.

## 18. Policy conflict, deny và xử lý lỗi

Policy có thể có nhiều rule cùng khớp. Cần quy định cách xử lý xung đột rõ ràng và kiểm thử.

Một nguyên tắc phổ biến:

- Default deny nếu không có rule allow rõ ràng.
- Deny ưu tiên khi có rule từ chối bắt buộc.
- Rule allow chỉ áp dụng khi mọi điều kiện liên quan đều được xác minh.
- Thuộc tính thiếu, lỗi nguồn dữ liệu hoặc policy không đọc được phải có hành vi an toàn.
- Không fallback sang quyền mặc định rộng khi PDP lỗi.

Ví dụ logic:

~~~text
if subject is not authenticated:
    deny
if resource or action is unknown:
    deny
if required attributes cannot be verified:
    deny
if an explicit deny rule matches:
    deny
if an allow rule matches all required conditions:
    allow
otherwise:
    deny
~~~

Không để exception trong policy engine bị biến thành allow. Với thao tác ít nhạy cảm, hệ thống có thể dùng cache decision đã được kiểm soát trong một khoảng ngắn; với thao tác nhạy cảm hoặc có thể gây thiệt hại lớn, cần xác định rõ khi PDP không sẵn sàng thì yêu cầu bị từ chối.

## 19. Cache, thu hồi quyền và race condition

Authorization decision có thể được cache để giảm độ trễ, nhưng cache có thể giữ quyền cũ sau khi user bị disable, tenant membership bị thu hồi hoặc resource đổi owner.

Cache key cần bao gồm mọi thuộc tính ảnh hưởng đến quyết định, chẳng hạn subject, action, resource, tenant, policy version và context liên quan. TTL phải phù hợp với mức rủi ro. Có cơ chế invalidation hoặc versioning khi policy/relationship thay đổi.

Race condition có thể xảy ra khi quyền được kiểm tra rồi trạng thái resource thay đổi trước khi thao tác hoàn tất (TOCTOU). Với thao tác nhạy cảm:

- Kiểm tra policy và trạng thái trong cùng transaction khi có thể.
- Dùng optimistic concurrency hoặc row-level lock phù hợp.
- Xác minh lại state transition trước khi commit.
- Không dựa vào quyết định cũ nếu resource ownership vừa thay đổi.
- Đảm bảo retry không biến thao tác bị từ chối thành thao tác được phép.

Ví dụ: một hóa đơn được kiểm tra là pending, nhưng một người khác đã phê duyệt trước khi request đầu tiên commit. Hệ thống cần bảo đảm chỉ một transition hợp lệ được thực hiện.

## 20. Bảo vệ quyền quản trị và truy cập hỗ trợ

Admin console và support tool thường có quyền rộng, đôi khi truy cập nhiều tenant. Chúng cần được xem là ranh giới có tác động cao.

Áp dụng:

- MFA và xác thực tăng cường cho thao tác nhạy cảm.
- Role tách biệt giữa read-only, operator, approver và security administrator.
- Just-in-time access và quyền có thời hạn.
- Phê duyệt nhiều bên cho thao tác có tác động lớn.
- Giới hạn tenant/resource theo ticket hoặc nhiệm vụ.
- Mask dữ liệu khi support không cần xem giá trị đầy đủ.
- Ghi audit cho impersonation, export, reset, disable và thay đổi policy.
- Có quy trình break-glass, thời hạn, owner và hậu kiểm.

Impersonation cần hiển thị rõ actor hỗ trợ và user được đại diện. Không ghi mọi hành động dưới danh tính user bị impersonate mà làm mất danh tính nhân viên thực hiện.

## 21. Kiểm thử authorization

Kiểm thử cần xác minh cả allow và deny. Một test chỉ chứng minh user hợp lệ có thể đọc dữ liệu của mình chưa chứng minh họ không thể đọc dữ liệu của người khác.

### 21.1. Ma trận subject-resource-action

Tạo ma trận cho các vai trò và resource chính:

| Subject | Resource | Action | Kết quả mong đợi |
|---|---|---|---|
| Owner | Resource của mình | Read/update | Allow theo policy |
| Owner | Resource của người khác | Read/update | Deny |
| Viewer | Resource được chia sẻ | Read | Allow |
| Viewer | Resource được chia sẻ | Delete | Deny |
| Support | Ticket được giao | Read masked data | Allow |
| Support | Payment credential | Read | Deny |
| Worker A | Topic A | Consume | Allow |
| Worker A | Topic B | Consume | Deny |
| Tenant A user | Tenant B object | Export | Deny |
| Anonymous | Admin endpoint | Execute | Deny |

### 21.2. Các lớp kiểm thử

- Authentication failure: thiếu, sai, hết hạn hoặc bị thu hồi credential.
- Object-level: đổi ID, owner, tenant, parent ID hoặc object path.
- Function-level: gọi method hoặc endpoint ngoài quyền.
- Property-level: yêu cầu field nhạy cảm hoặc gửi field không được phép sửa.
- Tenant isolation: truy cập chéo tenant qua API, cache, search và export.
- Service identity: caller giả, token sai audience hoặc scope quá rộng.
- Async: message giả, replay, tenant context sai hoặc quyền bị thu hồi trước khi job chạy.
- Admin/support: impersonation, bulk export và break-glass.
- Policy error: PDP timeout, attribute missing, policy version mismatch.
- Concurrency: ownership/state thay đổi giữa kiểm tra và commit.

Dùng test account và dữ liệu giả lập trong môi trường được duyệt. Không thử thay đổi quyền production hoặc truy cập dữ liệu khách hàng thật khi chưa có phạm vi kiểm thử rõ ràng.

## 22. Giám sát và audit authorization

Log cần giúp trả lời:

- Ai hoặc workload nào đã yêu cầu?
- Hành động nào được yêu cầu?
- Tài nguyên và tenant nào bị tác động?
- Policy version hoặc rule nào được đánh giá?
- Quyết định allow/deny và lý do phân loại là gì?
- Hành động thực tế có thành công không?
- Correlation ID nào nối các service?

Theo dõi:

- Tăng đột biến deny hoặc access denied theo user, service, endpoint.
- Một subject truy cập nhiều resource hoặc tenant không thuộc baseline.
- Lần đầu gọi action quản trị hoặc export.
- Thay đổi role, group, relationship và policy.
- PDP lỗi, attribute source lỗi hoặc cache decision cũ.
- Workload gọi endpoint mới hoặc resource ngoài scope.
- Impersonation và break-glass session.
- Job chạy sau khi quyền initiating subject đã bị thu hồi.

Không ghi access token, password, private data hoặc payload đầy đủ vào audit log. Resource identifier cần được xử lý theo chính sách dữ liệu. Log phải có integrity protection, retention và quyền truy cập phù hợp.

## 23. Quy trình rà soát Authorization at boundary

Khi rà soát một dịch vụ hoặc luồng dữ liệu:

1. Xác định tài nguyên cần bảo vệ và tác động của từng hành động.
2. Vẽ mọi ranh giới từ client đến service, queue, database, storage và vendor.
3. Liệt kê subject, workload identity, role, relationship và tenant context.
4. Ghi rõ action và resource cho từng API, method, resolver, job và event.
5. Xác định PDP, PEP, PIP và nguồn policy.
6. Kiểm tra enforcement ở service sở hữu tài nguyên và các đường truy cập trực tiếp.
7. Rà soát object-level, function-level, property-level và tenant isolation.
8. Kiểm tra delegation, confused deputy, service token và audience.
9. Rà soát cache, revocation, race condition và xử lý PDP lỗi.
10. Kiểm thử ma trận allow/deny và các đường truy cập thay thế.
11. Kiểm tra audit, alert và quy trình cấp/thu hồi quyền.
12. Ghi finding, owner, mức ưu tiên, thời hạn và bằng chứng retest.
13. Cập nhật sơ đồ và policy khi endpoint, resource hoặc service thay đổi.

### Bảng bằng chứng

| Hạng mục | Câu hỏi | Bằng chứng |
|---|---|---|
| Boundary inventory | Đã liệt kê mọi điểm thực thi chưa? | Data flow và endpoint inventory. |
| Identity | Subject được xác minh thế nào? | Token/certificate validation và workload identity. |
| Policy model | Quyền mô tả theo subject/action/resource/context chưa? | Policy và role/relationship model. |
| Enforcement | Có thể bỏ qua PEP không? | Route map, network path và direct-call tests. |
| Object access | Có kiểm tra owner và tenant không? | Query constraints và BOLA tests. |
| Function access | Mỗi action có policy phù hợp không? | Endpoint matrix và negative tests. |
| Property access | Field nhạy cảm có được lọc ở server không? | DTO/projection và field-level tests. |
| Async | Consumer xác minh producer và context không? | Queue ACL, event schema và consumer tests. |
| Delegation | Actor ban đầu có được giữ lại không? | Delegation claims và audit record. |
| Failure mode | PDP lỗi có dẫn đến allow không? | Fault injection và deny tests. |
| Lifecycle | Quyền cũ được thu hồi thế nào? | Access review, revoke record và cache invalidation. |
| Monitoring | Quyết định truy cập có thể truy vết không? | Audit events, alerts và correlation. |

## 24. Tình huống thực hành

Một nền tảng quản lý tài liệu phục vụ nhiều tenant. API Gateway xác thực token và chuyển request tới Document Service. Document Service có quyền đọc mọi object trong storage. Endpoint GET /documents/{id} chỉ kiểm tra người dùng đã đăng nhập. Background Export Worker nhận message có tenantId và danh sách document ID từ queue rồi tạo file ZIP.

Một khách hàng báo rằng họ tải được tài liệu của tenant khác sau khi thay ID trong URL. Nhóm vận hành cũng phát hiện Export Worker có thể tạo archive từ bất kỳ object key nào.

Hãy phân tích:

1. Các ranh giới phân quyền nằm ở gateway, Document Service, database, storage, broker và Export Worker như thế nào?
2. Vì sao xác thực tại gateway chưa đủ để bảo vệ document object?
3. Những kiểm tra nào cần có cho object-level và tenant-level authorization?
4. Document Service nên giới hạn quyền storage của mình ra sao?
5. Export Worker cần xác minh producer, initiating subject, tenant và từng document như thế nào?
6. Nếu user bị thu hồi membership sau khi enqueue export, job có được tiếp tục không? Policy cần quyết định ra sao?
7. Cache key và signed URL có thể làm quyền cũ tồn tại như thế nào?
8. Cần kiểm thử negative case và ghi audit gì trước khi triển khai sửa lỗi?

Một hướng xử lý phù hợp là lấy tenant từ membership đã xác minh, kiểm tra quan hệ của user với từng document ở Document Service, giới hạn query và storage access theo tenant, ràng buộc message với producer identity và actor ban đầu, kiểm tra lại quyền trước khi tạo archive, giới hạn signed URL theo object và TTL, đồng thời ghi audit cả người yêu cầu lẫn workload thực hiện. Các kiểm thử phải chứng minh user tenant A không thể đọc, sửa, xóa hoặc export tài liệu tenant B.

## 25. Những sai lầm thường gặp

**Chỉ kiểm tra đăng nhập.** User hợp lệ vẫn có thể truy cập resource không thuộc quyền. Kiểm tra action và resource tại điểm thực thi.

**Chỉ ẩn nút trên giao diện.** Endpoint vẫn có thể được gọi trực tiếp. Enforce policy ở server.

**Tin tenant ID hoặc owner ID từ client.** Client có thể thay đổi giá trị. Xác định context từ nguồn tin cậy và kiểm tra relationship.

**Chỉ phân quyền ở gateway.** Service có thể bị gọi qua route khác hoặc nội bộ. Bảo vệ tại service sở hữu resource.

**Role quá rộng.** Một role admin hoặc internal-service dễ tạo quyền thừa. Giới hạn theo action, resource, tenant và context.

**Không kiểm tra field-level.** API có thể trả dữ liệu nhạy cảm trong object dù người dùng chỉ cần một phần. Lọc response ở server.

**Tin message trong queue.** Consumer có thể bị lợi dụng qua producer bị xâm phạm hoặc message giả. Xác minh nguồn và policy tại consumer.

**Dùng service credential thay quyền người dùng.** Service có thể trở thành confused deputy. Giữ actor context và giới hạn delegation.

**Cache quyền quá lâu.** Quyền đã thu hồi vẫn có thể được chấp nhận. Có TTL, version và invalidation phù hợp.

**Fail-open khi policy engine lỗi.** Yêu cầu không đánh giá được vẫn được phép. Dùng default deny cho thao tác cần bảo vệ.

**Không kiểm thử đường phụ.** Export, download, nested resource và background job có thể bỏ qua policy chính. Kiểm thử mọi đường đi có tác động.

## 26. Tiêu chí hoàn thành

Một hệ thống có authorization tại ranh giới tốt khi có thể chứng minh:

- Các ranh giới phân quyền từ client đến data store và worker đã được kiểm kê.
- Subject được xác minh bằng identity đáng tin cậy.
- Policy mô tả rõ subject, action, resource và context.
- Mỗi hành động nhạy cảm được bảo vệ tại enforcement point không thể bỏ qua.
- Quyền tuân thủ least privilege và default deny.
- Object-level, function-level, property-level và tenant-level access được kiểm soát.
- Service-to-service, queue, webhook và background job xác minh actor và producer.
- Delegation không tạo confused deputy hoặc quyền vượt scope.
- PDP lỗi, thuộc tính thiếu, cache cũ và race condition có hành vi an toàn.
- Quyền quản trị, support và impersonation được kiểm soát và audit.
- Kiểm thử bao gồm allow, deny, cross-tenant, direct-call và async path.
- Log cho phép truy vết quyết định mà không làm lộ credential hoặc dữ liệu nhạy cảm.
- Có quy trình review, rotation, revoke và cập nhật policy khi hệ thống thay đổi.

Nếu một service không thể giải thích vì sao caller được phép thực hiện một action trên resource cụ thể, hoặc có một đường truy cập khác bỏ qua enforcement point, đó là khoảng trống phân quyền cần được xử lý.

## Thuật ngữ cần nhớ

- **Authorization:** quyết định chủ thể có được phép thực hiện hành động trên tài nguyên hay không.
- **PEP:** điểm thực thi policy, nơi cho phép hoặc từ chối yêu cầu.
- **PDP:** điểm quyết định policy dựa trên subject, action, resource và context.
- **PAP:** nơi quản lý và phê duyệt policy.
- **PIP:** nguồn cung cấp thuộc tính và quan hệ cho quyết định.
- **RBAC:** kiểm soát truy cập dựa trên role.
- **ABAC:** kiểm soát truy cập dựa trên thuộc tính.
- **ReBAC:** kiểm soát truy cập dựa trên quan hệ.
- **BOLA:** lỗi phân quyền ở cấp đối tượng.
- **IDOR:** truy cập đối tượng trực tiếp nhưng thiếu kiểm tra quyền.
- **Tenant isolation:** cô lập dữ liệu và hành động giữa các tenant.
- **Least privilege:** chỉ cấp quyền tối thiểu cần thiết.
- **Default deny:** mặc định từ chối khi không có policy cho phép rõ ràng.
- **Confused deputy:** thành phần có quyền cao bị lợi dụng để thực hiện hành động thay cho caller không đủ quyền.
- **TOCTOU:** lỗi do trạng thái thay đổi giữa thời điểm kiểm tra và thời điểm sử dụng.
- **Delegation:** ủy quyền một chủ thể thực hiện hành động trong phạm vi xác định thay mặt chủ thể khác.

