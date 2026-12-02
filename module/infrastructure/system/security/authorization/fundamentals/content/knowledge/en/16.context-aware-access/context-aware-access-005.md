# Risk score trong context-aware access

Lan là biên tập viên của tenant A và thường xuyên đọc tài liệu từ một thiết bị đã đăng ký. Một ngày, có yêu cầu xuất dữ liệu lớn từ phiên đăng nhập của Lan trên thiết bị chưa từng thấy, sau nhiều lần xác thực thất bại. Lan **vẫn có role** `editor`, nhưng ngữ cảnh truy cập lúc này khác hẳn. Hệ thống có nên cho phép xuất dữ liệu chỉ dựa trên role?

**Risk score** là một cách tổng hợp những *tín hiệu rủi ro* tại thời điểm xử lý request thành điểm số hoặc mức phân loại để hỗ trợ **context-aware authorization**. Điểm số giúp policy điều chỉnh hành vi: tiếp tục kiểm tra quyền thông thường, yêu cầu xác thực mạnh hơn (*step-up authentication*), giới hạn phạm vi hoặc từ chối thao tác có rủi ro cao. Nó **không thay thế** authentication, RBAC, ABAC, quyền theo object/tenant hay quyết định cuối của Policy Decision Point (PDP).

Bài thuộc chương **Context-aware access** trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Mục tiêu là đưa risk score vào mô hình **subject – action – resource – context** đúng cách: dùng tín hiệu đáng tin cậy, chọn ngưỡng theo loại hành động và tài nguyên, thực thi ở server, quản trị chính sách, kiểm toán, đồng thời kiểm thử các lỗ hổng truy cập khi tín hiệu rủi ro bị giả, chậm hoặc không có.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **risk signal**, **risk score**, **risk band**, **confidence**, **step-up** và quyết định phân quyền có xét ngữ cảnh.
- Phân biệt **độ tin cậy của phiên/thiết bị**, **nguy cơ của thao tác** và **quyền nghiệp vụ** vốn được cấp qua role, ACL hoặc policy.
- Thiết kế phép chấm điểm minh họa có giới hạn, có nguồn dữ liệu, phiên bản và cách xử lý trường hợp thiếu tín hiệu.
- Đặt ngưỡng dựa trên **action, resource classification và hậu quả** của thao tác, không dùng một ngưỡng cố định cho mọi API.
- Xây luồng **PEP → PDP / risk engine → yêu cầu step-up hoặc DENY → đánh giá lại** mà không tự cấp quyền.
- Xác định những tín hiệu nào có thể tin cậy; xử lý proxy, IP, device attestation, token/session, time, telemetry và khả năng giả mạo.
- Chống race condition, cache sai phạm vi, score lỗi thời, replay challenge, BOLA/IDOR và truy cập chéo tenant.
- Thiết kế audit, metrics, kiểm thử fault injection và quy trình hiệu chỉnh rủi ro để giảm cấp quyền sai và từ chối nhầm.

## 2. Risk score trả lời câu hỏi gì?

RBAC chủ yếu trả lời: **principal được gán nhóm permission nào?** ABAC có thể thêm điều kiện như tenant, owner, classification và state. Risk score bổ sung một đánh giá: **bối cảnh hiện tại có tín hiệu bất thường đáng quan tâm đến mức nào?**

Ví dụ, cùng một user yêu cầu `document:read` trên cùng tài liệu:

| Ngữ cảnh | Tín hiệu điển hình | Hành vi policy có thể chọn |
| --- | --- | --- |
| Phiên quen thuộc, thiết bị đã xác minh, không có cảnh báo | Rủi ro thấp | Tiếp tục kiểm tra permission/ACL bình thường |
| Thiết bị mới và đăng nhập vừa có nhiều lần thất bại | Rủi ro tăng | Có thể yêu cầu step-up trước khi trả dữ liệu nhạy cảm |
| Phiên bị phát hiện có dấu hiệu đánh cắp hoặc token bị thu hồi | Rủi ro rất cao / tín hiệu cấm | Chặn; không mở quyền dù có MFA |
| Không lấy được dữ liệu phiên bắt buộc vì risk service timeout | Không thể đánh giá đáng tin | Fail closed cho thao tác cần kiểm tra rủi ro |

**Điểm số không phải quyết định `PERMIT`.** Một request có score bằng 0 vẫn phải bị từ chối nếu actor không có `document:read`, không thuộc tenant hoặc không có quyền trên object. Ngược lại, role `admin` không làm mất hiệu lực tín hiệu rủi ro về phiên bị xâm nhập.

### Một định nghĩa chính xác

Một risk score có thể được biểu diễn:

```text
RiskAssessment = {
  score: 0..100,
  band: LOW | MEDIUM | HIGH,
  evaluatedAt,
  modelVersion,
  signalVersions,
  confidence,
  reasons
}
```

Trong bài, **0 là ít dấu hiệu rủi ro, 100 là nhiều dấu hiệu rủi ro**. Đây là **quy ước minh họa**, không phải chuẩn chung: một số hệ thống dùng chiều ngược lại hoặc dùng mức phân loại thay vì số. Một score bằng 70 **không có nghĩa xác suất bị tấn công là 70%** trừ khi mô hình được hiệu chỉnh và diễn giải theo một xác suất cụ thể có kiểm chứng.

## 3. Risk score nằm ở đâu trong authorization?

Trong hệ thống có RBAC/ABAC, risk score là **một thuộc tính ngữ cảnh đầu vào policy**, không phải bộ cấp role mới.

```text
Authorize(
  subject  = tenant principal + assigned roles + grants,
  action   = "document:export",
  resource = document / project / classification,
  context  = risk assessment + authentication strength + request metadata
)
```

Một cách tổ chức:

| Thành phần | Trách nhiệm |
| --- | --- |
| **Authentication** | Xác minh người dùng hoặc workload identity; nhận diện mức xác thực đã đạt |
| **PEP** | Thu thập dữ liệu request đáng tin, gọi các thành phần cần thiết và **không thực thi** khi thiếu Permit hợp lệ |
| **Risk engine / risk service** | Chuẩn hóa tín hiệu và tạo score/band có timestamp, provenance, version |
| **PIP** | Cung cấp thuộc tính ngữ cảnh, subject hoặc resource cần cho policy |
| **PDP** | Kết hợp role, object, tenant, risk score, auth strength và policy để ra quyết định |
| **PAP** | Quản trị ngưỡng, quy tắc step-up, nguồn tín hiệu, phiên bản và phê duyệt thay đổi |
| **Session / challenge service** | Thực thi và xác minh xác thực bổ sung khi policy yêu cầu |

Risk service có thể được triển khai như một PIP hoặc thành phần tính toán riêng; không có yêu cầu rằng mọi hệ thống phải có đúng tên service này.

### Quyết định chính sách có thể hơn hai lựa chọn

Tại tầng nghiệp vụ, có thể biểu diễn **Permit / Deny / StepUpRequired / Error**. Tuy nhiên, giao thức PDP cụ thể có thể chỉ trả Boolean decision và kèm context/obligations theo khả năng hỗ trợ; **không mặc định mọi PDP đều có enum `STEP_UP`**. Trong các tích hợp như vậy, PEP cần một hợp đồng rõ để biết khi nào yêu cầu challenge và **không coi một response thiếu dữ liệu là Permit**.

