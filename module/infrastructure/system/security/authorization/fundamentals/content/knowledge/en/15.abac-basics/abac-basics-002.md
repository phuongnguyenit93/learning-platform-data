# Subject attribute

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Định nghĩa **subject attribute (thuộc tính chủ thể)** trong ABAC, phân biệt với danh tính, role, thuộc tính action, resource và environment.
2. Nhận diện những thuộc tính chủ thể thường dùng: `subjectId`, loại principal, trạng thái tài khoản, phòng ban, cấp độ truy cập, nhóm, membership, tenant scope, trạng thái ủy quyền.
3. Xác minh **nguồn gốc, phạm vi, độ mới và tính toàn vẹn** của dữ liệu chủ thể; tránh tin role, phòng ban hoặc clearance do client tự khai.
4. Viết chính sách kết hợp **RBAC + ABAC + quyền đối tượng/ACL + tenant**, có hành vi từ chối an toàn khi thiếu dữ kiện quan trọng.
5. Xây dựng ví dụ TypeScript cho PDP và PEP ở server, kiểm toán quyết định và kiểm thử các tình huống giả mạo, thay đổi thuộc tính, thu hồi quyền và truy cập vượt tenant.

## 1. Subject attribute là gì?

Trong **Attribute-Based Access Control (ABAC)**, quyết định cấp quyền được đưa ra dựa trên **các thuộc tính đã được xác minh** của chủ thể, hành động, tài nguyên và ngữ cảnh thực thi. Một biểu thức tổng quát:

```text
decision = evaluatePolicy(
  subjectAttributes,
  actionAttributes,
  resourceAttributes,
  environmentAttributes
)
```

**Subject attribute** là một dữ kiện mô tả **chủ thể đang yêu cầu thực hiện hành động**. Chủ thể (subject/principal) có thể là người dùng, service, workload, job chạy nền hoặc một thực thể đã được hệ thống xác thực.

Ví dụ, Lan đăng nhập vào hệ thống quản lý tài liệu của tenant North. Các thông tin về Lan có thể bao gồm:

```json
{
  "subjectId": "user:lan",
  "principalType": "user",
  "accountEnabled": true,
  "clearance": "confidential",
  "membershipAtNorth": {
    "active": true,
    "role": "editor",
    "departmentId": "finance"
  }
}
```

Đây là **ví dụ mô hình dữ kiện bên trong server**, không phải payload mà client có thể tự gửi để được cấp quyền. `subjectId` phải đến từ xác thực hợp lệ; `clearance`, `departmentId`, `role` và trạng thái membership phải đến từ các nguồn dữ liệu được quản lý có thẩm quyền.

Những thuộc tính này giúp trả lời câu hỏi: **“Ai đang yêu cầu và chủ thể đó có những đặc điểm đáng tin nào liên quan đến chính sách?”** Chúng **không thể tự trả lời** rằng Lan được xem một tài liệu bất kỳ. Cần kết hợp action thật, tenant, trạng thái, phân loại, chủ sở hữu/ACL của tài liệu và điều kiện ngữ cảnh.

## 2. Subject, subject ID và subject attributes không đồng nghĩa

Một principal có **danh tính**, còn ABAC sử dụng **thuộc tính** liên kết với principal ấy. Một số thuộc tính có thể thay đổi theo thời gian hoặc theo tenant.

| Khái niệm | Câu hỏi | Ví dụ | Cảnh báo |
| --- | --- | --- | --- |
| **Principal/subject** | Thực thể nào gửi yêu cầu? | User Lan hoặc service export | Không chỉ dựa vào tên hiển thị |
| **Subject identifier** | Định danh ổn định đã xác thực? | `user:lan` | Header `X-User-ID` do client gửi không phải bằng chứng |
| **Subject attribute** | Chủ thể có đặc điểm/quyền liên quan nào? | `accountEnabled`, `clearance`, `departmentId` | Cần nguồn, phạm vi và thời điểm hợp lệ |
| **Role assignment** | Được cấp role nào trong phạm vi nào? | `editor@North` | Role ở North không dùng ở South |
| **Active role** | Session/ngữ cảnh hiện kích hoạt role nào? | `editor` active | Assignment không nhất thiết đồng nghĩa activation |
| **Resource attribute** | Đối tượng được tác động có đặc điểm gì? | `document.classification`, `ownerId` | Không lấy phân loại/owner từ body client |
| **Environment attribute** | Yêu cầu diễn ra trong điều kiện gì? | MFA vừa xác minh, thời gian server | Không coi timestamp hoặc MFA do client tự khai là đáng tin |

Ví dụ, `departmentId="finance"` là thuộc tính gắn với chủ thể hoặc membership của chủ thể; `document.departmentId="finance"` là thuộc tính của **tài nguyên**. Chính sách có thể so sánh hai giá trị. Nếu chỉ tồn tại một trong hai giá trị, việc kiểm tra “cùng phòng ban” **chưa đủ dữ kiện** để cho phép.

Tương tự, `clearance="confidential"` mô tả **mức được phép truy cập của chủ thể**; `classification="confidential"` mô tả **độ nhạy của tài liệu**. Hai giá trị cùng cách viết nhưng mang **vai trò khác nhau** trong công thức quyết định.

## 3. Các nhóm subject attribute thường gặp

| Nhóm | Thuộc tính minh họa | Cách sử dụng thích hợp |
| --- | --- | --- |
| **Định danh** | `subjectId`, `principalType` | Gắn request, kiểm tra ACL, phân biệt user/service |
| **Tình trạng tài khoản** | `accountEnabled`, `locked`, `employmentStatus` | Từ chối người dùng không còn hoạt động |
| **Cơ cấu tổ chức** | `departmentId`, `costCenter`, `teamId` | Giới hạn tài liệu theo phòng ban/dự án |
| **Vai trò và nhóm** | `roleAtTenant`, `groupIds` | Kết hợp RBAC/group policy với ABAC |
| **Phạm vi tổ chức** | `tenantMembership`, `orgId`, `projectMembership` | Chống dùng quyền từ tenant khác |
| **Cấp quyền dữ liệu** | `clearance`, `dataAccessTier` | So sánh với phân loại tài nguyên |
| **Cấp phê duyệt** | `approvalLimit`, `spendingAuthority` | Kiểm tra hạn mức trên đúng action và đơn vị |
| **Trạng thái ủy quyền** | `delegationScope`, `delegationExpiresAt` | Giới hạn service/job thực hiện thay actor |
| **Thuộc tính workload** | `serviceId`, `serviceEnvironment`, `allowedTaskType` | Giới hạn nhiệm vụ của service và tác vụ nền |

