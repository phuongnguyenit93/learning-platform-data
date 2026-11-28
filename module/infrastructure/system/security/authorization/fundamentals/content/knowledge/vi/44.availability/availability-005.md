# Break-glass authorization: Phân quyền khẩn cấp khi hệ thống gặp sự cố

Giả sử hệ thống quản lý tài liệu của doanh nghiệp đang bị gián đoạn: dịch vụ quản lý danh tính (IdP) không thể xác thực quản trị viên, hoặc Policy Decision Point (PDP) gặp sự cố khiến đội vận hành không thể khôi phục chính thành phần đang lỗi. Trong tình huống khẩn cấp, có thể cần một đường cấp quyền đặc biệt để thực hiện **một số hành động cứu hộ được xác định trước**. Cơ chế này được gọi là **break-glass authorization** hoặc *emergency access*.

Break-glass **không có nghĩa là “bỏ qua mọi kiểm tra quyền khi xảy ra lỗi”**. Đây là một cơ chế phân quyền thay thế **được thiết kế, phê duyệt, bảo vệ, giới hạn và kiểm toán trước khi có sự cố**, chỉ được kích hoạt khi đáp ứng điều kiện khẩn cấp. Nếu viết `catch { return true; }` khi PDP timeout, hệ thống đã tạo lỗi **fail-open**, không phải một cơ chế break-glass an toàn.

Bài học thuộc chương **Availability** của mô-đun `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Trọng tâm là bảo đảm khả năng khôi phục dịch vụ mà vẫn tôn trọng mô hình phân quyền theo **chủ thể – hành động – tài nguyên – ngữ cảnh**, RBAC, ABAC, quyền cấp đối tượng và tenant, thực thi ở server, quản lý policy, audit và kiểm thử các đường vượt quyền.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao phải chuẩn bị sẵn đường truy cập khẩn cấp và phân biệt nó với tài khoản admin thông thường, quyền `root`, cơ chế dự phòng và fail-open.
2. Xác định sự kiện kích hoạt, chủ thể được dùng, hành động được phép, tài nguyên, tenant, thời hạn, điều kiện xác thực, phê duyệt và nghĩa vụ kiểm toán của break-glass.
3. Thiết kế quyền khẩn cấp theo nguyên tắc **least privilege**, **time-bound**, **just-in-time**, **separation of duties** và **explicit deny outside scope**.
4. Đề xuất phương án xác minh danh tính/giấy phép khẩn cấp khi IdP/PDP gặp sự cố mà không biến một lỗi hạ tầng thành `Permit` cho mọi người.
5. Thực thi, giám sát, thu hồi, diễn tập và kiểm thử cơ chế break-glass tại server, kể cả tình huống mất mạng, phát lại token hoặc quyền bị lạm dụng.

## 1. Break-glass giải quyết vấn đề availability nào?

Các hệ thống bảo mật thường dựa vào nhiều thành phần:

- IdP xác thực chủ thể, session và mức độ xác minh.
- PDP đọc policy, role/ACL/ABAC và đưa ra `Permit` hoặc `Deny`.
- PEP tại API, gateway hoặc service thực thi quyết định.
- Secret manager, ticket/approval system và audit pipeline hỗ trợ vận hành.

Khi một thành phần phụ thuộc bị lỗi, **fail closed** ngăn thao tác trái quyền nhưng cũng có thể khiến đội vận hành không thể thực hiện thao tác khôi phục. Ví dụ, đội SRE cần cập nhật cấu hình kết nối tới PDP nhưng console quản trị của chính PDP lại dựa vào PDP để quyết định quyền truy cập. Đây là một dạng phụ thuộc vòng giữa **khả năng phục hồi** và **cơ chế kiểm soát quyền**.

Break-glass tạo một đường khả dụng **độc lập đủ mức cần thiết** cho những hành động cứu hộ giới hạn, thay vì chuyển mọi request của người dùng sang chế độ không phân quyền.

| Chế độ | Quyết định phân quyền | Ví dụ |
| --- | --- | --- |
| **Bình thường** | Policy thường, role/ACL/ABAC, các điều kiện tenant và session | User chỉnh sửa tài liệu thuộc dự án mình |
| **Degraded** | Dùng PDP dự phòng hoặc snapshot được tin cậy nếu policy cho phép; ngoài ra từ chối thao tác không đánh giá được | API đọc từ PDP replica có cùng policy revision hợp lệ |
| **Break-glass** | Đường khẩn cấp riêng với danh tính, quyền hạn, điều kiện và thời hạn chặt chẽ | Operator được phép khởi động lại cụm PDP trong cửa sổ cứu hộ |
| **Fail-open sai** | Lỗi PDP/IdP bị diễn giải thành cho phép mặc định | Bất kỳ user nào cũng có thể gọi API xóa khi PDP timeout |

**Availability không đồng nghĩa bỏ confidentiality/integrity.** Một hệ thống có thể chấp nhận tạm thời không phục vụ thao tác nghiệp vụ khi PDP chưa khôi phục, đồng thời vẫn mở **đường sửa chữa tối thiểu** cho một số nhân sự được chỉ định.

### 1.1. Điều gì không được gọi là break-glass?

- Dùng role `super_admin` dài hạn cho mọi request mà không cần lý do hay thời hạn.
- Tắt middleware xác thực/phân quyền trên toàn bộ API bằng một feature flag không kiểm soát.
- Cho phép mọi người dùng vì policy engine trả `500` hoặc `Indeterminate`.
- Giữ một mật khẩu admin dùng chung trong tài liệu nhóm hoặc code repository.
- Tin header `X-Emergency: true` do client tự gửi.
- Dùng token của tenant A để đọc tenant B chỉ vì hệ thống đang ở chế độ sự cố.

Những cách này có thể làm dịch vụ “có vẻ hoạt động”, nhưng tạo ra quyền trái phép và làm mất khả năng điều tra.

## 2. Threat model và nguyên tắc thiết kế

Một thiết kế break-glass phải bắt đầu bằng **tài sản cần khôi phục**, không phải bằng mong muốn “cần toàn quyền cho nhanh”.

Ví dụ SaaS nhiều tenant có:

```text
Chủ thể (subject): operator:oncall_17
Hành động (action): control_plane:pdp_restart
Tài nguyên (resource): pdp_cluster:region_ap_southeast
Ngữ cảnh (context):
  - incident_id = INC-2026-041
  - emergency_mode = declared
  - max_duration = 20 minutes
  - authentication = emergency credential + hardware factor
  - approval = security/on-call rule satisfied
