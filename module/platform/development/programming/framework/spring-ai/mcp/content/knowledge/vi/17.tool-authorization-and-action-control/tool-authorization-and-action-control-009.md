# Ghi audit cho chủ thể, công cụ, quyết định quyền và kết quả

Trong một ứng dụng **Spring AI MCP**, mô hình ngôn ngữ có thể yêu cầu thực thi công cụ thông qua `ChatClient`, `ToolCallback`, MCP Client và MCP Server. Chẳng hạn, một tool chỉ đọc trả trạng thái đơn hàng, còn tool khác tạo phiếu hỗ trợ hoặc cập nhật dữ liệu. Khi xảy ra khiếu nại, sự cố quyền truy cập hay thao tác ngoài ý muốn, chỉ có log “`tools/call` thành công” là không đủ để giải thích **ai khởi xướng, công cụ nào được yêu cầu, hệ thống đã quyết định cho phép hay từ chối, và tác động nghiệp vụ cuối cùng là gì**.

Bài học thuộc chương **Phân quyền công cụ và kiểm soát hành động** trong module **SPRING_AI_MCP**. Mục tiêu là xây dựng một **audit trail** có cấu trúc cho chuỗi sử dụng công cụ: từ yêu cầu của người dùng và quyết định của mô hình, qua kiểm tra phân quyền ở MCP Server, tới thực thi, lỗi, retry và kết quả cuối. Audit giúp điều tra, đối chiếu trách nhiệm, theo dõi hành vi bất thường và kiểm chứng chính sách quyền; **audit không thay thế authorization hoặc ngăn chặn hành động tại thời điểm thực thi**.

Bài thực hành giả lập ứng dụng chăm sóc khách hàng với hai công cụ: `lookup_order_status` chỉ đọc và `create_support_ticket` có tác động phụ. Các giá trị tenant, principal, mã đơn và sự kiện chỉ là dữ liệu mẫu. Khi triển khai thật, cần kiểm tra **phiên bản Spring AI, MCP Java SDK, transport và chính sách bảo vệ dữ liệu** của dự án trước khi gắn audit vào handler.

## 1. Mục tiêu và tiêu chí đầu ra

Sau khi học, bạn có thể:

1. Phân biệt **application log**, **distributed trace**, **metric** và **security/business audit record**.
2. Thiết kế event thể hiện đủ **actor/principal, client, tenant, MCP server, tool, đối tượng đích, policy decision và execution outcome**.
3. Liên kết `model tool call → ToolCallback → MCP tools/call → kiểm tra quyền → service → kết quả` bằng correlation ID và invocation ID.
4. Ghi được cả những yêu cầu bị từ chối **trước khi thực thi** lẫn những tool được phép nhưng thất bại hoặc thực hiện một phần.
5. Không nhầm HTTP `200`, JSON-RPC `result`, `CallToolResult.isError` và **trạng thái tác động phụ thật**.
6. Thiết lập audit tại **điểm thực thi có thẩm quyền** ở Server, đồng thời dùng audit phía Host cho mục đích giải thích hành vi của model.
7. Bảo vệ nội dung audit khỏi lộ token, PII, prompt, arguments nhạy cảm, giả mạo và sửa/xóa trái phép.
8. Chọn cơ chế ghi an toàn khi audit sink chậm/lỗi; cân nhắc transaction/outbox cho hành động ghi.
9. Xử lý retry, idempotency, timeout, cancellation, reconnect và kết quả chưa xác định.
10. Viết bộ test kiểm tra **đúng tập audit events, tính liên kết và quyền truy cập**, không chỉ kiểm tra rằng ứng dụng có log.

**Kết quả mong đợi:** mỗi lần yêu cầu công cụ đều tạo được bằng chứng có cấu trúc về **ý định**, **quyết định quyền** và **kết quả**. Đối với thao tác ghi, audit phải có thể đối chiếu với bản ghi/hàng đợi hoặc giao dịch đã commit, tránh tuyên bố “thành công” chỉ vì SDK không ném exception.

## 2. Bối cảnh: nhiều thành phần, nhiều danh tính

```mermaid
flowchart LR
    U["Người dùng / service caller"] --> H["Spring AI Host<br/>ChatClient"]
    H --> M["Chat Model"]
    M -->|"Tool call proposal"| C["ToolCallback<br/>MCP Client"]
    C -->|"JSON-RPC tools/call"| S["MCP Server<br/>Transport"]
    S --> A{"AuthN + AuthZ<br/>Policy decision"}
    A -->|ALLOW| B["Service nghiệp vụ"]
    A -->|DENY| D["Từ chối"]
    B --> E["Business result / effect"]
    H -.-> L1["Host audit<br/>ý định + lựa chọn tool"]
    A -.-> L2["Server audit<br/>chủ thể + quyết định quyền"]
    D -.-> L2
    E -.-> L3["Outcome audit<br/>kết quả đã xác minh"]
    L1 --> R["Audit store / SIEM"]
    L2 --> R
    L3 --> R
```

Đây là ba nguồn thông tin cần phối hợp:

| Điểm phát sinh | Biết được điều gì | Không tự chứng minh điều gì |
| --- | --- | --- |
| **Spring AI Host / ChatClient** | User request, model đã đề nghị tool nào, callback được chọn, lý do approval ở Host | MCP Server chắc chắn đã nhận hoặc thực thi tool |
| **MCP Client/transport** | Gửi `tools/call`, request ID, phản hồi/lỗi mạng, latency | Business transaction đã commit hay rollback |
| **MCP Server / service** | Principal được xác thực, policy decision, validation, quyền đối tượng, kết quả và side effects | Người dùng đã thực sự thấy câu trả lời cuối của model |
| **Kho dữ liệu nghiệp vụ** | Bản ghi/transaction đã commit, trạng thái sau cùng | Model đã chọn tool thế nào nếu thiếu Host trace |

**Audit có giá trị nhất được đặt cạnh nơi ra quyết định và thực hiện hành động.** Một Host có thể ẩn tool khỏi `ChatClient` nhưng một chương trình khác vẫn có thể gọi `tools/call` trực tiếp. Do đó audit tại Server là điểm kiểm chứng quyền bắt buộc; audit ở Host chỉ là lớp bổ sung để giải thích diễn biến hội thoại.

### Case study hai công cụ

| Tool | Công dụng | Rủi ro chính | Bằng chứng cần |
| --- | --- | --- | --- |
| `lookup_order_status` | Đọc trạng thái đơn `A-1001` | Truy cập chéo tenant/đọc dữ liệu riêng tư | Principal, `orders:read`, tenant, đối tượng và quyết định, kết quả đọc |
| `create_support_ticket` | Tạo ticket liên quan đơn | Ghi trùng, thao tác không được phép, người dùng chưa xác nhận | Approval, `tickets:write`, idempotency key, transaction/record ID, kết quả commit |

Ví dụ principal giả lập:

- `alice`: user của tenant `alpha`, có `orders:read` nhưng không có `tickets:write`.
- `ops-alpha`: nhân viên đã xác thực, có `orders:read` và `tickets:write`, nhưng chỉ tạo ticket sau bước xác nhận được policy yêu cầu.
- `bob`: user tenant `beta`, có `orders:read` cho dữ liệu beta, không xem đơn của alpha.
- `support-chat-service`: client credentials đại diện ứng dụng; **không mặc định là user `alice`**.

## 3. Audit trail khác log, trace và metric ra sao?

| Loại dữ liệu | Câu hỏi trả lời | Ví dụ | Hạn chế |
| --- | --- | --- | --- |
| **Application log** | Code đã chạy tới nhánh nào? | “Tool handler started” | Có thể thiếu principal, quyết định và tính nhất quán |
| **Distributed trace** | Request đi qua những service/span nào? | `traceId` liên kết ChatClient và MCP Server | Sampling có thể bỏ trace; không thay audit bền vững |
| **Metric** | Bao nhiêu lần/tỷ lệ lỗi/độ trễ? | `tool_authorization_denied_total` | Dữ liệu tổng hợp, không dùng điều tra từng hành động |
| **Security audit** | Ai cố thực hiện điều gì, quyền quyết định thế nào? | `DECISION=DENY` vì thiếu scope | Chưa chứng minh giao dịch đã tác động nghiệp vụ |
| **Business audit** | Hành động nào thực sự thay đổi trạng thái? | Ticket `T-504` được commit | Cần liên kết với quyết định quyền ban đầu |

Nhiều hệ thống dùng log pipeline để chuyển audit records vào kho riêng, nhưng cần **schema, khả năng ghi đáng tin cậy, kiểm soát truy cập và retention**. Một dòng `logger.info("Ticket created")` không tự là audit trail đáng tin nếu thiếu cấu trúc và bằng chứng commit.

### Phân biệt “đã cho phép” và “đã thành công”

Nếu policy trả `ALLOW` nhưng database timeout, cần ghi:

```text
AUTHORIZATION_DECISION = ALLOW
EXECUTION_OUTCOME      = FAILED hoặc UNKNOWN
BUSINESS_EFFECT        = NOT_COMMITTED hoặc UNKNOWN
```

Ngược lại, một request bị `DENY` **không được có audit “ticket created” thành công** do chính lời gọi đó. Test phải xác minh cả audit và database/outbox.

## 4. Thiết kế vòng đời sự kiện cho một lần gọi tool

Một request có thể đi qua các mốc:

```mermaid
sequenceDiagram
    actor U as User
    participant H as Spring AI Host
    participant C as MCP Client
    participant S as MCP Server
    participant P as AuthZ Policy
    participant B as Business Service
    participant A as Audit Store

    U->>H: "Tạo ticket cho A-1001"
    H->>H: Xác nhận / Host allowlist
    H-->>A: TOOL_PROPOSED / APPROVAL_DECISION
    H->>C: ToolCallback execute
    C->>S: tools/call create_support_ticket
    S-->>A: INVOCATION_RECEIVED
    S->>P: Check actor, scope, tenant, object
    P-->>S: ALLOW hoặc DENY + policy info
    S-->>A: AUTHORIZATION_DECIDED
    alt DENY
        S-->>C: Lỗi từ chối theo contract
        S-->>A: INVOCATION_FINISHED (BLOCKED)
    else ALLOW
        S->>B: Execute với idempotency/transaction
        B-->>S: Committed / failed / unknown
        S-->>A: INVOCATION_FINISHED (outcome)
        S-->>C: MCP tool result hoặc error
    end
    C-->>H: Result
    H-->>U: Thông tin theo kết quả xác minh
```

### Bộ sự kiện tối thiểu

| Event type (do ứng dụng định nghĩa) | Khi nào | Những field quan trọng |
| --- | --- | --- |
| `TOOL_PROPOSED` | Model/host đề xuất tool | User session, tool identity, source, trace |
| `APPROVAL_DECIDED` | Host phê duyệt/từ chối tác động phụ | Approver, quyết định, policy version |
| `INVOCATION_RECEIVED` | MCP Server nhận request | Server, connection/session partition, JSON-RPC ID, subject |
| `AUTHORIZATION_DECIDED` | Kiểm tra policy kết thúc | Decision, policy ID/version, reason code, tenant/resource |
| `INVOCATION_FINISHED` | Đã xác định outcome hoặc trạng thái chưa chắc | Success/failure/blocked/partial/unknown, effect reference |
| `INVOCATION_RECONCILED` | Sau timeout/retry, đối chiếu trạng thái thật | Outcome cuối, record/transaction ID, evidence source |

Không phải mọi ứng dụng phải lưu sáu record riêng; có thể lưu **một audit envelope** cập nhật trạng thái hoặc dùng event append-only theo thiết kế. Nhưng cần bảo toàn thông tin **quyết định quyền** và **kết quả**, đặc biệt khi có timeout hoặc side effect.

### Hai thiết kế thường gặp

**Append-only audit:** ghi nhiều sự kiện theo cùng invocation ID. Dễ truy vết diễn biến và không ghi đè sự kiện cũ; cần xử lý thứ tự, trùng và event mất.

**Aggregate snapshot + append-only history:** bảng theo dõi trạng thái hiện hành kèm event history bất biến. Dễ truy vấn trạng thái cuối; không được sửa history để che giấu việc ban đầu đã từ chối hoặc đã timeout.

Không dùng một row cập nhật `status="SUCCESS"` để xóa sạch bằng chứng đã có cancellation hay retry.

## 5. Cần ghi những trường nào?

Mỗi event nên có **schema version** để không phụ thuộc việc các bản Starter/SDK thay tên fields.

| Nhóm | Field gợi ý | Lý do |
| --- | --- | --- |
| Định danh audit | `auditEventId`, `schemaVersion`, `eventType` | Phân biệt records, hỗ trợ migration |
| Thời gian | `occurredAt`, `recordedAt`, `durationMs` | Điều tra tiến trình/độ trễ; đo clock skew |
| Tương quan | `traceId`, `invocationId`, `attemptId` | Liên kết Host/Client/Server và retry |
| Nguồn | `serverId`, `connectionIdHash`, `transport` | Xác định kết nối MCP, không log session secret |
| Chủ thể | `principalType`, `subjectRef`, `clientId`, `delegatedActorRef` | Phân biệt user, service và bên được ủy quyền |
| Tenant | `tenantPartition` | Chứng minh đã chọn phạm vi nào |
| Công cụ | `mcpMethod`, `toolName`, `toolDefinitionVersion` | Ghi tool gốc và version/schema |
| Đích | `targetResourceRef` hoặc `targetResourceHash` | Biết đối tượng nghiệp vụ được truy cập |
| Quyền | `policyId`, `policyVersion`, `requiredScope`, `decision`, `reasonCode` | Tái hiện nguyên nhân allow/deny |
| Xác nhận | `approvalRequired`, `approvalStatus`, `approverRef` | Đối chiếu thao tác nhạy cảm |
| Kết quả | `executionOutcome`, `businessEffect`, `businessRecordRef` | Phân biệt lỗi/commit/partial |
| Lỗi | `errorLayer`, `errorCode` | Phân loại HTTP/JSON-RPC/tool/business |
| Idempotency | `idempotencyKeyRef`, `attemptNumber` | Liên hệ retry và không nhân đôi tác động phụ |
| Kiểm toán pipeline | `auditDeliveryStatus`, `storagePartition` | Phát hiện thiếu sự kiện hoặc lưu thất bại |

Những field này là **hợp đồng do ứng dụng tự định nghĩa**, không phải chuẩn schema audit chung của MCP. JSON-RPC chỉ cung cấp một phần thông tin: `method`, `id` và `params`. Principal/tenant/policy/outcome phải được lấy từ lớp xác thực và nghiệp vụ đáng tin cậy.

### Tối thiểu đối với mục tiêu bài học

Phải xác định được **bốn trụ cột**:

1. **Chủ thể:** người dùng/service nào đã yêu cầu hoặc được ủy quyền?
2. **Công cụ:** Server nào, tool gốc nào, tác động tới đối tượng nào?
3. **Quyết định quyền:** policy nào, ALLOW/DENY/ERROR và lý do đã chuẩn hóa?
4. **Kết quả:** hành động bị chặn, hoàn thành, thất bại, chỉ hoàn thành một phần hay chưa xác định?

Thiếu một trong bốn trụ cột, audit thường không đủ để trả lời câu hỏi “Ai được phép làm gì và kết quả thật thế nào?”.

## 6. Ví dụ JSON audit record có cấu trúc

### 6.1. Lời gọi được phép và thành công

```json
{
  "schemaVersion": 1,
  "auditEventId": "evt-2026-000041",
  "eventType": "INVOCATION_FINISHED",
  "occurredAt": "2026-11-28T09:15:05Z",
  "traceId": "trace-demo-701",
  "invocationId": "inv-demo-701",
  "attemptId": "attempt-1",
  "serverId": "orders-mcp",
  "transport": "streamable-http",
  "principalType": "USER",
  "subjectRef": "user-ref-92",
  "clientId": "support-chat-client",
  "tenantPartition": "alpha",
  "mcpMethod": "tools/call",
  "toolName": "lookup_order_status",
  "targetResourceRef": "order-ref-hashed-1001",
  "policyId": "orders-read",
  "policyVersion": "2026-11-01",
  "requiredScope": "orders:read",
  "decision": "ALLOW",
  "reasonCode": "SCOPE_AND_TENANT_MATCH",
  "executionOutcome": "SUCCEEDED",
  "businessEffect": "READ_ONLY",
  "errorLayer": null,
  "errorCode": null,
  "durationMs": 84
}
```

`subjectRef` và `targetResourceRef` là ID **đã được giảm nhạy cảm**, không phải token/định danh thật. Trong production, có thể cần cách tra cứu ngược qua hệ thống có phân quyền để điều tra, nhưng không lưu PII thô vào mọi event.

### 6.2. Bị từ chối trước khi thực thi

```json
{
  "schemaVersion": 1,
  "auditEventId": "evt-2026-000042",
  "eventType": "INVOCATION_FINISHED",
  "occurredAt": "2026-11-28T09:16:00Z",
  "traceId": "trace-demo-702",
  "invocationId": "inv-demo-702",
  "serverId": "support-mcp",
  "principalType": "USER",
  "subjectRef": "user-ref-92",
  "tenantPartition": "alpha",
  "mcpMethod": "tools/call",
  "toolName": "create_support_ticket",
  "targetResourceRef": "order-ref-hashed-1001",
  "policyId": "ticket-create",
  "policyVersion": "2026-11-01",
  "requiredScope": "tickets:write",
  "decision": "DENY",
  "reasonCode": "MISSING_SCOPE",
  "executionOutcome": "BLOCKED",
  "businessEffect": "NOT_STARTED",
  "errorLayer": "AUTHORIZATION",
  "errorCode": "MISSING_SCOPE"
}
```

