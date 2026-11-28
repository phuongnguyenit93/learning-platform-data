# Audit failed authorization: kiểm toán các yêu cầu bị từ chối quyền

## 1. Vì sao phải kiểm toán những lần phân quyền thất bại?

Giả sử người dùng của **tenant A** gửi `GET /documents/doc-42`, nhưng tài liệu thuộc **tenant B**. Server từ chối truy cập. Phản hồi `403 Forbidden` hoặc `404 Not Found` có thể đủ để ngăn việc đọc dữ liệu trong lần gọi này, nhưng chưa đủ để trả lời các câu hỏi kiểm toán:

- Chủ thể nào yêu cầu quyền, được xác thực bằng cách nào và đang hoạt động trong tenant nào?
- Chủ thể muốn thực hiện **hành động** gì trên **tài nguyên** nào?
- Quy tắc **RBAC**, **ABAC**, kiểm tra chủ sở hữu đối tượng hay ranh giới tenant nào dẫn đến việc từ chối?
- Quyết định được đưa ra tại service nào, bằng phiên bản chính sách nào, có thật sự được thực thi hay không?
- Đây là một lỗi cấu hình quyền, hành vi sử dụng sai thông thường hay chuỗi dò quét tài nguyên?

**Audit failed authorization** là việc ghi nhận, bảo vệ, phân tích và đối chiếu các yêu cầu **không được cấp quyền** với kết quả thực thi thực tế. Đây là một phần của nền tảng phân quyền theo **subject, action, resource, context**: việc kiểm toán cung cấp bằng chứng để điều tra và cải tiến chính sách, còn cơ chế phân quyền tại server mới có trách nhiệm ngăn truy cập trái phép.

Một lần `DENY` **không tự chứng minh có tấn công**; người dùng có thể dùng đường dẫn cũ hoặc vừa mất quyền. Ngược lại, không nhìn thấy `DENY` không chứng minh hệ thống an toàn: endpoint có thể đã quên kiểm tra quyền hoặc pipeline log bị mất sự kiện.

## 2. Xác định đúng loại thất bại

Không nên suy đoán kết quả phân quyền chỉ từ mã HTTP. Một phản hồi `404` có thể che giấu sự tồn tại của tài nguyên, còn `500` có thể xảy ra sau một quyết định `ALLOW` hợp lệ.

| Trường hợp | Kết quả phân quyền | Loại bằng chứng | Phản hồi API thường gặp |
|---|---|---|---|
| Không có thông tin xác thực hợp lệ | Chưa thể xác định chủ thể để quyết định quyền | **Authentication failure**; ghi sự kiện xác thực riêng | `401` |
| Chủ thể hợp lệ nhưng thiếu vai trò được yêu cầu | `DENY` | Authorization failure: `ROLE_MISSING` | `403` |
| Chủ thể có role nhưng không sở hữu object | `DENY` | Authorization failure: `OWNER_MISMATCH` | `403` hoặc `404` |
| Tenant hiện hành khác tenant của tài nguyên | `DENY` | Authorization failure: `TENANT_MISMATCH` | `403` hoặc `404` |
| Thuộc tính bắt buộc không thỏa (MFA, trạng thái, phạm vi) | `DENY` | Authorization failure: `CONDITION_NOT_MET` | `403` |
| Dịch vụ đánh giá policy bị timeout/không sẵn sàng | `ERROR`, xử lý theo **fail closed** | Lỗi hệ thống phân quyền: `POLICY_UNAVAILABLE` | Thường `503` |
| Quyết định `ALLOW` nhưng nghiệp vụ lỗi | `ALLOW` | Business/application error; **không** gắn nhãn authorization failure | `4xx`/`5xx` tùy nguyên nhân |
| Phát hiện truy cập vượt quyền vì đường thực thi bỏ qua PEP | Có thể **không có quyết định** | Security incident / enforcement gap | Không thể suy ra từ HTTP |

