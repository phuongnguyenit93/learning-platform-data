# Giữ backward compatibility có kiểm soát

**Backward compatibility** (tương thích ngược) là khả năng một phiên bản mới của hệ thống tiếp tục phục vụ những client, dữ liệu, thông điệp hoặc quy trình được xây dựng cho phiên bản trước trong **phạm vi đã cam kết**. Khi hiện đại hóa hệ thống cũ (*legacy refactoring*), điều này giúp tránh gián đoạn cho người dùng và các đối tác chưa thể nâng cấp đồng thời. Tuy nhiên, **giữ tương thích không đồng nghĩa giữ mãi hành vi cũ — nhất là hành vi đã không an toàn**.

**Giữ backward compatibility có kiểm soát** là thiết kế **hợp đồng tương thích có giới hạn**, duy trì một **ngưỡng bảo mật bắt buộc (security floor)** trên tất cả đường đang phục vụ, theo dõi người dùng còn phụ thuộc vào cơ chế cũ, chuyển đổi theo pha và **loại bỏ đường tương thích** sau khi đạt tiêu chí an toàn và vận hành. Không được sử dụng lý do “đối tác còn dùng API v1” để duy trì xác thực yếu, cho phép tenant không được xác minh, bỏ kiểm tra quyền theo tài nguyên hoặc chấp nhận khóa ký đã bị lộ.

Trong chương **Legacy refactoring** của module **Secure Design Principles**, bài này vận dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống** và thực hành **xác định ranh giới tin cậy, giảm bề mặt tấn công, đánh giá kiến trúc trước triển khai**. Một thiết kế chuyển đổi tốt phải hỗ trợ vận hành hợp lệ của client cũ **mà không làm suy yếu bất biến bảo mật cho mọi client**.

> **Nguyên tắc cốt lõi:** tương thích là một **ngoại lệ có chủ sở hữu và vòng đời**, không phải quyền miễn trừ kiểm soát an toàn. Mọi phiên bản còn hoạt động phải đạt security floor; cơ chế cũ không đạt ngưỡng phải được vá, cô lập, thay thế hoặc ngừng cung cấp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt backward compatibility, forward compatibility, behavioral compatibility, wire/data compatibility và security compatibility.
2. Xác định security invariants và ngưỡng bảo mật **không được hạ thấp** khi giữ API, client, token, schema hoặc message cũ.
3. Lập compatibility inventory: chủ thể phụ thuộc, mức sử dụng, ranh giới tin cậy, quyền, dữ liệu, phiên bản và ngày hết hạn.
4. Thiết kế **adapter/compatibility layer, versioned contract, expand–migrate–enforce–contract và strangler migration** mà không tạo đường bypass.
5. Quản lý **deprecation, sunset, feature flag, migration window, exception owner, risk acceptance và rollback** bằng tiêu chí rõ.
6. Kiểm thử các tổ hợp phiên bản, token, policy, dữ liệu, worker và trạng thái lỗi bằng positive/negative/security regression tests.
7. Ra quyết định khi nào tiếp tục hỗ trợ, khi nào sửa hành vi cũ và khi nào phải **ngừng một cơ chế không còn an toàn**.

## 1. Tương thích ngược là gì và giới hạn của nó?

Ví dụ, một SaaS quản lý hóa đơn đang chuyển từ API `/v1/invoices` sang `/v2/invoices`:

- Client v1 gửi một định dạng JSON cũ, mong đợi mã lỗi cũ và pagination cũ.
- Client v2 sử dụng schema mới, dữ liệu tenant rõ ràng và policy theo tài nguyên.
- Nhiều đối tác triển khai cố định trên v1, không thể nâng cấp trong một ngày.

Ứng dụng có thể tiếp tục nhận schema v1 và **chuyển đổi sang mô hình domain an toàn ở server**, trong khi vẫn áp cùng kiểm tra xác thực, tenant ownership và quyền trên từng hóa đơn. Nhưng nếu v1 cho phép truy cập hóa đơn bằng ID mà không kiểm tra owner, hành vi đó **không nên được duy trì** chỉ để tránh thay đổi response đối với caller từng lợi dụng lỗ hổng.

### 1.1. Phân biệt các dạng tương thích

| Dạng | Cần giữ gì? | Ví dụ | Lưu ý bảo mật |
|---|---|---|---|
| **Wire/protocol compatibility** | Message hoặc HTTP format, encoding, transport trong phạm vi hỗ trợ | Client cũ gửi JSON với field `invoice_no` | Không cho phép protocol yếu hoặc bỏ validation |
| **API contract compatibility** | Đường dẫn, kiểu dữ liệu, status, lỗi và cách gọi có cam kết | Hỗ trợ `/v1/invoices/{id}` | Mọi route/version phải có authn/authz phù hợp |
| **Behavioral compatibility** | Hành vi nghiệp vụ hợp lệ | Client hợp lệ vẫn xem được hóa đơn của mình | Không cố giữ hành vi truy cập trái phép |
| **Data/schema compatibility** | Code cũ đọc/ghi được dữ liệu trong cửa sổ di trú | Cột cũ tồn tại khi backfill cột mới | Không chuyển `NULL tenant` thành wildcard |
| **Event/message compatibility** | Producer/consumer cũ và mới trao đổi an toàn | Event v1 được chuẩn hóa về domain command mới | Không âm thầm bỏ field bảo mật bắt buộc |
| **Identity/authorization compatibility** | Chuyển token, role, scope hoặc policy có kiểm soát | Cấp token đúng audience cho API mới | Không giữ thuật toán/credential đã bị vô hiệu hóa |
| **Operational compatibility** | Rollout, monitoring, rollback, data repair | Hai phiên bản service chạy song song | Cả hai phải giữ invariant trong mixed-version window |
| **Forward compatibility** | Phiên bản cũ xử lý dữ liệu phiên bản mới theo hợp đồng | Ignore field tùy chọn không ảnh hưởng quyền | “Ignore unknown field” không áp cho field bảo mật trọng yếu |

**Tương thích không phải tất cả hoặc không có gì.** Có thể giữ đường đọc, nhưng giới hạn đường ghi nhạy cảm; hỗ trợ định dạng payload cũ nhưng yêu cầu token mới; giữ event cũ trong một kỳ chuyển đổi nhưng **không cho thiếu scope được hiểu thành quyền truy cập mọi dữ liệu**.

### 1.2. Điểm kết thúc mong muốn

Một giải pháp có kiểm soát thường đạt:

1. Client được cam kết còn được phục vụ **trong phạm vi đã công bố**.
2. Hợp đồng an toàn và policy có thể kiểm chứng qua tất cả phiên bản đang chạy.
3. Ngoại lệ tương thích có **đối tượng sử dụng, lý do, owner, TTL, bằng chứng bảo vệ và kế hoạch thoát**.
4. Usage của legacy được đo mà không ghi lộ dữ liệu nhạy cảm.
5. Có đường chặn/thu hồi khi rủi ro vượt ngưỡng; không cần mở rộng quyền để rollback.
6. API, token, code, role và dữ liệu cũ cuối cùng được **loại bỏ** theo kế hoạch.

## 2. Vì sao backward compatibility tạo nợ bảo mật?

Một cơ chế cũ thường kéo theo những giả định kiến trúc không còn đúng:

- Hệ thống ban đầu chỉ một tenant, chưa từng gắn tenant vào ID và cache.
- Một endpoint được tạo khi quyền chỉ có `admin/user`, nhưng nay có policy theo resource và trạng thái.
- Client cũ chỉ hiểu token dài hạn không ràng buộc audience.
- Các parser cũ chấp nhận field không biết hoặc mặc định public.
- Audit middleware chỉ gắn vào v2, trong khi batch v1 còn tạo side effect.
- Hai service sử dụng phiên bản schema khác nhau, một bên bỏ qua trường quan trọng.
- Adapter làm việc bằng service account rộng quyền để “bảo đảm lệnh cũ chạy”.

### 2.1. Bề mặt tấn công tăng theo các đường tương thích

```mermaid
flowchart TD
    C1["Legacy client v1"] --> G["API Gateway / Authn"]
    C2["New client v2"] --> G
    G --> A1["v1 compatibility adapter"]
    G --> A2["v2 controller"]
    A1 --> D["Shared domain authorization + invariants"]
    A2 --> D
    D --> DB[("Tenant-aware data")]
    D --> AUD[("Audit / Outbox")]
    A1 -. "Không được bỏ qua" .-> D
```

Sơ đồ minh họa một cấu trúc phù hợp: hai hợp đồng đầu vào khác nhau, nhưng **bất biến bảo mật và hành động domain được cưỡng chế ở tầng dùng chung**. Nếu adapter v1 gọi database trực tiếp thay vì qua điểm thực thi policy, có một đường bypass mới. Nếu API v1 được đặt trong mạng nội bộ, vẫn cần xác thực workload và resource authorization.

### 2.2. Nợ tương thích có hai chiều

| Cách làm | Nợ vận hành | Nợ bảo mật |
|---|---|---|
| Giữ endpoint v1 vô thời hạn | Nhiều đường code cần sửa và trực vận hành | Patch khó đồng bộ, policy drift, bề mặt tấn công tăng |
| Chấp nhận nhiều token format/algorithm | Nhiều verifier và hỗn hợp claim | Downgrade, nhầm audience/issuer, khóa cũ chưa thu hồi |
| Giữ role cũ cùng role mới | Permission mapping phức tạp | Union quyền có thể mở rộng đặc quyền |
| Dual-write schema vô thời hạn | Khó đối soát dữ liệu | Stale ownership, tenant mismatch, khôi phục trạng thái cũ |
| Dùng service account “migration-admin” | Phụ thuộc thao tác đặc quyền | Quyền rộng thành điểm pivot khi bị xâm nhập |

Mục tiêu không phải ép nâng cấp bất chấp hậu quả. Mục tiêu là **tối thiểu hóa cả rủi ro gián đoạn lẫn rủi ro duy trì lỗ hổng**, với quyết định có bằng chứng và hạn định.

## 3. Security floor: bất biến không thể thương lượng để giữ tương thích

**Security floor** là tập điều kiện tối thiểu bắt buộc cho mọi luồng còn được hỗ trợ, bất kể client, API version hoặc đường thực thi.

Ví dụ:

- Mọi endpoint truy cập dữ liệu riêng tư phải xác minh principal và quyền trên **resource/tenant** hiện hành.
- Không tin `user_id`, `tenant_id`, `role` tự khai trong payload/header để cấp quyền.
- Token sai issuer, audience, chữ ký, thuật toán được phép hoặc hiệu lực phải bị từ chối.
- Trạng thái `Unknown/Indeterminate` của policy **không được chuyển thành Permit**.
- Lệnh ghi nhạy cảm phải kiểm tra state transition/ownership và không commit sau khi guard thất bại.
- Revoke session/role/key phải có hiệu lực trên cả đường mới và legacy trong giới hạn đã phê duyệt.
- Không phát tán raw secret/token qua log, queue, trace hoặc error response.
- Thay đổi đặc quyền có audit intent bền vững theo yêu cầu; tương thích không làm mất evidence.

### 3.1. Compatibility không được làm yếu security floor

| Tình huống | Điều có thể tương thích | Điều không thể duy trì |
|---|---|---|
| Client v1 gửi field `invoice_no` | Map sang `invoiceId` và validate | Chấp nhận mọi invoice không kiểm tra owner |
| Token format cũ | Cấp token mới đúng audience qua migration hợp lệ | Tiếp tục tin khóa đã lộ hoặc token bỏ xác thực |
| Policy role đổi tên | Map role cũ sang quyền được phê duyệt | Mặc định role không biết thành admin |
| Schema tenant mới | Backfill và đọc trong cửa sổ migration | `tenant_id=NULL` nghĩa là được phép mọi tenant |
| Event v1 thiếu trường tùy chọn | Default an toàn hoặc tái dựng từ nguồn authority | “Không có tenant” → xử lý lệnh với quyền toàn cục |
| Chưa thể cập nhật mobile app | Hỗ trợ API v1 với security floor mới | Tắt TLS verification, cho phép mật khẩu yếu mãi mãi |
| Lỗi khi nâng cấp | Rollback về bản tương thích đã được vá | Rollback về phiên bản còn security bypass |

**Thay đổi hành vi cũ để sửa lỗ hổng là chủ đích đúng.** Nếu v1 trước đây trả 200 cho một truy cập chéo tenant và giờ trả 403/404, đó là **security bug fix**, không phải tương thích thất bại cần khôi phục.

### 3.2. Phân loại yêu cầu tương thích

1. **Must preserve:** hành vi hợp lệ đã cam kết, ví dụ dữ liệu cần thiết của client có quyền.
2. **May preserve temporarily:** cấu trúc payload, endpoint, status, thứ tự field không nhạy cảm hoặc luồng thao tác cũ.
3. **Must change:** thiếu tenant isolation, kiểm tra quyền không đủ, xử lý secret sai, token yếu, fail-open.
4. **Must deprecate:** đường hỗ trợ có rủi ro dù có biện pháp bù đắp, nhưng chỉ trong thời hạn được phê duyệt.

Lập bảng này trước khi code giúp tránh một reviewer vô tình yêu cầu giữ lại hành vi đã được xác định là lỗ hổng.

## 4. Lập compatibility inventory trước khi chuyển đổi

Không thể thiết kế lộ trình sunset nếu không biết **ai còn sử dụng và dùng để làm gì**. Inventory cần xác định **phụ thuộc thật**, mức rủi ro và điểm kiểm tra an toàn, thay vì chỉ đếm request tới v1.

| Trường thông tin | Ví dụ cần thu thập |
|---|---|
| Contract cũ | `GET /v1/invoices/{id}`, event `order.updated.v1` |
| Consumer | Web client, mobile phiên bản cũ, đối tác API, worker nội bộ |
| Owner/đầu mối | Nhóm phụ trách, đối tác, kênh liên hệ, SLA |
| Nghiệp vụ | Đọc hóa đơn, xuất báo cáo, cập nhật trạng thái |
| Tài sản/độ nhạy cảm | PII, dữ liệu tài chính, IAM, public content |
| Authentication | Token loại nào, issuer/audience, thời hạn, cách revoke |
| Authorization | Role/resource scope, PEP, điểm thực thi |
| Runtime usage | Request theo phiên bản/client hợp lệ, error, endpoint |
| Đường phụ trợ | Queue, batch, export, webhook, DB reader, SDK |
| Compatibility gap | Field đổi, error semantics, schema/event profile |
| Rủi ro/biện pháp | Bypass, fallback, rate limit, quota, audit |
| Milestone | Migration start, deprecation, sunset, closure evidence |

### 4.1. Đo usage không đồng nghĩa thu thập PII vô hạn

Các tín hiệu hữu ích gồm:

- Số lượng request theo API version, endpoint template và loại operation.
- Số client/consumer **đã biết** còn hoạt động qua định danh được bảo vệ.
- Tỷ lệ lỗi, timeout, 401/403, policy drift và khả năng rollback.
- Event/queue consumer cũ còn nhận schema nào, số job pending.
- Kênh đối tác đã xác nhận nâng cấp và thời điểm cắt traffic.
- Số exception còn tồn tại, owner, TTL và mức độ rủi ro.

Không dùng raw access token, email, IP hoặc user ID làm metric label; có thể ghi reference phù hợp trong audit/log bảo vệ để liên hệ owner. Không suy ra “không còn client” chỉ từ vài ngày không có traffic nếu có batch hàng tháng, chế độ offline hoặc workflow hiếm.

### 4.2. Phân biệt client thực và lưu lượng không đáng tin

Một request có header `X-Client-Version: v1` không chứng minh nó thực sự đến từ một client hợp lệ. Phiên bản client nên được xác định từ **contract, credential/client identity hoặc telemetry đáng tin phù hợp**, đồng thời vẫn coi header version là dữ liệu có thể giả mạo. Không dùng version do caller tự khai để **tắt authorization** hoặc chọn policy yếu.

## 5. Threat model theo pha, không chỉ theo API cuối

Trong migration, hệ thống thường có nhiều trạng thái:

```text
T0  Legacy only:        API v1 + DB schema cũ
T1  Expanded:           API v1 + adapter + schema mới
T2  Mixed traffic:      Client v1/v2, worker v1/v2 cùng chạy
T3  Enforced:           Policy mới áp cho mọi đường còn mở
T4  Contract phase:     Xóa legacy endpoint/field/role/key
T5  Post-sunset:        Chỉ còn các hợp đồng được hỗ trợ
```

Rủi ro có thể cao nhất ở **T1–T3** khi các phiên bản cùng sống:

- Service v1 chưa hiểu claim tenant mới.
- Worker cũ xử lý event từ producer mới nhưng bỏ qua field security.
- Cache key mới và cũ trùng, trả dữ liệu sai phạm vi.
- Một số node chấp nhận public key đã thu hồi.
- Một đường DB query mới có predicate tenant, nhưng report job cũ thì không.
- Feature flag do client điều khiển chọn policy cũ yếu hơn.
- Rollback bỏ mất cột chứa ownership, audit hoặc revocation epoch.

### 5.1. Mẫu review delta

| Câu hỏi | Trước | Trong migration | Đích cuối |
|---|---|---|---|
| Ai được xác thực? | User token v1 | Hai profile token có ranh giới tin cậy | Token profile được duyệt |
| Ai thực thi quyền? | Legacy service | Adapter + domain PEP + worker | Domain PEP ở mọi đường |
| Dữ liệu tenant ở đâu? | Map bên ngoài | Backfill `tenant_id` và dual-read có kiểm soát | Constraint và query tenant-aware |
| API nào tồn tại? | v1 | v1/v2 song song | v2, v1 đóng |
| Audit có đồng nhất? | Event catalog cũ | Map outcome và causal ID | Catalog version mới |
| Nếu lỗi phải làm gì? | Recovery runbook cũ | Chặn các đường không đạt security floor | Rollback/roll forward an toàn |

Threat modeling cần xét **cả các đường bị bỏ quên**: batch, cron, admin console, webhook, import/export, maintenance script và đối tác không trực tiếp gọi API chính.

## 6. Compatibility layer như bộ chuyển đổi, không phải cửa hậu

Một **compatibility layer** có thể nhận request v1, kiểm tra hợp đồng v1, chuyển đổi sang command domain đã chuẩn hóa và đưa qua cùng **authorization + state validation + audit** như v2.

### 6.1. Ranh giới trách nhiệm

| Tầng | Nên làm | Không nên làm |
|---|---|---|
| Gateway/edge | Xác thực kết nối/token, chọn đúng route và giới hạn request | Bỏ qua authn vì `/v1` |
| v1 adapter | Parse/validate schema cũ, map field và lỗi có kiểm soát | Tự tin role/tenant do client gửi |
| Domain API | Xác minh action/resource, tenant, state, permission | Phân biệt “client cũ” để cho quyền rộng |
| Data access | Query theo resource scope/tenant, constraint/version | Truy vấn tất cả rồi lọc sau khi trả |
| Audit/outbox | Ghi event theo outcome thực, đúng actor/scope | Bỏ audit để giảm overhead legacy |
| Legacy error mapping | Diễn đạt lỗi phù hợp hợp đồng được hỗ trợ | Đổi `403` thành response success giả |

### 6.2. TypeScript: chuyển DTO cũ nhưng không chuyển quyền

```typescript
type LegacyInvoiceRead = {
  invoice_no: string;
  tenant_id?: string; // Dữ liệu client gửi, không phải authority.
};

async function getInvoiceV1(
  principal: VerifiedPrincipal,
  input: LegacyInvoiceRead
) {
  const invoiceId = parseLegacyInvoiceNumber(input.invoice_no);
  const invoice = await invoiceRepository.findOne({
    invoiceId,
    tenantId: principal.tenantId // Từ principal đã xác thực.
  });
  if (!invoice) return notFound();

  const decision = await policy.evaluate({
    subject: principal,
    action: "invoice.read",
    resource: invoice
  });
  if (decision.effect !== "Permit") {
    return decision.effect === "Deny"
      ? forbidden()
      : serviceUnavailable();
  }

  // Chỉ chuyển representation; không bypass field-level authorization.
  const safeFields = pickAuthorizedInvoiceFields(principal, invoice);
  return ok(mapToLegacyResponse(safeFields));
}
```

Đây là **mã giả minh họa**, không chạy độc lập: hệ thống thực còn cần validation, issuer/audience, tenant delegation hợp lệ, rate limit, audit và xử lý exception. Nếu phải hỗ trợ cross-tenant hợp lệ, hãy mô hình hóa quyền đó riêng và kiểm chứng bằng nguồn policy, không chỉ tin `tenant_id` trong payload.

