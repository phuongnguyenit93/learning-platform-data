# Kiểm tra quyền truy cập ở ranh giới sử dụng dữ liệu cache

## 1. Vấn đề cốt lõi: cache hit không chứng minh người gọi còn quyền

Giả sử một ứng dụng quản lý hóa đơn theo tổ chức có API:

```http
GET /api/invoices/INV-42
Authorization: Bearer <access-token>
```

Ở lần đầu, nhân viên A thuộc tổ chức X được cấp quyền đọc hóa đơn `INV-42`. Ứng dụng kiểm tra quyền, tải dữ liệu từ database, rồi ghi kết quả vào Redis. Sau đó:

1. Nhân viên A bị thu hồi quyền xem hóa đơn.
2. Nhân viên B ở tổ chức Y đoán được cùng ID hóa đơn hoặc gửi link cũ.
3. Redis vẫn còn bản sao hóa đơn, chưa hết TTL.
4. Một phương thức `@Cacheable` trả ngay DTO từ Redis, **không chạy phần kiểm tra quyền nằm trong method body**.

Nếu response được trả cho A hoặc B mà không xác nhận quyền tương ứng, cache đã trở thành **đường vòng qua authorization**. Sự cố này nghiêm trọng hơn một cache miss hay dữ liệu hơi cũ: đó là lộ dữ liệu giữa người dùng/tổ chức.

> **Nguyên tắc trung tâm:** Quyền truy cập phải được đánh giá tại **ranh giới sử dụng dữ liệu** cho mỗi yêu cầu, bao gồm **cache hit, cache miss, stale fallback, fallback sang nguồn, background refresh và các đường truy cập nội bộ**. Cache chỉ tối ưu việc lấy dữ liệu; nó không tự cấp quyền sử dụng dữ liệu.

Chủ đề thuộc chương **Bảo mật** của module **DATA_CACHING**: học thiết kế cache để giảm độ trễ và tải nguồn dữ liệu nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán; áp dụng Caffeine, Redis, Spring Cache và đo hiệu quả vận hành. Ở đây, **đúng dữ liệu** bao gồm cả *đúng người được quyền xem* chứ không chỉ *đúng phiên bản và chưa hết TTL*.

Sau bài, bạn cần có khả năng:

1. Phân biệt **authentication**, **authorization**, **tenant isolation**, **object-level authorization** và **field-level disclosure** khi dùng cache.
2. Xác định đúng **authorization boundary** trước khi trả response, không để `@Cacheable` bỏ qua kiểm tra quyền.
3. Thiết kế cache key và entry chứa đủ tenant/scope/variant nhưng **không xem key là biện pháp phân quyền**.
4. Tách **dữ liệu cache có thể tái sử dụng** khỏi **quyết định người gọi có được dùng**.
5. Giải thích rủi ro **quyền bị thu hồi**, event invalidation trễ, cache nhiều tầng và stale-if-error.
6. Áp dụng Spring Security, Caffeine, Redis, Spring Cache và HTTP cache phù hợp với các chính sách riêng tư.
7. Kiểm thử cả đường **hit và miss**, kiểm tra nhiều tenant/role, quyền mới thay đổi, cache outage và các race khi phát response.
8. Xây monitoring/runbook để phát hiện, ngăn chặn, cô lập và phục hồi khi cache làm rò dữ liệu.

## 2. Mô hình đe dọa: ai là người dùng, dữ liệu nào nhạy cảm?

Trước khi chọn TTL hay cache manager, cần xác định bốn câu hỏi:

- **Subject:** ai đang gọi? User/service account, tenant, vai trò, quyền, trạng thái phiên và các thuộc tính liên quan?
- **Resource:** dữ liệu nào? Invoice, order, profile, pricing riêng, audit log, report hoặc một tập kết quả?
- **Action:** xem danh sách, đọc chi tiết, tải file, export, sửa, xóa hay duyệt?
- **Context:** tenant, workspace, project, region, membership hiện tại, chính sách ABAC, giờ hiệu lực và mục đích sử dụng?

```text
authorize(subject, action, resource, context)
    -> ALLOW hoặc DENY theo chính sách có hiệu lực
```

Đây là mô hình khái niệm; trong hệ thống thực có thể cần quyết định có điều kiện, masking, approval hoặc auditing. Quan trọng là **cùng resource không đồng nghĩa mọi subject có cùng quyền**.

### 2.1. Ví dụ quyền theo đối tượng

| Người gọi | Tổ chức | Resource | Quyền đọc? | Vì sao |
| --- | --- | --- | --- | --- |
| A | X | Hóa đơn X/42 | Có | Được phân quyền hóa đơn |
| B | X | Hóa đơn X/42 | Có thể | Phụ thuộc role/membership cụ thể |
| C | Y | Hóa đơn X/42 | Không | Khác tenant |
| A sau khi bị thu hồi | X | Hóa đơn X/42 | Không | Chính sách đã đổi |
| Admin hệ thống | Nhiều tenant | Hóa đơn X/42 | Theo chính sách | Không mặc định mọi admin được xem PII |
| Worker báo cáo | X | Hóa đơn X/42 | Có thể giới hạn field | Service principal và mục đích |

Nếu cache value đúng hóa đơn nhưng trả cho người **không được phép**, kết quả vẫn **sai nghiêm trọng**.

### 2.2. Cache không phải trust boundary

Redis có ACL/TLS để bảo vệ **kết nối giữa service và Redis**; Caffeine lưu dữ liệu trong bộ nhớ JVM; CDN áp chính sách HTTP response caching. Các cơ chế này **không thay thế quyền truy cập cuối cùng của caller** đối với từng đối tượng. Một application server có quyền đọc toàn bộ Redis vẫn phải kiểm tra khách truy cập trước khi tiết lộ dữ liệu.

### 2.3. Cache là một bản sao cần bảo vệ, không phải nguồn chính sách

Đầu ra từ cache có thể đúng tại thời điểm nó được lưu nhưng sau đó:

- Resource đã đổi chủ sở hữu.
- Quyền user bị thu hồi.
- Membership/role bị hạ cấp.
- Dữ liệu đã bị xóa hoặc ẩn theo yêu cầu pháp lý/nghiệp vụ.
- Schema đổi và một field mới trở nên nhạy cảm.

**Freshness của data và freshness của authorization là hai chiều độc lập**. Giá trị Redis còn trong TTL không chứng minh ACL còn nguyên.

## 3. Các ranh giới phải kiểm tra

Một luồng đọc nhiều tầng:

```mermaid
flowchart TD
    A["HTTP request"] --> B["Authenticate principal"]
    B --> C["Derive trusted tenant/scope"]
    C --> D["Authorize action/resource"]
    D -->|DENY| X["403 / 404 theo policy; không tiết lộ body"]
    D -->|ALLOW| E["Read Caffeine L1 / Redis L2 / source"]
    E --> F["Validate snapshot tenant/schema/revision"]
    F -->|Không hợp lệ| G["Reject / fetch authoritative data"]
    F -->|Hợp lệ| H["Apply field-level redaction/projection"]
    H --> I["Final response policy / no-store if sensitive"]
    G --> H
```

**Sơ đồ là mô hình tư duy**, không phải luôn một thứ tự tuyến tính. Nếu cần biết owner của invoice để authorize, service có thể đọc **metadata tin cậy** trước rồi quyết định, nhưng không được trả toàn body cho caller trong lúc chưa có authorization.

### 3.1. Ranh giới 1 — xác thực đầu vào

Xác định principal từ chứng thực đã kiểm tra, không tin các field do client tự đưa:

```http
GET /api/invoices/INV-42
X-Tenant-Id: tenant-X
X-Role: ADMIN
```

Một client có thể tự sửa `X-Tenant-Id` hoặc `X-Role`. Nếu dùng các header này, gateway/service phải xác thực và ký/đảm bảo nguồn phát, hoặc lấy scope từ access token/session đã được kiểm chứng. **Không dùng raw header như một nguồn quyền chỉ vì nó cũng xuất hiện trong cache key.**

### 3.2. Ranh giới 2 — authorize action/resource

Ví dụ `GET /invoices/42` và `POST /invoices/42/approve` có thể cần hai quyền khác nhau. Một cached DTO có field `status=APPROVABLE` không chứng minh người gọi được phép approve. **Một read hit không được cấp quyền write**.

### 3.3. Ranh giới 3 — validate nội dung đã lấy

Ngay cả khi policy engine cho phép user xem một invoice có ID đã biết, value trong cache vẫn phải kiểm tra:

```text
snapshot.tenantId == authenticatedTenantId
snapshot.resourceId == requestedResourceId
snapshot.schemaVersion thuộc tập hỗ trợ
snapshot.dataRevision >= requiredMinRevision (nếu có)
snapshot chưa bị thu hồi/gỡ theo generation được biết
```

Đây là **defense in depth**, không phải thay thế authorization. Tenant check có thể ngăn cache key bug làm lộ hóa đơn Y cho yêu cầu X.

### 3.4. Ranh giới 4 — lọc field trước khi sử dụng

Một object có thể chứa:

```json
{
  "invoiceId": "INV-42",
  "total": "1200000",
  "customerName": "Nguyen Van A",
  "bankAccount": "****1234",
  "internalFraudScore": 82
}
```

Người dùng được quyền đọc hóa đơn **không tự được quyền đọc internalFraudScore**. Cache raw entity có thể tối ưu chung, nhưng response cần **projection/redaction theo quyền tại thời điểm trả**; tránh cache một DTO đã lỡ chứa field nhạy cảm dưới key dùng chung cho viewer khác.

## 4. Ba kiến trúc cache và mức rủi ro

| Cách làm | Dữ liệu lưu | Kiểm tra quyền cần ở đâu? | Rủi ro |
| --- | --- | --- | --- |
| **Shared entity/data snapshot cache** | Raw snapshot theo tenant/resource | Mỗi lần trước khi dùng, và redaction trước response | Trả nhầm raw data nếu boundary bị bypass |
| **Viewer-specific response cache** | Response đã cá nhân hóa | Mỗi lần phục vụ và đúng scope; authorization revocation phải invalidate | Key thiếu user/role, quyền đổi |
| **Authorization decision cache** | `ALLOW/DENY` cho subject/action/resource/context | Chính decision phải được quản lý TTL/revocation/version | Quyền đã thu hồi nhưng cached ALLOW còn sống |

Ba cách có thể cùng tồn tại nhưng có **chủ sở hữu invalidation khác nhau**. Ví dụ, `CustomerUpdated` cần invalidating data snapshot, còn `MembershipRevoked` cần invalidating permission decision và mọi response đã được render từ quyền cũ.

### 4.1. Data cache trung tính về người xem

Nếu hóa đơn là immutable snapshot theo tenant+ID, có thể lưu state trong L2 dùng chung. **Mỗi request** xác thực subject và quyết định quyền xem hóa đơn trước khi trả. Việc lưu data không chứa viewer ID không phải lỗi nếu authorization boundary luôn được áp và có tenant isolation đúng.

### 4.2. Viewer-specific cache không đồng nghĩa an toàn tuyệt đối

Key `userId:invoiceId` phân tách user A và B, nhưng nếu A bị thu hồi quyền, entry vẫn có thể còn đó. **Thêm user vào key không tự xử lý revocation**; vẫn cần check, authorization version, invalidation hoặc bound token/permission lifetime được business chấp nhận.

### 4.3. Permission cache là một quyết định chính sách

Có thể cache `ALLOW` ngắn hạn nếu nghiệp vụ chấp nhận bounded revocation lag. Với bí mật, quyền đặc biệt hoặc session revocation cần hiệu lực tức thì, cache permission cũ để fail-open có thể không chấp nhận được. **Thời gian thu hồi quyền là một SLO bảo mật**, không nên đặt theo TTL tiện dụng của Redis.

## 5. Cache key: đủ ngữ cảnh nhưng không được coi là cơ chế auth

Một cache key thiếu tenant:

```text
invoice:INV-42
```

có thể làm hai tenant dùng chung namespace `INV-42` va chạm. Một key có phạm vi rõ:

```text
invoiceSnapshot:v3:<tenantKey>:<invoiceKey>
```

Nhưng **đúng key vẫn không chứng minh caller có quyền**. Authz phải dùng principal tin cậy; key dùng để chọn value và giảm collision, không phải password.

### 5.1. Các chiều key có thể cần

| Chiều | Khi nào cần? | Nếu thiếu |
| --- | --- | --- |
| Tenant/workspace | Multi-tenant, cùng resource IDs | Cross-tenant mix |
| Resource ID/type | Các loại record hoặc ID trùng nhau | Đọc nhầm object |
| Locale/currency | Body/representation thay đổi | Nhầm variant |
| Viewer/permission scope | Response được cá nhân hóa | Trộn dữ liệu đã redacted khác nhau |
| Policy revision | Caching authorization decision | Revoked ALLOW còn hợp lệ theo key cũ |
| Data schema/epoch | Deploy thay serializer và quy tắc hiển thị | Deserialize sai, đọc field nhạy cảm |
| Allowed field set | Field-level response phụ thuộc quyền | Lộ field không được xem |

