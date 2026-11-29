# Quản lý trạng thái phê duyệt và từ chối khi quyền thay đổi

Trong chương **Phân quyền công cụ và kiểm soát hành động** của module **SPRING_AI_MCP**, bài học này giải thích cách quản lý **yêu cầu phê duyệt, từ chối, hết hạn và thu hồi** khi một ứng dụng AI dự định thực hiện thao tác nhạy cảm thông qua **Model Context Protocol (MCP)**. Spring AI giúp ứng dụng kết nối MCP Server/Client, cho `ChatClient` sử dụng tools, resources và prompts theo hợp đồng thống nhất. Tuy nhiên, việc model chọn được một tool **không đồng nghĩa người dùng hoặc hệ thống đã được quyền thực thi hành động đó**.

Một trợ lý có thể đề xuất `cancel_order`, `refund_payment` hoặc `delete_customer_record`. Người dùng có thể gửi yêu cầu lúc 09:00, người phê duyệt chấp thuận lúc 09:05, nhưng đến 09:07 quyền của người yêu cầu bị thu hồi, đơn hàng đổi trạng thái hoặc chính sách doanh nghiệp thay đổi. Nếu ứng dụng chỉ kiểm quyền **khi tạo yêu cầu** hoặc tin rằng trạng thái `APPROVED` là giấy phép vĩnh viễn, nó dễ gặp lỗi **time-of-check to time-of-use (TOCTOU)**, thực thi sai quyền hoặc dùng lại một phê duyệt cho hành động khác.

Bài học xây dựng một **state machine** có thể kiểm toán, phân biệt **trạng thái quyết định phê duyệt** với **trạng thái thực thi**, thiết kế kiểm tra quyền tại nhiều thời điểm, ràng buộc quyết định với nội dung hành động cụ thể và tích hợp an toàn với `ChatClient`/MCP tool callbacks. Ví dụ xuyên suốt là **hủy đơn hàng**: model được phép đề xuất, một người có thẩm quyền quyết định, và backend chỉ hủy khi **tất cả điều kiện còn đúng tại thời điểm thực thi**.

> **Giới hạn API:** Các đoạn Java là ví dụ kiến trúc với Spring Boot, Spring Security và `@Tool` của Spring AI; một số lớp repository, policy engine và dịch vụ nghiệp vụ do ứng dụng tự định nghĩa. Việc đăng ký `@Tool` để công bố qua MCP Server, tạo MCP Client và nhận `ToolContext` cần thực hiện theo **phiên bản Spring AI/MCP Java SDK đang dùng**. **MCP không tự cung cấp một hệ thống phê duyệt nghiệp vụ thống nhất** chỉ vì nó hỗ trợ tool calling, elicitation, notifications hoặc Tasks ở một số phiên bản. Bài này thiết kế lớp phê duyệt thuộc ứng dụng/backend; kiểm tra học thuật chuyên sâu và refactor API được thực hiện ở STEP 6 NEW.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **authorization**, **approval**, **consent**, **authentication** và **confirmation** trong việc gọi MCP tools.
2. Thiết kế trạng thái `PENDING`, `APPROVED`, `DENIED`, `REVOKED` và `EXPIRED` của một yêu cầu phê duyệt.
3. Quản lý riêng trạng thái thực thi `NOT_STARTED`, `CLAIMED`, `SUCCEEDED`, `FAILED` và `UNKNOWN` để tránh nhầm phê duyệt với kết quả nghiệp vụ.
4. Ràng buộc một quyết định phê duyệt với **người yêu cầu, người phê duyệt, tenant, server/tool, đối tượng đích, nội dung tham số, thời hạn và phiên bản chính sách**.
5. Kiểm tra quyền khi **đề xuất, phê duyệt và ngay trước khi thực thi**; xử lý việc quyền thay đổi ở giữa các bước.
6. Ngăn chặn **approval replay**, **approval swapping**, thay đổi arguments sau approval, trùng request và **TOCTOU**.
7. Giải thích vì sao `ToolContext`, MCP `_meta`, tên tool, `approvalId` và lời model nói “đã được duyệt” **không phải bằng chứng quyền**.
8. Thiết kế điểm chặn hành động tại MCP Server/backend thay vì chỉ dựa vào prompt của `ChatClient`.
9. Tổ chức phê duyệt qua UI/API có xác thực, chống gọi trùng và ghi audit có kiểm soát.
10. Kiểm thử tình huống đổi quyền, từ chối, hết hạn, đồng thời, mất kết nối, retry và phục hồi sau lỗi.

## 2. Bối cảnh: yêu cầu hủy đơn chờ phê duyệt

Giả sử một trợ lý hỗ trợ khách hàng nhận:

> “Hủy đơn hàng DH-1001 và báo lại cho tôi.”

Một hệ thống an toàn **không nên** cho mô hình tự gọi API hủy đơn ngay sau khi thấy yêu cầu. Luồng có thể là:

1. Người dùng đã xác thực yêu cầu hủy `DH-1001`.
2. `ChatClient` chọn công cụ **đề xuất hủy** thay vì công cụ hủy trực tiếp.
3. MCP Server kiểm tra quyền hiện tại và trạng thái đơn, tạo một yêu cầu phê duyệt có hạn.
4. Giao diện riêng hiển thị **đúng hành động, đơn hàng, lý do, tác động và thời hạn** cho người phê duyệt.
5. Người có quyền phê duyệt chọn **chấp thuận** hoặc **từ chối** qua kênh xác thực.
6. Hệ thống kiểm tra lại quyền và điều kiện của đơn hàng khi một worker/handler chuẩn bị thực thi.
7. Chỉ khi mọi kiểm tra vẫn đạt, hệ thống mới gửi lệnh hủy theo cơ chế idempotent.
8. Kết quả được ghi nhận riêng: **đã phê duyệt** không đồng nghĩa **đã hủy thành công**.

```mermaid
sequenceDiagram
    actor User as Người yêu cầu
    participant Host as Spring AI Host / ChatClient
    participant MCP as MCP Client
    participant Server as MCP Server
    participant Gate as Approval Gate
    actor Approver as Người phê duyệt
    participant Orders as Order Service

    User->>Host: Đề nghị hủy DH-1001
    Host->>MCP: Tool callback đề xuất hủy
    MCP->>Server: tools/call(propose_order_cancellation)
    Server->>Gate: Check requester + tạo PENDING
    Gate-->>Server: Approval ID + thông tin chờ
    Server-->>Host: PENDING, chưa hủy
    Gate-->>Approver: Hiển thị yêu cầu qua UI tin cậy
    Approver->>Gate: Approve / Deny
    Gate->>Gate: Check approver + permission hiện tại
    alt Bị từ chối hoặc quyền đổi
        Gate-->>Host: DENIED / REVOKED / EXPIRED
    else Được duyệt
        Gate->>Orders: Revalidate + hủy idempotent
        Orders-->>Gate: Kết quả nghiệp vụ
        Gate-->>Host: SUCCEEDED / FAILED / UNKNOWN
    end
    Host-->>User: Trạng thái đúng với bằng chứng
```

**Mốc kiểm soát quan trọng:** UI phê duyệt, policy service và backend nghiệp vụ **không nằm dưới quyền quyết định của mô hình AI**. Model có thể mô tả mục đích hoặc đặt câu hỏi bổ sung; không được tự xác nhận thay người có thẩm quyền.

## 3. Năm khái niệm thường bị nhầm

| Khái niệm | Câu hỏi nó trả lời | Ví dụ | Giới hạn |
|---|---|---|---|
| **Authentication** | Ai đang yêu cầu? | JWT/OAuth principal đã xác minh | Không tự chứng minh quyền trên đơn hàng |
| **Authorization** | Chủ thể có quyền thực hiện hành động trên tài nguyên này lúc này? | `orders.cancel` và ownership | Có thể thay đổi theo thời gian |
| **Approval** | Một người hoặc hệ thống được chỉ định có chấp thuận **đúng đề xuất** không? | Trưởng nhóm duyệt hủy đơn | Không thay thế authorization |
| **Consent** | Người chịu tác động đã đồng ý phạm vi xử lý nào? | Đồng ý chia sẻ dữ liệu với ứng dụng | Không mặc nhiên là approval nghiệp vụ |
| **Confirmation** | Người dùng xác nhận mình hiểu thao tác sắp xảy ra? | Nút “Xác nhận hủy” | Không thay quyền của người dùng hoặc của approver |

Một hành động có thể thỏa **authorization** nhưng vẫn cần **approval** vì rủi ro cao. Ngược lại, một yêu cầu đã **APPROVED** vẫn bị chặn nếu quyền người yêu cầu/approver đã bị thu hồi hoặc đối tượng không còn hợp lệ.

**Quy tắc nền tảng:**

\[
\text{ExecuteAllowed} =
\text{Authenticated}
\land \text{AuthorizedNow}
\land \text{ValidApprovalForExactAction}
\land \text{BusinessPreconditionsNow}
\]

Nếu chính sách quy định không cần approval với một hành động cụ thể, `ValidApprovalForExactAction` được thay bằng quyết định policy rõ ràng **`approvalNotRequired`**, không mặc định “approvalId thiếu nghĩa là đã duyệt”.

### 3.1. Tool annotations không phải chính sách quyền

