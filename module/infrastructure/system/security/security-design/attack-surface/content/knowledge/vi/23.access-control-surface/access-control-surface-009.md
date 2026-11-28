# Field-level access: kiểm soát quyền đọc và ghi từng trường dữ liệu

Field-level access là việc xác định một danh tính hoặc workload được phép thực hiện hành động nào trên từng trường dữ liệu của một đối tượng. Một API có thể cho phép người dùng xem một hồ sơ nhưng không cho phép họ đọc số định danh, lương, ghi chú nội bộ hoặc thông tin thanh toán. Tương tự, người dùng có thể sửa địa chỉ liên hệ nhưng không được tự thay đổi role, tenant ID, trạng thái xác minh hoặc hạn mức tín dụng.

Field-level access mở rộng mô hình authorization từ mức endpoint và object xuống mức property/field. Nếu chỉ kiểm tra người gọi có quyền truy cập /accounts/123 mà không kiểm tra từng thuộc tính trong response và request, API có thể trả dữ liệu quá mức hoặc chấp nhận cập nhật các trường nhạy cảm. Đây là nhóm rủi ro thường được gọi là **Broken Object Property Level Authorization (BOPLA)** trong OWASP API Security Top 10 2023; nó bao gồm các vấn đề trước đây thường được mô tả là excessive data exposure và mass assignment.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, cần kiểm kê trường dữ liệu theo phân loại nhạy cảm, chủ thể sở hữu, tenant, hành động, mục đích và kênh truy cập. Mục tiêu là chỉ trả về trường caller được phép đọc, chỉ nhận các trường caller được phép sửa, kiểm soát cả thao tác gián tiếp như lọc/sắp xếp/xuất dữ liệu, và bảo đảm cùng một policy được áp dụng nhất quán trên REST, GraphQL, batch job, event, cache và giao diện nội bộ.

## 1. Field-level access là gì?

Authorization có thể được thực hiện ở nhiều mức:

- **Function/endpoint-level:** caller có được gọi chức năng hoặc endpoint hay không?
- **Object-level:** caller có được truy cập bản ghi, tài nguyên hoặc đối tượng cụ thể hay không?
- **Field/property-level:** caller có được đọc, tạo, sửa, xóa hoặc sử dụng từng trường của đối tượng hay không?
- **Record/row-level:** caller có được truy cập tập bản ghi theo tenant, owner, team hoặc quan hệ hay không?

Các mức này bổ sung cho nhau. Người dùng có thể được phép mở hồ sơ khách hàng, nhưng chỉ xem tên và email; nhân viên hỗ trợ có thể xem số điện thoại đã che; nhân viên tài chính được xem số dư; chỉ một quy trình kiểm soát riêng mới được sửa trạng thái KYC.

Ví dụ một đối tượng tài khoản:

~~~json
{
  "id": "acct-123",
  "tenantId": "tenant-a",
  "displayName": "Nguyen An",
  "email": "an@example.test",
  "phone": "+84-900-000-000",
  "balance": 25000000,
  "creditLimit": 50000000,
  "riskScore": 72,
  "internalNote": "Manual review required",
  "role": "customer",
  "verified": true
}
~~~

Không phải mọi caller có thể đọc tài khoản đều được đọc tất cả các thuộc tính trên. Cũng không phải mọi trường có trong JSON đều được phép gửi ngược lại để cập nhật. Các trường tenantId, role, riskScore và verified thường do hệ thống hoặc quy trình đặc quyền quản lý; một form cập nhật thông tin cá nhân chỉ nên nhận các trường được thiết kế cho mục đích đó.

### 1.1. Đọc và ghi là hai quyền khác nhau

Quyền đọc và quyền ghi cần được định nghĩa riêng cho từng trường.

| Trường | Khách hàng đọc | Khách hàng sửa | Hỗ trợ đọc | Hỗ trợ sửa |
|---|---|---|---|---|
| displayName | Có | Có | Có | Theo quy trình |
| email | Có | Có, qua xác minh | Có thể che | Không trực tiếp |
| phone | Có thể che | Có, qua xác minh | Có thể che | Không trực tiếp |
| balance | Có thể xem số dư của mình | Không | Theo nhiệm vụ | Không |
| creditLimit | Không hoặc chỉ hiển thị hạn mức phù hợp | Không | Theo vai trò | Quy trình phê duyệt riêng |
| riskScore | Không | Không | Chỉ nhóm được duyệt | Hệ thống rủi ro |
| internalNote | Không | Không | Theo nhiệm vụ | Theo quy trình |
| role | Không | Không | Không cần trong luồng hỗ trợ thông thường | IAM/admin workflow |
| verified | Chỉ trạng thái công khai đã chọn | Không | Có thể xem | KYC workflow |

Không nên suy ra quyền ghi từ quyền đọc. Một caller được xem giá trị không có nghĩa họ được thay đổi giá trị đó; một caller được sửa một trường cũng không mặc nhiên được xem mọi dữ liệu liên quan.

## 2. Vì sao field-level access là attack surface?

API thường trả về object hoặc DTO có nhiều thuộc tính. Khi authorization chỉ được kiểm tra ở endpoint hoặc object, một response có thể chứa dữ liệu mà caller không cần và không được phép xem. Ở chiều ghi, framework có thể tự bind request JSON vào entity/model; nếu không lọc thuộc tính, caller có thể gửi thêm field ngoài form hợp lệ.

~~~mermaid
flowchart TD
    Client["Client / user / service"] --> Endpoint["Endpoint authorization"]
    Endpoint --> Object["Object / tenant authorization"]
    Object --> FieldRead["Field read policy"]
    FieldRead --> Response["Explicit response DTO"]
    Client --> Request["JSON / GraphQL input / batch"]
    Request --> FieldWrite["Field write policy"]
    FieldWrite --> Validation["Validation and business rules"]
    Validation --> Persist["Persist allowed changes"]
    Response --> Cache["Cache / export / event"]
    Persist --> Cache
~~~

Các trust boundary cần nhận diện:

- Caller và API gateway.
- API endpoint và service layer.
- Object/tenant policy và field policy.
- Request payload và domain model/entity.
- Database row/column và serializer.
- GraphQL resolver và nested object.
- API response và cache/CDN.
- Backend API và event/webhook/export.
- User interface và server-side authorization.
- Admin/support tooling và dữ liệu đặc quyền.