```

Ở tình huống này, quyền `pdp_restart` chỉ nhằm khôi phục hạ tầng. Nó **không đồng nghĩa** operator được quyền `document:export`, `role_assignment.grant` hay `tenant:owner`. Nếu cần truy cập dữ liệu nghiệp vụ để cứu hộ, phải xác định rõ resource, scope, mục đích và các ràng buộc bảo mật riêng.

### 2.1. Sáu nguyên tắc cốt lõi

1. **Pre-authorized, not improvised:** quyền khẩn cấp, người quản lý, điều kiện và quy trình phải được phê duyệt khi hệ thống bình thường.
2. **Narrow scope:** chỉ những hành động cứu hộ có trong allowlist và tài nguyên/tenant đích cụ thể; không mặc định dùng wildcard.
3. **Short-lived:** quyền có thời hạn chặt chẽ; phiên cũ không tự được gia hạn vô hạn.
4. **Strong identity proof:** người sử dụng phải chứng minh danh tính bằng kênh đủ tin cậy, có giải pháp khi IdP chính không hoạt động.
5. **Independent evidence:** mọi lần kích hoạt, sử dụng, thất bại và kết thúc cần lưu bằng chứng đáng tin cậy, có giám sát độc lập.
6. **Explicit termination:** thu hồi, kết thúc incident, xoay vòng credential, phân tích sau sự cố và xác nhận quyền trở về bình thường.

### 2.2. Tác nhân và bề mặt rủi ro

| Tác nhân / điều kiện | Nguy cơ | Kiểm soát phù hợp |
| --- | --- | --- |
| Operator hợp lệ | Dùng quyền khẩn cấp ngoài nhiệm vụ | Allowlist theo action/resource, phiên ngắn, review |
| Tài khoản operator bị chiếm | Kẻ khác kích hoạt emergency access | MFA độc lập/phishing-resistant khi khả dụng, ràng buộc thiết bị/khóa |
| Người biết secret chung | Không phân biệt được ai thực hiện | Ưu tiên định danh cá nhân; checkout có quy trách nhiệm và xoay khóa |
| Tenant admin | Tự tuyên bố khẩn cấp để vượt tenant | Không cho tenant chỉnh guardrail hoặc điều kiện kích hoạt nền tảng |
| CI bot/service account | Lạm dụng quyền sửa cấu hình và mở đường dự phòng | Tách quyền deploy/activate/revoke, giới hạn credential máy |
| IdP/PDP outage | Không đánh giá được quyền hoặc phê duyệt | Đường cứu hộ độc lập tối thiểu; deny với API nghiệp vụ |
| Audit pipeline outage | Mất dấu vết hành động đặc quyền | Local durable spool/transactional log theo thiết kế, đồng bộ sau phục hồi |
| Network partition | Không tới hệ thống revoke tập trung | TTL ngắn, local trusted verification, policy về cửa sổ thu hồi |

## 3. Kiến trúc bình thường và đường break-glass

```mermaid
flowchart TD
    U[User hoặc Operator] --> PEP[API / Enforcement Point]
    PEP --> NORMAL{Đường bình thường hoạt động?}
    NORMAL -- Có --> PDP[PDP / RBAC / ABAC]
    PDP --> DEC{Permit + obligations?}
    DEC -- Có --> ACTION[Thực thi action được phép]
    DEC -- Không --> REJECT[Chặn / trả lỗi]
    NORMAL -- Không --> R{Đây là action cứu hộ được allowlist?}
    R -- Không --> REJECT
    R -- Có --> EG[Emergency gate độc lập]
    EG --> V{Identity + incident + grant + scope + TTL hợp lệ?}
    V -- Không --> REJECT
    V -- Có --> AUDIT[Durable emergency audit / recording]
    AUDIT --> EA[Chỉ thực thi action cứu hộ đã phê duyệt]
