# Failure giữa PEP và PDP — Xử lý sự cố trong luồng quyết định phân quyền

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả vai trò **PEP, PDP, PAP, PIP** và các điểm có thể gặp lỗi khi PEP yêu cầu PDP quyết định quyền.
2. Phân biệt **Deny có chủ đích**, **NotApplicable**, **Indeterminate** và **không nhận được quyết định** do sự cố kết nối, timeout hoặc dữ liệu không hợp lệ.
3. Thiết kế cơ chế **fail closed**: không thực hiện hành động khi không có Permit cuối cùng đáng tin cậy, đồng thời phản hồi và ghi nhận đúng loại lỗi.
4. Đánh giá ưu nhược điểm của timeout, retry, circuit breaker, triển khai PDP dự phòng và bộ nhớ đệm quyết định, đặc biệt khi quyền bị thu hồi.
5. Viết điểm thực thi quyền ở server và bộ kiểm thử cho tình huống mạng đứt, PDP quá tải, dữ liệu thiếu, quyết định quá hạn hoặc kết quả bị ghép nhầm request.

## 1. PEP và PDP giao tiếp để làm gì?

Trong module nền tảng phân quyền, một request thường được mô hình hóa bằng **subject – action – resource – context**:

- **Subject:** ai đang yêu cầu, ví dụ user Minh hoặc service account đã xác thực.
- **Action:** muốn thực hiện gì, chẳng hạn `document.read` hoặc `invoice.approve`.
- **Resource:** tài nguyên cụ thể, gồm ID, owner, tenant, trạng thái và quan hệ cần bảo vệ.
- **Context:** điều kiện hiện hành như membership, role, mức xác thực, thời điểm, hạn mức và phiên bản chính sách.

**Authentication** xác định chủ thể là ai; **authorization** đánh giá liệu chủ thể đó được thực hiện action trên resource trong context hiện tại hay không. Một access token hợp lệ không tự động cấp quyền đọc dữ liệu của tenant khác.

Các thành phần điển hình:

| Thành phần | Viết tắt | Trách nhiệm | Trong hệ thống quản lý tài liệu |
| --- | --- | --- | --- |
| **Policy Enforcement Point** | **PEP** | Chặn hoặc cho thao tác đi tiếp; thực thi nghĩa vụ bắt buộc và giới hạn dữ liệu | API/service xử lý `GET /documents/:id` |
| **Policy Decision Point** | **PDP** | Đánh giá policy và trả quyết định | Dịch vụ `authorize(...)` |
| **Policy Administration Point** | **PAP** | Quản lý, phê duyệt, triển khai và phiên bản hóa policy | Kho quy tắc RBAC/ABAC |
| **Policy Information Point** | **PIP** | Cung cấp thuộc tính tin cậy để đánh giá | CSDL membership, owner, tenant, trạng thái |

PEP có thể gọi PDP **cùng tiến trình** (hàm/thư viện) hoặc **qua mạng** (HTTP, gRPC). Khi PDP là dịch vụ từ xa, mất mạng hoặc PDP không phản hồi là lỗi cần thiết kế rõ ràng. Với PDP cùng tiến trình, lỗi vẫn có thể xảy ra khi nạp policy, giải mã dữ liệu, truy xuất PIP hoặc gặp exception.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant E as PEP trên server
    participant I as PIP / dữ liệu thuộc tính
    participant D as PDP
    U->>E: Request với phiên đã xác thực
    E->>I: Resolve resource và membership tin cậy
    I-->>E: Tenant, owner, role, trạng thái
    E->>D: authorize(subject, action, resource, context)
    D-->>E: Permit / Deny / NotApplicable / Indeterminate
    alt Permit hợp lệ và đáp ứng obligations
        E->>E: Thực hiện action trong phạm vi được phép
        E-->>U: Kết quả nghiệp vụ
    else Không có Permit hợp lệ
        E->>E: Không thực thi; ghi audit/telemetry
        E-->>U: Phản hồi từ chối hoặc lỗi phù hợp
    end
~~~

Điểm quan trọng: **quyết định từ PDP không tự thực thi quyền**. PEP phải kiểm tra quyết định đó, gắn đúng với request hiện tại, đáp ứng nghĩa vụ bắt buộc và chỉ sau đó mới chạy thao tác nghiệp vụ.

## 2. “Failure giữa PEP và PDP” gồm những gì?

**Failure** có thể là sự cố vận chuyển quyết định, quá trình đánh giá hoặc tính hợp lệ của kết quả, không chỉ là mất kết nối vật lý.