Field-level access bị bỏ sót khi nhóm chỉ review route, role hoặc object ownership mà không kiểm tra thuộc tính thực sự được đọc/ghi qua mọi kênh.

## 3. Những kiểu lỗi thường gặp

### 3.1. Excessive data exposure

API trả toàn bộ entity hoặc object lớn rồi dựa vào giao diện để ẩn field. Người dùng có thể gọi API trực tiếp, sửa query, xem network response hoặc dùng một client khác để đọc các thuộc tính bị ẩn trên màn hình.

Ví dụ response có email, phone, riskScore và internalNote, trong khi giao diện chỉ render displayName. Việc không hiển thị ở UI không ngăn dữ liệu đã được gửi đến client.

### 3.2. Mass assignment

API nhận JSON và bind trực tiếp vào entity/model. Caller có thể thêm các trường như role, tenantId, isAdmin, verified, ownerId hoặc creditLimit dù form giao diện không có các trường đó.

Ví dụ request dự kiến:

~~~json
{
  "displayName": "Nguyen An",
  "phone": "+84-900-000-000"
}
~~~

Request bị sửa có thể thêm:

~~~json
{
  "displayName": "Nguyen An",
  "phone": "+84-900-000-000",
  "role": "admin",
  "verified": true,
  "tenantId": "tenant-b"
}
~~~

Nếu server bind trực tiếp vào entity và lưu toàn bộ thuộc tính, caller có thể thay đổi trạng thái mà chỉ server hoặc quy trình đặc quyền mới được phép quản lý.

### 3.3. Field authorization chỉ áp dụng ở một endpoint

Một endpoint hồ sơ có thể che số điện thoại, nhưng endpoint export, search, GraphQL, report, mobile API hoặc internal endpoint lại trả đầy đủ. Policy chỉ đúng ở một đường đi sẽ không bảo vệ dữ liệu nếu cùng field có thể truy cập qua đường khác.

### 3.4. Kiểm tra role nhưng không kiểm tra ngữ cảnh

Một role SUPPORT có thể được phép xem một số field khi xử lý ticket được phân công. Nếu chỉ kiểm tra role mà không kiểm tra tenant, ticket assignment, purpose, thời gian hoặc trạng thái phiên làm việc, quyền có thể bị sử dụng rộng hơn nhiệm vụ.

### 3.5. Field nhạy cảm được suy ra qua side channel

Ngay cả khi giá trị field không xuất hiện trực tiếp, caller có thể suy ra thông tin qua:

- Bộ lọc tìm kiếm có thể truy vấn field bí mật.
- Sắp xếp theo field bị cấm và quan sát thứ tự kết quả.
- Tổng số bản ghi, count, facet hoặc aggregation.
- Thông báo validation khác nhau tùy giá trị bí mật.
- Response time, status code hoặc lỗi khác nhau.
- Cache key và nội dung cache dùng chung giữa người dùng.

Vì vậy, field-level access cần xem xét cả việc đọc trực tiếp và khả năng sử dụng field để truy vấn, phân loại hoặc suy luận.

## 4. Field inventory và phân loại dữ liệu

Trước khi viết policy, cần biết hệ thống có những field nào, thuộc đối tượng nào, ai sở hữu, được dùng ở đâu và nhạy cảm đến mức nào.

| Trường inventory | Nội dung cần ghi |
|---|---|
| Resource/model | Đối tượng hoặc aggregate chứa field |
| Field path | Tên field và đường dẫn lồng nhau, ví dụ customer.payment.cardLast4 |
| Data type | String, number, date, enum, object, collection hoặc binary |
| Classification | Public, internal, confidential, restricted hoặc phân loại tổ chức |
| Data subject | Người dùng, khách hàng, nhân viên, tenant hoặc tổ chức liên quan |
| Owner | Data owner và application owner |
| Purpose | Mục đích thu thập, xử lý và hiển thị |
| Read channels | REST, GraphQL, export, report, event, UI hoặc internal API |
| Write channels | Create, update, PATCH, bulk import, admin tool hoặc workflow |
| Query use | Filter, sort, search, group, aggregate hoặc join |
| Consumers | User, service, operator, support, analytics hoặc partner |
| Policy | Role, attribute, relationship, consent và business condition |
| Masking | Giá trị đầy đủ, che một phần, tokenized hoặc không trả |
| Retention | Thời gian lưu và yêu cầu xóa |
| Evidence | Schema, DTO, resolver, test, audit và policy version |

### 4.1. Phân loại dữ liệu

Một mô hình đơn giản:

- **Public:** được phép công bố rộng, ví dụ tên thương hiệu hoặc địa chỉ văn phòng công khai.
- **Internal:** chỉ dùng trong tổ chức, ví dụ mã quy trình hoặc thông tin vận hành không nhạy cảm.
- **Confidential:** dữ liệu cá nhân, thông tin khách hàng, dữ liệu kinh doanh hoặc thông tin hợp đồng.
- **Restricted:** credential, token, khóa bí mật, dữ liệu tài chính đặc biệt nhạy cảm, thông tin xác thực hoặc dữ liệu có tác động cao nếu lộ.

Phân loại cần dựa vào chính sách dữ liệu và luật/quy định áp dụng cho tổ chức. Một field có thể thay đổi phân loại theo ngữ cảnh: tên khách hàng trong danh bạ công khai có thể public, nhưng tên gắn với giao dịch hoặc hồ sơ điều tra có thể confidential.

### 4.2. Field path và quan hệ lồng nhau

Không chỉ inventory field ở cấp cao nhất. Một object có thể chứa nested object, collection hoặc reference:

~~~json
{
  "customer": {
    "profile": {
      "displayName": "Nguyen An",
      "dateOfBirth": "1990-01-01"
    },
    "paymentMethods": [
      {
        "brand": "VISA",
        "last4": "4242",
        "token": "opaque-payment-token"
      }
    ]
  }
}
~~~

Policy cần xác định quyền đối với customer.profile.dateOfBirth, customer.paymentMethods.last4 và customer.paymentMethods.token riêng biệt. Quyền xem object customer không đồng nghĩa quyền xem mọi field trong object con.

## 5. Mô hình authorization theo subject, resource, field, action và context

