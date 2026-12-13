# Kiểm thử cache và giới hạn của mock không lưu trạng thái

## 1. Bài toán: cache giúp giảm truy vấn nhưng tạo thêm trạng thái

Trong ứng dụng Java, một service có thể đọc dữ liệu sản phẩm từ repository hoặc API bên ngoài rồi lưu kết quả vào **cache** để phục vụ những lần gọi tiếp theo. Cách tổ chức quen thuộc là **cache-aside**:

~~~text
                       ProductService thật
                              |
                              v
                       Cache.get(key)
                         /        \
                     HIT          MISS
                      |             |
                      v             v
                Trả dữ liệu     Store.findById(key)
                                    |
                             Tìm thấy dữ liệu?
                              /           \
                            Có            Không
                             |              |
                       Cache.put(key)    Báo không tìm thấy
                             |
                         Trả dữ liệu
~~~

Khi một sản phẩm được cập nhật, service có thể **xóa entry cache** để lần đọc sau lấy dữ liệu mới từ nguồn:

~~~text
Store.save(product mới) thành công
               |
               v
         Cache.evict(key)
               |
               v
       Lần đọc sau: cache miss
~~~

Với Mockito, ta dễ viết `when(cache.get("P-1")).thenReturn(...)` rồi `verify(cache).put(...)`. Tuy nhiên, một **mock thông thường không tự có bộ nhớ cache**: việc gọi `put` trên mock không làm `get` tự trả dữ liệu vừa lưu, và `evict` không tự xóa một giá trị stub trước đó.

Đó là ranh giới học thuật quan trọng của chương **Phụ thuộc bên ngoài**: unit test với mock rất tốt để kiểm tra **quyết định và tương tác** của service, còn test về **trạng thái cache, TTL, eviction, đồng thời và nhất quán phân tán** cần những kỹ thuật và cấp độ kiểm thử khác.

Mục tiêu của bài:

- Kiểm thử riêng nhánh **cache hit**, **cache miss**, **không tìm thấy dữ liệu** và **xóa cache sau cập nhật**.
- Hiểu tại sao `verify(cache).put(...)` không chứng minh lần đọc sau sẽ là cache hit.
- Phân biệt **mock/stub không lưu trạng thái** với một **fake cache có state trong bộ nhớ**.
- Dùng `ArgumentCaptor` hoặc `verify` có chọn lọc để kiểm tra payload và thứ tự nghiệp vụ thật sự quan trọng.
- Nhận diện giới hạn của unit test với TTL, stale data, cache stampede, sự cố Redis và tương tranh.
- Biết khi nào dùng test tích hợp với cache thực, đồng hồ giả và nhiều client.

## 2. Định nghĩa hợp đồng kiểm thử trước khi viết Mockito

Giả sử `ProductService` có hai thao tác:

**Đọc sản phẩm – `getById(id)`:**

1. ID rỗng hoặc `null` → từ chối trước khi chạm cache hay repository.
2. `cache.get(id)` trả `Optional.of(product)` → trả sản phẩm ngay, không gọi repository.
3. Cache miss → gọi `store.findById(id)`. Nếu tìm thấy, gọi `cache.put(id, product)` và trả sản phẩm.
4. Cache miss và store không tìm thấy → ném `ProductNotFoundException`; không đưa sản phẩm giả vào cache.

**Đổi giá – `updatePrice(id, newPrice)`:**

1. ID không hợp lệ hoặc giá không dương → từ chối trước I/O.
2. Tra cứu sản phẩm hiện tại, tạo bản cập nhật và gọi `store.save(updated)`.
3. **Chỉ sau khi `save` trả thành công**, gọi `cache.evict(id)` để lần đọc kế tiếp có cơ hội lấy dữ liệu mới.
4. Nếu `save` ném exception, không xóa cache và chuyển tiếp lỗi cho caller trong hợp đồng ví dụ này.

| Kịch bản | Kết quả cần assert | Tương tác đáng kiểm chứng |
| --- | --- | --- |
| Cache hit | Trả đúng sản phẩm đang cache. | Không đọc repository, không ghi lại cache. |
| Cache miss, store có dữ liệu | Trả đúng sản phẩm tìm thấy. | Một lần đọc store và `put` đúng key/payload. |
| Cache miss, store rỗng | Ném lỗi không tìm thấy. | Không `put` dữ liệu không tồn tại. |
| Cập nhật thành công | Trả sản phẩm sau lưu. | Ghi store trước, sau đó `evict` key tương ứng. |
| Lưu thất bại | Ném đúng exception. | Không `evict` khi `save` chưa thành công. |
| Đọc lặp | Chỉ đọc store một lần **nếu cache giữ state**. | Dùng fake cache có state hoặc integration test. |

Đây là **hợp đồng minh họa**, không phải quy tắc bắt buộc của mọi hệ thống. Có sản phẩm yêu cầu write-through, write-behind, refresh-ahead, negative caching hoặc cập nhật trực tiếp cache sau save. Hãy chọn một chiến lược nhất quán với yêu cầu nghiệp vụ thay vì “verify mọi thao tác cache” theo thói quen.

## 3. Vì sao một Mockito mock không tự nhớ lệnh `put`?

Ví dụ:

~~~java
ProductCache cache = mock(ProductCache.class);
Product product = new Product("P-1", "Bàn phím", 250_000L);

when(cache.get("P-1")).thenReturn(Optional.empty());

cache.put("P-1", product);
assertEquals(Optional.empty(), cache.get("P-1"));
~~~

