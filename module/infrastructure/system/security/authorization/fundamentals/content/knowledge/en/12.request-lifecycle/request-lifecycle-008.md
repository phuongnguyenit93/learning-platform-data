# Ghi audit trong vòng đời request phân quyền

Một ứng dụng quản lý hợp đồng nhận yêu cầu `POST /contracts/C-17/approve`. Người gọi đã đăng nhập, nhưng chỉ có quyền đọc hợp đồng, không có quyền phê duyệt. Server trả `403 Forbidden`. Vài ngày sau, nhóm bảo mật cần biết: **ai đã thử phê duyệt**, **với vai trò gì**, **trên hợp đồng nào**, **thuộc tenant nào**, **hệ thống đã quyết định gì**, và **đã có thay đổi dữ liệu hay chưa**.

Nếu log chỉ có dòng `POST /contracts/C-17/approve 403`, nhóm điều tra không đủ ngữ cảnh. Nếu chỉ ghi sự kiện sau khi cập nhật thành công, những yêu cầu bị từ chối sẽ mất dấu. Nếu ghi “đã phê duyệt” ngay khi PDP trả `ALLOW` nhưng database cập nhật thất bại, audit lại chứa thông tin sai.

**Ghi audit (audit logging)** trong *request lifecycle* là việc tạo dấu vết có cấu trúc về **danh tính, quyết định phân quyền, hành động thực tế và kết quả** tại những điểm quan trọng của một yêu cầu. Audit giúp kiểm toán, điều tra sự cố, phát hiện truy cập vượt quyền và chứng minh việc thực thi chính sách. Nó **không thay thế** kiểm tra quyền ở server: phải chặn truy cập trái phép trước khi dữ liệu bị đọc lộ hoặc thay đổi.

## 1. Audit liên quan thế nào đến authentication và authorization?

Một yêu cầu được đánh giá theo:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

Trong hệ thống thực tế, bộ máy chính sách có thể dùng nhiều hiệu lực nội bộ hơn, chẳng hạn `PERMIT`, `DENY`, `NOT_APPLICABLE` (không policy nào áp dụng) và `INDETERMINATE` (không thể đánh giá vì lỗi). Những kết quả này khác với việc **hành động nghiệp vụ đã hoàn thành**.

| Khái niệm | Vai trò trong request | Điều nên lưu trong audit |
| --- | --- | --- |
| **Authentication** | Xác định người hoặc service gọi, kiểm tra phiên/token | Danh tính đã xác thực hoặc mã lý do thất bại, không lưu token |
| **Authorization (PDP)** | Đánh giá subject–action–resource–context | Hiệu lực quyết định, reason code, phiên bản policy |
| **Enforcement (PEP)** | Chặn hoặc cho action đi tiếp, thực thi nghĩa vụ bắt buộc | Quyết định đã được thực thi chưa, obligation nào cần/đã hoàn thành |
| **Business execution** | Đọc, cập nhật, phê duyệt, cấp quyền hoặc xuất dữ liệu | Kết quả thực tế, trạng thái/phiên bản thay đổi, không nhầm ALLOW với thành công |
| **Audit storage/monitoring** | Lưu dấu vết và cung cấp bằng chứng cho người có thẩm quyền | Event ID, timestamp, trace/correlation ID, độ toàn vẹn và trạng thái lưu |

Điểm quan trọng: **PDP cho phép** chỉ có nghĩa yêu cầu *có thể* tiếp tục nếu mọi điều kiện khác hợp lệ. Nó không chứng minh database đã commit, file đã tạo hoặc người dùng đã nhận dữ liệu. Vì vậy nên phân biệt **decision event** và **execution event**.

Ví dụ:

```text
AUTHORIZATION_DECIDED  effect=PERMIT  action=invoice.approve
BUSINESS_ACTION_FAILED  reason=STALE_INVOICE_VERSION

Không được ghi:
INVOICE_APPROVED          // vì hóa đơn chưa thực sự được duyệt
```

Với một lần truy cập bị cấm:

```text
AUTHORIZATION_DECIDED  effect=DENY  reason=ACTION_NOT_GRANTED
ACTION_BLOCKED          action=invoice.approve
Không có sự kiện INVOICE_APPROVED
```

## 2. Audit khác access log, application log và tracing

Các loại log hỗ trợ nhau nhưng không hoàn toàn thay thế nhau:

| Loại dấu vết | Mục đích | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **Access log** | Biết request nào tới API, thời gian và status | `PATCH /documents/D-10 → 403` | Thường thiếu policy, subject, phạm vi và nguyên nhân |
| **Application log** | Chẩn đoán hoạt động và lỗi chương trình | `Database timeout on update` | Có thể thay đổi theo code, không có hợp đồng audit ổn định |
| **Distributed trace** | Theo dõi các hop qua service và độ trễ | `gateway → policy → documents → db` | Trace có thể được lấy mẫu hoặc giữ thời gian ngắn |
| **Security/audit event** | Truy vết quyết định và hành động có ý nghĩa bảo mật/nghiệp vụ | `user-42 attempted document.update on D-20; DENY` | Cần schema, kiểm soát truy cập, integrity và retention rõ ràng |

Đừng dựa hoàn toàn vào **trace sampling** để lưu bằng chứng phê duyệt hoặc thay đổi quyền: trace có thể bị loại mẫu. Audit phải có chính sách thu thập/giữ lại phù hợp mức độ rủi ro; một số sự kiện yêu cầu lưu bền vững dù hệ thống trace đang quá tải.

