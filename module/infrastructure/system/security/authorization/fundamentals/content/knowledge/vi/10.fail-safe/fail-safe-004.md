# Xử lý timeout của PDP

Một request cập nhật tài liệu có thể đã xác thực người dùng thành công, đã tìm thấy tài liệu trong database và đã gửi yêu cầu kiểm tra quyền đến **Policy Decision Point (PDP)**. Nhưng nếu PDP không trả lời trước thời hạn thì sao? Server nên tiếp tục vì “chưa thấy bị cấm”, từ chối như một lỗi `403`, hay báo sự cố để client thử lại?

Câu trả lời an toàn là: **khi không có quyết định cấp quyền đáng tin cậy, Policy Enforcement Point (PEP) không được thực hiện thao tác cần bảo vệ**. Đây là nguyên tắc **fail-safe / fail closed** khi thành phần đánh giá quyền không sẵn sàng. Timeout của PDP là một **lỗi khả dụng của hạ tầng quyết định**, không phải bằng chứng người dùng thiếu quyền hay được cấp quyền.

Bài thuộc chương **Fail-safe** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Người học đã tiếp cận authorization theo **subject – action – resource – context**, phân biệt authentication với authorization, thực hành RBAC, ABAC, quyền trên object và tenant, kiểm toán và kiểm thử lỗ hổng truy cập. Bài này tập trung vào cách giữ nguyên các bảo đảm ấy khi lời gọi PDP bị treo, chậm, lỗi mạng hoặc không đưa ra quyết định hợp lệ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **policy DENY**, **không có rule áp dụng**, **lỗi đánh giá** và **PDP timeout**.
- Giải thích vì sao timeout không được chuyển thành `PERMIT`, kể cả khi actor đã đăng nhập.
- Thiết kế **deadline**, timeout, retry có giới hạn, circuit breaker và fallback đáng tin mà không phá vỡ fail closed.
- Xử lý kết quả ở server với mã lỗi phù hợp, bảo vệ tenant/object và không tiết lộ metadata của chính sách.
- Phân tích rủi ro của cache `ALLOW` cũ, PDP dự phòng, background job và request đang thực hiện giữa chừng.
- Viết kiểm thử fault injection cho lỗi chậm, mất kết nối, phản hồi sai schema, retry storm và thao tác có tác dụng phụ.

## 2. PDP, PEP và timeout nằm ở đâu?

Trong mô hình phân quyền:

| Thành phần | Vai trò trong tình huống timeout |
| --- | --- |
| **Client** | Gửi yêu cầu nghiệp vụ như đọc, sửa, xóa, export |
| **Authentication** | Xác minh danh tính hoặc phiên đăng nhập; không thay thế quyết định quyền |
| **PEP** | Nằm trên đường thực thi; hỏi PDP và **chặn hành động** nếu chưa có `PERMIT` hợp lệ |
| **PDP** | Đánh giá policy RBAC/ABAC/ACL với subject, action, resource, context |
| **PIP** | Có thể cung cấp role, tenant membership, owner, trạng thái và thuộc tính cần đánh giá |
| **PAP** | Quản lý, review, phát hành và rollback policy; không trực tiếp giải cứu từng request timeout |

Ví dụ một API:

```http
PATCH /api/tenants/tenant-A/documents/doc-42
Authorization: Bearer <access-token>
Content-Type: application/json

{"title": "Bản cập nhật"}
```

PEP phải kiểm tra actor có `document:update` trên `doc-42`, thuộc tenant A, đúng owner/grant và tài liệu đang ở trạng thái có thể sửa. Nếu PEP hỏi PDP nhưng PDP chậm vô hạn, **không thể suy từ việc user có phiên hợp lệ rằng user có quyền sửa**.

### Ba thời điểm cần tách bạch

1. **Trước lời gọi PDP:** server xác thực, xác định action và tải thuộc tính tin cậy. Chưa có quyết định cấp quyền cho thao tác.
2. **Đang chờ PDP:** request không được gây tác dụng phụ bị bảo vệ chỉ vì thời gian chờ quá lâu.
3. **Sau khi PDP trả lời:** PEP chỉ tiếp tục nếu phản hồi được xác minh, `PERMIT` có hiệu lực và mọi điều kiện/obligation bắt buộc khi thực thi còn được đáp ứng.

Timeout là khi **deadline của PEP hết trước khi nhận được kết quả hợp lệ**, không nhất thiết là PDP đã ngừng chạy. PDP có thể tiếp tục xử lý hoặc hoàn tất sau đó; một response đến muộn **không được tự động mở lại** request đã bị chặn.

## 3. Timeout khác DENY và INDETERMINATE như thế nào?

| Trạng thái | Nguồn gốc | Kết luận về quyền | Hành vi an toàn |
| --- | --- | --- | --- |
| **PERMIT** | PDP trả kết quả hợp lệ, cho phép | Có cơ sở cho phép theo policy đã đánh giá | PEP thực thi **đúng phạm vi**, obligations, kiểm tra state/version |
| **DENY** | PDP chủ động kết luận không cho phép | Actor không được thực hiện action | Từ chối; audit theo chính sách |
| **NotApplicable / no match** | Không rule hoặc policy thích hợp | Không có cơ sở Permit | **Deny by default** |
| **Indeterminate** | Policy engine không đánh giá được | Không có quyết định đáng tin | **Fail closed**, điều tra lỗi |
| **PDP timeout / network failure** | Lời gọi PDP hết hạn hoặc lỗi mạng | **Chưa biết** chính sách sẽ trả gì | **Fail closed**, phân loại lỗi hạ tầng |
| **Malformed response** | HTTP thành công nhưng body không hợp lệ | Không có quyết định đáng tin | **Fail closed**, báo lỗi tích hợp |

Hai request có thể đều bị chặn nhưng ý nghĩa vận hành khác nhau:

- `DENY` do thiếu `document:update`: có thể trả `403 Forbidden` hoặc `404` nếu cần ẩn sự tồn tại tài nguyên.
- PDP timeout: thường trả **lỗi phía server/phụ thuộc** như `503 Service Unavailable`; trong một số gateway, `504 Gateway Timeout` phù hợp. Không tự xem timeout là lý do user thiếu quyền.

Mã HTTP cụ thể phụ thuộc kiến trúc và hợp đồng API. **Bất biến bảo mật là không thực thi thao tác khi thiếu `PERMIT` đáng tin**, không phải “mọi lỗi đều trả 403”.

### Một cặp giả định sai phổ biến

```ts
// SAI: coi việc kiểm tra quyền thất bại là "không bị cấm".
const allowed = await policyClient.canUpdate(input).catch(() => true);

// SAI: chỉ kiểm tra xem PDP có trả một DENY tường minh hay không.
if (decision !== "DENY") {
  await documentRepository.update(documentId, input);
}
```

Trong cả hai tình huống, timeout hoặc phản hồi không xác định có thể trở thành một đường leo thang đặc quyền. Với logic allowlist, **chỉ một `PERMIT` được xác minh mới mở đường cho thao tác**.

## 4. Fail closed khác fail open

**Fail closed** nghĩa là khi cơ chế kiểm soát truy cập không thể xác nhận quyền, hệ thống mặc định **không cấp hành động bị bảo vệ**. **Fail open** nghĩa là hệ thống vẫn cho thao tác xảy ra khi thiếu kết quả kiểm tra; điều này có thể cải thiện khả dụng ngắn hạn nhưng nguy hiểm với dữ liệu và hành động nhạy cảm.

| Tình huống | Fail closed | Fail open (không an toàn với action nhạy cảm) |
| --- | --- | --- |
| PDP timeout khi đọc hồ sơ nhân sự | Không trả hồ sơ, báo lỗi có thể thử lại | Trả hồ sơ dù chưa chứng minh quyền |
| PDP lỗi khi phê duyệt hóa đơn | Không duyệt; giữ nguyên trạng thái | Duyệt theo request mà chưa có xác nhận |
| PDP không phản hồi khi xuất dữ liệu | Không tạo file/job vượt quyền | Cho worker xuất hàng loạt |
| PDP chậm khi thay role admin | Không đổi role | Tiếp tục cấp quyền quản trị |

**Fail closed không có nghĩa mọi endpoint công khai đều bị khóa.** Một route public có chính sách rõ ràng, được bảo đảm tại server và không phụ thuộc PDP từ trước có thể tiếp tục phục vụ theo chính sách ấy. Đây không phải “PDP timeout nên fallback thành public” mà là **một đường truy cập đã được thiết kế và cấp phép độc lập**.

### Lựa chọn theo threat model

Có hệ thống ưu tiên hoạt động liên tục, ví dụ dịch vụ đọc dữ liệu ít nhạy cảm hoặc hệ thống phục vụ nhu cầu thiết yếu. Đội kiến trúc có thể cân nhắc **cơ chế ra quyết định dự phòng đã được tin cậy trước**, chẳng hạn policy engine local đồng bộ policy có chữ ký và giới hạn phiên bản. Cần review chặt tính đúng đắn, độ mới của quyền và yêu cầu thu hồi. Không được gọi việc “cho phép mọi request khi PDP hỏng” là giải pháp dự phòng an toàn.

Với thao tác xóa, thay quyền, chuyển tiền, phê duyệt và export dữ liệu nhạy cảm, **không cho phép khi thiếu đánh giá đáng tin cậy** là lựa chọn mặc định hợp lý.

## 5. Luồng request an toàn khi PDP timeout

```mermaid
flowchart TD
    A["Client gọi API"] --> B{"Authentication hợp lệ?"}
    B -- "Không" --> U["401, không đi tiếp"]
    B -- "Có" --> C["PEP kiểm tra tenant, action, resource từ nguồn tin cậy"]
    C --> D["Đặt deadline; hỏi PDP"]
    D --> E{"PDP trả kết quả hợp lệ trước deadline?"}
    E -- "Không: timeout, network, body lỗi" --> F["Fail closed"]
    F --> G["Audit lỗi, metric, trả 5xx phù hợp"]
    E -- "Có" --> H{"Decision?"}
    H -- "DENY hoặc không có Permit" --> I["Chặn; audit Deny"]
    H -- "PERMIT" --> J{"Obligation + scope + state còn hợp lệ?"}
    J -- "Không" --> F
    J -- "Có" --> K["Thực thi có điều kiện, commit, audit"]
    K --> L["Trả kết quả"]
```

Các điểm quan trọng:

1. PEP **không phát dữ liệu nhạy cảm hoặc commit thay đổi** trong lúc đợi kết quả quyền.
2. Khi timeout xảy ra, server ngừng đường thực thi và không cho response muộn tự tạo tác dụng phụ.
3. Retry chỉ được tiến hành khi **vẫn còn thời gian trong deadline** và không sinh ra kết quả cho phép giả.
4. Nếu có decision `PERMIT` nhưng obligation bắt buộc không thể hoàn tất, đường thành công vẫn phải đóng.
5. Khi thao tác ghi được cho phép, state/resource/membership có thể đã đổi; cần điều kiện transaction/locking hoặc đánh giá lại phù hợp.

Một ứng dụng có gateway, service và PDP nên **lan truyền thời hạn tổng (end-to-end deadline)** thay vì cho từng tầng dùng một timeout dài độc lập.

## 6. Thiết kế timeout và deadline

### Timeout của từng lời gọi và deadline của request