Các tên thuộc tính trên chỉ là **minh họa**. Mỗi tổ chức cần định nghĩa **schema, kiểu, nguồn và ngữ nghĩa**. Chẳng hạn, `approvalLimit=50000000` không an toàn nếu không rõ đơn vị tiền, tenant và loại khoản chi áp dụng.

### Thuộc tính tương đối ổn định và thuộc tính biến động

Một số thuộc tính đổi ít, như mã định danh nhân viên; số khác đổi nhanh, như membership còn hiệu lực, khóa tài khoản, trạng thái người được ủy quyền. Không nên cho tất cả cùng một TTL cache.

- **Tương đối ổn định:** principal type, mã nhân viên đã được cấp; vẫn cần xác minh nguồn và vòng đời.
- **Biến động theo quản trị:** phòng ban, role, group, clearance, hạn mức. Cần phương án đồng bộ, phát hiện cập nhật và thu hồi.
- **Biến động theo phiên/ngữ cảnh:** active role, session strength, delegation đang dùng. Những yếu tố này có thể được mô hình hóa như subject/session/context attributes tùy engine.

**Ranh giới phân loại không tuyệt đối.** Một ABAC engine có thể coi xác thực đa yếu tố là thuộc tính ngữ cảnh, engine khác đặt nó trong thuộc tính phiên của subject. Quan trọng là policy hiểu **ai phát hành, áp dụng vào principal/session nào và còn mới hay không**, chứ không chỉ chọn tên trường.

## 4. Nguồn dữ liệu đáng tin cho subject attributes

Một thuộc tính chỉ có giá trị bảo mật khi hệ thống có thể chứng minh nguồn cung cấp và phạm vi áp dụng. Luồng thường gặp:

```mermaid
flowchart TD
    C[Client gửi request] --> PEP[PEP: xác thực request và xác định action]
    PEP --> ID[Identity provider / session]
    PEP --> PIP[PIP: HR, membership, role và grant store]
    PEP --> DB[DB nghiệp vụ: resource thật]
    ID --> A[Subject ID đã xác minh]
    PIP --> B[Subject attributes có nguồn tin cậy]
    DB --> D[Resource attributes]
    A --> PDP[PDP đánh giá policy]
    B --> PDP
    D --> PDP
    PEP --> PDP
    PDP --> DEC{Quyết định cuối PERMIT?}
    DEC -->|Không| DENY[PEP từ chối, audit]
    DEC -->|Có| ALLOW[PEP thực thi với guard ở server]
```

**PIP (Policy Information Point)** có thể là hệ thống danh tính, kho membership/role, HR directory hoặc service quản lý grant. PIP cung cấp dữ kiện; **PDP (Policy Decision Point)** đánh giá chính sách; **PEP (Policy Enforcement Point)** phải cưỡng chế kết quả; **PAP (Policy Administration Point)** quản trị cấu hình và vòng đời policy.

| Thuộc tính | Nguồn nên dùng | Điều cần kiểm tra |
| --- | --- | --- |
| `subjectId` | Session/token được xác minh bởi server | Chữ ký/phiên, issuer, audience, expiry, identity gắn đúng request |
| `accountEnabled` | Identity directory hoặc account service | Trạng thái hiện tại và thời điểm có hiệu lực |
| `departmentId` | HR directory hoặc membership store được quản trị | Thuộc cùng actor, tenant và namespace của tổ chức |
| `roleAtTenant` | Role binding/membership đã xác minh | Đúng `subjectId + tenantId`, còn active, không bị revoke |
| `clearance` | Hệ thống phê duyệt cấp truy cập | Thuộc actor, cấp độ hợp lệ, phiên bản và độ mới |
| `groupIds` | Directory/group service có thẩm quyền | Quy tắc nhóm lồng nhau, thu hồi, phạm vi tenant |
| `serviceEnvironment` | Workload identity và deployment metadata tin cậy | Không lấy từ query/header của caller |
| `delegationScope` | Delegation/job record do server phát hành | Đúng người khởi tạo, action, tenant, resource và hạn dùng |

**JWT được ký hợp lệ không tự chứng minh claim quyền còn mới.** Token có thể hợp lệ về chữ ký nhưng role đã bị thu hồi, hoặc `audience` của token dành cho dịch vụ khác. Với quyền nhạy cảm cần yêu cầu về độ mới, introspection, permission epoch hoặc tra cứu lại nguồn có thẩm quyền.

Một cờ `trusted=true` do client gửi cũng không chứng minh được gì. Tin cậy phải là **thuộc tính của quá trình xác minh**, không phải lời tự khai của request.

## 5. Thuộc tính chủ thể phải có phạm vi (scope)

Ví dụ Lan thuộc hai tenant:

```text
principalId = user:lan

tenant North:
  role = editor
  department = finance
  membership = active

tenant South:
  role = viewer
  department = support
  membership = active
```

Nếu ứng dụng lưu một trường toàn cục `subject.role = "editor"` rồi dùng ở mọi tenant, Lan có thể vô tình được sửa dữ liệu ở South dù tại đây Lan chỉ là viewer.

**Thuộc tính hiệu lực** khi xét yêu cầu North phải được xác định từ **đúng assignment và membership North**; request South cần dữ kiện South riêng. Ngay cả `clearance` toàn cục cũng phải được policy đối chiếu xem có áp dụng tại tenant/resource cụ thể không.