## 4. Risk signal: điểm số được hình thành từ những gì?

*Risk signal* là một quan sát có thể giúp đánh giá khả năng request bị lạm dụng. Không có tín hiệu đơn lẻ nào chắc chắn chứng minh một user là attacker.

| Tín hiệu | Nguồn phù hợp | Điều cần thận trọng |
| --- | --- | --- |
| **Nhiều lần xác thực thất bại gần đây** | Identity Provider / authentication service | Đếm theo cửa sổ thời gian, tránh user khác cố ý gây lỗi để khóa tài khoản nạn nhân |
| **Đăng nhập bằng thiết bị chưa được xác minh** | Device management / attestation | User có thể đổi điện thoại hợp lệ; cookie “thiết bị cũ” không phải bằng chứng mạnh |
| **Thay đổi mạng bất thường** | Edge/gateway hoặc risk telemetry | NAT, VPN, mạng di động và du lịch hợp pháp có thể làm tín hiệu nhiễu |
| **IP reputation** | Dịch vụ threat intelligence được quản trị | Có thể lỗi thời, false positive; IP chia sẻ không phải danh tính |
| **Tốc độ gọi API bất thường** | Server-side request telemetry | Batch hợp lệ cũng có thể lớn; cần chuẩn hóa theo action và tenant |
| **Dấu hiệu token reuse/replay** | Session/credential protection | Một số dấu hiệu mạnh cần chặn độc lập, không chỉ cộng điểm |
| **Mức xác thực của phiên** | Authentication server / IdP | Không tin claim mức xác thực chưa được xác minh hoặc không còn mới |
| **Hành vi xuất dữ liệu lớn** | API/service telemetry | Khối lượng, field classification và đích xuất cần được tính theo chính sách |
| **Danh tiếng workload/device** | Endpoint security / attestation | Không áp dụng giả định về thiết bị người dùng cho service principal |
| **Thời điểm và địa điểm bất thường** | Dữ liệu bối cảnh đã chuẩn hóa | Vị trí dựa IP chỉ xấp xỉ; tránh coi “impossible travel” là bằng chứng tuyệt đối |

**Client input không phải tín hiệu đáng tin chỉ vì có tên hợp lý.** `req.body.deviceTrusted=true` hay header `X-Risk-Score: 0` do client gửi không được dùng làm cơ sở bỏ qua kiểm tra quyền.

### Mức mạnh của tín hiệu khác nhau

Phân biệt:

- **Tín hiệu xác định hành vi bị cấm**, ví dụ session đã bị thu hồi: chặn theo policy trực tiếp, **không để các tín hiệu khác cộng trừ và làm giảm mức rủi ro**.
- **Tín hiệu bất thường có nhiễu**, ví dụ thiết bị mới hoặc IP lạ: có thể được dùng để tính điểm, step-up hoặc theo dõi.
- **Tín hiệu không có/không thể xác minh:** không được tự động diễn giải là “không có rủi ro”.

Một score tốt thường phải kết hợp **hard-block rules** với scoring thay vì cố biểu diễn mọi điều kiện bảo mật bằng cùng một tổng số.

## 5. Thiết kế một thang điểm minh họa

Giả sử chúng ta xây score 0–100, điểm càng cao càng cần thận trọng.

| Tín hiệu đã kiểm chứng | Điểm cộng minh họa |
| --- | ---: |
| Thiết bị chưa được xác minh | +25 |
| Nhiều lần xác thực thất bại trong cửa sổ gần đây | +20 |
| Mạng có chỉ báo đe dọa đáng tin | +30 |
| Hành vi truy cập vượt baseline của chính loại action | +25 |
| Session có dấu hiệu token replay được xác nhận | **BLOCK**, không chỉ cộng điểm |

Một công thức cơ bản:

```text
Nếu có hard-block signal đáng tin:
    assessment = BLOCK
Nếu thiếu tín hiệu bắt buộc:
    assessment = UNKNOWN
Ngược lại:
    score = min(100, tổng trọng số các tín hiệu đã xác minh)
```

Ví dụ thiết bị chưa được xác minh (+25) và nhiều lần thất bại (+20) cho **score = 45**. Nếu thêm chỉ báo mạng (+30), **score = 75**. Những trọng số chỉ phục vụ **học tập**; không nên sao chép vào production nếu chưa có dữ liệu xác thực, kiểm thử bias và hiệu chỉnh theo risk appetite.

### Vì sao tổng điểm đơn giản chưa đủ cho production?

Một số tín hiệu **tương quan**: IP lạ, địa điểm lạ và thiết bị mới có thể xuất hiện cùng lúc khi user đi công tác. Cộng độc lập có thể tính một thay đổi ba lần. Ngược lại, một tín hiệu rất mạnh như session bị thu hồi không nên bị “bù” bởi nhiều tín hiệu tốt.

Mô hình cần xem xét:

1. **Độ tin cậy và nguồn** của từng tín hiệu.
2. **Cửa sổ quan sát** và độ mới của dữ liệu.
3. **Tương quan, trùng lặp** giữa feature.
4. **Ngưỡng theo action/resource** và chi phí từ chối nhầm.
5. **Độ ổn định, khả năng giải thích và hiệu chỉnh** của output.
6. **Biến động dữ liệu (drift)** sau khi triển khai.

Một heuristic dễ giải thích có thể phù hợp hơn mô hình phức tạp khi ít dữ liệu; ML có thể được dùng ở quy mô lớn nhưng vẫn cần governance, chống lạm dụng và kiểm thử.

## 6. Mức risk score và ngưỡng theo action

Không nên dùng quy tắc kiểu “score dưới 50 thì mọi hành động được phép”. Ngưỡng phải được xét cùng **mức độ nhạy cảm và hậu quả** của action, resource, subject và policy.

| Action/resource minh họa | Score thấp: tiếp tục kiểm quyền | Score trung bình: step-up nếu đủ điều kiện | Score cao: từ chối |
| --- | --- | --- | --- |
| `document:read` tài liệu nội bộ | 0–39 | 40–69 | 70–100 |
| `document:export` dữ liệu nhạy cảm | 0–19 | 20–49 | 50–100 |
| `role:assign_privileged` | 0–9 | 10–29, cộng phê duyệt nếu policy yêu cầu | 30–100 |

Đây là **ngưỡng giả định để luyện tư duy**, không phải thông số bảo mật nên dùng thật. Với một ứng dụng khác, cách phân chia có thể khác, và có trường hợp **rủi ro cao phải chặn bất kể MFA**.

### Điều kiện đầu tiên luôn là quyền cơ sở

Đối với `document:export`:

```text
BaseAuthorization =
  ActorAuthenticated
  AND TenantPrincipalActive
  AND HasActionPermission("document:export")
  AND ResourceScopeAllowed
  AND ClassificationAndFieldPolicyAllowed
  AND NoApplicableDenyRule

FinalAuthorization =
  BaseAuthorization
  AND RiskPolicySatisfied
  AND RequiredObligationsSatisfied
```

Nếu `BaseAuthorization=false`, không có MFA nào “nâng cấp” một viewer thành exporter. Nếu `BaseAuthorization=true` nhưng risk policy yêu cầu step-up, PEP **chưa được export** cho đến khi challenge hợp lệ, request được đánh giá lại và mọi điều kiện vẫn đúng.

### Risk score là thông tin bổ trợ, không phải toàn bộ ngữ cảnh

