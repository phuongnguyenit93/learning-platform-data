# Context thay đổi giữa session: không cố định quyền theo lần đăng nhập

Lan đăng nhập hệ thống quản lý tài liệu tại văn phòng lúc 09:00. Khi đó Lan là `editor` của tenant `T1`, dùng thiết bị đã được xác minh và vừa hoàn thành MFA. Lúc 10:00, quản trị viên thu hồi role `editor`; 10:05, Lan mở lại tài liệu qua tab chưa đóng. Nếu API vẫn tin rằng **“đăng nhập lúc 09:00 thì được sửa trong cả phiên”**, quyền đã bị thu hồi vẫn tiếp tục có hiệu lực.

**Context-aware access** (kiểm soát truy cập có xét ngữ cảnh) yêu cầu đánh giá quyết định authorization bằng thông tin **có hiệu lực tại thời điểm yêu cầu**, không chỉ trạng thái khi tạo session. Ngữ cảnh có thể thay đổi **giữa các session khác nhau** (máy tính cơ quan so với điện thoại cá nhân, phiên hôm qua so với phiên hôm nay), và **ngay trong một session đang mở** (MFA hết độ mới, tài liệu bị khóa, membership bị thu hồi). Không có sự kiện đăng nhập mới vẫn có thể cần một quyết định phân quyền khác.

Bài **Context thay đổi giữa session** thuộc chương **Context-aware access** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung áp dụng mô hình **subject – action – resource – context**, phân biệt xác thực danh tính và cấp quyền; kết hợp RBAC, ABAC, quyền theo đối tượng/tenant, thực thi ở server, quản lý policy, kiểm toán và kiểm thử lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **authentication session**, **ngữ cảnh tại lúc đăng nhập**, **ngữ cảnh mỗi request** và **quyết định authorization**.
2. Phân loại yếu tố nào có thể thay đổi giữa hoặc trong session: role/tenant, resource, thời điểm MFA, trạng thái thiết bị, mức rủi ro, policy và quyền bị thu hồi.
3. Thiết kế quy tắc RBAC + ABAC kiểm tra **đúng thời điểm, đúng tenant và đúng tài nguyên** với dữ liệu đáng tin cậy.
4. Xử lý **step-up authentication**, cache, revocation, request chạy lâu, background job và tình huống TOCTOU mà không mở quyền mặc định.
5. Viết logic kiểm tra minh họa bằng TypeScript, xây dựng audit và kiểm thử các thay đổi ngữ cảnh giữa các session.

## 2. Session là gì và session không chứng minh điều gì?

Một **authentication session** thể hiện trạng thái người dùng đã được xác thực theo cơ chế của ứng dụng, thường được liên kết với session cookie, access token hoặc thông tin phiên ở server. Phiên có thể có `subjectId`, `sessionId`, thời điểm đăng nhập, thời điểm hết hạn, trạng thái thu hồi và bằng chứng các lần xác thực tăng cường.

Phiên **không tự là một giấy phép vĩnh viễn** để đọc/sửa mọi tài nguyên. Authorization trả lời câu hỏi cụ thể hơn:

```text
Session còn hiệu lực?                     => Có thể biết ai đang yêu cầu
Có quyền document:update trong tenant?   => Phải đánh giá theo grant hiện hành
Được sửa tài liệu DOC-42 cụ thể?         => Phải kiểm tra object/context/policy
Điều kiện hiện tại vẫn đáp ứng?           => Phải kiểm tra khi request chạy
```

Ví dụ user có token hợp lệ nhưng đã bị gỡ khỏi tenant `T1`: authentication có thể vẫn hợp lệ, song yêu cầu truy cập dữ liệu `T1` phải bị từ chối sau khi thay đổi quyền có hiệu lực theo chính sách thu hồi.

### 2.1. Ba mốc thời gian không được nhầm

| Mốc | Thông tin dễ có | Ý nghĩa đối với quyền |
| --- | --- | --- |
| **Đăng nhập (`t_login`)** | Danh tính, phiên, phương thức xác thực ban đầu, thiết bị khi đăng nhập | Xác thực phiên; chưa bảo đảm ngữ cảnh giữ nguyên |
| **Request (`t_request`)** | Action, tenant/resource, membership hiện hành, tín hiệu rủi ro, mức độ mới của MFA | Đánh giá điều kiện authorization cho thao tác yêu cầu |
| **Thực thi/commit (`t_execute`)** | Trạng thái tài nguyên và quyền có thể đã thay đổi từ lúc kiểm tra | Cần bảo vệ thao tác ghi, export và job khỏi quyết định lỗi thời |

Một request có thể bắt đầu lúc 09:59 và commit lúc 10:01, đúng thời điểm role được thu hồi hoặc tài liệu đổi chủ sở hữu. Kiểm tra ở `t_request` **không mặc nhiên bảo đảm** điều kiện ở `t_execute` vẫn đúng; cần transaction, cập nhật có điều kiện hoặc tái đánh giá khi thích hợp.

### 2.2. “Giữa session” và “trong cùng session”

