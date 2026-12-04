# Scope không thay thế kiểm tra quyền sở hữu tài nguyên

OAuth scope cho biết client được phép yêu cầu loại thao tác nào từ một API, ví dụ đọc hóa đơn hoặc tạo báo cáo. Scope thường là quyền ở mức API hoặc nhóm chức năng. Nó không tự chứng minh người dùng được phép truy cập một bản ghi cụ thể. Khi nhận request như `GET /invoices/INV-2048`, Resource Server vẫn phải xác minh người gọi có quyền xem chính hóa đơn `INV-2048` hay không.

Nếu API chỉ kiểm tra access token có scope `invoices.read` rồi trả mọi hóa đơn theo ID do client gửi, người dùng có thể thay ID để đọc dữ liệu của người khác. Đây là lỗi Broken Object Level Authorization (BOLA), thường được gọi là Insecure Direct Object Reference (IDOR) trong các tình huống tham chiếu đối tượng. Cần kết hợp kiểm tra token/scope với chính sách quyền trên từng đối tượng, tenant và quan hệ nghiệp vụ.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module tập trung phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Scope trả lời câu hỏi nào?

Scope mô tả phạm vi quyền mà Authorization Server đã cấp cho client đối với resource/API. Client yêu cầu scope trong authorization request hoặc token request phù hợp; Authorization Server quyết định cấp phạm vi nào dựa trên client registration, grant, consent và policy.

Ví dụ API hóa đơn công bố các scope:

| Scope minh họa | Ý nghĩa ở mức API |
|---|---|
| `invoices.read` | Được phép yêu cầu đọc dữ liệu hóa đơn qua API. |
| `invoices.create` | Được phép yêu cầu tạo hóa đơn. |
| `invoices.update` | Được phép yêu cầu cập nhật hóa đơn. |
| `invoices.delete` | Được phép yêu cầu xóa hóa đơn. |

Tên scope là hợp đồng do Authorization Server và Resource Server thống nhất; OAuth không bắt buộc mọi hệ thống dùng các tên trên. Scope thường giúp giới hạn loại thao tác, nhưng không nhất thiết mô tả toàn bộ quy tắc nghiệp vụ. Ví dụ `invoices.read` không tự nói rằng user có thể đọc hóa đơn của phòng ban khác, hóa đơn đã bị khóa hoặc hóa đơn thuộc tenant khác.

Scope cũng không phải danh tính người dùng. Một access token có thể được cấp trong delegated context có người dùng, hoặc trong app-only context cho workload. Resource Server cần xác định token profile và chủ thể phù hợp trước khi áp dụng chính sách.

## 2. Quyền API khác quyền trên từng tài nguyên

Phân quyền nên được xem ở ít nhất hai lớp:

1. **Quyền chức năng/API:** người gọi có được thực hiện loại thao tác này không? Scope có thể hỗ trợ kiểm tra lớp này.
2. **Quyền trên tài nguyên cụ thể:** người gọi có được đọc/sửa/xóa đúng đối tượng, trong đúng tenant và đúng trạng thái nghiệp vụ không? Resource Server phải kiểm tra lớp này.

Ví dụ: token có scope `invoices.read` cho phép client gọi chức năng đọc hóa đơn. API vẫn phải kiểm tra hóa đơn được yêu cầu thuộc người dùng, tổ chức hoặc phạm vi mà người dùng được phép truy cập.

| Kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
| Token | Token có hợp lệ và dành cho API này không? | `iss`, `aud`, chữ ký/introspection, `exp`. |
| Scope | Token có quyền gọi chức năng đọc hóa đơn không? | Có `invoices.read` theo token profile. |
| Subject | Request đang đại diện cho người dùng/workload nào? | `(iss, sub)` hoặc workload identity đã xác minh. |
| Tenant | Chủ thể có thuộc tenant đang truy cập không? | Tenant lấy từ membership/claim đáng tin cậy, không tin header tùy ý. |
| Object authorization | Chủ thể có quyền với hóa đơn cụ thể không? | Hóa đơn thuộc user/nhóm/phòng ban được phép. |
| Business policy | Trạng thái hiện tại có cho phép thao tác không? | Hóa đơn chưa khóa, kỳ kế toán chưa đóng. |

Một token hợp lệ và có scope phù hợp chỉ vượt qua một phần của quyết định truy cập. API không được bỏ qua các bước kiểm tra còn lại.

## 3. Ví dụ BOLA/IDOR: thay ID để đọc dữ liệu người khác

