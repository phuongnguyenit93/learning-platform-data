# Tách xác thực token khỏi phân quyền nghiệp vụ

Một Resource Server (RS) cần trả lời hai câu hỏi độc lập khi nhận request đến API được bảo vệ bằng OAuth 2.0: **access token có hợp lệ và được phát hành cho API này không**, và **chủ thể trong ngữ cảnh token có được phép thực hiện hành động trên tài nguyên cụ thể không**. Câu hỏi đầu thuộc bước xác minh credential/token; câu hỏi sau thuộc bước phân quyền. Nếu gộp hai bước thành một, hệ thống dễ cấp quyền quá rộng, bỏ qua kiểm tra ownership hoặc nhầm một token có chữ ký hợp lệ với quyền truy cập mọi dữ liệu.

OAuth 2.0 cung cấp access token để client truy cập tài nguyên theo quyền được cấp. OpenID Connect (OIDC) bổ sung xác thực người dùng cho client thông qua ID token. Một access token hợp lệ không nhất thiết chứng minh người dùng đã đăng nhập tương tác: token có thể đại diện cho người dùng hoặc cho chính workload/client, tùy grant và chính sách. RS phải xác minh token theo đúng profile, sau đó áp dụng policy nghiệp vụ trên từng request, hành động và tài nguyên.

Bài học thuộc phạm vi bảo mật OAuth 2.0/OIDC tổng quát, áp dụng cho web server, SPA, native app, API gateway, microservice và workload; không phụ thuộc Java, Spring hay một framework cụ thể.

## 1. Ba khái niệm cần tách biệt

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Xác minh access token (token validation) | Credential có đáng tin cậy, còn hiệu lực và dành cho RS này không? | Chữ ký hợp lệ, `iss` đúng, `aud` đúng, token chưa hết hạn. |
| Nhận diện principal trong request | Token đại diện cho chủ thể/client nào và ngữ cảnh quyền nào? | `(iss, sub)`, `client_id`, scope, tenant claim đáng tin cậy. |
| Phân quyền nghiệp vụ (business authorization) | Principal này có được phép thực hiện hành động này trên tài nguyên này trong ngữ cảnh hiện tại không? | Người dùng được xem hóa đơn của tenant mình nhưng không được phê duyệt hóa đơn do chính mình tạo. |

Xác minh token là điều kiện cần để tin dữ liệu trong token. Nó không phải quyết định cuối cùng về việc người dùng được đọc, sửa, xóa hay phê duyệt mọi tài nguyên. Ngược lại, một policy nghiệp vụ không thể biến access token sai chữ ký hoặc sai audience thành credential hợp lệ.

### 1.1. Access token không đồng nghĩa với đăng nhập người dùng

OAuth 2.0 là giao thức ủy quyền. Với Authorization Code Flow, access token có thể mang ngữ cảnh quyền gắn với người dùng; với Client Credentials, access token đại diện cho client/workload mà không có người dùng cuối đang đăng nhập. Do đó, RS không nên suy luận rằng mọi request có access token đều do một người dùng tương tác thực hiện.

OIDC ID token là assertion về kết quả xác thực người dùng dành cho OIDC client (Relying Party). RS API không nên chấp nhận ID token thay access token. Nếu nghiệp vụ cần mức xác thực, thời điểm xác thực hoặc phương thức MFA, phải dùng claim/profile được định nghĩa và tin cậy cho mục đích đó, không tự suy ra từ việc request có Bearer token.

### 1.2. Luồng xử lý tổng quát

```mermaid
flowchart TD
    A[Client gửi request + access token] --> B[Trích xuất credential]
    B --> C{Cấu trúc và phương thức hợp lệ?}
    C -- Không --> X[Từ chối xác thực token]
    C -- Có --> D[Xác minh token: issuer, chữ ký, audience, thời hạn, trạng thái]
    D --> E{Token được chấp nhận?}
    E -- Không --> X
    E -- Có --> F[Tạo principal và authorization context]
    F --> G[Kiểm tra scope/quyền thô]
    G --> H[Đọc tài nguyên và ngữ cảnh nghiệp vụ]
    H --> I[Đánh giá ownership, tenant và policy]
    I --> J{Được phép?}
    J -- Không --> Y[Từ chối theo policy]
    J -- Có --> K[Thực hiện hành động và ghi audit phù hợp]
```

Các bước có thể được thực hiện tại gateway, middleware và service. Tuy nhiên, service chịu trách nhiệm cuối cùng đối với dữ liệu và hành động của nó phải bảo đảm policy không bị bỏ qua khi có đường truy cập khác.

## 2. Bước một: xác minh access token

RS chỉ nên tạo principal sau khi token đã vượt qua các kiểm tra bắt buộc. Cách xác minh phụ thuộc định dạng token và profile AS đã thống nhất.

### 2.1. Nếu access token là JWT

Các kiểm tra thường gồm:

- **Chữ ký:** xác minh bằng khóa công khai lấy từ JWKS/metadata của issuer tin cậy; chỉ cho phép thuật toán đã cấu hình, không tin thuật toán do token tự khai báo một cách vô điều kiện.
- **Issuer (`iss`):** phải khớp chính xác issuer đã cấu hình và tin cậy.
- **Audience (`aud`):** phải bao gồm định danh API/resource server đang xử lý request.
- **Thời hạn (`exp`, `nbf`, `iat`):** kiểm tra thời điểm hết hạn, bắt đầu hiệu lực và các giới hạn thời gian theo profile; chỉ dùng clock skew nhỏ, có kiểm soát.
- **Token profile/type:** chấp nhận đúng loại access token mà API dự kiến; không nhầm ID token, logout token hoặc JWT assertion với access token.
- **Scope và claim:** kiểm tra kiểu dữ liệu, nguồn phát hành và semantics đã thỏa thuận; không tự tin mọi claim chỉ vì chúng nằm trong JWT.
- **Sender constraint:** nếu token ràng buộc DPoP hoặc mTLS, xác minh proof/chứng thư tương ứng thay vì xử lý như bearer token thông thường.
- **Trạng thái:** nếu kiến trúc yêu cầu kiểm tra token/grant bị thu hồi, dùng introspection, denylist hoặc cơ chế trạng thái được công bố.

Không chỉ giải mã phần payload rồi tin claim. JWT có thể đọc được mà không cần biết khóa ký; tính toàn vẹn và nguồn phát hành chỉ được xác nhận sau khi chữ ký cùng các claim bắt buộc đã được kiểm tra.

### 2.2. Nếu access token là opaque

Opaque token không cung cấp claim để RS tự xác minh cục bộ. RS thường dùng token introspection hoặc cơ chế xác minh trạng thái do AS cung cấp. Khi introspection, RS cần xác minh phản hồi đến từ AS tin cậy và kiểm tra các trường phù hợp như `active`, `iss`, `aud`, `scope`, `client_id`, `sub` và thời hạn nếu được trả.

Không gửi opaque token đến một endpoint tùy ý để “thử xem có hợp lệ không”. Introspection endpoint là giao diện nhạy cảm, cần xác thực RS, TLS, giới hạn quyền và kiểm soát log. Không để client cuối gọi introspection bằng quyền của RS.

### 2.3. Token không hợp lệ thì dừng ở bước xác minh

Nếu chữ ký sai, issuer không tin cậy, audience không đúng, token hết hạn hoặc trạng thái token không được chấp nhận, RS không được tiếp tục dùng claim trong token để quyết định quyền nghiệp vụ. Thông thường RS trả `401` và Bearer challenge phù hợp. Không cố “bù” bằng cách tìm người dùng theo email, username hoặc ID trong request.

## 3. Bước hai: tạo principal và authorization context

Sau khi xác minh token, RS tạo một biểu diễn nội bộ cho chủ thể/client. Principal cần có định danh ổn định và nguồn gốc rõ ràng.

Với user token OIDC/OAuth, định danh bên ngoài thường là cặp `(iss, sub)`. Không dùng riêng `sub` trên toàn hệ thống vì hai issuer có thể phát hành cùng chuỗi subject cho hai người khác nhau. Với workload/client token, principal có thể dựa trên issuer và client/workload identity theo profile được triển khai; không giả định `sub` luôn là người dùng cuối.

Authorization context có thể chứa:

- Issuer và loại principal (user, service/workload hoặc client).
- Subject/client identifier đã được xác minh.
- Client ID, audience/resource và scope được cấp.
- Tenant hoặc organization context nếu claim đó đến từ nguồn tin cậy và có semantics rõ ràng.
- Mức xác thực (`acr`), thời điểm xác thực (`auth_time`) hoặc phương thức xác thực nếu nghiệp vụ cần và OP hỗ trợ.
- Token/session identifier hoặc trạng thái sender constraint khi cần audit/kiểm soát.

Không đưa toàn bộ payload token vào object nghiệp vụ rồi cho mọi module đọc tùy ý. Hãy chỉ ánh xạ claim cần thiết, kiểm soát nguồn và kiểu dữ liệu, đồng thời tránh lưu token thô trong session, log hoặc audit record.

### 3.1. Không tin dữ liệu do client tự gửi để thay claim đã xác minh

Các header như `X-User-Id`, `X-Tenant-Id`, `X-Role` hoặc `X-Authenticated-User` có thể bị client giả mạo nếu request đi thẳng đến service mà không có gateway tin cậy ghi đè và bảo vệ. Không dùng các giá trị này làm danh tính hoặc quyền chỉ vì tên header có vẻ nội bộ.

Nếu gateway truyền principal đến backend qua header nội bộ, phải bảo đảm:

- Backend chỉ nhận request từ gateway qua kênh được xác thực (ví dụ network policy và mTLS).
- Gateway xóa header cùng tên do client gửi trước khi thêm giá trị đã xác minh.
- Backend không có đường truy cập công khai bỏ qua gateway, hoặc vẫn tự xác minh token.
- Header có schema/nguồn rõ ràng, chống giả mạo và được kiểm thử khi đi qua proxy.

## 4. Scope là quyền được cấp ở mức API, không phải toàn bộ luật nghiệp vụ

Scope thường mô tả quyền mà client được cấp trong ngữ cảnh API, ví dụ:

- `invoices.read`: có thể yêu cầu đọc hóa đơn.
- `invoices.write`: có thể yêu cầu tạo/cập nhật hóa đơn.
- `invoices.approve`: có thể yêu cầu phê duyệt hóa đơn.

Scope là một ranh giới ủy quyền quan trọng và RS phải kiểm tra khi endpoint yêu cầu. Tuy nhiên, scope thường có tính thô: nó cho biết loại hành động mà client có thể yêu cầu, không nhất thiết cho biết tài nguyên cụ thể nào thuộc quyền của principal.

Ví dụ token có `invoices.read` không có nghĩa người dùng được đọc mọi hóa đơn trong mọi tenant. RS còn phải kiểm tra người dùng có thuộc tenant, có quan hệ với hóa đơn hoặc có quyền quản trị trên tài nguyên đó hay không.

### 4.1. Phân biệt scope, role và policy

| Thành phần | Cấp độ | Ví dụ | Ai đánh giá? |
| --- | --- | --- | --- |
| Scope | Quyền được cấp cho client/API | `invoices.read` | RS kiểm tra token và yêu cầu endpoint. |
| Role | Nhóm chức năng/địa vị trong miền nghiệp vụ | `finance-approver`, `tenant-admin` | Ứng dụng/authorization service theo nguồn role tin cậy. |
| Attribute | Thuộc tính chủ thể, tài nguyên hoặc môi trường | `department=finance`, `amount=5000`, `region=VN` | Policy evaluator. |
| Relationship | Quan hệ giữa chủ thể và tài nguyên | Người tạo hóa đơn, thành viên nhóm sở hữu dự án | Policy evaluator hoặc hệ thống quan hệ. |
| Business policy | Quy tắc quyết định kết hợp nhiều điều kiện | Người phê duyệt không được phê duyệt giao dịch do chính mình tạo | Service/policy engine. |

Role claim trong access token có thể hữu ích nếu issuer được tin cậy, audience đúng và vòng đời role được quản lý. Nhưng role có thể cũ hoặc quá rộng. Không lấy tên role từ request, cookie không được bảo vệ hoặc metadata do client tự đặt.

### 4.2. Quyền không được nâng lên bằng cách sửa request

Client không được tự thêm scope, role hoặc tenant vào request body để vượt qua token. Ví dụ payload sau không phải bằng chứng quyền:

```json
{
  "invoice_id": "INV-2048",
  "tenant_id": "tenant-admin",
  "role": "finance-approver",
  "action": "approve"
}
```

Các trường `tenant_id`, `role` hoặc `action` do client gửi có thể mô tả yêu cầu, nhưng RS phải lấy danh tính, membership và quyền từ nguồn tin cậy rồi tự quyết định. Nếu API cho phép client chỉ định tenant hoặc đối tượng, service phải kiểm tra principal có quyền trong phạm vi đó.

## 5. Phân quyền theo tài nguyên và hành động

Quyết định nghiệp vụ nên gắn với bộ ba:

1. **Subject:** ai hoặc workload nào đang yêu cầu?
2. **Action:** muốn thực hiện thao tác gì?
3. **Resource:** thao tác lên đối tượng nào?

Policy có thể bổ sung điều kiện môi trường và trạng thái nghiệp vụ. Ví dụ:

```text
ALLOW invoice.approve IF
    principal.type == "user"
    AND principal has scope "invoices.approve"
    AND principal is member of invoice.tenant
    AND principal has role "finance-approver"
    AND principal.id != invoice.created_by
    AND invoice.status == "PENDING_APPROVAL"
    AND invoice.amount <= principal.approval_limit
ELSE DENY
```

Đây là policy minh họa. Tên claim, nguồn role và quy tắc số tiền phải do miền nghiệp vụ định nghĩa. Điểm cốt lõi là scope chỉ là một điều kiện; ownership, tenant, trạng thái và hạn mức cũng phải được kiểm tra.

### 5.1. Kiểm tra quyền ở phía server cho từng đối tượng

Không dựa vào việc client ẩn nút, lọc danh sách hoặc không hiển thị ID. Kẻ tấn công có thể sửa URL, path parameter, query, JSON body hoặc gọi API trực tiếp. Mỗi request phải kiểm tra quyền trên tài nguyên được yêu cầu.

Ví dụ endpoint:

```http
GET /v1/tenants/tenant-A/invoices/INV-2048
Authorization: Bearer ACCESS_TOKEN
```