Một quyết định field-level access nên xét ít nhất năm thành phần:

1. **Subject:** ai hoặc workload nào đang yêu cầu?
2. **Resource:** đối tượng/bản ghi nào được truy cập?
3. **Field:** thuộc tính nào được yêu cầu?
4. **Action:** đọc, tạo, sửa, xóa, lọc, sắp xếp, export hay aggregate?
5. **Context:** tenant, owner, purpose, assignment, consent, environment, thời gian và trạng thái nghiệp vụ.

Có thể mô tả một policy decision:

~~~text
allow(subject, resource, field, action, context)
    only when:
      subject is authenticated
      AND subject may access resource
      AND field classification is permitted
      AND action is allowed for this field
      AND tenant/relationship/purpose conditions match
      AND no explicit deny applies
~~~

Mặc định nên deny. Chỉ cho phép field và action đã được xác định. Nếu policy engine không trả kết quả, context thiếu hoặc service không lấy được thông tin cần thiết, xử lý theo hướng fail closed cho dữ liệu nhạy cảm.

### 5.1. RBAC

Role-Based Access Control gán quyền theo vai trò. Ví dụ CUSTOMER, SUPPORT, FINANCE, HR hoặc SECURITY_ADMIN.

RBAC hữu ích khi nhóm caller có nhiệm vụ ổn định, nhưng role đơn thuần có thể quá rộng. Một nhân viên hỗ trợ không nhất thiết được xem mọi hồ sơ khách hàng; một nhân viên tài chính không cần đọc ghi chú nhân sự.

### 5.2. ABAC

Attribute-Based Access Control xét thuộc tính của subject, resource, field và context. Ví dụ:

- Nhân viên hỗ trợ chỉ xem số điện thoại đầy đủ khi đang xử lý ticket được phân công.
- Nhân viên HR chỉ xem trường lương của nhân viên thuộc đơn vị mình quản lý.
- Người dùng chỉ đọc field hồ sơ thuộc tài khoản của mình.
- Service analytics chỉ đọc field đã pseudonymize trong purpose được phê duyệt.

ABAC giúp biểu diễn policy theo ngữ cảnh, nhưng cần quản lý chất lượng attribute, nguồn dữ liệu, freshness và cách xử lý khi attribute thiếu.

### 5.3. ReBAC

Relationship-Based Access Control dựa trên quan hệ giữa subject và resource, ví dụ owner, member, manager, delegate, assigned agent hoặc project collaborator.

Field policy có thể yêu cầu quan hệ phù hợp trước khi xét field. Ví dụ người quản lý được xem thông tin liên hệ của thành viên trong nhóm, nhưng chỉ HR mới được xem compensation.

### 5.4. Kết hợp policy

Một hệ thống thường kết hợp RBAC, ABAC và ReBAC. Ví dụ:

| Điều kiện | Policy |
|---|---|
| Caller là customer | Chỉ field hồ sơ thuộc chính caller |
| Caller là support | Chỉ field phục vụ ticket được phân công |
| Caller là finance | Field tài chính trong tenant/đơn vị được giao |
| Caller là service analytics | Chỉ field được phê duyệt cho analytics purpose |
| Caller là administrator | Quyền đặc biệt theo nhiệm vụ, có step-up và audit |

Role admin không nên trở thành quyền đọc mọi field vô thời hạn. Quyền đặc biệt cần scope, lý do, thời hạn và audit phù hợp.

## 6. Quyền theo hành động, không chỉ theo field

Một field có thể bị sử dụng theo nhiều cách. Policy nên định nghĩa action riêng:

- read: trả giá trị cho caller.
- create: cho phép đặt giá trị khi tạo object.
- update: cho phép thay đổi giá trị.
- delete: cho phép xóa hoặc làm trống field.
- filter/search: cho phép dùng field trong điều kiện truy vấn.
- sort: cho phép sắp xếp kết quả theo field.
- aggregate/group: cho phép tính count, sum, average, min/max hoặc nhóm theo field.
- export: cho phép đưa field vào file hoặc báo cáo.
- subscribe: cho phép nhận thay đổi field qua event/webhook/stream.
- delegate: cho phép chuyển quyền hoặc chia sẻ field với caller khác.

Ví dụ, một user có thể đọc balance nhưng không được lọc theo riskScore, export internalNote hoặc đăng ký webhook chứa dateOfBirth. Quyền đọc một màn hình không nên tự động mở quyền sử dụng field trong mọi query và kênh dữ liệu.

## 7. Thiết kế response: chỉ trả field được phép

### 7.1. Dùng DTO/view model rõ ràng

Không serialize trực tiếp JPA entity, ORM model hoặc object domain đầy đủ ra API. Tạo response DTO chỉ chứa field cần thiết cho use case và chỉ thêm field sau khi policy đã được đánh giá.

Ví dụ Java:

~~~java
public record CustomerSummary(
    String id,
    String displayName,
    String maskedPhone
) {}

public CustomerSummary toSummary(Customer customer, AccessContext context) {
    String phone = fieldPolicy.canRead(
        context, customer, "phone"
    ) ? maskForRole(customer.getPhone(), context) : null;

    return new CustomerSummary(
        customer.getId(),
        customer.getDisplayName(),
        phone
    );
}
~~~

Đây là ví dụ khái niệm; trong hệ thống thực tế, nên dùng một response projection riêng cho từng use case và tránh trả field null nếu null có thể gây hiểu nhầm giữa “không có dữ liệu” và “không được phép xem”. Có thể bỏ field khỏi response hoặc trả cấu trúc có chủ đích theo API contract.

### 7.2. Allowlist thay vì denylist

Nếu serializer tự động trả mọi field trừ vài field bị loại, field mới được thêm vào model có thể vô tình xuất hiện trong API. Allowlist response DTO giúp field mới không tự động trở thành dữ liệu public.

Không nên dựa vào:

- Ẩn field trong frontend.
- CSS hoặc component không render field.
- Chặn một vài tên property bằng serializer chung.
- Dùng entity làm response vì “hiện tại chỉ có vài field”.
- Dựa vào client gửi fields=name,email như cơ chế authorization.

Client có thể yêu cầu subset field để tối ưu payload, nhưng server vẫn phải kiểm tra caller được phép đọc từng field trong subset đó.

### 7.3. Masking và redaction

