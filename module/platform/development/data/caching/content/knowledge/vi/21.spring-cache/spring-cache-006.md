# Kết hợp nhiều thao tác bằng @Caching

## 1. Vì sao một phương thức có thể cần nhiều thao tác cache?

Trong module **DATA_CACHING**, Spring Cache là một lớp trừu tượng giúp ứng dụng Java giảm độ trễ và tải lên nguồn dữ liệu, nhưng vẫn phải kiểm soát **cache key, TTL, eviction, invalidation, độ mới và tính đúng đắn**. Với một chức năng nghiệp vụ, một lần thay đổi dữ liệu thường ảnh hưởng **nhiều biểu diễn được cache**.

Ví dụ dịch vụ bán hàng giữ ba cache:

- `productById`: chi tiết sản phẩm theo tenant và ID.
- `productBySku`: chi tiết sản phẩm theo tenant và SKU.
- `categoryProducts`: danh sách sản phẩm theo tenant và mã danh mục.

Khi đổi tên sản phẩm, làm mới một key `productById` là chưa đủ: một lượt đọc theo SKU hoặc danh sách danh mục có thể vẫn trả tên cũ. Có thể viết ba thao tác `CacheManager.getCache(...).evict(...)` thủ công, nhưng Spring hỗ trợ **`@Caching`** để **gom nhiều annotation cache trên cùng một phương thức**.

~~~java
@Caching(evict = {
    @CacheEvict(cacheNames = "productById",
                key = "#tenantId + ':' + #productId"),
    @CacheEvict(cacheNames = "productBySku",
                key = "#tenantId + ':' + #sku"),
    @CacheEvict(cacheNames = "categoryProducts",
                key = "#tenantId + ':' + #categoryId")
})
public ProductSnapshot renameProduct(
        String tenantId, long productId, String sku,
        String categoryId, String newName) {
    return repository.renameAndReturn(
            tenantId, productId, newName);
}
~~~

Ví dụ mô tả ba key cần xóa sau khi method chạy thành công theo mặc định, với giả định **SKU và categoryId truyền vào đã được xác minh và không thay đổi trong phép đổi tên**. Code này **chưa bảo đảm invalidation sau database commit**: khi có `@Transactional`, thứ tự interceptor và thời điểm commit cần được thiết kế riêng, sẽ phân tích ở phần sau.

> **Điểm nhớ:** `@Caching` là **annotation container** để khai báo nhiều thao tác cache, **không** phải Redis `MULTI/EXEC`, pipeline, giao dịch đa cache hoặc cơ chế tự xác định mọi key liên quan.

## 2. Ba annotation thành phần và mục đích chính xác

Trước khi kết hợp, cần hiểu từng annotation:

| Annotation | Khi nào method body được chạy? | Hiệu ứng lên cache | Mục tiêu |
| --- | --- | --- | --- |
| `@Cacheable` | Có thể **bỏ qua** khi tìm thấy kết quả trong cache | Đọc và có thể ghi kết quả khi miss | Tránh tính toán/đọc nguồn lặp |
| `@CachePut` | **Luôn thực thi** method body khi lời gọi đến được interceptor | Ghi kết quả trả về vào cache theo key đã chọn | Cập nhật/làm mới bản sao |
| `@CacheEvict` | Method chạy bình thường, trừ khi logic bên ngoài chặn | Xóa một key hoặc mọi entry trong cache được chỉ định | Invalidation khi dữ liệu liên quan thay đổi |
| `@Caching` | Không tự quyết định chạy method | Chứa một hay nhiều annotation ở ba nhóm trên | Ghép nhiều quy tắc tại một điểm |

Ở `@Cacheable`, một HIT có thể khiến logic gốc không được thực thi; **đừng gắn `@Cacheable` vào một lệnh ghi nghiệp vụ** rồi mong database luôn được cập nhật. `@CachePut` thích hợp cho method phải chạy và trả về snapshot mới, nhưng không tự bảo đảm transaction nguồn đã commit trước khi cache được ghi.

`@CacheEvict` mặc định có `beforeInvocation = false`: eviction thực hiện **sau khi method hoàn tất bình thường** theo cache interception. Nếu method ném exception, các eviction sau lời gọi thông thường không thực hiện. `beforeInvocation = true` xóa **trước khi method chạy**, kể cả sau đó method lỗi; cần dùng rất có chủ đích.

Các semantics thực tế có thể bị điều chỉnh bởi `CacheManager`, `CacheResolver`, proxy/aspect, transaction-aware adapter và nhà cung cấp cache. Vì vậy cần kiểm thử bằng backend **Caffeine** hoặc **Redis** được dùng thật, không suy từ annotation name alone.

## 3. Cú pháp @Caching và những thuộc tính có thể ghép

`@Caching` có ba nhóm thành viên:

~~~java
@Caching(
    cacheable = {
        @Cacheable(cacheNames = "a", key = "#id"),
        @Cacheable(cacheNames = "b", key = "#id")
    },
    put = {
        @CachePut(cacheNames = "c", key = "#id")
    },
    evict = {
        @CacheEvict(cacheNames = "d", key = "#id")
    }
)
public Object operation(long id) {
    return service.doSomething(id);
}
~~~

**Đây chỉ là ví dụ cú pháp; không phải khuyến nghị gộp cả ba nhóm lên một method nghiệp vụ.** Kết hợp `cacheable` và `put` trên cùng phương thức thường có semantics khó hiểu, vì `@Cacheable` có thể quyết định bỏ qua method trong khi `@CachePut` cần method phải chạy.

Cách đọc từng nhóm:

- `cacheable = {...}`: đặt nhiều quy tắc tra cache; mỗi quy tắc có thể chọn cache/key/condition riêng.
- `put = {...}`: thực hiện nhiều lần ghi kết quả trả về vào cache khác nhau.
- `evict = {...}`: xóa nhiều entry/cache theo các biểu thức key và điều kiện tương ứng.

Cần phân biệt `cacheNames` là tên **cache logic trong CacheManager**, không phải tự động là tên Redis hash slot, tên bảng database hoặc một giao dịch độc lập. Một cache name có thể được ánh xạ thành Caffeine local trên một JVM hoặc Redis shared cache theo cấu hình.

## 4. Khi nào dùng @Caching thay vì một @CacheEvict có nhiều cacheNames?

Một `@CacheEvict` cũng có thể chỉ định nhiều cache:

~~~java
@CacheEvict(
    cacheNames = {"productById", "productSummaryById"},
    key = "#tenantId + ':' + #productId"
)
public void invalidateById(String tenantId, long productId) {
    // Thao tác nghiệp vụ hoặc công việc điều phối.
}
~~~

Đây là lựa chọn gọn nếu **các cache dùng cùng key** và cùng chính sách eviction. Nhưng khi các cache có key khác nhau, cần `@Caching`:

~~~java
@Caching(evict = {
    @CacheEvict(cacheNames = "productById",
                key = "#tenantId + ':' + #productId"),
    @CacheEvict(cacheNames = "productBySku",
                key = "#tenantId + ':' + #sku"),
    @CacheEvict(cacheNames = "categoryProducts",
                key = "#tenantId + ':' + #categoryId")
})
public void invalidateViews(
        String tenantId, long productId,
        String sku, String categoryId) {
    // Chỉ dùng khi đường gọi thực sự đi qua Spring cache proxy.
}
~~~

**Giới hạn:** annotation không giúp hệ thống **tự tìm ra** sản phẩm từng nằm trong danh mục nào, những trang kết quả tìm kiếm nào chứa nó, hay cache key nào được hình thành từ điều kiện lọc. Những phụ thuộc đó phải được định nghĩa bằng mô hình dữ liệu, event, version namespace hoặc một phương pháp invalidation khác.

