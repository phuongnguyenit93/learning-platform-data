# Thiết kế khóa bằng `key`, SpEL và `KeyGenerator`

## 1. Vì sao thiết kế cache key quyết định tính đúng đắn?

Trong ứng dụng Java sử dụng **Spring Cache**, một phương thức có thể được đánh dấu bằng `@Cacheable` để những lời gọi sau không phải truy vấn database hoặc gọi API đắt tiền nữa. Cơ chế này chỉ hoạt động đúng nếu **hai lần gọi có thể dùng chung kết quả thật sự được ánh xạ về cùng một khóa**, còn hai lần gọi cần kết quả khác nhau phải có **khóa khác nhau**.

Ví dụ:

```java
@Cacheable(cacheNames = "products")
public ProductView getProduct(String sku) {
    return repository.findView(sku);
}
```

Với phương thức trên, Spring tạo key mặc định từ tham số `sku`. Điều đó có thể đủ nếu dữ liệu sản phẩm thực sự chỉ phụ thuộc SKU. Nhưng trong hệ thống nhiều tenant, giá trị trả về có thể còn phụ thuộc:

- Tenant hoặc tổ chức sở hữu dữ liệu;
- Ngôn ngữ và vùng miền;
- Đơn vị tiền tệ hoặc bảng giá;
- Quyền/nhóm người dùng nếu response chứa thông tin bị giới hạn;
- Phiên bản schema hoặc chính sách định giá đang được áp dụng.

Nếu khóa bỏ sót một chiều dữ liệu, cache có thể trả **kết quả của ngữ cảnh A cho ngữ cảnh B**. Đây không chỉ là lỗi hiệu năng, mà còn có thể làm sai giá, hiển thị nhầm bản dịch hoặc rò rỉ dữ liệu giữa các tenant.

Ngược lại, nếu khóa chứa những giá trị **không làm thay đổi kết quả** như request ID hay timestamp hiện tại, mỗi request sẽ trở thành khóa mới, làm tỷ lệ hit giảm và tăng tải database.

Bài này thuộc chương **Spring Cache** của module **DATA_CACHING**: học thiết kế cache để giảm độ trễ và tải nguồn dữ liệu, đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, tránh stampede, cache phân tán và áp dụng Caffeine, Redis, Spring Cache. Trọng tâm ở đây là **quy tắc ánh xạ lời gọi phương thức thành key**, không phải cách tăng RAM cache.

Sau bài học, bạn sẽ:

1. Hiểu `SimpleKeyGenerator` mặc định tạo key như thế nào.
2. Viết `@Cacheable(key = "...")` bằng **Spring Expression Language (SpEL)** và biết các biến có sẵn.
3. Phân biệt `key`, `keyGenerator`, `condition` và `unless`.
4. Thiết kế khóa **đủ chiều dữ liệu, chuẩn hóa, không đụng nhau và không chứa thông tin nhạy cảm không cần thiết**.
5. Tạo `KeyGenerator` riêng cho nhiều phương thức, phù hợp cả Caffeine L1 và Redis L2.
6. Đảm bảo `@Cacheable`, `@CachePut` và `@CacheEvict` dùng cùng hợp đồng key.
7. Kiểm thử collision, tenant isolation, deploy đổi version và quan sát hit/miss theo vùng cache.

## 2. Spring Cache lưu cái gì theo key?

Spring Cache là **abstraction**, không phải một cơ sở dữ liệu cache riêng. Nó chuyển lời gọi phương thức thành các thao tác với `CacheManager`/`Cache` do provider cung cấp:

```mermaid
flowchart TD
    A["Caller gọi ProductService.getView(...)"] --> B["Spring Cache interceptor"]
    B --> C["Tạo key từ tham số + key/KeyGenerator"]
    C --> D["Tìm key trong Cache 'productView'"]
    D -->|HIT| E["Trả giá trị đã cache"]
    D -->|MISS| F["Gọi phương thức thật"]
    F --> G["Đưa kết quả vào cache nếu hợp lệ"]
    G --> H["Trả kết quả"]
```

Với `@Cacheable` thông thường:

- **Trước lời gọi phương thức:** chọn cache, đánh giá điều kiện áp dụng và sinh key cho lookup.
- **Nếu hit:** có thể không thực thi body của phương thức.
- **Nếu miss:** thực thi body, sau đó quyết định có cache kết quả theo chính sách, ví dụ `unless`.

Provider có thể là **Caffeine trong JVM**, **Redis dùng chung** hoặc một cache khác. Key được Spring chọn ở lớp ứng dụng; provider quyết định cách so sánh, serialize, tiền tố vùng và expiration.

### 2.1. Hai phần của định danh: cache name và cache key

Một định danh logic thường có dạng:

```text
Cache region: productView
Key:          tenant-A | SKU-42 | vi-VN | VND
```

Vùng `productView` và khóa bên trong vùng cùng tham gia việc phân biệt dữ liệu. Hai phương thức dùng hai `cacheNames` khác nhau có thể dùng cùng key mà không xung đột **trong hợp đồng vùng cache tương ứng**. Hai phương thức dùng **cùng một vùng** lại phải bảo đảm không tạo cùng key cho hai nội dung khác nhau.

Với RedisCache của Spring Data Redis, một cấu hình thường dùng **tiền tố từ tên cache** để phân vùng key vật lý. Không nên dựa vào việc mọi Redis serializer/configuration đều tạo cùng định dạng byte; phải kiểm tra cấu hình thật, đặc biệt khi ghép nhiều phiên bản ứng dụng.

## 3. `SimpleKeyGenerator` mặc định hoạt động như thế nào?

Nếu không chỉ định `key` hoặc `keyGenerator`, Spring Cache thường dùng `SimpleKeyGenerator` mặc định.

Quy tắc khái quát:

| Tham số phương thức | Khóa mặc định |
| --- | --- |
| Không có tham số | `SimpleKey.EMPTY` |
| Một tham số đơn lẻ thông thường | Chính object tham số đó |
| Nhiều tham số | `SimpleKey` chứa các tham số theo thứ tự |
| Array hoặc các loại tham số đặc biệt | Phải xem ngữ nghĩa so sánh/bao gói của phiên bản Spring và kiểu thực tế |

Ví dụ:

```java
@Cacheable("staticCatalog")
public CatalogSummary staticCatalog() { ... }
// Không có tham số: mọi lời gọi cùng vùng đều chia sẻ một key mặc định.

@Cacheable("products")
public ProductView bySku(String sku) { ... }
// Một String: giá trị sku thường chính là key.

@Cacheable("productByLocale")
public ProductView bySkuAndLocale(String sku, String locale) { ... }
// Hai tham số: key tổng hợp theo thứ tự sku, locale.
```

### 3.1. Key mặc định không tự chứa tên phương thức

Giả sử:

```java
@Cacheable("sharedProducts")
public ProductView findBySku(String value) { ... }

@Cacheable("sharedProducts")
public ProductView findByBarcode(String value) { ... }
```

Hai phương thức dùng **cùng cache name** và cùng một `String` làm tham số có thể sinh **cùng key**, dù `"123"` mang hai ý nghĩa khác nhau. Nếu trả về nội dung khác, đó là một collision về thiết kế.

Có ba cách sửa chính:

1. **Tách cache region:** `productBySku` và `productByBarcode`.
2. **Đưa namespace nghiệp vụ vào key:** `"sku:" + value` và `"barcode:" + value`.
3. **Dùng KeyGenerator chung có quy tắc phân biệt phương thức**, nếu nhiều phương thức thực sự chia sẻ một region theo chủ đích.

Không phải lúc nào thêm `#root.methodName` cũng tốt: tên method đổi khi refactor sẽ tạo namespace mới. Hãy xem định danh business và kế hoạch migration trước.

### 3.2. Không nên truyền object mutable tùy ý làm key

Một tham số DTO có `equals/hashCode` phụ thuộc field sửa được có thể tạo key không ổn định trong Caffeine. Một DTO không có value equality đáng tin lại có thể làm mỗi request trở thành key khác, gây miss liên tục.

Ví dụ nguy hiểm:

```java
class SearchFilter {
    String category;
    java.util.List<String> tags; // caller còn có thể sửa
}

@Cacheable("search")
public SearchResult search(SearchFilter filter) { ... }
```

Nếu dùng object làm key, phải hiểu `equals/hashCode`, ownership và khả năng serialize. Với bộ lọc nhiều thuộc tính, thường nên **chuẩn hóa rồi tạo immutable key** hoặc `KeyGenerator` xác định rõ những field nào ảnh hưởng kết quả.

## 4. `@Cacheable(key = "...")`: chỉ định key bằng SpEL

Thuộc tính `key` của các annotation Spring Cache nhận một **biểu thức SpEL**, không phải luôn là một string literal thông thường.

```java
@Cacheable(cacheNames = "products", key = "#sku")
public ProductView getBySku(String sku) { ... }
```

`#sku` tham chiếu tham số có tên `sku` khi metadata tên tham số được Spring phát hiện. Nếu tên tham số không có trong bytecode/runtime phù hợp, có thể dùng dạng chỉ số:

```java
@Cacheable(cacheNames = "products", key = "#p0")
public ProductView getBySku(String sku) { ... }
```

`#p0` và `#a0` cùng tham chiếu tham số vị trí đầu tiên. Biến bắt đầu từ **0**, không phải 1.

### 4.1. Chuỗi cố định và biến

```java
// Dùng biểu thức nối chuỗi với một literal có dấu nháy đơn bên trong SpEL.
@Cacheable(cacheNames = "products", key = "'sku:' + #p0")
public ProductView getBySku(String sku) { ... }
```

So sánh:

```text
key = "#p0"          → giá trị tham số đầu tiên
key = "'sku:' + #p0" → chuỗi có tiền tố "sku:"
key = "'sku:'"        → MỌI lời gọi dùng key cố định "sku:" (dễ gây lỗi!)
```

Đừng hiểu nhầm `key = "sku"` là “lấy biến sku”; biểu thức không có `#` và không đặt string literal đúng cú pháp có thể không đánh giá như mong muốn. Viết rõ biểu thức, test key trả về và dùng dạng `#p0` khi nghi ngờ khả năng phát hiện tên tham số.

## 5. Các biến SpEL quan trọng trong Spring Cache

Trong ngữ cảnh annotation cache, Spring cung cấp root object và các tham số phương thức.

| Biểu thức | Ý nghĩa |
| --- | --- |
| `#p0`, `#a0` | Tham số đầu tiên |
| `#p1`, `#a1` | Tham số thứ hai |
| `#sku` | Tham số theo tên, khi tên có sẵn cho Spring |
| `#root.args[0]` | Tham số đầu tiên qua root argument array |
| `#root.methodName` | Tên method đang được cache intercept |
| `#root.method` | Metadata `Method` |
| `#root.target` | Object đích |
| `#root.targetClass` | Class của object đích |
| `#root.caches[0].name` | Tên cache đầu tiên trong các cache đang được sử dụng |
| `#result` | Chỉ có ở một số ngữ cảnh **sau lời gọi**; không dùng làm key lookup `@Cacheable` |

Ví dụ dùng method name khi cố ý chia sẻ một region:

```java
@Cacheable(
    cacheNames = "sharedCatalog",
    key = "#root.methodName + ':' + #p0"
)
public ProductView findBySku(String sku) { ... }
```

Nhược điểm: refactor tên method khiến key thay đổi. Đối với key được lưu ở Redis và chia sẻ qua nhiều version khi rolling deploy, một **namespace schema ổn định** thường đáng tin hơn tên Java method.

### 5.1. Tên tham số và compiler flag

Muốn dùng `#tenantId`, `#sku` hoặc `#locale`, cần bảo đảm môi trường build/bytecode cho phép Spring tìm thấy tên tham số, thường qua tùy chọn Java compiler `-parameters` và cơ chế Spring tương ứng với phiên bản đang chạy.

Nếu môi trường không đáp ứng, SpEL có thể không tìm được tên như bạn nghĩ. `#p0`, `#p1` hoặc `#root.args[n]` giảm phụ thuộc vào tên, nhưng lại dễ sai khi đổi **thứ tự** tham số.

**Quy tắc:** sau mọi refactor chữ ký method, test rằng **key được tạo không thay đổi ngoài chủ đích** và các lời gọi tương đương vẫn hit cùng một entry.

### 5.2. Tránh dùng `#result` làm `@Cacheable(key=...)`

`@Cacheable` cần biết key **trước khi quyết định có gọi phương thức hay không**. Vì thế, không thể dựa vào giá trị **chỉ được tính sau khi chạy method** để xác định key lookup ban đầu.

Ngược lại, `unless` của `@Cacheable` được xét **sau khi phương thức đã thực thi**, nên có thể tham chiếu kết quả trong những trường hợp Spring hỗ trợ:

```java
@Cacheable(
    cacheNames = "products",
    key = "#p0",
    unless = "#result == null"
)
public ProductView getBySku(String sku) { ... }
```

Không giả định cách Spring biểu diễn `#result` hoàn toàn giống nhau với mọi wrapper, `Optional` và phiên bản; khi dùng `Optional`, cần kiểm tra hợp đồng unwrap của abstraction và viết integration test với cache manager thực.

## 6. Chọn đủ chiều dữ liệu: tenant, ngôn ngữ, tiền tệ, quyền

Giả sử API trả một product view:

```java
public ProductView getView(
    String tenantId,
    String sku,
    java.util.Locale locale,
    String currency
) { ... }
```

Nếu kết quả phụ thuộc cả bốn trường, key chỉ là `sku` là thiếu thông tin.

```mermaid
flowchart TD
    A["getView(tenant-A, SKU-42, vi-VN, VND)"] --> K["key = SKU-42"]
    B["getView(tenant-B, SKU-42, en-US, USD)"] --> K
    K --> C["Một entry có thể trả cho hai context khác nhau"]
```

Thay vào đó, đưa các chiều dữ liệu thật sự làm thay đổi kết quả vào key:

```java
@Cacheable(
    cacheNames = "productViewsV3",
    key = "#p0 + ':' + #p1 + ':' + #p2.toLanguageTag() + ':' + #p3"
)
public ProductView getView(
    String tenantId, String sku, java.util.Locale locale, String currency) {
    return repository.loadView(tenantId, sku, locale, currency);
}
```

Ví dụ này **chủ ý đơn giản để nhìn ra các thành phần**. Nếu input có thể chứa dấu `:` hoặc dữ liệu tùy ý, nối chuỗi thô có thể tạo collision. Trong production, nên dùng encoding không mơ hồ, kiểm tra input và có quy tắc chuẩn hóa rõ, như ở phần sau.

### 6.1. Đừng thêm bừa mọi header vào key

Nếu kết quả không phụ thuộc `User-Agent`, request ID hay token truy vết, đưa chúng vào key sẽ phá khả năng tái sử dụng:

```text
key = tenant + sku + locale + requestId

Request A: requestId=abc -> entry 1
Request B: requestId=xyz -> entry 2
Mặc dù ProductView giống hệt.
```

Một trường phải vào key khi nó **thực sự làm thay đổi giá trị/hiệu lực cache**. Ngược lại, những input ảnh hưởng kết quả mà bị bỏ sót có thể tạo lỗi dữ liệu hoặc rò quyền truy cập.

### 6.2. Scope bảo mật không thể suy ra chỉ từ key

Việc thêm `tenantId` vào cache key **không thay thế kiểm tra phân quyền**. Ứng dụng vẫn phải xác minh caller được phép đọc tenant đó, không cho client chỉ sửa chuỗi tenant trong URL rồi nhận dữ liệu của người khác.

Với dữ liệu **phân theo quyền cá nhân**, có thể cần tách cache vùng công khai khỏi response cá nhân, gắn version của entitlement/policy hoặc không cache một phần nhạy cảm. Không lưu access token hay mật khẩu trực tiếp vào key, nhất là với Redis nơi key có thể xuất hiện trong quan sát/vận hành.

## 7. Chuẩn hóa key trước khi chọn SpEL hay KeyGenerator

Hai input mang cùng ý nghĩa nghiệp vụ có thể được biểu diễn khác nhau:

```text
locale "vi-vn", "vi-VN"           → có thể cùng một locale
currency "vnd", "VND"            → cùng mã tiền tệ nếu hợp đồng không phân biệt hoa
sku "sku-42", "SKU-42"            → chỉ tương đương nếu domain xác nhận
tags ["red", "new"], ["new","red"] → tương đương nếu filter là tập hợp
```

**Chuẩn hóa** nhằm tạo cùng key cho các input tương đương, nhưng **không được làm mất phân biệt nghiệp vụ**.

| Thành phần | Quy tắc tham khảo | Nguy cơ khi chuẩn hóa sai |
| --- | --- | --- |
| Tenant ID | ID chuẩn do hệ thống xác thực cấp | Gộp nhầm tenant nếu tự cắt/xóa ký tự |
| SKU | Theo quy tắc case-sensitive/case-insensitive thực của domain | Gộp hai SKU khác nhau |
| Locale | `Locale.toLanguageTag()` từ `Locale` hợp lệ | Bỏ vùng miền, trả sai bản dịch |
| Currency | Uppercase với `Locale.ROOT` khi domain dùng ISO code | Trộn giá theo tiền tệ |
| Filter tags | Sort/deduplicate **nếu order không có ý nghĩa** | Gộp truy vấn có thứ tự quan trọng |
| Page/sort | Giữ đủ page, size, field và direction | Trả nhầm trang/kết quả |
| Time window | Chuẩn hóa UTC và độ phân giải hợp đồng | Trả dữ liệu khác khoảng thời gian |
| Feature/price revision | Gắn thế hệ khi thay đổi ý nghĩa dữ liệu | Entry cũ còn dùng sau deploy |

Tốt nhất, chuẩn hóa ở **biên domain/service** và xây key từ các value đã được xác thực. Nếu chỉ chuẩn hóa trong SpEL, body method có thể vẫn nhận input thô và trả một giá trị khác giả định của key.