Các kiểu `ProductCache` và `Product` sẽ được định nghĩa trong ví dụ hoàn chỉnh ở phần sau. Ở đây, `cache.put(...)` là một **lời gọi tới mock**. Mockito ghi nhận lời gọi này, nhưng **không viết dữ liệu vào map nội bộ**, bởi `ProductCache` là interface và test chưa khai báo hành vi tạo state cho mock.

`cache.get("P-1")` vẫn khớp stubbing trả `Optional.empty()` như trước. Ngay cả khi không stub `get`, Mockito thường có câu trả lời mặc định phù hợp cho `Optional`, chẳng hạn `Optional.empty()`; điều đó cũng không có nghĩa cache thật đang rỗng.

Ba khái niệm cần tách rõ:

| Thao tác trong test | Điều xảy ra với mock mặc định | Điều **không** tự xảy ra |
| --- | --- | --- |
| `when(cache.get(k)).thenReturn(v)` | Cấu hình phản hồi cho lời gọi khớp. | Không tạo entry cache thực. |
| `cache.put(k, value)` | Mockito ghi nhận một invocation. | Không tự làm `get(k)` đổi sang `value`. |
| `cache.evict(k)` | Mockito ghi nhận một invocation. | Không tự xóa hoặc chỉnh sửa stubbing đã tồn tại. |
| `verify(cache).put(k, value)` | Xác nhận lời gọi đã xảy ra. | Không chứng minh dữ liệu đã được lưu, có TTL hay truy cập được từ tiến trình khác. |

**Kết luận:** test dùng mock thuần nên có tên như “service yêu cầu ghi cache đúng payload”, không nên mang tên “cache đã lưu thành công và lần đọc sau hit” nếu không có state thực để quan sát.

## 4. Ví dụ Java 17, JUnit 5 và Mockito hoàn chỉnh

Ta xây dựng `ProductService` với hai dependency:

- `ProductStore` – nguồn dữ liệu đáng tin cậy, sẽ được mock trong unit test.
- `ProductCache` – có thể là mock không lưu state hoặc fake `MapProductCache` lưu state trong RAM.

`Product` là một Java `record` bất biến để các phép so sánh theo giá trị dễ đọc, tránh test bị ảnh hưởng bởi việc sửa trực tiếp cùng một object từ nhiều nơi.

### 4.1. Dependency kiểm thử

Trong dự án Maven dùng test runner hỗ trợ JUnit Jupiter, các phiên bản ví dụ sau có thể được khai báo:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <version>5.15.2</version>
    <scope>test</scope>
</dependency>
~~~

Các số phiên bản chỉ là **ví dụ được ghim**, không phải khẳng định phiên bản mới nhất. File Java dưới đây không cần Spring, Redis, database hay mạng thật.

### 4.2. File test tự chứa

Tạo `src/test/java/demo/ProductCacheBehaviorTest.java`:

~~~java
package demo;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class ProductCacheBehaviorTest {

    record Product(String id, String title, long priceCents) {}

    interface ProductStore {
        Optional<Product> findById(String id);
        Product save(Product product);
    }

    interface ProductCache {
        Optional<Product> get(String id);
        void put(String id, Product product);
        void evict(String id);
    }

    static final class ProductNotFoundException
            extends RuntimeException {
        ProductNotFoundException(String id) {
            super("Không tìm thấy sản phẩm: " + id);
        }
    }

    // Đối tượng thật được kiểm thử.
    static final class ProductService {
        private final ProductStore store;
        private final ProductCache cache;

        ProductService(ProductStore store, ProductCache cache) {
            this.store = store;
            this.cache = cache;
        }

        Product getById(String id) {
            validateId(id);

            Optional<Product> cached = cache.get(id);
            if (cached.isPresent()) {
                return cached.get();
            }

            Product fromStore = store.findById(id)
                .orElseThrow(() -> new ProductNotFoundException(id));

            cache.put(id, fromStore);
            return fromStore;
        }

        Product updatePrice(String id, long newPriceCents) {
            validateId(id);
            if (newPriceCents <= 0L) {
                throw new IllegalArgumentException(
                    "Giá phải dương");
            }

            Product old = store.findById(id)
                .orElseThrow(() -> new ProductNotFoundException(id));
            Product changed =
                new Product(id, old.title(), newPriceCents);

            Product saved = store.save(changed);
            cache.evict(id);
            return saved;
        }

        private static void validateId(String id) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException(
                    "ID sản phẩm không hợp lệ");
            }
        }
    }

    // Fake thực sự giữ state, không giả lập TTL hay transaction.
    static final class MapProductCache implements ProductCache {
        private final Map<String, Product> entries = new HashMap<>();

        @Override
        public Optional<Product> get(String id) {
            return Optional.ofNullable(entries.get(id));
        }

        @Override
        public void put(String id, Product product) {
            entries.put(id, product);
        }

        @Override
        public void evict(String id) {
            entries.remove(id);
        }

        boolean contains(String id) {
            return entries.containsKey(id);
        }
    }

    @Mock
    ProductStore store;

    @Mock
    ProductCache cache;

    ProductService service;

    @BeforeEach
    void setUp() {
        // Chỉ tạo service thật; không stub rộng cho mọi test.
        service = new ProductService(store, cache);
    }

    @Test
    void cacheHitDoesNotQuerySource() {
        Product cached =
            new Product("P-1", "Bàn phím", 250_000L);
        when(cache.get("P-1")).thenReturn(Optional.of(cached));

        assertEquals(cached, service.getById("P-1"));

        verify(cache).get("P-1");
        verifyNoInteractions(store);
        verify(cache, never())
            .put(anyString(), any(Product.class));
    }

    @Test
    void cacheMissLoadsAndRequestsCaching() {
        Product found =
            new Product("P-2", "Chuột", 180_000L);
        when(cache.get("P-2")).thenReturn(Optional.empty());
        when(store.findById("P-2"))
            .thenReturn(Optional.of(found));

        Product actual = service.getById("P-2");

        assertEquals(found, actual);
        verify(store).findById("P-2");

        ArgumentCaptor<Product> cachedValue =
            ArgumentCaptor.forClass(Product.class);
        verify(cache).put(eq("P-2"), cachedValue.capture());
        assertEquals(found, cachedValue.getValue());

        // Chỉ xác minh đã YÊU CẦU put, không kết luận put lưu bền.
    }

    @Test
    void missingProductIsNotCached() {
        when(cache.get("P-404")).thenReturn(Optional.empty());
        when(store.findById("P-404"))
            .thenReturn(Optional.empty());

        ProductNotFoundException failure = assertThrows(
            ProductNotFoundException.class,
            () -> service.getById("P-404"));

        assertEquals(
            "Không tìm thấy sản phẩm: P-404",
            failure.getMessage());
        verify(cache, never())
            .put(anyString(), any(Product.class));
    }

    @Test
    void successfulSaveRequestsEvictionAfterSave() {
        Product old =
            new Product("P-4", "Tai nghe", 350_000L);
        Product changed =
            new Product("P-4", "Tai nghe", 390_000L);

        when(store.findById("P-4"))
            .thenReturn(Optional.of(old));
        when(store.save(changed)).thenReturn(changed);

        Product saved = service.updatePrice("P-4", 390_000L);

        assertEquals(changed, saved);
        InOrder sequence = inOrder(store, cache);
        sequence.verify(store).save(changed);
        sequence.verify(cache).evict("P-4");

        // InOrder chỉ bảo vệ thứ tự cần thiết theo hợp đồng.
    }

    @Test
    void failedSaveDoesNotEvictExistingEntry() {
        Product old =
            new Product("P-5", "Màn hình", 2_000_000L);
        Product changed =
            new Product("P-5", "Màn hình", 1_900_000L);

        when(store.findById("P-5"))
            .thenReturn(Optional.of(old));
        when(store.save(changed))
            .thenThrow(new IllegalStateException(
                "database unavailable"));

        IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> service.updatePrice("P-5", 1_900_000L));

        assertEquals("database unavailable", error.getMessage());
        verifyNoInteractions(cache);
    }

    @Test
    void plainMockDoesNotRememberPutAcrossReads() {
        Product found =
            new Product("P-6", "Loa", 780_000L);

        // Stub vẫn trả miss cho MỌI lời gọi khớp.
        when(cache.get("P-6"))
            .thenReturn(Optional.empty());
        when(store.findById("P-6"))
            .thenReturn(Optional.of(found));

        assertEquals(found, service.getById("P-6"));
        assertEquals(found, service.getById("P-6"));

        verify(store, times(2)).findById("P-6");
        verify(cache, times(2)).put("P-6", found);

        // Không kết luận ProductService sai chỉ vì mock
        // không tự chuyển get từ miss thành hit sau put.
    }

    @Test
    void statefulFakeRemembersPutAndAvoidsSecondRead() {
        Product found =
            new Product("P-7", "Webcam", 950_000L);
        MapProductCache fakeCache = new MapProductCache();
        ProductService withFake =
            new ProductService(store, fakeCache);

        when(store.findById("P-7"))
            .thenReturn(Optional.of(found));

        assertEquals(found, withFake.getById("P-7"));
        assertTrue(fakeCache.contains("P-7"));
        assertEquals(found, withFake.getById("P-7"));

        verify(store, times(1)).findById("P-7");
    }

    @Test
    void statefulFakeEvictsAndReloadsUpdatedProduct() {
        Product before =
            new Product("P-8", "Máy ảnh", 4_000_000L);
        Product after =
            new Product("P-8", "Máy ảnh", 3_800_000L);
        MapProductCache fakeCache = new MapProductCache();
        ProductService withFake =
            new ProductService(store, fakeCache);

        // Lần 1: load trước; lần 2: update đọc bản cũ;
        // lần 3: sau evict thì load bản đã cập nhật.
        when(store.findById("P-8")).thenReturn(
            Optional.of(before),
            Optional.of(before),
            Optional.of(after));
        when(store.save(after)).thenReturn(after);

        assertEquals(before, withFake.getById("P-8"));
        assertTrue(fakeCache.contains("P-8"));

        assertEquals(after, withFake.updatePrice(
            "P-8", 3_800_000L));
        assertFalse(fakeCache.contains("P-8"));

        assertEquals(after, withFake.getById("P-8"));
        assertTrue(fakeCache.contains("P-8"));

        verify(store, times(3)).findById("P-8");
        verify(store).save(after);
    }

    @Test
    void invalidInputDoesNotContactExternalDependencies() {
        assertThrows(IllegalArgumentException.class,
            () -> service.getById(" "));
        assertThrows(IllegalArgumentException.class,
            () -> service.updatePrice("P-9", 0L));

        verifyNoInteractions(cache, store);
    }
}
~~~