Risk score có thể được kèm theo:

- `confidence` hoặc trạng thái chất lượng dữ liệu.
- `assessment_age` / `evaluated_at`.
- `model_version` và `policy_version`.
- Danh sách reason code nội bộ đã lọc.
- `authentication_strength` và thời điểm chứng minh yếu tố xác thực.
- Cờ `hard_block` nếu có tín hiệu đủ để chặn độc lập.

Policy nên biết score còn mới hay không, chứ không chỉ so sánh một số nguyên.

## 7. Luồng request với risk score

```mermaid
flowchart TD
    A["HTTP request"] --> B["Authentication: actor/session hợp lệ"]
    B --> C["Resolve principal theo tenant + action + resource"]
    C --> D["PEP kiểm quyền cơ sở RBAC/ABAC/ACL"]
    D --> E{"Đủ quyền cơ sở?"}
    E -- "Không" --> DENY["Từ chối; không tiết lộ resource"]
    E -- "Có" --> F["Lấy tín hiệu và đánh giá risk score đáng tin"]
    F --> G{"Assessment hợp lệ, còn mới, không hard-block?"}
    G -- "Không" --> STOP["Deny hoặc fail closed theo nguyên nhân"]
    G -- "Có" --> H{"Policy ngữ cảnh yêu cầu gì?"}
    H -- "DENY" --> DENY
    H -- "STEP_UP" --> M["Tạo challenge có scope, TTL, nonce"]
    M --> N{"Challenge hợp lệ và request được đánh giá lại?"}
    N -- "Không" --> STOP
    N -- "Có" --> P["PEP xác minh Permit, obligations và dữ liệu hiện hành"]
    H -- "PERMIT" --> P
    P --> Q{"Tenant/object/state/permission vẫn hợp lệ?"}
    Q -- "Không" --> DENY
    Q -- "Có" --> R["Thực thi có điều kiện; audit"]
```

Một số PDP cho phép risk engine cung cấp thuộc tính trước khi PDP đánh giá tổng thể thay vì có hai lần kiểm quyền độc lập. Sơ đồ tách **base authorization** và **risk gate** để giải thích; quyết định cuối vẫn phải theo một hợp đồng nhất quán, có nguyên tắc deny by default.

### Vì sao phải kiểm quyền cơ sở trước khi đưa ra challenge?

Nếu một user không có quyền đọc tài liệu tenant B, phản hồi “hãy dùng MFA để tiếp tục” có thể tiết lộ rằng tài liệu ấy tồn tại và tạo ấn tượng MFA có thể vượt ACL. Với tài nguyên nhạy cảm, kiểm quyền và giới hạn hiển thị metadata **trước khi gửi challenge** giúp tránh việc risk engine trở thành oracle tiết lộ object.

## 8. Step-up authentication: hành vi chuẩn bị, không phải Permit

*Step-up authentication* là yêu cầu user chứng minh thêm một yếu tố hoặc phương thức xác thực mạnh hơn trước khi thực hiện action nhạy cảm.

Ví dụ:

1. Lan có `document:export` trong tenant A trên project A1.
2. Risk score của yêu cầu xuất dữ liệu là 35; policy export đặt mức này vào nhóm cần step-up.
3. PEP **không tạo export job**, mà phát một challenge gắn với actor, tenant, action, resource scope và request intent.
4. User hoàn tất MFA chống phishing theo chính sách.
5. Server xác minh challenge, thời hạn, nonce, binding của actor và scope.
6. PEP/PDP **đánh giá lại** quyền cơ sở, trạng thái resource, policy, risk signal và mức xác thực mới.
7. Chỉ khi có Permit hợp lệ, server mới tạo job có scope tương ứng.

### Những điều MFA không sửa được

MFA không:

- Cấp quyền export nếu role/ACL không cho.
- Chuyển principal tenant A thành member tenant B.
- Bỏ qua legal hold hoặc trạng thái resource.
- Chữa một token đã bị xác nhận đánh cắp hay phiên đã bị thu hồi.
- Bảo đảm device/network vẫn đáng tin sau challenge.

**Step-up nâng độ tin cậy xác thực của phiên, không thay thế authorization.** Với một số tín hiệu nghiêm trọng, chính sách có thể chặn dù user hoàn thành MFA.

### Ràng buộc challenge tránh replay

Challenge nên được ràng buộc với ít nhất:

```text
challenge = {
  actorId,
  tenantId,
  action,
  resourceOrScope,
  requestIntentHash,
  issuedAt,
  expiresAt,
  nonce,
  requiredAuthnStrength,
  challengeStatus
}
```

Nếu có thể, challenge dùng **một lần** và được xác minh tại server. Không cho phép lấy challenge từng phát hành cho `document:read` để sử dụng cho `role:assign`; không cho đổi `tenantId` hoặc `resourceId` sau khi đã xác minh challenge.

## 9. Nguồn tín hiệu và ranh giới tin cậy

Một risk score có ý nghĩa bảo mật chỉ khi tín hiệu đầu vào đến từ nguồn có thẩm quyền hoặc được xác minh đủ mạnh.

### IP và reverse proxy

`X-Forwarded-For` do client gửi có thể bị giả. Server chỉ nên sử dụng giá trị do **reverse proxy/gateway tin cậy** cung cấp sau khi proxy đã xóa hoặc chuẩn hóa header ngoài mạng, với danh sách proxy đáng tin và quy tắc parse rõ ràng. Ngay cả khi IP đúng, nó **không chứng minh danh tính user**.

Không xây policy:

```text
allow if X-Forwarded-For == "office-ip"
```

vì người gửi có thể giả header hoặc nhiều người cùng dùng một IP. Địa chỉ mạng chỉ là một tín hiệu, còn identity/session/action/object vẫn cần được xác minh.

### Thiết bị và cookie nhận diện

Một cookie ghi “device known” có thể bị sao chép, bị xóa hoặc được tạo bởi script không đáng tin. Nếu thiết bị là điều kiện quan trọng, cân nhắc device-bound credential, attestation, enrollment hoặc xác minh mạnh theo khả năng hạ tầng. Không biến thiếu cookie thành bằng chứng user gian lận; đó có thể chỉ là thiết bị mới hợp lệ.

### Tín hiệu từ client

Một số thông tin như fingerprint trình duyệt, user-agent, timezone hoặc thông số thiết bị có thể bị giả; chúng cũng đặt ra vấn đề quyền riêng tư. Chúng có thể bổ sung phân tích rủi ro, nhưng **không được dùng riêng để vượt chính sách quyền truy cập**. Tránh dùng fingerprint xâm lấn khi không cần thiết.

### Telemetry theo actor/action/tenant

Request rate, lượng dữ liệu tải và lịch sử lỗi nên được đo **tại server**. Không so sánh một giao dịch export hợp lệ 10.000 bản ghi với một request đọc 1 object mà không chuẩn hóa theo loại action. Tenant lớn và tenant nhỏ cũng có baseline khác nhau; điều này cần được xét khi hiệu chỉnh.

## 10. Điểm số minh họa bằng TypeScript

Ví dụ dưới đây dùng các tín hiệu **đã được chuẩn hóa từ server**. Nó trình bày cách xử lý hard block và missing signal; đây không phải mô hình chấm điểm được hiệu chỉnh cho môi trường thật.