| Yêu cầu | Subject attribute cần kiểm tra | Kết luận |
| --- | --- | --- |
| `document:update` tại North | `roleAtNorth=editor`, department North và ACL | Có thể cho phép nếu các điều kiện khác đạt |
| `document:update` tại South | `roleAtSouth=viewer` | Không dùng role editor của North để cấp quyền |
| `document:read` tài liệu D42 của North | Membership North, clearance và quyền cấp D42 | Role chỉ là một thành phần của policy |
| `invoice:approve` hóa đơn I17 của North | Role approver, hạn mức, trạng thái và người lập | Có thể cần cấm tự phê duyệt |
| Worker đọc tài liệu North thay Lan | Service principal, delegated actor, tenant và job scope | Quyền service không được mở rộng quyền của Lan |

Tenant trong URL/body chỉ là **đích mà caller yêu cầu**. Server phải đối chiếu `resource.tenantId` từ DB, `membership.tenantId` từ PIP và tenant đang được xử lý. Không coi client đã gửi cùng một chuỗi `tenantId` ở hai vị trí là bằng chứng hợp lệ.

## 6. Kết hợp subject attributes với action, resource và environment

Một policy ABAC không chỉ kiểm tra “Lan ở phòng Finance”. Ví dụ quy định khi xem/xuất tài liệu:

1. Actor đã xác thực, tài khoản còn hoạt động.
2. Actor có membership tại đúng tenant tài liệu.
3. Active role của actor cho phép action `document:read` hoặc `document:export`.
4. `membership.departmentId` phải trùng `document.departmentId`.
5. `subject.clearance` đủ cao so với `document.classification`.
6. Actor là owner, có ACL chia sẻ, hoặc tài liệu được đánh dấu `visibility=department`.
7. Tài liệu còn `active` và các thuộc tính quyền bắt buộc lấy được từ nguồn tin cậy.
8. Với `document:export` hoặc tài liệu `confidential`, policy ví dụ yêu cầu MFA được xác minh trong **5 phút gần nhất**.

**Đây là chính sách minh họa**, không phải quy định phổ quát rằng mọi tổ chức đều cần kiểm tra cùng phòng ban hay MFA cho tất cả tài liệu confidential.

| Thành phần ABAC | Ví dụ | Vai trò |
| --- | --- | --- |
| **Subject** | Lan active, clearance confidential, membership editor tại North, department finance | Khả năng và tình trạng của actor |
| **Action** | `document:read` hoặc `document:export` | Hành động nghiệp vụ mà server thực sự xử lý |
| **Resource** | D42 thuộc North, department finance, classification confidential, owner Lan, active | Đối tượng được yêu cầu |
| **Environment/context** | MFA được xác minh 2 phút trước, thời gian server | Điều kiện bổ sung |

Các điều kiện thường được kết hợp bằng logic **AND**:

```text
PERMIT nếu:
  authenticated(subject)
  AND subject.accountEnabled
  AND membership.activeFor(subject, tenant)
  AND roleAllows(action)
  AND resource.tenantId == tenant
  AND membership.departmentId == resource.departmentId
  AND clearanceRank(subject.clearance)
      >= classificationRank(resource.classification)
  AND (owner OR objectACL OR resource.visibility == department)
  AND resource.status == active
  AND (nếu policy yêu cầu MFA thì recentVerifiedMFA)

Mọi trường hợp còn lại: KHÔNG cấp PERMIT.
```

**Không có một điều kiện duy nhất nào bảo đảm đủ quyền.** Role editor không được vượt clearance; clearance confidential không được vượt tenant; thuộc cùng phòng ban không được vượt ACL của tài liệu private; MFA hợp lệ không thay thế quyền nghiệp vụ.

### Ma trận ví dụ

Giả sử D42 ở North/Finance, phân loại `confidential`, do Lan sở hữu, đang `active`.

| Actor và tình huống | Action | Kỳ vọng |
| --- | --- | --- |
| Lan active, editor North, Finance, clearance confidential, MFA mới | `document:export` | `PERMIT` |
| Lan cùng dữ kiện nhưng MFA cách đây 2 giờ | `document:export` | `DENY` |
| Minh viewer North, Finance, clearance internal, có ACL | `document:read` D42 | `DENY` do clearance |
| Hòa editor South, Finance, clearance confidential | `document:read` D42 | `DENY` do tenant |
| Bình viewer North, Sales, clearance confidential, được share D42 | `document:read` D42 | `DENY` do chính sách phòng ban |
| Mai viewer North, Finance, clearance confidential nhưng D42 private và không có ACL | `document:read` D42 | `DENY` |

Nếu nghiệp vụ muốn người được share khác phòng ban vẫn đọc được, cần **thay chính sách minh bạch** (ví dụ thêm ngoại lệ có phê duyệt), không âm thầm xóa điều kiện phòng ban khi triển khai.

## 7. ABAC không đồng nghĩa RBAC; role cũng có thể là subject attribute

**RBAC** thường cấp permission thông qua các role như editor/viewer. **ABAC** sử dụng biểu thức từ nhiều thuộc tính, ví dụ department, classification, tenant, status và thời gian. Hai mô hình có thể **kết hợp**, không cần thay thế nhau.

| Điều kiện | RBAC thuần | Kết hợp ABAC |
| --- | --- | --- |
| `editor` có `document:export`? | Có theo permission mapping | Có thể, **nếu** tenant, clearance, ACL, trạng thái và MFA hợp lệ |
| `viewer` có `document:read`? | Có theo role | Chỉ trên những đối tượng đúng phạm vi và phân loại |
| Actor làm việc ở Finance | Không nhất thiết được xét | `subject.departmentId == resource.departmentId` |
| Actor clearance internal | Không có sẵn trong role cơ bản | Không đọc resource phân loại confidential |
| Role North dùng ở South | Dễ lỗi nếu role toàn cục | Buộc so membership tenant và tenant resource |

Một số engine ABAC biểu diễn `roles` như một tập subject attributes, nhưng việc **được gán role** và việc **kích hoạt role** (nếu hệ thống có role activation) vẫn phải được phân biệt. Không truyền tất cả assigned roles vào PDP như thể chúng đều đang active khi policy yêu cầu role activation.

Thêm thuộc tính cũng làm tăng độ phức tạp: cần quản trị nguồn dữ liệu, cách kết hợp điều kiện, loại dữ liệu, fallback và kiểm thử. **Càng nhiều attribute không có nguồn tin cậy, nguy cơ quyết định sai càng cao.**

