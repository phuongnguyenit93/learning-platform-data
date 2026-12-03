# Traceability của hành động

**Traceability của hành động** là khả năng truy vết một thao tác từ **chủ thể khởi xướng**, qua các quyết định xác thực và phân quyền, đến **những hệ thống thực thi, dữ liệu bị thay đổi và kết quả cuối cùng**. Khi có sự cố, hệ thống phải đủ bằng chứng để trả lời: *Ai hoặc workload nào đã yêu cầu việc gì? Thay mặt ai? Đối với tài nguyên nào? Tại thời điểm nào? Dựa trên quyền nào? Những bước nào thực sự hoàn tất, thất bại hay bị thử lại?*

Trong chương **Accountability** của module **Secure Design Principles**, traceability giúp biến những nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xác định ranh giới tin cậy, giảm bề mặt tấn công và xử lý lỗi bảo vệ hệ thống** thành bằng chứng có thể kiểm tra. Không thể quy trách nhiệm chỉ từ một dòng log như `request completed` hoặc từ việc tìm thấy một access token trong lịch sử request.

Traceability **không đồng nghĩa với giám sát mọi nội dung người dùng**. Thiết kế tốt ghi đúng những dữ kiện cần để giải thích và kiểm toán hành động, bảo vệ tính toàn vẹn của dấu vết, đồng thời **giảm thu thập dữ liệu cá nhân và tuyệt đối tránh ghi credential thô**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **application log**, **audit trail**, **distributed trace**, **business event** và **change history**; hiểu loại bằng chứng mỗi hệ thống có thể và không thể cung cấp.
2. Thiết kế một bản ghi hành động theo cấu trúc **actor – onBehalfOf – action – resource – decision – outcome – context** với các định danh để liên kết giữa service.
3. Truy vết hành động qua API Gateway, PDP/PEP, microservice, queue, scheduler, worker và dịch vụ bên thứ ba, kể cả khi message bị retry hoặc đến ngoài thứ tự.
4. Bảo vệ nguồn gốc, tính đầy đủ, tính toàn vẹn, thời gian và quyền truy cập dấu vết; phát hiện khoảng trống và dấu hiệu can thiệp.
5. Chọn cách ghi audit an toàn khi có transaction, lỗi mạng hoặc collector không khả dụng; cân bằng yêu cầu bảo mật với tính sẵn sàng theo loại hành động.
6. Xây dựng truy vấn điều tra, bộ kiểm thử và checklist để review kiến trúc trước khi triển khai.

## 1. Một hành động có thể đi qua nhiều hệ thống

**Tình huống:** nhân viên kế toán An duyệt yêu cầu chi phí `REQ-204` tại ứng dụng SaaS. Luồng này có thể gồm:

1. Trình duyệt gửi lệnh `POST /expenses/REQ-204/approve`.
2. Gateway xác thực token và chuyển request tới `expense-service`.
3. Service xác minh tenant, trạng thái hiện tại và quyền `expense.approve` qua policy.
4. Database cập nhật `SUBMITTED → APPROVED`.
5. Outbox phát sự kiện `ExpenseApproved`; queue chuyển nó sang worker.
6. Worker thông báo cho hệ thống kế toán và nhận kết quả xác nhận.

Một dòng `HTTP 200` ở Gateway **không chứng minh** mọi bước đã hoàn thành. Một message `ExpenseApproved` trong queue cũng **không chứng minh** nhân viên An có quyền phê duyệt; nó chỉ cho biết một producer đã tạo thông điệp có tên đó. Cần liên kết các bằng chứng với nhau.

```mermaid
sequenceDiagram
    autonumber
    actor U as An - người khởi xướng
    participant G as API Gateway
    participant S as Expense Service / PEP
    participant P as Authorization PDP
    participant DB as Transaction DB + Outbox
    participant Q as Event Broker
    participant W as Accounting Worker
    U->>G: Approve REQ-204 (request ID)
    G->>G: Xác minh principal
    G->>S: Lệnh + identity context tin cậy
    S->>P: Subject, action, resource, context
    P-->>S: Permit / Deny + decision ID
    alt Permit và điều kiện nghiệp vụ hợp lệ
        S->>DB: State transition + audit intent + outbox
        DB-->>S: Commit + resource version
        S-->>G: APPROVED
        G-->>U: Phản hồi
        DB->>Q: Publish event ID, causation ID
        Q->>W: Event (có thể nhận lặp)
        W->>W: Xác thực nguồn, chống xử lý lặp
        W-->>Q: Acknowledge
    else Từ chối hoặc lỗi
        S-->>G: Deny / Conflict / Error
        G-->>U: Phản hồi tương ứng
    end
```

Để điều tra, cần nhìn được **cả quyết định**, **thay đổi đã commit**, **tác vụ bất đồng bộ** và **kết quả thực tế**. Không nên giả định các bước này hoàn tất cùng lúc.

## 2. Log, trace, audit và business event: dùng đúng mục đích

| Loại dữ liệu | Câu hỏi chính | Ví dụ | Giới hạn |
|---|---|---|---|
| **Application/diagnostic log** | Thành phần nào đang làm gì, lỗi gì? | `db timeout`, `queue lag=12s` | Có thể bị sampling, thiếu ngữ cảnh actor, thay đổi theo phiên bản |
| **Distributed trace** | Yêu cầu đi qua service/span nào, mất bao lâu? | `trace_id`, `span_id`, dependency latency | Không mặc nhiên là bằng chứng nghiệp vụ; trace có thể bị lấy mẫu hoặc mất |
| **Audit trail** | Ai thực hiện/được phép thực hiện hành động quan trọng và kết quả là gì? | `expense.approve`, actor, resource, decision, outcome | Cần bảo đảm nguồn gốc, retention, toàn vẹn và quyền xem; không phải mặc định đáng tin chỉ vì có tên “audit” |
| **Business event** | Trạng thái nghiệp vụ nào đã xảy ra? | `ExpenseApproved`, resource version | Có thể phục vụ workflow, không tự ghi đủ actor/policy/evidence |
| **Change history** | Giá trị nào thay đổi từ trước sang sau? | `state: SUBMITTED → APPROVED` | Không tự giải thích ai được quyền hoặc lệnh nào gây thay đổi |
| **Security alert** | Điều gì có vẻ bất thường/cần xử lý? | Nhiều lần cấp quyền admin, sửa policy đột biến | Cảnh báo là nhận định phân tích; cần bằng chứng gốc để kiểm chứng |

