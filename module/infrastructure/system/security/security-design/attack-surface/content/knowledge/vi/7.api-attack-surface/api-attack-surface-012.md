# Phân quyền API (API authorization)

Phân quyền API xác định chủ thể đã được xác thực có thể thực hiện hành động nào trên tài nguyên nào, trong điều kiện nào. Một API có thể xác thực người gọi thành công nhưng vẫn để lộ dữ liệu nếu không kiểm tra quyền trên từng đối tượng, chức năng và thuộc tính. Vì vậy, authorization là một lớp bảo vệ cốt lõi của bề mặt tấn công API.

Bề mặt phân quyền không chỉ gồm endpoint và HTTP method. Nó còn bao gồm danh tính người dùng hoặc workload, tenant, vai trò, scope, quan hệ sở hữu, trạng thái tài nguyên, thuộc tính dữ liệu, luồng batch, tác vụ bất đồng bộ, subscription và các đường gọi nội bộ. Một route có thể được bảo vệ đúng ở API gateway nhưng vẫn có lỗi nếu service phía sau tin vào user ID hoặc tenant ID do client tự gửi.

Bài học này hướng dẫn cách kiểm kê điểm kiểm soát phân quyền, phân biệt xác thực với phân quyền, thiết kế quyền theo chức năng, đối tượng và thuộc tính, bảo vệ ranh giới tenant, quản lý scope và danh tính dịch vụ, kiểm tra các luồng API phức tạp, xây dựng kiểm thử có phạm vi và giám sát thay đổi.

## 1. Authorization trong bề mặt tấn công API

**Authentication (xác thực)** trả lời câu hỏi chủ thể là ai hoặc request được gửi bởi danh tính nào. **Authorization (phân quyền)** quyết định chủ thể đó được phép làm gì, trên tài nguyên nào và trong ngữ cảnh nào.

Ví dụ:

- Xác thực xác nhận người dùng đã đăng nhập bằng tài khoản A.
- Phân quyền xác định tài khoản A có được xem đơn hàng 123 hay không.
- Phân quyền tiếp tục xác định A có được hủy đơn hàng đó ở trạng thái hiện tại hay không.
- Phân quyền có thể giới hạn A chỉ xem trường thông tin cần thiết, không được đọc dữ liệu nội bộ hoặc dữ liệu thanh toán.

Một request có token hợp lệ không có nghĩa là mọi endpoint đều được phép gọi. Một endpoint có xác thực cũng chưa chắc kiểm tra quyền đối với từng đối tượng mà nó trả về hoặc thay đổi.

Có thể mô hình hóa quyết định phân quyền như sau:

| Thành phần | Câu hỏi |
|---|---|
| Subject | Ai hoặc workload nào đang yêu cầu? |
| Action | Chủ thể muốn thực hiện hành động gì? |
| Resource | Đối tượng hoặc tập dữ liệu nào bị tác động? |
| Context | Tenant, môi trường, thời gian, trạng thái và điều kiện nào áp dụng? |
| Policy | Quy tắc nào cho phép hoặc từ chối hành động? |
| Decision | Cho phép, từ chối hay yêu cầu bước xác minh bổ sung? |

Ví dụ, người dùng thuộc tenant A có thể đọc đơn hàng của chính tenant A nếu vai trò và quan hệ nghiệp vụ cho phép. Cùng người dùng đó không được đọc đơn hàng của tenant B chỉ bằng cách thay ID trong URL.

## 2. Các lớp phân quyền cần kiểm soát

Rà soát API authorization cần xem xét ít nhất ba lớp chính và các ngữ cảnh mở rộng.

| Lớp | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| Function-level authorization | Chủ thể có được gọi chức năng hoặc thao tác này không? | Người dùng thường gọi được API quản trị |
| Object-level authorization | Chủ thể có được thao tác trên đối tượng cụ thể không? | Người dùng đổi orderId và xem đơn hàng của người khác |
| Property-level authorization | Chủ thể có được đọc hoặc sửa từng thuộc tính không? | API trả internalNotes hoặc cho phép sửa isAdmin |
| Tenant-level isolation | Chủ thể có thuộc phạm vi tenant của tài nguyên không? | User tenant A truy cập dữ liệu tenant B |
| Contextual authorization | Điều kiện trạng thái, thời gian hoặc rủi ro có cho phép không? | Hủy đơn đã giao hoặc sửa hồ sơ đã khóa |
| Service-level authorization | Workload gọi dịch vụ khác có đúng danh tính và quyền không? | Service báo cáo dùng credential có quyền quản trị toàn hệ thống |

Các lớp này bổ sung cho nhau. Kiểm tra role ở cấp route không thay thế kiểm tra object ownership. Kiểm tra object ownership không thay thế lọc thuộc tính nhạy cảm. Tenant isolation cần được thực thi ở cả truy vấn dữ liệu và các thao tác downstream.

## 3. Kiểm kê bề mặt phân quyền API

Bắt đầu bằng việc lập danh mục endpoint và hành động, sau đó nối từng endpoint với danh tính, tài nguyên, policy và dữ liệu mà nó có thể tác động.

### 3.1. Thu thập endpoint và operation

Nguồn dữ liệu có thể gồm:

- OpenAPI hoặc API specification.
- API gateway, ingress và reverse proxy configuration.
- Route và controller trong source code.
- GraphQL schema và resolver.
- API version cũ hoặc endpoint nội bộ.
- Log truy cập đã được phép sử dụng.
- Service catalog và inventory của workload.
- Tài liệu tích hợp, webhook và API của nhà cung cấp.
- Job queue, worker và tác vụ bất đồng bộ.

Với mỗi endpoint, ghi nhận method, path, version, service owner, authentication mechanism, action nghiệp vụ, loại resource và môi trường. Không chỉ dựa vào tài liệu vì route có thể tồn tại trong mã nguồn hoặc cấu hình nhưng chưa được cập nhật trong specification.

### 3.2. Lập ma trận endpoint và quyền

Một ma trận tối thiểu có thể gồm:

| Endpoint | Action | Subject | Resource | Điều kiện | Owner |
|---|---|---|---|---|---|
| GET /orders/{id} | order.read | customer | order | Cùng tenant và có quyền xem | Commerce API |
| POST /orders | order.create | customer | new order | Tenant đang hoạt động | Commerce API |
| POST /orders/{id}/cancel | order.cancel | customer hoặc support | order | Đơn ở trạng thái cho phép hủy | Order service |
| GET /admin/users | user.list | admin | user collection | Role quản trị phù hợp | Identity service |
| PATCH /users/{id} | user.update | user hoặc support | user profile | Chỉ trường được phép sửa | Account API |

Bảng là ví dụ minh họa. Mỗi hệ thống cần xác định action và điều kiện theo nghiệp vụ thực tế.

### 3.3. Xác định điểm thực thi policy

Ghi rõ nơi quyết định phân quyền được thực hiện:

- API gateway hoặc edge middleware.
- Authentication middleware.
- Route guard hoặc controller.
- Service layer.
- Repository hoặc data access layer.
- Policy decision service.
- Worker hoặc consumer xử lý job.
- Database row-level security nếu được sử dụng.

Không mặc định rằng gateway đã kiểm tra quyền thay cho service. Gateway có thể xác thực token hoặc chặn route quản trị, nhưng thường không có đủ ngữ cảnh để biết người dùng có quyền xem một đơn hàng cụ thể hoặc sửa một trường cụ thể.

## 4. Function-level authorization

Function-level authorization kiểm soát chủ thể có thể gọi chức năng nào. Nó thường gắn với vai trò, scope hoặc policy cho các thao tác như đọc, tạo, cập nhật, xóa, phê duyệt, xuất dữ liệu và quản trị.

Ví dụ, một API có các chức năng:

- customer.readOwnOrders
- customer.createOrder
- support.readAssignedCases
- support.refundOrder
- admin.manageUsers
- admin.changeSecurityPolicy

Không nên gom mọi quyền vào một role quá rộng như admin nếu nghiệp vụ có thể tách quyền nhỏ hơn. Một nhân viên hỗ trợ có thể cần xem hồ sơ khách hàng được phân công nhưng không cần sửa policy bảo mật hoặc quản lý người dùng.

Các kiểm soát quan trọng:

- Áp dụng deny-by-default cho chức năng chưa được cấp quyền.
- Kiểm tra quyền ở server-side trên mọi request.
- Tách quyền đọc, tạo, sửa, xóa, phê duyệt và xuất dữ liệu.
- Không dựa vào việc ẩn nút hoặc route ở frontend.
- Không coi endpoint ít được quảng bá là endpoint nội bộ đáng tin.
- Bảo vệ cả method khác nhau trên cùng path.
- Rà soát endpoint quản trị, debug, bulk operation và API version cũ.
- Kiểm tra quyền sau khi thay đổi role hoặc nhóm.

HTTP method không phải lúc nào cũng ánh xạ một-một với mức quyền. Một endpoint POST có thể chỉ tạo báo cáo hoặc có thể thực hiện chuyển tiền; một endpoint GET có thể xuất dữ liệu nhạy cảm. Phân quyền cần dựa trên action nghiệp vụ thực tế.

## 5. Object-level authorization và BOLA

Object-level authorization quyết định chủ thể có quyền truy cập đối tượng cụ thể hay không. Lỗi **Broken Object Level Authorization (BOLA)** xảy ra khi API xác thực người gọi nhưng không kiểm tra quyền của họ đối với object được yêu cầu.

Ví dụ, một người dùng gọi GET /orders/1001 và được phép xem đơn của mình. Nếu họ đổi ID thành 1002 và API trả về đơn của người khác mà không kiểm tra quan hệ sở hữu, hệ thống có lỗi object-level authorization.

Các điểm cần rà soát:

- ID được lấy từ path, query, body, header hay nested object?
- Quan hệ giữa user, tenant và object được xác minh ở đâu?
- Có kiểm tra object trong từng action hay chỉ lúc đọc?
- API list, search, export và download có lọc cùng phạm vi không?
- Các ID lồng nhau có được kiểm tra không?
- Một object có thể được truy cập qua nhiều route hoặc service không?
- Quan hệ sở hữu có thể thay đổi trong quá trình xử lý không?

Nguyên tắc:

1. Lấy subject từ danh tính đã được xác thực ở server-side.
2. Xác định object và phạm vi tenant từ dữ liệu có thẩm quyền.
3. Kiểm tra policy cho action cụ thể.
4. Chỉ truy xuất hoặc thay đổi object sau khi quyền được xác nhận.
5. Áp dụng cùng quy tắc cho mọi đường truy cập tới object.
6. Không dựa vào việc ID khó đoán như một biện pháp phân quyền.

