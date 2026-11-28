# Centralized authorization log: nhật ký phân quyền tập trung

## 1. Nhật ký phân quyền tập trung ghi lại điều gì?

Trong một hệ thống có nhiều API, dịch vụ và tenant, câu hỏi **“Ai đã được phép hoặc bị từ chối thực hiện hành động nào, trên tài nguyên nào, theo chính sách nào, vào lúc nào?”** không thể được trả lời đáng tin cậy chỉ bằng access log HTTP. Một yêu cầu có thể trả về `200` nhưng đã bỏ qua kiểm tra quyền; ngược lại, một yêu cầu trả về `500` có thể đã **được cấp quyền** rồi mới thất bại vì lỗi nghiệp vụ.

**Centralized authorization log** là cơ chế thu thập, chuẩn hóa và lưu trữ tập trung các **quyết định phân quyền** do hệ thống đưa ra. Mỗi sự kiện cần phản ánh tối thiểu bốn thành phần của quyết định:

- **Subject (chủ thể):** người dùng, tài khoản dịch vụ, tác nhân được ủy quyền hoặc tiến trình đang yêu cầu quyền.
- **Action (hành động):** `document:read`, `invoice:approve`, `member:invite`, `report:export`…
- **Resource (tài nguyên):** đối tượng hoặc tập đối tượng cụ thể, gắn với phạm vi tenant/organization nếu có.
- **Context (ngữ cảnh):** điều kiện liên quan đến quyết định, chẳng hạn tenant hiện hành, thời điểm, cấp độ xác thực, trạng thái đối tượng hoặc chính sách áp dụng.

Một hệ thống phân quyền có thể kết hợp **RBAC** (vai trò), **ABAC** (thuộc tính), kiểm tra **quyền trên đối tượng** và ranh giới **tenant**. Nhật ký tập trung phải cho phép điều tra các quyết định này ngay cả khi chúng phát sinh ở nhiều service khác nhau. Nó phục vụ kiểm toán, phân tích sự cố, phát hiện lạm dụng và kiểm chứng chính sách; bản thân nó **không thay thế bước kiểm tra quyền trên server**.

### Phân biệt những loại log liên quan

| Loại bản ghi | Ví dụ | Trả lời câu hỏi |
|---|---|---|
| Authentication log | Token hết hạn, đăng nhập bằng MFA thành công | Chủ thể được xác thực ra sao? |
| Authorization decision log | `DENY` khi user đọc tài liệu thuộc tenant khác | Quyết định cấp quyền là gì, dựa trên căn cứ nào? |
| HTTP/access log | `GET /documents/42` trả `403` trong 18 ms | Request nào đã đi qua endpoint và phản hồi thế nào? |
| Business audit log | Hóa đơn chuyển từ `PENDING` sang `APPROVED` | Thao tác nghiệp vụ nào thực sự được thực hiện? |

Các log trên **bổ trợ** nhau. Chẳng hạn, `ALLOW` chỉ khẳng định yêu cầu vượt qua kiểm tra quyền tại thời điểm đánh giá; nó không chứng minh thao tác đã thực hiện thành công. Phải liên kết thêm business audit log nếu cần xác nhận dữ liệu đã thay đổi.

## 2. Ghi log ở đâu trong luồng xử lý?

Một thiết kế thường dùng ba vai trò:

- **Policy Enforcement Point (PEP):** điểm chặn thực thi quyền, ví dụ middleware, service method hoặc lớp truy cập dữ liệu; chỉ cho phép thao tác tiếp tục khi nhận được `ALLOW` hợp lệ.
- **Policy Decision Point (PDP):** thành phần đánh giá chính sách, có thể là thư viện tại chỗ hoặc dịch vụ riêng.
- **Authorization event collector:** nhận sự kiện quyết định qua kênh bền vững, chuẩn hóa và đưa về kho log trung tâm.

