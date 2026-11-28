# Log actor: ghi đúng chủ thể thực hiện hành động trong phân quyền

## Mục tiêu bài học

Trong chương **Logging** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, bài này tập trung vào việc trả lời câu hỏi **“Ai đã thực sự khởi tạo hoặc thực hiện hành động này?”** khi ghi nhật ký bảo mật. Đây là nền tảng để giải thích các quyết định phân quyền theo **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**, đặc biệt trong RBAC, ABAC, quyền cấp đối tượng, cô lập tenant và các lời gọi giữa nhiều service.

Sau bài học, bạn có thể:

- Xác định **actor** đáng tin cậy trong request trực tiếp, lời gọi service-to-service, tác vụ nền và tình huống ủy quyền hoặc impersonation.
- Phân biệt actor với người dùng được đại diện (*effective subject*), service đang gọi, chủ sở hữu tài nguyên và người khởi tạo job trước đó.
- Thiết kế trường actor trong log theo cấu trúc thống nhất, đủ để truy vết quyết định **ALLOW/DENY** mà không ghi thừa dữ liệu nhạy cảm.
- Ghi actor tại đúng điểm thực thi phân quyền trên server; chống giả mạo danh tính qua header, payload hoặc log.
- Kiểm thử tính chính xác, đầy đủ và an toàn của actor log trong các luồng có tenant, delegation, background jobs và lỗi xác thực.

## 1. Actor là ai và vì sao phải ghi?

Giả sử hệ thống có API:

```http
PATCH /tenants/tenant-a/invoices/INV-42
Authorization: Bearer <access-token>
```

Một bản ghi như `"update invoice failed"` không cho biết ai đã gửi yêu cầu. Bản ghi `"userId=alice"` có vẻ cụ thể hơn nhưng vẫn chưa đủ: Alice có trực tiếp gọi API hay nhân viên hỗ trợ đang thao tác thay Alice? Có service nền dùng quyền của chính nó không? Và hành động đã **được cho phép**, **bị từ chối** hay **đã thực sự thay đổi dữ liệu**?

Trong bài này, **actor** được định nghĩa là **chủ thể đã được xác thực, chịu trách nhiệm khởi tạo hành động đang được ghi nhận**. Actor có thể là người dùng, tài khoản dịch vụ hoặc workload tự động. Khi hệ thống có ủy quyền, cần ghi rõ actor cùng các danh tính liên quan để tránh gán nhầm hành động cho người được đại diện.

Một sự kiện phân quyền có thể được hiểu theo mô hình:

```text
authorization_event = {
  actor,             // Ai thực sự khởi tạo hành động?
  effective_subject, // Quyền của ai đang được đánh giá?
  caller_service,    // Service nào trực tiếp gọi điểm thực thi?
  action,            // Hành động gì?
  resource,          // Đối tượng nào?
  context,           // Tenant và ngữ cảnh đáng tin cậy nào?
  decision           // ALLOW, DENY hoặc không thể xác định
}
```

Việc đăng nhập thành công chỉ xác nhận danh tính ở mức phù hợp; **nó không đồng nghĩa với việc actor có quyền thực hiện hành động**. Log cần phản ánh kết quả kiểm tra quyền từ server, thay vì coi token hợp lệ là bằng chứng đã được cho phép.

## 2. Phân biệt các danh tính dễ bị nhầm

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Actor** | Ai khởi tạo hành động đang xét? | Alice yêu cầu xuất báo cáo; hoặc `scheduler-worker` tự chạy đối soát |
| **Effective subject** | Chính sách kiểm tra quyền của ai? | Alice; hoặc khách hàng Bob khi admin được ủy quyền thao tác thay Bob |
| **Caller service / workload** | Thành phần nào trực tiếp gửi lời gọi? | `report-service` gọi `invoice-service` |
| **Initiated by** | Ai tạo ra tác vụ được xử lý sau đó? | Alice tạo job lúc 09:00, `export-worker` thực thi lúc 09:10 |
| **Resource owner** | Ai sở hữu dữ liệu bị thao tác? | Bob sở hữu hóa đơn `INV-42` |
| **Target user** | Tài khoản của ai bị thay đổi? | Admin khóa tài khoản của Bob |

