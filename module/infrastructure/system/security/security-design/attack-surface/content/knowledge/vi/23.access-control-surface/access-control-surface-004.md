# Object identifier: kiểm soát định danh đối tượng trong bề mặt truy cập

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của object identifier trong API và ứng dụng.
- Phân biệt định danh đối tượng với bằng chứng xác thực và quyền truy cập.
- Nhận diện rủi ro IDOR và Broken Object Level Authorization (BOLA).
- Phân tích đường truy cập đối tượng qua URL, query, request body, GraphQL, file và tác vụ bất đồng bộ.
- Thiết kế kiểm tra quyền ở phía server dựa trên actor, object, action và context.
- Áp dụng kiểm soát tenant, ownership, relationship và property-level access.
- Lựa chọn identifier phù hợp mà không dựa vào độ khó đoán như một biện pháp authorization.
- Xây dựng test matrix và bằng chứng kiểm chứng object-level authorization.

## 2. Object identifier là gì?

### 2.1. Khái niệm

Object identifier là giá trị dùng để tham chiếu một đối tượng trong hệ thống. Đối tượng có thể là:

- Hồ sơ người dùng.
- Đơn hàng hoặc giao dịch.
- Tài khoản thanh toán.
- Hóa đơn.
- Tệp hoặc tài liệu.
- Ticket hỗ trợ.
- Bản ghi y tế hoặc hồ sơ khách hàng.
- Workspace, project hoặc tenant.
- Báo cáo, export hoặc tác vụ nền.

Identifier có thể xuất hiện trong:

- URL path, ví dụ /orders/12345.
- Query parameter, ví dụ ?accountId=abc.
- Request body, ví dụ orderId hoặc ownerId.
- GraphQL argument.
- Message queue payload.
- Webhook event.
- File name hoặc object storage key.
- Reference trong email, notification hoặc link chia sẻ.

Identifier giúp hệ thống tìm đúng đối tượng. Nó không tự chứng minh người gửi request có quyền đọc, sửa hoặc xóa đối tượng đó.

### 2.2. Các dạng identifier

| Dạng | Ví dụ minh họa | Đặc điểm |
|---|---|---|
| Số tuần tự | 1001, 1002 | Dễ tham chiếu, có thể dễ đoán |
| UUID | 6f9619ff-8b86-d011-b42d-00cf4fc964ff | Không tuần tự, thuận tiện phân tán |
| Opaque token | obj_7Kx9... | Không biểu lộ trực tiếp cấu trúc nội bộ |
| Natural key | email, invoice number | Có ý nghĩa nghiệp vụ, có thể lộ thông tin |
| Composite key | tenant + object ID | Kết hợp phạm vi và định danh |
| Scoped reference | workspace/project/object | Biểu diễn quan hệ phân cấp |

Dạng identifier có thể ảnh hưởng khả năng enumeration, privacy và vận hành. Tuy nhiên, UUID hoặc opaque ID không thay thế kiểm tra quyền ở phía server.

### 2.3. Phân biệt identifier, authentication và authorization

- **Identifier:** đối tượng nào đang được tham chiếu?
- **Authentication:** request được gửi bởi ai hoặc principal nào?
- **Authorization:** principal đó có được phép thực hiện action trên object trong context hiện tại không?

Ví dụ, người dùng A đã đăng nhập và gửi request tới /orders/9001. Hệ thống xác thực thành công người dùng A. Sau đó service vẫn phải xác minh đơn hàng 9001 thuộc phạm vi mà A được phép truy cập.

### 2.4. IDOR và BOLA

**Insecure Direct Object Reference (IDOR)** xảy ra khi ứng dụng dùng identifier do client cung cấp để truy cập object nhưng thiếu kiểm tra quyền tương ứng.

**Broken Object Level Authorization (BOLA)** là lỗi authorization ở cấp đối tượng trong API: người dùng đã xác thực có thể truy cập object ngoài phạm vi được phép bằng cách thay đổi hoặc cung cấp một object identifier khác.

Hai thuật ngữ thường mô tả cùng nhóm vấn đề. BOLA nhấn mạnh việc API phải kiểm tra quyền trên từng object, kể cả khi authentication và function-level access đã hoạt động.

