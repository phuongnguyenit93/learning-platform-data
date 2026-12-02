# Log action: ghi nhật ký hành động trong hệ thống phân quyền

Trong một hệ thống phân quyền, việc trả về HTTP `200`, `403` hay `404` chưa đủ để trả lời những câu hỏi vận hành quan trọng: **ai đã yêu cầu thao tác gì, trên tài nguyên nào, trong tenant nào, dựa vào quyết định cấp quyền nào và thao tác có thực sự thành công không?** *Log action* là cách ghi sự kiện có cấu trúc tại những mốc quan trọng trong vòng đời của một hành động để phục vụ kiểm toán, phát hiện bất thường, điều tra sự cố và đối soát nghiệp vụ.

Bài này thuộc chương **Logging** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung áp dụng kiến thức về **subject – action – resource – context**, phân biệt xác thực và cấp quyền, mô hình RBAC/ABAC, phân quyền theo đối tượng và tenant, thực thi quyền ở server, chính sách, audit và kiểm thử truy cập trái phép.

Ví dụ xuyên suốt: một nhân viên dùng API đổi tên tài liệu. Hệ thống cần xác thực danh tính, kiểm tra tài liệu trong tenant của nhân viên, quyết định người đó có quyền `document:rename`, thực hiện thay đổi và ghi nhận kết quả. Nhật ký hành động giúp tái dựng chuỗi sự kiện; bản thân nó **không thay thế bước kiểm tra quyền**.

## 1. “Action” là gì và khi nào cần ghi log?

Trong phân quyền, *action* diễn tả thao tác mà một chủ thể muốn thực hiện trên tài nguyên, ví dụ:

| Action | Tài nguyên | Ví dụ điều kiện phân quyền | Ý nghĩa với nhật ký |
| --- | --- | --- | --- |
| `document:read` | Tài liệu | Cùng tenant và có quyền xem | Có thể ghi đối với tài liệu nhạy cảm; cần cân nhắc lưu lượng |
| `document:rename` | Tài liệu | Chủ sở hữu hoặc vai trò có quyền sửa | Ghi ai đổi, đối tượng nào và kết quả |
| `document:delete` | Tài liệu | Quyền xóa theo chính sách và trạng thái tài liệu | Ghi rõ thao tác thành công hay bị từ chối |
| `user:assign-role` | Phân công role | Quản trị viên được cấp quyền trong tenant | Là sự kiện bảo mật nhạy cảm, nên có audit bền vững |
| `report:export` | Báo cáo / tập dữ liệu | Đủ quyền xuất, đúng tenant và phạm vi dữ liệu | Ghi yêu cầu xuất, trạng thái hoàn tất và mã công việc |
| `policy:update` | Chính sách | Được phép quản trị chính sách và phê duyệt | Ghi phiên bản trước/sau và dấu vết thay đổi |

Đặt tên action ổn định theo quy ước, chẳng hạn `resource:verb`. Phân biệt `document:read` với `document:export` vì hai thao tác có mức rủi ro khác nhau. Không lấy trực tiếp tên endpoint hoặc nhãn nút trên giao diện làm action khi các endpoint có thể thực hiện nhiều thao tác nghiệp vụ.

Một sự kiện action có thể phản ánh **yêu cầu**, **quyết định quyền** hoặc **kết quả thực thi**. Những điều này có thể xảy ra ở các thời điểm khác nhau. Không được suy ra “đã xóa tài liệu” chỉ từ việc người dùng gửi request xóa.

## 2. Phân biệt request log, authorization log và action log

| Loại log | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| HTTP access/request log | Request nào đến, phản hồi HTTP gì, mất bao lâu? | `POST /api/documents/42/rename → 200` |
| Authentication log | Phiên hoặc thông tin định danh được xác thực thế nào? | `login.succeeded`, `token.rejected` |
| Authorization decision log | Chính sách trả `allow` hay `deny` cho bộ `subject/action/resource/context` nào? | `document:rename` bị từ chối bởi `POLICY_NOT_SATISFIED` |
| Action/audit log | Hành động nghiệp vụ nào được yêu cầu, từ chối hoặc hoàn tất? | `document.rename.completed` cho `doc-42` |
| Application/error log | Hệ thống gặp lỗi ở thành phần nào? | `DATABASE_TIMEOUT` khi lưu thay đổi |