**Không đưa mọi chiều vào mọi key**: high-cardinality user/role keys có thể làm memory nổ. Với response công khai thực sự, không cần userId. Với dữ liệu nhạy cảm, cân nhắc **không cache response personalized** mà cache data snapshot và render theo quyền.

### 5.2. Canonical encoding, collision và hash

Ghép chuỗi `tenant + ":" + resourceId` có thể collision khi input chứa dấu phân cách; dùng canonical typed key hoặc serializer length-prefix, validate input. Không đưa raw token/password/secret/cookie/email vào Redis key. Redis keys có thể xuất hiện trong logs, metrics, backup, UI vận hành và tracing; hashed IDs cũng cần đánh giá khả năng brute force/khôi phục nếu đầu vào nhỏ.

### 5.3. Namespace không thay authorization

Redis key prefix `tenant-A:...` không tự bảo đảm chỉ tenant A đọc được nếu tất cả requests chạy qua một ứng dụng có Redis connection chung. Redis ACL có thể giới hạn service credential theo key pattern, nhưng **service vẫn phải authorize từng user/resource**.

## 6. Authentication, authorization và data freshness: tách ba đồng hồ

Một hệ có thể có ba thời điểm:

```text
dataRevision         = 100; source updatedAt t0
membershipRevision   = 51; role changed at t1
accessToken.validTo  = t2
```

Ngay cả khi cached data revision 100 là mới nhất, membership revision 51 có thể đã loại user khỏi workspace. Ngược lại, token vẫn chưa hết hạn không có nghĩa quyền bên trong token chưa bị thu hồi nếu hệ thống hỗ trợ revocation tức thời.

### 6.1. TTL giá trị không phải TTL quyền

```text
Invoice DTO TTL      = 10 phút
Authorization cache  = 15 giây theo policy
Token lifetime       = 30 phút
Resource retention   = nhiều năm
```

Đó là bốn vòng đời **khác nhau**. Không suy quyền người dùng còn 10 phút chỉ vì invoice cached 10 phút. TTL authorization 15 giây vẫn có một **cửa sổ ALLOW stale**; có chấp nhận được hay không phải do chủ sở hữu bảo mật quyết định.

### 6.2. Quyền có thể thay đổi ngoài database của resource

Quyền đến từ IAM/IdP/role service, còn invoice từ database ứng dụng. Một sự kiện `InvoiceUpdated` không đảm bảo IAM policy đã được cập nhật; một `RoleRevoked` cũng không tự evict Hibernate entity cache của invoice. Cần xác định **nguồn quyền có thẩm quyền** và đường invalidation riêng.

## 7. Spring Cache: tại sao kiểm tra quyền trong method được cache có thể bị bỏ qua?

Ví dụ **không an toàn**:

```java
@Cacheable(cacheNames = "invoiceDto", key = "#invoiceId")
public InvoiceView getInvoice(String invoiceId) {
    accessPolicy.assertCanRead(currentUser(), invoiceId);
    return invoiceRepository.loadView(invoiceId);
}
```

Trong Spring Cache proxy mode phổ biến:

- **Miss:** interceptor gọi method body; `assertCanRead` chạy.
- **Hit:** interceptor có thể trả cached return value trực tiếp; **method body không được chạy**.

Vì vậy, sau khi quyền bị thu hồi, cached result có thể vẫn được trả nếu không có authorization ở boundary khác.

**Đừng chữa chỉ bằng thêm `@PreAuthorize` lên cùng method rồi mặc định thứ tự hai interceptor luôn đúng.** Spring Security và Spring Cache đều có AOP advisors; thứ tự, proxy type, method-security config và cách gọi có thể ảnh hưởng. Có thể cấu hình/kiểm chứng thứ tự, nhưng thiết kế an toàn hơn là **tách boundary quyền ra ngoài method được cache** và kiểm thử cả hit lẫn miss.

### 7.1. Cách hiểu đúng về `@PreAuthorize`

`@PreAuthorize` hữu ích để chặn ở service boundary, nhưng authorization trong expression phải dựa trên **principal và resource thật**. Chỉ viết `hasRole('USER')` không thay kiểm tra user cụ thể có quyền đọc `INV-42` hay không.

### 7.2. Self-invocation

Với proxy mode thông thường, gọi `this.getInvoice()` bên trong cùng bean có thể bypass Spring Cache/Security interceptors. Bất kỳ thiết kế nào phụ thuộc proxy phải có integration test đường gọi thật; **không tin một unit test tạo service bằng `new`** đã chứng minh annotations vận hành.

## 8. Spring Security: tách boundary service và loader cache

Thiết kế minh họa:

```mermaid
flowchart TD
    A["Controller (authenticated)"] --> B["InvoiceAccessService"]
    B --> C["AccessPolicy.requireCanRead(viewer, id)"]
    C -->|DENY| X["AccessDeniedException / response policy"]
    C -->|ALLOW| D["InvoiceSnapshotReader (cacheable)"]
    D --> E["Redis/Caffeine/DB"]
    E --> F["Validate tenant/resource/schema"]
    F -->|Pass| G["Project allowed fields for viewer"]
    G --> H["Return response"]
```

Ở đây **public boundary service không được cache**. Loader chỉ trả dữ liệu, không quyết định quyền người dùng.

### 8.1. Kiểu dữ liệu immutable

```java
import java.math.BigDecimal;
import java.util.UUID;

public record InvoiceSnapshot(
    UUID invoiceId,
    String tenantId,
    String ownerId,
    long dataRevision,
    BigDecimal amount,
    String customerName,
    String internalMemo
) {}

public record InvoicePublicView(
    UUID invoiceId,
    BigDecimal amount,
    String customerName
) {}
```

`InvoiceSnapshot` có `internalMemo` nhạy cảm, trong khi `InvoicePublicView` không chứa field đó.

### 8.2. Loader được cache, không có side effect

```java
import java.util.UUID;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class InvoiceSnapshotReader {
    private final InvoiceRepository repository;

    public InvoiceSnapshotReader(InvoiceRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "invoiceSnapshotV3",
        keyGenerator = "invoiceKeyGenerator",
        unless = "#result == null"
    )
    public InvoiceSnapshot load(String tenantId, UUID invoiceId) {
        return repository.loadSnapshot(tenantId, invoiceId);
    }
}
```

`InvoiceRepository` và `invoiceKeyGenerator` phải được định nghĩa; key generator cần canonical type-safe key từ tenantId/invoiceId. Trong ví dụ này, repository **cũng lọc tenant ở SQL/query**, không chỉ kiểm tra ở response. Hibernate/Redis provider, TTL, serialization và error handling cần được cấu hình riêng.

### 8.3. Boundary luôn authorize trước khi phục vụ

```java
import java.util.UUID;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Service;

@Service
public class InvoiceAccessService {
    private final AccessPolicy accessPolicy;
    private final InvoiceSnapshotReader snapshotReader;

    public InvoiceAccessService(
            AccessPolicy accessPolicy,
            InvoiceSnapshotReader snapshotReader) {
        this.accessPolicy = accessPolicy;
        this.snapshotReader = snapshotReader;
    }

    // Không đặt @Cacheable trên boundary này.
    public InvoicePublicView view(
            AuthenticatedViewer viewer, UUID invoiceId) {
        String tenantId = viewer.tenantId();
        accessPolicy.requireCanReadInvoice(viewer, invoiceId);

        InvoiceSnapshot value = snapshotReader.load(
            tenantId, invoiceId);

        if (value == null ||
            !value.tenantId().equals(tenantId) ||
            !value.invoiceId().equals(invoiceId)) {
            // Phân biệt not found với cache-corruption trong code thật.
            throw new AccessDeniedException(
                "Resource is not available");
        }

        // Không gửi raw cached entity ra ngoài.
        return new InvoicePublicView(
            value.invoiceId(), value.amount(), value.customerName());
    }
}
```

`AccessPolicy` và `AuthenticatedViewer` là interface/domain types minh họa. `viewer` phải lấy từ Spring Security principal được xác thực ở controller/adaptor, **không để client tự dựng với tenantId/role tùy ý**. Mã còn thiếu phần xác minh field-level policy cho mỗi loại viewer, audit và race/revocation semantics; đây là mô hình tách trách nhiệm, không phải triển khai hoàn chỉnh.

### 8.4. Một kiểm tra trước cache đủ chưa?

Nếu `AccessPolicy` cần đọc resource owner/status, nó có thể lấy metadata bằng đường riêng rồi authorize; **không được coi chính data snapshot stale là bằng chứng duy nhất về quyền** khi ownership có thể thay đổi. Ngoài ra, giữa `requireCanReadInvoice` và thời điểm gửi response có thể xảy ra một sự kiện revoke. Những nghiệp vụ cần thu hồi quyền tức thì phải giải quyết **TOCTOU** bằng revision/lease/cơ chế phối hợp phù hợp, không chỉ đặt hai dòng Java cạnh nhau.

## 9. Authorization ở đâu nếu phải đọc dữ liệu để biết owner?

Một resource-level policy thường cần thông tin:

```text
Invoice.ownerId
Invoice.tenantId
Invoice.classification
Invoice.status
Invoice.sharedWithTeams
```

Khi đó có ít nhất hai mô hình:

**Mô hình A — Policy lookup độc lập:** truy vấn authoritative ACL/ownership metadata, quyết định quyền, sau đó đọc cached body và đối chiếu tenant/resource.

**Mô hình B — Đọc snapshot trước nhưng chỉ dùng bên trong trusted boundary:** lấy dữ liệu để cung cấp metadata cho authorization; **chưa trả hoặc log field nhạy cảm cho caller**; kiểm tra policy trên metadata hợp lệ và chỉ khi ALLOW mới project response.

Mô hình B có thể tiết kiệm một roundtrip nhưng **không an toàn khi owner/classification trong snapshot có thể stale**. Cần policy data freshness riêng, version/minRevision hoặc authoritative metadata. Quyết định phụ thuộc yêu cầu thu hồi quyền; không có một thứ tự cố định đúng cho mọi loại resource.

### 9.1. Tránh vòng lặp “phải được phép mới được đọc metadata”

Có thể có một *privileged internal read* cho metadata tối thiểu phục vụ policy decision; nó không tương đương cấp quyền trả full body. Hạn chế trường đọc, audit, bảo vệ service identity và cách resolve resource scope để tránh thông tin rò qua error/status/timing.

### 9.2. Resource không tồn tại, không được phép và thông tin tồn tại

API có thể trả `403` hoặc `404` cho resource bị cấm theo **threat model**, tránh làm lộ việc một invoice ID tồn tại. Tuy nhiên logging/monitoring bên trong vẫn cần phân biệt reason chính xác. Không trả thông báo chi tiết “Invoice thuộc tenant Y” cho caller không được phép.

## 10. Bảo vệ mọi đường đi: cache miss, hit, stale và error fallback

| Đường đi | Mối nguy | Kiểm tra bắt buộc |
| --- | --- | --- |
| **Cache miss** | Source query bỏ tenant filter | Authorization và query predicate đúng |
| **Cache hit** | Method body bị bỏ qua, không re-check quyền | Boundary check trên mọi request |
| **Stale fallback** | Quyền/owner đã đổi trong lúc source lỗi | Không dùng ALLOW stale nếu revocation contract cấm |
| **Negative cache** | Cached DENY/NOT_FOUND nhầm scope | User/resource/action/tenant/version đúng |
| **Refresh background** | Loader giữ service credential rộng rồi log/ghi sai scope | Least privilege, trusted key, không tự cấp quyền caller |
| **Batch/export** | Đã check danh sách nhưng trả item lẫn tenant | Authorize từng item hoặc query policy filter có bảo đảm |
| **Async response/download** | Quyền bị thu hồi giữa lúc chuẩn bị và stream | Chính sách lease/revalidation theo mức nhạy cảm |
| **WebSocket/event subscription** | Auth lúc subscribe nhưng quyền bị revoke sau | Reauthorize/revoke subscription phù hợp |

### 10.1. Lỗi source không được nâng quyền

```text
If policy service is unavailable:
    do not silently convert "UNKNOWN" into "ALLOW".
```

Với dữ liệu sensitive, nếu không có authorization decision có hiệu lực, **fail-closed** (không trả nội dung). Trả `503` khi không thể xác minh khác với khẳng định quyền bị từ chối `403`; chọn HTTP status theo hợp đồng để không lừa client hoặc làm lộ chi tiết.

### 10.2. Security critical không tự đồng nghĩa tắt mọi cache

Có thể cache **dữ liệu** nhưng kiểm tra quyền ở boundary bằng một nguồn ACL có thiết kế tối ưu riêng. Chọn không cache khi đơn giản/an toàn hơn là hợp lý, nhưng mục tiêu là **giữ được tính đúng đắn có thể chứng minh** dưới tải thật, không phải cấm cache vì tên dữ liệu nhạy cảm.

## 11. Thu hồi quyền: cache hết TTL chưa chắc đã an toàn

Một ví dụ:

```text
t0  User A được phép đọc Invoice I.
t1  Authorization service cache decision ALLOW, TTL 5 phút.
t2  Admin xóa membership của A, DB ACL commit revision 52.
t3  Request của A hit cached ALLOW revision 51.
t4  App trả cached Invoice I dù quyền đã bị thu hồi.
```

