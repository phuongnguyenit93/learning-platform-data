# Log deny decision: ghi nhận quyết định từ chối truy cập để kiểm toán và điều tra

Một API trả **403 Forbidden** khi thành viên không đủ quyền xóa tài liệu. Nếu hệ thống chỉ ghi `HTTP 403 /documents/123`, người vận hành khó trả lời: người nào gọi, thuộc tenant nào, hành động gì bị từ chối, chính sách nào đã quyết định, và liệu đây là thao tác nhầm hay một chuỗi thử vượt quyền. Ngược lại, nếu log toàn bộ request, access token và dữ liệu tài liệu, chính hệ thống ghi log lại trở thành điểm rò rỉ thông tin.

**Log deny decision** là ghi nhận có cấu trúc về một **quyết định phân quyền từ chối (DENY)** tại điểm server thực sự áp dụng chính sách. Bản ghi cần đủ dữ liệu để truy vết và kiểm thử, nhưng phải bảo vệ danh tính, bí mật, dữ liệu của tenant và sự tồn tại của tài nguyên nhạy cảm.

Bài thuộc chương **Logging** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Ta sẽ vận dụng subject–action–resource–context, RBAC, ABAC, quyền theo đối tượng và ranh giới tenant để thiết kế log phục vụ thực thi quyền, kiểm toán và phát hiện các lỗi như IDOR/BOLA.

## 1. Thế nào là một deny decision?

Một quyết định phân quyền được xem xét theo bốn thành phần:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| **Subject** | Chủ thể được xác thực đang yêu cầu quyền | `user-42`, `service-reporting` |
| **Action** | Thao tác thực sự muốn thực hiện | `document.read`, `document.delete` |
| **Resource** | Đối tượng chịu tác động | `document-137`, thuộc `tenant-A` |
| **Context** | Ngữ cảnh ảnh hưởng đến chính sách | Membership active, vai trò, trạng thái tài liệu, thời điểm |

Ví dụ chính sách:

- Một người dùng phải là **thành viên active** của tenant chứa tài liệu.
- Vai trò `reader` chỉ được đọc tài liệu có thể truy cập.
- `editor` được sửa bản nháp do mình sở hữu.
- `admin` được xóa tài liệu chưa bị khóa trong tenant.
- Thiếu điều kiện áp dụng thì **deny by default**.

Khi `reader` gọi `DELETE /tenants/A/documents/137`, điểm thực thi quyền (Policy Enforcement Point, **PEP**) nên chặn lệnh và ghi event cho quyết định `DENY`. Log giải thích *quyết định kiểm soát truy cập* đã xảy ra; không cần nhúng toàn bộ document hoặc dữ liệu đăng nhập.

**Phân biệt ba trường hợp quan trọng:**

| Trường hợp | Phân loại nội bộ | Phản hồi API điển hình | Ý nghĩa khi ghi log |
|---|---|---|---|
| Không có Bearer token hợp lệ | `authentication.failed` | **401** cùng `WWW-Authenticate` thích hợp | Chưa có chủ thể xác thực đáng tin; không tự gọi là phân quyền `DENY` |
| Token hợp lệ, policy không cho làm action | `authorization.decision` với `effect=DENY` | **403**, đôi khi **404** | Có quyết định phân quyền dựa trên chủ thể, action, resource, context |
| Policy engine/database không thể đánh giá an toàn | `authorization.evaluation_error` và kết quả thực thi từ chối | **403/404/503** tùy hợp đồng an toàn | **Fail closed**; phân biệt lỗi hạ tầng với việc không có role |

Một request có thể tạo nhiều event liên quan, chẳng hạn `authentication.failed` và request summary, nhưng đừng đếm lỗi xác thực là một quyết định policy đã đánh giá thành công. Với lỗi policy, trạng thái **thực thi bị chặn** có thể là DENY, song nguyên nhân cần ghi rõ `EVALUATION_ERROR`, không giả thành `ROLE_MISSING`.

## 2. Ghi ở đâu trong luồng thực thi?

Nên ghi log ở điểm server **có thể xác nhận kết quả thực thi**. Policy Decision Point (**PDP**) là nơi đưa ra phán đoán allow/deny; PEP là nơi buộc request tuân theo phán đoán đó.

