# Phân loại dữ liệu nhạy cảm trước khi đưa vào cache

## Mục tiêu học tập

Trong chương **Bảo mật** của module **DATA_CACHING**, câu hỏi đầu tiên không phải “nên dùng Redis hay Caffeine?” mà là **“dữ liệu này có được lưu ở cache không, ở phạm vi nào, trong bao lâu và ai có quyền đọc nó?”**. Cache giúp giảm độ trễ và tải nguồn, nhưng cũng tạo thêm bản sao dữ liệu trong browser, CDN, heap JVM, Redis, bản sao lưu, log hoặc bộ nhớ của các hệ thống quan sát. Một quyết định sai có thể biến một tối ưu hiệu năng thành rò rỉ thông tin, sử dụng quyền đã thu hồi, hoặc không thể đáp ứng yêu cầu xóa dữ liệu.

Module DATA_CACHING hướng đến thiết kế cache key, TTL, eviction, invalidation, chống stampede và cache phân tán; áp dụng Caffeine, Redis, Spring Cache và đo lường vận hành. Bài này đặt **phân loại dữ liệu và ranh giới bảo mật** trước các kỹ thuật đó. Nguyên tắc xuyên suốt: **chỉ cache dữ liệu tối thiểu cần thiết, trong phạm vi được phép chia sẻ, và không để HIT bỏ qua các kiểm tra bắt buộc**.

Sau bài học, bạn có thể:

- Phân loại dữ liệu theo mức **công khai, nội bộ, mật, hạn chế đặc biệt** bằng chính sách của tổ chức, ở cấp trường và cấp representation.
- Nhận diện dữ liệu nhạy cảm như **PII/thông tin nhận dạng cá nhân, tài chính, sức khỏe, credentials, access/refresh token, secrets, thông tin phân quyền**, metadata và dữ liệu suy ra.
- Lập **bản đồ bản sao**: browser/private HTTP cache, CDN/shared cache, Caffeine/JVM, Redis, log/trace/metrics, backup, dump và thiết bị vận hành.
- Đánh giá khi nào **không cache**, khi nào chỉ cache một projection đã giảm nhạy cảm, và khi nào cache tenant-scoped/user-scoped.
- Thiết kế key theo **tenant, principal/visibility scope, resource, locale, query version** mà không để raw token/email/PII lộ trong key và log.
- Phân biệt **hash thường, HMAC, encryption, pseudonymization và anonymization**; không coi SHA-256 là biện pháp ẩn danh đủ cho dữ liệu dễ đoán.
- Tránh các lỗi `@Cacheable` bỏ qua authorization, shared CDN lưu response riêng, negative cache che FORBIDDEN, hoặc stale permissions còn tồn tại sau revoke.
- Chọn **TTL, hard deadline, event invalidation, generation, sourceVersion và xử lý xóa** theo độ nhạy và freshness SLA.
- Tổ chức **TLS, ACL, secrets management, log redaction, backup lifecycle** cho cache backend.
- Viết các ví dụ Java/Spring bảo đảm quyền luôn được kiểm tra và HTTP response phù hợp.
- Thiết kế kiểm thử cross-tenant, cross-user, logout/revoke, HTTP headers, rolling deployment, Redis failure và incident response.

## 1. Vì sao phân loại trước khi cache là một bước thiết kế?

Một ứng dụng có thể lấy dữ liệu từ database rồi lưu vào nhiều tầng:

```mermaid
flowchart LR
    A[(Nguồn dữ liệu)] --> B[Domain/Query service]
    B --> C[Cache Caffeine]
    B --> D[(Redis shared)]
    B --> E[HTTP response]
    E --> F[CDN shared]
    F --> G[Browser private]
    B -.-> H[Logs / traces / metrics]
    D -.-> I[Snapshots / backups / dumps]
```

Không phải đường nào cũng có mặt trong mọi ứng dụng. Điều quan trọng là **dữ liệu được nhân bản thêm**, mỗi bản sao có chủ sở hữu, quyền đọc, TTL và cơ chế xóa khác nhau.

Ví dụ `CustomerEntity` chứa:

```text
customerId
publicDisplayName
email
mobilePhone
billingAddress
passwordHash
passwordResetToken
paymentMethodReference
internalRiskFlags
lastLoginAt
```

Một API chỉ cần `publicDisplayName` để dựng danh sách thành viên. Nếu cache nguyên entity:

- Dữ liệu không cần thiết vẫn tồn tại trên nhiều pod/Redis.
- Serializer hoặc debug log có thể ghi ra trường riêng tư.
- Dữ liệu bị đọc ngoài scope qua key thiếu tenant.
- Đường xóa thông tin hoặc rotate secret phức tạp hơn.
- Việc giữ giá trị cũ sau đổi quyền có thể sai nghiệp vụ.

**Thực hành đúng:** phân loại **từng trường**, sau đó dựng **immutable, tối thiểu, purpose-specific DTO** để cache. Mức nhạy cảm của whole object ít nhất phải phản ánh trường nhạy cảm nhất chưa được loại bỏ.

### 1.1. Câu hỏi phải trả lời trước `@Cacheable`

1. Ai tạo/duy trì dữ liệu? Nguồn nào có thẩm quyền?
2. Những trường nào sẽ được lưu thực tế sau serialization?
3. Người dùng nào có thể thấy chúng, trong điều kiện nào?
4. Cache có thể được dùng chung giữa tenants, accounts, roles hoặc services không?
5. Nếu quyền bị thu hồi, giá trị cũ có được dùng lại không?
6. Có bản sao ở browser/CDN/log/backup ngoài Redis/Caffeine không?
7. TTL và event invalidation có đáp ứng nghĩa vụ lưu giữ/xóa và freshness không?
8. Nếu cache lỗi, fallback có làm lộ dữ liệu hoặc bỏ kiểm tra quyền không?

Nếu không chứng minh được phạm vi an toàn, **không cache giá trị đó ở tầng dùng chung**.

## 2. Phân biệt tính bí mật, tính đúng đắn và khả năng sẵn sàng

Một cache được đánh giá ít nhất theo ba mục tiêu:

| Mục tiêu | Câu hỏi | Ví dụ sai |
| --- | --- | --- |
| **Confidentiality** — bí mật | Ai có thể lấy bản sao này? | User B nhận response profile của User A từ CDN |
| **Integrity** — toàn vẹn/đúng đắn | Value còn đúng nguồn, scope và version không? | Cache entitlement cũ cho phép quyền đã bị revoke |
| **Availability** — sẵn sàng | Cache lỗi có làm cả hệ thống sập không? | Redis timeout khiến mọi request dồn sang DB |

Bảo mật cache không chỉ là “mã hóa Redis”. Một value được mã hóa tốt nhưng **key thiếu tenant** vẫn có thể bị trả cho nhầm người sau khi ứng dụng giải mã. Một response HTTP có `no-store` nhưng controller **không kiểm tra quyền** vẫn là lỗi nghiêm trọng.

### 2.1. Những phần khác ngoài value cũng nhạy cảm

- **Key names** có email, số điện thoại, số hồ sơ, token hoặc mã khách hàng.
- **TTL và sự tồn tại của key** có thể tiết lộ hành vi hoặc trạng thái.
- **Danh sách query IDs** có thể tiết lộ membership của một nhóm kín.
- **Hit/miss timing** có thể tạo kênh suy luận nếu attacker kiểm soát nhiều request.
- **Traces/logs** có thể chứa raw cache keys, serialized payload hoặc exception messages.
- **Cache snapshots/backups** có thể giữ bản dữ liệu đã bị xóa ở ứng dụng.

Vì vậy phân loại cả **value, key, metadata, access pattern và đường vận hành**.

## 3. Mô hình bốn mức phân loại minh họa

Mỗi tổ chức có taxonomy riêng. Bốn mức dưới đây là **khung giảng dạy**, không phải thuật ngữ pháp lý áp dụng bắt buộc ở mọi nơi.

| Mức | Ý nghĩa | Ví dụ | Hướng cache mặc định |
| --- | --- | --- | --- |
| **PUBLIC** | Được công khai cho mọi đối tượng phù hợp | Tài liệu public, logo, danh mục công khai | Có thể browser/CDN/Caffeine/Redis khi representation thật sự shareable |
| **INTERNAL** | Chỉ người/hệ thống nội bộ được phép | Mã cấu hình nội bộ không chứa secrets, taxonomy vận hành | Không shared CDN public; cache server theo service/tenant/role và TTL |
| **CONFIDENTIAL** | Thông tin riêng của tổ chức hoặc người dùng | Email, hồ sơ khách hàng, hợp đồng, giá theo khách | Ưu tiên projection tối thiểu, auth bắt buộc; cân nhắc server-side scope chặt và private/no-store HTTP |
| **RESTRICTED** | Bí mật hoặc dữ liệu tác động cao nếu lộ/sai | Access/refresh token, OTP, secret, khóa mật mã, dữ liệu sức khỏe/tài chính nhạy | Mặc định không dùng cache hiệu năng thông thường; chỉ lưu trong hệ chuyên dụng nếu có yêu cầu và kiểm soát riêng |

**Lưu ý quan trọng:**

- Mức phân loại thực tế **do policy, mục đích và ngữ cảnh** quyết định; cùng một trường có thể thuộc mức khác nhau trong hai sản phẩm.
- Dữ liệu tài chính/sức khỏe có thể chịu thêm quy định ngành hoặc khu vực; không kết luận một TTL hay header sẽ tự đáp ứng pháp luật.
- `RESTRICTED` không đồng nghĩa “cấm mọi hình thức lưu trữ”: session store hoặc vault có thể phải lưu state nhạy cảm theo một thiết kế chuyên biệt. Nhưng đó không phải lý do để đưa dữ liệu vào cache tùy tiện.
- **PUBLIC chỉ khi representation thực sự công khai**; một endpoint URL giống catalog nhưng thêm giá cá nhân hóa đã không còn PUBLIC.

### 3.1. Mức phân loại của representation

Một record `Customer` có nhiều loại trường; nhưng response:

```json
{
  "customerId": "opaque-id-123",
  "displayName": "Người dùng 123"
}
```

có thể ít nhạy hơn record gốc **nếu ID/display name không tiết lộ danh tính ngoài policy**. Ngược lại, body chỉ có `customerId` vẫn có thể nhạy nếu ID là số hồ sơ riêng và người khác có thể suy ra sự tồn tại.

**Không suy độ nhạy chỉ từ tên field hoặc số lượng field**.

## 4. Bảng kiểm kê dữ liệu thường gặp