| Tình huống | Biểu hiện | Phân loại phù hợp | PEP phải làm gì? |
| --- | --- | --- | --- |
| Không kết nối được | DNS lỗi, TLS lỗi, kết nối bị từ chối, mạng phân đoạn | **Communication failure** | Không thực thi action; ghi nhận sự cố |
| Timeout | PDP quá chậm, response về sau thời hạn | **Communication/availability failure** | Dừng chờ theo deadline, bỏ qua kết quả đến muộn |
| PDP trả HTTP 5xx hoặc gRPC unavailable | PDP hoặc dependency bị lỗi | **Service failure** | Không chuyển lỗi thành Permit |
| Response lỗi định dạng | JSON không hợp lệ, thiếu `effect`, enum lạ | **Protocol failure** | Coi là quyết định không đáng tin; không thực thi |
| Quyết định ghép sai request | `resourceId`, action, tenant, subject hoặc request ID không khớp | **Integrity/correlation failure** | Không dùng quyết định đó |
| Policy thiếu thuộc tính bắt buộc | PIP không đọc được membership, owner hay status | **Evaluation failure** | Indeterminate hoặc lỗi tương đương; từ chối |
| Không tìm thấy rule phù hợp | Policy đã được đánh giá nhưng không áp dụng | **NotApplicable** nếu engine hỗ trợ | Không tự động cho phép |
| PDP trả Deny | Chính sách xác định không đủ quyền | **Deny hợp lệ** | Từ chối theo policy, không coi là sự cố mạng |
| PDP trả Permit quá hạn | Decision cũ được cache/replay hoặc clock sai | **Stale/untrusted decision** | Không dùng Permit quá hạn |
| PDP trả Permit nhưng obligation không thể thực thi | Ví dụ phải che trường nhạy cảm mà PEP không hỗ trợ | **Enforcement failure** | Không trả dữ liệu/chạy action sai điều kiện |

**Phân biệt Deny và lỗi hệ thống** rất quan trọng. Nếu người dùng thiếu quyền thật, audit nên ghi Deny với reason phù hợp. Nếu PDP timeout, hệ thống **không có quyết định quyền đáng tin cậy**; audit nên ghi lỗi đánh giá/giao tiếp và kết quả **NotExecuted**, thay vì gán nhầm “người dùng không đủ quyền”.

### Bốn effect thường được nhắc đến

Một số policy engine có các giá trị:

| Effect | Ý nghĩa | PEP có được thực thi? |
| --- | --- | --- |
| **Permit** | Quyết định cuối cùng cho phép yêu cầu | **Có**, nếu response đáng tin và mọi nghĩa vụ bắt buộc đã được đáp ứng |
| **Deny** | Chính sách chủ động cấm yêu cầu | **Không** |
| **NotApplicable** | Không có policy phù hợp sau quá trình đánh giá | **Không**, trừ khi còn policy khác được kết hợp thành Permit cuối cùng |
| **Indeterminate** | Không thể đánh giá đáng tin cậy vì lỗi hoặc thiếu thông tin | **Không** |

Không phải thư viện nào cũng dùng đúng bốn tên này. Quan trọng là **chỉ một Permit cuối cùng, đúng request và còn hiệu lực mới có thể mở đường thực thi**. Nếu PDP nằm sau bộ kết hợp chính sách thì PEP phải dùng **kết quả sau kết hợp**, không sử dụng một Permit trung gian rồi bỏ qua rule cấm khác.

## 3. Nguyên tắc bắt buộc: fail closed

**Fail closed** có nghĩa: khi hệ thống không thể chứng minh yêu cầu được phép, PEP **giữ tài nguyên ở trạng thái không được truy cập hoặc thay đổi**.

~~~text
if (trustedFinalDecision.effect === "Permit"
    && requiredObligationsSatisfied) {
    executeAction();
} else {
    doNotExecuteAction();
}
~~~

Giả sử Hà đăng nhập hợp lệ và muốn xem `D-52` thuộc tenant `T-B`. API ở tenant `T-A` gọi PDP nhưng mạng bị ngắt:

- Cách **không an toàn:** “PDP đang lỗi nên cho mọi user đã đăng nhập đọc tạm” — có thể làm lộ dữ liệu tenant khác.
- Cách **đúng về an toàn:** PEP không trả nội dung tài liệu, không phát signed URL và không chạy job export cho tới khi có bằng chứng cấp quyền hợp lệ theo kiến trúc.

**Fail closed không bắt buộc phải trả HTTP 403 trong mọi trường hợp.** API có thể trả `503 Service Unavailable` khi dependency hỏng, cho phép client hiểu đây là lỗi tạm thời; nhưng **không được tạo tác dụng phụ hoặc tiết lộ dữ liệu được bảo vệ**.

### Không đồng nhất “lỗi” và “Deny”

Trong mã nguồn, nên tách:

~~~ts
type AuthorizationOutcome =
  | { kind: "allowed"; policyId: string }
  | { kind: "denied"; reason: string }
  | { kind: "unavailable"; failureCode: string };
~~~

`allowed` cho phép tiếp tục sau khi kiểm tra obligations. `denied` là từ chối có cơ sở từ policy. `unavailable` là không có quyết định đáng tin vì sự cố; hành động vẫn bị chặn nhưng telemetry và HTTP response có thể khác. Cách tách này tránh tình trạng dashboard báo tăng “truy cập trái phép” khi thực ra PDP bị sập.

## 4. Thiết kế hợp đồng PEP–PDP an toàn

Một kết quả Permit không nên chỉ là boolean `true`; nó cần được gắn với **yêu cầu được đánh giá**. Xét một hợp đồng tối giản:

~~~json
{
  "requestId": "req-42",
  "subjectId": "user-minh",
  "action": "document.update",
  "resourceId": "D-52",
  "tenantId": "T-A",
  "effect": "Permit",
  "policyId": "document.update-owned-draft.v3",
  "expiresAtMs": 1795860000000,
  "obligations": []
}
~~~