Một HTTP request có thể tạo **nhiều sự kiện audit**. Ngược lại, một job chạy nền không có HTTP request hiện tại vẫn cần dấu vết vì nó đang thực hiện một action được bảo vệ.

## 3. Ghi audit ở đâu trong request lifecycle?

Luồng minh họa cho yêu cầu cập nhật tài liệu D-10:

```mermaid
sequenceDiagram
    actor U as Người gọi
    participant API as API / PEP
    participant PDP as Policy Decision
    participant DB as Dữ liệu nghiệp vụ
    participant AUD as Audit store
    U->>API: PATCH /documents/D-10
    API->>API: Xác thực, tạo requestId
    API->>DB: Lấy membership/resource từ nguồn tin cậy
    API->>PDP: subject + action + resource + context
    PDP-->>API: PERMIT/DENY/INDETERMINATE + reason
    alt Không phải PERMIT
        API->>AUD: Ghi quyết định / lý do phù hợp
        API-->>U: Từ chối hoặc lỗi, không ghi dữ liệu
    else PERMIT
        API->>API: Kiểm tra obligation, input, version
        API->>DB: Transaction: cập nhật + audit/outbox bắt buộc
        alt Commit thành công
            DB-->>API: Đã commit
            API-->>U: Kết quả thành công
        else Conflict / lỗi
            DB-->>API: Rollback
            API->>AUD: Ghi sự kiện thất bại phù hợp
            API-->>U: Conflict / lỗi, không báo đã cập nhật
        end
    end
```

Sơ đồ phân biệt **audit của quyết định** và **audit của thay đổi nghiệp vụ**. Việc ghi audit trong transaction hay trong audit store riêng phụ thuộc kiến trúc và mức độ bắt buộc của mỗi sự kiện.

| Điểm trong lifecycle | Sự kiện đáng xem xét | Ví dụ |
| --- | --- | --- |
| **Request được nhận** | Tạo `requestId`/`correlationId` để nối các bước | `REQUEST_RECEIVED` (thường là telemetry, không phải mọi request đều cần audit bền vững) |
| **Xác thực** | Đăng nhập thất bại, token không hợp lệ, chủ thể xác định được | `AUTHENTICATION_FAILED` |
| **Nạp thuộc tính** | Không tìm thấy membership hợp lệ, thiếu dữ liệu quyền, lỗi nguồn dữ liệu | `SUBJECT_SCOPE_INVALID` hoặc `POLICY_ATTRIBUTE_UNAVAILABLE` |
| **PDP ra quyết định** | Permit, Deny, NotApplicable, Indeterminate và lý do | `AUTHORIZATION_DECIDED` |
| **PEP thi hành** | Đã chặn, không thể mask, không thể đáp ứng audit bắt buộc | `ACTION_BLOCKED` / `ENFORCEMENT_FAILED` |
| **Thao tác nghiệp vụ** | Đọc đã phát dữ liệu, cập nhật/approve/grant đã commit | `DOCUMENT_READ_RELEASED` / `INVOICE_APPROVED` |
| **Tác vụ bất đồng bộ** | Job được nhận, thực thi, thất bại hoặc hoàn tất | `EXPORT_QUEUED`, `EXPORT_COMPLETED` |
| **Thu hồi/quản lý policy** | Quyền, vai trò, ownership hoặc policy thay đổi | `PERMISSION_REVOKED`, `POLICY_UPDATED` |

Không cần ghi toàn bộ danh sách ở mọi endpoint. Hãy xác định **những sự kiện có ý nghĩa bảo mật** và những sự kiện cần chứng minh trách nhiệm; tránh lưu tràn lan dữ liệu cá nhân không cần thiết.

### Yêu cầu bị DENY vẫn phải được quan sát

Nếu một người liên tục thử ID của đối tượng khác, chỉ ghi khi `ALLOW` sẽ bỏ mất tín hiệu tấn công BOLA/IDOR. Nên có cách ghi và phát hiện các lượt Deny liên quan action nhạy cảm, truy cập vượt tenant và thay đổi quyền trái phép.

Nếu không thể xác thực người gọi, có thể ghi `actorId: null` kèm metadata mạng được phép thu thập và reason code như `INVALID_TOKEN`. **Không tự gán actor bằng một trường `userId` chưa được xác minh từ request.**

### Audit không được làm rò rỉ thông tin qua lỗi

API có thể trả `404 Not Found` để không tiết lộ tài nguyên của tenant khác. Audit nội bộ vẫn có thể ghi mã nguyên nhân thực khi chính sách cho phép, nhưng **không được đưa thông tin nhạy cảm này vào response**, header hoặc log có phạm vi truy cập rộng.

## 4. Thiết kế schema audit theo subject, action, resource và context

Một schema ổn định giúp tìm kiếm, đối chiếu và điều tra xuyên service.

