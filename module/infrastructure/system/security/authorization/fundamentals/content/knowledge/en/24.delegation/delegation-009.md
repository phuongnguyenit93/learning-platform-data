# Không ủy quyền vượt quyền — Giới hạn quyền khi delegation

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích nguyên tắc **không ủy quyền vượt quyền**: người ủy quyền chỉ được chuyển giao **quyền thực sự có và được phép ủy quyền**, trong phạm vi được policy cho phép.
2. Phân biệt **người ủy quyền (delegator)**, **người nhận ủy quyền (delegate)**, **actor thực**, **effective subject**, **grant**, **permission** và **resource scope**.
3. Thiết kế delegation theo **subject – action – resource – context**, kết hợp RBAC, ABAC, owner, tenant, quan hệ đối tượng, thời hạn, purpose và **separation of duties (SoD)**.
4. Kiểm tra quyền **khi cấp**, **khi dùng**, **khi ủy quyền tiếp** và **khi thu hồi**; tránh mở rộng action, tài nguyên, tenant, field, thời gian hoặc mức ủy quyền.
5. Enforce tại server bằng PEP/PDP/PIP, code TypeScript, SQL và kiểm thử; phát hiện **privilege escalation, BOLA/IDOR, cross-tenant, confused deputy, grant giả, replay và TOCTOU**.

## 1. Nguyên tắc cốt lõi: không được cho đi quyền mình không có

**Delegation** là cơ chế một chủ thể có thẩm quyền giao cho chủ thể khác thực hiện một số hành động **trong phạm vi xác định**. Ví dụ Minh là người phụ trách tài liệu và muốn Lan được đọc tài liệu khi Minh vắng mặt.

Nguyên tắc **không ủy quyền vượt quyền** có hai lớp:

1. **Có quyền thực hiện chưa chắc có quyền ủy quyền.** Minh có thể được đọc tài liệu nhưng policy không cho chia sẻ tài liệu restricted.
2. **Ngay cả khi được ủy quyền, grant tạo ra không được rộng hơn quyền có thể ủy quyền của Minh** về action, tài nguyên, tenant, thời gian và những điều kiện hạn chế khác.

~~~text
Minh được phép:
  document.read(D-101, tenant T-A)
  document.comment(D-101, tenant T-A)

Policy cho Minh có thể ủy quyền:
  document.read(D-101) trong tối đa 48 giờ.

Minh yêu cầu cấp cho Lan:
  document.read(D-101) trong 8 giờ.          -> Có thể Permit.
  document.comment(D-101) trong 8 giờ.       -> Deny theo policy delegable.
  document.update(D-101) trong 8 giờ.        -> Deny: vượt quyền có thể cấp.
  document.read(D-201 thuộc T-B).            -> Deny: vượt resource/tenant.
  document.read(D-101) trong 30 ngày.        -> Deny: vượt thời hạn.
~~~

**“Có thể Permit” không phải Permit tự động**: Lan còn phải được nhận diện và đáp ứng eligibility, membership/grant scope, trạng thái tài liệu, explicit deny và những điều kiện của policy.

### Công thức tư duy

Gọi:

- `A_g(t)`: tập các quyền *đang có hiệu lực* của delegator tại thời điểm `t`.
- `D_g(t)`: tập con thuộc `A_g(t)` được policy cho phép delegator **ủy quyền**.
- `G(t)`: tập quyền do một grant đề nghị/chứa tại thời điểm `t`.
- `C(t)`: tập quyền còn hợp lệ theo tenant, resource, recipient, thời hạn, context, deny và các obligations.

Một yêu cầu delegation hợp lệ phải thỏa:

\[
G(t_{\mathrm{issue}})\subseteq D_g(t_{\mathrm{issue}})\subseteq A_g(t_{\mathrm{issue}})
\]

Khi **sử dụng** grant, một thiết kế thu hồi theo quyền hiện tại còn yêu cầu:

\[
\operatorname{Allowed}(t)
=G(t)\cap D_g(t)\cap C(t)
\]

Đây là **mô hình khái niệm**, không phải thuật toán duy nhất của mọi sản phẩm. Một số hệ thống cho phép *capability* có hiệu lực độc lập trong TTL sau khi cấp; nếu chọn như vậy, phải xác định rõ mô hình thu hồi và rủi ro. Trong bài này, với dữ liệu nhạy cảm và action ghi, chúng ta chọn **kiểm quyền có thể ủy quyền của delegator ở thời điểm dùng** để tránh grant cũ tồn tại sau khi người cấp mất quyền.

## 2. Phân biệt delegation với các cơ chế gần giống

| Khái niệm | Ý nghĩa | Điểm quan trọng |
| --- | --- | --- |
| **Authentication** | Xác định ai gọi request | Xác thực Lan không chứng minh Lan được dùng grant |
| **Role assignment** | Gán role như `editor` tại một tenant | Không nên tạo role rộng chỉ để ủy quyền đọc một document |
| **Delegation grant** | Cấp quyền cụ thể từ delegator tới delegate | Giới hạn action, resource, tenant, TTL và điều kiện |
| **Resource sharing** | Cho người khác truy cập resource qua ACL/grant | Có thể thực hiện mà không “hành động thay mặt” người cấp |
| **Impersonation** | Actor thực thi với effective subject khác | Phải lưu actor thực, scope và quyền giả danh; không chỉ đổi user ID |
| **Ownership transfer** | Thay chủ sở hữu thực của resource | Không phải delegation tạm thời; cần action riêng |
| **Service credential** | Danh tính kỹ thuật của service/worker | Không thay permission nghiệp vụ của người yêu cầu |
| **Capability/token** | Bằng chứng mang quyền trong một phạm vi | Chữ ký đúng không tự giải quyết expiry, revoke, resource scope hay current authority |

Trong ví dụ, Lan là **actor thực** khi gọi API. Nếu grant cho phép Lan đọc thay Minh, audit phải ghi Lan đã đọc bằng grant của Minh, không được giả rằng Minh đang trực tiếp đăng nhập.

### Khi nào cần một grant thay vì role?

Lan chỉ cần xem một tài liệu trong 8 giờ. Gán Lan role `tenant_admin` hoặc `editor` toàn tenant để thực hiện mục tiêu này là **cấp quyền quá rộng**. Một grant đúng mục tiêu có thể là:

~~~text
delegator: Minh
delegate:  Lan
tenant:    T-A
resource:  D-101
action:    document.read
start:     hiện tại
expiry:    sau 8 giờ
redelegate: false
~~~

Role nền của Lan có thể là `viewer`, hoặc chỉ có một membership/identity đủ điều kiện nhận delegation; **không nhất thiết Lan đã có chính permission được ủy quyền**. Nếu Lan vốn đã có quyền `document.read(D-101)`, grant có thể không cần thiết.

## 3. Ủy quyền đúng phải thu hẹp theo nhiều chiều

Không chỉ kiểm tên permission; grant có thể vượt quyền qua **scope**.

| Chiều | Grant hợp lệ thường phải bảo đảm | Ví dụ vượt quyền |
| --- | --- | --- |
| **Action** | Chỉ action được phép delegate | `read` biến thành `update/delete` |
| **Resource** | ID cụ thể hoặc tập resource có thể xác minh | Từ `D-101` thành `all documents` |
| **Tenant** | Chỉ tenant được ủy quyền | Từ `T-A` sang `T-B` |
| **Field** | Không tiết lộ trường ngoài chính sách | Grant đọc title thành đọc bankAccount |
| **Thời hạn** | Không vượt TTL/expiry của nguồn quyền | Cho quyền vô thời hạn |
| **Context** | Giữ yêu cầu step-up, purpose, status, giới hạn | Bỏ qua yêu cầu case hoặc trạng thái draft |
| **Recipient** | Chỉ đúng chủ thể được chỉ định | Token có thể dùng bởi mọi người |
| **Delegation depth** | Không được tự truyền quyền cho người thứ ba | Lan cấp lại cho Hoa dù bị cấm |
| **Quota/amount** | Không vượt hạn mức action nghiệp vụ | Ủy quyền duyệt khoản lớn hơn giới hạn của Minh |
| **Obligations** | Không bỏ masking, audit, phê duyệt | Delegate không cần audit trong khi delegator phải audit |

**Thu hẹp quyền (attenuation)** nghĩa là mỗi bước chuyển quyền không làm tăng tập quyền hoặc nới lỏng điều kiện. Một grant có thể **nhỏ hơn đáng kể** quyền của delegator; đó là mục tiêu của least privilege.

### “Read” không phải một quyền vô điều kiện

Minh có quyền đọc `D-101` khi đang làm việc trong case kiểm tra `C-7`. Nếu quyền đó phụ thuộc case, grant không nên cho Lan đọc tài liệu ở mọi mục đích. Có thể policy cấm delegation hoàn toàn đối với dữ liệu case, hoặc chỉ cho Lan được đọc trong một case có scope tương ứng được hệ thống xác minh.

Không dùng boolean `canRead=true` làm mô tả đầy đủ nếu quyền còn phụ thuộc **ngữ cảnh**. Một delegator có thể có permission đọc một tài liệu normal nhưng không được mở dữ liệu restricted; grant cũng không được xóa điều kiện field-level.

## 4. Không được ghép quyền theo kiểu “tích Descartes” ngoài ý muốn

Đây là lỗi thiết kế khó phát hiện khi giao diện cấp grant hỗ trợ nhiều tài nguyên và nhiều action.

