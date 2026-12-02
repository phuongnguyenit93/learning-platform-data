# Theo dõi quyết định — Truy vết Authorization từ đánh giá đến thực thi

> **Chương:** Authorization lifecycle  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Trọng tâm:** Ghi nhận, liên kết, kiểm tra và giám sát **quyết định cấp quyền** trong toàn bộ vòng đời một yêu cầu: từ xác thực chủ thể, thu thập thuộc tính, đánh giá chính sách đến thực thi tại server và kiểm toán.

Giả sử một nhân viên cố gắng xuất báo cáo tài chính của tenant `t1`. API trả `403 Forbidden`. Đội hỗ trợ cần trả lời: người đó thực sự là ai, yêu cầu action gì, trên tài nguyên nào, chính sách phiên bản nào đã đánh giá, thuộc tính membership nào được dùng, lý do từ chối là gì, và đã có dữ liệu nào được trả ra hoặc xuất đi trước lúc từ chối hay chưa?

Ở một yêu cầu khác, PDP trả `ALLOW` nhưng bản ghi bị khóa ngay trước khi DB cập nhật. Nếu chỉ ghi log “ALLOW”, hệ thống có thể kết luận nhầm rằng cập nhật đã thành công. **Theo dõi quyết định (decision tracking)** giải quyết khoảng cách giữa **quyết định chính sách** và **kết quả thực thi thực tế**.

Đây không chỉ là ghi log `403`. Một hệ thống authorization tin cậy cần đủ dữ liệu để xác minh quyền đã được thực thi đúng **subject – action – resource – context**, bao gồm vai trò RBAC, thuộc tính ABAC, quyền trên đối tượng và ranh giới tenant. Đồng thời, chính dữ liệu kiểm toán đó cũng phải được bảo vệ khỏi truy cập trái phép và rò rỉ thông tin nhạy cảm.

Sau bài học, người học có thể:

- Mô tả những mốc theo dõi quan trọng từ **PEP – PDP – PIP – PAP** đến data layer.
- Phân biệt **decision**, **enforcement result**, **HTTP response** và **business outcome**.
- Thiết kế audit event có `requestId`, `evaluationId`, action, resource, tenant, policy version, reason code và kết quả thực thi.
- Kết hợp **structured logs, metrics và distributed traces** mà không biến log thành nguồn lộ dữ liệu.
- Xử lý cache, nhiều lần đánh giá, job bất đồng bộ, policy thay đổi và tình huống bị thu hồi quyền.
- Viết kiểm thử kiểm chứng **sự thật của quyết định** và **sự thật của thao tác đã xảy ra**.

## 1. Vì sao cần theo dõi quyết định phân quyền?

**Authorization lifecycle** không kết thúc ở lệnh gọi `can(user, action, resource)`. Một yêu cầu có thể đi qua các thành phần:

1. Gateway/API nhận request.
2. Middleware xác thực danh tính người gọi.
3. PEP xác định action và resource được yêu cầu.
4. PIP lấy membership, tài nguyên, quan hệ và ngữ cảnh đáng tin cậy.
5. PDP đánh giá policy theo những dữ kiện đó.
6. PEP thực thi `ALLOW`/`DENY` và nghĩa vụ bắt buộc.
7. Database, object storage hoặc hệ thống nghiệp vụ thực hiện hành động.
8. API phát response; hệ thống ghi audit và đo lường.

Nếu một bước bị bỏ qua, kết quả cuối có thể không khớp chính sách. Theo dõi quyết định giúp trả lời hai nhóm câu hỏi:

**Câu hỏi bảo mật:** Người dùng hoặc dịch vụ đã yêu cầu hành động gì, trên tài nguyên nào, ai cấp quyền và theo chính sách nào? Có trường hợp chéo tenant, leo thang quyền hoặc truy cập đối tượng không thuộc sở hữu không?

**Câu hỏi vận hành:** PDP/PIP có lỗi, chậm hay dùng dữ liệu cũ không? Một thay đổi policy có làm tỷ lệ DENY tăng bất thường không? Cache quyết định có kéo dài quyền sau khi thu hồi không? API có thực sự chặn thao tác khi PDP từ chối không?

### Ví dụ cần phân biệt

| Decision từ PDP | Enforcement tại PEP/data layer | Kết quả thực tế | Kết luận |
|---|---|---|---|
| `ALLOW` | Đã thực thi đúng | Cập nhật 1 bản ghi | Cấp quyền và thực hiện thành công |
| `DENY` | Bị chặn | Không có thay đổi | Từ chối và thực thi đúng |
| `ALLOW` | DB phát hiện bản ghi vừa bị khóa | Cập nhật 0 bản ghi | Quyết định từng hợp lệ, **không thực hiện** |
| `DENY` | Endpoint bỏ qua kết quả | Vẫn trả nội dung tài liệu | **Lỗ hổng nghiêm trọng**: enforcement bypass |
| Không đánh giá được | PEP chặn | Không có thay đổi | Fail-closed đúng thiết kế |
| `ALLOW` kèm nghĩa vụ che trường | PEP bỏ qua masking | Trả trường nhạy cảm nguyên gốc | **Vi phạm phạm vi cho phép**, dù effect là ALLOW |

**Điểm quan trọng:** Log một quyết định `ALLOW` không chứng minh người dùng đã đọc, sửa hay xóa thành công; log `DENY` cũng không tự chứng minh hệ thống đã ngăn được mọi tác động phụ.

## 2. Theo dõi vòng đời từ request đến outcome

~~~mermaid
flowchart TD
    A[Client gửi request] --> B[Gateway tạo requestId và traceId]
    B --> C[Authentication nhận diện subject]
    C --> D[PEP xác định action resource tenant]
    D --> E[PIP cung cấp attributes đáng tin]
    F[PAP quản lý policy version] --> G[PDP đánh giá policy]
    E --> G
    G --> H[Decision + evaluationId + reason]
    H --> I{Decision cuối cùng}
    I -- DENY hoặc lỗi --> J[PEP chặn và ghi outcome]
    I -- ALLOW --> K[PEP thực thi obligations và hành động]
    K --> L{Thao tác thành công?}
    L -- Có --> M[Outcome APPLIED hoặc DATA_RELEASED]
    L -- Không --> N[Outcome CONFLICT hoặc FAILED]
    J --> O[Audit events và telemetry]
    M --> O
    N --> O
~~~

Bốn thành phần authorization đảm nhận những trách nhiệm khác nhau:

| Thành phần | Vai trò | Dữ liệu hữu ích để truy vết |
|---|---|---|
| **PEP** | Policy Enforcement Point — quyết định có cho request tiếp tục | Endpoint, action, resource, hiệu ứng được nhận, enforcement outcome |
| **PDP** | Policy Decision Point — áp dụng chính sách | Evaluation ID, effect, reason code, policy version, độ trễ đánh giá |
| **PIP** | Policy Information Point — cung cấp dữ kiện | Nguồn thuộc tính, phiên bản/thời điểm đọc, lỗi dữ liệu nếu có |
| **PAP** | Policy Administration Point — quản lý chính sách | Policy ID/version, lịch sử thay đổi, phê duyệt và thời điểm triển khai |

Đây là **các trách nhiệm logic**, không nhất thiết tương ứng với bốn microservice. Một ứng dụng nhỏ có thể thực thi tất cả trong backend; việc tách luồng sự kiện vẫn có ích để không trộn “ai được phép” với “hành động đã xảy ra”.

### Đừng nhầm các mốc trong lifecycle

- **Request received:** một hành động được yêu cầu, chưa xác nhận đã được phép.
- **Identity authenticated:** người gọi được xác thực, chưa xác định quyền trên resource.
- **Policy evaluated:** PDP có kết quả cho bộ thuộc tính cụ thể.
- **Decision enforced:** PEP đã chặn hoặc cho tiếp theo quyết định cuối cùng.
- **Business action completed:** dữ liệu hoặc workflow đã thực sự thay đổi/trả ra.
- **Audit committed:** bằng chứng kiểm toán đã được lưu hoặc truyền theo mức bảo đảm thiết kế.

Một số luồng có thể không đi qua đủ các mốc, ví dụ chưa xác thực sẽ bị chặn trước PDP. Điều này vẫn cần được biểu diễn rõ, không tạo ra bản ghi giả rằng PDP đã trả `DENY`.

## 3. Đơn vị theo dõi: request, evaluation và operation

Một HTTP request có thể phát sinh nhiều lần đánh giá:

~~~text
Request req-1001: export 3 tài liệu
  evaluation eval-1: document.export doc-42 -> ALLOW
  evaluation eval-2: document.export doc-43 -> DENY
  evaluation eval-3: document.export doc-44 -> ALLOW
  operation op-701: export request -> BLOCKED_ALL
~~~

Vì vậy cần phân biệt:

| Định danh | Dùng để liên kết | Ghi chú |
|---|---|---|
| `requestId` | Một yêu cầu API tại ranh giới hệ thống | Tạo hoặc kiểm chứng ở gateway/server, không tin chuỗi tùy ý từ client |
| `traceId` | Các span qua nhiều service | Hữu ích khi yêu cầu qua gateway, PDP, DB, worker |
| `evaluationId` | **Một lần** PDP đánh giá authorization | Một request có thể có nhiều evaluation |
| `operationId` | Một thao tác nghiệp vụ hoặc công việc thực thi | Có thể tồn tại qua nhiều request hoặc lần retry |
| `jobId` | Công việc bất đồng bộ | Liên kết thời điểm đặt job với thời điểm thực thi |
| `policyVersion` | Phiên bản chính sách đã được dùng | Cần đủ cụ thể để truy ngược bản quy tắc |

Nếu chỉ dùng `requestId` cho mọi sự kiện, khó phân biệt quyết định trên từng tài liệu của batch. Nếu chỉ dùng `evaluationId`, khó ghép quyết định với kết quả cập nhật hoặc response.

**Yêu cầu quan trọng về nguồn ID:** `requestId`/`traceId` từ header bên ngoài có thể do client tự khai. Gateway nên tạo hoặc chuẩn hóa định danh, giới hạn độ dài/định dạng và sử dụng quy tắc tin cậy khi nhận trace context. Không cho phép ID từ client gây giả mạo, chen ký tự điều khiển vào log hoặc chi phối quyền.

## 4. Event schema tối thiểu cho quyết định

Một bản ghi có cấu trúc nên giúp trả lời: *ai yêu cầu gì, với đối tượng nào, trong tenant nào, chính sách nào, quyết định ra sao, vì sao và bước thực thi tiếp theo thế nào?*

Ví dụ JSON:

~~~json
{
  "eventType": "authorization.decision",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T10:15:00Z",
  "requestId": "req-1001",
  "traceId": "2ea80d61a0fd4e7aa601fa5a242b18ca",
  "evaluationId": "eval-2001",
  "actor": {
    "type": "user",
    "id": "u17"
  },
  "tenantId": "t1",
  "action": "document.update",
  "resource": {
    "type": "document",
    "id": "doc-42"
  },
  "effect": "DENY",
  "reasonCode": "DOCUMENT_LOCKED",
  "policyId": "documents.write",
  "policyVersion": "v7",
  "attributeState": "COMPLETE",
  "evaluationDurationMs": 12
}
~~~

Các trường trên là **ví dụ hợp đồng**, không phải bắt buộc cho mọi hệ thống. Với sản phẩm lưu dữ liệu nhạy cảm, có thể cần pseudonym hóa `actor.id` hoặc `resource.id` trong hệ quan sát, dùng định danh nội bộ hoặc mã hóa phù hợp.

### Mục đích của các trường

| Trường | Ý nghĩa | Lưu ý |
|---|---|---|
| `eventType` | Phân biệt decision với enforcement/audit thay đổi quyền | Không gộp mọi sự kiện thành “security log” |
| `schemaVersion` | Phiên bản cấu trúc log | Hỗ trợ pipeline đọc nhiều bản event |
| `occurredAt` | Thời điểm đánh giá theo đồng hồ server | Không dùng thời điểm tự khai từ client |
| `actor` | Chủ thể được xác thực (user/service) | Không lưu token hoặc bí mật |
| `tenantId` | Phạm vi tổ chức được kiểm tra | Bảo đảm đối chiếu resource thực |
| `action` | Tên hành động nghiệp vụ cụ thể | Không dùng HTTP method thay action |
| `resource.type/id` | Đối tượng đang được xét | Không tự coi ID là bằng chứng quyền |
| `effect` | `ALLOW`, `DENY` hoặc trạng thái đánh giá | Phải xác định đây là quyết định cuối cùng hay kết quả trung gian |
| `reasonCode` | Lý do có thể dùng cho phân tích máy | Giới hạn chi tiết hiển thị cho client |
| `policyId/version` | Policy được đánh giá | Hữu ích khi so sánh trước/sau triển khai |
| `attributeState` | Đã đủ thuộc tính, thiếu hoặc lỗi | Giúp phát hiện lỗi PIP |
| `evaluationDurationMs` | Độ trễ đánh giá | Theo dõi tình trạng quá tải PDP/PIP |