UUID hoặc ID ngẫu nhiên có thể giảm khả năng đoán định danh nhưng không thay thế authorization. Nếu người gọi có thể lấy ID qua log, liên kết hoặc một endpoint khác, object vẫn cần được bảo vệ bằng policy.

## 6. Property-level authorization

Một người dùng có thể được phép đọc object nhưng chỉ được xem một phần thuộc tính. Tương tự, họ có thể được phép cập nhật hồ sơ nhưng không được thay đổi role, trạng thái xác minh hoặc trường nội bộ.

Property-level authorization kiểm soát trường nào có thể được đọc hoặc ghi theo subject, action và context. Các lỗi thường gặp gồm:

- API trả thêm thuộc tính nội bộ mà client không cần.
- Serializer tự động xuất toàn bộ model.
- Mass assignment cho phép client gửi trường ngoài danh sách được phép.
- DTO đầu vào được ánh xạ trực tiếp vào entity.
- API update không phân biệt trường người dùng tự sửa và trường chỉ hệ thống được sửa.
- Trường nhạy cảm bị lộ trong nested response hoặc GraphQL selection.

Ví dụ về chính sách thuộc tính:

| Thuộc tính | Customer | Support | Admin |
|---|---|---|---|
| displayName | Đọc và sửa của mình | Đọc theo case được phân công | Đọc và sửa theo nhiệm vụ |
| email | Đọc và yêu cầu đổi của mình | Đọc khi cần hỗ trợ | Quản lý theo policy |
| internalRiskScore | Không | Chỉ vai trò chuyên biệt | Theo quyền được cấp |
| accountStatus | Chỉ xem trạng thái công khai | Yêu cầu quy trình thay đổi | Thay đổi theo phê duyệt |
| isAdmin | Không được sửa | Không được sửa | Chỉ qua quy trình IAM riêng |

Cách phòng thủ:

- Dùng response DTO hoặc field allowlist thay vì serialize toàn bộ entity.
- Dùng input schema chỉ chứa trường được phép cập nhật.
- Tách API nghiệp vụ khỏi API quản trị.
- Kiểm tra quyền trên từng field nhạy cảm.
- Đặt giá trị do hệ thống quản lý ở server-side.
- Từ chối hoặc bỏ qua trường ngoài hợp đồng theo chính sách rõ ràng và ghi nhận khi cần.
- Kiểm thử nested object và bulk update.

Không dựa vào validation kiểu dữ liệu để thay thế authorization. Một giá trị isAdmin có thể hợp lệ về kiểu boolean nhưng người dùng vẫn không có quyền thay đổi nó.

## 7. Tenant isolation và ranh giới dữ liệu

Trong hệ thống multi-tenant, tenant là một ranh giới bảo mật quan trọng. Mọi thao tác cần đảm bảo subject chỉ truy cập dữ liệu thuộc tenant mà họ được phép tham gia.

Tenant context có thể đến từ:

- Claim trong token đã được xác minh.
- Quan hệ membership trong hệ thống danh tính.
- Context được tạo bởi service tin cậy.
- Mapping server-side giữa principal và tenant.
- Cơ chế delegated access được kiểm tra theo policy.

Không lấy tenant ID từ header hoặc body rồi tin trực tiếp. Nếu client gửi tenant ID để chọn workspace, server cần xác minh principal có membership và quyền trong tenant đó.

### 7.1. Kiểm soát ở tầng truy vấn

Nên đưa tenant scope vào truy vấn dữ liệu hoặc repository để tránh quên lọc ở một endpoint. Ví dụ logic minh họa:

~~~text
subject = authenticatedPrincipal()
tenant = resolveAuthorizedTenant(subject, requestedContext)
order = repository.findByIdAndTenant(orderId, tenant.id)

if order is absent:
    return notFoundOrDeniedAccordingToPolicy()

authorize(subject, "order.read", order)
return mapToAllowedResponse(order, subject)
~~~

Ví dụ chỉ minh họa luồng xử lý. Cách trả 404 hoặc 403 cần nhất quán theo chính sách và không được dùng để che lỗi authorization trong log nội bộ.

### 7.2. Các đường dễ bỏ sót tenant

- Search, pagination và filter.
- Export CSV hoặc báo cáo.
- Download file và attachment.
- Batch request chứa nhiều object ID.
- Background job và scheduled task.
- Cache key và CDN variation.
- Webhook và event consumer.
- GraphQL nested resolver.
- Admin impersonation hoặc support access.
- Analytics, audit và data warehouse.

Kiểm tra tenant ở endpoint đầu tiên chưa đủ nếu service downstream truy vấn lại dữ liệu mà không mang theo context đã xác minh.

## 8. RBAC, ABAC và ReBAC

Các mô hình phân quyền có thể được dùng riêng hoặc kết hợp.

### 8.1. RBAC – Role-Based Access Control

RBAC gán quyền cho role, sau đó gán role cho subject.

Ví dụ:

- customer: xem và quản lý dữ liệu của chính mình.
- support: xử lý case được phân công.
- analyst: đọc báo cáo trong phạm vi.
- administrator: quản lý cấu hình được chỉ định.