Giả sử API cung cấp:

```http
GET /v1/invoices/INV-2048 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

Người dùng An có quyền đọc hóa đơn `INV-2048`. Access token của An có scope `invoices.read`. Nếu API chỉ kiểm tra scope rồi truy vấn:

```sql
SELECT * FROM invoices WHERE invoice_id = :invoice_id;
```

thì An có thể thay `INV-2048` thành `INV-9912`. Nếu hóa đơn `INV-9912` thuộc người dùng Bình và API vẫn trả dữ liệu, API đã có lỗi BOLA.

ID khó đoán hoặc UUID không giải quyết vấn đề. Kẻ tấn công có thể lấy ID từ URL, log, email, export, liên kết chia sẻ hoặc một API khác. ID ngẫu nhiên chỉ làm việc đoán khó hơn; nó không phải cơ chế phân quyền.

### Truy vấn có ràng buộc quyền

Với mô hình mỗi hóa đơn thuộc một người dùng, truy vấn nên ràng buộc cả object ID và chủ sở hữu/quan hệ đã xác minh:

```sql
SELECT *
FROM invoices
WHERE invoice_id = :invoice_id
  AND tenant_id = :authorized_tenant_id
  AND owner_user_id = :verified_user_id;
```

`verified_user_id` và `authorized_tenant_id` phải xuất phát từ danh tính/token đã xác minh cùng membership/policy phía server. Không lấy trực tiếp các giá trị này từ request body hoặc query parameter rồi coi là bằng chứng.

Trong hệ thống có chia sẻ theo nhóm, phòng ban hoặc vai trò, điều kiện sở hữu có thể là một quan hệ phức tạp hơn. Khi đó dùng policy phù hợp thay vì ép mọi tài nguyên vào một cột `owner_user_id`.

## 4. Quy trình kiểm tra truy cập theo từng request

Một API nên thực hiện các bước theo thứ tự:

1. Nhận access token từ đúng vị trí được API hỗ trợ, thường là `Authorization: Bearer`.
2. Xác minh token theo profile tin cậy: chữ ký hoặc introspection, issuer, audience, thời hạn, loại token và các claim bắt buộc.
3. Xác định client và subject/workload từ claim đã xác minh.
4. Kiểm tra scope hoặc app permission cho chức năng đang gọi.
5. Xác định tenant và ngữ cảnh tài nguyên từ dữ liệu tin cậy phía server.
6. Kiểm tra quan hệ giữa chủ thể và đối tượng: owner, member, assigned user, role, relationship hoặc policy ABAC.
7. Kiểm tra điều kiện nghiệp vụ và trạng thái hiện tại.
8. Chỉ trả dữ liệu hoặc thực hiện thay đổi sau khi mọi điều kiện đều đạt.

```mermaid
flowchart TD
    A[API request + access token] --> B{Token hợp lệ?}
    B -- Không --> X[401 / từ chối xác thực]
    B -- Có --> C{Audience và token profile đúng?}
    C -- Không --> X
    C -- Có --> D{Có scope/permission chức năng?}
    D -- Không --> Y[403 / từ chối quyền]
    D -- Có --> E[Xác định subject hoặc workload]
    E --> F[Xác định tenant và tài nguyên]
    F --> G{Có quyền trên object?}
    G -- Không --> Y2[403 hoặc 404 theo policy]
    G -- Có --> H{Business policy cho phép?}
    H -- Không --> Y
    H -- Có --> I[Thực hiện thao tác và trả kết quả]
