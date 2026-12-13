# Vòng đời mock bean, reset và bộ nhớ đệm của test context

> **Chương:** Kết hợp Spring. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài học giải thích cách Mockito mock được đăng ký vào Spring ApplicationContext, cách Spring reset mock giữa các test, và vì sao test context cache có thể tái sử dụng cùng một bean qua nhiều test class. Mục tiêu là kết hợp Spring Test, JUnit Jupiter và Mockito đúng cách để cô lập dependency, giữ stubbing/verification rõ ràng và tránh test rò rỉ trạng thái hoặc chậm vì tạo context không cần thiết.

## 1. Ba vòng đời khác nhau cần phân biệt

Khi viết test Spring có Mockito mock bean, có ba cơ chế cùng hoạt động nhưng không đồng nhất:

1. **Vòng đời test của JUnit Jupiter:** tạo test instance, gọi `@BeforeEach`, chạy `@Test`, rồi gọi `@AfterEach` cho từng lượt test.
2. **Vòng đời mock bean của Spring Test:** đăng ký mock như một bean trong ApplicationContext và reset trạng thái mock theo chính sách cấu hình, mặc định sau mỗi test method với `@MockitoBean`.
3. **Bộ nhớ đệm ApplicationContext của Spring Test:** giữ context đã khởi tạo để test khác có cấu hình tương thích có thể dùng lại, tránh khởi động Spring từ đầu.

Có thể hình dung:

```text
JUnit test method A                    JUnit test method B
       |                                       |
       v                                       v
  @BeforeEach                             @BeforeEach
       |                                       |
       v                                       v
  test A chạy                              test B chạy
       |                                       |
       v                                       v
  @AfterEach                               @AfterEach
       |                                       |
       +-- Spring reset mock bean ------------+
                       |
                       v
        Cùng ApplicationContext được cache
        (nếu context cache key tương thích)
                       |
                       v
        Cùng singleton mock bean được tái sử dụng
        nhưng stubbing và invocation đã reset
```

Điểm quan trọng: **JUnit có thể tạo test class instance mới cho mỗi test method, trong khi Spring vẫn dùng lại cùng ApplicationContext và cùng mock bean singleton.** Vì vậy không thể suy luận rằng “test instance mới” đồng nghĩa “mock bean mới”.

## 2. @MockitoBean làm gì trong Spring test?

`@MockitoBean` là annotation tích hợp Mockito với Spring TestContext. Annotation này yêu cầu Spring tạo hoặc thay thế một bean trong ApplicationContext bằng Mockito mock, rồi inject mock đó vào test và các bean phụ thuộc.

Với Spring Framework 6.2+ (thường có trong Spring Boot 3.4+), import:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;
```

Ví dụ:

```java
@SpringBootTest
class CatalogServiceSpringTest {

    @Autowired
    CatalogService sut;

    @MockitoBean
    ProductRepository repository;

    @Test
    void timSanPham() {
        when(repository.findBySku("SKU-1"))
                .thenReturn(Optional.of(
                        new Product("SKU-1", "Keyboard")
                ));

        assertEquals(
                Optional.of(new Product("SKU-1", "Keyboard")),
                sut.findBySku("SKU-1")
        );
    }
}
```

Trong ví dụ:

- `CatalogService` là **SUT thật**, được Spring tạo và inject.
- `ProductRepository` là dependency được thay bằng Mockito mock trong context.
- `@Autowired` do Spring inject bean thật.
- `@MockitoBean` do Spring Test đăng ký mock bean, thay thế bean cùng kiểu/tên phù hợp hoặc tạo mock bean theo quy tắc của annotation.
- `when(...)` và `assertEquals(...)` vẫn là API Mockito và JUnit, không phải chức năng do Spring cung cấp.

Mock bean là một bean trong context, nên những bean Spring khác inject cùng dependency cũng nhận được mock đó. Đây là khác biệt quan trọng so với một field `@Mock` thông thường chỉ tồn tại trong test class.

### Không nhầm @Mock với @MockitoBean

| Annotation / API | Ai tạo đối tượng? | Đối tượng có nằm trong Spring ApplicationContext? | Mục đích |
| --- | --- | --- | --- |
| `@Mock` | Mockito hoặc `MockitoExtension` | **Không**, trừ khi bạn tự đăng ký | Mock cục bộ cho unit test không cần Spring. |
| `mock(Type.class)` | Mockito | **Không** | Tạo mock tường minh trong test hoặc helper. |
| `@MockitoBean` | Spring Test phối hợp Mockito | **Có** | Thay thế hoặc cung cấp bean mock cho context. |
| `@InjectMocks` | Mockito cố tạo/lắp ghép object | **Không tự động** | Tạo SUT bên ngoài Spring DI; không thay bean trong context. |
| `@Autowired` | Spring container | Có, nếu bean được đăng ký | Inject bean thật hoặc bean override đã cấu hình. |

Nếu test có `@SpringBootTest` nhưng khai báo:

```java
@Mock
ProductRepository repository;
```

thì field đó **không tự thay thế** bean `ProductRepository` mà `CatalogService` đã nhận từ Spring. SUT trong context có thể vẫn gọi repository thật. Muốn override bean trong context, dùng `@MockitoBean` (hoặc API cũ phù hợp phiên bản).

## 3. Ví dụ production: service thật và repository là ranh giới dữ liệu

Ta dùng một service đọc sản phẩm. Logic service vẫn chạy thật; repository được thay bằng mock để test không cần database.

### 3.1. Mã production Java

```java
package training.springmocklifecycle;