Masking hữu ích khi caller cần một phần dữ liệu để nhận diện hoặc hỗ trợ, ví dụ chỉ hiển thị bốn số cuối. Masking không thay thế authorization: nếu caller không có quyền biết field tồn tại, đôi khi nên bỏ hẳn field thay vì trả giá trị đã che.

Các cách xử lý:

- Omit: không trả field.
- Mask: chỉ trả một phần giá trị.
- Tokenize: trả reference không thể suy ra giá trị gốc nếu không có dịch vụ được cấp quyền.
- Aggregate: trả số liệu tổng hợp có kiểm soát.
- Redact: thay giá trị bằng placeholder theo contract.

Không dùng masking không nhất quán giữa các endpoint. Nếu cùng một field được che trong profile API nhưng xuất hiện đầy đủ trong export hoặc GraphQL, policy vẫn bị phá vỡ.

## 8. Kiểm soát request và mass assignment

### 8.1. Dùng input DTO riêng

Request DTO chỉ nên khai báo những field caller được phép gửi cho use case đó. Không bind trực tiếp request body vào entity hoặc object có các field quản trị.

Ví dụ:

~~~java
public record UpdateContactRequest(
    @NotBlank String displayName,
    @Pattern(regexp = "^\\+?[0-9 -]{7,20}$") String phone
) {}

public void updateContact(
    Customer customer,
    UpdateContactRequest request,
    AccessContext context
) {
    fieldPolicy.requireWrite(context, customer, "displayName");
    fieldPolicy.requireWrite(context, customer, "phone");

    customer.setDisplayName(request.displayName());
    customer.setPhone(request.phone());
}
~~~

Ví dụ chỉ cập nhật hai field được định nghĩa. role, tenantId, verified, riskScore hoặc creditLimit không có trong request DTO này nên không thể được cập nhật qua use case contact update.

### 8.2. Xử lý field không được phép

Khi request chứa field ngoài contract, tổ chức có thể:

- Từ chối toàn bộ request bằng validation error.
- Bỏ qua field không được hỗ trợ theo contract có ghi rõ.
- Từ chối riêng field bị cấm và không ghi bất kỳ thay đổi nào.

Với field nhạy cảm hoặc field đặc quyền, từ chối rõ ràng thường giúp phát hiện hành vi bất thường. Không âm thầm chấp nhận payload nhưng bỏ qua một số field nếu client cần biết cập nhật đã được áp dụng hay chưa.

### 8.3. PATCH và phân biệt absent/null

PATCH có thể mang ý nghĩa:

- Field không xuất hiện: caller không yêu cầu thay đổi.
- Field xuất hiện với giá trị: caller yêu cầu đặt giá trị.
- Field xuất hiện với null: caller yêu cầu xóa/clear giá trị, nếu contract cho phép.

Nếu framework ánh xạ absent và null thành cùng một trạng thái, có thể xảy ra lỗi authorization hoặc ghi đè dữ liệu ngoài ý muốn. Cần dùng patch model có thể phân biệt ba trạng thái, validate field theo policy và kiểm tra business rule trước khi persist.

### 8.4. Không tin hidden field hoặc client-side validation

Giá trị hidden trong HTML/JSON, disabled input, mobile app model và schema phía client đều có thể bị sửa. Server phải xác định field nào được phép ghi cho từng caller và từng use case. Client validation chỉ cải thiện trải nghiệm, không phải security boundary.

## 9. Field-level access trong REST API

REST API có thể trả một resource hoặc nhiều resource. Cần áp dụng field policy ở response và request cho:

- GET detail/list.
- POST create.
- PUT replace.
- PATCH partial update.
- DELETE và soft delete.
- Bulk import/export.
- Search/filter/sort.
- Nested resource và relationship endpoint.
- Download report hoặc attachment metadata.

### 9.1. Field selection

Một số API cho phép client yêu cầu field cụ thể qua query parameter, ví dụ fields=id,name,email. Đây là tối ưu payload, không phải authorization. Server cần giao tập field yêu cầu với allowlist theo caller, resource và action.

Nếu client yêu cầu field không được phép, cần có contract rõ ràng: từ chối request, bỏ field đó và ghi audit, hoặc trả lỗi field-specific. Không được trả field cấm chỉ vì client biết tên property.

### 9.2. Nested resource

Ví dụ /customers/123/orders có thể trả order cùng customer contact, payment details và internal note. Quyền xem order không tự động cho phép xem toàn bộ field của customer hoặc payment object được liên kết.

Mỗi nested object cần được kiểm tra:

- Caller có quyền truy cập object con không?
- Field con có được phép theo purpose không?
- Quan hệ có thuộc cùng tenant/owner không?
- Có field được derive từ object khác không?
- Pagination/expansion có làm lộ thêm dữ liệu không?

### 9.3. Bulk endpoint

Bulk API có thể xử lý nhiều record và nhiều field trong một request. Cần kiểm tra quyền cho từng record và từng field, không chỉ kiểm tra quyền một lần ở đầu request. Cần quy định rõ xử lý partial success, atomicity và audit để tránh một phần request ghi thành công ngoài ý muốn.

## 10. Field-level access trong GraphQL

GraphQL cho phép client chọn field, lồng nhiều quan hệ, dùng fragment, alias và query nhiều object trong một request. Điều này tạo bề mặt lớn nếu authorization chỉ được thực hiện ở root resolver.

### 10.1. Resolver-level authorization

Mỗi field nhạy cảm cần policy tại resolver hoặc một lớp policy được gọi bởi resolver. Không nên cho rằng nếu caller được truy cập customer thì họ được truy cập mọi field con.

Ví dụ schema:

~~~graphql
type Customer {
  id: ID!
  displayName: String!
  email: String
  phone: String
  riskScore: Int
  internalNote: String
}
~~~

Resolver có thể trả displayName cho customer, email theo consent và riskScore chỉ cho nhóm fraud/risk được cấp quyền. Field nhạy cảm cần kiểm tra quyền dựa trên caller, customer object, field và purpose.

### 10.2. Fragment, alias và nested query

Test authorization phải bao gồm:

- Field được gọi trực tiếp.
- Field nằm trong fragment.
- Alias của field.
- Nested relation sâu nhiều cấp.
- Query nhiều root object.
- Batch/DataLoader.
- Subscription field.
- Field resolver được tái sử dụng ở nhiều schema path.