`DENY` là quyết định của **Policy Decision Point (PDP)**; **Policy Enforcement Point (PEP)** phải chặn thao tác. `ERROR` trong quá trình kiểm tra quyền không nên được chuyển thành `ALLOW`. Để điều tra chính xác, nhật ký có thể ghi riêng **`decision`** và **`enforcement_result`** thay vì trộn chúng với nhau. Việc người dùng không được phép biết tài nguyên tồn tại có thể khiến API trả `404`; mã từ chối nội bộ vẫn phải được lưu an toàn trong audit log.

## 3. Ghi ở đâu để quan sát được quyết định thực tế?

Kiểm toán phải bám theo các điểm **thực sự quyết định và thực thi quyền tại server**, ví dụ middleware, service method, resolver, job handler, consumer hoặc tầng truy cập dữ liệu. Log ở API gateway hữu ích nhưng không đủ nếu chính sách cần `owner_id`, `document.tenant_id`, trạng thái hóa đơn hoặc thuộc tính người dùng mà gateway không nắm được.

```mermaid
flowchart TD
  A[Request / background job] --> B{Xác thực chủ thể?}
  B -->|Không| C[Authentication failure event]
  B -->|Có| D[PEP: chuẩn bị subject, action, resource, context]
  D --> E[PDP: đánh giá RBAC / ABAC / object / tenant]
  E --> F{Decision}
  F -->|ALLOW| G[Thực hiện thao tác có ràng buộc dữ liệu]
  F -->|DENY| H[Chặn thao tác, 403 hoặc 404]
  F -->|ERROR| I[Fail closed, phản hồi lỗi phù hợp]
  H --> J[Authorization audit event]
  I --> J
  J --> K[Outbox / durable queue]
  K --> L[Central collector]
  L --> M[(Kho audit được bảo vệ)]
  M --> N[Điều tra / cảnh báo / đối soát]
```

Nếu một request đi qua nhiều service hoặc kiểm tra nhiều object, có thể phát sinh **nhiều quyết định**, mỗi quyết định có `event_id` riêng nhưng dùng chung `trace_id` hoặc `request_id`. Không nên ghi một `DENY` ở gateway rồi mặc định mọi service phía sau đều đã kiểm tra. Với thao tác hàng loạt, phải kiểm tra quyền trên **từng đối tượng hoặc phạm vi truy vấn**, đồng thời ghi được đối tượng/phạm vi nào bị từ chối mà không làm lộ dữ liệu không được phép.

Nhật ký cần được phát sinh từ ngữ cảnh **do server xác minh**: principal từ kết quả xác thực, tenant đã kiểm tra, loại tài nguyên và metadata từ nguồn tin cậy. Không dùng `userId`, `roles` hay `tenantId` tùy ý trong request body làm danh tính kiểm toán.

## 4. Thiết kế một authorization failure event có ích

Một sự kiện tốt trả lời được **ai, làm gì, lên đối tượng nào, ở đâu, khi nào, vì sao thất bại và có bị chặn không**. Nên dùng schema có phiên bản và mã lý do chuẩn hóa để nhiều service có thể được tìm kiếm bằng cùng truy vấn.

| Trường | Ý nghĩa |
|---|---|
| `event_id`, `schema_version` | ID duy nhất để chống trùng sự kiện và kiểm soát thay đổi schema. |
| `occurred_at`, `received_at` | Thời điểm xảy ra quyết định và lúc collector nhận được; dùng UTC. |
| `trace_id`, `request_id` | Liên kết request, quyết định phân quyền và thao tác nghiệp vụ qua nhiều service. |
| `service`, `enforcement_point` | Service và điểm đã kiểm tra quyền. |
| `subject.id`, `subject.type` | Chủ thể đã xác thực; có thể là user hoặc service account. |
| `actor.id`, `on_behalf_of.id` *(khi cần)* | Phân biệt tác nhân thực hiện với chủ thể được ủy quyền/đại diện. |
| `subject_tenant_id` | Tenant hiện hành được server xác nhận. |
| `action` | Quyền được xin, chẳng hạn `document:read`, `invoice:approve`, `report:export`. |
| `resource.type`, `resource.id` | Loại và định danh tài nguyên; tránh dump nội dung của tài nguyên. |
| `resource.tenant_id` | Tenant sở hữu tài nguyên **nếu đã biết an toàn từ dữ liệu đáng tin cậy**. |
| `decision`, `reason_code` | `DENY` hoặc `ERROR`, đi kèm mã ổn định như `ROLE_MISSING`, `TENANT_MISMATCH`. |
| `policy.id`, `policy.version` | Policy/rule đã được đánh giá và phiên bản tại thời điểm quyết định. |
| `enforcement_result` | Xác nhận PEP thực sự đã `BLOCKED`, hoặc trạng thái khác khi có lỗi. |
| `context_summary` | Một số thuộc tính ảnh hưởng tới quyết định, đã được kiểm soát và lọc dữ liệu nhạy cảm. |

