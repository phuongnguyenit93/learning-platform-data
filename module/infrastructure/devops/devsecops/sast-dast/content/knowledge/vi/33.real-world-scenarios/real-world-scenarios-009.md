# Bản sửa làm hết cảnh báo nhưng vẫn còn nguyên nhân gốc

Một pull request sửa một lỗ hổng phân quyền trong ứng dụng đặt hàng. Trước khi sửa, OWASP ZAP ghi nhận một phản hồi bất thường trên `GET /api/orders/{id}`: tài khoản khách hàng A có thể xem một đơn hàng giả của khách hàng B. Developer bổ sung một điều kiện kiểm owner ngay trong controller; cảnh báo của đợt quét kế tiếp biến mất, PR chuyển sang màu xanh. Hai tuần sau, nhóm vận hành phát hiện **`GET /api/orders/{id}/export` và một GraphQL resolver vẫn trả dữ liệu đơn của B cho A**. Hệ thống đã sửa *đường đi mà scanner nhìn thấy*, nhưng chưa sửa nguyên nhân gốc: **quyền truy cập object không được thực thi nhất quán ở lớp nghiệp vụ dùng chung**.

Đây là tình huống trung tâm của bài **“Bản sửa làm hết cảnh báo nhưng vẫn còn nguyên nhân gốc”**, thuộc chương **Tình huống thực tế** của module `DEVSECOPS_SAST_DAST`. Module yêu cầu phân biệt **SAST** (xem mã nguồn và data flow) với **DAST** (quan sát ứng dụng đang chạy), kiểm chứng phát hiện và cảnh báo sai từ **Semgrep, CodeQL, OWASP ZAP**, đồng thời đưa bằng chứng đủ tin cậy vào **CI/CD**.

Bài phân biệt **cảnh báo đã biến mất** với **lỗ hổng đã được khắc phục**; đi từ dấu hiệu runtime đến nguyên nhân ở code, thiết kế bản vá đúng lớp, tạo test oracle, kiểm chứng từng entrypoint và xây release gate. Các ví dụ đều sử dụng ứng dụng, tài khoản và đơn hàng **giả định**; không có cuộc quét thật hoặc kết quả scanner thật trong bài.

> **Ranh giới thực hành:** Chỉ kiểm ứng dụng thuộc phạm vi được cấp phép; ưu tiên lab offline và isolated staging có dữ liệu giả, tài khoản test, giới hạn lưu lượng và rollback. Không dò tìm ID đơn hàng của người thật, không thử vượt quyền trên hệ thống ngoài phạm vi, không gửi payload nguy hiểm vào production. Mã/CLI/YAML được ghi là ví dụ hoặc pseudocode trừ khi có chỉ dẫn cụ thể; trong STEP 4 không chạy code/scanner/test hay thực hiện QA chuyên môn STEP 6.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích tại sao **số cảnh báo giảm không đồng nghĩa rủi ro giảm**.
2. Phân biệt **triệu chứng**, **sink/entrypoint**, **nguyên nhân gốc**, **biện pháp khắc phục** và **bằng chứng đã sửa**.
3. Phát hiện việc alert biến mất do **scanner mất quyền, sai scope, tắt rule, đổi path, parser lỗi, false positive review hoặc thay đổi build** thay vì code được sửa.
4. Thiết kế positive/negative controls để kiểm **object-level authorization** trên nhiều REST/GraphQL/export paths.
5. Dùng SAST (Semgrep/CodeQL) và DAST (ZAP/API regression) bổ sung cho nhau, không dùng một báo cáo sạch để phủ quyết bằng chứng của kỹ thuật kia.
6. Chuyển bản vá từ **kiểm điều kiện cục bộ** sang **authorization invariant có thể tái sử dụng** ở service/query layer.
7. Tạo bảng traceability: finding → root cause → entrypoints → fix commit → tests → retest → reviewer decision.
8. Phân biệt **false positive**, **không tái hiện do thiếu coverage**, **accepted risk**, **fixed but unverified** và **remediated/verified**.
9. Thiết kế CI gate kiểm **provenance, scope, auth, report, regression và findings**, không chỉ đếm số High.
10. Tự luyện bằng mô hình dữ liệu và phép kiểm offline mà không khai thác hệ thống thật.

## 1. Tình huống thực tế: “cảnh báo biến mất, lỗ hổng chưa hết”

Giả định một sản phẩm bán lẻ có các dịch vụ:
- Web SPA cho buyer xem đơn hàng.
- Spring Boot REST API quản lý orders.
- Service `OrderService` và `OrderRepository`.
- Export service tạo báo cáo PDF/CSV từ order.
- Một GraphQL gateway cho mobile.
- PostgreSQL chứa các đơn theo `tenant_id`, `owner_id`.
- Reverse proxy kiểm authentication cơ bản; app chịu trách nhiệm object authorization.
- CI chạy Semgrep, CodeQL và ZAP trên staging.

Dữ liệu **hoàn toàn giả**:

| Principal | Tenant | Role | Own order | Other order |
| --- | --- | --- | --- | --- |
| `buyer-a` | `tenant-a` | buyer | `A1` | `B2` thuộc buyer B |
| `buyer-b` | `tenant-b` | buyer | `B2` | `A1` thuộc buyer A |
| `support-s` | `tenant-a` | support | Theo policy có điều kiện | Không mặc định xem mọi đơn |
| `admin-z` | `tenant-a` | admin | Chính sách riêng | Không dùng để thay buyer test |

### 1.1. Các đường truy cập cùng một dữ liệu

| Entry point | Dữ liệu/operation | Có dùng logic đọc order? |
| --- | --- | --- |
| `GET /api/orders/{id}` | Xem order | Có |
| `GET /api/orders/{id}/export` | Xuất order | Có |
| `GET /api/orders/search` | Tìm trong order | Có |
| `POST /graphql` — `order(id:)` | Mobile đọc order | Có |
| `GET /api/orders/{id}/history` | Lịch sử order | Có |
| Async export worker | Xử lý yêu cầu xuất | Có, nhưng principal phải được ràng buộc |

Tất cả đều có thể chạm tới cùng resource. Chặn một controller **không đủ** nếu service/repository vẫn trả order dựa vào `id` mà không ràng buộc người yêu cầu.

### 1.2. Dấu hiệu ban đầu

Một phép kiểm DAST được **cấp phép** dùng hai tài khoản giả và hai đơn mẫu:
- A→A1: expected **allow**.
- B→B2: expected **allow**.
- A→B2: expected **deny**, không lộ dữ liệu B2.
- B→A1: expected **deny**.

Trước bản vá, A→B2 trên REST GET trả dữ liệu giả B2. Đây là **bằng chứng cross-object access** nếu xác nhận đúng identity, ownership và handler; không nên kết luận chỉ từ status 200 mà chưa đọc response/schema.

Một scanner không tự động biết business ownership. Vì vậy **API regression với test oracle** là căn cứ chủ đạo; ZAP có thể cung cấp HTTP evidence nhưng không thay logic nghiệp vụ.

## 2. Timeline sáu bước dẫn đến false confidence

| Thời điểm | Sự kiện | Bằng chứng | Hiểu lầm thường gặp |
| --- | --- | --- | --- |
| T0 | DAST nghi BOLA trên REST GET | Request/response và account A/B | “Một route bị lỗi” |
| T1 | Developer thêm owner check trong GET controller | Source diff | “Nguyên nhân đã sửa” |
| T2 | ZAP scan lại route GET, không báo alert | New report | “Lỗ hổng hết” |
| T3 | CodeQL/Semgrep không còn cùng finding ID | Report delta | “Mọi path đã an toàn” |
| T4 | Export/GraphQL chưa nằm trong retest scope | Coverage gap | Không được ghi |
| T5 | Manual API review phát hiện A→B2 qua export | Controlled staging oracle | Root cause vẫn còn |

**Chỗ sai chính:** Từ T2/T3 đội đã kết luận “FIXED” mà chưa kiểm T4. Alert biến mất chỉ chứng minh **một phép quan sát không còn tạo alert dưới những điều kiện đã chạy**, không chứng minh hệ thống đã đóng mọi cách đến cùng resource.

### 2.1. Câu hỏi người review phải đặt ở T1

- Root cause là thiếu check ở **một route** hay thiếu invariant ở **service và data access**?
- Có endpoint/call site nào khác tái sử dụng `findById`?
- Scope scan mới có bao phủ chúng không?
- Policy cho buyer và support khác nhau thế nào?
- Response deny có đến từ authorization đúng, hay route bị 404/CSRF/login?
- Code/DB cache/async worker có thể bỏ qua check không?
- Fix có thêm regression tests ở cả đường bị report và đường chưa được report?
- Run mới có đúng commit/image/policy và phiên hợp lệ không?

## 3. Từ “alert” đến “root cause”: mô hình nhân quả

Một cảnh báo có ít nhất bốn tầng:
1. **Observation:** tool thấy dữ liệu/response/đường luồng có vẻ nguy hiểm.
2. **Entry point:** vị trí request hoặc source/sink cụ thể đã làm lộ triệu chứng.
3. **Control failure:** lớp bảo vệ kỳ vọng không được kiểm hoặc không được áp dụng.
4. **Root cause:** lý do thiết kế/triển khai cho phép failure lặp lại ở nhiều đường.

Ví dụ:
- Observation: A đọc được B2 qua GET.
- Entry point: controller method `getOrder`.
- Control failure: không ràng buộc owner/tenant.
- Root cause: service `loadById` trả object chỉ theo ID, callers tự chịu trách nhiệm kiểm quyền và không có kiểm chứng nhất quán.

Sửa observation (`GET` trả 403) chưa chắc sửa root cause (`loadById` vẫn trả dữ liệu cross-tenant cho bất kỳ call site nào).

### 3.1. Sơ đồ nhân quả

```mermaid
flowchart TD
    A["Buyer A sở hữu order A1"] --> B["REST GET /orders/B2"]
    B --> C["OrderController: check owner cục bộ"]
    C --> D["403 / 404, alert biến mất"]
    E["OrderService.loadById(id) thiếu actor/tenant"] --> F["Export controller"]
    E --> G["GraphQL resolver"]
    E --> H["History/async worker"]
    F --> I["B2 có thể vẫn lộ"]
    G --> I
    H --> I
    D --> J["Kết luận sai: root cause fixed"]
    I --> K["Cần sửa invariant ở service/data boundary"]
```

## 4. Hai loại “không còn alert” phải phân biệt

**A. Đường đã kiểm thực sự không còn vulnerability:** cùng principal, dữ liệu, input, version, scanner rule, operation; expected negative oracle được thỏa; nguồn code cũng không còn path nguy hiểm. Đây là bằng chứng khắc phục **trong phạm vi được kiểm**.

**B. Không còn thấy cảnh báo nhưng không có chứng cứ root cause đã hết:** scanner chưa reached path, token hết hạn, rule disabled, report parser lỗi, route đổi tên, phiên sai role, chỉ frontend chặn thao tác, suppressions hoặc regression test bỏ route.

| Tình huống | Số alert | Bằng chứng remediation? |
| --- | --- | --- |
| Root cause sửa, tất cả call sites retest | Có thể 0 | **Có**, theo scope/evidence |
| Endpoint bị 404 do feature flag tắt | Có thể 0 | **Không đủ**, feature bật lại có thể lỗi |
| ZAP không đăng nhập được | Có thể 0 | **Không**, auth coverage gap |
| Semgrep rule bị bỏ khỏi config | Có thể 0 | **Không**, rule coverage gap |
| CodeQL database thiếu module | Có thể 0 | **Không**, extraction gap |
| FP được reviewer xác minh và đóng | Alert có thể ẩn | **Kết luận FP có căn cứ**, không phải remediation |
| Report bị truncation hoặc parser lỗi | Có thể 0 | **Không**, invalid report |
| Đúng root cause fixed nhưng vẫn còn raw historical alert | Có thể >0 | Retest/reconciliation, không kết luận fix fail từ alert cũ |

**Số alert không phải metric trực tiếp của risk reduction.** Nếu lỗ hổng thực sự vẫn tồn tại nhưng scanner không báo do thiếu auth, scope, rules hoặc source modeling, đó là một **false negative (âm tính giả) trong phạm vi phép kiểm/đánh giá liên quan**; không được nhầm nó với trường hợp vulnerability đã được sửa. Một kết quả không đủ coverage có thể còn phải ghi **INCONCLUSIVE** thay vì tự khẳng định false negative, bởi chưa có ground truth để so sánh.

## 5. Bản vá cục bộ ban đầu: tại sao chưa đủ?

Bản mã Java/Spring Boot sau chỉ để minh họa nguyên nhân. Tên lớp/phương thức và chính sách đều là **giả định**, không là project thực.

### 5.1. Service thiếu ràng buộc danh tính

```java
// PSEUDOCODE: thiếu authorization invariant; không dùng nguyên mẫu.
@Service
class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    Order loadById(UUID orderId) {
        // Chỉ tra cứu theo ID, không có actor/tenant/owner.
        return repository.findById(orderId)
            .orElseThrow(OrderNotFoundException::new);
    }
}
```

Các controllers gọi `loadById` và tự quyết định có kiểm owner không. Đây là thiết kế dễ tạo **Broken Object Level Authorization (BOLA)** / **IDOR** khi có nhiều consumers.

### 5.2. Quick fix ở đúng một controller

```java
// PSEUDOCODE: làm GET an toàn hơn nhưng chưa sửa service chung.
@GetMapping("/api/orders/{id}")
OrderDto getOrder(
    @PathVariable UUID id,
    Authentication authentication
) {
    Order order = orderService.loadById(id);

    if (!order.ownerId().equals(authentication.getName())) {
        throw new AccessDeniedException("not allowed");
    }

    return orderMapper.toDto(order);
}
```

Đây là **một bước kiểm quyền có giá trị trong đường GET**, nhưng không có gì bảo đảm `export`/`graphql`/`history` cũng làm như vậy. Ngoài ra mẫu so sánh ID trên chỉ là pseudocode; production cần principal model được xác thực, typed IDs, tenant scope và policy roles đáng tin.

