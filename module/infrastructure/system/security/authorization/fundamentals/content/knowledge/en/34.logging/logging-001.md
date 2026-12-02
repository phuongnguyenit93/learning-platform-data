# Log permit decision: Ghi nhận quyết định cho phép truy cập

## 1. Bối cảnh và mục tiêu

Trong chương **Logging** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, **Log permit decision** là việc ghi nhận một quyết định phân quyền **PERMIT** (cho phép) để biết chủ thể nào đã được cho phép thực hiện hành động gì, đối với tài nguyên nào, trong ngữ cảnh nào và dựa trên chính sách nào.

Một quyết định cho phép không đơn thuần là “HTTP 200” hoặc “đăng nhập thành công”. Chẳng hạn, Alice đã xác thực, có vai trò Analyst trong tenant A và được chia sẻ báo cáo R17. Backend cho Alice chạy báo cáo với phạm vi dữ liệu của phòng ban D1. Log hữu ích phải thể hiện quyết định **report:run → PERMIT** trên R17, kèm ranh giới tenant và chính sách áp dụng. Log này không nên chứa các dòng dữ liệu bán hàng được trả về hoặc access token của Alice.

Mục đích của việc ghi log quyết định PERMIT là hỗ trợ **kiểm toán, điều tra sự cố, phát hiện hành vi bất thường, xác nhận chính sách hoạt động như dự kiến và phân tích tác động khi thay đổi quyền**. Việc ghi log không thay thế kiểm tra quyền ở server, và một sự kiện PERMIT trong quá khứ không tự tạo ra quyền truy cập cho request hiện tại.

Bài học liên hệ trực tiếp với mô hình **subject – action – resource – context**, ranh giới giữa authentication và authorization, RBAC, ABAC, quyền cấp đối tượng, phân tách tenant, thực thi ở server và kiểm thử các lỗ hổng truy cập.

Sau khi học, bạn có thể:

1. Xác định sự kiện nào là **quyết định PERMIT**, sự kiện nào là **hành động thực tế hoàn tất**.
2. Thiết kế schema log đủ để truy vết quyết định mà không ghi lộ dữ liệu nhạy cảm.
3. Đặt điểm ghi log phù hợp ở PDP, PEP, service, API và background job.
4. Liên kết PERMIT với policy version, phạm vi dữ liệu được cấp và request/trace ID.
5. Lựa chọn mức độ chi tiết, thời hạn lưu, cách bảo vệ và phương án xử lý khi log/audit không khả dụng.
6. Kiểm thử để phát hiện quyết định cho phép sai, log thiếu và lệch nhau giữa quyết định với thực thi.

## 2. PERMIT là kết quả chính sách, không phải kết quả nghiệp vụ

Khi nhận request, ứng dụng thường trải qua các bước:

1. **Authentication:** xác minh danh tính hoặc thông tin phiên.
2. **Authorization:** kiểm tra quyền theo subject, action, resource và context.
3. **Enforcement:** áp dụng quyết định cùng mọi giới hạn dòng/cột, tenant, điều kiện hoặc nghĩa vụ bổ sung.
4. **Execution:** thực thi hành động như đọc báo cáo, sửa tài nguyên, tạo export.
5. **Result:** trả response hoặc kết quả của job.

Một quyết định **PERMIT** ở bước 2 có nghĩa là **chính sách cho phép trong ngữ cảnh được đánh giá**. Nó không đảm bảo bước 4 đã thành công: database có thể timeout, đối tượng có thể đổi trạng thái, hoặc một bước kiểm tra bổ sung có thể từ chối trước khi commit.

| Sự kiện | Câu trả lời | Ví dụ | Có nên dùng thay log PERMIT? |
| --- | --- | --- | --- |
| **Authentication success** | Ai đã xác thực? | Alice đăng nhập với MFA | Không; chưa chứng minh quyền trên R17 |
| **Authorization decision: PERMIT** | Chính sách có cho hành động cụ thể trên tài nguyên này không? | Alice được phép chạy R17 trong tenant A | Đây là sự kiện cần ghi |
| **Authorization decision: DENY** | Chính sách từ chối điều gì? | Bob không được tải R17 | Khác PERMIT nhưng cũng quan trọng |
| **Action started** | Backend đã bắt đầu thực thi chưa? | Query report được gửi tới database | Không; có thể chỉ là trạng thái thực thi |
| **Action succeeded** | Thao tác có hoàn tất? | Tệp báo cáo được tạo thành công | Bổ sung cho PERMIT, không thay thế |
| **Action failed** | Vì sao thao tác thất bại? | Database timeout dù policy cho phép | Không có nghĩa quyết định PERMIT sai |

Ví dụ:

~~~text
10:00:00.110  AUTHENTICATION_SUCCESS  Alice
10:00:00.116  AUTHORIZATION_DECISION PERMIT  report:export  R17
10:00:00.120  EXPORT_JOB_CREATED  job-924
10:00:02.800  EXPORT_JOB_FAILED  DATA_SOURCE_UNAVAILABLE
~~~

Nhật ký này chứng minh quyền export đã được cấp tại thời điểm đánh giá, nhưng **không chứng minh file đã được xuất thành công**. Vì vậy, không chỉ dựa vào mã HTTP, số lượng response 200 hoặc log “request completed” để suy ra số lần được cấp quyền.

## 3. Ghi log PERMIT để trả lời những câu hỏi nào?

Một sự kiện PERMIT có giá trị khi hỗ trợ các câu hỏi điều tra cụ thể:

- **Ai?** Chủ thể là người dùng, service identity hay tài khoản được ủy quyền? Ai là người khởi tạo trong trường hợp impersonation hoặc delegation?
- **Đã được cho phép làm gì?** Action chuẩn hóa như invoice:read, report:export, role:grant, policy:update.
- **Trên tài nguyên nào?** Resource type, resource ID, tenant sở hữu và nếu cần, phiên bản của tài nguyên.
- **Trong ngữ cảnh nào?** Tenant đang hoạt động, loại kênh (API/job), mức độ nhạy cảm, điều kiện được policy sử dụng.
- **Vì sao được phép?** Policy ID, version, rule hoặc reason code ổn định, không nhất thiết phải ghi toàn bộ nội dung policy.
- **Có giới hạn gì?** Quyền đọc trường nào, phạm vi phòng ban nào, nghĩa vụ step-up/phê duyệt nào đã đáp ứng?
- **Kết quả sau đó?** Request ID, operation ID, job ID hoặc trace ID liên kết với sự kiện thực thi.
- **Khi nào?** Thời gian phát sinh quyết định và thời gian hệ thống ghi nhận, đủ để đối chiếu.

### Tình huống nhiều tenant

Alice thuộc tenant A, còn Bob thuộc tenant B. Hai người có cùng role Analyst nhưng phạm vi dữ liệu khác nhau. Nếu chỉ log:

~~~text
user=alice action=report:run decision=PERMIT
~~~

thì rất khó biết Alice được phép xem báo cáo nào và ranh giới dữ liệu có được giữ đúng hay không. Một bản ghi tốt hơn cần bổ sung tenant, resource, policy version và dấu vết phạm vi dữ liệu được cấp, nhưng **không ghi toàn bộ dữ liệu kết quả báo cáo**.

## 4. PDP, PEP và các điểm ghi log

**Policy Decision Point (PDP)** tính quyết định; **Policy Enforcement Point (PEP)** áp dụng quyết định. Trong một monolith, hai phần có thể cùng process; trong microservices, PDP có thể là dịch vụ riêng. Thiết kế log phải phản ánh được sự khác nhau này.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as PEP / API Service
    participant D as PDP / Policy Engine
    participant R as Resource Store
    participant L as Log / Audit Sink

    C->>P: Request action + resource ID
    P->>P: Authenticate, resolve trusted principal/tenant
    P->>R: Load resource within tenant/scope
    P->>D: Evaluate subject, action, resource, context
    D-->>P: PERMIT + scope + policyVersion + decisionId
    P->>P: Validate obligations and enforce scope
    P->>L: AUTHORIZATION_DECISION(PERMIT)
    P->>R: Execute with permitted data scope
    R-->>P: Result
    P->>L: ACTION_SUCCEEDED / ACTION_FAILED
    P-->>C: Response
~~~

### Nên ghi log tại đâu?

| Vị trí | Ưu điểm | Điểm cần lưu ý |
| --- | --- | --- |
| **PDP** | Biết chính sách/rule nào đưa ra PERMIT | Chưa chắc PEP đã nhận hoặc dùng kết quả |
| **PEP / authorization service** | Biết quyết định đã được áp dụng cho request nào | Phải chứng minh các nghĩa vụ/scope thực sự được enforcement |
| **Business service** | Gắn với thao tác và kết quả cụ thể | Nếu chỉ log sau khi xử lý thành công sẽ bỏ sót PERMIT dẫn tới lỗi nghiệp vụ |
| **Database/RLS audit** | Có thể quan sát truy cập dữ liệu ở tầng thấp | Khó liên kết người dùng cuối nếu dùng chung service account |
| **Background worker** | Theo dõi quyết định ở lúc job thực thi | Cần lưu actor/tenant và policy context đáng tin cậy |

Đối với hệ thống quan trọng, **decision ID và correlation ID** giúp liên kết log PDP với log PEP và hành động nghiệp vụ. Nếu cả PDP và PEP ghi PERMIT, cần gắn **eventSource** hoặc **decisionId** để tránh đếm nhầm thành hai lần cấp quyền khác nhau.

**Không có bất biến rằng cứ ghi PERMIT ở PDP là dữ liệu đã được trả.** Cần event riêng phản ánh PEP thực thi và operation hoàn tất khi mục tiêu điều tra yêu cầu.

## 5. Thiết kế schema sự kiện PERMIT

Một schema nên đủ ổn định để tìm kiếm và đối soát tự động, nhưng chỉ ghi dữ liệu thực sự cần cho vận hành và kiểm toán.

| Trường gợi ý | Ý nghĩa | Nguồn tin cậy |
| --- | --- | --- |
| **eventType / eventVersion** | Loại và phiên bản schema | Thành phần log của backend |
| **eventId** | ID duy nhất cho bản ghi | Backend / audit service |
| **decisionId** | ID của lần đánh giá quyền | PDP hoặc authorization service |
| **requestId / traceId** | Liên kết các bước trong request | Middleware tracing tin cậy |
| **occurredAt** | Thời điểm quyết định | Clock của thành phần xử lý |
| **actorId / principalType** | Chủ thể được đánh giá | Principal đã xác thực |
| **tenantId** | Tenant hiện hành, đã xác minh quyền sử dụng | Context tin cậy phía server |
| **action** | Tên action chuẩn hóa | Server / policy vocabulary |
| **resourceType / resourceId** | Loại và định danh đối tượng | Resource được tải và đối chiếu tenant |
| **decision** | PERMIT | Kết quả policy đã kiểm tra hợp lệ |
| **reasonCode** | Mã lý do hoặc loại rule | Policy engine, không dùng câu lỗi tùy ý |
| **policyId / policyVersion** | Chính sách đưa ra quyết định | Kho quản lý policy |
| **scopeRef / scopeFingerprint** | Tham chiếu hoặc dấu vân tay phạm vi được phép | Effective scope do PDP/PEP tính |
| **obligationsSatisfied** | Nghĩa vụ như step-up/approval đã đáp ứng | Enforcement layer |
| **channel / serviceName** | API, job, message, dịch vụ phát sinh | Runtime backend |
| **outcomeRef** | Liên kết kết quả thực thi nếu có | Operation/job layer |

