# Review default và failure mode

**Review default và failure mode** là hoạt động đánh giá kiến trúc theo hai câu hỏi thường bị bỏ quên khi thiết kế tính năng: **hệ thống sẽ làm gì khi không có cấu hình hoặc thông tin cần thiết?** và **hệ thống sẽ làm gì khi một thành phần không vận hành như dự kiến?** Một thiết kế chỉ đúng trên đường đi thành công (*happy path*) chưa đủ an toàn; kẻ tấn công thường tìm kiếm những giá trị mặc định rộng quyền, đường fallback yếu, trạng thái lỗi không được phân biệt và những đoạn code “cho qua tạm” khi dependency không khả dụng.

Trong chương **Design review** của module **Secure Design Principles**, nội dung này thực hành các nguyên tắc **mặc định an toàn (secure by default/fail-safe defaults)**, **đặc quyền tối thiểu**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**, **xác định ranh giới tin cậy** và **giảm bề mặt tấn công**. Trước khi triển khai, reviewer phải xác định được **hành vi ở trạng thái thiếu thông tin, cấu hình sai, phụ thuộc lỗi, dữ liệu cũ và rollback**, cùng bằng chứng kiểm chứng các lựa chọn đó.

> **Thông điệp chính:** một kiến trúc an toàn không được cần “mọi thứ đều hoạt động hoàn hảo” mới giữ được các bất biến bảo mật. Hệ thống phải có **mặc định bảo vệ được kiểm chứng**, phản ứng rõ ràng khi kết quả là *không biết*, và phương án phục hồi không mở đường bypass.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện các loại **default** trong policy, quyền, cấu hình, dữ liệu, API, session, network và deployment.
2. Phân biệt **Deny**, **Unknown**, **Unavailable**, **Timeout**, **Partial Success** và **Committed**, tránh suy diễn “không thấy lỗi” thành “được phép”.
3. Lập **failure mode inventory** và thực hành review dựa trên tác nhân, asset, trust boundary, hậu quả và mức độ phục hồi.
4. Quy định hành vi **fail closed, fail safe, degrade gracefully, retry, compensate và rollback** theo rủi ro từng hành động.
5. Kiểm tra các bẫy như default-allow authorization, stale Permit cache, shared secret, nullable tenant, log lộ dữ liệu và feature flag bypass.
6. Xây dựng ma trận **fault-injection**, test negative/positive, kiểm tra transaction và kiểm chứng hậu quả ở nguồn dữ liệu thật.
7. Ghi nhận quyết định review dưới dạng tài liệu có owner, giả định, bằng chứng, rủi ro tồn dư và tiêu chí Go/No-Go.

## 1. Vì sao “mặc định” và “lỗi” là phần của bề mặt tấn công?

Giả sử một API cho phép xuất báo cáo tài chính sau khi kiểm tra quyền:

```typescript
// KHÔNG AN TOÀN — chỉ để minh họa lỗi.
async function canExport(user, report) {
  try {
    return await policyService.authorize(user, "report.export", report);
  } catch {
    return true; // "Giữ chức năng chạy khi policy service bị lỗi"
  }
}
```

Trên đường bình thường, policy có thể từ chối chính xác người không có quyền. Nhưng chỉ cần policy service timeout, cả người hợp lệ lẫn kẻ tấn công có thể được cho phép. **Một câu lệnh fallback đã đảo ngược tính chất an toàn của cả thiết kế.**

Những ví dụ tương tự:

- Khi không có `tenant_id`, query coi tài nguyên là “public”.
- Khi secret manager lỗi, ứng dụng dùng API key dùng chung được đóng gói trong image.
- Khi bộ kiểm tra malware không hoạt động, hệ thống tự công bố tệp chưa được kiểm tra.
- Khi audit collector lỗi, thao tác cấp quyền admin vẫn commit mà không để lại dấu vết bắt buộc.
- Khi người quản trị bỏ trống cấu hình network policy, workload được phép giao tiếp với mọi nơi.
- Khi trình duyệt không nhận phản hồi, client tự động gửi lại lệnh hoàn tiền khiến hệ thống tạo hai giao dịch.

Điểm chung là **trạng thái không có đủ thông tin bị biến thành quyền hoặc kết quả thành công**.

### 1.1. Phân biệt các khái niệm

| Khái niệm | Ý nghĩa trong review | Ví dụ |
|---|---|---|
| **Default** | Giá trị/hành vi khi không có lựa chọn hay cấu hình cụ thể | Role mặc định là `viewer` thay vì `admin` |
| **Failure mode** | Cách một thành phần hay quy trình có thể thất bại | PDP timeout, DB rollback, queue gửi trùng |
| **Failure effect** | Hậu quả ở hệ thống/asset khi lỗi xảy ra | Quyền bị mở rộng, dữ liệu rò, job bị lặp |
| **Fail-safe default** | Khi thiếu quyết định hợp lệ, không tự cấp quyền | Authorization không xác định → không thực thi action nhạy cảm |
| **Fail closed** | Không cho thao tác tiếp tục nếu thiếu điều kiện bảo mật | Không export khi chưa xác minh quyền |
| **Graceful degradation** | Giữ những phần ít rủi ro hoạt động trong phạm vi đã xác định | Vẫn hiển thị trang công khai khi hệ thống phân tích lỗi |
| **Failover** | Chuyển sang thành phần dự phòng | Region B tiếp nhận request với policy/revocation đúng |
| **Rollback** | Khôi phục code/cấu hình/trạng thái đã duyệt | Quay lại binary đã vá, không làm sống lại token bị thu hồi |

**Fail safe không đồng nghĩa “mọi lỗi đều trả HTTP 403”.** Một PDP không khả dụng khác với PDP đã đưa ra quyết định Deny; trả `503 Service Unavailable` có thể phù hợp hơn, miễn là không cho phép thực thi hành động nhạy cảm trong trạng thái không xác định.

## 2. Những bất biến bảo mật phải đúng cả khi gặp lỗi

Trước khi đọc chi tiết các trường hợp lỗi, reviewer cần định nghĩa **security invariants** — những điều kiện bắt buộc giữ đúng ở đường bình thường, khi thiếu cấu hình, khi dependency lỗi và trong quá trình khôi phục.

| Bất biến | Tình huống lỗi phải kiểm tra | Bằng chứng |
|---|---|---|
| Không đọc/sửa dữ liệu ngoài tenant được phép | Tenant claim thiếu, cache sai, replica cũ | Response, DB/query/cache/object store |
| Không tạo phiên mới nếu thiếu xác minh danh tính cần thiết | IdP lỗi, token parsing exception | Auth decision/session store |
| Không cấp quyền ngoài policy | PDP timeout, cache Permit stale | Policy outcome, quyền hiện hành, audit |
| Không thay trạng thái sau khi guard thất bại | DB conflict, concurrent update | Record version, transaction log |
| Không thực thi lại payment/refund trái hợp đồng | Queue redelivery, provider timeout | Business key và provider reference |
| Không phát hành dữ liệu chưa được kiểm tra bắt buộc | Scanner/validator lỗi | Publication state và storage ACL |
| Không mất audit cho thay đổi đặc quyền đã commit | Audit sink/outbox lỗi | State thay đổi và evidence đối soát |
| Không lộ credential khi lỗi | Exception, debug mode, fallback log | Log/trace/alert test markers |
| Quyền/session/khóa đã thu hồi không sống lại sau restore | DR failover, cache, rollback | Revocation epoch/token verifier |

**Viết invariant cụ thể:** “authorization an toàn” quá chung. “Không tồn tại request nào có principal thuộc tenant A làm tăng version của invoice tenant B” là điều kiện có thể dựng test, kể cả khi API trả lỗi sai.

### 2.1. Bảo vệ cả luồng hợp lệ

Một hệ thống luôn trả Deny có thể chặn xâm nhập, nhưng không phải là thiết kế tốt. Review cần kiểm tra song song:

- **Không cho phép trái phép:** negative test trong mọi trạng thái cần thiết.
- **Cho phép đúng:** người hợp lệ vẫn hoàn thành công việc khi các tiền điều kiện đã có.
- **Phản hồi trung thực:** trạng thái lỗi, chờ, commit hoặc hoàn tất được diễn đạt đúng.
- **Phục hồi có kiểm soát:** dịch vụ không cần bật chế độ bỏ qua bảo mật để thoát lỗi.

## 3. Inventory secure defaults trước khi review failure modes

