# Network zone

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích **network zone** trong **context-aware access**: một thuộc tính môi trường có thể bổ sung điều kiện cho phân quyền, nhưng không thay thế danh tính, role hoặc quyền trên đối tượng.
2. Phân biệt mạng doanh nghiệp, đường truy cập đã xác minh, mạng đối tác, mạng công cộng và vùng chưa xác định; không coi IP nội bộ/VPN là bằng chứng tuyệt đối về độ tin cậy.
3. Xác định nguồn đáng tin để suy ra zone khi request qua **load balancer, API gateway, reverse proxy, CDN hoặc VPN/ZTNA**, tránh dùng header do client tự khai để cấp quyền.
4. Xây dựng chính sách kết hợp **subject – action – resource – context**, RBAC, ABAC, ACL và tenant; thực thi tại **PEP/PDP** phía server theo nguyên tắc **deny by default/fail closed**.
5. Viết ví dụ TypeScript, tổ chức kiểm toán và kiểm thử các tình huống proxy chain, mạng thay đổi, truy cập trực tiếp, service-to-service, thu hồi quyền và truy cập xuyên tenant.

## 1. Network zone là gì?

Trong kiểm soát truy cập theo ngữ cảnh (**context-aware access**), **network zone** là một nhãn mô tả **vị trí hoặc đường kết nối mạng** của request theo mô hình tin cậy mà hệ thống định nghĩa. Ví dụ: `corporate`, `partner`, `public` hoặc `unknown`.

Network zone có thể được dùng trong **ABAC (Attribute-Based Access Control)** để áp điều kiện bổ sung: cùng người dùng và tài nguyên, thao tác nhạy cảm có thể chỉ được thực hiện qua một đường truy cập doanh nghiệp đã được kiểm chứng.

Ví dụ trong hệ thống báo cáo nhiều tenant:

- Lan đăng nhập hợp lệ, có quyền `report:read` tại tenant North. Chính sách cho phép xem một báo cáo được chia sẻ từ đường mạng công cộng.
- Lan muốn `report:export` bản báo cáo chứa dữ liệu nhạy cảm. Chính sách yêu cầu đường truy cập thuộc zone `corporate`, MFA gần đây và thiết bị đủ điều kiện.
- Nếu không xác minh được zone ở thời điểm export, hệ thống **không xuất dữ liệu**, dù Lan vẫn đăng nhập và có role `report_editor`.

**Network zone không phải principal và không phải permission.** Nó mô tả ngữ cảnh kết nối, không trả lời đầy đủ “ai được phép làm gì trên tài nguyên nào?”. Địa chỉ IP nằm trong dải mạng nội bộ **không đủ** để khẳng định caller là người có quyền, thiết bị sạch hay request không bị xâm nhập.

## 2. Đặt network zone vào mô hình authorization

Một quyết định phân quyền hoàn chỉnh thường xét:

```text
authorize(subject, action, resource, context) -> decision

subject: user/service principal đã xác thực + membership/role
action:  thao tác thật do server ánh xạ từ endpoint/command
resource: báo cáo/tài liệu thật + tenant, owner, classification, ACL
context: networkZone đã xác minh + MFA, thời điểm, device posture...
```

| Thành phần | Ví dụ | Sai lầm thường gặp |
| --- | --- | --- |
| **Subject** | `user:lan`, role `report_editor@North` | Dùng `role=admin` tự khai trong request |
| **Action** | `report:read` hoặc `report:export` | Coi mọi `GET/POST` có cùng quyền |
| **Resource** | Báo cáo R1 ở North, nhãn `confidential`, ACL cụ thể | Chỉ so ID, không so tenant/ACL |
| **Context / network zone** | `corporate` từ trusted ingress, còn mới | Tin `X-Network-Zone: corporate` do client gửi |
| **Decision** | `PERMIT`, `DENY` hoặc lỗi đánh giá | Tự cấp quyền khi thiếu zone bắt buộc |

**Một chính sách minh họa:**

```text
report:read:
  actor active AND membership North AND ACL/role hợp lệ
  AND report thuộc North AND report active
  (network zone KHÔNG bắt buộc trong policy này)

report:export:
  mọi điều kiện đọc hợp lệ
  AND actor có role editor với quyền export
  AND report thuộc phân loại cho phép
  AND MFA gần đây từ session/IdP tin cậy
  AND device posture hợp lệ
  AND networkZone == corporate đã xác minh, còn mới
```

Như vậy, **thiếu zone không nhất thiết làm mọi thao tác đều bị từ chối**: với `report:read`, chính sách ví dụ không phụ thuộc zone. Nhưng với `report:export`, zone là **thuộc tính bắt buộc**; không có dữ liệu đáng tin thì **không được PERMIT**.

## 3. Các loại network zone và mức độ tin cậy

Không tồn tại bảng phân loại chuẩn áp dụng nguyên xi cho mọi tổ chức. Hãy định nghĩa zone theo **tuyến truy cập, thành phần kiểm soát và nguồn bằng chứng** của chính hệ thống.