~~~mermaid
flowchart TD
    A[Request đến API] --> B[Authentication]
    B -->|Credential không hợp lệ| C[401 + authentication.failed]
    B -->|Đã xác thực| D[PEP xác định action và resource]
    D --> E[PDP đánh giá RBAC / ABAC / tenant]
    E -->|ALLOW| F[Tiếp tục nghiệp vụ]
    E -->|DENY| G[PEP chặn thao tác]
    E -->|Không đánh giá được| H[PEP fail closed]
    G --> I[Ghi authorization.decision]
    H --> J[Ghi authorization.evaluation_error]
    I --> K[403 hoặc 404 theo chính sách]
    J --> L[Phản hồi an toàn]
~~~

Trong kiến trúc microservices, gateway có thể kiểm tra xác thực và quyền chức năng, còn service hoặc repository phải kiểm tra thêm quyền **cấp đối tượng và tenant**. Cần quan sát được điểm ra quyết định cuối cùng; chỉ ghi một câu “user authenticated” ở gateway sẽ bỏ sót IDOR/BOLA trong service.

Hai cách tổ chức thường gặp:

1. **PEP ghi event chính:** PEP biết yêu cầu nào thực sự bị chặn và có thể ghi `httpStatus`, endpoint, `decisionId`, `requestId`. PDP trả về `effect`, `reasonCode`, `policyId` / `policyVersion`.
2. **PDP ghi sự kiện chi tiết, PEP ghi kết quả thực thi:** cả hai dùng cùng `decisionId` / `traceId`, có trường `eventType` rõ ràng để không bị đếm là hai lần từ chối độc lập.

Với thao tác SQL `UPDATE ... WHERE tenant_id = ... AND owner_id = ...`, kết quả 0 dòng cập nhật có thể vì tài nguyên không tồn tại, không có quyền hoặc trạng thái đã đổi. **Không suy luận chắc chắn `TENANT_MISMATCH` chỉ từ `rowCount=0`.** Ghi `RESOURCE_NOT_VISIBLE_OR_NOT_FOUND` hoặc mã trung tính khi không có đủ bằng chứng; tuyệt đối không thêm truy vấn không có quyền chỉ để làm rõ nội dung log.

### Quyết định khác với HTTP status

Phản hồi **404** có thể che sự tồn tại của tài nguyên thuộc tenant khác, nhưng kiểm toán có quyền truy cập giới hạn vẫn cần biết kết quả nội bộ `DENY` nếu policy thực sự đã xác định điều đó. Ngược lại, 404 do tài nguyên không tồn tại **không tự động là deny decision**.

Các thao tác list/search thường lọc các hàng không được đọc ngay trong SQL. Không nhất thiết ghi một event DENY cho **mọi hàng bị loại**; số lượng quá lớn gây nhiễu và thậm chí giúp khám phá dữ liệu cấm. Có thể ghi sự kiện `list.read` cho quyết định sử dụng endpoint, cộng với số lượng kết quả được phép và các chỉ số tổng hợp an toàn. Chỉ ghi deny cấp đối tượng khi thực sự có một quyết định từ chối cụ thể cần kiểm toán.

## 3. Thiết kế bản ghi deny có cấu trúc

Một schema event ổn định giúp tìm kiếm, đối chiếu và phát hiện bất thường giữa các service. Ví dụ:

~~~json
{
  "schemaVersion": "1",
  "eventType": "authorization.decision",
  "eventId": "evt-9021",
  "timestamp": "2026-11-28T12:00:00.000Z",
  "requestId": "req-8ac4",
  "traceId": "trace-55d2",
  "decisionId": "dec-fba2",
  "service": "document-api",
  "enforcementPoint": "document.delete",
  "subject": {
    "type": "user",
    "id": "user-42"
  },
  "tenantId": "tenant-A",
  "action": "document.delete",
  "resource": {
    "type": "document",
    "id": "document-137"
  },
  "effect": "DENY",
  "reasonCode": "ROLE_INSUFFICIENT",
  "policyId": "tenant-document-policy",
  "policyVersion": "2026-11-28.1",
  "httpStatus": 403,
  "result": "blocked"
}
~~~