Nếu policy chỉ được đặt ở một resolver root, fragment hoặc nested resolver có thể đi qua đường chưa được bảo vệ.

### 10.3. Query complexity và data exposure

GraphQL query có thể yêu cầu nhiều field và object lồng nhau. Cần giới hạn depth, complexity, alias count, batch size và response size. Tuy nhiên, giới hạn complexity không thay thế field authorization; một query nhỏ vẫn có thể yêu cầu một field bí mật.

Không dựa vào việc ẩn field trong introspection như cơ chế chính. Nếu schema public không nên tiết lộ field, có thể tách schema theo consumer hoặc hạn chế introspection theo policy, nhưng resolver/server vẫn phải kiểm tra quyền thực tế.

## 11. Field-level access trong database và data layer

Một số hệ thống thực hiện policy ở service layer; hệ thống khác dùng database row-level security, column privileges, views hoặc stored procedure. Cần xác định nơi policy được thực thi và tránh có đường truy cập bỏ qua lớp đó.

### 11.1. Column-level privileges và views

Database có thể giới hạn quyền đọc/ghi theo column hoặc tạo view chỉ chứa field cần thiết. Cách này hữu ích cho service account, reporting và data access có phạm vi ổn định.

Tuy nhiên:

- Một database role dùng chung cho mọi user có thể làm mất ngữ cảnh caller.
- View không đủ nếu service vẫn truy cập bảng gốc bằng credential khác.
- Stored procedure cần kiểm soát parameter, execution privilege và definer/invoker behavior.
- Query động có thể chọn column ngoài dự kiến nếu quyền không được giới hạn.
- ORM lazy loading có thể tải field/relationship ngoài projection.

### 11.2. Row-level và field-level kết hợp

Row-level security xác định record nào caller được truy cập. Field-level policy xác định thuộc tính nào của record đó caller được đọc/ghi. Hai lớp phải được kiểm tra đồng thời.

Ví dụ: nhân viên có thể truy cập hồ sơ nhân sự thuộc team của mình, nhưng chỉ HR được xem lương và chỉ payroll service được cập nhật tài khoản nhận lương.

### 11.3. Projection và query shaping

Chỉ truy vấn những column cần thiết cho use case giúp giảm dữ liệu trong memory, log và serializer. Projection cũng giúp tránh lazy-loading không cần thiết và giảm nguy cơ lộ field do entity serialization.

Query shaping không thay thế policy. Caller không được phép đọc field vẫn phải bị chặn nếu có endpoint hoặc query khác có thể lấy field đó.

## 12. Filter, sort, search, aggregate và side channel

Field-level authorization cần bao phủ cách field được dùng trong truy vấn, không chỉ response body.

Ví dụ, caller không được xem riskScore nhưng có thể gửi sort=riskScore và quan sát thứ tự record. Hoặc caller không được xem salary nhưng có thể lọc salary>100000000 rồi suy ra nhân viên nào thỏa điều kiện.

Kiểm soát:

- Allowlist field được phép filter/search/sort/group.
- Kiểm tra field và operator trước khi tạo query.
- Giới hạn aggregate trên field nhạy cảm.
- Xem xét count/facet có thể tiết lộ membership.
- Không trả error message phân biệt quá chi tiết theo giá trị bí mật.
- Giới hạn tần suất truy vấn suy luận.
- Dùng ngưỡng/aggregation policy hoặc privacy-preserving method khi phù hợp.
- Ghi audit truy vấn nhạy cảm và export lớn.

Nếu API cho phép filter theo field nhưng không trả field đó, cần đánh giá liệu hành vi filter có tiết lộ thông tin ngoài mục đích hay không. Có trường hợp cho phép một hệ thống nội bộ lọc theo field nhưng chỉ trả kết quả tổng hợp; điều này cần policy riêng và giới hạn truy vấn.

## 13. Cache, CDN và dữ liệu đã được lọc

Field-level authorization có thể bị phá vỡ nếu response đã lọc theo caller được cache rồi phục vụ cho caller khác.

Rủi ro:

- Cache key không bao gồm tenant, identity hoặc permission context.
- CDN cache response riêng tư vì thiếu Cache-Control phù hợp.
- Shared application cache giữ object đầy đủ rồi trả trực tiếp.
- Cache không invalidated khi role, consent hoặc relationship thay đổi.
- GraphQL DataLoader cache theo object ID nhưng không theo caller/context.
- Fragment hoặc partial response được ghép từ cache có mức quyền khác.

Kiểm soát:

- Không cache response nhạy cảm trong shared cache nếu không có partitioning an toàn.
- Cache key phải phản ánh mọi yếu tố ảnh hưởng kết quả policy.
- Ưu tiên cache dữ liệu gốc trong backend rồi áp dụng authorization khi trả response.
- Không lưu response đã lọc cho user A để phục vụ user B.
- Đặt TTL và invalidation phù hợp với thay đổi permission.
- Kiểm tra Cache-Control, Vary và CDN behavior.
- Partition DataLoader/cache theo request hoặc security context khi cần.

Không dùng cache như nơi lưu quyết định authorization dài hạn nếu quyền có thể thay đổi trong thời gian ngắn.

## 14. Export, report, event và webhook

Field có thể được phát ra ngoài API response thông thường qua:

- CSV/XLSX/PDF export.
- Scheduled report và dashboard.
- Email notification.
- Webhook và event bus.
- CDC/data warehouse pipeline.
- Search index.
- Audit log và support bundle.
- Mobile push hoặc integration partner.

Một API đã lọc field đúng nhưng export job lấy toàn bộ entity vẫn tạo ra data exposure. Policy cần được áp dụng ở nơi dữ liệu được tạo và ở nơi người nhận được phép tiêu thụ.

Kiểm soát:

- Có schema export riêng theo purpose và role.
- Kiểm tra quyền theo từng field và từng record trước khi tạo file.
- Giới hạn recipient, tenant, scope và thời hạn download.
- Không đưa restricted field vào event nếu consumer không cần.
- Dùng event contract versioned và data minimization.
- Ghi audit ai tạo, ai tải và ai nhận export.
- Mã hóa file, giới hạn retention và xóa file tạm.
- Xem lại search index và data warehouse có giữ field đã bị ẩn ở API không.