## 8. Tránh collision do ghép chuỗi mơ hồ

Ví dụ:

```text
Key = tenant + ":" + sku

tenant = "a:b", sku = "c" → "a:b:c"
tenant = "a",   sku = "b:c" → "a:b:c"
```

Hai cặp tham số khác nhau tạo cùng key. Có thể chọn:

1. **Ràng buộc tập ký tự** cho từng thành phần với validation thật sự.
2. **Encode** các thành phần rồi dùng delimiter được kiểm soát.
3. **Length-prefix**: ghi số ký tự/byte trước mỗi thành phần để tách không mơ hồ.
4. **Immutable composite key** với value equality khi dùng Caffeine, và serializer xác định rõ khi dùng Redis.

Ví dụ ý tưởng length-prefix:

```text
encode("a:b") = "3:a:b"
encode("c")   = "1:c"
→ "3:a:b1:c"

encode("a")   = "1:a"
encode("b:c") = "3:b:c"
→ "1:a3:b:c"
```

Không chỉ phân biệt bằng cách `hashCode()` của chuỗi để rút ngắn key: hash 32-bit có collision. Nếu cần hash vì độ dài/bảo mật, dùng thuật toán đủ mạnh theo threat model, kèm prefix/version và quy tắc canonical hóa; key hash vẫn phải được kiểm thử và có phạm vi tenant đúng.

### 8.1. Vì sao không nên dùng `toString()` tùy ý?

Một DTO có `toString()` sinh từ các field mutable, mặc định chứa class name hoặc format thay đổi theo version có thể tạo key:

- Không ổn định giữa deploy;
- Khác nhau giữa Caffeine object equality và Redis string conversion;
- Vô tình chứa email/token/thông tin cá nhân;
- Dài và tạo cardinality lớn;
- Không thể invalidate lại đúng khi format đổi.

**Key là một hợp đồng dữ liệu**, cần được thiết kế và version giống một giao diện ổn định, không phải sản phẩm phụ của logging/debug.

## 9. `key`, `keyGenerator`, `condition` và `unless` không giống nhau

| Annotation attribute | Thời điểm/ý nghĩa | Mẫu |
| --- | --- | --- |
| `key` | Biểu thức SpEL xác định key theo lời gọi | `key = "#p0"` |
| `keyGenerator` | Tên bean triển khai `KeyGenerator` tạo key bằng Java | `keyGenerator = "productKeyGenerator"` |
| `condition` | Điều kiện **trước lời gọi** có dùng cache cho invocation này hay không | `condition = "#p1 != null"` |
| `unless` | Điều kiện **sau khi có kết quả** để không lưu vào cache | `unless = "#result == null"` |

**Không đặt đồng thời `key` và `keyGenerator` trong cùng một cache operation**: chúng là hai cách thay thế nhau để sinh khóa và Spring thường coi cấu hình cả hai là không hợp lệ.

Ví dụ:

```java
@Cacheable(
    cacheNames = "catalogSearch",
    key = "#p0",
    condition = "#p1 <= 100",
    unless = "#result == null"
)
public SearchResult search(SearchQuery query, int limit) {
    return source.search(query, limit);
}
```

**Ví dụ này chỉ an toàn về key nếu `limit` không làm thay đổi nội dung `SearchResult`**. Nếu limit làm thay đổi số item, key chỉ là `query` là **sai**, dù `condition` giới hạn cache cho `limit <= 100`. Cách sửa là đưa limit vào key, hoặc chuẩn hóa các request thành cùng một kết quả từ trước.

`condition` **không bổ sung tham số vào key**, còn `unless` **không thể sửa một key thiếu chiều dữ liệu** sau khi kết quả đã được tính.

### 9.1. Một phiên bản đúng hơn với limit

```java
@Cacheable(
    cacheNames = "catalogSearchV2",
    key = "#p0 + ':limit:' + #p1",
    condition = "#p1 > 0 && #p1 <= 100",
    unless = "#result == null"
)
public SearchResult search(String normalizedQuery, int limit) {
    return source.search(normalizedQuery, limit);
}
```

Nếu query có dấu `:` hoặc cần kết hợp thêm filter, encoding cần được cải thiện. Ở đây, các phần tử key chỉ nhằm minh họa **vai trò của condition khác với vai trò key**.

## 10. Chọn vùng cache và tiền tố phiên bản có chủ đích

Một cách giảm collision là **chọn vùng cache hẹp**:

```text
productBySkuV3
productByBarcodeV3
productPriceV4
categoryNavigationV2
```

Trong mỗi vùng, key có thể đơn giản hơn. Đổi schema hoặc ý nghĩa của dữ liệu nên cân nhắc:

- **Namespace/cache name version:** `productPriceV4` không đọc nhầm bản V3.
- **Data revision:** theo dõi version record để chặn nạp cũ.
- **TTL và eviction:** quyết định thời gian dữ liệu được giữ.
- **Invalidation sau commit:** phản ánh thay đổi nguồn.

Đây là **bốn vấn đề riêng**. Tăng số version trong cache name không làm dữ liệu trong V4 tự mới hơn; ngược lại, một revision mới của record không bảo đảm ứng dụng hiểu đúng schema mới nếu serializer đã thay.

### 10.1. Rolling deploy nhiều phiên bản

```text
App version A: productViewV2
App version B: productViewV3

Hai phiên bản có thể cùng chạy trong một đợt deploy,
nhưng không giải mã nhầm payload của nhau nếu namespace tách.
```

Với Redis, key cũ có thể tiếp tục chiếm RAM đến khi TTL/eviction/cleanup. Cần tính dung lượng và kế hoạch dọn vùng cũ; tránh `FLUSHALL` trên Redis dùng chung chỉ để xóa một namespace.

## 11. Khi nào `key` với SpEL là đủ, khi nào cần `KeyGenerator`?

SpEL rất thuận tiện khi khóa chỉ có một đến vài trường:

```java
@Cacheable(cacheNames = "productsV3", key = "#p0")
public ProductView getProduct(String sku) { ... }
```

Nhưng khi một mô hình có nhiều method cùng cần **cùng một thuật toán key**, việc lặp lại biểu thức SpEL có thể gây sai lệch. Ví dụ, `@Cacheable` dùng `locale.toLanguageTag()`, còn `@CacheEvict` quên chuẩn hóa locale, khiến việc invalidate không xóa được entry đang được đọc.

| Tiêu chí | `key` bằng SpEL | `KeyGenerator` Java |
| --- | --- | --- |
| Một hoặc hai tham số đơn giản | Rõ, ít code | Có thể không cần thiết |
| Logic encode nhiều thành phần | Biểu thức dài, khó đọc | Tách thành code dễ unit test |
| Dùng chung giữa read/write/evict | Dễ lặp logic khác nhau | Một nơi định nghĩa contract |
| Chuẩn hóa danh sách/filter phức tạp | Biểu thức dễ trở nên khó bảo trì | Dễ kiểm soát null, sort, types |
| Phát hiện sai schema/phạm vi key | Dễ bị ẩn trong chuỗi | Có thể validate và fail fast |
| Debug đúng key | Cần test expression context | Gọi trực tiếp `generate(...)` trong unit test |
| Khả năng tái sử dụng | Theo từng annotation | Bean dùng chung trong cùng ApplicationContext |

**Nguyên tắc:** dùng cách đơn giản nhất nhưng đủ bảo vệ invariant. Không viết `KeyGenerator` tùy biến chỉ để thực hiện `return params[0]` nếu `key = "#p0"` đã rõ và ổn định.

## 12. Triển khai `KeyGenerator` tùy biến có thể kiểm thử

Spring cung cấp interface `org.springframework.cache.interceptor.KeyGenerator` với phương thức:

```java
Object generate(Object target, java.lang.reflect.Method method, Object... params);
```

`target` và `method` cho biết điểm gọi, `params` là tham số thực. Giá trị trả về là **key** được Spring Cache sử dụng. Một generator cho cache phân tán nên tạo giá trị **ổn định, immutable và tương thích serializer**, tránh key null hoặc phụ thuộc identity của object.

Ví dụ cho cache `productViewV3` với bốn tham số đầu tiên lần lượt là tenant, SKU, locale và currency:

```java
import java.lang.reflect.Method;
import java.util.Locale;
import java.util.Objects;
import org.springframework.cache.interceptor.KeyGenerator;
import org.springframework.stereotype.Component;

@Component("productViewKeyGenerator")
public final class ProductViewKeyGenerator implements KeyGenerator {
    @Override
    public Object generate(Object target, Method method, Object... params) {
        if (params.length < 4) {
            throw new IllegalArgumentException(
                "productView key needs tenant, sku, locale, currency");
        }

        String tenantId = requireNonBlank((String) params[0], "tenantId");
        String sku = requireNonBlank((String) params[1], "sku");
        Locale locale = Objects.requireNonNull(
            (Locale) params[2], "locale");
        String currency = requireNonBlank(
            (String) params[3], "currency")
            .toUpperCase(Locale.ROOT);

        // Mỗi thành phần được length-prefix để không đụng nhau
        // dù tenant/SKU có chứa dấu ':' hoặc '|'.
        return "product-view:v3|"
            + part(tenantId)
            + part(sku)
            + part(locale.toLanguageTag())
            + part(currency);
    }

    private static String part(String value) {
        return value.length() + ":" + value;
    }

    private static String requireNonBlank(String value, String name) {
        Objects.requireNonNull(value, name);
        if (value.isBlank()) {
            throw new IllegalArgumentException(name + " must not be blank");
        }
        return value;
    }
}
```