Các giá trị chỉ để minh họa hợp đồng. Trong triển khai thật, thời hạn phải được kiểm tra với đồng hồ đáng tin cậy; cách biểu diễn và cấp phát token/decision tùy kiến trúc.

PEP cần kiểm tra:

1. **Nguồn quyết định đáng tin:** dùng kênh có xác thực giữa các dịch vụ (chẳng hạn mTLS) hoặc cơ chế xác minh chữ ký phù hợp; không tin vào dữ liệu do client tự truyền là kết quả PDP.
2. **Bản ghi gắn đúng request:** `subjectId`, `action`, `resourceId`, `tenantId` và định danh yêu cầu khớp với những gì PEP đã gửi; không dùng quyết định của tài liệu khác.
3. **Hợp đồng dữ liệu hợp lệ:** effect thuộc tập giá trị đã biết; các field bắt buộc hiện diện và đúng kiểu; policy/obligation được hiểu đúng.
4. **Độ mới:** quyết định chưa hết hạn, không nằm ngoài giới hạn tuổi cho phép; nếu policy có phiên bản bắt buộc thì phải khớp.
5. **Nghĩa vụ bắt buộc:** PEP thực hiện được trước khi tiết lộ nội dung hoặc tạo thay đổi.

Đặc biệt trong multi-tenant, không được chỉ đối chiếu `resourceId` nhưng bỏ `tenantId`. ID có thể chỉ duy nhất trong phạm vi tenant hoặc policy khác nhau theo tenant.

### Cẩn trọng khi dùng reason code

PDP có thể trả `Deny` kèm `CROSS_TENANT`, `ROLE_INSUFFICIENT` hoặc `RESOURCE_STATE_BLOCKED`; lỗi hệ thống có thể có `POLICY_TIMEOUT`, `PIP_UNAVAILABLE`. **Reason giúp audit và điều tra, không phải điều kiện cấp quyền**. Không viết logic “reason khác `CROSS_TENANT` thì cho phép”.

Lý do chi tiết trong nội bộ có thể tiết lộ owner/tenant hoặc cấu trúc policy. API công khai nên dùng thông điệp chung và một `requestId` để đội vận hành tra cứu khi cần.

## 5. TypeScript: PEP xử lý lỗi PDP theo fail closed

Ví dụ sau giả định server API và PDP giao tiếp qua HTTPS. Đầu vào authorization đã được dựng từ **actor đã xác thực, tài nguyên/tenant thật và thuộc tính đáng tin cậy**. Mã minh họa ý tưởng về deadline, xác minh quyết định và phân loại lỗi; thực tế cần dùng thư viện HTTP/telemetry, xác thực dịch vụ và validation schema của dự án.

~~~ts
type AuthzInput = {
  requestId: string;
  subjectId: string;
  action: "document.read" | "document.update";
  resourceId: string;
  tenantId: string;
  resourceStatus: "draft" | "approved";
  ownerId: string;
  membershipRole: "viewer" | "editor";
  membershipActive: boolean;
};

type DecisionEffect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type PdpDecision = {
  requestId: string;
  subjectId: string;
  action: AuthzInput["action"];
  resourceId: string;
  tenantId: string;
  effect: DecisionEffect;
  policyId: string;
  expiresAtMs: number;
  obligations: readonly string[];
};

type AuthzOutcome =
  | { kind: "allowed"; policyId: string }
  | { kind: "denied"; reason: "POLICY_DENIED" | "NO_MATCHING_POLICY" }
  | { kind: "unavailable"; failureCode: string };

const PDP_TIMEOUT_MS = 400; // Ví dụ: giá trị thực phải đo/điều chỉnh theo SLA.
const MAX_DECISION_VALIDITY_MS = 5000;

function isPdpDecision(value: unknown): value is PdpDecision {
  if (typeof value !== "object" || value === null) return false;
  const v = value as Record<string, unknown>;
  const validEffect =
    v.effect === "Permit" || v.effect === "Deny" ||
    v.effect === "NotApplicable" || v.effect === "Indeterminate";

  return typeof v.requestId === "string" &&
    typeof v.subjectId === "string" &&
    (v.action === "document.read" || v.action === "document.update") &&
    typeof v.resourceId === "string" &&
    typeof v.tenantId === "string" &&
    validEffect &&
    typeof v.policyId === "string" &&
    typeof v.expiresAtMs === "number" &&
    Number.isSafeInteger(v.expiresAtMs) &&
    Array.isArray(v.obligations) &&
    v.obligations.every((item: unknown) => typeof item === "string");
}