RBAC dễ hiểu và quản lý khi vai trò ổn định. Tuy nhiên, role có thể phình to hoặc tạo quá nhiều biến thể nếu mọi điều kiện đều được mã hóa thành role.

### 8.2. ABAC – Attribute-Based Access Control

ABAC quyết định dựa trên thuộc tính của subject, resource, action và environment.

Ví dụ, nhân viên hỗ trợ chỉ được đọc hồ sơ nếu:

- Subject thuộc nhóm support đã xác minh.
- Resource thuộc tenant được phân công.
- Case đang được gán cho nhóm đó.
- Action là read.
- Mục đích hỗ trợ còn hiệu lực.

ABAC phù hợp khi quyền phụ thuộc nhiều điều kiện động, nhưng policy cần được kiểm thử, giải thích và quản lý phiên bản.

### 8.3. ReBAC – Relationship-Based Access Control

ReBAC dựa trên quan hệ giữa subject và resource, ví dụ:

- User là owner của document.
- User là member của project.
- Nhân viên được assign vào case.
- Manager quản lý một nhóm.
- Service được phép truy cập resource qua relationship đã đăng ký.

ReBAC hữu ích với hệ thống có chia sẻ tài nguyên, tổ chức phân cấp hoặc quyền cộng tác.

### 8.4. Kết hợp mô hình

Một quyết định thực tế có thể kết hợp:

- RBAC xác định nhóm chức năng.
- ReBAC xác định quan hệ với object.
- ABAC áp dụng điều kiện tenant, trạng thái, thời gian hoặc mức nhạy cảm.

Không chọn mô hình chỉ vì tên gọi. Hãy dựa vào độ phức tạp policy, khả năng giải thích, nguồn dữ liệu thuộc tính và cách kiểm thử. Mọi mô hình đều cần deny-by-default, log quyết định và cơ chế rà soát quyền.

## 9. OAuth scope, token và claim

OAuth scope thường mô tả nhóm quyền mà client được cấp hoặc yêu cầu. Scope có thể giới hạn khả năng gọi API nhưng không tự động chứng minh client được truy cập mọi object trong phạm vi đó.

Ví dụ:

- orders.read
- orders.create
- reports.export
- profile.update

Một token có scope orders.read vẫn cần kiểm tra user hoặc workload có quyền đọc order cụ thể hay không. Scope không nên thay thế object-level authorization hoặc tenant isolation.

Khi sử dụng JWT access token, kiểm tra:

- Chữ ký theo thuật toán và khóa được tin cậy.
- Issuer đúng với hệ thống phát hành.
- Audience phù hợp với API nhận token.
- Thời hạn exp và các điều kiện thời gian như nbf nếu có.
- Subject và client identity theo ngữ cảnh.
- Scope, role hoặc entitlement theo policy.
- Key rotation và cách xử lý khóa bị thu hồi.
- Token không được chấp nhận ở API khác chỉ vì chữ ký hợp lệ.

Không tin claim chỉ vì nó xuất hiện trong payload JWT. Phải xác minh token theo quy tắc của issuer. Không chấp nhận thuật toán hoặc key do client tự chọn nếu không nằm trong cấu hình tin cậy. Nếu role hoặc membership thay đổi, cần hiểu độ trễ đồng bộ và thời gian token cũ còn hiệu lực.

Đối với delegated authorization, xác định rõ người dùng cuối, client ứng dụng, resource server và quyền mà client được ủy quyền. Một service gọi thay mặt người dùng không được tự động nâng quyền lên toàn bộ quyền của chính service.

## 10. Service-to-service authorization

API nội bộ cũng cần authorization. Mạng private hoặc service mesh không chứng minh rằng mọi workload đều được phép gọi mọi service.

Mỗi workload nên có danh tính riêng và quyền tối thiểu theo dịch vụ, resource và action. Ưu tiên workload identity hoặc credential ngắn hạn; tránh chia sẻ một API key giữa nhiều service.

Cần xác định:

- Service nào gọi service nào?
- Danh tính workload được xác minh ở lớp nào?
- Token có audience phù hợp với service đích không?
- Scope hoặc role nào được cấp?
- Service đích có kiểm tra quyền nghiệp vụ hay chỉ tin gateway?
- Quyền có giới hạn tenant hoặc resource không?
- Credential và trust relationship được xoay vòng ra sao?
- Log có liên kết được caller, request và hành động không?

Khi service A gọi service B thay mặt người dùng, cần truyền ngữ cảnh delegated identity theo cơ chế an toàn. Không chuyển tiếp nguyên token người dùng tới mọi downstream service nếu service đó không cần token hoặc không được phép xử lý nó.

## 11. Phân quyền cho batch, bulk và asynchronous API

Các endpoint xử lý nhiều object hoặc tạo tác vụ nền dễ bỏ sót authorization vì việc kiểm tra có thể diễn ra ở thời điểm nhận request nhưng hành động thực hiện sau đó.

### 11.1. Batch và bulk operations

Với request chứa nhiều ID:

- Kiểm tra quyền trên từng object hoặc xác định rõ chính sách cho toàn bộ tập.
- Không để một object hợp lệ làm cho mọi object khác tự động được phép.
- Giới hạn số lượng object và kích thước request.
- Xác định hành vi khi một phần object bị từ chối.
- Tránh trả thông tin cho biết object của tenant khác có tồn tại hay không nếu policy không cho phép.
- Ghi nhận kết quả theo từng object ở mức an toàn.