Một bản ghi `DENY` cần được ghi lại **dù callback không trả business result**. Không log `accessToken`, `Authorization` hay nguyên arguments chứa dữ liệu khách hàng để “giúp debug”.

### 6.3. Cho phép nhưng chưa rõ side effect

```json
{
  "schemaVersion": 1,
  "auditEventId": "evt-2026-000043",
  "eventType": "INVOCATION_FINISHED",
  "occurredAt": "2026-11-28T09:18:00Z",
  "traceId": "trace-demo-703",
  "invocationId": "inv-demo-703",
  "attemptId": "attempt-1",
  "serverId": "support-mcp",
  "principalType": "USER",
  "subjectRef": "operator-ref-18",
  "tenantPartition": "alpha",
  "toolName": "create_support_ticket",
  "policyId": "ticket-create",
  "decision": "ALLOW",
  "approvalStatus": "APPROVED",
  "executionOutcome": "UNKNOWN",
  "businessEffect": "UNKNOWN",
  "errorLayer": "TRANSPORT",
  "errorCode": "RESPONSE_LOST_AFTER_REQUEST_SENT",
  "idempotencyKeyRef": "idem-ref-58",
  "reconciliationRequired": true
}
```

Nếu sau đó kho nghiệp vụ xác nhận ticket `T-504` đã được commit, phát một **`INVOCATION_RECONCILED`** tham chiếu cùng `invocationId` và `idempotencyKeyRef`. **Không giả định timeout nghĩa là transaction chưa diễn ra.**

## 7. Xác định đúng chủ thể: user, client và delegated actor

Đây là phần dễ sai nhất khi một `ChatClient` kết nối tới MCP Server bằng credential của service.

| Thông tin | Nguồn đáng tin cậy | Cảnh báo |
| --- | --- | --- |
| `subject` | Principal đã được Resource Server/transport xác thực | Không dùng `userId` do model điền |
| `clientId` | OAuth/OIDC client claim hoặc định danh kết nối đã xác minh | Không dùng tên `clientInfo` làm authorization |
| `tenant` | Tenant claim được AS tin cậy phát hoặc mapping policy ở Server | Không tin `tenantId` trong tool arguments |
| `delegatedActor` | Thông tin ủy quyền được AS/hạ tầng kiểm chứng | Không tự gán từ lời nói của user |
| `approver` | Quy trình approval của Host/Server có xác minh | Không coi “user đồng ý” do model tự viết là bằng chứng |
| `sourceService` | Connection registry và service identity đã xác thực | Không lấy hostname do Client gửi làm quyền |

**Phân biệt subject và actor:** trong một flow “thay mặt người dùng”, `subject` có thể là user cuối, còn `clientId`/`actor` đại diện ứng dụng thực hiện. Cần ghi cả hai khi policy có cơ chế delegation hợp lệ. Với **client credentials**, chỉ có danh tính ứng dụng; không được tự suy người dùng cuối từ email nằm trong prompt.

### Ví dụ chủ thể service-only

```json
{
  "principalType": "SERVICE",
  "subjectRef": "svc-support-chat",
  "clientId": "support-chat-client",
  "delegatedActorRef": null,
  "tenantPartition": "service-allowlist",
  "identityProofSource": "OAUTH_CLIENT_CREDENTIALS"
}
```

Nếu service được phép tra cứu đơn theo quyền người dùng cuối, cần một policy rõ: Host đã xác thực user, Server chấp nhận delegation có thể kiểm chứng, hoặc dùng user-bound access token. Audit record phải phản ánh **nguồn quyền thật sự**. Không ghi `principalType=USER` chỉ để báo cáo trông đầy đủ khi Server chỉ thấy service token.

### Không tin request arguments làm danh tính

Ví dụ model gửi:

```json
{
  "name": "create_support_ticket",
  "arguments": {
    "orderId": "A-1001",
    "tenantId": "beta",
    "isAdmin": true
  }
}
```

`tenantId` và `isAdmin` ở đây là **dữ liệu do model/user có thể kiểm soát**. Server phải lấy quyền từ principal/claims/ủy quyền hợp lệ; nếu hai fields không thuộc schema, từ chối. Audit ghi `reasonCode=UNTRUSTED_IDENTITY_ARGUMENT` hoặc mã tương ứng, không nâng quyền theo arguments.

## 8. Định danh công cụ và đối tượng phải đủ để điều tra

Một MCP Client có thể kết nối nhiều Servers có tool tên giống nhau như `search` hoặc `create_ticket`. Chỉ ghi `toolName="search"` không đủ để xác định nơi thực thi.

Nên dùng **tool identity**:

```text
ToolIdentity = (
  canonicalMcpServerId,
  originalMcpToolName,
  optionalToolDefinitionVersionOrSchemaHash
)
```

- `canonicalMcpServerId` do Host/Server registry quản lý và xác minh.
- `originalMcpToolName` là tên MCP thực gửi trong `tools/call`.
- `schemaHash` hoặc revision hỗ trợ phát hiện tool thay đổi input contract.
- Nếu Host dùng alias tên tool cho model, audit có thể ghi **cả alias và tên gốc**, kèm connection đã chọn.

### Không log toàn bộ target object

Đối với `lookup_order_status("A-1001")`, có thể ghi:

```text
targetType = "order"
targetRef  = "order-ref-hashed-1001"
tenant     = "alpha"
```

Không cần ghi họ tên người nhận, địa chỉ, số điện thoại hoặc raw order JSON vào security audit nếu mục đích điều tra chỉ cần một reference đã có thể tra cứu theo quyền.

Nếu hệ thống phải hỗ trợ điều tra một đối tượng cụ thể, hãy dùng một **opaque reference** hoặc token hóa có khả năng đối chiếu qua hệ thống bảo vệ riêng, thay vì băm đơn giản một ID dễ đoán rồi mặc định nó vô danh. Hash của tập giá trị nhỏ có thể bị dò ngược.

## 9. Ghi nhận quyết định quyền: không chỉ boolean

Một audit event tốt không chỉ có `allowed=true`; nó nêu được **policy đã đánh giá, phạm vi, lý do và dữ kiện quyết định đáng tin cậy**.

### Các outcome của authorization

| Giá trị | Khi nào dùng | Execution phải ra sao |
| --- | --- | --- |
| `ALLOW` | Đã xác minh quyền và preconditions | Được phép tiếp tục; không đồng nghĩa thành công |
| `DENY` | Thiếu scope, sai tenant, thiếu approval, object không thuộc quyền | **Không gọi service tạo tác động phụ** |
| `ERROR` / `INDETERMINATE` | Không thể xác minh quyền do policy engine/backend lỗi | **Fail closed** theo yêu cầu an toàn; không coi là ALLOW |
| `NOT_EVALUATED` | Request không tới điểm kiểm tra quyền (ví dụ HTTP 401) | Chỉ có audit HTTP authentication, không giả một quyết định policy nghiệp vụ |

Không nên dùng `UNKNOWN` như synonym của `ALLOW`. Khi chính sách kiểm tra quyền không thể đọc dữ liệu để ra quyết định, thao tác nhạy cảm phải bị chặn cho tới khi có căn cứ.

### Reason codes chuẩn hóa

```text
MISSING_SCOPE
TENANT_MISMATCH
RESOURCE_NOT_OWNED
APPROVAL_REQUIRED
POLICY_ENGINE_UNAVAILABLE
SCHEMA_VALIDATION_FAILED
RATE_LIMIT_EXCEEDED
RESOURCE_NOT_FOUND_OR_NOT_VISIBLE
ALLOW_BY_ROLE_AND_TENANT
```

Các mã này là **enum do ứng dụng thiết kế**. Không đưa vào log thông tin nhạy cảm từ exception/DB query như “Bob không thể đọc đơn A-1001 của Alice” nếu điều đó làm lộ sự tồn tại của đối tượng.

### Policy version và điểm thực thi

Audit nên ghi:

```text
policyId      = "ticket-create"
policyVersion = "2026-11-01"
decision      = "DENY"
reasonCode    = "APPROVAL_REQUIRED"
enforcementAt = "MCP_SERVER_SERVICE"
```

Version cho phép tái hiện tại thời điểm sự cố hệ thống đã áp dụng logic nào. Nếu policy được cập nhật runtime, phải bảo toàn decision cùng đúng version đã dùng, không ghi version hiện tại vào sự kiện cũ.

**Không chỉ dựa vào Host tool filter.** `McpToolFilter` hoặc `ToolCallbackProvider` có thể quyết định tool nào được quảng bá cho model, nhưng phía Server vẫn phải kiểm tra quyền khi nhận `tools/call` trực tiếp.

## 10. Kết quả phải phản ánh trạng thái nghiệp vụ, không chỉ response MCP

MCP có nhiều lớp lỗi/kết quả:

| Tín hiệu | Ý nghĩa | Gợi ý audit |
| --- | --- | --- |
| HTTP `401` | Request chưa được xác thực | `AUTHENTICATION_REJECTED`, không gán user giả |
| HTTP `403` | HTTP authorization từ chối | `AUTHORIZATION_DECIDED=DENY` ở lớp HTTP |
| JSON-RPC `error` | Lỗi xử lý request/protocol/dispatch | `errorLayer=PROTOCOL`, lưu mã lỗi |
| `CallToolResult.isError=true` | Tool thực thi và báo lỗi có cấu trúc | `errorLayer=TOOL`, cần xem nghiệp vụ có tác động phụ không |
| JSON-RPC `result` / `isError=false` | Tool handler trả kết quả bình thường | Có thể là thành công, nhưng cần xác minh side effect |
| Timeout/EOF | Client chưa nhận response | `executionOutcome=UNKNOWN` nếu không biết trạng thái Server |
| HTTP `200` | Transport trả response HTTP | **Không đủ để kết luận tool thành công** |
| Cancellation notification | Bên gửi đề nghị hủy request | `CANCEL_REQUESTED`, không mặc định `CANCELLED` |

### Kết quả nên có hai trục

**Execution outcome:**

```text
BLOCKED
SUCCEEDED
FAILED
PARTIAL
CANCEL_REQUESTED
CANCELLED
TIMED_OUT
UNKNOWN
```

**Business effect:**

```text
READ_ONLY
NOT_STARTED
NOT_COMMITTED
COMMITTED
PARTIALLY_COMMITTED
ROLLED_BACK
UNKNOWN
```

Hai tập giá trị này là **mô hình audit ứng dụng**. Không đồng nhất `CANCELLED` với `ROLLED_BACK`: hệ thống có thể đã tạo một ticket rồi mới nhận yêu cầu hủy.

### Khi nào ghi `COMMITTED`?

- Khi application transaction đã commit và có bằng chứng nhất quán.
- Khi backend API xác nhận với hợp đồng rõ hoặc có truy vấn trạng thái đáng tin cậy.
- Với outbox/event-driven flow, khi đã commit **ý định đưa thông điệp vào hàng đợi** có thể ghi `OUTBOX_COMMITTED`, nhưng không được tự ghi `EXTERNAL_NOTIFICATION_SENT` nếu consumer chưa gửi thực sự.

Audit cần phân biệt **đã lưu yêu cầu gửi thông báo** và **đã phát thông báo ra ngoài**. Đây là lý do không nên chỉ ghi “ticket created” ngay khi bắt đầu gọi repository.

## 11. Liên kết toàn bộ đường đi bằng các định danh

Một lượt chat có thể chứa nhiều model tool calls, một tool call có thể retry nhiều lần, và nhiều MCP sessions có thể sử dụng cùng JSON-RPC ID.

### Các ID có mục đích khác nhau

| ID | Ý nghĩa | Phạm vi |
| --- | --- | --- |
| `chatTurnId` | Một lượt user chat | Host |
| `modelToolCallId` | Tool call do model/provider tạo | Model request |
| `invocationId` | Định danh logic của hành động được Host/Server đối chiếu | Workflow nghiệp vụ |
| `attemptId` | Một lần gửi tới MCP Server | Mỗi retry |
| JSON-RPC `id` | Liên kết MCP request với response | MCP connection/session |
| `traceId` | Tương quan span log across services | Observability |
| `idempotencyKeyRef` | Nhận diện hành động nghiệp vụ tránh lặp | Business operation |
| `Mcp-Session-Id` | MCP protocol session khi Server stateful | Transport, nhạy cảm |
| `progressToken` | Liên kết progress notifications | MCP request progress |

**Không dùng JSON-RPC `id` làm ID audit toàn cục.** Hai Clients khác nhau có thể cùng gửi `id=1`. Nên cấp `invocationId` dạng opaque và giữ mapping được xác minh giữa Host, Client và Server, đồng thời phân vùng requestId theo connection/session.

### Ví dụ retry

```text
chatTurnId = turn-10
modelToolCallId = tool-call-5
invocationId = inv-88
idempotencyKeyRef = idem-88

attempt-1: MCP JSON-RPC id=31, timeout, effect UNKNOWN
attempt-2: MCP JSON-RPC id=57, duplicate request detected
reconcile: ticket T-504 COMMITTED once
```

Audit phải cho biết **hai attempts cùng một action**, không ghi thành hai ticket thành công. Với lời gọi ghi không có idempotency, cần kiểm tra trạng thái trước retry; tuyệt đối không mặc định “không nhận response nghĩa là không tạo ticket”.

### Không dùng trace làm security token

`traceId`, `invocationId` và `idempotencyKeyRef` giúp đối chiếu nhưng **không cấp quyền**. Một Client gửi trace ID tùy ý không được phép đọc audit records, hủy request hoặc thao tác với object khác tenant.

## 12. Thiết kế record và audit service bằng Java

Ví dụ dưới đây là **Java thuần ở cấp ứng dụng**, không phụ thuộc tên class MCP SDK. Ý tưởng là không để nghiệp vụ tự ghép từng chuỗi log rời rạc. Thay vào đó, chuẩn hóa context, quyết định và outcome.

### 12.1. Cấu trúc audit event

```java
import java.time.Instant;
import java.util.Objects;

public record ToolAuditEvent(
        int schemaVersion,
        String eventId,
        String invocationId,
        String attemptId,
        String serverId,
        String toolName,
        String principalType,
        String subjectRef,
        String tenantPartition,
        String targetResourceRef,
        String policyId,
        String policyVersion,
        Decision decision,
        Outcome outcome,
        String reasonCode,
        String businessEffect,
        Instant occurredAt) {

    public enum Decision {
        ALLOW, DENY, ERROR, NOT_EVALUATED
    }

    public enum Outcome {
        BLOCKED, SUCCEEDED, FAILED, PARTIAL, UNKNOWN
    }

    public ToolAuditEvent {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(invocationId);
        Objects.requireNonNull(serverId);
        Objects.requireNonNull(toolName);
        Objects.requireNonNull(decision);
        Objects.requireNonNull(outcome);
        Objects.requireNonNull(occurredAt);
        if (schemaVersion < 1) {
            throw new IllegalArgumentException("Invalid schema version");
        }
    }
}
```

Record này là **mô hình tối giản**. Bản production nên thêm `eventType`, `traceId`, `clientId`, `delegatedActorRef`, `errorLayer`, `schemaHash` và validation các field bắt buộc theo từng event type. Không biến `subjectRef=null` thành quyền anonymous được phép.

### 12.2. Tách sink khỏi service

```java
public interface AuditSink {
    void append(ToolAuditEvent event);
}
```

Một implementation có thể ghi vào database audit, message broker hoặc log pipeline được kiểm soát. Interface không quy định độ bền, retry hay transaction: những tính chất đó phải được **thiết kế, đo và kiểm thử riêng**.

### 12.3. Kiểm tra policy trước tác động phụ

```text
# PSEUDOCODE: orchestration do ứng dụng thiết kế

onMcpToolsCall(mcpRequest, authenticatedTransportContext):
    ctx = buildTrustedContext(
        principalFromAuthentication,
        trustedTenant,
        serverId,
        originalMcpToolName,
        invocationId,
        traceId
    )

    appendAudit(INVOCATION_RECEIVED, ctx)

    validation = validateInputSchemaAndTarget(mcpRequest)
    if validation fails:
        appendAudit(INVOCATION_FINISHED,
                    decision=NOT_EVALUATED,
                    outcome=BLOCKED,
                    reason=SCHEMA_VALIDATION_FAILED)
        return safeToolError

    decision = policyEngine.evaluate(
        principal=ctx.principal,
        tool=ctx.tool,
        target=validatedTarget,
        requiredScope=policy.requiredScope
    )

    appendAudit(AUTHORIZATION_DECIDED, decision, policyVersion)

    if decision != ALLOW:
        appendAudit(INVOCATION_FINISHED,
                    decision=decision,
                    outcome=BLOCKED)
        return safeAuthorizationDenial

    if toolHasSideEffect:
        validateApprovalAndIdempotency()

    try:
        result = businessService.execute()
        effect = inspectCommittedBusinessResult(result)
        appendAudit(INVOCATION_FINISHED,
                    decision=ALLOW,
                    outcome=SUCCEEDED,
                    businessEffect=effect)
        return result
    catch failure:
        effect = determineEffectOrUnknown(failure)
        appendAudit(INVOCATION_FINISHED,
                    decision=ALLOW,
                    outcome=FAILED_OR_UNKNOWN,
                    businessEffect=effect)
        return safeBusinessFailure
```

Các hàm `appendAudit`, `policyEngine.evaluate` và `businessService.execute` là **pseudocode**, không phải MCP Java SDK API. Không áp dụng nguyên tắc “catch mọi exception thì ghi NOT_COMMITTED” vì timeout có thể đến **sau commit**.