| Trường hợp | Ví dụ | Tại sao quyết định có thể khác? |
| --- | --- | --- |
| **Hai session của cùng user** | S1 trên laptop đã quản lý, S2 trên điện thoại cá nhân | Bằng chứng thiết bị/MFA và trạng thái rủi ro khác nhau |
| **Hai session tại hai thời điểm** | S1 hôm qua, S2 hôm nay | Role, policy, tenant hoặc dữ liệu đã đổi |
| **Hai request của cùng session** | Xuất báo cáo ngay sau MFA rồi xuất lại sau 30 phút | Điều kiện “MFA trong 10 phút” không còn đạt |
| **Thay đổi quyền khi phiên mở** | User bị gỡ role `editor` nhưng cookie chưa hết hạn | Permission cần được cập nhật/thu hồi ngoài vòng đời đăng nhập |
| **Thay đổi tài nguyên khi phiên mở** | Tài liệu chuyển từ `draft` sang `published` | Operation `update` có thể bị cấm ở trạng thái mới |

Vì vậy, không nên dùng biến trong client như `const canEdit = true` được tính một lần khi đăng nhập làm **nguồn sự thật bảo mật** cho toàn bộ thời gian sử dụng.

## 3. Những thuộc tính ngữ cảnh thường thay đổi

ABAC (*Attribute-Based Access Control*) đánh giá thông tin của **subject, action, resource, environment**. Một số thuộc tính có độ ổn định rất khác nhau:

| Thuộc tính | Nhóm | Điều gì có thể đổi? | Nguồn đáng tin cậy điển hình |
| --- | --- | --- | --- |
| `subject.active` | Subject | User bị vô hiệu hóa | IAM/directory |
| `membership.role` | Subject/tenant | Từ `editor` xuống `viewer` | Hệ thống membership/RBAC |
| `membership.tenantId` | Subject/tenant | Tham gia/rời tenant khác | Membership store |
| `resource.ownerId` | Resource | Tài liệu chuyển chủ sở hữu | Repository server |
| `resource.status` | Resource | `draft` → `published`/`archived` | Cơ sở dữ liệu nghiệp vụ |
| `resource.classification` | Resource | `standard` → `restricted` | Quy trình phân loại dữ liệu |
| `devicePosture` | Environment | Thiết bị mất trạng thái đáp ứng policy | MDM/thiết bị đã được kiểm chứng |
| `networkRisk` | Environment | IP, mạng, đánh giá rủi ro thay đổi | Gateway/risk engine tin cậy |
| `lastMfaAt` | Session/context | MFA ngày càng cũ | Session/IdP đã xác minh |
| `policyVersion` | Policy | Có quy tắc mới hoặc rule thu hồi | PAP/policy registry |

**Không phải mọi thuộc tính đều cần lấy lại từ đầu trên từng request.** Có thể dùng cache hoặc token trong giới hạn được phê duyệt. Nhưng phải biết thuộc tính nào bắt buộc **mới**, cách vô hiệu hóa và **thời gian tối đa quyền cũ còn tác dụng** sau khi thay đổi.

### 3.1. Thuộc tính bất biến tương đối và thuộc tính động

`subject.id` hoặc `session.id` thường ổn định trong phiên. `role`, `tenant membership`, `resource.status`, độ mới của MFA và policy có thể thay đổi. Không suy ra “vì `subject.id` không đổi nên mọi kết quả `ALLOW` cũng không đổi”.

Ngay cả một thuộc tính ít thay đổi như `department` cũng cần nguồn đáng tin cậy nếu dùng để quyết định quyền, vì việc chuyển bộ phận có thể làm quyền thay đổi giữa hai lần đăng nhập.

### 3.2. Không dựa vào thông tin dễ giả mạo

Không dùng các trường do client tự cung cấp như `X-Trusted-Device: true`, `risk=low`, `mfaFresh=true`, `role=admin`, `tenantId=T1` để **tự chứng minh** các điều kiện an ninh. Địa chỉ IP cần lấy sau cấu hình proxy tin cậy; tiêu đề `X-Forwarded-For` không được tin vô điều kiện. Mốc MFA phải đến từ IdP hoặc phiên đã kiểm chứng; trạng thái thiết bị cần bằng chứng có cơ chế xác thực/kiểm tra phù hợp.

Các tín hiệu như vị trí, IP hoặc risk score có thể không chính xác, đổi đột ngột hoặc ảnh hưởng bởi VPN. Hãy dùng chúng theo policy đã thiết kế, không khẳng định rằng một tín hiệu đơn lẻ chứng minh người dùng có hoặc không có quyền nghiệp vụ.

## 4. Tình huống: cùng user, hai session, bốn quyết định

Giả sử Lan là `editor` trong tenant `T1`, đồng thời có permission `document:export` theo vai trò được cấp tường minh. Chính sách minh họa:

```text
ALLOW document:update WHEN
    session còn hợp lệ
    AND membership T1 active, role chứa document:update
    AND resource.tenantId = T1
    AND resource.ownerId = subject.id
    AND resource.status = draft AND NOT resource.locked

ALLOW document:export WHEN
    mọi điều kiện quyền đọc tài liệu đều đạt
    AND role chứa document:export trong tenant
    AND resource.classification = standard
    AND device posture đạt
    AND risk level = low và đánh giá còn mới
    AND MFA đã xác minh trong 10 phút gần nhất
```