RS cần xác minh token trước, sau đó kiểm tra principal có quyền truy cập `tenant-A` và hóa đơn `INV-2048`. Không được tin tenant ID chỉ vì nó nằm trong URL hoặc trùng với một claim chưa được xác minh.

### 5.2. Không để lộ tài nguyên qua IDOR/BOLA

Insecure Direct Object Reference (IDOR) và Broken Object Level Authorization (BOLA) xảy ra khi API chấp nhận một object ID do client cung cấp mà không kiểm tra chủ thể có quyền với object đó.

Ví dụ sai:

```text
GET /api/invoices/{invoiceId}
load invoice by invoiceId
return invoice
```

Ví dụ đúng về mặt logic:

```text
principal = verifyAccessToken(request)
invoice = loadInvoice(invoiceId)

if not policy.canRead(principal, invoice):
    deny()

return permittedInvoiceFields(invoice)
```

Nếu cần che giấu sự tồn tại của object, service có thể trả `404` thay vì `403` theo threat model. Dù chọn status nào, kiểm tra quyền phải được thực hiện trước khi trả dữ liệu.

## 6. Các mô hình phân quyền nghiệp vụ

Không có một mô hình duy nhất phù hợp mọi API. Hệ thống có thể kết hợp RBAC, ABAC và ReBAC.

### 6.1. RBAC — Role-Based Access Control

RBAC cấp quyền theo vai trò. Ví dụ `invoice-reader`, `invoice-editor`, `finance-approver`.

Ưu điểm:

- Dễ giải thích và quản trị khi tổ chức có vai trò tương đối ổn định.
- Dễ ánh xạ nhiệm vụ công việc thành quyền.
- Có thể kết hợp với scope để kiểm soát quyền ở cấp API và vai trò ở cấp nghiệp vụ.

Giới hạn:

- Vai trò có thể phình to hoặc tạo quá nhiều tổ hợp.
- Role không tự diễn tả quan hệ với một tài nguyên cụ thể.
- Thay đổi role có thể chưa phản ánh ngay trong token đã phát hành.

### 6.2. ABAC — Attribute-Based Access Control

ABAC đánh giá thuộc tính của subject, resource, action và environment. Ví dụ nhân viên thuộc phòng tài chính chỉ được phê duyệt hóa đơn dưới hạn mức của họ, trong giờ làm việc và khi hóa đơn thuộc khu vực phụ trách.

Ưu điểm:

- Biểu đạt điều kiện chi tiết và linh hoạt.
- Hữu ích cho đa tenant, hạn mức, vùng dữ liệu và trạng thái nghiệp vụ.

Giới hạn:

- Cần nguồn thuộc tính chính xác và có độ mới phù hợp.
- Policy có thể khó hiểu nếu không có công cụ kiểm thử/audit.
- Phải xử lý rõ thuộc tính thiếu, sai kiểu hoặc không còn hiệu lực.

### 6.3. ReBAC — Relationship-Based Access Control

ReBAC quyết định dựa trên quan hệ giữa subject và resource. Ví dụ người dùng là owner, editor hoặc member của project; một nhân viên thuộc nhóm được giao xử lý hồ sơ.

Ưu điểm:

- Phù hợp với ứng dụng cộng tác, chia sẻ tài liệu, dự án và tổ chức phân cấp.
- Diễn tả quyền truy cập theo quan hệ thay vì phải tạo role cho từng object.

Giới hạn:

- Cần mô hình quan hệ và quy trình cập nhật nhất quán.
- Có thể cần kiểm tra nhiều bước hoặc cache quan hệ; phải cân nhắc độ mới và thu hồi quyền.

### 6.4. Kết hợp mô hình

Một request phê duyệt hóa đơn có thể cần đồng thời:

- Scope `invoices.approve` trong access token.
- Role `finance-approver` trong hệ thống phân quyền nội bộ.
- Quan hệ thành viên với tenant sở hữu hóa đơn.
- Thuộc tính `approval_limit` lớn hơn hoặc bằng số tiền.
- Trạng thái hóa đơn là `PENDING_APPROVAL`.
- Điều kiện separation of duties: người tạo không được tự phê duyệt.

Không cần đưa toàn bộ policy nghiệp vụ vào access token. Token nên mang ngữ cảnh quyền có phạm vi phù hợp; RS hoặc policy service đánh giá dữ liệu nghiệp vụ hiện hành.

## 7. Kiến trúc Policy Enforcement và Policy Decision

Trong hệ thống có nhiều service, có thể tách nơi thực thi và nơi quyết định policy:

- **Policy Enforcement Point (PEP):** điểm chặn request và bắt buộc kiểm tra quyết định trước khi thực hiện hành động.
- **Policy Decision Point (PDP):** thành phần đánh giá policy và trả `allow`/`deny` cùng lý do/mã quyết định phù hợp.
- **Policy Information Point (PIP):** cung cấp thuộc tính/quan hệ cần để đánh giá, như membership, owner, trạng thái tài nguyên.
- **Policy Administration Point (PAP):** nơi quản trị, review và phát hành policy.