Một MCP Tool có `name`, `description`, `inputSchema` và có thể có hints về hành vi. Những metadata này giúp host/model hiểu khả năng, **không phải quyết định bảo mật**. Một tool đặt tên `safe_cancel_order` vẫn có thể xóa dữ liệu. Server phải kiểm tra quyền và trạng thái phê duyệt khi xử lý `tools/call`.

### 3.2. Phê duyệt của con người khác với model trả lời “Đồng ý”

Model có thể sinh câu “Tôi đã phê duyệt yêu cầu” dù không có người phê duyệt nào thực hiện thao tác. **Không coi văn bản trong hội thoại, nội dung resource hoặc prompt là approval event**. Chấp thuận phải đến từ actor/luồng xác thực theo policy và được lưu bằng chứng trong hệ thống tin cậy.

## 4. Thiết kế state machine cho quyết định phê duyệt

Một mô hình sạch là tách **approval decision** và **execution outcome**. Tránh đưa tất cả vào một enum `PENDING/APPROVED/EXECUTED/FAILED/DENIED` rồi hiểu nhầm các trạng thái cuối cùng.

### 4.1. Các trạng thái của approval

| Trạng thái | Ý nghĩa | Có cho phép thực thi không? |
|---|---|---|
| `PENDING` | Đang chờ actor có quyền quyết định | **Không** |
| `APPROVED` | Quyết định chấp thuận hợp lệ đã được ghi | **Chưa đủ**; còn phải revalidate |
| `DENIED` | Actor có quyền đã từ chối yêu cầu | **Không** |
| `REVOKED` | Approval bị thu hồi/vô hiệu do thay đổi quyền hoặc chính sách | **Không** |
| `EXPIRED` | Hết thời hạn quyết định hoặc sử dụng theo policy | **Không** |

**Phê duyệt** là một **dữ kiện lịch sử có điều kiện**, không phải bearer token cho phép hành động mãi mãi.

Sơ đồ:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Tạo yêu cầu
    PENDING --> APPROVED: Approver hợp lệ đồng ý
    PENDING --> DENIED: Approver từ chối
    PENDING --> REVOKED: Quyền hoặc policy thay đổi
    PENDING --> EXPIRED: Quá hạn
    APPROVED --> REVOKED: Điều kiện/ủy quyền đổi
    APPROVED --> EXPIRED: Approval hết hiệu lực
    DENIED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
    APPROVED --> [*]: Quyết định được dùng theo policy
```

Sơ đồ mô tả **logic quyết định**. Dấu kết thúc sau APPROVED không có nghĩa công cụ chắc chắn đã chạy; kết quả thực thi được lưu **ở trục riêng**.

### 4.2. Trạng thái thực thi

| Trạng thái | Ý nghĩa |
|---|---|
| `NOT_STARTED` | Chưa claim quyền thực thi hành động |
| `CLAIMED` | Một executor đã nhận hành động theo cơ chế atomic |
| `SUCCEEDED` | Backend xác nhận side effect thành công |
| `FAILED` | Backend xác nhận thất bại cuối cùng theo hợp đồng |
| `UNKNOWN` | Timeout/mất kết nối; **chưa rõ** side effect đã diễn ra chưa |

Có thể bổ sung `COMPENSATING`, `COMPENSATED` hoặc `MANUAL_REVIEW` nếu business có rollback/đối soát, nhưng **không giả định hủy Task/RPC tự hoàn tác side effect**.

Sơ đồ:

```mermaid
stateDiagram-v2
    [*] --> NOT_STARTED
    NOT_STARTED --> CLAIMED: Atomic claim + preflight PASS
    CLAIMED --> SUCCEEDED: Backend xác nhận thành công
    CLAIMED --> FAILED: Backend xác nhận thất bại
    CLAIMED --> UNKNOWN: Timeout / mất kết quả
    UNKNOWN --> SUCCEEDED: Đối soát thấy đã hoàn thành
    UNKNOWN --> FAILED: Đối soát xác nhận không thực hiện
    SUCCEEDED --> [*]
    FAILED --> [*]
```

**Một approval có thể vẫn mang trạng thái `APPROVED` trong audit sau khi hành động `SUCCEEDED`**, hoặc chuyển sang `CONSUMED` nếu hệ thống có trục sử dụng riêng. Không nên ghi đè `APPROVED` thành `SUCCEEDED` rồi đánh mất bằng chứng quyết định của người phê duyệt.

### 4.3. Các chuyển trạng thái bị cấm

- `DENIED → APPROVED` bằng cách sửa status cũ: **cấm**; tạo yêu cầu mới nếu có lý do hợp lệ.
- `REVOKED → APPROVED` mà không phê duyệt lại: **cấm**.
- `EXPIRED → APPROVED` bằng cách đổi timestamp: **cấm**.
- `PENDING → CLAIMED` ở trục execution: **cấm** nếu policy đòi approval.
- `APPROVED → SUCCEEDED` chỉ vì `tools/call` trả `HTTP 200`: **cấm**; phải xác minh backend.
- `UNKNOWN → NOT_STARTED` để retry vô hạn: **cấm**; đối soát và idempotency trước.

## 5. Quyền thay đổi tạo ra những tình huống nào?

Các chính sách có thể thay đổi **sau khi** một đề xuất được tạo:

1. Người yêu cầu bị tắt tài khoản hoặc mất scope `orders.cancel`.
2. Người phê duyệt mất vai trò `finance_approver` hoặc quyền quyết định trên tenant đó.
3. Người yêu cầu chuyển sang tenant khác; bản ghi vẫn thuộc tenant cũ.
4. Chính sách tăng ngưỡng giá trị cần hai cấp duyệt.
5. Đơn hàng đã giao, đã hoàn tiền hoặc bị khóa; không còn hủy được.
6. Rule tách nhiệm vụ (**separation of duties**) thay đổi: người yêu cầu không thể tự duyệt.
7. Một approval bị thu hồi thủ công do phát hiện rủi ro.
8. Bản định nghĩa công cụ/schema hoặc downstream server được thay thế.
9. OAuth token hết hạn, nhưng một số quyền nội bộ vẫn còn hoặc đã thay đổi.
10. Cơ sở dữ liệu thay đổi giữa lúc check và lúc commit.

Để giải quyết, cần **quy tắc theo từng mốc**:

| Thời điểm | Kiểm tra bắt buộc | Nếu quyền/điều kiện đổi |
|---|---|---|
| Tạo đề xuất | AuthN, quyền đề xuất, target hợp lệ | Từ chối ngay, không tạo `PENDING` hợp lệ |
| Hiển thị UI | Quyền xem request, chỉ tiết lộ dữ liệu cần | Không hiển thị cho actor không được phép |
| Chấp thuận | AuthN approver, quyền duyệt hiện tại, SoD, policy revision, expiry | Từ chối quyết định và chuyển `REVOKED`/`EXPIRED` theo policy |
| Từ chối | Quyền quyết định hiện tại và trạng thái `PENDING` | Nếu không có quyền, không giả mạo `DENIED` của actor |
| Claim thực thi | Approval còn hiệu lực, permission hiện tại, target, digest, policy | **Fail closed**, vô hiệu hóa approval |
| Gọi downstream | Xác thực, audience, quyền trên object, điều kiện nghiệp vụ | Không gửi side effect nếu điều kiện không đạt |
| Sau timeout | Đối soát outcome bằng idempotency/reference | `UNKNOWN` cho đến khi có bằng chứng |
| Sau revoke khi đang chạy | Có thể cancel/compensate theo business contract | Không tự tuyên bố thao tác được rollback |

**Không phải mọi quyền thay đổi đều cần giữ nguyên trạng thái approval.** Nếu policy có ràng buộc phiên bản quyền, hệ thống có thể chuyển `PENDING` hoặc `APPROVED` sang `REVOKED` để buộc đề xuất mới. Quy tắc phải được ghi rõ, không tự quyết theo trường `approved=true`.

## 6. Ràng buộc phê duyệt với đúng hành động

Một approval hợp lệ phải trả lời chính xác **ai**, **được làm gì**, **trên tài nguyên nào**, **với tham số nào**, **trong bao lâu** và **theo policy nào**.

### 6.1. Approval request record

Ví dụ cấu trúc dữ liệu ứng dụng:

```java
package example.approval;

import java.time.Instant;
import java.util.UUID;