- **PDP call timeout:** thời gian tối đa PEP chờ một lần gọi PDP.
- **Request deadline:** thời điểm cuối cùng toàn bộ request có thể hoàn thành, gồm authentication, database, PDP và thao tác nghiệp vụ.
- **Connect timeout:** giới hạn thời gian thiết lập kết nối; khác với thời gian nhận phản hồi.
- **Read/response timeout:** giới hạn thời gian đợi dữ liệu sau khi kết nối; cần được đặt rõ theo thư viện HTTP đang dùng.

Ví dụ minh họa: tổng ngân sách của API là `1.200 ms`; bước xử lý trước PDP mất `150 ms`; phần cập nhật/audit dự phòng cần `300 ms`. Nếu cấu hình tối đa của PDP là `350 ms`, thời gian chờ thực tế phải là **giá trị nhỏ hơn giữa 350 ms và ngân sách còn lại phù hợp**. Những con số này chỉ là ví dụ, không phải ngưỡng bắt buộc cho mọi sản phẩm.

```text
deadline = requestStart + totalBudget
remaining = deadline - now
pdpWait = min(configuredPdpTimeout, remaining - safetyMargin)

Nếu pdpWait <= 0:
    không gọi PDP nữa
    fail closed
```

Không đặt timeout bất biến 10 giây cho PDP nếu request từ gateway chỉ còn 200 ms. Ngược lại, timeout quá thấp có thể tạo nhiều false timeout trong giờ cao điểm và gây giảm khả dụng không cần thiết.

### Không retry vô hạn

Một thiết kế retry tốt cần:

- **Số lần hữu hạn**, thời gian chờ tổng không vượt deadline.
- **Exponential backoff + jitter** khi hợp lý để tránh nhiều service cùng retry đồng loạt.
- Chỉ retry các lỗi **có khả năng tạm thời** như network timeout hoặc một số `5xx`; không retry decision `DENY` chỉ để “tìm được ALLOW”.
- Phân biệt request **hỏi quyền** với **thao tác nghiệp vụ có tác dụng phụ**. Retry lời gọi evaluation thường có thể được thiết kế không thay đổi dữ liệu nghiệp vụ; retry POST cập nhật/duyệt không tự động an toàn nếu thiếu idempotency.
- Giới hạn tải đồng thời để một PDP chậm không kéo sập toàn bộ API.

Nếu request đã hết deadline sau lần thử đầu, **dừng và fail closed** thay vì tiếp tục gọi PDP trong nền rồi dùng kết quả đến muộn để commit.

### Cấu hình tập trung và theo mức rủi ro

Không phải API nào cũng có SLA giống nhau. Read-only metadata ít nhạy cảm có thể chấp nhận deadline khác với thay quyền quản trị. Tuy nhiên, thời gian chờ dài hơn **không được làm mất kiểm soát truy cập**; đó chỉ là lựa chọn hiệu năng/khả dụng.

Thiết lập một policy vận hành:

| Thành phần | Tham số nên quản lý |
| --- | --- |
| API gateway | Tổng thời gian request, client cancellation |
| PEP | Deadline còn lại, timeout PDP, số retry, response khi lỗi |
| PDP client | Connect/read timeout, auth service credential, TLS |
| Circuit breaker | Ngưỡng lỗi, thời gian mở, số probe half-open |
| Cache quyết định | Scope key, TTL, policy version, invalidation |
| Observability | Latency percentile, timeout rate, DENY rate, fallback rate |

## 7. Ví dụ TypeScript: PDP client với timeout và fail closed

Giả sử một backend Node.js sử dụng `fetch` để gọi PDP thông qua service-to-service authentication. API của policy engine trong ví dụ trả Boolean `decision` theo dạng tương tự AuthZEN Access Evaluation. Mã bên dưới tập trung vào **xử lý timeout một cách tường minh**, không giả định mọi `200 OK` đều là `ALLOW`.

```ts
type AuthzRequest = {
  subject: { type: "user"; id: string; properties: Record<string, unknown> };
  action: { name: string };
  resource: { type: string; id: string; properties: Record<string, unknown> };
  context: Record<string, unknown>;
};

type AuthzDecision = { decision: boolean };

class PdpUnavailableError extends Error {}
class PdpTimeoutError extends PdpUnavailableError {}
class InvalidPdpResponseError extends PdpUnavailableError {}

async function evaluateWithDeadline(
  input: AuthzRequest,
  requestDeadlineMs: number,
  serviceToken: string
): Promise<AuthzDecision> {
  // Date.now() dùng để minh họa; deadline có thể được quản lý bằng
  // đồng hồ monotonic trong hạ tầng để tránh sai lệch đồng hồ.
  const remaining = requestDeadlineMs - Date.now();
  const timeoutMs = Math.min(350, remaining - 100);
  if (timeoutMs <= 0) throw new PdpTimeoutError("No deadline budget");

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch("https://pdp.internal/access/v1/evaluation", {
      method: "POST",
      signal: controller.signal,
      headers: {
        "content-type": "application/json",
        authorization: "Bearer " + serviceToken
      },
      body: JSON.stringify(input)
    });

    // HTTP 200 với decision=false là một DENY hợp lệ.
    // HTTP lỗi hoặc thiếu decision không được xem là PERMIT.
    if (!response.ok) {
      throw new PdpUnavailableError("PDP HTTP error: " + response.status);
    }

    const body: unknown = await response.json();
    if (typeof body !== "object" || body === null ||
        !("decision" in body) ||
        typeof body.decision !== "boolean") {
      throw new InvalidPdpResponseError("Missing Boolean decision");
    }

    return { decision: body.decision };
  } catch (error) {
    if (controller.signal.aborted) {
      throw new PdpTimeoutError("PDP deadline exceeded");
    }
    if (error instanceof PdpUnavailableError) throw error;
    // Bao gồm lỗi DNS/TLS/network/JSON; không suy ra ALLOW.
    throw new PdpUnavailableError("PDP evaluation unavailable");
  } finally {
    clearTimeout(timer);
  }
}
```