Chúng **liên kết với nhau** qua `requestId`, `traceId`, `operationId` hoặc `correlationId` nhưng không nên bị gộp thành một chuỗi log văn bản khó phân tích.

Ví dụ: API trả `202 Accepted` khi tạo một tác vụ xuất báo cáo. Access log có thể ghi HTTP 202, authorization log ghi `allow`, action log ghi `export.requested`. Chỉ khi worker tạo xong file mới phát sinh `export.completed`. Nếu worker thất bại, ghi `export.failed`; tuyệt đối không ghi hoàn tất ngay khi trả HTTP 202.

## 3. Các trạng thái cần phân biệt

Một vòng đời thường gồm:

```mermaid
flowchart TD
    A[Nhận yêu cầu] --> B[Xác thực subject]
    B -->|Thất bại| C[Authentication event]
    B -->|Thành công| D[Xác định resource trong tenant]
    D -->|Không nằm trong phạm vi nhìn thấy| E[Phản hồi không tìm thấy]
    D -->|Có thể kiểm tra| F{Đánh giá chính sách}
    F -->|Deny| G[authorization.decision: deny]
    G --> H[action.denied]
    F -->|Allow| I[authorization.decision: allow]
    I --> J[Thực thi nghiệp vụ]
    J -->|Thành công và commit| K[action.completed]
    J -->|Thất bại| L[action.failed]
    K --> M[Phản hồi hoặc hoàn tất job]
    H --> N[Phản hồi từ chối]
    L --> O[Phản hồi lỗi hoặc retry]
```

Có thể chuẩn hóa các giá trị trạng thái:

- `requested`: đã nhận hoặc xếp lịch thao tác; chưa bảo đảm có quyền hoặc đã thực thi.
- `denied`: kiểm tra quyền trả từ chối; hành động bị chặn trước khi tạo tác dụng phụ.
- `succeeded`: thao tác đã hoàn tất ở ranh giới nghiệp vụ được định nghĩa, chẳng hạn transaction đã commit.
- `failed`: thực thi không hoàn thành; cần lưu mã lỗi đã phân loại, không lưu chi tiết nhạy cảm.
- `cancelled`: công việc bị hủy theo quy trình, nếu hệ thống hỗ trợ.

Với API đồng bộ, có thể chỉ cần `action.denied` và `action.completed` cho một thao tác quan trọng. Với workflow dài hoặc bất đồng bộ, nên dùng thêm `action.requested`, `action.failed` và `action.cancelled` để phân biệt tiến trình. Không tạo hai bản ghi “completed” chỉ vì request hoặc message được xử lý lại.

**Quyết định `allow` chưa đồng nghĩa thao tác thành công.** Transaction có thể rollback, tài nguyên có thể thay đổi phiên bản, hoặc worker có thể thất bại sau khi qua bước kiểm quyền. Nhật ký phải thể hiện đúng giai đoạn mà sự kiện được ghi.

## 4. Cấu trúc một sự kiện action

Một sự kiện audit có thể dùng JSON với các trường cụ thể sau:

```json
{
  "schemaVersion": 1,
  "eventId": "0b7c9db4-c9bc-4aec-9541-a4d2a744b38b",
  "eventType": "action.completed",
  "occurredAt": "2026-11-28T11:03:25.671Z",
  "requestId": "req-d9fc",
  "operationId": "rename-235",
  "actor": {
    "type": "user",
    "id": "user-42",
    "tenantId": "tenant-A"
  },
  "action": "document:rename",
  "resource": {
    "type": "document",
    "id": "doc-42",
    "tenantId": "tenant-A"
  },
  "authorization": {
    "decision": "allow",
    "policyVersion": "policy-v12"
  },
  "outcome": "succeeded",
  "source": "document-service"
}
```

Ý nghĩa và quy tắc thiết kế:

| Trường | Mục đích | Lưu ý |
| --- | --- | --- |
| `schemaVersion`, `eventType` | Cho phép thay đổi và phân loại schema có kiểm soát | Không thay tên trường tùy tiện giữa các service |
| `eventId` | Định danh duy nhất một sự kiện | Hữu ích để deduplicate khi chuyển log ít nhất một lần |
| `occurredAt` | Thời gian xảy ra sự kiện | Dùng UTC, kèm timestamp lúc hệ thống log nhận sự kiện nếu cần |
| `requestId`, `operationId` | Liên hệ request, worker và thao tác nghiệp vụ | Sinh/kiểm soát phía server; không tin tưởng mù quáng header từ client |
| `actor` | Chủ thể thật sự yêu cầu hoặc thực thi | Ghi rõ service account, user, delegation hoặc impersonation khi có |
| `action` | Phép toán nghiệp vụ có tên ổn định | Dùng mã trong danh mục action thống nhất |
| `resource` | Loại, ID, tenant của đối tượng bị tác động | Chỉ ghi định danh cần thiết cho điều tra; bảo vệ quyền truy cập log |
| `authorization` | Kết quả và phiên bản chính sách liên quan | Có thể bổ sung `reasonCode` dạng mã nội bộ cho deny |
| `outcome` | Thành công, thất bại, bị từ chối... | Phải phản ánh kết quả thật, đặc biệt sau commit |
| `source` | Service phát sinh sự kiện | Hữu ích trong hệ thống nhiều service |

Trong thực tế có thể thêm `traceId`, `jobId`, `idempotencyKey`, `resourceVersion`, `errorCode` và `policyId` nếu cần; tránh thêm dữ liệu không có mục đích kiểm toán rõ ràng. Các trường do client cung cấp phải được kiểm tra định dạng, độ dài và ký tự đặc biệt trước khi ghi.

**Dữ liệu không nên ghi nguyên văn:** access token, refresh token, cookie, password, API key, nội dung tài liệu, payload xuất dữ liệu, thông tin thanh toán, dữ liệu cá nhân không cần thiết, biểu thức chính sách chứa bí mật và stack trace trong kho audit công khai rộng. Chỉ ghi `role` hoặc các thuộc tính ABAC khi thực sự cần, được kiểm soát quyền truy cập và phù hợp chính sách lưu giữ.

## 5. Thiết kế log theo các nguyên tắc của authorization

### 5.1. Kiểm quyền ở server trước khi tạo tác dụng phụ

Client có thể gửi `action=document:delete` hoặc tự khai `role=admin`. Log không nên coi đây là sự thật đã xác minh. Server phải lấy actor từ phiên/token đã xác thực, lấy dữ liệu tài nguyên từ nguồn tin cậy, áp dụng policy và tạo sự kiện từ kết quả thực tế.

Ví dụ người dùng `user-42` có role `viewer`. Policy yêu cầu role `editor` hoặc điều kiện sở hữu tài liệu mới được đổi tên. Khi `decide(...)` trả `deny`, service ghi `action.denied` với mã lý do nội bộ rồi trả `403`. Không sửa dữ liệu sau khi từ chối.

### 5.2. Ranh giới tenant

Mỗi nguồn dữ liệu và bản ghi audit phải được gắn tenant đúng theo đối tượng và chủ thể đã xác thực. Lúc đọc tài nguyên, truy vấn nên ràng buộc `id` cùng `tenantId`. Nếu `doc-900` thuộc tenant B nhưng người dùng thuộc tenant A, có thể trả `404` để tránh tiết lộ tài nguyên. Nhật ký bảo mật nội bộ có thể ghi nhận hành vi truy cập vào ID được yêu cầu ở mức cần thiết, nhưng API không được trả dữ liệu của tenant B.

Nếu một hệ thống có quản trị liên tenant, cần lưu **cả tenant của actor và tenant của tài nguyên** khi khác nhau, cùng thông tin ủy quyền liên tenant đã được xác thực. Không lấy tenant từ request body làm bằng chứng cấp quyền.

### 5.3. Đối tượng và ngữ cảnh động

Với ABAC, quyết định có thể dựa trên owner, classification, thời gian, vị trí mạng, trạng thái tài liệu hoặc phạm vi được ủy quyền. Log nên gắn phiên bản chính sách và mã lý do phù hợp. Khi các thuộc tính này thay đổi giữa bước kiểm quyền và thao tác ghi, service phải kiểm tra lại trên bản dữ liệu nhất quán hoặc dùng khóa/kiểm tra phiên bản để ngăn lỗi *time-of-check/time-of-use* (TOCTOU).

### 5.4. Khi phụ thuộc hoặc cơ chế audit bị lỗi

Nếu không lấy được kết quả chính sách vì timeout, không được mặc định `allow`. Trường hợp này có thể ghi sự kiện lỗi của cơ chế authorization riêng, nhưng không tạo `action.completed`.