```mermaid
flowchart TD
    A[Client / service caller] --> B[API / service: PEP]
    B --> C[PDP: evaluate subject + action + resource + context]
    C --> D{Decision?}
    D -->|ALLOW| E[Tiếp tục thao tác nghiệp vụ]
    D -->|DENY / ERROR| F[Chặn thao tác]
    C --> G[Tạo authorization decision event]
    G --> H[Outbox / durable queue]
    H --> I[Collector: validate + normalize + deduplicate]
    I --> J[(Central log store)]
    J --> K[Audit / incident investigation / alerts]
```

**Nguyên tắc quan trọng:** các phép kiểm tra quyền diễn ra ở server và tại mọi đường vào nhạy cảm (API, background job, consumer, export, truy vấn dữ liệu). Không phụ thuộc vào việc frontend đã ẩn nút hay gateway đã kiểm tra trước đó. Khi PEP xử lý một quyết định, nó tạo sự kiện có cùng mã tương quan với request; đường truyền log nên được thiết kế để sự cố thu thập log không vô tình biến `DENY` thành `ALLOW`.

Việc ghi một event ở gateway có thể cần thiết, nhưng **không đủ** nếu quyền phụ thuộc `document.ownerId`, tenant của bản ghi hoặc trạng thái nghiệp vụ mà chỉ service/repository mới biết. Mỗi nơi đưa ra **quyết định thực sự** phải có cách ghi nhận quyết định đó. Với một request gọi nhiều policy check, có thể có nhiều authorization events cùng `trace_id` và `request_id`.

## 3. Chuẩn hóa schema sự kiện

Nếu mỗi nhóm tự ghi log như `permission=false`, `forbidden` hoặc `notAllowed`, rất khó tìm kiếm thống nhất. Nên xác định **schema có phiên bản**, phân loại rõ các trường bắt buộc và các trường mở rộng.

| Trường | Ý nghĩa / lưu ý |
|---|---|
| `event_id`, `schema_version` | Định danh duy nhất để khử trùng lặp; phiên bản hợp đồng dữ liệu. |
| `occurred_at`, `received_at` | Thời điểm quyết định và thời điểm hệ thống log tiếp nhận; dùng UTC với timezone rõ ràng. |
| `trace_id`, `request_id` | Nối các quyết định giữa API, service và kho dữ liệu. |
| `subject.id`, `subject.type` | ID ổn định của user/service; không ghi token hay thông tin đăng nhập. |
| `subject.roles` | Snapshot vai trò tại thời điểm đánh giá nếu cần; phải cân nhắc kích thước và dữ liệu nhạy cảm. |
| `tenant_id` | Tenant đang được yêu cầu; phân biệt với tenant sở hữu tài nguyên khi cần. |
| `action` | Tên quyền chuẩn hóa, nên theo dạng `resource:operation`. |
| `resource.type`, `resource.id`, `resource.tenant_id` | Loại và ID của tài nguyên, ranh giới tenant; hạn chế ghi tên/chi tiết nhạy cảm. |
| `decision` | `ALLOW`, `DENY`, hoặc `ERROR` nếu không thể đánh giá chính sách. |
| `reason_code` | Mã lý do có kiểm soát, chẳng hạn `TENANT_MISMATCH`, `ROLE_MISSING`, `POLICY_UNAVAILABLE`. |
| `policy.id`, `policy.version` | Chính sách/rule và phiên bản đã quyết định; giúp kiểm tra thay đổi theo thời gian. |
| `enforcement_point`, `service`, `environment` | Vị trí kiểm tra, service và môi trường phát sinh. |
| `context_summary` | Chỉ các thuộc tính **thật sự liên quan** và đã được lọc, ví dụ `mfa_level`, `ownership_match`; tránh dump context nguyên gốc. |

Ví dụ một lần truy cập bị từ chối vì vượt ranh giới tenant:

```json
{
  "event_id": "8c19d9a5-5b10-4918-87ba-90cbcf1e5da7",
  "schema_version": "1.0",
  "occurred_at": "2026-11-28T09:15:30.124Z",
  "trace_id": "trace-c37e15",
  "request_id": "req-7f31",
  "service": "document-service",
  "environment": "production",
  "enforcement_point": "DocumentService.readById",
  "subject": { "id": "user-104", "type": "user", "roles": ["viewer"] },
  "tenant_id": "tenant-A",
  "action": "document:read",
  "resource": {
    "type": "document",
    "id": "doc-42",
    "tenant_id": "tenant-B"
  },
  "decision": "DENY",
  "reason_code": "TENANT_MISMATCH",
  "policy": { "id": "documents.read", "version": "2026-11-12.3" },
  "context_summary": { "same_tenant": false, "ownership_match": false }
}
```

