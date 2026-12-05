# Thiếu ngữ cảnh trong khóa làm trả nhầm dữ liệu

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao hai request cùng một `productId` hoặc `query` **không mặc nhiên** được dùng cùng cache entry.
- Phát biểu điều kiện đúng của key: những request chung key phải tương đương về **giá trị trả về và phạm vi được phép sử dụng**, dưới cùng chính sách hiệu lực.
- Liệt kê các chiều ngữ cảnh ảnh hưởng kết quả: tenant, quyền/principal, locale, region/currency, đơn vị, thời gian hiệu lực, phiên bản API/schema, feature flag, bộ lọc, thứ tự, phân trang và phạm vi nguồn.
- Phân biệt **thiếu chiều khóa** (*under-keying*) với **thừa chiều khóa** (*over-keying*) và đánh giá rủi ro bảo mật, tính đúng, cardinality, TTL, eviction.
- Xây dựng key có cấu trúc, canonicalization xác định và độ dài giới hạn để dùng với Caffeine, Redis, Spring Cache.
- Đặt authorization **trước điểm cache hit**, không để `@Cacheable` bỏ qua kiểm tra quyền khi trả value.
- Phối hợp key version/generation, invalidation, sourceVersion và multi-level cache; hiểu vì sao TTL ngắn hoặc `DEL` không thể tự sửa key bị thiết kế sai.
- Viết test đối chiếu cặp ngữ cảnh, kiểm thử quyền tenant, property-based/metamorphic tests, integration tests và chỉ số quan sát lỗi key.
- Lập quy trình xử lý sự cố khi một cache key đã có nguy cơ trả dữ liệu của người dùng hoặc tenant khác.

## 1. Một lỗi tưởng nhỏ có thể trở thành rò rỉ dữ liệu

Trong module **DATA_CACHING**, cache được dùng để giảm độ trễ, giảm tải database, kiểm soát độ mới và dung lượng. Caffeine (trong JVM), Redis (phân tán) và Spring Cache giúp tránh nhiều lần tải cùng dữ liệu. Nhưng cache chỉ hoạt động đúng khi **định nghĩa “cùng dữ liệu” đúng**.

Ví dụ một dịch vụ thương mại điện tử phục vụ nhiều doanh nghiệp:

```text
Request A:
  tenant=t9, product=42, locale=vi, currency=VND
  -> "Bàn gỗ", 2.500.000 VND, giá riêng của t9

Request B:
  tenant=t10, product=42, locale=en, currency=USD
  -> "Wooden table", 109 USD, giá riêng của t10

Cache key đang dùng:
  product:42
```

Nếu A tải dữ liệu và put vào `product:42` trước, B có thể hit lại **giá và mô tả của A**. Nếu hệ thống trả bản ghi hợp đồng/đơn hàng, đây không còn chỉ là lỗi hiển thị mà có thể là **cross-tenant data exposure**.

Một lần đọc chính xác key về mặt Redis không có nghĩa kết quả đúng với ngữ cảnh của request. `hitRate=99%` có thể đi cùng tỷ lệ **valid hit** thấp; không phải mọi cache hit đều đáng được tính là lợi ích.

**Trọng tâm:** trước khi tối ưu TTL, eviction hay chống stampede, phải giải quyết **key identity** và **authorization boundary**.

## 2. Phát biểu điều kiện đúng của cache key

Gọi:

- `x`: toàn bộ ngữ cảnh đã được xác thực của một yêu cầu đọc; gồm các tham số ảnh hưởng representation.
- `F(x)`: kết quả nghiệp vụ hợp lệ mà nguồn chuẩn sẽ xác định, trong cùng thời điểm/phiên bản nguồn và hợp đồng độ mới.
- `K(x)`: cache key do ứng dụng tạo.
- `A(x)`: tập quyền và ràng buộc cho phép phục vụ kết quả tương ứng.

Điều kiện tối thiểu để **dùng chung entry** là:

\[
K(x_1)=K(x_2)
\Longrightarrow
F(x_1)\equiv F(x_2)
\quad \text{và cache value có thể được dùng hợp lệ ở cả hai ngữ cảnh.}
\]

Dấu `\equiv` là **tương đương theo hợp đồng nghiệp vụ**, không nhất thiết mọi byte serialized phải giống nhau nếu có các trường không liên quan. Cần xét cả source version, schema, hiệu lực thời gian và quyền.

Phản ví dụ:

```text
K(t9, product42) = "product42"
K(t10, product42) = "product42"

F(t9, product42) != F(t10, product42)
=> Điều kiện đồng key bị vi phạm.
```

**Không đủ:** key khác nhau không tự chứng minh user có quyền; key chỉ là định danh cache, không là cơ chế phân quyền. Một người dùng đoán đúng `tenant:t10:order:99` **vẫn phải bị chặn** tại application authorization.

### Có cần đưa mọi thông tin request vào key?

Không. Chỉ đưa các chiều thực sự **tác động tới value, khả năng được phép tái sử dụng hoặc ranh giới hiệu lực**.

Ví dụ một public country code list giống nhau cho mọi tenant có thể dùng key toàn cục `public:country-codes:v2`. Đưa userId, sessionId và traceId vào key không làm dữ liệu đúng hơn, chỉ gây fragmentation và memory churn.

## 3. Thiếu chiều khóa và thừa chiều khóa

| Lỗi thiết kế | Dấu hiệu | Tác hại |
| --- | --- | --- |
| **Under-keying** | Hai context không tương đương dùng cùng `K` | Trả sai data; rò rỉ tenant; sai tiền tệ/quyền |
| **Over-keying** | Hai context tương đương tạo keys khác nhau | Hit ratio giảm, memory tăng, nguồn tải lặp |
| **Non-canonical key** | Cùng ngữ cảnh nhưng viết khác nhau tùy path | Miss/duplicate; invalidation khó |
| **Ambiguous encoding** | Nhiều tuple đầu vào serialize thành một chuỗi | Collision logic, không chỉ hash collision |
| **Wrong ownership** | Key không chứa đúng source/domain owner | Xóa/ghi đè chéo service |
| **Stale key schema** | Deploy mới hiểu cùng key theo representation khác | Deserialization lỗi, cache poisoning, sai field |
| **AuthZ-after-hit** | Quyền chỉ kiểm trong thân method `@Cacheable` | Hit bypass kiểm tra bảo mật |
| **Unbounded key dimension** | Gắn raw user agent, free-text, request ID | Key explosion, eviction và stampede |

Mục tiêu không phải “key dài nhất”. Mục tiêu là **key đủ ngữ cảnh, chuẩn hóa được, quản lý được và gắn đúng vòng đời dữ liệu**.

## 4. Lập bảng chiều ngữ cảnh trước khi viết code

Một cách thực tế là viết **context ledger** cho từng cache namespace:

| Chiều | Tác động đến value? | Ảnh hưởng permission? | Có nên trong key? |
| --- | --- | --- | --- |
| `environment` / service owner | Tách deployment/source | Tách quyền vận hành | Có ở namespace hoặc cluster |
| `tenantId` | Giá/dữ liệu riêng tenant | Có | Bắt buộc nếu value theo tenant |
| `productId` | Xác định resource | Không tự đủ quyền | Có |
| `locale` | Bản dịch/text/date labels | Có thể | Có nếu value được localize |
| `currency` | Tiền hiển thị/rounding | Có thể | Có nếu giá thuộc projection |
| `region/taxZone` | Giá/thuế/hạn chế bán | Có thể | Có nếu quyết định kết quả |
| `userId/role/entitlements` | Value cá nhân hóa/ẩn field | Có | Tùy projection; thường kiểm quyền ngoài cache |
| `page/size/cursor` | Danh sách trả về | Không tự | Có nếu cache chính danh sách |
| `sort/filter/query` | Thành phần/thứ tự kết quả | Không tự | Có sau canonicalization |
| `featureFlag/experimentBucket` | Thuật toán/shape khác nhau | Có thể | Có nếu kết quả khác |
| `model/schema/apiVersion` | Hình dạng serializer/contract | Có thể | Có namespace hoặc projection key |
| `sourceVersion/generation` | Độ mới và thế hệ | Có thể | Dùng trong key hoặc envelope/protocol |
| `traceId/requestId` | Chỉ để quan sát | Không | Thường **không** |
| `timestamp hiện tại` | Không phải lúc nào ảnh hưởng | Có thể | Không nhét raw `now` mỗi request; dùng time bucket/validity rõ nếu cần |

**Quy trình:** hỏi từng chiều “Nếu thay duy nhất biến này mà giữ các biến khác, phản hồi hợp lệ có đổi không?”. Nếu **có**, key/projection phải phân biệt hoặc cache chỉ nên chứa phần **bất biến chung** rồi biến đổi sau.

## 5. Phân tích dữ liệu theo lớp chia sẻ