Đây là bộ trường tham khảo; hệ thống có thể tối giản với truy cập thông thường và mở rộng ở hành động nhạy cảm. Mọi trường đưa vào log nên có **data classification, người được phép đọc và thời hạn lưu**.

### Ví dụ sự kiện JSON an toàn

~~~json
{
  "eventType": "AUTHORIZATION_DECISION",
  "eventVersion": 1,
  "eventId": "evt-demo-540",
  "decisionId": "dec-demo-122",
  "requestId": "req-demo-8a0",
  "occurredAt": "2026-11-28T09:30:00Z",
  "serviceName": "report-api",
  "principalType": "user",
  "actorId": "user-84",
  "tenantId": "tenant-a",
  "action": "report:run",
  "resourceType": "report",
  "resourceId": "report-r17",
  "decision": "PERMIT",
  "reasonCode": "REPORT_ACL_AND_DATA_SCOPE_GRANTED",
  "policyId": "report-access-policy",
  "policyVersion": "v12",
  "scopeFingerprint": "scope-digest-demo",
  "obligationsSatisfied": [],
  "channel": "api"
}
~~~

Trong hệ thống thực tế, **scopeFingerprint** có thể là HMAC hoặc mã tham chiếu tới scope đã được bảo vệ. Không ghi hash không khóa của thông tin dễ đoán rồi mặc định coi đó là đã ẩn danh. Ví dụ này dùng ID giả, không chứa mật khẩu, token, query raw hoặc dữ liệu cá nhân từ báo cáo.

### Dữ liệu tuyệt đối cần cân nhắc trước khi log

Không ghi nguyên văn các giá trị sau vào authorization decision log nếu không có lý do kiểm toán hợp lệ và biện pháp bảo vệ chuyên biệt:

- Access token, refresh token, session cookie, authorization header, API key, mật khẩu, OTP, WebAuthn secret.
- Raw request/response body có dữ liệu cá nhân, hồ sơ y tế, số tài khoản hoặc nội dung báo cáo.
- Toàn bộ query SQL kèm tham số nhạy cảm hoặc toàn bộ tập kết quả.
- Full policy evaluation trace chứa bí mật/thuộc tính nhạy cảm; danh sách nhóm, quyền nội bộ không cần thiết.
- Dữ liệu do người dùng kiểm soát có thể chèn ký tự xuống dòng, giả định dạng log hoặc nội dung tấn công.

Nếu cần lưu thuộc tính ngữ cảnh rủi ro, ưu tiên mã chuẩn hóa như **assurance=phishing-resistant**, **riskTier=high**, **dataClass=restricted** thay vì lưu toàn bộ đặc điểm thiết bị hoặc danh tính phụ.

## 6. Ghi PERMIT với giới hạn dữ liệu thực tế

Một quyết định cho phép có thể kèm các **obligations** hoặc giới hạn:

~~~text
subject: user-84 / tenant-a / role=analyst
action: report:run
resource: report-r17 / tenant-a
decision: PERMIT
effectiveDataScope: department D1, D2 (đã được policy kiểm tra)
visibleFields: date, department, totalRevenue
excludedFields: customerEmail, personalPhone
~~~

Trong trường hợp này, log chung **PERMIT** mà không biết đã áp dụng giới hạn dữ liệu sẽ khó giải thích vì sao hệ thống trả một kết quả nhất định. Nhưng **ghi nguyên danh sách mọi dòng dữ liệu được phép đọc** có thể làm log thành bản sao dữ liệu nhạy cảm.

Cách thiết kế thường là:

1. **Decision event** ghi mã chính sách, phạm vi tối thiểu hoặc fingerprint của phạm vi.
2. **Enforcement event** ghi rằng query builder/serializer đã áp dụng phạm vi, số lượng dòng kết quả nếu phù hợp và mã phạm vi tương ứng.
3. **Access/result event** ghi loại thao tác, kết quả và operation ID, tránh ghi toàn bộ dữ liệu.

Nếu người dùng được cấp **report:view** thì chưa chắc có **report:export**; mỗi action cần decision riêng. Nếu báo cáo được chia sẻ cho Alice nhưng dữ liệu thuộc tenant B, điều kiện tenant phải từ chối, chứ log PERMIT dựa duy nhất vào ACL báo cáo.

### Tại sao ghi scope ảnh hưởng bảo mật?

Giả sử hai người cùng vai trò Analyst chạy một báo cáo nhưng có quyền xem các phòng ban khác nhau. Nếu event chỉ ghi **role=Analyst** và PERMIT, người điều tra có thể hiểu sai rằng cả hai được cấp quyền đọc tất cả phòng ban. Ghi **effective scope đã được thực thi** giúp phân biệt giữa quyền chức năng và quyền dữ liệu theo hàng/cột.

## 7. Ví dụ TypeScript: kiểm tra quyền và phát sự kiện PERMIT