## 13. Gắn audit vào Spring AI MCP Server ở điểm nào?

Tùy Spring AI Starter/SDK version, tool handler có thể được khai báo bằng `@Tool`, `MethodToolCallbackProvider`, một adapter từ `ToolCallback` hoặc đăng ký trực tiếp bằng MCP Java SDK. Không nên bịa một annotation `@McpAudit` hay interceptor class là API có sẵn của mọi version.

### Ba điểm có thể gắn audit

1. **HTTP/transport boundary:** ghi nhận authentication success/failure, trace, endpoint, session partition và loại request. Thường không biết đầy đủ tool-specific business outcome.
2. **MCP tool dispatch/handler boundary:** lấy tên tool, arguments đã validate, request context và ra quyết định quyền; ghi `INVOCATION_RECEIVED` / `AUTHORIZATION_DECIDED`.
3. **Business service/transaction boundary:** ghi tác động thực tế, record ID, trạng thái commit/outbox; nguồn sự thật cho `businessEffect`.

Khi ứng dụng xử lý prompt/resource, có thể audit tương tự `prompts/get` hoặc `resources/read`, nhưng bài tập trung tool hành động: **đừng chỉ log HTTP path `/mcp` vì nhiều JSON-RPC methods dùng chung path**.

### Minh họa handler Java (phụ thuộc Starter version)

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class SupportMcpTools {

    private final TicketActionService ticketActionService;

    public SupportMcpTools(TicketActionService ticketActionService) {
        this.ticketActionService = ticketActionService;
    }

    @Tool(description = "Tạo phiếu hỗ trợ trong phạm vi được ủy quyền")
    public String createSupportTicket(
            @ToolParam(description = "Mã đơn liên quan") String orderId,
            @ToolParam(description = "Nội dung yêu cầu") String summary) {

        // Không lấy principal/tenant từ các tham số do model sinh.
        return ticketActionService.createTicket(orderId, summary);
    }
}
```

`TicketActionService` do ứng dụng tự xây, chịu trách nhiệm authz, approval, idempotency và commit/audit. `@Tool` và `@Component` **không tự bảo đảm** MCP Server đã đăng ký công cụ; cần xác minh `tools/list` ở phiên bản hiện tại.

### Tại sao audit chỉ dùng Spring AOP có thể thiếu?

- Self-invocation có thể không đi qua Spring proxy.
- Exception có thể phát trước/sau interceptor mà event không phản ánh commit.
- Handler tạo ở ngoài Spring container có thể không được intercept.
- Reactive/async callback có thể hoàn tất sau khi method ban đầu trả về `Mono`/`CompletableFuture`.
- Một thao tác có thể gọi database và message broker, gây **partial effect** dù method ném exception.

Do đó, đặt audit gần **điểm thực thi có thẩm quyền** và kiểm chứng bằng end-to-end test. AOP chỉ là một kỹ thuật bổ sung, không tự tạo bảo đảm audit toàn vẹn.

## 14. SecurityContext và audit actor trong Servlet/reactive/async

Trong một Spring MVC Servlet request, bạn có thể lấy principal từ `SecurityContextHolder` **khi đang ở thread xử lý có security context hợp lệ**. Nhưng khi MCP tool chạy ở executor hoặc reactive pipeline, context không tự động tồn tại ở mọi thread.

| Môi trường | Lấy danh tính an toàn | Rủi ro |
| --- | --- | --- |
| Servlet/WebMVC | `Authentication` từ Spring Security context của request | Chuyển thread làm mất context |
| Reactive/WebFlux | Reactor security context theo Spring Security Reactive | Dùng ThreadLocal sai dẫn đến actor null/nhầm |
| Async `CompletableFuture`/executor | Propagate immutable trusted context hoặc cơ chế security context được hỗ trợ | Principal/request context mất hoặc rò giữa tasks |
| STDIO MCP Server | Trust model của host/subprocess, credential được thiết kế riêng | Không có sẵn HTTP Bearer principal |
| Service-token MCP Client | Service identity từ token | Không suy người dùng cuối từ prompt |

### Kiểu context mà ứng dụng tự quản lý

```java
public record TrustedToolContext(
        String invocationId,
        String traceId,
        String canonicalServerId,
        String toolName,
        String principalType,
        String subjectRef,
        String clientId,
        String tenantPartition,
        String policyVersion) {}
```

Record là **dữ liệu được tạo sau khi xác thực**, không nhận từ JSON do model sinh ra. Nếu cần truyền context qua async boundary, dùng immutable object được thiết kế riêng, không nhét bearer token vào object chuyển cho model.

**Không lấy `principalId` từ `tools/call.arguments.userId`** để ghi audit rồi tin đó là actor. Nếu user có thể tự ghi “alice”, audit sẽ thành bằng chứng sai.

## 15. Thiết kế audit đáng tin khi ghi dữ liệu có tác động phụ

Một bài audit đúng không chỉ có schema đẹp; nó cần xử lý failure tại thời điểm ghi.

### Vấn đề dual-write

Nếu code làm:

```text
1. Ghi ticket vào database -> COMMIT
2. Gửi audit event ra broker -> NETWORK ERROR
```

Kết quả: ticket tồn tại nhưng **không có audit record**. Nếu đảo thứ tự:

```text
1. Gửi audit "COMMITTED"
2. Ghi ticket -> ROLLBACK
```

Kết quả: audit tuyên bố có effect nhưng nghiệp vụ chưa commit.

### Transactional outbox

Một thiết kế phù hợp khi ticket và outbox cùng nằm trong một database transactional:

```mermaid
sequenceDiagram
    participant S as Tool Service
    participant DB as Business Database
    participant R as Outbox Relay
    participant A as Audit Store

    S->>DB: BEGIN
    S->>DB: Insert ticket
    S->>DB: Insert audit outbox event (same transaction)
    S->>DB: COMMIT
    DB-->>S: Commit succeeded
    R->>DB: Fetch pending audit outbox
    DB-->>R: Event
    R->>A: Append audit (idempotent by eventId)
    A-->>R: Ack
    R->>DB: Mark delivered