Code dùng Java hỗ trợ `String.isBlank()`. Mỗi phần tử có length-prefix theo **số đơn vị UTF-16 của Java String**; trong cùng hệ Java với một quy tắc canonical hóa, nó giúp tách khóa không mơ hồ. Nếu phải tương tác với service viết bằng ngôn ngữ khác, cần **đặc tả thống nhất về encoding bytes, normalization và length** thay vì tự coi `String.length()` tương đương số byte UTF-8.

### 12.1. Vì sao `KeyGenerator` bỏ qua `target` và `method`?

Trong ví dụ, generator dành riêng cho **một logical cache region** và một contract tham số chung. Định danh nghiệp vụ đã chứa trong tiền tố `product-view:v3`, nên không phụ thuộc tên class/method Java, giúp refactor dễ hơn.

Nếu muốn dùng một generator chung cho **nhiều ý nghĩa dữ liệu khác nhau**, phải phân biệt bằng region/prefix hoặc dùng metadata method theo một quy tắc đã định. Không để `findByBarcode` và `findBySku` tạo cùng key chỉ vì đều nhận một `String`.

### 12.2. Vì sao chấp nhận `params.length >= 4`?

Một method ghi có thể có tham số thứ năm là `UpdateCommand`, nhưng giá trị cache vẫn được định danh bởi bốn trường đầu. Cho phép các method `read`, `update`, `evict` dùng chung generator sẽ hữu ích **nếu và chỉ nếu** bốn tham số ấy có thứ tự và ý nghĩa thống nhất.

Nếu một tham số mới làm thay đổi nội dung cache, nó phải được đưa vào key. Không được “bỏ qua mọi tham số sau vị trí thứ tư” như một thói quen. Khi chỉnh chữ ký method, unit test phải kiểm tra lại hợp đồng.

### 12.3. Canonicalization là hợp đồng nghiệp vụ

Ví dụ chỉ uppercase currency vì giả định mã tiền tệ không phân biệt hoa. Generator **không tự uppercase SKU**: nếu SKU `a` và `A` là hai mã khác nhau, chuyển cả hai thành `A` sẽ tạo collision.

Locale được biểu diễn qua `Locale.toLanguageTag()`, nhưng API đầu vào vẫn cần validate ngôn ngữ/vùng được hỗ trợ. Không dùng `Locale.getDefault()` bên trong generator: locale mặc định thay đổi theo máy chạy hoặc cấu hình process sẽ khiến cùng request tạo key khác nhau.

## 13. Dùng generator trong `@Cacheable`, `@CachePut` và `@CacheEvict`

Sau khi đăng ký bean `productViewKeyGenerator`, mỗi annotation có thể trỏ tới cùng tên bean.

### 13.1. Đọc cache

```java
import java.util.Locale;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductViewReader {
    private final ProductRepository repository;

    public ProductViewReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productViewV3",
        keyGenerator = "productViewKeyGenerator",
        unless = "#result == null"
    )
    public ProductView getView(
            String tenantId, String sku, Locale locale, String currency) {
        return repository.findView(tenantId, sku, locale, currency);
    }
}
```

`ProductView` và `ProductRepository` là kiểu do ứng dụng định nghĩa. Generator có thể dùng được vì thứ tự bốn tham số khớp contract. `ProductView` nên là **immutable snapshot** hoặc có defensive-copy rõ nếu backend cache là Caffeine, vì Spring Cache không tự clone object sau hit.

### 13.2. Ghi giá trị đã cập nhật

```java
@CachePut(
    cacheNames = "productViewV3",
    keyGenerator = "productViewKeyGenerator"
)
public ProductView updateView(
        String tenantId, String sku, Locale locale, String currency,
        ProductUpdateCommand command) {
    return productWriter.updateAndReturnView(
        tenantId, sku, locale, currency, command);
}
```

Ở đây, `@CachePut` luôn gọi body method và đưa giá trị trả về vào cache theo key. Generator lấy bốn tham số đầu, **không lấy `command`** vì giả định command thay đổi dữ liệu nguồn của cùng một view, không tạo một vùng phân biệt.

**Cảnh báo transaction:** không suy rằng `@CachePut` tự đồng bộ nguyên tử với database. Nếu transaction DB rollback sau khi cache đã cập nhật, hoặc DB commit nhưng cache update lỗi, hai nơi có thể lệch. Với nhiều ứng dụng, **invalidate sau commit** và nạp lại có version an toàn hơn cập nhật cache trực tiếp; lựa chọn phụ thuộc hợp đồng.

### 13.3. Xóa đúng entry

```java
@CacheEvict(
    cacheNames = "productViewV3",
    keyGenerator = "productViewKeyGenerator"
)
public void evictView(
        String tenantId, String sku, Locale locale, String currency) {
    // Có thể để trống nếu đây là service chuyên invalidation.
}
```

Khi gọi qua Spring cache proxy, entry tương ứng cùng bốn tham số sẽ bị xóa theo `@CacheEvict`. Nhưng:

- `@CacheEvict` không tự invalidate mọi biến thể locale/currency của cùng sản phẩm.
- Nếu truyền `"vnd"` khi đọc dùng `"VND"`, generator đã chuẩn hóa nên cùng key.
- Nếu thứ tự tham số ở method evict khác method read, generator sẽ sinh key sai hoặc lỗi kiểu.
- Trong mô hình Spring AOP proxy thông thường, gọi trực tiếp `this.evictView(...)` trong cùng bean có thể **bỏ qua interceptor**.

Nên có **integration test** gọi qua bean Spring thật, xác minh một lần `@CacheEvict` khiến lần đọc tiếp theo thực sự nạp lại nguồn.

## 14. Không cache nhầm bản theo ngữ cảnh security

Một anti-pattern phổ biến:

```java
@Cacheable(cacheNames = "profile", key = "#p0")
public ProfileView profile(String userId) {
    return profileService.loadForCurrentPrincipal(userId);
}
```

Phương thức này có thể trả những field khác nhau tùy **principal hiện tại**, nhưng key chỉ có `userId`. Nếu admin đọc trước, sau đó user thường đọc cùng ID, cache có thể trả lại view của admin.

### 14.1. Các cách thiết kế an toàn hơn

1. **Tách dữ liệu cơ bản không nhạy** có thể chia sẻ khỏi phần cần authorize/personalize trên mỗi request.
2. Nếu cache view phụ thuộc quyền, key phải chứa một **scope/entitlement version đã được xác minh**, hoặc cache theo principal phù hợp, có TTL/invalidation cho thay đổi quyền.
3. Không cache kết quả authorization có tính tức thời/thu hồi quyền mà không có hợp đồng độ mới và cách invalidate tin cậy.
4. Đừng đọc thẳng `SecurityContextHolder` từ SpEL như một lối tắt mặc định mà không xem xét async execution, service calls, background jobs và sự ổn định của key. Truyền context đã xác thực vào domain API thường dễ test và audit hơn.
5. Không bao giờ dùng key như **cơ chế kiểm tra quyền**: cache hit vẫn phải đi sau kiểm soát access ở lớp thích hợp.

### 14.2. Nguy cơ cache poisoning

Nếu caller có thể điều khiển đầy đủ key mà không kiểm tra tenant, locale, resource ID hoặc schema, họ có thể khiến ứng dụng lưu một response dưới key được người khác sử dụng sau đó. Đây là một dạng **cache poisoning do phân vùng key sai**.

Biện pháp:

- Xác thực và canonicalize input trước lớp cache.
- Không đưa response tùy biến theo caller vào region dùng chung.
- Tách namespace tenant/permission và kiểm soát key format.
- Kiểm thử hai principal khác quyền, hai tenant có cùng SKU và các giá trị input chứa delimiter.

## 15. Caffeine và Redis có ngữ nghĩa key khác nhau

Spring Cache hỗ trợ nhiều provider nhưng **tính tương thích về key không tự xuất hiện**.

| Khía cạnh | Caffeine L1 trong JVM | Redis cache phân tán |
| --- | --- | --- |
| Định danh entry | Object key và `equals/hashCode` trong JVM | Dạng key đã chuyển đổi/serialize, thường bytes/string |
| Mutable key | Có thể thay hash/equality sau khi lưu | Serializing tại lúc ghi/đọc có thể tạo bytes khác sau mutation |
| Key object tùy biến | Có thể dùng record/value object nếu equality đúng | Cần key conversion/serializer rõ, tương thích giữa pod/version |
| Tiền tố cache name | Vùng cache là object/cache instance riêng | Thường có prefix vật lý theo region nếu cấu hình |
| Độ dài/size key | Object overhead trong heap | Độ dài string/bytes làm tăng RAM/network |
| Invalidation đa instance | Chỉ trong JVM của instance đó | L2 dùng chung nhưng L1 ở JVM khác vẫn tồn tại |