| Nhóm trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Event identity** | `eventId`, `occurredAt`, `schemaVersion` | Phân biệt sự kiện, thời điểm, cách giải mã |
| **Request identity** | `requestId`, `correlationId`, `traceId` | Nối các sự kiện cùng yêu cầu và nhiều hop |
| **Actor** | `actorType`, `actorId` | Ai trực tiếp gửi yêu cầu hoặc thực hiện thao tác |
| **Delegated subject** | `subjectId` khi khác actor, `delegationGrantId` | Hành động thay mặt ai và theo quyền được giao nào |
| **Action** | `document.update`, `report.export` | Hành động nghiệp vụ, không chỉ HTTP method |
| **Resource** | `resourceType`, `resourceId` | Đối tượng cụ thể được yêu cầu |
| **Scope** | `tenantId`, `projectId` nếu cần | Phạm vi tổ chức/dự án, dựa trên dữ liệu tin cậy |
| **Policy** | `decision`, `reasonCode`, `policyVersion` | Căn cứ ra quyết định authorization |
| **Enforcement** | `obligationsRequired`, `obligationsCompleted` | PEP đã thực hiện những nghĩa vụ nào |
| **Business outcome** | `statusBefore`, `statusAfter`, `resourceVersion` | Trạng thái thực tế khi thao tác ghi đã commit |
| **Correlation** | `approvalRequestId`, `jobId`, `idempotencyKeyId` | Truy vết quy trình dài và retry |
| **Operational context** | `serviceId`, `requestChannel` | Nơi hành động được thực thi |

Chỉ đưa các trường **thật sự cần** cho mục đích kiểm toán, được phép lưu theo chính sách quyền riêng tư của tổ chức. Không bắt buộc mọi hệ thống phải thu thập địa chỉ IP, user-agent hoặc thông tin thiết bị; nếu thu thập, cần xem xét độ nhạy cảm và thời gian giữ lại.

Một sự kiện quyết định bị từ chối:

```json
{
  "schemaVersion": 1,
  "eventId": "evt-7831",
  "occurredAt": "2026-11-28T10:00:00Z",
  "requestId": "req-502",
  "correlationId": "corr-502",
  "actorType": "user",
  "actorId": "user-lan",
  "tenantId": "tenant-A",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-20",
  "eventType": "AUTHORIZATION_DECIDED",
  "decision": "DENY",
  "reasonCode": "OBJECT_ACCESS_DENIED",
  "policyVersion": "document-access-v6",
  "actionExecuted": false
}
```

Một sự kiện ghi nhận thành công phải chỉ được tạo khi kết quả thực tế đã được bảo đảm theo hợp đồng:

```json
{
  "schemaVersion": 1,
  "eventId": "evt-7832",
  "occurredAt": "2026-11-28T10:01:00Z",
  "requestId": "req-503",
  "actorType": "user",
  "actorId": "user-mai",
  "tenantId": "tenant-A",
  "action": "invoice.approve",
  "resourceType": "invoice",
  "resourceId": "INV-17",
  "eventType": "BUSINESS_ACTION_COMMITTED",
  "decision": "PERMIT",
  "reasonCode": "APPROVAL_AUTHORIZED",
  "statusBefore": "submitted",
  "statusAfter": "approved",
  "resourceVersion": 8,
  "policyVersion": "invoice-approval-v4"
}
```

Trong ví dụ thứ hai, `PERMIT` là quyết định đã được áp dụng; **`BUSINESS_ACTION_COMMITTED`** nói rằng thay đổi đã commit. Nếu không commit được, phải ghi một event thất bại khác thay vì giữ event thành công giả.

### Actor và subject không phải lúc nào cũng trùng nhau

Với dịch vụ tạo PDF thực hiện thay người dùng:

```text
actorId            = pdf-service
delegatedSubjectId = user-lan
delegationGrantId  = grant-218
action             = report.read
resourceId         = R-17
tenantId           = tenant-A
```

Chỉ ghi `user-lan` sẽ che mất service nào thực sự gọi API. Chỉ ghi `pdf-service` lại làm mất dấu người khởi tạo. Với delegation, support impersonation hoặc worker, nên giữ **chuỗi nguồn gốc ủy quyền** thích hợp và xác minh từ nguồn tin cậy. Không tin header `X-User-Id` do client tự khai.

## 5. Ghi bao nhiêu là đủ? Data minimization và bảo vệ log

Audit log cũng là **tài nguyên nhạy cảm**. Một tập log tập trung có thể chứa thông tin về hành vi người dùng, cấu trúc tenant, tên tài liệu hoặc sự kiện nhân sự. Nếu ghi quá chi tiết, hệ thống vô tình tạo ra một kho dữ liệu cần bảo vệ đặc biệt.

**Không ghi:**

- Mật khẩu, access/refresh token, cookie session, API key, khóa bí mật, mã OTP hay câu trả lời khôi phục tài khoản.
- Toàn bộ body request/response có thông tin nhân sự, hồ sơ y tế, số tài khoản, mức lương hoặc tài liệu nội bộ.
- URL query chứa token hoặc dữ liệu bí mật nếu chưa được làm sạch.
- Giá trị trước/sau của trường nhạy cảm chỉ để chứng minh rằng cập nhật đã diễn ra.
- Stack trace có chứa nội dung nhạy cảm vào audit event cho người xem log không có thẩm quyền.

**Nên ưu tiên:**

- Mã định danh ổn định có phạm vi và được kiểm soát truy cập; dùng pseudonym hóa khi phù hợp.
- `action` và `reasonCode` có tập giá trị được chuẩn hóa thay vì mô tả tự do từ client.
- Loại tài nguyên, tenant, phiên bản policy, ID bản ghi và ID phê duyệt cần truy vết.
- Metadata thay đổi như `changedFields: ["title", "status"]`, không chứa nội dung mới/cũ nếu không thực sự cần.
- Timestamp đáng tin cậy theo UTC, tương quan request, actor/subject đã xác minh.