## 8. Thiết kế schema và vòng đời subject attributes

Một bảng kiểm thiết kế cho từng thuộc tính:

| Câu hỏi | Ví dụ câu trả lời tốt |
| --- | --- |
| **Tên và kiểu?** | `clearance: "public" \| "internal" \| "confidential"` |
| **Được quản lý ở đâu?** | Kho clearance do nhóm an ninh dữ liệu phê duyệt |
| **Gắn với ai?** | `subjectId` ổn định từ IdP, không theo tên hiển thị |
| **Phạm vi?** | `roleAtTenant` ràng buộc subject và tenant |
| **Có thời hạn?** | Grant expiresAt hoặc membershipVersion có hiệu lực |
| **Độ mới?** | Max age theo rủi ro; quyền nhạy cảm cần tra cứu mới hơn |
| **Ai có quyền thay?** | Workflow quản lý riêng có audit và phê duyệt |
| **Thiếu/sai/mâu thuẫn thì sao?** | Không cấp quyền; lỗi đánh giá hoặc deny rõ lý do |
| **Có cần tối thiểu dữ liệu?** | PDP chỉ nhận trường thực sự cần cho action/resource |
| **Kiểm thử ra sao?** | Các tổ hợp role, tenant, clearance, ACL và revoke |

Ví dụ, chuỗi `"Confidential"` khác `"confidential"`. Nếu code tự đoán giá trị hoặc so sánh thứ tự chuỗi để xác định clearance, nó có thể cấp quyền sai. Hãy dùng enum/allowlist và một **bảng thứ bậc rõ ràng**.

```ts
type Classification = "public" | "internal" | "confidential";

const clearanceRank: Record<Classification, number> = {
  public: 0,
  internal: 1,
  confidential: 2,
};

// Đầu vào là các giá trị đã được runtime validation và PIP xác minh;
// bản thân annotation TypeScript không thay cho bước kiểm chứng đó.
function hasSufficientClearance(
  subjectClearance: Classification,
  documentClassification: Classification
): boolean {
  return clearanceRank[subjectClearance] >=
    clearanceRank[documentClassification];
}
```

Đoạn trên là biểu thức minh họa dùng biến đã được xác minh ở phạm vi chứa nó. Trong hệ thống thật, sự so sánh cấp độ không phải lúc nào cũng là thứ tự tuyến tính: một số nhãn dữ liệu đòi **category/compartment**, consent hoặc quyền dự án riêng; role “confidential” không tự mở tất cả dữ liệu confidential.

## 9. Xây dựng facts tin cậy và đánh giá quyền

Trước khi PDP so sánh các thuộc tính, PEP và PIP cần bảo đảm:

1. **Principal đã xác thực:** Session/token thực sự gắn với actor; xác minh issuer, audience và thời hạn khi dùng token.
2. **Action từ server:** `document:export` được ánh xạ bởi handler, không dùng giá trị `action=document:read` do client tự gửi.
3. **Resource từ DB:** Tài liệu thật đúng `id + tenantId`, cùng classification, department, owner, ACL và status chính xác.
4. **Subject attributes từ PIP:** Account, clearance, membership, department được tra cứu bằng `subjectId` đã xác thực, không bằng ID do client tự khai.
5. **Độ mới và tính toàn vẹn:** Không dùng membership hoặc clearance đã bị revoke/expiry theo yêu cầu nhất quán; xử lý mâu thuẫn/thiếu dữ liệu an toàn.
6. **Context từ server/IdP:** Đồng hồ server, thời điểm MFA đã xác minh và các điều kiện environment khác có nguồn tin cậy.
7. **PEP cưỡng chế:** Chỉ quyết định cuối `PERMIT` mới được tiếp tục đọc/ghi, áp dụng obligation và bảo vệ bất biến khi thực thi.

```mermaid
sequenceDiagram
    actor U as Lan / Client
    participant PEP as API + PEP
    participant ID as Identity Provider
    participant PIP as Subject attribute PIP
    participant DB as Document DB
    participant PDP as Policy Decision
    U->>PEP: POST /tenants/North/documents/D42/export
    PEP->>ID: Xác minh token/phiên và MFA
    ID-->>PEP: Verified principal user:lan
    PEP->>PIP: Load subject + membership tại North
    PIP-->>PEP: enabled, clearance, department, role
    PEP->>DB: Load D42 trong tenant North
    DB-->>PEP: Resource facts đã được xác minh
    PEP->>PDP: subject, action, resource, context
    PDP-->>PEP: PERMIT/DENY + reason, policyVersion
    alt Quyết định cuối PERMIT
        PEP->>DB: Tạo export có kiểm tra scope/phiên bản
        PEP-->>U: Kết quả hợp lệ
    else Không có PERMIT
        PEP-->>U: Từ chối, không xuất dữ liệu
    end
```

**Điểm quan trọng:** Attribute là **dữ liệu đầu vào** của policy; PDP không thể cứu một hệ thống nếu PEP truyền thuộc tính giả. Ngược lại, PDP trả `DENY` đúng mà đường export khác không gọi PEP vẫn có thể gây rò rỉ. Cần cả **nguồn dữ kiện đúng** lẫn **điểm cưỡng chế trên mọi đường truy cập**.

## 10. Ví dụ TypeScript: PDP dùng subject attributes

Chính sách ví dụ sau xét `document:read` và `document:export`. Subject có `clearance`; membership chứa department và role theo tenant. Resource có phân loại, department, owner/ACL, trạng thái. Với export hoặc tài liệu confidential, policy yêu cầu MFA trong 5 phút.

### 10.1. Hợp đồng dữ liệu