```mermaid
flowchart TD
    A[Request đã được xác thực] --> B{Dữ liệu chung hay theo ngữ cảnh?}
    B -->|Public / invariant| C[Shared cache: public namespace]
    B -->|Tenant-specific| D[Key chứa trusted tenant + variant]
    B -->|Personalized| E{Có tách phần chung được không?}
    E -->|Có| F[Cache shared base projection]
    F --> G[Apply per-user policy/format outside cache]
    E -->|Không| H[Scope theo principal/permission-version hoặc không cache]
    C --> I[TTL/version/schema guard]
    D --> I
    G --> J[Authorize trước khi phục vụ]
    H --> J
```

Ba phạm vi chia sẻ thường gặp:

1. **Public projection:** cùng value cho mọi người; ví dụ mô tả sản phẩm công khai đã chuẩn hóa. Có thể cache chung nếu không chứa nội dung cá nhân.
2. **Tenant/segment projection:** tên, giá, chính sách, quyền theo tenant/segment; key phải mang chiều phân biệt thích hợp.
3. **Principal-specific projection:** dashboard, coupon cá nhân, order detail, gợi ý riêng. Có thể cần key theo principal/scope/version hoặc **không dùng shared cache** vì rủi ro cao.

**Lưu ý:** đưa `userId` vào key không thể thay thế kiểm tra quyền hiện hành, nhất là khi user bị thu hồi quyền đối với resource trong khi entry vẫn còn TTL.

## 6. Sai tenant là lỗi correctness đồng thời là lỗi bảo mật

Giả sử database dùng compound key `(tenant_id, order_id)` nhưng Spring cache chỉ key theo `orderId`.

```java
@Cacheable(cacheNames = "orders", key = "#orderId")
public OrderView load(String tenantId, long orderId) {
    return repository.findOrder(tenantId, orderId);
}
```

Nếu tenant A và B cùng có order `1001`:

```text
A: load(t9, 1001) => t9 order, cache key "1001"
B: load(t10, 1001) => HIT "1001", trả t9 order
```

Tùy cấu hình, default Spring `SimpleKeyGenerator` có thể dùng **tất cả tham số** nếu không có `key` custom; ở ví dụ, lỗi do biểu thức custom `key="#orderId"` đã bỏ tenant. Một method khác chỉ nhận `orderId`, lấy tenant từ `ThreadLocal` hoặc `SecurityContext` trong body, cũng có thể sai ngay cả với default key generator.

### Quy tắc bắt buộc

- Lấy `tenantId` từ **principal/authority đã xác minh**, không tin raw `X-Tenant-ID` do client cung cấp nếu chưa authorize.
- Tách identity ở source/repository: query luôn lọc tenant cùng resource ID.
- Cache key phải chứa tenant nếu value là tenant-specific.
- Không cho client chỉ định Redis key hoặc cache prefix trực tiếp.
- Sau cache hit, vẫn kiểm tra quyền người dùng vào tài nguyên tại read boundary nếu domain yêu cầu.
- Test hai tenant **dùng cùng resource ID** — đây là test âm quan trọng hơn test với IDs khác nhau.

Nếu có admin cross-tenant access, policy phải quy định rõ admin identity được lấy projection tenant nào; **không** dùng một key chung `admin:order1001` có thể chứa bất kỳ tenant.

## 7. Quyền động và cá nhân hóa không chỉ là một biến role

Ví dụ một dashboard:

```text
user A, tenant t9:
  role=sales, allowedFields={sku, listPrice}

user B, tenant t9:
  role=finance, allowedFields={sku, listPrice, margin}

Both call GET /products/42
```

Nếu cache chứa **response đã lọc fields** nhưng key chỉ `t9:product42`, lần trả cho Finance có thể lưu cả `margin` rồi bị Sales đọc được.

Thêm `role` vào key có vẻ sửa được, nhưng vẫn còn rủi ro:
- Cùng role nhưng **row-level entitlements** khác nhau.
- Role bị thay hoặc revoke nhưng cached response còn TTL.
- Permission có policy version/feature gating.
- User đang dùng delegation/impersonation khác nhau.
- Field-level masking đổi theo country, business unit hoặc contract.

### Hai chiến lược an toàn

**Chiến lược A — cache shared base DTO, áp authorization mỗi request:**

```text
Authorize caller → read base projection scoped theo tenant
                → apply current field policy → response
```

Base projection phải được bảo vệ khỏi caller không có quyền ở application boundary và không được vô tình serialize thẳng ra HTTP.

**Chiến lược B — cache response đã personalize trong scope hẹp:**

```text
key = tenant + principal/permissionScope + policyVersion
      + resource + representation version
```

Cần giới hạn TTL, retention, per-user cardinality và invalidation khi policy đổi. Ngay cả cách B vẫn cần **authorization trước khi đọc** cache, không tin vào việc key chứa principal.

### Quyền không nên bị quyết định bởi cache cũ

Với lệnh chuyển tiền, hủy đơn, thay giá hoặc truy cập dữ liệu bị revoke ngay, nguồn AuthZ/owner phải quyết định theo freshness contract; cached grants không thể chỉ dựa vào TTL và chờ expire để bảo vệ quyền.

## 8. @Cacheable có thể bỏ qua authorization trong method body

Một lỗi khó nhận thấy:

```java
@Cacheable(
    cacheNames = "orderView",
    key = "#tenantId + ':' + #orderId")
public OrderView readOrder(String tenantId, long orderId) {
    permissions.requireRead(
        SecurityContextHolder.getContext().getAuthentication(),
        tenantId, orderId);
    return repository.load(tenantId, orderId);
}
```

Khi key đã có value, Spring cache advice **có thể trả hit mà không gọi thân method**; `permissions.requireRead` không chạy. **Key đúng tenant chưa đủ bảo vệ** một order trong cùng tenant khỏi user không có quyền.

Cách tổ chức tốt hơn: tách service kiểm quyền khỏi bean dùng cache.

```java
@Service
public class AuthorizedOrderReader {
    private final OrderPermissions permissions;
    private final CachedOrderProjection cached;

    public AuthorizedOrderReader(
            OrderPermissions permissions,
            CachedOrderProjection cached) {
        this.permissions = permissions;
        this.cached = cached;
    }

    public OrderView read(
            Authentication caller, String tenantId, long orderId) {
        permissions.requireCurrentRead(caller, tenantId, orderId);
        return cached.load(tenantId, orderId);
    }
}

@Service
public class CachedOrderProjection {
    private final OrderRepository repository;

    public CachedOrderProjection(OrderRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "orderProjectionV3",
        key = "#tenantId + ':' + #orderId",
        unless = "#result == null")
    public OrderView load(String tenantId, long orderId) {
        return repository.loadProjection(tenantId, orderId);
    }
}
```

Các interface/DTO/imports là ví dụ Java/Spring, không phải ứng dụng build sẵn. Gọi qua **hai Spring beans** giúp invocation đi qua AOP proxy ở cấu hình proxy thông thường. `OrderView` phải là projection **chung cho những người được quyền xem**; nếu field khác theo user thì cache base + mask sau permission, hoặc mở rộng scope và policy.

**Giới hạn:** kiểm quyền tại service có thể có race với revoke sau thời điểm check (*TOCTOU*). Với thao tác cần bảo đảm mạnh, authority/transaction phải quyết định tại ranh giới yêu cầu, không tin một cached permission snapshot.

## 9. Dữ liệu public cũng có thể thiếu locale, currency hoặc region

Lỗi ít nhạy cảm hơn cross-tenant nhưng vẫn ảnh hưởng tài chính, pháp lý hoặc trải nghiệm:

```text
GET /product/42?lang=vi&currency=VND → 2.500.000 ₫
GET /product/42?lang=en&currency=USD → 109 $
Cache key: product:42
```

Nếu caching ở tầng **representation đã format**, key phải phân biệt locale/currency theo định nghĩa:
- `vi-VN` khác `en-US` đối với text.
- `USD` khác `VND` đối với số tiền, rounding, thuế nếu giá tính theo currency.
- `region` ảnh hưởng catalog availability, legal labels, tax policy và shipping eligibility.
- `timezone` có thể đổi ngày/ngày-tháng hiển thị hoặc phạm vi lịch.
- `unitSystem` đổi km/mi, kg/lb nếu value đã format.
- `Accept-Language` và các headers content negotiation ảnh hưởng HTTP representations; phải parse/normalize chúng theo policy thay vì dùng raw header tùy ý.

Nếu chỉ cache **canonical base product** (price amount + currency chuẩn + translation map hoặc title ID) rồi format ở request edge, có thể bớt một số chiều key. Nhưng phép chuyển đổi/translation phải dùng nguồn có version, đúng tỷ giá/chính sách và không lấy cached final price làm quyết định giao dịch trái Pricing authority.