| Trường hợp | Cấu hình có thể dùng |
| --- | --- |
| Xóa cùng key trong hai cache | Một `@CacheEvict(cacheNames={...}, key=...)` |
| Xóa các key khác nhau theo ID, SKU, category | `@Caching(evict={@CacheEvict(...), ...})` |
| Ghi cùng một result dưới ID và SKU | `@Caching(put={@CachePut(...), ...})` |
| Dùng cache theo điều kiện truy cập khác nhau | Nhiều `@Cacheable` với quy tắc được kiểm chứng |
| Xóa mọi trang tìm kiếm không thể liệt kê bằng key | Có thể cần generation, event fanout hoặc `allEntries` nếu chi phí cho phép |

## 5. Thiết kế cache key nhất quán trước khi ghép annotation

Một nguyên tắc thường bị bỏ qua là **key ở đường đọc và đường xóa phải giống hệt nhau**.

Ví dụ đường đọc theo ID:

~~~java
@Cacheable(
    cacheNames = "productById",
    key = "#tenantId + ':' + #productId"
)
public ProductSnapshot findById(
        String tenantId, long productId) {
    return repository.findByTenantAndId(tenantId, productId);
}
~~~

Nếu đường xóa dùng `key = "#productId"` thì nó xóa một key **khác** với key đã tạo, dù tên cache là `productById`. Spring thường không báo lỗi vì eviction key vắng mặt là thao tác hợp lệ. Dữ liệu cũ vẫn còn.

Một quy ước rõ ràng:

~~~text
productById cache:
    key = tenantId + ":" + productId

productBySku cache:
    key = tenantId + ":" + sku

categoryProducts cache:
    key = tenantId + ":" + categoryId
~~~

Cần cân nhắc thêm locale, market, schema version, quyền hoặc projection khi chúng ảnh hưởng kết quả. Khi có nhiều tenant, key thiếu tenant có thể làm trả nhầm dữ liệu của tổ chức khác — lỗi này nghiêm trọng hơn việc cache miss.

**Đừng dựa vào tên tham số `#tenantId` nếu code compile không giữ metadata tham số và Spring không thể resolve được nó.** Sử dụng cấu hình build giữ parameter names hoặc SpEL theo vị trí như `#p0`, `#a0` khi thích hợp; ưu tiên convention được test để tránh lỗi thầm lặng sau refactor.

## 6. Ví dụ kết hợp nhiều @CacheEvict để invalidation những view liên quan

Giả sử một thao tác **đổi tên sản phẩm** không đổi SKU hoặc danh mục. Dịch vụ có ba đường đọc cache:

~~~java
@Cacheable(cacheNames = "productById",
           key = "#tenantId + ':' + #productId")
public ProductSnapshot findById(String tenantId, long productId) { ... }

@Cacheable(cacheNames = "productBySku",
           key = "#tenantId + ':' + #sku")
public ProductSnapshot findBySku(String tenantId, String sku) { ... }

@Cacheable(cacheNames = "categoryProducts",
           key = "#tenantId + ':' + #categoryId")
public List<ProductSummary> listByCategory(
        String tenantId, String categoryId) { ... }
~~~

Lệnh đổi tên:

~~~java
@Caching(evict = {
    @CacheEvict(cacheNames = "productById",
                key = "#tenantId + ':' + #productId"),
    @CacheEvict(cacheNames = "productBySku",
                key = "#tenantId + ':' + #sku"),
    @CacheEvict(cacheNames = "categoryProducts",
                key = "#tenantId + ':' + #categoryId")
})
public ProductSnapshot renameProduct(
        String tenantId, long productId, String sku,
        String categoryId, String newName) {
    return repository.renameAndReturn(
            tenantId, productId, newName);
}
~~~

Nếu method thực thi bình thường, mỗi rule có thể yêu cầu cache backend xóa entry tương ứng. Nhưng chỉ đúng nếu **SKU/categoryId là giá trị chuẩn đã được xác minh**. Không nên cho client truyền categoryId tùy ý rồi tin nó đúng: có thể xóa nhầm cache hoặc bỏ sót view thật.

Nếu sản phẩm **chuyển danh mục**, phải invalidation cả **danh mục cũ và mới**; nếu SKU đổi, phải xóa **SKU cũ** và xử lý SKU mới. `@Caching` không thể suy luận những key này nếu method không cung cấp old/new state.

### Cache list là tập kết quả dẫn xuất

`categoryProducts` có thể chứa nhiều trang, sort order, locale, filter. Một key `tenant:category` đơn giản không đủ để định danh từng view. Có thể chọn:

- `allEntries=true` trên cache danh sách nếu số entry nhỏ, chấp nhận clear toàn bộ cache.
- Version/generation theo danh mục để key cũ không còn được dùng.
- Duy trì dependency index rõ ràng, có chi phí cập nhật/cleanup.
- Invalidation theo event tới những cache view liên quan, trong giới hạn consistency mong muốn.

**Không thể bảo đảm cache nhất quán chỉ bằng cách liệt kê ba `@CacheEvict` khi thực tế có ba mươi biến thể view chưa được mô hình hóa.**

## 7. Ví dụ nhiều @CachePut để làm nóng hai chỉ mục

Nếu một phương thức trả về **cùng một loại value** nhưng muốn tra theo ID **và** theo SKU, `@Caching(put=...)` có ích:

~~~java
@Caching(put = {
    @CachePut(
        cacheNames = "productById",
        key = "#result.tenantId() + ':' + #result.id()",
        unless = "#result == null"
    ),
    @CachePut(
        cacheNames = "productBySku",
        key = "#result.tenantId() + ':' + #result.sku()",
        unless = "#result == null"
    )
})
public ProductSnapshot refreshProduct(
        String tenantId, long productId) {
    return repository.loadSnapshot(tenantId, productId);
}
~~~

Giả định `ProductSnapshot` là một `record` với accessors `tenantId()`, `id()`, `sku()`; `repository.loadSnapshot` trả đối tượng mới hoặc `null`. SpEL `#result` có mặt khi cần tính key/kiểm tra `unless` sau khi method hoàn tất, theo semantics hỗ trợ của `@CachePut`.

Mỗi `@CachePut` đặt **chính result đó** vào cache chỉ định. Nếu `productBySku` được thiết kế để giữ **DTO summary khác loại**, đặt `ProductSnapshot` thẳng vào đó sẽ làm lệch contract; cần chuyển đổi value ở phương thức hoặc tách đường caching, không mong `@Caching` tự map DTO.

**Những điều không được hứa:**

- Hai lần put không nhất thiết là **một transaction all-or-nothing**.
- TTL/serializer/eviction policy có thể khác nhau giữa hai cache backend.
- Nếu lần put thứ nhất thành công và lần thứ hai lỗi, trạng thái có thể **mới ở một cache, cũ ở cache kia**.
- Nếu SKU đổi, **entry theo SKU cũ** vẫn có thể tồn tại và phải được evict riêng.
- `@CachePut` không tự cập nhật những cached list chứa sản phẩm.

Khi yêu cầu các view luôn nhìn cùng một generation, hãy cân nhắc snapshot version và con trỏ công bố/version namespace hơn là dựa vào hai put liên tiếp.

## 8. Kết hợp nhiều @Cacheable: có ích nhưng phải hiểu đường HIT

`@Caching(cacheable = {...})` có thể khai báo nhiều quy tắc cacheable cho một method, chẳng hạn những cache logic có cùng dạng result nhưng điều kiện khác nhau:

~~~java
@Caching(cacheable = {
    @Cacheable(
        cacheNames = "productShortLived",
        key = "#tenantId + ':' + #productId",
        condition = "#preferFresh"
    ),
    @Cacheable(
        cacheNames = "productStandard",
        key = "#tenantId + ':' + #productId",
        condition = "!#preferFresh"
    )
})
public ProductSnapshot findByPolicy(
        String tenantId, long productId, boolean preferFresh) {
    return repository.loadSnapshot(tenantId, productId);
}
~~~

Hai condition loại trừ nhau theo cờ `preferFresh` nên không có ý định chọn cả hai cache cùng lúc. **Ví dụ này không bảo đảm “fresh” chỉ vì cache tên `productShortLived`**; backend phải có TTL/freshness policy phù hợp, còn dữ liệu rất nhạy vẫn phải được kiểm chứng tại nguồn.