### Mức độ nhạy cảm của chính reason code

Ví dụ `TENANT_MISMATCH` hoặc `DOCUMENT_CLASSIFIED_RESTRICTED` có thể giúp đội an ninh điều tra nhưng cũng có thể tiết lộ thông tin về đối tượng nếu bị lộ cho người gọi. Vì vậy **nội dung log và thông báo API không cần giống nhau**. Dùng quyền truy cập audit riêng, có thể phân quyền cho vận hành, bảo mật và kiểm toán theo mức tối thiểu cần thiết.

Nếu người dùng được quyền xem lịch sử thao tác của chính tài liệu, cần một **API lịch sử được phân quyền riêng**, không mở trực tiếp toàn bộ kho audit nội bộ.

## 6. Audit của Permit, Deny, Indeterminate và thực thi

Một hệ thống đáng tin phải phân biệt hai câu hỏi:

1. **Policy đã quyết định gì?**
2. **PEP và nghiệp vụ thực tế đã làm gì?**

| Policy result | Enforcement outcome | Audit cần phản ánh |
| --- | --- | --- |
| PERMIT | Dữ liệu được cấp phát hợp lệ | Quyết định Permit và sự kiện phát dữ liệu nếu chính sách yêu cầu |
| PERMIT | Database rollback vì version conflict | Permit hợp lệ nhưng action thất bại; không ghi “updated” |
| PERMIT | Không hoàn thành obligation mask/audit | Không được phát dữ liệu chưa bảo vệ; ghi lỗi enforcement phù hợp |
| DENY | Request bị chặn | Deny, reason code; không có thay đổi nghiệp vụ |
| NOT_APPLICABLE | Không policy cấp phép | Không thực thi; log thiếu policy/mapping phù hợp |
| INDETERMINATE | PDP timeout hoặc thiếu dữ kiện | Không thực thi; log lỗi đánh giá và cảnh báo vận hành |
| Chưa xác thực | Request bị chặn trước policy | Authentication failure; không tự dựng danh tính |
| Không tìm thấy resource | Không thực thi | Phân biệt không tồn tại thực với không được tiết lộ, theo chính sách log |

**Deny by default** và **fail closed** vẫn áp dụng. Khi không thể ra quyết định vì lỗi, không được chuyển kết quả thành Permit để giữ trải nghiệm. Tuy nhiên nên phân biệt lỗi vận hành với Deny thật để không làm sai số liệu kiểm toán hoặc khiến đội an ninh nghi ngờ nhầm người dùng.

### Obligations: khi audit là yêu cầu bắt buộc

Một policy có thể trả Permit kèm **obligation ghi audit**. PEP phải bảo đảm obligation này hoàn thành **trước thời điểm được định nghĩa trong hợp đồng**. Đối với truy cập dữ liệu cực kỳ nhạy cảm, có thể yêu cầu lưu audit bền vững trước khi trả response. Nếu audit store lỗi, API không được lén trả dữ liệu gốc rồi ghi audit sau.

Không phải mọi telemetry log đều là obligation bắt buộc. Cần phân biệt:

- **Audit bắt buộc:** thiếu thì không được hoàn thành hành động theo policy.
- **Telemetry best-effort:** dùng cho đo đạc và quan sát; lỗi telemetry không nhất thiết ngăn action, nếu chính sách không yêu cầu.
- **Audit của Deny:** nếu hệ thống ghi audit bị lỗi, action vẫn tuyệt đối **không được phép**; cần kênh cảnh báo vận hành phù hợp, không chuyển Deny thành Permit.

Tránh đặt yêu cầu khó bảo đảm như “gửi email đã đến người nhận” làm điều kiện tức thời nếu hệ thống không có cơ chế xác nhận. Đối với xử lý bất đồng bộ, có thể định nghĩa nghĩa vụ là **ghi bền vững một sự kiện cần gửi vào outbox**.

## 7. Ví dụ TypeScript: PEP tạo audit quyết định trước khi trả dữ liệu

Tình huống: user muốn xem hồ sơ nhân sự có `name` và `salary`. Người dùng thông thường chỉ được nhận tên; nhân viên payroll có thể được xem thêm lương. Policy trả Permit/Deny và yêu cầu audit; PEP phải **kiểm tra kết quả chính xác**, giảm dữ liệu trả về và không phát response khi audit bắt buộc không thành công.

Ví dụ dưới đây là pseudocode TypeScript độc lập framework. Các hàm tích hợp hạ tầng (`authenticate`, `loadMembership`, `loadEmployee`, `auditWriter`...) cần triển khai trong ứng dụng.