Trong ví dụ, có **chín test độc lập**. `MockitoExtension` khởi tạo lại các mock theo mỗi test; `@BeforeEach` chỉ tạo service, không stub giá trị dùng chung cho những nhánh không cần. Hai test cuối sử dụng **fake cache thật sự có state** nhưng vẫn mock nguồn dữ liệu, vì vậy hoàn toàn không kết nối hệ lưu trữ ngoài.

Chạy trong dự án Maven đã cấu hình Surefire hỗ trợ JUnit Jupiter:

~~~powershell
mvn -Dtest=ProductCacheBehaviorTest test
~~~

Kết quả kỳ vọng theo mã ví dụ là **9 tests, 0 failures, 0 errors**. Đây là kết quả dự kiến về mặt thiết kế, không phải xác nhận đã chạy Maven trong workspace.

## 5. Đọc hiểu nhánh hit, miss và không tìm thấy

### Cache hit: bảo vệ việc không gọi nguồn ngoài

~~~java
when(cache.get("P-1")).thenReturn(Optional.of(cached));

assertEquals(cached, service.getById("P-1"));
verifyNoInteractions(store);
~~~

Giá trị của test không chỉ là nhận đúng sản phẩm. Nó còn bảo vệ quyết định nghiệp vụ/kỹ thuật: **đã hit thì không truy vấn store**. Nếu service bỏ qua cache và truy vấn repository không cần thiết, test sẽ thất bại.

Không cần thêm `verifyNoMoreInteractions(cache, store)` cho mọi test. Việc ghi nhận telemetry, metrics hoặc một helper vô hại có thể đổi mà không ảnh hưởng hợp đồng. Chỉ verify điều liên quan đến cache hit và ranh giới I/O.

### Cache miss: kiểm tra dữ liệu được đưa tới cổng cache

~~~java
when(cache.get("P-2")).thenReturn(Optional.empty());
when(store.findById("P-2")).thenReturn(Optional.of(found));

assertEquals(found, service.getById("P-2"));

ArgumentCaptor<Product> captor =
    ArgumentCaptor.forClass(Product.class);
verify(cache).put(eq("P-2"), captor.capture());
assertEquals(found, captor.getValue());
~~~

`ArgumentCaptor` lấy đúng object mà service gửi cho cache. Đây là assertion có ích khi giá trị cache có nhiều field, được ánh xạ từ entity hoặc chứa version/expiration metadata.

Trong ví dụ nhỏ sử dụng `record` có so sánh theo giá trị, `verify(cache).put("P-2", found)` cũng đủ. Chọn captor **vì cần kiểm tra payload**, không phải chỉ để dùng cho bằng được một API Mockito.

### Nguồn không có sản phẩm

`Optional.empty()` từ `ProductStore` biểu thị không tồn tại. Service ném `ProductNotFoundException` và không gọi `cache.put(...)`. Đó là chính sách **không cache kết quả âm** (*no negative caching*) của ví dụ.

Trong hệ thống khác, có thể cần **negative caching** để giảm tải khi rất nhiều request hỏi cùng một ID không tồn tại. Khi đó, cache phải biểu diễn rõ “không có dữ liệu được xác nhận” và thời gian hết hạn của trạng thái này. Không nên dùng `null` tùy tiện vì dễ lẫn giữa **cache miss** và **cached absence**.

## 6. Lỗi hay gặp: cho mock `get` luôn miss rồi mong nó trở thành hit

Test `plainMockDoesNotRememberPutAcrossReads` cố ý gọi service hai lần. Mặc dù service đã yêu cầu `cache.put("P-6", found)` ở lần đầu, Mockito vẫn được cấu hình:

~~~java
when(cache.get("P-6"))
    .thenReturn(Optional.empty());
~~~

Do đó cả hai lần đọc đều miss; service truy vấn store hai lần. **Đây là hành vi của stub không giữ state**, không phải bằng chứng service bỏ qua cache. Nếu thêm assertion “repository chỉ được gọi một lần” vào test dùng mock như vậy, assertion sẽ mâu thuẫn với chính dữ liệu giả lập.

Ba cách chọn kỹ thuật:

| Mục tiêu test | Cách phù hợp | Cần lưu ý |
| --- | --- | --- |
| Kiểm tra service xử lý một lần hit hoặc miss | Mockito mock với `thenReturn(...)`. | Không suy ra state sau `put`. |
| Mô phỏng các phản hồi khác nhau theo số lần gọi | `thenReturn(Optional.empty(), Optional.of(product))`. | Chỉ là **kịch bản theo thứ tự**, không mô hình hóa `put/evict` thực. |
| Kiểm tra chu kỳ ghi cache → đọc lại → xóa cache | Fake cache có `Map` hoặc cache thật trong test tích hợp. | Xác định fake hỗ trợ những ngữ nghĩa nào; đừng gán thêm TTL/concurrency nếu nó không có. |

Ví dụ stubbing tuần tự:

~~~java
when(cache.get("P-6")).thenReturn(
    Optional.empty(),
    Optional.of(found));
~~~

Đoạn trên làm lần `get` đầu miss, lần tiếp theo hit, **ngay cả khi service không hề gọi `put`**. Vì vậy, nó hữu ích để thử luồng phản hồi, nhưng **không chứng minh** service đã thực sự ghi cache. Nếu muốn bảo vệ hành vi ghi, test vẫn phải verify `put` hoặc dùng fake có state.