Mức bảo đảm ghi log phụ thuộc loại sự kiện. Log chẩn đoán có thể được đưa vào hàng đợi và được phép mất một phần theo chính sách vận hành; với sự kiện đặc biệt nhạy cảm như cấp role quản trị, thay đổi policy hoặc xuất dữ liệu, hệ thống thường cần lưu audit bền vững theo yêu cầu nghiệp vụ. Nếu chính sách bắt buộc phải có audit mà không ghi được, phải dừng thao tác hoặc dùng cơ chế giao dịch bảo đảm có dấu vết, thay vì âm thầm bỏ qua.

## 6. Ví dụ TypeScript: ghi nhận hành động đổi tên tài liệu

Ví dụ dưới minh họa cách tách **authorization decision**, **action denied** và **action completed**. Các cổng dữ liệu là interface để tích hợp vào repository, policy engine và hệ thống audit thực tế; hàm `renameWithAuditOutbox` phải được hiện thực bằng một transaction ghi đồng thời dữ liệu nghiệp vụ và bản ghi outbox.

```ts
import { randomUUID } from "node:crypto";

type Subject = {
  id: string;
  tenantId: string;
  roles: string[];
};

type RequestContext = {
  // Các giá trị này do server xác lập sau xác thực.
  subject: Subject;
  requestId: string;
  operationId: string;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  version: number;
};

type Decision = {
  allow: boolean;
  reasonCode: string;
  policyVersion: string;
};

type ActionOutcome = "denied" | "succeeded";

type ActionEvent = {
  schemaVersion: 1;
  eventId: string;
  occurredAt: string;
  requestId: string;
  operationId: string;
  actorId: string;
  actorTenantId: string;
  resourceType: "document";
  resourceId: string;
  resourceTenantId: string;
  action: "document:rename";
  eventType: "action.denied" | "action.completed";
  outcome: ActionOutcome;
  decision: "allow" | "deny";
  policyVersion: string;
  reasonCode?: string;
};

type Ports = {
  // Thực thi điều kiện WHERE id = ? AND tenant_id = ? trong DB.
  findWithinTenant(id: string, tenantId: string): Promise<Document | null>;

  decide(input: {
    subject: Subject;
    action: "document:rename";
    resource: Document;
    context: { requestId: string };
  }): Promise<Decision>;

  // Lưu bền vững sự kiện từ chối; lỗi ghi audit làm thao tác dừng.
  recordDenied(event: ActionEvent): Promise<void>;

  // Bên trong cùng một DB transaction:
  // 1) kiểm tra tenant, phiên bản và thuộc tính quyền còn hiệu lực;
  // 2) đổi tên;
  // 3) insert outbox event;
  // 4) commit cả ba hoặc rollback cả ba.
  renameWithAuditOutbox(args: {
    documentId: string;
    tenantId: string;
    expectedVersion: number;
    newTitle: string;
    event: ActionEvent;
  }): Promise<void>;
};

class NotFoundError extends Error {}
class ForbiddenError extends Error {}

function makeEvent(
  ctx: RequestContext,
  document: Document,
  decision: Decision,
  eventType: ActionEvent["eventType"]
): ActionEvent {
  const denied = eventType === "action.denied";
  return {
    schemaVersion: 1,
    eventId: randomUUID(),
    occurredAt: new Date().toISOString(),
    requestId: ctx.requestId,
    operationId: ctx.operationId,
    actorId: ctx.subject.id,
    actorTenantId: ctx.subject.tenantId,
    resourceType: "document",
    resourceId: document.id,
    resourceTenantId: document.tenantId,
    action: "document:rename",
    eventType,
    outcome: denied ? "denied" : "succeeded",
    decision: denied ? "deny" : "allow",
    policyVersion: decision.policyVersion,
    ...(denied ? { reasonCode: decision.reasonCode } : {})
  };
}

export async function renameDocument(
  ctx: RequestContext,
  documentId: string,
  newTitle: string,
  ports: Ports
): Promise<void> {
  const document = await ports.findWithinTenant(
    documentId,
    ctx.subject.tenantId
  );

  // Cùng phản hồi cho ID không tồn tại hoặc ngoài tenant đang truy cập.
  if (!document) throw new NotFoundError();

  const decision = await ports.decide({
    subject: ctx.subject,
    action: "document:rename",
    resource: document,
    context: { requestId: ctx.requestId }
  });

  if (!decision.allow) {
    await ports.recordDenied(
      makeEvent(ctx, document, decision, "action.denied")
    );
    throw new ForbiddenError();
  }

  // Sự kiện completed được commit cùng thay đổi dữ liệu.
  // Worker phát outbox sau commit, dùng eventId để chống ghi trùng.
  await ports.renameWithAuditOutbox({
    documentId: document.id,
    tenantId: ctx.subject.tenantId,
    expectedVersion: document.version,
    newTitle,
    event: makeEvent(ctx, document, decision, "action.completed")
  });
}
```