### 15.1. Mẫu key trả về String thường dễ di chuyển

Generator trong phần 12 tạo `String`, giúp việc kiểm thử giữa Caffeine và Redis dễ hiểu hơn **nếu các cache manager giữ đúng cùng hợp đồng logical key và cấu hình serializer tương ứng**.

Nhưng **đừng suy rằng String key là đủ để mọi tầng nhất quán**. Caffeine có object per-process, Redis có keyspace chia sẻ; invalidation giữa các pod, replica lag và stale fill vẫn phải được xử lý riêng.

### 15.2. Composite object key ở Caffeine

Nếu cache chỉ dùng Caffeine, một immutable record làm key là lựa chọn tốt:

```java
record ProductViewKey(
    String tenantId, String sku, String localeTag, String currency) {}
```

Record này dùng value equality cho các field bất biến `String`. Nhưng nếu chuyển sang Redis, key serializer/`ConversionService` phải hỗ trợ biểu diễn phù hợp; không dựa vào `record.toString()` nếu format có thể đổi khi deploy.

### 15.3. Cache hai tầng cần chung key contract

```mermaid
flowchart LR
    R["getView(tenant, sku, locale, currency)"] --> G["KeyGenerator chuẩn"]
    G --> K["String key ổn định"]
    K --> L1["Caffeine L1"]
    K --> L2["Redis L2"]
    L2 --> DB["Database"]
```

Mọi bên phải thống nhất:

- Namespace và version;
- Canonicalization của tenant/SKU/locale/currency;
- Cách serialize key và phân tách region;
- Quy tắc update/evict;
- Quy tắc freshness và version của value.

**Một cache hit cao nhưng trả value thuộc sai tenant hoặc sai currency là lỗi correctness**, không phải thành công vận hành.

## 16. Key và TTL là hai trục thiết kế riêng

SpEL key và `KeyGenerator` quyết định **entry nào được chọn**. TTL quyết định **entry đó còn tồn tại và có được phục vụ theo policy hay không**.

Một số nhầm lẫn:

- `@Cacheable(key = "#p0")` không tự gắn expiration cho entry.
- `@CacheEvict` xóa key nhưng không tự làm mọi replica/loader đang giữ bản cũ mất khả năng ghi lại.
- Hai key khác nhau theo currency không có nghĩa chúng phải có cùng TTL.
- Đổi cache name thành V4 không làm invalidation V3 tự xảy ra.
- `condition` hoặc `unless` chỉ kiểm soát việc dùng/ghi cache, không tạo một TTL theo mỗi key.

Ví dụ cấu hình Caffeine cấp vùng:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ProductCacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productViewV3");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .recordStats());
        return manager;
    }
}
```

Ví dụ cấu hình này giả định ứng dụng đã bật cache interception (thường bằng `@EnableCaching` hoặc cấu hình tương đương) và dùng CaffeineCacheManager đúng như bean. Nếu chuyển qua RedisCacheManager, expiration/serialization/prefix cần cấu hình theo Redis, **không kế thừa TTL của Caffeine**.

## 17. Đọc, ghi và xóa phải dùng cùng hợp đồng key

Giả sử một product view phụ thuộc `tenantId`, `sku`, `locale`, `currency`. Một update giá có thể khiến **nhiều key** trở nên cũ:

```text
productViewV3:tenant-A:SKU-42:vi-VN:VND
productViewV3:tenant-A:SKU-42:vi-VN:USD
productViewV3:tenant-A:SKU-42:en-US:VND
productViewV3:tenant-A:SKU-42:en-US:USD
```

**Xóa một key** chỉ xóa đúng một biến thể, không tự xóa tất cả theo SKU. Có các phương án:

| Phương án | Điểm mạnh | Rủi ro |
| --- | --- | --- |
| Biết trước toàn bộ biến thể và evict từng key | Chính xác, ít ảnh hưởng ngoài SKU | Danh sách biến thể có thể thay đổi |
| Dùng vùng cache riêng theo tập dữ liệu | Dễ xóa vùng | Xóa rộng làm tăng miss và tải nguồn |
| Gắn `dataRevision/generation` vào value hoặc key | Có cơ chế phát hiện dữ liệu cũ | Cần thông tin version, vòng đời key cũ và fencing |
| Duy trì index các cache keys theo product | Tìm được biến thể cần xóa | Index cũng phải đúng, có race và overhead |
| Cache phần dữ liệu gốc dùng chung, tạo view sau | Giảm số variant cần invalidate | Có thể tăng tính toán per-request |

### 17.1. `@CacheEvict(allEntries = true)` có phạm vi rộng

```java
@CacheEvict(cacheNames = "productViewV3", allEntries = true)
public void clearAllProductViews() { }
```

`allEntries = true` loại toàn bộ entry trong **vùng cache chỉ định**, không phải “mọi key có cùng SKU”. Dùng nó khi cần clear region có chủ đích, không làm mặc định cho mỗi lần đổi giá một sản phẩm; với Redis hoặc cache lớn, một lượt clear rộng có thể tăng miss và tạo stampede.

### 17.2. Invalidation sau commit

Giả sử:

```text
1. Writer UPDATE database.
2. Database COMMIT revision 43.
3. Phát invalidation hoặc nâng generation/floor cho cache.
4. Reader load lại revision hợp lệ.
```

Không nên xóa cache **trước commit** rồi cho một reader nạp lại revision 42 khi transaction chưa hoàn tất, sau đó giữ 42 quá lâu. Cũng không mặc định `@CacheEvict` kết hợp `@Transactional` tạo tính nguyên tử giữa database và Redis/Caffeine. Cần xem xét thời điểm áp dụng cache operation, transaction synchronization và cơ chế phát sự kiện bền vững.

Khi yêu cầu không mất invalidation, có thể dùng **transactional outbox** và consumer idempotent. Khi loader đến muộn sau invalidation, dùng **version/generation fence tại điểm publish**; thiết kế key đúng chưa tự ngăn stale fill.

## 18. Tránh đưa `@Cacheable` lên phương thức không ổn định kết quả

Một phương thức không phải hàm thuần theo các tham số khai báo:

```java
@Cacheable(cacheNames = "quotes", key = "#p0")
public Quote quote(String sku) {
    return pricing.priceFor(sku, currentUser(), clock.instant());
}
```

Key chỉ có SKU nhưng response phụ thuộc user và thời điểm, nên cache hit có thể trả nhầm kết quả.

### 18.1. Các lựa chọn

- Nếu giá thuộc **một bảng giá chung có revision**, đưa bảng giá và revision cần thiết vào key hoặc value.
- Nếu giá thay đổi theo user, tách phần **giá cơ sở** cache chung khỏi phần **ưu đãi cá nhân** tính sau khi authorize.
- Nếu kết quả phụ thuộc “bây giờ”, chọn **time bucket xác định rõ** hoặc không cache, thay vì lấy timestamp từng request làm key vô hạn.
- Nếu độ mới phải chính xác ở bước thanh toán, kiểm tra lại nguồn thẩm quyền, không dùng cache như cơ chế chốt giá duy nhất.

**Đừng giấu dependency trong singleton bean hoặc ThreadLocal rồi chỉ cache theo đối số hiển thị.** Tính đúng đắn của cache key phụ thuộc **toàn bộ đầu vào tác động tới kết quả**, không chỉ số tham số Java được khai báo.

## 19. Với truy vấn lọc/sort/phân trang, hãy canonicalize một cách có chủ đích

Ví dụ:

```java
public SearchResult search(
    String tenantId,
    String category,
    java.util.Set<String> tags,
    int page,
    int size,
    String sortField,
    String direction
) { ... }
```

Nếu kết quả phụ thuộc tất cả, key phải giữ đủ thành phần. Nhưng `Set` có thể được truyền với thứ tự iteration khác nhau; nối `tags.toString()` không phải một format ổn định để chia sẻ Redis giữa pod/version.

Một key canonical hóa có thể dùng:

```text
region = searchResultsV2
tenant = tenant-A
category = shoes
tags = sorted distinct ["blue", "running"]
page = 1
size = 20
sort = price ASC

key = encodeBySchemaV2(
    tenant, category, tags, page, size, sortField, direction)