```ts
type Classification = "public" | "internal" | "confidential";
type TenantRole = "viewer" | "editor";
type DocumentAction = "document:read" | "document:export";
type Effect = "PERMIT" | "DENY";

type SubjectAttributes = {
  id: string;                   // Chủ thể đã xác thực.
  kind: "user";
  accountEnabled: boolean;
  clearance: Classification;   // Nguồn quản lý clearance.
  fetchedAtMs: number;         // Thời điểm PIP lấy dữ kiện đáng tin.
};

type TenantMembership = {
  subjectId: string;
  tenantId: string;
  active: boolean;
  role: TenantRole;
  departmentId: string;        // Thuộc tính chủ thể tại tenant.
  fetchedAtMs: number;
};

type DocumentResource = {
  id: string;
  tenantId: string;
  departmentId: string;
  ownerId: string;
  sharedWith: string[];
  visibility: "private" | "department";
  classification: Classification;
  status: "active" | "archived";
  version: number;
};

type VerifiedContext = {
  verifiedPrincipalId: string;
  activeTenantId: string;
  nowMs: number;               // Đồng hồ server.
  verifiedMfaAtMs: number | null; // Từ IdP/session đáng tin.
};

type Facts = {
  subject: SubjectAttributes | null;
  membership: TenantMembership | null;
  action: string;
  resource: DocumentResource | null;
  context: VerifiedContext | null;
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "documents-subject-abac-v1";
const ATTRIBUTE_MAX_AGE_MS = 60_000;
const MFA_MAX_AGE_MS = 5 * 60_000;

const LEVEL: Record<Classification, number> = {
  public: 0,
  internal: 1,
  confidential: 2,
};

function isClassification(value: unknown): value is Classification {
  return value === "public" ||
    value === "internal" ||
    value === "confidential";
}

function isFresh(fetchedAtMs: number, nowMs: number): boolean {
  return Number.isSafeInteger(fetchedAtMs) &&
    fetchedAtMs >= 0 &&
    fetchedAtMs <= nowMs &&
    nowMs - fetchedAtMs <= ATTRIBUTE_MAX_AGE_MS;
}

function result(effect: Effect, reason: string): Decision {
  return { effect, reason, policyVersion: POLICY_VERSION };
}
```

### 10.2. Chính sách đọc/xuất tài liệu

```ts
function evaluateDocumentAccess(facts: Facts): Decision {
  const { subject, membership, resource, context, action } = facts;

  if (action !== "document:read" && action !== "document:export") {
    return result("DENY", "UNSUPPORTED_ACTION");
  }
  if (!subject || subject.kind !== "user" ||
      subject.accountEnabled !== true ||
      typeof subject.id !== "string" || !subject.id ||
      !isClassification(subject.clearance)) {
    return result("DENY", "INVALID_SUBJECT");
  }
  if (!context ||
      context.verifiedPrincipalId !== subject.id ||
      typeof context.activeTenantId !== "string" ||
      !context.activeTenantId ||
      !Number.isSafeInteger(context.nowMs) ||
      context.nowMs < 0) {
    return result("DENY", "UNTRUSTED_CONTEXT");
  }
  if (!membership || membership.active !== true ||
      membership.subjectId !== subject.id ||
      membership.tenantId !== context.activeTenantId ||
      (membership.role !== "viewer" && membership.role !== "editor") ||
      typeof membership.departmentId !== "string" ||
      !membership.departmentId) {
    return result("DENY", "NO_VALID_TENANT_MEMBERSHIP");
  }
  if (!isFresh(subject.fetchedAtMs, context.nowMs) ||
      !isFresh(membership.fetchedAtMs, context.nowMs)) {
    return result("DENY", "STALE_SUBJECT_ATTRIBUTES");
  }

  if (!resource ||
      typeof resource.id !== "string" || !resource.id ||
      typeof resource.tenantId !== "string" ||
      resource.tenantId !== context.activeTenantId ||
      typeof resource.departmentId !== "string" ||
      !resource.departmentId ||
      typeof resource.ownerId !== "string" || !resource.ownerId ||
      !Array.isArray(resource.sharedWith) ||
      !resource.sharedWith.every(id => typeof id === "string" && !!id) ||
      (resource.visibility !== "private" &&
       resource.visibility !== "department") ||
      !isClassification(resource.classification) ||
      !Number.isSafeInteger(resource.version) ||
      resource.version < 0) {
    return result("DENY", "INVALID_OR_OTHER_TENANT_RESOURCE");
  }
  if (resource.status !== "active") {
    return result("DENY", "RESOURCE_NOT_ACTIVE");
  }
  if (membership.departmentId !== resource.departmentId) {
    return result("DENY", "DEPARTMENT_MISMATCH");
  }
  if (LEVEL[subject.clearance] < LEVEL[resource.classification]) {
    return result("DENY", "INSUFFICIENT_CLEARANCE");
  }

  const hasObjectAccess =
    resource.ownerId === subject.id ||
    resource.sharedWith.includes(subject.id) ||
    resource.visibility === "department";
  if (!hasObjectAccess) {
    return result("DENY", "NO_OBJECT_ACCESS");
  }
  // Viewer được read theo policy minh họa; export cần role editor.
  if (action === "document:export" &&
      membership.role !== "editor") {
    return result("DENY", "EXPORT_REQUIRES_EDITOR");
  }

  const requiresMfa =
    action === "document:export" ||
    resource.classification === "confidential";
  if (requiresMfa) {
    const mfaAt = context.verifiedMfaAtMs;
    if (!Number.isSafeInteger(mfaAt) ||
        typeof mfaAt !== "number" ||
        mfaAt > context.nowMs ||
        context.nowMs - mfaAt > MFA_MAX_AGE_MS) {
      return result("DENY", "RECENT_MFA_REQUIRED");
    }
  }

  return result("PERMIT", "ABAC_CONDITIONS_MET");
}
```

**Cách đọc code:** `subject.clearance` và `membership.departmentId` là **subject attributes**; `resource.classification` và `resource.departmentId` là **resource attributes**. Role `viewer/editor` thể hiện phần RBAC; so sánh clearance/department là ABAC; owner/`sharedWith` là quyền cấp đối tượng; `tenantId` và MFA là các điều kiện phạm vi/ngữ cảnh.

Đây là **PDP thuần**. Nó nhận facts nội bộ để tính kết quả, **không tự xác thực JWT, không đọc database, không thực hiện export**. TypeScript union không tự kiểm tra JSON runtime: ví dụ vẫn cần **schema validation hoàn chỉnh ở PEP/PIP**. Các timestamp freshness chỉ có ý nghĩa nếu do hệ thống đáng tin gán; client tự gửi `fetchedAtMs=Date.now()` không làm dữ liệu trở nên đáng tin.