| Zone minh họa | Nguồn/tuyến được tổ chức xác minh | Ý nghĩa đối với policy |
| --- | --- | --- |
| `corporate` | Kết nối đi qua access gateway/ZTNA được quản trị, có cơ chế xác thực ràng buộc request và tín hiệu phù hợp | Có thể đáp ứng điều kiện “đường truy cập doanh nghiệp”, **không tự tạo quyền nghiệp vụ** |
| `partner` | Đường truy cập dành cho đối tác được xác minh | Có thể cấp một số thao tác riêng theo quyền đối tác |
| `public` | Request đến qua internet thông thường | Không mặc nhiên đáng nghi hoặc bị chặn mọi action |
| `unknown` | Không suy ra zone hoặc bằng chứng không hợp lệ/cũ/mâu thuẫn | **Không dùng để thỏa điều kiện** đòi corporate/partner |

Trong một số hệ thống, zone cũng được gắn nhãn `office`, `vpn`, `trusted-egress` hay `private-network`. Tên nhãn chỉ hữu ích khi đi cùng định nghĩa và cơ chế xác minh rõ ràng.

### IP, VPN và thiết bị có phải cùng một bằng chứng không?

**Không.** Ba tín hiệu này trả lời những câu hỏi khác nhau:

- **Source IP:** mạng nào đã cung cấp địa chỉ nguồn mà tầng tiếp nhận **thực sự thấy**, có thể bị chia sẻ do NAT, CDN hoặc proxy.
- **VPN/ZTNA:** tuyến truy cập đã được hệ thống điều khiển; cần xác minh session/tunnel và cách request được ràng buộc với tuyến đó.
- **Device posture:** thiết bị có đáp ứng yêu cầu quản lý/attestation tại thời điểm đánh giá hay không, là tín hiệu riêng.

Một IP nằm trong allowlist không chứng minh MFA vừa hoàn thành; VPN được kết nối không chứng minh user có role `approver`; thiết bị được quản lý không cấp quyền tự đọc mọi tenant.

## 4. Ranh giới tin cậy trong mạng và proxy

Khi client kết nối qua nhiều hop, IP mà ứng dụng thấy có thể là IP của reverse proxy hoặc load balancer:

```mermaid
flowchart LR
    U[Client / Browser] --> CDN[CDN hoặc WAF]
    CDN --> GW[Ingress / Trusted Gateway]
    GW --> APP[API / PEP]
    APP --> PDP[PDP]
    APP --> DB[Resource + role store]
    subgraph SecurityBoundary [Ranh giới kiểm soát]
      GW
      APP
      PDP
    end
```

Các header như `Forwarded`, `X-Forwarded-For` và `X-Real-IP` **có thể hữu ích cho chẩn đoán**, nhưng không mặc nhiên đáng tin vì client có thể tự gửi chúng. Nếu ingress chuyển tiếp nguyên giá trị từ internet, ứng dụng có thể nhầm một địa chỉ do client tự khai là địa chỉ nguồn được chứng thực.

Để dùng dữ liệu từ proxy cho quyết định quyền:

1. **Kiểm soát đường đi:** Backend không được có đường public cho phép bỏ qua ingress bảo vệ; xác thực kết nối giữa ingress và backend bằng cơ chế thích hợp (ví dụ mTLS/service identity).
2. **Cấu hình trusted hops:** Danh sách proxy/CDN được tin và thuật toán lấy client IP phải đúng với kiến trúc triển khai. Không mặc định “lấy IP đầu tiên trong chuỗi”.
3. **Loại bỏ/ghi đè header không tin:** Gateway phải chuẩn hóa hoặc loại bỏ header nội bộ do client tự khai trước khi tạo tín hiệu dùng cho authorization.
4. **Ràng buộc tín hiệu:** Nếu gateway phát hành metadata zone, phải bảo vệ nguồn gốc, phiên, audience, thời hạn và ngữ cảnh request để không dùng lại cho request khác.
5. **Kiểm chứng phạm vi:** Zone hợp lệ ở ứng dụng A hay môi trường staging không tự dùng được ở ứng dụng B hoặc production.
6. **Thất bại an toàn:** Nếu không xác minh được mạng nguồn hoặc đường ingress, không dùng suy đoán tốt nhất để cấp quyền.

**Điểm quan trọng:** Ngay cả cấu hình trusted proxy đúng cũng chỉ tạo ra **bằng chứng mạng**, không tạo ra identity hoặc entitlement của người dùng.

## 5. Vì sao “IP nội bộ = đáng tin” là giả định nguy hiểm?

Sơ đồ mạng không đảm bảo mọi request bên trong là an toàn:

| Tình huống | Điều dễ sai | Cách đánh giá phù hợp |
| --- | --- | --- |
| Văn phòng dùng NAT | Nhiều user/thiết bị chia một địa chỉ ra internet | Vẫn xác thực actor và kiểm tra ACL/tenant |
| Máy trong mạng nội bộ bị xâm nhập | Request xuất phát từ IP corporate | Áp least privilege, endpoint authorization, MFA/context |
| VPN split tunneling | Một số traffic không đi qua tuyến corporate | Zone phải dựa trên **request hiện tại**, không chỉ “VPN đang bật” |
| Mobile đổi Wi-Fi sang 4G | Địa chỉ và tuyến kết nối thay đổi | Tái đánh giá theo session/request và thời điểm cần thiết |
| CDN/WAF/reverse proxy | Backend chỉ thấy IP proxy | Dùng dữ liệu gateway đã chuẩn hóa, không lấy IP backend như IP client |
| IPv4/IPv6 hoặc nhiều egress | Chỉ allowlist IPv4, quên IPv6/tuyến khác | Kiểm kê đầy đủ address family và routing |
| Service chạy trong VPC | Mọi workload đều có IP private | Xác thực workload identity và cấp quyền theo action/resource |
| Quyền network thay đổi | Allowlist cũ, VPN account bị revoke | Làm mới tín hiệu, thu hồi và kiểm thử deny path |