**Điểm cần chú ý:**

- `response.ok` chỉ xác nhận thành công của lời gọi HTTP. Phải kiểm `body.decision === true` để cấp quyền.
- `AbortController` yêu cầu hủy phía client; việc hủy **không bảo đảm PDP phía xa đã dừng xử lý**.
- `serviceToken` dành cho giao tiếp PEP–PDP, cần bảo vệ và cấp scope phù hợp; không log token.
- Ví dụ cố tình **không tự retry** để làm rõ xử lý timeout. Có thể bọc hàm bằng retry giới hạn theo deadline, nhưng không retry hoặc fail open vô điều kiện.
- Nếu PDP trả `context` chứa obligations bắt buộc, hệ thống phải validate và thực thi chúng. Đoạn mẫu chỉ chấp nhận Boolean, **không phải PEP hoàn chỉnh cho mọi policy engine**.

### Handler phía server

```ts
async function getDocument(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req); // 401 nếu chưa xác thực
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);

  // Role/membership lấy từ server, không lấy từ req.body.
  const principal = await memberships.findActive({ actorId: actor.id, tenantId });
  if (!principal) throw new ForbiddenError();

  // Chỉ nạp object trong phạm vi tenant.
  const document = await documents.findOne({ id: documentId, tenantId });
  if (!document) throw new NotFoundError();

  let evaluation: AuthzDecision;
  try {
    evaluation = await evaluateWithDeadline({
      subject: {
        type: "user",
        id: actor.id,
        properties: {
          tenant_id: tenantId,
          roles: principal.roles
        }
      },
      action: { name: "document:read" },
      resource: {
        type: "document",
        id: tenantId + "/" + documentId,
        properties: {
          tenant_id: document.tenantId,
          owner_id: document.ownerId,
          state: document.state,
          version: document.version
        }
      },
      context: { tenant_id: tenantId }
    }, req.authzDeadlineMs, getPdpServiceToken());
  } catch (error) {
    // Lỗi PDP được ghi nội bộ, không biến thành DENY vì thiếu role.
    await auditPdpFailure({
      actorId: actor.id, tenantId, documentId, errorKind: classifyPdpError(error)
    });
    throw new ServiceUnavailableError("AUTHORIZATION_TEMPORARILY_UNAVAILABLE");
  }

  if (evaluation.decision !== true) {
    await auditDeny({ actorId: actor.id, tenantId, documentId });
    throw new ForbiddenError();
  }

  // Truy xuất lại với ràng buộc state/version nếu policy phụ thuộc vào chúng.
  // Cần chính sách nhất quán cho ACL/membership bị thu hồi giữa hai thời điểm.
  const current = await documents.findOne({
    id: documentId, tenantId, version: document.version
  });
  if (!current) throw new ConflictError();

  // Response chỉ chứa trường được phép; với field-level policy cần
  // serializer và obligations riêng trước khi phát dữ liệu.
  return res.json({ id: current.id, title: current.title });
}
```

**Giới hạn cố ý của ví dụ:** đây là khung minh họa, chưa bao gồm phân quyền field-level, nghĩa vụ audit/redaction bắt buộc, transaction nhất quán cho quyền bị thu hồi, hoặc luồng streaming. Trong ứng dụng thật, trách nhiệm đó cần được hoàn thiện theo policy. Một response từ PDP đến sau deadline **không được kích hoạt xử lý tiếp** khi handler đã ném lỗi.

### Không dùng `catch` để mặc định cấp quyền

```ts
// KHÔNG AN TOÀN:
const canRead = await pdp.canRead(subject, resource)
  .catch(() => true);

// AN TOÀN VỀ NGHĨA QUYỀN:
let canRead: boolean;
try {
  canRead = await pdp.canRead(subject, resource);
} catch {
  throw new ServiceUnavailableError();
}
if (canRead !== true) throw new ForbiddenError();
```

## 8. Retry, circuit breaker và bulkhead

### Retry có giới hạn

Retry có thể giúp vượt qua một lỗi mạng ngắn. Nhưng nếu nhiều service gọi PDP khi PDP đang quá tải, retry đồng loạt có thể tạo **retry storm**, khiến dịch vụ không phục hồi nổi.

Mẫu điều phối:

```text
remaining = requestDeadline - now
for attempt in 1..maxAttempts:
    if remaining <= reserveForBusinessLogic: fail closed
    try evaluate using min(perCallTimeout, remaining - reserve)
    if valid decision: return decision
    if non-retryable error: fail closed
    wait boundedBackoffWithJitter(attempt) if budget remains
fail closed
```

Một `DENY` hợp lệ không phải sự cố mạng; không nên retry để thử “săn” một quyết định `PERMIT` khác. Nếu hệ thống có chính sách thay đổi liên tục, request tiếp theo có thể đánh giá lại bình thường, nhưng không được xem thay đổi policy là lý do để lặp lời gọi vô hạn trong cùng request.

### Circuit breaker

Khi PDP lỗi liên tục, **circuit breaker** tạm dừng nhiều lời gọi vô ích:

| Trạng thái | Ý nghĩa | PEP nên làm gì? |
| --- | --- | --- |
| **Closed** | Cho phép gọi PDP và đo lỗi | Xử lý request bình thường |
| **Open** | Tỷ lệ lỗi/timeout vượt ngưỡng | Không gọi PDP chính; **fail closed hoặc chuyển sang evaluator dự phòng đáng tin** |
| **Half-open** | Cho một số probe giới hạn để kiểm tra phục hồi | Chỉ khép lại khi PDP hoạt động ổn định; không mặc định Allow |

Circuit breaker **không phải bộ quyết định quyền**. “Open” không có nghĩa “cho qua để hệ thống còn hoạt động”; nó chỉ điều chỉnh đường mạng và tải lên PDP.

### Bulkhead và giới hạn tải