Các ID và thời điểm ở trên chỉ là dữ liệu minh họa. Schema thực tế nên chọn kiểu ID phù hợp và áp dụng biện pháp bảo vệ theo mức nhạy cảm.

| Nhóm trường | Gợi ý triển khai | Vì sao cần |
|---|---|---|
| **Event identity** | `eventId`, `timestamp` UTC, `schemaVersion` | Phát hiện trùng, sắp xếp và nâng cấp parser |
| **Correlation** | `requestId`, `traceId`, `decisionId` | Nối API gateway, service, PDP và audit |
| **Actor** | `subject.type`, `subject.id` đã xác minh | Phân tích các lượt từ chối của user/service |
| **Tenant** | Tenant đã xác minh hoặc tenant context được phép ghi | Phát hiện truy cập chéo tenant; giới hạn quyền xem log |
| **Operation** | `action`, `resource.type`, ID hoặc mã đại diện | Truy vết quyền theo đối tượng |
| **Policy** | `effect=DENY`, `reasonCode`, `policyId`, `policyVersion` | Biết chính sách nào được thực thi |
| **Enforcement** | `service`, `enforcementPoint`, `result=blocked`, `httpStatus` | Đối chiếu quyết định với kết quả API |
| **Optional context** | Authentication assurance level, role được kiểm chứng, request category | Chỉ ghi khi cần và được phân loại bảo mật |

**Không phải mọi trường đều luôn có.** Với request không xác thực, không có `subject.id` đáng tin. Với object ID ở tenant khác, chính **ID** có thể là dữ liệu nhạy cảm; tùy hệ thống có thể ghi HMAC/tokenized ID hoặc bỏ ID ở kho log có quyền rộng, trong khi giữ thông tin chi tiết tại kho audit hạn chế truy cập.

Không tự điền `tenantId` từ URL và trình bày như tenant đã được xác minh. Nếu cần bảo toàn giá trị do client yêu cầu, hãy lưu riêng `requestedTenantId` với độ tin cậy **untrusted** và kiểm tra quyền đọc log. Một trường `verifiedTenantId` chỉ xuất hiện khi server đã xác minh membership/ngữ cảnh tương ứng.

## 4. Reason code: đủ để điều tra, không dùng làm thông báo công khai

Nên định nghĩa reason code **hữu hạn, nhất quán và không phụ thuộc câu chữ**:

| `reasonCode` | Khi nào dùng | Điều kiện trước khi khẳng định |
|---|---|---|
| `ROLE_INSUFFICIENT` | Vai trò chưa đủ cho action | Server đã tra cứu role hiện tại, đáng tin cậy |
| `TENANT_ACCESS_DENIED` | Không có quyền trong tenant yêu cầu | Đã kiểm tra ranh giới tenant/membership |
| `OWNERSHIP_REQUIRED` | Chỉ owner của đối tượng mới được làm | Đã kiểm tra owner đáng tin cậy |
| `RESOURCE_STATE_RESTRICTED` | Tài nguyên ở trạng thái cấm action | Policy đã đọc trạng thái hợp lệ |
| `POLICY_DEFAULT_DENY` | Không rule nào cấp quyền | PDP trả về deny mặc định |
| `RESOURCE_NOT_VISIBLE_OR_NOT_FOUND` | Truy vấn có scope trả không có hàng | Không khẳng định tài nguyên có tồn tại |
| `EVALUATION_ERROR` | Thiếu dependency/dữ liệu cần để quyết định | Đánh dấu riêng lỗi đánh giá, thực thi vẫn chặn |

Không dùng `authentication.required` như một lý do phân quyền sau khi PDP chưa được gọi. Cũng không gán một mã `ROLE_INSUFFICIENT` nếu điều kiện thực tế là chính sách bị lỗi: sai phân loại sẽ dẫn điều tra và cảnh báo lệch hướng.

**Log riêng và response riêng:** client có thể chỉ nhận:

~~~http
HTTP/1.1 404 Not Found
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "detail": "Resource not found."
}
~~~