## 3. Bối cảnh ví dụ

### 3.1. Nền tảng giả định

Công ty ShopFlow vận hành ứng dụng bán hàng nhiều tenant. Mỗi tenant có người mua, nhân viên hỗ trợ và quản trị viên. API cung cấp:

- Order API để xem và cập nhật đơn hàng.
- Customer API để quản lý hồ sơ.
- Invoice API để tải hóa đơn.
- File API để truy cập chứng từ.
- Admin API để xử lý hoàn tiền.
- Export service để tạo báo cáo.
- Notification service gửi link theo dõi đơn.

Các đối tượng được định danh bằng số tuần tự. API xác thực token và kiểm tra người dùng đã đăng nhập, nhưng một số route truy vấn object trực tiếp theo ID mà chưa ràng buộc tenant hoặc ownership.

### 3.2. Sơ đồ luồng truy cập đối tượng

~~~mermaid
flowchart TD
    U[Authenticated user] --> API[API gateway]
    API --> AUTH[Identity validation]
    AUTH --> SVC[Application service]
    SVC --> ID[Resolve object identifier]
    ID --> POLICY[Object authorization policy]
    POLICY -->|Allow| DATA[(Object data)]
    POLICY -->|Deny| DENY[Access denied]
    DATA --> RESP[Filtered response]
    RESP --> U
~~~

Kiểm tra quyền phải diễn ra sau khi xác định actor và object, trước khi đọc hoặc thay đổi dữ liệu. Với thao tác nhạy cảm, cần đánh giá cả action và context như tenant, trạng thái đơn hàng hoặc quan hệ hỗ trợ.

### 3.3. Mục tiêu bảo mật

- Người dùng chỉ truy cập object trong phạm vi được phép.
- Tenant A không đọc hoặc sửa object của tenant B.
- Nhân viên hỗ trợ chỉ truy cập hồ sơ theo nhiệm vụ được giao.
- Identifier không thể được dùng để bỏ qua authorization.
- API list, search, export và download tuân theo cùng policy.
- Response không làm lộ sự tồn tại hoặc dữ liệu của object ngoài quyền.
- Log có đủ bằng chứng điều tra mà không ghi payload nhạy cảm không cần thiết.

## 4. Bước 1 — Kiểm kê object và identifier

### 4.1. Lập object inventory

| Object type | Identifier | Owner hoặc scope | Dữ liệu nhạy cảm |
|---|---|---|---|
| Order | orderId | customerId, tenantId | Địa chỉ, sản phẩm, trạng thái thanh toán |
| Customer | customerId | tenantId | Tên, email, số điện thoại |
| Invoice | invoiceId | orderId, tenantId | Thông tin thanh toán và thuế |
| Payment | paymentId | orderId, merchantId | Trạng thái và reference thanh toán |
| File | fileId / object key | ownerId, tenantId | Chứng từ và tài liệu |
| Export job | jobId | requesterId, tenantId | Tập dữ liệu tổng hợp |
| Support ticket | ticketId | assignedTeam, tenantId | Nội dung trao đổi |
| Workspace | workspaceId | organizationId | Thành viên và cấu hình |

Inventory cần ghi thêm:

- Object type và identifier format.
- Quan hệ ownership và tenant.
- Các action được hỗ trợ.
- API route hoặc event tham chiếu object.
- Data classification.
- Policy và role liên quan.
- Owner của service.
- Bằng chứng kiểm thử.

### 4.2. Tìm tất cả vị trí nhận identifier

Kiểm tra:

- Path parameter.
- Query parameter.
- JSON body.
- Header tùy chỉnh.
- GraphQL variable và nested resolver.
- WebSocket message.
- Queue message và scheduled job.
- Webhook payload.
- File name, storage key và signed URL.
- Export/download reference.
- Email hoặc notification link.

Không chỉ kiểm tra route đọc object. Một endpoint cập nhật, xóa, bulk action hoặc tạo export cũng có thể nhận identifier.

### 4.3. Phân loại identifier theo nguồn