Khi một quyền bị thu hồi, cần xem xét dữ liệu đã xuất hoặc event đã phát trước đó. Thu hồi quyền truy cập API không tự động xóa bản sao đã được consumer nhận.

## 15. Masking, tokenization và data minimization

Masking giảm lượng thông tin được trả, nhưng không phải giải pháp chung cho mọi field.

Ví dụ:

- Email có thể hiển thị một phần để xác nhận tài khoản.
- Số điện thoại có thể chỉ hiện bốn số cuối.
- Payment card chỉ trả brand và last4; không trả PAN hoặc token nội bộ.
- National identifier có thể chỉ hiển thị hậu tố theo quy định.
- Salary hoặc risk score có thể bị loại bỏ hoàn toàn khỏi API của người dùng.

Chọn cách xử lý theo mục đích và classification:

| Cách xử lý | Khi phù hợp | Lưu ý |
|---|---|---|
| Omit | Caller không cần biết field | Giảm tiết lộ cả giá trị lẫn sự tồn tại |
| Mask | Caller cần nhận diện một phần | Tránh mask có thể đảo ngược hoặc suy ra bằng brute force |
| Tokenize | Consumer cần reference | Bảo vệ token vault và mapping |
| Aggregate | Nhu cầu thống kê | Đánh giá small group và inference risk |
| Encrypt | Cần lưu/truyền dữ liệu bảo mật | Encryption không thay authorization khi giải mã |
| Redact | Log/report không cần giá trị | Áp dụng nhất quán mọi sink |

Data minimization nên được thực hiện từ schema và data flow. Đừng thu thập hoặc phát ra field nếu use case không cần.

## 16. Admin, support và break-glass access

Admin/support thường có nhu cầu truy cập nhiều field hơn user thông thường. Quyền rộng có thể cần thiết cho một số nhiệm vụ nhưng tạo rủi ro nội bộ và rủi ro khi tài khoản bị chiếm.

Kiểm soát:

- Tách role support, finance, HR, security admin và platform admin.
- Giới hạn theo tenant, team, ticket, case hoặc purpose.
- Dùng just-in-time elevation cho field restricted.
- Yêu cầu MFA/step-up authentication trước thao tác nhạy cảm.
- Bắt buộc lý do truy cập và gắn với ticket/case khi phù hợp.
- Ghi audit field/action/resource/principal, không ghi giá trị nhạy cảm vào audit.
- Có approval hai người cho thao tác đặc biệt.
- Tự động hết hạn quyền và review quyền định kỳ.
- Cảnh báo truy cập số lượng lớn hoặc ngoài giờ/baseline.

Break-glass phải có quy trình cấp quyền, giám sát, thời hạn, thu hồi và review sau sự kiện. Không dùng một tài khoản admin dùng chung hoặc quyền đọc mọi field vô thời hạn.

## 17. Multi-tenant và field-level access

Trong hệ thống multi-tenant, policy cần xác minh tenant trước khi kiểm tra field. Không tin tenantId do client gửi để quyết định phạm vi dữ liệu.

Ví dụ:

- Tenant A có thể xem trường hợp đồng của chính tenant A.
- User trong tenant A chỉ xem thông tin hồ sơ theo membership/relationship.
- Finance role trong tenant A có thể đọc field invoice; customer support chỉ xem field phục vụ ticket.
- Platform support có thể truy cập một số field theo case và thời gian được duyệt.

Kiểm soát:

- Lấy tenant context từ authenticated identity hoặc trusted gateway claim đã xác minh.
- Kiểm tra object thuộc tenant trước khi trả field.
- Không cho client ghi đè tenant ID trong request.
- Bao gồm tenant/security context trong query, cache và DataLoader.
- Test IDOR/BOLA và BOPLA kết hợp giữa các tenant.
- Kiểm tra export, event, search index và background job giữ đúng tenant boundary.

Field-level policy không bù được lỗi row-level/tenant isolation. Nếu caller đã truy cập sai object, kiểm tra field bên trong object không đủ để bảo vệ dữ liệu tenant khác.

## 18. Logging, telemetry và audit cho field access

Audit cần cho biết ai truy cập field nào, hành động gì, trên resource nào, theo policy nào và trong context nào. Không ghi lại giá trị field nhạy cảm chỉ để chứng minh đã truy cập.

Sự kiện nên ghi:

- Principal/service identity và tenant context.
- Resource type/ID hoặc reference đã pseudonymize.
- Field path hoặc nhóm classification.
- Action: read, update, export, filter, aggregate hoặc subscribe.
- Decision: allow/deny và policy version.
- Purpose/ticket/approval reference nếu có.
- Timestamp, request ID, source service và client channel.
- Bulk/export size và số record.
- Admin elevation, policy change và exception.

Tránh log:

- Password, token, private key hoặc session.
- Giá trị đầy đủ của PII/financial/restricted field.
- Payload request/response nguyên vẹn nếu có dữ liệu nhạy cảm.
- Heap dump, export file hoặc attachment.

Theo dõi tín hiệu:

- Một user đọc lượng lớn field restricted.
- Một support account truy cập nhiều tenant hoặc case ngoài assignment.
- Request thường xuyên thử field không được phép.
- Export lớn chứa field nhạy cảm.
- Role/policy thay đổi ngay trước khi truy cập dữ liệu.
- Field mới xuất hiện trong response sau schema/model change.
- Cache trả field không phù hợp với caller.
- GraphQL query dùng alias/fragment để truy cập field bị giới hạn.

## 19. Kiểm thử field-level authorization

Kiểm thử cần có cả positive và negative cases, theo từng action và channel. Một user có quyền đọc một field không nên tự động được quyền đọc mọi field khác hoặc sửa field đó.

### 19.1. Ma trận kiểm thử

Tạo test principal theo vai trò, tenant, quan hệ và purpose:

| Principal | Resource | Field | Action | Kết quả mong đợi |
|---|---|---|---|---|
| Customer A | Hồ sơ A | displayName | read | Allow |
| Customer A | Hồ sơ A | internalNote | read | Deny/omit |
| Customer A | Hồ sơ A | role | update | Deny |
| Customer A | Hồ sơ B | email | read | Deny ở object/tenant layer |
| Support A có ticket | Hồ sơ A | phone | read | Allow theo policy, có audit |
| Support A không có ticket | Hồ sơ A | phone | read | Deny |
| Finance A | Invoice A | amount | read | Allow |
| Finance A | Hồ sơ A | riskScore | read | Deny nếu không thuộc nhiệm vụ |
| Analytics service | Hồ sơ A | email | export | Deny hoặc chỉ nhận tokenized value |