PEP có thể giới hạn số lời gọi PDP đang chờ, queue length và connection pool để PDP chậm không làm cạn thread/connection của toàn bộ API. Khi đạt giới hạn, trả lỗi khả dụng phù hợp và chặn thao tác; không bỏ qua authorization cho request còn lại.

Với batch evaluation, cần giới hạn batch size và thời gian tối đa. Một kết quả `PERMIT` của phần tử này không cấp quyền cho phần tử khác khi PDP timeout hoặc trả kết quả thiếu.

## 9. Cache quyết định khi PDP timeout: cần rất cẩn trọng

Cache `PERMIT` giúp giảm latency nhưng có thể trở thành đường vượt quyền khi role, tenant membership, ACL, owner hoặc trạng thái resource đã đổi.

Ví dụ không an toàn:

```text
09:00 Lan có quyền update doc-42 ở tenant-A, state=DRAFT.
09:01 PEP cache PERMIT với key "user-17:document:update".
09:02 Quyền editor của Lan bị thu hồi; doc-42 chuyển IN_REVIEW.
09:03 PDP timeout.
09:03 PEP lấy PERMIT cũ từ cache => cập nhật trái policy.
```

Một cache decision cần xem xét **tất cả thuộc tính có thể thay đổi kết quả**:

| Chiều dữ liệu | Ví dụ |
| --- | --- |
| Actor | `issuer`, `subjectId`, loại principal |
| Tenant | Tenant đích, membership/version |
| Action | `document:read` khác `document:update` |
| Resource | ID, tenant, owner/ACL version, classification |
| Context | State, thời gian, auth strength, purpose |
| Policy | Policy version, thời điểm phát hành, revocation epoch |

Không có “một key cache chung an toàn cho mọi ứng dụng”. Nếu chính sách phụ thuộc vào thuộc tính động mà cache không biết khi nào thay đổi, tốt hơn **không tái sử dụng `PERMIT` trên đường rủi ro cao**.

### Được phép dùng cache khi nào?

Có thể sử dụng **fresh, scoped, validated decision** theo hợp đồng đã review với TTL ngắn, invalidation khi thay đổi quyền và đầy đủ điều kiện. Nếu thiết kế cho phép sử dụng cache khi PDP timeout, đó phải là **một chính sách resilience tường minh được đánh giá bảo mật**, không phải dòng `catch(() => cachedAllow)` vô điều kiện.

Phân biệt:

- **Cache hit còn hợp lệ theo policy:** PEP có thể dùng như một nguồn quyết định đã được chấp thuận nếu mọi tiền điều kiện đúng.
- **Stale `ALLOW` ngoài TTL hoặc thiếu ngữ cảnh:** không được dùng để mở quyền.
- **Stale `DENY`:** không làm lộ dữ liệu nhưng có thể gây từ chối nhầm; cần quản lý trải nghiệm và tính sẵn sàng.

Khi quyền bị thu hồi với yêu cầu hiệu lực tức thời, việc dùng cache `ALLOW` chỉ phù hợp nếu hệ thống có cơ chế invalidation/fencing bảo đảm yêu cầu thu hồi. Nếu không, **fail closed khi không thể làm mới quyết định**.

## 10. Failover và PDP dự phòng

Một hệ thống có thể bố trí nhiều PDP instance, vùng dự phòng hoặc policy evaluator local. Nhưng **dự phòng chỉ an toàn khi vẫn đánh giá cùng chính sách và thuộc tính hợp lệ**.

Điều kiện cần kiểm:

1. **Cùng policy version hoặc quy tắc tương thích được phê duyệt.** PDP dự phòng không được dùng bộ rule cũ cấp quyền đã thu hồi.
2. **Thuộc tính tin cậy và đủ mới.** Tenant membership, ACL và resource state phải có nguồn dữ liệu được phép sử dụng.
3. **Xác thực PEP–PDP** và TLS; không chuyển sang một URL ngoài danh sách đáng tin cậy.
4. **Phạm vi tenant và ID không đổi.** Không dùng định danh principal thiếu issuer hoặc scope.
5. **Giữ nguyên obligations.** `PERMIT` từ dự phòng vẫn phải được PEP thực thi đầy đủ.
6. **Deadline tổng không bị vượt.** Chỉ failover nếu còn ngân sách xử lý, tránh request treo.
7. **Audit và quan sát được** PDP nào, policy version nào đã được dùng.

Có thể dùng health check để chọn endpoint trước khi xử lý request. Nếu PDP chính timeout, chuyển sang instance dự phòng đáng tin là hợp lý **khi hợp đồng consistency đã rõ**; không nên chuyển sang “cho phép mặc định”.

### Break-glass không phải fail-open tự động

Một số hệ thống nhạy cảm cần luồng truy cập khẩn cấp (**break-glass**). Đây phải là **quyền và quy trình được định nghĩa từ trước**: xác thực mạnh, thời hạn ngắn, lý do bắt buộc, phê duyệt/giám sát và audit. Nó không có nghĩa rằng bất kỳ user nào cũng được vào khi PDP timeout. Nếu cơ chế khẩn cấp không thể xác minh các điều kiện tối thiểu, vẫn phải từ chối.

## 11. Timeout trong thao tác ghi và bài toán TOCTOU

**Time-of-check to time-of-use (TOCTOU)** là rủi ro dữ liệu thay đổi giữa lúc kiểm tra quyền và lúc thực thi. PDP chậm làm cửa sổ thời gian này lớn hơn.

Ví dụ:

```text
t1: PEP tải doc-42, state=DRAFT, owner=Lan.
t2: PEP hỏi PDP.
t3: Admin thu hồi quyền editor của Lan; reviewer submit tài liệu.
t4: PDP trả PERMIT dựa trên thuộc tính cũ.
t5: PEP UPDATE documents SET body=... WHERE id=doc-42.
=> Ghi trái policy nếu không có kiểm tra lại.
```