| Nguồn | Ví dụ | Kiểm soát cần xem |
|---|---|---|
| Client supplied | orderId trong request | Authorization và validation |
| Server generated | ID sau khi tạo object | Gắn owner và tenant từ context đáng tin cậy |
| Token claim | tenantId hoặc subject | Validate issuer, audience và claim |
| Relationship derived | customerId từ order | Kiểm tra quan hệ ở server |
| External reference | Vendor transaction ID | Mapping và scope riêng |
| Temporary reference | Download token | Expiry, purpose và binding |

Không dùng một trường do client gửi để xác định tenant hoặc owner nếu server có thể suy ra quan hệ đó từ identity và dữ liệu đã xác minh.

## 5. Bước 2 — Xác định rủi ro và attack path

### 5.1. Đọc object ngoài ownership

1. Người dùng A đăng nhập hợp lệ.
2. API nhận orderId từ URL.
3. Service truy vấn đơn hàng chỉ theo orderId.
4. Service không xác minh customerId hoặc tenantId.
5. Response có thể chứa dữ liệu đơn hàng của người dùng B.

Nguyên nhân là truy vấn object không gắn với phạm vi quyền của actor. Chỉ kiểm tra token hợp lệ không giải quyết được lỗi này.

### 5.2. Thay đổi identifier trong request cập nhật

1. Người dùng có quyền cập nhật hồ sơ của chính mình.
2. API nhận customerId trong request body.
3. Service sử dụng ID do client gửi để chọn object.
4. Authorization chỉ kiểm tra role chung như authenticated-user.
5. Request có thể thay đổi hồ sơ của người khác.

Cần xác định actor từ security context và kiểm tra quyền đối với object được resolve từ dữ liệu server-side.

### 5.3. Truy cập object lồng nhau

Một endpoint có thể có dạng /accounts/{accountId}/invoices/{invoiceId}. Kiểm tra accountId mà không xác minh invoiceId thuộc account đó có thể tạo lỗi relationship authorization.

Cần xác minh cả hai điều kiện:

- Actor được phép truy cập account.
- Invoice được liên kết với account đó và action được phép.

### 5.4. BOLA trong API list và search

Một endpoint list có thể trả dữ liệu vượt tenant nếu filter tenant do client điều khiển hoặc truy vấn không gắn principal scope. Kiểm tra quyền trên endpoint detail nhưng bỏ sót list/search vẫn có thể làm lộ nhiều object.

### 5.5. File và object storage

Một file ID có thể trỏ tới object storage key. Nếu API chỉ kiểm tra file ID tồn tại rồi tạo signed URL, người dùng có thể tải tài liệu của người khác.

Cần authorization trước khi phát hành signed URL, giới hạn method, resource, thời hạn và các thuộc tính phù hợp.

### 5.6. Tác vụ bất đồng bộ và export

1. Người dùng tạo export job với một danh sách object ID.
2. API xác thực người dùng nhưng không kiểm tra từng object.
3. Queue nhận payload chứa ID.
4. Worker thực thi bằng service identity có quyền rộng.
5. File export có thể chứa dữ liệu ngoài phạm vi người yêu cầu.

Authorization phải được thực hiện tại thời điểm tạo job và trong worker khi xử lý dữ liệu. Không coi message queue là vùng tin cậy tuyệt đối.

## 6. Bước 3 — Thiết kế object-level authorization

### 6.1. Quyết định theo actor, action, object và context

Một quyết định authorization nên xét:

- **Actor:** user, service identity hoặc support operator.
- **Action:** read, create, update, delete, approve, export hoặc share.
- **Object:** record cụ thể và loại object.
- **Context:** tenant, ownership, relationship, trạng thái, thời gian, purpose và device hoặc session nếu cần.

Ví dụ:

| Actor | Action | Object | Điều kiện |
|---|---|---|---|
| Customer A | Read | Order 100 | Order thuộc customer A và tenant A |
| Customer A | Update address | Order 100 | Order thuộc customer A và còn cho phép đổi địa chỉ |
| Customer A | Refund | Order 100 | Không được phép theo role thông thường |
| Support agent | Read | Order 100 | Ticket được giao và agent thuộc tenant phù hợp |
| Tenant admin | Export | Orders | Chỉ tenant của admin, theo policy export |
| System worker | Process | Export job | Job có requester, scope và policy hợp lệ |

