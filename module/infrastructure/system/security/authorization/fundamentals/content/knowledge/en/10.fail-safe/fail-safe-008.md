# Response an toàn khi bị deny — Phản hồi từ chối mà không làm lộ thông tin

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, phân quyền trả lời câu hỏi **subject** có được thực hiện **action** trên **resource**, trong **context** hiện tại hay không. Khi kết quả không cho phép, hệ thống không chỉ cần *chặn thao tác* mà còn phải trả về một **response an toàn**: đúng ngữ nghĩa, không tiết lộ dữ liệu hoặc cơ chế bảo vệ, không tạo tác dụng phụ nghiệp vụ và đủ thông tin để vận hành, kiểm toán phía server.

Chủ đề này thuộc chương **Fail-safe**. Mục tiêu không phải lúc nào cũng trả cùng một mã lỗi, mà là bảo đảm **mọi đường xử lý từ chối hoặc không xác định đều kết thúc ở trạng thái không cấp quyền**, trong khi client nhận một thông báo nhất quán, vừa đủ để tiếp tục sử dụng ứng dụng.

## 1. Response an toàn khi bị deny nghĩa là gì?

Giả sử Bob gọi `GET /documents/doc_17` nhưng chỉ Alice mới được xem tài liệu. Một phản hồi an toàn phải đáp ứng các điều kiện cơ bản:

1. **Không trả nội dung tài liệu** hoặc metadata mà Bob không có quyền xem.
2. **Không thực hiện hành động bảo vệ**: với các API ghi, không cập nhật tài liệu, cấp ACL, gửi dữ liệu ra ngoài hoặc thực hiện thanh toán.
3. **Không cung cấp thông tin nhạy cảm qua lỗi**, ví dụ “Tài liệu doc_17 của Alice thuộc phòng M&A, chỉ admin mới đọc được”.
4. **Trả mã trạng thái, cấu trúc và thông điệp theo hợp đồng API** mà client có thể xử lý; không cố che giấu lỗi bằng `200 OK` kèm dữ liệu giả.
5. **Ghi audit thích hợp tại server** để xác định actor, action, resource, policy và nguyên nhân nội bộ, mà không đưa toàn bộ thông tin đó ra bên ngoài.

Điểm cốt lõi:

> **Deny an toàn = không thực thi hành động + không tiết lộ thông tin trái quyền + phản hồi nhất quán + kiểm toán được.**

Một phản hồi `403` kèm nội dung tài liệu trong JSON vẫn là lỗ hổng; ngược lại, API trả `404` để che giấu đối tượng nhưng vẫn gửi email chia sẻ hoặc thực hiện ghi trong DB cũng không an toàn.

## 2. Phân biệt xác thực, phân quyền và lỗi phụ thuộc

Hệ thống phải phân biệt các tình huống, vì cách xử lý phù hợp có thể khác nhau:

| Tình huống | Ví dụ | Kết quả nghiệp vụ |
| --- | --- | --- |
| **Chưa xác thực** | Không có session/token hợp lệ | Không dựng được principal đáng tin để kiểm tra quyền |
| **Đã xác thực nhưng không đủ quyền** | `viewer` gọi `document:share` | Quyết định phân quyền `Deny` |
| **Không có rule cấp quyền áp dụng** | Action chưa được policy cho phép | Không `Permit` (có thể là `NotApplicable` ở PDP) |
| **Không thể quyết định chắc chắn** | PIP timeout khi tải ACL/tenant, policy evaluation lỗi | `Indeterminate` hoặc lỗi hạ tầng; không `Permit` |
| **Tài nguyên không tồn tại** | ID tài liệu không khớp bản ghi nào | Không có tài nguyên để thực thi hành động |
| **Sai trạng thái nghiệp vụ** | Hóa đơn đã duyệt nhưng yêu cầu duyệt lại | Không được phép tiến hành thao tác theo điều kiện nghiệp vụ |

**Authentication (xác thực)** xác định principal đang gọi. **Authorization (phân quyền)** xác định principal đó có được thao tác trên đối tượng cụ thể hay không. JWT đã xác minh hợp lệ không tự mang lại quyền xem mọi tài liệu cùng loại.

### Từ kết quả PDP tới hành vi của PEP