```

Sơ đồ là **mô hình kiến trúc minh họa**. Trong thực tế, đường khẩn cấp có thể là một API quản trị riêng hoặc một console phục hồi cục bộ. Điều quan trọng là **không để trạng thái “PDP không liên lạc được” tự động trở thành điều kiện đủ để vào emergency gate**: vẫn phải có điều kiện sự cố, xác minh danh tính, grant và phạm vi độc lập.

### 3.1. Đường độc lập đến mức nào?

Nếu dự phòng vẫn dùng cùng IdP, cùng secret manager hoặc cùng database đang lỗi, đường khẩn cấp có thể **không hoạt động khi cần nhất**. Nhưng một hệ thống độc lập hoàn toàn cũng tạo thêm nơi cất bí mật và chính sách cần bảo vệ.

Vì vậy, xác định **failure domains**:

| Phụ thuộc bị gián đoạn | Giải pháp được chuẩn bị trước | Điều không nên làm |
| --- | --- | --- |
| PDP chính không khả dụng | PEP dùng PDP dự phòng đáng tin hoặc emergency gate cho action phục hồi | `catch => Permit` |
| IdP chính không khả dụng | Danh tính khẩn cấp được provision trước, cơ chế MFA/khóa độc lập và được quản lý | Tắt xác thực trên console |
| Hệ thống ticket/approval lỗi | Quy trình ngoại tuyến đã phê duyệt, bằng chứng được lưu và hậu kiểm | Tin một trường `approved=true` từ client |
| Secret manager không truy cập được | Recovery credential bảo vệ theo quy trình, vật liệu niêm phong/hardware hoặc kho dự phòng | Copy mật khẩu sang wiki dùng chung |
| Audit trung tâm không nhận sự kiện | Ghi bền vững tại điểm cứu hộ, kèm định danh phiên và đồng bộ sau sự cố | Cho hành động trước rồi hy vọng log được |
| Mạng bị phân vùng | TTL giới hạn và verifier có trust anchor cấu hình sẵn | Dùng token vô thời hạn vì không check revoke |

**Hai người phê duyệt** là biện pháp mạnh nhưng có thể không khả thi nếu cả nhóm đang mất liên lạc. Có thể định nghĩa một phương án fallback khẩn cấp có kiểm soát (ví dụ người trực ca có credential cá nhân được provision trước, ghi lại lý do, cảnh báo độc lập, giới hạn scope ngắn và bắt buộc review sau). Quyết định này phải được đội an ninh/pháp chế/quản trị rủi ro phê duyệt **trước** sự cố, không ứng biến lúc cấp bách.

### 3.2. Tách emergency control plane khỏi data plane

Một lựa chọn kiến trúc tốt là **break-glass chủ yếu cấp quyền khôi phục control plane**: kiểm tra sức khỏe, khởi động lại PDP, khôi phục kết nối policy store, chọn bundle policy được phê duyệt hoặc cô lập instance lỗi.

Quyền khẩn cấp **đọc dữ liệu khách hàng**, **xuất báo cáo**, **tự cấp tenant owner** hoặc **xóa audit** có blast radius lớn hơn rất nhiều. Nếu thực sự cần, nên có một loại grant riêng, nhiều điều kiện hơn, scope giới hạn tới đối tượng/tenant cần cứu hộ, ràng buộc mục đích và phê duyệt bổ sung.

## 4. Thiết kế emergency policy rõ ràng

### 4.1. Mô hình quyết định

Chỉ xét `Permit` khẩn cấp khi:

```text
trusted_emergency_identity
AND approved_emergency_entitlement
AND active_incident_or_authorized_drill
AND request.action IN grant.allowed_actions
AND request.resource IN grant.allowed_resources
AND request.tenant IN grant.allowed_tenants (nếu có)
AND now < grant.expires_at
AND required_approval_is_valid
AND required_obligations_can_be_enforced
AND grant_not_revoked_under_consistency_contract
=> EMERGENCY_PERMIT

Mọi trường hợp còn lại => DENY hoặc ERROR; không có side effect.
```

Kiểm tra `now` theo đồng hồ tin cậy của verifier/server; không lấy thời gian do client gửi. Danh sách tài nguyên/hành động là tập **đã phê duyệt**, không phải danh sách do request đính kèm mà server tin ngay.

### 4.2. Policy biểu diễn theo cấu trúc

Ví dụ một schema giả định:

```yaml
policy_id: emergency-pdp-recovery
revision: v4
purpose: Restore the authorization control plane
emergency_only: true
eligible_principals:
  - oncall-security
  - oncall-platform
allowed_actions:
  - control_plane:pdp_health_read
  - control_plane:pdp_restart
allowed_resources:
  - pdp_cluster:ap-southeast-prod
maximum_grant_duration_seconds: 1200
require:
  - independently_verified_identity
  - incident_id
  - emergency_grant_signed_by_trusted_issuer
  - valid_approval_or_preapproved_offline_procedure
  - emergency_audit_durable
deny:
  - policy:hard_guardrail_disable
  - tenant:data_export
  - audit:delete
on_expiry: revoke_access_and_require_new_approval
```

Đây là **mô tả minh họa**, không phải cú pháp chung của OPA, Cedar, XACML hay một nền tảng cloud. Trong hệ thống thật, cần schema validation, semantic validation, mapping action/resource rõ ràng và kiểm tra policy revision được cấp phép. Field `eligible_principals` không tự chứng minh user có quyền: đó là điều kiện được kiểm tra trên danh tính từ nguồn tin cậy.

### 4.3. Phân loại grant theo mức nguy hiểm

| Cấp | Ví dụ thao tác | Hạn chế được đề xuất |
| --- | --- | --- |
| **Quan sát** | Đọc health/status, kiểm tra revision đang nạp | Read-only, resource được chỉ định, audit |
| **Khôi phục dịch vụ** | Restart PDP, chuyển sang release policy đã được phê duyệt | Cửa sổ ngắn, operator chỉ định, ràng buộc incident |
| **Thay đổi cấu hình nhạy cảm** | Đổi endpoint IdP/PDP, đổi mapping đặc quyền | Phê duyệt chặt hơn, xác minh diff, hậu kiểm bắt buộc |
| **Truy cập dữ liệu/tenant** | Xem dữ liệu khách hàng để phục hồi | Chỉ khi thực sự cần; scope đối tượng/tenant, che dữ liệu, recording và nghĩa vụ bổ sung |

Không có lý do để dùng một role `emergency_super_admin` bao phủ mọi cấp nếu có thể tách thành các permission nhỏ.

## 5. Kích hoạt, sử dụng và kết thúc phiên cứu hộ

Một luồng chuẩn:

```mermaid
sequenceDiagram
    participant O as Operator
    participant G as Emergency gateway
    participant I as Independent identity verifier
    participant C as Incident / approval record
    participant E as Emergency PEP
    participant A as Durable audit

    O->>G: Yêu cầu kích hoạt, incident ID, action scope
    G->>I: Xác minh emergency identity và proof
    I-->>G: Verified / rejected
    G->>C: Kiểm tra incident, approval, giới hạn thời hạn
    C-->>G: Policy conditions
    G->>A: Lưu sự kiện activation
    G-->>O: Grant ngắn hạn có scope, audience, expiry
    O->>E: Request cứu hộ + grant + proof
    E->>E: Kiểm tra identity, signature, action/resource, time, revoke
    E->>A: Lưu action attempt và metadata bắt buộc
    E->>E: Thực thi action được allowlist
    E->>A: Lưu kết quả thực thi
    E-->>O: Thành công / thất bại
    O->>G: Kết thúc phiên hoặc hệ thống tự hết hạn
    G->>A: Lưu termination/revocation