### 11.2. Asynchronous job

Khi API tạo job nền, lưu subject, tenant, action, resource scope và thời điểm tạo theo cách có thể kiểm chứng. Worker cần xác minh context và policy tại thời điểm thực thi theo yêu cầu nghiệp vụ.

Nếu quyền của người yêu cầu bị thu hồi sau khi tạo job, cần xác định job có được tiếp tục hay phải hủy. Không dựa vào một message queue payload có thể bị sửa để quyết định danh tính hoặc quyền.

Job nên có:

- Requester principal và client identity.
- Tenant và resource scope.
- Policy hoặc decision reference nếu cần audit.
- Trạng thái và thời điểm hết hạn.
- Cơ chế hủy hoặc thu hồi.
- Log liên kết request ban đầu với thao tác worker.

### 11.3. Webhook và callback

Webhook thường dùng chữ ký hoặc credential để xác minh nguồn gửi. Sau xác thực nguồn, vẫn cần kiểm tra event có được phép tác động tới tài nguyên và tenant nào không. Không để một webhook hợp lệ từ đối tác tự chọn object ID ngoài quan hệ tích hợp đã đăng ký.

## 12. GraphQL và API có cấu trúc lồng nhau

GraphQL thường có một endpoint nhưng nhiều query, mutation và resolver. Chỉ bảo vệ route duy nhất có thể bỏ sót quyền ở cấp field hoặc object.

Rà soát:

- Query và mutation nào được hỗ trợ?
- Resolver có kiểm tra object-level authorization không?
- Nested resolver có giữ tenant context không?
- Field nhạy cảm có được giới hạn theo role hoặc relationship không?
- Alias, fragment và batch có làm tăng số object được truy cập không?
- Introspection có được cấu hình phù hợp với môi trường không?
- Depth, complexity và pagination có giới hạn không?
- DataLoader hoặc cache có tách key theo subject và tenant không?

Authorization cần được thực thi tại resolver hoặc service layer có đủ ngữ cảnh. Một query cấp cao được phép không có nghĩa là mọi field lồng nhau đều được phép đọc.

## 13. Cache, dữ liệu dẫn xuất và quyền truy cập

Cache có thể lưu response API, object hoặc kết quả policy. Nếu cache key không bao gồm ngữ cảnh bảo mật cần thiết, dữ liệu của một user hoặc tenant có thể được trả cho chủ thể khác.

Các câu hỏi cần kiểm tra:

- Cache có phân tách theo tenant và user khi response mang tính cá nhân không?
- Quyền bị thu hồi có làm mất hiệu lực cache không?
- Cache của policy decision có thời hạn và invalidation rõ ràng không?
- Search index hoặc data warehouse có giữ tenant boundary không?
- Export file có được bảo vệ sau khi tạo không?
- Signed URL hoặc download token có giới hạn thời gian và object không?
- Response nhạy cảm có được cache tại CDN hoặc proxy không?

Không dùng một cache key chung cho response phụ thuộc identity. Nếu cache dữ liệu dùng chung, phải chứng minh dữ liệu đó không phụ thuộc subject hoặc quyền. Với file export, quyền truy cập cần được kiểm tra khi tải xuống, không chỉ khi tạo file.

## 14. Lỗi phân quyền thường gặp

### 14.1. BOLA / IDOR

API nhận object ID từ client nhưng không xác minh quan hệ giữa subject và object. Kết quả là người dùng có thể đọc hoặc sửa dữ liệu ngoài phạm vi.

### 14.2. Broken Function Level Authorization (BFLA)

Một chức năng quản trị hoặc thao tác đặc quyền không có kiểm tra role hoặc policy phù hợp. Ví dụ, route nội bộ được bảo vệ chỉ bằng việc ẩn khỏi giao diện.

### 14.3. Broken Object Property Level Authorization

API trả hoặc nhận thuộc tính mà subject không được phép đọc hoặc sửa. Đây là nhóm vấn đề thường liên quan đến excessive data exposure và mass assignment.

### 14.4. Tenant isolation failure

Một endpoint, truy vấn hoặc job không áp dụng tenant scope, dẫn đến truy cập chéo tenant.

### 14.5. Privilege escalation

Một subject có thể thay đổi role, nhóm, quyền hoặc thuộc tính điều khiển truy cập của chính mình thông qua API không được bảo vệ đúng.

### 14.6. Confused deputy

Một service có quyền rộng thực hiện hành động theo yêu cầu của caller mà không kiểm tra caller có quyền yêu cầu hành động đó không. Service bị lợi dụng như một đại diện có đặc quyền.

### 14.7. Stale authorization

Quyền đã bị thu hồi nhưng token, cache, session, job hoặc bản sao dữ liệu vẫn cho phép truy cập. Cần xác định độ trễ và cơ chế invalidation.

## 15. Thiết kế policy enforcement

Một kiến trúc rõ ràng thường tách nơi thực thi policy và nơi quyết định policy:

- **Policy Enforcement Point (PEP):** thành phần chặn request và áp dụng quyết định, ví dụ middleware hoặc service layer.
- **Policy Decision Point (PDP):** thành phần đánh giá policy và trả quyết định.
- **Policy Administration Point (PAP):** nơi quản trị, phê duyệt và phát hành policy.
- **Policy Information Point (PIP):** nguồn cung cấp thuộc tính như membership, ownership, trạng thái object và context.

Không bắt buộc mọi hệ thống phải có dịch vụ policy riêng. Với ứng dụng nhỏ, policy có thể nằm trong service layer. Điều quan trọng là logic nhất quán, dễ kiểm thử và không bị bỏ qua bởi một route hoặc worker khác.

Quy trình quyết định nên có:

1. Xác minh principal và nguồn danh tính.
2. Xác định action và resource.
3. Nạp thuộc tính cần thiết từ nguồn có thẩm quyền.
4. Đánh giá policy theo ngữ cảnh.
5. Mặc định từ chối nếu policy hoặc dữ liệu cần thiết không thể xác minh.
6. Thực thi action sau khi được phép.
7. Ghi decision metadata và kết quả theo chính sách logging.
8. Theo dõi thay đổi policy và quyền.

Nếu policy service không khả dụng, quyết định fail-open có thể mở quyền ngoài dự kiến. Với thao tác nhạy cảm, ưu tiên fail-closed hoặc trạng thái từ chối an toàn; các yêu cầu sẵn sàng cao cần có thiết kế dự phòng và giới hạn rủi ro rõ ràng.

## 16. Kiểm thử authorization có phạm vi

Kiểm thử cần xác nhận quyền đúng ở từng lớp, không chỉ kiểm tra người dùng chưa đăng nhập bị từ chối.

### 16.1. Xây dựng ma trận kiểm thử

Tạo các principal thử nghiệm có vai trò và quan hệ khác nhau:

| Principal thử nghiệm | Quan hệ với resource | Kết quả mong đợi |
|---|---|---|
| User A | Owner trong tenant A | Chỉ được action được cấp |
| User B | Không phải owner, cùng tenant A | Bị từ chối action chỉ dành cho owner |
| User C | Thuộc tenant B | Không truy cập resource tenant A |
| Support | Được assign vào case | Chỉ truy cập phạm vi case được giao |
| Analyst | Chỉ có quyền đọc báo cáo | Không tạo, sửa hoặc xóa dữ liệu |
| Service X | Có scope cho API cụ thể | Không gọi API hoặc resource ngoài scope |
| Anonymous | Không có danh tính | Chỉ truy cập endpoint công khai |

Kiểm tra positive case và negative case. Một hệ thống từ chối tất cả request không phải là phân quyền đúng; nó phải cho phép đúng hành động hợp lệ và từ chối hành động ngoài policy.

### 16.2. Các nhóm kiểm thử

- Function-level: role thường gọi chức năng quản trị.
- Object-level: thay object ID trong cùng tenant và khác tenant.
- Property-level: gửi field không được phép và kiểm tra response có field nhạy cảm.
- Tenant-level: kiểm tra list, search, export, batch và nested resource.
- Token-level: issuer, audience, scope, expiry, role change và revocation.
- Service-level: caller identity, delegated access và workload scope.
- Async: quyền lúc tạo job, lúc thực thi và sau khi thu hồi.
- Cache: truy cập chéo user hoặc tenant và invalidation sau thay đổi quyền.
- Versioning: API cũ có áp dụng cùng policy hay không.

### 16.3. Quy tắc an toàn

- Dùng tenant và dữ liệu thử nghiệm do tổ chức kiểm soát.
- Không dùng ID của khách hàng thật để thử truy cập chéo.
- Không đọc hoặc thay đổi dữ liệu ngoài tài khoản kiểm thử.
- Không chạy bulk export, delete hoặc giao dịch thật.
- Giới hạn request rate và số lượng object.
- Dừng khi response cho thấy dữ liệu không thuộc phạm vi.
- Lưu bằng chứng đã che dữ liệu cá nhân và credential.
- Ghi rõ endpoint, principal, action, resource giả lập và kết quả mong đợi.

Nếu phát hiện có thể truy cập chéo tenant hoặc object, dừng ở mức đủ để xác nhận vấn đề trong môi trường được phép và báo chủ sở hữu. Không mở rộng truy cập để thu thập thêm dữ liệu thật.

## 17. Logging và giám sát quyết định phân quyền

Log authorization cần giúp trả lời ai yêu cầu hành động gì trên tài nguyên nào, quyết định dựa trên policy nào và kết quả ra sao. Không ghi dữ liệu nhạy cảm không cần thiết.

Các trường có thể ghi:

| Trường | Mục đích |
|---|---|
| Request ID | Liên kết request qua các service |
| Subject / client | Danh tính đã xác minh |
| Tenant context | Phạm vi tenant đã xác định |
| Action | Hành động nghiệp vụ |
| Resource type và ID | Đối tượng bị tác động, có thể dùng ID đã che hoặc token hóa |
| Decision | Permit hoặc deny |
| Policy reference | Phiên bản hoặc rule được áp dụng |
| Reason code | Lý do quyết định ở mức an toàn |
| Timestamp | Thời điểm và múi giờ |
| Result | Thành công, thất bại hoặc bị từ chối |
| Source service | Thành phần thực hiện kiểm tra |