**Audit trail phục vụ accountability; distributed trace phục vụ quan sát luồng xử lý.** Hai hệ thống có thể liên kết qua `trace_id` nhưng không nên thay thế nhau. Ví dụ nếu tracing chỉ lưu 1% request, audit bắt buộc của thao tác đổi IAM vẫn phải được ghi theo chính sách, không được bị mất theo tỷ lệ lấy mẫu của tracing.

### 2.1. Ba mức “có bằng chứng”

Một hệ thống trưởng thành nên phân biệt:

- **Đã nhận lệnh:** API nhận request, chưa chắc lệnh được phép hoặc thực thi.
- **Đã quyết định:** cơ chế kiểm tra xác thực/phân quyền trả Allow/Deny, chưa chắc dữ liệu đã commit.
- **Đã thực thi:** thao tác nghiệp vụ hoặc side effect hoàn thành và có dấu vết trạng thái; có thể cần xác nhận từ hệ thống ngoài.

Khi một giao dịch thất bại giữa các bước, audit phải phản ánh đúng **outcome** (chẳng hạn `DENIED`, `COMMITTED`, `FAILED_AFTER_COMMIT`, `PENDING_EXTERNAL_CONFIRMATION`), tránh ghi `SUCCESS` chỉ vì controller đã gọi hàm không ném lỗi ngay.

## 3. Định nghĩa cấu trúc bản ghi hành động

Một audit event nên có những nhóm thông tin ổn định và được bảo vệ theo mục đích:

| Nhóm | Trường ví dụ | Vì sao cần? |
|---|---|---|
| **Định danh sự kiện** | `event_id`, `schema_version`, `event_type` | Chống nhầm lẫn/nhận trùng, thay đổi schema có kiểm soát |
| **Người/nguồn khởi xướng** | `actor_id`, `actor_type`, `authn_method` | Biết user, service, scheduler hay admin nào khởi phát |
| **Ủy quyền/delegation** | `on_behalf_of`, `delegation_id`, `workload_id` | Phân biệt actor cuối và principal yêu cầu ban đầu |
| **Hành động/tài nguyên** | `action`, `resource_type`, `resource_id`, `tenant_id` | Xác định chính xác đối tượng và phạm vi ảnh hưởng |
| **Quyết định** | `decision`, `policy_version`, `decision_id` | Biết vì sao hành động được phép/từ chối ở mức có thể kiểm toán |
| **Kết quả** | `outcome`, `before_version`, `after_version`, `error_class` | Phân biệt quyết định với kết quả commit/side effect |
| **Liên kết luồng** | `correlation_id`, `trace_id`, `causation_id`, `job_id` | Nối các sự kiện phân tán và tác vụ bất đồng bộ |
| **Thời gian/nguồn** | `occurred_at`, `recorded_at`, `service_id`, `environment` | Xác định mốc xử lý, nguồn phát và độ trễ ghi nhận |

Không phải sự kiện nào cũng cần mọi trường. Bản ghi phải **đủ thông tin để chứng minh điều đã diễn ra** nhưng tránh sao chép payload nhạy cảm nếu không cần. Với thao tác đổi quyền, `old_role` và `new_role` có thể cần; với thao tác đọc dữ liệu, chỉ cần mã tài nguyên và số lượng hàng thay vì toàn bộ nội dung.

### 3.1. Ví dụ audit event có cấu trúc

```json
{
  "schema_version": 1,
  "event_id": "audit-7f1c",
  "event_type": "expense.approve.committed",
  "occurred_at": "2026-12-03T04:12:01.328Z",
  "recorded_at": "2026-12-03T04:12:01.390Z",
  "actor": {
    "type": "human",
    "id": "user:an",
    "authentication_level": "mfa"
  },
  "executing_workload": "expense-service",
  "on_behalf_of": "user:an",
  "action": "expense.approve",
  "resource": {
    "type": "expense-request",
    "id": "REQ-204",
    "tenant_id": "alpha",
    "version_before": 8,
    "version_after": 9
  },
  "authorization": {
    "decision": "Permit",
    "decision_id": "dec-f87a",
    "policy_version": "expense-policy-v12"
  },
  "outcome": "COMMITTED",
  "correlation_id": "corr-4f92",
  "trace_id": "trace-9ad2",
  "causation_id": "command-52ac",
  "source": {
    "service": "expense-service",
    "environment": "production"
  }
}
```

Đây là **schema minh họa**, các mã được rút ngắn cho dễ đọc chứ không theo chiều dài tiêu chuẩn trace thực tế. Không tự giả định các trường trên đã được xác thực: `actor` và `on_behalf_of` phải đến từ principal và ngữ cảnh ủy quyền **được kiểm chứng**, không chép nguyên từ JSON của client.

Một trường `actor_id=user:an` **không tự chứng minh con người An thật sự bấm nút** nếu tài khoản đã bị chiếm, token bị đánh cắp hoặc nhân viên hỗ trợ có chức năng impersonation. Audit cần ghi thêm mức xác thực, cơ chế ủy quyền và bằng chứng liên quan trong giới hạn quyền riêng tư.

## 4. Thiết kế định danh tương quan và quan hệ nhân quả

Một số ID có mục đích khác nhau, không nên gộp thành một:

| Định danh | Mục đích | Đặc tính cần lưu ý |
|---|---|---|
| `request_id` | Nhận diện một lần nhận HTTP request | Một thao tác có thể có nhiều request do retry |
| `trace_id` | Liên kết các span trong một lần xử lý phân tán | Có thể đi qua nhiều service; thường phục vụ telemetry, không phải authorization |
| `span_id` | Nhận diện đoạn xử lý con | Một trace chứa nhiều span, có parent/child |
| `correlation_id` | Gom nhiều request/job liên quan đến cùng quy trình | Có thể sống lâu hơn một trace; phải được chuẩn hóa |
| `causation_id` | Chỉ sự kiện/lệnh trực tiếp gây ra bước hiện tại | Giúp suy dựng đồ thị nguyên nhân, kể cả qua queue |
| `event_id` | Phân biệt một sự kiện đã phát | Hỗ trợ deduplication; không thay chữ ký/xác thực nguồn |
| `idempotency_key` | Nối các lần thử cùng thao tác để tránh thực thi lặp | Phải gắn với scope, principal và tham số; không tự là bằng chứng quyền |
| `resource_version` | Xác định phiên bản dữ liệu trước/sau chuyển đổi | Giúp phát hiện thứ tự commit và lost update |