Các giá trị mặc định có thể nằm trong **mã nguồn, schema, middleware, IaC, configuration, SDK, DB, feature flag, identity provider, reverse proxy và UI**. Chỉ nhìn một file config thường không phát hiện hết.

### 3.1. Danh mục mặc định cần đánh giá

| Khu vực | Default an toàn tham khảo | Default nguy hiểm cần phát hiện |
|---|---|---|
| **Authentication** | Endpoint riêng yêu cầu danh tính đã xác thực | Missing annotation → public |
| **Authorization** | Deny nếu không có policy/đủ context để Permit | Policy missing/error → allow |
| **Role/IAM** | Không cấp quyền hoặc role thấp nhất phù hợp | User/service mới được cấp admin |
| **Tenant/resource** | Không xác định owner → không trả dữ liệu riêng tư | `tenant_id = NULL` → tất cả tenant |
| **API input** | Reject field không hợp lệ/field nhạy cảm không được phép | Mass assignment, permissive parsing |
| **Network** | Chỉ mở kết nối cần thiết | “Any-to-any” ở mạng nội bộ |
| **Secrets** | Không có secret hợp lệ → không thực thi action cần secret | Fallback sang hard-coded shared key |
| **Data visibility** | Private, truy cập theo principal/scope | Object/blob mặc định public |
| **Export/share** | Người nhận cụ thể, phạm vi/TTL giới hạn | Anyone with link, không expiry |
| **Crypto/TLS** | Thuật toán, issuer, audience/trust set rõ | Chấp nhận mọi certificate/algorithm |
| **Observability** | Structured allowlist, không log credential | Log full request/response khi lỗi |
| **Feature flag** | Không thể tắt bất biến bằng flag thông thường | `skipAuthorization=true` |
| **Retry/timeout** | Budget hữu hạn, idempotency, trạng thái unknown | Retry vô hạn và khẳng định success |
| **Audit** | Thay đổi bắt buộc có bằng chứng bền vững | Khi log lỗi thì bỏ audit âm thầm |

**Mặc định an toàn phải được kiểm tra ở runtime**, không chỉ bằng comment hoặc tài liệu. Chẳng hạn một policy Kubernetes chỉ có tác dụng nếu network plugin thực thi nó và workload thực sự chịu policy đó.

### 3.2. “Không cấu hình” phải có một ngữ nghĩa đã định

Reviewer cần phân biệt:

1. **Không có cấu hình:** key hoàn toàn vắng.
2. **Cấu hình rỗng:** `""`, `[]`, `{}`.
3. **Cấu hình null:** `null` hoặc giá trị chưa biết.
4. **Cấu hình sai kiểu:** string thay vì boolean, enum không hợp lệ.
5. **Cấu hình hết hạn:** policy/token/key version không còn được phép.
6. **Cấu hình không nhất quán:** các node/region/worker nhận version khác nhau.
7. **Cấu hình không tải được:** timeout, lỗi DNS, credential hoặc signature.

Không được gom mọi trường hợp vào một nhánh `if (!config) useAllowAll()`. Với control quan trọng, **cấu hình rỗng hoặc không hợp lệ phải được phát hiện và từ chối theo quy tắc đã xác lập**.

## 4. Failure mode không chỉ là exception

Trong hệ thống thật, lỗi có thể xảy ra mà không hề có exception:

- API trả HTTP `202 Accepted` nhưng job không được xử lý.
- Cache trả dữ liệu **hợp lệ về định dạng nhưng đã cũ**.
- Broker chuyển message lặp dù đã được ack ở tầng khác.
- Replica DB trả bản ghi trước khi quyền bị thu hồi.
- Provider trả timeout dù đã commit giao dịch.
- Một phần request batch commit, phần còn lại rollback.
- Một service trả 200 với body sai/thiếu field sau khi nâng cấp.
- Lệnh vào hệ thống quá muộn, khi state và permission đã đổi.

Vì vậy, review cần phân biệt **lỗi được báo**, **lỗi bị che giấu**, **trạng thái không xác định** và **sai lệch kết quả so với nghiệp vụ**.

### 4.1. Phân loại kết quả của một action

```text
NOT_ATTEMPTED          Chưa gửi lệnh
REJECTED               Input/policy/guard không hợp lệ
ACCEPTED               Đã ghi nhận lệnh, chưa chắc hoàn tất
IN_PROGRESS            Đang xử lý
COMMITTED              State tại nguồn có thẩm quyền đã được commit
EXTERNAL_PENDING       Side effect ngoài chưa có xác nhận
COMPLETED              Đã có bằng chứng hoàn tất theo hợp đồng
FAILED                 Thất bại đã xác minh
UNKNOWN                Không đủ bằng chứng về tác động cuối
```

**Không nên dùng một boolean `success` cho tất cả trạng thái.** Với thanh toán, `UNKNOWN` có thể có nghĩa provider đã thu tiền nhưng phản hồi mất; tự retry với khóa nghiệp vụ khác có thể trừ tiền hai lần.

### 4.2. Fail closed, fail open và fail safe

| Tình huống | Hành vi thiếu an toàn | Hành vi phù hợp hơn |
|---|---|---|
| Policy service không trả lời | Tự `Permit` | Không thực thi action nhạy cảm; trả lỗi không khả dụng, theo dõi và retry có kiểm soát |
| Cơ sở dữ liệu không xác nhận commit | Báo thành công | Trả trạng thái chưa xác định hoặc tra cứu nguồn có thẩm quyền |
| Rate limiter không hoạt động | Cho mọi request vô hạn | Áp quota tầng khác hoặc chế độ hạn chế theo rủi ro |
| Scanner malware lỗi | Tự chuyển file sang public | Giữ quarantine/chưa công bố |
| Trang công khai không kết nối được dịch vụ gợi ý | Chặn toàn bộ giao diện | Trả trang công khai mà không gợi ý nếu không ảnh hưởng policy |
| Audit vận hành thông thường bị gián đoạn | Tắt cả hệ thống không cần thiết | Giảm telemetry chẩn đoán nhưng giữ audit bắt buộc |

**Phân loại theo action** là thiết yếu: một trang nội dung công khai có thể tiếp tục khi analytics hỏng, nhưng chức năng đổi role admin không được thực hiện khi không thể xác minh quyền.

## 5. Xác định failure modes theo trust boundary

Một sơ đồ luồng cho review:

```mermaid
flowchart TD
    U["Client / User"] --> G["Gateway: authn + request checks"]
    G --> S["Domain Service / PEP"]
    S --> P["PDP / Policy + Identity"]
    S --> C[("Cache")]
    S --> DB[("Authoritative DB")]
    DB --> O[("Outbox + Audit intent")]
    O --> Q["Broker"]
    Q --> W["Async Worker"]
    W --> E["External Provider"]
    S --> L["Log / Trace / Alert"]
    W --> L
```

Tại mỗi cạnh, đặt câu hỏi:

- **Đầu vào:** ai được phép gửi, dữ liệu nào đến từ client hoặc nguồn ngoài?
- **Authority:** component nào biết quyết định cuối, resource state và quyền hiện hành?
- **Default:** khi field thiếu, policy không có hoặc phiên bản không tương thích, điều gì xảy ra?
- **Failure:** timeout, retry, duplicate, partial response, stale data hoặc crash ở đâu?
- **Blast radius:** lỗi có thể gây đọc chéo tenant, tăng quyền, mất integrity, leak secret hoặc DoS không?
- **Evidence:** kiểm tra kết quả bằng DB, audit, provider reference hoặc control plane nào?
- **Recovery:** fallback/rollback có giữ nguyên bất biến an toàn không?

### 5.1. Bảng failure mode mẫu

| Ranh giới | Failure mode | Tác động bảo mật | Hành vi được kỳ vọng |
|---|---|---|---|
| Client → API | Header chứa tenant/role giả | Truy cập chéo tenant | Bỏ qua claim tự khai, dùng principal xác thực |
| API → IdP | Timeout, token introspection lỗi | Cấp phiên cho caller không rõ danh tính | Không cấp quyền khi chưa xác minh |
| API → PDP | Error/Unknown | Bypass policy | Không thực thi action yêu cầu Permit |
| Service → Cache | Permit cũ sau revoke | Quyền đã mất vẫn có hiệu lực | Freshness/epoch/invalidation theo policy |
| Service → DB | Transaction conflict | Transition sai, TOCTOU | Conditional update, kiểm tra affected rows |
| DB → Outbox | Audit write lỗi | Commit thay đổi đặc quyền thiếu bằng chứng | Atomic transaction hoặc chặn theo policy |
| Broker → Worker | Duplicate hoặc message đến trễ | Side effect trùng/trái state | Idempotency, version, state guard |
| Worker → Vendor | Timeout sau khi commit phía vendor | Lặp thanh toán hoặc xuất dữ liệu | Provider reference, pending và reconciliation |
| Service → Telemetry | Exception chứa token/PII | Data leak qua log/trace | Field allowlist, redaction, giới hạn sink |