Kho audit có quyền hạn chế có thể lưu reason thực sự **nếu đã được xác định**. Không đưa `policyId`, danh sách group riêng tư, role của người khác, owner ID hay tenant không thuộc quyền vào body HTTP. Khi cần điều tra, gửi `requestId` công khai là đủ để nhân viên hỗ trợ được phân quyền tìm đúng event.

## 5. Ví dụ TypeScript: ghi deny tại điểm thực thi

Giả sử API tài liệu đã xác thực người gọi. Service gọi PDP để quyết định `document.delete`; `actor` lấy từ middleware xác thực, thuộc tính tài liệu lấy từ repository có kiểm soát. Ví dụ sau là **mã minh họa** cho trách nhiệm của PEP; các interface được ứng dụng tự triển khai.

~~~typescript
type Principal = { id: string; type: "user" | "service" };

type RequestContext = {
  actor: Principal;           // Chỉ tạo sau authentication thành công
  verifiedTenantId: string;   // Đã kiểm tra ngữ cảnh tenant phía server
  requestId: string;          // Do gateway/middleware đáng tin tạo
  traceId?: string;
};

type PolicyDecision =
  | { effect: "ALLOW"; policyId: string; policyVersion: string }
  | {
      effect: "DENY";
      reasonCode: string;
      policyId: string;
      policyVersion: string;
      maskAsNotFound: boolean;
    };

interface PolicyEngine {
  decide(input: {
    decisionId: string;
    actor: Principal;
    tenantId: string;
    action: "document.delete";
    resourceId: string;
  }): Promise<PolicyDecision>;
}

interface SecurityAudit {
  write(event: Record<string, unknown>): Promise<void>;
}

class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly publicCode: string
  ) {
    super(publicCode);
  }
}

async function authorizeDocumentDelete(
  ctx: RequestContext,
  documentId: string,
  policy: PolicyEngine,
  audit: SecurityAudit
): Promise<void> {
  const decisionId = createSecureEventId();
  let decision: PolicyDecision;
  let evaluationError = false;

  try {
    decision = await policy.decide({
      decisionId,
      actor: ctx.actor,
      tenantId: ctx.verifiedTenantId,
      action: "document.delete",
      resourceId: documentId
    });
  } catch {
    // Không cấp quyền khi policy engine không hoạt động.
    evaluationError = true;
    decision = {
      effect: "DENY",
      reasonCode: "EVALUATION_ERROR",
      policyId: "document-policy",
      policyVersion: "unknown",
      maskAsNotFound: true
    };
  }

  if (decision.effect === "ALLOW") return;

  const status = decision.maskAsNotFound ? 404 : 403;
  const event = {
    schemaVersion: "1",
    eventType: evaluationError
      ? "authorization.evaluation_error"
      : "authorization.decision",
    eventId: createSecureEventId(),
    decisionId,
    timestamp: new Date().toISOString(),
    requestId: ctx.requestId,
    traceId: ctx.traceId,
    subject: { type: ctx.actor.type, id: ctx.actor.id },
    verifiedTenantId: ctx.verifiedTenantId,
    action: "document.delete",
    resource: { type: "document", id: sanitizeOpaqueId(documentId) },
    effect: "DENY",
    reasonCode: decision.reasonCode,
    policyId: decision.policyId,
    policyVersion: decision.policyVersion,
    httpStatus: status,
    result: "blocked"
  };

  try {
    await audit.write(event);
  } catch {
    // Báo sự cố qua kênh giám sát độc lập; tuyệt đối không ALLOW.
    metrics.increment("security_audit_write_failed");
    // Với nghiệp vụ bắt buộc durable audit, cần thiết kế fail-closed
    // và có đường lưu dự phòng thay vì bỏ qua sự kiện.
  }

  throw new ApiError(
    status,
    status === 404 ? "NOT_FOUND" : "ACCESS_DENIED"
  );
}
~~~

Trong ví dụ, `createSecureEventId`, `sanitizeOpaqueId`, `metrics` là các tiện ích giả định. `sanitizeOpaqueId` phải kiểm tra định dạng/độ dài hoặc token hóa định danh, **không** sao chép nguyên văn chuỗi tùy ý do client đưa vào. Hàm `audit.write` cần dùng serializer JSON và kênh truy cập được kiểm soát, thay vì nối chuỗi tạo log.