Ví dụ sau trình bày một luồng backend rút gọn. Các interface và repository là thành phần minh họa; triển khai thực tế cần thêm cơ chế bảo vệ dữ liệu, chống cạnh tranh và tuân thủ hợp đồng policy.

~~~typescript
type Principal = {
  userId: string;
  tenantId: string;
  principalType: "user" | "service";
};

type Report = {
  id: string;
  tenantId: string;
  version: number;
};

type Permit = {
  kind: "PERMIT";
  decisionId: string;
  policyId: string;
  policyVersion: string;
  reasonCode: string;
  effectiveScope: {
    departmentIds: string[];
    visibleFields: string[];
  };
};

type Decision =
  | Permit
  | { kind: "DENY"; decisionId: string; reasonCode: string }
  | { kind: "INDETERMINATE"; reasonCode: string };

async function runReport(
  actor: Principal,
  reportId: string,
  requestId: string
) {
  // Đối tượng phải được tải trong tenant đã xác thực.
  const report: Report | null = await reportRepo.findWithinTenant(
    reportId,
    actor.tenantId
  );
  if (!report) throw new Error("NOT_FOUND");

  const decision: Decision = await policy.evaluate({
    subject: actor,
    action: "report:run",
    resource: report,
    context: { tenantId: actor.tenantId }
  });

  if (decision.kind !== "PERMIT") {
    await authorizationEvents.recordDeniedOrUnavailable({
      requestId,
      actor,
      action: "report:run",
      report,
      decision
    });
    throw new Error(
      decision.kind === "DENY" ? "FORBIDDEN" : "AUTHORIZATION_UNAVAILABLE"
    );
  }

  // Validate và áp dụng scope ở cùng đường truy vấn dữ liệu.
  const scope = validateAndNormalizeScope(
    actor, report, decision.effectiveScope
  );

  await authorizationEvents.recordPermit({
    eventType: "AUTHORIZATION_DECISION",
    decision: "PERMIT",
    eventVersion: 1,
    requestId,
    decisionId: decision.decisionId,
    actorId: actor.userId,
    principalType: actor.principalType,
    tenantId: actor.tenantId,
    action: "report:run",
    resourceType: "report",
    resourceId: report.id,
    resourceVersion: report.version,
    policyId: decision.policyId,
    policyVersion: decision.policyVersion,
    reasonCode: decision.reasonCode,
    scopeFingerprint: scopeFingerprint(scope)
  });

  try {
    const result = await reportQuery.executeAuthorized({
      reportId: report.id,
      tenantId: actor.tenantId,
      departmentIds: scope.departmentIds,
      visibleFields: scope.visibleFields
    });

    await operationEvents.recordOutcome({
      requestId,
      decisionId: decision.decisionId,
      outcome: "SUCCEEDED",
      rowsReturned: result.rows.length
    });
    return result;
  } catch (error) {
    await operationEvents.recordOutcome({
      requestId,
      decisionId: decision.decisionId,
      outcome: "FAILED",
      reasonCode: classifyOperationalError(error)
    });
    throw error;
  }
}
~~~

**Các lưu ý khi áp dụng ví dụ:**

- Hàm **recordPermit** chỉ ghi event, không được tự cấp thêm quyền hoặc trả Permit. Quyết định PERMIT phải đến từ policy đã kiểm tra.
- Việc tính và thực thi scope phải nằm ở backend. Nếu không thể kiểm tra hoặc áp dụng scope, **không truy vấn** với quyền rộng hơn.
- **authorizationEvents** nên dùng schema cố định, chuẩn hóa/loại bỏ ký tự điều khiển trong các chuỗi do client có thể ảnh hưởng; tránh log injection.
- Event **PERMIT** phản ánh thời điểm quyết định và các giới hạn có hiệu lực. Event **SUCCEEDED/FAILED** phản ánh kết quả thực thi, được liên kết bằng requestId/decisionId.
- Nếu policy yêu cầu audit phải được ghi bền vững trước thao tác rủi ro cao, cần thiết kế đường ghi transactionally durable; một lời gọi **await** tới logging library tự nó không chứng minh đã được lưu bền vững.
- Nếu quyền hoặc tài nguyên có thể thay đổi trước lúc ghi, cần tái kiểm tra theo chính sách, lock/version hoặc transaction phù hợp (TOCTOU).

## 8. Permit log và audit log: chung dữ liệu, khác mục đích

**Operational log** phục vụ chẩn đoán và quan sát ứng dụng. **Authorization audit** là bằng chứng giải trình quyết định và hành động, thường yêu cầu mức độ đầy đủ, tính toàn vẹn, phân quyền xem và lưu giữ chặt hơn.

| Tiêu chí | Operational logging | Authorization audit |
| --- | --- | --- |
| Mục đích | Debug, hiệu năng, giám sát | Truy vết ai được phép làm gì, trên tài nguyên nào |
| Dữ liệu | Có thể tổng hợp, giảm mức chi tiết theo độ quan trọng | Schema ổn định, đủ để đối chiếu quyết định |
| Khối lượng | Có thể rất lớn ở endpoint đọc | Chọn mức độ đầy đủ theo rủi ro/quy định |
| Sampling | Có thể phù hợp cho sự kiện ít rủi ro | Không sampling sự kiện bắt buộc kiểm toán |
| Độ bền | Có thể ghi bất đồng bộ, chấp nhận mất một phần theo mục tiêu vận hành | Có thể yêu cầu durable, chống sửa và khả năng truy xuất |
| Quyền xem | Đội vận hành được phân quyền | Nhóm kiểm toán, bảo mật hoặc người được ủy quyền |
| Thời hạn lưu | Theo nhu cầu chẩn đoán, chi phí | Theo quy định và chính sách tổ chức |