| Kết quả PDP | Ý nghĩa | Hành vi PEP |
| --- | --- | --- |
| `Permit` | Policy cho phép theo dữ liệu hợp lệ | Có thể thực thi, sau khi thỏa các nghĩa vụ bắt buộc và kiểm tra nhất quán cần thiết |
| `Deny` | Policy không cho phép | **Không thực thi**, trả response từ chối phù hợp |
| `NotApplicable` | Không có policy/rule phù hợp theo ngữ nghĩa engine | **Không thực thi** khi hệ thống dùng deny-by-default |
| `Indeterminate` | Không đánh giá được chắc chắn | **Không thực thi**; xử lý lỗi an toàn, có thể trả lỗi phụ thuộc hạ tầng |

**Fail closed** nói về quyền thực thi, không buộc mọi tình huống phải dùng `403`. Khi không xác thực, `401` thường phù hợp; khi policy engine gặp sự cố, `503` có thể chính xác hơn về trạng thái dịch vụ. Nhưng không trường hợp nào được tự biến lỗi thành `Permit`.

## 3. Chọn mã HTTP an toàn và nhất quán

| HTTP | Dùng khi nào | Cần lưu ý |
| --- | --- | --- |
| **401 Unauthorized** | Yêu cầu cần xác thực nhưng chưa có credentials hợp lệ | Dù tên là “Unauthorized”, mã này thường liên quan **authentication**; với Bearer scheme cần challenge phù hợp |
| **403 Forbidden** | Actor đã được nhận diện nhưng không đủ quyền cho action | Dùng khi việc tiết lộ endpoint hoặc sự tồn tại của đối tượng không trái chính sách |
| **404 Not Found** | Tài nguyên không tồn tại **hoặc** muốn che giấu sự tồn tại của đối tượng không được phép xem | Phải áp dụng nhất quán cho các trường hợp cùng chính sách bảo mật |
| **400 Bad Request** | Payload sai định dạng/schema khi an toàn để phân biệt | Không dùng chi tiết validation để tiết lộ metadata tài nguyên mà caller không được xem |
| **409 Conflict** | Vi phạm điều kiện trạng thái nghiệp vụ có thể công bố | Không làm lộ trạng thái của tài nguyên ngoài phạm vi; ưu tiên kiểm tra quyền trước |
| **429 Too Many Requests** | Hạn chế tần suất request | Là cơ chế chống lạm dụng, **không** thay thế kiểm tra phân quyền |
| **503 Service Unavailable** | Phụ thuộc cần để quyết định quyền không sẵn sàng, không thể cấp quyền an toàn | Không tái sử dụng `Permit` cũ để “giữ dịch vụ chạy”; cân nhắc rò rỉ thông tin qua khác biệt phản hồi |

Mã trạng thái chính xác phụ thuộc giao thức, chính sách bảo mật và hợp đồng của API. Ví dụ, API quản trị `POST /tenants/A/members` có thể trả `403` khi một user đã xác thực không có quyền thêm thành viên. Ngược lại, API `GET /documents/{id}` có thể trả `404` cho cả tài liệu không tồn tại và tài liệu thuộc tenant khác, nhằm hạn chế khả năng dò ID.

**Không nên trả `200 OK` kèm `{ "success": false }` cho trường hợp HTTP bị từ chối**, nếu thiết kế API dựa trên trạng thái HTTP: client, gateway, bộ đệm và công cụ quan sát có thể hiểu nhầm request thành công.

### Chú ý về `401` và `WWW-Authenticate`

Với endpoint sử dụng cơ chế HTTP authentication phù hợp, phản hồi `401` cần kèm challenge `WWW-Authenticate` đúng scheme. Ví dụ một API dùng Bearer token có thể trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents"
Cache-Control: no-store
Content-Type: application/json

{"error":{"code":"UNAUTHENTICATED","message":"Cần xác thực để tiếp tục."}}
```

Thông điệp challenge và chi tiết lỗi phải tuân thủ giao thức đang dùng; không lộ nội dung token, quy tắc kiểm tra chữ ký, danh sách key hoặc trạng thái nhạy cảm của tài khoản trong response.

## 4. Chống dò tài nguyên, tenant và người dùng (enumeration)

### 4.1. Không tiết lộ đối tượng có tồn tại hay không khi caller không được biết

Giả sử hai request:

```text
GET /documents/doc_private_23   → tài liệu thật nhưng caller không có quyền
GET /documents/doc_unknown_98   → ID không có trong hệ thống
```

Nếu trường hợp đầu trả `403` với thông điệp “Đây là tài liệu của tổ chức Beta”, còn trường hợp sau trả `404`, người ngoài có thể phân biệt những ID nào tồn tại. Một lựa chọn là **đối với endpoint đọc đối tượng riêng tư**, trả cùng một mã và thông điệp tối giản:

```http
HTTP/1.1 404 Not Found
Cache-Control: no-store
Content-Type: application/json