**Hợp đồng quyết định key:** không đưa chiều currency vào một namespace chỉ chứa product dimensions nếu value không bao giờ phụ thuộc currency. Đưa chiều cần thiết vào đúng **layer của projection**.


## 10. Kết quả truy vấn phải bao gồm bộ lọc, thứ tự và phân trang

Với query caching, lỗi kinh điển là chỉ dùng `query text` hoặc `categoryId`:

```text
GET /products?category=desk&sort=price_asc&page=0&size=20
GET /products?category=desk&sort=rating_desc&page=0&size=20

Incorrect key:
  catalog:list:desk
```

Hai lời gọi có thể trả cùng các sản phẩm nhưng **thứ tự khác nhau**, hoặc một số item khác nhau ở trang 0. Kết quả SQL/ORM có thể phụ thuộc:

- Tenant, region và visibility policy.
- Filter: category, brand, price range, stock state, attributes, status.
- Sort field và direction; tie-breaker để pagination ổn định.
- `page`, `size` hoặc cursor/seek token.
- Full-text query, tokenization, language/analyzer version.
- Feature flag, personalization, search ranking model version.
- Projection fields/expand/include và schema.
- Data watermark/index refresh version khi contract yêu cầu.

### Một bộ query key minh họa

```text
prod:catalog:search:v5:
  tenant=t9
  locale=vi-VN
  filter=(category=desk,brands=[a,b],minPrice=100)
  sort=(price:asc,id:asc)
  page=0
  size=20
  visibility=public
  indexGeneration=g18
```

Đây là **biểu diễn dễ đọc**, không phải key Redis có thể copy trực tiếp: trong production cần canonical encode có thể không chứa khoảng trắng, dấu phẩy hoặc raw JSON. Không gộp mỗi key `"desk"` cho mọi query.

### Offset pagination và cursor

Với `OFFSET/LIMIT`, cần phân biệt page/size và một sort order **có tính quyết định**. Cùng filter nhưng `page=1` khác `page=2`.

Với keyset pagination, cursor là một phần của ngữ cảnh result. Tuy nhiên raw cursor có thể chứa identifier nhạy cảm; dùng encoded/opaque token có validation, giới hạn độ dài và không log raw. Quan trọng: cursor dựa trên **snapshot/search generation**; nếu index cập nhật giữa hai lần đọc, một cursor cũ có thể không còn tương đương.

### Đừng quên count/aggregates

`totalCount` có thể được cache riêng với page items, nhưng hai giá trị phải gắn cùng filter/visibility scope và consistency policy. Nếu count được lưu dưới `categoryId` nhưng results dùng full filter, UI có thể hiển thị tổng sai dù danh sách đúng.

## 11. Canonicalization: giống nhau về nghĩa phải tạo cùng key

Một request có thể được biểu diễn theo nhiều cách nhưng mang cùng ý nghĩa:

```text
filters: brand=[A,B] vs brand=[B,A]
sort:   "price_asc" vs "price:asc"
locale: "vi-vn" vs "vi-VN"
page:   omitted vs page=0 (nếu default thực sự là 0)
query:  "desk  lamp" vs "desk lamp" (chỉ khi tokenizer coi giống)
```

Canonicalization phải dựa trên **ngữ nghĩa chính thức của API**:
- Nếu danh sách filter brands là tập, sort và deduplicate các phần tử.
- Nếu thứ tự một array có nghĩa nghiệp vụ (ranking/priority), **không sort tùy tiện**.
- Chuẩn hóa uppercase/lowercase **chỉ** trên trường được xác nhận là case-insensitive.
- Chuẩn hóa Unicode (ví dụ NFC) theo contract, không tự bỏ dấu nếu source search phân biệt.
- Resolve default page/size/sort tại một nơi trước khi tạo key.
- Chuẩn hóa locale theo BCP 47 và currency theo ISO code được ứng dụng chấp nhận; reject giá trị invalid.
- Phân biệt `null`, chuỗi rỗng, absent và wildcard nếu API có nghĩa khác nhau.
- Xác định quan hệ ngữ nghĩa giữa `minPrice` và `maxPrice`, precision và currency/tax scope.
- Không đưa raw JSON map iteration order vào key; sắp xếp field names ổn định.

### Canonical hóa sai cũng có thể làm collision

Nếu một hệ thống coi search `"C#"` và `"c#"` là hai truy vấn khác nhau nhưng key generator mặc định lower-case, hai request sẽ chia sẻ entry trái hợp đồng. Tương tự, loại bỏ whitespace có thể đúng ở full-text search nhưng sai với exact-string search.

**Tính chuẩn hóa là một phần của API contract**, không phải bước “làm đẹp” chuỗi key.

## 12. Feature flag, A/B test và triển khai phiên bản

Một Product Detail endpoint có thể trả hai representation theo rollout:

```text
Control:
  ProductView(id, title, listPrice)

Experiment:
  ProductView(id, title, listPrice, membershipDiscount)

Same key: product:42
```

Nếu cache value bị ghi bởi experiment cohort rồi được đọc bởi control cohort, người dùng có thể thấy sai shape hoặc sai giá.

Các chiều cần xem xét:

| Biến thể | Vấn đề | Quyết định key |
| --- | --- | --- |
| API schema v2/v3 | Serializer và field shape khác | Cache name/namespace version |
| Pricing ruleset v7/v8 | Logic giảm giá khác | Rule version trong projection hoặc guard |
| Experiment A/B | Kết quả của cohort khác | Bucket/model version nếu cache final response |
| Search model revision | Ranking results thay đổi | Index/model generation |
| Rollout theo region | Rule/tính năng khác | Region/scope tương ứng |
| Feature flag không đổi value | Chỉ logging/telemetry | Không cần thêm nếu không đổi output/eligibility |

**Không đưa mọi feature flag trong hệ thống vào key.** Chỉ đưa flags thực sự tác động đến kết quả hoặc phạm vi sử dụng; nếu không, số tổ hợp tăng theo cấp số nhân.

### Cách triển khai ít lỗi

- Đặt `cacheName` hoặc `schema:v3` rõ ràng cho representation không tương thích.
- Khi rollout một thuật toán mới, tách namespace/variant có thời hạn để dễ rollback.
- Giữ cache entry cũ tới TTL/cleanup; không tự deserialize value v2 bằng DTO v3.
- Sự kiện invalidation mang schema/generation đúng và không xóa nhầm namespace cũ cần cho rollback.
- Quan sát hit/miss và value schema errors theo phiên bản, không chỉ global hit rate.

## 13. Ngữ cảnh thời gian: khi nào cần time bucket, khi nào cần expiry

Các dữ liệu dưới đây có thể đổi theo thời điểm mà input request không đổi:

- Giá khuyến mại theo khoảng thời gian.
- Quyền mua vé/ưu đãi trước giờ đóng bán.
- Exchange rate theo timestamp/currency pair.
- Báo cáo theo `asOfDate` hoặc timezone.
- Kết quả `availableNow` phụ thuộc availability window.

Cách sai:

```text
key = "promotion:product42"
value = priceValidUntil10:00

10:05:
  cache key vẫn trúng, trả giá hết hiệu lực.
```

Có ba chiến lược thường phối hợp:

1. **Key theo thời điểm query có nghĩa:** ví dụ `asOfDate` hoặc pricing revision window, sau khi canonicalize timezone.
2. **Envelope có `validFrom`, `validUntil`, `hardExpiresAt`:** check ở **mỗi lần đọc**, không chỉ phụ thuộc TTL vật lý.
3. **Event/sourceVersion:** khi rule được cập nhật trước hạn, invalidate/generation advance theo version.

Không đặt timestamp `Instant.now()` thô vào key mỗi request: tạo key mới liên tục, phá reuse. Nếu dùng time bucket, quy ước bucket boundaries (UTC/day/hour), daylight-saving/timezone và trường hợp rule đổi trong bucket phải được kiểm thử.

### TTL không thay thế context

Ngay cả TTL 5 giây, một key chung giữa tenant A và B vẫn có thể rò rỉ trong 5 giây. Ngược lại, đưa tenant đúng vào key không làm giá vừa bị revoke trở nên hợp lệ trước khi TTL kết thúc. **Key identity và freshness là hai điều kiện độc lập**.

## 14. Collision vì nối chuỗi, không chỉ vì hash

Một kiểu encoder nguy hiểm:

```java
String key = tenantId + ":" + productId + ":" + locale;
```

Nếu các thành phần được phép chứa delimiter hoặc không có parse rule rõ, hai tuple khác nhau có thể cho một chuỗi. Ví dụ:

```text
("a:b", "c")    -> "a:b:c"
("a", "b:c")    -> "a:b:c"
```

Dù Redis dùng chuỗi key hoàn toàn chính xác, đây vẫn là **collision do thiết kế serializer**, không phải hash collision.

