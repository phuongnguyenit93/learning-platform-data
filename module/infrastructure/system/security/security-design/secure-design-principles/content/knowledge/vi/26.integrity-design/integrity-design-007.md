# Validate state transition

**Validate state transition** (kiểm tra tính hợp lệ của việc chuyển trạng thái) là bảo đảm một đối tượng nghiệp vụ chỉ được chuyển từ **trạng thái hiện tại** sang **trạng thái đích** khi hành động đó nằm trong luồng được định nghĩa, người hoặc service thực hiện có quyền, các điều kiện nghiệp vụ đều thỏa mãn và thay đổi được lưu **nguyên tử**. Đây là một phần quan trọng của **Integrity design** vì nhiều lỗi bảo mật xuất phát từ việc thay đổi trạng thái đúng cú pháp nhưng sai thứ tự hoặc sai thẩm quyền.

Ví dụ: một yêu cầu chi phí đang ở trạng thái `DRAFT` không được chuyển thẳng sang `PAID` chỉ vì client gửi JSON `{"status":"PAID"}`. Tương tự, một yêu cầu đã bị từ chối không thể được phê duyệt lại qua endpoint cũ nếu chính sách không cho phép, và người tạo yêu cầu không thể tự phê duyệt khi quy trình yêu cầu phân tách nhiệm vụ.

Trong module **Secure Design Principles**, việc xác thực chuyển trạng thái giúp vận dụng **đặc quyền tối thiểu, mặc định từ chối, phòng vệ chiều sâu, giảm bề mặt tấn công, phân định ranh giới tin cậy và xử lý lỗi theo hướng an toàn**. Thiết kế đúng phải áp dụng ở service sở hữu dữ liệu và được bảo vệ bằng cơ chế toàn vẹn của tầng lưu trữ, ngay cả khi đã có kiểm tra đầu vào ở Gateway.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô hình hóa một quy trình bằng **trạng thái**, **sự kiện/lệnh**, **quan hệ chuyển trạng thái**, **điều kiện bảo vệ** (*guard*) và **bất biến** (*invariant*).
2. Phân biệt kiểm tra cấu trúc request với kiểm tra **quyền thực hiện chuyển trạng thái** và **tính hợp lệ của trạng thái thực**.
3. Thiết kế API tránh việc client tự ghi trường `status`, không cho phép bỏ qua bước phê duyệt hoặc tự nâng đặc quyền.
4. Xử lý tranh chấp đồng thời và lỗi *time-of-check to time-of-use* (TOCTOU) bằng transaction, version và cập nhật có điều kiện.
5. Bảo vệ chuyển trạng thái do job, webhook và service nội bộ kích hoạt, bao gồm idempotency, xác thực nguồn sự kiện, audit và phục hồi sau lỗi.

## 1. Vì sao validate dữ liệu đầu vào là chưa đủ?

Giả sử API nhận request:

```http
PATCH /expense-requests/REQ-204 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "status": "APPROVED"
}
```

Một bộ kiểm tra schema có thể xác nhận `status` thuộc enum `DRAFT | SUBMITTED | APPROVED | REJECTED | PAID | CANCELLED`. Nhưng enum hợp lệ **không chứng minh** chuyển sang `APPROVED` là hợp lệ.

Server còn phải biết:

- Đối tượng hiện đang ở trạng thái nào? Có thật là `SUBMITTED` không?
- Ai thực hiện? Có quyền `expense.approve` trong tenant và phạm vi giá trị tương ứng không?
- Người phê duyệt có phải chính người tạo yêu cầu không? Quy trình có cấm tự phê duyệt không?
- Yêu cầu có đang bị khóa, hết hiệu lực, thiếu chứng từ hoặc vượt hạn mức không?
- Nếu hai người phê duyệt/từ chối cùng lúc, điều gì ngăn cả hai thao tác cùng thành công?
- Nếu cập nhật DB thành công nhưng gửi sự kiện thất bại, hệ thống giữ được nhất quán như thế nào?

**Kiểm tra trạng thái chuyển đổi** là một phép kiểm tra nghiệp vụ và bảo mật trên **bối cảnh tin cậy tại thời điểm thực thi**, không phải chỉ là xác nhận giá trị `status` nằm trong danh sách hợp lệ.

## 2. Mô hình hóa luồng trạng thái

Xét quy trình yêu cầu thanh toán chi phí:

| Trạng thái | Ý nghĩa | Thao tác thường cho phép |
|---|---|---|
| `DRAFT` | Người tạo đang soạn | Sửa nội dung, gửi duyệt, hủy |
| `SUBMITTED` | Đã gửi, chờ người đủ thẩm quyền duyệt | Phê duyệt, từ chối hoặc hủy theo điều kiện |
| `APPROVED` | Đã duyệt, chờ thực hiện chi tiền | Thực hiện thanh toán bởi service/người có thẩm quyền |
| `REJECTED` | Bị từ chối | Kết thúc; nếu muốn gửi lại, tạo yêu cầu mới hoặc luồng mở lại được quy định riêng |
| `PAID` | Đã thực hiện thanh toán và ghi nhận chứng cứ | Kết thúc; hoàn tiền là nghiệp vụ/luồng riêng |
| `CANCELLED` | Yêu cầu bị hủy | Kết thúc |

Sơ đồ trạng thái tham khảo:

```mermaid
stateDiagram-v2
    [*] --> DRAFT: tạo yêu cầu
    DRAFT --> SUBMITTED: submit
    DRAFT --> CANCELLED: cancel
    SUBMITTED --> APPROVED: approve
    SUBMITTED --> REJECTED: reject
    SUBMITTED --> CANCELLED: cancel nếu policy cho phép
    APPROVED --> PAID: confirm payment
    PAID --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
```

Sơ đồ chỉ mô tả **đường có thể đi**, chưa đủ để cấp quyền: một cạnh `SUBMITTED → APPROVED` vẫn cần kiểm tra người phê duyệt, tenant, chứng từ, hạn mức và tính toàn vẹn của transaction.

### 2.1. Định nghĩa rõ chuyển trạng thái

Một quy tắc chuyển trạng thái có thể biểu diễn là:

```text
Transition = (
  currentState,
  command,
  nextState,
  authorizedActor,
  guards,
  sideEffects
)
```

Ví dụ:

| Từ | Lệnh | Sang | Ai được thực hiện? | Điều kiện bắt buộc |
|---|---|---|---|---|
| `DRAFT` | `submit` | `SUBMITTED` | Người tạo được xác thực | Đủ trường, đúng tenant, chứng từ hợp lệ |
| `DRAFT` | `cancel` | `CANCELLED` | Người tạo hoặc vai trò được ủy quyền | Chưa ràng buộc nghĩa vụ không thể hủy |
| `SUBMITTED` | `approve` | `APPROVED` | Người phê duyệt được phân quyền | Khác người tạo; đủ cấp duyệt; yêu cầu còn hiệu lực |
| `SUBMITTED` | `reject` | `REJECTED` | Người phê duyệt được phân quyền | Lý do từ chối hợp lệ nếu policy yêu cầu |
| `SUBMITTED` | `cancel` | `CANCELLED` | Người tạo/người quản trị có quyền | Chưa được duyệt và không có tác vụ xung đột |
| `APPROVED` | `confirmPayment` | `PAID` | Service thanh toán tin cậy | Có xác nhận giao dịch hợp lệ, đúng số tiền và reference |

Mọi cặp không được liệt kê đều phải **bị từ chối theo mặc định**. Nếu có luồng sửa sai hoặc khôi phục, cần định nghĩa **một chuyển trạng thái mới có điều kiện và audit riêng**, không âm thầm bỏ qua quy tắc để sửa trực tiếp DB.

### 2.2. Transition, guard và invariant khác nhau thế nào?

- **Transition rule:** định nghĩa lệnh nào dẫn từ trạng thái nào sang trạng thái nào. Ví dụ `approve` chỉ đi từ `SUBMITTED` sang `APPROVED`.
- **Guard:** điều kiện phải đúng tại thời điểm thực thi. Ví dụ `principal.id !== request.creatorId` và `amount <= approverLimit`.
- **Invariant:** quy tắc luôn phải đúng ở mọi trạng thái hợp lệ. Ví dụ `PAID` bắt buộc có `paymentReference` gắn với khoản tiền đã xác nhận; tenant của request không thể thay đổi qua việc đổi trạng thái.
- **Side effect:** hành động phát sinh do chuyển trạng thái, ví dụ ghi audit, ghi ledger hoặc phát sự kiện `ExpenseApproved`. Các side effect phải được thiết kế để không phá invariant khi xảy ra lỗi.

Một quy trình có thể có guard đúng tại thời điểm kiểm tra nhưng invariant vẫn bị vi phạm do cập nhật không nguyên tử, event xử lý trùng hoặc caller sửa một trường khác trước khi lưu. Vì vậy, cần kiểm tra cả hai lớp.

## 3. Đặt ranh giới tin cậy tại service sở hữu trạng thái

Các nguồn dữ liệu thường có mức tin cậy khác nhau:

| Thông tin | Có thể tin trực tiếp? | Cách xử lý |
|---|---|---|
| `request.body.status` | **Không** | Không cho client quyết định trạng thái đích tùy ý; ánh xạ từ lệnh nghiệp vụ phía server |
| `X-User-Role: approver` | **Không** | Role/quyền từ principal đã xác thực hoặc authority tin cậy |
| `request.body.tenantId` | **Không** | Tenant lấy từ principal và xác minh với bản ghi thật |
| Bản ghi DB tại đầu transaction | Có cơ sở tin cậy nếu nguồn DB bảo vệ và transaction phù hợp | Đọc trạng thái, version, owner, tenant và cờ khóa từ nguồn có thẩm quyền |
| Quyết định PDP đã xác thực | Có điều kiện | Phải áp dụng cho đúng actor, action, resource, context và policy version |
| Message/webhook “payment succeeded” | Chưa đủ | Xác thực nguồn, nội dung, correlation, trạng thái và chống replay |
| Cache/read replica | Có thể lỗi thời | Không dùng làm căn cứ cuối cho chuyển trạng thái nhạy cảm nếu chưa có kiểm soát tính mới |

**Service sở hữu trạng thái là điểm thực thi cuối.** Gateway có thể xác thực token và kiểm tra sơ bộ, nhưng chỉ service nắm nghiệp vụ và trạng thái thực mới quyết định được việc chuyển có hợp lệ. Một tác vụ chạy nền, internal API hoặc console quản trị cũng phải đi qua cơ chế thực thi tương đương.

### 3.1. Thiết kế API theo lệnh nghiệp vụ

Thay vì API tổng quát:

```http
PATCH /expense-requests/REQ-204
{"status":"PAID"}
```

Ưu tiên API biểu đạt hành động cụ thể:

```http
POST /expense-requests/REQ-204/submit
POST /expense-requests/REQ-204/approve
POST /expense-requests/REQ-204/reject
POST /expense-requests/REQ-204/cancel
```

Các đường này giúp xác định rõ permission, validation, audit và side effect theo từng hành động. Đây là một mẫu thiết kế, không phải yêu cầu phải dùng HTTP `POST` cho mọi hệ thống. Quan trọng là **không mass-assign trường trạng thái hoặc các trường kiểm soát** như `approvedBy`, `approvedAt`, `paymentReference` từ payload tùy ý.

Đối với các thao tác cập nhật thông tin khi ở `DRAFT`, phía server nên dùng allowlist trường được sửa. Không cho phép sửa số tiền hoặc người thụ hưởng sau khi duyệt nếu chính sách quy định phải quay lại một quy trình duyệt mới.

## 4. Thứ tự đánh giá một yêu cầu chuyển trạng thái

Một trình tự phổ biến:

1. **Xác thực caller:** người dùng hoặc workload; chỉ tạo principal từ token/phiên/service identity được xác minh.
2. **Chuẩn hóa lệnh:** kiểm tra schema, giá trị đầu vào, idempotency key và định danh tài nguyên; action được xác định ở server.
3. **Đọc bản ghi có thẩm quyền:** lấy trạng thái, owner, tenant, version và các thuộc tính cần thiết; bảo đảm đọc phù hợp với transaction.
4. **Phân quyền với đối tượng thật:** kiểm tra quyền theo actor, lệnh, tài nguyên cụ thể và tenant; kiểm soát phân tách nhiệm vụ.
5. **Kiểm tra transition và guard:** trạng thái hiện tại có chấp nhận lệnh này không, các điều kiện nghiệp vụ đã thỏa chưa?
6. **Cập nhật nguyên tử:** chỉ cập nhật nếu state/version/tenant/guard còn đúng; không để request khác chen vào làm sai điều kiện.
7. **Ghi dấu vết và side effect:** lưu lịch sử chuyển trạng thái và thông điệp outbox trong cùng transaction khi phù hợp; phát sự kiện sau commit một cách có thể retry.
8. **Trả kết quả có ý nghĩa:** phân biệt không có quyền, trạng thái đã đổi, lệnh trùng và lỗi hạ tầng.

**Thứ tự 4 và 5 có thể thay đổi** tùy yêu cầu tránh tiết lộ trạng thái tài nguyên. Ví dụ, một caller không có quyền không nên biết request hiện đang `SUBMITTED` hay `APPROVED` qua thông báo lỗi. Cần duy trì quyết định nhất quán và không tiết lộ thông tin vượt quyền.

### 4.1. Mã giả bảng transition và guard

Ví dụ TypeScript rút gọn để cho thấy quyết định được tạo từ **trạng thái thật**:

```typescript
type State =
  | "DRAFT"
  | "SUBMITTED"
  | "APPROVED"
  | "REJECTED"
  | "PAID"
  | "CANCELLED";

type Command = "submit" | "approve" | "reject" | "cancel" | "confirmPayment";

const allowed: Partial<Record<State, Partial<Record<Command, State>>>> = {
  DRAFT: { submit: "SUBMITTED", cancel: "CANCELLED" },
  SUBMITTED: {
    approve: "APPROVED",
    reject: "REJECTED",
    cancel: "CANCELLED"
  },
  APPROVED: { confirmPayment: "PAID" }
};

function nextState(current: State, command: Command): State {
  const next = allowed[current]?.[command];
  if (!next) throw new InvalidStateTransition(current, command);
  return next;
}
```

