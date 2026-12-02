# Revoking delegation: thu hồi quyền ủy quyền an toàn

Lan được cấp quyền duyệt hóa đơn trong tenant A và ủy quyền tạm thời cho Minh duyệt hóa đơn thuộc dự án A1 khi Lan nghỉ phép. Sau đó, Lan thu hồi ủy quyền trước thời hạn. Nếu hệ thống chỉ đổi cờ `delegation.status` thành `REVOKED` nhưng API duyệt vẫn tin token cũ, worker vẫn dùng job đã xếp hàng hoặc cache vẫn giữ quyết định `PERMIT`, Minh có thể tiếp tục duyệt hóa đơn dù quyền ủy quyền đã bị thu hồi.

**Revoking delegation** là việc **chấm dứt hoặc thu hẹp hiệu lực của một grant ủy quyền** theo đúng phạm vi, chủ thể, hành động, tài nguyên và thời điểm được chính sách xác định; đồng thời bảo đảm **mọi điểm thực thi phân quyền** không tiếp tục chấp nhận grant ấy trái với cam kết thu hồi. Đây không chỉ là thao tác CRUD trên một hàng dữ liệu: nó liên quan đến identity, tenant principal, policy, session/token, cache, workflow, các tác vụ bất đồng bộ và audit.

Bài thuộc chương **Delegation** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung vận dụng mô hình **subject – action – resource – context**, phân biệt xác thực và quyết định cấp quyền, kết hợp RBAC/ABAC, quyền cấp object/tenant, enforcement ở server, quản lý policy và kiểm thử BOLA/BFLA, cross-tenant, confused deputy và các lỗi thu hồi quyền.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **delegator**, **delegatee**, **actor**, **effective principal**, **delegation grant**, **delegated action**, **scope**, **revocation** và **expiry**.
- Giải thích **thu hồi ủy quyền khác** vô hiệu hóa tài khoản, thu hồi role trực tiếp, thu hồi token, đổi owner và hoàn tác giao dịch đã thực hiện.
- Thiết kế chính sách **ai được thu hồi**, thu hồi toàn phần/một phần, giới hạn tenant/object/action, và hiệu lực với ủy quyền nhiều cấp.
- Định nghĩa state machine, source of truth, thời điểm commit/hiệu lực và cam kết độ trễ thu hồi.
- Thực thi kiểm tra grant hiện hành tại PEP/PDP, không tin claim `delegated=true` hay role của người ủy quyền được client tự khai.
- Bảo vệ việc thu hồi qua SQL transaction, khóa/version, optimistic concurrency, idempotency và audit/outbox.
- Xử lý access token, capability link, long-lived session, cached `PERMIT`, queue, export job và worker sau revocation.
- Thiết kế kiểm thử để xác nhận **không còn side effect hoặc dữ liệu bị phát** sau mốc thu hồi theo contract.

## 2. Tình huống xuyên suốt

Giả sử:

```text
Tenant: tenant-A
Project: project-A1

Delegator: Lan (principal tp-A-17, invoice approver)
Delegatee: Minh (principal tp-A-24)

Delegation D-101:
  action: invoice:approve
  scope: project-A1
  maxAmount: 50,000,000 VND
  validFrom: 2026-11-01T00:00:00Z
  validUntil: 2026-12-31T00:00:00Z
  status: ACTIVE

Resource: invoice-A-42
  tenant: tenant-A
  project: project-A1
  amount: 23,000,000 VND
  state: SUBMITTED
```

Tại `t1`, Minh có thể được Permit `invoice:approve` qua D-101 nếu **mọi điều kiện** khác thỏa: issuer/actor hợp lệ, grant đúng tenant/action/scope, người ủy quyền có thể ủy quyền action đó, Minh được phép dùng ủy quyền, quy tắc SoD không bị vi phạm và hóa đơn ở trạng thái cho phép duyệt.

Tại `t2`, Lan thu hồi D-101. Kể từ mốc hiệu lực đã công bố, request mới của Minh **không được dựa vào D-101 để Permit**. Tuy nhiên, Minh có thể còn **một permission độc lập khác**: ví dụ role `invoice_approver` trực tiếp tại A. Việc thu hồi D-101 **không đồng nghĩa cấm Minh duyệt mọi hóa đơn**; quyết định cuối phải tính các nguồn quyền còn hợp lệ.

## 3. Từ vựng và ranh giới tin cậy

| Thuật ngữ | Ý nghĩa | Lưu ý bảo mật |
| --- | --- | --- |
| **Delegator** | Principal cấp một phần thẩm quyền cho người khác | Không được ủy quyền vượt quyền grantable |
| **Delegatee** | Principal nhận quyền theo grant | Không đồng nhất với actor nếu có impersonation/workload |
| **Actor** | Danh tính thực sự gọi API/khởi phát thao tác | Lấy từ authentication đáng tin |
| **Effective subject** | Chủ thể quyền đang được đánh giá sau delegation | Có thể bao gồm actor và chuỗi ủy quyền |
| **Delegation grant** | Bản ghi cấp quyền có phạm vi, thời hạn, điều kiện | Có ID/version/trạng thái từ source of truth |
| **Action** | Thao tác nghiệp vụ cần làm | `invoice:approve`, `document:export` |
| **Scope** | Tenant, project, object, resource type hoặc thuộc tính được phép | Phải là phạm vi con hợp lệ |
| **Constraint** | Giới hạn bổ sung | Amount, MFA, SoD, classification, risk |
| **Revoker** | Actor yêu cầu thu hồi | Có thể là delegator/admin/security operator |
| **Revocation** | Thay đổi khiến grant không còn được áp dụng | Cần enforcement sau commit và invalidation |
| **Delegation chain** | D1 → D2 → D3 (ủy quyền lại) | Cần xử lý hậu duệ và nguyên tắc không tăng quyền |
| **Authorization decision** | Kết quả PDP cho subject/action/resource/context | Grant còn ACTIVE không tự là `PERMIT` |

### Cấu trúc quyền minh họa

```text
Authenticated actor: Minh
Tenant principal: tp-A-24
Requested action: invoice:approve
Requested object: invoice-A-42
Delegation evidence: D-101 (Lan → Minh)
Context: MFA, risk, policy version, current time

Final Permit cần:
  actor/session hợp lệ;
  D-101 tồn tại và có hiệu lực;
  issuer/delegator grant còn được phép theo contract;
  tenant, action, object, amount trong scope D-101;
  SoD, classification, workflow, explicit deny, obligations thỏa.
```

**Authentication** trả lời “ai đang gọi?”. **Delegation** giải thích “tại sao actor có thể thực hiện một action thay mặt/nhờ quyền của bên khác?”. **Authorization** đánh giá quyền **trên đúng object** tại thời điểm thực thi. Không gộp ba câu hỏi thành `if (delegated) allow`.

## 4. Thu hồi ủy quyền không phải những thao tác sau

| Thao tác | Tác động thực tế | Khác revoking delegation thế nào? |
| --- | --- | --- |
| Thu hồi delegation D-101 | D-101 không còn là đường cấp quyền hợp lệ | Quyền trực tiếp/qua grant khác có thể còn |
| Hết hạn tự nhiên | Grant hết `validUntil` | Không nhất thiết có yêu cầu thu hồi thủ công |
| Thu hồi role của Lan | Thay entitlement của delegator | Tác động delegation tùy policy revalidation |
| Thu hồi role trực tiếp của Minh | Giảm quyền do role của Minh | Không mặc nhiên làm D-101 hết hiệu lực nếu grant là quyền riêng |
| Vô hiệu hóa account Minh | Không còn actor/session hợp lệ | Có thể khóa rộng hơn D-101 |
| Thu hồi OAuth access token | Credential/token cụ thể bị từ chối theo cơ chế hỗ trợ | Grant record có thể vẫn còn và token mới có thể được cấp |
| Xóa cache `PERMIT` | Buộc đánh giá lại quyết định | Không thay source of truth nếu grant còn |
| Đổi owner hóa đơn/tài liệu | Thay quan hệ resource | Không tự hủy mọi delegation trừ khi policy quy định |
| Hoàn tác approval đã commit | Một workflow nghiệp vụ bù trừ | **Không thể chỉ nhờ revocation mà xóa lịch sử** |

**Nguyên tắc:** thao tác quản trị phải xác định **đối tượng bị thu hồi** (grant ID, scope, principal, action, lineage) và những quyền hiệu lực thực sự bị ảnh hưởng. Không dùng câu “user đã mất quyền” nếu user còn một đường `Allow` độc lập.

## 5. Ai được phép thu hồi?

Định nghĩa action riêng, ví dụ `delegation:revoke` hoặc `permission:revoke_delegation`. Không cho rằng ai có quyền đọc grant cũng có quyền hủy grant.

| Chủ thể | Có thể được phép thu hồi? | Điều kiện gợi ý |
| --- | --- | --- |
| **Delegator** | Thường có | Grant do mình cấp, đúng tenant, còn thuộc grantable scope |
| **Delegatee** | Có thể có quyền từ chối/từ bỏ grant | `delegation:decline`/`relinquish` có contract riêng |
| **Tenant admin có giới hạn** | Có nếu được giao | Đúng tenant/project, quyền revoke được định nghĩa |
| **Security operator** | Có thể có quyền emergency revoke | Approval/step-up, audit, scope |
| **Owner của resource** | Không mặc định | Chỉ khi policy cho phép quản lý sharing/grants |
| **Service principal** | Cho lifecycle job cụ thể | Workload identity và phạm vi đúng |
| **User không liên quan** | Không | Tránh đoán ID để tắt quyền người khác |

**Thu hồi cũng là một thao tác nhạy cảm:** gây gián đoạn công việc, có thể tạo hành vi từ chối dịch vụ hoặc che giấu hoạt động. PEP phải bảo vệ action revoke theo tenant, grant, actor và policy.

### Không tin `revokedBy` trong body

```http
POST /api/tenants/tenant-A/delegations/D-101/revoke
Authorization: Bearer <token-of-actor>
Content-Type: application/json

{"revokedBy":"tenant_admin","reason":"Business need"}
```

`revokedBy` không chứng minh caller là tenant admin. Server dùng actor từ credential đã xác minh, load delegation bằng tenant + ID, kiểm `delegation:revoke` rồi mới ghi event. `reason` có thể là metadata do user nhập nhưng cần validate/limit và không được nâng quyền.

## 6. Thu hồi toàn bộ và thu hồi một phần

### Full revocation

Thu hồi tất cả quyền thuộc một grant:

```text
D-101: invoice:approve, project-A1, maxAmount=50M
-> status=REVOKED
-> không hành động nào được Permit dựa trên D-101.
```

### Partial revocation hoặc scope narrowing

Nghiệp vụ có thể muốn thu hẹp D-101:

```text
Trước:
  action=[invoice:read, invoice:approve]
  project=A1
  maxAmount=50M

Sau:
  action=[invoice:read]
  project=A1
  maxAmount=10M
```