Để đơn giản, code trả `DENY` khi facts không hợp lệ. Engine policy đầy đủ có thể phân biệt `INDETERMINATE` khi PIP lỗi và `NOT_APPLICABLE` khi rule ngoài phạm vi; **PEP vẫn không được thực thi nếu không có quyết định cuối `PERMIT`**.

## 11. PEP: nạp subject attributes từ nguồn tin cậy

Endpoint minh họa sau buộc action `document:export` tại server và truy vấn dữ liệu theo tenant thật. **Không** nhận role, department, clearance hoặc ACL từ body.

```ts
// PSEUDOCODE: helper và database là giao diện minh họa.
async function exportDocumentHandler(request) {
  const identity = await verifyUserSession(request);
  if (!identity) return http(401);

  const path = parseDocumentPathStrict(request.params);
  if (!path.ok) return http(422);
  const { tenantId, documentId } = path.value;

  // Những trường này phải do server/PIP tạo sau xác minh actor.
  let subject: SubjectAttributes | null;
  let membership: TenantMembership | null;
  let resource: DocumentResource | null;
  try {
    subject = await pip.loadSubjectAttributes(identity.subjectId);
    membership = await pip.loadTenantMembership(identity.subjectId, tenantId);
    resource = await db.documents.findFirst({
      where: { id: documentId, tenantId },
    });
  } catch (error) {
    auditAttributeLoadFailure({ actorId: identity.subjectId, tenantId });
    return http(503); // PIP lỗi: không cho export.
  }
  if (!resource) return http(404);

  const facts: Facts = {
    subject,
    membership,
    action: "document:export", // Không cho client tự chọn read.
    resource,
    context: {
      verifiedPrincipalId: identity.subjectId,
      activeTenantId: tenantId,
      nowMs: trustedServerNowMs(),
      verifiedMfaAtMs: identity.mfaVerifiedAtMs,
    },
  };

  let decision: Decision;
  try {
    decision = evaluateDocumentAccess(facts);
  } catch (error) {
    auditPolicyFailure({ actorId: identity.subjectId, documentId });
    return http(503); // Không có PERMIT hợp lệ.
  }

  auditAuthorizationDecision({
    actorId: identity.subjectId,
    tenantId, documentId,
    action: facts.action,
    decision,
  });
  if (decision.effect !== "PERMIT") return http(403);

  // Hàm thực thi phải bảo vệ lại tenant, clearance/permission,
  // ACL và version theo hợp đồng thu hồi tại điểm đọc/xuất.
  return exportWithRevalidatedGuards({
    actorId: identity.subjectId,
    tenantId,
    documentId,
    expectedVersion: resource.version,
  });
}
```

**Đây là pseudocode, không phải endpoint chạy độc lập.** `verifyUserSession` phải xác minh session/issuer/audience phù hợp; PIP phải truy vấn **theo principal ID đã xác thực**, không theo `subjectId` client khai. `loadTenantMembership` phải trả grant ở **đúng tenant**. `exportWithRevalidatedGuards` cần xử lý TOCTOU khi account bị khóa, clearance/membership bị thay đổi hoặc tài liệu đổi classification/owner trước khi export.

Với export lớn hoặc job chạy nền, phải thiết kế rõ **thời điểm quyền có hiệu lực**: tại lúc yêu cầu, lúc worker bắt đầu đọc, và/hoặc trong suốt quá trình đọc tùy rủi ro. Không được để `service:export-worker` dùng đặc quyền rộng để xuất tài liệu ngoài phạm vi actor đã được ủy quyền.

## 12. Vấn đề độ mới, cache và thu hồi thuộc tính

Subject attributes **không bất biến**. Chúng có thể thay đổi ngay giữa hai request, hoặc trong một request dài.

| Thay đổi | Nguy cơ | Biện pháp |
| --- | --- | --- |
| Tài khoản Lan bị khóa | Dùng token còn hạn để truy cập | Kiểm tra account status với độ mới phù hợp |
| Lan chuyển từ Finance sang Sales | Cache department cũ vẫn khớp tài liệu Finance | Invalidate/reload attributes và đánh giá lại |
| Clearance giảm từ confidential xuống internal | Tiếp tục đọc tài liệu confidential | Thu hồi quyền/cache; policy xét version hoặc nguồn cập nhật |
| Role editor ở North bị thu hồi | Permission từ JWT/role cache cũ vẫn dùng được | Kiểm tra membership version/epoch hoặc TTL phù hợp |
| Tenant membership bị xóa | Vẫn truy cập dữ liệu tenant cũ | Xác minh đúng tenant lúc dùng quyền |
| Document đổi phân loại hoặc owner | Quyết định `PERMIT` từ bản ghi cũ | Conditional query, version/revalidation ở điểm thực thi |
| Policy thay đổi | Cache quyết định áp policy cũ | Đưa policy version vào cơ chế quản lý cache và hiệu lực |

Ví dụ `ATTRIBUTE_MAX_AGE_MS=60_000` trong code là **giả định minh họa**, không phải bảo đảm thu hồi tức thời. Nếu nghiệp vụ cần chặn ngay sau khi clearance giảm, phải có giao thức revoke/invalidation mạnh hơn, hoặc tái xác minh ở nguồn quyền có thẩm quyền tại lúc truy cập. Không có một TTL cố định phù hợp cho mọi dữ liệu và mức độ rủi ro.

**Cache key phải bao gồm các chiều quyết định:** subject, tenant, action, resource, policy/grant version và thuộc tính phụ thuộc. Cache `PERMIT` chỉ theo `userId` có thể mở quyền sai khi actor chuyển tenant, đổi action hoặc tài nguyên.

## 13. Các lỗ hổng liên quan subject attributes