```

Không được dừng ở bước kiểm tra scope nếu request truy cập một đối tượng cụ thể.

## 5. Delegated access: scope và quyền của người dùng

Với delegated token, client gọi API thay mặt một người dùng. API cần kết hợp:

- Quyền chức năng đã được cấp cho client/user, thường biểu diễn bằng delegated scope.
- Danh tính người dùng được xác minh, thường dựa trên issuer và subject.
- Membership, ownership, role hoặc relationship của người dùng trong tenant.
- Quy tắc nghiệp vụ trên tài nguyên.

Ví dụ An có scope `invoices.read`, nhưng chỉ là thành viên phòng ban Sales. API có thể cho An đọc hóa đơn thuộc Sales, nhưng từ chối hóa đơn thuộc Finance. Scope cho phép gọi chức năng đọc; membership giới hạn tập đối tượng.

Không suy ra user ID từ email hoặc tên hiển thị. Nếu cần liên kết tài khoản, dùng định danh ổn định trong phạm vi issuer như cặp `(iss, sub)` theo OIDC/token profile. Không dùng `client_id` thay cho user identity: `client_id` nhận diện ứng dụng, không chứng minh người dùng nào sở hữu tài nguyên.

## 6. App-only access: workload cũng cần giới hạn tài nguyên

Với app-only token, workload gọi API bằng danh tính riêng, không có người dùng đang đăng nhập. Trong trường hợp này, kiểm tra quyền sở hữu cá nhân có thể không phù hợp; API cần kiểm tra workload được phép thao tác trên tenant, dataset, loại tài nguyên hoặc partition nào.

Ví dụ dịch vụ đối soát có app permission `invoices.read.all` theo profile của tổ chức. Điều đó không nhất thiết có nghĩa dịch vụ được đọc dữ liệu ở mọi tenant trong hệ thống đa khách hàng. API cần ràng buộc workload với tenant/resource đã được phê duyệt và chỉ cho phép phạm vi tác vụ cần thiết.

| Delegated context | App-only context |
|---|---|
| Kiểm tra user subject và quyền của user trên object. | Kiểm tra workload identity và app permission trên resource. |
| Có thể kiểm tra owner, group membership, assignment của người dùng. | Kiểm tra tenant allowlist, workload-resource assignment, service role và policy. |
| Không để scope vượt qua quyền người dùng. | Không để app permission rộng vượt qua ranh giới tenant hoặc resource. |

API cần phân biệt token delegated và app-only theo profile Authorization Server đã thống nhất. Không dựa vào việc payload có hoặc không có một claim đơn lẻ nếu provider có quy ước phức tạp.

## 7. Các mô hình kiểm tra quyền trên object

Không phải tài nguyên nào cũng có một chủ sở hữu duy nhất. Chọn mô hình phù hợp với nghiệp vụ:

### Ownership-based access

Một tài nguyên thuộc về một user hoặc account. API kiểm tra owner đã lưu phía server có khớp subject hiện tại hay không.

Ví dụ: người dùng chỉ đọc hồ sơ cá nhân của chính mình.

### Role-based access control (RBAC)

Quyền được gắn với vai trò trong một phạm vi cụ thể, như `InvoiceApprover` trong tenant hoặc phòng ban. API phải kiểm tra role assignment có hiệu lực trên object/tenant, không chỉ thấy chuỗi role trong token.

### Attribute-based access control (ABAC)

Quyết định dựa trên thuộc tính chủ thể, tài nguyên và môi trường: phòng ban, phân loại dữ liệu, thời gian, trạng thái, địa điểm hoặc mức rủi ro. Ví dụ nhân viên Finance chỉ được duyệt hóa đơn dưới hạn mức được giao.

### Relationship-based access control (ReBAC)

Quyền dựa trên quan hệ giữa chủ thể và tài nguyên: người tạo, người được giao, thành viên nhóm, người quản lý hoặc người được chia sẻ. Ví dụ An được xem báo cáo vì là thành viên nhóm được gán vào báo cáo đó.

Các mô hình có thể kết hợp. Scope vẫn có thể là cổng kiểm tra quyền chức năng ban đầu, còn RBAC/ABAC/ReBAC quyết định truy cập đối tượng cụ thể.

## 8. Không tin object ID, owner ID hoặc tenant ID do client gửi

Client thường gửi ID tài nguyên trong path, query hoặc body. Những giá trị này chỉ là dữ liệu đầu vào để xác định đối tượng, không phải bằng chứng người gọi được phép truy cập.

Ví dụ request cập nhật:

```http
PATCH /v1/invoices/INV-2048 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "owner_user_id": "user-binh",
  "tenant_id": "tenant-finance",
  "status": "approved"
}
```

API không được cho phép client tự đổi owner hoặc tenant bằng cách gửi các trường đó trong body. Đây là rủi ro mass assignment/property-level authorization. Các trường nhạy cảm như `owner_user_id`, `tenant_id`, `approved_by`, `role`, `created_at` phải được thiết lập hoặc kiểm soát bằng logic server và policy riêng.

Khi tạo tài nguyên, server xác định owner/tenant từ ngữ cảnh đã xác minh và quy tắc nghiệp vụ. Khi cập nhật, server kiểm tra người gọi có quyền sửa đúng object và từng thuộc tính được gửi hay không.

## 9. Kiểm tra quyền trong các thao tác API khác nhau

Kiểm tra object authorization phải áp dụng nhất quán cho mọi thao tác, không chỉ `GET`:

| Thao tác | Kiểm tra cần thiết |
|---|---|
| Read one | Có scope đọc và quyền đọc object cụ thể. |
| List/search | Chỉ trả các object mà subject/workload được phép thấy; áp dụng filter phía server. |
| Create | Có quyền tạo; server xác định tenant/owner; kiểm tra liên kết tới object cha. |
| Update | Có quyền sửa object; kiểm tra field-level policy; không cho mass assignment trường bảo vệ. |
| Delete | Có quyền xóa object; kiểm tra trạng thái, retention và quan hệ phụ thuộc. |
| Export/download | Kiểm tra quyền trên toàn bộ tập dữ liệu xuất, không chỉ quyền gọi endpoint. |
| Batch operation | Kiểm tra từng object hoặc xác minh toàn bộ tập trước khi thực hiện; tránh xử lý một phần ngoài ý muốn. |
| Nested resource | Kiểm tra cả object cha và object con thuộc đúng quan hệ. |

Ví dụ `GET /users/{user_id}/invoices/{invoice_id}` cần kiểm tra invoice thực sự thuộc user path đó và người gọi có quyền truy cập user/invoice tương ứng. Không chỉ kiểm tra invoice ID tồn tại.

## 10. List, search và pagination cũng cần lọc quyền

Một lỗi phổ biến là endpoint đọc một object có kiểm tra ownership, nhưng endpoint list/search lại trả toàn bộ dữ liệu theo filter do client cung cấp.

Ví dụ không an toàn:

```sql
SELECT * FROM invoices
WHERE tenant_id = :tenant_from_request
ORDER BY created_at DESC;
```

Nếu `tenant_from_request` do client tùy ý đặt, người dùng có thể thay tenant để đọc dữ liệu khác. API cần xác định tenant từ membership/claim đáng tin cậy và thêm policy filter:

```sql
SELECT i.*
FROM invoices AS i
WHERE i.tenant_id = :authorized_tenant
  AND EXISTS (
      SELECT 1
      FROM invoice_access AS a
      WHERE a.invoice_id = i.invoice_id
        AND a.subject_key = :verified_subject
        AND a.permission = 'read'
  )