Một hệ thống có thể phát cùng sự kiện PERMIT đã chuẩn hóa sang cả hai pipeline, nhưng phải định nghĩa rõ **đâu là nguồn audit có giá trị chính thức**. Không mặc định mọi bản ghi console đều có đủ độ tin cậy làm bằng chứng kiểm toán.

### Mức độ bao phủ theo rủi ro

Nên ưu tiên ghi đầy đủ quyết định cho phép liên quan tới:

- Cấp/thu hồi role, cập nhật policy, ủy quyền hoặc impersonation.
- Truy cập dữ liệu đặc biệt nhạy cảm, xuất dữ liệu hàng loạt, thay đổi người thụ hưởng.
- Quản lý API key, secret, thông tin đăng nhập và cấu hình an toàn.
- Hành động break-glass, nâng quyền tạm thời, phê duyệt tác vụ rủi ro cao.

Với truy cập đọc có tần suất rất cao, có thể thiết kế log chi tiết theo sampling hoặc tổng hợp nếu chính sách cho phép. Việc sampling cần được **ghi rõ và nhất quán**; không được dùng làm cách bỏ qua các sự kiện audit bắt buộc hoặc che giấu đường truy cập rủi ro cao.

## 9. Correlation, retry và đếm đúng số quyết định

Một request có thể được kiểm tra quyền nhiều lần: gateway, service A, service B và database. Retry cũng có thể tạo thêm lần đánh giá. Vì vậy:

| ID | Phân biệt điều gì? |
| --- | --- |
| **eventId** | Bản ghi log cụ thể, dùng cho xử lý trùng trong pipeline log |
| **decisionId** | Một lần đánh giá chính sách; có thể được nhiều thành phần cùng tham chiếu |
| **requestId / traceId** | Toàn bộ đường xử lý request; có thể chứa nhiều decision |
| **operationId** | Một ý định nghiệp vụ hoặc job; có thể gồm nhiều request/retry |
| **challengeId / approvalId** | Bằng chứng step-up hoặc phê duyệt khi action yêu cầu |

Ví dụ:

~~~text
operationId = op-24
  requestId=req-1, decisionId=dec-a, PERMIT
  requestId=req-1, decisionId=dec-b, PERMIT at downstream service
  requestId=req-2, decisionId=dec-c, PERMIT after retry
  operationId=op-24, outcome=SUCCEEDED once
~~~

Có **ba decision events** nhưng chỉ **một operation** thành công. Nếu báo cáo “số giao dịch đã được phép” chỉ đếm mọi dòng PERMIT, kết quả có thể bị phóng đại. Phải chọn đúng đơn vị đo: decisions, distinct requests hay distinct operations.

**Không nhận requestId hoặc decisionId từ client rồi tin vô điều kiện.** Trường trace từ client có thể hỗ trợ liên kết nhưng cần kiểm tra định dạng, giới hạn kích thước, phân biệt ID do backend tạo và ID do đối tác cung cấp. Không dùng ID là bằng chứng cấp quyền.

## 10. Bảo vệ tính toàn vẹn, tính sẵn có và quyền riêng tư của log

Một permit log tốt có thể trở thành nguồn thông tin nhạy cảm: ai quản trị tài nguyên nào, tenant nào có báo cáo nào, thời điểm hệ thống có hành động đặc quyền, thậm chí dấu vết thuộc tính người dùng. Vì vậy, bảo vệ log là một phần của thiết kế.

### Quyền truy cập và tách tenant

- Chỉ cho nhóm vận hành/kiểm toán có thẩm quyền xem log tương ứng; không để user tenant A truy vấn log PERMIT của tenant B.
- Nếu cung cấp giao diện “Activity history” cho khách hàng, cần phân quyền chính giao diện đó theo tenant, đối tượng và mức độ thông tin.
- Các phép tìm kiếm log, export log, API tải audit cũng phải có authorization ở server.
- Áp dụng nguyên tắc tối thiểu cho service ghi log và service đọc log; chỉ cho ghi append khi phù hợp, hạn chế sửa/xóa.

### Dữ liệu tối thiểu và thời hạn lưu

Không xem log là nơi lưu bản sao request/response. Chỉ giữ định danh hoặc mã lý do cần cho điều tra; cân nhắc pseudonymization, tokenization, HMAC hoặc kho tham chiếu bảo vệ để truy vết mà giảm lộ dữ liệu. Thiết lập chính sách lưu giữ và xóa có xét yêu cầu pháp lý, thời gian điều tra và tính nhạy cảm; không có một số ngày chuẩn phù hợp mọi hệ thống.

### Tính toàn vẹn

Những hệ thống cần bằng chứng kiểm toán mạnh có thể dùng storage append-only, kiểm soát quyền chặt, versioning, immutable retention, chữ ký/hashing chuỗi sự kiện, sao lưu và giám sát chỉnh sửa. Bất kỳ thiết kế nào cũng phải xét việc đồng bộ thời gian, event đến trễ, mất sự kiện và đường phục hồi.

### Log injection và dữ liệu không tin cậy

Đầu vào như userAgent, URL, resource name hoặc phần mô tả do người dùng đặt có thể chứa ký tự điều khiển hoặc dữ liệu cố tình giả log. Nên ghi **structured logging**, escape/normalize dữ liệu ở sink phù hợp, đặt giới hạn kích thước và tránh nối nguyên văn chuỗi vào một dòng log tự do.