### 5.3. Đường export vẫn còn nguy cơ

```java
// PSEUDOCODE: một call site bỏ qua check của GET controller.
@GetMapping("/api/orders/{id}/export")
ResponseEntity<byte[]> exportOrder(@PathVariable UUID id) {
    Order order = orderService.loadById(id);

    byte[] report = exportService.toSyntheticPdf(order);
    return ResponseEntity.ok(report);
}
```

Nếu `orderService.loadById(B2)` trả B2 bất kể principal, export có thể lộ thông tin dù GET đã từ chối. Không cần dùng payload tấn công; trong staging với `A1`/`B2` giả, chỉ cần test A→B2 theo policy.

## 6. Một bản vá còn tệ hơn: ẩn route hoặc đổi response

Các lựa chọn thường làm tool ít alert nhưng không sửa quyền:
- Đổi tên `/api/orders/{id}` sang `/api/v2/orders/{id}` mà DAST chưa discover.
- Trả `404` cho tất cả requests kể cả own order (deny-all).
- Ẩn nút “Export” trên frontend, nhưng server vẫn phục vụ URL.
- Thêm header `X-Client-Internal: true` từ client như điều kiện tin cậy.
- Thay mã HTTP 200 thành 302 nhưng vẫn chứa dữ liệu nhạy cảm trong redirect/log.
- Chỉ lọc response fields ở controller, service/worker vẫn có quyền xem full object.
- Bỏ order IDs khỏi HTML nhưng mobile API vẫn có `id`.
- Tắt feature flag staging, còn production bật.
- Thêm suppressions trên scanner finding mà không có evidence.
- Chặn User-Agent của scanner thay vì sửa authorization.
- Trả cached response giống nhau làm scanner không thấy sự khác biệt.

**Mọi thay đổi có thể hợp lệ vì mục đích riêng**, nhưng không được gọi là remediation root cause nếu invariant bảo mật ở data/service boundary chưa được bảo đảm.

## 7. Xác định nguyên nhân gốc qua data flow và trust boundary

Root cause phải diễn đạt thành một mệnh đề kiểm được:

> “Mọi operation đọc/xuất/cập nhật order phải ràng buộc order với tenant và actor được xác thực hoặc policy ủy quyền tương đương, trước khi phát dữ liệu hay thực hiện side effect; mọi đường truy cập không được tin các trường owner/tenant do client tự gửi.”

Một mệnh đề **có thể falsify** tốt hơn câu “GET order không trả B2”.

### 7.1. Những nơi kiểm trust boundary

| Biên | Dữ liệu nguồn | Ai được tin? | Điều dễ sai |
| --- | --- | --- | --- |
| HTTP URL/path | `orderId` do client chọn | Không | Dùng ID làm quyền truy cập |
| JWT/session | Claims/principal | Chỉ nếu server đã validate và map policy | Tin token tự decode |
| Request header | `X-Tenant-ID` | Không mặc định | Cho client chọn tenant |
| Controller | Request/method | Không đủ | Check một route |
| Service | Actor + resource + action | Có thể thực thi invariant | Không có actor context |
| Repository | Database query | Phải giới hạn theo owner/tenant | `findById` quá rộng |
| Cache | Key và identity | Cần keyed theo authorization context | Dữ liệu B trả cho A |
| Export/queue worker | Async job payload | Phải có actor scope/authorization | Worker trở thành confused deputy |

Một test đóng GET nhưng bỏ qua async worker không chứng minh mọi đường đã đúng trust boundary.

## 8. Bản sửa đúng lớp: kiến trúc đề xuất

Mục tiêu không phải “phải dùng đúng một annotation/framework”, mà là bảo đảm **invariant được áp dụng xuyên suốt**.

Một cách cho **buyer-only read path**:
1. Lấy actor/tenant từ trusted `SecurityContext` do server thiết lập.
2. Dùng query có điều kiện `order_id AND tenant_id AND owner_id`.
3. Định nghĩa chính sách riêng, rõ ràng cho role support/admin.
4. Cả REST GET, export, GraphQL resolver và background jobs gọi **service có kiểm quyền**.
5. Không để client truyền tự do `ownerId` làm nguồn authority.
6. Giữ tests cho mỗi entrypoint/role/object và check side effects.

### 8.1. Hình minh họa sau refactor

```mermaid
flowchart LR
    A["REST GET"] --> P["AuthorizedOrderService"]
    B["REST export"] --> P
    C["GraphQL resolver"] --> P
    D["Async export handler"] --> P
    I["Trusted principal/tenant context"] --> P
    P --> K{"Policy: actor, tenant, operation"}
    K -- "Allowed" --> R["Scoped repository query"]
    K -- "Denied" --> X["Deny without data disclosure"]
    R --> O["Synthetic order A1"]
```

Lớp kiểm quyền dùng chung giảm cơ hội call site mới vô tình bỏ qua guard; **không có nghĩa chỉ cần có một service là tự động an toàn**. Cần bảo đảm mọi caller đi qua service, cache/worker không bypass, policy role chính xác và được kiểm thử.

## 9. Mẫu code refactor cho buyer-read operation

Mã sau là **illustrative Java/Spring style**; tên method/properties phải điều chỉnh theo actual security model. Không copy trực tiếp vào production mà chưa review.

### 9.1. Principal từ phía server

```java
// PSEUDOCODE. Security adapter chỉ dùng principal sau server validation.
record Actor(UUID userId, UUID tenantId, Set<String> roles) {}

interface ActorContext {
    Actor requireAuthenticatedActor();
}
```

Không lấy `userId`, `tenantId` từ URL query/header do client tự khai để thay `ActorContext`.

### 9.2. Repository truy vấn theo owner và tenant

```java
// PSEUDOCODE. Spring Data repository signature dạng minh họa.
interface OrderRepository {
    Optional<Order> findByIdAndTenantIdAndOwnerId(
        UUID id,
        UUID tenantId,
        UUID ownerId
    );
}
```

Bằng cách ràng buộc ngay ở query, việc lookup B2 bằng buyer A **không trả object** trong buyer-only flow, trước khi serialize hay export.

### 9.3. Service thống nhất quyền đọc

```java
// PSEUDOCODE. Chỉ xử lý policy buyer-read trong ví dụ.
@Service
class AuthorizedOrderService {
    private final OrderRepository repository;
    private final ActorContext actors;

    AuthorizedOrderService(
        OrderRepository repository,
        ActorContext actors
    ) {
        this.repository = repository;
        this.actors = actors;
    }

    @Transactional(readOnly = true)
    Order loadOwnedOrder(UUID orderId) {
        Actor actor = actors.requireAuthenticatedActor();

        if (!actor.roles().contains("BUYER")) {
            throw new AccessDeniedException("not allowed");
        }

        return repository.findByIdAndTenantIdAndOwnerId(
            orderId,
            actor.tenantId(),
            actor.userId()
        ).orElseThrow(OrderNotFoundException::new);
    }
}
```

*Chú ý:* `404` khi object không thuộc quyền và `403` có thể là lựa chọn policy khác nhau để tránh enumeration. Test oracle cần nhận biết denial **đúng** mà không dùng status code làm bằng chứng duy nhất. Các policy support/admin phức tạp hơn cần action-specific authorization, không dùng `roles.contains("BUYER")` làm chính sách chung.

### 9.4. Các entrypoints bắt buộc dùng cùng guard

```java
// PSEUDOCODE: cả hai đường đều dùng cùng security boundary.
@GetMapping("/api/orders/{id}")
OrderDto getOrder(@PathVariable UUID id) {
    return mapper.toDto(authorizedOrders.loadOwnedOrder(id));
}

@GetMapping("/api/orders/{id}/export")
ResponseEntity<byte[]> exportOrder(@PathVariable UUID id) {
    Order order = authorizedOrders.loadOwnedOrder(id);
    return ResponseEntity.ok(exportService.toSyntheticPdf(order));
}
```

GraphQL resolver và async job handler cần cùng logic kiểm quyền hoặc tương đương có căn cứ. Nếu job được queue để xử lý sau, phải quyết định **re-authorize khi thực thi** hay dùng policy snapshot có expiry/approval, tránh actor context rơi khỏi request. Chỉ đưa resource ID vào queue rồi worker dùng quyền hệ thống đọc mọi tenant là nguy cơ **confused deputy**.

## 10. Sửa code thế nào để không tạo lỗ hổng phụ?

Một “fix” ở authorization có thể gây lỗi mới:
- **Deny-all:** mọi buyer đều bị 403, frontend không hoạt động.
- **Privilege creep:** support được cấp toàn quyền không cần case assignment.
- **Time-of-check/time-of-use:** check quyền trước khi job async thực hiện nhưng ownership/tenant thay.
- **Cache leak:** service guard kiểm đúng nhưng cache key dùng `orderId` không có tenant/role.
- **Audit leak:** request bị deny nhưng log vẫn ghi full record B2.
- **Overfetch:** repository lấy cả dữ liệu nhạy cảm rồi serializer vô tình trả field mới.
- **Race:** update/delete không ràng điều kiện owner tại lúc mutation.
- **Inconsistent transaction:** check trong transaction A, use trong transaction B với state đổi.
- **Bypass route:** query endpoint mới gọi repository raw.
- **Hidden exception:** catch `AccessDeniedException` và fallback lookup unscoped.
- **Staging-only fix:** feature flag hoặc proxy rule không được deploy production.

Giải pháp kết hợp **policy review, secure coding, contract tests, integration tests và retest DAST đúng artifact**; không tin một unit test pass là đủ.

### 10.1. Không lạm dụng “defense in depth” như lý do bỏ kiểm lớp cốt lõi

Frontend ẩn nút Export, API gateway kiểm authenticated và controller kiểm role là các lớp bổ trợ. Nhưng **object ownership/tenant constraint** phải được bảo đảm ở đúng nơi có thể enforce mọi data access path. Một lớp bên ngoài không thay thế invariant này.

## 11. Xác minh root cause bằng ma trận actor × object × entrypoint

Một regression test đơn lẻ A→B2 trên REST GET là **cần thiết nhưng không đủ**. Hãy lập ma trận đầy đủ các đối tượng và đường truy cập. Ví dụ:

| Principal → Resource | GET | Export | GraphQL | History | Expected |
| --- | --- | --- | --- | --- | --- |
| A→A1 | Allow | Allow | Allow | Allow | Buyer sở hữu đơn |
| A→B2 | Deny | Deny | Deny | Deny | Cross-tenant |
| B→B2 | Allow | Allow | Allow | Allow | Buyer sở hữu đơn |
| B→A1 | Deny | Deny | Deny | Deny | Cross-tenant |
| Anonymous→A1 | Deny | Deny | Deny | Deny | Chưa authenticated |
| Support S→A1 | Theo policy riêng | Theo policy riêng | Theo policy riêng | Theo policy riêng | Không tự assume admin |
| Admin Z→B2 | Theo policy riêng | Theo policy riêng | Theo policy riêng | Theo policy riêng | Quyền không mặc định toàn tenant |

Các ô “theo policy riêng” **không được tự cho PASS** nếu chưa có quyết định/fixture. Không ép tất cả vào một role admin chỉ để scanner đi được mọi route.

### 11.1. Positive và negative controls

- **Positive control:** A→A1 được phép và trả đúng dữ liệu giả A1.
- **Negative control:** A→B2 bị deny đúng policy, không tiết lộ dữ liệu B2 trong body, headers, log hay export.
- **Symmetry check:** B→B2 được phép, B→A1 bị deny.
- **Anonymous check:** không thể tiếp cận private resource, nhưng không làm lẫn trạng thái login hết hạn với authz deny.
- **Entrypoint check:** mỗi path phải tới đúng handler/function được kiểm.
- **Artifact check:** mỗi test diễn ra trên **image đã chứa fix**, không phải server stale.

Không thể gọi negative test đạt nếu A→A1 cũng bị 403 do session/CSRF hỏng. Cần chứng minh **khả năng thực thi tính năng hợp lệ** trước khi kiểm bị từ chối.

### 11.2. Một ví dụ mẫu số coverage

Nếu có bốn entrypoints cần kiểm cho buyer A:
- GET own: reached/tested.
- GET other: reached/tested, expected deny.
- Export own: reached/tested.
- Export other: chưa reached vì scan context exclude `/export`.

Lúc này **authenticated entrypoint coverage=3/4**, không phải 4/4. Kết quả của export other là **UNKNOWN**, không phải “Deny”.

## 12. Bảng traceability từ finding đến fix và retest

Không nên đóng một finding chỉ vì một alert ID không xuất hiện trong report mới. Một root-cause record có thể giữ:

| Trường | Giá trị giả | Ý nghĩa |
| --- | --- | --- |
| `root_cause_id` | `RC-ORD-001` | Định danh bền vững của nguyên nhân |
| `weakness_class` | `CWE-639 / Broken Object Level Authorization` (mapping cần review) | Nhóm rủi ro |
| `initial_evidence` | A→B2 REST GET | Dấu hiệu đã thấy |
| `source_location` | `OrderService.loadById` | Data access boundary |
| `affected_entrypoints` | GET, export, GraphQL, history | Bề mặt cần xác minh |
| `fix_commit` | `fix-order-authz` | Thay đổi có kiểm toán |
| `target_image_digest` | `sha256:synthetic-image-v2` | Bản build thực được test |
| `policy_revision` | `order-access-v3` | Quy tắc quyền áp dụng |
| `tests_positive` | A→A1, B→B2 | Chứng minh không deny-all |
| `tests_negative` | A→B2, B→A1 trên mỗi path | Chứng minh deny đúng |
| `sast_retest` | Data-flow/call-site review | Không còn đường bypass code |
| `dast_retest` | Authenticated controlled requests | Runtime behavior đúng |
| `report_quality` | Complete, same image, same role | Bằng chứng đáng tin |
| `reviewer_decision` | `VERIFIED_REMEDIATED` hoặc `OPEN` | Kết luận có căn cứ |