**Trace ID không phải chứng minh danh tính.** Một client có thể tự tạo `traceparent` hoặc `X-Correlation-ID`; hệ thống có thể chấp nhận chúng để hỗ trợ quan sát **sau khi kiểm tra định dạng, giới hạn kích thước và ranh giới tin cậy**, hoặc sinh ID mới ở edge. Không dùng ID có nguồn từ client để quyết định quyền hoặc tin rằng một span do service khác tạo là hợp lệ.

### 4.1. Thời gian và thứ tự không đơn giản là timestamp

Trong hệ thống phân tán, đồng hồ có độ lệch, message có thể gửi lại hoặc xử lý trễ. Vì thế:

- Lưu `occurred_at` từ nguồn tạo sự kiện và `recorded_at` từ hệ thống nhận để quan sát trễ truyền/ghi.
- Đồng bộ thời gian giữa node, giám sát lệch đồng hồ; ưu tiên thời điểm server so với thời gian client tự khai.
- Dùng `aggregate_version`/sequence từ nguồn có thẩm quyền để xác định thứ tự thay đổi **của một đối tượng**.
- Dùng `causation_id` và parent-child span để nhận diện quan hệ nhân quả; không suy ra “sự kiện A gây B” chỉ vì timestamp A nhỏ hơn B.
- Khi khôi phục sau lỗi, phân biệt thứ tự **phát sinh**, **commit**, **phát hành** và **nhận** sự kiện.

**Không mặc định có một đồng hồ hoặc thứ tự tổng quát trên toàn hệ thống.** Nếu nghiệp vụ cần tính thứ tự nghiêm ngặt, phải thiết kế nguồn sequence/transaction có thẩm quyền và kiểm soát concurrency.

## 5. Danh tính qua chuỗi service: ai khởi xướng, ai thực thi?

Một hành động có thể được kích hoạt bởi nhân viên, sau đó được thực hiện bởi workload. Cần lưu cả hai vai trò một cách rõ ràng:

```text
Initiator (chủ thể bắt đầu): user:an
Authenticated caller tại service B: workload:expense-service
Delegation/on-behalf-of (nếu được xác thực): user:an
Executing actor tại bước hiện tại: workload:accounting-worker
Business action: expense.approve / accounting.record
Resource: expense:REQ-204
```

Với mỗi hop, câu hỏi là: **service đích xác thực service gọi và xác minh quyền thực hiện hành động thay mặt ai như thế nào?**

- Access token cần đúng `issuer`, `audience`, scope, hạn sử dụng và các ràng buộc áp dụng; không truyền bừa token của user tới mọi service.
- Danh tính workload qua mTLS hoặc cơ chế machine identity chỉ chứng minh *service nào đang gọi*, không tự chứng minh service đó được duyệt một yêu cầu tùy ý thay mặt user.
- Trường `X-User-Id`, `X-Tenant-Id`, `X-Actor` hoặc message payload do bên ngoài gửi không phải nguồn authority nếu chưa xác minh ở trust boundary.
- Với tác vụ đã chuyển thành job nền, cần mô hình ủy quyền có phạm vi rõ: subject ban đầu, hành động được cho phép, tenant, thời hạn, điều kiện thu hồi, nguồn phát và ID lệnh. Không đưa access/refresh token thô vào queue chỉ để worker “biết user là ai”.
- Nếu thao tác chạy bởi scheduler mà không có user trực tiếp, ghi `actor_type=system`, `service_account` hoặc `schedule_id`; không gán bừa tên một quản trị viên làm người thao tác.

### 5.1. Impersonation và delegated administration

Đôi khi nhân viên hỗ trợ có quyền “xem dưới góc nhìn khách hàng”. Audit phải ghi **người vận hành thực sự**, **người dùng được mạo danh hợp lệ**, lý do, phạm vi, thời hạn và phê duyệt nếu cần.

Ví dụ:

```json
{
  "actor": "support-agent:17",
  "acting_as": "customer:81",
  "delegation_type": "approved_support_impersonation",
  "delegation_reference": "support-case:SC-90",
  "action": "customer.profile.read",
  "resource": "customer:81",
  "outcome": "ALLOWED_AND_EXECUTED"
}
```

Nếu audit chỉ ghi `customer:81`, hệ thống có thể quy nhầm trách nhiệm cho khách hàng. Quyền impersonation phải bị giới hạn, giám sát và được kiểm tra theo chính sách riêng.

## 6. Traceability qua message, queue và tác vụ nền

Hệ thống bất đồng bộ tách thời điểm người dùng yêu cầu và thời điểm dữ liệu thay đổi. Worker có thể xử lý sau nhiều phút, chạy trên service identity khác, retry hoặc nhận một message nhiều lần.

### 6.1. Đường đi và các mối nối

```mermaid
flowchart LR
    A["HTTP command: command-52ac"] --> B["DB commit: expense v9"]
    B --> C["Outbox: event-1001"]
    C --> D["Broker delivery #1"]
    C --> E["Broker redelivery #2"]
    D --> F["Worker processing: attempt-1"]
    E --> G["Worker processing: attempt-2"]
    F --> H["External accounting reference"]
    G --> I["Deduplicated: no second effect"]
```

Quan hệ cần giữ:

1. `command_id` là lệnh nghiệp vụ được chấp nhận sau xác thực.
2. Transaction lưu **bản ghi trạng thái mới** và **outbox event**, cùng tham chiếu lệnh/audit.
3. Publisher chuyển event với `event_id`, `aggregate_id`, `aggregate_version`, `correlation_id`, `causation_id`.
4. Consumer ghi từng attempt và kết quả nghiệp vụ; khi nhận trùng, ghi nhận `DUPLICATE_IGNORED` hoặc trạng thái tương đương.
5. Nếu gọi service ngoài, lưu reference/idempotency key và kết quả được xác minh; không kết luận thành công chỉ từ việc gửi request.

**Một event có thể được chuyển nhiều lần nhưng chỉ tương ứng một thay đổi nghiệp vụ.** Audit nên phân biệt `delivery_attempt` và `business_effect`; không đếm mọi lần nhận như một lần nhân viên thực hiện hành động.