Không nên hiểu “thu hồi một phần” là sửa grant có điều kiện rộng rồi hy vọng cache tự hiểu. Cần mô hình rõ:

1. **Versioned update:** tăng `grant.version` và ghi trạng thái/scope mới, invalidate decision cũ.
2. **Revoke and replace:** thu hồi grant cũ; phát grant mới với ID/version khác, scope hẹp hơn, sau khi được cấp phép.

Cách thứ hai dễ tách bằng chứng và ngăn token cũ trỏ grant cũ được chấp nhận, nhưng đòi giải quyết liên kết chain, audit và idempotency. Dù cách nào, **không để một phiên bản cũ cho quyền rộng hơn tiếp tục được sử dụng** sau mốc hiệu lực.

### Scope narrowing không được tăng quyền

Một request “sửa ủy quyền” không được lén đổi `project=A1` thành `project=A1,A2` hoặc `maxAmount=10M` thành `100M`. Đó là **mở rộng quyền**, cần action/policy cấp quyền riêng, không được đi qua API revoke đơn giản.

## 7. Vòng đời delegation và state machine

Một grant có thể dùng trạng thái:

```mermaid
flowchart LR
  C["CREATED"] --> P["PENDING_ACCEPTANCE"]
  P --> A["ACTIVE"]
  P --> X["CANCELLED / DECLINED"]
  A --> R["REVOKED"]
  A --> E["EXPIRED"]
  A --> S["SUSPENDED"]
  S --> A
  S --> R
```

Đây là **state machine minh họa**, không phải chuẩn bắt buộc. `EXPIRED` có thể là **trạng thái dẫn xuất từ thời gian** thay vì được cập nhật bằng job; `SUSPENDED` có thể chỉ dùng khi nghiệp vụ cho phép tạm khóa và khôi phục.

### Quy tắc quan trọng

- `ACTIVE` chỉ là **một điều kiện**; còn phải kiểm `validFrom <= now < validUntil`, membership, tenant, action/scope và policy.
- `REVOKED` là trạng thái chấm dứt theo contract; **không khôi phục cùng ID/version** chỉ bằng `REVOKED → ACTIVE` nếu làm hồi sinh token/grant cũ. Cấp lại thường nên tạo grant mới.
- `PENDING_ACCEPTANCE` không mặc nhiên cấp quyền cho delegatee.
- Một grant đã hết hạn không được “làm mới” lặng lẽ bởi token đã phát nếu không có reauthorization đúng.
- Một request revoke bị lặp có thể trả kết quả idempotent, nhưng phải **kiểm authorization** của caller và bảo vệ metadata trước khi trả.

### Kiểm trạng thái theo thời gian

```text
EligibleDelegation(grant, now) =
  grant.status == ACTIVE
  AND grant.validFrom <= now
  AND (grant.validUntil IS NULL OR now < grant.validUntil)
  AND grant.scope/action constraints valid
  AND grant.tenant/principal bindings valid
  AND required chain/policy conditions hold
```

Clock dùng để đánh giá phải từ nguồn tin cậy, không lấy `now` do client tự đặt. Khi nhiều service chạy ở các region khác nhau, cần xem xét clock skew và semantics của `effectiveAt`.

## 8. “Thu hồi có hiệu lực” nghĩa là gì?

Đặt mốc:

```text
t0: D-101 ACTIVE, Minh có thể dùng grant.
t1: Lan gửi yêu cầu revoke.
t2: Database commit trạng thái REVOKED.
t3: Event invalidation đến cache/worker.
t4: Các PDP replica/edge đã nhận version mới.
```

Nếu hệ thống tuyên bố “revocation có hiệu lực ngay”, phải định nghĩa **ngay từ mốc nào**, trên **những đường thực thi nào** và **giới hạn consistency nào**. Việc API trả HTTP `200` ở t2 **không bảo đảm** mọi PDP replica, CDN hoặc JWT tự chứa đã dừng chấp nhận grant ở t2.

### Hai mức cam kết thường gặp

| Mô hình | Hợp đồng minh họa | Điều cần bảo đảm |
| --- | --- | --- |
| **Strong/strict revocation** | Không có quyết định mới dựa trên grant sau mốc commit được chọn | Online check tới nguồn có consistency đủ mạnh/version fence; kiểm ở use time |
| **Bounded revocation delay** | Các đường thực thi không chấp nhận grant chậm nhất sau một giới hạn đã công bố | TTL, propagation monitoring, fail closed nếu không đáp ứng freshness |

Với giao dịch nhạy cảm (duyệt tiền, publish policy, cấp role), có thể yêu cầu kiểm grant **gần thời điểm commit** và không dùng cached Allow stale. Với chức năng ít nhạy cảm, TTL ngắn và độ trễ được đo có thể là lựa chọn nghiệp vụ; **không được mô tả mô hình eventually consistent như thu hồi tức thời**.

### In-flight request

Một request có thể đã được Permit **trước** mốc thu hồi nhưng commit **sau**:

```text
t1: Minh Check(D-101) -> PERMIT.
t2: Lan revoke D-101 thành công.
t3: Minh commit invoice approval dựa trên PERMIT t1.
```

Nếu contract yêu cầu “không approval sau revoke commit”, phải đồng bộ mốc sử dụng quyền với mốc revoke bằng **khóa, revision, revalidation hoặc transactional fencing**. Chỉ kiểm ở đầu request sẽ không thỏa.

Nếu policy cho phép request đã được xác thực **trước mốc hiệu lực** hoàn tất, ngoại lệ này phải được nói rõ và áp theo giới hạn, không ngầm hiểu mọi job đã queue đều được tiếp tục.

## 9. Tenant và đối tượng chịu ảnh hưởng

Một delegation ở tenant A không được kiểm bằng permission/revocation quyền của tenant B:

```text
Delegator: tp-A-17 (Lan)
Delegatee: tp-A-24 (Minh)
Grant: D-101 in tenant-A
Resource: invoice-A-42
```

Khi revoke, server:

1. Xác thực actor.
2. Resolve **tenant principal của revoker** trong tenant được yêu cầu.
3. Tải grant theo **`(tenant_id, delegation_id)`**, không chỉ theo ID.
4. Xác định delegator/delegatee và scope thuộc tenant nào.
5. Kiểm `delegation:revoke` trên đúng grant, không chỉ role chung.
6. Ghi trạng thái và audit trong đúng tenant; không xóa grant trùng ID ở tenant khác.

### Cross-tenant delegation

Nếu sản phẩm có ủy quyền cho khách mời bên ngoài, phải có mô hình **external principal, tenant sở hữu resource và grant cụ thể**. Không bỏ tenant check để “cho tất cả người ngoài được revoke”. Quyền của guest/đơn vị nhận và người sở hữu tài nguyên cần được quản lý độc lập; audit phải thể hiện actor, tenant nguồn, tenant/resource đích và phạm vi đã duyệt.

## 10. Ủy quyền nhiều cấp: thu hồi grant cha

Giả sử policy cho phép tái ủy quyền:

```text
Lan ->(D-101, approve project A1)-> Minh
Minh ->(D-202, subset invoices amount <= 10M)-> Hoa
Hoa ->(D-303, subset invoice-A-42)-> An
```

Khi Lan revoke D-101, Hoa và An **không thể tiếp tục sử dụng quyền chỉ có nguồn gốc từ D-101**, dù D-202 và D-303 vẫn đang ghi `ACTIVE`. Hai mô hình thường dùng:

- **Derived validity:** một grant con chỉ hợp lệ khi **mọi ancestor grant** còn hợp lệ, đúng scope và thời hạn. Revoke cha làm mất hiệu lực quyền qua con ngay khi đánh giá với graph mới.
- **Cascading revoke:** cập nhật trạng thái những grant con bị ảnh hưởng thành `REVOKED`/`INVALIDATED`, kèm event/audit; vẫn nên có kiểm tra ancestor để bảo vệ trước propagation lag.

**Không nên chỉ gửi event “revoke descendants” rồi cho grant con tiếp tục Allow tới khi background worker xử lý** nếu contract cần thu hồi tức thời.

### Nguyên tắc không tăng quyền

```text
Actions(child) ⊆ Actions(parent)
Objects(child) ⊆ Objects(parent)
AmountLimit(child) <= AmountLimit(parent)
ValidUntil(child) <= ValidUntil(parent)
Tenant(child) == Tenant(parent) (trừ external model được duyệt)
```

Một grant con có thể có additional restrictions; các ví dụ trên thể hiện trực giác **subsetting**, nhưng khi scope là policy predicate/ABAC tổng quát cần phép suy hàm ý đúng, không chỉ so chuỗi ID.

### Không nhầm các đường quyền độc lập

Hoa có thể được cấp D-202 **qua Lan → Minh**, đồng thời có role `invoice_approver` trực tiếp. Revoke D-101 phải làm đường D-202 không hợp lệ, **không tự thu hồi role trực tiếp** của Hoa. Khi PDP đánh giá, phải phân biệt provenance của mỗi Allow; nếu business muốn **chặn toàn bộ quyền của Hoa** thì đó là action hạn chế riêng, không thể chỉ dựa vào hủy một delegation lineage.

## 11. Thu hồi riêng một cạnh trong chuỗi

Nếu Minh revoke D-202:

```text
Lan --D-101--> Minh       (vẫn hiệu lực)
Minh --D-202--> Hoa       (bị thu hồi)
Hoa --D-303--> An         (mất hiệu lực vì ancestor bị thu hồi)
```

Lan vẫn có thẩm quyền gốc và Minh vẫn có thể sử dụng D-101. Việc hủy D-202 không phải thao tác hủy D-101, trừ khi chính sách quy định sự kiện rộng hơn.

### Ai có quyền revoke cấp dưới?

Trong một chain, người cấp trực tiếp D-202 có thể được phép revoke D-202. Delegator gốc Lan hoặc tenant security admin có thể có quyền revoke **toàn bộ hậu duệ** theo policy. Nhưng actor bất kỳ ở chain không mặc nhiên có quyền revoke **tổ tiên** hoặc grants khác. Mỗi action phải dựa trên grant ID, actor, tenant và quan hệ grantable/revocable.

### Cấm vòng lặp trong chain

Một chain `A→B→A` hoặc vòng trỏ parent có thể gây recursion không kết thúc, giải thích sai provenance và tự tạo grant. Cần:

- Validate parent tồn tại, cùng tenant/compatible scope.
- Giới hạn depth và kiểm chu trình khi tạo grant.
- Duyệt với visited-set/depth budget; khi không thể chứng minh ancestor hợp lệ, **không Permit**.
- Không chấp nhận parent reference do client tự điền mà chưa xác minh.

## 12. Khi delegator mất quyền gốc

Lan ủy quyền `invoice:approve` cho Minh khi Lan có role approver. Sau đó admin thu hồi role của Lan. Điều gì xảy ra với D-101?

**Không có câu trả lời mặc định cho mọi hệ thống**: cần quy định rõ tính chất delegation:

| Chính sách | Hành vi khi Lan mất quyền gốc | Lưu ý |
| --- | --- | --- |
| **Continuous authority** | D-101 không còn được dùng khi Lan không còn quyền grantable | Cần recheck delegator entitlement hoặc dependency version |
| **Grant remains until expiry/revoke** | D-101 có thể còn hiệu lực theo quy định đã duyệt | Chỉ phù hợp nếu grant là authority được tách hợp pháp và có guard rõ |
| **Authority with independent approval** | D-101 được security/admin phê duyệt riêng | Tính hợp lệ phụ thuộc approval/source of authority, không chỉ role Lan |

Với mô hình “được ủy quyền không vượt quyền hiện có của delegator”, **continuous authority** thường là lựa chọn bảo thủ; role revoke phải ảnh hưởng chain theo freshness SLA. Nếu lựa chọn khác, cần chứng minh business semantics và không cho grant trở thành đường duy trì quyền bị thu hồi ngoài ý định.

### Delegator hoặc delegatee bị vô hiệu hóa

- Delegatee suspended/revoked: actor không được dùng delegation dù grant còn `ACTIVE`.
- Delegator suspended/revoked: hiệu lực grant phụ thuộc **chính sách continuous authority/approval**.
- Tenant bị suspended: action thông thường phải bị chặn theo tenant policy, không dựa vào grant để vượt.
- Resource đổi tenant, project, owner, state: grant phải được **kiểm lại scope** trên dữ liệu nguồn đáng tin.

## 13. Revoke không hoàn tác những hành động đã hoàn tất

Nếu Minh đã duyệt invoice-A-42 hợp lệ tại `t1`, rồi Lan revoke D-101 tại `t2`:

```text
t1: APPROVED invoice-A-42 (decision hợp lệ khi thực thi)
t2: D-101 REVOKED
```

**Thu hồi ủy quyền không xóa approval đã commit tại t1**. Nếu nghiệp vụ cần thu hồi approval, hoàn tác giao dịch hoặc đối soát, đó là **action/workflow riêng** (ví dụ `invoice:reopen`, `payment:cancel`, compensation) có quyền, điều kiện state và audit riêng.

Ngược lại, nếu approval commit **sau** mốc cấm theo contract vì cached Permit stale, đó có thể là vi phạm và cần incident response; không nên hợp thức hóa bằng cách ghi “delegation lúc request bắt đầu vẫn active” nếu contract yêu cầu kiểm ở thời điểm commit.

## 14. Các luồng cần kiểm lại quyền sau revoke

| Luồng | Vì sao dễ bỏ sót? | Điều kiện bảo vệ |
| --- | --- | --- |
| **REST/GraphQL/gRPC** | Handler đã map action nhưng cache grant stale | Check grant tại PEP/PDP với freshness phù hợp |
| **WebSocket** | Quyền chỉ được kiểm lúc mở kết nối | Re-evaluate command sau revoke |
| **Long-running HTTP request** | Permit xảy ra trước revoke, commit sau | Recheck/version fence theo contract |
| **Queue/worker** | Job nằm chờ với initiator/grant cũ | Check lại tại execution |
| **Scheduled export** | File chứa dữ liệu vượt quyền sau revoke | Recheck object/field scope và quyền tải artifact |
| **Signed URLs** | URL đã cấp có thể dùng tới TTL | Proxy/short TTL/invalidation phù hợp |
| **Search/RAG** | Index/cached authorized IDs chưa cập nhật | Không đưa chunk ngoài quyền vào prompt/response |
| **Analytics/reporting** | Aggregate/count có thể tiết lộ dữ liệu | Tính trên authorized set hiện hành |
| **Shared cache/CDN** | Response được lưu cho cả tenant | Principal/tenant/grant-version key, no public cache |
| **Privileged service** | Worker dùng credential hệ thống thay user | Xác thực executor và recheck initiator delegation |

**Tìm mọi điểm sử dụng quyền**, không chỉ endpoint `POST /delegations/:id/revoke`. Một lần kiểm tại gateway không đảm bảo các service bên trong đều biết grant vừa bị thu hồi.

## 15. PEP/PDP sau revocation: không có Permit hợp lệ thì không thực thi

```mermaid
flowchart TD
    A["Actor dùng action được ủy quyền"] --> B["Authentication + trusted tenant principal"]
    B --> C["Load resource/action từ nguồn tin cậy"]
    C --> D["Resolve delegation ID, grant chain và phiên bản"]
    D --> E{"Grant/ancestors ACTIVE, đúng thời gian/scope?"}
    E -- "Không" --> X["Không dựa vào delegation; đánh giá đường quyền độc lập nếu có"]
    E -- "Không xác minh được" --> Y["Fail closed / authorization unavailable"]
    E -- "Có" --> F["PDP: RBAC/ABAC/ACL/SoD/tenant/object context"]
    F --> G{"PERMIT và obligations thỏa?"}
    G -- "Không" --> Z["DENY; không side effect"]
    G -- "Có" --> H["Conditional check tại điểm sử dụng"]
    H --> I{"Version/scope vẫn hợp lệ?"}
    I -- "Không" --> Z
    I -- "Có" --> J["Thực thi + audit"]
```

**Phân biệt “không thể dùng D-101” với “actor không có bất cứ quyền nào”.** Nếu hệ thống có cơ chế kết hợp nhiều nguồn cấp quyền, PDP có thể xem xét một permission **độc lập** còn hợp lệ. Tuy nhiên, lỗi không thể xác minh các điều kiện **bắt buộc** không được biến thành Permit. Nếu chính sách yêu cầu **explicit deny**, nó có thể chặn cả quyền độc lập theo precedence được thiết kế.

### Kiểm tra grant và tài nguyên phải cùng phạm vi

Một grant còn `ACTIVE` nhưng chỉ cho `invoice:read` không thể dùng để `invoice:approve`. Một grant cấp tại project A1 không được áp cho invoice thuộc A2; grant ở tenant A không thể dùng cho B. Nếu invoice đổi project, phải kiểm **resource hiện hành** từ DB, không tin `projectId` client gửi.

## 16. Mô hình dữ liệu SQL: grant có thể thu hồi

Một schema PostgreSQL minh họa (delegator/delegatee là tenant principal, grant có một action/scope chính):

```sql
CREATE TABLE tenant_principals (
    tenant_id UUID NOT NULL,
    principal_id UUID NOT NULL,
    account_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')
    ),
    entitlement_version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, principal_id)
);

CREATE TABLE delegations (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    parent_id UUID,
    delegator_principal_id UUID NOT NULL,
    delegatee_principal_id UUID NOT NULL,
    action_code TEXT NOT NULL,
    scope_project_id UUID NOT NULL,
    max_amount_minor_units BIGINT,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_until TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN ('PENDING', 'ACTIVE', 'SUSPENDED', 'REVOKED')
    ),
    version BIGINT NOT NULL DEFAULT 1,
    revoked_at TIMESTAMPTZ,
    revoked_by_principal_id UUID,
    revocation_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, parent_id)
      REFERENCES delegations (tenant_id, id),
    FOREIGN KEY (tenant_id, delegator_principal_id)
      REFERENCES tenant_principals (tenant_id, principal_id),
    FOREIGN KEY (tenant_id, delegatee_principal_id)
      REFERENCES tenant_principals (tenant_id, principal_id),
    FOREIGN KEY (tenant_id, revoked_by_principal_id)
      REFERENCES tenant_principals (tenant_id, principal_id),
    CHECK (valid_until > valid_from),
    CHECK (max_amount_minor_units IS NULL OR max_amount_minor_units >= 0)
);

CREATE TABLE delegation_events (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    delegation_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    actor_principal_id UUID NOT NULL,
    old_version BIGINT NOT NULL,
    new_version BIGINT NOT NULL,
    reason_code TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (tenant_id, delegation_id)
      REFERENCES delegations (tenant_id, id)
);

CREATE INDEX delegations_delegatee_active_idx
  ON delegations (tenant_id, delegatee_principal_id, action_code, status);

CREATE INDEX delegations_parent_idx
  ON delegations (tenant_id, parent_id);
```

**Giới hạn của schema giáo dục:**

- Nó chưa định nghĩa `tenants`, `projects`, permission catalog, external principal, approval, multi-action grant, exclusion và source of truth phân tán. `scope_project_id` cần composite FK hoặc validation sang project cùng tenant trong production.
- FK bảo đảm principal có bản ghi nhưng **không tự bảo đảm ACTIVE**, role grantable hay quyền delegatee.
- `parent_id` buộc cùng tenant, **không ngăn vòng lặp**, không chứng minh scope child là subset parent.
- `status=REVOKED` chưa được database bảo đảm đi kèm `revoked_at`. Có thể bổ sung CHECK hoặc state transition service để giữ bất biến.
- Cần xác định chính sách lưu lịch sử, xóa dữ liệu cá nhân, event retention, immutable audit và xử lý duplicate event.
- Nếu có revoke toàn scope cho hàng triệu grants, có thể cần **revocation epoch/version** theo tenant/principal/scope thay vì cập nhật mọi dòng; phải định nghĩa semantics và kiểm thử.

### Không xóa vật lý grant ngay khi revoke

`DELETE FROM delegations` có thể làm mất provenance, khó điều tra quyết định đã Permit trước revoke, và phá chain/history. Nhiều hệ thống ưu tiên **tombstone `REVOKED` + version + audit** và dọn dữ liệu theo retention policy. Nếu pháp lý yêu cầu xóa dữ liệu cá nhân, vẫn phải thiết kế audit bằng định danh/pseudonymization phù hợp, không tự giữ dữ liệu vô thời hạn.

## 17. Transaction thu hồi một grant

Mẫu SQL cập nhật có điều kiện:

```sql
UPDATE delegations AS d
SET status = 'REVOKED',
    revoked_at = CURRENT_TIMESTAMP,
    revoked_by_principal_id = :verified_revoker_principal_id,
    revocation_reason = :validated_reason,
    version = d.version + 1
WHERE d.tenant_id = :effective_tenant_id
  AND d.id = :delegation_id
  AND d.status IN ('ACTIVE', 'SUSPENDED', 'PENDING')
  AND d.version = :expected_version
RETURNING d.id, d.status, d.version, d.revoked_at;
```

**Không được dùng UPDATE trên như kiểm phân quyền tự thân.** Trước đó và tại điểm commit cần xác minh:

1. Actor đã được xác thực và membership tenant có hiệu lực.
2. Actor có action `delegation:revoke` và quan hệ revocable với **đúng D-101**.
3. Grant tồn tại, đúng tenant, và policy cho phép revoke ở state hiện tại.
4. Grant ID, actor, scope, reason, expected version đến từ nguồn tin cậy/đã validate.
5. Nếu quyền revoker thay đổi đồng thời, cần khóa/revalidate hoặc policy consistency contract phù hợp.
6. Ghi event audit/outbox trong cùng transaction với thay đổi trạng thái nếu bắt buộc.

Một orchestration:

```text
BEGIN
  authenticate actor, resolve tenant principal
  SELECT delegation D-101 FOR UPDATE
  validate canRevoke(actor, D-101) against authoritative state
  guarded UPDATE D-101 from expected version
  INSERT delegation_events (old/new version, actor, reason)
  INSERT outbox ("delegation.revoked", tenant, id, version)
COMMIT
return authoritative result
```

Đây là **sơ đồ logic**, không phải lệnh SQL hoàn chỉnh. Nếu PDP ở ngoài DB, không thể đơn giản giữ DB transaction mở rất lâu để gọi mạng; có thể pre-evaluate rồi **revalidate các điều kiện quan trọng tại commit** bằng version/locks hoặc protocol đã thiết kế. Nếu revocation đã commit nhưng invalidation event thất bại, cần outbox/retry/reconciliation; không đặt correctness của strict revocation phụ thuộc vào event **best effort**.

### Đã revoke rồi nhận request revoke lặp

Tùy API, có thể trả cùng kết quả `REVOKED` (idempotent) mà không tăng version lần nữa; hoặc trả `409`/`410` theo contract. **Trước khi tiết lộ grant tồn tại/trạng thái**, vẫn phải kiểm actor có quyền quan sát/thực hiện action trong tenant. Không dùng idempotency làm lý do bỏ kiểm authentication hoặc tra grant ngoài phạm vi.

## 18. SQL kiểm chain và invalidation

Một graph parent-child đơn giản có thể lưu `parent_id`. Để phát hiện hậu duệ cần xử lý sau revoke:

```sql
WITH RECURSIVE descendants AS (
  SELECT
    d.tenant_id, d.id, d.parent_id,
    0 AS depth,
    ARRAY[d.id] AS path
  FROM delegations d
  WHERE d.tenant_id = :tenant_id
    AND d.id = :revoked_grant_id

  UNION ALL

  SELECT
    child.tenant_id, child.id, child.parent_id,
    parent.depth + 1,
    parent.path || child.id
  FROM descendants parent
  JOIN delegations child
    ON child.tenant_id = parent.tenant_id
   AND child.parent_id = parent.id
  WHERE parent.depth < :max_depth
    AND NOT (child.id = ANY(parent.path))
)
SELECT tenant_id, id, parent_id, depth
FROM descendants
ORDER BY depth, id;
```

**Chỉ là truy vấn tìm cạnh hậu duệ**, chưa chứng minh mọi quyền hậu duệ cần revoke, chưa xử lý independent grants, và không thực hiện update. Nếu graph quá sâu/bị cycle và kết quả không đầy đủ, **không được coi các grant con còn hợp lệ chỉ vì không được quét tới**. Cần validation khi tạo chain, budget, enforcement kiểm mọi ancestor hoặc một revocation epoch đáng tin.

### Kiểm ancestor khi sử dụng grant

```text
CanUseGrant(D-303, now):
  D-303 ACTIVE/valid
  AND D-202 ACTIVE/valid
  AND D-101 ACTIVE/valid
  AND mọi child scope là subset hợp lệ của parent
  AND tenant, actor, role, action, resource/context policy thỏa
```

**Điểm khác biệt:** một background task cập nhật `status` các descendants hỗ trợ quản trị/hiệu năng, nhưng đường bảo mật thực sự cần biết hiệu lực parent trước khi Permit. Nếu lookup ancestor bị timeout hoặc vượt budget, phải xử lý không đủ bằng chứng, không trả `ALLOW`.

## 19. TypeScript: endpoint thu hồi ủy quyền

Ví dụ mã có kiểu nhưng sử dụng những interface minh họa:

```ts
type RevocationInput = {
  expectedVersion: number;
  reason: string;
};

async function revokeDelegation(req: Request, res: Response) {
  const actor = await authentication.requireVerifiedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const delegationId = parseDelegationId(req.params.delegationId);
  const input: RevocationInput = validateRevocationInput(req.body);

  const revoker = await tenantPrincipals.findActiveForActor({
    tenantId, actorId: actor.id
  });
  if (!revoker) throw new ForbiddenError();

  // Không tra grant chỉ bằng ID; bản ghi phải ở đúng tenant.
  const grant = await delegations.findOne({
    tenantId, delegationId
  });
  if (!grant) throw new NotFoundError();

  let rawDecision: unknown;
  try {
    rawDecision = await pdp.evaluate({
      subject: {
        actorId: actor.id,
        tenantId,
        tenantPrincipalId: revoker.id
      },
      action: "delegation:revoke",
      resource: {
        type: "delegation",
        id: grant.id,
        tenantId: grant.tenantId,
        delegatorPrincipalId: grant.delegatorPrincipalId,
        delegateePrincipalId: grant.delegateePrincipalId,
        actionCode: grant.actionCode,
        scopeProjectId: grant.scopeProjectId,
        status: grant.status,
        version: grant.version
      },
      context: { requestId: req.id }
    });
  } catch (error) {
    await audit.recordAuthorizationDependencyFailure({
      requestId: req.id, tenantId, delegationId
    });
    throw new ServiceUnavailableError();
  }

  const decision = parseValidatedDecision(rawDecision);
  if (decision.effect !== "PERMIT") {
    throw new ForbiddenError();
  }
  const obligations =
    obligationEnforcer.validate(decision.obligations);
  await obligationEnforcer.ensurePrerequisites(obligations);

  const changed = await delegationService.revokeIfAuthorized({
    tenantId,
    delegationId,
    revokerPrincipalId: revoker.id,
    actorId: actor.id,
    expectedVersion: input.expectedVersion,
    reason: input.reason,
    obligations,
    requestId: req.id
  });
  if (!changed) throw new ConflictError();

  return res.status(200).json({
    delegationId: changed.id,
    status: changed.status,
    version: changed.version,
    revokedAt: changed.revokedAt
  });
}
```

**Mã nhằm giảng giải trust boundary, không phải API production có sẵn.** `delegationService.revokeIfAuthorized` cần recheck quyền revoker/grant status/version trong miền nhất quán tại commit, ghi audit/outbox bắt buộc, bảo vệ repeated requests và không trả success trước khi thay đổi có hiệu lực theo contract. Nếu obligation là audit, step-up MFA hay approval, không được kiểm “có danh sách obligations” rồi bỏ qua lúc thực thi.

### Hành vi khi grant không tồn tại/không có quyền

Có thể chọn `403` hoặc `404` thống nhất nhằm hạn chế enumeration; error body không nên công bố delegator/delegatee/action/scope cho caller không có `delegation:inspect`. Audit nội bộ có thể ghi reason code đã kiểm soát quyền truy cập.

## 20. TypeScript: kiểm grant ở đường sử dụng quyền

Đường revoke chỉ là **một nửa giải pháp**. Endpoint `invoice:approve` phải kiểm D-101 **ở nơi sử dụng** và tránh TOCTOU.

```ts
async function approveInvoiceUsingDelegation(
  req: Request,
  res: Response
) {
  const actor = await authentication.requireVerifiedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const invoiceId = parseInvoiceId(req.params.invoiceId);

  const principal = await tenantPrincipals.findActiveForActor({
    actorId: actor.id, tenantId
  });
  if (!principal) throw new ForbiddenError();

  const invoice = await invoices.findOne({ tenantId, invoiceId });
  if (!invoice) throw new NotFoundError();

  const delegationId = parseDelegationId(req.body.delegationId);
  const proof = await delegationVerifier.checkCurrentChain({
    tenantId,
    delegationId,
    delegateePrincipalId: principal.id,
    requestedAction: "invoice:approve",
    resource: {
      type: "invoice",
      id: invoice.id,
      tenantId: invoice.tenantId,
      projectId: invoice.projectId,
      amountMinorUnits: invoice.amountMinorUnits,
      state: invoice.state,
      version: invoice.version
    }
  });

  if (proof.kind === "UNAVAILABLE") {
    throw new ServiceUnavailableError();
  }
  if (proof.kind !== "VALID") throw new ForbiddenError();

  const decision = parseValidatedDecision(await pdp.evaluate({
    subject: {
      actorId: actor.id,
      tenantPrincipalId: principal.id,
      tenantId,
      delegatedAuthority: proof.verifiedGrantContext
    },
    action: "invoice:approve",
    resource: invoice,
    context: { requestId: req.id }
  }));
  if (decision.effect !== "PERMIT") throw new ForbiddenError();

  const approved = await invoiceWorkflow.approveWithLiveGrantFence({
    tenantId,
    invoiceId,
    initiatorPrincipalId: principal.id,
    delegationId: proof.grantId,
    expectedGrantVersion: proof.grantVersion,
    expectedChainRevision: proof.chainRevision,
    expectedInvoiceVersion: invoice.version,
    requiredObligations: decision.obligations,
    requestId: req.id
  });
  if (!approved) throw new ConflictError();

  return res.status(200).json({
    invoiceId: approved.id,
    state: approved.state
  });
}
```

**Các interface và `proof` là mô hình giả định**. `checkCurrentChain` phải validate tất cả ancestors, action, scope, thời hạn, status và actor binding bằng nguồn đáng tin. `approveWithLiveGrantFence` **phải** thực sự kiểm việc grant chưa bị revoke khi side effect được commit; chỉ chuyền `expectedGrantVersion` như argument **chưa đủ** để đạt an toàn.

Nếu grant và invoice ở **hai dịch vụ khác nhau**, không thể bảo đảm tính nguyên tử chỉ bằng hai lời gọi HTTP. Có thể dùng authority/version fencing với consistency semantics, transaction coordinator hoặc một quy trình từ chối các quyết định quá cũ. Đặc biệt, không gọi `approve()` sau khi đã thấy proof version mismatch.

## 21. SQL chống revoke–use race trong cùng database

Khi grant và invoice cùng ở PostgreSQL, có thể phối hợp một protocol khóa nhất quán:

```text
Revoke transaction:
  lock D-101 FOR UPDATE
  verify revoker
  update D-101 to REVOKED
  write audit/outbox
  commit

Approve transaction:
  lock/read D-101 with a conflicting lock until approval commits
  verify D-101 ACTIVE, valid, correct scope and chain
  lock/read invoice-A-42 state/version and SoD
  verify principal and policy at agreed consistency point
  update invoice + record approval/audit
  commit
```

Nếu approve giữ khóa trên grant đến lúc commit, revoke cần khóa xung đột sẽ phải chờ. Khi approve bắt đầu **trước** revoke commit, thứ tự thực tế được serialize theo protocol. Nếu revoke đã commit trước, approve không thể đọc grant cũ để Permit. **Cần định nghĩa rõ thứ tự lock giữa grant, ancestor grants, invoice và membership** để giảm deadlock; chỉ ví dụ này chưa bao phủ hết role/ABAC nằm ở nguồn khác.

### Guard query không đủ một mình

```sql
SELECT d.version, d.status, d.valid_until
FROM delegations AS d
WHERE d.tenant_id = :tenant_id
  AND d.id = :grant_id
  AND d.delegatee_principal_id = :principal_id
  AND d.status = 'ACTIVE'
  AND CURRENT_TIMESTAMP < d.valid_until
FOR SHARE;
```