## 11. Xử lý khi logging hoặc audit sink gặp sự cố

Khi log không ghi được, có hai câu hỏi riêng:

1. **Có được cho phép hành động theo policy không?** Đây là quyết định của authorization.
2. **Có được thực thi nếu không bảo đảm ghi audit không?** Đây là yêu cầu kiểm toán/kiểm soát của hành động cụ thể.

Với một endpoint đọc công khai ít rủi ro, lỗi operational logger có thể được ghi nhận qua bộ đếm và cảnh báo, trong khi request vẫn tiếp tục nếu chính sách cho phép. Với hành động cấp quyền quản trị hoặc chuyển tiền mà tổ chức yêu cầu lưu audit bền vững, không ghi được audit có thể là điều kiện **không cho phép commit**.

### Ví dụ phân tầng xử lý

| Hành động | Audit expectation | Cách xử lý khi sink lỗi |
| --- | --- | --- |
| Đọc dữ liệu ít nhạy cảm, tần suất cao | Có thể chỉ cần operational event được tổng hợp | Tùy policy, cảnh báo và giới hạn mất log |
| Xem hoặc xuất dữ liệu nhạy cảm | Cần truy vết đầy đủ theo chính sách | Chặn hoặc dùng cơ chế lưu bền vững dự phòng đã phê duyệt |
| Cấp role đặc quyền, sửa policy | Thường là audit bắt buộc | Không commit nếu không bảo đảm sự kiện audit theo chính sách |
| Job nền xử lý lệnh rủi ro cao | Cần liên kết quyết định với thực thi | Lưu sự kiện cùng intent/outbox và đối soát |

Không đủ khi viết **await logger.info(...)** rồi mặc định log đã bền vững. Logging library có thể đẩy vào buffer; network có thể lỗi sau khi trả về. Các tác vụ cần audit nghiêm ngặt nên ghi sự kiện vào **transactional outbox** cùng thay đổi nghiệp vụ, hoặc thiết kế durable audit write có tính nhất quán được chứng minh phù hợp với hệ thống.

~~~mermaid
flowchart TD
    A[Request thay đổi role] --> B[Kiểm tra quyền và nghĩa vụ step-up]
    B --> C{PERMIT hợp lệ?}
    C -- Không --> D[DENY, ghi sự kiện phù hợp]
    C -- Có --> E[Database transaction]
    E --> F[Thay đổi role và ghi audit outbox]
    F --> G{Commit thành công?}
    G -- Không --> H[Rollback, không đổi role]
    G -- Có --> I[Trả kết quả]
    I --> J[Publisher gửi audit từ outbox]
    J --> K[Audit store lưu bền vững]
~~~

Outbox giúp bảo đảm có bản ghi audit intent bền vững cùng transaction nghiệp vụ, **không tự bảo đảm audit store nhận tức thì**. Cần theo dõi outbox tồn đọng, retry có idempotency và ngưỡng cảnh báo; nếu yêu cầu bắt buộc là audit store phải xác nhận trước khi cho phép, kiến trúc phải đáp ứng điều kiện đó riêng.

## 12. Trường hợp đặc biệt: cache, microservices, job và delegation

### Cache quyết định PERMIT

Khi dùng cache authorization, sự kiện nên thể hiện decision được **tái sử dụng từ cache** hay được policy engine đánh giá mới. Ghi policy version, thời gian tạo quyết định và thời hạn hiệu lực nếu cần, để điều tra tình huống quyền thay đổi mà Permit cũ vẫn tồn tại.

Cache key phải phụ thuộc vào các thuộc tính ảnh hưởng tới quyền: subject, tenant, action, resource, scope và policy version. Không xem PERMIT cũ như bằng chứng vĩnh viễn sau khi bị thu hồi quyền.

### Microservices

Service A có thể kiểm tra cho phép request tới report nhưng service B sở hữu dữ liệu thật. B cần xác minh service caller và ngữ cảnh end-user đáng tin cậy; tùy kiến trúc, B thực hiện kiểm tra riêng hoặc xác minh một decision token có audience, scope, TTL và ràng buộc đầy đủ.

Log ở B cần phân biệt **service identity** với **effective end-user principal**, tránh gắn mọi hành động vào service account chung mà không còn khả năng truy vết người yêu cầu. Tuy nhiên không tin actor ID từ header client có thể giả mạo.

### Background job

Một job export có thể được tạo khi người dùng còn quyền và thực thi nhiều phút sau. Log PERMIT tại thời điểm lập job chưa chắc đủ. Nếu policy đòi đánh giá quyền lại khi job chạy, cần event cho **job execution authorization** và sau đó là event export hoàn tất hoặc bị từ chối.

Ghi jobId, initiatingActor, runAs identity, tenant, policy/version, resource và effective scope theo chính sách. Không cho worker dùng đặc quyền database rộng để bỏ qua scope người yêu cầu.

### Delegation và impersonation

Khi người quản trị thao tác thay người khác, nên phân biệt **actor** (ai thực sự gửi yêu cầu) và **effective subject** (quyền của ai đang được sử dụng). Nếu chỉ ghi effective subject, điều tra có thể gán nhầm hành động cho người được ủy quyền.

Ví dụ trường log:

~~~json
{
  "actorId": "support-agent-3",
  "effectiveSubjectId": "user-84",
  "delegationId": "delegation-8",
  "tenantId": "tenant-a",
  "action": "report:view",
  "decision": "PERMIT",
  "policyId": "delegated-report-read"
}
~~~

Không coi việc có delegation ID là đủ quyền: phải kiểm tra phạm vi ủy quyền, hạn dùng, đối tượng và các giới hạn nhạy cảm ở server.