```

### 5.1. Tại thời điểm kích hoạt

1. Xác định **incident hoặc diễn tập** đã được công nhận; có ID, mức độ, người điều phối và lý do.
2. Xác minh danh tính operator qua đường khẩn cấp đáng tin cậy. Nếu có thể, dùng khóa phần cứng/phương pháp kháng phishing và credential cá nhân.
3. Kiểm tra operator thuộc danh sách được chuẩn bị trước và quyền phù hợp hành động/tài nguyên cần khôi phục.
4. Xác thực approval hoặc procedure ngoại tuyến đã được phê duyệt. Kiểm tra tách nhiệm vụ khi yêu cầu.
5. Phát **grant có hiệu lực ngắn**, audience và scope giới hạn, gắn incident và định danh operator.
6. Lưu activation event bền vững và gửi tín hiệu cảnh báo độc lập khi khả dụng.

Các mức thời hạn **5–20 phút** trong ví dụ chỉ để minh họa; cần đặt theo mức rủi ro, khả năng khôi phục và cam kết thu hồi của tổ chức. Grant không tự kéo dài vô hạn do hoạt động liên tục. Gia hạn phải đánh giá lại incident và điều kiện cấp quyền.

### 5.2. Khi thực hiện từng hành động

Một grant đã phát hành **không có nghĩa mọi request trong phiên đều được phép**. PEP phải kiểm tra:

- Credential và chữ ký/proof hợp lệ; issuer, audience và key được tin cậy.
- Grant còn hạn và chưa bị revoke theo cơ chế đã thiết kế.
- `subjectId` của operator đúng với credential ràng buộc; không bị hoán đổi.
- `action` thuộc allowlist; `resourceId`, region, tenant nằm trong scope.
- Ngữ cảnh incident/drill còn hợp lệ; không dùng grant diễn tập cho production.
- Nghĩa vụ như audit, recording, masking và command allowlist có thể thực hiện.

Nếu là lệnh restart cho một cụm PDP, không được dùng cùng grant để chạy shell tùy ý trên toàn bộ máy chủ. Nếu là thao tác sửa policy, vẫn phải giới hạn vào **release manifest/phiên bản đã duyệt** hoặc có một luồng phê duyệt thay đổi nhạy cảm riêng.

### 5.3. Sau khi khôi phục

Đóng incident, hủy mọi grant còn hoạt động, kết thúc session và xóa cache/capability còn tồn tại theo chính sách. Credential tĩnh được dùng theo cơ chế checkout/niêm phong cần được thay hoặc xoay vòng phù hợp với thiết kế, nhất là khi vật liệu bí mật đã được mở ra cho người dùng.

Đồng bộ audit từ vùng dự phòng đến kho trung tâm, đối chiếu action dự kiến với action đã thực thi, kiểm tra các thay đổi cấu hình hoặc quyền còn tồn tại và lập báo cáo hậu kiểm. Việc hệ thống hoạt động trở lại **không đồng nghĩa** trạng thái phân quyền đã được phục hồi đúng.

## 6. Thực thi tại server: Grant và quyết định có kiểu

Ví dụ TypeScript bên dưới chỉ minh họa **nguyên tắc kiểm tra**, không phải một sản phẩm hoặc giao thức emergency token hoàn chỉnh:

```ts
type EmergencyAction =
  | "control_plane:pdp_health_read"
  | "control_plane:pdp_restart";

type EmergencyGrant = {
  id: string;
  subjectId: string;
  incidentId: string;
  issuer: string;
  audience: "emergency-control-plane";
  allowedActions: EmergencyAction[];
  allowedResourceIds: string[];
  issuedAt: Date;
  expiresAt: Date;
  policyRevision: string;
  holderKeyId: string;
};

type EmergencyRequest = {
  action: EmergencyAction;
  resourceId: string; // server map sang resource authoritative
  incidentId: string;
  credential: string; // chỉ được trao qua kênh bảo vệ
  holderProof: unknown;
};

