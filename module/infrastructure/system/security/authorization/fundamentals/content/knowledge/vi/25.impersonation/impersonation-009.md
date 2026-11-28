# Không ẩn danh impersonation: luôn giữ dấu vết người thao tác thực

Một nhân viên hỗ trợ tên Minh được cấp quyền mở phiên **impersonation** để kiểm tra lỗi mà Lan gặp trong tenant A. Khi Minh xem tài liệu của Lan, ứng dụng có thể cần hiển thị dữ liệu theo quyền của Lan. Tuy nhiên, nếu log chỉ ghi `actor=Lan`, thông báo hệ thống hiện “Lan đã sửa tài liệu”, và cơ sở dữ liệu lưu `updated_by=Lan` khi Minh thực sự là người nhấn nút, hệ thống đã **che giấu danh tính người thao tác thật**. Điều này gây khó khăn cho truy vết sự cố, giải trình trách nhiệm và phát hiện lạm dụng quyền hỗ trợ.

Nguyên tắc **không ẩn danh impersonation** yêu cầu hệ thống **duy trì và bảo vệ bằng chứng về actor thực sự** trong mọi bước của phiên giả lập/đóng vai, đồng thời phân biệt actor với **effective principal** (chủ thể mà tác vụ đang được thực hiện dưới ngữ cảnh của họ). Giao diện, chính sách phân quyền, audit, dữ liệu thay đổi, message queue và service downstream không được xóa hoặc tráo hai danh tính này. **Impersonation không đồng nghĩa cho phép mạo danh không để lại dấu vết.**

Bài thuộc chương **Impersonation** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Người học áp dụng mô hình **subject – action – resource – context**, phân biệt xác thực với cấp quyền, kết hợp RBAC/ABAC, quyền theo object/tenant, thực thi tại server, quản lý chính sách và kiểm thử các lỗ hổng vượt quyền cũng như sai lệch audit.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **không ẩn danh impersonation** là gì và tại sao không được coi actor thực và người dùng được impersonate là cùng một danh tính.
- Phân biệt `authenticated actor`, `effective principal`, `target user`, `tenant principal`, `initiator`, `executor` và `impersonation session`.
- Thiết kế authorization cho hành động bắt đầu/kết thúc impersonation, phạm vi xem/sửa và các thao tác nhạy cảm.
- Truyền provenance của actor xuyên API, RPC, job, queue, database, storage, audit, notification và công cụ hỗ trợ.
- Thiết kế **audit không thể bị làm sai lệch dễ dàng**, ghi cả actor và effective subject nhưng vẫn tuân thủ minimization, bảo vệ dữ liệu cá nhân.
- Phân biệt quyền user được impersonate, quyền thật của nhân viên hỗ trợ và các giới hạn policy/SoD không được vượt.
- Xử lý token/session, đổi tenant, đăng xuất/thu hồi, MFA, step-up và thời hạn phiên impersonation.
- Phát hiện cross-tenant BOLA/IDOR, identity spoofing, confused deputy, self-approval, false attribution và log tampering.
- Triển khai mẫu TypeScript/SQL và xây ma trận kiểm thử cả **authorization decision lẫn side effect/audit**.

## 2. Bài toán: hai danh tính, một yêu cầu

Một request trong phiên impersonation:

```text
Authenticated actor:
  accountId = support-minh
  principalId = support-tp-A-11

Effective user / target:
  accountId = customer-lan
  principalId = customer-tp-A-17

Impersonation session:
  id = imp-238
  purpose = investigate-ticket-704
  approvedScope = document:read
  tenantId = tenant-A
  expiresAt = ...

Action:
  document:read

Resource:
  document = doc-A-42
  tenantId = tenant-A
```

Để quyết định Permit, server không chỉ hỏi “Lan có quyền xem D42 không?” mà còn phải hỏi “**Minh có quyền impersonate Lan trong tenant A, với action đọc D42, qua phiên imp-238 còn hợp lệ hay không?**”.

Sau khi thực thi, audit phải chỉ rõ:

```text
performedBy = support-minh
effectivePrincipal = customer-tp-A-17
impersonationSessionId = imp-238
action = document:read
resource = doc-A-42
decision = PERMIT
enforcement = DATA_RETURNED_TO_SUPPORT
```

Không được giản lược thành `performedBy=customer-lan`. Người dùng có thể được xem một thông báo về phiên hỗ trợ theo policy, nhưng dù thông báo đó bị trì hoãn hoặc không hiển thị cho lý do hợp lệ, **audit nội bộ vẫn phải lưu danh tính actor thực**.

## 3. Impersonation và ẩn danh: không phải cùng một khái niệm

| Thuật ngữ | Mô tả | Tác động lên accountability |
| --- | --- | --- |
| **Impersonation** | Actor được ủy quyền làm việc dưới ngữ cảnh principal khác, với giới hạn | Bắt buộc phân biệt actor và effective principal |
| **Delegation** | Một bên trao thẩm quyền cụ thể cho bên khác | Cần lưu delegator/delegatee, nguồn grant và actor |
| **Account switching** | User đổi sang tài khoản/tenant mà họ **thực sự kiểm soát** | Vẫn phải xác minh mỗi identity/session |
| **Pseudonymization** | Dùng ID thay tên/email thật trong log | Có thể bảo vệ quyền riêng tư nếu ID vẫn truy vết được bởi người có quyền |
| **Anonymization** | Loại bỏ khả năng liên kết với một cá nhân theo tiêu chuẩn áp dụng | Không phù hợp nếu khiến audit không thể truy actor chịu trách nhiệm |
| **Shared account** | Nhiều người dùng chung credential | Làm suy giảm khả năng quy trách nhiệm, không phải thiết kế impersonation tốt |
| **Service account** | Identity của workload tự động | Không được che actor/initiator khi service làm thay user |

**Không ẩn danh** không có nghĩa công khai tên, email hoặc IP của nhân viên hỗ trợ với mọi user và mọi log viewer. Có thể dùng `actorId` nội bộ hoặc mã tham chiếu, nhưng hệ thống phải có cơ chế **kiểm soát quyền để xác định actor thực khi điều tra**.

### Accountability không đồng nghĩa đảm bảo danh tính ngoài đời

Một audit record liên kết `actorId=support-minh` với session/token đáng tin giúp giải trình. Nhưng nếu tổ chức cho dùng shared credential, tài khoản bị chiếm quyền hoặc không kiểm danh tính đầu vào, bản ghi **không thể tự chứng minh chắc chắn con người thực đã bấm nút**. Authentication mạnh, session integrity, device control và quản trị identity là tiền đề.

## 4. Các lớp danh tính cần giữ tách biệt

| Trường | Vai trò | Lấy từ đâu? |
| --- | --- | --- |
| `actorId` | Account/người thực sự thực hiện request | Session/token đã được xác minh |
| `actorTenantPrincipalId` | Tư cách của actor trong tenant có liên quan | Membership/identity store đáng tin |
| `effectiveAccountId` | Account được impersonate | Phiên impersonation đã được server cấp |
| `effectiveTenantPrincipalId` | Chủ thể dùng để đánh giá quyền dữ liệu của target | Principal mapping đã xác minh |
| `impersonationSessionId` | Phiên hỗ trợ cụ thể, có nguồn approval | Impersonation session store |
| `initiatorId` | Người khởi xướng job/workflow | Request hoặc job canonical có provenance |
| `executorServiceId` | Workload chạy công việc ở thời điểm sau | mTLS/workload identity |
| `delegationId` | Bằng chứng thẩm quyền được trao (nếu có) | Delegation service/source of truth |
| `tenantId` | Tenant hiệu lực đã xác minh | Trusted tenant resolution |
| `requestId` / `traceId` | Liên kết các bước truy vết | Server/gateway phát và bảo vệ theo contract |

Một workflow có thể có **ba vai trò khác nhau**: Minh là actor/initiator, Lan là effective principal, `export-worker` là executor. Cả ba không được ghi đè nhau thành một trường `userId` duy nhất.

### Không suy actor từ effective principal

Nếu backend chỉ có helper `getCurrentUser()` trả Lan trong phiên impersonation, một codepath có thể dùng Lan cho cả authorization và audit. Nên cung cấp API tường minh:

```ts
const actor = context.authenticatedActor;
const effective = context.effectivePrincipal;
const impersonation = context.impersonationSession;
```

Các interface ở đây mang tính minh họa; mục tiêu là **tránh mọi tầng tự suy “current user” mang ý nghĩa nào**.

## 5. Vì sao không được ghi đè `actorId` thành target user?

Khi một nhân viên hỗ trợ thao tác:

- **Audit sai:** ghi “Lan cập nhật” dù Minh làm.
- **Maker–checker sai:** Minh tạo yêu cầu qua impersonation rồi tự duyệt dưới role thật, nhưng lịch sử maker bị gán sang Lan.
- **Thông báo sai:** người dùng/tổ chức nhận “Bạn đã thực hiện giao dịch” dù có hành động hỗ trợ.
- **Điều tra sai:** không biết ai đọc tài liệu bí mật khi xảy ra sự cố.
- **Thu hồi sai:** revoke phiên support nhưng job đã queue chỉ lưu `userId=Lan` nên vẫn chạy.
- **Quy trách nhiệm sai:** không phân biệt hành vi của khách hàng và nhân viên nội bộ.
- **Kiểm soát tenant sai:** service dùng role global của support, hoặc quyền target, ngoài phạm vi phiên được duyệt.
- **Tuân thủ sai:** không chứng minh được ai phê duyệt, ai tạo thay đổi hoặc ai làm theo quyền break-glass.

Không thể khắc phục đầy đủ bằng việc chỉ thêm một dòng “Support login” ở đầu phiên. Cần **liên kết actor với từng request/action/side effect**, hoặc ít nhất có provenance chain chắc chắn từ session tới mọi event.

## 6. Chuỗi chứng cứ từ authentication đến action

```mermaid
flowchart TD
    A["Minh đăng nhập bằng identity thật"] --> B["Authentication xác minh session + MFA"]
    B --> C["Check quyền impersonation:begin"]
    C --> D["Phê duyệt mục đích, target, tenant, scope, TTL"]
    D --> E["Tạo phiên imp-238, lưu actor + target"]
    E --> F["Request API mang session reference đáng tin"]
    F --> G["PEP: action trên object + impersonation guard"]
    G --> H{"PERMIT hợp lệ?"}
    H -- "Không" --> I["DENY + audit actor/target"]
    H -- "Có" --> J["Enforcement đúng scope"]
    J --> K["Audit: actor thật + effective principal + imp-238"]
```