Mô hình này có thể được triển khai bằng thư viện trong service, policy engine riêng hoặc dịch vụ authorization tập trung. Không bắt buộc dùng một sản phẩm cụ thể.

```mermaid
flowchart LR
    C[Client + Access Token] --> PEP[PEP tại API/Service]
    PEP --> V[Token Validator]
    V -->|Principal hợp lệ| PDP[PDP / Policy Evaluator]
    PIP[PIP: user, tenant, owner, resource state] --> PDP
    PAP[PAP: policy và rule] --> PDP
    PDP -->|Allow| PEP
    PDP -->|Deny| PEP
    PEP -->|Allow| R[Thực hiện nghiệp vụ]
    PEP -->|Deny| E[Từ chối request]
```

PEP phải fail closed: nếu không thể xác minh token hoặc không lấy được quyết định policy bắt buộc, không tự cho phép request. Có thể có quy tắc availability riêng cho thao tác ít rủi ro, nhưng ngoại lệ phải được thiết kế, phê duyệt và kiểm thử; không dùng `allow` mặc định khi PDP timeout.

### 7.1. Policy phải có phiên bản và audit

Khi policy thay đổi, cần biết request được quyết định theo phiên bản nào. Audit có thể ghi:

- Principal reference đã chuẩn hóa (không ghi token thô).
- Action, resource type/ID và tenant ở mức cần thiết.
- Policy version hoặc rule ID.
- Kết quả allow/deny và mã lý do không nhạy cảm.
- Thời điểm, correlation ID và nguồn dữ liệu quyết định.

Không ghi toàn bộ dữ liệu cá nhân hoặc token vào audit chỉ để thuận tiện điều tra. Hạn chế ai có thể đọc audit và đặt retention theo mục đích.

## 8. Độ mới của claim và trạng thái nghiệp vụ

Claim trong access token là snapshot tại thời điểm AS phát hành token. Nếu người dùng bị gỡ khỏi tenant hoặc mất role sau khi token được cấp, claim cũ có thể vẫn tồn tại đến khi token hết hạn hoặc bị chặn theo cơ chế trạng thái.

Vì vậy, cần quyết định thuộc tính nào có thể chấp nhận độ trễ và thuộc tính nào phải đọc từ nguồn hiện hành:

| Dữ liệu | Có thể nằm trong token? | Cần kiểm tra nguồn hiện hành khi nào? |
| --- | --- | --- |
| `(iss, sub)` hoặc workload identity | Thường có/được ánh xạ từ token. | Khi đổi issuer, account linking hoặc xử lý vòng đời danh tính. |
| Scope được cấp | Thường có trong token hoặc introspection. | Khi cần biết grant đã bị thu hồi nhanh hơn thời hạn token. |
| Role tổ chức | Có thể có nếu issuer quản lý role và chấp nhận độ trễ. | Khi quyền thay đổi nhạy cảm hoặc cần thu hồi tức thì. |
| Tenant membership | Có thể có trong token nếu tenant context ổn định. | Khi membership có thể thay đổi thường xuyên hoặc ảnh hưởng dữ liệu nhạy cảm. |
| Resource ownership | Thường nên lấy từ dữ liệu tài nguyên hiện tại. | Mỗi lần truy cập object hoặc thực hiện hành động nhạy cảm. |
| Trạng thái hóa đơn/giao dịch | Không nên dựa trên snapshot cũ trong token. | Tại thời điểm thực hiện hành động nghiệp vụ. |
| Approval limit | Có thể lấy từ policy source; chỉ đưa vào token nếu chấp nhận freshness. | Trước hành động phê duyệt nếu thay đổi hạn mức cần hiệu lực nhanh. |

### 8.1. Cache không được làm vô hiệu hóa thu hồi quyền

Cache policy hoặc membership có thể tăng hiệu năng nhưng cũng kéo dài quyền cũ. Cần đặt TTL theo rủi ro, hỗ trợ invalidation khi có sự kiện thay đổi và kiểm tra lại trước thao tác nhạy cảm. Với quyền quản trị, giao dịch tài chính hoặc dữ liệu nhạy cảm, nên dùng nguồn hiện hành hoặc cơ chế đồng bộ có cam kết độ trễ rõ ràng.

### 8.2. Thiếu thuộc tính phải xử lý theo nguyên tắc deny by default

Nếu policy cần `tenant_id`, `owner_id` hoặc `approval_limit` nhưng nguồn dữ liệu không trả về, service không nên tự giả định giá trị an toàn. Thiếu thuộc tính bắt buộc, dữ liệu sai kiểu hoặc PDP không thể đưa ra quyết định phải dẫn đến deny hoặc trạng thái lỗi được kiểm soát, không tự allow.

## 9. Ví dụ thực tế: API hóa đơn đa tenant