Cách triển khai thực tế cần thêm các ràng buộc sau:

1. **Không cấp quyền do lỗi log:** nhánh xử lý exception của `audit.write` không được chuyển `DENY` thành `ALLOW`.
2. **Không làm sai phân loại:** lỗi PDP được ghi `authorization.evaluation_error`, không giả là role thiếu quyền.
3. **Ghi tại điểm chặn:** nếu quyết định `ALLOW` nhưng câu lệnh ghi thất bại vì quyền/vùng tenant trong database, phải có cơ chế ghi nhận kết quả thực thi thực tế; không ghi sai `ALLOW executed`.
4. **Tái kiểm tra khi cần:** xác nhận quyền trước khi ghi phải được phối hợp với transaction, ràng buộc SQL hoặc khóa/version để chống thay đổi đồng thời (TOCTOU).
5. **Không tiết lộ resource:** khi trả 404 theo chính sách, chỉ đưa thông tin an toàn đến client; log chi tiết phải được phân quyền riêng.

Ví dụ trên ưu tiên minh họa **quyết định và cách ghi DENY**. Đối với tác vụ có yêu cầu pháp lý hoặc nghiệp vụ **audit phải bền vững**, không thể chỉ `catch` rồi tiếp tục hoạt động bình thường: phải thiết kế đường ghi được bảo đảm, giám sát mất event và chính sách phản ứng khi kho audit không khả dụng.

## 6. Giữ log hữu ích mà không làm lộ bí mật

Security log thường có người đọc, công cụ tìm kiếm, môi trường lưu trữ và vòng đời khác với database nghiệp vụ. Cần coi log là **dữ liệu nhạy cảm có kiểm soát**.

| Không nên ghi trực tiếp | Lý do | Thay thế phù hợp |
|---|---|---|
| Header `Authorization`, access/refresh token, cookie, OTP | Có thể bị dùng lại để chiếm phiên | Chỉ ghi credential scheme hoặc mã lỗi đã chuẩn hóa |
| Mật khẩu, khóa API, private key, secret của step-up | Tiết lộ khả năng xác thực | Chỉ ghi trạng thái xác thực, mức assurance khi cần |
| Toàn bộ request body hoặc response tài liệu | Dữ liệu cá nhân/kinh doanh dễ bị nhân bản vào log | `action`, loại resource, ID được bảo vệ, reason code |
| SQL raw, connection string hoặc ORM dump | Chứa token, điều kiện dữ liệu và giá trị bí mật | Tên operation/query template ổn định |
| Role/group/owner của đối tượng ngoài quyền người gọi đưa vào response | Tiết lộ thông tin gián tiếp | Reason code generic phía client |
| IP/User-Agent không chuẩn hóa và không giới hạn | PII, log injection, độ dài không kiểm soát | Lọc/chuẩn hóa, áp dụng chính sách bảo vệ và giữ tối thiểu |

**Đặc biệt lưu ý log injection:** các trường như `documentId`, URL, User-Agent, tên người dùng và tên file có thể chứa ký tự xuống dòng hoặc chuỗi giả dạng một log khác. Dùng định dạng JSON có escape, schema validation, giới hạn độ dài và không ghép những trường không tin cậy thành câu log tự do.

Không nên mặc định “hash tất cả ID” là vô hại. Hash thuần với miền giá trị nhỏ dễ bị đoán; nếu cần đối chiếu mà không lưu ID thật, có thể dùng **HMAC/tokenization bằng khóa được quản lý riêng** và chính sách luân chuyển phù hợp. Chỉ áp dụng khi cần và đánh giá nguy cơ tái định danh.

Giới hạn quyền đọc event theo **vai trò và tenant**. Một admin của tenant A không mặc nhiên có quyền xem audit có ID tài nguyên của tenant B. Cân nhắc kho audit bảo mật tách với log vận hành, mã hóa khi truyền/lưu trữ, chính sách retention, masking khi xuất dữ liệu và cơ chế xóa theo chính sách pháp lý phù hợp.

## 7. Khi nào cần ghi đồng bộ và đảm bảo bền vững?