Đây là lỗi **authorization freshness**. Ngay cả khi invoice body mới nhất, cached ALLOW cũ vẫn dẫn đến truy cập sai.

### 11.1. Phải định nghĩa mục tiêu thu hồi quyền

| Loại quyền | Mục tiêu revocation có thể chọn | Hệ quả kiến trúc |
| --- | --- | --- |
| Xem danh mục công khai | Không có ACL cá nhân, dữ liệu có thể cache công khai | Có thể chỉ cần public-cache rules |
| Membership workspace nội bộ | Bounded lag ngắn nếu business phê duyệt | ACL cache TTL ngắn + invalidation/version |
| Quyền tải chứng từ chứa PII | Có thể yêu cầu gần tức thì | Revalidate policy mới, không fail-open khi IAM lỗi |
| API key/role quản trị cấp cao | Thường yêu cầu chặn ngay theo contract | Cơ chế revocation/token introspection/epoch đáng tin |
| Link chia sẻ có hiệu lực 10 phút | Capability có hạn và scope cụ thể | Không kéo dài bởi cache response/URL |

“Ngay lập tức” ở hệ phân tán cần mô tả chính xác **từ thời điểm commit nào và với bao nhiêu lag cho phép**, kể cả trong network partition. Nếu không thể đảm bảo điều đó trong mọi phân vùng, phải chọn cơ chế fail-closed hoặc thừa nhận mức giới hạn nhất quán.

### 11.2. Event sau commit không tạo nhất quán tức thì

Một `MembershipRevoked` được phát sau commit có thể bị trễ, lặp hoặc mất nếu chỉ dùng pub/sub không bền. Nếu yêu cầu read-after-revoke mạnh:

- Reader cần phiên bản policy được kiểm chứng với nguồn phù hợp, hoặc
- Có cơ chế epoch/lease/authorization token ngắn hạn với thời điểm hiệu lực rõ, hoặc
- Không phục vụ dữ liệu nhạy cảm trong lúc không thể xác thực quyền mới.

Chỉ tăng số subscriber Redis Pub/Sub không giải quyết quyền bị thu hồi khi pod offline.

### 11.3. Revocation epoch và policy revision

Một hướng thiết kế là gắn:

```text
policyKey:
  tenantId / subjectId / resourceGroup / action

cachedDecision:
  decision = ALLOW
  policyRevision = 51
  evaluatedAt = t1
  validUntil = t1 + approvedPermissionTtl
```

Khi revocation commit revision 52, một reader **biết floor=52** không được dùng quyết định revision 51. Nhưng nếu floor chỉ tồn tại trong một Redis key có thể bị mất trong failover, không nên gọi đó là guarantee tuyệt đối. Cần nguồn revision có thẩm quyền, durable event replay hoặc policy fail-closed phù hợp.

## 12. Cache một quyết định ALLOW/DENY như thế nào cho đúng?

Các tham số của một quyết định có thể bao gồm:

```text
subjectId
tenantId
action
resourceId hoặc resource group
policyRevision / membershipEpoch
context (classification, team, purpose, time window...)
```

Không thể cache `isAllowed(userId)` rồi tái sử dụng cho mọi action/resource. Quyền `READ` invoice khác quyền `EXPORT` hoặc `APPROVE`; team membership có thể khác theo workspace.

### 12.1. Positive cache và negative cache

| Cached decision | Rủi ro khi stale | Hướng chính sách |
| --- | --- | --- |
| `ALLOW` | Lộ dữ liệu sau revoke | Cực kỳ thận trọng, bounded TTL và phiên bản |
| `DENY` | Người vừa được cấp quyền vẫn không xem được | Có thể chấp nhận lag nhỏ tùy UX và policy |
| `UNKNOWN` do IAM timeout | Nếu coi là ALLOW sẽ lộ dữ liệu | Không chuyển timeout thành ALLOW; fail-closed |

Thời gian cache `ALLOW` có thể cần ngắn hơn `DENY` hoặc bằng 0 với quyền nhạy cảm. Không nên chọn TTL dựa trên hit rate thay vì **thời gian thu hồi quyền tối đa được phép**.

### 12.2. Cẩn thận với `null`, exception và fallback

Nếu policy service timeout rồi trả `null`, một handler sai có thể coi `null` là “không có policy override, default allow”. Nên dùng kiểu kết quả tường minh:

```java
enum AuthorizationDecision {
    ALLOW,
    DENY,
    INDETERMINATE
}
```

`INDETERMINATE` không phải ALLOW. Nó chỉ nói không thể chứng minh quyền ở thời điểm đó. Với resource bảo mật, không phục vụ body. Việc response là 403 hay 503 tùy hợp đồng, nhưng **không được biến thành 200**.

### 12.3. Không để quyền và dữ liệu dùng cùng một TTL mặc định

Nếu `invoiceSnapshotV3` có retention 10 phút mà `aclDecisionV2` yêu cầu freshness 2 giây, hai vùng cần có policy độc lập. Tránh dùng một `RedisCacheManager` default TTL 10 phút và quên cấu hình vùng authorization. Nếu không thể enforce thời gian thu hồi cần thiết, cân nhắc **bypass permission cache**.

## 13. Caffeine L1 và Redis L2: đồng bộ dữ liệu không có nghĩa đồng bộ quyền

```mermaid
flowchart TD
    A["Request đến Pod B"] --> P["Security boundary"]
    P --> ACL["Authoritative ACL / policy decision"]
    P --> L1["Caffeine L1: invoice snapshot"]
    L1 -->|miss| L2["Redis L2: invoice snapshot"]
    L2 -->|miss| DB["Invoice DB"]
    W["Admin revoke membership"] --> AD["ACL DB COMMIT revision 52"]
    AD --> EV["Outbox event: MembershipRevoked"]
    EV -. "Invalidate policy decisions" .-> ACL
    EV -. "Maybe invalidate rendered response" .-> L1
    EV -. "Maybe invalidate rendered response" .-> L2
```

Điều phải phân biệt:

- **Data snapshot:** có thể không cần xóa khi membership đổi nếu ranh giới đọc luôn authorize.
- **Cached ALLOW/decision:** phải invalidate hoặc không tái sử dụng khi policy đổi.
- **Rendered personalized response:** có thể cần invalidate vì chứa field được chọn theo vai trò cũ.
- **CDN/browser cache:** có ngữ nghĩa, trạng thái và invalidation riêng; source invalidation không tự purge các bản copy.

### 13.1. Tại sao xóa Redis chưa đủ?

Nếu Pod B có Caffeine L1 `invoice:tenant-X:I`, xóa Redis L2 không tự xóa object của Pod B. L1 phải có TTL/revision guard hoặc nhận durable invalidation/generation update. Nếu Pod B offline mất event, cần catch-up khi quay lại hoặc **không tin cached decision** vượt điều kiện đã xác minh.

### 13.2. Tại sao invalidate data cache khi thay ACL có thể quá rộng?

Một membership revoke có thể ảnh hưởng hàng triệu resources; xóa toàn bộ invoice state cache làm database quá tải mà vẫn không giải quyết đúng nếu permissions cache `ALLOW` còn sống. **Sửa đúng chủ sở hữu chính sách:** policy cache và personalized response cache là nơi cần invalidate trước, còn data snapshot có thể được giữ nếu không bypass authorization.

### 13.3. Quyền và dữ liệu cập nhật không nguyên tử xuyên service

Redis, Caffeine, database invoice và IAM có thể thuộc hệ thống khác nhau. Không thể giả định `@Transactional` trong Spring tự commit tất cả atomically. Với yêu cầu revocation mạnh, cần quy trình nguồn quyền, policy epoch và kiểm thử thời điểm commit/propagation; đừng chỉ dựa vào `@CacheEvict`.

## 14. TOCTOU: quyền thay đổi giữa lúc check và lúc trả

*Time-of-check to time-of-use* là khoảng giữa việc xác minh quyền và việc thực sự sử dụng/tiết lộ dữ liệu.

```mermaid
sequenceDiagram
    participant U as Request A
    participant IAM as Authorization DB
    participant Admin as Admin
    participant C as Cache
    U->>IAM: CanRead(invoice I)?
    IAM-->>U: ALLOW policyRevision=51
    Admin->>IAM: Revoke A; COMMIT rev=52
    U->>C: Load invoice snapshot
    C-->>U: Value
    Note over U: Nếu không có contract về hiệu lực ALLOW, có race lúc trả
```

### 14.1. Không có giải pháp “hai dòng if” cho thu hồi tức thì

Kiểm tra trước cache và check thêm sau cache **giảm rủi ro**, nhưng một revoke vẫn có thể xảy ra ngay giữa check thứ hai và response bytes tới client. Hệ thống phải xác định semantics:

- Một authorization decision tại đầu request có **lease ngắn** cho phép hoàn tất response?
- Hay policy mới phải chặn cả request đang chạy?
- Streaming/download dài có phải kiểm tra lại giữa các chunks?
- Khi revoke, các session/subscriptions/exports đang tồn tại có bị hủy?

Một hợp đồng yêu cầu "revoke thành công thì không còn byte nào được tiết lộ" có độ phức tạp lớn hơn nhiều và có thể đòi synchronization/abort protocol. **Đừng hứa guarantee mạnh mà kiến trúc không cung cấp.**

### 14.2. Snapshot đã được phép trước revoke không luôn đồng nghĩa được phép sau revoke

Nếu user đã tải file về máy, xóa cache trên server **không thu hồi được bản sao client đã tải**. Revocation bảo vệ truy cập **từ sau thời điểm có hiệu lực**, còn việc thu hồi các bản đã phân phối cần thiết kế khác (mã hóa, DRM trong một số trường hợp, expiry, xử lý pháp lý) và không bảo đảm tuyệt đối.

### 14.3. Strict resource authorization khi có read replicas

Nếu ACL được cập nhật ở DB primary nhưng policy evaluator đọc replica trễ, nó có thể trả ALLOW cũ dù cache đã tắt. Độ mới của nguồn ACL vẫn cần đảm bảo. Đối với hard revocation, reader phải dùng nguồn có visibility tương ứng hoặc minRevision/epoch guard.

## 15. Quyền ở mức field: tránh cache response chứa quá nhiều thông tin

Ví dụ cùng invoice:

| Viewer | Được xem | Không được xem |
| --- | --- | --- |
| Khách hàng | Mã hóa đơn, tổng tiền, tình trạng thanh toán | Internal risk score, note điều tra |
| Kế toán | Mã hóa đơn, thuế, tổng tiền, đối soát | Thông tin điều tra bảo mật |
| Nhân viên kiểm toán được phân quyền | Các field audit theo scope | Secrets/key nội bộ |

Nếu `InvoiceSnapshot` chứa mọi field và `@Cacheable` đặt trên method trả `InvoiceFullView`, cached full view có thể bị trả cho caller có quyền hạn thấp hơn sau khi role thay đổi.

### 15.1. Cache data có kiểm soát, project ở boundary

```java
public record InvoiceView(
    String invoiceId,
    java.math.BigDecimal total,
    String customerName,
    String internalNote
) {}

InvoiceView projectInvoice(
        InvoiceSnapshot data,
        AuthenticatedViewer viewer,
        FieldAccessPolicy fieldPolicy) {
    boolean canSeeInternal =
        fieldPolicy.canSeeInternalNote(viewer, data.invoiceId());

    return new InvoiceView(
        data.invoiceId().toString(),
        data.amount(),
        data.customerName(),
        canSeeInternal ? data.internalMemo() : null);
}
```

Đoạn mã minh họa: `fieldPolicy` phải đánh giá policy hiện hành/được phép theo contract. Nếu output không được phép chứa field, **tốt hơn có DTO type khác không khai báo field**, hoặc dùng explicit serialization contract, thay vì để null rồi hy vọng serializer không phát key.

### 15.2. Không dùng serializer auto-expose entity

Trả trực tiếp JPA entity/cached JSON có thể lộ các field mới được thêm trong deploy (ví dụ `apiSecret` hoặc `riskScore`). Dùng response DTO allowlist, API schema review và security tests khi thay model. Không dựa vào annotations serialize rải rác như biện pháp duy nhất.

### 15.3. DTO field-level projection vẫn cần object-level authorization

Loại bỏ `internalNote` không biến hóa đơn của tenant X thành public. **Đọc được một field bất kỳ vẫn là một hành vi cần được cho phép**.

## 16. Cache query và danh sách: quyền áp lên từng phần tử

Với API:

```http
GET /api/invoices?status=OPEN&page=0&size=20
```

Một cached result list `[I1,I2,I3]` có thể được tính khi caller là manager. Sau đó role bị hạ cấp nhưng query key chỉ chứa `status=OPEN`; trả lại cả list sẽ lộ những invoice user không còn được xem.

### 16.1. Ba chiến lược

**A. Filter ở nguồn dữ liệu theo quyền:** SQL/ORM predicate trả về chỉ những rows caller được phép đọc, có chính sách multi-tenant + membership join/RLS đúng. Query cache key hoặc lifecycle phải mang đủ policy context/version.

