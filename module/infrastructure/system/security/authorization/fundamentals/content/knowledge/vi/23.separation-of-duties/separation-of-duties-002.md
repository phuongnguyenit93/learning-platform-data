# Dynamic separation of duties: tách biệt nhiệm vụ động trong phân quyền

Lan được phân công hai vai trò trong hệ thống chi trả: `payment_preparer` (lập lệnh) và `payment_approver` (phê duyệt). Việc giao cả hai role có thể cần thiết khi nhân sự luân phiên công việc, nhưng hệ thống không được để Lan **đồng thời sử dụng hai quyền xung đột trong một phiên làm việc** nếu chính sách yêu cầu tách biệt nhiệm vụ động. Hơn nữa, chỉ cấm hai role cùng hoạt động trong một phiên **chưa đủ** để ngăn Lan tạo giao dịch ở phiên thứ nhất rồi tự duyệt giao dịch đó ở phiên thứ hai.

**Dynamic separation of duties (DSD)**, hay **tách biệt nhiệm vụ động**, là cơ chế giới hạn **những role được phép kích hoạt đồng thời trong một session** hoặc thời điểm thực thi theo ràng buộc đã định nghĩa. Trong RBAC truyền thống, DSD chủ yếu kiểm tập **active roles** của session thay vì cấm user được **assigned** các role xung đột. Khi áp dụng vào quy trình nghiệp vụ, hệ thống thường cần thêm kiểm soát **transaction-level / history-based separation of duties**, như quy tắc “người tạo không được phê duyệt chính giao dịch mình đã tạo”.

Bài thuộc chương **Separation of duties** trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung liên kết **subject – action – resource – context**, phân biệt authentication với authorization, thực hành RBAC/ABAC, quyền trên object và tenant, thực thi ở server, quản trị chính sách, audit và kiểm thử chống leo thang quyền, tự phê duyệt và các lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Định nghĩa DSD, **role assignment**, **role activation**, **active session**, **conflicting roles** và **cardinality constraint**.
- Phân biệt **static separation of duties (SSD)** với **dynamic separation of duties (DSD)** theo cách dùng trong RBAC.
- Chứng minh vì sao DSD ở cấp session **không tự bảo đảm** quy tắc maker–checker trên một giao dịch xuyên nhiều session.
- Thiết kế danh sách cặp/nhóm role xung đột, chính sách kích hoạt role và tập quyền hiệu lực chỉ từ **role đang active**.
- Kết hợp DSD với ABAC, tenant, ownership, ACL/ReBAC, resource state và các điều kiện nghiệp vụ để bảo vệ action nhạy cảm.
- Cài đặt ràng buộc SoD trong session service, PEP/PDP, workflow và transaction, kể cả khi có concurrency/retry.
- Đánh giá các trường hợp **role hierarchy, impersonation, delegation, service principal, multi-tenant và job nền**.
- Xử lý revoke, session stale, policy change, lỗi PDP/PIP, phá quy trình phê duyệt và lạm dụng break-glass.
- Xây ma trận kiểm thử DSD, maker–checker, BFLA/BOLA, cross-tenant, TOCTOU và audit không có side effect trái quyền.

## 2. Vấn đề nghiệp vụ: một người có hai nhiệm vụ xung đột

Giả sử hệ thống chi trả có các action:

| Action | Tác dụng | Role thường được gán |
| --- | --- | --- |
| `payment:create` | Tạo yêu cầu thanh toán | `payment_preparer` |
| `payment:edit` | Sửa dự thảo | `payment_preparer` |
| `payment:submit` | Gửi yêu cầu chờ duyệt | `payment_preparer` |
| `payment:approve` | Phê duyệt lệnh thanh toán | `payment_approver` |
| `payment:release` | Phát lệnh chi tiền | `treasury_releaser` |
| `payment:audit` | Xem dấu vết kiểm soát | `auditor` |

Việc một người có tài khoản hợp lệ **không đồng nghĩa** người đó được làm mọi action. Tương tự, việc có cả permission tạo và duyệt theo các role được gán không có nghĩa hệ thống nên cho **kích hoạt đồng thời** cả hai quyền.

### Hai mục tiêu cần tách rõ

**Mục tiêu A — DSD theo session:** Lan có thể được **gán** `payment_preparer` và `payment_approver`, nhưng trong **một session**, chỉ được kích hoạt một trong hai vai trò (nếu policy đặt chúng xung đột).

**Mục tiêu B — maker–checker theo giao dịch:** Người đã tạo hoặc gửi `payment-P42` không được phê duyệt **chính P42**, ngay cả nếu họ đăng xuất, mở session mới hoặc đổi active role.

Mục tiêu B **không được tự động bảo đảm** chỉ bằng DSD theo session. Nó đòi kiểm tra lịch sử actor/creator/submission trên **đúng resource** khi approve, và lưu trạng thái đó ở nguồn tin cậy.

## 3. Các thuật ngữ trọng tâm

| Thuật ngữ | Nghĩa chính xác | Ví dụ |
| --- | --- | --- |
| **Assigned role** | Role được cấp cho user/tenant principal | Lan được gán cả preparer và approver |
| **Active role** | Role đã được kích hoạt trong session đang dùng | Phiên hiện tại chỉ kích hoạt preparer |
| **Session** | Ngữ cảnh phiên theo mô hình RBAC chứa user, active roles | `session-A-1` |
| **Permission** | Quyền thực hiện action trong phạm vi xác định | `payment:approve` |
| **Role conflict set** | Nhóm role không được kích hoạt cùng theo constraint | {preparer, approver} |
| **DSD constraint** | Điều kiện giới hạn tập active roles | Không có cả preparer và approver cùng active |
| **SSD constraint** | Ràng buộc trên **role assignment** | Không được gán cả hai role cho cùng principal |
| **Maker** | Actor tạo/khởi xướng nghiệp vụ | Lan tạo P42 |
| **Checker** | Actor kiểm tra/phê duyệt nghiệp vụ | Minh duyệt P42 |
| **Object/transaction SoD** | Điều kiện loại trừ theo **đúng giao dịch và lịch sử** | P42.approver ≠ P42.creator |
| **SoD obligation** | Yêu cầu bổ sung phải thực thi | MFA, approval evidence, 2 approver |
| **PDP/PEP** | Bộ quyết định / điểm thực thi authorization | PDP trả policy decision; PEP chặn thao tác |

“Dynamic” ở đây chủ yếu chỉ **trạng thái kích hoạt role thay đổi giữa các session/thời điểm**, chứ không có nghĩa mọi yêu cầu phê duyệt hai người tự động là DSD theo định nghĩa RBAC.

## 4. SSD và DSD: khác nhau ở thời điểm nào?

**Static separation of duties (SSD)** giới hạn **đồng thời được gán** các role xung đột cho một chủ thể theo phạm vi policy. **Dynamic separation of duties (DSD)** giới hạn **đồng thời kích hoạt** các role xung đột trong session.

| Tình huống | SSD | DSD theo session |
| --- | --- | --- |
| Lan được gán preparer và approver cùng tenant | Từ chối theo policy SSD cấm cặp này | Có thể cho phép gán |
| Lan kích hoạt cả hai trong cùng session | Về lý thuyết không xảy ra nếu SSD đã chặn assignment | **Phải từ chối** |
| Lan session 1 active preparer, session 2 active approver | Không xảy ra nếu cả hai không được gán | **Không nhất thiết bị chặn** bởi DSD chỉ theo từng session |
| Lan tạo P42 rồi duyệt P42 trong session khác | SSD có thể làm kịch bản bất khả thi nếu role tách tuyệt đối | DSD session **không đủ**; cần maker–checker theo P42 |
| Đổi role đang active theo ca trực | Phải thay assignment nếu chính sách cấm gán đôi | Có thể chuyển role qua session/activation hợp lệ |
| Policy phát sinh hành động đặc quyền ngoài role | Vẫn cần action/object/context controls | Vẫn cần action/object/context controls |

### Tư duy lựa chọn

- **SSD:** tổ chức muốn **một principal không bao giờ được nhận hai role xung đột** trong cùng phạm vi.
- **DSD:** tổ chức chấp nhận principal có khả năng luân phiên vai trò nhưng **không kích hoạt đồng thời** trong session.
- **Object-/history-based SoD:** tổ chức muốn **hai người khác nhau tham gia cùng một giao dịch** dù assignment và session thế nào.

Ba cách có thể được phối hợp. Không nên đổi tên rule maker–checker thành “DSD” rồi tưởng mình đã giải quyết role activation, hoặc ngược lại.

## 5. Mô hình DSD bằng tập role và cardinality

Trong mô hình RBAC, một DSD constraint có thể mô tả:

```text
ConflictSet = { payment_preparer, payment_approver }
Cardinality = 2

Ràng buộc:
  số role thuộc ConflictSet đang active trong cùng session < 2
```

Nghĩa là tối đa **một** trong hai role được kích hoạt. Với tập ba role và `Cardinality=2`, cũng có nghĩa không được kích hoạt từ hai role trong tập trở lên cùng lúc.

Ký pháp:

\[
\left|\operatorname{ActiveRoles}(s)\cap C\right| < k
\]

Trong đó `s` là session, `C` là tập role xung đột và `k` là cardinality threshold. Đây là cách diễn đạt ràng buộc minh họa theo nghĩa “không được cùng kích hoạt `k` role trong tập”. Tùy thư viện/chuẩn, cấu trúc khai báo có thể khác; cần xác nhận semantics, đặc biệt khi áp role hierarchy.

### Ví dụ ba role

```text
C = {payment_preparer, payment_approver, treasury_releaser}
k = 2

Active={payment_preparer}               -> hợp lệ
Active={payment_approver}               -> hợp lệ
Active={treasury_releaser}              -> hợp lệ
Active={payment_preparer,payment_approver} -> không hợp lệ
Active={payment_preparer,report_viewer} -> hợp lệ nếu report_viewer không thuộc C
```

Nếu tổ chức muốn cho phép preparer và approver cùng active nhưng không cho **cả ba** cùng active, có thể khai `k=3` cho tập ba role. Tuy nhiên, lựa chọn này có thể **không đạt mục tiêu an toàn maker–checker**: một user vẫn có cả quyền tạo và duyệt trong cùng session. Cardinality phải xuất phát từ phân tích rủi ro nghiệp vụ, không chỉ từ số role trong tổ chức.

## 6. Phân biệt AssignedRoles và ActiveRoles

Một lỗi triển khai điển hình:

```text
AssignedRoles(Lan, tenant-A) = {preparer, approver}
ActiveRoles(session-1)       = {preparer}

API approve kiểm assignedRoles chứa approver -> ALLOW.
```