**Ví dụ:** user có role `viewer` thuộc tenant A yêu cầu đọc tài liệu của tenant B; service xác minh metadata nội bộ và từ chối.

```json
{
  "event_id": "2e4579b0-7162-4a51-9a18-0c211c2d4576",
  "schema_version": "1.0",
  "occurred_at": "2026-11-28T10:21:45.510Z",
  "trace_id": "trace-a9c1",
  "request_id": "req-82f3",
  "service": "document-service",
  "enforcement_point": "DocumentService.getById",
  "subject": { "id": "user-104", "type": "user" },
  "subject_tenant_id": "tenant-A",
  "action": "document:read",
  "resource": {
    "type": "document",
    "id": "doc-42",
    "tenant_id": "tenant-B"
  },
  "decision": "DENY",
  "reason_code": "TENANT_MISMATCH",
  "policy": { "id": "documents.read", "version": "v17" },
  "enforcement_result": "BLOCKED",
  "context_summary": { "same_tenant": false, "role_class": "viewer" }
}
```

Không phải lúc nào server cũng được hoặc cần tra cứu tenant của đối tượng không được phép xem. Nếu `resource.tenant_id` chưa được xác minh hoặc việc tra cứu làm lộ thông tin, hãy **bỏ trường hoặc ghi `unknown` theo schema** thay vì đoán từ ID do client gửi. Các ID cũng có thể là dữ liệu nhạy cảm; cần hạn chế quyền xem và có thể dùng pseudonym nếu mục tiêu kiểm toán cho phép.

### Quy ước `reason_code`

Các mã lý do có thể bao gồm `ROLE_MISSING`, `PERMISSION_MISSING`, `OWNER_MISMATCH`, `TENANT_MISMATCH`, `CONDITION_NOT_MET`, `EXPLICIT_DENY`, `POLICY_UNAVAILABLE` và `POLICY_EVALUATION_ERROR`. Mã lý do phải **khớp kết quả policy thực tế**: đừng ghi `ROLE_MISSING` khi quyết định do thiếu MFA hoặc từ chối theo tenant. Nên giữ bảng mã có phiên bản và hạn chế chuỗi lỗi tự do.

Lý do kiểm toán nội bộ không nhất thiết là thông điệp trả cho client. Ví dụ, trả `404` chung để tránh tiết lộ tài nguyên tồn tại, trong khi audit log chỉ dành cho người có quyền cho biết `TENANT_MISMATCH`.

## 5. Ví dụ thực thi audit tại PEP

Minh họa sau dùng TypeScript ở tầng service. `loadAuthorizationMetadata` là hàm nội bộ có kiểm soát, chỉ trả metadata cần cho quyết định; không trả nội dung tài liệu trước khi có `ALLOW`. Hàm ghi sự kiện **được gọi khi phát hiện `DENY` hoặc lỗi đánh giá policy**, và phải phối hợp với chính sách độ bền của hệ thống log.