Cần:
- Field boundaries được encode một nghĩa.
- Version và type prefix để ngăn cross-domain collision.
- UTF-8/Unicode handling nhất quán.
- Loại bỏ/escape delimiter hoặc length-prefix/base64url từng field.
- Chính sách `null` và empty value rõ.
- Giá trị input được validate và giới hạn kích thước.
- Tái sử dụng **một key builder** trên tất cả services và writers/readers.
- Không xây Redis key bằng phương pháp nối ngẫu nhiên ở từng controller.

### Namespace không giải được thiếu context

`prod:catalog:v3:product:42` có namespace rõ nhưng vẫn sai nếu product 42 có representation theo tenant/locale. Một key rất “đẹp” vẫn có thể không chứa chiều giá trị quyết định.

## 15. Mẫu Java key có cấu trúc và mã hóa nhất quán

Tách phần nhận diện ngữ cảnh có ý nghĩa khỏi logic đọc cache. Ví dụ public Catalog product được localize **theo tenant** và **currency**:

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Base64;
import java.util.Locale;
import java.util.Objects;
import java.util.Currency;

public record ProductCacheKey(
    String tenantId,
    long productId,
    String locale,
    String currency,
    int schemaVersion
) {
    public ProductCacheKey {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(locale);
        Objects.requireNonNull(currency);
        if (tenantId.isBlank() || tenantId.length() > 128
                || productId <= 0 || schemaVersion <= 0) {
            throw new IllegalArgumentException("Invalid key context");
        }
        tenantId = Normalizer.normalize(tenantId, Normalizer.Form.NFC);
        String tag = Locale.forLanguageTag(locale).toLanguageTag();
        if (tag.equals("und")) {
            throw new IllegalArgumentException("Invalid locale");
        }
        locale = tag;
        currency = Currency.getInstance(
            currency.toUpperCase(Locale.ROOT)).getCurrencyCode();
    }

    private static String part(String input) {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(
            input.getBytes(StandardCharsets.UTF_8));
    }

    public String encoded() {
        return "prod:catalog:product:v" + schemaVersion
            + ":tenant:" + part(tenantId)
            + ":id:" + productId
            + ":locale:" + part(locale)
            + ":currency:" + currency;
    }
}
```

Điểm mạnh của ví dụ:
- Có **tenant, productId, locale, currency và schemaVersion**.
- Tenant/locale được **base64url UTF-8** để không tạo collision với dấu `:`.
- `schemaVersion` tách các representation không tương thích.
- `record` có equality và immutability phù hợp nếu dùng như key object trong Caffeine.
- Key stable qua các JVM nếu mọi nơi dùng cùng encoder.

**Những điều vẫn phải hoàn thiện khi triển khai thật:**
- `Locale.forLanguageTag` có thể chấp nhận một số tag chưa đủ ý nghĩa nghiệp vụ; nên dùng allowlist/supported locales và resolve fallback locale **trước** khi keying.
- Normalization tenant ID chỉ là ví dụ; tenant IDs thực tế thường có canonical opaque ID riêng, **không lower-case nếu domain phân biệt chữ hoa/thường**.
- `Currency.getInstance` có thể ném exception cho dữ liệu không hợp lệ; validate tại API boundary và có contract cho unsupported currencies.
- Không suy rằng mọi Product DTO cần currency: chỉ thêm khi value thật sự chịu ảnh hưởng.
- Với tenant/queries rất dài, cần giới hạn key bytes và có thể dùng digest ổn định kèm scope, không tạo key vô hạn.
- Key có scope chính xác **không thay bước kiểm tra quyền**.

### Kiểm thử tính đơn trị của encoder

```java
@Test
void distinctContextsHaveDistinctKeys() {
    ProductCacheKey vi = new ProductCacheKey(
        "t9", 42, "vi-VN", "VND", 3);
    ProductCacheKey en = new ProductCacheKey(
        "t9", 42, "en-US", "VND", 3);
    ProductCacheKey tenant = new ProductCacheKey(
        "t10", 42, "vi-VN", "VND", 3);
    ProductCacheKey usd = new ProductCacheKey(
        "t9", 42, "vi-VN", "USD", 3);

    assertNotEquals(vi.encoded(), en.encoded());
    assertNotEquals(vi.encoded(), tenant.encoded());
    assertNotEquals(vi.encoded(), usd.encoded());
}
```

Nên có thêm test cùng context với locale canonical `"vi-vn"` và `"vi-VN"` tạo **cùng key**, nếu domain đã xác nhận tương đương.

## 16. Dùng Spring @Cacheable với key context rõ ràng

Lỗi phổ biến là service lấy ngữ cảnh từ `SecurityContextHolder` hoặc một request-scoped bean nhưng cache advice chỉ nhìn method arguments. Giải pháp tốt: **chuẩn hóa ngữ cảnh trước khi đi vào cached method**.

```java
@Service
public class AuthorizedProductService {
    private final TenantAccessPolicy tenantPolicy;
    private final CachedProductProjection cached;

    public AuthorizedProductService(
            TenantAccessPolicy tenantPolicy,
            CachedProductProjection cached) {
        this.tenantPolicy = tenantPolicy;
        this.cached = cached;
    }

    public ProductView getProduct(
            Authentication caller, String requestedTenant,
            long productId, String locale, String currency) {
        String authorizedTenant =
            tenantPolicy.requireTenantAccess(caller, requestedTenant);
        ProductCacheKey key = new ProductCacheKey(
            authorizedTenant, productId, locale, currency, 3);
        return cached.load(key);
    }
}

@Service
public class CachedProductProjection {
    private final ProductProjectionRepository repository;

    public CachedProductProjection(ProductProjectionRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogProductV3",
        key = "#p0.encoded()",
        unless = "#result == null")
    public ProductView load(ProductCacheKey key) {
        return repository.fetch(
            key.tenantId(),
            key.productId(),
            key.locale(),
            key.currency());
    }
}
```

Đây là mẫu kiến trúc, các interface/imports/beans cần định nghĩa theo dự án; dùng Spring Cache proxy mode thông thường. `#p0` trỏ tới tham số đầu tiên, tránh phụ thuộc Java parameter names khi biên dịch không giữ `-parameters`.

**Quan trọng:**
- `tenantPolicy.requireTenantAccess` phải chạy **mỗi request**, bên ngoài `@Cacheable`.
- `ProductView` ở ví dụ được phép dùng chung cho những callers đã authorize cùng tenant + các variants. Nếu value phụ thuộc user role/field masking, cần xử lý như mục 7.
- ProductCacheKey là canonical input; không lấy tenant từ raw request rồi đưa thẳng Redis trước khi authorization.
- Nếu repo đọc từ region-specific source, region/source owner cũng phải là chiều khóa hoặc được cố định bởi namespace theo deployment.
- `@Cacheable` có thể bị bỏ qua trong self-invocation; tách hai beans giúp gọi qua Spring proxy.
- CacheManager/serializer thực tế phải phù hợp với `String` key expression và value schema.

## 17. Không nên tự động cache response cuối cùng theo user

Với cá nhân hóa mạnh, số biến thể có thể rất lớn:

```text
100.000 users
× 3 locale
× 2 currencies
× 4 feature buckets
= 2.400.000 possible variants cho một resource!
```

Nếu mỗi variant 10 KiB, riêng một resource có thể cần khoảng **22,9 GiB** raw payload trong trường hợp tất cả variants được cache (2.400.000 × 10 KiB / 1.048.576 KiB/GiB), chưa tính key bytes, object/allocator overhead, replication, fragmentation và TTL churn.

### Chia projection để giảm key cardinality

```mermaid
flowchart LR
    R[Authorized request] --> B[Read base tenant/product projection]
    B --> C[Apply locale translation]
    C --> D[Apply current field-visibility policy]
    D --> E[Build per-request response]
```

Chỉ cache **những phần đủ ổn định và có chung quyền sử dụng**. Có thể cache translation map/price hint theo locale/currency ở cấp riêng khi cần; không bắt một DTO hợp nhất mang toàn bộ các chiều nếu có cách decomposing hợp đồng rõ ràng.

Quyết định này cần so cost:
- Một lookup lớn với key nhiều dimensions vs vài lookup/projection nhỏ.
- Hit ratio và DB QPS thực tế.
- Phân bố kích thước, Redis RAM/egress, Caffeine heap/GC.
- Sự phức tạp invalidation giữa các projection.
- Rủi ro lộ dữ liệu do thiếu bước post-cache authorization.

## 18. Hash query, key size và tính riêng tư

Một filter search nhiều chiều có thể dài hàng kilobytes. Để giới hạn độ dài, có thể tạo:

```text
canonicalQueryBytes = UTF8(canonicalSerialize(
  tenant, filters, sort, page, size, locale, schemaVersion
))
digest = SHA-256(canonicalQueryBytes)
key = "prod:catalog:search:v5:t:" + encodedTenant
    + ":q:" + hex(digest)
```