Giả sử Minh có:

~~~text
(D-101, document.read)      — được phép ủy quyền
(D-102, document.update)    — được phép ủy quyền

Minh KHÔNG có:
(D-101, document.update)
(D-102, document.read)
~~~

Nếu UI lưu hai mảng độc lập:

~~~json
{
  "resourceIds": ["D-101", "D-102"],
  "actions": ["document.read", "document.update"]
}
~~~

và server coi grant đại diện cho **mọi tổ hợp**, grant sẽ vô tình thêm cả `(D-101, update)` và `(D-102, read)`.

**Một grant dạng mảng có nghĩa là tích các resource × action thì cần xác minh TỪNG CẶP**:

\[
\forall r\in R,\ \forall a\in A:\ (r,a)\in D_g(t)
\]

Một thiết kế khác tốt hơn là lưu trực tiếp danh sách **cặp resource–action**:

~~~json
{
  "grantedPairs": [
    { "resourceId": "D-101", "action": "document.read" },
    { "resourceId": "D-102", "action": "document.update" }
  ]
}
~~~

Cả hai cách đều có thể hợp lệ nếu policy và serializer hiểu rõ ngữ nghĩa. Không suy quyền bằng cách lấy union action từ một resource rồi áp vào tất cả resource khác.

## 5. Chỉ có permission hành động chưa đủ để “được delegate”

Một hệ thống nên phân biệt:

~~~text
document.read(D-101)           -> được đọc
document.read.delegate(D-101)  -> được cấp quyền đọc D-101 cho người khác
document.share(D-101)          -> cấp ACL theo chính sách sharing
document.update(D-101)         -> được sửa
delegation.create              -> được dùng function tạo grant theo role/scope
delegation.revoke              -> được thu hồi grant theo điều kiện
~~~

Các action này có thể được biểu diễn bằng role–permission catalog hoặc bằng thuộc tính `delegable` trên quyền đã được PDP xác minh. Nhưng **đừng cho mọi người có `document.read` tự ủy quyền read**, trừ khi đó là chính sách được chọn rõ ràng.

### Quyền không thể ủy quyền

Một số quyền nên **non-delegable** theo chính sách:

- `membership.grantRole`, `policy.publish`, quyền đổi cấu hình IAM.
- `document.transferOwnership` nếu giao dịch yêu cầu owner thực trực tiếp xác nhận.
- `audit.events.delete` — có thể không được cấp cho bất cứ actor ứng dụng nào.
- Approval trong quy trình yêu cầu **SoD cá nhân** và không cho ủy quyền thay mặt.
- Quyền sử dụng credential khẩn cấp hoặc break-glass.

Đây là lựa chọn nghiệp vụ/an ninh; hệ thống có thể có quy trình delegation đặc biệt cho một số action quản trị nhưng phải có **policy riêng**, phê duyệt độc lập, TTL, audit và không làm biến mất SoD.

### Quyền cấp grant không nên tự cấp lại chính nó

Nếu Minh có `delegation.create` để cấp quyền đọc tài liệu cho Lan, điều đó **không tự cho phép** Minh cấp `delegation.create` cho Lan. Nếu Lan được phép ủy quyền tiếp, phải có rule riêng về **re-delegation** và giới hạn depth.

## 6. Bốn thời điểm bắt buộc quan tâm

| Thời điểm | Câu hỏi authorization | Nếu bỏ qua |
| --- | --- | --- |
| **Issue** — tạo grant | Delegator **hiện có** quyền có thể ủy quyền cho đúng recipient/action/resource? | Tạo grant vượt quyền ngay từ đầu |
| **Use** — dùng grant | Grant còn hợp lệ? Actor đúng người nhận? Issuer còn quyền và resource còn đúng phạm vi? | Dùng grant stale hoặc bị thu hồi |
| **Re-delegate** — cấp tiếp | Grant cha cho phép cấp tiếp? Grant con có là tập con và còn trong TTL/depth? | Permission amplification qua chuỗi |
| **Revoke/expire** | Ai được thu hồi, khi nào và tác động tới grant con/job/cache? | Quyền tồn tại sau khi không còn căn cứ |

Không có kiểm tra ở thời điểm dùng, một grant được cấp hợp lệ ngày hôm qua có thể tiếp tục hoạt động sau khi delegator bị suspend hoặc resource đã chuyển tenant.

### Khi issue

~~~text
Client:  Minh yêu cầu cấp document.read(D-101) cho Lan 8 giờ.
Server:
  xác thực Minh;
  lấy D-101 và tenant thật;
  xác minh Minh có document.read(D-101);
  xác minh Minh được delegate document.read(D-101);
  xác minh Lan đủ điều kiện nhận ở tenant T-A;
  xác minh TTL, scope, purpose, SoD và approval;
  ghi grant/chi tiết scope bằng transaction + audit.
~~~

### Khi use

~~~text
Client: Lan gọi GET /documents/D-101 với grant G-7.
Server:
  xác thực actor thực = Lan;
  load G-7 từ nguồn tin cậy;
  xác minh recipient=Lan, tenant/action/resource khớp;
  kiểm status, hiệu lực, TTL, revocation và các hạn chế;
  kiểm quyền có thể ủy quyền của Minh vẫn còn hiệu lực
    (theo chính sách continuous authority của bài);
  kiểm tenant/field/context/deny và obligations;
  chỉ trả nội dung sau Permit cuối cùng.
~~~

**Cấp grant và dùng grant đều là các request cần authorization**, không phải “đã lưu row rồi thì cứ thực thi”.

## 7. Mô hình chủ thể: actor, delegator và effective subject

Một request delegation nên giữ thông tin:

| Danh tính | Chức năng | Audit cần giữ |
| --- | --- | --- |
| `actorId` | Ai đang thật sự gửi request | Có |
| `delegateId` | Người được chỉ định nhận quyền | Có |
| `delegatorId` | Người đã cấp grant | Có |
| `effectiveSubjectId` | Người mà actor được cho phép đại diện nếu có impersonation | Có nếu mô hình có đại diện |
| `recipientTenantId` | Phạm vi tenant nhận quyền | Có |
| `grantId` | Bản ghi cấp quyền cụ thể đã xác minh | Có |
| `parentGrantId` | Căn cứ khi có re-delegation | Có nếu hỗ trợ |

Nếu Lan dùng G-7 do Minh cấp, **Lan vẫn là actor thực**. Đừng ghi log như thể Minh bấm nút. Nếu service account xử lý request thay Lan, cần ghi service principal và subject được đại diện; không được dùng đặc quyền của service để cấp phép cho thao tác ngoài grant.

### Delegation khác impersonation

Delegation có thể cho phép Lan thực hiện `document.read` theo grant cụ thể mà **không giả danh Minh**. Impersonation là cơ chế mạnh hơn: có thể thay đổi effective identity trong một session đã kiểm soát, nên cần scope và audit chặt. **Header `X-Impersonate-User: minh` không tạo quyền.**

### Delegation không làm Lan thành owner

Grant `read(D-101)` không cập nhật `document.ownerId`; nó không cho phép Lan `transferOwnership`, `share` hoặc đọc sibling document. Chuyển owner vĩnh viễn phải đi qua action khác được định nghĩa riêng.

## 8. Tenant isolation và cross-tenant delegation

Giả sử:

- Minh: `editor` active ở `T-A`, owner `D-101`.
- Lan: `viewer` active ở `T-A`.
- Hoa: `viewer` chỉ active ở `T-B`.

Trong ví dụ **same-tenant delegation**, Minh có thể cấp read cho Lan trong `T-A` nếu được phép delegate. Minh **không** được cấp read tài liệu `T-B`, và không được cấp cho Hoa ở `T-B` bằng cách ghi `recipientTenantId=T-A` giả.

~~~text
Mọi grant được tạo:
  grant.tenantId == resource.tenantId
  issuer membership active ở grant.tenantId
  delegate membership/eligibility hợp lệ ở grant.tenantId
  role/owner/grant nguồn của issuer đúng tenant

Nếu không: Deny.
~~~

### Nếu nghiệp vụ cần chia sẻ sang tenant khác?

Không nên “tắt tenant guard” trong delegation chung. Hãy xây dựng **cross-tenant sharing policy** riêng với:

- Tenant nguồn và tenant nhận.
- Resource và action/field được phép.
- Recipient cụ thể hoặc danh tính đối tác đã xác minh.
- Phê duyệt của phía nguồn và điều kiện nhận nếu cần.
- TTL/revocation và audit của cả hai phía theo quy tắc dữ liệu.

**Được delegate trong một tenant không tự có quyền mở dữ liệu sang tenant khác.** Same-tenant grant và cross-tenant grant là hai hợp đồng bảo mật khác nhau.

## 9. SoD và delegation: không được ủy quyền để tự vượt kiểm soát

Trong nghiệp vụ thanh toán, Minh tạo expense `E-9` và bị policy cấm tự phê duyệt. Minh không thể giải quyết bằng cách ủy quyền `expense.approve(E-9)` cho một tài khoản khác mà Minh cũng kiểm soát, hoặc dùng delegation để hoàn tất hai vai trò trong cùng giao dịch.

### Maker–checker

~~~text
PERMIT expense.approve IF
  approver có permission trong tenant;
  approver không phải người tạo;
  approver độc lập theo policy SoD;
  expense còn pending;
  amount/field/context/approval scope hợp lệ.
~~~