```ts
type PolicyDecision =
  | { effect: "ALLOW"; policyId: string; policyVersion: string }
  | { effect: "DENY"; reasonCode: string; policyId: string; policyVersion: string }
  | { effect: "ERROR"; reasonCode: string; policyId: string; policyVersion: string };

type RequestContext = {
  subjectId: string;       // lấy từ kết quả xác thực ở server
  activeTenantId: string;  // tenant đã được xác minh
  requestId: string;
  traceId: string;
};

async function readDocument(ctx: RequestContext, documentId: string) {
  const metadata = await documentRepository.loadAuthorizationMetadata(documentId);
  if (!metadata) throw new NotFoundError();

  let decision: PolicyDecision;
  try {
    decision = await policyEngine.evaluate({
      subjectId: ctx.subjectId,
      subjectTenantId: ctx.activeTenantId,
      action: "document:read",
      resourceId: metadata.id,
      resourceTenantId: metadata.tenantId,
      ownerId: metadata.ownerId
    });
  } catch {
    decision = {
      effect: "ERROR",
      reasonCode: "POLICY_UNAVAILABLE",
      policyId: "documents.read",
      policyVersion: "unknown"
    };
  }

  if (decision.effect !== "ALLOW") {
    // auditOutbox.persist() phải bảo đảm ghi bền vững theo chính sách triển khai;
    // nếu ghi thất bại, lỗi được xử lý theo quy định vận hành và luôn chặn truy cập.
    await auditOutbox.persist({
      event_id: crypto.randomUUID(),
      schema_version: "1.0",
      occurred_at: new Date().toISOString(),
      trace_id: ctx.traceId,
      request_id: ctx.requestId,
      service: "document-service",
      enforcement_point: "DocumentService.readDocument",
      subject: { id: ctx.subjectId, type: "user" },
      subject_tenant_id: ctx.activeTenantId,
      action: "document:read",
      resource: {
        type: "document",
        id: metadata.id,
        tenant_id: metadata.tenantId
      },
      decision: decision.effect,
      reason_code: decision.reasonCode,
      policy: { id: decision.policyId, version: decision.policyVersion },
      enforcement_result: "BLOCKED"
    });

    if (decision.effect === "ERROR") throw new ServiceUnavailableError();
    throw new ForbiddenError(); // có thể chọn 404 để che giấu sự tồn tại
  }

  // Repository cũng phải ràng buộc tenant/đối tượng tại thời điểm lấy dữ liệu.
  return documentRepository.findByIdWithinTenant(documentId, ctx.activeTenantId);
}
```

Đây là mã **minh họa kiến trúc**, không phải một ứng dụng chạy độc lập: `policyEngine`, `auditOutbox`, các lớp exception và repository là adapter cần cài đặt. Nếu một policy hợp lệ cho phép **truy cập xuyên tenant có kiểm soát**, repository phải hỗ trợ đúng phạm vi được cấp thay vì áp dụng cố định `activeTenantId`; ví dụ trên giả định tài liệu chỉ được đọc trong tenant hiện hành. Với trường hợp không tìm thấy metadata, nên ghi **resource lookup event** nếu cần điều tra, không tùy tiện gán một lỗi tìm kiếm thành `DENY`.

Cần phân biệt **ghi nhận quyết định** với **xác nhận response đã được trả**. `enforcement_result: "BLOCKED"` trong ví dụ phản ánh PEP không gọi thao tác đọc sau quyết định từ chối; nếu cần bằng chứng về mã HTTP và việc kết thúc request, có thể ghi thêm kết quả ở lớp HTTP với cùng `request_id`. Khi policy hoặc dữ liệu bị thay đổi giữa kiểm tra và thao tác (TOCTOU), kết hợp kiểm tra quyền với điều kiện ở truy vấn cập nhật/đọc là cách bảo đảm server thực thi đúng phạm vi.

## 6. Đưa sự kiện vào kho audit trung tâm một cách đáng tin cậy

Một log từ chối chỉ có giá trị khi được ghi, tìm lại và tin cậy. Chuỗi thu thập nên có **schema validation**, timestamp UTC, delivery qua hàng đợi bền vững hoặc outbox, xử lý retry/idempotency và kiểm soát quyền truy cập kho audit.