Một sai lầm tương tự là dùng `thenReturn(Optional.of(product))` rồi gọi `evict(id)` và kỳ vọng lần sau miss. Stub vẫn sẽ trả product cho đến khi test thay đổi cấu hình; mock không tự hủy stubbing khi `evict` xảy ra.

## 7. Fake cache có state: kiểm tra được gì và còn thiếu gì?

`MapProductCache` trong ví dụ lưu một `Map<String, Product>` thực sự:

~~~java
final class MapProductCache implements ProductCache {
    private final Map<String, Product> entries = new HashMap<>();

    public Optional<Product> get(String key) {
        return Optional.ofNullable(entries.get(key));
    }

    public void put(String key, Product product) {
        entries.put(key, product);
    }

    public void evict(String key) {
        entries.remove(key);
    }
}
~~~

Ở test `statefulFakeRemembersPutAndAvoidsSecondRead`:

1. Đọc lần đầu: fake miss, service gọi store và ghi sản phẩm vào fake.
2. Đọc lần hai: fake đã có entry và trả hit.
3. Mockito verification ở **store** xác nhận chỉ một lần tra cứu.

Ở test `statefulFakeEvictsAndReloadsUpdatedProduct`:

1. Đọc trước: fake có sản phẩm giá cũ.
2. Cập nhật: store mock trả giá mới, service yêu cầu fake evict.
3. Đọc sau: fake miss, service lấy lại giá mới từ store.

Những test này kiểm tra **các bước chuyển trạng thái trong một mô hình cache đơn giản**. Chúng vẫn không chứng minh Redis, Caffeine, Ehcache hoặc một cache phân tán thật có cùng hành vi dưới các điều kiện triển khai.

| Khả năng | Fake `HashMap` trong ví dụ | Cache production có thể cần |
| --- | --- | --- |
| `get/put/evict` trong một thread | Có. | Có, nhưng có thêm serialization/network/layer. |
| TTL / hết hạn theo đồng hồ | Không. | Có thể có TTL, expiration hoặc refresh. |
| Giới hạn dung lượng / eviction policy | Không. | LRU, LFU, size/weight limit hoặc chính sách khác. |
| An toàn khi nhiều thread đồng thời | Không được bảo đảm bởi `HashMap`. | Cơ chế đồng bộ hoặc cache implementation thread-safe. |
| Chia sẻ giữa nhiều instance ứng dụng | Không. | Cache tập trung hoặc cơ chế phân tán/nhất quán. |
| Sự cố mạng, timeout, lỗi deserialize | Không. | Có thể xảy ra và cần chính sách xử lý. |
| Tính nhất quán với database | Chỉ theo những gì fake được lập trình. | Phụ thuộc transaction, update event và thứ tự invalidation. |

**Đừng chọn fake chỉ vì nó làm test xanh hơn.** Nếu bài toán chính là điều phối của service trong một tình huống đã cho, mock có thể rõ ràng hơn. Nếu yêu cầu cần chứng minh trạng thái sau nhiều thao tác, fake đúng hợp đồng sẽ có ích hơn các stub độc lập.

### Có thể biến Mockito mock thành “fake tạm thời” bằng `Answer` không?

Có. Ví dụ, một test có thể nối một `Map` với các phương thức của mock bằng `thenAnswer` và `doAnswer`:

~~~java
Map<String, Product> memory = new HashMap<>();

when(cache.get(anyString())).thenAnswer(invocation -> {
    String id = invocation.getArgument(0, String.class);
    return Optional.ofNullable(memory.get(id));
});

doAnswer(invocation -> {
    String id = invocation.getArgument(0, String.class);
    Product value = invocation.getArgument(1, Product.class);
    memory.put(id, value);
    return null;
}).when(cache).put(anyString(), any(Product.class));

doAnswer(invocation -> {
    memory.remove(invocation.getArgument(0, String.class));
    return null;
}).when(cache).evict(anyString());
~~~

Đây là đoạn dùng trong **một test có các trường mock và kiểu `Product` như ví dụ chính**, không phải class Java độc lập. Nó thực sự cấp state cho mock, nhưng khi logic tích lũy, một lớp `MapProductCache` có tên và contract rõ ràng thường **dễ hiểu, dễ mở rộng và dễ kiểm tra hơn**.

## 8. Invalidation: lời gọi đúng chưa chắc dữ liệu hết cũ

Test `successfulSaveRequestsEvictionAfterSave` dùng:

~~~java
InOrder sequence = inOrder(store, cache);
sequence.verify(store).save(changed);
sequence.verify(cache).evict("P-4");
~~~

Trong hợp đồng của ví dụ, thứ tự này quan trọng vì service chỉ nên invalidation **sau khi lưu thành công**. Nhưng ngay cả khi Mockito xác nhận thứ tự gọi, test vẫn không chứng minh:

- `store.save(...)` đã commit vào database; mock chỉ trả giá trị dàn dựng.
- Redis/Caffeine đã xóa thành công entry ở cache thật.
- Các instance khác không còn giữ entry cũ.
- Không có request đồng thời nào **đưa lại giá cũ vào cache** sau khi entry vừa bị xóa.

### Một race điển hình của cache-aside

~~~text
Request R1 (đọc)                 Request R2 (cập nhật)
----------------                 --------------------
Cache miss
Store đọc giá CŨ
                                 Store lưu giá MỚI
                                 Cache.evict(key)
R1 cache.put(key, giá CŨ)

Kết quả: cache có thể lại chứa giá CŨ sau invalidation.
~~~