Một hệ thống **Zero Trust** thường tránh giả định một request đáng tin chỉ vì nó xuất phát “bên trong”. Trong bài này, network zone là **tín hiệu hỗ trợ policy**, không phải đường tắt để bỏ qua authentication và authorization.

## 6. Định nghĩa policy theo mức rủi ro của action

Không nên cố áp cùng một luật mạng cho mọi tài nguyên. Hãy phân loại dựa trên **hành động và độ nhạy của tài nguyên**:

| Hành động | Phạm vi | Chính sách network zone minh họa | Cần thêm |
| --- | --- | --- | --- |
| `report:read` | Báo cáo thông thường có ACL | Không bắt buộc corporate | Actor đã xác thực, role, tenant, ACL, trạng thái |
| `report:export` | Xuất file nội bộ | Corporate đã xác minh | Role editor, ACL, MFA, trạng thái device |
| `invoice:approve` | Giao dịch nhạy cảm | Corporate hoặc đường truy cập an toàn được doanh nghiệp chấp thuận | Role approver, limit, SoD, MFA gần đây |
| `admin:change-policy` | Thay chính sách quyền | Route quản trị xác minh và được duyệt | Quyền PAP, step-up, audit, phê duyệt |
| `webhook:receive` | Callback đối tác | Không nên giả định phải corporate | Xác minh chữ ký/nguồn webhook và phân quyền event |
| `job:run` | Worker nội bộ | Service-to-service trusted channel | Workload principal, task scope, tenant/resource, TTL |

Quy tắc ở bảng là **ví dụ thiết kế**, không phải chuẩn bắt buộc cho mọi sản phẩm. Chặn mọi người dùng ở mạng công cộng có thể khiến hệ thống không sử dụng được; ngược lại, cho phép lệnh quản trị chỉ vì IP corporate lại quá rộng. Lựa chọn phải được ghi rõ trong yêu cầu bảo mật và kiểm thử.

### Quyền phải giao nhau, không cộng dồn

Một request nhạy cảm được phép khi **tất cả ràng buộc bắt buộc** cùng đúng:

```text
PERMIT report:export nếu và chỉ nếu:
    valid_authenticated_subject
AND subject_active
AND assigned_role_and_permission_at_target_tenant
AND resource.tenantId == requestedTenantId
AND resource ACL/ownership cho actor truy cập
AND resource.status == active
AND resource.classification được policy cho xuất
AND recent_verified_MFA
AND verified_managed_device
AND fresh_verified_networkZone == corporate
```

**MFA + network zone tốt không bù được role hoặc tenant sai.** Một người là admin ở tenant South cũng không thể xuất báo cáo của North chỉ vì đang dùng VPN doanh nghiệp.

## 7. Lấy dữ liệu zone từ nguồn đáng tin

Một hợp đồng dữ liệu có thể gồm:

```json
{
  "zone": "corporate",
  "source": "trusted-ingress",
  "observedAt": "2026-11-28T10:00:00Z",
  "requestBinding": "opaque-server-request-id",
  "environment": "production",
  "verified": true
}
```

**Đây chỉ là dạng minh họa bên trong server**. Không được nhận JSON trên từ browser rồi dùng nguyên vẹn. Tín hiệu chỉ có giá trị nếu:

- `source` và `verified` được thiết lập bởi **thành phần server đã thực sự xác minh** kết nối tới ingress; không phải boolean do client nhập.
- `requestBinding` thực sự liên kết với request/connection được xử lý, không phải chuỗi để client tự chọn.
- `observedAt` được lấy từ nguồn thời gian đáng tin, đủ mới với policy.
- `environment`, application audience và tenant/identity (khi cần) được xác nhận đúng phạm vi.
- Có cách **chứng minh nguồn gốc và chống giả mạo** metadata nếu nó đi qua mạng, ví dụ authenticated channel hoặc attestation phù hợp.

Nếu chưa triển khai cơ chế tin cậy trên, cách an toàn là coi zone là **`unknown`** và từ chối các action bắt buộc `corporate`. Không nên tạo mặc định `corporate` khi API gateway không gửi đủ metadata.

## 8. Request lifecycle: đánh giá zone ở đâu?

```mermaid
sequenceDiagram
    actor C as Client / Lan
    participant G as Gateway / Ingress
    participant PEP as API + PEP
    participant ID as Identity Provider
    participant PIP as Membership + Context PIP
    participant DB as Report Store
    participant PDP as Policy / PDP
    C->>G: POST /tenants/North/reports/R1/export
    G->>G: Kiểm tra connection, chuẩn hóa metadata
    G->>PEP: Request qua kênh xác thực + tín hiệu zone
    PEP->>ID: Verify user session/token
    ID-->>PEP: user:lan
    PEP->>PIP: Load role/tenant, verified MFA, device
    PIP-->>PEP: Facts có thẩm quyền
    PEP->>DB: Load R1 theo tenant North
    DB-->>PEP: Owner, ACL, classification, status
    PEP->>PDP: Subject, export action, R1, zone/context
    PDP-->>PEP: PERMIT hoặc DENY + reason
    alt Quyết định cuối PERMIT
        PEP->>DB: Export R1 với tenant/version/revalidation
        PEP-->>C: File/job ID hợp lệ
    else Không có PERMIT/lỗi
        PEP-->>C: Từ chối, không tạo export
    end
```