**Resource owner và target user không phải actor chỉ vì họ xuất hiện trong tài nguyên.** Ví dụ admin khóa tài khoản Bob thì actor là admin, còn Bob là đối tượng chịu tác động.

Trong nhiều hệ thống, thuật ngữ `subject` được dùng chung cho người dùng/service đang xin quyền. Để log tránh mơ hồ, hãy **quy định rõ ý nghĩa của từng trường** và duy trì nhất quán qua mọi service. Không có một tên field bắt buộc cho mọi nền tảng; tính đúng đắn của quan hệ giữa các danh tính mới là điều quyết định.

### Bốn tình huống thường gặp

| Tình huống | Actor nên ghi | Danh tính bổ sung cần ghi |
| --- | --- | --- |
| Alice gọi API trực tiếp và dùng quyền của mình | `user:alice` | `effective_subject=user:alice`, tenant, action |
| Alice yêu cầu Report Service đọc hóa đơn qua Invoice Service | `user:alice` là actor của yêu cầu gốc | `caller_service=report-service`, `effective_subject=user:alice`, ngữ cảnh ủy quyền |
| Nhân viên hỗ trợ Carol impersonate Bob bằng quyền đã được cấp | `user:carol` | `effective_subject=user:bob`, chế độ impersonation, phiên ủy quyền, lý do công việc nếu chính sách yêu cầu |
| `settlement-worker` chạy theo lịch, không có người dùng | `service:settlement-worker` | `effective_subject=service:settlement-worker` hoặc danh tính hệ thống được policy xác định; job/run ID |

Không tự điền `actor=admin` cho tác vụ thiếu user, và cũng không tự điền actor bằng Bob trong ca impersonation. Điều đó khiến điều tra sai người thực hiện.

## 3. Lấy actor từ nguồn nào là đáng tin?

Actor log chỉ có giá trị khi danh tính được lấy từ **kết quả xác thực đã kiểm chứng**, ví dụ:

- Phiên đăng nhập đã được server kiểm tra và gắn với principal hiện hành.
- Access token đã xác thực chữ ký, issuer, audience, thời hạn, loại token và các điều kiện liên quan.
- Workload identity/mTLS đã chứng thực danh tính service trong ranh giới tin cậy được cấu hình.
- Ngữ cảnh impersonation/delegation được tạo bởi workflow có thẩm quyền, có giới hạn và có khả năng kiểm toán.

Không lấy actor trực tiếp từ các đầu vào do client tự cung cấp:

```http
X-User-Id: admin
X-Actor: ceo
X-Tenant-Id: other-tenant
```

Các header trên có thể hữu ích **sau khi** được một thành phần tin cậy chuẩn hóa và bảo vệ theo kiến trúc, nhưng **không phải bằng chứng danh tính khi tự do được client gửi vào**. Tại trust boundary, service cần kiểm chứng token hoặc ngữ cảnh ủy quyền, loại bỏ header dễ giả mạo và tạo lại thông tin danh tính đáng tin cậy.

Ví dụ đoạn xử lý thiếu an toàn:

```typescript
// SAI: client có thể tự khai X-Actor.
logger.info({
  action: "invoice:delete",
  actorId: request.headers["x-actor"],
  invoiceId: request.params.invoiceId
});
```

Cách tiếp cận đúng là truyền một `VerifiedAuthContext` đã được middleware xác thực tới logic phân quyền và logger:

```typescript
type Principal = {
  kind: "user" | "service";
  id: string;           // ID ổn định trong hệ thống định danh
  issuer?: string;      // Cần khi có nhiều nguồn danh tính
};

type VerifiedAuthContext = {
  actor: Principal;
  effectiveSubject: Principal;
  callerService?: Principal;
  tenantId: string;     // Phạm vi đã được xác minh, không chỉ từ URL
  delegationMode: "direct" | "on_behalf_of" | "impersonation" | "service";
};

// Được tạo bởi middleware đáng tin cậy, không đọc X-Actor từ client.
const auth: VerifiedAuthContext = await requireVerifiedContext(request);

logger.info({
  eventType: "authorization.context",
  actor: auth.actor,
  effectiveSubject: auth.effectiveSubject,
  callerService: auth.callerService,
  delegationMode: auth.delegationMode
});
```

**Lưu ý:** Đoạn ví dụ mô tả nguồn dữ liệu đáng tin và schema, chưa phải toàn bộ quy trình cấp quyền. Cần kiểm tra quyền cụ thể theo action, resource, tenant trước khi thực hiện thay đổi.

### Nếu xác thực thất bại thì ghi actor thế nào?

Khi credential không hợp lệ, server **chưa xác thực được actor**. Có thể ghi:

```json
{
  "event_type": "authentication.failure",
  "actor": null,
  "authenticated": false,
  "reason_code": "INVALID_TOKEN",
  "request_id": "req-71a"
}
```

Không lấy `sub` từ token chưa được xác minh rồi ghi như danh tính chắc chắn. Nếu cần phân tích dấu hiệu tấn công, ghi giá trị đầu vào đã xử lý an toàn vào trường riêng như `untrusted_claim` theo chính sách lưu trữ; không trộn nó với `actor.id` của chủ thể đã xác thực. Tuyệt đối không log nguyên access token.

## 4. Thiết kế sự kiện actor log có cấu trúc

Một log ứng dụng có thể là văn bản tự do, nhưng log phục vụ kiểm tra phân quyền nên có **schema ổn định**. Ví dụ quyết định từ chối tại Invoice Service:

```json
{
  "event_type": "authorization.decision",
  "timestamp": "2026-11-28T10:15:30Z",
  "request_id": "req-71a",
  "trace_id": "trace-8f2",
  "actor": {
    "kind": "user",
    "id": "usr-17",
    "issuer": "identity-provider"
  },
  "effective_subject": {
    "kind": "user",
    "id": "usr-17"
  },
  "caller_service": {
    "kind": "service",
    "id": "report-service"
  },
  "delegation_mode": "on_behalf_of",
  "action": "invoice:read",
  "resource": {
    "type": "invoice",
    "requested_id": "INV-42"
  },
  "tenant_id": "tenant-a",
  "decision": "DENY",
  "reason_code": "OBJECT_PERMISSION_DENIED",
  "policy_version": "authz-v12",
  "enforcement_point": "invoice-service"
}
```

| Trường | Giá trị phục vụ điều tra |
| --- | --- |
| `event_type`, `timestamp` | Loại sự kiện và thời điểm phát sinh; sử dụng thời gian UTC nhất quán |
| `actor.kind`, `actor.id` | Actor là người dùng hay service, định danh ổn định |
| `actor.issuer` | Tránh nhầm cùng một ID được cấp bởi hai hệ thống định danh |
| `effective_subject`, `delegation_mode` | Quyền của ai được áp dụng; có impersonation/ủy quyền hay không |
| `caller_service` | Service trực tiếp gửi yêu cầu đến nơi thực thi |
| `action`, `resource.type`, `resource.requested_id` | Hành động và định danh tài nguyên được yêu cầu |
| `tenant_id` | Ngữ cảnh tổ chức đã được xác minh và sử dụng khi quyết định |
| `decision`, `reason_code` | Kết quả của policy và mã lý do an toàn để phân loại |
| `policy_version`, `enforcement_point` | Chính sách/điểm kiểm tra đã đưa ra quyết định |
| `request_id`, `trace_id` | Liên kết các log thuộc cùng request và trace |