## 13. Phát hiện bất thường từ PERMIT log

Không chỉ các quyết định DENY mới hữu ích cho giám sát. PERMIT có thể chỉ ra **việc sử dụng quyền hợp lệ nhưng đáng chú ý**, chẳng hạn:

- Tài khoản vừa được cấp role đặc quyền rồi lập tức xuất hàng loạt dữ liệu.
- Cùng một principal liên tục được PERMIT trên nhiều tài nguyên nhạy cảm trong thời gian ngắn.
- Tăng đột biến số lần PERMIT cho action như secret:read, user:impersonate hoặc role:grant.
- Hành động từ service account bình thường không tương tác, hoặc PERMIT ngoài nhịp vận hành.
- Decision cho phép bởi policy version mới có phân phối khác biệt lớn so với bản cũ.

Các phát hiện trên là **tín hiệu điều tra**, không tự chứng minh lạm dụng. Cần kết hợp bối cảnh nghiệp vụ, phê duyệt và kết quả thực thi. Không tự động thu hồi toàn bộ quyền chỉ vì một biến động thống kê đơn lẻ mà thiếu cơ chế xử lý sai lệch phù hợp.

### Chỉ số vận hành đề xuất

| Chỉ số | Ý nghĩa và giới hạn |
| --- | --- |
| PERMIT theo action/resource class | Theo dõi sử dụng quyền, tránh đếm trùng do nhiều PDP/PEP |
| Tỉ lệ PERMIT/DENY/INDETERMINATE | Phát hiện biến động chính sách hoặc sự cố PDP |
| PERMIT không có outcome sau ngưỡng thời gian | Phát hiện thiếu liên kết hoặc hành động chưa hoàn tất |
| Hành động nhạy cảm không có audit event | Kiểm tra độ bao phủ pipeline |
| Độ trễ từ quyết định tới audit sink | Theo dõi backlog, thời gian truy xuất bằng chứng |
| Sự kiện audit trùng eventId | Kiểm tra retry/deduplication của pipeline |

Khi dashboard báo tỷ lệ PERMIT tăng, phải kiểm tra sự thay đổi mẫu lưu/sampling, số request, cấu trúc ứng dụng và chính sách trước khi kết luận có mở rộng quyền.

## 14. Kiểm thử log permit decision

Kiểm thử cần xác nhận **đúng quyết định được ghi, đúng ngữ cảnh, không rò rỉ dữ liệu, không sai khác với enforcement**. Nên dùng integration test ở API/service và log sink giả lập có cùng schema, thay vì chỉ mock một lời gọi logger.

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Alice có quyền report:run trên R17 của tenant A | Có PERMIT với actor, action, resource, tenant, policyVersion |
| Bob thiếu quyền trên R17 | Không ghi PERMIT cho request của Bob; ghi DENY phù hợp |
| Alice có quyền xem nhưng không có quyền export | PERMIT cho view không được tái dùng làm PERMIT cho export |
| Alice đọc report được giới hạn phòng ban D1 | Log tham chiếu effective scope D1; query không đọc ngoài D1 |
| Principal thuộc tenant B thử resource tenant A | Không ghi PERMIT sai; không lộ thông tin tenant A |
| PDP timeout hoặc trả dữ liệu lỗi | Không có PERMIT; request fail closed |
| PERMIT có nhưng truy vấn database lỗi | Có decision PERMIT và action FAILED riêng |
| Job được lập khi có quyền nhưng quyền bị thu hồi trước khi chạy | Decision mới lúc job thực thi phải từ chối nếu policy yêu cầu |
| Hai services cùng ghi một decisionId | Có thể đối soát nguồn, tránh đếm hai quyết định độc lập |
| Retry cùng operationId | Có thể có nhiều decision event nhưng chỉ một hiệu ứng nghiệp vụ |
| Input chứa newline hoặc nội dung giả log | Structured log giữ đúng một event, không chèn sự kiện giả |
| Access token/raw response chứa dữ liệu cá nhân | Không xuất hiện trong decision event |
| Log/audit sink lỗi khi cấp role đặc quyền | Không commit nếu chính sách bắt buộc durable audit |
| Người dùng tenant A gọi API xem audit tenant B | Bị từ chối và không lộ dữ liệu audit |

### Ví dụ integration test (minh họa)

~~~typescript
it("records a scoped PERMIT without leaking report data", async () => {
  const report = await fixture.report({
    tenantId: "tenant-a",
    id: "report-r17",
    departmentIds: ["D1", "D2"]
  });
  await fixture.allowReportRun({
    actorId: "alice",
    reportId: report.id,
    departmentIds: ["D1"]
  });

  const response = await api.runReportAs("alice", report.id);
  expect(response.status).toBe(200);
  expect(response.body.rows.every(
    (row: { departmentId: string }) => row.departmentId === "D1"
  )).toBe(true);

  const events = await auditSink.findByRequestId(
    response.headers["x-request-id"]
  );
  const permit = events.find(
    (event: any) =>
      event.eventType === "AUTHORIZATION_DECISION" &&
      event.action === "report:run" &&
      event.decision === "PERMIT"
  );

  expect(permit).toMatchObject({
    actorId: "alice",
    tenantId: "tenant-a",
    resourceId: report.id
  });
  expect(permit.policyVersion).toBeDefined();
  expect(permit.scopeFingerprint).toBeDefined();
  expect(JSON.stringify(permit)).not.toContain("customerEmail");
  expect(JSON.stringify(permit)).not.toContain("Authorization: Bearer");
});
~~~