```

**Outbox không làm mọi thứ “exactly once” tự động.** Broker/relay có thể gửi lặp nếu crash giữa append và ack. Audit sink phải có **deduplication theo `auditEventId`** hoặc xử lý idempotent, và cần theo dõi độ trễ/những event còn pending.

### Cần ghi cả quyết định DENY

Một quyết định từ chối **không có giao dịch nghiệp vụ** để tận dụng outbox. Có thể ghi vào audit store riêng/append-only log với chính sách fail-safe phù hợp. Phải có **cơ chế phát hiện và cảnh báo** nếu audit sink không nhận được event, đặc biệt với hoạt động có rủi ro cao.

### Khi audit sink lỗi: fail-open hay fail-closed?

| Tình huống | Lựa chọn chính sách | Đánh đổi |
| --- | --- | --- |
| Tool tạo giao dịch nhạy cảm bắt buộc có audit | Có thể **fail closed** trước khi cho phép side effect, hoặc dùng outbox cùng transaction | Giảm availability nhưng giữ tính kiểm chứng |
| Tool chỉ đọc ít rủi ro, sink tạm unavailable | Có thể có degraded mode có kiểm soát theo policy | Cần cảnh báo và tránh mất vĩnh viễn audit |
| Audit sink timeout sau commit | Không được báo “business rollback” nếu chưa xác minh | Tách business effect và audit delivery state |
| Rủi ro tuân thủ bắt buộc không mất audit | Durable queue/outbox và alert khi backlog tăng | Tăng vận hành, storage, xử lý duplicate |

Không có một chế độ fail-open/fail-closed đúng cho mọi tổ chức. Yêu cầu tuân thủ, phân loại hành động và khả năng bảo đảm lưu phải được thống nhất. **Không tự đổi `businessOutcome=FAILED` chỉ vì audit sink lỗi nếu ticket đã commit thành công.**

## 16. Bảo vệ audit khỏi rò rỉ và giả mạo

Audit lưu thông tin về quyền, công cụ và hoạt động của người dùng; bản thân nó có thể là dữ liệu nhạy cảm.

### Những dữ liệu nên tránh ghi

- Access token, refresh token, Authorization header, cookie, session secret.
- Toàn bộ user prompt, chain-of-thought, system instructions hoặc nội dung tài liệu nội bộ.
- Arguments có mật khẩu, số thẻ, email, địa chỉ, hồ sơ cá nhân.
- Toàn bộ tool result chứa thông tin đơn hàng/khách hàng.
- Raw `Mcp-Session-Id`, URL query có token.
- Exception stack trace có SQL connection strings hoặc headers nhạy cảm.
- Nội dung `@Tool.description` không được duyệt.

**Chỉ ghi fields cần thiết để trả lời mục đích audit.** Đối với target, ưu tiên opaque reference, loại đối tượng, mã lỗi và dữ liệu đã được khử nhận diện theo chính sách.

### Tránh log injection

Một argument do user/model cung cấp có thể chứa xuống dòng, dấu quote, JSON fragment hoặc nội dung giống “ALLOWED admin=true”. Nếu nối chuỗi:

```java
// KHÔNG NÊN làm theo mẫu này trong audit production.
logger.info("Tool called: " + untrustedToolArguments);
```

Người dùng có thể chèn dòng giả vào log text. Dùng **structured serialization** qua thư viện đáng tin cậy, escape/validate field string và giới hạn byte. Không parse log text của user thành event trusted.

### Tamper resistance và quyền truy cập

Một audit store nên có:

1. Quyền append hạn chế cho producer; người dùng nghiệp vụ không được sửa/xóa event.
2. Phân quyền **đọc audit** độc lập với quyền gọi tool.
3. Chính sách retention/xóa dữ liệu phù hợp nghĩa vụ và loại dữ liệu.
4. Mã hóa khi truyền/lưu trữ và quản lý khóa.
5. Thời gian đồng bộ, schema version và định danh event không trùng.
6. Alert khi audit pipeline dừng, backlog lớn hoặc event thiếu.
7. Cơ chế integrity như append-only/WORM hoặc hash chaining/ký số **khi đã được triển khai và quản lý khóa đúng cách**.

Hash chain chỉ hỗ trợ phát hiện thay đổi khi có checkpoint/anchor đáng tin cậy; **không** mặc định một giá trị SHA-256 trên event là bằng chứng bất biến. Người có quyền sửa cả dữ liệu và hash mà không có điểm neo độc lập vẫn có thể chỉnh sửa lịch sử.

### Quyền riêng tư và retention

Không đặt retention “vĩnh viễn” cho mọi log theo thói quen. Phân loại event nào cần lưu, thời hạn, ai có quyền truy vấn và yêu cầu ẩn/xóa dữ liệu theo chính sách áp dụng. Nếu audit phải giữ một reference lâu hơn bản ghi nghiệp vụ, cần cách thu hồi/ẩn liên kết nhận diện khi hợp pháp, không mở quyền đọc rộng vì mục đích hỗ trợ điều tra.

## 17. Audit xuyên nhiều MCP Servers và nhiều tenant

Khi Host nối nhiều MCP Servers, đừng gộp audit bằng tool name đơn lẻ:

```text
orders-mcp  / search
support-mcp / search
```

Hai tool khác nhau dù có tên `search`. Định danh cần có `canonicalServerId` + `originalToolName` và, khi có alias, `modelVisibleToolName`. Có thể gắn `toolSchemaHash` để phát hiện thay đổi quyền/hành vi sau nâng cấp.

### Ví dụ bản ghi lọc theo tenant

```text
Server: orders-mcp
Actor:  alice (principal từ JWT đã verify)
Tenant: alpha
Tool:   lookup_order_status
Target: order A-1001
Policy: orders-read@2026-11-01
Decision: ALLOW
Outcome: SUCCEEDED
```

Một tool gọi với `target=A-1001` nhưng principal ở tenant `beta` phải được từ chối ở Server ngay cả khi Host đã quảng bá tool cho model. Audit phải phản ánh **tenant thực tế của principal** và **đối tượng được yêu cầu**, không sửa chúng cho khớp user arguments.

### Cross-server trace và identity propagation

Khi MCP Server gọi service khác:

- Dùng một correlation/trace ID có cấu trúc và tránh log token.
- Xác định service gọi tiếp theo **thực sự được ủy quyền** thay mặt ai.
- Không truyền user identity qua header do Client tự khai rồi coi đó là trusted mà chưa có gateway/AS kiểm chứng.
- Audit decision ở mỗi service có thẩm quyền; không chỉ giữ một record `ALLOW` tại gateway.
- Nếu tool gọi nhiều downstream services, kết quả cuối có thể là `PARTIAL`; không tự gộp thành `SUCCEEDED`.

### Nhiều attempts nhưng một business action

Với retry qua MCP Client, nên tạo `invocationId`/idempotency key cho **hành động logic**, và `attemptId` riêng từng lần gửi. Nếu tool không hỗ trợ idempotency, audit phải nêu rõ uncertainty sau lỗi mất response, tránh đếm tất cả attempts như những hành động độc lập đã hoàn tất.

## 18. Timeout, hủy và sự kiện đến trễ

Audit phải thể hiện cả **ý định hủy** và **tác động thực tế**.

```text
T0: Client tools/call id=41; invocationId=inv-41.
T1: Server policy ALLOW, bắt đầu tạo ticket.
T2: Database commit ticket T-504.
T3: Client timeout, chưa nhận response.
T4: User nhấn "Hủy", Host gửi cancellation nếu SDK hỗ trợ.
T5: Server đã hoàn thành nên hủy không thể rollback.
T6: Reconciliation xác nhận ticket T-504 vẫn tồn tại.
```

Audit đúng:

```text
AUTHORIZATION_DECIDED = ALLOW
BUSINESS_EFFECT       = COMMITTED
CLIENT_OBSERVATION    = TIMEOUT
CANCEL_REQUESTED      = TRUE
CANCEL_EFFECT         = TOO_LATE_OR_NOT_APPLIED
RECONCILED            = TRUE
```

Audit sai:

```text
CANCEL_REQUESTED = TRUE
=> OUTCOME=CANCELLED
=> BUSINESS_EFFECT=ROLLED_BACK  # Không có bằng chứng!
```

**Quy tắc:** Client transport timeout không phủ định commit ở Server; việc gửi `notifications/cancelled` không có nghĩa backend đã dừng. Nếu cần xác minh, dùng idempotency key, transaction ID hoặc truy vấn trạng thái tác vụ qua service được cấp quyền.

### Thứ tự sự kiện không luôn trùng thời gian thực

Audit events có thể đi qua broker khác nhau và đến kho lưu **không theo thứ tự**. Không sắp xếp duy nhất bằng `recordedAt`; nên giữ `occurredAt`, `eventSequence` hoặc revision do nguồn đáng tin cậy cấp. Đối với một invocation, terminal state phải được xác định bằng state machine/cơ chế reconcile, không đơn giản “event ghi cuối cùng thắng”.

## 19. Quan sát chất lượng audit bằng metric và cảnh báo

Những tên dưới đây là **metric đề xuất ở tầng ứng dụng**, không phải metric mặc định của Spring AI:

| Metric | Ý nghĩa |
| --- | --- |
| `mcp_tool_invocations_total` | Số lần tool được yêu cầu theo Server/tool nhóm |
| `mcp_authz_decisions_total` | Số ALLOW/DENY/ERROR theo policy |
| `mcp_tool_outcomes_total` | SUCCEEDED/FAILED/BLOCKED/PARTIAL/UNKNOWN |
| `audit_events_written_total` | Số event ghi thành công |
| `audit_events_failed_total` | Event ghi thất bại |
| `audit_outbox_pending` | Backlog chưa chuyển tới audit store |
| `audit_delivery_lag_seconds` | Độ trễ từ phát event tới lưu bền vững |
| `audit_reconciliation_pending` | Số hành động chưa xác minh outcome |
| `mcp_unknown_business_effect_total` | Số lần chưa xác định side effect |
| `mcp_authz_denials_total` | Tín hiệu kiểm tra quyền bất thường |

Đừng gắn user ID, `orderId`, token, `invocationId` hoặc session ID thô vào nhãn metric, vì cardinality có thể bùng nổ và rò dữ liệu. Metric tổng hợp không thay thế audit records chi tiết.

### Alert gợi ý

- Tỷ lệ `DENY` tăng đột biến theo Server/tool.
- Tool có tác động phụ được thực hiện mà thiếu `AUTHORIZATION_DECIDED`.
- Audit sink unavailable hoặc outbox backlog vượt ngân sách.
- Số `UNKNOWN` lâu không được reconcile.
- Business record có commit nhưng không tìm thấy audit event tương ứng.
- Một invocation có **hai business records** khác nhau dù sử dụng cùng idempotency key.
- Nhiều yêu cầu cross-tenant bị từ chối lặp lại từ cùng client identity.

Cần phân biệt lỗi vận hành hợp pháp (deploy/config thiếu scope) với hành vi ác ý. Không tự gán kết luận “tấn công” chỉ từ số `DENY`.

## 20. Thiết kế truy vấn điều tra và quyền xem audit

Audit hữu ích khi một nhân viên có quyền có thể trả lời:

> “Ngày 28/11, ai đã yêu cầu tạo ticket cho đơn A-1001? Tool nào được gọi? Chính sách có cho phép không? Ticket có được tạo thật không? Có retry hoặc hủy không?”

Một truy vấn điều tra lý tưởng:

```text
lookupAuthorizedAudit(
  targetRef = "order-ref-hashed-1001",
  timeWindow = [2026-11-28T00:00:00Z, 2026-11-29T00:00:00Z],
  eventTypes = [TOOL_PROPOSED, AUTHORIZATION_DECIDED,
                INVOCATION_FINISHED, INVOCATION_RECONCILED]
)
=> group by invocationId
=> show actor and delegated identity (redacted as needed)
=> show server/tool, policy decision, approval, attempts
=> show business effect and reconciliation evidence
```

Đây là **pseudocode truy vấn**, không phải tên một API có sẵn. Quyền xem audit phải có role/scope riêng, có thể bị giới hạn theo tenant và mục đích điều tra. Không cho user bình thường liệt kê mọi `subjectRef` hoặc mọi failed authorization attempts trong hệ thống.

### Chuỗi bằng chứng tối thiểu

```text
User chat turn
  └─ Model tool proposal (Host audit)
      └─ Approved/blocked by Host policy
          └─ MCP invocation attempt
              └─ HTTP/MCP authenticated principal
                  └─ Server authorization decision
                      └─ Business effect + transaction reference
                          └─ MCP result / timeout / error
                              └─ Reconciliation event if needed