Chỉ dùng `verify(store).save(...)` rồi `verify(cache).evict(...)` trong một unit test tuần tự **không bắt được race này**. Muốn đánh giá cơ chế hạn chế stale data có thể cần version-aware cache entry, invalidation sau commit, TTL phù hợp, read/write coordination hoặc một thiết kế khác theo yêu cầu.

Không có cơ chế nào nên được coi là “luôn nhất quán” chỉ vì tên gọi. Nên xác định rõ sản phẩm chấp nhận **eventual consistency**, yêu cầu đọc-sau-ghi (*read-your-writes*) hay cần dữ liệu tuyến tính (*linearizable*) ở một số thao tác.

## 9. TTL và thời gian hết hạn: tránh test với `Thread.sleep`

Một cache có TTL cần kiểm tra:

1. Entry còn hạn được đọc như cache hit.
2. Entry vừa hết hạn không được trả như dữ liệu còn hợp lệ.
3. Việc refresh hoặc xóa sau hết hạn tuân theo chính sách đã chọn.
4. Thời gian hết hạn dùng đúng nguồn đồng hồ, múi giờ/đơn vị thời gian và so sánh biên.

Mockito `verify(cache).put(...)` không chứng minh bất kỳ điều nào trong số đó. Với cache hoặc adapter có logic thời gian do ta kiểm soát, cách tốt thường là **inject `Clock`** để test chính xác:

~~~java
Instant start = Instant.parse("2030-01-15T00:00:00Z");
Clock atStart = Clock.fixed(start, ZoneOffset.UTC);
Clock afterTtl = Clock.offset(atStart, Duration.ofSeconds(61));

// Ví dụ nếu TTL = 60 giây:
// cacheWithClock(atStart): entry còn hạn tại thời điểm tạo.
// cacheWithClock(afterTtl): cùng entry đã hết hạn nếu policy là TTL 60s.
~~~

Đây là đoạn minh họa cách kiểm soát thời gian; cần import `java.time.Instant`, `Clock`, `ZoneOffset` và `Duration`, cùng một implementation cache được thiết kế nhận `Clock`. Hai object `Clock` ở trên **không tự thay đồng hồ của Redis hay một thư viện cache không hỗ trợ inject**.

Nếu dùng thư viện cache có **ticker/scheduler** dành cho test, hãy dùng cơ chế chính thức tương ứng. Không lạm dụng `Thread.sleep(60_000)`: test sẽ chậm, dễ flake và vẫn không chứng minh chính xác điều kiện biên của TTL.

### Cache của dữ liệu không tồn tại

Nếu muốn cache `not found`, cần phân biệt ít nhất ba trạng thái: **chưa tra cứu**, **đã tra cứu và xác nhận không tồn tại**, **có sản phẩm**. Một `Optional<Product>` đơn lẻ từ `cache.get` như ví dụ chính chỉ phân biệt có và không có giá trị trả về, nên **chưa diễn đạt đầy đủ negative caching**.

Khi nghiệp vụ đòi hỏi, hãy thiết kế một kiểu kết quả như `CacheLookup.Miss`, `CacheLookup.Absent`, `CacheLookup.Found(product)` hoặc một mô hình tương tự. Không tự biến `Optional.empty()` thành vừa “miss” vừa “đã cache absent” mà không định nghĩa rõ.

## 10. Cache stampede, nhiều thread và nhiều tiến trình

Một tình huống phổ biến:

~~~text
Thread A: get(k) -> miss
Thread B: get(k) -> miss
Thread C: get(k) -> miss
          |        |        |
          v        v        v
        Store    Store    Store
          \        |        /
           \       |       /
             cache.put(k)
~~~

Ba request cùng miss có thể tạo nhiều truy vấn hoặc gây tải đột biến (*cache stampede*). Unit test tuần tự với `when(cache.get(k)).thenReturn(Optional.empty())` có thể gọi service ba lần và chứng minh hành vi **khi liên tục miss**, nhưng nó **không kiểm tra lock, single-flight hoặc đồng bộ thực tế**.

Để kiểm tra cơ chế chống stampede:

- Nếu logic đồng bộ nằm trong một class riêng (ví dụ khóa theo key hoặc deduplication của future), có thể unit test class đó với executor được quản lý và tín hiệu đồng bộ như `CountDownLatch`.
- Nếu giao thức dựa vào Redis lock/lease, cache client hoặc distributed lock, cần integration test với thành phần thực.
- Nếu nhiều instance ứng dụng dùng chung key, test một instance với `HashMap` không chứng minh coordination giữa nhiều instance.
- Nếu hệ thống chấp nhận tải lặp ở mức nhỏ, đừng thêm bộ khóa phức tạp chỉ để làm một assertion “repository gọi đúng một lần” trong test giả lập.

Trong test đa luồng, **tránh dùng `HashMap` fake ở phần 4 như cache thread-safe**. Thay bằng implementation có hợp đồng đồng thời phù hợp, kiểm soát executor, giới hạn timeout và xác nhận dữ liệu/metric sau khi các tác vụ hoàn tất.

## 11. Cache lỗi, timeout và chính sách fallback

Phụ thuộc bên ngoài có thể ném exception từ `get`, `put` hoặc `evict`. Cần **quyết định trước** service phải làm gì:

| Tình huống | Một số chính sách hợp lệ tùy yêu cầu | Cách kiểm thử |
| --- | --- | --- |
| `cache.get` timeout | Chuyển sang đọc store, hoặc fail fast nếu dữ liệu cache là thiết yếu. | Mockito `thenThrow` để kiểm tra nhánh được đặc tả. |
| `cache.put` thất bại sau khi đọc store | Vẫn trả dữ liệu store, hoặc thông báo lỗi nếu contract buộc cache thành công. | `doThrow` với method void, assert kết quả và exception phù hợp. |
| `cache.evict` thất bại sau cập nhật | Đánh dấu retry, phát sự kiện invalidation hoặc báo lỗi theo policy. | Unit test đường lỗi; integration test retry và kết quả cache thực. |
| Store lỗi trong cache miss | Trả lỗi, dùng stale-if-error nếu được thiết kế, hoặc chuyển sang nguồn dự phòng. | Stub store ném exception, không suy diễn policy chưa được khai báo. |
| Cache stale nhưng vẫn có entry | Dùng version/TTL hoặc chấp nhận stale trong một cửa sổ thời gian. | Test fake/version + integration test về ordering và thời gian. |

**Trong `ProductService` ví dụ**, exception từ cache được truyền ra ngoài vì service không bắt lỗi cache. Đây chỉ là **hợp đồng cụ thể của ví dụ**, không nên mặc định hệ thống production phải chọn fail fast. Nếu yêu cầu là “cache là best-effort”, cần sửa service để bắt đúng loại lỗi và test riêng đường fallback.

Đặc biệt, nếu `store.save` thành công mà `cache.evict` ném lỗi, client có thể thấy thao tác cập nhật thất bại **dù dữ liệu đã lưu thành công**. Một retry mù có thể tạo tác động không mong muốn. Vì vậy, ngoài test nhánh logic, cần xác định rõ **ranh giới transaction**, idempotency và chiến lược đồng bộ cache trong hệ thống thật.

## 12. Lựa chọn tầng kiểm thử phù hợp

| Mục tiêu | Unit test mock | Fake/cache trong bộ nhớ | Integration test |
| --- | --- | --- | --- |
| Service không gọi store khi cache hit | **Rất phù hợp**. | Cũng kiểm tra được. | Thường không cần chỉ cho quy tắc này. |
| Service ghi đúng key/payload khi miss | **Rất phù hợp** với `verify`/`ArgumentCaptor`. | Cũng kiểm tra state sau ghi. | Hữu ích khi serialization/key encoding quan trọng. |
| `put` làm `get` sau đó hit | Mock thuần **không chứng minh**. | **Phù hợp** với fake có state. | Cần nếu phụ thuộc cache thực có chi tiết triển khai đáng kiểm tra. |
| `evict` làm entry biến mất | Mock chỉ xác minh lời gọi. | Kiểm tra được trong giả lập. | Cần để chứng minh cache adapter thực. |
| TTL, size eviction, refresh policy | Chỉ kiểm tra mã điều phối và phản hồi giả. | Dùng implementation có ticker/clock phù hợp. | Cần cho chính sách của thư viện/cache thực. |
| Nhiều tiến trình cùng đọc/ghi key | Không chứng minh. | Fake đơn giản không chứng minh. | **Cần** hệ cache và đồng bộ thực. |
| Redis timeout/reconnect/serialization | Chỉ kiểm tra phản ứng nếu có lỗi giả. | Thường không mô phỏng đúng. | **Cần** kiểm tra adapter thật trong môi trường kiểm soát. |
| Cache invalidation đồng bộ với DB commit | Mock chỉ kiểm tra thứ tự lời gọi. | Không có transaction thật. | **Cần** transaction/DB/cache integration test theo hợp đồng. |

Không phải mọi dự án đều phải viết mọi loại integration test. Hãy ưu tiên các **rủi ro làm sai kết quả nghiệp vụ hoặc gây sự cố vận hành**. Một bộ unit test ngắn, rõ về hit/miss/invalidation kết hợp một số integration test đúng trọng tâm thường có giá trị hơn một bộ test mock cực dài nhưng vẫn không chạm các hành vi có state thật.

## 13. Những sai lầm thường gặp

| Sai lầm | Vì sao không đáng tin | Cách cải thiện |
| --- | --- | --- |
| `verify(cache).put(...)` rồi khẳng định lần đọc sau hit | Mock không tự lưu state. | Dùng fake có `Map` hoặc cache integration test. |
| Stub `get` lần 1 miss, lần 2 hit rồi tuyên bố `put` hoạt động | Phản hồi theo thứ tự được dàn dựng sẵn, độc lập với `put`. | Verify `put` riêng hoặc dùng fake stateful. |
| `evict` trên mock rồi mong `get` đổi từ hit thành miss | Stubbing cũ không tự bị xóa. | Dùng fake và kiểm tra lại trạng thái. |
| Chỉ test cache hit, bỏ qua cache miss/store missing | Không kiểm tra fallback và nhánh lỗi. | Bao phủ từng nhánh theo hợp đồng. |
| Stub repository và cache trong `@BeforeEach` cho mọi test | Một số nhánh không dùng; có thể gặp `UnnecessaryStubbingException`. | Đặt stub ngay ở test cần nó. |
| `anyString()` cho mọi key bất kể hợp đồng | Có thể che lỗi ghép key hoặc nhầm tenant. | Verify key cụ thể, đặc biệt khi có tenant/version. |
| Dùng `verifyNoMoreInteractions(...)` mọi nơi | Dễ làm test vỡ vì telemetry/helper không liên quan. | Verify tương tác thật sự có ý nghĩa. |
| Dùng `Thread.sleep` để test TTL | Chậm và dễ flake; không kiểm tra biên chính xác. | Inject `Clock` hoặc ticker test. |
| Dùng fake `HashMap` để chứng minh thread safety | `HashMap` không bảo đảm an toàn đồng thời. | Dùng cache implementation phù hợp và concurrent integration test. |
| Cache put/evict mock đều pass nên tuyên bố DB nhất quán | Mock không có transaction hoặc nhiều instance. | Test database/cache theo ranh giới thật và chính sách nhất quán. |
| Spy trực tiếp cache client có I/O | Phương thức chưa stub có thể chạy implementation thật. | Mock interface ở unit test; adapter thật trong integration test. |