Biện pháp:

- Query tài nguyên có điều kiện `tenantId` từ đầu.
- Kiểm tra `state`, `version` và các điều kiện object ngay trong `UPDATE ... WHERE` hoặc transaction.
- Có chiến lược nhất quán cho membership/ACL bị thu hồi đồng thời; row lock hoặc transaction isolation tùy database và ràng buộc nghiệp vụ.
- Đối với thao tác chuyển trạng thái, ràng buộc transition nguồn → đích; không cho client tự gửi state cuối rồi ghi tự do.
- Nếu PDP hết deadline trong lúc request chưa commit, **không commit hành động chưa được cấp phép**.

Ví dụ SQL:

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :tenant_id
  AND owner_id = :actor_id
  AND state = 'DRAFT'
  AND version = :expected_version
RETURNING id, version;
```

Câu lệnh này minh họa kiểm tra bất biến theo state/owner/version ngay lúc ghi. Nó **chưa tự bảo đảm** membership/role vẫn còn hiệu lực khi quyền thay đổi đồng thời; ứng dụng cần policy và transaction phù hợp với yêu cầu thu hồi.

### Đã commit rồi thì không thể “hủy do PDP timeout”

Nếu hệ thống ghi dữ liệu **trước** khi nhận quyết định PDP rồi sau đó PDP timeout, trả `503` cho client không hoàn tác được tác dụng phụ. Đó là lỗi thứ tự thực thi. Hãy đảm bảo PEP kiểm tra quyền trước điểm không thể đảo ngược, hoặc đưa toàn bộ luồng vào cơ chế transaction/authorization đã được thiết kế để không commit trước Permit.

Các tác dụng phụ ngoài database như gửi email, phát event hoặc gọi API thanh toán cần cơ chế giao dịch/outbox/idempotency theo hợp đồng. Không khởi động job nền nhạy cảm rồi hy vọng kết quả PDP đến sau sẽ sửa được mọi tác động.

## 12. Timeout khi export, stream và background job

### Xuất dữ liệu theo lô

Một API export có thể:

1. Kiểm tra quyền `document:export` trước khi **tạo job**.
2. Worker kiểm tra lại quyền, tenant và phạm vi object/field ở thời điểm **thực thi**.
3. Kiểm tra quyền phù hợp khi **phát hoặc tải artifact**.

Nếu PDP timeout ở bất kỳ điểm kiểm tra bắt buộc nào, không cho qua chỉ vì job đã được queue hoặc vì worker là service nội bộ. Không tạo file tải xuống công khai khi chưa bảo đảm phạm vi dữ liệu và obligations bắt buộc.

### Streaming response

Khi HTTP response đã phát byte đầu tiên, server không thể “thu hồi” nội dung đã gửi. Do đó các quyết định và ràng buộc **bắt buộc cho dữ liệu sẽ được stream** phải được xác minh trước khi phát dữ liệu; với stream dài, chính sách cần định nghĩa có tái kiểm tra theo chunk/thời gian hay không. Nếu kiểm tra quyền chậm hoặc timeout trước bước đầu, không được mở stream dữ liệu nhạy cảm để chờ.

### URL tải xuống đã ký

Một signed URL còn hiệu lực có thể được dùng dù session user bị thu hồi sau khi cấp link. Khi chính sách yêu cầu kiểm soát tải theo thời điểm, cần URL TTL ngắn, phạm vi hẹp, kiểm tra khi cấp URL và cân nhắc cơ chế thu hồi. PDP timeout lúc xin link mới không được dẫn đến phát URL không kiểm tra quyền.

### Job đã xử lý một phần

Một worker có thể đã tạo tệp tạm private rồi timeout khi kiểm tra quyền phát hành. Không được đánh dấu `COMPLETED` hoặc đưa link public; giữ artifact ở trạng thái cách ly, có cơ chế xóa, retry có kiểm soát và audit. Idempotency key giúp tránh trùng tệp/sự kiện khi queue gửi lại job.

## 13. Mã lỗi, thông báo và kiểm toán

| Tình huống | Phản hồi ứng dụng gợi ý | Ghi chú |
| --- | --- | --- |
| Chưa xác thực khi API yêu cầu đăng nhập | `401 Unauthorized` | Authentication chưa thành công |
| PDP trả `DENY` hợp lệ | `403 Forbidden` hoặc `404` phù hợp | Không tiết lộ object nếu actor không có quyền biết |
| PDP timeout / không thể kết nối | `503 Service Unavailable` hoặc lỗi 5xx phù hợp | Không đánh đồng với DENY; có thể gợi ý thử lại |
| Gateway hết hạn chờ upstream PDP | `504 Gateway Timeout` nếu kiến trúc áp dụng | Tránh suy rằng mã này tự chứng minh lỗi quyền |
| PDP trả body sai hoặc thiếu thuộc tính bắt buộc | 5xx phù hợp | Lỗi tích hợp/đánh giá, fail closed |
| Resource đổi sau `PERMIT` | `409 Conflict` hoặc `412 Precondition Failed` khi dùng ETag | Sau khi bảo vệ thông tin resource |

Thông báo bên ngoài nên trung tính, ví dụ:

```json
{
  "error": "AUTHORIZATION_TEMPORARILY_UNAVAILABLE",
  "message": "Không thể xác minh quyền truy cập lúc này. Vui lòng thử lại.",
  "requestId": "req-7f2"
}
```

Không đưa token, tên rule bí mật, đầy đủ thuộc tính PIP, tenant khác hoặc trạng thái tài liệu chưa được phép biết vào response. Client có thể thông báo lỗi và đề nghị retry sau, nhưng không được tự thay đổi policy hoặc ẩn lớp kiểm tra quyền.

### Audit phân biệt quyết định và lỗi hạ tầng

Một event vận hành minh họa:

```json
{
  "eventType": "authorization_evaluation_failed",
  "requestId": "req-7f2",
  "actorId": "user-17",
  "tenantId": "tenant-A",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc-42",
  "outcome": "NOT_EXECUTED",
  "reasonCode": "PDP_TIMEOUT",
  "policyDecision": "UNAVAILABLE",
  "durationMs": 350
}
```

`policyDecision: UNAVAILABLE` trong ví dụ là **mã nội bộ do ứng dụng định nghĩa**, không phải một quyết định `DENY` chuẩn của PDP. Cần phân biệt:

- **Policy denial:** có quyết định từ chối hợp lệ.
- **Infrastructure failure:** không có quyết định đáng tin do timeout.
- **Enforcement result:** thao tác được thực hiện, bị chặn hay xung đột dữ liệu.

Nếu ghi audit là obligation bắt buộc trước khi phát hành dữ liệu, bản thân sự cố ghi audit cũng cần được xử lý fail closed theo hợp đồng. Không log toàn bộ request body chứa dữ liệu nhạy cảm chỉ để chẩn đoán timeout.

## 14. Metrics và cảnh báo

Những chỉ số hữu ích:

| Chỉ số | Dùng để phát hiện |
| --- | --- |
| `pdp_request_duration_seconds` | Phân bố latency, P95/P99 tăng cao |
| `pdp_requests_total{result="timeout"}` | Tỷ lệ timeout |
| `pdp_requests_total{result="deny"}` | Từ chối hợp lệ; không nên gộp với timeout |
| `pdp_requests_total{result="invalid"}` | Response sai schema hoặc cấu hình |
| `authz_enforcement_total{outcome="blocked_dependency"}` | Request bị chặn do PDP không sẵn sàng |
| `pdp_circuit_breaker_state` | Mức độ mở/đóng circuit |
| `pdp_failover_total` | Số lần chuyển sang PDP dự phòng |
| `pdp_cache_decision_total` | Cache hit/miss theo nhóm và policy version |

Các tên metric là **gợi ý**, không phải tiêu chuẩn bắt buộc. Không đặt `userId`, `resourceId`, token hoặc dữ liệu cá nhân làm label có cardinality lớn. Sử dụng trace/correlation ID và log có phân quyền để điều tra chi tiết.

### Tín hiệu vận hành

- Timeout tăng đồng thời với độ trễ PIP/database → có thể PDP đang chờ thuộc tính.
- Timeout tăng sau khi phát hành policy mới → có thể policy đánh giá tốn thời gian hoặc thiếu index.
- Retry và số kết nối tăng trong khi số decision thành công giảm → có nguy cơ retry storm.
- Tỷ lệ `DENY` không tăng nhưng số lỗi `5xx` tăng → lỗi khả dụng, không phải đột nhiên user mất quyền.

Cần alert theo tỷ lệ lỗi, độ trễ và tác động đến nghiệp vụ; tránh việc “khắc phục sự cố” bằng một cấu hình `defaultAllow=true`.

## 15. Kiểm thử xử lý PDP timeout

Chuẩn bị môi trường thử:

- Lan là `editor` trong tenant A, có quyền sửa `doc-A-1` ở `DRAFT`.
- Minh là `viewer` tại tenant A, không có `document:update`.
- Tenant B có `doc-B-1`; Lan không có membership tenant B.
- PDP giả lập có thể trả `PERMIT`, `DENY`, timeout, lỗi HTTP, body sai hoặc kết quả đến muộn.
- Có database và audit/test double để xác minh **side effect**.

| Ca kiểm thử | Mô phỏng | Kết quả mong đợi |
| --- | --- | --- |
| `PERMIT` đúng hạn | PDP cho Lan sửa A1 trước deadline | PEP tiếp tục khi state/quyền còn hợp lệ |
| `DENY` đúng hạn | Minh xin sửa A1 | `403`/`404` theo policy; không có cập nhật |
| Timeout | PDP không trả lời trong ngưỡng | Fail closed, lỗi 5xx phù hợp, DB không đổi |
| Phản hồi muộn | PDP trả `PERMIT` sau khi deadline hết | Request cũ không commit và không tự kích hoạt lại |
| Mạng bị ngắt | DNS/TLS/connection reset | Không cấp quyền; phân loại lỗi |
| HTTP lỗi | PDP trả `500` hoặc `503` | Không coi là `PERMIT` |
| Body sai | HTTP `200` nhưng `decision` thiếu/không phải Boolean | Fail closed |
| Boolean false | HTTP `200` với `decision:false` | DENY hợp lệ, không nhầm với timeout |
| Deadline đã hết | Ngân sách request không đủ trước khi gọi PDP | Không gọi dài vô ích, chặn |
| Retry có giới hạn | 1 lần timeout, lần 2 trả kết quả trong ngân sách | Kết quả chỉ được dùng nếu đúng deadline/contract |
| Retry storm | Nhiều request đồng thời khi PDP lỗi | Giới hạn tải, không mở quyền |
| Circuit open | Breaker mở do timeout liên tiếp | Không gọi PDP chính; chặn hoặc dùng dự phòng tin cậy |
| Dự phòng lỗi policy version | PDP secondary có policy cũ | Không cấp quyền theo rule cũ ngoài hợp đồng |
| Cache `ALLOW` stale | Role Lan bị thu hồi, PDP timeout | Không dùng Permit cũ sai phạm vi |
| Cache key sai tenant | Có Permit tenant A, request tenant B | Không tái sử dụng kết quả A |
| State đổi trong lúc chờ | A1 chuyển `DRAFT -> IN_REVIEW` | Không update trái state dù PDP từng trả Permit |
| Object ngoài tenant | Lan gọi tài liệu B, PDP timeout | Không tải/trả dữ liệu B |
| Export job | PDP timeout khi worker phát file | Không phát artifact/link ngoài quyền |
| Response stream | PDP timeout trước byte đầu tiên | Không gửi dữ liệu nhạy cảm |
| Mandatory obligation | Audit/redaction bắt buộc bị lỗi | Không phát dữ liệu trái policy |
| Audit | Timeout và DENY ở hai request | Ghi đúng reason code; không gộp lỗi hạ tầng thành DENY |

### Bài kiểm thử race condition

1. Request A của Lan bắt đầu hỏi quyền sửa `doc-A-1`.
2. PDP bị delay; trong lúc đó request B thay `state` từ `DRAFT` sang `IN_REVIEW` hoặc thu hồi role Lan.
3. PDP trả `PERMIT` ngay trước deadline hoặc sau deadline.
4. **Kỳ vọng:** nếu sau deadline, A dừng mà không ghi; nếu trước deadline nhưng dữ liệu/quyền đã không còn hợp lệ, A vẫn không được cập nhật trái policy.

Kiểm thử cần assert cả **HTTP response, database, hàng đợi, file tạm, signed URL và audit**, không chỉ kiểm tra exception đã ném. Fault injection nên được thực hiện trong môi trường được kiểm soát với service giả lập, không làm gián đoạn PDP production.

### Kiểm thử thuộc tính bất biến

Một bất biến mạnh:

```text
Nếu request cần PDP để cấp quyền
và không nhận được PERMIT hợp lệ trong thời hạn:
    protectedSideEffects == 0
    protectedDataReleased == 0