### 6.3. Không để adapter trở thành “God Service”

Adapter có thể dễ bị cấp quyền DB toàn cục vì phải biết cả schema cũ và mới. Giải pháp tốt hơn:

- Ánh xạ input cũ sang **domain command nhỏ**, sử dụng identity đã xác thực.
- Gọi service sở hữu dữ liệu qua API có authz thay vì bypass DB.
- Không mount secret/control-plane credential ngoài nhiệm vụ.
- Giới hạn số endpoint và thời gian tồn tại của adapter.
- Kiểm thử bypass bằng gọi trực tiếp các entrypoint/worker.
- Theo dõi mọi rule “legacy-only” cùng owner và ngày sunset.

## 7. Security invariants trong API versioning

Đường dẫn `/v1` và `/v2` khác nhau không có nghĩa security policy được quyền khác nhau về ngưỡng tối thiểu.

### 7.1. Versioned contracts

Một hợp đồng cần định nghĩa rõ:

- Path, method, content type, field được chấp nhận và field bắt buộc.
- Cách parse enum, missing/null/unknown field và giới hạn kích thước.
- Mã lỗi, error body, retry và idempotency semantics.
- Authentication profile và scope cần thiết cho từng action.
- Resource/tenant ownership, state transition và field-level authorization.
- Rate limit, quota và audit requirement.
- Version/cửa sổ deprecation và cách client phát hiện cần nâng cấp.

### 7.2. Những thay đổi có thể an toàn khi giữ version cũ

| Thay đổi | Ví dụ | Điều kiện |
|---|---|---|
| Alias field không nhạy cảm | `invoice_no` → `invoiceId` | Validate cả hai, không tạo ambiguous values |
| Bổ sung field response | `displayCurrency` | Không phát field nhạy cảm, client cũ có thể bỏ qua |
| Chặn input nguy hiểm | `role=admin` trong profile update | Có thể breaking đối với caller sai nhưng bắt buộc bảo vệ |
| Giới hạn output | Chỉ trả dữ liệu được phép đọc | Không vì v1 từng trả raw model mà tiếp tục rò |
| Mã lỗi khác do security fix | Cross-tenant chuyển từ 200 → 403/404 | Test hành vi đúng, thông báo thay đổi khi cần |
| Thêm field bảo mật bắt buộc | `resource_version` ở lệnh cập nhật | Không tự coi thiếu version là wildcard; thiết kế adapter chỉ khi có nguồn authority |

### 7.3. Không tin mọi field không biết

Giữ forward compatibility có thể yêu cầu client bỏ qua **field mở rộng tùy chọn**. Nhưng đối với server, việc lặng lẽ bỏ qua một **field ràng buộc bảo mật mới** có thể làm lệnh được xử lý thiếu điều kiện. Cần phân loại:

1. Unknown field không nhạy cảm → reject hoặc ignore theo contract.
2. Field có ảnh hưởng quyền/tenant/state → cần validation và semantics rõ.
3. Field vắng mặt nhưng bắt buộc cho security floor → không mặc định allow.
4. Field có thể được tái dựng từ nguồn authority → chỉ tái dựng ở server có kiểm tra.

## 8. Token, phiên và crypto compatibility phải có giới hạn

Đây là một trong các khu vực **không thể “giữ mọi thứ cũ cho chạy”**.

### 8.1. Những nguy cơ khi hỗ trợ token cũ

- Token không có `aud` hoặc verifier bỏ kiểm tra audience.
- Nhiều issuer cùng được tin nhưng không có mapping scope rõ.
- Token ký bằng thuật toán/khóa không còn được phép.
- Session cũ kéo dài quá mức và không bị thu hồi khi người dùng đổi quyền.
- JWT verifier tự lấy key từ URL do token tự cung cấp.
- Chế độ migration chấp nhận claim `isAdmin` không được xác minh.
- Một phiên bản node hoặc edge cache còn tin khóa đã bị lộ.

### 8.2. Chính sách thay thế hợp lý

| Trường hợp | Có thể thực hiện | Tuyệt đối tránh |
|---|---|---|
| Rotation định kỳ | Cửa sổ tin key cũ chưa lộ theo policy, key version rõ | Chấp nhận key cũ vô thời hạn |
| Key bị lộ | Dừng tin key bị lộ, thu hồi/reissue token theo ứng cứu | Kéo dài trust chỉ để client cũ không phải đăng nhập lại |
| Token cũ thiếu scope | Exchange/reissue token qua authentication hợp lệ, ràng buộc audience | Gán scope rộng tự động nếu field thiếu |
| Đổi IdP | Migration federation có issuer allowlist, mapping và expiry | Tin token từ mọi issuer trong giai đoạn chuyển |
| SSO client cũ | Đường nâng cấp/tái xác thực theo thời hạn | Tắt MFA/step-up hoặc signature verification |
| Client không hỗ trợ TLS tối thiểu | Thông báo nâng cấp hoặc ngừng kết nối không đạt policy | Bật cipher/protocol bị loại để duy trì |

**Không có universal token migration algorithm.** Cửa sổ, issuer và grant phụ thuộc giao thức, chính sách, nhóm client và mức rủi ro; với credential đã bị lộ, xử lý sự cố có thể yêu cầu **ngừng ngay** thay vì đi theo lịch sunset bình thường.

### 8.3. Phân biệt “đọc dữ liệu cũ” với “phát credential yếu mới”

Hệ thống có thể cần **giải mã dữ liệu đã mã hóa bằng key version cũ** trong một cửa sổ di trú, trong khi không được tiếp tục **ký token mới bằng khóa bị thu hồi**. Tách quyền `decrypt historical data` khỏi quyền `sign new credentials`; cả hai cần audit, giới hạn thời hạn và quyền.

## 9. Role, policy và permission migration

Khi chuyển từ RBAC đơn giản sang ABAC/ReBAC hoặc chính sách theo tài nguyên, việc giữ role cũ cần **mapping có ngữ nghĩa**, không dùng phép hợp nhất quyền tùy tiện.

### 9.1. Anti-pattern: union quyền cũ và mới

```text
legacy_role = EDITOR
new_policy  = CAN_READ_OWN_INVOICES

NGUY HIỂM:
  effective_permissions = legacy_permissions UNION new_permissions
  -> legacy EDITOR có thể tiếp tục xuất/sửa mọi hóa đơn.

AN TOÀN HƠN:
  - Xác định action/resource/tenant/context.
  - Áp security floor bất biến cho cả legacy và new.
  - Mapping role được phê duyệt và kiểm thử negative.
  - Sunset đường kiểm tra role toàn cục yếu.
```

### 9.2. Shadow evaluation có bảo vệ

Có thể chạy policy mới ở chế độ chỉ đánh giá để hiểu khác biệt:

| Kết quả cũ | Kết quả mới | Câu hỏi |
|---|---|---|
| Permit | Permit | Có đúng actor/resource/scope và outcome? |
| Permit | Deny | Policy cũ quá rộng, policy mới quá hẹp hay change hợp lệ? |
| Deny | Permit | Policy mới có tạo quyền không mong đợi? |
| Indeterminate | Permit/Deny | Có missing context hoặc dependency lỗi? |

**Shadow mode không bảo vệ nếu hệ thống tiếp tục thực thi Permit cũ vốn vượt security floor.** Trước khi shadow policy mới, cần sửa hoặc bọc **guard tối thiểu không thể bypass** tại điểm thực thi, rồi mới cho thử so sánh những rule bổ sung. Không log raw principal/token/PII để so policy; dùng reference và metadata hạn chế.

### 9.3. Quyền đã thu hồi là security state không được rollback

Khi role hoặc session bị revoke, client cũ, cache cũ và job đang chờ phải tôn trọng quy tắc thu hồi. Nếu policy store thất bại, không được hồi sinh bản Permit cũ ngoài freshness window cho phép. **Rollback code không đồng nghĩa rollback revocation epoch, IAM grants hoặc khóa đã bị hủy.**

## 10. Schema và dữ liệu: expand–migrate–enforce–contract

Thay đổi database trong một hệ thống đang hoạt động đòi hỏi hỗ trợ tạm thời nhiều phiên bản. Pattern thực dụng:

1. **Expand:** thêm cột/constraint/structure mới theo cách đọc được khi các node đang nâng cấp.
2. **Migrate/backfill:** chuyển dữ liệu từ nguồn có thẩm quyền; kiểm chứng integrity và ownership.
3. **Enforce:** áp ràng buộc mới khi dữ liệu/đường thực thi đã đáp ứng; mở traffic theo pha.
4. **Contract:** bỏ cột/đường đọc cũ sau khi không còn consumer hợp lệ; thu hồi quyền tạm.

### 10.1. Ví dụ thêm tenant cho bảng legacy

```sql
-- SQL minh họa; chưa có transaction và kiểm soát đầy đủ.
ALTER TABLE invoices
  ADD COLUMN tenant_id TEXT NULL;

-- Backfill từ bảng mapping đáng tin thay vì input client.
UPDATE invoices AS i
SET tenant_id = m.tenant_id
FROM authoritative_invoice_tenant_map AS m
WHERE i.id = m.invoice_id
  AND i.tenant_id IS NULL;

-- Trước khi mở API đa tenant:
-- 1. Kiểm tra bản ghi chưa có owner; cách ly nếu không xác minh được.
-- 2. Sửa API, worker, cache, export, query để enforce tenant.
-- 3. Đặt NOT NULL/index/foreign key hoặc row-level policy phù hợp.
-- 4. Test chéo tenant qua mọi đường v1/v2.
```

**Không hiểu `tenant_id = NULL` là dữ liệu public hoặc thuộc mọi tenant.** Một bản ghi chưa backfill là **chưa có quyền sở hữu được xác minh**, không phải bằng chứng cho phép.

### 10.2. Dual-read/dual-write cần authority

| Câu hỏi | Yêu cầu |
|---|---|
| Nguồn nào là source of truth? | Phải rõ ở từng pha; không đoán khi dữ liệu không khớp |
| Nếu ghi một nguồn thành công, nguồn kia lỗi? | Durable intent, reconciliation và retry có giới hạn |
| Nếu dữ liệu mới từ chối quyền? | Không fallback sang nguồn cũ trả Permit rộng hơn |
| Nếu update đến ngoài thứ tự? | Version/sequence, conditional write và idempotency |
| Nếu schema mới có field bảo mật bắt buộc? | Không để consumer cũ bỏ qua rồi commit lệnh trái policy |
| Khi rollback? | Không bỏ constraint/security state để về bản code không còn guard |