**Phân biệt:** Ingress cung cấp bằng chứng về **đường vào**; PIP cung cấp trạng thái quyền, thiết bị, session; PDP tính quyết định; **PEP** đảm bảo hành động thực tế không thể diễn ra nếu thiếu `PERMIT`. Không có một gateway check mạng nào có thể thay thế authorization trên resource cụ thể.

Nếu có đường khác như GraphQL, gRPC, scheduled job hoặc message queue, cần điểm cưỡng chế tương ứng. Worker không được tin `zone=corporate` của job mà không có hợp đồng tin cậy; context của người yêu cầu ban đầu và context của worker lúc thực thi là **hai ngữ cảnh khác nhau**.

## 9. TypeScript: mô hình hóa context zone có kiểm soát

Ví dụ tiếp theo minh họa policy cho `report:read` và `report:export` của tenant North/South. Zone `corporate` chỉ bắt buộc cho export; `report:read` không cần tín hiệu zone, nhưng vẫn cần RBAC, ACL và tenant.

**Giả định bảo mật:** `VerifiedNetworkSignal` chỉ có thể được tạo bởi **trusted ingress adapter** đã xác minh đường kết nối, không phải JSON đến từ client. TypeScript định nghĩa kiểu dữ liệu; nó **không tự chứng minh** rằng metadata được xác thực ở runtime.

### 9.1. Hợp đồng facts và helper

```ts
type Zone = "corporate" | "partner" | "public" | "unknown";
type Action = "report:read" | "report:export";
type Role = "viewer" | "editor";

type Subject = {
  id: string;
  active: boolean;
};

type Membership = {
  subjectId: string;
  tenantId: string;
  active: boolean;
  role: Role;
  expiresAtMs: number;
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  sharedWith: string[];
  classification: "internal" | "confidential";
  status: "active" | "archived";
  version: number;
};

type VerifiedNetworkSignal = {
  zone: Zone;
  source: "trusted-ingress";
  ingressVerified: boolean; // Phải do adapter tin cậy thiết lập.
  boundRequestId: string;
  environment: "production" | "staging";
  observedAtMs: number;
};

type AccessFacts = {
  subject: Subject | null;
  membership: Membership | null;
  action: string;
  report: Report | null;
  context: {
    tenantId: string;
    requestId: string;
    environment: "production" | "staging";
    nowMs: number; // Clock của server.
    verifiedMfaAtMs: number | null;
    verifiedManagedDevice: boolean; // Server/MDM xác minh.
    network: VerifiedNetworkSignal | null;
  };
};

type Effect = "PERMIT" | "DENY";
type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "network-zone-reports-v1";
const NETWORK_MAX_AGE_MS = 30_000;
const MFA_MAX_AGE_MS = 5 * 60_000;

const decide = (effect: Effect, reason: string): Decision => ({
  effect, reason, policyVersion: POLICY_VERSION,
});

function isRecent(
  timestamp: number | null, nowMs: number, maxAgeMs: number
): boolean {
  return typeof timestamp === "number" &&
    Number.isSafeInteger(timestamp) &&
    timestamp >= 0 && timestamp <= nowMs &&
    nowMs - timestamp <= maxAgeMs;
}
```

### 9.2. PDP: network zone là một điều kiện bổ sung

```ts
function authorizeReport(facts: AccessFacts): Decision {
  const { subject, membership, report, context, action } = facts;
  if (action !== "report:read" && action !== "report:export") {
    return decide("DENY", "UNSUPPORTED_ACTION");
  }
  if (!subject || subject.active !== true ||
      typeof subject.id !== "string" || !subject.id) {
    return decide("DENY", "INVALID_SUBJECT");
  }
  if (!context || !context.requestId ||
      !Number.isSafeInteger(context.nowMs) ||
      context.nowMs < 0 ||
      typeof context.tenantId !== "string" || !context.tenantId) {
    return decide("DENY", "INVALID_REQUEST_CONTEXT");
  }
  if (!membership || membership.active !== true ||
      membership.subjectId !== subject.id ||
      membership.tenantId !== context.tenantId ||
      !Number.isSafeInteger(membership.expiresAtMs) ||
      membership.expiresAtMs <= context.nowMs ||
      (membership.role !== "viewer" && membership.role !== "editor")) {
    return decide("DENY", "NO_ACTIVE_TENANT_MEMBERSHIP");
  }
  if (!report || typeof report.id !== "string" || !report.id ||
      report.tenantId !== context.tenantId ||
      report.status !== "active" ||
      !Number.isSafeInteger(report.version) || report.version < 0 ||
      typeof report.ownerId !== "string" || !report.ownerId ||
      !Array.isArray(report.sharedWith) ||
      !report.sharedWith.every(id => typeof id === "string" && !!id) ||
      (report.classification !== "internal" &&
       report.classification !== "confidential")) {
    return decide("DENY", "INVALID_OR_OUT_OF_SCOPE_REPORT");
  }
  const hasObjectAccess =
    report.ownerId === subject.id ||
    report.sharedWith.includes(subject.id);
  if (!hasObjectAccess) {
    return decide("DENY", "NO_REPORT_OBJECT_ACCESS");
  }

  // Policy ví dụ: read không bắt buộc corporate/managed device/MFA.
  if (action === "report:read") {
    return decide("PERMIT", "READ_ALLOWED");
  }

  // Export đòi thêm role editor và toàn bộ context bảo mật.
  if (membership.role !== "editor") {
    return decide("DENY", "EXPORT_REQUIRES_EDITOR");
  }
  if (context.verifiedManagedDevice !== true) {
    return decide("DENY", "MANAGED_DEVICE_REQUIRED");
  }
  if (!isRecent(
    context.verifiedMfaAtMs, context.nowMs, MFA_MAX_AGE_MS
  )) {
    return decide("DENY", "RECENT_MFA_REQUIRED");
  }
  const network = context.network;
  if (!network || network.source !== "trusted-ingress" ||
      network.ingressVerified !== true ||
      network.zone !== "corporate" ||
      network.boundRequestId !== context.requestId ||
      network.environment !== context.environment ||
      !isRecent(
        network.observedAtMs, context.nowMs, NETWORK_MAX_AGE_MS
      )) {
    return decide("DENY", "UNTRUSTED_OR_WRONG_NETWORK_ZONE");
  }
  return decide("PERMIT", "SCOPED_EXPORT_ALLOWED");
}
```