Không ghi access token, session cookie hoặc toàn bộ payload chỉ để hỗ trợ điều tra. Tránh để reason code tiết lộ sự tồn tại của object thuộc tenant khác cho người gọi; thông tin chi tiết có thể chỉ hiển thị trong log nội bộ có kiểm soát.

Cảnh báo có thể tập trung vào:

- Nhiều lần bị từ chối trên nhiều object hoặc tenant.
- Thay đổi role, membership hoặc policy bất thường.
- Service account gọi endpoint ngoài phạm vi.
- Bulk request tăng đột biến.
- API version cũ có lưu lượng trở lại.
- Quyền bị thu hồi nhưng vẫn có request thành công.
- Policy decision service lỗi hoặc fallback.
- Truy cập export, download hoặc dữ liệu nhạy cảm ngoài mẫu thông thường.

## 18. Quản lý vòng đời quyền và thay đổi API

Authorization thay đổi khi người dùng đổi vai trò, rời tổ chức, chuyển tenant, object đổi owner, hợp đồng kết thúc hoặc API thêm chức năng mới.

Các sự kiện cần kích hoạt rà soát:

- Tạo hoặc thay đổi role và permission.
- Thêm endpoint, method, field hoặc API version.
- Thay đổi schema hoặc model dữ liệu.
- Thêm service-to-service integration.
- Thay đổi tenant membership hoặc relationship.
- Tạo chức năng export, batch hoặc asynchronous job.
- Thay đổi policy engine hoặc nguồn thuộc tính.
- Thay đổi cache, gateway hoặc service mesh.
- Thu hồi credential hoặc chấm dứt nhà cung cấp.

Mỗi thay đổi API cần cập nhật ma trận endpoint và quyền. Pull request hoặc change review nên hỏi: action mới là gì, resource nào bị ảnh hưởng, ai được gọi, tenant boundary ra sao, field nào được đọc hoặc sửa, và test nào chứng minh policy đúng.

Các chỉ số theo dõi:

- Tỷ lệ endpoint có owner và policy được ghi nhận.
- Tỷ lệ endpoint có negative authorization tests.
- Số endpoint không có kiểm tra quyền rõ ràng.
- Số role hoặc permission không còn được sử dụng.
- Thời gian thu hồi quyền sau khi membership thay đổi.
- Số phát hiện BOLA, BFLA hoặc tenant isolation.
- Tỷ lệ API version cũ có policy tương đương.
- Số quyết định authorization lỗi hoặc dùng fallback.
- Thời gian xử lý phát hiện phân quyền.

Không dùng tỷ lệ test pass đơn lẻ làm bằng chứng đầy đủ. Test cần bao phủ nhiều subject, resource, action và context.

## 19. Ví dụ: phân quyền API đơn hàng multi-tenant

Giả sử nền tảng có API cho khách hàng, nhân viên hỗ trợ và dịch vụ vận chuyển. Mỗi đơn hàng thuộc một tenant; khách hàng chỉ xem đơn của mình; nhân viên hỗ trợ chỉ xem case được phân công; dịch vụ vận chuyển chỉ cập nhật trạng thái giao nhận theo hợp đồng tích hợp.

Ma trận policy:

| Subject | Action | Resource | Điều kiện |
|---|---|---|---|
| Customer | order.read | Order | Owner và tenant khớp |
| Customer | order.cancel | Order | Owner, tenant khớp và trạng thái cho phép |
| Support | order.read | Order | Case được assign và tenant được phép |
| Carrier service | shipment.update | Shipment | Workload identity và integration scope hợp lệ |
| Admin | order.override | Order | Role đặc quyền, phê duyệt và audit |

Luồng xử lý minh họa:

~~~mermaid
flowchart TD
    C[API request] --> AUTH[Verify token and principal]
    AUTH --> CTX[Resolve tenant and client context]
    CTX --> ACT[Identify action and resource]
    ACT --> PDP[Evaluate authorization policy]
    PDP -->|Deny| DENY[Return safe denial]
    PDP -->|Permit| PEP[Enforce at service layer]
    PEP --> DATA[Read or change scoped data]
    DATA --> RESP[Filter allowed response fields]
    PDP --> LOG[Authorization audit event]
    PEP --> LOG
~~~

Khi khách hàng yêu cầu GET /orders/{id}, service xác minh token, lấy principal và tenant từ nguồn tin cậy, truy vấn object trong phạm vi tenant, kiểm tra owner hoặc relationship, rồi chỉ trả về các trường được phép.

Khi nhân viên hỗ trợ yêu cầu đọc đơn hàng, policy kiểm tra case assignment và quyền hỗ trợ. Khi dịch vụ vận chuyển cập nhật trạng thái, API xác minh workload identity, audience, scope và quan hệ giữa shipment với đối tác đó. Mỗi đường có policy riêng dù cùng tác động đến một loại tài nguyên.

Nếu API có chức năng xuất nhiều đơn hàng, policy cần được áp dụng cho toàn bộ tập dữ liệu và giới hạn tenant. Nếu yêu cầu tạo job nền, worker phải mang theo requester và scope đã xác minh, đồng thời kiểm tra lại điều kiện cần thiết khi thực thi.

## 20. Sai lầm thường gặp

**Chỉ xác thực token mà không kiểm tra quyền.** Token hợp lệ xác nhận danh tính hoặc client, không tự cấp quyền trên mọi object. Thực hiện authorization cho action và resource cụ thể.