Nếu nhiều `@Cacheable` cùng đủ điều kiện, việc tra và đưa kết quả vào các cache liên quan phụ thuộc Spring cache interceptor/provider. **Không dựa vào thứ tự trong array như một thuật toán ưu tiên hoặc như một cơ chế L1 → L2**. Với nhiều backend, đường đọc đa tầng thường cần được thiết kế rõ ràng.

`sync=true` của `@Cacheable` có những hạn chế: cần provider hỗ trợ synchronized loading; cách dùng thông thường yêu cầu **một cache duy nhất**, không phối hợp với các cache operations khác và không dùng `unless` theo các giới hạn của Spring. Vì vậy không “bật sync cho cả nhóm `@Caching`” rồi tin nó sẽ tạo distributed single-flight.

## 9. Vì sao @Cacheable và @CachePut trên cùng một phương thức là bẫy?

Cách viết sau nhìn có vẻ “đọc cache rồi cập nhật cache luôn”, nhưng thường là **thiết kế không nhất quán**:

~~~java
@Caching(
    cacheable = @Cacheable(cacheNames = "productById",
                           key = "#tenantId + ':' + #id"),
    put = @CachePut(cacheNames = "productById",
                    key = "#tenantId + ':' + #id")
)
public ProductSnapshot loadAndRefresh(String tenantId, long id) {
    return repository.loadSnapshot(tenantId, id);
}
~~~

`@Cacheable` muốn **bỏ qua phương thức khi HIT**; `@CachePut` lại muốn **thực thi method để lấy kết quả mới rồi cache**. Dùng cả hai trên cùng method có thể dẫn đến semantics khó dự đoán theo các điều kiện rule và interceptor. Spring cũng khuyến nghị tránh kết hợp hai annotation này trên cùng phương thức, trừ khi condition được thiết kế để loại trừ nhau một cách có căn cứ.

Thay bằng hai use case rõ ràng:

~~~java
@Cacheable(cacheNames = "productById",
           key = "#tenantId + ':' + #id")
public ProductSnapshot find(String tenantId, long id) {
    return repository.loadSnapshot(tenantId, id);
}

@CachePut(cacheNames = "productById",
          key = "#tenantId + ':' + #id")
public ProductSnapshot forceRefresh(String tenantId, long id) {
    return repository.loadSnapshot(tenantId, id);
}
~~~

Hai method khác nhau phải được gọi **qua Spring proxy** khi áp dụng cache annotation. Nếu một method cùng bean gọi trực tiếp `this.forceRefresh(...)`, lời gọi có thể không đi qua caching advice trong proxy mode thông dụng. Đây là lý do nên tách thành các bean có trách nhiệm rõ ràng khi cần.

## 10. @Caching không xác định thứ tự ưu tiên của các thao tác

Giả sử một method có hai annotation:

~~~java
@Caching(
    put = @CachePut(cacheNames = "productById", key = "#id"),
    evict = @CacheEvict(cacheNames = "productById", key = "#id")
)
public ProductSnapshot update(long id) {
    return repository.update(id);
}
~~~

Cách này tạo **hai ý định xung đột trên cùng entry**: vừa ghi vừa xóa. Đừng dựa trên vị trí `put` trước `evict` trong annotation để khẳng định “cuối cùng luôn bị xóa” hay ngược lại.

Mô hình cache operations của Spring có thể được xử lý theo loại operation, phase và implementation/provider. **`@Caching` không phải một ngôn ngữ điều phối các bước với thứ tự được thiết kế cho ứng dụng**. Nếu thứ tự là ràng buộc đúng đắn, hãy đặt các thao tác ở ranh giới command/after-commit rõ ràng hoặc dùng một giao thức dữ liệu phù hợp.

Một pattern an toàn hơn:

- `@CachePut` với **một canonical key** khi có thể publish snapshot đúng sau nguồn commit.
- `@CacheEvict` cho **những view dẫn xuất** không thể cập nhật bằng cùng result.
- Đối với dữ liệu phải đồng thời đổi nhiều key, xem xét **generation/active pointer** hoặc bảo đảm tại nguồn thay vì kỳ vọng nhiều annotation tạo transaction.

Không suy từ thứ tự literal trong `@Caching` rằng Redis sẽ nhận một pipeline hay `MULTI/EXEC`; đó là hai tầng trừu tượng hoàn toàn khác nhau.

## 11. SpEL trong @Caching: #p0, #result, condition và unless

Các thuộc tính hay dùng:

| Thuộc tính | Được dùng cho | Ý nghĩa |
| --- | --- | --- |
| `cacheNames` / `value` | Các cache operations | Chọn cache logic |
| `key` | Cacheable/Put/Evict | SpEL xác định key |
| `keyGenerator` | Các cache operations | Sinh key khi không dùng `key` |
| `condition` | Cacheable/Put/Evict | Điều kiện có xét operation, thường trước khi gọi method |
| `unless` | Cacheable/Put | Điều kiện loại trừ cache **sau khi có kết quả** |
| `allEntries` | Evict | Xóa toàn bộ entry của cache được chỉ định |
| `beforeInvocation` | Evict | Đổi thời điểm eviction trước method |
| `sync` | Cacheable | Yêu cầu load đồng bộ theo khả năng provider |
| `cacheManager` / `cacheResolver` | Các cache operations | Chọn manager hoặc resolver phù hợp |

**`@CacheEvict` không có `unless`** như Cacheable/Put. Muốn chọn key cần xóa dựa trên result, có thể dùng `#result` trong một số ngữ cảnh eviction **sau** method (`beforeInvocation=false`); với eviction trước method, result chưa tồn tại.

~~~java
@Caching(evict = {
    @CacheEvict(
        cacheNames = "productById",
        key = "#tenantId + ':' + #id"
    ),
    @CacheEvict(
        cacheNames = "categoryProducts",
        key = "#tenantId + ':' + #result.categoryId()"
    )
})
public ProductSnapshot rename(String tenantId, long id, String name) {
    return repository.renameAndReturn(tenantId, id, name);
}
~~~

Ở đây `#result.categoryId()` chỉ có nghĩa nếu result không null và Spring evaluate SpEL sau method. Cần kiểm tra schema/return type và đảm bảo category cũ cũng được xóa khi có thể chuyển danh mục.

**`condition` và `unless` không hoán đổi tùy ý.** `unless="#result == null"` trên Cacheable/Put hoạt động theo kết quả trả về; `condition` nên dựa trên argument/metadata có sẵn trước khi method chạy. Khi không cache null, provider có thể từ chối null; cần chính sách negative caching riêng.

## 12. Xóa theo key so với allEntries: phạm vi quyết định hiệu năng và đúng đắn

Một cache kết quả danh sách thường có nhiều key mà command không thể liệt kê hết:

~~~text
categoryProducts:
    t7:books:page1:sortByPrice
    t7:books:page2:sortByPrice
    t7:books:page1:sortByName
    t8:books:page1:sortByPrice
~~~

Nếu chỉ biết `categoryId=books`, `@CacheEvict(key="#tenantId + ':' + #categoryId")` sẽ **không xóa** những key thực tế chứa page/sort. Dùng `allEntries=true` là một lựa chọn:

~~~java
@Caching(evict = {
    @CacheEvict(
        cacheNames = "productById",
        key = "#tenantId + ':' + #productId"
    ),
    @CacheEvict(
        cacheNames = "categoryProducts",
        allEntries = true
    )
})
public void changeDisplayPolicy(
        String tenantId, long productId) {
    repository.updateDisplayPolicy(tenantId, productId);
}
~~~

Nhưng `allEntries=true` xóa **toàn bộ entry trong cache `categoryProducts`**, không chỉ tenant hoặc category của lời gọi. Trên Caffeine đó là toàn bộ cache instance được chọn; với Redis, triển khai xóa cache có thể bao gồm quét/xóa nhiều Redis keys, tác động tới node, network và DB miss sau đó.