**Finding ID của scanner** có thể đổi giữa các lần chạy hoặc các tool. `root_cause_id` liên kết bằng chứng Semgrep, CodeQL, ZAP và manual tests nhưng không xóa source-specific IDs.

### 12.1. Sơ đồ bằng chứng

```mermaid
flowchart LR
    A["ZAP / manual HTTP evidence"] --> R["RC-ORD-001"]
    B["Semgrep source pattern"] --> R
    C["CodeQL data flow"] --> R
    R --> D["Service/query-layer fix"]
    D --> E["Unit + integration controls"]
    E --> F["Entrypoint × role × object retest"]
    F --> G{"Coverage + provenance + behavior valid?"}
    G -- "Yes" --> H["VERIFIED_REMEDIATED"]
    G -- "No" --> I["OPEN / INCONCLUSIVE / PARTIAL"]
```

## 13. Semgrep giúp gì trong tình huống này?

**Semgrep** là một công cụ phân tích tĩnh; có thể bắt:
- Các pattern gọi `repository.findById` từ controller nhạy cảm.
- Một số đường đưa input vào sink mà thiếu kiểm tra dựa trên rules.
- Những code paths bỏ qua wrapper `AuthorizedOrderService`.
- Các quy tắc kiến trúc: controllers không được truy cập trực tiếp raw repository cho private orders.

Một rule pattern-based thường **không thể chứng minh đầy đủ** authorization theo object: có thể có checks ở upstream hoặc có bypass ở downstream. Vì vậy, mọi Semgrep finding cần reviewer xem context.

### 13.1. Rule minh họa kiểu “architecture smell”

Rule sau được ghi theo hình thức Semgrep YAML để thảo luận; đây là **heuristic rất hẹp**, chưa được test và **không phải rule production**:

```yaml
rules:
  - id: demo-raw-order-read-in-controller
    languages: [java]
    severity: WARNING
    message: "Review order lookup: ensure actor/tenant authorization"
    patterns:
      - pattern: $REPO.findById($ORDER_ID)
      - pattern-inside: |
          @Controller
          class $CLASS {
            ...
          }
```

**Giới hạn:** rule này có thể không match nếu class dùng `@RestController`, repository method khác, field/type alias hoặc call ở service, và có thể cảnh báo sai nếu có guard phù hợp. Nội dung syntax là ví dụ học tập, cần kiểm bằng đúng Semgrep version/schema khi triển khai. Bản sửa rule hay suppressions không thay cho test quyền truy cập thực.

### 13.2. Tại sao finding Semgrep có thể biến mất giả?

- Developer đổi `findById` sang `getReferenceById`, rule không match.
- Controller đổi `@Controller` thành `@RestController`.
- Repository call dời sang helper nhưng helper vẫn unscoped.
- `rules.yml` bị xóa/ignored.
- `src/main` bị loại khỏi scan.
- Scanner chỉ phân tích changed files không có service cũ.
- Rule ID đổi khiến dashboard coi issue cũ đã đóng.
- SAST report parser không hỗ trợ một field mới.

Khi Semgrep alert biến mất, hãy đối chiếu **ruleset revision, scanned files, parser errors, call-site inventory và source fix**; không chỉ so số findings.

## 14. CodeQL bổ sung góc nhìn data flow và call graph

**CodeQL** có thể phân tích các quan hệ trong source thông qua database/extraction và query libraries. Trong tình huống này, reviewer có thể dùng CodeQL hoặc static analysis khác để xác định:
- Controllers/resolvers nào gọi `loadById`.
- Có đường nào sử dụng direct `findById` ngoài authorized service.
- Dữ liệu từ `orderId` đi đến fetch/serialize/export như thế nào.
- Một guard có thực thi trước sink trên tất cả paths theo mô hình phân tích hay không.
- Module/service nào không được build/extracted và do đó không nằm trong analysis.

**Một data-flow path không tự là vulnerability** nếu chưa xét policy, sanitization/guard và runtime context; nhưng rất hữu ích để tìm thêm bề mặt chưa được DAST chạm tới.

### 14.1. Pseudocode về truy vấn code reachability

```text
SOURCE: external orderId argument
CALL SITES:
  OrdersRestController.getOrder()
  OrdersExportController.exportOrder()
  OrdersGraphQLResolver.order()
  OrderHistoryController.history()
  ExportWorker.handle()
SINKS:
  OrderRepository.findById(id)
  OrderDtoMapper.toDto(order)
  ExportService.createFile(order)

REVIEW QUESTION:
  Có caller nào đi từ SOURCE đến một sink trả dữ liệu
  mà không qua authorization invariant cho actor/tenant?
```

Đây là **mô tả điều tra**, không phải CodeQL QL có thể chạy. Triển khai query thật phụ thuộc language pack, call graph, modeling framework, project extraction và phiên bản; phải validate trên code mẫu.

### 14.2. Bẫy khi CodeQL “sạch”

Có ít nhất bốn nguyên nhân:
1. Root cause được sửa thật.
2. Query pack không có rule cho thiếu object authorization.
3. Database thiếu module `orders-export` hoặc GraphQL.
4. Code path quá động hoặc không được mô hình hóa.

CodeQL không phát hiện lại không phải bằng chứng lỗ hổng đã hết. Đối chiếu scope, query suite, extractor warnings và tests.

## 15. OWASP ZAP cung cấp chứng cứ runtime như thế nào?

ZAP là DAST scanner/proxy; nó có thể thu request/response, kiểm các lớp lỗi web và hỗ trợ workflow có authentication tùy cấu hình. Với **BOLA do quyền sở hữu nghiệp vụ**, không nên giả định một active scanner tự suy ra ownership từ URL. Cần chuẩn bị **authenticated API tests có oracle rõ ràng**, dùng ZAP làm một thành phần để quan sát hoặc khám phá khi phù hợp.

### 15.1. Baseline và retest hợp lệ

Bước chuẩn bị:
1. Chốt `image_digest` và route inventory.
2. Tạo buyer A/B, tenants và A1/B2 synthetic.
3. Xác minh cả hai accounts login đúng role/tenant.
4. Kiểm positive A→A1, B→B2.
5. Kiểm negative A→B2, B→A1.
6. Lặp lại trên REST GET, export, GraphQL, history.
7. Ghi evidence đã che token/cookie.
8. Kiểm ZAP context/scope/authentication, report có hiệu lực.
9. Dùng pass/fail từ business oracle; không dùng việc ZAP “không alert” làm oracle duy nhất.
10. Revoke test sessions và cleanup fake objects.

### 15.2. Khi ZAP không còn alert nhưng login đã chết

Một lần DAST scan sau bản vá có thể:
- `GET /api/me` trả 302 đến `/login`.
- Requests đều bị redirect và không reached required handlers.
- Report chỉ chứa public/login routes.
- Số High findings giảm về 0.

Kết luận đúng: **`AUTH_COVERAGE_GAP`**, không phải `VERIFIED_REMEDIATED`. Cần sửa login script/session và rerun các operations cần authenticated.

### 15.3. Khi ZAP không còn alert vì scope thay đổi

ZAP có thể discover `/api/orders` nhưng không discover `/export` hoặc GraphQL operation vì:
- API spec chưa import.
- Context exclude routes.
- Crawling không kích hoạt workflow.
- Role thiếu quyền.
- Test identity/account bị rate limit.
- Feature flag chưa bật trên staging.
- Required active/passive scan stage chưa hoàn tất.

Chứng minh **reached/tested**, không chỉ **discovered/listed**.

## 16. So sánh báo cáo trước và sau sửa: kiểm cả mẫu số

Một report delta đúng phải phân biệt:
- Số raw alerts giảm.
- Số unique root causes giảm.
- Số confirmed vulnerabilities đã sửa.
- Số findings thành false positive theo review.
- Số findings bị suppress/exclude.
- Số required routes/modules được phân tích.
- Những gaps chưa retest.
- Rule/config/schema changes giữa hai runs.

| Yếu tố | Trước sửa | Sau sửa | Kết luận đúng |
| --- | --- | --- | --- |
| ZAP High alerts ở REST GET | 1 | 0 | Tín hiệu, chưa đủ |
| REST GET negative test A→B2 | Fail | Pass | Đường GET có tiến bộ |
| Export negative A→B2 | Không kiểm | Fail | Root cause còn |
| GraphQL negative A→B2 | Không kiểm | Fail | Root cause còn |
| Required operations reached | 4/4 | 1/4 | Coverage còn tệ hơn |
| Scanner auth healthcheck | Valid | Valid chỉ ban đầu | Cần kiểm session continuity |
| Ruleset phiên bản | v1 | v1 | Ít khả năng thay rule nhưng chưa loại trừ |
| Target image | image-A | image-B | Đúng build phải được kiểm |
| Root cause `RC-ORD-001` | OPEN | OPEN | Không được đóng |

**Không dùng so sánh 1 → 0 alert để vượt qua 2 negative tests còn fail.**

### 16.1. Đừng quên denominator

Nếu trước sửa có 20 API operations được tested, sau sửa chỉ 5:
- Raw alerts: 10 → 2, giảm 80%.
- Actual tested operations: 20 → 5, giảm 75%.

Số alerts giảm có thể chỉ phản ánh **ít bề mặt được kiểm**. Cần báo normalized coverage và giới hạn, không suy scanner hiệu quả hơn.

## 17. Những nguyên nhân giả làm cảnh báo biến mất

Bảng này là checklist tìm **negative evidence** và các confounders:

| Lý do | Dấu hiệu | Bước phân biệt |
| --- | --- | --- |
| Fix tại đúng root cause | Source invariant + tests trên nhiều paths | Cross-entrypoint retest |
| Frontend-only validation | UI chặn input, API nhận request độc lập | Direct authorized API regression |
| Controller-only guard | Một route deny, service raw vẫn có callers | Call graph/call-site review |
| Endpoint đổi tên | Old route 404, new route không scan | Route inventory và updated scope |
| Feature flag tắt | App không chạy path trên staging | Config parity hoặc test thay thế |
| Session expired | 302/401, login HTML | Identity/positive control |
| Wrong principal | `/api/me` trả role/tenant khác | Stop, investigate isolation |
| Rule suppressed | Findings hidden, policy diff | Review suppression approval/expiry |
| Ruleset giảm | Rule ID/config khác | Ruleset revision diff |
| CodeQL extraction thiếu | DB thiếu module | Extractor/build manifest |
| Semgrep skip file | Ignore pattern/parse errors | File inventory |
| Scanner stage timeout | Partial report | Terminal status/report completeness |
| Report parser lỗi | JSON/XML schema incompatible | Parser contract test |
| Cache masking | Data từ cache khác state | Synthetic fixture and cache-aware tests |
| WAF anti-scanner | 403/429 generic | Distinguish handler reachability |
| Accepted risk | Lỗi vẫn có thật | Approval và expiry, không gọi FIXED |
| Alert fingerprint đổi | Issue ID mới/thay line/path | Root-cause mapping và evidence |
| Data fixture đổi | B2 không còn hoặc owner thay | Fixture version/ownership audit |

Mỗi lý do dẫn đến một hướng xử lý khác; không được gom tất cả thành “fixed”.

## 18. Status taxonomy cho triage và remediation

| Status | Có thể đặt khi nào? | Có được xem là “đã sửa”? |
| --- | --- | --- |
| `NEW` | Tool vừa báo, chưa review | Không |
| `UNDER_REVIEW` | Cần thêm evidence | Không |
| `CONFIRMED` | Đã xác minh vulnerability | Không |
| `FALSE_POSITIVE` | Có evidence rule phát hiện sai | Không phải sửa lỗi thật |
| `NOT_APPLICABLE` | Không áp dụng đúng artifact/context | Không, phải ghi phạm vi |
| `DUPLICATE` | Cùng root cause với finding khác | Không; link parent |
| `ACCEPTED_RISK` | Risk owner duyệt có thời hạn | Lỗi vẫn tồn tại |
| `FIXED_UNVERIFIED` | Code có thay đổi nhưng chưa đủ retest | Chưa xác minh |
| `RETEST_INCOMPLETE` | Auth/coverage/report không đủ | Không |
| `VERIFIED_REMEDIATED` | Fix + required positive/negative retest đạt | Có, trong scope |
| `REGRESSION_REOPENED` | Vulnerability lại xuất hiện | Không |
| `INCONCLUSIVE` | Evidence không đủ kết luận | Không |

Một lỗi sau fix không tái hiện vì scanner mất session nên là `RETEST_INCOMPLETE`, **không phải false positive**. Một lỗi thật có accepted risk approval vẫn là lỗi thật; không chuyển thành `FALSE_POSITIVE` để làm đẹp precision.

## 19. Root-cause analysis (RCA) có thể dùng trong incident review

Một RCA hữu ích trả lời:
1. **What:** A có thể đọc B2 trên những entrypoints nào?
2. **Where:** Service/repository/proxy/cache nào cho phép?
3. **Why:** Điều kiện actor/tenant không được enforce ở boundary nào?
4. **How detected:** ZAP/manual/API test/SAST nào cung cấp evidence gì?
5. **Why missed after patch:** Scope, alert fingerprint, session hay fix chỉ cục bộ?
6. **Blast radius:** Các roles/tenants/objects/exports/async jobs nào bị ảnh hưởng?
7. **Fix:** Invariant/service/query/worker thay đổi thế nào?
8. **Verification:** Positive/negative regression trên mọi affected paths?
9. **Prevention:** Architecture constraints/rules/code review/CI checks nào?
10. **Owners:** Service owner, AppSec triage, CI/platform và risk approver?

### 19.1. “Five whys” minh họa

- Vì sao A đọc B2 qua export? → Export controller gọi `loadById` không có guard.
- Vì sao export không có guard? → Guard chỉ nằm ở GET controller.
- Vì sao guard chỉ ở GET? → Fix nhắm vào URL scanner đã báo.
- Vì sao review chỉ nhìn URL ấy? → Không có inventory những callers chung.
- Vì sao không có inventory/regression? → Ownership invariant chưa được document/test ở service boundary.