**Đọc code theo từng lớp:**

1. **RBAC:** chỉ editor có permission export theo policy ví dụ.
2. **Tenant:** membership và report phải thuộc đúng tenant của request đã chuẩn hóa.
3. **Quyền cấp đối tượng:** actor phải là owner hoặc thuộc danh sách `sharedWith`.
4. **ABAC/context:** xuất file yêu cầu managed device, MFA gần đây và zone corporate được xác minh.
5. **Deny-by-default:** sai/thiếu thuộc tính bắt buộc không tạo `PERMIT`.

**Giới hạn chủ ý:** Hàm chỉ minh họa logic quyết định từ facts. `ingressVerified=true` và `verifiedManagedDevice=true` **không phải bằng chứng nếu chúng do client gửi**. Ranh giới tạo facts phải được bảo vệ ở PEP và adapter đáng tin, kèm runtime schema validation. Hàm cũng chưa biểu diễn phân loại đầu ra chi tiết, DLP, ACL nâng cao, permission kế thừa, policy combining hay nghĩa vụ audit phức tạp.

## 10. PEP: xác thực caller và lấy network signal từ trusted ingress

PEP không nên gọi `req.headers["x-network-zone"]` rồi coi giá trị đó là sự thật. Thay vào đó, ứng dụng dùng một adapter nội bộ có hợp đồng rằng **nguồn gốc và ràng buộc request đã được kiểm chứng**.

```ts
// PSEUDOCODE: các helper phải triển khai ở hạ tầng thật.
async function exportReportHandler(request) {
  const session = await requireVerifiedUserSession(request);
  if (!session) return http(401);

  const parsed = parseReportPathStrict(request.params);
  if (!parsed.ok) return http(422);
  const { tenantId, reportId } = parsed.value;

  // Gán action cố định từ handler, không nhận action từ JSON body.
  const action: Action = "report:export";
  const requestId = trustedRequestId(request);

  let membership, report, network, managedDevice, subjectActive;
  try {
    membership = await loadTenantMembership(session.subjectId, tenantId);
    report = await db.reports.findFirst({
      where: { id: reportId, tenantId },
    });
    // Adapter phải xác minh connection/ingress thật;
    // không chuyển tiếp nguyên raw Forwarded/X-Network-Zone.
    network = await trustedIngressAdapter.getBoundSignal({
      request, requestId,
      targetEnvironment: verifiedDeploymentEnvironment(),
    });
    managedDevice = await deviceTrustProvider.verifyForSession(session);
    subjectActive = await isUserActive(session.subjectId);
  } catch {
    auditAccessFailure({ requestId, actorId: session.subjectId });
    return http(503); // Thiếu dữ kiện bắt buộc: không export.
  }
  if (!report) return http(404);

  const facts: AccessFacts = {
    subject: {
      id: session.subjectId,
      active: subjectActive === true,
    },
    membership,
    action,
    report,
    context: {
      tenantId,
      requestId,
      environment: verifiedDeploymentEnvironment(),
      nowMs: trustedServerNowMs(),
      verifiedMfaAtMs: session.verifiedMfaAtMs,
      verifiedManagedDevice: managedDevice === true,
      network,
    },
  };

  let decision: Decision;
  try {
    decision = authorizeReport(facts);
  } catch {
    auditPolicyFailure({ requestId, action, reportId });
    return http(503);
  }
  auditAuthorizationDecision({
    requestId,
    actorId: session.subjectId,
    tenantId, reportId, action, decision,
  });
  if (decision.effect !== "PERMIT") return http(403);

  // Thực thi phải bảo vệ resource, tenant, permission và
  // version tại thời điểm đọc/xuất theo hợp đồng thu hồi.
  return exportReportWithRevalidation({
    actorId: session.subjectId,
    tenantId, reportId,
    expectedVersion: report.version,
    requestId,
  });
}
```

**Đây là pseudocode, không chạy độc lập.** Các hàm như `trustedIngressAdapter.getBoundSignal`, `deviceTrustProvider.verifyForSession`, `loadTenantMembership`, `isUserActive`, `exportReportWithRevalidation` cần được hiện thực cụ thể. Nếu không thể xác minh ingress, adapter phải trả `null`/`unknown` hoặc lỗi; **không tự trả corporate**.