### 19.2. Test request tampering

- Thêm field đặc quyền vào POST/PUT/PATCH.
- Gửi field lồng nhau không có trong DTO.
- Thử đổi owner ID, tenant ID, role và status.
- Gửi null, empty string, zero hoặc enum khác để kiểm tra semantics.
- Gửi field bị cấm trong bulk update.
- Gửi field name có khác biệt chữ hoa/chữ thường hoặc alias nếu parser hỗ trợ.
- Gửi unknown field và kiểm tra server xử lý đúng contract.

### 19.3. Test response tampering và channel coverage

- Gọi API trực tiếp thay vì dùng UI.
- Thử query fields, expand và nested resource.
- Dùng GraphQL fragment, alias, nested query và batch.
- Kiểm tra export, report, search, webhook và event.
- Kiểm tra cache giữa hai principal có quyền khác nhau.
- Thử filter/sort/aggregate theo field bị cấm.
- Kiểm tra lỗi và response timing có tiết lộ giá trị không.

### 19.4. Test policy regression

Khi thêm field mới vào model/schema:

- Field có classification và owner chưa?
- Field có mặc định bị omit/deny không?
- DTO có tự động serialize field mới không?
- GraphQL schema/resolver có expose field mới không?
- Export/event/cache có thêm field ngoài ý muốn không?
- Test matrix có case allow/deny tương ứng không?

Field mới phải bị deny/omit cho đến khi có policy rõ ràng. Đây là cách giảm nguy cơ model evolution vô tình mở rộng attack surface.

## 20. Ví dụ thực tế: cập nhật hồ sơ khách hàng

Một ứng dụng CRM có endpoint PATCH /customers/{id}. Người dùng được phép cập nhật tên hiển thị và số điện thoại của chính họ. Nhân viên hỗ trợ có thể xem số điện thoại đầy đủ khi xử lý ticket được phân công. Bộ phận KYC quản lý trạng thái xác minh; hệ thống risk quản lý risk score; IAM quản lý role.

### 20.1. Thiết kế policy

| Field | Customer | Support có ticket | KYC | Risk service | IAM |
|---|---|---|---|---|---|
| displayName read | Own | Assigned case | Theo nhiệm vụ | Không cần | Không cần |
| displayName update | Own | Theo quy trình | Theo quy trình | Không | Không |
| phone read | Mask/own | Full theo ticket | Theo nhiệm vụ | Không cần | Không cần |
| phone update | Own, qua xác minh | Không trực tiếp | Theo quy trình | Không | Không |
| verified update | Không | Không | Có | Không | Không |
| riskScore read | Không | Không | Theo nhiệm vụ | Có | Không |
| riskScore update | Không | Không | Không | Có theo service policy | Không |
| role update | Không | Không | Không | Không | Có qua IAM workflow |
| internalNote read | Không | Theo ticket/purpose | Theo nhiệm vụ | Không cần | Không cần |

### 20.2. Luồng cập nhật an toàn

1. Xác thực caller và lấy subject/tenant context từ identity đã xác minh.
2. Tải customer theo ID đồng thời kiểm tra row-level/tenant ownership.
3. Parse request thành UpdateContactRequest chỉ có displayName và phone.
4. Kiểm tra field-level write policy cho từng field.
5. Kiểm tra phone verification và business rule.
6. Chỉ áp dụng hai thay đổi được cho phép.
7. Persist và ghi audit field/action/resource/policy decision.
8. Tạo response DTO theo field-level read policy của caller.
9. Đảm bảo cache/event chỉ chứa field cần thiết cho consumer tương ứng.

Nếu caller thêm verified, riskScore, role hoặc tenantId, request phải bị từ chối theo contract. Không được bind payload vào entity rồi hy vọng database hoặc UI sẽ ngăn thay đổi.

## 21. Baseline bảo mật cho field-level access

| Miền | Baseline khuyến nghị |
|---|---|
| Inventory | Mỗi field có classification, owner, purpose và channel sử dụng |
| Default | Deny/omit field mới cho đến khi policy được xác định |
| Read | Response DTO/projection theo allowlist và caller context |
| Write | Input DTO riêng cho từng use case; không bind trực tiếp entity |
| Object/tenant | Kiểm tra object và tenant trước field policy |
| Policy | Subject + resource + field + action + context; RBAC/ABAC/ReBAC khi phù hợp |
| Nested data | Policy áp dụng cho từng field path và quan hệ con |
| Query | Kiểm soát filter, search, sort, aggregate và count |
| GraphQL | Authorization ở field resolver, bao gồm nested/alias/fragment/subscription |
| PATCH | Phân biệt absent, null và explicit value |
| Masking | Dùng omit/mask/tokenize/aggregate theo classification và purpose |
| Cache | Partition theo security context hoặc áp dụng authorization trước khi trả |
| Export/event | Schema tối thiểu, kiểm tra field/record và recipient |
| Admin | JIT, step-up, purpose, approval và audit |
| Logging | Ghi metadata quyết định, không ghi giá trị nhạy cảm |
| Testing | Ma trận positive/negative theo role, tenant, field, action và channel |
| Lifecycle | Review khi schema, DTO, resolver, model hoặc policy thay đổi |

Ngoại lệ cần owner, purpose, field cụ thể, action, resource scope, thời hạn và biện pháp bù trừ. Không dùng một quyền read all fields lâu dài chỉ để giải quyết nhu cầu support ngắn hạn.

## 22. Quy trình review field-level access có kiểm soát

Một đợt review có thể thực hiện theo thứ tự:

1. **Chốt phạm vi:** service, API, object, tenant, user type, environment và channel.
2. **Lập field inventory:** field path, classification, owner, purpose, read/write và nơi sử dụng.
3. **Vẽ data flow:** request → API → policy → data layer → response/cache/export/event.
4. **Xác định policy context:** subject, resource, relationship, tenant, purpose, consent và trạng thái nghiệp vụ.
5. **Kiểm tra object authorization:** caller có quyền truy cập đúng record trước khi kiểm tra field không?
6. **Kiểm tra read path:** serializer, DTO, projection, GraphQL resolver và nested object.
7. **Kiểm tra write path:** input DTO, mass assignment, PATCH semantics, bulk import và workflow.
8. **Kiểm tra query use:** filter, sort, search, aggregate, count và side channel.
9. **Kiểm tra kênh phụ:** cache, CDN, export, report, webhook, event, log và data warehouse.
10. **Kiểm tra policy enforcement:** default deny, policy failure, attribute freshness và service-to-service identity.
11. **Chạy test matrix:** principal × resource × field × action × channel.
12. **Mô hình hóa attack path:** caller → object access → field resolver/mapper → sensitive field → cache/export/consumer.
13. **Khắc phục:** tách DTO, policy, projection, cache partition và schema contract.
14. **Xác minh lại:** kiểm tra field được phép và field bị cấm qua mọi kênh trong phạm vi.

Chỉ kiểm thử trên API, tenant, tài khoản và môi trường thuộc phạm vi được phép. Dùng dữ liệu giả lập và test identity; không đọc hoặc sửa field nhạy cảm của khách hàng thật để chứng minh lỗ hổng.

## 23. Checklist kiểm thử

| Trường hợp | Kết quả mong đợi |
|---|---|
| User đọc field public của object thuộc mình | Allow |
| User đọc field restricted của object thuộc mình | Deny/omit/mask theo policy |
| User đọc object thuộc tenant khác | Deny ở object/tenant layer |
| User gửi role/tenantId/verified trong PATCH | Request bị từ chối theo contract |
| User gửi field lồng nhau không được phép | Deny; không có thay đổi một phần ngoài ý muốn |
| Field mới được thêm vào entity | Không tự xuất hiện trong response |
| Client yêu cầu field cấm qua fields parameter | Field không được trả |
| GraphQL alias/fragment yêu cầu field restricted | Resolver vẫn deny |
| GraphQL nested relation vượt tenant boundary | Deny |
| User sort/filter theo field bí mật | Deny hoặc xử lý theo policy riêng |
| Export tạo file cho caller | Chỉ chứa field và record được phép |
| Event/webhook phát ra | Chỉ có field consumer cần và được phép |
| Cache response user A được gọi bởi user B | Không trả dữ liệu theo quyền của A |
| Support truy cập field theo ticket | Chỉ allow khi assignment/purpose hợp lệ |
| Support truy cập ngoài ticket | Deny và audit |
| PATCH gửi null | Áp dụng semantics rõ ràng và kiểm tra quyền xóa |
| Bulk update chứa một field cấm | Không ghi field cấm; atomicity/partial result theo contract |
| Policy service lỗi hoặc thiếu context | Fail closed cho field nhạy cảm |
| Admin elevation hết hạn | Quyền field đặc biệt bị thu hồi |
| Audit field access | Có principal/resource/field/action/decision, không chứa giá trị nhạy cảm |

Lưu test identity, tenant, resource reference, field path, action, channel, policy version, kết quả và thời điểm. Không ghi giá trị PII, secret hoặc payload đầy đủ vào báo cáo.

## 24. Sai lầm thường gặp

- **Chỉ kiểm tra endpoint:** caller có thể được phép gọi API nhưng không được phép đọc mọi field.
- **Chỉ kiểm tra object ownership:** sở hữu object không đồng nghĩa quyền xem hoặc sửa tất cả thuộc tính.
- **Ẩn field ở frontend:** dữ liệu đã gửi trong response vẫn có thể được đọc.
- **Serialize trực tiếp entity:** field mới thêm vào model có thể tự động lộ ra API.
- **Bind request vào entity:** caller có thể mass assign role, tenant, status hoặc field quản trị.
- **Dùng một DTO cho mọi caller:** các use case khác nhau có nhu cầu và policy khác nhau.
- **Dùng quyền read làm quyền write:** field có thể xem được nhưng không được sửa.
- **Chỉ kiểm tra field top-level:** nested object, collection và relation có thể lộ dữ liệu.
- **Chỉ bảo vệ REST:** GraphQL, export, event, webhook và report vẫn có thể trả field cấm.
- **Không kiểm soát filter/sort:** caller suy ra dữ liệu dù response không chứa giá trị.
- **Cache không theo security context:** response đã lọc cho user này bị phục vụ cho user khác.
- **Coi admin là ngoại lệ vô hạn:** quyền rộng cần purpose, scope, thời hạn và audit.
- **Không phân biệt absent với null:** PATCH có thể vô tình xóa hoặc ghi đè field.
- **Chỉ test positive case:** thiếu test deny nên policy bị mở rộng mà không phát hiện.
- **Không review khi schema đổi:** field mới hoặc resolver mới có thể mở rộng attack surface.

## 25. Tự kiểm tra

1. Field-level access khác endpoint-level và object-level authorization như thế nào?
2. Excessive data exposure và mass assignment có thể xảy ra ở những đường đi nào?
3. Vì sao quyền read và write cần được định nghĩa riêng cho từng field?
4. Policy field-level cần subject, resource, field, action và context nào?
5. RBAC, ABAC và ReBAC có thể kết hợp ra sao?
6. Vì sao response DTO và input DTO cần được tách khỏi domain entity?
7. PATCH cần phân biệt absent, null và explicit value như thế nào?
8. GraphQL fragment, alias và nested resolver có thể tạo đường bypass nào?
9. Filter, sort, aggregate và count có thể tiết lộ field bị cấm ra sao?
10. Cache, export, event và webhook cần áp dụng field policy như thế nào?
11. Vì sao field mới nên mặc định deny/omit cho đến khi có policy?
12. Khi support cần truy cập field restricted, cần những điều kiện và audit nào?

Khi trả lời được các câu hỏi này, bạn có thể thiết kế policy cho từng field và hành động, bảo vệ cả chiều đọc lẫn chiều ghi, kiểm soát các kênh dữ liệu phụ và kiểm thử quyền theo principal, resource, field, action và context. Field-level access hoàn chỉnh giúp API chỉ tiết lộ đúng dữ liệu cần thiết và chỉ cho phép thay đổi thuộc tính phù hợp với nhiệm vụ của caller.
