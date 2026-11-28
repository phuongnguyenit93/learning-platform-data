# Policy documentation: tài liệu hóa chính sách phân quyền

## Mục tiêu bài học

Trong chương **Policy management** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, bài học này hướng dẫn cách mô tả, quản lý và kiểm chứng **chính sách phân quyền** bằng tài liệu mà người phát triển, người phụ trách nghiệp vụ, đội bảo mật và người vận hành đều có thể đối chiếu. Phạm vi là quyết định cấp quyền theo **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**, bao gồm RBAC, ABAC, quyền cấp đối tượng và tenant, điểm thực thi trên server, kiểm toán cùng kiểm thử lỗ hổng truy cập.

Sau bài học, bạn có thể:

- Giải thích vì sao tài liệu policy là một phần của vòng đời phân quyền và cần gắn với cấu hình/mã nguồn đang thực thi.
- Viết một **policy specification** chỉ rõ ai được thực hiện hành động nào trên đối tượng nào, trong điều kiện nào, với mặc định từ chối.
- Diễn đạt RBAC, ABAC, quyền theo owner/tenant, trường dữ liệu và các trường hợp **DENY** sao cho không nhập nhằng.
- Lập bảng quyết định và ví dụ phản chứng để người kiểm thử xác minh cùng một cách hiểu về policy.
- Ghi lại nguồn thuộc tính tin cậy, PEP/PDP, phiên bản, người sở hữu, phê duyệt, thay đổi, triển khai, rollback và kiểm toán.
- Phát hiện khi tài liệu, code, chính sách đã triển khai và hành vi thực tế lệch nhau.

## 1. Policy documentation là gì?

**Chính sách phân quyền** là tập quy tắc quyết định một yêu cầu truy cập có được cho phép hay không. **Policy documentation** là bản mô tả có cấu trúc về ý định, phạm vi và hành vi có thể kiểm tra của tập quy tắc đó.

Ví dụ yêu cầu nghiệp vụ: “Nhân viên kế toán được xem hóa đơn của công ty”. Câu này chưa đủ để triển khai an toàn:

- “Nhân viên kế toán” là role nào? Role có giới hạn theo tenant hoặc dự án không?
- “Xem” có bao gồm tìm kiếm, tải file đính kèm, export CSV và các trường dữ liệu nhạy cảm không?
- Hóa đơn của công ty nào? Người đang xem có phải thành viên hiện hành của tenant đó không?
- Hóa đơn riêng tư do người khác phụ trách có được xem không?
- Ai có thể ủy quyền hoặc impersonate người dùng? Một service nội bộ có thể dùng quyền rộng hơn không?
- Khi role bị thu hồi, bao lâu quyết định mới thay đổi? Policy xử lý lỗi dữ liệu thế nào?

Một tài liệu chính sách tốt trả lời được các câu hỏi này bằng **quy tắc xác định**, ví dụ kiểm tra được bằng request và kết quả mong đợi. Nó không chỉ là danh sách tên role hay bản chụp màn hình cấu hình.

### Tài liệu policy, policy thực thi và audit khác nhau

| Thành phần | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Policy specification** | Hệ thống *phải cho phép/từ chối* khi nào? | Chỉ thành viên tenant A được xem hóa đơn của tenant A; role và owner quyết định phạm vi |
| **Policy implementation** | Quy tắc được thực thi bằng gì? | Code kiểm tra quyền, tập rule trong PDP, query filter, RLS |
| **Policy decision** | Với request cụ thể, kết quả là gì? | `DENY` cho Alice đọc hóa đơn Bob |
| **Audit event** | Ai yêu cầu, policy version nào quyết định và chuyện gì đã xảy ra? | `actor=alice`, `action=invoice:read`, `decision=DENY` |
| **Runbook** | Khi phát hiện sự cố hoặc thay đổi quyền thì vận hành ra sao? | Rollback policy, invalidate cache, xử lý yêu cầu truy cập khẩn cấp |

Tài liệu là **nguồn diễn giải và thỏa thuận**; kết quả cấp quyền vẫn phải được **server quyết định và thực thi** theo policy hợp lệ đang triển khai. Một trang tài liệu không tự bảo vệ API.

## 2. Các nguyên tắc viết chính sách rõ ràng

### 2.1. Viết thành điều kiện có thể kiểm chứng

Tránh:

> “Người dùng phù hợp có thể truy cập các hóa đơn cần thiết.”

Viết rõ hơn:

> “Với hành động `invoice:read`, chỉ cho phép principal là thành viên **đang hoạt động** của tenant chứa hóa đơn; principal phải có quyền `invoice:read:any` hoặc có `invoice:read:own` **và** là owner của hóa đơn. Hóa đơn nhãn `restricted` còn yêu cầu `invoice:read:sensitive`. Thiếu bất kỳ thuộc tính tin cậy hoặc điều kiện nào thì từ chối.”

Quy tắc này có thể được đưa vào bảng quyết định và biến thành kiểm thử. Nó cũng cho thấy nhiều lớp:

- **RBAC:** role được ánh xạ sang các permission như `invoice:read:any`.
- **ABAC:** trạng thái membership, nhãn dữ liệu và quan hệ owner là thuộc tính.
- **Object-level authorization:** quyết định áp dụng cho **đúng hóa đơn** đang yêu cầu.
- **Tenant isolation:** người dùng không thể lấy dữ liệu tenant khác chỉ vì đoán được ID.

### 2.2. Định nghĩa rõ mặc định và cách giải quyết xung đột

Tài liệu phải nói rõ khi:

- Không có rule `ALLOW` phù hợp.
- Có rule `ALLOW` và rule `DENY` cùng khớp.
- Thiếu tenant, owner, membership, nhãn phân loại hoặc dữ liệu policy cần thiết.
- Policy Decision Point (PDP) lỗi, timeout hoặc nhận dữ liệu không hợp lệ.

Một lựa chọn phổ biến cho dữ liệu riêng tư là **mặc định DENY**, rule từ chối rõ ràng có ưu tiên cao hơn allow, và **fail closed** khi không đủ thông tin để cấp quyền. Nếu hệ thống sử dụng mô hình kết hợp rule khác, phải ghi chính xác thuật toán kết hợp; không tự suy rằng mọi engine đều có cùng thứ tự ưu tiên.

### 2.3. Không gộp xác thực và phân quyền

Xác thực cho biết **ai đang gọi**, chẳng hạn token đã được xác minh hợp lệ. Phân quyền trả lời **chủ thể đó có được thực hiện hành động trên đối tượng này không**. Vì vậy quy tắc “JWT hợp lệ → được đọc mọi hóa đơn” không phải đặc tả phân quyền đầy đủ.

### 2.4. Cụ thể hóa phạm vi và ngoại lệ

“Admin” có thể là quản trị viên tenant, quản trị viên ứng dụng hoặc người vận hành hạ tầng. Tài liệu phải xác định **phạm vi** và **ngoại lệ**: role `tenant-admin` của A không tự cấp quyền trên B; quyền xem hóa đơn không mặc nhiên bao gồm xuất hàng loạt; “hỗ trợ khẩn cấp” phải có quy trình phê duyệt, thời hạn và audit riêng.

## 3. Bộ trường tối thiểu cho một tài liệu policy

Một policy có thể được tài liệu hóa bằng Markdown đặt cạnh mã nguồn hoặc trong registry tài liệu có quản lý phiên bản. Các nhóm thông tin sau nên được nêu rõ:

| Nhóm | Cần ghi | Vì sao cần |
| --- | --- | --- |
| Định danh | `policy_id`, tên, version, trạng thái, mô tả | Tránh nhầm lẫn policy khác hoặc phiên bản cũ |
| Sở hữu | Nhóm/owner phụ trách, người phê duyệt, liên hệ vận hành | Có trách nhiệm khi yêu cầu thay đổi hoặc điều tra |
| Phạm vi | Service/API/entry point, tenant/resource/action áp dụng | Không bỏ sót một đường gọi |
| Chủ thể | User/service/workload, actor và effective subject khi ủy quyền | Không dùng quyền service để vượt quyền người dùng |
| Tài nguyên | Kiểu resource, ID/scope, thuộc tính dùng khi kiểm tra | Quyền phải gắn với đúng đối tượng |
| Quy tắc | Điều kiện ALLOW/DENY, thứ tự ưu tiên, mặc định | Kiểm thử được và không có hành vi mơ hồ |
| Nguồn thuộc tính | Token xác thực, membership DB, owner/ACL, PIP | Tránh tin dữ liệu client tự khai |
| Nghĩa của quyết định | ALLOW, DENY, INDETERMINATE; nghĩa và hành vi khi lỗi | Giữ hệ thống fail closed |
| Enforcement | PEP, PDP, query/repository, field filtering | Chỉ rõ nơi kiểm tra thật sự diễn ra |
| Phụ thuộc thời gian | Policy/grant revision, TTL, invalidation, thời điểm hiệu lực | Ngăn quyết định cũ tồn tại sau thu hồi quyền |
| Kiểm chứng | Decision table, test case, ca lạm dụng, link kiểm thử | Reviewer biết cách chứng minh policy đúng |
| Vòng đời | Lý do, ticket, approval, lịch sử, thời gian áp dụng, rollback | Giảm rủi ro thay đổi âm thầm |
| Audit | Event, reason code, policy version, actor/action/resource | Có thể điều tra các quyết định cụ thể |