### 6.2. Xác minh ownership và tenant

Một object có thể có nhiều quan hệ:

- Owner trực tiếp.
- Tenant hoặc organization.
- Parent resource.
- Assigned team.
- Delegated access.
- Shared workspace.
- Temporary access grant.

Không mặc định owner luôn là người tạo object. Quyền có thể thay đổi theo trạng thái nghiệp vụ hoặc quan hệ được phê duyệt.

### 6.3. RBAC, ABAC và relationship-based access

- **RBAC:** role xác định nhóm action có thể thực hiện.
- **ABAC:** policy xét thuộc tính của actor, object và context.
- **Relationship-based access:** quyền dựa trên quan hệ giữa actor và object như owner, member, assignee hoặc collaborator.

Thực tế thường kết hợp. Role support cho biết agent có thể xem loại object nào; relationship policy xác định agent có được xem ticket cụ thể hay không; context policy giới hạn theo tenant và trạng thái.

### 6.4. Deny by default

- Không tìm thấy object: không cho phép.
- Không xác định được tenant: không cho phép.
- Relationship không hợp lệ: không cho phép.
- Policy engine lỗi: giữ hành vi an toàn theo thiết kế.
- Claim không hợp lệ hoặc hết hạn: từ chối.
- Action không được khai báo: từ chối.

Không fallback sang quyền rộng khi authorization service hoặc dữ liệu ownership không sẵn sàng.

## 7. Bước 4 — Resolve object an toàn

### 7.1. Lấy actor từ security context

Actor phải đến từ identity đã được xác thực và validate. Không tin userId, role hoặc tenantId do client tự gửi để thay thế security context.

### 7.2. Scope truy vấn theo actor

Ví dụ khái niệm:

~~~sql
SELECT order_id, status, total_amount
FROM orders
WHERE order_id = :requested_order_id
  AND tenant_id = :authenticated_tenant_id
  AND customer_id = :authenticated_customer_id;
~~~

Truy vấn này minh họa việc ràng buộc object với tenant và customer đã xác thực. Service cần xử lý trường hợp không có kết quả theo policy và tránh dùng ID client gửi làm bằng chứng quyền.

### 7.3. Kiểm tra relationship lồng nhau

Với invoice thuộc order:

~~~sql
SELECT i.invoice_id, i.status, i.document_key
FROM invoices i
JOIN orders o ON o.order_id = i.order_id
WHERE i.invoice_id = :invoice_id
  AND o.order_id = :order_id
  AND o.tenant_id = :authenticated_tenant_id
  AND o.customer_id = :authenticated_customer_id;
~~~

Mục tiêu là xác minh quan hệ giữa các object trong cùng một truy vấn hoặc policy có thể kiểm chứng.

### 7.4. Tránh truy vấn rồi quên kiểm tra

Mẫu rủi ro:

1. Lấy object bằng ID.
2. Trả object hoặc cập nhật ngay.
3. Không kiểm tra ownership và relationship.

Mẫu an toàn:

1. Validate request và actor.
2. Resolve object trong scope được phép.
3. Đánh giá action và context.
4. Thực hiện thao tác.
5. Trả response đã lọc theo quyền.
6. Ghi audit phù hợp.

## 8. Bước 5 — Áp dụng nhất quán cho mọi thao tác

### 8.1. Read và detail

Kiểm tra quyền trước khi trả bất kỳ field nào. Nếu một số field nhạy cảm cần quyền riêng, áp dụng property-level authorization hoặc response projection.

### 8.2. Update

- Xác minh quyền trên object hiện tại.
- Kiểm tra action cụ thể.
- Chỉ cho phép cập nhật field nằm trong allowlist.
- Không nhận ownerId hoặc tenantId tùy ý từ client.
- Kiểm tra state transition.
- Ghi audit cho thay đổi nhạy cảm.

### 8.3. Delete

- Xác minh actor có quyền xóa object.
- Xét retention, legal hold và quan hệ phụ thuộc.
- Kiểm tra thao tác xóa object con.
- Ghi audit và xử lý cascade theo policy.