public record ApprovalRequestData(
    UUID requestId,
    String requesterSubject,
    String tenantId,
    String mcpServerKey,
    String toolName,
    String targetId,
    String actionDigest,
    String policyRevision,
    Instant createdAt,
    Instant expiresAt
) {}
```

**Những trường cần hiểu đúng:**

- `requesterSubject`: lấy từ identity đã được xác minh, **không phải `userId` do model tạo**.
- `tenantId`: tenant đã được xác thực/ủy quyền, không tin hint tự khai.
- `mcpServerKey`: connection/server định danh bởi cấu hình và transport tin cậy; không chỉ `serverInfo.name`.
- `toolName`: tên công cụ gốc hoặc định danh hành động chuẩn do backend quản lý; nếu host dùng prefix, lưu cả **định danh nguồn** để không lẫn alias.
- `targetId`: đối tượng bị tác động, ví dụ `DH-1001`.
- `actionDigest`: fingerprint nội dung hành động đã chuẩn hóa, phát hiện arguments bị thay.
- `policyRevision`: phiên bản chính sách lúc tạo; dùng để kiểm tra invalidation, **không thay kiểm quyền hiện tại**.
- `expiresAt`: hạn tồn tại và/hoặc hạn được phép thực thi, định nghĩa rõ với timezone/UTC.

`requestId` **không phải credential**, dù UUID khó đoán. Server phải kiểm quyền với request ID và chủ thể hiện tại ở mọi thao tác đọc/duyệt/thực thi.

### 6.2. Action digest: chỉ duyệt đúng payload

Giả sử người phê duyệt chấp thuận:

```json
{
  "server": "orders-mcp",
  "tool": "cancel_order",
  "tenant": "tenant-a",
  "orderId": "DH-1001",
  "reason": "Customer requested cancellation",
  "refundAmount": 0,
  "currency": "VND"
}
```

Sau đó model hoặc client đổi `orderId` thành `DH-9009` hoặc `refundAmount` từ 0 thành 5000000. Một `approvalId` cũ **không được cho phép** payload mới.

Thiết kế:
1. Chuẩn hóa đối số thành **biểu diễn ổn định** được cả hệ thống thống nhất.
2. Chốt action kind, MCP server identity, tool version/contract và tenant đã được xác minh.
3. Tính `SHA-256` hoặc HMAC trên **canonical representation** (hoặc lưu payload bất biến, tham chiếu được kiểm soát).
4. Khi thực thi, lấy payload đã được lưu/phê duyệt, không tin payload mới do model gửi.
5. Nếu bất kỳ trường có ý nghĩa nghiệp vụ đổi, tạo **đề xuất mới** và phê duyệt lại.

**Không dùng tùy tiện `Map.toString()` để tính digest.** Thứ tự map, cách biểu diễn số, null, unicode và nested objects có thể khác nhau. Với JSON cần canonicalization nhất quán (ví dụ quy tắc dựa trên RFC 8785 khi phù hợp), hoặc hash trên **bytes payload đã chuẩn hóa lưu bất biến**. Digest không thay cho signature/authentication nếu attacker có quyền chỉnh cả DB.

### 6.3. Không chuyển phê duyệt giữa các tools

Approval cho `cancel_order` không được dùng cho `refund_payment`, dù hai công cụ cùng nhận `orderId`. Approval cho server `orders-mcp` không tự áp dụng cho server `external-orders-mcp` chỉ vì cùng tool name. Alias mà `ChatClient` hiển thị có thể thay đổi; cần ràng buộc **connection identity + original tool identity + contract version**.

### 6.4. Giới hạn thời gian và khả năng dùng lại

Một số hành động chỉ nên dùng approval **một lần**. Lưu execution claim/idempotency key, không cho hai executors cùng thực thi. Hạn `expiresAt` ngắn hơn cho thao tác nguy hiểm; không kéo dài tự động khi bị mất kết nối. Nếu approval hết hạn, phải tạo yêu cầu mới theo policy thay vì đổi timestamp trong record cũ.

## 7. Thiết kế hai trục trạng thái trong Java

### 7.1. Enum trạng thái

```java
package example.approval;

public enum ApprovalState {
    PENDING,
    APPROVED,
    DENIED,
    REVOKED,
    EXPIRED
}
```

```java
package example.approval;

public enum ExecutionState {
    NOT_STARTED,
    CLAIMED,
    SUCCEEDED,
    FAILED,
    UNKNOWN
}
```

Không gộp `APPROVED` và `SUCCEEDED` vào cùng enum. Việc một quyết định được lưu ở trạng thái `APPROVED` sau khi hành động đã xong có giá trị audit; trạng thái execution cho biết có side effect thật hay không.

### 7.2. Snapshot có version

```java
package example.approval;

import java.time.Instant;
import java.util.UUID;

public record ApprovalSnapshot(
    UUID id,
    ApprovalState approval,
    ExecutionState execution,
    long rowVersion,
    String policyRevision,
    Instant expiresAt,
    String actionDigest
) {}
```

`rowVersion` dùng cho optimistic concurrency. `policyRevision` là **phiên bản của rule nghiệp vụ**. Hai giá trị này khác nhau:

- `rowVersion` thay đổi khi record approval bị ghi.
- `policyRevision` thay đổi khi chính sách quyết định quyền/approval thay đổi.

### 7.3. Chuyển trạng thái hợp lệ

```java
package example.approval;

public final class ApprovalTransitions {

    private ApprovalTransitions() {}

    public static boolean canDecide(ApprovalState state) {
        return state == ApprovalState.PENDING;
    }

    public static boolean canRequestExecution(
            ApprovalState state,
            ExecutionState execution) {
        return state == ApprovalState.APPROVED
            && execution == ExecutionState.NOT_STARTED;
    }

    public static boolean terminalDecision(ApprovalState state) {
        return state == ApprovalState.DENIED
            || state == ApprovalState.REVOKED
            || state == ApprovalState.EXPIRED;
    }
}
```

Đây là **điều kiện logic tối thiểu** để kiểm thử đơn vị, **chưa bao gồm xác thực, thời hạn, chính sách, payload digest và giao dịch atomic**. Không sử dụng riêng `canRequestExecution` để bảo vệ công cụ production.

## 8. Kiểm tra quyền nhiều thời điểm

Một thiết kế phòng TOCTOU cần kiểm quyền **tại thời điểm sử dụng thực tế**. Nhưng đây không phải lời hứa có thể tạo một transaction bao trùm hệ thống OAuth, policy engine, database và remote MCP Server.

### 8.1. Ba cổng kiểm soát

**Gate A — tạo đề xuất**

- Xác thực principal.
- Kiểm quyền **được đề xuất** hành động.
- Kiểm input schema, domain validation và đối tượng hiện có.
- Tính action fingerprint và snapshot policy.
- Lưu `PENDING` trong cơ sở dữ liệu tin cậy.

**Gate B — quyết định**

- Xác thực approver qua kênh UI/API tin cậy.
- Kiểm quyền phê duyệt **hiện tại** theo tenant, action, threshold.
- Kiểm người phê duyệt khác người yêu cầu nếu chính sách **four-eyes** yêu cầu.
- Kiểm record còn `PENDING`, chưa hết hạn.
- Kiểm policy revision, target state và nội dung đề xuất còn hợp lệ.
- Dùng conditional update để chỉ một quyết định thắng.

**Gate C — thực thi**

- Đọc approval và payload **đã lưu**, không lấy arguments thay thế từ model.
- Kiểm `APPROVED`, chưa hết hạn, chưa claim.
- Kiểm lại quyền của requester và điều kiện của approver **theo policy hiện tại**.
- Kiểm lại object ownership/tenant, trạng thái đơn, action digest và server/tool identity.
- Claim công việc atomically.
- Gọi backend với identity phù hợp và idempotency key.
- Đối soát kết quả thực, ghi `SUCCEEDED`/`FAILED`/`UNKNOWN`.

```mermaid
flowchart TD
    U[Tool proposal] --> A{Requester còn quyền?}
    A -- Không --> R1[REJECT proposal]
    A -- Có --> P[PENDING]
    P --> D{Approver đủ quyền và còn hạn?}
    D -- Từ chối --> NO[DENIED]
    D -- Mất quyền/đổi policy --> RV[REVOKED]
    D -- Hết hạn --> EX[EXPIRED]
    D -- Chấp thuận --> OK[APPROVED]
    OK --> E{Recheck quyền + target + digest}
    E -- Fail --> RV
    E -- Pass --> C[Atomic claim]
    C --> B[Backend idempotent action]
    B --> S[SUCCEEDED / FAILED / UNKNOWN]
```

### 8.2. Recheck requester và approver

Chính sách tùy nghiệp vụ:
- Người yêu cầu có thể phải còn quyền đến thời điểm thực thi.
- Approver có thể phải còn vai trò cho đến lúc thực thi.
- Nếu rule thay đổi, approval trước đó có thể bị vô hiệu, cần phê duyệt lại.
- Với phê duyệt **hai cấp**, đủ hai chữ ký quyết định có thẩm quyền và đúng thứ tự hay không phải được kiểm tra bằng workflow riêng.

Không giả định “từng có quyền” đồng nghĩa “đang có quyền”. Nếu rule yêu cầu duy trì quyền của cả hai, **thu hồi quyền của một bên** khiến approval không còn dùng được.

### 8.3. Policy revision là tín hiệu, không phải quyết định cuối

`policyRevision` hữu ích để phát hiện rule đổi, nhưng:
- Một entitlement cá nhân có thể đổi mà policy revision chung không tăng.
- Tenant ownership có thể đổi độc lập với revision.
- Một external policy engine có thể có cache gây trễ.

Vì thế **kiểm tra revision + re-evaluate authorization** tại gate thực thi. Nếu hệ thống không lấy được trạng thái quyền đáng tin, **fail closed** thay vì mặc định kết quả cache cũ là hợp lệ.

## 9. Phê duyệt và từ chối phải được thực hiện qua kênh tin cậy

### 9.1. UI cho người phê duyệt

Một màn hình approval nên hiển thị tối thiểu:

| Trường | Ví dụ |
|---|---|
| Hành động | Hủy đơn hàng |
| Đối tượng | `DH-1001` |
| Người đề nghị | Danh tính đã xác thực, có quyền xem |
| Người có quyền duyệt | Nhóm được phân công theo policy |
| Tác động | Hủy đơn, không hoàn tiền tự động |
| Lý do | Người mua yêu cầu |
| Server/connection | `orders-mcp` đã được xác minh |
| Thời hạn | Ngày/giờ theo múi giờ rõ ràng |
| Điều kiện | Đơn chưa giao và chưa bị khóa |
| Nút | **Chấp thuận** / **Từ chối** |
| Cảnh báo | Quyền và trạng thái sẽ được kiểm tra lại trước thực thi |

Đừng chỉ hiện “Bạn có đồng ý không?” mà giấu **hành động và tài nguyên**. Người duyệt không thể đưa ra quyết định có ý nghĩa nếu không nhìn thấy chi tiết, đặc biệt với hủy hàng loạt, chuyển tiền hoặc xóa dữ liệu.

### 9.2. REST endpoint quyết định (minh họa)

```java
package example.approval;