**Chỉ kiểm tra role ở route.** Role có thể cho phép chức năng nhưng không xác nhận quan hệ với object. Bổ sung object-level policy.

**Tin ID do client gửi.** ID chỉ định object, không chứng minh quyền. Xác minh ownership, tenant và relationship ở server-side.

**Dựa vào UUID để chống BOLA.** ID khó đoán không phải cơ chế phân quyền. Luôn kiểm tra policy.

**Serialize toàn bộ model.** Response có thể lộ field nội bộ. Dùng response schema và field allowlist.

**Ánh xạ body trực tiếp vào entity.** Mass assignment có thể thay đổi role hoặc trạng thái nhạy cảm. Dùng input DTO và kiểm tra quyền theo field.

**Tin tenant ID trong header hoặc body.** Client có thể thay giá trị. Xác định tenant từ identity và membership đã xác minh.

**Coi OAuth scope là quyền object.** Scope thường giới hạn nhóm API hoặc hành động. Vẫn cần kiểm tra resource và tenant.

**Bỏ quên batch và worker.** Một request được phép tạo job không có nghĩa worker được phép thực hiện mọi object trong payload. Mang context có xác minh và áp dụng policy khi thực thi.

**Không thu hồi cache hoặc session sau thay đổi quyền.** Quyền cũ có thể tiếp tục được dùng. Xác định thời gian hiệu lực và cơ chế invalidation.

**Chỉ kiểm thử người dùng anonymous.** Cần kiểm thử user khác nhau, role khác nhau, object khác nhau và tenant khác nhau.

**Tin gateway là lớp authorization duy nhất.** Service có thể được gọi qua đường khác hoặc cần ngữ cảnh object. Thực thi policy ở lớp có đủ thông tin và bảo vệ mọi đường gọi.

## 21. Checklist rà soát API authorization

- [ ] Có inventory endpoint, method, version và owner.
- [ ] Mỗi endpoint được gắn action, resource và policy.
- [ ] Authentication và authorization được phân biệt rõ.
- [ ] Function-level authorization áp dụng cho mọi chức năng đặc quyền.
- [ ] Object-level authorization kiểm tra ownership hoặc relationship.
- [ ] Property-level authorization giới hạn field đọc và ghi.
- [ ] Tenant context lấy từ nguồn tin cậy và được kiểm tra ở mọi truy vấn.
- [ ] List, search, export, batch và download dùng cùng ranh giới dữ liệu.
- [ ] RBAC, ABAC hoặc ReBAC có policy rõ ràng và được kiểm thử.
- [ ] OAuth scope và JWT claim được xác minh theo issuer, audience và thời hạn.
- [ ] Service-to-service có workload identity và quyền tối thiểu.
- [ ] Delegated access giữ đúng danh tính và quyền người dùng cuối.
- [ ] Worker và async job xác minh context tại thời điểm thực thi.
- [ ] GraphQL resolver và nested field có kiểm tra quyền.
- [ ] Cache key và invalidation tôn trọng subject, tenant và policy.
- [ ] API version cũ không bỏ qua policy mới.
- [ ] Có positive và negative authorization tests.
- [ ] Log decision không chứa token, cookie hoặc payload nhạy cảm.
- [ ] Thay đổi role, membership và policy có quy trình thu hồi.
- [ ] Có owner, bằng chứng, mức ưu tiên và lịch rà soát.

## 22. Đầu ra cần có

Một hoạt động rà soát API authorization nên tạo ra:

1. **Inventory API:** endpoint, method, version, owner, môi trường và loại resource.
2. **Ma trận quyền:** subject, action, resource, tenant, context và quyết định mong đợi.
3. **Bản đồ điểm thực thi:** gateway, middleware, service, repository, worker và policy engine.
4. **Mô hình tenant và relationship:** nguồn tenant context, ownership, membership và quan hệ chia sẻ.
5. **Ma trận thuộc tính:** field nào được đọc hoặc ghi theo role và điều kiện.
6. **Danh mục token và service identity:** issuer, audience, scope, client, workload và vòng đời.
7. **Kế hoạch kiểm thử:** positive/negative cases cho function, object, property, tenant, batch, async và cache.
8. **Báo cáo phát hiện:** bằng chứng, tác động, độ tin cậy, owner và khuyến nghị.
9. **Kế hoạch giám sát:** authorization decision log, cảnh báo, chỉ số và thời gian lưu.
10. **Quy trình quản lý thay đổi:** cập nhật policy khi thêm endpoint, field, role, tenant hoặc integration.

Các đầu ra phải liên kết được endpoint với action, action với resource, resource với tenant và quan hệ, rồi nối tới policy và bằng chứng kiểm thử. Khi một API mới được triển khai hoặc một quyền thay đổi, nhóm có thể xác định chính xác ai được phép làm gì, trên dữ liệu nào và tại điểm nào quyết định được thực thi.

Phân quyền API là kiểm soát xuyên suốt vòng đời của request và tài nguyên. Khi mỗi lớp xác minh đúng chủ thể, hành động, đối tượng, thuộc tính và ngữ cảnh, tổ chức có thể hạn chế truy cập trái phép, ngăn rò rỉ chéo tenant và phát hiện quyền dư thừa trước khi chúng trở thành đường tấn công.