**B. Cache tập candidate chung, filter mỗi request:** cache những IDs/metadata chưa cá nhân hóa, rồi kiểm tra từng resource trước khi xuất list. Có thể gây N+1 policy calls; bulk-authorize có giới hạn và pagination semantics cần được thiết kế lại.

**C. Cache viewer-specific result:** query key chứa subject/scope và policy revision phù hợp, invalidating sau grant/revoke. Dễ tăng cardinality và khó kiểm soát revocation.

Không có một lựa chọn luôn tốt. **Đừng cache danh sách đã lọc theo quyền mà bỏ user/policy scope khỏi key**.

### 16.2. Pagination sau authorization

Nếu query trả 20 candidates rồi sau đó filter mất 15 records, response còn 5 items và `totalCount` có thể tiết lộ số invoice thuộc tenant khác. Đối với danh sách nhạy cảm, ưu tiên **enforce row visibility ở nguồn** hoặc query read model có policy-compatible index. Nếu filter ở application, phải xử lý semantics page/count và không rò metadata về resources bị cấm.

### 16.3. Hibernate query cache và RLS

Hibernate query result cache có thể lưu tập IDs/tuples theo query parameters. Nếu database PostgreSQL RLS dựa vào session setting không nằm trong cache key của ORM, cached result có thể được tái sử dụng sai policy context. Không suy query cache tự biết mọi trạng thái auth ở DB. **Kiểm thử một truy vấn dưới hai principals có cùng params nhưng quyền khác**, và cân nhắc tắt query cache cho query RLS-sensitive nếu không thể bảo đảm scope.

### 16.4. Count và aggregate cũng có thể rò dữ liệu

`"Bạn có 0 hóa đơn"` so với `"tenant có 10.000 hóa đơn"` có thể tiết lộ thông tin. Cache count/aggregate cần áp cùng quyền/tenant/filter như danh sách, không vì nó không chứa tên hóa đơn mà coi là public.

## 17. HTTP caching: browser, proxy và CDN là các bản sao ngoài ứng dụng

Một response đã ra tới browser/CDN có vòng đời khác Caffeine/Redis. Khi endpoint chứa dữ liệu cá nhân:

```http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json
```

Đây là cách truyền ý định **không lưu response** cho tài nguyên nhạy cảm. `no-store` thường là directive quyết định; thêm `private` làm rõ không dành cho shared cache nhưng không cần thiết cho semantics của `no-store`.

### 17.1. `private` không nghĩa là “an toàn nếu ai dùng máy cũng được”

`private` cho phép private cache như browser lưu theo quy tắc HTTP. Nếu user đăng xuất, máy tính dùng chung, hoặc quyền bị revoke, bản sao browser đã lưu có thể còn truy cập được trong một số bối cảnh. Với dữ liệu nhạy cảm, `no-store` thường phù hợp hơn; đồng thời cần kiểm tra UX/session/logout và nguồn browser/offline storage khác.

### 17.2. `Vary: Authorization` không phải giấy phép chia sẻ

`Vary` được dùng để phân biệt representation theo request headers khi HTTP caching hợp lệ; nhưng:

- `Vary` không phải một authorization check.
- Headers có thể biến đổi hoặc bị CDN normalization khác.
- Cache shared có quy tắc đặc biệt với request chứa `Authorization`, và các directive như `public`/`s-maxage` có thể cho phép cache trong những điều kiện nhất định.
- Cookie-based auth còn cần xem `Set-Cookie`, response policy, CDN cache key và cấu hình vendor.

**Không bật `public` cho profile/invoice chỉ vì đã thêm `Vary: Authorization`.** Với personalized response, cần cache policy rõ, audit CDN rules và test cross-user/cross-tenant thực tế.

### 17.3. CDN public cache chỉ khi response thực sự công khai

Một product catalog public không phụ thuộc viewer có thể dùng shared cache. Một “catalog” giá hợp đồng/tenant VIP có thể không public dù đường URL trông giống. **Phân loại theo dữ liệu thật**, không theo tên route GET.

### 17.4. ETag cũng phải đúng scope

ETag tái sử dụng giữa hai response khác quyền có thể tạo lỗi conditional GET, ví dụ cache/proxy nhận `304 Not Modified` theo validator sai representation. ETag phải đại diện cho **đúng biến thể được phép**; `304` không cấp quyền cho caller và authorization vẫn cần thực hiện trước việc xác nhận resource.

## 18. Redis bảo vệ backend, không tự bảo vệ caller

Redis có thể được cấu hình:

- TLS khi truyền dữ liệu qua mạng;
- ACL theo service principal và key command/scope;
- Private network segmentation;
- Authentication/secret rotation;
- Encryption at rest/volume theo môi trường;
- Audit, quota, eviction/retention theo policy.

Các biện pháp này giảm rủi ro **ai truy cập Redis trực tiếp** nhưng không giải quyết **app đã xác thực user rồi trả value sai**.

### 18.1. Least privilege cho service accounts

Nếu service Catalog chỉ cần đọc những cache key công khai, không nên cho credential của nó quyền `FLUSHALL` hoặc đọc mọi vùng chứa PII. Tách service credentials/prefix và quyền command theo topology/provider. Tuy nhiên, Redis ACL key patterns không thay được object authorization bên trong một ứng dụng đa tenant dùng cùng credential.

### 18.2. PII/secret trong cache value

Nếu phải cache dữ liệu nhạy cảm, cần đánh giá:

1. Có cần lưu field đó không?
2. TTL/retention có phù hợp với chính sách xóa dữ liệu?
3. Backups, snapshots, replication và monitoring có giữ value quá lâu không?
4. Có cần ứng dụng mã hóa field hoặc giới hạn operator access không?
5. Có kiểm tra serializer và schema compatibility không?

**Không cache access token/password/secret dưới dạng plaintext nếu không có lý do bảo mật được phê duyệt**. Secret rotation/revoke phải không phụ thuộc một cache TTL dài.

### 18.3. Đường cache admin/debug cũng là ranh giới truy cập

Endpoint kiểu `/internal/cache/keys?prefix=*` hoặc debug dump DTO có thể lộ thông tin dù API user đã được bảo vệ. Hạn chế chức năng vận hành, xác thực quản trị, không log toàn value, mask dữ liệu và audit mọi truy cập nhạy cảm.

## 19. Caffeine trong cùng JVM: rủi ro khác Redis nhưng không thấp hơn

Caffeine trả object theo tham chiếu. Nếu cached object mutable, một caller có thể vô tình/ác ý sửa field trong memory khiến caller khác nhận dữ liệu bị thay:

```java
var cached = l1.getIfPresent(key);
// Nếu là mutable Map và caller thực hiện put/remove,
// những lần đọc sau có thể thấy cùng Map đã bị thay đổi.
```

Ưu tiên immutable snapshots/defensive copies và không cung cấp raw mutable cached object ra controller. **Không để permissions hoặc field-redacted view được sửa in-place** trên shared cached object. Thay vào đó, tạo DTO mới sau authorization.

### 19.1. L1 state sau deploy

Một pod có thể giữ session/policy decisions trong Caffeine mà không nhận được event revoke khi offline, rồi tiếp tục phục vụ sau resume. Với dữ liệu nhạy cảm, cần policy TTL/ngưỡng revision/revalidation ngay tại boundary; không dựa duy nhất vào pub/sub in-memory.

### 19.2. GC heap dump cũng là bản sao dữ liệu

Cache value chứa PII/secrets có thể xuất hiện trong heap dumps, debug reports và crash diagnostics. Bảo vệ kênh lưu/truy cập dumps, retention và quyền operator; giảm field được cache nếu không cần.

## 20. Cache poisoning và key manipulation

Ngoài lỗi quên kiểm tra quyền, một attacker có thể cố tạo **cache key collision hoặc đưa một response không phù hợp vào region được người khác dùng**.

Ví dụ:

```text
Key builder: tenantId + ":" + resourceId

Request 1: tenantId="A:B", resourceId="C"
Request 2: tenantId="A",   resourceId="B:C"
Result:    "A:B:C"
```

Nếu thiếu validation/escaping, hai logical resources khác nhau có thể cùng key.

### 20.1. Giải pháp

- Canonical typed keys, length-prefix encoding hoặc hash trên serialized tuple có namespace/version.
- Lấy tenant từ verified principal, không tin raw header/parameter để xác định scope.
- Kiểm tra entry value chứa tenant/resource ID đúng trước khi dùng.
- Không cho caller lựa chọn arbitrary cache region/key prefix.
- Phân tách public/private caches và có schema version để tránh cross-deploy collisions.

### 20.2. Header/query normalization có thể lệch giữa CDN và origin

CDN key theo raw query order hoặc một tập headers khác với origin; nếu origin response phụ thuộc một param bị CDN bỏ qua, shared cache có thể lưu nhầm biến thể. Cần test cache key policy từ bên ngoài tới trong, bao gồm role, locale, currency, tenant và cookies khi response cho phép caching.

### 20.3. Cache deserialization là vùng dữ liệu cần coi không đáng tin tuyệt đối

Cache value có thể bị corruption, serializer mismatch hoặc bị một writer sai credential ghi đè. Validate schema, type và size; hạn chế polymorphic deserialization không kiểm soát và không dùng cached field để thực thi code/SQL tùy ý. Một bản cache deserialize thành công **không tự làm giá trị trở thành authoritative**.

## 21. Source/authorization service chậm: fail-closed nhưng không gây bão tải

Giả sử Redis chứa invoice mới, nhưng dịch vụ ACL timeout 500 ms. Nếu ứng dụng bỏ qua ACL để trả cache nhanh, một sự cố IAM đã biến thành khả năng vượt quyền. Nếu mỗi request lại retry ACL vô hạn, hệ có thể sụp cả hai tầng.

### 21.1. Phân loại tình huống trước khi chọn fallback

| Data cache | Authorization source | Policy | Hành vi phù hợp |
| --- | --- | --- | --- |
| Fresh | Trả ALLOW hiện hành | Hợp lệ | Có thể trả sau kiểm tra scope và field |
| Fresh | Trả DENY | Hợp lệ | Không trả body dù cache hit |
| Stale | Trả ALLOW nhưng data quá hard age | Hợp lệ | Không trả stale sai hạn; tải mới hoặc degraded |
| Fresh | Timeout/UNKNOWN | Yêu cầu revalidate nghiêm ngặt | Không trả body; trả lỗi xác minh quyền |
| Stale | Timeout/UNKNOWN | Quyền nhạy cảm | Không ghép hai nguồn stale thành ALLOW |
| Fresh | Cached ALLOW còn lease được phép | Contract có bounded revocation lag | Có thể dùng trong giới hạn **đã chấp thuận** |
| Wrong tenant | Bất kỳ | Không hợp lệ | Reject + ghi incident/telemetry |

Điểm quan trọng: **Không phải mọi timeout ACL đều biến thành `403`.** Nếu không xác minh được vì hạ tầng lỗi, response 503 có thể phản ánh rõ hơn; nhưng dữ liệu vẫn phải được giữ kín.

### 21.2. Cache dữ liệu và cache chính sách có failure budget riêng

```text
request deadline:          700ms
ACL verification budget:  100ms
Data cache read budget:    50ms
Source fallback budget:   400ms
Response reserve:          50ms
Remaining guard:          100ms
```

Các con số chỉ minh họa. Khi IAM timeout, không chạy data loader đắt đỏ nếu cuối cùng không có quyền để sử dụng response. **Authorization check trước expensive read** có thể giảm lãng phí tài nguyên, nhưng phải thiết kế đường lấy ACL metadata tối thiểu để không leak dữ liệu hoặc tạo vòng lặp auth.

### 21.3. Bảo vệ IAM khỏi cache-bypass storm

Khi cache permission bị invalidated đồng loạt sau một revoke, hàng nghìn request có thể gọi IAM. Có thể dùng per-policy-key single-flight, giới hạn số ACL lookups đồng thời và rate limit. Với quyền nhạy cảm, nếu IAM hết budget, từ chối/503 **thay vì mở rộng ALLOW stale**.

**Đừng dùng cùng một circuit breaker cho IAM và invoice data source**: failure của data source và failure của policy source cần chiến lược khác nhau.

## 22. Java: diễn đạt quyết định quyền với version và expiry

Một kết quả authorization cache có thể mang metadata:

```java
import java.time.Instant;
import java.util.Objects;

enum AccessDecision {
    ALLOW,
    DENY,
    INDETERMINATE
}

record AccessEvidence(
    String tenantId,
    String subjectId,
    String resourceId,
    String action,
    AccessDecision decision,
    long policyRevision,
    Instant evaluatedAt,
    Instant validUntil
) {
    AccessEvidence {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(subjectId);
        Objects.requireNonNull(resourceId);
        Objects.requireNonNull(action);
        Objects.requireNonNull(decision);
        Objects.requireNonNull(evaluatedAt);
        Objects.requireNonNull(validUntil);
    }
}
```

Hàm phân loại **có cho phép sử dụng evidence hay không**:

```java
final class AccessEvidencePolicy {
    static boolean canUseAllow(
            AccessEvidence cached,
            String authenticatedTenant,
            String authenticatedSubject,
            String resourceId,
            String action,
            long knownPolicyRevisionFloor,
            Instant now) {

        if (cached == null) {
            return false;
        }
        return cached.decision() == AccessDecision.ALLOW
            && cached.tenantId().equals(authenticatedTenant)
            && cached.subjectId().equals(authenticatedSubject)
            && cached.resourceId().equals(resourceId)
            && cached.action().equals(action)
            && cached.policyRevision() >= knownPolicyRevisionFloor
            && now.isBefore(cached.validUntil());
    }
}
```

**Cực kỳ quan trọng:** hàm này chỉ kiểm tra **một evidence trong giới hạn contract**. Nó không tự bảo đảm `knownPolicyRevisionFloor` là revision mới nhất của IAM. Nếu floor bị mất/cũ do Redis failover, predicate có thể vẫn true cho ALLOW đã bị revoke. Với strict revocation, cần lấy floor/decision từ nguồn có authority hoặc fail-closed khi không thể xác thực độ mới.

### 22.1. Vì sao cần action và resource trong key/check?

Quyền `READ` không đồng nghĩa `EXPORT`; quyền trên invoice A không đồng nghĩa invoice B. Tái sử dụng `AccessEvidence(ALLOW)` chỉ theo subject ID là sai.

### 22.2. Không kéo dài `validUntil` khi cache hit

Nếu mỗi lần gọi `canUseAllow` lại đặt `validUntil = now + TTL`, ALLOW có thể sống vô hạn khi IAM đã bị lỗi kéo dài. Một evidence phải hết hạn theo **thời điểm được xác minh**; chỉ một lần revalidation thành công và theo policy mới được cập nhật TTL.

### 22.3. Clock skew và epoch

`Instant` có thể lệch giữa pods; đánh giá hệ thống yêu cầu đồng bộ clock, biên an toàn hoặc lease semantics. Nếu dùng epoch/policy revision monotonic, epoch cần được quản lý từ nguồn có thẩm quyền và không bị “reset” qua deploy/failover khiến ALLOW cũ hợp lệ trở lại.

## 23. “Dữ liệu vừa đổi chủ” là một bài toán version kép

Invoice `INV-42` từ owner A chuyển sang owner B:

```text
Invoice data revision   101 -> 102
Resource ACL revision    70 -> 71
```

Khi một reader có snapshot data revision 101 và ACL decision revision 70, nó có thể trả sai chủ sở hữu. Chỉ invalidate data mà quên ACL, hoặc chỉ invalidate ACL mà vẫn dùng resource metadata cũ, có thể gây kết quả không nhất quán.

### 23.1. Phân biệt authority của hai phiên bản

- `dataRevision` do DB invoice hoặc service chủ sở hữu resource phát.
- `aclRevision` do policy/ownership service có thẩm quyền phát.
- `cacheGeneration` dùng để đổi thế hệ key/schema hoặc invalidate theo miền.

Không thể so sánh `dataRevision 102` với `aclRevision 71` theo nghĩa lớn hơn/nhỏ hơn, vì chúng thuộc **hai trục độc lập**. Khi một thay đổi ownership cần hai service phối hợp, phải thiết kế transactional boundary hoặc workflow/lease rõ ràng.

### 23.2. Invalidation event và late-loader

```mermaid
sequenceDiagram
    participant L as Old loader
    participant DB as Invoice DB
    participant A as ACL service
    participant C as Cache
    L->>DB: Read old owner A, dataRev=101
    DB-->>L: Cached candidate
    A->>DB: Commit owner B, dataRev=102
    A->>C: Invalidate / floor=102
    L->>C: PUT old dataRev=101
    Note over C: Unconditional PUT có thể hồi sinh old ownership
```

Cần conditional publish/fencing theo revision/generation, chặn stale fill sau revoke. Tuy nhiên **chặn ghi lùi data cache vẫn không thay kiểm tra quyền tại ranh giới sử dụng**.

## 24. Batch read, export và asynchronous workflows cũng phải authorize

Các endpoints:

```text
GET /api/invoices/batch?ids=...
POST /api/invoices/export
GET /api/reports/download/{jobId}
SUBSCRIBE /events/invoices
```

có thể bypass đường đọc một invoice thông thường. Một hệ có unit test bảo vệ `GET /invoice/{id}` nhưng export job tải danh sách từ Redis bằng service admin credentials rồi gửi toàn bộ cho caller có thể vẫn lộ dữ liệu.

### 24.1. Export

Ở thời điểm tạo job, kiểm tra caller được phép xuất loại dữ liệu và scope. Khi job chạy sau nhiều phút, chính sách cần xác định:

- Revalidate lại quyền trước query/ghi file?
- Revalidate trước khi cấp download URL?
- Nếu revoke trong lúc job chạy, có cancel và xóa artifact không?
- Export file storage có ACL, TTL và audit phù hợp không?

Đừng dùng cached `isAdmin=true` từ lúc job tạo làm quyền vĩnh viễn để đọc toàn bộ dữ liệu trong background.

### 24.2. Signed URLs/capability tokens

Một URL có chữ ký và thời hạn có thể cấp quyền tải file trong phạm vi được thiết kế. Nếu shareable URL bị lộ, bất kỳ người có URL đều có thể dùng đến khi hết hiệu lực trừ khi có revoke/denylist. Không lưu URL chứa token trong public cache, log hoặc metric labels; cache response không được kéo dài hiệu lực capability.

### 24.3. Event subscriptions

Auth lúc đăng ký WebSocket/SSE không bảo đảm user vẫn có quyền sau 30 phút. Đối với dữ liệu nhạy cảm, phải có cơ chế ngắt subscription khi revoke hoặc revalidate định kỳ/event-driven theo SLA bảo mật.

## 25. Đừng nhầm role-based security với object ownership

```java
@PreAuthorize("hasAuthority('INVOICE_READ')")
public InvoicePublicView getInvoice(UUID id) { ... }
```

Expression này chỉ chứng minh principal có quyền tổng quát `INVOICE_READ`, **chưa chứng minh invoice ID thuộc tenant hay subject được xem**.

### 25.1. Policy có thể là tổ hợp

```text
ALLOW nếu:
  principal đã được authenticate
  AND principal.tenantId == invoice.tenantId
  AND principal có action permission = INVOICE_READ
  AND (
       principal là owner được cấp quyền
       OR principal thuộc team được chia sẻ
       OR principal là auditor được cấp scope rõ ràng
  )
  AND invoice.classification <= principal.clearance
  AND membership/ACL còn hiệu lực
```

Không dùng `role == ADMIN` để bỏ qua mọi điều kiện nếu doanh nghiệp không định nghĩa quyền đó.

### 25.2. Không tin resource ID ẩn trong request path

Một user có thể đổi `/invoice/42` thành `/invoice/43`. ID khó đoán, UUID, Base64 hay hash **không thay authorization**. Object-level access phải được test bằng ID thuộc subject khác.

### 25.3. Dữ liệu mềm xóa/archived

Một invoice đã bị chuyển sang `REDACTED` hoặc `ARCHIVED` có thể yêu cầu chính sách xem khác. Cache state cũ `status=ACTIVE` không chứng minh được phép xem sau thay đổi; cần version/authoritative state.

## 26. Audit quyết định không được leak nội dung nhạy cảm

Trong incident, cần biết ai cố truy cập resource nào, policy version nào cho phép/từ chối, và response đi từ cache tầng nào. Tuy nhiên log toàn:

```text
Principal bearer token
Invoice bank details
Raw Redis value
Authorization cookie
Full query params chứa PII
```

vừa tăng rủi ro vừa làm compliance khó hơn.

### 26.1. Cấu trúc audit tối thiểu

```json
{
  "eventType": "RESOURCE_ACCESS_DECISION",
  "requestId": "req-83",
  "subjectRef": "pseudonymous-subject-ref",
  "tenantRef": "tenant-scope-ref",
  "resourceType": "INVOICE",
  "action": "READ",
  "decision": "DENY",
  "reasonCode": "MEMBERSHIP_REVOKED",
  "policyRevision": 52,
  "cacheTier": "L1",
  "cacheOutcome": "HIT",
  "timestamp": "2026-12-05T03:00:00Z"
}
```

Đây là schema minh họa. `subjectRef` và `tenantRef` có thể vẫn là dữ liệu cá nhân nếu có thể liên kết lại, nên cần access controls/retention/audit phù hợp. Không log raw invoice payload.

### 26.2. Access denied không nên cho phép timing oracle tùy ý

Nếu yêu cầu invoice không tồn tại trả nhanh 404, invoice tồn tại nhưng cấm trả chậm 403, attacker có thể suy resource tồn tại bằng timing, dù body không lộ. Có thể áp response policy đồng nhất/giảm thông tin, nhưng **không hứa timing constant-time cho mọi HTTP call**; threat model và khối lượng yêu cầu quyết định mức cần thiết.

## 27. Security tests phải ép cache HIT trước khi đổi principal

Một unit test chỉ xác minh cache miss bị từ chối là chưa đủ. Rủi ro đặc trưng nằm ở:

```text
1. A có quyền -> gọi API -> cache populated.
2. Revoke A hoặc đổi sang B không có quyền.
3. B/A gọi lại cùng key -> cache hit.
4. Response không được chứa dữ liệu.
```

### 27.1. Test case matrix

| Trạng thái cache | Caller | Policy | Kết quả |
| --- | --- | --- | --- |
| Miss | A | ALLOW | Được đọc + cache populate |
| Hit | A | ALLOW | Được đọc đúng field |
| Hit | B khác tenant | DENY | Không body dù value có |
| Hit | A vừa bị revoke | DENY revision mới | Không body |
| Hit | A role hạ cấp | ALLOW object, DENY sensitive field | Public fields only |
| Stale | A | ACL source timeout | Fail-closed nếu strict policy |
| Hit | A | ALLOW nhưng cached entry tenant B | Reject + incident |
| Hit | A | ALLOW nhưng stale schema | Invalidate/fail, không deserialize mù |
| Negative cache | B | DENY cũ, sau grant | Revalidation/TTL theo availability contract |
| Source fallback | B | DENY | Không query/serve unauthorized body |

### 27.2. Test cache key độc lập với quyền

Nếu cache key chứa `tenantId` do controller nhận từ path, thử gửi principal tenant A nhưng path tenant B. **Hệ thống phải từ chối**, không chỉ tạo key B rồi xem cache có gì.

### 27.3. Test trực tiếp service boundary, không chỉ controller

Các service có thể được gọi qua async jobs, GraphQL resolvers, REST, messaging, scheduled tasks và test harness. Tách authorization vào một boundary service được mọi public/internal entry point sử dụng; test rằng không có đường trực tiếp gọi raw cache reader rồi serialize value cho caller.

## 28. JUnit: kiểm tra cached ALLOW không sống quá quyền hiện hành

Dùng `AccessEvidencePolicy` ở mục 22 và một thời điểm cố định để test ranh giới:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class AccessEvidencePolicyTest {
    private final Instant t0 =
        Instant.parse("2026-12-05T03:00:00Z");

    private final AccessEvidence allow = new AccessEvidence(
        "tenant-X",
        "subject-A",
        "INV-42",
        "READ",
        AccessDecision.ALLOW,
        51L,
        t0,
        t0.plusSeconds(15));

    @Test
    void allowsWithinApprovedLeaseWhenRevisionIsCurrent() {
        assertTrue(AccessEvidencePolicy.canUseAllow(
            allow, "tenant-X", "subject-A", "INV-42", "READ",
            51L, t0.plusSeconds(10)));
    }

    @Test
    void rejectsRevokedPolicyRevisionEvenBeforeTtlExpires() {
        assertFalse(AccessEvidencePolicy.canUseAllow(
            allow, "tenant-X", "subject-A", "INV-42", "READ",
            52L, t0.plusSeconds(2)));
    }

    @Test
    void rejectsAtExactExpirationBoundary() {
        assertFalse(AccessEvidencePolicy.canUseAllow(
            allow, "tenant-X", "subject-A", "INV-42", "READ",
            51L, t0.plusSeconds(15)));
    }

    @Test
    void rejectsWrongSubjectActionResourceOrTenant() {
        assertFalse(AccessEvidencePolicy.canUseAllow(
            allow, "tenant-X", "subject-B", "INV-42", "READ",
            51L, t0.plusSeconds(1)));
        assertFalse(AccessEvidencePolicy.canUseAllow(
            allow, "tenant-X", "subject-A", "INV-42", "EXPORT",
            51L, t0.plusSeconds(1)));
        assertFalse(AccessEvidencePolicy.canUseAllow(
            allow, "tenant-X", "subject-A", "INV-43", "READ",
            51L, t0.plusSeconds(1)));
        assertFalse(AccessEvidencePolicy.canUseAllow(
            allow, "tenant-Y", "subject-A", "INV-42", "READ",
            51L, t0.plusSeconds(1)));
    }
}
```

Đây là unit test **tính hợp lệ của evidence đã nhận**. Nó không chứng minh `knownPolicyRevisionFloor` luôn mới. Test thực tế còn phải kiểm tra floor retrieval/replication/durability và hành vi khi IAM unavailable; không báo bảo mật đạt chỉ vì phép so sánh revision chạy đúng.

### 28.1. Test fail-closed khi nguồn revision không sẵn sàng

```text
Given:
  Cached ALLOW rev=51, chưa quá validUntil.
  IAM policy floor không thể kiểm chứng và endpoint STRICT.