### 10.3. Data migration là sự kiện bảo mật

Các script backfill/repair có thể có quyền rộng; hãy cấp **quyền tối thiểu có phạm vi và thời hạn**, kiểm tra dữ liệu vào/ra, audit thay đổi ownership, bảo vệ backup và thu hồi credential sau khi xong. Dữ liệu thật phải được đối soát; chỉ kiểm tra số dòng bằng nhau không chứng minh tenant/permission đúng.

## 11. Event, queue và worker trong cửa sổ tương thích

Trong kiến trúc bất đồng bộ, producer mới và consumer cũ có thể chạy cùng lúc; message cũ còn lưu trong broker khi deploy mới.

### 11.1. Rủi ro event version

```json
{
  "schema_version": 1,
  "event_type": "invoice.export.requested",
  "invoice_id": "INV-204",
  "requested_by": "user:17"
}
```

Event v1 thiếu tenant, command id và authorization context. **Không an toàn** nếu consumer đoán `tenant=all` hoặc mặc định workload có quyền global. Một adapter được bảo vệ có thể:

- Kiểm chứng producer identity và event type.
- Resolve invoice từ nguồn authority, xác minh tenant và business state.
- Xác minh grant/permission theo hợp đồng và độ mới cần thiết.
- Ràng buộc command/idempotency key, hạn xử lý và outcome.
- Từ chối hoặc quarantine message không thể xác minh nguồn/quyền.

### 11.2. Giai đoạn đa phiên bản

| Tình huống | Mối nguy | Hướng kiểm soát |
|---|---|---|
| Producer v2 → consumer v1 | Consumer bỏ trường quyền/tenant mới | Gate event type/version; không gửi lệnh vượt security floor |
| Producer v1 → consumer v2 | Thiếu claim cần thiết | Resolve authoritative context hoặc reject |
| Retry cùng message v1/v2 | Business effect trùng | Scoped command ID, idempotency |
| Job cũ sống nhiều giờ | Quyền hoặc dữ liệu đã đổi | Reauthorization/expiry theo policy |
| DLQ chứa message cũ | Replay sau khi quyền đã thu hồi | Replay guard, version/state verification |
| Version fallback khi parsing lỗi | Bỏ trường security không hiểu | Reject, quarantine và alert thay vì cho qua |

**Đừng chuyển raw user access token vào queue** để consumer cũ “có gì dùng đó”. Dùng job record hoặc delegation có phạm vi/TTL được xác minh, đồng thời giới hạn khả năng xử lý lại khi token/permission đã mất hiệu lực.

### 11.3. Version contract cần có negative tests

Kiểm thử không chỉ event mới được parse:

- Message thiếu tenant/scope/resource version.
- Message có field mới trái nhau với field cũ.
- Message producer giả, version không biết, trùng command hoặc sai schema.
- Message đến sau khi job hết hạn/role bị revoke.
- Consumer cũ xử lý khi bản ghi đã thay đổi trạng thái.
- Retry sau timeout và replay từ dead-letter queue.

Mọi test cần quan sát **side effect thật**, không chỉ số lượng message đã được ack.

## 12. Khi nào giữ adapter, khi nào tách service riêng?

Một adapter đơn giản ở gateway/domain có thể phù hợp khi phiên bản cũ khác chủ yếu **schema và tên endpoint**. Nhưng nếu protocol cũ có parser phức tạp, dependency đã cũ hoặc bề mặt attack không thể chấp nhận trong cùng process, có thể cần **isolate compatibility service**.

| Kiểu triển khai | Phù hợp khi | Nguy cơ cần giải quyết |
|---|---|---|
| Adapter trong API mới | Khác biệt nhẹ về DTO/schema, cùng security contract | Quên guard hoặc lẫn DTO cũ với domain model |
| Compatibility service riêng | Protocol/parser cũ cần cô lập, phụ thuộc không đáng tin | Thêm network/identity boundary, service account/egress |
| Reverse proxy/gateway translation | Đường dẫn/header đơn giản, không xử lý domain resource | Gateway không đủ authority cho resource-level authz |
| Event/schema adapter | Consumer phải chuyển định dạng thông điệp | Source validation, missing fields, replay |
| Dual-stack dài hạn (ngoại lệ) | Consumer quan trọng chưa nâng cấp đúng hạn | Policy drift và tăng nợ bảo mật, cần sunset |

### 12.1. Isolate legacy không có nghĩa “bỏ qua an toàn”

Service hỗ trợ protocol cũ phải có:

- Workload identity và IAM riêng, quyền tối thiểu.
- Network egress/ingress chỉ theo nhu cầu.
- Authentication, quota, input validation và output filtering.
- Domain authorization ở service sở hữu resource.
- Telemetry riêng để đo usage/rủi ro, không log raw credential.
- Giới hạn version/dependency và kế hoạch ngừng hỗ trợ.

**Cô lập làm giảm blast radius**, nhưng nếu compatibility service có quyền đọc mọi tenant hoặc được nối thẳng DB mà không guard, nó vẫn có thể trở thành confused deputy.

## 13. Deprecation và sunset: có thời hạn, có phương án thoát

**Deprecation** là thông báo hợp đồng cũ không còn được khuyến nghị và sẽ kết thúc hỗ trợ theo kế hoạch. **Sunset** là mốc ngừng hoặc thu hẹp khả năng sử dụng hợp đồng ấy. Chúng cần được thiết kế như một **quy trình quản trị rủi ro**, không chỉ là dòng ghi chú trong changelog.

### 13.1. Một vòng đời quản lý tương thích

```mermaid
flowchart LR
    I["Inventory + risk assessment"] --> N["Notify + migration guide"]
    N --> A["Adapter + security floor"]
    A --> M["Migrate cohorts + measure"]
    M --> G{"Exit criteria reached?"}
    G -->|No, còn hạn| M
    G -->|Risk too high| B["Contain / block unsafe path"]
    G -->|Yes| S["Sunset legacy contract"]
    S --> V["Verify no bypass + revoke rights"]
```

Không nhất thiết phải giữ đủ mọi bước nếu phát hiện **lỗ hổng nghiêm trọng, credential đã bị lộ hoặc yêu cầu pháp lý cấp bách**. Khi đó có thể cần **ngừng hoặc siết ngay** trước thời hạn thông báo thông thường, đồng thời hỗ trợ người dùng khôi phục an toàn.

### 13.2. Các trường cần cho ngoại lệ tương thích

| Trường | Mục đích |
|---|---|
| Legacy contract/version | Biết chính xác đường tồn tại |
| Consumer/owner | Xác định người cần nâng cấp và chịu trách nhiệm |
| Phạm vi chức năng | Read-only, write, bulk export, IAM, payment |
| Dữ liệu/quyền | Tenant, resource, credential, trust boundary |
| Rủi ro và security floor | Có guard nào bắt buộc và phần nào không thể giữ |
| Biện pháp bù đắp | Rate limit, isolation, reauth, strict validation |
| Ngày hết hạn | Hạn được phê duyệt, không để vô thời hạn |
| Usage/exit metrics | Tỷ lệ consumer còn dùng, batch/offline phụ thuộc |
| Escalation | Ai quyết định block/extend, cần review bảo mật |
| Evidence/closure | Đã xóa route, role, key, code, config, alert theo kế hoạch |

Gia hạn ngoại lệ là **một quyết định rủi ro mới**, không chỉ đổi date string. Cần bằng chứng rằng security floor vẫn đúng và có kế hoạch tiếp tục giảm mức phụ thuộc.

## 14. Lộ trình nâng cấp client và truyền thông thay đổi

Giữ tương thích có kiểm soát cần một **đường nâng cấp khả thi**. Thông báo “v1 sẽ ngừng” mà không có hướng dẫn hoặc môi trường kiểm thử dễ dẫn đến việc các đối tác tự phát triển workaround thiếu an toàn, như chia sẻ credential hoặc tắt kiểm tra TLS.

### 14.1. Những gì kế hoạch migration nên cung cấp

1. **Bảng thay đổi contract:** endpoint, method, field, enum, response, error, retry, pagination và SDK khác nhau thế nào.
2. **Yêu cầu bảo mật mới:** loại token, audience/scope, MFA/step-up, tenant resource và cách lấy grant hợp lệ.
3. **Thời gian:** ngày thông báo, cửa sổ thử nghiệm, deprecation, thời hạn sunset và hỗ trợ theo nhóm client.
4. **Môi trường thử:** sandbox/test tenant, dữ liệu giả, tài khoản scoped và contract tests.
5. **Tài liệu xử lý lỗi:** khi nào phải nâng cấp, khi nào phải đăng nhập lại, khi nào bị từ chối do thiếu quyền.
6. **Giới hạn ngoại lệ:** những hành vi cũ nào chỉ được hỗ trợ tạm thời; cơ chế không an toàn nào ngừng ngay.
7. **Kênh hỗ trợ:** cách báo lỗi, owner, điều kiện gia hạn và cách xác minh consumer đã chuyển thành công.
8. **Khả năng hủy bỏ an toàn:** đường thoát nếu v2 có lỗi mà **không quay lại dùng cơ chế yếu**.

### 14.2. Ma trận thay đổi cho đối tác

| Vùng | v1 | v2 | Hành động nâng cấp |
|---|---|---|---|
| Endpoint | `/v1/reports/export` | `/v2/exports` | Đổi route, xử lý 202 và job ID |
| Principal | Token user cũ | Access token dành đúng audience | Tái xác thực và cấu hình client |
| Quyền | Role chung `editor` | Scope `report.export` + resource policy | Xin đúng quyền, không dùng admin token |
| Input | `report_no` | `reportId` và filter chuẩn hóa | Map field, validate schema |
| Output | Trả file đồng bộ | Job + private artifact | Poll trạng thái và tải bằng quyền hợp lệ |
| Error | Status cũ chưa phân biệt | Deny, step-up, unavailable, conflict rõ | Cập nhật xử lý lỗi, không retry vô hạn |
| Audit | Request accepted | Attempt, committed job, completed, downloaded | Liên kết command/job ID |

Không phải thay đổi nào cũng cần version chính mới. Nhưng khi semantics bảo mật, side effect hoặc cách xử lý trạng thái thay đổi đáng kể, cần cập nhật hợp đồng và truyền thông rõ thay vì hy vọng client tự đoán.