| Mốc | Phiên / thiết bị | Context hiện hành | `update` | `export` |
| --- | --- | --- | --- | --- |
| 09:00 | S1, laptop công ty | Role `editor`, bản nháp của Lan, MFA mới, device đạt, risk thấp | **ALLOW** | **ALLOW** nếu có quyền export riêng |
| 09:30 | S1, cùng laptop | MFA 30 phút tuổi, resource vẫn là draft | **ALLOW** | **DENY/STEP-UP** vì MFA không còn mới |
| 09:35 | S2, điện thoại cá nhân | Đăng nhập/MFA mới nhưng device posture không đạt | Có thể ALLOW nếu policy update không đòi device; tùy quy tắc | **DENY** vì thiết bị không đạt |
| 10:00 | S1 hoặc S2 | Quản trị viên gỡ role `editor` | **DENY** | **DENY** nếu quyền export cũng bị thu hồi |
| 10:05 | S1, cookie còn hạn | `DOC-42` đã `published` | **DENY** | Phụ thuộc permission và các điều kiện export hiện hành |

**Điểm cần phân biệt:** role, quyền, device và MFA là **những điều kiện riêng**. MFA mới không tự cấp `document:export`; role hợp lệ không tự làm device đạt yêu cầu. Tài khoản đang đăng nhập S1 không khiến S2 thừa hưởng kết quả kiểm tra rủi ro hoặc MFA của S1, trừ khi hệ thống có cơ chế chia sẻ bằng chứng được thiết kế rõ ràng.

### 4.1. Xác thực tăng cường (step-up) không phải tự cấp quyền

Khi yêu cầu export không đạt ngưỡng MFA, PEP có thể trả kết quả **cần xác thực tăng cường**, hướng người dùng làm MFA rồi **đánh giá lại toàn bộ** yêu cầu. Trong thời gian chờ step-up, **không xuất dữ liệu**.

```mermaid
flowchart TD
    A[User yêu cầu export] --> B[PEP xác định subject, action, resource]
    B --> C[PDP kiểm tra membership, ACL và tenant]
    C --> D{Có quyền nghiệp vụ?}
    D -->|Không| X[Không thực thi]
    D -->|Có| E{Device, risk, MFA còn đạt?}
    E -->|Có| F[PEP thực thi theo policy]
    E -->|MFA chưa mới| G[Yêu cầu step-up, chưa thực thi]
    E -->|Thiết bị không đạt / lỗi| X
    G --> H[MFA hoàn tất và được xác minh]
    H --> I[Đánh giá lại toàn bộ request]
    I --> D
```

Không được lấy kết quả `ALLOW` cũ rồi “bổ sung MFA thành công” để mặc định cho phép nếu role hoặc tài nguyên đã đổi trong lúc thực hiện step-up.

## 5. Đánh giá authorization ở đâu và lúc nào?

**PEP (Policy Enforcement Point)** trong API/worker phải thực thi quyết định; **PDP (Policy Decision Point)** đánh giá policy; **PIP (Policy Information Point)** cung cấp thuộc tính hiện hành; **PAP (Policy Administration Point)** quản lý policy và phiên bản.

```mermaid
flowchart LR
    A[Session cookie / token] --> B[Authentication tại server]
    B --> C[PEP: action và resource]
    D[PIP: membership, object, device, MFA, risk] --> E[PDP]
    F[PAP: policy/version] --> E
    C --> E
    E --> G{PERMIT hợp lệ?}
    G -->|Không hoặc lỗi| H[PEP chặn và audit]
    G -->|Có| I[PEP thực thi và kiểm tra điều kiện khi commit]
```

Các thời điểm thường cần đánh giá lại:

1. **Mỗi request tới tài nguyên bảo vệ** theo chính sách độ tươi phù hợp; không tái sử dụng mù quáng permit của request trước.
2. **Sau thay đổi role, membership, policy hoặc ACL**; các session đang mở không được mặc nhiên giữ quyền cũ.
3. **Khi thay đổi ngữ cảnh quan trọng** như device posture, risk signal hoặc MFA quá cũ trước thao tác nhạy cảm.
4. **Tại điểm thực thi bất đồng bộ**, ví dụ worker chạy export sau một khoảng trì hoãn; cần kiểm tra lại hoặc dùng ủy quyền có phạm vi/thời hạn hợp lệ.
5. **Gần lúc commit thao tác ghi**, nếu owner, tenant, trạng thái và permission có thể đổi trong khoảng giữa check và ghi.

### 5.1. Session được xác thực và quyết định quyền là hai loại trạng thái

Có thể cho phép user giữ phiên để tiếp tục đọc các tài nguyên được phép, đồng thời **mất ngay** quyền `document:update` sau khi chuyển role. Không cần coi mọi thay đổi policy là sự kiện bắt buộc đăng xuất toàn hệ thống; quan trọng là PEP không sử dụng các claim permission lỗi thời để thực thi request.

Ngược lại, nếu session bị thu hồi vì nguy cơ tài khoản, toàn bộ yêu cầu cần phiên đó phải bị chặn theo mô hình xác thực/thu hồi đã định. Tùy yêu cầu nghiệp vụ, có thể triển khai session revocation list, access token ngắn hạn, introspection hoặc kiểm tra phiên ở server. Không có một thiết kế TTL chung phù hợp mọi hệ thống.

### 5.2. Giới hạn độ tươi và cache