When:
  Caller yêu cầu read invoice.

Then:
  Không trả body từ Redis/Caffeine.
  Không biến UNKNOWN thành ALLOW.
  Response degraded/error theo contract;
  telemetry ghi policy-unavailable, không log invoice value.
```

Nếu một domain chấp nhận **authorization lease** ngắn hạn ngay cả khi IAM tạm outage, phải ghi rõ security agreement và expiry. Đừng dùng giả định đó cho mọi resource.

## 29. Integration test Spring Security và Spring Cache

Một integration suite cần dùng Spring ApplicationContext thật với method-security, cache manager, security filter chain và principal đã xác thực. Test qua controller/API hoặc boundary service được quản lý bởi Spring.

### 29.1. Cache miss rồi hit cùng user

```text
Setup:
  Tenant X có invoice INV-42.
  User A có READ, policyRevision=51.
  Clear đúng test cache region.

Action:
  A GET /api/invoices/INV-42 lần đầu.
  A GET cùng URL lần thứ hai.

Assert:
  Hai response đúng fields/schema.
  Snapshot loader/source được gọi 1 lần nếu cache hit đúng;
  accessPolicy.requireCanReadInvoice được gọi cả 2 lần.
  Không lộ internalMemo cho public view.
```

### 29.2. Revoke sau cache hit

```text
Setup:
  Sau test trước, Redis chứa invoice snapshot.

Action:
  Admin revoke READ của A, commit policyRevision=52.
  A GET cùng URL trong một request mới.

Assert:
  Response không chứa invoice body.
  Không có cached ALLOW rev=51 được chấp nhận.
  Data cache có thể vẫn chứa invoice và không bị trả ra.
  Audit reason chính xác nhưng không log raw body.
```

Không để request thứ ba đi qua logic giả cache miss: phải **xác minh trong test Redis/Caffeine đang hit** hoặc ít nhất snapshot reader không gọi source nữa. Nếu test xóa tất cả caches sau revoke rồi chỉ kiểm tra miss, nó chưa bắt được lỗi quan trọng nhất.

### 29.3. Test hai tenants cùng invoice ID

```text
Tenant X: invoice ID=42 -> amount=1.200.000
Tenant Y: invoice ID=42 -> amount=9.000.000

A thuộc X -> GET /invoice/42 -> nhận 1.200.000
B thuộc Y -> GET /invoice/42 -> nhận 9.000.000
A cố truyền X-Tenant-Id: Y -> DENY
B cố xem invoice X -> DENY
```

Nếu key thiếu tenant và cache hit trả amount sai, test phải fail. Không chọn các IDs luôn khác nhau giữa tenant trong fixture vì sẽ vô tình che lỗi collision.

### 29.4. Test field-level role downgrade

```text
A role = AUDITOR:
  được đọc internalNote trong response đã cá nhân hóa.

Downgrade A to VIEWER:
  vẫn đọc được invoice, không được đọc internalNote.

Assert:
  Không dùng lại rendered AUDITOR response từ cache.
  Snapshot raw có thể giữ để project VIEWER response.
```

Đặc biệt quan trọng nếu service cache **DTO theo user**: user ID không thay khi role thay, nên cache key `userId:invoiceId` vẫn va vào entry chứa field cũ nếu thiếu policy revision/invalidation.

### 29.5. Kiểm tra thứ tự Spring advisors bằng hành vi

Không suy từ thứ tự annotations trong mã nguồn. Test với method được gắn `@PreAuthorize` và `@Cacheable` trong cấu hình thực: populate cache dưới principal được phép, sau đó gọi bằng principal bị cấm, assert denied. Bất kể thứ tự advisors hiện tại ra sao, **không dựa duy nhất vào hành vi tình cờ** nếu nhiều code paths bypass annotations; boundary tách riêng vẫn là cấu trúc dễ audit hơn.

## 30. Security test cho distributed cache và stale permission

### 30.1. Pod A revoke, Pod B vẫn L1 hit

```text
Given:
  Pod A và B có Caffeine cache local.
  B đã cache invoice và ALLOW rev=51.

When:
  Admin revoke trên A, policyRevision=52 commit.
  Pod B bị mất pub/sub event, sau đó phục vụ request.

Expected:
  Đường STRICT không chấp nhận ALLOW 51 nếu
  không kiểm chứng được revision hiện tại.
  Không trả invoice cho subject đã bị revoke.
```

Nếu kiến trúc chấp nhận bounded revocation delay, test phải đo **delay tối đa được thỏa thuận** thay vì lặng lẽ chấp nhận một TTL bất kỳ.

### 30.2. Redis failover làm mất revision floor

```text
Cached ALLOW rev=51.
Admin revoke -> rev=52.
Redis failover trả lại floor=51 hoặc missing.

Expected:
  Strict endpoint không coi missing/cũ floor là
  bằng chứng rev=51 vẫn hiện hành.
  Revalidate với authoritative source hoặc deny temporarily.
```

### 30.3. Out-of-order events

```text
PolicyChanged(rev=52) được áp dụng.
PolicyChanged(rev=51) đến muộn vì retry.

Expected:
  Không hạ floor từ 52 về 51.
  Không re-enable cached ALLOW từ revision cũ.
```

Khi nhiều grant/revoke events xảy ra trong thời gian ngắn, consumer phải idempotent và tôn trọng thứ tự có thẩm quyền. So sánh timestamp trên đồng hồ producer không đủ nếu đồng hồ lệch.

### 30.4. Cache key/schema migration

Một deploy đổi key `invoiceSnapshotV2` sang `V3`. Test rằng key V2 không được deserialize vào V3 với quyền/field policy mới hoặc bị route qua một fallback “legacy” không kiểm tra scope. Nếu cần hỗ trợ migration, có explicit schema validation, TTL ngắn và xóa vùng cũ có kiểm soát.

## 31. Kiểm thử HTTP CDN/proxy và browser cache

Trong staging có CDN/proxy thật:

1. Dùng account A gọi endpoint private; xác nhận response `Cache-Control` đúng và không được shared cache lưu/tái sử dụng.
2. Gọi cùng URL bằng account B (khác tenant), xác minh không thấy response A.
3. Test với cookie session, Authorization bearer, thay request header và CDN key normalization theo cấu hình thực.
4. Test 304/ETag trên representation đã thay quyền; không cho authorization bị bỏ qua do validator.
5. Đăng xuất hoặc revoke account A rồi reload/back/forward; đánh giá response có bị lưu ở browser/offline storage không theo threat model.
6. Test CDN purge/invalidation sau data classification chuyển từ public sang private.

### 31.1. Đừng tin header origin nếu CDN override

Một controller trả `Cache-Control: no-store` nhưng CDN có rule “cache everything” cấu hình sai vẫn có thể tạo sự cố. Kiểm tra **request/response thực đi qua edge**, access logs/status của CDN và response headers cuối cùng; policy app và policy CDN đều phải được review.

### 31.2. Không cache response chứa `Set-Cookie` theo thói quen

Response gắn session state hay personalization cần policy riêng. `Set-Cookie` không đơn giản thay cho `no-store` trong mọi shared cache vendor, và một cấu hình CDN cache rules rộng có thể ghi response nhạy cảm. Phân loại endpoint theo body/headers, không dựa vào GET/POST.

### 31.3. Download và range requests

File chứa dữ liệu nhạy cảm có thể được phân phối qua HTTP range requests, CDN object storage hoặc pre-signed URLs. Kiểm tra authorization ở điểm cấp quyền tải và theo contract về thu hồi, không chỉ ở endpoint hiển thị metadata file.

## 32. Redaction và data minimization giúp giảm blast radius

Một hệ lưu full entity vào Redis vì “có thể cần dùng sau” đang tăng phạm vi rủi ro. Cần hỏi:

- Có thể cache một **sanitized snapshot** chỉ đủ cho read path không?
- Có thể tách phần PII vào store/region có security controls mạnh hơn?
- Có thể cache chỉ identifiers/public metadata và lấy field nhạy cảm ở nguồn khi caller được phép?
- Có thể giảm retention hoặc tránh ghi dữ liệu vào L1 heap dumps?
- Data backup/replica chứa bản cũ bị xóa theo policy nào?

### 32.1. Tính năng cache và privacy deletion

Một người yêu cầu xóa/correct dữ liệu không thể chỉ xử lý ở database rồi coi cache TTL sẽ tự hết. Cần xác định data copies trong Redis, Caffeine, CDN, browser, object storage, backups và search indexes theo chính sách pháp lý/nội bộ. Không hứa “xóa tức thì mọi bản sao” nếu có backups không thể xoá chọn lọc ngay; phải có policy retention, revocation/access denial và kế hoạch purge được đánh giá.

### 32.2. Masking không đồng nghĩa encryption

Redaction ở response loại field khỏi output, còn encryption at rest/in transit bảo vệ dữ liệu ở storage/network. Hai việc bổ trợ nhưng không thay thế nhau. Một dịch vụ có quyền giải mã toàn bộ raw cache vẫn phải thực hiện field-level authorization trước khi trả.

## 33. Chọn nơi đặt kiểm tra quyền theo lớp dữ liệu

| Tầng | Vai trò bảo mật | Không được giả định |
| --- | --- | --- |
| Gateway | Authentication coarse-grained, rate limiting, routing | Một token hợp lệ cho phép đọc mọi resource |
| Spring Controller | Xác thực request input, chọn trusted principal | Một request GET luôn public |
| Authorization boundary service | Object/action/field permission theo policy có hiệu lực | Cache hit đã chứa ALLOW |
| Cache adapter | Key scoping, metadata validation, size/schema guard | Redis ACL là per-user authorization |
| Repository/DB | Tenant predicate/RLS/row visibility và transaction correctness | ORM query cache tự hiểu mọi session policy |
| Response projector | Chỉ xuất fields được phép, kiểm tra representation | Raw entity serializer tự loại sensitive fields |
| CDN/browser | HTTP caching rules, no-store/private, Vary/ETag | Header origin không thể bị override |
| Background/export | Service principal, job/user scope, reauthorization | Quyền lúc enqueue luôn tồn tại lúc download |

**Defense in depth** nghĩa là một bug ở cache key không lập tức tạo leak vì boundary và value scope vẫn kiểm tra; một bug ở controller không nhất thiết mở toàn database vì repository vẫn có tenant filter/RLS. Tuy nhiên nhiều lớp không phải lý do bỏ quyền ở lớp chính.

## 34. Observability: đo được cache có phục vụ đúng quyền hay không?

Một dashboard chỉ có hit rate, latency và Redis memory không thấy các lỗi bảo mật. Nên thiết kế telemetry theo **từng quyết định quyền và đường sử dụng dữ liệu**, nhưng không làm rò dữ liệu thêm.

| Nhóm | Metric/quan sát gợi ý | Ý nghĩa |
| --- | --- | --- |
| Authorization | `access_decision_total{action,resource_class,result}` | ALLOW/DENY/INDETERMINATE theo nhóm |
| Cache + auth | `cache_authz_checked_total{tier,outcome}` | Hit/miss có chạy boundary không |
| Security | `cache_scope_mismatch_total{region}` | Snapshot sai tenant/resource |
| Field policy | `field_redaction_applied_total{view_type}` | Response qua projection/redaction |
| Revocation | `authz_policy_revision_lag_seconds` | Độ trễ policy/revocation |
| Stale evidence | `stale_allow_rejected_total{reason}` | ALLOW cũ bị từ chối |
| Source | `authz_source_timeout_total` | Policy service không xác minh được |
| Cache invalidation | `cache_invalidation_lag_seconds{region}` | Event tới cache chậm |
| Data correctness | `data_revision_mismatch_total{region}` | Cached data không đủ revision |
| Edge | CDN cache status, unauthorized response test | Shared/private response có bị cache không |
| Audit | `sensitive_resource_access_total{action,result}` | Có thể điều tra truy cập bất thường |

Các tên trên là **gợi ý**, không có nghĩa Spring Security/Micrometer/Redis tự phát các metric này. Không gắn raw userId, email, invoice ID, access token hay full Redis key làm metric labels; cardinality và privacy risks rất cao.

### 34.1. Invariant giám sát quan trọng nhất

```text
For each protected response:
  the identity is authenticated
  AND the authorization boundary was executed
  AND the decision is usable under the policy contract
  AND the response fields/scope are authorized