ORDER BY i.created_at DESC;
```

Đây là ví dụ minh họa quan hệ truy cập. Cấu trúc thật tùy mô hình dữ liệu. Điểm quan trọng là lọc quyền phải xảy ra phía server trước khi phân trang và trả dữ liệu. Nếu phân trang trước rồi lọc sau, response có thể lộ tổng số bản ghi, tạo trang rỗng bất thường hoặc bỏ sót dữ liệu hợp lệ.

Áp dụng tương tự cho search index, autocomplete, report, export, GraphQL resolver và endpoint tải file. Mọi đường truy cập đến cùng một object phải tuân theo policy nhất quán.

## 11. Kiểm tra nested resource và quan hệ cha-con

Giả sử API có:

```text
/projects/{project_id}/documents/{document_id}
```

Không đủ nếu chỉ xác minh người dùng có quyền với `document_id`. API cần xác minh document thực sự thuộc `project_id` trong path và người dùng có quyền trên project cũng như document. Nếu kẻ tấn công thay `project_id` hoặc `document_id`, API không được truy cập nhầm object ở quan hệ khác.

Với resource có quan hệ nhiều-nhiều, dùng policy kiểm tra quan hệ thật trong dữ liệu. Không tin cặp ID do client gửi như một bằng chứng rằng hai object có quan hệ hợp lệ.

## 12. Scope, role và permission không phải cùng một khái niệm

Các hệ thống có thể dùng nhiều thuật ngữ gần nhau:

| Khái niệm | Ý nghĩa |
|---|---|
| OAuth scope | Phạm vi quyền được cấp cho client/token theo hợp đồng Authorization Server và API. |
| Application permission/app role | Quyền cấp cho workload/client trong app-only context theo nền tảng. |
| User role | Vai trò nghiệp vụ của người dùng trong ứng dụng hoặc tenant. |
| Object permission | Quyền cụ thể trên một tài nguyên, ví dụ read/update/share một invoice. |
| Policy | Tập điều kiện kết hợp subject, resource, action và environment để ra quyết định. |

Claim như `scope`, `scp`, `roles` hoặc `permissions` có cách sử dụng tùy token profile/provider. Không giả định tất cả OAuth access token đều chứa cùng tên claim. Resource Server cần cấu hình rõ issuer, audience và quy tắc diễn giải token đã được thỏa thuận.

## 13. Mã phản hồi và chống dò tìm tài nguyên

Thông thường:

- `401 Unauthorized`: không có credential hợp lệ, token hết hạn/sai chữ ký/sai issuer/audience hoặc không thể xác thực request.
- `403 Forbidden`: danh tính/token hợp lệ nhưng thiếu scope hoặc không có quyền thực hiện hành động.
- `404 Not Found`: có thể được dùng thay cho 403 trong một số policy để không tiết lộ sự tồn tại của object mà người gọi không được phép biết.

Việc dùng 404 để giảm khả năng dò ID không thay thế kiểm tra authorization. API vẫn phải thực thi cùng một policy và bảo đảm response không làm lộ dữ liệu qua message, timing, pagination count hoặc metadata phụ.

Không phản chiếu token, object metadata nhạy cảm hoặc lý do nội bộ chi tiết trong lỗi gửi cho client. Ghi audit event an toàn ở phía server bằng request ID và mã policy, không ghi access token.

## 14. Cache và tác vụ bất đồng bộ

### Cache

Nếu API cache response theo URL/object ID mà không đưa subject, tenant hoặc policy context vào cache key, dữ liệu của người dùng A có thể được trả cho người dùng B. Cache phải phân vùng theo tenant/subject/permission context khi nội dung phụ thuộc quyền, hoặc chỉ cache dữ liệu công khai. Khi quyền bị thu hồi hoặc membership thay đổi, cần invalidation phù hợp.

### Background jobs

Một request tạo export có thể được xử lý sau khi HTTP request kết thúc. Hệ thống cần lưu ngữ cảnh chủ thể, tenant, resource và policy cần thiết theo cách an toàn. Khi job thực thi hoặc khi người dùng tải kết quả, phải kiểm tra quyền theo chính sách hiện hành; không mặc định quyền tại thời điểm tạo job vẫn còn hiệu lực mãi mãi.

Không truyền refresh token vào queue hoặc job worker. Nếu worker cần gọi API, dùng access token đúng audience hoặc workload identity riêng theo kiến trúc. Không lưu access token trong payload job nếu có thể lấy credential theo danh tính workload tại thời điểm chạy.

## 15. Race condition và kiểm tra lại trước khi thay đổi dữ liệu

Quyền có thể thay đổi giữa lúc kiểm tra và lúc thực hiện thao tác: user bị gỡ khỏi nhóm, tài nguyên chuyển owner hoặc trạng thái hóa đơn bị khóa. Với thao tác nhạy cảm, cần bảo đảm kiểm tra authorization và cập nhật dữ liệu có tính nhất quán phù hợp.

Các cách giảm rủi ro:

- Thực hiện policy check và mutation trong cùng transaction khi dữ liệu cho phép.
- Dùng version/optimistic concurrency để phát hiện object hoặc membership đã thay đổi.
- Với thao tác tài chính/nhạy cảm, xác minh lại trạng thái và quyền ngay trước commit.
- Ghi audit event về subject, client, action, resource và kết quả, không ghi token.
- Nếu authorization service ngoài hệ thống không khả dụng, áp dụng fail-closed cho thao tác nhạy cảm thay vì mặc định cho phép.

## 16. Ví dụ pseudocode quyết định truy cập

```text
function readInvoice(request):
    token = validateAccessToken(request.authorizationHeader)
    if token is invalid:
        return 401

    if token.audience does not include invoicesApi:
        return 401

    if not tokenHasScope(token, "invoices.read"):
        return 403

    principal = resolveTrustedPrincipal(token)
    invoice = loadInvoice(request.path.invoiceId)
    if invoice does not exist:
        return 404

    decision = authorizationPolicy.evaluate(
        subject = principal,
        action = "invoice.read",
        resource = invoice,
        tenant = resolveAuthorizedTenant(principal, invoice),
        environment = currentRequestContext
    )

    if decision is not ALLOW:
        return 404 or 403 according to anti-enumeration policy

    return 200 with permitted invoice fields