```ts
type VerifiedRiskSignals = {
  source: "trusted-risk-pip";
  sessionRevoked: boolean;
  confirmedTokenReplay: boolean;
  deviceUnverified: boolean;
  recentFailedAuthBurst: boolean;
  threatNetworkIndicator: boolean;
  anomalousActionVolume: boolean;
  observedAtMs: number;
  signalVersion: string;
};

type RiskAssessment =
  | { kind: "BLOCK"; reason: string; modelVersion: string }
  | { kind: "UNKNOWN"; reason: string; modelVersion: string }
  | {
      kind: "SCORED";
      score: number;
      evaluatedAtMs: number;
      signalVersion: string;
      modelVersion: string;
      reasons: readonly string[];
    };

function calculateRisk(
  signals: VerifiedRiskSignals | null,
  nowMs: number
): RiskAssessment {
  const modelVersion = "risk-demo-v1";
  if (!signals || signals.source !== "trusted-risk-pip") {
    return { kind: "UNKNOWN", reason: "NO_TRUSTED_SIGNALS", modelVersion };
  }
  if (!Number.isFinite(signals.observedAtMs) ||
      signals.observedAtMs > nowMs + 1000 ||
      nowMs - signals.observedAtMs > 30_000) {
    return { kind: "UNKNOWN", reason: "STALE_SIGNAL_SET", modelVersion };
  }
  // Không dùng score để bù trừ tín hiệu phải chặn.
  if (signals.sessionRevoked || signals.confirmedTokenReplay) {
    return { kind: "BLOCK", reason: "SESSION_COMPROMISE", modelVersion };
  }

  const weights = [
    [signals.deviceUnverified, 25, "DEVICE_UNVERIFIED"],
    [signals.recentFailedAuthBurst, 20, "FAILED_AUTH_BURST"],
    [signals.threatNetworkIndicator, 30, "NETWORK_THREAT"],
    [signals.anomalousActionVolume, 25, "ACTION_VOLUME"]
  ] as const;

  let score = 0;
  const reasons: string[] = [];
  for (const [active, weight, reason] of weights) {
    // Đầu vào runtime vẫn cần được validate trước khi vào hàm này.
    if (active) {
      score += weight;
      reasons.push(reason);
    }
  }
  return {
    kind: "SCORED",
    score: Math.min(100, score),
    evaluatedAtMs: nowMs,
    signalVersion: signals.signalVersion,
    modelVersion,
    reasons
  };
}
```

**Giới hạn của ví dụ:**

- Kiểu TypeScript **không kiểm chứng dữ liệu runtime**. Adapter PIP phải validate schema, kiểu Boolean, timestamp, issuer/service identity, tenant/session binding và độ mới. Không chấp nhận `source` chỉ vì một JSON tự khai có chuỗi `trusted-risk-pip`.
- Mốc 30 giây, trọng số và hard-block signal là **đầu vào giả định**, phải được thiết kế lại theo dữ liệu và chính sách thực tế.
- Score này là **heuristic**, không có calibration hoặc chứng minh thống kê; chỉ minh họa dòng điều khiển an toàn.
- Nếu một tín hiệu bắt buộc không có, adapter phải trả `UNKNOWN` thay vì tự biến nó thành `false` để hạ score.
- Risk computation có thể đặt trong service riêng; PEP không được cho client tự truyền output score để quyết định quyền.

## 11. Tích hợp risk score với ABAC và RBAC

Ví dụ một policy duyệt quyền đọc:

```text
PERMIT document:read khi:
  principal.active == true
  principal.tenant_id == resource.tenant_id
  principal có permission document:read
  principal được phép đọc resource theo owner/ACL/visibility
  subject.clearance >= resource.classification
  session không bị revocation/hard-block
  risk.score là số hợp lệ và còn mới
  và:
     risk.score < 40
     HOẶC
     40 <= risk.score < 70
       và step-up MFA hợp lệ, bound với action/resource

Nếu risk.score >= 70: DENY.
Nếu thiếu tín hiệu bắt buộc: không Permit.
```

### Rego (OPA) minh họa

Ví dụ Rego v1 giả định `input` do PEP/PIP đáng tin xây dựng, **không nhận nguyên JSON từ client**:

```rego
package documents.context_access

import rego.v1

default allow := false

base_allowed if {
  input.subject.active == true
  input.subject.tenant_id == input.resource.tenant_id
  input.action == "document:read"
  some i
  input.subject.permissions[i] == "document:read"
  input.resource.owner_principal_id == input.subject.principal_id
}

risk_valid if {
  input.context.risk.kind == "SCORED"
  input.context.risk.fresh == true
  is_number(input.context.risk.score)
  input.context.risk.score >= 0
  input.context.risk.score <= 100
  input.context.session_revoked == false
}

allow if {
  base_allowed
  risk_valid
  input.context.risk.score < 40
}

allow if {
  base_allowed
  risk_valid
  input.context.risk.score >= 40
  input.context.risk.score < 70
  input.context.authn_strength == "phishing_resistant_mfa"
  input.context.step_up_bound_to_request == true
}
```

Trong ví dụ này, role/permission, tenant và owner vẫn được kiểm **trước** khi cho phép. Risk cao hoặc không biết risk sẽ không có rule `allow` nào match và `default allow := false` có hiệu lực. `fresh` và `step_up_bound_to_request` phải do server kiểm chứng, không do browser đặt.

**Không nên coi policy mẫu đã hoàn chỉnh:** nó cố ý bỏ qua classification/ACL đa dạng, state machine, nhóm resource, obligations và revocation đồng thời để tập trung vào risk. Nếu một tài liệu được chia sẻ qua ACL thay vì owner, cần bổ sung rule object phù hợp; không bỏ kiểm object để hỗ trợ tài liệu chia sẻ.

### Risk score có thể dùng như obligation thay vì cổng tuyệt đối

Một thiết kế khác để PDP quyết định `PERMIT` có kèm nghĩa vụ “yêu cầu step-up” hoặc “chỉ trả dữ liệu đã redaction” nếu engine/hợp đồng hỗ trợ. Khi đó, **PEP phải hiểu và hoàn thành obligation trước khi thực thi**. Không được bỏ qua nghĩa vụ vì client không hiển thị giao diện MFA.

## 12. Server PEP: kiểm quyền, kiểm risk rồi mới thực thi

Ví dụ TypeScript gần pseudocode cho action xuất tài liệu:

```ts
async function requestDocumentExport(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const projectId = parseProjectId(req.params.projectId);

  const principal = await tenantPrincipals.findActiveByActor({
    actorId: actor.id,
    tenantId
  });
  if (!principal) throw new ForbiddenError();

  // Tải phạm vi và phân loại tài nguyên từ DB/PIP đáng tin.
  const project = await projects.findOne({ tenantId, projectId });
  if (!project) throw new NotFoundError();

  const action = "document:export";
  const baseDecision = await trustedPdp.evaluateBase({
    subject: principal,
    action,
    resource: {
      type: "project",
      id: project.id,
      tenantId: project.tenantId,
      classification: project.classification,
      version: project.version
    }
  });
  // Validate kết quả từ PDP; PDP timeout/lỗi phải fail closed.
  if (!isVerifiedPermit(baseDecision)) throw new ForbiddenError();

  let assessment: RiskAssessment;
  try {
    const signals = await trustedRiskPip.getVerifiedSignals({
      actorId: actor.id,
      sessionId: actor.sessionId,
      tenantId,
      action,
      resourceScope: project.id
    });
    assessment = calculateRisk(signals, Date.now());
  } catch (error) {
    await audit.recordRiskServiceFailure({ actorId: actor.id, tenantId });
    throw new ServiceUnavailableError("RISK_ASSESSMENT_UNAVAILABLE");
  }

  if (assessment.kind === "UNKNOWN") {
    throw new ServiceUnavailableError("RISK_ASSESSMENT_UNAVAILABLE");
  }
  if (assessment.kind === "BLOCK") {
    await audit.recordRiskBlocked({ actorId: actor.id, tenantId, action });
    throw new ForbiddenError();
  }

  const riskScore = assessment.score;
  if (riskScore >= 50) {
    throw new ForbiddenError();
  }
  if (riskScore >= 20) {
    const stepUpOk = await stepUpService.verifyBoundChallenge({
      actorId: actor.id,
      tenantId,
      action,
      resourceScope: project.id,
      challengeResponse: req.body.stepUpResponse
    });
    if (!stepUpOk) {
      // Một challenge hợp lệ được tạo và trả theo hợp đồng ứng dụng.
      // Không tạo export job trước khi xác minh thành công.
      throw new StepUpRequiredError();
    }
  }

  // Sau challenge, revalidate policy, membership, scope và resource.
  // Đây là contract bắt buộc; không coi Permit cũ là vĩnh viễn.
  const finalPermit = await authorization.recheckForExport({
    actor,
    principal,
    tenantId,
    projectId,
    action,
    riskAssessment: assessment,
    requireFreshStepUp: riskScore >= 20
  });
  if (!finalPermit) throw new ForbiddenError();

  // Job lưu initiator, tenant, project, action, policy/version và scope.
  // Worker vẫn phải kiểm tra tại thời điểm tạo artifact theo policy.
  const job = await exportJobs.createAuthorized({
    initiator: actor.id,
    tenantId,
    projectId,
    action,
    riskModelVersion: assessment.modelVersion
  });
  return res.status(202).json({ jobId: job.id });
}
```

**Đọc ví dụ như một thiết kế khái niệm, không phải code production copy-paste:**

- `trustedPdp.evaluateBase`, `isVerifiedPermit` và `authorization.recheckForExport` phải validate response, **fail closed** khi lỗi và áp dụng mọi điều kiện RBAC, ACL, ABAC, classification và obligations.
- `StepUpRequiredError` là lỗi ứng dụng giả định. API có thể dùng `403` với mã challenge riêng, hoặc phản hồi challenge theo giao thức authentication phù hợp; không có một HTTP status chung cho mọi step-up.
- Nếu risk đã tăng lên mức chặn, challenge cũ **không biến nó thành mức thấp**. `recheckForExport` phải đánh giá lại độ mới và thay đổi rủi ro theo policy.
- Một bước MFA có thể mất hàng chục giây: không giữ một DB transaction mở xuyên suốt challenge. Dùng binding, nonce, TTL, version và **re-evaluation** để tránh time-of-check/time-of-use.
- Job/worker là một điểm thực thi mới; không được dùng đặc quyền của worker để vượt phạm vi principal khởi tạo.

## 13. Risk assessment và consistency theo thời gian

Risk score là dữ liệu **dễ thay đổi**. Tại thời điểm người dùng bắt đầu request, tín hiệu có thể ít; đến khi kết thúc MFA hoặc bắt đầu export, có thể xuất hiện cảnh báo mới.

```text
t1: Risk score = 15, user có role exporter.
t2: Bắt đầu tạo export job.
t3: Session được đánh dấu compromised.
t4: Worker chạy job và xuất file.

Nếu worker tin Permit ở t1 mãi, dữ liệu có thể bị lộ.
```

Các nguyên tắc:

1. **Ghi timestamp và version** của assessment.
2. **Định nghĩa freshness** theo rủi ro và action; không mặc định score có giá trị mãi.
3. **Challenge được ràng buộc** với actor/tenant/action/resource và dùng một lần nếu phù hợp.
4. **Đánh giá lại** sau bước tương tác lâu hoặc trước side effect nhạy cảm.
5. **Kiểm data state/version** lúc ghi/xuất file; resource/ACL có thể thay đổi trong khi risk service xử lý.
6. **Không dùng kết quả đánh giá của tenant A** cho tenant B hoặc action khác.

### Cache risk score khác cache Permit

Một score có thể áp dụng cho **session** nhưng không đủ để quyết định trên mọi action; một quyết định `PERMIT` còn phụ thuộc vào **resource**. Vì vậy:

```text
Risk cache key (ví dụ):
  actor/session/tenant + signalVersion/modelVersion + context hợp lệ

Authorization decision cache key:
  actor/principal + tenant + action + resource + policyVersion
  + các attribute/context version ảnh hưởng quyết định
```

Đây là các chiều key minh họa. Nếu risk được tính riêng theo action hoặc lượng dữ liệu xuất, cache risk còn phải có action/scope. Nếu chỉ cache theo user ID, có thể nhầm một request đọc công khai với request export nhạy cảm.

## 14. Risk score khi PIP hoặc risk engine lỗi

Cần phân biệt:

| Tình huống | Ý nghĩa | Hành vi đề xuất cho action nhạy cảm |
| --- | --- | --- |
| Score thấp hợp lệ | Đã quan sát và đánh giá trong cửa sổ phù hợp | Tiếp tục policy kiểm quyền đầy đủ |
| Score cao hợp lệ | Có tín hiệu rủi ro đáng kể | Step-up/chặn tùy ngưỡng, không bỏ quyền cơ sở |
| Score không có | Không đủ dữ liệu | Không tự suy `score=0` |
| Score sai kiểu/ngoài khoảng | Payload không hợp lệ | Fail closed; báo lỗi tích hợp |
| Risk service timeout | Không thể đưa ra assessment | Fail closed với action yêu cầu risk check |
| Model version không được chấp nhận | Không thể tin kết quả theo policy hiện tại | Fail closed hoặc evaluator dự phòng đã kiểm chứng |
| Tín hiệu session compromised | Hard block | Chặn; không chờ việc các tín hiệu khác giảm score |
| Score cache quá hạn | Không bảo đảm tính mới | Refresh/deny theo chính sách |

Một số tổ chức có thể quyết định một endpoint **đã được xác định là public** hoặc ít rủi ro không cần gọi risk engine. Đây phải là **chính sách thiết kế trước**, không phải `riskService.catch(() => allowEverything)`. Nếu một action đã yêu cầu risk check thì không nên âm thầm bỏ kiểm soát khi service hỏng.

### Retry và circuit breaker

Risk engine có thể được gọi qua mạng. Để bảo vệ khả dụng:

- Đặt deadline nhỏ hơn request deadline.
- Retry có giới hạn với jitter nếu lỗi tạm thời và còn ngân sách.
- Circuit breaker khi lỗi liên tiếp để không quá tải hệ thống.
- Có nguồn risk evaluator dự phòng chỉ khi policy/feature/version và nguồn dữ liệu đủ tin cậy.
- Khi không thể đánh giá, trả lỗi khả dụng thích hợp và **không gây side effect**.

Circuit breaker mở **không đồng nghĩa cho tất cả request qua**. Một code `catch(() => ({score: 0}))` biến lỗi mạng thành đường cấp quyền trái nguyên tắc fail-safe.

## 15. Risk score cho multi-tenant và service principal