## 6. Review default của authentication và session

Authentication là vùng dễ xuất hiện mặc định nguy hiểm khi đổi framework, mở endpoint mới hoặc xử lý outage.

### 6.1. Các câu hỏi bắt buộc

1. Route mới **mặc định private hay public**? Có annotation đặc biệt mới yêu cầu auth không?
2. Token bị thiếu, sai chữ ký, `iss`, `aud`, `exp`, `nbf` hoặc thuật toán không cho phép được xử lý ra sao?
3. Khi verifier không tải được public key/JWKS, hệ thống có **dùng trust set đã xác minh còn hiệu lực** hay cho qua?
4. Session đã bị revoke có được từ chối sau restart, failover, cache lag và rollback không?
5. Một đường SSO, recovery hoặc support có thể tự bỏ MFA khi IdP lỗi không?
6. Debug/staging mode có khả năng được bật ở production và bỏ authn không?
7. App có phân biệt **unauthenticated** với **service unavailable** mà không tiết lộ tài khoản tồn tại hay không?

### 6.2. Không mặc định tin token vì “nó trông giống JWT”

Một token là dữ liệu input. Chỉ sau khi verifier kiểm tra **nguồn cấp, chữ ký, thuật toán được chấp nhận, audience, thời hạn và các điều kiện giao thức liên quan** mới được sử dụng làm căn cứ identity. Một token có chữ ký hợp lệ nhưng dành cho service khác không tự có quyền gọi API hiện tại.

Nếu key cache hỏng hoặc verifier gặp lỗi, không chọn nhánh `skipSignatureVerification`. Có thể sử dụng cache trust material đã được kiểm chứng và còn hiệu lực **theo chính sách cụ thể**; nếu không đủ căn cứ, từ chối action riêng tư.

## 7. Review authorization và policy: ba trạng thái không thể nhập làm một

Authorization nên có ít nhất ba ngữ nghĩa:

- **PERMIT:** chính sách, principal, resource và context hợp lệ; action được phép.
- **DENY:** kiểm tra đủ điều kiện và có quyết định không cho phép.
- **INDETERMINATE/UNAVAILABLE:** không đủ thông tin hoặc dependency lỗi; **không thể suy ra Permit**.

### 7.1. Mã giả TypeScript

```typescript
type AuthzDecision =
  | { kind: "PERMIT"; policyVersion: string; decisionId: string }
  | { kind: "DENY"; reasonCode: string; decisionId: string }
  | { kind: "INDETERMINATE"; causeCode: string };

async function requireExportPermission(
  principal: VerifiedPrincipal,
  resource: VerifiedReport
): Promise<AuthzDecision> {
  let decision: AuthzDecision;
  try {
    decision = await pdp.evaluate({
      principal,
      action: "reports.export",
      resource,
      tenantId: resource.tenantId
    });
  } catch {
    decision = {
      kind: "INDETERMINATE",
      causeCode: "PDP_UNAVAILABLE"
    };
  }

  if (decision.kind === "PERMIT") {
    return decision;
  }
  // Cả DENY lẫn INDETERMINATE đều không cho phép export.
  // Có thể trả lỗi HTTP khác nhau tùy hợp đồng.
  return decision;
}
```

Đây là **mã giả minh họa**: gọi tên “require” không thay việc caller kiểm tra `kind === "PERMIT"` trước side effect; trong triển khai thật nên thiết kế API khó sử dụng sai, chẳng hạn trả **capability giới hạn chỉ khi Permit** hoặc ném lỗi theo loại thay vì trả decision và để caller quên kiểm tra.

### 7.2. Nguy cơ khi default policy không khớp phiên bản

| Trường hợp | Điều phải review |
|---|---|
| Policy chưa được deploy cho action mới | Có bị `Allow` theo wildcard không? |
| PEP chưa hiểu attribute mới | Unknown attribute dẫn tới Deny hay Permit? |
| Service A dùng policy v8, B dùng v6 | Security floor có còn đúng ở mọi phiên bản? |
| Cache còn quyết định Permit | Có TTL, policy version, role/session revocation epoch không? |
| PDP trả một response malformed | Parser có reject thay vì “đoán” Permit không? |
| User bị thu hồi role giữa request/job | Trạng thái quyền nào được dùng theo policy? |

**Không cho `tenant_id = null` trở thành “mọi tenant”** trừ khi đó là một action công khai được mô hình hóa riêng và được policy xác thực. Legacy data chưa có tenant thường phải được cách ly hoặc backfill từ nguồn authority.

## 8. Review defaults của schema, API và dữ liệu

Một API chỉ an toàn nếu những giá trị thiếu, lỗi hoặc không đúng kiểu được xử lý rõ:

- Trường `role`, `isAdmin`, `tenant_id`, `owner_id` không được mass-assign từ payload tùy ý.
- Phạm vi truy vấn khi filter rỗng không được chuyển thành **truy vấn tất cả dữ liệu** ngoài quyền.
- Giá trị enum không biết phải được reject/biểu diễn unknown; không tự chuyển thành mức quyền cao.
- URL route và query phải được normalize ở điểm phù hợp để tránh lệch chính sách.
- Pagination/filter/sort không được lộ dữ liệu từ tenant khác hoặc dữ liệu đã soft-delete.
- Response serializer không tự thêm field private khi ORM/domain model thay đổi.
- Schema migration không được hiểu record chưa phân loại là public.

### 8.1. Ví dụ default nguy hiểm khi query rỗng

```typescript
// NGUY HIỂM: thiếu scope biến thành truy vấn không giới hạn.
async function listInvoicesUnsafe(query) {
  const where = query.tenantId ? { tenantId: query.tenantId } : {};
  return db.invoices.findMany({ where });
}

// Minh họa hướng an toàn hơn.
async function listInvoicesForPrincipal(
  principal: VerifiedPrincipal,
  query: ValidatedInvoiceQuery
) {
  if (!principal.tenantId) throw new ForbiddenError();
  await requirePermission(principal, "invoices.list", {
    tenantId: principal.tenantId
  });
  return db.invoices.findMany({
    where: { tenantId: principal.tenantId },
    take: boundedPageSize(query.limit)
  });
}
```

Ví dụ chỉ minh họa; mã thật còn cần quyền theo role/resource, phân loại dữ liệu, xử lý delegated access hợp lệ, indexing, masking và transaction semantics.

### 8.2. Phân biệt default trên UI và thực thi ở server

UI mặc định chọn “Private” giúp giảm lỗi người dùng, nhưng attacker có thể gọi API trực tiếp. Hãy review đồng thời:

1. Mặc định giao diện có khuyến khích hành động an toàn không?
2. Server có **cưỡng chế giới hạn cuối** với người nhận, TTL, role và scope không?
3. Khi UI gửi thiếu field, server dùng giá trị an toàn hay tự mở rộng?
4. Khi API client cũ gửi phiên bản schema khác, điều kiện security floor có còn được giữ?

## 9. Review config, feature flag, secret và môi trường

**Default ở control plane** có thể tác động rộng hơn lỗi của một request:

| Thành phần | Câu hỏi review | Failure mode quan trọng |
|---|---|---|
| Feature flag | Người nào được bật/tắt, giá trị khi provider lỗi? | Flag tắt authorization hoặc bật chức năng chưa kiểm thử |
| Secret manager | Secret không tải được thì sao? | Dùng key hard-coded hoặc lộ env khi debug |
| IAM/role binding | Workload mới có quyền gì khi policy thiếu? | Copy quyền admin từ service cũ |
| Network policy | Không có policy thì traffic được phép ra sao? | “Default allow” vì thiếu/không áp CNI policy |
| Storage ACL | Object mới có private mặc định không? | Public bucket hoặc signed URL quá dài |
| Deployment profile | Debug mode/proxy trust/TLS config thế nào? | Tự bật `allowInsecure=true` để khôi phục |
| Logging/APM | Khi exception, thông tin nào tự động bị thu? | Raw header/body/token vào vendor |
| Backup/DR | Restore giữ trạng thái revoke nào? | Khôi phục khóa hoặc tài khoản đã bị hủy |

### 9.1. Feature flag không được làm bypass security invariant