**Nguyên tắc:**
- Hash **toàn bộ context cần thiết**, không chỉ raw search string; tenant và schema nên vẫn được ràng buộc rõ.
- Canonical serialize phải có thứ tự field cố định và cấu trúc không mơ hồ.
- Không hash request ngẫu nhiên trước khi loại headers/query fields vô nghĩa; điều đó tạo over-keying.
- SHA-256 collision thực tế rất khó xảy ra nhưng **không phải bằng chứng toán học tuyệt đối**; với workload cực nhạy cảm có thể lưu/kiểm fingerprint/projection metadata.
- SHA-256 **không bảo mật nội dung có entropy thấp**: email/phone/ID/search terms có thể bị đoán offline từ digest. Cần bảo vệ key visibility và cân nhắc keyed HMAC nếu threat model yêu cầu chống dictionary guessing.
- HMAC không tự là authorization: không biến digest “khó đoán” thành token được quyền đọc.
- Đặt max length/filter count và rate limit để chống key explosion/DoS.
- Định nghĩa digest encoding, version và hash algorithm rõ ràng, không dùng `Object.hashCode()` hoặc Java default `toString()` cho khóa phân tán.

Hash hữu ích để kiểm soát độ dài, nhưng không tự bảo đảm key đầy đủ ngữ cảnh: **quên tenant trước khi hash vẫn là quên tenant sau khi hash**.


## 19. Caffeine L1 và Redis L2 có thể cùng sai nếu dùng key khác hợp đồng

Một thiết kế nhiều tầng:

```mermaid
flowchart LR
    A[HTTP caller] --> B[Authorized context builder]
    B --> C[Caffeine L1]
    C -->|MISS| D[Redis L2]
    D -->|MISS| E[Authoritative owner]
    E --> D
    D --> C
```

Giả sử Spring service xây L1 key bằng `tenantId+productId+locale` nhưng khi gọi Redis L2 lại dùng chỉ `productId`:

```text
Caffeine L1:
  t9:42:vi  → MISS

Redis L2:
  product:42 → HIT với value của t10:42:en
```

Dù L1 có đầy đủ ngữ cảnh, **L2 miss path đã lấy value sai** rồi có thể ghi ngược vào L1 key đúng t9, khiến dữ liệu sai tồn tại lâu hơn.

### Quy tắc cho hệ nhiều tầng

- Sử dụng **một kiểu context/key canonical** làm đầu vào cho tất cả tầng.
- Nếu L1 và L2 có encoding khác nhau, chúng phải biểu thị **cùng một equivalence relation** và version scope.
- Validate metadata `tenant/locale/schema/sourceVersion` **khi lấy value từ L2** trước khi đưa vào L1, không chỉ tin key.
- L1 TTL không được gia hạn business `validUntil` khi copy snapshot cũ từ L2.
- Redis serializer có thể có prefix/cacheName khác Caffeine key; review namespace collision giữa services.
- Đừng dùng `toString()` của object ở tầng này và custom hash ở tầng kia mà không có contract ổn định.
- Source owner/permission hiện hành vẫn kiểm ở read boundary; cache layering không làm mất ràng buộc quyền.

### Bọc value bằng scope metadata

```java
public record CachedEnvelope<T>(
    String tenantId,
    String locale,
    String currency,
    int schemaVersion,
    long sourceVersion,
    Instant hardExpiresAt,
    T value
) {
    public boolean matches(ProductCacheKey key, Clock clock) {
        return tenantId.equals(key.tenantId())
            && locale.equals(key.locale())
            && currency.equals(key.currency())
            && schemaVersion == key.schemaVersion()
            && clock.instant().isBefore(hardExpiresAt);
    }
}
```

Đây chỉ là **guard bổ sung**; nếu value còn phụ thuộc region/visibility/feature bucket, envelope cũng phải mô tả và kiểm tra những chiều đó. Ví dụ đã đối chiếu tenant, locale, currency và schema nhưng chưa đại diện mọi projection. Guard có thể từ chối dữ liệu sai và đo metric thay vì tự coi một Redis HIT là hợp lệ.

## 20. HTTP cache và Vary: cùng vấn đề ở một tầng khác

Nếu API trả những representation khác nhau theo `Accept-Language`, `Accept-Encoding`, `Authorization` hoặc cookie, browser/CDN/proxy cũng cần **cache key và HTTP response policy** phù hợp. Không chỉ Redis/Spring mới mắc lỗi under-keying.

Ví dụ:

```http
GET /catalog/42 HTTP/1.1
Accept-Language: vi-VN
```

Nếu response được public HTTP cache lưu chỉ theo URL nhưng không phân biệt ngôn ngữ, request `en-US` có thể nhận JSON tiếng Việt.

Một response public đã được phép dùng chung có thể có:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding
Content-Type: application/json
```

Tuy nhiên:
- `Vary` ảnh hưởng cách HTTP caches phân biệt representation theo request header; **không** tự sửa một Spring/Redis key bị thiếu locale.
- Không đưa `Authorization` hoặc `Cookie` nhạy cảm vào cache key public và hy vọng là đủ bảo vệ: với private personalized data thường dùng `Cache-Control: private` hoặc `no-store` theo contract.
- CDN có thể chuẩn hóa/loại bỏ headers hoặc dùng custom cache-key rules khác; phải verify provider config và cache behavior thực.
- Nếu tenant nằm trong URL/hostname/header, origin và CDN phải thống nhất cách xác minh/routing; **không tin tenant header giả mạo**.
- `Vary: *` có semantics riêng, không là giải pháp tiện lợi cho việc cá nhân hóa vô hạn.
- Những thông tin không nên cache ở shared HTTP cache như token/session/private order cần response policy thích hợp và test qua edge.

### Ví dụ phản hồi nhạy cảm

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
```

Đối với data nội bộ cần lưu cache trên app layer, HTTP `no-store` không đồng nghĩa Spring không được cache một **base projection được bảo vệ**; mỗi tầng có policy và ranh giới riêng. Nhưng cũng không có nghĩa endpoint private có thể vô ý `public, max-age=3600`.

## 21. Key đầy đủ thì invalidation cũng phải đủ ngữ cảnh

Giả sử sau khi sửa key:

```text
catalog:product:v3:t9:42:vi:VND
catalog:product:v3:t9:42:en:USD
catalog:product:v3:t10:42:vi:VND
```

Writer sửa product 42 của tenant t9, nhưng invalidation cũ chỉ xóa `product:42`. Không key mới nào bị xóa. Trong trường hợp ngược, operator xóa wildcard `*:42:*` có thể xóa cả tenant t10.

**Key builder và invalidation planner phải dùng cùng model ngữ cảnh/ownership.**

Những cách phù hợp:
- **Exact variants:** enumerate các locales/currencies thực sự có cache theo owner policy.
- **Reverse dependency index:** mapping `product42@t9 → affected cache keys`, cần giải quyết membership missing/stale.
- **Namespace generation:** đổi generation chỉ cho Catalog tenant/group liên quan, reader sử dụng generation mới.
- **Bounded SCAN+UNLINK:** dùng cho cleanup với prefix đã duyệt; không phải consistency protocol nguyên tử.
- **TTL:** giới hạn retention của versions cũ, không thay revoke cần hiệu lực ngay.

### Sự kiện invalidation phải có scope

```json
{
  "eventType": "ProductChanged",
  "tenantId": "t9",
  "productId": 42,
  "sourceVersion": 118,
  "affectedProjections": ["public-detail", "category-list"],
  "occurredAfterCommit": true
}
```

Đây là **payload minh họa**, không hàm ý client tự gửi giá trị `occurredAfterCommit` để được tin. Event nên do owner phát sau commit hoặc qua outbox bền, nhận diện event/schema, idempotency và authorization rõ.

Cần kiểm tra invalidation **không xóa tenant khác**, kể cả khi có chung product ID.

## 22. Namespace version và generation: tránh key cũ bị tái sử dụng

Khi đổi hình dạng cache value hoặc quy tắc key:

```text
Old: catalog:product:v2:tenant:t9:id:42
New: catalog:product:v3:tenant:t9:id:42:locale:vi-VN
```

Nếu triển khai blue/green và cả hai version dùng chung `catalog:product` với serializer khác, key collision sẽ gây lỗi dữ liệu hoặc deserialization. Một namespace version tránh nhầm v2/v3 và giúp cutover có điều kiện.

Với query cache lớn:

```text
catalog:list:tenant:t9:g17:filterHash:abc
catalog:list:tenant:t9:g18:filterHash:abc
```

Generation `g18` có thể được chọn sau khi source commit v118 ảnh hưởng các danh sách.