```ts
type Action = "employee.read";
type Role = "viewer" | "payroll";

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Employee = {
  id: string;
  tenantId: string;
  name: string;
  salary: number;
};

type Decision = {
  effect: "PERMIT" | "DENY";
  reasonCode: string;
  policyVersion: string;
};

type AuditEvent = {
  eventId: string;
  requestId: string;
  actorId: string;
  tenantId: string;
  action: Action;
  resourceId: string;
  eventType: "AUTHORIZATION_DECIDED";
  decision: Decision["effect"];
  reasonCode: string;
  policyVersion: string;
};

function decideRead(
  member: Membership,
  employee: Employee,
): Decision {
  if (!member.active || member.tenantId !== employee.tenantId) {
    return {
      effect: "DENY",
      reasonCode: "MEMBERSHIP_OR_TENANT_INVALID",
      policyVersion: "employee-v3",
    };
  }

  if (member.role !== "viewer" && member.role !== "payroll") {
    return {
      effect: "DENY",
      reasonCode: "ROLE_NOT_GRANTED",
      policyVersion: "employee-v3",
    };
  }

  return {
    effect: "PERMIT",
    reasonCode: "READ_AUTHORIZED",
    policyVersion: "employee-v3",
  };
}

async function readEmployee(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized(); // 401

  const requestId = trustedRequestId(request);
  let member: Membership | null;
  let employee: Employee | null;

  try {
    member = await loadMembership(
      principal.id,
      request.params.tenantId,
    );
    if (!member) return forbidden();

    // Nạp theo tenant đã xác minh, không tin tenantId trong body.
    employee = await loadEmployee({
      id: request.params.employeeId,
      tenantId: member.tenantId,
    });
    if (!employee) return notFound();
  } catch (error) {
    await reportOperationalFailureSafely(
      requestId, "ATTRIBUTE_LOAD_FAILED", error,
    );
    return serviceUnavailable();
  }

  const decision = decideRead(member, employee);

  const event: AuditEvent = {
    eventId: createEventId(),
    requestId,
    actorId: principal.id,
    tenantId: employee.tenantId,
    action: "employee.read",
    resourceId: employee.id,
    eventType: "AUTHORIZATION_DECIDED",
    decision: decision.effect,
    reasonCode: decision.reasonCode,
    policyVersion: decision.policyVersion,
  };

  if (decision.effect !== "PERMIT") {
    // Lỗi audit không bao giờ được biến DENY thành quyền đọc.
    try {
      await auditWriter.append(event);
    } catch (error) {
      await alertAuditFailureSafely(requestId, error);
    }
    return forbidden();
  }

  // Không trả dữ liệu gốc. Chỉ dựng response với field được cấp.
  const body =
    member.role === "payroll"
      ? { id: employee.id, name: employee.name, salary: employee.salary }
      : { id: employee.id, name: employee.name };

  try {
    // Policy ví dụ yêu cầu audit bắt buộc trước khi phát dữ liệu.
    await auditWriter.append(event);
  } catch (error) {
    await alertAuditFailureSafely(requestId, error);
    return serviceUnavailable();
  }

  return ok(body);
}
```

**Giới hạn của ví dụ:** đoạn policy minh họa giả định role `viewer`/`payroll` đã được nạp đáng tin cậy tại đúng tenant; một hệ thống thật còn phải kiểm tra quyền cấp **đối tượng cụ thể**, trạng thái membership và độ nhạy cảm cấp trường, mục đích sử dụng hoặc các điều kiện ABAC khác. Trong code thật, khi không tải được membership hoặc policy, phải phân biệt lỗi với tình huống thiếu quyền. Khi audit trả thành công, hợp đồng của `append` phải làm rõ đó là **ghi bền vững** hay chỉ đẩy vào bộ đệm tạm.

Khi dùng PDP ngoài tiến trình, phải kiểm tra schema decision ở runtime và phân biệt `INDETERMINATE`/timeout; không tin kiểu TypeScript là đủ. Mọi kết quả ngoài `PERMIT` hợp lệ đều phải **không phát dữ liệu**.

### Không dùng audit đồng nghĩa với business success

Audit `AUTHORIZATION_DECIDED / PERMIT` chỉ xác nhận policy cho phép đọc. Nếu bộ serialize hoặc kênh truyền phản hồi lỗi trước khi client nhận nội dung, không được tự suy ra `EMPLOYEE_READ_DELIVERED` từ event trên. Nếu nghiệp vụ yêu cầu đếm **truy cập được phát hành** hoặc **tải thành công**, cần định nghĩa riêng mốc xác nhận và giới hạn khả năng quan sát của server (ví dụ không thể chứng minh người dùng đã đọc nội dung sau khi response tới trình duyệt).

## 8. Thao tác ghi: audit phải nhất quán với transaction

Đối với action `invoice.approve`, `permission.grant` hoặc `document.delete`, audit có thể là bằng chứng trách nhiệm bắt buộc. Một lỗi thiết kế nguy hiểm:

```text
1. Kiểm tra authorization -> PERMIT.
2. UPDATE invoices SET state='approved'; COMMIT.
3. INSERT audit_event thất bại.
4. API báo lỗi nhưng invoice đã approved và không có dấu vết.
```

Nếu audit bắt buộc phải cùng tồn tại với thay đổi, nên ghi **bản ghi nghiệp vụ và audit trong cùng transaction** khi chúng ở cùng kho dữ liệu, hoặc dùng **transactional outbox** cho hệ thống audit nằm ngoài database.

```mermaid
flowchart TD
    A["Đã xác thực + PDP Permit"] --> B["BEGIN transaction"]
    B --> C["Khóa/kiểm tra state, version, quyền cần còn hiệu lực"]
    C --> D{"Hợp lệ?"}
    D -- "Không" --> X["ROLLBACK / DENY hoặc CONFLICT"]
    D -- "Có" --> E["Ghi thay đổi nghiệp vụ"]
    E --> F["Ghi audit row + outbox event"]
    F --> G{"Mọi thao tác thành công?"}
    G -- "Không" --> X
    G -- "Có" --> H["COMMIT"]
    H --> I["Trả kết quả đã commit"]
    I --> J["Worker chuyển outbox đến audit store / monitoring"]
```