Không phải mọi hệ thống cần một tài liệu dài giống nhau cho mỗi rule. Có thể **dùng mẫu chuẩn**, rồi liên kết tới bảng role, permission registry và policy engine chung để tránh sao chép nội dung. Các trường có ý nghĩa bảo mật cần được mô tả rõ ngay tại nơi người thực thi và reviewer đọc.

## 4. Mẫu tài liệu policy có thể tái sử dụng

Mẫu sau là một **khung Markdown** để điền. Những mục không áp dụng nên ghi “Không áp dụng — lý do ...”, tránh để trống khiến người đọc không biết thiếu thông tin hay không có quy tắc.

```markdown
# [Policy ID] — [Tên chính sách]

## Metadata
- Version / status / effective_at:
- Policy owner / security reviewer / approver:
- Related requirements / change ticket:
- Scope: services, APIs, actions, resource types, tenants:

## Mục tiêu và ranh giới
- Dữ liệu và hành động cần bảo vệ:
- Ai có thể biết tài nguyên tồn tại:
- Những đường truy cập được bao phủ / không bao phủ:

## Định nghĩa thuật ngữ
- Actor, effective subject, caller service:
- Các role / permission và phạm vi:
- Thuộc tính nào do nguồn nào xác nhận:

## Quy tắc quyết định
- Default: DENY / algorithm:
- Explicit DENY conditions:
- ALLOW conditions:
- Missing attributes / PDP errors:
- Field-level / tenant / object-level restrictions:

## Enforcement
- PEP/PDP/PIP, repository filters, các điểm vào khác:
- Token, delegation và tenant verification:
- Caching / invalidation / latency-to-revoke:

## Chứng minh
- Decision table gồm ALLOW, DENY và trường hợp biên:
- Abuse cases / automated tests:
- Audit event, reason codes và policy version:

## Thay đổi và vận hành
- History / phê duyệt:
- Kế hoạch rollout, rollback, đánh giá tác động:
- Người chịu trách nhiệm kiểm tra tính đồng bộ docs/code:
```

Mẫu này nên được lưu và review như một hiện vật có version. Nếu policy được quản lý hoàn toàn bằng rule-as-code, có thể sinh một phần bảng quyền và metadata trực tiếp từ registry, nhưng **lý do nghiệp vụ, ngoại lệ, threat model và quy trình phê duyệt** vẫn cần được diễn giải.

## 5. Ví dụ hoàn chỉnh: quyền đọc hóa đơn của tenant

Sau đây là **policy minh họa**, chưa phải quy tắc mặc định của mọi sản phẩm.

### 5.1. Metadata và phạm vi

| Thuộc tính | Giá trị ví dụ |
| --- | --- |
| Policy ID | `AUTHZ-INVOICE-READ` |
| Version | `2.3.0` |
| Status | `approved` |
| Owner | Nhóm Billing Platform |
| Security reviewer | Nhóm Application Security |
| Action | `invoice:read` |
| Resource | Một hóa đơn cụ thể (`invoice`) |
| PEP | Invoice Service tại handler và tầng dữ liệu |
| PDP/PIP | Policy engine và nguồn membership/owner/classification |
| Kết quả mặc định | `DENY` |
| Chính sách xung đột | Explicit deny ưu tiên; thiếu dữ liệu bắt buộc → từ chối |

Các quyền minh họa:

- Role `billing-admin` trong tenant cấp `invoice:read:any`.
- Role `billing-viewer` trong tenant cấp `invoice:read:own`.
- Role `billing-compliance` cấp thêm `invoice:read:sensitive`; quyền này **không tự cấp** quyền đọc mọi hóa đơn.
- Các role có hiệu lực **trong tenant nơi được gán**, không phải toàn hệ thống.

### 5.2. Định nghĩa chủ thể, hành động, tài nguyên, ngữ cảnh

**Subject:** effective user đã được xác thực, cùng principal kind/issuer/ID. Nếu lời gọi từ một service, cần giữ danh tính **caller service** và phạm vi ủy quyền đáng tin cậy. Tác vụ chỉ có service principal phải sử dụng một policy riêng được phê duyệt.

**Action:** `invoice:read` có nghĩa đọc các field thông thường của **một hóa đơn**. Quyền `invoice:export`, `invoice:update`, `invoice:delete` và đọc các field nhạy cảm khác là hành động/đặc quyền riêng.