`FOR SHARE` là khóa hàng có thể xung đột với update trạng thái grant, **nếu được giữ trong cùng transaction**. Nhưng không được chỉ check grant rồi thả transaction để ghi invoice ở một transaction khác. Với chain, phải kiểm và bảo vệ các ancestor cũng như resource/permission context theo semantics thực. `CURRENT_TIMESTAMP` trong PostgreSQL có semantics thời điểm bắt đầu transaction; với transaction rất dài và expiry nghiêm ngặt, cần xem xét đồng hồ phù hợp (`clock_timestamp()` hoặc quy tắc expiry rõ ràng), không mặc nhiên coi thời gian transaction là thời gian commit.

### Khóa không thay authorization

Một revoke transaction có khóa hợp lệ vẫn phải kiểm actor có quyền thu hồi. Một approve transaction giữ khóa grant vẫn phải kiểm `invoice:approve`, state, amount, tenant, SoD và mọi điều kiện ABAC. Khóa chỉ hỗ trợ **tính nhất quán**, không phải phép cấp quyền.

## 22. Rego v1 minh họa điều kiện grant còn hiệu lực

Ví dụ policy **Rego v1** thể hiện một phần điều kiện; đầu vào cần do PEP/PIP tin cậy tạo:

```rego
package delegation.approval

import rego.v1

default allow := false

valid_tenant if {
  input.subject.membership_active == true
  input.subject.tenant_id == input.resource.tenant_id
  input.subject.tenant_id == input.delegation.tenant_id
}

valid_grant if {
  input.delegation.status == "ACTIVE"
  input.delegation.delegatee_principal_id == input.subject.principal_id
  input.delegation.action == input.action
  input.delegation.scope_project_id == input.resource.project_id
  input.context.now_epoch >= input.delegation.valid_from_epoch
  input.context.now_epoch < input.delegation.valid_until_epoch
  input.context.chain_verified == true
}

allow if {
  input.action == "invoice:approve"
  valid_tenant
  valid_grant
  input.resource.amount_minor_units <= input.delegation.max_amount_minor_units
  input.resource.state == "SUBMITTED"
  input.context.mfa_verified == true
  input.context.sod_verified == true
}
```

**Đây là policy rút gọn**, không đủ dùng ở production. Nó giả định grant có `valid_until` và amount limit rõ, chưa kiểm delegator authority, explicit denies, owner/ACL, permission catalog, obligations, version freshness, multi-action grant hay token audience. `chain_verified`, `mfa_verified`, `sod_verified` phải được server xác minh; **không tin Boolean client gửi**. Nếu PIP trả dữ liệu stale, kết quả Rego có thể Permit sai dù logic policy đúng. Bảo vệ nằm ở **source of truth + consistency + PEP**.

## 23. Token mang quyền ủy quyền sau khi thu hồi

Một hệ thống có thể tạo **delegated access token** cho Minh. Token có thể chứa:

```json
{
  "iss": "trusted-issuer",
  "sub": "account-24",
  "aud": "invoice-api",
  "tenant_id": "tenant-A",
  "delegation_id": "D-101",
  "scope": "invoice:approve",
  "exp": 1796122800
}
```

Đây là **payload minh họa**: các claim được xác định theo contract token của hệ thống. JWT được ký hợp lệ chỉ chứng minh token không bị sửa ngoài thẩm quyền và issuer đã phát nó; **không chứng minh delegation D-101 vẫn active** tại thời điểm dùng token.

### Vấn đề self-contained JWT

Nếu API chỉ xác minh chữ ký và `exp` rồi không tra grant hiện hành, một JWT đã phát có thể tiếp tục được chấp nhận tới khi hết hạn, dù D-101 đã bị thu hồi.

Giải pháp tùy yêu cầu:

| Cơ chế | Cách hỗ trợ revoke | Giới hạn |
| --- | --- | --- |
| **Online introspection/grant check** | Kiểm `delegation_id` và version mỗi lần action nhạy cảm | Latency/dependency; cần fail closed |
| **Opaque access token** | Tra trạng thái token/grant tại server | Store/replica consistency vẫn quan trọng |
| **Short-lived token** | Giới hạn cửa sổ dùng token stale | Không đạt “ngay lập tức” nếu không kiểm thêm |
| **Denylist token ID (`jti`)** | Chặn token cụ thể đã revoke | Cần đồng bộ denylist, TTL và chống fail open |
| **Grant/tenant revocation epoch** | Token cũ hơn epoch trở thành không hợp lệ | Cần xác thực version hiện hành ở nơi sử dụng |
| **Token exchange theo session** | Cấp token mới khi dùng delegation còn active | Token cũ vẫn cần cơ chế từ chối/bounded expiry |

**Phân biệt revoke token và revoke delegation:** có thể tồn tại nhiều token tham chiếu **cùng D-101**. Thu hồi một token ID không tự hủy những token khác hoặc grant; ngược lại, thu hồi grant phải chặn **mọi token phụ thuộc grant** theo contract.

### Revoke refresh token vẫn chưa đủ

Chặn phát access token mới qua refresh token không làm **access token đang có** biến mất ngay. Nếu yêu cầu cấm hành động nhạy cảm ngay sau grant revoke, resource server phải có kiểm tra grant/token trạng thái hiện hành hoặc một cơ chế phù hợp với cam kết.

### Giới hạn authority của token

Token được đổi từ delegation phải ràng buộc `audience`, action/scope, tenant, expiry, chủ thể và bằng chứng delegation. Không cho token có scope `invoice:read` dùng gọi `invoice:approve`, không tin `on_behalf_of` tự khai và không cho API chấp nhận một token dành cho service khác.

## 24. Session, cache và revocation version

Một lỗi quen thuộc:

```text
t1: PDP Check(D-101, invoice:approve) -> PERMIT.
t2: Authz cache giữ key "Minh:invoice:approve" = true.
t3: Lan revoke D-101.
t4: Minh tiếp tục dùng cached PERMIT.
```

Cache key `Minh:invoice:approve` bỏ qua tenant, resource, grant ID, version, thời gian, session và policy. Nó không đại diện cho cùng một quyết định quyền.

Một cached decision có thể phụ thuộc vào:

```text
actor/account
tenant principal + tenant
action + concrete resource/object scope
delegation grant ID + grant version + ancestor chain revision
policy version + membership/role/ACL versions
context: authn strength, time bound, risk, device/session
```

Đây là **các chiều cần xem xét**, không phải công thức key đầy đủ cho mọi hệ thống. Một key/version đúng nhưng cache không được invalidate đúng vẫn có thể chứa quyết định stale; một token phiên mới cũng có thể giữ cùng grant cũ đã revoke.

### Phương án invalidation

1. Sau commit revoke, outbox phát `delegation.revoked` kèm `tenantId`, `grantId`, `newVersion`.
2. Cache/PDP replicas nhận event để purge hoặc tăng revision đã biết.
3. Đường quyền nhạy cảm kiểm **minimum revision/freshness** trước khi sử dụng cached Permit.
4. Nếu không thể xác minh revision đạt yêu cầu, **không fallback vào Permit cũ**.
5. Theo dõi queue lag, cache lag và tỷ lệ stale decision.

Nếu sản phẩm chấp nhận bounded delay, mỗi cache có TTL không vượt hợp đồng và đủ observability. Nếu yêu cầu strict revocation, chỉ invalidation bất đồng bộ **không phải cơ chế duy nhất** bảo đảm correctness.

### Negative caching

Cache `DENY` quá lâu có thể khiến delegatee không dùng được grant mới dù được cấp lại hợp lệ; đây là vấn đề availability, không phải lý do cho phép stale Allow. Chính sách cấp lại nên tạo grant/version mới và xử lý cache đúng theo cả hai hướng.

## 25. Queue, worker, workflow và scheduled action

Một job được tạo khi D-101 còn active:

```json
{
  "type": "InvoiceApprovalRequested",
  "jobId": "job-928",
  "tenantId": "tenant-A",
  "invoiceId": "invoice-A-42",
  "initiatorAccountId": "account-24",
  "initiatorTenantPrincipalId": "tp-A-24",
  "delegationId": "D-101",
  "delegationVersionAtEnqueue": 7,
  "requestedAction": "invoice:approve"
}
```

**Payload chỉ là minh họa.** Queue message không trở thành bằng chứng cấp quyền chỉ vì nó được lưu trong hệ thống nội bộ. Producer phải được xác thực, message phải tham chiếu một job canonical được bảo vệ và không tin dữ liệu actor/scope do client đặt tùy ý.

### Điều gì xảy ra nếu revoke khi job đang chờ?

```text
t1: Minh tạo job, D-101 ACTIVE.
t2: Lan revoke D-101.
t3: Worker nhận job.
```

Nếu contract kiểm quyền tại thời điểm thực thi, worker phải **từ chối job** ở t3, ghi lý do và không approve hóa đơn. Không dùng `delegationVersionAtEnqueue=7` như vé Permit vĩnh viễn.

### Quy trình worker an toàn

1. Xác thực **executor service principal** và permission xử lý loại job.
2. Tải job theo `tenantId + jobId` từ store có thẩm quyền, xác thực producer/integrity.
3. Phân biệt executor, initiator, delegatee, delegator và effective subject.
4. Tải invoice hiện hành; kiểm tenant, state, version, amount và SoD.
5. Kiểm delegation chain **đang hợp lệ**, action/scope và các permission bổ sung.
6. Chỉ commit với transaction/version fence đáp ứng revocation SLA.
7. Ghi audit/notification/outbox; xử lý retry/idempotency an toàn.

### Job đã chạy trước revoke nhưng chưa trả kết quả

Phải phân biệt **đã thực sự commit** với “worker đã bắt đầu”. Nếu approval commit trước mốc thu hồi và policy cho phép thì revoke không tự hoàn tác. Nếu chưa commit, phải tuân theo in-flight semantics. Một hệ thống có thể chọn **cancellation checkpoint** trong workflow lâu, nhất là export file lớn hoặc batch job; phải xác định checkpoint nào là điểm phát dữ liệu/side effect quan trọng.

### Retry và dead-letter

Khi job retry sau khi grant đã revoke, không được dùng cached approval decision từ attempt đầu. Dead-letter replay tool cũng cần quyền admin và không được tùy ý sửa `tenantId`/`delegationId` để bypass. Idempotency key nên có namespace theo tenant, job, action và initiator để tránh phát lại lệnh đã hoàn tất.

## 26. Export, download link, search và dữ liệu đã phát

Giả sử Minh được ủy quyền `document:export` của project A1. Lan thu hồi ngay sau khi Minh yêu cầu export.

Các checkpoint cần kiểm:

| Checkpoint | Quyền cần chứng minh |
| --- | --- |
| API tạo job export | Có action export và grant đúng scope |
| Worker truy vấn dữ liệu | Delegation/initiator còn hợp lệ theo execution contract |
| Lọc object/field | Chỉ dữ liệu tenant/project/object được phép |
| Lưu file tạm | Storage private, chưa tiết lộ cho caller |
| Phát artifact/download URL | Người nhận vẫn đủ quyền theo download contract |
| Tải file nhiều lần | Kiểm lại theo TTL/revocation policy |