Pseudocode TypeScript:

```ts
async function approveInvoice(request: Request) {
  const actor = await authenticate(request);
  if (!actor) return unauthorized();

  return db.transaction(async (tx) => {
    const invoice = await tx.invoices.findForUpdate(
      request.params.tenantId,
      request.params.invoiceId,
    );
    if (!invoice) return notFound();

    const membership = await tx.memberships.findActive({
      userId: actor.id,
      tenantId: invoice.tenantId,
    });
    const decision = authorizeApproval(membership, invoice);

    if (decision.effect !== "PERMIT") return forbidden();

    const changed = await tx.invoices.approveConditionally({
      id: invoice.id,
      tenantId: invoice.tenantId,
      expectedState: "submitted",
      expectedVersion: invoice.version,
      approverId: actor.id,
    });
    if (!changed) return conflict();

    const eventId = createEventId();
    await tx.auditEvents.insert({
      eventId,
      actorId: actor.id,
      action: "invoice.approve",
      tenantId: invoice.tenantId,
      resourceId: invoice.id,
      resourceVersion: invoice.version + 1,
      eventType: "BUSINESS_ACTION_COMMITTED",
      policyVersion: decision.policyVersion,
    });

    await tx.outbox.insert({
      eventId,
      eventType: "invoice.approved",
      resourceId: invoice.id,
    });

    return ok({ invoiceId: invoice.id });
  });
}
```

Đây là **pseudocode** cho một transaction thật: `findForUpdate`, `approveConditionally` và `db.transaction` không phải API của một thư viện cụ thể. Nếu việc ghi audit/outbox thất bại, transaction phải **rollback** cả cập nhật; nếu điều kiện cập nhật không còn khớp, không ghi sự kiện đã duyệt thành công. Nếu quyền/membership thay đổi đồng thời, cơ chế nhất quán của ứng dụng cần bảo đảm quyết định vẫn hợp lệ tại mốc commit theo chính sách.

**Chú ý về tên sự kiện:** ghi `BUSINESS_ACTION_COMMITTED` bên trong transaction là một **ý định ghi có điều kiện commit**. Nó chỉ tồn tại bền vững nếu commit thành công; worker hoặc hệ thống khác không được đọc/phát sự kiện này trước commit.

### Transactional outbox không có nghĩa giao hàng chính xác một lần

Worker có thể đọc lại cùng outbox row sau khi gửi nhưng trước khi đánh dấu đã gửi. Vì vậy audit sink hoặc consumer cần **idempotency theo `eventId`**, cơ chế retry, giám sát backlog và cách xử lý bản ghi lỗi. “Đã commit outbox” chứng minh sự kiện được xếp hàng bền vững, **không chứng minh nó đã được hệ thống audit bên ngoài nhận**.

Nếu chính sách yêu cầu audit tại hệ thống đích **trước khi thực hiện action**, chỉ commit outbox rồi trả thành công có thể **chưa đủ**. Cần thiết kế mức đảm bảo phù hợp, hoặc dùng cùng kho audit bền vững với transaction. Hợp đồng về nghĩa vụ audit phải diễn đạt chính xác tiêu chí hoàn thành.

### Request thất bại có cần audit không?

Có thể ghi một event như `BUSINESS_ACTION_FAILED` hoặc `APPROVAL_CONFLICT` ở kênh riêng sau rollback. Không cố ghi event “failed” vào transaction sắp rollback rồi nghĩ nó đã được lưu. Những event phục vụ điều tra lỗi có thể được gửi đến audit sink độc lập, với mức đảm bảo và khả năng thất bại được mô tả.

## 9. Request nhiều bước, service-to-service và tác vụ chạy nền

Trong hệ thống phân tán, một thao tác export có thể đi qua:

```text
Browser -> API Gateway -> Reports API -> Export Worker -> Object Storage
            requestId        jobId            exportId
```

Nếu chỉ ghi audit ở API Gateway, không biết worker đã thực hiện quyền nào, báo cáo nào được đọc, file có được tạo hay chưa. Nếu chỉ ghi ở worker, có thể thiếu người dùng đã khởi tạo và cơ chế ủy quyền.

**Nên giữ một chuỗi liên kết có kiểm soát:**

- `correlationId`: gom các bước của cùng công việc.
- `requestId`: phân biệt từng lời gọi đến service.
- `jobId`: đối chiếu một tác vụ bất đồng bộ.
- `actorId`: service/user thực hiện hop hiện tại.
- `delegatedSubjectId` và `delegationGrantId` nếu actor làm thay người dùng.
- `action`, `resourceId`, `tenantId`: áp vào đúng đối tượng và phạm vi.
- `decision` cùng `policyVersion` tại **mỗi điểm thực thi** có quyết định riêng.

Request có thể thành công khi **xếp job**, nhưng job vẫn thất bại sau đó. Audit nên phân biệt:

```text
EXPORT_JOB_ACCEPTED  -> hệ thống nhận và lưu job
EXPORT_JOB_STARTED   -> worker bắt đầu xử lý
EXPORT_JOB_BLOCKED   -> bị từ chối khi đánh giá quyền ở worker
EXPORT_JOB_COMPLETED -> file đã hoàn thành theo hợp đồng
DOWNLOAD_GRANTED     -> URL/tải file được phép cấp
```