Các bước **có thể được gộp** trong kiến trúc cụ thể, nhưng không được bỏ các ranh giới:

1. Actor thật được xác thực.
2. Actor thật có quyền khởi tạo impersonation.
3. Target/tenant/scope và session được xác minh.
4. Mỗi action trong phiên được phân quyền theo **cả hai phía**.
5. Side effect và audit giữ provenance, không giả làm target.

### Tách decision và enforcement

Một PDP có thể trả `PERMIT` nhưng DB update thất bại hoặc không có dữ liệu. Audit phải phân biệt **authorization decision** và **thao tác thực tế đã xảy ra**. Ngược lại, nếu PDP trả `DENY` nhưng job vẫn được enqueue, hệ thống vẫn có lỗi enforcement dù log ghi Deny.

## 7. Không phải mọi impersonation đều được phép hành động thay target

Một số sản phẩm hỗ trợ **read-only view-as** để hỗ trợ chẩn đoán. Một số khác có chế độ **act-as** với action giới hạn. Không nên dùng một cờ `impersonating=true` cho cả hai.

| Chế độ | Ý nghĩa | Chính sách tối thiểu |
| --- | --- | --- |
| **View-as / read-only** | Xem trải nghiệm/dữ liệu có quyền của target | Actor được phép xem; không sửa dữ liệu |
| **Act-as limited** | Thao tác một tập action đã duyệt dưới target | Action allowlist, object/tenant scope và audit |
| **Support break-glass** | Vượt một số giới hạn bình thường theo sự cố | Step-up/approval, TTL, monitoring, review |
| **Delegated action** | Dùng quyền được ủy quyền hợp lệ | Grant cụ thể, expiry, provenance, SoD |
| **Account owner switching** | Người dùng đổi context sang identity mình kiểm soát | Authentication/tenant principal đúng, không khai actor giả |

**Giới hạn hai phía:** một action impersonated có thể cần:

```text
PERMIT =
  ActorAuthenticated
  AND ActorCanImpersonate(Target, Tenant, Purpose)
  AND ImpersonationSessionActive
  AND ActionAllowedByImpersonationScope
  AND TargetWouldBeAllowed(Action, Resource)
  AND TenantAndObjectPoliciesSatisfied
  AND ContextAndSoDPoliciesSatisfied
  AND RequiredObligationsSatisfied
```

Đây là **một policy mẫu an toàn theo dạng giao quyền không tăng đặc quyền**. Nếu sản phẩm có chế độ hỗ trợ **không dựa trên quyền của target** (ví dụ security incident action), phải định nghĩa explicit privileged operation với policy và audit riêng; không âm thầm thêm `OR support_is_admin` vào điều kiện trên.

## 8. Action riêng để bắt đầu, dùng và kết thúc impersonation

| Action | Ý nghĩa | Bề mặt kiểm soát |
| --- | --- | --- |
| `impersonation:begin` | Bắt đầu phiên impersonation | Actor role, target, tenant, reason, approval |
| `impersonation:view` | Dùng chế độ view-as | Read-only allowlist, field/tenant constraints |
| `impersonation:act` | Thực thi action được phép trong phiên | Object/action và scope được duyệt |
| `impersonation:end` | Kết thúc phiên của chính mình | Actor/session identity và revoke |
| `impersonation:terminate_any` | Security/admin kết thúc phiên khác | Quyền đặc biệt, audit |
| `impersonation:inspect` | Xem lịch sử/session | Need-to-know, privacy safeguards |
| `impersonation:approve` | Duyệt yêu cầu nhạy cảm | SoD, độc lập với người đề xuất |

Những tên action là **gợi ý thiết kế**, không phải chuẩn duy nhất. Quyền `support:read_ticket` không tự cấp `impersonation:begin`; quyền `impersonation:begin` cũng không có nghĩa được `payment:approve` hoặc `role:assign` của target.

### Scope của phiên

```json
{
  "impersonationSessionId": "imp-238",
  "actorId": "support-minh",
  "effectiveAccountId": "customer-lan",
  "tenantId": "tenant-A",
  "mode": "VIEW_AS",
  "allowedActions": ["document:read", "profile:read"],
  "purposeTicket": "TICKET-704",
  "requiresStepUp": true,
  "state": "ACTIVE"
}
```

Đây là cấu trúc minh họa và **không bao gồm mọi field sản xuất** như expiry/approval/grant revision. Bản ghi phải nằm ở nguồn tin cậy, không để client tự chọn `actorId` hoặc mở rộng `allowedActions`.

## 9. Tenant principal và quyền cấp object vẫn quan trọng

Support Minh có thể có role `support_agent` trong tenant quản trị, còn Lan là user của tenant A. Không được tự động cho Minh truy cập mọi tenant vì có role support chung.

```text
Authenticated actor = support-minh
Target identity = customer-lan
Target principal at tenant-A = tp-A-17
Resource = document doc-A-42, tenant-A
Support scope = ticket TICKET-704, tenant-A, document:read
```

Khi đọc D42:

1. Xác thực actor/support session.
2. Resolve target identity và **tenant principal** Lan trong A.
3. Kiểm Minh được impersonate Lan **tại A** với đúng phạm vi.
4. Load D42 theo tenant A từ resource DB.
5. Kiểm quyền đọc object theo role/ACL/ReBAC/ABAC và context đã xác minh.
6. Thực thi field projection/obligations, audit cả actor Minh lẫn target Lan.

Một route `/tenants/B/documents/doc-B-9` không được sử dụng `imp-238` của A, kể cả Lan có tài khoản ở B. Nếu cần hỗ trợ B, phải có session/authorization scope riêng theo policy.

### Cùng tenant chưa đủ

Nếu Lan là member A nhưng không có quyền xem D43 private của Hoa, `view-as Lan` không được tự trở thành quyền đọc D43. Đừng coi impersonation là lối tắt qua **object-level authorization**.

## 10. Không nhập vai để tự cấp quyền

Một nhân viên hỗ trợ có thể được phép xem, nhưng không được dùng phiên giả lập để:

- Cấp role `tenant_admin` cho chính mình.
- Thêm bản thân vào nhóm bảo mật của target.
- Thay cấu hình MFA/password/recovery của target.
- Tạo API token dài hạn đứng tên target rồi dùng ngoài session hỗ trợ.
- Chấp thuận yêu cầu truy cập hoặc xóa audit log do mình tạo.
- Tắt policy, ghi đè ownership hoặc thay tenant của resource.
- Duyệt giao dịch mình đã tạo ở phiên khác.

Những hành vi này cần bị **deny mặc định** hoặc yêu cầu privileged workflow riêng, tùy nghiệp vụ. Nếu sản phẩm cho phép một số chức năng quản trị thay user, phải có action allowlist, SoD/approval, step-up, scope object, time limit và audit.

### Có thể nhận quyền từ hai phía không?

Một lỗi là **hợp quyền support admin và target user**:

```text
EffectivePermissions =
  Permissions(support-minh) UNION Permissions(customer-lan)
```

Nếu không có chính sách rõ, phép hợp này có thể cấp Minh khả năng mà **cả actor riêng lẫn target riêng không được làm trong phiên được duyệt**. Trong mô hình view-as thông thường, quyền hiệu lực nên là **giao các điều kiện bắt buộc** (session impersonation scope + quyền target trên object + các giới hạn), không phải phép hợp không kiểm soát.

## 11. Giao diện phải cho biết đang impersonate

Nguyên tắc không ẩn danh cũng liên quan đến trải nghiệm vận hành: nhân viên hỗ trợ cần biết **mình đang ở phiên impersonation**, không nhầm với tài khoản chính.

Gợi ý UI:

- Banner dễ nhận thấy: “Đang xem dưới ngữ cảnh Lan (tenant A) — phiên hỗ trợ TICKET-704”.
- Trạng thái `VIEW_AS` hoặc `ACT_AS` và phạm vi action cho phép.
- Nút **Kết thúc phiên giả lập** rõ ràng; không giấu trong menu khó tìm.
- Hiển thị thời hạn session/nhắc kiểm tra sau khi chuyển tenant hoặc rời trang.
- Phân biệt actor thật và target trên màn hình quản trị, tránh “Bạn đã đăng nhập là Lan”.
- Với action nhạy cảm được phép, xác nhận bổ sung hoặc hiển thị “Thao tác này được thực hiện bởi nhân viên hỗ trợ”.

**UI banner không phải security enforcement.** Nếu client sửa CSS, đóng banner hoặc gọi API trực tiếp, PEP tại server vẫn phải chặn action trái scope.

### Có cần thông báo cho người được impersonate?

Tùy chính sách, mức nhạy cảm và quy định áp dụng, có thể gửi thông báo cho Lan hoặc chủ tenant về:

- Thời điểm bắt đầu/kết thúc impersonation.
- Nhân viên/nhóm hỗ trợ tham gia (hoặc mã tham chiếu bảo vệ danh tính).
- Mục đích ticket và phạm vi.
- Action làm thay đổi dữ liệu.

Không phải mọi quy trình đều phải công bố danh tính cá nhân support trực tiếp cho user; nhưng **không được vì hạn chế UI mà xóa actor khỏi audit**. Thông báo và log có chính sách riêng.

## 12. Token: lưu provenance, không giả làm token của target

Một implementation nguy hiểm là phát JWT có `sub=customer-lan`, role của Lan nhưng **không có trường nào chứng minh Minh là actor**, rồi mọi service coi request như Lan tự thao tác.

Một mô hình claim nội bộ có thể chứa:

```json
{
  "iss": "trusted-issuer",
  "aud": "document-api",
  "sub": "support-minh",
  "tenant_id": "tenant-A",
  "impersonation_session_id": "imp-238",
  "effective_subject": "customer-lan",
  "iat": 1795863600,
  "exp": 1795864500
}
```

**Ví dụ là payload minh họa**, không phải chuẩn claim bắt buộc. Các hệ thống OAuth/OIDC có thể dùng token exchange, actor claim hoặc delegation context theo profile được chọn; phải tuân theo contract issuer, audience, signature, expiry, scopes và revocation của implementation.

Quan trọng:

1. Credential của Minh xác thực **Minh**.
2. Token/context được server cấp ràng buộc phiên imp-238 với Lan, tenant A, mode, scope và thời hạn.
3. Mọi service cần biết actor thực không được chỉ thấy `sub=Lan`.
4. Không để client tự ký/gắn `effective_subject` hoặc `impersonation_session_id`.
5. Server kiểm session imp-238 **còn active** theo freshness/revocation contract, không chỉ tin token còn hạn.
6. Các action không cho impersonation phải deny dù Lan có permission tương ứng.