```

**Chỉ sort các tags nếu query coi tags là tập không có thứ tự.** Với sort priority list, ranking weights hoặc filter có thứ tự, đảo thứ tự có thể đổi ý nghĩa và không được canonicalize như một set.

### 19.1. Null, empty và default có tương đương không?

```text
category = null
category = ""
category = "ALL"
```

Chúng có thể đều nghĩa “mọi danh mục”, hoặc mang ba nghĩa khác nhau. Chỉ hợp nhất khi domain đã định nghĩa cùng hành vi. Một `KeyGenerator` có thể validate và normalize, nhưng method body cũng phải dùng **cùng normalized query** để tránh key của request A được dùng lưu kết quả theo raw input B.

### 19.2. Key dài và tính riêng tư

Một filter có hàng nghìn giá trị làm Redis key dài, tăng network/heap và overhead serialization. Có thể dùng biểu diễn canonical **được hash bằng digest phù hợp**, nhưng:

- Vẫn lưu hoặc xác minh schema/version của filter;
- Cần đánh giá collision và rủi ro lộ thông tin nếu input nhỏ, dễ dò;
- Không dùng `Object.hashCode()` 32-bit như một định danh cache bền;
- Không để cache key chứa token/mật khẩu hoặc query nhạy cảm dạng raw trong log/metrics.

## 20. `@CacheConfig` và cấu hình generator mặc định

Nếu một class dùng chung cache region và key generator, có thể khai báo ở cấp class:

```java
import org.springframework.cache.annotation.CacheConfig;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;
import java.util.Locale;

@Service
@CacheConfig(
    cacheNames = "productViewV3",
    keyGenerator = "productViewKeyGenerator"
)
public class ProductViewService {
    @Cacheable(unless = "#result == null")
    public ProductView getView(
            String tenantId, String sku, Locale locale, String currency) {
        return loadProductView(tenantId, sku, locale, currency);
    }
}
```

Ví dụ là cấu trúc minh họa: `loadProductView` và `ProductView` là thành phần domain. `@CacheConfig` cung cấp default cho các operation trong class; cấu hình ở method có thể ghi đè default theo quy tắc Spring. Khi một method dùng SpEL `key` riêng, cần xác minh nó **không vô tình đồng thời khai báo một `keyGenerator` xung đột ở cùng operation**.

Một ứng dụng cũng có thể cấu hình `KeyGenerator` mặc định qua cơ chế cấu hình cache của Spring, nhưng thay đổi đó tác động tới **nhiều phương thức không có key tường minh**. Khi rollout, cần đánh giá backward compatibility của mọi region; không thay global generator chỉ để sửa một cache rồi làm tất cả cache khác miss hàng loạt.

## 21. Những giới hạn của Spring AOP proxy ảnh hưởng trực tiếp tới key

Spring Cache thường được áp dụng thông qua **proxy-based interception**. Vì vậy, dù annotation và KeyGenerator được viết đúng, đường gọi không đi qua proxy có thể không hề truy cập cache.

### 21.1. Self-invocation

```java
@Service
public class ProductFacade {
    @Cacheable(cacheNames = "productsV3", key = "#p0")
    public ProductView load(String sku) {
        return repository.findBySku(sku);
    }

    public ProductView loadTwice(String sku) {
        ProductView a = this.load(sku);
        ProductView b = this.load(sku);
        return b;
    }
}
```

Trong chế độ proxy Spring thông thường, lời gọi `this.load(...)` từ chính class đó **không đi qua proxy**, nên `@Cacheable` có thể bị bỏ qua. Nếu quan sát database bị gọi hai lần, không nhất thiết lỗi do key; trước hết cần kiểm tra đường gọi có được intercept hay không.

Cách thiết kế thường tốt hơn:

- Tách `ProductViewReader` thành bean riêng và gọi từ facade khác qua bean đó.
- Giữ phương thức cache được proxy intercept theo quy tắc visibility/AOP của cấu hình Spring.
- Bật `@EnableCaching` hoặc cấu hình tương đương.
- Test bằng **ApplicationContext thật** khi muốn khẳng định annotation đã hoạt động.

Không dùng mẹo gọi `this` qua self-injected proxy theo thói quen nếu có thể tổ chức lại service rõ ràng hơn.

### 21.2. Method visibility, final và kiểu proxy

Những giới hạn với `private`, `final`, lời gọi qua interface hay class phụ thuộc cơ chế proxy (JDK dynamic proxy, class-based proxy) và phiên bản Spring. Để giảm bất ngờ, các ví dụ sử dụng **public service method được gọi từ một Spring bean khác**.

Một unit test gọi `new ProductViewReader(...).getView(...)` trực tiếp chỉ kiểm tra method body, **không kiểm tra Spring Cache**. Điều này giải thích vì sao đôi khi KeyGenerator unit test PASS nhưng hệ thống thực vẫn không hit.

### 21.3. Key không tự đồng bộ các lời gọi concurrent

Hai thread cùng tạo đúng một key chưa có trong cache có thể cùng nạp nguồn nếu cấu hình/Cache provider không gộp công việc đúng cách.

```java
@Cacheable(
    cacheNames = "productsV3",
    key = "#p0",
    sync = true
)
public ProductView load(String sku) { ... }
```

`sync = true` có thể giúp phối hợp tải cùng key **khi provider hỗ trợ**, nhưng không biến một Caffeine cache cục bộ thành distributed single-flight giữa tất cả pod; nó cũng có các ràng buộc khi kết hợp với một số tùy chọn như `unless` hoặc nhiều cache region. Kiểm tra hợp đồng Spring/cache manager của phiên bản đang dùng, không đặt `sync=true` và mọi option cùng lúc mà không test.

## 22. Viết unit test cho `KeyGenerator` trước khi chạy Spring

Một `KeyGenerator` tốt nên được kiểm tra như một **hàm xác định**: cùng input canonical sinh cùng key, input khác về ngữ nghĩa sinh key khác.

Ví dụ JUnit 5, giả định class `ProductViewReader` và `ProductViewKeyGenerator` đã được định nghĩa như trên:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.lang.reflect.Method;
import java.util.Locale;
import org.junit.jupiter.api.Test;

class ProductViewKeyGeneratorTest {
    private final ProductViewKeyGenerator generator =
        new ProductViewKeyGenerator();

    private final Method method;

    ProductViewKeyGeneratorTest() throws NoSuchMethodException {
        method = ProductViewReader.class.getMethod(
            "getView", String.class, String.class,
            Locale.class, String.class);
    }

    private Object key(
            String tenant, String sku, Locale locale, String currency) {
        return generator.generate(
            this, method, tenant, sku, locale, currency);
    }

    @Test
    void equivalentCurrencyAndLocaleProduceSameKey() {
        Object a = key("tenant-A", "SKU-42",
            Locale.forLanguageTag("vi-VN"), "vnd");
        Object b = key("tenant-A", "SKU-42",
            Locale.forLanguageTag("vi-vn"), "VND");
        assertEquals(a, b);
    }

    @Test
    void tenantAndCurrencyAffectKey() {
        Object baseline = key("tenant-A", "SKU-42",
            Locale.forLanguageTag("vi-VN"), "VND");

        assertNotEquals(baseline, key("tenant-B", "SKU-42",
            Locale.forLanguageTag("vi-VN"), "VND"));
        assertNotEquals(baseline, key("tenant-A", "SKU-42",
            Locale.forLanguageTag("vi-VN"), "USD"));
    }

    @Test
    void lengthPrefixPreventsDelimiterCollision() {
        Object a = key("a:b", "c", Locale.ENGLISH, "USD");
        Object b = key("a", "b:c", Locale.ENGLISH, "USD");
        assertNotEquals(a, b);
    }

    @Test
    void invalidInputFailsEarly() {
        assertThrows(IllegalArgumentException.class,
            () -> key("", "SKU-42", Locale.ENGLISH, "USD"));
        assertThrows(NullPointerException.class,
            () -> key("tenant-A", "SKU-42", null, "USD"));
    }
}
```

**Điều test được và chưa được:**

- Test được việc chuẩn hóa tiền tệ, locale và tránh collision do delimiter.
- Test được generator từ chối input không hợp lệ.
- Chưa test `@Cacheable` đã được Spring intercept, namespace Redis vật lý, hoặc serializer của provider.
- Chưa test việc invalidation thực sự xóa entry cùng key.

Với filter phức tạp, nên bổ sung **property-based tests** trên tập input lớn: các trường có dấu phân tách, Unicode, null/empty, list khác thứ tự, giới hạn độ dài, khác tenant và version. Không lấy một vài test ví dụ làm chứng minh tuyệt đối không có collision cho mọi encoder.

## 23. Integration test phải chứng minh hành vi đọc/ghi/xóa

Một suite với `@EnableCaching`, một `CacheManager` test và các bean Spring thật nên xác nhận:

```text
1. App gọi getView(tenant-A, SKU-42, vi-VN, VND)
   => repository được gọi một lần.

2. Lặp lại đúng bốn tham số
   => cache hit, repository không bị gọi thêm.

3. Đổi tenant-A thành tenant-B
   => cache miss; không nhận view của tenant-A.

4. Đổi currency VND thành USD
   => cache miss; giá/tiền tệ đúng.

5. Gọi evictView(tenant-A, SKU-42, vi-VN, VND)
   qua Spring proxy
   => lần đọc sau nạp lại đúng entry.

6. Gọi updateView với cùng bốn tham số và command mới
   => giá trị cập nhật vào đúng entry nếu thiết kế dùng @CachePut.

7. Đổi namespace v3 sang v4
   => không đọc nhầm value/schema của vùng cũ.
```

### 23.1. Đừng đếm repository call sai vì setup