Nếu mục tiêu DSD là dùng **active roles** của session, API trên đã phá ràng buộc: dù approver **không được kích hoạt**, caller vẫn được dùng permission của approver.

Quyền hiệu lực của session phải được tính từ role active:

```text
SessionPermissions(s) =
  UNION Permissions(r) for r in ActiveRoles(s)
  sau khi áp role hierarchy và các ràng buộc policy tương ứng
```

**Chú ý:** `ActiveRoles(s)` phải là tập con hợp lệ của role được gán trong **đúng tenant** và không vi phạm DSD. Không dùng tất cả assigned role để hỏi PDP rồi chỉ hiển thị UI theo active role.

### UI role switcher không phải security boundary

Một menu “Đang làm việc với vai trò Preparer” chỉ có giá trị nếu:

1. Backend xác nhận user được gán role đó.
2. Backend kiểm DSD trước khi kích hoạt.
3. Session lưu active roles ở nguồn tin cậy.
4. PEP dùng **active role permissions** cho từng request.
5. Không có endpoint khác bỏ qua role activation và sử dụng assigned permissions.

Client gửi `activeRoles=["approver"]` không tự làm role đó active; backend phải xác minh và cập nhật trạng thái theo contract.

## 7. DSD ở phạm vi tenant

Lan có thể có role `payment_preparer` trong tenant A và `payment_approver` trong tenant B. Không được gộp hai role đó vào một tập quyền toàn hệ thống rồi áp trên mọi giao dịch.

```text
account-17 (Lan):
  tenant-A / tp-A-17 / assigned=[preparer, approver]
  tenant-B / tp-B-17 / assigned=[viewer]

session-A:
  tenant=A
  principal=tp-A-17
  active=[preparer]
```

Trong tenant B, role `approver` của A **không tồn tại như quyền khả dụng**. Nếu tenant A có xung đột DSD {preparer, approver}, constraint phải tham chiếu role definition/scope **của tenant A**, không so tên role do client tự gửi.

### Kiểm membership trước activation

Quy trình tối thiểu:

1. Authentication xác minh actor.
2. Resolve tenant và tenant principal active.
3. Tải role assignments hiện hành của principal trong tenant.
4. Tải DSD constraints áp dụng với tenant/resource/process scope.
5. Kiểm tập active roles đề xuất không vi phạm.
6. Ghi session role state được bảo vệ, version và audit.
7. PEP dùng session role state đó khi xác minh action/object.

Không suy effective tenant từ một header `X-Tenant-ID` tự khai. Cũng không cho session-A active role của B bằng việc thay tenant parameter trong URL.

## 8. Thiết kế role activation an toàn

Ví dụ API nội bộ:

```http
POST /api/tenants/tenant-A/session/active-roles
Authorization: Bearer <valid-session-token>
Content-Type: application/json

{"roleIds":["payment_preparer"]}
```

Đây chỉ là **yêu cầu đổi role active**, không tự xác nhận role đã được kích hoạt. Backend cần:

- Xác thực actor/session, tenant principal và trạng thái membership.
- Xác minh tất cả role yêu cầu đều được **assigned** đúng tenant và chưa revoke.
- Kiểm role hierarchy và các quyền hiệu lực liên quan.
- Kiểm mọi DSD constraints bằng **tập active roles sau thay đổi**, không chỉ từng role riêng.
- Đảm bảo session state được cập nhật nguyên tử, tránh hai request activation song song vượt ràng buộc.
- Ghi active role version/revision, expiry và audit theo policy.
- Khi constraint không thể tính do PDP/PIP lỗi, không tự cấp activation.

### Không kích hoạt role mới trước khi bỏ role cũ

Nếu session đang active `preparer` và muốn chuyển sang `approver`, một thao tác có thể **thay thế nguyên tử** tập active roles:

```text
before = {payment_preparer}
requested = {payment_approver}
after = {payment_approver}

Validate(after) -> commit after
```

Không thực hiện `add(approver)` rồi mới `remove(preparer)` trong hai thao tác độc lập nếu khoảng giữa làm đồng thời active hai role xung đột. Dùng compare-and-swap/session version hoặc transaction phù hợp để tránh lost update.

### Đổi role không xóa lịch sử workflow

Sau khi Lan đổi từ preparer sang approver, lịch sử `payment-P42.created_by=Lan` vẫn phải còn nguyên. Role switch **không xóa dấu vết maker** và không thể làm Lan đủ điều kiện tự duyệt P42.

## 9. DSD theo session và lịch sử giao dịch: giới hạn quan trọng nhất

Xét luồng:

```mermaid
sequenceDiagram
    participant L as Lan
    participant S1 as Session 1
    participant S2 as Session 2
    participant P as Payment P42
    L->>S1: Active payment_preparer
    S1->>P: Create P42 (maker=Lan)
    L->>S1: End session
    L->>S2: Active payment_approver
    S2->>P: Request approve P42
    Note over S2,P: DSD session có thể hợp lệ
    P-->>S2: Maker-checker policy phải DENY
```

Ở cả hai session, `ActiveRoles` không đồng thời chứa hai role xung đột. Vì vậy, **DSD chuẩn theo session chưa bị vi phạm**, nhưng quy tắc **maker ≠ checker** trên P42 sẽ bị vi phạm nếu hệ thống cho phép approve.

### Quy tắc giao dịch nên dựa trên ai?

Một policy mẫu:

```text
CanApprove(payment, actor) =
  HasActivePermission(actor.session, "payment:approve")
  AND PaymentTenantAndScopeAllowed
  AND payment.state == "SUBMITTED"
  AND payment.created_by_actor_id != actor.account_id
  AND payment.submitted_by_actor_id != actor.account_id
  AND RequiredApprovalsAndABACConditionsSatisfied
```

Đây là **lựa chọn nghiệp vụ minh họa**. Có tổ chức chỉ cấm người tạo; có tổ chức cấm cả người sửa, người chuẩn bị chứng từ hoặc bất kỳ người từng tham gia bước trước. Phải định nghĩa **tập role/action xung đột theo đối tượng và lịch sử**, thay vì tùy tiện lấy chỉ `created_by` nếu quy trình thực tế cần nhiều dấu vết hơn.

### Account, tenant principal và người thực sự hành động

Nếu Lan có hai tenant principals hoặc dùng delegated access, chỉ so `tenantPrincipalId` có thể không phát hiện cùng actor. Với maker–checker chống cùng người tự duyệt, thường cần lưu **actor identity đáng tin và tenant context** trong workflow, đồng thời xác định cách xử lý impersonation/delegation, service principal và shared accounts.

Không thể tự chứng minh “hai account là hai con người khác nhau” chỉ từ ID nếu hệ thống cho đăng ký nhiều tài khoản hoặc chia sẻ credential. Có thể cần quy trình identity governance, cấm shared account, kiểm delegation và audit theo yêu cầu tổ chức.

## 10. Phân loại SoD theo phạm vi áp dụng

| Loại kiểm soát | Ràng buộc | Dữ liệu phải lưu/kiểm |
| --- | --- | --- |
| **SSD assignment-level** | Không cấp đồng thời role xung đột | Role assignments + conflict policy |
| **DSD session-level** | Không active đồng thời role xung đột | Active session roles + constraints |
| **Action-level DSD** | Không thực thi một số action khi active capacity sai | Mapped action + session context |
| **Transaction-level / maker–checker** | Một actor không được làm hai bước xung đột trên cùng object | Creator/submitter/approver history |
| **Workflow-stage SoD** | Mỗi bước cần actor, role, bằng chứng phù hợp | Workflow state + step assignments |
| **Multi-party approval** | Cần đủ người duyệt độc lập trước release | Approval records, distinct identities, quorum |
| **Delegated/break-glass SoD** | Ngoại lệ phải được phê duyệt, giới hạn, kiểm toán | Approval, TTL, actor/impersonator |

**Ghi chú thuật ngữ:** các nhãn action-level, transaction-level và workflow-stage ở bảng là phân loại **thực hành kiến trúc** trong bài. Chúng không nhất thiết là các tập con được định nghĩa chính thức giống DSD session-level trong mọi tiêu chuẩn RBAC.

## 11. Role hierarchy và quyền hiệu lực

Một hệ thống RBAC có role hierarchy:

```text
finance_manager
    -> inherits payment_preparer
    -> inherits payment_approver
```

Nếu DSD chỉ kiểm **tên role active**:

```text
ActiveRoles(session) = {finance_manager}

Không có chữ "payment_preparer" hoặc "payment_approver"
trong ActiveRoles được lưu trực tiếp.
```

Nhưng role `finance_manager` có thể mang cả hai permission nhờ inheritance. Ràng buộc “không dùng hai chức năng xung đột trong cùng session” có thể bị phá nếu policy chỉ so cặp role trực tiếp mà không xét **effective roles/permissions**.

### Lựa chọn thiết kế an toàn

1. Định nghĩa role hierarchy/DSD semantics có ý thức: role tổ hợp nào được thừa kế permission xung đột?
2. Khi kích hoạt, kiểm tập **effective/authorized role closure** hoặc ràng buộc quyền nghiệp vụ tương ứng theo engine.
3. Không để một composite role vô tình trở thành đường bypass DSD.
4. Nếu role quản lý cần khả năng duyệt trong những trường hợp đặc biệt, tách action/policy exception rõ và không gắn tất cả permission trong một role mặc định.
5. Kiểm cả role assignment và role definition changes vì chỉ sửa một parent role có thể làm hàng trăm session vi phạm constraint.

**Không có quy tắc kỹ thuật chung** “mọi effective permission đều tương đương role activation”: một số RBAC engine tính hierarchy khác nhau. Cần viết test cho hành vi thực của implementation và đạt mục tiêu separation đã được duyệt.

## 12. Quan hệ giữa SoD, RBAC, ABAC và ReBAC

DSD thường được đặt trong RBAC, nhưng quyết định action thật còn phụ thuộc các chiều khác:

```text
subject:
  account_id = account-17
  tenant_principal_id = tp-A-17
  active_roles = [payment_approver]

action:
  payment:approve

resource:
  id = payment-P42
  tenant_id = tenant-A
  created_by_account_id = account-17
  state = SUBMITTED
  amount = 120000000

context:
  session_id = session-A-2
  authentication_strength = mfa
```

Ngay cả khi `payment_approver` là active role hợp lệ, P42 **phải bị từ chối** nếu policy cấm creator tự approve.