Đây là **một phần** của kiểm tra; bảng chuyển trạng thái không tự kiểm tra role, tenant, hạn mức, nghiệp vụ hoặc khả năng cạnh tranh đồng thời. Không coi câu trả lời `nextState` là quyền cập nhật DB.

## 5. Kiểm tra quyền và điều kiện bảo vệ

Để duyệt yêu cầu `REQ-204`, server có thể yêu cầu:

```text
MUST:
  subject.authenticated == true
  subject.tenantId == request.tenantId
  AND subject.hasPermission("expense.approve")
  AND subject.id != request.creatorId
  AND request.state == "SUBMITTED"
  AND request.amount <= approverLimit(subject, request)
  AND request.hasValidEvidence
  AND request.notExpired
  AND request.notFrozen

NEXT_STATE = "APPROVED"
```

Mã trên là biểu thức chính sách minh họa. Thực tế, hệ thống có thể thêm **chính sách bốn mắt** (*four-eyes principle*), yêu cầu hai người duyệt độc lập khi vượt ngưỡng, giới hạn tổng ngân sách và quyền theo đơn vị/tenant. Nếu phải có hai cấp phê duyệt, không nên dùng một trạng thái `APPROVED` mơ hồ: mô hình cần đại diện riêng cho trạng thái `PENDING_SECOND_APPROVAL` hoặc metadata phê duyệt đủ để bảo đảm invariant.

Những ràng buộc hay bị bỏ sót:

- **Owner và tenant:** không cho phép truy cập bằng cách đoán ID tài nguyên; kiểm tra quyền ở từng bản ghi, không tin `tenantId` do client gửi.
- **Role khác permission:** có vai trò `manager` không tự động có quyền phê duyệt mọi số tiền/mọi phòng ban.
- **Separation of duties:** người tạo, người duyệt và người thực hiện chi tiền có thể phải khác nhau.
- **Vòng đời credential:** tài khoản bị vô hiệu hoặc workload bị thu hồi quyền không thể hoàn tất bước còn dang dở.
- **Dữ liệu gốc không bị thay đổi lén:** nếu số tiền, ngân hàng thụ hưởng hoặc chứng từ thay đổi sau khi gửi, cần hủy/chuyển lại phê duyệt theo policy.
- **Hiệu lực thời gian:** lệnh quá hạn hoặc xác nhận thanh toán từ kỳ trước không được áp dụng tùy ý.

**Fail-safe default:** thiếu guard, không đọc được thuộc tính bắt buộc hoặc PDP không thể quyết định → không thực hiện chuyển trạng thái.

## 6. Tính nguyên tử, cạnh tranh đồng thời và TOCTOU

Một lỗi phổ biến:

```text
Request A đọc trạng thái SUBMITTED
Request B đọc trạng thái SUBMITTED
A kiểm tra hợp lệ và ghi APPROVED
B kiểm tra hợp lệ và ghi REJECTED
=> Hai lệnh đều báo thành công; lịch sử và side effect có thể mâu thuẫn
```

Kiểm tra trước khi ghi không đủ nếu dữ liệu có thể thay đổi trong khoảng cách giữa hai thao tác. Đây là lỗi *time-of-check to time-of-use* (TOCTOU). Cần bảo vệ thao tác **đọc → đánh giá → ghi** bằng transaction/lock hoặc cập nhật có điều kiện.

### 6.1. Optimistic concurrency bằng state và version

Một cách là lưu cột `version` tăng sau mỗi lần sửa và cập nhật có điều kiện:

```sql
UPDATE expense_requests
SET
  state = 'APPROVED',
  approved_by = :verified_approver_id,
  approved_at = CURRENT_TIMESTAMP,
  version = version + 1
WHERE id = :request_id
  AND tenant_id = :verified_tenant_id
  AND state = 'SUBMITTED'
  AND version = :expected_version
  AND creator_id <> :verified_approver_id;
```

Ứng dụng **phải kiểm tra số dòng bị ảnh hưởng**. Chỉ khi đúng một dòng được cập nhật mới được xem bước chuyển thành công. Nếu bằng 0, state/version đã thay đổi, tenant không khớp hoặc guard không còn đúng; đọc lại dữ liệu đáng tin và trả lỗi xung đột phù hợp, **không tự động ghi đè**. Ví dụ này **không thay thế phân quyền** theo vai trò/hạn mức và không tự bảo đảm toàn bộ invariant liên quan bảng khác.