Khi cần xóa các view theo một tenant/category trong khi vẫn giữ view tenant khác, hãy cân nhắc **version namespace**, danh sách key phụ thuộc có kiểm soát, cache riêng theo phân vùng hoặc một chiến lược invalidation theo event. Không nhầm `allEntries=true` với “xóa mọi entry có prefix `tenantId`”.

Ngoài ra, khi `allEntries=true`, biểu thức `key` không phải bộ lọc theo prefix. Nên tránh cấu hình cả hai với kỳ vọng “xóa mọi key khớp key expression”.

## 13. Proxy Spring: annotation chỉ có tác dụng khi lời gọi được intercept

Spring Cache thường dùng **AOP proxy**. Đặt annotation lên method chỉ khai báo ý định; cache interceptor phải thực sự bao quanh lời gọi.

~~~mermaid
flowchart LR
    C["Controller"] --> P["Spring proxy của ProductService"]
    P --> I["Cache interceptor @Caching"]
    I --> M["ProductService target method"]
    I --> B["CacheManager / CacheResolver"]
    B --> R["Caffeine hoặc Redis"]
~~~

Trường hợp dễ bỏ sót:

~~~java
@Service
public class ProductService {
    public void updateAndInvalidate(String tenantId, long id) {
        // Lời gọi nội bộ trong cùng object:
        invalidate(tenantId, id);
    }

    @CacheEvict(
        cacheNames = "productById",
        key = "#tenantId + ':' + #id"
    )
    public void invalidate(String tenantId, long id) {
        // Không có nghiệp vụ trong body.
    }
}
~~~

Trong **proxy mode thông dụng**, `this.invalidate(...)` không đi qua proxy, do đó `@CacheEvict` có thể không chạy. Với `@Caching`, việc ghi ba annotation trên method nội bộ cũng không thay đổi ranh giới này.

Một hướng rõ ràng là đưa invalidation vào **bean khác** và inject bean đó:

~~~java
@Service
public class ProductCommandService {
    private final ProductCacheInvalidator invalidator;

    public ProductCommandService(ProductCacheInvalidator invalidator) {
        this.invalidator = invalidator;
    }

    public void updateAndInvalidate(String tenantId, long id) {
        // Minh họa: xử lý transaction/after-commit ở lớp riêng.
        invalidator.invalidateById(tenantId, id);
    }
}

@Service
public class ProductCacheInvalidator {
    @CacheEvict(cacheNames = "productById",
                key = "#tenantId + ':' + #id")
    public void invalidateById(String tenantId, long id) {
    }
}
~~~

Đoạn thứ hai minh họa **cross-bean proxy call**, chưa phải giao thức sau DB commit. Cần thiết kế thời điểm riêng để tránh invalidation sớm, và lưu ý Spring cache proxy thường hỗ trợ tốt nhất các phương thức public trên Spring-managed beans; những trường hợp private/final/method không qua proxy cần xem khả năng áp dụng tương ứng.

### @EnableCaching và cấu hình CacheManager

~~~java
@Configuration
@EnableCaching
public class CacheConfiguration {
    @Bean
    public CaffeineCacheManager caffeineCacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager(
                        "productById",
                        "productBySku",
                        "categoryProducts");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats());
        return manager;
    }
}
~~~

Ví dụ trên tạo ba cache **trong một CacheManager Caffeine của từng JVM**, không phải cache chung giữa các replica. Import và cấu hình Spring dependency được lược bớt để tập trung vào ý nghĩa. Với `@Caching`, mọi cache name phải được manager/resolver cấu hình nhận diện; sai tên có thể gây lỗi hoặc tạo cache khác ngoài ý định tùy manager.

## 14. Gắn @Transactional không tự làm @Caching chạy sau commit

Giả sử:

~~~java
@Transactional
@Caching(evict = {
    @CacheEvict(cacheNames = "productById",
                key = "#tenantId + ':' + #id"),
    @CacheEvict(cacheNames = "categoryProducts",
                allEntries = true)
})
public void update(String tenantId, long id, String name) {
    repository.updateName(tenantId, id, name);
}
~~~

Mặc dù `@CacheEvict` mặc định chạy sau khi **method body** hoàn tất, điều đó **không nhất thiết** đồng nghĩa nó chạy sau khi transaction ở database đã commit. Thứ tự proxy advice và các thành phần transaction-aware quyết định ranh giới thực tế. Nếu Redis được xóa khi transaction còn chưa commit, request khác có thể MISS rồi nạp **phiên bản cũ** từ nguồn.

~~~mermaid
sequenceDiagram
    participant A as Writer / Transaction
    participant DB as Database
    participant R as Cache
    participant B as Reader
    A->>DB: UPDATE v8 (chưa COMMIT)
    A->>R: EVICT K quá sớm
    B->>R: GET K -> MISS
    B->>DB: SELECT K -> v7
    DB-->>B: v7
    B->>R: PUT K=v7
    A->>DB: COMMIT v8
    Note over R: Cache còn v7 sau COMMIT
~~~

Giữ ý nghĩa `@Caching` chỉ ở **khai báo tập key cần xóa**, còn thời điểm cần được nối với **transaction commit thật**.

## 15. Mẫu after-commit: sự kiện gọi một bean @Caching riêng

Để tăng tính rõ ràng, có thể publish một domain event trong transaction và **chỉ gọi cache invalidator sau commit**. Ví dụ minh họa một lệnh đổi tên sản phẩm **không thay SKU hoặc danh mục**:

~~~java
public record ProductRenamed(
        String tenantId,
        long productId,
        String sku,
        String categoryId) {}
~~~

~~~java
@Service
public class ProductCacheInvalidator {
    @Caching(evict = {
        @CacheEvict(
            cacheNames = "productById",
            key = "#event.tenantId() + ':' + #event.productId()"),
        @CacheEvict(
            cacheNames = "productBySku",
            key = "#event.tenantId() + ':' + #event.sku()"),
        @CacheEvict(
            cacheNames = "categoryProducts",
            key = "#event.tenantId() + ':' + #event.categoryId()")
    })
    public void invalidate(ProductRenamed event) {
        // Cache interceptor xử lý các eviction.
    }
}
~~~

~~~java
@Component
public class ProductCacheEvents {
    private final ProductCacheInvalidator invalidator;