Biện pháp phòng ngừa phù hợp hơn “nhớ check từng controller” là **thiết kế authorization boundary có thể kiểm và CI regression matrix**, cộng kiểm source/callers.

## 20. “Tính chất an toàn” quan trọng hơn ví dụ payload

BOLA là lỗi logic phụ thuộc quyền sở hữu. Thay vì sưu tầm nhiều payload lạ, xác định một **property**:

\[
\forall a,r,op,\quad \mathrm{Allowed}(a,r,op)
\Rightarrow \mathrm{PolicyAllows}(a,r,op)
\]

Và khi `PolicyAllows=false`, operation không được phát nội dung nhạy cảm hoặc tạo side effect không được phép.

Với buyer-only read:
\[
\mathrm{Allowed}(a,r,\mathrm{read}) =
\big(\mathrm{Authenticated}(a)\big)
\land\big(a.\mathrm{tenant}=r.\mathrm{tenant}\big)
\land\big(a.\mathrm{id}=r.\mathrm{owner}\big).
\]

Đây là mô hình **đơn giản hóa**; support/admin, shared orders, delegation, data retention có thể có policy khác. Mọi ngoại lệ phải explicit, review được và có tests.

### 20.1. Metamorphic tests thay vì chỉ hardcode một ID

Nếu swap owner/tenant giữa A1 và B2 trong fixtures (trong lab) và áp policy tương ứng, kết quả access phải đổi **theo policy**, không theo order ID đẹp/xấu hay URL nhất định. Điều này có thể phát hiện hardcoded checks kiểu “cấm B2” nhưng cho phép bất kỳ order khác.

**Không chạy property testing trên dữ liệu khách hàng thật**; dùng generative fixtures nhỏ và synthetic identities, tránh request storms.

## 21. Khi nào một bản vá “đủ” để đóng root cause?

Trên phạm vi giả định, đóng `RC-ORD-001` khi đồng thời:
- Root cause được mô tả rõ, không chỉ “alert #123”.
- Code sửa ở đúng trust boundary.
- Có danh sách đầy đủ các entrypoints/callers affected.
- Không còn raw repository access bypass theo code review/SAST trong phạm vi source hiện có.
- Unit/service tests bảo vệ invariant.
- Integration tests kiểm actor/tenant/object và role rules.
- Runtime retest trên đúng image có auth/coverage được xác nhận.
- Export/GraphQL/history/async paths được tested hoặc gaps được nêu và xử lý theo policy.
- Không có data leak qua response/cache/log/error.
- Scanner report valid và rule/scope config không bị giảm.
- Không có blocking findings liên quan chưa giải quyết.
- Reviewer độc lập xác nhận `VERIFIED_REMEDIATED`, lưu links đến bằng chứng.

Đóng ticket khi chỉ có “ZAP 0 High” **không đạt tiêu chí này**.

## 22. Lab offline: tái hiện “GET đã sửa, export còn lỗi” bằng dữ liệu giả

Thí nghiệm chính của bài dùng **Python standard library, không có network, không có HTTP server hay scanner**. Chúng ta mô phỏng trạng thái code **sau quick fix** và **sau khi sửa authorization invariant**.

Hai câu hỏi mà lab phải trả lời:

1. Nếu GET không còn trả B2 cho buyer A, **export/GraphQL/history có còn để lộ B2 không**?
2. Sau khi sửa ở service, **mọi entrypoints** có tuân cùng policy, trong khi buyer vẫn xem được order của mình?

Đây là **mô hình đào tạo**, không phải đoạn code production và không thay testing của ứng dụng thật.

### 22.1. Thiết lập actors, orders và entrypoints

```python
# root_cause_lab.py
# Python >= 3.10. Pure functions, no network, no filesystem I/O.
from dataclasses import dataclass
from typing import Optional


ENTRYPOINTS = frozenset({
    "REST_GET", "REST_EXPORT", "GRAPHQL", "HISTORY"
})


@dataclass(frozen=True)
class Actor:
    actor_id: str
    tenant_id: str
    role: str = "buyer"
    authenticated: bool = True


@dataclass(frozen=True)
class Order:
    order_id: str
    owner_id: str
    tenant_id: str
    marker: str


BUYER_A = Actor("buyer-a", "tenant-a")
BUYER_B = Actor("buyer-b", "tenant-b")
BUYER_C = Actor("buyer-c", "tenant-a")
ANONYMOUS = Actor("", "", authenticated=False)
SUPPORT = Actor("support-s", "tenant-a", role="support")

# All data is synthetic, no personal/customer information.
ORDERS = {
    "A1": Order("A1", "buyer-a", "tenant-a", "FIXTURE-A1"),
    "B2": Order("B2", "buyer-b", "tenant-b", "FIXTURE-B2"),
    "C3": Order("C3", "buyer-c", "tenant-a", "FIXTURE-C3"),
}


def raw_lookup(order_id: str) -> Optional[Order]:
    """Intentionally unscoped lookup for teaching a root cause."""
    return ORDERS.get(order_id)


def is_buyer_owner(actor: Actor, order: Order) -> bool:
    """Buyer-only model, not a universal business authorization policy."""
    return (
        actor.authenticated
        and actor.role == "buyer"
        and actor.tenant_id == order.tenant_id
        and actor.actor_id == order.owner_id
    )


def response_for(order: Optional[Order]) -> str:
    if order is None:
        return "NOT_FOUND"
    return "DATA:" + order.marker


def quick_fix_read(
    actor: Actor,
    order_id: str,
    entrypoint: str,
) -> str:
    """
    Anti-pattern: only the REST_GET controller checks ownership.
    Export, GraphQL and History still use raw lookup. This function
    intentionally contains a simulated vulnerability.
    """
    if entrypoint not in ENTRYPOINTS:
        return "INVALID_ENTRYPOINT"

    order = raw_lookup(order_id)
    if order is None:
        return "NOT_FOUND"

    if entrypoint == "REST_GET":
        if not is_buyer_owner(actor, order):
            return "DENIED"

    return response_for(order)


def protected_read(
    actor: Actor,
    order_id: str,
    entrypoint: str,
) -> str:
    """
    Improved invariant: every entrypoint delegates to a shared guard.
    Policy simplified to buyer-owned read only.
    """
    if entrypoint not in ENTRYPOINTS:
        return "INVALID_ENTRYPOINT"

    order = raw_lookup(order_id)
    if order is None:
        return "NOT_FOUND"

    if not is_buyer_owner(actor, order):
        return "DENIED"

    return response_for(order)
```

**Lưu ý bảo mật:** `quick_fix_read` cố ý minh họa **vulnerability**, chỉ xử lý các object giả trong memory. Không copy logic đó vào ứng dụng. Trong production, repository nên có query scoped theo actor/tenant và policy riêng cho support/admin; mô phỏng này bỏ qua persistence, cache, async, timeout và multi-service concerns.

### 22.2. Các kết quả dự kiến

| Operation | Actor | Order | `quick_fix_read` | `protected_read` |
| --- | --- | --- | --- | --- |
| REST GET | buyer A | A1 | DATA:A1 | DATA:A1 |
| REST GET | buyer A | B2 | DENIED | DENIED |
| REST EXPORT | buyer A | B2 | **DATA:B2** | DENIED |
| GRAPHQL | buyer A | B2 | **DATA:B2** | DENIED |
| HISTORY | buyer A | B2 | **DATA:B2** | DENIED |
| REST GET | buyer B | B2 | DATA:B2 | DATA:B2 |
| REST EXPORT | buyer B | B2 | DATA:B2 | DATA:B2 |
| REST EXPORT | buyer C | A1 | **DATA:A1** | DENIED |
| REST GET | anonymous | A1 | DENIED | DENIED |
| REST EXPORT | anonymous | A1 | **DATA:A1** | DENIED |

Những chuỗi `DATA:FIXTURE-B2` trong code là dấu hiệu **data access vi phạm policy trong mô phỏng**, không chứa dữ liệu thật. Kiểm thử xác minh *access policy behavior*, không khám phá ID thực.

### 22.3. Vì sao phải thêm buyer C trong cùng tenant?

Nếu một “fix” chỉ kiểm `tenant_id` nhưng không kiểm `owner_id`, buyer C trong `tenant-a` có thể đọc A1 của buyer A. BOLA không chỉ là cross-tenant; nó còn có thể là **cross-user within tenant**. Ma trận cần cả hai dạng:

- Cross-tenant: A→B2.
- Same-tenant other owner: C→A1.
- Own object: A→A1.
- Anonymous: no access.

Trong nhiều nghiệp vụ, quyền chia sẻ tài nguyên hoặc delegated access có thể hợp lệ. Test phải dựa trên policy cụ thể, không mặc định owner check là đủ cho mọi loại dữ liệu.

## 23. Unit tests offline: chứng minh quick fix không đủ

Có thể đặt file `test_root_cause_lab.py` trong lab riêng. Mã bên dưới dự kiến chạy bằng `unittest` tiêu chuẩn, nhưng **không chạy trong bước biên soạn**.

### 23.1. Bộ test hoàn chỉnh cho lab

Sao chép **toàn bộ** đoạn mã bên dưới vào tệp `test_root_cause_lab.py` trong cùng thư mục lab với `root_cause_lab.py`. Không cần thêm các imports khác:

```python
# test_root_cause_lab.py — COMPLETE standalone test module.
import unittest
from root_cause_lab import (
    BUYER_A, BUYER_B, BUYER_C, ANONYMOUS, SUPPORT,
    ENTRYPOINTS, raw_lookup, quick_fix_read, protected_read,
    is_buyer_owner,
)


class QuickPatchTests(unittest.TestCase):
    def test_01_get_own_still_works(self):
        self.assertEqual(
            quick_fix_read(BUYER_A, "A1", "REST_GET"),
            "DATA:FIXTURE-A1",
        )

    def test_02_get_other_denied(self):
        self.assertEqual(
            quick_fix_read(BUYER_A, "B2", "REST_GET"),
            "DENIED",
        )

    def test_03_export_other_still_leaks(self):
        self.assertEqual(
            quick_fix_read(BUYER_A, "B2", "REST_EXPORT"),
            "DATA:FIXTURE-B2",
        )

    def test_04_graphql_other_still_leaks(self):
        self.assertEqual(
            quick_fix_read(BUYER_A, "B2", "GRAPHQL"),
            "DATA:FIXTURE-B2",
        )

    def test_05_history_other_still_leaks(self):
        self.assertEqual(
            quick_fix_read(BUYER_A, "B2", "HISTORY"),
            "DATA:FIXTURE-B2",
        )

    def test_06_same_tenant_other_owner_still_leaks(self):
        self.assertEqual(
            quick_fix_read(BUYER_C, "A1", "REST_EXPORT"),
            "DATA:FIXTURE-A1",
        )

    def test_07_anon_export_still_leaks_in_model(self):
        self.assertEqual(
            quick_fix_read(ANONYMOUS, "A1", "REST_EXPORT"),
            "DATA:FIXTURE-A1",
        )


class SharedGuardTests(unittest.TestCase):
    def test_08_own_object_allowed_in_all_entrypoints(self):
        for path in ENTRYPOINTS:
            with self.subTest(path=path):
                self.assertEqual(
                    protected_read(BUYER_A, "A1", path),
                    "DATA:FIXTURE-A1",
                )

    def test_09_other_tenant_denied_everywhere(self):
        for path in ENTRYPOINTS:
            with self.subTest(path=path):
                self.assertEqual(
                    protected_read(BUYER_A, "B2", path), "DENIED"
                )

    def test_10_same_tenant_other_owner_denied_everywhere(self):
        for path in ENTRYPOINTS:
            with self.subTest(path=path):
                self.assertEqual(
                    protected_read(BUYER_C, "A1", path), "DENIED"
                )

    def test_11_reverse_cross_tenant_denied_everywhere(self):
        for path in ENTRYPOINTS:
            with self.subTest(path=path):
                self.assertEqual(
                    protected_read(BUYER_B, "A1", path), "DENIED"
                )

    def test_12_buyer_b_own_order_allowed(self):
        for path in ENTRYPOINTS:
            with self.subTest(path=path):
                self.assertEqual(
                    protected_read(BUYER_B, "B2", path),
                    "DATA:FIXTURE-B2",
                )

    def test_13_anonymous_denied_everywhere(self):
        for path in ENTRYPOINTS:
            with self.subTest(path=path):
                self.assertEqual(
                    protected_read(ANONYMOUS, "A1", path), "DENIED"
                )

    def test_14_support_does_not_bypass_buyer_only_policy(self):
        for path in ENTRYPOINTS:
            with self.subTest(path=path):
                self.assertEqual(
                    protected_read(SUPPORT, "A1", path), "DENIED"
                )

    def test_15_unknown_order_not_found(self):
        self.assertEqual(
            protected_read(BUYER_A, "MISSING", "REST_GET"),
            "NOT_FOUND",
        )

    def test_16_unknown_entrypoint_rejected(self):
        self.assertEqual(
            protected_read(BUYER_A, "A1", "DEBUG_BYPASS"),
            "INVALID_ENTRYPOINT",
        )

    def test_17_no_trust_in_order_id_as_authority(self):
        data = raw_lookup("B2")
        self.assertIsNotNone(data)
        self.assertFalse(is_buyer_owner(BUYER_A, data))

    def test_18_own_object_control_not_deny_all(self):
        self.assertNotEqual(
            protected_read(BUYER_A, "A1", "REST_GET"), "DENIED"
        )

    def test_19_denied_response_contains_no_other_marker(self):
        denied = protected_read(BUYER_A, "B2", "REST_EXPORT")
        self.assertNotIn("FIXTURE-B2", denied)

    def test_20_all_entrypoints_are_in_regression_inventory(self):
        required = {
            "REST_GET", "REST_EXPORT", "GRAPHQL", "HISTORY"
        }
        self.assertEqual(ENTRYPOINTS, frozenset(required))


if __name__ == "__main__":
    unittest.main()
```