Với request cần dựa vào dữ liệu ở nhiều bảng (ví dụ ngân sách phòng ban hoặc sổ cái), hãy thực hiện các cập nhật phụ thuộc trong **một transaction có mức cô lập/lock phù hợp**, hoặc dùng constraint và cơ chế đồng bộ bổ sung. Chỉ kiểm tra `version` của yêu cầu không ngăn được hai yêu cầu khác nhau cùng tiêu vượt ngân sách.

### 6.2. Transaction với guard được đánh giá lại

Mã giả TypeScript dưới đây giả định kho dữ liệu hỗ trợ transaction và khóa bản ghi; đây **không phải thư viện có thể chạy ngay**:

```typescript
async function approveExpense(httpRequest) {
  const principal = await requireVerifiedPrincipal(httpRequest);
  const input = parseApproveCommand(httpRequest);

  return database.transaction(async (tx) => {
    const request = await tx.expenses.findForUpdate({
      id: input.expenseId,
      tenantId: principal.tenantId
    });

    // Tránh để người dùng khác tenant suy ra dữ liệu từ ID.
    if (!request) return http404();

    await requireAuthorized(principal, "expense.approve", request);
    if (principal.id === request.creatorId) return http403();

    // Luôn kiểm tra trạng thái từ nguồn có thẩm quyền.
    if (request.state !== "SUBMITTED") {
      return http409({ code: "INVALID_STATE_TRANSITION" });
    }

    const guard = await evaluateApprovalGuards(tx, principal, request);
    if (!guard.allowed) return http403();

    const updated = await tx.expenses.approveIfUnchanged({
      id: request.id,
      tenantId: principal.tenantId,
      expectedState: "SUBMITTED",
      expectedVersion: request.version,
      approverId: principal.id
    });

    if (updated.count !== 1) {
      return http409({ code: "CONCURRENT_CHANGE" });
    }

    await tx.audit.insert({
      resourceId: request.id,
      actorId: principal.id,
      fromState: "SUBMITTED",
      toState: "APPROVED",
      action: "expense.approve"
    });

    // Outbox được commit cùng trạng thái, gửi event sau commit.
    await tx.outbox.insert({
      eventId: newRandomId(),
      type: "ExpenseApproved",
      aggregateId: request.id,
      aggregateVersion: request.version + 1
    });

    return http200({ id: request.id, state: "APPROVED" });
  });
}
```

Trong triển khai thật, các thao tác audit/outbox và cập nhật trạng thái phải cùng rollback khi transaction lỗi. Cần tránh gọi API bên ngoài hoặc gửi message trực tiếp **trước khi commit**; nếu transaction rollback, event bên ngoài sẽ mô tả một trạng thái chưa từng tồn tại. Mẫu **transactional outbox** giúp ghi sự kiện một cách đáng tin cùng cập nhật DB, sau đó publisher gửi đi có retry. Consumer phải chấp nhận khả năng nhận lặp.

### 6.3. Optimistic và pessimistic locking

| Chiến lược | Phù hợp | Điểm cần lưu ý |
|---|---|---|
| **Optimistic version/CAS** | Nhiều lần đọc, ít tranh chấp cập nhật | Từ chối khi version lệch; phải kiểm tra số dòng cập nhật |
| **Pessimistic lock trong transaction** | Cần điều phối cập nhật ngắn, nhiều guard cùng dữ liệu | Tránh transaction dài, deadlock và phạm vi lock quá rộng |
| **DB constraint** | Bất biến biểu diễn được bằng khóa duy nhất, CHECK, FK | Nên dùng như lớp bảo vệ bổ sung; không thay quyền nghiệp vụ |
| **State machine tại service + DB atomic update** | Phần lớn quy trình nghiệp vụ | Phải giữ logic và schema đồng bộ khi triển khai nhiều phiên bản |

Không chọn chiến lược chỉ vì performance. Quyết định cần dựa vào invariant phải bảo vệ, mức tranh chấp và khả năng khôi phục sau lỗi.

## 7. Idempotency, retry và chống replay

Client có thể gửi lặp lệnh do mất mạng; worker có thể nhận lại message do hệ thống queue có ngữ nghĩa *at least once*; webhook có thể bị gửi lại. Nếu lệnh thay đổi trạng thái không idempotent, retry có thể tạo nhiều thanh toán, nhiều lần cộng tiền hoặc gửi thông báo trùng.

Đối với một lệnh như `confirmPayment`, cần:

1. Xác định **event/command ID** độc nhất và phạm vi của nó (ví dụ provider, tenant và payment ID).
2. Lưu dấu lệnh đã xử lý **cùng transaction** với thay đổi trạng thái nếu có thể.
3. Nếu cùng idempotency key được gửi lại với cùng tham số, trả lại kết quả nhất quán; nếu cùng key nhưng payload khác, từ chối theo chính sách.
4. Chống replay cho webhook bằng xác thực chữ ký, thời hạn/timestamp khi giao thức hỗ trợ, đối chiếu ID và trạng thái giao dịch với nguồn có thẩm quyền.
5. Đặt unique constraint cho định danh giao dịch bên ngoài hoặc ledger entry để tránh nhân đôi side effect.