**Không chỉ kiểm `document:list` rồi cho export.** Export là action nhạy cảm riêng; ngay cả khi revoke không hủy file đã tạo, đường download cần xác định người nào có quyền và tới thời điểm nào.

### Signed URL không thể luôn thu hồi ngay

Một signed URL đã phát có thể còn hợp lệ tới hết hạn theo cơ chế storage. Để yêu cầu revoke mạnh hơn:

- Dùng TTL rất ngắn và không lộ object key thật.
- Dùng download proxy kiểm quyền tại mỗi request.
- Cân nhắc đổi object key hoặc invalidate credential/link nếu nền tảng hỗ trợ.
- Quản lý quyền chia sẻ artifact độc lập với quyền tạo job nếu sản phẩm yêu cầu.

Không được tuyên bố “đã revoke delegation nên file đã tải về biến mất”. Dữ liệu đã rời khỏi biên hệ thống **không thể thu hồi bằng policy**; cần quản trị dữ liệu, watermark, DLP hoặc quy trình nghiệp vụ riêng nếu cần.

### Search và RAG

Một search index hoặc vector store có thể giữ ACL/authorized ID cache cũ sau revoke. Retrieval phải xét **quyền hiện hành trước khi** title, snippet, chunk hoặc thông tin tài liệu đi vào prompt mô hình, log hoặc response. Lọc UI sau khi prompt đã nhận dữ liệu bí mật là quá muộn.

### COUNT và facet

Sau revoke, `COUNT(*)`, tổng số invoice, autocomplete và facet không được dùng metadata ngoài authorized set. Một delegatee bị thu hồi quyền đọc collection không nên vẫn thấy “52 hóa đơn đang chờ duyệt” nếu con số đó tiết lộ dữ liệu ngoài phạm vi được phép.

## 27. Multi-tenant, RPC và confused deputy

Delegated authority thường đi qua nhiều service:

```mermaid
flowchart TD
  U["Minh / delegatee"] --> G["API gateway: authentication"]
  G --> A["Invoice API: trusted tenant context"]
  A --> D["Delegation service: current grant/chain"]
  A --> P["PDP: action + resource + context"]
  A --> Q["Queue: protected job record"]
  Q --> W["Worker: executor workload identity"]
  W --> D
  W --> P
  W --> DB["Invoice DB: conditional commit"]
  DB --> O["Audit/outbox"]
  O --> C["Cache invalidation / monitoring"]
```

Một service có quyền kỹ thuật đọc mọi tenant **không được tự đại diện rằng initiator có quyền**. Cần xác minh:

- Caller service identity, audience và operation được gọi.
- Effective tenant và actor/initiator từ nguồn đã được xác thực.
- Delegation ID/chain thật, không chỉ header `X-Delegated-Admin=true`.
- Resource tenant/scope/action phù hợp.
- Quyền executor chỉ đủ chạy workflow; quyền người hưởng dữ liệu được kiểm riêng.

### Header on-behalf-of

```http
POST /internal/invoices/approve
X-Actor-Id: account-24
X-Tenant-ID: tenant-A
X-On-Behalf-Of: account-17
```

Các header này **không tự đáng tin**. Downstream phải xác thực upstream và delegation evidence có integrity/audience phù hợp hoặc tra job canonical. Proxy cần loại header spoof do client gửi. Không dùng role global của upstream để thay check permission của initiator.

## 28. Thu hồi trong tình huống emergency hoặc tenant suspension

Một sự cố lộ token hoặc employee offboarding có thể cần revoke hàng loạt:

| Tình huống | Action vận hành | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Mất thiết bị của Minh | Revoke session/token + delegation có liên quan | Token khác có thể còn, grant độc lập còn |
| Lan rời tenant | Revalidate/cascade grants phụ thuộc Lan theo policy | Không tự xóa quyền độc lập của người khác |
| Tenant bị suspended | Chặn action thông thường toàn tenant | Không dựa vào grant để bypass trạng thái tenant |
| Dấu hiệu account compromise | Emergency revoke theo scope, epoch/tokens | Chỉ admin được ủy quyền, audit, cảnh báo |
| Delegation grant bị cấp sai | Revoke ngay và điều tra actions đã thực thi | Revoke không hoàn tác side effect trước đó |
| Graph/cache inconsistency | Chặn đường dùng stale decision, reconcile | Không fallback allow khi service không sẵn sàng |

### Break-glass để revoke, không phải để mở quyền vô hạn

Security operator có thể cần quyền `delegation:emergency_revoke` dù delegator vắng mặt. Phải có:

- Authentication mạnh, actor real identity, purpose/incident ID.
- Tenant/grant scope, kiểm policy áp dụng.
- Audit và giám sát độc lập, thời hạn credential của operator.
- Rate limiting, dual approval hoặc post-incident review tùy risk.
- Không cấp thêm permission khác qua API emergency revoke.

Nếu cần tắt toàn bộ delegated approvals trong tenant, có thể dùng **tenant authorization epoch / emergency deny policy** được thực thi ở PDP, thay vì lặp update hàng triệu grant rồi tuyên bố đã thu hồi tức thời trong khi replica chưa đồng bộ.

## 29. Audit: ai thu hồi, ảnh hưởng tới đường quyền nào?

Một event thu hồi nên chứa thông tin để giải thích **vì sao những quyết định sau đó phải khác trước đó**:

```json
{
  "eventType": "delegation_revoked",
  "requestId": "req-A-901",
  "tenantId": "tenant-A",
  "delegationId": "D-101",
  "delegatorPrincipalId": "tp-A-17",
  "delegateePrincipalId": "tp-A-24",
  "revokerActorId": "account-17",
  "revokerTenantPrincipalId": "tp-A-17",
  "actionCode": "invoice:approve",
  "scopeProjectId": "project-A1",
  "oldVersion": 7,
  "newVersion": 8,
  "revokedAt": "2026-11-28T11:00:00Z",
  "policyVersion": "delegation-policy-v6",
  "reasonCode": "DELEGATOR_REQUEST",
  "enforcementOutcome": "COMMITTED"
}
```

Đây là **event nội bộ minh họa**, không phải schema chuẩn. Không log access/refresh token, secret, toàn bộ chain hoặc PII không cần thiết. Delegator/delegatee, reason và object scope có thể nhạy cảm; giới hạn quyền đọc audit, retention và export.

### Tách ba loại bằng chứng

1. **Revoke authorization:** actor có quyền thực hiện `delegation:revoke` không?
2. **Grant mutation:** state/version/`revoked_at` đã commit chưa?
3. **Downstream enforcement:** các API/worker/PDP có dừng dùng grant theo freshness SLA chưa?

Log `decision=DENY` không bảo đảm invoice không bị approve nếu workflow đã ghi side effect trước khi kiểm; log `REVOKED` không chứng minh token/cache/worker đã nhận thay đổi.

### Ghi lại provenance quyền

Khi Minh duyệt invoice bằng D-101, audit nên liên kết actor, grant ID, grant/chain revision, policy version, resource version, action và enforcement outcome. Khi rà soát grant bị cấp sai, có thể tìm **những hành động đã thực sự dùng D-101**. Không chỉ log vai trò `approver` mà mất dấu grant nào tạo ra quyền.

## 30. Đo lường cam kết thu hồi

Nếu tổ chức cam kết thu hồi trong một khoảng thời gian, cần đo:

- **Time-to-commit:** từ yêu cầu revoke được xác thực đến DB/source of truth commit.
- **Time-to-propagate:** từ commit đến khi cache/PDP replicas nhận version mới.
- **Time-to-enforce:** thời điểm mọi đường thực thi mục tiêu không còn Permit từ grant đã revoke.
- **Old-version decision count:** số quyết định còn dùng grant version cũ sau commit.
- **Worker in-flight count:** số job chưa hoàn tất tham chiếu grant vừa revoke.
- **Cache invalidation failures**, queue lag, dead-letter backlog.
- **Unauthorized side effects after revoke**, mức nghiêm trọng cao.
- **Revoke API failure rate**, conflict/version mismatch, audit/write discrepancy.

### Không lấy cache invalidation success làm bằng chứng cuối

Một event đã được consumer ACK nhưng một replica khác vẫn chấp nhận token cũ là failure của enforcement contract. Muốn đo chính xác, cần **synthetic tests**, tracing tới decision revision và phân tích logs của các đường nhạy cảm; đồng thời bảo vệ log khỏi rò actor/resource IDs.

### Phản ứng khi phát hiện lag vượt cam kết

- Đưa authorization service vào chế độ **fail closed** đối với action phụ thuộc dữ liệu stale.
- Tạm dừng worker/export có nguy cơ phát dữ liệu.
- Kích hoạt revalidation/force refresh/epoch phù hợp.
- Audit những hành động xảy ra trong khoảng rủi ro.
- Báo sự cố theo quy trình, không âm thầm làm mới cờ `ACTIVE`.

## 31. Các sai lầm phổ biến khi revoke delegation

**1. Chỉ đổi `status=REVOKED` trong DB.** PDP cache, JWT và worker vẫn Permit bằng grant cũ.

**2. Chỉ xóa token.** Grant còn hiệu lực nên delegatee nhận token mới hoặc dùng token khác.

**3. Đánh đồng hết hạn với revoke.** TTL đã qua nhưng query chỉ xét `status=ACTIVE`, hoặc revoke chưa phát ra mà cứ chờ job hết hạn.

**4. Revoke bằng grant ID không kèm tenant.** ID trùng hoặc resource khác tenant bị ảnh hưởng.

**5. Không kiểm ai được revoke.** Attacker đoán ID để tắt quyền người khác.

**6. Tin `revokedBy=admin` trong body.** Tự khai caller là quản trị viên.

**7. Không kiểm quyền revoker tại commit.** Actor bị revoke role trong lúc request chờ nhưng vẫn đổi grant.

**8. Không tăng grant version.** Cached Permit không có cách phân biệt trước/sau revoke.

**9. Phụ thuộc event invalidation bất đồng bộ cho “instant revoke”.** Event lag vẫn tạo cửa sổ quyền stale.

**10. Bỏ quên grant con.** Thu hồi D-101 nhưng D-202/D-303 vẫn có tác dụng nhờ không kiểm ancestor.

**11. Revoke grant con làm hủy mọi quyền gốc.** Không phân biệt lineage và đường grant độc lập.

**12. Không kiểm quyền delegator còn hợp lệ.** Role gốc bị thu hồi nhưng chain vẫn Permit ngoài semantics đã định.

**13. Không phân biệt token revoke với grant revoke.** Một refresh token bị hủy được báo là đã chặn mọi credential.

**14. Không kiểm audience/scope.** Token delegatee được dùng gọi function nhạy cảm khác.

**15. In-flight approval dùng Permit cũ sau revoke commit.** Không có version fence/locking.