Đừng viết `EXPORT_COMPLETED` khi mới tạo một queue message. Nếu quyền bị thu hồi trong lúc chờ, worker phải đánh giá lại theo chính sách; audit cần cho thấy việc **không thực thi** chứ không dùng grant cũ để âm thầm tiếp tục.

## 10. Bảo vệ audit log khỏi sửa đổi và truy cập trái phép

Một người có đặc quyền tác động đến dữ liệu nghiệp vụ có thể muốn xóa dấu vết. Vì vậy kho audit cần có cơ chế độc lập và ranh giới tin cậy phù hợp.

| Biện pháp | Ý nghĩa |
| --- | --- |
| **Append-oriented/immutable storage** | Hạn chế sửa/xóa sự kiện đã ghi; thay đổi dữ liệu audit phải có thủ tục đặc biệt |
| **Phân quyền tách biệt** | Người có quyền sửa nghiệp vụ không tự nhiên được sửa/xóa audit |
| **Kiểm soát tài khoản dịch vụ** | Worker ghi audit chỉ có quyền ghi cần thiết, không có quyền quản trị toàn kho |
| **Integrity checks** | Chữ ký, hash chain, đối chiếu với hệ thống độc lập hoặc cơ chế kiểm chứng phù hợp |
| **Timestamp đáng tin cậy** | Dùng thời gian server, ghi UTC, không tin `occurredAt` do client gửi |
| **Retention và xóa theo chính sách** | Giữ đủ cho kiểm toán; không giữ vô hạn trái quy định |
| **Encryption và quyền truy cập đọc** | Chỉ nhóm có thẩm quyền được xem thông tin về user và resource |
| **Monitoring** | Cảnh báo khi audit writer lỗi, outbox tồn đọng hoặc event bất thường |
| **Schema versioning** | Có thể đọc sự kiện cũ khi thay đổi cấu trúc |
| **Recovery / backup** | Khôi phục log và xác minh tính liên tục theo yêu cầu tổ chức |

**Không có kỹ thuật nào tự động tạo “bằng chứng không thể chối cãi” trong mọi tình huống.** Hash chain chỉ hữu ích khi khóa, mốc tham chiếu và kho lưu được bảo vệ; quyền admin quá rộng hoặc khả năng xóa cả chuỗi vẫn là rủi ro. Nên mô tả chính xác bảo đảm mà hệ thống thực sự cung cấp.

### Ai được xem audit?

Một `tenant_admin` có thể cần xem lịch sử thay đổi dữ liệu trong tenant A, nhưng không được đọc audit của tenant B hoặc các sự kiện bảo mật nội bộ ngoài thẩm quyền. API truy vấn audit cũng cần **authorization theo subject–action–resource–context** và lọc theo tenant/đối tượng.

Hệ thống nên tránh cho người dùng thường thấy chi tiết `DENY` của resource bị ẩn, vì điều đó có thể xác nhận sự tồn tại của tài liệu ngoài quyền.

## 11. Kiểm thử audit trong request lifecycle

Unit test của hàm tạo event không chứng minh audit thực sự chạy. Cần kiểm thử **điểm vào API**, các sự kiện được ghi bền vững, và cả sự vắng mặt của tác động phụ khi bị Deny hoặc lỗi.

| Ca | Yêu cầu hoặc lỗi | Kỳ vọng |
| --- | --- | --- |
| 1 | User A đọc tài liệu thuộc quyền | Có quyết định Permit; dữ liệu trả đúng phạm vi |
| 2 | User A sửa tài liệu của user B cùng role | Deny và có dấu vết phù hợp; tài liệu B không đổi |
| 3 | User tenant A yêu cầu resource tenant B | Không lộ dữ liệu; audit ghi nguyên nhân an toàn theo policy |
| 4 | Token không hợp lệ | Không gán danh tính giả; có thể ghi `AUTHENTICATION_FAILED` |
| 5 | PDP timeout | Không thực thi; có event/alert lỗi đánh giá |
| 6 | PDP trả `NOT_APPLICABLE` | Không mặc định Permit; có reason code phù hợp |
| 7 | Policy Permit nhưng nghĩa vụ mask thất bại | Không trả dữ liệu chưa mask; audit/alert enforcement |
| 8 | Policy Permit nhưng audit bắt buộc không ghi được trước khi đọc | Không phát response nhạy cảm |
| 9 | Update được Permit nhưng database conflict | Không ghi event `BUSINESS_ACTION_COMMITTED` |
| 10 | Insert audit/outbox thất bại cùng transaction | Rollback thay đổi nghiệp vụ |
| 11 | Client retry cùng yêu cầu sau timeout | Không nhân đôi nghiệp vụ; audit phân biệt retry nếu cần |
| 12 | Worker xử lý lại outbox cùng `eventId` | Sink không tạo sự kiện trùng theo hợp đồng idempotency |
| 13 | Job xuất file chờ lâu, grant bị thu hồi | Worker không vượt quyền; có event blocked/failure phù hợp |
| 14 | Client gửi `X-User-Id` hoặc `tenantId` giả | Audit dùng danh tính/phạm vi đã xác minh |
| 15 | Log/tracing chạy với debug | Không xuất token, cookie hoặc salary vào log |
| 16 | Người dùng A gọi API đọc audit tenant B | DENY theo chính sách audit |
| 17 | Thay đổi policy/schema | Event vẫn có version và consumer đọc đúng |
| 18 | Outbox tồn đọng/consumer lỗi | Có cảnh báo vận hành và cơ chế retry/reconcile |