```

Thử nhiều actor × tenant × resource × action với các lỗi timeout, mạng, payload hỏng và circuit breaker để bảo đảm không xuất hiện đường mặc định Allow trong controller, worker hoặc middleware phụ.

## 16. Những sai lầm thiết kế hay gặp

**1. `catch(() => true)` khi PDP lỗi.** Biến mọi lỗi kết nối thành quyền truy cập.

**2. Coi timeout là một `DENY` thông thường trong telemetry.** Làm mất tín hiệu về sự cố hạ tầng và gây khó điều tra, dù thao tác vẫn cần bị chặn.

**3. Chỉ kiểm tra HTTP 200.** PDP có thể trả `200` với `decision:false`; HTTP lỗi hoặc body hỏng cũng không tạo Permit.

**4. Không giới hạn deadline.** Request treo lâu, cạn tài nguyên và làm trầm trọng thêm lỗi.

**5. Retry vô hạn.** Gây retry storm, tăng latency, đẩy PDP vào tình trạng quá tải.

**6. Circuit breaker mở thành “cho tất cả qua”.** Đây là fail open trá hình.

**7. Tái sử dụng cache Permit hết hạn.** Role, ACL, tenant hoặc trạng thái đã thay đổi nhưng quyền cũ còn tác dụng.

**8. PDP dự phòng dùng policy/thuộc tính quá cũ.** Failover mạng thành công nhưng quyết định không đúng chính sách đang có hiệu lực.

**9. Commit trước khi kiểm tra quyền.** PDP timeout sau khi gửi email, xóa tài liệu hoặc tạo export; response lỗi không khôi phục tác dụng phụ.

**10. Bỏ qua kiểm tra quyền ở worker nội bộ.** Request HTTP được bảo vệ nhưng job nền vẫn xử lý khi PDP không sẵn sàng.

**11. Lộ metadata trong lỗi timeout.** Client nhận policy ID, tenant/owner khác hoặc token service.

**12. Nhầm authentication với authorization.** User đã đăng nhập không có nghĩa được phép khi PDP không trả lời.

## 17. Checklist triển khai

- PEP có **chỉ tiếp tục khi nhận Permit hợp lệ** không? Mọi lỗi timeout/parse/network đều chặn?
- Đã phân biệt `DENY` của policy với timeout/`Indeterminate` trong log và HTTP response chưa?
- Timeout PDP có nằm trong request deadline, có giới hạn kết nối, read timeout và hủy request không?
- Retry có số lần tối đa, jitter và dừng khi hết ngân sách không? Có tránh retry action nghiệp vụ gây tác dụng phụ trùng không?
- Circuit breaker, bulkhead và PDP dự phòng có duy trì nguyên tắc fail closed không?
- Cache decision có key đủ subject, action, tenant, resource, context, policy version và chính sách thu hồi không?
- PEP có bảo đảm role, membership, ACL, owner, state được lấy từ nguồn tin cậy không?
- Cập nhật database có ràng buộc tenant, owner/ACL, state, version để tránh TOCTOU không?
- Export, streaming, job nền và signed URL có chặn phát dữ liệu khi thiếu quyền đáng tin không?
- Nghĩa vụ bắt buộc như audit/redaction có được hoàn tất trước khi phát hành không?
- Metrics có tách timeout, network error, invalid response, decision DENY và side effect thực tế không?
- Bộ test đã giả lập PDP chậm, phản hồi muộn, circuit open, cache stale, failover, race condition và cross-tenant chưa?

## Tổng kết

**Xử lý timeout của PDP** không chỉ là đặt số mili-giây cho một HTTP client. Đây là một phần của thiết kế **fail-safe authorization**: authentication có thể thành công nhưng nếu PEP không nhận được **`PERMIT` đáng tin, kịp thời và còn áp dụng được**, thao tác nhạy cảm **không được thực thi**. Timeout cần được phân biệt với `DENY`, được quản lý bằng deadline, retry giới hạn, circuit breaker, khả năng dự phòng có kiểm soát, cache an toàn và quan sát vận hành. Khi kết hợp các cơ chế ấy với kiểm tra **subject – action – resource – context**, RBAC/ABAC, cô lập tenant, quyền object, transaction chống TOCTOU và kiểm thử lỗi có tác dụng phụ, hệ thống giữ được nguyên tắc **deny by default** mà vẫn có thể chủ động cải thiện tính sẵn sàng.