{"error":{"code":"NOT_FOUND","message":"Không tìm thấy tài nguyên được yêu cầu."}}
```

Đây là lựa chọn thiết kế, không phải luật bắt buộc mọi API trả `404`. Với trang quản trị mà người gọi được phép biết tenant hoặc đối tượng tồn tại, `403` có thể rõ ràng và phù hợp hơn.

**Chỉ đổi 403 thành 404 chưa loại bỏ hoàn toàn enumeration.** Response còn có thể khác ở kích thước, header, `ETag`, caching, lỗi truy vấn quan hệ hoặc độ trễ. Không nhất thiết phải bảo đảm thời gian xử lý hằng số cho mọi request, nhưng cần **giảm khác biệt có thể khai thác**, áp dụng rate limit, hạn chế thông tin trong log hiển thị cho client và kiểm thử các biến thể tồn tại/không tồn tại.

### 4.2. Tránh dò membership và quyền

Các câu trả lời như dưới đây thường tiết lộ quá mức:

```json
{
  "error": "FORBIDDEN",
  "ownerEmail": "alice@example.com",
  "tenant": "org_secret",
  "requiredRoles": ["tenant_admin", "security_officer"],
  "currentRoles": ["viewer"]
}
```

Người gọi có thể sử dụng thông tin này để lập bản đồ tenant, nhóm quyền và người sở hữu dữ liệu. Client thường chỉ cần biết **không thể hoàn thành thao tác**. Chi tiết “thiếu permission nào”, “role hiệu lực nào” hoặc “ACL của tài liệu gồm ai” nên dành cho log bảo mật/audit được kiểm soát, không mặc định đưa vào response.

Endpoint tra cứu người nhận chia sẻ (`recipient search`), lời mời user, reset thông tin hoặc kiểm tra membership cũng cần thông báo và rate limit nhất quán để tránh suy ra một địa chỉ email có tồn tại trong hệ thống hay thuộc tenant nào.

## 5. Thiết kế hợp đồng lỗi công khai và mã lý do nội bộ

Một API có thể duy trì hai tầng thông tin:

1. **Public error contract:** status HTTP, mã lỗi ổn định cho client, thông điệp trung tính, request ID hỗ trợ liên hệ.
2. **Internal authorization record:** actor, action, resource, tenant, quyết định `Deny`/`Indeterminate`, rule/policy version, nguyên nhân nội bộ và nguồn lỗi khi có thể ghi an toàn.

Ví dụ response công khai:

```json
{
  "error": {
    "code": "ACCESS_DENIED",
    "message": "Bạn không có quyền thực hiện thao tác này.",
    "requestId": "req_f28d6b"
  }
}
```

Ví dụ sự kiện audit **chỉ lưu tại server**:

```json
{
  "requestId": "req_f28d6b",
  "actorId": "usr_42",
  "action": "document:share",
  "resourceId": "doc_17",
  "tenantId": "org_a",
  "decision": "Deny",
  "reasonCode": "ACTOR_MISSING_SHARE_PERMISSION",
  "policyVersion": "share-policy-4",
  "timestamp": "2026-11-28T10:00:00Z"
}
```

Đây là dữ liệu minh họa, không phải ID hay sự kiện thực. Trong ứng dụng có nhiều tenant, ngay cả dữ liệu kiểm toán nội bộ cũng cần giới hạn quyền xem theo phạm vi; không tự cho phép tất cả nhân viên hỗ trợ truy cập dữ liệu kiểm toán nhạy cảm.

**Không ghi** access token, session cookie, bearer share link, mật khẩu, tài liệu đầy đủ, toàn bộ body nhạy cảm hoặc dữ liệu cá nhân không cần thiết. `requestId` nên được tạo hoặc xác minh bởi hạ tầng server; không dùng một chuỗi không giới hạn do caller tự gửi để chèn mã độc vào log hay tạo liên hệ giả với request khác.

## 6. Bảo đảm từ chối trước mọi tác dụng phụ

Một API chỉ thực sự an toàn khi thứ tự thực thi phù hợp:

```mermaid
flowchart TD
    A[API nhận request] --> B[Xác thực principal]
    B -->|Không xác thực| U[401 và dừng]
    B --> C[Kiểm tra input, tải resource đáng tin]
    C --> D[PDP đánh giá subject-action-resource-context]
    D -->|Deny hoặc NotApplicable| E[Không thực thi và phản hồi an toàn]
    D -->|Indeterminate| F[Không thực thi, trả lỗi an toàn]
    D -->|Permit| G[Kiểm tra nghĩa vụ và tính nhất quán]
    G -->|Không đáp ứng| E
    G -->|Đạt| H[Thực hiện nghiệp vụ theo transaction/guard]
    H --> I[Audit và phản hồi thành công]
    E --> J[Audit từ chối phù hợp]
    F --> J