| Mô hình | Kiểm tra trong tình huống trên |
| --- | --- |
| Authentication | Actor có đúng identity/session không? |
| RBAC/DSD | Role approver có được gán và active mà không xung đột không? |
| ABAC | Payment state, amount, risk, mfa, region có thỏa không? |
| ReBAC/ACL | Approver có được phân công project/payment đó không? |
| Tenant isolation | Actor principal và payment thuộc đúng tenant không? |
| History-based SoD | Actor có tham gia maker/edit/submit trái policy không? |
| PDP/PEP | Có Permit cuối cùng và obligations trước commit không? |

**Không được coi `hasApproverRole=true` là đủ** để bypass role activation, object scope, maker–checker hoặc chính sách tenant.

## 13. Thiết kế state machine để bảo vệ maker–checker

Một workflow:

```mermaid
flowchart LR
    D["DRAFT"] -->|"payment:submit (maker)"| S["SUBMITTED"]
    S -->|"payment:approve (checker)"| A["APPROVED"]
    S -->|"payment:reject"| R["REJECTED"]
    R -->|"payment:revise"| D
    A -->|"payment:release (releaser)"| L["RELEASED"]
    A -->|"payment:cancel"| C["CANCELLED"]
```

Mỗi transition cần:

| Transition | Role/action | Điều kiện SoD trọng tâm |
| --- | --- | --- |
| Create → DRAFT | Active preparer + `payment:create` | Ghi maker actor đáng tin |
| DRAFT → SUBMITTED | Active preparer + `payment:submit` | Ghi submitter; không do client tự khai |
| SUBMITTED → APPROVED | Active approver + `payment:approve` | Checker khác maker/submitter theo policy |
| SUBMITTED → REJECTED | Active reviewer + `payment:reject` | Quyền object và lý do hợp lệ |
| APPROVED → RELEASED | Active releaser + `payment:release` | Có thể cấm releaser là approver |
| Any eligible → CANCELLED | `payment:cancel` | Scope, state, retention, approval |

Một workflow có thể yêu cầu **hai checker khác nhau** cho payment vượt ngưỡng, hoặc cấm chính người phê duyệt release. Đó là các ràng buộc **động theo amount, state, lịch sử actor và thời điểm**, cần quy định riêng.

### Không dùng session state thay lịch sử bền vững

`created_by`, `submitted_by` và approval history phải được ghi theo nguồn identity tin cậy, có version và audit. Không chỉ lưu `lastActiveRole` trong session: session hết hạn nhưng trách nhiệm nghiệp vụ không biến mất.

### Phê duyệt tự tạo qua nhiều bước

Nếu Lan tạo P42, Minh duyệt, sau đó Lan được cấp quyền release, policy có thể:

- Chấp nhận nếu chỉ yêu cầu maker khác checker.
- Hoặc từ chối nếu yêu cầu maker, checker và releaser là **ba actor khác nhau**.

Hai cấu hình đều có thể hợp lệ tùy nghiệp vụ. Điều bắt buộc là **policy được mô tả và kiểm tại đúng transition**, không suy thêm quyền từ trạng thái APPROVED.

## 14. Quorum, nhiều approver và distinctness

Một khoản thanh toán lớn có thể cần **hai approval độc lập**:

```text
payment: P99
requiredApprovalCount: 2
makerActor: Lan

approval-1: Minh
approval-2: Hoa

AllowedToRelease nếu:
  ít nhất 2 approval hợp lệ
  thuộc ít nhất 2 actor khác nhau
  không actor nào bị loại trừ bởi maker-checker policy
  approval chưa bị revoke/invalidated
  amount/version hiện hành vẫn phù hợp
```

**Hai record không đồng nghĩa hai người duyệt.** Minh nhấn approve hai lần, hoặc cùng account duyệt qua hai browser, không tạo hai approval độc lập.

### Quorum policy cần xác định rõ

- Tối thiểu bao nhiêu approver?
- Có yêu cầu reviewer thuộc **nhóm/role khác nhau** không?
- Có cấm checker của một bước đồng thời là releaser không?
- Approval có hết hạn hoặc mất hiệu lực khi payment được sửa không?
- Nếu amount đổi từ mức thấp lên cao, cần duyệt lại mấy người?
- Nếu approver bị revoke sau khi đã duyệt, approval cũ có còn hợp lệ?
- Có ngoại lệ break-glass không và ai phê duyệt ngoại lệ?

Tất cả các câu hỏi phải có **business policy** rõ; không tự bịa logic từ trường `approved=true`.

## 15. Đưa SoD vào PEP/PDP đúng ngữ cảnh

Luồng tổng thể:

```mermaid
flowchart TD
    A["Actor gửi payment:approve"] --> B["Authentication: identity/session"]
    B --> C["Resolve trusted tenant principal"]
    C --> D["Load session active roles + role constraints"]
    D --> E{"DSD session hợp lệ?"}
    E -- "Không" --> DENY["Không thực thi + audit"]
    E -- "Có" --> F["Load payment, creator, submitter, state, version"]
    F --> G["PDP evaluate: action + RBAC + object + ABAC + SoD history"]
    G --> H{"PERMIT và obligations hợp lệ?"}
    H -- "Không / lỗi" --> DENY
    H -- "Có" --> I["Conditional approval transaction"]
    I --> J{"State/actor/SoD còn hợp lệ tại commit?"}
    J -- "Không" --> RETRY["Abort/conflict, đánh giá lại"]
    J -- "Có" --> K["Ghi approval + state + audit/outbox"]
```

Một kiến trúc có thể tập trung toàn bộ kiểm tra vào PDP, hoặc kiểm session activation ở authentication/authorization service trước rồi policy maker–checker ở domain. Tuy nhiên:

- Mỗi điều kiện **phải được xác minh tại server**.
- Dữ liệu payment actor history phải đến từ DB/PIP có thẩm quyền.
- PEP chỉ thực thi khi nhận **Permit hợp lệ** và nghĩa vụ bắt buộc có thể thực thi.
- Không mặc định PDP timeout/invalid response thành Allow.
- Side effect cần transaction/conditional check, tránh kiểm đúng nhưng commit sai vì dữ liệu đổi.

### Input policy minh họa

```json
{
  "subject": {
    "actorId": "account-24",
    "tenantId": "tenant-A",
    "tenantPrincipalId": "tp-A-24",
    "activeRoleIds": ["payment_approver"],
    "roleStateVersion": 17
  },
  "action": "payment:approve",
  "resource": {
    "type": "payment",
    "id": "payment-P42",
    "tenantId": "tenant-A",
    "createdByActorId": "account-17",
    "submittedByActorId": "account-17",
    "state": "SUBMITTED",
    "amountMinorUnits": 120000000,
    "version": 8
  },
  "context": {
    "requestId": "req-821",
    "authenticationStrength": "mfa",
    "policyVersion": "payment-sod-v4"
  }
}
```

Đây là **JSON contract nội bộ minh họa**, không phải schema chung của mọi PDP/AuthZEN. Trường `activeRoleIds` được lấy từ **server session store**, không từ client; các trường `createdByActorId`, `state`, `amountMinorUnits` đến từ payment DB. Adapter PDP phải kiểm schema response thực của giao thức đang dùng.

## 16. Schema dữ liệu cho session role activation

Trong một ứng dụng RBAC, assigned roles và active roles phải có **nguồn dữ liệu tách biệt về ngữ nghĩa**. Ví dụ PostgreSQL rút gọn:

```sql
CREATE TABLE tenant_principals (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    account_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')
    ),
    entitlement_version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE tenant_roles (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    code TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN ('ACTIVE', 'DISABLED')
    ),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, code)
);

CREATE TABLE role_assignments (
    tenant_id UUID NOT NULL,
    principal_id UUID NOT NULL,
    role_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN ('ACTIVE', 'REVOKED')
    ),
    PRIMARY KEY (tenant_id, principal_id, role_id),
    FOREIGN KEY (tenant_id, principal_id)
      REFERENCES tenant_principals (tenant_id, id),
    FOREIGN KEY (tenant_id, role_id)
      REFERENCES tenant_roles (tenant_id, id)
);

CREATE TABLE authz_sessions (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    principal_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN ('ACTIVE', 'EXPIRED', 'REVOKED')
    ),
    role_state_version BIGINT NOT NULL DEFAULT 1,
    expires_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, principal_id)
      REFERENCES tenant_principals (tenant_id, id)
);

CREATE TABLE active_session_roles (
    tenant_id UUID NOT NULL,
    session_id UUID NOT NULL,
    role_id UUID NOT NULL,
    PRIMARY KEY (tenant_id, session_id, role_id),
    FOREIGN KEY (tenant_id, session_id)
      REFERENCES authz_sessions (tenant_id, id),
    FOREIGN KEY (tenant_id, role_id)
      REFERENCES tenant_roles (tenant_id, id)
);

CREATE TABLE dsd_conflict_sets (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    name TEXT NOT NULL,
    threshold SMALLINT NOT NULL CHECK (threshold >= 2),
    status TEXT NOT NULL CHECK (
      status IN ('ACTIVE', 'DISABLED')
    ),
    policy_version BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE dsd_conflict_members (
    tenant_id UUID NOT NULL,
    conflict_set_id UUID NOT NULL,
    role_id UUID NOT NULL,
    PRIMARY KEY (tenant_id, conflict_set_id, role_id),
    FOREIGN KEY (tenant_id, conflict_set_id)
      REFERENCES dsd_conflict_sets (tenant_id, id),
    FOREIGN KEY (tenant_id, role_id)
      REFERENCES tenant_roles (tenant_id, id)
);
```

**Đây là mô hình phục vụ học tập, không phải schema production hoàn chỉnh.** Nó chưa có identity provider mapping, role-permission table, session token binding, audit/outbox, approvals, policy-approval history hoặc constraint kiểm số member trong mỗi conflict set. Những bất biến không thể biểu diễn bằng FK đơn giản phải được thực thi bằng service/transaction/triggers và test.

### Vì sao phải có active session table?

Role assignment trả lời “principal được **quyền lựa chọn** role nào”; `active_session_roles` trả lời “phiên này **đang thực thi** với role nào”. Chỉ bảng role assignment sẽ không đủ chứng minh DSD được áp dụng. Ngược lại, active role row phải được kiểm là subset của assignment hiện hành; schema không tự ngăn một admin/bug chèn role chưa được gán.

### Phạm vi session

Trong schema mẫu, session được key theo `(tenant_id,id)`. Một hệ thống có thể dùng một login session toàn account và nhiều tenant sub-session, nhưng phải bảo đảm **active role state và effective tenant** không lẫn. Tùy chính sách có thể có ràng buộc liên phiên bổ sung; **DSD chuẩn theo session không tự áp dụng cho mọi session của cùng account**.