| Thông tin | Ví dụ chiến lược | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Role/membership | Đọc từ authoritative store hoặc cache có invalidation/TTL | User rời tenant nhưng còn role cũ |
| Policy | Dùng phiên bản đã phát hành, kiểm tra version/epoch | PDP/sidecar giữ bản policy trước khi thu hồi |
| MFA | Đọc timestamp từ phiên/IdP đáng tin cậy và tính tuổi trên đồng hồ server | MFA từng làm rất lâu vẫn được coi là “mới” |
| Thiết bị/risk | Tín hiệu đã được xác minh với TTL phù hợp operation | Device chuyển sang không đạt hoặc risk tăng |
| Resource/ACL | Truy vấn trong tenant và kiểm tra quyền object hiện hành | Owner/status/visibility thay đổi sau cache |

Ví dụ: nếu chính sách yêu cầu **thu hồi quyền trong vài giây**, việc dùng access token mang role sống vài giờ mà không kiểm tra lại sẽ không đáp ứng. Nếu chỉ có kênh cập nhật quyền theo TTL 60 giây, phải thừa nhận **cửa sổ quyền lỗi thời tối đa theo thiết kế**, không tuyên bố đã thu hồi tức thì.

## 6. Ví dụ TypeScript: ngữ cảnh thay đổi nhưng session vẫn còn hiệu lực

Mã sau minh họa một bộ đánh giá policy cho tài liệu ở tenant. `VerifiedSession`, `Membership`, `Document` và `ContextSignals` phải được tạo từ **nguồn server đã kiểm chứng**. Đây là ví dụ mô hình hóa quyết định, không phải hệ thống identity/risk/MDM hoàn chỉnh.

```ts
type Action = "document:read" | "document:update" | "document:export";
type Role = "viewer" | "editor" | "exporter";

type VerifiedSession = Readonly<{
  sessionId: string;
  subjectId: string;
  authenticated: boolean;
  revoked: boolean;
  expiresAtMs: number;
  verifiedMfaAtMs: number | null;
}>;

type Membership = Readonly<{
  tenantId: string;
  subjectId: string;
  active: boolean;
  roles: readonly Role[];
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "tenant" | "private";
  classification: "standard" | "restricted";
  status: "draft" | "published" | "archived";
  locked: boolean;
}>;

type ContextSignals = Readonly<{
  nowMs: number;               // Đồng hồ server
  devicePosture: "trusted" | "untrusted" | "unknown";
  deviceCheckedAtMs: number | null;
  risk: "low" | "high" | "unknown";
  riskCheckedAtMs: number | null;
}>;

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string }
  | { effect: "STEP_UP_REQUIRED"; reason: "FRESH_MFA_REQUIRED" };

const rolePermissions: Readonly<Record<Role, readonly Action[]>> = {
  viewer: ["document:read"],
  editor: ["document:read", "document:update"],
  exporter: ["document:read", "document:export"],
};

function recent(
  observedAtMs: number | null,
  nowMs: number,
  maxAgeMs: number,
): boolean {
  return observedAtMs !== null &&
    Number.isFinite(observedAtMs) &&
    Number.isFinite(nowMs) &&
    observedAtMs <= nowMs &&
    nowMs - observedAtMs <= maxAgeMs;
}

function authorizeDocument(
  session: VerifiedSession | null,
  membership: Membership | null,
  action: Action,
  resource: Document,
  signals: ContextSignals,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  const now = signals.nowMs;

  // Không được coi session có token là bằng chứng chưa bị thu hồi.
  if (!session || !session.authenticated || session.revoked ||
      !Number.isFinite(now) || !Number.isFinite(session.expiresAtMs) ||
      now >= session.expiresAtMs) {
    return deny("INVALID_OR_EXPIRED_SESSION");
  }
  if (!membership || !membership.active ||
      membership.subjectId !== session.subjectId ||
      membership.tenantId !== resource.tenantId) {
    return deny("NO_ACTIVE_TENANT_MEMBERSHIP");
  }

  const hasPermission = (permission: Action): boolean =>
    membership.roles.some(role =>
      rolePermissions[role]?.includes(permission) === true
    );

  if (!hasPermission(action)) return deny("ACTION_NOT_GRANTED");
  if (resource.status === "archived") return deny("ARCHIVED_RESOURCE");
  if (resource.classification !== "standard") {
    return deny("RESTRICTED_DATA_NEEDS_SEPARATE_POLICY");
  }

  // Được đọc tài liệu chia sẻ trong tenant hoặc tài liệu của chính mình.
  const canReadObject = resource.visibility === "tenant" ||
    resource.ownerId === session.subjectId;
  if (!canReadObject) return deny("OBJECT_READ_DENIED");

  if (action === "document:read") return { effect: "ALLOW" };

  if (action === "document:update") {
    if (resource.ownerId !== session.subjectId ||
        resource.status !== "draft" || resource.locked) {
      return deny("DOCUMENT_NOT_EDITABLE_BY_SUBJECT");
    }
    return { effect: "ALLOW" };
  }

  if (action === "document:export") {
    // Device và risk phải đến từ nguồn xác minh, không phải body/header.
    const deviceOk = signals.devicePosture === "trusted" &&
      recent(signals.deviceCheckedAtMs, now, 5 * 60_000);
    const riskOk = signals.risk === "low" &&
      recent(signals.riskCheckedAtMs, now, 2 * 60_000);
    if (!deviceOk || !riskOk) return deny("CONTEXT_NOT_TRUSTED_OR_STALE");
    if (!recent(session.verifiedMfaAtMs, now, 10 * 60_000)) {
      return { effect: "STEP_UP_REQUIRED", reason: "FRESH_MFA_REQUIRED" };
    }
    return { effect: "ALLOW" };
  }

  return deny("UNKNOWN_ACTION"); // Dự phòng cho đầu vào runtime sai.
}
```

