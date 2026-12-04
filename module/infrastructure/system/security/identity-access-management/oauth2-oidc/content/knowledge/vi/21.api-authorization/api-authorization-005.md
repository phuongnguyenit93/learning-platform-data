# Ràng buộc hành động, tài nguyên và bối cảnh truy cập

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Phân quyền API**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Một access token hợp lệ chỉ cho biết token được phát hành theo một authorization grant và có thể mang thông tin về client, subject, audience, scope hoặc quyền. Điều đó chưa đủ để kết luận mọi hành động trên mọi tài nguyên đều được phép. Mỗi request đến API cần được đánh giá theo ít nhất bốn thành phần:

- **Subject**: ai hoặc workload nào đang thực hiện request?
- **Action**: subject muốn làm gì?
- **Resource**: hành động nhắm đến đối tượng nào?
- **Context**: request diễn ra trong điều kiện nào và có đáp ứng policy hiện tại không?

Ví dụ, scope `invoice.read` có thể cho phép client gọi nhóm API đọc hóa đơn, nhưng không có nghĩa người dùng được đọc hóa đơn thuộc tenant khác. API vẫn phải kiểm tra quyền trên hóa đơn cụ thể, quan hệ của subject với tenant và các điều kiện nghiệp vụ.

Sau bài học, người học có thể:

- Phân biệt xác thực token với quyết định phân quyền cho từng request.
- Mô hình hóa quyết định truy cập theo subject, action, resource và context.
- Kết hợp scope, role, thuộc tính và quan hệ tài nguyên một cách có kiểm soát.
- Thiết kế kiểm tra quyền ở mức object và tenant để chống IDOR/BOLA.
- Áp dụng default-deny, kiểm tra bối cảnh, step-up authentication và audit.
- Tránh các lỗi phân quyền do tin claim quá mức, cache sai hoặc kiểm tra ở sai lớp.

## Xác thực token không phải quyết định cuối cùng về quyền

Resource server/API cần xác minh access token trước khi sử dụng các claim. Tùy loại token, việc xác minh có thể gồm kiểm tra chữ ký hoặc introspection, issuer, audience, thời hạn, trạng thái và các điều kiện profile. Sau đó API mới dùng thông tin đã xác minh làm đầu vào cho authorization policy.

Hai bước trả lời hai câu hỏi khác nhau:

| Bước | Câu hỏi | Ví dụ |
|---|---|---|
| Authentication/token validation | Token có hợp lệ, do issuer tin cậy cấp và dành cho API này không? | Chữ ký hợp lệ, `iss` đúng, `aud` chứa `billing-api`, token chưa hết hạn. |
| Authorization | Subject được phép thực hiện action cụ thể trên resource cụ thể trong context hiện tại không? | Người dùng có quyền `invoice.read` và hóa đơn thuộc tenant mà họ được truy cập. |

Không được bỏ qua authorization chỉ vì token hợp lệ. Ngược lại, không nên chạy policy trên claim chưa xác minh: kẻ tấn công có thể tự tạo payload với `role=admin`, `tenant_id=...` hoặc `scope=...` nếu API chỉ decode JWT mà không verify.

### Access token là đầu vào, không phải toàn bộ policy

Access token có thể chứa hoặc tham chiếu đến:

- `iss`: Authorization Server phát hành token.
- `aud`: resource server dự kiến nhận token.
- `sub`: principal được token đại diện, tùy grant/profile.
- `client_id` hoặc claim nhận diện client: ứng dụng đang yêu cầu quyền.
- `scope`: phạm vi quyền được cấp.
- `roles`, `groups` hoặc claim tùy chỉnh: thuộc tính phục vụ policy nếu issuer và profile định nghĩa.
- `exp`, `nbf`, `iat`, `jti`: thời gian và định danh token.

API phải hiểu semantics của từng claim theo hợp đồng với issuer. Không suy diễn rằng `sub` luôn là End-User; trong Client Credentials Grant, token thường đại diện cho client/service principal. Không xem `client_id` là danh tính người dùng. Không dùng ID Token để gọi API thay access token.

### Audience và scope phải được kiểm tra ở đúng API

Token có chữ ký hợp lệ nhưng được phát hành cho API khác không được chấp nhận. Ví dụ, `aud=reporting-api` không phải căn cứ để truy cập `payments-api`. API phải kiểm tra audience của chính nó.