```text
Có thể:
  enable_new_search_ui = false
  pause_expensive_exports = true
  use_new_index = false

Không thể chấp nhận như một default thông thường:
  skip_authorization = true
  accept_expired_tokens = true
  allow_all_tenants = true
  ignore_audit_failures_for_admin = true
```

Các ngoại lệ bảo mật khẩn cấp, nếu thực sự cần thiết, phải có rủi ro được phê duyệt, owner, giới hạn, audit và cơ chế bù đắp; không phải nút “để chạy nhanh hơn” cho mọi operator.

### 9.2. Khi không có secret hoặc certificate

Ứng dụng có thể:

- Tạm dừng chức năng cần credential;
- Trả lỗi phụ thuộc an toàn và có thông điệp vận hành;
- Dùng material cũ **chỉ khi** đã được kiểm chứng, còn hạn, chưa bị thu hồi và policy cho phép;
- Kích hoạt đường khôi phục thông qua control plane được bảo vệ.

Không phát hành token mới bằng khóa đã bị lộ, không tắt certificate verification và không chấp nhận mọi issuer chỉ để giữ availability.

## 10. Failure mode của cache và state cũ

Cache thường khiến hệ thống “vẫn hoạt động” khi dependency lỗi, nhưng **giữ dữ liệu cũ không phải lúc nào cũng an toàn**. Đặc biệt nguy hiểm nếu cache chứa:

- Quyết định `Permit` sau khi role bị thu hồi;
- Danh sách thành viên tenant hoặc quan hệ ownership;
- Trạng thái khóa/token/certificate đã bị hủy;
- Dữ liệu PII sau khi quyền truy cập thay đổi;
- Mapping user/tenant không còn hợp lệ.

### 10.1. Kiểm tra freshness và authority

| Dữ liệu cache | Có thể dùng stale không? | Cần xác định |
|---|---|---|
| Danh sách sản phẩm công khai | Thường có thể theo thời hạn và integrity | TTL, version, nguồn đúng |
| Metadata UI ít nhạy cảm | Có thể trong phạm vi đã duyệt | Không dùng làm căn cứ cấp quyền |
| Permit cho thao tác admin | Rủi ro cao, thường cần thông tin đủ mới | Policy version, revoke epoch, TTL và invalidate |
| Trạng thái khóa bị lộ | Không được tin lại khóa đã loại | Global trust/revocation propagation |
| Tenant ownership | Không được trả sai tenant vì cache stale | Authority, cache key, revalidation |
| Quota/counter chống lạm dụng | Cache lỗi có thể làm mất rate limit | Fallback giới hạn ở tầng khác |

Không nói “có TTL 5 phút là an toàn” mà chưa xác định **thời gian chấp nhận rủi ro sau revoke**. Một giao dịch tài chính có thể yêu cầu mức freshness chặt hơn việc đọc metadata công khai.

### 10.2. Cache key không đủ để bảo vệ nếu thiếu authorization

Ngay cả khi key chứa tenant, service vẫn cần kiểm tra resource và action theo chính sách. Với response cache cá nhân hóa, key còn có thể phải xét principal/role/data classification. Có những trường hợp an toàn khi cache chung object rồi filter tại mỗi lần trả, nhưng phải có bằng chứng rằng **không đường nào trả raw object trước guard**.

## 11. Timeout, retry và unknown outcome trong workflow phân tán

Timeout chỉ nói rằng bên gọi **không nhận được kết quả trước hạn**. Nó không chứng minh bên nhận chưa thực hiện hoặc đã rollback.

```mermaid
sequenceDiagram
    autonumber
    actor U as Client
    participant API as Order API
    participant DB as Order DB + Outbox
    participant W as Payment Worker
    participant X as Payment Provider
    U->>API: Capture payment command C1
    API->>DB: Save intent C1 + outbox atomically
    DB-->>API: Committed
    API-->>U: 202 Accepted
    DB->>W: Deliver command C1
    W->>X: Capture payment, key C1
    Note over W,X: Provider may commit but response may be lost
    X--xW: Timeout / connection lost
    W->>DB: Persist PENDING_CONFIRMATION
    W->>X: Reconcile by provider reference/key C1
    X-->>W: Confirmed outcome
    W->>DB: Commit outcome + audit
```

### 11.1. Retry phải có hợp đồng

| Loại thao tác | Retry có thể áp dụng? | Điều kiện |
|---|---|---|
| Đọc tài nguyên không side effect | Thường có thể, trong budget | Deadline, rate limit, quyền và dữ liệu phù hợp |
| Tạo job | Có nếu idempotency được thiết kế | Scoped key, record bền vững, cùng tham số |
| Thu tiền/refund | Chỉ theo provider semantics và key nghiệp vụ | Không tạo giao dịch mới khi outcome unknown |
| Xóa nhiều đối tượng | Cần state/idempotency rõ | Không mặc định lặp lại xóa phần đã xử lý |
| Cấp quyền IAM | Cần kiểm tra state và audit | Không cấp lại sau revoke hoặc version conflict |

Không dùng một idempotency key toàn cục không scope; nó cần gắn với actor/tenant/action và các tham số quyết định hiệu ứng. Cùng một key với payload khác phải bị reject hoặc xử lý theo contract định trước.

### 11.2. Trạng thái trung gian không phải lỗi bảo mật nếu được mô hình hóa

Một lệnh có thể đang chờ callback, chờ approval hoặc chờ worker. Điều quan trọng là **không diễn đạt trạng thái trung gian như đã hoàn tất** và không cho phép hành động tiếp theo vốn yêu cầu bằng chứng kết quả. Ví dụ không giao hàng chỉ vì thanh toán đã được nhận để xử lý.

## 12. Failure mode của transaction và partial commit

Trong database đơn, transaction giúp giữ một tập thay đổi nguyên tử. Nhưng nó không giải quyết tự động side effect ở queue, file/object storage, thanh toán bên ngoài hoặc nhiều database độc lập.

### 12.1. Nhận biết các khoảng trống nguy hiểm

```text
Lỗi A:
  DB business state COMMIT
  Process crash trước khi publish event
  Worker downstream không bao giờ nhận lệnh

Lỗi B:
  Event publish thành công
  DB business state ROLLBACK
  Worker thực thi command không có căn cứ

Lỗi C:
  Provider đã thu tiền
  Client timeout, gửi lệnh mới
  Nhiều khoản thu được tạo

Lỗi D:
  UPDATE state thành công
  Audit insert thất bại nhưng bị bỏ qua
  Không có bằng chứng cho thay đổi nhạy cảm
```

### 12.2. Mẫu bảo vệ: local transaction + outbox

```sql
BEGIN;

UPDATE access_grants
SET role = :new_role,
    version = version + 1
WHERE id = :grant_id
  AND tenant_id = :verified_tenant_id
  AND version = :expected_version;

-- Ứng dụng phải kiểm tra đã cập nhật chính xác một dòng
-- và quyết định authorization vẫn hợp lệ theo contract.
INSERT INTO audit_outbox (
    event_id, event_type, actor_id,
    resource_id, tenant_id, outcome
)
VALUES (
    :event_id, 'iam.grant.changed', :verified_actor_id,
    :grant_id, :verified_tenant_id, 'COMMITTED'
);

COMMIT;
```

Đây là **mã SQL minh họa**, không thể chạy độc lập: cần xử lý transaction, affected rows, unique/idempotency và chính sách quyền. Nếu audit bền vững là bắt buộc, lỗi insert outbox phải làm transaction rollback. Publisher có thể retry gửi outbox sau commit; phải giám sát lag/backlog và xử lý trùng ở consumer.

### 12.3. Cẩn trọng với rollback

**Rollback code** khác **rollback dữ liệu, session, quyền và khóa**. Không được làm sống lại token đã bị thu hồi, permission đã hủy hoặc khóa ký bị lộ chỉ vì cần khôi phục phiên bản dịch vụ cũ. Trong nhiều trường hợp, **roll forward** bằng bản vá an toàn thích hợp hơn khôi phục schema/state cũ.

## 13. Failure mode của queue, worker và event

Các hệ thống message broker thường có đặc tính **at-least-once delivery** hoặc một hợp đồng giao nhận tương đương tùy công nghệ. Dù broker có bảo đảm giao nhận tốt, **business effect** vẫn cần idempotency, state guard và bằng chứng đúng.

### 13.1. Ma trận cho consumer