| Dữ liệu | Rủi ro đáng chú ý | Policy khởi đầu để đánh giá |
| --- | --- | --- |
| JS/CSS/ảnh có URL hash | Ít rủi ro riêng tư nếu thật sự public | Browser/CDN, TTL dài và versioned URL |
| Danh mục sản phẩm công khai | Stale price/stock, personalized variant | Public HTTP/server cache có TTL và purge |
| Tài liệu nội bộ | Lộ nội dung khi shared cache/key sai | Cache nội bộ với authorization/scope, không `public` |
| Email, điện thoại, địa chỉ | PII, liên kết danh tính | Giảm trường; cache private/scoped ngắn nếu policy cho phép |
| Profile cá nhân | Lộ giữa account/browser/CDN | Auth mỗi request; `private` hoặc `no-store` tùy độ nhạy |
| Hóa đơn, tài khoản ngân hàng | Rò rỉ và sai nghiệp vụ | Thường `no-store` HTTP; server cache chỉ khi có luận chứng chặt |
| Kết quả xét nghiệm/y tế | Nhạy cảm, rủi ro gây hại | Mặc định không cache rộng; access/retention theo policy nghiêm |
| Access token/refresh token | Chiếm quyền nếu lộ | Không cache raw token như dữ liệu hiệu năng thông thường |
| Password/OTP/recovery code | Bí mật xác thực | Không đưa vào cache phản hồi/read DTO; nếu lưu state xác minh dùng dịch vụ chuyên biệt |
| Password hash | Có thể bị tấn công offline nếu lộ | Không serialize trong cached profile, log hoặc HTTP |
| API key/private key | Toàn quyền hệ thống nếu rò | Secret manager; tránh cache shared không cần thiết |
| Entitlement/permission decision | Quyền cũ sau revoke | TTL rất ngắn/strong revocation; auth không được skip |
| Discount theo account | Leak và sai giá | Scoped key + auth, không CDN public |
| Search result chứa IDs của nhóm kín | Lộ membership/existence | Scope query theo quyền; không chỉ cache danh sách ID chung |
| Negative result `NOT_FOUND` | Suy ra sự tồn tại, stale sau CREATE | TTL ngắn, không nhầm với `FORBIDDEN` |
| Geo-location chính xác/behavior | Suy luận hoạt động người dùng | Giảm độ chính xác/aggregation theo policy hoặc không cache |
| Telemetry/trace logs | Truy vết định danh, secrets từ tags | Redaction/sampling, không log raw key/payload |

**Các ví dụ là định hướng phân loại**, không phải chính sách cố định thay đánh giá bảo mật của tổ chức.

## 5. Phân loại theo trường, phép biến đổi và response cuối

Giả sử service xây “thẻ người dùng”:

```java
public record CustomerRecord(
        String tenantId,
        String customerId,
        String displayName,
        String email,
        String mobilePhone,
        String passwordHash,
        String resetToken,
        String billingAddress,
        String internalFlags) {}
```

UI chỉ cần:

```java
public record CustomerCard(
        String customerId,
        String displayName) {}
```

Không cache `CustomerRecord` rồi bỏ trường nhạy cảm khi trả response; bởi vì **những trường đó đã nằm trong cache**. Nên:

```text
Database row / CustomerRecord
    |
    |  authorization + data minimization
    v
CustomerCard (immutable safe projection)
    |
    v
Cache entry đúng phạm vi nếu policy cho phép
```

### 5.1. Câu hỏi cho mỗi phép biến đổi

- ID có phải opaque hay encode thông tin cá nhân?
- Display name có được hiển thị cho mọi thành viên tenant không?
- Có field chỉ một số vai trò được phép xem?
- Cache entry có dùng chung giữa người có các quyền khác nhau không?
- Cùng DTO nhưng dữ liệu được lấy từ nhiều bảng với retention/permission khác nhau?
- Sau khi quyền thay đổi, projection có còn hợp lệ không?

Một DTO được gọi là “public” trong code **không làm nó thật sự công khai**. Tên class chỉ có tác dụng mô tả, không thay security review.

### 5.2. Aggregation không tự ẩn danh

Ví dụ:

```json
{"department":"RareTeam","activeUsers":1,"salaryAverage":90000000}
```

Dù không chứa email, aggregate có nhóm một người nên có thể tiết lộ lương. “Đã tổng hợp” không tự động có nghĩa **không nhạy cảm**; phải xét group size, khả năng join với nguồn khác, repeated queries và các quy tắc suppression/noise nếu ứng dụng thật yêu cầu.

## 6. Dữ liệu suy ra: ghép các trường có vẻ vô hại

Các trường riêng lẻ có thể không định danh trực tiếp:

```text
postalCode
ageBand
lastPurchaseTime
productCategory
officeLocation
```

Nhưng cùng nhau có thể tạo **quasi-identifiers** hoặc giúp suy đoán người cụ thể. Query result chứa:

```text
tenantId + membership IDs + rare condition + timestamp
```

cũng có thể tiết lộ ai thuộc một nhóm nhạy cảm.

### 6.1. Quy tắc kế thừa mức nhạy cảm

- Một cached value chứa nhiều trường: dùng mức tối thiểu **không thấp hơn trường nhạy nhất**.
- Một aggregate: đánh giá nguy cơ tái nhận dạng và inference, không tự hạ mức.
- Một list IDs: phân loại theo **ý nghĩa membership** và ranh giới quyền.
- Một cache key: phân loại theo khả năng liên kết và truy vấn từ key.
- Một cached negative result: có thể xác nhận sự tồn tại/không tồn tại của đối tượng trong hệ thống.

Nếu không rõ, chọn **policy hạn chế hơn** đến khi có bằng chứng và phê duyệt.

## 7. Threat model: đối tượng nào có thể tiếp cận từng bản sao?

Không phải mọi cache đều “chung nội bộ nên an toàn”. Hãy xác định các actor:

- Người dùng của browser/profile hiện tại và người dùng dùng chung thiết bị.
- Người dùng khác được phục vụ bởi cùng CDN PoP.
- Các services/pods có Redis credentials.
- Nhân sự vận hành có quyền vào cache server, monitoring và logs.
- Kẻ tấn công có khả năng gọi endpoint được đăng nhập/không đăng nhập.
- Người có quyền đọc backup/snapshot, heap dump hoặc trace export.
- Chương trình lỗi, script debug hoặc third-party observability integration.

### 7.1. Câu hỏi threat-model tối thiểu

1. Nếu attacker biết cache key, họ có đọc value trực tiếp hay chỉ qua API?
2. Nếu attacker là user khác cùng tenant, authorization có chạy trên HIT không?
3. Nếu tenant khác dùng cùng ID, key có collision không?
4. Nếu Redis credential của một service bị lộ, service đó có đọc dữ liệu domain khác không?
5. Nếu CDN bị cấu hình bỏ qua query/`Vary`, ai có thể nhận response?
6. Nếu operator chụp heap dump hoặc Redis RDB, dữ liệu nhạy cảm có xuất hiện?
7. Nếu một người logout hoặc revoke token, stored value cũ còn được dùng không?
8. Nếu ai đó đo thời gian HIT/MISS nhiều lần, họ có suy ra resource existence?

Threat model càng cụ thể, quyết định cache placement càng có cơ sở.

## 8. Các tầng lưu có ranh giới bảo mật khác nhau

| Tầng | Có thể lưu đâu? | Mối nguy nổi bật | Kiểm soát cần xem |
| --- | --- | --- | --- |
| Browser HTTP cache | Memory/disk của browser | Thiết bị dùng chung, logout, persisted copies | `private`/`no-store`, phiên đăng nhập, lifecycle |
| CDN/shared proxy | Edge nodes, nhiều người dùng | Cross-user/tenant leak, key confusion | `Cache-Control`, `Vary`, cache key, purge, edge auth |
| Caffeine JVM | Heap trong một pod | Mutable data, heap dumps, stale per-pod | Bounded cache, immutable DTO, auth outside HIT, dumps control |
| Redis | Network service/cluster, replication | Credential misuse, key enumeration, stale data | ACL, TLS, namespace, TTL, encryption/backup access |
| Search/query cache | Page IDs, counts, facets | Lộ membership/filter, stale permission | Scope, revision, invalidation |
| Logs/metrics/traces | Hệ thống observability | Raw keys/PII/tokens kéo dài ngoài TTL | Redaction, limited labels, retention/access |
| Backups/snapshots | RDB/AOF/snapshots, filesystem | Dữ liệu sống sau khi cache key expire | Backup policy, retention, deletion procedure |

**Một thay đổi TTL trong Redis không thay TTL của browser/CDN**, và một quyết định xóa value khỏi Redis không tự xóa nó khỏi heap dump hoặc backup trước đó.

## 9. Khung quyết định trước khi chọn provider

Một chính sách cache nên được duyệt theo chuỗi:

```mermaid
flowchart TD
    A[Dữ liệu/response đề xuất cache] --> B{Có secret/token/OTP hoặc dữ liệu không được lưu?}
    B -->|Có| C[Không dùng cache hiệu năng thông thường; chọn kho chuyên dụng hoặc không lưu]
    B -->|Không| D[Phân loại field + derived data + scope]
    D --> E{Có thể tạo projection tối thiểu hơn?}
    E -->|Có| F[Chỉ cache projection đã giảm dữ liệu]
    E -->|Không| G[Đánh giá value gốc và rủi ro]
    F --> H{Có auth/revocation/visibility phụ thuộc caller?}
    G --> H
    H -->|Có| I[Auth chạy mỗi request; scope key hoặc không cache]
    H -->|Không| J[Chọn private/shared theo khả năng chia sẻ]
    I --> J
    J --> K[TTL + sourceVersion + invalidation + deletion]
    K --> L[Security tests + vận hành + đo hiệu năng]
    L --> M{Rủi ro trong policy và lợi ích đủ lớn?}
    M -->|Có| N[Rollout có giám sát]
    M -->|Không| O[Không cache hoặc chọn tầng hạn chế hơn]
```

Đây là workflow học thuật, **không thay quy trình phê duyệt bảo mật/compliance chính thức** của tổ chức.

### 9.1. Bảng quyết định một dòng

Mỗi đề xuất nên có dạng:

```text
DATA: ProductCard(tenantId, sku, publicTitle, publicPrice)
CLASSIFICATION: PUBLIC trong tenant t1, không cá nhân hóa
PURPOSE: giảm DB queries cho catalog
CONSUMERS: catalog reader service
CACHE: Redis L2 + Caffeine L1, HTTP CDN chỉ nếu response public thật
KEY: env + tenant + sku + projectionSchema
TTL: <= source freshness budget; event invalidate on price change
AUTH: run before cached query; edge rules riêng
DELETION: invalidate ID và query group; purge CDN khi cần
TEST: cross-tenant, price change, stale refill, key leak, Redis error
```

Nếu không thể điền `CLASSIFICATION` hoặc `AUTH`, chưa đủ cơ sở bật cache.

## 10. Scope: public, tenant, user, role và request

Một key có thể được chia sẻ ở các mức khác nhau:

| Scope | Ví dụ | Điều kiện |
| --- | --- | --- |
| Global-public | Logo, tài liệu public | Cùng representation cho mọi người |
| Tenant | Category mapping trong tenant | Tất cả caller được phép trong tenant thấy cùng content |
| Role/entitlement | Báo cáo theo quyền | Mọi caller trong cùng role/version thực sự thấy cùng view |
| User/account | User preferences | Cache key có account scope, auth luôn chạy |
| Session/request | Dữ liệu tạm theo phiên/token | Thường không phù hợp shared performance cache; cần security state contract |

### 10.1. Tenant ID là điều kiện cần, chưa đủ

Giả sử tenant t1 có vai trò `ADMIN` và `MEMBER`. Nếu hai vai trò nhìn thấy field khác nhau nhưng key chỉ là:

```text
profile:t1:customer-123
```

thì user MEMBER có thể nhận DTO từ lần ADMIN đọc trước.

Có hai hướng:

1. **Cache một projection chung an toàn** cho mọi caller đã có quyền truy cập resource, sau đó biến đổi trường riêng theo request ngoài cache.
2. **Cache theo visibility/permission scope** đầy đủ, có revocation/versioning và kiểm tra quyền mỗi lần.

Phương án 1 thường đơn giản hơn, nhưng chỉ dùng được nếu common projection thật sự không lộ trường chỉ dành cho role cao.

### 10.2. Scope không thể dựa vào client input không xác thực

Không tin raw `tenantId`, `userId` hoặc `role` trong query parameter như một quyết định quyền. Security context/server-side policy phải xác nhận caller được hoạt động trong scope đó trước khi tạo cache key.

### 10.3. Cache không được làm bypass API authorization

Kể cả khi Redis key đúng tenant, request vẫn cần xác thực quyền truy cập resource. Không xem một key đã tồn tại là “đã được authorize” cho mọi requester.

## 11. Thiết kế cache key không làm lộ thông tin riêng

Tránh các key kiểu:

```text
profile:customer-email:person@example.test
session:Bearer-eyJ...
reset-token:raw-secret-value
medical:patient-national-id:...
```

Những chuỗi này có thể bị lưu trong:

- Redis key enumeration/monitoring.
- APM traces/cache diagnostics.
- Debug logs/exception messages.
- Dashboard/export.
- Heap snapshots.
- Operator shell history.

Thay vào đó:

```text
app:prod:profile:summary:k3:tenant-<opaqueId>:<opaqueResourceId>

hoặc:

app:prod:profile:summary:k3:<keyed-digest>
```

### 11.1. Namespace và schema

Một key hợp lý nên xác định:

- App/environment.
- Domain/resource/projection.
- Key schema version.
- Scope (tenant/visibility) sau kiểm chứng.
- Logical resource ID hoặc digest canonical query.

```text
catalog:prod:customer:card:k3:t-opaque123:c-opaque456
catalog:prod:search:restricted:k7:<hmac-of-canonical-query>
```

Đừng để hai ứng dụng đọc cùng Redis db nhưng mỗi ứng dụng giả định cấu trúc/TTL khác mà dùng chung prefix.

### 11.2. Raw identifiers và opaque identifiers

Một UUID ngẫu nhiên có thể ít tiết lộ hơn email nhưng vẫn là một **identifier** và có thể là dữ liệu cá nhân khi liên kết được với account. Dùng opaque ID không đồng nghĩa tự động vô danh hóa; vẫn phải đánh giá quyền và log exposure.

## 12. Hash thường khác HMAC và encryption

Một số hệ thống tính:

```text
SHA-256(email)
```

rồi khẳng định không còn thông tin cá nhân. Điều đó không đúng: email/số điện thoại có thể bị **dò từ điển** nếu attacker biết không gian đoán.

| Cơ chế | Cung cấp gì? | Không cung cấp gì? |
| --- | --- | --- |
| SHA-256 không khóa | Digest ổn định, rút gọn key | Không che dữ liệu dễ đoán trước dictionary attack |
| HMAC-SHA-256 với secret | Digest keyed, khó đoán mà không có secret | Không mã hóa value, vẫn có thể correlation trong hệ có key |
| Encryption có xác thực (AEAD) | Giữ bí mật và phát hiện sửa đổi payload nếu key bảo vệ tốt | Không tự giải quyết auth, key scope, TTL/revocation |
| Pseudonymization | Giảm liên kết trực tiếp khi mapping được bảo vệ | Không nhất thiết là anonymization |
| Anonymization | Mục tiêu không còn xác định cá nhân theo threat model phù hợp | Khó chứng minh, nhất là datasets có join/inference |

### 12.1. Khi nào dùng HMAC cho key?

HMAC phù hợp khi logical key có identifier nhạy cảm nhưng cần một deterministic lookup:

```text
canonical identity: tenant + recordId + projectionVersion
digest = HMAC-SHA256(secret, canonical identity)
Redis key = prefix + digest
```

Chú ý:

- Secret quản lý qua secret manager/KMS, **không hardcode**.
- Rotate HMAC secret bằng `keyVersion` và migration/TTL hợp lý.
- Keyed digest không thay authorization: ai biết key hoặc có Redis ACL vẫn có thể truy cập value nếu được phép.
- Không dùng raw access token làm cache key kể cả sau HMAC nếu không có lý do chuyên biệt; credentials vẫn cần lifecycle/revocation riêng.
- Chọn canonical representation không mơ hồ; giữ tenant/role/resource semantics đúng.
- Với volume cao, HMAC có CPU cost; benchmark và dùng opaque IDs nếu đã đủ bảo vệ theo policy.

## 13. Java: tạo HMAC key từ identity đã chuẩn hóa

Ví dụ Java 17+ sử dụng `javax.crypto.Mac`, nhận khóa bí mật qua dependency injection; không có secret hardcoded trong code.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SensitiveCacheKeyFactory {
    private final byte[] hmacKey;
    private final String keyVersion;

    public SensitiveCacheKeyFactory(
            byte[] hmacKey, String keyVersion) {
        if (hmacKey == null || hmacKey.length < 32) {
            throw new IllegalArgumentException(
                    "require strong 256-bit HMAC secret");
        }
        this.hmacKey = hmacKey.clone();
        this.keyVersion = Objects.requireNonNull(keyVersion);
    }

    public String profileKey(String tenantId, String profileId) {
        String canonical = pack(tenantId)
                + pack(profileId)
                + pack("profile-summary-v3");

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(hmacKey, "HmacSHA256"));
            byte[] digest = mac.doFinal(
                    canonical.getBytes(StandardCharsets.UTF_8));
            return "app:prod:profile:summary:" + keyVersion
                    + ":" + HexFormat.of().formatHex(digest);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(
                    "HMAC unavailable", ex);
        }
    }

    // Length prefix tránh collision do ghép delimiter tùy ý.
    private static String pack(String value) {
        Objects.requireNonNull(value);
        return value.length() + ":" + value;
    }
}
```

Đây là **mẫu minh họa**, không phải giải pháp bí mật hoàn chỉnh. `hmacKey` có vòng đời trong heap và constructor cần nhận key từ cơ chế quản lý secret phù hợp. Java `String` có immutable lifetime/GC; nếu chứa dữ liệu nhạy, cần xét giới hạn key material và memory exposure. Không in `canonical`, secret hay value trong exception/debug logs.

### 13.1. Chú ý length-prefix và chuẩn hóa

`String.length()` tính đơn vị UTF-16, không phải số UTF-8 bytes. Trong ví dụ, cả bên tạo và bên dùng đều xây canonical trong **cùng Java representation** nên không mơ hồ nếu hợp đồng được giữ. Nếu nhiều ngôn ngữ cùng tạo key, hãy định nghĩa canonical bytes xuyên ngôn ngữ, ví dụ length-prefix theo **UTF-8 byte count** hoặc canonical CBOR/JSON có schema xác định, và viết golden tests.

### 13.2. Khi rotate HMAC key

Một key version thay đổi khiến các entries cũ không còn được tìm bằng key mới:

```text
k3:<old digest> -> TTL hết hoặc được purge có kế hoạch
k4:<new digest> -> entries mới
```

Cần kế hoạch migration, cleanup, metric hit rate và access control cho key cũ; không tự động dual-read secret scope không còn hợp lệ.

## 14. Data minimization: cache projection thay vì cả entity

Một tình huống:

```text
CustomerEntity:
  id, name, email, passwordHash, resetToken,
  billingAddress, creditLimit, internalNotes

ProductReviewList cần:
  displayName + avatarPublicUrl
```

Thay vì cache nguyên `CustomerEntity`:

```java
public record PublicReviewerCard(
        String opaqueUserId,
        String displayName,
        String avatarPublicUrl,
        long sourceVersion) {}
```

Cần kiểm tra `displayName` và `avatarPublicUrl` có thật sự được công khai theo consent/product policy không. Một profile có “private account” có thể không cho phép reuse công khai dù các trường trông vô hại.

### 14.1. Immutable DTO ngăn lộ do mutable reference

Khi Caffeine giữ trực tiếp Java object reference:

```text
Request A lấy CachedCustomerSummary, mutate field trong object
Request B HIT cùng object -> có thể thấy dữ liệu bị thay
```

Dùng immutable record/copy-on-write và collection copies khi cần. `record` chỉ bảo đảm field references final, **không làm một `List` mutable bên trong tự immutable**; nên dùng `List.copyOf` và DTO con immutable.

### 14.2. Đừng cache JPA managed entity tùy tiện

JPA entity có thể có lazy-loading, proxy, persistence context, dirty tracking, object graph chứa trường nhạy cảm và vòng đời transaction. Shared Redis value nên là **read DTO rõ schema**, không là managed entity được serialize bằng Java native serialization bất cẩn.

## 15. Không cache credentials, OTP và secrets bằng read cache thông thường

Các giá trị sau cần cảnh giác rất cao:

- Raw password, recovery password, password reset token.
- Access token, refresh token, OAuth authorization code.
- OTP/mã xác thực một lần.
- API key/private key, ký số, secret cho HMAC/JWT.
- Session bearer secrets và cookie session identifier.
- Database credentials và connection strings có password.

### 15.1. Vì sao “TTL 30 giây” vẫn không đủ?

Một secret tồn tại 30 giây trong Redis có thể:

- Đi vào Redis AOF/RDB, replica hoặc backup.
- Bị đọc trong khoảng TTL bởi service/operator có quyền quá rộng.
- Xuất hiện trong exception/trace/key log.
- Còn nằm trong heap dump hoặc snapshot dù entry đã expire.
- Được tái tạo từ các path ghi khác.

TTL giảm cửa sổ nhưng **không loại bỏ bản sao ngoài keyspace**.

### 15.2. Session store là một bài toán khác

Một hệ thống có thể cần session state ở Redis. Nếu vậy:

- Xác định Redis là **security/session store với contract riêng**, không mặc định như cache có thể evict tùy tiện.
- Store tối thiểu; cân nhắc chỉ lưu session identifier digest/metadata nếu thiết kế cho phép.
- TTL, logout/invalidation và revoke phải đáng tin theo security requirement.
- Redis ACL/network/TLS/encryption/backup/lifecycle phải được review.
- Không xem session token còn trong cache là bằng chứng session vẫn hợp lệ nếu security authority đã revoke.

**Không cấm tuyệt đối mọi lưu trữ Redis của session**, nhưng tránh đưa raw credentials vào generic `@Cacheable` chỉ để tăng hit rate.

## 16. Đừng để `@Cacheable` bỏ qua authorization

Một lỗi phổ biến:

```java
// PHẢN VÍ DỤ: authorization nằm trong method có @Cacheable.
@Cacheable(
    cacheNames = "customerProfiles",
    key = "#p0"
)
public CustomerProfileView getProfile(
        String customerId, Principal caller) {
    authorization.assertCanRead(caller, customerId);
    return repository.loadProfile(customerId);
}
```

Khi `customerId` có entry, Spring Cache có thể trả HIT mà **không chạy thân method**. Lời gọi kiểm tra quyền bị bỏ qua; key cũng thiếu tenant và visibility scope.

### 16.1. Ranh giới an toàn hơn

```java
@Service
public class CustomerProfileUseCase {
    private final AuthorizationService authorization;
    private final CachedProfileReader cachedReader;