## 17. Kiểm role conflict trước khi commit activation

Cho session `S42` thuộc tenant A, yêu cầu active role set = {`payment_preparer`}. Ràng buộc DSD có thể được đánh giá bằng:

```text
for each enabled conflictSet in tenant:
    activeWithinSet =
      count(distinct proposedEffectiveRoles intersect conflictSet.roles)

    if activeWithinSet >= conflictSet.threshold:
        REJECT activation

ACCEPT chỉ khi:
    principal active;
    session active, chưa hết hạn;
    tất cả proposed roles được assigned và active;
    không vi phạm hierarchy/policy;
    DSD constraint có phiên bản hợp lệ;
    update session role set thành công nguyên tử.
```

Một truy vấn minh họa **để phát hiện tập xung đột**, giả sử role IDs đầu vào đã được service validate:

```sql
WITH proposed_roles AS (
  SELECT DISTINCT unnest(:proposed_role_ids::uuid[]) AS role_id
),
violations AS (
  SELECT
    c.id AS conflict_set_id,
    COUNT(DISTINCT p.role_id) AS active_count,
    c.threshold
  FROM dsd_conflict_sets AS c
  JOIN dsd_conflict_members AS m
    ON m.tenant_id = c.tenant_id
   AND m.conflict_set_id = c.id
  JOIN proposed_roles AS p
    ON p.role_id = m.role_id
  WHERE c.tenant_id = :effective_tenant_id
    AND c.status = 'ACTIVE'
  GROUP BY c.id, c.threshold
  HAVING COUNT(DISTINCT p.role_id) >= c.threshold
)
SELECT * FROM violations;
```

**Ý nghĩa:** truy vấn trả các conflict set vi phạm; một kết quả rỗng chỉ chứng minh **không vi phạm các set được truy vấn**, chứ không chứng minh proposed roles đều được gán, principal active, role hierarchy đã xử lý hay policy không lỗi.

### Vấn đề role hierarchy

Nếu `proposed_role_ids` chỉ gồm direct roles nhưng role manager kế thừa cả preparer/approver, truy vấn trên có thể bỏ sót xung đột. Cần dùng **effective role closure** hoặc công cụ policy có hỗ trợ hierarchy/DSD tương ứng, và kiểm thử composite roles có quyền xung đột.

### Race condition khi hai activation chạy đồng thời

```text
Request 1: activate preparer
Request 2: activate approver

Cả hai đọc ActiveRoles={}
Cả hai kiểm một role -> đều hợp lệ
Cả hai thêm role
Final ActiveRoles={preparer, approver} -> vi phạm DSD.
```

Giải pháp: serialize thay đổi theo **session ID**, ví dụ `SELECT ... FOR UPDATE` trên hàng `authz_sessions` trong transaction, tải lại current roles, kiểm proposed set, rồi **replace toàn bộ active roles** và tăng `role_state_version`. Nếu dùng distributed session store, cần compare-and-swap/atomic script tương đương.

## 18. Giao dịch thay active roles có điều kiện

Một luồng transaction ở database:

```sql
BEGIN;

-- Khóa hàng session, không để hai activation cùng ghi đè.
SELECT principal_id, status, role_state_version, expires_at
FROM authz_sessions
WHERE tenant_id = :tenant_id
  AND id = :session_id
FOR UPDATE;

-- Trong cùng transaction/service:
-- 1. Xác minh session/principal active và chưa hết hạn.
-- 2. Xác minh proposed roles đều có ACTIVE role assignment.
-- 3. Tính effective role closure và kiểm toàn bộ DSD constraints.
-- 4. Xác minh policy_version/freshness; nếu không chứng minh được thì ROLLBACK.

DELETE FROM active_session_roles
WHERE tenant_id = :tenant_id
  AND session_id = :session_id;

-- INSERT các role ID đã được validate, bằng statement tham số hóa.
-- Không dùng raw role names/tên SQL từ request.

UPDATE authz_sessions
SET role_state_version = role_state_version + 1
WHERE tenant_id = :tenant_id
  AND id = :session_id
  AND role_state_version = :expected_role_state_version;

-- Nếu affected rows != 1 hoặc bất kỳ điều kiện nào fail:
-- ROLLBACK, không trả thành công.
COMMIT;
```

Đây là **khung quy trình**, không phải SQL có thể chạy nguyên trạng vì bước validate và INSERT còn phải được triển khai; không được copy rồi coi đã an toàn. Trạng thái active roles phải được cập nhật như một đơn vị logic, đồng thời ghi audit/outbox bắt buộc trong transaction hoặc cơ chế tương đương.

**Lưu ý isolation:** khóa session tránh race giữa các activation của cùng session, nhưng nếu role assignment/policy bị sửa đồng thời ở transaction khác, phải có cơ chế entitlement version, khóa thích hợp, hoặc revalidation tại điểm sử dụng quyền theo SLA. Không được coi role-state version là phiên bản của **mọi** nguồn authorization.

## 19. SQL dữ liệu payment và approval history

Để bảo vệ **maker–checker qua nhiều session**, cần lưu actor lịch sử bền vững trên resource:

```sql
CREATE TABLE payments (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    created_by_account_id UUID NOT NULL,
    submitted_by_account_id UUID,
    amount_minor_units BIGINT NOT NULL,
    state TEXT NOT NULL CHECK (
      state IN (
        'DRAFT', 'SUBMITTED', 'APPROVED',
        'REJECTED', 'RELEASED', 'CANCELLED'
      )
    ),
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE payment_approvals (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    payment_id UUID NOT NULL,
    approver_account_id UUID NOT NULL,
    approver_tenant_principal_id UUID NOT NULL,
    decision TEXT NOT NULL CHECK (
      decision IN ('APPROVED', 'REJECTED')
    ),
    payment_version BIGINT NOT NULL,
    policy_version TEXT NOT NULL,
    approved_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, payment_id)
      REFERENCES payments (tenant_id, id)
);

-- Một actor chỉ có một quyết định hợp lệ trong một vòng duyệt
-- là ví dụ business constraint; khi hỗ trợ nhiều vòng/phê duyệt lại,
-- cần thêm approval_round, trạng thái hiệu lực hoặc version.
```

Trường `created_by_account_id` và `submitted_by_account_id` phải được set từ **actor đã xác thực** ở lúc tạo/gửi, không lấy client body. Cần một mapping identity nội bộ ổn định; nếu identity/account có thể bị merge, tách hoặc delete, cần quy trình bảo toàn audit identity và SoD.

### Vì sao lưu cả account và tenant principal?

`approver_tenant_principal_id` giúp kiểm role/action scope tenant; `approver_account_id` giúp so maker–checker theo actor nội bộ xuyên session. Nếu hệ thống cho **impersonation**, log còn cần ghi **impersonating actor** và **effective principal** để chống người tự phê duyệt bằng danh nghĩa user khác. Việc định nghĩa “người thực sự khác nhau” có thể cần kiểm soát identity governance ngoài các cột trên.

## 20. Conditional approve ngăn tự duyệt và lost update

Giả sử một bước approve yêu cầu:

- Payment đang `SUBMITTED`.
- Actor đã xác thực có active `payment_approver` và permission `payment:approve` đúng tenant/object.
- Actor **khác** `created_by_account_id` và `submitted_by_account_id`.
- Amount, approval conditions và context thỏa policy.
- Resource chưa đổi sau evaluation.

SQL write guard minh họa:

```sql
UPDATE payments
SET state = 'APPROVED',
    version = version + 1
WHERE tenant_id = :effective_tenant_id
  AND id = :payment_id
  AND state = 'SUBMITTED'
  AND version = :expected_version
  AND created_by_account_id <> :verified_actor_account_id
  AND (
    submitted_by_account_id IS NULL
    OR submitted_by_account_id <> :verified_actor_account_id
  )
RETURNING id, state, version;
```

**Quan trọng:** câu SQL này chỉ áp một phần bất biến **workflow + maker–checker** tại lúc ghi. Nó **không tự kiểm** role active, DSD session, project membership, approval count, owner, amount threshold hay PDP decision. Các điều kiện đó phải được kiểm ở lớp policy và bảo vệ nhất quán tại commit.

### Một transaction cho approval

Trong workflow yêu cầu **một checker**:

1. Tải `payments` bằng `(tenant_id,id)`, khóa hàng hoặc dùng version fencing phù hợp.
2. Kiểm lại role activation, action permission, resource scope và maker–checker bằng dữ liệu có thẩm quyền.
3. Chỉ nếu đủ quyền, cập nhật state có điều kiện.
4. Ghi `payment_approvals` và audit/outbox **cùng transaction** với state change.
5. Trả thành công **sau commit**, không trước.

Trong workflow yêu cầu **hai checker**, bước approve lần đầu **không được** đặt state `APPROVED` ngay. Phải ghi approval riêng, tính số approver distinct hợp lệ, rồi chỉ chuyển state khi đủ quorum theo policy. Khi payment amount/version thay đổi, các approval trước đó có thể bị invalidated theo quy tắc đã duyệt.

### Hai checker cùng approve đồng thời

Nếu hai request cùng đọc “đã có 1 approval” rồi cùng chèn approval thứ hai, hệ thống có thể đếm sai, duplicate hoặc chuyển state hai lần. Để kiểm đúng:

- Khóa payment/workflow row khi nhận approval; hoặc dùng transaction isolation/serializable với retry được kiểm soát.
- Có unique constraint theo **tenant, payment, approval round, actor** cho approval hợp lệ nếu nghiệp vụ yêu cầu.
- Đếm **distinct actor identity** của các approval valid, không đếm các lần click hoặc record retry.
- Dùng idempotency key với scope tenant/payment/action/actor.
- Recheck maker/submitter/previous approvers và version ngay trước khi ghi.
- Với webhook/worker không đồng bộ, bảo vệ thứ tự và kết quả commit như các request đồng bộ.

## 21. TypeScript: tính role activation và action permission

Các hàm sau là **pseudocode có type**, diễn giải kiểm tra ở server, không phải API thực có sẵn:

```ts
type AuthenticatedActor = {
  accountId: string;
  issuer: string;
  sessionId: string;
};

type RoleContext = {
  tenantId: string;
  principalId: string;
  sessionId: string;
  activeRoleIds: readonly string[];
  roleStateVersion: number;
  entitlementVersion: number;
};

type ConflictSet = {
  roleIds: readonly string[];
  threshold: number;
  policyVersion: string;
};

function assertDsdConstraints(
  activeEffectiveRoleIds: readonly string[],
  constraints: readonly ConflictSet[]
): void {
  const active = new Set(activeEffectiveRoleIds);
  for (const conflict of constraints) {
    if (!Number.isInteger(conflict.threshold) ||
        conflict.threshold < 2 ||
        conflict.threshold > new Set(conflict.roleIds).size) {
      throw new ConfigurationError("Invalid DSD constraint");
    }
    const conflicting = new Set(conflict.roleIds);
    let count = 0;
    for (const roleId of active) {
      if (conflicting.has(roleId)) count++;
    }
    if (count >= conflict.threshold) {
      throw new ForbiddenError("Conflicting active roles");
    }
  }
}

async function changeActiveRoles(
  actor: AuthenticatedActor,
  requestedTenantId: string,
  requestedRoleIds: readonly string[]
): Promise<RoleContext> {
  const tenantId = parseTenantId(requestedTenantId);
  const roleIds = validateRequestedRoleIds(requestedRoleIds);

  // Transaction bảo đảm không có hai activation đồng thời vượt constraint.
  return sessionStore.transactionForUpdate(
    { sessionId: actor.sessionId, tenantId },
    async tx => {
      const principal = await tx.principals.findActive({
        actorAccountId: actor.accountId, tenantId
      });
      if (!principal) throw new ForbiddenError();
      const session = await tx.sessions.findActiveOwnedByActor({
        sessionId: actor.sessionId,
        actorAccountId: actor.accountId,
        principalId: principal.id,
        tenantId
      });
      if (!session) throw new ForbiddenError();

      const assigned = await tx.roles.findCurrentAssignments({
        tenantId, principalId: principal.id
      });
      requireSubset(roleIds, assigned);

      const effectiveRoles = await tx.roles.expandEffectiveRoles({
        tenantId, directActiveRoleIds: roleIds
      });
      const constraints = await tx.policy.getCurrentDsdConstraints({
        tenantId, principalId: principal.id
      });
      assertDsdConstraints(effectiveRoles, constraints);

      const updated = await tx.sessions.replaceActiveRolesIfCurrent({
        sessionId: session.id,
        tenantId,
        expectedRoleStateVersion: session.roleStateVersion,
        activeRoleIds: roleIds
      });
      if (!updated) throw new ConflictError();

      await tx.audit.insertRoleActivation({
        actorAccountId: actor.accountId,
        tenantId,
        sessionId: session.id,
        activeRoleIds: roleIds,
        result: "ACTIVATED"
      });
      return updated;
    }
  );
}
```

**Giới hạn kỹ thuật:** `transactionForUpdate`, `requireSubset`, `expandEffectiveRoles` và các repository method là interface giả định. Production phải xử lý actor/principal không tồn tại, rollback, policy change cạnh tranh và session/token freshness; `getCurrentDsdConstraints` phải trả dữ liệu đã được xác thực và có version. Việc return `updated` chỉ an toàn nếu transaction đã thực sự commit.

### Chỉ dùng active roles cho permission

Một PEP không được:

```ts
// SAI khi DSD dựa trên role activation:
const permissions = await roleStore.permissionsForAllAssignedRoles(principal);
```

Thay vào đó, phải dùng tập **effective permissions từ active roles hợp lệ** và vẫn kiểm object/tenant/context:

```text
SessionEffectivePermissions =
  Permissions(ValidatedActiveRoles)

CanPerformAction =
  SessionEffectivePermissions includes requestedAction
  AND TenantAndObjectScopeAllowed
  AND WorkflowSoDAllowed
  AND ABACAndContextConditionsAllowed
```

## 22. TypeScript: PEP bảo vệ approve đúng người

Ví dụ endpoint phê duyệt payment:

```ts
type Decision =
  | { effect: "PERMIT"; obligations?: unknown[] }
  | { effect: "DENY" | "NOT_APPLICABLE" }
  | { effect: "INDETERMINATE"; reason?: string };

async function approvePayment(req: Request, res: Response) {
  const actor = await authentication.requireVerifiedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const paymentId = parsePaymentId(req.params.paymentId);

  const principal = await tenantPrincipals.findActive({
    actorAccountId: actor.accountId, tenantId
  });
  if (!principal) throw new ForbiddenError();

  const sessionRoles = await sessions.findCurrentRolesForActor({
    actor,
    tenantId,
    principalId: principal.id
  });
  if (!sessionRoles) throw new ForbiddenError();

  const activeStateValid = await dsdPolicy.validateSessionRoleState({
    principal, sessionRoles, tenantId
  });
  if (!activeStateValid) throw new ForbiddenError();

  const payment = await payments.findOne({ tenantId, paymentId });
  if (!payment) throw new NotFoundError();

  // Kiểm lịch sử actor ngay cả khi session chỉ active approver.
  if (payment.createdByAccountId === actor.accountId ||
      payment.submittedByAccountId === actor.accountId) {
    throw new ForbiddenError();
  }

  let decision: Decision;
  try {
    const raw: unknown = await pdp.evaluate({
      subject: {
        accountId: actor.accountId,
        tenantId,
        tenantPrincipalId: principal.id,
        activeRoleIds: sessionRoles.activeRoleIds
      },
      action: "payment:approve",
      resource: {
        type: "payment",
        id: payment.id,
        tenantId: payment.tenantId,
        state: payment.state,
        amountMinorUnits: payment.amountMinorUnits,
        createdByAccountId: payment.createdByAccountId,
        submittedByAccountId: payment.submittedByAccountId,
        version: payment.version
      },
      context: {
        requestId: req.id,
        roleStateVersion: sessionRoles.roleStateVersion
      }
    });
    decision = parseValidatedDecision(raw);
  } catch (error) {
    await audit.recordPdpUnavailable({
      requestId: req.id, tenantId, paymentId, actorId: actor.accountId
    });
    throw new ServiceUnavailableError();
  }

  if (decision.effect === "INDETERMINATE") {
    throw new ServiceUnavailableError();
  }
  if (decision.effect !== "PERMIT") throw new ForbiddenError();

  const requiredObligations =
    obligationEnforcer.validate(decision.obligations);
  await obligationEnforcer.verifyPrerequisites(requiredObligations);

  const result = await paymentWorkflow.approveIfStillAuthorized({
    tenantId, paymentId,
    actorAccountId: actor.accountId,
    approverPrincipalId: principal.id,
    expectedVersion: payment.version,
    expectedRoleStateVersion: sessionRoles.roleStateVersion,
    obligations: requiredObligations,
    requestId: req.id
  });
  if (!result) throw new ConflictError();
  return res.status(200).json({
    paymentId: result.id,
    state: result.state,
    version: result.version
  });
}
```

**Đây là ví dụ kiến trúc, không phải code production chạy ngay.** Hàm `approveIfStillAuthorized` phải revalidate **maker–checker, payment state, amount, tenant, active role/session, membership, policy và những nghĩa vụ bắt buộc** tại commit hoặc bằng cơ chế nhất quán thích hợp. Việc kiểm `createdBy` ở đầu handler chỉ là precheck, **không thay thế transactional invariant**.

Khi PDP trả Permit dựa trên snapshot, session role có thể bị revoke hoặc payment bị sửa trước commit. Dùng `expectedVersion` cho payment **chưa đủ** nếu role/membership/DSD policy sống trong bảng/service khác. Cần version fencing, transaction lock, recheck hoặc consistency contract có chứng cứ.

### Không tin `approverId` client gửi

```json
{
  "paymentId": "P42",
  "approverId": "account-24",
  "approved": true
}
```

Backend **không lấy approver identity từ body** để kiểm SoD hay ghi lịch sử. Actor là người sở hữu credential đã xác thực; delegation phải có chứng cứ rõ, không thể được hợp thức hóa bằng một chuỗi ID tự khai.

## 23. Rego minh họa điều kiện approval

Ví dụ **Rego v1** cho phép một approver đang active thực hiện `payment:approve` nếu thuộc đúng tenant và không phải maker/submitter. `input` phải do PEP/PIP server đáng tin xây dựng:

```rego
package payments.approval

import rego.v1

default allow := false

valid_tenant if {
  input.subject.membership_active == true
  input.subject.tenant_id == input.resource.tenant_id
}

approver_role_active if {
  input.context.session_roles_verified == true
  input.context.dsd_session_valid == true
  some i
  input.subject.active_roles[i] == "payment_approver"
}

distinct_checker if {
  is_string(input.subject.account_id)
  is_string(input.resource.created_by_account_id)
  is_string(input.resource.submitted_by_account_id)
  input.subject.account_id != input.resource.created_by_account_id
  input.subject.account_id != input.resource.submitted_by_account_id
}

allow if {
  input.action == "payment:approve"
  valid_tenant
  approver_role_active
  distinct_checker
  input.resource.state == "SUBMITTED"
  input.context.authn_strength == "mfa"
  input.context.object_scope_allowed == true
}
```

**Giới hạn:** mẫu cố ý đơn giản, chưa kiểm role permission catalog, amount/quorum, legal hold, policy version, conflicting delegation, approval history hoặc multi-stage approvals. Nó mô tả điều kiện bool để giảng dạy, không phải policy đủ dùng ở production. `session_roles_verified` và `dsd_session_valid` phải được **server xác minh** từ session/role store đáng tin; nếu client tự đặt `true`, policy mất ý nghĩa.

**Rego trả `allow=false` khi không match**, nhưng adapter PDP/PEP còn phải phân biệt lỗi engine, timeout, input thiếu, malformed response và xử lý **fail closed** đúng contract. Không lấy `false`/`undefined` tự động làm câu trả lời về lý do từ chối mà không có telemetry.

## 24. Quy tắc SoD cho chức năng quản trị quyền

Maker–checker không chỉ áp dụng tiền. Các thao tác **cấp role, thay policy và thay cấu hình bảo mật** cũng có rủi ro tự phê duyệt:

| Tác vụ | Maker | Checker | Ràng buộc gợi ý |
| --- | --- | --- | --- |
| Đề xuất cấp role admin | Security operator | Security approver độc lập | Người đề xuất không tự duyệt |
| Đề xuất policy `allow` rộng hơn | Policy editor | Policy reviewer | Không tự publish thay đổi tăng quyền |
| Thay cấu hình MFA | Identity admin | Change approver | Xác minh impact và rollback |
| Cấp API credential đặc quyền | Credential operator | Credential approver | Không tự cấp rồi sử dụng |
| Thêm member vào team đặc quyền | Team manager | Privileged-team reviewer | Ngăn thêm chính mình trái policy |
| Duyệt refund | Refund operator | Refund reviewer | Actor khác người tạo refund |

### Không dùng quyền role admin để bypass SoD

Một policy nguy hiểm:

```ts
// SAI nếu admin vẫn bị ràng buộc maker–checker.
if (roles.includes("admin")) return allow();
if (request.createdBy !== actor.id) return allow();
```

Thao tác privileged phải có action-specific policy, SoD, tenant/object scope và approval. Nếu tổ chức có **break-glass**, đó là **đường ngoại lệ riêng**, không phải một dòng `admin => allow all`.

### Đường vòng qua role assignment

Nếu actor có thể tự cấp `payment_approver` hoặc tắt DSD constraint, mọi kiểm soát session/approval đều có thể bị phá. Vì vậy, quản trị role/permission/DSD policy cũng cần:

- Action riêng (`role:assign`, `policy:publish`, `dsd_constraint:update`).
- Phân quyền target/tenant và grantable role scope.
- SoD/approval cho thay đổi tăng đặc quyền.
- Audit actor, trước/sau, policy version, hiệu lực.
- Không cho self-grant hoặc tự duyệt thay đổi của chính mình khi policy cấm.

## 25. Impersonation, delegation và session khác nhau

### Impersonation

Một nhân viên hỗ trợ có thể được ủy quyền thao tác **thay mặt** khách hàng. Nếu chỉ ghi `effective_user=customer`, hệ thống có thể quên rằng actor thật là nhân viên hỗ trợ và cho actor ấy tự approve một giao dịch mình đã tạo.

Nên lưu:

```text
authenticatedActorId = support-account-17
effectivePrincipalId = customer-tp-A-24
delegationId = approved-delegation-9
tenantId = tenant-A
action = payment:approve
```

Tùy policy, một approval hợp lệ có thể yêu cầu **actor thực** khác maker, **effective subject** có quyền approver, và delegation cho phép action đó. Không tự coi impersonation là đổi danh tính lịch sử maker.

### Delegation

Người duyệt đi vắng có thể ủy quyền cho người khác. Delegation phải có:

- Principal ủy quyền và nhận ủy quyền đã xác thực.
- Tenant, object/process scope, action, thời hạn.
- Khả năng cấp quyền ủy quyền hợp lệ; không ủy quyền vượt grantable scope.
- Kiểm maker–checker theo actor/effective subject đúng nghiệp vụ.
- Giới hạn chuỗi ủy quyền, chống vòng lặp và self-delegation nếu policy cấm.
- Audit cả actor, delegator, delegatee và lý do.

**Một giấy ủy quyền không tự được phép xóa lịch sử** maker/submitter hay cho hai role xung đột active trong cùng session.

### Nhiều session trên cùng account

Một user có thể mở hai tab, hai thiết bị hoặc nhiều token. DSD session-level thông thường áp **riêng cho từng session**; nếu tổ chức cần chống active conflicting roles trên **mọi session đồng thời của một account**, đó là một constraint mạnh hơn cần thiết kế **cross-session activation coordination** (khóa theo account/tenant, version, cleanup session hết hạn). Kể cả vậy, nó vẫn **không thay thế lịch sử giao dịch**: user có thể lần lượt tạo rồi duyệt.

## 26. Service principal, queue worker và SoD

Payment approval thường do human actor thực hiện, nhưng worker có thể xử lý request bất đồng bộ:

```text
API:
  actor = account-24
  tenantPrincipal = tp-A-24
  action = payment:approve
  payment = P42

Queue:
  ApprovedCommand {paymentId, initiatorAccountId, tenantId, ...}

Worker:
  executor = payment-worker-service
  requestedOnBehalfOf = account-24
```

Nếu worker có DB credential rộng và tự điền `checker=payment-worker`, nó có thể bỏ qua kiểm actor ≠ maker. Kiểm soát:

1. API xác thực actor và check quyền request, tạo job có provenance đáng tin.
2. Queue/message có bảo vệ producer identity, tenant và integrity, không tin payload do client tự gửi.
3. Worker xác thực service identity **và** initiator/effective principal.
4. Trước side effect, worker recheck permission, DSD/SoD, resource state, history và expiry theo chính sách.
5. Ghi approval bằng **actor đã khởi xướng hợp lệ**, không phải tên service chung, đồng thời audit executor.
6. Chỉ chuyển state trong transaction/conditional update và bảo đảm idempotency khi retry.

### Job chờ lâu

Một approval job được queue ở t1 nhưng user bị revoke role ở t2 trước khi worker chạy. Nếu policy yêu cầu quyền phải còn tại execution, job phải bị chặn. Nếu hệ thống dùng signed approval authorization có thời hạn, phải định nghĩa semantics và revocation rõ; **không dùng một queue message như Permit vĩnh viễn**.

## 27. Break-glass: ngoại lệ có kiểm soát

Trong tình huống khẩn cấp, tổ chức có thể cần hành động ngay cả khi phân tách nhiệm vụ bình thường khó đáp ứng. Nhưng “break-glass” phải là **một quy trình bảo mật riêng**, không phải môi trường bỏ toàn bộ SoD.

Một thiết kế có thể yêu cầu:

- Actor đã xác thực mạnh, có quyền yêu cầu break-glass.
- Lý do nghiệp vụ, incident/ticket ID và scope cụ thể.
- TTL ngắn; chỉ một số action và tenant/resource được phép.
- Phê duyệt trước hoặc giám sát/hậu kiểm đặc biệt theo mức rủi ro.
- Audit bất biến, cảnh báo security và quyền truy cập log bị hạn chế.
- Tự động kết thúc quyền sau TTL; không để role đặc quyền tồn tại vô thời hạn.

**Không đưa `if (isAdmin || emergency) allow()` vào mọi endpoint** nếu `emergency` là cờ từ client. Policy cần nguồn xác thực, ranh giới và bằng chứng ngoại lệ.

### Break-glass không xóa nghĩa vụ pháp lý

Một exception có thể cho phép xử lý vận hành nhưng không tự cho phép xóa audit, bỏ yêu cầu dữ liệu nhạy cảm hoặc làm thay đổi lịch sử actor. Nếu nghiệp vụ buộc phải thực hiện giao dịch có xung đột SoD, hệ thống cần ghi lại **exception type, người quyết định, phạm vi, thời điểm và kết quả**, rồi chuyển qua review/hậu kiểm theo policy.

## 28. Cache, policy version và thu hồi role

Một cached `PERMIT` có thể còn tồn tại sau khi user đổi active role:

```text
t1: Session active approver, PDP Permit payment:approve.
t2: Session chuyển sang preparer.
t3: API dùng cached Permit của approver để approve P42.
```

Điều này phá DSD theo session nếu cache không ràng buộc **role state hiện hành**.

Khóa authorization cache có thể cần:

```text
actor + tenantPrincipal + tenant + sessionId
  + activeRoleStateVersion + entitlementVersion
  + action + resourceId + resourceVersion
  + workflowHistoryVersion + policyVersion
  + relevantContext
```

Đây là các chiều cần cân nhắc, không phải một công thức đủ cho mọi hệ thống. Approval history, role hierarchy, risk score, revocation và group membership có thể ở các nguồn khác; cache TTL/invalidation phải đáp ứng SLA.

### Không dùng positive decision sau role switch

- Role activation/deactivation cần tăng version và invalidate permissions/decision cache.
- Role revoke hoặc tenant membership revoke cần làm session không còn dùng quyền stale.
- DSD policy mới áp dụng phải có cách xử lý các session đã active role tổ hợp nay trở nên bất hợp lệ.
- Một cached `DENY` quá lâu có thể gây false denial sau cấp quyền; cần freshness cho cả deny.
- Với action nhạy cảm, nên cân nhắc re-evaluation ngay trước commit.

### Auth token chứa roles

JWT chứa danh sách assigned roles lúc phát có thể **không phản ánh role activation hoặc revocation hiện hành**. Nếu kiến trúc dùng token snapshot, phải có short TTL, phiên bản/session validation hoặc token exchange/refresh khi role switch. Không tự sửa claim token ở frontend để “active approver”.

## 29. Audit DSD và maker–checker

Audit phải cho biết ai thực sự làm gì và **kiểm soát nào đã được thực thi**:

```json
{
  "eventType": "payment_authorization_evaluated",
  "requestId": "req-821",
  "actorAccountId": "account-17",
  "tenantPrincipalId": "tp-A-17",
  "tenantId": "tenant-A",
  "sessionId": "session-A-2",
  "activeRoleStateVersion": 17,
  "action": "payment:approve",
  "resourceId": "payment-P42",
  "resourceVersion": 8,
  "makerActorId": "account-17",
  "policyVersion": "payment-sod-v4",
  "decision": "DENY",
  "reasonCode": "MAKER_CHECKER_CONFLICT",
  "enforcementOutcome": "NOT_EXECUTED"
}
```

Đây là **event nội bộ minh họa**; không phải schema bắt buộc. Đối với event role activation nên có **actor, tenant, session, old/new active roles, constraint/policy version, result**. Đối với approval cần actor/effective subject, maker/submitter, approval round, object version, quyết định và commit outcome.

### Phân biệt ba lớp sự kiện

1. **Policy decision:** PDP cho phép, từ chối hay không thể đánh giá.
2. **Workflow enforcement:** trạng thái payment/approval records thực sự có thay đổi không.
3. **Role-state mutation:** những role nào được kích hoạt/thu hồi trong session khi đó.

Một log `DENY` không chứng minh an toàn nếu approval đã được insert hoặc payment đã được release. Test và giám sát phải kiểm **side effect thực tế**.

### Quyền riêng tư và audit integrity

Audit maker/checker chứa thông tin hành vi nhân viên và giao dịch nhạy cảm. Chỉ log dữ liệu tối thiểu cần thiết, bảo vệ truy cập, retention, đồng bộ đồng hồ, chống sửa/xóa ngoài thẩm quyền. Không log access token, session cookie, khóa MFA, nội dung hồ sơ tài chính không cần thiết.

## 30. Các lỗi triển khai thường gặp

**1. Nhầm SSD với DSD.** Cấm gán hai role mặc dù policy chỉ cần cấm kích hoạt đồng thời, hoặc cho gán đôi nhưng không kiểm activation.

**2. Tính permission từ assigned roles.** User chỉ active preparer vẫn được gọi `payment:approve` vì role approver được gán.

**3. DSD chỉ ở giao diện.** Dropdown role chuyển màu nhưng API không xác minh session active roles.

**4. DSD chỉ kiểm từng role riêng.** Hai activation đồng thời thêm hai role xung đột vì không kiểm **tập proposed roles cuối cùng**.

**5. Không xét hierarchy/composite roles.** Role manager thừa kế cả permission create/approve rồi vượt conflict set.