```

Pseudocode thể hiện thứ tự khái niệm. Hệ thống thực tế nên tối ưu truy vấn để tránh tải object trước khi xác minh quyền nếu việc đó có thể làm lộ thông tin hoặc gây side channel. Quan trọng là quyết định cuối cùng phải ràng buộc đúng principal, action, resource và tenant.

## 17. Ma trận kiểm thử BOLA và object authorization

| Ca kiểm thử | Scope/token | Quan hệ với object | Kết quả mong đợi |
|---|---|---|---|
| Người dùng đọc object của mình | `invoices.read` hợp lệ | Là owner | Cho phép. |
| Người dùng đọc object của người khác | `invoices.read` hợp lệ | Không có quan hệ | Từ chối, không trả dữ liệu. |
| Người dùng không có scope đọc | Token hợp lệ | Là owner | Từ chối do thiếu quyền chức năng. |
| Token sai audience | Scope có vẻ phù hợp | Bất kỳ | Từ chối xác thực token. |
| User A thay object ID thành ID của B | Scope hợp lệ | Không có quyền với B | Từ chối; không phụ thuộc ID khó đoán. |
| User gửi `owner_user_id` của B khi tạo object | Scope tạo hợp lệ | Client cố gán owner khác | Server bỏ qua/từ chối trường bảo vệ và gán owner theo policy. |
| User đổi `tenant_id` trong query | Token hợp lệ | Không thuộc tenant đó | Từ chối; tenant được xác định từ membership đáng tin cậy. |
| List endpoint với filter tenant khác | Scope đọc hợp lệ | Không có membership | Không trả object của tenant khác và không lộ count. |
| Nested resource dùng project ID sai | Scope hợp lệ | Document không thuộc project | Từ chối. |
| App-only workload đọc tenant chưa cấp | App permission hợp lệ cho tenant khác | Workload không được gán tenant | Từ chối. |
| User bị gỡ khỏi nhóm trong lúc request | Token vẫn chưa hết hạn | Membership đã bị thu hồi | Policy hiện hành được áp dụng; thao tác nhạy cảm không tiếp tục bằng quyền cũ. |
| Cache response của A được request bởi B | Cả hai token hợp lệ | Cache context khác nhau | Không trả dữ liệu A cho B. |

Kiểm thử phải bao phủ read, list, search, create, update, delete, export, batch và các API phụ trợ. Dùng hai danh tính thử nghiệm với tài nguyên riêng biệt để xác nhận việc thay ID không làm lộ dữ liệu.

## 18. Lỗi triển khai thường gặp

- **Chỉ kiểm tra scope:** cho phép truy cập mọi object dù người gọi không có quyền sở hữu/quan hệ.
- **Dùng UUID thay kiểm tra quyền:** ID khó đoán không phải authorization control.
- **Tin owner ID/tenant ID do client gửi:** client có thể sửa request; server phải xác định từ dữ liệu tin cậy.
- **Chỉ bảo vệ endpoint đọc đơn lẻ:** list/search/export/batch vẫn có thể làm lộ dữ liệu.
- **Lọc quyền sau pagination:** có thể lộ số lượng, tạo kết quả không nhất quán và làm sai phân trang.
- **Không kiểm tra object cha-con:** cho phép ghép ID từ hai quan hệ khác nhau để truy cập tài nguyên.
- **Nhầm app permission với user role:** workload có thể bị cấp quyền vượt quá ngữ cảnh người dùng.
- **Cache thiếu tenant/subject context:** response của người này có thể được dùng cho người khác.
- **Tin token còn hạn nghĩa là quyền không đổi:** membership, ownership và trạng thái nghiệp vụ có thể thay đổi trước khi token hết hạn.
- **Cho phép mặc định khi policy service lỗi:** tạo fail-open cho thao tác nhạy cảm.

## 19. Ghi nhớ

Scope giới hạn loại thao tác client có thể yêu cầu từ API; nó không tự chứng minh người dùng hoặc workload được phép truy cập một object cụ thể. Resource Server phải xác minh access token, audience và scope, sau đó kiểm tra subject/workload, tenant, ownership hoặc quan hệ với object và điều kiện nghiệp vụ. Kiểm tra phải áp dụng cho read, list/search, create, update, delete, nested resource, export và batch; không tin ID, owner hoặc tenant do client gửi. Với delegated token, kết hợp scope với quyền của người dùng; với app-only token, giới hạn workload theo tenant/resource đã được phê duyệt. Dùng query filtering phía server, cache key có phân vùng quyền, kiểm soát tác vụ nền và fail-closed cho thao tác nhạy cảm. Kiểm thử BOLA bằng cách thay object ID giữa hai danh tính để bảo đảm không thể đọc hoặc sửa tài nguyên của nhau.

## Tài liệu chuẩn tham khảo

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, mục 3.3 Access Token Scope.
- RFC 9068 — *JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OWASP API Security Top 10 — API1: Broken Object Level Authorization (BOLA).
- OpenID Connect Core 1.0 — Subject Identifier và xác minh danh tính OIDC.