```

Với `POST /documents/doc_17/shares`, **không** được tạo ACL, gửi invitation, lập lịch job hoặc phát event nghiệp vụ trước khi kiểm tra `document:share`. Với `invoice:approve`, không được cập nhật trạng thái hóa đơn trước khi xác minh approver, hạn mức và tenant. Một log audit từ chối là **tác dụng phục vụ bảo mật** có chủ đích, không phải thay đổi nghiệp vụ đã bị deny.

### TOCTOU và thao tác đồng thời

Quyền có thể bị thu hồi giữa lúc policy trả `Permit` và lúc transaction commit (*time-of-check to time-of-use*). Với thao tác ghi nhạy cảm, cần đọc trạng thái và kiểm tra điều kiện có tính nhất quán trong transaction, dùng khóa hoặc cập nhật có điều kiện/version theo thiết kế. Nếu guard phát hiện trạng thái đã đổi, **không được ghi phần còn lại** và phải trả phản hồi an toàn.

Nếu đã phát side effect ra hệ thống ngoài trước khi kiểm tra quyền, việc chỉ trả lỗi sau đó không thể bảo đảm rollback. Thiết kế transaction/outbox phù hợp và sắp xếp lại luồng để **authorization xảy ra trước side effect**.

### Streaming, xuất dữ liệu và batch

- **Streaming / download:** kiểm tra quyền trước khi gửi header và **trước byte dữ liệu đầu tiên**. Nếu authz thất bại sau khi bắt đầu stream, có thể đã rò rỉ dữ liệu dù kết nối bị đóng.
- **Xuất báo cáo:** không chạy truy vấn xuất toàn tenant hoặc gửi file qua email rồi mới xem actor có quyền `export`.
- **Batch:** xác định policy từ đầu: từ chối toàn batch hoặc xử lý từng mục chỉ khi sản phẩm cho phép và có cách ngăn rò rỉ kết quả của mục không được xem. Không mặc định trả chi tiết ID/trạng thái của tất cả mục bị deny.
- **Response cache/CDN:** không phục vụ nội dung riêng tư từ cache chung chỉ vì request trước đã được phép; kết quả deny cho một principal không làm mất quyền của principal khác. Với phản hồi nhạy cảm, cân nhắc `Cache-Control: no-store` và cấu hình proxy tương ứng.

## 7. Ví dụ TypeScript: PEP chỉ tiếp tục khi có Permit

Giả sử API `GET /documents/:documentId` có yêu cầu:

- Phải có principal đã xác thực từ session/token được kiểm tra tại server.
- Document có `tenantId` thật được tải từ kho dữ liệu, không lấy tenant do client khai.
- PDP dùng role/membership và ACL đang có hiệu lực để đánh giá `document:read` trên chính đối tượng.
- Khi tài liệu không tồn tại hoặc caller không có quyền biết sự tồn tại, API trả cùng `404`. Khi hệ thống không thể đánh giá quyền do phụ thuộc lỗi, không được đọc tài liệu bằng quyền cũ.

Đây là **chính sách minh họa**, không phải template dùng ngay trong production. Những hàm tích hợp dưới đây do ứng dụng định nghĩa.

```ts
type AuthzDecision =
  | { effect: "Permit"; policyVersion: string }
  | { effect: "Deny"; reason: string; policyVersion: string }
  | { effect: "NotApplicable"; policyVersion: string }
  | { effect: "Indeterminate"; reason: string; policyVersion?: string };

type PublicCode =
  | "UNAUTHENTICATED"
  | "NOT_FOUND"
  | "ACCESS_DENIED"
  | "AUTHORIZATION_UNAVAILABLE";