**Resource:** `invoice_id` trong `tenant_id`, `owner_id` và nhãn `classification` được tải từ nguồn có thẩm quyền. Mặc dù client gửi ID và tenant trong URL, server phải xác minh tài nguyên **thật sự thuộc phạm vi đó**.

**Context:** membership tenant đang hoạt động, danh sách permission được cấp trong tenant, quan hệ owner, trạng thái delegation, caller workload permission (nếu có), policy revision và điều kiện ABAC liên quan.

### 5.3. Các quy tắc có thể kiểm tra

**DENY trước khi ALLOW** khi xảy ra bất kỳ điều kiện nào:

1. Credential không hợp lệ hoặc không xác định được subject đáng tin cậy.
2. User không còn membership active của tenant chứa invoice.
3. Tenant yêu cầu khác tenant đã được xác minh/không được phép sử dụng.
4. Không thể xác minh owner, classification hoặc dữ liệu permission cần thiết.
5. Đường gọi service-to-service không có quyền `invoice:read` của workload hoặc delegation hợp lệ.
6. Invoice có nhãn `restricted` nhưng subject thiếu `invoice:read:sensitive`.

Nếu không bị từ chối ở các điều kiện trên, **ALLOW** chỉ khi ít nhất một điều kiện sau đúng:

- Subject có `invoice:read:any` trong tenant.
- Subject có `invoice:read:own` trong tenant **và** `invoice.owner_id == subject.id`.

Nếu không khớp điều kiện ALLOW, kết quả **DENY**. Không suy rằng role `billing-compliance` tự cấp `invoice:read:any`; một quyền bổ sung cho dữ liệu nhạy cảm không thay thế quyền đọc cơ bản.

### 5.4. Bảng quyết định (decision table)

Giả định tất cả request dùng token hợp lệ, trừ khi ghi khác; invoice `INV-42` thuộc tenant A, owner Alice.

| Request | Membership / permission | Ngữ cảnh khác | Quyết định |
| --- | --- | --- | --- |
| Alice đọc `INV-42` | `invoice:read:own` trong A | Owner Alice, nhãn `normal` | **ALLOW** |
| Bob đọc `INV-42` | Chỉ `invoice:read:own` trong A | Owner là Alice | **DENY** |
| Bob đọc `INV-42` | `invoice:read:any` trong A | Nhãn `normal` | **ALLOW** |
| Bob đọc `INV-42` | `invoice:read:any` trong tenant B | Invoice thuộc A | **DENY** |
| Alice đọc `INV-42` | `invoice:read:own` trong A | Nhãn `restricted`, thiếu `read:sensitive` | **DENY** |
| Alice đọc `INV-42` | `read:own` và `read:sensitive` trong A | Nhãn `restricted`, owner Alice | **ALLOW** |
| Bob đọc `INV-42` | Chỉ `read:sensitive` trong A | Nhãn `restricted` | **DENY** |
| Alice đọc `INV-42` | Role vừa bị thu hồi | Không còn permission hiện hành | **DENY** |
| Alice đọc `INV-42` qua service | User được phép | Caller service thiếu quyền gọi API | **DENY** |
| Alice đọc invoice khác tenant | User được phép trong A | Invoice ở B | **DENY** |
| Request thiếu token | Không có subject đã xác thực | Bất kể invoice có tồn tại | **Không xác thực; không cấp quyền** |
| Alice đọc `INV-42` | Permission có vẻ hợp lệ | PDP/membership không sẵn sàng | **Không cấp quyền; xử lý lỗi vận hành** |

Trong bảng, ký hiệu rút gọn `read:own` và `read:sensitive` là các permission `invoice:read:own` và `invoice:read:sensitive`.

### 5.5. Định nghĩa lỗi công khai

- **401:** thiếu hoặc không xác thực được credential phù hợp.
- **403:** đã xác thực, không có quyền, **nếu chính sách cho phép tiết lộ sự tồn tại của resource**.
- **404:** resource không tồn tại **hoặc** tồn tại nhưng caller không được biết đến. Trường hợp bị che giấu phải có phản hồi nhất quán theo chính sách.
- **5xx:** hạ tầng policy/thuộc tính lỗi khiến không thể xác minh quyền; **không cho phép đọc dữ liệu**.

HTTP status, audit reason code và effect của PDP là ba thứ khác nhau. Tài liệu policy cần quy định cả hành vi nghiệp vụ và cách công khai lỗi; không phải mọi `DENY` đều phải tương ứng `403`.

## 6. Chuyển policy document thành quyết định ở server