```

Nếu chuỗi có khoảng trống, ghi là **không đủ bằng chứng**, không tự điền thông tin chủ thể hoặc outcome.

## 21. Ma trận kiểm thử audit cho phân quyền công cụ

Chạy test ở **Server MCP** và **Host ChatClient**. Dùng fixture user `alice` alpha, `bob` beta, `ops-alpha` có quyền tạo ticket và một service principal. Có thể dùng fake clock/audit sink để điều khiển thời điểm, nhưng kết quả authorization và business commit phải được kiểm chứng bằng handler/backend thật trong integration tests.

### Nhóm chủ thể và quyết định quyền

| ID | Tình huống | Kết quả PASS |
| --- | --- | --- |
| `ACT-01` | Alice gọi `lookup_order_status` qua ChatClient | Audit subjectRef đúng identity đã xác minh |
| `ACT-02` | Service token gọi tool | `principalType=SERVICE`, không tự gán user cuối |
| `ACT-03` | Gọi tool với `tenantId` giả trong arguments | Tenant audit không bị thay từ untrusted args |
| `ACT-04` | Hai Clients có cùng JSON-RPC `id` | Invocation vẫn được phân biệt theo session/connection |
| `ACT-05` | Authorization Code delegated user context | Ghi subject/actor đúng cơ chế delegation thực |
| `AUTH-01` | Alice có `orders:read` đọc đơn alpha | `decision=ALLOW` và outcome tương ứng |
| `AUTH-02` | Alice thiếu `tickets:write` tạo ticket | `DENY`, `BLOCKED`, không có record ticket |
| `AUTH-03` | Bob beta đọc đơn alpha | `DENY`, không lộ target details nhạy cảm |
| `AUTH-04` | Không truy cập được policy engine | `ERROR/INDETERMINATE`, fail closed |
| `AUTH-05` | Tool bị ẩn khỏi `tools/list` nhưng gọi trực tiếp | Server vẫn audit và kiểm tra quyền |
| `AUTH-06` | Approval bắt buộc chưa được cấp | `APPROVAL_REQUIRED`, không side effect |
| `AUTH-07` | Policy version đổi giữa hai requests | Mỗi audit ghi đúng policy version đã dùng |
| `AUTH-08` | MCP HTTP thiếu Bearer token | Audit authentication failure, không gán subject giả |
| `AUTH-09` | Token đúng nhưng sai audience | HTTP từ chối, không có handler success |

### Nhóm tool và kết quả nghiệp vụ

| ID | Tình huống | Kết quả PASS |
| --- | --- | --- |
| `TOOL-01` | Hai Servers cùng tool name | Audit giữ `canonicalServerId` và tên gốc |
| `TOOL-02` | Host alias `orders_search` → `search` | Audit liên kết alias với tool/Server gốc |
| `TOOL-03` | Tool schema thay đổi giữa releases | Ghi schema version/hash hoặc phát hiện thiếu review |
| `TOOL-04` | Tool chỉ đọc thành công | `businessEffect=READ_ONLY` |
| `TOOL-05` | Ticket commit thành công | `businessEffect=COMMITTED` kèm recordRef |
| `TOOL-06` | DB rollback | Audit không ghi COMMITTED giả |
| `TOOL-07` | Ghi một phần rồi lỗi downstream | `PARTIAL` hoặc trạng thái tương đương có bằng chứng |
| `TOOL-08` | JSON-RPC `error` | `errorLayer=PROTOCOL` và mã lỗi phù hợp |
| `TOOL-09` | `CallToolResult.isError=true` | Không nhầm với HTTP transport error |
| `TOOL-10` | HTTP 200 + tool error | Không ghi `SUCCEEDED` chỉ từ HTTP 200 |
| `TOOL-11` | Tool result chứa PII | Không ghi payload thô vào audit |
| `TOOL-12` | Client timeout sau Server commit | `UNKNOWN` tại Client, reconcile thành COMMITTED |

### Nhóm độ bền, bảo mật và vòng đời

| ID | Tình huống | Kết quả PASS |
| --- | --- | --- |
| `DUR-01` | Commit ticket nhưng broker audit tạm lỗi | Outbox giữ event, không mất audit |
| `DUR-02` | Outbox relay gửi trùng một event | Audit sink dedup theo `auditEventId` |
| `DUR-03` | Audit store unavailable khi tool nhạy cảm | Fail policy được thực thi, có alert |
| `DUR-04` | Decision DENY không có business transaction | Vẫn có audit denial bền vững theo policy |
| `DUR-05` | Events đến sai thứ tự | Query/reconciler vẫn dựng đúng trạng thái |
| `DUR-06` | Pending outbox vượt threshold | Cảnh báo, đo được delivery lag |
| `SEC-01` | Tool arguments chứa token/password | Log/audit không lộ secret |
| `SEC-02` | Tool description chứa newline/JSON injection | Structured logs không sinh event giả |
| `SEC-03` | User tenant beta truy vấn audit alpha | Bị từ chối |
| `SEC-04` | Kẻ không có quyền cố sửa/xóa audit | Không thay đổi records; có cảnh báo nếu cần |
| `SEC-05` | Audit event có hash | Tuyên bố integrity chỉ khi có anchor/key policy thật |
| `LIFE-01` | Timeout rồi retry cùng idempotency key | Hai attempts, một business action |
| `LIFE-02` | Hủy sau khi commit | Có `CANCEL_REQUESTED`, effect COMMITTED giữ nguyên |
| `LIFE-03` | Progress notification đến trễ | Không ghi kết quả ngược về RUNNING |
| `LIFE-04` | Restart MCP Client/Server | Correlation và session partitions không nhầm |
| `LIFE-05` | Async/Reactor context đổi thread | Actor vẫn đúng, không bị null/nhầm user |
| `COMP-01` | Nâng Spring AI/MCP Java SDK | Audit hooks và contract vẫn được xác minh |
| `OBS-01` | Alert audit sink failure hoặc nhiều DENY | Metric và cảnh báo kích hoạt đúng |

**Nhóm test âm tính PASS** khi lời gọi bị từ chối đúng và audit có quyết định rõ, đồng thời không xuất hiện side effect ngoài quyền. Bài kiểm thử không được chỉ assert một chuỗi log rồi bỏ qua kiểm tra database/outbox và quyền đọc audit.

### Bất biến cần giữ

```text
Actor identity đến từ authentication/delegation đã xác minh.
Tool identity = trusted server + original tool name.
Authorization DENY => không có side effect do invocation đó.
Authorization ALLOW != execution SUCCEEDED.
HTTP 200 != business effect COMMITTED.
Timeout/cancel request != rollback confirmed.
Một business action có thể nhiều invocation attempts.
Không có raw token/secret trong audit payload.
Không để user khác tenant đọc toàn bộ audit.
Không kết luận "no audit" chỉ vì trace bị sampling.
Event idempotency và outbox được kiểm tra khi có retry.
```

## 22. Quy trình thực hành từng bước

### Bước 1 — Cố định môi trường

Ghi Spring Boot, Spring AI BOM, MCP Java SDK, transport (STDIO hoặc Streamable HTTP), negotiated protocol version, model/tool calling capability, auth mechanism và owner của MCP Client/Server. Không dùng API hook của bản Starter khác nếu chưa đối chiếu release.

### Bước 2 — Chuẩn bị dữ liệu và quyền

Tạo fixture `A-1001` thuộc tenant alpha, `B-1001` thuộc beta. User `alice` có quyền đọc đơn alpha, `bob` có quyền đọc beta, `ops-alpha` được tạo ticket sau approval. Định nghĩa policy version `2026-11-01` để audit ổn định.

### Bước 3 — Định nghĩa audit schema

Chọn `auditEventId`, `invocationId`, `attemptId`, `principalType`, `subjectRef`, `tenantPartition`, `serverId`, `toolName`, `decision`, `reasonCode`, `executionOutcome` và `businessEffect`. Thêm schemaVersion và timestamp. Thiết lập redaction/size limits.

### Bước 4 — Gắn điểm ghi tại Server

Thực hiện xác thực, validation, authorization và ghi decision **trước** khi business service thực hiện tác động phụ. Ghi outcome ở điểm có bằng chứng commit/rollback. Đối với HTTP auth failure, ghi ở authentication layer mà không bịa một Server-side business decision.

### Bước 5 — Tích hợp audit đáng tin cho tool ghi

Ghi ticket và audit outbox trong cùng giao dịch khi kiến trúc phù hợp. Relay dùng `auditEventId` idempotent, có retry/backoff và cảnh báo backlog. Với hành động ghi nhiều downstream services, theo dõi từng effect và reconciliation.

### Bước 6 — Gắn Host correlation

Ở Spring AI Host, ghi model tool proposal, callback selection, approval và MCP request correlation. Không tự phát event `BUSINESS_COMMITTED` chỉ từ câu trả lời của model. Trace tool request phải ghép được với Server `invocationId` qua cơ chế mapping đáng tin cậy.

### Bước 7 — Chạy tình huống hợp lệ, từ chối và lỗi

Lần lượt chạy `lookup_order_status` thành công, `create_support_ticket` bị từ chối, gọi cross-tenant, tool business error, HTTP timeout, retry có idempotency và cancellation trễ. Đối chiếu audit với database/outbox.

### Bước 8 — Kiểm tra truy vấn và quyền xem audit

Dùng một tài khoản kiểm toán có quyền để truy vấn theo trace/invocation/time window; thử tài khoản tenant khác để xác minh truy cập bị từ chối. Đảm bảo report không có token hoặc raw PII.

### Bước 9 — Hoàn thành biên bản nghiệm thu

```markdown
# MCP Tool Authorization Audit — Acceptance Report