Đoạn mã chủ ý **không** viết trực tiếp `console.log("rename success")` sau lời gọi cập nhật DB: nếu process chết giữa lúc commit và gửi log, sự kiện có thể bị mất. Phương pháp **transactional outbox** đặt sự kiện thành công vào bảng outbox cùng transaction với thao tác đổi tên. Một publisher đọc các bản ghi đã commit và gửi tới hệ thống audit; consumer phải xử lý trùng theo `eventId` vì publisher có thể gửi lại.

Có hai điểm hiện thực bắt buộc:

1. `renameWithAuditOutbox` phải kiểm tra lại các ràng buộc quan trọng ở thời điểm ghi, nhất là tenant, phiên bản đối tượng và các thuộc tính ABAC có thể thay đổi. Nếu điều kiện không còn đúng, transaction phải rollback; không được commit sự kiện `action.completed`.
2. `recordDenied` ghi một sự kiện riêng vì nhánh bị từ chối không có transaction đổi tên. Với hệ thống bắt buộc audit, khi ghi audit thất bại phải dừng thao tác; API có thể trả lỗi vận hành đã chuẩn hóa. Với thao tác rollback hoặc lỗi nghiệp vụ sau khi được cấp quyền, cần cơ chế `action.failed` riêng dựa trên kết quả xác định, tránh ghi “failed” chỉ vì client timeout khi transaction có thể đã commit.

Ví dụ được rút gọn để nhấn mạnh luồng ghi log. Khi vận hành thực tế cần validate tiêu đề, xử lý lỗi version conflict, đặt giới hạn kích thước dữ liệu, cấu hình retention, mã lỗi công khai, kiểm soát quyền đọc audit và xử lý retry.

## 7. Ví dụ log từ chối quyền và log thành công

Giả sử `user-42` có role `viewer`, cùng tenant A với `doc-42` nhưng không được đổi tên. Điểm thực thi quyền ghi:

```json
{
  "schemaVersion": 1,
  "eventType": "action.denied",
  "eventId": "2ad7bb64-c742-479d-a83c-50aba8f0db18",
  "requestId": "req-101",
  "actorId": "user-42",
  "actorTenantId": "tenant-A",
  "action": "document:rename",
  "resourceType": "document",
  "resourceId": "doc-42",
  "decision": "deny",
  "reasonCode": "POLICY_NOT_SATISFIED",
  "policyVersion": "policy-v12",
  "outcome": "denied"
}
```

Client chỉ cần nhận `403 Forbidden` với mã công khai như `ACCESS_DENIED`. `reasonCode` và phiên bản policy phục vụ điều tra nội bộ; không nên đưa chúng vào response nếu làm lộ chính sách.

Nếu `user-88` là editor và thao tác được commit thành công, sự kiện có `eventType=action.completed`, `decision=allow`, `outcome=succeeded`. Khi ghi log cần có ID của đối tượng và mốc thời gian commit; nếu yêu cầu lưu thay đổi trước/sau, chỉ ghi các field đã được cho phép và đã che dữ liệu nhạy cảm, hoặc lưu một tham chiếu đến bản ghi lịch sử được bảo vệ.

## 8. Log action trong hệ thống nhiều service và job bất đồng bộ

Một lời gọi có thể đi qua API gateway, document service, policy engine, database và worker:

```mermaid
sequenceDiagram
    participant Client
    participant API
    participant Policy as Policy Engine
    participant DB as Database + Outbox
    participant Worker as Outbox Publisher
    participant Audit as Audit Store
    Client->>API: renameDocument(doc-42)
    API->>Policy: decide(subject, action, resource, context)
    Policy-->>API: allow + policyVersion
    API->>DB: transaction: update + action.completed outbox
    DB-->>API: commit
    API-->>Client: success
    Worker->>DB: read committed outbox
    DB-->>Worker: eventId + audit payload
    Worker->>Audit: deliver event (retry as needed)
    Audit-->>Worker: acknowledged
```