Một reason code nên **ổn định và có ý nghĩa**, ví dụ `TENANT_MISMATCH`, `OWNER_NOT_MATCHED`, `ROLE_NOT_GRANTED`, `RESOURCE_LOCKED`, `POLICY_UNAVAILABLE`. Không dùng toàn bộ thông điệp lỗi database hoặc nội dung dữ liệu làm reason code.

## 5. Tách quyết định PDP khỏi kết quả PEP và HTTP

Một sự kiện **authorization.decision** chỉ nói về kết quả policy. Để chứng minh hệ thống đã thực thi, cần liên kết với **authorization.enforcement** hoặc sự kiện nghiệp vụ tương ứng.

Ví dụ khi tài liệu bị khóa sau khi PDP cấp quyền:

~~~json
{
  "eventType": "authorization.enforcement",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T10:15:01Z",
  "requestId": "req-1002",
  "evaluationId": "eval-2002",
  "operationId": "op-830",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "doc-42",
  "decisionEffect": "ALLOW",
  "enforcementResult": "CONFLICT",
  "affectedRows": 0,
  "responseStatus": 409
}
~~~

Một số kết quả enforcement hữu ích:

| Giá trị | Ý nghĩa |
|---|---|
| `BLOCKED` | PEP từ chối thao tác theo policy hoặc lỗi đánh giá |
| `APPLIED` | Thay đổi được thực hiện thành công theo hợp đồng |
| `DATA_RELEASED` | Dữ liệu được trả/tải ra theo phạm vi cho phép |
| `CONFLICT` | Điều kiện đã thay đổi, ví dụ không còn được cập nhật |
| `FAILED` | Thao tác thất bại do lỗi hạ tầng/nghiệp vụ, không mặc định là vấn đề quyền |
| `CANCELLED` | Job hoặc operation bị hủy |
| `UNKNOWN` | Chưa xác nhận được outcome; cần xử lý/đối soát |

**HTTP status không thay thế enforcement result**. Ví dụ `200` có thể là response thành công của một API trả kết quả batch mà một số mục bị từ chối; `204` có thể có nghĩa không có body; `404` đôi khi được dùng để che sự tồn tại của đối tượng ngoài phạm vi.

Bản ghi audit phải mô tả **đúng sự kiện đã diễn ra**. Nếu PEP bỏ qua `DENY` mà vẫn ghi dữ liệu, cần nhận diện bất thường đó thay vì kết luận rằng vì đã có log `DENY` nên truy cập đã được chặn.

## 6. Theo dõi đúng subject, action, resource và tenant

Một quyết định `ALLOW` cho user `u17` đọc `doc-42` không thể áp dụng cho:

- User `u18` trên chính tài liệu đó.
- Action `document.delete` trên `doc-42`.
- Tài liệu `doc-43` cùng loại nhưng khác owner.
- Tài liệu cùng ID trong tenant khác.
- Cùng tài liệu sau khi quyền/membership hoặc trạng thái khóa thay đổi.

Khi audit một quyết định, cần giữ **đủ chiều**:

~~~text
(actor, action, resourceType, resourceId, tenantId,
 relevantContext, policyVersion) -> decision
~~~

Không dùng log dạng `user=u17, role=editor, allowed=true` để suy rằng u17 có quyền trên mọi tài liệu. Nó thiếu action, resource, tenant và context.

### Ví dụ đa tenant

~~~text
u17:
  editor tại t1
  viewer tại t2

doc-42:
  tenant=t1, owner=u17, locked=false

doc-43:
  tenant=t2, owner=u20, locked=false
~~~

| Lần đánh giá | Decision | Trace nên phản ánh |
|---|---|---|
| `u17` cập nhật `doc-42` tại t1 | `ALLOW` nếu policy cho editor sửa tài liệu mình | Role `editor@t1` và owner đúng |
| `u17` cập nhật `doc-43` tại t2 | `DENY` | Role `viewer@t2` không có update |
| `u17` cố cập nhật `doc-43` qua route t1 | `DENY` | Resource tenant không khớp requested tenant |
| `u17` cập nhật `doc-42` sau khi bị khóa | `DENY` | Trạng thái resource hiện hành đã thay đổi |

Audit cho trường hợp ngoài tenant phải tránh tiết lộ cho người gọi rằng tài liệu ở tenant khác tồn tại. Kênh log nội bộ vẫn có thể lưu mã lý do đủ cho điều tra, với quyền truy cập phù hợp.

## 7. Theo dõi provenance và độ mới của thuộc tính PIP

PDP thường cần dữ kiện từ **PIP (Policy Information Point)**: role, membership, owner, trạng thái khóa, quan hệ chia sẻ và môi trường. Khi phân tích một kết quả bất ngờ, cần biết những thuộc tính ấy đến từ nguồn nào và có thể đã lỗi thời hay không.

Ví dụ metadata ở mức an toàn:

~~~json
{
  "evaluationId": "eval-2003",
  "attributeSources": [
    { "source": "membership-db", "status": "OK", "version": "m-91" },
    { "source": "document-db", "status": "OK", "version": "doc-42:v12" }
  ],
  "attributeState": "COMPLETE",
  "policyVersion": "documents.v7",
  "effect": "ALLOW"
}
~~~

Không nhất thiết log toàn bộ giá trị thuộc tính. Với log debug, có thể ghi nhóm điều kiện và reason code thay vì giá trị nhạy cảm như mức lương, trạng thái sức khỏe hoặc nội dung hợp đồng.

**Những điểm cần truy vết:**

- **Nguồn thẩm quyền:** membership từ đâu, owner do DB nào quản lý?
- **Scope:** role thuộc tenant nào; ACL trỏ đúng resource nào?
- **Version/timestamp:** có phải dữ liệu cũ trong cache/replica không?
- **Schema:** giá trị `active`, `locked`, `role` có hợp lệ không?
- **Thiếu dữ liệu:** PDP có xử lý `NOT_APPLICABLE`/`INDETERMINATE` thành DENY an toàn không?

Nếu hai nguồn cho thông tin mâu thuẫn, hệ thống cần xác định nguồn có thẩm quyền hoặc trả lỗi an toàn, **không chọn thuộc tính chỉ vì nó cấp quyền**.