`requested_id` chỉ là **ID do caller yêu cầu**, không khẳng định tài nguyên có tồn tại. Điều này quan trọng khi server cố ý trả cùng `404` cho tài nguyên không tồn tại và tài nguyên tồn tại nhưng bị che giấu. Thông tin như owner thật, trạng thái tài nguyên và mã lý do chi tiết chỉ được ghi nếu cần và theo quyền truy cập của hệ thống log.

Phân biệt rõ:

- **Sự kiện quyết định phân quyền:** `authorization.decision` với `ALLOW`, `DENY` hoặc `INDETERMINATE`.
- **Sự kiện kết quả thao tác:** `invoice.updated`, `invoice.update_failed`... sau bước thực thi.

`ALLOW` chỉ có nghĩa policy **cho phép thử thực hiện**; nó không chứng minh dữ liệu đã được sửa hay phản hồi đã gửi thành công. Muốn biết kết quả nghiệp vụ phải đối chiếu event thao tác hoặc transaction tương ứng.

## 5. Ghi actor tại điểm kiểm tra quyền trên server

Giả sử Report Service nhận yêu cầu của Alice và gọi Invoice Service. **Invoice Service** sở hữu dữ liệu và là điểm thực thi chính sách (Policy Enforcement Point, PEP). Nó cần ghi actor từ `VerifiedAuthContext`, action, tenant, resource và kết quả đánh giá quyền.

```typescript
type PolicyDecision = {
  effect: "ALLOW" | "DENY" | "INDETERMINATE";
  reasonCode: string;
  policyVersion: string;
};

async function readInvoice(request: Request, response: Response) {
  // Middleware phải xác thực token, caller, ủy quyền và tenant.
  // Nếu xác thực lỗi, middleware ghi authn.failure với actor = null.
  const auth: VerifiedAuthContext = await requireVerifiedContext(request);
  const invoiceId = request.params.invoiceId;
  const requestedTenantId = request.params.tenantId;

  let decision: PolicyDecision;
  try {
    // Engine phải dùng thuộc tính tài nguyên đáng tin (owner/tenant),
    // kiểm tra RBAC/ABAC và quyền cấp đối tượng.
    decision = await policy.evaluate({
      actor: auth.actor,
      subject: auth.effectiveSubject,
      callerService: auth.callerService,
      action: "invoice:read",
      resourceType: "invoice",
      resourceId: invoiceId,
      tenantId: requestedTenantId,
      authenticatedTenantId: auth.tenantId
    });
  } catch {
    // Không biến lỗi của policy service thành ALLOW.
    decision = {
      effect: "INDETERMINATE",
      reasonCode: "POLICY_UNAVAILABLE",
      policyVersion: "unknown"
    };
  }

  await securityEvents.write({
    eventType: "authorization.decision",
    actor: auth.actor,
    effectiveSubject: auth.effectiveSubject,
    callerService: auth.callerService,
    delegationMode: auth.delegationMode,
    action: "invoice:read",
    resourceType: "invoice",
    requestedResourceId: invoiceId,
    tenantId: auth.tenantId,
    requestedTenantId,
    decision: decision.effect,
    reasonCode: decision.reasonCode,
    policyVersion: decision.policyVersion,
    requestId: request.context.requestId
  });

  if (decision.effect === "INDETERMINATE") {
    throw new ServiceUnavailableError();
  }
  if (decision.effect !== "ALLOW") {
    // Tài nguyên riêng tư: dùng mã lỗi chung để không tiết lộ tồn tại.
    throw new NotFoundError();
  }

  // Repository vẫn cần điều kiện tenant/quyền trên truy vấn.
  const invoice = await repository.findAllowedInvoice({
    id: invoiceId,
    tenantId: auth.tenantId,
    subject: auth.effectiveSubject
  });
  if (!invoice) throw new NotFoundError();
  return response.json({ id: invoice.id, amount: invoice.amount });
}
```