### 6.2. Bảo vệ metadata tương quan trong message

Broker không nhất thiết là ranh giới tin cậy hoàn toàn:

- Xác thực publisher/consumer, giới hạn topic/queue và quyền ghi/đọc theo workload.
- Chỉ nhận event từ producer được phép; xác thực schema, version, resource ID, tenant và ngữ cảnh lệnh.
- Tham chiếu `actor`/`on_behalf_of` được liên kết với lệnh/authorization record đáng tin, không coi metadata header là cơ sở cấp quyền độc lập.
- Không đưa token, cookie, private key hoặc dữ liệu quá nhạy cảm vào message chỉ để phục vụ trace.
- Giới hạn dữ liệu metadata được giữ lại, có TTL/retention và bảo vệ DLQ, nơi message lỗi có thể bị lưu lâu.

Nếu message từ bên thứ ba có chữ ký hoặc định danh nguồn, vẫn phải xác minh authorization và state transition tại consumer. **Xác thực nguồn không chứng minh hành động kinh doanh đang hợp lệ.**

## 7. Gắn audit với transaction: đừng báo thành công trước commit

Để có dấu vết đáng tin, một hành động cập nhật dữ liệu quan trọng nên gắn **ghi dữ liệu nghiệp vụ và ý định/audit event bền vững** trong cùng một transaction khi phù hợp.

### 7.1. Rủi ro khi ghi log ngoài transaction

```text
1. Service ghi log "APPROVED".
2. UPDATE DB thất bại / transaction rollback.
3. Người điều tra thấy log "APPROVED", tưởng yêu cầu đã duyệt.

Hoặc:
1. UPDATE DB commit thành công.
2. Service crash trước khi gửi audit event.
3. Dữ liệu đổi nhưng không có audit tương ứng.
```

Hai trường hợp này làm suy yếu khả năng giải thích hành động. Mẫu **transactional outbox** là một phương án để ghi sự kiện thay đổi nghiệp vụ bền vững cùng transaction, sau đó chuyển tới audit pipeline hoặc event broker.

### 7.2. Mã giả TypeScript

```typescript
async function approveExpense(httpRequest) {
  const principal = await requireVerifiedPrincipal(httpRequest);
  const input = validateApproveCommand(httpRequest);
  const commandId = getOrCreateScopedCommandId(httpRequest, principal);

  return database.transaction(async (tx) => {
    const expense = await tx.expenses.findForUpdate({
      id: input.expenseId,
      tenantId: principal.tenantId
    });
    if (!expense) return http404();

    const decision = await authorization.evaluate({
      subject: principal,
      action: "expense.approve",
      resource: expense
    });
    if (decision.effect !== "Permit") {
      // Ghi decision denial theo chính sách audit riêng; không commit thay đổi.
      return http403();
    }
    if (expense.state !== "SUBMITTED") {
      return http409({ code: "INVALID_STATE" });
    }

    const result = await tx.expenses.approveIfVersionMatches({
      id: expense.id,
      tenantId: principal.tenantId,
      expectedVersion: expense.version,
      approvedBy: principal.id
    });
    if (result.updatedCount !== 1) {
      return http409({ code: "CONCURRENT_CHANGE" });
    }

    const auditEvent = {
      eventId: newRandomEventId(),
      type: "expense.approve.committed",
      actorId: principal.id,
      tenantId: principal.tenantId,
      resourceId: expense.id,
      beforeVersion: expense.version,
      afterVersion: expense.version + 1,
      decisionId: decision.id,
      policyVersion: decision.policyVersion,
      commandId,
      traceId: serverTraceId(),
      outcome: "COMMITTED"
    };

    // Audit/outbox phải commit cùng business state nếu là nghĩa vụ bắt buộc.
    await tx.auditOutbox.insert(auditEvent);
    return http200({ id: expense.id, state: "APPROVED" });
  });
}
```

Đây là **mã giả kiến trúc**, không thể chạy độc lập. Cần triển khai idempotency, xử lý callback transaction, rollback đúng cách và định nghĩa số lần retry. Phản hồi HTTP chỉ được gửi sau khi transaction thực sự commit; một hàm trả giá trị trong callback chưa bảo đảm transaction đã commit ở mọi thư viện.

Ghi `Permit` không chứng minh điều kiện nghiệp vụ đã qua. Nếu action thất bại sau khi PDP cho phép, cần ghi outcome cuối phù hợp. Đối với lệnh bị từ chối **trước transaction**, audit denial cần cơ chế bảo vệ riêng; không nên đặt denial event trong transaction chắc chắn rollback rồi cho rằng nó vẫn tồn tại.

### 7.3. Mẫu SQL rút gọn

```sql
BEGIN;

UPDATE expense_requests
SET state = 'APPROVED',
    approved_by = :verified_actor,
    version = version + 1
WHERE id = :expense_id
  AND tenant_id = :verified_tenant
  AND state = 'SUBMITTED'
  AND version = :expected_version;

-- Chỉ tiếp tục nếu UPDATE ảnh hưởng chính xác một bản ghi.
-- Sau đó ghi sự kiện đã commit vào outbox trong cùng transaction.
INSERT INTO audit_outbox
    (event_id, command_id, resource_id, action, actor_id,
     before_version, after_version, outcome)
VALUES
    (:event_id, :command_id, :expense_id, 'expense.approve',
     :verified_actor, :expected_version, :next_version, 'COMMITTED');

COMMIT;
```

Câu SQL trên là **mô tả khái niệm**, không phải script đủ an toàn để chạy trực tiếp: việc xác minh số dòng UPDATE, chỉ ghi outbox khi đúng một dòng được đổi, exception, transaction isolation, authorization và idempotency phải được hiện thực riêng. Không được bỏ qua điều kiện UPDATE rồi ghi outbox để tạo audit giả thành công.

## 8. Dấu vết phải đáng tin: integrity, tính đầy đủ và chống sửa

Một bản ghi audit trong cùng database với dữ liệu nghiệp vụ có thể bị sửa/xóa bởi người có quyền quản trị DB. Một log chỉ được ghi qua stdout có thể mất khi Pod chết hoặc quá hạn lưu. Vì vậy, thiết kế cần đánh giá **độ mạnh của bằng chứng** theo threat model.