Ví dụ TypeScript dưới đây chỉ biểu diễn **logic quyết định** của policy `AUTHZ-INVOICE-READ`. Các trường `principal`, `permissions`, `membership`, `invoice` và `callerServiceAllowed` phải đến từ ngữ cảnh đã được xác minh. Các hàm tải thuộc tính và kiểm tra token không nằm trong ví dụ.

```typescript
type Invoice = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "normal" | "restricted";
};

type VerifiedInput = {
  subjectId: string;
  verifiedTenantId: string;
  membershipActive: boolean;
  permissions: ReadonlySet<string>;
  callerServiceAllowed: boolean;
  delegationValid: boolean;
  invoice: Invoice | null;
};

type Decision = "ALLOW" | "DENY";

function canReadInvoice(input: VerifiedInput): Decision {
  const { invoice, permissions } = input;
  if (!invoice) return "DENY";

  // Deny conditions lấy từ policy version đang áp dụng.
  if (!input.membershipActive) return "DENY";
  if (invoice.tenantId !== input.verifiedTenantId) return "DENY";
  if (!input.callerServiceAllowed || !input.delegationValid) return "DENY";
  if (invoice.classification === "restricted" &&
      !permissions.has("invoice:read:sensitive")) return "DENY";

  const canReadAny = permissions.has("invoice:read:any");
  const canReadOwn =
    permissions.has("invoice:read:own") &&
    invoice.ownerId === input.subjectId;
  return canReadAny || canReadOwn ? "ALLOW" : "DENY";
}
```

**Điểm giới hạn:** `canReadInvoice` nhận một input **đã được xác minh**, không phải dữ liệu client. Không được cho client tự khai `membershipActive=true`, `callerServiceAllowed=true` hoặc `ownerId`. Server cần xác thực request, kiểm tra issuer/audience khi dùng token, lấy membership và thông tin invoice từ nguồn đáng tin, thực thi policy tại Invoice Service, và gắn tenant/owner vào truy vấn DB hoặc dùng RLS thích hợp.

Với thao tác đọc dữ liệu:

```sql
SELECT id, tenant_id, owner_id, classification, amount
FROM invoices
WHERE id = $1 AND tenant_id = $2;
```

Tham số tenant ở đây phải là **tenant đã được xác minh**. Kiểm tra policy sau khi tải metadata, trước khi trả field nhạy cảm. Với các API list/search/export, nên lọc đối tượng theo quyền từ trước hoặc tại tầng truy vấn, tránh tải cả tập dữ liệu rồi vô tình trả count, pagination hoặc trường ngoài phạm vi.

## 7. Tài liệu hóa dữ liệu quyết định và ranh giới tin cậy

Một policy có vẻ rõ nhưng vẫn nguy hiểm nếu không giải thích **thuộc tính đến từ đâu**.

| Thuộc tính | Nguồn có thẩm quyền | Không được suy ra từ |
| --- | --- | --- |
| `subject.id`, issuer, loại principal | Middleware xác thực/token đã xác minh | `X-User-Id` do client tự gửi |
| `caller_service` | Workload identity, service token đã xác minh đúng audience | Tên service trong request body |
| `tenant_id` hiện hành | Context tenant đã xác minh và membership | Query parameter `?tenantId=A` đơn thuần |
| `permissions`/role | IAM/role assignment, policy registry, nguồn grant hiện hành | Role claim stale không được kiểm tra hiệu lực |
| `invoice.owner_id`, `classification` | Repository/DB của service sở hữu dữ liệu | `ownerId` do client khai |
| `delegation`/impersonation | Luồng ủy quyền có kiểm soát, giới hạn hiệu lực | `X-Act-As` tự khai |
| `policy_version` | Registry/deployment metadata của policy đang thực thi | Chuỗi version tùy ý từ client |

Thông tin về **freshness** cũng phải được ghi: role/membership có được cache không, thời gian sống bao lâu, invalidation sau khi thu hồi quyền, chính sách khi PDP/PIP mất kết nối. Nếu policy có điều kiện ABAC theo thời gian, vị trí hoặc mức rủi ro thiết bị, tài liệu cần nêu thời điểm và cách tính các điều kiện đó, kể cả khi không thể cache an toàn.

### PEP, PDP và PIP được đặt ở đâu?

```mermaid
flowchart LR
    U[User hoặc service caller] --> G[API / Gateway]
    G --> PEP[Invoice Service: PEP]
    PEP --> PIP[Membership + Invoice DB: PIP]
    PEP --> PDP[Policy Decision Point]
    PIP --> PDP
    PDP -->|ALLOW hoặc DENY| PEP
    PEP -->|ALLOW: scoped query| DB[(Invoice data)]
    PEP --> AUD[(Audit events)]
```