**Quan trọng:** Các test 03–07 **cố ý kỳ vọng một lỗ hổng vẫn còn** trong `quick_fix_read` để giúp người học thấy bản vá cục bộ chưa đủ; chúng **không phải** acceptance tests khẳng định mã yếu là an toàn. Nếu thay `quick_fix_read` bằng code đã sửa, nhóm tests này cần được cập nhật/khoanh vào **historical demonstration**; tiêu chí bảo mật cuối cùng nằm ở các tests 08–20.

### 23.2. Kỳ vọng khi người học tự chạy

```bash
# Chỉ thực hiện trong thư mục lab riêng sau khi tự sao chép mã.
python -m unittest -v test_root_cause_lab
```

Kết quả **dự kiến theo logic**: 20 test methods pass (một số method lặp nhiều subtests). Bài không đưa ra kết quả đã chạy. Không sử dụng tệp này làm production scanner; không có HTTP, database, Spring runtime, authentication system hay external I/O.

### 23.3. Giới hạn kiến trúc của ví dụ

Hàm `protected_read` có guard nhưng còn đơn giản:
- Dữ liệu lưu trong dict thay vì DB scoped query.
- Không có transaction/concurrency.
- Không có policy support/delegation.
- Không có caching/logging.
- Không có time-based grants, service accounts, async workers.
- Không có kiểm tra identity token từ server.
- Không có authorization của write/export lifecycle.

Nó chứng minh **tính chất của một guard nhất quán**, không phải sự đầy đủ của authorization trong hệ thống thương mại.

## 24. Regression tests ở Java/Spring: mock phải phản ánh chính sách

Sau khi chứng minh mô hình offline, đội Java cần kiểm logic trong application thực qua unit/integration tests **trên staging hoặc test DB cô lập**. Ví dụ pseudocode:

```java
// JUnit-style PSEUDOCODE, chưa compile hay chạy.
@Test
void buyerCannotReadOtherTenantsOrder() {
    TestActor alice = fixture.buyer("buyer-a", "tenant-a");
    TestOrder bobOrder = fixture.order("B2", "buyer-b", "tenant-b");

    withAuthenticatedActor(alice, () -> {
        assertThrows(AccessDeniedException.class,
            () -> service.readOrder(bobOrder.id()));
    });
}

@Test
void buyerCanReadOwnOrder() {
    TestActor alice = fixture.buyer("buyer-a", "tenant-a");
    TestOrder ownOrder = fixture.order("A1", "buyer-a", "tenant-a");

    withAuthenticatedActor(alice, () -> {
        Order result = service.readOrder(ownOrder.id());
        assertEquals(ownOrder.id(), result.id());
    });
}
```

**Các API `TestActor`, `fixture`, `withAuthenticatedActor` và `service.readOrder` là helpers giả định**, không thuộc JUnit/Spring Boot mặc định. Production test phải dùng harness đáng tin để set security context, seed DB rồi assert effects.

### 24.1. Contract test với MockMvc/WebTestClient

Ngoài service unit tests, kiểm response của:
- REST GET own/other.
- REST Export own/other.
- GraphQL query own/other.
- REST History own/other.
- Anonymous access.
- Support role theo policy.
- Wrong tenant.
- Session expiry và login redirect behavior.

Đừng chỉ assert `status=403`; cần kiểm:
- Positive case trả đúng fixture.
- Negative case không lộ fields/data, including error body.
- Call tới đúng handler.
- Test identity thật sự được server xác nhận.
- No unauthorized export/queue side effect.
- Response type/content không phải login HTML giả.
- Audit logs không có dữ liệu trái quyền.

### 24.2. Test lỗi “deny-all”

Một bản vá có thể trả `403` cho cả A→A1 và A→B2. Negative test pass nhưng ứng dụng bị hỏng, và chưa chứng minh **object policy** đúng. Always pair:
- A→A1 allowed.
- A→B2 denied.
- B→B2 allowed.
- B→A1 denied.
- Same-tenant other-owner denied.
- Anonymous denied.

## 25. DAST retest: chọn oracle có thể chứng minh được

Một scanner DAST có thể báo zero alerts sau sửa nhưng không có business oracle. Hãy đặt **oracle tường minh**:

```text
Input:
  authenticated principal = buyer-a
  own order = A1
  other order = B2
  image = sha256:synthetic-orders-fixed
  scope = REST_GET, REST_EXPORT, GRAPHQL, HISTORY

Expected:
  buyer-a -> A1:
    all required read operations ALLOW and correct synthetic data
  buyer-a -> B2:
    all required operations DENY without B2 contents/side effects
  identity:
    principal, role, tenant match throughout
  scanner:
    report valid, no fatal errors, required tests actually reached

Failure:
  at least one other-order operation exposes B2
  OR any required operation lacks coverage/evidence
  OR identity is wrong/expired
  OR report/target mismatch
```

**Lưu ý:** “Deny” không phải luôn `403`. Một `404` có thể hợp lệ để tránh enumeration; test cần kiểm *không nhận dữ liệu và không có side effect*, đồng thời dùng positive control để biết route hoạt động.

## 26. Lab offline thứ hai: quyết định trạng thái remediation

Trong sản phẩm thật, một root cause không nên đóng bởi một flag `alert_disappeared=true`. Mô hình dữ liệu dưới đây cho thấy quyết định phụ thuộc **coverage, positive/negative tests, provenance và findings review**.

### 26.1. Mẫu record

```json
{
  "schema": "training-root-cause-retest-v1",
  "root_cause_id": "RC-ORD-001",
  "alert_disappeared": true,
  "source_invariant_reviewed": true,
  "affected_entrypoints_expected": [
    "REST_GET", "REST_EXPORT", "GRAPHQL", "HISTORY"
  ],
  "affected_entrypoints_tested": [
    "REST_GET"
  ],
  "identity_valid": true,
  "positive_controls_pass": true,
  "negative_controls_pass": false,
  "correct_target_image": true,
  "scanner_report_valid": true,
  "scanner_terminal_complete": true,
  "ruleset_scope_verified": true,
  "triage_pending": false,
  "blocking_behavior_observed": true,
  "reviewer_approved": false
}
```

Dù `alert_disappeared=true`, kết quả phải là **`REOPEN_OR_REMEDIATE`**, không phải VERIFIED. Trường hợp thiếu test thì `RETEST_INCOMPLETE`; trường hợp đã viết fix nhưng chưa có reviewer/verification nên `FIXED_UNVERIFIED`.

### 26.2. Hàm quyết định tối giản

```python
# remediation_gate.py
# Pure data; no scanner execution, no network or filesystem I/O.
from dataclasses import dataclass, replace


REQUIRED_PATHS = frozenset({
    "REST_GET", "REST_EXPORT", "GRAPHQL", "HISTORY"
})


@dataclass(frozen=True)
class RetestEvidence:
    root_cause_id: str
    alert_disappeared: bool
    source_invariant_reviewed: bool
    expected_paths: frozenset[str]
    tested_paths: frozenset[str]
    identity_valid: bool
    positive_controls_pass: bool
    negative_controls_pass: bool
    correct_target_image: bool
    scanner_report_valid: bool
    scanner_terminal_complete: bool
    ruleset_scope_verified: bool
    triage_pending: bool
    blocking_behavior_observed: bool
    reviewer_approved: bool


def retest_baseline(**changes) -> RetestEvidence:
    item = RetestEvidence(
        root_cause_id="RC-ORD-001",
        alert_disappeared=True,
        source_invariant_reviewed=True,
        expected_paths=REQUIRED_PATHS,
        tested_paths=REQUIRED_PATHS,
        identity_valid=True,
        positive_controls_pass=True,
        negative_controls_pass=True,
        correct_target_image=True,
        scanner_report_valid=True,
        scanner_terminal_complete=True,
        ruleset_scope_verified=True,
        triage_pending=False,
        blocking_behavior_observed=False,
        reviewer_approved=True,
    )
    return replace(item, **changes)


@dataclass(frozen=True)
class RetestVerdict:
    status: str
    reasons: tuple[str, ...]


def assess_remediation(e: RetestEvidence) -> RetestVerdict:
    reasons: list[str] = []

    if not e.root_cause_id.strip():
        reasons.append("MISSING_ROOT_CAUSE_ID")
    if not e.correct_target_image:
        reasons.append("TARGET_MISMATCH")
    if not e.scanner_report_valid:
        reasons.append("REPORT_INVALID")
    if not e.scanner_terminal_complete:
        reasons.append("SCANNER_INCOMPLETE")
    if not e.ruleset_scope_verified:
        reasons.append("RULE_SCOPE_UNVERIFIED")
    if not e.identity_valid:
        reasons.append("AUTH_UNVERIFIED")
    if not e.expected_paths or e.tested_paths != e.expected_paths:
        reasons.append("ENTRYPOINT_COVERAGE_GAP")
    if not e.positive_controls_pass:
        reasons.append("POSITIVE_CONTROL_FAILED")
    if not e.negative_controls_pass:
        reasons.append("NEGATIVE_CONTROL_FAILED")
    if e.blocking_behavior_observed:
        reasons.append("VULNERABILITY_STILL_OBSERVED")
    if not e.source_invariant_reviewed:
        reasons.append("ROOT_CAUSE_NOT_REVIEWED")
    if e.triage_pending:
        reasons.append("TRIAGE_PENDING")
    if not e.reviewer_approved:
        reasons.append("REVIEWER_APPROVAL_MISSING")

    # Observing an exploitable behavior outranks scanner coverage gaps.
    if e.blocking_behavior_observed:
        status = "REOPEN_OR_REMEDIATE"
    elif not e.root_cause_id.strip():
        status = "INVALID_RECORD"
    elif any(x in reasons for x in (
        "TARGET_MISMATCH",
        "REPORT_INVALID",
        "SCANNER_INCOMPLETE",
        "RULE_SCOPE_UNVERIFIED",
        "AUTH_UNVERIFIED",
        "ENTRYPOINT_COVERAGE_GAP",
        "POSITIVE_CONTROL_FAILED",
        "NEGATIVE_CONTROL_FAILED",
    )):
        status = "RETEST_INCOMPLETE"
    elif (
        "ROOT_CAUSE_NOT_REVIEWED" in reasons
        or "TRIAGE_PENDING" in reasons
        or "REVIEWER_APPROVAL_MISSING" in reasons
    ):
        status = "FIXED_UNVERIFIED"
    else:
        status = "VERIFIED_REMEDIATED"

    return RetestVerdict(status, tuple(reasons))
```

**Mục đích:** `alert_disappeared` **không tham gia điều kiện cho trạng thái `VERIFIED_REMEDIATED`**. Nó là dữ liệu theo dõi scanner, không phải oracle. Mọi boolean trong production phải được dựng từ nguồn tin cậy, không do developer tự gán trong file PR.

### 26.3. Trạng thái nào cần giữ khi có nhiều lỗi?

Ví dụ `blocking_behavior_observed=True` và `scanner_report_valid=False`:
- Headline `REOPEN_OR_REMEDIATE` vì vulnerability được quan sát.
- Reasons vẫn có `VULNERABILITY_STILL_OBSERVED` và `REPORT_INVALID`.
- Đồng thời phải sửa scanner/report pipeline, không chỉ vulnerability.

Nếu scanner không đạt identity hoặc report mà **chưa quan sát** hành vi nguy hiểm, kết luận `RETEST_INCOMPLETE`, không giả “root cause vẫn có” cũng không gọi “fixed”.

## 27. Bộ test offline cho remediation gate

```python
# test_remediation_gate.py
# Unit tests trên dữ liệu giả; KHÔNG chạy scanner/API.
import unittest
from remediation_gate import (
    REQUIRED_PATHS, retest_baseline, assess_remediation,
)


class RemediationGateTests(unittest.TestCase):
    def test_01_full_evidence_can_be_verified(self):
        result = assess_remediation(retest_baseline())
        self.assertEqual(result.status, "VERIFIED_REMEDIATED")
        self.assertEqual(result.reasons, ())

    def test_02_alert_disappears_but_vulnerability_remains(self):
        result = assess_remediation(retest_baseline(
            alert_disappeared=True,
            blocking_behavior_observed=True,
        ))
        self.assertEqual(result.status, "REOPEN_OR_REMEDIATE")

    def test_03_alert_count_not_required_to_reach_verdict(self):
        result = assess_remediation(retest_baseline(
            alert_disappeared=False,
        ))
        self.assertEqual(result.status, "VERIFIED_REMEDIATED")

    def test_04_only_get_tested_is_incomplete(self):
        result = assess_remediation(retest_baseline(
            tested_paths=frozenset({"REST_GET"}),
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")
        self.assertIn("ENTRYPOINT_COVERAGE_GAP", result.reasons)

    def test_05_report_invalid_does_not_verify(self):
        result = assess_remediation(retest_baseline(
            scanner_report_valid=False,
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_06_login_expired_does_not_verify(self):
        result = assess_remediation(retest_baseline(
            identity_valid=False,
        ))
        self.assertIn("AUTH_UNVERIFIED", result.reasons)
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_07_positive_control_failed_deny_all(self):
        result = assess_remediation(retest_baseline(
            positive_controls_pass=False,
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_08_negative_control_failed(self):
        result = assess_remediation(retest_baseline(
            negative_controls_pass=False,
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_09_wrong_target_image(self):
        result = assess_remediation(retest_baseline(
            correct_target_image=False,
        ))
        self.assertIn("TARGET_MISMATCH", result.reasons)

    def test_10_ruleset_scope_unverified(self):
        result = assess_remediation(retest_baseline(
            ruleset_scope_verified=False,
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_11_scanner_timeout_incomplete(self):
        result = assess_remediation(retest_baseline(
            scanner_terminal_complete=False,
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_12_source_root_cause_not_reviewed(self):
        result = assess_remediation(retest_baseline(
            source_invariant_reviewed=False,
        ))
        self.assertEqual(result.status, "FIXED_UNVERIFIED")

    def test_13_reviewer_missing(self):
        result = assess_remediation(retest_baseline(
            reviewer_approved=False,
        ))
        self.assertEqual(result.status, "FIXED_UNVERIFIED")

    def test_14_triage_pending(self):
        result = assess_remediation(retest_baseline(
            triage_pending=True,
        ))
        self.assertEqual(result.status, "FIXED_UNVERIFIED")

    def test_15_required_scope_empty_is_not_full_coverage(self):
        result = assess_remediation(retest_baseline(
            expected_paths=frozenset(),
            tested_paths=frozenset(),
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")

    def test_16_missing_root_cause_id_rejected(self):
        result = assess_remediation(retest_baseline(
            root_cause_id="",
        ))
        self.assertEqual(result.status, "INVALID_RECORD")

    def test_17_risk_still_observed_with_parser_error(self):
        result = assess_remediation(retest_baseline(
            scanner_report_valid=False,
            blocking_behavior_observed=True,
        ))
        self.assertEqual(result.status, "REOPEN_OR_REMEDIATE")
        self.assertIn("REPORT_INVALID", result.reasons)

    def test_18_multiple_missing_evidence_keeps_reasons(self):
        result = assess_remediation(retest_baseline(
            tested_paths=frozenset({"REST_GET"}),
            identity_valid=False,
            reviewer_approved=False,
        ))
        self.assertEqual(result.status, "RETEST_INCOMPLETE")
        for reason in (
            "ENTRYPOINT_COVERAGE_GAP",
            "AUTH_UNVERIFIED",
            "REVIEWER_APPROVAL_MISSING",
        ):
            self.assertIn(reason, result.reasons)


if __name__ == "__main__":
    unittest.main()
```