async function executeEmergencyAction(
  request: EmergencyRequest,
  connection: TrustedConnection
): Promise<ExecutionResult> {
  // Không tiếp tục nếu emergency verifier thất bại/không khả dụng.
  const verified = await emergencyVerifier.verify({
    credential: request.credential,
    holderProof: request.holderProof,
    connection,
    audience: "emergency-control-plane"
  }); // validates issuer/signature, time, binding, schema
  const grant: EmergencyGrant = verified.grant;

  // Request ID/resource luôn phải được đối chiếu với metadata server.
  const resource = await inventory.requireRecoveryResource(request.resourceId);
  const now = trustedClock.now();
  const incident = await emergencyIncidents.requireTrusted(grant.incidentId);

  if (!incident.isAuthorized || incident.isClosed) throw new Forbidden();
  if (request.incidentId !== grant.incidentId) throw new Forbidden();
  if (grant.expiresAt <= now || grant.issuedAt > now) throw new Forbidden();
  if (!grant.allowedActions.includes(request.action)) throw new Forbidden();
  if (!grant.allowedResourceIds.includes(resource.id)) throw new Forbidden();
  if (grant.subjectId !== verified.subjectId) throw new Forbidden();
  if (!verified.holderBindingSatisfied) throw new Forbidden();
  const revocation = await emergencyRevocation.check(grant.id, now);
  if (revocation === "revoked") throw new Forbidden();
  if (revocation !== "valid") {
    throw new AuthorizationUnavailable();
  }

  // Không chạy command do client tự chỉ định.
  const operation = emergencyOperations.resolve(
    request.action, resource.type
  );
  if (!operation) throw new Forbidden();

  // Ghi bền vững tối thiểu trước khi thực hiện.
  await emergencyAudit.appendDurably({
    eventType: "emergency.action_attempted",
    grantId: grant.id,
    actorId: grant.subjectId,
    incidentId: grant.incidentId,
    action: request.action,
    resourceId: resource.id,
    policyRevision: grant.policyRevision
  });

  const result = await operation.execute(resource);
  await emergencyAudit.recordOutcomeDurably({
    grantId: grant.id,
    action: request.action,
    resourceId: resource.id,
    outcome: result.outcome,
    operationId: result.operationId
  });
  return result;
}
```

**Giải thích giới hạn của mã giả:**

- `emergencyVerifier.verify` phải bảo vệ nguồn cấp credential, trust anchor, khóa ký, audience, proof và định dạng token; không đơn thuần parse JSON rồi tin claim. Các trường action/resource từ HTTP cũng phải được kiểm tra schema tại runtime; kiểu TypeScript không thay thế kiểm tra dữ liệu mạng.
- `holderKeyId` và `holderProof` tượng trưng cho ràng buộc người nắm giữ; cách triển khai có thể dùng cơ chế chữ ký/khóa phần cứng, mTLS hoặc phương án phù hợp với hạ tầng.
- `emergencyIncidents` và `emergencyRevocation` cũng là các phụ thuộc availability. Nếu không thể kiểm tra trực tuyến, cần một phương án **được phê duyệt trước**, chẳng hạn grant self-contained có thời hạn rất ngắn và verifier cục bộ với revocation epoch đã biết; phải ghi nhận rõ cửa sổ quyền còn hiệu lực khi bị phân vùng. Không tự bỏ qua kiểm tra trong `catch`.
- `appendDurably` xảy ra trước side effect; nếu không thể ghi bằng chứng bắt buộc, thao tác phải bị chặn theo chính sách. Đối với kết quả sau thao tác, có thể dùng nhật ký bền vững, hàng đợi sự kiện và reconciliation để tránh mất dấu vết khi process crash.
- Operation `execute` không chấp nhận shell command tùy ý. Nếu có bước đổi cấu hình, giới hạn trường được thay đổi, áp dụng compare-and-swap/version guard và ghi lại bản trước/sau.
- Ví dụ chưa xử lý idempotency, request replay, đồng thời, compensating action và hết hạn khi operation chạy lâu. Production cần thiết kế chúng theo từng loại action.

### 6.1. Chống replay và lệnh lặp

Một credential hoặc request khẩn cấp bị sao chép có thể dẫn tới lệnh restart lặp liên tục. Với action có side effect, dùng `grantId`, `requestId`, `operationId`, proof nonce và cơ chế idempotency hợp lệ; đặt giới hạn số lần thực hiện và thời hạn. Đối với **request đã được thực hiện**, không tái thực thi chỉ vì client không nhận response.

Khi cần bảo vệ chống phát lại, PEP phải kiểm tra nonce/signature hoặc một cơ chế tương đương; chỉ có một token Bearer thời hạn ngắn vẫn có thể bị dùng lại trong cửa sổ hiệu lực nếu bị đánh cắp.

### 6.2. Chống TOCTOU và cấp quyền kéo dài ngoài ý muốn

Việc xác nhận grant lúc bắt đầu operation không giải quyết mọi trường hợp grant hết hạn hoặc incident bị đóng trong khi job dài vẫn chạy. Chính sách phải phân biệt:

1. **Bắt đầu thao tác:** cần quyền còn hiệu lực tại thời điểm nhận việc.
2. **Các bước đặc quyền tiếp theo:** có thể cần đánh giá lại grant/session hoặc một **capability giới hạn cho job cụ thể**.
3. **Công bố kết quả/đọc dữ liệu:** phải authorize riêng nếu có dữ liệu nhạy cảm hoặc artifact phát hành.

Không phát sinh một worker job `run_as_admin_forever` chỉ vì operator có quyền khởi tạo trong 10 phút.

## 7. RBAC, ABAC và tenant boundary trong tình huống khẩn cấp

Break-glass không xóa bỏ mô hình RBAC/ABAC; nó là một **quy tắc cấp quyền đặc biệt có điều kiện**, với vai trò và nguồn xác minh riêng.

### 7.1. RBAC: vai trò emergency nên tách biệt

Không mặc định kế thừa mọi permission của `system_admin`. Có thể định nghĩa:

```text
emergency_pdp_recovery:
  - control_plane:pdp_health_read
  - control_plane:pdp_restart

emergency_policy_restore:
  - control_plane:read_release_manifest
  - control_plane:activate_approved_policy_release

Không chứa:
  - tenant:all_data_read
  - user:impersonate
  - audit:delete
  - role_assignment:grant_platform_owner
```

Role là giới hạn trên của loại thao tác được cấp. Actor vẫn phải chứng minh incident, thời hạn và nguồn cấp grant hợp lệ tại thời điểm dùng.

### 7.2. ABAC: ngữ cảnh sự cố là điều kiện bắt buộc

Những attribute có thể quyết định:

| Thuộc tính | Nguồn tin cậy | Điều kiện |
| --- | --- | --- |
| `incident.status` | Incident record/đầu mối xác nhận ngoại tuyến đáng tin | Đang trong trạng thái được kích hoạt |
| `actor.emergency_eligible` | Danh sách provision sẵn, IAM độc lập | Chủ thể nằm trong nhóm đủ điều kiện |
| `auth.assurance` | Emergency verifier | Đạt mức xác minh yêu cầu |
| `approval.scope` | Approval đã ký/được xác minh | Đúng action, resource, tenant |
| `grant.expires_at` | Credential được xác thực | Chưa hết hạn theo đồng hồ tin cậy |
| `resource.environment` | Inventory đã quản lý | Đúng production/staging/region |
| `policy.revision` | Release manifest/nguồn chính sách tin cậy | Bản được phép và đủ mới |

Không suy diễn `incident.status=active` từ header client hoặc một flag trên giao diện. Khi attribute bắt buộc thiếu, xử lý `Indeterminate`/error và **không thực hiện**, trừ khi đã có một quy trình ngoại tuyến được phê duyệt thay thế chính xác thuộc tính đó.

### 7.3. Tenant isolation và dữ liệu nhạy cảm

Một operator platform có thể có nhiệm vụ khôi phục hạ tầng phục vụ nhiều tenant, nhưng điều đó không tự tạo quyền đọc báo cáo của mọi tenant. Nếu emergency grant cần truy cập tenant `t_red`, PEP phải ràng buộc tenant đích, action và resource thực.

Ví dụ:

```text
Grant: tenant=t_red, action=report:read_metadata,
       resource=report:r_17, incident=INC-2026-041