| Rủi ro | Cách xử lý |
|---|---|
| Service hoặc collector bị gián đoạn | Dùng outbox/durable queue phù hợp SLA, retry có backoff, theo dõi backlog và dead-letter queue. |
| Retry làm tăng sai số lượng `DENY` | Giữ nguyên `event_id` qua các lần gửi lại, deduplicate tại collector. |
| Sự kiện có thiếu trường hoặc schema mới | Kiểm tra theo `schema_version`, cách ly bản ghi lỗi và cảnh báo; không tự suy đoán kết quả quyền. |
| Đồng hồ các service lệch nhau | Lưu cả `occurred_at` và `received_at`, đồng bộ thời gian; không tin thứ tự tuyệt đối nếu có clock skew. |
| Audit log bị sửa hoặc xóa | Tách quyền ứng dụng và quyền quản trị log, giới hạn sửa/xóa, dùng lưu trữ bất biến hoặc chống sửa đổi khi phù hợp. |
| Tenant này đọc log của tenant khác | Áp dụng authorization tại server cho chính API tìm kiếm/xuất audit log; ghi lại các lần truy cập log. |
| Dữ liệu nhạy cảm lọt vào log | Dùng allowlist trường, mã lý do chuẩn hóa, che/redact bí mật và đặt retention theo yêu cầu. |

Trong các hệ thống có yêu cầu kiểm toán nghiêm ngặt, có thể phải **dừng thao tác nhạy cảm khi không thể ghi audit event bền vững**. Ở nơi khác, một outbox cục bộ có thể cho phép tiếp tục với cảnh báo và cơ chế gửi bù. Chính sách khi hỏng pipeline cần được xác định trước và kiểm thử. Dù pipeline lỗi, **không được biến `DENY` hoặc `ERROR` thành `ALLOW`**.

Không nên lấy mẫu ngẫu nhiên các sự kiện `DENY`/`ERROR` quan trọng chỉ vì lưu lượng lớn: sampling có thể làm mất chuỗi bằng chứng. Thay vào đó thiết kế khả năng mở rộng, phân tầng lưu trữ và chính sách retention hợp lý, đồng thời cân nhắc mức ghi `ALLOW` theo mục tiêu kiểm toán.

## 7. Đọc log để phân tích sự cố và tìm hành vi bất thường

Một người điều tra nên bắt đầu từ `trace_id`, `request_id`, `subject.id` hoặc `resource.id`; lần theo các quyết định ở từng PEP và đối chiếu **access log**, **authentication log**, **business audit log**. Ba câu hỏi trọng tâm là:

1. **Tại sao bị từ chối?** Xem `reason_code`, `policy.version`, vai trò/thuộc tính tại thời điểm đánh giá và ranh giới tenant.
2. **Có được chặn thật không?** Xem `enforcement_result`, phản hồi API và tác động lên dữ liệu. Một log `DENY` không đủ nếu dữ liệu đã bị trả về trước đó.
3. **Lần từ chối có nằm trong một chuỗi đáng nghi không?** Phân tích tốc độ, nhiều object/tenant đích, tài khoản đặc quyền, lỗi chính sách và thay đổi cấu hình gần thời điểm sự kiện.

Ví dụ một truy vấn phát hiện số lần từ chối chéo tenant cao bất thường (bảng/column chỉ mang tính minh họa):

```sql
SELECT
  subject_id,
  subject_tenant_id,
  COUNT(*) AS denied_attempts,
  COUNT(DISTINCT resource_id) AS distinct_targets
FROM authorization_audit_events
WHERE occurred_at >= :window_start
  AND occurred_at < :window_end
  AND decision = 'DENY'
  AND reason_code = 'TENANT_MISMATCH'
GROUP BY subject_id, subject_tenant_id
HAVING COUNT(*) >= :threshold;
```