### Rủi ro theo tenant

Lan có thể là editor trong tenant A và viewer trong tenant B. Risk score không thay thế **tenant principal**. Một request:

```http
POST /api/tenants/tenant-B/projects/project-B2/export
Authorization: Bearer <token-of-Lan>
```

Nếu Lan không có `document:export` trong B, không được export dù score bằng 0 hay MFA thành công. Tín hiệu hành vi của tenant A cũng không nên được đưa vào score tenant B nếu không có căn cứ pháp lý, thiết kế riêng tư và chính sách cho phép.

Một số hành vi gian lận có thể được phát hiện ở cấp account xuyên tenant; việc dùng chúng phải tuân thủ ranh giới dữ liệu, mục đích sử dụng và tránh tiết lộ hoạt động của khách hàng khác.

### Service principal khác người dùng

Một worker dùng mTLS/workload token không có “thiết bị mới” theo nghĩa đăng nhập trình duyệt. Tín hiệu thích hợp có thể là:

- Service identity/trust domain đã được xác thực.
- Workload instance mới hoặc thay đổi môi trường triển khai.
- Khối lượng job hoặc tốc độ truy cập đột biến.
- Token audience/scope bất thường.
- Hành vi truy vấn dữ liệu ngoài tenant được giao.

Không gán `score=0` cho mọi workload chỉ vì không có cookie thiết bị. Risk policy cho service phải được thiết kế theo kiểu principal và hệ thống có thể yêu cầu authorization ở cả **API tạo job** và **worker thực thi**.

## 16. Score, classification và độ nhạy cảm tài nguyên

Risk score cùng một giá trị có thể dẫn tới yêu cầu khác nhau tùy resource:

| Resource | Action | Risk score minh họa | Policy phản ứng |
| --- | --- | ---: | --- |
| Hướng dẫn công khai | `public_doc:read` | 65 | Có thể vẫn phục vụ route public theo policy, kèm rate limiting |
| Tài liệu nội bộ | `document:read` | 45 | Step-up nếu actor đã có quyền đọc |
| Hồ sơ nhân sự | `employee_record:read` | 45 | Có thể chặn thay vì chỉ step-up |
| Báo cáo tài chính hàng loạt | `report:export` | 45 | Step-up/approval hoặc chặn tùy policy |
| Role đặc quyền | `role:assign_privileged` | 45 | Chặn với ngưỡng minh họa ở trên |

Các dòng này minh họa **mối quan hệ giữa hậu quả và mức rủi ro**, không quy định mức phân loại hay chính sách chuẩn cho mọi tổ chức.

### Không bỏ qua ABAC chỉ vì có scoring

Tài liệu có `resource.classification=RESTRICTED` vẫn cần kiểm clearance, owner, ACL, state và tenant. Risk score chỉ bổ sung một điều kiện. Không dùng `score=0` như cách cho phép đọc tài liệu restricted khi user thiếu clearance.

### Obligation và giới hạn truy cập

Tùy nghiệp vụ, kết quả risk có thể làm policy yêu cầu:

- MFA trước hành động.
- Giới hạn số hàng export hoặc chỉ cho dữ liệu đã được che trường nhạy cảm.
- Phê duyệt từ người khác đối với thao tác nhạy cảm.
- Ghi audit chi tiết hơn hoặc cảnh báo security.
- Đặt session timeout ngắn hơn.

Những biện pháp này phải có cơ chế **PEP thực thi và kiểm chứng**. “PDP khuyến nghị step-up” nhưng backend vẫn xuất file ngay là một lỗ hổng.

## 17. Phản hồi API và trải nghiệm người dùng

Không nên trả raw score, toàn bộ reason code hoặc nguồn threat intelligence cho client vì có thể làm lộ cách phát hiện, gây khả năng thử ngưỡng và lộ dữ liệu riêng tư.

Một phản hồi step-up minh họa:

```json
{
  "error": "ADDITIONAL_AUTHENTICATION_REQUIRED",
  "message": "Cần xác thực bổ sung để tiếp tục thao tác.",
  "challengeId": "ch-9d2",
  "requestId": "req-7e1"
}
```

Không đưa `riskScore=45`, `deviceId` nội bộ, IP reputation thô hoặc tên rule cụ thể vào response thông thường. Frontend chỉ hiển thị thông báo; server phải xác minh challenge và re-authorize.

| Trạng thái | Phản hồi API thường dùng | Lưu ý |
| --- | --- | --- |
| Không có credential cho route private | `401 Unauthorized` | Authentication thất bại/chưa có |
| Đã xác thực nhưng thiếu permission/tenant/object | `403 Forbidden` hoặc `404` | Có thể cần ẩn sự tồn tại resource |
| Cần step-up | Phản hồi challenge theo hợp đồng, thường là lỗi có mã riêng | Không có status HTTP duy nhất cho mọi cơ chế |
| Bị chặn theo risk policy | `403` hoặc xử lý an toàn khác | Không tiết lộ chi tiết phát hiện |
| Risk engine/PDP timeout | Lỗi `5xx` phù hợp | Fail closed và phân biệt lỗi hạ tầng với Deny |

Không được phát challenge cho một object ngoài quyền hoặc ngầm xác nhận sự tồn tại của tài nguyên bí mật.

## 18. Audit, observability và quản trị model

Một quyết định có risk score phải được kiểm toán đủ để **giải thích tại sao chính sách phản ứng khác với một request bình thường**, nhưng vẫn giảm thiểu dữ liệu.

Ví dụ event nội bộ:

```json
{
  "eventType": "contextual_authorization_evaluated",
  "requestId": "req-7e1",
  "actorId": "account-17",
  "tenantPrincipalId": "tp-A-17",
  "tenantId": "tenant-A",
  "action": "document:export",
  "resourceType": "project",
  "resourceScope": "project-A1",
  "basePolicyDecision": "PERMIT",
  "riskBand": "MEDIUM",
  "riskScore": 35,
  "riskModelVersion": "risk-demo-v1",
  "policyVersion": "export-policy-v8",
  "enforcementOutcome": "STEP_UP_REQUIRED",
  "protectedSideEffects": 0
}
```

Đây là định dạng **minh họa**, không phải tiêu chuẩn log. Dữ liệu score và reason vẫn có thể nhạy cảm; chỉ lưu những gì cần thiết, giới hạn quyền truy cập và retention, hạn chế liên kết dữ liệu xuyên tenant. Không log token/session secret, full fingerprint hoặc dữ liệu tài liệu không cần thiết.

### Metrics vận hành

| Chỉ số | Ý nghĩa |
| --- | --- |
| Risk score distribution theo action | Xem ngưỡng có phù hợp loại thao tác không |
| Step-up challenge rate | Mức độ ma sát với user và thay đổi sau policy rollout |
| Step-up success/failure | Phát hiện challenge lỗi hoặc bất thường |
| False positive/false negative được xác minh | Đánh giá chất lượng phát hiện, tránh chỉ nhìn tỷ lệ deny |
| Risk engine latency/timeout | Tác động lên khả dụng |
| Hard-block trigger rate | Thống kê dấu hiệu chặn nghiêm trọng |
| Risk policy/version rollout | Truy vết thay đổi ngưỡng và tác động |
| Enforcement result sau decision | Phát hiện “DENY nhưng vẫn có side effect” |