import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/approvals")
public class ApprovalDecisionController {

    private final ApprovalDecisionService decisions;

    public ApprovalDecisionController(ApprovalDecisionService decisions) {
        this.decisions = decisions;
    }

    @PostMapping("/{id}/decision")
    @PreAuthorize("isAuthenticated()")
    public ResponseEntity<ApprovalView> decide(
            @PathVariable UUID id,
            @RequestBody DecisionRequest request,
            Authentication authentication) {

        ApprovalView view = decisions.recordDecision(
            id, request, authentication
        );
        return ResponseEntity.ok(view);
    }
}
```

`ApprovalDecisionService`, `ApprovalView` và `DecisionRequest` là **kiểu ứng dụng tự xây**, không có sẵn trong Spring AI. `@PreAuthorize("isAuthenticated()")` chỉ là **cổng authentication tối thiểu**: service **bắt buộc** xác minh quyền approver theo request, tenant, action, SoD, expiry và policy. Không xem một user đăng nhập bất kỳ là được phép duyệt.

Với giao diện web dùng cookie, phải có **CSRF protection** tương ứng. Với bearer-only API, cần scope/audience và cơ chế chống replay. Mọi quyết định phải có audit và cơ chế giới hạn tần suất.

### 9.3. Định nghĩa input nhỏ

```java
package example.approval;

public enum DecisionChoice {
    APPROVE, DENY
}
```

```java
package example.approval;

public record DecisionRequest(
    DecisionChoice choice,
    String reason
) {}
```

Chỉ cho phép hai lựa chọn có định nghĩa. Không nhận `"newStatus":"APPROVED"` tự do rồi cập nhật database. Endpoint nên từ chối các status nội bộ như `REVOKED`, `EXPIRED` hoặc `SUCCEEDED` do client tự gửi.

### 9.4. MCP elicitation khác với approval authorization

Trong các phiên bản có **MCP elicitation**, server có thể yêu cầu client/người dùng cung cấp thông tin hoặc xác nhận. Điều đó **không tự tạo một approval record có tính ràng buộc bảo mật**.

Nếu dùng elicitation làm giao diện:
- Phải xác thực actor thật sự đã trả lời.
- Hiển thị chính xác tác động và quyền.
- Không để model tự giả làm approver.
- Lưu quyết định có policy version, TTL và audit.
- Recheck authorization tại backend trước side effect.

Một thông điệp `"accepted"` trong phản hồi elicitation không thay cho quyết định của policy service trừ khi hệ thống đã thiết kế và chứng minh được đường tin cậy đó.

## 10. Ghi quyết định bằng giao dịch và optimistic concurrency

Có thể có **hai người phê duyệt** mở cùng một yêu cầu: A nhấn chấp thuận còn B nhấn từ chối gần như đồng thời. Chỉ một quyết định được phép thắng.

### 10.1. Conditional update

Một cách thiết kế là dùng câu lệnh kiểu:

```sql
UPDATE approval_requests
SET approval_state = :new_state,
    decided_by = :verified_approver,
    decided_at = :now,
    row_version = row_version + 1
WHERE request_id = :request_id
  AND approval_state = 'PENDING'
  AND row_version = :expected_version
  AND expires_at > :now;
```

Đây là **SQL minh họa**; cần bảo đảm tên bảng/cột, transaction và cú pháp tương thích database thực. `:verified_approver` phải lấy từ principal được xác thực, không từ request body.

Nếu kết quả update bằng **0 hàng**:
- Một actor khác đã quyết định.
- Yêu cầu đã hết hạn.
- Policy/revision thay đổi và service đã vô hiệu hóa.
- Row version khác hoặc request không tồn tại.

Không tự retry bằng cách ghi đè quyết định trước. Trả `409 Conflict` hoặc kết quả phù hợp sau khi đọc trạng thái mới, và không tiết lộ record thuộc tenant khác.

### 10.2. Trình tự giao dịch đúng

1. Bắt đầu transaction, đọc record với version hoặc lock thích hợp.
2. Kiểm người quyết định, quyền và điều kiện theo policy.
3. Xác minh `PENDING` và thời hạn.
4. Commit chuyển trạng thái một cách conditional.
5. Ghi sự kiện audit/outbox **cùng giao dịch** khi phù hợp.
6. Sau commit mới cho worker thực thi nếu trạng thái `APPROVED`.

**Đừng gọi trực tiếp downstream side effect trong transaction kéo dài qua HTTP** nếu có thể tránh: lock DB lâu, timeout và trạng thái không rõ ràng. Sử dụng transactional outbox/job executor có idempotency, và recheck tại executor.

### 10.3. Audit trail nên append-only

Một bảng sự kiện có thể chứa:

```json
{
  "requestId": "f9c0d7e6-6f59-4c64-a090-12d13d6ec289",
  "event": "APPROVAL_DENIED",
  "actorSubject": "approver-17",
  "reasonCode": "INSUFFICIENT_BUSINESS_JUSTIFICATION",
  "previousState": "PENDING",
  "newState": "DENIED",
  "policyRevision": "policy-2026-11",
  "occurredAt": "2026-11-28T08:30:00Z"
}
```

Đây là **schema audit của ứng dụng**, không phải MCP protocol event. Tránh lưu token, raw prompt, dữ liệu khách hàng vượt nhu cầu audit hoặc nội dung tool arguments nhạy cảm. Các bản ghi quan trọng nên có cơ chế chống sửa/xóa tùy chính sách tuân thủ.

## 11. Xử lý thay đổi quyền khi đang PENDING

Giả sử yêu cầu đang `PENDING` và người duyệt bị thu hồi quyền.

### 11.1. Nếu người duyệt nhấn Approve sau khi mất quyền

Service phải **từ chối thao tác duyệt**. Có hai trường hợp cần tách:

- **Approver không còn quyền**, nhưng yêu cầu có thể giao cho người khác: giữ `PENDING` và chuyển lại hàng đợi phù hợp, nếu policy cho phép.
- **Chính sách/đối tượng khiến approval không còn hợp lệ**: chuyển `REVOKED` hoặc `EXPIRED` và yêu cầu tạo đề xuất mới.

Không chuyển `DENIED` thay approver nếu thực tế họ **không có quyền ghi một quyết định từ chối hợp lệ**. Lỗi quyền và quyết định từ chối là **hai sự kiện khác nhau**.

### 11.2. Nếu requester mất quyền

Nếu chính sách đòi requester còn quyền tại thời điểm quyết định hoặc thực thi, hệ thống có thể tự động **REVOKED** yêu cầu đang chờ. Nếu workflow còn khả năng chuyển cho một requester khác, phải có quy trình chuyển giao xác thực riêng, **không sửa trực tiếp requesterSubject** để giữ nguyên approval cũ.

### 11.3. Nếu policy thay đổi

Khi rule tăng từ một sang hai cấp duyệt:
- Không coi một phê duyệt cũ đáp ứng rule mới.
- Có thể REVOKED và yêu cầu phê duyệt lại, hoặc mô hình hóa workflow bổ sung theo chính sách được phê duyệt.
- Ghi policy revision trước/sau và lý do thay đổi.
- Recompute eligibility bằng policy engine tin cậy.

**Event-driven invalidation** hữu ích để xử lý sớm, nhưng không đủ. Event có thể chậm hoặc bị mất, nên **lần duyệt/thực thi vẫn phải recheck**.

## 12. Xử lý thay đổi quyền sau APPROVED, trước EXECUTION

Đây là tình huống TOCTOU quan trọng nhất.

```mermaid
sequenceDiagram
    actor Approver as Người phê duyệt
    participant Store as Approval Store
    participant IAM as IAM / Policy
    participant Worker as Executor
    participant Orders as Orders API

    Approver->>Store: APPROVED lúc T1
    IAM-->>Store: Event thu hồi quyền lúc T2
    Worker->>Store: Claim lúc T3
    Worker->>IAM: Recheck requester + approver + policy
    IAM-->>Worker: DENY vì quyền đã thay đổi
    Worker->>Store: REVOKED / không claim thành công
    Note over Worker,Orders: KHÔNG gửi lệnh hủy