Với delegation, SoD phải xét **actor thực**, **issuer**, **effective subject**, cách ủy quyền và người thụ hưởng. Nếu policy cấm maker có ảnh hưởng quyết định checker, có thể cấm delegation của approval hoặc yêu cầu approver độc lập trực tiếp.

### Trường hợp admin/auditor

Một tenant admin có thể đọc cấu hình nhưng không được sửa audit event gốc. Không thể tạo grant “audit.events.delete” cho auditor để đi vòng vì **delegator không có quyền đó và action vốn không được phép delegate**.

Nếu admin có quyền cấp role trong một danh mục giới hạn, `membership.grantRole` **không mặc nhiên được ủy quyền** cho trợ lý. Phải ngăn cấp grant tạo vòng self-escalation: **có thể tạo delegation grant không đồng nghĩa được cấp mọi permission hoặc cấp quyền tạo grant cho người khác**.

## 10. Luồng PEP – PDP – PIP khi tạo và dùng delegation

~~~mermaid
sequenceDiagram
    participant M as Minh / Delegator
    participant E as API / PEP
    participant P as Resource + Membership PIP
    participant D as PDP
    participant G as Grant Store
    participant L as Lan / Delegate
    M->>E: POST /delegations (D-101, read, Lan, TTL)
    E->>E: Authenticate issuer + action delegation.create
    E->>P: Load resource, current delegable authority, recipient
    P-->>E: Verified tenant + action/resource bindings
    E->>D: Evaluate issuance scope
    D-->>E: Permit / Deny / Indeterminate
    alt Issue Permit
        E->>G: Transaction: create scoped grant + audit/outbox
        G-->>E: G-7
    else Không có Permit
        E-->>M: Không tạo grant
    end
    L->>E: GET /documents/D-101 with G-7
    E->>G: Load grant by ID
    G-->>E: Issuer, recipient, scopes, TTL, status
    E->>P: Revalidate issuer authority + recipient + resource
    P-->>E: Current verified facts
    E->>D: Decide action under grant and policy
    D-->>E: Permit / Deny / Indeterminate
    alt Use Permit
        E-->>L: Chỉ field/resource được phép
    else Không có Permit
        E-->>L: Không tiết lộ
    end
~~~

Trong sơ đồ, PIP trả quyền **có thể ủy quyền** theo action **và từng resource**, không phải một boolean `isOwner` đơn giản. PDP thực thi các ràng buộc tĩnh/động; PEP ở server chịu trách nhiệm **không chạy action** khi thiếu Permit cuối cùng đáng tin.

### Phân công trách nhiệm

| Thành phần | Trách nhiệm |
| --- | --- |
| **PAP** | Quản lý policy action nào delegable, TTL, chiều scope, SoD, version |
| **PIP** | Nạp resource thật, current authority, membership, grant chain và deny |
| **PDP** | Quyết định issue/use/revoke, kết hợp RBAC/ABAC/ReBAC/context |
| **PEP** | Chặn request, enforce field/action, nghĩa vụ và side effect |
| **Grant store** | Lưu immutable provenance/issuer, scope, status, expiry, version |
| **Audit service** | Ghi request/decision/execution và ai dùng quyền được ủy quyền |

**Một PDP Permit cấp grant không phải Permit cho mọi lần dùng sau này.** Grant có thể bị revoke, hết hạn hoặc không còn đáp ứng policy trên resource.

## 11. Dữ liệu grant cần lưu những gì?

Một bản ghi tham khảo:

~~~json
{
  "grantId": "G-7",
  "tenantId": "T-A",
  "issuerId": "user-minh",
  "recipientId": "user-lan",
  "grantedPairs": [
    { "resourceId": "D-101", "action": "document.read" }
  ],
  "validFrom": "2026-11-28T08:00:00Z",
  "expiresAt": "2026-11-28T16:00:00Z",
  "status": "active",
  "allowRedelegation": false,
  "parentGrantId": null,
  "purpose": "temporary-project-review",
  "policyVersion": "delegation.v3",
  "createdByActorId": "user-minh"
}
~~~

Thời gian và ID là minh họa. Grant nên lưu cả:

- **Nguồn quyền:** issuer, grant cha (nếu có), resource/action và cách quyền được xác minh lúc issue.
- **Giới hạn:** tenant, cặp resource–action, thời gian, recipient, purpose, field/mức dữ liệu, hạn mức, độ sâu.
- **Vòng đời:** trạng thái, thời gian revoke, ai revoke, reason, version.
- **Chính sách:** policy version/digest để audit được quyết định.

Trường `purpose` hoặc `allowRedelegation` do người yêu cầu gửi chỉ là **đề nghị**; server phải kiểm policy và ghi **giá trị đã phê duyệt**. Không tin một JSON grant tự tạo từ client như bằng chứng quyền.

### Subject binding

Một grant có `recipientId=user-lan` phải được dùng bởi **Lan đã xác thực**. Chỉ biết `grantId` không đủ. Nếu dùng bearer capability cố ý cho phép người nắm token sử dụng, đó là **mô hình nguy cơ khác**, cần audience, bảo vệ token, anti-replay/expiry, revocation và policy chấp nhận rõ ràng; không vô tình biến grant gắn subject thành bearer token.

## 12. TypeScript: định nghĩa quyền có thể ủy quyền theo **cặp**

Ví dụ sau xây dựng một policy dễ kiểm thử. Tất cả dữ liệu `Authority` và `Membership` đều giả định được server/PIP xác minh từ nguồn tin cậy.

~~~ts
type Action =
  | "document.read"
  | "document.comment"
  | "document.update"
  | "document.delete"
  | "document.transferOwnership"
  | "membership.grantRole"
  | "policy.publish";

type Actor = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
};

type AuthorityBinding = {
  resourceId: string;
  action: Action;
  canDelegate: boolean;
  expiresAtMs: number | null;
};

type IssuerAuthority = {
  userId: string;
  tenantId: string;
  active: boolean;
  canIssueDelegation: boolean;
  bindings: readonly AuthorityBinding[];
};

type ScopedPair = {
  resourceId: string;
  action: Action;
};

type GrantDraft = {
  tenantId: string;
  issuerId: string;
  recipientId: string;
  pairs: readonly ScopedPair[];
  expiresAtMs: number;
  allowRedelegation: boolean;
};

type Grant = GrantDraft & {
  id: string;
  status: "active" | "revoked";
  validFromMs: number;
  parentGrantId: string | null;
  version: number;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

const NON_DELEGABLE: ReadonlySet<Action> = new Set([
  "document.delete",
  "document.transferOwnership",
  "membership.grantRole",
  "policy.publish"
]);

// PIP phải chỉ đưa vào những binding đã được tính từ
// role + object-level + tenant + context theo policy hiện hành.
function hasDelegableBinding(
  authority: IssuerAuthority,
  pair: ScopedPair,
  expiresAtMs: number
): boolean {
  return authority.bindings.some(binding =>
    binding.resourceId === pair.resourceId &&
    binding.action === pair.action &&
    binding.canDelegate &&
    (binding.expiresAtMs === null ||
      expiresAtMs <= binding.expiresAtMs)
  );
}

function decideIssueGrant(input: {
  actor: Actor;
  draft: GrantDraft;
  issuerAuthority: IssuerAuthority | null;
  recipientMembership: Membership | null;
  nowMs: number;
}): Decision {
  const { actor, draft, issuerAuthority, recipientMembership, nowMs } =
    input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!actor.authenticated || draft.issuerId !== actor.id) {
    return deny("ISSUER_IDENTITY_MISMATCH");
  }
  if (!issuerAuthority ||
      !issuerAuthority.active ||
      !issuerAuthority.canIssueDelegation ||
      issuerAuthority.userId !== actor.id ||
      issuerAuthority.tenantId !== draft.tenantId) {
    return deny("ISSUER_LACKS_DELEGATION_AUTHORITY");
  }
  if (!recipientMembership ||
      recipientMembership.userId !== draft.recipientId ||
      recipientMembership.tenantId !== draft.tenantId ||
      recipientMembership.status !== "active" ||
      draft.recipientId === actor.id) {
    return deny("INVALID_RECIPIENT_OR_TENANT");
  }

  // Policy ví dụ: không hỗ trợ redelegation và tối đa 48 giờ.
  const MAX_TTL_MS = 48 * 60 * 60 * 1000;
  if (!Number.isSafeInteger(nowMs) ||
      !Number.isSafeInteger(draft.expiresAtMs) ||
      draft.expiresAtMs <= nowMs ||
      draft.expiresAtMs - nowMs > MAX_TTL_MS ||
      draft.allowRedelegation) {
    return deny("INVALID_EXPIRY_OR_REDELEGATION");
  }
  if (draft.pairs.length === 0 || draft.pairs.length > 20) {
    return deny("INVALID_SCOPE_SIZE");
  }

  const seen = new Set<string>();
  for (const pair of draft.pairs) {
    const key = pair.resourceId + "|" + pair.action;
    if (!pair.resourceId || seen.has(key)) {
      return deny("DUPLICATE_OR_EMPTY_RESOURCE");
    }
    seen.add(key);

    if (NON_DELEGABLE.has(pair.action)) {
      return deny("ACTION_NON_DELEGABLE");
    }
    if (!hasDelegableBinding(issuerAuthority, pair, draft.expiresAtMs)) {
      return deny("SCOPE_EXCEEDS_ISSUER_AUTHORITY");
    }
  }
  return { effect: "Permit", ruleId: "issue-attenuated-grant.v1" };
}
~~~