| Thuộc tính | Câu hỏi | Biện pháp |
|---|---|---|
| **Nguồn gốc** | Có chắc event đến từ service nào? | Xác thực workload, mTLS/kênh tin cậy, schema và chữ ký khi phù hợp |
| **Tính toàn vẹn** | Có phát hiện event bị sửa không? | Quyền ghi hẹp, immutable/write-once storage hoặc hash/signature verification phù hợp |
| **Tính đầy đủ** | Có biết event bị mất hoặc bỏ qua không? | Outbox, idempotent delivery, sequence, đối soát state với event |
| **Thứ tự** | Có tái dựng được thứ tự commit? | Aggregate version, sequence có authority; không chỉ dựa timestamp |
| **Khả dụng khi điều tra** | Nếu production hỏng, còn đọc được bằng chứng không? | Sao lưu/tách miền lưu log, kế hoạch restore và quyền truy cập ứng cứu |
| **Chống lạm dụng quyền** | Admin bị chiếm có thể xóa dấu vết của mình? | Tách nhiệm vụ, quyền xóa riêng, audit thao tác quản trị log |
| **Độ kín** | Log có làm lộ dữ liệu khác không? | Redaction, field allowlist, mã hóa, IAM, retention |

### 8.1. Tamper-evident không đồng nghĩa tamper-proof

Một hệ thống có thể tính hash từng event và liên kết với hash trước:

```text
entryHash[i] = H(
  canonicalSerialize(entry[i]) || entryHash[i-1]
)
```

Chuỗi hash giúp phát hiện thay đổi/đứt đoạn **nếu đầu mối so sánh tin cậy được giữ độc lập**. Nếu kẻ tấn công có thể sửa cả log lẫn tất cả hash và mốc đối chiếu, nó có thể xây lại chuỗi. Vì vậy, khi dùng hash chain cần có checkpoint ký/xuất sang miền tin cậy riêng, xác minh định kỳ, quy tắc xử lý gap và lưu vết việc kiểm chứng.

Việc ký từng event hoặc đặt log trong object storage bất biến cũng không giải quyết hoàn toàn trường hợp **producer bị chiếm và phát sự kiện sai ngay từ đầu**. Phải kết hợp kiểm soát nguồn, phân quyền, kiểm tra nhất quán dữ liệu và bằng chứng từ nhiều hệ thống.

### 8.2. Giảm phụ thuộc vào một “siêu tài khoản”

Không để tài khoản vận hành thông thường vừa có quyền tạo giao dịch, vừa sửa policy kiểm tra quyền, vừa xóa audit log và xóa backup. Thay vào đó, phân tách quyền:

- Producer nghiệp vụ chỉ **append** event theo schema, không sửa/xóa sự kiện cũ.
- Collector/ingestion có quyền tiếp nhận và lưu, không được sửa nghiệp vụ.
- Analyst có quyền đọc phần phù hợp, không có quyền ghi hoặc xóa.
- Quản trị retention/xóa theo policy có quyền riêng và chính hành động đó được audit.
- Khóa ký, quyền đọc lưu trữ và thao tác truy xuất khẩn cấp được giới hạn, theo dõi và có chính sách thay thế.

Không lưu credential dùng để bảo vệ log trong chính log hoặc cùng nơi mà attacker dễ đọc từ workload bị chiếm.

## 9. Privacy và data minimization trong traceability

Traceability không có nghĩa được ghi mọi request/response body. Audit thường lưu dữ liệu có thể liên kết trực tiếp với cá nhân hoặc doanh nghiệp, vì vậy bản thân audit trail cũng là **tài sản cần phân loại và bảo vệ**.

### 9.1. Ghi gì, không ghi gì?

| Nên ghi khi cần | Không nên ghi nguyên văn |
|---|---|
| Actor ID đã xác thực, loại danh tính, workload ID | Mật khẩu, access token, refresh token, cookie/session ID |
| Action, loại tài nguyên, resource ID/tenant ID phù hợp | Toàn bộ payload tài chính, hồ sơ sức khỏe, thông điệp riêng tư |
| Authorization decision, policy version, outcome | Private key, API key, HMAC secret, mã OTP/khôi phục |
| Aggregate version, số hàng bị ảnh hưởng, mã lỗi đã chuẩn hóa | Query string chứa secret, Authorization header, raw form data |
| Trace/correlation/causation ID được kiểm soát | Presigned URL đầy đủ hoặc thông tin cho phép truy cập như bearer capability |
| Trường before/after tối thiểu đủ chứng minh thay đổi | Bản sao toàn bộ bản ghi chỉ để “đề phòng cần tra” |

Khi cần so sánh trước/sau, ưu tiên mã trạng thái, role ID, version, tập trường đã thay đổi hoặc hash được thiết kế có mục đích. **Hash một giá trị đoán được** như email/số điện thoại không tự làm nó vô danh; có thể cần mã định danh giả, HMAC với khóa bảo vệ hoặc cơ chế tokenization phù hợp.

### 9.2. Kiểm soát dữ liệu ở từng tầng

- **Producer:** dùng event schema và field allowlist; không gọi `JSON.stringify(request)` để tạo audit.
- **Transport:** mã hóa, xác thực service, kiểm tra nguồn và hạn chế người/subscriber được đọc.
- **Storage:** phân loại log, mã hóa at rest khi phù hợp, quyền xem tối thiểu, retention và backup.
- **Search/analytics:** tránh đưa PII hoặc secret vào index không cần thiết; phân quyền theo tenant và mục đích.
- **Export điều tra:** kiểm soát quyền riêng cho xuất log, lọc dữ liệu, ghi audit chính thao tác tra cứu/xuất.
- **Xóa/hết hạn:** có thời hạn lưu theo hợp đồng/pháp luật/chính sách áp dụng, cơ chế xử lý backup và trường hợp cần giữ bằng chứng phục vụ điều tra.

Các ràng buộc về lưu giữ và xóa có thể khác nhau theo khu vực pháp lý và loại dữ liệu. Không thiết kế chính sách “giữ vĩnh viễn mọi log vì mục đích bảo mật”.

## 10. Khi audit pipeline không sẵn sàng

Sự cố collector, broker hoặc storage có thể tạo hai rủi ro ngược nhau: **mất bằng chứng** hoặc **làm gián đoạn toàn bộ dịch vụ**. Không có một lựa chọn đúng cho mọi hành động; phải phân loại theo tác động và nghĩa vụ ghi nhận.