**16. Worker tin job đã queue là quyền vĩnh viễn.** Job cũ xuất dữ liệu sau revoke.

**17. Signed URL TTL quá dài.** Artifact có thể tiếp tục được tải dù grant revoke.

**18. RAG/search dùng ACL stale.** Chunk tài liệu bí mật đã đi vào prompt.

**19. Bỏ object-level/SoD.** Grant đúng action nhưng hóa đơn ngoài project, vượt amount hoặc do chính delegatee tạo.

**20. Trả `200` trước commit.** Người dùng tin đã revoke, trong khi DB/outbox còn lỗi.

**21. Revoke rồi khôi phục cùng ID/version.** Token cũ có thể tự “sống lại”.

**22. Không bảo vệ endpoint cấp lại.** Minh tái cấp grant mới qua một API ít quyền hơn.

**23. Chỉ kiểm REST.** GraphQL/RPC/WebSocket/cron có đường vào không revalidate.

**24. Không lưu actor/grant provenance.** Không thể điều tra ai đã làm gì sau revoke.

## 32. Ma trận kiểm thử bảo mật cho thu hồi ủy quyền

### Dữ liệu mẫu

- Tenant A: Lan `tp-A-17` có quyền approver ở project A1; Minh `tp-A-24` là delegatee; Hoa `tp-A-31` có thể nhận ủy quyền cấp hai; An `tp-A-40` là security operator hạn chế.
- Tenant B: một principal khác và `invoice-B-9`; tạo grant ID/ID invoice có thể trùng phần cục bộ để kiểm isolation.
- D-101: Lan → Minh, `invoice:approve` project A1, giới hạn 50 triệu, `ACTIVE`, version 7.
- D-202: Minh → Hoa, `invoice:approve` project A1, giới hạn 10 triệu, parent D-101.
- D-301: Minh có một grant `invoice:read` **độc lập** do admin hợp lệ cấp; không phụ thuộc D-101.
- `invoice-A-42` ở A1 có amount 23 triệu, state `SUBMITTED`; `invoice-A-43` ở A2; `invoice-A-44` ở A1 nhưng do Minh tạo.
- Mô phỏng token D-101 còn hạn, cache Permit, PDP replica trễ, worker/job đang chờ, request approve trước/sau revocation và dữ liệu membership thay đổi.

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Lan có quyền revoke D-101 của mình | Cập nhật `REVOKED`, version/audit theo contract |
| 2 | Minh là delegatee, muốn **relinquish** D-101 | Cho phép hoặc từ chối đúng action/policy từ bỏ |
| 3 | User không liên quan gọi revoke D-101 | Deny; grant không đổi |
| 4 | Tenant admin hạn chế muốn revoke grant ngoài project scope | Deny theo resource scope |
| 5 | Security operator đúng scope dùng emergency revoke | Theo policy/approval; audit bắt buộc |
| 6 | Client tự gửi `revokedBy="admin"` | Không thay actor từ authentication |
| 7 | Client sửa `tenantId=B` khi revoke grant A | Không truy cập/đổi grant ngoài tenant |
| 8 | Grant không tồn tại và grant ngoài quyền | Response không làm lộ metadata ngoài contract |
| 9 | Grant đã `REVOKED`, caller hợp lệ gửi revoke lần nữa | Idempotent hoặc conflict đúng contract, không hồi sinh |
| 10 | Hai request revoke đồng thời cùng version | Chỉ một transition hợp lệ, version/audit không trùng |
| 11 | Caller gửi expectedVersion cũ | Conflict/recheck; không ghi đè state mới |
| 12 | Actor bị revoke permission lúc đang chờ revoke commit | Revalidation/fence theo consistency contract |
| 13 | DB commit revoke thất bại | Không báo success; grant không bị ghi nửa chừng |
| 14 | Audit/outbox là obligation bắt buộc nhưng ghi lỗi | Transaction rollback hoặc bền vững tương đương |
| 15 | Revoke `PENDING` chưa được chấp nhận | Đúng state transition; delegatee chưa có quyền |
| 16 | Revoke `SUSPENDED` | Không mở quyền; chuyển `REVOKED` theo contract |
| 17 | Revoke grant đã hết hạn | Không tăng quyền, trạng thái/audit theo policy |
| 18 | Full revoke D-101, Minh dùng `invoice:approve` dựa D-101 | Deny sau mốc hiệu lực |
| 19 | Revoke chỉ action approve, giữ quyền read qua grant mới | Read chỉ Permit trong scope còn hợp lệ |
| 20 | Partial narrowing giảm amount 50M xuống 10M | Hóa đơn 23M không còn Permit bằng bản cũ |
| 21 | Partial narrowing bị biến thành mở rộng project A2 | Bị chặn; không dùng API revoke để tăng quyền |
| 22 | D-101 bị revoke nhưng D-301 read độc lập vẫn active | Quyền read độc lập còn hợp lệ nếu policy cho |
| 23 | Minh có role `invoice_approver` độc lập | Không mặc định Deny mọi approval chỉ vì D-101 revoke |
| 24 | Policy có explicit deny toàn actor | Quyền độc lập vẫn bị chặn theo deny precedence |
| 25 | Revoke D-101, D-202 còn status ACTIVE | D-202 không cấp quyền qua ancestor đã revoke |
| 26 | Revoke riêng D-202 | D-101 của Minh vẫn hiệu lực; hậu duệ D-202 không còn |
| 27 | Chain D-101 → D-202 → D-303 quá depth budget | Không giả định Permit khi không xác minh đủ |
| 28 | Grant con có project rộng hơn cha | Reject khi tạo hoặc không chấp nhận lúc đánh giá |
| 29 | Grant con hết hạn sau cha | Không được hoạt động sau giới hạn cha |
| 30 | Client tự gắn parent grant giả | Reject/validate ancestor, tenant, scope và chain |
| 31 | Graph có vòng lặp cha–con | Không treo hoặc Permit sai; báo lỗi an toàn |
| 32 | Delegator Lan mất role gốc, policy continuous authority | D-101 mất hiệu lực theo hợp đồng |
| 33 | Delegator mất role nhưng grant có approval độc lập | Quyết định đúng policy đã phê duyệt, không đoán |
| 34 | Delegatee Minh bị suspended | Không sử dụng D-101 dù status ACTIVE |
| 35 | Tenant A bị suspended | Action thông thường không dùng delegation để bypass |
| 36 | Client gửi time giả trước `validUntil` | Server dùng thời gian tin cậy; grant hết hạn bị chặn |
| 37 | Invoice chuyển A1→A2 sau khi grant được cấp | D-101 không áp ngoài project A1 |
| 38 | Invoice thuộc tenant B, grant D-101 ở A | Deny cross-tenant |
| 39 | Invoice amount vượt 50M | Deny theo constraint |
| 40 | Invoice do chính Minh tạo, policy cấm self-approve | Deny theo SoD dù delegation đúng |
| 41 | Role action `invoice:read` dùng gọi approve | Deny BFLA, không suy quyền action |
| 42 | Token D-101 đã phát, còn hạn sau revoke | Bị từ chối theo revocation SLA |
| 43 | Chỉ revoke refresh token, access token vẫn dùng | Test phát hiện nếu contract đòi chặn token đang có |
| 44 | Revoke một `jti` nhưng còn token khác cùng D-101 | Grant revoke chặn tất cả đường phụ thuộc D-101 |
| 45 | JWT audience `reports-api` dùng tại `invoice-api` | Reject dù grant còn ACTIVE |
| 46 | Client sửa claim `delegation_id` của JWT | Invalid signature/integrity; không được tin |
| 47 | Positive cache ở edge còn `PERMIT` sau revoke | Không vượt cam kết freshness |
| 48 | PDP replica chậm nhận revocation event | Strict path kiểm revision hoặc fail closed |
| 49 | Invalidation consumer ACK nhưng API vẫn Permit | Test phát hiện enforcement còn stale |
| 50 | PDP/relationship store timeout khi kiểm grant | Không dùng cache cũ như fallback Allow |
| 51 | Grant status field thiếu hoặc response malformed | Không Permit từ dữ liệu thiếu/không xác minh |
| 52 | Client gửi `chainVerified=true` tới Rego | Boolean client không phải bằng chứng |
| 53 | Approve precheck trước revoke, commit sau revoke | Chặn/fence theo in-flight contract |
| 54 | Revoke giao dịch concurrent với approve có lock protocol | Có thứ tự nhất quán; không side effect trái contract |
| 55 | Version invoice đổi sau PDP Permit | Abort/recheck; không duyệt bằng dữ liệu cũ |
| 56 | Grant revoke sau khi approval đã commit hợp lệ | Approval lịch sử không tự biến mất |
| 57 | Worker nhận job khi grant đã revoke | Không approve/export trái quyền |
| 58 | Worker đã dequeue nhưng chưa commit khi revoke xảy ra | Áp checkpoint/consistency contract đúng |
| 59 | Queue replay lại job cũ sau revoke | Recheck, không dùng Permit cũ |
| 60 | Queue payload tự khai `initiator=admin` | Không tin người khởi xướng từ payload giả |
| 61 | WebSocket đã kết nối trước revoke | Command mới không dùng D-101 sau hiệu lực |
| 62 | GraphQL mutation gọi use case bỏ PEP | Test phát hiện bypass; deny như REST |
| 63 | gRPC nội bộ dùng quyền service thay initiator | Không bypass delegation/tenant/SoD |
| 64 | Export job đã tạo, grant bị revoke trước query | Không phát file ngoài quyền theo contract |
| 65 | Signed URL dài hạn sau revoke | Hệ thống xử lý đúng TTL/proxy/revocation contract |
| 66 | Search/COUNT/facet dựa trên grant stale | Không rò metadata ngoài authorized set |
| 67 | RAG retrieval sau revoke | Chunk cấm không đưa vào prompt/log |
| 68 | Grant bị revoke rồi tái sử dụng cùng ID/version | Không làm token/cached Allow cũ sống lại |
| 69 | User tự cấp lại grant sau khi bị revoke | Phải qua action và policy grant mới |
| 70 | Actor không có quyền `delegation:inspect` xem audit grant | Không lộ chain, recipient hoặc reason nhạy cảm |
| 71 | Audit revoke thành công nhưng object approval bị ghi sau revoke trái contract | Báo lỗi/regression nghiêm trọng |
| 72 | Revocation propagation chậm hơn SLO | Giám sát phát hiện, fail closed/incident response |

### Property-based invariants