Nếu test dùng `@BeforeEach` gọi repository để tạo dữ liệu rồi assertion kỳ vọng đúng một lần, cần reset mock counter sau setup. Test phải gọi **qua bean có proxy**, không `new` service. Với Redis, có thể dùng Redis instance riêng của test để xác minh định dạng key vật lý và trạng thái sau evict; không dùng Redis production.

### 23.2. Test cả backend Caffeine và Redis nếu cả hai được dùng

| Test | Caffeine | Redis |
| --- | --- | --- |
| Key tương đương tạo hit | Dựa trên equality/string | Dựa trên serialized bytes |
| Key sai tenant không hit | Tách instance entry | Tách key/prefix và quyền |
| Evict đúng biến thể | Xóa trong JVM | Xóa key được serialize cùng format |
| Mutable composite key | Kiểm tra hash/equality | Kiểm tra key conversion và bytes |
| Rolling deploy | L1 pod mới thường trống | Nhiều app version cùng thấy Redis |
| TTL | Chính sách Caffeine | Chính sách RedisCache |

**Key giống nhau không bảo đảm TTL giống nhau.** Và việc evict Redis thành công không tự evict Caffeine L1 của mọi pod; cần cơ chế thông báo và version/generation phù hợp nếu xây cache nhiều tầng.

## 24. Kiểm tra key được tạo ra nhưng không lộ dữ liệu nhạy cảm

Trong quá trình debug, dễ muốn log mọi tham số và key:

```text
DEBUG cache-key = tenant-A:user@example.com:token=...
```

Đó là anti-pattern. Key có thể đi vào log, tracing, metric label và Redis operational tooling.

**Ưu tiên:**

- Log `cacheName`, loại request, tên generator/version và hash có chủ đích nếu cần correlation.
- Không log password, access token, session cookie hoặc dữ liệu nhạy cảm trong key.
- Kiểm soát số lượng label metric: `key=<mỗi SKU>` có thể tạo cardinality rất cao.
- Chỉ bật log debug có điều kiện và có thời hạn.
- Nếu cần che ID có độ nhạy cao, đánh giá HMAC/digest với quản lý khóa thích hợp; hash không tự tạo authorization.

### 24.1. Debug collision theo cách có kiểm soát

Khi nhận thấy hai request khác nội dung mà cùng key:

1. Chụp **input dimensions đã làm sạch** và cache region.
2. Chạy `KeyGenerator.generate(...)` trong unit test với input đại diện.
3. So biểu diễn key sau serialize thực tế của provider.
4. Kiểm tra có vùng cache dùng chung bởi method khác hay không.
5. Xác minh không có self-invocation hoặc annotation bị bỏ qua làm bạn tưởng nhầm cache hit.
6. Nếu cần đổi key format, version namespace và lập kế hoạch invalidation/cache warm.

## 25. Hiệu năng và chi phí của key quá ngắn hoặc quá dài

Một key tốt không chỉ đúng mà còn phải **rẻ để tạo và sử dụng**.

### 25.1. Bỏ thiếu chiều làm hit rate cao giả tạo

Giả sử:

```text
Traffic: 10.000 request/phút
Key sai: chỉ SKU, bỏ tenant
Hit rate: 99%

Kết quả:
  Nhìn dashboard thì đẹp.
  Nhưng một số request có thể nhận value của tenant khác.
```

Không được chọn key vì nó tạo hit rate cao nhất. **Correctness là ràng buộc trước**, sau đó mới tối ưu hiệu năng.

### 25.2. Đưa quá nhiều chiều làm cache phân mảnh

```text
Request A: SKU-42, locale=vi-VN, requestId=001
Request B: SKU-42, locale=vi-VN, requestId=002

Nếu key chứa requestId:
  Hai cache entries gần như giống nhau.
  Memory tăng, hit rate giảm, DB QPS tăng.
```

Chỉ đưa input ảnh hưởng kết quả vào key; với dữ liệu rất ít thay đổi, cân nhắc cache **phần common** và tính riêng phần per-user.

### 25.3. Key object và Redis serialization overhead

Tạo `String` bằng concat/length-prefix có chi phí allocation; encode JSON nhiều tầng hoặc ký số cryptographic trên mỗi hit còn đắt hơn. Trong Caffeine L1, key object cũng chiếm heap. Trong Redis L2, byte length làm tăng RAM, network và chi phí command.

Đo:

- Độ dài key p50/p95/p99 và tổng byte bộ nhớ dành cho key.
- CPU/allocation để tạo key, nhất là với truy vấn filter lớn.
- Hit/miss và số distinct keys/giây theo region.
- DB/API source QPS do miss; p95/p99 latency request.
- Eviction theo size/TTL và Redis memory pressure.
- Chi phí của versioned namespace cũ còn tồn tại qua rolling deploy.

Không tối ưu key bằng cách bỏ một tham số có ý nghĩa nghiệp vụ. Trước hết phải giữ đúng phân vùng, sau đó cải thiện canonicalization và mô hình data caching.

## 26. Tình huống thiết kế: cửa hàng đa tenant, đa ngôn ngữ

Một hệ thống thương mại cung cấp:

```text
GET /tenants/{tenantId}/products/{sku}?locale=vi-VN&currency=VND
```

Đầu vào:

| Thành phần | Có ảnh hưởng view? | Quy tắc key |
| --- | --- | --- |
| Tenant ID | Có: giá và danh mục riêng | ID tenant đã authorize |
| SKU | Có | ID sản phẩm theo domain |
| Locale | Có: tên và mô tả | Tag được canonicalize |
| Currency | Có: đơn vị/giá hiển thị | ISO currency code chuẩn |
| Trace ID | Không | **Không đưa vào key** |
| Access token | Dùng xác thực, không phải định danh view | **Không đưa raw token vào key** |
| Policy revision | Có thể, nếu giá/view phụ thuộc policy | Đưa vào key/value theo hợp đồng hoặc invalidate khi đổi |

### 26.1. Phương án đơn giản với SpEL

```java
@Cacheable(
    cacheNames = "productViewV3",
    key = "#p0 + ':' + #p1 + ':' + #p2.toLanguageTag() + ':' + #p3"
)
public ProductView getView(
    String tenantId, String sku, Locale locale, String currency) { ... }
```

Phương án này dễ đọc nhưng chỉ phù hợp khi ký tự nhập được validate/canonicalize để không gây collision, và mọi method read/evict sử dụng đúng cùng biểu thức.

### 26.2. Phương án dùng `KeyGenerator`

```java
@Cacheable(
    cacheNames = "productViewV3",
    keyGenerator = "productViewKeyGenerator"
)
public ProductView getView(
    String tenantId, String sku, Locale locale, String currency) { ... }
```

Phương án này gom canonicalization/encoding vào một bean có unit test; dùng lại cho update/evict, dễ xác minh tương thích giữa nhiều pod và backend.

### 26.3. Khi giá sản phẩm thay đổi

Giả sử database commit revision 43 của `SKU-42` cho tenant A. Các entry theo locale/currency của tenant A có thể đã cũ. Không được chỉ evict `tenant-A:SKU-42:vi-VN:VND` nếu khách hàng còn đọc `en-US:USD`.

Kế hoạch có thể:

1. Xác định **tập variant** cần invalidate hoặc thay đổi cấu trúc để cache giá chung ít variant hơn.
2. Phát invalidation sau commit, có retry/outbox nếu cần độ tin cậy.
3. Khi nạp lại, kiểm tra revision và ngăn loader cũ ghi sau invalidation.
4. Theo dõi miss/load spike, bảo vệ database bằng concurrency/rate limit.

**KeyGenerator đúng giúp tìm đúng entry; nó không tự biết mọi entry khác cùng phụ thuộc một sản phẩm.** Đây là lý do cần thiết kế key song hành với invalidation.

## 27. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Key chỉ chứa SKU trong hệ multi-tenant | Có thể trả nhầm dữ liệu tenant | Thêm tenant đã xác thực hoặc tách region |
| Bỏ currency/locale dù response phụ thuộc chúng | Giá/bản dịch sai | Đủ chiều dữ liệu và canonicalize |
| Đưa request ID hoặc timestamp chính xác mỗi request vào key | Hit rate thấp, keyspace phình | Chỉ giữ input có nghĩa nghiệp vụ |
| Dùng cùng cache name cho nhiều method với key mặc định giống nhau | Collision giữa kết quả khác loại | Tách region/prefix phương thức |
| Dùng mutable DTO/array làm key mà không xem equality | Lookup/evict không ổn định | Immutable key và value equality |
| Nối chuỗi delimiter không escape | Hai bộ tham số tạo cùng key | Length-prefix/encoding đúng |
| Dùng `#sku` nhưng compiler không giữ tên tham số | Lỗi biểu thức/key runtime | Cấu hình `-parameters` hoặc `#p0` và test |
| Dùng `#result` trong key lookup `@Cacheable` | Key không thể biết trước khi gọi method | Dùng tham số cho key, `#result` cho context sau lời gọi |
| Dùng `condition` thay cho thành phần key | Request khác nội dung vẫn chung key | Đưa input khác nhau vào key |
| Khai báo đồng thời `key` và `keyGenerator` | Cấu hình cache operation không hợp lệ | Chọn một |
| Generator dùng `toString()` của DTO | Key không ổn định, lộ thông tin | Format/version canonical |
| Cache read và evict dùng thứ tự params khác nhau | Evict sai key, dữ liệu cũ tồn tại | Hợp đồng chung + tests |
| Gọi cache method qua `this` | Spring proxy không intercept | Gọi qua Spring bean khác |
| Cho rằng `@CachePut` rollback cùng DB | DB/cache lệch khi lỗi | After-commit, invalidate/outbox, revision |
| Xóa toàn region mỗi lần đổi một product | Stampede, tải nguồn tăng | Evict đúng variants hoặc thiết kế lại key |
| Đổi key format mà không version namespace | App cũ/mới đọc nhầm dữ liệu | Versioned region và rollout |
| Coi Redis serializer giống Caffeine equality | Cache hit khác nhau giữa tầng | Test key thực và serializer |
| Log key chứa token/PII | Rò dữ liệu, metric cardinality cao | Redaction, hash/correlation an toàn |
| Chỉ tối ưu hit rate mà bỏ qua freshness | Trả bản cũ rất nhanh | TTL, invalidation, version/fencing |