Ví dụ kiểm tra một số bất biến quan trọng. Trong hệ thống thật cần kiểm tra thêm data classification, dữ liệu nhạy cảm cụ thể, nhiều tenant, status khi ghi audit lỗi và khả năng khử trùng lặp. Không lấy số dòng log bằng đúng số request làm kỳ vọng nếu kiến trúc có nhiều policy decisions hợp lệ cho cùng request.

## 15. Tình huống thực hành: export báo cáo và cấp role quản trị

Hệ thống SaaS có tenant A và B. Trong tenant A:

- **Alice** là Analyst, được chạy báo cáo R17 cho phòng ban D1; không có quyền export.
- **Bob** là Finance Manager, có quyền chạy và export R17 với phạm vi D1, D2.
- **Carol** là Tenant Admin, được cấp quyền role:grant sau khi step-up thành công và có phê duyệt theo policy.
- **Dave** là nhân viên tenant B, biết URL báo cáo R17 nhưng không có quyền trong tenant A.

**Yêu cầu:** thiết kế decision logging để phân biệt quyền xem, chạy, export, cấp đặc quyền và việc thực thi thành công.

Hãy trả lời các câu hỏi:

1. Alice chạy R17, nhận dữ liệu D1 và API trả HTTP 200. Log PERMIT tối thiểu cần gì?
2. Alice gọi trực tiếp API export R17 dù frontend ẩn nút. Có log PERMIT cho export không?
3. Bob được PERMIT cho report:export nhưng job export thất bại vì data warehouse lỗi. Log nên phản ánh thế nào?
4. Dave thay ID từ URL và gọi R17. Vì sao không nên ghi một PERMIT?
5. Carol đã hoàn thành MFA nhưng chưa có phê duyệt bắt buộc để cấp role. Có nên ghi PERMIT cho role:grant?
6. Carol được PERMIT và đã cấp role thành công; log audit sink bắt buộc không khả dụng trước commit. Hệ thống phải hành xử thế nào theo chính sách durable audit?
7. Một job retry ba lần sau khi được PERMIT. Vì sao không nên xem đó là ba nghiệp vụ thành công?

**Gợi ý đáp án:**

1. Ghi actorId, tenantId, action=report:run, resourceId=R17, decision=PERMIT, policy ID/version, request/decision ID và tham chiếu phạm vi D1 đã được áp dụng; không ghi nội dung báo cáo.
2. **Không.** Yêu cầu export phải qua policy riêng và bị từ chối do thiếu quyền; log DENY phù hợp.
3. Ghi **AUTHORIZATION_DECISION=PERMIT** và **EXPORT_JOB_FAILED** với cùng operation ID; không biến thất bại nghiệp vụ thành DENY giả.
4. Tenant và quyền đối tượng không hợp lệ; phải DENY hoặc trả 404 theo chính sách che giấu. Biết URL không tạo ra quyền.
5. **Chưa.** MFA chỉ đáp ứng một nghĩa vụ; phê duyệt thiếu thì quyền thực thi action chưa hoàn tất.
6. Không commit khi chính sách yêu cầu audit bền vững và không thể đáp ứng. Nếu dùng transactional outbox, phải ghi được audit intent cùng role change trong một transaction.
7. Retry có thể sinh nhiều request và nhiều decision ID, nhưng operation ID và idempotency giữ nguyên; cần event outcome để đếm số hiệu ứng thực tế.

## 16. Checklist triển khai

- [ ] Phân biệt AUTHENTICATION_SUCCESS, AUTHORIZATION_PERMIT, ACTION_STARTED và ACTION_SUCCEEDED.
- [ ] Định nghĩa event schema chuẩn có actor, tenant, action, resource, decision, policy version và correlation IDs.
- [ ] Ghi thông tin đã được xác minh ở server, không tin tenant, role hoặc decision do client tự khai.
- [ ] Ghi nhận effective scope/obligations khi có ảnh hưởng tới kết quả phân quyền, tránh log dữ liệu thô.
- [ ] Bao phủ các action nhạy cảm: cấp role, sửa policy, export, xóa, delegation, secret access và break-glass.
- [ ] Liên kết PDP, PEP, API, worker và action outcome bằng ID thích hợp, tránh đếm trùng.
- [ ] Không ghi credential, token, OTP, request/response body nhạy cảm hoặc full policy trace không cần thiết.
- [ ] Áp dụng structured logging, hạn chế log injection, chuẩn hóa reason code và phân loại dữ liệu.
- [ ] Có quyền đọc log theo tenant, chính sách lưu/xóa và biện pháp bảo vệ tính toàn vẹn.
- [ ] Định nghĩa rõ audit nào bắt buộc không được mất và hành vi khi audit sink lỗi.
- [ ] Policy cache và job nền thể hiện đúng version, quyền hiệu lực và thời điểm quyết định.
- [ ] Kiểm thử PERMIT đúng, DENY không biến thành PERMIT, sự cố PDP fail closed và log không lộ dữ liệu.

**Ghi nhớ:** Một bản ghi **PERMIT** là dấu vết của **quyết định cho phép trong một ngữ cảnh cụ thể**, không phải bằng chứng thao tác đã thành công và cũng không phải quyền có thể sử dụng lại. Ghi đủ subject, action, resource, tenant, policy và phạm vi đã thực thi; đồng thời bảo vệ log như một nguồn dữ liệu nhạy cảm, gắn nó với kết quả nghiệp vụ và bảo đảm các yêu cầu kiểm toán bắt buộc.
