# Hành vi mặc định với collection, Optional và các kiểu được hỗ trợ

Khi tạo mock bằng Mockito, ta không phải stub mọi phương thức trước khi dùng. Nếu một phương thức được gọi mà chưa có stubbing phù hợp, Mockito sử dụng **default answer** để xác định giá trị trả về. Với cấu hình thông thường (`RETURNS_DEFAULTS`), kết quả không đơn giản chỉ là `null`: nhiều kiểu có giá trị rỗng phù hợp, chẳng hạn `List`, `Map`, `Optional` hoặc `Stream`.

Hành vi này giúp mock dễ dùng nhưng cũng mang đến một bẫy: **test cho trường hợp “không có dữ liệu” có thể xanh mà không hề mô tả kịch bản bằng stubbing**. Vì vậy, cần phân biệt giá trị mặc định của công cụ với phản hồi mà nghiệp vụ thực sự mong đợi từ dependency.

Trong chương *Hành vi mặc định* của module Mockito, bài này tập trung vào các kiểu giá trị được hỗ trợ, cách xác minh hành vi bằng JUnit 5, những giới hạn của default answer và quyết định khi nào nên stub tường minh.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích default answer hoạt động thế nào khi gọi method chưa stub trên mock.
2. Nhận biết giá trị trả về mặc định đối với primitive, wrapper, collection phổ biến, `Optional`, `Stream` và object thông thường.
3. Phân biệt `Optional.empty()`, collection rỗng và `null` trong test Java.
4. Viết unit test Mockito kiểm soát các nhánh có dữ liệu, thiếu dữ liệu và lỗi từ dependency.
5. Nhận ra test “xanh tình cờ” vì giá trị mặc định; biết khi nào dùng `when(...).thenReturn(...)`, `thenThrow(...)` và `verify(...)`.
6. Hiểu vì sao đổi default answer, deep stubs hoặc smart null không thay thế được thiết kế dependency dễ kiểm thử.

## 2. Default answer là gì?

Mockito tạo mock bằng `mock(Type.class)` hoặc `@Mock`. Khi code gọi một method trên mock:

1. Nếu có stubbing **khớp với method và đối số**, Mockito trả về giá trị hoặc ném ngoại lệ đã thiết lập.
2. Nếu không có stubbing khớp, Mockito chuyển lời gọi tới **default answer** của mock.
3. Lời gọi được ghi nhận để có thể dùng `verify(...)` khi việc kiểm tra tương tác là cần thiết.

```mermaid
flowchart TD
    A["Service thật gọi method trên mock"] --> B{"Có stubbing khớp?"}
    B -- "Có" --> C["Trả giá trị / ném ngoại lệ theo stub"]
    B -- "Không" --> D["Gọi default answer của mock"]
    D --> E["Primitive: 0 / false ..."]
    D --> F["Collection / Optional / Stream: rỗng"]
    D --> G["Object thường: null"]
    C --> H["Service tiếp tục xử lý"]
    E --> H
    F --> H
    G --> H
```

`RETURNS_DEFAULTS` là câu trả lời mặc định thường dùng của Mockito. Có thể chỉ định tường minh:

```java
import org.mockito.Answers;
import static org.mockito.Mockito.mock;

ProductCatalog catalog = mock(ProductCatalog.class, Answers.RETURNS_DEFAULTS);
```

Với `@Mock`:

```java
@Mock(answer = Answers.RETURNS_DEFAULTS)
ProductCatalog catalog;
```

Trong thực hành thông thường, chỉ cần `@Mock ProductCatalog catalog;` là đủ. Các ví dụ dưới đây giả định **default answer tiêu chuẩn** của Mockito hiện đại, không có cấu hình Answer tùy biến ở dự án.

## 3. Bảng tra cứu giá trị mặc định của những kiểu thường gặp