Tránh dùng ID user/địa chỉ IP làm metric label cardinality cao; dùng log/trace có quyền đọc cho điều tra chi tiết.

### Hiệu chỉnh ngưỡng và model

Trước khi thay ngưỡng, nên:

1. Định nghĩa **đơn vị hậu quả**: dữ liệu bị lộ, action quản trị sai, chi phí từ chối người dùng hợp lệ.
2. Đo precision/recall, false positive/false negative khi có dữ liệu nhãn đủ đáng tin.
3. Phân tích thay đổi hành vi theo action, tenant, loại thiết bị hoặc nhóm sử dụng để phát hiện sai lệch.
4. Kiểm thử trong chế độ shadow (tính score nhưng chưa quyết định quyền) khi phù hợp, tránh đưa dữ liệu thật vào môi trường không bảo vệ.
5. Review model/trọng số, phiên bản hóa và phát hành có kiểm soát.
6. Có rollback nhanh nếu step-up/deny tăng bất thường.

Không diễn giải điểm số thành xác suất nếu chưa có calibration thực nghiệm. Không dùng mỗi tỷ lệ “đã chặn nhiều request” để chứng minh hệ thống an toàn hơn.

## 19. Quyền riêng tư, công bằng và rủi ro từ mô hình

Scoring theo thiết bị, mạng, địa lý hoặc hành vi có thể tạo tác động không đồng đều:

- Người dùng mạng di động, VPN công ty, làm việc từ xa hoặc thường xuyên đi công tác có thể có điểm cao hơn mà không có hành vi xấu.
- Dữ liệu vị trí IP sai hoặc không ổn định không nên trở thành cơ sở duy nhất để khóa tài khoản.
- Fingerprinting quá mức có thể gây rủi ro quyền riêng tư, hạn chế khả năng tiếp cận và tăng chi phí hỗ trợ.
- Một model học từ log bị thiên lệch có thể tái tạo các quyết định sai trước đó.

Các biện pháp:

- **Data minimization:** chỉ thu tín hiệu cần thiết và có căn cứ cho mục đích bảo mật.
- **Provenance và retention:** biết dữ liệu đến từ đâu, giữ bao lâu và ai được xem.
- **Đánh giá sai lệch:** phân tích các nhóm tình huống hợp lệ dễ bị false positive; không tùy ý dự đoán đặc điểm nhạy cảm của user.
- **Giải pháp thay thế an toàn:** có quy trình xác minh bổ sung và hỗ trợ user bị chặn nhầm.
- **Human review** cho hành động hậu quả cao nếu cần, nhưng reviewer không được bypass policy một cách không kiểm soát.
- **Model governance:** version, owner, review, rollback và audit khi thay đổi feature/ngưỡng.

Chính sách bảo mật có thể yêu cầu mức kiểm soát mạnh, nhưng vẫn cần tránh biến các tín hiệu nhiễu thành kết luận chắc chắn về con người.

## 20. Ma trận kiểm thử risk score trong authorization

Chuẩn bị:

- Lan có `editor` trong tenant A và `viewer` trong tenant B; có quyền `document:export` **chỉ** tại project A1 sau khi được cấp grant riêng.
- Minh là viewer tại A, không có `document:export`.
- Project A1 có tài liệu nội bộ và một số trường nhạy cảm; project B2 thuộc tenant B.
- Risk engine giả lập trả `SCORED`, `BLOCK`, `UNKNOWN`, stale score, timeout và body sai.
- Service step-up giả lập challenge thành công/thất bại/replay; worker export có thể chạy sau khi quyền bị thu hồi.

| Ca kiểm thử | Input / tình huống | Kỳ vọng |
| --- | --- | --- |
| Quyền cơ sở hợp lệ, risk thấp | Lan export A1, score 10 | Có thể tiếp tục nếu policy/obligations đều thỏa |
| Role không đủ, risk thấp | Minh export A1, score 0 | DENY; không tạo export job |
| Tenant sai, risk thấp | Lan export B2, score 0 | DENY; không dùng quyền tenant A |
| Object ngoài scope | Lan export project A2, score 0 | DENY dù có grant A1 |
| Risk trung bình | Lan export A1, score 35 | Step-up; chưa có file/job |
| Step-up hợp lệ | Challenge đúng actor, tenant, action, scope; quyền còn hiệu lực | Re-evaluate rồi mới thực thi |
| Step-up không hoàn tất | User đóng màn hình MFA | Không tạo side effect |
| Step-up sai tenant | Challenge A1 dùng cho B2 | Từ chối |
| Step-up sai action | Challenge read dùng cho export | Từ chối |
| Step-up bị replay | Một nonce dùng hai lần | Lần sau không được dùng lại |
| Step-up hết hạn | Challenge quá TTL | Từ chối, tạo challenge mới nếu policy cho |
| Actor bị đổi | Challenge của Lan được Minh gửi | Từ chối |
| Resource đổi version | Project/ACL đổi sau challenge | Đánh giá lại hoặc conflict, không dùng Permit cũ |
| Role bị thu hồi | Lan mất quyền export trong lúc step-up | Re-evaluation trả Deny |
| Hard-block | Session bị xác nhận compromised | Chặn bất kể score thấp/MFA |
| Risk cao | Score 75 cho export | Deny theo ngưỡng minh họa |
| Score thiếu | Risk service trả `UNKNOWN` | Fail closed cho export |
| Score sai kiểu | `score="0"` dạng string | Validate reject, không Permit |
| Score ngoài phạm vi | `score=-1` hoặc `101` | Reject |
| Score cũ | `evaluatedAt` vượt TTL | Refresh/fail closed, không dùng Allow cũ |
| Score timestamp tương lai | Clock skew bất hợp lý | Reject theo policy |
| Model version cũ | Score từ version đã bị ngừng hỗ trợ | Reject/failover tin cậy |
| Risk engine timeout | Không có assessment trong deadline | 5xx phù hợp, không tạo job |
| PDP timeout | Không có quyền cơ sở đáng tin | Không đánh giá “low risk” thành Permit |
| Header score giả | Client gửi `X-Risk-Score: 0` | Bỏ qua nguồn không tin cậy |
| IP giả | Client thay `X-Forwarded-For` | Gateway/backend không tin header client |
| Tín hiệu nhiễu | User hợp lệ đổi mạng/thiết bị | Phản ứng theo policy, không coi mặc định bị tấn công |
| Feature tương quan | IP lạ + địa lý lạ cùng nguồn | Model được kiểm thử tránh nhân đôi sai |
| Cache khác action | Cache read score dùng cho export | Không sử dụng sai context |
| Cache khác tenant | Assessment của A tái dùng cho B | Không lẫn tenant |
| Service principal | Worker không có browser/device cookie | Đánh giá theo policy workload, không score 0 tùy tiện |
| Job chạy trễ | Job A1 được queue, sau đó principal bị revoke | Worker kiểm lại trước khi xuất artifact |
| List/metadata leak | User không có quyền resource nhưng có risk medium | Không trả challenge/metadata làm lộ object |
| Obligation thất bại | Policy yêu cầu audit/MFA, storage lỗi | Không phát dữ liệu trái policy |
| Concurrent requests | Nhiều challenge cùng actor/tenant nhưng action khác | Binding không nhầm request và nonce |
| Policy rollout | Ngưỡng mới làm tăng challenge | Metrics, audit và rollback hoạt động |
| Audit | Deny/StepUp/Permit/timeout | Ghi actor, tenant, action, version, outcome; không lộ secret |