Trong ví dụ này:

- Role `editor` có quyền sửa nhưng không tự có quyền export; role `exporter` có quyền export nhưng không tự có quyền sửa.
- `read` và `update` vẫn bị giới hạn theo object/tenant; chỉ role và session hợp lệ là **chưa đủ**.
- `STEP_UP_REQUIRED` là **kết quả không cho thực thi** cho đến khi hoàn tất MFA và được đánh giá lại.
- `devicePosture` và `risk` phải đủ mới theo cửa sổ policy minh họa. Mốc 5 phút/2 phút/10 phút **chỉ là ví dụ**, phải thiết kế dựa trên mức rủi ro và khả năng thu hồi thực tế.
- Kiểm tra `session.revoked` chỉ có ý nghĩa nếu trạng thái này được **đối soát hiện hành theo yêu cầu revocation**, không phải cờ cố định khi đăng nhập.

### 6.1. Cùng một session, kết quả khác theo thời điểm

```ts
const t0 = Date.parse("2026-11-28T02:00:00Z");
const session: VerifiedSession = {
  sessionId: "S1", subjectId: "lan", authenticated: true,
  revoked: false, expiresAtMs: t0 + 60 * 60_000,
  verifiedMfaAtMs: t0,
};
const membership: Membership = {
  tenantId: "T1", subjectId: "lan", active: true,
  roles: ["editor", "exporter"],
};
const document: Document = {
  id: "DOC-42", tenantId: "T1", ownerId: "lan",
  visibility: "private", classification: "standard",
  status: "draft", locked: false,
};

authorizeDocument(session, membership, "document:export", document, {
  nowMs: t0 + 3 * 60_000,
  devicePosture: "trusted", deviceCheckedAtMs: t0,
  risk: "low", riskCheckedAtMs: t0 + 2 * 60_000,
});
// ALLOW: role, tenant, object, device/risk và MFA đều đạt.

authorizeDocument(session, membership, "document:export", document, {
  nowMs: t0 + 15 * 60_000,
  devicePosture: "trusted", deviceCheckedAtMs: t0 + 14 * 60_000,
  risk: "low", riskCheckedAtMs: t0 + 14 * 60_000,
});
// STEP_UP_REQUIRED: session vẫn sống nhưng MFA đã quá 10 phút.

authorizeDocument(session, { ...membership, roles: ["viewer"] },
  "document:update", document, {
    nowMs: t0 + 16 * 60_000,
    devicePosture: "trusted", deviceCheckedAtMs: t0 + 16 * 60_000,
    risk: "low", riskCheckedAtMs: t0 + 16 * 60_000,
  });
// DENY: role update đã bị thu hồi dù session S1 chưa hết hạn.
```

Đây là ba **snapshot đầu vào cho ba request khác nhau**; server phải lấy lại/kiểm chứng membership và context cho từng request theo chính sách. Việc test gọi hàm với một membership mới không tự cung cấp cơ chế đồng bộ role thật ngoài ứng dụng.

### 6.2. PEP tại endpoint export

```ts
// Mã giả: các thành phần identity, directory, resources, riskService
// và audit được triển khai riêng, tất cả truy vấn từ server.
app.post("/tenants/:tenantId/documents/:id/export", requireAuthentication,
  async (req, res) => {
    try {
      const session = await identity.loadVerifiedSession(req.auth.sessionId);
      const resource = await resources.findWithinTenant(
        req.params.tenantId, req.params.id,
      );
      if (!resource) return res.sendStatus(404);

      const membership = await directory.currentMembership(
        session?.subjectId, resource.tenantId,
      );
      const signals = await riskService.getVerifiedRequestSignals(
        req.auth.sessionId, req, Date.now(),
      );
      const decision = authorizeDocument(
        session, membership, "document:export", resource, signals,
      );
      await auditAuthorization(req.auth.userId, resource.id, decision);

      if (decision.effect === "STEP_UP_REQUIRED") {
        return res.status(403).json({ code: "MFA_REQUIRED" });
      }
      if (decision.effect !== "ALLOW") return res.sendStatus(403);

      // Tạo export có kiểm soát; nếu job thực thi muộn, phải đánh giá lại.
      const job = await exportJobs.createScopedJob({
        subjectId: session.subjectId, tenantId: resource.tenantId,
        resourceId: resource.id, operation: "document:export",
      });
      return res.status(202).json({ jobId: job.id });
    } catch (error) {
      reportAuthorizationDependencyError(error);
      return res.sendStatus(503); // Fail closed, không tạo export.
    }
  });
```

**Đây là pseudocode tích hợp**, không phải ứng dụng chạy độc lập. Trong production cần xử lý lỗi **trước và sau** tạo job, idempotency và tình trạng job đã được tạo trước khi một lỗi trả về; không giả định mọi exception đồng nghĩa không có side effect. Worker cần kiểm tra lại ủy quyền lúc thực thi hoặc dùng chứng cứ được thiết kế có scope/expiry/revocation phù hợp, không dùng mã `202` làm quyền xuất dữ liệu vĩnh viễn.