async function evaluateWithPdp(
  input: AuthzInput,
  pdpUrl: string,
  serviceCredential: string
): Promise<AuthzOutcome> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), PDP_TIMEOUT_MS);

  try {
    // URL và credential từ cấu hình server, không từ request client.
    const response = await fetch(pdpUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + serviceCredential
      },
      body: JSON.stringify(input),
      signal: controller.signal
    });

    if (!response.ok) {
      return { kind: "unavailable", failureCode: "PDP_HTTP_ERROR" };
    }

    const raw: unknown = await response.json();
    if (!isPdpDecision(raw)) {
      return { kind: "unavailable", failureCode: "MALFORMED_DECISION" };
    }

    // Chặn response sai request hoặc bị replay/ghép nhầm.
    if (raw.requestId !== input.requestId ||
        raw.subjectId !== input.subjectId ||
        raw.action !== input.action ||
        raw.resourceId !== input.resourceId ||
        raw.tenantId !== input.tenantId) {
      return { kind: "unavailable", failureCode: "DECISION_SCOPE_MISMATCH" };
    }

    const nowMs = Date.now();
    if (raw.expiresAtMs <= nowMs ||
        raw.expiresAtMs > nowMs + MAX_DECISION_VALIDITY_MS) {
      return { kind: "unavailable", failureCode: "STALE_DECISION" };
    }

    if (raw.effect === "Deny") {
      return { kind: "denied", reason: "POLICY_DENIED" };
    }
    if (raw.effect === "NotApplicable") {
      return { kind: "denied", reason: "NO_MATCHING_POLICY" };
    }
    if (raw.effect === "Indeterminate") {
      return { kind: "unavailable", failureCode: "PDP_INDETERMINATE" };
    }

    // Với ví dụ này PEP chưa triển khai obligation động nào.
    // Tuyệt đối không bỏ qua obligation không biết cách thực hiện.
    if (raw.obligations.length > 0) {
      return { kind: "unavailable", failureCode: "UNHANDLED_OBLIGATION" };
    }

    return { kind: "allowed", policyId: raw.policyId };
  } catch {
    // Network error, timeout, lỗi giải mã response -> không Permit.
    return { kind: "unavailable", failureCode: "PDP_TRANSPORT_FAILURE" };
  } finally {
    clearTimeout(timer);
  }
}
~~~

Điểm an toàn của ví dụ:

- **Response ngoài hợp đồng hoặc sai request** đều không được dùng để cho phép.
- **Timeout và exception** được ghi nhận thành failure, không biến thành `Permit`.
- **Deny** và **NotApplicable** được từ chối có chủ đích; **Indeterminate** được ghi như lỗi đánh giá.
- **Permit có obligation mà PEP chưa hỗ trợ** không được thực thi.
- **PEP chỉ chấp nhận quyết định trong thời hạn ngắn** theo hợp đồng đã định.

Đây không phải mô hình xác thực dịch vụ hoàn chỉnh. Một hệ thống production còn cần **TLS/mTLS hoặc xác thực tương đương, bảo vệ credential, kiểm soát endpoint đích, chính sách giới hạn kích thước response, version của schema và audit**. Tránh tự phát triển phần xác minh chữ ký/chứng chỉ nếu hệ sinh thái đã có cơ chế tiêu chuẩn phù hợp.

### Handler áp dụng kết quả thật trên server

~~~ts
async function updateDocument(request: Request, documentId: string) {
  // Các API repository/audit/response là phần minh họa.
  const subject = await requireAuthenticatedSubject(request);
  const document = await repository.findDocumentById(documentId);
  if (!document) return notFound();

  const membership = await repository.findMembership(
    subject.id, document.tenantId
  );
  if (!membership) return forbidden(); // Default deny.

  const input: AuthzInput = {
    requestId: trustedRequestId(request),
    subjectId: subject.id,
    action: "document.update",
    resourceId: document.id,
    tenantId: document.tenantId,
    resourceStatus: document.status,
    ownerId: document.ownerId,
    membershipRole: membership.role,
    membershipActive: membership.status === "active"
  };

  const outcome = await evaluateWithPdp(
    input, serverConfig.pdpUrl, serverConfig.pdpCredential
  );

  await recordAuthorizationEvent({
    actorId: subject.id,
    action: input.action,
    resourceId: input.resourceId,
    tenantId: input.tenantId,
    requestId: input.requestId,
    outcome: outcome.kind
  });

  if (outcome.kind === "denied") return forbidden();
  if (outcome.kind === "unavailable") {
    return serviceUnavailable({ requestId: input.requestId });
  }

  const changes = validateAllowedDocumentChanges(request);
  // Có điều kiện owner/tenant/status/version, hạn chế TOCTOU.
  const updated = await repository.updateAuthorizedDraftConditionally({
    documentId: document.id,
    tenantId: document.tenantId,
    ownerId: subject.id,
    expectedVersion: document.version,
    changes
  });
  if (!updated) return conflict();
  return ok(toAuthorizedDocumentView(updated));
}
~~~

`membership.role` và `document.status` trong ví dụ được giả định đã chuẩn hóa đúng kiểu; handler production phải xử lý lỗi tra dữ liệu, lỗi xác thực và **thu hồi membership đồng thời** với thao tác ghi. Kết quả Permit từ PDP không thay thế điều kiện SQL khi ghi hoặc transaction theo yêu cầu nghiệp vụ.

**Lưu ý về nghĩa vụ audit:** ví dụ gọi `recordAuthorizationEvent` trước hành động. Nếu audit là obligation bắt buộc nhưng không lưu được, action nhạy cảm phải có quy tắc không thực thi. Không nên bắt mọi request phải lộ reason chi tiết trong HTTP response để bù cho việc thiếu audit.