Đây là **tín hiệu cần điều tra**, không phải kết luận chắc chắn rằng tài khoản bị xâm nhập. Các dashboard có thể theo dõi tỷ lệ từ chối theo action/service/policy, lượng `ERROR` do PDP không sẵn sàng, thao tác nhạy cảm bị chặn và sự chênh lệch giữa số quyết định tại service với số sự kiện nhận ở collector. Thay đổi tỷ lệ `DENY` sau khi triển khai policy mới có thể là lỗi quyền hoặc tác dụng dự kiến của chính sách.

**Một tình huống điển hình:** trong 10 phút, một user thuộc tenant A xin xem 60 ID tài liệu khác nhau, hầu hết bị từ chối với `TENANT_MISMATCH`. Người điều tra dùng `trace_id` để đối chiếu request; kiểm tra có export/download thành công hay không; xác minh chính sách `documents.read` và nguyên nhân có thể là bug của client, cache sai tenant hoặc dò quét ID. Nếu tìm thấy request trả `200` với tài liệu thuộc tenant B mà không có quyết định `ALLOW` hợp lệ, đó là nghi vấn **bỏ qua thực thi quyền**, phải xử lý riêng với mức ưu tiên cao.

## 8. Bảo mật và quyền riêng tư của chính audit log

Authorization failure log có thể bộc lộ cấu trúc tenant, tên tài nguyên, role đặc quyền, đường dẫn nội bộ hoặc thói quen sử dụng. Không được coi log là dữ liệu công khai chỉ vì nó ghi lại những lần truy cập thất bại.

- **Không ghi secret:** token, password, session cookie, API key, header `Authorization`, request body thô hoặc thông tin cá nhân không cần thiết.
- **Giảm thiểu dữ liệu:** ưu tiên ID, loại tài nguyên, mã lý do và các thuộc tính đã rút gọn; chỉ ghi nguyên trạng thông tin thực sự cần cho điều tra và được phép lưu.
- **Tách quyền:** người điều tra, vận hành và quản trị có quyền xem khác nhau; áp dụng ranh giới tenant và kiểm toán cả hành động tìm kiếm/xuất log.
- **Bảo toàn bằng chứng:** hạn chế chỉnh sửa, có retention, archive, xóa theo chính sách và cơ chế kiểm tra toàn vẹn phù hợp.
- **Chống log injection:** event được serialize theo schema, escape khi hiển thị; không ghép message tùy ý từ tham số đường dẫn của client.

Ví dụ không nên ghi `"User alice@example.com bị từ chối đọc bảng lương của bob@example.com"`. Tốt hơn là lưu `subject.id`, `resource.id`, `action`, `reason_code`, `policy.version`; người có thẩm quyền mới dùng quy trình kiểm soát để truy xuất danh tính và nội dung liên quan.

## 9. Kiểm thử audit failed authorization từ đầu đến cuối

Mục tiêu kiểm thử không chỉ là thấy `403`, mà phải chứng minh **không xảy ra truy cập trái phép**, có **bản ghi đúng** và có thể **truy xuất** bản ghi từ kho audit.

| Bài kiểm thử | Điều cần xác minh |
|---|---|
| RBAC: user thiếu quyền `invoice:approve` | Server không phê duyệt hóa đơn; có `DENY` và mã lý do vai trò/quyền chính xác. |
| ABAC: user thiếu MFA hoặc điều kiện bắt buộc | Không tiếp tục thao tác; log ghi điều kiện liên quan bằng dữ liệu rút gọn. |
| Object-level: user biết ID tài liệu người khác | Không đọc được nội dung; `DENY` gắn resource/action và mã lý do phù hợp. |
| Cross-tenant: request giả mạo tenant hoặc object ID | Dùng tenant đã xác minh, không lộ dữ liệu tenant khác; event phản ánh ranh giới bị vi phạm. |
| Endpoint phụ: download/export/bulk/background job | Đều kiểm tra quyền và ghi nhận quyết định bị từ chối, kể cả khi bypass UI hoặc gateway. |
| Chưa xác thực hoặc token hết hạn | `401` và authentication log; không tự tạo một chủ thể giả cho authorization event. |
| PDP timeout/policy lỗi | Fail closed, ghi hoặc có cơ chế phát hiện lỗi `ERROR`, đồng thời cảnh báo tình trạng PDP. |
| API trả `404` để che giấu resource | Không tiết lộ resource cho client; audit nội bộ vẫn ghi đúng quyết định nếu được đánh giá. |
| Gửi lặp event khi queue retry | Chỉ đếm một quyết định logic theo `event_id`. |
| Audit collector lỗi/mất sự kiện | Có retry, backlog, cảnh báo hoặc hành vi đã quy định; không âm thầm coi kiểm toán thành công. |
| Truy vấn/xuất audit log khác tenant | API log chặn truy cập và tự ghi dấu vết truy cập nhạy cảm. |