## 7. Thu hồi quyền và session đồng thời

Một người có thể duy trì nhiều phiên đăng nhập trên các thiết bị. Khi role bị thu hồi, tài khoản bị khóa hoặc policy cấm export được phát hành, hệ thống phải định nghĩa **mọi phiên liên quan chịu ảnh hưởng thế nào**.

### 7.1. Khác nhau giữa thu hồi phiên và thu hồi quyền

| Sự kiện | Cái gì bị thay đổi? | Hành vi mong đợi |
| --- | --- | --- |
| Admin gỡ role `editor` của Lan tại `T1` | Grant của tenant `T1` | Không còn `document:update` ở `T1`, cả S1 và S2 |
| Lan bị xóa khỏi tenant `T1` | Membership trong tenant | Không còn quyền trên tài nguyên `T1` dù phiên vẫn tồn tại |
| Session S2 bị phát hiện bất thường và thu hồi | Session S2 | Yêu cầu từ S2 bị chặn; S1 theo chính sách riêng |
| Tài khoản bị vô hiệu toàn cục | Trạng thái identity | Mọi session cần bị chặn theo cơ chế global revocation |
| Tài liệu chuyển sang `published` | Trạng thái resource | `document:update` bị chặn với tài liệu đó |
| Policy nâng yêu cầu MFA cho export | Policy/action | Các yêu cầu mới phải dùng điều kiện MFA mới có hiệu lực |

Không nên áp dụng cùng một cơ chế “đăng xuất tất cả” cho mọi thay đổi nếu không cần, nhưng **không được để một phiên khác giữ quyền đã thu hồi** chỉ vì nó chưa refresh token.

### 7.2. Token tự chứa và cửa sổ quyền lỗi thời

Nếu JWT chứa claim `roles:["editor"]` được phát hành lúc 09:00 và hết hạn 11:00, server chỉ đọc claim này mà không có cách biết role đã bị gỡ lúc 10:00 thì quyền có thể tồn tại tới khi token hết hạn. Các phương án có thể kết hợp:

- Token thời hạn ngắn phù hợp yêu cầu bảo mật.
- Phiên hoặc token introspection, revocation list hay session version.
- Tra cứu membership/ACL từ nguồn hiện hành ở server.
- Cache có TTL/invalidation và cơ chế xử lý lúc kênh thu hồi bị lỗi.
- Policy epoch/version giúp PEP chặn quyết định từ policy đã bị thay thế.

**Không có chiến lược nào bảo đảm thu hồi tức thời nếu PEP vẫn được dùng nguồn quyền lỗi thời mà không thể phát hiện thay đổi.** Với operation rủi ro cao, thiếu dữ liệu thu hồi hoặc context tin cậy phải dẫn đến **không cấp permit**.

### 7.3. Replay, refresh và chuyển session

Refresh token cấp token mới không phải là cơ hội được bỏ qua kiểm tra trạng thái tài khoản hoặc grant hiện hành. Ngược lại, vừa làm MFA thành công không có nghĩa phiên đã được miễn mọi kiểm tra cho đến lần đăng nhập sau. Khi security context của session thay đổi, phải có cơ chế cập nhật/tái xác minh an toàn, chống fixation/replay và ghi nhận thời điểm bằng chứng đã được kiểm chứng. Những chi tiết này bổ sung bảo vệ cho authorization, nhưng không thay thế policy theo tài nguyên.

## 8. Cache ngữ cảnh, hiệu năng và TOCTOU

### 8.1. Cache key không chỉ là `userId`

Một decision cache kiểu `canAccess[subjectId] = true` là quá rộng. Quyết định có thể phụ thuộc vào:

```text
(subjectId, sessionId/assurance, action, tenantId, resourceId,
 policyVersion, membershipVersion, ACL/resourceVersion,
 time/MFA/device/risk attributes liên quan)
```

Không nhất thiết phải đưa mọi trường thô vào cache key; điều cốt lõi là mọi thay đổi làm thay đổi quyết định phải **được phản ánh** qua key, TTL hoặc invalidation. Khi không bảo đảm được độ tươi, nên không cache `PERMIT` cho thao tác nhạy cảm. Cache `DENY` cũng phải cân nhắc để tránh giữ kết quả từ chối sau khi quyền đã được cấp hợp lệ.

### 8.2. Thời gian là thuộc tính luôn thay đổi

Nếu policy dùng `lastMfaAt`, không cần có sự kiện thay đổi trong database để một quyết định `ALLOW` thành không hợp lệ: thời gian server tự tiến lên. Ví dụ `MFA_age <= 10 phút`: permit đã tính lúc 09:09 **không được cache vượt 09:10** nếu MFA hoàn thành lúc 09:00.

Tương tự, permission tạm có `expiresAt` và session có `expiresAt` phải dùng giới hạn thời gian hiệu lực **ngắn nhất** có liên quan; không được làm tròn hoặc bỏ điều kiện hết hạn trong nhánh fallback.

### 8.3. TOCTOU và request dài

Giả sử bước kiểm tra `document:update` thành công lúc 09:59:59, nhưng document chuyển sang `published` lúc 10:00:00 trước khi DB update. Nếu code chỉ kiểm tra trên object đã đọc từ trước rồi update không điều kiện, thay đổi có thể được ghi trái chính sách.