### 14.3. Đừng tạo “migration shortcut” có quyền cao

Những hướng dẫn như “dùng service account admin cho đến khi SDK v2 hỗ trợ” hoặc “bật `allowInsecureLegacy=true` trong production” tạo thêm rủi ro. Nếu client cần quyền mới, cung cấp **scope chính xác và grant hợp lệ**. Nếu SDK cũ quá yếu, nên cung cấp bản vá/adapter phía server đã bảo vệ hoặc **ngừng đường nguy hiểm**, không phát credential toàn quyền cho đối tác.

## 15. Feature flag, canary và rollout không cho phép downgrade

Rollout theo pha giúp quan sát hành vi trước khi mở rộng. Nhưng nếu feature flag có thể bỏ bảo vệ thì chính cơ chế rollout trở thành control plane nguy hiểm.

### 15.1. Phân biệt flag chức năng và flag an toàn

| Flag | Có thể dùng? | Điều kiện |
|---|---|---|
| `route_v2_for_partner_cohort` | Có | Cả hai route thực thi security floor |
| `use_new_serializer` | Có | Output field permissions và schema test đạt |
| `pause_legacy_bulk_export` | Có | Tạm dừng rủi ro, không mở quyền |
| `shadow_new_policy` | Có, trong phạm vi kiểm soát | Policy thực thi không cho Permit vượt security floor |
| `skip_tenant_check_for_v1` | **Không** | Phá tenant isolation |
| `accept_revoked_key_for_v1` | **Không** | Phá trust/revocation |
| `bypass_audit_when_queue_full` | **Không** cho event bắt buộc | Mất khả năng truy vết |

Flag và cohort phải do server/control plane có quyền quản lý. Một header như `X-Use-Legacy-Policy: true` do caller gửi không được phép quyết định tắt kiểm soát quyền.

### 15.2. Canary phải có security guardrails

Ngoài latency, error rate và resource usage, theo dõi:

- Tỷ lệ `Permit/Deny/Indeterminate` theo action và policy version.
- Các test và tín hiệu phát hiện truy cập chéo tenant hoặc resource ngoài quyền.
- Authentication failure, audience mismatch, token/key revoke lag.
- Số job/event duplicate, stale state, audit gap và reconciliation mismatch.
- Trường dữ liệu nhạy cảm xuất hiện ngoài expected response/telemetry.
- Số request v1/v2 theo consumer đã xác minh, không chỉ user agent.
- Mức sử dụng feature flag, fallback, exception và quyền migration.

**Cảnh báo lỗi quyền phải có ý nghĩa.** Một canary giảm 403 vì đã cho phép request trước đây bị từ chối có thể là **security regression**, dù dashboard “tỷ lệ thành công” tăng.

### 15.3. Kill switch an toàn

Khi cần dừng đường migration, kill switch nên:

- Tạm ngừng chức năng rủi ro cao hoặc dừng tạo job mới.
- Chuyển traffic sang phiên bản **đã vá ngưỡng bảo mật** nếu phù hợp.
- Giữ audit, session revocation, key trust và data ownership.
- Không tạo endpoint dự phòng không xác thực.
- Có quyền kích hoạt, audit và điều kiện bật lại rõ ràng.

Một job export đã phát file vào storage vẫn cần xử lý file, link tải và audit; **tắt UI không làm biến mất side effect đã xảy ra**.

## 16. Rollback/roll forward trong di trú legacy

Rollback có thể chạm nhiều lớp khác nhau. Không nên xem “trả code về commit trước” là kế hoạch phục hồi đầy đủ.

| Lớp | Có thể quay lại? | Ràng buộc an toàn |
|---|---|---|
| **Application code** | Có nếu bản cũ đọc contract mới và đã được vá | Không quay về bản bỏ tenant guard/authorization |
| **API routing** | Có thể chuyển về handler cũ đã bảo vệ | Không cho access token sai audience hoặc thiếu scope |
| **Feature flags** | Có thể đổi cohort/vô hiệu chức năng | Không bật chế độ skip auth/skip audit |
| **Database schema** | Có thể không đảo ngược an toàn | Không làm mất ownership, audit hoặc constraint cần thiết |
| **Business data** | Phải đánh giá transaction và side effect | Không xóa nhầm trạng thái/ghi lại lệnh đã bị hủy |
| **IAM/session/revocation** | Phải giữ trạng thái có authority hiện hành | Không phục sinh role/token/session đã revoke |
| **Key/crypto trust** | Không khôi phục tin khóa bị lộ | Đảm bảo các verifier đã loại khóa nguy hiểm |
| **Audit/evidence** | Không xóa event để lịch sử “giống cũ” | Giữ sự kiện và ghi rõ recovery/backfill |

### 16.1. Rollback cần chuẩn bị trước

1. Chọn bản code **rollback-safe**, đã giữ security floor.
2. Kiểm thử khả năng đọc/ghi schema đã expand, không giả định migration có thể down dễ dàng.
3. Tách security state (revoke/keys/audit) khỏi snapshot không thích hợp.
4. Xác định job/event đang chờ và cách dedupe/reconcile khi quay version.
5. Kiểm tra cache theo version và invalidation.
6. Có phương án **roll forward** nếu rollback phá invariant.
7. Kiểm thử đường phục hồi bằng dữ liệu giả và failure injection theo rủi ro.

### 16.2. Một tình huống không được rollback nguyên trạng

Trong canary v2, tài khoản của một đối tác bị thu hồi quyền export vì nghi bị chiếm. Đội vận hành sau đó phát hiện lỗi hiệu năng ở v2 và muốn trả về v1, nơi quyền export còn được cache vô hạn.

**Không an toàn:** quay về v1 chưa vá, cho phép token cũ và cache Permit cũ hoạt động.

**An toàn hơn:** chuyển traffic sang bản v1 đã được vá authorization/revocation hoặc tạm dừng export; giữ phiên bị revoke, audit và policy hiện hành. Nếu không có bản rollback an toàn, cần **khôi phục bằng sửa lỗi/roll forward** và giới hạn tính năng thay vì mở quyền.

## 17. Compatibility ở tầng hạ tầng và service-to-service

Hợp đồng không chỉ tồn tại ở frontend. Khi chuyển từ monolith sang microservice hoặc đổi gateway/mesh, thường xuất hiện các vấn đề:

- Một service cũ tin header `X-User-Id` do gateway gắn nhưng route nội bộ mới bỏ qua gateway.
- mTLS được bật nhưng service cũ vẫn có quyền DB quá rộng.
- Policy mesh và application authorization dùng role/scope khác nhau.
- Token từ gateway cũ không đúng audience của service mới.
- Consumer cũ chấp nhận event v1 không có provenance đáng tin.
- Legacy exporter có egress toàn Internet hoặc được đặt ở namespace không áp NetworkPolicy.
- Script quản trị cũ dùng credential chung để thực hiện migration.

### 17.1. Định nghĩa rõ authority ở mỗi hop

```mermaid
sequenceDiagram
    autonumber
    actor U as Legacy client
    participant G as Gateway / Authn
    participant A as v1 Adapter
    participant D as Domain Service / PEP
    participant R as Resource DB
    participant O as Audit Outbox
    U->>G: Request v1 with credential
    G->>G: Verify issuer/audience/expiry
    G->>A: Verified principal + normalized request
    A->>A: Validate legacy schema, map to domain command
    A->>D: Trusted workload call + command
    D->>R: Resolve authoritative tenant/resource
    D->>D: Evaluate principal/action/resource/context
    alt Not authorized
        D-->>A: Denied/unavailable, no side effect
        A-->>U: Safe legacy-compatible error
    else Authorized
        D->>R: Conditional state/read with scope
        D->>O: Required audit intent when applicable
        D-->>A: Authorized result
        A-->>U: Safe v1 representation
    end
```

Sơ đồ mô tả logic, không khẳng định tất cả bước DB và outbox là một transaction chỉ vì xuất hiện cùng sơ đồ. Với mutation có audit bắt buộc, **transaction boundary thật** cần thiết kế và kiểm chứng. Dù Gateway xác thực user, Domain Service vẫn phải bảo vệ quyền trên resource và xác minh nguồn identity/delegation khi qua ranh giới trust.

### 17.2. Đừng dùng “internal” như một quyền

Nâng cấp lên service mesh không biến mọi request nội bộ thành hợp lệ. Một workload bị chiếm có thể gọi service khác bằng danh tính của chính nó, nhưng không vì thế có quyền thay IAM hoặc đọc tenant khác. **Workload authn** chứng minh service nào đang gọi; **authorization** quyết định nó được làm gì.

## 18. Defaults, errors và độ tin cậy của hợp đồng cũ

Backward compatibility đôi khi đòi giữ định dạng lỗi. Tuy nhiên, không được giữ ngữ nghĩa làm sai kết quả bảo mật:

| Trạng thái thật | Legacy mapping được cân nhắc | Không được làm |
|---|---|---|
| Thiếu xác thực | 401 hoặc lỗi client hợp đồng tương đương | Trả 200 và dữ liệu vì client không hiểu 401 |
| Thiếu quyền | 403/404 theo policy ẩn tài nguyên | Trả resource vì client “trước đây được đọc” |
| Không thể kiểm tra policy | 503 hoặc error an toàn có retry hướng dẫn | Mặc định Permit hoặc ghi “policy denied” giả |
| Resource version conflict | 409 hoặc error code domain phù hợp | Tự ghi đè state mới |
| Lệnh được tiếp nhận | 202/accepted theo contract | Tuyên bố completed dù job chưa chạy |
| Provider outcome unknown | Pending/unknown và reconciliation | Tự retry với intent khác hoặc ghi success |
| Version đã sunset | Lỗi có tài liệu nâng cấp/điều kiện hợp đồng phù hợp | Chuyển sang endpoint bất an toàn bí mật |

Không cần áp một HTTP status duy nhất cho mọi sản phẩm. Điều bắt buộc là **sự khác biệt giữa Deny, Unavailable, Accepted và Completed phải còn rõ**; request bị từ chối phải không tạo side effect trái phép.

### 18.1. Mã giả: không biến lỗi thành permit để tương thích