// Omit implementation details of the HTTP framework.
function safeFailure(
  reply: {
    header: (name: string, value: string) => void;
    status: (statusCode: number) => { send: (body: unknown) => unknown };
  },
  statusCode: number,
  publicCode: PublicCode,
  requestId: string
) {
  const messages: Record<PublicCode, string> = {
    UNAUTHENTICATED: "Cần xác thực để tiếp tục.",
    NOT_FOUND: "Không tìm thấy tài nguyên được yêu cầu.",
    ACCESS_DENIED: "Bạn không có quyền thực hiện thao tác này.",
    AUTHORIZATION_UNAVAILABLE: "Chưa thể xử lý yêu cầu lúc này.",
  };

  reply.header("Cache-Control", "no-store");
  return reply.status(statusCode).send({
    error: {
      code: publicCode,
      message: messages[publicCode],
      requestId,
    },
  });
}

async function getPrivateDocument(request: Request, reply: Reply) {
  const requestId = createTrustedRequestId();
  const principal = await authenticateRequest(request);
  if (!principal) {
    // Với Bearer scheme thực tế, bổ sung WWW-Authenticate phù hợp.
    return safeFailure(reply, 401, "UNAUTHENTICATED", requestId);
  }

  const documentId = parseDocumentId(request.params.documentId);
  if (!documentId) {
    return safeFailure(reply, 404, "NOT_FOUND", requestId);
  }

  let document: Document | null;
  try {
    document = await documentRepository.loadById(documentId);
  } catch (error) {
    await recordInternalFailure({ requestId, stage: "document-load" });
    return safeFailure(reply, 503, "AUTHORIZATION_UNAVAILABLE", requestId);
  }

  if (!document) {
    return safeFailure(reply, 404, "NOT_FOUND", requestId);
  }

  let decision: AuthzDecision;
  try {
    decision = await policyDecisionPoint.evaluate({
      subjectId: principal.id,
      action: "document:read",
      resourceId: document.id,
      resourceTenantId: document.tenantId,
      requestContext: getTrustedContext(request),
    });
  } catch (error) {
    decision = { effect: "Indeterminate", reason: "PDP_UNAVAILABLE" };
  }

  await auditDecision({
    requestId,
    actorId: principal.id,
    action: "document:read",
    resourceId: document.id,
    effect: decision.effect,
  });

  if (decision.effect === "Indeterminate") {
    return safeFailure(reply, 503, "AUTHORIZATION_UNAVAILABLE", requestId);
  }
  if (decision.effect !== "Permit") {
    // Cùng phản hồi với ID không tồn tại ở endpoint riêng tư này.
    return safeFailure(reply, 404, "NOT_FOUND", requestId);
  }

  return reply.status(200).send({
    document: projectAuthorizedDocument(document),
  });
}
```

`Request`, `Reply`, `Document`, `authenticateRequest`, `documentRepository`, `policyDecisionPoint`, `getTrustedContext`, `projectAuthorizedDocument` và các hàm audit là **điểm tích hợp minh họa**, không phải một file TypeScript có thể chạy độc lập. Chúng phải có triển khai xác thực, truy vấn, cấu trúc lỗi và xử lý exception phù hợp framework.

**Điều kiện quan trọng:** Ví dụ trả `503` khi PDP không thể đánh giá, trong khi trường hợp không tìm thấy resource trả `404`. Nếu mô hình đe dọa yêu cầu **không tiết lộ ngay cả khả năng tồn tại của tài nguyên khi phụ thuộc lỗi**, cần thiết kế phản hồi và thứ tự truy vấn thống nhất hơn, thay vì coi đoạn code trên đã chống mọi kênh rò rỉ. Tương tự, phải bảo vệ nội dung được trả sau `Permit` khỏi thay đổi trạng thái gây TOCTOU.

### Đối với API quản trị

Khi một actor đã xác thực gọi `POST /tenants/{tenantId}/members` nhưng không có `member:invite` trên tenant đích, `403 ACCESS_DENIED` thường là phản hồi phù hợp nếu caller đã biết endpoint quản trị này tồn tại. Không trả danh sách role thiếu hoặc membership của người khác. Nếu target tenant phải được giữ kín thì có thể chọn chính sách `404` phù hợp, nhưng phải thống nhất trên toàn bộ endpoint.

## 8. GraphQL, gRPC và giao thức không dùng HTTP status trực tiếp

Không phải mọi API biểu diễn lỗi phân quyền bằng status HTTP thông thường:

| Giao thức | Biểu diễn thường gặp | Yêu cầu bảo mật không đổi |
| --- | --- | --- |
| REST/HTTP | `401`, `403`, `404`, `503` với body tối giản | Không trả dữ liệu hoặc side effect ngoài quyền |
| GraphQL | `errors` có `extensions.code` phù hợp, đôi khi HTTP vẫn `200` | Không để `data`/partial result chứa field trái quyền |
| gRPC | `UNAUTHENTICATED`, `PERMISSION_DENIED`, `NOT_FOUND`, `UNAVAILABLE` | Không đặt metadata nhạy cảm vào status/details |
| Async job / message consumer | Trạng thái rejected/failed theo contract, dead-letter khi thích hợp | Không chạy side effect đã bị deny; giữ audit và retry có kiểm soát |

Với GraphQL, `HTTP 200` có thể là cách truyền tải hợp lệ khi một response bao gồm cả `data` và `errors`; không thể áp dụng máy móc quy tắc “mọi lỗi phải là HTTP 4xx”. Nhưng ở tầng bảo mật, field bị từ chối **không được xuất hiện trong dữ liệu trả về**. Cần đặc biệt kiểm tra resolver lồng nhau, alias và truy vấn hàng loạt.

Với gRPC, mã `PERMISSION_DENIED` khác `UNAUTHENTICATED`, và `NOT_FOUND` có thể được dùng để che giấu đối tượng khi phù hợp. Tương tự HTTP, không gửi stack trace hay chi tiết policy nội bộ qua metadata hoặc status details.

## 9. Truyền đạt từ chối cho người dùng mà không làm lộ thông tin

Phản hồi API và thông điệp UI có thể khác cách diễn đạt:

| Bối cảnh UI | Thông điệp nên dùng | Thông tin nên tránh |
| --- | --- | --- |
| Chưa đăng nhập | “Vui lòng đăng nhập để tiếp tục.” | Danh tính/role mà hệ thống cho là người dùng đang có |
| Thiếu quyền ở chức năng được biết | “Bạn không có quyền thực hiện thao tác này.” | “Chỉ `super_admin` mới làm được; bạn là `viewer`” nếu thông tin đó nhạy cảm |
| Tài nguyên riêng tư không truy cập được | “Không tìm thấy hoặc bạn không thể truy cập tài nguyên này.” | Owner, tenant, phân loại hoặc ID tài nguyên có tồn tại |
| Hệ thống phân quyền tạm lỗi | “Chưa thể xử lý yêu cầu. Vui lòng thử lại sau.” | Cụ thể PIP nào lỗi, tên bảng ACL hoặc stack trace |

Không khuyến khích người dùng “thử chuyển tenant” hay “đổi ID tài liệu” để tìm quyền. Nếu sản phẩm có luồng **Request access** (yêu cầu cấp quyền), chỉ hiện khi người dùng được phép biết và sử dụng luồng đó; không tự hiển thị danh tính owner hoặc địa chỉ email có thể tiết lộ tài nguyên.

## 10. Logging, quan sát và chống lạm dụng

Response công khai càng tối giản thì khả năng chẩn đoán phía server càng quan trọng. Các sự kiện `Deny` hoặc `Indeterminate` có thể được log/audit với những trường đã được đánh giá về quyền riêng tư:

- `requestId`, subject/actor đáng tin, action chuẩn hóa, resource ID và tenant khi chính sách log cho phép.
- Effect của quyết định và mã lý do nội bộ, policy/version, thời điểm và thông tin nguồn PIP/PDP bị lỗi.
- Dấu hiệu request bị chặn do thiếu membership, sai action hoặc resource thuộc tenant khác, khi có thể ghi an toàn.
- Thông tin định tuyến/instance cho điều tra các trường hợp decision cache cũ hoặc thiếu nhất quán.

Tuy nhiên, không biến log thành kho lưu dữ liệu nhạy cảm. Cần giới hạn người đọc audit, thời gian lưu, mã hóa và cơ chế chống sửa log theo mức độ rủi ro.

Một số tín hiệu theo dõi hữu ích gồm: tỷ lệ `401`/`403`/`404` trên endpoint nhạy cảm, tỷ lệ `Indeterminate`, số `PDP_timeout`, số denied access ở nhiều tenant, tần suất thay đổi resource ID nhanh bất thường và thất bại lặp lại ở endpoint chia sẻ hoặc quản trị. Những chỉ số đó hỗ trợ phát hiện lạm dụng và lỗi cấu hình nhưng **không** thay thế enforcement.

## 11. Lỗi thường gặp khi xây response từ chối

| Lỗi | Ví dụ | Tác hại |
| --- | --- | --- |
| **Lộ nguyên nhân nội bộ** | “Thiếu role `tenant_admin` ở tenant `org_secret`” | Tiết lộ cấu trúc quyền và tenant |
| **Lộ resource qua status** | ID tồn tại → `403`, ID không tồn tại → `404` | Hỗ trợ enumeration nếu caller không được biết sự tồn tại |
| **Dùng 200 cho lỗi phân quyền HTTP** | `200` với `{"error":"denied"}` | Gateway/client/cache có thể hiểu nhầm thành công |
| **Có side effect rồi mới deny** | Tạo grant trước khi gọi PDP | Trả lỗi nhưng quyền đã bị cấp |
| **Trả một phần dữ liệu** | Stream 10 KB trước khi kiểm tra ACL | Nội dung đã bị lộ |
| **Rò thông tin qua header/cache** | `ETag` hoặc `Location` chỉ có khi tài liệu tồn tại | Có thể suy đoán tài nguyên |
| **Dùng Permit cũ khi PDP lỗi** | `catch { return true }` | Mở quyền không có căn cứ hiện hành |
| **Gửi stack trace** | Trả nội dung exception/SQL query | Lộ kiến trúc, tên bảng, đường dẫn hoặc dữ liệu |
| **Response không thống nhất giữa các route** | GET bị chặn nhưng export trả dữ liệu | Lối thực thi thứ hai bỏ qua policy |
| **Client suy role từ lỗi** | UI tự nâng permission sau khi nhận error | Phân quyền bị chuyển sang client |

## 12. Ma trận kiểm thử response an toàn

Kiểm thử cần bao phủ cả **hiệu ứng nghiệp vụ** lẫn **thông tin lộ qua phản hồi**:

| Kịch bản | Kỳ vọng |
| --- | --- |
| Chưa xác thực gọi API yêu cầu auth | `401`/challenge phù hợp; không đọc tài nguyên riêng tư |
| User đã xác thực nhưng thiếu `document:share` | Không tạo grant, không gửi invitation; trả lỗi trung tính |
| Caller không được biết tài liệu A tồn tại | Phản hồi không khẳng định owner/tenant/trạng thái tài liệu A |
| ID tài liệu không tồn tại so với ID tồn tại nhưng inaccessible | Mã, body và header theo chính sách che giấu phải nhất quán |
| `viewer` gọi trực tiếp endpoint quản trị | Không chạy; trả `403` hoặc phản hồi che giấu đã định |
| `tenant_admin` A gọi resource B | Không lộ metadata tenant B; không thực hiện nghiệp vụ |
| PDP trả `NotApplicable` | Không chuyển thành Permit |
| PDP/PIP timeout hoặc `Indeterminate` | Không thực hiện action; trả lỗi an toàn, không stack trace |
| Cache có `Permit` từ trước nhưng role bị thu hồi | Không dùng quyền cũ vượt độ trễ thu hồi đã cam kết |
| API stream hoặc export có deny | Không gửi bất kỳ byte nội dung trái quyền nào |
| Batch gồm resource được phép và không được phép | Tuân policy batch; không lộ item bị chặn |
| Response có `ETag`, `Location`, `Cache-Control` hoặc cache proxy | Không tạo kênh rò rỉ ID/metadata qua header/caching |
| Server log denial | Có mã lý do/trace phù hợp, không log token, secret hoặc nội dung tài liệu |
| Hai request đồng thời, quyền bị thu hồi giữa kiểm tra và ghi | Guard/transaction chặn side effect không còn được phép |
| Resolver GraphQL con hoặc RPC khác của cùng resource | Không bỏ qua policy, không trả partial secret |
| User cố thay ID liên tục | Không lộ kết quả enumeration; có kiểm soát rate limit phù hợp |
| Response lỗi qua nhiều phiên bản API | Contract nhất quán, không lộ thông tin mới sau thay đổi |

### Thực hành kiểm tra lỗi từ chối

Thiết lập một tài liệu `doc_private` của tenant A và hai principal: Alice được quyền đọc, Bob không được quyền. Tạo thêm `doc_missing` không tồn tại. Thử:

1. Bob đọc `doc_private` và `doc_missing`; so sánh status, body, header và những khác biệt có thể gây lộ sự tồn tại.
2. Bob gọi API `document:share` bằng ID tài liệu của Alice; xác nhận **không** có bản ghi ACL, lời mời, job hoặc event được tạo.
3. Làm PIP timeout và kiểm tra endpoint không trả `Permit` từ đường fallback không an toàn.
4. Dùng một tài khoản hợp lệ ở tenant B, thử cùng ID; xác nhận không nhận metadata tenant A.
5. Kiểm tra audit có `requestId` và mã nguyên nhân nội bộ phù hợp; response không chứa rule, token hoặc tên bảng.

Đánh giá kết quả theo **policy cụ thể của sản phẩm**; khác biệt thời gian có thể cần phân tích và giảm thiểu nếu nằm trong mô hình đe dọa, không mặc định khẳng định toàn hệ thống “constant time”.

### Câu hỏi tự đánh giá

**Câu 1.** Vì sao một response `403` vẫn có thể không an toàn?

**Trả lời:** Vì body/header có thể tiết lộ tài liệu, tenant, role hoặc rule; hoặc API đã thực hiện side effect trước khi trả 403. Mã trạng thái đúng chưa đủ bảo đảm an toàn.

**Câu 2.** Khi Bob truy cập tài liệu riêng tư của Alice, nên trả `403` hay `404`?

**Trả lời:** Tùy chính sách tiết lộ sự tồn tại. Nếu Bob không được phép biết tài liệu có tồn tại, `404` đồng nhất với tài liệu không có thật có thể phù hợp. Nếu sự tồn tại là thông tin đã được phép công bố, `403` có thể rõ ràng hơn.

**Câu 3.** Khi PDP không tải được thuộc tính phân quyền, có nên dùng `Permit` trước đó vì cache chưa hết TTL không?

**Trả lời:** Chỉ khi có thể chứng minh bản cache vẫn hợp lệ theo yêu cầu độ tươi, phiên bản chính sách và dữ liệu có thẩm quyền; nếu không thì **không được cấp quyền**. Với thao tác nhạy cảm, nên đánh giá lại hoặc từ chối an toàn.

**Câu 4.** Tại sao một response GraphQL có HTTP `200` vẫn có thể biểu diễn lỗi phân quyền?

**Trả lời:** Vì GraphQL có hợp đồng response `data` và `errors` riêng. Điểm bắt buộc là resolver không trả field trái quyền và side effect không xảy ra; không chỉ nhìn mã HTTP tổng.

**Câu 5.** Một API ghi tạo ACL, sau đó mới phát hiện actor không có quyền `share` và trả `403`. Điều gì sai?

**Trả lời:** Đã xảy ra side effect trước enforcement. Cần kiểm tra quyền trước khi tạo ACL và dùng transaction/guard để ngăn thay đổi đồng thời làm vô hiệu quyết định.

## 13. Checklist triển khai

- [ ] PEP có dừng thực thi khi `Deny`, `NotApplicable`, `Indeterminate` hoặc không xác thực?
- [ ] Mã `401`/`403`/`404`/`503` được chọn theo hợp đồng và chính sách tiết lộ thông tin?
- [ ] Body/header lỗi có tối giản, không lộ owner, tenant, ACL, policy hay stack trace?
- [ ] Tài nguyên tồn tại nhưng bị ẩn có phản hồi nhất quán với tài nguyên không tồn tại?
- [ ] Các tác dụng phụ nghiệp vụ chỉ chạy **sau** khi có `Permit` và điều kiện nhất quán hợp lệ?
- [ ] Có chặn rò rỉ qua streaming, export, batch, GraphQL resolver và response cache?
- [ ] Có xử lý lỗi PDP/PIP theo hướng fail-closed, không dùng quyền cũ không được chứng minh?
- [ ] Audit lưu đủ lý do/trace để điều tra nhưng không ghi token, secret, dữ liệu trái quyền?
- [ ] Client có thông điệp hữu ích mà không hướng người dùng tới việc dò ID/role?
- [ ] Có negative test trực tiếp API cho BOLA/IDOR, cross-tenant, privilege escalation và lỗi hạ tầng?

## 14. Kết luận

**Response an toàn khi bị deny là một phần của việc thực thi phân quyền, không phải chi tiết trang trí ở giao diện.** Dù policy sử dụng RBAC, ABAC, quyền theo đối tượng hay tenant, khi không có `Permit` đáng tin thì PEP phải bảo đảm hành động không xảy ra, dữ liệu không bị lộ và phản hồi không tiết lộ những thông tin caller không được phép biết.

Hãy phân biệt đúng **chưa xác thực**, **không đủ quyền**, **tài nguyên không tồn tại** và **lỗi đánh giá policy**; chọn `401`, `403`, `404` hoặc mã lỗi hạ tầng theo contract nhất quán; hạn chế enumeration; không tạo side effect trước authorization; và giữ nguyên nhân chi tiết trong audit phía server. Kiểm thử cả body, header, cache, streaming, giao thức khác và điều kiện đồng thời sẽ giúp response từ chối trở thành **hàng rào bảo mật thực sự**, thay vì chỉ là một thông báo lỗi.