### Cần bảo vệ cả bước thực thi

Một quyết định `PERMIT` tại T1 không có nghĩa mọi thuộc tính còn đúng tại T2:

- Role hoặc membership bị thu hồi khi request đang chờ.
- Báo cáo được chuyển tenant, đổi ACL, owner, trạng thái hoặc classification.
- Job export chạy sau nhiều phút, trong khi MFA/zone ban đầu đã hết độ mới.
- Client đổi mạng sau khi mở phiên.

Hãy quy định rõ **thời điểm hiệu lực của authorization**, dùng transaction/conditional read, version, revalidation hoặc cơ chế tương đương theo mức độ rủi ro. Không áp dụng máy móc IP zone của thời điểm khởi tạo job cho worker chạy ở server; đó là **hai ngữ cảnh mạng khác nhau**.

## 11. Các đường truy cập ngoài browser

Network zone thường làm người triển khai nghĩ tới HTTP từ browser, nhưng các điểm vào khác cũng cần kiểm soát:

| Đường vào | Danh tính thực | Network zone cần hiểu thế nào? |
| --- | --- | --- |
| Browser → REST | User session/token | Theo kết nối đi qua ingress mà hệ thống đã xác minh |
| Mobile app → REST | User session/token | Mạng 4G/Wi-Fi có thể đổi; đánh giá theo request và điều kiện phù hợp |
| API → gRPC | Workload/service identity, có thể có delegated actor | Network của service không tự cấp quyền thay người dùng |
| Queue → worker | Workload identity và job record server | Network zone của client ban đầu chỉ là thuộc tính lịch sử nếu chính sách cho phép dùng |
| Scheduler/cron | Service principal cho job vận hành | Không tự suy `corporate` từ private IP |
| Partner webhook | Nguồn webhook đã xác minh | Chính sách riêng theo partner signature/event/scope; không mượn network zone corporate |
| Admin console | User + admin role trong tenant/môi trường đúng | Có thể yêu cầu trusted access gateway, MFA, phê duyệt và audit riêng |

Ví dụ `report:export` xử lý bất đồng bộ: API chỉ được **nhận job** sau khi xác minh user/tenant/zone/MFA theo chính sách; worker lúc thực thi còn phải xác minh **job do server tạo, scope hợp lệ, quyền service, thời hạn và hợp đồng revalidation**. Không nên đánh đồng “job được tạo khi user ở corporate” với “worker có quyền xuất mọi report về sau”.

## 12. Fail-safe khi không xác định được zone

Các lỗi có thể gặp:

| Lỗi hoặc dữ liệu | Phản ứng phù hợp |
| --- | --- |
| Không có network signal nhưng action không cần zone | Vẫn đánh giá các điều kiện khác, không mặc định chặn mọi action |
| Không có zone và action bắt buộc corporate | Không cấp `PERMIT`; trả lỗi/từ chối an toàn |
| Tín hiệu `corporate` do client tự gửi | Bỏ qua để quyết định quyền hoặc từ chối schema; không coi là verified |
| Header proxy có giá trị mâu thuẫn | Không suy corporate từ một header thuận lợi; xử lý theo hợp đồng ingress |
| Zone `unknown` hoặc `public` | Không thỏa điều kiện corporate |
| Tín hiệu corporate hết TTL | Không cho hành động nhạy cảm; nạp lại nếu có nguồn đáng tin |
| PDP/PIP/ingress adapter timeout | Fail closed cho action cần tín hiệu; ghi nguyên nhân |
| Network signal đúng nhưng actor không có role/ACL | `DENY` bất kể zone |
| Role và ACL đúng nhưng resource thuộc tenant khác | `DENY`, không đọc/xuất chéo tenant |

Có thể dùng `401` khi thiếu authentication, `403` khi thiếu quyền, `404` khi không muốn tiết lộ sự tồn tại của tài nguyên, `503` khi thành phần kiểm tra quyền bị lỗi; lựa chọn mã còn phụ thuộc hợp đồng API. **HTTP status không thay thế việc chặn side effect.**

Một hệ thống có thể cho người dùng hoàn thành MFA hoặc truy cập lại qua tuyến hợp lệ rồi **đánh giá lại**. Không được thực hiện thao tác nhạy cảm trước và “yêu cầu MFA hoặc kiểm tra mạng sau”.

## 13. Audit và giám sát network-aware authorization

Ghi lại đủ để điều tra vì sao một hành động được phép/bị chặn:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| `timestamp`, `requestId` | Thời gian server và ID tương quan | Nối ingress, API, PDP, DB |
| `principalId`, `principalType` | `user:lan`, `user` | Subject đã xác thực |
| `tenantId`, `action`, `resourceId` | `North`, `report:export`, `R1` | Ranh giới nghiệp vụ |
| `networkZone`, `signalSource` | `corporate`, `trusted-ingress` | Zone mà policy đã xét |
| `signalVerified`, `freshnessOutcome` | `true`, `fresh` | Chất lượng bằng chứng |
| `deviceTrust`, `mfaFreshness` | `verified`, `recent` | Điều kiện bổ sung |
| `decision`, `reason`, `policyVersion` | `DENY`, `UNTRUSTED_OR_WRONG_NETWORK_ZONE`, `v1` | Giải thích quyết định |
| `executionOutcome` | `blocked`, `committed`, `failed` | Không nhầm PERMIT với thực thi thành công |