Scope thường biểu diễn quyền ở mức nhóm API hoặc chức năng. API có thể kiểm tra `invoice.read`, nhưng vẫn cần xác định người gọi có quyền đọc hóa đơn `INV-2048` hay không. Scope rộng không thay thế kiểm tra object-level hoặc tenant-level.

## Mô hình quyết định: subject, action, resource, context

Một authorization decision có thể được mô hình hóa như sau:

```text
Decision = Policy(
    subject,
    action,
    resource,
    context
)
```

| Thành phần | Câu hỏi cần xác định | Ví dụ dữ liệu |
|---|---|---|
| Subject | Ai đang yêu cầu? | User ID nội bộ, service principal, client ID, tenant membership đã xác minh. |
| Action | Muốn thực hiện hành động gì? | `invoice.read`, `invoice.approve`, `user.delete`. |
| Resource | Đối tượng cụ thể nào bị tác động? | Invoice ID, project ID, account ID, record ID. |
| Context | Điều kiện nào áp dụng tại thời điểm này? | Tenant, trạng thái resource, thời gian, risk level, assurance, network/device signal. |

Policy trả về quyết định như `allow` hoặc `deny`, có thể kèm lý do, obligations hoặc yêu cầu bổ sung. Mặc định nên là deny nếu policy không xác định rõ trường hợp được phép.

### Subject

Subject phải được xác định từ token đã xác minh và dữ liệu danh tính đáng tin cậy. Với OIDC user token, RP/resource server có thể ánh xạ `(iss, sub)` sang account ID nội bộ. Với machine-to-machine, subject có thể là service account hoặc workload identity.

Không lấy subject từ `user_id` do client gửi trong request body rồi tin đó là người đang đăng nhập. Client có thể sửa giá trị này. API nên lấy principal từ security context đã xác minh và so sánh với resource ownership/relationship.

### Action

Action nên mô tả ý nghĩa nghiệp vụ, không chỉ dựa trên HTTP method. `GET` có thể đọc dữ liệu nhạy cảm; `POST` có thể tạo, phê duyệt hoặc thực hiện thanh toán. Hai endpoint đều dùng `POST` nhưng có rủi ro và quyền khác nhau.

Ví dụ các action:

- `invoice.read`: xem hóa đơn.
- `invoice.update_draft`: sửa hóa đơn chưa phát hành.
- `invoice.approve`: phê duyệt hóa đơn.
- `payment.execute`: thực hiện thanh toán.
- `user.disable`: vô hiệu hóa tài khoản.

Tách action giúp policy phản ánh đúng nghiệp vụ và tránh cấp quyền rộng chỉ vì nhiều endpoint dùng cùng một HTTP verb.

### Resource

Resource là đối tượng cụ thể mà action tác động. Không chỉ kiểm tra quyền gọi endpoint, API còn phải kiểm tra quyền trên resource được định danh trong path, query hoặc body.

Ví dụ, một principal có quyền đọc hóa đơn trong tenant `north` không được đọc hóa đơn `INV-2048` thuộc tenant `south`, dù endpoint và scope đều hợp lệ.

### Context

Context chứa dữ liệu có thể làm thay đổi quyết định tại thời điểm request:

- Tenant/organization hiện tại và membership còn hiệu lực.
- Trạng thái resource: draft, approved, locked, deleted.
- Thời điểm, khoảng thời gian nghiệp vụ hoặc thời hạn phê duyệt.
- Mức assurance của lần xác thực, nếu action yêu cầu.
- Risk signal như thiết bị mới, vị trí bất thường hoặc network zone.
- Trạng thái tài khoản, session, grant hoặc quyền bị đình chỉ.

Context phải đến từ nguồn đáng tin và có thời hạn phù hợp. Không tin một header `X-Tenant-ID`, `X-Role` hoặc `X-Device-Trusted` do caller tự đặt nếu gateway/API không xác thực và ràng buộc giá trị đó.

## PEP, PDP và nơi thực thi policy

Một mô hình phổ biến tách điểm thực thi và điểm ra quyết định:

- **Policy Enforcement Point (PEP)**: thành phần chặn request và thực thi kết quả allow/deny. PEP có thể nằm ở API gateway, middleware hoặc ngay trong service.
- **Policy Decision Point (PDP)**: thành phần đánh giá policy dựa trên subject, action, resource và context.
- **Policy Administration Point (PAP)**: nơi quản trị, phê duyệt và cập nhật policy.
- **Policy Information Point (PIP)**: nơi cung cấp thuộc tính/quan hệ cần cho quyết định, như tenant membership hoặc trạng thái resource.

```mermaid
flowchart LR
    C[Client] --> G[API Gateway / PEP]
    G --> V[Validate access token]
    V -->|Token hợp lệ| PEP[PEP tại API]
    V -->|Không hợp lệ| X[401 Unauthorized]
    PEP --> PDP[PDP / Policy engine]
    PDP <-->|Attributes and relationships| PIP[PIP: directory, tenant, resource state]
    PAP[PAP: policy administration] --> PDP
    PDP -->|Deny| D[403 Forbidden]
    PDP -->|Allow| S[Execute business action]
    S --> A[Audit event]
    D --> A
```

Gateway có thể chặn token sai, thiếu scope tổng quát hoặc request không phù hợp. Nhưng service sở hữu dữ liệu thường vẫn phải kiểm tra quyền trên object cụ thể vì gateway có thể không biết trạng thái resource, tenant hoặc quan hệ nghiệp vụ mới nhất.

Không đặt toàn bộ authorization ở frontend. Ẩn nút hoặc route chỉ cải thiện trải nghiệm; caller có thể gọi API trực tiếp. Quyết định cuối cùng phải được thực thi phía server/resource owner.

## Kết hợp scope, role, ABAC và ReBAC

Không có một mô hình duy nhất phù hợp cho mọi API. Nhiều hệ thống kết hợp các mô hình:

### Scope-based authorization

Scope thường do Authorization Server cấp cho client và giới hạn nhóm API/hành động mà token có thể yêu cầu. Ví dụ `invoice.read` cho phép gọi các chức năng đọc hóa đơn.

Ưu điểm là scope có thể được kiểm tra nhanh và gắn với authorization grant. Hạn chế là scope thường quá thô để diễn đạt quyền trên từng hóa đơn, tenant hoặc trạng thái nghiệp vụ.

### Role-Based Access Control (RBAC)

RBAC gán role cho principal, rồi ánh xạ role sang các action được phép. Ví dụ `finance-approver` có thể được phép phê duyệt hóa đơn trong một miền tổ chức.

Role cần có phạm vi rõ ràng: role toàn hệ thống khác role trong một tenant/project. Không dùng một claim `admin=true` chung cho mọi resource server nếu ý nghĩa và phạm vi không được định nghĩa chặt.

### Attribute-Based Access Control (ABAC)

ABAC quyết định dựa trên thuộc tính của subject, resource, action và environment. Ví dụ:

- Subject thuộc phòng tài chính.
- Resource có `tenant_id=north` và trạng thái `pending`.
- Action là `invoice.approve`.
- Context cho biết giao dịch dưới hạn mức mà principal được phép phê duyệt.

ABAC phù hợp khi policy phụ thuộc nhiều thuộc tính và điều kiện động. Cần bảo đảm thuộc tính có nguồn tin cậy, cập nhật kịp thời và có schema/semantics rõ.

### Relationship-Based Access Control (ReBAC)

ReBAC dựa trên quan hệ giữa subject và resource, ví dụ người dùng là owner, member, reviewer hoặc delegate của project. Một người có thể đọc tài liệu vì họ là thành viên của project chứa tài liệu đó.

ReBAC hữu ích cho hệ thống cộng tác, tổ chức nhiều tầng và chia sẻ tài nguyên. Cần kiểm tra quan hệ hiện tại, tránh dùng relationship cache quá cũ sau khi membership bị thu hồi.

### Kết hợp nhiều lớp

Một quyết định có thể yêu cầu tất cả điều kiện:

```text
ALLOW only if:
  token is valid
  AND token audience includes this API
  AND token scope permits invoice.approve
  AND subject has finance-approver role in resource tenant
  AND subject is related to the invoice's tenant
  AND invoice.status == "pending"
  AND transaction amount is within subject approval limit
  AND required authentication assurance is satisfied
```

Điều kiện kết hợp giúp tránh tình huống token có scope nhưng subject không có quyền nghiệp vụ trên resource cụ thể.