Ví dụ:

```text
paymentId = pay-555
eventId   = evt-987
state     = APPROVED

Nhận evt-987 (lần 1) -> xác thực -> kiểm tra -> ghi PAID + ledger entry
Nhận evt-987 (lần 2) -> nhận biết đã xử lý -> không ghi ledger lần hai
Nhận evt-988 giả mạo -> xác thực nguồn thất bại -> từ chối
```

**Idempotency không thay thế authorization**: một event trùng hợp lệ chỉ có thể được coi là đã xử lý sau khi xác thực đúng nguồn/scope. Không tin event ID tự khai như bằng chứng rằng người gửi được quyền thay đổi trạng thái.

## 8. Chuyển trạng thái xuyên nhiều service

Một giao dịch có thể gồm `order-service`, `inventory-service` và `payment-service`; không có một transaction ACID chung bảo đảm mọi bước thành công cùng lúc. Cần mô hình hóa **trạng thái trung gian** và **quy tắc khôi phục**.

Ví dụ luồng đặt hàng:

```mermaid
flowchart LR
    A[ORDER_CREATED] --> B[STOCK_RESERVING]
    B --> C[STOCK_RESERVED]
    B --> D[RESERVATION_FAILED]
    C --> E[PAYMENT_PENDING]
    E --> F[ORDER_CONFIRMED]
    E --> G[PAYMENT_FAILED]
    G --> H[COMPENSATING_STOCK]
    H --> I[ORDER_CANCELLED]
```

Điều kiện thiết kế:

- **Mỗi service bảo vệ trạng thái của mình**: `payment-service` không mặc nhiên cho phép bất kỳ caller nào đánh dấu `CAPTURED`; `inventory-service` kiểm tra quyền và đơn vị tồn kho của nó.
- **Không bỏ qua trạng thái chờ**: chỉ khi có bằng chứng đặt hàng tồn kho thành công mới chuyển sang yêu cầu thanh toán; chỉ sau xác nhận thanh toán hợp lệ mới xác nhận đơn.
- **Sự kiện có correlation và version**: xử lý message đến trễ, ngoài thứ tự, lặp hoặc thiếu; không áp dụng event cũ lên bản ghi có version mới theo cách phá invariant.
- **Compensation là một luồng nghiệp vụ**: giải phóng tồn kho hoặc hoàn tiền phải có transition, permission, idempotency và audit; không mặc định có thể “rollback” dịch vụ ngoài như rollback DB.
- **Định nghĩa timeout và reconciliation**: khi không rõ kết quả ở bên thứ ba, giữ trạng thái `UNKNOWN/PENDING_RECONCILIATION` phù hợp thay vì đoán thành công hoặc thử lại gây chi tiền hai lần.

Khi một service gửi yêu cầu sang service khác, cần xác thực **danh tính workload**, bảo vệ token đúng audience/scope, không tin header `X-Status: PAID` tự khai. Trách nhiệm thực thi state transition vẫn thuộc service sở hữu tài nguyên đích.

## 9. Kiểm tra sự kiện bất đồng bộ và webhook

Một webhook báo “thanh toán thành công” là **dữ liệu từ ranh giới ngoài**. Ngay cả khi TLS hợp lệ, server vẫn cần xác nhận bên gửi, payload, tham chiếu và state:

| Kiểm tra | Lý do |
|---|---|
| Chữ ký/HMAC hoặc cơ chế xác thực webhook được nhà cung cấp quy định | Ngăn giả mạo nguồn, cần bảo vệ và xoay secret tương ứng |
| ID merchant/tenant và reference đã được server tạo | Tránh áp dụng giao dịch của tenant/đơn khác |
| Số tiền, loại tiền, đối tượng thanh toán | Tránh đánh dấu thành công dù thanh toán không khớp |
| Thời hạn, event ID, chống replay | Tránh ghi nhận sự kiện cũ hoặc bị phát lại nhiều lần |
| State và version hiện tại | Tránh áp dụng xác nhận sau khi đơn đã hủy/đổi |
| Tra cứu giao dịch tại provider khi chính sách yêu cầu | Giảm rủi ro dựa vào thông báo thiếu dữ liệu hoặc không nhất quán |

Không thực hiện side effect trước khi xác minh các điều kiện. Một số webhook hợp lệ có thể đến **ngoài thứ tự**: thay vì tự chuyển trạng thái lùi từ `PAID` về `PENDING`, hãy xử lý theo quan hệ chuyển hợp lệ, version và quy tắc đối soát.

## 10. Integrity ở tầng lưu trữ và lịch sử thay đổi