Trong ví dụ này, danh tính người dùng đã biết, nhưng user thuộc `tenant-A` đang xin đọc tài liệu của `tenant-B`. Từ chối phải được thực thi **trước truy vấn trả nội dung** hoặc ngay tại tầng truy vấn có ràng buộc tenant. Một log `DENY` đẹp vẫn vô ích nếu service đã rò rỉ dữ liệu trước khi ghi log.

### Chú ý về kết quả và mã HTTP

`DENY` là kết quả **đánh giá quyền**, không đồng nghĩa máy chủ buộc phải trả `403`. Khi chưa được xác thực, API thường trả `401` và ghi một authentication event tương ứng. Khi tài nguyên tồn tại nhưng không muốn tiết lộ sự tồn tại của nó, API có thể trả `404`; authorization event vẫn có thể là `DENY` với mã lý do nội bộ. Nếu PDP lỗi hoặc hết hạn, ghi `ERROR` và áp dụng chính sách **fail closed** cho hành động được bảo vệ; không ghi nhầm `ALLOW` hoặc tự chuyển `ERROR` thành `DENY` mà mất thông tin điều tra.

Không ghi nguyên văn policy expression, câu SQL, JWT, API key, cookie, email, địa chỉ IP hoặc trường dữ liệu cá nhân nếu không có nhu cầu kiểm toán rõ ràng. Có thể dùng ID nội bộ/pseudonym và đặt thời gian lưu trữ riêng cho trường nhạy cảm.

## 4. Ví dụ tích hợp tại điểm thực thi

Giả sử hệ thống quản lý tài liệu cho phép xem tài liệu khi user thuộc đúng tenant và có vai trò phù hợp hoặc sở hữu tài liệu. Mọi endpoint đọc tài liệu phải gọi cùng một cơ chế kiểm tra, kể cả endpoint tải xuống và background task.

Đoạn TypeScript sau minh họa **cách gắn sự kiện với quyết định**, lược bỏ phần adapter HTTP và triển khai queue thực tế:

```ts
type Decision = "ALLOW" | "DENY" | "ERROR";

type AuthorizationResult = {
  decision: Decision;
  reasonCode: string;
  policyId: string;
  policyVersion: string;
};

type ReadDocumentInput = {
  subjectId: string;
  subjectTenantId: string;
  subjectRoles: string[];
  documentId: string;
  documentTenantId: string;
  traceId: string;
  requestId: string;
};

async function readDocument(input: ReadDocumentInput) {
  // Trong ứng dụng thực, hàm này chỉ nhận tenant/tài nguyên đã tra cứu
  // qua đường dữ liệu đáng tin cậy, không tin tenant từ client.
  let result: AuthorizationResult;
  try {
    result = await evaluateDocumentReadPolicy(input);
  } catch {
    result = {
      decision: "ERROR",
      reasonCode: "POLICY_UNAVAILABLE",
      policyId: "documents.read",
      policyVersion: "unknown"
    };
  }

  // enqueueAuthorizationEvent phải dùng cơ chế có bảo đảm độ bền phù hợp
  // (ví dụ outbox/queue), được giám sát và có retry, không ghi token/raw PII.
  await enqueueAuthorizationEvent({
    event_id: crypto.randomUUID(),
    schema_version: "1.0",
    occurred_at: new Date().toISOString(),
    trace_id: input.traceId,
    request_id: input.requestId,
    service: "document-service",
    enforcement_point: "DocumentService.readDocument",
    subject: { id: input.subjectId, type: "user" },
    tenant_id: input.subjectTenantId,
    action: "document:read",
    resource: {
      type: "document",
      id: input.documentId,
      tenant_id: input.documentTenantId
    },
    decision: result.decision,
    reason_code: result.reasonCode,
    policy: { id: result.policyId, version: result.policyVersion }
  });

  if (result.decision !== "ALLOW") {
    throw new ForbiddenError("Không có quyền truy cập tài liệu");
  }

  // Ở đây repository vẫn phải bảo đảm ràng buộc tenant/đối tượng.
  return documentRepository.findAuthorizedById(
    input.documentId,
    input.subjectTenantId
  );
}
```