| Loại hành động | Ví dụ | Hướng xử lý khi không thể ghi dấu vết bắt buộc |
|---|---|---|
| Thay đổi quyền/khóa/bí mật | Cấp role admin, xoay quyền ký, thay policy | Thường phải dừng khi không có nơi ghi audit bền vững theo policy |
| Thay đổi giao dịch nhạy cảm | Duyệt thanh toán, sửa hạn mức, xóa dữ liệu quan trọng | Kết hợp transaction + audit/outbox bền vững hoặc từ chối nếu thiếu bằng chứng bắt buộc |
| Đọc dữ liệu nhạy cảm | Export hồ sơ, đọc hàng loạt | Kiểm tra nghĩa vụ audit, hạn chế hoặc từ chối nếu không đáp ứng |
| Truy cập/đọc rủi ro thấp | Xem trang công khai, health endpoint | Có thể ưu tiên khả dụng với telemetry suy giảm có kiểm soát |
| Log chẩn đoán không bắt buộc | Debug timing, span lấy mẫu | Có thể drop/sampling có giám sát, không làm đầy bộ nhớ hoặc disk |

Một mô hình phù hợp là **ghi audit intent/outbox cục bộ bền vững trong transaction** rồi gửi sang kho tập trung bất đồng bộ. Khi collector hỏng tạm thời, nghiệp vụ có thể tiếp tục **chỉ nếu** nghĩa vụ ghi nhận đã được đáp ứng ở nơi bền vững và backlog vẫn trong giới hạn. Nếu outbox đầy hoặc không thể ghi, những hành động yêu cầu audit bắt buộc phải được chặn theo chính sách.

### 10.1. Giới hạn backlog và tránh audit biến thành DoS

- Hàng đợi audit có giới hạn dung lượng, độ tuổi, retry và monitoring; không tăng RAM/disk vô hạn.
- Có cơ chế phát lại idempotent, kiểm tra khoảng trống sequence, dead-letter queue được bảo vệ và đối soát.
- Không để caller tự tạo payload audit lớn hoặc gắn nhãn metric có cardinality vô hạn.
- Dùng backpressure/circuit breaker và phân loại hành động quan trọng để chọn suy giảm thích hợp.
- Phản hồi rõ khi lỗi hạ tầng; không báo người dùng `403 Forbidden` nếu thật ra collector không khả dụng và chính sách yêu cầu audit.
- Kiểm thử khi database commit nhưng broker chưa nhận; không kết luận đã phát hành chỉ vì outbox insert thành công.

**Fail safe** ở đây có nghĩa không để hoạt động rủi ro cao diễn ra mà không có bằng chứng bắt buộc, đồng thời không biến log debug tùy chọn thành điểm lỗi đơn chặn mọi request.

## 11. Tái dựng sự cố: từ một thay đổi quyền bất thường

**Bối cảnh:** lúc 09:10 hệ thống phát hiện một service account đột nhiên được gán role quản trị production. Sau đó xuất hiện nhiều lệnh export dữ liệu. Đội điều tra cần biết hành động có hợp lệ hay do token CI bị lộ.

Hướng điều tra:

1. Tìm audit event `iam.role_binding.created` với resource, target role, người gọi, workload và `decision_id`.
2. Đối chiếu principal và **nguồn xác thực**: user có MFA hay service account? Có JIT/approval và thời hạn quyền không?
3. Liên kết `correlation_id`/`causation_id` tới lệnh gốc và pipeline/PR/deploy nếu có; không coi trace ID do client cung cấp là bằng chứng duy nhất.
4. Kiểm tra version trước/sau của binding và trạng thái IAM thực tế: role thực sự đã commit chưa, hay chỉ có request được nhận?
5. Kiểm tra mọi thao tác phát sinh sau thay đổi quyền: `data.export.requested`, job, object storage download và egress event.
6. So sánh log API, outbox, IAM và storage access; một nguồn đơn lẻ có thể thiếu hoặc bị sửa.
7. Nếu tìm thấy token bị lộ, thu hồi credential, kiểm tra thời điểm/nguồn cấp và truy các tác động. Bảo toàn bằng chứng theo chính sách.

Ví dụ những thông tin cần nối:

| Sự kiện | Chủ thể | Tài nguyên | Kết quả | Liên hệ |
|---|---|---|---|---|
| `iam.role_binding.create` | `workload:ci-runner-3` | `role:prod-admin` | `COMMITTED` | `command:90`, `policy:v7` |
| `deployment.apply` | `workload:deploy-controller` | `release:r61` | `COMMITTED` | Caused by `command:90` nếu thực sự cùng quy trình |
| `export.job.create` | `user:operator-9` | `dataset:customers` | `ACCEPTED` | `job:XP-4` |
| `export.job.execute` | `workload:export-worker` | `job:XP-4` | `COMPLETED` | `event:404` |
| `object.download` | Danh tính/kênh tải xác thực | `object:XP-4` | `DELIVERED` theo nguồn log | `job:XP-4` |

Những ID trong bảng chỉ là ví dụ. **Không tự suy ra một quan hệ nhân quả** vì hai thao tác diễn ra gần nhau; cần tham chiếu lệnh, phê duyệt, resource version hoặc log từ nguồn có thẩm quyền.

### 11.1. Truy vấn điều tra minh họa

```sql
SELECT
  occurred_at,
  event_id,
  actor_id,
  executing_workload,
  action,
  resource_id,
  outcome,
  decision_id,
  policy_version,
  correlation_id,
  causation_id
FROM audit_events
WHERE tenant_id = :authorized_tenant
  AND resource_id = :target_resource
  AND occurred_at >= :from_time
  AND occurred_at < :to_time
ORDER BY occurred_at, event_id;
```

Query chỉ là gợi ý. Cần bảo vệ chính API tìm kiếm log: người điều tra phải được cấp quyền theo tenant/phạm vi/case ID và các event nhạy cảm, tránh endpoint search trở thành đường export dữ liệu hoặc cho phép đoán resource của tenant khác. Với sự kiện song song hoặc ngoài thứ tự, cần đối chiếu sequence/version/causation thay vì coi thứ tự `ORDER BY occurred_at` là sự thật tuyệt đối.

## 12. Thiết kế hệ thống audit có kiểm soát

Một kiến trúc tham khảo:

```mermaid
flowchart LR
    A["Domain services + PEP/PDP"] --> B["Transactional audit outbox"]
    B --> C["Publisher có retry / dedupe"]
    C --> D["Authenticated collector"]
    D --> E[("Protected audit store")]
    E --> F["Audit search API / RBAC"]
    F --> G["Incident responders"]
    E --> H["Integrity verification / checkpoints"]
    H --> I["Independent trusted anchor"]
```

Các quyết định kiến trúc:

1. **Nguồn sự kiện:** event có nguồn từ hành động hoặc state transition thực, không chỉ từ log xử lý HTTP.
2. **Schema và version:** thay đổi được quản lý; field bắt buộc phải có, field tùy chọn rõ nghĩa, không cho client ghi tùy ý.
3. **Ingest:** xác thực producer, chống duplicate, giới hạn kích thước và quota theo workload; giám sát lag/gap.
4. **Lưu trữ:** giới hạn người sửa/xóa, chống sửa có thể kiểm chứng, mã hóa, sao lưu và phục hồi.
5. **Truy vấn:** role read-only, lọc tài nguyên/tenant, bảo vệ export; audit cả việc truy cập audit.
6. **Vận hành:** có chỉ số completeness, retention, kiểm tra tính toàn vẹn và quy trình điều tra.

### 12.1. Các tiêu chí chất lượng dấu vết

| Tiêu chí | Cách đánh giá |
|---|---|
| **Coverage** | Danh mục hành động nhạy cảm nào bắt buộc có audit? Có đường admin/worker khác bỏ qua không? |
| **Accuracy** | Outcome có trùng kết quả commit/side effect, hay chỉ phản ánh request đã nhận? |
| **Attribution** | Có actor, workload, delegation, nguồn xác thực và đối tượng thực không? |
| **Correlation** | Có nối request → policy → DB → event → worker → kết quả ngoài không? |
| **Integrity** | Có phát hiện sửa/xóa/gap và có mốc đối chiếu độc lập không? |
| **Timeliness** | Chậm ghi/đồng bộ bao lâu; cảnh báo đến trễ khi nào? |
| **Availability** | Có truy cập được bằng chứng khi production hoặc collector lỗi không? |
| **Privacy** | Có vô tình chứa secret hoặc dữ liệu quá mức cần thiết không? |
| **Retention** | Đúng chính sách thời gian lưu, xóa và bảo vệ pháp lý/hợp đồng áp dụng không? |

## 13. Những lỗi thiết kế thường gặp

| Thiết kế sai | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ có log `200 OK` ở Gateway | Không biết DB đã commit hoặc job đã chạy xong | Ghi decision/outcome và audit tại service sở hữu tài nguyên |
| Chỉ ghi `userId` từ request body | Caller giả mạo người khởi xướng | Dùng principal đã xác thực; tách actor và delegation |
| Ghi mọi request/response body | Rò token, PII và dữ liệu nhạy cảm qua log | Dùng allowlist field và redaction ở producer |
| Tracing lấy mẫu 1% cũng dùng làm audit | Mất phần lớn bằng chứng bắt buộc | Pipeline audit riêng hoặc sự kiện bền vững không lấy mẫu |
| Ghi `APPROVED` trước DB commit | Báo thành công cho transaction đã rollback | Audit outcome gắn với commit/outbox |
| Audit chỉ lưu trên Pod/local disk | Crash/xóa Pod làm mất bằng chứng | Ghi bền vững, chuyển ra kho được bảo vệ, giám sát lag |
| Admin deploy cũng có quyền xóa audit | Kẻ chiếm quyền che dấu vết | Phân tách quyền và ghi lại thao tác quản trị log |
| Coi trace ID từ client là xác thực | Dễ giả mạo/correlation poisoning | Kiểm tra ID, xác thực mỗi hop và ràng buộc nguồn tin cậy |
| Queue retry tạo nhiều log “thành công” | Điều tra nhầm số lần thực thi | Phân biệt delivery attempt và business effect, dùng idempotency |
| Dùng timestamp làm thứ tự duy nhất | Suy luận sai khi clock skew/event đến trễ | Aggregate version/sequence/causation |
| Collector lỗi thì bỏ mọi audit nhưng vẫn đổi IAM | Không còn bằng chứng hoạt động đặc quyền | Fail closed hoặc audit intent bền vững cho thao tác bắt buộc |
| Collector lỗi thì dừng cả trang công khai | Audit tùy chọn biến thành DoS | Phân loại nghĩa vụ audit theo rủi ro; suy giảm có giới hạn |
| Không kiểm soát API tìm kiếm audit | Audit trở thành kho lộ thông tin của nhiều tenant | RBAC/ABAC, lọc tenant và audit chính truy vấn |

## 14. Bài tập thực hành: truy vết thao tác xóa hàng loạt

**Bối cảnh:** một khách hàng doanh nghiệp cho phép quản trị viên xóa tối đa 1.000 hồ sơ trong tenant mình. Một lệnh tạo job xóa hàng loạt được queue xử lý bất đồng bộ. Người dùng hủy job sau 10 giây nhưng worker đã xóa một số hồ sơ. Hôm sau khách hàng hỏi ai đã xóa 620 hồ sơ, lúc nào, do job nào và có phải xóa ngoài tenant hay không.

Hãy thiết kế:

1. Cấu trúc audit tối thiểu cho **yêu cầu xóa**, **authorization decision**, **job accepted**, **batch processed**, **job cancellation** và **kết quả cuối**.
2. Cách giữ `actor_id`, `workload_id`, `job_id`, `correlation_id`, `event_id` và `causation_id` qua queue.
3. Cách phân biệt “đã nhận yêu cầu hủy” với “đã hủy trước khi xóa thêm”, nhất là khi worker đang xử lý.
4. Cách đảm bảo số bản ghi thực sự xóa dựa trên **transaction/DB outcome**, không chỉ từ số lần worker gọi hàm.
5. Cách phát hiện message retry dẫn tới xử lý cùng batch lần hai và bảo vệ tenant filter.
6. Cách bảo vệ audit khỏi operator cố ý sửa/xóa bằng chứng hoặc lộ toàn bộ dữ liệu hồ sơ.

Một lời giải hợp lý:

- API xác thực admin, kiểm tra tenant và quyền `records.bulk_delete`, giới hạn quota; ghi audit `job.created` sau khi nhận công việc bền vững.
- Job lưu principal và scope đã kiểm chứng, không lưu access token thô; worker có workload identity và kiểm tra scope/thu hồi theo chính sách.
- Mỗi batch dùng idempotency/sequence và transaction. Ghi số bản ghi bị xóa thật, resource range hoặc bản ghi tham chiếu tối thiểu, resource version khi phù hợp.
- Hủy job chỉ có hiệu lực với batch chưa commit; ghi rõ thời điểm/hành động hủy và trạng thái cuối `PARTIALLY_COMPLETED`, không báo toàn bộ `CANCELLED` như thể chưa xóa gì.
- Audit event đến kho bảo vệ theo outbox, kiểm tra completeness và phân quyền truy vấn để khách hàng chỉ xem bằng chứng tenant của họ.

### 14.1. Ma trận kiểm thử tối thiểu

| Ca thử | Kích thích | Kết quả kỳ vọng |
|---|---|---|
| Tạo và thực thi hợp lệ | Admin tenant A có quyền, job A | Nối được actor → decision → job → DB outcome |
| Chéo tenant | Admin A gửi ID tài nguyên tenant B | Bị từ chối; không xuất/xóa dữ liệu B |
| Giả mạo actor | Client gửi `X-Actor: admin-other` | Audit phản ánh principal đã xác thực, không theo header |
| Delegation hợp lệ | Support agent acting-as customer | Ghi cả agent thực và người được thay mặt |
| Denied action | Không có quyền xóa nhưng gọi API | Có dấu vết denial theo chính sách, không đổi dữ liệu |
| DB rollback | Audit intent được tạo nhưng transaction rollback | Không có event `COMMITTED` giả |
| Outbox failure | Không ghi được outbox bắt buộc | Không commit thay đổi nhạy cảm ngoài policy |
| Publish retry | Publisher gửi cùng event ID hai lần | Audit/consumer deduplicate, không nhân đôi hiệu ứng |
| Worker retry | Batch xóa bị retry sau timeout | Tối đa một hiệu ứng nghiệp vụ cho mỗi batch theo idempotency |
| Job bị hủy | Cancel giữa lúc một batch đang chạy | Outcome thể hiện số lượng đã commit và phần chưa thực hiện |
| Message ngoài thứ tự | Event `completed` tới trước `started` | Tái dựng qua version/causation; không suy sai chỉ từ thứ tự nhận |
| Đồng hồ lệch | Worker và API lệch timestamp | Điều tra dựa sequence/version/correlation bổ sung |
| Trace lấy mẫu | Trace chỉ giữ một phần span | Audit bắt buộc vẫn đầy đủ |
| Producer bị chiếm | Service phát actor ID sai | Kiểm soát nguồn, đối chiếu với principal/authorization/state |
| Log injection | Tên tài nguyên chứa newline hoặc JSON giả | Log encode/structured logging; không làm giả dòng audit khác |
| Secret trong request | Cookie/token trong header | Không có credential thô trong audit hoặc trace |
| Auditor vượt quyền | Auditor tenant A tìm tài nguyên tenant B | Không thể đọc hoặc xuất audit tenant B |
| Xóa audit trái phép | Operator ứng dụng thử sửa log cũ | Bị chặn hoặc có bằng chứng tamper-evident |
| Collector mất kết nối | Ingest down trong 10 phút | Backlog hữu hạn; high-risk action theo policy, không mất dấu vết bắt buộc |
| Backlog đầy | Outbox/disk gần hết | Backpressure/chặn tác vụ nhạy cảm, không mất bằng chứng âm thầm |
| Khôi phục từ backup | Storage audit phục hồi chậm | Đối soát completeness/sequence và xác minh checkpoint |
| Tra cứu điều tra | Lọc actor, job, tenant, thời gian | Kết quả có thể liên kết mà không tiết lộ PII/secret dư thừa |

### 14.2. Checklist review kiến trúc

- [ ] Có danh mục các hành động nhạy cảm bắt buộc audit: IAM, khóa, dữ liệu, phân quyền, export, xóa, duyệt và thao tác quản trị.
- [ ] Mỗi event phân biệt actor khởi xướng, executing workload và on-behalf-of khi có ủy quyền.
- [ ] Subject/tenant/action/resource được lấy từ nguồn đã xác thực, không tin trường caller tự khai.
- [ ] Audit ghi decision và outcome thực tế, không đồng nhất “đã nhận request” với “đã commit”.
- [ ] Có event/schema version và correlation/causation/job/event ID phù hợp; kiểm soát nguồn các ID ở ranh giới tin cậy.
- [ ] Có cơ chế bền vững gắn với transaction cho thao tác yêu cầu audit bắt buộc.
- [ ] Worker/queue retry, event duplicate và xử lý ngoài thứ tự không làm sai lịch sử hiệu ứng.
- [ ] Timestamp đồng bộ và có aggregate version/sequence để điều tra khi clock lệch.
- [ ] Producer, collector, storage và audit search có danh tính/quyền tối thiểu, phân tách chức năng.
- [ ] Có biện pháp phát hiện tamper/gap, backup/restore và checkpoint độc lập theo mức rủi ro.
- [ ] Không ghi raw token, cookie, private key, secret hoặc toàn bộ payload nhạy cảm.
- [ ] Log có phân loại, encryption, retention, quyền tra cứu và ghi audit khi export/đọc log nhạy cảm.
- [ ] Khi audit dependency lỗi, có quy tắc rõ hành động nào bị chặn, hành động nào được suy giảm và giới hạn backlog.
- [ ] Đã kiểm thử transaction rollback, multi-service correlation, retry, outbox failure, admin can thiệp và quyền chéo tenant.

## Ghi nhớ

**Traceability của hành động** không phải “log càng nhiều càng tốt”, mà là **giữ được chuỗi bằng chứng đáng tin từ danh tính và quyền tới thay đổi nghiệp vụ đã thực sự xảy ra**. Hệ thống phải nối được các hop, tác vụ bất đồng bộ và kết quả bên ngoài, phân biệt request/decision/commit, phát hiện dấu vết mất hoặc bị sửa và không vô tình tạo kho dữ liệu nhạy cảm mới. Khi thiết kế từ trước, audit, identity, authorization, database và messaging trở thành các lớp phòng vệ bổ sung, giúp hệ thống kiểm toán và điều tra chính xác ngay cả sau lỗi hoặc sự cố bảo mật.