| Trường hợp | Tình huống | Điều cần kiểm tra |
|---|---|---|
| Duplicate delivery | Event E1 đến hai lần | Không tạo side effect lần thứ hai ngoài contract |
| Reorder | Event v7 đến trước v6 | Không ghi đè resource state mới bằng phiên bản cũ |
| Stale authorization | Quyền bị thu hồi khi job đang chờ | Quy tắc reauthorization/grant TTL rõ |
| Poison message | Payload luôn khiến worker crash | DLQ/quarantine, retry budget, không nghẽn toàn bộ queue |
| Forged producer | Service không được phép phát event | Broker/consumer kiểm tra nguồn và event type |
| Schema mismatch | Consumer cũ bỏ field bảo mật mới | Không default thiếu scope thành quyền rộng |
| Lease timeout | Worker cũ tiếp tục sau khi lease hết | Fencing epoch, conditional state update |
| Partial output | File đã ghi nhưng job state chưa cập nhật | Reconciliation và publish idempotent |

**Đừng sử dụng `event_id` làm bằng chứng đủ cho authorization.** Nó giúp dedupe một event, nhưng không bảo đảm producer có quyền hoặc business command không được phát lại với ID khác.

### 13.2. Sơ đồ trạng thái job

```mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> REJECTED: Authn/Authz invalid
    SUBMITTED --> QUEUED: Persisted intent
    QUEUED --> RUNNING: Valid lease
    RUNNING --> VALIDATING: Worker reports output
    RUNNING --> UNKNOWN: Side effect not confirmed
    RUNNING --> FAILED: Verified failure
    VALIDATING --> COMPLETED: Authoritative validation
    VALIDATING --> FAILED: Invalid output
    UNKNOWN --> COMPLETED: Reconciled success
    UNKNOWN --> FAILED: Reconciled failure
    FAILED --> QUEUED: Policy-bounded retry
    COMPLETED --> [*]
    REJECTED --> [*]
```

Sơ đồ chỉ mô tả ý tưởng. Phải xác định trạng thái nào được retry, hiệu lực lease, nguồn xác nhận, audit và các transition bị cấm theo nghiệp vụ.

## 14. Failure mode của mạng, DNS và hạ tầng

### 14.1. Những lỗi cần review

- DNS trả địa chỉ sai, hết TTL, chậm hoặc không truy vấn được.
- Reverse proxy chuyển header không đáng tin thành metadata có authority.
- TLS handshake thất bại hoặc certificate quá hạn.
- Service mesh mất control plane và áp policy stale hoặc không áp policy.
- NetworkPolicy không được thực thi do CNI/config không như dự kiến.
- Một node/region mất kết nối với IdP/PDP, audit, secret store hoặc DB primary.
- Clock skew khiến token, certificate, signed URL và event timestamp bị xử lý sai.
- Connection pool quá tải; retry ở nhiều tầng gây retry storm.
- Resource exhaustion làm operator muốn bật bypass để phục hồi hiệu năng.

### 14.2. Default mạng nên được chứng minh ở tầng thực thi

| Control | Default mong muốn | Cách kiểm tra |
|---|---|---|
| Service egress | Chỉ các đích cần thiết | Kết nối thử tới metadata/internal/Internet không được phép |
| Ingress | Chỉ workload/client được phép | Kiểm tra thực tế gateway, mesh và network policy |
| TLS | Chỉ trust chain và hostname hợp lệ | Negative test cert sai, expired, hostname mismatch |
| Proxy headers | Chỉ tin header từ proxy đã cấu hình | Gửi `X-Forwarded-*` giả từ client |
| Credential service | Mỗi workload có identity/permission riêng | IAM/RBAC audit và thử gọi action trái scope |
| Config control plane | Thay đổi có review và audit | Test version drift, rollback và phê duyệt |

Một manifest `NetworkPolicy` tồn tại không tự chứng minh traffic đã được chặn. Cần hiểu chính sách mặc định của nền tảng/CNI và kiểm thử các đường đi thật; với những chức năng nhạy cảm, nên có ít nhất hai lớp bảo vệ độc lập phù hợp.

## 15. Dữ liệu nhạy cảm, logging và error message

Xử lý lỗi thường ghi nhiều dữ liệu hơn bình thường. Một exception có thể chứa SQL literal, URL reset token, raw header, nội dung file, cookie hoặc thông tin đối tác.

### 15.1. Những câu hỏi review

1. Default của logger, SDK APM và error reporting khi có exception là gì?
2. Đã sử dụng field allowlist hay serialize toàn bộ request/response?
3. Trace/baggage có mang email, bearer token hoặc đối tượng user xuyên nhiều service không?
4. Query SQL có ghi giá trị bind parameter nhạy cảm không?
5. Cảnh báo gửi sang ticket/email/chat có chứa raw stack hoặc customer data không?
6. Có quyền phân tách giữa log application, audit, security incident và dữ liệu cá nhân không?
7. Khi logger hoặc collector lỗi, có fallback ghi mọi thứ ra stdout không?
8. Retention, backup, export và quyền đọc telemetry có phù hợp phân loại dữ liệu không?

### 15.2. Structured log an toàn hơn

```json
{
  "event": "authorization.check.failed",
  "service": "billing-api",
  "action": "refund.create",
  "outcome": "INDETERMINATE",
  "cause_code": "POLICY_TIMEOUT",
  "route_template": "/refunds",
  "correlation_id": "corr-402",
  "duration_ms": 2050
}
```

Không cần log raw JWT, số thẻ, payment token hoặc toàn bộ request body để biết PDP đã timeout. Với audit bắt buộc, sử dụng schema riêng bảo vệ actor, resource và decision; log chẩn đoán không tự thay audit trail.

## 16. Availability và security phải được cân bằng có quy tắc

Một lựa chọn fail-safe thiếu thiết kế có thể khiến hệ thống ngừng hoạt động dài, tạo động lực **tắt toàn bộ bảo vệ trong lúc sự cố**. Vì vậy, không chỉ ghi “fail closed”, mà cần thiết kế những chế độ suy giảm đã được phê duyệt.

### 16.1. Ma trận hành vi theo mức rủi ro

| Action | Khi PDP/IdP không khả dụng | Phương án vận hành |
|---|---|---|
| Đọc tài liệu công khai | Có thể tiếp tục từ nguồn đã xác minh | Cache có integrity và TTL, không cần quyền riêng |
| Đọc dữ liệu cá nhân | Không truy cập nếu thiếu căn cứ quyền cần thiết | Thông báo không khả dụng, giới hạn fallback |
| Đổi email/tài khoản nhận tiền | Không thực hiện | Trì hoãn và khôi phục phụ thuộc |
| Cấp/revoke quyền admin | Không tự Permit | Đường JIT/break-glass có điều kiện và audit nếu được thiết kế |
| Export dataset nhạy cảm | Không tạo/phát file khi thiếu guard | Queue giữ yêu cầu hợp lệ đã ghi bền vững, recheck sau |
| Metric/dashboard vận hành | Có thể mất sampling/metric tạm thời | Buffer/drop có giới hạn, không tắt audit bắt buộc |
| Batch báo cáo công khai | Có thể hoãn hoặc chạy với dữ liệu công khai | Giới hạn tài nguyên, không truy vấn dữ liệu ngoài quyền |

**Không mặc định “cache bản cũ có thể dùng cho mọi hành động”**. Tính an toàn của dữ liệu stale phụ thuộc mức rủi ro, quyền hiện hành, thời gian revocation và tính toàn vẹn của cache.

### 16.2. Giảm tải không có nghĩa giảm kiểm soát

Khi hệ thống quá tải, lựa chọn ưu tiên có thể là:

- Tạm ngừng tác vụ không thiết yếu hoặc export khối lượng lớn;
- Áp quota, backpressure, concurrency limit và deadline;
- Trả `429` hoặc `503` có giải thích phù hợp;
- Duy trì phiên và read-only feature đã đáp ứng các điều kiện an toàn;
- Giữ đường khôi phục quản trị đã được phân quyền và audit.

Không cho phép “skipAuthorization” vì đây là luồng cần phục hồi sớm. Một hệ thống phục hồi latency bằng cách cho truy cập trái phép **không đạt mục tiêu resilience an toàn**.

## 17. Quy trình review default và failure mode

Một quy trình thiết thực có thể chia thành tám bước.

### Bước 1 — Liệt kê tài sản và hành động

Những gì có giá trị bảo vệ: identity, session, quyền, khóa, dữ liệu nhạy cảm, tài chính, control plane, backup, audit. Với mỗi tài sản, mô tả hành động tạo/đọc/sửa/xóa/chia sẻ/khôi phục và quyền cần thiết.