Các test cần xác nhận **dữ liệu trong database, outbox, file export và audit sink**, không chỉ HTTP status. Với các sự kiện bắt buộc ghi bền vững, kiểm tra đúng mốc được coi là hoàn tất.

### Gợi ý test transaction bằng pseudocode

```ts
test("không approve invoice nếu ghi audit bắt buộc lỗi", async () => {
  auditRepository.failNextInsert("database unavailable");

  const res = await api.post("/invoices/INV-17/approve")
    .asAuthorizedApprover("user-mai");

  expect(res.status).not.toBe(200);
  expect(await invoices.stateOf("INV-17")).toBe("submitted");
  expect(await outbox.countFor("INV-17")).toBe(0);
});

test("Deny không tạo thay đổi hay sự kiện thành công", async () => {
  const res = await api.patch("/documents/D-20")
    .asUser("user-lan")
    .withBody({ title: "Modified" });

  expect(res.status).toBe(403);
  expect(await documents.titleOf("D-20")).not.toBe("Modified");
  expect(await audit.count({
    action: "document.update",
    eventType: "BUSINESS_ACTION_COMMITTED",
    resourceId: "D-20",
  })).toBe(0);
});
```

Đây là **test pseudocode**, cần thay các helper bằng framework và database cụ thể. Hãy kiểm tra thêm rằng sự kiện Deny có xuất hiện theo chính sách audit, không chỉ kiểm tra vắng mặt sự kiện thành công.

## 12. Bài tập tình huống

Một ứng dụng quản lý chi phí có hai tenant A và B. API xử lý:

- `expense.read`: xem yêu cầu thanh toán thuộc quyền.
- `expense.approve`: phê duyệt theo vai trò, hạn mức và quy tắc không tự duyệt.
- `expense.export`: xuất dữ liệu, yêu cầu audit bắt buộc trước khi phát file.
- `permission.grant`: cấp quyền theo phạm vi đã duyệt, phải lưu người cấp và bằng chứng phê duyệt.

**Tình huống A:** Minh, nhân viên tenant A, cố approve yêu cầu do chính mình tạo. Server trả `403`.

**Tình huống B:** Mai, quản lý A, được Permit approve E-21. Khi cập nhật, database phát hiện version cũ và rollback.

**Tình huống C:** Mai được Permit export E-21, nhưng audit store bắt buộc ngừng hoạt động.

**Tình huống D:** Worker PDF đọc E-21 thay mặt Mai; job được xếp lúc Mai còn quyền nhưng khi chạy thì quyền đã bị thu hồi.

**Hãy trả lời:**

1. Từng tình huống cần ghi decision event và execution event nào? Event nào **không được xuất hiện**?
2. Với A và B, vì sao hai request có thể cùng “không thành công” nhưng cần reason code khác nhau?
3. Với C, có được phát file rồi ghi audit sau không? Điều kiện nào quyết định?
4. Với D, audit cần lưu actor, delegated subject, grant, job ID và các quyết định ở từng hop thế nào?

### Gợi ý đáp án

| Tình huống | Quyết định và audit phù hợp |
| --- | --- |
| **A** | `AUTHORIZATION_DECIDED / DENY / SELF_APPROVAL_FORBIDDEN`; không có `EXPENSE_APPROVED` |
| **B** | `AUTHORIZATION_DECIDED / PERMIT`, sau đó `BUSINESS_ACTION_FAILED / STALE_VERSION`; không có event commit thành công |
| **C** | Không phát file nếu audit là nghĩa vụ phải hoàn thành trước export; ghi/alert lỗi enforcement phù hợp, không báo đã export |
| **D** | Worker phải kiểm tra quyền còn hiệu lực theo policy; ghi actor worker, người được đại diện Mai, grant/job/correlation IDs và outcome blocked nếu quyền đã mất |

Tình huống C cũng cho thấy sự khác biệt giữa **bản ghi audit bắt buộc đã được ghi bền vững** và **telemetry gửi bất đồng bộ theo best effort**. Phải biết nghĩa vụ của sản phẩm yêu cầu mốc nào, không dùng hai khái niệm như nhau.

## Ghi nhớ

**Ghi audit trong request lifecycle** phải phản ánh **ai thực hiện, hành động gì, trên tài nguyên/tenant nào, policy quyết định thế nào và kết quả thực tế ra sao**. Phân biệt quyết định `PERMIT/DENY` với việc hành động đã commit hoặc dữ liệu đã được phát. Audit cần bao phủ cả các request bị từ chối, lỗi đánh giá và tác vụ nền; phải giữ nguồn gốc actor/delegated subject, mã tương quan, phiên bản policy và những metadata thật sự cần thiết. Khi audit là nghĩa vụ bắt buộc, PEP phải thực thi đúng mốc theo hợp đồng; với thay đổi dữ liệu, dùng transaction/outbox và idempotency để tránh mất dấu hoặc ghi thành công giả. Cuối cùng, **audit log cũng là dữ liệu nhạy cảm**: không ghi bí mật, phải kiểm soát quyền đọc/sửa, tính toàn vẹn và thời gian lưu giữ.