**Điều kiện correctness:**
- `generation` đến từ nguồn/metadata có ordering tin cậy; không tự lấy số event arrival làm version.
- Mọi writer/reader L1/L2 phải dùng version hiện hành hoặc reject version cũ khi contract yêu cầu.
- Khi Redis failover, marker generation/version floor có thể lùi nếu replication chưa bền; phải reconciliation hoặc fail closed với strict reads.
- Old keys phải có TTL/cleanup và capacity headroom; generation không tự xóa bytes.
- Dùng `minimumSourceVersion` trong envelope/request khi cần read-your-writes; cache key riêng theo version không bảo đảm authority còn đúng.
- Không bump cả tenant nếu thay đổi nhỏ có thể được xóa theo resource chính xác, gây cold-cache surge không cần thiết.

**Đổi key scheme** thường an toàn hơn việc xóa toàn Redis để giải quyết collision; triển khai/giữ TTL của phiên bản cũ theo kế hoạch và phân tích backward compatibility.

## 23. Xóa đúng key vẫn có thể gặp stale refill

Xét hai request dùng đúng key t9:42:vi:

```mermaid
sequenceDiagram
    participant R as Reader
    participant DB as Source
    participant W as Writer
    participant C as Cache
    R->>C: GET scoped key → MISS
    R->>DB: Load v117
    DB-->>R: v117
    Note over R: Loader bị chậm trước PUT
    W->>DB: COMMIT v118
    W->>C: DEL scoped key
    R->>C: PUT scoped key v117
    Note over C: Version cũ tái xuất hiện
```

Key đúng ngữ cảnh là **điều kiện cần**, nhưng không đủ chống race. Một thiết kế cache-aside có thể bổ sung:

- Cache envelope chứa `sourceVersion`.
- Version floor/tombstone hoặc generation được nâng **sau commit** và không bị hạ bởi event trễ/lặp.
- Atomic compare-and-put tại Redis sink; nếu dùng Lua và nhiều keys thì phải tuân thủ hash-slot của Redis Cluster.
- Caffeine L1 rejection/reconciliation khi version cũ tới.
- Source retry/load coalescing để giảm stampede, không dùng lock TTL làm bảo đảm chống stale write.
- Với strict read, xác minh snapshot đáp ứng `minimumVersion` ngay trước khi phục vụ.

**TTL ngắn không chữa under-keying hoặc stale refill:** hai lỗi có thể xảy ra ngay lập tức và gây leak trước khi TTL hết.

## 24. Dữ liệu tại nguồn có đúng scope chưa?

Nếu cache key đầy đủ nhưng repository query sai, ta vẫn trả nhầm dữ liệu:

```java
// BAD: database lookup ignores tenant.
OrderEntity order = repository.findById(orderId).orElseThrow();
```

Đúng thiết kế phải có source query kết hợp scope:

```java
OrderEntity order = repository
    .findByTenantIdAndOrderId(authorizedTenantId, orderId)
    .orElseThrow();
```

Giả sử database có composite key, ORM và custom query vẫn phải kiểm tra tenant row-level isolation. Không dựa vào cache key để sửa một SQL query thiếu tenant filter.

### Tầng ứng dụng cần có hai loại guard

1. **Source guard:** query đi đúng owner, đúng tenant/scope, nguồn authority và version hợp lệ.
2. **Cache-hit guard:** value đã được cache vẫn đúng tenant/schema/version/validUntil và user có quyền hiện hành.

Cache có thể bị điền sai qua bug phiên bản cũ, import/job hoặc Redis admin; **read guard không được mặc nhiên tin rằng dữ liệu trong key là đúng**.

Đối với multi-source projection (Catalog + Pricing + Inventory), phải xác định field owner và độ mới riêng; một key chứa tenant/locale/currency chưa đủ đảm bảo quote pricing và stock hint có thể dùng làm quyết định giao dịch.

## 25. Token, PII và dữ liệu nhạy cảm không nên nằm trong key

Key names thường xuất hiện trong:
- Redis `SCAN`, metrics, monitoring, debug/maintenance commands.
- Stack traces, cache eviction logs, request tracing.
- Snapshot/backup hoặc incident output.
- Network traffic khi không mã hóa.
- Log của CDN/proxy hoặc query strings nếu mapping tương tự.

Không đặt raw:
- Access token, refresh token, API key, session cookie.
- Email, số điện thoại, địa chỉ, mã định danh nhạy cảm.
- Full search query riêng tư nếu không cần.
- Customer financial identifiers hoặc policy secrets.

Giải pháp:
- Canonical internal ID không tiết lộ dữ liệu cá nhân, ở scope được phép.
- Hash/HMAC có domain separation khi cần ẩn giá trị đầu vào; bảo vệ HMAC key, có rotation/version policy.
- Giới hạn thời gian giữ key và khả năng truy cập logs/metrics.
- Redis TLS, ACL theo namespace, network segmentation, backup policy theo data classification.
- Dùng HTTP `no-store` cho response không nên lưu ở intermediary.

**Mã hóa key hoặc hash key không thay authorization**. Nếu attacker có quyền GET trong Redis namespace rộng, hash key không phải một control đủ mạnh ngăn lộ cached values. Tốt nhất là giảm dữ liệu nhạy cảm trong cache và giới hạn quyền truy cập.

## 26. Chẩn đoán under-keying bằng chứng cứ, không chỉ bằng hit rate

Dấu hiệu đáng nghi:

| Quan sát | Giả thuyết cần kiểm tra |
| --- | --- |
| User đổi locale nhưng response vẫn ngôn ngữ cũ | Key bỏ locale, HTTP Vary chưa đúng |
| Tenant t10 thấy giá của t9 | Key/query thiếu trusted tenant hoặc authz bị bypass |
| Page 2 hiển thị items của page 1 | Key bỏ page/cursor |
| Sort theo giá nhưng trả ranking cũ | Key bỏ sort/model version |
| Role bị thu hồi nhưng response vẫn có field nhạy cảm | Cached personalized projection và authz-after-hit |
| Redis L2 trả variant không tương đương L1 | Key codec hoặc scope khác giữa tiers |
| Cache hit tăng sau deploy, khiếu nại dữ liệu sai tăng | Under-keying mới khiến nhiều context collide |
| Invalidations báo thành công nhưng value không đổi | Event scope/key scheme không còn khớp |
| Model/experiment cohort trộn dữ liệu | Key bỏ model/bucket |
| Rất nhiều cache keys không bao giờ hit | Over-keying hoặc key không canonical |

### Điều tra một lỗi được báo

1. Xác định request context **sau xác thực**, không chỉ raw headers.
2. Ghi lại namespace, code version, key-fingerprint/normalized dimensions **đã redact**.
3. Kiểm tra cache layer phục vụ request: browser/CDN/Caffeine/Redis.
4. Kiểm tra value envelope/tenant/sourceVersion/schema, không dump raw PII vào logs.
5. So với source owner qua đường read không dùng cache đang kiểm; tránh nhầm read replica lag.
6. Tái tạo hai context khác nhau nhưng same key trong test có isolation.
7. Xác định thời điểm key được put và invalidation/permission revoke.
8. Đánh giá phạm vi ảnh hưởng, thời gian entry tồn tại và tenant/users bị rủi ro.
9. Khi đã có bằng chứng, triển khai fix key/authz và chuyển namespace; không chỉ flush.

Đối với sự cố nghi lộ dữ liệu, tuân theo quy trình incident response/security của tổ chức, bảo toàn chứng cứ và hạn chế chia sẻ details nhạy cảm.

## 27. Các metric nên có để nhận ra lỗi khóa

| Metric | Ý nghĩa |
| --- | --- |
| `cache_valid_hit_total{namespace,tier}` | Hit đã qua scope/version/freshness |
| `cache_physical_hit_total{tier}` | Key tồn tại tại tầng vật lý, chưa xét eligibility |
| `cache_context_mismatch_rejected_total{reason}` | Envelope không khớp tenant/locale/schema |
| `cache_authorization_denied_total{namespace}` | Caller không đủ quyền; không được bypass bởi hit |
| `cache_key_schema_version_distribution` | Phân bố requests theo key schema |
| `cache_miss_total{reason}` | Miss vì absent, TTL, invalidation, scope reject |
| `cache_value_schema_decode_error_total` | Serializer không tương thích |
| `cache_stale_version_rejected_total` | Cache sourceVersion dưới minimumVersion |
| `cache_key_cardinality_estimate` | Key explosion/over-keying và size footprint |
| `cache_eviction_total{cause}` | Capacity, expiry, explicit |
| `cache_l1_l2_context_mismatch_total` | L1/L2 scope inconsistency |
| `cache_source_recheck_mismatch_total` | Sampled cache/source mismatch có bằng chứng |
| `api_p95_p99_latency` và `db_queries_total` | Hiệu quả sau khi thêm đúng chiều khóa |