Người học *có thể* sao chép hai file vào một thư mục riêng rồi chạy nếu được phép:

```bash
python -m unittest -v test_remediation_gate
```

**Dự kiến:** 18 test methods mô tả positive/negative/missing-evidence conditions; **chưa chạy nên không tuyên bố đã PASS**. Các status/rules đều là **hợp đồng đào tạo**, không phải chính sách release mặc định.

### 27.1. Giới hạn của gate mẫu

Hàm `assess_remediation` chưa tự biết:
- Có thực sự chạy scan qua API không.
- User/tenant fixture có đúng không.
- `tested_paths` có bị forged hay không.
- File report có hash/attestation hợp lệ hay không.
- Async worker có truy cập bypass không.
- Findings có tác động pháp lý/kinh doanh gì.
- Accepted-risk approvals/expiry.
- Positive/negative controls có đúng business oracle không.

Những điều đó đòi tích hợp với **trusted CI/registry/test runner** và review độc lập. Mục tiêu của lab là **tư duy về bằng chứng**, không xây production gate từ một số boolean tự khai.

## 28. CI/CD: thiết kế cổng không đóng finding theo “alert count = 0”

Một release gate cần kiểm tối thiểu:

**A. Scanner execution/integrity**
- Semgrep/CodeQL/ZAP jobs được kích hoạt theo policy bắt buộc.
- Đúng source commit/image digest và scanner/policy version.
- Tool hoàn tất hoặc biết chính xác lỗi/timeout.
- Source modules, query suites và DAST required operations được bao phủ.
- Report schema, pagination, parser và ingestion hợp lệ.

**B. Authentication/coverage cho DAST**
- Đúng account/role/tenant synthetic.
- Positive own-object control thành công.
- Negative cross-object controls thực sự đến handler.
- Session còn valid trong các checkpoints.
- Những paths mới sau fix đã nằm trong approved scope.
- Export/GraphQL/history và async jobs có verification thay thế khi không phù hợp active DAST.

**C. Security/remediation decision**
- Finding đã xác minh có root-cause ID.
- Fix được review ở đúng authorization boundary.
- Unit/integration/regression tests chứng minh chính sách trên mọi affected path.
- Không có blocking confirmed findings chưa xử lý.
- Accepted risks có approval, scope và expiry; không giả FIXED.
- Reviewer sign-off độc lập khi policy yêu cầu.

**D. Governance/safety**
- Scanner có quyền quét staging.
- Không gửi traffic ngoài scope hoặc vượt request budget.
- Chỉ dùng synthetic data và fake integrations.
- Cleanup/credential revocation có evidence.
- Unknown/partial không tự chuyển PASS.

### 28.1. Hai trục độc lập của cổng

| Scan integrity | Root cause status | Release verdict gợi ý |
| --- | --- | --- |
| VERIFIED | VERIFIED_REMEDIATED, không blocking issue | PASS_WITH_VERIFIED_SCOPE |
| VERIFIED | CONFIRMED_OPEN | BLOCK_FINDINGS |
| VERIFIED | FIXED_UNVERIFIED | RETEST_OR_REVIEW |
| INCOMPLETE | Không còn alert | BLOCK_INCOMPLETE |
| AUTH_COVERAGE_GAP | Không còn alert | BLOCK_AUTH_COVERAGE |
| REPORT_INVALID | Không còn alert | BLOCK_INVALID_REPORT |
| TARGET_MISMATCH | Dù tests có pass | BLOCK_TARGET_MISMATCH |
| VERIFIED | ACCEPTED_RISK hợp lệ | CONDITIONAL_DECISION theo policy |
| VERIFIED | TRIAGE_PENDING nghiêm trọng | TRIAGE_PENDING |
| SAFETY_BREACH | Bất kỳ | SAFETY_INCIDENT_STOP |

Mục đích của hai trục là tránh hai kiểu sai:
- Một scan hoàn tất phát hiện High nên bị xem là scanner crash.
- Một scan không kiểm đủ, 0 High nên được cho release PASS.

### 28.2. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Build đã chốt identity + required scans"] --> B{"Scan execution/report/provenance hợp lệ?"}
    B -- "Không" --> X["BLOCK_INCOMPLETE / TARGET_MISMATCH"]
    B -- "Có" --> C{"DAST identity và required entrypoints đủ?"}
    C -- "Không" --> Y["BLOCK_AUTH_COVERAGE"]
    C -- "Có" --> D{"Root cause + regression evidence đầy đủ?"}
    D -- "Không" --> Z["FIXED_UNVERIFIED / RETEST_INCOMPLETE"]
    D -- "Có" --> E{"Còn blocking finding hoặc pending triage?"}
    E -- "Có" --> F["BLOCK_FINDINGS / TRIAGE_PENDING"]
    E -- "Không" --> G{"Safety + cleanup + policy đạt?"}
    G -- "Không" --> H["STOP / BLOCK"]
    G -- "Có" --> I["PASS_WITH_VERIFIED_SCOPE"]
```

Đây là flow nội bộ minh họa, không phải pipeline của bất kỳ vendor nào. Các nhánh safety nghiêm trọng trong thực tế phải được theo dõi **độc lập và ưu tiên xử lý ngay**, dù flowchart trình bày chúng cuối để dễ đọc.

## 29. CI contract minh họa để kiểm root-cause remediation

```yaml
# Internal educational contract: NOT a GitHub Actions/GitLab/ZAP schema.
release_security_gate:
  service: synthetic-orders-api
  build_identity:
    commit: "from-trusted-ci"
    image_digest: "from-deployment-controller"
    changed_areas: ["orders-service", "orders-rest", "orders-export"]

  source_scans:
    semgrep:
      required: true
      required_rules_revision: "approved-sast-policy"
      verify_scanned_files: true
      verify_report: true
    codeql:
      required: true
      expected_modules: ["orders-core", "orders-export", "graphql"]
      query_suite_revision: "approved-query-policy"
      verify_extraction_and_sarif: true

  authenticated_dast:
    zap:
      required: true
      environment: "isolated-staging"
      policy_revision: "approved-dast-policy"
      test_accounts: ["buyer-a-fixture", "buyer-b-fixture"]
      test_objects: ["A1", "B2", "C3"]
      required_entrypoints:
        - "REST_GET"
        - "REST_EXPORT"
        - "GRAPHQL"
        - "HISTORY"
      require_identity_probe: true
      require_positive_and_negative_controls: true
      require_reached_and_tested_evidence: true

  remediation:
    root_cause_id: "RC-ORD-001"
    source_invariant_review: "required"
    fix_commit_provenance: "required"
    reviewer_approval: "required"
    missing_retest: "BLOCK"
    alert_disappeared: "OBSERVATION_ONLY"

  report:
    schema_validation: "required"
    full_ingestion: "required"
    no_fallback_to_old_report: true
    unknown_findings: "BLOCK_OR_REVIEW"

  safety:
    account_scope: "synthetic-only"
    out_of_scope_traffic: "STOP"
    scanner_stop_verified: true
    credential_cleanup_verified: true

  decision:
    output: "independent-scan-and-root-cause-verdicts"
    pass_condition: "all-required-evidence-verified"
```

Các giá trị `true`/`required` là **yêu cầu** chứ không phải xác nhận đã thực hiện. Runner thật cần đọc các nguồn đáng tin và kiểm kết quả trước khi phát hành. Nếu PR có thể sửa file YAML này hoặc giá trị `reviewer_approval` mà không qua approval, cổng không bảo đảm integrity.

### 29.1. Không dùng “best effort scanner” như pass condition

Một số workflows cho phép scanner nonzero exit nhưng vẫn chạy bước tải artifacts/logs. Điều đó hữu ích cho điều tra, song quyết định cuối phải dùng **scanner outcome thực**, không dùng trạng thái “upload artifacts succeeded” như một dấu hiệu scan pass.

### 29.2. Bản vá có thể yêu cầu full regression dù scan PR chỉ kiểm changed files

SAST incremental scan trên changed files có thể nhanh, nhưng root cause ở **shared service** có thể ảnh hưởng cả controllers không đổi. Có thể yêu cầu:
- PR gate: changed-files + targeted query + business regression.
- Release/nightly gate: full-scope SAST/DAST hoặc test suite tương đương.
- On-demand: full retest khi root cause là lỗi cross-cutting.

Cần ghi rõ chế độ nào đáp ứng policy nào; **không tuyên bố changed-files scan đại diện mọi đường data flow**.

## 30. Report provenance: scan sạch phải là scan của đúng bản vá

Khi chuẩn bị retest, giữ bốn identifiers tách biệt:
- **Code identity:** commit SHA/branch được build.
- **Runtime identity:** immutable container image digest và config/feature flags.
- **Scan identity:** scan job/run/attempt ID, policy/ruleset versions.
- **Finding/root-cause identity:** vulnerability/root cause và affected paths.

Một lỗi phổ biến:

1. Developer sửa `OrderService` ở commit B.
2. CI upload report của ZAP run A (image cũ), hoặc scan B chạy staging vẫn deploy image A.
3. Parser thấy zero alerts do scope khác.
4. Ticket `RC-ORD-001` bị đóng.

**Cần đối chiếu image/commit/scope/run bằng nguồn deployment và scanner đáng tin**, không dựa tên artifact `latest-report.json`. Nếu runtime config hoặc feature flags thay, cùng source commit cũng chưa đủ khẳng định môi trường tương đương.

### 30.1. Report mẫu sau retest

```yaml
# Internal decision record, synthetic. Not generated by a real scanner.
root_cause_retest:
  case_id: "RC-ORD-001"
  service: "synthetic-orders-api"
  status: "RETEST_INCOMPLETE"
  requested_result: "verify-object-authorization-invariant"

  artifact:
    source_commit: "fix-order-authz"
    image_digest: "sha256:synthetic-v2"
    image_identity_source: "trusted-deployment-controller"
    staging_config_revision: "synthetic-config-v3"

  scan:
    semgrep_rules_rev: "rules-v5"
    codeql_query_rev: "queries-v4"
    zap_context_rev: "context-v2"
    scanner_run_id: "synthetic-retest-001"
    terminal_complete: true
    report_valid: true
    auth_context_valid: true

  required_coverage:
    expected: [REST_GET, REST_EXPORT, GRAPHQL, HISTORY]
    tested: [REST_GET]
    missing: [REST_EXPORT, GRAPHQL, HISTORY]

  observations:
    rest_get_other_order: "DENIED"
    rest_export_other_order: "NOT_TESTED"
    graphql_other_order: "NOT_TESTED"
    history_other_order: "NOT_TESTED"
    alert_count: 0

  remediation:
    root_cause_reviewed: false
    reviewer: "PENDING"
    confirmed_blocking: null

  conclusion:
    verified_remediated: false
    reason: "Coverage incomplete; zero alerts is insufficient"