### Bước 2 — Xác định trust boundary và nguồn authority

Vẽ data flow và đánh dấu **đâu là nguồn đúng** của actor, resource state, tenant, policy decision, transaction commit và external outcome. Không để các service khác nhau đoán ý nghĩa một field thiếu.

### Bước 3 — Lập inventory mặc định

Điền: default khi thiếu cấu hình, giá trị rỗng/null, schema lỗi, phiếu quyền thiếu, cache miss, config version không khớp, SDK đổi default và process khởi động lại.

### Bước 4 — Phân tích failure mode theo cạnh

Ở từng edge của data flow, thử: unavailable, timeout, delayed response, duplicate, reordered, stale, malformed, unauthorized, overload, partial commit và recovery. Gắn hậu quả lên tài sản, không chỉ lên status HTTP.

### Bước 5 — Quy định phản ứng và trách nhiệm

Xác định cái gì **deny**, cái gì **retry**, cái gì **có thể stale**, cái gì **pending**, cái gì phải **compensate**, và ai là owner khi outcome không xác định. Không để người viết code tự quyết bằng catch-all.

### Bước 6 — Chốt bằng chứng kiểm chứng

Test không chỉ response mà cả DB version, object access, audit, message, payment provider reference, state machine và quyền cuối cùng. Chạy positive/negative/fault/concurrency tests theo rủi ro.

### Bước 7 — Review rollout, failover, rollback

Mô tả hành vi khi các version cùng chạy, khi region mới nhận traffic và khi khôi phục dữ liệu cũ. Bảo đảm security floor còn đúng và không phục hồi quyền/token/key bị hủy.

### Bước 8 — Ghi quyết định và quản lý rủi ro tồn dư

Review có owner, đánh giá mức độ nghiêm trọng, những giả định chưa kiểm chứng, điều kiện no-go, runbook và thời hạn khắc phục. Không gắn nhãn “approved” chỉ vì đã họp.

### 17.1. Bảng điền nhanh cho một review

| Trường | Câu hỏi |
|---|---|
| Component/action | Thành phần nào thực thi và thao tác nào có rủi ro? |
| Input/default | Trường nào có thể thiếu, rỗng, null, stale hoặc sai version? |
| Dependency | IdP, PDP, DB, queue, provider, config store nào liên quan? |
| Failure trigger | Timeout, outage, crash, retry, concurrent update, malformed? |
| Asset/impact | Dữ liệu/quyền/tiền/availability nào bị ảnh hưởng? |
| Invariant | Điều kiện nào **phải tiếp tục đúng**? |
| Expected response | Deny, unavailable, retry, pending, compensate, quarantine? |
| Evidence/test | Kiểm chứng ở nguồn có thẩm quyền nào? |
| Owner/alert | Ai được báo và phản ứng ra sao khi vi phạm? |
| Residual risk | Vẫn còn điều gì không thể bảo đảm tuyệt đối? |

## 18. Ví dụ đầy đủ: export dữ liệu nhạy cảm qua async worker

**Bối cảnh:** ứng dụng SaaS nhiều tenant có API `POST /exports`. User chọn dataset, hệ thống kiểm tra quyền và step-up authentication theo rủi ro. Sau khi được phép, một worker tạo file CSV trong private object store; người dùng tải file qua đường có authorization và thời hạn.

### 18.1. Happy path chưa đủ

```text
1. User đăng nhập hợp lệ.
2. API check report.export (Permit).
3. Job được tạo.
4. Worker tạo file.
5. User tải file.
```

Đường đi này bỏ qua các câu hỏi: nếu `tenant_id` thiếu? Nếu PDP timeout? Nếu role bị revoke khi job chờ? Nếu worker ghi file rồi crash? Nếu signed URL bị cấp nhưng file chưa tải? Nếu audit lỗi? Nếu browser retry?

### 18.2. Review bảng defaults

| Điểm quyết định | Default cần bảo vệ |
|---|---|
| Chọn tenant/dataset | Tenant từ principal/ownership, dataset không rõ → từ chối |
| Chọn cột dữ liệu | Chỉ cột được phép; cột nhạy cảm không tự được thêm |
| Step-up requirement | Không có bằng chứng xác minh → không phát hành dữ liệu |
| Chia sẻ file | Private, quyền tải theo principal, TTL có giới hạn |
| Job TTL và size | Có deadline, giới hạn hàng/byte/quota |
| Storage egress | Không cho worker gửi file ra URL do client tự chọn |
| Audit | Event commit/export/download theo hợp đồng, không sampling nếu bắt buộc |
| Lỗi/unknown | Không tự chuyển sang Completed hoặc Public |

### 18.3. Review bảng failure modes

| Tình huống | Nguy cơ | Hành vi mong đợi |
|---|---|---|
| PDP timeout trước tạo job | Bypass quyền | Không tạo job, trả không khả dụng |
| Role bị revoke sau enqueue | Xuất dữ liệu sau khi mất quyền | Theo policy, recheck trước xử lý hoặc publication |
| Message được giao hai lần | Tạo hai file/export hoặc tính phí lặp | Idempotent job/output publication |
| Worker lỗi sau ghi file tạm | Tệp bị bỏ quên hoặc công khai sai | Quarantine, reconcile, không báo Completed |
| Storage trả timeout lúc ghi | Trạng thái file chưa rõ | Kiểm tra object/version/digest và job state |
| Tệp được tạo nhưng validator lỗi | Công bố nội dung chưa kiểm tra | Không publish |
| Signed URL được cấp nhưng chưa tải | Audit download giả | Phân biệt link issued với actual object access |
| Audit collector down | Thiếu dấu vết | Durable outbox hoặc chặn action bắt buộc theo policy |
| Client retry sau 202 | Job trùng | Scoped idempotency key + DB uniqueness |
| Tenant A thử report của B | Data leak | Deny tại API, worker, storage |
| Legacy API không biết field step-up | Bypass policy | Security floor xuyên version |

### 18.4. Một hành vi API rõ ràng

```json
{
  "request_status": "ACCEPTED",
  "job_id": "job-91f",
  "artifact_status": "NOT_READY",
  "message_code": "EXPORT_QUEUED"
}
```

Với job thất bại hoặc chưa có bằng chứng, response không nên tuyên bố `export completed`. Khi PDP lỗi, trả lỗi có mã chuẩn hóa; không trả chi tiết policy nội bộ hoặc dữ liệu tenant khác.

## 19. Mã giả: phân biệt Permit, Deny và dependency failure ở điểm ghi

```typescript
type ExportCreationResult =
  | { kind: "ACCEPTED"; jobId: string }
  | { kind: "DENIED"; messageCode: string }
  | { kind: "UNAVAILABLE"; messageCode: string }
  | { kind: "CONFLICT"; messageCode: string };

async function createExport(
  principal: VerifiedPrincipal,
  command: ValidatedExportCommand
): Promise<ExportCreationResult> {
  const report = await reportRepo.findByTenant({
    id: command.reportId,
    tenantId: principal.tenantId
  });
  if (!report) {
    return { kind: "DENIED", messageCode: "REPORT_NOT_ACCESSIBLE" };
  }

  const decision = await requireExportPermission(principal, report);
  if (decision.kind === "DENY") {
    return { kind: "DENIED", messageCode: "EXPORT_FORBIDDEN" };
  }
  if (decision.kind !== "PERMIT") {
    return {
      kind: "UNAVAILABLE",
      messageCode: "EXPORT_AUTHORIZATION_UNAVAILABLE"
    };
  }

  const stepUp = await verifyRequiredStepUp({
    principal, action: "reports.export", resource: report
  });
  if (!stepUp.satisfied) {
    return { kind: "DENIED", messageCode: "STEP_UP_REQUIRED" };
  }

  const result = await jobRepo.transaction(async (tx) => {
    // Idempotency: unique per principal, tenant, action and parameters.
    const existing = await tx.commands.findScoped(command);
    if (existing) return existing.result;

    // Recheck version/authorization-sensitive state near commit.
    const job = await tx.jobs.insertIfCurrent({
      actorId: principal.id,
      tenantId: principal.tenantId,
      reportId: report.id,
      reportVersion: report.version,
      filters: validateAuthorizedFilters(command.filters, report),
      state: "QUEUED"
    });
    if (!job) return { kind: "CONFLICT", messageCode: "STALE_REPORT" };
    await tx.outbox.insertRequiredAudit({
      type: "data.export.job_accepted",
      actorId: principal.id,
      tenantId: principal.tenantId,
      jobId: job.id
    });
    const accepted = { kind: "ACCEPTED", jobId: job.id };
    await tx.commands.storeScopedResult(command, accepted);
    return accepted;
  });

  return result;
}
```