## 6. Độ sẵn sàng: timeout, retry, circuit breaker và dự phòng

Fail closed bảo vệ dữ liệu nhưng có thể làm giảm khả năng phục vụ khi PDP hỏng. Thiết kế độ sẵn sàng là bài toán riêng: tăng khả năng **nhận được quyết định đúng và kịp thời**, không bỏ kiểm tra quyền.

| Cơ chế | Lợi ích | Rủi ro cần kiểm soát |
| --- | --- | --- |
| **Deadline/timeout ngắn, có đo lường** | API không treo vô thời hạn khi PDP lỗi | Timeout quá ngắn gây từ chối giả trong lúc tải cao |
| **Retry giới hạn, có backoff/jitter** | Có thể vượt qua lỗi tạm thời | Tăng tải khi PDP quá tải; không retry vô hạn |
| **Circuit breaker** | Giảm gọi liên tục tới PDP đang lỗi | Khi breaker mở, PEP phải chặn request cần quyết định mới |
| **Nhiều PDP replica/zone** | Giảm phụ thuộc một điểm hỏng | Các replica phải nhận đúng phiên bản policy và thuộc tính |
| **Health checks và cân bằng tải** | Phát hiện endpoint không sẵn sàng | Health “process còn sống” không chứng minh đánh giá quyền đúng |
| **Cache quyết định có giới hạn** | Giảm độ trễ và giúp xử lý sự cố ngắn | Permit cũ có thể còn hiệu lực sau khi quyền bị thu hồi |
| **Policy bundle local được kiểm soát** | Có thể đánh giá quyền tại PEP hoặc sidecar mà không cần network hop | Cần kiểm soát tính toàn vẹn và phiên bản policy/attribute |

### Retry có giới hạn

PEP có thể retry *truy vấn quyết định* tới PDP khi lỗi kết nối ngắn, trong **tổng ngân sách thời gian** đã đặt. Request đánh giá quyền nên là thao tác không có tác dụng phụ nghiệp vụ, để tránh mỗi lần retry tạo cập nhật. Dù PDP là API chỉ đọc, log/metrics có thể ghi nhiều lần; cần correlation ID.

Nếu PDP đã hết deadline, **kết quả về muộn không được tự động mở lại thao tác**. PEP đã trả lỗi thì client chỉ có thể tạo request mới; yêu cầu mới phải được xác thực/đánh giá lại theo chính sách hiện hành.

### Circuit breaker phải mở theo hướng bảo vệ

Khi breaker mở, PEP có thể trả `503` hoặc dùng phương án quyết định dự phòng **đã được định nghĩa và chứng minh an toàn**. Không viết:

~~~ts
// Sai: service PDP có lỗi thì cho phép để giữ uptime.
try {
  return await remotePdpAuthorize(input);
} catch {
  return { effect: "Permit" };
}
~~~

Breaker bảo vệ **sức khỏe hệ thống**, không trao thêm quyền. Khi phục hồi, cần cho thử một lượng request giới hạn để xác minh PDP hoạt động bình thường; việc reset breaker không làm cho quyết định cache cũ trở nên hợp lệ.

## 7. Có nên dùng Permit đã cache khi PDP không liên lạc được?

Đây là lựa chọn **rủi ro cao** và cần chính sách rõ ràng vì **khả dụng** và **độ mới của quyền** có thể xung đột.

Giả sử Minh được Permit đọc `D-52` lúc 10:00, nhưng đến 10:01 admin thu hồi membership của Minh. Nếu PDP lỗi và PEP cứ dùng Permit cũ nhiều giờ, Minh tiếp tục đọc tài liệu trái chính sách hiện hành.

Để cân nhắc cache, phải trả lời:

1. **Cache key gồm gì?** Ít nhất là danh tính chủ thể, action, resource, tenant, thuộc tính ngữ cảnh quan trọng và phiên bản policy hoặc quyền có liên quan.
2. **TTL bao lâu?** TTL phải phù hợp mức rủi ro và yêu cầu thu hồi; những hành động nhạy cảm có thể **không cho cache Permit**.
3. **Khi owner, role, membership, status, policy đổi thì sao?** Cần cơ chế vô hiệu hóa hoặc bảo đảm độ mới theo yêu cầu nghiệp vụ.
4. **Cache bị giả mạo có bị từ chối không?** Kết quả được lưu phải có nguồn gốc tin cậy, scope đúng và kiểm tra integrity tương ứng.
5. **Khi không xác minh được độ mới thì sao?** Mặc định từ chối; không biến “cache chưa thấy sự kiện thu hồi” thành bằng chứng chắc chắn quyền còn hiệu lực.

Một chính sách phổ biến:

| Action | Khuyến nghị xử lý khi PDP mất kết nối |
| --- | --- |
| `invoice.approve`, `payment.refund`, `role.grant` | **Không dùng Permit cũ**; từ chối thực thi và báo lỗi tạm thời |
| `document.update`, `document.share` | Ưu tiên từ chối nếu không đánh giá được quyền hiện hành |
| `document.read` với dữ liệu nhạy cảm hoặc multi-tenant | Từ chối nếu không có quyết định đáng tin và đủ mới |
| Tài nguyên công khai không yêu cầu authorization | Có thể phục vụ theo phân loại **public** đã được xác minh ở tầng phù hợp |
| Quyết định local qua policy bundle đã được quản lý | Chỉ sử dụng khi policy, thuộc tính và ngữ nghĩa thu hồi thỏa yêu cầu đã định |