Nếu nhiều service xử lý cùng một thao tác, nên có một **`operationId` chung** để ghép sự kiện, nhưng mỗi service chỉ xác nhận phần việc do chính mình thực thi. Một service không thể tự khẳng định toàn bộ workflow đã thành công nếu các bước sau còn đang chạy. Khi tái xử lý message, dùng `eventId` ổn định và idempotency key để tránh ghi trùng audit hoặc tạo tác dụng phụ lặp lại.

Đồng hồ giữa các hệ thống có thể lệch; cần lưu `occurredAt` và thời điểm kho log tiếp nhận nếu cần sắp xếp, không mặc định log đến trước thì sự kiện xảy ra trước. Với tác vụ dài, nên có `requested`, `completed`, `failed` và `cancelled` theo vòng đời thực tế.

Ở mỗi service sở hữu dữ liệu, kiểm tra lại quyền đối với tài nguyên cần bảo vệ, kể cả khi gateway đã xác thực. Các trường actor và tenant truyền giữa service phải nằm trong cơ chế danh tính/ủy quyền đáng tin cậy, tránh nhận một header có thể bị giả mạo từ internet.

## 9. Bảo vệ nhật ký hành động

Log có giá trị điều tra cao nhưng cũng chứa dấu vết hoạt động người dùng và tài nguyên nhạy cảm. Thiết kế hệ thống bảo vệ log theo những nguyên tắc sau:

- **Tối thiểu dữ liệu:** chỉ giữ các field cần cho kiểm toán; không đưa nguyên nội dung tài liệu, dữ liệu biểu mẫu, token, cookie, password hoặc payload xuất dữ liệu vào event.
- **Phân quyền truy cập log:** người dùng tenant A không được xem audit của tenant B; quyền đọc, xuất và xóa audit cần được kiểm tra riêng ở server. Kiểm toán cả hoạt động truy cập/xuất nhật ký quan trọng.
- **Toàn vẹn và chống sửa:** giới hạn người có thể sửa/xóa audit; dùng lưu trữ append-only, quyền ghi tách khỏi quyền quản trị ứng dụng và cơ chế phát hiện thay đổi khi mức rủi ro yêu cầu.
- **Bảo mật truyền/lưu:** mã hóa đường truyền, lưu trữ phù hợp, quản lý khóa và retention theo chính sách dữ liệu và nghĩa vụ pháp lý áp dụng.
- **Chống log injection:** kiểm soát độ dài, ký tự điều khiển và định dạng của các giá trị nhập từ client. Dùng structured logging để tránh attacker chèn dòng giả như `[ADMIN] action.completed`.
- **Kiểm soát lỗi và backpressure:** giới hạn hàng đợi, có retry, dead-letter và cảnh báo khi publisher audit chậm hoặc không gửi được; với sự kiện bắt buộc không được âm thầm mất dữ liệu.
- **Giới hạn chi phí:** không nhất thiết lưu audit bền vững cho mọi lần đọc dữ liệu công khai; ưu tiên các hành động có tác động, thay đổi quyền, truy cập dữ liệu nhạy cảm và yêu cầu tuân thủ cụ thể.

Metric có thể đo số lượng `action.denied` theo loại action và service, tỷ lệ thất bại, độ trễ xuất outbox, độ trễ ghi audit. Tránh đặt `userId`, `requestId` hoặc `resourceId` làm nhãn metric có số lượng giá trị rất lớn; giữ chúng trong event log có kiểm soát truy cập.