## 8. Theo dõi policy lifecycle: phiên bản, rollout và thay đổi quyền

Một quyết định không thể giải thích đầy đủ nếu không biết **policy nào** đã chạy. PAP cần quản lý thay đổi chính sách; việc theo dõi quyết định nên có cách liên kết với lịch sử đó.

Ví dụ:

~~~text
09:00  Policy documents.v6 đang có hiệu lực.
09:15  Quản trị viên phê duyệt documents.v7.
09:20  Tenant t1 nhận policy v7.
09:22  Request req-1010 -> evaluated with v7 -> DENY.
09:25  Một node cũ còn v6 -> request req-1011 -> ALLOW.
~~~

Nếu hai request giống nhau nhưng policy version khác nhau, nguyên nhân chênh lệch có thể là **rollout chưa đồng bộ**, không nhất thiết lỗi role của người dùng.

Nên theo dõi:

- Policy ID, version/hash và thời điểm triển khai.
- Nhóm tenant/service/node áp dụng policy version nào.
- Ai phê duyệt thay đổi (trong kênh quản trị được bảo vệ).
- Những action hoặc điều kiện nào đã được mở rộng/thu hẹp.
- Tỷ lệ ALLOW/DENY hoặc lỗi trước và sau rollout.
- Cơ chế rollback và kết quả hồi quy.

Đối với action mới, **không có policy cấp quyền phải dẫn đến DENY**, tránh dùng quy tắc “action không biết thì ALLOW” trong lúc hai phiên bản đang chạy song song.

### Vì sao không chỉ ghi tên policy?

Tên `documents.write` có thể giữ nguyên qua nhiều lần thay đổi. Vì vậy phiên bản hoặc dấu nhận diện nội dung đã được duyệt giúp tái dựng điều kiện đã dùng. Nếu hệ thống dùng policy service động, cần xác định policy snapshot/version thực sự được PDP áp dụng tại thời điểm đánh giá.

## 9. Thiết kế audit event và phát sinh tại PEP bằng TypeScript

Ví dụ TypeScript dưới đây thể hiện hai sự kiện riêng: **decision** và **enforcement**. Các repository/PDP/audit sink chỉ là interface minh họa; production phải xử lý độ bền, retry và tính nhất quán theo yêu cầu nghiệp vụ.

~~~ts
type Effect = "ALLOW" | "DENY";
type Enforcement = "BLOCKED" | "APPLIED" | "CONFLICT" | "FAILED";

type Decision = {
  effect: Effect;
  reasonCode: string;
  policyId: string;
  policyVersion: string;
  evaluationId: string;
};

type AuthzIdentity = {
  actorId: string;
  actorType: "user" | "service";
  tenantId: string;
  action: string;
  resourceType: string;
  resourceId: string;
  requestId: string;
  traceId: string;
};

type DecisionEvent = {
  eventType: "authorization.decision";
  schemaVersion: 1;
  occurredAt: string;
  identity: AuthzIdentity;
  evaluationId: string;
  effect: Effect;
  reasonCode: string;
  policyId: string;
  policyVersion: string;
};

type EnforcementEvent = {
  eventType: "authorization.enforcement";
  schemaVersion: 1;
  occurredAt: string;
  identity: AuthzIdentity;
  evaluationId: string;
  decisionEffect: Effect;
  enforcementResult: Enforcement;
  affectedRows?: number;
};

interface AuditSink {
  write(event: DecisionEvent | EnforcementEvent): Promise<void>;
}

function makeDecisionEvent(
  identity: AuthzIdentity,
  decision: Decision
): DecisionEvent {
  return {
    eventType: "authorization.decision",
    schemaVersion: 1,
    occurredAt: new Date().toISOString(),
    identity,
    evaluationId: decision.evaluationId,
    effect: decision.effect,
    reasonCode: decision.reasonCode,
    policyId: decision.policyId,
    policyVersion: decision.policyVersion
  };
}

function makeEnforcementEvent(
  identity: AuthzIdentity,
  decision: Decision,
  enforcementResult: Enforcement,
  affectedRows?: number
): EnforcementEvent {
  return {
    eventType: "authorization.enforcement",
    schemaVersion: 1,
    occurredAt: new Date().toISOString(),
    identity,
    evaluationId: decision.evaluationId,
    decisionEffect: decision.effect,
    enforcementResult,
    affectedRows
  };
}
~~~

Đặc điểm quan trọng:

1. `identity.actorId` và `tenantId` phải được ràng buộc với danh tính/tenant đã được server kiểm chứng, không lấy thẳng từ header tùy ý.
2. `action` phải tương ứng với thao tác nghiệp vụ đang được bảo vệ.
3. `evaluationId` liên kết **một quyết định** với cách PEP đã sử dụng nó.
4. `reasonCode` có cấu trúc, tránh sao chép thông báo exception chứa bí mật.
5. `occurredAt` do server tạo; timestamp không thay thế thứ tự sự kiện khi có retry hoặc clock skew.
6. Event ghi **kết quả thực**; không đặt `APPLIED` trước khi DB xác nhận thành công.

### Tích hợp vào endpoint có ghi dữ liệu