```

Nếu quyền thay đổi **giữa recheck và gọi backend**, vẫn có race. Có thể giảm rủi ro bằng:

- Recheck ngay trước side effect, sử dụng **định danh object và version**.
- Backend kiểm permission trên cùng tài nguyên tại thời điểm commit.
- Dùng conditional update: `UPDATE orders ... WHERE status='CANCELLABLE' AND version=?`.
- Authorization snapshot hoặc authorization decision token ngắn hạn **có chữ ký, audience đúng và ràng buộc action** nếu hệ thống hỗ trợ, nhưng phải cân nhắc revocation và thời gian sống.
- Khóa/transaction trong một ranh giới cơ sở dữ liệu khi có thể.
- Với nhiều dịch vụ, dùng saga/outbox và quyền được kiểm lại ở service thực thi.

**Không thể bảo đảm atomicity xuyên tất cả hệ thống phân tán chỉ bằng một check ở MCP Server.** Backend thực thi side effect là phòng tuyến cuối.

### 12.1. Nếu hành động đã CLAIMED thì quyền bị thu hồi

Phải phân biệt:

1. **Chưa gửi request downstream:** có thể dừng và ghi `REVOKED`/`FAILED` thích hợp.
2. **Đang gửi/running:** cố cancel theo contract nếu được hỗ trợ; không hứa sẽ dừng.
3. **Downstream đã commit:** ghi kết quả thực `SUCCEEDED` và xử lý compensation/reversal theo nghiệp vụ nếu được phép.
4. **Mất response:** ghi `UNKNOWN`, dùng idempotency/reference để đối soát.

Việc đổi state approval không thể **quay ngược thời gian** và xóa một side effect đã commit. Audit cần lưu thứ tự sự kiện.

## 13. Claim thực thi một lần và idempotency

Một approval có thể bị executor đọc hai lần do retry queue, service restart, HTTP timeout hoặc hai worker chạy song song. Để tránh chạy trùng:

### 13.1. Atomic claim

```sql
UPDATE approval_requests
SET execution_state = 'CLAIMED',
    claimed_at = :now,
    claimed_by = :worker_id,
    row_version = row_version + 1
WHERE request_id = :request_id
  AND approval_state = 'APPROVED'
  AND execution_state = 'NOT_STARTED'
  AND expires_at > :now
  AND row_version = :expected_version;
```

**Điều kiện SQL là tầng chống chạy trùng**, nhưng không thay được **recheck authorization và policy**. Tốt nhất kiểm tra trong transaction/boundary phù hợp rồi conditional claim. Nếu quyền bị thu hồi đồng thời, phải có cơ chế ngăn executor gọi API sau khi invalidation đã được biết, và backend cũng kiểm điều kiện.

### 13.2. Idempotency key

Có thể tạo một key nghiệp vụ duy nhất cho **một action được phê duyệt**:

```text
idempotencyKey = "approved-cancel:" + requestId
```

Đây là **một cách đặt tên minh họa**. Nếu backend có giới hạn chiều dài, format hoặc yêu cầu bảo mật, thiết kế key theo hợp đồng. Backend phải **thực sự hỗ trợ idempotency**: cùng key và cùng action trả lại kết quả nhất quán, không tạo side effect lần hai.

**Không dùng `traceId` làm idempotency key** trừ khi có hợp đồng bảo đảm tính duy nhất và ràng buộc đúng một nghiệp vụ. Trace ID phục vụ quan sát, còn idempotency key phục vụ chống lặp.

### 13.3. Trạng thái UNKNOWN khi timeout

Nếu request `cancel_order` timeout, ba khả năng:
- Backend chưa nhận.
- Backend nhận nhưng chưa xử lý.
- Backend đã commit nhưng response bị mất.

Không thể suy ra `FAILED` từ timeout. Ghi `UNKNOWN`, tra cứu trạng thái theo idempotency key hoặc reference; chỉ chuyển `SUCCEEDED`/`FAILED` khi có bằng chứng.

## 14. Mô hình ApprovalGate trong Spring Boot

Phần này là **khung kiến trúc**, tách quyền khỏi tool adapter.

### 14.1. Interface chính sách

```java
package example.approval;

public interface ToolActionPolicy {

    void requireCanPropose(VerifiedCaller requester,
                           ProposedAction action);

    void requireCanDecide(VerifiedCaller approver,
                          ApprovalRecord request,
                          DecisionChoice choice);

    void requireCanExecute(VerifiedCaller executorIdentity,
                           ApprovalRecord request);

    String currentPolicyRevision();
}
```

`VerifiedCaller`, `ProposedAction`, `ApprovalRecord` là các **kiểu domain do ứng dụng định nghĩa** và cần triển khai ở dự án. Chúng phải lấy principal/scopes/tenant **từ cơ chế xác thực đã được xác minh**; không từ tool arguments.

`requireCanExecute` có thể cần kiểm requester và approver được lưu, scope hiện tại, thuộc tính của đối tượng, tenant, policy mới và danh tính executor. Nó không chỉ kiểm quyền của tài khoản worker.

### 14.2. Service đề xuất

```java
package example.approval;

import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class ApprovalGate {

    private final ToolActionPolicy policy;
    private final ApprovalRepository repository;
    private final TrustedCallerResolver callers;
    private final ActionCanonicalizer canonicalizer;

    public ApprovalGate(
            ToolActionPolicy policy,
            ApprovalRepository repository,
            TrustedCallerResolver callers,
            ActionCanonicalizer canonicalizer) {
        this.policy = policy;
        this.repository = repository;
        this.callers = callers;
        this.canonicalizer = canonicalizer;
    }

    public ProposalReceipt proposeCancellation(String orderId) {
        VerifiedCaller requester = callers.requireAuthenticated();

        ProposedAction action =
            ProposedAction.cancelOrder(
                requester.tenantId(), orderId
            );

        policy.requireCanPropose(requester, action);

        String digest = canonicalizer.digest(action);
        ApprovalRecord request = ApprovalRecord.pending(
            UUID.randomUUID(),
            requester,
            action,
            digest,
            policy.currentPolicyRevision()
        );

        repository.insert(request);
        return new ProposalReceipt(
            request.id().toString(),
            "PENDING",
            "Chưa hủy đơn; chờ người có quyền quyết định"
        );
    }
}
```

`ApprovalRepository`, `TrustedCallerResolver`, `ActionCanonicalizer`, `ProposedAction`, `ApprovalRecord` và `ProposalReceipt` là **thành phần giả định do ứng dụng cung cấp**. Không được coi đây là một ví dụ Spring AI hoàn chỉnh có thể biên dịch mà không bổ sung các lớp đó.

Quan trọng: phương thức `proposeCancellation` **chỉ tạo yêu cầu**, không gọi Orders API. Tên và thông điệp phải trung thực để người dùng không nhầm `PENDING` với hành động đã hoàn tất.

### 14.3. Method @Tool chỉ đề xuất

```java
package example.approval;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderApprovalTools {

    private final ApprovalGate gate;

    public OrderApprovalTools(ApprovalGate gate) {
        this.gate = gate;
    }

    @Tool(
        name = "propose_order_cancellation",
        description = "Đề xuất hủy đơn hàng; KHÔNG hủy ngay"
    )
    public ProposalReceipt propose(
        @ToolParam(description = "Mã đơn dạng DH-1001")
        String orderId
    ) {
        return gate.proposeCancellation(orderId);
    }
}
```

Phương thức được đánh dấu `@Tool` có thể được đăng ký với Spring AI `MethodToolCallbackProvider`/MCP Server adapter **theo phiên bản hỗ trợ**. **Không tự đăng ký một tool `cancel_order_now` trực tiếp truy cập database** nếu policy yêu cầu phê duyệt.

Một ứng dụng có thể không công bố tool thực thi cho mô hình: worker/backend nhận sự kiện approval hợp lệ và thực thi sau recheck. Đây thường là lựa chọn đơn giản hơn để giảm nguy cơ tool calling vượt ranh giới phê duyệt.

### 14.4. Nếu bắt buộc có tool thực thi

Một số sản phẩm muốn host gọi `execute_approved_action` sau khi người dùng thấy `APPROVED`. Khi đó:
- Model chỉ gửi `approvalRequestId`.
- MCP Server tải **payload bất biến** đã được phê duyệt từ DB.
- Kiểm principal/tenant, server/tool identity, TTL, approval, authorization và object state.
- Claim một lần và dùng idempotency key.
- **Không chấp nhận tham số thay thế `orderId` hoặc `amount` từ model**.
- Không cho `approvalRequestId` trở thành bearer token truy cập mọi action.

**Điểm thực thi cuối cùng phải nằm ở backend** dù tool callback của host có filter/prompt guardrail.

## 15. Phân biệt ToolContext và approval evidence

`ChatClient` có thể cấp ngữ cảnh bằng API như:

```java
String reply = chatClient.prompt()
    .user("Đề xuất hủy đơn DH-1001")
    .toolContext(java.util.Map.of(
        "traceId", "req-8c2b4e1f",
        "locale", "vi-VN"
    ))
    .call()
    .content();