Logic ứng dụng là lớp chính nhưng không phải lớp duy nhất. Một số invariant có thể được củng cố bằng DB:

- **CHECK constraint** với danh sách trạng thái hợp lệ hoặc điều kiện nội bộ có thể biểu diễn.
- **NOT NULL / FK** cho quan hệ chủ sở hữu, mã giao dịch và dữ liệu bắt buộc.
- **UNIQUE** cho `external_payment_id` hoặc event ID để chống side effect trùng.
- **Transaction và kiểm soát version** cho nhiều bảng liên quan.
- **Quyền DB tối thiểu**: service và operator không có quyền sửa trạng thái vượt nhu cầu; tránh nhiều hệ thống cùng ghi bảng qua đường không kiểm soát.
- **Audit append-only hoặc bảng lịch sử có bảo vệ**: ghi từ/trạng thái tới, actor đã xác thực, thời điểm server, lý do và correlation/trace ID.

Đối với quy trình nhạy cảm, lịch sử phải trả lời được: **trạng thái trước là gì, lệnh nào được thực hiện, bởi ai, vào lúc nào, với policy nào và đã phát sinh tác động gì**. Audit cũng phải bảo vệ khỏi chỉnh sửa/xóa trái phép, đồng thời hạn chế ghi PII hoặc token không cần thiết.

### 10.1. Invariant cần kiểm tra như thế nào?

Ví dụ hệ thống quy định:

```text
Invariant A: state == PAID  => paymentReference != null
Invariant B: state == APPROVED => approvedBy != creatorId
Invariant C: tenantId không thay đổi sau khi tạo request
Invariant D: một externalPaymentId chỉ gắn với một giao dịch đã ghi sổ
Invariant E: không có chuyển từ trạng thái kết thúc về trạng thái đang xử lý
```

Kiểm tra invariant bằng unit test, integration test với DB, bất biến schema/constraint và reconciliation theo nhu cầu. Những điều kiện phụ thuộc hệ thống ngoài (ví dụ trạng thái thật của provider) có thể cần quy trình đối soát thay vì một CHECK constraint trong DB.

## 11. Trả lỗi an toàn và tránh làm lộ trạng thái

| Tình huống | Phản hồi thường gặp | Lưu ý |
|---|---|---|
| Chưa xác thực hoặc token không hợp lệ | `401 Unauthorized` | Không đoán danh tính từ body/header |
| Có danh tính nhưng không đủ quyền | `403 Forbidden` | Không tiết lộ trạng thái nội bộ ngoài quyền |
| Tài nguyên không tồn tại hoặc không thể xem | `404 Not Found` theo chính sách | Giúp tránh enumeration khi cần |
| State/version không còn hợp lệ | `409 Conflict` | Cho phép caller hợp lệ đọc lại trạng thái; không ghi đè |
| Payload/lệnh không hợp lệ theo schema | `400 Bad Request` hoặc `422 Unprocessable Content` tùy API | Tách lỗi định dạng với lỗi chuyển trạng thái |
| PDP/DB/provider phụ thuộc lỗi | `503 Service Unavailable` hoặc lỗi hạ tầng phù hợp | **Không** chuyển sang cho phép để duy trì tốc độ |
| Retry cùng idempotency key và payload | Kết quả lưu trước đó hoặc trạng thái nhất quán | Không thực thi side effect lần hai |

Mã HTTP là gợi ý, phải nhất quán với hợp đồng API. Quan trọng hơn là **không biến lỗi, trạng thái không xác định hoặc race condition thành đường cho phép trái phép**. Lỗi nội bộ trong response cũng không được tiết lộ token, SQL, đường dẫn lưu trữ hay thông tin riêng của tenant khác.

## 12. Bài tập kiến trúc và kiểm thử

**Bài toán:** một nền tảng cho phép nhân viên tạo yêu cầu thanh toán chi phí. Quy tắc nghiệp vụ: nhân viên tạo và gửi yêu cầu; quản lý duyệt nếu không phải người tạo và nằm trong hạn mức; bộ phận tài chính chỉ ghi `PAID` sau khi provider xác nhận thanh toán khớp. Các request có thể bị gửi lặp, event provider có thể đến trễ và tenant A/B dùng chung cơ sở dữ liệu.

Hãy thiết kế:

1. Sơ đồ trạng thái và bảng transition có trạng thái nguồn, lệnh, trạng thái đích, actor và guard.
2. Endpoint ở mức lệnh; trường nào server tự đặt và trường nào client được phép gửi.
3. Điều kiện DB hoặc transaction để hai lệnh `approve`/`reject` đồng thời không đều thành công.
4. Cơ chế xác thực webhook, đối chiếu amount/currency/reference, idempotency và xử lý event đến trễ.
5. Audit và cách khôi phục khi event đã ghi outbox nhưng consumer xử lý trùng, hoặc khi payment provider timeout.