## 28. Bài tập tự kiểm tra

**Câu 1.** Spring Cache mặc định sinh key nào khi method không có tham số, có một tham số `String` và có hai tham số?

**Câu 2.** Hai method `findBySku("123")` và `findByBarcode("123")` cùng dùng `cacheNames="products"`, không chỉ định key. Điều gì có thể xảy ra?

**Câu 3.** Biểu thức `key = "#p0"` và `key = "'sku:' + #p0"` khác nhau thế nào?

**Câu 4.** `#p0` có lợi gì so với `#sku` khi môi trường build không giữ tên tham số? Nó có rủi ro gì khi refactor?

**Câu 5.** Vì sao `#result` không phù hợp làm `@Cacheable(key=...)`, còn `unless` có thể xét `#result`?

**Câu 6.** `condition = "#p1 < 100"` có tự thêm `p1` vào cache key không? Nếu method trả kết quả phụ thuộc `p1` thì sao?

**Câu 7.** Hai cặp `("a:b","c")` và `("a","b:c")` cùng được nối bằng dấu `:`. Làm sao tránh collision?

**Câu 8.** Vì sao `List.copyOf(filter.tags)` chưa chắc đủ để dùng một object filter làm key nếu các phần tử trong list vẫn mutable?

**Câu 9.** Một phương thức trả cùng sản phẩm nhưng giá theo tenant và currency. Key chỉ có SKU có an toàn không? Điều gì còn cần kiểm tra ngoài key?

**Câu 10.** Khi nào `KeyGenerator` hữu ích hơn một biểu thức SpEL ngắn?

**Câu 11.** Nếu `@Cacheable` và `@CacheEvict` dùng cùng KeyGenerator nhưng chữ ký method khác thứ tự tham số, có thể gặp lỗi gì?

**Câu 12.** Vì sao test gọi trực tiếp `new ProductViewReader(...).getView(...)` không chứng minh Spring annotation caching hoạt động?

**Câu 13.** RedisCache và Caffeine có bảo đảm tạo cùng key vật lý khi KeyGenerator trả một object record tùy biến không?

**Câu 14.** Đổi giá của một sản phẩm cần xóa bốn variant locale/currency. `@CacheEvict` theo một key có tự xóa cả bốn không?

**Câu 15.** Vì sao `@CachePut` và database transaction cần xem xét thời điểm commit? Key đúng có ngăn stale fill không?

**Câu 16.** Nếu key là `tenant + sku + locale + currentRequestId`, hit rate thường thay đổi thế nào? Có nên bỏ currentRequestId?

### Đáp án gợi ý

1. Không tham số: `SimpleKey.EMPTY`. Một tham số đơn lẻ thông thường: chính giá trị đó. Nhiều tham số: `SimpleKey` chứa các tham số theo thứ tự.
2. Có thể **đụng key** trong cùng vùng và trả kết quả theo barcode cho lời gọi theo SKU hoặc ngược lại. Tách region hoặc thêm namespace.
3. `#p0` là tham số đầu tiên; biểu thức thứ hai nối literal `sku:` vào giá trị đó.
4. Không phụ thuộc tên tham số trong bytecode; nhưng đổi **thứ tự** tham số có thể làm key đổi ý nghĩa.
5. Lookup `@Cacheable` phải biết key trước khi gọi method; `unless` đánh giá sau kết quả để quyết định có cache.
6. **Không.** `condition` chỉ quyết định dùng cache cho invocation này; phải đưa limit vào key nếu nó làm thay đổi nội dung.
7. Dùng validation/encoding hoặc **length-prefix** các thành phần.
8. List chỉ được copy cấu trúc, phần tử mutable còn có thể thay đổi `equals/hashCode` hoặc biểu diễn key.
9. Không an toàn nếu giá phụ thuộc tenant/currency; vẫn phải authorize tenant và kiểm tra tính mới/invalidation.
10. Khi có nhiều chiều dữ liệu, canonicalization/encoding phức tạp hoặc nhiều method cần cùng contract.
11. Có thể sinh key khác dù cùng dữ liệu hoặc bị `ClassCastException` do generator cast sai loại.
12. Lời gọi trực tiếp không đi qua Spring proxy, nên không chạy interceptor `@Cacheable`.
13. Không. Phải kiểm tra conversion/serializer và cùng hợp đồng key; String canonical thường đơn giản hơn.
14. Không. `@CacheEvict` theo key thường chỉ xóa đúng key; muốn xóa variants phải có chiến lược riêng.
15. Cache có thể cập nhật trước DB commit hoặc không đồng bộ khi rollback; key đúng không thay thế version/fencing, after-commit và invalidation.
16. Mỗi request ID mới tạo key mới, làm giảm tái sử dụng và tăng dung lượng; bỏ nếu ID đó không ảnh hưởng nội dung kết quả.

## 29. Checklist trước khi triển khai production

- [ ] Mỗi region có hợp đồng **đầu vào nào làm thay đổi kết quả** và cache lifetime.
- [ ] `@Cacheable` dùng key đủ tenant, locale, currency, filter, page/sort và scope quyền cần thiết.
- [ ] Không thêm request ID, timestamp tùy ý hoặc dữ liệu không ảnh hưởng kết quả.
- [ ] Mọi key được canonicalize theo quy tắc **domain**, không tự gộp ID phân biệt.
- [ ] Có encoding tránh delimiter collision, key ổn định giữa instance/deploy.
- [ ] Không chứa raw token/password/PII không cần thiết trong cache key hoặc metric label.
- [ ] Với SpEL, đã kiểm tra tên tham số hoặc dùng `#p0`; test sau refactor method.
- [ ] Không dùng `#result` làm key lookup `@Cacheable` và không khai báo đồng thời `key`/`keyGenerator`.
- [ ] Custom `KeyGenerator` trả key không null, immutable/deterministic, xử lý null/invalid input rõ.
- [ ] Các method read/write/evict dùng **cùng contract key**; có integration test gọi qua Spring proxy.
- [ ] Đã kiểm tra self-invocation, `@EnableCaching`, proxy visibility và cấu hình cache manager.
- [ ] Test hai tenant cùng SKU, nhiều locale/currency, Unicode/delimiter và filter thứ tự.
- [ ] Caffeine và Redis dùng serializer, namespace/prefix và version tương thích với hợp đồng.
- [ ] Khi đổi key format/schema, dùng rollout/version namespace và kế hoạch dọn key cũ.
- [ ] Invalidation sau DB commit bao phủ **mọi variants** cần loại bỏ; không clear toàn region vô cớ.
- [ ] Có TTL, memory limit, backpressure và chống stampede khi cache region bị đổi version/clear.
- [ ] Khi cần freshness mạnh, có minRevision/version guard và không coi cache key đúng là đủ.
- [ ] Đo hit/miss, distinct key count, size/eviction, source QPS, p95/p99 và lỗi cross-tenant.

**Kết luận:** Trong **DATA_CACHING**, `key` của Spring Cache không đơn giản là một đoạn chuỗi để “bật caching”. Nó quyết định **ranh giới chia sẻ kết quả giữa các request**: thiếu chiều dữ liệu có thể trả sai tenant/giá/ngôn ngữ; thừa chiều dữ liệu làm cache phân mảnh và tăng tải nguồn. `SimpleKeyGenerator` phù hợp trường hợp đơn giản, SpEL giúp chỉ định key ngay tại annotation, còn `KeyGenerator` giúp tập trung một contract canonical hóa phức tạp có thể kiểm thử. Để triển khai an toàn, hãy thống nhất cùng key cho `@Cacheable`, `@CachePut` và `@CacheEvict`, xác minh hành vi Spring proxy, kiểm tra sự khác biệt Caffeine/Redis và kết hợp TTL, invalidation sau commit, version/fencing cùng phép đo thực tế. **Key đúng là điều kiện cần để cache vừa nhanh vừa đúng, nhưng không thay thế chính sách độ mới và tính nhất quán của toàn hệ thống.**