| Sai lầm | Hậu quả | Cách ngăn chặn |
| --- | --- | --- |
| API tin `{"clearance":"confidential"}` trong body | Client tự nâng cấp truy cập | Nạp clearance từ PIP đáng tin |
| Tin `X-Department: finance` không xác minh | Vượt điều kiện cùng phòng ban | Chỉ dùng attribute qua nguồn server quản trị |
| Dùng role global tại mọi tenant | Leo thang quyền xuyên tenant | Membership và active role gắn tenant |
| Token ký đúng nhưng quyền đã revoke | Truy cập sau thu hồi | TTL/epoch/introspection/revalidation đúng hợp đồng |
| Thiếu subject attribute mà dùng giá trị mặc định cao | `clearance=confidential` khi PIP lỗi | Deny/fail closed; không suy giá trị thuận lợi |
| So sánh `clearance` bằng chuỗi/kiểu động | Quyết định cấp độ sai | Schema enum, bảng thứ bậc và kiểm thử |
| Dùng tên hiển thị làm `subjectId` | Nhầm người, chiếm quyền do trùng/đổi tên | ID ổn định từ identity system |
| Chỉ kiểm tra department, không kiểm tra ACL | Truy cập tài liệu private cùng phòng ban | Kết hợp điều kiện cấp đối tượng |
| Chỉ kiểm tra owner, không kiểm tra classification | Xem dữ liệu vượt clearance | Áp mọi điều kiện bắt buộc |
| Kiểm tra tài liệu D42 nhưng đọc D43 | BOLA/IDOR dù PDP đúng | Gắn resource ID từ policy đến thao tác thật |
| Gộp subject và service identity khi làm thay user | Confused deputy, export vượt quyền actor | Tách actor, executor, delegation scope |
| Chỉ chặn trong UI, không có PEP server | API vẫn bị gọi trực tiếp | Enforcement ở mọi đường REST/gRPC/worker |
| Ghi logs đầy đủ claim/HR profile | Lộ thông tin nhân sự, ACL | Chỉ log dữ kiện cần thiết, giới hạn truy cập |

**Điểm cốt lõi:** ABAC thất bại không chỉ vì điều kiện logic sai mà còn vì **thuộc tính đầu vào sai nguồn hoặc sai phạm vi**. Một rule so sánh department đúng toán học vẫn nguy hiểm nếu department được lấy từ request body.

## 14. Audit, quyền riêng tư và vận hành policy

Khi PDP ra quyết định, log nên giúp trả lời được ai yêu cầu, hành động gì, tài nguyên nào và phiên bản chính sách nào, **không cần sao chép toàn bộ hồ sơ cá nhân**.

| Trường audit | Ví dụ | Mục đích |
| --- | --- | --- |
| `timestamp`, `requestId` | ID tương quan | Liên kết PEP, PDP, PIP và thao tác thực |
| `subjectId`, `principalType` | `user:lan`, `user` | Định danh đã xác thực |
| `tenantId`, `action`, `resourceId` | `North`, `document:export`, `D42` | Phạm vi được kiểm tra |
| `decision`, `reason` | `DENY`, `INSUFFICIENT_CLEARANCE` | Giải thích quyết định |
| `policyVersion`, `attributeSnapshotVersion` | `v1`, version có thẩm quyền nếu có | Truy nguyên thay đổi policy/facts |
| `attributeProvenance`/`freshnessOutcome` | `membership-store`, `fresh` | Xác định lỗi nguồn hay lỗi policy |
| `executionOutcome` | `blocked`, `committed`, `failed` | Tách quyết định với kết quả thực thi |

Không log secret, raw access token, cookie, thông tin sức khỏe/nhân sự không cần thiết hoặc toàn bộ danh sách group. Nếu hệ thống dùng clearance/department mang tính nhạy cảm, mã lý do nội bộ cần được bảo vệ; phản hồi public có thể dùng thông báo `403` chung để không tiết lộ tổ chức/ACL.

**Quản trị lifecycle:** Mỗi attribute nên có người chịu trách nhiệm, quy trình cập nhật/phê duyệt, định nghĩa nguồn sự thật, phiên bản schema, TTL hoặc yêu cầu cập nhật, chính sách xóa và quyền truy cập. Một policy mới cần được kiểm thử với dữ liệu thiếu, lỗi PIP, thay đổi department và điều kiện tenant trước khi triển khai. PAP nên quản lý thay đổi policy, còn hệ thống danh tính/HR/membership quản lý thuộc tính theo quy trình phù hợp.

## 15. Ma trận kiểm thử subject attributes

Fixture: Lan có danh tính đã xác thực, `accountEnabled=true`, `clearance=confidential`. Membership tại **North** là `editor`, department `finance` và active. Tài liệu D42 thuộc North, department finance, phân loại confidential, do Lan sở hữu, `private`, `active`, version 7. PIP cung cấp subject/membership snapshot mới (10 giây trước). MFA đã xác minh 2 phút trước; server time hợp lệ. Policy là mẫu ở mục 6.

| Ca | Tình huống | PDP mong đợi | PEP/hệ thống mong đợi |
| --- | --- | --- | --- |
| 1 | Lan export D42 với đầy đủ facts | `PERMIT` | Có thể xuất nếu guard đọc/ghi còn hợp lệ |
| 2 | Lan đọc D42 với đầy đủ facts | `PERMIT` | Chỉ trả dữ liệu đúng tài nguyên |
| 3 | Lan có clearance internal thay vì confidential | `DENY` | Không đọc/xuất D42 |
| 4 | Lan chuyển sang department sales | `DENY` | Không dùng attribute finance đã cũ |
| 5 | Membership editor của Lan bị thu hồi | `DENY` | Không xuất sau mốc hiệu lực thu hồi |
| 6 | Lan chỉ có membership South, request D42 North | `DENY` | Không dùng quyền khác tenant |
| 7 | Actor là Minh nhưng PIP trả attributes của Lan | `DENY` | Gắn ID chủ thể đúng phiên |
| 8 | Body request gửi `clearance=confidential` nhưng PIP trả internal | `DENY` | Không tin body |
| 9 | Header `X-Role: editor` nhưng membership là viewer | `DENY` cho export | Không nâng quyền |
| 10 | Lan không còn `accountEnabled` | `DENY` | Không cấp quyền |
| 11 | PIP không tải được clearance | Không có `PERMIT` | Fail closed, log lỗi nguồn |
| 12 | PIP trả clearance giá trị lạ `"super"` | `DENY` | Reject dữ liệu sai schema |
| 13 | Snapshot subject đã quá TTL minh họa | `DENY` | Nạp lại facts; không tự cho qua |
| 14 | MFA đã 2 giờ | `DENY` | Không export/xem confidential; có thể step-up |
| 15 | Thời điểm MFA ở tương lai so với server | `DENY` | Không cho dùng timestamp bất hợp lệ |
| 16 | D42 đổi sang tenant South nhưng request vẫn North | `DENY`/không tìm thấy | Không đọc chéo tenant |
| 17 | D42 chuyển `archived` | `DENY` | Không xuất nếu policy chỉ cho active |
| 18 | Tài liệu private không do Lan sở hữu và chưa share | `DENY` | Không bỏ kiểm tra ACL |
| 19 | D42 thành `visibility=department`, thuộc Finance, viewer có clearance đủ và MFA mới | `PERMIT` cho read | Chỉ action read, không mặc định export |
| 20 | Viewer tại North yêu cầu export tài liệu department | `DENY` | Cần role editor theo policy |
| 21 | PDP/PIP timeout/exception | Không có `PERMIT` hợp lệ | Không xuất, không fail-open |
| 22 | D42 đổi classification trước khi export thực thi | Quyết định cũ có thể `PERMIT` | Revalidate theo hợp đồng nhất quán |
| 23 | Client thay `documentId=D43` sau khi check D42 | Không được dùng `PERMIT` của D42 | Ngăn BOLA/IDOR |
| 24 | Worker tự thực hiện export thay Lan với service token | Phải xét service principal và delegation riêng | Không dùng quyền rộng của service để bỏ qua actor |