Đây là **mã minh họa**: `requireVerifiedContext`, `policy.evaluate` và `securityEvents.write` đại diện cho các thành phần phải được triển khai theo môi trường thực tế. Khi chính sách thất bại, hệ thống **không cho phép truy cập**, đồng thời giữ thông tin vận hành trong log nội bộ. Với thao tác nhạy cảm, cần xác định rõ mức bảo đảm về ghi audit trước khi cho thực hiện; xem phần 9.

Các quyết định triển khai quan trọng:

1. **Tạo ngữ cảnh xác thực một lần**, dùng xuyên suốt luồng xử lý; không để từng controller tự đọc actor từ header.
2. **Ghi tại nơi quyền thật sự được kiểm tra**, gồm service sở hữu dữ liệu, message handler và background worker; log ở API Gateway không thay thế PEP.
3. **Dùng cùng danh tính và ngữ cảnh** cho cả quyết định phân quyền và sự kiện log. Không để dữ liệu trong log do client tự khai khác với dữ liệu policy sử dụng.
4. **Tách quyết định và kết quả thao tác** để không nhầm một lần `ALLOW` với một lần cập nhật thành công.
5. **Giữ lỗi công khai tối thiểu**; không đưa actor, policy details hoặc reason code nội bộ vào phản hồi cho người không có quyền.

## 6. Actor qua chuỗi microservice và job bất đồng bộ

### 6.1. Lời gọi thay mặt người dùng (on-behalf-of)

```mermaid
sequenceDiagram
    autonumber
    actor U as Alice
    participant R as Report Service
    participant I as Invoice Service
    participant A as Authz / Policy
    participant L as Security Log
    U->>R: Yêu cầu xem hóa đơn
    Note over R: Xác thực Alice và ngữ cảnh tenant
    R->>I: Lời gọi với identity service và delegation đáng tin
    I->>A: actor=Alice, caller=Report, action, resource, tenant
    A-->>I: ALLOW hoặc DENY
    I->>L: Ghi actor, effective subject, caller, decision
    I-->>R: Phản hồi theo chính sách tiết lộ
    R-->>U: Kết quả hoặc lỗi
```

Mỗi hop có thể biết **service gọi trực tiếp** khác nhau, nhưng log có khả năng tương quan cần giữ được **actor gốc** và chuỗi ủy quyền được kiểm chứng. Không tự tin tưởng một chuỗi header `X-Original-User` truyền qua nhiều service. Chỉ truyền danh tính qua cơ chế đáng tin cậy phù hợp: token có audience đúng, token exchange, workload identity, ngữ cảnh được ký hoặc cơ chế nội bộ với ranh giới tin cậy được kiểm soát.

Các trường `trace_id` hoặc `correlation_id` giúp nối chuỗi sự kiện nhưng **không phải chứng cứ danh tính**. Giá trị correlation do client cung cấp phải được kiểm tra định dạng/độ dài hoặc thay bằng giá trị do hệ thống tạo trước khi ghi.

### 6.2. Background job có người khởi tạo trước đó

Alice nhấn “Xuất báo cáo”, hệ thống tạo job `job-77`. Mười phút sau, `export-worker` thực thi.

- **Sự kiện tạo job:** actor = Alice; action = `report:export:request`; result = job created.
- **Sự kiện worker thực thi:** actor = `service:export-worker`; action = `report:export:execute`; `initiated_by=user:alice`; `job_id=job-77`.
- **Nếu policy cho phép thực thi thay Alice:** ghi thêm effective subject và chứng cứ/quy tắc ủy quyền đang được sử dụng; kiểm tra thời điểm hiệu lực quyền theo chính sách nghiệp vụ.