Một quyết định DENY có thể xuất hiện với tần suất cao, đặc biệt khi có bot quét ID. Nếu mỗi request phải đồng bộ chờ hệ thống log từ xa, dịch vụ dễ bị ảnh hưởng bởi nghẽn log. Nhưng nếu ghi hoàn toàn best-effort, các sự kiện quan trọng có thể mất khi sự cố xảy ra.

Một số mô hình phổ biến:

| Mô hình | Ưu điểm | Hạn chế / cách bù |
|---|---|---|
| Ghi sự kiện JSON vào stdout của service | Dễ tích hợp agent thu thập | Có thể mất trước khi agent chuyển đi; không tự bảo đảm durable |
| Hàng đợi nội bộ có giới hạn | Tách độ trễ API khỏi đầu ra log | Quá tải hoặc crash có thể làm mất event; đo drop rate |
| Broker bền vững / security event pipeline | Có retry và kiểm soát tiêu thụ | Cần chống gửi trùng, giám sát backlog và khả năng sự cố |
| Kho audit chuyên dụng, append-only | Dễ bảo toàn lịch sử, kiểm soát sửa/xóa | Chi phí và vận hành cao hơn |
| Transactional outbox cho thay đổi dữ liệu | Có thể commit nghiệp vụ và event cùng DB transaction | Consumer có thể nhận trùng, phải idempotent |

Với một request **bị từ chối**, server thường không ghi thay đổi nghiệp vụ, nhưng vẫn có thể cần một event audit độc lập. Với hành động rủi ro cao **được phép thực thi**, nếu yêu cầu audit cùng giao dịch, có thể lưu event/outbox với cập nhật chính trong một transaction.

**Không để việc ghi log thành lý do cấp quyền.** Nếu cơ chế log gặp sự cố và hệ thống bắt buộc audit bền vững cho thao tác quan trọng, cần thiết kế chính sách fail closed/đường lưu dự phòng trước khi triển khai. Với request bị deny, phải tiếp tục chặn truy cập dù log thất bại, đồng thời tạo metric và cảnh báo về khoảng trống kiểm toán.

Những thuộc tính vận hành cần quan sát: số event nhận, số event không chuyển được, thời gian trễ của pipeline, tỉ lệ drop, số lần retry, thời gian tồn đọng và khả năng đọc event phục vụ điều tra. Timestamp từ server đáng tin cậy và `decisionId` hỗ trợ đối chiếu khi các service có độ trễ khác nhau.

## 8. Phát hiện bất thường từ deny log

Log có cấu trúc giúp phát hiện các mẫu thường gặp:

- **Một actor gọi nhiều resourceId lạ trong thời gian ngắn:** có thể là thăm dò IDOR/BOLA; cần kết hợp tín hiệu, không tự động kết luận tấn công.
- **Một actor bị từ chối liên tiếp ở nhiều tenant:** có thể là truy cập chéo tenant, client cấu hình sai hoặc hành vi dò quyền.
- **Tỷ lệ `ROLE_INSUFFICIENT` tăng sau triển khai:** có thể policy mới áp dụng sai cho người dùng hợp lệ.
- **`EVALUATION_ERROR` tăng:** sự cố policy engine, dữ liệu membership hoặc kết nối DB.
- **Có `effect=DENY` nhưng API trả thành công:** khả năng PEP không cưỡng chế quyết định hoặc log bị gắn sai; cần điều tra ưu tiên.
- **Đột biến lỗi `authentication.failed` hoặc token hết hạn:** cần xem xét cấu hình xác thực, refresh logic và hành vi bất thường.

Phân biệt **cảnh báo theo rủi ro** với **lưu audit chính xác**. Có thể lấy mẫu log debug hoặc giới hạn các sự kiện lặp trong telemetry tổng hợp để bảo vệ dung lượng, nhưng đừng âm thầm lấy mẫu bỏ mất các event mà quy định kiểm toán yêu cầu ghi đầy đủ. Với các event cần chống gửi trùng, dùng `eventId` / `decisionId` để deduplicate ở nơi tiêu thụ; không làm mất khả năng xác minh số lần yêu cầu thực tế.