## 10. Các trường hợp dễ ghi sai

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Ghi “completed” ngay sau `allow` | Log báo thành công dù transaction rollback | Chỉ phát sự kiện hoàn tất sau commit thực, tốt nhất qua outbox |
| Chỉ log ở HTTP middleware | Không biết kết quả nghiệp vụ, bỏ sót worker/message consumer | Ghi tại điểm quyết định quyền và điểm thực thi nghiệp vụ |
| Dùng tenantId do client gửi | Có thể gán sai tenant, làm sai lệch audit | Lấy tenant đã xác thực và tenant từ tài nguyên thật |
| Ghi raw request body hoặc token | Lộ dữ liệu nhạy cảm qua hệ thống log | Schema allowlist và lọc dữ liệu |
| Dùng log thay bước kiểm quyền | Vẫn có thể sửa/xuất dữ liệu trái phép | Policy enforcement phải diễn ra trước tác dụng phụ |
| Bỏ qua lỗi policy engine và tiếp tục | Cấp quyền khi chưa có quyết định hợp lệ | Fail closed; không sinh event thành công |
| Ghi một event mới mỗi lần retry | Audit đếm thừa, khó đối soát | Dùng eventId/idempotency key và consumer idempotent |
| Chỉ lưu thông báo `Permission denied` | Không đối chiếu được actor, tài nguyên, policy | Lưu schema có cấu trúc và correlation ID |
| Đưa lý do chính sách nội bộ ra client | Có thể lộ cấu trúc quyền hoặc thông tin tài nguyên | Trả mã công khai chung, giữ chi tiết trong audit nội bộ |
| Cho phép xóa/sửa audit như dữ liệu thường | Khó điều tra hành vi quản trị và truy cập | Bảo vệ quyền ghi/xóa và kiểm soát tính toàn vẹn |

## 11. Kiểm thử luồng log action

Kiểm thử phải xác minh **hành động có hoặc không có tác dụng phụ** bên cạnh việc event có đúng nội dung:

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Chủ thể chưa xác thực | Request bị chặn; không phát `action.completed`; có sự kiện xác thực thất bại phù hợp |
| Role không đủ quyền | Phát `action.denied` cùng `decision=deny`; dữ liệu giữ nguyên |
| ABAC từ chối do owner/classification | Event có action, resource, policyVersion và reasonCode nội bộ phù hợp; không sửa dữ liệu |
| Truy cập tài nguyên khác tenant | Trả lỗi không tiết lộ sự tồn tại (thường `404`); không phát sự kiện thành công |
| Cùng tenant và đủ quyền | Dữ liệu commit và có đúng một sự kiện hoàn tất về mặt logic |
| Database rollback | Không phát `action.completed` từ transaction thất bại |
| Thay đổi thuộc tính giữa kiểm quyền và commit | Kiểm tra lại hoặc phát hiện version conflict; không ghi thành công sai |
| Policy engine timeout | Không cấp quyền mặc định; không thực thi hành động; ghi lỗi bảo mật/vận hành phù hợp |
| Outbox publisher gửi lại event | Kho audit deduplicate theo `eventId`; không ghi hai thành công |
| Job xuất dữ liệu trả HTTP 202 rồi thất bại | Có `requested` và `failed`; không có `completed` giả |
| Client gửi token, newline hoặc payload độc hại | Log không chứa secret, không tạo dòng giả, không phá schema |
| Actor khác tenant thử đọc audit | Bị từ chối theo quyền riêng của audit API |
| Kho audit bắt buộc không sẵn sàng | Thao tác nhạy cảm bị dừng hoặc được giữ trong cơ chế durable phù hợp với chính sách |

Kiểm thử nên dùng cùng `operationId` để kiểm tra tương quan giữa quyết định `allow/deny`, transaction và action event. Với outbox, xác minh trực tiếp bản ghi sự kiện được commit cùng thay đổi, rồi kiểm thử riêng cơ chế publish/retry/deduplicate. Không chỉ kiểm tra rằng hàm `logger.info` đã được gọi.

## 12. Bài tập thực hành

Giả sử API `POST /api/roles/assign` cho phép quản trị viên gán role cho một thành viên trong tenant. Hãy thiết kế event khi thao tác được cho phép và commit thành công, khi người thực hiện không có quyền, và khi dữ liệu thay đổi thất bại.

Với mỗi event, cần xác định: `actorId`; tenant của người thực hiện và đối tượng; `action=user:assign-role`; đối tượng đích; `eventType`; `outcome`; `policyVersion`; `operationId`; và thời điểm có thể khẳng định kết quả. Tránh ghi nguyên access token hoặc toàn bộ hồ sơ thành viên. Sau đó kiểm thử rằng nhánh bị từ chối không thể thay đổi role và nhánh commit thất bại không phát `action.completed`.

Một đáp án đúng phải thể hiện rằng **log về yêu cầu, quyết định quyền và kết quả thực hiện là các sự kiện khác nhau**. Khi phối hợp kiểm quyền tại server, phân định tenant, ghi audit có cấu trúc và kiểm soát độ bền sự kiện, action log trở thành bằng chứng đáng tin để kiểm toán và phát hiện lỗ hổng truy cập.