~~~ts
async function updateDocumentTitle(
  request: Request,
  audit: AuditSink
) {
  const actor = request.authenticatedUser;
  if (!actor) return response(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  if (!tenantId || !documentId) return response(400);

  const membership = await memberships.findActive(actor.id, tenantId);
  const resource = await documents.findByIdAndTenant(documentId, tenantId);
  if (!membership || !resource) return response(404);

  const identity: AuthzIdentity = {
    actorId: actor.id,
    actorType: "user",
    tenantId,
    action: "document.updateTitle",
    resourceType: "document",
    resourceId: documentId,
    requestId: request.serverRequestId,
    traceId: request.serverTraceId
  };

  const decision = await pdp.decide({
    subject: actor,
    membership,
    action: identity.action,
    resource
  });

  // Chính sách ghi audit được thực thi bởi lớp phù hợp.
  await audit.write(makeDecisionEvent(identity, decision));

  if (decision.effect !== "ALLOW") {
    await audit.write(
      makeEnforcementEvent(identity, decision, "BLOCKED")
    );
    return response(403);
  }

  const title = validateTitle(request.body.title);

  // Repository bảo vệ lại owner/tenant/role/trạng thái khi ghi.
  const result = await documents.updateTitleWithGuard({
    actorId: actor.id,
    tenantId,
    documentId,
    title
  });

  const outcome = result.updated ? "APPLIED" : "CONFLICT";
  await audit.write(
    makeEnforcementEvent(
      identity, decision, outcome,
      result.updated ? 1 : 0
    )
  );

  return result.updated ? response(204) : response(409);
}
~~~

**Lưu ý về độ bền:** Đây là mã minh họa luồng logic, chưa định nghĩa cách xử lý khi audit sink lỗi, transaction thất bại hoặc process sập giữa lúc cập nhật và ghi event. Production phải quyết định **audit nào bắt buộc**, cách buffer/outbox/retry, transaction boundary và phản hồi thất bại; không được báo `APPLIED` nếu cập nhật chưa thành công. Việc `await audit.write` cũng không tự bảo đảm có audit bền vững.

Không dùng log ghi bất đồng bộ kiểu *fire-and-forget* cho các sự kiện được yêu cầu phải lưu bền vững trước khi thực hiện thao tác nhạy cảm.

## 10. Gắn kết quyết định với thao tác DB và chống TOCTOU

Tình huống **time-of-check to time-of-use (TOCTOU)**:

~~~text
10:00:00.001  PDP: u17 có quyền sửa doc-42 -> ALLOW
10:00:00.050  Quy trình duyệt khóa doc-42
10:00:00.100  API cố ghi doc-42
10:00:00.101  DB: affectedRows = 0
~~~

Nếu audit chỉ ghi `ALLOW`, người điều tra không biết rằng DB đã **chặn thao tác**. Dữ liệu theo dõi nên chứa outcome `CONFLICT` hoặc `BLOCKED_AT_WRITE` theo hợp đồng.

Một lệnh PostgreSQL có điều kiện bảo vệ cập nhật:

~~~sql
-- $1: title đã validate
-- $2: documentId từ route đã parse
-- $3: tenantId đã xác minh
-- $4: actorId từ phiên xác thực
UPDATE documents AS d
SET title = $1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.locked = FALSE
  AND d.owner_id = $4
  AND EXISTS (
    SELECT 1
    FROM memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $4
      AND m.role IN ('editor', 'admin')
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
RETURNING d.id;
~~~

Đây chỉ là một ví dụ chính sách. Nếu quyền `admin` được phép sửa tài liệu không sở hữu, cần điều chỉnh điều kiện `ownerId` để phù hợp chính sách; không được giữ câu SQL mâu thuẫn với PDP. Với nghiệp vụ yêu cầu thu hồi quyền có hiệu lực tức thì trong giao dịch đồng thời, thiết kế thêm transaction isolation, locking hoặc đồng bộ phù hợp.

**Đối soát:** với thao tác ghi, event `APPLIED` phải khớp kết quả DB/transaction. Với thao tác đọc, `DATA_RELEASED` chỉ nên ghi sau khi PEP đã tạo và phát response theo cơ chế xác nhận hợp lý; hệ thống cần làm rõ “đã gửi” khác “client đã nhận/đọc”.

## 11. Audit bền vững, transaction và lỗi của hệ thống log

Không phải mọi sự kiện đều cần độ bền giống nhau:

- **Operational logs:** phục vụ debug, có thể sampling và retention ngắn.
- **Security audit:** phục vụ truy vết truy cập nhạy cảm, thay quyền, export, phê duyệt; có thể cần độ bền cao, tính toàn vẹn và retention theo quy định.
- **Business event:** chứng minh trạng thái nghiệp vụ đã thay đổi; có thể được ghi cùng giao dịch dữ liệu hoặc theo event sourcing/outbox.
- **Metrics:** đo lường tổng quan, không thay bằng chứng từng request.

### Khi audit sink không sẵn sàng

Nếu tổ chức quy định rằng **không có audit thì không được thực hiện thao tác nhạy cảm**, PEP cần chặn thao tác hoặc dùng cơ chế ghi bền vững cục bộ trước khi tiếp tục. Nếu audit mang tính vận hành, có thể buffer, retry hoặc gửi lại sau; nhưng phải xác định rõ rủi ro và trạng thái mất sự kiện.

Mọi giải pháp đều cần phân biệt:

1. **Decision đã đánh giá**.
2. **Audit về decision đã lưu bền vững chưa**.
3. **Thao tác nghiệp vụ đã commit chưa**.
4. **Audit về outcome đã lưu hoặc đối soát được chưa**.

### Transactional outbox cho thao tác có thay đổi dữ liệu

Nếu DB nghiệp vụ và bảng outbox nằm trong **cùng cơ sở dữ liệu/giao dịch**, có thể ghi trạng thái mới và một outbox event chung transaction; worker chuyển outbox sang hệ audit/queue bằng retry.

~~~sql
BEGIN;

-- Thao tác cập nhật có điều kiện nghiệp vụ/phân quyền.
UPDATE documents
SET title = $1
WHERE id = $2
  AND tenant_id = $3
  AND locked = FALSE
RETURNING id;

-- Chỉ ghi sự kiện APPLIED nếu câu UPDATE thực sự cập nhật 1 hàng
-- và policy/membership được bảo vệ bằng cơ chế phù hợp.
-- INSERT INTO audit_outbox (...) VALUES (...);

COMMIT;
~~~

Đây là **mẫu logic**, không phải câu SQL hoàn chỉnh đã kiểm soát mọi quyền: phần comment nhắc rằng phải kiểm tra kết quả cập nhật và bảo vệ membership/owner/policy ngay trong giao dịch hoặc cơ chế phù hợp. Outbox làm giảm khoảng trống giữa DB commit và event được gửi, nhưng cần xử lý **at-least-once delivery, duplicate event, idempotency và thứ tự sự kiện**.

Đừng xem “có event trong queue” là bằng chứng client đã nhận response. Hệ thống cần dùng tên outcome chính xác.

## 12. Theo dõi yêu cầu bất đồng bộ, batch và các lần retry

Một hành động như `report.export` có thể trải qua nhiều giờ hoặc nhiều worker:

~~~text
Request req-2000:
  actor u17 xin export report-8
  evaluation eval-request -> ALLOW tạo export job
  job job-77 được đặt lịch

Sau đó:
  membership của u17 bị thu hồi

Worker:
  evaluation eval-execute -> DENY theo policy hiện hành
  job job-77 -> BLOCKED
~~~

**Quyền đặt job** và **quyền thực thi job** là hai kiểm tra có thể khác nhau. Theo dõi cần lưu actor gốc, tenant, scope dữ liệu, policy áp dụng, thời điểm đánh giá và cơ chế tái kiểm tra. Không lấy `ALLOW` tại lúc xếp hàng làm quyền vĩnh viễn.

### Batch trên nhiều đối tượng

Nếu user export ba tài liệu, cần xác định chính sách:

- **All-or-nothing:** từ chối toàn bộ nếu có một đối tượng không được phép.
- **Filtered result:** chỉ xuất đối tượng được phép, không lộ metadata của những đối tượng bị chặn.

Trong cả hai trường hợp, audit nên phản ánh **quyết định trên từng resource** hoặc một bằng chứng tương đương đủ để giải thích cách tập kết quả được hình thành; không chỉ ghi “export=ALLOW” mà bỏ qua danh sách đối tượng.

### Retry và idempotency

Khi client/worker retry, một operation có thể có nhiều evaluation:

~~~text
operation op-77
  attempt 1 -> eval-1 -> ALLOW -> FAILED_TIMEOUT
  attempt 2 -> eval-2 -> ALLOW -> APPLIED
~~~

Nếu không liên kết attempt với operation, người quan sát dễ tưởng có hai lần thực hiện thành công. Nên có `attemptId` hoặc số lần thử, `operationId` ổn định, `evaluationId` khác nhau cho từng lần policy đánh giá, và cơ chế idempotency để tránh thực thi lại tác động không mong muốn.

**Không ghi bừa một event APPLIED cho mọi retry.** Sự kiện thực thi phải dựa trên kết quả đã xác minh.

## 13. Structured logs, metrics và traces bổ sung cho nhau

| Dạng quan sát | Trả lời tốt câu hỏi | Giới hạn |
|---|---|---|
| **Structured audit event** | Ai đã yêu cầu, quyết định gì, outcome nào, policy version nào? | Có chi phí lưu trữ và yêu cầu kiểm soát dữ liệu |
| **Metrics** | Tỷ lệ DENY/ALLOW, lỗi PDP/PIP, độ trễ, xu hướng theo tenant/action | Không chứng minh chi tiết từng request |
| **Distributed traces** | Request mất thời gian ở gateway, PIP, PDP hay DB? | Có thể sampling, không bảo đảm lưu đủ mọi yêu cầu |
| **Business records** | Bản ghi đã thay đổi trạng thái ra sao? | Không luôn giải thích vì sao PDP cấp quyền |

Một số metric phù hợp:

~~~text
authorization_decisions_total{effect,action,service}
authorization_evaluation_duration_ms{action,service}
authorization_pip_errors_total{source,service}
authorization_enforcement_mismatch_total{action,service}
authorization_policy_version_info{service,version}
~~~

**Giữ nhãn metric có số lượng giá trị thấp.** Không đặt `userId`, `resourceId`, `requestId` hay chuỗi lỗi tùy ý thành label của hệ metric, vì sẽ tăng cardinality và có nguy cơ lộ dữ liệu. Nếu cần phân tích theo tenant, cân nhắc giới hạn/phân nhóm theo chính sách riêng.

Trace có thể có span:

~~~text
http.request
  authn.validate
  authz.attributes.load
  authz.policy.evaluate
  authz.enforce
  db.update
  audit.emit
~~~

Không thêm access token, nội dung tài liệu, thông tin bí mật hoặc toàn bộ claims nhạy cảm vào span attributes. Trace thường bị sampling và không nên được dùng như nguồn audit duy nhất nếu hệ thống yêu cầu bằng chứng đầy đủ.

## 14. Cảnh báo và phát hiện dấu hiệu phân quyền bất thường

Theo dõi quyết định cho phép phát hiện nhiều nhóm rủi ro:

| Tín hiệu | Nguy cơ gợi ý | Bước phân tích |
|---|---|---|
| Tỷ lệ `DENY` tăng mạnh sau rollout | Policy mới sai hoặc người dùng thử vượt quyền | So sánh `policyVersion`, action, endpoint và bối cảnh |
| Nhiều `TENANT_MISMATCH` liên tục | Thử truy cập chéo tenant / lỗi client | Kiểm tra actor và resource, rate limit khi cần |
| Nhiều ID bị từ chối trong thời gian ngắn | Dò ID/BOLA/IDOR | Kiểm tra mẫu thay ID, API list/search |
| `ALLOW` ở action mới trước khi policy được cấp | Role/wildcard hoặc PEP bỏ qua chính sách | Kiểm tra quyền thực tế và registry |
| `DENY` nhưng vẫn có thay đổi dữ liệu | Enforcement bypass | Xử lý như sự cố ưu tiên cao |
| `ALLOW` nhưng nghĩa vụ masking bị bỏ qua | Lộ dữ liệu theo trường | Kiểm tra response projection và PEP |
| PIP timeout tăng | Quyết định fail-closed gây gián đoạn | Khắc phục nguồn thuộc tính, tuyệt đối không fail-open |
| Cache tiếp tục ALLOW sau thu hồi | Quyền cũ còn hiệu lực ngoài thiết kế | Kiểm tra TTL/invalidation và nguồn membership |

Ngưỡng cảnh báo phải được thiết lập theo **baseline của từng hệ thống**, không lấy một con số chung làm đúng cho mọi môi trường. Tỷ lệ `DENY` cao có thể là bình thường khi endpoint bị quét bởi bot hoặc người dùng chưa xác thực; cần phân loại và đối chiếu action, service, thời điểm và bối cảnh.

Theo dõi là **công cụ phát hiện**, không thay thế phòng ngừa. Để tránh leo thang quyền, PEP vẫn phải chặn ngay tại server, có deny by default và kiểm soát đúng resource/tenant.

## 15. Giữ audit an toàn: dữ liệu nhạy cảm, retention và tính toàn vẹn

Audit log có thể chứa dấu vết về người dùng, tenant, tài liệu nhạy cảm và chính sách bảo mật. Nếu log bị đọc trái phép, chính chức năng theo dõi sẽ tạo kênh rò rỉ.

### Giảm dữ liệu thu thập

Chỉ lưu những gì phục vụ điều tra và mục đích đã xác định:

- **Nên lưu có kiểm soát:** actor ID hoặc mã giả danh, action, resource ID/scope, decision, reasonCode, policyVersion, request/evaluation ID và outcome.
- **Tránh lưu:** access/refresh token, cookie, mật khẩu, toàn bộ request body, nội dung tài liệu, dữ liệu cá nhân không cần thiết, SQL parameter chứa giá trị nhạy cảm.
- **Nếu cần lưu thuộc tính làm căn cứ:** cân nhắc chỉ ghi tên điều kiện hoặc version/hash được thiết kế, thay vì mọi giá trị thuộc tính.
- **Tách mức nhạy cảm:** log vận hành có thể chỉ chứa mã sự kiện và correlation ID, audit chi tiết nằm ở kho được kiểm soát chặt.

### Kiểm soát truy cập và thời gian lưu

Quyền **đọc audit** cần có chính sách riêng; một admin của tenant A không mặc nhiên được xem audit của tenant B. Cân nhắc role người điều tra, phân tách nhiệm vụ, truy cập có phê duyệt, retention/archival/xóa theo chính sách và yêu cầu pháp lý áp dụng.

### Chống sửa/xóa trái phép

Có thể sử dụng:

- Kho lưu trữ chỉ ghi thêm hoặc bảo vệ khỏi cập nhật/xóa trái phép.
- Kiểm soát quyền ghi và đọc tách biệt.
- Chữ ký, hash chain hoặc cơ chế kiểm tra toàn vẹn có quản lý khóa phù hợp.
- Đối soát giữa outbox, dữ liệu nghiệp vụ và audit store.
- Đồng bộ thời gian, event ID duy nhất và cơ chế chống duplicate.

**Không khẳng định log “không thể bị sửa” chỉ vì có hash.** Tính bảo đảm phụ thuộc vào cách quản lý khóa, bảo vệ log store và quy trình đối soát.

## 16. Những sai lầm phổ biến khi theo dõi quyết định

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ ghi HTTP `403` | Không biết PDP, policy và resource nào liên quan | Ghi audit có cấu trúc với action, resource, reason, policy version |
| Chỉ ghi `ALLOW`/`DENY` | Không biết thao tác thật đã xảy ra hay chưa | Có enforcement outcome riêng |
| Chỉ ghi user và role | Không đủ chứng minh quyền cấp đối tượng/tenant | Ghi action, resource và tenant scope |
| Chỉ ghi bản policy hiện tại | Không tái dựng được quyết định lịch sử | Ghi policy version thực tế đã chạy |
| Dùng ID từ client làm correlation ID không kiểm soát | Log spoofing, dữ liệu bẩn hoặc trùng | Tạo/validate ID ở ranh giới tin cậy |
| Ghi toàn bộ context | Lộ thông tin nhạy cảm | Dùng schema giới hạn, redaction/pseudonym hóa |
| Tin rằng trace sampling là audit đầy đủ | Mất bằng chứng những request không được lấy mẫu | Audit bền vững riêng theo yêu cầu |
| Ghi `APPLIED` trước khi commit | Audit tuyên bố thành công sai | Gắn outcome với trạng thái thực tế |
| Không theo dõi job và retry | Nhầm số lần thực thi, không thấy thu hồi quyền | Dùng operation/job/attempt ID và đánh giá lại |
| Cho tiếp khi audit/PDP lỗi | Mở quyền ngoài chủ đích | Quy định fail-closed cho authorization; audit fail policy theo rủi ro |
| Lưu log mãi mãi, ai cũng xem được | Tăng rủi ro dữ liệu và chi phí | Quyền đọc, retention và kiểm soát toàn vẹn |
| Dùng metric label là resource ID | Cardinality lớn và lộ định danh | Label ít giá trị; tra chi tiết ở audit có kiểm soát |

## 17. Kiểm thử theo dõi quyết định từ đầu đến cuối

Một bài kiểm thử tốt không chỉ kiểm tra `decide()` trả đúng, mà còn kiểm tra **sự kiện theo dõi và kết quả thực tế**.

| Tình huống | Decision | Outcome cần quan sát |
|---|---|---|
| Editor t1 sửa tài liệu mình sở hữu, chưa khóa | `ALLOW` | `APPLIED`, đúng tài liệu và 1 hàng cập nhật |
| Editor t1 sửa tài liệu đồng nghiệp | `DENY` | `BLOCKED`, DB không đổi |
| Admin t1 truy cập tài liệu t2 | `DENY` | Không có dữ liệu tenant t2 bị trả |
| Viewer gọi action delete | `DENY` | Không có delete event đã commit |
| Resource bị khóa sau evaluation | `ALLOW` ban đầu | `CONFLICT` hoặc outcome phù hợp, không ghi trái phép |
| PIP thiếu membership | Không có `ALLOW` | `BLOCKED` hoặc lỗi an toàn, có dấu vết lỗi thuộc tính |
| PDP timeout | Không có `ALLOW` | PEP không thực hiện action |
| `ALLOW` kèm `MASK_FIELDS` | `ALLOW` có nghĩa vụ | Response đã che; nếu masking lỗi thì không trả thô |
| Batch 3 tài liệu, một đối tượng trái quyền | Theo policy batch | Audit phân biệt quyết định từng đối tượng và outcome tổng |
| Role bị thu hồi trước job chạy | `DENY` khi tái đánh giá | Job không xuất dữ liệu trái phép |
| Lặp lại request với idempotency key | Có thể nhiều evaluation | Không có hai lần tác động trái hợp đồng |
| Triển khai policy v7 sau v6 | Tùy policy thực tế | Audit ghi đúng version cho từng evaluation |
| Access token chứa dữ liệu nhạy cảm | Tùy quyết định | Không log token/claims không cần thiết |
| Actor cố gửi requestId giả/mã điều khiển | Tùy quyết định | Log sạch, correlation ID được quản lý |

### Ví dụ unit test cho cấu trúc event

~~~ts
const identity: AuthzIdentity = {
  actorId: "u17",
  actorType: "user",
  tenantId: "t1",
  action: "document.updateTitle",
  resourceType: "document",
  resourceId: "doc-42",
  requestId: "req-17",
  traceId: "trace-17"
};

const decision: Decision = {
  effect: "ALLOW",
  reasonCode: "OWNER_EDITOR_UPDATE",
  policyId: "documents.write",
  policyVersion: "v7",
  evaluationId: "eval-42"
};

const event = makeDecisionEvent(identity, decision);

expect(event.eventType).toBe("authorization.decision");
expect(event.identity.action).toBe("document.updateTitle");
expect(event.identity.tenantId).toBe("t1");
expect(event.policyVersion).toBe("v7");
expect(event.evaluationId).toBe("eval-42");
~~~

Unit test này chỉ kiểm tra **schema và liên kết dữ liệu**. Cần thêm integration test với endpoint thực để chứng minh DB/response tuân theo `DENY` hoặc `ALLOW`, audit được lưu theo yêu cầu và không có đường đọc/ghi nào bỏ qua PEP.

### Kiểm thử đối soát outcome

Một ý tưởng kiểm thử quan trọng: cố tình thay đổi `locked=false -> true` giữa lúc PDP đánh giá và lúc DB ghi. Kết quả đúng là:

~~~text
authorization.decision:
  effect = ALLOW
  evaluationId = eval-55

authorization.enforcement:
  evaluationId = eval-55
  enforcementResult = CONFLICT
  affectedRows = 0

database:
  document giữ nguyên
~~~

Nếu code ghi `APPLIED` dù `affectedRows=0`, hệ thống theo dõi đang đưa ra bằng chứng sai.

## 18. Bài tập tình huống: điều tra một sự cố truy cập

Dữ liệu minh họa:

~~~text
Tenant t1:
  u17 là editor
  doc-42 thuộc u17, chưa khóa
  doc-43 thuộc u18, chưa khóa

Tenant t2:
  doc-44 thuộc u20

Policy documents.v7:
  editor được sửa tài liệu mình sở hữu trong tenant, chưa khóa
~~~

Có những event sau:

~~~text
10:00:00  req-A, eval-1: u17 update doc-42 t1 -> ALLOW (v7)
10:00:01  req-A, eval-1: enforcement -> APPLIED, affectedRows=1

10:01:00  req-B, eval-2: u17 update doc-43 t1 -> DENY (OWNER_NOT_MATCHED)
10:01:00  req-B, eval-2: enforcement -> BLOCKED

10:02:00  req-C, eval-3: u17 update doc-42 t1 -> ALLOW (v7)
10:02:01  resource doc-42 chuyển sang locked=true
10:02:02  req-C, eval-3: enforcement -> CONFLICT, affectedRows=0

10:03:00  req-D, eval-4: u17 update doc-44 t2 -> DENY (TENANT_MISMATCH)
10:03:00  req-D, eval-4: enforcement -> BLOCKED
~~~

Hãy trả lời:

1. Request nào thực sự thay đổi tài liệu?
2. Có thể kết luận req-C đã cập nhật thành công vì PDP trả ALLOW không?
3. Nếu req-B ghi `DENY` nhưng DB vẫn có `affectedRows=1`, đó là loại vấn đề gì?
4. Vì sao phải lưu `evaluationId` riêng với `requestId`?
5. Nếu policy documents.v8 được triển khai lúc 10:02, vì sao version ở req-C có ích?
6. Trong log req-D, nên trả cho client toàn bộ thông tin về doc-44 của t2 không?
7. Nếu membership service lỗi và PDP không đánh giá được, PEP nên làm gì?
8. Nếu export job có request tạo job hôm qua, event nào có thể cần ghi ở thời điểm worker thực thi hôm nay?
9. Vì sao không lưu access token và toàn bộ body document vào audit?
10. Nếu metric báo tăng DENY sau rollout, cần dựa thêm vào dữ liệu gì trước khi kết luận bị tấn công?

**Đáp án gợi ý:**

1. **req-A** cập nhật thành công (enforcement `APPLIED`, affectedRows=1).
2. **Không.** req-C có decision `ALLOW` nhưng bị chặn tại DB vì trạng thái thay đổi; outcome `CONFLICT`.
3. **Enforcement bypass**, một lỗ hổng authorization nghiêm trọng cần điều tra.
4. Một request có thể có **nhiều lần PDP đánh giá** trên nhiều đối tượng; `evaluationId` nối đúng quyết định với outcome.
5. Phiên bản policy thực chạy là bằng chứng giúp giải thích vì sao kết quả phát sinh, kể cả khi policy hiện tại đã thay đổi.
6. **Không.** Response cần theo chính sách không tiết lộ tài nguyên; log nội bộ cũng phải được bảo vệ.
7. Không cấp quyền khi thiếu dữ kiện bắt buộc; trả lỗi an toàn và ghi nhận trạng thái PIP/PDP nếu cần.
8. Ghi actor, tenant, action, resource/tập dữ liệu, kết quả **tái đánh giá** và outcome của lần chạy.
9. Vì audit là một kho dữ liệu có người truy cập; log bí mật hoặc payload nhạy cảm tạo nguy cơ rò rỉ mới.
10. So sánh policy version, action, service, tenant/scope có kiểm soát, lỗi PIP/PDP, baseline và các thay đổi deployment; DENY tăng không tự chứng minh một cuộc tấn công.

## 19. Checklist triển khai theo dõi quyết định

- [ ] Mỗi điểm thực thi có cách liên kết request, evaluation và operation rõ ràng.
- [ ] Event ghi đúng **subject, action, resource, tenant** và policy version thực tế.
- [ ] Phân biệt **decision effect** với **enforcement result** và **business outcome**.
- [ ] Có reason code ổn định; không trả chi tiết nội bộ nhạy cảm cho client.
- [ ] Có cách truy vết provenance, độ mới và lỗi thuộc tính PIP khi cần.
- [ ] Audit đủ để giải thích RBAC, ABAC, quyền cấp đối tượng và tenant scope.
- [ ] PEP bảo đảm DENY và lỗi PDP/PIP không dẫn đến thao tác trái phép.
- [ ] Với thao tác ghi, có guard/transaction và outcome phản ánh đúng affected rows/commit.
- [ ] Với batch, retry và job bất đồng bộ, có correlation và cơ chế không ghi trùng outcome.
- [ ] Logs, metrics và traces có chức năng riêng; không coi sampled trace là audit đầy đủ.
- [ ] Dữ liệu audit được giảm thiểu, che/mã hóa khi cần, phân quyền, lưu/xóa theo chính sách.
- [ ] Có cơ chế phát hiện hoặc đối soát decision–enforcement mismatch, đặc biệt `DENY` nhưng vẫn thay đổi dữ liệu.
- [ ] Đã kiểm thử thành công, từ chối, sai tenant, lỗi policy, thay đổi trạng thái, cache và đường bypass.
- [ ] Có cách so sánh quyết định trước/sau policy rollout và điều tra quyền còn hiệu lực sau thu hồi.

**Điểm ghi nhớ:** **Theo dõi quyết định là theo dõi cả “vì sao được phép/từ chối” lẫn “thực tế đã xảy ra điều gì”.** Một hệ thống authorization đáng tin cậy nối được subject, action, resource, tenant, thuộc tính, policy version, decision và enforcement outcome xuyên suốt vòng đời yêu cầu, đồng thời bảo vệ chính dữ liệu kiểm toán đó.