### Vì sao `AuthorityBinding` là một cặp?

Nếu issuer có `read(D-101)` và `update(D-102)`, hàm `hasDelegableBinding` **không tạo ra** `update(D-101)` hay `read(D-102)`. Mỗi cặp grant phải khớp với một binding riêng được PIP/PDP tính và xác minh.

### Những giới hạn của code

1. `IssuerAuthority` là **kết quả đánh giá quyền từ nguồn tin cậy**, không phải JSON client. TypeScript type không xác minh nguồn dữ liệu.
2. `hasDelegableBinding` chỉ thể hiện policy đã quyết định `canDelegate`; adapter phải áp object owner/grant, role, classification, tenant và restrictions khi tạo binding.
3. Code không mở delegation với `document.delete`, `transferOwnership`, role management hay policy publish; danh sách này là **lựa chọn của ví dụ**.
4. Nếu yêu cầu cấp grant cần step-up, review, case hoặc hạn mức theo đồng tiền, phải bổ sung vào policy trước Permit.
5. Issuance phải kiểm transaction/khóa để ngăn quyền issuer hoặc resource thay đổi giữa việc đánh giá và ghi grant.
6. Việc một delegate chưa có role `editor` không làm grant read bị vô nghĩa; recipient cần **identity/membership và eligibility theo policy**, không nhất thiết có sẵn chính quyền được delegate.

## 13. TypeScript: quyết định **dùng** grant, không tin grant cũ

Tại thời điểm Lan dùng grant, server nạp grant từ database, kiểm quyền hiện tại của Minh và những điều kiện còn lại.

~~~ts
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved" | "archived";
  classification: "normal" | "restricted";
  version: number;
};

type UseContext = {
  nowMs: number;
  verifiedTenantId: string;
  explicitDeny: boolean | null;
  obligationsSatisfied: boolean;
  trustedGrantVersionCurrent: boolean;
};

function decideDelegatedAction(input: {
  actor: Actor;
  action: string;
  document: Document;
  grant: Grant | null;
  recipientMembership: Membership | null;
  issuerCurrentAuthority: IssuerAuthority | null;
  context: UseContext;
}): Decision {
  const {
    actor, action, document, grant, recipientMembership,
    issuerCurrentAuthority, context
  } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!actor.authenticated) return deny("UNAUTHENTICATED");
  if (!grant || !context.trustedGrantVersionCurrent ||
      grant.status !== "active" ||
      grant.parentGrantId !== null ||
      grant.allowRedelegation ||
      grant.recipientId !== actor.id ||
      grant.tenantId !== document.tenantId ||
      context.verifiedTenantId !== document.tenantId) {
    return deny("GRANT_OR_SCOPE_INVALID");
  }
  if (!recipientMembership ||
      recipientMembership.userId !== actor.id ||
      recipientMembership.tenantId !== document.tenantId ||
      recipientMembership.status !== "active") {
    return deny("RECIPIENT_NOT_ELIGIBLE");
  }
  if (!Number.isSafeInteger(context.nowMs) ||
      context.nowMs < grant.validFromMs ||
      context.nowMs >= grant.expiresAtMs) {
    return deny("GRANT_EXPIRED_OR_NOT_YET_VALID");
  }
  if (context.explicitDeny !== false ||
      !context.obligationsSatisfied) {
    return deny("DENY_OR_OBLIGATION_UNVERIFIED");
  }

  // Chỉ các action được policy cho phép ủy quyền mới có thể dùng.
  if (action !== "document.read" &&
      action !== "document.comment" &&
      action !== "document.update") {
    return deny("ACTION_NOT_DELEGABLE");
  }
  const pair: ScopedPair = { resourceId: document.id, action };
  if (!grant.pairs.some(p =>
        p.resourceId === pair.resourceId && p.action === pair.action)) {
    return deny("ACTION_OR_RESOURCE_OUTSIDE_GRANT");
  }
  if (!issuerCurrentAuthority ||
      !issuerCurrentAuthority.active ||
      !issuerCurrentAuthority.canIssueDelegation ||
      issuerCurrentAuthority.userId !== grant.issuerId ||
      issuerCurrentAuthority.tenantId !== document.tenantId ||
      !hasDelegableBinding(
        issuerCurrentAuthority, pair, context.nowMs + 1
      )) {
    return deny("ISSUER_NO_LONGER_HAS_DELEGABLE_AUTHORITY");
  }

  // Ví dụ này cấm delegation đối với document restricted.
  if (document.classification !== "normal") {
    return deny("RESTRICTED_DOCUMENT_NOT_DELEGABLE");
  }
  if (action === "document.update" &&
      document.status !== "draft") {
    return deny("UPDATE_REQUIRES_DRAFT");
  }

  return { effect: "Permit", ruleId: "use-current-delegation.v1" };
}
~~~

**Lưu ý:** `hasDelegableBinding(..., nowMs + 1)` kiểm binding chưa hết hạn tại thời điểm sử dụng; trong implementation thực tế nên có hàm `isAuthorityCurrentAt(t)` riêng để tránh tràn giá trị ở ranh giới số lớn và để biểu diễn rõ interval. Với action ghi, adapter phải kiểm lại quyền, grant, version và trạng thái ở **điểm commit** theo consistency đã định.

### Quyền của recipient và delegator khác nhau

Hàm này **không bắt buộc** role của Lan chứa `document.update`. Nếu policy cho delegation update, Lan có thể nhận quyền update cụ thể nhờ grant **khi Minh có quyền update và được phép delegate nó**, dù role Lan bình thường là viewer. Nhưng Lan vẫn phải là actor đã xác thực, đúng tenant và grant, và action không được vi phạm SoD hay điều kiện resource. Nếu sản phẩm cấm delegate update cho viewer, phải bổ sung một **recipient eligibility rule** độc lập.

### Một ngoại lệ quan trọng: quyền đặc biệt không ủy quyền

Minh có thể có quyền đọc tài liệu restricted qua **case kiểm toán chỉ dành cho mình**. Nếu case không cho delegation, PIP không được tạo `canDelegate=true` cho binding đó. Không nên dựa vào việc Minh hiện có quyền đọc mà bỏ qua tính **non-delegable** của chính quyền nguồn.

## 14. PEP tại API: grant phải được resolve ở server

~~~ts
async function readDocumentByDelegation(
  request: Request,
  documentId: string,
  grantId: string
) {
  // auth, db, pip, audit và response là API minh họa.
  const actor = await requireAuthenticatedActor(request);

  let document: Document | null;
  let grant: Grant | null;
  let recipientMembership: Membership | null;
  let issuerCurrentAuthority: IssuerAuthority | null;

  try {
    // Resolve resource và grant từ nguồn đáng tin.
    document = await db.findDocument(documentId);
    if (!document) return notFound();
    grant = await db.findGrantById(grantId);
    if (!grant) return notFound();

    recipientMembership = await pip.loadMembership({
      userId: actor.id,
      tenantId: document.tenantId
    });
    issuerCurrentAuthority = await pip.loadCurrentIssuerAuthority({
      issuerId: grant.issuerId,
      tenantId: document.tenantId,
      documentId: document.id,
      actions: ["document.read"]
    });
  } catch {
    return serviceUnavailable();
  }

  const decision = decideDelegatedAction({
    actor: { id: actor.id, authenticated: true },
    action: "document.read",
    document,
    grant,
    recipientMembership,
    issuerCurrentAuthority,
    context: {
      nowMs: Date.now(),
      verifiedTenantId: document.tenantId,
      explicitDeny: await pip.loadApplicableDeny({
        actorId: actor.id,
        issuerId: grant.issuerId,
        grantId,
        documentId
      }),
      obligationsSatisfied: await audit.prepareMandatoryReadAudit({
        actorId: actor.id,
        issuerId: grant.issuerId,
        tenantId: document.tenantId,
        documentId,
        grantId
      }),
      trustedGrantVersionCurrent: await db.isGrantVersionCurrent(grant)
    }
  });

  if (decision.effect !== "Permit") {
    return notFoundOrForbidden();
  }

  // Không serialize full database entity hoặc secret field.
  return ok(await buildAuthorizedDocumentView({
    actorId: actor.id,
    document,
    grant,
    action: "document.read"
  }));
}
~~~

Đây là **pseudocode**. Trong implementation thật:

- Lỗi PIP/PDP/audit trong đoạn nạp context cũng phải được bắt và xử lý **không trả dữ liệu**; `isGrantVersionCurrent` không được tin cache stale.
- `prepareMandatoryReadAudit` phải thực sự thỏa nghĩa vụ được policy yêu cầu; chỉ trả `true` dựa trên “sink đang chạy” là chưa đủ nếu audit cần bền vững.
- Kiểm **field-level** sau Permit; grant đọc document không tự cho đọc salary, secret hay bankAccount.
- Với resource/role/grant bị đổi giữa lúc kiểm và trả dữ liệu, cần mức snapshot/freshness theo rủi ro.
- Để tránh lộ sự tồn tại của tài nguyên tenant khác, API có thể dùng scoped lookup và thống nhất phản hồi `404`.

Không dùng grant token làm nguồn cho `actorId`, `tenantId` hoặc `issuerAuthority`. Giá trị grant ID chỉ là đầu mối truy vấn; chính sách quyết định quyền.