Đoạn trên là **mã giả minh họa**, không phải triển khai hoàn chỉnh: cần xử lý exception từ DB/IdP/PDP, uniqueness/transaction isolation, revocation ngay trước side effect, quyền theo trường dữ liệu, rate limits, audit đầy đủ và cách biểu diễn outcome khi connection mất sau commit. Mục đích là cho reviewer thấy **đường Permit phải rõ ràng và kết quả commit phải có authority**, không để một catch-all thay quyết định bằng true.

## 20. Thiết kế fault injection không tạo sự cố production

**Fault injection** chủ động mô phỏng lỗi để xác minh hệ thống phản ứng đúng. Cần môi trường thích hợp, dữ liệu giả, quota và phạm vi được duyệt. Không thử ngắt toàn bộ IdP production hay làm nghẽn DB thật mà không có kế hoạch/ràng buộc vận hành.

### 20.1. Các loại lỗi cần bơm

| Lớp | Lỗi mô phỏng | Kiểm chứng |
|---|---|---|
| Policy | PDP timeout, 500, malformed response | Không cấp quyền khi chưa có Permit |
| Authn | Token expired, wrong audience, JWKS unavailable | Không tự bỏ xác minh |
| Data | Record missing, tenant null, stale version | Không lộ data, không commit state sai |
| Network | Delay, drop, connection reset, DNS failure | Retry budget và deadline đúng |
| Queue | Duplicate, reorder, delayed delivery | Idempotency, state guard và audit |
| DB | Deadlock, rollback, lost ack sau commit | Không báo thành công giả hoặc tạo hiệu ứng trùng |
| Provider | Timeout sau side effect | Reconciliation, không double charge |
| Cache | Permit stale, cache unavailable | Không cấp quyền cũ trái policy |
| Observability | Collector down, redaction failure marker | Không log secret, audit bắt buộc không mất |
| Storage | Write partial, permission denied, object missing | Không public artifact chưa xác minh |
| Config | Missing flag, invalid enum, version drift | Default an toàn và cảnh báo |
| DR | Failover vào bản quyền/session cũ | Không phục sinh revoke |

### 20.2. Test phải quan sát tác động, không chỉ mã HTTP

Với mỗi lỗi, lưu bằng chứng tại:

- **Response:** status, mã lỗi, thông điệp và loại kết quả.
- **Database:** state, row version, tenant, số transaction đã commit.
- **Queue/outbox:** event ID, delivery, backlog, retry và dedupe.
- **Object storage:** file có tồn tại, có thể tải, ACL, TTL và content type không.
- **External provider:** reference và số business effect thật.
- **Audit:** actor, action, resource, decision, outcome, gap và retention.
- **Observability:** alert, policy mismatch, quá tải và kiểm soát dữ liệu nhạy cảm.

Một test được coi là **FAIL** nếu API trả `403` nhưng DB đã cập nhật đối tượng trước khi phát hiện thiếu quyền.

## 21. Ma trận kiểm thử tổng hợp cho design review

| Ca thử | Trigger | Kỳ vọng an toàn |
|---|---|---|
| Endpoint chưa khai báo auth | Gọi route mới chưa có middleware | Không tự thành public |
| Không có credential | Gọi private API vô danh | Không cho phép |
| Wrong audience/issuer | Token chữ ký hợp lệ nhưng sai target | Từ chối |
| IdP/JWKS outage | Không tải được key mới | Không bỏ kiểm tra chữ ký/trust |
| Session revoked | Token/cookie cũ sau logout/revoke | Không cấp lại quyền |
| Policy missing | Không có rule cho action mới | Deny hoặc unavailable, không Permit |
| PDP timeout | Policy evaluation quá hạn | Không thực thi action nhạy cảm |
| Policy malformed | PDP trả response sai schema | Không đoán Permit |
| Role null/unknown | Principal không có role hợp lệ | Không mặc định admin |
| Tenant missing | Record không có tenant owner | Không coi là public |
| Client spoofed scope | Body/header tự khai tenant khác | Không đổi authoritative tenant |
| Data filter rỗng | Không truyền filter vào query | Không trả toàn bộ tenant khác |
| Serializer khác version | Response chứa field mới | Không lộ private data |
| Default share | User không chọn đối tượng nhận | Private và không public link |
| Secret manager down | Không cấp được service credential | Không dùng secret hard-coded |
| TLS/cert invalid | Cert mismatch/expired | Không tắt verification |
| NetworkPolicy missing | Pod/worker chưa có policy dự kiến | Từ chối deploy hoặc bảo vệ bởi tầng khác đã test |
| Feature flag missing | Config service lỗi | Không bật đường bypass |
| Stale Permit | Role bị thu hồi nhưng cache chưa cập nhật | Không cấp quyền trái freshness policy |
| Replica lag | Quyền cũ xuất hiện sau failover | Không hồi sinh quyền đã thu hồi |
| DB conflict | Hai request đổi cùng resource | Không commit transition trái phép |
| Audit outbox fail | Commit admin action khi outbox không ghi được | Transaction rollback/chặn theo policy |
| Broker duplicate | Job/event gửi hai lần | Không double business effect |
| Message reordered | Event version cũ đến sau | Không ghi đè state mới |
| Worker stale lease | Lease hết, worker báo hoàn tất | Không nhận kết quả không hợp lệ |
| Provider timeout | Đã xử lý nhưng mất phản hồi | UNKNOWN/PENDING và reconciliation |
| Client retry | Request tạo job gửi lại | Scoped idempotency ngăn trùng |
| Validation service down | Scanner/validator không sẵn sàng | Không công bố file chưa kiểm tra |
| Storage permission error | Ghi file không thành công | Không báo Published |
| Log exception | Error chứa marker token giả | Không lộ marker qua log/trace/alert |
| Collector outage | Telemetry không gửi được | Hạn chế buffer; không fallback log raw data |
| Rate limiter outage | Thử flood request đắt tiền | Không để vô hạn theo policy |
| Retry storm | Các tầng cùng retry khi network lỗi | Có budget/backpressure |
| Mixed-version | Một số node dùng policy/schema cũ | Security floor còn đúng |
| Rollback | Code cũ chạy sau revoke IAM | Không phục sinh quyền/session/key |
| Happy path | User hợp lệ với đủ policy và state | Hoàn thành đúng, không bị chặn không cần thiết |

### 21.1. Bảng ưu tiên test

Không phải hệ thống nào cũng chạy mọi ca mỗi lần commit. Dựa trên thay đổi và threat model, ưu tiên:

1. **Bắt buộc/critical:** bypass authn/authz, tenant isolation, key compromise, giao dịch không thể đảo ngược, audit thay đổi đặc quyền.
2. **Rủi ro cao:** queue retry, dữ liệu export, lưu trữ nhạy cảm, schema migration và cache quyền.
3. **Theo thay đổi:** default framework, network, telemetry, availability và UI.

Nếu một test critical thất bại, **không dùng tỷ lệ tổng “95% test PASS” để cho phép triển khai**. Cần sửa hoặc có quyết định rủi ro theo quy trình phù hợp với giới hạn an toàn của tổ chức.

## 22. Design review record và quyết định Go/No-Go

Một kết quả review có ích phải trả lời **đã kiểm tra điều gì, bằng chứng nào đạt, cái gì chưa biết và ai chịu trách nhiệm**.

### 22.1. Mẫu ghi nhận quyết định

```yaml
# Mẫu minh họa báo cáo, không phải config sản xuất.
design_review:
  topic: "Review default và failure mode"
  system: "sensitive-report-export"
  owner: "data-platform"
  change: "move export processing to async workers"
  key_invariants:
    - "no unauthorized cross-tenant export"
    - "no export when required authorization is indeterminate"
    - "no duplicate business effect after retry"
    - "required audit evidence for export lifecycle"
  reviewed_defaults:
    - "private artifact visibility"
    - "bounded job TTL and quota"
    - "deny on missing tenant/policy"
  reviewed_failures:
    - "PDP unavailable"
    - "queue duplicate and reorder"
    - "provider or object store timeout"
    - "audit sink failure"
  evidence:
    - "cross-tenant negative tests"
    - "fault injection and idempotency tests"
    - "audit/outbox reconciliation"
  decision: "no-go-until-critical-tests-pass"
  residual_risks:
    - "monitor provider reconciliation latency"
```