## Ràng buộc tenant và object-level access

Trong ứng dụng multi-tenant, mọi truy vấn và thao tác phải được ràng buộc với tenant mà principal được phép truy cập. Không dùng tenant ID từ client làm căn cứ duy nhất.

Ví dụ request:

```http
GET /tenants/north/invoices/INV-2048 HTTP/1.1
Host: api.example
Authorization: Bearer <access-token>
```

API cần:

1. Xác minh token và lấy principal từ token đã xác minh.
2. Xác định tenant được phép từ membership/relationship phía server.
3. Tải invoice theo cả `tenant_id` và `invoice_id`, không tìm chỉ bằng ID nếu ID có thể bị đoán hoặc thuộc tenant khác.
4. Kiểm tra action `invoice.read` theo role/relationship/policy.
5. Chỉ trả dữ liệu khi mọi điều kiện đạt.

Ví dụ truy vấn khái niệm:

```sql
SELECT *
FROM invoices
WHERE invoice_id = :invoice_id
  AND tenant_id IN (:tenants_authorized_for_subject);
```

Đây là ví dụ mô hình hóa, không phải câu lệnh thay thế cho policy engine. Truy vấn nên được thiết kế để ràng buộc tenant ngay tại tầng truy xuất dữ liệu khi phù hợp, giảm nguy cơ code quên kiểm tra sau khi tải object.

### IDOR/BOLA

Insecure Direct Object Reference (IDOR) hoặc Broken Object Level Authorization (BOLA) xảy ra khi API cho phép caller truy cập object chỉ vì biết hoặc đoán được ID. Việc token hợp lệ hoặc scope endpoint đúng không ngăn được lỗi này.

Ví dụ:

- Alice có token với `invoice.read`.
- Alice thay `invoice_id` từ hóa đơn của mình sang ID của Bob.
- API chỉ kiểm tra scope rồi trả hóa đơn của Bob.

Lỗ hổng nằm ở việc thiếu kiểm tra subject-resource relationship. API phải kiểm tra ownership, tenant membership hoặc quyền chia sẻ trên từng object.

## Bối cảnh truy cập và xác thực tăng cường

Context có thể bao gồm risk signal, nhưng tín hiệu phải được đánh giá đúng mức tin cậy:

| Context signal | Có thể dùng để | Không nên dùng để |
|---|---|---|
| Network/IP zone | Thêm điều kiện hoặc phát hiện bất thường | Chứng minh chắc chắn danh tính người dùng; IP có thể thay đổi/chia sẻ. |
| Device posture | Tăng/giảm mức rủi ro nếu có nguồn attestation đáng tin | Tin header do browser/client tự gửi. |
| Authentication freshness | Yêu cầu xác thực lại cho hành động nhạy cảm | Suy ra MFA chỉ từ thời điểm đăng nhập mới. |
| `acr`/`amr` đã xác minh theo OIDC policy | Đánh giá mức/phương thức xác thực mà OP khẳng định | Giả định các giá trị tùy provider có semantics giống nhau. |
| Resource state | Ngăn thao tác sai trạng thái, ví dụ phê duyệt invoice đã thanh toán | Dựa trên trạng thái cache cũ mà không kiểm tra lại khi commit. |
| Risk score | Yêu cầu step-up, hạn chế hoặc review | Dùng một điểm số không giải thích được làm quyết định duy nhất cho mọi tình huống. |

Với action rủi ro cao như chuyển tiền, đổi phương thức recovery hoặc cấp quyền quản trị, policy có thể yêu cầu `max_age` ngắn, `acr` phù hợp, xác nhận giao dịch hoặc phê duyệt thứ hai. Freshness và assurance là hai thuộc tính khác nhau: xác thực vừa xảy ra chưa chắc là xác thực đủ mạnh.

Nếu policy yêu cầu step-up, API có thể trả một lỗi/response theo hợp đồng để client khởi tạo OIDC authorization request mới với yêu cầu assurance phù hợp. Sau khi người dùng hoàn tất, RP phải xác minh ID Token mới và ràng buộc kết quả với đúng transaction/hành động đang chờ. Không tiếp tục thao tác chỉ vì client gửi một claim `mfa=true` tự khai.

## Default-deny và xử lý kết quả

Authorization nên mặc định từ chối khi:

- Không xác định được subject tin cậy.
- Action không được policy mô tả.
- Resource không tồn tại hoặc không thuộc phạm vi principal.
- Thiếu thuộc tính/quan hệ cần thiết để đưa ra quyết định.
- PDP/PIP không sẵn sàng và policy yêu cầu fail-closed.
- Context không đáp ứng điều kiện hoặc policy mâu thuẫn.

Không nên chuyển lỗi PDP thành allow để giữ tính sẵn sàng. Nếu nghiệp vụ có trường hợp fail-open, phải được phê duyệt riêng, giới hạn tài nguyên/hành động và có kiểm soát bù trừ. Với dữ liệu cá nhân, tài chính hoặc quản trị, fail-closed thường là lựa chọn an toàn hơn.

### HTTP 401 và 403

| Status | Ý nghĩa phổ biến | Hành vi client |
|---|---|---|
| `401 Unauthorized` | Thiếu hoặc credential/token không hợp lệ theo cơ chế xác thực của API | Có thể cần đăng nhập/lấy token mới; không retry vô hạn với cùng token sai. |
| `403 Forbidden` | Request đã được xác thực nhưng không được phép theo policy | Không lặp lại cùng request như thể token hết hạn; hiển thị quyền bị từ chối hoặc hướng dẫn phù hợp. |
| `404 Not Found` | Resource không tồn tại; một số API dùng để tránh tiết lộ resource tồn tại với caller không có quyền | Phải nhất quán theo policy và không làm lộ thông tin ngoài ý muốn. |

API có thể dùng 404 thay 403 trong một số trường hợp object-level để hạn chế enumeration, nhưng cần thiết kế nhất quán để client và vận hành không hiểu sai.

## Tính nhất quán, cache và thu hồi quyền

Authorization decision có thể phụ thuộc dữ liệu thay đổi nhanh: user bị loại khỏi tenant, role bị thu hồi, resource chuyển trạng thái hoặc consent/grant bị rút. Nếu cache policy hoặc membership quá lâu, quyền đã bị thu hồi vẫn có thể được chấp nhận.

Thiết kế cache cần xem xét:

- Cache key phải bao gồm subject, action, resource và các context attribute có ảnh hưởng đến policy.
- TTL phản ánh mức chấp nhận được của độ trễ thu hồi.
- Thay đổi role, membership hoặc resource ACL cần invalidation/event phù hợp.
- Không dùng kết quả allow của resource A cho resource B chỉ vì cùng subject và action.
- Với thao tác nhạy cảm, kiểm tra lại quyền gần thời điểm commit.

### TOCTOU

Time-of-check to time-of-use (TOCTOU) xảy ra khi policy được kiểm tra ở một thời điểm nhưng trạng thái thay đổi trước khi hành động hoàn tất. Ví dụ, người dùng còn quyền phê duyệt khi API kiểm tra, nhưng membership bị thu hồi trước khi transaction ghi dữ liệu.

Với hành động quan trọng, cần ràng buộc kiểm tra quyền với thao tác commit bằng transaction, version check, conditional update hoặc cơ chế nhất quán phù hợp. Không phải mọi hệ thống cần khóa phân tán; mức bảo đảm cần dựa trên tác động nếu quyết định bị cũ.

## Audit và khả năng giải thích quyết định

Ghi audit đủ để trả lời ai đã làm gì, trên tài nguyên nào, trong điều kiện nào và vì sao được phép/từ chối. Một audit event hữu ích có thể gồm:

- Principal nội bộ hoặc service identity đã xác minh.
- Issuer/client reference và token ID (`jti`) nếu phù hợp, không lưu token nguyên văn.
- Action và resource identifier đã được làm sạch.
- Tenant/organization context.
- Policy/rule version hoặc decision ID.
- Kết quả allow/deny và reason code phù hợp.
- Thời điểm, correlation ID và nguồn request.

Không ghi access token, refresh token, client secret hoặc dữ liệu nhạy cảm không cần thiết. Log phải được bảo vệ khỏi sửa đổi và chỉ cấp quyền đọc cho người có nhiệm vụ.

## Ví dụ tổng hợp

Một nền tảng hóa đơn có nhiều tenant. Nhân viên tài chính được phê duyệt hóa đơn thuộc tenant của mình, nhưng chỉ khi hóa đơn đang ở trạng thái chờ duyệt và số tiền nằm trong hạn mức.