Không ghi actor của job thực thi là Alice chỉ vì payload chứa `requestedBy=alice`. Payload cần được bảo vệ hoặc kiểm tra qua nguồn có thẩm quyền và **không tự cấp quyền** cho worker. Trong trường hợp job theo lịch hoàn toàn tự động, actor là workload; trường `initiated_by` có thể vắng mặt.

### 6.3. Impersonation và ủy quyền hành động

Carol là nhân viên hỗ trợ được quyền thao tác thay Bob. Log chỉ có `actor=bob` sẽ khiến người điều tra kết luận sai rằng Bob tự thực hiện hành động. Sự kiện cần nêu rõ:

```json
{
  "event_type": "authorization.decision",
  "actor": { "kind": "user", "id": "support-carol" },
  "effective_subject": { "kind": "user", "id": "customer-bob" },
  "delegation_mode": "impersonation",
  "delegation_session_id": "imp-204",
  "action": "account:profile:update",
  "resource": { "type": "user-profile", "requested_id": "customer-bob" },
  "decision": "ALLOW",
  "reason_code": "IMPERSONATION_APPROVED"
}
```

Việc ghi actor đầy đủ hỗ trợ kiểm toán **separation of duties** (phân tách nhiệm vụ), kiểm tra quyền impersonation và điều tra thao tác có rủi ro cao. Tuy nhiên, log không thể tự chứng minh ủy quyền là hợp lệ; server vẫn cần kiểm tra quyền, mục đích, thời hạn và phạm vi trong chính sách hiện hành.

## 7. An toàn và quyền riêng tư của actor log

Log actor là dữ liệu có giá trị bảo mật và đôi khi chứa dữ liệu cá nhân. Một sự kiện đúng vẫn có thể trở thành nguy cơ nếu log bị đọc trái phép hoặc bị thay đổi.

| Nguy cơ | Cách xử lý phù hợp |
| --- | --- |
| Ghi token, cookie, session secret hoặc API key vào log | Chỉ ghi ID chủ thể đã xác thực, loại credential/kết quả nếu cần; **không** ghi secret |
| Dùng email, số điện thoại hoặc tên thật làm khóa truy vết | Ưu tiên ID ổn định, có thể dùng mã tham chiếu/pseudonym theo chính sách dữ liệu |
| User chèn xuống dòng hoặc JSON giả vào log | Dùng logging có cấu trúc, encode giá trị, giới hạn kích thước và chuẩn hóa trường được phép |
| Log tập trung cho phép mọi tenant đọc sự kiện của nhau | Phân quyền truy cập log theo nhiệm vụ/tenant, giới hạn quyền quản trị và truy vấn |
| Log có thể bị sửa hoặc xóa | Gửi tới hệ thống thu thập độc lập, bảo vệ quyền ghi/xóa; dùng lưu trữ bất biến hoặc chống sửa đổi khi yêu cầu |
| Log quá lâu hoặc quá chi tiết | Đặt chính sách retention, che/mã hóa dữ liệu phù hợp, giới hạn mục đích sử dụng |
| Actor ID không duy nhất giữa các identity provider | Ghi hoặc liên kết issuer, namespace và ID; tránh đồng nhất hai người chỉ vì cùng chuỗi `sub` |

Không ghi toàn bộ JWT claims, user object, request body hay dữ liệu khách hàng để “cho đủ context”. **Dữ liệu tối thiểu nhưng có nghĩa** tốt hơn một log khổng lồ khó bảo vệ.

### Tránh log injection

Nếu một resource ID do client gửi là `"INV-1\nactor=admin"`, logger nối chuỗi có thể tạo hai dòng giả:

```text
authorization denied invoice=INV-1
actor=admin
```

Sử dụng JSON logger hoặc định dạng có escaping chuẩn, định nghĩa field cố định và giới hạn độ dài. Khi cần ghi giá trị do client cung cấp, xác định rõ đó là `requested_resource_id` hoặc dữ liệu không tin cậy. Tuyệt đối không cho client ghi đè các trường tin cậy `actor`, `decision`, `policy_version`.