| Kiểu khai báo của method | Khi **chưa stub** với default answer tiêu chuẩn | Điều cần ghi nhớ |
| --- | --- | --- |
| `boolean` | `false` | Có thể vô tình đưa service vào nhánh “tắt tính năng” |
| `int`, `long`, `double` và primitive số khác | `0` hoặc giá trị số 0 tương ứng | Không chứng minh giá trị thật từ dependency là 0 |
| `char` | `'\u0000'` (ký tự NUL) | Ít dùng trực tiếp trong assertion nghiệp vụ |
| Wrapper số/boolean như `Integer`, `Long`, `Boolean` | Giá trị 0 hoặc `false` tương ứng | Đừng mặc định rằng wrapper luôn trả `null` |
| `List<T>` | Collection rỗng | Không được giả định là một implementation cụ thể hoặc có thể sửa đổi |
| `Set<T>` | Collection rỗng | Phù hợp cho xử lý vòng lặp trên tập rỗng |
| `Map<K,V>` | Map rỗng | `get(key)` trên map rỗng vẫn có thể trả `null` |
| Các collection phổ biến khác được Mockito hỗ trợ | Thường là collection rỗng | Cần kiểm tra kiểu cụ thể khi dùng API chuyên biệt |
| `Optional<T>` | `Optional.empty()` | Không giống `null`; `get()` sẽ ném `NoSuchElementException` |
| `OptionalInt`, `OptionalLong`, `OptionalDouble` | Optional primitive rỗng | Kiểm tra bằng `isPresent()` |
| `Stream<T>` | Stream rỗng | Toán tử `count()` cho kết quả 0 |
| `IntStream`, `LongStream`, `DoubleStream` | Stream primitive rỗng | Chỉ tiêu thụ mỗi stream một lần |
| `Duration`, `Period` | Giá trị zero tương ứng trong các phiên bản Mockito hỗ trợ Java Time | Đây không phải `null` hoặc “thời gian hiện tại” |
| `String` hoặc DTO/domain object thông thường | Thường là `null` | Có thể gây `NullPointerException` nếu code truy cập ngay |
| `void` | Không thực hiện logic thật theo mặc định | Mockito vẫn ghi nhận lời gọi để verify |

Các nhóm ở bảng là những hành vi điển hình của `ReturnsEmptyValues` trong Mockito; đừng áp dụng bảng này cho **mọi** interface hoặc class kế thừa `Collection`/`Stream` hay một kiểu thư viện bất kỳ. Default answer có thể bị thay đổi bằng thiết lập riêng hoặc tùy phiên bản. Khi kết quả là một phần quan trọng của hợp đồng, **stub tường minh** để test nói rõ ý định.

### Điểm khác biệt: “rỗng” và “không có đối tượng” không đồng nghĩa

```java
List<String> list = List.of();                   // List rỗng
Optional<String> found = Optional.empty();      // Optional không có giá trị
String name = null;                             // Không có tham chiếu String
```

Ba kết quả dẫn đến ba cách xử lý khác nhau. List rỗng vẫn cho phép `size()` hoặc `stream()`. Optional rỗng vẫn cho phép `isEmpty()` hoặc `orElse(...)`. Với `name == null`, gọi `name.trim()` sẽ ném `NullPointerException`.

## 4. Ví dụ Java/JUnit 5: quan sát mock chưa stub

Giả sử các interface và record sau thuộc ứng dụng quản lý danh mục:

```java
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Stream;

record Product(String sku, String title, boolean active) {}
record CustomerProfile(String id, String displayName) {}

interface ProductCatalog {
    List<Product> featured();
    Optional<Product> findBySku(String sku);
    Map<String, Integer> stockBySku();
    Stream<Product> streamProducts();
    CustomerProfile loadProfile(String customerId);
    boolean maintenanceMode();
    int retryLimit();
}
```

Bài test sau **chủ động không stub** để minh họa giá trị do default answer tạo:

```java
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;

class ProductCatalogDefaultsTest {
    @Test
    void giaTriMacDinhKhiChuaStub() {
        ProductCatalog catalog = Mockito.mock(ProductCatalog.class);

        assertTrue(catalog.featured().isEmpty());
        assertEquals(Optional.empty(), catalog.findBySku("P-404"));
        assertTrue(catalog.stockBySku().isEmpty());
        assertEquals(0L, catalog.streamProducts().count());

        assertNull(catalog.loadProfile("C-1"));
        assertFalse(catalog.maintenanceMode());
        assertEquals(0, catalog.retryLimit());
    }
}
```

Test trên kiểm chứng **hành vi Mockito**, không kiểm chứng rằng repository/database ngoài đời thật đang rỗng. Điều này đặc biệt quan trọng: việc không stub `findBySku("P-404")` **không có nghĩa** hệ thống đã truy vấn và thật sự không tìm được sản phẩm.

Nếu cần xác minh một lời gọi đã xảy ra, Mockito vẫn có lịch sử tương tác để dùng `verify(catalog).findBySku("P-404")`. Giá trị mặc định và việc ghi nhận lời gọi là hai cơ chế độc lập.

## 5. Vì sao default collection rỗng có thể che lỗi test?

Xét service sau:

```java
import java.util.List;

final class FeaturedProductService {
    private final ProductCatalog catalog;

    FeaturedProductService(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    List<String> featuredTitles() {
        return catalog.featured().stream()
                .map(Product::title)
                .toList();
    }
}
```

Bài test viết vội:

```java
@Test
void khongCoSanPhamNoiBat() {
    ProductCatalog catalog = mock(ProductCatalog.class);
    FeaturedProductService service = new FeaturedProductService(catalog);

    assertEquals(List.of(), service.featuredTitles());
}
```

Test xanh vì `catalog.featured()` **mặc định trả List rỗng**. Nhưng kịch bản “kho thực sự không có sản phẩm nổi bật” chưa được diễn đạt trong setup. Nếu sau này service gọi sai nguồn danh sách mà nguồn sai cũng mặc định rỗng, test vẫn có thể xanh.

Hãy ghi rõ dữ liệu mong đợi ở nhánh rỗng và luôn có thêm bài test **nhánh có dữ liệu**:

```java
@Test
void khongCoSanPhamNoiBatDuocMoTaTuongMinh() {
    ProductCatalog catalog = mock(ProductCatalog.class);
    when(catalog.featured()).thenReturn(List.of());
    FeaturedProductService service = new FeaturedProductService(catalog);

    assertEquals(List.of(), service.featuredTitles());
}

@Test
void traVeDungTenSanPhamNoiBat() {
    ProductCatalog catalog = mock(ProductCatalog.class);
    when(catalog.featured()).thenReturn(List.of(
            new Product("P-1", "Java Testing", true),
            new Product("P-2", "Mockito Basics", true)
    ));
    FeaturedProductService service = new FeaturedProductService(catalog);

    assertEquals(
            List.of("Java Testing", "Mockito Basics"),
            service.featuredTitles()
    );
}
```