Được: đọc metadata đã cho phép để chẩn đoán.
Không được: export raw customer data,
            đọc report:r_18,
            chuyển sang tenant=t_blue,
            cấp tenant_owner cho operator.
```

Các nghĩa vụ như masking, watermark, session recording và audit vẫn áp dụng. Nếu người thực thi **không** có quyền data-plane thông thường, cần xác định rõ căn cứ pháp lý/chính sách và quy trình phê duyệt của quyền khẩn cấp thay thế; không được coi mọi incident đều cho phép vượt tenant isolation.

## 8. Audit, cảnh báo và bảo đảm có bằng chứng

Trong tình huống khẩn cấp, log càng quan trọng vì hành động đặc quyền có thể được thực thi ngoài luồng vận hành thường ngày.

### 8.1. Những sự kiện nên ghi

| Sự kiện | Nội dung cần lưu |
| --- | --- |
| `emergency.activation_requested` | Actor, incident, action/resource mong muốn, kênh yêu cầu |
| `emergency.activation_approved` | Người/hệ thống phê duyệt, scope, thời hạn, điều kiện |
| `emergency.activation_denied` | Reason code, actor/incident tham chiếu |
| `emergency.grant_issued` | Grant ID, subject, audience, scope, expiry, policy revision |
| `emergency.action_attempted` | Actor, incident, action/resource, request/operation ID |
| `emergency.action_completed` | Kết quả thực tế, tài nguyên thay đổi, thời gian |
| `emergency.action_failed` | Error code, trạng thái side effect đã/không xảy ra |
| `emergency.grant_revoked` | Ai thu hồi, lý do, thời điểm, phạm vi |
| `emergency.session_ended` | Kết thúc, cleanup, token/credential rotation status |
| `emergency.review_completed` | Chủ sở hữu hậu kiểm, kết luận và action items |

Không ghi plaintext password, raw token, khóa ký, private key hoặc dữ liệu khách hàng vào audit. Nếu ghi command/console session, cần loại thông tin bí mật và giới hạn quyền xem theo vai trò kiểm toán. Không để chính operator đã kích hoạt break-glass có thể sửa/xóa dấu vết liên quan.

### 8.2. “Audit unavailable” xử lý thế nào?

Mâu thuẫn phổ biến: break-glass được thiết kế cho lúc hạ tầng lỗi, nhưng audit trung tâm cũng có thể đang lỗi. Có một số phương án:

- Ghi nhật ký tại điểm thực thi vào **local durable append-only log** hoặc thiết bị/bộ nhớ lưu bền vững được bảo vệ.
- Ghi event vào transactional outbox cùng thay đổi cấu hình, sau đó đồng bộ tới SIEM khi kết nối hồi phục.
- Đưa lệnh qua một recovery proxy hoặc hệ thống recording độc lập với đường lỗi chính.
- Đối chiếu log runtime, change record, revision trước/sau và grant ID sau khi phục hồi.

Nếu không thể bảo đảm tối thiểu bằng chứng theo chính sách đã ban hành, **không được tự ý bỏ nghĩa vụ audit chỉ để thao tác thành công**. Mọi lựa chọn giảm mức ghi nhận để phục vụ cứu hộ phải là ngoại lệ được phê duyệt từ trước, có cơ chế bù đắp độc lập và giới hạn rõ.

### 8.3. Cảnh báo khẩn cấp

Các tín hiệu đáng theo dõi:

- Break-glass được kích hoạt **ngoài incident** hoặc ngoài diễn tập đã lên kế hoạch.
- Grant có scope bất thường, thời hạn dài, tenant/resource ngoài phạm vi đã duyệt.
- Nhiều lần kích hoạt thất bại hoặc thử dùng credential đã hết hạn.
- Action không nằm trong allowlist, ví dụ export dữ liệu hoặc xóa audit.
- Operator cố dùng grant trên environment/region khác.
- Cùng một grant được dùng đồng thời ở nhiều thiết bị hoặc phát lại proof.
- Grant không bị hủy khi incident kết thúc hoặc secret chưa được rotation.
- Thiếu event `action_completed` cho một `action_attempted` quá thời hạn.

Lỗi alarm không có nghĩa là xâm nhập đã xảy ra. Nhưng vì đây là quyền có rủi ro cao, mọi lần sử dụng nên tạo tín hiệu chủ động cho nhóm an ninh/on-call có quyền giám sát độc lập.

## 9. Kiểm thử và diễn tập break-glass

Một đường cứu hộ **không được diễn tập** có thể thất bại đúng lúc xảy ra sự cố, ví dụ credential hết hạn, operator không biết quy trình, hệ thống ký offline không còn trust anchor hoặc audit dự phòng đã ngừng hoạt động.

### 9.1. Ma trận kiểm thử

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| IdP/PDP bình thường, không có incident | Không thể dùng break-glass chỉ để thuận tiện |
| PDP down, operator hợp lệ có incident/grant | Chỉ action cứu hộ trong scope được thực hiện |
| PDP down, user thường thử gửi header `X-Emergency` | Bị từ chối; không có đường bypass |
| Wrong audience/issuer hoặc chữ ký không hợp lệ | Bị từ chối, không side effect |
| Grant hết hạn hoặc sai subject/holder proof | Bị từ chối |
| Operator được restart PDP A nhưng yêu cầu restart PDP B | Bị từ chối |
| Grant control-plane được dùng để export dữ liệu tenant | Bị từ chối |
| Incident đã đóng | Grant không còn được dùng theo hợp đồng thu hồi |
| Revocation service tạm không có mạng | Không tự mở quyền; xử lý theo offline policy/TTL được chấp thuận |
| Gửi lại cùng lệnh sau response timeout | Không tạo side effect lặp ngoài ý muốn |
| Audit trung tâm lỗi, local spool còn hoạt động | Ghi bền vững local, hoàn thành theo policy và đối soát sau |
| Không có bất kỳ kênh audit bắt buộc nào | Không thực hiện action nếu không có ngoại lệ dự phòng được phê duyệt |
| Chính sách emergency mới thêm action không được duyệt | Validator/review/PEP từ chối |
| Diễn tập tại staging với grant staging | Không thể dùng grant đó trên production |
| Operator rời nhóm hoặc thiết bị bị mất | Eligibility/credential bị thu hồi hoặc rotation theo quy trình |

### 9.2. Ví dụ kiểm thử giả lập

```ts
test("PDP lỗi không mở quyền cho request nghiệp vụ", async () => {
  pdp.evaluate.mockRejectedValue(new Error("PDP_UNAVAILABLE"));
  const viewer = fixtures.projectViewer("t_red");

  await expect(api.deleteDocument(viewer, "doc_17"))
    .rejects.toThrow(AuthorizationUnavailable);
  expect(repository.deleteDocument).not.toHaveBeenCalled();
});