## 8. Độ chính xác của log khi xảy ra lỗi

### 8.1. Ghi cả ALLOW và DENY theo chính sách

Chỉ ghi `DENY` khiến thiếu bối cảnh những truy cập thực sự đã được phép. Chỉ ghi `ALLOW` khiến khó phát hiện thử dò quyền. Một chiến lược logging dựa trên mức rủi ro thường gồm:

- Quyết định **DENY** bất thường, nhiều lần vượt tenant/object hoặc hành động nhạy cảm.
- Quyết định **ALLOW** cho thao tác có rủi ro cao: cấp quyền, export, impersonation, xóa dữ liệu, thay đổi chính sách.
- Kết quả nghiệp vụ của thao tác đã được phép, kể cả khi thất bại sau authorization.
- Sự kiện **INDETERMINATE** khi không thể lấy policy hoặc dữ liệu cần thiết để quyết định.

Với các thao tác đọc khối lượng rất lớn, lưu lượng log có thể được thiết kế theo yêu cầu giám sát và mức rủi ro. Không dùng sampling bừa bãi cho sự kiện kiểm toán bắt buộc.

### 8.2. Nếu hệ thống ghi log bị lỗi

Không có một hành vi bắt buộc cho mọi mức độ rủi ro:

- Với **thao tác rủi ro cao có yêu cầu audit bắt buộc**, có thể cần ghi bền vững hoặc đưa event vào outbox trong cùng transaction trước khi hoàn tất; nếu không bảo đảm, hệ thống từ chối hoặc hoãn thao tác theo chính sách.
- Với **telemetry thông thường**, có thể sử dụng hàng đợi, retry, bộ đệm giới hạn và cảnh báo lỗi để tránh làm sập toàn bộ ứng dụng; cần đánh giá rủi ro mất log.
- Với **lỗi của policy decision point**, phải **từ chối mặc định** việc cấp quyền. Việc logging có thành công hay không không được biến một quyết định thiếu dữ liệu thành ALLOW.

Một request có thể được xử lý nhiều lần do retry. Dùng `event_id` hoặc `request_id` ổn định cùng `attempt_id` khi phù hợp để phục vụ chống trùng và phân biệt các lần thử; đừng mặc định rằng cùng request ID đồng nghĩa một hành động chỉ chạy một lần.

## 9. Ma trận kiểm thử actor log

Chuẩn bị hai user **Alice/Bob**, hai tenant **A/B**, workload `report-service`, `export-worker` và tài khoản hỗ trợ **Carol**. Kiểm tra cả **quyết định phân quyền** lẫn **sự kiện được ghi**, không chỉ HTTP response.

| Tình huống | Kỳ vọng đối với actor log |
| --- | --- |
| Alice đọc tài nguyên được phép trong tenant A | `actor=user:alice`, `effective_subject=user:alice`, action và tenant đúng, decision=ALLOW |
| Alice sửa tài nguyên của Bob khi thiếu quyền | Actor vẫn là Alice, decision=DENY; không thay actor thành owner Bob |
| Alice yêu cầu tài nguyên ở tenant B | Ghi actor Alice và ngữ cảnh yêu cầu; decision=DENY, không tiết lộ dữ liệu tenant B trong phản hồi |
| Request dùng token giả mạo nhưng tự khai `X-Actor: admin` | Không ghi admin là actor đã xác thực; authentication failure có actor=null |
| Report Service gọi Invoice Service thay Alice | Có cả actor gốc Alice, caller service Report và effective subject Alice; decision do Invoice Service ghi |
| Carol impersonate Bob đúng quy trình | Actor Carol, effective subject Bob, có delegation mode/session phù hợp |
| Tác vụ `export-worker` do Alice khởi tạo trước đó | Actor tại thời điểm thực thi là worker, `initiated_by=alice` đáng tin; không nhầm hai hành động |
| Worker chạy tự động không có user | Actor=service identity; không tạo user giả hoặc mặc định admin |
| Thiếu quyền do membership vừa bị thu hồi | Event ghi quyết định mới dựa vào policy hiện hành, không dựa actor/role cũ bị cache vô hạn |
| Policy service timeout | Decision=INDETERMINATE hoặc mã lỗi nội bộ tương đương, không cấp quyền |
| Client gửi resource ID có CRLF/JSON giả | Một event có cấu trúc hợp lệ; không tạo thêm trường actor/decision giả |
| Retry cùng request | Có thể truy vết từng attempt, không nhầm nhiều event là một thao tác đã thực hiện |
| Logger hoặc audit store lỗi khi thao tác rủi ro cao | Ứng xử theo chính sách audit durability; không báo thao tác hoàn tất nếu điều kiện bắt buộc chưa đạt |