Trong code trên, các static import cần thiết là:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
```

**Chú ý:** Chỉ thêm `thenReturn(List.of())` vẫn chưa đủ chống mọi false positive; nhánh có dữ liệu mới bảo vệ logic biến đổi và ánh xạ tên. Nếu việc truy cập nguồn `featured()` đúng là một phần hợp đồng cần giữ, có thể thêm `verify(catalog).featured()`. Không cần verify mọi getter chỉ để tăng số assertion.

### Collection rỗng do Mockito có sửa đổi được không?

Không nên dựa vào loại collection cụ thể hoặc giả định có thể thêm phần tử. Nếu code nghiệp vụ cần một collection **có thể thay đổi**, hãy stub bằng giá trị phù hợp:

```java
when(catalog.featured()).thenReturn(
        new java.util.ArrayList<>(List.of(
                new Product("P-1", "Java Testing", true)
        ))
);
```

Tốt hơn, nhiều service nên tránh sửa trực tiếp collection được repository trả về. Nếu cần biến đổi, tạo kết quả mới (ví dụ `stream().map(...).toList()`) để hạn chế tác dụng phụ và giả định không cần thiết.

## 6. Optional.empty(): an toàn với Optional API nhưng dễ che nhánh chưa được kiểm soát

Với method trả về `Optional<Product>`, một lời gọi chưa stub thường trả `Optional.empty()`:

```java
Optional<Product> value = catalog.findBySku("P-9");
// Với mock mặc định: value.isEmpty() == true
```

Điều này tốt hơn một `null` bất ngờ khi service dùng `isPresent()` hoặc `orElse(...)`. Nhưng test có thể đi vào nhánh “không tìm thấy” do hành vi mock, chứ không phải vì kịch bản đã được thiết lập.

Ví dụ service:

```java
final class ProductLabelService {
    private final ProductCatalog catalog;

    ProductLabelService(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    String labelOf(String sku) {
        return catalog.findBySku(sku)
                .map(Product::title)
                .orElse("Không tìm thấy");
    }
}
```

Hai bài test nên biểu đạt cả hai nhánh:

```java
@ExtendWith(MockitoExtension.class)
class ProductLabelServiceTest {
    @Mock ProductCatalog catalog;
    ProductLabelService service;

    @BeforeEach
    void setUp() {
        service = new ProductLabelService(catalog);
    }

    @Test
    void coSanPhamThiLayTen() {
        when(catalog.findBySku("P-1"))
                .thenReturn(Optional.of(
                        new Product("P-1", "JUnit 5", true)));

        assertEquals("JUnit 5", service.labelOf("P-1"));
    }