    public CustomerProfileUseCase(
            AuthorizationService authorization,
            CachedProfileReader cachedReader) {
        this.authorization = authorization;
        this.cachedReader = cachedReader;
    }

    public ProfileSummary view(
            Principal caller, String tenantId, String profileId) {
        authorization.assertCanRead(
                caller, tenantId, profileId);
        return cachedReader.readSafeSummary(
                tenantId, profileId);
    }
}
```

```java
@Service
public class CachedProfileReader {
    private final ProfileRepository repository;

    public CachedProfileReader(ProfileRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "safeProfileSummary",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProfileSummary readSafeSummary(
            String tenantId, String profileId) {
        return repository.loadSafeSummary(
                tenantId, profileId);
    }
}
```

Các types `AuthorizationService`, `ProfileRepository`, `ProfileSummary` là các thành phần ứng dụng minh họa. Key nối delimiter trên đây chỉ phù hợp khi `tenantId/profileId` được validate thành opaque IDs với alphabet không chứa delimiter; production nên dùng typed key factory.

### 16.2. Khi thiết kế này vẫn chưa đủ

Nếu `ProfileSummary` có trường mà ADMIN xem được còn MEMBER không, nhưng key chỉ có tenant/profile:

- Authorization `assertCanRead` có thể chỉ kiểm tra quyền xem profile, **không đủ quyền xem mọi field**.
- Cần DTO chung cho tất cả callers đã được phép, hoặc biến đổi theo quyền ngoài cache.
- Nếu cache per-role/per-user, key phải thêm visibility/entitlement scope, có version và revocation.
- Không cache một “ADMIN view” rồi trả nó cho MEMBER sau khi kiểm tra quyền tối thiểu.

### 16.3. Spring proxy và self-invocation

Trong proxy mode thông thường, `this.cachedMethod()` gọi nội bộ có thể bypass `@Cacheable`. Điều này có thể làm hiệu năng khác kỳ vọng; nghiêm trọng hơn nếu security và cache annotations được phối hợp sai. Test đường gọi qua Spring-managed beans và security filter chain thật.

**Đừng xem sự có mặt của annotation là chứng minh authorization/side effects chạy đúng.**

## 17. Cache kết quả phân quyền: rủi ro sau revoke

Giả sử:

```text
T0 User A có quyền đọc document D.
T0 Cache permission(A,D) = ALLOW, TTL=10m.
T+10s Admin revoke quyền của A.
T+20s Request A đọc D.
```

Nếu ứng dụng dùng cache `ALLOW` mà không có invalidation/version check, A có thể tiếp tục đọc dù quyền đã bị thu hồi.

### 17.1. Phân loại permission decision là dữ liệu nhạy về integrity

Một `ALLOW/DENY` có thể rất nhỏ về bytes nhưng tác động lớn về correctness. Không phải cứ value chỉ là boolean thì ít nhạy cảm.

Policy cần xem:

- Permission authority là đâu?
- Thu hồi quyền phải hiệu lực trong bao lâu?
- Giá trị ALLOW có thể cache theo principal/resource/action/tenant?
- Permission graph, ownership và role version thay đổi thế nào?
- Event revoke có durable/idempotent và nhanh đủ không?
- Nếu authorization backend timeout, fail-open hay fail-closed theo risk?

### 17.2. Các lựa chọn

1. **Không cache ALLOW** cho hành động rủi ro cao hoặc cần revocation tức thì.
2. Cache cực ngắn với SLA chấp nhận eventual consistency, nếu sản phẩm/pháp lý cho phép.
3. Cache theo `permissionEpoch`/`policyVersion`, có authoritative validation.
4. Dùng versioned signed capability với hạn và revocation semantics rõ khi kiến trúc phù hợp.
5. Tách policy kiểm tra trên mỗi request khỏi dữ liệu nội dung được cache.

**TTL không đồng nghĩa revocation assurance**: một TTL 30 giây vẫn có cửa sổ 30 giây nếu không có sự kiện hủy.

## 18. Tenant isolation và user isolation trong Redis

Redis dùng chung là vùng lưu nhiều services và pods. Một key sai:

```text
customer:123 -> ProfileSummary(tenant=t1)
```

có thể bị đọc trong request tenant t2 nếu customer ID chỉ duy nhất trong tenant.

Key cần ít nhất:

```text
env + domain + projection + tenantScope + entityId + schemaVersion
```

Khi value chứa dữ liệu tenant, kiểm tra identity trong payload:

```java
public record CachedProfileEnvelope(
        int schemaVersion,
        String tenantId,
        String profileId,
        long sourceVersion,
        long validUntilEpochMillis,
        ProfileSummary value) {}
```

Đọc từ Redis:

```text
requestedTenant == envelope.tenantId
requestedProfile == envelope.profileId
schemaVersion is supported
now < validUntil
permission check passed for this caller
```

**Không coi key và Redis GET thành lớp authorization.** Value validation giúp chống cache pollution/misrouting, nhưng không thay policy check.

### 18.1. Namespace không phải ACL

Redis prefix `tenant-t1:*` giúp tổ chức keys, nhưng một Redis credential có quyền toàn keyspace vẫn có thể đọc tenant t2. Redis ACL có thể ràng buộc key patterns/commands theo user, nhưng cách triển khai multi-tenant cần xét:

- Một shared app credential có được phép đọc mọi tenant theo service authority không?
- Có cần Redis instances/logical isolation riêng cho các tenant/risk classes?
- Key pattern policy có bao phủ aliases, Lua scripts, transaction/scan không?
- Credential rotation/revocation có được quản lý?
- Service account có quyền tối thiểu không?

Không tuyên bố “thêm tenant vào key là đã cách ly hạ tầng”.

## 19. HTTP cache: `no-store`, `no-cache`, `private` và `public`

HTTP response có thể bị lưu trong browser, proxy hoặc CDN ngay cả khi ứng dụng không hề dùng Redis.

| Response directive | Cache có được lưu? | Phạm vi/điều kiện |
| --- | --- | --- |
| `no-store` | HTTP caches không được lưu theo semantics chuẩn | Phù hợp khi policy cấm lưu HTTP response |
| `no-cache` | Có thể lưu | Phải revalidate thành công với origin trước reuse |
| `private` | Private/browser cache có thể lưu | Shared cache như CDN không được lưu response |
| `public` | Cho phép shared caching nếu quy tắc khác cho phép | Không có nghĩa mọi caller có quyền xem |
| `max-age=N` | Quy định freshness lifetime | Không ngăn storage; stale window phải xét |
| `s-maxage=N` | Freshness dành cho shared cache | Cần review nếu response có Authorization |
| `ETag`/`Last-Modified` | Validators | Hỗ trợ `304`, không đồng nghĩa cấm lưu |
| `Vary` | Phân biệt request variants | Không thay authorization |

**Lỗi nghiêm trọng:** dùng `Cache-Control: no-cache` vì tưởng không lưu dữ liệu sức khỏe. Trong thực tế, cache có thể lưu body và chỉ bắt buộc xác thực lại. Nếu policy cấm HTTP storage, dùng `no-store`.

### 19.1. Private không phải “không được lưu ở browser”

`Cache-Control: private, max-age=60` có thể cho browser giữ response trong freshness window. Nếu user logout hoặc thiết bị dùng chung, cần xem browser/session behavior và policy lưu trữ. Với response có secrets hoặc dữ liệu nhạy không được lưu, `private` chưa đủ.

### 19.2. Public không phải “không cần authorization”

Một API yêu cầu login nhưng trả dữ liệu giống nhau cho người có quyền vẫn có thể cần **enforce auth/quota ở edge** trước khi CDN HIT được phục vụ. Nếu CDN nằm trước authorization gateway và trả cached response không kiểm tra entitlement, có thể bypass chính sách.

### 19.3. Authorization và Set-Cookie không phải bảo đảm đơn giản

Có HTTP shared cache rules đặc biệt cho request chứa `Authorization`; các directives phản hồi như `public`/`s-maxage` có thể cho phép shared caching trong điều kiện nhất định. `Set-Cookie` cũng không nên được xem như một “lá chắn chuẩn” bắt mọi CDN không lưu.

**Không bật `public` trên response riêng tư và trông chờ CDN tự đoán.** Cần thiết kế key, cache bypass, header forwarding, edge auth và thử nghiệm thật.

## 20. Spring MVC: chính sách cho API nhạy cảm

Ví dụ một API trả thông tin hóa đơn riêng tư:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import java.security.Principal;

@RestController
public class BillingController {
    private final BillingService service;

    public BillingController(BillingService service) {
        this.service = service;
    }

    @GetMapping("/me/billing")
    public ResponseEntity<BillingView> read(Principal caller) {
        BillingView view = service.loadAuthorized(caller);

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(view);
    }
}
```

`BillingService` là business service minh họa, **phải kiểm tra quyền thật**. Response ý định:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
```

`no-store` điều khiển HTTP caches, không tự xóa các bản ghi ở:

- Redis/Caffeine của backend.
- Server logs hoặc APM traces.
- Browser runtime/current page.
- Service worker storage tùy cách ứng dụng tự lưu.
- Backups, snapshots và các bản sao ngoài HTTP cache.

### 20.1. Khi policy cho phép browser lưu riêng

```java
@GetMapping("/me/preferences")
public ResponseEntity<PreferencesView> preferences(
        Principal caller) {
    PreferencesView view = service.preferencesFor(caller);
    return ResponseEntity.ok()
            .cacheControl(
                    CacheControl.maxAge(
                            java.time.Duration.ofSeconds(30))
                            .cachePrivate())
            .body(view);
}
```

Điều kiện: dữ liệu thực sự được phép tồn tại trong private browser cache khoảng đó, không phải secrets, và logout/revocation policy phù hợp.

### 20.2. Test trên wire response cuối cùng

Spring Security filters, reverse proxies và CDN có thể thêm/override headers. Kiểm tra **response cuối tới client**, không chỉ một unit test gọi controller method.

## 21. `Vary` và shared cache key: tránh trộn các biến thể

Giả sử public catalog trả giá khác theo `currency`:

```http
GET /catalog?currency=VND
GET /catalog?currency=USD
```

Nếu CDN cache key chỉ theo path và bỏ query currency, người dùng có thể nhận sai giá. Với ngôn ngữ theo header:

```http
Vary: Accept-Language
```

giúp HTTP cache xét biến thể. Nhưng với response theo user/role, `Vary: Authorization` hoặc `Vary: Cookie` **không phải giải pháp authorization phổ quát**; CDN policy có thể khác, cardinality tăng cao và permission scope vẫn phức tạp.

### 21.1. Case study ngắn

```text
GET /me/orders
User A -> 200, Cache-Control: public, max-age=600
CDN key = path only
User B -> GET /me/orders
CDN HIT -> body của A
```

Cần:

1. Tắt shared caching cho endpoint riêng tư bằng `private`/`no-store` thích hợp và CDN bypass.
2. Kiểm tra edge config có override origin headers không.
3. Purge objects đã lưu sai, không chỉ sửa response mới.
4. Xem xét rò rỉ và xử lý như security incident.
5. Test hai tài khoản ở cùng CDN route và với cache đã được làm nóng.

## 22. Caffeine local: nhanh nhưng data vẫn nằm trong heap

Caffeine là cache trong JVM: rất nhanh trên HIT, nhưng người vận hành và công cụ debug có thể tiếp cận heap nếu có quyền máy/process.

### 22.1. Rủi ro cần tính

- Heap dump/OOM dump có thể chứa cached PII.
- Debugger/profiler có thể inspect objects.
- Log `toString()` của record có thể in mọi fields.
- Mutable value có thể bị thay đổi qua shared reference.
- Pod đã mất quyền truy cập một tenant nhưng L1 còn entry cũ.
- GC/memory pressure có thể làm giữ quá nhiều bản sao trên nhiều pods.
- Crash dumps và artifacts có retention khác Redis TTL.

### 22.2. Giảm rủi ro

- Ưu tiên DTO tối thiểu, immutable.
- `maximumSize` hoặc `maximumWeight` có budget rõ; TTL ngắn theo policy.
- Không đặt raw tokens/secrets vào key/value.
- Bảo vệ quyền tạo/đọc heap dumps, nơi lưu và thời hạn.
- Không in payload trong diagnostics mặc định.
- Truyền invalidation/sourceVersion khi quyền/visibility đổi.
- Kiểm thử L1 HIT sau logout/revoke và trên nhiều pods.

**Caffeine per-pod không tự đồng bộ**; Redis update không xóa entry ở Pod B nếu không có protocol.

## 23. Redis: truy cập, kết nối và lưu trữ an toàn

Một Redis shared cache có thể chứa dữ liệu của nhiều tenants. Các lớp kiểm soát nên đánh giá:

| Lớp | Câu hỏi thực tế |
| --- | --- |
| Network | Redis có private network, firewall/segmentation và không mở truy cập công khai không? |
| TLS | Kết nối ứng dụng–Redis có được bảo vệ theo policy không? |
| Authentication | Service account credentials được cấp/rotate/thu hồi ra sao? |
| ACL | Lệnh và key patterns có tối thiểu cần thiết không? |
| Namespaces | Key prefix có tách env/domain/schema/tenant đúng không? |
| Value handling | Codec an toàn, fixed DTO schema, không native object deserialization tùy tiện? |
| Memory | `maxmemory`/eviction policy có phù hợp data class và control state? |
| Replication/persistence | RDB/AOF/replicas có chứa bản sao dữ liệu nhạy không? |
| Backups | Encryption, access, retention và deletion protocol? |
| Observability | Redis `MONITOR`/`SCAN`/debug logs có lộ key/value không? |
| Operations | Least privilege và audit administrative commands? |
| Incident | Khi credential hoặc keyspace lộ, revoke/purge/rotate thế nào? |

### 23.1. TLS và encryption at rest không giải quyết phân quyền ứng dụng

Một TLS connection bảo vệ đường truyền, nhưng application service có Redis credentials rộng vẫn có thể đọc nhầm tenant. Encryption at rest bảo vệ media/backups theo cấu hình, nhưng Redis process hoặc client được phép vẫn có thể giải mã để phục vụ reads.

**Transport security, storage security và authorization là ba kiểm soát bổ sung, không thay thế nhau.**

### 23.2. Redis eviction có thể ảnh hưởng correctness

Nếu một key chứa **permission epoch hoặc monotonic generation** để chặn stale values bị evict, reader có thể nhầm epoch cũ thành hiện hành. Control state có vai trò correctness không nên coi như một cache entry tùy ý mất được; cần durable authority hoặc “unknown ⇒ bypass/rebuild” an toàn.

### 23.3. Không dùng Redis database index như một security boundary

Chọn Redis logical database 0/1 khác nhau không mặc nhiên bảo đảm service A không truy cập dữ liệu của service B. Cần ACL, credentials, network/instance isolation phù hợp và audit.

## 24. Mã hóa payload: khi nào nên dùng và giới hạn

Với dữ liệu CONFIDENTIAL được phép cache ở Redis nhưng backend/storage access có risk cao, có thể xem xét **application-level authenticated encryption** theo threat model.

Một payload envelope ở mức ý tưởng:

```json
{
  "schemaVersion": 3,
  "cryptoKeyVersion": "v7",
  "nonce": "<random unique nonce encoded>",
  "ciphertext": "<AEAD encrypted bytes>",
  "expiresAt": "2026-12-05T03:05:00Z"
}
```

### 24.1. Những yêu cầu không thể bỏ qua

- Dùng thuật toán AEAD tiêu chuẩn như AES-GCM với thư viện đáng tin; nonce không trùng với cùng key theo yêu cầu thuật toán.
- Khóa đến từ KMS/secret manager; rotate và audit.
- Xác thực associated data khi phù hợp: tenant, projection/schema, key identity/version.
- Không log plaintext, ciphertext kèm metadata quá nhạy hoặc key material.
- Không để deserialize payload không tin cậy trước khi xác minh crypto/type.
- Có kế hoạch key rotation và mất key; nếu key mất, cache phải có thể rebuild từ source nếu là cache thật.
- Tính chi phí CPU, bytes, key retrieval và p95/p99 trước khi bật.
- Không xem encryption là lý do bỏ qua permission check, tenant-scoped keys hoặc TTL.

### 24.2. Encryption không làm dữ liệu “được phép cache”

Nếu policy nói **không lưu raw token hoặc hồ sơ nhạy trong performance cache**, mã hóa chúng vẫn không tự biến thành hợp lệ. Encryption là một **control bổ sung cho dữ liệu đã được phép lưu**.

### 24.3. Khi nào tách Redis instances?

Khi các nhóm dữ liệu có:

- Thang rủi ro khác nhau đáng kể.
- Khác security admin teams hoặc data residency/backup requirements.
- Cần ACL/rotation/monitoring khác.
- Một instance shared có blast radius quá lớn.
- Control state không thể bị eviction bởi unrelated high-cardinality workload.

Tách instance tăng chi phí vận hành nhưng có thể là biện pháp cô lập cần thiết. Không phải mọi tenant đều cần một instance riêng; lựa chọn dựa trên threat model và scale.

## 25. TTL, expiry và retention là ba khái niệm khác nhau

- **TTL/freshness:** trong bao lâu một response/value được phép dùng lại.
- **Eviction:** cache chủ động bỏ entry để thu hồi capacity, có thể trước TTL.
- **Deletion/retention:** dữ liệu và bản sao cần được xóa/hết thời gian lưu giữ theo yêu cầu nghiệp vụ/pháp lý.

Một Redis key có `EX 60` không đảm bảo mọi byte đã biến mất khỏi RAM, dump, replica và backup đúng T+60s. `no-store` cũng không xóa các HTTP cached objects đã được lưu **trước khi** policy thay đổi.

### 25.1. Vòng đời một giá trị nhạy cảm

```text
CREATE in source
  -> classify and cache minimal projection
  -> READ while authorized + fresh
  -> UPDATE (sourceVersion grows)
  -> INVALIDATE old cache copies
  -> REVOKE right / DELETE record
  -> PURGE relevant keys/edge
  -> retention/backup deletion lifecycle
  -> audit completion
```

### 25.2. Hard freshness deadline

Giả sử Redis L2 chứa snapshot valid until T+60. Pod B đọc lúc T+55 rồi copy vào Caffeine với TTL mới 60 giây: nó có thể giữ value đến T+115, **vượt thời hạn nguồn**.

```text
remainingHardTtl = max(0, validUntil - now)

l1Ttl = min(localMaxTtl, remainingHardTtl)
```

Với dữ liệu nhạy cảm, kiểm tra `validUntil` trên mỗi read hoặc dùng per-entry expiry đáng tin, không chỉ dựa vào expireAfterAccess để kéo dài liên tục.

### 25.3. Thu hồi quyền mạnh hơn TTL

Nếu một user bị revoke vào T+10s và policy yêu cầu quyền mất hiệu lực tức thì, `TTL=30s` vẫn quá lâu. Cần authoritative permission check, revocation epoch hoặc giao thức nhất quán đáp ứng SLA.

## 26. Xóa dữ liệu và bản sao: thiết kế “purge scope” rõ

Một sự kiện:

```json
{
  "eventType": "CustomerDataDeleted",
  "tenantId": "t1",
  "subjectId": "opaque-customer-123",
  "sourceVersion": 94,
  "committedAt": "2026-12-05T03:00:00Z"
}
```

Có thể liên quan các bản sao:

- Identity cache theo customer ID trong Redis.
- Caffeine L1 trên nhiều pods.
- Query results/list membership chứa customer ID.
- HTTP CDN response công khai cũ, nếu trước đó có.
- Browser cache theo policy trước đây.
- Backups, snapshots và logs theo retention procedures.

### 26.1. Tại sao xóa một key chưa đủ?

```text
DEL customer:t1:123
```

chỉ tác động một Redis key. Search page cache có thể còn ID 123; Caffeine Pod C có thể còn DTO; backup vẫn có bản cũ; một loader bắt đầu trước xóa có thể **ghi lại entry**.

Thiết kế phải có:

- Event sau commit với retry/ack/lag monitoring.
- Scope inventory: identity keys, dependent queries, public edges.
- SourceVersion/generation/tombstone nếu cần chống stale resurrection.
- Các cơ chế xóa dữ liệu ngoài active cache theo policy.
- Audit evidence rằng các hệ liên quan đã xử lý theo SLA.

### 26.2. Transactional outbox

Nếu DB commit deletion rồi process crash trước khi publish event, xóa cache có thể bị bỏ sót. Một cách phổ biến là ghi **outbox record trong cùng DB transaction**, rồi dispatcher phát event sau commit, có idempotent consumer/retry.

Outbox giúp giảm rủi ro mất event nhưng **không biến DB + Redis/CDN thành một transaction ACID**; vẫn có cửa sổ eventual consistency. Nếu cần xóa/thu hồi hiệu lực trước khi tiếp tục đọc, có thể phải dùng authoritative read barrier.

## 27. Negative caching và thông tin “không tồn tại”

Ví dụ nguồn trả:

```text
FOUND
NOT_FOUND
FORBIDDEN
TIMEOUT
```

Từng outcome có ý nghĩa khác:

| Outcome | Có thể cache? | Rủi ro |
| --- | --- | --- |
| FOUND | Theo policy, scope và TTL | Stale, data leak |
| NOT_FOUND | Có thể cache âm TTL ngắn | Stale sau CREATE, existence inference |
| FORBIDDEN | Không lưu như NOT_FOUND toàn cục | Quyền khác nhau theo caller |
| TIMEOUT/ERROR | Không cache như kết quả nguồn đã xác nhận | Che sự cố, trả sai |
| STALE | Không coi là fresh hit | Vượt deadline/revocation |
| OVERLOADED | Không biến thành EMPTY result | Lỗi hạ tầng bị hiểu thành dữ liệu hợp lệ |

### 27.1. Negative cache có thể lộ tài nguyên kín

Một hệ thống khác biệt latency giữa `NOT_FOUND` và `FORBIDDEN` có thể cho attacker suy ra resource tồn tại thông qua timing hoặc response shape, ngay cả khi HTTP status cố ý thống nhất.

Mitigations tùy threat model:

- Authorization kiểm tra trước data lookup khi hợp đồng cho phép.
- Không dùng chung negative cache giữa principals có scope khác nhau.
- Rate limit enumeration và log security events phù hợp.
- Làm response semantics và timing bớt để lộ khi có yêu cầu.
- Tránh để `NOT_FOUND` key chứa ID nhạy cảm raw.

**Không giải quyết kênh timing bằng lời hứa “mọi response sẽ có đúng cùng latency”**; đó là bài toán khó, cần đánh giá thực nghiệm và controls nhiều lớp.

## 28. Query-result cache: quyền thay đổi cả membership

Một query:

```text
GET /documents?team=finance&sort=updated_desc&page=0
```

trả IDs:

```json
{
  "ids": ["doc-A", "doc-B", "doc-C"],
  "total": 24
}
```

Nếu user A có quyền thấy 24 documents nhưng user B chỉ thấy 8, cache key chỉ theo `team=finance` là sai, kể cả khi **không cache body của document**.

### 28.1. Scope phải bao trùm cả bộ lọc quyền

Query identity có thể phụ thuộc:

- Tenant, team và resource ownership.
- Principal/role/permission graph version.
- Policy version/entitlement epoch.
- Filter/sort/page/cursor.
- Locale, query schema và index revision.
- Time-dependent visibility và sharing configuration.

### 28.2. Tách “shared candidates” và “authorized results”

Một phương án:

```text
Shared index cache:
  IDs public-in-tenant candidates (không chứa private membership)
      |
Per-request authorization filter
      |
Authorized response
```

Nhưng phải kiểm tra:

- Candidate list có tự làm lộ sự tồn tại của tài liệu restricted không?
- Sau lọc, `totalCount`/facets/page có chính xác không?
- Dữ liệu phân trang có thiếu items sau lọc không?
- Authorization filtering phải chạy trước response và không bị cache interceptor skip.
- Nếu cần page/count chính xác theo quyền, nên thực hiện filter trong authoritative query/index thay vì sửa trang sau khi lấy.

**Không thể dùng query ID cache chung để giả định mọi user có cùng membership.**

## 29. Chống cache stampede không được làm suy yếu bảo mật

Các kỹ thuật single-flight/distributed locks/refresh-ahead giúp giảm tải nguồn. Nhưng:

- Gộp hai requests cùng key chỉ an toàn nếu chúng **được phép chia sẻ kết quả**.
- Fallback “serve stale” chỉ hợp lệ nếu value còn trong security/freshness grace window.
- Redis timeout không phải lý do bỏ qua authorization.
- Đọc từ replica lag có thể trả permission state đã revoke.
- Loader phiên bản cũ hoàn tất sau write có thể hồi sinh dữ liệu bị xóa.

### 29.1. Race minh họa

```mermaid
sequenceDiagram
    participant A as Loader A
    participant S as Source
    participant W as Writer / revoke
    participant C as Cache
    A->>S: Read authorized snapshot v41
    S-->>A: v41
    Note over A: Loader xử lý chậm
    W->>S: Commit revoke/data v42
    W->>C: Evict hoặc publish v42
    A->>C: Put v41 hoàn tất muộn
    Note over C: Nếu unconditional put, v41 có thể hồi sinh
```

Cần conditional publish/generation/tombstone nếu consistency contract không chấp nhận version regression. **Bulkhead, TTL và encryption không tự ngăn stale refill**.

### 29.2. Lúc outage phải bảo vệ nguồn

Khi Redis lỗi, fail-open “cache error → DB” không giới hạn có thể làm DB sập. Dùng origin bulkhead/concurrency limit, bounded queue, timeout, circuit breaker và retry budget. Khi không thể xác nhận quyền hoặc freshness, phải chọn **fail-safe theo domain policy**, không trả cached private data vô điều kiện.

## 30. Logging, tracing và metrics: không tạo một cache PII khác

Ví dụ log không an toàn:

```text
DEBUG Redis GET profile:email:person@example.test
ERROR Unable to deserialize {"resetToken":"...", "phone":"..."}
TRACE cache.miss key=session:Bearer <token>
```

Ngay cả khi Redis key chỉ tồn tại 30 giây, logs có thể tồn tại nhiều tuần.

### 30.1. Hướng instrumentation an toàn hơn

```text
cache_name = "safeProfileSummary"
cache_tier = "redis_l2"
outcome = "MISS"
classification = "CONFIDENTIAL"
query_class = "profile_by_id"
tenant_class = "enterprise"
duration_ms = 4.2
```

Đây là **label đề xuất**; không tự động có trong Micrometer/Spring Cache.

- Không dùng `rawCacheKey`, email, token, customer ID hoặc HMAC digest làm metric label có cardinality cực cao.
- Nếu cần correlation, dùng opaque request ID/trace ID được quản lý với retention và access phù hợp.
- Redact exception messages và serialized values; không log payload mặc định.
- Trace attributes có thể được gửi sang bên thứ ba; xem hợp đồng xử lý dữ liệu.
- Giới hạn quyền truy cập logs và thời gian lưu giữ theo data classification.
- Key digest cũng có thể là identifier gián tiếp; không mặc định “được phép log vì đã hash”.

### 30.2. Metrics cần đo

| Nhóm | Metric/kiểm tra |
| --- | --- |
| Tầng cache | L1/L2/CDN HIT, MISS, STALE, ERROR riêng |
| Correctness | SourceVersion regression, stale served, invalidation lag |
| Security | Cross-tenant/cross-user denial tests, cache policy violations |
| Data lifecycle | Delete/purge pending, event retry/lag, backup retention progress |
| Access | Redis ACL denials, unusual key scan/read patterns |
| Performance | Origin QPS, cache latency p95/p99, heap/GC, Redis memory |
| Privacy | Log redaction findings, PII field inventory drift |
| Capacity | Evictions, payload bytes, query key cardinality |

Không đưa principal/tenant IDs chi tiết vào metrics chỉ để “quan sát tốt hơn”; mức detail cần cân bằng với privacy và cardinality.

## 31. Spring/Redis: ghi và đọc fixed DTO có kiểm tra scope

Ví dụ `StringRedisTemplate` với codec fixed DTO; mục tiêu là nhấn mạnh **chỉ cache safe projection** và **kiểm tra value trên HIT**. Mọi types phụ thuộc ứng dụng được định nghĩa rõ trong ví dụ.

```java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class SafeProfileCache {
    private final StringRedisTemplate redis;
    private final ProfileCodec codec;
    private final SensitiveCacheKeyFactory keys;

    public SafeProfileCache(
            StringRedisTemplate redis,
            ProfileCodec codec,
            SensitiveCacheKeyFactory keys) {
        this.redis = redis;
        this.codec = codec;
        this.keys = keys;
    }

    public ProfileSummary find(
            String tenantId, String profileId, long nowMillis) {

        String key = keys.profileKey(tenantId, profileId);
        String serialized = redis.opsForValue().get(key);
        if (serialized == null) {
            return null; // MISS, không phải NOT_FOUND.
        }

        ProfileEnvelope value = codec.decode(serialized);
        if (value.schemaVersion() != 3
                || !tenantId.equals(value.tenantId())
                || !profileId.equals(value.profileId())
                || nowMillis >= value.validUntilEpochMillis()) {
            // Không dùng lại sai identity/version/deadline.
            // Eviction bất đồng bộ/có kiểm soát nếu phù hợp.
            return null;
        }
        return value.summary();
    }

    public void put(
            String tenantId, String profileId,
            ProfileEnvelope value, Duration ttl) {

        if (!tenantId.equals(value.tenantId())
                || !profileId.equals(value.profileId())
                || ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException("invalid cache value");
        }
        String key = keys.profileKey(tenantId, profileId);
        redis.opsForValue().set(key, codec.encode(value), ttl);
    }

    public record ProfileEnvelope(
            int schemaVersion,
            String tenantId,
            String profileId,
            long sourceVersion,
            long validUntilEpochMillis,
            ProfileSummary summary) {}

    public record ProfileSummary(
            String publicDisplayName,
            String publicAvatarUrl) {}

    public interface ProfileCodec {
        ProfileEnvelope decode(String json);
        String encode(ProfileEnvelope value);
    }
}
```

### 31.1. Điều ví dụ chưa làm

- `ProfileCodec` phải được triển khai bằng serializer **fixed schema**, không polymorphic deserialization tùy tiện.
- Method `find` **không tự authorize caller**; authorization bắt buộc ở use case trước khi gọi.
- `put` chưa tự kiểm tra `validUntilEpochMillis - now`; production phải dùng **remaining hard TTL** và không cache value đã quá hạn.
- `put` chưa chống **stale writer v41 ghi đè v42**; cần conditional compare-and-publish/epoch.
- Redis exception phân biệt ERROR với MISS; không catch rồi trả `null` mặc định.
- Không có distributed invalidation/Caffeine L1/CDN purge.
- DTO `ProfileSummary` chỉ là ví dụ khi hai trường được chia sẻ an toàn cho đúng scope; nếu displayName/avatar không public trong tenant, phải đổi projection/key/policy.

### 31.2. Lý do không dùng `@Cacheable` cho toàn policy

Annotation rất tiện cho read đơn giản, nhưng nếu cần auth per-request, HMAC key, schema validation, encryption, sourceVersion gating và multi-tier TTL, một **cache adapter rõ** dễ kiểm tra hơn. Vẫn có thể dùng Spring Cache bên trong adapter khi hợp đồng đủ đơn giản.

## 32. Kiểm thử: xác minh bảo mật trên cache HIT, không chỉ MISS

Một bộ test tối thiểu:

| Kịch bản | Kết quả PASS |
| --- | --- |
| User A được phép, cache MISS | Trả đúng scoped safe DTO |
| User B không có quyền, cache đã warm bởi A | B bị DENY, không thấy cached value |
| Tenant t1/t2 cùng profile ID | Không va key/không trả chéo |
| ADMIN/MEMBER khác field visibility | Không dùng chung privileged DTO |
| Logout/revoke quyền | Không cho access trái quyền từ HIT cũ |
| Access token bị đổi | Không có raw token trong key/value/log |
| Redis cache key được liệt kê | Không chứa email/phone/national ID/secrets |
| Redis value decode sai schema/tenant | Reject, không trả dữ liệu |
| Redis timeout | ERROR riêng MISS; không cache fallback sai |
| DB trả NOT_FOUND | Negative marker scoped, TTL ngắn nếu policy cho phép |
| DB trả FORBIDDEN | Không dùng NOT_FOUND toàn cục hoặc lộ existence |
| Source UPDATE v42, loader v41 tới muộn | Không hồi sinh stale sensitive snapshot |
| Xóa dữ liệu | Purge Redis/L1/dependent query/edge theo scope |
| CDN public key path collision | Không lẫn currencies/locales/users |
| HTTP billing private | Response cuối có `no-store` |
| HTTP profile private có TTL | CDN không cache, logout/risk policy được đáp ứng |
| Caffeine heap dump operational test | Không vô tình lưu raw credentials |
| Backup/retention policy review | Backup copies có access/lifecycle được kiểm soát |
| Rolling deploy schema change | Không deserialize sai type/lộ trường mới |
| Caffeine L1 Pod B stale | Không vượt hard freshness/revocation SLA |

### 32.1. Cách test thực tế với hai tài khoản

1. Dùng **tài khoản thử A và B**, trong hai tenants hoặc hai roles.
2. Warm cache bằng request A có quyền.
3. Gửi request B cùng resource ID nhưng không có quyền.
4. Kiểm tra response không chứa bất kỳ trường A-only nào.
5. Đổi quyền của A; request lại khi cache còn HIT.
6. Thử route trực tiếp origin và qua CDN/reverse proxy.
7. Thử Redis unavailable và L1 warm/cold.
8. Kiểm tra logs/traces không ghi raw IDs/tokens/PII.
9. Kiểm tra xóa/invalidation theo yêu cầu data lifecycle.

### 32.2. Kiểm thử MockMvc về no-store

Ví dụ sườn integration test với Spring Security context phù hợp:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.springframework.http.HttpHeaders;

@Test
void billingIsNotHttpCacheable() throws Exception {
    mockMvc.perform(get("/me/billing")
            .principal(() -> "test-user"))
        .andExpect(status().isOk())
        .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("no-store")));
}
```

`mockMvc` và fixture service/security phải được tạo/inject trong test. Điều này kiểm tra một đường controller; **cần thêm wire tests qua gateway/CDN** và review security filters vì nơi trung gian có thể thay header.

### 32.3. Không test dữ liệu nhạy thật

Sử dụng synthetic test records và tokens giả. Không đưa hồ sơ sức khỏe/ngân hàng thật vào CI logs hoặc artefacts để chứng minh hệ thống “có bảo mật”.

## 33. Quy trình security review trước khi bật cache

Một đề xuất nên được review thành tài liệu ngắn gồm:

### 33.1. Data inventory

```text
Name: CustomerProfileSafeSummary
Purpose: HIỂN THỊ TRONG TENANT
Source authority: Customer DB
Fields cached: opaqueUserId, displayName
Excluded: email, phone, passwordHash, resetToken, address
Classification: INTERNAL / CONFIDENTIAL theo policy
Visibility: scoped tenant + resource authorization
```

### 33.2. Data flow và access

```text
Entry points:   REST API / service method
Readers:        catalog-query-service
Writers:        event-driven refresh after commit
Cache tiers:    Caffeine L1 + Redis L2
HTTP policy:    private/no-store tùy response
Secrets:        none in cache value or key
Redis access:   service ACL + TLS
Logs:           no raw keys/payloads
```

### 33.3. Lifecycle và safety gates

```text
Key:         versioned, canonical, tenant-scoped
Value:       fixed-schema immutable DTO
TTL:         within freshness/retention budget
Invalidation: update, revoke, delete, permission change
Failure:     Redis ERROR != MISS; auth must run
Deletion:    Redis/L1/query/edge + backup lifecycle
Testing:     cross-tenant, auth-hit, revoke, stale refill
Metrics:     stale served, invalidation lag, access violations
Rollback:    disable cache, read authoritative source
```

Chỉ khi rủi ro và kiểm soát được chứng minh, mới ưu tiên tối ưu hit rate, memory hoặc TTL dài hơn.

## 34. Xử lý sự cố khi dữ liệu nhạy đã bị cache sai

Một ví dụ: endpoint `/me/orders` vô tình gửi `public, max-age=600` và CDN lưu response của user A.

Quy trình ứng phó theo khả năng của tổ chức:

1. **Ngăn phát tán tiếp:** disable shared caching cho route và sửa origin/edge policy.
2. **Purge cache sai:** các CDN keys/PoPs và server cache keys liên quan.
3. **Thu thập bằng chứng có kiểm soát:** thời điểm bắt đầu, paths, cache headers, phạm vi users/tenants, edge logs (tránh copy thêm dữ liệu nhạy vào ticket).
4. **Kiểm tra nguồn gốc:** có cache key thiếu user/tenant, header `public`, authorization bypass hay middleware override?
5. **Xem xét credentials:** nếu lộ token/secret, cần revoke/rotate theo incident procedure.
6. **Đánh giá bản sao ngoài active cache:** backups/logs/browser copies không tự mất chỉ vì purge CDN.
7. **Thông báo/escalate** theo quy trình security/privacy và yêu cầu áp dụng; không tự suy nghĩa vụ pháp lý.
8. **Thêm regression tests và giám sát** để ngăn lặp lại.
9. **Giữ audit trail**, tránh đưa payload chứa PII vào báo cáo chia sẻ rộng.
10. **Đánh giá rollback và containment** để giảm downtime nhưng vẫn không phục vụ private response sai.

**Đổi header mới không xóa hồi tố các object đã được shared cache lưu trước đó.** Khi xảy ra leak thật, đây là security incident, không chỉ là một lỗi “TTL quá cao”.

## 35. Những ngộ nhận phổ biến

| Ngộ nhận | Thực tế |
| --- | --- |
| “Redis nằm nội bộ nên có thể cache bất kỳ PII” | Internal network không thay auth, ACL, retention, data minimization |
| “Hash email là ẩn danh hoàn toàn” | Dữ liệu dễ đoán có thể bị dictionary attack, còn linkability |
| “HMAC key đồng nghĩa không cần authorization” | HMAC bảo vệ khả năng đoán key, không cấp quyền |
| “Mã hóa Redis value làm dữ liệu được phép cache” | Storage permission/policy vẫn phải được đánh giá |
| “Private nghĩa là browser không lưu” | Private HTTP cache có thể lưu |
| “No-cache nghĩa là không lưu” | Có thể lưu nhưng phải revalidate |
| “No-store tự xóa mọi bản cũ” | Không xóa hồi tố CDN/browser/backup |
| “Public đồng nghĩa user đã đăng nhập” | Public caching có thể bỏ qua edge authorization nếu cấu hình sai |
| “Set-Cookie chắc chắn ngăn CDN lưu” | Không nên dựa vào như một bảo đảm mọi provider |
| “URL có tenant là đủ cô lập cache” | Phải auth tenant và key thật phù hợp, dữ liệu scope đúng |
| “Cache key có tenant nên mọi người trong tenant được xem” | Role/resource-level permission vẫn có thể khác |
| “@Cacheable giữ auth check trong method” | HIT có thể skip method body |
| “Permission ALLOW chỉ là boolean, có thể TTL dài” | Stale ALLOW sau revoke có hậu quả lớn |
| “NOT_FOUND và FORBIDDEN có thể dùng một negative key” | Có thể lộ existence hoặc trả sai scope |
| “TTL Redis là retention limit của backup” | Backup/logs/snapshots có lifecycle riêng |
| “DEL key xóa dữ liệu ở mọi tầng” | L1/CDN/query/backup có thể còn bản sao |
| “Redis SET v42 tự xóa Caffeine Pod B v41” | Caffeine local không tự nhận thay đổi |
| “Encryption giải quyết key collision” | Không, value được giải mã vẫn có thể trả nhầm |
| “Cache query IDs không chứa PII nên public” | Membership và count có thể tiết lộ dữ liệu nhạy |
| “Cache HIT nhanh nghĩa là an toàn” | Timing, auth và freshness đều cần test |
| “No raw PII trong value thì không cần review logs” | Key/trace/metrics có thể chứa identifiers |
| “Session lưu Redis giống catalog cache” | Security state cần durability/revocation policy riêng |
| “SourceVersion mới thì query page chắc đúng” | Membership/order/count có query revision riêng |
| “Fallback stale an toàn khi Redis outage” | Chỉ khi quyền và freshness contract cho phép |
| “QA security chỉ cần unit test” | Phải test proxy, nhiều pods, edge, lifecycle và fault cases |

## 36. Checklist phê duyệt trước khi cache

1. **Đã xác định owner/source authority** của dữ liệu chưa?
2. **Đã phân loại từng trường và derived data** chưa?
3. **Có trường nào không được lưu** theo policy không?
4. **Đã tạo projection tối thiểu** chưa?
5. **Cache key có raw PII/secret** hoặc identifier dễ suy ra không?
6. **Key có env/tenant/resource/projection/version/scope** đúng không?
7. **User/role/permission scope** có ảnh hưởng output không?
8. **Authorization luôn chạy trên HIT** tại đúng boundary không?
9. **Permission revoke/logout** được xử lý theo SLA nào?
10. **HTTP private/public/no-cache/no-store** đã đúng semantics chưa?
11. **CDN key/Vary/edge auth** đã được kiểm thử với hai tài khoản chưa?
12. **Caffeine** có chứa mutable PII/heap-dump risk không?
13. **Redis** có TLS/ACL/credential rotation/namespace phù hợp không?
14. **Encryption** có cần không và keys được quản lý thế nào?
15. **Serializer** có fixed schema và không native polymorphic deserialization không?
16. **TTL/freshness** có nằm trong business và retention policy không?
17. **Hard deadline khi L2→L1** có giữ source age không?
18. **UPDATE/DELETE/revoke event** có durable, idempotent và được theo dõi không?
19. **Stale refill/generation** có được kiểm soát khi loader đến muộn không?
20. **NOT_FOUND/FORBIDDEN/TIMEOUT** đã được tách rõ chưa?
21. **Query page IDs/facets/count** có làm lộ group membership không?
22. **Backup/log/trace/metric** có data lifecycle đúng classification không?
23. **Redis outage/fallback** có giữ authorization, source budget và data correctness không?
24. **Security tests** cross-tenant/user/role đã chạy với cache warm chưa?
25. **Purge/incident runbook** đã có đường xử lý nếu phát hiện lộ dữ liệu chưa?
26. **Hiệu quả đo được** có đủ lớn để chấp nhận chi phí bảo mật bổ sung không?
27. **Có thể tắt cache và đọc nguồn** mà nghiệp vụ vẫn đúng không?

## 37. Bài tập tình huống: phân loại và chọn nơi cache

Một hệ thống đa tenant sử dụng Spring Boot, Caffeine L1 trên 12 pods, Redis L2 và CDN. API có login qua gateway. Công ty muốn tăng hit rate nhưng chưa có phân loại dữ liệu rõ.

Dữ liệu/endpoint:

```text
A. /assets/app.7b2f.js - JS có hash trong URL, public.
B. /catalog - danh mục public, giá theo currency/locale.
C. /tenants/t1/customers/123 - trả tên, email, phone, riskFlag.
D. /me/billing - hóa đơn và payment method reference.
E. /me/profile - displayName và avatar, user đã login.
F. /auth/refresh - trả refresh token mới.
G. /documents?team=finance - list IDs, count, facets;
   membership khác nhau giữa ADMIN và MEMBER.
H. /permissions/check - kết quả ALLOW/DENY, admin có thể revoke.
I. /users/{id}/reset - gửi password-reset token.
J. /search?q=... - query có keyword chứa email của người dùng.
```

Các thay đổi đang được đề xuất:

```text
1. @Cacheable("profiles", key="#customerId") cho toàn CustomerEntity.
2. CDN Cache-Control: public, max-age=600 cho mọi GET.
3. Redis key: email:<raw email> cho search personalization.
4. Cache permission ALLOW 30 phút không event invalidate.
5. Redis chứa toàn object Customer với passwordHash/resetToken.
6. Khi logout: DEL Redis session key, không kiểm tra browser cache.
7. Khi Redis lỗi: dùng cached ALLOW cũ để bảo đảm UX.
8. Cache search result IDs chung theo team, không có role/epoch.
9. TTL 2 phút và khẳng định đáp ứng yêu cầu xóa mọi bản sao.
10. L1 Caffeine sao chép L2 value với full TTL mới sau mỗi GET.
```

### 37.1. Câu hỏi

1. Phân loại A, B, C, D, E, F, G, H, I, J theo mô hình PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED, nêu khi nào context làm thay đổi classification.
2. Vì sao cache cả `CustomerEntity` là rủi ro dù endpoint chỉ trả một vài trường?
3. Với A, tại sao browser/CDN cache dài có thể phù hợp?
4. Với B, cần gì để không trả giá USD cho request VND?
5. Vì sao C có thể cần projection và tenant/role-specific authorization?
6. Header HTTP nào nên là lựa chọn bảo thủ cho D khi không được lưu response?
7. Khi nào E có thể dùng `private, max-age=30` và khi nào phải `no-store`?
8. Vì sao F/I không nên cache raw token trong generic performance cache?
9. Với G, chỉ lưu IDs có thật sự vô hại không?
10. Với H, TTL ALLOW 30 phút có thể vi phạm yêu cầu gì khi revoke?
11. Vì sao Redis key chứa raw email là rủi ro ngay cả khi value được mã hóa?
12. SHA-256(email) có đủ ẩn danh không? HMAC có ưu điểm gì và giới hạn nào?
13. Tại sao `@Cacheable` bao cả authorization trong body có thể sai?
14. Nếu key chỉ gồm `customerId`, user thuộc tenant khác có thể bị ảnh hưởng ra sao?
15. Nếu Admin/Member cùng đọc Customer 123 nhưng quyền xem riskFlag khác nhau, thiết kế key/DTO ra sao?
16. Vì sao `public` với GET có Authorization là thiết kế cần review nghiêm?
17. `no-cache` có thay `no-store` khi chứa payment details không?
18. Logout chỉ `DEL` một Redis key có xóa mọi browser/CDN/backup copies không?
19. Khi quyền revoke, cần authoritative check/event/generation nào?
20. Redis key tồn tại 2 phút có chứng minh backup đã xóa sau 2 phút không?
21. Vì sao L2 value còn 5 giây hard TTL không thể được copy L1 với full 2 phút?
22. Cache query IDs theo team có cần role/permission epoch không?
23. Nếu Redis TIMEOUT, có được cache empty result hoặc trả ALLOW cũ vô hạn không?
24. Source loader v41 hoàn tất sau deletion v42, cần chống stale resurrection thế nào?
25. Nêu năm fields/metadata cần kiểm tra trước khi dùng một cached profile envelope.
26. Với multi-tenant Redis, key prefix có thay ACL/credential isolation không?
27. Nêu ít nhất tám kiểm thử/fault cases trước rollout.
28. Đề xuất ba metrics bảo mật, ba metrics freshness và ba metrics hiệu năng.
29. Nếu phát hiện CDN đã lưu response user A và trả cho B, bước containment đầu tiên là gì?
30. Viết một mẫu “cache data classification record” cho ProductCard public-in-tenant, bao gồm source, fields, scope, TTL, purge, fallback và test.

### 37.2. Gợi ý đối chiếu

1. A PUBLIC; B PUBLIC nếu currency/locale và giá không cá nhân hóa; C CONFIDENTIAL, D CONFIDENTIAL/RESTRICTED theo policy; E CONFIDENTIAL/INTERNAL tùy nội dung và consent; F/I RESTRICTED; G có thể CONFIDENTIAL vì membership; H nhạy về integrity; J có PII trong query. Không coi classification tuyệt đối khi thiếu ngữ cảnh.
2. Cache chứa cả passwordHash/resetToken/phone/riskFlag dù response không dùng; tạo bản sao và rủi ro log/dump/leak.
3. URL có content hash thay khi bytes đổi; dùng `public, max-age` dài và `immutable` nếu hợp đồng cho phép, HTML entrypoint policy riêng.
4. Cache key/Vary/URL phải chứa currency và locale khi ảnh hưởng response; test variant.
5. DTO chỉ field cần; auth tenant+resource+field visibility chạy mỗi request.
6. `Cache-Control: no-store`, đồng thời auth và server cache policy riêng.
7. Chỉ dùng `private` khi browser được phép giữ data trong 30 giây và logout/revoke được chấp nhận; dữ liệu cần không lưu thì `no-store`.
8. Chúng là credentials/secrets; generic cache có eviction/backup/key leakage, cần security state handling riêng.
9. Không; IDs/count/facets có thể tiết lộ nhóm finance và quyền membership.
10. Revoke có thể phải hiệu lực ngay hoặc trong SLA nhỏ hơn 30 phút; stale ALLOW sai.
11. Key nằm trong logs/scan/monitor và có thể bị ai có quyền Redis đọc/đoán; encryption value không che key.
12. Không; dễ brute force/dictionary. HMAC keyed digest khó dò nếu secret an toàn nhưng không thay authorization.
13. HIT bỏ qua method body, gồm auth/audit; tách vào use case luôn chạy.
14. Customer 123 có thể tồn tại ở tenant khác, key collision dẫn tới leak.
15. Cache common safe DTO sau auth, hoặc cache theo visibility scope/version có kiểm soát; không share privileged view.
16. Response public có thể cho shared cache lưu; auth/edge security và provider rules phải được review.
17. Không. `no-cache` cho lưu nhưng phải revalidate; `no-store` cấm HTTP cache storage.
18. Không; cần lifecycle nhiều tầng, key purge, edge/browser policy và backups.
19. Authoritative auth check/revocation epoch/permission version hoặc invalidation durable; fail-safe khi không xác thực được.
20. Không. Backup/logs/snapshots retention riêng.
21. Remaining hard TTL ≤5 giây hoặc validate deadline ở mỗi L1 HIT; không reset source age.
22. Có khi membership khác giữa roles/users; hoặc query authoritative theo permissions và không shared cache.
23. Không. TIMEOUT là ERROR, không phải EMPTY; stale ALLOW chỉ nếu policy đặc biệt chấp nhận và vẫn được xác thực an toàn.
24. Conditional publish/sourceVersion/generation/tombstone, đặc biệt khi key đã bị xóa.
25. TenantId, profileId, schemaVersion, sourceVersion, validUntil và permission scope/version nếu cần.
26. Không. Prefix chỉ tổ chức keys; ACL/network/credential separation vẫn cần.
27. Cross-tenant, cross-role, auth on HIT, logout/revoke, Redis timeout, source stale loader, CDN variants, no-store headers, log redaction, deletion propagation, HMAC rotation.
28. Security: deny-on-hit violations, cross-scope tests, log PII findings; freshness: stale served, invalidation lag, version regressions; performance: origin QPS, cache hit per-tier, API p95/p99.
29. Stop public caching route/edge rule, purge stored objects, xác định phạm vi và xử lý incident theo quy trình.
30. Ví dụ: PUBLIC trong tenant, ProductCard fields sku/title/listPrice, source Product DB v42, key tenant+SKU+projectionSchema, TTL/hard freshness 30s, evict on ProductChanged after commit, auth at route, fallback source bounded, tests cross-tenant/price update/stale loader/edge header.

## Ghi nhớ

**Phân loại dữ liệu là điều kiện tiên quyết của cache design.** Một dữ liệu được phép nằm trong database **không có nghĩa** được phép nhân bản sang CDN, browser, Caffeine, Redis, logs và backups. Hãy phân loại **từng field, whole representation, cache key, metadata và các giá trị suy ra**; ưu tiên DTO tối thiểu, key có tenant/visibility scope và không chứa raw token/email/PII. **PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED** là khung để định hướng, nhưng chính sách thực tế phụ thuộc mục đích, quyền, ngành và tổ chức. `@Cacheable` có thể bỏ qua method body trên HIT nên authorization bắt buộc phải ở ranh giới luôn chạy; `private` cho browser lưu còn `no-store` yêu cầu HTTP cache không lưu, và `no-cache` không thay thế `no-store`. Redis cần ACL/TLS/secret management/backup lifecycle; HMAC hoặc encryption chỉ là các biện pháp bổ sung, **không thay quyền truy cập**. TTL, sourceVersion, generation, after-commit invalidation và deletion scope phải bảo vệ cả freshness lẫn revocation; `DEL` một key không xóa mọi bản sao. Kiểm thử bảo mật phải làm trên **cache HIT đã warm**, nhiều users/tenants, nhiều pods, CDN edge và trường hợp lỗi. Hiệu năng có giá trị khi nó **không đánh đổi tính bí mật, tính đúng đắn và quyền riêng tư**.