Khi xây dựng các bài kiểm thử **BOLA/IDOR**, hãy thay đổi `resource.id` nhưng giữ nguyên tài khoản đã xác thực, thử tài nguyên của người dùng khác và của tenant khác, sau đó kiểm tra cả dữ liệu trả về lẫn sự kiện audit. Khi thử **BFLA**, gọi trực tiếp endpoint chức năng đặc quyền thay vì dựa vào nút bị ẩn ở frontend. Đối với logic TOCTOU, thử quyền thay đổi giữa kiểm tra và thao tác dữ liệu để chắc chắn ràng buộc tại repository vẫn có hiệu lực.

## 10. Bài thực hành ngắn

Một ứng dụng cho phép `editor` sửa tài liệu của chính mình trong tenant hiện hành. Người dùng `user-21` có role `editor` ở `tenant-A`, gửi `PATCH /documents/doc-99`. Metadata tin cậy cho biết `doc-99` thuộc `tenant-A` nhưng có `owner_id = user-88`.

**Yêu cầu:** xác định quyết định phân quyền, mã lý do thích hợp, trường audit phải lưu và cách kiểm chứng truy cập bị chặn.

**Gợi ý lời giải:** Nếu policy yêu cầu bắt buộc là chủ sở hữu thì quyết định là `DENY`, mã `OWNER_MISMATCH`. Event phải chứa ID của `user-21`, tenant A, action `document:update`, ID của `doc-99`, policy ID/version, điểm thực thi, request/trace ID, timestamp UTC và `enforcement_result = BLOCKED`. Không lưu nội dung tài liệu hay payload PATCH nguyên gốc. Kiểm tra rằng nội dung và phiên bản tài liệu không đổi; truy vấn event từ kho audit theo `request_id`; đối chiếu phản hồi `403` hoặc `404` tùy hợp đồng API. Nếu chính sách cho phép editor sửa tài liệu của người khác, phải đánh giá lại theo **policy thực tế**: không thể kết luận `OWNER_MISMATCH` chỉ từ tên vai trò.

## 11. Checklist trước khi vận hành

1. Đặt PEP tại mọi đường thao tác nhạy cảm trên server; đánh giá đúng subject, action, resource, context theo RBAC/ABAC/object/tenant.
2. Ghi `DENY` và `ERROR` bằng schema chung, `reason_code` chuẩn hóa, correlation ID và policy version.
3. Đảm bảo PEP chặn thao tác; phân biệt quyết định quyền với mã HTTP, authentication failure và lỗi nghiệp vụ.
4. Gửi audit event qua kênh có độ bền phù hợp, theo dõi mất event, retry, trùng lặp và độ trễ.
5. Bảo vệ log trước sửa/xóa/truy cập trái phép; giới hạn dữ liệu nhạy cảm và thời gian lưu.
6. Chứng minh bằng kiểm thử rằng **request trái quyền bị chặn** và **bằng chứng từ chối có thể được tra cứu**, kể cả khi nhiều service, tenant hoặc object tham gia.

**Audit failed authorization** có giá trị khi những sự kiện bị từ chối được ghi trung thực, gắn với chính sách và kết quả thực thi thực tế, lưu giữ an toàn và đủ dữ liệu để phân tích. Nó giúp phát hiện sai sót phân quyền và điều tra hành vi đáng ngờ mà không biến hệ thống log thành nơi làm lộ thêm dữ liệu nhạy cảm.