- **PEP (Policy Enforcement Point):** nơi yêu cầu bị chặn hoặc được phép tiếp tục; với dữ liệu hóa đơn, đây là **service sở hữu dữ liệu** và các lớp truy vấn thích hợp.
- **PDP (Policy Decision Point):** nơi đánh giá quy tắc theo các thuộc tính đầu vào.
- **PIP (Policy Information Point):** nguồn cung cấp thuộc tính cần thiết, chẳng hạn membership, owner, ACL và trạng thái resource.

Nếu cùng một quyết định được kiểm tra ở gateway và service, tài liệu phải phân công **trách nhiệm từng điểm**, không mặc định gateway thay thế kiểm tra object-level tại service. Worker, message handler, GraphQL resolver, search và export cũng phải có đường enforcement tương đương khi chúng truy cập cùng dữ liệu.

## 8. Truy vết giữa yêu cầu, tài liệu, rule, code và test

Tài liệu policy trở nên hữu dụng khi có thể kiểm tra **đúng quy tắc đang chạy**.

Một bảng truy vết minh họa:

| Yêu cầu | Policy rule | Điểm thực thi | Bằng chứng kiểm thử |
| --- | --- | --- | --- |
| Chỉ thành viên tenant được đọc hóa đơn | `membership.active` và tenant match | `InvoiceService.readInvoice` + repository | Test cross-tenant A→B |
| Viewer chỉ được đọc hóa đơn của mình | `read:own AND owner == subject` | PDP/PEP | Test Bob đọc invoice của Alice → DENY |
| Dữ liệu restricted cần permission bổ sung | `classification == restricted → read:sensitive` | PDP và field projection | Test restricted thiếu grant → DENY |
| Service gọi API phải được phép | `caller_service_allowed` + delegation | Auth middleware + PDP | Test service khác không được chuyển ALLOW |
| Khi policy thiếu input phải từ chối | `missing_attribute → DENY` | PEP/PDP error handling | Test PIP timeout/owner không xác định |
| Thu hồi role phải làm mới quyền | Revision/invalidation rule | IAM events + cache/authz layer | Test role removal và request sau thu hồi |

**Không để đường dẫn code hay tên test trong tài liệu trở thành thông tin sai lệch.** Nếu module/handler được đổi tên, tài liệu cần cập nhật cùng thay đổi. Có thể dùng policy ID/version, test tag hoặc link tới repository để giảm nguy cơ mất truy vết.

### Cách dùng bảng quyết định để kiểm thử

Tạo test cho mỗi dòng **ALLOW** và **DENY**, rồi bổ sung các phép thử “thay một thuộc tính”:

- Giữ nguyên user, đổi tenant A sang B.
- Giữ nguyên tenant, đổi owner Alice sang Bob.
- Giữ nguyên user/resource, đổi `invoice:read` thành `invoice:export`.
- Giữ nguyên request, gỡ role hoặc group trong IAM.
- Giữ nguyên mọi thứ, thay `classification=normal` thành `restricted`.
- Giữ nguyên user, đổi caller service hoặc kết thúc phiên impersonation.

Đây là cách tìm ra policy chưa được tài liệu hóa hoặc implementation sử dụng thiếu một chiều context.

## 9. Quản lý phiên bản và phê duyệt thay đổi policy

Một policy phục vụ nhiều service có thể thay đổi hành vi bảo mật trên diện rộng. Tài liệu nên được review cùng chính sách thực thi.

### Vòng đời đề xuất

```mermaid
flowchart TD
    A[Đề xuất thay đổi policy] --> B[Viết yêu cầu và impact]
    B --> C[Chỉnh policy spec và decision table]
    C --> D[Review nghiệp vụ + security]
    D --> E{Đã phê duyệt?}
    E -- Không --> C
    E -- Có --> F[Thay rule/code + tests]
    F --> G[Kiểm thử hồi quy và cross-tenant]
    G --> H[Triển khai có version/rollout]
    H --> I[Giám sát quyết định và audit]
    I --> J[Đánh giá sai khác; rollback nếu cần]
```

Một thay đổi có thể **mở rộng quyền** (allow nhiều người hơn), **thu hẹp quyền**, hoặc chỉ sửa văn bản không làm đổi hành vi. Cần ghi loại thay đổi và người phê duyệt phù hợp. Với mở rộng quyền hoặc chính sách tác động dữ liệu nhạy cảm, thường cần review bảo mật kỹ hơn.