Không đưa giá trị resourceId hoặc actorId có độ phân mảnh cao vào nhãn metric Prometheus hay tên metric động; điều đó gây bùng nổ cardinality. Dùng nhãn có phạm vi nhỏ như `action`, `service`, `reasonCategory`, `status` và giữ ID chi tiết trong log bảo mật.

## 9. Các lỗi triển khai và cách phòng tránh

| Lỗi phổ biến | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ log `403` và URL | Không biết ai, action hay policy nào bị từ chối | Ghi event có chủ thể, action, loại resource, reason, policy/version |
| Ghi role từ client gửi trong body | Audit sai, có thể hỗ trợ giả mạo | Chỉ ghi thuộc tính đã được server xác minh |
| Ghi nguyên token và payload | Log thành nơi lưu bí mật | Schema allowlist, loại secrets và dữ liệu nhạy cảm |
| Ghi “document B tồn tại nhưng khác tenant” ra body | Lộ sự tồn tại tài nguyên | Che bằng 404 khi phù hợp, giữ reason chi tiết trong audit bảo vệ |
| Lưu `TENANT_MISMATCH` khi SELECT có scope trả 0 hàng | Khẳng định điều chưa được chứng minh | Dùng reason trung tính, không bypass scope để kiểm tra |
| PDP và PEP cùng ghi deny không có `decisionId` | Double counting, cảnh báo sai | Correlate/định nghĩa eventType và nguồn sự thật |
| Chỉ log ở API gateway | Mất deny ở service, repository hoặc background job | Instrument các PEP thực sự bảo vệ action |
| Policy engine lỗi rồi fallback `ALLOW` | Vượt quyền khi dependency gặp sự cố | Fail closed, log evaluation error riêng |
| Logger exception làm crash không có kiểm soát | DoS hoặc mất khả năng quan sát | Circuit breaker/queue và chính sách audit failure rõ ràng |
| Logger exception bị nuốt mà không có metric | Mất audit âm thầm | Theo dõi write failure, drop, backlog và cảnh báo |
| Log text ghép giá trị tự do | Log injection, làm sai parser | JSON serializer, escaping, giới hạn độ dài |
| Kho log dùng chung mọi tenant | Rò rỉ dữ liệu chéo tenant qua công cụ quan sát | Phân quyền truy cập log theo vai trò/tenant và mục đích |

## 10. Ma trận kiểm thử: log deny decision

Tạo ít nhất hai tenant (A và B), các user với vai trò reader/editor/admin, tài liệu public nội tenant và private, một tài liệu không tồn tại, cùng cách tạo lỗi policy engine. Kiểm tra **cả HTTP response và event log**, không chỉ kết quả của hàm `policy.evaluate`.

| Kịch bản | HTTP / thực thi mong đợi | Event mong đợi |
|---|---|---|
| Không có credential | 401; không cho truy cập | `authentication.failed`, không gán principal tùy ý |
| Token sai chữ ký | 401 | `authentication.failed`, không ghi raw token |
| Reader A cố xóa tài liệu A | 403; không xóa | DENY, action `document.delete`, reason `ROLE_INSUFFICIENT` |
| Editor A sửa bản nháp không sở hữu | 403 hoặc 404 theo chính sách | DENY, reason `OWNERSHIP_REQUIRED` nếu đã xác minh owner |
| Admin A truy cập tài liệu riêng của B | 404 theo chính sách giấu tài nguyên | Chặn truy cập; reason chỉ chi tiết khi đã có bằng chứng an toàn |
| User đã bị thu hồi membership A | 403 hoặc 404 | DENY đúng membership hiện tại, không dùng role cache cũ |
| Document ID hoàn toàn không tồn tại | 404 | Not found hoặc reason trung tính; không bịa deny cross-tenant |
| PDP bị timeout | Từ chối an toàn; không thực thi | `authorization.evaluation_error`, `EVALUATION_ERROR` |
| Policy trả DENY nhưng client thay status/role trong body | Vẫn bị chặn | Event dùng principal và policy từ server, không dùng role client khai |
| Log collector không khả dụng | Request deny vẫn bị chặn | Báo audit write failure / backlog qua kênh giám sát |
| Hai PEP ghi event cho một decision | Không thay kết quả cấp quyền | Có `decisionId` và eventType để phân biệt/deduplicate |
| URL, ID hoặc User-Agent có ký tự xuống dòng | Không gây log injection | JSON escape, schema validation, dữ liệu đã được giới hạn |
| API trả 404 để giấu resource khác tenant | Body không chứa owner/tenant B | Event chi tiết chỉ có trong kho log được phân quyền |