```

Không nhất thiết log đủ raw identifiers cho mọi request. Có thể dùng tracing sampling, decision IDs, kiểm thử synthetic principals/tenants và audit data retention phù hợp.

### 34.2. Một hit ratio cao không chứng minh hệ thống an toàn

`Cache hit rate = 99%` có thể đạt bằng cách bỏ qua mọi ACL lookup. Đó là **hiệu năng sai**. Đặt SLO về xác minh quyền và thu hồi, rồi tối ưu lookup/caching trong phạm vi đó, không cắt authorization để cải thiện p99.

### 34.3. Không biến security telemetry thành DoS

Ghi audit đồng bộ đầy đủ cho mọi hot cache hit có thể tăng latency và overload logging service. Chọn event classes bắt buộc, buffering/durable logging phù hợp, sampling cho performance traces và alert có ngưỡng. Với truy cập critical cần audit bền, phải xác định fail behavior nếu audit sink không sẵn sàng.

## 35. Runbook khi phát hiện cache làm lộ dữ liệu

### 35.1. Pha 1 — Chặn đường lộ và bảo toàn bằng chứng

1. Phân biệt endpoint, cache region, tenant/resource scope và các principal bị ảnh hưởng.
2. Nếu có bằng chứng sai quyền, **chặn/bypass đường cache không an toàn** hoặc tắt endpoint có kiểm soát; không ưu tiên hit rate.
3. Kiểm tra có xảy ra tại CDN/browser, Spring Cache, Redis L2 hay Caffeine L1, có cả batch/export không.
4. Bảo vệ logs/traces liên quan theo incident process; **không chép raw PII ra ticket/chat công khai**.
5. Ngăn tiếp tục lộ trong khi điều tra, kể cả response personalized còn ở CDN.

### 35.2. Pha 2 — Xác định nguyên nhân và phạm vi

```text
Questions:
  Auth check inside cached method body?
  Did AOP advisors execute on cache HIT?
  Was request tenant taken from authenticated principal?
  Was key missing tenant/user/role/policy revision?
  Was cached object a raw entity or viewer-specific response?
  Did permission revoke reach all pods and all caches?
  Did a loader write back stale ACL/data after invalidation?
  Did CDN serve a private response as public?
  Did an export/background job bypass boundary?
```

Đối chiếu dataRevision, policyRevision, event offsets và cache region/provider. Một value sai trong cache chưa chứng minh nó đã được tiết lộ; cần điều tra request history theo phạm vi cho phép mà không làm thêm rò rỉ.

### 35.3. Pha 3 — Khắc phục đúng phạm vi

- Đưa authorization ra boundary **không được cache short-circuit**.
- Sửa key scoping/canonical encoding nếu cross-tenant collision.
- Invalidate cached decisions và personalized responses; giữ raw data snapshot nếu an toàn và cần thiết.
- Thêm version/epoch guard và durable event replay nếu revoke lag.
- Sửa HTTP `Cache-Control`/CDN rules để response private không được shared-cache.
- Cập nhật policy projection/DTO allowlist, không trả raw entity.
- Thêm regression tests hit/miss/revoke/tenant/role/cross-pod.

**Đừng chỉ `FLUSHALL` Redis rồi coi đã sửa:** xóa cache có thể tạm thời làm request miss và che lỗi, nhưng khi cache được populate lại, bug boundary vẫn tồn tại. Đồng thời flush có thể tạo stampede, làm DB/IAM quá tải.

### 35.4. Pha 4 — Xác nhận đóng sự cố

```text
Criteria:
  Reproduce original exploit -> now denied on HIT and MISS
  Revoked A -> no protected body
  Tenant B -> cannot see tenant A data
  Role downgrade -> sensitive fields omitted
  CDN/browser response policy verified
  No stale authorization ALLOW can bypass current policy
  Caffeine/Redis multi-pod behavior verified
  Audit and privacy response handled by responsible teams
```

Nếu đã tiết lộ dữ liệu nhạy cảm, cần áp quy trình thông báo/xử lý bảo mật theo nghĩa vụ pháp lý và chính sách tổ chức. Bài kỹ thuật này không thay quy trình điều tra sự cố dữ liệu của doanh nghiệp.

## 36. Bài thực hành: API tài liệu nội bộ nhiều tenant

### 36.1. Yêu cầu

Một hệ thống lưu `Document`:

```text
Document:
  documentId
  tenantId
  ownerId
  classification = PUBLIC | INTERNAL | CONFIDENTIAL
  contentRevision
  policyRevision
  title
  body
  internalNotes

Subject:
  subjectId
  tenantId
  roles/teams
  activeMembershipRevision
```

Mục tiêu:

- Đọc tài liệu công khai nhanh qua Caffeine/Redis nếu policy cho phép.
- Đọc tài liệu nội bộ chỉ khi subject thuộc tenant và được cấp action `READ`.
- Nội dung `internalNotes` chỉ xuất cho người có field permission.
- Revoke quyền phải có hiệu lực theo SLO an ninh đã phê duyệt.
- Không chậm cực độ khi IAM tạm lỗi, nhưng không trả sai quyền.

### 36.2. Kiến trúc đề xuất

```mermaid
flowchart TD
    C["Client / Request"] --> G["Authenticated principal"]
    G --> B["DocumentAccessBoundary"]
    B --> A["Policy decision service with revocation contract"]
    A -->|DENY / UNKNOWN strict| X["No body; 403/404/503 by policy"]
    A -->|ALLOW| K["DocumentSnapshotCacheReader"]
    K --> L1["Caffeine L1"]
    L1 -->|miss| L2["Redis L2"]
    L2 -->|miss| DB["Document DB"]
    K --> V["Validate tenant/id/schema/revision"]
    V --> F["Field-level policy projection"]
    F --> O["No-store private response if sensitive"]
    W["Admin revoke/share/unshare"] --> R["ACL commit + outbox"]
    R -. "Revision/invalidation" .-> A
```

### 36.3. Những chỗ không nên cache

Không cache nguyên `DocumentAccessBoundary.view` nếu method body có authorization phụ thuộc user/role mà không được thực thi khi hit. Không cache `approve`/`share` commands có side effects bằng method-result caching. Không lưu `AccessDecision.ALLOW` vô thời hạn cho confidential docs.

### 36.4. Định nghĩa contract rõ

```text
PUBLIC:
  Không có quyền cá nhân, nhưng cần kiểm tra
  trạng thái public/private đã publish mới nhất theo policy.

INTERNAL:
  Tenant + membership required; bounded revocation lag?
  Nếu bounded lag: thời gian tối đa phải được phê duyệt.

CONFIDENTIAL:
  Explicit permission; fail-closed khi không có evidence hiện hành.
  Không dùng stale ALLOW ngoài hợp đồng.

EXPORT:
  Authorization riêng, có thể cần re-check trước download.