Hàm trên mang tính **minh họa**: `evaluateDocumentReadPolicy`, `enqueueAuthorizationEvent`, `ForbiddenError` và repository phải được cài đặt theo hệ thống cụ thể. Đối với thao tác nhạy cảm, cần quy định rõ điều gì xảy ra khi không thể lưu sự kiện vào kênh bền vững: một số yêu cầu kiểm toán buộc phải **dừng thao tác**, trong khi hệ thống khác cho phép tiếp tục với outbox cục bộ và cảnh báo. Dù chọn chính sách nào, **lỗi logging không được phép làm thay đổi quyết định `DENY`/`ERROR` thành cấp quyền**.

Một điểm dễ bỏ sót là thao tác đọc metadata để kiểm tra `ownerId` hoặc `tenantId`. Tra cứu này phải sử dụng nguồn tin cậy và không tự tiết lộ nội dung tài nguyên. Với thao tác chỉnh sửa dữ liệu, có thể cần ràng buộc tenant/owner trong chính câu lệnh cập nhật để tránh **TOCTOU** (tài nguyên hoặc quyền thay đổi giữa thời điểm kiểm tra và thời điểm dùng).

## 5. Tập trung log từ nhiều service: độ tin cậy và tính toàn vẹn

Tập trung không đơn thuần là gửi chuỗi log đến một dashboard. Collector cần nhận **event có cấu trúc**, validate schema, chuẩn hóa UTC, bổ sung `received_at`, khử trùng lặp và áp dụng chính sách bảo vệ.

Một luồng triển khai thực tế có thể gồm:

1. **Tại PEP/PDP:** phát sinh event ngay khi có kết quả đánh giá. Cấp `event_id` trước khi gửi và giữ nguyên ID khi retry.
2. **Tại kênh vận chuyển:** dùng outbox hoặc durable queue tùy SLA để giảm nguy cơ mất log khi service/collector gặp sự cố. Với outbox, ghi nhận event vào transaction phù hợp rồi chuyển đi sau.
3. **Tại collector:** kiểm tra `schema_version`, từ chối hoặc cách ly bản ghi lỗi, đảm bảo xử lý lặp an toàn (at-least-once + dedup theo `event_id`). Không tự đoán trường quyền bị thiếu.
4. **Tại kho lưu trữ:** phân quyền đọc theo nhiệm vụ kiểm toán, mã hóa khi truyền/lưu, đặt chính sách retention và bảo vệ khỏi sửa/xóa trái phép.
5. **Tại giám sát:** theo dõi tỷ lệ giao log, độ trễ `received_at - occurred_at`, lượng event lỗi schema, queue backlog, dead-letter queue và tình trạng mất nguồn event.

Với yêu cầu kiểm toán nghiêm ngặt, kho append-only, WORM/immutable storage hoặc cơ chế chống sửa đổi và dấu vết truy cập giúp tăng khả năng chứng minh tính toàn vẹn. Cần quản lý khóa và quyền xóa theo chính sách tổ chức; **centralized** tự nó không bảo đảm log bất biến.

Một số quyết định vận hành quan trọng:

| Rủi ro | Biện pháp |
|---|---|
| Queue hoặc collector ngừng hoạt động | Buffer/outbox bền vững, retry có backoff, giám sát backlog, cảnh báo khi vượt ngưỡng. |
| Retry tạo sự kiện trùng | Giữ nguyên `event_id`, xử lý idempotent tại collector. |
| Service dùng đồng hồ lệch | Lưu cả `occurred_at` và `received_at`; dùng UTC và đồng bộ thời gian. |
| Burst lớn do tấn công quét quyền | Điều tiết tải, phân vùng lưu trữ, ưu tiên bảo toàn `DENY` và `ERROR` quan trọng. |
| Thay đổi policy làm khó điều tra | Lưu policy ID/version và duy trì lịch sử phiên bản policy đủ thời gian kiểm toán. |
| Tenant này nhìn thấy log tenant khác | Áp dụng authorization cho chính hệ thống truy vấn log và kiểm tra tenant tại server. |