Một entry lịch sử có thể gồm:

```text
policy_id: AUTHZ-INVOICE-READ
from_version: 2.2.0
to_version: 2.3.0
change: restricted invoices require invoice:read:sensitive
rationale: protect classified billing data
requested_by: billing-product
reviewed_by: application-security
approval_ref: change-482
effective_at: 2026-12-01T00:00:00Z
rollout: staged by service/environment
rollback_ref: release-previous-policy
```

Giá trị trên chỉ là **dữ liệu minh họa**. “Được phê duyệt” không đồng nghĩa đã được triển khai; “đã triển khai” không đồng nghĩa mọi replica, cache và worker đã dùng phiên bản mới. Cần tách **policy version trong tài liệu**, **version trong artifact triển khai** và **version thực sự xử lý request**.

### Tài liệu hóa việc thu hồi quyền và cache

Khi thay đổi policy hoặc gỡ role, các quyết định `ALLOW` đã cache có thể còn hiệu lực. Policy documentation nên nêu:

- Mốc hiệu lực và thời hạn cập nhật mong đợi (ví dụ SLA thu hồi).
- Những nguồn dữ liệu phải thay đổi revision: role assignment, membership, ACL, policy.
- Hệ thống phát và nhận invalidation event như thế nào; xử lý khi event đến trễ hoặc không đến.
- Hành động rủi ro cao nào phải bỏ qua cache hoặc kiểm tra lại permission mới nhất.
- Cách phát hiện request còn dùng policy version/decision stale.

**TTL chỉ giới hạn khoảng cũ tối đa trong điều kiện cấu hình đúng; không tự bảo đảm thu hồi tức thời.** Nếu hệ thống có JWT mang role đã cấp trước đó, phải thiết kế kiểm tra effective permission hiện hành hoặc cơ chế phù hợp với mức rủi ro.

## 10. Review policy documentation trước khi phát hành

Một tài liệu đạt mức dùng được nên vượt qua các câu hỏi:

1. **Mục đích:** Vì sao quyền tồn tại, ai chịu trách nhiệm, thay đổi có tác động gì?
2. **Subject:** Ai được xác thực; phân biệt actor, effective subject, caller service, target user?
3. **Action:** Có phân biệt đọc, sửa, xóa, export, admin, truy cập field nhạy cảm không?
4. **Resource:** Đã mô tả tenant, owner, nhãn dữ liệu, ACL và trường hợp ID đoán được chưa?
5. **Context:** Các điều kiện RBAC/ABAC, delegation, thời gian, trạng thái hiện hành lấy từ đâu?
6. **Kết hợp rule:** Mặc định DENY, xung đột, thiếu dữ liệu và lỗi policy được quy định thế nào?
7. **Enforcement:** Những API, job, message handler, search, bulk và field projection nào phải kiểm tra?
8. **Test:** Có ca được phép, bị từ chối, khác tenant, đổi role/owner và policy lỗi không?
9. **Audit:** Có thể truy quyết định về actor, action, resource, policy version và reason code không?
10. **Vòng đời:** Ai phê duyệt, khi nào áp dụng, rollback ra sao và tài liệu/code có cùng phiên bản không?

### Những lỗi tài liệu hóa thường gặp

| Lỗi | Rủi ro | Cách cải thiện |
| --- | --- | --- |
| Chỉ viết “admin được làm mọi thứ” | Không rõ admin của tenant nào, trên resource nào | Ghi scope và danh sách action/resource rõ ràng |
| Chỉ liệt kê role, thiếu permission/action | Dễ cấp quyền ngầm cho endpoint khác | Dùng ma trận role–permission và action semantics |
| Không nêu DENY/default | Người triển khai tự chọn logic thiếu nhất quán | Quy định fail closed và thuật toán kết hợp |
| Không nêu nguồn owner/tenant | Client header hoặc payload giả được tin tưởng | Ghi nguồn thuộc tính có thẩm quyền |
| Chỉ ghi “đã kiểm ở gateway” | Service nội bộ bỏ qua quyền object-level | Định nghĩa PEP tại service/data layer |
| Dùng ví dụ toàn là ALLOW | Bỏ sót BOLA, privilege escalation | Ghi test DENY và dữ liệu khác tenant/owner |
| Không mô tả thu hồi role và cache | ALLOW cũ có thể kéo dài | Ghi revision, invalidation, TTL và SLA |
| Tài liệu sửa nhưng không sửa test/code | Hệ thống chạy một hành vi khác với đặc tả | Yêu cầu review và kiểm thử đi cùng thay đổi |
| Log chứa quá nhiều thông tin nhạy cảm | Lộ token, dữ liệu cá nhân hoặc chiến lược bảo vệ | Ghi audit tối thiểu và phân quyền truy cập log |