### Token exchange và audience

Nếu service A gọi service B, token/ủy quyền chuyển tiếp phải dành cho **đúng audience**, không dùng một token support toàn quyền ở mọi backend. Mỗi hop cần giữ actor, target, tenant, session reference và phạm vi đã kiểm, có bảo vệ integrity.

## 13. Trạng thái phiên impersonation và hạn dùng

Một phiên có thể có:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED
    REQUESTED --> DENIED
    APPROVED --> ACTIVE
    ACTIVE --> ENDED
    ACTIVE --> REVOKED
    ACTIVE --> EXPIRED
    APPROVED --> EXPIRED
    DENIED --> [*]
    ENDED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
```

Đây là state machine minh họa. Có thể auto-approve chế độ view-as ít rủi ro hoặc yêu cầu người duyệt với act-as; điều kiện thay đổi theo policy.

### Bất biến phiên

- Actor, target, tenant, scope và reason được **bind** khi phiên được cấp.
- Session không được đổi target/tenant bằng cách sửa trường trong request; muốn chuyển cần một authorization transition riêng.
- Phiên hết hạn/thu hồi không được tạo action mới qua token hoặc cache cũ.
- Session `ENDED` không được dùng lại bằng refresh/replay token.
- Tăng mode `VIEW_AS → ACT_AS` là **mở rộng quyền**, cần policy/approval/step-up chứ không chỉ sửa field.
- Một actor support bị disable hoặc mất `impersonation:begin/act` thì phiên phụ thuộc quyền đó cần được xử lý theo revocation contract.

### Session ID là dữ liệu nhạy cảm

`imp-238` có thể liên kết với actor/target và là khóa lookup. Không dùng một ID đoán được **như credential bearer**, không gửi ID rộng rãi trong log công khai, và luôn kiểm caller binding khi sử dụng.

## 14. Step-up authentication, ticket và approval

Không phải mọi nhân viên hỗ trợ đều được phép impersonate mọi khách hàng. Một policy có thể yêu cầu:

| Điều kiện | Mục đích |
| --- | --- |
| Role `support_agent` thuộc nhóm được duyệt | Giới hạn actor có thể yêu cầu |
| Ticket liên quan target/tenant | Có căn cứ nghiệp vụ |
| MFA/step-up mới thực hiện | Giảm rủi ro dùng session bị chiếm |
| Customer consent hoặc approval nội bộ | Kiểm soát quyền riêng tư/đặc quyền tùy policy |
| TTL ngắn | Hạn chế cửa sổ rủi ro |
| Action/object allowlist | Tránh quyền quá rộng |
| Separation of duties | Không tự phê duyệt request impersonation nhạy cảm |
| Just-in-time grant | Không giữ quyền act-as vô hạn |
| Audit và monitoring | Phát hiện lạm dụng và điều tra |

### Không dùng ticket ID như bằng chứng quyền duy nhất

Client có thể gửi `ticketId=TICKET-704`, nhưng server phải xác thực ticket thực, actor có được giao case đó không, tenant/target có liên quan không, ticket còn active không và policy yêu cầu approval nào. Chỉ một chuỗi ticket không đủ cấp quyền impersonation.

## 15. Mô hình SQL lưu actor và target riêng biệt

Một schema PostgreSQL rút gọn:

```sql
CREATE TABLE accounts (
    id UUID PRIMARY KEY,
    status TEXT NOT NULL CHECK (
      status IN ('ACTIVE', 'DISABLED')
    )
);

CREATE TABLE tenant_principals (
    tenant_id UUID NOT NULL,
    principal_id UUID NOT NULL,
    account_id UUID NOT NULL REFERENCES accounts(id),
    status TEXT NOT NULL CHECK (
      status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')
    ),
    PRIMARY KEY (tenant_id, principal_id),
    UNIQUE (tenant_id, account_id)
);

CREATE TABLE impersonation_sessions (
    id UUID PRIMARY KEY,
    actor_account_id UUID NOT NULL REFERENCES accounts(id),
    target_account_id UUID NOT NULL REFERENCES accounts(id),
    tenant_id UUID NOT NULL,
    effective_principal_id UUID NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('VIEW_AS', 'ACT_AS')),
    status TEXT NOT NULL CHECK (
      status IN ('REQUESTED', 'APPROVED', 'ACTIVE',
                 'DENIED', 'ENDED', 'REVOKED', 'EXPIRED')
    ),
    purpose_ticket_id TEXT NOT NULL,
    scope_policy_id TEXT NOT NULL,
    scope_version BIGINT NOT NULL DEFAULT 1,
    session_version BIGINT NOT NULL DEFAULT 1,
    started_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ NOT NULL,
    ended_at TIMESTAMPTZ,
    approved_by_account_id UUID REFERENCES accounts(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (tenant_id, effective_principal_id)
      REFERENCES tenant_principals (tenant_id, principal_id),
    CHECK (actor_account_id <> target_account_id),
    CHECK (expires_at > created_at)
);