Đối với các quyết định bảo mật bắt buộc phải kiểm toán, **không lấy mẫu ngẫu nhiên `DENY`/`ERROR`** chỉ để tiết kiệm dung lượng. Có thể tổng hợp số liệu quan sát, nhưng phải duy trì dấu vết quyết định gốc theo yêu cầu bảo mật và pháp lý áp dụng. Việc giữ toàn bộ `ALLOW` hay áp dụng sampling cũng cần được quyết định theo mục tiêu kiểm toán cụ thể, tránh suy đoán rằng mọi event đều có thể bỏ bớt.

## 6. An toàn dữ liệu ngay trong hệ thống log

Authorization log thường nhạy cảm: nó có thể tiết lộ ai đang sở hữu tài liệu nào, cấu trúc tenant, quyền của tài khoản đặc quyền và quy tắc truy cập. Bởi vậy, kho log tập trung cũng là **tài nguyên cần phân quyền**.

- **Thu thập tối thiểu:** dùng mã lý do có kiểm soát và snapshot thuộc tính cần thiết, không lưu toàn bộ request body, token, password, cookie hay chính sách chứa secret.
- **Quyền truy cập:** auditor xem dữ liệu cần thiết; đội vận hành xem thống kê đã giảm chi tiết; truy vấn xuyên tenant yêu cầu quyền và dấu vết riêng. Kiểm tra cả API search/export log.
- **Bảo vệ toàn vẹn:** hạn chế quyền sửa/xóa của ứng dụng nguồn; log truy cập và thay đổi cấu hình hệ thống log.
- **Vòng đời dữ liệu:** retention theo độ nhạy và yêu cầu tổ chức; có quy trình xử lý dữ liệu cá nhân, archive, xóa hợp lệ và khôi phục bản sao.
- **Tránh log injection:** truyền event qua schema/serializer và escape đúng cách khi hiển thị; không ghép chuỗi từ input người dùng để tạo dòng log.

**Ví dụ:** thay vì ghi `reason = "Alice không thể đọc bảng lương tháng 11 của Bob"`, dùng `reason_code = "OWNER_MISMATCH"`, `subject.id`, `resource.id` và `policy.version`. Người điều tra có quyền có thể tra cứu hệ thống dữ liệu gốc qua quy trình được kiểm soát, trong khi dashboard chung không lộ nội dung tài liệu.

## 7. Từ log đến điều tra và cảnh báo

Để truy vết một sự kiện bảo mật, bắt đầu từ `trace_id` hoặc `request_id`, tìm tất cả authorization events theo dòng thời gian, kiểm tra `decision`, `reason_code`, `policy.version` và tenant của resource. Sau đó đối chiếu access log và business audit log để trả lời: **quyết định có được thực thi không, và dữ liệu có bị truy cập/thay đổi không?**

Ví dụ truy vấn phân tích dạng SQL (tên bảng/cột chỉ mang tính minh họa):

```sql
SELECT
    subject_id,
    tenant_id,
    COUNT(*) AS denied_attempts,
    COUNT(DISTINCT resource_tenant_id) AS target_tenants
FROM authorization_events
WHERE occurred_at >= :window_start
  AND occurred_at < :window_end
  AND decision = 'DENY'
  AND reason_code = 'TENANT_MISMATCH'
GROUP BY subject_id, tenant_id
HAVING COUNT(*) >= :alert_threshold;
```

Kết quả giúp phát hiện một subject liên tục thử chạm tới tài nguyên tenant khác. Điều này có thể là cấu hình client sai hoặc hành vi dò quét: cần kiểm tra ngữ cảnh trước khi kết luận. Không hiển thị chi tiết tenant đích cho người không có quyền.