**Gợi ý:** không chỉ kiểm tra enum; phải đặt policy tại service sở hữu state, dùng update có điều kiện, lưu lịch sử và outbox nguyên tử, giữ trạng thái trung gian khi kết quả ngoài chưa chắc chắn. Với provider timeout, không tự chuyển sang `PAID` và không tạo lại thanh toán không kiểm soát.

### 12.1. Bộ kiểm thử tối thiểu

| Ca | Đầu vào/bối cảnh | Kết quả đúng |
|---|---|---|
| Hợp lệ | `DRAFT` + creator gọi `submit`, đủ chứng từ | `SUBMITTED`, version tăng một lần |
| Bỏ qua bước | `DRAFT` + request `approve` hoặc `PAID` | Từ chối |
| Tự duyệt | Creator gọi `approve` cho yêu cầu của mình | Từ chối |
| Vượt hạn mức | Manager có quyền duyệt nhưng amount vượt giới hạn | Từ chối |
| Chéo tenant | Caller tenant A gọi ID của tenant B | Không đọc/sửa state của B |
| Giả role | Client gửi `X-Role: admin` hoặc `approvedBy` trong body | Không nâng quyền |
| Trạng thái kết thúc | `REJECTED`/`CANCELLED` + `approve` | Từ chối |
| Chỉnh amount sau duyệt | Client thay số tiền rồi thanh toán | Từ chối hoặc phải vào luồng duyệt lại |
| Race approve/reject | Hai request đồng thời trên cùng version | Tối đa một transition thành công |
| Lost update | Cập nhật với `expectedVersion` cũ | Từ chối xung đột |
| Idempotency | Cùng command/key/payload gửi hai lần | Không phát sinh hai side effect |
| Trùng event | Provider gửi cùng event ID nhiều lần | Không ghi sổ/chi tiền trùng |
| Event sai nguồn | Webhook thiếu/sai chữ ký | Từ chối, không thay state |
| Event sai giao dịch | Tham chiếu đúng hình thức nhưng amount/tenant khác | Từ chối |
| Event đến trễ | Thông báo `PENDING` đến sau `PAID` | Không chuyển state lùi trái phép |
| Lỗi DB | Transaction bị rollback sau khi tạo outbox nội bộ | Không còn state/event nửa vời |
| Lỗi PDP | Không xác minh được permission/guard | Không cập nhật |
| Retry sau timeout | Client không rõ kết quả commit | Dùng idempotency/tra trạng thái, không áp dụng lệnh hai lần |
| Side effect bất thường | Payment thành công ở provider nhưng service chưa nhận event | Reconciliation cập nhật theo transition được phép, không đoán |

### 12.2. Checklist review trước triển khai

- [ ] Mọi trạng thái, lệnh, chuyển đổi hợp lệ và trạng thái kết thúc được định nghĩa rõ.
- [ ] Mỗi transition có actor, permission, tenant, guard và invariant cụ thể.
- [ ] Server xác định trạng thái đích theo lệnh, không cho phép mass assignment trường điều khiển.
- [ ] Nguồn xác thực là principal đã kiểm chứng; trạng thái/version lấy từ DB có thẩm quyền.
- [ ] Điều kiện quyết định được ràng buộc nguyên tử với cập nhật hoặc được kiểm chứng lại trong transaction.
- [ ] Có xử lý race và số dòng cập nhật không đạt yêu cầu; không tự ghi đè version cũ.
- [ ] Các invariant quan trọng được củng cố bằng constraint/unique key/transaction khi có thể.
- [ ] Có idempotency và chống replay cho API, worker, event và webhook.
- [ ] Có audit ghi from/to, actor, quyết định và correlation, đồng thời tránh ghi bí mật.
- [ ] Có trạng thái trung gian và reconciliation/compensation cho luồng phân tán.
- [ ] Không bypass guard khi hạ tầng phụ thuộc không khả dụng hoặc thông tin chưa xác định.
- [ ] Kiểm thử đủ trường hợp sai luồng, vượt quyền, chéo tenant, trùng lặp, ngoài thứ tự và concurrency.

## Ghi nhớ

**Validate state transition** là kiểm tra **trạng thái hiện tại + lệnh + quyền actor + guard + invariant + khả năng cập nhật nguyên tử**. Dữ liệu đầu vào hợp lệ không chứng minh hành động hợp lệ; một sơ đồ state machine đẹp cũng chưa đủ nếu service vẫn cho ghi trạng thái tùy ý, tin event giả hoặc để hai request cạnh tranh cùng tạo side effect. Đặt kiểm soát ngay tại ranh giới sở hữu trạng thái, từ chối các đường chuyển không được định nghĩa và giữ lịch sử thay đổi đáng tin là nền tảng bảo vệ toàn vẹn nghiệp vụ trước khi triển khai.