Giải pháp thường dùng: `UPDATE ... WHERE status='draft' AND version=:oldVersion` trong transaction, kiểm tra số dòng ảnh hưởng, hoặc tái kiểm tra authorization ngay trước commit tùy thiết kế. Trường hợp thu hồi membership đồng thời với thao tác ghi có thể cần **version/epoch fence và consistency contract** ở DB hoặc control plane để đảm bảo mức thu hồi đã cam kết.

## 9. Lỗi thường gặp khi ngữ cảnh thay đổi

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tính `canEdit` một lần khi login | Role bị gỡ vẫn sửa được | PDP/PEP đánh giá theo grant có hiệu lực mỗi request |
| Dùng MFA tại login cho mọi export sau đó | Session kéo dài giữ `mfaFresh=true` | Lưu timestamp xác minh và tính tuổi tại request |
| Dùng `deviceTrusted` từ header | Client giả làm thiết bị tin cậy | Bằng chứng từ MDM/session/gateway đã xác minh |
| Role ở tenant đang chọn được áp mọi tài liệu | Truy cập xuyên tenant | Lấy tenant thực của resource, membership đúng tenant |
| Không phân biệt S1 và S2 | MFA/device signal của S1 dùng nhầm cho S2 | Ràng buộc session, nguồn xác minh và thời hạn |
| Coi risk engine lỗi là risk thấp | Lỗi dịch vụ thành `ALLOW` | Risk không xác định → chặn operation đòi risk |
| Cache chỉ theo user | Permit cho resource A dùng cho resource B | Cache key/scope/invalidation theo yếu tố policy |
| Grant bị thu hồi nhưng JWT role còn hạn dài | Quyền cũ tiếp tục dùng | Revocation/introspection/TTL, kiểm tra membership hiện hành |
| UI ẩn nút mà API không kiểm tra | Gọi HTTP trực tiếp vẫn chạy | PEP tại server ở mọi endpoint và worker |
| Step-up xong dùng permit cũ | Resource/policy đổi trong lúc MFA | Tái đánh giá toàn bộ yêu cầu sau step-up |
| Job export dùng cờ `allowed=true` cũ | Xuất dữ liệu khi user đã mất quyền | Kiểm tra ở worker hoặc chứng cứ scope/expiry/revocation |

## 10. Audit các thay đổi ngữ cảnh

Audit phải làm rõ **vì sao cùng một user/action có quyết định khác nhau** giữa các request/session. Có thể ghi nhận `subjectId`, **session identifier được rút gọn/giả danh hóa theo policy**, tenant, resource, action, version policy, loại bằng chứng ngữ cảnh, thời điểm đánh giá, reason code và kết quả PEP.

```json
{
  "requestId": "req_844",
  "subjectId": "usr_lan",
  "sessionRef": "S1-redacted",
  "tenantId": "T1",
  "action": "document:export",
  "resourceId": "DOC-42",
  "policyVersion": "context-v5",
  "decision": "STEP_UP_REQUIRED",
  "reason": "FRESH_MFA_REQUIRED",
  "enforcement": "BLOCKED",
  "context": {
    "devicePosture": "trusted",
    "risk": "low",
    "mfaEvidenceFresh": false
  }
}
```

Không ghi access token, refresh token, cookie, mã MFA, khóa bí mật, location/IP chi tiết không cần thiết hoặc nội dung tài liệu vào log. Nếu session ID có thể dùng như bí mật hoặc để liên kết dữ liệu cá nhân quá mức, chỉ ghi tham chiếu không thể tái sử dụng để đăng nhập và giới hạn truy cập log. Cần bảo đảm retention, truy vết thay đổi membership/policy và đồng bộ thời gian đủ tốt để điều tra.

Các chỉ số đáng theo dõi gồm: tỷ lệ `STEP_UP_REQUIRED`, số lỗi PIP/risk, độ trễ thu hồi role tới lúc PEP chặn, quyết định `ALLOW` từ context stale, khác biệt giữa phiên S1/S2, số export bị chặn do ngữ cảnh và những trường hợp ghi dữ liệu sau khi quyền hết hiệu lực.

## 11. Ma trận kiểm thử context thay đổi giữa session

Nên kiểm thử **cả so sánh hai session của cùng user** và **các request kế tiếp của một session**, với snapshot thuộc tính đã xác minh hoặc các dịch vụ giả lập sự cố.