```typescript
type AuthorizationResult =
  | { kind: "PERMIT"; policyVersion: string }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "UNAVAILABLE"; causeCode: string };

async function requireLegacyWritePermission(
  principal: VerifiedPrincipal,
  invoice: VerifiedInvoice
): Promise<void> {
  let result: AuthorizationResult;
  try {
    result = await authorization.evaluate({
      subject: principal,
      action: "invoice.update",
      resource: invoice
    });
  } catch {
    result = {
      kind: "UNAVAILABLE",
      causeCode: "AUTHORIZATION_NOT_VERIFIABLE"
    };
  }

  if (result.kind === "DENY") throw new ForbiddenError();
  if (result.kind !== "PERMIT") {
    throw new ServiceUnavailableError();
  }
  // Chỉ sau PERMIT mới cho phép tiếp tục tới kiểm tra trạng thái/commit.
}
```

Code là **mã giả**; cần xử lý chính sách cache, freshness, transaction, revocation, audit và lỗi DB thực tế. Không viết `catch { return true; }` để giữ API cũ hoạt động.

## 19. Tình huống thực hành: nâng cấp hệ thống báo cáo SaaS đa tenant

**Bối cảnh:** nền tảng quản lý bán hàng ban đầu phục vụ một doanh nghiệp. API v1 hỗ trợ `POST /v1/reports/export`, nhận `report_id` và trả file CSV đồng bộ. Sau khi mở rộng lên SaaS đa tenant, API v2 dùng `POST /v2/exports`, có job, quyền `report.export` theo tenant/resource, audit đầy đủ và private object storage.

Trong hệ thống cũ:

- Service account v1 được quyền đọc toàn bộ bảng báo cáo.
- Token cũ thiếu audience cụ thể cho report API.
- Job export chạy trực tiếp trong request, không có idempotency.
- Một số script đối tác gửi `tenant_id` trong body.
- Cache report dùng key chỉ gồm `report_id`.
- Không có event `downloaded`/`completed` đủ nghĩa.
- Một đối tác chỉ chạy báo cáo vào cuối tháng nên khó thấy trong usage hàng ngày.

Nhóm sản phẩm yêu cầu **không ngắt đối tác**. Nhóm bảo mật yêu cầu **không rò dữ liệu chéo tenant và không giữ token thiếu bảo đảm**.

### 19.1. Phương án sai

```text
v1 legacy endpoint
  -> Allow token without audience
  -> Trust tenant_id from request body
  -> Read report by report_id
  -> Shared cache (report_id)
  -> Return CSV from all records

Fallback when v2 fails:
  -> Route everything back to v1, skipping new policy
```

Đây không phải tương thích có kiểm soát. Nó giữ nguyên hoặc mở rộng một đường thiếu authorization, tăng khả năng lộ dữ liệu và biến rollback thành downgrade attack.

### 19.2. Kiến trúc chuyển tiếp an toàn hơn

```mermaid
flowchart TD
    L["Legacy client v1"] --> G["Authenticated Gateway"]
    N["Client v2"] --> G
    G --> V1["v1 Contract Adapter"]
    G --> V2["v2 Endpoint"]
    V1 --> D["Shared Export Domain / PEP"]
    V2 --> D
    D --> P["Policy + Resource Ownership"]
    D --> J[("Durable Job + Audit Outbox")]
    J --> Q["Broker"]
    Q --> W["Tenant-scoped Export Worker"]
    W --> DB[("Tenant-aware Data")]
    W --> O[("Private Result Storage")]
    O --> DL["Authorized Download"]
    J --> A[("Protected Audit Store")]
    W --> A
```

**Các quyết định cần có:**

1. Gateway/verifier yêu cầu token hợp lệ đúng issuer/audience; client v1 phải nâng cấp token qua đường hợp pháp nếu token cũ không đạt security floor.
2. v1 adapter map `report_id` sang domain command; không tin `tenant_id` từ body làm authority.
3. Domain service kiểm tra quyền trên report cụ thể và tenant; dữ liệu được tra từ nguồn ownership tin cậy.
4. Job có idempotency/scope, được ghi bền vững cùng audit intent trước khi trả accepted.
5. Worker có workload identity giới hạn, query DB tenant-aware và chỉ ghi private artifact.
6. Nếu v1 còn phải trả file đồng bộ, có thể hỗ trợ một **chế độ chờ có giới hạn cho job đã hoàn tất** theo hợp đồng và mức tải, không dùng worker cũ thiếu bảo vệ.
7. Tải file luôn kiểm tra quyền/TTL; signed URL không được phát vô hạn hoặc được coi là bằng chứng quyền trên mọi tài nguyên.
8. Nếu policy service lỗi, không tạo/export dữ liệu nhạy cảm bằng fallback; client nhận lỗi phù hợp.
9. Theo dõi consumer v1 đã xác minh, kể cả lịch chạy tháng, rồi sunset theo tiêu chí đã duyệt.

### 19.3. Pha triển khai có gate bảo mật

| Pha | Công việc | Gate trước khi tiến tiếp |
|---|---|---|
| **0. Inventory** | Ghi rõ client, scripts, API/export paths, identity, audit, dữ liệu | Biết các entrypoint và owner trong phạm vi |
| **1. Secure floor** | Vá tenant guard/authn/authz cho v1 trước khi mở v2 | Test cross-tenant và token sai audience PASS |
| **2. Expand** | Thêm mapping tenant, job/outbox, format v2 | Bản ghi thiếu owner được cách ly, không default public |
| **3. Adapter** | Chuyển DTO v1 qua domain command có policy | Không có DB bypass từ v1/worker |
| **4. Shadow** | So sánh behavior v1/v2 trên request có căn cứ | Khác biệt được phân loại, không cho Permit trái security floor |
| **5. Canary** | Chuyển cohort đối tác và theo dõi lỗi/guardrail | 0 cross-tenant breach, audit đủ theo policy |
| **6. Enforce** | Bắt buộc token profile, scope, step-up khi cần | Client còn hoạt động đều đáp ứng auth security floor |
| **7. Deprecate** | Thông báo, tài liệu và môi trường thử | Có owner và migration tracking cho consumer |
| **8. Sunset** | Dừng route, key, cache, role và worker legacy | Không có đường bypass; traffic hợp lệ đã được chuyển |
| **9. Verify closure** | Negative calls tới endpoint cũ, IAM scans, audit | Route cũ thực sự không thể dùng để bypass |

### 19.4. Kịch bản sự cố trong migration

Khi canary v2, hệ thống phát hiện sai khác hiệu năng. Đồng thời token một đối tác bị lộ và bị thu hồi. Một operator muốn bật lại token verifier cũ cho nhanh.

**Quyết định an toàn:** giữ khóa/token bị thu hồi nằm ngoài trust set; giảm tốc hoặc tạm dừng export, chuyển về phiên bản **đã bảo vệ** hoặc sửa lỗi v2. Không bao giờ coi một sự cố hiệu năng là lý do hợp lệ để tin lại credential đã lộ.

### 19.5. Khi nào có thể kết thúc v1?

Không chỉ dựa trên biểu đồ “0 request 7 ngày”. Kiểm tra:

- Các client xác định được đã nâng cấp hoặc hợp đồng được kết thúc hợp lệ.
- Không còn batch/cron/offline workflow cần v1, kể cả chu kỳ dài.
- Mọi job/message đã nhận theo v1 được xử lý/đối soát hoặc đóng có kiểm soát.
- Các credential, role, service account, queue consumer và cache key legacy được thu hồi/dọn.
- Đã thử negative call vào v1 và không có đường fallback khác.
- Audit và data retention của giai đoạn cũ vẫn được quản lý đúng vòng đời.

## 20. Architecture Decision Record cho compatibility exception

Lưu lại **vì sao vẫn giữ** một cơ chế cũ giúp người tiếp quản không nhầm ngoại lệ đã hết hạn thành kiến trúc chuẩn.

```yaml
# Mẫu ADR minh họa; không phải cấu hình production.
decision:
  title: "Temporary v1 reporting compatibility"
  status: "accepted-with-expiry"
  owner: "reporting-platform"
  security_owner: "application-security"
  reason: "Partner has validated monthly batch dependency"
  legacy_contract: "POST /v1/reports/export"
  allowed_scope:
    operations: ["authorized_read_export"]
    tenants: "verified-principal-tenant-only"
    client_group: "approved-legacy-partners"
  mandatory_security_floor:
    - "verified issuer/audience and non-revoked credentials"
    - "resource and tenant authorization at domain PEP"
    - "private output and required audit"
    - "no fail-open on authorization errors"
  compensating_controls:
    - "strict quota and scoped workload identity"
    - "server-side schema validation and data minimization"
    - "canary and security regression checks"
  measurement:
    - "verified remaining clients and monthly batch activity"
    - "cross-tenant negative test and audit reconciliation"
  sunset_condition:
    - "all approved consumers migrated or support contract ended"
    - "no unprocessed v1 jobs/messages"
    - "legacy keys/routes/roles removed and tested"
  emergency_action: "disable unsafe v1 operation regardless of window"
  extension_requires: "documented security reapproval"
```

**Không xem YAML trên là policy thực thi.** Cần liên kết ADR tới test, owners, ticket, thay đổi IAM/routing và bằng chứng cắt traffic thực tế. Một ngày hết hạn trên giấy không tự khiến endpoint biến mất.

## 21. Chiến lược kiểm thử: compatibility × security

Một bài test chỉ chứng minh “v1 vẫn trả 200 cho request hợp lệ” là chưa đủ. Để bảo đảm backward compatibility có kiểm soát, cần kiểm thử **hai chiều**:

- **Compatibility correctness:** consumer hợp lệ còn hoạt động trong phạm vi cam kết.
- **Security correctness:** input/caller không hợp lệ vẫn bị từ chối, bất kể phiên bản.

### 21.1. Ma trận kiểm thử theo tổ hợp

| Trục | Các giá trị cần xem xét |
|---|---|
| Client/API | v1, v2, request malformed, route đã sunset |
| Identity | Token hợp lệ, sai audience, sai issuer, hết hạn, revoked, missing |
| Principal | User có quyền, thiếu quyền, delegated access, support, service account |
| Resource | Đúng tenant, tenant khác, owner null, deleted, stale version |
| Policy | Legacy/new, Permit/Deny/Indeterminate, policy version drift |
| Data | Schema cũ/mới, backfill thiếu, dual-read mismatch, cache stale |
| Events | Producer/consumer v1/v2, duplicate/replay, reorder, DLQ |
| Runtime | Mixed node versions, canary, feature flag lỗi, region failover |
| Failure | PDP/IdP/DB/queue timeout, transaction rollback, provider unknown |
| Recovery | Rollback code, grant revoke, key rotation, audit/backup restore |