Không log raw access token, session cookie, thông tin xác thực VPN, toàn bộ proxy headers hoặc nội dung báo cáo. Với IP cá nhân, chỉ lưu khi cần thiết theo chính sách bảo mật/quyền riêng tư, hạn chế người đọc và thời hạn lưu.

**Các chỉ số nên theo dõi:** lượng request zone `unknown`, sự cố xác minh ingress, `DENY` do wrong zone, MFA/device posture thất bại, chênh lệch xác định zone giữa các edge, tỷ lệ timeout của PIP/PDP và request nhạy cảm bất thường từ các điểm vào.

## 14. Các lỗi thiết kế thường gặp

| Anti-pattern | Rủi ro | Cách sửa |
| --- | --- | --- |
| `if (clientIp.startsWith("10.")) permit` | IP private không chứng minh user/permission; parsing không chính xác | Policy có nguồn zone xác minh và vẫn check subject/action/resource |
| Tin `X-Forwarded-For` do client gửi | Có thể giả IP corporate | Trusted proxy chain, ghi đè header và bảo vệ ingress |
| Dùng danh sách IP nhưng bỏ qua IPv6 và egress khác | Chính sách không phản ánh đường thực tế | Kiểm kê mọi tuyến và address family, test ở ingress |
| Có VPN thì bỏ qua ACL/tenant | Vượt quyền đối tượng và tổ chức | RBAC/ABAC/ACL/tenant luôn bắt buộc |
| Bỏ qua xác minh mạng khi ingress mất tín hiệu | Fail-open | `unknown`/lỗi không được thỏa corporate |
| Chỉ chặn action ở gateway | Worker/API khác bypass policy | PEP ở command/service và tại điểm đọc/ghi |
| Dùng zone cũ của job cho mọi lần export | Context stale và confused deputy | Kiểm tra job/delegation và revalidate theo hợp đồng |
| Cache `PERMIT` chỉ theo user/IP | Dùng quyền khác tenant/action/resource | Cache key có subject, action, tenant, resource, policy/version/context |
| Thay mọi loại lỗi bằng mặc định corporate | Mở quyền khi nguồn gặp lỗi | Fail closed, ghi reason và cảnh báo |
| Dùng zone để suy MFA hoặc device trust | Trộn ba bằng chứng độc lập | Xác minh từng signal và kết hợp rõ ràng |
| “Admin ở mạng corporate” tự được mọi quyền | Leo thang quyền | Policy cho admin theo scope/action, có SoD và audit |

**Một bài kiểm tra kiến trúc:** Nếu kẻ tấn công có thể gọi **thẳng backend** mà không qua gateway, hoặc có thể gửi một header ghi `zone=corporate`, liệu PEP còn chặn export không? Nếu câu trả lời là “không”, ranh giới tin cậy chưa được bảo vệ đầy đủ.

## 15. Ma trận kiểm thử Network zone

Fixture: Lan đã xác thực, account active, có role `editor` tại tenant North, sở hữu R1 ở North, R1 `active` và `confidential`. MFA đã xác minh 2 phút trước; thiết bị được quản lý đã được xác minh. `report:export` yêu cầu zone corporate đáng tin và còn trong 30 giây; `report:read` không bắt buộc zone.

| Ca | Điều kiện thử | Kỳ vọng |
| --- | --- | --- |
| 1 | Lan export R1, zone corporate từ trusted ingress, fresh, đúng request | `PERMIT` nếu các điều kiện khác còn hợp lệ |
| 2 | Lan read R1 từ zone public, đủ RBAC/ACL/tenant | `PERMIT` theo policy minh họa |
| 3 | Lan export R1 từ zone public | `DENY`, không tạo file/job |
| 4 | Lan export từ zone partner | `DENY` trừ khi policy riêng cho phép partner |
| 5 | Thiếu network signal cho export | `DENY`/lỗi an toàn, không export |
| 6 | Thiếu network signal cho read | Vẫn đánh giá read theo role, ACL, tenant |
| 7 | Client thêm `X-Network-Zone: corporate` khi ingress xác định public | `DENY`, không tin header |
| 8 | Client giả `X-Forwarded-For` là IP nội bộ | Không làm zone hợp lệ, không export |
| 9 | Request vào trực tiếp backend, bỏ qua trusted ingress | Không có zone hợp lệ; export bị chặn |
| 10 | Network signal corporate được phát từ staging cho production | `DENY` do environment mismatch |
| 11 | Signal được bind request A nhưng dùng lại cho request B | `DENY` do binding mismatch |
| 12 | Signal corporate cũ hơn 30 giây | `DENY`, phải xác minh lại |
| 13 | Signal có timestamp tương lai | `DENY` |
| 14 | Zone corporate đúng, nhưng user chỉ có role viewer | `DENY` cho export |
| 15 | Zone corporate đúng, role editor ở South, R1 thuộc North | `DENY` vì tenant mismatch |
| 16 | Zone corporate đúng, role editor North nhưng không có owner/ACL R2 | `DENY` cho R2 |
| 17 | Zone corporate đúng nhưng MFA đã 1 giờ | `DENY`, yêu cầu MFA lại |
| 18 | Zone corporate đúng nhưng device không verified | `DENY` |
| 19 | R1 chuyển `archived` trước khi xử lý | `DENY` hoặc không thực thi theo guard |
| 20 | PIP không tải được membership hoặc PDP timeout | Không có `PERMIT` hợp lệ; fail closed |
| 21 | Ingress bị lỗi và trả zone `unknown` | Không tự suy corporate, không export |
| 22 | Client chuyển Wi-Fi sang mobile network giữa hai request | Mỗi request xuất nhạy cảm xét context riêng |
| 23 | Job export chạy sau 10 phút từ request hợp lệ | Áp hợp đồng ủy quyền/expiry/revalidation, không mượn zone cũ vô hạn |
| 24 | Worker trong VPC nhận job `tenant=South` do message tự khai | Không tự có quyền; xác minh workload/job/tenant/actor |
| 25 | Người dùng gửi `action=report:read` vào endpoint export | Handler vẫn dùng action `report:export` và điều kiện corporate |
| 26 | `PERMIT` nhưng ACL hoặc phân loại report đổi trước khi đọc | Guard lúc thực thi bảo vệ quyền theo hợp đồng |