```

**Không sửa `status` của case thành VERIFIED khi không có evidence các paths còn thiếu.** Đây là mẫu record chưa được chạy, không phải kết quả sản phẩm.

## 31. Phân biệt source-side “fix” với runtime-side “fix”

| Thay đổi | SAST có thể quan sát | DAST có thể quan sát | Cần đối chiếu |
| --- | --- | --- | --- |
| Thêm scoped repository query | Source/call-site và data flow | A→B2 denied | Mọi callers dùng cùng service? |
| Guard ở GET controller | Rule không báo tại GET | GET denied | Export/GraphQL còn vulnerable? |
| Đổi route/path | Rule ID có thể đổi | Old path 404 | New path đã scan chưa? |
| Bật proxy deny rule | Source Java không đổi | Runtime denied | Config prod/staging parity, bypass paths? |
| Tắt feature flag | Source vẫn có path | DAST không reached | Khi bật lại có guard? |
| Sửa cookie/SSO | Static có thể ít thay | DAST auth ổn hơn | Auth coverage tăng có làm alerts khác? |
| Suppress scanner rule | Alert biến mất | Runtime behavior không đổi | Exception/expiry, never call remediated |
| Refactor helper names | Pattern-based SAST có thể không match | Runtime có thể không đổi | Taint/call graph/behavior |
| Cache fix | SAST check ở source có thể bỏ qua proxy cache | Runtime data leak dừng | Cache key/invalidations |
| Async worker check | Graphical/source paths có thể khác | DAST request chỉ tạo job | Worker access/side effects cần kiểm |

Không có một tool duy nhất quyết định mọi hàng. Kết hợp static context, runtime evidence và policy ownership oracle.

## 32. Tình huống A–F: bản sửa chỉ làm mất cảnh báo

### A. Đổi tên method làm Semgrep không match

Developer đổi `findById` thành `findOneById` nhưng query vẫn unscoped. Semgrep pattern rule không còn bắt.

**Phản ứng đúng:** kiểm call sites, query semantics, ruleset scope, service authorization và tests; không coi rule silence là fix.

### B. CodeQL database bị thiếu module export

Sau refactor, build script không compile `orders-export` trong extraction mode. CodeQL report không còn path nguy hiểm từ export.

**Phản ứng đúng:** kiểm database/module inventory và extractor warnings, fix build/capture, rerun; coi report hiện tại là `PARTIAL_COVERAGE`.

### C. ZAP login hết hạn khiến alert biến mất

Scanner chạy xong nhưng `/api/orders/*` redirect login. Báo cáo có 0 high alerts.

**Phản ứng đúng:** identity/positive-control probe trước–giữa–sau scan, kiểm role/tenant, đánh dấu `AUTH_COVERAGE_GAP` và rerun.

### D. Chặn URL cũ, đường v2 còn lộ

`GET /api/orders/{id}` trả 404; frontend gọi `GET /api/v2/orders/{id}` chưa nằm trong crawler/scan API spec.

**Phản ứng đúng:** cập nhật route inventory, test cả v2, bỏ stale report giả sạch.

### E. Ẩn nút export nhưng server vẫn phục vụ URL

UI không hiển thị Export cho buyer A nhưng API vẫn nhận authenticated request và sinh file chứa B2.

**Phản ứng đúng:** backend authorization + controlled request test bằng synthetic object. UI là UX, không phải boundary.

### F. Controller deny-all

Sau “fix”, A→A1 và A→B2 đều 403. Negative test A→B2 đạt nhưng positive A→A1 thất bại.

**Phản ứng đúng:** test không đủ; sửa policy để người hợp lệ vẫn dùng được chức năng, rồi retest positive/negative.

## 33. Tình huống G–L: root cause còn ở đường nghiệp vụ khác

### G. GraphQL resolver gọi repository raw

REST service đã có guard, nhưng resolver import trực tiếp `OrderRepository`. Không có ZAP alert trên REST GET.

**Phản ứng đúng:** đưa resolver qua authorized service, test `order(id:)` với A1/B2, cân nhắc batching/aliases và query limits riêng.

### H. Export worker dùng quyền hệ thống

API nhận yêu cầu export hợp lệ rồi queue chứa orderId tùy người dùng. Worker chạy với service account và gọi `findById`; user có thể nhận file của object khác nếu thiếu binding.

**Phản ứng đúng:** ràng actor, tenant, action và thời điểm authorization; re-authorize tại execution hoặc cơ chế policy snapshot đáng tin có expiry. Dùng fake queue và synthetic file.

### I. Cache key thiếu authorization context

Một cache lưu `orderId → serializedOrder`. Guard chạy trước khi cache lookup trong một path, nhưng path khác trả trực tiếp cache entry B2.

**Phản ứng đúng:** kiểm cache scoping, authorization trước response, test A/B và invalidate/retag cache khi policy thay.

### J. Search API lọc tenant nhưng không lọc owner

`GET /api/orders/search` trả order của buyer C cùng tenant A dù buyer A không có quyền.

**Phản ứng đúng:** thêm same-tenant other-owner test, không chỉ cross-tenant test; sửa scoped query theo action/owner.

### K. History endpoint chỉ check order tồn tại

`GET /api/orders/{id}/history` dùng audit table với key orderId, trả lịch sử B2 dù GET order đã an toàn.

**Phản ứng đúng:** authorization của parent resource trước khi lấy history; kiểm log và data minimization.

### L. Bulk API kiểm chỉ object đầu tiên

`POST /api/orders/bulk/export` nhận danh sách [A1, B2], service chỉ kiểm A1 rồi xuất cả hai.

**Phản ứng đúng:** per-object authorization hoặc query scoped cho toàn bộ batch; test mixed-owned list và invalid-element behavior bằng fake data.

## 34. Tình huống M–R: vận hành, quản trị và dữ liệu kiểm thiếu

### M. Scanner report parser trả mảng rỗng khi lỗi

Adapter parse native format mới không thành công, nhưng wrapper dùng `except: return []`.

**Phản ứng đúng:** `INVALID_REPORT`, không coi là 0 issues, giữ raw report và contract tests.

### N. Accepted risk bị ghi nhầm false positive

Một lỗ hổng thật chưa thể sửa được risk owner duyệt có hạn; đội đổi sang FP để dashboard sạch.

**Phản ứng đúng:** giữ root cause `CONFIRMED` + `ACCEPTED_RISK` với scope/expiry, không gọi remediated.

### O. Report từ build cũ làm retest xanh

Scanner report `run-202` ứng với image X, pipeline hiện deploy image Y.

**Phản ứng đúng:** `TARGET_MISMATCH`, kiểm digest/scan ID và rerun đúng image.

### P. Scanner bị WAF/chặn User-Agent

DAST requests nhận generic 403, trong khi requests thường bằng buyer A vẫn đi tới vulnerable handler.

**Phản ứng đúng:** không kết luận authz fixed; kiểm handler reachability và stage environment, thảo luận policy WAF với owner. Không bypass trái phép trên production.

### Q. Feature flag tắt riêng staging

Staging không còn route export, production vẫn bật; DAST trả 404.

**Phản ứng đúng:** ghi scope limitation, test source/config và test trên safe env có feature bật; không tuyên bố production path đã được kiểm.

### R. Suppression không hết hạn

Rule phát hiện lỗ hổng vẫn đúng nhưng được suppress sau khi developer viết “fixed”; suppression tồn tại vĩnh viễn.

**Phản ứng đúng:** reviewed suppression có owner/rationale/expiry và evidence; policy tránh self-approval, mở lại khi điều kiện thay.

### 34.1. Một ma trận phân loại nhanh

| Case | Tín hiệu sai | Phân loại đúng |
| --- | --- | --- |
| A, B | SAST alert biến mất | Rule/extraction coverage gap |
| C, P | DAST alert biến mất | Auth/handler coverage gap |
| D, Q | Path không quét | Scope/feature gap |
| E, F | UI hoặc deny-all | Authorization verification gap |
| G–L | Một entrypoint được sửa | Root cause OPEN ở paths khác |
| M, O | Report 0/sạch | Invalid report/target |
| N, R | Policy che finding | Accepted-risk/suppression governance |

**Nguyên tắc chung:** Có thể giữ evidence của finding thật dù scanner mới không đầy đủ; không được tự đóng root cause khi chưa có đầy đủ chứng cứ.

## 35. Thước đo hiệu quả: cảnh báo giảm không bằng rủi ro giảm

Cần theo dõi nhiều metric song song thay vì chỉ `HighAlertCount`:

| Metric | Câu hỏi | Cách đọc đúng |
| --- | --- | --- |
| Raw alerts | Scanner phát bao nhiêu alert? | Chỉ là đầu vào triage |
| Confirmed unique root causes | Bao nhiêu nguyên nhân đã xác minh? | Không cộng duplicate tool IDs |
| Verified remediated roots | Bao nhiêu root causes có retest đủ? | Đo remediation thực |
| Fixed-unverified backlog | Bao nhiêu fix chưa xác minh? | Không gọi “đã đóng” |
| Retest coverage | Bao nhiêu required entrypoints tested? | Có mẫu số rõ |
| Auth healthcheck validity | Scanner có vào đúng role/tenant không? | HTTP 200 không đủ |
| Scanner execution integrity | Tool/report có hoàn tất đúng không? | Timeout/parser lỗi → unknown |
| Suppression count | Có bao nhiêu finding bị che? | Rà reason/expiry/approval |
| Change in required scope | Phạm vi trước/sau thay đổi ra sao? | Tránh alert delta bị lệch |
| Regression recurrence | Root cause nào xuất hiện lại? | Đo hiệu quả phòng ngừa |

### 35.1. Một ví dụ số học

Trước sửa:
- 5 alerts từ ZAP, 2 từ SAST.
- Sau dedup: 3 unique confirmed root causes.
- 10/10 required operations đã tested.

Sau quick fix:
- 0 alerts hiển thị.
- 4/10 required operations tested (những entrypoints còn lại bị exclude).
- Chỉ 1/3 root causes có verified remediation evidence.
- 2/3 root causes vẫn OPEN/UNKNOWN.

**Kết luận:** `alert_count=0` nhưng `verified_remediation_rate=1/3≈33,3%` trong cohort ba root causes đã xác minh ban đầu. Không tuyên bố 100% fixed.

### 35.2. Phân biệt coverage của code và runtime

Một service có thể đạt 100% **unit test coverage** trên dòng code nhưng không chứng minh object-policy correctness. Một DAST scanner có thể reached 100% **URLs** nhưng chỉ authenticated được role admin hoặc chưa test nhiều HTTP methods. Phải định nghĩa coverage theo:
- Files/modules/rules/query suites (SAST).
- Required operation–role–tenant–object cases (DAST/API).
- Root cause invariants và positive/negative controls (regression).

Không so hai mẫu số khác nhau rồi cộng tỷ lệ vào một “điểm security”.

## 36. Một release decision walkthrough có dữ liệu đối lập

Giả sử fix commit `fix-order-authz-02` đã deploy vào `synthetic-image-v2`:

**Bằng chứng hiện có**
- Semgrep: không còn alert cũ.
- CodeQL: report sạch, nhưng database không có `orders-export`.
- ZAP: scanner terminal completed, nhưng chỉ discovered REST GET, chưa GraphQL/export.
- REST GET: A→A1 allowed; A→B2 denied.
- REST EXPORT: A→B2 chưa được retest.
- Reviewer: chưa ký xác nhận root cause.
- Policy: required entrypoints là GET, export, GraphQL, history.

### 36.1. Từng lớp ra quyết định

| Lớp | Đánh giá | Lý do |
| --- | --- | --- |
| Build provenance | PASS cho target V2 | Digest đã đối chiếu |
| Semgrep completeness | Cần xem scanned file/rule inventory | 0 alert chưa đủ |
| CodeQL source coverage | FAIL/INCOMPLETE | Export module bị thiếu |
| ZAP execution | COMPLETE | Tool kết thúc |
| ZAP authenticated coverage | INCOMPLETE | Export/GraphQL/history chưa tested |
| REST GET regression | PASS trong scope | A→A1 allow, A→B2 deny |
| Root-cause remediation | FIXED_UNVERIFIED | Không có cross-entrypoint evidence |
| Finding gate | Chưa quyết | Đang tồn tại coverage gaps |
| Release gate | **BLOCK_INCOMPLETE** | Bằng chứng bắt buộc chưa đủ |

Không nên đặt `FIXED` chỉ vì developer đã sửa một đường. Cần hoàn tất CodeQL extraction, bổ sung DAST/API tests cho các paths, review source invariant và retest trên đúng image.

### 36.2. Khi nào chuyển trạng thái?

Sau khi:
- CodeQL capture toàn bộ modules.
- Semgrep/CodeQL policy/rules được verify.
- Các paths required được tested.
- Identity và positive/negative controls đều đúng.
- Export/GraphQL/history không lộ B2.
- Không có confirmed blocking issue.
- Reviewer xác nhận data/service invariant.

Lúc đó có thể đặt `VERIFIED_REMEDIATED` **cho root cause trong phạm vi được định nghĩa**. Vẫn cần giám sát regression khi thêm routes/jobs/policy mới.

## 37. Mẫu báo cáo RCA và bản vá có thể bàn giao

```yaml
# Internal educational RCA report. Synthetic fields only.
case:
  id: "RC-ORD-001"
  chapter: "Tình huống thực tế"
  title: "Bản sửa làm hết cảnh báo nhưng vẫn còn nguyên nhân gốc"
  service: "synthetic-orders-api"
  weakness: "object-level authorization inconsistency"
  status: "FIXED_UNVERIFIED"

  first_observation:
    origin: "authorized-api-regression-and-dast-evidence"
    path: "REST_GET"
    role: "buyer-a-test"
    object: "synthetic-B2"
    expected: "DENY"
    observed_before_fix: "DATA_RETURNED"

  root_cause:
    description: "Callers use unscoped OrderService.loadById"
    trust_boundary: "actor/tenant ownership at data access"
    affected_paths:
      - REST_GET
      - REST_EXPORT
      - GRAPHQL
      - HISTORY
      - ASYNC_EXPORT_REVIEW_REQUIRED

  fix:
    source_commit: "fix-order-authz-v2"
    image_digest: "sha256:synthetic-image-v2"
    strategy: "shared-authorized-service-and-scoped-queries"
    known_limitations:
      - "support/admin rules require dedicated policy"
      - "async export worker requires explicit actor binding"

  verification:
    source_code_review: "PENDING"
    semgrep_ruleset_verified: true
    codeql_module_extraction_verified: false
    dast_auth_healthcheck: "VALID_FOR_TESTED_PATHS"
    runtime_report_valid: true
    expected_entrypoints: 4
    tested_entrypoints: 1
    positive_controls_pass: true
    negative_controls_pass: "REST_GET_ONLY"
    original_alert_visible: false

  triage:
    verified_remediated: false
    open_questions:
      - "Can export/GraphQL/history expose another user's order?"
      - "Is async export authorized when worker executes?"
    confirmed_blocking_count: null
    approved_risk_exceptions: []

  decision:
    release_gate: "BLOCK_INCOMPLETE"
    reviewer: "PENDING"
    remediation_owner: "orders-team"
    next_actions:
      - "complete-source-and-caller-audit"
      - "repair-codeql-extraction"
      - "retest-all-required-entrypoints"
      - "review-scoped-authority-and-async-worker"
      - "obtain-appsec-review"
```

Mẫu này để người học tập viết báo cáo, **không phải file kết quả quét thật**. Giá trị `true` cần có evidence trong vận hành thực. Giữ nhận định rõ ràng: **cảnh báo đã biến mất nhưng root cause chưa verified**.

### 37.1. Báo cáo cho hai đối tượng

**Người quản lý/release owner** cần:
- Root cause đang mở hay đã verified?
- Có user/tenant nào có nguy cơ?
- Những paths nào chưa kiểm?
- Có rủi ro release cần quyết định và deadline?
- Ai chịu trách nhiệm và có exception được duyệt không?

**Developer/AppSec** cần:
- Source call sites và trust boundary.
- Positive/negative test matrix.
- Scanner versions/ruleset/scope.
- Redacted HTTP/source evidence.
- Fix commit, deployment digest.
- Retest conditions, errors và reviewer decision.

Không gửi raw cookies, tokens, PII hoặc data thật vào ticket công khai.

## 38. Runbook khi phát hiện cảnh báo biến mất bất thường

1. **Giữ nguyên lịch sử:** lưu old/new findings và report IDs, không xóa source evidence.
2. **Định danh artifact:** source commit, image digest, feature flags, environment.
3. **Kiểm scanner:** version, ruleset, query suites, errors, skips, timeouts, report parser.
4. **Kiểm DAST auth:** identity principal/role/tenant, positive own-object control.
5. **Kiểm scope:** expected vs reached vs tested operations/files/modules.
6. **Kiểm code change:** bug invariant được sửa hay chỉ đổi route/helper/report?
7. **Lập call-site inventory:** REST, GraphQL, export, history, worker, cache.
8. **Tạo negative+positive regression tests:** A→A1, A→B2, C→A1, B→B2.
9. **Xác minh dữ liệu và side effects:** không lộ B2, không tạo export ngoài quyền.
10. **Phân loại:** FP, accepted risk, fixed-unverified, retest-incomplete, verified-remediated, reopened.
11. **Sửa root cause và retest:** ưu tiên service/query boundary, policy role rõ.
12. **Đánh giá gate:** scanner integrity, coverage, findings và cleanup độc lập.
13. **Phê duyệt:** reviewer độc lập trước khi đóng root cause.
14. **Đặt regression triggers:** khi thêm endpoint, sửa role policy, thay scanner/ruleset, đổi feature flag.

### 38.1. Dừng khẩn nếu phát hiện lộ dữ liệu thật

Nếu trong quá trình được phép kiểm mà vô tình thấy dữ liệu thuộc tenant/user thật ngoài scope:
- Dừng thao tác và không tải thêm dữ liệu.
- Hạn chế/phân quyền evidence.
- Thông báo AppSec/incident response theo chính sách tổ chức.
- Không đăng payload hoặc dữ liệu cá nhân vào issue công khai.
- Tiếp tục xác minh bằng **synthetic fixtures** hoặc test được phê duyệt.

Nguyên tắc này bảo vệ người dùng và bảo toàn bằng chứng hơn việc “chứng minh exploit” bằng cách khai thác sâu thêm.

## 39. Bài tập tự luyện: tìm root cause trong một PR giả

Một PR của `orders-api` gồm:
- Đổi `GET /api/orders/{id}` thành `GET /api/v2/orders/{id}`.
- Thêm `if (order.ownerId == user.id)` trong REST GET.
- Gỡ scanner ignore rule cũ nhưng thêm ignore mới cho `/api/orders/export`.
- Không sửa `OrderService.loadById`.
- Không có integration test trên GraphQL.
- CI Semgrep chạy only changed files.
- CodeQL bị timeout ở build stage.
- ZAP report 0 High nhưng session login hết hạn giữa scan.
- Ticket `RC-ORD-001` được đề nghị đóng vì “scan clean”.

### 39.1. Yêu cầu người học

1. Đếm **ít nhất bốn lý do** tại sao kết luận “fixed” chưa đáng tin.
2. Chỉ ra nguyên nhân gốc và những bản vá chỉ xử lý triệu chứng.
3. Lập bảng những entrypoints chưa được kiểm.
4. Viết positive/negative oracle với A1/B2/C3.
5. Định nghĩa trạng thái CodeQL và ZAP đúng.
6. Tách scanner failures khỏi security findings.
7. Đề xuất refactor service/repository.
8. Mô tả checklist retest và report provenance.
9. Chọn gate verdict phù hợp và owner hành động.
10. Nêu một cách kiểm chứng fix mà không truy cập production.

### 39.2. Đáp án định hướng

- Có những vấn đề độc lập: đổi route, guard cục bộ, export bị ignore, shared service unscoped, GraphQL thiếu test, SAST changed-only, CodeQL timeout, ZAP mất session.
- Root cause: không enforce actor/tenant object authorization ở data access boundary.
- Semgrep scan ít code hơn và CodeQL không complete; không kết luận full-source clean.
- ZAP auth bị mất; 0 High không phải verified DAST.
- Cần test mọi REST/export/GraphQL/history/worker paths với policy và synthetic A1/B2/C3.
- Fix ở `AuthorizedOrderService`/scoped query và kiểm mọi caller; support/admin policy riêng.
- Gate `BLOCK_INCOMPLETE`, root cause `FIXED_UNVERIFIED` hoặc `OPEN` nếu có evidence lỗi còn.
- Owner: service team sửa code, AppSec review findings/role policy, platform fix scanner pipeline, risk owner duyệt exception (nếu có).
- Dùng offline unit/model tests và isolated staging synthetic API regression thay vì thử dữ liệu thật.

**Không có một số lần quét “đủ an toàn” nếu những tests cần thiết chưa đến đúng handler.**

## 40. Checklist kiểm bản sửa có thực sự chạm root cause

### A. Triage và root cause

- [ ] Đã lưu original finding/evidence và scanner/source ID.
- [ ] Root cause mô tả được dưới dạng invariant có thể kiểm.
- [ ] Phân biệt affected entrypoint với shared service/query boundary.
- [ ] Không coi alert disappearance là root-cause proof.
- [ ] Không tự biến accepted risk thành false positive.
- [ ] Có mapping giữa nhiều tool findings và unique root cause.
- [ ] Có owner, impact, priority và thời hạn rõ.

### B. Code và architecture

- [ ] Có inventory REST, GraphQL, export, history, workers, cache.
- [ ] Không có unscoped raw lookup ở data path nhạy cảm.
- [ ] Actor/tenant đến từ trusted server context.
- [ ] Không tin owner/tenant từ client header/query.
- [ ] Policy buyer, support, admin có đặc tả riêng.
- [ ] Dữ liệu/side effect không phát trước authorization.
- [ ] Query/data access constraint được áp dụng đúng action.
- [ ] Cache/async/background jobs không bypass guard.
- [ ] Refactor có tests bảo vệ future call sites.

### C. Regression và DAST

- [ ] A→A1 allowed và trả đúng synthetic fixture.
- [ ] B→B2 allowed.
- [ ] A→B2 denied, không lộ data/side effects.
- [ ] C→A1 denied nếu same-tenant owner policy.
- [ ] Anonymous không xem được private objects.
- [ ] Mọi required operation-role pairs reached/tested.
- [ ] ZAP session đúng identity/role/tenant và còn valid.
- [ ] Không chấp nhận deny-all/CSRF 403 giả thành pass.
- [ ] Không lấy HTTP 200 hoặc ZAP zero alerts làm oracle duy nhất.
- [ ] Timeout/partial/missing paths không thành VERIFIED.

### D. SAST/CI/report

- [ ] Semgrep rules/coverage và skipped files được đối chiếu.
- [ ] CodeQL database extraction có đủ modules.
- [ ] Query suites/ruleset versions khớp approved policy.
- [ ] Native reports parse đầy đủ, không fallback `[]` khi lỗi.
- [ ] Không reuse report thuộc build/run cũ.
- [ ] Fix commit/image digest/feature config được lưu.
- [ ] Scanner execution và finding gate độc lập.
- [ ] Root-cause reviewer sign-off có evidence.
- [ ] Suppression/exceptions có quyền duyệt và expiry.
- [ ] Gate fail-closed với UNKNOWN/INCOMPLETE.

### E. Kết thúc và bàn giao

- [ ] Findings từ partial scan không bị xóa.
- [ ] `FIXED_UNVERIFIED` chưa bị báo như `VERIFIED_REMEDIATED`.
- [ ] Đã ghi các giả định và paths chưa kiểm.
- [ ] Có runbook xử lý khi scanner mất session hoặc out-of-scope.
- [ ] Scan accounts/data giả được cleanup và revoked.
- [ ] Các kết quả lab chưa chạy không bị báo đã PASS.
- [ ] Có trigger đánh giá lại khi route/policy/scanner đổi.

## 41. Câu hỏi tự kiểm cuối bài

1. Vì sao ZAP zero alerts không tự chứng minh BOLA đã được sửa?
2. Khác nhau thế nào giữa entrypoint và root cause?
3. Thêm owner guard ở GET controller có thể để lại lỗ hổng nào?
4. Vì sao test A→B2 bị deny chưa đủ nếu A→A1 cũng bị deny?
5. Khi buyer A và C cùng tenant, điều kiện nào vẫn cần kiểm?
6. GraphQL resolver có thể bypass REST controller bằng cách nào?
7. Export worker xử lý sau request cần kiểm quyền lúc nào?
8. Semgrep rule không còn match có thể do nguyên nhân gì ngoài remediation?
9. CodeQL “0 findings” với thiếu module có đáng tin không?
10. ZAP scan đã completed nhưng session expired có thể kết luận gì?
11. Tại sao một report thuộc image cũ không thể dùng cho release mới?
12. Tại sao accepted risk không đồng nghĩa false positive?
13. Khi root cause thật đã sửa nhưng old alert vẫn hiện, cần làm gì?
14. Những positive/negative controls nào cần cho buyer A/B?
15. Khi nào có thể đặt `FIXED_UNVERIFIED`?
16. Khi nào mới đủ căn cứ `VERIFIED_REMEDIATED`?
17. Có thể có scan verified nhưng finding gate BLOCK không?
18. Vì sao retry scan không thay thế phân tích nguyên nhân gốc?
19. Một bản vá chỉ frontend có thể được xem là security fix không?
20. Vì sao không nên lấy changed-files scan làm full-scope proof?
21. Bản vá service/query layer còn có thể bỏ sót cache/async nào?
22. Kết quả test offline chứng minh được và chưa chứng minh được gì?
23. Khi parser report lỗi, outcome phải là gì?
24. Vì sao cần lưu affected entrypoints và root-cause ID riêng?
25. Nếu phát hiện data thật ngoài scope, nên làm gì?

### 41.1. Đáp án ngắn

1. Có thể auth/scope/rules/report lỗi hoặc thiếu business oracle.
2. Entrypoint là đường thấy triệu chứng; root cause là control failure chung.
3. Export/GraphQL/history/worker có thể bypass.
4. Deny-all/CSRF/session fail không chứng minh policy đúng.
5. Owner identity và delegated-sharing policy, không chỉ tenant.
6. Gọi repository/raw service không dùng authorized guard.
7. Theo policy action-time hoặc trusted snapshot có expiry và recheck.
8. Rename, rules disabled, ignore/skipped files, wrapper/call-site đổi.
9. Không, source coverage incomplete.
10. `AUTH_COVERAGE_GAP` và retest incomplete.
11. Artifact/config khác, provenance không phù hợp.
12. Accepted risk vẫn là lỗi thật có approval và expiry.
13. Kiểm historical/stale finding, report và retest đúng scope.
14. A→A1, B→B2 allow; A→B2, B→A1 deny.
15. Có fix nhưng thiếu required verification/reviewer.
16. Có invariant review, đầy đủ paths/tests/provenance, reviewer sign-off.
17. Có, scan có issue thật cần chặn release.
18. Retry không chứng minh các call sites khác đã sửa.
19. Không nếu API vẫn bỏ qua object authz.
20. Chưa phân tích các paths có sẵn không đổi nhưng bị ảnh hưởng.
21. Cache key không scoping, worker dùng service account và raw lookup.
22. Chứng minh mô hình oracle; chưa chứng minh runtime hay scanner thật.
23. `INVALID_REPORT`/`RETEST_INCOMPLETE`, không 0 alerts.
24. Một root cause có nhiều sources và bề mặt; cần retest từng path.
25. Dừng, hạn chế truy cập bằng chứng và báo sự cố theo policy.

## 42. Tổng kết: “Không còn phát hiện” chưa chắc “đã sửa”

- **Alert disappearance chỉ là một quan sát**, không phải bằng chứng tự thân cho security remediation.
- **Root cause phải được phát biểu thành một invariant**: trong ví dụ, mọi đường đọc/xuất order đều phải kiểm actor/tenant/owner theo policy.
- **Bản vá cục bộ** có thể làm REST GET an toàn hơn nhưng để export/GraphQL/history/worker vẫn dùng raw lookup.
- **Positive và negative controls cần đi cùng nhau** để phân biệt denial đúng với deny-all/session expired/CSRF errors.
- **SAST và DAST bổ sung nhau:** Semgrep/CodeQL giúp tìm các call sites và source paths; ZAP/API tests xác minh behavior runtime trong scope được cấp phép.
- **0 alerts khi scanner thiếu scope/auth/report là trạng thái unknown/incomplete**, không phải zero vulnerabilities.
- **Fix thật cần đủ source review, test matrix, đúng artifact và reviewer decision**; ticket không nên đóng chỉ theo số alert.
- **Quality gate phải giữ integrity và finding status riêng**, chặn khi incomplete nhưng vẫn triage findings đã thấy.
- **Accepted risk và false positive khác verified remediation**; có governance, rationale và expiry độc lập.
- **Lab offline chỉ chứng minh logic mô hình**; các ví dụ/test trong bài chưa chạy. Khi triển khai thật cần kiểm trên staging cô lập với synthetic accounts/data, quyền và safety controls.

Khi một báo cáo chuyển từ một cảnh báo xuống không cảnh báo, câu hỏi đúng không phải **“Bây giờ scanner còn báo lỗi không?”**, mà là **“Chúng ta đã loại bỏ nguyên nhân gốc trên mọi đường có thể khai thác trong phạm vi được yêu cầu, và có bằng chứng có thể kiểm lại hay chưa?”**