import java.util.Optional;
import java.util.Objects;

public record Product(String sku, String name) {}

public interface ProductRepository {
    Optional<Product> findBySku(String sku);
}

```

Đặt ba kiểu trên trong các file riêng tương ứng trong dự án Java thông thường. Service:

```java
package training.springmocklifecycle;

import java.util.Objects;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class CatalogService {
    private final ProductRepository repository;

    public CatalogService(ProductRepository repository) {
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public Optional<Product> findBySku(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        return repository.findBySku(sku.trim());
    }
}
```

Trong ứng dụng thật, `ProductRepository` có implementation Spring Data hoặc adapter database được đăng ký trong context. Khi chạy integration test cho `CatalogService`, `@MockitoBean` có thể thay bean đó bằng mock. Logic trim và validation trong `CatalogService` vẫn được thực thi bằng code thật.

### 3.2. Dependency test

Với Spring Boot, dependency `spring-boot-starter-test` thường cung cấp Spring Test, JUnit Jupiter và Mockito cho test. Dùng dependency management/BOM của dự án để các phiên bản tương thích:

```groovy
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Ví dụ `@MockitoBean` yêu cầu Spring Framework 6.2 trở lên; nếu dự án dùng Spring Boot cũ hơn, xem mục 9 về `@MockBean`. Không nâng version riêng lẻ của Spring Test/Mockito chỉ để biên dịch annotation mới nếu việc đó làm lệch bộ dependency của Spring Boot.

## 4. Test Spring hoàn chỉnh với @MockitoBean

Giả sử ứng dụng đã có `@SpringBootApplication` và đăng ký `CatalogService` cùng implementation của `ProductRepository`. Đặt test trong `src/test/java/training/springmocklifecycle/CatalogServiceSpringTest.java`:

```java
package training.springmocklifecycle;

import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@SpringBootTest
class CatalogServiceSpringTest {

    @Autowired
    CatalogService sut;

    @MockitoBean
    ProductRepository repository;

    @Test
    void timSkuCoKhoangTrangBien() {
        Product expected = new Product("SKU-1", "Keyboard");
        when(repository.findBySku("SKU-1"))
                .thenReturn(Optional.of(expected));

        assertEquals(Optional.of(expected), sut.findBySku(" SKU-1 "));

        // Contract: service chuẩn hóa SKU trước khi truy vấn.
        verify(repository).findBySku("SKU-1");
    }

    @Test
    void khongTimThaySanPham() {
        when(repository.findBySku("MISSING"))
                .thenReturn(Optional.empty());

        assertEquals(Optional.empty(), sut.findBySku("MISSING"));
    }

    @Test
    void skuRongBiChanTruocKhiTruyVan() {
        assertThrows(IllegalArgumentException.class,
                () -> sut.findBySku("  "));

        verifyNoInteractions(repository);
    }
}
```

Các test trên thể hiện ba điểm:

1. JUnit Jupiter gọi các method `@Test` và assertion.
2. Spring khởi tạo `CatalogService` thật và inject mock repository vào context.
3. Mockito kiểm soát phản hồi repository và xác minh lời gọi có ý nghĩa.

Không cần mock `CatalogService`. Nếu mock chính service rồi stub `findBySku`, test sẽ không kiểm tra validation hoặc chuẩn hóa SKU.

## 5. Mock bean được reset khi nào?

Với `@MockitoBean`, chính sách reset mặc định là **sau mỗi test method** (`MockReset.AFTER`). Khi test kết thúc, Spring Test reset Mockito mock để xóa stubbing và lịch sử invocation, giúp test tiếp theo bắt đầu với mock sạch.

Ví dụ một test có:

```java
when(repository.findBySku("SKU-1"))
        .thenReturn(Optional.of(product));

sut.findBySku("SKU-1");
verify(repository).findBySku("SKU-1");
```

Sau khi test kết thúc và reset diễn ra:

- Stub `"SKU-1"` không còn được giữ lại.
- Invocation `findBySku("SKU-1")` không còn trong lịch sử để test sau vô tình verify nhầm.
- Bean mock vẫn nằm trong ApplicationContext đang được cache.
- Các bean Spring khác vẫn tham chiếu cùng mock bean đó; reference không bị thay bằng một instance mới.

**Reset mock không khởi động lại Spring context.** Nó chỉ reset trạng thái Mockito của mock. Đây là lý do Spring có thể vừa tái sử dụng context vừa giữ các test độc lập.

### Timeline của một mock bean

```text
Context được tạo lần đầu
    |
    v
ProductRepository bean được thay bằng Mockito mock M
    |
    v
Test A: stub A -> gọi SUT -> verify A
    |
    v
Spring reset mock M (stubbing + invocation)
    |
    v
Test B: stub B -> gọi SUT -> verify B
    |
    v
Spring reset mock M
    |
    v
Test C: mock M vẫn cùng reference, trạng thái sạch
```

Không dựa vào thứ tự Test A/B/C. JUnit không bảo đảm test chạy theo tên hoặc theo thứ tự khai báo nếu không cấu hình; mỗi test phải tự tạo stubbing cần dùng.

## 6. Tự xác nhận reset mà không phụ thuộc thứ tự test

Đừng viết test A để tạo stub rồi test B trông chờ stub còn đó hoặc biến mất. Cách này phụ thuộc thứ tự chạy và làm suite dễ flaky.

Thay vào đó, viết từng test độc lập, mỗi test tự cấu hình mock:

```java
@Test
void skuA() {
    Product a = new Product("A", "Alpha");
    when(repository.findBySku("A")).thenReturn(Optional.of(a));

    assertEquals(Optional.of(a), sut.findBySku("A"));
}

@Test
void skuB() {
    Product b = new Product("B", "Beta");
    when(repository.findBySku("B")).thenReturn(Optional.of(b));

    assertEquals(Optional.of(b), sut.findBySku("B"));
}
```

Nếu stub của test trước còn sót lại, các test sau có thể bị ảnh hưởng. Chính sách reset mặc định của `@MockitoBean` ngăn stubbing và invocation của lượt trước rò sang lượt sau. Nhưng **test không nên cố chứng minh reset bằng cách phụ thuộc test khác**; việc xác nhận cấu hình và lifecycle của Spring là trách nhiệm của framework, còn test nghiệp vụ nên giữ độc lập.

### Có thể reset thủ công không?

Mockito có `reset(mock)`, nhưng với mock bean do Spring quản lý, thường **không cần gọi reset thủ công** trong `@AfterEach`:

```java
// Không khuyến nghị làm mặc định khi dùng @MockitoBean:
@AfterEach
void tearDown() {
    Mockito.reset(repository);
}
```

Lý do:

- Spring đã quản lý reset theo lifecycle.
- Reset thủ công có thể làm test setup phức tạp và che đi việc stubbing đặt sai chỗ.
- Nếu reset trước khi assertion/verification hoàn tất, bạn có thể xóa lịch sử cần kiểm tra.
- Một test helper có thể gọi reset nhầm mock đang được bean khác dùng chung.

`clearInvocations(mock)` khác `reset(mock)`: nó xóa lịch sử invocation nhưng giữ stubbing. Đây cũng không phải cách thay thế mặc định cho lifecycle của `@MockitoBean`. Chỉ dùng API reset thủ công khi có yêu cầu kỹ thuật cụ thể và hiểu rõ tác động lên các test đang dùng cùng bean.

## 7. @BeforeEach và stubbing: đặt ở đâu?

JUnit Jupiter gọi `@BeforeEach` trước mỗi test method. Spring reset mock bean sau test trước; vì thế setup trong `@BeforeEach` có thể cấu hình lại stub cho test hiện tại.

Tuy nhiên, **không nên đặt mọi stub vào `@BeforeEach`**. Ví dụ:

```java
@BeforeEach
void setUp() {
    when(repository.findBySku("SKU-1"))
            .thenReturn(Optional.of(
                    new Product("SKU-1", "Keyboard")
            ));
}
```

Nếu một test chỉ kiểm tra SKU rỗng và SUT phải từ chối trước khi gọi repository, stub này không được sử dụng. Với Mockito strict stubbing, nó có thể gây `UnnecessaryStubbingException`.

Cách tổ chức tốt:

```java
@BeforeEach
void setUp() {
    // Dùng để dựng SUT hoặc fixture thực sự chung.
}

@Test
void timSku() {
    when(repository.findBySku("SKU-1"))
            .thenReturn(Optional.of(
                    new Product("SKU-1", "Keyboard")
            ));
    // Act và Assert...
}

@Test
void skuRong() {
    // Không stub repository vì SUT không được gọi tới nó.
    assertThrows(IllegalArgumentException.class,
            () -> sut.findBySku(" "));
    verifyNoInteractions(repository);
}
```

Chỉ đặt stubbing trong `@BeforeEach` nếu **mọi test trong class đều dùng stub đó** và nó thực sự là điều kiện chung. Nếu một stub chỉ phục vụ vài test, chuyển vào các test đó hoặc một helper được gọi có chủ đích.

Nếu fixture legacy buộc phải chia sẻ một stub tùy nhánh, có thể dùng `lenient()` trên đúng stubbing kèm comment nêu rõ lý do. Nhưng trước hết hãy thử tách stub khỏi setup chung.

## 8. Spring TestContext cache hoạt động thế nào?

Khởi tạo một Spring ApplicationContext có thể tốn thời gian: Spring quét component, tạo bean, cấu hình properties, kết nối test infrastructure và áp dụng các context customizer. Spring TestContext Framework vì vậy có **context cache**.

Khi một test class yêu cầu context có cấu hình tương thích với context đã tạo, Spring có thể tái sử dụng context đã cache thay vì khởi tạo lại.

Cache key được hình thành từ các cấu hình test quan trọng, chẳng hạn:

- Các lớp cấu hình và initializer.
- Context loader, active profiles và property sources.
- Các context customizer như bean overrides (trong đó có khai báo `@MockitoBean`), dynamic properties và một số tích hợp test.
- Cấu hình web/resource base path khi có liên quan.

Điều này dẫn đến hai hệ quả:

1. Hai test class có cấu hình tương thích có thể dùng **cùng ApplicationContext**.
2. Khác biệt trong cấu hình override bean hoặc các customizer có thể tạo cache key khác, khiến Spring phải tạo context riêng.

### 8.1. Mock bean có được cache cùng context không?

**Có.** Mock bean là bean trong ApplicationContext. Nếu context được tái sử dụng, mock bean singleton cũng được tái sử dụng. Spring reset trạng thái Mockito theo chính sách reset sau mỗi test method, nhưng không xóa bean khỏi context.

Do đó, context cache và mock reset bổ sung cho nhau:

| Cơ chế | Giữ lại điều gì? | Làm sạch điều gì? |
| --- | --- | --- |
| **Context cache** | ApplicationContext và các bean đã khởi tạo | Không tự reset trạng thái Mockito của từng mock. |
| **Mockito mock reset** | Reference mock bean và quan hệ inject trong context | Stubbing và invocation state của mock theo reset policy. |
| **JUnit test instance lifecycle** | Không giữ test object theo mặc định giữa các method (`PER_METHOD`) | Tạo test class instance mới cho từng test method. |

Không nhầm “context được cache” với “mock được giữ nguyên stubbing”. Cache giữ bean; reset làm sạch trạng thái Mockito.

### 8.2. Field name và qualifier có thể ảnh hưởng cache

Khi có nhiều bean cùng kiểu, `@MockitoBean` có thể dùng qualifier hoặc tên bean để chọn đúng bean cần thay thế. Nếu dựa vào tên field làm qualifier fallback, việc dùng tên field không nhất quán giữa các test class có thể làm cấu hình override khác nhau và ảnh hưởng cache reuse.

Ví dụ khi cần chọn rõ bean:

```java
@MockitoBean(name = "primaryProductRepository")
ProductRepository repository;
```

Hoặc dùng `@Qualifier` phù hợp với cấu hình ứng dụng. Giữ tên và qualifier nhất quán giữa các test class có cùng context khi muốn tối ưu reuse. Không đổi tên field tùy tiện nếu tên đó đang được dùng để phân biệt bean.

## 9. @MockitoBean và @MockBean: chọn theo phiên bản Spring

Trong Spring Framework 6.2, Spring Test giới thiệu `@MockitoBean` và `@MockitoSpyBean`. Spring Boot 3.4 trở lên tích hợp thế hệ API này. Annotation cũ `@MockBean` của Spring Boot đã bị deprecated từ Spring Boot 3.4 để chuyển sang `@MockitoBean`.

| Phiên bản dự án | Lựa chọn thường dùng | Import |
| --- | --- | --- |
| Spring Boot 3.4+ / Spring Framework 6.2+ | `@MockitoBean` | `org.springframework.test.context.bean.override.mockito.MockitoBean` |
| Spring Boot cũ hơn chưa có Spring Framework 6.2 | `@MockBean` | `org.springframework.boot.test.mock.mockito.MockBean` |

Ví dụ code theo API mới:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@MockitoBean
ProductRepository repository;
```

Ví dụ code legacy cho dự án Boot cũ:

```java
import org.springframework.boot.test.mock.mockito.MockBean;

@MockBean
ProductRepository repository;
```

**Không import cả hai annotation cho cùng một field.** Chọn API mà dependency của dự án hỗ trợ. Với `@MockBean`, chính sách reset mặc định cũng là sau mỗi test method; thuộc tính `reset` của annotation cũ có thể cấu hình hành vi khác. Khi chuyển sang `@MockitoBean`, kiểm tra lại package, thuộc tính và phiên bản Spring Framework thực tế.

Đừng nâng riêng `spring-test` lên một version khác với Spring Boot BOM chỉ để có annotation mới. Bộ version không tương thích có thể gây lỗi runtime hoặc lỗi khởi tạo context khó chẩn đoán.

## 10. @DirtiesContext khác reset mock bean

`@DirtiesContext` đánh dấu ApplicationContext đã bị thay đổi và cần loại khỏi cache/đóng context theo lifecycle tương ứng. Đây là thao tác **nặng hơn nhiều** so với reset mock.

| Tình huống | Reset mock bean | `@DirtiesContext` |
| --- | --- | --- |
| Stub của test trước còn sót | **Đúng công cụ**: reset stubbing | Không cần phá context. |
| Invocation history của mock cần làm sạch | **Đúng công cụ** | Không cần phá context. |
| Test thay đổi singleton bean thật và không thể khôi phục trạng thái qua API | Có thể không đủ | Có thể cần tạo lại context. |
| Test thay đổi cấu hình context hoặc bean definition theo cách không thể hoàn tác | Không giải quyết | Có thể phù hợp. |
| Chỉ muốn test sau nhận một mock mới | Thường không cần: mock được reset tự động | Không nên dùng chỉ vì mục tiêu này. |

Ví dụ dùng `@DirtiesContext`:

```java
import org.springframework.test.annotation.DirtiesContext;

@SpringBootTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class ChangesApplicationContextTest {
    // Chỉ dùng nếu test thực sự làm thay đổi context cần loại khỏi cache.
}
```

Đây là ví dụ khung; không cần gắn `@DirtiesContext` lên mọi test dùng `@MockitoBean`. Khi context bị đánh dấu dirty, Spring có thể phải tạo lại context cho test tiếp theo, tăng đáng kể thời gian chạy suite.

**Quy tắc:** mock state thì reset mock; context state thì cân nhắc reset bean hoặc `@DirtiesContext` dựa trên cách thay đổi. Đừng dùng `@DirtiesContext` như một nút “clear Mockito”.

## 11. Reset mock không rollback database và ngược lại

Trong integration test, nhiều cơ chế cleanup cùng tồn tại:

- `@MockitoBean` reset stubbing/invocation của mock.
- `@Transactional` cùng transaction test có thể rollback dữ liệu database theo cấu hình test.
- `@DirtiesContext` loại ApplicationContext khỏi cache.
- `@AfterEach` có thể dọn file, queue hoặc tài nguyên do test tự tạo.

Các cơ chế này **không thay thế lẫn nhau**.

Ví dụ:

```java
@SpringBootTest
@Transactional
class OrderIntegrationTest {
    @MockitoBean
    PaymentGateway gateway;

    // Test gọi service, ghi dữ liệu database trong transaction.
}
```

Sau test:

- Transaction rollback (nếu test transaction được cấu hình để rollback) làm sạch dữ liệu trong phạm vi transaction.
- Spring reset `gateway` theo chính sách mock bean.
- ApplicationContext vẫn có thể được giữ trong cache.
- Một email hoặc message đã gửi ra hệ thống ngoài không tự bị rollback chỉ vì database transaction rollback.

Nếu mock reset nhưng database chưa rollback, dữ liệu DB vẫn còn. Nếu DB rollback nhưng mock không được reset do cấu hình khác, stubbing/invocation có thể còn. Hãy kiểm tra riêng từng loại state.

Đặc biệt, test có `@Async`, executor, message broker hoặc transaction ở thread khác cần xác định ranh giới đồng bộ/rollback thực tế. Không giả định mọi side effect bất đồng bộ đều nằm trong transaction test.

## 12. Rủi ro khi chạy test song song

Mock bean được đăng ký trong ApplicationContext là **bean dùng chung** đối với những test cùng context. Nếu hai test chạy đồng thời và cùng context:

- Test A có thể đang stub `repository.findBySku("A")`.
- Test B có thể reset mock sau khi hoàn tất, đúng lúc A vẫn đang thực thi.
- Invocation history của test này có thể bị test kia làm sạch.
- Hai test có thể ghi đè stubbing lên cùng một mock.

Vì vậy, reset-after-test bảo vệ các test **tuần tự**; nó không tự cô lập các test đồng thời cùng dùng singleton mock bean.

Nếu dự án bật parallel execution:

1. Tránh chạy đồng thời các test dùng chung context và cùng mock bean có trạng thái mutable.
2. Tổ chức test để không chia sẻ mock bean có stubbing thay đổi đồng thời; có thể tách context khi cần cách ly.
3. Nếu cần song song hóa mạnh, cân nhắc unit test thuần dùng `@Mock` riêng từng test instance thay cho Spring context đầy đủ.
4. Không dùng `reset(mock)` thủ công để cố giải quyết race condition; reset vẫn tác động lên cùng object dùng chung.
5. Nếu bắt buộc dùng chung, phải có cơ chế đồng bộ và thiết kế rõ ràng; thường giảm song song cho nhóm test đó dễ bảo trì hơn.

**Không được dựa vào thứ tự test** hoặc giả định test A luôn chạy trước test B để chia sẻ stub. Mỗi test phải tự thiết lập điều kiện của mình.

## 13. Test slice và @MockitoBean

Không phải lúc nào cũng cần `@SpringBootTest` để kiểm tra bean override.

- `@WebMvcTest` tải một phần context cho MVC/controller; có thể mock service dependency mà controller cần.
- `@DataJpaTest` tải slice liên quan persistence; có thể mock collaborator ngoài persistence nếu test cần.
- `@SpringBootTest` tải context ứng dụng rộng hơn, phù hợp khi cần nhiều bean và tích hợp thật hơn.

Ví dụ MVC test:

```java
@WebMvcTest(ProductController.class)
class ProductControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    CatalogService catalogService;

    @Test
    void endpointTraSanPham() throws Exception {
        Product product = new Product("SKU-1", "Keyboard");
        when(catalogService.findBySku("SKU-1"))
                .thenReturn(Optional.of(product));

        mvc.perform(get("/products/SKU-1"))
                .andExpect(status().isOk());
    }
}
```

Đây là snippet minh họa, giả định `ProductController` ánh xạ route `/products/{sku}`, trả HTTP 200 khi có sản phẩm, và đã có các import Spring MVC Test/Mockito/JUnit tương ứng. Trong test này:

- Controller là bean thật do Spring tạo trong slice.
- `CatalogService` là mock bean thay thế dependency của controller.
- `MockMvc` do Spring Test cung cấp để gửi request giả lập tới MVC pipeline.
- Mockito stub service; Spring MVC Test assertion kiểm tra HTTP response.

Dùng test slice có thể giảm thời gian khởi tạo so với `@SpringBootTest` đầy đủ, nhưng mỗi loại slice có cấu hình khác nhau và có thể có cache key riêng.

## 14. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `@Mock` không thay dependency trong SUT được Spring tạo | `@Mock` chỉ là mock cục bộ của Mockito, không đăng ký bean | Dùng `@MockitoBean` hoặc API tương ứng phiên bản. |
| Stub của test trước xuất hiện ở test sau | Reset bị tắt/đổi cấu hình, dùng mock tĩnh hoặc tự chia sẻ mock ngoài lifecycle | Kiểm tra reset policy; để test tự stub; tránh static mutable mocks. |
| Test class dùng cùng context nhưng field mock khác nhau | Context có bean override khác hoặc qualifier khác | Giữ khai báo/qualifier nhất quán; xem cache key. |
| Context khởi động lại cho nhiều test class | Cấu hình test/context customizer khác nhau hoặc context bị dirty | So sánh config, profiles, properties, bean overrides; tránh `@DirtiesContext` không cần thiết. |
| `NoSuchBeanDefinitionException` khi override | Bean/type không có hoặc cấu hình override không khớp; tùy annotation có thể cần bean hiện hữu | Kiểm tra context, tên/qualifier và thuộc tính override phù hợp. |
| Nhiều bean cùng kiểu gây chọn nhầm | Thiếu qualifier hoặc tên bean không rõ | Dùng `@Qualifier` hoặc thuộc tính `name` của `@MockitoBean`. |
| `UnnecessaryStubbingException` | Stub đặt trong `@BeforeEach` nhưng test không dùng | Chuyển stub vào test cần; chỉ lenient khi có ngoại lệ được giải thích. |
| `PotentialStubbingProblem` | SUT gọi mock với đối số khác stub | Kiểm tra dữ liệu và contract, không mở rộng matcher vô cớ. |
| Test fail khi chạy parallel nhưng pass tuần tự | Hai test cùng dùng singleton mock bean và reset/stub đụng nhau | Cách ly test/context hoặc giảm parallel cho nhóm đó. |
| `@DirtiesContext` làm suite chậm | Context bị loại khỏi cache sau test/class | Dùng reset mock cho mock state; chỉ dirty context khi state context thật sự bị phá. |
| Mock reset nhưng DB vẫn có dữ liệu | Mockito reset không rollback transaction | Quản lý transaction/database cleanup riêng. |
| Database rollback nhưng mock còn stubbing | Transaction cleanup không reset Mockito | Kiểm tra lifecycle/reset của mock bean riêng. |
| `@MockitoBean` không tìm thấy trong dự án cũ | Spring Framework chưa có API này | Dùng `@MockBean` của Spring Boot tương ứng hoặc nâng cấp dependency theo BOM có kiểm soát. |
| `verifyNoInteractions` thất bại dù stub đã reset | SUT thực sự đã gọi mock trong test hiện tại | Xem lại contract; reset không xóa invocation vừa xảy ra trong test. |

## 15. Bài thực hành tự kiểm tra

### Bài A — Phân biệt @Mock và @MockitoBean

Một `@SpringBootTest` inject `CatalogService` qua `@Autowired`. Test khai báo `@Mock ProductRepository repository` nhưng service vẫn gọi repository database thật.

1. Giải thích tại sao.
2. Sửa bằng `@MockitoBean ProductRepository repository`.
3. Nêu trường hợp chỉ cần `@Mock` + `@ExtendWith(MockitoExtension.class)` mà không cần Spring.

### Bài B — Hiểu reset sau mỗi test

Hai test cùng dùng `@MockitoBean ProductRepository repository`. Test thứ nhất stub SKU `A`; test thứ hai stub SKU `B`.

1. Giải thích vì sao test thứ hai không nên nhận stub SKU A.
2. Mock bean có bị tạo lại không?
3. Trạng thái nào bị reset và trạng thái nào của ApplicationContext vẫn được giữ?

Không viết test phụ thuộc thứ tự A chạy trước B.

### Bài C — Di chuyển stubbing khỏi @BeforeEach

Có một stub repository dùng trong test thành công, nhưng test validation không gọi repository. Viết lại fixture để giữ SUT trong `@BeforeEach` và chuyển stub vào test thành công. Giải thích khi nào strict stubbing báo `UnnecessaryStubbingException`.

### Bài D — Phân biệt reset mock với @DirtiesContext

Một test chỉ cần xóa stubbing và invocation của mock; test khác thay đổi trạng thái singleton bean thật và không thể khôi phục bằng API. Chọn công cụ phù hợp cho từng tình huống, giải thích chi phí của việc loại context khỏi cache.

### Bài E — Kiểm tra transaction và mock lifecycle

Viết một test `@SpringBootTest` + `@Transactional` có `@MockitoBean PaymentGateway gateway`. Nêu điều gì xảy ra với dữ liệu DB khi rollback và điều gì xảy ra với stubbing/invocation của gateway khi mock reset. Chỉ ra một side effect ngoài transaction mà rollback không thể hoàn tác.

### Bài F — Phát hiện rủi ro parallel

Hai test class cùng cache một context và dùng chung mock bean repository. Mô tả một interleaving có thể làm test flaky nếu một test reset mock khi test kia còn đang dùng. Đề xuất cách cô lập hoặc điều chỉnh parallel execution.

### Bài G — Chuyển từ @MockBean sang @MockitoBean

Dự án nâng từ Spring Boot cũ lên Boot 3.4+. Chuyển import/annotation phù hợp, giữ nguyên ý định override bean và kiểm tra lại reset policy. Giải thích vì sao không nên nâng riêng lẻ Spring Test ra ngoài dependency management của Boot.

## 16. Checklist quản lý mock bean và test context

- [ ] Tôi phân biệt `@Mock` cục bộ với `@MockitoBean` nằm trong Spring ApplicationContext.
- [ ] Tôi giữ SUT chạy thật và chỉ thay dependency cần cô lập.
- [ ] Tôi dùng phiên bản Spring hỗ trợ đúng annotation (`@MockitoBean` hoặc `@MockBean`).
- [ ] Tôi biết mock bean thường được reset sau mỗi test method, trong khi context có thể được cache.
- [ ] Mỗi test tự khai báo stubbing cần thiết; không dựa vào thứ tự test.
- [ ] Tôi chỉ đặt stub trong `@BeforeEach` khi mọi test đều dùng stub đó.
- [ ] Tôi không gọi `Mockito.reset` thủ công nếu Spring đã quản lý lifecycle phù hợp.
- [ ] Tôi hiểu `reset(mock)` khác `clearInvocations(mock)` và khác việc tạo context mới.
- [ ] Tôi chỉ dùng `@DirtiesContext` khi ApplicationContext thực sự bị thay đổi không thể khôi phục phù hợp.
- [ ] Tôi phân biệt reset mock với rollback transaction và cleanup tài nguyên ngoài.
- [ ] Tôi giữ bean override/qualifier nhất quán khi muốn tái sử dụng context cache.
- [ ] Tôi cân nhắc shared singleton mock bean khi chạy test song song.
- [ ] Tôi dùng test slice phù hợp thay vì luôn tải toàn bộ `@SpringBootTest`.
- [ ] Tôi không thêm `verifyNoMoreInteractions` hoặc reset chỉ để làm test có vẻ nghiêm ngặt hơn.
- [ ] Test vẫn kiểm tra contract và bền khi refactor hợp lệ.

**Kết luận:** Trong test Spring, `@MockitoBean` đăng ký mock vào ApplicationContext; Spring mặc định reset stubbing và invocation của mock sau mỗi test method, trong khi Spring TestContext có thể tiếp tục tái sử dụng cùng context và bean. **Reset mock không đồng nghĩa tạo context mới**, còn `@DirtiesContext` không phải cách thay thế reset thông thường. Hãy stub gần test cần, hiểu rõ qualifier/cache key, tách cleanup Mockito khỏi transaction cleanup và cẩn trọng khi chạy song song. Cách quản lý đúng ba vòng đời này giúp suite Spring/Mockito nhanh hơn, độc lập hơn và ít flaky.