**6. Coi DSD session ngăn tự duyệt qua hai session.** Actor tạo P42 ở session preparer và duyệt ở session approver khác.

**7. So maker bằng tenant principal chưa đủ.** Actor cùng account sử dụng delegation/impersonation hoặc danh tính khác không được xem xét theo policy.

**8. Tin `createdBy` hoặc `approverId` trong body.** Client tự khai người tạo hoặc người duyệt để né maker–checker.

**9. Chỉ kiểm role, không kiểm tenant/object.** Approver A duyệt payment B hoặc payment ngoài project scope.

**10. Bỏ điều kiện state.** Approve tài liệu chưa submit, đã release hoặc đã cancel.

**11. Không kiểm transaction version.** Payment đổi amount sau Permit nhưng approval cũ vẫn được dùng.

**12. Đếm approvals thay vì distinct actors.** Một người duyệt hai lần thành quorum hai người.

**13. Worker dùng service identity như checker.** Người khởi xướng tự duyệt thông qua queue/worker đặc quyền rộng.

**14. Cho admin bypass vô điều kiện.** Role admin tự publish policy, tự gán role hoặc duyệt giao dịch mình đề xuất.

**15. Session/cache stale sau role switch.** Cached Permit approver vẫn còn khi session active preparer.

**16. Thiếu kiểm lỗi PDP/PIP.** Timeout hoặc role policy không match trở thành mặc định Allow.

**17. Không phân quyền thay DSD policy.** Người bị ràng buộc tự sửa conflict set để duyệt giao dịch.

**18. Break-glass không có audit/TTL.** Một cờ emergency từ client xóa mọi ranh giới.

**19. Hệ thống chỉ log kết quả HTTP.** Không biết role state, maker/checker và side effect lúc commit.

**20. Chỉ kiểm luồng REST.** GraphQL, RPC, batch import, cron hoặc worker còn đường gọi trực tiếp use case mà không kiểm SoD.

## 31. Ma trận kiểm thử Dynamic separation of duties

Thiết lập:

- Tenant A có Lan (`account-17`, `tp-A-17`), Minh (`account-24`, `tp-A-24`), Hoa (`account-31`, `tp-A-31`).
- Lan được **gán** hai role `payment_preparer` và `payment_approver` nhưng bị ràng buộc DSD **không được active cùng lúc**.
- Minh được gán và active approver, có quyền phê duyệt trên project A1; Hoa được gán releaser.
- Tenant B có role assignments và payments riêng; Lan không có quyền duyệt B.
- `P42` ở A, creator/submitter Lan, `SUBMITTED`, version 8.
- `P43` ở A, creator Minh, `SUBMITTED`, version 3.
- `P44` ở A, creator Hoa, `DRAFT`; `PB1` thuộc tenant B.
- Có thể mô phỏng hai session, role inheritance, PDP/PIP timeout, account revoke, cache stale và các request phê duyệt đồng thời.

| Ca | Điều kiện / hành động | Kỳ vọng |
| --- | --- | --- |
| 1 | Lan được **assigned** cả preparer và approver dưới policy DSD | Assignment có thể hợp lệ; không đồng nghĩa đồng thời active |
| 2 | Lan yêu cầu active chỉ preparer | Permit activation nếu role được gán và các constraint thỏa |
| 3 | Lan yêu cầu active chỉ approver | Permit activation nếu role được gán và các constraint thỏa |
| 4 | Lan yêu cầu active cả preparer và approver một session | Reject, không lưu tổ hợp xung đột |
| 5 | Session active preparer gọi `payment:approve` | Deny dù assigned approver |
| 6 | Session active approver gọi `payment:create` | Deny nếu preparer không active và action không được cấp qua role khác |
| 7 | Lan dùng UI gửi `activeRoles=["approver"]` nhưng server chưa activate | Không có quyền approver nhờ payload |
| 8 | Client tự chèn role ID chưa assigned | Reject role activation |
| 9 | Actor bị suspend nhưng active role row còn | Không Permit hành động |
| 10 | Session hết hạn có active role | Không dùng role đó để authorize |
| 11 | Hai activation đồng thời thêm hai role xung đột | Không có final state vi phạm; transaction/CAS chặn |
| 12 | Hai activation đồng thời với cùng role-state version | Một request conflict hoặc có thứ tự hợp lệ |
| 13 | Role manager thừa kế preparer và approver | Test phát hiện/áp policy hiệu lực, không bypass DSD |
| 14 | Policy conflict set đổi khi session đang active | Session phải được re-evaluate/invalidate theo policy rollout |
| 15 | Role assignment approver bị revoke nhưng session còn active | Không còn quyền approver theo SLA |
| 16 | Chuyển tenant A→B khi giữ active role A | B không nhận quyền A |
| 17 | Role tên “approver” ở B có permission khác A | Dùng catalog/assignment B đúng scope |
| 18 | DSD validator timeout | Không tự cho kích hoạt role |
| 19 | DSD validator trả conflict set sai schema | Reject/indeterminate, không Permit |
| 20 | Session 1 Lan active preparer, tạo P42 | Ghi creator account Lan ở resource/audit |
| 21 | Session 2 Lan active approver, duyệt P42 | **Deny do maker–checker**, dù DSD session hợp lệ |
| 22 | Session 2 Lan duyệt P43 do Minh tạo | Có thể Permit nếu role/action/ACL/ABAC và SoD khác thỏa |
| 23 | Minh duyệt P42 với approver role active | Có thể Permit khi project scope, state và obligations hợp lệ |
| 24 | Minh có approver role assigned nhưng không active | Deny theo role activation |
| 25 | Minh là checker nhưng payment ở project ngoài scope | Deny object authorization |
| 26 | Minh gọi approve `PB1` ở tenant B | Deny cross-tenant |
| 27 | Minh gọi approve `P44` còn DRAFT | Deny vì sai state |
| 28 | Client giả `createdBy=Minh` để Lan duyệt P42 | Không thay lịch sử maker từ DB |
| 29 | Client giả `approverId=Minh` nhưng Lan gửi request | Server dùng Lan từ authentication |
| 30 | Impersonator là maker, effective principal khác | Policy actor/effective principal vẫn chặn tự duyệt trái phép |
| 31 | Delegation approver ngoài tenant hoặc hết hạn | Deny, không suy quyền từ chuỗi tự khai |
| 32 | User cùng account có hai tenant principal | Kiểm cùng actor và tenant scope theo SoD policy |
| 33 | Hai account có cùng người sử dụng thực tế theo tín hiệu quản trị | Đánh giá identity governance theo policy; không khẳng định tự chứng minh từ ID |
| 34 | Payment P42 đổi amount sau precheck trước commit | Version guard abort/re-evaluate |
| 35 | Payment đổi `SUBMITTED → CANCELLED` trước approve | Không approve object đã cancel |
| 36 | Session role bị revoke sau PDP Permit trước DB write | Recheck/fence theo consistency SLA, không dùng Permit cũ |
| 37 | Creator bị chỉnh bởi client trong PATCH payment | Không đổi creator qua action update thường |
| 38 | Submitter Lan khác creator Minh, Lan định duyệt | Deny nếu policy cấm cả submitter |
| 39 | Checker từng sửa nội dung payment trước đó | Deny nếu policy loại editor lịch sử |
| 40 | Quorum 2, Minh gửi approve hai lần | Chỉ tính 1 distinct actor; retry idempotent |
| 41 | Quorum 2, Minh và Hoa duyệt hợp lệ | Đủ 2 distinct actors nếu role/scope phù hợp |
| 42 | Quorum 2, Minh và một phiên khác cũng là Minh | Không đạt quorum |
| 43 | Quorum 2, approval thứ nhất hết hạn hoặc invalidated | Không đếm vào quorum |
| 44 | Payment sửa amount sau 1 approval | Invalidate/re-evaluate approval theo policy |
| 45 | Hai checker đồng thời ghi approval | Không duplicate hoặc chuyển state sai |
| 46 | Releaser cũng là maker với policy 3-person SoD | Không release trái ràng buộc |
| 47 | GraphQL mutation approve gọi thẳng use case | Cùng policy như REST, không bypass |
| 48 | gRPC nội bộ approve nhưng không có user delegation | Không tự dùng service admin để duyệt |
| 49 | WebSocket message approve khi role đã deactivated | Deny theo active role hiện hành |
| 50 | Worker chạy approval job của user đã mất role | Recheck/deny theo chính sách |
| 51 | Queue message tự khai `initiator=Minh` | Không tin thông tin từ producer không được xác thực |
| 52 | Creator chuyển ownership sang Minh trước khi tự duyệt | Maker history không đổi; vẫn Deny Lan |
| 53 | Lan tự gán role approver khi chưa có grantable scope | Deny self-escalation, assignment không đổi |
| 54 | Lan tự sửa DSD conflict set để kích hoạt cả hai role | Deny nếu thiếu policy-management permission và approval |
| 55 | Break-glass thiếu ticket/TTL/approval | Deny, không mặc định emergency flag |
| 56 | Break-glass được duyệt cho đúng action/resource | Theo explicit exception, audit và thời hạn |
| 57 | Role-state cache chứa Permit approver sau role switch | Không tái sử dụng |
| 58 | Cache Permit tenant A được dùng cho B | Không tái sử dụng |
| 59 | PDP trả Deny hoặc NotApplicable | Không approval/queue side effect |
| 60 | PDP timeout hoặc response malformed | Fail closed, lỗi phù hợp, không side effect |
| 61 | PIP không trả created_by bắt buộc | Không mặc định maker khác checker |
| 62 | DSD rule mới chưa có policy ở PDP | No-match không được coi Permit |
| 63 | Actor cố duyệt qua bulk endpoint nhiều payment | Kiểm từng payment/history và action |
| 64 | Approval API trả lỗi sau khi DB đã ghi | Test phát hiện side effect trái phép |
| 65 | Audit thiếu actor thực hoặc active role version | Phát hiện thiếu bằng chứng quyết định |
| 66 | Search/list cho reviewer hiển thị payment ngoài scope | Object collection filtering không rò metadata |

### Phương pháp kiểm thử có giá trị thực tế

Đối với mỗi ca, không dừng ở HTTP response. Hãy kiểm:

- **Role-state store:** tập active roles trước/sau, session status và version.
- **Role assignments/policy:** không bị sửa trái thẩm quyền, conflict sets còn hiệu lực.
- **Payment DB:** state, created_by, submitted_by, version và amount.
- **Approval table:** distinct approvers, approval round, status và bằng chứng approval.
- **Queue/outbox:** không có job phát tiền hoặc gửi thông báo khi Deny.
- **Artifact/notification:** không có lệnh thanh toán được release khi policy chưa thỏa.
- **Cache:** không còn Permit cũ sau role switch, revoke, policy version mới.
- **Audit:** đủ actor thực, effective principal, tenant, action, decision và enforcement outcome.