### 8.4. Create

- Gắn owner và tenant từ context đáng tin cậy.
- Kiểm tra quyền tạo trong parent resource.
- Không cho client tự gán owner khác nếu không có delegated workflow.
- Ghi actor và nguồn tạo.

### 8.5. List, search và bulk operation

- Áp dụng tenant scope ở query.
- Giới hạn filter và sort field.
- Kiểm tra từng object trong bulk operation hoặc dùng truy vấn scope có thể chứng minh.
- Giới hạn export theo quyền và dữ liệu.
- Không để count hoặc pagination metadata làm lộ object ngoài phạm vi.

## 9. Bước 6 — Identifier khó đoán và opaque reference

### 9.1. Identifier ngẫu nhiên có ích gì?

UUID hoặc opaque ID có thể làm giảm enumeration đơn giản và tránh để lộ số lượng record tuần tự. Chúng hữu ích cho tính phân tán, tránh va chạm và giảm thông tin cấu trúc.

Tuy nhiên:

- Identifier có thể bị lộ qua log, URL, referrer hoặc notification.
- Người dùng có thể nhận identifier từ một nguồn khác.
- Token hoặc link có thể bị chia sẻ.
- Một lỗi authorization vẫn cho phép truy cập nếu ID hợp lệ.

Vì vậy, identifier khó đoán chỉ là một lớp giảm khả năng dò tìm, không phải authorization.

### 9.2. Natural key và dữ liệu nhạy cảm

Không nên dùng email, số điện thoại hoặc thông tin cá nhân làm identifier public nếu không cần. Natural key có thể thay đổi, trùng lặp hoặc tiết lộ dữ liệu.

### 9.3. Composite và scoped identifier

Một API có thể biểu diễn object theo parent:

- /tenants/{tenantId}/orders/{orderId}
- /workspaces/{workspaceId}/documents/{documentId}

Cấu trúc này giúp thể hiện quan hệ, nhưng service vẫn phải xác minh object thực sự thuộc parent và actor có quyền trên cả hai.

## 10. Bước 7 — Các bề mặt API đặc biệt

### 10.1. GraphQL

- Kiểm tra authorization trong resolver hoặc service layer.
- Không chỉ bảo vệ root query.
- Kiểm tra nested resolver và relationship.
- Áp dụng giới hạn depth, complexity và batch.
- Không để DataLoader cache trộn dữ liệu giữa principal hoặc tenant.
- Kiểm tra mutation và subscription.

### 10.2. WebSocket và realtime

Khi kết nối được xác thực, từng subscription hoặc message vẫn cần scope object phù hợp. Không mặc định một lần authentication cho phép truy cập mọi channel.

### 10.3. Webhook và event

- Xác minh chữ ký và nguồn gửi.
- Kiểm tra tenant và object relationship.
- Chống replay theo cơ chế phù hợp.
- Không tin object ID chỉ vì nằm trong payload đã ký nếu event không thuộc integration được cấp quyền.

### 10.4. Signed URL và download token

- Chỉ tạo URL sau authorization.
- Ràng buộc resource, method và thời hạn.
- Không cấp quyền rộng hơn action cần thiết.
- Có cơ chế revoke hoặc giới hạn thời gian.
- Không ghi URL chứa bearer token vào log public.
- Xác minh object key không thể bị thay thế tùy ý.

### 10.5. Cache và search index

Cache key cần bao gồm phạm vi quyền hoặc tenant phù hợp. Nếu cache response theo object ID mà không xét principal hoặc policy, dữ liệu có thể bị trả cho người khác. Search index cũng cần lọc tenant và quyền ở thời điểm query.

## 11. Bước 8 — Property-level authorization và mass assignment

Object-level authorization quyết định actor có thể truy cập object. Property-level authorization quyết định actor được xem hoặc thay đổi field nào.

Ví dụ, customer có thể xem trạng thái đơn hàng nhưng không được sửa:

- tenantId.
- customerId.
- paymentStatus.
- refundApprovedBy.
- internalRiskScore.

Cần:

- Response DTO hoặc projection theo role.
- Allowlist field được cập nhật.
- Validate state transition.
- Không bind toàn bộ request body trực tiếp vào model persistence.
- Test field nhạy cảm và field nội bộ.