CREATE TABLE impersonation_events (
    id UUID PRIMARY KEY,
    impersonation_session_id UUID NOT NULL
      REFERENCES impersonation_sessions(id),
    event_type TEXT NOT NULL,
    actor_account_id UUID NOT NULL REFERENCES accounts(id),
    effective_account_id UUID NOT NULL REFERENCES accounts(id),
    tenant_id UUID NOT NULL,
    action_code TEXT NOT NULL,
    resource_type TEXT,
    resource_id UUID,
    request_id TEXT NOT NULL,
    authorization_effect TEXT NOT NULL,
    enforcement_outcome TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

**Đây là schema giảng dạy, không phải thiết kế production hoàn chỉnh.** Nó chưa mô hình đầy đủ tenant registry, approval evidence, field-level scope, risk/mfa, policy revisions, actor tenant membership, audit immutability, retention hoặc khóa chống replay. Các field `actor_account_id` và `target_account_id` lưu **hai identity khác nhau**; `effective_principal_id` gắn với đúng tenant. Actor support có thể thuộc một **tổ chức vận hành khác** với tenant của target, nên không được ép actor có cùng `tenant_principal` với target nếu chính sách hỗ trợ external support đã được duyệt; thay vào đó, kiểm scope/role của actor bằng policy riêng.

### Vì sao không chỉ có `impersonated_user_id`?

Nếu session chỉ ghi target, mọi request hậu kỳ phải đoán actor từ web server log hoặc địa chỉ IP; cả hai có thể thiếu, bị rotate hoặc không đáng tin. Lưu `actor_account_id`, `effective_account_id`, `tenant_id`, `impersonation_session_id` và version làm provenance có thể truy xuất qua các service.

### Không tin audit event do client tự dựng

Database có thể có cột `actor_account_id`, nhưng nếu API cho client chỉ định giá trị đó, giá trị vẫn có thể là giả. Chỉ service đã xác thực mới được tạo event từ **verified context**; DB role ghi audit cần hạn chế, hạn chế đường sửa/xóa và tách quyền đọc audit khỏi quyền thông thường.

## 16. Lưu chủ thể tác động khi thay đổi dữ liệu

Một document được Minh sửa dưới ngữ cảnh Lan cần thể hiện:

```text
document.last_modified_by_actor = support-minh
document.last_modified_effective_principal = customer-tp-A-17
document.last_impersonation_session_id = imp-238
document.last_change_source = SUPPORT_IMPERSONATION
```

Không nên chỉ ghi:

```text
document.updated_by = customer-lan
```

vì điều đó khiến một thay đổi do nhân viên hỗ trợ được quy thành hành động của khách hàng. Tùy schema có thể giữ `updated_by` hiện hành với nghĩa “effective subject”, nhưng phải bổ sung cột/event tách **physical actor** và **effective subject**, đồng thời đổi tên field hoặc tài liệu API để tránh hiểu sai.

### Ví dụ SQL cập nhật có điều kiện

```sql
UPDATE documents
SET title = :validated_title,
    last_modified_actor_id = :verified_actor_account_id,
    last_modified_effective_principal_id =
      :verified_effective_tenant_principal_id,
    last_impersonation_session_id = :impersonation_session_id,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND version = :expected_version
  AND state = 'DRAFT'
RETURNING id, version;
```

**Lưu ý:** query chỉ ràng buộc tenant, version và state; nó **chưa** tự xác thực actor, check quyền impersonation, quyền target trên document hay nghĩa vụ audit. Các điều kiện đó phải được PEP/domain service kiểm và bảo vệ ở commit, không coi `UPDATE ... RETURNING` là một authorization policy hoàn chỉnh.

### Lịch sử thay vì ghi đè đơn thuần

Các cột `last_modified_*` chỉ phản ánh lần sửa gần nhất; thông tin các lần sửa trước có thể mất. Đối với action nhạy cảm, dùng **event lịch sử append-only** cùng transaction/outbox:

```text
DocumentChanged {
  documentId,
  oldVersion,
  newVersion,
  actorId: support-minh,
  effectivePrincipalId: customer-tp-A-17,
  impersonationSessionId: imp-238,
  fieldChangeSummary,
  occurredAt
}
```

Không lưu giá trị trước/sau của các field bí mật trong event nếu không cần thiết; metadata tối thiểu và mã tham chiếu có thể đủ để truy vết.

## 17. TypeScript: ngữ cảnh actor/effective tách biệt

Một thiết kế nên phân biệt `NormalAccessContext` và `ImpersonatedAccessContext` bằng kiểu và constructor đáng tin:

```ts
type VerifiedActor = Readonly<{
  accountId: string;
  sessionId: string;
  identityIssuer: string;
  authenticationStrength: "password" | "mfa";
}>;

type TenantPrincipal = Readonly<{
  accountId: string;
  principalId: string;
  tenantId: string;
  status: "ACTIVE";
}>;

type NormalAccessContext = Readonly<{
  kind: "NORMAL";
  actor: VerifiedActor;
  effective: TenantPrincipal;
  tenantId: string;
}>;

type ImpersonatedAccessContext = Readonly<{
  kind: "IMPERSONATED";
  actor: VerifiedActor;
  effective: TenantPrincipal;
  tenantId: string;
  impersonationSessionId: string;
  impersonationMode: "VIEW_AS" | "ACT_AS";
  approvedScopeVersion: number;
  purposeTicketId: string;
}>;

type AccessContext = NormalAccessContext | ImpersonatedAccessContext;

function auditIdentity(ctx: AccessContext) {
  return {
    actorAccountId: ctx.actor.accountId,
    effectiveAccountId: ctx.effective.accountId,
    effectiveTenantPrincipalId: ctx.effective.principalId,
    tenantId: ctx.tenantId,
    impersonationSessionId:
      ctx.kind === "IMPERSONATED" ? ctx.impersonationSessionId : null
  };
}
```

**Kiểu dữ liệu không phải bằng chứng bảo mật.** TypeScript chỉ giảm nguy cơ nhầm giá trị trong code; caller có thể giả JSON giống interface. Context chỉ được tạo bởi authentication + tenant resolver + impersonation session verifier tại server, rồi truyền xuống repository/PDP; không deserialize body trực tiếp thành `ImpersonatedAccessContext`.

### Không tự động thay `actor` khi impersonate

Sai:

```ts
// SAI: actor thực biến mất.
req.user = targetUser;
await documentService.update(req.user.id, input);
```

Đúng về nguyên tắc:

```ts
const ctx = await authorizationContextResolver.resolve(req);
await documentService.update({
  context: ctx,
  resourceId: parseDocumentId(req.params.documentId),
  input: validateDocumentUpdate(req.body)
});
```

`documentService.update` phải đánh giá **action, resource, effective principal, actor và impersonation session** chứ không chỉ nhận id.

## 18. TypeScript: xây phiên impersonation ở server

Ví dụ workflow bắt đầu phiên:

```ts
async function beginImpersonation(req: Request, res: Response) {
  const actor = await authentication.requireVerifiedActor(req);
  const input = validateBeginImpersonation(req.body);
  const tenantId = parseTenantId(input.tenantId);

  const target = await identities.resolveTargetTenantPrincipal({
    tenantId,
    targetAccountId: input.targetAccountId
  });
  if (!target || target.status !== "ACTIVE") {
    throw new NotFoundError();
  }

  const ticket = await supportTickets.loadVerified({
    id: input.ticketId,
    actorAccountId: actor.accountId,
    targetAccountId: target.accountId,
    tenantId
  });
  if (!ticket) throw new ForbiddenError();

  const decision = parseValidatedDecision(await pdp.evaluate({
    subject: { actorAccountId: actor.accountId },
    action: "impersonation:begin",
    resource: {
      type: "tenant_principal",
      accountId: target.accountId,
      principalId: target.principalId,
      tenantId
    },
    context: {
      ticketId: ticket.id,
      proposedMode: input.mode,
      proposedScope: input.allowedActions,
      authenticationStrength: actor.authenticationStrength
    }
  }));

  if (decision.effect !== "PERMIT") throw new ForbiddenError();
  await obligations.enforceBeforeStart(decision.obligations);

  const created = await impersonationSessions.createAuthorized({
    actorAccountId: actor.accountId,
    targetAccountId: target.accountId,
    targetTenantPrincipalId: target.principalId,
    tenantId,
    mode: input.mode,
    requestedAllowedActions: input.allowedActions,
    policyDecision: decision,
    ticketId: ticket.id
  });

  return res.status(201).json({
    sessionId: created.id,
    mode: created.mode,
    expiresAt: created.expiresAt
  });
}
```

Các interface ở trên là **pseudocode**. `createAuthorized` phải **gắn scope không vượt policy**, xác minh actor approval/state/MFA và ghi session + audit/outbox theo contract. Nếu `allowedActions` do caller yêu cầu rộng hơn policy, hệ thống phải reject hoặc thu hẹp tường minh theo quy tắc sản phẩm, không âm thầm mở quyền.

### Kiểm quyền tại từng use, không chỉ lúc begin

Việc có session `ACTIVE` không làm mọi action tự hợp lệ. Mỗi handler phải xác minh:

- Actor hiện tại chính là actor gắn với phiên (trừ workflow chuyển giao có chính sách riêng).
- Session/target/tenant/mode/scope còn hiệu lực và chưa revoke.
- Actor còn role/entitlement cho việc sử dụng impersonation theo freshness contract.
- Resource đúng tenant và target có quyền theo policy.
- Action không thuộc nhóm bị cấm như self-grant, credential change, approval nguy hiểm.
- Nội dung context có provenance và version thích hợp; thiếu dữ liệu cần thiết thì fail closed.

## 19. TypeScript: PEP read-only trong phiên impersonation

Một endpoint đọc document có thể dùng:

```ts
async function readDocumentAsTarget(req: Request, res: Response) {
  const actor = await authentication.requireVerifiedActor(req);
  const sessionId = parseImpersonationSessionId(
    req.headers["x-impersonation-session"]
  );
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);

  // Session reference không phải authority: phải kiểm actor binding.
  const session = await impersonationVerifier.requireCurrent({
    sessionId,
    actorAccountId: actor.accountId,
    tenantId,
    requestedAction: "document:read"
  });

  const target = await principals.findActive({
    accountId: session.targetAccountId,
    tenantId,
    principalId: session.targetTenantPrincipalId
  });
  if (!target) throw new ForbiddenError();

  const doc = await documents.findOne({ tenantId, documentId });
  if (!doc) throw new NotFoundError();

  const raw: unknown = await pdp.evaluate({
    subject: {
      actorAccountId: actor.accountId,
      effectiveAccountId: target.accountId,
      effectiveTenantPrincipalId: target.principalId,
      tenantId
    },
    action: "document:read",
    resource: {
      type: "document",
      id: doc.id,
      tenantId: doc.tenantId,
      ownerPrincipalId: doc.ownerPrincipalId,
      classification: doc.classification,
      state: doc.state
    },
    context: {
      impersonationSessionId: session.id,
      impersonationMode: session.mode,
      approvedScopeVersion: session.scopeVersion,
      requestId: req.id
    }
  });
  const decision = parseValidatedDecision(raw);
  if (decision.effect !== "PERMIT") throw new ForbiddenError();

  const result = await documents.readAuthorizedProjection({
    tenantId,
    documentId,
    effectivePrincipalId: target.principalId,
    impersonationScopeVersion: session.scopeVersion,
    obligations: decision.obligations
  });

  await audit.appendImpersonationAccess({
    actorAccountId: actor.accountId,
    effectiveAccountId: target.accountId,
    impersonationSessionId: session.id,
    tenantId,
    action: "document:read",
    resourceId: doc.id,
    decision: "PERMIT",
    outcome: "DATA_RETURNED"
  });
  return res.status(200).json(result);
}
```

**Ví dụ là cấu trúc giáo dục**, không phải code production chạy ngay. `readAuthorizedProjection` phải thực thi field-level policy và kiểm freshness theo yêu cầu; một audit bắt buộc có thể cần được bảo đảm **trước khi phát dữ liệu** (ghi bền vững/outbox) chứ không đơn giản `await` một logger tùy chọn. Nếu session bị revoke giữa PDP Check và phát dữ liệu, cần cơ chế recheck/fence theo contract. `pdp.evaluate` lỗi/timeout/malformed response phải thành không Permit, không fallback vào dữ liệu từ cache không đáng tin.

### Không dùng role toàn năng của support để vượt dữ liệu target

Nếu Minh có role `support_supervisor`, role đó có thể cho phép **bắt đầu view-as** nhưng không tự cấp quyền xem dữ liệu `RESTRICTED` không thuộc scope đã duyệt. Chính sách cuối phải xét **actor authorization + effective principal/object policy + support scope + context obligations**.

## 20. Ghi dữ liệu trong chế độ ACT_AS: kiểm ở commit

Một session `ACT_AS` có thể cho phép cập nhật `profile:edit_preferences` hoặc sửa một ticket, nhưng không được tự cho đổi mọi field.

```ts
async function updateDocumentUnderImpersonation(
  ctx: ImpersonatedAccessContext,
  documentId: string,
  input: EditableDocumentFields
) {
  if (ctx.impersonationMode !== "ACT_AS") {
    throw new ForbiddenError();
  }

  const doc = await documents.findOne({
    tenantId: ctx.tenantId,
    documentId
  });
  if (!doc) throw new NotFoundError();

  const decision = await authorization.evaluateImpersonatedAction({
    context: ctx,
    action: "document:update",
    resource: doc
  });
  if (!isValidatedPermit(decision)) throw new ForbiddenError();

  // Chỉ interface domain được phép commit sau revalidation/fencing.
  return documents.updateIfStillAuthorized({
    tenantId: ctx.tenantId,
    documentId,
    expectedDocumentVersion: doc.version,
    actorAccountId: ctx.actor.accountId,
    effectivePrincipalId: ctx.effective.principalId,
    impersonationSessionId: ctx.impersonationSessionId,
    expectedSessionScopeVersion: ctx.approvedScopeVersion,
    fields: input,
    obligations: decision.obligations
  });
}
```

**Điểm quan trọng:** truyền `expectedSessionScopeVersion` **không đủ** nếu repository không thực sự so version/session current và policy ở điểm commit. Khi phiên và document ở các store khác nhau, cần consistency protocol phù hợp (recheck, version fence, transaction coordination hoặc một contract cho các request in-flight).

### Khi phiên kết thúc trong lúc request đang chạy

```text
t1: Minh mở imp-238, được Permit sửa D42.
t2: Security admin terminate imp-238.
t3: Request cũ của Minh tiếp tục ghi D42.
```

Nếu contract cấm write sau terminate commit, phải ngăn `t3` bằng fencing hoặc revalidation ở commit. Check ở đầu request **chưa đủ**. Không tự coi một request “đã vào hệ thống” là được phép chạy vô thời hạn.

## 21. Phân quyền không được nhập nhằng với quyền của người bị impersonate

Đối với action `payment:approve`, phải cân nhắc các câu hỏi độc lập:

1. Target Lan có role/action permission approver không?
2. Minh có được phép **impersonation:act** đối với Lan trong tenant này không?
3. Phiên imp-238 có cho `payment:approve` không, hay chỉ `VIEW_AS`?
4. Minh có phải **maker/submitter** của payment không?
5. Lan có phải maker/submitter không?
6. Action có yêu cầu MFA/approval đặc biệt không?
7. Payment đang `SUBMITTED`, amount và classification có thỏa policy không?
8. Có explicit deny hoặc điều kiện tổ chức cấm payment approval qua impersonation không?

Với nhiều sản phẩm, giải pháp bảo thủ là **cấm hoàn toàn `payment:approve` trong impersonation**; nếu business thực sự yêu cầu, phải có security review, SoD và audit cụ thể.

### Quy tắc maker–checker phải xét actor thật

Nếu Minh tạo payment dưới identity thật rồi impersonate Lan để tự duyệt, so sánh:

```text
payment.created_by = support-minh
approval.effective_principal = customer-lan
```

sẽ bỏ sót self-approval nếu chỉ so `effective_principal != created_by`. Cần so **actor thực** với creator/submitter, cùng với quy tắc dựa trên effective subject hoặc lịch sử giao dịch khi chính sách yêu cầu:

```text
CanApproveViaImpersonation =
  basePermissionAndObjectPolicy
  AND actionExplicitlyAllowedInImpersonation
  AND actorAccountId != payment.createdByActorId
  AND actorAccountId != payment.submittedByActorId
  AND otherSeparationOfDutiesConstraints
```

Đây là **policy minh họa**, không kết luận rằng tất cả hoạt động tạo/duyệt đều phải cấm đồng nhất; cần định nghĩa các actor lịch sử đúng nghiệp vụ và cả trường hợp delegation/alias/shared account.

## 22. Phân biệt attribution nghiệp vụ, attribution kỹ thuật và sự đồng ý

Một bảng kế toán có thể có:

```text
requestedFor = customer-lan
submittedBy = support-minh
effectiveAccount = customer-lan
approvedBy = independent-checker
impersonationSession = imp-238
```

`requestedFor` mô tả người thụ hưởng hoặc người được hỗ trợ. `submittedBy` nói ai thực sự thao tác. Không thể dùng `requestedFor` thay bằng chứng rằng **Lan đã tự đồng ý** với giao dịch.

### Không giả tạo consent

Nếu nghiệp vụ yêu cầu khách hàng tự nhấn “Tôi đồng ý”, support impersonation không nên tạo bản ghi `consented_by=Lan` chỉ vì request nằm trong effective context của Lan. Có thể tạo một event khác:

```text
ConsentRecordedBySupport {
  supportActorId,
  targetAccountId,
  consentEvidenceReference,
  approvedExceptionPolicy,
  sessionId
}
```

Và chỉ coi tương đương user consent nếu policy/quy trình thực sự cho phép, có bằng chứng và review pháp lý thích hợp. **Impersonation không làm phát sinh lời xác nhận cá nhân của target ngoài đời**.

## 23. Queue và worker: không để executor che actor thật

Một lệnh tạo export do Minh thực hiện trong imp-238 có thể tạo job chạy sau:

```json
{
  "jobType": "DOCUMENT_EXPORT",
  "jobId": "job-912",
  "tenantId": "tenant-A",
  "resourceId": "doc-A-42",
  "initiatorActorId": "support-minh",
  "effectiveAccountId": "customer-lan",
  "effectiveTenantPrincipalId": "customer-tp-A-17",
  "impersonationSessionId": "imp-238",
  "requestedAction": "document:export",
  "policyVersion": "impersonation-v7"
}
```

**Đây là message minh họa**, không phải bằng chứng tự đáng tin. Backend chỉ phát job từ nguồn đã xác thực và được phân quyền; worker phải verify producer/job canonical, executor workload identity, tenant và status phiên.

### Ba identity ở worker

```text
Executor = export-worker-service
Initiator/actor = support-minh
Effective subject = customer-lan
```

Không ghi `created_by=export-worker` làm mất actor, cũng không ghi `created_by=customer-lan` làm giả hành vi của Lan. Có thể lưu cả executor để truy lỗi kỹ thuật và initiator để quy trách nhiệm.

### Job sau khi phiên impersonation đã kết thúc

Nếu imp-238 bị terminate trước khi worker chạy, hợp đồng cần xác định liệu job được phép tiếp tục hay phải hủy. Với export dữ liệu nhạy cảm, nên kiểm lại **quyền của initiator, scope target, phiên impersonation và object/field policy tại thời điểm xử lý/phát artifact**. Job đã queue không phải giấy phép vĩnh viễn.

### Confused deputy

Nếu worker có credential DB đặc quyền cao và tin payload `initiatorActorId=admin`, attacker có thể sử dụng worker để xuất dữ liệu tenant khác. Phải xác thực producer, job owner, audience, tenant scope và phân quyền lại; **quyền executor không được thay quyền initiator**.

## 24. Rego: bắt buộc giữ provenance khi act-as

Ví dụ **Rego v1** cho một policy minh họa chặn act-as khi không thể chứng minh actor/session/target đúng:

```rego
package impersonation.guard

import rego.v1

default allow := false

actor_verified if {
  input.subject.actor_authenticated == true
  is_string(input.subject.actor_account_id)
  input.subject.actor_account_id != ""
}

target_verified if {
  input.subject.target_principal_active == true
  is_string(input.subject.effective_principal_id)
  input.subject.effective_principal_id != ""
  input.subject.actor_account_id != input.subject.effective_account_id
}

session_allowed if {
  input.context.impersonation_session_verified == true
  input.context.session_status == "ACTIVE"
  input.context.mode == "VIEW_AS"
  input.context.session_actor_id == input.subject.actor_account_id
  input.context.session_target_principal_id ==
    input.subject.effective_principal_id
  input.context.session_tenant_id == input.resource.tenant_id
  input.context.now_epoch < input.context.session_expires_epoch
}

read_scope if {
  input.action == "document:read"
  input.context.scope_allows_document_read == true
  input.context.target_can_read_object == true
}

allow if {
  actor_verified
  target_verified
  session_allowed
  read_scope
  input.subject.effective_tenant_id == input.resource.tenant_id
  input.context.audit_obligation_supported == true
}
```

Đây là **policy demo**, không phải thiết kế production hoàn chỉnh. Những cờ `actor_authenticated`, `impersonation_session_verified`, `target_can_read_object`, `audit_obligation_supported` và `scope_allows_document_read` chỉ an toàn nếu đến từ **PEP/PIP đã xác minh**, không từ body/header client. Thực tế có thể đưa checks vào PDP thay vì truyền Boolean; cần xác minh schema, errors, missing values, thời gian, classification và deny rule.

### Tại sao cần event audit ngoài policy?

Kết quả `allow=true` không tự tạo audit. PEP/domain service phải bảo đảm sự kiện chứa **actor thực, target và session ID**, cùng action/resource/decision/outcome. Nếu audit là obligation bắt buộc, **không thực thi** khi không thể thỏa nghĩa vụ theo contract. Với thao tác ghi, có thể sử dụng transaction/outbox; với thao tác đọc, cần cơ chế audit bền vững trước khi tiết lộ dữ liệu nếu chính sách yêu cầu.

## 25. Audit trail: không xóa actor khỏi lịch sử

Một event audit có thể có cấu trúc:

```json
{
  "eventType": "impersonated_action_evaluated",
  "requestId": "req-712",
  "traceId": "trace-904",
  "tenantId": "tenant-A",
  "authenticatedActorId": "support-minh",
  "actorSessionId": "auth-session-support-15",
  "effectiveAccountId": "customer-lan",
  "effectiveTenantPrincipalId": "customer-tp-A-17",
  "impersonationSessionId": "imp-238",
  "impersonationMode": "ACT_AS",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc-A-42",
  "policyVersion": "impersonation-v7",
  "resourceVersionBefore": 13,
  "resourceVersionAfter": 14,
  "decision": "PERMIT",
  "enforcementOutcome": "COMMITTED"
}
```

**Đây là định dạng gợi ý**, không phải một tiêu chuẩn bắt buộc. Dữ liệu phải đến từ source of truth hoặc context đã xác thực. Các trường:

| Trường | Vì sao cần |
| --- | --- |
| `authenticatedActorId` | Biết ai thực sự thao tác |
| `effectiveAccountId` / `effectiveTenantPrincipalId` | Biết quyền/data được đánh giá dưới ai |
| `impersonationSessionId` | Truy về ticket/approval/TTL/scope |
| `tenantId`, `resourceId`, `action` | Định vị thao tác đúng object |
| `policyVersion`, `scopeVersion` | Phân tích decision khi policy thay đổi |
| `decision` | PDP/PEP cho phép hay từ chối |
| `enforcementOutcome` | Thao tác có thật sự commit/phát dữ liệu không |
| `requestId` / `traceId` | Nối gateway, API, PDP, DB và worker |

### Những event tối thiểu nên ghi

- Impersonation được **đề xuất**: actor, target, tenant, purpose/scope đề nghị.
- Impersonation được **phê duyệt/từ chối**: người quyết định, policy, approval evidence.
- Phiên bắt đầu: actor/target, TTL, scope, session revision.
- Mỗi action nhạy cảm: request, object, decision, enforcement.
- Thao tác đọc nhạy cảm theo yêu cầu audit của sản phẩm.
- Thay đổi scope/mode, step-up hoặc quyền role trong phiên.
- Phiên kết thúc, bị revoke, hết hạn hoặc security terminate.
- Job xuất dữ liệu, file download, gửi thông báo phát sinh từ impersonation.
- Lỗi fail-closed, token giả, session mismatch, cross-tenant attempt.

**Không chỉ log “Minh bắt đầu impersonate Lan lúc 09:00”** rồi bỏ toàn bộ hoạt động sau đó; nếu Lan/tenant khiếu nại về một lệnh thay đổi cụ thể, cần truy được request/action/side effect và người thực.

## 26. Chống sửa/xóa audit và bảo vệ quyền riêng tư

Không ẩn danh không đồng nghĩa “cho mọi người đọc log định danh support”. Hai mục tiêu song song:

1. **Traceability và accountability:** đội có quyền điều tra có thể truy actor thật, phiên, target, hành động và kết quả.
2. **Privacy và least privilege:** người không liên quan không thể liệt kê mọi nhân viên/khách hàng, IP, ticket, lịch sử hỗ trợ hoặc dữ liệu nhạy cảm.

### Biện pháp chống sửa dấu vết

- Ghi audit tới **dịch vụ hoặc kho append-only** với quyền ghi hạn chế.
- Không cho chính actor hỗ trợ hoặc API thông thường có quyền xóa/chỉnh event.
- Tách role `audit:read`, `audit:export` và `audit:admin`, có SoD cho thao tác nhạy cảm.
- Ghi change events thông qua **transactional outbox** khi side effect và audit phải đồng bộ.
- Dùng immutable/WORM retention hoặc integrity protection/hash chaining nếu phù hợp mức rủi ro; hiểu rằng hash không tự chống được actor có quyền viết lại toàn bộ chain và khóa.
- Thiết kế checkpoint, giám sát gap/lost event, quyền truy cập encryption keys và backup integrity.
- Bảo vệ timestamp/source clock, request/trace correlation, ingestion failure và policy version.

**Không khẳng định “audit tuyệt đối không thể sửa”** chỉ vì bảng không cho `UPDATE` ở application role. DB admin, backup restore, pipeline và log collector cũng nằm trong threat model; cần kiểm soát tách nhiệm vụ và monitoring.

### Tránh ghi dữ liệu quá mức

Không ghi:

- Raw access token, refresh token, cookie, API keys hoặc MFA secret.
- Toàn bộ nội dung document/PII chỉ để chứng minh action `document:read`.
- Password/recovery code hoặc session bearer credential.
- Ticket text không liên quan hay danh sách role/ACL bí mật không cần thiết.

Có thể ghi ID nội bộ, resource reference, reason code, summary đã redacted, policy version và một locator tới dữ liệu được bảo vệ. Retention, xóa/anonymization hợp lệ sau thời hạn bắt buộc phải được thiết kế sao cho không phá yêu cầu audit còn hiệu lực.

### Tách audit nội bộ và thông báo tới khách hàng

| Kênh | Nội dung phù hợp |
| --- | --- |
| **Security audit** | Actor ID thật, target ID, tenant, ticket, action, decision, outcome, phiên bản |
| **Support case history** | Ai hỗ trợ, mục đích và các hoạt động theo quyền nghiệp vụ |
| **Customer notification** | Việc tài khoản được hỗ trợ truy cập/điều chỉnh, thời gian/mã case phù hợp |
| **Monitoring metrics** | Tỷ lệ/hành vi bất thường dạng tổng hợp, tránh label chứa PII |
| **Incident report** | Truy actor thật và evidence có kiểm soát quyền |

Một khách hàng có thể nhận thông báo “Nhân viên hỗ trợ đã truy cập theo yêu cầu của bạn” mà không được xem mọi trường audit; **giới hạn đó không được biến thành xóa dấu vết người thao tác thật**.

## 27. Thu hồi phiên và hạn chế thời gian impersonation

Phiên có thể bị chấm dứt khi:

- Actor tự chọn “Kết thúc impersonation”.
- TTL hết hạn.
- Ticket/approval bị đóng hoặc thu hồi.
- Target/tenant bị disabled, suspended hoặc không còn hợp lệ.
- Actor mất role hỗ trợ hoặc bị revoke session/token.
- Security operator terminate do nghi ngờ lạm dụng.
- Phiên tăng rủi ro, không đáp ứng step-up hoặc scope thay đổi.

### Luồng thu hồi

```text
ACTIVE imp-238, version 7
  -> security terminate (authorized actor)
  -> REVOKED, version 8, revokedAt=...
  -> audit/outbox
  -> invalidation/refresh PDP, caches, workers
  -> requests mới không sử dụng imp-238
```

Đừng chỉ đổi UI banner thành “đã thoát” trong khi token với session imp-238 còn được API chấp nhận. Phải có nguồn server-side hoặc cơ chế token/revision đủ để nhận diện phiên đã terminate.

### Concurrent request và TOCTOU

```text
t1: Minh thực hiện PATCH D42 qua imp-238; PEP Permit.
t2: Security terminate imp-238 và commit REVOKED.
t3: PATCH D42 commit dựa trên Permit ở t1.
```

Nếu SLA cấm commit sau t2, phải dùng **revalidation ở điểm thực thi**, session revision fencing hoặc transaction protocol liên quan. Chỉ kiểm `impersonation.status=ACTIVE` đầu request không đảm bảo strict revocation. Với hệ thống phân tán, cần định nghĩa thứ tự/linearization và khoảng trễ chấp nhận được.

### Không tái sử dụng session ID sau revoke

Một phiên đã `ENDED`/`REVOKED` không nên trở lại `ACTIVE` cùng authority/version khiến token/cached decision cũ sống lại. Bắt đầu phiên mới cần ID/version, reason/approval và audit riêng; không “tiếp tục” bằng đổi cờ client.

## 28. Cache, token stale và response phát dưới ngữ cảnh khác

Các cache phổ biến bị bỏ sót:

```text
Sai:
  cache["customer-lan:document-list"] = dataReadBySupport
  cache["session:canUpdate"] = true
  cache["impersonating"] = true
```

Một key tùy implementation cần phân biệt:

```text
authenticatedActor + effectivePrincipal + effectiveTenant
  + impersonationSessionId + scope/sessionRevision
  + action + concrete resource + resource/ACL version
  + policyVersion + relevantContext
```

Cache response của support có thể chứa trường/metadata khác với response khách hàng xem thông thường; **không được dùng chung cache không phân biệt actor/mode**.

### Vấn đề “quay lại tài khoản thật”

Sau khi Minh kết thúc imp-238, frontend thường vẫn giữ tab, URL, state, query cache hoặc file download cũ. Cần:

1. Hủy context impersonation ở server.
2. Xóa/reset query cache và UI state gắn target theo contract.
3. Không gửi request mới với `impersonationSessionId` cũ.
4. Đổi route/tenant về context actor thực nếu được phép.
5. Không để response async của target tới trễ rồi hiển thị sau khi kết thúc phiên.
6. Thực thi authorization backend dù frontend quên cleanup.

Các dữ liệu đã hiển thị cho nhân viên hỗ trợ trước khi revoke không thể “unsee”; cần giới hạn scope và chống copy/export không cần thiết ngay từ đầu.

### Session/token validity

Token có claim target hợp lệ nhưng session store đã revoke phải bị từ chối theo SLA. Nếu hệ thống dùng JWT self-contained và không introspection, TTL phải đáp ứng hợp đồng thu hồi; với action nhạy cảm thường cần online check/revision. Không dùng `expiresAt` do client cung cấp để kéo dài session.

## 29. Các đường truy cập không phải REST

| Kênh | Dạng lỗ hổng | Biện pháp |
| --- | --- | --- |
| **GraphQL resolver** | Top-level check actor nhưng nested fields bỏ identity provenance | Context immutable, field-level PEP, audit đúng actor |
| **gRPC/internal HTTP** | Header `X-Actor-Id` bị spoof, chỉ còn target | mTLS/audience/delegation evidence, propagate actor/target đã verify |
| **WebSocket** | Check impersonation lúc connect, không kiểm command sau revoke | Re-evaluate hoặc revision check mỗi action |
| **Background worker** | Job lưu effective user nhưng mất initiator | Job canonical có actor + executor + session |
| **Scheduled job** | Dùng credential service để chạy thao tác user không còn quyền | Service auth + initiator reauthorization |
| **Batch import/update** | Một phần object ngoài tenant/mode | Check từng item/canonical scope, atomic behavior theo contract |
| **Search/RAG** | Chunk target hoặc tenant khác đi vào prompt trước filtering | Authorized retrieval và field projection trước exposure |
| **File export/download** | Signed URL còn hiệu lực sau session terminate | Download PEP, TTL, revoke/freshness semantics |
| **Audit UI** | Chỉ xem “target user đã làm” | Hiển thị actor/effective theo quyền và mục đích |

### Webhook và external integration

Khi impersonated action phát webhook “document.updated”, nếu webhook ghi `user=Lan`, bên nhận có thể quy sai hành động. Nên định nghĩa event schema có `performedBy`, `onBehalfOf`/`effectiveSubject` và source `SUPPORT_IMPERSONATION`, chỉ gửi trường cần thiết cho bên nhận, giữ signature và privacy contract.

Không phải mọi đối tác được quyền nhận danh tính nhân viên hỗ trợ; nếu không chia sẻ được, ít nhất event nội bộ phải truy được actor, còn webhook có thể dùng một **opaque support event ID** dẫn tới audit có kiểm soát.

## 30. Lỗ hổng thường gặp khi impersonation bị ẩn danh

| Sai lầm | Kịch bản | Cách phòng ngừa |
| --- | --- | --- |
| **Actor bị ghi đè** | `req.user=target` làm mọi log ghi target | Context tách actor/effective |
| **Silent impersonation** | Support truy cập mà không có audit/session record | Bắt buộc session + audit trail |
| **Session ID là authority** | Biết `imp-238` là đủ impersonate Lan | Check actor/session binding, token |
| **Header spoofing** | Client tự đặt `X-On-Behalf-Of: Lan` | Chỉ tin upstream đã authenticated |
| **Target tự khai** | Body chứa `targetId=admin` | Resolve target từ phiên server đã cấp |
| **Role union** | Hợp admin support và quyền Lan | Scope intersection/explicit exceptions |
| **Tenant confusion** | Support phiên A gọi object B | Tenant+object checks |
| **BOLA/IDOR** | Đổi document ID để xem tài liệu Lan không được đọc | Object-level PDP/PEP |
| **Function-level bypass** | View-as được phép gọi `role:assign` | Action allowlist, deny sensitive functions |
| **False consent** | Ghi `consented_by=Lan` dù Minh click | Tách consent evidence và actor |
| **SoD bypass** | Minh tạo rồi impersonate Lan tự duyệt | SoD trên actor thật/history |
| **Mass assignment** | Patch owner/MFA/API key qua mode support | Field allowlist, action riêng |
| **Token without provenance** | JWT `sub=Lan` không ghi actor | Token exchange/actor binding theo contract |
| **Worker confused deputy** | Worker lấy quyền hệ thống, audit dưới Lan | Service + initiator + target tách biệt |
| **Audit tampering** | Support có quyền xóa log của mình | Append-only, role separation, monitor |
| **Stale impersonation cache** | Session bị revoke nhưng Permit còn | Version/recheck/invalidation |
| **Late async response** | Kết thúc giả lập nhưng UI hiện dữ liệu Lan | Clear state, server auth |
| **Export leak** | Link tải file Lan không hết hạn | Signed URL policy, download PEP |
| **Audit metadata leakage** | User thường đọc actor IP/ticket của support | Least-privilege log visibility |
| **Missing decision/outcome** | Log Permit dù DB không commit, hoặc ngược lại | Tách decision và enforcement |
| **Service-to-service context loss** | Service B chỉ biết target, không actor | Signed/bound context, end-to-end trace |
| **Policy fallback allow** | Impersonation store timeout vẫn cho access | Fail closed |
| **Admin bypass** | `if support_admin allowEverything` | Action/tenant/object-specific policy |
| **Credential replay** | Token cũ hoạt động sau session END | Expiry/revocation/version |

## 31. Ma trận kiểm thử bảo mật “không ẩn danh impersonation”

### Dữ liệu và chính sách thử nghiệm

- Minh: `support-minh`, đã xác thực MFA, có `support_agent` trong hệ thống vận hành.
- Lan: `customer-lan`, tenant principal `tp-A-17` trong tenant A; chỉ có `document:read` trên `doc-A-42`, không có quyền xem `doc-A-secret`.
- Hoa: `customer-hoa`, tenant A; sở hữu tài liệu private `doc-A-secret`.
- Tenant B có `doc-B-9` và tài khoản khác; ID tài liệu có thể trùng phần cục bộ với A.
- `imp-238`: actor Minh, target Lan, tenant A, `VIEW_AS`, scope `document:read`, ticket hợp lệ, TTL ngắn.
- `imp-239`: một phiên `ACT_AS` được phê duyệt cho `profile:edit_preferences`, không cho `role:assign` hay `payment:approve`.
- Có audit store, database changes, notification service, queue/export worker, cache và API REST/GraphQL/gRPC/WebSocket.

| Ca | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| 1 | Minh có quyền support hợp lệ bắt đầu `imp-238` | Phiên được tạo sau authn, scope, ticket, approval |
| 2 | Actor không có `impersonation:begin` yêu cầu phiên | Deny; không tạo session |
| 3 | Minh khai `actorId=admin` trong body | Server vẫn dùng Minh từ authentication |
| 4 | Minh tự đặt `targetAccountId=tenant-admin` ngoài scope | Deny; không cấp impersonation |
| 5 | Client tự gửi `mode=ACT_AS` khi chỉ được view-as | Reject/giữ scope hợp lệ; không mở quyền |
| 6 | Bắt đầu phiên không có ticket hợp lệ | Deny nếu policy yêu cầu ticket |
| 7 | Ticket không liên quan target Lan | Deny |
| 8 | MFA thiếu/hết hiệu lực với mode nhạy cảm | Yêu cầu step-up hoặc Deny |
| 9 | Actor tự phê duyệt phiên cần checker khác | Deny theo SoD |
| 10 | Minh dùng phiên `imp-238` để đọc D42 | Có thể Permit khi Lan cũng có quyền và policy thỏa |
| 11 | Audit đọc D42 ở ca 10 | Ghi actor Minh, effective Lan, imp-238, object, outcome |
| 12 | Event chỉ ghi `performedBy=Lan` | Test phát hiện false attribution |
| 13 | Minh đọc `doc-A-secret` mà Lan không được phép | Deny object-level, không phát nội dung |
| 14 | Minh đọc object tenant B qua imp-238 của A | Deny cross-tenant, không metadata leak |
| 15 | Tenant A có document ID trùng tenant B | Không dùng nhầm object |
| 16 | User bình thường tự truyền `X-Impersonation-Session: imp-238` | Không dùng session của Minh |
| 17 | Người khác đánh cắp ID phiên nhưng không có credential Minh | Không impersonate Lan |
| 18 | Minh gửi `X-On-Behalf-Of: Hoa` ngoài session | Không đổi target bằng header |
| 19 | Token sai issuer/audience dù chứa actor/target | Authentication thất bại |
| 20 | JWT `sub=Lan` không có actor provenance trong thiết kế yêu cầu traceability | Bị từ chối/không sử dụng làm impersonation credential |
| 21 | Claim actor/effective bị sửa trong JWT | Token signature/integrity invalid |
| 22 | API dùng role target nhưng bỏ actor impersonation scope | Test phát hiện bỏ kiểm actor |
| 23 | API chỉ kiểm support role, bỏ target object ACL | Test phát hiện bypass quyền target |
| 24 | Minh `VIEW_AS` gửi `document:update` | Deny, không update |
| 25 | Minh `VIEW_AS` gọi `role:assign` | Deny dù target role có thể quản trị |
| 26 | Minh `ACT_AS` chỉ có `profile:edit_preferences` | Chỉ sửa field allowlist được cấp |
| 27 | PATCH preferences có field `mfaDisabled=true` | Không đổi cấu hình MFA qua mass assignment |
| 28 | Minh thay owner từ target thành actor support | Không được phép tự cấp quyền |
| 29 | Minh gọi `payment:approve` dưới Lan | Deny nếu action bị cấm trong impersonation |
| 30 | Minh từng là maker, impersonate checker khác để approve | SoD so actor thật, Deny |
| 31 | Consent record ghi “Lan đồng ý” từ click của Minh | Không được tạo false-consent event |
| 32 | Data mutation trong `ACT_AS` được cho phép | Lưu actual actor Minh và effective Lan |
| 33 | `created_by`/`updated_by` chỉ ghi target mà không provenance | Regression phát hiện sai attribution |
| 34 | Audit event ghi actor nhưng sai impersonation session ID | Test phát hiện chain provenance sai |
| 35 | Audit required nhưng audit store unavailable khi đọc nhạy cảm | Không phát dữ liệu nếu obligation không thể thỏa |
| 36 | Audit required nhưng ghi DB thành công, audit/outbox rollback | Atomicity contract phát hiện lỗi |
| 37 | PDP trả Deny nhưng notification/job đã enqueue | Test phát hiện protected side effect |
| 38 | Actor quyền impersonation bị revoke khi session đang mở | Session không dùng quyền stale quá SLA |
| 39 | Lan bị suspend trong tenant A | Không dùng imp-238 để bypass target status |
| 40 | Phiên imp-238 hết hạn | Request mới bị từ chối |
| 41 | Security terminate imp-238 | Token/cache cũ không dùng được theo contract |
| 42 | PATCH được Permit trước terminate, commit sau terminate | Recheck/fence theo in-flight SLA |
| 43 | Phiên `ENDED` được đổi trở lại ACTIVE cùng revision | Không hồi sinh authority cũ |
| 44 | Kết thúc phiên rồi UI vẫn hiển thị dữ liệu Lan do response trễ | UI cleanup; backend vẫn chặn request mới |
| 45 | Cache response target Lan tái dùng cho support khác | Không leak do key/projection sai |
| 46 | Cache Permit actor Minh trong imp-238 được dùng ở imp-239 | Không tái sử dụng khác scope/session |
| 47 | Cache decision A dùng ở tenant B | Không tái sử dụng |
| 48 | GraphQL top-level xem D42 đúng, nested secret fields không kiểm | Field-level policy chặn thông tin trái quyền |
| 49 | WebSocket connect khi session ACTIVE, action sau REVOKED | Deny command mới |
| 50 | gRPC nhận header `X-Actor-Id=admin` từ caller không tin cậy | Không dùng header làm actor đáng tin |
| 51 | Support tạo export job có đủ provenance | Job lưu actor/effective/session/tenant/action |
| 52 | Worker chạy job sau khi imp-238 terminate | Recheck/hủy theo contract, không phát artifact trái quyền |
| 53 | Worker ghi `initiator=worker` thay Minh | Test phát hiện mất actor thật |
| 54 | Queue payload tự khai `initiator=Lan` | Không tin actor từ JSON không xác thực |
| 55 | Signed URL dài hạn còn truy cập sau revoke | Hành vi phù hợp TTL/proxy/revocation SLA công bố |
| 56 | Search/RAG lấy chunk `doc-A-secret` vào prompt rồi mới lọc | Test phát hiện leak ở retrieval |
| 57 | Audit viewer không có quyền xem actor/support ticket | Không lộ thông tin nhạy cảm |
| 58 | Security auditor có `impersonation:inspect` | Truy được Minh, Lan, phiên và action history |
| 59 | Minh cố xóa/sửa audit của phiên mình | Không được phép; sự kiện vi phạm được ghi/giám sát |
| 60 | Audit collector mất sự kiện giữa phiên | Monitoring phát hiện gap/outbox failure |
| 61 | Notification đến Lan sau khi support sửa dữ liệu | Attribution chính xác, không tuyên bố Lan tự thao tác |
| 62 | Notification phải che ID nhân viên vì privacy | Vẫn giữ actor định danh trong security audit |
| 63 | Same account nhiều tenant principals | Context tenant principal đúng, không hợp quyền các tenant |
| 64 | Break-glass không có reason/approval cần thiết | Deny hoặc yêu cầu quy trình đúng |
| 65 | Break-glass hợp lệ nhưng hành động ngoài scope | Deny; không trở thành admin toàn năng |
| 66 | Token session hợp lệ nhưng sai actor binding | Deny impersonation |
| 67 | Context trong downstream thiếu `actorId` | Fail closed cho hành động yêu cầu traceability |
| 68 | Context downstream đủ target nhưng thiếu `sessionId` | Không dùng impersonation privilege mà không provenance |
| 69 | API trả `403` sau khi document đã đổi | Test phát hiện side effect sai dù response Deny |
| 70 | Audit đọc dữ liệu sau revocation trái SLA | Synthetic test phát hiện và cảnh báo |

### Cần kiểm gì ngoài HTTP status?

Với mỗi ca, nên xác minh:

- **Session store:** actor/target/tenant/scope/version/trạng thái có đúng không?
- **Resource DB:** object, owner, state, version và field dữ liệu có bị đổi không?
- **Audit:** authenticated actor, effective principal, impersonation session, request/action và outcome có đúng không?
- **Role/tenant grants:** không xuất hiện quyền mới do self-escalation.
- **Queue/outbox:** không tạo job, thông báo hoặc side effect trái phép khi Deny.
- **Worker/storage:** không có artifact/URL được phát ngoài quyền.
- **Cache/search:** không dùng identity/scope/tenant cũ, không lộ snippet/count/field.
- **Thời gian:** session terminate/expiry và in-flight request có tuân theo consistency contract không?

## 32. Bất biến có thể dùng cho property-based testing

```text
Invariant 1 — Attribution:
  Mọi protected action dưới impersonation
  đều có authenticatedActorId và effectivePrincipalId tách biệt.

Invariant 2 — Identity:
  Client không thể thay authenticatedActorId bằng targetUserId,
  header hoặc body.

Invariant 3 — Session binding:
  ImpersonatedAction(s, actor, target, tenant)
  => s.actor == actor AND s.target == target
     AND s.tenant == tenant AND s.status == ACTIVE.

Invariant 4 — Two-sided authorization:
  Permit action trong impersonation
  => actor được phép dùng phiên/scope
     AND effective principal được phép trên resource
     AND action/context/deny/SoD thỏa.

Invariant 5 — Least privilege:
  VIEW_AS không tạo protected mutation hoặc credential grant.

Invariant 6 — SoD:
  Actor thực từng tạo payment không thể tự duyệt bằng cách
  thay effective principal nếu maker-checker policy cấm.

Invariant 7 — Tenant isolation:
  Session tenant != Resource tenant
  => không Permit theo isolation policy thông thường.

Invariant 8 — Revocation:
  Sau mốc phiên không còn hiệu lực,
  không có action mới dựa trên phiên đó được Permit vượt SLA.

Invariant 9 — Audit:
  Side effect đã commit hoặc dữ liệu nhạy cảm đã phát
  => có provenance actor/effective/session và nghĩa vụ audit được bảo đảm.

Invariant 10 — Fail closed:
  Authentication/session/PDP/PIP/obligation không được xác minh
  => protected side effects == 0.

Invariant 11 — Actor visibility controlled:
  Audit xác định được actor bởi người có quyền điều tra,
  nhưng người không có permission inspect không thấy dữ liệu nhạy cảm.

Invariant 12 — No identity aliasing:
  Executor service, initiator actor và effective principal
  không bị ghi đè lẫn nhau khi qua queue/RPC.
```

### Mẫu test TypeScript

Các helper ở đây là **pseudocode cho môi trường kiểm thử**:

```ts
it("preserves actor when updating through impersonation", async () => {
  const session = await tests.createImpersonation({
    actor: "support-minh",
    target: "customer-lan",
    tenant: "tenant-A",
    mode: "ACT_AS",
    actions: ["profile:edit_preferences"]
  });

  await api.as("support-minh")
    .withImpersonation(session.id)
    .patch("/tenants/tenant-A/profiles/lan/preferences", {
      language: "vi"
    })
    .expect(200);

  const event = await audit.latestForSession(session.id);
  expect(event.authenticatedActorId).toBe("support-minh");
  expect(event.effectiveAccountId).toBe("customer-lan");
  expect(event.impersonationSessionId).toBe(session.id);
  expect(event.enforcementOutcome).toBe("COMMITTED");
});

it("denies a stolen impersonation session reference", async () => {
  const session = await tests.createImpersonation({
    actor: "support-minh",
    target: "customer-lan",
    tenant: "tenant-A",
    mode: "VIEW_AS",
    actions: ["document:read"]
  });

  await api.as("unrelated-user")
    .withImpersonation(session.id)
    .get("/tenants/tenant-A/documents/doc-A-42")
    .expect(403);

  expect(await audit.hasDataRelease({
    actor: "unrelated-user",
    sessionId: session.id
  })).toBe(false);
});

it("keeps creator identity during maker-checker approval", async () => {
  const payment = await tests.createPayment({
    makerAccountId: "support-minh",
    tenantId: "tenant-A"
  });
  const session = await tests.createImpersonation({
    actor: "support-minh",
    target: "customer-lan",
    tenant: "tenant-A",
    mode: "ACT_AS",
    actions: ["payment:approve"]
  });
  const before = await db.payments.version("tenant-A", payment.id);

  await api.as("support-minh")
    .withImpersonation(session.id)
    .post("/tenants/tenant-A/payments/" + payment.id + "/approve", {})
    .expect(403);

  expect(await db.payments.version("tenant-A", payment.id))
    .toBe(before);
});
```

Test đầu tiên giả định một phiên `ACT_AS` được phép sửa preferences; trong production phải kiểm session/policy thực và audit atomically. Test self-approval giả định policy **cấm maker tự duyệt**; ngay cả khi test helper tạo session `ACT_AS` cho action đó, domain SoD vẫn phải chặn.

## 33. Bài tập tình huống: log nói “khách hàng tự sửa”

Một hệ thống hỗ trợ triển khai:

```ts
async function impersonate(req, res) {
  const admin = requireLogin(req);
  req.session.currentUser = await users.findById(req.body.targetId);
  return res.json({ success: true });
}

async function updateProfile(req, res) {
  const user = req.session.currentUser;
  await db.profiles.update(user.id, req.body);
  await audit.log({
    actorId: user.id,
    action: "profile:update",
    result: "SUCCESS"
  });
  return res.json({ success: true });
}
```

**Hãy xác định các lỗi:**

1. `requireLogin` không đồng nghĩa `impersonation:begin` được Permit.
2. Không kiểm target/tenant, support ticket, reason, approval hoặc scope.
3. `currentUser` ghi đè actor thực; request sau không biết Minh là actor.
4. Không có session impersonation ID/version/TTL/revocation riêng.
5. Không phân biệt `VIEW_AS` và `ACT_AS`.
6. `updateProfile` dùng `req.body` trực tiếp, có thể sửa owner/MFA/role/credential trái phép.
7. Không check action `profile:update` đúng target/field và ABAC/object policy.
8. Không kiểm target active, tenant, session freshness tại mỗi request.
9. Audit ghi Lan là actor dù Minh thao tác.
10. Audit ghi `SUCCESS` không gắn commit/resource version, có thể không chính xác.
11. Không ghi effective subject, impersonation session, ticket hay executor.
12. Không bảo vệ concurrency, role/ownership change và termination race.
13. Không có chính sách consent/SoD cho action nhạy cảm.
14. Session có thể kéo dài tới khi cookie hết hạn mà không có emergency terminate.
15. Không kiểm dữ liệu đi qua API khác, queue, worker, storage hoặc audit viewer.

### Một thiết kế thay thế

```text
Authentication:
  VerifiedActor = support-minh

Begin impersonation:
  authorize impersonation:begin
  -> resolve target Lan / tenant A
  -> verify ticket, MFA/approval, mode, action scope, TTL
  -> create session imp-238(actor=Minh,target=Lan)
  -> audit start

Per protected action:
  resolve actor Minh + session imp-238 + effective Lan
  -> verify actor binding, tenant, session status/version
  -> check action/mode/scope AND target's object permission
  -> check SoD/ABAC/deny/obligations
  -> conditional enforcement
  -> audit actor=Minh, effective=Lan, outcome

End impersonation:
  revoke session/version, invalidate caches
  -> block new requests and in-flight actions per contract
  -> audit terminate/end
```

**Câu hỏi mở:** Nếu Lan cần được thông báo mỗi lần support xem tài liệu nhạy cảm, bạn sẽ thiết kế **customer-visible message** và **security audit** khác nhau thế nào để vừa minh bạch vừa không để lộ PII của nhân viên/khách hàng không liên quan?

Một câu trả lời hợp lý: thông báo cho Lan về thời điểm, mục đích, loại truy cập và mã ticket có thể dùng khi khiếu nại; giữ actor ID thật trong audit có quyền truy cập hạn chế, có đường tra soát và quyền phê duyệt riêng. Không giả rằng Lan tự thực hiện action.

## 34. Checklist thiết kế và vận hành

- Có định nghĩa rõ **actor thật**, **effective principal**, **target**, **initiator**, **executor** và **impersonation session** chưa?
- Impersonation có action riêng cho begin/use/end/inspect, được kiểm tại server theo tenant/target/scope không?
- Việc cấp phiên có ticket/purpose, MFA/step-up, approval, TTL và chính sách scope phù hợp không?
- Có phân biệt `VIEW_AS` với `ACT_AS`; những action nhạy cảm có allowlist hoặc default deny không?
- Server không cho client tự đặt `actorId`, `targetId`, `role`, `scope`, `tenant` hoặc `sessionVersion` làm bằng chứng quyền chứ?
- Token/session/RPC có bảo vệ issuer, audience, signature, expiry, actor binding và effective principal provenance không?
- Tenant principal/resource được resolve từ nguồn đáng tin, không gộp quyền của support và target bừa bãi không?
- PEP có kiểm cả actor impersonation privilege, quyền target, action/object/ABAC/SoD và obligations không?
- Có kiểm maker–checker theo actor thật, tránh dùng effective user để tự duyệt hoặc tạo consent giả không?
- Mọi thay đổi dữ liệu có ghi **performed_by_actor** và **effective/on_behalf_of**, ngoài old/new version không?
- Audit có liên kết phiên/ticket/action/resource/decision/enforcement; không chỉ event “login as” ở đầu phiên không?
- Audit store có chống sửa/xóa ngoài quyền, bảo vệ retention và không log credential/PII quá mức không?
- UI có banner rõ, chế độ/TTL và cách kết thúc; không coi banner là cơ chế phân quyền không?
- Customer notification và security audit có chính sách hiển thị tách biệt, không ẩn danh actor khỏi audit không?
- Phiên hết hạn/thu hồi có làm token/cache/worker ngừng dùng quyền theo SLA không?
- Có recheck/version fencing cho in-flight write khi impersonation bị terminate không?
- Queue/worker/webhook/GraphQL/gRPC/WebSocket/search/export/download giữ actor/target/scope và áp authorization lại khi cần không?
- Có test BOLA/BFLA, cross-tenant, spoofed header, stolen session reference, role union, consent/SoD bypass và false attribution không?
- Đã test cả response, DB, event, cache, queue, file và audit side effect sau Deny chưa?
- Audit viewer có quyền `impersonation:inspect` riêng và cần thiết, không công khai metadata của nhân viên/khách hàng không?

## Tổng kết

**Không ẩn danh impersonation** là yêu cầu bảo mật và quản trị quan trọng: **người thực sự thao tác phải luôn truy vết được**, kể cả khi hệ thống hiển thị hoặc thực thi action dưới ngữ cảnh quyền của một người khác. **Authenticated actor không được bị thay bằng effective principal** trong audit, lịch sử tạo/sửa, approval, notification hoặc job bất đồng bộ. Đồng thời, việc giữ dấu vết **không yêu cầu công khai danh tính cá nhân cho mọi người**; bảo vệ quyền riêng tư bằng least-privilege access, pseudonymous IDs có khả năng truy vết, audit retention và kiểm soát truy cập phù hợp.

Một implementation đúng không chỉ có banner “đang impersonate”. Nó cần **authentication actor thật, tenant principal, session/scope/approval có hiệu lực, action/object/ABAC/SoD policy và PEP tại server**; kiểm soát token/worker/cache, thu hồi phiên và consistency, đồng thời ghi **decision lẫn enforcement outcome** có actor/effective/session provenance. Kết hợp **deny by default, bảo vệ audit chống sai lệch, phân tách nhiệm vụ và kiểm thử negative scenarios có kiểm side effect**, hệ thống có thể hỗ trợ khách hàng mà không làm mất trách nhiệm cá nhân hoặc tạo đường leo thang quyền qua impersonation.