    public ProductCacheEvents(ProductCacheInvalidator invalidator) {
        this.invalidator = invalidator;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void afterCommit(ProductRenamed event) {
        // Gọi qua Spring bean khác để cache proxy được áp dụng.
        invalidator.invalidate(event);
    }
}
~~~

Dịch vụ command dùng `@Transactional`, gọi nguồn, xác minh old/new metadata, rồi publish `ProductRenamed` trong transaction. Listener AFTER_COMMIT giúp không invalidation vì **một transaction chưa commit**.

**Nhưng đây chưa là giao nhận event bền vững.** Nếu ứng dụng chết ngay sau DB commit hoặc listener gọi Redis gặp lỗi, event trong process có thể mất; lần đọc sau vẫn có thể thấy cache cũ. Với hợp đồng nghiêm ngặt, dùng **transactional outbox**, consumer idempotent, retry có kiểm soát, reconciliation hoặc version/generation.

Sau commit cũng chưa chặn một **loader v7 đã đọc nguồn trước commit, bị pause rồi PUT v7 sau eviction**. Khi độ mới phải được bảo đảm, cần version-aware conditional publish/fencing tại nơi ghi cache hoặc đọc lại nguồn có thẩm quyền.

## 16. Transaction-aware CacheManager: giúp đúng thời điểm, không tạo distributed transaction

Một số cache provider hoặc wrapper Spring như **`TransactionAwareCacheManagerProxy`** có thể trì hoãn những thao tác cache nhất định như put/evict/clear để thực hiện sau khi transaction Spring thành công, theo semantics của API và backend.

Giải pháp này có ích nếu code muốn giữ annotation ngay trên command method, nhưng cần hiểu giới hạn:

- Không biến database và Redis/Caffeine thành một **atomic two-phase commit**.
- Khi DB commit rồi process crash trước khi cache mutation hoàn tất, vẫn có cửa sổ không đồng bộ.
- Nếu có nhiều cache, operation đầu có thể thành công, operation sau lỗi; không có rollback liên-cache tự động.
- Không thể suy từ một `@Transactional` hiện diện trong code rằng tất cả cache managers đều transaction-aware.
- `beforeInvocation=true` có ý nghĩa eviction trước method và không phù hợp nếu chỉ được xóa sau commit.
- Đường đọc từ cache vẫn có thể phục vụ bản cũ trong khoảng commit → invalidation; cần ngân sách độ mới và metric.

**Chọn after-commit event hoặc transaction-aware cache manager theo hạ tầng và bảo đảm cần đạt**, sau đó kiểm thử rollback, crash sau commit, mạng Redis lỗi và race loader. Với dữ liệu tài chính/quyền truy cập, **nguồn có thẩm quyền** mới là nơi giữ bất biến.

## 17. Nhiều CacheManager: @Caching không tự nối Caffeine L1 với Redis L2

Một dịch vụ đa replica có thể có:

~~~mermaid
flowchart TD
    U["Request"] --> A["Caffeine L1 trong JVM A"]
    U --> B["Caffeine L1 trong JVM B"]
    A -->|"MISS, nếu adapter có hỗ trợ"| R[("Redis L2 dùng chung")]
    B -->|"MISS, nếu adapter có hỗ trợ"| R
    R -->|"MISS"| DB[("Nguồn dữ liệu chuẩn")]
~~~

Giả sử Spring cấu hình `CaffeineCacheManager` và `RedisCacheManager` cùng lúc. `@Caching(evict={@CacheEvict(cacheNames="productById",...), ...})` **không có nghĩa** Spring sẽ tự evict cả Caffeine lẫn Redis nếu chúng có cùng tên cache.

Phụ thuộc cách Spring chọn `CacheManager`/`CacheResolver` cho operation:

- Một `CacheManager` trả cache logic tương ứng với tên.
- `CompositeCacheManager` thường thử các manager **theo thứ tự để tìm cache có tên**, không tự tạo **read L1 → read L2 → promote L1**, cũng không phát eviction tới tất cả manager có tên giống nhau.
- `@CacheConfig(cacheManager=...)` hoặc thuộc tính trên annotation có thể chọn manager; nhưng vẫn phải thiết kế cách tương tác các tiers.
- Một adapter `Cache` tùy chỉnh hoặc library được kiểm chứng mới có thể thực hiện hợp đồng hai tầng, bao gồm get/put/evict/clear.

Nếu dùng **Caffeine L1 trên mỗi JVM**, evict trên JVM A **không tự xóa L1 của JVM B**. Redis L2 dùng chung có thể nhận DEL, nhưng B vẫn HIT local cho đến TTL/invalidation/event/version check. Đây là ranh giới chính khi dùng `@Caching` với cache phân tán.

## 18. TTL, eviction và invalidation không được @Caching tự thiết lập

`@Caching` mô tả operations, **không định nghĩa TTL Redis/Caffeine** cho từng entry. TTL được quyết định bởi backend và cấu hình cache cụ thể:

~~~yaml
# Hợp đồng thiết kế minh họa, không phải cấu hình Spring chạy trực tiếp.
productById:
  backend: caffeine-local
  capacity: 20000-entries-per-jvm
  ttl: 30-seconds
productBySku:
  backend: redis-shared
  ttl: 2-minutes
categoryProducts:
  backend: redis-shared
  ttl: 45-seconds
~~~

Nếu cache layer thứ nhất giữ value 30 giây, thứ hai giữ 2 phút, một value **đã stale trong Redis** có thể được promote lên Caffeine tại lúc L1 MISS. L1 TTL 30 giây **không phải bằng chứng** dữ liệu lệch source tối đa 30 giây.

Các yếu tố cần thiết kế cùng `@Caching`:

1. **Cache key** đủ tenant, locale, schema/permission dimensions khi ảnh hưởng kết quả.
2. **TTL và refresh** theo ngân sách độ mới, không chỉ thời gian muốn tăng hit rate.
3. **Capacity** với `maximumSize`/`maximumWeight` Caffeine hoặc Redis maxmemory/eviction phù hợp.
4. **Invalidation graph**: ID, SKU, danh mục, tìm kiếm, summary/detailed view.
5. **Version/conditional publish** để loader cũ không ghi v7 sau update v8 và evict.
6. **Đường lỗi**: Redis timeout hoặc Caffeine L1 không có entry không giống NOT_FOUND.
7. **Replication/failover**: Redis primary mới có thể thiếu một write đã ACK nếu replication bất đồng bộ.

`@Caching(evict={...})` có thể giúp diễn đạt **những key đã biết cần loại**, nhưng không thay các cơ chế trên.

## 19. Partial failure: ba eviction không là all-or-nothing

Giả sử ba cache operations trong cùng một `@Caching`:

~~~text
1. EVICT productById:tenant:t7:id:42       -> OK
2. EVICT productBySku:tenant:t7:sku:P42     -> lỗi Redis timeout
3. EVICT categoryProducts:tenant:t7:books   -> chưa chắc đã được gọi
~~~

Kết quả quan sát có thể là:

- Query theo ID MISS rồi nạp version 8.
- Query theo SKU vẫn HIT version 7.
- Query danh mục có thể ở version 7 hoặc chưa rõ.
- Transaction DB có thể đã commit version 8 từ trước.

Không có cam kết rằng Spring sẽ tự **rollback eviction 1** vì eviction 2 lỗi. Cũng không được tự giả định thứ tự của các thao tác như thứ tự trong mảng annotation.

### Retry phải có ngữ nghĩa

- Retry `EVICT` có thể hữu ích trong eventual consistency, nhưng nếu cache key được nạp bản mới vào giữa hai lần retry, eviction lặp có thể xóa bản mới và gây tải nguồn.
- Với `PUT`, retry một snapshot **cũ** có thể ghi đè phiên bản mới hơn.
- Với kết quả tìm kiếm, bulk clear có thể tạo **cache miss avalanche**.
- Nếu provider trả lỗi nhưng cache entry thực tế đã bị xóa, ứng dụng cần khả năng reconcile thay vì tự động coi cả batch chưa chạy.

Giải pháp mạnh hơn thường gồm **event idempotent có source version**, consumer theo dõi các view đã được xử lý, retry có backoff và kiểm chứng stale-read. Nếu nhiều entry cần xuất hiện đồng thời như một snapshot, dùng **generation + atomic publish pointer** ở nơi có thẩm quyền thích hợp, không chỉ `@Caching`.

## 20. Cache stampede và sync=true: nhiều annotation không phải chống nạp trùng toàn cụm

Một hot key hết TTL đúng lúc 100 request cùng tới. Với Caffeine:

~~~java
@Cacheable(
    cacheNames = "productById",
    key = "#tenantId + ':' + #productId",
    sync = true
)
public ProductSnapshot loadProduct(
        String tenantId, long productId) {
    return repository.loadSnapshot(tenantId, productId);
}
~~~

`sync=true` yêu cầu provider đồng bộ việc load cùng key theo khả năng của backend, thường hữu ích trong **một cache instance** Caffeine. Nó **không có nghĩa** các JVM khác cũng phối hợp một loader chung.

Với `@Caching` có nhiều `@Cacheable`, `sync=true` có **hạn chế về số cache và số operations**; không coi nó là một cơ chế tự gom tất cả rule vào một distributed lock. Cũng không dùng `@Caching(put=...)` để thay single-flight: nhiều PUT song song có thể cùng gọi DB rồi ghi cùng key.

Các cách bảo vệ bổ sung:

- Caffeine local atomic loading/gom caller cùng key trong từng JVM.
- Redis shared cache để giảm số miss từ nguồn giữa các JVM.
- Distributed per-key coordination khi đo được duplicate loads lớn, có lease timeout, token-safe release và kiểm soát stale writer.
- TTL jitter để tránh nhiều key hết hạn đồng loạt, không thay single-flight trên một key.
- Rate limiter/bulkhead bảo vệ database khi Redis outage hoặc miss avalanche.

**Mục tiêu là giảm source load và p99 thực sự**, không phải chỉ giảm số annotation hoặc tạo một lock toàn cục khiến key khác nhau bị tuần tự hóa.

## 21. Negative caching và null: nhiều thao tác không sửa được semantics sai

Khi repository không tìm thấy sản phẩm, ứng dụng có thể trả `null`, `Optional.empty()` hoặc một đối tượng kết quả rõ trạng thái. Mỗi cách cần thống nhất với cache provider:

~~~java
@Cacheable(
    cacheNames = "productById",
    key = "#tenantId + ':' + #productId",
    unless = "#result == null"
)
public ProductSnapshot findById(String tenantId, long productId) {
    return repository.loadSnapshot(tenantId, productId);
}
~~~

Trong ví dụ trên, `unless` loại trừ cache nếu method thực sự trả `null`. Nó **không có nghĩa** tất cả cache managers đều có cách lưu null giống nhau; Spring có thể hỗ trợ một placeholder null tùy manager, còn Caffeine không giữ null value theo cache API thông thường.

Nếu ứng dụng cần **negative caching** chống cache penetration, hãy biểu diễn `FOUND` và `NOT_FOUND` một cách có chủ đích, thay vì ghi một chuỗi `"null"` không thể phân biệt:

~~~java
public sealed interface ProductLookup {
    record Found(ProductSnapshot value) implements ProductLookup {}
    record NotFound() implements ProductLookup {}
}
~~~

Khi cache kết quả âm:

- TTL âm nên **ngắn, hữu hạn**, phù hợp tần suất tạo bản ghi mới.
- Key phải chứa tenant/permission dimensions đúng để không cache “không có quyền” như “không tồn tại” chung cho mọi caller.
- Khi tạo mới sản phẩm, `@Caching(evict=...)` phải xóa được entry âm tại Redis và những L1 liên quan.
- **Timeout, DB error hoặc HTTP 503 không được biến thành NotFound** rồi đưa vào cache.
- Các cache khác nhau có thể cần TTL khác nhau; `@Caching` không tự đặt TTL cho âm/dương.

Một ví dụ bất nhất: `productById` đang cache `NotFound`, `productBySku` đã có `Found(v8)`. Nếu code chỉ dùng `@CachePut` cho bySku và quên byId, hai đường truy cập có thể trả HTTP khác nhau. Chọn **đồ thị invalidation** chứ không chỉ chú trọng annotation cho đường đọc nhiều nhất.

## 22. @CacheConfig, KeyGenerator, CacheResolver khác @Caching ở đâu?

Dễ nhầm bốn công cụ Spring Cache:

| Công cụ | Trách nhiệm | Không tự làm |
| --- | --- | --- |
| `@Caching` | Gom nhiều `@Cacheable`/`@CachePut`/`@CacheEvict` trên cùng method | Transaction nguyên tử, pipeline, cross-JVM event |
| `@CacheConfig` | Cung cấp default như tên cache, manager, key generator ở cấp class | Tự thực thi get/put/evict |
| `KeyGenerator` | Sinh key theo target/method/args khi operation không đặt `key` | Tìm các derived keys cũ cần xóa |
| `CacheResolver` | Chọn tập cache logic cho một operation theo context | Biến nhiều operation thành Redis MULTI/EXEC |
| `CacheManager` | Cung cấp cache instance/backend theo tên | Tự hiểu quan hệ giữa ID, SKU, danh mục |

Ví dụ dùng default cấp class:

~~~java
@Service
@CacheConfig(cacheNames = "productById")
public class ProductQueryService {
    @Cacheable(key = "#tenantId + ':' + #productId")
    public ProductSnapshot find(String tenantId, long productId) {
        return repository.loadSnapshot(tenantId, productId);
    }
}
~~~

`@CacheConfig` không thay thế `@Caching`: cái đầu chia sẻ cấu hình chung, cái sau **nêu nhiều thao tác**. Nếu hai cache names có **key contracts khác nhau**, viết mỗi operation rõ ràng vẫn dễ review hơn một KeyGenerator phức tạp ẩn logic.

### Giữ key version hóa khi API/schema đổi

~~~text
productById:
    product:v3:tenant:t7:id:42

productBySku:
    product:v3:tenant:t7:sku:P-42

categoryProducts:
    list:v4:tenant:t7:category:books:page:1:sort:price
~~~

Một KeyGenerator duy nhất phải tương thích cả đường đọc và invalidation. Đừng đổi scheme/serializer trong một deploy rồi mong evict key v3 tự xóa v2; cần **versioned namespace**, dual-read/cleanup theo TTL hoặc kế hoạch migration.

## 23. Chi phí của nhiều thao tác: @Caching không phải một lần gọi mạng

Giả sử mỗi lần đổi tên sản phẩm, `@Caching` phát **ba Redis DEL** cho ba cache key riêng biệt. Với **2.000 updates/giây**, số thao tác cache lý tưởng đã là:

\[
2{,}000\ \mathrm{updates/s}\times3\ \mathrm{evictions/update}
=6{,}000\ \mathrm{evictions/s}.
\]

Đây chỉ là số lệnh logic giả định, chưa tính retry, đọc lại sau MISS, các derived lists theo page, Redis Cluster routing và traffic invalidation tới Caffeine L1. Thêm cache khác có thể khiến số thao tác tăng tuyến tính hoặc nhanh hơn theo số key liên quan.

Bảng đánh đổi:

| Cách làm | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| Evict ba key cụ thể | Ít tác động key không liên quan | Phải biết đúng ba key, stale nếu thiếu dependency |
| Evict allEntries danh sách | Dễ bảo đảm danh sách không còn entry cũ trong cache được chọn | Cache miss avalanche, xóa nhiều tenant, tăng Redis/DB QPS |
| Publish một generation mới | Các reader chuyển namespace theo version | Cần thiết kế pointer/version, cleanup và migration |
| Ghi cùng result vào hai cache | Làm ấm hai đường tra cứu | Put lỗi một phần, value type/schema cần giống nhau |
| Event invalidation đến mọi JVM | Giảm stale L1 | Delivery, ordering, retry, lag và fanout |
| TTL ngắn, ít event | Giảm vận hành messaging | Stale window, miss/load nguồn tăng |
| Adapter Caffeine L1 + Redis L2 | Giảm Redis round trip trên hot set | Heap/GC mỗi JVM, invalidation đa tầng |

**Không có khái niệm “`@Caching` tốn đúng một round trip”**. Backend có thể tối ưu một số tác vụ nội bộ, nhưng annotation không cam kết Redis pipelining, multi-key atomicity hay batch theo hash slot. Redis Cluster còn có ràng buộc key collocation cho lệnh multi-key/script; cố ép toàn bộ cache keys vào một hash tag để dễ batch có thể tạo **hot slot**.

Nếu workload thiên về write, xóa cả bộ kết quả tìm kiếm sau mỗi update có thể tốn nhiều hơn lợi ích cache mang lại. Đặt cache gần use case có tính tái sử dụng cao, và đo chi phí từ **API end-to-end** chứ không chỉ thời gian cache interceptor.

## 24. Theo dõi hiệu quả và tính đúng đắn của @Caching

| Chỉ số | Phân đoạn theo | Câu hỏi cần trả lời |
| --- | --- | --- |
| Cache hit/miss | Cache name, endpoint, instance | Có tránh source load thật không? |
| Cache put/evict/clear | Cache name và operation type | Một update tạo bao nhiêu thay đổi cache? |
| Cache operation errors | Provider, failure class | Có partial updates hay silent cache failure? |
| Invalidation lag | Source commit → tất cả view không stale | Dữ liệu cũ còn bao lâu? |
| Version mismatch | ID vs SKU vs category, L1 vs L2 | Cùng entity có trả khác version không? |
| Redis QPS/latency | Node/command, Cluster slot khi có | Fanout có tạo hot shard không? |
| Caffeine heap/eviction | JVM, cache name | Cache local có gây GC và memory pressure? |
| Source QPS | Loại key, endpoint, tenant class | `allEntries` có gây thác MISS không? |
| API p95/p99 và error rate | Request type, version, rollout | Có nhanh hơn mà vẫn đúng không? |
| Retry/outbox backlog | Event, consumer, age | Invalidation nào đang chưa tới? |

Ví dụ một dashboard có hit rate `productById` 95% nhưng `productBySku` thường stale hơn 30 giây. Hit rate đẹp **không chứng minh correctness**. Cần cùng theo dõi `sourceVersion` và chênh lệch các view.

**Không gắn raw product ID, user ID hoặc token làm label cho từng key**: cardinality lớn và nguy cơ lộ dữ liệu. Dùng sampling/trace có kiểm soát và metric theo nhóm cache/endpoint, version bucket, tenant class.

### Lỗi cache nên được đối xử thế nào?

Spring cung cấp `CacheErrorHandler` để can thiệp lỗi get/put/evict/clear theo thiết kế của provider và cấu hình. Có thể chọn fallback cho một số **read cache failure** nếu nguồn còn khả dụng, nhưng đừng nuốt mọi lỗi eviction sau commit rồi trả “hệ thống đã nhất quán” nếu nghiệp vụ yêu cầu xóa đúng hạn.

Khi Redis không sẵn sàng, mọi request MISS đi thẳng DB có thể gây quá tải. Dùng rate limiter/bulkhead, timeout, circuit breaker và backoff; phân biệt **cache error** với **cache miss** và `NOT_FOUND`.

## 25. Bộ kiểm thử tái hiện các lỗi thường gặp

### A. Ba key được evict đúng sau update

1. Tạo dữ liệu gốc v7, nạp `productById`, `productBySku`, `categoryProducts`.
2. Gọi method annotated `@Caching(evict=...)` qua Spring-managed proxy.
3. Đọc lại cả ba đường tra cứu và xác minh thấy v8 sau khi nguồn commit và invalidation.
4. Thêm assertion về **số lần source loader được gọi**, không chỉ kiểm tra output cuối.
5. Dùng key tenant khác để xác minh không evict nhầm nếu policy theo key.

### B. Sai SpEL key hoặc tham số thiếu metadata

1. Đường đọc dùng `tenantId:id`, eviction cố tình dùng chỉ `id`.
2. Kiểm tra eviction không xóa entry đọc; ghi nhận stale.
3. Chuẩn hóa key expressions hoặc KeyGenerator, build với metadata tham số như production.
4. Với SpEL `#result`, thử method trả null và method ném exception; không tạo key invalid ngẫu nhiên.

### C. Self-invocation bỏ qua cache interceptor

1. Một bean gọi trực tiếp method `@Caching` của chính nó.
2. Quan sát backend không được gọi như mong đợi trong proxy mode.
3. Chuyển sang cross-bean public method được proxy quản lý.
4. Kiểm tra số evict/put/loader và hành vi thực tế.

### D. Transaction rollback và after-commit

1. Gọi command sửa dữ liệu, cố tình ném exception trước COMMIT.
2. Với thiết kế after-commit, xác minh không phát invalidation do transaction rollback.
3. Gọi command commit thành công, quan sát event/eviction sau commit.
4. Giả lập crash giữa DB commit và event delivery; xác minh outbox/reconciliation nếu hợp đồng yêu cầu.
5. Xác minh không có loader cũ SET lại v7 sau eviction bằng version-aware publish nếu đã triển khai.

### E. Partial error khi evict nhiều cache

1. Dùng CacheManager/Cache decorator test có thể ném exception ở một cache.
2. Cho các thao tác khác chạy theo semantics thực tế của provider.
3. Không giả định toàn nhóm rollback; kiểm tra trạng thái từng cache.
4. Thử retry idempotent/event version và phục hồi một cache chưa xóa.
5. Xác minh lỗi không âm thầm biến thành NOT_FOUND.

### F. Caffeine JVM A và JVM B

1. Khởi động hai JVM có cùng Caffeine cache name và dữ liệu v7.
2. Cho A thực hiện `@Caching(evict=...)`.
3. Xác minh B vẫn có thể HIT L1 v7 khi không có fanout/version policy.
4. Thêm Redis shared L2 và invalidation đa instance; đo hội tụ.
5. Giả lập B offline lúc event gửi, rồi quay lại; kiểm tra TTL hoặc reconciliation.

### G. Stampede và hỗn hợp Cacheable/Put

1. Cho 100 request cùng MISS một key trên một JVM.
2. So `@Cacheable(sync=true)` trên một cache hỗ trợ với code tự `get→load→put`.
3. Lặp trên nhiều JVM; xác minh `sync=true` không tạo shared distributed lock.
4. Thử `@Caching(cacheable + put)` trên cùng key trong môi trường test và quan sát semantics, sau đó thay bằng hai method tách rõ.

### H. allEntries và Redis outage

1. Warm 10.000 entry trên nhiều tenant.
2. Chạy `@Caching(evict={..., @CacheEvict(allEntries=true)})` với traffic thực tế.
3. Đo Redis DEL/SCAN (tùy provider), hit-rate collapse, nguồn QPS và p99.
4. Cố tình làm Redis timeout; kiểm tra khả năng phục hồi, retry/backoff và outbox backlog.
5. So với versioned namespace hoặc key-specific invalidation.

Các bài test không nên chỉ dùng `@SpringBootTest` với một JVM và in-memory cache rồi tuyên bố đã chứng minh tính nhất quán toàn cụm. Cần tích hợp backend, network/failure injection và cơ chế barrier/hook để tái hiện race.

## 26. Case study: sản phẩm đổi SKU và chuyển danh mục

Một API thương mại có ba đường đọc:

~~~text
GET /products/id/42            -> productById[t7:42]
GET /products/sku/P-42          -> productBySku[t7:P-42]
GET /categories/books/products  -> categoryProducts[t7:books]
~~~

Sản phẩm 42 ban đầu có `sku=P-42`, `category=books`, `version=7`. Trong một transaction, service đổi thành `sku=P-42-B`, `category=office`, `version=8`.

Nếu chỉ `@CachePut(productById)` theo ID, API theo SKU cũ vẫn có thể trả v7; `books` vẫn liệt kê sản phẩm đã chuyển đi; `office` chưa có sản phẩm mới. Đây là **sai nhất quán giữa nhiều biểu diễn**, không đơn thuần là lỗi cache expiry.

Một event after-commit nên chứa **old và new identifiers**, không chỉ đối tượng sau update:

~~~java
public record ProductMoved(
        String tenantId,
        long productId,
        String oldSku,
        String newSku,
        String oldCategory,
        String newCategory,
        long sourceVersion) {}
~~~

Bean invalidation riêng:

~~~java
@Service
public class ProductMoveCacheInvalidator {
    @Caching(evict = {
        @CacheEvict(cacheNames = "productById",
                    key = "#p0.tenantId() + ':' + #p0.productId()"),
        @CacheEvict(cacheNames = "productBySku",
                    key = "#p0.tenantId() + ':' + #p0.oldSku()"),
        @CacheEvict(cacheNames = "productBySku",
                    key = "#p0.tenantId() + ':' + #p0.newSku()"),
        @CacheEvict(cacheNames = "categoryProducts",
                    key = "#p0.tenantId() + ':' + #p0.oldCategory()"),
        @CacheEvict(cacheNames = "categoryProducts",
                    key = "#p0.tenantId() + ':' + #p0.newCategory()")
    })
    public void invalidate(ProductMoved event) {
    }
}
~~~

Ở ví dụ này, giả định `categoryProducts` dùng key `tenant:category`. Nếu cache thật dùng **page/sort/filter**, phải thay các eviction đó bằng kế hoạch cho toàn bộ derived views, chẳng hạn generation per category hoặc một cache namespace có thể invalidation chính xác; đoạn code sẽ không tự xóa các biến thể page.

**Quy trình đáng tin cậy hơn:**

1. DB transaction đọc trạng thái trước và cập nhật sản phẩm v8 với ràng buộc đúng, giữ được `oldSku/oldCategory`.
2. Ghi event/outbox trong **cùng transaction nguồn** để không mất ý định invalidation khi ứng dụng crash.
3. Sau commit, consumer lấy event, gọi bean có `@Caching` qua proxy, có retry và metric.
4. Đường đọc nạp snapshot có `sourceVersion`; stale loader v7 không được publish đè v8 nếu hợp đồng yêu cầu.
5. L1 Caffeine trên nhiều JVM nhận invalidation hoặc dùng version/TTL dự phòng.
6. Kiểm thử hai request đồng thời: một đọc theo SKU cũ, một cập nhật danh mục, một loader bị pause.
7. Khi xử lý thành công, đo độ trễ hội tụ giữa ID, SKU và danh mục, không chỉ ACK từ Redis.

Mô hình này dùng `@Caching` để **mô tả các thao tác cache đã biết**. Transaction nguồn, outbox, versioning và multi-JVM delivery cung cấp các bảo đảm còn thiếu.

## 27. Checklist trước khi đưa @Caching vào production

~~~yaml
# Bản mô tả kiến trúc, không phải cấu hình Spring Boot có thể chạy trực tiếp.
service: DATA_CACHING
framework: spring-cache
operation:
  annotation: Caching
  uses: [Cacheable, CachePut, CacheEvict]
  cacheNames:
    - productById
    - productBySku
    - categoryProducts
keyContract:
  tenantAware: true
  versionedWhenSchemaChanges: true
  readWriteEvictExpressionsConsistent: true
lifecycle:
  ttl: defined-per-cache-provider
  eviction: bounded-by-capacity
  invalidation: after-source-commit
  negativeCaching: explicit-state-and-short-ttl
consistency:
  cacheGroupAtomicity: not-guaranteed
  sourceTransaction: authoritative
  lateLoader: version-aware-when-needed
  multiJVM: explicit-invalidation-or-freshness-policy
resilience:
  partialEviction: observable-and-retryable
  redisOutage: bounded-fallback
  stampede: single-flight-and-source-budget
observe:
  - cache-hit-miss
  - cache-evict-put-errors
  - invalidation-lag
  - source-version-mismatch
  - redis-qps-and-api-p99
  - jvm-heap-and-eviction
~~~

Cần trả lời được:

1. **Tại sao một method cần nhiều operations?** Những view nào thật sự phụ thuộc cùng thay đổi?
2. **Có thể dùng một annotation với nhiều cacheNames không?** Các cache có cùng key và policy?
3. **SpEL key của READ/PUT/EVICT đã khớp tuyệt đối chưa?** Có tenant, locale, version/schema?
4. **`#result` có được dùng đúng phase không?** Nếu null/exception hoặc `beforeInvocation=true` thì sao?
5. **Có kết hợp `@Cacheable` và `@CachePut` xung đột không?** Có nên tách method?
6. **Method có được gọi qua Spring proxy không?** Có self-invocation hoặc bean ngoài Spring context?
7. **Cache operation chạy sau DB commit thật chưa?** Có transaction-aware cache manager/after-commit/outbox?
8. **Nếu xóa/put một phần thất bại?** Có retry, idempotency, metric và version fencing?
9. **Có cache list/derived key chưa liệt kê?** Dùng allEntries có xóa quá rộng và tạo miss avalanche?
10. **Có Caffeine trên nhiều JVM và Redis shared không?** Ai đồng bộ L1 A/B/C?
11. **TTL/eviction/negative caching** có được định nghĩa tại từng backend không?
12. **Có bảo vệ DB khỏi stampede khi nhiều key cùng MISS hoặc Redis outage không?**
13. **Cache entry cũ có thể được loader bị pause ghi lại sau invalidation không?** Có sourceVersion/generation?
14. **Đã đo p95/p99, source QPS, stale-read rate và invalidation lag chưa?** Có trước/sau để so?

## 28. Câu hỏi tự kiểm tra

1. `@Caching` giải quyết bài toán gì mà một `@CacheEvict` đơn lẻ với một key không đủ?
2. So `@Cacheable`, `@CachePut`, `@CacheEvict` về thời điểm method chạy và hiệu ứng cache.
3. Khi nào một `@CacheEvict(cacheNames={...}, key=...)` đủ thay `@Caching(evict={...})`?
4. Vì sao `@Caching` không tương đương Redis `MULTI/EXEC` hay pipelining?
5. Một sản phẩm có ID, SKU và danh mục, đổi SKU thì cần invalidation key **cũ hay mới**?
6. `#result` có thể dùng ở đâu, và `condition` khác `unless` như thế nào?
7. Vì sao kết hợp `@Cacheable` và `@CachePut` trên cùng method dễ tạo semantics khó hiểu?
8. `allEntries=true` có xóa theo tenant/key prefix không? Rủi ro khi xóa một cache danh sách lớn?
9. Trong proxy mode, vì sao `this.invalidate()` có thể không chạy caching advice?
10. `@Transactional` cùng method với `@Caching` đã chứng minh eviction sau commit chưa?
11. Event AFTER_COMMIT và transactional outbox khác nhau ở độ tin cậy thế nào?
12. Hai `@CachePut` cùng result có được bảo đảm all-or-nothing nếu Redis lỗi không?
13. Khi Caffeine L1 ở nhiều JVM, Redis DEL có làm JVM khác mất entry local ngay không?
14. `@Cacheable(sync=true)` có tạo distributed single-flight toàn cụm không?
15. Vì sao TTL L1 30 giây không đủ bảo đảm source data không cũ quá 30 giây?
16. Nếu một source timeout, có nên cache null/NOT_FOUND để tránh request sau gọi lại không?
17. Thiết kế một bài test rollback DB nhưng cache vẫn bị xóa sớm và cách sửa.
18. Với 2.000 updates/s và 3 evictions/update, QPS lý tưởng của thao tác invalidation là bao nhiêu?
19. Nếu SKU cũ còn HIT v7 trong khi ID trả v8, những chỉ số nào giúp phát hiện?
20. Vì sao một cache annotation đúng cú pháp chưa chắc được áp dụng ở production?

## 29. Kết luận: gom khai báo, không gom bảo đảm

**`@Caching` giúp nhóm nhiều thao tác `@Cacheable`, `@CachePut` và `@CacheEvict` trên một method để mô tả rõ các cache view cần đọc, ghi hoặc xóa.** Nó rất hữu ích khi cùng một thay đổi ảnh hưởng các key theo ID, SKU, danh mục hoặc các representation khác.

Nhưng một nhóm annotation **không phải transaction**: các thao tác không mặc nhiên atomic, không có thứ tự nghiệp vụ được bảo đảm bởi thứ tự trong mảng, và không tự xóa mọi Caffeine L1 trên nhiều JVM. SpEL key phải nhất quán, lời gọi phải đi qua Spring proxy, transaction nguồn phải commit trước invalidation và các loader đến muộn vẫn cần kiểm soát version nếu dữ liệu nhạy độ mới.

Trong **DATA_CACHING**, hãy dùng `@Caching` để khai báo một **đồ thị invalidation/refresh đã được hiểu rõ**, kết hợp TTL, capacity eviction, single-flight, Redis/Caffeine backend và đo độ trễ, source QPS, stale-read. Khi cần đảm bảo nhất quán mạnh, đặt bất biến tại nguồn có thẩm quyền và triển khai after-commit/outbox/generation theo yêu cầu.

**Thành công không phải là viết ít annotation hơn, mà là mọi đường đọc liên quan hội tụ về dữ liệu đúng trong thời hạn được chấp nhận và hệ thống chứng minh được điều đó qua kiểm thử cùng số liệu vận hành.**