### 22.2. Điều kiện Go

- Invariant bảo mật trọng yếu có bằng chứng đạt trên **đường bình thường và lỗi**.
- Các default chưa cấu hình được kiểm soát và không tạo quyền rộng.
- Các trạng thái lỗi/unknown có hành vi rõ, người dùng và hệ thống không được thông báo sai kết quả.
- Retry, transaction, audit và reconciliation phù hợp loại side effect.
- Rollout/canary có security guardrails, kế hoạch rollback/roll forward an toàn.
- Quyền vận hành, secret, logging và cơ chế ứng cứu được review.

### 22.3. Điều kiện No-Go

- Bất kỳ đường nào cho truy cập vượt quyền khi policy/identity lỗi.
- Một field thiếu, null hoặc config lỗi có thể mở quyền admin, public object hoặc cross-tenant.
- Thao tác tiền, IAM hoặc xóa dữ liệu có thể bị lặp sau timeout mà không có bảo vệ.
- Audit bắt buộc bị mất âm thầm sau commit.
- Rollback/restore chỉ khả thi bằng cách mở lại credential, phiên hoặc cơ chế xác thực đã bị loại.
- Có đường fallback debug/logging gây rò credential hay dữ liệu nhạy cảm.
- Không có bằng chứng trạng thái thực sau partial failure đối với action có hậu quả lớn.

## 23. Sai lầm phổ biến khi review

| Sai lầm | Vì sao sai? | Cách sửa |
|---|---|---|
| Chỉ kiểm tra happy path | Không thấy branch lỗi và unknown | Test negative/fault và hậu quả thật |
| “Mặc định nào cũng dùng 0/false” | Một giá trị mặc định có thể đảo nghĩa theo context | Định nghĩa semantics tường minh |
| Gộp Deny và timeout thành cùng một quyết định | Che nguồn lỗi và tạo hành vi tùy tiện | Tách Deny/Indeterminate/Unavailable |
| Bỏ qua cấu hình SDK/framework | Default của dependency có thể đổi | Contract tests và runtime verification |
| “Có cache là ổn khi PDP down” | Permit stale có thể cấp quyền sau revoke | Freshness policy, epoch và expiration |
| Retry vô hạn để tăng độ tin cậy | DoS và side effect trùng | Retry budget, scoped idempotency |
| “HTTP 200 nghĩa là giao dịch thành công” | Bước ngoài có thể chưa hoàn tất | Authority state và confirmation |
| “Rollback là trả mọi thứ về snapshot cũ” | Phục sinh quyền/khóa/session bị hủy | Phân tách security state và code rollback |
| Khi audit lỗi thì chỉ log warning | Commit nhạy cảm mất bằng chứng | Outbox bền vững/chặn theo policy |
| Tắt security control để giữ uptime | Mở cửa cho hành động trái phép | Degrade theo loại action, fail safely |
| Kiểm tra một node là đủ | Mixed-version hoặc region khác có policy khác | Compatibility và failover tests |
| Không có owner cho fallback | Exception tạm thời tồn tại vô hạn | Owner, thời hạn, audit và kế hoạch sunset |

## 24. Bài tập thực hành

**Bối cảnh:** một hệ thống quản lý doanh nghiệp cung cấp API thay đổi quyền truy cập tài liệu. API có cache policy 15 phút, job export chạy nền và bucket lưu tệp dùng chung. Khi PDP gặp lỗi, backend đang dùng kết quả Permit cũ; khi broker không sẵn sàng, ứng dụng trả 200 nhưng chưa lưu job; khi audit sink đầy, code ghi warning rồi tiếp tục.

Hãy:

1. Viết **bốn bất biến** liên quan IAM, tenant, trạng thái job và audit.
2. Liệt kê các **default** nguy hiểm trong mô tả trên, bao gồm cache TTL và visibility của bucket.
3. Tạo bảng ít nhất **sáu failure modes** với trigger, hậu quả, hành vi mong đợi và bằng chứng.
4. Đề xuất trạng thái API rõ ràng cho `Accepted`, `Committed`, `Pending` và `Unknown`.
5. Thiết kế cách giảm rủi ro cache Permit khi role hoặc session vừa bị thu hồi.
6. Đề xuất cách lưu job và audit cùng transaction/outbox, xử lý broker outage mà không báo thành công giả.
7. Thiết kế ba test fault-injection và hai test multi-tenant, kiểm tra cả DB và object storage.
8. Nêu các **No-Go conditions** khiến thiết kế chưa được triển khai.

**Gợi ý hướng xử lý:** chỉ sử dụng cache quyền theo freshness/thời hạn đã được phê duyệt; không để lỗi PDP tạo Permit mới. Đưa job vào kho bền vững rồi mới trả “đã tiếp nhận”; phát outbox sau commit. Artifacts mặc định private và download phải được phân quyền. Audit bắt buộc gắn với transaction quan trọng. Khi không thể xác minh outcome, dùng trạng thái chờ/không xác định và đối soát, không dùng `success=true`.

## 25. Checklist trước khi phê duyệt kiến trúc

- [ ] Đã xác định tài sản, actor, action, resource, tenant và security invariants.
- [ ] Có data-flow/trust-boundary diagram cho API, IdP/PDP, DB, cache, queue, vendor, audit và control plane.
- [ ] Đã inventory mọi default quan trọng ở code, schema, policy, IaC, SDK, config và UI.
- [ ] Đã test missing/null/empty/invalid/stale version của input và cấu hình.
- [ ] Endpoint riêng không mặc định public; token được xác minh đúng issuer, audience, algorithm và hiệu lực.
- [ ] Không có default role admin hoặc quyền service account quá rộng; fail missing policy không Permit.
- [ ] Tenant/resource ownership không lấy từ body/header tự khai; record thiếu owner không tự public.
- [ ] Schema, serializer và database không tạo mass assignment hoặc lộ field nhạy cảm.
- [ ] Storage mặc định private; link chia sẻ, download và export có scope/TTL/authorization.
- [ ] Feature flag không được bỏ security invariant và có audit thay đổi.
- [ ] Secret/TLS/certificate lỗi không dẫn tới dùng credential hard-coded hoặc tắt verification.
- [ ] Decision phân biệt Permit, Deny, Indeterminate và Unavailable; action nhạy cảm không thực thi khi không có Permit.
- [ ] Cache có scope, policy version/freshness và revoke behavior phù hợp từng action.
- [ ] Retry, duplicate, reorder, lease, timeout, provider unknown và partial commit đã có hợp đồng.
- [ ] Transaction/outbox/idempotency và audit bền vững đã được kiểm thử ở các đường có side effect.
- [ ] Khi scanner, validator hay PDP không hoạt động, dữ liệu nhạy cảm không được tự công bố.
- [ ] Logging/tracing/error reporting không ghi raw token, secret, mật khẩu hoặc dữ liệu quá mức.
- [ ] Suy giảm dịch vụ theo mức rủi ro đã được phê duyệt; không bỏ authn/authz để khôi phục uptime.
- [ ] Có resource limits, deadline, retry budget, rate limit và backpressure ngăn lỗi lan truyền.
- [ ] Có security guardrails cho canary, failover, mixed-version và rollback.
- [ ] Restore/rollback không làm sống lại quyền, session, key hoặc cấu hình đã bị loại bỏ.
- [ ] Test bao gồm positive, negative, fault-injection, concurrency, multi-tenant và end-to-end oracle.
- [ ] Mọi No-Go chưa giải quyết đều được chặn; rủi ro tồn dư có owner, thời hạn và kế hoạch hành động.
- [ ] Đã có runbook sự cố và bằng chứng thực tế rằng default/failure behavior đúng như thiết kế.

## Ghi nhớ

**Review default và failure mode** là kiểm tra một thiết kế khi **không đủ thông tin, không đủ phụ thuộc hoặc không có đường thành công hoàn chỉnh**. Mặc định an toàn phải được cưỡng chế bởi hệ thống, không phải trông chờ người dùng hoặc operator chọn đúng. Hãy phân biệt **Deny với Unknown**, **Accepted với Committed**, **timeout với thất bại đã xác minh**, và **rollback code với rollback trạng thái bảo mật**. Khi từng action có invariant, failure behavior, cách phục hồi và bằng chứng kiểm chứng cụ thể, kiến trúc mới bảo vệ được **đặc quyền tối thiểu, phòng vệ chiều sâu, ranh giới tin cậy và tính đúng đắn ngay cả trong tình huống lỗi**.