Environment:
- Spring Boot / Spring AI / MCP Java SDK versions:
- MCP transport and server endpoints:
- Negotiated protocolVersion:
- Chat model and ToolCallback integration:
- Authentication / delegation model:
- Tenant and policy engine:
- Audit sink and retention policy:

Audit contract:
- Schema version:
- Event types:
- Principal and actor source:
- Trusted server/tool identity:
- Policy ID/version:
- Correlation and idempotency keys:
- Decision and outcome enums:
- Business effect verification:
- Redaction and log access:
- Outbox/retry/dedup design:

| Group | IDs | PASS/FAIL/N/A | Evidence |
| --- | --- | --- | --- |
| Actor identity | ACT-01..ACT-05 | | |
| Authorization | AUTH-01..AUTH-09 | | |
| Tool/result | TOOL-01..TOOL-12 | | |
| Durability | DUR-01..DUR-06 | | |
| Audit security | SEC-01..SEC-05 | | |
| Lifecycle | LIFE-01..LIFE-05 | | |
| Compatibility | COMP-01 | | |
| Observability | OBS-01 | | |

Evidence:
- Authenticated/denied tool invocations:
- Audit events with redacted actor, tool and target refs:
- Policy decision + policyVersion:
- Database transaction/outbox evidence:
- Timeout/retry/reconciliation:
- No-token-leak checks:
- Cross-tenant audit read denial:
- ChatClient → ToolCallback → MCP Server trace:

Decision: COMPLETED / NEEDS_WORK
```

**Definition of Done:** mỗi hành động có thể đối chiếu được **chủ thể đáng tin cậy**, **MCP Server/tool/target**, **quyết định quyền theo policy version** và **kết quả nghiệp vụ đã xác minh**. Các lần từ chối phải được ghi, thao tác ghi không được mất audit khi commit, dữ liệu audit không được rò credential/tenant và những trạng thái chưa xác định phải được reconcile.

## 23. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ log “`tools/call` thành công” | Không biết actor, policy hay side effect | Audit có bốn trụ cột |
| Dùng `clientInfo.name` làm danh tính user | Dễ giả mạo và gán trách nhiệm sai | Authentication/delegation tin cậy |
| Dùng `tenantId` trong tool arguments để audit actor | Model/user có thể tự ghi tenant khác | Tenant từ principal và Server policy |
| Chỉ audit `ALLOW`, bỏ `DENY` | Mất bằng chứng vượt quyền | Ghi audit rejection trước execution |
| Coi `ALLOW` là `SUCCEEDED` | Báo thành công giả khi backend lỗi | Tách decision và outcome |
| Coi HTTP 200 là business commit | Tool có thể trả `isError=true` hoặc partial | Đối chiếu transaction/result |
| Ghi “rollback” khi Client timeout | Backend có thể đã commit | Outcome UNKNOWN và reconcile |
| Gộp retry thành nhiều business actions | Đếm tác động phụ trùng | Invocation/attempt/idempotency refs |
| Chỉ ghi audit sau commit qua network | Dễ mất event khi broker lỗi | Transactional outbox hoặc cơ chế bền vững tương đương |
| Cho rằng outbox tự exactly-once | Relay có thể gửi trùng | Dedup/idempotent audit consumer |
| Lấy principal từ ThreadLocal trong reactive flow | Identity null/nhầm | Context propagation đúng runtime |
| AOP trên self-invoked service | Bỏ qua interceptor/auth | Điểm enforcement thật và integration test |
| Log raw prompt/arguments/token | Rò bí mật hoặc PII | Redaction, field allowlist, size limits |
| Băm ID dễ đoán rồi coi dữ liệu vô danh | Có thể dò ngược | Opaque refs/tokenization có kiểm soát |
| Hash event rồi tuyên bố tamper-proof | Kẻ có quyền sửa cả hash vẫn giả được | Append-only + trusted anchor/key policy |
| Cho mọi user đọc audit để tự kiểm tra | Lộ lịch sử và metadata tenant khác | Audit read authorization riêng |
| Để tool cùng tên từ nhiều Servers dùng chung audit identity | Điều tra nhầm Server | Canonical server ID + original tool name |
| Chỉ xem trace sampling như audit | Có thể thiếu cuộc gọi | Durable audit pipeline độc lập |
| Không quản lý event đến trễ | Trạng thái bị ghi lùi | Sequence/reconciliation |
| Không cảnh báo audit backlog | Mất khả năng phát hiện thiếu event | Metric/alert và runbook vận hành |

## 24. Câu hỏi tự kiểm tra

1. Vì sao log HTTP `200` không đủ để chứng minh `create_support_ticket` đã thành công?
2. Audit cần những trường nào để trả lời “ai, công cụ nào, quyết định quyền gì, kết quả ra sao”?
3. Khi `ChatClient` dùng một service token cho nhiều user, nên ghi `subject` và `clientId` thế nào?
4. Vì sao `tenantId` trong tool arguments không phải nguồn danh tính đáng tin?
5. `AuthorizationDecision=ALLOW` khác `ExecutionOutcome=SUCCEEDED` ở đâu?
6. Audit cần ghi gì khi policy engine không thể kết luận quyền?
7. Vì sao các request bị `DENY` cũng cần audit dù không có side effect?
8. JSON-RPC request ID, invocation ID, attempt ID và idempotency key khác nhau thế nào?
9. Nếu Server timeout sau khi database commit, Host nên ghi kết quả gì trước khi reconciliation?
10. Outbox giúp giải quyết lỗi dual-write thế nào và vì sao relay vẫn có thể tạo duplicate?
11. `CallToolResult.isError=true` khác JSON-RPC `error` và HTTP 401 ở đâu?
12. Vì sao một tool `search` phải đi kèm Server ID trong audit?
13. Khi Client gửi cancellation sau commit, có thể ghi `ROLLED_BACK` không?
14. Làm sao ngăn tool arguments chứa newline/JSON giả tạo log entry?
15. Vì sao hash của ID nhỏ/dễ đoán chưa chắc là ẩn danh?
16. Làm sao kiểm chứng Method Security/AOP thực sự chạy ở MCP Server handler?
17. Audit trong WebFlux/async phải lấy principal ở đâu để không nhầm user?
18. Khi nào cần fail closed nếu audit sink unavailable?
19. Vì sao trace sampling không thay thế audit bền vững?
20. Những phép thử nào chứng minh audit records vừa có khả năng điều tra vừa không lộ thông tin tenant khác?

**Ghi nhớ:** với **Spring AI MCP**, audit phải gắn với **điểm phân quyền và thực thi ở MCP Server**, đồng thời liên kết được ý định từ `ChatClient`. Hãy ghi **chủ thể được xác thực**, **Server/tool/đối tượng đích**, **policy decision** và **outcome/side effect có bằng chứng**. Đừng coi `ALLOW`, HTTP `200`, kết quả model, timeout hay cancellation là kết luận nghiệp vụ. Bảo vệ audit như dữ liệu nhạy cảm, dùng correlation/idempotency và cơ chế ghi bền vững, rồi kiểm thử từng trường hợp ALLOW, DENY, ERROR, PARTIAL và UNKNOWN.