Một ứng dụng tài chính có các endpoint:

- `GET /v1/invoices/{id}`: xem hóa đơn.
- `PATCH /v1/invoices/{id}`: cập nhật nội dung trước khi gửi duyệt.
- `POST /v1/invoices/{id}/approve`: phê duyệt hóa đơn.

Access token có thể chứa:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-481",
  "aud": ["invoice-api"],
  "scope": "invoices.read invoices.approve",
  "client_id": "finance-portal",
  "exp": 1796400000
}
```

Token trên cho biết issuer, subject, audience, client và scope. Nó không tự chứng minh user-481 là thành viên của tenant sở hữu hóa đơn `INV-2048`, cũng không chứng minh hóa đơn đang ở trạng thái có thể phê duyệt.

| Request | Kiểm tra token | Kiểm tra nghiệp vụ | Kết quả minh họa |
| --- | --- | --- | --- |
| Xem hóa đơn trong tenant của principal | Hợp lệ, có `invoices.read` | Principal là member/owner được phép. | Allow. |
| Xem hóa đơn tenant khác | Hợp lệ, có `invoices.read` | Không có quan hệ với tenant/object. | Deny (`403` hoặc `404` theo chính sách). |
| Cập nhật hóa đơn nhưng token thiếu `invoices.write` | Hợp lệ | Scope không đủ. | Deny; thường `403`/`insufficient_scope`. |
| Phê duyệt hóa đơn do chính principal tạo | Hợp lệ, có `invoices.approve` | Vi phạm separation of duties. | Deny. |
| Phê duyệt hóa đơn đã thanh toán | Hợp lệ, có scope | Trạng thái tài nguyên không cho phép chuyển trạng thái. | Deny theo policy/nghiệp vụ. |
| Phê duyệt hóa đơn đúng tenant, đúng role, đúng hạn mức và đang chờ duyệt | Hợp lệ, có scope | Tất cả điều kiện policy đạt. | Allow. |

### 9.1. Thứ tự kiểm tra tránh lộ dữ liệu

Một cách xử lý an toàn:

1. Xác minh token và tạo principal.
2. Kiểm tra scope/action ở mức endpoint.
3. Tải tài nguyên theo ID nhưng chưa trả dữ liệu cho client.
4. Kiểm tra tenant, ownership, quan hệ và trạng thái.
5. Nếu không được phép, trả lỗi theo chính sách che giấu tài nguyên.
6. Nếu được phép, chỉ trả các field mà principal được xem.

Không serialize object đầy đủ rồi mới lọc field ở client. Field-level authorization cũng phải được thực thi ở server.

## 10. Ví dụ workload-to-workload

Với Client Credentials, principal có thể là `billing-exporter` thay vì một người dùng. RS vẫn phải tách xác minh token và policy:

- Token có chữ ký hợp lệ, `iss` đúng, `aud` là `billing-api`.
- `client_id`/workload identity là `billing-exporter`.
- Scope có `invoices.export`.
- Policy chỉ cho phép workload xuất hóa đơn thuộc các tenant được gán cho job.
- Workload không được truy cập API quản trị hoặc dữ liệu tenant ngoài phạm vi.

Không dùng scope `invoices.export` làm quyền truy cập toàn bộ dữ liệu. Có thể cần policy theo workload, tenant, job schedule, data classification và network identity. Cũng không tạo user giả để đại diện cho workload nếu hệ thống có cách định danh service rõ ràng.

## 11. Phân quyền tại gateway và microservice

API gateway có thể xác minh token sớm, chặn token sai và kiểm tra scope ở mức route. Tuy nhiên, gateway thường không có đủ dữ liệu để đánh giá mọi quan hệ nghiệp vụ, như quyền của người dùng trên hóa đơn cụ thể hoặc trạng thái đơn hàng.

Một mô hình thường dùng:

- Gateway xác minh issuer/audience/chữ ký/thời hạn và áp dụng policy thô cho route.
- Gateway truyền principal đã xác minh qua kênh nội bộ được bảo vệ hoặc chuyển tiếp access token.
- Service sở hữu tài nguyên xác minh lại token hoặc tin vào identity assertion từ gateway theo một trust boundary được thiết kế chặt chẽ.
- Service thực hiện kiểm tra tenant, owner, relationship, trạng thái và policy nghiệp vụ ngay tại nơi có dữ liệu.
- Các service khác không được bỏ qua policy chỉ vì request đến từ một service nội bộ.

### 11.1. Không biến gateway thành điểm tin cậy mù

Nếu service chỉ tin header principal từ gateway, cần bảo đảm request không thể đi thẳng từ Internet hoặc mạng không tin cậy đến service. Header giả do client gửi phải bị loại bỏ; kết nối gateway-service cần được xác thực và phân quyền. Nếu một service khác có thể gọi trực tiếp, nó phải có workload identity/token riêng và policy rõ ràng.

### 11.2. Kiểm tra ở service sở hữu dữ liệu

Service sở hữu dữ liệu thường là nơi biết resource owner, tenant, trạng thái và quan hệ. Đặt quyết định cuối tại đây giúp tránh một gateway chỉ nhìn path/scope nhưng không hiểu ngữ cảnh nghiệp vụ. Nếu dùng PDP tập trung, service vẫn phải gọi PDP với principal/resource/action đã xác minh và xử lý timeout theo fail-closed.

## 12. Quyết định allow/deny và HTTP response

Phân biệt token validation với business authorization cũng giúp chọn response đúng:

| Tình huống | Phản hồi thường dùng | Giải thích |
| --- | --- | --- |
| Không có access token được chấp nhận | `401` cùng `WWW-Authenticate` | Client chưa cung cấp credential hợp lệ. |
| Token sai chữ ký, issuer, audience hoặc hết hạn | `401`/`invalid_token` | Token không được chấp nhận cho API. |
| Token hợp lệ nhưng thiếu scope được yêu cầu | `403`/`insufficient_scope` khi phù hợp | Client cần quyền được cấp qua authorization. |
| Scope đủ nhưng principal không có quyền trên object | `403` hoặc `404` theo chính sách | Từ chối theo policy nghiệp vụ/ownership. |
| Policy service không khả dụng và quyết định là bắt buộc | Deny hoặc lỗi dịch vụ được kiểm soát | Không tự allow khi không thể xác định quyền. |
| Request sai cấu trúc hoặc dữ liệu không hợp lệ | `400`/`422` theo hợp đồng API | Đây không phải lỗi token hoặc quyền. |

Không dùng `401` cho mọi lỗi nghiệp vụ. Nếu token hợp lệ nhưng người dùng không được phép phê duyệt, trả `403` hoặc response che giấu theo thiết kế; không yêu cầu đăng nhập lại vì điều đó không thay đổi policy.

## 13. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ xác minh chữ ký rồi cho phép mọi API | Token hợp lệ bị dùng vượt quyền hoặc sai audience. | Kiểm tra issuer, audience, thời hạn, token profile và policy. |
| Coi access token luôn đại diện cho người dùng | Workload token bị xử lý như user session hoặc ngược lại. | Phân biệt principal user, client và workload theo grant/profile. |
| Chấp nhận ID token ở Resource Server | Nhầm xác thực OIDC với quyền truy cập API. | Chỉ chấp nhận access token dành cho RS. |
| Dùng `sub` đơn lẻ làm khóa toàn cục | Hai issuer có thể có subject trùng. | Dùng `(iss, sub)` hoặc định danh workload phù hợp. |
| Coi scope là toàn bộ policy | Bỏ qua tenant, owner, quan hệ và trạng thái tài nguyên. | Dùng scope như quyền thô rồi đánh giá policy trên object. |
| Tin role/tenant do client gửi | Client có thể tự nâng quyền hoặc đổi tenant. | Lấy thuộc tính từ token/nguồn tin cậy và kiểm tra membership. |
| Chỉ ẩn nút ở giao diện | API vẫn có thể bị gọi trực tiếp. | Kiểm tra quyền server-side trên mỗi request/object. |
| Tải object rồi trả ngay theo ID | IDOR/BOLA và lộ dữ liệu giữa tenant. | Kiểm tra owner/tenant/relationship trước khi trả dữ liệu. |
| Dùng claim cũ làm trạng thái hiện hành | Quyền đã thu hồi vẫn còn hiệu lực theo snapshot token. | Đặt freshness policy, TTL và nguồn trạng thái cho quyền nhạy cảm. |
| PDP lỗi thì mặc định allow | Mất kết nối policy tạo đường vượt quyền. | Fail closed hoặc dùng ngoại lệ có kiểm soát và phê duyệt. |
| Gateway kiểm tra scope rồi service bỏ qua policy | Quyền object-level bị bỏ qua ở service. | Service sở hữu dữ liệu thực thi policy cuối. |
| Tin header `X-User-Id` từ mọi nguồn | Request giả mạo principal. | Xác thực trust boundary, strip header client và xác minh nguồn. |
| Log toàn bộ token/payload | Lộ credential và dữ liệu cá nhân. | Log principal reference, policy ID và correlation ID; redact token. |

## 14. Kiểm thử tách biệt token validation và authorization

Test cần chứng minh hai lớp có thể thất bại độc lập. Dùng token và dữ liệu giả lập trong môi trường kiểm thử.

| # | Token | Ngữ cảnh nghiệp vụ | Kết quả mong đợi |
| --- | --- | --- | --- |
| 1 | Chữ ký sai | Bất kỳ tài nguyên nào | Từ chối ở bước token validation; không gọi policy như principal hợp lệ. |
| 2 | Issuer không tin cậy | Bất kỳ tài nguyên nào | Từ chối token. |
| 3 | Audience không dành cho API | Bất kỳ tài nguyên nào | Từ chối token dù chữ ký hợp lệ. |
| 4 | Token hết hạn | Bất kỳ tài nguyên nào | Từ chối token. |
| 5 | Access token hợp lệ, scope `invoices.read` | Hóa đơn thuộc tenant của principal | Cho phép đọc nếu policy khác đạt. |
| 6 | Access token hợp lệ, scope `invoices.read` | Hóa đơn thuộc tenant khác | Từ chối object-level authorization. |
| 7 | Access token hợp lệ nhưng thiếu `invoices.approve` | Hóa đơn đang chờ duyệt | Từ chối do scope không đủ. |
| 8 | Scope đủ và role phù hợp | Principal là người tạo hóa đơn | Từ chối theo separation of duties. |
| 9 | Scope và role đủ | Hóa đơn đã thanh toán | Từ chối theo trạng thái nghiệp vụ. |
| 10 | Client Credentials token hợp lệ | Workload gọi tenant ngoài phạm vi được gán | Từ chối theo workload policy. |
| 11 | Header `X-Tenant-Id` do client giả mạo | Token thuộc tenant khác | Header giả không làm thay đổi principal/tenant đã xác minh. |
| 12 | PDP timeout | Hành động nhạy cảm cần policy | Fail closed hoặc lỗi được kiểm soát; không allow mặc định. |
| 13 | Role bị thu hồi nhưng token snapshot cũ còn hạn | Hành động quản trị | Hành vi theo freshness/revocation policy đã công bố; không vô tình dùng quyền cũ quá giới hạn. |
| 14 | Người dùng đoán object ID của người khác | Endpoint đọc/sửa/xóa | Không truy cập được object; không lộ dữ liệu. |
| 15 | Gateway xác minh token thành công | Service được gọi trực tiếp từ nguồn không tin cậy | Service không tin header principal giả và không bỏ qua xác minh/trust boundary. |

### 14.1. Kiểm thử ma trận quyền

Với mỗi action/resource, tạo ma trận principal, scope, role, tenant, relationship và trạng thái. Bao gồm cả trường hợp thiếu thuộc tính, dữ liệu sai kiểu, cache cũ và policy version thay đổi. Kiểm thử deny path quan trọng như kiểm thử allow path; lỗi phổ biến thường nằm ở một điều kiện bị bỏ sót.

## 15. Checklist triển khai

**Token validation**

- [ ] Xác định access token profile và issuer tin cậy.
- [ ] Kiểm tra chữ ký/active status, `iss`, `aud`, thời hạn và token type.
- [ ] Không chấp nhận ID token thay access token.
- [ ] Xác minh sender constraint nếu dùng DPoP/mTLS.
- [ ] Không sử dụng claim từ token trước khi hoàn tất xác minh.

**Principal và authorization context**

- [ ] Phân biệt user principal với client/workload principal.
- [ ] Dùng `(iss, sub)` cho định danh user OIDC; không dùng `sub` đơn lẻ toàn cục.
- [ ] Xác định nguồn tin cậy cho client ID, tenant, role, membership và mức xác thực.
- [ ] Loại bỏ hoặc xác minh các header identity do client gửi.
- [ ] Chỉ ánh xạ claim cần thiết; không log hoặc lưu token thô.

**Business authorization**

- [ ] Kiểm tra scope như quyền API thô, không coi scope là toàn bộ policy.
- [ ] Kiểm tra subject-action-resource trên từng request.
- [ ] Kiểm tra tenant, ownership, relationship, trạng thái và hạn mức khi nghiệp vụ yêu cầu.
- [ ] Chống IDOR/BOLA và kiểm soát field-level access ở server.
- [ ] Dùng deny by default khi thiếu thuộc tính hoặc không có quyết định policy.
- [ ] Có phiên bản policy, audit decision và quy trình review thay đổi.

**Vòng đời và kiến trúc**

- [ ] Đặt freshness objective cho role, tenant membership và trạng thái tài nguyên.
- [ ] Cache policy có TTL/invalidation theo rủi ro.
- [ ] Gateway không thay thế policy object-level tại service sở hữu dữ liệu.
- [ ] Service-to-service có workload identity và policy riêng.
- [ ] Kiểm thử allow/deny, tenant boundary, object ID tampering, stale claim và PDP outage.
- [ ] Thống nhất HTTP response: lỗi token khác lỗi phân quyền nghiệp vụ.

Tách xác minh token khỏi phân quyền nghiệp vụ giúp hệ thống giữ đúng hai ranh giới: chỉ credential hợp lệ mới được tạo principal, và chỉ policy hiện hành mới quyết định principal đó được làm gì trên tài nguyên nào. Hãy xác minh access token đầy đủ trước, coi scope là giới hạn quyền ở cấp API, rồi kiểm tra tenant, ownership, quan hệ, trạng thái và các điều kiện nghiệp vụ tại server mỗi khi truy cập hoặc thay đổi tài nguyên.