## 12. Bước 9 — Kiểm thử object authorization

### 12.1. Ma trận test

| Actor | Object scope | Action | Kết quả mong đợi |
|---|---|---|---|
| Customer A | Order của A | Read | Allow |
| Customer A | Order của B cùng tenant | Read | Deny |
| Customer A | Order tenant khác | Read | Deny |
| Customer A | Order của A | Update field được phép | Allow |
| Customer A | Order của A | Update paymentStatus | Deny |
| Support agent | Ticket được giao | Read | Allow |
| Support agent | Ticket không được giao | Read | Deny |
| Tenant admin A | Export tenant A | Export | Allow theo policy |
| Tenant admin A | Export tenant B | Export | Deny |
| Anonymous | Bất kỳ object private | Read | Deny |

### 12.2. Negative test

Với mỗi endpoint, kiểm tra:

- ID hợp lệ nhưng thuộc actor khác.
- ID thuộc tenant khác.
- Parent ID hợp lệ nhưng child ID không thuộc parent.
- ID không tồn tại.
- ID bị thay đổi giữa request và xử lý nếu có concurrency.
- Object đã bị xóa hoặc chuyển owner.
- Action hợp lệ trên object nhưng không hợp lệ ở trạng thái hiện tại.
- Bulk request chứa cả object được phép và không được phép.

### 12.3. Tránh rò rỉ qua response

Tùy policy, trả 403 hoặc 404 cho object ngoài quyền. Điều quan trọng là không trả nội dung, metadata hoặc existence signal không cần thiết. Cách xử lý cần nhất quán để tránh side channel qua status, body, timing hoặc count.

### 12.4. Kiểm thử theo lớp

- Unit test cho policy function.
- Service test cho ownership và relationship.
- API integration test cho request path/query/body.
- Multi-tenant test cho data isolation.
- Regression test cho lỗi đã phát hiện.
- Review query và cache scope.

## 13. Bước 10 — Giám sát và audit

### 13.1. Sự kiện cần ghi

- Actor và tenant đã xác thực.
- Object type và identifier ở dạng phù hợp policy.
- Action.
- Kết quả allow hoặc deny.
- Policy hoặc rule được áp dụng.
- Correlation ID và timestamp.
- Source service và route.

Không ghi payload hoặc dữ liệu cá nhân đầy đủ nếu không cần. Identifier trong log cũng có thể là dữ liệu nhạy cảm; áp dụng masking hoặc access control khi phù hợp.

### 13.2. Dấu hiệu bất thường

- Một principal truy cập nhiều object không liên quan.
- Nhiều request tuần tự tới identifier.
- Tỷ lệ deny tăng bất thường.
- Một tenant truy cập object của tenant khác.
- Export job có phạm vi lớn hơn bình thường.
- Signed URL được tạo với tần suất bất thường.
- Thay đổi ownership hoặc tenant mapping ngoài workflow.

Cảnh báo cần có ngữ cảnh để tránh nhầm hành vi hợp lệ như batch processing hoặc support investigation.

## 14. Case study: khắc phục BOLA trong ShopFlow

### 14.1. Hiện trạng

Order API có route GET /orders/{orderId}. Service xác thực JWT nhưng truy vấn database chỉ theo orderId. Một endpoint update nhận customerId từ request body. Invoice API nhận cả orderId và invoiceId nhưng không kiểm tra quan hệ giữa chúng.

### 14.2. Phân tích nguyên nhân

- Authentication được thực hiện nhưng object authorization thiếu.
- Query không gắn tenant và owner scope.
- Client được phép cung cấp thuộc tính định danh owner.
- Quan hệ parent-child không được xác minh.
- Test chỉ bao phủ người dùng có quyền và object hợp lệ của họ.

### 14.3. Thiết kế sửa

- Lấy subject và tenant từ validated identity context.
- Resolve order trong scope của customer hoặc support relationship.
- Không nhận customerId để quyết định actor.
- Kiểm tra invoice thuộc order và tenant.
- Áp dụng property allowlist cho update.
- Scope list, search và export theo tenant.
- Kiểm tra quyền trước khi tạo signed URL.
- Thêm negative test cross-user và cross-tenant.