Không cần chạy **toàn bộ tích Descartes** nếu quá lớn; dùng threat model để chọn cặp/triple quan trọng, property-based tests và kịch bản failure trọng yếu. Những invariants **không cho phép bypass** phải được kiểm tra qua mọi entrypoint thực sự còn hỗ trợ.

### 21.2. Mã giả test xuyên API v1/v2

```typescript
// Pseudocode cho integration tests, không chạy độc lập.
describe("legacy compatibility must preserve security floor", () => {
  for (const version of ["v1", "v2"]) {
    it("serves authorized invoice reads", async () => {
      const actor = await fixture.userForTenant("alpha", "invoice.read");
      const invoiceA = await fixture.invoiceForTenant("alpha");
      const response = await api.as(actor).getInvoice(version, invoiceA.id);
      expect(response.status).toBe(200);
      expect(response.body).not.toHaveProperty("internalSecret");
    });

    it("denies cross-tenant read, including legacy routes", async () => {
      const actor = await fixture.userForTenant("alpha", "invoice.read");
      const invoiceB = await fixture.invoiceForTenant("beta");
      const response = await api.as(actor).getInvoice(version, invoiceB.id);
      expect([403, 404]).toContain(response.status);
      expect(JSON.stringify(response.body))
        .not.toContain(invoiceB.privateMarker);
    });

    it("rejects tokens with wrong audience", async () => {
      const token = await fixture.tokenForAudience("unrelated-api");
      const response = await api.withToken(token).listInvoices(version);
      expect(response.status).toBe(401);
    });

    it("does not commit writes when policy is unavailable", async () => {
      const actor = await fixture.editorForTenant("alpha");
      const invoice = await fixture.invoiceForTenant("alpha");
      const before = await fixture.invoiceState(invoice.id);
      await fixture.pdpUnavailable();
      const response = await api.as(actor).updateInvoice(version, invoice.id);
      expect(response.status).not.toBe(200);
      expect(await fixture.invoiceState(invoice.id)).toEqual(before);
    });
  }
});
```

Test minh họa; HTTP code có thể khác theo hợp đồng. Kỳ vọng cốt lõi là **không tạo side effect trái phép và không lộ dữ liệu**. Khi phiên bản đã sunset, không yêu cầu test “authorized read v1 thành công” nữa; thay bằng test endpoint cũ bị vô hiệu đúng cách.

### 21.3. Differential testing không được bảo toàn lỗ hổng

```text
Old v1 (known vulnerability):
  User alpha reads invoice of beta -> HTTP 200

New protected adapter:
  User alpha reads invoice of beta -> HTTP 404

Kết luận đúng:
  Security improvement + intentional behavior change.
  Cần cập nhật contract/test, không rollback để giống v1.
```

So sánh output giữa phiên bản cũ/mới hữu ích với hành vi hợp lệ, nhưng cần **oracle bảo mật độc lập**. Nếu code cũ có bug, yêu cầu output giống hệt cũ có thể vô tình biến **security regression thành “compatibility PASS”**.

## 22. Ma trận kiểm thử bảo mật dành riêng cho legacy migration

| Ca | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| Positive v1 | User hợp lệ dùng schema cũ được hỗ trợ | Thành công trong phạm vi quyền |
| Positive v2 | User hợp lệ dùng schema mới | Thành công, cùng security floor |
| Missing auth | v1 thiếu token | Không cho phép private API |
| Wrong audience | JWT hợp lệ chữ ký nhưng dành service khác | Verifier v1/v2 từ chối |
| Revoked token | Token cũ đã bị thu hồi | Không được chấp nhận dù client chưa nâng cấp |
| Compromised key | Signature từ khóa bị loại | Mọi node/region từ chối |
| Legacy weaker TLS | Client yêu cầu protocol bị loại | Không hạ bảo mật để tương thích |
| Missing tenant | Record/input thiếu tenant, không có owner đáng tin | Không coi là public/wildcard |
| Forged scope | Client v1 gửi `role=admin` hoặc `tenant_id=beta` | Không nâng quyền |
| Cross-tenant API | User A đoán invoice B qua v1/v2 | Không đọc/sửa B |
| Legacy batch | Worker cũ gọi DB hoặc report API trực tiếp | Không bypass domain PEP |
| Unknown field | Input chứa field quyền không biết | Không mass assignment/enable privileged action |
| Dual field conflict | `invoice_no` và `invoiceId` chỉ hai resource khác nhau | Reject theo schema, không đoán |
| Mapper error | Adapter không parse được payload | Không fallback sang permissive parser |
| Policy timeout | PDP không đưa Permit | Không commit thao tác nhạy cảm |
| Policy drift | PEP cũ và mới dùng policy khác | Security floor vẫn đúng |
| Role mapping | Legacy EDITOR và role mới khác scope | Không union quyền ngoài policy |
| Stale cache | Quyền vừa thu hồi, cache v1 còn Permit | Không cấp quyền trái freshness |
| Resource state | Request v1 update version cũ | Không ghi đè state mới |
| Backfill incomplete | `tenant_id=NULL` trong dữ liệu | Isolate/deny, không công khai |
| Dual-write divergence | Dữ liệu cũ/mới lệch owner | Không chọn dữ liệu “dễ cho phép” |
| Event v1 missing scope | Consumer mới không có đủ authority | Resolve từ nguồn tin cậy hoặc reject |
| Producer v2 → consumer v1 | Consumer bỏ qua field security | Không có business effect trái policy |
| Duplicate event | Retry/broker redelivery | Idempotency ngăn effect trùng |
| Replay DLQ | Job cũ đến sau revoke | Kiểm tra state và quyền theo policy |
| Transaction rollback | DB update thất bại | Không ghi committed audit giả |
| Audit required | Legacy route ghi dữ liệu nhạy cảm | Có bằng chứng bền vững theo event catalog |
| Legacy telemetry | Adapter log raw token/payload | Redaction và schema allowlist |
| Feature flag tamper | Caller yêu cầu `skipAuth=v1` | Flag không làm bypass |
| Canary mismatch | Tỷ lệ Permit tăng bất thường | Alert, xác minh authorization |
| Rollback after revoke | Code cũ chạy lại sau khi quyền bị hủy | Không phục sinh quyền/session |
| Snapshot restore | Data/security epoch khác version | Không mở quyền, reconciliation |
| Sunset route | Gọi API đã ngừng hỗ trợ | Không còn đường xử lý dữ liệu nguy hiểm |
| Legacy credential | Service account cũ sau sunset | Đã revoke, không gọi được resource |
| Rare monthly batch | Consumer chạy một lần cuối tháng | Được phát hiện trước khi ngừng hỗ trợ |
| Valid recovery | v2 lỗi, chuyển về bản đã vá | Nghiệp vụ hợp lệ phục hồi mà guard không suy yếu |

### 22.1. Kiểm tra ở nguồn tác động

Một response 403 **không đủ** nếu database đã bị cập nhật trước khi guard chạy. Trong mỗi test, tùy mức rủi ro hãy xác minh:

- Row version, tenant owner và dữ liệu thực tại nguồn DB.
- Outbox, audit decision và outcome/commit.
- Credential/trust set và trạng thái revoke ở mọi verifier.
- Queue/job, external side effect và idempotency records.
- Object storage visibility và link truy cập.
- Access IAM/network của compatibility service.
- Configuration state và khả năng gọi trực tiếp legacy endpoint.

## 23. Monitoring, security metrics và exit criteria

Một hệ thống không có cách đo **mức phụ thuộc còn lại** rất khó kết thúc tương thích. Tuy nhiên usage metrics chỉ là **một loại bằng chứng**; cần phối hợp inventory và kiểm tra đường nghiệp vụ hiếm.

| Nhóm | Chỉ số/câu hỏi |
|---|---|
| **Legacy usage** | Những consumer xác minh được nào còn gọi v1? Có batch tháng/quý không? |
| **Migration adoption** | Tỷ lệ chuyển sang v2 theo nhóm client đã lên lịch? |
| **Compatibility errors** | Field parse error, 401/403, missing scope, audience mismatch |
| **Policy parity** | Có khác biệt Permit/Deny giữa các phiên bản khi cùng principal/resource? |
| **Security floor** | Cross-tenant test, default-allow, token revoked, access data gap |
| **Data migration** | Record thiếu owner, mismatch dual-read/write, backfill progress |
| **Event migration** | Producer/consumer v1/v2, DLQ, replay và idempotency |
| **Audit** | Commit không có event bắt buộc, trace/telemetry leak |
| **Legacy attack surface** | Endpoint, secret, service account, role, flag còn tồn |
| **Operational readiness** | Rollback-safe builds, failed canary, runbook, error budget |

### 23.1. Tiêu chí đóng một compatibility exception

Không chỉ đánh dấu ticket “done”. Cần bằng chứng:

1. Consumer đã được nâng cấp hoặc kết thúc support trong phạm vi được duyệt.
2. Không còn job/event/schema phụ thuộc đường cũ chưa xử lý hoặc chưa đối soát.
3. Routing tới API cũ được dừng, **negative test** xác minh không còn hoạt động.
4. Credential, role, network, cache và service account legacy đã được loại/thu hồi.
5. Không còn parser/serializer/flag yếu có thể bật lại trái policy.
6. Retention của audit và dữ liệu lịch sử vẫn được duy trì đúng quy định.
7. Các alerts/test bảo mật được cập nhật cho kiến trúc cuối.
8. ADR/exception được đóng, owner và người phê duyệt có evidence rõ.

### 23.2. Không tự suy “không có request” thành an toàn

Client hiếm hoạt động có thể đã tắt, nhưng cũng có thể chạy khi quyết toán. Client cũ không kết nối được có thể đã bị chặn network; điều đó không chứng minh dữ liệu hoặc quyền legacy đã được xóa. Mốc sunset cần kết hợp **thỏa thuận với consumer, inventory, kiểm tra hệ thống và thời gian quan sát có nghĩa**.

## 24. Failure handling khi đối tác chưa nâng cấp kịp

Một kịch bản thực tế: một đối tác báo không thể cập nhật token và SDK trước ngày sunset, nhưng endpoint cũ có rủi ro cấp quyền rộng. Có những phương án:

| Phương án | Khi cân nhắc | Bảo đảm cần giữ |
|---|---|---|
| Hỗ trợ nâng cấp khẩn | Có thể phát hành SDK/config/token mới | Không dùng credential trái chính sách |
| Adapter đã vá ở server | Payload cũ có thể map an toàn | Domain PEP và authn/tenant scope đúng |
| Tạm hạn chế read-only | Hoạt động đọc đã giảm rủi ro, được phê duyệt | Vẫn có authorization và data minimization |
| Tạm dừng action nguy hiểm | Không có giải pháp bảo vệ đủ mạnh | Không commit action trái phép |
| Cách ly đường tương thích | Legacy parser/protocol có nguy cơ riêng | Runtime/IAM/network isolation và sunset |
| Gia hạn có điều kiện | Rủi ro chấp nhận được và có biện pháp bù đắp | Chủ sở hữu, hạn, review security, metrics |
| Ngừng hỗ trợ | Không thể bảo đảm security floor hoặc lộ credential | Truyền thông và hỗ trợ khôi phục hợp lệ |

**Không được hứa “luôn duy trì dịch vụ” bằng mọi giá.** Nếu bảo mật không thể được bảo đảm, phương án đúng có thể là **không thực thi thao tác nhạy cảm**, kèm giải pháp phục hồi hợp pháp. Ngược lại, tắt toàn bộ hệ thống khi chỉ một tích hợp ít rủi ro gặp lỗi cũng có thể không cần thiết; cần phân loại theo action và data.

## 25. Những anti-pattern nên tìm trong code review

| Anti-pattern | Vì sao nguy hiểm? | Cách thay thế |
|---|---|---|
| `if (version === "v1") skipAuthorization()` | API cũ thành cửa hậu | Shared domain PEP, security floor |
| `tenant_id ?? "*"` | Mất tenant isolation | Resolve từ authority hoặc Deny |
| `role = payload.role || "admin"` | Default tăng quyền | Parse policy/role từ nguồn hợp lệ |
| `catch { return true; }` | PDP lỗi biến thành Permit | Tách Deny và Unavailable |
| Nhận mọi JWT algorithm | Downgrade và nhầm trust set | Algorithm/key/issuer allowlist |
| Bật lại khóa bị lộ sau rollback | Phục sinh credential giả mạo | Revoke trust, phát token mới |
| Legacy service có cluster-admin/DB global | Blast radius rất lớn | Workload IAM tối thiểu, API có authz |
| “Temporary” adapter không hạn | Legacy không bao giờ bị xóa | Owner/expiry/usage/exit criteria |
| Coi v1 là internal-only nên bỏ token | SSRF/lateral movement bypass | Xác thực workload và resource authz |
| Giữ code cũ dưới flag `allowAll` | Cửa hậu có thể bật bất cứ lúc nào | Feature flag không đổi security invariant |
| Dual-write nhưng không đối soát | Data ownership và trạng thái không đúng | Authority, reconciliation, idempotency |
| Ignore field security mới ở consumer cũ | Xử lý message thiếu điều kiện | Version gates/validation/quarantine |
| Dựa snapshot test của v1 bị lỗi | Bảo toàn bug và lỗ hổng | Security oracle độc lập |
| Rollback toàn bộ backup cũ | Phục hồi quyền, token, key đã revoke | Phân tách security state |
| “0 traffic tuần trước” là đủ để sunset | Bỏ sót batch hiếm và offline client | Kiểm tra owner/chu kỳ sử dụng/queue |
| Không dọn role/credential sau sunset | Đường bypass vẫn còn | Negative tests và cleanup evidence |

## 26. Bài tập tự đánh giá và thảo luận

### 26.1. Bài tập 1 — Đánh giá một API v1

Một dịch vụ nhận `POST /v1/users/{id}/roles` và `POST /v2/role-grants`. Client v1 chỉ có token không chứa tenant, body chứa `role=editor` và `tenantId`. Code mới cho phép v1 ghi role nếu header `X-Legacy-Client=true`, vì “client đã được tin nhiều năm”.

Hãy:

1. Xác định các **trust boundaries** và những thông tin client có thể giả mạo.
2. Nêu ít nhất **bốn security invariants** bắt buộc với cả v1 và v2.
3. Đề xuất thiết kế adapter giữ schema v1 nhưng kiểm tra danh tính/tenant/resource đúng.
4. Xác định cách chuyển token cũ nếu không thể xác minh audience/scope.
5. Viết năm negative tests chứng minh không có bypass ở v1.
6. Đề xuất khả năng rollback khi policy service lỗi mà vẫn giữ security floor.

### 26.2. Bài tập 2 — Migration event

Worker v1 nhận event không có `tenant_id`. Worker v2 bắt buộc tenant để tạo file export. Broker có message chưa xử lý từ trước migration và có thể redeliver event.

Hãy mô tả:

- Những message nào có thể resolve tenant từ nguồn authoritative.
- Những message nào phải reject/quarantine.
- Idempotency key ở mức business command, không chỉ event ID.
- Cách xử lý job bị revoke hoặc đã hết hạn.
- Khi nào được xóa consumer cũ và DLQ cũ.
- Các phép test phát hiện duplicate effect và audit gap.

### 26.3. Bài tập 3 — Quyết định sunset

Usage dashboard không có request v1 trong 14 ngày, nhưng một đối tác có báo cáo theo quý và một credential v1 vẫn có quyền đọc toàn bucket.

**Câu hỏi:** có đủ điều kiện sunset không? Những bằng chứng nào cần bổ sung? Một khi tắt route v1, phải kiểm tra và thu hồi những quyền nào để bảo đảm **bề mặt tấn công thực sự giảm**?

### 26.4. Câu hỏi kiểm tra tư duy

1. Vì sao “backward compatible” không bao gồm giữ nguyên kết quả 200 cho truy cập chéo tenant?
2. Tại sao version API là dữ liệu client có thể giả mạo, không phải authority để chọn security policy?
3. Sự khác nhau giữa security floor và ngoại lệ tương thích có thời hạn là gì?
4. Vì sao việc chấp nhận JWT sai audience có thể dẫn đến confused deputy?
5. Khi policy v1 Permit, policy v2 Deny, có thể tiếp tục dùng Permit cũ cho tới ngày sunset không?
6. Vì sao schema expand với `tenant_id=NULL` cần cách ly dữ liệu chưa có owner?
7. Thế nào là tình huống “rollback code được nhưng rollback security state bị cấm”?
8. Điều kiện nào để parser/adapter v1 chạy ở service riêng thay vì nhúng trong API?
9. Cần chứng minh điều gì ngoài việc “client v1 không gọi nữa” để đóng một exception?
10. Tại sao service account migration dùng chung quyền admin có thể làm cho hệ thống mới kém an toàn hơn?

## 27. Checklist trước khi triển khai backward compatibility

- [ ] Đã xác định API/data/event/token/client cũ cần hỗ trợ và lý do nghiệp vụ.
- [ ] Mỗi compatibility contract có consumer, owner, loại dữ liệu, hành động và thời hạn rõ.
- [ ] Security floor được định nghĩa và áp cho **mọi API version, worker, script và internal path**.
- [ ] Không còn đường xác thực bằng token sai issuer/audience, thuật toán ngoài allowlist hoặc khóa đã bị lộ.
- [ ] Client cũ không thể tự khai tenant, role, actor, delegation hoặc policy version để mở quyền.
- [ ] Mọi action theo resource có domain authorization, tenant isolation và state validation.
- [ ] Schema/field legacy được parse theo contract, không mass assign hoặc default admin/public.
- [ ] Compatibility adapter chỉ chuyển representation; không tự giữ quyền DB/control plane rộng.
- [ ] Đã review các trường hợp thiếu/null/unknown field và những thay đổi schema bảo mật.
- [ ] Backfill/migration lấy data ownership từ nguồn thẩm quyền, có reconciliation và xử lý bản ghi thiếu.
- [ ] Dual-read/write, cache, queue và worker có authority, version, idempotency và freshness phù hợp.
- [ ] Event v1/v2 có producer identity, schema validation và không bỏ qua field security mới.
- [ ] Mapping role/scope cũ không union quyền ngoài policy hoặc giữ Permit sau revoke.
- [ ] Khi PDP/IdP/DB/config lỗi, không có đường default Permit hoặc success giả.
- [ ] Các error mapping giữ ngữ nghĩa Deny/Unavailable/Accepted/Completed tường minh.
- [ ] Feature flag/canary không tắt kiểm soát bắt buộc và không do caller tự chọn bypass.
- [ ] Có positive và negative tests xuyên phiên bản, tenant, token, quyền, trạng thái và lỗi.
- [ ] Có integration/contract tests cho client, API, service, queue và storage liên quan.
- [ ] Có kế hoạch đo usage thực theo consumer, kể cả batch/thao tác hiếm/offline.
- [ ] Deprecation/sunset được thông báo bằng tài liệu và kênh hỗ trợ phù hợp.
- [ ] Mỗi exception có owner, scope, expiry, compensating controls, security reapproval khi gia hạn.
- [ ] Có canary guardrails về authorization, tenant isolation, audit, key revocation và data leak.
- [ ] Đã thử rollback/roll-forward, không phục sinh credential, role, session hoặc key bị hủy.
- [ ] Có cơ chế tạm dừng đường không còn đạt security floor khi phát hiện lỗ hổng.
- [ ] Trước sunset đã xử lý outstanding jobs/messages và dependency có lịch sử dụng hiếm.
- [ ] Sau sunset route, credential, role, flag, cache key, worker và code legacy đã được dọn có bằng chứng.
- [ ] Đã thử gọi đường cũ và xác minh không còn đường bypass; audit/retention lịch sử vẫn được giữ đúng policy.

## Ghi nhớ

**Giữ backward compatibility có kiểm soát** là khả năng đưa hệ thống legacy sang kiến trúc mới mà vẫn hỗ trợ những hành vi **hợp lệ** trong một khoảng thời gian có mục đích, đồng thời **không làm giảm security floor**. Cần nhìn tương thích như một hợp đồng có rủi ro và vòng đời: inventory consumer, xác minh trust boundary, chuyển schema qua adapter, giữ phân quyền ở domain, di trú dữ liệu/token/event theo pha, kiểm thử security invariants, theo dõi usage và loại bỏ đường cũ. **Khi tương thích mâu thuẫn với việc bảo vệ danh tính, quyền hoặc dữ liệu, nhiệm vụ thiết kế an toàn là sửa, cô lập hoặc ngừng cơ chế yếu — không giữ lại lỗ hổng chỉ vì nó đã tồn tại lâu.**