## 15. SQL: lưu grant và scope theo từng cặp

Lược đồ PostgreSQL minh họa:

~~~sql
CREATE TABLE tenant_memberships (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active','suspended')),
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE documents (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('draft','approved','archived')),
    classification TEXT NOT NULL CHECK (
      classification IN ('normal','restricted')
    ),
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE delegation_grants (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    issuer_id TEXT NOT NULL,
    recipient_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active','revoked')),
    valid_from TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    allow_redelegation BOOLEAN NOT NULL DEFAULT FALSE,
    parent_grant_id TEXT,
    version BIGINT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    revoked_at TIMESTAMPTZ,
    revoked_by TEXT,
    PRIMARY KEY (tenant_id, id),
    CHECK (issuer_id <> recipient_id),
    CHECK (valid_from < expires_at),
    CHECK (allow_redelegation = FALSE),
    CHECK (parent_grant_id IS NULL),
    FOREIGN KEY (tenant_id, issuer_id)
      REFERENCES tenant_memberships(tenant_id, user_id),
    FOREIGN KEY (tenant_id, recipient_id)
      REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE TABLE delegation_scope_pairs (
    tenant_id TEXT NOT NULL,
    grant_id TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    action_name TEXT NOT NULL CHECK (
      action_name IN ('document.read','document.comment','document.update')
    ),
    PRIMARY KEY (tenant_id, grant_id, resource_id, action_name),
    FOREIGN KEY (tenant_id, grant_id)
      REFERENCES delegation_grants(tenant_id, id),
    FOREIGN KEY (tenant_id, resource_id)
      REFERENCES documents(tenant_id, id)
);
~~~

**Lược đồ này chỉ cho grant một cấp**, không hỗ trợ re-delegation (có `CHECK parent_grant_id IS NULL`). Nếu hệ thống cần delegation chain, phải thiết kế thêm foreign key tới parent grant và validation chống loop/độ sâu/phạm vi; không xóa constraint rồi mặc nhiên coi an toàn.

### Những điều database tự bảo vệ được

- Grant và scope cùng tenant theo **composite foreign key**.
- Grant issuer/recipient có bản ghi membership ở tenant đó.
- Không self-issue trong mô hình này.
- Action scope được giới hạn trong allowlist.
- TTL có khoảng thời gian hợp lệ.

### Những điều schema chưa bảo đảm

- Membership thực sự đang **active** tại thời điểm issue và use.
- Issuer có **permission và canDelegate** cho từng cặp `(resource, action)`.
- Recipient có đủ eligibility, purpose, case hoặc SoD.
- Thời hạn grant không vượt hạn mức policy và quyền nguồn.
- Resource đang normal/draft và còn ở scope phù hợp.
- Grant không bị tạo đồng thời với revoke quyền issuer.
- Audit đầy đủ, field projection, obligations và chính sách consistency.

Những điều đó phải được enforce bởi PEP/PDP/PIP, transaction và hệ quản trị quyền.

## 16. SQL: truy vấn grant đang hoạt động

Ví dụ query chỉ dùng để kiểm **scope, tenant, actor, TTL và membership**, chưa phải quyết định cuối:

~~~sql
SELECT 1
FROM delegation_grants AS g
JOIN delegation_scope_pairs AS s
  ON s.tenant_id = g.tenant_id
 AND s.grant_id = g.id
JOIN documents AS d
  ON d.tenant_id = s.tenant_id
 AND d.id = s.resource_id
JOIN tenant_memberships AS recipient_m
  ON recipient_m.tenant_id = g.tenant_id
 AND recipient_m.user_id = g.recipient_id
JOIN tenant_memberships AS issuer_m
  ON issuer_m.tenant_id = g.tenant_id
 AND issuer_m.user_id = g.issuer_id
WHERE g.tenant_id = :verified_tenant_id
  AND g.id = :grant_id
  AND g.recipient_id = :authenticated_actor_id
  AND d.id = :verified_document_id
  AND s.action_name = :canonical_action
  AND g.status = 'active'
  AND g.allow_redelegation = FALSE
  AND g.parent_grant_id IS NULL
  AND g.valid_from <= CURRENT_TIMESTAMP
  AND g.expires_at > CURRENT_TIMESTAMP
  AND recipient_m.status = 'active'
  AND issuer_m.status = 'active'
LIMIT 1;
~~~

Kết quả có row **không chứng minh issuer còn quyền `canDelegate`** đối với document. Phải có đánh giá quyền hiện tại và kiểm context/deny; không dùng query này một mình để cho phép update.

### Không tìm grant theo recipient mà bỏ resource

~~~sql
-- SAI: chỉ biết actor có một grant nào đó.
SELECT 1
FROM delegation_grants
WHERE recipient_id = :actor_id
  AND status = 'active';
~~~

Row tồn tại không nói được **action nào** hay **resource nào** được cấp. Kẻ tấn công có thể thay ID tài liệu trong path. Đây là một dạng BOLA/IDOR khi enforcement bỏ qua cặp grant–resource.

## 17. Transaction, revoke và TOCTOU

Một quyết định Permit tại thời điểm T1 có thể không còn đúng tại T2:

~~~text
T1: Minh còn quyền delegate update D-101; Lan có G-7.
T2: Admin revoke role editor của Minh hoặc Minh revoke G-7.
T3: Request update của Lan đã qua PDP tại T1 và tiếp tục ghi.

Nếu không kiểm đúng lúc commit, Lan có thể sửa trái quyền.
~~~

### Conditional update: ràng buộc grant và resource

Ví dụ action `document.update` do delegate thực thi:

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :verified_document_id
  AND d.classification = 'normal'
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM delegation_grants AS g
    JOIN delegation_scope_pairs AS s
      ON s.tenant_id = g.tenant_id
     AND s.grant_id = g.id
    JOIN tenant_memberships AS recipient_m
      ON recipient_m.tenant_id = g.tenant_id
     AND recipient_m.user_id = g.recipient_id
    JOIN tenant_memberships AS issuer_m
      ON issuer_m.tenant_id = g.tenant_id
     AND issuer_m.user_id = g.issuer_id
    WHERE g.tenant_id = d.tenant_id
      AND g.id = :verified_grant_id
      AND g.recipient_id = :authenticated_actor_id
      AND s.resource_id = d.id
      AND s.action_name = 'document.update'
      AND g.status = 'active'
      AND g.version = :expected_grant_version
      AND g.valid_from <= CURRENT_TIMESTAMP
      AND g.expires_at > CURRENT_TIMESTAMP
      AND recipient_m.status = 'active'
      AND issuer_m.status = 'active'
  )
RETURNING d.id, d.version;
~~~

**Cảnh báo:** Ví dụ này cố ý chỉ trình bày **rào chắn ở điểm ghi**, chưa đủ để production:

- Giá trị `:validated_title` phải qua schema validation và field allowlist. Không dùng permission `document.update` để sửa `ownerId`, `tenantId`, trạng thái duyệt hay các field nhạy cảm trái quyền. Phê duyệt phải dùng action `document.approve` riêng với SoD nếu nghiệp vụ yêu cầu.
- Query chưa kiểm **issuer-current-delegable authority**, deny, step-up, case, field-level và obligations. Chúng phải được xét và ràng buộc qua transaction/snapshot hoặc cơ chế consistency được xác định.
- `EXISTS` và version không tự ngăn mọi race với một transaction khác đang revoke role hoặc grant; isolation/lock/version cần phù hợp với mục tiêu thu hồi.
- Nếu UPDATE trả **0 row**, không được trả kết quả thành công hoặc phát event “approved”.

### Thu hồi grant qua một action riêng

~~~sql
UPDATE delegation_grants
SET status = 'revoked',
    revoked_at = CURRENT_TIMESTAMP,
    revoked_by = :authenticated_revoker_id,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :grant_id
  AND status = 'active'
RETURNING id, version;
~~~

**SQL này không kiểm ai có quyền revoke**. Chỉ gọi sau khi PEP/PDP xác minh actor là issuer hoặc principal có `delegation.revoke` theo policy, đúng tenant/scope, và transaction bảo đảm không có đường vòng. Hành vi revoke nên **idempotent theo hợp đồng**, audit riêng và invalidate cache/derived credentials.

### Grant sử dụng một lần hoặc có hạn mức

Nếu một grant cho phép một lần duyệt, kiểm `uses < maxUses` rồi UPDATE riêng có thể gây race khi hai request đồng thời. Dùng **conditional update atomic** để tăng bộ đếm và consume grant trong cùng transaction trước khi thực thi (hoặc cơ chế tương đương), kết hợp idempotency cho retry. Một số action SoD nhạy cảm nên **không ủy quyền**, ngay cả khi có counter.

## 18. Chuỗi ủy quyền tiếp: không tăng quyền qua từng bước

Một chuỗi:

~~~text
Minh (owner, có read + quyền delegate read)
   |
   | Grant G-1: Lan read D-101, TTL 8h
   v
Lan
   |
   | Grant G-2: Hoa read D-101, TTL 2h
   v
Hoa
~~~

Nếu `G-1.allowRedelegation=false`, **G-2 phải Deny**. Nếu policy cho re-delegation có kiểm soát, phải đảm bảo:

1. Grant cha cho phép delegate tiếp action đó.
2. Lan có permission `delegation.redelegate` hoặc quyền tương đương.
3. Scope `G-2` là **tập con** `G-1` về resource, action, field, tenant, purpose và context.
4. `G-2.expiresAt` **không sau** `G-1.expiresAt`.
5. Depth không vượt tối đa, graph grant không có chu trình.
6. Revoking `G-1` làm toàn bộ descendants `G-2...` mất hiệu lực theo policy.
7. Audit giữ **cả chain issuer** và actor thực, không chỉ grant cuối.

### Thuộc tính tập con của chain

~~~text
Gốc:       { read D-101, read D-102 }, TTL 48h
Grant G-1: { read D-101 }, TTL 8h
Grant G-2: { read D-101 }, TTL 2h         -> Có thể hợp lệ.
Grant G-3: { update D-101 }, TTL 2h       -> Vượt action.
Grant G-4: { read D-101 }, TTL 24h        -> Vượt thời hạn G-1.
Grant G-5: { read D-201 }, TTL 1h         -> Vượt resource.
~~~

**Không có ngoại lệ cho việc cấp tiếp chỉ vì delegate có role admin ở tenant khác.** Mỗi bước phải giữ tenant, action, resource và tất cả hạn chế của grant cha; nếu policy source không cho re-delegation thì dừng.

### Không thể tăng quyền bằng cách ghép nhiều grant tùy ý

Lan có hai grant:

~~~text
G-1: read D-101
G-2: comment D-102
~~~

Không được kết hợp thành **read + comment trên cả D-101 và D-102**. Mọi execution phải dùng ít nhất một chuỗi grant hợp lệ chứng minh **đúng cặp action–resource** (hoặc một policy kết hợp grant được định nghĩa rõ). Đừng làm authorization bằng kiểu `hasReadGrant || hasCommentGrant` rồi suy từ đó ra quyền update.

## 19. Thu hồi quyền nguồn, hết hạn và tính nhất quán

Một grant có thể mất hiệu lực vì:

- Issuer revoke trực tiếp.
- Recipient mất membership hoặc bị suspended.
- Issuer bị thu hồi role, owner, project membership hoặc `canDelegate`.
- Resource chuyển owner, tenant, parent hoặc classification.
- Grant cha bị revoke/hết hạn.
- Policy version mới cấm delegation loại action đó.
- Purpose/case/approval bị đóng hoặc step-up đã hết hạn.
- Một deny bắt buộc được thêm vào resource.

### Continuous authorization và snapshot authorization

Hai mô hình phổ biến:

| Mô hình | Ý nghĩa | Điều cần xử lý |
| --- | --- | --- |
| **Continuous/current authority** | Quyền grant còn dùng được khi issuer vẫn có quyền tương ứng và được delegate | Cần tra PIP/freshness hoặc version ở use/commit |
| **Snapshot/capability với TTL** | Quyền có thể sống tới expiry theo chính sách, kể cả quyền issuer sau đó đổi | Rủi ro revoke chậm, TTL ngắn, revocation list và ràng buộc rõ |

Ví dụ chính trong bài dùng **continuous authority** cho data/action có rủi ro. Nếu chọn snapshot, không được khẳng định “đã revoke role issuer nên mọi grant tự mất hiệu lực ngay” khi không có cơ chế thật sự enforce điều đó.

### Cache và token

Cache decision cần xét:

~~~text
delegate actor
issuer + current authority version
grant ID/version/status/parent chain
resource + tenant + action/field
context + policy version
TTL/revocation state
~~~

Nếu signed token mang grant không thể kiểm tra server mỗi lần, việc revoke có thể không có hiệu lực ngay. Cần **short-lived tokens**, online introspection, key rotation/revocation hoặc cơ chế khác theo threat model. **Chữ ký hợp lệ không phải bằng chứng quyền còn hợp lệ**.

## 20. Delegation ở service, job nền và export

### Confused deputy

~~~text
1. Lan chỉ có grant read D-101.
2. Lan gọi export service, truyền tenant=T-A và filter=all.
3. Worker chạy bằng service account có quyền SELECT mọi documents.
4. Worker xuất D-101, D-102, D-103 và cả tài liệu T-B.
=> Quyền kỹ thuật của worker đã bị dùng thay quyền grant của Lan.
~~~

Một job cần giữ:

- Actor thực, issuer/grant provenance, action và tenant đã xác minh.
- **Tập resource và field cụ thể** được phép, không phải chỉ một boolean `hasDelegation`.
- Policy freshness/re-evaluation khi worker thực thi và khi tải file.
- Scope và expiry của grant; không cho job tồn tại vô hạn sau revoke.
- Audit create job, run, download và failures riêng.

**Có `document.read` không tự có `report.export`.** Nếu muốn delegate export, phải đưa action export vào catalog/policy có thể ủy quyền và xét hạn mức dữ liệu, field, TTL và nghĩa vụ; không dùng read grant để xuất cả tenant.

### Service-to-service

Service A được xác thực bằng mTLS để gọi Service B chưa có nghĩa mọi request từ A được quyền thao tác theo mọi grant. B phải nhận một **request context có integrity được kiểm tra**, gắn actor/tenant/action/resource và delegation, rồi enforce trong trusted service boundary. Không tin một header `X-Delegated-User` không xác thực.

### Async approval

Một approval delegation được chấp nhận lúc grant còn hiệu lực nhưng worker thực hiện sau khi grant hết hạn. Hãy quyết định **khi nào quyền được chốt, khi nào cần tái đánh giá** và xử lý idempotency/transaction. Với action tài chính nhạy cảm, không nên coi quyền grant lúc enqueue là Permit vĩnh viễn lúc commit.

## 21. Audit và quyền riêng tư trong delegation

Audit nên trả lời ba câu:

1. **Ai đã cấp quyền gì cho ai, dựa trên authority nào?**
2. **Ai thực sự dùng grant để thực hiện action nào, trên object nào?**
3. **Grant/authority đang còn hiệu lực hay đã bị revoke; side effect đã commit chưa?**

### Sự kiện cấp grant

~~~json
{
  "event": "delegation.grant_issued",
  "grantId": "G-7",
  "actorId": "user-minh",
  "issuerId": "user-minh",
  "recipientId": "user-lan",
  "tenantId": "T-A",
  "scope": [
    { "resourceId": "D-101", "action": "document.read" }
  ],
  "policyId": "issue-attenuated-grant.v1",
  "effect": "Permit",
  "executionOutcome": "Succeeded",
  "expiresAt": "2026-11-28T16:00:00Z"
}
~~~

### Sự kiện dùng grant

~~~json
{
  "event": "delegation.grant_used",
  "requestId": "req-701",
  "actorId": "user-lan",
  "issuerId": "user-minh",
  "recipientId": "user-lan",
  "grantId": "G-7",
  "tenantId": "T-A",
  "action": "document.read",
  "resourceId": "D-101",
  "policyId": "use-current-delegation.v1",
  "effect": "Deny",
  "reasonCode": "ISSUER_NO_LONGER_HAS_DELEGABLE_AUTHORITY",
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

**Không ghi token, plaintext bí mật hay toàn bộ nội dung document vào audit**. Nếu grant chứa dữ liệu nhạy cảm về mục đích/case, chỉ giữ metadata cần thiết và giới hạn quyền xem log. Phân biệt **decision Permit** với **execution Succeeded/Conflict**; Permit trước commit không tự chứng minh side effect xảy ra.

### Các tín hiệu giám sát

- Số attempt tạo grant vượt action/resource/tenant/TTL.
- Số grant bị từ chối vì issuer mất quyền hoặc recipient không còn hợp lệ.
- Grant không có issuer/provenance hoặc status bất thường.
- Attempt re-delegation khi chain cấm hoặc vượt depth.
- Lỗi PIP/PDP/Grant Store và số quyết định stale.
- Khối lượng resource được đọc/export qua delegation so với scope.
- **Số side effect được thực thi khi không có Permit cuối cùng đáng tin phải bằng 0.**

## 22. Các lỗi bảo mật thường gặp

| Sai lầm | Rủi ro | Cách bảo vệ |
| --- | --- | --- |
| Có quyền đọc nghĩa là được delegate đọc | Chia sẻ ngoài ý muốn | Permission `canDelegate` riêng |
| Có `delegation.create` nghĩa là cấp mọi action | Privilege escalation | Kiểm từng cặp action–resource |
| Lấy union actions của nhiều resource | Tạo quyền ngoài tập gốc | Verify từng pair |
| Lấy role issuer từ body | Giả mạo đặc quyền | PIP/DB đã xác minh |
| Chỉ so recipient ID trong token tùy ý | Grant bị đánh cắp hoặc giả | Actor authentication + binding |
| Cho action `delete/transfer/roleGrant` qua grant read | Function-level bypass | Allowlist non-delegable |
| Không kiểm tenant của resource | Truy cập khách hàng khác | Tenant từ resource truth |
| Không kiểm TTL/expiry nguồn | Quyền lâu hơn người cấp | Bound expiry |
| Không recheck issuer khi use | Dùng quyền sau revoke | Current authority theo policy |
| Dùng grant đã bị revoke từ cache | Stale Permit | Version/introspection/invalidation |
| Cho Lan ủy quyền tiếp mặc định | Chuỗi mở rộng ngoài ý muốn | Default non-redelegation |
| Chỉ kiểm grant đầu tiên trong batch | Cập nhật resource ngoài scope | Policy từng item |
| Dùng read grant để export | Rò lượng lớn dữ liệu | Export permission riêng |
| Chỉ test response HTTP | DB/event/file vẫn thay đổi | Test side effects |
| Grant thay owner thực | Phá ownership và SoD | Grant tách khỏi ownership transfer |
| Service credential làm quyền thay user | Confused deputy | Propagate authenticated scope |

## 23. Ma trận quyết định kiểm thử

**Dữ liệu mẫu:**

- Minh: editor active `T-A`, có `read(D-101)` và `comment(D-101)`; policy chỉ cho delegate `read(D-101)`.
- Lan: member active `T-A`, không có quyền update trực tiếp trên `D-101`.
- Hoa: member active `T-B`, không có membership ở `T-A`.
- `D-101`: tenant `T-A`, classification normal.
- `D-102`: tenant `T-A`, nhưng Minh không có quyền đọc.
- `D-201`: tenant `T-B`.
- Grant `G-7`: Minh → Lan, chỉ `read(D-101)`, active, còn TTL, không cho redelegate.

| Request | Kỳ vọng | Lý do |
| --- | --- | --- |
| Minh tạo G-7 read D-101, TTL 8 giờ | **Có thể Permit** | Đúng delegable pair, tenant, TTL |
| Minh tạo grant update D-101 | **Deny** | Không có quyền update có thể ủy quyền |
| Minh delegate comment D-101 | **Deny** trong policy mẫu | Có quyền comment nhưng policy cấm delegate |
| Minh delegate read D-102 | **Deny** | Không sở hữu quyền nguồn |
| Minh delegate read D-201 | **Deny** | Khác tenant/resource |
| Minh delegate read D-101 trong 30 ngày | **Deny** | TTL vượt hạn mức |
| Minh delegate cho user không đủ membership | **Deny** | Recipient không eligible |
| Lan dùng G-7 read D-101 | **Permit** nếu issuer/current context vẫn hợp lệ | Action/resource nằm trong grant |
| Lan dùng G-7 update D-101 | **Deny** | Action không nằm trong grant |
| Lan dùng G-7 read D-102 | **Deny** | Resource ngoài scope |
| Hoa dùng ID G-7 | **Deny** | Grant không gắn Hoa |
| Minh revoke G-7, Lan vẫn dùng | **Deny** | Status/version bị thu hồi |
| Minh bị suspended, Lan dùng G-7 | **Deny** theo continuous authority | Issuer mất quyền |
| D-101 đổi classification thành restricted | **Deny** theo policy ví dụ | Grant không bypass classification |
| Lan tạo G-8 dựa trên G-7 cho Hoa | **Deny** | Re-delegation bị cấm |
| Grant read D-101 nhưng trả bankAccount | **Deny field** | Field-level vẫn enforce |
| PDP hoặc PIP timeout | **Không thực thi** | Fail closed |
| Minh có update(D-102) và read(D-101) nhưng yêu cầu cả hai actions cho cả hai resource | **Deny** | Tích resource×action tạo cặp không hợp lệ |
| Role issuer bị revoke giữa PDP và UPDATE | **Không commit trái quyền** | Chống TOCTOU |

### Unit test TypeScript với `node:test`

Giả định import các kiểu, `decideIssueGrant` và `decideDelegatedAction` ở mục 12–13:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const now = 100_000;
const issuer: Actor = { id: "minh", authenticated: true };
const lan: Actor = { id: "lan", authenticated: true };
const recipient: Membership = {
  userId: "lan", tenantId: "T-A", status: "active"
};
const authority: IssuerAuthority = {
  userId: "minh",
  tenantId: "T-A",
  active: true,
  canIssueDelegation: true,
  bindings: [
    { resourceId: "D-101", action: "document.read",
      canDelegate: true, expiresAtMs: now + 100_000 },
    { resourceId: "D-101", action: "document.comment",
      canDelegate: false, expiresAtMs: now + 100_000 }
  ]
};
const draft: GrantDraft = {
  tenantId: "T-A", issuerId: "minh", recipientId: "lan",
  pairs: [{ resourceId: "D-101", action: "document.read" }],
  expiresAtMs: now + 50_000, allowRedelegation: false
};
const grant: Grant = {
  ...draft, id: "G-7", status: "active",
  validFromMs: now - 1000, parentGrantId: null, version: 1
};
const document: Document = {
  id: "D-101", tenantId: "T-A", ownerId: "minh",
  status: "draft", classification: "normal", version: 1
};
const context: UseContext = {
  nowMs: now,
  verifiedTenantId: "T-A",
  explicitDeny: false,
  obligationsSatisfied: true,
  trustedGrantVersionCurrent: true
};

function issue(overrides: Partial<{
  draft: GrantDraft;
  issuerAuthority: IssuerAuthority | null;
  recipientMembership: Membership | null;
}>= {}) {
  return decideIssueGrant({
    actor: issuer,
    draft: overrides.draft ?? draft,
    issuerAuthority: overrides.issuerAuthority === undefined
      ? authority : overrides.issuerAuthority,
    recipientMembership: overrides.recipientMembership === undefined
      ? recipient : overrides.recipientMembership,
    nowMs: now
  }).effect;
}

function use(overrides: Partial<{
  actor: Actor;
  action: string;
  grant: Grant;
  document: Document;
  issuerCurrentAuthority: IssuerAuthority | null;
  recipientMembership: Membership | null;
  context: UseContext;
}> = {}) {
  return decideDelegatedAction({
    actor: overrides.actor ?? lan,
    action: overrides.action ?? "document.read",
    grant: overrides.grant ?? grant,
    document: overrides.document ?? document,
    issuerCurrentAuthority:
      overrides.issuerCurrentAuthority === undefined
        ? authority : overrides.issuerCurrentAuthority,
    recipientMembership: overrides.recipientMembership === undefined
      ? recipient : overrides.recipientMembership,
    context: overrides.context ?? context
  }).effect;
}

test("cấp quyền read đúng pair và TTL được Permit", () => {
  assert.equal(issue(), "Permit");
});

test("không cấp action issuer không có hoặc không được delegate", () => {
  assert.equal(issue({
    draft: { ...draft, pairs: [
      { resourceId: "D-101", action: "document.update" }
    ] }
  }), "Deny");
  assert.equal(issue({
    draft: { ...draft, pairs: [
      { resourceId: "D-101", action: "document.comment" }
    ] }
  }), "Deny");
});

test("không ghép cặp action/resource ngoài quyền nguồn", () => {
  assert.equal(issue({
    draft: { ...draft, pairs: [
      { resourceId: "D-101", action: "document.read" },
      { resourceId: "D-102", action: "document.read" }
    ] }
  }), "Deny");
});

test("role grant và policy publish là non-delegable", () => {
  assert.equal(issue({
    draft: { ...draft, pairs: [
      { resourceId: "D-101", action: "membership.grantRole" }
    ] }
  }), "Deny");
});

test("recipient sai tenant, TTL quá dài và redelegation Deny", () => {
  assert.equal(issue({
    recipientMembership: { ...recipient, tenantId: "T-B" }
  }), "Deny");
  assert.equal(issue({
    draft: { ...draft, expiresAtMs: now + 60 * 60 * 1000 * 72 }
  }), "Deny");
  assert.equal(issue({
    draft: { ...draft, allowRedelegation: true }
  }), "Deny");
});

test("Lan chỉ dùng được read D-101 trong scope", () => {
  assert.equal(use(), "Permit");
  assert.equal(use({ action: "document.update" }), "Deny");
  assert.equal(use({
    document: { ...document, id: "D-102" }
  }), "Deny");
});

test("người khác không được dùng grant của Lan", () => {
  assert.equal(use({
    actor: { id: "hoa", authenticated: true }
  }), "Deny");
});

test("grant bị thu hồi/hết hạn hoặc issuer mất quyền", () => {
  assert.equal(use({
    grant: { ...grant, status: "revoked" }
  }), "Deny");
  assert.equal(use({
    context: { ...context, nowMs: grant.expiresAtMs }
  }), "Deny");
  assert.equal(use({
    issuerCurrentAuthority: { ...authority, active: false }
  }), "Deny");
});

test("tenant khác, restricted, deny hoặc obligations lỗi", () => {
  assert.equal(use({
    document: { ...document, tenantId: "T-B" }
  }), "Deny");
  assert.equal(use({
    document: { ...document, classification: "restricted" }
  }), "Deny");
  assert.equal(use({
    context: { ...context, explicitDeny: true }
  }), "Deny");
  assert.equal(use({
    context: { ...context, obligationsSatisfied: false }
  }), "Deny");
});

test("delegation chain không được phép", () => {
  assert.equal(use({
    grant: { ...grant, parentGrantId: "G-parent" }
  }), "Deny");
});
~~~

**Giới hạn của unit test:** hàm nhận dữ liệu đã được xem là đáng tin. Test này không chứng minh repository thật nạp đúng grant, issuer authority, revocation status hoặc transaction chống race. Cần integration test gọi API thật và kiểm database/side effect.

## 24. Integration test và fault injection

| Tình huống | Điều cần xác minh |
| --- | --- |
| Attacker sửa issuerId/recipientId trong body | Server không tin actor khai, không tạo grant |
| IDOR: dùng grant cho document ID khác | Không trả dữ liệu hoặc update |
| Cross-tenant resource và recipient | Không có row grant/resource trái tenant |
| Tích actions × resources | Từng cặp vượt scope đều bị từ chối |
| Grant còn hạn nhưng issuer bị suspended | Không có Permit theo continuous authority |
| Issuer mất owner/project access | Delegate không dùng grant cũ vượt quyền |
| Recipient bị suspended | Không sử dụng grant |
| Grant revoke đồng thời với request update | Không commit trái quyền theo consistency đã chọn |
| Grant expires sau khi job được enqueue | Worker không sử dụng grant stale |
| Sửa policy từ delegable sang non-delegable | Có quy tắc invalidation/re-evaluation |
| Token hợp lệ nhưng grant DB bị revoke | Introspection/version hoặc cơ chế đã định chặn |
| Delegate thử re-delegate không có quyền | Không xuất hiện grant con hợp lệ |
| Đổi classification thành restricted | Không tiết lộ resource nhạy cảm |
| Request read thành export/bulk | Không dùng read grant cho action khác |
| PDP/PIP timeout, response thiếu scope | Không thực thi khi thiếu Permit |
| Signed URL được phát sau revoke | Không phát URL mới; URL cũ theo policy TTL/revoke đã thiết kế |
| Service account chạy job vượt scope | Không trả file/row/field ngoài tập được phép |
| Audit obligation bắt buộc thất bại | Không thực thi nếu obligation chưa đáp ứng |

### Test race bằng barrier

~~~text
1. Minh cấp G-7 cho Lan đọc D-101.
2. R1 của Lan kiểm grant và current authority -> Permit.
3. Dừng R1 trước commit/đọc có bảo vệ tính nhất quán.
4. R2 revoke G-7 hoặc role của Minh, commit.
5. Tiếp tục R1.
6. Xác minh hành vi theo policy freshness/transaction:
   - Nếu yêu cầu quyền còn hiệu lực tại commit, R1 không commit.
   - Nếu snapshot read được thiết kế hợp lệ, log ghi đúng snapshot.
7. Kiểm database, queue, audit và response.
~~~

**Không chỉ kiểm HTTP 403.** Nếu handler ghi database, phát event hoặc tạo file rồi mới trả lỗi, authorization đã thất bại. Test cần xác minh **số side effect trái quyền bằng 0**.

## 25. Bài tập tình huống: trưởng nhóm ủy quyền khi đi công tác

Ứng dụng quản lý tài liệu của tenant `T-A` có:

~~~text
Minh:
  editor active ở T-A
  owner D-101 và D-102
  có read(D-101), update(D-101), read(D-102)
  policy chỉ cho delegate read(D-101), read(D-102)

Lan:
  member active tại T-A
  cần xem D-101 để viết báo cáo trong 2 ngày

Hoa:
  chỉ có membership T-B

D-101:
  normal, draft, tenant T-A

D-102:
  restricted, tenant T-A
~~~

Minh đề nghị một grant cho Lan chứa `read(D-101)`, `update(D-101)` và `read(D-102)` trong 72 giờ, đồng thời đánh dấu `allowRedelegation=true`.

### Câu hỏi

1. Grant đề nghị có hợp lệ toàn bộ không? Hãy phân tích từng cặp action–resource.
2. Vì sao Minh có `update(D-101)` nhưng không được phép delegate update nếu policy chỉ cho read?
3. Có thể cấp `read(D-102)` không nếu restricted action bị policy non-delegable?
4. Có thể cấp TTL 72 giờ nếu policy tối đa 48 giờ không?
5. Nếu chỉ cấp `read(D-101)` cho Lan trong 8 giờ, những trường nào grant cần lưu?
6. Hoa ở `T-B` có thể dùng ID grant của Lan để đọc `D-101` không?
7. Minh mất ownership `D-101` sau 3 giờ. Grant của Lan còn hiệu lực không theo continuous authority?
8. Lan có thể cấp tiếp quyền read cho Phúc nếu `allowRedelegation=false` không?
9. Nếu Lan dùng grant read để gọi `POST /reports/export`, có được Permit không?
10. Khi grant bị revoke đúng lúc một request update đang chờ transaction, cần kiểm điều gì?

### Gợi ý đáp án

1. **Không**: `read(D-101)` có thể cấp; `update(D-101)` vượt policy delegable; `read(D-102)` phải xét restricted policy; TTL và redelegation cũng vi phạm.
2. **Quyền thực hiện** và **quyền cấp cho người khác** là hai quyền khác nhau.
3. **Không** theo policy cấm delegation tài liệu restricted, dù Minh là owner.
4. **Không**: grant phải có TTL không vượt hạn mức cho phép; server không tin expiry tùy ý.
5. Cần issuer, recipient, tenant, cặp action–resource, validFrom/expiry, status, non-redelegation, policy version, provenance và audit.
6. **Không**: recipient binding và tenant không khớp.
7. **Không** theo mô hình continuous authority trong bài, nếu Minh mất binding delegable hiện tại.
8. **Không**: chain chỉ hợp lệ khi grant cha cho phép, và grant con không rộng hơn grant cha.
9. **Không**: export là action riêng, có hạn mức và field-level policy.
10. Phải bảo vệ grant status/version, recipient/issuer current authority, resource/tenant/action, role/permission, trạng thái và policy tại điểm commit; nếu không còn Permit thì không có side effect.

### Bài thực hành mở rộng

Thiết kế một policy `expense.approve.delegate` có yêu cầu:

- Người cấp có quyền approve và có quyền **delegate approval** một cách tường minh.
- Delegate không được tự duyệt expense do chính họ tạo hoặc có xung đột SoD.
- Grant chỉ cho expense trong một team, giới hạn mức tiền, loại tiền, TTL và một lần sử dụng.
- Không re-delegate; không dùng grant ở tenant khác.
- Nếu nguồn quyền approve của issuer bị thu hồi, grant không thể dùng.
- Ghi audit actor, issuer, expense, hạn mức, grant, decision và execution.

Hãy thiết kế cả **negative tests**: khác tenant, self-approval, vượt hạn mức, sai tiền tệ, grant hết hạn, reuse, issuer bị revoke, client giả role, job chạy muộn và hai request dùng grant đồng thời. Nếu doanh nghiệp cấm delegate approval về bản chất, đáp án đúng là **không cấp loại grant này** và thiết kế luồng replacement approver độc lập.

## 26. Checklist: Không ủy quyền vượt quyền

- [ ] Phân biệt permission **được thực hiện** và permission **được ủy quyền**.
- [ ] Grant issue có action riêng, chỉ có explicit allow mới được tạo.
- [ ] Authority issuer được xác minh theo **tenant, resource, action, context** từ PIP/PDP đáng tin.
- [ ] Với nhiều resource/action, kiểm từng **cặp**, không vô tình tạo quyền bằng tích Descartes.
- [ ] Các action non-delegable (role grant, policy publish, ownership transfer, break-glass...) có rule rõ.
- [ ] Recipient identity/membership/eligibility và tenant được xác minh; grant không thành bearer token ngoài ý muốn.
- [ ] Không cho tự cấp quyền vượt role, grantable scope hoặc self-escalation.
- [ ] Tenant thật của object từ resource repository, không từ body/header.
- [ ] TTL grant không vượt policy và hạn của authority nguồn; không cấp expiry vô hạn.
- [ ] Field-level, classification, purpose/case, step-up, SoD và obligations không bị delegation loại bỏ.
- [ ] Mỗi use kiểm đúng actor, action, resource, tenant, grant ID/version/status/TTL.
- [ ] Chọn và tài liệu hóa **continuous authority** hoặc snapshot capability với quy tắc revoke/freshness.
- [ ] Re-delegation mặc định bị cấm trừ khi policy cho phép; grant con phải là tập con của grant cha.
- [ ] Khi hỗ trợ chain, kiểm depth, provenance, expiry, revoke cascade và chống cycle.
- [ ] Không dùng read grant cho update, export, delete, share hay grantRole.
- [ ] PEP enforce ở server, REST/GraphQL/gRPC/job/worker đều không bypass.
- [ ] Conditional write/transaction bảo vệ đồng thời grant, quyền nguồn, resource và version.
- [ ] Revocation, role/owner change và policy updates invalidate các cache/signed URLs theo hợp đồng.
- [ ] Audit cả **issue, use, redelegate, revoke, expire**, actor thực và execution outcome.
- [ ] Test BOLA/IDOR, cross-tenant, forged grant, replay/stale token, PDP/PIP failure.
- [ ] Test concurrency/TOCTOU và xác minh **không có side effect** khi Deny hoặc Indeterminate.
- [ ] Không ghi token/secret vào log; response Deny không lộ dữ liệu tài nguyên trái quyền.

## 27. Ghi nhớ

**Không ủy quyền vượt quyền** là nguyên tắc *không ai có thể tạo quyền cho người khác rộng hơn phạm vi mình thực sự được phép cấp*. Delegator có quyền làm một việc **chưa chắc** có quyền delegate việc đó; grant phải được giới hạn theo từng **cặp action–resource**, tenant, người nhận, thời gian, field, context, SoD và nghĩa vụ bắt buộc. PEP tại server cần kiểm **khi cấp và khi dùng**, đồng thời xử lý re-delegation và thu hồi theo mô hình consistency rõ ràng. Role, owner, grant hoặc resource có thể đổi; chữ ký token và một Permit cũ không chứng minh quyền còn hiệu lực. Khi thiếu căn cứ đáng tin, policy lỗi hoặc grant vượt scope, hệ thống phải **deny by default / fail closed** và kiểm thử xác nhận **không có dữ liệu, quyền mới hoặc side effect nào được tạo vượt quá quyền nguồn có thể ủy quyền**.