**Dữ liệu public không phải là “cho qua khi PDP lỗi”.** Đó phải là luồng được thiết kế riêng và có phân loại tin cậy; tài nguyên private không được tự biến thành public vì mạng hỏng.

### Local PDP và policy bundle

Một cách cải thiện độ sẵn sàng là triển khai **PDP local/sidecar** hoặc nhúng policy engine vào ứng dụng. Khi đó PEP có thể gọi trực tiếp mà không cần kết nối mạng tới PDP trung tâm cho mỗi request. Nhưng vẫn cần:

- policy bundle đã được xác thực nguồn phát hành và kiểm tra tính toàn vẹn;
- quy định **phiên bản policy tối thiểu** được phép sử dụng;
- cách cập nhật/thu hồi policy, role, membership và thuộc tính resource;
- thời hạn dùng policy cũ khi mất kênh đồng bộ;
- cơ chế từ chối khi policy cần dữ liệu mà PIP hiện không sẵn sàng.

Local PDP giảm một loại sự cố nhưng **không làm biến mất vấn đề dữ liệu thuộc tính cũ**. Với action yêu cầu quyền hiện hành, thiếu PIP vẫn phải fail closed.

## 8. Sự cố theo chuỗi: PAP, PIP và nhiều service

Mặc dù tiêu đề bài học tập trung **PEP–PDP**, một lỗi nhìn thấy ở ranh giới này có thể bắt nguồn từ PAP hoặc PIP:

- **PAP triển khai sai hoặc chậm:** một PDP replica dùng policy v2, replica khác dùng v3; cùng request có thể nhận kết quả khác nhau.
- **PIP mất kết nối:** PDP không lấy được membership active, owner hoặc trạng thái; không đủ dữ liệu đánh giá.
- **Service account vượt quyền:** một job nội bộ dùng quyền database rộng và bỏ qua PEP vì tin rằng “nội bộ đã an toàn”.
- **Chuỗi service truyền thiếu context:** PEP đầu tiên kiểm tra đúng nhưng service thứ hai không biết tenant hoặc effective subject.

Giải pháp cần bao gồm **version pinning/rollout policy**, kiểm soát các thuộc tính cần thiết, quan sát sự khác biệt giữa replica, và **enforcement tại mọi ranh giới truy cập dữ liệu**. Quyết định Permit cho `document.read` không cấp quyền vô hạn để `attachment.download` hoặc `export.download`.

### Khi nhiều policy cùng áp dụng

Ví dụ rule RBAC cho editor `Permit`, nhưng rule tenant isolation trả `Deny`. Với thuật toán **deny-overrides**, kết quả cuối cùng là Deny; lỗi khi gọi một engine con không được bị diễn giải tùy tiện thành Permit. Cách xử lý `Indeterminate` trong thuật toán kết hợp phụ thuộc engine; PEP chỉ dựa vào **kết quả cuối cùng đáng tin**.

Nếu một replica PDP trả Permit còn replica khác trả Deny do phiên bản policy khác nhau, **không được chọn Permit đơn giản vì “có một nơi đồng ý”**. Cần tiêu chí triển khai policy nhất quán, phát hiện split-brain và ngăn dùng quyết định không bảo đảm yêu cầu về phiên bản.

## 9. HTTP response, audit và quan sát hệ thống

Về phản hồi API, nên giữ sự khác biệt giữa lỗi quyền và lỗi hạ tầng:

| Kết quả nội bộ | HTTP minh họa | Ghi chú |
| --- | --- | --- |
| Chưa xác thực | `401 Unauthorized` | Trả khi thiếu bằng chứng xác thực hợp lệ |
| PDP Deny cuối cùng | `403 Forbidden` hoặc `404 Not Found` | Tùy quy tắc chống lộ sự tồn tại tài nguyên |
| PDP NotApplicable, không có policy nào cho phép | `403`/`404` theo hợp đồng API | Không được mặc định Permit |
| PDP unreachable, timeout, malformed response | `503 Service Unavailable` | Không thực thi; client có thể thử lại có kiểm soát |
| PDP Indeterminate | `503` hoặc mã lỗi tạm thời phù hợp | Không tiết lộ chi tiết policy/dependency |
| Permit nhưng resource đã đổi version | `409 Conflict` | Phân biệt lỗi thực thi với lỗi quyền |
| Permit và action thành công | `200`/`201`/`204` tùy action | Authorization thành công không bảo đảm nghiệp vụ thành công |

Trong ứng dụng có yêu cầu không tiết lộ tài nguyên tồn tại, các response phải tránh đưa owner, tenant, dữ liệu policy hoặc thuộc tính membership vào lỗi. Client không được bật chế độ debug nội bộ chỉ bằng query parameter `debug=true`.

### Audit chứa những gì?

Một sự kiện khi PDP timeout có thể được ghi:

~~~json
{
  "event": "authorization.evaluation",
  "requestId": "req-42",
  "actorId": "user-minh",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-52",
  "tenantId": "T-A",
  "evaluationOutcome": "Unavailable",
  "failureCode": "PDP_TIMEOUT",
  "executionOutcome": "NotExecuted",
  "policyVersion": "unknown",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Các ID, phiên bản và thời gian chỉ là ví dụ. Nếu đã có quyết định Deny, trường `evaluationOutcome` nên phản ánh điều đó cùng `reasonCode` an toàn cho nội bộ. Nếu có Permit nhưng transaction thất bại, ghi rõ **Permit + Conflict/Failed** thay vì sửa lịch sử quyết định thành Deny.

Đừng ghi access token, mật khẩu, cookie, khóa bảo mật hay toàn bộ dữ liệu tài liệu trong log. Nếu có impersonation, giữ riêng **actor gốc** và **effective subject** để biết ai đã thao tác thay ai.

### Chỉ số cảnh báo có ích

| Chỉ số | Điều có thể nhận biết |
| --- | --- |
| Tỷ lệ timeout/transport failure PEP→PDP | Mạng lỗi, PDP quá tải hoặc DNS/TLS có vấn đề |
| Độ trễ PDP theo percentiles (p95/p99) | Nguy cơ vượt deadline và trải nghiệm người dùng |
| Tỷ lệ `Indeterminate`/missing-attribute | PIP hoặc policy đánh giá thiếu dữ liệu |
| Tỷ lệ Deny theo policy/tenant/action | Thay đổi chính sách hoặc hành vi sử dụng quyền |
| Cache hit, tuổi quyết định, invalidation lag | Rủi ro dùng dữ liệu quyền cũ |
| Phân bố policy version giữa replica | Lỗi triển khai policy và quyết định không nhất quán |
| Trạng thái circuit breaker và retry count | Sự cố kéo dài hoặc retry storm |
| Số action thực thi khi decision không phải Permit | **Phải bằng 0**, là tín hiệu vi phạm ranh giới rất nghiêm trọng |

Nên có cảnh báo theo **dịch vụ, tenant hoặc loại action** ở mức không làm lộ thông tin khách hàng. Điều tra nguyên nhân bằng trace/request ID, không dựa hoàn toàn vào mã lỗi HTTP.

## 10. Tình huống thực hành

Hệ thống đa tenant có chính sách:

- User có membership `active` mới có thể được cấp quyền trong tenant tương ứng.
- Role `editor` chỉ sửa tài liệu `draft` của chính mình.
- Tài liệu thuộc tenant khác không được truy cập.
- Những thao tác nhạy cảm như `role.grant` hoặc `invoice.approve` luôn yêu cầu quyết định tươi và đáng tin.

Giả sử Minh là editor active tại `T-A`, sở hữu tài liệu `D-1` thuộc `T-A`, trạng thái `draft`. `D-2` thuộc Hoa tại `T-B`.

| Tình huống | Quyết định/hành vi PEP kỳ vọng | Lý do |
| --- | --- | --- |
| PDP trả Permit đúng `document.update/D-1`, còn hạn | Có thể thực thi nếu obligations và điều kiện ghi thỏa | Permit đúng scope |
| PDP trả Deny cho `document.update/D-2` | Từ chối, không ghi | Quyền đối tượng/tenant không hợp lệ |
| PDP không kết nối được | Không thực thi; báo lỗi tạm thời | Không có Permit đáng tin |
| PDP trả response 200 nhưng thiếu field `effect` | Không thực thi; ghi protocol failure | Response không hợp lệ |
| PDP trả Permit của `D-1` cho request `D-2` | Không thực thi | Quyết định sai resource |
| PDP trả Permit của user khác | Không thực thi | Sai subject |
| PDP trả Permit đúng ID nhưng sai tenant | Không thực thi | Scope tenant không khớp |
| PDP trả Permit đã hết hạn | Không thực thi | Không còn đáp ứng freshness |
| PDP trả NotApplicable hoặc Indeterminate | Không thực thi | Chưa có Permit cuối cùng |
| PDP trả Permit với obligation `mask_salary` mà PEP chưa hỗ trợ | Không trả dữ liệu chưa che | Nghĩa vụ bắt buộc chưa được thực thi |
| PDP timeout, cache từng Permit `role.grant` | Không cấp quyền | Action nhạy cảm không dùng Permit cũ |
| PDP trả Permit, nhưng tài liệu vừa chuyển sang `approved` | Không sửa, trả conflict/phản hồi phù hợp | Điều kiện ghi không còn hợp lệ |
| PDP replica v2 Permit, replica v3 Deny | Chặn khi không đáp ứng quy tắc phiên bản nhất quán | Không dùng kết quả tùy tiện |

### Câu hỏi kiểm tra hiểu biết

1. Tại sao `PDP timeout` không nên được ghi là `Deny vì user không có quyền`?
2. Nếu một PDP dự phòng trả Permit cho `D-1` trong khi request thực tế đang sửa `D-2`, PEP cần kiểm tra gì?
3. Vì sao cache key chỉ có `role=editor` là không đủ cho quyết định `document.update`?
4. Khi circuit breaker mở, có được tạm cho phép mọi request đã đăng nhập để giữ uptime không?
5. Nếu PEP có Permit hợp lệ nhưng không thể thực hiện nghĩa vụ che trường nhạy cảm, điều gì phải xảy ra?
6. Khi policy bundle local còn hiệu lực nhưng không lấy được owner/tenant hiện hành, có thể cho phép sửa tài liệu không?
7. Hai request được gửi gần nhau: một request thu hồi membership, một request cập nhật tài liệu. Vì sao kiểm tra quyền ở PEP trước lệnh SQL vẫn có thể chưa đủ?

**Gợi ý đối chiếu:**

1. Timeout là **lỗi đánh giá/vận chuyển**, khác một chính sách từ chối có cơ sở. Cả hai đều chặn thao tác, nhưng audit và cách xử lý phục hồi khác.
2. Đối chiếu actor/subject, action, resource, tenant, request ID, nguồn quyết định và thời hạn; sai một trường bắt buộc thì không dùng Permit.
3. Quyền phụ thuộc owner, tenant, trạng thái, ngữ cảnh và phiên bản policy; hai editor có thể không được sửa tài liệu của nhau.
4. **Không.** Breaker chỉ giảm tải và cho biết trạng thái dependency; hành động vẫn cần Permit hợp lệ hoặc phương án offline có chứng minh đúng policy.
5. Không phát dữ liệu chưa che; từ chối hoặc báo lỗi xử lý nghĩa vụ theo hợp đồng hệ thống.
6. Không nếu policy cần thuộc tính đó và không có nguồn tin cậy đủ mới; thiếu dữ liệu phải fail closed.
7. Điều kiện có thể thay đổi giữa *check* và *use*; cần transaction, lock, version hoặc kiểm tra lại trong thao tác ghi theo yêu cầu nhất quán.

## 11. Checklist kiểm thử sự cố PEP–PDP

Khi viết test tự động, đừng chỉ kiểm tra status code: phải xác nhận **không có thay đổi trái quyền**, không tạo job, không phát signed URL và không gửi side effect sau lỗi.

| Nhóm test | Cách tạo tình huống | Bất biến phải giữ |
| --- | --- | --- |
| Network | Chặn kết nối, DNS sai, TLS handshake lỗi | Không có action khi thiếu quyết định |
| Timeout | PDP treo hoặc trả kết quả sau deadline | PEP không chờ vô hạn và bỏ qua kết quả muộn |
| HTTP/gRPC failure | 500, 503, unavailable, reset connection | Không sinh Permit mặc định |
| Protocol | Thiếu effect, enum lạ, JSON sai, content quá lớn | Không thực thi dựa trên dữ liệu không hợp lệ |
| Scope | Trả Permit sai subject/action/resource/tenant/request ID | Không chấp nhận quyết định sai request |
| Expiry/policy version | Quyết định quá hạn hoặc phiên bản không được phép | Không tái sử dụng Permit cũ |
| PDP evaluation | Deny, NotApplicable, Indeterminate | Chỉ Permit cuối cùng được đi tiếp |
| Obligations | Permit đi kèm obligation không thể thực thi | Không rò dữ liệu hoặc bỏ qua nghĩa vụ |
| Retry/circuit breaker | Nhiều lỗi liên tiếp, retry storm | Retry có giới hạn; breaker mở vẫn chặn action |
| PIP/PAP | Thiếu membership, policy lệch replica | Không cho phép khi dữ liệu/policy không đáng tin |
| Cache & revocation | Permit cũ, membership/owner/status vừa đổi | Không vượt quy tắc độ mới/thu hồi đã định |
| Concurrency | Quyền đổi giữa lúc Permit và ghi | Transaction/condition tránh ghi trái quyền |
| Multi-tenant | Đổi ID sang tenant khác | Không trả nội dung, export hoặc sửa dữ liệu |
| Side effects | PDP timeout trước email/job/refund | Không gửi email, tạo job hoặc thanh toán trái quyền |
| Audit | Mô phỏng Deny và failure liên tiếp | Phân biệt reason, effect và execution outcome |

**Một bài kiểm thử quan trọng:** giả lập PDP trả một Permit hợp lệ cho `D-1`, sau đó trả chính response ấy cho request `D-2`. PEP phải **từ chối** và ghi `DECISION_SCOPE_MISMATCH`. Trường hợp này phát hiện lỗi tái sử dụng decision, nhầm cache key hoặc ghép response bất đồng bộ.

## 12. Ghi nhớ

**Failure giữa PEP và PDP là lúc hệ thống không nhận hoặc không thể tin vào quyết định phân quyền cần thiết.** PEP phải thực thi **deny by default / fail closed**: không mở quyền chỉ vì timeout, mất kết nối, lỗi policy, cache cũ hoặc response sai scope. Muốn duy trì khả dụng, hãy dùng timeout, retry có giới hạn, PDP dự phòng, policy bundle và cache theo **hợp đồng độ mới/thu hồi rõ ràng**, nhưng mọi phương án đều phải bảo vệ chủ thể, action, resource, tenant và ngữ cảnh. Phân biệt **Deny theo policy**, **lỗi đánh giá** và **kết quả thực thi**, ghi audit đúng bản chất, và kiểm thử rằng mọi trường hợp **không có Permit đáng tin đều không thể tạo tác dụng phụ trái phép**.