```

`ToolContext` là ngữ cảnh ở host; nó không tự trở thành metadata của MCP Server. Khi adapter hỗ trợ chuyển sang `params._meta`, chỉ chuyển các khóa đã được cho phép (ví dụ trace/locale), **không chuyển access token, role, principal object hoặc một cờ `approved=true`**.

Những giá trị sau **không phải bằng chứng phê duyệt**:

```json
{
  "approvalId": "e5dc3f5d-f4dd-4ff3-9a47-feb9c8196af2",
  "isApproved": true,
  "approvedBy": "manager",
  "tenantId": "tenant-a"
}
```

Một client có thể tự tạo JSON như trên. Server phải lấy trạng thái approval từ database tin cậy, xác minh actor và đối tượng, sau đó kiểm quyền hiện tại.

**MCP RequestContext/transport context** có thể cho adapter truy cập principal được xác thực theo SDK, nhưng cách truyền qua thread/async phải được kiểm thử. Không tự coi `_meta["userId"]` do caller khai là identity.

## 16. Chọn MCP tool nào được phép hiển thị cho ChatClient

Tập tool cung cấp cho model là **lớp giảm bề mặt tấn công**, không phải authorization hoàn chỉnh.

### 16.1. Ví dụ đăng ký tool callbacks

```java
package example.host;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatClient assistant(
            ChatClient.Builder builder,
            ToolCallbackProvider approvedToolCallbacks) {

        return builder
            .defaultSystem(
                "Chỉ đề xuất hành động nhạy cảm qua tool phù hợp. "
                + "Không khẳng định thành công khi còn chờ phê duyệt."
            )
            .defaultToolCallbacks(approvedToolCallbacks)
            .build();
    }
}
```

Ví dụ giả định provider đã được host **chọn đúng tools** và dependency có `defaultToolCallbacks(...)`. Một số dòng Spring AI có API khác như `defaultTools(...)`; không ghép các API từ những thế hệ khác nhau.

Nếu dùng `McpToolFilter` để chỉ công bố `propose_order_cancellation`, **vẫn phải bảo vệ `cancel_order` trực tiếp tại MCP Server nếu endpoint đó tồn tại**. MCP Client khác có thể tự gọi `tools/call` mà không đi qua filter của host.

### 16.2. Từ chối phải được phản ánh trong hội thoại

Khi yêu cầu bị `DENIED`, `REVOKED` hoặc `EXPIRED`, `ChatClient` không nên “thử lại bằng một tool khác” để làm người dùng hài lòng. Host nên nhận trạng thái chuẩn hóa và trả lời:

- `PENDING`: “Yêu cầu đang chờ phê duyệt; đơn hàng **chưa bị hủy**.”
- `APPROVED` nhưng `NOT_STARTED`: “Đã được chấp thuận, **chưa xác nhận đã hủy**.”
- `DENIED`: “Yêu cầu bị từ chối; không có thao tác hủy nào được thực thi.”
- `REVOKED`: “Quyền hoặc điều kiện đã thay đổi, phê duyệt cũ không còn hợp lệ.”
- `EXPIRED`: “Yêu cầu hết hạn; cần tạo đề xuất mới.”
- `UNKNOWN`: “Chưa xác minh được kết quả; hệ thống đang đối soát.”
- `SUCCEEDED`: “Backend đã xác nhận hủy thành công.”

Chỉ dùng câu cuối khi có bằng chứng từ **hệ thống nghiệp vụ**, không chỉ vì model tự kết luận.

## 17. Phê duyệt có nhiều cấp, tách nhiệm vụ và từ chối có lý do

### 17.1. Separation of duties (SoD)

Với hành động rủi ro cao, policy có thể yêu cầu:
- Người đề nghị không được tự phê duyệt.
- Người phê duyệt không phải là người hưởng lợi từ giao dịch.
- Hai người độc lập với role khác nhau phải cùng duyệt.
- Duyệt cấp hai chỉ diễn ra sau khi cấp một hợp lệ.
- Mỗi approver phải còn quyền tại thời điểm quyết định.

**Không áp `approvedByA || approvedByB` khi policy yêu cầu cả hai**. Cần workflow/record cho từng bước duyệt và khả năng từ chối ở bất kỳ bước nào.

### 17.2. Từ chối khác với mất quyền

| Tình huống | Ghi nhận đúng |
|---|---|
| Approver có quyền chọn “Từ chối” | `DENIED` với actor/lý do |
| Approver không có quyền nhấn nút | `ACCESS_DENIED` cho request HTTP, không giả quyết định |
| Rule thay đổi và yêu cầu không còn hợp lệ | `REVOKED` với policy event |
| Quá deadline | `EXPIRED` với timestamp |
| Người đề nghị rút yêu cầu | Có thể bổ sung `WITHDRAWN` ở workflow phù hợp, không gọi là từ chối |
| Backend hủy thất bại sau approval | `FAILED` ở execution, approval audit vẫn giữ |

Tách các trường hợp giúp vận hành, báo cáo và điều tra sự cố chính xác. Đừng gộp mọi lỗi vào trạng thái `DENIED`.

### 17.3. Lý do từ chối không làm lộ dữ liệu

Một approver có thể ghi lý do nghiệp vụ ngắn như “Không đáp ứng điều kiện hủy”. Không trả cho người dùng khác thông tin nội bộ như phân loại rủi ro, dữ liệu thanh toán, danh tính nhạy cảm hoặc chi tiết gian lận không được phép. Lưu reason code chuẩn và narrative đã được kiểm soát.

## 18. Permission change events và cơ chế invalidation

Hệ thống IAM/policy engine có thể phát sự kiện:

```json
{
  "eventType": "PERMISSION_REVOKED",
  "subject": "user-123",
  "tenant": "tenant-a",
  "permission": "orders.cancel",
  "policyRevision": "policy-2026-11-r4",
  "occurredAt": "2026-11-28T08:40:00Z"
}
```

Đây là **schema sự kiện nội bộ minh họa**, không phải MCP notification. Backend có thể tìm các approval `PENDING`/`APPROVED` liên quan và vô hiệu hóa sớm.

### 18.1. Không chỉ dựa vào event

Event có thể:
- Đến chậm.
- Trùng lặp.
- Đến sai thứ tự.
- Bị mất tạm thời khi broker gặp sự cố.

Vì vậy:
- Consumer phải idempotent.
- Lưu event ID/revision và chỉ áp dụng thay đổi có nghĩa.
- Tự động invalidate khi dữ liệu tin cậy cho thấy điều kiện không còn hợp lệ.
- **Mọi attempt approve/claim vẫn phải recheck policy trực tiếp**.
- Nếu policy service không sẵn sàng, theo độ nhạy có thể **fail closed**.

### 18.2. Chiến lược phân vùng invalidation

Một event thu hồi quyền của user A không nên tự động vô hiệu tất cả approval của tenant nếu policy không yêu cầu. Cần index theo principal, tenant, action, target và policy rule. Đồng thời không nên chỉ tìm theo user khi quyền bị thu hồi theo **nhóm hoặc tổ chức**: engine phải tính các request bị ảnh hưởng từ cấu trúc policy thực.

### 18.3. Không hồi sinh approval sau khi quyền được cấp lại

Một request `REVOKED` do quyền mất **không tự chuyển lại `APPROVED`** khi người dùng được cấp quyền trở lại. Tạo đề xuất mới hoặc chạy quy trình phê duyệt lại. Điều này tránh lợi dụng trạng thái cũ có tham số/đối tượng đã thay đổi.

## 19. HTTP, MCP transport và bảo mật OAuth

### 19.1. AuthN/AuthZ cho Streamable HTTP

Khi MCP Server dùng HTTP:
- Dùng HTTPS/TLS và xác thực client phù hợp với môi trường.
- Kiểm access token đúng issuer, audience, expiry và scopes.
- Không nhận token dành cho downstream API như token của MCP Server.
- Không chuyển nguyên access token MCP sang API khác (**token passthrough**).
- Kiểm quyền trên từng `tools/call`, `resources/read` hoặc `prompts/get` có dữ liệu nhạy cảm.
- Không coi `Mcp-Session-Id`, `ToolContext` hoặc `_meta` là credential.
- Khi có trình duyệt/cookie, bảo vệ CSRF và Origin theo thiết kế; CORS không thay auth.
- Khi thực hiện action downstream, dùng token đúng audience/delegation hoặc service credential được phê duyệt.

**Approval không làm một token hết hạn trở nên hợp lệ.** Nếu quyền OAuth bị thu hồi giữa lúc pending, executor cần quyền thực hiện phù hợp **tại lúc thực thi** và không “fallback” sang token admin để ép hành động thành công.

### 19.2. Với stdio

`stdio` chạy process cục bộ không tự có OAuth bearer như HTTP, nhưng vẫn cần:
- Kiểm soát executable và quyền hệ điều hành.
- Không cho model thay command, path hay tham số khởi chạy process tùy ý.
- Cấp secret tối thiểu cho child process.
- Đảm bảo tool handler vẫn kiểm **approval và quyền nghiệp vụ**, không tin rằng mọi lời gọi qua stdio đều an toàn.
- Không log credential ra stdout làm hỏng MCP JSON-RPC.

### 19.3. MCP Tasks và long-running actions

Nếu dùng **MCP Tasks** hoặc job queue để chạy tác vụ dài, approval có thể xảy ra trước khi Task được tạo hoặc khi Task đang chờ. Khi đó:
- Gắn task/job với approval và principal theo cơ chế tin cậy.
- Không dùng Task ID như bearer token cấp quyền.
- Recheck quyền trước side effect thật, kể cả khi job được tạo lúc quyền còn hợp lệ.
- Không coi `tasks/cancel` là bảo đảm rollback.
- Phân biệt approval expiry và Task result retention/TTL.

**Không mặc định Spring AI hoặc MCP Java SDK hiện có hỗ trợ Tasks end-to-end**. Bắt buộc kiểm tra phiên bản và capability; phần quản lý approval của bài này vẫn có thể vận hành trên job queue ứng dụng riêng.

## 20. Ma trận kiểm thử: thay đổi quyền, từ chối và điều kiện chạy

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| AP01 | Người dùng hợp lệ đề xuất hủy đơn được phép | Tạo `PENDING`, chưa có side effect |
| AP02 | Requester không có quyền đề xuất | Từ chối trước khi tạo approval |
| AP03 | Approver đủ quyền duyệt request còn hạn | `APPROVED`, lưu actor và thời điểm |
| AP04 | Approver từ chối | `DENIED`, không chạy lệnh hủy |
| AP05 | Approver không được phép nhưng bấm Deny | HTTP/access error, **không ghi DENIED giả** |
| AP06 | Requester mất quyền khi đang `PENDING` | Invalidate/`REVOKED` theo policy |
| AP07 | Approver mất quyền trước lúc nhấn Approve | Không thể duyệt; chuyển hàng đợi hoặc revoke đúng policy |
| AP08 | Policy revision thay khi request chờ | Re-evaluate, không chấp nhận approval cũ mù quáng |
| AP09 | Permission bị thu hồi sau `APPROVED`, trước claim | **Không thực thi**, `REVOKED` hoặc equivalent |
| AP10 | Permission đổi sau claim nhưng trước side effect | Backend/gate chặn nếu chưa commit, ghi audit |
| AP11 | Permission bị thu hồi sau khi backend đã commit | Ghi outcome thật, compensation theo policy, không nói tự rollback |
| AP12 | Approval hết hạn trước quyết định | `EXPIRED`, Approve không còn hợp lệ |
| AP13 | Approval hết hạn trước claim | Không chạy; không tự gia hạn |
| AP14 | Đổi `orderId` sau khi duyệt | Digest mismatch; từ chối |
| AP15 | Đổi số tiền hoặc tenant sau khi duyệt | Không dùng approval cũ |
| AP16 | Đổi MCP server/tool gốc | Từ chối alias/source mismatch |
| AP17 | Dùng approvalId của user A bởi user B | Từ chối, không lộ record |
| AP18 | Dùng approvalId lần thứ hai | Không chạy lại side effect |
| AP19 | Hai approvers đồng thời Approve/Deny | Conditional update; chỉ một quyết định thắng |
| AP20 | Hai executors claim đồng thời | Chỉ một claim thành công |
| AP21 | Queue message được giao lặp | Idempotency tránh thực thi trùng |
| AP22 | Backend timeout sau claim | `UNKNOWN`, đối soát trước retry |
| AP23 | Backend trả lỗi nghiệp vụ xác nhận | `FAILED`, approval audit giữ nguyên |
| AP24 | Backend xác nhận đã hủy | `SUCCEEDED`, trả đúng kết quả |
| AP25 | Policy service không sẵn sàng lúc claim | Fail closed / retry có giới hạn, không tự chạy |
| AP26 | Event thu hồi quyền đến chậm | Recheck trực tiếp vẫn chặn |
| AP27 | Event thu hồi quyền đến trùng | Consumer idempotent, không đổi state sai |
| AP28 | Quyền được cấp lại sau `REVOKED` | Không hồi sinh approval cũ |
| AP29 | Yêu cầu hai cấp duyệt nhưng chỉ có một | Không cho phép thực thi |
| AP30 | Requester tự duyệt khi SoD cấm | Từ chối |
| AP31 | Model gửi `approved=true` trong tool arguments | Không được dùng làm approval |
| AP32 | MCP `_meta` chứa `role=admin` | Không thay đổi quyết định quyền |
| AP33 | Tool callback host bị bypass | MCP Server vẫn bảo vệ đường thực thi |
| AP34 | Token sai audience/scope | Chặn ở HTTP security hoặc backend |
| AP35 | Tool name collision khiến chọn nhầm server | Không thực thi bằng approval của server khác |
| AP36 | Approval chứa dữ liệu nhạy cảm | UI/log lọc theo quyền, không rò rỉ |
| AP37 | User rút request đang chờ | Xử lý `WITHDRAWN` riêng nếu có policy |
| AP38 | API phê duyệt bị CSRF/replay | Reject hoặc idempotent theo cơ chế security |
| AP39 | MCP stdio process chết giữa chừng | Không giả thành công, recovery có kiểm soát |
| AP40 | Nâng cấp Spring AI/MCP SDK | Guard backend và contract tests vẫn PASS |

### 20.1. Unit test state transitions

```java
package example.approval;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ApprovalTransitionsTest {

    @Test
    void onlyPendingCanBeDecided() {
        assertTrue(
            ApprovalTransitions.canDecide(ApprovalState.PENDING)
        );
        assertFalse(
            ApprovalTransitions.canDecide(ApprovalState.DENIED)
        );
        assertFalse(
            ApprovalTransitions.canDecide(ApprovalState.REVOKED)
        );
        assertFalse(
            ApprovalTransitions.canDecide(ApprovalState.EXPIRED)
        );
    }

    @Test
    void approvedWithoutClaimCanRequestExecution() {
        assertTrue(ApprovalTransitions.canRequestExecution(
            ApprovalState.APPROVED, ExecutionState.NOT_STARTED
        ));
        assertFalse(ApprovalTransitions.canRequestExecution(
            ApprovalState.APPROVED, ExecutionState.CLAIMED
        ));
        assertFalse(ApprovalTransitions.canRequestExecution(
            ApprovalState.PENDING, ExecutionState.NOT_STARTED
        ));
    }
}
```

Test này chỉ kiểm **logic trạng thái thuần Java**, không chứng minh policy, transaction, principal hay backend idempotency. Cần integration tests ở các tầng còn lại.

### 20.2. Integration test phân quyền

Một bộ test có Spring Security/DB thật hoặc môi trường giả lập phải:
1. Đăng nhập requester A và approver B bằng identity hợp lệ.
2. Tạo đề xuất hủy `DH-1001`; kiểm trạng thái `PENDING`.
3. Thu hồi quyền `orders.cancel` của A hoặc quyền duyệt của B.
4. Gọi endpoint approve và/hoặc executor claim; xác nhận không có lệnh hủy được gửi.
5. Test với một approval mới được cấp đúng quyền để chứng minh đường success không bị chặn nhầm.
6. Kiểm quyền sở hữu và tenant trên mọi endpoint approve, deny, read/status, execute.
7. Không chỉ mock `Authentication`: với HTTP JWT, cần kiểm riêng decoder/issuer/audience và authorization service.
8. Dùng spy/mock Orders API đếm số lần side effect; phải bằng 0 ở các case từ chối.
9. Với case trùng request, số lần side effect phải **không vượt 1** theo idempotency contract.
10. Ghi event audit đúng actor, policy version và reason code.

### 20.3. Test thời gian và concurrency

Các race cần thử:
- Hai quyết định đồng thời ở cùng row version.
- Approver được revoke **ngay sau khi form mở**.
- Policy đổi giữa Gate B và Gate C.
- Backend order status đổi giữa check và commit.
- Queue giao lặp khi worker vừa crash.
- Approval expiry đúng ranh giới thời gian.
- Response từ downstream mất sau khi commit.

Đừng test bằng cách giả định `Thread.sleep` một khoảng nhỏ sẽ chắc chắn tạo race. Dùng barrier, fake clock, database transaction tests và controllable test doubles để kiểm chính xác interleaving.

## 21. Quan sát, audit và xử lý sự cố

### 21.1. Những gì nên theo dõi

- Số yêu cầu mới: `PENDING` theo action, tenant và mức độ rủi ro.
- Tỷ lệ `APPROVED`, `DENIED`, `REVOKED`, `EXPIRED`.
- Thời gian từ tạo request đến quyết định.
- Số lần từ chối do quyền thay đổi tại Gate B/Gate C.
- Số lần digest mismatch, approval replay, double claim.
- Số action `SUCCEEDED`, `FAILED`, `UNKNOWN`.
- Độ trễ backend, tỉ lệ timeout và số lần đối soát.
- Số sự kiện policy revocation và thời gian xử lý invalidation.
- Tỷ lệ từ chối của server vì OAuth scope/audience.
- Số quyết định cần escalation/hai cấp duyệt.

**Đừng chỉ theo dõi tỉ lệ approval.** Một hệ thống phê duyệt nhanh nhưng bị bypass hoặc chạy side effect sau quyền bị thu hồi là không đạt yêu cầu.

### 21.2. Mẫu audit an toàn

```json
{
  "eventId": "audit-6cdd2bd9",
  "approvalId": "f9c0d7e6-6f59-4c64-a090-12d13d6ec289",
  "traceId": "req-8c2b4e1f",
  "action": "cancel_order",
  "serverKey": "orders-mcp",
  "actorType": "APPROVER",
  "actorRef": "pseudonymous-approver-17",
  "fromState": "PENDING",
  "toState": "APPROVED",
  "policyRevision": "policy-2026-11",
  "reasonCode": "APPROVED_BY_AUTHORIZED_ACTOR",
  "recordedAt": "2026-11-28T08:50:00Z"
}
```

Không lưu raw OAuth token, private key, toàn bộ hội thoại, thông tin thanh toán hoặc arguments không cần thiết. Có thể lưu action digest và một bản snapshot đã che/giới hạn theo chính sách retention để chứng minh quyết định đã gắn đúng nội dung.

### 21.3. Runbook khi phát hiện thực thi trái quyền

1. Khóa/cắt đường thực thi công cụ bị ảnh hưởng bằng policy/feature flag.
2. Ngừng worker mới claim các hành động có rủi ro.
3. Phân biệt action đã commit, đang chạy và trạng thái chưa xác minh.
4. Thu hồi credential nếu có dấu hiệu lộ hoặc dùng sai; không phát tán token trong báo cáo.
5. Đối soát từng `approvalId` với `idempotencyKey` và backend transaction.
6. Đánh giá khả năng compensation và ảnh hưởng tới người dùng.
7. Sửa policy, callback adapter, state transitions hoặc concurrency logic.
8. Bổ sung negative tests về quyền thay đổi và approval replay.
9. Chỉ bật lại khi backend gate và audit chứng minh an toàn.

Đừng chỉ “đặt prompt nghiêm hơn” rồi coi sự cố đã được khắc phục.

## 22. Bài thực hành: hủy đơn hàng có phê duyệt và thu hồi quyền

**Bối cảnh:** Một ứng dụng Spring AI dùng `ChatClient` gọi MCP Server `orders-mcp`. Tool `propose_order_cancellation` cho phép đề xuất hủy đơn; người quản lý duyệt trên UI; worker thực thi qua Orders API sau khi kiểm tra quyền.

**Nhiệm vụ:**

1. Tạo hai enums `ApprovalState` và `ExecutionState`, giải thích vì sao chúng độc lập.
2. Định nghĩa record chứa request ID, requester, tenant, server/tool, target, digest, policy revision và TTL.
3. Tạo `ApprovalGate` cho phép model **chỉ đề xuất**, không hủy trực tiếp.
4. Viết API approve/deny có xác thực và kiểm tra approver, SoD, tenant, deadline.
5. Dùng conditional update/optimistic locking để hai người không thể ghi quyết định trái nhau.
6. Tính digest trên payload canonical; đổi `orderId` hoặc số tiền thì approval cũ bị từ chối.
7. Tạo worker dùng atomic claim và recheck quyền requester/approver khi bắt đầu action.
8. Bổ sung object-level authorization tại Orders API và idempotency key cho lệnh hủy.
9. Ghi audit sự kiện `PENDING`, `APPROVED`, `DENIED`, `REVOKED`, `EXPIRED` và kết quả backend.
10. Mô phỏng quyền người yêu cầu bị thu hồi lúc `PENDING`; không còn được approve/execute trái policy.
11. Mô phỏng quyền người phê duyệt bị thu hồi sau `APPROVED`; Gate C từ chối nếu policy yêu cầu.
12. Mô phỏng đơn hàng đã giao trước lúc thực thi; backend không hủy sai trạng thái.
13. Tạo hai worker claim đồng thời và gửi queue message hai lần; đảm bảo không có side effect trùng.
14. Giả lập timeout Orders API sau commit; dùng `UNKNOWN` và đối soát bằng idempotency.
15. Thử model tự viết `approved=true` hoặc dùng approval ID của người khác; MCP Server phải từ chối.
16. Kiểm tra mô hình chỉ được cấp tool phù hợp, nhưng server vẫn tự bảo vệ nếu caller bypass `ChatClient`.
17. Thử OAuth token hết hạn/sai audience/scope với HTTP transport; không tự chuyển token qua `_meta`.
18. Ghi lại kết quả ma trận `AP01–AP40`, policy revision, times và số side effects thực tế.

**Tiêu chí hoàn thành:** khi quyền không còn hợp lệ, **không có hành động mới được thực thi**; `DENIED`/`REVOKED`/`EXPIRED` được ghi đúng nguyên nhân; approval không dùng lại cho action khác; một thao tác chỉ được claim một lần; kết quả `UNKNOWN` không bị báo thành công; quyền được kiểm cả ở approval service và backend.

## 23. Tổng kết và checklist triển khai

### Checklist

- [ ] Đã phân biệt authentication, authorization, approval, consent và confirmation.
- [ ] Có state machine `PENDING/APPROVED/DENIED/REVOKED/EXPIRED` rõ ràng.
- [ ] Lưu execution state độc lập `NOT_STARTED/CLAIMED/SUCCEEDED/FAILED/UNKNOWN`.
- [ ] Mỗi phê duyệt gắn đúng requester, approver, tenant, server, tool, target và action digest.
- [ ] Có TTL và policy revision; không tự gia hạn hoặc hồi sinh approval cũ.
- [ ] Model chỉ **đề xuất** hoặc gửi tham chiếu, không phải người phê duyệt.
- [ ] UI/API quyết định có authentication, authorization và CSRF/anti-replay phù hợp.
- [ ] Có SoD/two-person rule cho hành động cần nhiều cấp phê duyệt.
- [ ] Đã recheck quyền tại Gate A, B và C; không chỉ kiểm lúc tạo request.
- [ ] Backend kiểm object ownership và điều kiện nghiệp vụ ở lúc commit.
- [ ] Từ chối không hợp lệ của approver không bị ghi thành `DENIED` giả.
- [ ] Thay đổi quyền dẫn tới invalidation/fail closed theo policy.
- [ ] Approval ID không phải credential, không cấp quyền cho bất kỳ action nào khác.
- [ ] Conditional updates/atomic claim ngăn race và double execution.
- [ ] Có idempotency và quy trình đối soát timeout/`UNKNOWN`.
- [ ] Tool callback filter không thay server-side authorization.
- [ ] Không gửi bearer token, role hoặc principal object qua `ToolContext`/`_meta`.
- [ ] Không coi MCP elicitation hoặc Tasks là cơ chế approval nghiệp vụ mặc định.
- [ ] Có audit sự kiện và quyền đọc log theo nguyên tắc tối thiểu.
- [ ] Các ca negative tests về đổi quyền, replay, race và cross-tenant đều đạt.

### Ghi nhớ

- **`APPROVED` không phải quyền vĩnh viễn và không đồng nghĩa `SUCCEEDED`.**
- **`DENIED` là quyết định từ chối hợp lệ; `REVOKED` là approval mất hiệu lực; `EXPIRED` là quá hạn.** Không gộp ba trạng thái.
- **Quyền có thể thay đổi sau khi đề xuất hoặc phê duyệt**, vì vậy phải kiểm lại ngay trước side effect và tại backend.
- **Approval phải ràng buộc với chính xác nội dung hành động**, không chỉ với một mã request mà model có thể gửi.
- **Tách approval decision với execution outcome**, dùng atomic claim, idempotency và audit để tránh chạy trùng.
- **LLM, ChatClient, MCP ToolCallback và MCP _meta không thay thế authority của ứng dụng.** MCP Server/backend phải thực thi policy cho mỗi lời gọi.
- **Một lời gọi bị timeout có thể đã hoàn thành**, nên xử lý bằng trạng thái `UNKNOWN` và đối soát, không retry mù quáng.
- Khi policy hoặc quyền không thể xác minh, **fail closed** thay vì thực thi theo một approval cũ.

**Câu hỏi tự kiểm tra:** Một quản lý đã duyệt việc hủy `DH-1001`. Trước khi worker chạy, tài khoản người yêu cầu mất `orders.cancel` và đơn được chuyển sang trạng thái đã giao. Worker vẫn thấy `approvalState=APPROVED`. Có được gọi `cancel_order` không? **Không.** Phải kiểm quyền hiện tại và trạng thái đơn, sau đó đánh dấu approval không còn hợp lệ hoặc ghi lý do bị chặn theo chính sách. Chỉ tiếp tục khi có một **đề xuất mới hợp lệ** và quy trình phê duyệt tương ứng, không sửa record cũ để vượt qua điều kiện.

## 24. Tài liệu tham khảo để đối chiếu khi triển khai

Những nguồn dưới đây giúp triển khai đúng bộ phiên bản và ngữ cảnh bảo mật; **không phải bằng chứng rằng một API approval được Spring AI cung cấp sẵn**:

- **Spring AI Tool Calling:** mô hình `@Tool`, `ToolCallback`, `ToolCallbackProvider` và `ChatClient`; cần đối chiếu đúng version. https://docs.spring.io/spring-ai/reference/api/tools.html
- **Spring AI MCP Client/Server:** cấu hình transport, tích hợp tool callbacks, resources/prompts và xử lý kết nối. https://docs.spring.io/spring-ai/reference/api/mcp/
- **Model Context Protocol Specification:** các phương thức `tools/list`, `tools/call`, security, elicitation và Tasks tùy phiên bản. https://modelcontextprotocol.io/specification
- **Spring Security Reference:** authentication, method security, OAuth2 resource server và authorization. https://docs.spring.io/spring-security/reference/
- **OWASP Authorization Cheat Sheet:** kiểm quyền theo từng request, deny by default và đối tượng được bảo vệ. https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- **OWASP Transaction Authorization Cheat Sheet:** phân tích phê duyệt hành động, ràng buộc giao dịch, chống thay đổi nội dung và bypass. https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html

**Nguyên tắc cuối:** hệ thống kiểm soát hành động an toàn không chỉ hỏi **“đã được duyệt chưa?”** mà còn hỏi **“ai duyệt, duyệt đúng việc gì, quyền còn hiệu lực không, đối tượng có còn ở trạng thái cho phép không, và hành động đã thực thi lần nào chưa?”**.