1. Client gửi request đến API với access token.
2. API xác minh token, issuer, audience, thời hạn và scope `invoice.approve`.
3. API lấy subject từ token đã xác minh và ánh xạ sang account nội bộ.
4. API tải invoice theo `invoice_id` và tenant đã được xác định từ membership đáng tin, không tin tenant ID do client tự chọn.
5. PDP đánh giá subject có role `finance-approver` trong tenant đó không, có quan hệ phù hợp với invoice không và action `invoice.approve` có được phép không.
6. PIP cung cấp trạng thái invoice, hạn mức phê duyệt và context hiện tại.
7. Nếu invoice đang `pending`, amount nằm trong limit và mọi điều kiện khác đạt, PDP trả allow. Nếu invoice đã `approved`, amount vượt hạn mức hoặc subject thuộc tenant khác, PDP trả deny.
8. API thực thi cập nhật trong transaction và kiểm tra trạng thái/version để tránh TOCTOU, sau đó ghi audit event.

Trong ví dụ này, scope chỉ cho biết client/token có thể yêu cầu chức năng phê duyệt. Quyền thật sự đối với hóa đơn cụ thể còn phụ thuộc role, tenant, relationship, trạng thái và hạn mức.

## Lỗi thường gặp và cách phòng vệ

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Chỉ kiểm tra token hợp lệ | Người có token có thể thực hiện hành động ngoài quyền nghiệp vụ | Tách token validation khỏi authorization decision. |
| Coi scope là quyền trên mọi object | BOLA/IDOR, đọc hoặc sửa dữ liệu tenant khác | Kiểm tra subject-resource relationship và tenant ở từng object. |
| Tin `user_id`, `tenant_id` hoặc role do client gửi | Caller có thể giả mạo subject/context | Lấy principal từ token đã xác minh và thuộc tính từ nguồn server-side tin cậy. |
| Chỉ phân quyền ở frontend/API gateway | Request trực tiếp đến service có thể bỏ qua kiểm soát | Thực thi PEP tại resource owner/service; gateway chỉ là lớp bổ sung. |
| Dùng role toàn cục cho dữ liệu multi-tenant | Role ở tenant A vô tình có hiệu lực tại tenant B | Ràng buộc role với tenant/resource và kiểm tra membership hiện tại. |
| Cache allow quá lâu | Quyền đã thu hồi vẫn được sử dụng | TTL, invalidation/event và kiểm tra lại trước commit cho action nhạy cảm. |
| Fail-open khi PDP lỗi | Mất policy engine khiến mọi request được phép | Default-deny/fail-closed cho tài nguyên nhạy cảm; có phương án vận hành rõ ràng. |
| Không kiểm tra trạng thái resource | Cho phép hành động sai trình tự nghiệp vụ | Đưa resource state vào policy và kiểm tra nhất quán khi commit. |
| Không audit decision | Khó điều tra truy cập trái phép và chứng minh tuân thủ | Ghi principal/action/resource/context/decision ID, không log token. |

## Nguyên tắc ghi nhớ

- Authorization decision nên xét subject, action, resource và context; token hợp lệ chỉ là đầu vào của quyết định.
- API phải xác minh access token, issuer và audience trước khi sử dụng claim; không decode rồi tin payload.
- Scope giới hạn nhóm API/hành động, nhưng không thay thế kiểm tra object-level, tenant, ownership hoặc relationship.
- Kết hợp RBAC, ABAC và ReBAC theo nhu cầu; thuộc tính/quan hệ phải đến từ nguồn đáng tin và đủ mới.
- Thực thi policy ở server/resource owner với PEP/PDP; frontend chỉ hỗ trợ trải nghiệm.
- Mặc định deny khi thiếu dữ liệu hoặc policy không xác định; không fail-open tùy tiện khi PDP/PIP gặp lỗi.
- Ràng buộc cache với subject/action/resource/context và kiểm tra lại quyền gần thời điểm commit để giảm TOCTOU.
- Với hành động nhạy cảm, kết hợp freshness, assurance (`acr`/`amr`) và điều kiện nghiệp vụ; xác thực mới không tự chứng minh quyền.
- Ghi audit có thể giải thích quyết định nhưng không lưu token hoặc credential nguyên văn.