Các tín hiệu đáng theo dõi gồm tăng đột biến `DENY`, `ERROR` khi PDP không sẵn sàng, dùng quyền đặc biệt/break-glass, thay đổi policy kéo theo biến động tỷ lệ `ALLOW`, nhiều lần truy cập chéo tenant, và **điểm thực thi không còn phát event**. Sự vắng mặt của log có thể là sự cố thu thập chứ không chứng minh rằng không có request.

## 8. Kiểm thử end-to-end và các lỗi thường gặp

Kiểm thử cả **quyết định thực tế**, **phản hồi** và **event được lưu tập trung**. Nếu chỉ assert mã HTTP mà không kiểm tra log, có thể bỏ sót các lỗ hổng quan sát; nếu chỉ assert log, có thể bỏ sót lỗ hổng thực thi.

| Tình huống | Kết quả phải kiểm tra |
|---|---|
| User có vai trò phù hợp, đúng tenant, đúng object | PEP cho phép; event `ALLOW` có đủ subject/action/resource/policy version. |
| User không có vai trò hoặc thuộc tính bắt buộc | Không lộ dữ liệu; event `DENY` với reason code đúng. |
| User truy cập object của tenant khác qua ID đoán được | Server chặn ở đường truy cập dữ liệu; log phản ánh tenant đích và `TENANT_MISMATCH` nếu chính sách sử dụng mã này. |
| Authentication thất bại trước khi có subject hợp lệ | Ghi authentication event; không gán bừa một user vào authorization decision. |
| PDP timeout hoặc policy load lỗi | Thao tác được bảo vệ bị chặn theo fail-closed; event `ERROR`, có tín hiệu cảnh báo. |
| Quyền user thay đổi giữa hai request | Mỗi quyết định phản ánh policy/thuộc tính ở thời điểm đánh giá; không dùng cache stale vượt SLA. |
| Một request kiểm tra nhiều tài nguyên hoặc nhiều service | Có thể lần ra toàn bộ quyết định nhờ `trace_id`/`request_id`; không bỏ qua object-level check. |
| Queue gửi lại cùng event sau reconnect | Kho log chỉ xử lý một event logic theo `event_id`, không nhân đôi số liệu cảnh báo. |
| Collector ngừng hoặc schema không hợp lệ | Có buffer/retry hoặc xử lý lỗi đã định nghĩa, metric và cảnh báo; không âm thầm mất log. |
| Người dùng thường tìm hoặc export log tenant khác | Truy vấn/export bị chặn và chính hoạt động kiểm tra quyền này cũng được ghi nhận. |

**Các lỗi thiết kế cần tránh:** chỉ ghi `403` ở API gateway; ghi `ALLOW` theo mã `200` sau xử lý; tin `tenantId` do client gửi; gộp mọi lỗi PDP vào `DENY` và mất lý do; để request log chứa JWT hoặc PII; log có thể sửa tùy ý bởi service nguồn; không lưu policy version; không cảnh báo khi ngừng thu thập; coi logging thành cơ chế kiểm soát truy cập.

## 9. Checklist triển khai

Trước khi đưa centralized authorization log vào vận hành, hãy xác minh:

1. Mọi luồng nhạy cảm đều kiểm tra quyền tại server, tại nơi đủ ngữ cảnh object/tenant.
2. Decision event có schema chung, ID duy nhất, thời gian UTC, correlation ID, policy version và mã lý do ổn định.
3. `ALLOW`, `DENY`, `ERROR` được phân biệt với HTTP status và kết quả nghiệp vụ.
4. Pipeline có cơ chế giao nhận, retry, khử trùng lặp, cảnh báo mất log và quy định rõ hành vi khi logging lỗi.
5. Log được bảo vệ theo quyền, tenant, độ nhạy, tính toàn vẹn và thời hạn lưu trữ.
6. Kiểm thử xác nhận cả việc thực thi quyền lẫn event đọc lại được từ kho trung tâm.

Một hệ thống phân quyền mạnh vừa **ngăn truy cập trái phép tại thời điểm thực thi** vừa **có thể giải thích và kiểm chứng quyết định sau đó**. Centralized authorization log cung cấp bằng chứng cho phần thứ hai, đặc biệt quan trọng khi quyền phụ thuộc vai trò, thuộc tính, đối tượng, tenant và nhiều service phối hợp.