## 11. Audit và đối soát hành vi triển khai

Mỗi quyết định quan trọng nên có khả năng liên hệ với **policy ID/version thực tế**, đặc biệt là thao tác quyền cao như gán/gỡ role, export, impersonation và thay đổi chính sách.

Ví dụ bản ghi nội bộ:

```json
{
  "event_type": "authorization.decision",
  "request_id": "req-8fa",
  "actor": {"kind":"user","id":"usr-alice"},
  "effective_subject": {"kind":"user","id":"usr-alice"},
  "action": "invoice:read",
  "resource": {"type":"invoice","requested_id":"INV-42"},
  "tenant_id": "tenant-a",
  "decision": "DENY",
  "reason_code": "SENSITIVE_GRANT_REQUIRED",
  "policy_id": "AUTHZ-INVOICE-READ",
  "policy_version": "2.3.0",
  "enforcement_point": "invoice-service"
}
```

Đây là log **nội bộ có giới hạn quyền truy cập**. API công khai có thể chỉ trả `403` hoặc `404` chung theo chính sách không tiết lộ tài nguyên, không gửi đầy đủ policy rule và reason code cho người gọi. Không ghi access token, secret hoặc dữ liệu khách hàng không cần thiết.

Có thể dùng audit và telemetry để phát hiện lệch giữa tài liệu và thực thi:

- Request `DENY` ở policy dự kiến nhưng thực tế thành `ALLOW`.
- Một service tiếp tục chạy policy version cũ sau thời điểm rollout.
- Đường export/search không áp dụng cùng điều kiện tenant/object.
- Tỷ lệ `DENY` hoặc lỗi policy tăng bất thường sau release.
- Cache vẫn trả `ALLOW` sau khi quyền hoặc ACL đã thay đổi.

Log chỉ cho thấy những request **đã được quan sát**; không thể chứng minh mọi request trong tương lai sẽ đúng. Để tăng độ tin cậy, kết hợp **test tự động, policy simulation, code review, kiểm tra triển khai và audit production**.

## 12. Bài tập vận dụng

Một nền tảng SaaS có ba tenant. Nhân viên Minh có role `project-editor` trong tenant A, được sửa tài liệu do mình tạo. Lan là quản trị viên tenant B. `Export Service` chạy job xuất tài liệu theo yêu cầu người dùng. Nhóm phát triển đang dùng một tài liệu chính sách chỉ ghi:

> “Editor được sửa tài liệu. Admin được xem toàn bộ. Export Service được truy cập dữ liệu để tạo báo cáo.”

Hãy viết lại thành policy document đủ để review:

1. Xác định **policy ID, version, owner, scope, action** và định nghĩa role cụ thể theo tenant.
2. Mô tả subject/actor/effective subject khi Export Service hoạt động thay mặt Minh; xác thực workload và ủy quyền qua service.
3. Định nghĩa resource, owner, tenant, trạng thái và các điều kiện ABAC phải được kiểm tra trước khi sửa/xuất.
4. Viết điều kiện **ALLOW, DENY, default, missing attribute**; làm rõ Lan là admin tenant B có được xem tài liệu tenant A không.
5. Thiết kế ít nhất tám dòng decision table, gồm hai user, hai tenant, thay owner, role bị thu hồi và job đến trễ.
6. Chỉ ra PEP/PDP/PIP, lớp repository filter và dữ liệu không thể lấy từ header do client tự khai.
7. Đề xuất test hồi quy, audit event cần ghi policy version, SLA invalidation và kế hoạch rollout/rollback.

**Tiêu chí tự đánh giá:** người đọc khác có thể xác định cùng một quyết định cho từng case, chỉ rõ dữ liệu nào đáng tin, biết đoạn mã/điểm thực thi nào cần sửa, và có kiểm thử chứng minh quy tắc đã được áp dụng.

## Ghi nhớ

**Policy documentation** có ích khi nó chuyển mong muốn cấp quyền thành **quy tắc xác định, có phạm vi, có nguồn thuộc tính đáng tin và có bằng chứng kiểm thử**. Một tài liệu phân quyền hoàn chỉnh cần nối được **subject–action–resource–context** với role/permission, tenant, quyền đối tượng, điều kiện ABAC, hành vi DENY, điểm thực thi trên server, audit và vòng đời version/approval. Khi tài liệu, rule triển khai và hành vi thực tế lệch nhau, phải có cơ chế phát hiện, đối soát và sửa đồng bộ.