Đây là **tên đề xuất**, không mặc định Micrometer/Redis/Caffeine export sẵn. Redis `keyspace_hits` tăng không chứng minh tenant/locale đúng; Caffeine `CacheStats.hitRate()` cũng không đo authorization correctness.

**Tránh cardinality leak**: labels nên dùng namespace/tier/reason/schemaVersion/endpointClass có giới hạn, không dùng raw tenantId, userId, query text, cache key hoặc mỗi productId làm label.

### Đặt guard ở read path để biến sai thành miss an toàn

Khi phát hiện envelope sai context, không phục vụ value; ghi metric `context_mismatch_rejected` và cân nhắc invalidate **key chính xác** với sourceVersion/generation guard. Nhưng **không tự động đọc/ghi lại từ nguồn không có budget** nếu hàng triệu mismatches xuất hiện cùng lúc; cần bulkhead, single-flight và incident stop condition.


## 28. Ma trận kiểm thử để phát hiện thiếu ngữ cảnh

| Trường hợp | Hai yêu cầu | Kết quả cần chứng minh |
| --- | --- | --- |
| Tenant collision | `(t9,id42)` và `(t10,id42)` | Không chia sẻ tenant-specific value |
| Principal khác quyền | Finance và Sales cùng product | Không thấy field ngoài quyền; authorization chạy cả khi hit |
| Role revoked | User được quyền trước rồi bị revoke | Hit không bỏ qua kiểm tra current permission |
| Locale variant | `vi-VN` và `en-US` | Khác key hoặc format sau cache chung đúng policy |
| Locale canonical | `vi-vn` và `vi-VN` | Cùng key nếu canonical locale đúng contract |
| Currency variant | `VND` và `USD` | Không dùng chung final-price projection |
| Region/tax policy | `VN` và `US` | Không trả sai thuế/availability |
| Unit variant | `metric` và `imperial` | Không dùng chung response đã format |
| Timezone | `Asia/Ho_Chi_Minh` và `UTC` | Date-boundary đúng theo hợp đồng |
| Feature cohort | Control và Experiment | Không trả shape/ranking/price của cohort khác |
| API schema | v2 và v3 | Không deserialize/chia sẻ value trái schema |
| Search filter | Có/không `brand=A` | Không chung query result key |
| Sort | price asc và rating desc | Không trả danh sách sai thứ tự |
| Pagination | page 0 và page 1 | Không nhận cùng page results |
| Page size | size 20 và 100 | Không dùng chung page value |
| Cursor | Two different cursors | Không trả sai page/seek window |
| Filter order | Brands `[A,B]` vs `[B,A]` | Cùng key nếu set không có thứ tự |
| Query semantics | Case-sensitive vs lowercased | Không chuẩn hóa làm mất phân biệt |
| Encoding delimiter | `("a:b","c")` vs `("a","b:c")` | Encoder không collision |
| Unicode | NFC vs NFD equivalent | Cùng key nếu domain coi tương đương |
| Null/empty | Missing filter vs empty string | Chỉ gộp khi API semantics giống |
| Principal forging | Raw `X-Tenant-ID: t10` | Bị từ chối trước lookup nếu caller không có quyền |
| L1/L2 codec | L1 full key, L2 partial key | Không nạp sai variant từ Redis vào L1 |
| Scope envelope | Cached value t10 trong key t9 | Reject physical hit; không serve |
| Read replica lag | Redis v118, source replica v117 | Không tự ghi lùi v117 |
| Invalidation | Product t9 thay đổi | Xóa đúng t9 variants, không xóa t10 |
| Stale refill | Reader v117 put sau commit v118 | Version floor/generation reject |
| Authorization in body | Method `@Cacheable` hit | Kiểm tra quyền vẫn được chạy ở wrapper |
| HTTP Vary | `vi`/`en` dùng cùng URL | CDN/browser không trả nhầm language |
| Private HTTP | Order response có token/cookie | Không bị lưu trong shared public cache |
| Over-keying | 100 request khác trace ID cùng data | Không tạo 100 keys vô ích |
| Key size | Search filter 100 kB | Reject/normalize/digest có giới hạn |
| Hit ratio | Physical hit nhưng sai tenant | Không tính valid hit |

**Không chỉ test “hai keys khác nhau”**: phải gọi đường đọc thật, dùng source mock/fixture phân biệt rõ value và assert **response user không nhận data của context khác**. Cần test cả hai thứ tự warm-up (t9 trước t10 và t10 trước t9) để tránh test vô tình pass do cache cold.

## 29. Test ở cả encoder, Spring proxy và Redis thực

Ba lớp kiểm thử bổ sung lẫn nhau:

**Lớp A — Unit test key generator**

```java
@Test
void sameMeaningHasSameKeyAndDifferentScopeHasDifferentKey() {
    ProductCacheKey first = new ProductCacheKey(
        "t9", 42L, "vi-VN", "VND", 3);
    ProductCacheKey normalized = new ProductCacheKey(
        "t9", 42L, "vi-vn", "vnd", 3);
    ProductCacheKey otherTenant = new ProductCacheKey(
        "t10", 42L, "vi-VN", "VND", 3);

    assertEquals(first.encoded(), normalized.encoded());
    assertNotEquals(first.encoded(), otherTenant.encoded());
}
```

**Lớp B — Component test với cache thực và fake loader**

```java
@Test
void twoTenantsCannotExchangeCachedProjection() {
    Cache<String, String> cache =
        Caffeine.newBuilder().maximumSize(100).build();

    ProductCacheKey t9 = new ProductCacheKey(
        "t9", 42L, "vi-VN", "VND", 3);
    ProductCacheKey t10 = new ProductCacheKey(
        "t10", 42L, "vi-VN", "VND", 3);

    String fromT9 = cache.get(t9.encoded(), k -> "private-for-t9");
    String fromT10 = cache.get(t10.encoded(), k -> "private-for-t10");

    assertEquals("private-for-t9", fromT9);
    assertEquals("private-for-t10", fromT10);
    assertEquals(2, cache.estimatedSize());

    // Đọc lại để xác minh đã thực sự hit đúng các entry.
    assertEquals("private-for-t9",
        cache.getIfPresent(t9.encoded()));
    assertEquals("private-for-t10",
        cache.getIfPresent(t10.encoded()));
}
```

Đây là test **Caffeine key isolation**, chưa kiểm tra tenant authorization của Spring API hoặc Redis serializer. Dùng fixtures giả, không đưa PII thật vào test logs.

**Lớp C — Spring + Redis integration theo môi trường thực**

1. Khởi động Spring context thật với `@EnableCaching` và đúng `CacheManager`/serializer.
2. Dùng fake/authenticated principals t9 và t10; cùng product ID ở source nhưng projections khác.
3. Gọi **AuthorizedProductService** qua Spring bean, không bypass proxy.
4. Assert t9 response có `tenant=t9`, t10 response có `tenant=t10`, không gộp source loads.
5. Gọi lại để xác nhận cache hit; vẫn verify tenant authorization được thực thi.
6. Đổi role hoặc revoke tenant access rồi hit lại; expect deny, không trả cached value.
7. Với Redis L2, xác minh keys có prefix/codec đúng và không bị trùng sang namespace khác.
8. Dùng Redis test server/container cô lập, có TTL/schema/ACL phù hợp; **không** dùng Redis production.
9. Re-run dưới thứ tự gọi đảo ngược, nhiều Spring instances và theo các variants.
10. Tạo event invalidation cho t9; assert t9 variant thay đổi, t10 không bị xóa nhầm.

### Metamorphic/property-based testing

Để tăng độ bao phủ, xây generator các context hợp lệ:

- **Đổi một chiều ảnh hưởng kết quả** ⇒ key hoặc projection phải phân biệt, hoặc kết quả được transform sau shared base cache.
- **Thay đổi biểu diễn tương đương** ⇒ canonical key giống nhau (nếu contract quy định).
- **Thay đổi traceId/requestId** ⇒ key không đổi.
- **Thêm dấu delimiter hoặc Unicode tổ hợp** ⇒ encoding không collision cho tuples khác nhau.
- **Thêm quyền/revoke** ⇒ endpoint authorization quyết định lại, kể cả khi cached projection tồn tại.
- **Bump schema/generation** ⇒ không đọc entry cũ trong phạm vi incompatible.

Không test một cách máy móc rằng **mọi** thay đổi field phải tạo key khác; nhiều field chỉ dùng logging hoặc được format sau cache. Kiểm tra thuộc tính **cùng key ⇒ cùng quyền sử dụng và kết quả**, chứ không đếm chiều.

## 30. Bài tập thực hành: hai tenant, một product ID và ba tầng cache

Một nền tảng B2B dùng Spring Boot với 6 JVM (Caffeine L1), Redis L2 chung và CDN cho public catalog. Người dùng thuộc các tenants t9 và t10 có thể cùng dùng `productId=42`. Giá cuối cùng thuộc Pricing owner, Catalog chỉ cung cấp mô tả và giá tham khảo. Một endpoint trả:

```text
GET /api/products/42?lang=vi-VN&currency=VND

Context:
  trustedTenant, principalPermissions,
  productId, locale, currency, region,
  featureBucket, apiSchemaVersion
```

Ban đầu coder dùng:

```java
@Cacheable(cacheNames = "productDetail", key = "#productId")
public ProductView view(long productId) { ... }
```

Sau deploy, dashboard hit ratio tăng từ 75% lên 98%, nhưng người dùng t10 nhìn thấy mô tả và giá của t9. Một số request en-US trả tiếng Việt; người không có quyền xem margin thấy field margin từ cache. Operator đề nghị giảm TTL xuống 5 giây và chạy `FLUSHALL`, trong khi Redis còn chứa Order Projection và metadata idempotency.

**Yêu cầu:**

1. Chỉ ra ba lỗi độc lập: thiếu tenant, thiếu locale/currency và authorization có thể bị hit bỏ qua.
2. Viết tập input/ngữ cảnh đầy đủ để tạo đúng `ProductCacheKey`.
3. Giải thích vì sao không được tin raw tenant header và nên resolve tenant từ principal.
4. Phân biệt giá tham khảo từ cache và final price do Pricing authority quyết định.
5. Thiết kế API wrapper authorize trước khi gọi bean `@Cacheable`.
6. Nếu margin field phụ thuộc permission hiện hành, chọn base projection + field mask hay cache cá nhân hóa? Nêu lý do.
7. Với category listing, thêm filter, sort, page, size, locale và model version vào query key thế nào?
8. `brand=[a,b]` và `brand=[b,a]` khi nào tạo cùng key?
9. Trình bày trường hợp `("a:b","c")` và `("a","b:c")` collision nếu nối bằng dấu `:`.
10. Sửa key scheme có namespace `v3`, ghi rõ các nguồn hình thành value.
11. Giải thích vì sao chỉ giảm TTL từ 10 phút xuống 5 giây **không** loại bỏ rủi ro rò rỉ tenant.
12. Vì sao không dùng `FLUSHALL` nếu Redis shared với Order/idempotency?
13. Khi t9 product42 đổi từ v117 sang v118, liệt kê detail/list/search keys và tầng HTTP bị ảnh hưởng.
14. Trình bày cách invalidation đúng tenant mà không xóa t10.
15. Tạo race reader nạp v117 trước commit rồi put sau invalidate; đề xuất version floor/generation.
16. Nếu L1 key đúng nhưng Redis L2 thiếu tenant, hệ thống có thể trả gì?
17. Với `Accept-Language`, dùng `Vary`/CDN policy thế nào để không lẫn representation?
18. Thiết kế test đảo thứ tự gọi t9→t10 và t10→t9 cho cùng ID.
19. Thiết kế test role bị revoke giữa hai lần request vẫn bị từ chối khi entry đã tồn tại.
20. Đưa ra dashboard theo dõi `context_mismatch_rejected`, `valid_hit`, `schema_decode_errors`, DB QPS và p99.
21. Ước tính mức RAM/over-keying khi thêm userId vào key của một public projection vốn invariant.
22. Trình bày runbook khi nghi cross-tenant leak đã xảy ra; cân nhắc bảo toàn chứng cứ, bảo vệ đường đọc, remap key namespace và thông báo đội security.

### Gợi ý đối chiếu

- Lỗi gốc là **cùng key được dùng cho nhiều context có giá trị/quyền khác nhau**. Một tỷ lệ hit cao hơn không chứng minh cache tốt hơn.
- Hướng sửa cần cả **trusted context → canonical key** và **authorization outside cached method**.
- Khóa cho một shared Catalog projection có thể chứa tenant/productId/locale/currency/schema/region nếu tất cả ảnh hưởng value; không đưa mỗi userId/traceId nếu không cần.
- Query caching phải phân biệt filter, sort, page/cursor, feature model và visibility scope.
- Đổi schema key có version và invalidation đúng nhóm; không flush shared Redis theo thói quen.
- TTL chỉ kiểm soát thời gian tồn tại; under-keying có thể leak ngay trong giây đầu.
- Dữ liệu có quyền bị thu hồi phải được authoritative policy chặn; không chỉ trông đợi key expire.
- Cần test **response đúng theo request đã authorize** ở cả L1, L2, HTTP/CDN, không chỉ test string key khác nhau.

## 31. Checklist thiết kế và review cache key

- [ ] Đã viết rõ cache namespace và source owner, không chia sẻ key giữa domain không cùng contract.
- [ ] Đã xác định value là public, tenant-specific hay principal-specific.
- [ ] Tất cả chiều làm khác value/eligibility được liệt kê ở context ledger.
- [ ] Tenant đến từ danh tính đã xác minh, không phải raw untrusted header.
- [ ] Query nguồn lọc tenant/resource đúng; cache key không thay source authorization.
- [ ] Authorization hiện hành chạy ở boundary trước lookup/hit, không chỉ trong thân `@Cacheable`.
- [ ] Role/permission revocation được xử lý theo freshness contract, không tin stale grant.
- [ ] Data theo locale, currency, region, timezone, đơn vị có variant key/projection phù hợp.
- [ ] Filter, sort, page/size/cursor, visibility scope có trong query cache key khi ảnh hưởng kết quả.
- [ ] Feature bucket, ruleset/model/schema version được xem xét nếu chúng đổi representation.
- [ ] Default values, Unicode, locale tags, currency code được canonicalize theo API contract.
- [ ] `null`, empty, absent, wildcard và delimiter encoding có quy tắc rõ.
- [ ] Không dùng raw map `toString()` hoặc `Object.hashCode()` làm key Redis cross-JVM.
- [ ] Key builder có encoding duy nhất, versioned, có giới hạn độ dài.
- [ ] Không đưa raw password/token/PII/traceId vào key.
- [ ] Không over-key theo session/request ID khi value không đổi.
- [ ] L1 Caffeine và L2 Redis dùng cùng ngữ nghĩa key, không lược bớt chiều ở L2.
- [ ] Value envelope có tenant/schema/version/expiry guard phù hợp với context.
- [ ] Business hard deadline và minimumSourceVersion được kiểm tra ở read path.
- [ ] Có chính sách TTL, admission, eviction và capacity cho số biến thể tăng lên.
- [ ] Invalidation planner hiểu cùng key scheme/tenant/variants với read/write path.
- [ ] Có phiên bản namespace/generation khi rollout schema/key incompatible.
- [ ] Có version floor/tombstone/CAS chống stale refill và event đảo thứ tự.
- [ ] Redis failover/replica lag không làm lùi sourceVersion cần thiết cho strict read.
- [ ] HTTP `Cache-Control`/`Vary` và CDN key policy không phá representation isolation.
- [ ] Private response không bị public/shared caching trái chính sách.
- [ ] Có test cùng product/order ID ở hai tenant với dữ liệu khác nhau.
- [ ] Có test cùng tenant khác quyền/role, và kiểm tra revoke khi value đã cache.
- [ ] Có test locale/currency/filter/sort/page/feature schema và các alias canonical.
- [ ] Có test delimiter collision, null/empty, Unicode và key length limits.
- [ ] Có test qua Spring proxy, Caffeine L1, Redis L2 và HTTP/CDN nếu sử dụng.
- [ ] Có metric context rejection, valid hits, key cardinality, value schema errors và source QPS.
- [ ] Metric labels/logs không rò raw key/PII hoặc tạo high cardinality.
- [ ] Khi nghi cross-tenant leak có runbook khoanh vùng, bảo vệ request path và security escalation.

## Kết luận

**Thiếu ngữ cảnh trong cache key có thể biến một cache hit nhanh thành kết quả sai, sai giá hoặc rò rỉ dữ liệu giữa tenant và người dùng.** Trong DATA_CACHING, đừng bắt đầu từ một chuỗi key ngắn cho tiện; hãy xác định kết quả có thể dùng chung trong những ngữ cảnh nào, xây key theo **trusted tenant, resource, representation, filter, phiên bản và phạm vi hiệu lực** cần thiết, rồi canonicalize có cấu trúc. Spring `@Cacheable` có thể bỏ qua thân method trên cache hit, vì vậy **authorization phải nằm trước cache lookup**, không phụ thuộc vào việc key chứa principal. Caffeine L1, Redis L2 và HTTP/CDN cần thống nhất ranh giới dữ liệu; TTL, invalidation, sourceVersion/generation và chống stale refill bảo vệ vòng đời nhưng **không sửa được một key thiếu ngữ cảnh**. Tiêu chí thành công không phải hit ratio cao nhất mà là **mọi giá trị được cache phục vụ đều đúng theo ngữ cảnh đã được phép và có chi phí vận hành hợp lý**.