test("emergency grant không vượt scope tài nguyên", async () => {
  const grant = fixtures.emergencyGrant({
    subjectId: "oncall_17",
    allowedActions: ["control_plane:pdp_restart"],
    allowedResourceIds: ["pdp_cluster:region_1"],
    expiresInSeconds: 300
  });
  const result = await emergencyApi.tryExecute(grant, {
    action: "control_plane:pdp_restart",
    resourceId: "pdp_cluster:region_2"
  });

  expect(result.status).toBe(403);
  expect(recoveryControl.restart).not.toHaveBeenCalled();
});

test("grant hết hạn không thể dùng lại", async () => {
  const grant = fixtures.expiredEmergencyGrant();
  const result = await emergencyApi.tryExecute(grant, {
    action: "control_plane:pdp_restart",
    resourceId: grant.allowedResourceIds[0]
  });

  expect(result.status).toBe(403);
  expect(recoveryControl.restart).not.toHaveBeenCalled();
});
```

Các helper là **mã giả học thuật**. Kiểm thử tích hợp cần chứng minh thực tế điểm phục hồi hoạt động khi IdP/PDP chính bị ngắt có kiểm soát; đồng thời xác minh API nghiệp vụ vẫn không mở quyền và audit dự phòng tạo đủ bằng chứng. Không thử ngắt dịch vụ production tùy tiện để diễn tập.

### 9.3. Lịch diễn tập và chỉ số

Tần suất tùy mức độ quan trọng của hệ thống; có thể bắt đầu với diễn tập định kỳ và sau các thay đổi lớn về IAM, PDP, network hoặc cấu hình recovery. Mỗi lần diễn tập cần:

1. Chọn failure mode và phạm vi môi trường.
2. Xác nhận danh sách operator và quyền đủ điều kiện.
3. Kiểm tra credential/khóa, approval và cách kích hoạt độc lập.
4. Thực hiện action an toàn hoặc thao tác mô phỏng, không làm hỏng production.
5. Đo khả năng hoàn thành, thời gian khôi phục, tỷ lệ thao tác bị từ chối và chất lượng audit.
6. Thu hồi grant, xác nhận không còn phiên hoạt động, xoay secret nếu đã lộ và review.

Số liệu có thể dùng: `emergency_activation_success_rate`, thời gian kích hoạt, thời gian đến hành động cứu hộ đầu tiên, `emergency_unauthorized_attempts_total`, độ trễ ghi audit, số grant còn hiệu lực sau incident và số hành động ngoài allowlist bị chặn.

## 10. Bài tập tình huống: Khôi phục PDP khi IdP không khả dụng

Một hệ thống SaaS có tenant `t_red` và `t_blue`. Lúc 02:00 UTC, IdP của tổ chức và PDP chính bị gián đoạn. Đội SRE cần khởi động lại `pdp_cluster:region_1` và chuyển sang policy release `v23` đã được phê duyệt. Họ có đường break-glass được chuẩn bị trước:

```text
subject: oncall_17
incident: INC-2026-041
allowed_actions:
  - control_plane:pdp_health_read
  - control_plane:pdp_restart
  - control_plane:activate_approved_policy_release
allowed_resources:
  - pdp_cluster:region_1
  - policy_release:v23