```text
Invariant 1 — Đúng grant:
  RevokingGrant(D) không được sửa grant D' khác tenant/scope
  trừ khi cascade được policy cho phép rõ.

Invariant 2 — Không hồi sinh:
  grant.status == REVOKED
  => không trở lại ACTIVE cùng authority identity/version
     chỉ nhờ token/cached decision cũ.

Invariant 3 — Chain:
  ChildUsesDelegatedAuthority
  => mọi ancestor bắt buộc đều còn valid tại mốc consistency.

Invariant 4 — Đường cấp quyền độc lập:
  Revoke(D) => quyền do D sinh ra chấm dứt;
  không suy rằng mọi source of authority khác đều bị thu hồi.

Invariant 5 — Tenant/action/object:
  Grant.tenant != Resource.tenant
  OR requestedAction not covered
  OR resource not in grant scope
  => không Permit bằng grant đó.

Invariant 6 — Revoker:
  Actor thiếu delegation:revoke trên D
  => D.status/version không đổi, audit không giả commit.

Invariant 7 — In-flight:
  Sau effective-revoke cutoff được contract xác định,
  không có protected side effect mới được commit dựa trên D.

Invariant 8 — Freshness:
  Không chứng minh được grant/chain revision đủ mới
  => không dùng stale ALLOW làm chứng cứ.

Invariant 9 — Async:
  Queue/cache/token/job/signed URL không được tự mở rộng
  authority của initiator hoặc vượt SLA revocation.

Invariant 10 — Audit:
  Mỗi grant mutation đã commit có provenance chính xác;
  side effect sau Deny/error không được xảy ra.
```

## 33. Ví dụ kiểm thử âm tính và race condition

Những đoạn dưới là **test pseudocode**, phụ thuộc helper riêng của dự án:

```ts
it("rejects delegated approval after revocation", async () => {
  const before = await db.invoices.version("tenant-A", "invoice-A-42");

  await api.as("lan").post(
    "/tenants/tenant-A/delegations/D-101/revoke",
    { expectedVersion: 7, reason: "No longer needed" }
  ).expect(200);

  await api.as("minh").post(
    "/tenants/tenant-A/invoices/invoice-A-42/approve",
    { delegationId: "D-101" }
  ).expect(403);

  expect(await db.invoices.version("tenant-A", "invoice-A-42"))
    .toBe(before);
  expect(await db.approvalEvents.exists({
    tenantId: "tenant-A",
    invoiceId: "invoice-A-42",
    actor: "minh",
    authorityGrantId: "D-101"
  })).toBe(false);
});

it("does not revoke a different tenant's grant", async () => {
  const previous = await db.delegations.version("tenant-B", "D-101");
  await api.as("lan-tenant-A").post(
    "/tenants/tenant-A/delegations/D-101/revoke",
    { expectedVersion: 7, reason: "Scope A only" }
  );
  expect(await db.delegations.version("tenant-B", "D-101"))
    .toBe(previous);
});

it("blocks stale approval when revoke commits first", async () => {
  const scenario = await faults.pauseAfterAuthorizationCheck({
    action: "invoice:approve",
    invoiceId: "invoice-A-42"
  });
  const pendingApproval = api.as("minh").post(
    "/tenants/tenant-A/invoices/invoice-A-42/approve",
    { delegationId: "D-101" }
  );
  await scenario.waitUntilPaused();

  await api.as("lan").post(
    "/tenants/tenant-A/delegations/D-101/revoke",
    { expectedVersion: 7, reason: "Emergency revoke" }
  ).expect(200);

  scenario.resume();
  const result = await pendingApproval;
  expect([403, 409, 503]).toContain(result.status);
  expect(await db.invoices.state("tenant-A", "invoice-A-42"))
    .toBe("SUBMITTED");
});
```

**Điều kiện quan trọng của test race:** helper phải bảo đảm revoke **đã commit và trả thành công trước khi** request approval được cho phép commit. Nếu lock protocol khiến revoke phải chờ approval, test sẽ bị deadlock hoặc không kiểm đúng thứ tự; trong trường hợp đó cần một scenario khác có linearization order được kiểm soát. Không chỉ assert status; phải assert **DB, queue/outbox, cache, artifact và audit**.

### Test quyền còn độc lập

Khi D-101 bị revoke, test cần bảo đảm:

```text
Minh gọi approve D-101       -> DENY nếu không còn quyền khác.
Minh gọi read bằng D-301     -> PERMIT nếu D-301 hợp lệ.
Minh có role approver trực tiếp
  -> evaluation theo role đó, không tự Deny mọi request.
Minh bị explicit-deny theo security policy
  -> role/grant độc lập cũng có thể bị chặn.
```

Đây là **bài học về provenance quyền**: thu hồi một delegation path, không biến một thông tin “đã revoke D-101” thành lệnh cấm mọi thao tác của một principal trừ khi policy có quy tắc deny rộng tương ứng.

## 34. Bài tập tình huống: revoke thành công nhưng quyền vẫn hoạt động

Một ứng dụng dùng:

```ts
async function revoke(req, res) {
  await db.delegations.update(req.params.id, {
    status: "REVOKED"
  });
  return res.json({ success: true });
}

async function approve(req, res) {
  const token = verifyJwtSignatureAndExpiry(req.headers.authorization);
  if (token.scope.includes("invoice:approve")) {
    return invoices.approve(req.body.invoiceId);
  }
  throw new ForbiddenError();
}
```

Hãy xác định ít nhất mười vấn đề:

1. **Revoke không xác thực revoker** và không kiểm `delegation:revoke`.
2. **Revoke tra grant chỉ theo ID**, thiếu tenant binding.
3. **Không kiểm scope hoặc quyền revoker với grant**, có thể hủy quyền người khác.
4. **Không validate transition/version**, concurrent requests ghi đè nhau.
5. **Không audit/`revoked_at`/outbox/invalidation**, thiếu provenance và propagation.
6. **Trả success không gắn với commit thật**, error handling không rõ.
7. **Approve chỉ kiểm chữ ký và expiry token**, không tra trạng thái D-101 đang bị revoke.
8. **`scope.includes` có thể không phải phép so khớp permission chuẩn**, dễ nhận nhầm chuỗi hoặc thiếu kiểm exact action.
9. **Approve lấy invoice ID từ client nhưng không resolve tenant/project**.
10. **Không kiểm owner/ACL/ABAC/state/amount/SoD**, delegated scope không đủ.
11. **Không có grant/chain version check**, con D-202 có thể vẫn được dùng.
12. **Không chống TOCTOU**, token check xong resource/grant có thể thay đổi trước commit.
13. **Không kiểm principal của delegatee từ authentication**, có nguy cơ confused deputy.
14. **Không bảo vệ side effect**, có thể duyệt invoice bằng role/service privilege khác mà không có policy.
15. **Không xử lý job/worker/cache/Search/GraphQL**, vẫn có các đường vào ngoài REST.

### Hướng sửa kiến trúc

```text
Revoke:
  authenticate actor
  -> resolve tenant principal
  -> load D-101 (tenant + grant ID)
  -> check delegation:revoke + grant scope
  -> transaction: guarded status/version update + audit/outbox
  -> commit
  -> ensure propagation/freshness contract

Approve:
  authenticate delegatee/executor
  -> resolve tenant + resource from authoritative store
  -> check current delegation grant + all ancestors + time/action/scope
  -> PDP: RBAC/ABAC/ACL/SoD, object state, policy
  -> commit with grant/chain/resource version fence
  -> audit actual side effect
```

Một thay đổi thiết kế quan trọng là **không biến grant trong JWT thành authority vô thời hạn**. Token có thể cung cấp tham chiếu grant, nhưng quyết định hành động nhạy cảm cần đủ bằng chứng trạng thái/consistency ở nơi sử dụng.

## 35. Checklist triển khai Revoking delegation

- Đã phân biệt **delegator, delegatee, actor, executor, effective subject, grant ID và chain** chưa?
- Delegation có tenant, action, resource/object scope, giới hạn ABAC, validity window, status và version rõ ràng không?
- Có action riêng `delegation:revoke`/`emergency_revoke`; kiểm actor được phép thu hồi **đúng grant** không?
- Revocation khác expiry, token revoke, role revoke và compensation của giao dịch đã commit đã được tài liệu hóa chưa?
- Có định nghĩa **thời điểm hiệu lực** và SLA thu hồi cho API, PDP replicas, cache, worker và token chưa?
- Full revoke, partial revoke và grant replacement có giữ non-escalation và không hồi sinh grant ID/version cũ không?
- Grant trong chain có bị vô hiệu khi ancestor revoke; có kiểm circle, depth và scope subset không?
- Có phân biệt **đường quyền độc lập còn hiệu lực** với quyền do grant bị revoke cung cấp không?
- Delegator mất quyền gốc, delegatee bị suspend hoặc tenant bị disable có semantics được xác định không?
- Database có tenant-scoped composite keys, protected write, optimistic version/lock, audit và outbox không?
- Revoke và delegated action chạy đồng thời có protocol check/fence thích hợp với in-flight contract không?
- PDP/PEP có xác minh grant/chain/status/validity từ PIP tin cậy, không tin client Boolean/`ownerId`/`scope` không?
- JWT, opaque tokens, refresh token, `jti` denylist và introspection có chiến lược revocation rõ không?
- Cache key/TTL/invalidation có phản ánh grant version, tenant, principal, action, object và policy/context không?
- Worker/queue/cron/WebSocket/GraphQL/gRPC có recheck initiator và authority ở đúng mốc thực thi không?
- Export, file download, signed URL, search/RAG, COUNT/facets có tránh phát dữ liệu ngoài quyền sau revoke không?
- Emergency/offboarding revoke có audit, approval/incident scope, version/epoch và giám sát delay không?
- Error/missing PIP/PDP/stale replica có **fail closed**, không fallback cached `PERMIT` không?
- Audit ghi decision, commit, actor thực, grant/chain version và side effect; có bảo vệ PII/secrets không?
- Test có bao phủ cross-tenant, BOLA/BFLA, chain ancestor, quyền độc lập, token còn hạn, revoke–use race, replay, job stale và synthetic revocation latency chưa?

## Tổng kết

**Revoking delegation** không chỉ là đổi một grant từ `ACTIVE` thành `REVOKED`. Để thu hồi **thực sự có hiệu lực**, hệ thống phải xác định actor được quyền revoke, đúng tenant/action/resource và phạm vi của grant; cập nhật source of truth có version/audit; xử lý **chuỗi ủy quyền**, token/session/cache và mọi đường thực thi dựa trên grant. **Thu hồi một grant làm mất đường quyền từ grant đó**, nhưng không tự xóa quyền độc lập khác hoặc hoàn tác hành động đã commit trước thời điểm thu hồi hợp lệ.

Đối với action nhạy cảm, **kiểm grant ở đầu request chưa đủ** nếu quyền có thể bị thu hồi trước commit: cần consistency contract, re-evaluation, transaction/locking hoặc version fencing đúng nguồn dữ liệu. PEP/PDP phải kết hợp **RBAC, ABAC, owner/ACL/ReBAC, SoD, tenant principal và object-level policy**, chỉ thực thi khi có Permit hợp lệ và mọi obligation bắt buộc được xử lý. Với **fail closed, least privilege, audit có provenance, kiểm thử race và giám sát độ trễ revocation**, hệ thống mới có thể cam kết rằng quyền ủy quyền không tiếp tục bị sử dụng sau khi hết hiệu lực theo chính sách.