### 14.4. Ma trận nghiệm thu

| Kiểm tra | Kết quả |
|---|---|
| Customer A đọc order của A | Allow |
| Customer A đọc order của B | Deny |
| Customer A sửa customerId trong body | Không thay đổi owner |
| Customer A cập nhật paymentStatus | Deny |
| Invoice không thuộc order được yêu cầu | Deny |
| Export có object tenant khác | Deny |
| Signed URL cho file ngoài quyền | Không được cấp |
| List và search | Chỉ trả object trong scope |
| Audit | Ghi actor, object, action và decision |

### 14.5. Rủi ro còn lại

Các dịch vụ cũ có thể còn query trực tiếp theo ID. Cache, export worker và notification link có thể dùng policy khác với API chính. Cần mở rộng inventory và regression test sang các đường truy cập phụ.

## 15. Checklist kiểm soát object identifier

- [ ] Đã kiểm kê object type và identifier.
- [ ] Đã xác định ownership, tenant và parent-child relationship.
- [ ] Đã tìm identifier trong path, query, body, GraphQL, event và file.
- [ ] Identifier không được dùng như bằng chứng authorization.
- [ ] Actor lấy từ identity đã xác thực.
- [ ] Object được resolve trong scope được phép.
- [ ] Action và context được kiểm tra.
- [ ] List, search, export, download và bulk action áp dụng cùng policy.
- [ ] Update dùng field allowlist và kiểm tra state transition.
- [ ] Signed URL có resource, method và expiry giới hạn.
- [ ] Cache và search index tôn trọng tenant boundary.
- [ ] GraphQL nested resolver và subscription được bảo vệ.
- [ ] Có negative test cross-user, cross-tenant và parent-child.
- [ ] Audit ghi actor, object, action và decision.
- [ ] Response không làm lộ dữ liệu hoặc existence signal ngoài policy.

## 16. Bài tập tự kiểm tra

**Bài tập 1 — Identifier tuần tự**

Một API dùng orderId tuần tự. Hãy phân tích rủi ro của cách định danh này và giải thích vì sao đổi sang UUID chưa đủ để sửa BOLA.

Gợi ý: identifier tuần tự hỗ trợ enumeration nhưng lỗi cốt lõi là thiếu object authorization. UUID giảm khả năng đoán nhưng vẫn có thể bị lộ và phải kiểm tra quyền.

**Bài tập 2 — Parent và child**

Endpoint nhận accountId và invoiceId. Hãy xác định các điều kiện cần kiểm tra trước khi trả hóa đơn.

Gợi ý: actor được phép truy cập account; invoice thực sự thuộc account; tenant hợp lệ; action read được phép; response chỉ gồm field phù hợp.

**Bài tập 3 — Bulk export**

Một export job nhận danh sách 500 object ID. Hãy thiết kế kiểm tra authorization ở API và worker.

Gợi ý: validate từng object hoặc dùng query scope có thể chứng minh; gắn requester và tenant vào job; worker xác minh lại quyền và ghi audit; file export có access policy và expiry.

**Bài tập 4 — Cache**

API cache response theo objectId. Hãy xác định nguy cơ khi hai người dùng khác nhau có quyền khác nhau trên cùng object.

Gợi ý: cache key và cache policy phải xét tenant/principal hoặc policy scope; kiểm tra authorization trước khi trả cache; không dùng cache để bỏ qua policy.

## 17. Kết luận

Object identifier giúp ứng dụng tham chiếu đúng dữ liệu, nhưng quyền truy cập phải được quyết định từ actor, action, object và context đã xác minh. Lỗi BOLA thường xuất hiện khi service truy vấn theo ID mà thiếu ownership, tenant hoặc relationship check. Kiểm soát cần áp dụng nhất quán cho detail, list, update, delete, export, file, GraphQL, event và tác vụ nền. Identifier khó đoán có thể giảm enumeration nhưng không thay thế authorization. Inventory, negative test, audit và review query giúp chứng minh mỗi đường truy cập đều tôn trọng ranh giới dữ liệu và quyền của người dùng.