### Property-based invariants

```text
Invariant 1:
  BaseAuthorization == DENY
  => risk score thấp hoặc step-up không thể tạo PERMIT.

Invariant 2:
  RiskAssessment == UNKNOWN/BLOCK
  => protected action không chạy nếu policy yêu cầu risk check.

Invariant 3:
  Challenge không khớp actor, tenant, action, resource hoặc TTL
  => không thực thi action.

Invariant 4:
  Authorization decision được lấy cho tenant A / project A1
  => không áp dụng cho tenant B / project B2.

Invariant 5:
  Permission/ACL bị thu hồi trước side effect quan trọng
  => re-evaluation hoặc enforcement ngăn hành động trái quyền.

Invariant 6:
  API trả DENY hoặc STEP_UP_REQUIRED
  => protectedSideEffects == 0 và protectedDataReleased == 0.
```

Không chỉ kiểm HTTP status. Test nên assert **database, export queue, object storage, signed URL, event, dữ liệu response và audit**. Nếu handler trả lỗi sau khi worker đã nhận job và xuất dữ liệu, kiểm soát rủi ro đã thất bại.

## 21. Những lỗi thiết kế phổ biến

**1. Dùng score làm giấy phép thay role/ACL.** Score thấp bị hiểu là user được thao tác mọi resource.

**2. Tin score từ client.** Header/body `riskScore=0` giúp bypass policy.

**3. Dùng ngưỡng duy nhất cho mọi action.** Đọc tài liệu công khai và thay role admin có hậu quả rất khác nhau.

**4. Không phân biệt score thiếu với score bằng 0.** Risk service timeout trở thành tự động Permit.

**5. Cộng các tín hiệu trùng nhau quá mức.** VPN, địa lý và IP lạ bị coi như ba bằng chứng độc lập.

**6. Dùng mạng hoặc vị trí như danh tính.** IP không chứng minh actor; geolocation có sai số.

**7. Cho step-up vượt quyền cơ sở.** Viewer hoàn thành MFA rồi được export dù không có grant.

**8. Challenge không gắn action/resource.** MFA cho đọc tài liệu bị tái sử dụng để gán admin.

**9. Không đánh giá lại sau challenge.** Membership/ACL đã bị thu hồi nhưng server vẫn dùng Permit cũ.

**10. Cache risk/Permit thiếu tenant, action hoặc version.** Một request rủi ro thấp che khuất request rủi ro cao.

**11. Bỏ qua service principal và worker.** API kiểm risk nhưng job nền xuất dữ liệu bằng superuser.

**12. Không thực thi obligation.** PDP yêu cầu step-up/audit nhưng backend vẫn gây side effect.

**13. Coi score là xác suất chắc chắn.** Không có calibration nhưng diễn giải “risk 85%”.

**14. Không đo false positive.** Thay ngưỡng khiến người dùng hợp lệ bị chặn hàng loạt mà không có cơ chế phát hiện.

**15. Ghi log quá nhiều dữ liệu.** Fingerprint, vị trí, token hoặc model details nhạy cảm xuất hiện trong audit không bảo vệ.

## 22. Bài tập tình huống

Đội phát triển có API `POST /tenants/:tenantId/reports/export`. Quy tắc đề xuất:

```text
if riskScore < 50:
    exportReport()
else:
    deny()
```

Yêu cầu phân tích:

1. Một viewer tenant A có score 5 có được export report A không? **Không**, nếu viewer chưa có permission `report:export`.
2. Một exporter A có score 15 nhưng gọi report B thì sao? **Không**, tenant/resource scope phải được kiểm tra trước.
3. Một exporter A có score 35 thì sao? Có thể **yêu cầu step-up** theo policy đã chọn; không tạo job trước khi hoàn thành.
4. Nếu risk service timeout, có được thay bằng score 0 không? **Không** đối với action bắt buộc kiểm tra risk; fail closed.
5. Nếu MFA thành công nhưng role vừa bị thu hồi? **Không**, phải đánh giá lại quyền.
6. Nếu risk score 90 vì tín hiệu session bị chiếm đoạt? **Không được mặc định rằng MFA giải quyết được**; cần xử lý hard block theo policy.

Một điều kiện khái quát an toàn hơn:

```text
PermitExport =
  ActorAuthenticated
  AND TenantPrincipalActive
  AND HasPermission("report:export")
  AND ResourceScopeAllowed
  AND ClassificationAndFieldPolicyAllowed
  AND RiskAssessmentValidAndFresh
  AND RiskPolicySatisfied
  AND RequiredObligationsSatisfied

Nếu cần step-up:
  không xuất dữ liệu cho tới khi challenge hợp lệ
  và tất cả điều kiện được kiểm tra lại.
```

## 23. Checklist áp dụng risk score

- Risk score có ý nghĩa rõ ràng (chiều tăng/giảm, range, timestamp, model version), không bị diễn giải thành xác suất thiếu chứng cứ không?
- Tín hiệu có **nguồn đáng tin, provenance, kiểu dữ liệu và freshness** được xác minh tại server không?
- Có phân biệt hard-block, risk score hợp lệ, assessment unknown và lỗi hạ tầng không?
- Ngưỡng có được định nghĩa theo **action/resource sensitivity** thay vì một ngưỡng toàn cục không?
- **Base authorization** vẫn kiểm principal, tenant, role, object, classification, ACL, state và permission chứ?
- Step-up có binding actor, tenant, action, scope, request intent, nonce, TTL và kiểm replay không?
- Quyền và bối cảnh có được **đánh giá lại sau step-up** hoặc trước side effect nhạy cảm không?
- Score/cache có key phù hợp, hạn dùng ngắn và chiến lược invalidation/revocation không?
- PDP/PIP/risk engine timeout có fail closed cho action yêu cầu risk check không?
- Có policy riêng cho service principal, webhook, job nền và export worker không?
- Response bên ngoài có hạn chế tiết lộ risk score, model reasons và object metadata không?
- Audit và metrics có tách DENY vì thiếu quyền, DENY vì rủi ro, STEP_UP, lỗi risk service và enforcement outcome không?
- Các thay đổi ngưỡng/feature có owner, review, kiểm thử, rollout, quan sát bias và rollback không?
- Đã kiểm thử false positive, client spoofing, cross-tenant, BOLA, cache stale, replay, TOCTOU và side effect chưa?

## Tổng kết

**Risk score** giúp authorization xét thêm **mức rủi ro của ngữ cảnh truy cập**, dựa trên các tín hiệu như trạng thái phiên, thiết bị, mạng và hành vi. Nhưng score thấp **không phải quyền**, và score cao **không phải bằng chứng tuyệt đối về gian lận**. Một thiết kế an toàn giữ **authentication, principal, RBAC, ABAC, quyền object/tenant và risk policy** thành các lớp kiểm soát rõ ràng: trước tiên phải có cơ sở cấp quyền, sau đó mới áp dụng ngưỡng rủi ro, step-up hoặc chặn; sau challenge phải đánh giá lại và thực thi tại server. Tín hiệu đáng tin, model có version, fail closed khi thiếu đánh giá bắt buộc, cache có kiểm soát, audit, đo sai lệch và kiểm thử side effect là điều kiện giúp **context-aware access** tăng bảo mật mà không vô tình mở rộng đặc quyền.