expires_at: 02:20 UTC
identity: independent emergency verification
audit: local durable spool + later synchronization
```

Trong lúc cứu hộ:

1. Operator muốn restart `pdp_cluster:region_1`.
2. Operator dùng grant này để restart `pdp_cluster:region_2`.
3. Một user bình thường gửi `X-Emergency: true` rồi gọi `DELETE /documents/doc_9` khi PDP đang down.
4. Operator thử xuất báo cáo từ tenant `t_blue` để “xem hệ thống đã chạy chưa”.
5. Incident đóng lúc 02:10 UTC nhưng grant hiển thị hết hạn lúc 02:20 UTC.
6. Audit trung tâm lỗi; hệ thống còn một local spool bền vững; sau đó spool cũng mất khả năng ghi.

**Câu hỏi:** Với mỗi trường hợp, giải thích hành động nào được phép, điều kiện nào phải kiểm tra, khi nào phải dừng, và cần lưu bằng chứng gì. Hãy phân biệt rõ hành động **cứu hộ control plane** và hành động **truy cập dữ liệu tenant**.

**Gợi ý đáp án:**

| Tình huống | Quyết định an toàn |
| --- | --- |
| 1 | Có thể `Permit` nếu identity, incident, grant, resource, time, revocation và audit bắt buộc hợp lệ. Ghi attempt/outcome và vận hành đúng allowlist. |
| 2 | `Deny` vì region 2 ngoài `allowed_resources`, dù operator là người trực ca. |
| 3 | `Deny`/lỗi availability cho request nghiệp vụ. Header tự khai không mở quyền; PDP down không phải lý do cho phép delete. |
| 4 | `Deny` vì `tenant:data_export` không nằm trong emergency scope. Không dùng đặc quyền phục hồi để truy cập dữ liệu tenant. |
| 5 | Grant phải bị thu hồi/không được dùng sau khi incident kết thúc theo hợp đồng. Cần cơ chế kiểm tra trạng thái và giới hạn độ trễ thu hồi; expiry 02:20 không bảo đảm tự thu hồi tại 02:10. |
| 6 | Khi local spool còn ghi bền vững, có thể tiếp tục các action phù hợp policy và đồng bộ sau. Khi không còn kênh ghi bằng chứng bắt buộc, phải chặn, trừ quy trình ngoại lệ độc lập đã được phê duyệt trước với cơ chế bằng chứng bù đắp. |

## 11. Những lỗi triển khai dễ gặp

| Anti-pattern | Vì sao nguy hiểm? | Cách tiếp cận thay thế |
| --- | --- | --- |
| `if (pdpDown) return Permit` | Mọi caller có thể vượt quyền khi hạ tầng lỗi | Emergency gate riêng, chỉ action allowlist |
| Tài khoản admin dùng chung không có người chịu trách nhiệm | Không biết ai thực hiện; secret dễ bị phát tán | Identity cá nhân hoặc checkout có audit/rotation |
| Session khẩn cấp không hết hạn | Quyền cứu hộ trở thành quyền thường trực | TTL cứng, không tự gia hạn |
| Policy emergency chứa `action=*`, `resource=*` | Blast radius rộng, khó review | Tách permission theo hành động và resource cụ thể |
| Mọi tenant đều bị coi là một scope | Nguy cơ rò dữ liệu chéo tenant | Scope tenant tường minh và kiểm tra từng đối tượng |
| Phụ thuộc cùng IdP/PDP đang lỗi | Đường cứu hộ không dùng được | Phương án xác minh độc lập đã được diễn tập |
| Token Bearer bị lộ dùng lại được | Kẻ tấn công tận dụng cửa sổ cứu hộ | Sender constraint/proof, nonce, TTL, revoke |
| Audit chỉ ghi ở SIEM chính | SIEM lỗi sẽ mất dấu vết | Local durable log/outbox/recording độc lập |
| Bỏ qua revoke khi không có mạng | Grant bị thu hồi vẫn mở quyền | Cửa sổ validity nhỏ, offline policy đã được phê duyệt |
| Emergency operator được phép xóa audit | Có thể che hành động đặc quyền | Tách vai trò kiểm toán, append-only, cảnh báo |
| Không diễn tập | Quy trình hỏng trong sự cố thật | Diễn tập theo failure domain và hậu kiểm |

## 12. Checklist thiết kế và review

Trước khi đưa break-glass vào production, xác minh:

- **Failure mode:** đã xác định chính xác IdP/PDP/secret manager/audit nào có thể lỗi, và đường cứu hộ thực sự độc lập?
- **Identity:** ai được phép kích hoạt, bằng chứng xác minh nào, credential được bảo vệ và xoay vòng ra sao?
- **Scope:** action, resource, tenant, environment, audience có allowlist tường minh và tối thiểu?
- **Trigger:** incident/drill, điều kiện kích hoạt, approval và quy trình ngoại tuyến đã phê duyệt trước?
- **Expiry/revoke:** TTL cứng, quy định gia hạn, đóng phiên, xử lý phân vùng mạng và khả năng thu hồi đã được kiểm thử?
- **Enforcement:** PEP kiểm tra từng action tại server; không có nhánh `catch => Permit` hoặc tin header client?
- **Obligations:** audit, masking, recording, phê duyệt và yêu cầu bổ sung còn hiệu lực khi cứu hộ?
- **Tenant isolation:** break-glass control plane không tự cấp quyền đọc/ghi dữ liệu tenant?
- **Evidence:** activation, action, outcome, revoke, review được lưu bền vững và nhóm kiểm toán độc lập có thể đối chiếu?
- **Resilience:** đã kiểm thử PDP/IdP/audit chính ngừng hoạt động có kiểm soát, cùng các trường hợp credential sai, replay và scope vượt quyền?
- **Recovery:** có kế hoạch đưa policy/role/configuration về trạng thái chuẩn, thu hồi grant và xử lý các thay đổi còn tồn tại?
- **Ownership:** ai chịu trách nhiệm cập nhật policy, vận hành khóa khẩn cấp, diễn tập và review sau sự cố?

## 13. Ghi nhớ

**Break-glass authorization** là cơ chế phân quyền khẩn cấp **được chuẩn bị trước** để bảo vệ khả năng khôi phục khi hệ thống định danh hoặc policy gặp sự cố. Nó không biến `Deny`, `Indeterminate` hay timeout thành `Permit`. Một thiết kế đúng phải xác minh **chủ thể**, giới hạn **hành động và tài nguyên/tenant**, kiểm tra **ngữ cảnh incident**, dùng **grant ngắn hạn**, thực thi ở **server**, lưu **audit bền vững**, hỗ trợ **thu hồi và hậu kiểm**. Đường cứu hộ có thể hoạt động độc lập với một thành phần đang lỗi, nhưng không vì thế mà xóa bỏ các ranh giới bảo mật. Mục tiêu cuối cùng là **phục hồi dịch vụ trong phạm vi quyền cần thiết, không tạo quyền truy cập lâu dài hoặc không thể kiểm toán**.