**Các lớp kiểm thử:**

1. **Unit test PDP:** kiểm tra role, clearance, department, tenant, trạng thái, owner/ACL, MFA, giá trị thiếu, giá trị sai kiểu và ranh giới TTL.
2. **Contract test PIP–PDP:** giả lập snapshot hợp lệ, stale, lỗi, mismatch actor/tenant, revoke; xác nhận dữ liệu không đáng tin không tạo `PERMIT`.
3. **Integration test API/DB:** gửi role/clearance giả trong body/header, đổi tenant và resource ID; kiểm chứng không rò rỉ dữ liệu và không có side effect trái phép.
4. **Concurrency/revocation test:** giảm clearance, chuyển department, khóa tài khoản hoặc đổi classification giữa lúc check và lúc đọc/xuất; bảo vệ theo hợp đồng quyền.
5. **Property-based tests:** nếu không có membership cùng tenant, nếu subject disabled hoặc nếu clearance thấp hơn classification, thì **không được `PERMIT`** cho action trong policy ví dụ.
6. **Các đường vào khác:** GraphQL, gRPC, export worker, batch và API nội bộ đều phải có PEP tương đương, không chỉ endpoint REST.

Không chỉ kiểm tra status code: với yêu cầu bị từ chối, cần xác nhận dữ liệu không bị trả về, export job không được tạo trái phép, permission không bị nâng và nhật ký audit có mã lý do phù hợp.

## 16. Bài tập vận dụng

Một doanh nghiệp quản lý dữ liệu hai tenant North và South. Quy tắc đơn giản: người dùng phải active, có membership đúng tenant, department của subject và document trùng nhau, clearance đủ, có quyền cấp đối tượng; `document:export` cần role editor và MFA gần đây.

Hãy giải thích từng yêu cầu:

1. An có clearance confidential, editor North/Finance, MFA mới; muốn export tài liệu X thuộc North/Finance, classification confidential, do An sở hữu.
2. Bình có clearance public, editor North/Finance, MFA mới; muốn export X.
3. Hòa có clearance confidential và editor South/Finance; muốn đọc X thuộc North.
4. An gửi body `{"clearance":"confidential","departmentId":"finance"}` nhưng PIP cho biết An đã chuyển sang Sales.
5. Mai có role viewer North, department Finance, clearance confidential, tài liệu X được chia sẻ cho Mai; Mai muốn export X.
6. Sau khi PDP `PERMIT` cho An, quản trị viên hạ clearance của An xuống internal trước khi worker thực hiện export.
7. Một service account export có quyền đọc storage North và nhận job chứa `actorId=An`, `tenant=South` tự khai; service có được tự chạy không?

**Đáp án tham khảo:**

| Câu | Quyết định/hành vi | Lý do |
| --- | --- | --- |
| 1 | **Có thể `PERMIT`** nếu tài liệu active và các điều kiện khác còn hợp lệ | Subject, tenant, action, ACL, clearance và MFA cùng đạt |
| 2 | **`DENY`** | Role editor không vượt classification; clearance public thiếu |
| 3 | **`DENY`** | Role South không có hiệu lực với tài liệu North |
| 4 | **`DENY`** | Giá trị trong body không thay thế department do PIP quản lý |
| 5 | **`DENY`** cho export; có thể `PERMIT` cho read nếu MFA hợp lệ | ACL không thay role editor cho action export |
| 6 | Không thực thi export khi clearance mới phải có hiệu lực ngay | Quyết định trước đó có thể stale; cần revalidation/guard |
| 7 | **Không** nếu chưa có job/delegation hợp lệ được xác minh | Quyền service và quyền người khởi tạo là hai điều kiện riêng |

## 17. Ghi nhớ

**Subject attribute là dữ kiện mô tả chủ thể đã xác thực, không phải lời tự khai của client.** Một thuộc tính chỉ hữu ích cho ABAC khi có **nguồn tin cậy, phạm vi chính xác, kiểu/ngữ nghĩa rõ, độ mới và cơ chế thu hồi**. Hãy luôn gắn role, department, group, clearance hoặc service grant với đúng **principal và tenant**; phân biệt chúng với action, resource và environment attributes. PDP kết hợp **RBAC, ABAC, ACL/quyền đối tượng và tenant**, còn PEP ở server chỉ cho thao tác đi tiếp khi có **quyết định cuối `PERMIT`** và các điều kiện thực thi còn hợp lệ. Thiếu dữ kiện, dữ kiện sai nguồn, stale hoặc mâu thuẫn phải **fail closed**, được ghi kiểm toán và kiểm thử bằng các tình huống giả mạo, BOLA/IDOR, truy cập xuyên tenant và thu hồi quyền.