**Kiểm thử theo lớp:**

1. **Unit test PDP:** kiểm tra zone, freshness, request binding, environment, MFA, device, role, ACL và tenant; mọi facts bắt buộc sai/thiếu đều không `PERMIT` cho export.
2. **Contract test ingress–PEP:** gửi header giả/trùng/mâu thuẫn, đường direct-to-backend, các chuỗi proxy hop, IPv4/IPv6 và metadata không hợp lệ. Kiểm tra không có cách tự khai corporate.
3. **Integration test API/DB:** gọi read/export trong từng zone; khẳng định ngoài HTTP status, **không tạo file/job, không rò rỉ dữ liệu ngoài quyền** khi bị từ chối.
4. **Failure injection:** ingress adapter/PIP/PDP timeout, chứng cứ cũ, connectivity lỗi và đổi network giữa request; mọi nhánh fail-safe phải đúng.
5. **Authorization regression:** role bị revoke, tenant chuyển, owner/ACL đổi, token hết hạn và job bị hủy trong lúc xử lý.
6. **Đường gọi thay thế:** REST, GraphQL, gRPC, worker, cron và export batch đều phải giữ scope và enforcement.

## 16. Bài tập vận dụng

Một hệ thống quản lý dữ liệu đa tenant có policy:

- `document:read` cần role viewer/editor đúng tenant, owner hoặc ACL phù hợp, document active.
- `document:export` cần quyền read, role editor, zone corporate **được xác minh**, MFA trong 10 phút và thiết bị managed.
- `document:delete` cần quyền admin riêng, kiểm tra SoD và policy cấp đối tượng; zone corporate **không thay thế** quyền admin.

Hãy đánh giá các tình huống:

1. An là editor của North, sở hữu D1, MFA mới, thiết bị managed; truy cập qua mạng công cộng để đọc D1.
2. Cùng An muốn export D1 từ mạng công cộng.
3. An bật VPN nhưng request xuất thật đi qua split-tunnel không được ingress chứng minh là corporate.
4. Bình là admin tenant South, truy cập từ corporate nhưng muốn xóa D1 ở North.
5. Một client gửi header `X-Network-Zone: corporate` trong khi ingress chuẩn hóa thành `public`.
6. Sau khi có `PERMIT` export D1, quyền editor của An bị thu hồi trước khi worker bắt đầu xử lý.
7. Gateway mất tín hiệu zone nhưng request `document:read` từ An vẫn có đủ role/ACL. Có cần từ chối mọi request không?

**Đáp án tham khảo:**

| Câu | Hành vi đúng | Vì sao |
| --- | --- | --- |
| 1 | Có thể `PERMIT` read | Policy read không yêu cầu corporate |
| 2 | `DENY` export | Thiếu zone corporate |
| 3 | `DENY` export khi không xác minh được tuyến thực | “VPN đang bật” không phải bằng chứng request thuộc zone |
| 4 | `DENY` delete | Role admin South và mạng tốt không cấp quyền tenant North |
| 5 | Không tin header client; `DENY` export | Ingress đáng tin mới xác định zone |
| 6 | Không thực thi nếu quyền đã bị thu hồi theo hợp đồng hiệu lực lúc chạy | Quyền tại T1 không tự sống mãi |
| 7 | **Không nhất thiết**; vẫn xét read theo các điều kiện bắt buộc của action | Context không dùng trong policy read không cần làm toàn bộ API unavailable |

## 17. Ghi nhớ

**Network zone là một tín hiệu ngữ cảnh được sử dụng để tăng độ chặt của authorization, không phải danh tính hoặc quyền.** Muốn áp chính sách “chỉ corporate”, hệ thống phải xác minh **đường kết nối, trusted proxy/ingress, nguồn metadata, thời gian và phạm vi request**; không tin IP private, VPN trạng thái chung hay header client tự khai. PDP kết hợp zone với **subject – action – resource – context**, RBAC, ABAC, quyền đối tượng, tenant, MFA và device trust; PEP ở server chỉ thực thi khi có **`PERMIT` cuối cùng** và các điều kiện vẫn hợp lệ. Thiếu zone bắt buộc, tín hiệu stale/mâu thuẫn hoặc lỗi hạ tầng phải **fail closed**, được audit và kiểm thử cả đường vào trực tiếp lẫn job nền.