## 32. Property-based invariants và kiểm thử cạnh tranh

Các bất biến giúp test nhiều tổ hợp role và workflow thay vì chỉ vài ví dụ:

```text
Invariant 1 — Session DSD:
  for each session s and conflict set (C, k):
    |EffectiveActiveRoles(s) ∩ C| < k
  hoặc session bị vô hiệu hóa/không có Permit.

Invariant 2 — Activation scope:
  ActiveRoles(s) ⊆ AssignedRoles(principal, tenant)
  và principal/session/tenant còn hợp lệ.

Invariant 3 — Active, không chỉ assigned:
  HasAssignedRole(approver) AND NOT ActiveRole(approver)
  => không tự cấp payment:approve qua role đó.

Invariant 4 — Maker–checker:
  actorAccountId == payment.createdByActorId
  => cannot approve cùng payment nếu policy cấm self-approval.

Invariant 5 — Submitter–checker:
  actorAccountId == payment.submittedByActorId
  => cannot approve theo policy cấm người submit tự duyệt.

Invariant 6 — Tenant/object:
  payment.tenant != effectiveTenant
  hoặc actor không có quyền object
  => không Permit payment:approve.

Invariant 7 — Workflow:
  payment.state != SUBMITTED
  => approve không chuyển payment sang APPROVED.

Invariant 8 — Quorum:
  Approved(payment)
  => distinct qualified checker count >= required count
     trên approval round/version hiện hành.

Invariant 9 — Concurrency:
  Concurrent activation/approval
  => cuối transaction không có role conflict, duplicate checker,
     lost update hoặc unapproved release.

Invariant 10 — Fail closed:
  PDP/PIP/DSD/session verification không đáng tin
  => protected side effects == 0.
```

### Kiểm thử đồng thời nên cố tình tạo interleavings

Ví dụ test:

```text
Activation:
  T1 đọc active={}
  T2 đọc active={}
  T1 muốn add preparer
  T2 muốn add approver
  Kỳ vọng không bao giờ commit cả hai role trong cùng session.

Approval:
  T1 đọc P42 version=8
  T2 sửa amount P42, version=9
  T1 cố approve bằng policy tính trên version=8
  Kỳ vọng abort/re-evaluate; không approve dữ liệu mới bằng decision cũ.

Quorum:
  T1/T2 cùng là Minh trên hai session
  cùng nhấn approve P42
  Kỳ vọng chỉ một identity được tính trong quorum.
```

Nên dùng transaction isolation phù hợp, concurrency barriers, idempotency test và fault injection để quan sát **final database state**. Một test chỉ kỳ vọng một trong hai request trả `409` không đủ nếu vẫn có side effect từ cả hai.

## 33. Bài tập tình huống 1: cấu hình “chọn role đang hoạt động”

Một hệ thống có:

```text
AssignedRoles(Lan) = {payment_preparer, payment_approver}
Session.activeRole = "payment_preparer"

Mọi API middleware:
  permissions = getPermissions(AssignedRoles(Lan))
  if action in permissions: ALLOW
```

Hãy trả lời:

1. **DSD đã được thực thi chưa?** Chưa, vì middleware cấp permission theo **assigned roles** chứ không theo **active roles**.
2. **Nếu UI ẩn nút Approve thì an toàn không?** Không. Lan vẫn có thể gọi trực tiếp API approve.
3. **Nếu Lan đổi UI active role sang approver rồi duyệt P42 mình đã tạo?** DSD có thể hợp lệ trong session mới, nhưng **maker–checker theo P42 phải chặn**.
4. **Nếu có thêm role manager kế thừa cả hai permission?** Phải kiểm role hierarchy và ràng buộc quyền hiệu lực, không chỉ direct role IDs.
5. **Nếu role switch xảy ra đồng thời từ hai tab?** Cần atomic replacement/CAS để final active roles không xung đột.
6. **Nếu token chứa assigned roles lúc đăng nhập?** Token không thể là bằng chứng active role hiện hành trừ khi kiến trúc có token/session-bound role activation và freshness phù hợp.

### Thiết kế thay thế

```text
AuthenticatedActor
  -> TrustedTenantPrincipal
  -> Session.ActiveRoles (server verified)
  -> ValidateDSD/RoleHierarchy
  -> EffectivePermissions(active roles)
  -> PEP/PDP for requested action + object + context
  -> MakerChecker/WorkflowHistory
  -> Conditional side effect / audit
```

Với chức năng tạo payment và phê duyệt, **đừng dùng một action `payment:manage` quá rộng** khiến session chỉ active preparer vẫn có quyền approve vì role khác thừa kế action đó.

## 34. Bài tập tình huống 2: hai lần phê duyệt, một người

Một workflow yêu cầu 2 checker để duyệt `payment-P99` có số tiền cao:

```ts
async function approve(req, payment) {
  if (!req.user.roles.includes("approver")) throw new ForbiddenError();
  await db.approvals.insert({
    paymentId: payment.id,
    approverId: req.body.approverId
  });
  const count = await db.approvals.count({ paymentId: payment.id });
  if (count >= 2) await db.payments.setApproved(payment.id);
}
```

Hãy chỉ ra các vấn đề:

1. Dùng `req.user.roles` có thể là **assigned roles**, không phải active role đã qua DSD.
2. `approverId` do client tự khai: một user có thể **giả làm hai người**.
3. Không so actor với maker/submitter đã được lưu.
4. Không kiểm tenant, payment scope, membership hoặc action `payment:approve`.
5. Không kiểm state/version/amount; approval có thể áp trên payment đã đổi.
6. Đếm record thay vì **distinct actors**, cùng account approve hai lần là đủ.
7. Không xác định approval round/status; approval cũ có thể vẫn được đếm sau khi reject/revise.
8. Không có transaction/lock: hai request song song có thể chèn và đổi state sai.
9. Không có idempotency, audit, approval expiry hoặc policy version.
10. Không kiểm các đường qua GraphQL/gRPC/worker hoặc delegation.
11. Nếu write thành công nhưng trả HTTP lỗi, hệ thống có thể làm lại và tạo duplicate.

### Hướng thiết kế

```text
Approve(P99, actor):
  verify authenticated actor, tenant principal and session active approver;
  check DSD constraints and action permission;
  load P99 from authoritative DB by tenant+ID;
  check amount, state, ACL, maker/submitter history;
  check actor not already approved this round;
  validate obligations/MFA/approval scope;
  transaction lock payment/version;
  insert unique approval for verified actor and current round;
  count distinct, qualified, unrevoked approvers;
  set APPROVED only if current quorum policy fulfilled;
  atomically audit/outbox; commit.
```

Nếu một approver từng duyệt nhưng rút approval, policy phải định nghĩa cách update/quorum; không đếm record đã revoked. Nếu actor bị thu hồi quyền sau khi phê duyệt, tổ chức cần định nghĩa approval trước đó còn hiệu lực hay phải duyệt lại.

## 35. Checklist triển khai Dynamic separation of duties

- Đã phân biệt **assigned role, active role, session, action permission** và nguồn cấp quyền thực tế chưa?
- Đã phân biệt **SSD assignment constraint**, **DSD session constraint** và **maker–checker theo giao dịch** chưa?
- Conflict set và cardinality có được giải thích rõ, kiểm trên proposed **effective active roles** không?
- Role hierarchy/composite roles có thể vô tình mang permission xung đột không?
- Tất cả role activation/deactivation có được server kiểm và ghi **nguyên tử**, chặn race giữa hai tab/session không?
- Principal, active roles và constraint có gắn tenant, session, policy version, entitlement version và revocation không?
- PEP có dùng **active role permissions**, không chỉ assigned role hoặc UI role không?
- Có ràng buộc action → resource → context đúng tenant/object, không dựa vào tên role để bypass ABAC/ACL không?
- Maker/submitter/editor history có được ghi từ **authenticated actor**, không từ request body, và lưu bền vững qua nhiều session không?
- Quy tắc maker–checker có nêu rõ ai bị loại trừ: creator, submitter, editor, owner hay previous approver không?
- Approval/quorum có đếm **distinct qualified actors** trên đúng payment version/round không?
- Việc đổi amount/state sau approval có invalidation/reapproval theo chính sách không?
- Conditional write/transaction có kiểm state, version, role/membership freshness và SoD ở commit không?
- GraphQL, RPC, WebSocket, queue worker, import và scheduled job có cùng policy như REST không?
- Impersonation, delegation và service principal có ghi actor thật/effective subject và kiểm quyền trên action không?
- API sửa role, DSD constraint, SoD policy hoặc approval workflow có quyền đặc biệt và review tăng quyền không?
- Break-glass có action riêng, scope, TTL, approval hoặc hậu kiểm, audit và rollback không?
- Cache/token/session có invalidation hoặc kiểm version sau role switch, revoke và policy rollout không?
- PDP/PIP, session store, approval store lỗi hoặc thiếu dữ liệu bắt buộc có **fail closed** không?
- Audit có ghi active role state, maker/checker, tenant, payment version, decision và enforcement outcome không?
- Đã kiểm thử hai session cùng actor, hai tab activation, role hierarchy, quorum duplicate, TOCTOU và side effect sau Deny chưa?

## Tổng kết

**Dynamic separation of duties (DSD)** trong RBAC giới hạn **những role xung đột được kích hoạt đồng thời trong một session**. DSD cho phép một principal **được gán** nhiều role để luân phiên công việc nhưng buộc hệ thống xác thực tập **active roles** và chỉ sử dụng quyền của role đang active. Tuy nhiên, **DSD session-level không tự ngăn một actor tạo giao dịch ở session này rồi tự duyệt ở session khác**. Muốn đạt kiểm soát maker–checker, phải lưu creator/submitter/approval history từ actor đáng tin và kiểm **transaction-level SoD** tại đúng bước nghiệp vụ, kể cả khi role switch, impersonation, worker hoặc dữ liệu đổi đồng thời.

Một thiết kế an toàn phối hợp **authentication, tenant principal, RBAC/DSD, ABAC, quyền object/ACL, workflow state, policy maker–checker và PEP tại server**; kết hợp **transaction, version/consistency safeguards, fail closed, audit và negative tests có kiểm side effect**. Mục tiêu cuối là **không để một người tự hợp thức hóa hành động có xung đột lợi ích**, đồng thời bảo đảm **least privilege, deny by default và tenant isolation** trên mọi đường thực thi.