Ngoài các kiểm thử chức năng, cần chạy kiểm tra tích hợp với log collector thực tế hoặc test sink:

1. **Schema:** tên trường, kiểu dữ liệu, timestamp, `eventId`, `decisionId`, `reasonCode`, `policyVersion` nhất quán giữa các service.
2. **Correlation:** tìm request bị deny theo `requestId` và trace mà không tiết lộ dữ liệu từ tenant khác.
3. **Data minimization:** không xuất hiện secret, token, cookie, OTP, request body bí mật trong log, lỗi, tracing hoặc retry queue.
4. **Race/concurrency:** thu hồi role trong lúc request đang xử lý không khiến event khẳng định sai quyết định đã thực thi.
5. **Bảo mật kho log:** chỉ vai trò được cấp phép xem event chi tiết; nhà quản trị tenant A không xem được dữ liệu mật của B.
6. **Độ bền:** thử collector tắt, hàng đợi đầy, restart service, retry và gửi trùng; xác minh chính sách chống mất/đếm trùng đã chọn.
7. **Đối chiếu event và thực thi:** không có chuỗi nào mà PEP ghi `effect=DENY` cho cùng thao tác nhưng hành động ghi dữ liệu vẫn diễn ra thành công.

## 11. Checklist trước khi đưa vào vận hành

- [ ] Định nghĩa rõ `authentication.failed`, `authorization.decision=DENY` và `authorization.evaluation_error`.
- [ ] Ghi tại PEP thực sự chặn action, nối được với PDP bằng `decisionId` / `requestId`.
- [ ] Chỉ dùng subject, tenant, role, policy và resource metadata **đã xác minh**; ghi tách input untrusted nếu thật sự cần.
- [ ] Sử dụng schema JSON, reason code ổn định, policy/version, timestamp UTC và mã kết quả thực thi.
- [ ] Không ghi secret; giới hạn và escape field do client có thể điều khiển; phân quyền xem log.
- [ ] 403/404 phía client không lộ điều kiện policy hoặc sự tồn tại của tài nguyên.
- [ ] Policy evaluation error thất bại an toàn; lỗi ghi audit không làm DENY biến thành ALLOW.
- [ ] Có chính sách retention, độ bền event, đo lường mất event và cảnh báo truy cập bất thường.
- [ ] Kiểm thử đầy đủ đường API, repository, background job, truy cập chéo tenant và trường hợp concurrent.

### Tự kiểm tra

1. Một request nhận 401 do token hết hạn có nên ghi `authorization.decision=DENY` không? Vì sao?
2. Với query có tenant scope trả 0 dòng, có đủ cơ sở để log `TENANT_MISMATCH` không?
3. API trả 404 thay vì 403 để che sự tồn tại của tài liệu; log nội bộ cần xử lý thế nào để vẫn điều tra được mà không làm lộ tài liệu?
4. Nếu policy engine timeout, sự khác nhau giữa `POLICY_DEFAULT_DENY` và `EVALUATION_ERROR` là gì?
5. Tại sao logger hoặc pipeline audit gặp lỗi không được khiến request vốn bị deny trở thành allow? Khi nào cần cơ chế lưu bền vững hơn best-effort?
6. Một request tạo hai event từ gateway và service thì phải liên kết chúng thế nào để không hiểu nhầm thành hai lần từ chối?

**Kết luận:** Log deny decision có giá trị khi cho biết **quyết định nào đã được thực thi, đối với chủ thể–hành động–tài nguyên–ngữ cảnh nào, dựa trên policy nào**, đồng thời không tạo thêm kênh rò rỉ thông tin. Dữ liệu log phải đủ đáng tin để phục vụ kiểm toán và phát hiện lỗi phân quyền, và việc ghi log phải nhất quán với kết quả chặn truy cập tại server.