### Một lưu ý về Mockito matcher

Khi một lời gọi có nhiều đối số, nếu đã dùng matcher cho một đối số, các đối số còn lại **trong cùng lời gọi** cũng phải là matcher:

~~~java
// ĐÚNG: eq(...) kết hợp với capture() là hai matcher.
verify(cache).put(eq("P-2"), captured.capture());

// SAI nếu kết hợp literal với matcher:
// verify(cache).put("P-2", any(Product.class));
~~~

Với các method `get(String key)` chỉ có một tham số, dùng literal trực tiếp thường giúp bảo vệ hợp đồng key tốt hơn `anyString()` quá rộng.

## 14. Bài luyện tập và checklist

Từ `ProductCacheBehaviorTest`, thực hiện độc lập các thử nghiệm:

1. **Phân biệt hit/miss:** trong `cacheHitDoesNotQuerySource`, thay stub hit thành `Optional.empty()` mà không stub store. Quan sát kết quả và giải thích vì sao test không còn kiểm tra nhánh cũ.
2. **Kiểm tra payload:** trong `cacheMissLoadsAndRequestsCaching`, sửa tạm key của `cache.put` trong service thành key khác. Dùng `verify` hoặc captor để phát hiện sai key.
3. **Nhìn rõ mock không có state:** trong `plainMockDoesNotRememberPutAcrossReads`, thử thêm assertion repository chỉ gọi một lần. Giải thích vì sao assertion ấy không phù hợp với stub luôn miss.
4. **Kiểm tra fake:** chạy chuỗi get → get với `MapProductCache`. Xem fake có entry sau lần đọc đầu và repository chỉ được gọi một lần.
5. **Chứng minh invalidation:** chạy get cũ → updatePrice → get mới như test `statefulFakeEvictsAndReloadsUpdatedProduct`. Tạm bỏ `cache.evict(id)` khỏi service và xem test nào thất bại.
6. **Thử lỗi lưu:** cấu hình `store.save(...)` ném exception; xác nhận service không gọi `cache.evict` trước khi lưu thành công.
7. **Thiết kế TTL:** giả sử TTL bằng 60 giây. Viết danh sách test ngay trước, đúng tại và sau hạn, dùng `Clock`/ticker thay vì ngủ thật. Nêu rõ chính sách hết hạn ở mốc bằng TTL.
8. **Phân tích stale race:** dựa trên sơ đồ hai request ở phần 8, đề xuất cách dùng version hoặc chính sách invalidation để giảm việc điền lại dữ liệu cũ. Xác định test nào cần cache thực hoặc điều phối thread.
9. **Tình huống lỗi cache:** quyết định policy khi `cache.get` timeout, `cache.put` thất bại, `cache.evict` lỗi sau DB save; viết unit test phản ánh policy, không tự tạo chính sách từ kỳ vọng.
10. **Kiểm thử adapter thật:** lập một kịch bản integration test ngắn với Redis/Caffeine hoặc cache library thực đang dùng: put, get, evict, TTL, serialization và ranh giới cleanup giữa các test.

Trước khi tuyên bố cache hoạt động đúng, hãy tự hỏi:

- Test dùng **Mockito mock không lưu trạng thái**, fake `Map` hay implementation cache thật?
- Assertion chứng minh **service yêu cầu `put/evict`** hay **entry thật sự đổi trạng thái**?
- Có kiểm tra cả hit, miss, không tìm thấy, update và lỗi phụ thuộc không?
- Key có bao gồm tenant/locale/version khi hợp đồng yêu cầu không?
- TTL/eviction được kiểm chứng bằng clock/ticker phù hợp hay chỉ bằng sleep?
- Có nguy cơ race, stale repopulation, cache stampede hoặc request ở nhiều instance không?
- Nếu cache hỏng sau DB commit, policy lỗi/retry có rõ ràng và có test ở tầng phù hợp không?
- Tên test có mô tả chính xác **mức bằng chứng** mà test đem lại không?

**Tiêu chí hoàn thành:** người học viết được test Mockito cho cache hit/miss và invalidation, giải thích chính xác vì sao mock không tự lưu state sau `put`, biết dùng một fake cache có state để kiểm tra chu kỳ nhiều thao tác, và biết phân biệt unit test với integration/concurrency test về TTL, nhất quán và hành vi của cache thực.

**Ghi nhớ:** `verify(cache).put(...)` hoặc `verify(cache).evict(...)` chỉ nói rằng **service đã gửi lời gọi tới mock**, không nói cache đã lưu, xóa hoặc đồng bộ dữ liệu thật. Dùng mock để kiểm tra nhánh logic và tương tác ở ranh giới; dùng fake khi cần quan sát trạng thái trong bộ nhớ; dùng cache adapter/integration test khi cần chứng minh expiration, concurrency, sự cố hạ tầng và tính nhất quán ngoài tiến trình.