| Ca kiểm thử | Context thay đổi | Kết quả kỳ vọng |
| --- | --- | --- |
| Session mới hợp lệ | S1 có role editor ở T1, tài liệu draft của mình | `document:update` **ALLOW** |
| Hai session hai thiết bị | S1 trusted, S2 untrusted, cả hai có MFA mới | Export S1 có thể ALLOW; S2 **DENY** theo policy thiết bị |
| MFA hết độ mới | Cùng S1, MFA từ 3 phút sang 15 phút | Export chuyển từ ALLOW sang **STEP_UP_REQUIRED** |
| Step-up hoàn tất | MFA mới, membership và resource vẫn đạt | Re-evaluate rồi mới **ALLOW** |
| Step-up chưa hoàn tất | Client gửi `mfaFresh=true` | Không được xuất dữ liệu |
| Role bị gỡ giữa phiên | S1 cookie còn hạn, membership còn viewer | Update **DENY** |
| Quyền bị gỡ ở mọi session | S1 và S2 vẫn đăng nhập | Cả hai không dùng được permission đã thu hồi |
| Rời tenant | User bị gỡ membership T1 | Mọi request bảo vệ ở T1 **DENY** |
| Tenant khác | Role editor T1, viewer T2 | Không update tài liệu T2 |
| Resource thay đổi | `draft` → `published` | Update tiếp theo **DENY** |
| Owner thay đổi | `ownerId` không còn trùng user | Update **DENY** |
| Dữ liệu restricted | Tài liệu đổi từ standard sang restricted | Policy minh họa từ chối read/update/export |
| Risk tăng | `risk=low` → `high` trong S1 | Export **DENY** |
| Risk signal stale | `riskCheckedAt` quá 2 phút | Export **DENY** |
| Device posture stale | `deviceCheckedAt` quá 5 phút | Export **DENY** |
| Risk/MDM lỗi | Không tải được dữ liệu bắt buộc | **Fail closed**, không export |
| Session bị thu hồi | S2 `revoked=true`, token còn hạn | Request qua S2 bị chặn |
| Session hết hạn | `now >= expiresAtMs` | **DENY** |
| Giả tenant/role/header | Client tự gửi role hoặc device trusted | Không thay đổi quyết định server |
| Permission export thiếu | Role editor có update nhưng không export | **DENY** dù device/MFA hợp lệ |
| PEP bỏ qua kiểm tra | Endpoint tải file hoặc GraphQL gọi thẳng DB | Integration test phát hiện bypass |
| Background job bị trì hoãn | Grant bị thu hồi trước lúc worker export | Không thực thi theo permit cũ vô điều kiện |
| TOCTOU | Resource bị khóa sau authorization, trước commit | Conditional update/transaction chặn thay đổi |
| Permit cache quá thời gian | MFA từ 9 phút sang 11 phút | Cache không được trả ALLOW lỗi thời |
| Policy version đổi | Rule mới cấm action mà token/cache cũ cho phép | Không dùng `PERMIT` từ policy đã bị thu hồi |

**Unit test** kiểm tra hàm policy với thời gian/role/resource khác nhau. **Integration test** đi qua authentication, session store, PIP/risk engine, cache, API, job và database. Bài test bị từ chối không chỉ assert HTTP `403`/`503` mà phải xác nhận **không có dữ liệu riêng tư bị trả ra hoặc bản ghi trái quyền được cập nhật**.

### Bài tập tình huống

Lan có hai session: S1 trên laptop được quản lý, S2 trên điện thoại chưa được xác minh. Cả hai session được đăng nhập hợp lệ lúc 09:00; Lan có role `editor` và `exporter` trong tenant `T1`. Tài liệu `DOC-7` thuộc Lan, đang `draft`, không khóa và `standard`. Lúc 09:05, Lan hoàn thành MFA trong S1, rồi xuất `DOC-7`. Lúc 09:20, Lan thử xuất lần nữa ở S1. Lúc 09:25, quản trị viên gỡ role `editor` và `exporter`. Lúc 09:30, Lan dùng S2 thử sửa `DOC-7`. Lúc 09:40, tài liệu chuyển sang `published`.

**Câu hỏi:** Yêu cầu nào được phép, yêu cầu nào bị chặn? Nếu Lan làm lại MFA ở S1 lúc 09:30, có được export trở lại không?

**Đáp án:** Lúc 09:05, export S1 **có thể ALLOW** nếu thiết bị/risk đạt và các điều kiện khác đúng. Lúc 09:20, MFA 15 phút tuổi nên **STEP_UP_REQUIRED** (không export khi chưa xác thực tăng cường). Lúc 09:30, S2 **DENY** sửa vì role `editor` đã bị thu hồi ở T1; session hợp lệ không thay thế permission, và đây còn là thiết bị chưa được xác minh. Làm lại MFA trong S1 **không khôi phục quyền `exporter`** đã bị gỡ. Từ lúc tài liệu là `published`, thao tác update cũng không đạt điều kiện bản nháp ngay cả nếu role editor được cấp lại.

## 12. Ghi nhớ

- **Context thay đổi giữa và trong session**: phiên đăng nhập có thể còn hiệu lực trong khi role, tenant, tài nguyên, MFA, thiết bị, rủi ro hoặc policy đã thay đổi.
- **Authentication không đồng nghĩa authorization**: mỗi action trên resource cụ thể cần permit theo subject, action, resource và context được xác minh tại thời điểm phù hợp.
- **RBAC cấp quyền nền; ABAC và quyền cấp đối tượng/tenant giới hạn thực thi**. Role hợp lệ không bỏ qua owner, trạng thái, risk hoặc điều kiện MFA.
- **Step-up không tự nâng quyền**: hoàn thành MFA xong phải đánh giá lại toàn bộ yêu cầu; thiếu role hoặc sai tenant vẫn bị từ chối.
- **Thu hồi và cache cần hợp đồng độ tươi rõ ràng**. Không dùng token hoặc cached permit quá hạn sau khi role/policy/ACL thay đổi; dữ liệu bắt buộc không xác minh được thì fail closed.
- **API, worker, export, download và commit** đều phải giữ ranh giới phân quyền; kiểm thử nhiều session, quyền bị thu hồi, thiết bị/risk khác nhau, lỗi PIP, TOCTOU và việc không có side effect trái phép.