    @Test
    void khongTimThayThiTraNhanMacDinh() {
        when(catalog.findBySku("P-404"))
                .thenReturn(Optional.empty());

        assertEquals("Không tìm thấy", service.labelOf("P-404"));
    }
}
```

Các import dùng trong ví dụ:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;
```

Nếu service gọi `catalog.findBySku(sku).get()` ngay lập tức, `Optional.empty().get()` sẽ ném `NoSuchElementException`. Đây **không phải** lỗi null của mock. Cách làm dễ bảo trì hơn thường là dùng `orElse(...)`, `orElseThrow(...)` với ngoại lệ nghiệp vụ rõ nghĩa, hoặc `map(...)` phù hợp.

Các kiểu `OptionalInt`, `OptionalLong` và `OptionalDouble` cũng có giá trị rỗng tương ứng trong cấu hình default tiêu chuẩn; chúng không phải là số 0 “được tìm thấy”. Hãy dùng `isPresent()` để phân biệt hai trạng thái.

## 7. Stream rỗng và bẫy tiêu thụ stream nhiều lần

Mockito có thể trả `Stream.empty()` cho method chưa stub có kiểu trả về `Stream<T>`. Ví dụ:

```java
ProductCatalog catalog = mock(ProductCatalog.class);
long count = catalog.streamProducts().count();  // 0
```

Với kịch bản có dữ liệu, stub stream một cách tường minh:

```java
when(catalog.streamProducts()).thenReturn(
        java.util.stream.Stream.of(
                new Product("P-1", "JUnit", true),
                new Product("P-2", "Mockito", false)
        )
);
```

**Stream chỉ được sử dụng một lần.** Nếu service cần gọi `streamProducts()` nhiều lần trong cùng kịch bản, không nên trả **cùng một** instance `Stream` đã bị tiêu thụ:

```java
// Có nguy cơ lỗi khi service gọi streamProducts() lần thứ hai:
Stream<Product> oneStream = Stream.of(new Product("P-1", "JUnit", true));
when(catalog.streamProducts()).thenReturn(oneStream);
```

Nếu thật sự cần trả stream mới cho mỗi lời gọi:

```java
when(catalog.streamProducts()).thenAnswer(invocation ->
        Stream.of(new Product("P-1", "JUnit", true))
);
```

Trong phần này cần import `java.util.stream.Stream`. `thenAnswer(...)` tạo instance `Stream` mới mỗi lần mock được gọi. Tuy nhiên, nếu nghiệp vụ thường xuyên cần duyệt lại dữ liệu, hãy xem xét hợp đồng trả `List<T>` hoặc một nguồn có thể tạo stream mới, thay vì thiết kế service tiêu thụ cùng stream nhiều lần.

## 8. Với DTO, String và kiểu không được hỗ trợ, đừng mặc định nhận “rỗng”

Nhiều developer suy luận nhầm: “Mockito trả collection rỗng thì mọi object đều trả object rỗng”. Điều đó **không đúng**.

```java
ProductCatalog catalog = mock(ProductCatalog.class);
CustomerProfile profile = catalog.loadProfile("C-9");
// Với default answer thông thường, profile == null.
```

Nếu service viết:

```java
String title = catalog.loadProfile("C-9").displayName();
```

lời gọi trên có thể ném `NullPointerException` vì `loadProfile(...)` chưa stub. Khi ấy lỗi thuộc về setup test hoặc về cách service xử lý kết quả, không chứng minh được hành vi dependency thật.

Để mô phỏng dữ liệu hợp lệ:

```java
when(catalog.loadProfile("C-9"))
        .thenReturn(new CustomerProfile("C-9", "Lan"));
```

Để mô phỏng không tìm thấy, hãy làm rõ **hợp đồng thật của interface**: nếu API cho phép `null` thì stub `null` và kiểm tra cách xử lý; nếu API dùng `Optional<CustomerProfile>` thì cập nhật interface, dùng `Optional.empty()`. Không nên để Mockito quyết định hợp đồng dữ liệu thay thiết kế của ứng dụng.

Các kiểu như `CompletableFuture<T>` hoặc container đặc thù của thư viện không nhất thiết có “empty answer” tương ứng. Đừng giả định Mockito sẽ tạo một future thành công hoặc object domain hợp lệ. Nếu dependency trả kết quả bất đồng bộ, hãy stub giá trị cụ thể:

```java
// Ví dụ khi interface khai báo CompletableFuture<CustomerProfile> fetch(String id):
when(client.fetch("C-9")).thenReturn(
        java.util.concurrent.CompletableFuture.completedFuture(
                new CustomerProfile("C-9", "Lan")
        )
);
```

Đoạn trên minh họa interface `client` giả định, tách biệt với `ProductCatalog` trong các ví dụ trước.

## 9. Giá trị mặc định có thể khiến nhánh nghiệp vụ bị kiểm tra sai

Hãy xem service:

```java
final class CheckoutPolicy {
    private final ProductCatalog catalog;

    CheckoutPolicy(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    boolean canCheckout() {
        return !catalog.maintenanceMode();
    }
}
```

Nếu mock `ProductCatalog` chưa stub, `maintenanceMode()` trả `false`. Bài test kiểm tra `canCheckout() == true` có thể xanh mặc dù **không chứng minh** service xử lý đúng trường hợp bảo trì.

Hai nhánh cần có dữ liệu rõ ràng:

```java
@Test
void choPhepThanhToanKhiKhongBaoTri() {
    when(catalog.maintenanceMode()).thenReturn(false);
    assertTrue(new CheckoutPolicy(catalog).canCheckout());
}

@Test
void chanThanhToanKhiDangBaoTri() {
    when(catalog.maintenanceMode()).thenReturn(true);
    assertFalse(new CheckoutPolicy(catalog).canCheckout());
}
```

Điều tương tự xảy ra với `retryLimit()` mặc định 0 hoặc collection rỗng. Khi giá trị mặc định trùng với kết quả kỳ vọng của test, **hãy thêm kịch bản đối lập** để kiểm tra logic chuyển nhánh, phép tính hoặc xử lý dữ liệu thật.

## 10. Thay đổi default answer khi nào?

Mockito hỗ trợ nhiều chiến lược trả lời mặc định. Chúng hữu ích trong những tình huống đặc biệt nhưng không phải cách thay cho stubbing có chủ đích.

| Default answer | Đặc điểm | Gợi ý sử dụng |
| --- | --- | --- |
| `Answers.RETURNS_DEFAULTS` | Primitive 0/false, collection/Optional/Stream rỗng ở các kiểu hỗ trợ, object khác thường null | Mặc định cho phần lớn mock |
| `Answers.RETURNS_SMART_NULLS` | Cố gắng trả đối tượng báo lỗi có thông tin hữu ích khi object chưa stub được sử dụng; có ngoại lệ và fallback theo kiểu | Hỗ trợ chẩn đoán tương tác chưa stub |
| `Answers.RETURNS_MOCKS` | Thử tạo mock cho một số kiểu trả về thích hợp thay vì null | Dùng có cân nhắc; dễ che dependency chưa chuẩn bị |
| `Answers.RETURNS_DEEP_STUBS` | Cho phép stub chuỗi gọi nhiều tầng khi kiểu tương thích | Trường hợp legacy khó thay đổi, tránh lạm dụng |
| `Answers.CALLS_REAL_METHODS` | Gọi code thật của method theo cơ chế partial mock | Cẩn thận với I/O và tác dụng phụ |

Ví dụ bật smart null:

```java
ProductCatalog catalog = mock(
        ProductCatalog.class,
        Answers.RETURNS_SMART_NULLS
);
```

Smart null có thể giúp xác định lời gọi chưa stub ở đâu, nhưng không đảm bảo mọi kiểu đều có smart null và không tự biến dữ liệu thiếu thành kịch bản hợp lệ. Với collection hay Optional, những giá trị rỗng tiêu chuẩn vẫn có thể được trả về. Khi cần kiểm soát nhánh, **stub tường minh vẫn dễ đọc hơn**.

Deep stubs cũng không khắc phục thiết kế nhiều tầng như `service.getClient().getRepository().findAll()`; nó chỉ giúp tạo mock xuyên qua một chuỗi hợp lệ. Nếu test liên tục cần deep stubs, xem xét việc rút dependency ra interface trực tiếp phù hợp với service.

## 11. Stubbing tường minh, verify vừa đủ và strict stubbing

Một unit test rõ ràng nên phân biệt:

- **Setup:** `when(catalog.findBySku("P-1")).thenReturn(Optional.of(product))` quyết định dữ liệu đầu vào từ dependency.
- **Act:** chạy phương thức thật đang kiểm thử.
- **Assert:** kiểm tra kết quả nghiệp vụ, ngoại lệ hoặc trạng thái.
- **Verify khi cần:** `verify(gateway).send(command)` kiểm tra tác dụng phụ hay giao tiếp là một phần của hợp đồng.

`MockitoExtension` thường dùng strict stubbing để phát hiện những stub không được sử dụng hoặc sai đối số trong các trường hợp phù hợp. Điều này **không đồng nghĩa** Mockito sẽ báo lỗi mỗi khi method chưa stub được gọi: chính lúc đó default answer vẫn có thể được sử dụng.

Đừng thêm `lenient()` hàng loạt để né cảnh báo; hãy bỏ stub dư, chia kịch bản test rõ ràng và bảo đảm đối số đầu vào đúng. Nếu một method không cần stub cho kịch bản đang kiểm tra (ví dụ một tương tác `void` chỉ cần `verify(...)`), không nhất thiết thêm `doNothing()`.

Một lưu ý khác là **dùng matcher đúng chỗ**. Nếu test chỉ stub `when(catalog.findBySku("P-1"))` nhưng service gọi `findBySku("P-2")`, kết quả có thể rơi về default `Optional.empty()` (hoặc strict stubbing báo mismatch tùy cách chạy). Không nên thay mọi đối số bằng `anyString()` chỉ để test xanh; cần xác minh mã sản phẩm đúng khi đó là hành vi quan trọng.

## 12. Bộ câu hỏi tự kiểm tra

Xét mock:

```java
interface RemoteCatalog {
    java.util.List<String> tags();
    java.util.Optional<String> owner();
    java.util.stream.Stream<String> allNames();
    String title();
    int sizeLimit();
}

RemoteCatalog remote = mock(RemoteCatalog.class);
```

Hãy tự trả lời trước khi chạy code:

1. `remote.tags().size()` trả về bao nhiêu nếu không stub? **0**.
2. `remote.owner().isPresent()` là `true` hay `false`? **false**.
3. `remote.allNames().count()` bằng bao nhiêu? **0**.
4. `remote.title().length()` có an toàn không? **Không**; `title()` thường trả `null`, dẫn tới `NullPointerException`.
5. `remote.sizeLimit()` mặc định là gì? **0**; không đồng nghĩa giới hạn thực của API bằng 0.
6. Nếu thêm `when(remote.owner()).thenReturn(Optional.of("Lan"))` thì `owner().isPresent()` thế nào? **true**, vì stub được ưu tiên trước default answer.
7. Nếu mock trả List rỗng và test mong đợi List rỗng, đã đủ khẳng định nghiệp vụ chưa? **Chưa chắc**; nên có thêm kịch bản có dữ liệu và assertion phù hợp.

### Bài tập thực hành

Viết `LibraryService` nhận `BookRepository` qua constructor. Repository có `List<Book> listAvailable()` và `Optional<Book> findByIsbn(String isbn)`. Yêu cầu:

1. Với danh sách không có sách, service trả `List<String>` rỗng.
2. Với hai sách, service trả đúng hai nhan đề theo thứ tự.
3. Với ISBN không tồn tại, service trả thông điệp rõ ràng hoặc ném ngoại lệ nghiệp vụ đã chọn.
4. Với ISBN tồn tại, service trả nhan đề tương ứng.

Hãy viết **bốn test riêng biệt**, stub giá trị trả về trong từng kịch bản. Sau đó thử xóa stubbing ở hai test nhánh rỗng và quan sát test nào vẫn xanh: đó chính là ví dụ vì sao cần kết hợp dữ liệu setup có chủ đích với các nhánh có dữ liệu.

## 13. Những điều cần ghi nhớ

- Mockito không chỉ trả `null`: `RETURNS_DEFAULTS` có giá trị rỗng cho nhiều collection, `Optional` và `Stream`, đồng thời trả 0/false cho primitive và wrapper tương ứng.
- Với object thường như DTO hoặc `String`, lời gọi chưa stub thường trả `null`; hãy để kiểu trả về và hợp đồng API quyết định cách xử lý.
- `Optional.empty()` là một Optional hợp lệ, **không phải** cùng trạng thái với `null`; Stream rỗng không thể được coi là dữ liệu thật đã truy vấn.
- Giá trị mặc định giúp mock tiện lợi, nhưng **không chứng minh dependency thực tế trả dữ liệu đó**. Tạo kịch bản có dữ liệu và thiếu dữ liệu bằng stubbing phù hợp.
- Kết hợp assert kết quả và verify tương tác **có ý nghĩa nghiệp vụ**. Nếu cần chứng minh tích hợp database, HTTP hay event broker hoạt động thật, hãy dùng integration/contract test thay vì dựa vào mock.

Nguyên tắc thực hành là: **mỗi bài test phải thể hiện rõ dữ liệu và hành vi mà nó muốn bảo vệ**. Đừng để default answer vô tình quyết định điều quan trọng nhất của kịch bản kiểm thử.