### Ví dụ kiểm thử tích hợp (pseudocode)

```typescript
// Alice cố gắng đọc hóa đơn của Bob.
await asUser("alice").get("/tenants/A/invoices/BOB-INV-1");

const event = await securityLog.findLatest({
  eventType: "authorization.decision",
  action: "invoice:read"
});

expect(event.actor).toEqual({ kind: "user", id: "alice" });
expect(event.effectiveSubject.id).toBe("alice");
expect(event.tenantId).toBe("A");
expect(event.decision).toBe("DENY");
expect(event.resource.requestedId).toBe("BOB-INV-1");
expect(event).not.toHaveProperty("accessToken");

// Thử lại cùng request với X-Actor giả phải không đổi actor.
// Impersonation, retry và worker-only cần có test riêng.
```

Ví dụ giả định có bộ công cụ truy vấn security log phục vụ kiểm thử. Trong sản phẩm thực tế, chỉ các tài khoản kiểm thử/điều tra được phân quyền mới có thể truy cập event này.

## 10. Bài tập vận dụng

Một công ty có ứng dụng quản lý hợp đồng:

1. Nhân viên **Minh** yêu cầu xem hợp đồng `C-120`.
2. `document-service` gọi `contract-service` để tải tài liệu thay Minh.
3. Nhân viên hỗ trợ **Lan** được phép impersonate Minh trong phiên xử lý sự cố và thử tải `C-121`.
4. Một job `indexer-worker` chạy ban đêm để lập chỉ mục các hợp đồng đã được cấp quyền xử lý.

Hiện log chỉ ghi:

```text
GET /contracts/C-120 status=200
GET /contracts/C-121 status=403
index C-120 ok
```

Hãy bổ sung schema actor log để trả lời: ai khởi tạo từng request, service nào thực thi, effective subject là ai, tenant và đối tượng nào đang được xử lý, quyền đã được đánh giá ra sao, và thao tác nghiệp vụ cuối cùng thành công hay thất bại.

Gợi ý tự kiểm tra: đối với ca impersonation, log phải giữ được **actor=Lan** và **effective_subject=Minh**, không quy hành động cho Minh; đối với job ban đêm, actor phải là **indexer-worker**, còn `initiated_by` chỉ được ghi khi có nguồn xác thực và thật sự có người khởi tạo. Cân nhắc trường hợp credential không hợp lệ, dữ liệu tenant khác, logging service lỗi và hành vi retry.

**Điểm cần nhớ:** Log actor có ích khi nó phản ánh **danh tính đã được xác thực và vai trò thực tế trong lời gọi**, gắn với **action, resource, tenant, quyết định policy và kết quả thao tác**. Đừng để dữ liệu client tự khai, impersonation hoặc lời gọi qua nhiều service làm mất dấu người thực hiện; đồng thời bảo vệ chính nhật ký như một nguồn dữ liệu nhạy cảm.