```

### 36.5. Bài test phải viết

1. User A cache tài liệu INTERNAL của tenant X, B tenant Y gọi cùng document ID: B bị từ chối.
2. A bị revoke nhưng Redis còn data fresh: A không nhận body.
3. A bị hạ vai trò, vẫn được đọc body nhưng không thấy `internalNotes`.
4. IAM timeout khi A yêu cầu CONFIDENTIAL: không trả body từ Caffeine.
5. Pod B không nhận revoke event: theo strict policy, không dùng cached ALLOW cũ.
6. Cache key có `tenantId` chứa ký tự `:` hoặc Unicode khác normalization: không collision.
7. Document chuyển từ PUBLIC sang CONFIDENTIAL: CDN không dùng bản PUBLIC cũ sau giới hạn mà contract yêu cầu.
8. Export job tạo trước revoke, download sau revoke: hành vi đúng theo chính sách reauthorization.
9. Redis cache chứa entry sai `tenantId` do test injection: reader không serialize body.
10. 10.000 requests cùng cần check policy: có bounded concurrent IAM lookups, không fail-open vì overload.

### 36.6. Chỉ số nghiệm thu

```text
Unauthorized body exposures       = 0 in test scenarios
Cross-tenant data exposures       = 0
Field-level disclosure violations = 0
Revocation lag                    <= approved security contract
ACL outage                        -> no unauthorized fallback
Client p95/p99                    meets SLO for allowed reads
Redis/DB/IAM QPS                  within tested capacity
```

Không có số TTL/revocation lag mặc định đúng cho mọi tài liệu. Chính sách confidential có thể yêu cầu xác minh trực tiếp mỗi request, còn public content có thể không cần ACL cá nhân.

## 37. Những nhầm lẫn phổ biến

| Nhầm lẫn | Hậu quả | Hiểu đúng |
| --- | --- | --- |
| “Cache hit = đã được authorize trước đó.” | Trả dữ liệu sau revoke | Reauthorize theo contract mỗi lần dùng |
| “Đã thêm tenant vào key nên an toàn.” | Tenant do client giả, key collision | Trusted principal + boundary + value check |
| “UUID không đoán được thì không cần ACL.” | ID bị lộ qua log/link | Object-level authorization vẫn cần |
| “`@Cacheable` chứa code check quyền nên cache an toàn.” | Hit bypass method body | Boundary riêng không bị short-circuit |
| “`@PreAuthorize` ở cùng method chắc luôn chạy trước cache.” | Có thể phụ thuộc advisor ordering/config | Test hit/miss và tách boundary |
| “Role READ đồng nghĩa xem mọi invoice.” | Lộ đối tượng khác owner/tenant | Role + resource ownership/policy |
| “User-specific key sửa mọi lỗi revocation.” | User cũ còn ALLOW | Policy version/invalidation/revalidation |
| “Cached DENY và ALLOW có TTL như nhau cho tiện.” | Revocation chậm quá mức | TTL theo security policy |
| “Token chưa hết hạn nên quyền không thể bị thu hồi.” | Trái với token revocation contract | Kiểm tra hiệu lực policy/token phù hợp |
| “ACL source timeout thì dùng cache ALLOW cũ vô hạn.” | Fail-open lúc incident | Fail-closed nếu không có lease hợp lệ |
| “Redis ACL giúp kiểm tra quyền user.” | App credential chung thấy mọi data | Redis ACL là service access, không per-user authz |
| “Caffeine L1 tự nhận revoke event từ mọi pod.” | Pod offline còn decision cũ | Epoch/TTL/reconcile, strict boundary |
| “Cache xóa invoice khi ACL đổi là đủ.” | Cached ALLOW vẫn còn | Tách data và policy caches |
| “Stale-if-error áp được cho mọi response.” | Lộ quyền/giá trị đã thu hồi | Domain policy và hard validity |
| “Trả 304 không cần authorization.” | Xác nhận representation cấm | Auth vẫn chạy trên conditional GET |
| “`Vary: Authorization` khiến response public an toàn.” | CDN chia sẻ nhầm | Không public hóa response riêng tư |
| “`private` nghĩa không cache ở browser.” | Máy dùng chung còn bản copy | `no-store` nếu dữ liệu nhạy cảm |
| “List count không có PII nên luôn public.” | Rò số lượng resource bí mật | Authorization cả aggregate |
| “Đã chặn một GET nên export cũng an toàn.” | Background job bypass boundary | Test mọi entry point và download |
| “Serializer tự chặn field mới nhạy cảm.” | Auto expose internal field | DTO allowlist + field policy |
| “Hash raw token thành cache key là vô hại.” | Token/key có thể bị log, brute force | Không đưa secret vào key |
| “Xóa Redis là xoá mọi bản sao.” | Caffeine/CDN/backups còn dữ liệu | Xác định mọi replica và retention |
| “Event revoke đã publish nghĩa mọi cache lập tức biết.” | Consumer lag/offline | Revocation SLA + durable propagation |
| “Ghi log cả cache body giúp debug incident.” | Tạo thêm bản sao PII | Audit metadata tối thiểu |
| “Một test cache miss DENY là đủ.” | Lỗi chỉ xảy ra khi HIT | Test populate-hit-switch-principal |

## 38. Câu hỏi tự kiểm tra

**Câu 1.** Cache hit một hóa đơn có chứng minh user hiện có quyền đọc không?

**Câu 2.** Một method `@Cacheable` chứa `accessPolicy.assertCanRead` trong body. Tại sao có thể không an toàn?

**Câu 3.** Thêm `tenantId` vào cache key có đủ thay thế authorization không? Vì sao?

**Câu 4.** Nếu cùng `invoiceId` tồn tại ở hai tenant khác nhau, cache key nên mang tối thiểu điều gì?

**Câu 5.** User A được phép đọc invoice lúc 10:00, bị revoke lúc 10:01, data cache TTL 10 phút. Lúc 10:02 cần quyết định theo gì?

**Câu 6.** Có nên dùng cached ALLOW khi IAM timeout, chưa rõ quyền có bị thu hồi hay không?

**Câu 7.** Phân biệt `dataRevision` và `policyRevision`.

**Câu 8.** Nếu cached ALLOW revision 51 mà reader biết policy floor đã là 52, có được phục vụ trong TTL không?

**Câu 9.** Một policy ALLOW được xác minh lúc t0, validUntil t0+15s. Tại đúng t0+15s còn được dùng không theo code trong bài?

**Câu 10.** Nếu role của user bị hạ cấp nhưng key response theo `userId:invoiceId` giữ nguyên, rủi ro gì?

**Câu 11.** Phân biệt object-level authorization và field-level authorization.

**Câu 12.** Một cache snapshot có đúng resource ID nhưng `tenantId` sai thì phải làm gì?

**Câu 13.** `@PreAuthorize("hasRole('USER')")` có đủ cho invoice của user khác không?

**Câu 14.** Tại sao không nên trả JPA entity trực tiếp từ cached value?

**Câu 15.** Trong Spring, `this.cachedMethod()` gọi từ cùng bean có thể gặp vấn đề gì?

**Câu 16.** Cache query kết quả 20 invoice IDs có thể rò dữ liệu ra sao nếu không gắn quyền vào predicate/key?

**Câu 17.** Vì sao việc filter danh sách sau pagination có thể tiết lộ thông tin hoặc làm sai phân trang?

**Câu 18.** Hibernate query cache có tự biết mọi session setting PostgreSQL RLS không?

**Câu 19.** `Vary: Authorization` có đủ để đưa response hóa đơn lên shared CDN với `public` không?

**Câu 20.** `Cache-Control: private` khác `no-store` như thế nào trong ngữ cảnh browser cache?

**Câu 21.** Một response `304 Not Modified` cho invoice private có phải vẫn kiểm tra quyền không?

**Câu 22.** Redis ACL bảo vệ đối tượng nào? Nó có giải quyết quyền của end-user không?

**Câu 23.** Điều gì xảy ra nếu Caffeine giữ mutable object rồi một request redacts field bằng cách sửa object in-place?

**Câu 24.** Khi Pod A revoke membership và Pod B offline không nhận event, giải pháp nào giúp không dùng ALLOW cũ?

**Câu 25.** Redis failover làm revision floor biến mất. Có thể coi missing floor = 0 rồi dùng ALLOW cũ cho endpoint STRICT không?

**Câu 26.** Một download job bắt đầu khi user được phép, nhưng quyền bị revoke trước lúc tải file. Cần định nghĩa gì?

**Câu 27.** Mô hình TOCTOU nói gì về khoảng giữa lúc check và lúc trả response?

**Câu 28.** Cache `NOT_FOUND` sau IAM timeout có an toàn không?

**Câu 29.** Một cached response chứa ETag đúng body nhưng quyền user đã đổi. ETag có thay authorization không?

**Câu 30.** Nếu query cache hit rate 99% nhưng có một cross-tenant leak, mục tiêu tối ưu nên là gì?

**Câu 31.** Vì sao log full Redis value hay bearer token trong incident là rủi ro?

**Câu 32.** Test nào phân biệt lỗi “kiểm tra quyền chỉ ở cache miss” với hệ đúng?

### Đáp án gợi ý

1. **Không.** Hit chứng minh có snapshot được lưu; phải kiểm tra permission hiện hành/được phép theo contract mỗi lần dùng.
2. Spring cache interceptor có thể trả giá trị từ cache mà không chạy body, nên không chạy `assertCanRead` khi hit.
3. Không. Key chỉ phân biệt bản sao; subject có thể giả tenant header hoặc không còn quyền.
4. Tenant/workspace scope từ principal tin cậy, resource type/ID và các variants làm đổi body; vẫn cần authorization.
5. Policy/revocation contract tại 10:02, không dựa vào TTL của invoice; với strict revocation, từ chối.
6. Chỉ nếu có authorization lease **còn hiệu lực, được chính sách cho phép**; với strict resource, fail-closed.
7. Data revision đo thay đổi resource; policy revision đo thay đổi membership/ACL, thuộc hai nguồn có thẩm quyền khác nhau.
8. Không, revision 51 không đáp ứng floor 52 dù TTL chưa hết.
9. Không. `now.isBefore(validUntil)` false tại đúng expiry.
10. Response đã project theo quyền cao cũ có thể chứa internal field khi user hiện chỉ còn quyền thấp.
11. Object-level quyết định có được xem record; field-level quyết định field nào được tiết lộ.
12. Reject và ghi security/correctness telemetry; không serialize value đó.
13. Không. Role tổng quát không thay tenant/owner/resource ACL check.
14. Serializer có thể lộ field mới/association, thiếu DTO allowlist và policy per-viewer.
15. Self-invocation có thể bypass Spring AOP interceptors cho caching/method-security trong proxy mode.
16. Cached IDs có thể liệt kê tài nguyên user/tenant không được xem nếu query result key/policy scope không đúng.
17. Count/page có thể lộ số resource bị cấm và tạo page 20 items nhưng chỉ còn 5 sau filter; cần policy-aware paging.
18. Không nên giả định; query cache key có thể không phản ánh context RLS ngoài ORM, cần kiểm thử hoặc tắt cache.
19. Không. `Vary` phân biệt variants, không chứng minh quyền, và `public` cho phép shared caching có thể nguy hiểm.
20. `private` vẫn cho phép private cache trong điều kiện HTTP phù hợp; `no-store` yêu cầu không lưu response.
21. Có. `304` chỉ là conditional representation validation, không cấp quyền.
22. Redis ACL bảo vệ service/client connection/commands/key patterns; end-user authorization vẫn thuộc ứng dụng.
23. Request khác có thể đọc object đã bị mutate; cache chung bị ô nhiễm, thông tin sai/field leak có thể phát sinh.
24. Revalidation/epoch floor từ nguồn đáng tin, bounded lease theo policy, durable catch-up; strict mode fail-closed khi không kiểm chứng.
25. Không. Missing floor không chứng minh ALLOW cũ vẫn hợp lệ; kiểm chứng authoritative hoặc từ chối tạm thời.
26. Contract reauthorization/cancel tại execution/download, expiry và revoke behavior của generated artifact/signed URL.
27. Quyền có thể thay đổi sau check trước khi response được dùng; cần lease/epoch/coordination tùy mức revocation yêu cầu.
28. Không. Timeout là `INDETERMINATE`, không phải xác nhận resource absent.
29. Không. ETag không phải permission check; việc trả 304 cũng phải respect policy.
30. **Dừng leak và sửa authorization correctness** trước; hit rate không biện minh cho cross-tenant exposure.
31. Log là bản sao dữ liệu có quyền truy cập/retention khác; có thể làm lộ secret/PII lần thứ hai.
32. Populate cache dưới A được phép, revoke A hoặc dùng B không có quyền **trên cùng cache hit**, assert không có body.

## 39. Checklist production

### 39.1. Authentication, authorization và boundary

- [ ] Mỗi protected endpoint xác thực principal từ nguồn đáng tin; không dùng raw tenant/role header do client kiểm soát.
- [ ] Authorization xét **subject, action, resource và context**; không chỉ kiểm tra role tổng quát.
- [ ] Authorization được thực thi trước khi **tiết lộ dữ liệu trên mọi cache hit**, không nằm duy nhất trong body của method bị `@Cacheable` short-circuit.
- [ ] Spring Security/Cache advisors và self-invocation được test với cấu hình proxy thực tế.
- [ ] Có trusted internal boundary cho metadata-only policy evaluation nếu cần đọc owner/classification.
- [ ] Ranh giới áp dụng cho REST, GraphQL, batch, export, async jobs, download và WebSocket/subscription khi phù hợp.
- [ ] Object-level và field-level authorization tách rõ; DTO allowlist không trả raw cached entity.
- [ ] Trường hợp 403/404/503 không làm lộ dữ liệu tồn tại hoặc policy details ngoài hợp đồng.

### 39.2. Cache key, state và tenant isolation

- [ ] Key có tenant/resource/variant/policy context khi kết quả phụ thuộc, với encoding canonical không collision.
- [ ] Cache region phân tách public, private data, viewer-specific responses và permission decisions.
- [ ] Cached value có tenant/resource ID, schema và revision để kiểm tra defense in depth.
- [ ] Không để một user key đại diện vĩnh viễn cho role/permissions đã thay đổi.
- [ ] Không dùng raw user ID/secret/token/cookie trong key/log/metric labels không cần thiết.
- [ ] Caffeine giữ immutable snapshot, không chỉnh in-place field redaction trên object dùng chung.
- [ ] Redis ACL/TLS/network restriction theo least privilege; không coi chúng thay được app authorization.
- [ ] Không deserialize tùy ý dữ liệu cache bị ghi sai kiểu/schema; áp dụng type/size guards.

### 39.3. Revocation và consistency

- [ ] Có **revocation latency SLO** theo loại resource; biết khi nào phải strict fail-closed.
- [ ] Positive ALLOW cache có TTL/lease/policyRevision phù hợp; không gia hạn validUntil trên hit.
- [ ] IAM/source timeout không tự chuyển `INDETERMINATE` thành ALLOW.
- [ ] Policy revision floor có nguồn đáng tin; xử lý Redis failover/lost floor/replay.
- [ ] Grant/revoke events có after-commit delivery, idempotency, out-of-order defense và lag monitoring nếu cần.
- [ ] Pod offline/reconnect và Caffeine L1 missed invalidation có reconciliation hoặc revalidation.
- [ ] DataRevision, ACLRevision và cache generation được quản lý riêng; late loader không ghi lùi.
- [ ] Đã xác định TOCTOU/lease behavior cho long-running downloads và streaming.
- [ ] Nếu classification đổi PUBLIC -> PRIVATE, CDN/HTTP caching không tiếp tục chia sẻ response trái hợp đồng.

### 39.4. HTTP, privacy và vận hành

- [ ] Response có dữ liệu nhạy cảm dùng cache policy HTTP phù hợp, thường `no-store`; kiểm tra tại CDN/proxy thật.
- [ ] `Vary`/ETag/304 có đúng variant và **không bỏ authorization** trong conditional requests.
- [ ] Cookie/session/logout và browser/offline storage đã được xét theo threat model.
- [ ] PII trong Redis/Caffeine/log/heap dumps/backups có retention, encryption, access controls và deletion/purge policy.
- [ ] Cache debug/admin endpoints được bảo vệ; không expose raw values/keys.
- [ ] Security audit ghi decision/revision/cache tier nhưng không log full token/payload.
- [ ] Metric labels có cardinality giới hạn, không chứa email/invoice key/subject ID trực tiếp.
- [ ] Khi policy service chậm, có bounded calls và fail-closed; không gây IAM request storm hoặc chấp nhận stale ALLOW vô hạn.
- [ ] Incident runbook ưu tiên chặn leak, xác định blast radius, vá boundary, test hit/miss/revoke và xử lý privacy obligations.

### 39.5. Test bắt buộc

- [ ] Test ALLOW trên miss và hit; assert authorization luôn chạy.
- [ ] Test populate cache dưới user A rồi switch sang user B không có quyền.
- [ ] Test revoke A rồi read trên **hit**, không chỉ miss.
- [ ] Test hai tenant cùng resource ID và key có delimiter/normalization edge cases.
- [ ] Test role downgrade gây thay đổi field set dù user ID không đổi.
- [ ] Test expired ALLOW và minPolicyRevision floor cao hơn cached evidence.
- [ ] Test IAM timeout, circuit open, missing revision floor và Redis failover.
- [ ] Test nhiều pod Caffeine L1 khi một pod không nhận event revoke.
- [ ] Test out-of-order/duplicate revoke events và stale-loader publish.
- [ ] Test Hibernate query cache/RLS/list-count/pagination bằng hai principals khác quyền.
- [ ] Test CDN/browser private response, `304` và sự khác biệt của cookie/authorization headers.
- [ ] Test batch/export/download/job/subscription trước và sau revoke.
- [ ] Test data minimization và serializer field addition khi thay schema.
- [ ] Có security regression suite trên đường API thật, không chỉ test riêng `AccessEvidencePolicy`.

## 40. Kết luận: cache chỉ được tăng tốc truy xuất, không được cấp quyền

Sơ đồ quyết định khái quát:

```mermaid
flowchart TD
    R["Request"] --> I["Authenticate identity và trusted tenant"]
    I --> P["Authorize subject + action + resource + context"]
    P -->|DENY| X["Không tiết lộ nội dung"]
    P -->|UNKNOWN / strict| Y["Fail-closed; 503 hoặc contract-specific"]
    P -->|ALLOW theo evidence hợp lệ| C["Caffeine / Redis / source"]
    C --> V{"Snapshot đúng tenant/id/schema/revision?"}
    V -->|Không| Z["Reject / authoritative re-read"]
    V -->|Có| F["Apply field-level authorization + DTO allowlist"]
    F --> H["Response private/no-store nếu nhạy cảm"]
    A["Revoke/share/change ownership"] --> O["ACL commit + policy revision"]
    O -. "Invalidate / revision floor / replay" .-> P
```

Trong **DATA_CACHING**, một kiến trúc cache chất lượng phải giảm độ trễ và tải nguồn bằng cache key, TTL, eviction, invalidation, chống stampede và dữ liệu phân tán, **nhưng không được đổi tính đúng đắn và quyền truy cập lấy hit rate**. Caffeine L1, Redis L2, Spring Cache, Hibernate query cache và HTTP CDN có thể tối ưu các lớp khác nhau; không lớp nào tự thay công việc **xác thực principal, quyết định quyền tại ranh giới dùng dữ liệu, kiểm tra tenant/resource, lọc field và tuân hợp đồng thu hồi quyền**.

**Điều cần ghi nhớ:** Cache hit là một sự kiện kỹ thuật, không phải một bằng chứng authorization. Khi một resource đã nằm trong cache, người dùng mới vẫn phải chứng minh quyền; người bị revoke không được đọc chỉ vì TTL còn; khi IAM lỗi, ứng dụng không được vô điều kiện dùng ALLOW cũ; và khi dữ liệu đi qua CDN/browser/exports, quyền cần được xem xét tại ranh giới phân phối tương ứng. Hệ thống chỉ thực sự an toàn khi **mọi đường hit/miss/stale/fallback đều cùng chịu chính sách quyền**, được kiểm thử bằng các tình huống nhiều tenant, thay đổi role, revoke, failover và race thực tế.
